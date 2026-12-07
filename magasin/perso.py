"""Ce que la personne décide elle-même pour ses jeux.

Deux choses, gardées dans ~/.local/share/aetheros/jeux/perso.json :

    jeux      les jeux ajoutés à la main : un nom, le programme à lancer, ses options
    fiches    ce qu'elle a changé sur la fiche d'un jeu, quel que soit son lanceur : nom, description, studio,
              éditeur, sortie, genres, et le jeu de la boutique Steam auquel elle l'a associé (« steam »)

Un champ absent de « fiches » veut dire « comme trouvé tout seul ». Les images choisies sont à côté
(images.CHOIX). Rien d'ici ne touche aux fichiers d'un jeu : retirer un jeu l'enlève de la liste, c'est tout.

Sans Qt.
"""
import json
import os
import re
import secrets
import shlex
import unicodedata

import images

DOSSIER = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "aetheros", "jeux")
FICHIER = os.path.join(DOSSIER, "perso.json")
LANCEUR = "Ajouté manuellement"
TEXTES = {"description": 4000, "studio": 120, "editeur": 120, "sortie": 40}     # champ -> longueur gardée
WINDOWS = (".exe", ".msi", ".bat", ".cmd", ".lnk")


def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            lu = json.load(f)
    except (OSError, ValueError):
        lu = {}
    lu = lu if isinstance(lu, dict) else {}
    jeux = [j for j in lu.get("jeux") or [] if isinstance(j, dict) and j.get("id") and j.get("nom")]
    fiches = {str(c): f for c, f in (lu.get("fiches") or {}).items() if isinstance(f, dict)} if isinstance(lu.get("fiches"), dict) else {}
    return {"jeux": jeux, "fiches": fiches}


def _ecrire(tout):
    os.makedirs(DOSSIER, exist_ok=True)
    with open(FICHIER + ".part", "w", encoding="utf-8") as f:
        json.dump(tout, f, ensure_ascii=False, indent=1)
    os.replace(FICHIER + ".part", FICHIER)


def _propre(texte, maxi):
    return re.sub(r"[ \t]+", " ", str(texte or "")).strip()[:maxi]


def genres_lus(texte):
    """« Action, Aventure » -> ["Action", "Aventure"] (quatre au plus, comme sur la fiche)."""
    morceaux = texte if isinstance(texte, (list, tuple)) else re.split(r"[,;·\n]", str(texte or ""))
    return [g for g in (_propre(m, 40) for m in morceaux) if g][:4]


# ------------------------------------------------------------------ les jeux ajoutés à la main
def est_windows(chemin):
    """Vrai si ce programme est fait pour Windows (il passera par l'outil de compatibilité)."""
    if chemin.lower().endswith(WINDOWS):
        return True
    try:
        with open(chemin, "rb") as f:
            return f.read(2) == b"MZ"
    except OSError:
        return False


def jeux():
    """Les jeux ajoutés à la main, dans la forme de la bibliothèque, et leur ligne parmi les lanceurs."""
    liste = []
    for j in _lire()["jeux"]:
        exe = str(j.get("exe") or "")
        liste.append({"cle": f"perso:{j['id']}", "source": "perso", "lanceur": LANCEUR, "id": str(j["id"]),
                      "nom": str(j["nom"]), "image": "", "etat": "installe", "part": 1.0, "taille": "", "joue": 0,
                      "dossier": os.path.dirname(exe) if exe and os.path.isdir(os.path.dirname(exe)) else "",
                      "exe": exe, "arguments": str(j.get("arguments") or ""), "perso": True})
    return liste, {"id": "perso", "nom": "Ajoutés manuellement", "etat": "pret" if liste else "absent", "nombre": len(liste)}


def ajouter(nom, exe, arguments=""):
    """Ajoute un jeu à la main et rend sa clé ; '' si le nom ou le programme manque."""
    nom, exe = _propre(nom, 120), str(exe or "").strip()
    if not nom or not exe:
        return ""
    simple = "".join(c for c in unicodedata.normalize("NFD", nom.lower()) if unicodedata.category(c) != "Mn")
    ident = (re.sub(r"[^a-z0-9]+", "-", simple).strip("-")[:40] or "jeu") + "-" + secrets.token_hex(3)
    tout = _lire()
    tout["jeux"].append({"id": ident, "nom": nom, "exe": exe, "arguments": _propre(arguments, 400)})
    _ecrire(tout)
    return f"perso:{ident}"


def retirer(cle):
    """Enlève de la bibliothèque un jeu ajouté à la main, avec ce qu'on avait réglé pour lui. Ses fichiers ne
    sont pas touchés."""
    tout = _lire()
    avant = len(tout["jeux"])
    tout["jeux"] = [j for j in tout["jeux"] if f"perso:{j['id']}" != cle]
    if len(tout["jeux"]) == avant:
        return False
    tout["fiches"].pop(cle, None)
    _ecrire(tout)
    images.oublier(cle, choix=True)
    return True


def commande(jeu):
    """(commande, dossier de travail) pour lancer un jeu ajouté à la main ; ([], '') si son programme n'est plus là."""
    exe = str(jeu.get("exe") or "")
    if not exe or not os.path.isfile(exe):
        return [], ""
    try:
        options = shlex.split(str(jeu.get("arguments") or ""))
    except ValueError:
        options = str(jeu.get("arguments") or "").split()
    dossier = os.path.dirname(exe)
    if est_windows(exe):
        return ["exedoctor", "run", "-y", exe] + (["--"] + options if options else []), dossier
    if exe.lower().endswith(".sh") and not os.access(exe, os.X_OK):
        return ["sh", exe] + options, dossier
    return ([exe] + options, dossier) if os.access(exe, os.X_OK) else ([], "")


# ------------------------------------------------------------------ ce qui a été changé sur une fiche
def reglages(cle=None):
    """Ce que la personne a changé pour ce jeu ({} si rien) ; sans clé, pour tous les jeux."""
    fiches = _lire()["fiches"]
    return dict(fiches.get(cle) or {}) if cle is not None else fiches


def regler(cle, valeurs, trouve=None, nom_lanceur=""):
    """Garde ce que la personne a écrit sur la fiche de ce jeu. `valeurs` : ce que montre le formulaire (nom,
    description, studio, editeur, sortie, genres, steam, et exe/arguments pour un jeu ajouté à la main).
    Un champ identique à ce qui est trouvé tout seul (`trouve`, la fiche automatique ; `nom_lanceur`) n'est
    pas gardé : il continuera de suivre la boutique. Rend vrai si le jeu de la boutique associé a changé."""
    tout = _lire()
    trouve = trouve or {}
    garde = dict(tout["fiches"].get(cle) or {})
    ancien = int(garde.get("steam") or 0)
    for champ, maxi in TEXTES.items():
        if champ in valeurs:
            valeur = str(valeurs[champ] or "").strip()[:maxi] if champ == "description" else _propre(valeurs[champ], maxi)
            if valeur == str(trouve.get(champ) or "").strip():
                garde.pop(champ, None)
            else:
                garde[champ] = valeur
    if "genres" in valeurs:
        genres = genres_lus(valeurs["genres"])
        if genres == [str(g) for g in trouve.get("genres") or []]:
            garde.pop("genres", None)
        else:
            garde["genres"] = genres
    if "steam" in valeurs:
        try:
            steam = max(0, int(valeurs["steam"] or 0))
        except (TypeError, ValueError):
            steam = 0
        if steam:
            garde["steam"] = steam
        else:
            garde.pop("steam", None)
    perso = next((j for j in tout["jeux"] if f"perso:{j['id']}" == cle), None)
    nom = _propre(valeurs.get("nom"), 120) if "nom" in valeurs else ""
    if perso:                       # son nom et son programme sont les siens : rangés avec le jeu
        if nom:
            perso["nom"] = nom
        if str(valeurs.get("exe") or "").strip():
            perso["exe"] = str(valeurs["exe"]).strip()
        if "arguments" in valeurs:
            perso["arguments"] = _propre(valeurs["arguments"], 400)
    elif "nom" in valeurs:
        if nom and nom != nom_lanceur:
            garde["nom"] = nom
        else:
            garde.pop("nom", None)
    if garde:
        tout["fiches"][cle] = garde
    else:
        tout["fiches"].pop(cle, None)
    _ecrire(tout)
    return int(garde.get("steam") or 0) != ancien


def remettre(cle):
    """Tout remettre comme trouvé tout seul pour ce jeu : fiche et images choisies. Un jeu ajouté à la main
    garde son nom et son programme."""
    tout = _lire()
    associe = bool((tout["fiches"].get(cle) or {}).get("steam"))
    if tout["fiches"].pop(cle, None) is not None:
        _ecrire(tout)
    if associe:                     # les images trouvées venaient du jeu associé : à chercher à nouveau
        images.oublier(cle, choix=True)
    else:
        for genre in images.GENRES:
            images.rendre(cle, genre)
    return associe


def habiller(liste, fiches=None):
    """Applique à la liste de la bibliothèque ce que la personne a changé : le nom, et le jeu de la boutique
    associé (ses images et sa fiche viennent de lui). `modifie` : la fiche porte des changements."""
    fiches = reglages() if fiches is None else fiches
    for j in liste:
        garde = fiches.get(j["cle"])
        j["nomLanceur"] = j["nom"]
        if not garde:
            continue
        j["modifie"] = True
        if garde.get("nom") and j["source"] != "perso":
            j["nom"] = str(garde["nom"])
        if garde.get("steam") and j["source"] != "steam":
            j["steam"] = j["steamChoisi"] = int(garde["steam"])
    return liste


def fiche(cle, trouvee):
    """La fiche à montrer : celle qui est trouvée toute seule, avec les champs que la personne a changés."""
    garde = reglages(cle)
    montree = dict(trouvee)
    for champ in TEXTES:
        if champ in garde:
            montree[champ] = str(garde[champ])
    if isinstance(garde.get("genres"), list):
        montree["genres"] = [str(g) for g in garde["genres"]][:4]
    return montree
