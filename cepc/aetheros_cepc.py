#!/usr/bin/python3
"""« Ce PC » d'AetherOS (Qt Quick).

Les dossiers personnels et tous les disques d'un coup d'œil, comme la page d'accueil d'un
explorateur : une tuile par disque, avec sa jauge et la place libre. Un clic ouvre le dossier ou le
disque dans l'explorateur de fichiers (une partition pas encore ouverte est d'abord montée).

    aetheros-cepc
"""
import os
import subprocess
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
# les disques, le thème et les réglages du moteur sont ceux de l'application Paramètres
for dossier in (os.path.join(ICI, "../parametres"), "/usr/share/aetheros/parametres"):
    if os.path.isfile(os.path.join(dossier, "aetheros_parametres.py")):
        sys.path.insert(0, os.path.normpath(dossier))
        break
import aetheros_parametres as P  # noqa: E402

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

SOCKET = "aetheros-cepc"
DOSSIERS = [("", "Accueil", "accueil"), ("DESKTOP", "Bureau", "bureau"), ("DOWNLOAD", "Téléchargements", "telechargements"),
            ("DOCUMENTS", "Documents", "documents"), ("PICTURES", "Images", "images"), ("MUSIC", "Musique", "musique"),
            ("VIDEOS", "Vidéos", "videos")]


def dossiers():
    """Les dossiers personnels qui existent, dans l'ordre de la colonne de l'explorateur."""
    liste = []
    for cle, nom, genre in DOSSIERS:
        chemin = P.sh(["xdg-user-dir", cle])[1] if cle else P.HOME
        if chemin and os.path.isdir(chemin) and (not cle or chemin != P.HOME):
            liste.append({"nom": nom, "chemin": chemin, "genre": genre})
    return liste


def ouvrir(chemin):
    subprocess.Popen(["xdg-open", chemin], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


class Backend(QObject):
    disquesChanged = Signal()
    avisChanged = Signal()
    occupeChanged = Signal()
    raiseRequested = Signal()
    ouvert = Signal()                      # un dossier vient de s'ouvrir dans l'explorateur
    _lus = Signal(object)
    _dit = Signal(str)
    _fini = Signal(bool)

    def __init__(self):
        super().__init__()
        self._dark = P.is_dark()
        self._dossiers = dossiers()
        self._disques = []
        self._avis = ""
        self._occupe = ""
        self._lecture = False
        self._lus.connect(self._on_lus)
        self._dit.connect(self._on_dit)
        self._fini.connect(self._on_fini)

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

    @Property(str, notify=avisChanged)
    def avis(self):
        return self._avis

    @Property(str, notify=occupeChanged)
    def occupe(self):
        """Chemin du disque en cours d'ouverture, vide sinon."""
        return self._occupe

    def _on_lus(self, liste):
        self._lecture = False
        if liste != self._disques:
            self._disques = liste
            self.disquesChanged.emit()

    def _on_dit(self, texte):
        self._avis = texte
        self.avisChanged.emit()

    def _on_fini(self, reussi):
        self._occupe = ""
        self.occupeChanged.emit()
        if reussi:
            self.ouvert.emit()

    @Slot()
    def relire(self):
        if self._lecture:
            return
        self._lecture = True
        threading.Thread(target=lambda: self._lus.emit(P.disques()), daemon=True).start()

    @Slot(str)
    def ouvrirDossier(self, chemin):
        if any(d["chemin"] == chemin for d in self._dossiers):
            ouvrir(chemin)
            self.ouvert.emit()

    @Slot(str)
    def ouvrirDisque(self, chemin):
        """Ouvre un disque dans l'explorateur ; une partition pas encore ouverte est d'abord montée
        (le système demande le mot de passe si c'est un disque interne)."""
        volume = next((v for v in self._disques if v["chemin"] == chemin), None)
        if not volume or self._occupe:
            return
        self._occupe = chemin
        self.occupeChanged.emit()
        self._on_dit("")

        def travail():
            dossier = volume["dossier"]
            if not dossier:
                code, sortie, erreur = P.sh(["udisksctl", "mount", "--no-user-interaction", "-b", chemin], 60)
                if code != 0:
                    code, sortie, erreur = P.sh(["udisksctl", "mount", "-b", chemin], 120)
                liste = P.disques()
                self._lus.emit(liste)
                dossier = next((v["dossier"] for v in liste if v["chemin"] == chemin), "")
                if code != 0 or not dossier:
                    raison = " Windows l'a laissé en veille : démarrez Windows puis éteignez-le complètement." \
                        if any(m in (sortie + erreur).lower() for m in ("hibernat", "unclean", "dirty")) else ""
                    self._dit.emit("Ce disque n'a pas pu être ouvert." + raison)
                    self._fini.emit(False)
                    return
            ouvrir(dossier)
            self._fini.emit(True)
        threading.Thread(target=travail, daemon=True).start()


def main():
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Ce PC")
    app.setDesktopFileName("aetheros-cepc")
    app.setWindowIcon(QIcon.fromTheme("computer"))

    # Une seule fenêtre : un second lancement réveille la première.
    sonde = QLocalSocket()
    sonde.connectToServer(SOCKET)
    if sonde.waitForConnected(300):
        sonde.write(b"-")
        sonde.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SOCKET)
    serveur = QLocalServer()
    serveur.listen(SOCKET)

    backend = Backend()

    def reveil():
        serveur.nextPendingConnection()
        backend.relire()
        backend.raiseRequested.emit()
    serveur.newConnection.connect(reveil)

    moteur = QQmlApplicationEngine()
    moteur.addImportPath(P.COMMUN)
    P.regler_moteur(moteur)
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Main.qml")))
    if not moteur.rootObjects():
        return 1
    backend.relire()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
