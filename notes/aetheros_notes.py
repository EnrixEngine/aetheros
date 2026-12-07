#!/usr/bin/python3
"""Bloc-notes : l'éditeur de texte simple d'AetherOS (Qt Quick).

    aetheros-notes [fichier…]

Une fenêtre par fichier. Un fichier écrit sous Windows garde son codage et ses fins de ligne quand on
l'enregistre. Rien n'est perdu sans qu'on l'ait dit : fermer un texte changé le demande, et ouvrir un
fichier alors qu'un texte est en cours l'ouvre dans une autre fenêtre.
"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading

ICI = os.path.dirname(os.path.abspath(__file__))


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(ICI, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
HOME = os.path.expanduser("~")
REGLAGES = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "aetheros", "notes.json")
FICHIERS = os.environ.get("AETHEROS_FICHIERS") or "/usr/bin/aetheros-fichiers"
MAXI = 8 * 1024 * 1024            # au-delà, un bloc-notes n'est plus le bon outil : la fenêtre ramerait
SANS_TITRE = "Sans titre"
CODAGES = {"utf-8": "UTF-8", "utf-8-sig": "UTF-8 avec marque", "utf-16": "UTF-16", "cp1252": "Windows-1252", "latin-1": "Latin-1"}
FINS = {"lf": "Linux (LF)", "crlf": "Windows (CRLF)"}
DEFAUT = {"retour": True, "fixe": True, "taille": 14, "largeur": 860, "hauteur": 620}
TAILLES = (9, 40)
FILTRES = [{"nom": "Textes", "motifs": ["*.txt", "*.md", "*.log", "*.ini", "*.cfg", "*.conf", "*.json", "*.csv", "*.xml",
                                        "*.yaml", "*.yml", "*.sh", "*.bat", "*.py"]},
           {"nom": "Tous les fichiers", "motifs": ["*"]}]


# ------------------------------------------------------------------ lire et écrire (sans Qt)
def lire(chemin):
    """(texte, codage, fins, erreur) : le texte tel qu'on le montre (fins de ligne « \\n »), le codage et les
    fins de ligne du fichier pour les lui rendre à l'enregistrement. `erreur` dit pourquoi on ne l'ouvre pas."""
    try:
        if os.path.isdir(chemin):
            return "", "utf-8", "lf", "C'est un dossier, pas un fichier."
        if os.path.getsize(chemin) > MAXI:
            return "", "utf-8", "lf", "Ce fichier est trop gros pour le Bloc-notes (plus de 8 Mo)."
        with open(chemin, "rb") as f:
            brut = f.read(MAXI + 1)
    except FileNotFoundError:
        return "", "utf-8", "lf", "Ce fichier n'existe plus."
    except PermissionError:
        return "", "utf-8", "lf", "Vous n'avez pas le droit de lire ce fichier."
    except OSError as e:
        return "", "utf-8", "lf", f"Fichier illisible : {e.strerror or e}."
    if len(brut) > MAXI:
        return "", "utf-8", "lf", "Ce fichier est trop gros pour le Bloc-notes (plus de 8 Mo)."
    if brut[:3] == b"\xef\xbb\xbf":
        codage, texte = "utf-8-sig", brut[3:].decode("utf-8", "replace")
    elif brut[:2] in (b"\xff\xfe", b"\xfe\xff"):
        codage, texte = "utf-16", brut.decode("utf-16", "replace")
    elif b"\x00" in brut[:8192]:
        return "", "utf-8", "lf", "Ce fichier n'est pas du texte : le Bloc-notes ne peut pas le montrer."
    else:
        try:
            codage, texte = "utf-8", brut.decode("utf-8")
        except UnicodeDecodeError:                  # un vieux fichier de Windows : accents sur un seul octet
            try:
                codage, texte = "cp1252", brut.decode("cp1252")
            except UnicodeDecodeError:
                codage, texte = "latin-1", brut.decode("latin-1")
    fins = "crlf" if texte.count("\r\n") * 2 > texte.count("\n") else "lf"
    return texte.replace("\r\n", "\n").replace("\r", "\n"), codage, fins, ""


def coder(texte, codage, fins):
    """(octets à écrire, codage réellement employé) : un caractère que l'ancien codage du fichier ne sait
    pas écrire fait passer le fichier en UTF-8 plutôt que de le perdre."""
    texte = texte.replace(" ", "\n").replace(" ", "\n").replace("\r\n", "\n").replace("\r", "\n")
    if fins == "crlf":
        texte = texte.replace("\n", "\r\n")
    if codage == "utf-16":                          # petit-boutiste avec sa marque, comme le Bloc-notes de Windows
        return b"\xff\xfe" + texte.encode("utf-16-le", "replace"), codage
    try:
        return texte.encode(codage if codage in CODAGES else "utf-8"), codage if codage in CODAGES else "utf-8"
    except UnicodeEncodeError:
        return texte.encode("utf-8", "replace"), "utf-8"


def ecrire(chemin, octets):
    """Écrit le fichier d'un seul coup (à côté, puis mis à sa place) : une panne en cours d'écriture ne
    laisse pas un fichier coupé. Garde ses droits. Rend '' ou « droits » ou le message d'erreur."""
    cible = os.path.realpath(chemin)                # un lien : c'est le vrai fichier qu'on récrit
    dossier = os.path.dirname(cible) or "."
    try:
        mode = os.stat(cible).st_mode & 0o7777 if os.path.exists(cible) else None
        if os.path.exists(cible) and not os.access(cible, os.W_OK):
            if os.stat(cible).st_uid == os.getuid():
                return "Ce fichier est en lecture seule : enregistrez-le sous un autre nom."
            return "droits"
        try:
            fd, provisoire = tempfile.mkstemp(prefix=".bloc-notes-", dir=dossier)
        except PermissionError:
            if not os.path.exists(cible):
                return "droits"
            with open(cible, "wb") as f:            # dossier fermé mais fichier à nous : on écrit dedans
                f.write(octets)
            return ""
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(octets)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(provisoire, mode if mode is not None else 0o644)
            os.replace(provisoire, cible)
        except BaseException:
            try:
                os.unlink(provisoire)
            except OSError:
                pass
            raise
        return ""
    except PermissionError:
        return "droits"
    except OSError as e:
        return f"Enregistrement impossible : {e.strerror or e}."


def ecrire_admin(chemin, octets):
    """Le même enregistrement pour un fichier du système : le mot de passe d'administrateur est demandé
    (carte d'AetherOS), et le fichier garde son propriétaire et ses droits. Rend '' ou le message."""
    depot = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    try:
        fd, provisoire = tempfile.mkstemp(prefix="bloc-notes-", dir=depot)
        with os.fdopen(fd, "wb") as f:
            f.write(octets)
        try:
            fait = subprocess.run(["pkexec", "cp", "--no-preserve=all", "--", provisoire, os.path.realpath(chemin)],
                                  capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        finally:
            os.unlink(provisoire)
    except (OSError, subprocess.SubprocessError) as e:
        return f"Enregistrement impossible : {e}."
    if fait.returncode in (126, 127):               # mot de passe refusé ou carte fermée
        return "Enregistrement abandonné : le mot de passe d'administrateur n'a pas été donné."
    if fait.returncode != 0:
        return "Ce fichier fait partie du système et ne se modifie pas. Enregistrez une copie ailleurs."
    return ""


def empreinte(chemin):
    """De quoi savoir si le fichier a changé sur le disque depuis qu'on l'a lu ou écrit."""
    try:
        s = os.stat(chemin)
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def reglages():
    try:
        with open(REGLAGES, encoding="utf-8") as f:
            lu = json.load(f)
    except (OSError, ValueError):
        lu = {}
    r = dict(DEFAUT)
    if isinstance(lu, dict):
        for cle, defaut in DEFAUT.items():
            if isinstance(lu.get(cle), type(defaut)):
                r[cle] = lu[cle]
    r["taille"] = max(TAILLES[0], min(TAILLES[1], r["taille"]))
    r["largeur"], r["hauteur"] = max(420, min(6000, r["largeur"])), max(300, min(4000, r["hauteur"]))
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
    """Un fichier donné sur la ligne de commande ou déposé : chemin ou adresse file://."""
    if argument.startswith("file:"):
        from urllib.parse import unquote, urlparse
        return unquote(urlparse(argument).path)
    return os.path.abspath(os.path.expanduser(argument))


def choisir(mode, titre, dossier, nom=""):
    """Notre fenêtre de choix (celle de Fichiers) : le chemin choisi, ou '' si la personne renonce."""
    demande = {"mode": mode, "titre": titre, "dossier": dossier, "nom": nom, "filtres": FILTRES}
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


# ------------------------------------------------------------------ la fenêtre
def main():
    sys.path.insert(0, COMMUN)
    from aetheros_commun import fond_image, regler_moteur
    from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine

    class Backend(QObject):
        documentChanged = Signal()
        reglagesChanged = Signal()
        avisChanged = Signal()
        charge = Signal(str)             # le texte d'un fichier qu'on vient d'ouvrir
        enregistre = Signal()            # le texte est sur le disque
        abandon = Signal()               # l'enregistrement n'a pas eu lieu (choix refermé, erreur)
        changeDehors = Signal()          # le fichier a changé sur le disque depuis qu'on l'a ouvert
        _choisi = Signal(str, str, str)  # (quoi, chemin, texte à écrire)
        _ecrit = Signal(str, str, str)   # (chemin, codage employé, erreur)

        def __init__(self, depart=""):
            super().__init__()
            self._depart = depart
            self._dark = est_sombre()
            self._chemin, self._codage, self._fins = "", "utf-8", "lf"
            self._empreinte = None
            self._reglages = reglages()
            self._avis, self._alerte = "", False
            self._occupe = False
            self._efface = QTimer(interval=7000, singleShot=True)
            self._efface.timeout.connect(lambda: self._dire(""))
            self._choisi.connect(self._on_choisi)
            self._ecrit.connect(self._on_ecrit)

        # ---- état montré
        @Property(bool, constant=True)
        def dark(self):
            return self._dark

        @Property(str, constant=True)
        def fond(self):
            chemin = fond_image(self._dark)
            return QUrl.fromLocalFile(chemin).toString() if chemin else ""

        @Property(int, constant=True)
        def largeur(self):
            return self._reglages["largeur"]

        @Property(int, constant=True)
        def hauteur(self):
            return self._reglages["hauteur"]

        @Property(str, constant=True)
        def policeFixe(self):
            return QFontDatabase.systemFont(QFontDatabase.FixedFont).family()

        @Property(str, notify=documentChanged)
        def chemin(self):
            return self._chemin

        @Property(str, notify=documentChanged)
        def nom(self):
            return os.path.basename(self._chemin) if self._chemin else SANS_TITRE

        @Property(str, notify=documentChanged)
        def dossier(self):
            d = os.path.dirname(self._chemin) if self._chemin else ""
            return "~" + d[len(HOME):] if d == HOME or d.startswith(HOME + "/") else d

        @Property(str, notify=documentChanged)
        def codage(self):
            return CODAGES.get(self._codage, "UTF-8")

        @Property(str, notify=documentChanged)
        def fins(self):
            return FINS[self._fins]

        @Property("QVariantMap", notify=reglagesChanged)
        def reglages(self):
            return self._reglages

        @Property(str, notify=avisChanged)
        def avis(self):
            return self._avis

        @Property(bool, notify=avisChanged)
        def alerte(self):
            return self._alerte

        def _dire(self, texte, alerte=False):
            self._avis, self._alerte = texte, bool(texte) and alerte
            self.avisChanged.emit()
            if texte:
                self._efface.start()

        # ---- ouvrir
        @Slot()
        def demarrer(self):
            if self._depart:
                self._charger(self._depart)

        def _charger(self, chemin):
            if not os.path.exists(chemin):          # « aetheros-notes nouveau.txt » : un texte neuf à ce nom
                if os.path.isdir(os.path.dirname(chemin) or "."):
                    self._chemin, self._codage, self._fins, self._empreinte = chemin, "utf-8", "lf", None
                    self.documentChanged.emit()
                    self._dire("Nouveau fichier : il sera créé à l'enregistrement.")
                else:
                    self._dire("Ce fichier n'existe plus.", True)
                return False
            texte, codage, fins, erreur = lire(chemin)
            if erreur:
                self._dire(erreur, True)
                return False
            self._chemin, self._codage, self._fins = chemin, codage, fins
            self._empreinte = empreinte(chemin)
            self.documentChanged.emit()
            self.charge.emit(texte)
            self._dire("")
            return True

        @Slot(str, bool)
        def ouvrir(self, adresse, ici):
            """Ouvre ce fichier : dans cette fenêtre si elle est vierge (`ici`), sinon dans une autre."""
            chemin = chemin_donne(adresse)
            if ici:
                self._charger(chemin)
            else:
                self.nouvelleFenetre(chemin)

        @Slot(bool)
        def ouvrirChoisi(self, ici):
            """« Ouvrir » : notre fenêtre de choix, puis le fichier (ici ou dans une autre fenêtre)."""
            if self._occupe:
                return
            self._occupe = True
            depart = os.path.dirname(self._chemin) if self._chemin else dossier_documents()
            threading.Thread(target=lambda: self._choisi.emit("ici" if ici else "ailleurs", choisir("ouvrir", "Ouvrir un texte", depart), ""),
                             daemon=True).start()

        @Slot(str)
        def nouvelleFenetre(self, chemin=""):
            try:
                p = subprocess.Popen([sys.executable, os.path.abspath(__file__)] + ([chemin] if chemin else []),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                threading.Thread(target=p.wait, daemon=True).start()
            except OSError:
                self._dire("La nouvelle fenêtre ne s'ouvre pas.", True)

        # ---- enregistrer
        @Slot(str, bool)
        def enregistrer(self, texte, quandMeme):
            """Écrit le texte dans son fichier ; sans fichier, demande où. `quandMeme` : la personne a accepté
            d'écraser ce qu'un autre programme a écrit entre-temps."""
            if not self._chemin:
                self.enregistrerSous(texte)
                return
            if self._occupe:
                return
            actuelle = empreinte(self._chemin)
            if not quandMeme and self._empreinte is not None and actuelle is not None and actuelle != self._empreinte:
                self.changeDehors.emit()
                return
            self._ecrire(self._chemin, texte)

        @Slot(str)
        def enregistrerSous(self, texte):
            if self._occupe:
                return
            self._occupe = True
            depart = os.path.dirname(self._chemin) if self._chemin else dossier_documents()
            nom = os.path.basename(self._chemin) if self._chemin else SANS_TITRE + ".txt"
            threading.Thread(target=lambda: self._choisi.emit("sous", choisir("enregistrer", "Enregistrer sous", depart, nom), texte),
                             daemon=True).start()

        def _on_choisi(self, quoi, chemin, texte):
            self._occupe = False
            if quoi == "sous":
                if not chemin:
                    self.abandon.emit()
                    return
                if not os.path.splitext(chemin)[1] and not os.path.exists(chemin):
                    chemin += ".txt"                # comme le Bloc-notes de Windows : un nom sans suite devient .txt
                self._ecrire(chemin, texte)
            elif chemin:
                if quoi == "ici":
                    self._charger(chemin)
                else:
                    self.nouvelleFenetre(chemin)

        def _ecrire(self, chemin, texte):
            self._occupe = True
            octets, codage = coder(texte, self._codage, self._fins)

            def travail():
                erreur = ecrire(chemin, octets)
                if erreur == "droits":
                    erreur = ecrire_admin(chemin, octets)
                self._ecrit.emit(chemin, codage, erreur)
            threading.Thread(target=travail, daemon=True).start()

        def _on_ecrit(self, chemin, codage, erreur):
            self._occupe = False
            if erreur:
                self._dire(erreur, True)
                self.abandon.emit()
                return
            passe = codage != self._codage
            self._chemin, self._codage = chemin, codage
            self._empreinte = empreinte(chemin)
            self.documentChanged.emit()
            self.enregistre.emit()
            self._dire("Enregistré en UTF-8, pour garder tous les caractères." if passe else "Enregistré.")

        # ---- réglages et petits services
        @Slot(str, "QVariant")
        def regler(self, cle, valeur):
            if cle not in DEFAUT:
                return
            valeur = bool(valeur) if isinstance(DEFAUT[cle], bool) else int(valeur)
            if cle == "taille":
                valeur = max(TAILLES[0], min(TAILLES[1], valeur))
            if self._reglages.get(cle) != valeur:
                self._reglages = dict(self._reglages, **{cle: valeur})
                self.reglagesChanged.emit()
                garder_reglages(self._reglages)

        @Slot(int, int)
        def fermeture(self, largeur, hauteur):
            """La taille de la fenêtre est reprise à la prochaine ouverture."""
            garder_reglages(dict(reglages(), **{k: self._reglages[k] for k in ("retour", "fixe", "taille")},
                                 largeur=int(largeur), hauteur=int(hauteur)))

        @Slot(str)
        def dire(self, texte):
            """Un mot dans la ligne d'état (« 3 remplacements. »), qui s'efface tout seul."""
            self._dire(texte)

        @Slot(result=str)
        def horodatage(self):
            return datetime.datetime.now().strftime("%H:%M %d/%m/%Y")

    depart = next((chemin_donne(a) for a in sys.argv[1:] if not a.startswith("--")), "")
    for autre in [chemin_donne(a) for a in sys.argv[1:] if not a.startswith("--")][1:9]:     # plusieurs fichiers : une fenêtre chacun
        subprocess.Popen([sys.executable, os.path.abspath(__file__), autre], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Bloc-notes")
    app.setDesktopFileName("aetheros-notes")
    app.setWindowIcon(QIcon.fromTheme("accessories-text-editor"))
    backend = Backend(depart)
    moteur = QQmlApplicationEngine()
    moteur.addImportPath(COMMUN)
    regler_moteur(moteur)
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not moteur.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
