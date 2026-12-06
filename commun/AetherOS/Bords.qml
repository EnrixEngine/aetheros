// Bords de fenêtre : nos fenêtres n'ont plus le cadre du système, on les redimensionne donc en
// tirant leurs bords et leurs coins, comme n'importe quelle fenêtre. À poser en dernier dans la
// fenêtre (par-dessus le reste) :
//     Bords {}
import QtQuick
import QtQuick.Window

Item {
    id: bords
    property Window fenetre: Window.window
    property int prise: 12          // épaisseur de la zone qu'on attrape, sur les côtés
    property int coin: 22           // côté de la zone d'un coin
    anchors.fill: parent
    z: 1000
    // rien à tirer quand la fenêtre est agrandie ou en plein écran
    visible: fenetre !== null && fenetre.visibility === Window.Windowed

    component Zone: MouseArea {
        property int cotes: 0
        acceptedButtons: Qt.LeftButton
        hoverEnabled: true
        onPressed: if (bords.fenetre) bords.fenetre.startSystemResize(cotes)
    }
    Zone { cotes: Qt.TopEdge; cursorShape: Qt.SizeVerCursor; height: bords.prise
           anchors { top: parent.top; left: parent.left; right: parent.right; leftMargin: bords.coin; rightMargin: bords.coin } }
    Zone { cotes: Qt.BottomEdge; cursorShape: Qt.SizeVerCursor; height: bords.prise
           anchors { bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: bords.coin; rightMargin: bords.coin } }
    Zone { cotes: Qt.LeftEdge; cursorShape: Qt.SizeHorCursor; width: bords.prise
           anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: bords.coin; bottomMargin: bords.coin } }
    Zone { cotes: Qt.RightEdge; cursorShape: Qt.SizeHorCursor; width: bords.prise
           anchors { right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: bords.coin; bottomMargin: bords.coin } }
    Zone { cotes: Qt.TopEdge | Qt.LeftEdge; cursorShape: Qt.SizeFDiagCursor; width: bords.coin; height: bords.coin; anchors { top: parent.top; left: parent.left } }
    Zone { cotes: Qt.BottomEdge | Qt.RightEdge; cursorShape: Qt.SizeFDiagCursor; width: bords.coin; height: bords.coin; anchors { bottom: parent.bottom; right: parent.right } }
    Zone { cotes: Qt.TopEdge | Qt.RightEdge; cursorShape: Qt.SizeBDiagCursor; width: bords.coin; height: bords.coin; anchors { top: parent.top; right: parent.right } }
    Zone { cotes: Qt.BottomEdge | Qt.LeftEdge; cursorShape: Qt.SizeBDiagCursor; width: bords.coin; height: bords.coin; anchors { bottom: parent.bottom; left: parent.left } }
}
