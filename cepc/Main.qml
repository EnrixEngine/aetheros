// « Ce PC » d'AetherOS : les dossiers personnels et les disques, d'un coup d'œil.
// Reçoit l'objet `backend` (voir aetheros_cepc.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: "Ce PC"
    width: 940
    height: 660
    minimumWidth: 560
    minimumHeight: 420
    color: dark ? "#05060a" : "#e9edf3"

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: dark ? "#f5f5f7" : "#1d1d1f"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#62636a"
    readonly property color inkFaint: dark ? "#6e6e73" : "#93949b"
    readonly property color glassEdge: dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.85)
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
    readonly property bool large: width >= 760

    Connections {
        target: backend
        // Sous Wayland, une fenêtre ne peut pas se placer elle-même au premier plan : on la rouvre.
        function onRaiseRequested() { win.hide(); reouvrir.restart() }
        // le dossier s'ouvre dans l'explorateur : cette fenêtre a fait son travail
        function onOuvert() { win.close() }
    }
    Timer { id: reouvrir; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }
    // la place libre change pendant qu'on regarde (copie, téléchargement, clé qu'on branche)
    Timer { running: win.visible; interval: 5000; repeat: true; onTriggered: backend.relire() }
    Shortcut { sequence: "F5"; onActivated: backend.relire() }
    Shortcut { sequence: "Escape"; onActivated: win.close() }

    component Glyph: Shape {
        property string d: ""
        property color tint: win.inkSoft
        implicitWidth: 20; implicitHeight: 20
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: tint
            strokeWidth: 1.5
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: d }
        }
    }
    component Label: Text {
        color: win.ink
        font.family: "Inter"
        font.pixelSize: 14
        elide: Text.ElideRight
    }
    component Caption: Label {
        color: win.inkFaint
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
        Layout.leftMargin: 4
        Layout.topMargin: 6
    }
    // une tuile de verre sur laquelle on clique : elle s'éclaire au survol, s'enfonce à peine au clic
    component Tuile: Rectangle {
        id: tuile
        property string nom: ""
        signal active()
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        radius: Theme.rayonPanneau
        color: zone.containsMouse || activeFocus ? Theme.teinte(Theme.accent, 0.07) : Theme.surface
        border.width: 1
        border.color: zone.containsMouse || activeFocus ? Theme.teinte(Theme.accent, 0.45) : win.glassEdge
        scale: zone.pressed ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve } }
        Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: nom
        Accessible.onPressAction: active()
        Keys.onReturnPressed: active()
        Keys.onSpacePressed: active()
        Apparition {}
        MouseArea { id: zone; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tuile.active() }
    }

    Fond { anchors.fill: parent; source: backend.fond }
    // la fenêtre n'a pas la barre de titre du système : on l'attrape par le haut du panneau
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 74 }

    Rectangle {
        id: panneau
        anchors.fill: parent
        anchors.margins: 14
        radius: Theme.rayonPanneau
        color: Theme.glass
        border.width: 1
        border.color: win.glassEdge

        Item {
            id: titre
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 60
            RowLayout {
                anchors.left: parent.left
                anchors.leftMargin: 22
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                Shape {
                    implicitWidth: 22; implicitHeight: 22
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: "transparent"; fillColor: win.ink
                        PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" }
                    }
                    Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: Theme.accent }
                }
                Label { text: "Ce PC"; font.weight: Font.DemiBold; color: win.inkSoft }
            }
            BoutonsFenetre { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter }
        }
        Horizon {
            id: horizon
            anchors.top: titre.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            vivant: win.active
        }

        Flickable {
            id: page
            anchors.top: horizon.bottom
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.topMargin: 6
            anchors.bottomMargin: 2
            readonly property real marge: Math.max(24, (width - 1000) / 2)
            contentWidth: width
            contentHeight: contenu.implicitHeight + 34
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Molette {}
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            ColumnLayout {
                id: contenu
                x: page.marge
                y: 8
                width: page.width - 2 * page.marge
                spacing: 14

                Caption { text: "Dossiers" }
                GridLayout {
                    Layout.fillWidth: true
                    columns: win.large ? 4 : 2
                    columnSpacing: 12
                    rowSpacing: 12
                    Repeater {
                        model: backend.dossiers
                        delegate: Tuile {
                            id: dossier
                            required property var modelData
                            nom: modelData.nom
                            implicitHeight: 56
                            onActive: backend.ouvrirDossier(modelData.chemin)
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 16
                                anchors.rightMargin: 14
                                spacing: 12
                                Glyph {
                                    tint: Theme.accentInk
                                    d: dossier.modelData.genre === "accueil"
                                       ? "M3.500 9.200L10 3.600l6.500 5.600M5.200 8v7.600a.8.8 0 0 0 .8.8h8a.8.8 0 0 0 .8-.8V8M8.300 16.400v-4.200h3.400v4.200"
                                       : "M3 6.200A1.700 1.700 0 0 1 4.700 4.500h3.100l1.700 1.900h5.800A1.700 1.700 0 0 1 17 8.100v5.900a1.700 1.700 0 0 1-1.700 1.700H4.700A1.700 1.700 0 0 1 3 14z"
                                }
                                Label { text: dossier.modelData.nom; Layout.fillWidth: true }
                            }
                        }
                    }
                }

                Caption { text: "Disques"; Layout.topMargin: 12 }
                // un disque par tuile : la jauge sur toute la largeur, la place libre en grand
                GridLayout {
                    Layout.fillWidth: true
                    columns: win.large ? 2 : 1
                    columnSpacing: 14
                    rowSpacing: 14
                    Repeater {
                        model: backend.disques
                        delegate: Tuile {
                            id: disque
                            required property var modelData
                            readonly property bool attente: backend.occupe === modelData.chemin
                            nom: modelData.nom
                            implicitHeight: 138
                            onActive: backend.ouvrirDisque(modelData.chemin)
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 20
                                anchors.rightMargin: 20
                                anchors.topMargin: 16
                                anchors.bottomMargin: 16
                                spacing: 0
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 12
                                    Glyph {
                                        d: "M4.600 4h10.800a1.600 1.600 0 0 1 1.600 1.600v8.800a1.600 1.600 0 0 1-1.600 1.600H4.600A1.600 1.600 0 0 1 3 14.400V5.600A1.600 1.600 0 0 1 4.600 4zM3 11.500h14M13.800 13.800h.1"
                                        tint: disque.modelData.systeme ? Theme.accentInk : win.inkSoft
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Label { text: disque.modelData.nom; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                        Label { visible: text !== ""; text: disque.modelData.modele; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true }
                                    }
                                    Label { visible: disque.attente; text: "Ouverture…"; color: Theme.accentInk; font.pixelSize: 13 }
                                }
                                Item { Layout.fillHeight: true }
                                // la jauge : cyan, rouge quand il reste moins d'un dixième
                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: 12
                                    radius: 6
                                    color: win.veil(0.1)
                                    Rectangle {
                                        visible: disque.modelData.mesure
                                        width: Math.max(parent.height, parent.width * disque.modelData.ratio)
                                        height: parent.height
                                        radius: 6
                                        color: disque.modelData.plein ? Theme.red : Theme.accent
                                        Behavior on width { NumberAnimation { duration: Theme.dureeLongue; easing.type: Easing.OutCubic } }
                                    }
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.topMargin: 10
                                    spacing: 6
                                    Label {
                                        text: disque.modelData.mesure ? disque.modelData.libre + " libres" : disque.modelData.total
                                        font.pixelSize: 18
                                        font.weight: Font.DemiBold
                                        color: disque.modelData.plein ? Theme.red : win.ink
                                        Layout.alignment: Qt.AlignBaseline
                                    }
                                    Label {
                                        text: disque.modelData.mesure ? "sur " + disque.modelData.total : "cliquez pour l'ouvrir et voir la place libre"
                                        color: win.inkSoft
                                        font.pixelSize: 13
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignBaseline
                                    }
                                    Label {
                                        visible: disque.modelData.mesure
                                        text: disque.modelData.pris + " utilisés"
                                        color: win.inkSoft
                                        font.pixelSize: 13
                                        Layout.alignment: Qt.AlignBaseline
                                    }
                                }
                            }
                        }
                    }
                }
                Label {
                    visible: backend.avis !== ""
                    text: backend.avis
                    color: Theme.red
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                }
            }
        }
    }

    Bords {}
}
