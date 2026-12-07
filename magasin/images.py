"""Les images d'un jeu, cherchées par type : chaque type a son format, et une image qui n'a pas la
bonne forme n'est jamais prise pour un autre type.

    affiche    la jaquette debout de la bibliothèque (2:3, comme 600 × 900)
    banniere   l'image large d'une fiche (comme 460 × 215)
    fond       le grand décor derrière une fiche (comme 1920 × 620)
    logo       le titre dessiné, sur fond transparent (PNG ou WebP)
    icone      le petit carré des raccourcis

Pour un jeu, les sources sont essayées dans l'ordre : ce que son lanceur a déjà sur le disque, les
adresses que son lanceur donne, puis les images de Steam, le jeu y étant retrouvé par son nom quand
il vient d'un autre lanceur. Chaque image est mesurée avant d'être gardée (~/.cache/aetheros/images).

Sans Qt : lecture de fichiers et urllib seulement.
"""
import json
import os
import re
import struct
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "aetheros", "images")
ETAT = os.path.join(CACHE, "etat.json")
STEAM_IMAGES = "https://shared.steamstatic.com/store_item_assets/steam/apps/"
STEAM_ICONES = "https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/"
STEAM_RECHERCHE = "https://store.steampowered.com/api/storesearch/?"
POIDS_MAXI = 12 * 1024 * 1024
OUBLI = 7 * 24 * 3600           # une recherche sans résultat est retentée au bout d'une semaine
AGENT = "AetherOS"

# largeur / hauteur admise, largeur minimale, formats admis (None : tous)
GENRES = {
    "affiche":  {"rapport": (0.60, 0.78), "mini": 200, "formats": None},
    "banniere": {"rapport": (1.60, 2.40), "mini": 300, "formats": None},
    "fond":     {"rapport": (1.50, 3.60), "mini": 1200, "formats": None},
    "logo":     {"rapport": (0.40, 9.00), "mini": 64, "formats": ("png", "webp")},
    "icone":    {"rapport": (0.90, 1.11), "mini": 16, "formats": None},
}
# les noms de ces images chez Steam, pour un identifiant de jeu
STEAM_FICHIERS = {
    "affiche": ["library_600x900.jpg", "library_600x900_2x.jpg"],
    "banniere": ["header.jpg", "capsule_616x353.jpg"],
    "fond": ["library_hero.jpg"],
    "logo": ["logo.png"],
    "icone": [],
}
SUFFIXES = {"jpeg": ".jpg", "png": ".png", "webp": ".webp", "gif": ".gif", "ico": ".ico"}


# ------------------------------------------------------------------ mesurer une image
def dimensions(debut):
    """(format, largeur, hauteur) lus dans les premiers octets d'une image, ou None."""
    try:
        if debut[:8] == b"\x89PNG\r\n\x1a\n" and debut[12:16] == b"IHDR":
            largeur, hauteur = struct.unpack_from(">II", debut, 16)
            return "png", largeur, hauteur
        if debut[:3] == b"GIF":
            largeur, hauteur = struct.unpack_from("<HH", debut, 6)
            return "gif", largeur, hauteur
        if debut[:4] == b"RIFF" and debut[8:12] == b"WEBP":
            bloc = debut[12:16]
            if bloc == b"VP8X":
                return "webp", 1 + int.from_bytes(debut[24:27], "little"), 1 + int.from_bytes(debut[27:30], "little")
            if bloc == b"VP8 ":
                largeur, hauteur = struct.unpack_from("<HH", debut, 26)
                return "webp", largeur & 0x3FFF, hauteur & 0x3FFF
            if bloc == b"VP8L":
                bits = int.from_bytes(debut[21:25], "little")
                return "webp", 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
            return None
        if debut[:4] == b"\0\0\x01\0":          # ICO : la plus grande des images qu'il contient
            (nombre,) = struct.unpack_from("<H", debut, 4)
            tailles = [((debut[6 + 16 * i] or 256), (debut[7 + 16 * i] or 256)) for i in range(min(nombre, 40))
                       if 6 + 16 * i + 2 <= len(debut)]
            return ("ico",) + max(tailles) if tailles else None
        if debut[:2] == b"\xff\xd8":            # JPEG : la taille est dans le bloc « début d'image »
            pos = 2
            while pos + 9 < len(debut):
                if debut[pos] != 0xFF:
                    pos += 1
                    continue
                marque = debut[pos + 1]
                if marque in (0xFF, 0x00) or 0xD0 <= marque <= 0xD9 or marque == 0x01:
                    pos += 1 if marque == 0xFF else 2
                    continue
                (longueur,) = struct.unpack_from(">H", debut, pos + 2)
                if 0xC0 <= marque <= 0xCF and marque not in (0xC4, 0xC8, 0xCC):
                    hauteur, largeur = struct.unpack_from(">HH", debut, pos + 5)
                    return "jpeg", largeur, hauteur
                pos += 2 + longueur
    except (struct.error, IndexError):
        pass
    return None


def convient(genre, mesure):
    """Vrai si une image de ce format et de cette taille peut servir pour ce type."""
    regle = GENRES.get(genre)
    if not regle or not mesure:
        return False
    forme, largeur, hauteur = mesure
    if largeur <= 0 or hauteur <= 0 or largeur < regle["mini"]:
        return False
    if regle["formats"] and forme not in regle["formats"]:
        return False
    return regle["rapport"][0] <= largeur / hauteur <= regle["rapport"][1]


_mesures = {}       # (fichier, taille, date) -> mesure


def mesure_fichier(chemin):
    try:
        s = os.stat(chemin)
        cle = (chemin, s.st_size, s.st_mtime_ns)
        if cle not in _mesures:
            with open(chemin, "rb") as f:
                _mesures[cle] = dimensions(f.read(512 * 1024))
        return _mesures[cle]
    except OSError:
        return None


# ------------------------------------------------------------------ ce qui est gardé
_verrou = threading.Lock()
_etat = {}


def _lire_etat():
    if not _etat:
        try:
            with open(ETAT, encoding="utf-8") as f:
                lu = json.load(f)
        except (OSError, ValueError):
            lu = {}
        _etat.update({"noms": lu.get("noms") if isinstance(lu.get("noms"), dict) else {},
                      "rien": lu.get("rien") if isinstance(lu.get("rien"), dict) else {}})
    return _etat


def _ecrire_etat():
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(ETAT + ".part", "w", encoding="utf-8") as f:
            json.dump(_etat, f)
        os.replace(ETAT + ".part", ETAT)
    except OSError:
        pass


def _dossier(cle):
    return os.path.join(CACHE, re.sub(r"[^\w.\-]", "_", str(cle))[:120])


def gardee(cle, genre):
    """L'image déjà cherchée et gardée pour ce jeu et ce type (adresse file://), ou rien."""
    dossier = _dossier(cle)
    for suffixe in SUFFIXES.values():
        chemin = os.path.join(dossier, genre + suffixe)
        if os.path.isfile(chemin):
            return "file://" + chemin
    return ""


def deja_cherchee(cle, genre):
    """Vrai si la recherche a été faite récemment sans rien trouver (pas la peine de recommencer)."""
    with _verrou:
        quand = _lire_etat()["rien"].get(f"{cle}|{genre}", 0)
    return time.time() - quand < OUBLI


# ------------------------------------------------------------------ les images choisies par la personne
CHOIX = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "aetheros", "jeux", "images")


def _dossier_choix(cle):
    return os.path.join(CHOIX, re.sub(r"[^\w.\-]", "_", str(cle))[:120])


def choisie(cle, genre):
    """L'image que la personne a choisie elle-même pour ce jeu et ce type (adresse file://), ou rien."""
    try:
        noms = sorted(n for n in os.listdir(_dossier_choix(cle)) if n.startswith(genre + "-"))
    except OSError:
        return ""
    return "file://" + os.path.join(_dossier_choix(cle), noms[-1]) if noms else ""


def rendre(cle, genre):
    """Oublie l'image choisie pour ce type : celle qui est trouvée toute seule revient."""
    dossier = _dossier_choix(cle)
    try:
        for nom in os.listdir(dossier):
            if nom.startswith(genre + "-"):
                os.remove(os.path.join(dossier, nom))
    except OSError:
        pass


def choisir(cle, genre, chemin):
    """Prend ce fichier comme image de ce type pour ce jeu (il est copié : l'original peut bouger). Vrai si
    c'est bien une image. Sa forme n'est pas jugée : c'est le choix de la personne."""
    if genre not in GENRES:
        return False
    try:
        if os.path.getsize(chemin) > POIDS_MAXI:
            return False
        with open(chemin, "rb") as f:
            contenu = f.read()
    except OSError:
        return False
    mesure = dimensions(contenu)
    if not mesure or mesure[0] not in SUFFIXES:
        return False
    dossier = _dossier_choix(cle)
    try:
        os.makedirs(dossier, exist_ok=True)
        rendre(cle, genre)
        # un nom neuf à chaque choix : l'affichage ne garde pas l'ancienne image sous le même nom
        cible = os.path.join(dossier, f"{genre}-{int(time.time() * 1000)}{SUFFIXES[mesure[0]]}")
        with open(cible + ".part", "wb") as f:
            f.write(contenu)
        os.replace(cible + ".part", cible)
    except OSError:
        return False
    return True


def oublier(cle, choix=False):
    """Oublie ce qui a été trouvé tout seul pour ce jeu (il vient d'être associé à un autre jeu de la boutique) ;
    avec `choix`, les images choisies par la personne aussi."""
    dossier = _dossier(cle)
    try:
        for nom in os.listdir(dossier):
            os.remove(os.path.join(dossier, nom))
    except OSError:
        pass
    with _verrou:
        rien = _lire_etat()["rien"]
        for marque in [m for m in rien if m.startswith(f"{cle}|")]:
            del rien[marque]
        _ecrire_etat()
    if choix:
        for genre in GENRES:
            rendre(cle, genre)


def _locales(jeu, genre):
    return [s for s in (jeu.get("visuels") or {}).get(genre) or [] if isinstance(s, str) and s.startswith("/")]


def locale(jeu, genre):
    """Sans le réseau : l'image choisie par la personne, sinon l'image gardée, sinon celle que le lanceur a déjà
    sur le disque si elle a la bonne forme."""
    trouvee = choisie(jeu["cle"], genre) or gardee(jeu["cle"], genre)
    if trouvee:
        return trouvee
    for chemin in _locales(jeu, genre):
        if convient(genre, mesure_fichier(chemin)):
            return "file://" + chemin
    return ""


# ------------------------------------------------------------------ retrouver un jeu chez Steam par son nom
_ROMAINS = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}
_EDITIONS = {"edition", "standard", "deluxe", "gold", "ultimate", "complete", "definitive", "digital", "goty",
             "game", "of", "the", "year", "a", "an"}


def mots(nom):
    """Le nom d'un jeu ramené à ses mots : sans accents, sans ®, « II » et « 2 » confondus."""
    texte = unicodedata.normalize("NFKD", str(nom).lower().replace("’", "'"))
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    texte = re.sub(r"[®™©]|\((?:r|tm|c)\)", "", texte)
    texte = re.sub(r"'s\b", "s", texte)
    return [_ROMAINS.get(m, m) for m in re.findall(r"[a-z0-9]+", texte)]


def meme_jeu(nom, autre):
    """Vrai si les deux noms désignent le même jeu (à l'édition près), jamais une suite ni une refonte."""
    a, b = mots(nom), mots(autre)
    if not a or not b:
        return False
    if a == b:
        return True
    return [m for m in a if m not in _EDITIONS] == [m for m in b if m not in _EDITIONS] != []


def _telecharger(adresse, maxi=POIDS_MAXI, delai=15):
    """Le contenu de cette adresse ; None si elle n'existe pas ; False si le réseau n'a pas répondu."""
    if not adresse.startswith("https://"):
        return None
    try:
        demande = urllib.request.Request(adresse, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(demande, timeout=delai) as reponse:
            if reponse.status != 200:
                return None
            contenu = reponse.read(maxi + 1)
        return contenu if 0 < len(contenu) <= maxi else None
    except urllib.error.HTTPError as erreur:
        return None if erreur.code in (403, 404, 410) else False
    except (OSError, ValueError):
        return False


def steam_par_nom(nom, telecharger=None):
    """L'identifiant Steam du jeu qui porte ce nom, 0 s'il n'y est pas, None si Steam n'a pas répondu.
    La réponse est gardée (une semaine quand le jeu n'y est pas)."""
    cle = " ".join(mots(nom))
    if not cle:
        return 0
    with _verrou:
        connu = _lire_etat()["noms"].get(cle)
    if isinstance(connu, dict) and (connu.get("id") or time.time() - connu.get("le", 0) < OUBLI):
        return int(connu.get("id") or 0)
    terme = re.sub(r"[®™©]", "", str(nom)).strip()
    contenu = (telecharger or _telecharger)(STEAM_RECHERCHE + urllib.parse.urlencode({"term": terme, "l": "english", "cc": "FR"}),
                                           2 * 1024 * 1024)
    if not contenu:
        return None                 # pas de réponse : rien n'est retenu, on réessaiera
    trouve = 0
    try:
        for fiche in json.loads(contenu).get("items") or []:
            if isinstance(fiche, dict) and fiche.get("type") == "app" and meme_jeu(nom, fiche.get("name", "")):
                trouve = int(fiche["id"])
                break
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    with _verrou:
        _lire_etat()["noms"][cle] = {"id": trouve, "le": int(time.time())}
        _ecrire_etat()
    return trouve


def steam_candidats(terme, telecharger=None, maxi=6):
    """Les jeux de la boutique Steam qui répondent à ce nom, pour que la personne choisisse le bon :
    [{"id", "nom", "image"}] ; None si la boutique n'a pas répondu."""
    terme = re.sub(r"[®™©]", "", str(terme)).strip()
    if len(terme) < 2:
        return []
    contenu = (telecharger or _telecharger)(STEAM_RECHERCHE + urllib.parse.urlencode({"term": terme, "l": "french", "cc": "FR"}),
                                           2 * 1024 * 1024)
    if not contenu:
        return None
    trouves = []
    try:
        for fiche in json.loads(contenu).get("items") or []:
            if isinstance(fiche, dict) and fiche.get("type") == "app" and fiche.get("name") and int(fiche.get("id") or 0) > 0:
                image = str(fiche.get("tiny_image") or "")
                trouves.append({"id": int(fiche["id"]), "nom": str(fiche["name"])[:120],
                                "image": image if image.startswith("https://") else ""})
    except (ValueError, TypeError, AttributeError):
        return None
    # le nom exact d'abord, puis l'ordre de la boutique
    trouves.sort(key=lambda f: not meme_jeu(terme, f["nom"]))
    return trouves[:maxi]


def steam_adresses(identifiant, genre):
    return [f"{STEAM_IMAGES}{int(identifiant)}/{fichier}" for fichier in STEAM_FICHIERS.get(genre, [])]


# ------------------------------------------------------------------ chercher
def chercher(jeu, genre, telecharger=None):
    """Cherche l'image de ce type pour ce jeu, la garde et rend son adresse (file://), ou rien.
    `jeu` : {"cle", "nom", "visuels": {type: [fichiers ou adresses]}, "steam": identifiant ou rien}."""
    if genre not in GENRES:
        return ""
    trouvee = locale(jeu, genre)
    if trouvee:
        return trouvee
    telecharger = telecharger or _telecharger
    adresses = [s for s in (jeu.get("visuels") or {}).get(genre) or [] if isinstance(s, str) and s.startswith("https://")]
    if jeu.get("steamChoisi"):          # jeu associé à la main à un jeu de la boutique : ses images d'abord
        adresses = steam_adresses(jeu["steamChoisi"], genre) + adresses
    essayees, steam_vu, panne = set(), False, False
    while True:
        for adresse in adresses:
            if adresse in essayees:
                continue
            essayees.add(adresse)
            contenu = telecharger(adresse)
            panne = panne or contenu is False
            mesure = dimensions(contenu) if contenu else None
            if convient(genre, mesure):
                dossier = _dossier(jeu["cle"])
                chemin = os.path.join(dossier, genre + SUFFIXES[mesure[0]])
                try:
                    os.makedirs(dossier, exist_ok=True)
                    with open(chemin + ".part", "wb") as f:
                        f.write(contenu)
                    os.replace(chemin + ".part", chemin)
                except OSError:
                    return ""
                return "file://" + chemin
        if steam_vu:
            break
        # rien chez le lanceur : les images de Steam, le jeu y étant retrouvé par son nom s'il vient d'ailleurs
        steam_vu = True
        identifiant = jeu.get("steam") or steam_par_nom(jeu.get("nom", ""), telecharger)
        panne = panne or identifiant is None
        adresses = steam_adresses(identifiant, genre) if identifiant else []
    if not panne:                   # le réseau a répondu partout : inutile de recommencer avant une semaine
        with _verrou:
            _lire_etat()["rien"][f"{jeu['cle']}|{genre}"] = int(time.time())
            _ecrire_etat()
    return ""
