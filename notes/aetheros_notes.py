#!/usr/bin/python3
"""Bloc-notes : l'éditeur de texte simple d'AetherOS (Qt Quick).

    aetheros-notes [--fenetre] [fichier…]

Un onglet par fichier, dans une seule fenêtre : un fichier ouvert depuis Fichiers alors que le Bloc-notes
est là y prend un onglet (« --fenetre » : une fenêtre à part). Un fichier écrit sous Windows garde son
codage et ses fins de ligne quand on l'enregistre. Rien n'est perdu sans qu'on l'ait dit : fermer un
texte changé le demande. L'impression passe par le système d'impression (CUPS) : le texte est mis en
pages dans un PDF, envoyé à l'imprimante ou enregistré.
"""
import datetime
import json
import os
import re
import shutil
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
PDF = [{"nom": "Documents PDF", "motifs": ["*.pdf"]}]
ONGLETS_MAXI = 40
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


# ------------------------------------------------------------------ imprimer (sans Qt, sauf la mise en pages)
ENV_C = dict(os.environ, LC_ALL="C", LANGUAGE="C")


def _lancer(commande, delai=15):
    try:
        p = subprocess.run(commande, capture_output=True, text=True, timeout=delai, stdin=subprocess.DEVNULL, env=ENV_C)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.SubprocessError):
        return 1, "", ""


def imprimantes():
    """Les imprimantes que le système d'impression connaît : [{id, nom, defaut, rectoVerso}], celle par défaut
    d'abord ; None si le système d'impression n'est pas là."""
    if not shutil.which("lpstat") or not shutil.which("lp"):
        return None
    code, sortie, _ = _lancer(["lpstat", "-e"])
    if code != 0:
        return []
    defaut = _lancer(["lpstat", "-d"])[1].rpartition(": ")[2].strip()
    liste = []
    for nom in sortie.split():
        options = _lancer(["lpoptions", "-p", nom, "-l"], 8)[1]
        liste.append({"id": nom, "nom": nom.replace("_", " "), "defaut": nom == defaut,
                      "rectoVerso": bool(re.search(r"^(Duplex|sides)\b", options, re.M))})
    liste.sort(key=lambda i: (not i["defaut"], i["nom"].lower()))
    return liste


def pages_dites(texte, total=None):
    """« 1-3, 5 » -> « 1-3,5 » pour l'imprimante ; '' : toutes. Lève ValueError si ce n'est pas une liste de pages."""
    texte = re.sub(r"\s+", "", str(texte or "")).replace(";", ",").replace("–", "-")
    if not texte:
        return ""
    morceaux = []
    for morceau in texte.strip(",").split(","):
        m = re.fullmatch(r"(\d{1,5})(?:-(\d{1,5}))?", morceau)
        if not m:
            raise ValueError
        debut, fin = int(m.group(1)), int(m.group(2) or m.group(1))
        if debut < 1 or fin < debut or (total is not None and debut > total):
            raise ValueError
        morceaux.append(str(debut) if debut == fin else f"{debut}-{fin}")
    return ",".join(morceaux)


def envoyer(pdf, imprimante, titre, copies=1, pages="", recto_verso=False):
    """Envoie le PDF à l'imprimante. Rend '' ou ce qui a manqué."""
    commande = ["lp", "-d", imprimante, "-n", str(max(1, min(99, int(copies)))), "-t", titre[:120] or "Bloc-notes"]
    if pages:
        commande += ["-P", pages]
    commande += ["-o", "sides=two-sided-long-edge" if recto_verso else "sides=one-sided", "--", pdf]
    code, _, erreurs = _lancer(commande, 60)
    if code == 0:
        return ""
    if "not exist" in erreurs or "No such" in erreurs:
        return "Cette imprimante n'est plus connue du système."
    if "not accepting" in erreurs:
        return "Cette imprimante n'accepte pas de documents pour le moment : voyez Paramètres, Périphériques."
    return "L'imprimante n'a pas pris le document" + (" : " + erreurs.strip().splitlines()[-1][:160] if erreurs.strip() else ".")


def mettre_en_pages(texte, titre, famille, chemin):
    """Écrit le texte dans un PDF au format A4 : son nom en tête de page, « page / pages » en pied. Rend le
    nombre de pages. (Qt, sans fenêtre : peut tourner hors du fil de l'interface.)"""
    from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
    from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter,
                               QPalette, QPdfWriter, QTextDocument, QTextOption)
    points = 300
    pdf = QPdfWriter(chemin)
    pdf.setResolution(points)
    pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    pdf.setPageMargins(QMarginsF(18, 14, 18, 14), QPageLayout.Unit.Millimeter)
    pdf.setTitle(titre)
    pdf.setCreator("Bloc-notes d'AetherOS")
    zone = pdf.pageLayout().paintRectPixels(points)
    largeur, hauteur = float(zone.width()), float(zone.height())
    police = QFont(famille)
    police.setPointSizeF(10)
    petite = QFont("Inter")
    petite.setPointSizeF(8)
    bande = QFontMetricsF(petite, pdf).height() * 2.2          # la place de l'en-tête, et celle du pied
    corps = hauteur - 2 * bande
    document = QTextDocument()
    document.documentLayout().setPaintDevice(pdf)
    document.setDefaultFont(police)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    option.setTabStopDistance(QFontMetricsF(police, pdf).horizontalAdvance(" ") * 4)
    document.setDefaultTextOption(option)
    document.setDocumentMargin(0)
    document.setPlainText(texte)
    document.setPageSize(QSizeF(largeur, corps))
    pages = max(1, document.pageCount())
    peintre = QPainter(pdf)
    try:
        encre = QAbstractTextDocumentLayout.PaintContext()
        encre.palette.setColor(QPalette.ColorRole.Text, QColor("black"))       # quel que soit le thème de l'écran
        tete = QFontMetricsF(petite, pdf).elidedText(titre, Qt.TextElideMode.ElideMiddle, largeur)
        for n in range(pages):
            if n:
                pdf.newPage()
            peintre.save()
            peintre.translate(0, bande - n * corps)
            encre.clip = QRectF(0, n * corps, largeur, corps)
            peintre.setClipRect(encre.clip)
            document.documentLayout().draw(peintre, encre)
            peintre.restore()
            peintre.setFont(petite)
            peintre.setPen(QColor("#555555"))
            peintre.drawText(QRectF(0, 0, largeur, bande), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, tete)
            peintre.drawText(QRectF(0, hauteur - bande, largeur, bande), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                             f"{n + 1} / {pages}")
    finally:
        peintre.end()
    return pages


# ------------------------------------------------------------------ la fenêtre
def main():
    sys.path.insert(0, COMMUN)
    from aetheros_commun import fond_image, regler_moteur
    from PySide6.QtCore import Property, QObject, QThreadPool, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtQml import QQmlApplicationEngine

    class Backend(QObject):
        documentChanged = Signal()
        reglagesChanged = Signal()
        avisChanged = Signal()
        impressionChanged = Signal()
        nouveau = Signal(int)            # un onglet de plus (son numéro) ; la fenêtre le montre
        charge = Signal(int, str)        # le texte d'un fichier qu'on vient d'ouvrir, pour cet onglet
        montre = Signal(int)             # ce fichier est déjà ouvert : on passe à son onglet
        enregistre = Signal(int)         # le texte de cet onglet est sur le disque
        abandon = Signal(int)            # l'enregistrement n'a pas eu lieu (choix refermé, erreur)
        changeDehors = Signal(int)       # le fichier a changé sur le disque depuis qu'on l'a ouvert
        imprime = Signal()               # le document est parti à l'imprimante, ou le PDF est écrit
        lever = Signal()                 # un second lancement : on ramène cette fenêtre
        _choisi = Signal(str, str, int, str)     # (quoi, chemin, onglet, texte)
        _ecrit = Signal(int, str, str, str)      # (onglet, chemin, codage employé, erreur)
        _imprimantes = Signal(object)
        _sorti = Signal(str, bool)               # (ce qu'on en dit, c'est une erreur)

        def __init__(self, depart=()):
            super().__init__()
            self._depart = list(depart)
            self._dark = est_sombre()
            self._docs = {}              # numéro d'onglet -> {chemin, codage, fins, empreinte}
            self._suivant = 1
            self._courant = 0
            self._reglages = reglages()
            self._avis, self._alerte = "", False
            self._occupe = False
            self._liste, self._impression = None, ""
            self._efface = QTimer(interval=7000, singleShot=True)
            self._efface.timeout.connect(lambda: self._dire(""))
            self._choisi.connect(self._on_choisi)
            self._ecrit.connect(self._on_ecrit)
            self._imprimantes.connect(self._on_imprimantes)
            self._sorti.connect(self._on_sorti)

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

        def _doc(self, no=None):
            return self._docs.get(self._courant if no is None else no) or {"chemin": "", "codage": "utf-8", "fins": "lf", "empreinte": None}

        def _courant_get(self):
            return self._courant

        def _courant_set(self, no):
            if no != self._courant and (no in self._docs or no == 0):
                self._courant = no
                self.documentChanged.emit()

        courant = Property(int, _courant_get, _courant_set, notify=documentChanged)

        @Property(str, notify=documentChanged)
        def chemin(self):
            return self._doc()["chemin"]

        @Property(str, notify=documentChanged)
        def nom(self):
            return os.path.basename(self._doc()["chemin"]) or SANS_TITRE

        @Property("QVariantMap", notify=documentChanged)
        def noms(self):
            """Le nom de chaque onglet, par son numéro ; deux fichiers du même nom : leur dossier est dit aussi."""
            noms = {no: os.path.basename(d["chemin"]) or SANS_TITRE for no, d in self._docs.items()}
            rendu = {}
            for no, nom in noms.items():
                chemin = self._docs[no]["chemin"]
                double = chemin and sum(1 for autre, n in noms.items() if n == nom and self._docs[autre]["chemin"]) > 1
                rendu[str(no)] = f"{nom} ({os.path.basename(os.path.dirname(chemin)) or '/'})" if double else nom
            return rendu

        @Property(str, notify=documentChanged)
        def dossier(self):
            chemin = self._doc()["chemin"]
            d = os.path.dirname(chemin) if chemin else ""
            return "~" + d[len(HOME):] if d == HOME or d.startswith(HOME + "/") else d

        @Property(str, notify=documentChanged)
        def codage(self):
            return CODAGES.get(self._doc()["codage"], "UTF-8")

        @Property(str, notify=documentChanged)
        def fins(self):
            return FINS[self._doc()["fins"]]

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

        # ---- onglets
        def _onglet(self, chemin="", codage="utf-8", fins="lf"):
            """Un onglet de plus ; rend son numéro (0 : il y en a déjà trop)."""
            if len(self._docs) >= ONGLETS_MAXI:
                self._dire(f"{ONGLETS_MAXI} onglets sont déjà ouverts : fermez-en un d'abord.", True)
                return 0
            no, self._suivant = self._suivant, self._suivant + 1
            self._docs[no] = {"chemin": chemin, "codage": codage, "fins": fins, "empreinte": None}
            self.nouveau.emit(no)           # la fenêtre le crée et en fait l'onglet courant
            self.documentChanged.emit()
            return no

        @Slot()
        def creer(self):
            """Un onglet vide."""
            self._onglet()

        @Slot(int)
        def fermer(self, no):
            """La fenêtre a fermé cet onglet : on oublie son fichier."""
            if self._docs.pop(no, None) is not None:
                self.documentChanged.emit()

        @Slot(int, result=str)
        def cheminDe(self, no):
            return self._doc(no)["chemin"]

        # ---- ouvrir
        @Slot()
        def demarrer(self):
            for chemin in self._depart[:ONGLETS_MAXI]:
                self._ouvrir(chemin, False)
            if not self._docs:
                self._onglet()

        def _ouvert(self, chemin):
            vrai = os.path.realpath(chemin)
            return next((no for no, d in self._docs.items() if d["chemin"] and os.path.realpath(d["chemin"]) == vrai), 0)

        def _ouvrir(self, chemin, ici):
            """Ouvre ce fichier : là où il est déjà ouvert, sinon dans l'onglet courant s'il est vierge (`ici`),
            sinon dans un nouvel onglet."""
            deja = self._ouvert(chemin)
            if deja:
                self.montre.emit(deja)
                return True
            neuf = not os.path.exists(chemin)       # « aetheros-notes nouveau.txt » : un texte neuf à ce nom
            if neuf and not os.path.isdir(os.path.dirname(chemin) or "."):
                self._dire("Ce fichier n'existe plus.", True)
                return False
            texte, codage, fins, erreur = ("", "utf-8", "lf", "") if neuf else lire(chemin)
            if erreur:
                self._dire(erreur, True)
                return False
            no = self._courant if ici and self._courant in self._docs else self._onglet()
            if not no:
                return False
            self._docs[no] = {"chemin": chemin, "codage": codage, "fins": fins, "empreinte": None if neuf else empreinte(chemin)}
            self.documentChanged.emit()
            if not neuf:
                self.charge.emit(no, texte)
            self._dire("Nouveau fichier : il sera créé à l'enregistrement." if neuf else "")
            return True

        @Slot(str, bool)
        def ouvrir(self, adresse, ici):
            self._ouvrir(chemin_donne(adresse), ici)

        @Slot(bool)
        def ouvrirChoisi(self, ici):
            """« Ouvrir » : notre fenêtre de choix, puis le fichier (ici si l'onglet est vierge, sinon dans un autre)."""
            if self._occupe:
                return
            self._occupe = True
            chemin = self._doc()["chemin"]
            depart = os.path.dirname(chemin) if chemin else dossier_documents()
            threading.Thread(target=lambda: self._choisi.emit("ici" if ici else "ailleurs", choisir("ouvrir", "Ouvrir un texte", depart), 0, ""),
                             daemon=True).start()

        @Slot()
        def nouvelleFenetre(self):
            try:
                p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--fenetre"],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                threading.Thread(target=p.wait, daemon=True).start()
            except OSError:
                self._dire("La nouvelle fenêtre ne s'ouvre pas.", True)

        def recu(self, message):
            """Ce qu'un second lancement nous passe : des fichiers à ouvrir en onglets, ou juste « montrer »."""
            for ligne in message.splitlines():
                if ligne.startswith("ouvrir "):
                    self._ouvrir(ligne[7:], self.vierge())
            self.lever.emit()

        vierge = lambda self: False          # remplacé par la fenêtre : l'onglet courant est-il vide et sans fichier ?

        # ---- enregistrer
        @Slot(int, str, bool)
        def enregistrer(self, no, texte, quandMeme):
            """Écrit le texte de cet onglet dans son fichier ; sans fichier, demande où. `quandMeme` : la personne
            a accepté d'écraser ce qu'un autre programme a écrit entre-temps."""
            if no not in self._docs:
                return
            d = self._docs[no]
            if not d["chemin"]:
                self.enregistrerSous(no, texte)
                return
            if self._occupe:
                return
            actuelle = empreinte(d["chemin"])
            if not quandMeme and d["empreinte"] is not None and actuelle is not None and actuelle != d["empreinte"]:
                self.changeDehors.emit(no)
                return
            self._ecrire(no, d["chemin"], texte)

        @Slot(int, str)
        def enregistrerSous(self, no, texte):
            if self._occupe or no not in self._docs:
                return
            self._occupe = True
            chemin = self._docs[no]["chemin"]
            depart = os.path.dirname(chemin) if chemin else dossier_documents()
            nom = os.path.basename(chemin) if chemin else SANS_TITRE + ".txt"
            threading.Thread(target=lambda: self._choisi.emit("sous", choisir("enregistrer", "Enregistrer sous", depart, nom), no, texte),
                             daemon=True).start()

        def _on_choisi(self, quoi, chemin, no, texte):
            self._occupe = False
            if quoi == "sous":
                if not chemin or no not in self._docs:
                    self.abandon.emit(no)
                    return
                if not os.path.splitext(chemin)[1] and not os.path.exists(chemin):
                    chemin += ".txt"                # comme le Bloc-notes de Windows : un nom sans suite devient .txt
                autre = self._ouvert(chemin)
                if autre and autre != no:           # deux onglets sur le même fichier se marcheraient dessus
                    self._dire("Ce fichier est ouvert dans un autre onglet : choisissez un autre nom.", True)
                    self.abandon.emit(no)
                    return
                self._ecrire(no, chemin, texte)
            elif quoi == "pdf":
                if chemin:
                    if not os.path.splitext(chemin)[1]:
                        chemin += ".pdf"
                    self._sortir(texte, no, pdf=chemin)
            elif chemin:
                self._ouvrir(chemin, quoi == "ici")

        def _ecrire(self, no, chemin, texte):
            self._occupe = True
            octets, codage = coder(texte, self._docs[no]["codage"], self._docs[no]["fins"])

            def travail():
                erreur = ecrire(chemin, octets)
                if erreur == "droits":
                    erreur = ecrire_admin(chemin, octets)
                self._ecrit.emit(no, chemin, codage, erreur)
            threading.Thread(target=travail, daemon=True).start()

        def _on_ecrit(self, no, chemin, codage, erreur):
            self._occupe = False
            if erreur or no not in self._docs:
                if erreur:
                    self._dire(erreur, True)
                self.abandon.emit(no)
                return
            d = self._docs[no]
            passe = codage != d["codage"]
            d.update(chemin=chemin, codage=codage, empreinte=empreinte(chemin))
            self.documentChanged.emit()
            self.enregistre.emit(no)
            self._dire("Enregistré en UTF-8, pour garder tous les caractères." if passe else "Enregistré.")

        # ---- imprimer
        @Property("QVariantList", notify=impressionChanged)
        def imprimantes(self):
            return self._liste or []

        @Property(bool, notify=impressionChanged)
        def sansImpression(self):
            """Le système d'impression n'est pas installé : reste le PDF."""
            return self._liste is None and self._impression != "cherche"

        @Property(str, notify=impressionChanged)
        def impression(self):
            """'' | cherche (les imprimantes) | envoi (mise en pages, puis l'imprimante ou le fichier)."""
            return self._impression

        @Slot()
        def chercherImprimantes(self):
            if self._impression:
                return
            self._impression = "cherche"
            self.impressionChanged.emit()
            threading.Thread(target=lambda: self._imprimantes.emit(imprimantes()), daemon=True).start()

        def _on_imprimantes(self, liste):
            self._liste, self._impression = liste, ""
            self.impressionChanged.emit()

        @Slot(str, result=bool)
        def pagesValides(self, texte):
            try:
                pages_dites(texte)
                return True
            except ValueError:
                return False

        def _sortir(self, texte, no, pdf="", imprimante="", copies=1, pages="", recto_verso=False):
            if self._impression or no not in self._docs:
                return
            titre = os.path.basename(self._docs[no]["chemin"]) or SANS_TITRE
            famille = self.policeFixe if self._reglages["fixe"] else "Inter"
            self._impression = "envoi"
            self.impressionChanged.emit()

            def travail():
                provisoire = ""
                try:
                    if pdf:
                        dossier = os.path.dirname(pdf) or "."
                        fd, provisoire = tempfile.mkstemp(prefix=".bloc-notes-", suffix=".pdf", dir=dossier)
                        os.close(fd)
                        n = mettre_en_pages(texte, titre, famille, provisoire)
                        os.chmod(provisoire, 0o644)
                        os.replace(provisoire, pdf)
                        provisoire = ""
                        self._sorti.emit(f"PDF enregistré ({n} page{'s' if n > 1 else ''}).", False)
                        return
                    fd, provisoire = tempfile.mkstemp(prefix="bloc-notes-", suffix=".pdf", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
                    os.close(fd)
                    n = mettre_en_pages(texte, titre, famille, provisoire)
                    try:
                        voulues = pages_dites(pages, n)
                    except ValueError:
                        self._sorti.emit(f"Ce document a {n} page{'s' if n > 1 else ''} : les pages demandées n'y sont pas.", True)
                        return
                    erreur = envoyer(provisoire, imprimante, titre, copies, voulues, recto_verso)
                    self._sorti.emit(erreur or f"Envoyé à l'imprimante ({n} page{'s' if n > 1 else ''}).", bool(erreur))
                except PermissionError:
                    self._sorti.emit("Vous n'avez pas le droit d'écrire dans ce dossier.", True)
                except Exception as e:              # la fenêtre ne reste jamais sur « en cours »
                    self._sorti.emit(f"La mise en pages a échoué ({type(e).__name__}).", True)
                finally:
                    if provisoire:
                        try:
                            os.unlink(provisoire)
                        except OSError:
                            pass
            QThreadPool.globalInstance().start(travail)     # un fil de Qt : la mise en pages a besoin de ses horloges

        def _on_sorti(self, dit, erreur):
            self._impression = ""
            self.impressionChanged.emit()
            self._dire(dit, erreur)
            if not erreur:
                self.imprime.emit()

        @Slot(int, str, str, int, str, bool)
        def imprimer(self, no, texte, imprimante, copies, pages, rectoVerso):
            if not any(i["id"] == imprimante for i in self._liste or []):
                self._dire("Choisissez une imprimante.", True)
                return
            try:
                pages_dites(pages)
            except ValueError:
                self._dire("Les pages s'écrivent comme « 1-3, 5 ».", True)
                return
            self._sortir(texte, no, imprimante=imprimante, copies=copies, pages=pages, recto_verso=rectoVerso)

        @Slot(int, str)
        def enPdf(self, no, texte):
            if self._occupe or self._impression or no not in self._docs:
                return
            self._occupe = True
            chemin = self._docs[no]["chemin"]
            depart = os.path.dirname(chemin) if chemin else dossier_documents()
            nom = (os.path.splitext(os.path.basename(chemin))[0] if chemin else SANS_TITRE) + ".pdf"
            threading.Thread(target=lambda: self._choisi.emit("pdf", choisir("enregistrer", "Enregistrer en PDF", depart, nom, PDF), no, texte),
                             daemon=True).start()

        @Slot()
        def ouvrirImprimantes(self):
            try:
                p = subprocess.Popen(["aetheros-parametres", "peripheriques", "imprimantes"], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                threading.Thread(target=p.wait, daemon=True).start()
            except OSError:
                self._dire("Les Paramètres ne s'ouvrent pas.", True)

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

    donnes = [chemin_donne(a) for a in sys.argv[1:] if not a.startswith("--")]
    a_part = "--fenetre" in sys.argv[1:]
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Bloc-notes")
    app.setDesktopFileName("aetheros-notes")
    app.setWindowIcon(QIcon.fromTheme("accessories-text-editor"))

    # une seule fenêtre, des onglets : un second lancement lui passe ses fichiers et s'en va
    nom = f"aetheros-notes-{os.getuid()}"
    serveur = None
    if not a_part:
        essai = QLocalSocket()
        essai.connectToServer(nom)
        if essai.waitForConnected(300):
            essai.write(("".join(f"ouvrir {c}\n" for c in donnes if "\n" not in c) or "montrer\n").encode())
            essai.waitForBytesWritten(1000)
            essai.disconnectFromServer()
            return 0
        serveur = QLocalServer()
        serveur.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        QLocalServer.removeServer(nom)
        serveur.listen(nom)

    backend = Backend(donnes)
    if serveur is not None:
        def arrivee():
            prise = serveur.nextPendingConnection()
            if prise is None:
                return

            recu = []

            def lire_prise():                   # le message entier est là quand l'autre programme raccroche
                recu.append(bytes(prise.readAll()))

            def fini():
                lire_prise()
                backend.recu(b"".join(recu).decode("utf-8", "replace"))
                prise.deleteLater()
            prise.readyRead.connect(lire_prise)
            prise.disconnected.connect(fini)
            if prise.state() != QLocalSocket.LocalSocketState.ConnectedState:
                fini()
        serveur.newConnection.connect(arrivee)
    moteur = QQmlApplicationEngine()
    moteur.addImportPath(COMMUN)
    regler_moteur(moteur)
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not moteur.rootObjects():
        return 1
    fenetre = moteur.rootObjects()[0]
    backend.vierge = lambda: bool(fenetre.property("vierge"))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
