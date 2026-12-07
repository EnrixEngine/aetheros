#!/usr/bin/python3
"""Notifications d'AetherOS : les bulles et le centre de notifications, à notre interface.

    aetheros_notifications.py            le service de la session (un seul à la fois)
    aetheros_notifications.py --sonde    dit, par son code de sortie, si les fenêtres « en couche » marchent ici

Ce programme tient la place du service de notifications du bureau (org.freedesktop.Notifications) : tout ce
que les applications annoncent arrive ici. Deux parties, pour que chacune puisse être essayée seule :
  - aetheros_notifications_bus.py parle au bus de la session et nous passe les événements, ligne par ligne ;
  - ce fichier décide quoi montrer (bulle, centre, rien) et tient les fenêtres.

Les réglages sont ceux que la page Paramètres > Notifications écrit déjà (~/.config/plasmanotifyrc) :
place et durée des bulles, « Ne pas déranger », réglages par application.

Les bulles sont posées dans un coin de l'écran. Sous Wayland cela demande une fenêtre « en couche »
(org.kde.layershell) ; si elle n'est pas disponible, on passe par X11, où une fenêtre se place elle-même.

Rien de ce que disent les notifications n'est écrit sur le disque : l'historique vit en mémoire, le temps de
la session.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time
from urllib.parse import quote, unquote

ICI = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
REGLAGES = [os.path.join(d, "plasmanotifyrc") for d in ("/etc/xdg", CONFIG)]
BUS = os.path.join(ICI, "aetheros_notifications_bus.py")
PYTHON_BUS = os.environ.get("AETHEROS_PYTHON_BUS") or "/usr/bin/python3"
MODULES_QML = ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml", "/usr/lib/x86_64-linux-gnu/qt6/qml")
BULLES_MAXI = 4
HISTORIQUE_MAXI = 50
POSITIONS = ("TopRight", "TopCenter", "TopLeft", "BottomRight", "BottomCenter", "BottomLeft")
BALISE = re.compile(r"<\s*(/?)\s*([a-zA-Z][a-zA-Z0-9]*)([^<>]*)>")
LIEN = re.compile(r"""href\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)


def _commun():
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(ICI, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()


# ------------------------------------------------------------------ réglages (ceux de la page Paramètres)
def lire_kconfig(chemin):
    """Fichier de réglages de KDE → {(groupe, sous-groupe…): {clé: valeur}}."""
    groupes, courant = {}, ()
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            lignes = f.read().splitlines()
    except OSError:
        return groupes
    for ligne in lignes:
        ligne = ligne.strip()
        if ligne.startswith("["):
            courant = tuple(re.findall(r"\[([^\]]*)\]", ligne))
            groupes.setdefault(courant, {})
        elif "=" in ligne and not ligne.startswith("#"):
            cle, valeur = ligne.split("=", 1)
            groupes.setdefault(courant, {})[re.sub(r"\[\$[a-z]+\]$", "", cle.strip())] = valeur.strip()
    return groupes


def ecrire_kconfig(chemin, groupe, cle, valeur):
    """Pose (ou retire, valeur None) une clé d'un groupe simple, sans toucher au reste du fichier."""
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            lignes = f.read().splitlines()
    except OSError:
        lignes = []
    entete, debut, fin = f"[{groupe}]", -1, len(lignes)
    for i, ligne in enumerate(lignes):
        if ligne.strip() == entete:
            debut = i
        elif debut >= 0 and i > debut and ligne.strip().startswith("["):
            fin = i
            break
    if debut < 0:
        if valeur is None:
            return
        lignes += ([""] if lignes and lignes[-1].strip() else []) + [entete, f"{cle}={valeur}"]
    else:
        corps = [x for x in lignes[debut + 1:fin] if re.sub(r"\[\$[a-z]+\]$", "", x.split("=", 1)[0].strip()) != cle]
        while corps and not corps[-1].strip():
            corps.pop()
        if valeur is not None:
            corps.append(f"{cle}={valeur}")
        lignes[debut + 1:fin] = corps + ([""] if fin < len(lignes) else [])
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    partiel = chemin + ".aetheros"
    with open(partiel, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes).rstrip("\n") + "\n")
    os.replace(partiel, chemin)


class Reglages:
    """Les réglages de notification, relus quand un des fichiers change."""

    def __init__(self, fichiers=None):
        self.fichiers = fichiers or REGLAGES
        self._marque = None
        self.g = {}

    def lire(self):
        marque = []
        for f in self.fichiers:
            try:
                st = os.stat(f)
                marque.append((st.st_mtime_ns, st.st_size))
            except OSError:
                marque.append(None)
        if marque == self._marque:
            return False
        self._marque = marque
        self.g = {}
        for f in self.fichiers:                 # le réglage du compte passe devant celui du système
            for groupe, valeurs in lire_kconfig(f).items():
                self.g.setdefault(groupe, {}).update(valeurs)
        return True

    def _vrai(self, groupe, cle, defaut):
        v = self.g.get(groupe, {}).get(cle)
        return defaut if v is None else v.strip().lower() == "true"

    @property
    def position(self):
        p = self.g.get(("Notifications",), {}).get("PopupPosition", "BottomRight")
        return p if p in POSITIONS else "BottomRight"       # « près de la barre » : en bas à droite, là où elle finit

    @property
    def duree(self):
        try:
            return max(2000, min(60000, int(self.g.get(("Notifications",), {}).get("PopupTimeout", "5000"))))
        except ValueError:
            return 5000

    def silence(self):
        """Vrai tant que la date « Ne pas déranger jusqu'à » est dans le futur."""
        try:
            v = [int(float(x)) for x in self.g.get(("DoNotDisturb",), {}).get("Until", "").split(",")[:6]]
            return len(v) == 6 and datetime.datetime(*v) > datetime.datetime.now()
        except (ValueError, OverflowError):
            return False

    def bulle(self, entree, urgence, silence):
        """Faut-il montrer une bulle pour cette notification ?"""
        appli = self.g.get(("Applications", entree), {}) if entree else {}
        if appli.get("ShowPopups", "true").lower() == "false":
            return False
        if silence:
            if urgence == 2 and self._vrai(("Notifications",), "CriticalInDndMode", True):
                return True
            return appli.get("ShowPopupsInDndMode", "false").lower() == "true"
        if urgence == 0 and not self._vrai(("Notifications",), "LowPriorityPopups", True):
            return False
        return True


# ------------------------------------------------------------------ ce que disent les applications
def texte_sur(texte):
    """Le corps d'une notification, pour un affichage en texte enrichi : gras, italique, souligné, liens web
    et retours à la ligne passent ; toute autre balise est retirée (une image ferait charger un fichier)."""
    def balise(m):
        ferme, nom, reste = m.group(1), m.group(2).lower(), m.group(3)
        if nom in ("b", "i", "u"):
            return f"<{ferme}{nom}>"
        if nom == "br":
            return "<br>"
        if nom == "a":
            if ferme:
                return "</a>"
            lien = LIEN.search(reste)
            adresse = (lien.group(1) or lien.group(2) or "") if lien else ""
            if re.match(r"https?://[^\s\"'<>]+$", adresse):
                return f'<a href="{adresse}">'
            return "<a>"
        return ""
    return BALISE.sub(balise, str(texte).strip()).replace("\r", "").replace("\n", "<br>")


def dossiers_applications():
    bases = [os.path.join(HOME, ".local/share")] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    bases += [os.path.join(HOME, ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    return [os.path.join(b, "applications") for b in dict.fromkeys(bases) if b]


_applis = {}


def fiche_appli(entree):
    """(nom affiché, icône) d'une application d'après son fichier .desktop ; ('', '') si on ne la trouve pas."""
    if not entree or "/" in entree:
        return "", ""
    if entree in _applis:
        return _applis[entree]
    trouve = ("", "")
    for dossier in dossiers_applications():
        for nom in (entree, entree.lower()):
            try:
                with open(os.path.join(dossier, nom + ".desktop"), encoding="utf-8", errors="replace") as f:
                    texte = f.read(200_000)
            except OSError:
                continue
            bloc = texte.split("[Desktop Entry]", 1)[-1].split("\n[", 1)[0]
            cle = lambda c: (re.search(r"^" + re.escape(c) + r"=(.+)$", bloc, re.M) or [None, ""])[1].strip()  # noqa: E731
            trouve = (cle("Name[fr]") or cle("Name"), cle("Icon"))
            break
        if trouve != ("", ""):
            break
    _applis[entree] = trouve
    return trouve


def adresse_image(nom):
    """Une icône ou une image annoncée par une application (nom du thème, chemin ou adresse file://), en adresse
    que la fenêtre sait montrer. Jamais d'adresse du réseau."""
    nom = str(nom or "").strip()
    if not nom:
        return ""
    if nom.startswith("file://"):
        nom = unquote(nom[7:])
    if nom.startswith("/"):
        return "file://" + quote(nom) if os.path.isfile(nom) else ""
    if "://" in nom or "/" in nom:
        return ""
    return "image://theme/" + quote(nom, safe="")


def fiche_de(m, maintenant=None):
    """L'événement du bus, mis en forme pour la fenêtre."""
    nom, icone = fiche_appli(m.get("entree", ""))
    actions = [{"cle": c, "texte": t} for c, t in m.get("actions", []) if c != "default" and t]
    instant = maintenant or time.time()
    icone_vue = adresse_image(m.get("icone")) or adresse_image(icone)
    image = adresse_image(m.get("image"))
    return {"id": int(m["id"]), "appli": (nom or m.get("appli") or "").strip()[:60], "entree": m.get("entree", ""),
            "icone": icone_vue, "image": image if image != icone_vue else "",
            "titre": str(m.get("titre", "")).strip()[:200], "texte": texte_sur(m.get("texte", ""))[:3000],
            "actions": actions[:3], "defaut": any(c == "default" for c, _ in m.get("actions", [])),
            "urgence": m.get("urgence", 1), "reste": bool(m.get("reste")), "passagere": bool(m.get("passagere")),
            "duree": int(m.get("duree", -1)), "instant": instant,
            "heure": datetime.datetime.fromtimestamp(instant).strftime("%H:%M")}


# ------------------------------------------------------------------ où afficher
def variable_session(nom, attente=0):
    """Une variable de la session graphique (WAYLAND_DISPLAY, DISPLAY) : la nôtre, sinon celle que la session a
    donnée à systemd (un service lancé très tôt ne l'a pas encore reçue)."""
    fin = time.time() + attente
    while True:
        if os.environ.get(nom):
            return os.environ[nom]
        try:
            sortie = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            sortie = ""
        for ligne in sortie.splitlines():
            if ligne.startswith(nom + "="):
                os.environ[nom] = ligne.split("=", 1)[1].strip().strip("'\"")
                return os.environ[nom]
        if time.time() >= fin:
            return ""
        time.sleep(0.5)


def choisir_affichage():
    """« couche » (Wayland, fenêtre en couche) ou « simple » (X11, la fenêtre se place elle-même)."""
    if os.environ.get("AETHEROS_NOTIF_SIMPLE") == "1" or os.environ.get("QT_QPA_PLATFORM") in ("xcb", "offscreen"):
        return "simple"
    wayland = variable_session("WAYLAND_DISPLAY", 20)
    module = any(os.path.isfile(os.path.join(d, "org/kde/layershell/qmldir")) for d in MODULES_QML)
    if wayland and module:
        os.environ["QT_QPA_PLATFORM"] = "wayland"
        try:                                    # la fenêtre en couche se charge-t-elle vraiment ? (essai à part, sans rien montrer)
            if subprocess.run([sys.executable, os.path.abspath(__file__), "--sonde"], timeout=30,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return "couche"
        except (OSError, subprocess.SubprocessError):
            pass
    variable_session("DISPLAY", 20)
    os.environ["QT_QPA_PLATFORM"] = "xcb"
    return "simple"


def sonder():
    """Charge Couche.qml sans rien montrer : 0 si le module des fenêtres en couche répond comme prévu."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    app = QGuiApplication(sys.argv[:1])
    moteur = QQmlEngine()
    moteur.addImportPath(COMMUN)
    moteur.rootContext().setContextProperty("backend", None)
    moteur.rootContext().setContextProperty("sonde", True)
    composant = QQmlComponent(moteur, QUrl.fromLocalFile(os.path.join(ICI, "Couche.qml")))
    bon = composant.status() == QQmlComponent.Status.Ready
    del composant, moteur, app
    return 0 if bon else 1


# ------------------------------------------------------------------ le service
def main():
    if "--sonde" in sys.argv:
        return sonder()
    # Le nom du service est pris tout de suite, avant même d'avoir un écran : ce qui arrive entre-temps attend.
    try:
        bus = subprocess.Popen([PYTHON_BUS, BUS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                               errors="replace", bufsize=1)
    except OSError:
        return 1
    affichage = choisir_affichage()

    sys.path.insert(0, COMMUN)
    from aetheros_commun import regler_moteur
    from PySide6.QtCore import (Property, QAbstractListModel, QModelIndex, QObject, QRect, Qt, QTimer, QUrl, Signal, Slot)
    from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickImageProvider
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    def est_sombre():
        try:
            brut = subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", "Colors:Window", "--key", "BackgroundNormal"],
                                  capture_output=True, text=True, timeout=5).stdout
            r, g, b = (int(x) for x in brut.split(",")[:3])
            return (r * 299 + g * 587 + b * 114) / 1000 < 128
        except (OSError, ValueError, subprocess.SubprocessError):
            return True

    class Icones(QQuickImageProvider):
        """Les icônes du thème du système, pour les applications qui donnent un nom d'icône."""

        def __init__(self):
            super().__init__(QQuickImageProvider.ImageType.Pixmap)

        def requestPixmap(self, ident, taille, voulue):
            cote = voulue.width() if voulue.width() > 0 else 64
            icone = QIcon.fromTheme(unquote(ident))
            # icône inconnue du thème : image vide, la fenêtre montre alors notre cloche
            return icone.pixmap(cote, cote) if not icone.isNull() else QPixmap()

    class Liste(QAbstractListModel):
        FICHE = Qt.UserRole + 1

        def __init__(self):
            super().__init__()
            self.fiches = []

        def rowCount(self, parent=QModelIndex()):
            return 0 if parent.isValid() else len(self.fiches)

        def roleNames(self):
            return {self.FICHE: b"fiche"}

        def data(self, index, role):
            if index.isValid() and role == self.FICHE and 0 <= index.row() < len(self.fiches):
                return self.fiches[index.row()]
            return None

        def rang(self, ident):
            return next((i for i, f in enumerate(self.fiches) if f["id"] == ident), -1)

        def poser(self, fiche, devant=False):
            i = self.rang(fiche["id"])
            if i >= 0:
                self.fiches[i] = fiche
                self.dataChanged.emit(self.index(i), self.index(i), [self.FICHE])
                return
            i = 0 if devant else len(self.fiches)
            self.beginInsertRows(QModelIndex(), i, i)
            self.fiches.insert(i, fiche)
            self.endInsertRows()

        def retirer(self, ident):
            i = self.rang(ident)
            if i < 0:
                return None
            self.beginRemoveRows(QModelIndex(), i, i)
            fiche = self.fiches.pop(i)
            self.endRemoveRows()
            return fiche

    class Backend(QObject):
        etatChanged = Signal()
        zoneChanged = Signal()
        _ligne = Signal(str)
        _fin = Signal()

        def __init__(self):
            super().__init__()
            self.reglages = Reglages()
            self.reglages.lire()
            self._dark = est_sombre()
            self.bulles = Liste()
            self.historique = Liste()
            self._minuteries = {}
            self._non_lues = 0
            self._centre = False
            self._centre_ferme = 0.0
            self._demandes = 0               # applications qui demandent le silence (partage d'écran…)
            self._tenu = False
            self._verrou = threading.Lock()
            self._ligne.connect(self._recu)
            self._fin.connect(lambda: QApplication.instance().exit(1))
            threading.Thread(target=self._lire_bus, daemon=True).start()
            self._veille = QTimer(interval=20000)        # « Ne pas déranger » a une fin : on la voit passer
            self._veille.timeout.connect(self._relire)
            self._veille.start()

        # ---- le bus
        def _lire_bus(self):
            for ligne in bus.stdout:
                self._ligne.emit(ligne)
            self._fin.emit()

        def _dire(self, **m):
            try:
                with self._verrou:
                    bus.stdin.write(json.dumps(m) + "\n")
                    bus.stdin.flush()
            except (OSError, ValueError):
                pass

        def _relire(self):
            if self.reglages.lire() or True:
                self.etatChanged.emit()

        def _recu(self, ligne):
            try:
                m = json.loads(ligne)
                genre = m["t"]
            except (ValueError, KeyError, TypeError):
                return
            if genre == "nom":
                self._tenu = bool(m.get("tenu"))
                self.etatChanged.emit()
            elif genre == "silence":
                self._demandes = int(m.get("n", 0))
                self.etatChanged.emit()
            elif genre == "retirer":
                self._oublier(int(m.get("id", 0)), 3)
            elif genre == "centre":
                self.basculerCentre()
            elif genre == "notif":
                self._arrive(m)

        def _arrive(self, m):
            self.reglages.lire()
            fiche = fiche_de(m)
            ident = fiche["id"]
            bulle = self.reglages.bulle(fiche["entree"], fiche["urgence"], self.silence) and not self._centre
            gardee = not fiche["passagere"]
            if gardee:
                self.historique.poser(fiche, devant=True)
                while len(self.historique.fiches) > HISTORIQUE_MAXI:
                    self._oublier(self.historique.fiches[-1]["id"], 1)
            if bulle:
                self.bulles.poser(fiche)
                while len(self.bulles.fiches) > BULLES_MAXI:        # la plus ancienne laisse la place
                    self._expire(self.bulles.fiches[0]["id"])
                self._armer(fiche)
            elif self.bulles.rang(ident) >= 0:
                self.bulles.retirer(ident)
            if not bulle and gardee and not self._centre and not m.get("remplace"):
                self._non_lues += 1
            if not bulle and not gardee:
                self._dire(t="ferme", id=ident, raison=1)
            self.etatChanged.emit()

        def _armer(self, fiche):
            ident = fiche["id"]
            ancienne = self._minuteries.pop(ident, None)
            if ancienne:
                ancienne.stop()
            if fiche["urgence"] == 2 or fiche["duree"] == 0:
                return                          # urgente, ou voulue sans fin : elle reste jusqu'à ce qu'on la ferme
            duree = self.reglages.duree if fiche["duree"] < 0 else max(2000, min(60000, fiche["duree"]))
            m = QTimer(self, interval=duree, singleShot=True)
            m.timeout.connect(lambda: self._expire(ident))
            m.start()
            self._minuteries[ident] = m

        def _expire(self, ident):
            """La bulle s'en va d'elle-même : la notification reste au centre, non lue."""
            m = self._minuteries.pop(ident, None)
            if m:
                m.stop()
            if self.bulles.retirer(ident) is None:
                return
            if self.historique.rang(ident) >= 0:
                if not self._centre:
                    self._non_lues += 1
            else:
                self._dire(t="ferme", id=ident, raison=1)
            self.etatChanged.emit()

        def _oublier(self, ident, raison):
            """Retire la notification partout et le dit à l'application (1 expirée, 2 fermée, 3 retirée par elle)."""
            m = self._minuteries.pop(ident, None)
            if m:
                m.stop()
            a = self.bulles.retirer(ident)
            b = self.historique.retirer(ident)
            if a is None and b is None:
                return
            self._dire(t="ferme", id=ident, raison=raison)
            if not self.historique.fiches:
                self._non_lues = 0
            self._non_lues = min(self._non_lues, len(self.historique.fiches))
            self.etatChanged.emit()

        # ---- ce que la fenêtre lit
        @Property(bool, constant=True)
        def dark(self):
            return self._dark

        @Property(str, constant=True)
        def affichage(self):
            return affichage

        @Property(QObject, constant=True)
        def modeleBulles(self):
            return self.bulles

        @Property(QObject, constant=True)
        def modeleHistorique(self):
            return self.historique

        @Property(bool, notify=etatChanged)
        def silence(self):
            return self._demandes > 0 or self.reglages.silence()

        @Property(bool, notify=etatChanged)
        def silenceRegle(self):
            """« Ne pas déranger » tel que la personne l'a réglé (hors demandes des applications)."""
            return self.reglages.silence()

        @Property(int, notify=etatChanged)
        def nonLues(self):
            return self._non_lues

        @Property(int, notify=etatChanged)
        def nombre(self):
            return len(self.historique.fiches)

        @Property(int, notify=etatChanged)
        def nombreBulles(self):
            return len(self.bulles.fiches)

        @Property(bool, notify=etatChanged)
        def centreOuvert(self):
            return self._centre

        @Property(str, notify=etatChanged)
        def position(self):
            return self.reglages.position

        @Property(bool, notify=etatChanged)
        def tenu(self):
            return self._tenu

        @Property(QRect, notify=zoneChanged)
        def zone(self):
            ecran = QApplication.primaryScreen()
            return ecran.availableGeometry() if ecran else QRect(0, 0, 1280, 720)

        # ---- ce que la fenêtre demande
        @Slot(int)
        def fermer(self, ident):
            self._oublier(ident, 2)

        @Slot(int, str)
        def action(self, ident, cle):
            i = self.historique.rang(ident)
            j = self.bulles.rang(ident)
            fiche = self.historique.fiches[i] if i >= 0 else self.bulles.fiches[j] if j >= 0 else None
            if fiche is None:
                return
            self._dire(t="action", id=ident, cle=cle)
            if not fiche["reste"]:
                self._oublier(ident, 2)
            if self._centre:
                self.fermerCentre()

        @Slot(int)
        def clic(self, ident):
            """Clic sur la carte : son geste par défaut si elle en a un, sinon elle est simplement fermée."""
            i = self.historique.rang(ident)
            j = self.bulles.rang(ident)
            fiche = self.historique.fiches[i] if i >= 0 else self.bulles.fiches[j] if j >= 0 else None
            if fiche is None:
                return
            if fiche["defaut"]:
                self.action(ident, "default")
            else:
                self._oublier(ident, 2)

        @Slot(int, bool)
        def survol(self, ident, dessus):
            """La souris sur une bulle l'empêche de partir ; le compte reprend quand elle la quitte."""
            m = self._minuteries.get(ident)
            if m is None:
                return
            if dessus:
                m.stop()
            else:
                m.start(max(2500, m.interval() // 2))

        @Slot()
        def toutEffacer(self):
            for ident in [f["id"] for f in self.historique.fiches] + [f["id"] for f in self.bulles.fiches]:
                self._oublier(ident, 2)

        @Slot(bool)
        def setSilence(self, oui):
            loin = datetime.datetime.now() + datetime.timedelta(days=365)
            try:
                ecrire_kconfig(self.reglages.fichiers[-1], "DoNotDisturb", "Until",
                               f"{loin.year},{loin.month},{loin.day},{loin.hour},{loin.minute},{loin.second}" if oui else None)
            except OSError:
                return
            self.reglages.lire()
            if oui:                             # les bulles déjà à l'écran se rangent au centre
                for ident in [f["id"] for f in self.bulles.fiches if f["urgence"] != 2]:
                    self._expire(ident)
            self.etatChanged.emit()

        @Slot()
        def basculerCentre(self):
            if self._centre:
                self.fermerCentre()
            elif time.time() - self._centre_ferme > 0.35:       # le clic qui vient de le fermer ne le rouvre pas
                self.reglages.lire()
                self._centre = True
                self._non_lues = 0
                for ident in [f["id"] for f in self.bulles.fiches]:     # tout est dans le centre : les bulles s'effacent
                    self._expire(ident)
                self._non_lues = 0
                self.etatChanged.emit()

        @Slot()
        def fermerCentre(self):
            if self._centre:
                self._centre = False
                self._centre_ferme = time.time()
                self.etatChanged.emit()

        @Slot()
        def ouvrirReglages(self):
            self.fermerCentre()
            try:
                subprocess.Popen(["aetheros-parametres", "notifications"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass

        @Slot(str)
        def ouvrirLien(self, adresse):
            if re.match(r"https?://", adresse):
                try:
                    subprocess.Popen(["xdg-open", adresse], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError:
                    pass

    def cloche(sombre, pastille):
        """La cloche de la barre, dessinée ici (trait clair sur barre sombre, et l'inverse)."""
        image = QPixmap(64, 64)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.Antialiasing)
        trait = QPen(QColor("#f5f5f7" if sombre else "#1d1d1f"), 4.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(trait)
        corps = QPainterPath()
        corps.moveTo(14, 46)
        corps.cubicTo(20, 40, 18, 30, 18, 26)
        corps.cubicTo(18, 6, 46, 6, 46, 26)
        corps.cubicTo(46, 30, 44, 40, 50, 46)
        corps.closeSubpath()
        p.drawPath(corps)
        p.drawLine(27, 54, 37, 54)
        if pastille:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#00C2FF"))
            p.drawEllipse(40, 4, 20, 20)
        p.end()
        return QIcon(image)

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Notifications")
    app.setDesktopFileName("aetheros-notifications")
    app.setQuitOnLastWindowClosed(False)
    if not QIcon.themeName() or QIcon.themeName() == "hicolor":
        theme = lire_kconfig(os.path.join(CONFIG, "kdeglobals")).get(("Icons",), {}).get("Theme") \
            or lire_kconfig("/etc/xdg/kdeglobals").get(("Icons",), {}).get("Theme")
        if theme:
            QIcon.setThemeName(theme)
    backend = Backend()
    for ecran_signal in (app.primaryScreenChanged, app.screenAdded, app.screenRemoved):
        ecran_signal.connect(lambda *_: backend.zoneChanged.emit())
    if app.primaryScreen():
        app.primaryScreen().availableGeometryChanged.connect(lambda *_: backend.zoneChanged.emit())

    moteur = QQmlApplicationEngine()
    moteur.addImportPath(COMMUN)
    moteur.addImageProvider("theme", Icones())
    regler_moteur(moteur)
    moteur.rootContext().setContextProperty("backend", backend)
    moteur.rootContext().setContextProperty("sonde", False)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Couche.qml" if affichage == "couche" else "Simple.qml")))
    if not moteur.rootObjects():
        bus.terminate()
        return 1

    # ---- la cloche dans la barre : un clic ouvre le centre
    icones = {(s, p): cloche(s, p) for s in (True, False) for p in (True, False)}
    plateau = QSystemTrayIcon()
    menu = QMenu()
    silence = QAction("Ne pas déranger", menu, checkable=True)
    silence.triggered.connect(lambda oui: backend.setSilence(oui))
    effacer = QAction("Tout effacer", menu)
    effacer.triggered.connect(backend.toutEffacer)
    regler = QAction("Réglages des notifications", menu)
    regler.triggered.connect(backend.ouvrirReglages)
    for a in (silence, effacer, regler):
        menu.addAction(a)
    plateau.setContextMenu(menu)
    plateau.activated.connect(lambda raison: backend.basculerCentre() if raison != QSystemTrayIcon.ActivationReason.Context else None)

    def peindre():
        n = backend.nonLues
        plateau.setIcon(icones[(backend.dark, n > 0)])
        plateau.setToolTip("Ne pas déranger" if backend.silence else f"{n} notification{'s' if n > 1 else ''} non lue{'s' if n > 1 else ''}" if n else "Notifications")
        silence.setChecked(backend.silenceRegle)
        effacer.setEnabled(backend.nombre > 0)
    backend.etatChanged.connect(peindre)
    peindre()
    main.backend, backend.plateau = backend, plateau       # pour les essais

    def montrer_plateau():
        if QSystemTrayIcon.isSystemTrayAvailable():
            plateau.show()
        else:                                        # démarrés avant la barre : elle arrive dans un instant
            QTimer.singleShot(3000, montrer_plateau)
    montrer_plateau()

    code = app.exec()
    try:
        bus.stdin.close()
        bus.wait(timeout=3)
    except (OSError, subprocess.SubprocessError):
        bus.kill()
    return code


if __name__ == "__main__":
    sys.exit(main())
