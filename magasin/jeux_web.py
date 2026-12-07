"""Retrouver un jeu par son nom, où qu'il soit vendu : pour proposer sa fiche et ses images dans le formulaire
« Ajouter un jeu » ou « Modifier la fiche ».

La boutique Steam ne connaît pas tout (World of Warcraft, les jeux de Battle.net, d'Epic ou de GOG seulement).
On interroge donc, en même temps :

    steam       la boutique Steam (comme avant : la fiche et les images suivent le jeu associé)
    bnet        la table des jeux de Battle.net livrée avec AetherOS (nom et jaquette)
    gog         le catalogue public de GOG (nom, studio, éditeur, sortie, genres, images ; pas de description)
    wikidata    Wikidata et Wikipédia : à peu près tous les jeux (description en français, studio, éditeur,
                sortie, genres ; une image quand il y en a une)

Un jeu trouvé porte une référence « source:identifiant ». Pour Steam, le formulaire associe le jeu comme avant.
Pour les autres sources, la fiche trouvée remplit le formulaire et ses images sont proposées : rien d'autre
n'est retenu que ce que la personne enregistre.

Sans Qt : urllib seulement. Les réponses de Wikidata, de Wikipédia et de GOG sont lues d'après leur forme
publique ; chaque source qui ne répond pas ou change de forme est simplement ignorée.
"""
import concurrent.futures
import html
import json
import os
import re
import urllib.parse

import images
import fiches

GOG = "https://catalog.gog.com/v1/catalog?"
WIKIDATA = "https://www.wikidata.org/w/api.php?"
WIKIPEDIA = "https://{langue}.wikipedia.org/api/rest_v1/page/summary/"
COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/"
SOURCES = {"steam": "Steam", "bnet": "Battle.net", "gog": "GOG", "wikidata": "Wikipédia"}
# ce qui dit, dans la description de Wikidata, que c'est bien un jeu
JEU = re.compile(r"jeu vid[ée]o|video game|jeu en ligne|mmorpg|extension d|expansion|jeu de (r[ôo]le|tir|course|strat[ée]gie|combat|plates?-formes?)", re.I)
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

_connus = {}        # référence -> ce que la recherche a déjà appris du jeu (fiche et images)


def _json(contenu):
    try:
        lu = json.loads(contenu)
    except (ValueError, TypeError):
        return None
    return lu if isinstance(lu, dict) else None


def _https(adresse):
    adresse = str(adresse or "")
    return adresse if adresse.startswith("https://") and len(adresse) < 2000 else ""


def date_lisible(annee, mois=0, jour=0):
    """« 23 nov. 2004 », « nov. 2004 » ou « 2004 »."""
    try:
        annee, mois, jour = int(annee), int(mois), int(jour)
    except (TypeError, ValueError):
        return ""
    if not 1950 <= annee <= 2100:
        return ""
    if not 1 <= mois <= 12:
        return str(annee)
    return f"{jour} {MOIS[mois - 1]} {annee}" if 1 <= jour <= 31 else f"{MOIS[mois - 1]} {annee}"


# ------------------------------------------------------------------ Battle.net : la table livrée
def _table_bnet():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "battlenet.json"), encoding="utf-8") as f:
            return [x for x in json.load(f) if isinstance(x, dict) and x.get("nom")]
    except (OSError, ValueError):
        return []


def de_bnet(terme):
    """Les jeux de Battle.net dont le nom contient tous les mots cherchés."""
    cherches = images.mots(terme)
    trouves = []
    for jeu in _table_bnet():
        nom = images.mots(jeu["nom"])
        if cherches and all(m in nom for m in cherches):
            ref = f"bnet:{jeu.get('interne') or jeu.get('produit')}"
            affiche = _https(jeu.get("image"))
            _connus[ref] = {"nom": str(jeu["nom"]), "editeur": "Blizzard Entertainment", "images": {"affiche": affiche} if affiche else {}}
            trouves.append({"ref": ref, "nom": str(jeu["nom"]), "image": affiche, "source": SOURCES["bnet"], "detail": ""})
    return trouves


# ------------------------------------------------------------------ GOG
def de_gog(terme, telecharger=None, maxi=5):
    """Les jeux du catalogue de GOG qui répondent à ce nom ; None s'il n'a pas répondu."""
    contenu = (telecharger or images._telecharger)(GOG + urllib.parse.urlencode({
        "limit": str(maxi), "query": "like:" + terme, "order": "desc:score", "productType": "in:game",
        "locale": "fr-FR", "countryCode": "FR", "currencyCode": "EUR"}), 2 * 1024 * 1024, 8)
    lu = _json(contenu) if contenu else None
    if lu is None:
        return None
    trouves = []
    for p in lu.get("products") or []:
        if not isinstance(p, dict) or not p.get("title") or not p.get("id"):
            continue
        ref = f"gog:{re.sub(r'[^0-9]', '', str(p['id']))}"
        noms = lambda cle: ", ".join(str(x) for x in p.get(cle) or [] if isinstance(x, str))[:120]  # noqa: E731
        sortie = re.match(r"(\d{4})\.(\d{2})\.(\d{2})", str(p.get("releaseDate") or ""))
        vues = {"affiche": _https(p.get("coverVertical")), "banniere": _https(p.get("coverHorizontal")),
                "fond": _https(p.get("galaxyBackgroundImage"))}
        _connus[ref] = {"nom": str(p["title"])[:120], "studio": noms("developers"), "editeur": noms("publishers"),
                        "sortie": date_lisible(*sortie.groups()) if sortie else "",
                        "genres": [str(g["name"]) for g in p.get("genres") or [] if isinstance(g, dict) and g.get("name")][:4],
                        "images": {g: a for g, a in vues.items() if a}}
        trouves.append({"ref": ref, "nom": str(p["title"])[:120], "image": vues["banniere"] or vues["affiche"],
                        "source": SOURCES["gog"], "detail": _connus[ref]["sortie"][-4:]})
    return trouves


# ------------------------------------------------------------------ Wikidata et Wikipédia
def de_wikidata(terme, telecharger=None, maxi=4):
    """Les jeux que Wikidata connaît sous ce nom ; None s'il n'a pas répondu."""
    contenu = (telecharger or images._telecharger)(WIKIDATA + urllib.parse.urlencode({
        "action": "wbsearchentities", "search": terme, "language": "fr", "uselang": "fr", "type": "item",
        "limit": "12", "format": "json"}), 1024 * 1024, 8)
    lu = _json(contenu) if contenu else None
    if lu is None:
        return None
    trouves = []
    for e in lu.get("search") or []:
        if not isinstance(e, dict) or not re.fullmatch(r"Q\d+", str(e.get("id") or "")):
            continue
        detail = str(e.get("description") or "")
        if not e.get("label") or not JEU.search(detail):
            continue                    # un film, un roman, une série du même nom
        ref = f"wikidata:{e['id']}"
        trouves.append({"ref": ref, "nom": str(e["label"])[:120], "image": "", "source": SOURCES["wikidata"], "detail": detail[:80]})
        if len(trouves) >= maxi:
            break
    return trouves


def _valeurs(claims, propriete):
    """Les valeurs principales d'une propriété d'un élément de Wikidata (les déclarations écartées en moins)."""
    sorties = []
    for declaration in claims.get(propriete) or []:
        try:
            if declaration.get("rank") == "deprecated":
                continue
            sorties.append(declaration["mainsnak"]["datavalue"]["value"])
        except (KeyError, TypeError, AttributeError):
            continue
    return sorties


def _fiche_wikidata(ref, telecharger):
    ident = ref.split(":", 1)[1]
    if not re.fullmatch(r"Q\d+", ident):
        return None
    demande = lambda ids, props: _json(telecharger(WIKIDATA + urllib.parse.urlencode({  # noqa: E731
        "action": "wbgetentities", "ids": ids, "props": props, "languages": "fr|en", "sitefilter": "frwiki|enwiki",
        "format": "json"}), 4 * 1024 * 1024, 8) or b"")
    lu = demande(ident, "claims|labels|descriptions|sitelinks")
    try:
        element = lu["entities"][ident]
        claims = element.get("claims") or {}
    except (KeyError, TypeError, AttributeError):
        return None
    texte = lambda champ: next((str(element[champ][l]["value"]) for l in ("fr", "en")  # noqa: E731
                                if isinstance((element.get(champ) or {}).get(l), dict) and element[champ][l].get("value")), "")
    fiche = {"nom": texte("labels")[:120], "description": "", "studio": "", "editeur": "", "sortie": "", "genres": [], "images": {}}
    # studio (P178), éditeur (P123), genres (P136) : des éléments, dont il faut lire le nom
    voulus = {"studio": [v.get("id") for v in _valeurs(claims, "P178") if isinstance(v, dict)][:2],
              "editeur": [v.get("id") for v in _valeurs(claims, "P123") if isinstance(v, dict)][:2],
              "genres": [v.get("id") for v in _valeurs(claims, "P136") if isinstance(v, dict)][:4]}
    ids = [i for liste in voulus.values() for i in liste if re.fullmatch(r"Q\d+", str(i or ""))]
    noms = {}
    if ids:
        try:
            for cle, e in ((demande("|".join(dict.fromkeys(ids)), "labels") or {}).get("entities") or {}).items():
                noms[cle] = next((str(e["labels"][l]["value"]) for l in ("fr", "en") if isinstance((e.get("labels") or {}).get(l), dict)), "")
        except (TypeError, AttributeError, KeyError):
            noms = {}
    nommes = lambda cle: [noms[i] for i in voulus[cle] if noms.get(i)]  # noqa: E731
    fiche["studio"], fiche["editeur"] = ", ".join(nommes("studio"))[:120], ", ".join(nommes("editeur"))[:120]
    fiche["genres"] = [g[:1].upper() + g[1:] for g in nommes("genres")]
    # sortie (P577) : la plus ancienne
    dates = []
    for v in _valeurs(claims, "P577"):
        m = re.match(r"\+?(\d{4})-(\d{2})-(\d{2})", str(v.get("time") if isinstance(v, dict) else ""))
        if m:
            precision = int(v.get("precision") or 9)
            dates.append((m.group(1), m.group(2) if precision >= 10 else 0, m.group(3) if precision >= 11 else 0))
    if dates:
        fiche["sortie"] = date_lisible(*min(dates, key=lambda d: (int(d[0]), int(d[1]) or 13, int(d[2]) or 32)))
    # la description : le début de l'article de Wikipédia, en français sinon en anglais
    liens = element.get("sitelinks") or {}
    for langue in ("fr", "en"):
        titre = (liens.get(langue + "wiki") or {}).get("title") if isinstance(liens.get(langue + "wiki"), dict) else ""
        if not titre:
            continue
        resume = _json(telecharger(WIKIPEDIA.format(langue=langue) + urllib.parse.quote(str(titre).replace(" ", "_"), safe=""), 1024 * 1024, 8) or b"")
        if resume and resume.get("extract"):
            fiche["description"] = fiches.texte_propre(resume["extract"])
            break
    if not fiche["description"]:
        fiche["description"] = texte("descriptions")[:1].upper() + texte("descriptions")[1:]
    # une image (P18), proposée comme bannière : ce n'est presque jamais une jaquette
    fichier = next((v for v in _valeurs(claims, "P18") if isinstance(v, str)), "")
    if fichier:
        fiche["images"]["banniere"] = COMMONS + urllib.parse.quote(fichier.replace(" ", "_"), safe="") + "?width=920"
    return fiche


def _completer(connue, telecharger):
    """Complète une fiche qui n'a que le nom (et des images) avec ce que Wikidata dit du jeu de ce nom."""
    try:
        memes = [c for c in de_wikidata(connue.get("nom", ""), telecharger) or [] if images.meme_jeu(connue.get("nom", ""), c["nom"])]
        trouvee = _fiche_wikidata(memes[0]["ref"], telecharger) if memes else None
    except Exception:
        trouvee = None
    if not trouvee:
        return connue
    vues = dict(trouvee.get("images") or {}, **(connue.get("images") or {}))
    return dict(trouvee, **{c: v for c, v in connue.items() if v and c != "images"}, images=vues)


# ------------------------------------------------------------------ chercher partout, lire une fiche
def _de_steam(terme, telecharger):
    trouves = images.steam_candidats(terme, telecharger, 6)
    if trouves is None:
        return None
    return [{"ref": f"steam:{c['id']}", "id": c["id"], "nom": c["nom"], "image": c["image"], "source": SOURCES["steam"], "detail": ""} for c in trouves]


def candidats(terme, telecharger=None, maxi=10):
    """Les jeux qui répondent à ce nom, toutes sources confondues : [{"ref", "nom", "image", "source", "detail",
    "id" (Steam seulement, sinon 0)}]. Le nom exact d'abord ; un même jeu trouvé à plusieurs endroits n'est
    montré qu'une fois (Steam d'abord : c'est la source la plus complète). None si aucune source n'a répondu."""
    terme = re.sub(r"[®™©]", "", str(terme)).strip()[:120]
    if len(terme) < 2:
        return []
    telecharger = telecharger or images._telecharger
    sources = [lambda: _de_steam(terme, telecharger), lambda: de_bnet(terme), lambda: de_gog(terme, telecharger),
               lambda: de_wikidata(terme, telecharger)]
    reponses = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(sources)) as ensemble:
        for tache in [ensemble.submit(s) for s in sources]:
            try:
                reponses.append(tache.result(timeout=20))
            except Exception:           # une source en panne ne doit pas cacher les autres
                reponses.append(None)
    if all(r is None for i, r in enumerate(reponses) if i != 1) and not reponses[1]:
        return None                     # aucune source du réseau n'a répondu, et la table livrée n'a rien
    trouves, vus = [], set()
    for r in reponses:
        for c in r or []:
            cle = " ".join(m for m in images.mots(c["nom"]) if m not in images._EDITIONS) or c["nom"].lower()
            if cle in vus:
                continue
            vus.add(cle)
            trouves.append(dict(c, id=int(c.get("id") or 0)))
    trouves.sort(key=lambda c: not images.meme_jeu(terme, c["nom"]))
    return trouves[:maxi]


def fiche(ref, telecharger=None):
    """Ce qu'on sait du jeu trouvé hors de Steam : {"nom", "description", "studio", "editeur", "sortie", "genres",
    "images": {type: adresse}}. None si la source ne le connaît pas, False si elle n'a pas répondu."""
    telecharger = telecharger or images._telecharger
    source = str(ref).split(":", 1)[0]
    try:
        if source == "bnet":
            trouvee = dict(_connus.get(ref) or {}) or None
            if trouvee:                 # la table n'a que le nom et la jaquette : le reste vient de Wikipédia
                trouvee = _completer(trouvee, telecharger)
        elif source == "gog":
            trouvee = dict(_connus.get(ref) or {}) or None       # tout vient de la recherche ; GOG n'y donne pas de description
        elif source == "wikidata":
            if not re.fullmatch(r"wikidata:Q\d+", str(ref)):
                return None
            trouvee = _fiche_wikidata(ref, telecharger)
            if trouvee is None:
                return False
        else:
            return None
    except Exception:
        return False
    if not trouvee:
        return None
    complete = dict(fiches.VIDE, nom="", images={})
    complete.update({c: v for c, v in trouvee.items() if v})
    complete["description"] = html.unescape(str(complete["description"]))
    return complete
