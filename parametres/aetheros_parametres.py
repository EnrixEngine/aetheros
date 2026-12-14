#!/usr/bin/python3
"""Paramètres d'AetherOS (Qt Quick).

Une seule fenêtre pour les réglages courants : écran, son, réseau, Bluetooth, fond d'écran,
programmes Windows, mises à jour. Chaque page s'appuie sur les outils du système
(kscreen-doctor, pactl, nmcli, bluetoothctl, rpm-ostree) ; les réglages rares restent
accessibles par « Réglages avancés », qui ouvre le module KDE correspondant.

    aetheros-parametres [page]
"""
import datetime
import json
import re
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
# Le cache QML se fie aux dates des fichiers, toutes identiques sur un système en image :
# sans cela, une mise à jour laisserait affichée l'ancienne interface.
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")
# Le contenu est rendu dans une couche transparente (panneaux en verre) : le lissage des lettres
# par sous-pixels y laisserait des franges de couleur, on reste en niveaux de gris.
os.environ.setdefault("QSG_DISTANCEFIELD_ANTIALIASING", "gray")

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    ici = os.path.dirname(os.path.abspath(__file__))
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(ici, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
sys.path.insert(0, COMMUN)
from aetheros_commun import OUTIL_FONDS, current_wallpaper, fond_image, regler_moteur, utilisateur  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import espace  # noqa: E402
import hdr  # noqa: E402
import maj  # noqa: E402
import raccourcis  # noqa: E402
import rgb  # noqa: E402
import reseau  # noqa: E402
HOME = os.path.expanduser("~")
PREFIXES = os.path.join(HOME, ".local/share/exedoctor/prefixes")
WALLPAPERS = "/usr/share/wallpapers"
SOCKET = "aetheros-parametres"
PAGES = ["systeme", "affichage", "son", "notifications", "energie", "ventilateurs", "reseau", "bluetooth", "apparence", "comptes", "jeux", "peripheriques", "windows", "securite", "maj", "espace"]

def sh(cmd, timeout=15):
    """Lance une commande ; renvoie (code, sortie, erreur) sans jamais lever d'exception."""
    try:
        env = dict(os.environ, LC_ALL="C.UTF-8")
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env,
                           stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as err:
        return 1, "", str(err)


def refus_du_mot_de_passe(code, erreur):
    """Vrai si la commande a échoué parce que la carte du mot de passe a été fermée ou refusée (polkit) :
    ce n'est pas une panne à annoncer."""
    return code != 0 and bool(re.search(r"Access denied|Not authorized|Request dismissed|Authorization failed|"
                                        r"NotAuthorized|AccessDenied", erreur or ""))


FICHIERS = os.environ.get("AETHEROS_FICHIERS") or "/usr/bin/aetheros-fichiers"
MODELE_DESINSTALLER = os.environ.get("AETHEROS_DESINSTALLER") or "/usr/share/aetheros/desinstaller/Désinstaller AetherOS.cmd"


def choisir_fichier(mode, titre, dossier="", nom="", filtres=()):
    """Demande un fichier par notre fenêtre de choix (celle de l'application Fichiers) : son chemin, ou '' si
    la personne renonce. `mode` : « ouvrir » ou « enregistrer » ; `filtres` : [(nom, [motifs])]."""
    demande = {"mode": mode, "titre": titre, "dossier": dossier or HOME, "nom": nom,
               "filtres": [{"nom": n, "motifs": list(m)} for n, m in filtres]}
    if os.path.exists(FICHIERS):
        code, out, _ = sh([FICHIERS, "--choisir", json.dumps(demande)], 900)
        try:
            uris = json.loads(out.splitlines()[-1]).get("uris") or [] if out else []
        except (ValueError, AttributeError, IndexError):
            uris = []
        return QUrl(uris[0]).toLocalFile() if uris else ""
    motifs = " ".join(m for _, liste in filtres for m in liste)
    code, out, _ = sh(["kdialog", "--title", titre, "--getsavefilename" if mode == "enregistrer" else "--getopenfilename",
                       os.path.join(dossier or HOME, nom), motifs], 900)
    return out if code == 0 else ""


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def human(n):
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024 or unit == "To":
            return (f"{n:.0f} {unit}" if unit in ("o", "Ko") else f"{n:.1f} {unit}").replace(".", ",")
        n /= 1024
    return ""


# --------------------------------------------------------------------------- Système
def short_vendor(name):
    for long, short in (("Advanced Micro Devices, Inc. [AMD/ATI]", "AMD"), ("Advanced Micro Devices, Inc. [AMD]", "AMD"),
                        ("Intel Corporation", "Intel"), ("NVIDIA Corporation", "NVIDIA"),
                        ("VMware", "VMware"), ("InnoTek Systemberatung GmbH", "VirtualBox")):
        if name.startswith(long):
            return short
    return name


def gpus():
    out = []
    for line in sh(["lspci", "-mm"])[1].splitlines():
        try:
            f = shlex.split(line)
        except ValueError:
            continue
        if len(f) > 3 and any(k in f[1] for k in ("VGA", "3D", "Display")):
            out.append(f"{short_vendor(f[2])} {f[3]}".strip())
    return out


def load_systeme():
    osr = {}
    for line in read("/etc/os-release").splitlines():
        k, _, v = line.partition("=")
        osr[k] = v.strip('"')
    cpu = ""
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    mem = 0
    for line in read("/proc/meminfo").splitlines():
        if line.startswith("MemTotal"):
            mem = int(line.split()[1]) * 1024
            break
    rows = [{"label": "Nom de l'appareil", "value": os.uname().nodename},
            {"label": "Processeur", "value": f"{cpu} · {os.cpu_count()} cœurs" if cpu else "Inconnu"},
            {"label": "Carte graphique", "value": " · ".join(gpus()) or "Inconnue"},
            {"label": "Mémoire", "value": human(mem)},
            {"label": "Noyau", "value": "Linux " + os.uname().release.split("-")[0]}]
    try:
        du = shutil.disk_usage(HOME)
        disk = {"used": human(du.used), "total": human(du.total), "free": human(du.free),
                "ratio": du.used / du.total if du.total else 0}
    except OSError:
        disk = {"used": "", "total": "", "free": "", "ratio": 0}
    # le nom complet porte la date de fabrication entre parenthèses (pour le menu de démarrage) : pas ici
    return {"name": re.sub(r"\s*\([^)]*\)\s*$", "", osr.get("PRETTY_NAME", "")) or "AetherOS", "version": osr.get("VERSION", ""),
            "rows": rows, "disk": disk, "disques": disques(), "heure": load_heure(), "region": load_region(), "defauts": load_defauts(), "windows": sh(["/usr/libexec/aetheros-windows", "detecter"])[0] == 0}


# --------------------------------------------------------------------------- Date, heure, région
CONTINENTS = {"Africa": "Afrique", "America": "Amérique", "Antarctica": "Antarctique", "Arctic": "Arctique",
              "Asia": "Asie", "Atlantic": "Atlantique", "Australia": "Australie", "Europe": "Europe",
              "Indian": "Océan Indien", "Pacific": "Pacifique"}
REGIONS = [("fr_FR", "France"), ("fr_BE", "Belgique"), ("fr_CH", "Suisse"), ("fr_LU", "Luxembourg"),
           ("fr_CA", "Canada")]
_FUSEAUX = None


def fuseaux():
    """Fuseaux connus du système, rangés par continent : {continent: [ville, …]} (noms du système)."""
    global _FUSEAUX
    if _FUSEAUX is None:
        rang = {}
        for nom in sh(["timedatectl", "list-timezones", "--no-pager"], 10)[1].split():
            continent, _, ville = nom.partition("/")
            if continent in CONTINENTS and ville:
                rang.setdefault(continent, []).append(ville)
        _FUSEAUX = rang
    return _FUSEAUX


def load_heure():
    if not shutil.which("timedatectl"):
        return {"possible": False}
    infos = {}
    for ligne in sh(["timedatectl", "show"])[1].splitlines():
        cle, _, valeur = ligne.partition("=")
        infos[cle] = valeur
    rang = fuseaux()
    continents = sorted(rang, key=lambda c: CONTINENTS[c])
    continent, _, ville = infos.get("Timezone", "").partition("/")
    return {"possible": bool(infos), "auto": infos.get("NTP") == "yes", "autoPossible": infos.get("CanNTP", "yes") == "yes",
            "fuseau": infos.get("Timezone", ""),
            "continents": [{"label": CONTINENTS[c]} for c in continents],
            "continent": continents.index(continent) if continent in continents else -1,
            "villes": [[{"label": v.replace("_", " ").replace("/", " · "), "code": c + "/" + v} for v in rang[c]] for c in continents],
            "ville": rang[continent].index(ville) if continent in rang and ville in rang[continent] else -1}


def load_defauts():
    """Applications par défaut (navigateur, courrier, musique…) : voir defauts.py."""
    import defauts
    try:
        return defauts.lire()
    except Exception:              # un lanceur illisible ne doit pas emporter la page Système
        return []


def load_region():
    """Formats régionaux (dates, nombres, monnaie) : ceux de plasma-localerc, sinon ceux de la session."""
    reglee = lire_kconfig(os.path.join(HOME, ".config/plasma-localerc")).get(("Formats",), {}).get("LANG", "")
    courante = (reglee or os.environ.get("LANG", "")).split(".")[0]
    connues = {l.split(".")[0] for l in sh(["locale", "-a"], 10)[1].split()}
    choix = [(code, nom) for code, nom in REGIONS if code in connues or code == courante]
    if courante and courante not in dict(choix):
        choix.insert(0, (courante, courante))
    return {"possible": bool(shutil.which("kwriteconfig6")) and len(choix) > 1,
            "options": [{"label": nom} for _, nom in choix], "codes": [code for code, _ in choix],
            "courante": next((i for i, (code, _) in enumerate(choix) if code == courante), 0),
            "enAttente": bool(reglee) and reglee.split(".")[0] != os.environ.get("LANG", "").split(".")[0]}


# --------------------------------------------------------------------------- Disques
SYSTEMES_FICHIERS = {"ntfs", "btrfs", "ext4", "ext3", "xfs", "exfat", "vfat", "f2fs"}


def lsblk():
    code, out, _ = sh(["lsblk", "-J", "-b", "-o",
                       "NAME,PATH,LABEL,FSTYPE,SIZE,FSUSED,FSAVAIL,FSSIZE,MOUNTPOINTS,TYPE,RM,PARTTYPENAME,MODEL,TRAN"])
    try:
        return json.loads(out).get("blockdevices", []) if code == 0 else []
    except ValueError:
        return []


def taille_disque(n):
    """Taille d'un disque, lisible d'un coup d'œil : « 117 Go », « 8,4 Go », « 1,72 To »."""
    go = n / 1024 ** 3
    if go >= 1000:
        return f"{go / 1024:.2f} To".replace(".", ",")
    return (f"{go:.0f} Go" if go >= 100 else f"{go:.1f} Go").replace(".", ",")


JOURNAL_MAJ = os.path.expanduser("~/.cache/aetheros/maj.log")
HABILLAGE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\u2800-\u28ff]")


def suivre(cmd, env):
    """Lance cmd et rend (processus, ses lignes au fil de l'eau).

    Dans un pseudo-terminal : la commande y écrit son avancement ligne par ligne, comme dans une
    console, au lieu de tout garder pour la fin. Les lignes redessinées (retour chariot) et les
    couleurs sont nettoyées. Sans pseudo-terminal, un tube ordinaire."""
    env = dict(env, TERM="xterm")
    try:
        import fcntl
        import pty
        import struct
        import termios
        lecture, ecriture = pty.openpty()
        fcntl.ioctl(ecriture, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 200, 0, 0))
    except (ImportError, OSError):
        lecture, ecriture = os.pipe()
    try:
        p = subprocess.Popen(cmd, stdout=ecriture, stderr=ecriture, stdin=subprocess.DEVNULL, env=env)
    finally:
        os.close(ecriture)

    def lignes():
        import codecs
        texte, reste = codecs.getincrementaldecoder("utf-8")("replace"), ""
        try:
            while True:
                try:
                    brut = os.read(lecture, 4096)
                except OSError:         # pseudo-terminal refermé par la commande
                    brut = b""
                if not brut:
                    break
                *finies, reste = re.split(r"[\r\n]+", reste + texte.decode(brut))
                for ligne in finies + ([reste] if maj.COUCHE.search(reste) else []):
                    ligne = HABILLAGE.sub("", ligne).strip()
                    if ligne:
                        yield ligne
            reste = HABILLAGE.sub("", reste).strip()
            if reste:
                yield reste
        finally:
            os.close(lecture)
    return p, lignes()


def disques():
    """Les disques et partitions où l'on range des fichiers, à la manière de « Ce PC » : nom, place
    prise et place libre. Une partition pas encore ouverte (Windows) n'a que sa taille."""
    volumes, vus = [], set()

    def parcourir(noeud, disque):
        for enfant in noeud.get("children") or []:
            parcourir(enfant, disque)
        fs = (noeud.get("fstype") or "").lower()
        montages = [m for m in (noeud.get("mountpoints") or []) if m]
        genre = (noeud.get("parttypename") or "").lower()
        taille = int(noeud.get("size") or 0)
        if fs not in SYSTEMES_FICHIERS or noeud.get("type") in ("rom", "loop"):
            return
        # démarrage, récupération de Windows, partition de l'installateur : rien à y ranger
        amovible = bool(disque.get("rm")) or (disque.get("tran") or "") == "usb"
        # (une petite clé USB compte : seul le plancher change pour ce qui se débranche)
        if (taille < (64 * 1024 ** 2 if amovible else 3 * 1024 ** 3) or "efi" in genre or "recovery" in genre or "reserved" in genre
                or any(m in ("/boot", "/boot/efi") for m in montages)):
            return
        systeme = any(m in ("/", "/var", "/sysroot", "/var/home", "/home") for m in montages)
        libre = noeud.get("fsavail")
        total = noeud.get("fssize")
        if systeme:                             # mesuré là où sont les fichiers de l'utilisateur
            try:
                du = shutil.disk_usage(HOME)
                libre, total = du.free, du.total
            except OSError:
                pass
            if "systeme" in vus:
                return
            vus.add("systeme")
        nom = noeud.get("label") or ("AetherOS" if systeme else "Disque Windows" if fs == "ntfs"
                                     else "Clé ou disque externe" if amovible else "Disque")
        if systeme:
            nom = "AetherOS"
        modele = " ".join((disque.get("model") or "").split())
        ouvert = bool(montages)
        v = {"chemin": noeud.get("path") or "", "nom": nom, "modele": modele, "systeme": systeme,
             "ouvert": ouvert, "dossier": HOME if systeme else (montages[0] if montages else ""),
             "amovible": amovible and not systeme, "disque": disque.get("path") or "",
             "total": taille_disque(int(total or taille)), "libre": "", "pris": "", "mesure": False,
             "ratio": 0.0, "plein": False, "detail": ""}
        if libre is not None and total:
            libre, total = int(libre), int(total)
            v["ratio"] = max(0.0, min(1.0, 1 - libre / total))
            v["plein"] = v["ratio"] >= 0.9
            v["mesure"] = True
            v["libre"], v["pris"] = taille_disque(libre), taille_disque(total - libre)
            v["detail"] = f"{v['libre']} libres sur {v['total']}"
        else:
            v["detail"] = f"{v['total']} · ouvrez-le pour voir la place libre"
        volumes.append(v)
    for disque in lsblk():
        parcourir(disque, disque)
    volumes.sort(key=lambda v: (not v["systeme"], v["chemin"]))
    return volumes


# --------------------------------------------------------------------------- Tableau de bord
def duree(secondes):
    minutes = int(secondes // 60)
    if minutes < 60:
        return f"{minutes} min"
    heures, minutes = divmod(minutes, 60)
    if heures < 24:
        return f"{heures} h {minutes:02d}"
    return f"{heures // 24} j {heures % 24} h"


def temps_processeur():
    """(temps occupé, temps total) depuis le démarrage, d'après /proc/stat."""
    try:
        champs = [int(x) for x in read("/proc/stat").splitlines()[0].split()[1:9]]
    except (IndexError, ValueError):
        return 0, 0
    return sum(champs) - champs[3] - champs[4], sum(champs)


def mesures(avant=None):
    """Les jauges de la page Système. `avant` : le relevé précédent de temps_processeur()."""
    def pct(r):
        return f"{round(r * 100)} %"

    try:
        du = shutil.disk_usage(HOME)
        # place prise = ce qui n'est plus libre (même calcul que la rubrique Disques ; sur btrfs,
        # « utilisé » + « libre » ne font pas le total)
        pris = du.total - du.free
        r = pris / du.total if du.total else 0
        disque = {"ratio": r, "pct": pct(r), "detail": f"{human(du.free)} libres sur {human(du.total)}",
                  "etat": "Presque plein" if r > 0.9 else "Correct", "alerte": r > 0.9,
                  "stats": [["Utilisé", human(pris)], ["Libre", human(du.free)], ["Total", human(du.total)]]}
    except OSError:
        disque = {"ratio": 0, "pct": "", "detail": "", "etat": "", "alerte": False, "stats": []}

    mem = {}
    for line in read("/proc/meminfo").splitlines():
        cle, _, reste = line.partition(":")
        try:
            mem[cle] = int(reste.split()[0]) * 1024
        except (IndexError, ValueError):
            pass
    total, libre = mem.get("MemTotal", 0), mem.get("MemAvailable", 0)
    r = (total - libre) / total if total else 0
    memoire = {"ratio": r, "pct": pct(r), "detail": f"{human(libre)} disponibles sur {human(total)}",
               "etat": "Chargée" if r > 0.9 else "Correct", "alerte": r > 0.9,
               "stats": [["Utilisée", human(total - libre)], ["Disponible", human(libre)], ["Total", human(total)]]}

    occupe, tout = temps_processeur()
    if avant and tout > avant[1]:
        r = (occupe - avant[0]) / (tout - avant[1])
    else:
        r = occupe / tout if tout else 0
    try:
        charge = read("/proc/loadavg").split()[0].replace(".", ",")
        allume = duree(float(read("/proc/uptime").split()[0]))
    except (IndexError, ValueError):
        charge, allume = "", ""
    processeur = {"ratio": r, "pct": pct(r), "detail": "Utilisation en ce moment",
                  "etat": "Très sollicité" if r > 0.9 else "Correct", "alerte": r > 0.9,
                  "stats": [["Cœurs", str(os.cpu_count() or "")], ["Charge", charge], ["Allumé depuis", allume]]}
    return {"disque": disque, "memoire": memoire, "processeur": processeur}, (occupe, tout)


# --------------------------------------------------------------------------- Affichage
SCALES = [1.0, 1.25, 1.5, 1.75, 2.0]


def kscreen():
    code, out, _ = sh(["kscreen-doctor", "-j"])
    try:
        return json.loads(out) if code == 0 else {}
    except ValueError:
        return {}


VRR = [("never", "Jamais", 0), ("automatic", "Dans les jeux en plein écran", 2), ("always", "Toujours", 1)]
ORIENTATIONS = [("normal", "Paysage", 1), ("left", "Portrait, tourné vers la gauche", 2),
                ("right", "Portrait, tourné vers la droite", 8), ("inverted", "À l'envers", 4)]


def nom_ecran(sortie):
    """Le nom du modèle, lu dans l'EDID de l'écran (« LS27CG51x »), ou ''."""
    import glob
    for chemin in glob.glob(f"/sys/class/drm/card*-{sortie}/edid"):
        try:
            with open(chemin, "rb") as f:
                edid = f.read(128)
        except OSError:
            continue
        for i in (54, 72, 90, 108):
            bloc = edid[i:i + 18]
            if len(bloc) == 18 and bloc[:3] == b"\0\0\0" and bloc[3] == 0xFC:
                nom = bloc[5:].split(b"\n")[0].decode("ascii", "replace").strip()
                if nom:
                    return nom
    return ""


def ecrans_branches():
    """Tous les écrans branchés, allumés ou non, avec leur place sur le bureau (en points du bureau :
    la définition divisée par la taille des éléments, tournée s'il le faut)."""
    liste = []
    for o in kscreen().get("outputs", []):
        if not o.get("connected"):
            continue
        modes = o.get("modes", [])
        cur = next((m for m in modes if str(m["id"]) == str(o.get("currentModeId"))), None)
        if not cur:
            pref = [str(i) for i in o.get("preferredModes", [])]
            cur = next((m for m in modes if str(m["id"]) in pref), modes[0] if modes else None)
        if not cur:
            continue
        echelle = float(o.get("scale") or 1) or 1.0
        w, h = cur["size"]["width"] / echelle, cur["size"]["height"] / echelle
        rotation = int(o.get("rotation") or 1)
        if rotation in (2, 8, 32, 128):         # portrait
            w, h = h, w
        pos = o.get("pos") or {}
        liste.append({"name": o["name"], "label": nom_ecran(o["name"]) or o["name"],
                      "enabled": bool(o.get("enabled")), "principal": int(o.get("priority") or 0) == 1,
                      "x": int(pos.get("x", 0)), "y": int(pos.get("y", 0)), "w": round(w), "h": round(h),
                      "definition": f"{cur['size']['width']} × {cur['size']['height']}", "rotation": rotation})
    for e in liste:                 # deux écrans du même modèle : la prise les distingue
        if sum(1 for autre in liste if autre["label"] == e["label"]) > 1:
            e["label_long"] = f"{e['label']} ({e['name']})"
    for e in liste:
        e["label"] = e.pop("label_long", e["label"])
    return liste


def load_affichage():
    outputs = []
    branches = ecrans_branches()
    sorties = kscreen().get("outputs", [])
    # calibrage HDR : lu seulement quand un écran est en HDR (kscreen-doctor le donne en texte, pas en JSON)
    texte_hdr = sh(["kscreen-doctor", "-o"])[1] if any(o.get("hdr") and o.get("enabled") for o in sorties) else ""
    for o in sorties:
        if not (o.get("enabled") and o.get("connected")):
            continue
        modes = o.get("modes", [])
        cur = next((m for m in modes if str(m["id"]) == str(o.get("currentModeId"))), None)
        if not cur:
            continue
        size = (cur["size"]["width"], cur["size"]["height"])
        sizes = sorted({(m["size"]["width"], m["size"]["height"]) for m in modes}, reverse=True)
        rates = {}
        for m in modes:
            if (m["size"]["width"], m["size"]["height"]) == size:
                rates.setdefault(round(m["refreshRate"]), str(m["id"]))
        rate_list = [{"label": f"{r} Hz", "id": rates[r]} for r in sorted(rates, reverse=True)]
        scale = float(o.get("scale", 1))
        scales = sorted(set(SCALES + [scale]))
        ecran = next((e for e in branches if e["name"] == o["name"]), {})
        outputs.append({
            "name": o["name"],
            "label": ecran.get("label") or o["name"],
            "principal": bool(ecran.get("principal")),
            "orientations": [{"label": libelle, "key": cle} for cle, libelle, _ in ORIENTATIONS],
            "orientationIndex": next((i for i, r in enumerate(ORIENTATIONS) if r[2] == ecran.get("rotation")), 0),
            "resolutions": [{"label": f"{w} × {h}", "w": w, "h": h} for w, h in sizes],
            "resolutionIndex": sizes.index(size),
            "rates": rate_list,
            "rateIndex": next((i for i, r in enumerate(rate_list) if r["label"] == f"{round(cur['refreshRate'])} Hz"), 0),
            "scales": [{"label": f"{round(s * 100)} %", "value": s} for s in scales],
            "scaleIndex": scales.index(scale),
            "modeId": str(cur["id"]),
            # présents seulement si l'écran et la carte graphique savent le faire
            "vrr": ([{"label": libelle, "key": cle} for cle, libelle, _ in VRR] if "vrrPolicy" in o else []),
            "vrrIndex": next((i for i, v in enumerate(VRR) if v[2] == o.get("vrrPolicy")), 0),
            "hdrPossible": "hdr" in o,
            "hdr": bool(o.get("hdr")),
            "calibrage": calibrage_hdr(texte_hdr, o["name"]) if o.get("hdr") else None,
        })
    return {"outputs": outputs, "ecrans": [e for e in branches if e["enabled"]],
            "eteints": [e for e in branches if not e["enabled"]], "attente": False, "passage": passage()}


def calibrage_hdr(texte, nom):
    """Le calibrage HDR d'un écran, prêt pour la page : chaque valeur avec ce que l'écran annonce et ses bornes."""
    e = hdr.etat(texte, nom) if texte else None
    if not e:
        return None
    a = e["annonce"]
    pic = e["pic"] or a["pic"] or 400
    return {
        "pic": pic, "picAnnonce": a["pic"], "picRegle": e["pic"] is not None,
        "moyenne": e["moyenne"] or a["moyenne"] or pic, "moyenneAnnonce": a["moyenne"], "moyenneRegle": e["moyenne"] is not None,
        "noir": e["noir"] if e["noir"] is not None else a["noir"], "noirAnnonce": a["noir"], "noirRegle": e["noir"] is not None,
        "sdr": e["sdr"], "couleurs": e["couleurs"], "luminosite": e.get("luminosite", 100),
        "corrige": e["pic"] is not None or e["moyenne"] is not None or e["noir"] is not None,
    }


# La mire (mire.py) a besoin que KWin laisse passer toute la lumière : le temps qu'elle est ouverte, la
# luminosité maximale de l'écran est portée à 10 000 nits. Ce fichier retient la valeur d'avant, pour la
# remettre même si Paramètres est fermé de force pendant la mire.
MIRE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "aetheros", "mire-hdr.json")
MIRE_PROGRAMME = os.environ.get("AETHEROS_MIRE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "mire.py")


def mire_retenir(nom, avant):
    os.makedirs(os.path.dirname(MIRE), exist_ok=True)
    with open(MIRE, "w", encoding="utf-8") as f:
        json.dump({"ecran": nom, "avant": avant}, f)


def mire_rendre(choisi=None):
    """Pose la valeur choisie à la mire, ou remet celle d'avant ; rend True si KWin l'a prise.
    Sans mire en cours (pas de fichier), ne fait rien."""
    try:
        with open(MIRE, encoding="utf-8") as f:
            lu = json.load(f)
        nom, avant = str(lu["ecran"]), lu.get("avant")
        if not re.fullmatch(r"[\w.-]{1,40}", nom) or not (avant is None or isinstance(avant, int)):
            raise ValueError
    except FileNotFoundError:
        return False
    except (OSError, ValueError, KeyError, TypeError):
        nom = None
    pris = False
    if nom:
        pris = sh(["kscreen-doctor"] + hdr.commandes(nom, {"pic": choisi or avant}), 30)[0] == 0
    try:
        os.unlink(MIRE)
    except OSError:
        pass
    return pris


PASSAGE = "/usr/share/kwin/scripts/aetheros-passage/metadata.json"


def passage():
    """Le passage de la souris entre écrans de tailles différentes (script de KWin « aetheros-passage ») :
    {"possible", "actif"}."""
    if not os.path.exists(PASSAGE):
        return {"possible": False, "actif": False}
    valeur = sh(["kreadconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "aetheros-passageEnabled",
                 "--default", "true"], 5)[1]
    return {"possible": True, "actif": valeur.strip().lower() != "false"}


# ---- disposition des écrans : où tombe un écran qu'on lâche, sans trou ni chevauchement
def _recouvre(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


def _se_touchent(a, b):
    rx = _recouvre(a["x"], a["x"] + a["w"], b["x"], b["x"] + b["w"])
    ry = _recouvre(a["y"], a["y"] + a["h"], b["y"], b["y"] + b["h"])
    return (rx > 0 and ry >= 0) or (rx >= 0 and ry > 0)


def _se_chevauchent(a, b):
    return (_recouvre(a["x"], a["x"] + a["w"], b["x"], b["x"] + b["w"]) > 0
            and _recouvre(a["y"], a["y"] + a["h"], b["y"], b["y"] + b["h"]) > 0)


def _groupes(ecrans):
    reste, groupes = list(ecrans), []
    while reste:
        groupe, file = [reste.pop(0)], 0
        while file < len(groupe):
            voisins = [e for e in reste if _se_touchent(groupe[file], e)]
            for e in voisins:
                reste.remove(e)
            groupe += voisins
            file += 1
        groupes.append(groupe)
    return groupes


def resserrer(ecrans, ancre=None):
    """Referme les trous : les écrans isolés glissent jusqu'à toucher le groupe de l'écran `ancre`
    (ou le plus grand groupe), puis tout est ramené en haut à gauche (0, 0)."""
    ecrans = [dict(e) for e in ecrans]
    for _ in range(len(ecrans) + 1):
        groupes = _groupes(ecrans)
        if len(groupes) < 2:
            break
        base = next((g for g in groupes if any(e["name"] == ancre for e in g)), max(groupes, key=len))
        autre = next(g for g in groupes if g is not base)
        dx = [(b["x"] + b["w"] - c["x"]) if c["x"] >= b["x"] + b["w"] else (b["x"] - c["x"] - c["w"])
              for c in autre for b in base
              if _recouvre(c["y"], c["y"] + c["h"], b["y"], b["y"] + b["h"]) > 0
              and (c["x"] >= b["x"] + b["w"] or c["x"] + c["w"] <= b["x"])]
        dy = [(b["y"] + b["h"] - c["y"]) if c["y"] >= b["y"] + b["h"] else (b["y"] - c["y"] - c["h"])
              for c in autre for b in base
              if _recouvre(c["x"], c["x"] + c["w"], b["x"], b["x"] + b["w"]) > 0
              and (c["y"] >= b["y"] + b["h"] or c["y"] + c["h"] <= b["y"])]
        if dx:
            pas = min(dx, key=abs)
            for c in autre:
                c["x"] += pas
        elif dy:
            pas = min(dy, key=abs)
            for c in autre:
                c["y"] += pas
        else:                       # en diagonale : à droite du groupe, alignés en haut
            droite = max(b["x"] + b["w"] for b in base)
            haut = min(b["y"] for b in base)
            gx, gy = min(c["x"] for c in autre), min(c["y"] for c in autre)
            for c in autre:
                c["x"] += droite - gx
                c["y"] += haut - gy
    if len(_groupes(ecrans)) > 1 or any(_se_chevauchent(a, b) for a in ecrans for b in ecrans if a is not b):
        # disposition trop tordue pour être réparée en glissant : une rangée, dans l'ordre de gauche à droite
        x = 0
        for e in sorted(ecrans, key=lambda e: (e["x"], e["y"])):
            e["x"], e["y"] = x, 0
            x += e["w"]
    if ecrans:
        ox, oy = min(e["x"] for e in ecrans), min(e["y"] for e in ecrans)
        for e in ecrans:
            e["x"] -= ox
            e["y"] -= oy
    return ecrans


def placer_ecran(ecrans, nom, x, y):
    """Pose l'écran `nom` là où on l'a lâché (x, y : son coin) : il se colle au côté le plus proche
    de l'écran visé, s'aligne s'il est presque aligné, pousse les suivants si on l'insère entre deux."""
    ecrans = [dict(e) for e in ecrans]
    d = next((e for e in ecrans if e["name"] == nom), None)
    autres = [e for e in ecrans if e is not d]
    if d is None or not autres:
        return resserrer(ecrans)
    cx, cy = x + d["w"] / 2, y + d["h"] / 2

    def ecart(o):                   # du centre lâché au bord de l'écran o (0 s'il est dedans)
        ex = max(o["x"] - cx, 0, cx - o["x"] - o["w"])
        ey = max(o["y"] - cy, 0, cy - o["y"] - o["h"])
        return ex * ex + ey * ey
    o = min(autres, key=ecart)
    nx = (cx - o["x"] - o["w"] / 2) / (o["w"] / 2)
    ny = (cy - o["y"] - o["h"] / 2) / (o["h"] / 2)

    def le_long(valeur, debut, longueur, taille):
        """Coordonnée le long du bord partagé : au moins un quart en commun, aimantée aux alignements."""
        commun = min(longueur, taille) // 4
        valeur = max(debut - taille + commun, min(debut + longueur - commun, valeur))
        for repere in (debut, debut + longueur - taille, debut + (longueur - taille) // 2):
            if abs(valeur - repere) <= max(longueur, taille) * 0.12:
                return repere
        return round(valeur)
    if abs(nx) >= abs(ny):          # à gauche ou à droite de o
        d["y"] = le_long(y, o["y"], o["h"], d["h"])
        if nx > 0:
            d["x"] = o["x"] + o["w"]
            if any(_se_chevauchent(d, v) for v in autres):
                for e in autres:
                    if e["x"] >= d["x"]:
                        e["x"] += d["w"]
        else:
            d["x"] = o["x"] - d["w"]
            if any(_se_chevauchent(d, v) for v in autres):
                for e in autres:
                    if e["x"] + e["w"] <= o["x"]:
                        e["x"] -= d["w"]
    else:                           # au-dessus ou au-dessous de o
        d["x"] = le_long(x, o["x"], o["w"], d["w"])
        if ny > 0:
            d["y"] = o["y"] + o["h"]
            if any(_se_chevauchent(d, v) for v in autres):
                for e in autres:
                    if e["y"] >= d["y"]:
                        e["y"] += d["h"]
        else:
            d["y"] = o["y"] - d["h"]
            if any(_se_chevauchent(d, v) for v in autres):
                for e in autres:
                    if e["y"] + e["h"] <= o["y"]:
                        e["y"] -= d["h"]
    if any(_se_chevauchent(d, v) for v in autres):     # disposition tordue : au bout, à droite
        d["x"] = max(e["x"] + e["w"] for e in autres)
        d["y"] = min(e["y"] for e in autres)
    return resserrer(ecrans, nom)


def mode_for(output, w, h):
    """Le mode de cette taille dont la fréquence est la plus proche de l'actuelle."""
    for o in kscreen().get("outputs", []):
        if o.get("name") != output:
            continue
        cur = next((m for m in o["modes"] if str(m["id"]) == str(o.get("currentModeId"))), None)
        want = cur["refreshRate"] if cur else 60
        cands = [m for m in o["modes"] if m["size"]["width"] == w and m["size"]["height"] == h]
        if cands:
            return str(min(cands, key=lambda m: abs(m["refreshRate"] - want))["id"])
    return ""


# --------------------------------------------------------------------------- Son
def audio(kind):
    code, out, _ = sh(["pactl", "-f", "json", "list", kind])
    try:
        items = json.loads(out) if code == 0 else []
    except ValueError:
        items = []
    default = sh(["pactl", "get-default-" + kind[:-1]])[1]
    res = []
    for it in items:
        name = it.get("name", "")
        if kind == "sources" and name.endswith(".monitor"):
            continue
        props = it.get("properties", {})
        label = it.get("description") or ""
        if not label or label == "(null)":
            label = props.get("device.description") or props.get("node.nick") or name
        vols = []
        for v in it.get("volume", {}).values():
            try:
                vols.append(int(str(v.get("value_percent", "0")).rstrip("%")))
            except ValueError:
                pass
        res.append({"name": name, "label": label, "volume": max(vols) if vols else 0, "index": it.get("index"),
                    "mute": bool(it.get("mute")), "isDefault": name == default})
    res.sort(key=lambda d: not d["isDefault"])
    return res


def audio_applis(sorties):
    """Les applications qui émettent du son en ce moment, et la sortie où chacune joue."""
    code, out, _ = sh(["pactl", "-f", "json", "list", "sink-inputs"])
    try:
        flux = json.loads(out) if code == 0 else []
    except ValueError:
        flux = []
    rangs = {s["index"]: i for i, s in enumerate(sorties)}
    res = []
    for f in flux:
        props = f.get("properties", {})
        nom = props.get("application.name") or props.get("application.process.binary") or props.get("media.name") or ""
        # sons du bureau lui-même et flux sans nom : rien à régler
        if not nom or props.get("media.role") == "event" or f.get("sink") not in rangs:
            continue
        titre = props.get("media.name") or ""
        res.append({"id": f.get("index"), "nom": nom, "titre": "" if titre == nom else titre, "sortie": rangs[f.get("sink")]})
    res.sort(key=lambda a: a["nom"].lower())
    return res


def load_son():
    sorties = audio("sinks")
    return {"sinks": sorties, "sources": audio("sources"), "applis": audio_applis(sorties),
            "sorties": [{"label": s["label"]} for s in sorties]}


# --------------------------------------------------------------------------- Réseau
BS = chr(92)


def load_reseau():
    devices, has_wifi = [], False
    for line in sh(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"])[1].splitlines():
        f = line.split(":", 3)
        if len(f) < 4 or f[1] not in ("ethernet", "wifi"):
            continue
        has_wifi = has_wifi or f[1] == "wifi"
        connected = f[2].startswith("connected")
        ip = ""
        if connected:
            ip = sh(["nmcli", "-g", "IP4.ADDRESS", "device", "show", f[0]])[1].split("|")[0].strip().split("/")[0]
        # adresse : celle réglée à la main dans la connexion, sinon ce que la box a donné (pour préremplir)
        adresse = {}
        if connected and f[3]:
            profil = reseau.lire_profil(sh(["nmcli", "-t", "-f", "ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns",
                                            "connection", "show", "id", f[3]])[1])
            recu = reseau.lire_appareil(sh(["nmcli", "-t", "-f", "IP4.ADDRESS,IP4.GATEWAY,IP4.DNS", "device", "show", f[0]])[1])
            adresse = {"fixe": profil["fixe"]}
            for cle in ("adresse", "passerelle", "dns"):
                adresse[cle] = (profil[cle] if profil["fixe"] else "") or recu[cle]
        devices.append({"device": f[0], "wifi": f[1] == "wifi", "connected": connected,
                        "title": "Wi-Fi" if f[1] == "wifi" else "Câble (Ethernet)",
                        "sub": (f"Connecté · {ip}" + (" · adresse fixe" if adresse.get("fixe") else "") if ip else "Connecté") if connected
                        else ("Câble débranché" if f[1] == "ethernet" else "Non connecté"),
                        "connection": f[3], "adresse": adresse})
    wifi_on = sh(["nmcli", "radio", "wifi"])[1] == "enabled"
    networks = {}
    connus = set(sh(["nmcli", "-t", "-f", "NAME", "connection", "show"])[1].splitlines()) if has_wifi else set()
    if has_wifi and wifi_on:
        for line in sh(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list"], 25)[1].splitlines():
            f = line.split(":", 3)
            if len(f) < 4 or not f[3]:
                continue
            ssid = f[3].replace(BS + ":", ":")
            try:
                signal = int(f[1])
            except ValueError:
                signal = 0
            item = {"ssid": ssid, "signal": signal, "secure": bool(f[2]) and f[2] != "--", "active": f[0] == "*",
                    "connu": ssid in connus}
            old = networks.get(ssid)
            if not old or item["active"] or (signal > old["signal"] and not old["active"]):
                networks[ssid] = item
    nets = sorted(networks.values(), key=lambda n: (not n["active"], -n["signal"]))
    vpns = reseau.lire_vpn(sh(["nmcli", "-t", "-f", "TYPE,ACTIVE,NAME", "connection", "show"])[1])
    return {"devices": devices, "hasWifi": has_wifi, "wifiOn": wifi_on, "networks": nets[:24], "vpns": vpns}


# --------------------------------------------------------------------------- Bluetooth
def btctl(*args, timeout=6):
    return sh(["timeout", str(timeout), "bluetoothctl", *args], timeout + 3)


PROFILE_LABELS = (("off", "Désactivé"),
                  ("a2dp-sink", "Écoute haute qualité sur cet appareil"),
                  ("headset-head-unit", "Casque avec micro (appels, discussion)"),
                  ("bap-", "Écoute basse consommation"),
                  ("a2dp-source", "Musique de l'appareil sur ce PC"),
                  ("headset-audio-gateway", "Appels de l'appareil sur ce PC"),
                  ("audio-gateway", "Appels de l'appareil sur ce PC"))


def profile_label(name, fallback):
    for prefix, label in PROFILE_LABELS:
        if name.startswith(prefix):
            return label
    return fallback or name


def bt_cards():
    """Les appareils audio Bluetooth connectés et les usages qu'ils proposent."""
    code, out, _ = sh(["pactl", "-f", "json", "list", "cards"])
    try:
        cards = json.loads(out) if code == 0 else []
    except ValueError:
        cards = []
    res = {}
    for card in cards:
        name = card.get("name", "")
        if not name.startswith("bluez_card."):
            continue
        profiles, seen = [], set()
        for key, prof in (card.get("profiles") or {}).items():
            if not prof.get("available", True) and key != "off":
                continue
            label = profile_label(key, prof.get("description", ""))
            if label in seen:               # plusieurs codecs pour un même usage : on garde le premier
                continue
            seen.add(label)
            profiles.append({"id": key, "label": label})
        active = card.get("active_profile", "")
        index = next((i for i, pr in enumerate(profiles)
                      if pr["id"] == active or pr["label"] == profile_label(active, "")), 0)
        mac = name[len("bluez_card."):].replace("_", ":")
        res[mac.upper()] = {"card": name, "profiles": profiles, "profileIndex": index}
    return res


# Appareils à portée trouvés par la dernière recherche (« Ajouter un appareil »), gardés entre deux lectures de la page.
BT_RECHERCHE = {"en_cours": False, "faite": False, "proches": []}


def load_bluetooth():
    code, out, _ = btctl("show")
    if code != 0 or "Controller" not in out:
        return {"present": False, "on": False, "devices": []}
    on = "Powered: yes" in out
    devices, proches = [], []
    if on:
        for line in btctl("devices")[1].splitlines():
            f = line.split(" ", 2)
            if len(f) < 3 or f[0] != "Device":
                continue
            info = btctl("info", f[1])[1]
            if "Paired: yes" not in info and "Connected: yes" not in info:
                # pas encore enregistré : proposé à l'ajout s'il a un vrai nom (pas seulement son adresse)
                if BT_RECHERCHE["faite"] and f[2].replace("-", ":").upper() != f[1].upper():
                    proches.append({"mac": f[1], "name": f[2]})
                continue
            phone = "Icon: phone" in info
            devices.append({"mac": f[1], "name": f[2], "connected": "Connected: yes" in info, "phone": phone,
                            "card": "", "profiles": [], "profileIndex": 0})
    cards = bt_cards() if devices else {}
    for d in devices:
        d.update(cards.get(d["mac"].upper(), {}))
    devices.sort(key=lambda d: (not d["connected"], d["name"].lower()))
    proches.sort(key=lambda d: d["name"].lower())
    return {"present": True, "on": on, "devices": devices, "proches": proches,
            "recherche": BT_RECHERCHE["en_cours"], "cherche": BT_RECHERCHE["faite"]}


# --------------------------------------------------------------------------- Apparence
def wallpapers():
    out = []
    try:
        names = sorted(os.listdir(WALLPAPERS), key=lambda n: (not n.startswith("AetherOS"), n.lower()))
    except OSError:
        names = []
    for name in names:
        base = os.path.join(WALLPAPERS, name)
        images = os.path.join(base, "contents", "images")
        if not os.path.isdir(images):
            continue
        preview = ""
        for cand in ("screenshot.png", "screenshot.jpg", "screenshot.webp"):
            p = os.path.join(base, "contents", cand)
            if os.path.isfile(p):
                preview = p
                break
        if not preview:
            files = [os.path.join(images, f) for f in os.listdir(images)
                     if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
            if files:
                preview = min(files, key=os.path.getsize)
        if not preview:
            continue
        title = name
        try:
            title = json.loads(read(os.path.join(base, "metadata.json")))["KPlugin"]["Name"]
        except (ValueError, KeyError, TypeError):
            pass
        out.append({"title": title, "path": base, "preview": QUrl.fromLocalFile(preview).toString()})
    return out[:36]


def is_dark():
    """Vrai si le thème du système est sombre (d'après la couleur de fond des fenêtres)."""
    raw = sh(["kreadconfig6", "--file", "kdeglobals", "--group", "Colors:Window", "--key", "BackgroundNormal"])[1]
    try:
        r, g, b = (int(x) for x in raw.split(",")[:3])
        return (r * 299 + g * 587 + b * 114) / 1000 < 128
    except ValueError:
        return True


THEMES = {"sombre": ("org.aetheros.desktop", "AetherOS"), "clair": ("org.aetheros.desktop.clair", "AetherOS-clair")}


STYLES = os.path.join(HOME, ".local/share/aetheros/styles")
PRECEDENT = os.path.join(STYLES, ".precedent.json")
ACCENT_DEFAUT = "#00c2ff"


def kread(group, key, file="kdeglobals"):
    return sh(["kreadconfig6", "--file", file, "--group", group, "--key", key])[1]


def current_style():
    """Ce qui fait l'apparence du bureau : thème global, couleurs, accent, fond d'écran."""
    accent = ""
    raw = kread("General", "AccentColor")
    try:
        r, g, b = (int(x) for x in raw.split(",")[:3])
        accent = f"#{r:02x}{g:02x}{b:02x}"
    except ValueError:
        if raw.startswith("#"):
            accent = raw[:7].lower()
    return {"lookandfeel": kread("KDE", "LookAndFeelPackage"), "couleurs": kread("General", "ColorScheme"),
            "accent": accent or ACCENT_DEFAUT, "accentFond": kread("General", "accentColorFromWallpaper") == "true",
            "fond": current_wallpaper()}


def saved_styles():
    out = []
    try:
        names = sorted(os.listdir(STYLES))
    except OSError:
        names = []
    for name in names:
        if not name.endswith(".json") or name.startswith("."):
            continue
        try:
            with open(os.path.join(STYLES, name), encoding="utf-8") as f:
                st = json.load(f)
        except (OSError, ValueError):
            continue
        st["id"] = name[:-5]
        out.append(st)
    return out


def load_apparence():
    cur = current_style()
    return {"wallpapers": wallpapers(), "wallpaper": cur["fond"],
            "theme": "sombre" if is_dark() else "clair", "accent": cur["accent"], "accentFond": cur["accentFond"],
            "styles": saved_styles(), "precedent": os.path.exists(PRECEDENT)}


# --------------------------------------------------------------------------- Comptes
COMPTES = "/usr/libexec/aetheros-comptes"


def load_comptes():
    import pwd
    _, out, _ = sh(["getent", "group", "wheel"])
    admins = set(out.split(":")[3].split(",")) if out.count(":") >= 3 else set()
    me = pwd.getpwuid(os.getuid()).pw_name
    users = []
    for u in pwd.getpwall():
        if not 1000 <= u.pw_uid < 60000 or u.pw_shell.endswith(("nologin", "false")):
            continue
        users.append({"login": u.pw_name, "name": u.pw_gecos.split(",")[0] or u.pw_name,
                      "admin": u.pw_name in admins, "me": u.pw_name == me})
    users.sort(key=lambda x: (not x["me"], x["name"].lower()))
    return {"users": users, "admins": sum(1 for x in users if x["admin"])}


# --------------------------------------------------------------------------- Jeux
JEUX_CONF = os.path.join(HOME, ".config/aetheros/jeux.json")
MANGOHUD_ENV = os.path.join(HOME, ".config/environment.d/90-aetheros-performances.conf")
MANGOHUD_CONF = os.path.join(HOME, ".config/MangoHud/MangoHud.conf")
ENREGISTREUR = "com.dec05eba.gpu_screen_recorder"


def jeux_conf():
    try:
        with open(JEUX_CONF, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def load_jeux():
    cartes = gpus()
    return {"mangohud": bool(shutil.which("mangohud")),
            "performances": "MANGOHUD=1" in read(MANGOHUD_ENV),
            "enregistreur": sh(["flatpak", "info", ENREGISTREUR], 10)[0] == 0,
            "gamemode": bool(shutil.which("gamemoderun")),
            "cartes": cartes, "deuxCartes": len(cartes) > 1 and bool(shutil.which("switcherooctl")),
            "carteDediee": jeux_conf().get("carte_dediee", True) is not False}


# --------------------------------------------------------------------------- Notifications
# Les réglages sont ceux de Plasma (~/.config/plasmanotifyrc) : on les lit dans le fichier et on les
# écrit avec kwriteconfig6 --notify, que le bureau entend aussitôt, sans rien relancer.
NOTIFS = "plasmanotifyrc"
POSITIONS = [("CloseToWidget", "Près de la barre"), ("TopRight", "En haut à droite"), ("TopCenter", "En haut au centre"),
             ("TopLeft", "En haut à gauche"), ("BottomRight", "En bas à droite"), ("BottomCenter", "En bas au centre"),
             ("BottomLeft", "En bas à gauche")]
DUREES = [(3000, "3 secondes"), (5000, "5 secondes"), (10000, "10 secondes"), (30000, "30 secondes")]
# réglages oui/non que la page peut changer : (groupe, clé) → valeur d'origine de Plasma
NOTIFS_BASCULES = {("DoNotDisturb", "WhenFullscreen"): True, ("DoNotDisturb", "WhenScreenSharing"): True,
                   ("DoNotDisturb", "WhenScreensMirrored"): True, ("Notifications", "CriticalInDndMode"): True,
                   ("Notifications", "LowPriorityPopups"): True, ("Jobs", "InNotifications"): True,
                   ("Badges", "InTaskManager"): True}


def lire_kconfig(chemin):
    """Fichier de réglages de KDE → {(groupe, sous-groupe…): {clé: valeur}}."""
    groupes, courant = {}, ()
    for ligne in read(chemin).splitlines():
        ligne = ligne.strip()
        if ligne.startswith("["):
            courant = tuple(re.findall(r"\[([^\]]*)\]", ligne))
            groupes.setdefault(courant, {})
        elif "=" in ligne and not ligne.startswith("#"):
            cle, valeur = ligne.split("=", 1)
            groupes.setdefault(courant, {})[re.sub(r"\[\$[a-z]+\]$", "", cle.strip())] = valeur.strip()
    return groupes


def _vrai(groupe, cle, defaut):
    valeur = groupe.get(cle)
    return defaut if valeur is None else valeur.lower() == "true"


def ne_pas_deranger(groupes):
    """Vrai tant que la date « jusqu'à » de Plasma est dans le futur."""
    try:
        v = [int(float(x)) for x in groupes.get(("DoNotDisturb",), {}).get("Until", "").split(",")[:6]]
        return len(v) == 6 and datetime.datetime(*v) > datetime.datetime.now()
    except (ValueError, OverflowError):
        return False


def dossiers_applications():
    bases = [os.path.join(HOME, ".local/share")] + os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    bases += [os.path.join(HOME, ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    return [os.path.join(b, "applications") for b in dict.fromkeys(bases) if b]


def nom_application(ident):
    """Nom affiché d'une application d'après son fichier .desktop (en français s'il existe)."""
    for dossier in dossiers_applications():
        texte = read(os.path.join(dossier, ident + ".desktop"))
        if not texte:
            continue
        entree = texte.split("[Desktop Entry]", 1)[-1].split("\n[", 1)[0]
        for cle in ("Name[fr]", "Name"):
            trouve = re.search(r"^" + re.escape(cle) + r"=(.+)$", entree, re.M)
            if trouve:
                return trouve.group(1).strip()
    return ""


def load_notifications():
    g = lire_kconfig(os.path.join(HOME, ".config", NOTIFS))
    notif = g.get(("Notifications",), {})
    position = notif.get("PopupPosition", "CloseToWidget")
    try:
        duree = int(notif.get("PopupTimeout", "5000"))
    except ValueError:
        duree = 5000
    durees = list(DUREES)
    if duree not in [d for d, _ in durees]:           # durée réglée ailleurs : on la garde dans la liste
        durees = sorted(durees + [(duree, f"{round(duree / 1000)} secondes")])
    applis = []
    for groupe, valeurs in g.items():
        if len(groupe) == 2 and groupe[0] == "Applications":
            nom = nom_application(groupe[1])
            if nom:                                   # application désinstallée : on ne la montre plus
                applis.append({"id": groupe[1], "nom": nom, "bulles": _vrai(valeurs, "ShowPopups", True),
                               "silence": _vrai(valeurs, "ShowPopupsInDndMode", False)})
    applis.sort(key=lambda a: a["nom"].lower())
    d = {"possible": bool(shutil.which("kwriteconfig6")), "silence": ne_pas_deranger(g),
         "positions": [{"label": t} for _, t in POSITIONS],
         "position": max(0, [c for c, _ in POSITIONS].index(position) if position in [c for c, _ in POSITIONS] else 0),
         "durees": [{"label": t} for _, t in durees], "duree": [d for d, _ in durees].index(duree),
         "dureesMs": [d for d, _ in durees], "applis": applis}
    for (groupe, cle), defaut in NOTIFS_BASCULES.items():
        d[cle] = _vrai(g.get((groupe,), {}), cle, defaut)
    return d


# --------------------------------------------------------------------------- Périphériques
# Fabricant USB → marque et outils libres qui savent régler ses appareils (sans le logiciel Windows).
OUTILS = {
    "solaar": {"nom": "Solaar", "flatpak": "io.github.pwr_solaar.solaar",
               "role": "Récepteurs, souris et claviers Logitech : batterie, boutons, appairage"},
    "piper": {"nom": "Piper", "flatpak": "org.freedesktop.Piper",
              "role": "Souris de jeu : sensibilité (DPI), boutons, éclairage"},
    "tablette": {"nom": "Tablette graphique", "kcm": "kcm_tablet", "role": "Zone, pression et boutons du stylet"},
    "manette": {"nom": "Reconnue automatiquement", "role": "Manettes : prêtes pour Steam et les jeux, sans rien installer"},
}
FABRICANTS = {
    "046d": ("Logitech", ["solaar", "piper"]), "1532": ("Razer", ["piper"]),
    "1b1c": ("Corsair", []), "1038": ("SteelSeries", ["piper"]),
    "0951": ("HyperX", []), "03f0": ("HyperX", []), "0b05": ("ASUS", []),
    "1e71": ("NZXT", []), "3633": ("Glorious", []), "258a": ("Glorious", []),
    "1044": ("Gigabyte", []), "1462": ("MSI", []), "0738": ("Mad Catz", ["piper"]),
    "056a": ("Wacom", ["tablette"]), "28bd": ("XP-Pen", ["tablette"]), "256c": ("Huion", ["tablette"]),
    "045e": ("Microsoft (Xbox)", ["manette"]), "054c": ("Sony (PlayStation)", ["manette"]),
    "057e": ("Nintendo", ["manette"]), "2dc8": ("8BitDo", ["manette"]), "0f0d": ("Hori", ["manette"]),
}


# Souris et pavé tactile : réglés par le gestionnaire de fenêtres (KWin), qui applique tout de suite
# et retient le réglage par appareil. On parle à son service D-Bus avec busctl.
KWIN_ENTREE = ["busctl", "--user", "--json=short"]
DEFILEMENTS = [(0.5, "Très lent"), (0.75, "Lent"), (1.0, "Normal"), (1.5, "Rapide"), (2.0, "Très rapide"), (3.0, "Maximum")]
REGLAGES_POINTEUR = {"vitesse": ("pointerAcceleration", "d"), "inverse": ("naturalScroll", "b"), "gaucher": ("leftHanded", "b"),
                     "defilement": ("scrollFactor", "d"), "toucher": ("tapToClick", "b")}


def pointeurs():
    """Souris et pavés tactiles vus par KWin : {"souris": {...}, "pave": {...}}, absents s'il n'y en a pas."""
    code, out, _ = sh(KWIN_ENTREE + ["get-property", "org.kde.KWin", "/org/kde/KWin/InputDevice",
                                     "org.kde.KWin.InputDeviceManager", "devicesSysNames"], 5)
    try:
        noms = json.loads(out)["data"] if code == 0 else []
    except (ValueError, KeyError, TypeError):
        noms = []
    res = {}
    for nom in noms:
        code, out, _ = sh(KWIN_ENTREE + ["call", "org.kde.KWin", "/org/kde/KWin/InputDevice/" + nom,
                                         "org.freedesktop.DBus.Properties", "GetAll", "s", "org.kde.KWin.InputDevice"], 5)
        try:
            p = {k: v.get("data") for k, v in json.loads(out)["data"][0].items()} if code == 0 else {}
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            p = {}
        if not p.get("pointer") or not p.get("supportsPointerAcceleration") or p.get("enabled") is False:
            continue
        genre = "pave" if p.get("touchpad") else "souris"
        if genre in res:                       # même réglage pour tous les appareils du même genre
            res[genre]["appareils"].append(nom)
            continue
        facteur = p.get("scrollFactor") or 1.0
        res[genre] = {"appareils": [nom], "nom": p.get("name") or "",
                      "vitesse": round((float(p.get("pointerAcceleration") or 0) + 1) * 50),
                      "plat": bool(p.get("pointerAccelerationProfileFlat")),
                      "inverse": bool(p.get("naturalScroll")), "gaucher": bool(p.get("leftHanded")),
                      "toucher": bool(p.get("tapToClick")),
                      "defilement": min(range(len(DEFILEMENTS)), key=lambda i: abs(DEFILEMENTS[i][0] - facteur))}
    return res


# Disposition du clavier : réglage de Plasma (~/.config/kxkbrc, groupe Layout), relu par KWin dès
# qu'il est prévenu du changement. Tant que rien n'y est réglé, c'est la disposition du système.
CLAVIERS = [("fr", "", "Français (AZERTY)"), ("be", "", "Belge (AZERTY)"), ("ch", "fr", "Suisse romand (QWERTZ)"),
            ("ca", "", "Canadien français (QWERTY)"), ("ca", "multix", "Canadien multilingue"),
            ("us", "", "Anglais, États-Unis (QWERTY)"), ("us", "intl", "Anglais international (accents)"),
            ("gb", "", "Anglais, Royaume-Uni"), ("de", "", "Allemand (QWERTZ)"), ("es", "", "Espagnol"),
            ("it", "", "Italien"), ("pt", "", "Portugais")]


OUTIL_CLAVIER = "/usr/libexec/aetheros-clavier" if os.path.exists("/usr/libexec/aetheros-clavier") else shutil.which("aetheros-clavier")


def verr_maj():
    """Verr. maj comme sous Windows (voir /usr/libexec/aetheros-clavier) : {"azerty", "actif"}, ou rien."""
    if not OUTIL_CLAVIER:
        return {}
    try:
        return json.loads(sh([OUTIL_CLAVIER, "--etat"], 10)[1])
    except ValueError:
        return {}


def clavier(connu=None):
    """La liste des dispositions et celle en service. La carte reste affichée même quand rien n'est
    réglé (le clavier est alors américain) : c'est justement là qu'on a besoin de choisir."""
    g = lire_kconfig(os.path.join(HOME, ".config/kxkbrc")).get(("Layout",), {})
    if g.get("Use", "").lower() == "true" and g.get("LayoutList"):
        disposition, variante = g["LayoutList"].split(",")[0], g.get("VariantList", "").split(",")[0]
    elif connu and connu.get("disposition"):
        disposition, variante = connu["disposition"], connu.get("variante", "")
    else:
        statut = sh(["localectl", "status"], 5)[1]
        trouve = lambda cle: (re.search(cle + r":[ \t]*(\S+)", statut) or [None, ""])[1].split(",")[0]
        disposition, variante = trouve("X11 Layout"), trouve("X11 Variant")
        if not re.fullmatch(r"[a-z0-9_]+", disposition or ""):
            disposition, variante = "", ""
    options = list(CLAVIERS)
    if (disposition, variante) not in [(d, v) for d, v, _ in options]:
        if not disposition:
            options.insert(0, ("", "", "À choisir"))
        else:
            options.insert(0, (disposition, variante, f"Actuelle ({disposition}{' ' + variante if variante else ''})"))
    codes = [[d, v] for d, v, _ in options]
    return {"options": [{"label": t} for _, _, t in options], "courant": codes.index([disposition, variante]), "codes": codes}


def flatpaks_installes():
    return set(sh(["flatpak", "list", "--app", "--columns=application"], 20)[1].split())


def imprimantes():
    """Imprimantes que le système d'impression connaît ou voit sur le réseau (None s'il est absent)."""
    if not shutil.which("lpstat"):
        return None
    code, sortie, _ = sh(["lpstat", "-e"], 12)
    if code != 0:
        return []
    defaut = sh(["lpstat", "-d"], 8)[1].rpartition(": ")[2].strip()
    etats = {}
    for ligne in sh(["lpstat", "-p"], 8)[1].splitlines():
        mots = ligne.split()
        if len(mots) > 2 and mots[0] == "printer":
            etats[mots[1]] = "Impression en cours" if "printing" in ligne else "En pause" if "disabled" in ligne else "Prête"
    attente = {}
    for ligne in sh(["lpstat", "-o"], 8)[1].splitlines():
        nom = ligne.split()[0].rpartition("-")[0] if ligne.split() else ""
        attente[nom] = attente.get(nom, 0) + 1
    liste = []
    for nom in sortie.split():
        n = attente.get(nom, 0)
        etat = etats.get(nom, "Prête")
        if n:
            etat += f" · {n} document{'s' if n > 1 else ''} en attente"
        liste.append({"id": nom, "nom": nom.replace("_", " "), "etat": etat, "defaut": nom == defaut, "attente": n})
    return liste


def load_raccourcis():
    """Raccourcis clavier du bureau, prêts à montrer (voir raccourcis.py)."""
    try:
        return raccourcis.montrer(raccourcis.lire())
    except Exception:              # un fichier de Plasma inattendu ne doit pas emporter la page
        return []


def load_peripheriques():
    poses = flatpaks_installes()
    appareils = []
    for ligne in sh(["lsusb"], 10)[1].splitlines():
        parts = ligne.split()
        if len(parts) < 6 or "root hub" in ligne:
            continue
        vid = parts[5].split(":")[0].lower()
        if vid not in FABRICANTS:
            continue
        marque, outils = FABRICANTS[vid]
        nom = " ".join(parts[6:])
        nom = re.sub(r"^.*?\b(Inc\.|Corp\.|Co\.,? ?Ltd\.?|Ltd\.?|GmbH|LLC|Technology Co\.)\s*", "", nom) or nom or marque
        if any(a["nom"] == nom for a in appareils):
            continue
        appareils.append({"nom": nom, "marque": marque, "outils": [
            dict(OUTILS[o], id=o, installe=OUTILS[o].get("flatpak", "") in poses or "flatpak" not in OUTILS[o])
            for o in outils]})
    # un seul groupe par marque : deux appareils ASUS donnent une rubrique « ASUS » avec leurs deux noms,
    # et les outils de la marque ne sont proposés qu'une fois
    groupes = {}
    for a in appareils:
        g = groupes.setdefault(a["marque"], {"marque": a["marque"], "noms": [], "outils": []})
        g["noms"].append(a["nom"])
        g["outils"] += [o for o in a["outils"] if all(o["id"] != x["id"] for x in g["outils"])]
    appareils = list(groupes.values())
    vm = verr_maj()
    return {"appareils": appareils, "modeWindows": bool(shutil.which("aetheros-mode-windows")),
            "pointeurs": pointeurs(), "defilements": [{"label": t} for _, t in DEFILEMENTS],
            "clavier": clavier(vm), "clavierPossible": bool(shutil.which("kwriteconfig6")), "verrMaj": vm,
            "verrNum": verr_num(),
            "raccourcis": load_raccourcis(), "touches": [{"label": nom, "cle": cle} for cle, nom, _ in raccourcis.TOUCHES],
            "imprimantes": imprimantes(), "rgb": rgb.etat()}


def verr_num():
    """Verr. num est-il allumé à l'ouverture de session ? (réglage de KWin : 0 allumé, 1 éteint, 2 laissé
    tel quel ; AetherOS le règle sur « allumé » pour tout le système, chacun peut le changer)"""
    return sh(["kreadconfig6", "--file", "kcminputrc", "--group", "Keyboard", "--key", "NumLock", "--default", "2"])[1].strip() == "0"


# --------------------------------------------------------------------------- Énergie
# Réglages de veille de Plasma (~/.config/powerdevilrc), par profil : secteur (AC) et batterie.
ENERGIE = "powerdevilrc"
ECRAN_APRES = [(300, "5 minutes"), (600, "10 minutes"), (900, "15 minutes"), (1800, "30 minutes"), (3600, "1 heure"), (0, "Jamais")]
VEILLE_APRES = [(900, "15 minutes"), (1800, "30 minutes"), (3600, "1 heure"), (7200, "2 heures"), (0, "Jamais")]
BOUTON = [(1, "Mettre en veille"), (8, "Éteindre"), (16, "Demander quoi faire"), (64, "Éteindre l'écran"), (0, "Ne rien faire")]


def _choix(options, valeur):
    """Options d'une liste et rang de la valeur réglée ; « Automatique » en tête tant que rien n'est réglé."""
    valeurs = [v for v, _ in options]
    if valeur in valeurs:
        return [{"label": t} for _, t in options], valeurs.index(valeur), valeurs
    return [{"label": "Automatique"}] + [{"label": t} for _, t in options], 0, [None] + valeurs


def _entier(groupe, cle):
    try:
        return int(groupe.get(cle, ""))
    except ValueError:
        return None


def load_energie():
    g = lire_kconfig(os.path.join(HOME, ".config", ENERGIE))
    ecran, veille = g.get(("AC", "Display"), {}), g.get(("AC", "SuspendAndShutdown"), {})
    apres = _entier(ecran, "TurnOffDisplayIdleTimeoutSec")
    if ecran.get("TurnOffDisplayWhenIdle", "").lower() == "false":
        apres = 0
    dodo = _entier(veille, "AutoSuspendIdleTimeoutSec")
    if _entier(veille, "AutoSuspendAction") == 0:
        dodo = 0
    d = {"possible": bool(shutil.which("kwriteconfig6")),
         "batterie": any(n.startswith("BAT") for n in (os.listdir("/sys/class/power_supply") if os.path.isdir("/sys/class/power_supply") else []))}
    for nom, options, valeur in (("ecran", ECRAN_APRES, apres), ("veille", VEILLE_APRES, dodo), ("bouton", BOUTON, _entier(veille, "PowerButtonAction"))):
        d[nom + "s"], d[nom], d[nom + "Valeurs"] = _choix(options, valeur)
    return d


# --------------------------------------------------------------------------- Ventilateurs
OUTIL_VENTILO = os.environ.get("AETHEROS_VENTILATEURS") or next(
    (c for c in ("/usr/libexec/aetheros-ventilateurs",
                 os.path.join(HERE, "..", "distro/system_files/usr/libexec/aetheros-ventilateurs")) if os.path.exists(c)), "")
# (profil de l'outil, nom, ce que ça fait)
PROFILS_VENTILO = [
    ("carte", "Carte mère", "Le réglage par défaut, celui du BIOS. AetherOS ne touche à rien."),
    ("silencieux", "Silencieux", "Le moins de bruit possible ; le PC chauffe un peu plus avant que ça souffle."),
    ("equilibre", "Équilibré", "Calme au repos, et ça souffle franchement quand le PC travaille."),
    ("performance", "Performance", "Refroidit tôt et fort : plus de bruit, des températures plus basses en jeu."),
    ("perso", "Personnalisé", "Votre courbe, tracée ci-dessous."),
]
TRANSITIONS_VENTILO = [
    ("douce", "Progressivement", "La vitesse monte et redescend par paliers, sans à-coups."),
    ("directe", "D'un coup", "La vitesse suit la courbe tout de suite, à chaque mesure."),
]
ROLES_VENTILO = [("processeur", "Processeur"), ("boitier", "Boîtier"), ("pompe", "Pompe"), ("aucun", "Ne pas régler")]
_ventilo = []


def outil_ventilo():
    """L'outil des ventilateurs, chargé comme un module : lire l'état ne demande aucun droit."""
    if not _ventilo:
        module = None
        if OUTIL_VENTILO:
            try:
                import importlib.machinery
                import importlib.util
                chargeur = importlib.machinery.SourceFileLoader("aetheros_ventilateurs", OUTIL_VENTILO)
                module = importlib.util.module_from_spec(importlib.util.spec_from_loader("aetheros_ventilateurs", chargeur))
                chargeur.exec_module(module)
            except Exception:           # outil absent ou abîmé : la page le dit, rien ne casse
                module = None
        _ventilo.append(module)
    return _ventilo[0]


def _degres(valeur):
    return f"{round(valeur)} °C" if isinstance(valeur, (int, float)) else ""


def ventilateurs_vivants():
    """Ce qui bouge : températures et vitesses (relu toutes les deux secondes par la page)."""
    outil = outil_ventilo()
    try:
        e = outil.etat() if outil else None
    except Exception:
        e = None
    if not e:
        return {"lu": False, "possible": False, "raison": "Les ventilateurs ne peuvent pas être lus sur ce PC.",
                "temperatures": [], "ventilateurs": [], "profil": 0, "actif": False, "arret": "", "carte": ""}
    roles = [r for r, _ in ROLES_VENTILO]
    t = e["temperatures"]
    temperatures = [{"nom": nom, "texte": _degres(t.get(cle)), "part": min(1.0, max(0.0, (t[cle] - 20) / 75)),
                     # orange à partir de 80 °C, rouge à 90 : en dessous, un PC qui travaille est dans son état normal
                     "etat": "chaud" if t[cle] >= 90 else "tiede" if t[cle] >= 80 else ""}
                    for cle, nom in (("processeur", "Processeur"), ("graphique", "Carte graphique"), ("carte", "Carte mère"))
                    if isinstance(t.get(cle), (int, float))]
    liste = []
    for v in e["ventilateurs"]:
        sur_carte = v["ou"] == "carte mère"
        if not sur_carte:
            detail = "Réglé par la carte graphique elle-même"
        elif not v["reglable"]:
            detail = "La carte mère ne laisse pas régler sa vitesse"
        elif v["role"] == "aucun":
            detail = "Laissé à la carte mère"
        else:
            tenu = "Tenue par AetherOS" if v["role"] == "pompe" else "Tenu par AetherOS"
            regle = "Réglée par la carte mère" if v["role"] == "pompe" else "Réglé par la carte mère"
            detail = (tenu if v["tenu"] else regle) + (" · rôle supposé" if v["suppose"] else "")
            if v.get("cale"):           # il s'est arrêté à basse vitesse : le service l'a relancé et le garde plus haut
                detail += f" · calait plus bas, gardé à {round(v['plancher'] * 100)} % au moins"
            elif v["tours"] == 0:
                detail += " · à l'arrêt"
        liste.append({"id": v["id"], "nom": v["nom"], "detail": detail, "tours": f"{v['tours']} tr/min",
                      "sortie": f"Sortie {v['id'].rsplit(':', 1)[1]} de la carte mère" if sur_carte else "",
                      "part": v["part"] if v["part"] >= 0 else 0, "pct": f"{round(v['part'] * 100)} %" if v["part"] >= 0 else "",
                      "reglable": bool(v["reglable"]), "role": roles.index(v["role"]) if v["role"] in roles else 3})
    profils = [p for p, _, _ in PROFILS_VENTILO]
    # la température que suit chaque courbe : le processeur ; le boîtier suit aussi la carte graphique (10 °C plus haut)
    chaud = [x for x in (t.get("processeur"), (t["graphique"] - 10) if isinstance(t.get("graphique"), (int, float)) else None)
             if isinstance(x, (int, float))]
    suivies = {"processeur": t.get("processeur") if isinstance(t.get("processeur"), (int, float)) else -1,
               "boitier": max(chaud) if chaud else -1}
    suivies["pompe"] = suivies["processeur"]        # la pompe suit le processeur
    return {"lu": True, "possible": bool(e["possible"]), "raison": e["raison"], "carte": e["carte"],
            "temperatures": temperatures, "ventilateurs": liste, "suivies": suivies, "brut": e,
            "profil": profils.index(e["profil"]) if e["profil"] in profils else 0,
            "actif": bool(e["actif"]), "arret": e.get("arret", "")}


def load_ventilateurs():
    d = ventilateurs_vivants()
    e = d.pop("brut", None) or {}
    conseille = "equilibre"
    d["profils"] = [{"label": nom + (" (conseillé)" if p == conseille else "")} for p, nom, _ in PROFILS_VENTILO]
    d["explications"] = [texte for _, _, texte in PROFILS_VENTILO]
    # les courbes de chaque profil, calées sur ce processeur : [température en °C, vitesse en %]
    courbes = e.get("courbes") or {}
    d["courbes"] = [{role: [[round(t), round(p * 100)] for t, p in points] for role, points in (courbes.get(p) or {}).items()}
                    for p, _, _ in PROFILS_VENTILO]
    d["conseille"] = [p for p, _, _ in PROFILS_VENTILO].index(conseille)
    d["perso"] = len(PROFILS_VENTILO) - 1
    d["planchers"] = {role: round(v * 100) for role, v in (e.get("planchers") or {}).items()}
    puce = e.get("processeur") or {}
    # jusqu'où une courbe se trace : la limite du processeur (le moteur accepte des points jusqu'à 100 °C)
    d["limite"] = max(60, min(100, round(puce.get("limite") or 95)))
    if puce.get("nom"):
        d["puce"] = (f"{puce['nom']} : limite de {round(puce['limite'])} °C" if puce.get("connue")
                     else f"{puce['nom']} : limite inconnue, {round(puce['limite'])} °C supposés")
    else:
        d["puce"] = ""
    d["roles"] = [{"label": nom} for _, nom in ROLES_VENTILO]
    d["pompe"] = any(v["role"] == 2 for v in d["ventilateurs"])
    # les ventilateurs qui suivent une courbe : chacun la sienne, et sa façon de changer de vitesse
    d["transitions"] = [{"label": nom} for _, nom, _ in TRANSITIONS_VENTILO]
    d["transitionsTextes"] = [texte for _, _, texte in TRANSITIONS_VENTILO]
    noms = {v["id"]: v["nom"] for v in d["ventilateurs"]}
    d["courbables"] = [{"id": v["id"], "nom": noms.get(v["id"], v["nom"]), "cle": v["role"],
                        "courbe": [[round(t), round(p * 100)] for t, p in v["courbe"]],
                        "plancher": round((v.get("plancher") or 0) * 100),
                        "transition": 1 if v.get("transition") == "directe" else 0}
                       for v in e.get("ventilateurs") or [] if v.get("courbe")]
    return d


# --------------------------------------------------------------------------- Programmes Windows
_TAILLES_PREFIXES = {}       # chemin -> (heure, taille) : « du » sur un préfixe de plusieurs Go prend des dizaines de secondes


def taille_prefixe(path):
    """La taille d'un préfixe Wine, relue au plus toutes les dix minutes (la page se relit toutes les 8 s pendant
    l'installation de Windows : un « du » à chaque fois occupait le disque pour rien)."""
    vu = _TAILLES_PREFIXES.get(path)
    if vu and time.monotonic() - vu[0] < 600:
        return vu[1]
    size = sh(["du", "-sb", path], 40)[1].split("\t")[0]
    _TAILLES_PREFIXES[path] = (time.monotonic(), size)
    return size


def load_windows():
    items = []
    try:
        names = sorted(os.listdir(PREFIXES), key=str.lower)
    except OSError:
        names = []
    for name in names:
        path = os.path.join(PREFIXES, name)
        if not os.path.isdir(path):
            continue
        size = taille_prefixe(path)
        try:
            used = time.strftime("%d/%m/%Y", time.localtime(os.path.getmtime(path)))
        except OSError:
            used = ""
        items.append({"name": name, "path": path, "size": human(int(size)) if size.isdigit() else "",
                      "used": used})
    mode = {}
    if shutil.which("aetheros-mode-windows"):
        code, out, _ = sh(["aetheros-mode-windows", "etat"], 60)
        try:
            mode = json.loads(out) if code == 0 else {}
        except ValueError:
            mode = {}
    return {"items": items, "mode": mode}


# --------------------------------------------------------------------------- Sécurité
_core = None


def core():
    """Le module exedoctor : la sécurité des programmes Windows y est définie une seule fois."""
    global _core
    if _core is None:
        import importlib.machinery
        import importlib.util
        path = next((p for p in (os.path.join(HERE, "..", "exedoctor", "exedoctor.py"), "/usr/bin/exedoctor")
                     if os.path.isfile(p)), "/usr/bin/exedoctor")
        loader = importlib.machinery.SourceFileLoader("exedoctor_core", path)
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader("exedoctor_core", loader))
        loader.exec_module(module)
        _core = module
    return _core


ZONE_MAISON = "AetherMaison"


def load_parefeu():
    """Réseaux connectés (de confiance ou publics) et adresses bloquées."""
    networks = []
    _, out, _ = sh(["nmcli", "-t", "-e", "no", "-f", "UUID,TYPE,DEVICE,NAME", "connection", "show", "--active"])
    for line in out.splitlines():
        parts = line.split(":", 3)
        if len(parts) < 4 or parts[1] not in ("802-11-wireless", "802-3-ethernet"):
            continue
        zone = sh(["nmcli", "-g", "connection.zone", "connection", "show", "uuid", parts[0]])[1]
        wifi = parts[1] == "802-11-wireless"
        networks.append({"uuid": parts[0], "name": parts[3] if wifi else "Réseau filaire", "wifi": wifi,
                         "trusted": zone == ZONE_MAISON})
    _, out, _ = sh(["firewall-cmd", "--zone=drop", "--list-sources"])
    return networks, sorted(out.split())


def load_securite():
    c = core()
    networks, banned = load_parefeu()
    db = c.antivirus_db()
    history = []
    for h in reversed(c.sec_load(c.SEC_STATE, {}).get("history", [])):
        row = c.security_row({"sig": h.get("sig", {"state": "unknown"}), "av": h.get("av", {"state": "unavailable"}),
                              "rep": h.get("rep", {})})
        history.append({"name": h.get("name", ""), "title": row["title"], "state": row["state"],
                        "date": time.strftime("%d/%m/%Y à %H:%M", time.localtime(h.get("date", 0)))})
    return {"installed": bool(shutil.which("clamscan")), "enabled": c.antivirus_enabled(),
            "reputation": c.reputation_enabled(),
            "definitions": time.strftime("%d/%m/%Y", time.localtime(db)) if db else "",
            "firewall": sh(["systemctl", "is-active", "firewalld"])[1] == "active",
            "selinux": sh(["getenforce"])[1] == "Enforcing",
            "networks": networks, "banned": banned,
            "history": history[:20]}


# --------------------------------------------------------------------------- Mises à jour
def load_maj():
    code, out, _ = sh(["rpm-ostree", "status", "--json"], 30)
    try:
        deps = json.loads(out).get("deployments", []) if code == 0 else []
    except ValueError:
        deps = []
    booted = next((d for d in deps if d.get("booted")), {})
    staged = next((d for d in deps if d.get("staged")), None)
    previous = next((d for d in deps if not d.get("booted") and not d.get("staged")), None)

    def day(d):
        try:
            return time.strftime("%d/%m/%Y à %H:%M", time.localtime(int(d.get("timestamp", 0))))
        except (TypeError, ValueError):
            return ""
    return {"version": booted.get("version", ""), "date": day(booted), "restart": staged is not None,
            "stagedDate": day(staged) if staged else "",
            "previous": ({"version": previous.get("version", ""), "date": day(previous)} if previous else {})}


# Réglages du bureau remis à zéro par « Remettre le bureau comme au premier jour » (ceux d'AetherOS
# s'appliquent de nouveau à la prochaine ouverture de session). Le clavier et l'écran sont gardés.
BUREAU = ["plasma-org.kde.plasma.desktop-appletsrc", "plasmashellrc", "plasmarc", "kwinrc", "kdeglobals",
          "kglobalshortcutsrc", "kwinrulesrc", "breezerc", "kcminputrc", "ksplashrc", "kscreenlockerrc",
          "dolphinrc", "konsolerc", "krunnerrc", "plasmanotifyrc", "gtk-3.0/settings.ini", "gtk-4.0/settings.ini"]


def load_espace():
    """La place d'AetherOS et de Windows sur chaque disque fixe, et ce qui est possible (rien n'est modifié ici)."""
    code, out, _ = sh(["lsblk", "-J", "-b", "-o",
                       "NAME,PATH,TYPE,SIZE,START,PARTTYPE,PARTLABEL,PARTUUID,FSTYPE,LABEL,FSUSED,MOUNTPOINTS,RM,TRAN,MODEL"])
    try:
        disques_bruts = json.loads(out).get("blockdevices", []) if code == 0 else []
    except ValueError:
        disques_bruts = []
    resultat = []
    for brut in disques_bruts:
        if brut.get("type") != "disk" or brut.get("rm") or (brut.get("tran") or "") == "usb" or not brut.get("children"):
            continue
        try:
            table, infos = espace.depuis_lsblk(brut)
            d = espace.disposition(table, infos)
            actions = espace.possibilites(d)
        except (KeyError, ValueError, TypeError):
            continue
        total = max(1, d["taille"])
        elements = [(p["debut"], "part", p) for p in d["parts"]] + [(l["debut"], "libre", l) for l in d["libres"]]
        segments = []
        for _, genre, e in sorted(elements, key=lambda x: x[0]):
            if genre == "libre":
                segments.append({"nom": "Place libre", "role": "libre", "taille": taille_disque(e["taille"]),
                                 "part": e["taille"] / total, "detail": "Non utilisée"})
            else:
                nom = espace.NOMS.get(e["role"], "Partition")
                if e["etiquette"] and e["role"] in ("windows", "linux", "autre"):
                    nom += " · " + e["etiquette"]
                detail = ""
                if e["utilise"] is not None:
                    detail = f"{taille_disque(e['utilise'])} utilisés sur {taille_disque(e['taille'])}"
                segments.append({"nom": nom, "role": e["role"], "taille": taille_disque(e["taille"]),
                                 "part": e["taille"] / total, "detail": detail})
        lignes = []
        for a in actions:
            p = next(x for x in d["parts"] if x["noeud"] == a["partition"])
            nom = espace.NOMS.get(p["role"], "Partition")
            if a["action"] == "refus" and p["role"] in ("efi", "recuperation"):
                continue                        # du bruit : personne ne veut toucher à ces partitions
            titre = {"agrandir": f"{nom} peut grandir de {taille_disque(a['taille_max'])} au plus",
                     "reduire": f"{nom} peut rendre {taille_disque(a['taille_max'])} au plus",
                     "rendre": f"{taille_disque(a['taille_max'])} peuvent revenir à {nom}",
                     "refus": nom + " : on n'y touche pas ici"}[a["action"]]
            lignes.append({"titre": titre, "sub": a["pourquoi"], "action": a["action"]})
        modele = " ".join((brut.get("model") or "").split())
        resultat.append({"nom": modele or "Disque", "taille": taille_disque(d["taille"]), "segments": segments,
                         "lignes": lignes, "chemin": brut.get("path") or ""})
    return {"disques": resultat}


LOADERS = {"systeme": load_systeme, "affichage": load_affichage, "son": load_son, "notifications": load_notifications, "energie": load_energie, "ventilateurs": load_ventilateurs, "reseau": load_reseau,
           "bluetooth": load_bluetooth, "apparence": load_apparence, "comptes": load_comptes, "jeux": load_jeux,
           "peripheriques": load_peripheriques,
           "windows": load_windows,
           "securite": load_securite, "maj": load_maj, "espace": load_espace}


class Backend(QObject):
    dataChanged = Signal()
    busyChanged = Signal()
    noticeChanged = Signal()
    pageChanged = Signal()
    displayPendingChanged = Signal()
    darkChanged = Signal()
    _themed = Signal(bool)
    _theme_verrou = threading.Lock()
    _theme_voulu = None
    _theme_en_cours = False
    _style_voulu = None
    _style_en_cours = False
    _bureau_verrou = threading.Lock()       # un seul changement du bureau (thème, style) à la fois
    updateChanged = Signal()
    raiseRequested = Signal()
    _loaded = Signal(str, object)
    _said = Signal(str, str)
    _update = Signal(str, str, float, str, str)

    def __init__(self, page, rubrique=""):
        super().__init__()
        self._rubrique = rubrique
        self._data = {p: {} for p in PAGES}
        self._busy = set()
        self._notice = {"text": "", "level": "info"}
        self._page = page if page in PAGES else PAGES[0]
        self._previous = None            # arguments de kscreen-doctor qui rétablissent l'affichage d'avant
        self._upd = {"state": "idle", "text": "", "part": -1.0, "detail": "", "rythme": ""}
        self._dark = is_dark()
        self._themed.connect(self._on_themed)
        self._loaded.connect(self._on_loaded)
        self._said.connect(self._on_said)
        self._update.connect(self._on_update)

    # ---- rubrique à montrer en arrivant sur la page (un mot de son titre), vide une fois montrée
    rubriqueChanged = Signal()

    @Property(str, notify=rubriqueChanged)
    def rubrique(self):
        return self._rubrique

    def demander_rubrique(self, mot):
        self._rubrique = mot
        self.rubriqueChanged.emit()

    @Slot()
    def rubriqueVue(self):
        self.demander_rubrique("")

    # ---- état exposé à l'interface
    @Property("QVariantMap", notify=dataChanged)
    def data(self):
        return self._data

    @Property("QVariantList", notify=busyChanged)
    def busy(self):
        return sorted(self._busy)

    @Property("QVariantMap", notify=noticeChanged)
    def notice(self):
        return self._notice

    @Property(str, notify=pageChanged)
    def page(self):
        return self._page

    @Property(bool, notify=displayPendingChanged)
    def displayPending(self):
        return self._previous is not None

    @Property("QVariantMap", notify=updateChanged)
    def update(self):
        return self._upd

    @Property(bool, notify=darkChanged)
    def dark(self):
        return self._dark

    fondChanged = Signal()

    @Property(str, notify=fondChanged)
    def fond(self):
        """Adresse de l'image du fond d'écran, floutée derrière les panneaux."""
        chemin = fond_image(self._dark)
        return QUrl.fromLocalFile(chemin).toString() if chemin else ""

    @Property("QVariantMap", constant=True)
    def utilisateur(self):
        return utilisateur()

    @Slot(result="QVariantMap")
    def mesures(self):
        resultat, self._cpu = mesures(getattr(self, "_cpu", None))
        return resultat

    def _on_themed(self, dark):
        if dark != self._dark:
            self._dark = dark
            self.darkChanged.emit()
            self.fondChanged.emit()

    # ---- mécanique
    def _on_loaded(self, page, value):
        self._data = dict(self._data, **{page: value})
        self._busy.discard(page)
        self.dataChanged.emit()
        self.busyChanged.emit()
        if page == "maj" and isinstance(value, dict) and value.get("restart"):
            self._verifier_plus_recent()
        if page == "apparence":
            self.fondChanged.emit()

    def _on_said(self, text, level):
        self._notice = {"text": text, "level": level}
        self.noticeChanged.emit()

    def _on_update(self, state, text, part=-1.0, detail="", rythme=""):
        """part : où en est la mise à jour, de 0 à 1 ; négative quand on ne le sait pas.
        detail : « 382 Mo sur 1,2 Go » ; rythme : « 12,4 Mo/s · environ 2 min »."""
        self._upd = {"state": state, "text": text, "part": part, "detail": detail, "rythme": rythme}
        self.updateChanged.emit()

    def _thread(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    def _load(self, page):
        try:
            value = LOADERS[page]()
        except Exception as err:      # une page en panne ne doit pas emporter la fenêtre
            value = {"error": str(err)}
        self._loaded.emit(page, value)

    def _act(self, page, cmd, ok="", fail="", timeout=30):
        """Exécute une commande en arrière-plan, signale un échec, puis relit la page."""
        def job():
            code, _, err = sh(cmd, timeout)
            if code != 0 and refus_du_mot_de_passe(code, err):
                pass                    # la personne a fermé la carte du mot de passe : elle le sait, rien à dire
            elif code != 0 and fail:
                self._said.emit(fail + (f" ({err.splitlines()[-1]})" if err else ""), "bad")
            elif code == 0 and ok:
                self._said.emit(ok, "ok")
            if code == 0 and page == "affichage":
                sh([OUTIL_FONDS], 60)   # les écrans ont changé : le fond d'AetherOS se recadre d'un écran à l'autre
            if page:
                self._load(page)
        self._thread(job)

    @Slot(str)
    def open(self, page):
        if page in PAGES and page != self._page:
            self._page = page
            self.pageChanged.emit()
        self.refresh(self._page)

    @Slot(str)
    def refresh(self, page):
        if page in LOADERS and page not in self._busy:
            self._busy.add(page)
            self.busyChanged.emit()
            self._thread(self._load, page)

    @Slot()
    def clearNotice(self):
        self._on_said("", "info")

    # ---- disques
    @Slot(str)
    def ouvrirDisque(self, chemin):
        """Ouvre un disque dans l'explorateur ; une partition pas encore ouverte est d'abord montée
        (le système demande le mot de passe si c'est un disque interne)."""
        volume = next((v for v in self._data["systeme"].get("disques", []) if v["chemin"] == chemin), None)
        if not volume:
            return

        def job():
            dossier = volume["dossier"]
            if not dossier:
                code, out, err = sh(["udisksctl", "mount", "--no-user-interaction", "-b", chemin], 60)
                if code != 0:
                    code, out, err = sh(["udisksctl", "mount", "-b", chemin], 120)
                dossier = next((v["dossier"] for v in disques() if v["chemin"] == chemin), "")
                if code != 0 or not dossier:
                    raison = "Windows l'a laissé en veille : démarrez Windows puis éteignez-le complètement." \
                        if any(m in (out + err).lower() for m in ("hibernat", "unclean", "dirty")) else ""
                    self._said.emit("Ce disque n'a pas pu être ouvert. " + raison, "bad")
                    return
            subprocess.Popen(["xdg-open", dossier], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            self._load("systeme")
        self._thread(job)

    # ---- affichage
    @Slot(str, int, int)
    def setResolution(self, output, w, h):
        cur = next((o for o in self._data["affichage"].get("outputs", []) if o["name"] == output), None)
        mode = mode_for(output, w, h)
        if not cur or not mode or mode == cur["modeId"]:
            return
        self._previous = [f"output.{output}.mode.{cur['modeId']}"]
        self.displayPendingChanged.emit()
        self._act("affichage", ["kscreen-doctor", f"output.{output}.mode.{mode}"],
                  fail="Cette définition n'a pas pu être appliquée.")

    @Slot(str, str)
    def setRate(self, output, mode):
        cur = next((o for o in self._data["affichage"].get("outputs", []) if o["name"] == output), None)
        if not cur or mode == cur["modeId"]:
            return
        self._previous = [f"output.{output}.mode.{cur['modeId']}"]
        self.displayPendingChanged.emit()
        self._act("affichage", ["kscreen-doctor", f"output.{output}.mode.{mode}"],
                  fail="Cette fréquence n'a pas pu être appliquée.")

    @Slot()
    def keepDisplay(self):
        self._previous = None
        self.displayPendingChanged.emit()

    @Slot()
    def revertDisplay(self):
        if self._previous:
            retour = self._previous
            self._previous = None
            self.displayPendingChanged.emit()
            self._act("affichage", ["kscreen-doctor"] + retour)

    # ---- disposition des écrans (place sur le bureau, écran principal, orientation, allumé ou non)
    @staticmethod
    def _positions(ecrans):
        return [f"output.{e['name']}.position.{e['x']},{e['y']}" for e in ecrans]

    def _disposer(self, args, retour, fail):
        """Applique un changement d'écrans, avec « Conserver cet affichage ? » pour revenir en arrière."""
        self._previous = retour
        self.displayPendingChanged.emit()
        self._act("affichage", ["kscreen-doctor"] + args, fail=fail)

    @Slot(str, float, float)
    def placerEcran(self, nom, x, y):
        """Un écran vient d'être lâché sur le plan : la nouvelle disposition attend « Appliquer »."""
        page = self._data["affichage"]
        ecrans = page.get("ecrans", [])
        if not any(e["name"] == nom for e in ecrans):
            return
        places = {e["name"]: e for e in placer_ecran(ecrans, nom, x, y)}
        nouveaux = [dict(e, x=places[e["name"]]["x"], y=places[e["name"]]["y"]) for e in ecrans]
        actuels = {e["name"]: (e["x"], e["y"]) for e in resserrer([e for e in ecrans_branches() if e["enabled"]])}
        attente = any(actuels.get(e["name"]) != (e["x"], e["y"]) for e in nouveaux)
        self._data = dict(self._data, affichage=dict(page, ecrans=nouveaux, attente=attente))
        self.dataChanged.emit()

    @Slot()
    def appliquerDisposition(self):
        page = self._data["affichage"]
        if not page.get("attente"):
            return
        avant = [e for e in ecrans_branches() if e["enabled"]]
        self._disposer(self._positions(page["ecrans"]), self._positions(avant),
                       "Cette disposition n'a pas pu être appliquée.")

    @Slot()
    def annulerDisposition(self):
        self._thread(self._load, "affichage")

    @Slot(bool)
    def setPassage(self, actif):
        def job():
            ok = sh(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "aetheros-passageEnabled",
                     "--type", "bool", "true" if actif else "false"], 8)[0] == 0
            # KWin relit ses réglages : il charge ou décharge le script aussitôt
            sh(KWIN_ENTREE + ["call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure"], 8)
            if not actif:       # le pointeur virtuel n'a plus de raison d'être
                sh(KWIN_ENTREE + ["call", "--auto-start=no", "org.aetheros.Passage", "/org/aetheros/Passage",
                                  "org.aetheros.Passage", "Quitter"], 5)
            if not ok:
                self._said.emit("Le réglage n'a pas pu être changé.", "bad")
            self._load("affichage")
        self._thread(job)

    @Slot(str)
    def setPrincipal(self, nom):
        self._act("affichage", ["kscreen-doctor", f"output.{nom}.primary"],
                  fail="L'écran principal n'a pas pu être changé.")

    @Slot(str, str)
    def setOrientation(self, nom, cle):
        avant = [e for e in ecrans_branches() if e["enabled"]]
        ecran = next((e for e in avant if e["name"] == nom), None)
        sens = next((r for r in ORIENTATIONS if r[0] == cle), None)
        if not ecran or not sens or sens[2] == ecran["rotation"]:
            return
        ancien = next((r[0] for r in ORIENTATIONS if r[2] == ecran["rotation"]), "normal")
        apres = [dict(e) for e in avant]
        tourne = next(e for e in apres if e["name"] == nom)
        if (sens[2] in (2, 8)) != (ecran["rotation"] in (2, 8)):       # paysage <-> portrait
            tourne["w"], tourne["h"] = tourne["h"], tourne["w"]
        apres = placer_ecran(apres, nom, tourne["x"], tourne["y"]) if len(apres) > 1 else resserrer(apres)
        self._disposer([f"output.{nom}.rotation.{cle}"] + self._positions(apres),
                       [f"output.{nom}.rotation.{ancien}"] + self._positions(avant),
                       "Cette orientation n'a pas pu être appliquée.")

    @Slot(str, str)
    def setVrr(self, nom, cle):
        if cle in [v[0] for v in VRR]:
            self._act("affichage", ["kscreen-doctor", f"output.{nom}.vrrpolicy.{cle}"],
                      fail="Ce réglage n'a pas pu être appliqué.")

    @Slot(str, bool)
    def setHdr(self, nom, actif):
        # le HDR va avec les couleurs étendues, comme dans les réglages de KDE
        etat = "enable" if actif else "disable"
        self._act("affichage", ["kscreen-doctor", f"output.{nom}.hdr.{etat}", f"output.{nom}.wcg.{etat}"],
                  fail="Le HDR n'a pas pu être changé sur cet écran.")

    # ---- calibrage HDR (voir hdr.py)
    def _ecran_nomme(self, nom):
        return next((o for o in (self._data.get("affichage") or {}).get("outputs", []) if o["name"] == nom), None)

    @Slot(str, "QVariantMap")
    def setCalibrageHdr(self, nom, reglages):
        """Pose des réglages du calibrage HDR de cet écran : {"pic", "moyenne", "noir", "sdr", "couleurs"},
        une valeur absente n'est pas touchée, une valeur nulle revient à ce que l'écran annonce."""
        try:
            args = hdr.commandes(nom, dict(reglages))
        except (ValueError, TypeError):
            return
        if args and self._ecran_nomme(nom):
            self._act("affichage", ["kscreen-doctor"] + args, fail="Le calibrage n'a pas pu être appliqué.")

    @Slot(str)
    def reinitCalibrageHdr(self, nom):
        self.setCalibrageHdr(nom, {"pic": None, "moyenne": None, "noir": None})

    @Slot(str)
    def exporterCalibrageHdr(self, nom):
        ecran = self._ecran_nomme(nom)
        c = (ecran or {}).get("calibrage")
        if not c:
            return

        def job():
            texte = hdr.exporter(ecran["label"], {"pic": c["pic"] if c["picRegle"] else None,
                                                  "moyenne": c["moyenne"] if c["moyenneRegle"] else None,
                                                  "noir": c["noir"] if c["noirRegle"] else None,
                                                  "sdr": c["sdr"], "couleurs": c["couleurs"]})
            propre = re.sub(r"[^\w .()\-]", "", ecran["label"]).strip() or nom
            chemin = choisir_fichier("enregistrer", "Exporter le calibrage HDR", sh(["xdg-user-dir", "DOCUMENTS"])[1] or HOME,
                                     f"Calibrage HDR {propre}.json", [("Calibrage HDR", ["*.json"])])
            if not chemin:
                return
            try:
                with open(chemin, "w", encoding="utf-8") as f:
                    f.write(texte)
            except OSError as err:
                self._said.emit(f"Le calibrage n'a pas pu être enregistré ({err.strerror}).", "bad")
                return
            self._said.emit(f"Calibrage exporté : {chemin}", "ok")
        self._thread(job)

    @Slot(str)
    def importerCalibrageHdr(self, nom):
        if not self._ecran_nomme(nom):
            return

        def job():
            chemin = choisir_fichier("ouvrir", "Importer un calibrage HDR", sh(["xdg-user-dir", "DOCUMENTS"])[1] or HOME, "",
                                     [("Calibrage HDR ou profil de couleurs", ["*.json", "*.icc", "*.icm"])])
            if not chemin:
                return
            try:
                if os.path.getsize(chemin) > 16 * 1024 * 1024:
                    raise ValueError("ce fichier est trop gros pour être un calibrage")
                with open(chemin, "rb") as f:
                    reglages, origine = hdr.importer(f.read())
                args = hdr.commandes(nom, reglages)
            except OSError as err:
                self._said.emit(f"Ce fichier n'a pas pu être lu ({err.strerror}).", "bad")
                return
            except ValueError as err:
                self._said.emit(f"Rien n'a été changé : {err}.", "bad")
                return
            code, _, erreur = sh(["kscreen-doctor"] + args, 30)
            if code != 0:
                self._said.emit("Le calibrage n'a pas pu être appliqué." + (f" ({erreur.splitlines()[-1]})" if erreur else ""), "bad")
            else:
                dit = ", ".join(x for x in (f"{reglages['pic']} nits au plus fort" if reglages.get("pic") else "",
                                            f"noir à {reglages['noir']:g} nit" if reglages.get("noir") is not None else "",
                                            f"contenu normal à {reglages['sdr']} nits" if "sdr" in reglages else "") if x)
                self._said.emit("Calibrage importé" + (f" ({origine})" if origine else "") + (f" : {dit}." if dit else "."), "ok")
            self._load("affichage")
        self._thread(job)

    @Slot(str)
    def mireHdr(self, nom):
        """Ouvre la mire sur cet écran, puis pose la valeur qui y a été gardée (ou remet celle d'avant)."""
        ecran = self._ecran_nomme(nom)
        c = (ecran or {}).get("calibrage")
        if not c or getattr(self, "_mire", False):
            return
        self._mire = True

        def job():
            try:
                try:
                    mire_retenir(nom, c["pic"] if c["picRegle"] else None)
                except OSError:
                    self._said.emit("La mire n'a pas pu s'ouvrir. Rien n'a été changé.", "bad")
                    return
                if sh(["kscreen-doctor", f"output.{nom}.maxBrightnessOverride.{hdr.PLEIN}"], 30)[0] != 0:
                    mire_rendre()
                    self._said.emit("La mire n'a pas pu s'ouvrir. Rien n'a été changé.", "bad")
                    return
                code, sortie, _ = sh([sys.executable, MIRE_PROGRAMME, nom, str(c["pic"]), str(c["sdr"]),
                                      str(c.get("luminosite", 100))], 1800)
                trouve = re.search(r"^pic (\d+)$", sortie, re.M) if code == 0 else None
                choisi = int(trouve.group(1)) if trouve else 0
                if not hdr.BORNES["pic"][0] <= choisi <= hdr.BORNES["pic"][1]:
                    choisi = 0
                pris = mire_rendre(choisi)
                if choisi and pris:
                    self._said.emit(f"Luminosité maximale réglée à {choisi} nits.", "ok")
                elif choisi:
                    self._said.emit("La valeur de la mire n'a pas pu être appliquée.", "bad")
                elif code != 0:
                    self._said.emit("La mire n'a pas pu s'ouvrir sur cet écran. Rien n'a été changé.", "bad")
            finally:
                self._mire = False
                self._load("affichage")
        self._thread(job)

    @Slot(str, bool)
    def setEcranActif(self, nom, actif):
        branches = ecrans_branches()
        ecran = next((e for e in branches if e["name"] == nom), None)
        avant = [e for e in branches if e["enabled"]]
        if not ecran or ecran["enabled"] == actif:
            return
        if not actif:
            if len(avant) < 2:
                self._on_said("C'est le seul écran allumé : il reste actif.", "info")
                return
            apres = resserrer([e for e in avant if e["name"] != nom])
            self._disposer([f"output.{nom}.disable"] + self._positions(apres),
                           [f"output.{nom}.enable"] + self._positions(avant),
                           "Cet écran n'a pas pu être éteint.")
        else:           # rallumé : posé à droite des autres
            droite = max((e["x"] + e["w"] for e in avant), default=0)
            haut = min((e["y"] for e in avant), default=0)
            apres = resserrer(avant + [dict(ecran, x=droite, y=haut)])
            self._disposer([f"output.{nom}.enable"] + self._positions(apres),
                           [f"output.{nom}.disable"] + self._positions(avant),
                           "Cet écran n'a pas pu être allumé.")

    @Slot(str, float)
    def setScale(self, output, scale):
        self._act("affichage", ["kscreen-doctor", f"output.{output}.scale.{scale:g}"],
                  fail="Cette taille d'affichage n'a pas pu être appliquée.")

    # ---- son
    @Slot(str, str, int)
    def setVolume(self, kind, name, percent):
        percent = max(0, min(100, percent))
        self._thread(sh, ["pactl", f"set-{kind}-volume", name, f"{percent}%"])

    @Slot(str, str, bool)
    def setMute(self, kind, name, mute):
        self._act("son", ["pactl", f"set-{kind}-mute", name, "1" if mute else "0"])

    @Slot(str, str)
    def setDefaultAudio(self, kind, name):
        self._act("son", ["pactl", f"set-default-{kind}", name],
                  fail="Ce périphérique audio n'a pas pu être sélectionné.")

    @Slot(int, str)
    def setSortieAppli(self, flux, sortie):
        """Envoie une application vers une sortie ; le système s'en souvient pour ses prochains sons."""
        self._act("son", ["pactl", "move-sink-input", str(flux), sortie],
                  fail="Cette application n'a pas pu être envoyée vers cette sortie.")

    # ---- réseau
    @Slot(bool)
    def setWifi(self, on):
        self._act("reseau", ["nmcli", "radio", "wifi", "on" if on else "off"],
                  fail="Le Wi-Fi n'a pas pu être modifié.")

    @Slot(str)
    def connectWifi(self, ssid):
        # Réseau ouvert ou déjà connu ; pour un réseau protégé nouveau, voir connectWifiSecret.
        self._on_said(f"Connexion à {ssid}…", "info")
        self._act("reseau", ["nmcli", "device", "wifi", "connect", ssid], ok=f"Connecté à {ssid}.",
                  fail=f"La connexion à {ssid} a échoué.", timeout=75)

    @Slot(str, str)
    def connectWifiSecret(self, ssid, secret):
        """Réseau protégé rejoint pour la première fois : le mot de passe est saisi dans notre formulaire."""
        self._rejoindre_wifi(ssid, secret, False)

    @Slot(str, str)
    def connectWifiHidden(self, ssid, secret):
        """Réseau masqué : on donne son nom soi-même."""
        self._rejoindre_wifi(ssid.strip(), secret, True)

    def _rejoindre_wifi(self, ssid, secret, masque):
        if not ssid or not secret:
            return
        self._on_said(f"Connexion à {ssid}…", "info")

        def job():
            commande = ["nmcli", "device", "wifi", "connect", ssid, "password", secret]
            if masque:
                commande += ["hidden", "yes"]
            code, _, err = sh(commande, 75)
            if code == 0:
                self._said.emit(f"Connecté à {ssid}.", "ok")
            else:
                # un essai raté laisse un profil inutilisable : on l'enlève pour pouvoir ressaisir le mot de passe
                sh(["nmcli", "connection", "delete", "id", ssid])
                self._said.emit(f"La connexion à {ssid} a échoué. Vérifiez le " + ("nom du réseau et le " if masque else "") + "mot de passe.", "bad")
            self._load("reseau")
        self._thread(job)

    # ---- adresse fixe
    def _connexion(self, nom):
        """Vrai si ce nom est bien la connexion d'un de nos appareils (rien d'autre n'est donné à nmcli)."""
        return bool(nom) and any(d.get("connection") == nom for d in self._data["reseau"].get("devices") or [])

    @Slot(str, str, str, str)
    def setAdresseFixe(self, connexion, adresse, passerelle, dns):
        if not self._connexion(connexion):
            return
        try:
            adresse, passerelle, serveurs = reseau.adresse_fixe(adresse, passerelle, dns)
        except reseau.Refus as refus:
            self._on_said(str(refus), "bad")
            return
        self._on_said("Application de l'adresse…", "info")

        def job():
            commande = ["nmcli", "connection", "modify", "id", connexion, "ipv4.method", "manual", "ipv4.addresses", adresse,
                        "ipv4.gateway", passerelle, "ipv4.dns", " ".join(s for s in serveurs if ":" not in s)]
            if any(":" in s for s in serveurs):
                commande += ["ipv6.dns", " ".join(s for s in serveurs if ":" in s)]
            code = sh(commande, 60)[0]
            if code == 0:
                code = sh(["nmcli", "connection", "up", "id", connexion], 75)[0]
            self._said.emit(f"Adresse fixe : {adresse.split('/')[0]}." if code == 0
                            else "L'adresse fixe n'a pas pu être appliquée. « Automatique » remet la connexion comme avant.",
                            "ok" if code == 0 else "bad")
            self._load("reseau")
        self._thread(job)

    @Slot(str)
    def setAdresseAuto(self, connexion):
        if not self._connexion(connexion):
            return
        self._on_said("Retour à l'adresse automatique…", "info")

        def job():
            code = sh(["nmcli", "connection", "modify", "id", connexion, "ipv4.method", "auto", "ipv4.addresses", "",
                       "ipv4.gateway", "", "ipv4.dns", "", "ipv6.dns", ""], 60)[0]
            if code == 0:
                code = sh(["nmcli", "connection", "up", "id", connexion], 75)[0]
            self._said.emit("L'adresse est de nouveau donnée par la box." if code == 0
                            else "Le retour à l'adresse automatique a échoué.", "ok" if code == 0 else "bad")
            self._load("reseau")
        self._thread(job)

    # ---- VPN
    def _vpn(self, nom):
        return bool(nom) and any(v["nom"] == nom for v in self._data["reseau"].get("vpns") or [])

    @Slot(str, bool)
    def setVpn(self, nom, on):
        if not self._vpn(nom):
            return
        self._on_said(f"Connexion à {nom}…" if on else f"Déconnexion de {nom}…", "info")
        self._act("reseau", ["nmcli", "connection", "up" if on else "down", "id", nom],
                  ok=f"{nom} est connecté." if on else f"{nom} est déconnecté.",
                  fail=f"{nom} n'a pas pu se connecter." if on else f"{nom} n'a pas pu se déconnecter.", timeout=75)

    @Slot(str)
    def removeVpn(self, nom):
        if self._vpn(nom):
            self._act("reseau", ["nmcli", "connection", "delete", "id", nom], ok=f"{nom} est retiré.",
                      fail=f"{nom} n'a pas pu être retiré.", timeout=40)

    @Slot()
    def importVpn(self):
        """Ajoute un VPN depuis le fichier que donne le fournisseur (WireGuard .conf, OpenVPN .ovpn)."""
        def job():
            chemin = choisir_fichier("ouvrir", "Choisir le fichier du VPN", sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME, "",
                                     [("Fichiers de VPN", ["*.conf", "*.ovpn"])])
            if not chemin:
                return
            try:
                with open(chemin, encoding="utf-8", errors="replace") as f:
                    debut = f.read(20000)
            except OSError:
                self._said.emit("Ce fichier n'a pas pu être lu.", "bad")
                return
            genre = reseau.genre_de_fichier(chemin, debut)
            if not genre:
                self._said.emit("Ce fichier n'est pas reconnu : il faut le fichier WireGuard (.conf) ou OpenVPN (.ovpn) du fournisseur.", "bad")
                return
            avant = {v["nom"] for v in reseau.lire_vpn(sh(["nmcli", "-t", "-f", "TYPE,ACTIVE,NAME", "connection", "show"])[1])}
            code, _, err = sh(["nmcli", "connection", "import", "type", genre, "file", chemin], 60)
            if code != 0:
                manque = "plugin" in err.lower()
                self._said.emit("Ce type de VPN n'est pas pris en charge par ce système." if manque
                                else "Ce fichier a été refusé : vérifiez qu'il est complet.", "bad")
                return
            apres = reseau.lire_vpn(sh(["nmcli", "-t", "-f", "TYPE,ACTIVE,NAME", "connection", "show"])[1])
            for v in apres:
                if v["nom"] not in avant:
                    # un fichier WireGuard se connecte tout seul à chaque démarrage : ici, c'est vous qui l'allumez
                    sh(["nmcli", "connection", "modify", "id", v["nom"], "connection.autoconnect", "no"])
            self._said.emit("VPN ajouté. Il s'allume avec son interrupteur.", "ok")
            self._load("reseau")
        self._thread(job)

    @Slot(str)
    def disconnectDevice(self, device):
        self._act("reseau", ["nmcli", "device", "disconnect", device], fail="La déconnexion a échoué.")

    # ---- Bluetooth
    @Slot(bool)
    def setBluetooth(self, on):
        self._act("bluetooth", ["timeout", "8", "bluetoothctl", "power", "on" if on else "off"],
                  fail="Le Bluetooth n'a pas pu être modifié.")

    @Slot(str, bool)
    def setBluetoothDevice(self, mac, connect):
        self._act("bluetooth", ["timeout", "25", "bluetoothctl", "connect" if connect else "disconnect", mac],
                  fail="L'appareil n'a pas répondu.", timeout=30)

    @Slot()
    def chercherBluetooth(self):
        """Cherche pendant dix secondes les appareils à portée qui attendent d'être associés."""
        if BT_RECHERCHE["en_cours"]:
            return
        BT_RECHERCHE["en_cours"] = True
        self._load("bluetooth")

        def job():
            sh(["bluetoothctl", "--timeout", "10", "scan", "on"], 20)
            BT_RECHERCHE.update(en_cours=False, faite=True)
            self._load("bluetooth")
        self._thread(job)

    @Slot(str, str)
    def associerBluetooth(self, mac, nom):
        if not re.fullmatch(r"[0-9A-Fa-f:]{17}", mac):
            return
        self._on_said(f"Association avec {nom}…", "info")

        def job():
            code = btctl("pair", mac, timeout=40)[0]
            if code == 0:
                btctl("trust", mac)
                btctl("connect", mac, timeout=25)
                self._said.emit(f"{nom} est enregistré.", "ok")
            else:
                self._said.emit(f"{nom} n'a pas répondu. Remettez-le en mode association et réessayez.", "bad")
            self._load("bluetooth")
        self._thread(job)

    @Slot(str, str)
    def setCardProfile(self, card, profile):
        self._act("bluetooth", ["pactl", "set-card-profile", card, profile],
                  fail="Cet usage n'est pas disponible pour le moment.")

    # ---- apparence
    @Slot(str)
    def setTheme(self, mode):
        """Bascule tout le système (fenêtres, barre, icônes) entre le thème sombre et le thème clair.
        Un changement redémarre la barre et recalcule le fond sur chaque écran : plusieurs clics de suite ne
        lancent pas plusieurs changements à la fois (le bureau se figeait une vingtaine de secondes), on garde
        le dernier thème demandé et on l'applique quand le changement en cours est fini."""
        if mode not in THEMES:
            return
        with self._theme_verrou:
            self._theme_voulu = mode
            if self._theme_en_cours:
                return
            self._theme_en_cours = True
        self._thread(self._theme_suite)

    def _theme_suite(self):
        while True:
            with self._theme_verrou:
                mode, self._theme_voulu = self._theme_voulu, None
                if mode is None:
                    self._theme_en_cours = False
                    return
            try:
                with self._bureau_verrou:
                    self._theme_appliquer(mode)
            except Exception as err:        # un échec ne doit pas bloquer les changements suivants
                self._said.emit("Le thème n'a pas pu être appliqué. (" + str(err) + ")", "bad")

    def _theme_appliquer(self, mode):
        package, wallpaper = THEMES[mode]
        fond = (current_wallpaper() or "").rstrip("/")
        fond_a_nous = os.path.basename(fond).startswith("AetherOS")
        if (mode == "sombre") == is_dark() and (not fond_a_nous or fond.endswith(wallpaper)):
            self._themed.emit(is_dark())            # déjà le bon thème : rien à redémarrer
            self._load("apparence")
            return
        self._snapshot()
        code, _, err = sh(["plasma-apply-lookandfeel", "--apply", package], 60)
        if code != 0:
            self._said.emit("Le thème n'a pas pu être appliqué." + (f" ({err.splitlines()[-1]})" if err else ""), "bad")
        else:
            # le fond d'écran suit le thème, sauf si l'utilisateur a choisi une autre image
            current = current_wallpaper()
            if not current or os.path.basename(current).startswith("AetherOS"):
                sh(["plasma-apply-wallpaperimage", os.path.join(WALLPAPERS, wallpaper)])
            # la barre garde en mémoire les icônes de l'ancien thème : on la recharge
            sh(["systemctl", "--user", "restart", "plasma-plasmashell.service"], 30)
            sh([OUTIL_FONDS, "--attendre"], 90)     # sur plusieurs écrans, la photo continue d'un écran à l'autre
        self._themed.emit(is_dark())
        self._load("apparence")

    # ---- styles (gestionnaire de thèmes)
    def _snapshot(self):
        """Garde le style actuel pour « Revenir au style précédent »."""
        try:
            os.makedirs(STYLES, exist_ok=True)
            with open(PRECEDENT, "w", encoding="utf-8") as f:
                json.dump(current_style(), f)
        except OSError:
            pass

    def _apply_style(self, st):
        """Applique un style (couleurs, accent, fond). Comme pour le thème : un changement redémarre la barre, donc
        les demandes qui arrivent pendant qu'un changement tourne sont regroupées (la dernière gagne)."""
        with self._theme_verrou:
            self._style_voulu = st
            if self._style_en_cours:
                return
            self._style_en_cours = True
        while True:
            with self._theme_verrou:
                st, self._style_voulu = self._style_voulu, None
                if st is None:
                    self._style_en_cours = False
                    return
            try:
                with self._bureau_verrou:
                    self._apply_style_now(st)
            except Exception as err:
                self._said.emit("Le style n'a pas pu être appliqué. (" + str(err) + ")", "bad")

    def _apply_style_now(self, st):
        cur = current_style()
        if st.get("lookandfeel") and st["lookandfeel"] != cur["lookandfeel"]:
            sh(["plasma-apply-lookandfeel", "--apply", st["lookandfeel"]], 60)
        sh(["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "accentColorFromWallpaper",
            "true" if st.get("accentFond") else "false"])
        cmd = ["plasma-apply-colorscheme"]
        if not st.get("accentFond"):
            cmd += ["--accent-color", st.get("accent") or ACCENT_DEFAUT]
        sh(cmd + [st.get("couleurs") or "AETHER"], 30)
        if st.get("fond") and os.path.exists(st["fond"]) and st["fond"] != cur["fond"]:
            sh(["plasma-apply-wallpaperimage", st["fond"]], 30)
        sh(["systemctl", "--user", "restart", "plasma-plasmashell.service"], 30)
        sh([OUTIL_FONDS, "--attendre"], 90)
        self._themed.emit(is_dark())

    @Slot(str)
    def setAccent(self, color):
        def job():
            self._snapshot()
            st = current_style()
            st["accentFond"] = color == "fond"
            if color != "fond":
                st["accent"] = color
            self._apply_style(st)
            self._load("apparence")
        self._thread(job)

    @Slot(str)
    def saveStyle(self, name):
        name = name.strip()[:60]
        if not name:
            return
        st = dict(current_style(), nom=name, date=time.strftime("%d/%m/%Y"))
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "style"
        try:
            os.makedirs(STYLES, exist_ok=True)
            with open(os.path.join(STYLES, slug + ".json"), "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False, indent=1)
        except OSError:
            self._on_said("Le style n'a pas pu être enregistré.", "bad")
            return
        self._on_said(f"Style « {name} » enregistré.", "ok")
        self.refresh("apparence")

    def _style_file(self, ident):
        return os.path.join(STYLES, os.path.basename(ident) + ".json")

    @Slot(str)
    def applyStyle(self, ident):
        def job():
            path = PRECEDENT if ident == ".precedent" else self._style_file(ident)
            try:
                with open(path, encoding="utf-8") as f:
                    st = json.load(f)
            except (OSError, ValueError):
                self._said.emit("Ce style est illisible.", "bad")
                return
            if ident != ".precedent":
                self._snapshot()
            self._apply_style(st)
            if ident == ".precedent":
                try:
                    os.remove(PRECEDENT)
                except OSError:
                    pass
            self._said.emit("Style appliqué.", "ok")
            self._load("apparence")
        self._thread(job)

    @Slot(str)
    def deleteStyle(self, ident):
        try:
            os.remove(self._style_file(ident))
        except OSError:
            pass
        self.refresh("apparence")

    @Slot(str)
    def exportStyle(self, ident):
        """Un fichier .aetherstyle (style + fond d'écran) dans les téléchargements, à partager."""
        import zipfile
        try:
            with open(self._style_file(ident), encoding="utf-8") as f:
                st = json.load(f)
            dest = os.path.join(sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME, ident + ".aetherstyle")
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                fond = st.get("fond", "")
                if fond and os.path.isfile(fond):
                    z.write(fond, "fond" + os.path.splitext(fond)[1].lower())
                    st["fond"] = "fond" + os.path.splitext(fond)[1].lower()
                z.writestr("style.json", json.dumps(st, ensure_ascii=False, indent=1))
        except (OSError, ValueError) as err:
            self._on_said(f"Le style n'a pas pu être exporté ({err}).", "bad")
            return
        self._on_said(f"Style exporté : {dest}", "ok")

    @Slot()
    def importStyle(self):
        def job():
            import zipfile
            out = choisir_fichier("ouvrir", "Importer un style", sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME, "",
                                  [("Styles AetherOS", ["*.aetherstyle"])])
            if not out:
                return
            try:
                with zipfile.ZipFile(out) as z:
                    st = json.loads(z.read("style.json"))
                    nom = str(st.get("nom") or os.path.splitext(os.path.basename(out))[0])[:60]
                    slug = re.sub(r"[^a-z0-9]+", "-", nom.lower()).strip("-") or "style"
                    fond = os.path.basename(str(st.get("fond", "")))
                    if fond and fond in z.namelist() and re.fullmatch(r"fond\.(jpe?g|png|webp|jxl|avif)", fond):
                        dossier = os.path.join(STYLES, "fonds")
                        os.makedirs(dossier, exist_ok=True)
                        cible = os.path.join(dossier, slug + os.path.splitext(fond)[1])
                        with open(cible, "wb") as f:
                            f.write(z.read(fond))
                        st["fond"] = cible
                    else:
                        st["fond"] = ""
                keep = {k: st.get(k) for k in ("lookandfeel", "couleurs", "accent", "accentFond", "fond")}
                keep.update(nom=nom, date=time.strftime("%d/%m/%Y"))
                if keep["accent"] and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(keep["accent"])):
                    keep["accent"] = ACCENT_DEFAUT
                os.makedirs(STYLES, exist_ok=True)
                with open(os.path.join(STYLES, slug + ".json"), "w", encoding="utf-8") as f:
                    json.dump(keep, f, ensure_ascii=False, indent=1)
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                self._said.emit("Ce fichier n'est pas un style AetherOS.", "bad")
                return
            self._said.emit(f"Style « {nom} » importé.", "ok")
            self._load("apparence")
        self._thread(job)

    @Slot(str)
    def setWallpaper(self, path):
        def job():
            if sh(["plasma-apply-wallpaperimage", path])[0] != 0:
                self._said.emit("Ce fond d'écran n'a pas pu être appliqué.", "bad")
            else:
                sh([OUTIL_FONDS], 60)   # le fond d'AetherOS : une seule photo sur tous les écrans (sans effet sinon)
            self._load("apparence")
        self._thread(job)

    @Slot()
    def chooseWallpaper(self):
        def job():
            out = choisir_fichier("ouvrir", "Choisir une image", sh(["xdg-user-dir", "PICTURES"])[1] or HOME, "",
                                  [("Images", ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.jxl", "*.avif"])])
            if out:
                c, _, _ = sh(["plasma-apply-wallpaperimage", out])
                if c != 0:
                    self._said.emit("Cette image n'a pas pu être appliquée.", "bad")
                self._load("apparence")
        self._thread(job)

    # ---- programmes Windows
    @Slot(str)
    def openFolder(self, path):
        self._thread(sh, ["xdg-open", path])

    @Slot(str)
    def removePrefix(self, path):
        real = os.path.realpath(path)
        if os.path.dirname(real) != os.path.realpath(PREFIXES):
            return
        self._act("windows", ["gio", "trash", real], ok="Le programme a été placé dans la corbeille.",
                  fail="Le programme n'a pas pu être retiré.", timeout=120)

    # ---- comptes
    def _compte(self, args, ok, entree=None):
        def job():
            try:
                p = subprocess.run(["pkexec", COMPTES, *args], capture_output=True, text=True, timeout=300,
                                   input=entree, stdin=None if entree is not None else subprocess.DEVNULL)
                code, err = p.returncode, p.stderr.strip()
            except (OSError, subprocess.SubprocessError) as e:
                code, err = 1, str(e)
            if code == 0:
                self._said.emit(ok, "ok")
            elif code not in (126, 127):          # 126 : fenêtre d'autorisation fermée
                self._said.emit("Le changement n'a pas été fait" + (f" : {err.splitlines()[-1]}." if err else "."), "bad")
            self._load("comptes")
        self._thread(job)

    @Slot(str, str, str, bool)
    def addAccount(self, name, login, password, admin):
        self._compte(["ajouter", login, name, "oui" if admin else "non"],
                     f"Le compte « {name} » est créé. Il apparaît à l'écran de connexion.", entree=password + "\n")

    @Slot(str, bool)
    def setAdmin(self, login, admin):
        self._compte(["admin", login, "oui" if admin else "non"],
                     "Ce compte peut maintenant tout régler." if admin else "Ce compte est maintenant un compte standard.")

    @Slot(str)
    def removeAccount(self, login):
        self._compte(["supprimer", login], "Le compte et ses fichiers ont été supprimés.")

    @Slot(str, result=str)
    def loginFor(self, name):
        import unicodedata
        t = unicodedata.normalize("NFKD", name)
        t = "".join(c for c in t if not unicodedata.combining(c)).lower().split()
        t = "".join(ch for ch in (t[0] if t else "") if ch.isalnum() or ch in "-_")
        return ("u" + t if t and not t[0].isalpha() else t)[:32]

    # ---- notifications
    def _notif(self, groupes, cle, valeur=None, booleen=False):
        """Écrit (ou efface, sans valeur) un réglage de notification ; le bureau est prévenu aussitôt."""
        cmd = ["kwriteconfig6", "--notify", "--file", NOTIFS]
        for g in groupes:
            cmd += ["--group", g]
        cmd += ["--key", cle]
        cmd += ["--delete"] if valeur is None else (["--type", "bool"] if booleen else []) + [valeur]
        self._act("notifications", cmd, fail="Le réglage n'a pas pu être enregistré.")

    @Slot(bool)
    def setNePasDeranger(self, on):
        # comme le bouton de Plasma : « jusqu'à » une date lointaine, effacée pour revenir à la normale
        loin = datetime.datetime.now() + datetime.timedelta(days=365)
        self._notif(["DoNotDisturb"], "Until", loin.strftime("%Y,%-m,%-d,%-H,%-M,%-S") if on else None)

    @Slot(str, bool)
    def setNotification(self, cle, on):
        for groupe, nom in NOTIFS_BASCULES:
            if nom == cle:
                self._notif([groupe], cle, "true" if on else "false", booleen=True)

    @Slot(int)
    def setNotificationPosition(self, index):
        if 0 <= index < len(POSITIONS):
            self._notif(["Notifications"], "PopupPosition", POSITIONS[index][0])

    @Slot(int)
    def setNotificationDuree(self, ms):
        if 1000 <= ms <= 120000:
            self._notif(["Notifications"], "PopupTimeout", str(ms))

    @Slot(str, str, bool)
    def setNotificationAppli(self, ident, cle, on):
        if cle in ("ShowPopups", "ShowPopupsInDndMode") and re.fullmatch(r"[\w.@+-]+", ident):
            self._notif(["Applications", ident], cle, "true" if on else "false", booleen=True)

    # ---- souris et pavé tactile
    @Slot(str, str, float)
    def setPointeur(self, genre, cle, valeur):
        appareils = (self._data["peripheriques"].get("pointeurs") or {}).get(genre, {}).get("appareils", [])
        if cle == "plat":       # deux profils qui s'excluent : on active celui qui est voulu
            prop, sig, arg = ("pointerAccelerationProfileFlat" if valeur else "pointerAccelerationProfileAdaptive"), "b", "true"
        elif cle in REGLAGES_POINTEUR:
            prop, sig = REGLAGES_POINTEUR[cle]
            if cle == "vitesse":
                arg = f"{max(-1.0, min(1.0, valeur / 50 - 1)):.3f}"
            elif cle == "defilement":
                arg = str(DEFILEMENTS[max(0, min(len(DEFILEMENTS) - 1, int(valeur)))][0])
            else:
                arg = "true" if valeur else "false"
        else:
            return

        def job():
            for nom in appareils:
                if re.fullmatch(r"[\w.-]+", nom):
                    sh(["busctl", "--user", "set-property", "org.kde.KWin", "/org/kde/KWin/InputDevice/" + nom,
                        "org.kde.KWin.InputDevice", prop, sig, arg], 5)
            if cle != "vitesse":            # le curseur de vitesse se règle en continu : pas de relecture
                self._load("peripheriques")
        self._thread(job)

    @Slot(int)
    def setClavier(self, index):
        codes = (self._data["peripheriques"].get("clavier") or {}).get("codes") or []
        if not 0 <= index < len(codes):
            return
        disposition, variante = codes[index]
        if not disposition:
            return

        def job():
            if OUTIL_CLAVIER:
                # l'outil écrit le tout, prévient KWin et garde ou retire Verr. maj façon Windows
                ok = sh([OUTIL_CLAVIER, "--disposition", disposition] + ([variante] if variante else []), 30)[0] == 0
            else:
                base = ["kwriteconfig6", "--file", "kxkbrc", "--group", "Layout", "--key"]
                ok = sh(base + ["Use", "--type", "bool", "true"])[0] == 0
                ok = ok and sh(base + ["VariantList"] + ([variante] if variante else ["--delete"]))[0] == 0
                ok = ok and sh(base + ["LayoutList", disposition])[0] == 0
                ok = ok and sh(["kwriteconfig6", "--notify"] + base[1:] + ["Serie", str(time.time_ns())])[0] == 0
            if not ok:
                self._said.emit("La disposition du clavier n'a pas pu être changée.", "bad")
            self._load("peripheriques")
        self._thread(job)

    # Éclairage RGB (voir rgb.py) : un seul réglage pour tous les appareils, appliqué par OpenRGB en coulisse.
    _rgb_verrou = threading.Lock()

    def _rgb(self, cle, valeur, relire=False):
        def job():
            with self._rgb_verrou:                 # une commande d'OpenRGB à la fois
                ok, message = rgb.changer(cle, valeur)
            if not ok and message:
                self._said.emit(message, "bad")
            if relire or not ok:
                self._load("peripheriques")
        self._thread(job)

    @Slot()
    def rgbChercher(self):
        def job():
            with self._rgb_verrou:
                liste = rgb.chercher_appareils()
                if liste and rgb.lire_reglage() is not None:
                    rgb.appliquer(rgb.lire_reglage(), liste)
            if not liste:
                self._said.emit("Aucun appareil d'éclairage trouvé. Les appareils USB compatibles sont reconnus ; "
                                "l'éclairage de la mémoire vive et de certaines cartes mères n'est volontairement pas touché.", "bad")
            self._load("peripheriques")
        self._thread(job)

    @Slot(bool)
    def rgbActif(self, actif):
        self._rgb("actif", actif, True)

    @Slot(int)
    def rgbEffet(self, index):
        self._rgb("effet", rgb.EFFETS[min(max(index, 0), len(rgb.EFFETS) - 1)][0], True)

    @Slot(int)
    def rgbCouleur(self, index):
        self._rgb("couleur", rgb.PRESETS[min(max(index, 0), len(rgb.PRESETS) - 1)][0], True)

    @Slot(int)
    def rgbTeinte(self, valeur):
        self._rgb("teinte", valeur, True)

    @Slot(int)
    def rgbLuminosite(self, valeur):
        self._rgb("luminosite", valeur, False)

    @Slot(str, bool)
    def rgbExclure(self, nom, exclu):
        self._rgb("exclure", (nom, exclu), True)

    @Slot(bool)
    def setVerrNum(self, allume):
        """Verr. num à l'ouverture de session : KWin lit ce réglage en démarrant (0 allumé, 1 éteint)."""
        def job():
            if sh(["kwriteconfig6", "--file", "kcminputrc", "--group", "Keyboard", "--key", "NumLock",
                   "0" if allume else "1"])[0] != 0:
                self._said.emit("Le réglage de Verr. num n'a pas pu être changé.", "bad")
            self._load("peripheriques")
        self._thread(job)

    @Slot(bool)
    def setVerrMaj(self, actif):
        def job():
            if not OUTIL_CLAVIER or sh([OUTIL_CLAVIER, "--verrmaj", "oui" if actif else "non"], 20)[0] != 0:
                self._said.emit("Le réglage de Verr. maj n'a pas pu être changé.", "bad")
            self._load("peripheriques")
        self._thread(job)

    # ---- date, heure, région
    @Slot(bool)
    def setHeureAuto(self, on):
        self._act("systeme", ["timedatectl", "set-ntp", "true" if on else "false"],
                  fail="Le réglage de l'heure n'a pas pu être changé.", timeout=120)

    @Slot(str, str)
    def setHeure(self, jour, heure):
        """Heure réglée à la main (heure automatique éteinte) : « 07/12/2026 » et « 15:02 »."""
        try:
            instant = datetime.datetime.strptime(jour.strip() + " " + heure.strip().replace("h", ":"), "%d/%m/%Y %H:%M")
        except ValueError:
            self._on_said("Écrivez la date comme 07/12/2026 et l'heure comme 15:02.", "bad")
            return
        if not 2000 <= instant.year <= 2099:
            self._on_said("Cette année n'est pas possible.", "bad")
            return
        self._act("systeme", ["timedatectl", "set-time", instant.strftime("%Y-%m-%d %H:%M:00")],
                  ok="L'horloge est réglée.", fail="L'horloge n'a pas pu être réglée.", timeout=120)

    @Slot(str, int)
    def setDefaut(self, cle, index):
        """Application par défaut d'un rôle (navigateur, musique…), choisie dans la liste montrée."""
        import defauts
        role = next((r for r in self._data["systeme"].get("defauts") or [] if r["cle"] == cle), None)
        if not role or not 0 <= index < len(role["ids"]):
            return
        if defauts.regler(cle, role["ids"][index]):
            if cle == "navigateur" and shutil.which("kwriteconfig6"):    # Plasma garde aussi le navigateur ici
                sh(["kwriteconfig6", "--file", "kdeglobals", "--group", "General", "--key", "BrowserApplication", role["ids"][index]])
            self._on_said(f"{role['nom']} : {role['options'][index]['label']}.", "ok")
        else:
            self._on_said("Ce choix n'a pas pu être enregistré.", "bad")
        self.refresh("systeme")

    @Slot(str)
    def setFuseau(self, code):
        continent, _, ville = code.partition("/")
        if ville not in fuseaux().get(continent, []):
            return
        self._act("systeme", ["timedatectl", "set-timezone", code],
                  fail="Le fuseau horaire n'a pas pu être changé.", timeout=120)

    @Slot(int)
    def setRegion(self, index):
        codes = (self._data["systeme"].get("region") or {}).get("codes") or []
        if not 0 <= index < len(codes):
            return
        self._act("systeme", ["kwriteconfig6", "--file", "plasma-localerc", "--group", "Formats", "--key", "LANG", codes[index] + ".UTF-8"],
                  ok="Région retenue : elle s'applique à la prochaine ouverture de session.",
                  fail="La région n'a pas pu être changée.")

    # ---- imprimantes
    def _imprimante(self, nom):
        return any(i["id"] == nom for i in self._data["peripheriques"].get("imprimantes") or [])

    # ---- raccourcis clavier
    def _raccourci(self, ident, faire, dit):
        """Change un raccourci hors du fil de la fenêtre, dit le résultat, puis relit la page."""
        def job():
            try:
                tous = raccourcis.lire()
                faire(tous)
                self._said.emit(dit, "ok")
            except raccourcis.Refus as refus:
                self._said.emit(str(refus), "bad")
            time.sleep(0.4)          # le bureau récrit son fichier juste après avoir accepté
            self._load("peripheriques")
        self._thread(job)

    @Slot(str, "QVariantList", str)
    def setRaccourci(self, ident, mods, touche):
        mods = [str(m) for m in mods]
        self._raccourci(ident, lambda tous: raccourcis.regler(tous, ident, mods, touche),
                        "Raccourci changé : " + raccourcis.dire(raccourcis.ecrire(mods, touche)) + ".")

    @Slot(str)
    def raccourciAucun(self, ident):
        self._raccourci(ident, lambda tous: raccourcis.retirer(tous, ident), "Ce raccourci n'a plus de touche.")

    @Slot(str)
    def raccourciOrigine(self, ident):
        self._raccourci(ident, lambda tous: raccourcis.remettre(tous, ident), "Raccourci réinitialisé.")

    @Slot(str)
    def setImprimanteDefaut(self, nom):
        if self._imprimante(nom):
            self._act("peripheriques", ["lpoptions", "-d", nom], fail="Cette imprimante n'a pas pu être choisie.")

    @Slot(str)
    def essaiImprimante(self, nom):
        if self._imprimante(nom):
            self._act("peripheriques", ["lp", "-d", nom, "/usr/share/cups/data/testprint"],
                      ok="Page d'essai envoyée à l'imprimante.", fail="La page d'essai n'a pas pu être envoyée.", timeout=40)

    @Slot(str)
    def viderImprimante(self, nom):
        if self._imprimante(nom):
            self._act("peripheriques", ["cancel", "-a", nom], ok="Impressions en attente annulées.",
                      fail="Les impressions en attente n'ont pas pu être annulées.")

    # ---- énergie
    def _energie(self, sous_groupe, reglages):
        """Écrit des réglages de veille pour le secteur et la batterie, puis les fait relire par le bureau."""
        def job():
            ok = True
            for profil in ("AC", "Battery"):
                for cle, valeur in reglages.items():
                    code = sh(["kwriteconfig6", "--file", ENERGIE, "--group", profil, "--group", sous_groupe,
                               "--key", cle] + (["--type", "bool"] if valeur in ("true", "false") else []) + [valeur])[0]
                    ok = ok and code == 0
            sh(["busctl", "--user", "call", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
                "org.kde.Solid.PowerManagement", "refreshStatus"], 10)
            if not ok:
                self._said.emit("Le réglage n'a pas pu être enregistré.", "bad")
            self._load("energie")
        self._thread(job)

    @Slot(str, int)
    def setEnergie(self, reglage, index):
        valeurs = self._data["energie"].get(reglage + "Valeurs") or []
        if not 0 <= index < len(valeurs) or valeurs[index] is None:
            return
        v = valeurs[index]
        if reglage == "ecran":
            self._energie("Display", {"TurnOffDisplayWhenIdle": "true" if v else "false", **({"TurnOffDisplayIdleTimeoutSec": str(v)} if v else {})})
        elif reglage == "veille":
            self._energie("SuspendAndShutdown", {"AutoSuspendAction": "1" if v else "0", **({"AutoSuspendIdleTimeoutSec": str(v)} if v else {})})
        elif reglage == "bouton":
            self._energie("SuspendAndShutdown", {"PowerButtonAction": str(v)})

    # ---- ventilateurs
    @Slot(result="QVariantMap")
    def ventilateursVivants(self):
        d = ventilateurs_vivants()
        d.pop("brut", None)
        return d

    @Slot("QVariantMap")
    def setCourbes(self, courbes):
        """Applique les courbes tracées à la main, une par ventilateur : {identifiant: [[°C, %], …]} ; le profil
        devient Personnalisé."""
        try:
            demande = {str(ident): {"courbe": [[float(t), float(p) / 100] for t, p in points]}
                       for ident, points in dict(courbes).items()}
        except (TypeError, ValueError):
            return
        if OUTIL_VENTILO and demande:
            self._ventilo({"profil": "perso", "ventilateurs": demande})

    @Slot(str, int)
    def setTransitionVentilateur(self, ident, index):
        """Ce ventilateur change de vitesse progressivement (0) ou d'un coup (1)."""
        if OUTIL_VENTILO and 0 <= index < len(TRANSITIONS_VENTILO):
            self._ventilo({"ventilateurs": {ident: {"transition": TRANSITIONS_VENTILO[index][0]}}})

    def _ventilo(self, demande):
        """Passe un choix à l'outil des ventilateurs (mot de passe administrateur demandé par le système)."""
        def job():
            try:
                code = subprocess.run(["pkexec", OUTIL_VENTILO, "--regler", json.dumps(demande)], capture_output=True, text=True,
                                      timeout=300, stdin=subprocess.DEVNULL).returncode
            except (OSError, subprocess.SubprocessError):
                code = 1
            if code not in (0, 126, 127):         # 126 : fenêtre d'autorisation fermée
                self._said.emit("Le réglage des ventilateurs n'a pas été changé.", "bad")
            time.sleep(0.8)                       # le service vient de repartir : le temps qu'il prenne la main
            self._load("ventilateurs")
        self._thread(job)

    @Slot(int)
    def setVentilateurs(self, index):
        if OUTIL_VENTILO and 0 <= index < len(PROFILS_VENTILO):
            self._ventilo({"profil": PROFILS_VENTILO[index][0]})

    @Slot(str, int)
    def setRoleVentilateur(self, ident, index):
        if OUTIL_VENTILO and 0 <= index < len(ROLES_VENTILO):
            self._ventilo({"roles": {ident: ROLES_VENTILO[index][0]}})

    # ---- jeux
    @Slot(bool)
    def setPerformances(self, on):
        """Indicateur MangoHud : chargé dans tous les jeux (caché tant qu'on n'appuie pas sur le raccourci)."""
        try:
            if on:
                if not os.path.exists(MANGOHUD_CONF):
                    os.makedirs(os.path.dirname(MANGOHUD_CONF), exist_ok=True)
                    shutil.copyfile("/usr/share/aetheros/MangoHud.conf", MANGOHUD_CONF)
                os.makedirs(os.path.dirname(MANGOHUD_ENV), exist_ok=True)
                with open(MANGOHUD_ENV, "w", encoding="utf-8") as f:
                    f.write("# Indicateur de performances dans les jeux (Paramètres > Jeux)\nMANGOHUD=1\n")
            elif os.path.exists(MANGOHUD_ENV):
                os.remove(MANGOHUD_ENV)
        except OSError:
            self._on_said("Le réglage n'a pas pu être enregistré.", "bad")
        else:
            self._on_said("Actif à la prochaine ouverture de session." if on else
                          "Désactivé à la prochaine ouverture de session.", "ok")
        self.refresh("jeux")

    @Slot(bool)
    def setDedicatedGpu(self, on):
        conf = jeux_conf()
        conf["carte_dediee"] = bool(on)
        os.makedirs(os.path.dirname(JEUX_CONF), exist_ok=True)
        with open(JEUX_CONF, "w", encoding="utf-8") as f:
            json.dump(conf, f, indent=1)
        self.refresh("jeux")

    @Slot()
    def openRecorder(self):
        if self._data["jeux"].get("enregistreur"):
            self._thread(sh, ["flatpak", "run", ENREGISTREUR])
            return
        self._on_said("Installation de l'enregistreur…", "info")
        self._act("jeux", ["sh", "-c", "flatpak remote-add --user --if-not-exists flathub "
                           "https://dl.flathub.org/repo/flathub.flatpakrepo && "
                           f"flatpak install --user --noninteractive -y flathub {ENREGISTREUR}"],
                  ok="Enregistreur installé.", fail="L'enregistreur n'a pas pu être installé.", timeout=900)

    # ---- périphériques
    @Slot(str)
    def deviceTool(self, ident):
        outil = OUTILS.get(ident)
        if not outil:
            return
        if outil.get("kcm"):
            self._thread(sh, ["kcmshell6", outil["kcm"]])
            return
        app = outil.get("flatpak")
        if not app:
            return
        if app in flatpaks_installes():
            self._thread(sh, ["flatpak", "run", app])
            return
        self._on_said(f"Installation de {outil['nom']}…", "info")
        self._act("peripheriques", ["sh", "-c", "flatpak remote-add --user --if-not-exists flathub "
                                    "https://dl.flathub.org/repo/flathub.flatpakrepo && "
                                    f"flatpak install --user --noninteractive -y flathub {app}"],
                  ok=f"{outil['nom']} est installé.", fail=f"{outil['nom']} n'a pas pu être installé.", timeout=900)

    # ---- mode Windows intégré
    @Slot(str)
    def windowsMode(self, action):
        if action not in ("installer", "demarrer", "arreter", "bureau", "supprimer"):
            return
        if action == "bureau":
            def bureau():
                # la page relit l'état quand Windows démarre puis quand son bureau se ferme
                p = subprocess.Popen(["aetheros-mode-windows", "bureau"], stdin=subprocess.DEVNULL, start_new_session=True)
                time.sleep(4)
                self._load("windows")
                p.wait()
                self._load("windows")
            self._thread(bureau)
            return
        textes = {"installer": ("Préparation du mode Windows…", "Windows s'installe en arrière-plan (30 à 60 minutes).",
                                "Le mode Windows n'a pas pu être préparé."),
                  "demarrer": ("Démarrage de Windows…", "Windows est démarré.", "Windows n'a pas démarré."),
                  "arreter": ("Arrêt de Windows…", "Windows est arrêté.", "Windows ne s'est pas arrêté."),
                  "supprimer": ("Suppression…", "Le mode Windows et son disque ont été supprimés.", "La suppression a échoué.")}
        debut, ok, ko = textes[action]
        self._on_said(debut, "info")
        self._act("windows", ["aetheros-mode-windows", action], ok=ok, fail=ko, timeout=3600)

    @Slot(int, int, int, bool, bool)
    def windowsResources(self, memoire, coeurs, disque, garde, ouvrir):
        """Change la mémoire, les cœurs et le disque donnés au Windows du mode intégré (il redémarre s'il
        tournait). Avec `ouvrir`, Windows est démarré et son bureau s'ouvre une fois les réglages pris."""
        def job():
            self._said.emit("Réglage de Windows…", "info")
            code, out, err = sh(["aetheros-mode-windows", "regler", "--ram", f"{int(memoire)}G", "--processeurs", str(int(coeurs)),
                                 "--disque", f"{int(disque)}G", "--garde", "oui" if garde else "non"], 600)
            if code != 0:
                self._said.emit(err.splitlines()[-1] if err else "Les ressources de Windows n'ont pas pu être changées.", "bad")
            else:
                # un disque agrandi demande un geste dans Windows : la commande le dit, on le répète
                self._said.emit(out.splitlines()[-1] if out else
                                ("Les ressources sont réglées, Windows démarre…" if ouvrir else "Les ressources de Windows sont réglées."), "ok")
                if ouvrir:
                    subprocess.Popen(["aetheros-mode-windows", "bureau"], stdin=subprocess.DEVNULL, start_new_session=True)
            self._load("windows")
        self._thread(job)

    @Slot("QVariantList")
    def windowsUsb(self, appareils):
        """Fixe la liste des appareils USB confiés au Windows du mode intégré (il redémarre s'il tournait)."""
        idents = [str(i) for i in (appareils or []) if re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", str(i))]
        def job():
            self._said.emit("Réglage des appareils de Windows…", "info")
            # le mot de passe peut être demandé, puis Windows s'arrête proprement : on laisse le temps
            code, out, err = sh(["aetheros-mode-windows", "confier"] + idents, 600)
            if code != 0:
                self._said.emit(err.splitlines()[-1] if err else "Les appareils n'ont pas pu être confiés à Windows.", "bad")
            else:
                self._said.emit(out.splitlines()[-1] if out else "Les appareils de Windows sont réglés.", "ok")
            self._load("windows")
        self._thread(job)

    @Slot(str, str, str, bool)
    def windowsSoftware(self, ident, appareil, profil, menu):
        """Met un logiciel de Windows dans le menu d'AetherOS (ou l'en retire), avec l'appareil et le profil
        de ressources qu'il lui faut."""
        if not re.fullmatch(r"[0-9a-f]{12}", ident) or (appareil and not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", appareil)) \
                or profil not in ("", "leger", "confort", "lourd"):
            return
        cmd = ["aetheros-mode-windows", "logiciel", ident]
        cmd += (["--appareil", appareil] if appareil else []) + ["--profil", profil or "aucun"] if menu else ["--retirer"]
        self._act("windows", cmd, ok="Le logiciel est dans le menu d'AetherOS." if menu else "Le logiciel est retiré du menu.",
                  fail="Le logiciel n'a pas pu être ajouté au menu.")

    @Slot()
    def windowsPrograms(self):
        """Redemande à Windows la liste de ses logiciels (menu Démarrer)."""
        def job():
            self._said.emit("Lecture des logiciels de Windows (il démarre s'il était éteint)…", "info")
            code, out, err = sh(["aetheros-mode-windows", "programmes", "--actualiser"], 400)
            if code != 0:
                self._said.emit(err.splitlines()[-1] if err else "Windows n'a pas donné la liste de ses logiciels.", "bad")
            else:
                try:
                    nombre = len(json.loads(out))
                except ValueError:
                    nombre = 0
                self._said.emit("Aucun logiciel trouvé dans Windows." if nombre == 0 else
                                f"{nombre} logiciel{'s' if nombre > 1 else ''} trouvé{'s' if nombre > 1 else ''} dans Windows.", "ok")
            self._load("windows")
        self._thread(job)

    @Slot(bool)
    def windowsBackground(self, oui):
        self._act("windows", ["aetheros-mode-windows", "fond", "oui" if oui else "non"],
                  ok="Windows démarrera en arrière-plan à l'ouverture de session." if oui else "Windows s'éteindra dès qu'il ne sert plus.",
                  fail="Le réglage n'a pas pu être changé.")

    @Slot(bool)
    def windowsInstall(self, antivirus):
        """Installe le mode Windows : un Windows allégé, avec ou sans son antivirus."""
        self._on_said("Préparation du mode Windows…", "info")
        self._act("windows", ["aetheros-mode-windows", "installer", "--antivirus", "oui" if antivirus else "non"],
                  ok="Windows s'installe en arrière-plan (30 à 60 minutes).", fail="Le mode Windows n'a pas pu être préparé.", timeout=3600)

    @Slot()
    def windowsInstallSoftware(self):
        """Choisit l'installateur d'un logiciel et le lance dans Windows, dans sa seule fenêtre."""
        def job():
            chemin = choisir_fichier("ouvrir", "Choisir l'installateur du logiciel", sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME, "",
                                     [("Installateurs Windows", ["*.exe", "*.msi"])])
            if not chemin:
                return
            self._said.emit("Windows démarre pour l'installation…", "info")
            code, out, err = sh(["aetheros-mode-windows", "installer-logiciel", chemin], 7200)
            if code != 0:
                self._said.emit(err.splitlines()[-1] if err else "L'installation n'a pas pu être lancée dans Windows.", "bad")
            else:
                try:
                    neufs = [str(n) for n in json.loads(out.splitlines()[-1])["ajoutes"]]
                except (ValueError, KeyError, IndexError, TypeError):
                    neufs = []
                if neufs:
                    self._said.emit(" et ".join(neufs[:3]) + (" est" if len(neufs) == 1 else " sont")
                                    + " dans le menu d'AetherOS.", "ok")
                else:
                    self._said.emit("Installation terminée. Si le logiciel n'est pas au menu, activez-le dans la liste.", "ok")
            self._load("windows")
        self._thread(job)

    @Slot(bool)
    def windowsEnabled(self, oui):
        """Désactivé, le mode Windows s'arrête et ne démarre plus du tout (rien n'est effacé)."""
        self._act("windows", ["aetheros-mode-windows", "activer", "oui" if oui else "non"], timeout=200,
                  ok="Le mode Windows est réactivé." if oui else "Le mode Windows est désactivé : Windows ne démarrera plus.",
                  fail="Le réglage n'a pas pu être changé.")

    # ---- Windows en double démarrage
    @Slot()
    def restartToWindows(self):
        self._on_said("Redémarrage sous Windows…", "info")
        self._act("", ["pkexec", "/usr/libexec/aetheros-windows", "redemarrer"],
                  fail="Le redémarrage sous Windows n'a pas pu être préparé.", timeout=120)

    @Slot()
    def exportWindowsTool(self):
        """Copie l'outil « Revenir sur AetherOS » dans les téléchargements, prêt à être posé sous Windows."""
        def job():
            src = "/usr/share/aetheros/windows"
            dst = os.path.join(sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME, "Revenir sur AetherOS")
            try:
                shutil.copytree(src, dst, dirs_exist_ok=True)
            except OSError:
                self._said.emit("L'outil n'a pas pu être copié.", "bad")
                return
            self._said.emit("Outil copié dans vos téléchargements.", "ok")
            sh(["xdg-open", dst])
        self._thread(job)

    @Slot()
    def exportUninstallTool(self):
        """Écrit dans les téléchargements l'outil qui désinstalle AetherOS depuis Windows. Il porte la fiche
        de CETTE installation (ses partitions, par identifiant et par taille) et ne supprime rien d'autre."""
        def job():
            import base64
            import desinstaller
            fiche = desinstaller.fiche()
            if not fiche:
                self._said.emit("Les partitions d'AetherOS n'ont pas pu être identifiées avec certitude : l'outil n'a pas été créé.", "bad")
                return
            try:
                with open(MODELE_DESINSTALLER, newline="") as f:
                    modele = f.read()
                code = base64.b64encode(json.dumps(fiche, ensure_ascii=True).encode()).decode()
                if modele.count("@@FICHE@@") != 1:
                    raise OSError("modèle inattendu")
                dossier = sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME
                cible = os.path.join(dossier, "Désinstaller AetherOS.cmd")
                with open(cible, "w", newline="") as f:
                    f.write(modele.replace("@@FICHE@@", code))
            except OSError:
                self._said.emit("L'outil n'a pas pu être écrit.", "bad")
                return
            self._said.emit("Outil écrit dans vos téléchargements : copiez-le sur un disque de Windows.", "ok")
            sh(["xdg-open", dossier])
        self._thread(job)

    # ---- sécurité
    @Slot(bool)
    def setAntivirus(self, on):
        c = core()
        conf = c.sec_load(c.SEC_CONF, {})
        conf["antivirus"] = bool(on)
        c.sec_save(c.SEC_CONF, conf)
        self.refresh("securite")

    @Slot(bool)
    def setReputation(self, on):
        c = core()
        conf = c.sec_load(c.SEC_CONF, {})
        conf["reputation"] = bool(on)
        c.sec_save(c.SEC_CONF, conf)
        self.refresh("securite")

    @Slot(str, bool)
    def setNetworkTrust(self, uuid, trusted):
        """Réseau de confiance (mot de passe demandé) ou public (immédiat)."""
        if trusted:
            cmd = ["pkexec", "/usr/libexec/aetheros-parefeu-ouvrir", "confiance", uuid]
        else:
            cmd = ["pkexec", "/usr/libexec/aetheros-parefeu-proteger", "public", uuid]
        self._act("securite", cmd, fail="Le réglage du réseau n'a pas été modifié.", timeout=120)

    @Slot(str)
    def unban(self, address):
        self._act("securite", ["pkexec", "/usr/libexec/aetheros-parefeu-ouvrir", "debloquer", address],
                  ok=f"{address} n'est plus bloqué.", fail="Le blocage n'a pas été levé.", timeout=120)

    @Slot()
    def scanFile(self):
        """Analyse à la demande d'un fichier choisi par l'utilisateur."""
        def job():
            out = choisir_fichier("ouvrir", "Choisir un fichier à analyser", sh(["xdg-user-dir", "DOWNLOAD"])[1] or HOME)
            if not out:
                return
            self._said.emit("Analyse de " + os.path.basename(out) + "…", "info")
            sec = core().security_check(out)
            row = core().security_row(sec)
            self._said.emit(os.path.basename(out) + " : " + row["title"],
                            "bad" if row["state"] == "bad" else "ok" if row["state"] == "ok" else "info")
            self._load("securite")
        self._thread(job)

    # ---- mises à jour
    @Slot()
    def startUpdate(self):
        if self._upd["state"] == "running":
            return
        self._on_update("running", "Recherche d'une nouvelle version")

        def job():
            def dire(etat, texte, part=-1.0, detail="", rythme=""):
                self._update.emit(etat, texte, part, detail, rythme)
            try:
                p, lignes = suivre(["rpm-ostree", "upgrade"], dict(os.environ, LC_ALL="C.UTF-8"))
            except OSError as err:
                dire("error", str(err))
                return
            suivi, verrou, fini, debut = maj.Avancement(), threading.Lock(), threading.Event(), time.monotonic()

            def point():
                with verrou:
                    dire("running", *suivi.point(maj.recu_reseau(), time.monotonic()))

            def battre():
                # entre deux lignes de rpm-ostree, la barre avance avec ce que le réseau reçoit
                while not fini.wait(0.5):
                    point()
            battement = threading.Thread(target=battre, daemon=True)
            battement.start()
            # Ce que rpm-ostree a dit, gardé pour comprendre une barre qui se tromperait.
            journal = None
            try:
                os.makedirs(os.path.dirname(JOURNAL_MAJ), exist_ok=True)
                journal = open(JOURNAL_MAJ, "w", encoding="utf-8")
            except OSError:
                pass
            try:
                for line in lignes:
                    recu = maj.recu_reseau()
                    if journal:
                        journal.write(f"{time.monotonic() - debut:7.1f} s  {recu}  {line}\n")
                        journal.flush()
                    with verrou:
                        suivi.ligne(line, recu, time.monotonic())
                    point()
            finally:
                fini.set()
                battement.join(2)
                if journal:
                    journal.close()
            code = p.wait()
            if code == 0 and suivi.rien:
                dire("uptodate", "Le système est à jour.")
            elif code == 0:
                dire("done", "La nouvelle version sera active au prochain redémarrage.")
                self._plus_recent_verifie = True
                if self._plus_recent():       # une autre version est sortie pendant ce temps
                    dire("newer", "Une version plus récente est disponible.")
            else:
                dire("error", re.sub(r"^error:\s*", "", suivi.derniere) or "Aucun détail donné par le système.")
            self._load("maj")
        self._thread(job)

    _plus_recent_verifie = False

    def _plus_recent(self):
        """Vrai quand une version plus récente que celle déjà préparée est disponible (rien n'est téléchargé).

        Comme Windows, qui propose la suite sans attendre le redémarrage : si une autre version est sortie
        pendant qu'on installait la précédente, on propose de l'installer avant de redémarrer, pour ne
        redémarrer qu'une fois. Au moindre doute (commande en échec, réponse inattendue), on ne propose rien :
        « Mettre à jour » reste de toute façon sans danger, rpm-ostree dit s'il n'y a rien de neuf."""
        code, out, _ = sh(["rpm-ostree", "upgrade", "--check"], 180)
        return code == 0 and "AvailableUpdate" in out

    def _verifier_plus_recent(self):
        """Au premier affichage de la page avec une version déjà prête : y en a-t-il une plus récente ?"""
        if self._plus_recent_verifie or self._upd["state"] in ("running", "newer"):
            return
        self._plus_recent_verifie = True

        def job():
            if self._plus_recent() and self._upd["state"] != "running":
                self._update.emit("newer", "Une version plus récente est disponible.", -1.0, "", "")
        self._thread(job)

    @Slot()
    def chercherPlusRecent(self):
        """« Chercher une version plus récente » : relance la vérification à la demande."""
        if self._upd["state"] == "running":
            return
        self._plus_recent_verifie = False
        self._on_update("running", "Recherche d'une version plus récente")

        def job():
            if self._plus_recent():
                self._update.emit("newer", "Une version plus récente est disponible.", -1.0, "", "")
            else:
                self._update.emit("uptodate", "Aucune version plus récente.", -1.0, "", "")
            self._plus_recent_verifie = True
            self._load("maj")
        self._thread(job)

    @Slot()
    def rollback(self):
        self._act("maj", ["rpm-ostree", "rollback"], ok="La version précédente sera utilisée au prochain redémarrage.",
                  fail="Le retour à la version précédente a échoué.", timeout=300)

    @Slot()
    def resetDesktop(self):
        """Range les réglages du bureau dans une sauvegarde, puis ferme la session."""
        cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
        dest = os.path.join(HOME, ".local/share/aetheros/sauvegardes", "bureau-" + time.strftime("%Y%m%d-%H%M%S"))
        moved = 0
        for name in BUREAU:
            src = os.path.join(cfg, name)
            if os.path.exists(src):
                os.makedirs(os.path.dirname(os.path.join(dest, name)), exist_ok=True)
                try:
                    shutil.move(src, os.path.join(dest, name))
                    moved += 1
                except OSError:
                    pass
        self._on_said(f"Réglages rangés dans {dest}. Fermeture de la session…", "ok")
        self._thread(sh, ["dbus-send", "--session", "--type=method_call", "--dest=org.kde.Shutdown",
                          "/Shutdown", "org.kde.Shutdown.logout"])

    @Slot()
    def restart(self):
        self._act("", ["systemctl", "reboot"], fail="Le redémarrage a été refusé.")


def main():
    page = sys.argv[1] if len(sys.argv) > 1 else ""
    rubrique = sys.argv[2] if len(sys.argv) > 2 else ""
    app = QGuiApplication(sys.argv[:1])
    # « Périphériques » est une appli à part pour la barre des tâches : son propre nom, sa propre icône,
    # sa propre fenêtre (donc sa propre prise), la même page de Paramètres derrière.
    global SOCKET
    seule = page == "peripheriques" and not rubrique
    if seule:
        SOCKET = "aetheros-peripheriques"
    app.setApplicationName("Périphériques" if seule else "Paramètres")
    app.setDesktopFileName("aetheros-peripheriques" if seule else "aetheros-parametres")
    app.setWindowIcon(QIcon.fromTheme("input-mouse" if seule else "systemsettings"))

    # Une seule fenêtre : un second lancement réveille la première et lui passe la page demandée.
    probe = QLocalSocket()
    probe.connectToServer(SOCKET)
    if probe.waitForConnected(300):
        probe.write(((page or "-") + " " + rubrique).strip().encode())
        probe.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SOCKET)
    server = QLocalServer()
    server.listen(SOCKET)

    backend = Backend(page, rubrique)
    mire_rendre()                # une mire interrompue de force : on remet la valeur d'avant

    def incoming():
        conn = server.nextPendingConnection()
        if conn and conn.waitForReadyRead(500):
            asked, _, mot = bytes(conn.readAll()).decode("utf-8", "replace").partition(" ")
            if asked in PAGES:
                backend.open(asked)
                if mot:
                    backend.demander_rubrique(mot)
        backend.raiseRequested.emit()
    server.newConnection.connect(incoming)

    engine = QQmlApplicationEngine()
    engine.addImportPath(COMMUN)
    regler_moteur(engine)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Main.qml")))
    if not engine.rootObjects():
        return 1
    backend.refresh(backend.page)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
