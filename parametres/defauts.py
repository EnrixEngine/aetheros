"""Applications par défaut : quelle application ouvre les liens, le courrier, la musique, les images…

La règle est celle de tous les bureaux libres : le fichier ~/.config/mimeapps.list, rubrique
[Default Applications], dit pour chaque type de contenu quelle application l'ouvre. Nous y écrivons
les types d'un rôle (« Navigateur web » = les liens http et https et les pages web) ; le reste du
fichier n'est pas touché.

Sans Qt.
"""
import os

# rôle : (nom montré, type qui désigne les candidates, tous les types réglés ensemble)
ROLES = [
    ("navigateur", "Navigateur web", "Les liens et les pages web", "x-scheme-handler/https",
     ["x-scheme-handler/http", "x-scheme-handler/https", "text/html", "application/xhtml+xml"]),
    ("courrier", "Courrier", "Les liens « écrire à… »", "x-scheme-handler/mailto", ["x-scheme-handler/mailto"]),
    ("fichiers", "Fichiers", "Les dossiers", "inode/directory", ["inode/directory"]),
    ("musique", "Musique", "MP3, FLAC, WAV, OGG…", "audio/mpeg",
     ["audio/mpeg", "audio/flac", "audio/x-flac", "audio/x-wav", "audio/wav", "audio/ogg", "audio/x-vorbis+ogg",
      "audio/mp4", "audio/aac", "audio/x-opus+ogg", "audio/x-m4a"]),
    ("video", "Vidéo", "MP4, MKV, WebM, AVI…", "video/mp4",
     ["video/mp4", "video/x-matroska", "video/webm", "video/quicktime", "video/x-msvideo", "video/mpeg",
      "video/x-ms-wmv", "video/ogg"]),
    ("images", "Images", "JPEG, PNG, GIF, WebP…", "image/jpeg",
     ["image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/tiff", "image/avif"]),
    ("pdf", "Documents PDF", "", "application/pdf", ["application/pdf"]),
    ("texte", "Texte", "Les fichiers de texte simple", "text/plain", ["text/plain"]),
]
RUBRIQUE = "Default Applications"


def _maison():
    return os.path.expanduser("~")


def _config():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(_maison(), ".config"), "mimeapps.list")


def dossiers_applications():
    """Où le système range les lanceurs, du plus prioritaire au moins prioritaire."""
    donnees = os.environ.get("XDG_DATA_HOME") or os.path.join(_maison(), ".local/share")
    systeme = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    vus, rang = set(), []
    for d in [donnees, os.path.join(donnees, "flatpak/exports/share"), "/var/lib/flatpak/exports/share"] + systeme:
        d = os.path.join(d.rstrip("/"), "applications")
        if d not in vus:
            vus.add(d)
            rang.append(d)
    return rang


def lire_lanceur(chemin):
    """Les quelques champs utiles d'un fichier .desktop, ou None s'il ne se montre pas."""
    champs, dedans = {}, False
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith("["):
                    if dedans:
                        break
                    dedans = ligne == "[Desktop Entry]"
                elif dedans and "=" in ligne and not ligne.startswith("#"):
                    cle, _, valeur = ligne.partition("=")
                    champs[cle.strip()] = valeur.strip()
    except OSError:
        return None
    if champs.get("Type", "Application") != "Application" or champs.get("Hidden") == "true" or not champs.get("Exec"):
        return None
    types = {t for t in champs.get("MimeType", "").split(";") if t}
    return {"nom": champs.get("Name[fr]") or champs.get("Name") or os.path.basename(chemin),
            "types": types, "cachee": champs.get("NoDisplay") == "true"}


def lanceurs():
    """{identifiant.desktop: fiche} ; un lanceur de l'utilisateur passe devant celui du système."""
    trouves = {}
    for dossier in dossiers_applications():
        try:
            noms = sorted(os.listdir(dossier))
        except OSError:
            continue
        for nom in noms:
            if nom.endswith(".desktop") and nom not in trouves:
                fiche = lire_lanceur(os.path.join(dossier, nom))
                if fiche:
                    trouves[nom] = fiche
    return trouves


def _rubriques(chemin):
    """Le fichier en lignes, et {rubrique: {clé: valeur}} pour la lecture."""
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            lignes = f.read().splitlines()
    except OSError:
        lignes = []
    lu, courante = {}, None
    for ligne in lignes:
        net = ligne.strip()
        if net.startswith("[") and net.endswith("]"):
            courante = net[1:-1]
            lu.setdefault(courante, {})
        elif courante is not None and "=" in net and not net.startswith("#"):
            cle, _, valeur = net.partition("=")
            lu[courante][cle.strip()] = valeur.strip()
    return lignes, lu


def _defaut(type_mime, connus):
    """Le lanceur réglé pour ce type : le choix de l'utilisateur, sinon celui du système."""
    # l'ordre de la norme : le compte, puis le système ; à chaque étage le fichier du bureau (KDE) d'abord
    fichiers = [os.path.join(os.path.dirname(_config()), "kde-mimeapps.list"), _config()]
    for dossier in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":"):
        if dossier:
            fichiers += [os.path.join(dossier, "kde-mimeapps.list"), os.path.join(dossier, "mimeapps.list")]
    for dossier in dossiers_applications():
        fichiers += [os.path.join(dossier, "mimeapps.list"), os.path.join(dossier, "kde-mimeapps.list")]
    for fichier in fichiers:
        for candidat in _rubriques(fichier)[1].get(RUBRIQUE, {}).get(type_mime, "").split(";"):
            if candidat and candidat in connus:
                return candidat
    return ""


def lire():
    """Pour chaque rôle : les applications capables, et celle qui est réglée (-1 : aucune de précise)."""
    connus = lanceurs()
    rendu = []
    for cle, nom, detail, repere, _types in ROLES:
        capables = sorted((i for i, f in connus.items() if repere in f["types"] and not f["cachee"]),
                          key=lambda i: (connus[i]["nom"].lower(), i))
        regle = _defaut(repere, connus)
        if regle and regle not in capables:          # une application cachée du menu peut être celle réglée
            capables.insert(0, regle)
        rendu.append({"cle": cle, "nom": nom, "detail": detail, "ids": capables,
                      "options": [{"label": connus[i]["nom"]} for i in capables],
                      "courante": capables.index(regle) if regle in capables else -1})
    return rendu


def regler(cle, lanceur):
    """Fait de ce lanceur l'application par défaut du rôle. Rend False si rien n'a été écrit."""
    role = next((r for r in ROLES if r[0] == cle), None)
    connus = lanceurs()
    if not role or lanceur not in connus:
        return False
    # seulement les types que l'application dit savoir ouvrir (un lecteur de musique ne prend pas les vidéos)
    return ecrire([t for t in role[4] if t in connus[lanceur]["types"]] or [role[3]], lanceur)


def ecrire(types, lanceur):
    """Écrit « type=lanceur » pour ces types dans [Default Applications], sans toucher au reste du fichier."""
    if not types or not lanceur or any(c in t for t in list(types) + [lanceur] for c in "\n\r=;[]"):
        return False
    chemin = _config()
    lignes, _ = _rubriques(chemin)
    debut = next((i for i, l in enumerate(lignes) if l.strip() == f"[{RUBRIQUE}]"), None)
    if debut is None:
        if lignes and lignes[-1].strip():
            lignes.append("")
        lignes.append(f"[{RUBRIQUE}]")
        debut = len(lignes) - 1
    fin = next((i for i in range(debut + 1, len(lignes)) if lignes[i].strip().startswith("[")), len(lignes))
    corps = [l for l in lignes[debut + 1:fin] if l.partition("=")[0].strip() not in types]
    while corps and not corps[-1].strip():
        corps.pop()
    corps += [f"{t}={lanceur}" for t in types]
    suite = lignes[fin:]
    lignes = lignes[:debut + 1] + corps + ([""] if suite else []) + suite
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        provisoire = chemin + ".aetheros"
        with open(provisoire, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        os.replace(provisoire, chemin)
    except OSError:
        return False
    return True
