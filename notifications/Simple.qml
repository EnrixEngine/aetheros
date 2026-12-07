// Les fenêtres des notifications sans « couche » (X11, ou Wayland par XWayland quand le module manque) :
// la fenêtre se place elle-même dans le coin voulu de l'écran principal.
import QtQuick
import QtQuick.Window

QtObject {
    id: racine
    readonly property string pos: backend.position
    readonly property rect zone: backend.zone
    function gauche(largeur) {
        return pos.indexOf("Left") > 0 ? zone.x : pos.indexOf("Center") > 0 ? zone.x + Math.round((zone.width - largeur) / 2) : zone.x + zone.width - largeur
    }
    function haut(hauteur) { return pos.indexOf("Top") === 0 ? zone.y : zone.y + zone.height - hauteur }

    property Window bulles: Window {
        objectName: "fenetreBulles"
        visible: backend.nombreBulles > 0 && !backend.centreOuvert
        title: "Notifications"
        color: "transparent"
        flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
        width: contenu.implicitWidth
        height: Math.max(1, contenu.implicitHeight)
        x: racine.gauche(width)
        y: racine.haut(height)
        Bulles { id: contenu }
    }
    property Window centre: Window {
        id: fenetreCentre
        objectName: "fenetreCentre"
        property bool tenue: false
        visible: backend.centreOuvert
        title: "Centre de notifications"
        color: "transparent"
        flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        width: panneau.implicitWidth
        height: panneau.implicitHeight
        x: racine.gauche(width)
        y: racine.haut(height)
        onVisibleChanged: { tenue = false; if (visible) requestActivate() }
        onActiveChanged: { if (active) tenue = true; else if (tenue && visible) backend.fermerCentre() }
        Centre {
            id: panneau
            hauteurMaxi: Math.max(260, racine.zone.height - 140)
            focus: true
            Keys.onEscapePressed: backend.fermerCentre()
        }
    }
}
