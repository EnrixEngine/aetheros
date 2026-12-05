// La barre flottante des pages : la même que la barre des tâches d'AetherOS (icônes au trait,
// trait cyan sous l'entrée ouverte, filets entre familles, nom au survol).
import QtQuick
import QtQuick.Shapes

Rectangle {
    id: dock
    property var model: []          // [{ key, title, glyph, groupe }]
    property string current: ""     // clé de l'entrée ouverte
    property real largeurMax: 10000
    property var hint: null         // entrée survolée : { text, x }
    signal choisi(string key)
    width: Math.min(largeurMax, dockRow.implicitWidth + 16)
    height: 56
    radius: Theme.rayonPanneau
    color: Theme.dark ? Qt.rgba(0.075, 0.085, 0.115, 0.97) : Qt.rgba(1, 1, 1, 0.96)
    border.width: 1
    border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.13) : Qt.rgba(0, 0, 0, 0.08)
    Rectangle {
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        width: parent.width - 2 * parent.radius
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.5; color: Theme.dark ? Qt.rgba(1, 1, 1, 0.28) : "transparent" }
            GradientStop { position: 1; color: "transparent" }
        }
    }
    Flickable {
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        contentWidth: dockRow.implicitWidth
        clip: contentWidth > width
        interactive: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        Row {
            id: dockRow
            height: parent.height
            spacing: 2
            Repeater {
                model: dock.model
                delegate: Row {
                    id: slot
                    required property var modelData
                    required property int index
                    height: dockRow.height
                    spacing: 2
                    // filet entre deux familles de pages
                    Item {
                        visible: slot.index > 0 && dock.model[slot.index - 1].groupe !== slot.modelData.groupe
                        width: 11; height: parent.height
                        Rectangle { anchors.centerIn: parent; width: 1; height: 22; color: Theme.veil(0.12) }
                    }
                    Item {
                        id: nav
                        readonly property bool active: dock.current === slot.modelData.key
                        width: 42; height: 42
                        anchors.verticalCenter: parent.verticalCenter
                        activeFocusOnTab: true
                        Accessible.role: Accessible.PageTab
                        Accessible.name: slot.modelData.title
                        Keys.onReturnPressed: dock.choisi(slot.modelData.key)
                        Keys.onSpacePressed: dock.choisi(slot.modelData.key)
                        function tell(on) { dock.hint = on ? { text: slot.modelData.title, x: nav.mapToItem(dock, 21, 0).x } : null }
                        Rectangle {
                            anchors.fill: parent
                            // concentrique avec la barre : son rayon moins l'écart qui les sépare
                            radius: Theme.rayonDedans(dock.radius, (dock.height - nav.height) / 2)
                            color: nav.active ? Theme.teinte(Theme.accent, Theme.dark ? 0.13 : 0.12) : navArea.containsMouse ? Theme.veil(0.06) : "transparent"
                            border.width: nav.activeFocus ? 1 : 0
                            border.color: Theme.veil(0.4)
                            Behavior on color { ColorAnimation { duration: Theme.duree } }
                            Lisere { force: nav.active ? 0.6 : 0; halo: nav.active; teinte: Theme.accent; Behavior on force { NumberAnimation { duration: Theme.duree } } }
                        }
                        Trait {
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: navArea.containsMouse && !nav.active ? -1 : 0
                            d: slot.modelData.glyph
                            tint: nav.active ? Theme.accentInk : navArea.containsMouse ? Theme.ink : Theme.inkSoft
                            weight: nav.active ? 1.7 : 1.5
                            Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeEntree } }
                        }
                        MouseArea {
                            id: navArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dock.choisi(slot.modelData.key)
                            onContainsMouseChanged: nav.tell(containsMouse)
                        }
                        onActiveFocusChanged: tell(activeFocus)
                    }
                }
            }
        }
        // Le trait cyan de la page ouverte : un seul, qui glisse d'une icône à l'autre et dépasse à
        // peine avant de se poser (on voit d'où l'on vient et où l'on va).
        Rectangle {
            id: trait
            readonly property int rang: {
                for (var i = 0; i < dock.model.length; i++)
                    if (dock.model[i].key === dock.current)
                        return i
                return -1
            }
            // milieu de l'icône de rang i : cases de 42, espacées de 2, filet de 11 entre deux familles
            function milieu(i) {
                var x = 0
                for (var j = 0; j <= i; j++) {
                    if (j > 0) x += 2
                    if (j > 0 && dock.model[j - 1].groupe !== dock.model[j].groupe) x += 13
                    if (j < i) x += 42
                }
                return x + 21
            }
            visible: rang >= 0
            x: milieu(Math.max(0, rang)) - width / 2
            y: (dock.height - 42) / 2 + 42 + 1
            width: 14
            height: 3
            radius: 1.5
            color: Theme.accent
            Behavior on x { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        }
    }

    // Nom de la page survolée, au-dessus de la barre
    Rectangle {
        visible: dock.hint !== null
        x: (dock.hint ? dock.hint.x : 0) - width / 2
        y: -height - 8
        width: hintLabel.implicitWidth + 20
        height: 28
        radius: 9
        color: Theme.popup
        border.width: 1
        border.color: Theme.veil(0.14)
        Text { id: hintLabel; anchors.centerIn: parent; text: dock.hint ? dock.hint.text : ""; color: Theme.ink; font.family: Theme.face; font.pixelSize: 12; font.weight: Font.Medium }
    }
}
