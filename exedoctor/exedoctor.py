#!/usr/bin/env python3
"""
exedoctor - diagnostique un .exe AVANT de le lancer sous Linux, et propose
(ou applique) une configuration corrigée.

Usage :
  exedoctor.py check                 # vérifie seulement le système
  exedoctor.py check  jeu.exe        # système + analyse du .exe
  exedoctor.py run    jeu.exe        # analyse, prépare un préfixe corrigé, lance
  exedoctor.py check  jeu.exe --json # sortie machine (pour une future interface)

Aucune dépendance : Python 3.8+ standard uniquement.
"""
import argparse
import glob
import json
import mmap
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
from collections import deque

# ---------------------------------------------------------------------------
# Affichage
# ---------------------------------------------------------------------------
USE_COLOR = sys.stdout.isatty() and os.name != "nt"
def c(code, txt):
    return f"\033[{code}m{txt}\033[0m" if USE_COLOR else txt
OK, WARN, BAD, INFO = c("32", "[OK]  "), c("33", "[!]   "), c("31", "[X]   "), c("36", "[i]   ")


class Report:
    """Accumule les constats et les corrections proposées."""
    def __init__(self):
        self.items = []          # (niveau, message)
        self.fixes = []          # commandes système à lancer (paquets, sysctl...)
        self.verbs = set()       # verbes winetricks à installer dans le préfixe
        self.env = {}            # variables d'environnement au lancement
        self.runner = None       # "proton" | "wine"
        self.blocking = False    # True = ça ne marchera pas (anti-cheat bloquant)
        self.sys = {"vendors": [], "nvidia": None, "kernel": (0, 0), "mesa": None, "wine": None}
        self.last_log = []       # lignes importantes du dernier lancement (erreurs Wine/Proton)
        self.last_duration = 0.0 # durée du dernier lancement, en secondes
        self.last_logfile = ""   # journal complet du dernier lancement
        self.corrections = {}    # réglages trouvés par le diagnostic après plantage
        self.args = []           # ce qu'on passe au programme (une adresse « uplay://… » pour un lanceur)

    def add(self, level, msg):
        self.items.append((level, msg))

    def to_dict(self):
        return {"items": self.items, "fixes": self.fixes, "verbs": sorted(self.verbs),
                "env": self.env, "runner": self.runner, "blocking": self.blocking}


def run_cmd(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Détection de la distribution (pour proposer les bonnes commandes)
# ---------------------------------------------------------------------------
def distro_family():
    data = ""
    try:
        with open("/etc/os-release") as f:
            data = f.read().lower()
    except OSError:
        return "unknown"
    ids = " ".join(re.findall(r'^(?:id|id_like)=(.*)$', data, re.M)).replace('"', "")
    if "ostree" in data or os.path.exists("/run/ostree-booted"):
        return "atomic"                       # Fedora Atomic / Bazzite
    for fam in ("arch", "fedora", "debian", "ubuntu", "suse"):
        if fam in ids:
            return "debian" if fam == "ubuntu" else fam
    return "unknown"


PKG = {  # nom logique -> commande par famille
    "vulkan32": {"arch": "sudo pacman -S --needed lib32-vulkan-icd-loader",
                 "fedora": "sudo dnf install vulkan-loader.i686",
                 "debian": "sudo dpkg --add-architecture i386 && sudo apt update && sudo apt install libvulkan1:i386"},
    "vulkan-amd": {"arch": "sudo pacman -S --needed vulkan-radeon lib32-vulkan-radeon",
                   "fedora": "sudo dnf install mesa-vulkan-drivers mesa-vulkan-drivers.i686",
                   "debian": "sudo apt install mesa-vulkan-drivers mesa-vulkan-drivers:i386"},
    "vulkan-intel": {"arch": "sudo pacman -S --needed vulkan-intel lib32-vulkan-intel",
                     "fedora": "sudo dnf install mesa-vulkan-drivers mesa-vulkan-drivers.i686",
                     "debian": "sudo apt install mesa-vulkan-drivers mesa-vulkan-drivers:i386"},
    "nvidia": {"arch": "sudo pacman -S --needed nvidia-open nvidia-utils lib32-nvidia-utils",
               "fedora": "sudo dnf install akmod-nvidia xorg-x11-drv-nvidia-cuda  # (dépôt RPM Fusion requis)",
               "debian": "sudo ubuntu-drivers install  # ou: sudo apt install nvidia-driver"},
    "wine": {"arch": "sudo pacman -S --needed wine",
             "fedora": "sudo dnf install wine",
             "debian": "sudo apt install wine wine32 wine64"},
    "winetricks": {"arch": "sudo pacman -S --needed winetricks",
                   "fedora": "sudo dnf install winetricks",
                   "debian": "sudo apt install winetricks"},
    "umu": {"arch": "sudo pacman -S --needed umu-launcher",
            "fedora": "sudo dnf install umu-launcher",
            "debian": "pipx install umu-launcher  # ou paquet .deb depuis github.com/Open-Wine-Components/umu-launcher"},
    "gamemode": {"arch": "sudo pacman -S --needed gamemode lib32-gamemode",
                 "fedora": "sudo dnf install gamemode",
                 "debian": "sudo apt install gamemode"},
}

def pkg_fix(rep, key, family):
    if family == "atomic":
        rep.fixes.append(f"# Système Atomic : utiliser 'rpm-ostree install' ou une image qui inclut déjà « {key} »")
    elif key in PKG and family in PKG[key]:
        rep.fixes.append(PKG[key][family])
    else:
        rep.fixes.append(f"# installer « {key} » avec le gestionnaire de paquets de ta distro")


# ---------------------------------------------------------------------------
# 1. Vérifications système
# ---------------------------------------------------------------------------
GPU_VENDORS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}
VIRTUAL_GPUS = {"0x15ad": "VMware / VirtualBox", "0x80ee": "VirtualBox", "0x1af4": "QEMU / virtio",
                "0x1234": "QEMU", "0x1414": "Hyper-V"}

def detect_gpus():
    gpus = []
    for dev in glob.glob("/sys/class/drm/card[0-9]*/device"):
        try:
            vendor = open(os.path.join(dev, "vendor")).read().strip()
        except OSError:
            continue
        driver = os.path.basename(os.path.realpath(os.path.join(dev, "driver"))) \
            if os.path.exists(os.path.join(dev, "driver")) else "aucun"
        name = GPU_VENDORS.get(vendor, vendor)
        if (name, driver) not in gpus:
            gpus.append((name, driver))
    return gpus


def check_system(rep):
    if platform.system() != "Linux":
        rep.add("info", f"Système {platform.system()} : vérifications Linux ignorées (analyse du .exe seulement).")
        return
    fam = distro_family()
    rep.add("info", f"Distribution détectée : {fam}, noyau {platform.release()}")

    # --- GPU et pilote
    gpus = detect_gpus()
    if not gpus:
        rep.add("warn", "Impossible de détecter le GPU.")
    rep.sys["vendors"] = [v for v, _ in gpus]
    rep.sys["gpus"] = gpus
    for vendor, driver in gpus:
        if vendor == "NVIDIA":
            if driver == "nouveau":
                rep.add("bad", "NVIDIA avec le pilote libre 'nouveau' : performances et compatibilité DXVK très mauvaises.")
                pkg_fix(rep, "nvidia", fam)
            elif driver == "nvidia":
                ver = run_cmd(["cat", "/proc/driver/nvidia/version"])
                m = re.search(r"(\d+)\.\d+", ver)
                if m:
                    rep.sys["nvidia"] = int(m.group(1))
                if m and int(m.group(1)) < 550:
                    rep.add("warn", f"Pilote NVIDIA {m.group(0)} ancien : DX12 / VKD3D peut planter. Recommandé : 550+.")
                    pkg_fix(rep, "nvidia", fam)
                else:
                    rep.add("ok", f"GPU NVIDIA, pilote propriétaire {m.group(0) if m else ''}")
            else:
                rep.add("bad", f"GPU NVIDIA sans pilote actif ({driver}).")
                pkg_fix(rep, "nvidia", fam)
        elif vendor == "AMD":
            if driver == "amdgpu":
                rep.add("ok", "GPU AMD, pilote amdgpu")
            elif driver == "radeon":
                rep.add("bad", "GPU AMD sur l'ancien pilote 'radeon' : pas de Vulkan, la plupart des jeux récents ne marcheront pas.")
            else:
                rep.add("warn", f"GPU AMD, pilote inattendu : {driver}")
        elif vendor == "Intel":
            rep.add("ok" if driver in ("i915", "xe") else "warn", f"GPU Intel, pilote {driver}")
        elif vendor in VIRTUAL_GPUS:
            rep.sys["virtual"] = True
            rep.add("warn", f"Carte graphique virtuelle ({VIRTUAL_GPUS[vendor]}) : machine virtuelle détectée, "
                            "les jeux 3D ne fonctionneront pas correctement.")
        else:
            rep.add("warn", f"Carte graphique inconnue (identifiant {vendor}, pilote {driver}).")

    # --- Vulkan (indispensable pour DXVK / VKD3D)
    icds = glob.glob("/usr/share/vulkan/icd.d/*.json") + glob.glob("/etc/vulkan/icd.d/*.json")
    if not icds:
        rep.add("bad", "Aucun pilote Vulkan installé : DirectX ne pourra pas être traduit.")
        for v, _ in gpus:
            if v == "AMD": pkg_fix(rep, "vulkan-amd", fam)
            if v == "Intel": pkg_fix(rep, "vulkan-intel", fam)
    else:
        summary = run_cmd(["vulkaninfo", "--summary"])
        devices = re.findall(r"deviceName\s*=\s*(.+)", summary)
        rep.sys["vk_devices"] = [d.strip() for d in devices]
        if devices and all("llvmpipe" in d.lower() for d in devices):
            rep.sys["software_vulkan"] = True
            rep.add("warn", "Vulkan fonctionne uniquement en rendu logiciel (llvmpipe, sans carte graphique) : "
                           "les jeux seront extrêmement lents.")
        elif devices:
            rep.add("ok", "Vulkan : " + ", ".join(dict.fromkeys(d.strip() for d in devices if "llvmpipe" not in d.lower())))
        else:
            rep.add("ok", f"Vulkan : {len(icds)} pilote(s) installé(s)")
        txt = " ".join(open(p, errors="ignore").read() for p in icds)
        has32 = any(x in txt for x in ("i686", "i386", "lib32", "/usr/lib/libvulkan", "x86\"")) \
            or glob.glob("/usr/lib32/libvulkan*") or glob.glob("/usr/lib/i386-linux-gnu/libvulkan*") \
            or glob.glob("/usr/lib/libvulkan.so*") and os.path.isdir("/usr/lib64")
        if not has32:
            rep.add("warn", "Vulkan 32 bits introuvable : les jeux 32 bits risquent d'échouer.")
            pkg_fix(rep, "vulkan32", fam)

    # --- Couche de compatibilité
    wine = shutil.which("wine")
    umu = shutil.which("umu-run")
    protons = find_protons()
    if umu and not umu_supports_rt4():
        rep.add("warn", "umu-launcher présent mais ancien : limité à Proton 10. "
                        "Une mise à jour du système apportera la prise en charge de Proton 11+.")
    elif umu:
        rep.add("ok", "umu-launcher présent (Proton hors Steam + correctifs automatiques par jeu)")
    else:
        rep.add("warn", "umu-launcher absent : recommandé pour lancer des jeux hors Steam avec Proton.")
        pkg_fix(rep, "umu", fam)
    if wine:
        rep.add("ok", f"Wine : {run_cmd(['wine', '--version']).strip()}")
    elif umu:
        rep.add("info", "Wine système absent : Proton (via umu-launcher) sera utilisé pour tous les programmes.")
    else:
        rep.add("warn", "Wine absent (utile pour les logiciels qui ne sont pas des jeux).")
        pkg_fix(rep, "wine", fam)
    rep.sys["has_wine"], rep.sys["has_umu"] = bool(wine), bool(umu)
    if protons:
        rep.add("ok", "Proton trouvé : " + ", ".join(os.path.basename(p) for p in protons[:4]))
    if not shutil.which("winetricks"):
        rep.add("warn", "winetricks absent : impossible d'installer les dépendances Windows automatiquement.")
        pkg_fix(rep, "winetricks", fam)
    if not shutil.which("gamemoderun"):
        rep.add("info", "GameMode absent (optionnel, petit gain de performances).")

    check_versions(rep, fam)

    # --- Limites noyau souvent responsables de crashs
    try:
        mmc = int(open("/proc/sys/vm/max_map_count").read())
        if mmc < 1048576:
            rep.add("warn", f"vm.max_map_count = {mmc} : trop bas, certains jeux (CS2, Hogwarts Legacy, DayZ...) plantent.")
            rep.fixes.append("echo 'vm.max_map_count=2147483642' | sudo tee /etc/sysctl.d/80-gaming.conf && sudo sysctl --system")
        else:
            rep.add("ok", "vm.max_map_count suffisant")
    except (OSError, ValueError):
        pass
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        if hard < 524288:
            rep.add("warn", f"Limite de fichiers ouverts = {hard} : esync désactivé (perte de perfs).")
            rep.fixes.append("echo 'DefaultLimitNOFILE=1024:524288' | sudo tee -a /etc/systemd/system.conf  # puis redémarrer")
    except Exception:
        pass


def vtuple(s):
    """'25.1.3' -> (25, 1, 3)"""
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3]) if s else ()


def mesa_version():
    out = run_cmd(["vulkaninfo", "--summary"]) + run_cmd(["glxinfo", "-B"])
    m = re.search(r"Mesa (\d+\.\d+(?:\.\d+)?)", out)
    if m:
        return m.group(1)
    for cmd in (["rpm", "-q", "--qf", "%{VERSION}", "mesa-vulkan-drivers"],
                ["pacman", "-Q", "mesa"],
                ["dpkg-query", "-W", "-f=${Version}", "mesa-vulkan-drivers"]):
        m = re.search(r"(\d+\.\d+(?:\.\d+)?)", run_cmd(cmd))
        if m:
            return m.group(1)
    return None


def check_versions(rep, fam):
    """Ajuste les réglages selon les versions réellement installées."""
    s = rep.sys
    s["kernel"] = vtuple(platform.release())[:2]

    # --- Synchronisation des threads : ntsync (noyau 6.14+) > fsync > esync
    if s["kernel"] >= (6, 14):
        if os.path.exists("/dev/ntsync"):
            rep.add("ok", f"Noyau {s['kernel'][0]}.{s['kernel'][1]} avec ntsync : meilleure synchro possible, activée.")
            rep.env["PROTON_USE_NTSYNC"] = "1"
            rep.env["WINENTSYNC"] = "1"
        else:
            rep.add("warn", "Le noyau supporte ntsync mais le module n'est pas chargé (perte de perfs CPU).")
            rep.fixes.append("echo ntsync | sudo tee /etc/modules-load.d/ntsync.conf && sudo modprobe ntsync")
    else:
        rep.add("info", f"Noyau {s['kernel'][0]}.{s['kernel'][1]} : fsync/esync utilisés (ntsync demande 6.14+).")

    # --- Mesa (AMD / Intel)
    if any(v in ("AMD", "Intel") for v in s["vendors"]):
        s["mesa"] = mesa_version()
        if s["mesa"]:
            mv = vtuple(s["mesa"])
            if mv < (24, 0):
                rep.add("warn", f"Mesa {s['mesa']} ancien : jeux DX12 / ray tracing instables. Recommandé : 24.0+.")
            else:
                rep.add("ok", f"Mesa {s['mesa']}")

    # --- NVIDIA + Wayland : explicit sync nécessaire (pilote 555+)
    if s["nvidia"] and os.environ.get("XDG_SESSION_TYPE") == "wayland" and s["nvidia"] < 555:
        rep.add("warn", f"NVIDIA {s['nvidia']} sous Wayland : scintillements probables. Mettre à jour en 555+ ou utiliser X11.")

    # --- Version de Wine
    w = run_cmd(["wine", "--version"]) if shutil.which("wine") else ""
    if w:
        s["wine"] = w.strip()
        if vtuple(w) and vtuple(w)[0] < 9:
            rep.add("warn", f"{s['wine']} est ancien : beaucoup de correctifs manquent. Proton ou Wine 9+ recommandé.")


PROTON_DIR = os.path.expanduser("~/.local/share/Steam/compatibilitytools.d")
GE_API = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases?per_page=60"
RT4_APPID = "4183110"     # environnement d'exécution exigé par Proton 11+ (les versions <= 10 utilisent « sniper »)


def umu_supports_rt4():
    """Le umu installé connaît-il l'environnement d'exécution de Proton 11+ ?"""
    try:
        import importlib.util
        spec = importlib.util.find_spec("umu")
        root = os.path.dirname(spec.origin) if spec and spec.origin else None
    except Exception:
        root = None
    if not root:
        return False
    for fn in glob.glob(os.path.join(root, "*.py")):
        try:
            if RT4_APPID in open(fn, errors="ignore").read():
                return True
        except OSError:
            pass
    return False


def proton_usable(path, rt4):
    """Ce Proton peut-il tourner avec le umu installé ?"""
    try:
        manifest = open(os.path.join(path, "toolmanifest.vdf"), errors="ignore").read()
    except OSError:
        return True
    return rt4 or RT4_APPID not in manifest


def ensure_proton(log=print):
    """Renvoie le chemin d'un Proton utilisable ; télécharge le dernier GE-Proton si aucun n'est installé.
    Le téléchargement est vérifié (SHA-512 publié avec la version) avant d'être extrait."""
    import hashlib, tarfile, urllib.request
    rt4 = umu_supports_rt4()
    found = [p for p in find_protons() if proton_usable(p, rt4)]
    if found:
        return found[0]
    try:
        req = urllib.request.Request(GE_API, headers={"User-Agent": "exedoctor"})
        releases = json.load(urllib.request.urlopen(req, timeout=30))
        if not rt4:
            log("Le launcher umu installé est ancien : choix d'un Proton 10 (compatible).")
            def major(tag):
                m = re.search(r"Proton(\d+)", tag)
                return int(m.group(1)) if m else 99
            releases = [r for r in releases if major(r["tag_name"]) <= 10]
        rel = next((r for r in releases if not r.get("prerelease")), None)
        if not rel:
            log("Aucune version de Proton compatible trouvée.")
            return None
        assets = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
        tar = next((n for n in assets if n.endswith("x86_64.tar.gz")), None) or \
              next((n for n in assets if n.endswith(".tar.gz") and "aarch64" not in n), None)
        if not tar:
            log("Aucune archive Proton trouvée dans la dernière version.")
            return None
        base = tar[:-len(".tar.gz")]
        sums = urllib.request.urlopen(assets[base + ".sha512sum"], timeout=30).read().decode().split()[0]
        os.makedirs(PROTON_DIR, exist_ok=True)
        tmp = os.path.join(PROTON_DIR, tar + ".part")
        log(f"Téléchargement de {rel['tag_name']}...")
        h = hashlib.sha512()
        with urllib.request.urlopen(assets[tar], timeout=60) as r, open(tmp, "wb") as f:
            total, done, last = int(r.headers.get("Content-Length", 0)), 0, -1
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk); h.update(chunk); done += len(chunk)
                pct = done * 100 // total if total else 0
                if pct // 10 != last:
                    last = pct // 10
                    log(f"  {pct} %")
        if h.hexdigest() != sums:
            os.remove(tmp)
            log("Empreinte incorrecte : téléchargement rejeté.")
            return None
        log("Extraction...")
        with tarfile.open(tmp) as t:
            top = t.getnames()[0].split("/")[0]
            try:
                t.extractall(PROTON_DIR, filter="tar")
            except TypeError:          # Python < 3.12
                t.extractall(PROTON_DIR)
        os.remove(tmp)
        path = os.path.join(PROTON_DIR, top)
        return path if os.path.exists(os.path.join(path, "proton")) else None
    except Exception as e:
        log(f"Téléchargement de Proton impossible : {e}")
        return None


def find_protons():
    home = os.path.expanduser("~")
    pats = [f"{home}/.steam/steam/compatibilitytools.d/*",
            f"{home}/.local/share/Steam/compatibilitytools.d/*",
            f"{home}/.steam/steam/steamapps/common/Proton*",
            f"{home}/.local/share/Steam/steamapps/common/Proton*"]
    found = {os.path.realpath(p) for pat in pats for p in glob.glob(pat)
             if os.path.exists(os.path.join(p, "proton"))}     # realpath : ~/.steam/steam est un lien
    return sorted(found, reverse=True)


# ---------------------------------------------------------------------------
# 2. Analyse du .exe (lecture de l'en-tête PE, sans l'exécuter)
# ---------------------------------------------------------------------------
def parse_pe(path):
    """Lit l'en-tête PE sans charger tout le fichier en mémoire (un installateur
    de jeu peut peser plusieurs Go : sur un PC modeste, le lire en entier
    ferait swapper toute la machine)."""
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size == 0:
            raise ValueError("ce n'est pas un exécutable Windows (fichier vide)")
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return _lire_pe(data)


def _lire_pe(data):
    if data[:2] != b"MZ":
        raise ValueError("ce n'est pas un exécutable Windows (signature MZ absente)")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("en-tête PE invalide")
    machine, nsec = struct.unpack_from("<HH", data, pe + 4)
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    is64 = magic == 0x20B
    subsystem = struct.unpack_from("<H", data, opt + 68)[0]
    dd = opt + (112 if is64 else 96)
    ndd = struct.unpack_from("<I", data, dd - 4)[0]

    sections = []
    for i in range(nsec):
        s = opt + opt_size + i * 40
        name = data[s:s + 8].rstrip(b"\0").decode(errors="ignore")
        vsize, vaddr, rsize, raddr = struct.unpack_from("<IIII", data, s + 8)
        sections.append((name, vaddr, max(vsize, rsize), raddr))

    def rva2off(rva):
        for _, va, sz, ra in sections:
            if va <= rva < va + sz:
                return rva - va + ra
        return None

    def cstr(off):
        end = data.find(b"\0", off)
        return data[off:end].decode(errors="ignore")

    imports = []
    if ndd > 1:
        irva = struct.unpack_from("<I", data, dd + 8)[0]
        off = rva2off(irva) if irva else None
        while off is not None and off + 20 <= len(data):
            name_rva = struct.unpack_from("<I", data, off + 12)[0]
            if name_rva == 0:
                break
            noff = rva2off(name_rva)
            if noff:
                imports.append(cstr(noff).lower())
            off += 20
    if ndd > 13:  # imports différés
        drva = struct.unpack_from("<I", data, dd + 13 * 8)[0]
        off = rva2off(drva) if drva else None
        while off is not None and off + 32 <= len(data):
            name_rva = struct.unpack_from("<I", data, off + 4)[0]
            if name_rva == 0:
                break
            noff = rva2off(name_rva)
            if noff:
                imports.append(cstr(noff).lower())
            off += 32

    clr = ndd > 14 and struct.unpack_from("<I", data, dd + 14 * 8)[0] != 0
    return {"machine": machine, "is64": is64, "subsystem": subsystem,
            "imports": sorted(set(imports)), "dotnet": clr, "raw": bytes(data[:2_000_000])}


# Signatures d'anti-cheat (fichiers dans le dossier du jeu) -> (nom, bloquant ?)
ANTICHEATS = [
    (r"vgk\.sys|vgc\.exe|riot vanguard", "Riot Vanguard", True),
    (r"faceit", "FACEIT", True),
    (r"mhyprot|hoyokprotect", "HoYoverse kernel AC", True),
    (r"xigncode|x3\.xem", "XIGNCODE3", True),
    (r"gameguard|npgg|nprotect", "nProtect GameGuard", True),
    (r"ricochet|randgrid\.sys", "Ricochet (Call of Duty)", True),
    (r"javelin", "EA Javelin", True),
    (r"easyanticheat", "Easy Anti-Cheat", None),     # None = dépend de l'éditeur
    (r"battleye|beservice|beclient", "BattlEye", None),
]

# DLL importée -> (verbe winetricks ou None, explication)
DEPS = {
    "msvcp140.dll": ("vcrun2022", "Visual C++ 2015-2022"),
    "vcruntime140.dll": ("vcrun2022", "Visual C++ 2015-2022"),
    "vcruntime140_1.dll": ("vcrun2022", "Visual C++ 2015-2022"),
    "msvcp120.dll": ("vcrun2013", "Visual C++ 2013"),
    "msvcr120.dll": ("vcrun2013", "Visual C++ 2013"),
    "msvcp110.dll": ("vcrun2012", "Visual C++ 2012"),
    "msvcr110.dll": ("vcrun2012", "Visual C++ 2012"),
    "msvcp100.dll": ("vcrun2010", "Visual C++ 2010"),
    "msvcr100.dll": ("vcrun2010", "Visual C++ 2010"),
    "msvcp90.dll": ("vcrun2008", "Visual C++ 2008"),
    "msvcr90.dll": ("vcrun2008", "Visual C++ 2008"),
    "xinput1_3.dll": ("xinput", "XInput (manettes)"),
    "xaudio2_7.dll": ("xact", "XAudio2 ancien"),
    "x3daudio1_7.dll": ("xact", "X3DAudio"),
    "d3dcompiler_43.dll": ("d3dcompiler_43", "compilateur de shaders DX ancien"),
    "d3dcompiler_47.dll": ("d3dcompiler_47", "compilateur de shaders DX"),
    "physxloader.dll": ("physx", "NVIDIA PhysX"),
    "mfplat.dll": (None, "Media Foundation (vidéos) : Proton-GE recommandé"),
    "mf.dll": (None, "Media Foundation (vidéos) : Proton-GE recommandé"),
}


def is_msi(path):
    return path.lower().endswith(".msi")


def analyze_exe(path, rep):
    if is_msi(path):
        try:
            with open(path, "rb") as f:
                ok = f.read(8) == bytes.fromhex("d0cf11e0a1b11ae1")
        except OSError as e:
            rep.add("bad", f"Analyse impossible : {e}")
            rep.blocking = True
            return
        if not ok:
            rep.add("bad", "Ce fichier .msi n'est pas un paquet d'installation Windows valide.")
            rep.blocking = True
            return
        rep.add("info", f"{os.path.basename(path)} : paquet d'installation Windows (MSI).")
        rep.runner = "wine" if shutil.which("wine") and not shutil.which("umu-run") else "proton"
        rep.add("info", "Moteur recommandé : " + ("Proton (via umu-launcher)" if rep.runner == "proton" else "Wine"))
        return
    try:
        pe = parse_pe(path)
    except struct.error:
        rep.add("bad", "Analyse impossible : le fichier est tronqué ou abîmé (téléchargement incomplet ?).")
        rep.blocking = True
        return
    except FileNotFoundError:
        rep.add("bad", "Analyse impossible : le fichier n'existe plus.")
        rep.blocking = True
        return
    except PermissionError:
        rep.add("bad", "Analyse impossible : le fichier n'est pas lisible (droits insuffisants).")
        rep.blocking = True
        return
    except (OSError, ValueError) as e:
        rep.add("bad", f"Analyse impossible : {e}")
        rep.blocking = True
        return
    raw, imps = pe["raw"], pe["imports"]
    folder = os.path.dirname(os.path.abspath(path))
    rep.add("info", f"{os.path.basename(path)} : {'64' if pe['is64'] else '32'} bits, "
                    f"{'application graphique' if pe['subsystem'] == 2 else 'console' if pe['subsystem'] == 3 else 'sous-système ' + str(pe['subsystem'])}")
    if pe["machine"] == 0xAA64:
        rep.add("bad", "Exécutable ARM64 Windows : non supporté par Wine sur PC x86.")
        rep.blocking = True

    # --- Type de programme : installateur ?
    if b"Inno Setup" in raw[:2_000_000]:
        rep.add("info", "Installateur Inno Setup : fonctionne en général très bien.")
    elif b"Nullsoft" in raw[:2_000_000] or b"NSIS" in raw[:2_000_000]:
        rep.add("info", "Installateur NSIS : fonctionne en général très bien.")
    elif any(i.startswith("msi.dll") for i in imps):
        rep.add("info", "Installateur MSI.")

    # --- API graphique
    gfx = []
    if "d3d12.dll" in imps or "d3d12core.dll" in imps: gfx.append("DirectX 12 (VKD3D-Proton)")
    if "d3d11.dll" in imps: gfx.append("DirectX 11 (DXVK)")
    if "d3d10.dll" in imps or "d3d10_1.dll" in imps: gfx.append("DirectX 10 (DXVK)")
    if "d3d9.dll" in imps: gfx.append("DirectX 9 (DXVK)")
    if "d3d8.dll" in imps: gfx.append("DirectX 8 (DXVK d8vk)")
    if "ddraw.dll" in imps: gfx.append("DirectDraw (très ancien)")
    if "opengl32.dll" in imps: gfx.append("OpenGL (natif)")
    if "vulkan-1.dll" in imps: gfx.append("Vulkan (natif)")
    if gfx:
        rep.add("info", "Graphismes : " + ", ".join(gfx))
        rep.sys["uses_3d"] = True
    is_game = bool(gfx) or any(re.search(r"unity|unreal|steam_api|xinput", i) for i in imps) \
        or os.path.exists(os.path.join(folder, "UnityPlayer.dll")) \
        or glob.glob(os.path.join(folder, "*", "Binaries", "Win64"))
    if "ddraw.dll" in imps:
        rep.add("warn", "DirectDraw : si l'écran est noir ou lent, essayer le wrapper cnc-ddraw.")
    if is_game and rep.sys["nvidia"]:
        rep.env["PROTON_ENABLE_NVAPI"] = "1"   # DLSS / Reflex sur cartes NVIDIA
        rep.env["DXVK_ENABLE_NVAPI"] = "1"
        rep.add("info", "Carte NVIDIA : DLSS et Reflex activés pour ce jeu.")
    # --- Moteur
    if os.path.exists(os.path.join(folder, "UnityPlayer.dll")):
        rep.add("info", "Moteur Unity détecté.")
    if glob.glob(os.path.join(folder, "**", "*-Win64-Shipping.exe"), recursive=True) or "Win64-Shipping" in path:
        rep.add("info", "Moteur Unreal détecté.")

    # --- .NET
    if pe["dotnet"] or "mscoree.dll" in imps:
        rep.add("warn", "Programme .NET : Wine Mono suffit souvent, sinon installer dotnet48.")
        rep.verbs.add("dotnet48")
        rep.verbs.add("corefonts")

    # --- Dépendances connues
    seen = {}
    for dll in imps:
        if dll in DEPS:
            verb, why = DEPS[dll]
            if verb:
                rep.verbs.add(verb)
            seen.setdefault((verb, why), []).append(dll)
    for (verb, why), dlls in seen.items():
        rep.add("info", f"Dépendance {why} ({', '.join(dlls)})" + (f" -> winetricks {verb}" if verb else ""))
    for dll in sorted(glob.glob(os.path.join(folder, "*.dll"))):
        low = os.path.basename(dll).lower()
        if low.startswith("d3dx9_"):
            rep.verbs.add("d3dx9")
    if any(i.startswith("d3dx9_") for i in imps):
        rep.verbs.add("d3dx9")

    # --- Anti-cheat (dans tout le dossier du jeu, 3 niveaux max)
    names = []
    base_depth = folder.rstrip(os.sep).count(os.sep)
    for root, dirs, files in os.walk(folder):
        if root.count(os.sep) - base_depth >= 3:
            dirs[:] = []
        names.extend((root + "/" + n).lower() for n in dirs + files)
        if len(names) > 20000:
            break
    blob = "\n".join(names) + "\n" + " ".join(imps)
    for pat, ac, blocking in ANTICHEATS:
        if re.search(pat, blob):
            if blocking:
                rep.add("bad", f"Anti-cheat {ac} détecté : bloque Linux au niveau noyau, le jeu en ligne ne fonctionnera pas.")
                rep.blocking = True
            else:
                rep.add("warn", f"Anti-cheat {ac} détecté : marche seulement si l'éditeur a activé le support Linux. "
                                "Vérifier sur areweanticheatyet.com.")
                rep.runner = "proton"   # le runtime EAC/BattlEye n'existe que dans Proton

    # --- Lanceurs connus
    lname = os.path.basename(path).lower()
    LAUNCHERS = {
        "battle.net": ("Battle.net", "Proton-GE ; si écran blanc : désactiver l'accélération matérielle dans ses options."),
        "eaapp": ("EA App", "Proton-GE récent obligatoire ; l'ancien Origin ne marche plus."),
        "ubisoftconnect": ("Ubisoft Connect", "Proton-GE ; lancer en mode hors ligne si la connexion boucle."),
        "uplay": ("Ubisoft Connect", "Proton-GE ; lancer en mode hors ligne si la connexion boucle."),
        "rockstar": ("Rockstar Launcher", "Proton-GE ; GTA Online reste bloqué (BattlEye non activé pour Linux)."),
        "epicgames": ("Epic Games Launcher", "Préférer Heroic Games Launcher, natif Linux."),
        "riotclient": ("Riot Client", "League of Legends / Valorant : Vanguard bloque Linux."),
    }
    for key, (n, tip) in LAUNCHERS.items():
        if key in lname.replace(" ", "").replace("-", ""):
            rep.add("info", f"Launcher {n} reconnu : {tip}")
            rep.runner = "proton"

    if rep.runner is None:
        rep.runner = "proton" if is_game else "wine"
    if rep.runner == "wine" and not rep.sys.get("has_wine", True) and rep.sys.get("has_umu"):
        rep.runner = "proton"   # pas de Wine système (cas de Bazzite) : Proton sait aussi lancer les logiciels
    if is_game and rep.sys.get("software_vulkan"):
        rep.add("bad", "Ce programme utilise la 3D mais aucune carte graphique utilisable n'est disponible.")
    rep.add("info", "Moteur recommandé : " + ("Proton (via umu-launcher)" if rep.runner == "proton" else "Wine"))


# ---------------------------------------------------------------------------
# 3. Préparation d'un préfixe corrigé et lancement
# ---------------------------------------------------------------------------
def slug(path):
    return re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(path))[0].lower()).strip("-") or "app"


PREFIX_ROOT = "~/.local/share/exedoctor/prefixes"


def prefix_for(path):
    """Préfixe du programme. Un programme déjà installé dans un préfixe y reste."""
    root = os.path.realpath(os.path.expanduser(PREFIX_ROOT))
    real = os.path.realpath(path)
    if real.startswith(root + os.sep):
        return os.path.join(root, real[len(root) + 1:].split(os.sep)[0])
    return os.path.join(root, slug(path))


def lnk_target(lnk):
    """Chemin Windows visé par un raccourci .lnk, ou None."""
    try:
        with open(lnk, "rb") as f:
            d = f.read()
        if len(d) < 78 or struct.unpack_from("<I", d, 0)[0] != 0x4C:
            return None
        flags = struct.unpack_from("<I", d, 0x14)[0]
        off = 76
        if flags & 1:                                   # liste d'identifiants
            off += 2 + struct.unpack_from("<H", d, off)[0]
        if flags & 2:                                   # bloc LinkInfo
            hdr = struct.unpack_from("<I", d, off + 4)[0]
            if hdr >= 0x24:
                o = off + struct.unpack_from("<I", d, off + 28)[0]
                end = o
                while d[end:end + 2] not in (b"\0\0", b""):
                    end += 2
                t = d[o:end].decode("utf-16-le", "replace")
            else:
                o = off + struct.unpack_from("<I", d, off + 16)[0]
                t = d[o:d.index(b"\0", o)].decode("cp1252", "replace")
            if t:
                return t
        m = re.search(rb"(?:[A-Za-z]\0:\0\\\0(?:[^\0]\0)+?\.\0e\0x\0e\0)", d)
        if m:
            return m.group(0).decode("utf-16-le", "replace")
        m = re.search(rb"[A-Za-z]:\\[^\0]+?\.exe", d)
        return m.group(0).decode("cp1252", "replace") if m else None
    except (OSError, ValueError, struct.error):
        return None


def win_to_linux(prefix, win):
    """Traduit un chemin Windows du disque C vers le fichier réel du préfixe, sans tenir compte de la casse."""
    if not re.match(r"^[cC]:\\", win or ""):
        return None
    cur = os.path.join(prefix, "drive_c")
    for part in [x for x in win[3:].split("\\") if x]:
        try:
            names = os.listdir(cur)
        except OSError:
            return None
        hit = part if part in names else next((n for n in names if n.lower() == part.lower()), None)
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur if os.path.isfile(cur) else None


def extract_icon(exe, name, out_dir=None):
    """Icône du programme en PNG (si icoutils est présent), sinon None."""
    wrestool, icotool = shutil.which("wrestool"), shutil.which("icotool")
    if not (wrestool and icotool):
        return None
    out_dir = out_dir or os.path.expanduser("~/.local/share/icons/hicolor/256x256/apps")
    tmp = tempfile.mkdtemp(prefix="exedoctor-")
    try:
        ico = os.path.join(tmp, "a.ico")
        subprocess.run([wrestool, "-x", "-t", "14", "-o", ico, exe], capture_output=True, timeout=30)
        if not os.path.isfile(ico) or os.path.getsize(ico) == 0:
            return None
        subprocess.run([icotool, "-x", "-o", tmp, ico], capture_output=True, timeout=30)
        pngs = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.endswith(".png")]
        if not pngs:
            return None
        os.makedirs(out_dir, exist_ok=True)
        dest = os.path.join(out_dir, name + ".png")
        shutil.copyfile(max(pngs, key=os.path.getsize), dest)
        return dest
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


SKIP_SHORTCUT = re.compile(r"unins|d[ée]sinstall|remove|readme|lisez|licen[cs]e|help|aide|website|site web", re.I)


def create_shortcuts(prefix):
    """Ajoute au menu des applications les programmes installés dans le préfixe.
    Renvoie la liste des noms nouvellement ajoutés."""
    apps = os.path.expanduser("~/.local/share/applications")
    me = shutil.which("exedoctor") or os.path.abspath(__file__)
    tag = os.path.basename(prefix)
    added, seen = [], set()
    lnks = []
    for sub in ("ProgramData/Microsoft/Windows/Start Menu", "users"):
        for root, _dirs, files in os.walk(os.path.join(prefix, "drive_c", sub)):
            if sub == "users" and not re.search(r"Start Menu|Desktop|Bureau", root):
                continue
            lnks += [os.path.join(root, f) for f in files if f.lower().endswith(".lnk")]
    for lnk in sorted(lnks):
        name = os.path.splitext(os.path.basename(lnk))[0]
        target = win_to_linux(prefix, lnk_target(lnk))
        if not target or not target.lower().endswith(".exe") or target in seen:
            continue
        if SKIP_SHORTCUT.search(name) or SKIP_SHORTCUT.search(os.path.basename(target)):
            continue
        seen.add(target)
        ident = f"aetheros-{tag}-{slug(name)}"
        desktop = os.path.join(apps, ident + ".desktop")
        if os.path.exists(desktop):
            continue
        icon = extract_icon(target, ident) or "application-x-ms-dos-executable"
        quoted = target.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
        os.makedirs(apps, exist_ok=True)
        with open(desktop, "w") as f:
            f.write("[Desktop Entry]\nType=Application\n"
                    f"Name={name}\nComment=Programme Windows\n"
                    f'Exec="{me}" run -y "{quoted}"\n'
                    f"Icon={icon}\nTerminal=false\nCategories=Utility;\n"
                    f"StartupWMClass={os.path.basename(target).lower()}\n"
                    f"X-AetherOS-Prefix={prefix}\n")
        os.chmod(desktop, 0o755)
        added.append(name)
    return added


SANDBOX_ROOT = "~/.local/share/exedoctor/bac-a-sable"


def sandbox_available():
    return platform.system() == "Linux" and bool(shutil.which("bwrap"))


def sandbox_wrap(cmd, prefix, path, network=False):
    """Enveloppe une commande dans un bac à sable (bubblewrap) : tout le système en lecture seule,
    dossier personnel remplacé par un dossier vide, seul l'environnement du programme est modifiable,
    réseau coupé sauf demande. L'affichage, le son et la carte graphique restent accessibles."""
    home = os.path.expanduser("~")
    w = ["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--proc", "/proc",
         "--tmpfs", "/tmp", "--tmpfs", home, "--die-with-parent", "--unshare-pid", "--unshare-ipc"]
    if os.path.isdir("/tmp/.X11-unix"):
        w += ["--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix"]
    w += ["--bind", prefix, prefix]
    # composants de Proton (lecture seule, sauf le moteur umu qui se met à jour)
    for d in ("~/.local/share/Steam/compatibilitytools.d", "~/.steam", "~/.local/share/Steam/steamapps/common"):
        d = os.path.expanduser(d)
        if os.path.exists(d):
            w += ["--ro-bind", d, d]
    umu = os.path.expanduser("~/.local/share/umu")
    if os.path.isdir(umu):
        w += ["--bind", umu, umu]
    dossier = os.path.dirname(os.path.abspath(path))
    if dossier.startswith(home):
        w += ["--ro-bind", dossier, dossier]
    if not network:
        w += ["--unshare-net"]
    return w + ["--"] + cmd


def prepare_and_run(path, rep, dry=False, assume_yes=False, log=None, sandbox=False, network=False):
    if platform.system() != "Linux":
        print(c("33", "Le mode 'run' ne fonctionne que sous Linux."))
        return 1
    if rep.blocking and not assume_yes:
        if input("Un problème bloquant a été détecté. Lancer quand même ? [o/N] ").lower() not in ("o", "oui", "y"):
            return 1
    prefix = prefix_for(path)
    if sandbox:     # environnement à part, jeté à volonté : le programme ne voit rien d'autre
        prefix = os.path.join(os.path.expanduser(SANDBOX_ROOT), slug(path))
    os.makedirs(prefix, exist_ok=True)
    recipe = os.path.join(prefix, "exedoctor.json")
    saved = load_corrections(recipe)
    if saved and not rep.corrections:
        rep.corrections = saved
        if log:
            log("Réglages qui ont déjà fonctionné pour ce programme : repris.")
    apply_corrections(rep, rep.corrections)
    env = dict(os.environ, WINEPREFIX=prefix, **rep.env)
    umu = shutil.which("umu-run")

    if rep.runner == "proton" and umu:
        env.setdefault("GAMEID", "umu-default")    # umu applique les correctifs connus si un ID est trouvé
        if rep.corrections.get("proton") and os.path.exists(os.path.join(rep.corrections["proton"], "proton")):
            env["PROTONPATH"] = rep.corrections["proton"]
        if "PROTONPATH" not in env:
            rt4 = umu_supports_rt4()
            def both(m):
                print(m)
                if log:
                    log(m)
            proton = ([p for p in find_protons() if proton_usable(p, rt4)] or [None])[0] if dry else ensure_proton(both)
            if proton:
                env["PROTONPATH"] = proton
            elif dry:
                print("Proton : aucun installé, le dernier GE-Proton sera téléchargé au premier lancement.")
                env["PROTONPATH"] = "GE-Proton"
            else:
                print(c("31", "Aucun Proton disponible : lancement impossible."))
                return 2
        print(f"Proton : {os.path.basename(env['PROTONPATH'])}")
        base = [umu]
    else:
        if rep.runner == "proton":
            print(c("33", "umu-launcher absent : repli sur Wine."))
        base = [shutil.which("wine") or "wine"]

    steps = []
    if rep.verbs:
        if umu and base[0] == umu:
            steps.append(base + ["winetricks", "-q"] + sorted(rep.verbs))
        elif shutil.which("winetricks"):
            steps.append(["winetricks", "-q"] + sorted(rep.verbs))
        else:
            print(c("33", "winetricks absent : dépendances non installées : " + " ".join(sorted(rep.verbs))))
    launcher = ["gamemoderun"] if shutil.which("gamemoderun") and rep.runner == "proton" else []
    if rep.sys.get("uses_3d") and carte_dediee_voulue():
        # PC à deux cartes graphiques (portables) : le jeu part sur la carte dédiée
        launcher = ["switcherooctl", "launch"] + launcher
        if log:
            log("Jeu lancé sur la carte graphique dédiée.")
    target = [os.path.abspath(path)] + list(rep.args)
    if is_msi(path):
        target = ["msiexec", "/i", os.path.basename(path)]    # le dossier courant est celui du fichier
    steps.append(launcher + base + target)
    if sandbox:
        steps = [sandbox_wrap(st, prefix, path, network) for st in steps]

    # sauvegarde de la recette pour relancer sans refaire l'analyse (les réglages mémorisés sont gardés)
    with open(recipe, "w") as f:
        json.dump({"exe": os.path.abspath(path), **rep.to_dict(), "corrections": saved or {}},
                  f, indent=2, ensure_ascii=False)
    rep.sys["proton_used"] = env.get("PROTONPATH", "")

    print(f"\nPréfixe : {prefix}")
    for s in steps:
        print("  $ " + " ".join(s))
    if dry:
        return 0
    code = 0
    cwd = os.path.dirname(os.path.abspath(path))
    for s in steps:
        if s is steps[-1]:
            if log:
                log("Lancement du programme.")
            code = run_logged(s, env, cwd, prefix, rep)
        else:
            code = subprocess.run(s, env=env, cwd=cwd).returncode
        if code != 0 and s is not steps[-1]:
            print(c("33", f"Étape échouée (code {code}), on continue."))
    if code != 0:
        print(c("31", f"Le programme s'est terminé avec une erreur (code {code})."))
    try:
        added = [] if sandbox else create_shortcuts(prefix)     # rien dans le menu depuis le bac à sable
    except OSError:
        added = []
    for n in added:
        msg = f"{n} ajouté au menu des applications."
        print(msg)
        if log:
            log(msg)
    return code


def run_logged(cmd, env, cwd, prefix, rep):
    """Lance le programme en gardant son journal (prefix/journaux/) et ses lignes d'erreur."""
    dossier = os.path.join(prefix, "journaux")
    os.makedirs(dossier, exist_ok=True)
    journaux = sorted(glob.glob(os.path.join(dossier, "*.log")))
    for vieux in journaux[:-9]:                  # on garde les dix derniers
        try:
            os.remove(vieux)
        except OSError:
            pass
    rep.last_logfile = os.path.join(dossier, time.strftime("%Y%m%d-%H%M%S") + ".log")
    important = deque(maxlen=400)
    fin = deque(maxlen=60)
    debut = time.monotonic()
    try:
        with open(rep.last_logfile, "w", encoding="utf-8", errors="replace") as journal:
            journal.write("$ " + " ".join(cmd) + "\n")
            p = subprocess.Popen(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, errors="replace", bufsize=1)
            for ligne in p.stdout:
                journal.write(ligne)
                fin.append(ligne.rstrip())
                if re.search(r"\berr:|\bwine: |Unhandled|exception|not found|failed|error|DXVK|vkd3d|"
                             r"EasyAntiCheat|BattlEye|Out of memory|Segmentation", ligne, re.I):
                    if not ligne.startswith("fixme:"):
                        important.append(ligne.rstrip())
            code = p.wait()
    except OSError as e:
        important.append(f"lancement impossible : {e}")
        code = 127
    rep.last_duration = time.monotonic() - debut
    rep.last_log = list(important) + ["--- fin du journal ---"] + list(fin)
    return code


# ---------------------------------------------------------------------------
# 4. Diagnostic après plantage : explication en clair, nouvel essai, mémorisation
# ---------------------------------------------------------------------------
# Un programme qui a tourné au moins ce temps puis s'est arrêté a été fermé normalement.
DUREE_NORMALE = 60

# DLL Windows manquantes -> composant à installer dans l'environnement du programme
DLL_COMPOSANTS = {
    "d3dx9_": "d3dx9", "d3dx10": "d3dx10", "d3dx11": "d3dx11_43", "d3dcompiler_47": "d3dcompiler_47",
    "d3dcompiler_43": "d3dcompiler_43", "xinput1_": "xinput", "xaudio2_": "xact", "x3daudio": "xact",
    "msvcp140": "vcrun2022", "vcruntime140": "vcrun2022", "msvcp120": "vcrun2013", "msvcr120": "vcrun2013",
    "msvcp110": "vcrun2012", "msvcr110": "vcrun2012", "msvcp100": "vcrun2010", "msvcr100": "vcrun2010",
    "msvcp90": "vcrun2008", "msvcr90": "vcrun2008", "msvcp80": "vcrun2005", "msvcr80": "vcrun2005",
    "mfc140": "vcrun2022", "mfc42": "mfc42", "physx": "physx", "dotnet": "dotnet48", "mscoree": "dotnet48",
    "msxml3": "msxml3", "msxml6": "msxml6", "gdiplus": "gdiplus", "quartz": "quartz", "wmp": "wmp11",
    "vb6": "vb6run", "msvbvm60": "vb6run", "atl100": "vcrun2010", "atl110": "vcrun2012", "atl140": "vcrun2022",
}


def help_links(path):
    """Pages d'aide où d'autres joueurs ont souvent déjà trouvé la solution."""
    nom = pe_string(path, "ProductName") or pe_string(path, "FileDescription") or \
        os.path.splitext(os.path.basename(path))[0]
    q = urllib.parse.quote(nom)
    return [("ProtonDB", f"https://www.protondb.com/search?q={q}"),
            ("PCGamingWiki", f"https://www.pcgamingwiki.com/w/index.php?search={q}"),
            ("WineHQ", f"https://appdb.winehq.org/objectManager.php?sClass=application&sTitle={q}")]


def autre_proton(actuel):
    """Une autre version de Proton déjà installée que celle qui vient d'échouer."""
    rt4 = umu_supports_rt4()
    for p in find_protons():
        if os.path.realpath(p) != os.path.realpath(actuel or "") and proton_usable(p, rt4):
            return p
    return ""


def mode_windows_pret():
    """Le mode Windows intégré (machine virtuelle) est installé sur ce compte."""
    conf = os.path.expanduser("~/.local/share/aetheros/mode-windows/config.json")
    return bool(shutil.which("aetheros-mode-windows")) and sec_load(conf, {}).get("installe") is True


def diagnose(path, rep, code, deja_essaye=()):
    """Lit le journal du dernier lancement. Rend un dict :
    titre, explication (français clair), changements (env / verbs / proton) à essayer, liens d'aide."""
    texte = "\n".join(rep.last_log)
    bas = texte.lower()
    d = {"titre": "Le programme s'est arrêté sur une erreur", "explication": "", "changements": {},
         "action": "", "liens": help_links(path), "code": code}

    def proposer(cle, explication, action, **changements):
        d["explication"] = explication
        if cle not in deja_essaye and changements:
            d["changements"] = dict(changements, cle=cle)
            d["action"] = action
        return d

    # Anti-triche : rien à corriger côté Linux
    if re.search(r"easyanticheat|battleye|vanguard|vgk\.sys|faceit|nprotect|xigncode", bas):
        return proposer("anticheat", "Le programme est protégé par un anti-triche qui refuse de démarrer sous "
                        "Linux. Si l'éditeur n'a pas activé la compatibilité Linux, il faut le lancer sous Windows : "
                        "le mode Windows intégré (Paramètres > Programmes Windows) ou « Redémarrer sous Windows ».", "")

    # DLL Windows manquante
    manquantes = re.findall(r"library ([\w.\-]+\.dll) .*?not found", bas) + \
        re.findall(r"could not load ([\w.\-]+\.dll)", bas) + re.findall(r"([\w.\-]+\.dll) not found", bas)
    verbs = []
    for dll in dict.fromkeys(manquantes):
        for debut, verb in DLL_COMPOSANTS.items():
            if dll.startswith(debut) and verb not in rep.verbs:
                verbs.append(verb)
                break
    if verbs:
        return proposer("verbs:" + ",".join(sorted(verbs)),
                        "Il manquait un composant Windows dont le programme a besoin ("
                        + ", ".join(dict.fromkeys(manquantes)) + ").",
                        "installation de " + ", ".join(sorted(set(verbs))), verbs=sorted(set(verbs)))
    if manquantes:
        d["explication"] = ("Il manque un fichier du programme ou de Windows : " + ", ".join(dict.fromkeys(manquantes))
                            + ". Il est peut-être à côté de l'installateur d'origine, ou le programme est incomplet.")
        return d

    # .NET
    if re.search(r"mscoree|\.net framework|clr error|mono: |system\.io\.filenotfoundexception", bas) \
            and "dotnet48" not in rep.verbs:
        return proposer("dotnet", "Le programme est écrit pour .NET (Microsoft) et la version de remplacement "
                        "fournie n'a pas suffi.", "installation de .NET 4.8", verbs=["dotnet48"])

    # Carte graphique / Vulkan
    if re.search(r"vkcreateinstance|vk_error|no adapters found|failed to create (d3d|vulkan)|"
                 r"dxvk: .*(failed|error)|vkd3d.*(failed|error)|err:d3d", bas):
        return proposer("wined3d", "La traduction des graphismes vers Vulkan (DXVK / VKD3D) a échoué : pilote "
                        "graphique, ou carte trop ancienne pour ce mode.",
                        "graphismes en mode de compatibilité (plus lent, mais plus tolérant)",
                        env={"PROTON_USE_WINED3D": "1"})

    # Vidéos d'introduction (Media Foundation)
    if re.search(r"mfplat|mfreadwrite|media foundation|winegstreamer|gstreamer", bas):
        p = autre_proton(rep.sys.get("proton_used"))
        return proposer("proton-mf", "Le programme lit des vidéos dans un format que cette version de Proton ne "
                        "gère pas (Media Foundation).", "autre version de Proton", proton=p) if p else proposer(
            "mf", "Le programme lit des vidéos dans un format non géré (Media Foundation). Proton-GE le gère "
            "souvent mieux.", "")

    # Mémoire
    if re.search(r"out of memory|cannot allocate|virtualalloc.*failed", bas):
        d["explication"] = "Le programme a manqué de mémoire. Fermez les autres applications puis réessayez."
        return d

    # Plantage générique : autre Proton, puis réglages de secours
    if re.search(r"unhandled (page fault|exception)|segmentation fault|wine: unhandled|backtrace", bas):
        p = autre_proton(rep.sys.get("proton_used"))
        if p and "proton" not in deja_essaye:
            return proposer("proton", "Le programme a planté. Une autre version de Proton corrige souvent ce genre "
                            "de problème.", "autre version de Proton : " + os.path.basename(p), proton=p)
        if "esync" not in deja_essaye:
            return proposer("esync", "Le programme a planté. Certains programmes supportent mal les réglages de "
                            "rapidité de Proton.", "réglages de rapidité désactivés",
                            env={"PROTON_NO_ESYNC": "1", "PROTON_NO_FSYNC": "1", "PROTON_NO_NTSYNC": "1"})
        d["explication"] = ("Le programme a planté et les corrections automatiques n'ont pas suffi. "
                            "Les pages d'aide ci-dessous indiquent souvent le réglage qui marche.")
    return d


def apply_corrections(rep, corr):
    """Ajoute à la configuration les réglages trouvés par le diagnostic (ou mémorisés)."""
    for verb in corr.get("verbs", []):
        rep.verbs.add(verb)
    rep.env.update(corr.get("env", {}))


def load_corrections(recipe):
    try:
        with open(recipe, encoding="utf-8") as f:
            return json.load(f).get("corrections") or {}
    except (OSError, ValueError):
        return {}


def save_corrections(path, corr):
    recipe = os.path.join(prefix_for(path), "exedoctor.json")
    try:
        with open(recipe, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"exe": os.path.abspath(path)}
    data["corrections"] = corr
    with open(recipe, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def run_with_recovery(path, rep, log=None, essais=3, assume_yes=True, sandbox=False, network=False):
    """Lance ; si le programme plante, explique pourquoi, réessaie avec une autre configuration et mémorise
    celle qui marche. Rend (code, diagnostic ou None)."""
    def dire(m):
        print(m)
        if log:
            log(m)
    tentes = []
    diag = None
    for n in range(essais):
        code = prepare_and_run(path, rep, assume_yes=assume_yes, log=log, sandbox=sandbox, network=network)
        if code == 0 or rep.last_duration >= DUREE_NORMALE or not rep.last_log:
            if tentes and not sandbox:
                save_corrections(path, rep.corrections)
                dire("Le programme fonctionne avec ce réglage : il est mémorisé pour les prochains lancements.")
            return code, None
        diag = diagnose(path, rep, code, deja_essaye=tentes)
        if not diag["explication"]:
            # aucune trace d'erreur dans le journal : programme fermé ou annulé par l'utilisateur
            return code, None
        ch = diag["changements"]
        if not ch or n == essais - 1:
            break
        tentes.append(ch["cle"])
        if ch.get("cle") == "proton":
            tentes.append("proton")
        corr = rep.corrections
        corr.setdefault("verbs", [])
        corr["verbs"] = sorted(set(corr["verbs"]) | set(ch.get("verbs", [])))
        corr.setdefault("env", {}).update(ch.get("env", {}))
        if ch.get("proton"):
            corr["proton"] = ch["proton"]
        dire(f"Le programme s'est arrêté. {diag['explication']} Nouvel essai : {diag['action']}.")
    return code, diag


def diagnostic_text(diag):
    """Texte à montrer quand rien n'a marché."""
    lignes = [diag["explication"] or "Le programme s'est arrêté sur une erreur."]
    lignes.append("Aide : " + " · ".join(f"{n} {u}" for n, u in diag["liens"]))
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def verdict(rep):
    if rep.blocking:
        return "bad", "Ce programme ne fonctionnera probablement pas."
    if any(l == "bad" for l, _ in rep.items):
        return "warn", "Des corrections sont nécessaires avant de lancer."
    return "ok", "Prêt à lancer."


def format_report(rep, color=True):
    tag = {"ok": OK, "warn": WARN, "bad": BAD, "info": INFO} if color else \
          {"ok": "OK          ", "warn": "Attention   ", "bad": "Problème    ", "info": "            "}
    out = [tag[level] + msg for level, msg in rep.items]
    if rep.verbs:
        out.append("\nDépendances Windows installées automatiquement : " + " ".join(sorted(rep.verbs)))
    if rep.env:
        out.append("Réglages de lancement : " + " ".join(f"{k}={v}" for k, v in rep.env.items()))
    if rep.fixes:
        out.append("\nCorrections système proposées :")
        out += ["  " + fx for fx in dict.fromkeys(rep.fixes)]
    lvl, txt = verdict(rep)
    out.append("\nVerdict : " + txt)
    return "\n".join(out)


def print_report(rep):
    lvl, _ = verdict(rep)
    text = format_report(rep, color=True)
    head, _, last = text.rpartition("\n")
    print(head + "\n" + c({"ok": "32", "warn": "33", "bad": "31"}[lvl], last))


# ---------------------------------------------------------------------------
# Résumé structuré (pour la fenêtre de compatibilité)
# ---------------------------------------------------------------------------
GPU_WORDS = re.compile(r"GPU|Carte graphique|Vulkan|Mesa|NVIDIA|pilote|3D", re.I)
ENGINE_WORDS = re.compile(r"Proton|Wine|umu|ntsync|fsync|GameMode", re.I)
LEVEL_RANK = {"bad": 3, "warn": 2, "info": 1, "ok": 0}


def pe_string(path, key):
    """Valeur d'une information de version du programme (FileDescription, ProductName...)."""
    try:
        with open(path, "rb") as f:
            raw = f.read(64_000_000)
    except OSError:
        return ""
    needle = key.encode("utf-16-le") + bytes(2)
    i = raw.find(needle)
    if i < 0:
        return ""
    i += len(needle)
    while raw[i:i + 2] == bytes(2) and i < len(raw):
        i += 2
    j = i
    while j < len(raw) and raw[j:j + 2] != bytes(2):
        j += 2
    text = raw[i:j].decode("utf-16-le", "ignore").strip()
    return text if 1 < len(text) < 80 and text.isprintable() else ""


def has_signature(path):
    """Vrai si le programme porte une signature d'éditeur (présence seulement, non vérifiée)."""
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
        pe = struct.unpack_from("<I", head, 0x3C)[0]
        magic = struct.unpack_from("<H", head, pe + 24)[0]
        dirs = pe + 24 + (112 if magic == 0x20B else 96)
        _addr, size = struct.unpack_from("<II", head, dirs + 4 * 8)
        return size > 0
    except (OSError, struct.error):
        return False


def human_size(n):
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n:.0f} {unit}" if unit in ("octets", "Ko") else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024


def gpu_label(rep):
    names = [d for d in rep.sys.get("vk_devices", []) if "llvmpipe" not in d.lower()]
    if names:
        return re.sub(r"\s*\(.*?\)\s*$", "", names[0])
    for vendor, _driver in rep.sys.get("gpus", []):
        if vendor in VIRTUAL_GPUS:
            return f"Carte virtuelle ({VIRTUAL_GPUS[vendor]})"
        return f"Carte {vendor}"
    return "Non détectée"


def worst(items):
    return max(items, key=lambda it: LEVEL_RANK[it[0]]) if items else None


# ---------------------------------------------------------------------------
# Sécurité : signature de l'éditeur et analyse antivirus. Prévient, ne bloque jamais.
# ---------------------------------------------------------------------------
SEC_STATE = os.path.expanduser("~/.local/state/aetheros/securite.json")
SEC_CONF = os.path.expanduser("~/.config/aetheros/securite.json")
JEUX_CONF = os.path.expanduser("~/.config/aetheros/jeux.json")


def deux_cartes():
    """Vrai sur un PC à deux cartes graphiques (intégrée + dédiée), comme la plupart des portables de jeu."""
    return len(glob.glob("/sys/class/drm/card[0-9]")) > 1 and bool(shutil.which("switcherooctl"))


def carte_dediee_voulue():
    return deux_cartes() and sec_load(JEUX_CONF, {}).get("carte_dediee", True) is not False
CODE_CA = "/etc/pki/ca-trust/extracted/pem/objsign-ca-bundle.pem"
CLAM_DB = "/var/lib/clamav"
# Réputation : base publique d'empreintes de fichiers (CIRCL hashlookup, sans compte).
# Seule l'empreinte SHA-256 est envoyée : ni le fichier, ni son nom, ni rien sur l'appareil.
REP_URL = "https://hashlookup.circl.lu/lookup/sha256/"
REP_RETRY = 7 * 86400          # un fichier inconnu est redemandé au bout d'une semaine


def sec_load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def sec_save(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except OSError:
        pass


def antivirus_enabled():
    return sec_load(SEC_CONF, {}).get("antivirus", True) is not False


def reputation_enabled():
    """Vérification en ligne : activée par défaut, désactivable dans Paramètres > Sécurité."""
    return sec_load(SEC_CONF, {}).get("reputation", True) is not False


def reputation_lookup(sha):
    """Demande à la base publique si cette empreinte est répertoriée. Renvoie {state} ; state :
    known (fichier répertorié parmi les logiciels publiés), malicious (répertorié comme dangereux),
    unknown (absent de la base, cas courant), unavailable (hors ligne ou service muet)."""
    import urllib.error
    import urllib.request
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return {"state": "unavailable"}
    req = urllib.request.Request(REP_URL + sha, headers={"Accept": "application/json", "User-Agent": "AetherOS"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            data = json.load(r)
    except urllib.error.HTTPError as err:
        return {"state": "unknown" if err.code == 404 else "unavailable"}
    except (OSError, ValueError):
        return {"state": "unavailable"}
    if not isinstance(data, dict):
        return {"state": "unavailable"}
    return {"state": "malicious" if data.get("KnownMalicious") else "known"}


def reputation_check(sha, hit):
    """Réputation avec mémoire : une réponse nette est gardée, un « inconnu » est redemandé plus tard."""
    import time
    if not reputation_enabled():
        return {"state": "off"}
    old = (hit or {}).get("rep", {})
    if old.get("state") in ("known", "malicious"):
        return old
    if old.get("state") == "unknown" and time.time() - old.get("date", 0) < REP_RETRY:
        return old
    rep = reputation_lookup(sha)
    rep["date"] = int(time.time())
    return rep


def antivirus_db():
    """Date des définitions antivirus (secondes), ou 0 si elles ne sont pas encore téléchargées."""
    newest = 0
    for name in ("daily.cvd", "daily.cld", "main.cvd", "main.cld"):
        try:
            newest = max(newest, int(os.path.getmtime(os.path.join(CLAM_DB, name))))
        except OSError:
            pass
    return newest if shutil.which("clamscan") else 0


def file_sha256(path):
    import hashlib
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()


def verify_signature(path):
    """Vérifie la signature Authenticode. Renvoie {state, signer} ; state :
    valid (éditeur reconnu, fichier intact), unverified (intact, éditeur non vérifié : hors ligne
    ou autorité inconnue),
    invalid (fichier modifié après signature), none (pas de signature), unknown (outil absent)."""
    if not shutil.which("osslsigncode"):
        return {"state": "unknown" if is_msi(path) or has_signature(path) else "none", "signer": ""}
    cmd = ["osslsigncode", "verify"]
    if os.path.isfile(CODE_CA):
        cmd += ["-CAfile", CODE_CA, "-TSA-CAfile", CODE_CA]
    try:
        p = subprocess.run(cmd + ["-in", path], capture_output=True, text=True, timeout=40,
                           env=dict(os.environ, LC_ALL="C"))
        out = p.stdout + "\n" + p.stderr
    except (OSError, subprocess.SubprocessError):
        return {"state": "unknown", "signer": ""}
    if "No signature found" in out or "has no signature" in out:
        return {"state": "none", "signer": ""}
    signer = ""
    m = re.search(r"Signer #0:\s*\n\s*Subject:\s*(.+)", out)
    if m:
        cn = re.search(r"(?:^|,)CN=((?:\\.|[^,])+)", m.group(1))
        if cn:
            signer = re.sub(r"\\(.)", r"\1", cn.group(1)).strip()
    if "MISMATCH" in out:
        return {"state": "invalid", "signer": signer}
    if re.search(r"^Signature verification: ok", out, re.M):
        return {"state": "valid", "signer": signer}
    if "Calculated message digest" in out:
        return {"state": "unverified", "signer": signer}
    return {"state": "unknown", "signer": signer}


def antivirus_scan(path):
    """Analyse un fichier avec ClamAV. Renvoie {state, threat} ; state : clean, infected, unavailable."""
    if not antivirus_db():
        return {"state": "unavailable", "threat": ""}
    try:
        p = subprocess.run(["nice", "-n", "10", "clamscan", "--no-summary", path], capture_output=True,
                           text=True, timeout=600, env=dict(os.environ, LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return {"state": "unavailable", "threat": ""}
    if p.returncode == 0:
        return {"state": "clean", "threat": ""}
    if p.returncode == 1:
        m = re.search(r": (.+) FOUND", p.stdout)
        return {"state": "infected", "threat": m.group(1).strip() if m else "menace inconnue"}
    return {"state": "unavailable", "threat": ""}


YARA_REGLES = "/var/lib/aetheros/yara/regles.yarc"


def yara_version():
    try:
        return int(os.path.getmtime(YARA_REGLES))
    except OSError:
        return 0


def yara_scan(path):
    """Règles YARA (comportements typiques de logiciels malveillants). Ce n'est qu'un indice :
    state clean, suspect (règles touchées) ou unavailable."""
    if not antivirus_enabled() or not shutil.which("yara") or not yara_version():
        return {"state": "unavailable", "rules": []}
    try:
        p = subprocess.run(["nice", "-n", "10", "yara", "-w", "-C", "-f", YARA_REGLES, path],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return {"state": "unavailable", "rules": []}
    if p.returncode != 0:
        return {"state": "unavailable", "rules": []}
    rules = [l.split()[0] for l in p.stdout.splitlines() if l.strip()]
    return {"state": "suspect" if rules else "clean", "rules": rules[:8]}


def security_check(path, scan=True):
    """Signature, antivirus et réputation, avec mémoire : un fichier déjà analysé avec les mêmes
    définitions n'est pas relu. Chaque analyse est consignée pour la page Sécurité des paramètres."""
    sha = file_sha256(path)
    state = sec_load(SEC_STATE, {})
    cache = state.setdefault("cache", {})
    db = antivirus_db()
    hit = cache.get(sha) if sha else None
    sig = hit["sig"] if hit and "sig" in hit else verify_signature(path)
    if not scan:        # premier affichage : rien de lent, rien en ligne
        av = {"state": "pending" if antivirus_enabled() else "off", "threat": ""}
        rep = (hit or {}).get("rep") or {"state": "pending"}
        return {"sig": sig, "av": av, "rep": rep if reputation_enabled() else {"state": "off"}, "sha": sha}
    if not antivirus_enabled():
        av = {"state": "off", "threat": ""}
    elif hit and hit.get("db") == db and hit.get("av", {}).get("state") in ("clean", "infected"):
        av = hit["av"]
    else:
        av = antivirus_scan(path)
    if hit and hit.get("yv") == yara_version() and "yara" in hit:
        ya = hit["yara"]
    else:
        ya = yara_scan(path)
    rep = reputation_check(sha, hit)
    if sha:
        state = sec_load(SEC_STATE, {})          # relu : l'analyse a pu durer
        cache = state.setdefault("cache", {})
        entry = {"sig": sig, "av": av, "db": db, "yara": ya, "yv": yara_version()}
        if rep["state"] in ("known", "malicious", "unknown"):
            entry["rep"] = rep
        elif hit and "rep" in hit:
            entry["rep"] = hit["rep"]
        cache[sha] = entry
        for old in list(cache)[:-300]:
            del cache[old]
        history = [h for h in state.get("history", []) if h.get("sha") != sha]
        history.append({"sha": sha, "name": os.path.basename(path), "path": path,
                        "date": int(__import__("time").time()), "sig": sig, "av": av, "rep": rep})
        state["history"] = history[-60:]
        sec_save(SEC_STATE, state)
    return {"sig": sig, "av": av, "rep": rep, "sha": sha, "yara": ya}


def security_level(sec):
    """bad : menace ou fichier altéré ; ok : analysé et sain ; info : rien de certain."""
    if sec["av"]["state"] == "infected" or sec["sig"]["state"] == "invalid" \
            or sec.get("rep", {}).get("state") == "malicious":
        return "bad"
    return "ok" if sec["av"]["state"] == "clean" else "info"


def security_row(sec):
    """La ligne « Sécurité » de la fenêtre de compatibilité."""
    sig, av = sec["sig"], sec["av"]
    signer = sig.get("signer") or "son éditeur"
    about = {"valid": f"Signé par {signer}, signature valide",
             "unverified": f"Signé par {signer}, éditeur non vérifié",
             "invalid": "Signature invalide",
             "none": "Programme non signé, fréquent pour les petits logiciels",
             "unknown": "Signature non vérifiée"}[sig["state"]]
    if av["state"] == "infected":
        return {"label": "Sécurité", "title": f"Menace détectée : {av['threat']}", "state": "bad",
                "sub": "L'antivirus reconnaît ce fichier comme dangereux. Ne le lancez que si vous êtes sûr de sa provenance."}
    rep = sec.get("rep", {}).get("state", "")
    if rep == "malicious":
        return {"label": "Sécurité", "title": "Fichier répertorié comme dangereux", "state": "bad",
                "sub": "Son empreinte figure dans une base publique de fichiers malveillants. "
                       "Ne le lancez que si vous êtes sûr de sa provenance."}
    if rep == "known":
        about += ", fichier répertorié parmi les logiciels publiés"
    ya = sec.get("yara") or {}
    if ya.get("state") == "suspect" and rep != "known" and sig["state"] != "valid":
        regles = ", ".join(r.replace("_", " ") for r in ya.get("rules", [])[:3])
        return {"label": "Sécurité", "title": "Comportement suspect repéré", "state": "warn",
                "sub": f"Indices relevés : {regles}. Ce n'est pas une certitude : essayez-le d'abord dans le bac à sable."}
    if sig["state"] == "invalid":
        return {"label": "Sécurité", "title": "Fichier modifié après sa signature", "state": "bad",
                "sub": f"Il ne correspond plus à ce que {signer} a publié. Téléchargez-le à nouveau depuis le site officiel."}
    if av["state"] == "clean":
        return {"label": "Sécurité", "title": "Aucune menace détectée", "state": "ok", "sub": about}
    if av["state"] == "pending":
        return {"label": "Sécurité", "title": "Analyse antivirus en cours…", "state": "info", "sub": about}
    reason = "Analyse antivirus désactivée dans les paramètres" if av["state"] == "off" \
        else "Analyse antivirus indisponible : définitions pas encore téléchargées"
    title = {"valid": f"Signé par {signer}", "unverified": f"Signé par {signer}", "none": "Programme non signé",
             "unknown": "Non analysé"}[sig["state"]]
    return {"label": "Sécurité", "title": title, "state": "ok" if sig["state"] == "valid" else "info", "sub": reason}


def windows_installed():
    """Vrai si un Windows en double démarrage est présent (voir /usr/libexec/aetheros-windows)."""
    try:
        return subprocess.run(["/usr/libexec/aetheros-windows", "detecter"], capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def summary(path, rep, sec=None):
    """Données de la fenêtre : identité du programme, estimation, lignes de vérification."""
    name = os.path.basename(path)
    msi = is_msi(path)
    title = "" if msi else pe_string(path, "FileDescription")
    if len(title) > 40:                       # description trop longue pour un titre
        title = pe_string(path, "ProductName")
        if len(title) > 40 or "Operating System" in title:
            title = ""
    installer = msi or any("Installateur" in m for _l, m in rep.items)
    try:
        size = human_size(os.path.getsize(path))
    except OSError:
        size = ""
    kind = "paquet d'installation Windows" if msi else "installateur Windows" if installer else "programme Windows"
    uses_3d = bool(rep.sys.get("uses_3d"))

    rows = []
    # --- Carte graphique : ses avertissements ne comptent que si le programme utilise la 3D
    gpu_items = [(l, m) for l, m in rep.items if GPU_WORDS.search(m) and not ENGINE_WORDS.search(m)
                 and l in ("ok", "warn", "bad") and "Graphismes" not in m]
    w = worst(gpu_items)
    if w and w[0] != "ok" and not uses_3d:
        rows.append({"label": "Carte graphique", "title": gpu_label(rep), "state": "ok",
                     "sub": "Suffisante pour ce programme, qui n'utilise pas la 3D"})
    elif w and w[0] != "ok":
        rows.append({"label": "Carte graphique", "title": gpu_label(rep), "state": w[0], "sub": w[1]})
    else:
        rows.append({"label": "Carte graphique", "title": gpu_label(rep), "state": "ok",
                     "sub": "Pilote à jour, Vulkan actif" if gpu_items else "Aucune vérification possible"})

    # --- Moteur
    engine = "Wine"
    if rep.runner == "proton":
        rt4 = umu_supports_rt4()
        usable = [p for p in find_protons() if proton_usable(p, rt4)]
        engine = os.path.basename(usable[0]).replace("-x86_64", "").replace("GE-Proton", "Proton GE ") \
            if usable else "Proton"
        engine_sub = "Choisi automatiquement pour ce programme" if usable \
            else "Sera téléchargé au premier lancement"
        engine_state = "ok" if usable else "todo"
    else:
        engine_sub, engine_state = "Choisi automatiquement pour ce programme", "ok"
    if rep.blocking:
        b = worst([(l, m) for l, m in rep.items if l == "bad"])
        engine_sub, engine_state = (b[1] if b else engine_sub), "bad"
    rows.append({"label": "Moteur", "title": engine, "state": engine_state, "sub": engine_sub})

    # --- Dépendances
    if rep.verbs:
        labels = sorted({why for _dll, (verb, why) in DEPS.items() if verb in rep.verbs}) or sorted(rep.verbs)
        rows.append({"label": "Dépendances", "title": ", ".join(labels), "state": "todo",
                     "sub": "Sera installé avant le lancement"})
    else:
        rows.append({"label": "Dépendances", "title": "Aucune à installer", "state": "ok",
                     "sub": "Le programme n'en demande pas de particulière"})

    # --- Anti-triche : dit clairement quand l'éditeur du jeu refuse Linux
    cheat = next((m for _l, m in rep.items if m.startswith("Anti-cheat")), "")
    if cheat:
        ac = cheat.split(" détecté")[0].replace("Anti-cheat ", "")
        if rep.blocking:
            rows.append({"label": "Anti-triche", "title": f"{ac} : le jeu en ligne est refusé sous Linux", "state": "bad",
                         "sub": "Choix de l'éditeur, sans contournement possible. "
                                + ("Ce jeu se lance depuis Windows, installé sur cet appareil." if windows_installed()
                                   else "Jeu en nuage, ou Windows installé à côté d'AetherOS.")})
        else:
            rows.append({"label": "Anti-triche", "title": f"{ac} : selon l'éditeur du jeu", "state": "warn",
                         "sub": "Fonctionne si le studio a activé Linux pour ce jeu (liste : areweanticheatyet.com)"})

    # --- Sécurité : signature vérifiée tout de suite, antivirus en arrière-plan (voir security_check)
    if sec is None:
        sec = security_check(path, scan=False)
    rows.append(security_row(sec))

    # --- Estimation : part de 100, retire des points pour ce qui concerne ce programme
    score = 100
    for l, m in rep.items:
        if GPU_WORDS.search(m) and not ENGINE_WORDS.search(m) and not uses_3d:
            continue
        score -= {"bad": 35, "warn": 8}.get(l, 0)
    score -= 4 * len(rep.verbs)
    score = max(5, min(99, score))
    if rep.blocking:
        score = min(score, 10)

    level, _txt = verdict(rep)
    danger = security_level(sec) == "bad"
    banner = {"ok": "Prêt à lancer. La configuration a été choisie pour votre matériel.",
              "warn": "Lancement possible. Des corrections sont proposées pour ce système.",
              "bad": "Ce programme ne fonctionnera probablement pas sur ce système."}[level]
    if danger:          # on prévient clairement, le bouton Lancer reste disponible
        level = "bad"
        banner = "Attention : ce fichier est signalé comme dangereux. La décision vous appartient."
    return {"name": title or os.path.splitext(name)[0], "file": name, "size": size, "kind": kind,
            "score": score, "level": level, "banner": banner, "rows": rows,
            "windows": bool(rep.blocking) and windows_installed(),
            "modeWindows": mode_windows_pret(),
            "sandbox": sandbox_available() and (danger or rows[-1]["state"] in ("warn", "bad")
                                                 or sec["sig"]["state"] in ("none", "invalid"))}


# ---------------------------------------------------------------------------
# Interface graphique minimale (kdialog sous KDE, zenity sous GNOME)
# ---------------------------------------------------------------------------
def ask(title, text, yes, no, icon="question"):
    """Renvoie True si l'utilisateur clique sur `yes`. None si aucun outil graphique."""
    if shutil.which("kdialog"):
        fn = {"question": "--yesno", "warning": "--warningyesno", "error": "--warningyesno"}[icon]
        r = subprocess.run(["kdialog", "--title", title, fn, text, "--yes-label", yes, "--no-label", no])
        return r.returncode == 0
    if shutil.which("zenity"):
        r = subprocess.run(["zenity", "--question", "--title", title, "--width", "650",
                            "--text", text.replace("&", "&amp;").replace("<", "&lt;"),
                            "--ok-label", yes, "--cancel-label", no,
                            "--icon-name", {"question": "dialog-question", "warning": "dialog-warning",
                                            "error": "dialog-error"}[icon]])
        return r.returncode == 0
    return None


def notify(title, text):
    """Notification de bureau discrète (sans bloquer). Ne fait rien si aucun outil n'est disponible."""
    for cmd in (["notify-send", "-a", "AetherOS", "-i", "aetheros", title, text],
                ["kdialog", "--title", title, "--passivepopup", text, "6"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
            return


def show_error(title, text):
    if shutil.which("kdialog"):
        subprocess.run(["kdialog", "--title", title, "--error", text])
    elif shutil.which("zenity"):
        subprocess.run(["zenity", "--error", "--title", title, "--width", "500", "--text", text])
    else:
        print(text)


def apply_system_fixes(rep):
    """Applique les corrections système avec la demande de mot de passe graphique (polkit)."""
    cmds = [fx.split("  #")[0].replace("sudo ", "") for fx in dict.fromkeys(rep.fixes)
            if not fx.lstrip().startswith("#")]
    if not cmds:
        return True
    r = subprocess.run(["pkexec", "sh", "-c", " && ".join(cmds)])
    return r.returncode == 0


UI_DIRS = (os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui"), "/usr/share/aetheros/exedoctor")


def qt_gui(path, rep):
    """Fenêtre AetherOS (Qt). Renvoie None si elle n'est pas disponible."""
    if os.environ.get("EXEDOCTOR_UI") == "simple":
        return None
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        return None                          # sans affichage, Qt interrompt le programme
    for d in UI_DIRS:
        if os.path.isfile(os.path.join(d, "exedoctor_ui.py")):
            sys.path.insert(0, d)
            try:
                import exedoctor_ui
                return exedoctor_ui.run(sys.modules[__name__], path, rep)
            except Exception as e:          # PySide6 absent, pas d'affichage... : repli sur kdialog
                print(f"Interface Qt indisponible ({e}), repli sur l'interface simple.", file=sys.stderr)
                return None
    return None


def gui(path, rep):
    code = qt_gui(path, rep)
    if code is not None:
        return code
    name = os.path.basename(path)
    lvl, _ = verdict(rep)
    text = format_report(rep, color=False)
    if rep.fixes and not rep.blocking:
        ok = ask(f"{name} - corrections", text + "\n\nAppliquer les corrections système maintenant ?\n"
                 "(ton mot de passe sera demandé)", "Corriger", "Ignorer", "warning")
        if ok is None:
            print(text)
            return prepare_and_run(path, rep, assume_yes=False)
        if ok and not apply_system_fixes(rep):
            ask(name, "Les corrections ont échoué. Lancer quand même ?", "Lancer", "Annuler", "error") or sys.exit(1)
        text = format_report(rep, color=False)
    icon = {"ok": "question", "warn": "warning", "bad": "error"}[lvl]
    yes = "Lancer quand même" if lvl == "bad" else "Lancer"
    ok = ask(name, text, yes, "Annuler", icon)
    if ok is None:          # pas d'interface graphique : mode terminal
        print(text)
        return prepare_and_run(path, rep)
    if ok:
        notify(name, "Préparation en cours. Le premier lancement peut prendre quelques minutes.")
        code, diag = run_with_recovery(path, rep, log=lambda m: notify(name, m) if (
            "Téléchargement" in m or "ajouté au menu" in m or "Nouvel essai" in m or "mémorisé" in m) else None)
        if diag:
            show_error(name, diagnostic_text(diag))
        return code
    return 1


def main():
    ap = argparse.ArgumentParser(description="Diagnostique et lance des .exe sous Linux.")
    ap.add_argument("action", choices=["check", "run", "gui"])
    ap.add_argument("exe", nargs="?")
    ap.add_argument("suite", nargs="*", help="run : ce qu'il faut passer au programme")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    ap.add_argument("--dry-run", action="store_true", help="run : affiche les commandes sans lancer")
    ap.add_argument("-y", "--yes", action="store_true", help="ne pas demander de confirmation")
    ap.add_argument("--bac-a-sable", action="store_true", help="run : lancer isolé (sans dossier personnel ni réseau)")
    ap.add_argument("--reseau", action="store_true", help="avec --bac-a-sable : laisser l'accès à Internet")
    a = ap.parse_args()
    if a.action in ("run", "gui") and not a.exe:
        ap.error(f"'{a.action}' nécessite un fichier .exe")

    rep = Report()
    rep.args = list(a.suite)
    check_system(rep)
    if a.exe:
        analyze_exe(a.exe, rep)
    if a.action == "gui":
        return gui(a.exe, rep)

    if a.json:
        print(json.dumps(rep.to_dict(), indent=2, ensure_ascii=False))
    else:
        print_report(rep)
    if a.action == "run":
        if a.dry_run:
            return prepare_and_run(a.exe, rep, dry=True, assume_yes=a.yes)
        if rep.blocking and not a.yes:
            if input("Un problème bloquant a été détecté. Lancer quand même ? [o/N] ").lower() not in ("o", "oui", "y"):
                return 1
        code, diag = run_with_recovery(a.exe, rep, assume_yes=True, sandbox=a.bac_a_sable, network=a.reseau)
        if diag:
            print(c("31", diagnostic_text(diag)))
        return code
    return 1 if rep.blocking else 0


if __name__ == "__main__":
    sys.exit(main())
