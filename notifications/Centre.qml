// Le centre de notifications : tout ce qui est arrivé et n'a pas été fermé, « Ne pas déranger », tout effacer.
import QtQuick
import QtQuick.Shapes
import AetherOS

Item {
    id: centre
    property real hauteurMaxi: 640
    readonly property int marge: 16
    implicitWidth: 404 + 2 * marge
    implicitHeight: panneau.height + 2 * marge
    Binding { target: Theme; property: "dark"; value: backend.dark }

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
    component Rond: Rectangle {
        id: rond
        property string d: ""
        property string nom: ""
        signal active()
        width: 30; height: 30; radius: 15
        color: zoneRond.containsMouse ? Theme.veil(0.12) : "transparent"
        Accessible.role: Accessible.Button
        Accessible.name: nom
        Trace { anchors.centerIn: parent; taille: 17; d: rond.d; tint: Theme.inkSoft }
        MouseArea { id: zoneRond; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rond.active() }
    }

    Rectangle {
        id: panneau
        objectName: "centre"
        x: centre.marge; y: centre.marge
        width: 404
        height: Math.min(centre.hauteurMaxi, entete.height + corps.height + 34)
        radius: Theme.rayonPanneau
        color: Theme.dark ? Qt.rgba(0.035, 0.043, 0.065, 0.975) : Qt.rgba(0.96, 0.97, 0.985, 0.985)
        border.width: 1
        border.color: Theme.glassEdge

        Column {
            id: entete
            x: 16; y: 14
            width: parent.width - 32
            spacing: 12
            Item {
                width: parent.width
                height: 30
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Notifications"
                    color: Theme.ink
                    font.family: Theme.face; font.pixelSize: 17; font.weight: Font.DemiBold
                }
                Row {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Rond { objectName: "reglages"; nom: "Réglages des notifications"; onActive: backend.ouvrirReglages()
                           d: "M3.500 6.500h6.500M13 6.500h3.500M3.500 13.500h3.500M10 13.500h6.500M11.500 5a1.500 1.500 0 1 0 0 3 1.500 1.500 0 0 0 0-3zM8.500 12a1.500 1.500 0 1 0 0 3 1.500 1.500 0 0 0 0-3z" }
                    Rond { objectName: "fermerCentre"; nom: "Fermer"; d: "M5.500 5.500l9 9M14.500 5.500l-9 9"; onActive: backend.fermerCentre() }
                }
            }
            // « Ne pas déranger » : un interrupteur, et le nombre de notifications gardées
            Item {
                width: parent.width
                height: 34
                Rectangle {
                    id: bascule
                    objectName: "silence"
                    property bool oui: backend.silenceRegle
                    anchors.verticalCenter: parent.verticalCenter
                    width: 40; height: 22; radius: 11
                    color: oui ? Theme.accent : Theme.veil(0.16)
                    Accessible.role: Accessible.CheckBox
                    Accessible.name: "Ne pas déranger"
                    Accessible.checked: oui
                    Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
                    Rectangle {
                        x: bascule.oui ? 20 : 2; y: 2
                        width: 18; height: 18; radius: 9
                        color: bascule.oui ? Theme.surAccent : (Theme.dark ? "#f5f5f7" : "#ffffff")
                        Behavior on x { NumberAnimation { duration: Theme.dureeBreve; easing.type: Easing.OutCubic } }
                    }
                    MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: backend.setSilence(!bascule.oui) }
                }
                Column {
                    anchors.left: bascule.right; anchors.leftMargin: 12
                    anchors.right: effacer.left; anchors.rightMargin: 10
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 1
                    Text { text: "Ne pas déranger"; color: Theme.ink; font.family: Theme.face; font.pixelSize: 13 }
                    Text {
                        width: parent.width
                        visible: backend.silence
                        text: backend.silenceRegle ? "Les bulles sont rangées ici sans s'afficher." : "Demandé par une application (partage d'écran…)."
                        color: Theme.inkFaint
                        font.family: Theme.face; font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
                Rectangle {
                    id: effacer
                    objectName: "toutEffacer"
                    visible: backend.nombre > 0
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: texteEffacer.implicitWidth + 24; height: 30
                    radius: Theme.rayonBouton
                    color: zoneEffacer.containsMouse ? Theme.veil(0.14) : Theme.veil(0.07)
                    Text { id: texteEffacer; anchors.centerIn: parent; text: "Tout effacer"; color: Theme.ink; font.family: Theme.face; font.pixelSize: 12; font.weight: Font.Medium }
                    MouseArea { id: zoneEffacer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.toutEffacer() }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
        }
        Item {
            id: corps
            x: 12
            anchors.top: entete.bottom; anchors.topMargin: 10
            width: parent.width - 24
            height: backend.nombre > 0 ? Math.min(liste.contentHeight, centre.hauteurMaxi - entete.height - 34) : 150
            Column {
                visible: backend.nombre === 0
                anchors.centerIn: parent
                spacing: 8
                Trace { anchors.horizontalCenter: parent.horizontalCenter; taille: 30; tint: Theme.inkFaint
                        d: "M5 14.500c1-1 1.200-2.400 1.200-3.500V8.500a3.800 3.800 0 0 1 7.600 0V11c0 1.100.200 2.500 1.200 3.500zM8.500 16.800h3" }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Aucune notification"; color: Theme.inkSoft; font.family: Theme.face; font.pixelSize: 13 }
            }
            ListView {
                id: liste
                objectName: "historique"
                anchors.fill: parent
                visible: backend.nombre > 0
                clip: true
                spacing: 8
                boundsBehavior: Flickable.StopAtBounds
                model: backend.modeleHistorique
                Molette {}
                delegate: Item {
                    id: ligne
                    required property var fiche
                    width: liste.width
                    height: carte.height
                    Carte {
                        id: carte
                        width: ligne.width
                        auCentre: true
                        fiche: ligne.fiche
                        onFerme: backend.fermer(ligne.fiche.id)
                        onClic: backend.clic(ligne.fiche.id)
                        onAction: (cle) => backend.action(ligne.fiche.id, cle)
                        onLien: (adresse) => backend.ouvrirLien(adresse)
                    }
                }
                remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.dureeBreve } }
                displaced: Transition { NumberAnimation { properties: "y"; duration: Theme.duree; easing.type: Easing.OutCubic } }
            }
        }
    }
}
