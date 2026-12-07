"""Le coffre des mots de passe : un fichier KeePass (.kdbx), lu et écrit par KeePassXC lui-même.

C'est KeePassXC qui chiffre, déchiffre et enregistre : nous pilotons sa commande « keepassxc-cli », sans sa
fenêtre. À l'ouverture, deux choses partent avec le mot de passe du coffre, donné sur l'entrée standard
(jamais sur la ligne de commande, que les autres programmes peuvent lire) :

    keepassxc-cli export -f xml coffre.kdbx     tout le contenu, lu une fois, gardé en mémoire
    keepassxc-cli open coffre.kdbx              une séance qui reste ouverte et reçoit les changements

Le mot de passe du coffre n'est pas gardé ensuite : la séance tient le coffre ouvert, et verrouiller la
ferme. Chaque changement (ajouter, modifier, déplacer, supprimer) est une commande de la séance, que
KeePassXC enregistre aussitôt dans le fichier.

Ce que la commande de KeePassXC impose (essayé avec la version 2.7.6) :
  - une fiche se désigne par son chemin « /Dossier/Nom » : pas de « / » dans un nom, et un seul nom par dossier ;
    sans le « / » du début, un nom seul désigne la première fiche de ce nom dans tout le coffre (« rm Banque »
    emporte « Jeux/Banque » s'il n'y en a pas à la racine) : nous l'écrivons donc toujours ;
  - « edit » ne sait pas vider un champ : pour cela la fiche est mise à la corbeille du coffre et récrite ;
  - dans les notes, « \\n » est lu comme un saut de ligne ;
  - une fiche supprimée va à la corbeille du coffre ; supprimée de la corbeille, elle l'est pour de bon.

Sans Qt.
"""
import base64
import datetime
import os
import re
import secrets
import select
import shutil
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

ENV = dict(os.environ, LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")      # ses messages en anglais, pour les reconnaître
CORBEILLE = "Recycle Bin"           # le nom que KeePassXC donne à la corbeille qu'il crée (sous ENV)
CHAMPS = {"Title": "titre", "UserName": "identifiant", "Password": "mdp", "URL": "url", "Notes": "notes"}
DELAI = 40                          # secondes laissées à KeePassXC pour une commande (il rechiffre à chaque fois)
QUESTION = re.compile(r"(?:^|\n)(?:Enter|Repeat) [^\n]*password[^\n]*: $")      # KeePassXC demande un mot de passe
SYMBOLES = "!#$%&*+-=?@^_~"
SEMBLABLES = "O0oIl1|"


class Erreur(Exception):
    """Ce qui a empêché l'opération, dit pour la personne."""


def commande():
    return shutil.which("keepassxc-cli") or ""


def _une_fois(arguments, entree, delai=DELAI):
    """Une commande de KeePassXC qui lit ses mots de passe sur l'entrée standard : (code, sortie, erreurs)."""
    cli = commande()
    if not cli:
        raise Erreur("KeePassXC n'est pas installé sur ce système.")
    try:
        p = subprocess.run([cli] + arguments, input=entree.encode(), capture_output=True, timeout=delai, env=ENV)
    except subprocess.TimeoutExpired:
        raise Erreur("KeePassXC ne répond pas.") from None
    except OSError as e:
        raise Erreur(f"KeePassXC ne se lance pas : {e.strerror or e}.") from None
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def _refus(texte):
    """Le message de KeePassXC traduit pour la personne."""
    if "Invalid credentials" in texte or "HMAC mismatch" in texte:
        return "Mot de passe du coffre incorrect."
    if "Failed to open database file" in texte or "does not exist" in texte or "No such file" in texte:
        return "Le fichier du coffre est introuvable ou illisible."
    if "Not a KeePass database" in texte or "Unsupported KeePass" in texte or "header" in texte.lower():
        return "Ce fichier n'est pas un coffre KeePass lisible."
    if "not found" in texte or "Could not find" in texte:
        return "Cette fiche ou ce dossier n'existe plus dans le coffre : rouvrez-le."
    if "lock" in texte.lower():
        return "Le coffre est déjà ouvert par un autre programme."
    return "KeePassXC a refusé : " + (texte.strip().splitlines() or ["raison inconnue"])[-1][:200]


# ------------------------------------------------------------------ mots de passe : force, génération
def force(mdp):
    """La force d'un mot de passe selon KeePassXC, en bits (0 si on ne sait pas)."""
    if not mdp or "\n" in mdp:
        return 0.0
    try:
        code, sortie, _ = _une_fois(["estimate"], mdp + "\n", 10)
    except Erreur:
        return 0.0
    m = re.search(r"Entropy\s+([\d.]+)", sortie)
    return float(m.group(1)) if code == 0 and m else 0.0


def niveau(bits):
    """Les seuils de KeePassXC : 0 trop faible, 1 faible, 2 bon, 3 excellent."""
    return 0 if bits < 40 else 1 if bits < 75 else 2 if bits < 100 else 3


def generer(longueur=20, majuscules=True, chiffres=True, symboles=True, lisible=False):
    """Un mot de passe tiré au hasard, avec au moins un caractère de chaque famille choisie. `lisible` écarte
    les caractères qui se confondent (O et 0, l et 1)."""
    familles = ["abcdefghijklmnopqrstuvwxyz"]
    if majuscules:
        familles.append("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    if chiffres:
        familles.append("0123456789")
    if symboles:
        familles.append(SYMBOLES)
    if lisible:
        familles = ["".join(c for c in f if c not in SEMBLABLES) for f in familles]
    longueur = max(len(familles), min(128, int(longueur)))
    tout = "".join(familles)
    lettres = [secrets.choice(f) for f in familles] + [secrets.choice(tout) for _ in range(longueur - len(familles))]
    for i in range(len(lettres) - 1, 0, -1):            # mélange, sans le hasard prévisible de random
        j = secrets.randbelow(i + 1)
        lettres[i], lettres[j] = lettres[j], lettres[i]
    return "".join(lettres)


# ------------------------------------------------------------------ créer, vérifier, lire
def creer(chemin, mdp):
    """Crée un coffre vide à cet endroit. Ne remplace jamais un fichier."""
    if not mdp or "\n" in mdp:
        raise Erreur("Il faut un mot de passe pour le coffre.")
    if os.path.lexists(chemin):
        raise Erreur("Un fichier existe déjà à cet endroit.")
    try:
        os.makedirs(os.path.dirname(chemin) or ".", mode=0o700, exist_ok=True)
    except OSError as e:
        raise Erreur(f"Dossier du coffre impossible à créer : {e.strerror or e}.") from None
    # -t : KeePassXC règle la dérivation de la clé pour qu'une ouverture demande environ une seconde ici
    code, sortie, erreurs = _une_fois(["db-create", "-q", "-t", "1000", "-p", chemin], f"{mdp}\n{mdp}\n", 120)
    if code != 0 or not os.path.isfile(chemin):
        raise Erreur(_refus(erreurs or sortie))
    try:
        os.chmod(chemin, 0o600)
    except OSError:
        pass


def verifier(chemin, mdp):
    """Vrai si ce mot de passe ouvre ce coffre."""
    if not mdp or "\n" in mdp:
        return False
    code, _, _ = _une_fois(["ls", "-q", chemin], mdp + "\n")
    return code == 0


def _instant(texte):
    """Une date du fichier (secondes depuis l'an 1, en base 64 ; ou date ISO des anciens coffres) -> secondes Unix."""
    texte = (texte or "").strip()
    if not texte:
        return 0
    try:
        if "T" in texte:
            return int(datetime.datetime.fromisoformat(texte.replace("Z", "+00:00")).timestamp())
        secondes = int.from_bytes(base64.b64decode(texte)[:8], "little")
        return secondes - 62135596800          # du 1er janvier de l'an 1 au 1er janvier 1970
    except (ValueError, OverflowError):
        return 0


def analyser(xml):
    """Le contenu d'un export de KeePassXC : {"nom", "corbeille", "dossiers", "fiches"}. Une fiche :
    {"cle": chemin, "dossier", "titre", "identifiant", "mdp", "url", "notes", "modifie", "mdp_depuis", "corbeille",
    "riche", "fige"}. `mdp_depuis` : depuis quand le mot de passe a sa valeur actuelle (lu dans l'historique que
    KeePassXC garde à chaque changement). `riche` : pièces jointes, code à usage unique ou champs en plus, que nous ne montrons pas mais que
    KeePassXC garde ; `fige` : la commande de KeePassXC ne peut pas la désigner (dit pourquoi)."""
    try:
        racine = ET.fromstring(xml)
    except ET.ParseError:
        raise Erreur("KeePassXC a rendu un contenu illisible.") from None
    meta = racine.find("Meta")
    nom = (meta.findtext("DatabaseName") or "") if meta is not None else ""
    corbeille_id = (meta.findtext("RecycleBinUUID") or "") if meta is not None else ""
    actif = meta is None or (meta.findtext("RecycleBinEnabled") or "True") == "True"
    tete = racine.find("Root/Group")
    dossiers, fiches, corbeille = [], [], ""

    def descendre(groupe, chemin, dedans):
        nonlocal corbeille
        for e in groupe.findall("Entry"):
            valeurs = {}
            for s in e.findall("String"):
                valeurs[s.findtext("Key") or ""] = s.findtext("Value") or ""
            titre = valeurs.get("Title", "")
            f = {CHAMPS[k]: valeurs.get(k, "") for k in CHAMPS}
            modifie = _instant(e.findtext("Times/LastModificationTime"))
            depuis = modifie                # on remonte l'historique tant que le mot de passe était déjà celui-là
            for ancienne in reversed(e.findall("History/Entry")):
                passe = next((x.findtext("Value") or "" for x in ancienne.findall("String") if x.findtext("Key") == "Password"), "")
                if passe != valeurs.get("Password", ""):
                    break
                depuis = _instant(ancienne.findtext("Times/LastModificationTime")) or depuis
            f.update(cle=f"{chemin}/{titre}" if chemin else titre, dossier=chemin,
                     modifie=modifie, mdp_depuis=depuis, corbeille=dedans,
                     riche=bool(e.findall("Binary")) or any(k not in CHAMPS for k in valeurs), fige="")
            if "/" in titre:
                f["fige"] = "Son nom contient « / » : KeePassXC ne peut pas la modifier d'ici."
            elif not titre:
                f["fige"] = "Elle n'a pas de nom : KeePassXC ne peut pas la modifier d'ici."
            fiches.append(f)
        for g in groupe.findall("Group"):
            nom_g = g.findtext("Name") or ""
            sous = f"{chemin}/{nom_g}" if chemin else nom_g
            est_corbeille = actif and bool(corbeille_id) and (g.findtext("UUID") or "") == corbeille_id
            if est_corbeille:
                corbeille = sous
            elif not dedans:
                dossiers.append(sous)
            descendre(g, sous, dedans or est_corbeille)
    if tete is not None:
        descendre(tete, "", False)
    vus = set()
    obliques = {f["titre"].lstrip("/") for f in fiches if "/" in f["titre"]}      # un nom qui se lit comme un chemin
    for f in fiches:                # deux fiches au même chemin : la commande ne voit que la première
        if not f["fige"] and (f["cle"] in vus or f["cle"] in obliques):
            f["fige"] = "Une autre fiche porte le même nom dans ce dossier."
        vus.add(f["cle"])
    return {"nom": nom, "corbeille": corbeille, "dossiers": dossiers, "fiches": fiches}


def lire(chemin, mdp):
    """Tout le contenu du coffre (voir analyser). Le contenu en clair ne passe que par un tube, jamais par un fichier."""
    if not os.path.isfile(chemin):
        raise Erreur("Le fichier du coffre est introuvable.")
    code, sortie, erreurs = _une_fois(["export", "-q", "-f", "xml", chemin], mdp + "\n")
    if code != 0:
        raise Erreur(_refus(erreurs or sortie))
    return analyser(sortie)


# ------------------------------------------------------------------ la séance ouverte
def _mot(texte):
    """Un argument de la séance, entre guillemets (elle découpe sa ligne comme un terminal)."""
    return '"' + texte.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _ligne(texte):
    """Un champ d'une seule ligne : pas de retour à la ligne, pas de caractère de commande."""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(texte or "")).strip()


def _chemin(cle):
    """Le chemin d'une fiche ou d'un dossier pour la séance : complet, depuis la racine (voir en tête)."""
    return _mot("/" + cle.strip("/"))


def _notes(texte):
    """Des notes telles que KeePassXC les gardera (il perd les tabulations : nous en faisons des espaces)."""
    texte = str(texte or "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", texte).strip("\n")[:8000]


class Seance:
    """« keepassxc-cli open » : le coffre reste ouvert dans ce programme-là, et reçoit nos commandes."""

    def __init__(self, chemin, mdp):
        cli = commande()
        if not cli:
            raise Erreur("KeePassXC n'est pas installé sur ce système.")
        if not mdp or "\n" in mdp:
            raise Erreur("Mot de passe du coffre incorrect.")
        self._verrou = threading.Lock()
        try:
            self._p = subprocess.Popen([cli, "open", chemin], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, env=ENV, start_new_session=True)
        except OSError as e:
            raise Erreur(f"KeePassXC ne se lance pas : {e.strerror or e}.") from None
        self._invite = ""
        try:
            recu = self._lire_jusqua(lambda t: bool(QUESTION.search(t)), 15)
            if not QUESTION.search(recu):
                raise Erreur(_refus(recu))
            self._ecrire(mdp)
            recu = self._lire_jusqua(lambda t: t.endswith("> "), DELAI)
        except Erreur:
            self.fermer()
            raise
        if self._p.poll() is not None or not recu.endswith("> "):
            self.fermer()
            raise Erreur(_refus(recu))
        self._invite = recu.rsplit("\n", 1)[-1]         # « nom du coffre> » : ce qui termine chaque réponse

    def vivante(self):
        return self._p.poll() is None

    def _ecrire(self, ligne):
        try:
            self._p.stdin.write(ligne.encode() + b"\n")
            self._p.stdin.flush()
        except (OSError, ValueError):
            raise Erreur("KeePassXC s'est arrêté : rouvrez le coffre.") from None

    def _lire_jusqua(self, fini, delai):
        """Ce que KeePassXC écrit, jusqu'à ce que `fini` reconnaisse la fin (son invite, ou la demande d'un
        mot de passe) ; rendu aussi s'il s'arrête."""
        recu, limite = b"", time.monotonic() + delai
        sortie = self._p.stdout.fileno()
        while True:
            texte = recu.decode("utf-8", "replace")
            if fini(texte):
                return texte
            reste = limite - time.monotonic()
            if reste <= 0:
                raise Erreur("KeePassXC ne répond pas.")
            pret, _, _ = select.select([sortie], [], [], min(reste, 0.5))
            if pret:
                morceau = os.read(sortie, 65536)
                if not morceau:
                    return recu.decode("utf-8", "replace")
                recu += morceau
            elif self._p.poll() is not None:
                return recu.decode("utf-8", "replace")

    def _a_l_invite(self, texte):
        """KeePassXC a fini et attend la commande suivante (son invite, seule sur la dernière ligne)."""
        return texte == self._invite or texte.endswith("\n" + self._invite)

    def _repondu(self, texte):
        return self._a_l_invite(texte) or bool(QUESTION.search(texte))

    def _dire(self, ligne, secrets_=()):
        """Envoie une commande ; chaque mot de passe n'est donné que si KeePassXC le demande (sinon il le
        prendrait pour une commande). Rend sa réponse, sans l'écho de la commande."""
        with self._verrou:
            if not self.vivante():
                raise Erreur("Le coffre est verrouillé.")
            self._ecrire(ligne)
            recu = self._lire_jusqua(self._repondu, DELAI)
            for secret in secrets_:
                if self._a_l_invite(recu) or not QUESTION.search(recu):
                    break
                self._ecrire(secret)
                recu = self._lire_jusqua(self._repondu, DELAI)
            if not self._a_l_invite(recu):
                if self.vivante():          # une question que nous n'attendions pas : on ne répond pas au hasard
                    self._arreter()
                raise Erreur("KeePassXC s'est arrêté : rouvrez le coffre.")
            lignes = [l for l in recu[:-len(self._invite)].split("\n") if l.strip() and l.strip() != ligne.strip()
                      and not re.match(r"^(Enter|Repeat) .*password.*: ?$", l)]
            return "\n".join(lignes)

    def _faire(self, ligne, secrets_=()):
        """Une commande qui change le coffre : sa réponse commence par « Successfully », sinon c'est un refus."""
        reponse = self._dire(ligne, secrets_)
        dernier = (reponse.splitlines() or [""])[-1]
        if not dernier.startswith("Successfully"):
            raise Erreur(_refus(reponse))
        return dernier

    def ajouter(self, cle, identifiant, mdp, url, notes):
        options = [_mot("--username=" + identifiant)] if identifiant else []
        options += [_mot("--url=" + url)] if url else []
        options += [_mot("--notes=" + notes.replace("\n", "\\n"))] if notes else []
        self._faire("add " + " ".join(options + ["-p", "--", _chemin(cle)]), (mdp,))

    def modifier(self, cle, titre=None, identifiant=None, mdp=None, url=None, notes=None):
        """Change les champs donnés (None : laissé). Un champ vide n'est pas pris par KeePassXC : voir Coffre."""
        options = [_mot("--title=" + titre)] if titre else []
        options += [_mot("--username=" + identifiant)] if identifiant else []
        options += [_mot("--url=" + url)] if url else []
        options += [_mot("--notes=" + notes.replace("\n", "\\n"))] if notes else []
        if not options and mdp is None:
            return
        self._faire("edit " + " ".join(options + (["-p"] if mdp is not None else []) + ["--", _chemin(cle)]),
                    (mdp,) if mdp is not None else ())

    def deplacer(self, cle, dossier):
        self._faire(f"mv -- {_chemin(cle)} {_chemin(dossier)}")

    def supprimer(self, cle):
        """« recyclee » (mise à la corbeille du coffre) ou « supprimee » (elle y était déjà : partie pour de bon)."""
        return "recyclee" if "recycled" in self._faire(f"rm -- {_chemin(cle)}") else "supprimee"

    def dossier(self, chemin):
        self._faire(f"mkdir -- {_chemin(chemin)}")

    def retirer_dossier(self, chemin):
        self._faire(f"rmdir -- {_chemin(chemin)}")

    def chemins(self):
        """Les chemins des fiches tels que KeePassXC les voit maintenant (avec leurs doublons)."""
        lignes = self._dire("ls -R -f").split("\n")
        return sorted(l for l in lignes if l and not l.endswith("/") and not l.endswith("[empty]"))

    def changer_mdp(self, nouveau):
        if not nouveau or "\n" in nouveau:
            raise Erreur("Il faut un mot de passe pour le coffre.")
        self._faire("db-edit -p", (nouveau, nouveau))

    def _arreter(self):
        try:
            self._p.kill()
        except OSError:
            pass

    def fermer(self):
        """Verrouille : KeePassXC s'arrête, le coffre n'est plus ouvert nulle part. Une commande en cours
        finit d'abord : « quit » envoyé pendant qu'il attend un mot de passe serait pris pour ce mot de passe."""
        libre = self._verrou.acquire(timeout=DELAI)
        try:
            if self._p.poll() is None:
                try:
                    if not libre:
                        raise OSError
                    self._p.stdin.write(b"quit\n")
                    self._p.stdin.flush()
                    self._p.wait(timeout=3)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    self._arreter()
        finally:
            if libre:
                self._verrou.release()
        try:
            self._p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        for tube in (self._p.stdin, self._p.stdout):
            try:
                tube.close()
            except (OSError, ValueError):
                pass


# ------------------------------------------------------------------ le coffre ouvert : séance et contenu
class Coffre:
    """Le coffre déverrouillé : son contenu en mémoire, tenu à jour à chaque changement passé à KeePassXC."""

    def __init__(self, chemin, mdp):
        self.chemin = chemin
        resultat = {}

        def lecture():                  # la lecture et la séance déchiffrent chacune le coffre : en même temps
            try:
                resultat["contenu"] = lire(chemin, mdp)
            except Erreur as e:
                resultat["erreur"] = e
        fil = threading.Thread(target=lecture, daemon=True)
        fil.start()
        try:
            self._seance = Seance(chemin, mdp)
        except Erreur:
            fil.join()
            raise
        fil.join()
        if "erreur" in resultat:
            self._seance.fermer()
            raise resultat["erreur"]
        contenu = resultat["contenu"]
        self.nom = contenu["nom"]
        self.corbeille = contenu["corbeille"]
        self.dossiers = contenu["dossiers"]
        self.fiches = contenu["fiches"]
        self._empreinte = self._etat_fichier()

    # ---- état
    def ouvert(self):
        return self._seance is not None and self._seance.vivante()

    def _etat_fichier(self):
        try:
            s = os.stat(self.chemin)
            return s.st_mtime_ns, s.st_size
        except OSError:
            return None

    def verrouiller(self):
        if self._seance is not None:
            self._seance.fermer()
        self._seance = None
        for f in self.fiches:
            f["mdp"] = ""
        self.fiches, self.dossiers = [], []

    def fiche(self, cle):
        return next((f for f in self.fiches if f["cle"] == cle), None)

    def _avant(self):
        if not self.ouvert():
            raise Erreur("Le coffre est verrouillé.")
        if self._etat_fichier() != self._empreinte:     # un autre programme l'a récrit : notre copie est périmée
            self.verrouiller()
            raise Erreur("Le coffre a été changé par un autre programme : rouvrez-le.")

    def _apres(self):
        """Après un changement : le fichier est le nôtre, et KeePassXC voit bien les mêmes fiches que nous."""
        self._empreinte = self._etat_fichier()
        # (une fiche sans nom ou au nom fini par « / » n'apparaît pas dans sa liste : on ne la compte pas non plus)
        if self._seance.chemins() != sorted(f["cle"] for f in self.fiches if f["cle"] and not f["cle"].endswith("/")):
            self.verrouiller()
            raise Erreur("Le coffre ne correspond plus à ce qui est affiché : rouvrez-le.")

    def _libre(self, cle, sauf=None):
        return not any(f["cle"] == cle and f is not sauf for f in self.fiches)

    @staticmethod
    def _propre(valeurs):
        v = {"titre": _ligne(valeurs.get("titre"))[:200], "identifiant": _ligne(valeurs.get("identifiant"))[:400],
             "url": _ligne(valeurs.get("url"))[:2000], "notes": _notes(valeurs.get("notes")),
             "dossier": str(valeurs.get("dossier") or "").strip("/")}
        mdp = valeurs.get("mdp")
        v["mdp"] = None if mdp is None else str(mdp)
        if not v["titre"]:
            raise Erreur("Donnez un nom à la fiche.")
        if "/" in v["titre"]:
            raise Erreur("Le nom ne peut pas contenir « / ».")
        if v["mdp"] is not None and re.search(r"[\x00-\x1f\x7f]", v["mdp"]):
            raise Erreur("Le mot de passe ne peut pas contenir de retour à la ligne.")
        if "\\n" in v["notes"]:
            raise Erreur("Les notes ne peuvent pas contenir « \\n » : KeePassXC le lirait comme un saut de ligne.")
        return v

    def _assurer_dossier(self, dossier):
        """Crée le dossier s'il manque (un niveau après l'autre)."""
        if not dossier or dossier in self.dossiers:
            return
        if self.corbeille and (dossier == self.corbeille or dossier.startswith(self.corbeille + "/")):
            raise Erreur("On ne range pas une fiche dans la corbeille.")
        morceaux, fait = dossier.split("/"), ""
        for m in morceaux:
            if not m.strip():
                raise Erreur("Nom de dossier vide.")
            fait = f"{fait}/{m}" if fait else m
            if fait not in self.dossiers:
                self._seance.dossier(fait)
                self.dossiers.append(fait)

    # ---- changements
    def ajouter(self, valeurs):
        """Ajoute une fiche et rend sa clé."""
        self._avant()
        v = self._propre(valeurs)
        cle = f"{v['dossier']}/{v['titre']}" if v["dossier"] else v["titre"]
        if not self._libre(cle):
            raise Erreur("Une fiche porte déjà ce nom dans ce dossier.")
        self._assurer_dossier(v["dossier"])
        self._seance.ajouter(cle, v["identifiant"], v["mdp"] or "", v["url"], v["notes"])
        self.fiches.append({"cle": cle, "dossier": v["dossier"], "titre": v["titre"], "identifiant": v["identifiant"],
                            "mdp": v["mdp"] or "", "url": v["url"], "notes": v["notes"], "modifie": int(time.time()),
                            "mdp_depuis": int(time.time()), "corbeille": False, "riche": False, "fige": ""})
        self._apres()
        return cle

    def modifier(self, cle, valeurs):
        """Change une fiche et rend sa clé (elle change avec le nom ou le dossier)."""
        self._avant()
        f = self.fiche(cle)
        if f is None:
            raise Erreur("Cette fiche n'existe plus.")
        if f["fige"]:
            raise Erreur(f["fige"])
        if f["corbeille"]:
            raise Erreur("Remettez d'abord la fiche hors de la corbeille.")
        v = self._propre(dict(valeurs, dossier=valeurs.get("dossier", f["dossier"])))
        if v["mdp"] is None or v["mdp"] == f["mdp"]:
            v["mdp"] = None
        nouvelle = f"{v['dossier']}/{v['titre']}" if v["dossier"] else v["titre"]
        if nouvelle != cle and not self._libre(nouvelle, f):
            raise Erreur("Une fiche porte déjà ce nom dans ce dossier.")
        vide = [c for c in ("identifiant", "url", "notes") if f[c] and not v[c]]
        if vide:
            # KeePassXC ne vide pas un champ : la fiche part à la corbeille du coffre (rien n'est perdu) et
            # elle est récrite. Pas pour une fiche qui porte ce que nous ne savons pas récrire.
            if f["riche"]:
                raise Erreur("Cette fiche porte des pièces jointes ou des champs en plus : un champ ne peut pas y être vidé d'ici.")
            self._assurer_dossier(v["dossier"])
            self._seance.supprimer(cle)
            self._vers_corbeille(f)
            neuve = dict(v, mdp=f["mdp"] if v["mdp"] is None else v["mdp"])
            self._seance.ajouter(nouvelle, neuve["identifiant"], neuve["mdp"], neuve["url"], neuve["notes"])
            self.fiches.append({"cle": nouvelle, "dossier": v["dossier"], "titre": v["titre"], "identifiant": v["identifiant"],
                                "mdp": neuve["mdp"], "url": v["url"], "notes": v["notes"], "modifie": int(time.time()),
                                "mdp_depuis": int(time.time()), "corbeille": False, "riche": False, "fige": ""})
            self._apres()
            return nouvelle
        change = {c: v[c] for c in ("identifiant", "url", "notes") if v[c] != f[c]}
        if v["titre"] != f["titre"]:
            change["titre"] = v["titre"]
        if change or v["mdp"] is not None:
            self._seance.modifier(cle, mdp=v["mdp"], **change)
            f.update({c: v[c] for c in ("titre", "identifiant", "url", "notes")})
            if v["mdp"] is not None:
                f["mdp"], f["mdp_depuis"] = v["mdp"], int(time.time())
            f["cle"] = f"{f['dossier']}/{f['titre']}" if f["dossier"] else f["titre"]
            f["modifie"] = int(time.time())
        if v["dossier"] != f["dossier"]:
            self._assurer_dossier(v["dossier"])
            self._seance.deplacer(f["cle"], v["dossier"])
            f["dossier"], f["cle"] = v["dossier"], nouvelle
        self._apres()
        return f["cle"]

    def _vers_corbeille(self, f):
        if not self.corbeille:
            self.corbeille = CORBEILLE
        f["dossier"], f["corbeille"] = self.corbeille, True
        f["cle"] = f"{self.corbeille}/{f['titre']}"
        if not self._libre(f["cle"], f):
            f["fige"] = "Une autre fiche porte le même nom dans ce dossier."

    def supprimer(self, cle):
        """Met la fiche à la corbeille du coffre ; déjà dans la corbeille, elle est supprimée pour de bon."""
        self._avant()
        f = self.fiche(cle)
        if f is None:
            raise Erreur("Cette fiche n'existe plus.")
        if f["fige"]:
            raise Erreur(f["fige"])
        if self._seance.supprimer(cle) == "recyclee":
            self._vers_corbeille(f)
        else:
            self.fiches.remove(f)
            for autre in self.fiches:               # celle qui portait le même nom redevient la seule
                if autre["cle"] == cle and autre["fige"].startswith("Une autre fiche"):
                    autre["fige"] = ""
                    break
        self._apres()

    def restaurer(self, cle):
        """Remet une fiche de la corbeille à la racine du coffre et rend sa nouvelle clé."""
        self._avant()
        f = self.fiche(cle)
        if f is None or not f["corbeille"]:
            raise Erreur("Cette fiche n'est pas dans la corbeille.")
        if f["fige"]:
            raise Erreur(f["fige"])
        if not self._libre(f["titre"]):
            raise Erreur("Une fiche porte déjà ce nom hors de la corbeille : renommez-la d'abord.")
        self._seance.deplacer(cle, "")
        f["dossier"], f["corbeille"], f["cle"] = "", False, f["titre"]
        for autre in self.fiches:
            if autre["cle"] == cle and autre["fige"].startswith("Une autre fiche"):
                autre["fige"] = ""
                break
        self._apres()
        return f["cle"]

    def supprimer_dossier(self, chemin):
        """Retire un dossier vide (KeePassXC le range dans la corbeille du coffre, où il ne gêne plus)."""
        self._avant()
        chemin = chemin.strip("/")
        if chemin not in self.dossiers:
            raise Erreur("Ce dossier n'existe plus.")
        if any(d.startswith(chemin + "/") for d in self.dossiers) or any(f["dossier"] == chemin for f in self.fiches):
            raise Erreur("Ce dossier n'est pas vide.")
        self._seance.retirer_dossier(chemin)
        self.dossiers.remove(chemin)
        if not self.corbeille:
            self.corbeille = CORBEILLE
        self._apres()

    def changer_mdp(self, nouveau):
        self._avant()
        self._seance.changer_mdp(nouveau)
        self._empreinte = self._etat_fichier()


# ------------------------------------------------------------------ essai à la construction de l'image
def essai():
    """Un vrai coffre créé, rempli, changé et relu avec le keepassxc-cli installé, dans un dossier provisoire.
    Lancé à la construction d'AetherOS : si une version de KeePassXC répond autrement que prévu, l'image
    n'est pas publiée avec un coffre qui abîmerait des mots de passe."""
    import tempfile
    with tempfile.TemporaryDirectory() as dossier:
        chemin, mdp = os.path.join(dossier, "sous", "Essai du coffre.kdbx"), 'maître "clé" \\ $x é'
        creer(chemin, mdp)
        assert verifier(chemin, mdp) and not verifier(chemin, "faux"), "mot de passe du coffre"
        c = Coffre(chemin, mdp)

        def pareil(quoi):
            relu = lire(chemin, pareil.mdp)
            vue = lambda fiches: sorted((f["cle"], f["identifiant"], f["mdp"], f["url"], f["notes"], f["corbeille"]) for f in fiches)
            assert vue(relu["fiches"]) == vue(c.fiches) and sorted(relu["dossiers"]) == sorted(c.dossiers), quoi
        pareil.mdp = mdp
        try:
            a = c.ajouter({"titre": "Ma banque", "identifiant": 'jean "dit" l\'ancien', "mdp": 'pässwörd "q" \\ $x',
                           "url": "https://banque.example/?a=1&b=$HOME", "notes": "ligne 1\nligne 2 \"cité\""})
            b = c.ajouter({"titre": "-tiret", "identifiant": "-x", "mdp": "", "dossier": "Jeux/Lanceurs"})
            pareil("ajouter")
            a = c.modifier(a, {"titre": "Banque", "identifiant": "nouveau", "mdp": "rm -- /Jeux", "url": "", "notes": "une ligne"})
            pareil("modifier et vider un champ")
            c.ajouter({"titre": "Banque", "dossier": "Jeux", "mdp": "autre"})
            c.supprimer(a)                      # celle de la racine, pas celle de « Jeux » qui porte le même nom
            pareil("supprimer la bonne fiche")
            assert c.fiche("Jeux/Banque") is not None and not c.fiche("Jeux/Banque")["corbeille"], "fiche du même nom emportée"
            c.ajouter({"titre": "Banque", "mdp": "neuve"})
            b = c.modifier(b, {"titre": "-tiret", "identifiant": "-x", "dossier": ""})
            c.supprimer_dossier("Jeux/Lanceurs")
            pareil("déplacer, retirer un dossier vide")
            c.supprimer(b)
            c.restaurer(f"{c.corbeille}/-tiret")
            c.supprimer("-tiret")
            c.supprimer(f"{c.corbeille}/-tiret")
            pareil("corbeille : remettre, supprimer pour de bon")
            c.changer_mdp("autre mot de passe 42")
            pareil.mdp = "autre mot de passe 42"
            assert not verifier(chemin, mdp), "ancien mot de passe encore bon"
            c.ajouter({"titre": "Après", "mdp": "x"})
            pareil("après le changement de mot de passe")
        finally:
            c.verrouiller()
    return True


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--essai"]:
        try:
            essai()
        except (Erreur, AssertionError) as e:
            print(f"coffre : ESSAI RATÉ avec {commande() or 'keepassxc-cli absent'} : {e}")
            sys.exit(1)
        print("coffre : essai réussi avec", subprocess.run([commande(), "--version"], capture_output=True, text=True).stdout.strip())
