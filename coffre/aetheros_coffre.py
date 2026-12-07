#!/usr/bin/python3
"""Mots de passe : le coffre local d'AetherOS (Qt Quick).

    aetheros-coffre [coffre.kdbx]

Les mots de passe sont gardés dans un fichier KeePass (.kdbx) chiffré, sur ce PC, sans compte ni serveur.
C'est KeePassXC qui chiffre et enregistre (voir moteur.py) ; ici, la fenêtre.

Ce que la fenêtre tient :
  - le mot de passe du coffre n'est pas gardé après l'ouverture, et rien n'est écrit en clair sur le disque ;
  - un mot de passe copié est marqué « secret » (l'historique du presse-papiers ne le retient pas) et il
    est effacé du presse-papiers après un délai réglable ;
  - le coffre se verrouille seul après un temps sans activité (réglable), quand l'écran se verrouille et
    quand le PC se met en veille ;
  - une seule fenêtre : la relancer ramène celle qui est ouverte ;
  - saisie automatique : l'identifiant et le mot de passe sont écrits dans la fenêtre où l'on était, par le
    portail du bureau (voir saisie.py), après l'accord que le bureau demande lui-même ;
  - un mot de passe resté le même trop longtemps (délai réglable) est proposé au changement.
"""
import datetime
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import moteur  # noqa: E402


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(ICI, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
HOME = os.path.expanduser("~")
REGLAGES = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "aetheros", "coffre.json")
COFFRE = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share"), "aetheros", "coffre",
                      "Mots de passe.kdbx")
FICHIERS = os.environ.get("AETHEROS_FICHIERS") or "/usr/bin/aetheros-fichiers"
# verrou : minutes sans activité avant de verrouiller ; efface : secondes avant d'effacer un mot de passe copié (0 : jamais)
# rappel : mois après lesquels on propose de changer un mot de passe (0 : jamais) ; entree : la saisie automatique
# finit par la touche Entrée ; jeton : l'accord du bureau pour la saisie automatique, retenu d'une fois sur l'autre
DEFAUT = {"chemin": "", "verrou": 5, "efface": 20, "rappel": 6, "entree": False, "jeton": "", "largeur": 1000, "hauteur": 660}
VERROUS = (1, 5, 15, 30, 0)
EFFACES = (10, 20, 45, 0)
RAPPELS = (3, 6, 12, 0)
MOIS_EN_SECONDES = 30.44 * 86400
CORBEILLE = "\x00corbeille"         # le « dossier » choisi quand on regarde la corbeille
A_CHANGER = "\x00changer"           # … ou les mots de passe à changer
SAISIE = os.path.join(ICI, "saisie.py")
NIVEAUX = ("Trop faible", "Faible", "Bon", "Excellent")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
FILTRES = [{"nom": "Coffres KeePass", "motifs": ["*.kdbx"]}, {"nom": "Tous les fichiers", "motifs": ["*"]}]
TOUT = [{"nom": "Tous les fichiers", "motifs": ["*"]}]


# ------------------------------------------------------------------ sans Qt
def proteger():
    """Ce programme tient des mots de passe en mémoire : pas d'image mémoire sur le disque s'il plante, et
    les autres programmes du compte ne peuvent pas lire sa mémoire."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ImportError, ValueError, OSError):
        pass
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)       # PR_SET_DUMPABLE, 0
    except (OSError, AttributeError):
        pass


def reglages():
    try:
        with open(REGLAGES, encoding="utf-8") as f:
            lu = json.load(f)
    except (OSError, ValueError):
        lu = {}
    r = dict(DEFAUT)
    if isinstance(lu, dict):
        for cle, defaut in DEFAUT.items():
            if type(lu.get(cle)) is type(defaut):
                r[cle] = lu[cle]
    if r["verrou"] not in VERROUS:
        r["verrou"] = DEFAUT["verrou"]
    if r["efface"] not in EFFACES:
        r["efface"] = DEFAUT["efface"]
    if r["rappel"] not in RAPPELS:
        r["rappel"] = DEFAUT["rappel"]
    r["largeur"], r["hauteur"] = max(760, min(6000, r["largeur"])), max(480, min(4000, r["hauteur"]))
    return r


def garder_reglages(r):
    try:
        os.makedirs(os.path.dirname(REGLAGES), exist_ok=True)
        with open(REGLAGES + ".part", "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        os.replace(REGLAGES + ".part", REGLAGES)
    except OSError:
        pass


def chemin_donne(argument):
    if argument.startswith("file://"):
        from urllib.parse import unquote, urlparse
        return unquote(urlparse(argument).path)
    return os.path.abspath(os.path.expanduser(argument))


def choisir(mode, titre, dossier, nom="", filtres=FILTRES):
    """Notre fenêtre de choix (celle de Fichiers) : le chemin choisi, ou '' si la personne renonce."""
    demande = {"mode": mode, "titre": titre, "dossier": dossier, "nom": nom, "filtres": filtres}
    try:
        if os.path.exists(FICHIERS):
            sortie = subprocess.run([FICHIERS, "--choisir", json.dumps(demande)], capture_output=True, text=True, timeout=1800).stdout
            uris = (json.loads(sortie.splitlines()[-1]).get("uris") or []) if sortie.strip() else []
            return chemin_donne(uris[0]) if uris else ""
        option = "--getsavefilename" if mode == "enregistrer" else "--getopenfilename"
        fait = subprocess.run(["kdialog", "--title", titre, option, os.path.join(dossier, nom) if nom else dossier],
                              capture_output=True, text=True, timeout=1800)
        return fait.stdout.strip() if fait.returncode == 0 else ""
    except (OSError, ValueError, AttributeError, IndexError, subprocess.SubprocessError):
        return ""


def dossier_documents():
    try:
        d = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        d = ""
    return d if d and os.path.isdir(d) else HOME


def est_sombre():
    """Vrai si le thème du système est sombre (d'après la couleur de fond des fenêtres)."""
    try:
        brut = subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", "Colors:Window", "--key", "BackgroundNormal"],
                              capture_output=True, text=True, timeout=5).stdout
        r, g, b = (int(x) for x in brut.strip().split(",")[:3])
        return (r * 299 + g * 587 + b * 114) / 1000 < 128
    except (OSError, ValueError, subprocess.SubprocessError):
        return True


def sans_accents(texte):
    texte = unicodedata.normalize("NFKD", str(texte or "").lower())
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


def quand(secondes, maintenant=None):
    """« aujourd'hui à 14 h 05 », « hier », « le 3 décembre 2026 »."""
    if not secondes:
        return ""
    jour = datetime.datetime.fromtimestamp(secondes)
    present = datetime.datetime.fromtimestamp(maintenant if maintenant is not None else time.time())
    ecart = (present.date() - jour.date()).days
    if ecart == 0:
        return f"aujourd'hui à {jour.hour} h {jour.minute:02d}"
    if ecart == 1:
        return "hier"
    return f"le {jour.day}{'er' if jour.day == 1 else ''} {MOIS[jour.month - 1]} {jour.year}"


def anciennete(secondes, maintenant=None):
    """Depuis quand, en mots : « aujourd'hui », « il y a 12 jours », « il y a 7 mois », « il y a 1 an et 2 mois »."""
    if not secondes:
        return ""
    jours = int(((maintenant if maintenant is not None else time.time()) - secondes) // 86400)
    if jours <= 0:
        return "aujourd'hui"
    if jours == 1:
        return "hier"
    mois = int(jours * 86400 // MOIS_EN_SECONDES)
    if mois < 1:
        return f"il y a {jours} jours"
    if mois < 12:
        return f"il y a {mois} mois"
    ans, reste = divmod(mois, 12)
    return f"il y a {ans} an{'s' if ans > 1 else ''}" + (f" et {reste} mois" if reste else "")


def python_du_systeme():
    """Le Python qui porte la bibliothèque GLib du système (la saisie automatique s'en sert)."""
    return os.environ.get("AETHEROS_COFFRE_PYTHON") or ("/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable)


def duree_dite(minutes):
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def copier_fichier(source, cible):
    """Une copie du coffre (toujours chiffrée), lisible par nous seuls. Rend '' ou ce qui l'a empêchée."""
    try:
        if os.path.exists(cible) and os.path.samefile(source, cible):
            return "C'est le coffre lui-même : choisissez un autre endroit."
        dossier = os.path.dirname(cible) or "."
        fd, provisoire = tempfile.mkstemp(dir=dossier, prefix=".coffre-")
        try:
            with os.fdopen(fd, "wb") as ecrit, open(source, "rb") as lu:
                shutil.copyfileobj(lu, ecrit)
                ecrit.flush()
                os.fsync(ecrit.fileno())
            os.chmod(provisoire, 0o600)
            os.replace(provisoire, cible)
        except BaseException:
            try:
                os.unlink(provisoire)
            except OSError:
                pass
            raise
    except PermissionError:
        return "Vous n'avez pas le droit d'écrire à cet endroit."
    except OSError as e:
        return f"La copie n'a pas pu être écrite : {e.strerror or e}."
    return ""


# ------------------------------------------------------------------ la fenêtre
def main():
    proteger()
    sys.path.insert(0, COMMUN)
    from aetheros_commun import fond_image, regler_moteur
    from PySide6.QtCore import SLOT, Property, QEvent, QMimeData, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtQml import QQmlApplicationEngine

    GESTES = {QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.Wheel, QEvent.Type.TouchBegin}

    class Backend(QObject):
        etatChanged = Signal()
        contenuChanged = Signal()
        vueChanged = Signal()
        avisChanged = Signal()
        occupeChanged = Signal()
        reglagesChanged = Signal()
        enregistre = Signal(int)            # la fiche est écrite (son numéro) : la fenêtre quitte le formulaire
        fait = Signal(str)                  # une opération demandée par une boîte a réussi (« mdp », « creer »…)
        montrer = Signal()                  # une seconde ouverture du coffre : on ramène cette fenêtre
        cacher = Signal()                   # saisie automatique : la fenêtre se range, la précédente reprend le clavier
        _jeton = Signal(str)                # l'accord du bureau pour la saisie automatique, à retenir
        _fini = Signal(str, object, str)    # (quoi, résultat, erreur) : le travail lancé à part a fini
        _choisi = Signal(str, str)          # (quoi, chemin)

        def __init__(self, donne=""):
            super().__init__()
            self._dark = est_sombre()
            self._reglages = reglages()
            if donne and os.path.isfile(donne):         # un .kdbx ouvert depuis Fichiers : pour cette fois seulement
                self._reglages["chemin"] = donne
            self._coffre = None
            self._avis, self._alerte = "", False
            self._occupe = ""
            self._choix = False
            self._pour = None                   # la fiche (et la pièce) que le choix d'un fichier concerne
            self._filtre, self._groupe = "", ""
            self._numeros = itertools.count(1)
            self._copie = ""
            self._verrou_voulu = ""
            self._dernier_geste = 0.0
            self._efface = QTimer(interval=8000, singleShot=True)
            self._efface.timeout.connect(lambda: self._dire(""))
            self._oubli = QTimer(singleShot=True)
            self._oubli.timeout.connect(self._oublier)
            self._repos = QTimer(singleShot=True)
            self._repos.timeout.connect(lambda: self._verrouiller_seul(
                f"Coffre verrouillé après {duree_dite(self._reglages['verrou'])} sans activité."))
            self._fini.connect(self._on_fini)
            self._jeton.connect(self._retenir_jeton)
            self._choisi.connect(self._on_choisi)
            self._ecouter_session()

        # ---- état montré
        @Property(bool, constant=True)
        def dark(self):
            return self._dark

        @Property(str, constant=True)
        def fond(self):
            image = fond_image(self._dark)
            return QUrl.fromLocalFile(image).toString() if image else ""

        @Property(int, constant=True)
        def largeur(self):
            return self._reglages["largeur"]

        @Property(int, constant=True)
        def hauteur(self):
            return self._reglages["hauteur"]

        def _chemin(self):
            return self._reglages["chemin"] or COFFRE

        @Property(str, notify=etatChanged)
        def etat(self):
            """absent (KeePassXC manque), nouveau (pas encore de coffre), verrouille, ouvert."""
            if not moteur.commande():
                return "absent"
            if self._coffre is not None and self._coffre.ouvert():
                return "ouvert"
            return "verrouille" if os.path.isfile(self._chemin()) else "nouveau"

        @Property(str, notify=etatChanged)
        def chemin(self):
            c = self._chemin()
            return "~" + c[len(HOME):] if c.startswith(HOME + "/") else c

        @Property(bool, notify=etatChanged)
        def ailleurs(self):
            """Le coffre ouvert n'est pas celui d'AetherOS (un .kdbx choisi par la personne)."""
            return bool(self._reglages["chemin"]) and self._reglages["chemin"] != COFFRE

        @Property(str, notify=occupeChanged)
        def occupe(self):
            return self._occupe

        @Property(str, notify=avisChanged)
        def avis(self):
            return self._avis

        @Property(bool, notify=avisChanged)
        def alerte(self):
            return self._alerte

        @Property("QVariantMap", notify=reglagesChanged)
        def reglages(self):
            return {"verrou": self._reglages["verrou"], "efface": self._reglages["efface"], "rappel": self._reglages["rappel"],
                    "entree": self._reglages["entree"]}

        @Property("QVariantList", constant=True)
        def rappels(self):
            return [{"v": v, "t": "Jamais" if v == 0 else "1 an" if v == 12 else f"{v} mois"} for v in RAPPELS]

        @Property("QVariantList", constant=True)
        def verrous(self):
            return [{"v": v, "t": "Jamais" if v == 0 else duree_dite(v)} for v in VERROUS]

        @Property("QVariantList", constant=True)
        def effaces(self):
            return [{"v": v, "t": "Jamais" if v == 0 else f"{v} secondes"} for v in EFFACES]

        def _dire(self, texte, alerte=False):
            self._avis, self._alerte = texte, bool(texte) and alerte
            self.avisChanged.emit()
            self._efface.stop()
            if texte:
                self._efface.start()

        @Slot(str)
        def dire(self, texte):
            self._dire(texte)

        # ---- contenu montré (jamais les mots de passe : ils sont demandés un par un, au moment de s'en servir)
        def _fiches(self):
            c = self._coffre
            if c is None or not c.ouvert():
                return []
            for f in c.fiches:
                if "no" not in f:
                    f["no"] = next(self._numeros)
            return c.fiches

        def _par_no(self, no):
            return next((f for f in self._fiches() if f["no"] == no), None)

        @Property(str, notify=vueChanged)
        def filtre(self):
            return self._filtre

        @filtre.setter
        def filtre(self, texte):
            if texte != self._filtre:
                self._filtre = texte
                self.vueChanged.emit()

        @Property(str, notify=vueChanged)
        def groupe(self):
            """Le dossier regardé ('' : tout le coffre, ou la corbeille si `dansCorbeille`, ou les mots de passe
            à changer si `vueAChanger`)."""
            return "" if self._groupe in (CORBEILLE, A_CHANGER) else self._groupe

        @Property(bool, notify=vueChanged)
        def dansCorbeille(self):
            return self._groupe == CORBEILLE

        @Property(bool, notify=vueChanged)
        def vueAChanger(self):
            return self._groupe == A_CHANGER

        @Slot()
        def choisirAChanger(self):
            if self._groupe != A_CHANGER:
                self._groupe = A_CHANGER
                self.vueChanged.emit()

        def _a_changer(self, f):
            """Ce mot de passe est le même depuis plus longtemps que le délai choisi."""
            mois = self._reglages["rappel"]
            return bool(mois and f["mdp"] and not f["corbeille"] and f.get("mdp_depuis")
                        and time.time() - f["mdp_depuis"] >= mois * MOIS_EN_SECONDES)

        @Slot(str)
        def choisirDossier(self, chemin):
            """Regarder ce dossier ('' : tout le coffre)."""
            if chemin != self._groupe:
                self._groupe = chemin
                self.vueChanged.emit()

        @Slot()
        def choisirCorbeille(self):
            if self._groupe != CORBEILLE:
                self._groupe = CORBEILLE
                self.vueChanged.emit()

        def _montree(self, f):
            return {"no": f["no"], "age": anciennete(f.get("mdp_depuis")) if f["mdp"] else "", "aChanger": self._a_changer(f), "titre": f["titre"] or "(sans nom)", "identifiant": f["identifiant"], "url": f["url"],
                    "dossier": f["dossier"], "notes": f["notes"], "corbeille": f["corbeille"], "fige": f["fige"],
                    "autres": f["autres"], "joints": list(f["joints"]), "code": bool(f["otp"]),
                    "aMdp": bool(f["mdp"]), "modifie": quand(f["modifie"]),
                    "initiale": (sans_accents(f["titre"]).strip()[:1] or "?").upper()}

        @Property("QVariantList", notify=vueChanged)
        def fiches(self):
            mots = sans_accents(self._filtre).split()
            liste = []
            for f in self._fiches():
                if self._groupe == CORBEILLE:
                    if not f["corbeille"]:
                        continue
                elif f["corbeille"]:
                    continue
                elif self._groupe == A_CHANGER:
                    if not self._a_changer(f):
                        continue
                elif not mots and self._groupe and f["dossier"] != self._groupe and not f["dossier"].startswith(self._groupe + "/"):
                    continue
                if mots:
                    foin = sans_accents(" ".join((f["titre"], f["identifiant"], f["url"], f["dossier"], f["notes"])))
                    if not all(m in foin for m in mots):
                        continue
                liste.append(f)
            liste.sort(key=lambda f: (sans_accents(f["titre"]), f["no"]))
            return [self._montree(f) for f in liste]

        @Slot(int, result="QVariantMap")
        def fiche(self, no):
            f = self._par_no(no)
            return self._montree(f) if f else {}

        @Property("QVariantList", notify=contenuChanged)
        def dossiers(self):
            c = self._coffre
            if c is None or not c.ouvert():
                return []
            vivantes = [f["dossier"] for f in self._fiches() if not f["corbeille"]]
            return [{"chemin": d, "nom": d.rsplit("/", 1)[-1], "niveau": d.count("/"),
                     "nombre": sum(1 for x in vivantes if x == d or x.startswith(d + "/")),
                     "vide": not any(x == d or x.startswith(d + "/") for x in vivantes) and not any(a.startswith(d + "/") for a in c.dossiers)}
                    for d in sorted(c.dossiers, key=sans_accents)]

        @Property("QVariantMap", notify=contenuChanged)
        def compte(self):
            fiches = self._fiches()
            jetees = sum(1 for f in fiches if f["corbeille"])
            return {"tout": len(fiches) - jetees, "corbeille": jetees, "changer": sum(1 for f in fiches if self._a_changer(f))}

        def _rafraichir(self):
            if self._groupe and self._groupe not in (CORBEILLE, A_CHANGER) and (self._coffre is None or self._groupe not in self._coffre.dossiers):
                self._groupe = ""
            if self._groupe == A_CHANGER and not any(self._a_changer(f) for f in self._fiches()):
                self._groupe = ""
            if self._groupe == CORBEILLE and not any(f["corbeille"] for f in self._fiches()):
                self._groupe = ""
            self.contenuChanged.emit()
            self.vueChanged.emit()

        # ---- le travail fait à part (KeePassXC rechiffre le coffre à chaque changement : environ une seconde)
        def _lancer(self, quoi, travail):
            if self._occupe:
                return False
            self._occupe = quoi
            self.occupeChanged.emit()

            def a_part():
                try:
                    resultat, erreur = travail(), ""
                except moteur.Erreur as e:
                    resultat, erreur = None, str(e)
                except Exception as e:          # ne jamais laisser la fenêtre bloquée sur « en cours »
                    resultat, erreur = None, f"Erreur imprévue ({type(e).__name__})."
                self._fini.emit(quoi, resultat, erreur)
            threading.Thread(target=a_part, daemon=True).start()
            return True

        def _on_fini(self, quoi, resultat, erreur):
            self._occupe = ""
            self.occupeChanged.emit()
            if quoi in ("ouvrir", "creer"):
                if erreur:
                    self._dire(erreur, True)
                else:
                    self._coffre = resultat
                    self._filtre, self._groupe = "", ""
                    vieux = sum(1 for f in self._fiches() if self._a_changer(f))
                    self._dire("Coffre créé. Gardez bien son mot de passe : personne ne peut le retrouver." if quoi == "creer"
                               else "1 mot de passe est à changer." if vieux == 1 else f"{vieux} mots de passe sont à changer." if vieux else "")
                    self._geste(True)
                    self.fait.emit(quoi)
                self.etatChanged.emit()
                self._rafraichir()
            else:
                ferme = self._coffre is None or not self._coffre.ouvert()      # le moteur a verrouillé de lui-même
                if erreur:
                    self._dire(erreur, True)
                elif quoi == "enregistrer":
                    f = self._coffre.fiche(resultat) if not ferme else None
                    self._dire("Fiche enregistrée.")
                    self._rafraichir()
                    self.enregistre.emit(self._par_no_de(f))
                elif quoi == "mdp":
                    self._dire("Le mot de passe du coffre est changé.")
                    self.fait.emit("mdp")
                elif quoi in ("code", "renommer"):
                    self._dire(resultat)
                    self.fait.emit(quoi)
                elif isinstance(resultat, str) and resultat:
                    self._dire(resultat)
                if ferme:
                    self._coffre = None
                    self.etatChanged.emit()
                if quoi != "enregistrer" or erreur:
                    self._rafraichir()
            if self._verrou_voulu:
                message, self._verrou_voulu = self._verrou_voulu, ""
                self._verrouiller_seul(message)

        def _par_no_de(self, f):
            if f is None:
                return -1
            if "no" not in f:
                f["no"] = next(self._numeros)
            return f["no"]

        # ---- créer, ouvrir, verrouiller
        @Slot(str, result="QVariantMap")
        def force(self, mdp):
            """La force d'un mot de passe selon KeePassXC : {bits, niveau (0 à 3), texte}."""
            if not mdp:
                return {"bits": 0, "niveau": 0, "texte": ""}
            bits = moteur.force(mdp)
            if not bits:
                return {"bits": 0, "niveau": 0, "texte": ""}
            n = moteur.niveau(bits)
            return {"bits": int(bits), "niveau": n, "texte": NIVEAUX[n]}

        @Slot(str, str)
        def creer(self, mdp, encore):
            if not mdp:
                self._dire("Choisissez un mot de passe pour le coffre.", True)
            elif "\n" in mdp or "\r" in mdp:
                self._dire("Le mot de passe du coffre tient sur une seule ligne.", True)
            elif mdp != encore:
                self._dire("Les deux mots de passe ne sont pas les mêmes.", True)
            else:
                chemin = self._chemin()

                def travail():
                    moteur.creer(chemin, mdp)
                    return moteur.Coffre(chemin, mdp)
                if self._lancer("creer", travail):
                    self._dire("")

        @Slot(str)
        def deverrouiller(self, mdp):
            if not mdp:
                self._dire("Tapez le mot de passe du coffre.", True)
                return
            chemin = self._chemin()
            if self._lancer("ouvrir", lambda: moteur.Coffre(chemin, mdp)):
                self._dire("")

        @Slot()
        def verrouiller(self):
            self._verrouiller_seul("")

        def _verrouiller_seul(self, message):
            if self._coffre is None:
                return
            if self._occupe:                    # une écriture est en cours : elle finit, puis on verrouille
                self._verrou_voulu = message or " "
                return
            self._repos.stop()
            self._coffre.verrouiller()
            self._coffre = None
            self._oublier()
            self._filtre, self._groupe = "", ""
            self._dire(message.strip())
            self.etatChanged.emit()
            self._rafraichir()

        def _geste(self, force=False):
            """Une touche, un clic, la souris qui bouge : le délai du verrouillage repart."""
            maintenant = time.monotonic()
            if not force and maintenant - self._dernier_geste < 1:
                return
            self._dernier_geste = maintenant
            minutes = self._reglages["verrou"]
            if minutes and self._coffre is not None:
                self._repos.start(minutes * 60000)
            else:
                self._repos.stop()

        def eventFilter(self, objet, evenement):
            if self._coffre is not None and evenement.type() in GESTES:
                self._geste()
            return False

        def _ecouter_session(self):
            """Écran verrouillé ou mise en veille : le coffre se verrouille aussi."""
            try:
                from PySide6.QtDBus import QDBusConnection
                QDBusConnection.sessionBus().connect("", "/ScreenSaver", "org.freedesktop.ScreenSaver", "ActiveChanged",
                                                     self, SLOT("ecranVerrouille(bool)"))
                QDBusConnection.systemBus().connect("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                                                    "PrepareForSleep", self, SLOT("miseEnVeille(bool)"))
            except Exception:
                pass

        @Slot(bool)
        def ecranVerrouille(self, actif):
            if actif:
                self._verrouiller_seul("Coffre verrouillé avec l'écran.")

        @Slot(bool)
        def miseEnVeille(self, avant):
            if avant:
                self._verrouiller_seul("Coffre verrouillé à la mise en veille.")

        # ---- se servir d'une fiche
        @Slot(int, result=str)
        def motDePasse(self, no):
            f = self._par_no(no)
            return f["mdp"] if f else ""

        def _copier(self, texte, secret):
            presse = QGuiApplication.clipboard()
            donnees = QMimeData()
            donnees.setText(texte)
            if secret:                          # l'historique du presse-papiers de Plasma ne retient pas ce qui porte cette marque
                donnees.setData("x-kde-passwordManagerHint", b"secret")
            presse.setMimeData(donnees)
            self._oubli.stop()
            self._copie = texte if secret else ""
            if secret and self._reglages["efface"]:
                self._oubli.start(self._reglages["efface"] * 1000)

        def _oublier(self):
            """Retire du presse-papiers le mot de passe que nous y avons mis, s'il y est encore."""
            self._oubli.stop()
            if not self._copie:
                return
            presse = QGuiApplication.clipboard()
            if presse.ownsClipboard() or presse.text() == self._copie:
                presse.clear()
            self._copie = ""

        @Slot(int, str)
        def copier(self, no, champ):
            f = self._par_no(no)
            if f is None or champ not in ("mdp", "identifiant", "url"):
                return
            if not f[champ]:
                self._dire("Rien à copier : ce champ est vide.")
                return
            self._copier(f[champ], champ == "mdp")
            if champ == "mdp":
                delai = self._reglages["efface"]
                self._dire(f"Mot de passe copié : il s'effacera du presse-papiers dans {delai} secondes." if delai else "Mot de passe copié.")
            else:
                self._dire("Identifiant copié." if champ == "identifiant" else "Adresse copiée.")

        @Slot(int)
        def ouvrirAdresse(self, no):
            f = self._par_no(no)
            url = (f or {}).get("url", "").strip()
            if url and "://" not in url:
                url = "https://" + url
            if not url.lower().startswith(("http://", "https://")):
                self._dire("Cette adresse ne s'ouvre pas dans un navigateur.")
                return
            try:
                p = subprocess.Popen(["xdg-open", url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
                threading.Thread(target=p.wait, daemon=True).start()
            except OSError:
                self._dire("Le navigateur ne s'ouvre pas.", True)

        def _retenir_jeton(self, jeton):
            if jeton != self._reglages["jeton"]:
                self._reglages = dict(self._reglages, jeton=jeton)
                garder_reglages(dict(reglages(), jeton=jeton))

        @Slot(int, str)
        def saisir(self, no, quoi):
            """Saisie automatique : écrit l'identifiant et le mot de passe (« tout »), ou l'un des deux, dans la
            fenêtre où l'on était avant de venir ici."""
            f = self._par_no(no)
            if f is None or quoi not in ("tout", "mdp", "identifiant"):
                return
            touches = []
            if quoi in ("tout", "identifiant") and f["identifiant"]:
                touches.append(["t", f["identifiant"]])
            if quoi in ("tout", "mdp") and f["mdp"]:
                touches += ([["k", "Tab"]] if touches else []) + [["t", f["mdp"]]]
            if not touches:
                self._dire("Rien à écrire : cette fiche n'a pas ce champ.")
                return
            if self._reglages["entree"]:
                touches.append(["k", "Return"])
            jeton = self._reglages["jeton"]

            def travail():
                try:
                    p = subprocess.Popen([python_du_systeme(), SAISIE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
                except OSError:
                    raise moteur.Erreur("La saisie automatique n'est pas disponible sur ce système.") from None
                rendu = False
                try:
                    p.stdin.write(json.dumps({"jeton": jeton}) + "\n")
                    p.stdin.flush()
                    for ligne in p.stdout:              # le bureau peut poser sa question : on attend sa réponse
                        ligne = ligne.strip()
                        if ligne.startswith("jeton "):
                            self._jeton.emit(ligne[6:])
                        elif ligne == "pret":
                            self.cacher.emit()          # notre fenêtre se range : la précédente reprend le clavier
                            rendu = True
                            time.sleep(0.8)
                            p.stdin.write(json.dumps({"touches": touches}) + "\n")
                            p.stdin.flush()
                        elif ligne == "fait":
                            return "Saisie automatique faite."
                        elif ligne.startswith("erreur "):
                            raise moteur.Erreur(ligne[7:])
                    raise moteur.Erreur("La saisie automatique n'est pas disponible sur ce système.")
                except moteur.Erreur:
                    if rendu:
                        self.montrer.emit()             # la fenêtre revient dire ce qui a manqué
                    raise
                except (OSError, ValueError):
                    raise moteur.Erreur("La saisie automatique s'est interrompue.") from None
                finally:
                    for tube in (p.stdin, p.stdout):
                        try:
                            tube.close()
                        except (OSError, ValueError):
                            pass
                    try:
                        p.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        p.kill()
            if self._lancer("saisie", travail):
                self._dire("Saisie automatique : le bureau peut demander votre accord la première fois.")

        # ---- code à usage unique, pièces jointes
        @Slot(int, result="QVariantMap")
        def code(self, no):
            """Le code à donner maintenant : {code, lisible (« 123 456 »), reste, periode}, ou rien."""
            f = self._par_no(no)
            c = moteur.code_du_moment(f["otp"]) if f and f["otp"] else None
            if c is None:
                return {}
            brut = c["code"]
            moitie = len(brut) // 2 if len(brut) % 2 == 0 else 0
            return dict(c, lisible=f"{brut[:moitie]} {brut[moitie:]}" if moitie else brut)

        @Slot(int)
        def copierCode(self, no):
            f = self._par_no(no)
            c = moteur.code_du_moment(f["otp"]) if f and f["otp"] else None
            if c is None:
                return
            self._copier(c["code"], True)
            self._dire(f"Code copié : il change dans {c['reste']} s.")

        @Slot(int, str, str)
        def reglerCode(self, no, cle, mdp):
            """Donne un code à la fiche (cle : ce que le site montre) ; cle vide : retire celui qu'elle a."""
            c, f = self._coffre, self._par_no(no)
            if c is None or f is None:
                return
            if not mdp:
                self._dire("Tapez le mot de passe du coffre.", True)
                return
            chemin = f["cle"]

            def travail():
                if cle.strip():
                    c.regler_code(chemin, cle, mdp)
                    return "Code à usage unique ajouté."
                c.retirer_code(chemin, mdp)
                return "Code à usage unique retiré."
            if self._lancer("code", travail):
                self._dire("")

        @Slot(int)
        def joindre(self, no):
            if self._par_no(no) is not None and not self._occupe:
                self._pour = (no, "")
                self._choisir("joindre", "ouvrir", "Joindre un fichier à la fiche", filtres=TOUT)

        @Slot(int, str)
        def extraire(self, no, nom):
            if self._par_no(no) is not None and not self._occupe:
                self._pour = (no, nom)
                self._choisir("extraire", "enregistrer", "Enregistrer la pièce jointe", nom.replace("/", "_"), filtres=TOUT)

        @Slot(int, str)
        def detacher(self, no, nom):
            self._sur_fiche("detacher", no, lambda c, cle: c.detacher(cle, nom), "Pièce jointe retirée de la fiche.")

        @Slot(int, bool, bool, bool, bool, result=str)
        def generer(self, longueur, majuscules, chiffres, symboles, lisible):
            return moteur.generer(longueur, majuscules, chiffres, symboles, lisible)

        # ---- changer le contenu
        @Slot(int, "QVariantMap")
        def enregistrer(self, no, valeurs):
            """Écrit une fiche (no < 0 : une nouvelle). `valeurs` : titre, identifiant, mdp, url, notes, dossier."""
            c = self._coffre
            if c is None:
                return
            v = {k: str(valeurs.get(k) or "") for k in ("titre", "identifiant", "mdp", "url", "notes", "dossier")}
            if no < 0:
                self._lancer("enregistrer", lambda: c.ajouter(v))
                return
            f = self._par_no(no)
            if f is None:
                self._dire("Cette fiche n'existe plus.", True)
                return
            cle = f["cle"]
            self._lancer("enregistrer", lambda: c.modifier(cle, v))

        def _sur_fiche(self, quoi, no, geste, dit):
            c, f = self._coffre, self._par_no(no)
            if c is None or f is None:
                return
            if f["fige"]:
                self._dire(f["fige"], True)
                return
            cle = f["cle"]

            def travail():
                geste(c, cle)
                return dit
            self._lancer(quoi, travail)

        @Slot(int)
        def supprimer(self, no):
            f = self._par_no(no)
            dit = "Fiche supprimée pour de bon." if f and f["corbeille"] else "Fiche mise à la corbeille du coffre."
            self._sur_fiche("supprimer", no, lambda c, cle: c.supprimer(cle), dit)

        @Slot(int)
        def restaurer(self, no):
            self._sur_fiche("restaurer", no, lambda c, cle: c.restaurer(cle), "Fiche remise dans le coffre.")

        @Slot()
        def viderCorbeille(self):
            c = self._coffre
            if c is None:
                return

            def travail():
                n = 0
                while True:
                    f = next((f for f in c.fiches if f["corbeille"] and not f["fige"]), None)
                    if f is None:
                        break
                    c.supprimer(f["cle"])
                    n += 1
                return "La corbeille était déjà vide." if n == 0 else "1 fiche supprimée pour de bon." if n == 1 else f"{n} fiches supprimées pour de bon."
            self._lancer("vider", travail)

        @Slot(str)
        def supprimerDossier(self, chemin):
            c = self._coffre
            if c is None:
                return

            def travail():
                c.supprimer_dossier(chemin)
                return "Dossier retiré."
            self._lancer("dossier", travail)

        @Slot(str, str)
        def renommerDossier(self, chemin, nom):
            c = self._coffre
            if c is None:
                return

            def travail():
                neuf = c.renommer_dossier(chemin, nom)
                if self._groupe == chemin or self._groupe.startswith(chemin + "/"):     # on y reste
                    self._groupe = neuf + self._groupe[len(chemin):]
                return "Dossier renommé."
            if self._lancer("renommer", travail):
                self._dire("")

        @Slot(str, str, str)
        def changerMdp(self, actuel, nouveau, encore):
            c = self._coffre
            if c is None:
                return
            if not nouveau:
                self._dire("Choisissez le nouveau mot de passe du coffre.", True)
            elif "\n" in nouveau or "\r" in nouveau:
                self._dire("Le mot de passe du coffre tient sur une seule ligne.", True)
            elif nouveau != encore:
                self._dire("Les deux nouveaux mots de passe ne sont pas les mêmes.", True)
            else:
                chemin = self._chemin()

                def travail():
                    if not moteur.verifier(chemin, actuel):
                        raise moteur.Erreur("Le mot de passe actuel n'est pas le bon.")
                    c.changer_mdp(nouveau)
                if self._lancer("mdp", travail):
                    self._dire("")

        # ---- le fichier du coffre
        def _choisir(self, quoi, mode, titre, nom="", filtres=FILTRES):
            if self._choix:
                return
            self._choix = True
            depart = dossier_documents()
            threading.Thread(target=lambda: self._choisi.emit(quoi, choisir(mode, titre, depart, nom, filtres)), daemon=True).start()

        @Slot()
        def exporter(self):
            """Une copie du coffre, toujours chiffrée, à mettre à l'abri (clé USB, autre disque)."""
            self._choisir("exporter", "enregistrer", "Enregistrer une copie du coffre", "Mots de passe (copie).kdbx")

        @Slot()
        def ouvrirAutre(self):
            self._choisir("autre", "ouvrir", "Ouvrir un coffre KeePass")

        @Slot()
        def coffreDefaut(self):
            """Revenir au coffre d'AetherOS."""
            self._changer_de_coffre("")

        def _on_choisi(self, quoi, chemin):
            self._choix = False
            if not chemin:
                return
            if quoi == "exporter":
                if not os.path.splitext(chemin)[1]:
                    chemin += ".kdbx"
                erreur = copier_fichier(self._chemin(), chemin)
                self._dire(erreur or "Copie enregistrée. Elle s'ouvre avec le mot de passe du coffre.", bool(erreur))
            elif quoi in ("joindre", "extraire"):
                no, nom = self._pour or (-1, "")
                c, f = self._coffre, self._par_no(no)
                if c is None or f is None:              # le coffre s'est verrouillé pendant le choix
                    return
                cle = f["cle"]
                if quoi == "joindre":
                    def travail():
                        return f"« {c.joindre(cle, chemin)} » est rangé dans la fiche. Le fichier d'origine reste où il est, en clair."
                else:
                    def travail():
                        c.extraire(cle, nom, chemin)
                        return "Pièce jointe enregistrée, en clair, à l'endroit choisi."
                self._lancer(quoi, travail)
            elif not os.path.isfile(chemin):
                self._dire("Ce fichier n'existe plus.", True)
            else:
                self._changer_de_coffre(chemin)

        def _changer_de_coffre(self, chemin, retenir=True):
            if self._occupe:
                return
            self._verrouiller_seul("")
            self._reglages = dict(self._reglages, chemin="" if chemin == COFFRE else chemin)
            if retenir:
                garder_reglages(dict(reglages(), chemin=self._reglages["chemin"]))
            self._dire("")
            self.etatChanged.emit()

        def ouvrir_fichier(self, chemin):
            """Un .kdbx ouvert depuis Fichiers alors que la fenêtre est là : on passe à ce coffre, pour cette fois."""
            if chemin and os.path.isfile(chemin) and os.path.abspath(chemin) != os.path.abspath(self._chemin()):
                self._changer_de_coffre(chemin, False)

        # ---- réglages
        @Slot(str, int)
        def regler(self, cle, valeur):
            if (cle, valeur) not in ([("verrou", v) for v in VERROUS] + [("efface", v) for v in EFFACES]
                                     + [("rappel", v) for v in RAPPELS] + [("entree", 0), ("entree", 1)]):
                return
            valeur = bool(valeur) if cle == "entree" else valeur
            if self._reglages[cle] != valeur:
                self._reglages = dict(self._reglages, **{cle: valeur})
                garder_reglages(dict(reglages(), **{cle: valeur}))
                self.reglagesChanged.emit()
                self._geste(True)
                if cle == "rappel":
                    self._rafraichir()

        @Slot(int, int)
        def fermeture(self, largeur, hauteur):
            garder_reglages(dict(reglages(), largeur=int(largeur), hauteur=int(hauteur)))

        def quitter(self):
            """La fenêtre se ferme : le coffre aussi, et le mot de passe copié ne reste pas derrière nous."""
            self._oublier()
            if self._coffre is not None:
                self._coffre.verrouiller()
                self._coffre = None

    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Mots de passe")
    app.setDesktopFileName("aetheros-coffre")
    app.setWindowIcon(QIcon.fromTheme("dialog-password"))

    # une seule fenêtre : deux programmes sur le même coffre se marcheraient dessus
    donne = next((chemin_donne(a) for a in sys.argv[1:] if not a.startswith("--")), "")
    nom = f"aetheros-coffre-{os.getuid()}"
    essai = QLocalSocket()
    essai.connectToServer(nom)
    if essai.waitForConnected(300):
        essai.write((f"ouvrir {donne}\n" if donne else "montrer\n").encode())
        essai.waitForBytesWritten(500)
        essai.disconnectFromServer()
        return 0
    serveur = QLocalServer()
    serveur.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(nom)
    serveur.listen(nom)

    backend = Backend(donne)

    def relance():
        lien = serveur.nextPendingConnection()

        def dit():
            ligne = bytes(lien.readAll()).decode("utf-8", "replace").strip()
            if ligne.startswith("ouvrir "):
                backend.ouvrir_fichier(ligne[7:])
            backend.montrer.emit()
            lien.deleteLater()
        lien.readyRead.connect(dit)
    serveur.newConnection.connect(relance)
    app.aboutToQuit.connect(backend.quitter)
    engin = QQmlApplicationEngine()
    engin.addImportPath(COMMUN)
    regler_moteur(engin)
    engin.rootContext().setContextProperty("backend", backend)
    engin.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not engin.rootObjects():
        return 1
    engin.rootObjects()[0].installEventFilter(backend)       # les gestes dans la fenêtre repoussent le verrouillage
    code = app.exec()
    serveur.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
