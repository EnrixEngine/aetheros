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
import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from urllib.parse import quote, unquote

ICI = os.path.dirname(os.path.abspath(__file__))
# les disques, le thème et les réglages du moteur sont ceux de l'application Paramètres
for dossier in (os.path.join(ICI, "../parametres"), "/usr/share/aetheros/parametres"):
    if os.path.isfile(os.path.join(dossier, "aetheros_parametres.py")):
        sys.path.insert(0, os.path.normpath(dossier))
        break
import aetheros_parametres as P  # noqa: E402
import archives  # noqa: E402
import ouvrir_avec  # noqa: E402

from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QFileSystemWatcher, QMimeData,  # noqa: E402
                            QMimeDatabase, QModelIndex, QObject, QPoint, QRectF, Qt, QTimer, QUrl, Signal, Slot)
from PySide6.QtGui import (QColor, QDrag, QFont, QFontMetrics, QGuiApplication, QIcon, QImageReader,  # noqa: E402
                           QPainter, QPixmap)
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickImageProvider  # noqa: E402

SOCKET = "aetheros-fichiers"
HOME = P.HOME
CEPC, CORBEILLE = "cepc", "corbeille"
ARCHIVE = "archive:"        # une archive ouverte comme un dossier : « archive:/chemin/du/fichier.zip//dossier/dedans »
CACHE_ARCHIVES = os.path.join(HOME, ".cache/aetheros/archives")
CORBEILLE_FICHIERS = os.path.join(HOME, ".local/share/Trash/files")
CORBEILLE_INFOS = os.path.join(HOME, ".local/share/Trash/info")
DOSSIERS = [("", "Accueil", "accueil"), ("DESKTOP", "Bureau", "dossier"), ("DOWNLOAD", "Téléchargements", "dossier"),
            ("DOCUMENTS", "Documents", "dossier"), ("PICTURES", "Images", "dossier"), ("MUSIC", "Musique", "dossier"),
            ("VIDEOS", "Vidéos", "dossier")]
ARCHIVES = ("zip", "x-tar", "x-7z", "x-rar", "vnd.rar", "gzip", "x-xz", "x-bzip", "zstd", "x-compressed", "x-archive", "x-cd-image", "x-iso9660")
PROGRAMMES = ("x-ms-dos-executable", "x-msdownload", "x-msi", "x-executable", "x-shellscript", "x-desktop",
              "vnd.appimage", "x-sharedlib", "vnd.microsoft.portable-executable", "x-ms-shortcut", "x-pie-executable", "x-elf")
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


def nom_libre(dossier, nom, est_dossier=False):
    """Un nom que rien n'occupe dans ce dossier : « rapport.pdf », sinon « rapport (2).pdf »… Un dossier n'a pas
    d'extension : « outil-1.0 » devient « outil-1.0 (2) »."""
    if not os.path.lexists(os.path.join(dossier, nom)):
        return nom
    base, ext = (nom, "") if est_dossier else os.path.splitext(nom)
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


def type_de(chemin, est_dossier=False):
    """Le type de contenu d'un fichier (par son nom, et par son début quand le nom ne dit rien)."""
    return MIMES.mimeTypeForName("inode/directory") if est_dossier else MIMES.mimeTypeForFile(chemin)


def octets_dits(n):
    """« 3,2 Mo (3 245 112 octets) » : la taille lisible, puis l'exacte."""
    exact = f"{n:,}".replace(",", "\u202f") + (" octets" if n > 1 else " octet")
    return exact if n < 1024 else f"{P.human(n)} ({exact})"


def contenu_dit(fichiers, dossiers):
    """« 12 fichiers, 3 dossiers » ; '' pour un dossier vide."""
    morceaux = []
    if fichiers:
        morceaux.append(f"{fichiers} fichier{'s' if fichiers > 1 else ''}")
    if dossiers:
        morceaux.append(f"{dossiers} dossier{'s' if dossiers > 1 else ''}")
    return ", ".join(morceaux) or "Vide"


def date_dite(secondes):
    return datetime.datetime.fromtimestamp(secondes).strftime("%d/%m/%Y %H:%M")


def creation(chemin):
    """La date de création, quand le disque la note (Python ne la donne pas sous Linux : on la demande à stat)."""
    try:
        r = subprocess.run(["stat", "--format=%W", "--", chemin], capture_output=True, text=True, timeout=5)
        return int(r.stdout.strip() or 0) if r.returncode == 0 else 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def mesurer(chemins, pas=None, arret=None):
    """Poids et contenu de ces fichiers et dossiers, sans suivre les liens : (octets, fichiers, dossiers).
    `pas(octets, fichiers, dossiers)` est appelé de temps en temps ; `arret` (Event) interrompt."""
    octets = fichiers = dossiers = 0
    vu = 0.0
    for chemin in chemins:
        if os.path.islink(chemin) or not os.path.isdir(chemin):
            try:
                octets += os.lstat(chemin).st_size
            except OSError:
                pass
            fichiers += 1
            continue
        if len(chemins) > 1:
            dossiers += 1
        for racine, sous, noms in os.walk(chemin, onerror=lambda e: None):
            if arret is not None and arret.is_set():
                return octets, fichiers, dossiers
            dossiers += len(sous)
            fichiers += len(noms)
            for nom in noms:
                try:
                    octets += os.lstat(os.path.join(racine, nom)).st_size
                except OSError:
                    pass
            if pas and time.monotonic() - vu > 0.25:
                vu = time.monotonic()
                pas(octets, fichiers, dossiers)
    return octets, fichiers, dossiers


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


def lieu_archive(fichier, dedans=""):
    return ARCHIVE + os.path.abspath(fichier) + "//" + dedans.strip("/")


def dans_archive(lieu):
    """(fichier de l'archive, dossier ouvert dedans) si ce lieu est une archive, sinon None. Un chemin
    absolu remis d'aplomb ne contient jamais « // » : le premier sépare donc le fichier de l'intérieur."""
    if not lieu.startswith(ARCHIVE):
        return None
    fichier, _, dedans = lieu[len(ARCHIVE):].partition("//")
    return fichier, dedans.strip("/")


def reel(lieu):
    """Vrai pour un vrai dossier du disque (ni « Ce PC », ni la corbeille, ni l'intérieur d'une archive)."""
    return lieu not in (CEPC, CORBEILLE) and not lieu.startswith(ARCHIVE)


def fiches_archive(fichier, membres, dedans):
    """Les entrées d'un dossier de l'archive, au format de lire_dossier."""
    fiches = []
    for m in archives.contenu(membres, dedans):
        if m["dossier"]:
            genre, famille = "Dossier", "dossier"
        else:
            mime = MIMES.mimeTypeForFile(m["nom"], QMimeDatabase.MatchMode.MatchExtension)
            ext = os.path.splitext(m["nom"])[1][1:]
            genre = ("Fichier " + ext.upper() if ext and len(ext) <= 8 and ext.isalnum() else "Fichier") if mime.isDefault() else (mime.comment() or "Fichier")
            genre, famille = genre[0].upper() + genre[1:], categorie(mime.name())
        fiches.append({"nom": m["nom"], "chemin": lieu_archive(fichier, m["chemin"]), "dossier": m["dossier"], "octets": m["octets"],
                       "taille": "" if m["dossier"] else P.human(m["octets"]), "date": m["date"],
                       "modifie": datetime.datetime.fromtimestamp(m["date"]).strftime("%d/%m/%Y %H:%M") if m["date"] else "",
                       "genre": genre, "famille": famille, "image": False, "cache": False, "choisi": False})
    return fiches


def ranger_cache_archives(jours=2):
    """Retire les fichiers ouverts depuis une archive il y a plus de deux jours (notre dossier de cache seulement)."""
    try:
        with os.scandir(CACHE_ARCHIVES) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False) and e.stat(follow_symlinks=False).st_mtime < datetime.datetime.now().timestamp() - jours * 86400:
                    shutil.rmtree(e.path, ignore_errors=True)
    except OSError:
        pass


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
    proprietesChanged = Signal()
    _mesure = Signal(int, object, bool)
    _lu = Signal(int, object, str)
    _disques_lus = Signal(object)
    _place_prete = Signal()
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
        self._a_montrer = ""              # nom à amener à l'écran après la prochaine lecture (« Afficher dans le dossier »)
        self._membres = {}                # archive ouverte : {"fichier", "cle", "liste"} (son contenu, lu une fois)
        self._proprietes = {}             # ce que montre la fenêtre « Propriétés »
        self._mesure_no = 0               # numéro de la mesure en cours : les plus anciennes sont ignorées
        self._mesure_arret = threading.Event()
        self._veille = QFileSystemWatcher()
        self._veille.directoryChanged.connect(lambda _: self._relire_bientot.start())
        self._relire_bientot = QTimer(interval=350, singleShot=True)
        self._relire_bientot.timeout.connect(self._lire)
        self._efface_avis = QTimer(interval=6000, singleShot=True)
        self._efface_avis.timeout.connect(lambda: self._on_dit(""))
        self._lu.connect(self._on_lu)
        self._disques_lus.connect(self._on_disques)
        self._places, self._places_en_cours = {}, set()
        self._place_prete.connect(self.disquesChanged)
        self._dit.connect(self._on_dit)
        self._avance.connect(self._on_avance)
        self._fini.connect(self._on_fini)
        self._aller.connect(self.aller)
        self._mesure.connect(self._on_mesure)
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
        a = dans_archive(self._lieu)
        if a:
            return os.path.basename(a[1]) or os.path.basename(a[0])
        connu = next((d["nom"] for d in self._dossiers if d["chemin"] == self._lieu), "")
        disque = next((v["nom"] for v in self._disques if v["dossier"] == self._lieu and not v["systeme"]), "")
        return connu or disque or os.path.basename(self._lieu) or "Système"

    @Property("QVariantList", notify=lieuChanged)
    def fil(self):
        """Le chemin, maillon par maillon : [{nom, chemin}] ; il part du dossier personnel ou du disque."""
        if self._lieu in (CEPC, CORBEILLE):
            return [{"nom": self.titre, "chemin": self._lieu}]
        a = dans_archive(self._lieu)
        lieu = os.path.dirname(a[0]) if a else self._lieu
        racines = [(HOME, "Accueil")] + [(v["dossier"], v["nom"]) for v in self._disques if v["dossier"] and not v["systeme"]]
        racines.sort(key=lambda r: -len(r[0]))
        base, nom = next(((r, n) for r, n in racines if lieu == r or lieu.startswith(r.rstrip("/") + "/")), ("/", "Système"))
        maillons, chemin = [{"nom": nom, "chemin": base}], base
        for part in [p for p in lieu[len(base):].split("/") if p]:
            chemin = os.path.join(chemin, part)
            maillons.append({"nom": part, "chemin": chemin})
        if a:                               # l'archive, puis les dossiers ouverts dedans
            maillons.append({"nom": os.path.basename(a[0]), "chemin": lieu_archive(a[0])})
            dedans = ""
            for part in [p for p in a[1].split("/") if p]:
                dedans = (dedans + "/" + part).strip("/")
                maillons.append({"nom": part, "chemin": lieu_archive(a[0], dedans)})
        return maillons

    @Property("QVariantMap", notify=etatChanged)
    def archive(self):
        """L'archive ouverte comme un dossier : {"actif", "nom", "fichier", "resume"} ; {"actif": False} ailleurs."""
        a = dans_archive(self._lieu)
        if not a:
            return {"actif": False, "nom": "", "fichier": "", "resume": ""}
        liste = self._membres.get("liste") if self._membres.get("fichier") == a[0] else None
        texte = ""
        if liste is not None:
            n, octets = archives.resume(liste)
            texte = f"{n} fichier{'s' if n > 1 else ''}  ·  {P.human(octets)} une fois extraite"
        return {"actif": True, "nom": os.path.basename(a[0]), "fichier": a[0], "resume": texte}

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
        return reel(self._lieu) and os.access(self._lieu, os.W_OK)

    @Property("QVariantMap", notify=etatChanged)
    def etat(self):
        choisis = [f for f in self._entrees.fiches if f["choisi"]]
        octets = sum(f["octets"] for f in choisis)
        n = len(self._entrees.fiches)
        compresses = reel(self._lieu) and bool(choisis) and all(not f["dossier"] and archives.connue(f["nom"]) for f in choisis)
        texte = "Lecture…" if self._chargement and not n else f"{n} élément{'s' if n > 1 else ''}" if n else ""
        if choisis:
            texte += f"  ·  {len(choisis)} sélectionné{'s' if len(choisis) > 1 else ''}"
            if octets and not any(f["dossier"] for f in choisis):
                texte += f" ({P.human(octets)})"
        return {"compte": n, "choisis": len(choisis), "texte": texte, "tri": self._tri, "inverse": self._inverse,
                "vue": self._vue, "caches": self._caches, "filtre": self._filtre, "erreur": self._erreur,
                "chargement": self._chargement, "seul": len(choisis) == 1, "archives": compresses}

    @Property("QVariantMap", notify=disquesChanged)
    def place(self):
        """La place du disque où se trouve le dossier affiché. Mesurée hors du fil de l'interface : sur un montage
        réseau qui ne répond plus, la mesure peut attendre longtemps et figerait la fenêtre."""
        if self._lieu in (CEPC,):
            return {}
        lieu = self._lieu
        vu = self._places.get(lieu)
        if vu is None or time.monotonic() - vu[0] > 5:
            self._mesurer_place(lieu)
        return vu[1] if vu else {}

    def _mesurer_place(self, lieu):
        if lieu in self._places_en_cours:
            return
        self._places_en_cours.add(lieu)

        def travail():
            valeur = {}
            try:
                a = dans_archive(lieu)
                du = shutil.disk_usage(HOME if lieu == CORBEILLE else os.path.dirname(a[0]) if a else lieu)
                ratio = 1 - du.free / du.total if du.total else 0
                valeur = {"texte": f"{P.taille_disque(du.free)} libres sur {P.taille_disque(du.total)}",
                          "ratio": ratio, "plein": ratio >= 0.9}
            except OSError:
                pass
            ancien = self._places.get(lieu)
            self._places[lieu] = (time.monotonic(), valeur)
            self._places_en_cours.discard(lieu)
            if ancien is None or ancien[1] != valeur:
                self._place_prete.emit()
        threading.Thread(target=travail, daemon=True).start()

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
        return CORBEILLE_FICHIERS if self._lieu == CORBEILLE else self._lieu          # une archive : rien à surveiller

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
        a = dans_archive(lieu)

        def travail():
            try:
                if a:
                    self._lu.emit(numero, fiches_archive(a[0], self._contenu_archive(a[0]), a[1]), "")
                    return
                if lieu == CORBEILLE and not os.path.isdir(chemin):
                    fiches = []
                else:
                    fiches = lire_dossier(chemin, caches, lieu == CORBEILLE)
                self._lu.emit(numero, fiches, "")
            except archives.Illisible as e:
                self._lu.emit(numero, [], str(e))
            except PermissionError:
                self._lu.emit(numero, [], "Vous n'avez pas le droit d'ouvrir ce dossier.")
            except OSError:
                self._lu.emit(numero, [], "Ce dossier ne peut pas être lu.")
        threading.Thread(target=travail, daemon=True).start()

    def _contenu_archive(self, fichier):
        """Le contenu de l'archive, lu une fois et gardé tant qu'elle ne change pas. Lève archives.Illisible."""
        try:
            st = os.stat(fichier)
            cle = (st.st_mtime_ns, st.st_size)
        except OSError as e:
            raise archives.Illisible("Cette archive n'existe plus.") from e
        if self._membres.get("fichier") == fichier and self._membres.get("cle") == cle:
            return self._membres["liste"]
        liste = archives.lire(fichier)
        self._membres = {"fichier": fichier, "cle": cle, "liste": liste}
        return liste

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
        if self._a_montrer:
            rang = next((i for i, f in enumerate(self._entrees.fiches) if f["nom"] == self._a_montrer), -1)
            self._a_montrer = ""
            if rang >= 0:
                self.montrer.emit(rang)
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
        a = dans_archive(lieu)
        if a:
            if not os.path.isfile(a[0]):
                self._on_dit("Cette archive n'existe plus.")
                return
            lieu = lieu_archive(*a)
        elif lieu not in (CEPC, CORBEILLE):
            lieu = os.path.abspath(lieu)
            if os.path.isfile(lieu) and archives.connue(os.path.basename(lieu)) and not self._choix:
                lieu = lieu_archive(lieu)       # une archive s'ouvre comme un dossier
            elif not os.path.isdir(lieu):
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
            dossier = self._dossier_reel()
            if os.path.isdir(dossier):
                self._veille.addPath(dossier)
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
        if texte and not os.path.isabs(texte) and reel(self._lieu):
            texte = os.path.join(self._lieu, texte)
        if os.path.isdir(texte) or (os.path.isfile(texte) and archives.connue(os.path.basename(texte)) and not self._choix):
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
        a = dans_archive(self._lieu)
        if a:                               # dans l'archive : le dossier du dessus, puis celui où elle se trouve
            if a[1]:
                self._ouvrir_lieu(lieu_archive(a[0], os.path.dirname(a[1])))
            else:
                self._a_choisir, self._a_montrer = [os.path.basename(a[0])], os.path.basename(a[0])
                self._ouvrir_lieu(os.path.dirname(a[0]))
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
        elif dans_archive(self._lieu):
            self._ouvrir_membre(f)
        elif archives.connue(f["nom"]):
            self._ouvrir_lieu(f["chemin"])      # une archive s'ouvre ici, comme un dossier
        else:
            cmd, refus = commande_ouverture(f["chemin"])
            if refus:
                self._on_dit(refus)
            else:
                lancer(cmd)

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
    def nomPremier(self):
        """Le nom du premier élément choisi (pour le dire dans une demande de confirmation)."""
        return next((f["nom"] for f in self._entrees.fiches if f["choisi"]), "")

    def _choisis(self):
        return [f["chemin"] for f in self._entrees.fiches if f["choisi"]]

    def _seul(self):
        choisis = [f for f in self._entrees.fiches if f["choisi"]]
        return choisis[0] if len(choisis) == 1 else None

    # ---- ouvrir avec
    @Slot(result="QVariantMap")
    def applicationsPour(self):
        """Pour l'élément choisi : son nom, son type et les applications qui savent l'ouvrir."""
        f = self._seul()
        if not f or not reel(self._lieu):
            return {}
        mime = type_de(f["chemin"], f["dossier"])
        return {"nom": f["nom"], "genre": f["genre"], "type": mime.name(),
                "applis": ouvrir_avec.applications([mime.name()] + list(mime.allAncestors()))}

    @Slot(str, bool)
    def ouvrirAvec(self, lanceur, toujours):
        """Ouvre l'élément choisi avec cette application ; `toujours` en fait celle de ce type de fichier."""
        f = self._seul()
        if not f or not reel(self._lieu):
            return
        cmd = ouvrir_avec.commande(lanceur, [f["chemin"]])
        if not cmd:
            self._on_dit("Cette application n'est plus installée.")
            return
        if toujours and not ouvrir_avec.regler(type_de(f["chemin"], f["dossier"]).name(), lanceur):
            self._on_dit("Le choix n'a pas pu être enregistré.")
        lancer(cmd)

    # ---- propriétés
    @Property("QVariantMap", notify=proprietesChanged)
    def proprietes(self):
        return self._proprietes

    @Slot(bool)
    def montrerProprietes(self, selection):
        """Prépare la fenêtre « Propriétés » : de la sélection, ou du dossier ouvert s'il n'y en a pas."""
        if not reel(self._lieu):
            return
        choisis = [f for f in self._entrees.fiches if f["choisi"]] if selection else []
        self._mesure_arret.set()                 # une mesure précédente n'a plus lieu d'être
        self._mesure_arret = threading.Event()
        self._mesure_no += 1
        if len(choisis) > 1:
            chemins = [f["chemin"] for f in choisis]
            p = {"titre": f"{len(choisis)} éléments", "famille": "fichier", "chemin": "",
                 "lignes": [{"n": "Emplacement", "v": self._lieu}, {"n": "Taille", "v": "Calcul…"}, {"n": "Contenu", "v": "Calcul…"}]}
        else:
            chemin = choisis[0]["chemin"] if choisis else self._lieu
            p = self._fiche_proprietes(chemin, choisis[0] if choisis else None)
            if p is None:
                self._on_dit("Cet élément n'existe plus.")
                return
            chemins = [chemin]
        self._proprietes = p
        self.proprietesChanged.emit()
        if any(l["v"] == "Calcul…" for l in p["lignes"]):
            numero, arret = self._mesure_no, self._mesure_arret

            def travail():
                fait = mesurer(chemins, lambda *m: self._mesure.emit(numero, m, False), arret)
                if not arret.is_set():
                    self._mesure.emit(numero, fait, True)
            threading.Thread(target=travail, daemon=True).start()

    def _fiche_proprietes(self, chemin, fiche):
        try:
            st = os.lstat(chemin)
        except OSError:
            return None
        lien = os.path.islink(chemin)
        est_dossier = os.path.isdir(chemin) and not lien
        nom = os.path.basename(chemin.rstrip("/")) or chemin
        mime = type_de(chemin, est_dossier)
        if fiche:
            genre, famille = fiche["genre"], fiche["famille"]
        else:
            genre, famille = ("Dossier", "dossier") if est_dossier else (mime.comment() or "Fichier", categorie(mime.name()))
        lignes = [{"n": "Type", "v": ("Lien vers : " if lien else "") + genre},
                  {"n": "Emplacement", "v": os.path.dirname(chemin.rstrip("/")) or "/"}]
        if lien:
            try:
                lignes.append({"n": "Cible du lien", "v": os.readlink(chemin)})
            except OSError:
                pass
        if est_dossier:
            lignes += [{"n": "Taille", "v": "Calcul…"}, {"n": "Contenu", "v": "Calcul…"}]
        else:
            lignes.append({"n": "Taille", "v": octets_dits(st.st_size)})
        lignes.append({"n": "Modifié", "v": date_dite(st.st_mtime)})
        ne = creation(chemin)
        if ne > 0:
            lignes.append({"n": "Créé", "v": date_dite(ne)})
        ecrit = os.access(chemin, os.W_OK)
        lignes.append({"n": "Droits", "v": "Lecture et écriture" if ecrit else "Lecture seule" if os.access(chemin, os.R_OK) else "Aucun accès"})
        try:
            lignes.append({"n": "Propriétaire", "v": pwd.getpwuid(st.st_uid).pw_name})
        except KeyError:
            lignes.append({"n": "Propriétaire", "v": str(st.st_uid)})
        p = {"titre": nom, "famille": famille, "chemin": chemin, "lignes": lignes}
        if not est_dossier and not lien:
            lance = bool(st.st_mode & 0o111)
            # la case n'a de sens que pour ce qui peut être un programme (AppImage, script, jeu sans extension…)
            if lance or "programme" in (famille, categorie(mime.name())) or mime.isDefault():
                p["programme"] = {"coche": lance, "possible": st.st_uid == os.getuid()}
            if fiche and self._seul() is fiche:
                applis = ouvrir_avec.applications([mime.name()] + list(mime.allAncestors()))
                if applis:      # rien à dire d'un programme ou d'un type qu'aucune application n'ouvre
                    p["ouvre"] = next((a["nom"] for a in applis if a["defaut"]), "") or "Aucune application choisie"
        return p

    def _on_mesure(self, numero, mesure, fini):
        if numero != self._mesure_no or not self._proprietes:
            return
        octets, fichiers, dossiers = mesure
        attente = "" if fini else "…"
        for ligne in self._proprietes["lignes"]:
            if ligne["n"] == "Taille":
                ligne["v"] = octets_dits(octets) + attente
            elif ligne["n"] == "Contenu":
                ligne["v"] = contenu_dit(fichiers, dossiers) + attente
        self._proprietes = dict(self._proprietes)
        self.proprietesChanged.emit()

    @Slot()
    def fermerProprietes(self):
        self._mesure_arret.set()
        self._mesure_no += 1

    @Slot(bool)
    def setProgramme(self, oui):
        """Autorise (ou non) le fichier des propriétés à se lancer comme un programme."""
        chemin = self._proprietes.get("chemin") or ""
        if "programme" not in self._proprietes or not chemin:
            return
        try:
            mode = os.stat(chemin).st_mode & 0o7777
            # le droit de lancer suit le droit de lire : pour moi, mon groupe, les autres
            os.chmod(chemin, mode | ((mode & 0o444) >> 2) | 0o100 if oui else mode & ~0o111)
            fait = bool(os.stat(chemin).st_mode & 0o111)
        except OSError:
            self._on_dit("Ce droit n'a pas pu être changé.")
            return
        self._proprietes = dict(self._proprietes, programme={"coche": fait, "possible": True})
        self.proprietesChanged.emit()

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
        if f is None or not reel(self._lieu):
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
        if dans_archive(self._lieu):
            self._on_dit("Dans une archive, on extrait : choisissez « Extraire la sélection ».")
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
        if not chemins or fenetre is None or not reel(self._lieu) or self._glisse:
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
        if not reel(cible) or not os.path.isdir(cible) or not os.access(cible, os.W_OK):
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
                    nom = nom_libre(cible, os.path.basename(s.rstrip("/")), os.path.isdir(s) and not os.path.islink(s))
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
        if not chemins or not reel(self._lieu) or self._travail["texte"]:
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
        if self._lieu == CEPC or dans_archive(self._lieu) or self._travail["texte"]:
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
        self._on_dit("Tout n'a pas pu être restauré." if rates else "Restauré.")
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

    # ---- archives : ouvrir un fichier qui s'y trouve, extraire, compresser
    def _ouvrir_membre(self, f):
        """Double-clic sur un fichier de l'archive : il est extrait dans notre cache, puis ouvert par son application."""
        fichier, _ = dans_archive(self._lieu)
        chemin = dans_archive(f["chemin"])[1]
        if self._travail["texte"]:
            return
        self._arret.clear()
        self._on_avance("Ouverture de « " + f["nom"] + " »…", -1)

        def travail():
            try:
                membres = self._contenu_archive(fichier)
                st = os.stat(fichier)
                marque = hashlib.sha1(f"{fichier}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:16]
                dossier = os.path.join(CACHE_ARCHIVES, marque)
                cible = os.path.join(dossier, *chemin.split("/"))
                if not (os.path.isfile(cible) and os.path.getsize(cible) == f["octets"]):
                    os.makedirs(dossier, exist_ok=True)
                    neuf = tempfile.mkdtemp(prefix=".extraction-", dir=dossier)
                    try:
                        archives.extraire(fichier, neuf, [chemin], lambda nom, part: self._avance.emit("Ouverture de « " + f["nom"] + " »…", part),
                                          self._arret, membres)
                        if self._arret.is_set():
                            self._fini.emit("")
                            return
                        os.makedirs(os.path.dirname(cible), exist_ok=True)
                        os.replace(os.path.join(neuf, *chemin.split("/")), cible)
                    finally:
                        shutil.rmtree(neuf, ignore_errors=True)
                cmd, refus = commande_ouverture(cible)
                if cmd:
                    lancer(cmd)
                self._fini.emit(refus)
            except archives.Illisible as e:
                self._fini.emit(str(e))
            except OSError:
                self._fini.emit("Ce fichier n'a pas pu être sorti de l'archive.")
        threading.Thread(target=travail, daemon=True).start()

    @Slot(bool)
    def extraire(self, ailleurs):
        """Extrait. Dans une archive ouverte : la sélection, ou tout si rien n'est choisi. Dans un dossier : les
        archives choisies. `ailleurs` : demander d'abord le dossier d'arrivée (sinon, à côté de l'archive).

        Rien n'est écrasé ni mélangé : une archive qui ne contient qu'un dossier (ou un fichier) le pose tel quel,
        sous un nom libre ; sinon son contenu va dans un dossier neuf à son nom."""
        if self._travail["texte"] or self._choix:
            return
        a = dans_archive(self._lieu)
        if a:
            choisis = [dans_archive(f["chemin"])[1] for f in self._entrees.fiches if f["choisi"]]
            taches = [(a[0], choisis or None)]
        else:
            taches = [(f["chemin"], None) for f in self._entrees.fiches if f["choisi"] and not f["dossier"] and archives.connue(f["nom"])]
        if not taches:
            return
        depart = os.path.dirname(taches[0][0])
        self._arret.clear()
        self._on_avance("Extraction…", -1)

        def travail():
            arrivee = depart
            if ailleurs:
                arrivee = choisir_dossier("Extraire vers", depart)
                if not arrivee:
                    self._fini.emit("")
                    return
            if not os.path.isdir(arrivee) or not os.access(arrivee, os.W_OK):
                self._fini.emit("On ne peut pas écrire dans ce dossier : choisissez « Extraire vers… » pour en désigner un autre.")
                return
            poses, erreur = [], ""
            for fichier, voulus in taches:
                if self._arret.is_set():
                    break
                nom = os.path.basename(fichier)
                neuf = ""
                try:
                    membres = self._contenu_archive(fichier) if a else archives.lire(fichier)
                    neuf = tempfile.mkdtemp(prefix=".extraction-", dir=arrivee)
                    archives.extraire(fichier, neuf, voulus,
                                      lambda n, part, nom=nom: self._avance.emit(f"Extraction de « {nom} »" + (f"  ·  {n}" if n else "…"), part),
                                      self._arret, membres)
                    if self._arret.is_set():
                        break
                    # une sélection faite dans un sous-dossier arrive avec ses dossiers parents : on ne pose que ce qui a été choisi
                    racine = neuf
                    if voulus:
                        dedans = os.path.join(neuf, *a[1].split("/")) if a[1] else neuf
                        racine = dedans if os.path.isdir(dedans) else neuf
                    restes = sorted(os.listdir(racine))
                    if not restes:
                        erreur = "Cette archive est vide."
                    elif len(restes) == 1:
                        pose = nom_libre(arrivee, restes[0], os.path.isdir(os.path.join(racine, restes[0])))
                        os.rename(os.path.join(racine, restes[0]), os.path.join(arrivee, pose))
                        poses.append(pose)
                    else:
                        pose = nom_libre(arrivee, archives.sans_suffixe(nom), True)
                        if racine == neuf:
                            os.rename(neuf, os.path.join(arrivee, pose))
                            os.chmod(os.path.join(arrivee, pose), 0o755)
                            neuf = ""
                        else:
                            os.rename(racine, os.path.join(arrivee, pose))
                        poses.append(pose)
                except archives.Illisible as e:
                    erreur = str(e)
                except PermissionError:
                    erreur = "On ne peut pas écrire dans ce dossier."
                except OSError as e:
                    erreur = archives.PLEIN if getattr(e, "errno", 0) == 28 else "L'extraction a échoué."
                finally:
                    if neuf:
                        shutil.rmtree(neuf, ignore_errors=True)      # notre dossier de travail, et lui seul
            if poses:
                self._a_choisir, self._a_montrer = list(poses), poses[0]
                self._aller.emit(arrivee)
            if self._arret.is_set():
                self._fini.emit("Extraction arrêtée : rien n'a été laissé à moitié.")
            elif erreur:
                self._fini.emit(erreur)
            else:
                self._fini.emit(f"Extrait : « {poses[0]} »." if len(poses) == 1 else f"{len(poses)} archives extraites.")
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def compresser(self):
        """Range la sélection dans une archive .zip neuve, à côté d'elle (jamais par-dessus une autre)."""
        chemins = self._choisis()
        if not chemins or not reel(self._lieu) or not self.ecriture or self._travail["texte"] or self._choix:
            return
        lieu = self._lieu
        base = os.path.basename(chemins[0].rstrip("/")) if len(chemins) == 1 else os.path.basename(lieu) or "Archive"
        if len(chemins) == 1 and not os.path.isdir(chemins[0]):
            base = os.path.splitext(base)[0] or base
        nom = nom_libre(lieu, base + ".zip")
        partiel = os.path.join(lieu, "." + nom + ".partiel")
        self._arret.clear()
        self._on_avance("Compression…", 0.0)

        def travail():
            try:
                if os.path.lexists(partiel):
                    os.unlink(partiel)          # reste d'une compression interrompue, à notre nom
                n, liens = archives.compresser(chemins, partiel, lambda f, part: self._avance.emit(f"Compression de « {f} »", part), self._arret)
                if self._arret.is_set():
                    os.unlink(partiel)
                    self._fini.emit("Compression arrêtée.")
                    return
                os.rename(partiel, os.path.join(lieu, nom))
                self._a_choisir, self._a_montrer = [nom], nom
                self._fini.emit(f"Archive créée : « {nom} »." + (f" {liens} lien{'s' if liens > 1 else ''} laissé{'s' if liens > 1 else ''} de côté." if liens else ""))
            except archives.Illisible as e:
                try:
                    os.unlink(partiel)
                except OSError:
                    pass
                self._fini.emit(str(e))
            except OSError:
                self._fini.emit("L'archive n'a pas pu être créée ici.")
        threading.Thread(target=travail, daemon=True).start()

    # ---- clé ou disque externe : le retirer proprement
    @Slot(str)
    def ejecter(self, chemin):
        """Ferme toutes les partitions du disque amovible puis coupe son alimentation : il peut être débranché."""
        volume = next((v for v in self._disques if v["chemin"] == chemin), None)
        if not volume or not volume.get("amovible") or self._travail["texte"]:
            return
        freres = [v for v in self._disques if v.get("disque") == volume.get("disque")]
        if any(v["dossier"] and (self._lieu == v["dossier"] or self._lieu.startswith(v["dossier"].rstrip("/") + "/")
                                 or self._lieu.startswith(ARCHIVE + v["dossier"].rstrip("/") + "/")) for v in freres):
            self._ouvrir_lieu(CEPC)             # on ne reste pas dans un dossier qui va disparaître
        self._on_avance("Fermeture de " + volume["nom"] + "…", -1)

        def travail():
            for v in freres:
                if not v["dossier"]:
                    continue
                code, sortie, erreur = P.sh(["udisksctl", "unmount", "--no-user-interaction", "-b", v["chemin"]], 120)
                if code != 0:
                    occupe = "busy" in (sortie + erreur).lower()
                    self._fini.emit("Ce disque est encore utilisé : fermez les fichiers ouverts dessus, puis réessayez." if occupe
                                    else "Ce disque n'a pas pu être fermé.")
                    return
            if volume.get("disque"):
                P.sh(["udisksctl", "power-off", "--no-user-interaction", "-b", volume["disque"]], 60)
            self._fini.emit("« " + volume["nom"] + " » peut être débranché.")
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def nouvelleFenetre(self):
        a = dans_archive(self._lieu)
        lieu = a[0] if a else self._lieu if reel(self._lieu) else ""
        lancer([sys.executable, os.path.abspath(__file__), "--nouvelle"] + ([lieu] if lieu else []))


def choisir_dossier(titre, depart):
    """Demande un dossier par notre propre fenêtre de choix (une seconde fenêtre de l'explorateur) : son chemin,
    ou '' si la personne renonce."""
    demande = {"mode": "dossier", "titre": titre, "dossier": depart or HOME, "accepter": "Extraire ici"}
    programme = os.environ.get("AETHEROS_FICHIERS") or ""
    cmd = [programme] if programme else [sys.executable, os.path.abspath(__file__)]
    try:
        sortie = subprocess.run(cmd + ["--choisir", json.dumps(demande)], capture_output=True, text=True, timeout=1800,
                                stdin=subprocess.DEVNULL).stdout
        uris = json.loads(sortie.splitlines()[-1]).get("uris") or [] if sortie.strip() else []
        return QUrl(uris[0]).toLocalFile() if uris else ""
    except (OSError, ValueError, AttributeError, IndexError, subprocess.SubprocessError):
        return ""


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


class Logos(QQuickImageProvider):
    """Les vrais logos des applications (« Ouvrir avec ») : image://logo/<nom d'icône ou chemin>."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Pixmap)

    def requestPixmap(self, ident, taille, demandee):
        nom = unquote(ident)
        cote = max(demandee.width(), demandee.height()) if demandee.isValid() else 48
        icone = QIcon(nom) if nom.startswith("/") else QIcon.fromTheme(nom) if nom else QIcon()
        if icone.isNull():
            icone = QIcon.fromTheme("application-x-executable")
        image = icone.pixmap(cote, cote)
        if image.isNull():
            image = QPixmap(cote, cote)
            image.fill(Qt.transparent)
        if taille is not None:
            taille.setWidth(image.width())
            taille.setHeight(image.height())
        return image


WINDOWS = ("application/x-ms-dos-executable", "application/x-msdownload", "application/x-dosexec",
           "application/vnd.microsoft.portable-executable", "application/x-msi", "application/vnd.ms-msi")
LINUX = ("application/x-executable", "application/x-pie-executable", "application/vnd.appimage",
         "application/x-iso9660-appimage")


def commande_ouverture(chemin):
    """Ce qu'un double-clic lance pour ce fichier : (commande, '') ou (None, pourquoi on ne l'ouvre pas).

    D'ordinaire c'est xdg-open. Mais sous Plasma xdg-open passe par KIO, qui refuse tout programme (« le
    lancement d'exécutables n'est pas autorisé dans ce contexte ») : un programme Windows s'ouvre donc par
    l'application réglée pour lui (l'outil de compatibilité), un programme Linux se lance lui-même."""
    mime = type_de(chemin)
    if any(mime.inherits(t) for t in WINDOWS):
        applis = ouvrir_avec.applications([mime.name()] + list(mime.allAncestors()) + list(WINDOWS))
        for a in sorted(applis, key=lambda a: not a["defaut"]):
            cmd = ouvrir_avec.commande(a["id"], [chemin])
            if cmd:
                return cmd, ""
        return (["exedoctor", "gui", chemin], "") if shutil.which("exedoctor") else (["xdg-open", chemin], "")
    if any(mime.inherits(t) for t in LINUX) and not mime.inherits("text/plain"):     # pas les scripts : ils s'ouvrent en texte
        if os.access(chemin, os.X_OK):
            return [chemin], ""
        return None, ("Ce programme n'a pas encore le droit de se lancer. Dans un terminal : "
                      "chmod +x suivi du nom du fichier.")
    return ["xdg-open", chemin], ""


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
        if os.path.isfile(chemin) and archives.connue(os.path.basename(chemin)) and "--montrer" not in arguments and "--choisir" not in arguments:
            return lieu_archive(chemin)         # une archive ouverte depuis le navigateur : son contenu
        if os.path.exists(chemin):
            return os.path.dirname(chemin)
    return ""


def a_montrer(arguments):
    """« --montrer fichier » (le « Afficher dans le dossier » des navigateurs) : le nom à sélectionner dans son dossier."""
    if "--montrer" not in arguments:
        return ""
    for a in arguments:
        if not a.startswith("--"):
            chemin = QUrl(a).toLocalFile() if a.startswith("file:") else os.path.abspath(os.path.expanduser(a))
            return os.path.basename(chemin.rstrip("/")) if os.path.lexists(chemin) and not os.path.isdir(chemin) else ""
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
    vise = a_montrer(sys.argv[1:])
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
            sonde.write(((depart or "-") + ("\n" + vise if vise else "")).encode())
            sonde.waitForBytesWritten(500)
            return 0
        QLocalServer.removeServer(SOCKET)
        serveur = QLocalServer()
        serveur.listen(SOCKET)

    backend = Backend(depart, choix)
    if vise:
        backend._a_choisir, backend._a_montrer = [vise], vise
    if choix is None:
        threading.Thread(target=ranger_cache_archives, daemon=True).start()

    def reveil():
        conn = serveur.nextPendingConnection()
        if conn and conn.waitForReadyRead(500):
            voulu, _, nom = bytes(conn.readAll()).decode("utf-8", "replace").partition("\n")
            if nom:
                backend._a_choisir, backend._a_montrer = [nom], nom
            if voulu != "-":
                backend.aller(voulu)
            backend.relireDisques()
        backend.raiseRequested.emit()
    if serveur:
        serveur.newConnection.connect(reveil)

    moteur = QQmlApplicationEngine()
    moteur.addImportPath(P.COMMUN)
    P.regler_moteur(moteur)
    moteur.addImageProvider("logo", Logos())
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not moteur.rootObjects():
        return 1
    backend.relireDisques()
    if depart and depart != CEPC:
        dossier = backend._dossier_reel()
        if os.path.isdir(dossier):
            backend._veille.addPath(dossier)
        backend._lire()
    code = app.exec()
    if choix is not None:
        # la réponse pour aetheros-portail : les adresses choisies, ou l'abandon (fenêtre fermée)
        print(json.dumps(backend.reponse or {"annule": True}), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
