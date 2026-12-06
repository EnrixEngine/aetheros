// Poignée de fenêtre : la zone par laquelle on attrape une fenêtre AetherOS, puisqu'elle n'a plus
// la barre de titre du système. Glisser déplace la fenêtre (le gestionnaire de fenêtres garde la
// main : aimantation aux bords, moitiés d'écran), un double-clic l'agrandit ou la rétablit.
// À poser sous les boutons et les champs : ils passent avant elle.
import QtQuick
import QtQuick.Window

Item {
    id: poignee
    property Window fenetre: Window.window
    function basculer() {
        if (!fenetre) return
        if (fenetre.visibility === Window.Maximized) fenetre.showNormal(); else fenetre.showMaximized()
    }
    DragHandler {
        target: null
        acceptedButtons: Qt.LeftButton
        // ne prend jamais la main sur un champ ou un bouton qu'on est en train d'utiliser
        grabPermissions: PointerHandler.CanTakeOverFromHandlersOfDifferentType | PointerHandler.ApprovesTakeOverByAnything
        onActiveChanged: if (active && poignee.fenetre) poignee.fenetre.startSystemMove()
    }
    TapHandler {
        acceptedButtons: Qt.LeftButton
        gesturePolicy: TapHandler.DragThreshold
        onDoubleTapped: poignee.basculer()
    }
}
