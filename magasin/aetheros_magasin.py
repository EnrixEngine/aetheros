#!/usr/bin/python3
"""Magasin d'AetherOS (Qt Quick).

Trois rayons :
  - Lanceurs : boutiques de jeux en un clic. Natives (Steam, Heroic pour Epic / GOG / Amazon, Lutris)
    ou Windows (Battle.net, EA App, Ubisoft Connect, Rockstar) installées par l'outil de compatibilité ;
  - Applications : logiciels Linux de Flathub, avec une sélection et la recherche ;
  - Mes programmes : les programmes Windows installés, à réparer, réanalyser ou changer de Proton.

Chaque fiche indique la compatibilité calculée pour CE PC, avec la raison, et la méthode retenue.
Aucun compte, aucune publicité. Les données des applications viennent du catalogue Flathub que
flatpak garde sur le disque (lecture locale, pas de service en ligne à part Flathub lui-même).

    aetheros-magasin [lanceurs|applications|programmes]

La même fenêtre sert aussi d'application « Jeux » (aetheros-magasin jeux) : la bibliothèque, qui rassemble
les jeux de tous les lanceurs (voir bibliotheque.py), et le rayon des lanceurs. C'est une fenêtre à part,
avec sa propre icône dans la barre.
"""
import glob
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(HERE, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
sys.path.insert(0, COMMUN)
from aetheros_commun import fond_image, regler_moteur  # noqa: E402
sys.path.insert(0, HERE)
import bibliotheque as jeux  # noqa: E402
import comptes  # noqa: E402
import fiches  # noqa: E402
import images  # noqa: E402
import images_web  # noqa: E402
import jeux_web  # noqa: E402
import manette  # noqa: E402
import perso  # noqa: E402
import recherche as recherche_mod  # noqa: E402
import windows as windows_mod  # noqa: E402
HOME = os.path.expanduser("~")
PREFIXES = os.path.join(HOME, ".local/share/exedoctor/prefixes")
TELECHARGEMENTS = os.path.join(HOME, ".cache/aetheros/magasin")
WINDOWS_FAITS = os.path.join(HOME, ".local/share/aetheros/magasin-windows.json")     # logiciel Windows -> son installateur
SOCKET = "aetheros-magasin"
RAYONS = ["bibliotheque", "lanceurs", "applications", "programmes"]
RAYONS_MAGASIN = ["lanceurs", "applications", "programmes"]
RAYONS_JEUX = ["bibliotheque", "lanceurs"]
APPSTREAM = ["/var/lib/flatpak/appstream/flathub/x86_64/active",
             os.path.join(HOME, ".local/share/flatpak/appstream/flathub/x86_64/active")]

# Boutiques de jeux. « flatpak » : version Linux ; « windows » : installateur officiel, lancé par
# l'outil de compatibilité. Les adresses sont celles des éditeurs (aucun miroir).
LANCEURS = [
    {"id": "steam", "nom": "Steam", "sous": "Valve", "methode": "natif", "flatpak": "com.valvesoftware.Steam",
     "systeme": "steam", "raison": "Version Linux officielle, déjà incluse dans AetherOS. Proton y est intégré."},
    {"id": "heroic", "nom": "Heroic", "sous": "Epic Games, GOG, Amazon", "methode": "natif",
     "flatpak": "com.heroicgameslauncher.hgl",
     "raison": "Remplace les launchers Epic, GOG et Amazon : vos jeux et vos achats, en version Linux."},
    {"id": "lutris", "nom": "Lutris", "sous": "Tous vos jeux", "methode": "natif", "flatpak": "net.lutris.Lutris",
     "raison": "Rassemble les jeux de toutes les boutiques et les émulateurs."},
    {"id": "battlenet", "nom": "Battle.net", "sous": "Blizzard", "methode": "proton",
     "url": "https://downloader.battle.net/download/getInstaller?os=win&installer=Battle.net-Setup.exe",
     "fichier": "Battle.net-Setup.exe",
     "raison": "Fonctionne avec Proton. Si la fenêtre reste blanche, désactiver l'accélération matérielle dans ses options."},
    {"id": "eaapp", "nom": "EA App", "sous": "Electronic Arts", "methode": "proton",
     "url": "https://origin-a.akamaihd.net/EA-Desktop-Client-Download/installer-releases/EAappInstaller.exe",
     "fichier": "EAappInstaller.exe", "raison": "Fonctionne avec un Proton récent. Certains jeux EA à anti-triche restent sous Windows."},
    {"id": "ubisoft", "nom": "Ubisoft Connect", "sous": "Ubisoft", "methode": "proton",
     "url": "https://static3.cdn.ubi.com/orbit/launcher_installer/UbisoftConnectInstaller.exe",
     "fichier": "UbisoftConnectInstaller.exe",
     "raison": "Fonctionne avec Proton. Si la connexion boucle, lancer en mode hors ligne puis se reconnecter."},
    {"id": "rockstar", "nom": "Rockstar Games Launcher", "sous": "Rockstar Games", "methode": "proton",
     "url": "https://gamedownloads.rockstargames.com/public/installer/Rockstar-Games-Launcher.exe",
     "fichier": "Rockstar-Games-Launcher.exe",
     "raison": "Fonctionne avec Proton. GTA Online reste bloqué : son anti-triche refuse Linux."},
]

# Sélection : les logiciels qu'on cherche en venant de Windows, rangés par usage. Le reste du
# catalogue Flathub se trouve par la recherche. Une fois le catalogue arrivé, une application qui
# n'y est plus (retirée, renommée) n'est pas montrée : voir rayon_applications.
# Demande d'Enrix du 6 décembre 2026 : « une plus grande variété d'applications » et « des VPN comme
# Proton avec l'interface graphique comme sur Windows ».
SELECTION = [
    ("Internet", [("org.mozilla.firefox", "Firefox"), ("com.google.Chrome", "Google Chrome"),
                  ("com.brave.Browser", "Brave"), ("com.microsoft.Edge", "Microsoft Edge"),
                  ("app.zen_browser.zen", "Zen Browser"), ("com.vivaldi.Vivaldi", "Vivaldi"),
                  ("org.qbittorrent.qBittorrent", "qBittorrent"), ("org.filezillaproject.Filezilla", "FileZilla")]),
    # Proton d'abord (demande d'Enrix du 7 décembre 2026 : « autant utiliser Proton au max ») : VPN, mots de
    # passe, courrier. Ce sont des paquets de la communauté, construits à partir du code publié par Proton.
    ("VPN et vie privée", [("com.protonvpn.www", "Proton VPN"), ("me.proton.Pass", "Proton Pass"),
                           ("me.proton.Mail", "Proton Mail"), ("org.mozilla.vpn", "Mozilla VPN"),
                           ("com.surfshark.Surfshark", "Surfshark"), ("com.bitwarden.desktop", "Bitwarden"),
                           ("org.keepassxc.KeePassXC", "KeePassXC"), ("org.torproject.torbrowser-launcher", "Tor Browser")]),
    ("Communiquer", [("dev.vencord.Vesktop", "Vesktop"), ("com.discordapp.Discord", "Discord"),
                     ("org.signal.Signal", "Signal"), ("com.github.IsmaelMartinez.teams_for_linux", "Teams"),
                     ("us.zoom.Zoom", "Zoom"), ("com.slack.Slack", "Slack"), ("im.riot.Riot", "Element"),
                     ("com.teamspeak.TeamSpeak", "TeamSpeak")]),
    ("Jeu", [("com.github.Matoking.protontricks", "Protontricks"), ("net.davidotek.pupgui2", "ProtonUp-Qt"),
             ("io.github.radiolamp.mangojuice", "MangoJuice"), ("org.prismlauncher.PrismLauncher", "Prism Launcher"),
             ("com.usebottles.bottles", "Bottles"), ("org.openrgb.OpenRGB", "OpenRGB"),
             ("io.github.antimicrox.antimicrox", "AntiMicroX"), ("com.moonlight_stream.Moonlight", "Moonlight"),
             ("dev.lizardbyte.app.Sunshine", "Sunshine"), ("io.itch.itch", "itch"), ("sh.ppy.osu", "osu!")]),
    ("Émulateurs", [("org.libretro.RetroArch", "RetroArch"), ("org.DolphinEmu.dolphin-emu", "Dolphin"),
                    ("net.pcsx2.PCSX2", "PCSX2"), ("org.duckstation.DuckStation", "DuckStation"),
                    ("org.ppsspp.PPSSPP", "PPSSPP"), ("net.rpcs3.RPCS3", "RPCS3")]),
    ("Créer et diffuser", [("com.obsproject.Studio", "OBS Studio"), ("org.kde.kdenlive", "Kdenlive"),
                           ("org.gimp.GIMP", "GIMP"), ("org.kde.krita", "Krita"), ("org.inkscape.Inkscape", "Inkscape"),
                           ("org.blender.Blender", "Blender"), ("org.audacityteam.Audacity", "Audacity"),
                           ("fr.handbrake.ghb", "HandBrake"), ("org.darktable.Darktable", "darktable"),
                           ("org.shotcut.Shotcut", "Shotcut"), ("org.freecad.FreeCAD", "FreeCAD"),
                           ("com.prusa3d.PrusaSlicer", "PrusaSlicer")]),
    ("Musique et vidéo", [("com.spotify.Client", "Spotify"), ("org.videolan.VLC", "VLC"), ("io.mpv.Mpv", "mpv"),
                          ("com.stremio.Stremio", "Stremio"), ("io.freetubeapp.FreeTube", "FreeTube"),
                          ("tv.plex.PlexDesktop", "Plex"), ("com.github.iwalton3.jellyfin-media-player", "Jellyfin"),
                          ("org.kde.elisa", "Elisa"), ("org.strawberrymusicplayer.strawberry", "Strawberry"),
                          ("com.github.wwmm.easyeffects", "Easy Effects"), ("org.nickvision.tubeconverter", "Parabolic"),
                          ("de.haeckerfelix.Shortwave", "Shortwave")]),
    ("Bureautique", [("org.onlyoffice.desktopeditors", "ONLYOFFICE"), ("org.libreoffice.LibreOffice", "LibreOffice"),
                     ("org.mozilla.thunderbird", "Thunderbird"), ("md.obsidian.Obsidian", "Obsidian"),
                     ("com.github.xournalpp.xournalpp", "Xournal++"), ("org.kde.okular", "Okular"),
                     ("com.github.jeromerobert.pdfarranger", "PDF Arranger"), ("net.cozic.joplin_desktop", "Joplin"),
                     ("com.calibre_ebook.calibre", "calibre"), ("org.gnucash.GnuCash", "GnuCash")]),
    ("Étudier", [("net.ankiweb.Anki", "Anki"), ("org.zotero.Zotero", "Zotero"), ("org.geogebra.GeoGebra", "GeoGebra"),
                 ("org.texstudio.TeXstudio", "TeXstudio"), ("io.github.Qalculate.qalculate-qt", "Qalculate!"),
                 ("org.jupyter.JupyterLab", "JupyterLab"), ("org.stellarium.Stellarium", "Stellarium"),
                 ("com.github.johnfactotum.Foliate", "Foliate")]),
    ("Développer", [("com.visualstudio.code", "Visual Studio Code"), ("com.vscodium.codium", "VSCodium"),
                    ("dev.zed.Zed", "Zed"), ("org.godotengine.Godot", "Godot"), ("com.unity.UnityHub", "Unity Hub"),
                    ("com.jetbrains.PyCharm-Community", "PyCharm"), ("com.jetbrains.IntelliJ-IDEA-Community", "IntelliJ IDEA"),
                    ("com.google.AndroidStudio", "Android Studio"), ("cc.arduino.IDE2", "Arduino IDE"),
                    ("io.podman_desktop.PodmanDesktop", "Podman Desktop"), ("io.dbeaver.DBeaverCommunity", "DBeaver"),
                    ("com.getpostman.Postman", "Postman")]),
    ("Outils", [("io.missioncenter.MissionCenter", "Mission Center"), ("com.github.tchx84.Flatseal", "Flatseal"),
                ("io.github.peazip.PeaZip", "PeaZip"), ("org.localsend.localsend_app", "LocalSend"),
                ("com.rustdesk.RustDesk", "RustDesk"), ("com.anydesk.Anydesk", "AnyDesk"),
                ("org.remmina.Remmina", "Remmina"), ("org.kde.filelight", "Filelight"),
                ("it.mijorus.gearlever", "Gear Lever"), ("org.fedoraproject.MediaWriter", "Fedora Media Writer")]),
]


FICHIERS = os.environ.get("AETHEROS_FICHIERS") or "/usr/bin/aetheros-fichiers"


def choisir_fichier(titre, dossier, filtres):
    """Demande un fichier par notre fenêtre de choix (celle de l'application Fichiers), comme les Paramètres :
    son chemin, ou '' si la personne renonce. `filtres` : [(nom, [motifs])]."""
    demande = {"mode": "ouvrir", "titre": titre, "dossier": dossier or HOME, "nom": "",
               "filtres": [{"nom": n, "motifs": list(m)} for n, m in filtres]}
    try:
        if os.path.exists(FICHIERS):
            sortie = subprocess.run([FICHIERS, "--choisir", json.dumps(demande)], capture_output=True, text=True, timeout=900).stdout
            uris = json.loads(sortie.splitlines()[-1]).get("uris") or [] if sortie.strip() else []
            return QUrl(uris[0]).toLocalFile() if uris else ""
        motifs = " ".join(m for _, liste in filtres for m in liste)
        fait = subprocess.run(["kdialog", "--title", titre, "--getopenfilename", dossier or HOME, motifs],
                              capture_output=True, text=True, timeout=900)
        return fait.stdout.strip() if fait.returncode == 0 else ""
    except (OSError, ValueError, AttributeError, IndexError, subprocess.SubprocessError):
        return ""


def sh(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, LC_ALL="C.UTF-8"))
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as err:
        return 1, "", str(err)


_core = None


def core():
    """Le module exedoctor : compatibilité, Proton, programmes Windows."""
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


# ------------------------------------------------------------------ ce PC
_pc = None


def pc():
    """Ce que l'outil de compatibilité sait du PC : carte graphique, Vulkan, Proton."""
    global _pc
    if _pc is None:
        try:
            rep = core().Report()
            core().check_system(rep)
            bad = [m for lv, m in rep.items if lv == "bad"]
            vulkan = not rep.sys.get("software_vulkan") and not any("vulkan" in m.lower() for m in bad)
            _pc = {"vulkan": vulkan, "probleme": bad[0] if bad else "",
                   "carte": core().gpu_label(rep) if hasattr(core(), "gpu_label") else ""}
        except Exception as err:          # le magasin reste utilisable sans cette analyse
            _pc = {"vulkan": True, "probleme": "", "carte": "", "erreur": str(err)}
    return _pc


def compat(methode):
    """Badge et raison de compatibilité pour CE PC."""
    p = pc()
    if methode == "natif":
        return "natif", "Natif"
    if methode == "proton":
        if not p["vulkan"]:
            return "reglages", "Réglages"
        return "compatible", "Compatible"
    if methode == "windows":
        return "windows", "Windows"
    return "natif", "Natif"


# ------------------------------------------------------------------ catalogue Flathub local
_catalogue = None
_catalogue_lock = threading.Lock()


def catalogue():
    """Applications Flathub d'après le fichier appstream gardé par flatpak : {id: fiche}."""
    global _catalogue
    with _catalogue_lock:
        if _catalogue is not None:
            return _catalogue
        _catalogue = {}
        for base in APPSTREAM:
            for nom in ("appstream.xml.gz", "appstream.xml"):
                chemin = os.path.join(base, nom)
                if os.path.isfile(chemin):
                    try:
                        _catalogue.update(lire_appstream(chemin, base))
                    except Exception:
                        pass
                    break
        return _catalogue


def chercher_catalogue():
    """Va chercher le catalogue Flathub pour ce compte (sans mot de passe). Rend True s'il est arrivé."""
    global _catalogue
    if catalogue():
        return False
    sh(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
        "https://dl.flathub.org/repo/flathub.flatpakrepo"], 120)
    sh(["flatpak", "update", "--user", "--appstream", "flathub"], 600)
    with _catalogue_lock:
        _catalogue = None
    return bool(catalogue())


NOMS = {}       # noms de la sélection, quand le catalogue n'est pas encore là


def nom_app(app_id):
    if not NOMS:
        NOMS.update({i: n for _, ids in SELECTION for i, n in ids})
    return (fiche_catalogue(app_id) or {}).get("nom") or NOMS.get(app_id) or app_id.split(".")[-1]


def lire_appstream(chemin, base):
    import gzip
    import xml.etree.ElementTree as ET
    ouvrir = gzip.open if chemin.endswith(".gz") else open
    apps = {}
    langue = "{http://www.w3.org/XML/1998/namespace}lang"
    with ouvrir(chemin, "rb") as f:
        racine = None
        for evenement, el in ET.iterparse(f, events=("start", "end")):
            if evenement == "start":
                if racine is None:
                    racine = el
                continue
            if el.tag != "component":
                continue
            if el.get("type") in ("desktop-application", "desktop", "console-application"):
                # L'identifiant qui sert à installer est celui du paquet Flatpak ; celui de la fiche
                # peut différer (suffixe .desktop, casse).
                paquet = next((b.text.strip().split("/") for b in el.findall("bundle")
                               if b.get("type") == "flatpak" and b.text), [])
                if len(paquet) >= 2 and paquet[0] == "app":
                    app_id = paquet[1]
                else:
                    app_id = (el.findtext("id") or "").removesuffix(".desktop")

                def texte(tag):
                    fr = [e.text for e in el.findall(tag) if e.get(langue) in ("fr", "fr_FR") and e.text]
                    if fr:
                        return fr[0].strip()
                    std = [e.text for e in el.findall(tag) if not e.get(langue) and e.text]
                    return std[0].strip() if std else ""
                # icônes : les fichiers gardés par flatpak (cherchés à l'affichage), sinon l'adresse Flathub
                fichiers = [app_id + ".png"] + [e.text.strip() for e in el.findall("icon")
                                               if e.get("type") == "cached" and e.text]
                distantes = sorted(((int(e.get("width") or 0), e.text.strip()) for e in el.findall("icon")
                                    if e.get("type") == "remote" and e.text), reverse=True)
                distante = next((u for t, u in distantes if t <= 128), distantes[0][1] if distantes else "")
                def origine(tag):
                    return next((e.text.strip() for e in el.findall(tag) if not e.get(langue) and e.text), "")
                # pour la recherche : les deux langues, les mots-clés, les catégories (voir recherche.py)
                cles = [e.text for e in el.findall("keywords/keyword") if e.text and e.get(langue) in (None, "fr", "fr_FR")]
                categories = [e.text for e in el.findall("categories/category") if e.text]
                verifie = any((v.get("key") or "") == "flathub::verification::verified" and (v.text or "").strip() == "true"
                              for v in el.findall("custom/value") + el.findall("metadata/value"))
                editeur = texte("developer_name") or texte("developer/name")
                apps[app_id] = {"id": app_id, "nom": texte("name"), "resume": texte("summary"), "icone": "",
                                "_icones": (base, tuple(dict.fromkeys(fichiers)), distante), "editeur": editeur,
                                "_cherche": recherche_mod.preparer(texte("name"), (origine("name"), app_id.split(".")[-1]), cles,
                                                               texte("summary") + " " + origine("summary"), categories, editeur),
                                "_poids": 120 if verifie else 0}
            racine.clear()      # sans cela tout le catalogue reste en mémoire
    return apps


def icone_app(a):
    """Adresse de l'icône d'une fiche du catalogue : fichier local s'il existe, sinon celle de Flathub."""
    base, fichiers, distante = a.get("_icones") or ("", (), "")
    for taille in ("128x128", "64x64"):
        for nom in fichiers:
            chemin = os.path.join(base, "icons", taille, nom)
            if os.path.isfile(chemin):
                return QUrl.fromLocalFile(chemin).toString()
    return distante if distante.startswith("https://") else ""


def installes():
    code, out, _ = sh(["flatpak", "list", "--app", "--columns=application"], 30)
    return set(out.split()) if code == 0 else set()


def fiche_catalogue(app_id):
    """La fiche du catalogue pour cet identifiant ; à la casse près, car Flathub renomme parfois
    (org.mozilla.Thunderbird est devenu org.mozilla.thunderbird). Rend None si elle n'y est pas."""
    c = catalogue()
    if app_id in c:
        return c[app_id]
    bas = app_id.lower()
    return next((v for k, v in c.items() if k.lower() == bas), None)


def fiche_app(app_id, deja, nom=""):
    a = dict(fiche_catalogue(app_id) or {"id": app_id, "nom": nom or app_id.split(".")[-1], "resume": "", "icone": ""})
    badge, libelle = compat("natif")
    a.update({"badge": badge, "badgeTexte": libelle, "installe": app_id in deja or a["id"] in deja,
              "raison": "Logiciel Linux, installé depuis Flathub.", "type": "flatpak"})
    a["icone"] = icone_app(a)
    for interne in ("_icones", "_cherche", "_poids"):
        a.pop(interne, None)
    return a


def logo(ident):
    """Le tracé SVG du logo d'un lanceur (dossier logos), ou ''."""
    try:
        with open(os.path.join(HERE, "logos", ident + ".svg"), encoding="utf-8") as f:
            trace = re.search(r'<path d="([^"]+)"', f.read())
    except OSError:
        return ""
    return trace.group(1) if trace else ""


# ------------------------------------------------------------------ rayons
def rayon_lanceurs():
    deja = installes()
    fiches = []
    for l in LANCEURS:
        badge, libelle = compat(l["methode"])
        f = {"id": l["id"], "nom": l["nom"], "resume": l["sous"], "badge": badge, "badgeTexte": libelle,
             "raison": l["raison"], "methode": "Version Linux" if l["methode"] == "natif" else "avec Proton",
             "type": "flatpak" if l.get("flatpak") else "windows", "icone": "", "lettre": l["nom"][0], "logo": logo(l["id"])}
        if l.get("flatpak"):
            f["flatpak"] = l["flatpak"]
            f["installe"] = l["flatpak"] in deja or bool(l.get("systeme") and shutil.which(l["systeme"]))
            info = catalogue().get(l["flatpak"])
            if info and not f["logo"]:
                f["icone"] = icone_app(info)
        else:
            f["installe"] = bool(programme_windows(l["fichier"]))
        if badge == "reglages":
            probleme = (pc()["probleme"] or "la carte graphique n'a pas été reconnue").rstrip(".")
            f["raison"] += " Sur ce PC : " + probleme[:1].lower() + probleme[1:] + "."
        fiches.append(f)
    return {"fiches": fiches, "pc": pc()}


# ------------------------------------------------------------------ services sur le web
# Ce qu'on cherche par son nom et qui n'a pas d'application à installer ici : le Magasin propose
# le site, avec un raccourci dans le menu des applications.
_web = None


def services_web():
    global _web
    if _web is None:
        try:
            with open(os.path.join(HERE, "web.json"), encoding="utf-8") as f:
                _web = [s for s in json.load(f) if re.fullmatch(r"[a-z0-9]+", s.get("id", ""))
                        and s.get("url", "").startswith("https://")]
        except (OSError, ValueError):
            _web = []
    return _web


def raccourci_web(ident):
    return os.path.join(HOME, ".local/share/applications", f"aetheros-web-{ident}.desktop")


def fiche_web(s):
    return {"id": s["id"], "nom": s["nom"], "resume": s.get("resume", ""), "type": "web", "icone": "",
            "lettre": s["nom"][0], "badge": "compatible", "badgeTexte": "Site web",
            "raison": s.get("raison") or "Service en ligne : il s'ouvre dans le navigateur, avec un raccourci dans le menu.",
            "installe": os.path.isfile(raccourci_web(s["id"]))}


APPLICATIONS_SYSTEME = "/usr/share/applications"


def fiche_systeme(a):
    """Une application qui fait partie d'AetherOS (Bloc-notes, Fichiers…) : rien à installer, on l'ouvre."""
    return {"id": a["id"], "nom": a["nom"], "resume": a.get("resume", ""), "type": "systeme", "icone": "",
            "lettre": a["nom"][0], "badge": "natif", "badgeTexte": "Déjà là",
            "raison": "Fait partie d'AetherOS : rien à installer.", "installe": True}


def applications_systeme():
    """Celles de la table (recherche.json) qui sont bien dans ce système."""
    return [a for a in recherche_mod.tables()["systeme"] if os.path.isfile(os.path.join(APPLICATIONS_SYSTEME, a["id"] + ".desktop"))]


# ------------------------------------------------------------------ logiciels Windows (catalogue winget)
_windows_bruts, _windows_pretes = [], {}
WINDOWS_MAXI = 6


def windows_faits():
    try:
        with open(WINDOWS_FAITS, encoding="utf-8") as f:
            faits = json.load(f)
        return faits if isinstance(faits, dict) else {}
    except (OSError, ValueError):
        return {}


def noter_windows(ident, fichier):
    faits = windows_faits()
    faits[ident] = os.path.basename(fichier)
    os.makedirs(os.path.dirname(WINDOWS_FAITS), exist_ok=True)
    with open(WINDOWS_FAITS + ".tmp", "w", encoding="utf-8") as f:
        json.dump(faits, f, ensure_ascii=False, indent=1)
    os.replace(WINDOWS_FAITS + ".tmp", WINDOWS_FAITS)


def fiche_windows(l, faits=None):
    """Un logiciel Windows du catalogue : rien n'est promis, l'outil de compatibilité dira ce qu'il en pense."""
    faits = windows_faits() if faits is None else faits
    return {"id": windows_mod.PREFIXE + l["id"], "nom": l["nom"], "resume": "Logiciel Windows", "type": "winget",
            "icone": "", "lettre": l["nom"][:1] or "?", "badge": "windows", "badgeTexte": "Windows",
            "methode": "version " + l["version"] if l["version"] else "",
            "raison": "Sans garantie : l'outil de compatibilité l'analyse et donne son estimation avant d'installer.",
            "installe": bool(programme_windows(faits.get(l["id"], "")))}


def chercher_windows(texte, deja_montres=()):
    """(logiciels Windows qui portent ce nom, [(nom, raison)] de ceux qui ne peuvent pas marcher sous Linux).
    Un mot-clé seul (« navigateur ») ne suffit pas : la recherche doit viser le nom du logiciel. Quand des
    applications Linux répondent déjà, seul le logiciel qui porte exactement ce nom est proposé ; et jamais
    celui qui existe déjà en version Linux dans les résultats (Firefox pour Windows à côté de Firefox)."""
    voulus = recherche_mod.demande(texte)
    if not voulus or max(len(v) for v in voulus) < 3:
        return [], []
    phrase = " ".join(recherche_mod.mots(texte))
    pris = {" ".join(recherche_mod.mots(n)) for n in deja_montres}
    if phrase in pris:
        return [], []                                  # ce nom-là existe déjà pour Linux : rien à aller chercher chez Windows
    if not _windows_bruts:
        _windows_bruts.extend((" ".join((l["nom"], l["court"], l["id"])).lower(), l) for l in windows_mod.liste())
    candidats = []
    for brut, l in _windows_bruts:
        if not any(v in brut for v in voulus):
            continue
        prete = _windows_pretes.get(l["id"])
        if prete is None:
            # le nom court (« firefox ») et l'identifiant comptent comme d'autres noms ; un nom simple passe devant
            nom = recherche_mod.mots(l["nom"])
            editeur = "".join(recherche_mod.mots(l["editeur"]))
            noms = {" ".join(nom), " ".join(recherche_mod.mots(l["court"])), " ".join(recherche_mod.mots(recherche_mod.designe(l["nom"])))}
            if len(nom) > 1 and editeur == nom[0]:
                noms.add(" ".join(nom[1:]))            # « Mozilla Firefox » se dit aussi « firefox »
            poids = 60 - min(60, 6 * l["id"].count(".") + 2 * len(nom))
            prete = _windows_pretes[l["id"]] = (recherche_mod.preparer(l["nom"], (l["court"], l["id"]), l["mots"], editeur=l["editeur"]),
                                                poids, dict(l, _noms=noms, _mots=nom + recherche_mod.mots(l["court"])))
        candidats.append(prete)
    trouves, _ = recherche_mod.chercher(texte, candidats, limite=60, flou=False)
    trouves.sort(key=lambda l: phrase not in l["_noms"])           # celui qui porte exactement ce nom, d'abord
    gardes, bloques, vus = [], [], set()
    for l in trouves:
        exact = phrase in l["_noms"]
        if l["nom"].lower() in vus or l["id"] in windows_mod.A_NOUS or l["_noms"] & pris:
            continue
        if (deja_montres and not exact) or not any(m.startswith(v) for v in voulus for m in l["_mots"]):
            continue
        raison = windows_mod.bloque(l["id"])
        if raison:
            bloques.append((re.sub(r"\s*(\(.*\)|PBE)$", "", l["nom"]).strip(), raison))
            continue
        vus.add(l["nom"].lower())
        if len(gardes) < WINDOWS_MAXI:
            gardes.append({c: val for c, val in l.items() if not c.startswith("_")})
    return gardes, bloques


def sans_accents(texte):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


def rayon_applications(recherche=""):
    deja = installes()
    if recherche:
        return chercher_applications(recherche, deja)
    # catalogue arrivé : seulement ce qui s'y trouve encore (une application retirée de Flathub ne
    # doit pas rester en vitrine avec un bouton qui échoue)
    connu = bool(catalogue())
    sections = [{"titre": titre, "fiches": [fiche_app(i, deja, n) for i, n in ids if not connu or fiche_catalogue(i)]}
                for titre, ids in SELECTION]
    return {"sections": [s for s in sections if s["fiches"]], "catalogue": connu}


_choisies = set()
# à pertinence égale, ce qu'AetherOS propose en premier pour le VPN, les mots de passe et le courrier
PREFERES = {"com.protonvpn.www", "me.proton.pass", "me.proton.mail"}


def chercher_applications(texte, deja):
    """Les résultats d'une recherche (voir recherche.py) : ce qui remplace un logiciel Windows sans version
    Linux, les lanceurs, les applications classées par pertinence, les services du web."""
    cat = catalogue()
    if not _choisies:
        _choisies.update(i.lower() for _, ids in SELECTION for i, _ in ids)
    sections, tape = [], texte
    # ce qui est déjà dans AetherOS : inutile d'aller le chercher ailleurs
    systeme, _ = recherche_mod.chercher(texte, [(recherche_mod.preparer(a["nom"], (a["id"],), a.get("mots") or (), a.get("resume", "")), 0, a)
                                                for a in applications_systeme()], flou=False)
    if systeme:
        sections.append({"titre": "Déjà dans AetherOS", "fiches": [fiche_systeme(a) for a in systeme]})
    # un logiciel Windows qui n'existe pas pour Linux : ce qui le remplace, d'abord
    remplace, pris = recherche_mod.equivalent(texte), set()
    if remplace:
        nom, quoi = remplace
        fiches = [fiche_app(a["id"], deja) for a in (fiche_catalogue(i) for i in quoi.get("linux") or []) if a]
        fiches += [fiche_web(s) for s in services_web() if s["id"] in (quoi.get("web") or [])]
        if fiches:
            pris = {f["id"] for f in fiches}
            sections.append({"titre": f"À la place de {nom}", "fiches": fiches,
                             "sous": f"{nom[0].upper() + nom[1:]} n'a pas de version Linux. Voici ce qui fait le même travail."})
            texte = recherche_mod.designe(texte) or texte      # « Microsoft Word » : le reste se cherche à « word »
        else:
            remplace = None
    apps, proches = recherche_mod.chercher(texte, [(a["_cherche"], a["_poids"] + (900 if a["id"].lower() in _choisies else 0) + (200 if a["id"].lower() in PREFERES else 0), a)
                                                   for a in cat.values() if a["id"] not in pris])
    # lanceurs et services : la tolérance aux fautes seulement si aucune application ne porte ce nom
    tolerer = proches or not apps
    lanceurs, _ = recherche_mod.chercher(texte, [(recherche_mod.preparer(f["nom"], (f["id"],), (), f.get("resume", "")), 0, f)
                                                 for f in rayon_lanceurs()["fiches"]], flou=tolerer)
    web, _ = recherche_mod.chercher(texte, [(recherche_mod.preparer(s["nom"], (s["id"],), s.get("mots", "").split(), s.get("resume", "")), 0, s)
                                            for s in services_web() if s["id"] not in pris], flou=tolerer)
    if lanceurs:
        sections.append({"titre": "Launchers de jeux", "fiches": lanceurs})
    if apps:
        sections.append({"titre": "Applications proches de ce nom" if proches else "Applications",
                         "fiches": [fiche_app(a["id"], deja) for a in apps]})
    if web:
        sections.append({"titre": "Sur le web", "fiches": [fiche_web(s) for s in web]})
    # logiciels Windows : en dernier, et pas quand on vient de dire que ce logiciel-là ne marche pas sous Linux
    if not recherche_mod.equivalent(tape):
        montres = [f["nom"] for s in sections for f in s["fiches"]]
        de_windows, bloques = chercher_windows(texte, montres)
        refus = "{} ne peut pas marcher sous Linux : {} Aucun réglage d'AetherOS n'y change rien.".format(
            *min(bloques, key=lambda b: len(b[0]))) if bloques else ""
        if de_windows:
            faits = windows_faits()
            sections.append({"titre": "Logiciels Windows", "fiches": [fiche_windows(l, faits) for l in de_windows],
                             "sous": refus or "Faits pour Windows. AetherOS peut en lancer beaucoup, pas tous : l'outil de "
                                              "compatibilité donne son estimation avant l'installation."})
        elif refus and not sections:
            sections.append({"titre": "Logiciels Windows", "fiches": [], "vide": refus})
    if not sections:
        sections = [{"titre": f"Résultats pour « {tape} »", "fiches": [],
                     "vide": "Rien à ce nom dans le catalogue. Pour un programme Windows, téléchargez son "
                             "installateur (.exe) et ouvrez-le : AetherOS s'occupe du reste."
                             if cat else "Le catalogue n'est pas encore arrivé : réessayez dans un instant."}]
    elif len(sections) == 1 and not remplace and not proches and not systeme and sections[0]["titre"] != "Logiciels Windows":
        sections[0]["titre"] = f"Résultats pour « {tape} »"
    return {"sections": sections, "catalogue": bool(cat)}


def programme_windows(fichier):
    """Préfixe exedoctor déjà créé pour cet installateur, s'il existe."""
    if not fichier:
        return ""
    chemin = os.path.join(PREFIXES, core().slug(fichier))
    return chemin if os.path.isdir(chemin) else ""


def rayon_programmes():
    fiches = []
    for prefixe in sorted(glob.glob(os.path.join(PREFIXES, "*"))):
        if not os.path.isdir(prefixe):
            continue
        recette = {}
        try:
            with open(os.path.join(prefixe, "exedoctor.json"), encoding="utf-8") as f:
                recette = json.load(f)
        except (OSError, ValueError):
            pass
        raccourcis = []
        for d in glob.glob(os.path.join(HOME, ".local/share/applications/*.desktop")):
            try:
                with open(d, encoding="utf-8", errors="replace") as f:
                    contenu = f.read()
            except OSError:
                continue
            if f"X-AetherOS-Prefix={prefixe}" in contenu:
                nom = re.search(r"^Name=(.*)$", contenu, re.M)
                raccourcis.append({"nom": nom.group(1) if nom else os.path.basename(d), "fichier": d})
        corr = recette.get("corrections") or {}
        proton = os.path.basename(corr.get("proton", "")) or "automatique"
        fiches.append({"id": prefixe, "nom": (raccourcis[0]["nom"] if raccourcis else os.path.basename(prefixe)),
                       "exe": recette.get("exe", ""), "proton": proton, "raccourcis": raccourcis,
                       "reglages": " ".join(corr.get("verbs", []) + [f"{k}={v}" for k, v in corr.get("env", {}).items()])})
    protons = [{"label": "Automatique", "chemin": ""}] + [{"label": os.path.basename(p), "chemin": p}
                                                          for p in core().find_protons()]
    return {"fiches": fiches, "protons": protons}


def duree_jouee(minutes):
    """Le temps de jeu, dit simplement : « 45 min », « 12 h », « 12 h 30 »."""
    minutes = int(minutes or 0)
    if minutes <= 0:
        return ""
    if minutes < 60:
        return f"{minutes} min"
    heures, reste = divmod(minutes, 60)
    return f"{heures} h" if heures >= 100 or reste == 0 else f"{heures} h {reste:02d}"


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def derniere_partie(quand, maintenant=None):
    """La date de la dernière partie : « aujourd'hui », « hier », « il y a 4 jours », « 12 mars 2024 »."""
    import datetime
    if not quand or quand <= 0:
        return ""
    jour = datetime.date.fromtimestamp(quand)
    ecart = ((maintenant or datetime.date.today()) - jour).days
    if ecart <= 0:
        return "aujourd'hui"
    if ecart == 1:
        return "hier"
    if ecart < 30:
        return f"il y a {ecart} jours"
    return f"{jour.day}{'er' if jour.day == 1 else ''} {MOIS[jour.month - 1]} {jour.year}"


def rayon_bibliotheque():
    """Les jeux de tous les lanceurs. Les lanceurs absents sont proposés à l'installation."""
    d = jeux.bibliotheque()
    # manette forcée : le réglage est lu là où chaque lanceur le garde
    steam, heroic = jeux.steam_racine(), jeux.heroic_racine()
    forcees = manette.steam_forcees(steam) if steam else {}
    for j in d["jeux"]:
        # la jaquette : celle qui est déjà sur le disque et qui a la bonne forme ; sinon l'adresse donnée par le
        # lanceur en attendant que la recherche (Backend._images_jeux) l'ait mesurée ou en ait trouvé une autre
        sure = images.locale(j, "affiche")
        j["imageSure"] = bool(sure)
        if sure:
            j["image"] = sure
        elif images.deja_cherchee(j["cle"], "affiche"):
            j["image"] = ""
        j["forcable"] = j["etat"] == "installe" and j["source"] != "perso"
        j["temps"] = duree_jouee(j.get("minutes"))
        j["compte"] = j["source"] == "steam" or j["source"] in jeux.BOUTIQUES       # ces lanceurs comptent le temps de jeu
        j["derniere"] = derniere_partie(j.get("joue"))
        if j["source"] == "steam":
            j["forcee"] = forcees.get(j["id"], "")
        elif j["source"] in jeux.BOUTIQUES:
            j["forcee"] = manette.heroic_forcee(heroic, j["id"]) if j["forcable"] else ""
        else:
            j["forcee"] = manette.prefixe_forcee(jeux.prefixe_de(j.get("exe", "")))
    d["manettes"] = manette.manettes()
    deja = installes()
    d["heroic"] = jeux.HEROIC_FLATPAK in deja or bool(shutil.which("heroic"))
    d["steam"] = bool(shutil.which("steam")) or "com.valvesoftware.Steam" in deja
    return d


CHARGEURS = {"bibliotheque": rayon_bibliotheque, "lanceurs": rayon_lanceurs, "applications": rayon_applications,
             "programmes": rayon_programmes}


# ------------------------------------------------------------------ interface
class Backend(QObject):
    rayonChanged = Signal()
    dataChanged = Signal()
    busyChanged = Signal()
    noticeChanged = Signal()
    progressChanged = Signal()
    raiseRequested = Signal()
    rechercheDemandee = Signal(str)        # recherche venue d'ailleurs (menu, ligne de commande)
    _loaded = Signal(str, object, int)
    _said = Signal(str, str)
    _progress = Signal(str, str, int)
    _catalogue_arrive = Signal()
    _programme_retire = Signal()
    visuelsChanged = Signal()
    fichesChanged = Signal()
    comptesChanged = Signal()
    _fiche = Signal(str, "QVariantMap")    # clé du jeu, ce qu'on en dit
    _image = Signal(str, str, str)         # clé du jeu, type d'image, adresse (vide : rien trouvé)
    _compte = Signal(str, str, str)        # lanceur, niveau du message, message (vide : rien à dire)
    candidatsChanged = Signal()
    _candidats_arrives = Signal(int, str, "QVariantList", bool)    # recherche n°, texte, jeux trouvés, panne ?
    _apercu = Signal(int, "QVariantMap", bool)                     # jeu de la boutique, sa fiche, panne ?
    apercuArrive = Signal(int, "QVariantMap")   # la fiche d'un jeu de la boutique, pour remplir le formulaire
    apercuWebArrive = Signal(str, "QVariantMap")    # la fiche d'un jeu trouvé hors de Steam (référence, fiche)
    fichierChoisi = Signal(str, str)            # ce qu'on choisissait (exe, affiche…), chemin ('' : renoncé)
    imagesWebChanged = Signal()
    _images_web_arrivees = Signal(int, "QVariantList", bool, bool)   # recherche n°, images, panne ?, la suite ?
    imagePrise = Signal(str, str, str)          # type d'image, fichier d'attente ('' : refusée), ce qu'il faut en dire
    jeuEnregistre = Signal(str)                 # clé du jeu ajouté ou modifié, une fois la bibliothèque relue

    def __init__(self, rayon="", mode_jeux=False):
        super().__init__()
        self._jeux = mode_jeux
        self._permis = RAYONS_JEUX if mode_jeux else RAYONS_MAGASIN
        self._rayon = rayon if rayon in self._permis else self._permis[0]
        self._data = {r: {} for r in RAYONS}
        self._busy = set()
        self._notice = {"text": "", "level": "info"}
        self._prog = {}                        # id -> {texte, pourcent}
        self._recherche = ""                   # filtre du rayon Applications
        self._serie = {}                       # rayon -> numéro du dernier chargement demandé
        self._loaded.connect(self._on_loaded)
        # images des jeux, cherchées par type en arrière-plan (voir images.py)
        self._visuels = {}                  # « clé du jeu|type » -> adresse de l'image, vide si elle n'existe pas
        self._demandes = set()
        self._file = queue.PriorityQueue()
        self._rang = 0
        self._chercheurs = 0
        self._annonce = QTimer(self)        # plusieurs images arrivées coup sur coup : une seule mise à jour
        self._annonce.setSingleShot(True)
        self._annonce.setInterval(200)
        self._annonce.timeout.connect(self.visuelsChanged)
        self._image.connect(self._on_image)
        self._fiches = {}                   # clé du jeu -> {"description", "studio", "editeur", "sortie", "genres"}
        self._fiche.connect(self._on_fiche)
        # fiches modifiées et jeux ajoutés à la main (voir perso.py)
        self._trouvees = {}                 # clé du jeu -> la fiche trouvée toute seule, avant les changements
        self._apercus = {}                  # jeu de la boutique -> sa fiche, quand la personne l'a désigné
        self._candidats = {"texte": "", "etat": "", "jeux": []}
        self._recherche_jeu = 0
        self._a_ouvrir = ""
        self._candidats_arrives.connect(self._on_candidats)
        # images cherchées sur le web pour la fiche d'un jeu (voir images_web.py)
        self._images_web = {"genre": "", "texte": "", "etat": "", "images": [], "page": 0, "suite": False}
        self._recherche_images = 0
        self._images_web_arrivees.connect(self._on_images_web)
        images_web.ranger()
        self._apercu.connect(self._on_apercu)
        self._said.connect(self._on_said)
        self._progress.connect(self._on_progress)
        self._catalogue_arrive.connect(lambda: self.refresh("applications"))
        self._programme_retire.connect(lambda: self.refresh("programmes"))
        # comptes des lanceurs (voir comptes.py) : connexions et demandes en cours, heure du dernier essai
        self._comptes = set()
        self._essais_comptes = {}
        self._compte.connect(self._on_compte)

    def _on_loaded(self, rayon, value, serie):
        if serie != self._serie.get(rayon):
            return                              # un chargement plus récent est en route
        self._data[rayon] = value
        self._busy.discard(rayon)
        self.dataChanged.emit()
        self.busyChanged.emit()
        if rayon == "bibliotheque":
            self._images_jeux(value.get("jeux") or [])
            self._comptes_a_jour()
            if self._a_ouvrir:
                cle, self._a_ouvrir = self._a_ouvrir, ""
                self.jeuEnregistre.emit(cle)

    # ---- images des jeux
    def _on_image(self, cle, genre, adresse):
        self._visuels[f"{cle}|{genre}"] = adresse
        if not self._annonce.isActive():
            self._annonce.start()

    @Property("QVariantMap", notify=visuelsChanged)
    def visuels(self):
        return self._visuels

    def _demander_image(self, jeu, genre, presse):
        marque = f"{jeu['cle']}|{genre}"
        if marque in self._demandes:
            return
        self._demandes.add(marque)
        self._rang += 1
        self._file.put((0 if presse else 1, self._rang, jeu, genre))
        if self._chercheurs < 4:
            self._chercheurs += 1
            self._thread(self._chercher_images)

    def _chercher_images(self):
        while True:
            _priorite, _rang, jeu, genre = self._file.get()
            try:
                adresse = images.chercher(jeu, genre)
            except Exception:               # une image illisible ne doit pas arrêter la recherche des autres
                adresse = ""
            self._image.emit(jeu["cle"], genre, adresse)

    def _images_jeux(self, liste):
        """Cherche la jaquette des jeux qui n'en ont pas de sûre : ceux sans image d'abord, puis les installés."""
        attente = [j for j in liste if not j.get("imageSure") and f"{j['cle']}|affiche" not in self._demandes
                   and not images.deja_cherchee(j["cle"], "affiche")]
        attente.sort(key=lambda j: (bool(j.get("image")), j["etat"] != "installe"))
        for j in attente:
            self._demander_image(j, "affiche", False)

    @Slot(str, str)
    def demanderVisuel(self, cle, genre):
        """Une image d'un autre type pour ce jeu (bannière, fond, logo, icône) : elle arrive dans `visuels`."""
        jeu = self._un_jeu(cle)
        marque = f"{cle}|{genre}"
        if not jeu or genre not in images.GENRES or marque in self._visuels or marque in self._demandes:
            return
        sure = images.locale(jeu, genre)
        if sure or images.deja_cherchee(cle, genre):
            self._on_image(cle, genre, sure)
        else:
            self._demander_image(jeu, genre, True)

    # ---- fiche d'un jeu
    def _on_fiche(self, cle, fiche):
        self._trouvees[cle] = fiche
        try:
            fiche = perso.fiche(cle, fiche)        # avec ce que la personne a changé elle-même
        except Exception:
            pass
        self._fiches[cle] = fiche
        self.fichesChanged.emit()

    @Property("QVariantMap", notify=fichesChanged)
    def fiches(self):
        return self._fiches

    @Slot(str)
    def demanderFiche(self, cle):
        """Ce qu'on dit de ce jeu (description, studio, sortie) : arrive dans `fiches`, cherché une seule fois."""
        jeu = self._un_jeu(cle)
        if not jeu or cle in self._fiches:
            return
        self._fiches[cle] = dict(fiches.VIDE, attente=True)

        def job():
            try:
                fiche = fiches.chercher(jeu)
            except Exception:               # une fiche illisible ne doit rien casser
                fiche = dict(fiches.VIDE)
            self._fiche.emit(cle, fiche)
        self._thread(job)

    def _on_said(self, text, level):
        self._notice = {"text": text, "level": level}
        self.noticeChanged.emit()

    def _on_progress(self, ident, texte, pourcent):
        if pourcent < 0:
            self._prog.pop(ident, None)
        else:
            self._prog[ident] = {"texte": texte, "pourcent": pourcent}
        self.progressChanged.emit()

    def preparer_catalogue(self):
        """Au lancement : lit le catalogue, et va le chercher s'il n'est pas encore sur ce PC."""
        def job():
            if chercher_catalogue():
                self._catalogue_arrive.emit()
        self._thread(job)

    def _thread(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    def _charger(self, rayon):
        """Lance le chargement d'un rayon ; seul le dernier demandé sera affiché."""
        serie = self._serie[rayon] = self._serie.get(rayon, 0) + 1
        args = (self._recherche,) if rayon == "applications" else ()
        self._busy.add(rayon)
        self.busyChanged.emit()
        self._thread(self._load, rayon, serie, *args)

    def _load(self, rayon, serie=None, *args):
        if serie is None:                       # rechargement après une action (installer, retirer)
            serie = self._serie[rayon] = self._serie.get(rayon, 0) + 1
            args = (self._recherche,) if rayon == "applications" else ()
        try:
            value = CHARGEURS[rayon](*args)
        except Exception as err:
            value = {"erreur": str(err)}
        self._loaded.emit(rayon, value, serie)

    @Property(str, notify=rayonChanged)
    def rayon(self):
        return self._rayon

    @Property("QVariantMap", notify=dataChanged)
    def data(self):
        return self._data

    @Property("QVariantList", notify=busyChanged)
    def busy(self):
        return sorted(self._busy)

    @Property("QVariantMap", notify=noticeChanged)
    def notice(self):
        return self._notice

    @Property("QVariantMap", notify=progressChanged)
    def progress(self):
        return self._prog

    @Property(bool, constant=True)
    def dark(self):
        code, out, _ = sh(["kreadconfig6", "--group", "General", "--key", "ColorScheme"], 5)
        return "clair" not in out.lower()

    @Property(str, constant=True)
    def fond(self):
        """Adresse de l'image du fond d'écran, floutée derrière le panneau en verre."""
        chemin = fond_image(self.dark)
        return QUrl.fromLocalFile(chemin).toString() if chemin else ""

    @Property(bool, constant=True)
    def modeJeux(self):
        """Vrai dans l'application « Jeux » : la bibliothèque et les lanceurs, sans le reste du Magasin."""
        return self._jeux

    @Slot(str)
    def open(self, rayon):
        if rayon in self._permis and rayon != self._rayon:
            self._rayon = rayon
            self.rayonChanged.emit()
        self.refresh(self._rayon)

    @Slot(str)
    def refresh(self, rayon):
        if rayon in CHARGEURS and rayon not in self._busy:
            self._charger(rayon)

    @Slot(str)
    def search(self, texte):
        if self._jeux:                  # dans « Jeux », le champ filtre la bibliothèque, sans passer par ici
            return
        self._recherche = texte.strip()
        if self._rayon != "applications":
            self._rayon = "applications"
            self.rayonChanged.emit()
        self._charger("applications")

    def chercher(self, texte):
        """Recherche demandée de l'extérieur : le champ de la fenêtre la reprend."""
        self.search(texte)
        self.rechercheDemandee.emit(self._recherche)

    @Property(str, constant=True)
    def rechercheInitiale(self):
        return self._recherche

    # ---- services sur le web : un raccourci dans le menu, qui ouvre le site
    @Slot(str)
    def addWeb(self, ident):
        s = next((x for x in services_web() if x["id"] == ident), None)
        if not s:
            return
        try:
            os.makedirs(os.path.dirname(raccourci_web(ident)), exist_ok=True)
            with open(raccourci_web(ident), "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=xdg-open %s\n"
                        "Icon=applications-internet\nCategories=Network;\nX-AetherOS-Web=%s\n"
                        % (s["nom"], s.get("resume", ""), s["url"], ident))
            self._said.emit(f"{s['nom']} est dans le menu des applications. Il s'ouvre dans le navigateur.", "ok")
        except OSError:
            self._said.emit(f"Le raccourci de {s['nom']} n'a pas pu être créé.", "bad")
        self._thread(self._load, self._rayon)

    @Slot(str)
    def removeWeb(self, ident):
        if re.fullmatch(r"[a-z0-9]+", ident):
            try:
                os.remove(raccourci_web(ident))
            except OSError:
                pass
            self._said.emit("Raccourci retiré du menu.", "ok")
            self._thread(self._load, self._rayon)

    @Slot(str)
    def openWeb(self, ident):
        s = next((x for x in services_web() if x["id"] == ident), None)
        if s:
            subprocess.Popen(["xdg-open", s["url"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)

    @Slot(str)
    def openSystem(self, ident):
        """Ouvre une application d'AetherOS trouvée par la recherche."""
        if any(a["id"] == ident for a in applications_systeme()):
            subprocess.Popen(["gio", "launch", os.path.join(APPLICATIONS_SYSTEME, ident + ".desktop")], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    @Slot()
    def clearNotice(self):
        self._on_said("", "info")

    # ---- installer / ouvrir / retirer
    @Slot(str)
    def installFlatpak(self, app_id):
        if app_id in self._prog:
            return

        def job():
            self._progress.emit(app_id, "Préparation…", 0)
            # Installation pour ce compte : pas de mot de passe à demander
            sh(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                "https://dl.flathub.org/repo/flathub.flatpakrepo"], 120)
            cmd = ["flatpak", "install", "--user", "--noninteractive", "--assumeyes", "flathub", app_id]
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                     stdin=subprocess.DEVNULL)
                tampon = ""
                while True:
                    c = p.stdout.read(1)
                    if not c:
                        break
                    if c in "\r\n":
                        m = re.findall(r"(\d{1,3})%", tampon)
                        if m:
                            self._progress.emit(app_id, "Téléchargement…", min(99, int(m[-1])))
                        tampon = ""
                    else:
                        tampon += c
                code = p.wait()
            except OSError:
                code = 1
            self._progress.emit(app_id, "", -1)
            nom = nom_app(app_id)
            if code == 0:
                texte, niveau = f"{nom} est installé. Il est dans le menu des applications.", "ok"
            else:
                texte, niveau = f"{nom} n'a pas pu être installé. Vérifiez la connexion à Internet.", "bad"
            self._said.emit(texte, niveau)
            # une installation dure : on a souvent changé de fenêtre entre-temps
            sh(["notify-send", "-a", "Magasin", "-i", "aetheros-magasin", "Magasin", texte], 10)
            self._load(self._rayon)
        self._thread(job)

    @Slot(str)
    def removeFlatpak(self, app_id):
        def job():
            code, _, _ = sh(["flatpak", "uninstall", "--user", "--noninteractive", "--assumeyes", app_id], 300)
            if code != 0:      # installé pour tout le système (applications de base) : demande d'autorisation
                code, _, _ = sh(["pkexec", "flatpak", "uninstall", "--system", "--noninteractive", "--assumeyes", app_id], 300)
            self._said.emit("Application retirée." if code == 0 else "L'application n'a pas pu être retirée.",
                            "ok" if code == 0 else "bad")
            self._load(self._rayon)
        self._thread(job)

    @Slot(str)
    def openFlatpak(self, app_id):
        subprocess.Popen(["flatpak", "run", app_id] if not shutil.which(app_id) else [app_id],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

    @Slot(str)
    def installLauncher(self, ident):
        lanceur = next((l for l in LANCEURS if l["id"] == ident), None)
        if not lanceur or ident in self._prog:
            return
        if lanceur.get("flatpak"):
            self.installFlatpak(lanceur["flatpak"])
            return

        def job():
            os.makedirs(TELECHARGEMENTS, exist_ok=True)
            cible = os.path.join(TELECHARGEMENTS, lanceur["fichier"])
            self._progress.emit(ident, "Téléchargement…", 0)
            try:
                req = urllib.request.Request(lanceur["url"], headers={"User-Agent": "Mozilla/5.0 (AetherOS)"})
                with urllib.request.urlopen(req, timeout=60) as r, open(cible + ".part", "wb") as f:
                    total, fait = int(r.headers.get("Content-Length") or 0), 0
                    while True:
                        bloc = r.read(1 << 18)
                        if not bloc:
                            break
                        f.write(bloc)
                        fait += len(bloc)
                        if total:
                            self._progress.emit(ident, "Téléchargement…", min(99, fait * 100 // total))
                os.replace(cible + ".part", cible)
            except (OSError, ValueError) as err:
                self._progress.emit(ident, "", -1)
                self._said.emit(f"{lanceur['nom']} n'a pas pu être téléchargé ({err}).", "bad")
                return
            self._progress.emit(ident, "", -1)
            # L'outil de compatibilité prend la suite : analyse, sécurité, Proton, dépendances, raccourcis.
            subprocess.Popen(["exedoctor", "gui", cible], stdin=subprocess.DEVNULL, start_new_session=True)
            self._said.emit(f"Installation de {lanceur['nom']} : suivez la fenêtre de compatibilité.", "info")
        self._thread(job)

    @Slot(str)
    def installWindows(self, ident):
        """Un logiciel Windows du catalogue : sa fiche donne l'installateur officiel et son empreinte ; une fois
        téléchargé et vérifié, l'outil de compatibilité prend la suite."""
        fiche = windows_mod.connu(ident)
        if not fiche or ident in self._prog:
            return

        def job():
            self._progress.emit(ident, "Recherche de l'installateur…", 0)
            try:
                choix = windows_mod.installateur(ident)
                self._progress.emit(ident, "Téléchargement…", 0)
                cible = windows_mod.telecharger(choix, TELECHARGEMENTS,
                                                lambda p: self._progress.emit(ident, "Téléchargement…", p))
                noter_windows(fiche["id"], cible)
            except windows_mod.Refus as refus:
                self._progress.emit(ident, "", -1)
                self._said.emit(f"{fiche['nom']} n'a pas été installé : {refus}", "bad")
                return
            except OSError as erreur:
                self._progress.emit(ident, "", -1)
                self._said.emit(f"{fiche['nom']} n'a pas été installé : {erreur.strerror or erreur}.", "bad")
                return
            self._progress.emit(ident, "", -1)
            subprocess.Popen(["exedoctor", "gui", cible], stdin=subprocess.DEVNULL, start_new_session=True)
            self._said.emit(f"Installation de {fiche['nom']} : suivez la fenêtre de compatibilité.", "info")
        self._thread(job)

    @Slot(str)
    def openLauncher(self, ident):
        lanceur = next((l for l in LANCEURS if l["id"] == ident), None)
        if not lanceur:
            return
        if lanceur.get("systeme") and shutil.which(lanceur["systeme"]):
            subprocess.Popen([lanceur["systeme"]], start_new_session=True, stdin=subprocess.DEVNULL)
        elif lanceur.get("flatpak"):
            self.openFlatpak(lanceur["flatpak"])
        else:
            self.open("programmes")

    # ---- bibliothèque de jeux : tout passe par le lanceur du jeu, démarré en arrière-plan
    def _jeu(self, cle, action):
        jeu = next((j for j in (self._data.get("bibliotheque") or {}).get("jeux", []) if j["cle"] == cle), None)
        if jeu and jeu["source"] == "perso":
            commande, dossier = perso.commande(jeu) if action == "jouer" else ([], "")
            if not commande:
                self._said.emit(f"Le programme de {jeu['nom']} est introuvable ou ne se lance pas : {jeu.get('exe') or 'aucun'}. "
                                "Modifiez sa fiche pour le choisir à nouveau.", "bad")
                return
            try:
                subprocess.Popen(commande, cwd=dossier or None, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError as erreur:
                self._said.emit(f"{jeu['nom']} n'a pas pu démarrer : {erreur.strerror or erreur}.", "bad")
                return
            self._said.emit(f"{jeu['nom']} démarre.", "info")
            return
        commande = jeux.commande(jeu, action) if jeu else []
        if not commande and jeu and jeu["source"] in comptes.LANCEURS and action == "installer":
            # jeu connu par le compte, mais le lanceur n'est pas (ou pas par AetherOS) sur ce PC
            self._said.emit(f"Pour installer ce jeu, ajoutez {jeu['lanceur']} depuis l'onglet Launchers.", "info")
            return
        if not commande:
            self._said.emit("Cette action n'existe pas pour ce jeu.", "bad")
            return
        try:
            subprocess.Popen(commande, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError:
            self._said.emit(f"{jeu['lanceur']} n'a pas pu être démarré. Vérifiez qu'il est installé (onglet Launchers).", "bad")
            return
        nom, lanceur = jeu["nom"], jeu["lanceur"]
        if action == "jouer":
            texte = f"{nom} démarre."
        elif action == "installer" and jeu["source"] == "steam":
            texte = f"{nom} : Steam demande où l'installer, puis le téléchargement s'affiche ici."
        elif action == "installer" and jeu["source"] == "ubisoft" and not str(jeu["id"]).isdigit():
            texte = f"Ubisoft Connect s'ouvre : cherchez-y {nom} pour lancer son téléchargement (son numéro n'est pas connu d'AetherOS)."
        elif action == "installer" and jeu["source"] == "ubisoft":
            texte = f"{nom} : Ubisoft Connect s'ouvre sur son installation."
        elif action == "installer" and jeu["source"] == "eaapp":
            texte = f"{nom} : l'EA App s'ouvre et propose de l'installer."
        elif action == "installer" and jeu["source"] == "battlenet":
            texte = f"{nom} : Battle.net s'ouvre, lancez-y l'installation."
        elif action == "installer":
            texte = f"{nom} ({lanceur}) : Heroic s'ouvre pour l'installer et demande une confirmation."
        else:
            texte = f"{nom} : Steam demande confirmation avant de le retirer."
        self._said.emit(texte, "info")

    @Slot(str, bool)
    def cocherCompte(self, ident, actif):
        """La case d'un lanceur dans la bibliothèque : reprendre ou non les jeux de son compte."""
        try:
            jeux.cocher_compte(ident, actif)
        except OSError as err:
            self._said.emit(f"Le choix n'a pas pu être gardé : {err}", "bad")
            return
        self.refresh("bibliotheque")

    # ---- comptes des lanceurs : connexion dans notre fenêtre, puis les jeux du compte (comptes.py)
    def _occuper(self, ident, oui):
        (self._comptes.add if oui else self._comptes.discard)(ident)
        self.comptesChanged.emit()

    def _on_compte(self, ident, niveau, texte):
        self._occuper(ident, False)
        if texte:
            self._said.emit(texte, niveau)
        self.refresh("bibliotheque")

    def _demander_jeux(self, ident, annoncer):
        """Redemande à l'éditeur les jeux du compte (dans un fil à part) et dit ce qui en sort."""
        nom = comptes.LANCEURS[ident]["nom"]
        try:
            liste = comptes.actualiser(ident)
        except comptes.Expiree:
            self._compte.emit(ident, "info", f"{nom} demande de se reconnecter : cliquez sur « Se reconnecter » dans la bibliothèque.")
        except comptes.Injoignable as err:
            self._compte.emit(ident, "bad" if annoncer else "info",
                              f"{nom} n'a pas répondu ({str(err)[:120]}). La bibliothèque garde la dernière liste connue." if annoncer else "")
        except (OSError, ValueError) as err:
            self._compte.emit(ident, "bad", f"La liste des jeux de {nom} n'a pas pu être gardée : {err}")
        else:
            n = len(liste["jeux"])
            self._compte.emit(ident, "ok", (f"{nom} : {n} jeu{'x' if n > 1 else ''} dans votre compte." if n
                                            else f"{nom} : connecté, mais aucun jeu PC n'a été trouvé dans ce compte.") if annoncer else "")

    def _comptes_a_jour(self):
        """À chaque affichage de la bibliothèque : redemande les listes qui ont plus d'une heure, sans insister
        (un essai par lanceur toutes les dix minutes au plus quand l'éditeur ne répond pas)."""
        for ident in comptes.LANCEURS:
            if ident in self._comptes or time.monotonic() - self._essais_comptes.get(ident, -1e9) < 600:
                continue
            try:
                if not comptes.a_actualiser(ident):
                    continue
            except (OSError, ValueError):
                continue
            self._essais_comptes[ident] = time.monotonic()
            self._occuper(ident, True)
            self._thread(self._demander_jeux, ident, False)

    @Slot(str)
    def connecterCompte(self, ident):
        """« Se connecter » d'un lanceur : ouvre la page de l'éditeur dans notre fenêtre (aetheros_compte.py),
        puis demande les jeux du compte."""
        if ident not in comptes.LANCEURS or ident in self._comptes:
            return
        self._occuper(ident, True)
        nom = comptes.LANCEURS[ident]["nom"]

        def job():
            try:
                code = subprocess.run([sys.executable, os.path.join(HERE, "aetheros_compte.py"), ident],
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            except OSError:
                code = 3
            if code == 0 and comptes.LANCEURS[ident].get("lectures"):
                # la fenêtre a lu elle-même la liste des jeux (Battle.net) : elle est déjà gardée
                n = len((comptes.gardes(ident) or {}).get("jeux", []))
                self._compte.emit(ident, "ok", f"{nom} : {n} jeu{'x' if n > 1 else ''} dans votre compte." if n
                                  else f"{nom} : connecté, mais aucun jeu n'a été trouvé dans ce compte.")
            elif code == 0:
                self._essais_comptes[ident] = time.monotonic()
                self._demander_jeux(ident, True)
            elif code == 1:                 # fenêtre fermée avant la fin : rien à dire
                self._compte.emit(ident, "info", "")
            else:
                self._compte.emit(ident, "bad", f"La fenêtre de connexion à {nom} n'a pas pu s'ouvrir sur ce système.")
        self._thread(job)

    @Slot(str)
    def actualiserCompte(self, ident):
        if ident in comptes.LANCEURS and comptes.LANCEURS[ident].get("lectures"):
            self.connecterCompte(ident)         # sa liste se relit par sa fenêtre, qui se referme toute seule
            return
        if ident in comptes.LANCEURS and ident not in self._comptes:
            self._occuper(ident, True)
            self._essais_comptes[ident] = time.monotonic()
            self._thread(self._demander_jeux, ident, True)

    @Slot(str)
    def deconnecterCompte(self, ident):
        """Oublie la session et la liste gardées : les jeux du compte quittent la bibliothèque, les installés restent."""
        if ident not in comptes.LANCEURS:
            return
        comptes.oublier(ident)
        self._said.emit(f"{comptes.LANCEURS[ident]['nom']} : compte déconnecté d'AetherOS. Le launcher lui-même n'est pas touché.", "info")
        self.refresh("bibliotheque")

    @Property("QVariantList", notify=comptesChanged)
    def comptesOccupes(self):
        """Les lanceurs dont la connexion ou la demande de jeux est en cours."""
        return sorted(self._comptes)

    @Slot(str)
    def jouer(self, cle):
        self._jeu(cle, "jouer")

    @Slot(str)
    def installerJeu(self, cle):
        self._jeu(cle, "installer")

    @Slot(str)
    def desinstallerJeu(self, cle):
        self._jeu(cle, "desinstaller")

    # ---- jeux ajoutés à la main, fiches modifiées (voir perso.py)
    @Property("QVariantMap", notify=candidatsChanged)
    def candidats(self):
        """Les jeux de la boutique qui répondent au nom cherché : {"texte", "etat": cherche|pret|panne, "jeux"}."""
        return self._candidats

    def _on_candidats(self, numero, texte, trouves, panne):
        if numero != self._recherche_jeu:
            return                              # une recherche plus récente est en route
        self._candidats = {"texte": texte, "etat": "panne" if panne else "pret", "jeux": trouves}
        self.candidatsChanged.emit()

    @Slot(str)
    def chercherJeu(self, texte):
        """Cherche ce nom partout où un jeu peut se trouver (boutique Steam, Battle.net, GOG, Wikipédia : voir
        jeux_web.py) : la liste arrive dans `candidats`. Un texte vide efface la liste."""
        texte = texte.strip()[:120]
        self._recherche_jeu += 1
        numero = self._recherche_jeu
        self._candidats = {"texte": texte, "etat": "cherche" if len(texte) >= 2 else "", "jeux": []}
        self.candidatsChanged.emit()
        if len(texte) < 2:
            return

        def job():
            try:
                trouves = jeux_web.candidats(texte)
            except Exception:
                trouves = None
            self._candidats_arrives.emit(numero, texte, trouves or [], trouves is None)
        self._thread(job)

    @Slot(str)
    def apercuWeb(self, ref):
        """La fiche et les images d'un jeu trouvé hors de Steam, pour remplir le formulaire : arrive par
        `apercuWebArrive`. Les images sont téléchargées en attente ; rien n'est gardé avant l'enregistrement."""
        def job():
            try:
                fiche = jeux_web.fiche(ref)
            except Exception:
                fiche = False
            if not fiche:
                self._said.emit("La fiche de ce jeu n'a pas pu être lue. Réessayez dans un instant, ou remplissez-la manuellement.", "bad")
                self.apercuWebArrive.emit(ref, {})
                return
            vues = {}
            for genre, adresse in (fiche.get("images") or {}).items():
                if genre in images.GENRES:
                    try:
                        chemin, _ = images_web.prendre(adresse)
                    except Exception:
                        chemin = ""
                    if chemin:
                        vues[genre] = chemin
            self.apercuWebArrive.emit(ref, dict(fiche, images=vues, trouve=True, source=jeux_web.SOURCES.get(ref.split(":", 1)[0], "")))
        self._thread(job)

    def _on_apercu(self, ident, fiche, panne):
        if panne:
            self._on_said("La boutique n'a pas répondu : la fiche de ce jeu n'a pas pu être lue. Réessayez dans un instant.", "bad")
            self.apercuArrive.emit(ident, {})
            return
        self._apercus[ident] = {c: fiche.get(c, v) for c, v in fiches.VIDE.items()}
        vue = {genre: (images.steam_adresses(ident, genre) or [""])[0] for genre in ("affiche", "banniere", "fond")}
        self.apercuArrive.emit(ident, dict(self._apercus[ident], nom=fiche.get("nom", ""), images=vue, trouve=True))

    @Slot(int)
    def apercuJeu(self, ident):
        """La fiche de ce jeu de la boutique, pour la proposer dans le formulaire : arrive par `apercuArrive`."""
        if ident <= 0:
            return

        def job():
            try:
                fiche = fiches.de_boutique(ident)
            except Exception:
                fiche = False
            self._apercu.emit(ident, fiche or {}, fiche is False)
        self._thread(job)

    @Slot(str)
    def choisirFichier(self, quoi):
        """Ouvre notre fenêtre de choix pour le programme d'un jeu (« exe ») ou une de ses images : la réponse
        arrive par `fichierChoisi`."""
        if quoi == "exe":
            titre, depart = "Le programme du jeu", HOME
            filtres = [("Programmes (Windows et Linux)", ["*.exe", "*.bat", "*.sh", "*.AppImage", "*.x86_64"]), ("Tous les fichiers", ["*"])]
        elif quoi in images.GENRES:
            titre, depart = "Une image pour ce jeu", next((d for d in (os.path.join(HOME, "Images"), os.path.join(HOME, "Pictures")) if os.path.isdir(d)), HOME)
            filtres = [("Images", ["*.png", "*.jpg", "*.jpeg", "*.webp"])]
        else:
            return

        def job():
            self.fichierChoisi.emit(quoi, choisir_fichier(titre, depart, filtres))
        self._thread(job)

    # ---- une image cherchée sur le web, à choisir dans une grille (voir images_web.py)
    @Property("QVariantMap", notify=imagesWebChanged)
    def imagesWeb(self):
        """{"genre", "texte", "etat": cherche|pret|panne, "images": [{image, vignette, page, titre, taille,
        source}], "page", "suite": d'autres images peuvent être demandées}."""
        return self._images_web

    def _on_images_web(self, numero, trouvees, panne, suite):
        if numero != self._recherche_images:
            return                              # une recherche plus récente est en route
        vues = {i["image"] or i["vignette"] for i in self._images_web["images"]} if suite else set()
        neuves = [i for i in trouvees if (i["image"] or i["vignette"]) not in vues]
        self._images_web = dict(self._images_web, etat="panne" if panne and not (suite or neuves) else "pret",
                                images=(self._images_web["images"] if suite else []) + neuves,
                                suite=not panne and len(neuves) >= 10)
        self.imagesWebChanged.emit()

    @Slot(str, str, str, bool)
    def chercherImages(self, genre, texte, nom, suite):
        """Cherche sur le web des images de ce type : `texte` est ce que la personne a écrit, `nom` le nom du jeu
        (pour les images officielles de Steam). `suite` : la page suivante de la même recherche. Un texte vide
        efface la grille."""
        texte = texte.strip()[:160]
        self._recherche_images += 1
        numero = self._recherche_images
        if genre not in images.GENRES or len(texte) < 2:
            self._images_web = {"genre": genre, "texte": texte, "etat": "", "images": [], "page": 0, "suite": False}
            self.imagesWebChanged.emit()
            return
        suite = suite and self._images_web["genre"] == genre and self._images_web["texte"] == texte
        page = self._images_web["page"] + 1 if suite else 1
        self._images_web = {"genre": genre, "texte": texte, "etat": "cherche", "page": page, "suite": False,
                            "images": self._images_web["images"] if suite else []}
        self.imagesWebChanged.emit()

        def job():
            trouvees, panne = [], False
            if page == 1 and nom.strip():
                try:
                    trouvees += images_web.de_steam(nom, genre) or []
                except Exception:
                    pass
            try:
                du_web = images_web.chercher(texte, genre, page)
            except Exception:
                du_web = None
            panne = du_web is None
            self._images_web_arrivees.emit(numero, trouvees + (du_web or []), panne, suite)
        self._thread(job)

    @Slot(str, str, str)
    def prendreImage(self, genre, adresse, vignette):
        """Télécharge l'image désignée dans la grille, ou celle dont l'adresse a été collée : la réponse arrive
        par `imagePrise`. Elle n'est gardée pour le jeu qu'à l'enregistrement de la fiche."""
        adresse = adresse.strip()
        if genre not in images.GENRES:
            return
        if not adresse.startswith("https://"):
            self.imagePrise.emit(genre, "", "Il faut l'adresse d'une image qui commence par https://")
            return

        def job():
            try:
                chemin, reduite = images_web.prendre(adresse, vignette)
            except Exception:
                chemin, reduite = "", False
            if not chemin:
                dire = "Cette image n'a pas pu être prise : le site ne la donne pas, ou ce n'est pas une image (PNG, JPEG ou WebP, 12 Mo au plus)."
            else:
                dire = "Le site d'origine ne donne pas cette image : c'est sa version réduite qui est prise." if reduite else ""
            self.imagePrise.emit(genre, chemin, dire)
        self._thread(job)

    @Slot(str, str, result=str)
    def texteImages(self, nom, genre):
        """Ce qu'on propose de chercher pour ce jeu et ce type d'image."""
        return images_web.texte_pour(nom, genre)

    @Slot(str, result=str)
    def rechercheNavigateur(self, texte):
        """L'adresse de la même recherche d'images, pour l'ouvrir dans le navigateur."""
        return images_web.adresse_navigateur(texte.strip()[:160])

    def _oublier_vue(self, cle):
        """Ce jeu vient de changer : ses images et sa fiche déjà montrées sont à redemander."""
        for marque in [m for m in self._visuels if m.startswith(cle + "|")]:
            del self._visuels[marque]
        self._demandes = {m for m in self._demandes if not m.startswith(cle + "|")}
        self._fiches.pop(cle, None)
        self._trouvees.pop(cle, None)
        self.visuelsChanged.emit()
        self.fichesChanged.emit()

    @Slot(str, "QVariantMap", result=bool)
    def enregistrerJeu(self, cle, valeurs):
        """Enregistre le formulaire d'un jeu. Clé vide : un jeu ajouté à la main (il faut un nom et un programme).
        Sinon : ce que la personne change sur la fiche de ce jeu, quel que soit son lanceur. `valeurs` : nom,
        description, studio, editeur, sortie, genres, steam (jeu de la boutique associé, 0 : aucun), images
        ({type: fichier choisi, ou '' pour rendre l'image trouvée toute seule}), exe, arguments."""
        valeurs = dict(valeurs)
        nouveau = not cle
        jeu = None if nouveau else self._un_jeu(cle)
        if not nouveau and not jeu:
            return False
        if not str(valeurs.get("nom") or "").strip():
            self._on_said("Il faut un nom pour ce jeu.", "bad")
            return False
        # un jeu déjà ajouté peut être modifié même si son disque n'est pas branché ; un nouveau doit exister
        if (nouveau and not os.path.isfile(str(valeurs.get("exe") or ""))) or (jeu and jeu["source"] == "perso" and not str(valeurs.get("exe") or "").strip()):
            self._on_said("Choisissez le programme qui lance ce jeu.", "bad")
            return False
        try:
            if nouveau:
                cle = perso.ajouter(valeurs.get("nom"), valeurs.get("exe"), valeurs.get("arguments") or "")
            try:
                steam = int(valeurs.get("steam") or 0)
            except (TypeError, ValueError):
                steam = 0
            if jeu and jeu["source"] == "steam":
                valeurs.pop("steam", None)      # un jeu de Steam est déjà le sien
                steam = 0
            courant = int((jeu or {}).get("steamChoisi") or 0)
            trouve = self._apercus.get(steam) if steam and steam != courant and steam in self._apercus else self._trouvees.get(cle)
            if perso.regler(cle, valeurs, trouve, (jeu or {}).get("nomLanceur", "")):
                fiches.oublier(cle)             # associé à un autre jeu de la boutique : fiche et images à rechercher
                images.oublier(cle)
        except OSError as erreur:
            self._on_said(f"Ce jeu n'a pas pu être enregistré : {erreur.strerror or erreur}.", "bad")
            return False
        refusees = []
        choix = valeurs.get("images")
        for genre, chemin in (dict(choix) if choix else {}).items():
            if genre not in images.GENRES:
                continue
            if not chemin:
                images.rendre(cle, genre)
            elif not images.choisir(cle, genre, str(chemin)):
                refusees.append(os.path.basename(str(chemin)))
        self._oublier_vue(cle)
        self._a_ouvrir = cle
        self.refresh("bibliotheque")
        nom = str(valeurs.get("nom")).strip()
        if refusees:
            self._on_said(f"{nom} : enregistré, mais {', '.join(refusees)} n'est pas une image lisible (PNG, JPEG ou WebP, 12 Mo au plus).", "bad")
        else:
            self._on_said(f"{nom} est ajouté à votre bibliothèque." if nouveau else f"{nom} : fiche enregistrée.", "ok")
        return True

    @Slot(str)
    def remettreJeu(self, cle):
        """Tout remettre comme trouvé tout seul sur la fiche de ce jeu (texte et images)."""
        jeu = self._un_jeu(cle)
        if not jeu:
            return
        try:
            if perso.remettre(cle):
                fiches.oublier(cle)
        except OSError:
            pass
        self._oublier_vue(cle)
        self._a_ouvrir = cle
        self.refresh("bibliotheque")
        self._on_said(f"{jeu.get('nomLanceur') or jeu['nom']} : fiche réinitialisée.", "ok")

    @Slot(str)
    def retirerJeu(self, cle):
        """Enlève de la bibliothèque un jeu ajouté à la main. Ses fichiers ne sont pas touchés."""
        jeu = self._un_jeu(cle)
        if not jeu or jeu["source"] != "perso":
            return
        try:
            perso.retirer(cle)
            fiches.oublier(cle)
        except OSError as erreur:
            self._on_said(f"{jeu['nom']} n'a pas pu être retiré : {erreur.strerror or erreur}.", "bad")
            return
        self._oublier_vue(cle)
        self.refresh("bibliotheque")
        self._on_said(f"{jeu['nom']} est retiré de la bibliothèque. Ses fichiers n'ont pas été touchés.", "ok")

    # ---- manette forcée, pour les vieux jeux qui ne la voient pas (voir manette.py)
    steamARedemarrer = Signal(str, bool, str)       # clé du jeu, forcer ?, nom du jeu

    def _un_jeu(self, cle):
        return next((j for j in (self._data.get("bibliotheque") or {}).get("jeux", []) if j["cle"] == cle), None)

    @Slot(str, bool)
    def forcerManette(self, cle, actif):
        """Force la manette branchée pour ce jeu, ou retire le réglage. Pour un jeu Steam, Steam doit
        être fermé le temps d'écrire le réglage : on le demande d'abord (steamARedemarrer)."""
        jeu = self._un_jeu(cle)
        if not jeu:
            return
        if actif and not any(m["vraie"] for m in manette.manettes()):
            self._said.emit("Aucune manette branchée : branchez-la, puis réessayez.", "bad")
            return
        if jeu["source"] == "steam" and manette.steam_ouvert():
            self.steamARedemarrer.emit(cle, actif, jeu["nom"])
            return
        self._thread(self._forcer, jeu, actif, False)

    @Slot(str, bool)
    def forcerManetteSteam(self, cle, actif):
        """Après accord : Steam se ferme, le réglage est écrit, Steam revient sans fenêtre."""
        jeu = self._un_jeu(cle)
        if jeu:
            self._thread(self._forcer, jeu, actif, True)

    def _forcer(self, jeu, actif, redemarrer):
        pad = next((m for m in manette.manettes() if m["vraie"]), None) if actif else None
        ident = pad["ident"] if pad else ""
        if actif and not pad:
            self._said.emit("Aucune manette branchée : branchez-la, puis réessayez.", "bad")
            return
        steam = jeux._steam()
        if jeu["source"] == "steam":
            if redemarrer:
                self._said.emit("Steam se ferme, le temps d'écrire le réglage.", "info")
                if not manette.steam_fermer(steam):
                    self._said.emit("Steam ne s'est pas fermé : quittez-le, puis réessayez.", "bad")
                    return
            raison = manette.steam_regler(jeux.steam_racine(), jeu["id"], ident)
            if redemarrer:
                try:
                    subprocess.Popen(steam + ["-silent"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError:
                    pass
            portee = jeu["nom"]
        elif jeu["source"] in jeux.BOUTIQUES:
            raison = manette.heroic_regler(jeux.heroic_racine(), jeu["id"], ident)
            portee = jeu["nom"]
        else:
            prefixe = jeux.prefixe_de(jeu.get("exe", ""))
            raison = manette.prefixe_regler(prefixe, ident) if prefixe else "Ce jeu n'a pas de réglages à nous."
            portee = f"les jeux de {jeu['lanceur']}"
        if raison:
            self._said.emit(raison, "bad")
        elif actif:
            self._said.emit(f"Manette forcée pour {portee} : le jeu ne verra que « {pad['nom']} », comme une manette Xbox.", "ok")
        else:
            self._said.emit(f"Manette : réglage retiré pour {portee}.", "ok")
        self._load("bibliotheque")

    # ---- mes programmes
    def _prefixe_sur(self, chemin):
        real = os.path.realpath(chemin)
        return real if os.path.dirname(real) == os.path.realpath(PREFIXES) else ""

    @Slot(str)
    def launchShortcut(self, desktop):
        subprocess.Popen(["gio", "launch", desktop], start_new_session=True, stdin=subprocess.DEVNULL)

    @Slot(str)
    def reanalyse(self, prefixe):
        prefixe = self._prefixe_sur(prefixe)
        exe = ""
        try:
            with open(os.path.join(prefixe, "exedoctor.json"), encoding="utf-8") as f:
                exe = json.load(f).get("exe", "")
        except (OSError, ValueError):
            pass
        if exe and os.path.isfile(exe):
            subprocess.Popen(["exedoctor", "gui", exe], start_new_session=True, stdin=subprocess.DEVNULL)
        else:
            self._said.emit("Le fichier d'origine de ce programme n'est plus là : réanalyse impossible.", "bad")

    @Slot(str)
    def repair(self, prefixe):
        """Oublie les réglages mémorisés : le prochain lancement repart de la configuration conseillée."""
        prefixe = self._prefixe_sur(prefixe)
        recette = os.path.join(prefixe, "exedoctor.json")
        try:
            with open(recette, encoding="utf-8") as f:
                data = json.load(f)
            data["corrections"] = {}
            with open(recette, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self._said.emit("Réglages réinitialisés : le prochain lancement refera le diagnostic.", "ok")
        except (OSError, ValueError):
            self._said.emit("Ce programme n'a pas de réglages à réparer.", "info")
        self.refresh("programmes")

    @Slot(str, str)
    def setProton(self, prefixe, chemin):
        prefixe = self._prefixe_sur(prefixe)
        recette = os.path.join(prefixe, "exedoctor.json")
        try:
            with open(recette, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        corr = data.get("corrections") or {}
        if chemin:
            corr["proton"] = chemin
        else:
            corr.pop("proton", None)
        data["corrections"] = corr
        with open(recette, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self._said.emit("Version de Proton enregistrée pour ce programme.", "ok")
        self.refresh("programmes")

    @Slot(str)
    def deposer(self, url):
        """Un programme Windows glissé dans la fenêtre : l'outil de compatibilité l'analyse et le lance."""
        chemin = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if not chemin or not os.path.isfile(chemin) or not chemin.lower().endswith((".exe", ".msi")):
            self._said.emit("Seuls les programmes Windows (.exe, .msi) peuvent être déposés ici.", "bad")
            return
        subprocess.Popen(["exedoctor", "gui", chemin], stdin=subprocess.DEVNULL, start_new_session=True)
        self._said.emit("Analyse de " + os.path.basename(chemin) + "…", "info")

    @Slot(str)
    def openFolder(self, chemin):
        subprocess.Popen(["xdg-open", chemin], start_new_session=True, stdin=subprocess.DEVNULL)

    @Slot(str)
    def removeProgram(self, prefixe):
        prefixe = self._prefixe_sur(prefixe)
        if not prefixe:
            return
        for d in glob.glob(os.path.join(HOME, ".local/share/applications/*.desktop")):
            try:
                with open(d, encoding="utf-8", errors="replace") as f:
                    if f"X-AetherOS-Prefix={prefixe}" in f.read():
                        os.remove(d)
            except OSError:
                pass

        def job():          # mettre à la corbeille un dossier de plusieurs Go prend du temps : pas dans le fil de l'interface
            code, _, _ = sh(["gio", "trash", prefixe], 120)
            self._said.emit("Programme placé dans la corbeille." if code == 0 else "Le programme n'a pas pu être retiré.",
                            "ok" if code == 0 else "bad")
            self._programme_retire.emit()
        self._thread(job)


def main():
    # « aetheros-magasin chercher:<texte> » ouvre le Magasin sur une recherche (menu des applications)
    rayon = sys.argv[1] if len(sys.argv) > 1 else ""
    cherche = " ".join(sys.argv[1:])[len("chercher:"):].strip()[:80] if rayon.startswith("chercher:") else ""
    mode_jeux = rayon in ("jeux", "bibliotheque")
    app = QGuiApplication(sys.argv[:1])
    if mode_jeux:                       # une application à part : sa fenêtre, son icône dans la barre
        rayon, prise = "bibliotheque", "aetheros-jeux"
        app.setApplicationName("Jeux")
        app.setDesktopFileName("aetheros-jeux")
        app.setWindowIcon(QIcon.fromTheme("aetheros-jeux", QIcon.fromTheme("applications-games")))
    else:
        prise = SOCKET
        app.setApplicationName("Magasin")
        app.setDesktopFileName("aetheros-magasin")
        app.setWindowIcon(QIcon.fromTheme("aetheros-magasin", QIcon.fromTheme("system-software-install")))

    probe = QLocalSocket()
    probe.connectToServer(prise)
    if probe.waitForConnected(300):
        probe.write((("chercher:" + cherche) if cherche else (rayon or "-")).encode())
        probe.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(prise)
    server = QLocalServer()
    server.listen(prise)
    backend = Backend("applications" if cherche else rayon, mode_jeux)
    backend._recherche = cherche

    def incoming():
        conn = server.nextPendingConnection()
        if conn and conn.waitForReadyRead(500):
            demande = bytes(conn.readAll()).decode("utf-8", "replace")
            if demande.startswith("chercher:"):
                backend.chercher(demande[len("chercher:"):][:80])
            else:
                backend.open(demande)
        backend.raiseRequested.emit()
    server.newConnection.connect(incoming)

    engine = QQmlApplicationEngine()
    engine.addImportPath(COMMUN)
    regler_moteur(engine)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Main.qml")))
    if not engine.rootObjects():
        return 1
    backend.refresh(backend.rayon)
    if not mode_jeux:
        backend.preparer_catalogue()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
