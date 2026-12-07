#!/usr/bin/python3
"""Fichiers : l'explorateur d'AetherOS (Qt Quick).

Page d'accueil « Ce PC » (dossiers personnels, une tuile par disque avec sa jauge et sa place libre),
colonne de gauche, chemin cliquable, vue en détails ou en grandes icônes, et les gestes courants :
ouvrir, nouveau dossier, renommer, copier, couper, coller, corbeille.

    aetheros-fichiers [dossier]

Rien n'est jamais écrasé : une copie ou un déplacement vers un nom déjà pris garde les deux
(« nom (2) »). Supprimer envoie à la corbeille.
"""
import datetime
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from urllib.parse import quote, unquote

ICI = os.path.dirname(os.path.abspath(__file__))
# les disques, le thème et les réglages du moteur sont ceux de l'application Paramètres
for dossier in (os.path.join(ICI, "../parametres"), "/usr/share/aetheros/parametres"):
    if os.path.isfile(os.path.join(dossier, "aetheros_parametres.py")):
        sys.path.insert(0, os.path.normpath(dossier))
        break
import aetheros_parametres as P  # noqa: E402

from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QFileSystemWatcher, QMimeData,  # noqa: E402
                            QMimeDatabase, QModelIndex, QObject, QPoint, QRectF, Qt, QTimer, QUrl, Signal, Slot)
from PySide6.QtGui import (QColor, QDrag, QFont, QFontMetrics, QGuiApplication, QIcon, QImageReader,  # noqa: E402
                           QPainter, QPixmap)
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

SOCKET = "aetheros-fichiers"
HOME = P.HOME
CEPC, CORBEILLE = "cepc", "corbeille"
CORBEILLE_FICHIERS = os.path.join(HOME, ".local/share/Trash/files")
CORBEILLE_INFOS = os.path.join(HOME, ".local/share/Trash/info")
DOSSIERS = [("", "Accueil", "accueil"), ("DESKTOP", "Bureau", "dossier"), ("DOWNLOAD", "Téléchargements", "dossier"),
            ("DOCUMENTS", "Documents", "dossier"), ("PICTURES", "Images", "dossier"), ("MUSIC", "Musique", "dossier"),
            ("VIDEOS", "Vidéos", "dossier")]
ARCHIVES = ("zip", "x-tar", "x-7z", "x-rar", "vnd.rar", "gzip", "x-xz", "x-bzip", "zstd", "x-compressed", "x-archive", "x-cd-image", "x-iso9660")
PROGRAMMES = ("x-ms-dos-executable", "x-msdownload", "x-msi", "x-executable", "x-shellscript", "x-desktop",
              "vnd.appimage", "x-sharedlib", "vnd.microsoft.portable-executable", "x-ms-shortcut")
DOCUMENTS = ("pdf", "msword", "vnd.oasis", "vnd.openxmlformats", "vnd.ms-", "rtf", "epub", "json", "xml", "x-yaml")
CLES_TRI = ("nom", "modifie", "genre", "taille")
MIMES = QMimeDatabase()


def dossiers_personnels():
    """Les dossiers personnels qui existent, dans l'ordre de la colonne de gauche."""
    liste = []
    for cle, nom, genre in DOSSIERS:
        chemin = P.sh(["xdg-user-dir", cle])[1] if cle else HOME
        if chemin and os.path.isdir(chemin) and (not cle or chemin != HOME):
            liste.append({"nom": nom, "chemin": chemin, "genre": genre})
    return liste


def cle_naturelle(texte):
    """Tri comme on lit : sans tenir compte des accents ni de la casse, « photo 2 » avant « photo 10 »."""
    plat = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)).casefold()
    return [(0, int(m), "") if m.isdigit() else (1, 0, m) for m in re.split(r"(\d+)", plat) if m]


def categorie(mime):
    """Famille d'un fichier, pour son pictogramme."""
    genre, _, sous = mime.partition("/")
    if genre in ("image", "video", "audio"):
        return genre
    if any(sous.startswith(a) or sous.endswith(a) for a in ARCHIVES):
        return "archive"
    if any(sous == p or sous.startswith(p) for p in PROGRAMMES):
        return "programme"
    if genre == "text" or any(d in sous for d in DOCUMENTS):
        return "document"
    return "fichier"


def nom_libre(dossier, nom):
    """Un nom que rien n'occupe dans ce dossier : « rapport.pdf », sinon « rapport (2).pdf »…"""
    if not os.path.lexists(os.path.join(dossier, nom)):
        return nom
    base, ext = os.path.splitext(nom)
    if base.endswith(".tar"):
        base, ext = base[:-4], ".tar" + ext
    n = 2
    while os.path.lexists(os.path.join(dossier, f"{base} ({n}){ext}")):
        n += 1
    return f"{base} ({n}){ext}"


def poids(chemin):
    """Taille totale d'un fichier ou d'un dossier, sans suivre les liens."""
    if os.path.islink(chemin) or not os.path.isdir(chemin):
        try:
            return os.lstat(chemin).st_size
        except OSError:
            return 0
    total = 0
    for racine, _, fichiers in os.walk(chemin, onerror=lambda e: None):
        for f in fichiers:
            try:
                total += os.lstat(os.path.join(racine, f)).st_size
            except OSError:
                pass
    return total


def lire_dossier(chemin, caches, corbeille=False):
    """Contenu d'un dossier : une fiche par entrée. Lève OSError si le dossier ne se lit pas."""
    fiches = []
    with os.scandir(chemin) as it:
        for e in it:
            if not caches and not corbeille and e.name.startswith("."):
                continue
            try:
                est_dossier = e.is_dir()
                st = e.stat(follow_symlinks=True)
            except OSError:
                try:
                    est_dossier, st = False, e.stat(follow_symlinks=False)
                except OSError:
                    continue
            if est_dossier:
                genre, famille, image = "Dossier", "dossier", False
            else:
                mime = MIMES.mimeTypeForFile(e.name, QMimeDatabase.MatchMode.MatchExtension)
                genre, famille = mime.comment() or "Fichier", categorie(mime.name())
                if mime.isDefault():
                    # type que le système ne connaît pas (il dirait « Inconnu ») : on dit ce qu'on en sait,
                    # comme Windows : « Programme » s'il se lance, sinon « Fichier BIN » d'après son extension
                    ext = os.path.splitext(e.name)[1][1:]
                    if st.st_mode & 0o111 and not ext:
                        genre = "Programme"
                    elif ext and len(ext) <= 8 and ext.isalnum():
                        genre = "Fichier " + ext.upper()
                    else:
                        genre = "Fichier"
                image = famille == "image" and st.st_size < 40 * 1024 * 1024 and not mime.name().endswith(("x-xcf", "vnd.adobe.photoshop"))
                if genre:
                    genre = genre[0].upper() + genre[1:]
            fiches.append({"nom": e.name, "chemin": e.path, "dossier": est_dossier, "octets": 0 if est_dossier else st.st_size,
                           "taille": "" if est_dossier else P.human(st.st_size), "date": st.st_mtime,
                           "modifie": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                           "genre": genre, "famille": famille, "image": image, "cache": e.name.startswith("."),
                           "choisi": False})
    return fiches


def trier(fiches, cle, inverse):
    """Dossiers d'abord, puis la colonne demandée ; à égalité, le nom."""
    if cle == "modifie":
        fiches.sort(key=lambda f: (f["date"], cle_naturelle(f["nom"])), reverse=inverse)
    elif cle == "taille":
        fiches.sort(key=lambda f: (f["octets"], cle_naturelle(f["nom"])), reverse=inverse)
    elif cle == "genre":
        fiches.sort(key=lambda f: (cle_naturelle(f["genre"]), cle_naturelle(f["nom"])), reverse=inverse)
    else:
        fiches.sort(key=lambda f: cle_naturelle(f["nom"]), reverse=inverse)
    fiches.sort(key=lambda f: not f["dossier"])          # tri stable : les dossiers restent devant
    return fiches


class Entrees(QAbstractListModel):
    """Les entrées du dossier affiché."""
    ROLES = ["nom", "chemin", "dossier", "taille", "modifie", "genre", "famille", "image", "cache", "choisi"]

    def __init__(self):
        super().__init__()
        self.fiches = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.fiches)

    def roleNames(self):
        return {Qt.UserRole + i: QByteArray(r.encode()) for i, r in enumerate(self.ROLES)}

    def data(self, index, role):
        if not index.isValid() or not 0 <= index.row() < len(self.fiches):
            return None
        i = role - Qt.UserRole
        return self.fiches[index.row()][self.ROLES[i]] if 0 <= i < len(self.ROLES) else None

    def remplacer(self, fiches):
        self.beginResetModel()
        self.fiches = fiches
        self.endResetModel()

    def choisir(self, rangs, etat):
        role = [Qt.UserRole + self.ROLES.index("choisi")]
        for r in rangs:
            if 0 <= r < len(self.fiches) and self.fiches[r]["choisi"] != etat:
                self.fiches[r]["choisi"] = etat
                self.dataChanged.emit(self.index(r), self.index(r), role)


class Backend(QObject):
    lieuChanged = Signal()
    etatChanged = Signal()           # compte, sélection, tri, vue, filtre
    disquesChanged = Signal()
    avisChanged = Signal()
    travailChanged = Signal()
    pressePapiersChanged = Signal()
    raiseRequested = Signal()
    choixChanged = Signal()          # filtre de la fenêtre « choisir un fichier »
    remplacerDemande = Signal(str)   # enregistrer sous un nom qui existe déjà
    renommerDemande = Signal(int)    # rang de l'entrée dont le nom passe en saisie
    montrer = Signal(int)            # rang à amener à l'écran
    _lu = Signal(int, object, str)
    _disques_lus = Signal(object)
    _dit = Signal(str)
    _avance = Signal(str, float)
    _fini = Signal(str)
    _aller = Signal(str)

    def __init__(self, depart="", choix=None):
        super().__init__()
        # Fenêtre « choisir un fichier » ouverte pour une autre application (voir aetheros-portail) :
        # mode « ouvrir », « enregistrer » ou « dossier », titre, filtres. None : explorateur ordinaire.
        self._choix = choix
        self._choix_filtre = max(0, min(int((choix or {}).get("filtre", 0)), len((choix or {}).get("filtres", [])) - 1))
        self.reponse = None               # ce que la fenêtre rend à l'application
        self._dark = P.is_dark()
        self._dossiers = dossiers_personnels()
        self._disques = []
        self._lecture_disques = False
        self._entrees = Entrees()
        self._toutes = []                 # entrées du dossier avant le filtre
        self._lieu = CEPC
        self._passe, self._avenir = [], []
        self._tri, self._inverse = "nom", False
        self._vue = "details"
        self._caches = False
        self._filtre = ""
        self._ancre = -1
        self._glisse = False         # un glisser parti d'ici est en cours
        self._avis = ""
        self._erreur = ""
        self._chargement = False
        self._lecture = 0                 # numéro de la dernière lecture demandée : les plus anciennes sont ignorées
        self._travail = {"texte": "", "ratio": 0.0}
        self._arret = threading.Event()
        self._a_choisir = []              # noms à sélectionner après la prochaine lecture
        self._a_renommer = ""
        self._veille = QFileSystemWatcher()
        self._veille.directoryChanged.connect(lambda _: self._relire_bientot.start())
        self._relire_bientot = QTimer(interval=350, singleShot=True)
        self._relire_bientot.timeout.connect(self._lire)
        self._efface_avis = QTimer(interval=6000, singleShot=True)
        self._efface_avis.timeout.connect(lambda: self._on_dit(""))
        self._lu.connect(self._on_lu)
        self._disques_lus.connect(self._on_disques)
        self._dit.connect(self._on_dit)
        self._avance.connect(self._on_avance)
        self._fini.connect(self._on_fini)
        self._aller.connect(self.aller)
        QGuiApplication.clipboard().dataChanged.connect(self.pressePapiersChanged)
        if depart:
            self._lieu = depart

    # ---- état exposé à l'interface
    @Property(bool, constant=True)
    def dark(self):
        return self._dark

    @Property(str, constant=True)
    def fond(self):
        chemin = P.fond_image(self._dark)
        return QUrl.fromLocalFile(chemin).toString() if chemin else ""

    @Property("QVariantList", constant=True)
    def dossiers(self):
        return self._dossiers

    @Property("QVariantList", notify=disquesChanged)
    def disques(self):
        return self._disques

    @Property(QObject, constant=True)
    def entrees(self):
        return self._entrees

    @Property(str, notify=lieuChanged)
    def lieu(self):
        return self._lieu

    @Property(str, notify=lieuChanged)
    def titre(self):
        if self._lieu == CEPC:
            return "Ce PC"
        if self._lieu == CORBEILLE:
            return "Corbeille"
        connu = next((d["nom"] for d in self._dossiers if d["chemin"] == self._lieu), "")
        disque = next((v["nom"] for v in self._disques if v["dossier"] == self._lieu and not v["systeme"]), "")
        return connu or disque or os.path.basename(self._lieu) or "Système"

    @Property("QVariantList", notify=lieuChanged)
    def fil(self):
        """Le chemin, maillon par maillon : [{nom, chemin}] ; il part du dossier personnel ou du disque."""
        if self._lieu in (CEPC, CORBEILLE):
            return [{"nom": self.titre, "chemin": self._lieu}]
        racines = [(HOME, "Accueil")] + [(v["dossier"], v["nom"]) for v in self._disques if v["dossier"] and not v["systeme"]]
        racines.sort(key=lambda r: -len(r[0]))
        base, nom = next(((r, n) for r, n in racines if self._lieu == r or self._lieu.startswith(r.rstrip("/") + "/")), ("/", "Système"))
        maillons, chemin = [{"nom": nom, "chemin": base}], base
        for part in [p for p in self._lieu[len(base):].split("/") if p]:
            chemin = os.path.join(chemin, part)
            maillons.append({"nom": part, "chemin": chemin})
        return maillons

    @Property(bool, notify=lieuChanged)
    def peutReculer(self):
        return bool(self._passe)

    @Property(bool, notify=lieuChanged)
    def peutAvancer(self):
        return bool(self._avenir)

    @Property(bool, notify=lieuChanged)
    def peutMonter(self):
        return self._lieu not in (CEPC, CORBEILLE)

    @Property(bool, notify=lieuChanged)
    def ecriture(self):
        """Vrai si l'on peut créer et coller dans le dossier affiché."""
        return self._lieu not in (CEPC, CORBEILLE) and os.access(self._lieu, os.W_OK)

    @Property("QVariantMap", notify=etatChanged)
    def etat(self):
        choisis = [f for f in self._entrees.fiches if f["choisi"]]
        octets = sum(f["octets"] for f in choisis)
        n = len(self._entrees.fiches)
        texte = "Lecture…" if self._chargement and not n else f"{n} élément{'s' if n > 1 else ''}" if n else ""
        if choisis:
            texte += f"  ·  {len(choisis)} sélectionné{'s' if len(choisis) > 1 else ''}"
            if octets and not any(f["dossier"] for f in choisis):
                texte += f" ({P.human(octets)})"
        return {"compte": n, "choisis": len(choisis), "texte": texte, "tri": self._tri, "inverse": self._inverse,
                "vue": self._vue, "caches": self._caches, "filtre": self._filtre, "erreur": self._erreur,
                "chargement": self._chargement, "seul": len(choisis) == 1}

    @Property("QVariantMap", notify=disquesChanged)
    def place(self):
        """La place du disque où se trouve le dossier affiché."""
        if self._lieu in (CEPC,):
            return {}
        try:
            du = shutil.disk_usage(HOME if self._lieu == CORBEILLE else self._lieu)
        except OSError:
            return {}
        ratio = 1 - du.free / du.total if du.total else 0
        return {"texte": f"{P.taille_disque(du.free)} libres sur {P.taille_disque(du.total)}", "ratio": ratio, "plein": ratio >= 0.9}

    @Property(str, notify=avisChanged)
    def avis(self):
        return self._avis

    @Property("QVariantMap", notify=travailChanged)
    def travail(self):
        return self._travail

    @Property(bool, notify=pressePapiersChanged)
    def aColler(self):
        donnees = QGuiApplication.clipboard().mimeData()
        return bool(donnees) and donnees.hasUrls()

    # ---- mécanique
    def _on_dit(self, texte):
        self._avis = texte
        self.avisChanged.emit()
        if texte:
            self._efface_avis.start()

    def _on_avance(self, texte, ratio):
        self._travail = {"texte": texte, "ratio": ratio}
        self.travailChanged.emit()

    def _on_fini(self, message):
        self._travail = {"texte": "", "ratio": 0.0}
        self.travailChanged.emit()
        if message:
            self._on_dit(message)
        self._lire()
        self.relireDisques()

    def _on_disques(self, liste):
        self._lecture_disques = False
        if liste != self._disques:
            self._disques = liste
            self.disquesChanged.emit()
            self.lieuChanged.emit()          # le titre et le fil dépendent du nom des disques

    @Slot()
    def relireDisques(self):
        if self._lecture_disques:
            return
        self._lecture_disques = True
        threading.Thread(target=lambda: self._disques_lus.emit(P.disques()), daemon=True).start()

    def _dossier_reel(self):
        return CORBEILLE_FICHIERS if self._lieu == CORBEILLE else self._lieu

    def _lire(self):
        """Relit le dossier affiché, hors du fil de l'interface."""
        if self._lieu == CEPC:
            self._lecture += 1
            self._chargement = False
            self._toutes = []
            self._erreur = ""
            self._montrer()
            return
        lieu, chemin, caches = self._lieu, self._dossier_reel(), self._caches
        self._lecture += 1
        numero = self._lecture
        self._chargement = True
        self.etatChanged.emit()

        def travail():
            try:
                if lieu == CORBEILLE and not os.path.isdir(chemin):
                    fiches = []
                else:
                    fiches = lire_dossier(chemin, caches, lieu == CORBEILLE)
                self._lu.emit(numero, fiches, "")
            except PermissionError:
                self._lu.emit(numero, [], "Vous n'avez pas le droit d'ouvrir ce dossier.")
            except OSError:
                self._lu.emit(numero, [], "Ce dossier ne peut pas être lu.")
        threading.Thread(target=travail, daemon=True).start()

    def _on_lu(self, numero, fiches, erreur):
        if numero != self._lecture:
            return
        self._chargement = False
        gardes = set(self._a_choisir) or {f["nom"] for f in self._entrees.fiches if f["choisi"]}
        self._a_choisir = []
        for f in fiches:
            f["choisi"] = f["nom"] in gardes
        self._toutes = fiches
        self._erreur = erreur
        self._montrer()
        if self._a_renommer:
            rang = next((i for i, f in enumerate(self._entrees.fiches) if f["nom"] == self._a_renommer), -1)
            self._a_renommer = ""
            if rang >= 0:
                self.montrer.emit(rang)
                self.renommerDemande.emit(rang)

    def _montrer(self):
        mot = cle_naturelle(self._filtre)
        plat = lambda t: "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).casefold()  # noqa: E731
        f = plat(self._filtre.strip())
        fiches = [x for x in self._toutes if f in plat(x["nom"])] if mot else list(self._toutes)
        motifs = self._motifs()
        if motifs:
            fiches = [x for x in fiches if x["dossier"] or convient(x["nom"], *motifs)]
        if self._choix and self._choix["mode"] == "dossier":
            fiches = [x for x in fiches if x["dossier"]]
        fiches = trier(fiches, self._tri, self._inverse)
        # une relecture qui ne change rien (le dossier vient de nous signaler notre propre geste) ne refait pas
        # la liste : les lignes seraient recréées, et une saisie de nom en cours serait perdue
        if fiches != self._entrees.fiches:
            self._entrees.remplacer(fiches)
            self._ancre = -1
        self.etatChanged.emit()

    def _ouvrir_lieu(self, lieu, historique=True):
        if lieu not in (CEPC, CORBEILLE):
            lieu = os.path.abspath(lieu)
            if not os.path.isdir(lieu):
                self._on_dit("Ce dossier n'existe plus.")
                return
        if lieu == self._lieu:
            self._lire()
            return
        if historique:
            self._passe.append(self._lieu)
            self._avenir = []
        self._lieu = lieu
        self._filtre = ""
        self._entrees.remplacer([])
        if self._veille.directories():
            self._veille.removePaths(self._veille.directories())
        if lieu != CEPC:
            reel = self._dossier_reel()
            if os.path.isdir(reel):
                self._veille.addPath(reel)
        self.lieuChanged.emit()
        self.etatChanged.emit()
        self._lire()
        if lieu == CEPC:
            self.relireDisques()

    # ---- navigation
    @Slot(str)
    def aller(self, lieu):
        self._ouvrir_lieu(lieu)

    @Slot(str)
    def allerSaisi(self, texte):
        """Chemin tapé à la main : « ~ », un chemin complet ou un nom de dossier d'ici."""
        texte = os.path.expanduser(texte.strip())
        if texte and not os.path.isabs(texte) and self._lieu not in (CEPC, CORBEILLE):
            texte = os.path.join(self._lieu, texte)
        if os.path.isdir(texte):
            self._ouvrir_lieu(texte)
        elif os.path.isfile(texte):
            self._ouvrir_lieu(os.path.dirname(texte))
        else:
            self._on_dit("Ce chemin n'existe pas.")

    @Slot()
    def reculer(self):
        if self._passe:
            self._avenir.append(self._lieu)
            self._ouvrir_lieu(self._passe.pop(), False)

    @Slot()
    def avancer(self):
        if self._avenir:
            self._passe.append(self._lieu)
            self._ouvrir_lieu(self._avenir.pop(), False)

    @Slot()
    def monter(self):
        if self._lieu in (CEPC, CORBEILLE):
            return
        parent = os.path.dirname(self._lieu)
        racine = any(v["dossier"] == self._lieu for v in self._disques if not v["systeme"])
        self._ouvrir_lieu(CEPC if racine or parent == self._lieu else parent)

    @Slot()
    def relire(self):
        self._lire()
        self.relireDisques()

    @Slot(int)
    def ouvrir(self, rang):
        """Double-clic : un dossier s'ouvre ici, un fichier avec son application."""
        if not 0 <= rang < len(self._entrees.fiches) or self._lieu == CORBEILLE:
            return
        f = self._entrees.fiches[rang]
        if f["dossier"]:
            self._ouvrir_lieu(f["chemin"])
        elif self._choix:
            self.choisir(rang, False, False)
            self.valider(f["nom"], False)
        else:
            lancer(["xdg-open", f["chemin"]])

    @Slot(str)
    def ouvrirDisque(self, chemin):
        """Ouvre un disque ; une partition pas encore ouverte est d'abord montée (le système demande
        le mot de passe si c'est un disque interne)."""
        volume = next((v for v in self._disques if v["chemin"] == chemin), None)
        if not volume or self._travail["texte"]:
            return
        if volume["dossier"]:
            self._ouvrir_lieu(volume["dossier"])
            return
        self._on_avance("Ouverture de " + volume["nom"] + "…", -1)

        def travail():
            code, sortie, erreur = P.sh(["udisksctl", "mount", "--no-user-interaction", "-b", chemin], 60)
            if code != 0:
                code, sortie, erreur = P.sh(["udisksctl", "mount", "-b", chemin], 120)
            liste = P.disques()
            self._disques_lus.emit(liste)
            dossier = next((v["dossier"] for v in liste if v["chemin"] == chemin), "")
            if code != 0 or not dossier:
                raison = " Windows l'a laissé en veille : démarrez Windows puis éteignez-le complètement." \
                    if any(m in (sortie + erreur).lower() for m in ("hibernat", "unclean", "dirty")) else ""
                self._fini.emit("Ce disque n'a pas pu être ouvert." + raison)
                return
            self._fini.emit("")
            self._aller.emit(dossier)
        threading.Thread(target=travail, daemon=True).start()

    # ---- affichage
    @Slot(str)
    def trier(self, cle):
        if cle not in CLES_TRI:
            return
        self._inverse = (not self._inverse) if cle == self._tri else cle in ("modifie", "taille")
        self._tri = cle
        self._montrer()

    @Slot(str)
    def setVue(self, vue):
        if vue in ("details", "icones") and vue != self._vue:
            self._vue = vue
            self.etatChanged.emit()

    @Slot(bool)
    def setCaches(self, oui):
        if oui != self._caches:
            self._caches = oui
            self._lire()

    @Slot(str)
    def setFiltre(self, texte):
        if texte != self._filtre:
            self._filtre = texte
            self._montrer()

    # ---- sélection
    @Slot(int, bool, bool)
    def choisir(self, rang, ajouter, etendre):
        """Clic sur une entrée : seule, ajoutée (Ctrl) ou jusqu'à elle (Maj)."""
        n = len(self._entrees.fiches)
        if not 0 <= rang < n:
            return
        if self._choix and not (self._choix["mode"] == "ouvrir" and self._choix.get("plusieurs")):
            ajouter = etendre = False
        if etendre and 0 <= self._ancre < n:
            a, b = sorted((self._ancre, rang))
            if not ajouter:
                self._entrees.choisir([i for i in range(n) if not a <= i <= b], False)
            self._entrees.choisir(range(a, b + 1), True)
        elif ajouter:
            self._entrees.choisir([rang], not self._entrees.fiches[rang]["choisi"])
            self._ancre = rang
        else:
            self._entrees.choisir([i for i in range(n) if i != rang], False)
            self._entrees.choisir([rang], True)
            self._ancre = rang
        self.etatChanged.emit()

    @Property(bool, constant=True)
    def plusieurs(self):
        """Vrai si l'on peut choisir plusieurs entrées (toujours, sauf quand une application n'en veut qu'une)."""
        return not self._choix or (self._choix["mode"] == "ouvrir" and bool(self._choix.get("plusieurs")))

    @Slot(bool)
    def cadreDebut(self, garder):
        """Début d'un cadre de sélection tracé à la souris. « garder » (Ctrl tenu) : ce qui est déjà choisi le reste."""
        self._avant_cadre = {i for i, f in enumerate(self._entrees.fiches) if f["choisi"]} if garder else set()

    @Slot("QVariantList")
    def cadre(self, rangs):
        """Les entrées que le cadre touche en ce moment : elles sont choisies, avec celles gardées au début."""
        if not self.plusieurs:
            return
        n = len(self._entrees.fiches)
        voulus = {int(r) for r in rangs if isinstance(r, (int, float)) and 0 <= int(r) < n} | getattr(self, "_avant_cadre", set())
        actuels = {i for i, f in enumerate(self._entrees.fiches) if f["choisi"]}
        if voulus == actuels:
            return
        self._entrees.choisir(sorted(actuels - voulus), False)
        self._entrees.choisir(sorted(voulus - actuels), True)
        self._ancre = min(voulus) if voulus else -1
        self.etatChanged.emit()

    @Slot(int)
    def choisirPourMenu(self, rang):
        """Clic droit : garde la sélection si l'entrée en fait partie, sinon ne choisit qu'elle."""
        if 0 <= rang < len(self._entrees.fiches) and not self._entrees.fiches[rang]["choisi"]:
            self.choisir(rang, False, False)

    @Slot()
    def toutChoisir(self):
        self._entrees.choisir(range(len(self._entrees.fiches)), True)
        self.etatChanged.emit()

    @Slot()
    def rienChoisir(self):
        self._entrees.choisir(range(len(self._entrees.fiches)), False)
        self._ancre = -1
        self.etatChanged.emit()

    @Slot(result=int)
    def premierChoisi(self):
        return next((i for i, f in enumerate(self._entrees.fiches) if f["choisi"]), -1)

    @Slot(result=str)
    def nomChoisi(self):
        """Le nom du premier élément choisi (pour le dire dans une demande de confirmation)."""
        return next((f["nom"] for f in self._entrees.fiches if f["choisi"]), "")

    def _choisis(self):
        return [f["chemin"] for f in self._entrees.fiches if f["choisi"]]

    # ---- fenêtre « choisir un fichier » d'une autre application
    @Property("QVariantMap", constant=True)
    def choix(self):
        c = self._choix or {}
        mode = c.get("mode", "")
        return {"actif": bool(c), "mode": mode, "titre": c.get("titre", ""), "nom": c.get("nom", ""),
                "accepter": c.get("accepter") or {"ouvrir": "Ouvrir", "enregistrer": "Enregistrer",
                                                  "dossier": "Choisir ce dossier"}.get(mode, ""),
                "filtres": [f.get("nom", "") for f in c.get("filtres", [])]}

    @Property(int, notify=choixChanged)
    def choixFiltre(self):
        return self._choix_filtre

    @Slot(int)
    def setChoixFiltre(self, rang):
        if self._choix and 0 <= rang < len(self._choix.get("filtres", [])) and rang != self._choix_filtre:
            self._choix_filtre = rang
            self.choixChanged.emit()
            self._montrer()

    def _motifs(self):
        """(motifs de nom, types) du filtre en cours ; rien hors de la fenêtre de choix."""
        filtres = (self._choix or {}).get("filtres", [])
        if not filtres:
            return None
        f = filtres[self._choix_filtre]
        return f.get("motifs", []), f.get("mimes", [])

    @Slot(result=str)
    def nomChoisi(self):
        """Le nom du seul fichier choisi (pour le reprendre dans « Enregistrer sous »)."""
        choisis = [f for f in self._entrees.fiches if f["choisi"]]
        return choisis[0]["nom"] if len(choisis) == 1 and not choisis[0]["dossier"] else ""

    @Slot(str, bool)
    def valider(self, nom, remplacer):
        """Le bouton « Ouvrir », « Enregistrer » ou « Choisir ce dossier »."""
        if not self._choix:
            return
        mode = self._choix["mode"]
        choisis = [f for f in self._entrees.fiches if f["choisi"]]
        ici = self._lieu if self._lieu not in (CEPC, CORBEILLE) else ""
        if mode == "ouvrir":
            if len(choisis) == 1 and choisis[0]["dossier"]:
                self._ouvrir_lieu(choisis[0]["chemin"])
                return
            chemins = [f["chemin"] for f in choisis if not f["dossier"]]
            if not chemins:
                self._on_dit("Choisissez d'abord un fichier.")
                return
        elif mode == "dossier":
            chemins = [choisis[0]["chemin"]] if len(choisis) == 1 and choisis[0]["dossier"] else [ici] if ici else []
            if not chemins:
                self._on_dit("Ouvrez d'abord le dossier voulu.")
                return
        else:
            nom = nom.strip()
            if not ici or not os.access(ici, os.W_OK):
                self._on_dit("On ne peut pas enregistrer ici : ouvrez un dossier à vous.")
                return
            if not nom or "/" in nom or nom in (".", ".."):
                self._on_dit("Donnez un nom au fichier (sans « / »).")
                return
            chemin = os.path.join(ici, nom)
            if os.path.isdir(chemin):
                self._ouvrir_lieu(chemin)
                return
            if os.path.lexists(chemin) and not remplacer:
                self.remplacerDemande.emit(nom)
                return
            chemins = [chemin]
        self.reponse = {"uris": [QUrl.fromLocalFile(c).toString(QUrl.FullyEncoded) for c in chemins],
                        "filtre": self._choix_filtre}
        QGuiApplication.quit()

    @Slot()
    def annulerChoix(self):
        if self._choix:
            QGuiApplication.quit()

    # ---- gestes sur les fichiers
    @Slot()
    def nouveauDossier(self):
        if not self.ecriture:
            return
        nom = nom_libre(self._lieu, "Nouveau dossier")
        try:
            os.mkdir(os.path.join(self._lieu, nom))
        except OSError:
            self._on_dit("Le dossier n'a pas pu être créé ici.")
            return
        self._a_choisir, self._a_renommer = [nom], nom
        self._lire()

    @Slot(int, str)
    def renommer(self, rang, nom):
        if 0 <= rang < len(self._entrees.fiches):
            self.renommerDe(self._entrees.fiches[rang]["nom"], nom)

    @Slot(str, str)
    def renommerDe(self, ancien, nom):
        """Donne un nouveau nom à l'entrée qui porte ce nom. La fenêtre la désigne par son nom et non par son rang :
        la liste a pu être relue pendant la saisie, et le même rang désigner alors un autre fichier."""
        nom = nom.strip()
        f = next((x for x in self._toutes if x["nom"] == ancien), None)
        if f is None or self._lieu in (CEPC, CORBEILLE):
            return
        if not nom or nom == f["nom"]:
            return
        if "/" in nom or nom in (".", ".."):
            self._on_dit("Un nom ne peut pas contenir « / ».")
            return
        cible = os.path.join(self._lieu, nom)
        if os.path.lexists(cible):
            self._on_dit("Ce nom est déjà pris dans ce dossier.")
            return
        try:
            os.rename(f["chemin"], cible)
        except OSError:
            self._on_dit("Ce nom n'a pas pu être donné.")
            return
        self._a_choisir = [nom]
        self._lire()

    def _vers_presse_papiers(self, couper):
        chemins = self._choisis()
        if not chemins or self._lieu == CORBEILLE:
            return
        donnees = QMimeData()
        donnees.setUrls([QUrl.fromLocalFile(c) for c in chemins])
        donnees.setData("application/x-kde-cutselection", b"1" if couper else b"0")
        donnees.setData("x-special/gnome-copied-files",
                        (("cut" if couper else "copy") + "\n" + "\n".join("file://" + quote(c) for c in chemins)).encode())
        QGuiApplication.clipboard().setMimeData(donnees)
        n = len(chemins)
        self._on_dit(f"{n} élément{'s' if n > 1 else ''} prêt{'s' if n > 1 else ''} à être {'déplacé' if couper else 'copié'}{'s' if n > 1 else ''} : ouvrez le dossier voulu, puis « Coller ».")

    @Slot()
    def copier(self):
        self._vers_presse_papiers(False)

    @Slot()
    def couper(self):
        self._vers_presse_papiers(True)

    @Slot()
    def coller(self):
        donnees = QGuiApplication.clipboard().mimeData()
        if not donnees or not donnees.hasUrls() or not self.ecriture or self._travail["texte"]:
            return
        sources = [u.toLocalFile() for u in donnees.urls() if u.isLocalFile()]
        couper = bytes(donnees.data("application/x-kde-cutselection")) == b"1" \
            or bytes(donnees.data("x-special/gnome-copied-files")).startswith(b"cut")
        self.transferer(sources, self._lieu, couper)
        if couper:
            QGuiApplication.clipboard().clear()

    # ---- glisser-déposer
    @Slot()
    def glisser(self):
        """Emporte les entrées choisies au bout de la souris : vers une autre application (navigateur,
        messagerie…) ou vers un autre dossier. Rend la main quand le geste est fini."""
        chemins = self._choisis()
        fenetre = QGuiApplication.focusWindow() or next(iter(QGuiApplication.topLevelWindows()), None)
        if not chemins or fenetre is None or self._lieu in (CEPC, CORBEILLE) or self._glisse:
            return
        donnees = QMimeData()
        donnees.setUrls([QUrl.fromLocalFile(c) for c in chemins])
        geste = QDrag(fenetre)
        geste.setMimeData(donnees)
        geste.setPixmap(vignette_glisser(chemins))
        geste.setHotSpot(QPoint(18, 18))
        self._glisse = True
        try:
            geste.exec(Qt.CopyAction | Qt.MoveAction, Qt.CopyAction)
        finally:
            self._glisse = False

    @Slot("QVariantList", str)
    def deposer(self, adresses, cible):
        """Des fichiers lâchés sur un dossier (cible) ou dans le dossier ouvert (cible vide).

        Venus d'ici, ils sont déplacés, comme dans tout explorateur ; venus d'une autre application,
        ils sont copiés. Rien n'est jamais écrasé (« nom (2) »)."""
        cible = cible or self._lieu
        if cible in (CEPC, CORBEILLE) or not os.path.isdir(cible) or not os.access(cible, os.W_OK):
            self._on_dit("On ne peut pas déposer de fichiers ici.")
            return
        if self._travail["texte"]:
            return
        sources = []
        for a in adresses:
            u = QUrl(a) if not isinstance(a, QUrl) else a
            if u.isLocalFile() and os.path.dirname(u.toLocalFile().rstrip("/")) != cible and u.toLocalFile() != cible:
                sources.append(u.toLocalFile())
        if sources:
            self.transferer(sources, cible, self._glisse)

    def transferer(self, sources, cible, deplacer):
        """Copie ou déplace des fichiers vers un dossier, hors du fil de l'interface, avec l'avancement."""
        sources = [s for s in sources if os.path.lexists(s)]
        if not sources:
            return
        for s in sources:           # un dossier ne se copie pas dans lui-même
            if os.path.isdir(s) and not os.path.islink(s) and (cible == s or cible.startswith(s.rstrip("/") + "/")):
                self._on_dit("Un dossier ne peut pas être copié dans lui-même.")
                return
        verbe = "Déplacement" if deplacer else "Copie"
        self._arret.clear()
        self._on_avance(verbe + "…", 0.0)

        def travail():
            faits, noms = 0, []
            try:
                # même disque : un déplacement est immédiat, rien à mesurer
                directs = deplacer and all(os.stat(os.path.dirname(s)).st_dev == os.stat(cible).st_dev for s in sources)
                total = 1 if directs else max(1, sum(poids(s) for s in sources))
                for s in sources:
                    if self._arret.is_set():
                        break
                    if deplacer and os.path.dirname(s) == cible:
                        continue            # déjà à sa place
                    nom = nom_libre(cible, os.path.basename(s.rstrip("/")))
                    arrivee = os.path.join(cible, nom)
                    if directs:
                        os.rename(s, arrivee)
                    else:
                        faits = self._copier(s, arrivee, faits, total, verbe)
                        if self._arret.is_set():
                            break
                        if deplacer:        # l'original n'est retiré qu'une fois la copie entière
                            if os.path.isdir(s) and not os.path.islink(s):
                                shutil.rmtree(s)
                            else:
                                os.unlink(s)
                    noms.append(nom)
                self._a_choisir = noms
                self._fini.emit("Arrêté : ce qui était déjà copié est resté en place." if self._arret.is_set() else "")
            except PermissionError:
                self._fini.emit(f"{verbe} impossible : vous n'avez pas le droit d'écrire ici ou de lire la source.")
            except OSError as e:
                plein = getattr(e, "errno", 0) == 28
                self._fini.emit(f"{verbe} interrompu" + (" : il n'y a plus de place sur ce disque." if plein else "."))
        threading.Thread(target=travail, daemon=True).start()

    def _copier(self, source, arrivee, faits, total, verbe):
        """Copie un fichier ou un dossier entier en signalant l'avancement ; renvoie les octets faits."""
        if os.path.islink(source):
            os.symlink(os.readlink(source), arrivee)
            return faits
        if os.path.isdir(source):
            os.mkdir(arrivee)
            with os.scandir(source) as it:
                for e in it:
                    if self._arret.is_set():
                        return faits
                    faits = self._copier(e.path, os.path.join(arrivee, e.name), faits, total, verbe)
            shutil.copystat(source, arrivee, follow_symlinks=False)
            return faits
        if not os.path.isfile(source):
            return faits                    # tube, périphérique… : laissé de côté
        dernier = faits
        with open(source, "rb") as lu, open(arrivee, "wb") as ecrit:
            while True:
                if self._arret.is_set():
                    break
                bloc = lu.read(4 * 1024 * 1024)
                if not bloc:
                    break
                ecrit.write(bloc)
                faits += len(bloc)
                if faits - dernier >= 16 * 1024 * 1024 or faits >= total:
                    dernier = faits
                    self._avance.emit(f"{verbe} de « {os.path.basename(source)} »  ·  {P.human(faits)} sur {P.human(total)}", min(1.0, faits / total))
        if self._arret.is_set():
            try:
                os.unlink(arrivee)          # un fichier à moitié copié ne sert à rien
            except OSError:
                pass
            return faits
        shutil.copystat(source, arrivee, follow_symlinks=False)
        return faits

    @Slot()
    def arreter(self):
        self._arret.set()

    @Slot()
    def supprimer(self):
        """Envoie la sélection à la corbeille."""
        chemins = self._choisis()
        if not chemins or self._lieu in (CEPC, CORBEILLE) or self._travail["texte"]:
            return
        self._on_avance("Envoi à la corbeille…", -1)

        def travail():
            code, _, erreur = P.sh(["gio", "trash", "--"] + chemins, 300)
            n = len(chemins)
            self._fini.emit(f"{n} élément{'s' if n > 1 else ''} dans la corbeille." if code == 0
                            else "Tout n'a pas pu aller à la corbeille." + (f" ({erreur.splitlines()[-1]})" if erreur else ""))
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def supprimerDefinitivement(self):
        """Supprime la sélection pour de bon, sans passer par la corbeille (Maj+Suppr ; la fenêtre le demande
        d'abord). Dans la corbeille : supprime les éléments choisis."""
        if self._lieu == CEPC or self._travail["texte"]:
            return
        dans_corbeille = self._lieu == CORBEILLE
        fiches = [f for f in self._entrees.fiches if f["choisi"]]
        if not fiches:
            return
        self._on_avance("Suppression…", -1)

        def travail():
            rates = 0
            for f in fiches:
                chemin = f["chemin"]
                try:
                    if os.path.isdir(chemin) and not os.path.islink(chemin):
                        shutil.rmtree(chemin)
                    else:
                        os.unlink(chemin)
                    if dans_corbeille:
                        try:
                            os.unlink(os.path.join(CORBEILLE_INFOS, f["nom"] + ".trashinfo"))
                        except OSError:
                            pass
                except OSError:
                    rates += 1
            n = len(fiches) - rates
            if rates:
                self._fini.emit("Tout n'a pas pu être supprimé." if n else "La suppression a échoué : vérifiez que vous avez le droit de modifier ce dossier.")
            else:
                self._fini.emit(f"{n} élément{'s' if n > 1 else ''} supprimé{'s' if n > 1 else ''} définitivement.")
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def restaurer(self):
        """Corbeille : remet la sélection là d'où elle vient."""
        if self._lieu != CORBEILLE:
            return
        rates = 0
        for f in [f for f in self._entrees.fiches if f["choisi"]]:
            info = os.path.join(CORBEILLE_INFOS, f["nom"] + ".trashinfo")
            origine = next((unquote(ligne[5:].strip()) for ligne in P.read(info).splitlines() if ligne.startswith("Path=")), "")
            if not origine:
                rates += 1
                continue
            if not os.path.isabs(origine):
                origine = os.path.join(os.path.dirname(os.path.dirname(CORBEILLE_FICHIERS)), origine)
            try:
                os.makedirs(os.path.dirname(origine), exist_ok=True)
                os.rename(f["chemin"], os.path.join(os.path.dirname(origine), nom_libre(os.path.dirname(origine), os.path.basename(origine))))
                os.unlink(info)
            except OSError:
                rates += 1
        self._on_dit("Tout n'a pas pu être remis en place." if rates else "Remis en place.")
        self._lire()

    @Slot()
    def viderCorbeille(self):
        if self._travail["texte"]:
            return
        self._on_avance("Vidage de la corbeille…", -1)

        def travail():
            # la corbeille du dossier personnel est vidée ici même ; celles des autres disques par le système
            rates = 0
            for dossier in (CORBEILLE_FICHIERS, CORBEILLE_INFOS):
                try:
                    entrees = list(os.scandir(dossier))
                except OSError:
                    continue
                for e in entrees:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            shutil.rmtree(e.path)
                        else:
                            os.unlink(e.path)
                    except OSError:
                        rates += 1
            P.sh(["gio", "trash", "--empty"], 600)
            self._fini.emit("Tout n'a pas pu être supprimé de la corbeille." if rates else "Corbeille vidée.")
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def nouvelleFenetre(self):
        lieu = self._lieu if self._lieu not in (CEPC, CORBEILLE) else ""
        lancer([sys.executable, os.path.abspath(__file__), "--nouvelle"] + ([lieu] if lieu else []))


def convient(nom, motifs, mimes):
    """Le fichier passe-t-il le filtre choisi : par son nom (« *.png ») ou par son type (« image/* ») ?"""
    bas = nom.casefold()
    if any(fnmatch.fnmatchcase(bas, m.casefold()) for m in motifs):
        return True
    if not mimes:
        return False
    genre = MIMES.mimeTypeForFile(nom, QMimeDatabase.MatchExtension)
    return any(genre.inherits(m) if "*" not in m else fnmatch.fnmatchcase(genre.name(), m) for m in mimes)


def vignette_glisser(chemins):
    """Ce qu'on voit au bout de la souris pendant le geste : l'image elle-même pour une image,
    sinon une étiquette avec le nom (ou le nombre d'éléments)."""
    if len(chemins) == 1:
        lecteur = QImageReader(chemins[0])
        lecteur.setAutoTransform(True)
        taille = lecteur.size()
        if taille.isValid() and taille.width() * taille.height() < 60_000_000:
            lecteur.setScaledSize(taille.scaled(128, 128, Qt.KeepAspectRatio))
            image = lecteur.read()
            if not image.isNull():
                return QPixmap.fromImage(image)
    texte = os.path.basename(chemins[0].rstrip("/")) if len(chemins) == 1 else f"{len(chemins)} éléments"
    police = QFont("Inter", 10)
    largeur = min(280, QFontMetrics(police).horizontalAdvance(texte) + 28)
    image = QPixmap(largeur, 34)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(255, 255, 255, 40))
    p.setBrush(QColor(8, 14, 22, 235))
    p.drawRoundedRect(QRectF(0.5, 0.5, largeur - 1, 33), 9, 9)
    p.setPen(QColor("#e6fcff"))
    p.setFont(police)
    p.drawText(QRectF(14, 0, largeur - 28, 34), Qt.AlignVCenter | Qt.AlignLeft,
               QFontMetrics(police).elidedText(texte, Qt.ElideMiddle, largeur - 28))
    p.end()
    return image


def lancer(cmd):
    """Lance un programme sans l'attendre, et sans laisser de processus fantôme derrière lui."""
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        threading.Thread(target=p.wait, daemon=True).start()
    except OSError:
        pass


def lieu_demande(arguments):
    """Dossier donné sur la ligne de commande (chemin ou adresse file://) ; un fichier donne son dossier."""
    for a in arguments:
        if a.startswith("--"):
            continue
        if a.startswith("trash:"):
            return CORBEILLE
        if a == CEPC:
            return CEPC
        chemin = QUrl(a).toLocalFile() if a.startswith("file:") else os.path.abspath(os.path.expanduser(a))
        if os.path.isdir(chemin):
            return chemin
        if os.path.exists(chemin):
            return os.path.dirname(chemin)
    return ""


def choix_demande(arguments):
    """« --choisir '{…}' » : la demande d'une autre application, passée par aetheros-portail.
    Rend None hors de ce mode, ou la demande remise d'aplomb."""
    if "--choisir" not in arguments:
        return None
    try:
        c = json.loads(arguments[arguments.index("--choisir") + 1])
    except (IndexError, ValueError):
        c = {}
    if not isinstance(c, dict):
        c = {}
    c["mode"] = c.get("mode") if c.get("mode") in ("ouvrir", "enregistrer", "dossier") else "ouvrir"
    c["titre"] = str(c.get("titre") or {"ouvrir": "Ouvrir un fichier", "enregistrer": "Enregistrer sous",
                                         "dossier": "Choisir un dossier"}[c["mode"]])
    c["filtres"] = [f for f in c.get("filtres") or [] if isinstance(f, dict) and (f.get("motifs") or f.get("mimes"))]
    return c


def main():
    choix = choix_demande(sys.argv[1:])
    if choix is not None:
        # le dossier de départ : celui que l'application propose, sinon l'accueil
        voulu = str(choix.get("dossier") or "")
        sys.argv = [sys.argv[0], "--nouvelle", voulu if os.path.isdir(voulu) else HOME]
    depart = lieu_demande(sys.argv[1:])
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Fichiers")
    app.setDesktopFileName("aetheros-fichiers")
    app.setWindowIcon(QIcon.fromTheme("system-file-manager"))

    # Une fenêtre suffit le plus souvent : un second lancement lui passe le dossier demandé.
    # « Nouvelle fenêtre » (Ctrl+N) en ouvre une autre, à part.
    serveur = None
    if "--nouvelle" not in sys.argv:
        sonde = QLocalSocket()
        sonde.connectToServer(SOCKET)
        if sonde.waitForConnected(300):
            sonde.write((depart or "-").encode())
            sonde.waitForBytesWritten(500)
            return 0
        QLocalServer.removeServer(SOCKET)
        serveur = QLocalServer()
        serveur.listen(SOCKET)

    backend = Backend(depart, choix)

    def reveil():
        conn = serveur.nextPendingConnection()
        if conn and conn.waitForReadyRead(500):
            voulu = bytes(conn.readAll()).decode("utf-8", "replace")
            if voulu != "-":
                backend.aller(voulu)
            backend.relireDisques()
        backend.raiseRequested.emit()
    if serveur:
        serveur.newConnection.connect(reveil)

    moteur = QQmlApplicationEngine()
    moteur.addImportPath(P.COMMUN)
    P.regler_moteur(moteur)
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not moteur.rootObjects():
        return 1
    backend.relireDisques()
    if depart and depart != CEPC:
        reel = backend._dossier_reel()
        if os.path.isdir(reel):
            backend._veille.addPath(reel)
        backend._lire()
    code = app.exec()
    if choix is not None:
        # la réponse pour aetheros-portail : les adresses choisies, ou l'abandon (fenêtre fermée)
        print(json.dumps(backend.reponse or {"annule": True}), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
