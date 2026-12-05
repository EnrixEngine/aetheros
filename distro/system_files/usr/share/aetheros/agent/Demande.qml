// La demande du mot de passe administrateur d'AetherOS : un panneau de verre, ce que le système
// veut faire, la carte du mot de passe (CarteCle.qml) et « Annuler ».
// Tout l'état vient de `agent` (aetheros_agent.py) ; cette fenêtre ne décide de rien.
import QtQuick
import QtQuick.Window
import QtQuick.Effects

Window {
    id: fen
    readonly property int ombre: 28
    width: 420 + 2 * ombre
    height: panneau.height + 2 * ombre
    visible: false
    color: "transparent"
    title: "Droits d'administrateur"
    flags: Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint

    readonly property color encre: "#f5f5f7"
    readonly property color encreDouce: "#a1a1a6"
    readonly property color cyan: "#00C2FF"
    readonly property color cyanVif: "#7BEFFF"
    readonly property color rubis: "#FF4757"

    // fermer la fenêtre pendant une demande, c'est l'annuler
    onClosing: (fermeture) => { if (agent.etat !== "repos") { fermeture.accepted = false; agent.annuler() } }

    Connections {
        target: agent
        function onMontrer() {
            carte.clear(); carte.erreur = false; carte.clavierComplet = false
            fen.show(); fen.raise(); fen.requestActivate()
            carte.prendreLaMain()
        }
        function onCacher() { fen.hide(); carte.clear() }
        function onSecouer() {
            carte.clear(); carte.erreur = true; secousse.restart()
            carte.prendreLaMain()
        }
    }

    Item {
        id: scene
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: agent.annuler()

        RectangularShadow {
            anchors.fill: panneau
            radius: panneau.radius
            blur: 26; spread: -4; offset.y: 8
            color: Qt.rgba(0, 0, 0, 0.5)
        }
        Rectangle {
            id: panneau
            x: fen.ombre + decalage
            y: fen.ombre
            width: 420
            height: contenu.height + 2 * marge
            readonly property real marge: 14
            property real decalage: 0
            radius: 26
            color: Qt.rgba(0.055, 0.065, 0.095, 0.96)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.12)
            // légère secousse quand le mot de passe est faux
            SequentialAnimation {
                id: secousse
                NumberAnimation { target: panneau; property: "decalage"; to: -9; duration: 55; easing.type: Easing.OutCubic }
                NumberAnimation { target: panneau; property: "decalage"; to: 8; duration: 80; easing.type: Easing.InOutCubic }
                NumberAnimation { target: panneau; property: "decalage"; to: -5; duration: 70; easing.type: Easing.InOutCubic }
                NumberAnimation { target: panneau; property: "decalage"; to: 0; duration: 90; easing.type: Easing.OutCubic }
            }
            // liseré : le filet de lumière en haut du panneau
            Rectangle {
                x: panneau.radius; y: 0.5; width: parent.width - 2 * x; height: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.5) }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
            // on déplace la fenêtre en la prenant par le panneau
            MouseArea { anchors.fill: parent; onPressed: fen.startSystemMove() }

            Column {
                id: contenu
                x: panneau.marge; y: panneau.marge
                width: parent.width - 2 * panneau.marge
                spacing: 12

                // ---- ce qui est demandé
                Item {
                    width: parent.width
                    height: Math.max(42, textes.height)
                    // le bouclier
                    Canvas {
                        id: bouclier
                        x: 4; y: 4
                        width: 30; height: 34
                        onPaint: {
                            var c = getContext("2d"); c.reset()
                            c.lineWidth = 1.7; c.lineJoin = "round"; c.lineCap = "round"
                            c.strokeStyle = fen.cyanVif
                            c.beginPath()
                            c.moveTo(15, 2.5); c.lineTo(27, 7); c.lineTo(27, 16)
                            c.quadraticCurveTo(27, 26, 15, 31.5)
                            c.quadraticCurveTo(3, 26, 3, 16); c.lineTo(3, 7); c.closePath(); c.stroke()
                            c.beginPath(); c.moveTo(10, 16.5); c.lineTo(13.8, 20.3); c.lineTo(20.5, 12.5); c.stroke()
                        }
                    }
                    Column {
                        id: textes
                        anchors.left: bouclier.right; anchors.leftMargin: 12
                        anchors.right: parent.right; anchors.rightMargin: 4
                        spacing: 3
                        Text {
                            width: parent.width
                            text: "Droits d'administrateur"
                            color: fen.encre
                            font.family: "Inter"; font.pixelSize: 16; font.weight: Font.DemiBold
                        }
                        Text {
                            width: parent.width
                            text: agent.message
                            textFormat: Text.PlainText
                            wrapMode: Text.WordWrap
                            maximumLineCount: 5; elide: Text.ElideRight
                            color: fen.encreDouce
                            font.family: "Inter"; font.pixelSize: 13
                        }
                    }
                }

                // ---- quel compte (seulement s'il y a le choix, ou si ce n'est pas le sien) : du texte, pas de bulles
                Item {
                    visible: agent.comptes.length > 1 || agent.autreCompte
                    width: parent.width
                    height: 20
                    Text {
                        id: quelCompte
                        x: 4
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, parent.width - 8 - (changer.visible ? changer.width + 12 : 0))
                        elide: Text.ElideRight
                        textFormat: Text.StyledText
                        text: "Mot de passe de <b>" + String(agent.comptes[agent.compte] || "").replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</b>"
                        color: fen.encreDouce
                        font.family: "Inter"; font.pixelSize: 13
                    }
                    Text {
                        id: changer
                        visible: agent.comptes.length > 1
                        anchors.right: parent.right; anchors.rightMargin: 4
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Changer de compte"
                        color: zoneChanger.containsMouse || activeFocus ? fen.cyanVif : fen.encreDouce
                        font.family: "Inter"; font.pixelSize: 12
                        font.underline: zoneChanger.containsMouse || activeFocus
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: text
                        function suivant() {
                            carte.clear()
                            agent.choisirCompte((agent.compte + 1) % agent.comptes.length)
                            carte.prendreLaMain()
                        }
                        Keys.onReturnPressed: suivant()
                        Keys.onSpacePressed: suivant()
                        MouseArea {
                            id: zoneChanger
                            anchors.fill: parent; anchors.margins: -6
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: changer.suivant()
                        }
                    }
                }

                // ---- la carte du mot de passe
                CarteCle {
                    id: carte
                    width: parent.width
                    rayon: panneau.radius - panneau.marge          // coins concentriques
                    chiffres: agent.chiffres
                    pret: agent.etat === "saisie"
                    verifie: agent.etat === "verification"
                    bienvenue: agent.etat === "accorde"
                    onAccepted: { agent.repondre(text); clear() }
                }

                // ---- ce que dit le système, et la sortie
                Item {
                    width: parent.width
                    height: 30
                    Text {
                        anchors.left: parent.left; anchors.leftMargin: 4
                        anchors.right: annuler.left; anchors.rightMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        text: agent.info !== "" ? agent.info : agent.action
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                        color: agent.erreur ? fen.rubis : (agent.info !== "" ? fen.encreDouce : Qt.rgba(1, 1, 1, 0.32))
                        font.family: "Inter"; font.pixelSize: agent.info !== "" ? 13 : 11
                    }
                    Rectangle {
                        id: annuler
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: texteAnnuler.implicitWidth + 28; height: 30
                        radius: 12
                        color: Qt.rgba(1, 1, 1, zoneAnnuler.pressed ? 0.12 : zoneAnnuler.containsMouse || activeFocus ? 0.08 : 0.045)
                        border.width: activeFocus ? 1 : 0
                        border.color: fen.cyan
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: "Annuler"
                        Keys.onReturnPressed: agent.annuler()
                        Keys.onSpacePressed: agent.annuler()
                        Text {
                            id: texteAnnuler
                            anchors.centerIn: parent
                            text: "Annuler"
                            color: fen.encre
                            font.family: "Inter"; font.pixelSize: 13; font.weight: Font.Medium
                        }
                        MouseArea { id: zoneAnnuler; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: agent.annuler() }
                    }
                }
            }
        }
    }
}
