"""Mire de calibrage HDR : trouver à l'œil la lumière la plus forte qu'un écran sait afficher.

    mire.py ÉCRAN PIC SDR [LUMINOSITÉ]

Une fenêtre en plein écran sur ÉCRAN (son nom chez KWin : « DP-1 »), dessinée en HDR. Au milieu, un carré
qui couvre le dixième de l'écran et demande le plus de lumière possible : l'écran le montre à son maximum, quel
qu'il soit. Dedans, un dessin à la lumière choisie. Tant que cette lumière dépasse ce que l'écran sait faire,
le dessin se confond avec le carré ; la valeur où il vient juste de disparaître est le maximum de l'écran.
C'est la méthode de l'outil de calibrage de Plasma et de celui de Windows.

Pour que cela marche, KWin ne doit rien retenir : Paramètres lui demande de laisser passer jusqu'à 10 000 nits
le temps de la mire, puis pose la valeur choisie ou remet l'ancienne (aetheros_parametres.py, mireHdr).

La fenêtre demande à Qt Quick une sortie HDR10 par Vulkan. Si elle ne l'obtient pas, Qt reste sans rien dire sur
une sortie ordinaire où la mire mentirait : nous lisons donc ce que Qt en dit, et la mire ne se montre que si
la sortie HDR est là. Sinon la fenêtre l'explique et rien n'est changé.

Dans une fenêtre HDR10, une teinte ne veut plus dire la même chose (le blanc pur y vaut 10 000 nits) : tout
ce qui est dessiné ici l'est en gris choisis pour leur lumière, jamais avec les couleurs du thème.

Ce que la mire écrit sur sa sortie : « hdr oui|non », puis « pic N » si une valeur est gardée.
Journal pour comprendre un échec : ~/.cache/aetheros/mire-hdr.log (ce que Qt a répondu, rien d'autre).
"""
import os
import sys
import time

import hdr

JOURNAL = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "aetheros", "mire-hdr.log")
ATTENTE = 4000              # ms laissées à Qt pour dire quelle sortie il a obtenue


def noter(ligne):
    try:
        os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
        ancien = os.path.exists(JOURNAL) and os.path.getsize(JOURNAL) > 200_000
        with open(JOURNAL, "w" if ancien else "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + ligne.replace("\n", " ")[:600] + "\n")
    except OSError:
        pass


def dire(ligne):
    sys.stdout.write(ligne + "\n")
    sys.stdout.flush()


def main(args):
    try:
        ecran, pic, sdr = args[0], int(args[1]), int(args[2])
        luminosite = int(args[3]) if len(args) > 3 else 100
    except (IndexError, ValueError):
        sys.stderr.write(__doc__)
        return 2
    # à poser avant que Qt ne démarre : il lit ces réglages une seule fois
    os.environ["QSG_RHI_BACKEND"] = "vulkan"
    os.environ["QSG_RHI_HDR"] = "hdr10"
    os.environ["QSG_INFO"] = "1"                 # sans cela Qt ne dit pas s'il a obtenu la sortie HDR

    from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot, qInstallMessageHandler, QtMsgType
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

    essai = os.environ.get("AETHEROS_MIRE_ESSAI", "")      # atelier : « oui » ou « non », sans écran HDR

    class Etat(QObject):
        change = Signal()
        entendu = Signal(str)                    # ce que Qt a dit, ramené sur le fil de la fenêtre

        def __init__(self):
            super().__init__()
            self._hdr = ""                       # '' : on ne sait pas encore | oui | non
            self._gardee = 0
            echelle = hdr.crans(sdr, luminosite)
            self._crans = echelle["crans"]
            self._plein = echelle["plein"]
            self.entendu.connect(self._retenir)

        def _retenir(self, reponse):
            if not self._hdr:
                self._hdr = reponse
                dire("hdr " + reponse)
                self.change.emit()

        @Property(str, notify=change)
        def hdr(self):
            return self._hdr

        @Property("QVariantList", constant=True)
        def crans(self):
            return self._crans

        @Property(int, constant=True)
        def depart(self):
            """Le cran le plus proche de la valeur réglée aujourd'hui."""
            return min(range(len(self._crans)), key=lambda i: abs(self._crans[i]["nits"] - pic)) if self._crans else 0

        @Property(str, constant=True)
        def blanc(self):
            return "#%02x%02x%02x" % ((self._plein,) * 3)

        @Property(str, constant=True)
        def encre(self):
            return hdr.gris(90, sdr, luminosite)

        @Property(str, constant=True)
        def encreDouce(self):
            return hdr.gris(40, sdr, luminosite)

        @Property(str, constant=True)
        def trait(self):
            return hdr.gris(12, sdr, luminosite)

        @Property(int, constant=True)
        def luminosite(self):
            return luminosite

        @Property(str, constant=True)
        def ecran(self):
            return ecran

        @Slot(int)
        def garder(self, rang):
            if self._hdr == "oui" and 0 <= rang < len(self._crans):
                self._gardee = int(round(self._crans[rang]["nits"] / 5.0)) * 5
            QGuiApplication.quit()

        @Slot()
        def fermer(self):
            QGuiApplication.quit()

    etat = None

    def ecoute(genre, _contexte, message):
        # Qt parle depuis le fil du rendu : on ne fait que passer le mot
        if "swapchain" in message or "HDR output info" in message or "Using QRhi with backend" in message:
            noter(message)
        if etat is not None and not essai:
            if "Creating HDR10 swapchain" in message:
                etat.entendu.emit("oui")
            elif "swapchain but it is reported to be unsupported" in message:
                etat.entendu.emit("non")
        if genre in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            noter("erreur : " + message)
            sys.stderr.write(message + "\n")

    qInstallMessageHandler(ecoute)
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Mire HDR")
    app.setDesktopFileName("aetheros-parametres")
    cible = next((s for s in app.screens() if s.name() == ecran), None)
    noter(f"mire sur {ecran} : pic {pic}, contenu normal {sdr} nits, luminosité {luminosite} %, "
          f"écrans vus par Qt : {', '.join(s.name() for s in app.screens())}")
    if cible is None and not essai:
        noter("écran introuvable")
        return 4
    etat = Etat()
    if not etat._crans:
        return 2
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("mire", etat)
    engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Mire.qml")))
    if not engine.rootObjects():
        return 1
    fenetre = engine.rootObjects()[0]

    def panne(_erreur, message):
        noter("dessin impossible : " + message)
        os._exit(3)                              # Vulkan absent : rien ne peut être montré
    fenetre.sceneGraphError.connect(panne)
    if cible is not None:
        fenetre.setScreen(cible)
    if essai:
        fenetre.setProperty("visible", True)
        etat.entendu.emit(essai)
    else:
        fenetre.showFullScreen()
        fenetre.requestActivate()
        QTimer.singleShot(ATTENTE, lambda: etat.entendu.emit("non"))     # Qt n'a rien dit : pas de sortie HDR
    app.exec()
    if etat._gardee:
        noter(f"gardé : {etat._gardee} nits")
        dire(f"pic {etat._gardee}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
