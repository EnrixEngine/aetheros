"""Les comptes des lanceurs Windows (Ubisoft Connect, EA App, Battle.net) : la session gardée après la connexion, et
les jeux que le compte possède, demandés à l'éditeur.

Pourquoi : ces lanceurs ne laissent plus lire la liste des jeux du compte sur le disque (le cache d'Ubisoft
Connect est chiffré depuis 2026, vu sur le PC d'Enrix). On fait donc comme Playnite et Lutris : la personne se
connecte une fois sur la vraie page de l'éditeur, dans une fenêtre à nous (aetheros_compte.py), et on garde la
session que la page obtient, jamais le mot de passe, qu'AetherOS ne voit pas.

Ce qui est gardé, par lanceur, dans ~/.local/share/aetheros/comptes/<lanceur>/ (dossier lisible par la
personne seule) :
  session.json   la session (jetons d'Ubisoft ; cookies de connexion d'EA), comme un navigateur la garde ;
  jeux.json      la dernière liste des jeux du compte, pour que la bibliothèque s'affiche sans attendre.
  navigateur/    pour Battle.net seulement : les cookies de sa page de compte, gardés par la vue web comme
                 dans un navigateur, pour pouvoir relire la liste plus tard sans retaper le mot de passe.

Les adresses et les requêtes sont celles que Lutris emploie (lutris/util/ubisoft/client.py,
lutris/services/ea_app.py, relus en décembre 2026) : ce ne sont pas des interfaces publiées par les éditeurs,
elles peuvent changer. Rien ici n'a pu être essayé avec un vrai compte depuis l'atelier : les essais passent
par de fausses réponses (voir t_comptes.py).
"""
import json
import os
import shutil
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HOME = os.path.expanduser("~")
DOSSIER = os.path.join(HOME, ".local/share/aetheros/comptes")
NAVIGATEUR = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/130.0.0.0 Safari/537.36")
FRAICHEUR = 3600            # la liste des jeux est redemandée au bout d'une heure
DELAI = 20

# Ubisoft Connect : l'application « Club » du site, celle que la page de connexion sert
UBI_APP = "82b650c0-6cb3-40c0-9f41-25a53b62b206"
UBI_GENOME = "42d07c95-9914-4450-8b38-267c4e462b21"
UBI_PRET = "https://connect.ubisoft.com/ready"
UBI_CONNEXION = (f"https://connect.ubisoft.com/login?appId={UBI_APP}&genomeId={UBI_GENOME}&lang=fr-FR"
                 "&nextUrl=https:%2F%2Fconnect.ubisoft.com%2Fready")
UBI_SESSIONS = "https://public-ubiservices.ubi.com/v3/profiles/sessions"
UBI_JEUX = "https://public-ubiservices.ubi.com/v1/profiles/me/uplay/graphql"
UBI_REQUETE = ("query AllGames { viewer { id ...ownedGamesList } } "
               "fragment gameProps on Game { id spaceId name coverUrl backgroundUrl bannerUrl } "
               "fragment ownedGameProps on Game { ...gameProps viewer { meta { id ownedPlatformGroups { id name type } } } } "
               "fragment ownedGamesList on User { ownedGames: games(filterBy: {isOwned: true}) "
               "{ totalCount nodes { ...ownedGameProps } } }")

# EA App
EA_CONNEXION = "https://www.ea.com/login"
EA_JETON = ("https://accounts.ea.com/connect/auth?client_id=ORIGIN_JS_SDK&response_type=token"
            "&redirect_uri=nucleus:rest&prompt=none")
EA_API = "https://service-aggregation-layer.juno.ea.com/graphql"
EA_POSSEDES = """query getEntitlements($limit: Int, $next: String) {
  me { ownedGameProducts(locale: "DEFAULT", entitlementEnabled: true, storefronts: [EA],
                         type: [DIGITAL_FULL_GAME, PACKAGED_FULL_GAME], platforms: [PC],
                         paging: {limit: $limit, next: $next}) {
    next
    items { originOfferId product { baseItem { gameType } } }
  } }
}"""
EA_FICHES = """query getOffers($offerIds: [String!]!) {
  legacyOffers(offerIds: $offerIds, locale: "DEFAULT") { offerId: id contentId }
  gameProducts(offerIds: $offerIds, locale: "DEFAULT") { items {
    id originOfferId gameSlug
    baseItem { title keyArt { largestImage { path } } packArt { largestImage { path } } }
  } }
}"""

# Battle.net : pas de jeton à garder. Une fois connectée, la page du compte sait donner la liste des jeux ; on
# la lit dans la fenêtre même, comme le fait Playnite (BattleNetAccountClient.cs).
BNET_COMPTE = "https://account.battle.net/"
BNET_ACCUEILS = ("/", "/overview")                  # où la page du compte arrive une fois connectée
BNET_RECONNEXION = "https://account.battle.net/oauth2/authorization/account-settings"
BNET_JEUX = "https://account.battle.net/api/games-and-subs"
BNET_CLASSIQUES = "https://account.battle.net/api/classic-games"

# ce que la fenêtre de connexion et la bibliothèque ont besoin de savoir de chaque lanceur. « lectures » : les
# adresses que la fenêtre lit elle-même après la connexion (la liste des jeux vient de là, pas d'un jeton).
LANCEURS = {
    "ubisoft": {"nom": "Ubisoft Connect", "connexion": UBI_CONNEXION, "hotes": ("connect.ubisoft.com",)},
    "eaapp": {"nom": "EA App", "connexion": EA_CONNEXION, "hotes": ("www.ea.com",)},
    "battlenet": {"nom": "Battle.net", "connexion": BNET_COMPTE, "hotes": ("account.battle.net",),
                  "lectures": (BNET_JEUX, BNET_CLASSIQUES), "accueils": BNET_ACCUEILS, "reconnexion": BNET_RECONNEXION},
}


JOURNAL = os.path.join(HOME, ".cache/aetheros/comptes.log")


def noter(texte):
    """Une ligne dans le journal des comptes (~/.cache/aetheros/comptes.log), pour comprendre à distance ce qui
    coince chez quelqu'un. On n'y écrit jamais un jeton, un cookie ni une adresse avec ses paramètres : seulement
    des hôtes, des chemins, des codes de réponse et des noms de champs."""
    try:
        os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
        if os.path.exists(JOURNAL) and os.path.getsize(JOURNAL) > 200_000:
            os.replace(JOURNAL, JOURNAL + ".1")
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(texte).replace("\n", " ")[:400] + "\n")
    except OSError:
        pass


def sans_parametres(adresse):
    """L'adresse réduite à son hôte et son chemin : les paramètres peuvent porter un jeton."""
    return str(adresse).split("?", 1)[0].split("#", 1)[0][:200]


class Expiree(Exception):
    """L'éditeur n'accepte plus la session gardée : il faut se reconnecter."""


class Injoignable(Exception):
    """Pas de réponse utilisable de l'éditeur : réseau coupé, panne, ou réponse qui a changé de forme."""


# --- réseau : un seul point de passage, que les essais remplacent

def _envoyer(methode, adresse, entetes, corps=None, delai=DELAI, ancien_tls=False):
    """→ (code HTTP, octets reçus). « ancien_tls » accepte un serveur qui négocie à l'ancienne (voir ea_jeton)."""
    contexte = None
    if ancien_tls:
        contexte = ssl.create_default_context()
        contexte.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    requete = urllib.request.Request(adresse, data=corps, method=methode, headers=entetes)
    try:
        with urllib.request.urlopen(requete, timeout=delai, context=contexte) as reponse:
            return reponse.status, reponse.read(16 << 20)
    except urllib.error.HTTPError as err:
        return err.code, err.read(1 << 20)


ENVOYER = _envoyer


def _appel(methode, adresse, entetes, corps=None, **plus):
    """→ (code, réponse JSON ou None). Une panne de réseau lève Injoignable."""
    entetes = dict(entetes)
    donnees = None
    if corps is not None:
        donnees = json.dumps(corps).encode("utf-8")
        entetes.setdefault("Content-Type", "application/json")
    elif methode in ("POST", "PUT"):
        donnees = b""
    try:
        code, brut = ENVOYER(methode, adresse, entetes, donnees, **plus)
    except (urllib.error.URLError, OSError, ValueError) as err:
        cause = getattr(err, "reason", err)
        noter(f"{methode} {sans_parametres(adresse)} : pas de réponse ({type(cause).__name__} {cause})")
        panne = Injoignable(str(cause) or type(cause).__name__)
        panne.tls = isinstance(cause, ssl.SSLError)         # liaison chiffrée refusée : voir ea_jeton
        raise panne from err
    try:
        lu = json.loads(brut.decode("utf-8", "replace")) if brut else None
    except ValueError:
        lu = None
    # ce que l'éditeur dit quand il refuse : son code et son message d'erreur, jamais le contenu d'une réponse acceptée
    refus = ""
    if isinstance(lu, dict) and (code >= 400 or lu.get("error") or lu.get("errors")):
        refus = " " + json.dumps({k: lu[k] for k in ("errorCode", "message", "error", "error_description", "errors") if k in lu},
                                 ensure_ascii=False)[:240]
    noter(f"{methode} {sans_parametres(adresse)} -> {code}, {len(brut or b'')} octets"
          + (", pas du JSON" if lu is None and brut else "") + refus)
    return code, lu


# --- ce qui est gardé sur le disque

def _dossier(lanceur):
    if lanceur not in LANCEURS:
        raise ValueError(f"launcher inconnu : {lanceur}")
    return os.path.join(DOSSIER, lanceur)


def _lire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            lu = json.load(f)
        return lu if isinstance(lu, dict) else None
    except (OSError, ValueError):
        return None


def _ecrire(chemin, contenu):
    """Écrit d'un coup, dans un fichier que la personne seule peut lire."""
    dossier = os.path.dirname(chemin)
    os.makedirs(dossier, mode=0o700, exist_ok=True)
    for d in (DOSSIER, dossier):
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
    descripteur = os.open(chemin + ".part", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descripteur, "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False, indent=1)
    os.replace(chemin + ".part", chemin)


def session(lanceur):
    """La session gardée pour ce lanceur, ou None si personne ne s'y est connecté."""
    return _lire(os.path.join(_dossier(lanceur), "session.json"))


def garder(lanceur, sess):
    _ecrire(os.path.join(_dossier(lanceur), "session.json"), sess)


def oublier(lanceur):
    """Se déconnecter : la session et la liste gardées sont effacées."""
    shutil.rmtree(_dossier(lanceur), ignore_errors=True)


def gardes(lanceur):
    """La dernière liste des jeux du compte : {"quand", "compte", "jeux": [...], "expiree"} ou None."""
    lu = _lire(os.path.join(_dossier(lanceur), "jeux.json"))
    if lu is not None and not isinstance(lu.get("jeux"), list):
        lu["jeux"] = []
    return lu


def etat(lanceur):
    """Où en est le compte de ce lanceur : connecté ou non, à quel nom, et si la session a expiré."""
    sess, liste = session(lanceur), gardes(lanceur) or {}
    return {"connecte": bool(sess), "compte": str((sess or {}).get("nom") or liste.get("compte") or ""),
            "expiree": bool(sess) and bool(liste.get("expiree")), "quand": liste.get("quand", 0)}


def a_actualiser(lanceur, maintenant=None):
    """Vrai quand on est connecté et que la liste gardée a plus d'une heure (ou n'existe pas encore)."""
    maintenant = time.time() if maintenant is None else maintenant
    if not session(lanceur) or LANCEURS[lanceur].get("lectures"):      # liste lue par la fenêtre : pas d'ici
        return False
    liste = gardes(lanceur)
    if liste and liste.get("expiree"):          # il faut se reconnecter : redemander n'y changerait rien
        return False
    return not liste or maintenant - float(liste.get("quand") or 0) > FRAICHEUR


def actualiser(lanceur, maintenant=None):
    """Redemande à l'éditeur les jeux du compte et garde la liste. Lève Expiree (à reconnecter) ou Injoignable.
    Une session expirée est notée dans la liste gardée, qui reste montrée telle qu'elle était."""
    maintenant = time.time() if maintenant is None else maintenant
    sess = session(lanceur)
    if not sess:
        raise Expiree("pas de session")
    avant = json.dumps(sess, sort_keys=True)
    chemin = os.path.join(_dossier(lanceur), "jeux.json")
    if lanceur not in ("ubisoft", "eaapp"):
        raise Injoignable("la liste de ce launcher se relit en rouvrant sa fenêtre de connexion")
    try:
        jeux = {"ubisoft": ubisoft_jeux, "eaapp": ea_jeux}[lanceur](sess, maintenant)
    except Expiree as err:
        noter(f"{lanceur} : session refusée ({err}), à reconnecter")
        ancienne = gardes(lanceur) or {"quand": 0, "compte": str(sess.get("nom") or ""), "jeux": []}
        ancienne["expiree"] = True
        _ecrire(chemin, ancienne)
        raise
    finally:
        if json.dumps(sess, sort_keys=True) != avant:        # jetons renouvelés en chemin
            garder(lanceur, sess)
    liste = {"quand": int(maintenant), "compte": str(sess.get("nom") or ""), "jeux": jeux}
    _ecrire(chemin, liste)
    noter(f"{lanceur} : {len(jeux)} jeux du compte gardés")
    return liste


def garder_jeux(lanceur, jeux, compte="", maintenant=None):
    """Garde une liste de jeux lue par la fenêtre de connexion elle-même (Battle.net)."""
    liste = {"quand": int(time.time() if maintenant is None else maintenant), "compte": str(compte or ""), "jeux": jeux}
    _ecrire(os.path.join(_dossier(lanceur), "jeux.json"), liste)
    noter(f"{lanceur} : {len(jeux)} jeux du compte gardés")
    return liste


# --- Battle.net

_TABLE_BNET = None


def battlenet_table():
    """Les jeux de Battle.net : numéro donné par la page du compte, code que le lanceur comprend, nom, jaquette
    (battlenet.json, repris de la table de Playnite, BattleNetGames.cs)."""
    global _TABLE_BNET
    if _TABLE_BNET is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "battlenet.json"), encoding="utf-8") as f:
                _TABLE_BNET = [x for x in json.load(f) if isinstance(x, dict) and x.get("produit")]
        except (OSError, ValueError):
            _TABLE_BNET = []
    return _TABLE_BNET


def battlenet_depuis_pages(textes):
    """Les jeux du compte Battle.net, à partir du texte des deux pages lues par la fenêtre ({adresse: texte}).
    Lève ValueError si la première n'est pas la liste attendue, c'est-à-dire si on n'est pas connecté.
    Un jeu que la table ne connaît pas est gardé sous son nom : on ne saura pas le lancer, mais il est montré."""
    lu = json.loads(textes.get(BNET_JEUX) or "")
    if not isinstance(lu, dict) or not isinstance(lu.get("gameAccounts"), list):
        raise ValueError("pas la liste des jeux")
    table = battlenet_table()
    jeux, vus = [], set()

    def ajouter(fiche, ident, nom):
        ident = str(fiche["produit"] if fiche else ident)
        if ident not in vus:
            vus.add(ident)
            jeux.append({"id": ident, "nom": str(fiche["nom"] if fiche else nom).strip(), "image": (fiche or {}).get("image", ""),
                         "fond": "", "connu": bool(fiche)})
    for compte in lu["gameAccounts"]:
        if not isinstance(compte, dict) or not (compte.get("titleId") or compte.get("localizedGameName")):
            continue
        fiche = next((x for x in table if x.get("api") and x["api"] == compte.get("titleId")), None)
        if fiche or compte.get("localizedGameName"):
            ajouter(fiche, f"t{compte.get('titleId')}", compte.get("localizedGameName"))
    try:
        classiques = json.loads(textes.get(BNET_CLASSIQUES) or "").get("classicGames") or []
    except (ValueError, AttributeError):
        classiques = []
    # les jeux classiques n'ont pas de numéro : on reconnaît Warcraft III et Diablo II à leur icône, le second
    # exemplaire étant l'extension (même règle que Playnite)
    for motif, base, extension in (("warcraft-iii", "W3C", "W3CX"), ("diablo-ii", "D2", "D2X")):
        trouves = [c for c in classiques if isinstance(c, dict) and motif in str(c.get("regionalGameFranchiseIconFilename") or "")]
        for produit in ([base] if trouves else []) + ([extension] if len(trouves) > 1 else []):
            ajouter(next((x for x in table if x["produit"] == produit), None), produit, produit)
    for c in classiques:
        icone = str((c or {}).get("regionalGameFranchiseIconFilename") or "") if isinstance(c, dict) else ""
        if isinstance(c, dict) and c.get("localizedGameName") and "warcraft-iii" not in icone and "diablo-ii" not in icone:
            ajouter(None, "c-" + "".join(ch for ch in str(c["localizedGameName"]).lower() if ch.isalnum())[:40], c["localizedGameName"])
    return jeux


# --- Ubisoft Connect

def _instant(texte):
    """« 2026-12-07T02:44:59.19Z » → secondes depuis 1970, 0 si illisible."""
    try:
        return datetime.strptime(str(texte)[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def _ubi_session(reponse, maintenant, sess=None):
    """Range dans la session ce que la page de connexion ou le serveur des sessions a donné."""
    sess = {} if sess is None else sess
    for cle in ("ticket", "sessionId", "userId"):
        if reponse.get(cle):
            sess[cle] = str(reponse[cle])
    if reponse.get("rememberMeTicket"):
        sess["rememberMeTicket"] = str(reponse["rememberMeTicket"])
    if reponse.get("nameOnPlatform") or reponse.get("username"):
        sess["nom"] = str(reponse.get("nameOnPlatform") or reponse.get("username"))
    fin, heure = _instant(reponse.get("expiration")), _instant(reponse.get("serverTime"))
    if fin and heure:                       # la durée vient du serveur, l'horloge du PC peut être fausse
        sess["expire"] = int(maintenant + (fin - heure))
    elif fin:
        sess["expire"] = int(fin)
    elif "expire" not in sess:
        sess["expire"] = int(maintenant + 900)
    return sess


def ubisoft_depuis_page(valeurs, maintenant=None):
    """La session, à partir de ce que la page de connexion a rangé chez elle une fois la personne connectée :
    les textes JSON de PRODloginData, PRODrememberMe et PRODlastProfile (ou None). None tant qu'il n'y a pas
    de ticket, c'est-à-dire tant que la connexion n'est pas finie."""
    maintenant = time.time() if maintenant is None else maintenant
    reuni = {}
    for texte in valeurs or []:
        try:
            lu = json.loads(texte) if isinstance(texte, str) else texte
        except ValueError:
            continue
        if isinstance(lu, dict):
            for cle, valeur in lu.items():
                if valeur not in (None, "") and cle not in reuni:
                    reuni[cle] = valeur
    if not reuni.get("ticket") or not reuni.get("sessionId"):
        return None
    return _ubi_session(reuni, maintenant)


def _ubi_entetes(sess, autorisation=None):
    return {"Authorization": autorisation or f"Ubi_v1 t={sess.get('ticket', '')}", "Ubi-AppId": UBI_APP,
            "Ubi-SessionId": str(sess.get("sessionId", "")), "User-Agent": NAVIGATEUR, "Accept": "application/json",
            "Origin": "https://connect.ubisoft.com", "Referer": "https://connect.ubisoft.com/"}


def ubisoft_renouveler(sess, maintenant=None):
    """Prolonge la session : par son ticket tant qu'il vaut encore, sinon par le ticket « se souvenir de moi ».
    Lève Expiree quand aucun des deux n'est accepté."""
    maintenant = time.time() if maintenant is None else maintenant
    essais = [("PUT", f"Ubi_v1 t={sess.get('ticket', '')}", None)] if sess.get("ticket") else []
    if sess.get("rememberMeTicket"):
        essais.append(("POST", f"rm_v1 t={sess['rememberMeTicket']}", {"rememberMe": True}))
    panne = None
    for methode, autorisation, corps in essais:
        try:
            code, lu = _appel(methode, UBI_SESSIONS, _ubi_entetes(sess, autorisation), corps)
        except Injoignable as err:
            panne = err
            continue
        if code == 200 and isinstance(lu, dict) and lu.get("ticket"):
            return _ubi_session(lu, maintenant, sess)
        if code >= 500:
            panne = Injoignable(f"Ubisoft a répondu {code}")
    if panne:
        raise panne
    raise Expiree("Ubisoft n'accepte plus la session")


def _ubi_possedes(sess):
    code, lu = _appel("POST", UBI_JEUX, _ubi_entetes(sess),
                      {"operationName": "AllGames", "variables": {"owned": True}, "query": UBI_REQUETE})
    if code in (401, 403):
        raise Expiree(f"Ubisoft a répondu {code}")
    try:
        noeuds = lu["data"]["viewer"]["ownedGames"]["nodes"]
    except (KeyError, TypeError):
        noter("Ubisoft : liste des jeux d'une forme inattendue, champs reçus : "
              + (", ".join(sorted(map(str, lu))) if isinstance(lu, dict) else type(lu).__name__))
        raise Injoignable(f"réponse d'Ubisoft inattendue ({code})") from None
    return noeuds if isinstance(noeuds, list) else []


def _sur_pc(noeud):
    """Vrai quand le jeu est possédé sur PC. Sans indication de plateforme, on le garde."""
    try:
        groupes = noeud["viewer"]["meta"]["ownedPlatformGroups"]
    except (KeyError, TypeError):
        return True
    genres = []
    for groupe in groupes or []:
        for plateforme in (groupe if isinstance(groupe, list) else [groupe]):
            if isinstance(plateforme, dict) and plateforme.get("type"):
                genres.append(str(plateforme["type"]).upper())
    return not genres or "PC" in genres


def ubisoft_jeux(sess, maintenant=None):
    """Les jeux PC du compte Ubisoft : [{"id" (identifiant d'espace), "nom", "image", "fond"}]."""
    maintenant = time.time() if maintenant is None else maintenant
    if float(sess.get("expire") or 0) - 60 < maintenant:
        ubisoft_renouveler(sess, maintenant)
    try:
        noeuds = _ubi_possedes(sess)
    except Expiree:
        ubisoft_renouveler(sess, maintenant)
        noeuds = _ubi_possedes(sess)
    jeux, vus = [], set()
    for n in noeuds:
        if not isinstance(n, dict) or not n.get("name") or not _sur_pc(n):
            continue
        ident = str(n.get("spaceId") or n.get("id") or "")
        if not ident or ident in vus:
            continue
        vus.add(ident)
        jeux.append({"id": ident, "nom": str(n["name"]).strip(), "image": str(n.get("coverUrl") or ""),
                     "fond": str(n.get("backgroundUrl") or n.get("bannerUrl") or "")})
    return jeux


# --- EA App

def _cookies_pour(cookies, hote, maintenant):
    """L'en-tête Cookie pour cet hôte, à partir des cookies gardés à la connexion."""
    paires = {}
    for c in cookies or []:
        domaine = str(c.get("domaine", "")).lstrip(".").lower()
        if not domaine or not (hote == domaine or hote.endswith("." + domaine)):
            continue
        if c.get("expire") and float(c["expire"]) < maintenant:
            continue
        paires[str(c.get("nom", ""))] = str(c.get("valeur", ""))
    return "; ".join(f"{nom}={valeur}" for nom, valeur in paires.items() if nom)


def ea_jeton(sess, maintenant=None):
    """Demande à EA un jeton d'accès avec les cookies de la connexion. Lève Expiree quand EA redemande de se
    connecter. Le serveur des comptes d'EA a longtemps négocié à l'ancienne (Lutris, ticket 4235) : si la
    liaison est refusée pour cette raison, on la refait en l'acceptant, pour ce serveur seulement."""
    maintenant = time.time() if maintenant is None else maintenant
    cookies = _cookies_pour(sess.get("cookies"), "accounts.ea.com", maintenant)
    if not cookies:
        raise Expiree("pas de cookies de connexion EA")
    entetes = {"Cookie": cookies, "User-Agent": NAVIGATEUR, "Accept": "application/json"}
    try:
        code, lu = _appel("GET", EA_JETON, entetes)
    except Injoignable as err:
        if not getattr(err, "tls", False):
            raise
        code, lu = _appel("GET", EA_JETON, entetes, ancien_tls=True)
    if isinstance(lu, dict) and lu.get("access_token"):
        sess["jeton"] = str(lu["access_token"])
        try:
            duree = float(lu.get("expires_in") or 0)
        except (TypeError, ValueError):
            duree = 0
        sess["jeton_expire"] = int(maintenant + (duree if duree > 0 else 900))
        return sess["jeton"]
    if code >= 500:
        raise Injoignable(f"EA a répondu {code}")
    raise Expiree("EA redemande la connexion")


def _ea_api(sess, requete, variables=None):
    jeton = sess.get("jeton", "")
    code, lu = _appel("POST", EA_API, {"Authorization": f"Bearer {jeton}", "AuthToken": jeton, "X-AuthToken": jeton,
                                       "User-Agent": NAVIGATEUR, "Accept": "application/json"},
                      {"query": requete, "variables": variables or {}})
    if code in (401, 403):
        raise Expiree(f"EA a répondu {code}")
    if not isinstance(lu, dict) or not isinstance(lu.get("data"), dict):
        raise Injoignable(f"réponse d'EA inattendue ({code})")
    if lu.get("errors") and not any(lu["data"].values()):
        texte = json.dumps(lu["errors"])[:300]
        if "auth" in texte.lower() or "token" in texte.lower():
            raise Expiree(texte)
        raise Injoignable(texte)
    return lu["data"]


def _ea_tout(sess):
    """Les offres possédées (jeux de base), puis leurs fiches, par paquets de cent."""
    offres, variables = [], {"limit": 100}
    for _ in range(50):
        page = (_ea_api(sess, EA_POSSEDES, variables).get("me") or {}).get("ownedGameProducts") or {}
        for e in page.get("items") or []:
            base = ((e or {}).get("product") or {}).get("baseItem") or {}
            if e.get("originOfferId") and base.get("gameType") == "BASE_GAME":
                offres.append(str(e["originOfferId"]))
        if not page.get("next"):
            break
        variables = {"limit": 100, "next": page["next"]}
    jeux, vus = [], set()
    for debut in range(0, len(offres), 100):
        d = _ea_api(sess, EA_FICHES, {"offerIds": offres[debut:debut + 100]})
        produits = [p for p in ((d.get("gameProducts") or {}).get("items") or []) if isinstance(p, dict)]
        par_offre = {p.get("originOfferId"): p for p in produits if p.get("originOfferId")}
        par_ident = {p.get("id"): p for p in produits if p.get("id")}
        for ancienne in d.get("legacyOffers") or []:
            if not isinstance(ancienne, dict) or not ancienne.get("offerId"):
                continue
            offre, contenu = ancienne["offerId"], ancienne.get("contentId")
            produit = par_offre.get(offre) or (contenu and par_ident.get(contenu)) or par_ident.get(offre)
            base = (produit or {}).get("baseItem") or {}
            ident = str(contenu or offre)
            if not base.get("title") or ident in vus:
                continue
            vus.add(ident)

            def image(genre):
                return str(((base.get(genre) or {}).get("largestImage") or {}).get("path") or "")
            jeux.append({"id": ident, "offre": str(offre), "nom": str(base["title"]).strip(),
                         "image": image("packArt"), "fond": image("keyArt")})
    return jeux


def ea_jeux(sess, maintenant=None):
    """Les jeux PC du compte EA : [{"id" (identifiant de contenu, celui que l'EA App lance), "offre", "nom",
    "image", "fond"}]."""
    maintenant = time.time() if maintenant is None else maintenant
    if not sess.get("jeton") or float(sess.get("jeton_expire") or 0) - 60 < maintenant:
        ea_jeton(sess, maintenant)
    try:
        jeux = _ea_tout(sess)
    except Expiree:
        ea_jeton(sess, maintenant)
        jeux = _ea_tout(sess)
    if not sess.get("nom"):
        try:
            joueur = (_ea_api(sess, "query{me{player{pd psd displayName}}}").get("me") or {}).get("player") or {}
            if joueur.get("displayName"):
                sess["nom"] = str(joueur["displayName"])
        except (Expiree, Injoignable):
            pass
    return jeux
