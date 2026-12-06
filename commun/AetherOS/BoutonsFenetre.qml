// Les trois commandes d'une fenêtre AetherOS : réduire, agrandir ou rétablir, fermer.
// Elles remplacent les boutons de la barre de titre du système, dans notre trait fin.
import QtQuick
import QtQuick.Shapes
import QtQuick.Window

Row {
    id: boutons
    property Window fenetre: Window.window
    readonly property bool agrandie: fenetre !== null && fenetre.visibility === Window.Maximized
    spacing: 2

    component Commande: Item {
        id: commande
        property string nom: ""
        property string trace: ""
        property bool fermeture: false
        signal active()
        width: 34; height: 30
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: nom
        Accessible.onPressAction: active()
        Keys.onReturnPressed: active()
        Keys.onSpacePressed: active()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: commande.fermeture && (zone.containsMouse || zone.pressed)
                   ? Theme.teinte(Theme.red, zone.pressed ? 0.3 : 0.2)
                   : Theme.veil(zone.pressed ? 0.12 : zone.containsMouse ? 0.08 : 0)
            border.width: commande.activeFocus ? 1 : 0
            border.color: Theme.inkSoft
            Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
        }
        Shape {
            anchors.centerIn: parent
            width: 12; height: 12
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: commande.fermeture && zone.containsMouse ? Theme.red : zone.containsMouse ? Theme.ink : Theme.inkSoft
                strokeWidth: 1.4; fillColor: "transparent"
                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                PathSvg { path: commande.trace }
            }
        }
        MouseArea { id: zone; anchors.fill: parent; hoverEnabled: true; onClicked: commande.active() }
    }

    Commande {
        nom: "Réduire"
        trace: "M1.500 6h9"
        onActive: boutons.fenetre.showMinimized()
    }
    Commande {
        nom: boutons.agrandie ? "Rétablir" : "Agrandir"
        trace: boutons.agrandie
               ? "M1.500 4.200h6.300v6.300H1.500zM4.200 4.200V1.500h6.300v6.300H7.800"
               : "M3 1.500h6a1.500 1.500 0 0 1 1.500 1.500v6a1.500 1.500 0 0 1-1.500 1.500H3A1.500 1.500 0 0 1 1.500 9V3A1.500 1.500 0 0 1 3 1.500z"
        onActive: boutons.agrandie ? boutons.fenetre.showNormal() : boutons.fenetre.showMaximized()
    }
    Commande {
        nom: "Fermer"
        fermeture: true
        trace: "M2 2l8 8M10 2l-8 8"
        onActive: boutons.fenetre.close()
    }
}
