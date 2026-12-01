// Fenêtre de compatibilité AETHERos.
// Reçoit l'objet `backend` (voir exedoctor_ui.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: win
    visible: true
    title: backend.programName
    width: 600
    height: Math.min(page.implicitHeight + 56, 760)
    minimumWidth: 520
    minimumHeight: 260
    color: "#0c0c0e"

    readonly property color ink: "#f5f5f7"
    readonly property color inkSoft: "#a1a1a6"
    readonly property color inkFaint: "#6e6e73"
    readonly property color accent: "#3ee0e0"
    readonly property color amber: "#f5b84a"
    readonly property color red: "#ff6b6b"
    readonly property color hairline: Qt.rgba(1, 1, 1, 0.10)
    readonly property color surface: Qt.rgba(1, 1, 1, 0.04)
    readonly property string face: backend.fontFamily

    function levelColor(level) {
        return level === "bad" ? red : level === "warn" ? amber : level === "ok" ? accent : inkFaint
    }

    onClosing: function (close) { backend.cancel() }

    // Lueur discrète en haut de la fenêtre
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 180
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.24, 0.88, 0.88, 0.07) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    component PillButton: Button {
        id: btn
        property bool primary: false
        property bool quiet: false
        implicitHeight: 40
        leftPadding: 22
        rightPadding: 22
        font.family: win.face
        font.pixelSize: 14
        font.weight: Font.DemiBold
        contentItem: Text {
            text: btn.text
            font: btn.font
            color: btn.primary ? "#04181a" : (btn.quiet ? win.inkSoft : win.ink)
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            opacity: btn.enabled ? 1 : 0.4
        }
        background: Rectangle {
            radius: height / 2
            color: btn.primary ? (btn.down ? Qt.darker(win.accent, 1.15) : (btn.hovered ? Qt.lighter(win.accent, 1.08) : win.accent))
                               : (btn.quiet ? (btn.hovered ? win.surface : "transparent")
                                            : (btn.down ? Qt.rgba(1, 1, 1, 0.12) : (btn.hovered ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.06))))
            border.width: btn.primary || btn.quiet ? 0 : 1
            border.color: win.hairline
            Rectangle {            // anneau de focus clavier
                anchors.fill: parent
                anchors.margins: -3
                radius: height / 2
                color: "transparent"
                border.width: btn.visualFocus ? 2 : 0
                border.color: Qt.rgba(0.24, 0.88, 0.88, 0.6)
            }
        }
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
    }

    ColumnLayout {
        id: page
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 28
        spacing: 22

        // En-tête : icône du programme, nom, origine
        RowLayout {
            spacing: 16
            Layout.fillWidth: true
            Rectangle {
                width: 56; height: 56; radius: 14
                color: win.surface
                border.width: 1
                border.color: win.hairline
                Image {
                    anchors.centerIn: parent
                    width: backend.programIcon !== "" ? 40 : 30
                    height: width
                    sourceSize.width: 80
                    sourceSize.height: 80
                    fillMode: Image.PreserveAspectFit
                    source: backend.programIcon !== "" ? backend.programIcon : backend.logo
                    smooth: true
                }
            }
            ColumnLayout {
                spacing: 3
                Layout.fillWidth: true
                Text {
                    text: backend.programName
                    color: win.ink
                    font.family: win.face
                    font.pixelSize: 20
                    font.weight: Font.DemiBold
                    elide: Text.ElideMiddle
                    Layout.fillWidth: true
                }
                Text {
                    text: backend.subtitle
                    color: win.inkSoft
                    font.family: win.face
                    font.pixelSize: 13
                    elide: Text.ElideMiddle
                    Layout.fillWidth: true
                }
            }
        }

        // Verdict
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: verdictRow.implicitHeight + 28
            radius: 14
            color: win.surface
            border.width: 1
            border.color: win.hairline
            RowLayout {
                id: verdictRow
                anchors.fill: parent
                anchors.margins: 14
                anchors.leftMargin: 18
                spacing: 14
                Rectangle {
                    width: 10; height: 10; radius: 5
                    color: win.levelColor(backend.state === "error" ? "bad" : backend.verdictLevel)
                    Rectangle {
                        anchors.centerIn: parent
                        width: 22; height: 22; radius: 11
                        color: parent.color
                        opacity: 0.18
                    }
                }
                ColumnLayout {
                    spacing: 2
                    Layout.fillWidth: true
                    Text {
                        text: backend.headline
                        color: win.ink
                        font.family: win.face
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    Text {
                        visible: text !== ""
                        text: backend.statusText
                        color: win.inkSoft
                        font.family: win.face
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }
        }

        // Barre d'avancement pendant la préparation
        Item {
            visible: backend.state === "running"
            Layout.fillWidth: true
            implicitHeight: 3
            Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(1, 1, 1, 0.08) }
            Rectangle {
                id: runner
                width: parent.width * 0.28
                height: parent.height
                radius: 2
                color: win.accent
                SequentialAnimation on x {
                    running: backend.state === "running"
                    loops: Animation.Infinite
                    NumberAnimation { from: 0; to: runner.parent.width - runner.width; duration: 1100; easing.type: Easing.InOutCubic }
                    NumberAnimation { from: runner.parent.width - runner.width; to: 0; duration: 1100; easing.type: Easing.InOutCubic }
                }
            }
        }

        // Points d'attention
        ColumnLayout {
            visible: backend.state === "report" && backend.issues.length > 0
            Layout.fillWidth: true
            spacing: 10
            Text {
                text: "À savoir"
                color: win.inkFaint
                font.family: win.face
                font.pixelSize: 12
                font.weight: Font.DemiBold
                font.letterSpacing: 0.6
                font.capitalization: Font.AllUppercase
            }
            Repeater {
                model: backend.issues
                RowLayout {
                    spacing: 12
                    Layout.fillWidth: true
                    Rectangle {
                        width: 6; height: 6; radius: 3
                        color: win.levelColor(modelData.level)
                        Layout.alignment: Qt.AlignTop
                        Layout.topMargin: 7
                    }
                    Text {
                        text: modelData.text
                        color: win.ink
                        font.family: win.face
                        font.pixelSize: 13
                        lineHeight: 1.25
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }
        }

        // Détails techniques repliables
        ColumnLayout {
            visible: backend.state === "report" || backend.state === "error"
            Layout.fillWidth: true
            spacing: 10
            property bool open: false
            id: detailsBox
            Text {
                text: (detailsBox.open ? "Masquer" : "Afficher") + " les détails techniques"
                color: detailsArea.containsMouse ? win.ink : win.inkSoft
                font.family: win.face
                font.pixelSize: 13
                MouseArea {
                    id: detailsArea
                    anchors.fill: parent
                    anchors.margins: -6
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: detailsBox.open = !detailsBox.open
                }
            }
            Rectangle {
                visible: detailsBox.open
                Layout.fillWidth: true
                implicitHeight: Math.min(detailsCol.implicitHeight + 24, 260)
                radius: 12
                color: Qt.rgba(0, 0, 0, 0.35)
                border.width: 1
                border.color: win.hairline
                clip: true
                Flickable {
                    anchors.fill: parent
                    anchors.margins: 12
                    contentHeight: detailsCol.implicitHeight
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    ColumnLayout {
                        id: detailsCol
                        width: parent.width - 10
                        spacing: 7
                        Repeater {
                            model: backend.details
                            RowLayout {
                                spacing: 10
                                Layout.fillWidth: true
                                Rectangle {
                                    width: 5; height: 5; radius: 3
                                    color: win.levelColor(modelData.level)
                                    Layout.alignment: Qt.AlignTop
                                    Layout.topMargin: 6
                                }
                                Text {
                                    text: modelData.text
                                    color: win.inkSoft
                                    font.family: win.face
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }
                            }
                        }
                    }
                }
            }
        }

        // Actions
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 10
            Item { Layout.fillWidth: true }
            PillButton {
                text: backend.state === "report" ? "Annuler" : (backend.state === "running" ? "Masquer" : "Fermer")
                quiet: backend.state === "running"
                onClicked: { backend.cancel(); win.close() }
            }
            PillButton {
                visible: backend.state === "report" && backend.hasFixes
                text: "Lancer sans corriger"
                onClicked: backend.launch(false)
            }
            PillButton {
                id: go
                visible: backend.state === "report"
                primary: true
                focus: true
                text: backend.hasFixes ? "Corriger et lancer" : (backend.verdictLevel === "bad" ? "Lancer quand même" : "Lancer")
                onClicked: backend.launch(backend.hasFixes)
            }
        }
    }

    Shortcut { sequence: "Escape"; onActivated: { backend.cancel(); win.close() } }
    Connections {
        target: backend
        function onHideWindow() { win.hide() }
        function onShowWindow() { win.show(); win.raise(); win.requestActivate() }
    }
    Component.onCompleted: go.forceActiveFocus()
}
