"""Chercher sur le web une image pour un jeu, pour que la personne choisisse celle qu'elle veut dans une
grille (comme le fait Playnite dans la fiche d'un jeu).

Deux sources, dans l'ordre :
  - Steam : les images officielles des jeux de la boutique qui portent ce nom (voir images.py) ;
  - Bing Images : la page de résultats que le site donne sans compte ni clé.

La page de Bing n'est pas une interface promise : elle peut changer ou refuser. Tout est donc fait pour
que ce ne soit jamais bloquant (coller une adresse, ouvrir la recherche dans le navigateur) et pour qu'une
panne se comprenne : ~/.cache/aetheros/images-web.log dit ce qui a été répondu, et la dernière page où
rien n'a été trouvé est gardée à côté (images-web-derniere.html).

Sans Qt : urllib seulement.
"""
import html
import json
import os
import re
import time
import urllib.parse

import images

BING = "https://www.bing.com/images/async?"
BING_PAGE = "https://www.bing.com/images/search?"
PAR_PAGE = 35
JOURNAL = os.path.join(os.path.dirname(images.CACHE), "images-web.log")
DERNIERE = os.path.join(os.path.dirname(images.CACHE), "images-web-derniere.html")
PRISES = os.path.join(images.CACHE, "prises")          # les images prises sur le web, en attendant « Enregistrer »
# ce qu'on ajoute au nom du jeu pour chaque type d'image, et la forme demandée à Bing
MOTS = {"affiche": "cover", "banniere": "banner", "fond": "wallpaper", "logo": "logo png", "icone": "icon"}
FORMES = {"affiche": "+filterui:aspect-tall", "banniere": "+filterui:aspect-wide",
          "fond": "+filterui:aspect-wide+filterui:imagesize-large", "logo": "+filterui:photo-transparent",
          "icone": "+filterui:aspect-square"}


def noter(ligne):
    """Une ligne dans le journal (jamais plus de 200 Ko : il repart de zéro)."""
    try:
        os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
        neuf = not os.path.isfile(JOURNAL) or os.path.getsize(JOURNAL) > 200 * 1024
        with open(JOURNAL, "w" if neuf else "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + ligne + "\n")
    except OSError:
        pass


def texte_pour(nom, genre):
    """Le texte proposé dans le champ de recherche pour ce jeu et ce type d'image."""
    nom = re.sub(r"[®™©]", "", str(nom)).strip()
    return f"{nom} {MOTS.get(genre, '')}".strip() if nom else ""


def adresse_bing(texte, genre, page=1):
    demande = {"q": texte, "mmasync": "1", "first": str((max(1, page) - 1) * PAR_PAGE + 1), "count": str(PAR_PAGE),
               "setlang": "fr", "cc": "FR"}
    if FORMES.get(genre):
        demande["qft"] = FORMES[genre]
    return BING + urllib.parse.urlencode(demande)


def adresse_navigateur(texte):
    """La même recherche, à ouvrir dans le navigateur."""
    return BING_PAGE + urllib.parse.urlencode({"q": texte})


_FICHE = re.compile(r'\bm="(\{[^"]*\})"')
_TAILLE = re.compile(r"(\d{2,5})\s*[x×]\s*(\d{2,5})")
_BALISE = re.compile(r"<[^>]+>")


def _https(adresse):
    adresse = str(adresse or "").strip()
    return adresse if adresse.startswith("https://") and len(adresse) < 2000 and not re.search(r"[\s\"'<>]", adresse) else ""


def lire_bing(page):
    """Les images d'une page de résultats de Bing : [{"image", "vignette", "page", "titre", "taille", "source"}].
    Chaque résultat porte, dans l'attribut « m » de son lien, une fiche JSON (murl : l'image, turl : sa
    vignette, purl : la page où elle se trouve, t : son titre)."""
    if isinstance(page, bytes):
        page = page.decode("utf-8", "replace")
    trouvees, vues = [], set()
    fiches = list(_FICHE.finditer(page))
    for rang, m in enumerate(fiches):
        try:
            fiche = json.loads(html.unescape(m.group(1)))
        except ValueError:
            continue
        if not isinstance(fiche, dict):
            continue
        image, vignette = _https(fiche.get("murl")), _https(fiche.get("turl"))
        if not vignette or (image or vignette) in vues:
            continue                    # sans vignette, rien à montrer dans la grille
        vues.add(image or vignette)
        # la taille est écrite dans le texte du résultat (« 1920 x 1080 · jpeg »), entre ce lien et le suivant
        suite = page[m.end():fiches[rang + 1].start() if rang + 1 < len(fiches) else m.end() + 4000][:4000]
        taille = _TAILLE.search(_BALISE.sub(" ", suite))
        origine = _https(fiche.get("purl"))
        titre = html.unescape(_BALISE.sub("", str(fiche.get("t") or fiche.get("desc") or ""))).strip()
        trouvees.append({"image": image, "vignette": vignette, "page": origine, "titre": titre[:160],
                         "taille": f"{taille.group(1)} × {taille.group(2)}" if taille else "",
                         "source": urllib.parse.urlsplit(origine or image).hostname or ""})
    return trouvees


def chercher(texte, genre, page=1, telecharger=None):
    """Les images que Bing donne pour ce texte ; None s'il n'a pas répondu."""
    texte = str(texte).strip()[:160]
    if len(texte) < 2:
        return []
    contenu = (telecharger or images._telecharger)(adresse_bing(texte, genre, page), 4 * 1024 * 1024)
    if not contenu:
        noter(f"recherche « {texte} » ({genre}, page {page}) : pas de réponse ({'refus' if contenu is None else 'réseau'})")
        return None
    trouvees = lire_bing(contenu)
    noter(f"recherche « {texte} » ({genre}, page {page}) : {len(contenu)} octets, {len(trouvees)} images")
    if not trouvees:
        try:                            # de quoi comprendre, si la page a changé de forme
            with open(DERNIERE, "wb") as f:
                f.write(contenu[:600 * 1024])
        except OSError:
            pass
    return trouvees


def de_steam(nom, genre, telecharger=None, maxi=3):
    """Les images officielles de ce type pour les jeux de la boutique Steam qui portent ce nom : seulement
    celles qui existent vraiment (tous les jeux n'ont pas toutes les images). None si la boutique n'a pas
    répondu."""
    telecharger = telecharger or images._telecharger
    candidats = images.steam_candidats(nom, telecharger, maxi)
    if candidats is None:
        return None
    trouvees = []
    for c in candidats:
        for adresse in images.steam_adresses(c["id"], genre)[:1]:
            contenu = telecharger(adresse)
            mesure = images.dimensions(contenu) if contenu else None
            if mesure:
                trouvees.append({"image": adresse, "vignette": adresse, "page": f"https://store.steampowered.com/app/{c['id']}/",
                                 "titre": c["nom"], "taille": f"{mesure[1]} × {mesure[2]}", "source": "Steam"})
    return trouvees


def prendre(adresse, secours="", telecharger=None):
    """Télécharge cette image et la pose dans un fichier d'attente : (chemin, réduite ?) ou ("", False).
    `secours` : la vignette, prise quand le site d'origine refuse de donner l'image."""
    telecharger = telecharger or images._telecharger
    for rang, source in enumerate(a for a in (_https(adresse), _https(secours)) if a):
        contenu = telecharger(source)
        mesure = images.dimensions(contenu) if contenu else None
        if not mesure or mesure[0] not in images.SUFFIXES:
            noter(f"image refusée ou illisible : {urllib.parse.urlsplit(source).hostname}")
            continue
        try:
            os.makedirs(PRISES, exist_ok=True)
            chemin = os.path.join(PRISES, f"{int(time.time() * 1000)}{images.SUFFIXES[mesure[0]]}")
            with open(chemin + ".part", "wb") as f:
                f.write(contenu)
            os.replace(chemin + ".part", chemin)
        except OSError:
            return "", False
        return chemin, rang > 0 or source != _https(adresse)
    return "", False


def ranger(age=24 * 3600):
    """Retire les images d'attente de plus d'un jour (celles qui ont été enregistrées sont copiées ailleurs)."""
    try:
        for nom in os.listdir(PRISES):
            chemin = os.path.join(PRISES, nom)
            if os.path.isfile(chemin) and time.time() - os.path.getmtime(chemin) > age:
                os.remove(chemin)
    except OSError:
        pass
