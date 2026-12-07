"""Fiche d'un jeu : ce qu'on en dit (description, studio, éditeur, sortie, genres).

Ce que le lanceur a déjà écrit sur le disque est pris tel quel (Heroic garde la description de la
boutique). Sinon la fiche vient de la boutique Steam, le jeu y étant retrouvé par son nom s'il vient
d'un autre lanceur (même recherche que pour les images). Une fiche trouvée est gardée ; une fiche
introuvable est redemandée au bout d'une semaine.

    chercher(jeu) -> {"description", "studio", "editeur", "sortie", "genres"}   (champs vides si rien)
"""
import html
import json
import os
import re
import time
import urllib.parse

import images

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "aetheros", "fiches")
STEAM_FICHE = "https://store.steampowered.com/api/appdetails?"
OUBLI = 7 * 24 * 3600
VIDE = {"description": "", "studio": "", "editeur": "", "sortie": "", "genres": []}


def _chemin(cle):
    return os.path.join(CACHE, re.sub(r"[^\w.\-]", "_", str(cle))[:120] + ".json")


def texte_propre(texte, maxi=900):
    """Un texte de boutique sans balises ni entités, sur une seule ligne par paragraphe."""
    texte = re.sub(r"<br\s*/?>|</p>|</li>", "\n", str(texte or ""), flags=re.I)
    texte = html.unescape(re.sub(r"<[^>]{0,400}>", "", texte))
    texte = "\n".join(ligne for ligne in (re.sub(r"\s+", " ", x).strip() for x in texte.split("\n")) if ligne)
    if len(texte) > maxi:
        texte = texte[:maxi].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return texte


def du_lanceur(jeu):
    """La fiche que le lanceur donne déjà, ou rien."""
    if not str(jeu.get("description") or "").strip():
        return None
    return dict(VIDE, description=texte_propre(jeu["description"]), studio=str(jeu.get("studio") or ""),
                genres=[str(g) for g in jeu.get("genres") or []][:4])


def gardee(cle):
    """La fiche déjà cherchée : (fiche ou None, vrai s'il n'est pas la peine de chercher à nouveau)."""
    try:
        with open(_chemin(cle), encoding="utf-8") as f:
            lue = json.load(f)
    except (OSError, ValueError):
        return None, False
    if not isinstance(lue, dict):
        return None, False
    if lue.get("rien"):
        return None, time.time() - float(lue.get("le") or 0) < OUBLI
    return {c: lue.get(c) if isinstance(lue.get(c), type(v)) else v for c, v in VIDE.items()}, True


def _garder(cle, fiche):
    try:
        os.makedirs(CACHE, exist_ok=True)
        with open(_chemin(cle) + ".part", "w", encoding="utf-8") as f:
            json.dump(fiche, f, ensure_ascii=False)
        os.replace(_chemin(cle) + ".part", _chemin(cle))
    except OSError:
        pass


def de_steam(contenu, identifiant):
    """La fiche lue dans la réponse de la boutique Steam (appdetails), ou None si le jeu n'y est pas."""
    try:
        donnees = json.loads(contenu)[str(identifiant)]
        if not donnees.get("success"):
            return None
        d = donnees["data"]
        noms = lambda cle: html.unescape(", ".join(str(x) for x in d.get(cle) or [] if isinstance(x, str)))[:120]  # noqa: E731
        sortie = d.get("release_date") if isinstance(d.get("release_date"), dict) else {}
        return {"description": texte_propre(d.get("short_description") or ""),
                "studio": noms("developers"), "editeur": noms("publishers"),
                "sortie": "" if sortie.get("coming_soon") else str(sortie.get("date") or "")[:40],
                "genres": [str(g["description"]) for g in d.get("genres") or [] if isinstance(g, dict) and g.get("description")][:4]}
    except (ValueError, TypeError, KeyError, AttributeError):
        return None


def oublier(cle):
    """Oublie la fiche gardée pour ce jeu : elle sera cherchée à nouveau."""
    try:
        os.remove(_chemin(cle))
    except OSError:
        pass


def de_boutique(identifiant, telecharger=None):
    """La fiche du jeu Steam qui porte cet identifiant, avec son nom : pour proposer une fiche à un jeu ajouté
    à la main. None si la boutique ne le connaît pas, False si elle n'a pas répondu."""
    telecharger = telecharger or images._telecharger
    contenu = telecharger(STEAM_FICHE + urllib.parse.urlencode({"appids": int(identifiant), "l": "french", "cc": "FR"}),
                          2 * 1024 * 1024)
    if contenu is False:
        return False
    fiche = de_steam(contenu, int(identifiant)) if contenu else None
    if fiche:
        try:
            fiche["nom"] = str(json.loads(contenu)[str(int(identifiant))]["data"].get("name") or "")[:120]
        except (ValueError, TypeError, KeyError, AttributeError):
            fiche["nom"] = ""
    return fiche


def chercher(jeu, telecharger=None):
    """La fiche de ce jeu. `jeu` : {"cle", "nom", "steam": identifiant ou rien, "description"…}."""
    fiche = None if jeu.get("steamChoisi") else du_lanceur(jeu)
    if fiche:
        return fiche
    fiche, inutile = gardee(jeu["cle"])
    if fiche or inutile:
        return fiche or dict(VIDE)
    telecharger = telecharger or images._telecharger
    identifiant = jeu.get("steam") or images.steam_par_nom(jeu.get("nom", ""), telecharger)
    if identifiant is None:
        return dict(VIDE)               # pas de réseau : on réessaiera à la prochaine ouverture
    contenu = telecharger(STEAM_FICHE + urllib.parse.urlencode({"appids": int(identifiant), "l": "french", "cc": "FR"}),
                          2 * 1024 * 1024) if identifiant else None
    if contenu is False:
        return dict(VIDE)
    fiche = de_steam(contenu, int(identifiant)) if contenu else None
    _garder(jeu["cle"], fiche or {"rien": True, "le": int(time.time())})
    return fiche or dict(VIDE)
