"""La recherche du Magasin : retrouver une application comme on la demande, pas seulement par son nom exact.

    - on cherche dans le nom, l'identifiant, les mots-clés, les catégories et le résumé, en français comme
      dans la langue d'origine (un résumé traduit ne cache plus les mots anglais, et l'inverse) ;
    - « navigateur », « montage vidéo », « mot de passe » trouvent aussi les fiches qui ne le disent qu'en
      anglais (table de synonymes, recherche.json) ;
    - une faute de frappe est tolérée quand le mot exact ne donne rien (« discrod », « firefx ») ;
    - les résultats sont classés : le nom exact, puis le début du nom, puis les mots-clés, puis le résumé ;
    - un logiciel Windows sans version Linux (Photoshop, Word…) amène ce qui le remplace.

Sans Qt, sans réseau : tout se fait sur le catalogue déjà lu.
"""
import json
import os
import re
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
VIDES = {"de", "du", "des", "le", "la", "les", "un", "une", "pour", "et", "a", "au", "aux", "en", "d", "l", "sur", "avec",
         "the", "for", "of", "and", "to", "app", "appli", "application", "applications", "logiciel", "logiciels", "programme"}
MARQUES = {"adobe", "microsoft", "ms", "windows"}          # devant le nom d'un logiciel Windows, ne compte pas
_tables = {}


def tables():
    """Synonymes, catégories dites en français, applications déjà dans AetherOS, équivalents des logiciels
    Windows (recherche.json)."""
    if not _tables:
        try:
            with open(os.path.join(ICI, "recherche.json"), encoding="utf-8") as f:
                lu = json.load(f)
        except (OSError, ValueError):
            lu = {}
        lu = lu if isinstance(lu, dict) else {}
        _tables["synonymes"] = {str(k): [str(x) for x in v] for k, v in (lu.get("synonymes") or {}).items() if isinstance(v, list)}
        _tables["categories"] = {str(k): str(v) for k, v in (lu.get("categories") or {}).items()}
        _tables["expressions"] = sorted(((str(k), str(v)) for k, v in (lu.get("expressions") or {}).items()), key=lambda e: -len(e[0]))
        _tables["systeme"] = [e for e in lu.get("systeme") or [] if isinstance(e, dict) and e.get("id") and e.get("nom")]
        _tables["equivalents"] = [e for e in lu.get("equivalents") or [] if isinstance(e, dict) and isinstance(e.get("noms"), list) and e["noms"]]
    return _tables


def mots(texte):
    """Un texte ramené à ses mots : minuscules, sans accents ; « Notepad++ » -> ["notepad"]."""
    texte = unicodedata.normalize("NFKD", str(texte or "").lower().replace("œ", "oe").replace("æ", "ae"))
    return re.findall(r"[a-z0-9]+", "".join(c for c in texte if unicodedata.category(c) != "Mn"))


def demande(texte):
    """Les mots utiles d'une recherche : sans les petits mots (« lecteur de musique » -> lecteur, musique), sauf
    s'il ne reste rien."""
    phrase = " " + " ".join(mots(texte)) + " "
    for dite, voulue in tables()["expressions"]:        # « mot de passe » se cherche comme « password »
        phrase = phrase.replace(f" {dite} ", f" {voulue} ")
    tous = phrase.split()
    utiles = [m for m in tous if m not in VIDES]
    return utiles or tous


EDITEURS = {"team", "the", "inc", "llc", "ltd", "gmbh", "project", "community", "contributors", "developers", "authors",
            "software", "foundation", "studio", "studios", "games", "labs", "org", "et", "al"}


def preparer(nom, autres=(), cles=(), resume="", categories=(), editeur=""):
    """Ce qu'on garde d'une fiche pour la chercher vite. `autres` : ses autres noms (langue d'origine,
    identifiant) ; `cles` : mots-clés ; `categories` : celles du catalogue (« WebBrowser »), dites aussi en
    français ; `editeur` : compte peu, et pas pour ses mots passe-partout (« team », « project »)."""
    dites = tables()["categories"]
    du_nom = mots(nom)
    a_cote = {m for a in autres for m in mots(a)} - set(du_nom)
    cles_m = {m for c in cles for m in mots(c)}
    for c in categories:
        cles_m.update(mots(c))
        cles_m.update(mots(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(c))))
        cles_m.update(mots(dites.get("".join(mots(c)), "")))
    return {"nom": tuple(du_nom), "autres": tuple(sorted(a_cote)), "cles": frozenset(cles_m - set(du_nom)),
            "resume": frozenset(mots(resume)) | (frozenset(mots(editeur)) - EDITEURS), "plein": " ".join(du_nom)}


def distance(a, b, maxi):
    """Nombre de fautes de frappe entre deux mots (lettre en trop, en moins, changée, deux lettres inversées),
    ou maxi + 1 dès qu'il y en a davantage."""
    if abs(len(a) - len(b)) > maxi:
        return maxi + 1
    avant, ligne = None, list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        suivante = [i]
        for j, cb in enumerate(b, 1):
            cout = min(ligne[j] + 1, suivante[j - 1] + 1, ligne[j - 1] + (ca != cb))
            if avant is not None and i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cout = min(cout, avant[j - 2] + 1)
            suivante.append(cout)
        if min(suivante) > maxi:
            return maxi + 1
        avant, ligne = ligne, suivante
    return ligne[-1]


def _tolerance(mot):
    return 0 if len(mot) < 4 else 1 if len(mot) < 8 else 2


def _un_mot(q, fiche, flou):
    """Ce que vaut ce mot de la recherche dans cette fiche (0 : absent)."""
    mieux = 0
    for rang, m in enumerate(fiche["nom"]):
        recul = min(rang, 3) * 4
        if m == q:
            mieux = max(mieux, 100 - recul)
        elif len(q) >= 2 and m.startswith(q):
            mieux = max(mieux, 72 - recul)
        elif len(q) >= 3 and q in m and len(m) - len(q) >= 2:      # « office » dans LibreOffice, pas « team » dans Steam
            mieux = max(mieux, 45)
    if mieux >= 72:
        return mieux
    for m in fiche["autres"]:
        if m == q:
            mieux = max(mieux, 62)
        elif len(q) >= 3 and m.startswith(q):
            mieux = max(mieux, 50)
    if q in fiche["cles"]:
        mieux = max(mieux, 36)
    elif len(q) >= 3 and mieux < 28 and any(m.startswith(q) for m in fiche["cles"]):
        mieux = 28
    if mieux < 22:
        if q in fiche["resume"]:
            mieux = 22
        elif len(q) >= 4 and any(m.startswith(q) for m in fiche["resume"]):
            mieux = 15
    if not mieux and flou:
        tolere = _tolerance(q)
        if tolere:
            for m in fiche["nom"] + fiche["autres"]:
                ecart = distance(q, m, tolere) if len(m) >= 4 else tolere + 1
                if ecart <= tolere:
                    mieux = max(mieux, 40 - 8 * ecart)
            if not mieux and any(len(m) >= 5 and distance(q, m, 1) <= 1 for m in fiche["cles"]):
                mieux = 12
    return mieux


def note(voulus, fiche, flou=False, poids=0):
    """La pertinence de cette fiche pour ces mots (0 : elle ne répond pas). Chaque mot doit s'y trouver, lui
    ou un de ses synonymes. Repères : 1000 pour un mot du nom, 720 pour son début, 360 pour un mot-clé, 220
    pour le résumé. `poids` : l'avantage d'une application connue (sélection du Magasin, éditeur vérifié), qui
    la fait passer devant une inconnue à pertinence voisine."""
    if not voulus:
        return 0
    synonymes = tables()["synonymes"]
    total = 0
    for q in voulus:
        vaut = _un_mot(q, fiche, flou)
        if vaut < 60:
            for autre in synonymes.get(q, ()):
                vaut = max(vaut, int(_un_mot(autre, fiche, False) * 0.8))
        if not vaut:
            return 0
        total += vaut
    phrase = " ".join(voulus)
    if phrase == fiche["plein"]:
        total += 80
    elif fiche["plein"].startswith(phrase):
        total += 15
    return total * 10 // len(voulus) + poids


def chercher(texte, fiches, limite=60, flou=True):
    """Les fiches qui répondent, les meilleures d'abord : (liste, proches). `fiches` : des triplets
    (fiche préparée, poids, ce qu'on rend). `proches` : vrai si rien ne répondait au mot exact et que la
    liste vient de la tolérance aux fautes de frappe (essayée seulement dans ce cas, et si `flou`)."""
    voulus = demande(texte)
    if not voulus:
        return [], False
    fiches = list(fiches)
    trouves = [(n, rendu) for prete, poids, rendu in fiches for n in (note(voulus, prete, False, poids),) if n]
    proches = False
    if not trouves and flou:
        trouves = [(n, rendu) for prete, poids, rendu in fiches for n in (note(voulus, prete, True, 0),) if n]
        proches = bool(trouves)
    trouves.sort(key=lambda t: -t[0])
    return [r for _, r in trouves[:limite]], proches


def designe(texte):
    """La recherche sans la marque posée devant un nom de logiciel : « Microsoft Word » -> « word »."""
    return _designe(texte)


def _designe(texte):
    tous = mots(texte)
    return " ".join([m for m in tous if m not in MARQUES] or tous)


def equivalent(texte):
    """Le logiciel Windows sans version Linux que cette recherche désigne, ou None :
    (son nom tel qu'on le dit, {"linux": [identifiants Flathub], "web": [services]}).
    Le nom doit être tapé en entier, à deux lettres ou une faute de frappe près : « photo » ne désigne pas
    Photoshop."""
    phrase = _designe(texte)
    if len(phrase) < 3:
        return None
    proche = None
    for e in tables()["equivalents"]:
        for ecrit, nom in [(n, n) for n in e["noms"]] + list((e.get("alias") or {}).items()):
            a = _designe(ecrit)
            if a == phrase:
                return nom, e
            if proche is None and len(phrase) >= 5 and ((a.startswith(phrase) and len(a) - len(phrase) <= 2)
                                                        or (len(a) >= 7 and a[0] == phrase[0]      # « torrent » n'est pas uTorrent
                                                            and distance(phrase, a, 1) <= 1)):
                proche = (nom, e)
    return proche
