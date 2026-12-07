"""Les logiciels Windows de la recherche du Magasin.

La liste (windows.tsv) vient du catalogue public de winget, le gestionnaire de paquets de Microsoft : un
nom, un identifiant, une version. L'installateur, lui, n'est jamais dans la liste : au moment d'installer, on
lit la fiche du logiciel dans le dépôt public de winget (github.com/microsoft/winget-pkgs), qui donne
l'adresse officielle de l'installateur chez son éditeur et son empreinte. Le fichier téléchargé est comparé
à cette empreinte avant d'être confié à l'outil de compatibilité.

Rien ici ne dit qu'un logiciel marchera : c'est l'outil de compatibilité qui donne son estimation.

Sans Qt. `python3 windows.py --construire index.db windows.tsv` refait la liste depuis la base du catalogue
(Public/index.db dans source2.msix).
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(ICI, "windows.tsv")
AGENT = "AetherOS"
DEPOT = "microsoft/winget-pkgs"
FICHES = "https://raw.githubusercontent.com/" + DEPOT + "/master/"
DOSSIERS = "https://api.github.com/repos/" + DEPOT + "/contents/"
PREFIXE = "winget:"                       # devant l'identifiant, dans les fiches du Magasin
# ce que l'outil de compatibilité sait lancer ; le reste (paquets du Microsoft Store, archives) est refusé
TYPES = {"exe": ".exe", "nullsoft": ".exe", "inno": ".exe", "burn": ".exe", "portable": ".exe",
         "msi": ".msi", "wix": ".msi"}
ARCHITECTURES = {"x64": 3, "x86": 2, "neutral": 1}
FICHE_MAXI = 2 << 20
# ceux que le rayon des launchers propose déjà, avec la bonne méthode
A_NOUS = {"Valve.Steam", "Blizzard.BattleNet", "ElectronicArts.EADesktop", "ElectronicArts.Origin", "Ubisoft.Connect",
          "RockstarGames.Launcher", "EpicGames.EpicGamesLauncher", "GOG.Galaxy"}
# ceux dont on sait qu'ils refusent Linux : inutile de les faire télécharger
BLOQUES = [(r"^RiotGames\.(LeagueOfLegends|Valorant)\b", "son anti-triche (Riot Vanguard) refuse Linux."),
           (r"^FACEITLTD\.", "l'anti-triche FACEIT refuse Linux."),
           (r"^Roblox\.Roblox$", "Roblox refuse de démarrer hors de Windows.")]
LANGUE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,})?$")


class Refus(Exception):
    """Ce logiciel ne peut pas être installé d'ici ; le message se montre tel quel."""


# ------------------------------------------------------------------ la liste
_liste = None


def liste(chemin=None):
    """[{"id", "nom", "court", "version", "editeur", "mots", "fr"}] ; vide si le fichier manque."""
    global _liste
    if _liste is not None and chemin is None:
        return _liste
    lue = []
    try:
        with open(chemin or LISTE, encoding="utf-8") as f:
            for ligne in f:
                c = ligne.rstrip("\n").split("\t")
                if len(c) >= 7 and c[0] and not c[0].startswith("#"):
                    lue.append({"id": c[0], "nom": c[1], "court": c[2], "version": c[3], "editeur": c[4],
                                "mots": c[5].split(), "fr": c[6]})
    except OSError:
        pass
    if chemin is None:
        _liste = lue
    return lue


def connu(ident):
    ident = ident[len(PREFIXE):] if ident.startswith(PREFIXE) else ident
    return next((l for l in liste() if l["id"] == ident), None)


def bloque(ident):
    """Pourquoi ce logiciel ne peut pas marcher sous Linux, ou ''."""
    return next((raison for motif, raison in BLOQUES if re.search(motif, ident)), "")


def _latin(mot):
    return all(ord(c) < 0x250 for c in mot)


def construire(base, sortie):
    """Refait windows.tsv depuis la base du catalogue. Les variantes d'une même fiche (une par langue, paquets
    du Microsoft Store) ne sont pas gardées ; quand une variante française existe, sa version est notée."""
    import sqlite3
    c = sqlite3.connect("file:" + urllib.parse.quote(os.path.abspath(base)) + "?mode=ro", uri=True)
    paquets = {i: (r, nom or i, court or "", version or "") for r, i, nom, court, version
               in c.execute("select rowid, id, name, moniker, latest_version from packages") if i}
    mots, editeurs = {}, {}
    for rang, mot in c.execute("select m.package, t.tag from tags2_map m join tags2 t on t.rowid = m.tag"):
        if _latin(mot) and len(mot) <= 24:
            mots.setdefault(rang, []).append(mot.lower())
    for editeur, rang in c.execute("select norm_publisher, package from norm_publishers2"):
        editeurs.setdefault(rang, editeur)
    lignes = []
    for ident in sorted(paquets, key=str.lower):
        rang, nom, court, version = paquets[ident]
        tete, _, queue = ident.rpartition(".")
        if queue.upper() in ("MSIX", "APPX") or re.search(r"\((MSIX|APPX)\)", nom, re.I):
            continue
        if tete in paquets and LANGUE.match(queue):
            continue
        nom = re.sub(r"\s*\((?:[a-z]{2,3}(?:-[A-Za-z]{2,4})?|x64|x86|64-bit|32-bit)\)\s*$", "", nom).strip() or ident
        propres = [re.sub(r"[\t\n\r]", " ", str(v)) for v in
                   (ident, nom, court, version, editeurs.get(rang, ""), " ".join(sorted(set(mots.get(rang, [])))[:12]),
                    paquets.get(ident + ".fr", ("", "", "", ""))[3])]
        lignes.append("\t".join(propres))
    with open(sortie, "w", encoding="utf-8") as f:
        f.write("# Logiciels Windows connus du catalogue winget : identifiant, nom, nom court, version, éditeur, mots, version française\n")
        f.write("\n".join(lignes) + "\n")
    return len(lignes)


# ------------------------------------------------------------------ la fiche du logiciel dans le dépôt
def dossier(ident):
    """Où ce logiciel range ses fiches dans le dépôt : « Mozilla.Firefox » -> manifests/m/Mozilla/Firefox."""
    morceaux = ident.split(".")
    if not ident or any(not re.fullmatch(r"[A-Za-z0-9+_\-]+", m) for m in morceaux):
        raise Refus("Ce logiciel porte un identifiant que le Magasin ne sait pas lire.")
    return "manifests/" + ident[0].lower() + "/" + "/".join(morceaux)


def _cle_version(v):
    return [(0, int(m), "") if m.isdigit() else (1, 0, m.lower()) for m in re.findall(r"\d+|[A-Za-z]+", v)]


def plus_recente(noms, ident, connus=()):
    """La plus récente des versions parmi les dossiers d'un logiciel ; ses variantes (Firefox/ESR) n'en sont pas."""
    variantes = {c.lower() for c in connus}
    versions = [n for n in noms if n and n[0].isdigit() and (ident + "." + n).lower() not in variantes]
    return max(versions, key=_cle_version) if versions else ""


def lire_fiche(texte):
    """(réglages communs, [installateurs]) d'une fiche « installer » de winget. Seules les valeurs simples
    sont lues ; c'est tout ce qu'il faut pour choisir un installateur."""
    communs, installateurs, courant, retrait, dans = {}, [], None, 0, False
    for ligne in texte.splitlines():
        if not ligne.strip() or ligne.lstrip().startswith("#"):
            continue
        marge = len(ligne) - len(ligne.lstrip(" "))
        corps = ligne.strip()
        if marge == 0 and not corps.startswith("- "):
            dans = corps.rstrip() == "Installers:"
            courant = None
            if not dans:
                cle, sep, valeur = corps.partition(":")
                if sep and valeur.strip():
                    communs[cle.strip()] = _valeur(valeur)
            continue
        if not dans:
            continue
        if corps.startswith("- ") and (courant is None or marge <= retrait):
            courant, retrait = {}, marge
            installateurs.append(courant)
            corps, marge = corps[2:].strip(), marge + 2
        elif courant is None or marge != retrait + 2:
            continue                                   # une valeur plus profonde (options, dépendances)
        cle, sep, valeur = corps.partition(":")
        if sep and valeur.strip() and not corps.startswith("- "):
            courant[cle.strip()] = _valeur(valeur)
    return communs, installateurs


def _valeur(brute):
    v = brute.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return re.sub(r"\s+#.*$", "", v)


def choisir(communs, installateurs):
    """L'installateur à prendre : pour processeur Intel/AMD 64 bits de préférence, d'un type que l'outil de
    compatibilité sait lancer, en français s'il y a le choix. Refus si aucun ne convient."""
    mieux, note_mieux, vus = None, -1, set()
    for i in installateurs:
        genre = (i.get("InstallerType") or communs.get("InstallerType") or "").lower()
        archi = (i.get("Architecture") or "").lower()
        adresse = i.get("InstallerUrl") or ""
        empreinte = (i.get("InstallerSha256") or "").lower()
        vus.add(genre or "?")
        if genre not in TYPES or archi not in ARCHITECTURES:
            continue
        if not re.match(r"https?://[^\s/]+/", adresse) or not re.fullmatch(r"[0-9a-f]{64}", empreinte):
            continue
        langue = (i.get("InstallerLocale") or communs.get("InstallerLocale") or "").lower()
        note = ARCHITECTURES[archi] * 100 + (20 if langue.startswith("fr") else 10 if not langue or langue.startswith("en") else 0) \
            + (5 if (i.get("Scope") or communs.get("Scope") or "").lower() != "machine" else 0) + (2 if TYPES[genre] == ".exe" else 0)
        if note > note_mieux:
            mieux, note_mieux = {"url": adresse, "sha256": empreinte, "type": genre, "suffixe": TYPES[genre], "archi": archi}, note
    if mieux:
        return mieux
    if vus & {"msix", "appx", "msstore"}:
        raise Refus("ce logiciel n'existe que pour le Microsoft Store, qu'AetherOS ne sait pas ouvrir.")
    if vus & {"zip"}:
        raise Refus("ce logiciel est distribué en archive, sans installateur. Téléchargez-le chez son éditeur, "
                    "extrayez-le dans Fichiers, puis ouvrez son programme.")
    raise Refus("aucun installateur pour ce type de PC dans sa fiche.")


def _lire(adresse, ouvrir=None, maxi=FICHE_MAXI):
    demande = urllib.request.Request(adresse, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json, text/plain, */*"})
    with (ouvrir or urllib.request.urlopen)(demande, timeout=30) as r:
        return r.read(maxi + 1)[:maxi].decode("utf-8", "replace")


def installateur(ident, ouvrir=None):
    """Ce qu'il faut télécharger pour ce logiciel : {"url", "sha256", "suffixe", "version", "id", "nom"}.
    La version la plus récente du dépôt, sinon celle de notre liste. Refus avec un message à montrer."""
    fiche = connu(ident)
    if not fiche:
        raise Refus("ce logiciel n'est plus dans la liste du Magasin.")
    voulu = fiche["id"] + ".fr" if fiche["fr"] else fiche["id"]
    connue = fiche["fr"] or fiche["version"]
    base = dossier(voulu)
    versions = []
    try:
        contenu = json.loads(_lire(DOSSIERS + urllib.parse.quote(base), ouvrir))
        noms = [e.get("name", "") for e in contenu if isinstance(e, dict) and e.get("type") == "dir"]
        recente = plus_recente(noms, voulu, (l["id"] for l in liste() if l["id"].lower().startswith(voulu.lower() + ".")))
        if recente:
            versions.append(recente)
    except (OSError, ValueError):
        pass                                           # liste des versions illisible : on prend celle qu'on connaît
    if connue and connue not in versions:
        versions.append(connue)
    erreur = None
    for version in versions:
        if not re.fullmatch(r"[A-Za-z0-9+_.\-]+", version) or ".." in version:
            continue
        adresse = FICHES + urllib.parse.quote(f"{base}/{version}/{voulu}.installer.yaml")
        try:
            communs, installateurs = lire_fiche(_lire(adresse, ouvrir))
        except urllib.error.HTTPError as e:
            erreur = e
            continue
        except OSError as e:
            raise Refus(f"la fiche du logiciel n'a pas pu être lue ({getattr(e, 'reason', e)}). Vérifiez la connexion.")
        if (communs.get("PackageIdentifier") or voulu).lower() != voulu.lower():
            continue
        choix = choisir(communs, installateurs)
        choix.update(version=version, id=fiche["id"], nom=fiche["nom"])
        return choix
    if isinstance(erreur, urllib.error.HTTPError) and erreur.code in (403, 429):
        raise Refus("le catalogue a reçu trop de demandes depuis cette connexion. Réessayez dans une heure.")
    raise Refus("sa fiche est introuvable dans le catalogue.")


# ------------------------------------------------------------------ le téléchargement
def nom_fichier(choix):
    """Un nom de fichier sûr pour l'installateur : celui de l'adresse s'il est lisible, sinon l'identifiant."""
    brut = urllib.parse.unquote(urllib.parse.urlparse(choix["url"]).path.rsplit("/", 1)[-1])
    propre = re.sub(r"[^A-Za-z0-9._+\-]", "_", brut).strip("._")
    if not propre.lower().endswith(choix["suffixe"]) or len(propre) > 96:
        propre = re.sub(r"[^A-Za-z0-9._+\-]", "_", choix["id"]) + "-" + re.sub(r"[^A-Za-z0-9._+\-]", "_", choix["version"]) + choix["suffixe"]
    return propre


def telecharger(choix, arrivee, avance=None, ouvrir=None, arret=None):
    """Télécharge l'installateur dans `arrivee` et le compare à l'empreinte de sa fiche. Rend son chemin.
    Un fichier qui ne correspond pas est supprimé : Refus."""
    os.makedirs(arrivee, exist_ok=True)
    cible = os.path.join(arrivee, nom_fichier(choix))
    partiel = cible + ".part"
    somme = hashlib.sha256()
    demande = urllib.request.Request(choix["url"], headers={"User-Agent": AGENT})
    try:
        with (ouvrir or urllib.request.urlopen)(demande, timeout=60) as r:
            total, fait = int(r.headers.get("Content-Length") or 0), 0
            libre = _place(arrivee)
            if total and libre and total + (200 << 20) > libre:
                raise Refus("il n'y a pas assez de place sur le disque pour le télécharger.")
            with open(partiel, "wb") as f:
                while True:
                    if arret and arret():
                        raise Refus("téléchargement arrêté.")
                    bloc = r.read(1 << 18)
                    if not bloc:
                        break
                    f.write(bloc)
                    somme.update(bloc)
                    fait += len(bloc)
                    if avance and total:
                        avance(min(99, fait * 100 // total))
    except urllib.error.HTTPError as e:
        _oter(partiel)
        raise Refus(f"le site de l'éditeur a refusé le téléchargement (erreur {e.code}).")
    except (OSError, ValueError) as e:
        _oter(partiel)
        raise Refus(f"le téléchargement a échoué ({getattr(e, 'reason', e)}).")
    except Refus:
        _oter(partiel)
        raise
    if somme.hexdigest() != choix["sha256"]:
        _oter(partiel)
        raise Refus("le fichier reçu n'est pas celui que décrit le catalogue (empreinte différente). "
                    "Il a été supprimé, rien n'a été lancé.")
    os.replace(partiel, cible)
    return cible


def _place(dossier_):
    try:
        s = os.statvfs(dossier_)
        return s.f_bavail * s.f_frsize
    except OSError:
        return 0


def _oter(chemin):
    try:
        os.remove(chemin)
    except OSError:
        pass


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--construire":
        print(construire(sys.argv[2], sys.argv[3]), "logiciels")
    else:
        sys.exit("usage : windows.py --construire index.db windows.tsv")
