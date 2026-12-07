"""Fenêtre de compatibilité AetherOS (Qt Quick).

Chargée par `exedoctor gui` quand PySide6 est présent. Toute la logique reste dans
exedoctor : ce fichier ne fait qu'afficher le rapport et suivre le lancement.
"""
import os
import queue
import subprocess
import sys
import threading
import time

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
# Le cache QML se fie aux dates des fichiers, toutes identiques sur un système en image :
# sans cela, une mise à jour laisserait affichée l'ancienne interface.
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(HERE, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
sys.path.insert(0, COMMUN)
from aetheros_commun import fond_image, regler_moteur  # noqa: E402

BRANDING = "/usr/share/aetheros/branding"


def _file_url(path):
    return QUrl.fromLocalFile(path).toString() if path and os.path.isfile(path) else ""


def is_dark():
    """Vrai si le thème du système est sombre (d'après la couleur de fond des fenêtres)."""
    try:
        raw = subprocess.run(["kreadconfig6", "--file", "kdeglobals", "--group", "Colors:Window",
                              "--key", "BackgroundNormal"], capture_output=True, text=True, timeout=5).stdout
        r, g, b = (int(x) for x in raw.strip().split(",")[:3])
        return (r * 299 + g * 587 + b * 114) / 1000 < 128
    except (OSError, ValueError, subprocess.SubprocessError):
        return True


def program_running(exe):
    """Vrai si un processus Windows portant le nom du programme est en cours."""
    name = os.path.basename(exe).lower()
    if name.endswith(".msi"):                   # un paquet MSI est exécuté par msiexec
        name = "msiexec.exe"
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                first = f.read().split(b"\0")[0].decode("utf-8", "replace").lower()
        except OSError:
            continue
        if "\\" in first and first.endswith(name):
            return True
    return False


class Backend(QObject):
    changed = Signal()
    infoChanged = Signal()
    _scanned = Signal(object)
    hideWindow = Signal()
    showWindow = Signal()
    linksChanged = Signal()

    def __init__(self, core, path, rep):
        super().__init__()
        self.core, self.path, self.rep = core, path, rep
        self._state = "report"
        self._status = ""
        self._headline = core.verdict(rep)[1]
        self._info = core.summary(path, rep)
        self._scanned.connect(self._on_scanned)
        # l'antivirus tourne en arrière-plan : la ligne Sécurité se met à jour quand il a fini
        threading.Thread(target=self._scan, daemon=True).start()
        self.code = 1
        self._events = queue.Queue()
        self._launched_at = None
        self._hidden = False
        self._links = []
        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._poll)
        families = QFontDatabase.families()
        self._font = next((f for f in ("Inter", "Inter Variable", "Noto Sans", "Adwaita Sans") if f in families), "")
        icon = None
        try:
            cache = os.path.expanduser("~/.cache/exedoctor/icons")
            icon = core.extract_icon(path, core.slug(path), cache)
        except Exception:      # l'icône est un confort, jamais une raison d'échouer
            icon = None
        self._icon = _file_url(icon)

    def _scan(self):
        try:
            sec = self.core.security_check(self.path)
            self._scanned.emit(self.core.summary(self.path, self.rep, sec))
        except Exception:      # la sécurité informe, elle n'empêche jamais d'ouvrir la fenêtre
            pass

    @Slot()
    def restartToWindows(self):
        """Redémarre sous le Windows installé à côté (jeux dont l'anti-triche refuse Linux)."""
        subprocess.Popen(["pkexec", "/usr/libexec/aetheros-windows", "redemarrer"],
                         stdin=subprocess.DEVNULL, start_new_session=True)

    @Slot()
    def openInWindowsMode(self):
        """Ouvre le programme dans le mode Windows intégré (machine virtuelle Windows)."""
        subprocess.Popen(["aetheros-mode-windows", "lancer", self.path], stdin=subprocess.DEVNULL,
                         start_new_session=True)
        QGuiApplication.exit(0)

    @Slot(str)
    def deposer(self, url):
        """Un autre programme Windows glissé dans la fenêtre : il est ouvert dans une fenêtre à lui."""
        chemin = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if chemin and os.path.isfile(chemin) and chemin.lower().endswith((".exe", ".msi")):
            subprocess.Popen(["exedoctor", "gui", chemin], stdin=subprocess.DEVNULL, start_new_session=True)

    def _on_scanned(self, info):
        self._info = info
        self.infoChanged.emit()

    # --- données affichées -------------------------------------------------
    def _items(self, levels):
        return [{"level": lv, "text": msg} for lv, msg in self.rep.items if lv in levels]

    @Property(str, constant=True)
    def programName(self):
        return os.path.basename(self.path)

    @Property(str, constant=True)
    def subtitle(self):
        folder = os.path.dirname(os.path.abspath(self.path)).replace(os.path.expanduser("~"), "~", 1)
        return f"Programme Windows  ·  {folder}"

    @Property(str, constant=True)
    def programIcon(self):
        return self._icon

    @Property(str, constant=True)
    def logo(self):
        return _file_url(os.path.join(BRANDING, "aetheros-symbole.svg"))

    @Property(bool, constant=True)
    def dark(self):
        return is_dark()

    @Property(str, constant=True)
    def fond(self):
        """Adresse de l'image du fond d'écran, floutée derrière le panneau en verre."""
        return _file_url(fond_image(is_dark()))

    @Property(str, constant=True)
    def fontFamily(self):
        return self._font

    @Property(str, constant=True)
    def verdictLevel(self):
        return self.core.verdict(self.rep)[0]

    @Property("QVariantMap", notify=infoChanged)
    def info(self):
        return self._info

    @Property("QVariantList", constant=True)
    def details(self):
        extra = []
        if self.rep.verbs:
            extra.append({"level": "info", "text": "Composants Windows installés automatiquement : "
                          + " ".join(sorted(self.rep.verbs))})
        if self.rep.env:
            extra.append({"level": "info", "text": "Réglages de lancement : "
                          + " ".join(f"{k}={v}" for k, v in self.rep.env.items())})
        return self._items(("ok", "info", "warn", "bad")) + extra

    @Property(bool, constant=True)
    def hasFixes(self):
        return (not self.rep.blocking
                and any(not fx.lstrip().startswith("#") for fx in self.rep.fixes))

    @Property("QVariantList", notify=linksChanged)
    def helpLinks(self):
        return [{"name": n, "url": u} for n, u in self._links]

    @Slot(str)
    def openUrl(self, url):
        subprocess.Popen(["xdg-open", url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)

    @Slot()
    def openLog(self):
        if self.rep.last_logfile:
            self.openUrl(self.rep.last_logfile)

    @Property(str, notify=changed)
    def state(self):
        return self._state

    @Property(str, notify=changed)
    def headline(self):
        return self._headline

    @Property(str, notify=changed)
    def statusText(self):
        return self._status

    def _set(self, state=None, headline=None, status=None):
        if state is not None:
            self._state = state
        if headline is not None:
            self._headline = headline
        if status is not None:
            self._status = status
        self.changed.emit()

    # --- actions -----------------------------------------------------------
    @Slot(bool)
    def launch(self, fix):
        if self._state != "report":
            return
        self._set("running", "Préparation", "Le premier lancement peut prendre quelques minutes.")
        threading.Thread(target=self._work, args=(fix,), daemon=True).start()
        self._timer.start()

    @Slot()
    def launchSandbox(self):
        """Lance isolé : ni dossier personnel, ni Internet, rien dans le menu. Pour un fichier douteux."""
        if self._state != "report":
            return
        self._set("running", "Bac à sable", "Le programme ne verra ni vos fichiers ni Internet. "
                  "Ce qu'il crée disparaît à la fermeture.")
        threading.Thread(target=self._work, args=(False, True), daemon=True).start()
        self._timer.start()

    @Slot()
    def cancel(self):
        if self._state == "report":
            QGuiApplication.exit(1)
        elif self._state in ("error", "done"):
            QGuiApplication.exit(self.code)
        else:                                   # programme en cours : on laisse tourner sans fenêtre
            self._hidden = True
            self.hideWindow.emit()

    def _work(self, fix, sandbox=False):
        if fix and not self.core.apply_system_fixes(self.rep):
            self._events.put(("status", "Les corrections n'ont pas pu être appliquées. Lancement sans elles."))
        code, diag = self.core.run_with_recovery(self.path, self.rep, sandbox=sandbox,
                                                 log=lambda m: self._events.put(("log", m)))
        self._events.put(("exit", (code, diag)))

    def _poll(self):
        while True:
            try:
                kind, value = self._events.get_nowait()
            except queue.Empty:
                break
            if kind == "status":
                self._set(status=value)
            elif kind == "log":
                if value.startswith("Lancement"):
                    self._launched_at = time.monotonic()
                    self._set(headline="Démarrage du programme", status="La fenêtre va se fermer automatiquement.")
                elif "ajouté au menu" in value or "mémorisé" in value:
                    self.core.notify(self.programName, value)
                elif "Nouvel essai" in value:
                    # le programme a planté : on explique et on relance avec une autre configuration
                    self._launched_at = 0
                    self._set(headline="Nouvel essai avec une autre configuration", status=value)
                    if self._hidden:
                        self._hidden = False
                        self.showWindow.emit()
                else:
                    self._set(status=value)
            elif kind == "exit":
                code, diag = value
                self.code = code
                self._timer.stop()
                # Sans diagnostic, le programme a tourné normalement ou a été fermé par l'utilisateur.
                if diag is None:
                    QGuiApplication.exit(code)
                else:
                    self._links = diag.get("liens", [])
                    self.linksChanged.emit()
                    self._set("error", diag.get("titre", "Le programme s'est arrêté sur une erreur"),
                              diag.get("explication", "") + ("" if "aide" in diag.get("explication", "") else
                                                             "\nLes pages d'aide indiquent souvent le réglage "
                                                             "qui marche pour ce programme."))
                    self._hidden = False
                    self.showWindow.emit()
                return
        # la fenêtre s'efface dès que le programme Windows tourne (ou après 3 minutes)
        if self._launched_at and not self._hidden:
            waited = time.monotonic() - self._launched_at
            if (waited > 2 and program_running(self.path)) or waited > 180:
                self._hidden = True
                self.hideWindow.emit()


def run(core, path, rep):
    """Affiche la fenêtre. Renvoie le code de sortie à transmettre."""
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    app.setApplicationName("AetherOS")
    app.setDesktopFileName("aetheros-compat")
    app.setWindowIcon(QIcon.fromTheme("aetheros"))
    app.setQuitOnLastWindowClosed(False)
    backend = Backend(core, path, rep)
    engine = QQmlApplicationEngine()
    engine.addImportPath(COMMUN)
    regler_moteur(engine)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("interface indisponible")
    return app.exec()
