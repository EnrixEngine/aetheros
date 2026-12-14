"""Éclairage RGB : OpenRGB derrière notre interface (jamais sa fenêtre).

Demande d'Enrix (14 décembre 2026) : « un logiciel de gestion de la RGB pour tout ». OpenRGB sait parler à
presque tous les appareils qui s'éclairent (cartes mères ASUS Aura, claviers, souris, ventilateurs, bandes
de LED : Logitech, Corsair, Razer, SteelSeries, HyperX, NZXT…), sans le logiciel de chaque marque.

Ici : un réglage commun (effet, couleur, luminosité) qui s'applique à tous les appareils, avec des appareils
qu'on peut exclure, retenu dans ~/.config/aetheros/rgb.json et réappliqué à l'ouverture de session
(/usr/libexec/aetheros-rgb --appliquer).

Choix de prudence : rien ne parle au matériel tant que la personne n'a pas cherché ses appareils, et le bus
I2C/SMBus n'est PAS ouvert (le module i2c-dev n'est pas chargé) : l'éclairage de la mémoire vive et de
certaines cartes mères passant par ce bus peut abîmer des appareils si on le règle mal, on ne s'en mêle pas.
Les appareils USB (le contrôleur Aura d'ASUS, claviers, souris…) fonctionnent.

Ce qui n'est PAS vérifié : jamais essayé avec un vrai OpenRGB ni un vrai appareil (la mise en page de
« openrgb --list-devices » est lue avec tolérance, les noms de modes sont cherchés dans la ligne « Modes: »).
"""
import colorsys
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CONFIG = os.path.join(HOME, ".config/aetheros/rgb.json")
CACHE = os.path.join(HOME, ".cache/aetheros/rgb-appareils.json")
PORT = 6742
SERVICE = "aetheros-rgb.service"

# effet → noms de modes d'OpenRGB, du préféré au repli ; « Statique » sert aussi pour éteindre quand « Off » manque
EFFETS = [("statique", "Statique", ["Static", "Direct", "Custom"]),
          ("respiration", "Respiration", ["Breathing", "Pulse", "Pulsing"]),
          ("arc", "Arc-en-ciel", ["Rainbow Wave", "Rainbow", "Spectrum Cycle", "Color Cycle", "Spectrum"]),
          ("eteint", "Éteint", ["Off"])]
PRESETS = [("cyan", "Cyan AetherOS", "00C2FF"), ("rouge", "Rouge", "FF1030"), ("orange", "Orange", "FF7A00"),
           ("jaune", "Jaune", "FFD400"), ("vert", "Vert", "20E060"), ("bleu", "Bleu", "1E50FF"),
           ("violet", "Violet", "9B30FF"), ("rose", "Rose", "FF3CAC"), ("blanc", "Blanc", "FFFFFF"),
           ("perso", "Personnalisée (teinte)", "")]
TYPES = {"motherboard": "Carte mère", "dram": "Mémoire vive", "gpu": "Carte graphique", "cooler": "Refroidissement",
         "ledstrip": "Bande de LED", "keyboard": "Clavier", "mouse": "Souris", "mousemat": "Tapis de souris",
         "headset": "Casque", "headsetstand": "Support de casque", "gamepad": "Manette", "light": "Lumière",
         "speaker": "Enceinte", "virtual": "Virtuel", "storage": "Stockage", "case": "Boîtier", "unknown": "Autre"}
DEFAUT = {"actif": True, "effet": "statique", "couleur": "cyan", "teinte": 190, "luminosite": 100, "exclus": []}


def binaire():
    return shutil.which("openrgb")


def sh(cmd, delai=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=delai)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.SubprocessError):
        return 1, "", ""


# ---- le réglage retenu

def lire_reglage():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            lu = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(lu, dict):
        return None
    r = dict(DEFAUT)
    if lu.get("effet") in [e[0] for e in EFFETS]:
        r["effet"] = lu["effet"]
    if lu.get("couleur") in [p[0] for p in PRESETS]:
        r["couleur"] = lu["couleur"]
    for cle, bas, haut in (("teinte", 0, 359), ("luminosite", 1, 100)):
        try:
            r[cle] = min(max(int(lu.get(cle, r[cle])), bas), haut)
        except (TypeError, ValueError):
            pass
    r["actif"] = lu.get("actif") is not False
    r["exclus"] = [str(x) for x in lu.get("exclus", []) if isinstance(x, str)][:100]
    return r


def ecrire_reglage(r):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        tmp = CONFIG + ".part"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CONFIG)
        return True
    except OSError:
        return False


def hex_de(r):
    """La couleur du réglage, « RRGGBB », à la luminosité voulue (la luminosité est calculée ici : toutes
    les commandes d'OpenRGB ne la prennent pas, et un mode sans option de luminosité l'ignorerait)."""
    if r["couleur"] == "perso":
        rouge, vert, bleu = colorsys.hsv_to_rgb(r["teinte"] / 360, 1, 1)
    else:
        base = next((h for c, _, h in PRESETS if c == r["couleur"]), "00C2FF") or "00C2FF"
        rouge, vert, bleu = (int(base[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = r["luminosite"] / 100
    return "%02X%02X%02X" % (round(rouge * f * 255), round(vert * f * 255), round(bleu * f * 255))


# ---- les appareils

def lire_appareils(texte):
    """Lit la sortie de « openrgb --list-devices » : [{index, nom, type, modes}], avec tolérance.
    `modes` : les noms de modes connus qui apparaissent dans la ligne « Modes: » de l'appareil."""
    tous = []
    for _, _, noms in EFFETS:
        tous += noms
    appareils, courant = [], None
    for ligne in texte.splitlines():
        m = re.match(r"^(\d+):\s+(.+?)\s*$", ligne)
        if m:
            courant = {"index": int(m.group(1)), "nom": m.group(2), "type": "Autre", "modes": []}
            appareils.append(courant)
            continue
        if courant is None:
            continue
        m = re.match(r"^\s*Type:\s*(\S.*?)\s*$", ligne)
        if m:
            courant["type"] = TYPES.get(re.sub(r"[^a-z]", "", m.group(1).lower()), m.group(1))
            continue
        m = re.match(r"^\s*Modes:\s*(.*)$", ligne)
        if m:
            for nom in tous:
                trouve = re.search(r"(?<![A-Za-z])" + re.escape(nom) + r"(?![A-Za-z])", m.group(1), re.I)
                if trouve and nom not in courant["modes"]:
                    courant["modes"].append(trouve.group(0))
    return appareils


def serveur_actif():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=1):
            return True
    except OSError:
        return False


def demarrer_serveur(attente=40):
    """Lance le serveur d'OpenRGB (un service de la session, qui scanne les appareils une seule fois) et attend
    qu'il réponde. Sans le service, on s'en passe : la commande scannera elle-même."""
    if serveur_actif():
        return True
    if sh(["systemctl", "--user", "start", SERVICE], 20)[0] != 0:
        return False
    fin = time.time() + attente
    while time.time() < fin:
        if serveur_actif():
            return True
        time.sleep(1)
    return False


def chercher_appareils():
    """Cherche les appareils (la première fois, OpenRGB scanne le matériel : quelques secondes)."""
    if not binaire():
        return []
    demarrer_serveur()
    code, sortie, _ = sh(["openrgb", "--list-devices"], 90)
    liste = lire_appareils(sortie) if code == 0 else []
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump({"quand": time.time(), "appareils": liste}, f, ensure_ascii=False)
    except OSError:
        pass
    return liste


def appareils_connus():
    """(liste, cherchés ?) d'après la dernière recherche, sans toucher au matériel."""
    try:
        with open(CACHE, encoding="utf-8") as f:
            lu = json.load(f)
        return [a for a in lu["appareils"] if isinstance(a, dict) and "index" in a and "nom" in a], True
    except (OSError, ValueError, KeyError, TypeError):
        return [], False


# ---- appliquer

def mode_pour(appareil, effet):
    """Le nom de mode (tel qu'écrit par OpenRGB) pour cet effet sur cet appareil, ou None."""
    voulus = next(n for c, _, n in EFFETS if c == effet)
    for nom in voulus:
        for a in appareil.get("modes", []):
            if a.lower() == nom.lower():
                return a
    return None


def commande(appareils, r):
    """Les arguments d'une seule commande openrgb pour tous les appareils : [] s'il n'y a rien à faire."""
    args = []
    for a in appareils:
        if a["nom"] in r["exclus"]:
            continue
        effet = r["effet"] if r["actif"] else "eteint"
        mode = mode_pour(a, effet)
        couleur = hex_de(r)
        if effet == "eteint":
            if not mode:
                mode, couleur = mode_pour(a, "statique"), "000000"
            else:
                couleur = ""
        elif effet == "arc":
            couleur = ""
        if not mode:
            mode = mode_pour(a, "statique")          # l'effet n'existe pas sur cet appareil : couleur fixe à la place
            if not mode:
                continue
            couleur = hex_de(r) if effet != "eteint" else "000000"
        args += ["-d", str(a["index"]), "-m", mode] + (["-c", couleur] if couleur else [])
    return args


def appliquer(r, appareils=None):
    """Applique le réglage aux appareils. Rend (réussi, message)."""
    if not binaire():
        return False, "OpenRGB n'est pas installé."
    if appareils is None:
        appareils, cherches = appareils_connus()
        if not cherches:
            appareils = chercher_appareils()
    args = commande(appareils, r)
    if not args:
        return True, ""
    demarrer_serveur()
    code, _, err = sh(["openrgb"] + args, 60)
    if code != 0:
        return False, (err.strip().splitlines() or ["Le réglage n'a pas pu être appliqué."])[-1]
    return True, ""


def changer(cle, valeur):
    """Change un élément du réglage, le retient et l'applique. Rend (réussi, message)."""
    r = lire_reglage() or dict(DEFAUT)
    if cle == "exclure":
        nom, exclu = valeur
        r["exclus"] = [x for x in r["exclus"] if x != nom] + ([nom] if exclu else [])
    elif cle in ("actif",):
        r["actif"] = bool(valeur)
    elif cle == "effet" and valeur in [e[0] for e in EFFETS]:
        r["effet"] = valeur
        r["actif"] = True
    elif cle == "couleur" and valeur in [p[0] for p in PRESETS]:
        r["couleur"] = valeur
    elif cle in ("teinte", "luminosite"):
        r[cle] = min(max(int(valeur), 0 if cle == "teinte" else 1), 359 if cle == "teinte" else 100)
    else:
        return False, ""
    if not ecrire_reglage(r):
        return False, "Le réglage n'a pas pu être enregistré."
    return appliquer(r)


# ---- ce que montrent les Paramètres

def etat():
    """Tout ce qu'il faut à la page, sans toucher au matériel."""
    liste, cherches = appareils_connus()
    r = lire_reglage() or dict(DEFAUT)
    return {"present": bool(binaire()), "cherches": cherches, "serveur": serveur_actif(),
            "actif": r["actif"], "effets": [{"label": t} for _, t, _ in EFFETS],
            "effet": [e[0] for e in EFFETS].index(r["effet"]),
            "presets": [{"label": t} for _, t, _ in PRESETS], "couleur": [p[0] for p in PRESETS].index(r["couleur"]),
            "teinte": r["teinte"], "luminosite": r["luminosite"], "apercu": "#" + hex_de(dict(r, luminosite=100)),
            "appareils": [{"nom": a["nom"], "type": a.get("type", "Autre"), "inclus": a["nom"] not in r["exclus"],
                           "effets": sorted({c for c, _, _ in EFFETS if mode_pour(a, c)})} for a in liste]}


def main(args):
    """--appliquer : à l'ouverture de session, remet le réglage retenu (rien du tout s'il n'y en a pas)."""
    if args[:1] == ["--appliquer"]:
        r = lire_reglage()
        if r is None or not binaire():
            return 0
        os.nice(10)
        liste = chercher_appareils()
        if not liste:
            return 0
        ok, message = appliquer(r, liste)
        if not ok:
            print("éclairage : " + message, file=sys.stderr)
        return 0 if ok else 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
