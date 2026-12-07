// Une notification : en bulle dans un coin de l'écran, ou en ligne dans le centre de notifications.
import QtQuick
import QtQuick.Shapes
import AetherOS

Item {
    id: carte
    property var fiche: ({})
    property bool auCentre: false
    signal ferme()
    signal clic()
    signal action(string cle)
    signal survole(bool dessus)
    signal lien(string adresse)

    readonly property bool urgente: fiche.urgence === 2
    readonly property string cloche: "M5 14.500c1-1 1.200-2.400 1.200-3.500V8.500a3.800 3.800 0 0 1 7.600 0V11c0 1.100.200 2.500 1.200 3.500zM8.500 16.800h3"
    width: 380
    height: fond.height

    component Trace: Item {
        id: g
        property string d: ""
        property color tint: Theme.inkSoft
        property real taille: 18
        width: taille; height: taille
        Shape {
            width: 20; height: 20
            scale: g.taille / 20
            transformOrigin: Item.TopLeft
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: g.tint; strokeWidth: 1.5; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { path: g.d } }
        }
    }

    HoverHandler { id: dessus; onHoveredChanged: carte.survole(hovered) }
    Rectangle {
        id: fond
        width: parent.width
        height: colonne.height + 26
        radius: carte.auCentre ? Theme.rayonDedans(Theme.rayonPanneau, 12) : Theme.rayonPanneau
        color: carte.auCentre ? Theme.veil(dessus.hovered ? 0.085 : 0.055)
                              : Theme.dark ? Qt.rgba(0.043, 0.051, 0.075, 0.97) : Qt.rgba(1, 1, 1, 0.98)
        border.width: 1
        border.color: carte.urgente ? Theme.teinte(Theme.red, 0.75) : carte.auCentre ? "transparent" : Theme.glassEdge
        Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
    }
    MouseArea {
        anchors.fill: fond
        cursorShape: carte.fiche.defaut ? Qt.PointingHandCursor : Qt.ArrowCursor
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: (mouse) => { if (mouse.button === Qt.MiddleButton) carte.ferme(); else carte.clic() }
    }
    Column {
        id: colonne
        x: 14; y: 13
        width: fond.width - 28
        spacing: 7
        // d'où elle vient, et quand
        Item {
            width: parent.width
            height: 18
            Image {
                id: logo
                width: 18; height: 18
                source: carte.fiche.icone || ""
                sourceSize.width: 36; sourceSize.height: 36
                fillMode: Image.PreserveAspectFit
                asynchronous: true
                visible: status === Image.Ready
            }
            Trace { visible: !logo.visible; d: carte.cloche; tint: carte.urgente ? Theme.red : Theme.accentInk }
            Text {
                x: 26
                width: parent.width - 26 - heure.width - 34
                anchors.verticalCenter: parent.verticalCenter
                text: carte.fiche.appli || "Notification"
                color: Theme.inkSoft
                font.family: Theme.face; font.pixelSize: 12; font.weight: Font.Medium
                elide: Text.ElideRight
            }
            Text {
                id: heure
                anchors.right: parent.right; anchors.rightMargin: 26
                anchors.verticalCenter: parent.verticalCenter
                text: carte.fiche.heure || ""
                color: Theme.inkFaint
                font.family: Theme.face; font.pixelSize: 11
            }
            Rectangle {
                id: croix
                objectName: "fermerCarte"
                anchors.right: parent.right; anchors.rightMargin: -4
                anchors.verticalCenter: parent.verticalCenter
                width: 22; height: 22; radius: 11
                color: zoneCroix.containsMouse ? Theme.veil(0.12) : "transparent"
                opacity: dessus.hovered || carte.auCentre ? 1 : 0.45
                Trace { anchors.centerIn: parent; taille: 14; d: "M5.500 5.500l9 9M14.500 5.500l-9 9"; tint: Theme.inkSoft }
                MouseArea { id: zoneCroix; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: carte.ferme() }
            }
        }
        // ce qu'elle dit
        Row {
            width: parent.width
            spacing: 12
            Column {
                width: parent.width - (vignette.visible ? vignette.width + 12 : 0)
                spacing: 3
                Text {
                    width: parent.width
                    visible: text !== ""
                    text: carte.fiche.titre || ""
                    textFormat: Text.PlainText
                    color: Theme.ink
                    font.family: Theme.face; font.pixelSize: 14; font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    visible: text !== ""
                    text: carte.fiche.texte || ""
                    textFormat: Text.StyledText
                    color: Theme.dark ? "#c9c9ce" : "#3c3d42"
                    linkColor: Theme.accentInk
                    font.family: Theme.face; font.pixelSize: 13
                    lineHeight: 1.15
                    wrapMode: Text.Wrap
                    maximumLineCount: carte.auCentre ? 6 : 4
                    elide: Text.ElideRight
                    onLinkActivated: (adresse) => carte.lien(adresse)
                }
            }
            Item {
                id: vignette
                visible: image.status === Image.Ready
                width: 52; height: 52
                clip: true
                Image {
                    id: image
                    anchors.fill: parent
                    source: carte.fiche.image || ""
                    sourceSize.width: 104; sourceSize.height: 104
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                }
            }
        }
        // ce qu'on peut en faire
        Flow {
            width: parent.width
            visible: (carte.fiche.actions || []).length > 0
            spacing: 8
            topPadding: 3
            Repeater {
                model: carte.fiche.actions || []
                delegate: Rectangle {
                    id: geste
                    required property var modelData
                    objectName: "geste-" + modelData.cle
                    width: Math.min(texteGeste.implicitWidth + 26, colonne.width)
                    height: 30
                    radius: Theme.rayonBouton
                    color: zoneGeste.containsMouse ? Theme.veil(0.14) : Theme.veil(0.08)
                    border.width: 1
                    border.color: Theme.veil(0.08)
                    scale: zoneGeste.pressed ? Theme.enfonce : 1
                    Text {
                        id: texteGeste
                        anchors.centerIn: parent
                        width: Math.min(implicitWidth, parent.width - 20)
                        text: geste.modelData.texte
                        textFormat: Text.PlainText
                        color: Theme.ink
                        font.family: Theme.face; font.pixelSize: 12; font.weight: Font.Medium
                        elide: Text.ElideRight
                    }
                    MouseArea { id: zoneGeste; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: carte.action(geste.modelData.cle) }
                }
            }
        }
    }
}
