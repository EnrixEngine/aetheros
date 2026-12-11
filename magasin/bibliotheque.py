"""Bibliothèque de jeux : tous les jeux du compte, quel que soit le lanceur, au même endroit.

Rien n'est demandé à Internet et aucun mot de passe n'est lu : la liste vient des fichiers que les
lanceurs gardent sur le disque une fois qu'on s'y est connecté.

  - Steam : jeux possédés (appcache/appinfo.vdf, recoupé avec les licences de packageinfo.vdf) et
    jeux installés ou en téléchargement (steamapps/appmanifest_*.acf de chaque disque de jeux) ;
  - Heroic : jeux Epic, GOG et Amazon (store_cache/*_library.json) et leur installation ;
  - Ubisoft Connect et EA App installés par l'outil de compatibilité : les jeux installés (registre ou
    dossiers du préfixe). Ce que le compte possède n'est plus lisible sur le disque (cache chiffré) :
    seule exception à la règle ci-dessus, la personne se connecte une fois dans notre fenêtre et la
    liste est demandée à l'éditeur, puis gardée (voir comptes.py). Ce module lit la liste gardée.

Jouer ou installer passe toujours par le lanceur du jeu, démarré en arrière-plan : c'est lui qui
télécharge. Ce module ne dépend pas de Qt.
"""
import datetime
import glob
import json
import mmap
import os
import re
import shutil
import struct
import time

import comptes
import perso

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache/aetheros/jeux-steam.json")
PREFIXES = os.path.join(HOME, ".local/share/exedoctor/prefixes")
STEAM = [".local/share/Steam", ".steam/steam", ".steam/root", ".var/app/com.valvesoftware.Steam/.local/share/Steam",
         ".var/app/com.valvesoftware.Steam/data/Steam"]
HEROIC = [".config/heroic", ".var/app/com.heroicgameslauncher.hgl/config/heroic"]
HEROIC_FLATPAK = "com.heroicgameslauncher.hgl"
IMAGES_STEAM = "https://shared.steamstatic.com/store_item_assets/steam/apps/"
# Ce que Steam installe pour faire tourner les jeux, et qui n'est pas un jeu (quand sa fiche manque)
OUTILS = re.compile(r"^(Proton\b|Steam Linux Runtime|Steamworks Common|SteamVR|Steam Controller Configs)", re.I)


def octets(n):
    """Une taille lisible : 850 Mo, 12,4 Go."""
    for unite, pas in (("To", 1 << 40), ("Go", 1 << 30), ("Mo", 1 << 20)):
        if n >= pas:
            v = n / pas
            return (f"{v:.0f}" if v >= 100 or unite == "Mo" else f"{v:.1f}".replace(".", ",")) + " " + unite
    return "moins de 1 Mo" if n else ""


def _json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


# ------------------------------------------------------------------ fichiers texte de Steam (.vdf, .acf)
_JETON = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*')


def vdf_texte(texte):
    """Un fichier « clé valeur » de Steam, en dictionnaires. Les clés sont mises en minuscules."""
    racine = {}
    pile, cle = [racine], None
    for m in _JETON.finditer(texte):
        if m.group(2) == "{":
            if cle is None:
                continue
            nouveau = pile[-1].setdefault(cle, {})
            if not isinstance(nouveau, dict):
                nouveau = pile[-1][cle] = {}
            pile.append(nouveau)
            cle = None
        elif m.group(2) == "}":
            if len(pile) > 1:
                pile.pop()
            cle = None
        elif m.group(1) is not None:
            mot = re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), m.group(1))
            if cle is None:
                cle = mot.lower()
            else:
                pile[-1][cle] = mot
                cle = None
    return racine


def lire_vdf(chemin):
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            return vdf_texte(f.read())
    except OSError:
        return {}


# ------------------------------------------------------------------ fichiers binaires de Steam (appcache)
_FIXES = {2: 4, 3: 4, 4: 4, 6: 4, 7: 8, 10: 8}      # entier, flottant, pointeur, couleur, 64 bits
_FIN = (8, 11)


def _chaine(buf, pos):
    fin = buf.find(b"\0", pos)
    if fin < 0:
        raise ValueError("chaîne sans fin")
    return buf[pos:fin].decode("utf-8", "replace"), fin + 1


def _cle(buf, pos, table):
    """Le nom d'un champ : écrit sur place, ou numéro dans la table des noms (format de 2024)."""
    if table is None:
        return _chaine(buf, pos)
    (rang,) = struct.unpack_from("<I", buf, pos)
    return (table[rang] if rang < len(table) else ""), pos + 4


def _carte(buf, pos, table, garder=True):
    """Lit un groupe de champs jusqu'à sa marque de fin. Rend (dictionnaire ou None, position suivante)."""
    champs = {} if garder else None
    while True:
        genre = buf[pos]
        pos += 1
        if genre in _FIN:
            return champs, pos
        cle, pos = _cle(buf, pos, table)
        if genre == 0:
            valeur, pos = _carte(buf, pos, table, garder)
        elif genre == 1:
            valeur, pos = _chaine(buf, pos)
        elif genre == 5:                        # chaîne en UTF-16
            fin = pos
            while buf[fin:fin + 2] not in (b"\0\0", b""):
                fin += 2
            valeur, pos = buf[pos:fin].decode("utf-16-le", "replace"), fin + 2
        elif genre in _FIXES:
            taille = _FIXES[genre]
            valeur = int.from_bytes(buf[pos:pos + taille], "little") if genre != 3 else 0
            pos += taille
        else:
            raise ValueError(f"champ de genre inconnu ({genre})")
        if garder:
            champs[cle.lower()] = valeur


def _commun(buf, pos, table):
    """La partie « common » de la fiche d'une application (nom, genre, images), sans lire le reste."""
    if buf[pos] != 0:
        return None
    _racine, pos = _cle(buf, pos + 1, table)
    while True:
        genre = buf[pos]
        pos += 1
        if genre in _FIN:
            return None
        cle, pos = _cle(buf, pos, table)
        if genre == 0:
            if cle.lower() == "common":
                return _carte(buf, pos, table)[0]
            _rien, pos = _carte(buf, pos, table, garder=False)
        elif genre == 1:
            pos = buf.find(b"\0", pos) + 1
            if pos <= 0:
                return None
        elif genre in _FIXES:
            pos += _FIXES[genre]
        else:
            return None


# type d'image -> son champ dans la fiche de Steam (library_assets_full)
_VISUELS_STEAM = {"affiche": "library_capsule", "fond": "library_hero", "logo": "library_logo", "banniere": "library_header"}
_FICHIERS_STEAM = {"affiche": "library_600x900.jpg", "fond": "library_hero.jpg", "logo": "logo.png", "banniere": "header.jpg"}
ICONES_STEAM = "https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/"
FORMAT_FICHES = 3       # change quand les fiches gardées sur le disque changent de forme


def lire_appinfo(chemin):
    """Les jeux décrits par appinfo.vdf (ni outils, ni contenus additionnels, ni démos) :
    {identifiant: {"nom", "image"}}. Lève ValueError ou OSError si le fichier n'est pas compris."""
    jeux = {}
    with open(chemin, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
        magie, _univers = struct.unpack_from("<II", buf, 0)
        if magie not in (0x07564427, 0x07564428, 0x07564429):
            raise ValueError("version de appinfo.vdf inconnue (%#x)" % magie)
        pos, table, fin = 8, None, len(buf)
        if magie == 0x07564429:                 # les noms des champs sont rangés à la fin du fichier
            (fin,) = struct.unpack_from("<q", buf, 8)
            (nombre,) = struct.unpack_from("<I", buf, fin)
            table = buf[fin + 4:].split(b"\0", nombre)[:nombre]
            table = [t.decode("utf-8", "replace") for t in table]
            pos = 16
        entete = 40 if magie == 0x07564427 else 60
        while pos + 8 <= fin:
            ident, taille = struct.unpack_from("<II", buf, pos)
            if ident == 0:
                break
            suivant = pos + 8 + taille
            try:
                commun = _commun(buf, pos + 8 + entete, table)
            except (ValueError, IndexError, struct.error):
                commun = None
            if commun and str(commun.get("type", "")).lower() == "game" and commun.get("name"):
                images = commun.get("library_assets_full") or {}
                visuels = {}
                for genre, champ in _VISUELS_STEAM.items():
                    image = images.get(champ) if isinstance(images, dict) else None
                    for etape in ("image", "english"):
                        image = image.get(etape) if isinstance(image, dict) else None
                    if isinstance(image, str) and image:
                        visuels[genre] = image
                jeux[ident] = {"nom": str(commun["name"]), "image": visuels.get("affiche", ""), "visuels": visuels,
                               "icones": [str(commun[c]) + suffixe for c, suffixe in (("clienticon", ".ico"), ("icon", ".jpg"))
                                          if isinstance(commun.get(c), str) and re.fullmatch(r"[0-9a-f]{20,64}", commun[c])]}
            pos = suivant
    return jeux


def lire_licences(chemin):
    """Les identifiants des applications couvertes par les licences du compte (packageinfo.vdf).
    Lève ValueError ou OSError si le fichier n'est pas compris."""
    possede, maintenant = set(), time.time()
    if os.path.getsize(chemin) > 64 * 1024 * 1024:     # un vrai fichier fait quelques Mo
        raise ValueError("packageinfo.vdf anormalement gros")
    with open(chemin, "rb") as f:
        buf = f.read()
    (magie,) = struct.unpack_from("<I", buf, 0)
    if magie not in (0x06565527, 0x06565528):
        raise ValueError("version de packageinfo.vdf inconnue (%#x)" % magie)
    pos = 8
    while pos + 4 <= len(buf):
        (paquet,) = struct.unpack_from("<I", buf, pos)
        if paquet == 0xFFFFFFFF:
            break
        pos += 28 + (8 if magie == 0x06565528 else 0)
        fiche, pos = _carte(buf, pos, None)
        if paquet == 0:                         # le paquet commun à tous les comptes : outils et serveurs
            continue
        for contenu in fiche.values():
            if not isinstance(contenu, dict) or not _licence_tenue(contenu, maintenant):
                continue
            apps = contenu.get("appids")
            if isinstance(apps, dict):
                possede.update(v for v in apps.values() if isinstance(v, int))
    return possede


def _licence_tenue(paquet, maintenant):
    """Steam garde dans ce fichier des paquets qui ne donnent plus droit au jeu : week-ends gratuits
    terminés, essais et démos désactivés, licences à durée limitée échues. Les installer répond
    « pas de licence » (vu chez Enrix) : ils ne comptent pas."""
    plus = paquet.get("extended")
    plus = plus if isinstance(plus, dict) else {}

    def vrai(cle):
        return str(plus.get(cle, "0")).strip() not in ("", "0")
    if vrai("freeweekend") or vrai("deactivated_demo") or vrai("alwayscountsasunowned"):
        return False
    try:
        fin = int(plus.get("expirytime") or 0)
    except (TypeError, ValueError):
        fin = 0
    if 0 < fin < maintenant:
        return False
    return paquet.get("status", 0) in (0, "0")


# ------------------------------------------------------------------ Steam
def steam_racine():
    """Le dossier de Steam de ce compte, ou ''."""
    for relatif in STEAM:
        chemin = os.path.realpath(os.path.join(HOME, relatif))
        if os.path.isdir(os.path.join(chemin, "steamapps")) or os.path.isdir(os.path.join(chemin, "appcache")):
            return chemin
    return ""


def steam_disques(racine):
    """Les dossiers de jeux de Steam (un par disque), celui de Steam en premier."""
    dossiers = [racine]
    for fichier in ("steamapps/libraryfolders.vdf", "config/libraryfolders.vdf"):
        table = lire_vdf(os.path.join(racine, fichier)).get("libraryfolders") or {}
        for cle, valeur in table.items():
            if cle.isdigit():
                chemin = valeur.get("path", "") if isinstance(valeur, dict) else valeur
                if chemin and os.path.isdir(chemin):
                    dossiers.append(os.path.realpath(chemin))
    return list(dict.fromkeys(dossiers))


def steam_installes(racine):
    """Les jeux présents sur le disque : {identifiant: fiche}. Un jeu en cours de téléchargement y est aussi."""
    trouves = {}
    for disque in steam_disques(racine):
        for manifeste in glob.glob(os.path.join(disque, "steamapps", "appmanifest_*.acf")):
            etat = lire_vdf(manifeste).get("appstate") or {}
            try:
                ident, drapeaux = int(etat.get("appid", "")), int(etat.get("stateflags", "0"))
            except ValueError:
                continue
            nombre = lambda cle: int(etat.get(cle, "0")) if str(etat.get(cle, "0")).isdigit() else 0  # noqa: E731
            a_telecharger, telecharge = nombre("bytestodownload"), nombre("bytesdownloaded")
            pret = bool(drapeaux & 4)           # 4 : entièrement installé (une mise à jour peut rester à faire)
            trouves[ident] = {
                "nom": etat.get("name", ""), "pret": pret,
                "part": 1.0 if pret else (min(1.0, telecharge / a_telecharger) if a_telecharger else -1.0),
                "taille": nombre("sizeondisk"), "joue": nombre("lastplayed"),
                "dossier": os.path.join(disque, "steamapps", "common", etat.get("installdir", ""))}
    return trouves


def _signature(*chemins):
    marque = []
    for chemin in chemins:
        try:
            s = os.stat(chemin)
            marque.append([s.st_size, s.st_mtime_ns])
        except OSError:
            marque.append([0, 0])
    return marque


_fiches = {}        # dossier de Steam -> (signature, jeux connus, licences)


def steam_fiches(racine):
    """Ce que Steam sait des jeux sur ce PC : ({identifiant: {"nom", "image"}}, licences du compte).
    Les licences valent None quand elles n'ont pas pu être lues. Gardé en mémoire et sur le disque
    tant que les fichiers de Steam ne changent pas (les lire prend une à deux secondes pour un gros compte)."""
    appinfo = os.path.join(racine, "appcache", "appinfo.vdf")
    paquets = os.path.join(racine, "appcache", "packageinfo.vdf")
    signature = _signature(appinfo, paquets)
    if racine in _fiches and _fiches[racine][0] == signature:
        return _fiches[racine][1], _fiches[racine][2]
    garde = _json(CACHE, {})
    if garde.get("racine") == racine and garde.get("signature") == signature and garde.get("format") == FORMAT_FICHES:
        fiches = {int(k): v for k, v in (garde.get("jeux") or {}).items()}
        licences = set(garde["licences"]) if isinstance(garde.get("licences"), list) else None
        _fiches[racine] = (signature, fiches, licences)
        return fiches, licences
    try:
        licences = lire_licences(paquets) or None
    except (OSError, ValueError, IndexError, struct.error):
        licences = None
    try:
        fiches = lire_appinfo(appinfo)
    except (OSError, ValueError, IndexError, struct.error):
        fiches = {}
    _fiches[racine] = (signature, fiches, licences)
    if fiches:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            with open(CACHE + ".part", "w", encoding="utf-8") as f:
                json.dump({"racine": racine, "signature": signature, "format": FORMAT_FICHES, "jeux": fiches,
                           "licences": sorted(licences) if licences else None}, f)
            os.replace(CACHE + ".part", CACHE)
        except OSError:
            pass
    return fiches, licences


def steam_montres(racine):
    """Identifiants que Steam montre dans sa bibliothèque, d'après ce qu'il garde pour l'afficher :
    les images de la bibliothèque et les réglages par jeu des comptes de ce PC."""
    montres = set()
    for chemin in glob.glob(os.path.join(racine, "appcache", "librarycache", "*")):
        debut = re.match(r"\d+", os.path.basename(chemin))
        if debut:
            montres.add(int(debut.group(0)))
    for config in glob.glob(os.path.join(racine, "userdata", "*", "config", "localconfig.vdf")):
        apps = lire_vdf(config).get("userlocalconfigstore") or {}
        for etape in ("software", "valve", "steam", "apps"):
            apps = apps.get(etape) if isinstance(apps, dict) else None
        montres.update(int(k) for k in (apps or {}) if k.isdigit())
    return montres


def steam_temps(racine):
    """Temps de jeu et dernière partie, d'après le compte Steam qui a servi en dernier sur ce PC :
    {identifiant: (minutes jouées, date de la dernière partie)}."""
    comptes = sorted(glob.glob(os.path.join(racine, "userdata", "*", "config", "localconfig.vdf")),
                     key=lambda f: os.path.getmtime(f) if os.path.exists(f) else 0, reverse=True)
    temps = {}
    for config in comptes[:1]:
        apps = lire_vdf(config).get("userlocalconfigstore") or {}
        for etape in ("software", "valve", "steam", "apps"):
            apps = apps.get(etape) if isinstance(apps, dict) else None
        for ident, fiche in (apps or {}).items():
            if ident.isdigit() and isinstance(fiche, dict):
                nombre = lambda cle: int(fiche[cle]) if str(fiche.get(cle, "")).isdigit() else 0  # noqa: E731
                temps[int(ident)] = (nombre("playtime"), nombre("lastplayed"))
    return temps


def steam_image(racine, ident, chemin_image=""):
    """La jaquette (format affiche) : celle que Steam a déjà sur le disque, sinon son adresse chez Steam."""
    cache = os.path.join(racine, "appcache", "librarycache")
    candidats = [os.path.join(cache, str(ident), "library_600x900.jpg"),
                 os.path.join(cache, f"{ident}_library_600x900.jpg")]
    if chemin_image:
        candidats += [os.path.join(cache, str(ident), chemin_image),
                      os.path.join(cache, str(ident), os.path.basename(chemin_image))]
    for fichier in candidats:
        if os.path.isfile(fichier):
            return "file://" + fichier
    autres = glob.glob(os.path.join(cache, str(ident), "*", "library_600x900.jpg"))
    if autres:
        return "file://" + autres[0]
    return IMAGES_STEAM + f"{ident}/" + (chemin_image or "library_600x900.jpg")


def steam_visuels(racine, ident, fiche=None):
    """Où trouver chaque type d'image d'un jeu Steam : d'abord ce que Steam a déjà sur le disque, puis ses adresses."""
    fiche = fiche or {}
    cache = os.path.join(racine, "appcache", "librarycache")
    visuels = {}
    for genre, fichier in _FICHIERS_STEAM.items():
        chemin = (fiche.get("visuels") or {}).get(genre, "")
        sources = [os.path.join(cache, str(ident), fichier), os.path.join(cache, f"{ident}_{fichier}")]
        if chemin:
            sources += [os.path.join(cache, str(ident), chemin), os.path.join(cache, str(ident), os.path.basename(chemin))]
        sources += glob.glob(os.path.join(cache, str(ident), "*", fichier))
        sources = [f for f in sources if os.path.isfile(f)]
        if chemin:
            sources.append(IMAGES_STEAM + f"{ident}/{chemin}")
        visuels[genre] = sources + [IMAGES_STEAM + f"{ident}/{fichier}"]
    icones = []
    for nom in fiche.get("icones") or []:
        icones += [f for f in (os.path.join(racine, "steam", "games", nom), os.path.join(cache, str(ident), nom))
                   if os.path.isfile(f)]
    icones += [f for f in (os.path.join(cache, f"{ident}_icon.jpg"),) if os.path.isfile(f)]
    visuels["icone"] = icones + [ICONES_STEAM + f"{ident}/{nom}" for nom in fiche.get("icones") or []]
    return visuels


def steam_jeux():
    """Rend (jeux, état de la source)."""
    racine = steam_racine()
    if not racine:
        return [], {"id": "steam", "nom": "Steam", "etat": "absent", "nombre": 0}
    installes = steam_installes(racine)
    connus, licences = steam_fiches(racine)
    if licences:
        possedes = {i for i in connus if i in licences}
    else:       # licences illisibles : les jeux que Steam montre dans sa bibliothèque, sinon tous ceux qu'il connaît
        possedes = (steam_montres(racine) & set(connus)) or set(connus)
    try:
        temps = steam_temps(racine)
    except (OSError, ValueError):
        temps = {}
    jeux = []
    for ident in sorted(possedes | set(installes)):
        fiche, sur_disque = connus.get(ident), installes.get(ident)
        nom = (fiche or {}).get("nom") or (sur_disque or {}).get("nom") or ""
        if not nom:
            continue
        if not fiche and (connus or OUTILS.search(nom)):
            continue        # ce que Steam installe pour faire tourner les jeux (Proton, bibliothèques)
        jeu = {"cle": f"steam:{ident}", "source": "steam", "lanceur": "Steam", "id": str(ident), "nom": nom,
               "image": steam_image(racine, ident, (fiche or {}).get("image", "")),
               "visuels": steam_visuels(racine, ident, fiche), "steam": ident,
               "etat": "a_installer", "part": 0.0, "taille": "", "joue": temps.get(ident, (0, 0))[1],
               "minutes": temps.get(ident, (0, 0))[0], "dossier": ""}
        if sur_disque:
            jeu.update(etat="installe" if sur_disque["pret"] else "telechargement", part=sur_disque["part"],
                       taille=octets(sur_disque["taille"]), joue=max(jeu["joue"], sur_disque["joue"]),
                       dossier=sur_disque["dossier"])
        jeux.append(jeu)
    etat = "pret" if connus else ("installes" if jeux else "deconnecte")
    return jeux, {"id": "steam", "nom": "Steam", "etat": etat, "nombre": len(jeux), "sur": bool(licences)}


# ------------------------------------------------------------------ Heroic (Epic, GOG, Amazon)
BOUTIQUES = {"legendary": "Epic Games", "gog": "GOG", "nile": "Amazon"}


def heroic_racine():
    for relatif in HEROIC:
        chemin = os.path.join(HOME, relatif)
        if os.path.isdir(chemin):
            return chemin
    return ""


def _taille_heroic(texte):
    """Heroic écrit « 45.2 GiB » : la même taille, à notre façon."""
    m = re.match(r"\s*([\d.]+)\s*([KMGT])i?B", str(texte or ""))
    return octets(int(float(m.group(1)) * (1 << {"K": 10, "M": 20, "G": 30, "T": 40}[m.group(2)]))) if m else ""


_VISUELS_HEROIC = {"affiche": ("art_square",), "banniere": ("art_cover",), "fond": ("art_background", "art_cover"),
                   "logo": ("art_logo",), "icone": ("art_icon",)}


def _temps_heroic(fiche):
    """Ce que Heroic a compté pour un jeu : minutes jouées et date de la dernière partie."""
    if not isinstance(fiche, dict):
        return {"minutes": 0, "joue": 0}
    minutes = fiche.get("totalPlayed")
    try:
        joue = int(datetime.datetime.fromisoformat(str(fiche.get("lastPlayed", "")).replace("Z", "+00:00")).timestamp())
    except ValueError:
        joue = 0
    return {"minutes": int(minutes) if isinstance(minutes, (int, float)) and 0 <= minutes < 10 ** 7 else 0, "joue": max(0, joue)}


def _fiche_heroic(f):
    """Ce que la boutique dit du jeu dans la liste gardée par Heroic : description, studio, genres."""
    plus = f.get("extra") if isinstance(f.get("extra"), dict) else {}
    apropos = plus.get("about") if isinstance(plus.get("about"), dict) else {}
    texte = next((str(apropos[c]) for c in ("shortDescription", "description") if isinstance(apropos.get(c), str) and apropos[c].strip()), "")
    genres = [str(g) for g in plus.get("genres") or [] if isinstance(g, str)] if isinstance(plus.get("genres"), list) else []
    return {"description": texte, "studio": str(f.get("developer") or ""), "genres": genres[:4]}


def heroic_jeux():
    """Rend (jeux, états des trois boutiques)."""
    racine = heroic_racine()
    if not racine:
        return [], [{"id": "heroic", "nom": "Heroic (Epic, GOG, Amazon)", "etat": "absent", "nombre": 0}]
    installes = {
        "legendary": set(_json(os.path.join(racine, "legendaryConfig", "legendary", "installed.json"), {}) or {}),
        "gog": {str(j.get("appName")) for j in (_json(os.path.join(racine, "gog_store", "installed.json"), {})
                                                 .get("installed") or []) if isinstance(j, dict)},
        "nile": {str(j.get("id")) for j in (_json(os.path.join(racine, "nile_config", "nile", "installed.json"), [])
                                            or []) if isinstance(j, dict)},
    }
    fichiers = {"legendary": ("store_cache/legendary_library.json", "library"),
                "gog": ("store_cache/gog_library.json", "games"),
                "nile": ("store_cache/nile_library.json", "library")}
    temps = _json(os.path.join(racine, "store", "timestamp.json"), {})      # {jeu: {"lastPlayed", "totalPlayed" (minutes)}}
    jeux, sources = [], []
    for boutique, (fichier, cle) in fichiers.items():
        fiches = _json(os.path.join(racine, fichier), {}).get(cle)
        if not isinstance(fiches, list):
            sources.append({"id": boutique, "nom": BOUTIQUES[boutique], "etat": "deconnecte", "nombre": 0})
            continue
        nombre = 0
        for f in fiches:
            if not isinstance(f, dict) or not f.get("app_name") or not f.get("title"):
                continue
            if f.get("install", {}).get("is_dlc") or f.get("is_dlc"):
                continue
            ident = str(f["app_name"])
            pose = f.get("install") if isinstance(f.get("install"), dict) else {}
            present = ident in installes[boutique] or bool(f.get("is_installed"))
            # chaque image de Heroic est proposée pour son type ; elle n'est gardée que si elle en a la forme
            visuels = {genre: [str(f[c]) for c in champs if str(f.get(c) or "").startswith("https://")]
                       for genre, champs in _VISUELS_HEROIC.items()}
            jeux.append({"cle": f"{boutique}:{ident}", "source": boutique, "lanceur": BOUTIQUES[boutique], "id": ident,
                         "nom": str(f["title"]), "image": (visuels["affiche"] or [""])[0], "visuels": visuels,
                         "etat": "installe" if present else "a_installer", "part": 1.0 if present else 0.0,
                         "taille": _taille_heroic(pose.get("install_size")) if present else "",
                         "dossier": str(pose.get("install_path") or "") if present else "",
                         **_temps_heroic(temps.get(ident)), **_fiche_heroic(f)})
            nombre += 1
        sources.append({"id": boutique, "nom": BOUTIQUES[boutique], "etat": "pret", "nombre": nombre})
    return jeux, sources


# ------------------------------------------------------------------ Ubisoft Connect (programme Windows)
_UBISOFT = re.compile(r'^\[Software\\\\(?:Wow6432Node\\\\)?Ubisoft\\\\Launcher\\\\Installs\\\\(\d+)\][^\n]*\n((?:[^\[\n][^\n]*\n)*)',
                      re.M | re.I)


def _dans_prefixe(prefixe, chemin_windows):
    """Le dossier réel d'un chemin « C:/… » du préfixe, sans tenir compte de la casse ; '' s'il n'y est pas."""
    morceaux = [m for m in re.split(r"[\\/]+", chemin_windows) if m]
    if not morceaux or morceaux[0].lower() != "c:":
        return ""
    courant = os.path.join(prefixe, "drive_c")
    for morceau in morceaux[1:]:
        try:
            noms = os.listdir(courant)
        except OSError:
            return ""
        vrai = morceau if morceau in noms else next((n for n in noms if n.lower() == morceau.lower()), None)
        if vrai is None:
            return ""
        courant = os.path.join(courant, vrai)
    return courant


def prefixe_de(chemin):
    """Le préfixe de l'outil de compatibilité qui contient ce fichier, ou ''."""
    racine = os.path.realpath(PREFIXES)
    reel = os.path.realpath(chemin) if chemin else ""
    return os.path.join(racine, reel[len(racine) + 1:].split(os.sep)[0]) if reel.startswith(racine + os.sep) else ""


def _varint(buf, pos):
    valeur = decalage = 0
    while True:
        octet = buf[pos]
        pos += 1
        valeur |= (octet & 0x7F) << decalage
        if not octet & 0x80:
            return valeur, pos
        decalage += 7
        if decalage > 63:
            raise ValueError("nombre trop long")


def _champs(buf):
    """Les champs d'un message protobuf : (numéro, valeur), la valeur étant un entier ou des octets."""
    pos = 0
    while pos < len(buf):
        cle, pos = _varint(buf, pos)
        numero, genre = cle >> 3, cle & 7
        if genre == 0:
            valeur, pos = _varint(buf, pos)
        elif genre == 2:
            taille, pos = _varint(buf, pos)
            if pos + taille > len(buf):
                raise ValueError("champ coupé")
            valeur, pos = buf[pos:pos + taille], pos + taille
        elif genre in (1, 5):
            valeur, pos = None, pos + (8 if genre == 1 else 4)
        else:
            raise ValueError("champ inconnu")
        yield numero, valeur


UBISOFT_IMAGES = "https://ubistatic3-a.akamaihd.net/orbit/uplay_launcher_3_0/assets/"


def _fiche_ubisoft(texte):
    """Ce qu'une fiche d'Ubisoft Connect (du YAML) dit d'un produit : {"nom", "image"}, ou None si ce n'est pas un
    jeu à montrer (contenu additionnel, jeu d'une autre boutique, fiche sans nom)."""
    racine = re.search(r"^root:[ \t]*\r?\n((?:[ \t]+[^\n]*\n?|\r?\n)*)", texte, re.M)
    if not racine:
        return None
    racine = racine.group(1)
    retrait = re.match(r"[ \t]+", racine)
    if not retrait:
        return None
    retrait = re.escape(retrait.group(0))

    def champ(nom):
        trouve = re.search(rf"^{retrait}{nom}:[ \t]*(.*?)[ \t]*\r?$", racine, re.M)
        return trouve.group(1).strip().strip("\"'") if trouve else None
    if champ("start_game") is None or champ("third_party_platform") is not None:
        return None
    if (champ("is_ulc") or "").lower() in ("yes", "true", "1"):
        return None

    def traduit(valeur):            # « l1 », « l2 »… renvoient au texte rangé plus bas dans la fiche
        if valeur and re.fullmatch(r"\w{1,12}", valeur):
            trouve = re.search(rf"^localizations:[ \t]*\r?\n(?:[ \t]+[^\n]*\n)*?[ \t]+{re.escape(valeur)}:[ \t]*(.*?)[ \t]*\r?$", texte, re.M)
            if trouve:
                return trouve.group(1).strip().strip("\"'")
        return valeur
    nom = traduit(champ("name"))
    if not nom or re.fullmatch(r"l\d+", nom):
        return None
    image = traduit(champ("thumb_image")) or ""
    return {"nom": nom[:200], "image": UBISOFT_IMAGES + image if re.fullmatch(r"[\w.\-]{4,120}", image) else ""}


def ubisoft_catalogue(chemin):
    """Les jeux du compte, d'après ce qu'Ubisoft Connect garde sur le disque (cache/configuration/configurations) :
    {identifiant: {"nom", "image"}}. Rien si le fichier manque ou n'a pas la forme attendue."""
    try:
        if os.path.getsize(chemin) > 96 * 1024 * 1024:
            return {}
        with open(chemin, "rb") as f:
            contenu = f.read()
    except OSError:
        return {}
    jeux = {}
    try:
        for numero, produit in _champs(contenu):
            if numero != 1 or not isinstance(produit, bytes):
                continue
            ident, texte = 0, ""
            try:
                for n, valeur in _champs(produit):
                    if n == 1 and isinstance(valeur, int):
                        ident = valeur
                    elif n == 3 and isinstance(valeur, bytes):
                        texte = valeur.decode("utf-8", "replace")
            except (ValueError, IndexError):
                continue
            fiche = _fiche_ubisoft(texte) if ident and texte else None
            if fiche:
                jeux[str(ident)] = fiche
    except (ValueError, IndexError):
        pass                            # fichier coupé ou d'une autre forme : ce qui a été lu avant reste bon
    return jeux


def prefixes_windows():
    """Les préfixes Windows de ce compte, d'où qu'ils viennent : [(dossier, origine)]. L'origine vaut
    « exedoctor » (programme installé par AetherOS), « steam:<numéro du jeu> », « heroic », « lutris »,
    « bottles » ou « wine ». Un lanceur Windows peut se trouver dans n'importe lequel : Ubisoft Connect
    arrive par exemple avec un jeu Ubisoft acheté sur Steam."""
    trouves = [(p, "exedoctor") for p in sorted(glob.glob(os.path.join(PREFIXES, "*")))]
    racine = steam_racine()
    for disque in (steam_disques(racine) if racine else []):
        for p in sorted(glob.glob(os.path.join(disque, "steamapps", "compatdata", "*", "pfx"))):
            trouves.append((p, "steam:" + os.path.basename(os.path.dirname(p))))
    for motif, origine in (("Games/Heroic/Prefixes/*", "heroic"), ("Games/Heroic/Prefixes/default/*", "heroic"),
                           ("Games/*", "lutris"), (".var/app/com.usebottles.bottles/data/bottles/bottles/*", "bottles"),
                           (".local/share/bottles/bottles/*", "bottles"), (".wine", "wine")):
        trouves += [(p, origine) for p in sorted(glob.glob(os.path.join(HOME, motif)))]
    vus, gardes = set(), []
    for p, origine in trouves:
        reel = os.path.realpath(p)
        if reel not in vus and os.path.isdir(os.path.join(p, "drive_c")):
            vus.add(reel)
            gardes.append((p, origine))
    return gardes


def ubisoft_caches(prefixe, lanceur):
    """Les fichiers où Ubisoft Connect garde les fiches des jeux du compte, du plus récent au plus ancien.
    Il les rangeait à côté de son programme (cache/configuration/configurations) ; sur le PC d'Enrix, en
    décembre 2026, ils sont dans le dossier du compte Windows du préfixe, sous un autre nom :
    users/steamuser/AppData/Local/Ubisoft Game Launcher/cache/configuration/configurations.vdat."""
    dossiers = [os.path.join(os.path.dirname(lanceur), "cache", "configuration")]
    dossiers += glob.glob(os.path.join(prefixe, "drive_c", "users", "*", "AppData", "Local", "Ubisoft Game Launcher",
                                       "cache", "configuration"))
    fichiers = [os.path.join(d, nom) for d in dossiers for nom in ("configurations.vdat", "configurations")]
    fichiers = [f for f in fichiers if os.path.isfile(f)]
    return sorted(fichiers, key=os.path.getmtime, reverse=True)


def ubisoft_lanceurs():
    """Où Ubisoft Connect est installé : [(préfixe, origine, son programme)], celui d'AetherOS en premier."""
    trouves = []
    for prefixe, origine in prefixes_windows():
        lanceur = next((p for dossier in ("Program Files (x86)", "Program Files")
                        for nom in ("UbisoftConnect.exe", "upc.exe")
                        for p in [_dans_prefixe(prefixe, f"C:/{dossier}/Ubisoft/Ubisoft Game Launcher/{nom}")]
                        if p and os.path.isfile(p)), "")
        if lanceur:
            trouves.append((prefixe, origine, lanceur))
    return trouves


def ubisoft_jeux():
    """Les jeux d'Ubisoft Connect : ceux du compte, que le lanceur garde dans son cache une fois connecté, où
    qu'il soit installé (par AetherOS, ou venu avec un jeu de Steam, Heroic, Lutris, Bottles) ; et ceux qui sont
    installés, quand il tourne par l'outil de compatibilité (registre du préfixe). Seul le lanceur d'AetherOS
    sait lancer et installer : « exe » reste vide tant qu'il n'est pas là."""
    jeux, compte = [], False
    lanceurs = ubisoft_lanceurs()
    le_notre = next((l for _, origine, l in lanceurs if origine == "exedoctor"), "")
    for prefixe, origine, lanceur in lanceurs:
        if origine == "exedoctor":
            try:
                with open(os.path.join(prefixe, "system.reg"), encoding="utf-8", errors="replace") as f:
                    registre = f.read()
            except OSError:
                registre = ""
            for m in _UBISOFT.finditer(registre):
                dossier = re.search(r'^"InstallDir"="(.*)"\s*$', m.group(2), re.M | re.I)
                if not dossier or any(j["id"] == m.group(1) for j in jeux):
                    continue
                chemin = dossier.group(1).replace("\\\\", "\\").rstrip("\\/")
                reel = _dans_prefixe(prefixe, chemin)
                if not reel or not os.path.isdir(reel):
                    continue
                jeux.append({"cle": f"ubisoft:{m.group(1)}", "source": "ubisoft", "lanceur": "Ubisoft Connect",
                             "id": m.group(1), "nom": re.split(r"[\\/]", chemin)[-1], "image": "", "etat": "installe",
                             "part": 1.0, "taille": "", "joue": 0, "dossier": reel, "exe": lanceur})
        # les jeux du compte : leur vrai nom pour ceux qui sont installés, et les autres « à installer »
        catalogue = {}
        for fichier in ubisoft_caches(prefixe, lanceur):
            catalogue = ubisoft_catalogue(fichier)
            if catalogue:
                break
        compte = compte or bool(catalogue)
        presents = {j["id"]: j for j in jeux}
        for ident, fiche in catalogue.items():
            if ident in presents:
                if presents[ident]["etat"] == "installe" and not presents[ident].get("visuels"):
                    presents[ident]["nom"] = fiche["nom"]
                    presents[ident]["visuels"] = {"affiche": [fiche["image"]] if fiche["image"] else []}
            else:
                jeux.append({"cle": f"ubisoft:{ident}", "source": "ubisoft", "lanceur": "Ubisoft Connect", "id": ident,
                             "nom": fiche["nom"], "image": "", "visuels": {"affiche": [fiche["image"]] if fiche["image"] else []},
                             "etat": "a_installer", "part": 0.0, "taille": "", "joue": 0, "dossier": "", "exe": le_notre})
    # les jeux du compte connecté dans notre fenêtre : la liste gardée par comptes.py. L'éditeur les nomme par
    # un identifiant d'espace, pas par le numéro du lanceur : on les rapproche des jeux déjà là par leur nom.
    # Son numéro dans le lanceur, qu'il faut pour y lancer l'installation, vient d'une table de noms (ubisoft.json).
    en_ligne = _du_compte("ubisoft")
    par_nom = {nom_nu(j["nom"]): j for j in jeux}
    par_numero = {j["id"]: j for j in jeux}
    numeros = ubisoft_numeros()
    for fiche in en_ligne["jeux"]:
        numero = str(numeros.get(nom_nu(fiche["nom"])) or "")
        deja = par_numero.get(numero) or par_nom.get(nom_nu(fiche["nom"]))
        if deja:
            if not (deja.get("visuels") or {}).get("affiche"):
                deja["nom"], deja["visuels"] = fiche["nom"], _visuels_compte(fiche)
            continue
        ident = numero or fiche["id"]
        jeux.append({"cle": f"ubisoft:{ident}", "source": "ubisoft", "lanceur": "Ubisoft Connect", "id": ident,
                     "nom": fiche["nom"], "image": "", "visuels": _visuels_compte(fiche), "etat": "a_installer",
                     "part": 0.0, "taille": "", "joue": 0, "dossier": "", "exe": le_notre})
        par_numero[ident] = jeux[-1]
    # pret : les jeux du compte sont connus ; installes : seulement ceux qui sont installés ; deconnecte : le
    # lanceur est là, sans rien de lisible (cache chiffré ou jamais connecté)
    etat = {"id": "ubisoft", "nom": "Ubisoft Connect", "nombre": len(jeux), "lanceur": bool(le_notre),
            "etat": "pret" if compte or en_ligne["connecte"] else "installes" if jeux else "deconnecte" if lanceurs else "absent",
            "connectable": True, "connecte": en_ligne["connecte"], "compte": en_ligne["compte"], "expiree": en_ligne["expiree"]}
    return jeux, etat


_numeros_ubisoft = {}


def ubisoft_numeros():
    """Nom réduit -> numéro du jeu dans Ubisoft Connect (celui de « uplay://install/<numéro> »). Le compte en
    ligne ne le donne pas ; la table vient de la liste publique Haoose/UPLAY_GAME_ID, sans les variantes
    (Steam, régions, bêtas). Un jeu qui n'y est pas ouvre le lanceur seul."""
    if not _numeros_ubisoft:
        lue = _json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ubisoft.json"), {})
        _numeros_ubisoft.update({str(k): int(v) for k, v in lue.items() if isinstance(v, int)} if isinstance(lue, dict) else {})
        _numeros_ubisoft.setdefault("", 0)       # table absente ou vide : ne pas la relire à chaque fois
    return _numeros_ubisoft


_ROMAINS = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}


def nom_nu(nom):
    """Le nom d'un jeu réduit à ce qui le distingue, pour rapprocher « Assassin's Creed® II » (le compte) de
    « Assassins Creed 2 » (le dossier d'installation)."""
    mots = re.findall(r"[a-z0-9]+", sans_accents(nom).replace("'", "").replace("’", ""))
    return "".join(_ROMAINS.get(m, m) for m in mots)


def _du_compte(lanceur):
    """Les jeux du compte de ce lanceur, tels que comptes.py les a gardés à la dernière demande."""
    try:
        etat, liste = comptes.etat(lanceur), comptes.gardes(lanceur) or {}
    except (OSError, ValueError):
        return {"connecte": False, "compte": "", "expiree": False, "jeux": []}
    jeux = [f for f in liste.get("jeux", []) if isinstance(f, dict) and f.get("id") and f.get("nom")] if etat["connecte"] else []
    return {"connecte": etat["connecte"], "compte": etat["compte"], "expiree": etat["expiree"], "jeux": jeux}


def _visuels_compte(fiche):
    visuels = {"affiche": [fiche["image"]] if fiche.get("image") else []}
    if fiche.get("fond"):
        visuels["fond"] = [fiche["fond"]]
    return visuels


# --- EA App (par l'outil de compatibilité)

_CONTENU_EA = re.compile(r"<contentID>\s*([\w.:\-]+)\s*</contentID>", re.I)


def eaapp_lanceur():
    """Où l'EA App est installée par AetherOS : (préfixe, son programme), ou ('', '')."""
    for prefixe, origine in prefixes_windows():
        if origine != "exedoctor":
            continue
        for nom in ("EALauncher.exe", "EADesktop.exe"):
            exe = _dans_prefixe(prefixe, f"C:/Program Files/Electronic Arts/EA Desktop/EA Desktop/{nom}")
            if exe and os.path.isfile(exe):
                return prefixe, exe
    return "", ""


def eaapp_jeux():
    """Les jeux de l'EA App : ceux qui sont installés dans son préfixe (chaque jeu garde ses identifiants de
    contenu dans __Installer/installerdata.xml) et ceux du compte connecté dans notre fenêtre. L'EA App lance et
    installe par la même adresse, avec l'identifiant de contenu."""
    jeux = []
    prefixe, exe = eaapp_lanceur()
    for dossier in sorted(glob.glob(os.path.join(prefixe, "drive_c", "Program Files", "EA Games", "*"))) if prefixe else []:
        try:
            with open(os.path.join(dossier, "__Installer", "installerdata.xml"), encoding="utf-8", errors="replace") as f:
                contenus = list(dict.fromkeys(_CONTENU_EA.findall(f.read(2 << 20))))
        except OSError:
            continue
        if contenus:
            jeux.append({"cle": f"eaapp:{contenus[0]}", "source": "eaapp", "lanceur": "EA App", "id": contenus[0],
                         "contenus": contenus, "nom": os.path.basename(dossier), "image": "", "etat": "installe",
                         "part": 1.0, "taille": "", "joue": 0, "dossier": dossier, "exe": exe})
    en_ligne = _du_compte("eaapp")
    for fiche in en_ligne["jeux"]:
        deja = next((j for j in jeux if fiche["id"] in j["contenus"] or nom_nu(j["nom"]) == nom_nu(fiche["nom"])), None)
        if deja:
            deja["nom"], deja["visuels"] = fiche["nom"], _visuels_compte(fiche)
            continue
        jeux.append({"cle": f"eaapp:{fiche['id']}", "source": "eaapp", "lanceur": "EA App", "id": fiche["id"],
                     "contenus": [fiche["id"]], "nom": fiche["nom"], "image": "", "visuels": _visuels_compte(fiche),
                     "etat": "a_installer", "part": 0.0, "taille": "", "joue": 0, "dossier": "", "exe": exe})
    etat = {"id": "eaapp", "nom": "EA App", "nombre": len(jeux), "lanceur": bool(exe),
            "etat": "pret" if en_ligne["connecte"] else "installes" if jeux else "deconnecte" if exe else "absent",
            "connectable": True, "connecte": en_ligne["connecte"], "compte": en_ligne["compte"], "expiree": en_ligne["expiree"]}
    return jeux, etat


# --- Battle.net (par l'outil de compatibilité)

def battlenet_lanceur():
    """Où Battle.net est installé par AetherOS : (préfixe, son programme), ou ('', '')."""
    for prefixe, origine in prefixes_windows():
        if origine != "exedoctor":
            continue
        for nom in ("Battle.net.exe", "Battle.net Launcher.exe"):
            exe = _dans_prefixe(prefixe, f"C:/Program Files (x86)/Battle.net/{nom}")
            if exe and os.path.isfile(exe):
                return prefixe, exe
    return "", ""


def battlenet_installes(prefixe):
    """Les jeux que Battle.net a installés : {code interne en minuscules: dossier Windows}. Son agent les note dans
    ProgramData/Battle.net/Agent/product.db : une suite de fiches {1: code interne, 2: code du produit,
    3: {1: dossier d'installation}} (forme lue dans Playnite, InstalledProductInfo)."""
    trouves = {}
    try:
        with open(os.path.join(prefixe, "drive_c", "ProgramData", "Battle.net", "Agent", "product.db"), "rb") as f:
            base = f.read(4 << 20)
    except OSError:
        return trouves
    def lus(octets):
        """Les champs en octets d'un message, ce qui précède une coupure étant gardé."""
        champs = []
        try:
            for numero, valeur in _champs(octets):
                if isinstance(valeur, (bytes, bytearray)):
                    champs.append((numero, bytes(valeur)))
        except (ValueError, IndexError):
            pass
        return champs
    for numero, valeur in lus(base):
        if numero != 1:
            continue
        fiche = {}
        for n, v in lus(valeur):
            fiche.setdefault(n, v)
        dossier = next((v for n, v in lus(fiche.get(3, b"")) if n == 1), b"")
        code = fiche.get(1, b"").decode("utf-8", "replace").lower()
        if code and dossier:
            trouves[code] = dossier.decode("utf-8", "replace")
    return trouves


def battlenet_jeux():
    """Les jeux de Battle.net : ceux qui sont installés (product.db de son agent) et ceux du compte, lus par la
    fenêtre de connexion sur la page du compte. Le lanceur lance et installe par le code du produit."""
    table = comptes.battlenet_table()
    jeux = []
    prefixe, exe = battlenet_lanceur()
    for code, chemin in (battlenet_installes(prefixe) if prefixe else {}).items():
        fiche = next((x for x in table if x.get("interne") and x["interne"].lower() == code), None)
        reel = _dans_prefixe(prefixe, chemin)
        if not fiche or not reel or not os.path.isdir(reel):         # composants du lanceur, dossier disparu
            continue
        jeux.append({"cle": f"battlenet:{fiche['produit']}", "source": "battlenet", "lanceur": "Battle.net", "id": fiche["produit"],
                     "nom": fiche["nom"], "image": "", "visuels": _visuels_compte(fiche), "etat": "installe",
                     "part": 1.0, "taille": "", "joue": 0, "dossier": reel, "exe": exe})
    en_ligne = _du_compte("battlenet")
    for fiche in en_ligne["jeux"]:
        if any(j["id"] == fiche["id"] for j in jeux):
            continue
        jeux.append({"cle": f"battlenet:{fiche['id']}", "source": "battlenet", "lanceur": "Battle.net", "id": fiche["id"],
                     "nom": fiche["nom"], "image": "", "visuels": _visuels_compte(fiche), "etat": "a_installer",
                     "part": 0.0, "taille": "", "joue": 0, "dossier": "", "exe": exe, "connu": fiche.get("connu", True) is not False})
    etat = {"id": "battlenet", "nom": "Battle.net", "nombre": len(jeux), "lanceur": bool(exe),
            "etat": "pret" if en_ligne["connecte"] else "installes" if jeux else "deconnecte" if exe else "absent",
            "connectable": True, "connecte": en_ligne["connecte"], "compte": en_ligne["compte"], "expiree": en_ligne["expiree"],
            "relire": True}         # sa liste se relit en rouvrant la fenêtre de connexion
    return jeux, etat


# --- Rockstar Games Launcher (par l'outil de compatibilité)

# Le compte Rockstar ne donne nulle part la liste des jeux possédés (Playnite ne montre lui aussi que les jeux
# installés) : on lit ceux que le lanceur a installés, dans le registre du préfixe. Chaque jeu y laisse une entrée
# de désinstallation qui finit par « uninstall=<titre> » ; les titres sont ceux de la table de Playnite.
ROCKSTAR = {"gta5": "Grand Theft Auto V", "gta5_gen9": "Grand Theft Auto V Enhanced", "rdr": "Red Dead Redemption",
            "rdr2": "Red Dead Redemption 2", "lanoire": "L.A. Noire", "mp3": "Max Payne 3",
            "lanoirevr": "L.A. Noire: The VR Case Files", "gtasa": "Grand Theft Auto: San Andreas",
            "gta3": "Grand Theft Auto III", "gtavc": "Grand Theft Auto: Vice City", "bully": "Bully: Scholarship Edition",
            "gta4": "Grand Theft Auto IV", "gta3unreal": "Grand Theft Auto III: The Definitive Edition",
            "gtavcunreal": "Grand Theft Auto: Vice City – The Definitive Edition",
            "gtasaunreal": "Grand Theft Auto: San Andreas – The Definitive Edition"}
_SECTION_REG = re.compile(r"^\[[^\n]*\\\\Uninstall\\\\[^\n]*\][^\n]*\n((?:[^\[\n][^\n]*\n)*)", re.M | re.I)


def rockstar_jeux():
    """Les jeux installés par le Rockstar Games Launcher d'AetherOS. Il lance un jeu par son dossier."""
    jeux = []
    exe = ""
    for prefixe, origine in prefixes_windows():
        if origine != "exedoctor":
            continue
        lanceur = _dans_prefixe(prefixe, "C:/Program Files/Rockstar Games/Launcher/Launcher.exe")
        if not lanceur or not os.path.isfile(lanceur):
            continue
        exe = exe or lanceur
        try:
            with open(os.path.join(prefixe, "system.reg"), encoding="utf-8", errors="replace") as f:
                registre = f.read()
        except OSError:
            continue
        for m in _SECTION_REG.finditer(registre):
            titre = re.search(r'^"UninstallString"="[^\n]*(?:Launcher|uninstall)\.exe[^\n]*uninstall=([\w.\-]+)\\?"?\s*$', m.group(1), re.M | re.I)
            dossier = re.search(r'^"InstallLocation"="(.*)"\s*$', m.group(1), re.M | re.I)
            if not titre or not dossier or titre.group(1).lower() not in ROCKSTAR:
                continue
            ident = titre.group(1).lower()
            chemin = dossier.group(1).replace("\\\\", "\\").rstrip("\\/")
            reel = _dans_prefixe(prefixe, chemin)
            if not reel or not os.path.isdir(reel) or any(j["id"] == ident for j in jeux):
                continue
            jeux.append({"cle": f"rockstar:{ident}", "source": "rockstar", "lanceur": "Rockstar Games", "id": ident,
                         "nom": ROCKSTAR[ident], "image": "", "etat": "installe", "part": 1.0, "taille": "", "joue": 0,
                         "dossier": reel, "dossierWindows": chemin, "exe": lanceur})
    etat = {"id": "rockstar", "nom": "Rockstar Games", "nombre": len(jeux), "lanceur": bool(exe),
            "etat": "installes" if jeux else "deconnecte" if exe else "absent"}
    return jeux, etat


# ------------------------------------------------------------------ l'ensemble
def sans_accents(texte):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


REGLAGE = os.path.join(HOME, ".config/aetheros/jeux.json")


def comptes_coches():
    """Les lanceurs dont on ne veut pas reprendre les jeux du compte : {identifiant: False}. Sans réglage, tous
    sont repris."""
    lus = _json(REGLAGE, {})
    comptes = lus.get("comptes") if isinstance(lus, dict) else None
    return {str(k): bool(v) for k, v in comptes.items()} if isinstance(comptes, dict) else {}


def cocher_compte(ident, actif):
    """Reprendre ou non, dans la bibliothèque, les jeux du compte de ce lanceur (ceux qui ne sont pas installés)."""
    lus = _json(REGLAGE, {})
    lus = lus if isinstance(lus, dict) else {}
    comptes = dict(comptes_coches(), **{str(ident): bool(actif)})
    lus["comptes"] = {k: v for k, v in comptes.items() if not v}        # on ne garde que les refus
    os.makedirs(os.path.dirname(REGLAGE), exist_ok=True)
    with open(REGLAGE + ".part", "w", encoding="utf-8") as f:
        json.dump(lus, f, ensure_ascii=False, indent=1)
    os.replace(REGLAGE + ".part", REGLAGE)


def bibliotheque():
    """Tous les jeux, rangés par nom, et l'état de chaque lanceur. Pour chaque lanceur : « coche » (on reprend
    les jeux de son compte), « duCompte » (combien il en propose à installer), « nombre » (ceux qui sont montrés)."""
    jeux, sources = [], []
    for lire in (steam_jeux, heroic_jeux, ubisoft_jeux, eaapp_jeux, battlenet_jeux, rockstar_jeux, perso.jeux):
        try:
            trouves, etat = lire()
        except Exception as err:            # un lanceur illisible ne doit pas vider toute la bibliothèque
            trouves, etat = [], {"id": lire.__name__, "nom": lire.__name__.split("_")[0].capitalize(),
                                 "etat": "erreur", "nombre": 0, "erreur": str(err)}
        jeux += trouves
        sources += etat if isinstance(etat, list) else [etat]
    coches = comptes_coches()
    for source in sources:
        les_siens = [j for j in jeux if j["source"] == source["id"]]
        source["coche"] = coches.get(source["id"], True)
        source["duCompte"] = sum(1 for j in les_siens if j["etat"] == "a_installer")
        if not source["coche"]:             # case décochée : seuls ses jeux installés (ou en cours) restent
            jeux = [j for j in jeux if j["source"] != source["id"] or j["etat"] != "a_installer"]
        source["nombre"] = sum(1 for j in jeux if j["source"] == source["id"])
    try:                                    # ce que la personne a changé elle-même : noms, jeux associés
        perso.habiller(jeux)
    except Exception:
        pass
    jeux.sort(key=lambda j: sans_accents(j["nom"]))
    return {"jeux": jeux, "sources": sources,
            "installes": sum(1 for j in jeux if j["etat"] == "installe"),
            "enCours": sum(1 for j in jeux if j["etat"] == "telechargement")}


def _steam():
    return ["steam"] if shutil.which("steam") else ["flatpak", "run", "com.valvesoftware.Steam"]


def _heroic():
    return ["heroic"] if shutil.which("heroic") else ["flatpak", "run", HEROIC_FLATPAK]


def commande(jeu, action):
    """La commande qui joue, installe ou désinstalle ce jeu, par son lanceur ; [] si elle n'existe pas.
    Steam démarre sans fenêtre (-silent) s'il n'est pas déjà ouvert."""
    source, ident = jeu.get("source"), str(jeu.get("id", ""))
    # les options qui commencent par un tiret suivent « -- » : sans lui, l'outil de compatibilité les prendrait
    # pour les siennes et refuserait de démarrer
    if source == "perso":
        return perso.commande(jeu)[0] if action == "jouer" else []
    if source == "steam" and ident.isdigit():
        verbe = {"jouer": "rungameid", "installer": "install", "desinstaller": "uninstall"}.get(action)
        return _steam() + ["-silent", f"steam://{verbe}/{ident}"] if verbe else []
    if source in BOUTIQUES and re.fullmatch(r"[\w.\-]+", ident):
        adresse = f"heroic://launch?appName={ident}&runner={source}"
        if action == "jouer":           # jeu installé : Heroic le lance sans montrer sa fenêtre
            return _heroic() + ["--no-gui", adresse + "&gui=false"]
        if action == "installer":       # jeu absent : Heroic demande confirmation puis ouvre son installation
            return _heroic() + [adresse]
        return []
    # Ubisoft Connect : une adresse lance le jeu installé, une autre ouvre son installation dans le lanceur
    if source == "ubisoft" and ident.isdigit() and action in ("jouer", "installer") and jeu.get("exe"):
        adresse = f"uplay://launch/{ident}/0" if action == "jouer" else f"uplay://install/{ident}"
        return ["exedoctor", "run", "-y", jeu["exe"], adresse]
    # jeu du compte dont on ne connaît pas le numéro (absent de la table) : on ouvre le lanceur lui-même
    if source == "ubisoft" and action == "installer" and jeu.get("exe"):
        return ["exedoctor", "run", "-y", jeu["exe"]]
    # EA App : une seule adresse, qui lance le jeu ou propose de l'installer
    if source == "eaapp" and action in ("jouer", "installer") and jeu.get("exe"):
        contenus = [c for c in jeu.get("contenus") or [ident] if re.fullmatch(r"[\w.:\-]+", str(c))]
        if contenus:
            return ["exedoctor", "run", "-y", jeu["exe"], f"origin2://game/launch?offerIds={','.join(contenus)}&autoDownload=1"]
    # Rockstar : le lanceur démarre le jeu installé dans ce dossier (chemin Windows)
    if source == "rockstar" and action == "jouer" and jeu.get("exe") and jeu.get("dossierWindows"):
        return ["exedoctor", "run", "-y", jeu["exe"], "--", "-launchTitleInFolder", jeu["dossierWindows"]]
    # Battle.net : le lanceur reçoit le code du produit ; un jeu que la table ne connaît pas ouvre le lanceur seul
    if source == "battlenet" and action in ("jouer", "installer") and jeu.get("exe"):
        if jeu.get("connu", True) and re.fullmatch(r"[A-Za-z0-9]{1,12}", ident):
            return ["exedoctor", "run", "-y", jeu["exe"], "--", f"--exec={'launch' if action == 'jouer' else 'install'} {ident}"]
        return ["exedoctor", "run", "-y", jeu["exe"]] if action == "installer" else []
    return []
