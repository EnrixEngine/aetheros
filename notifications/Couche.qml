// Les fenêtres des notifications sous Wayland : posées « en couche » dans un coin de l'écran, au-dessus des
// fenêtres ordinaires (mais pas d'un jeu en plein écran), sans jamais prendre le clavier pour les bulles.
// Chargé aussi par « --sonde » (backend absent) pour vérifier que le module des fenêtres en couche répond.
import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

QtObject {
    id: racine
    readonly property bool essai: typeof sonde !== "undefined" && sonde === true
    readonly property string pos: essai || !backend ? "BottomRight" : backend.position
    readonly property int ancres: (pos.indexOf("Top") === 0 ? LayerShell.Window.AnchorTop : LayerShell.Window.AnchorBottom)
                                  | (pos.indexOf("Left") > 0 ? LayerShell.Window.AnchorLeft : pos.indexOf("Right") > 0 ? LayerShell.Window.AnchorRight : 0)

    property Window bulles: Window {
        visible: !racine.essai && backend.nombreBulles > 0 && !backend.centreOuvert
        title: "Notifications"
        color: "transparent"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        width: contenu.item ? contenu.item.implicitWidth : 412
        height: contenu.item ? Math.max(1, contenu.item.implicitHeight) : 1
        LayerShell.Window.scope: "aetheros-notifications"
        LayerShell.Window.layer: LayerShell.Window.LayerTop
        LayerShell.Window.anchors: racine.ancres
        LayerShell.Window.exclusionZone: 0
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
        LayerShell.Window.activateOnShow: false
        Loader { id: contenu; active: !racine.essai; source: "Bulles.qml" }
    }
    property Window centre: Window {
        id: fenetreCentre
        property bool tenue: false           // elle a eu le clavier : le perdre la ferme (clic ailleurs)
        visible: !racine.essai && backend.centreOuvert
        title: "Centre de notifications"
        color: "transparent"
        flags: Qt.FramelessWindowHint
        width: panneau.item ? panneau.item.implicitWidth : 436
        height: panneau.item ? panneau.item.implicitHeight : 200
        LayerShell.Window.scope: "aetheros-notifications-centre"
        LayerShell.Window.layer: LayerShell.Window.LayerTop
        LayerShell.Window.anchors: racine.ancres
        LayerShell.Window.exclusionZone: 0
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand
        onVisibleChanged: { tenue = false; if (visible) requestActivate() }
        onActiveChanged: { if (active) tenue = true; else if (tenue && visible) backend.fermerCentre() }
        Loader {
            id: panneau
            active: !racine.essai
            source: "Centre.qml"
            focus: true
            Keys.onEscapePressed: backend.fermerCentre()
            onLoaded: item.hauteurMaxi = Qt.binding(function () { return Math.max(260, fenetreCentre.screen.height - 140) })
        }
    }
}
