// Carte du mot de passe AetherOS : une carte de verre avec une clé, le mot de passe et un bouton
// qui dit ce qui se passe (« Autoriser », « Vérification… », « Autorisé »).
//   - mot de passe avec des lettres : un champ classique ;
//   - code à chiffres (chiffres > 0) : une case par chiffre, qui se soulève quand on la remplit,
//     et un lien pour revenir au champ classique (on n'est jamais bloqué si le mot de passe a changé).
// QtQuick seul, couleurs de la charte écrites ici : cette fenêtre ne doit dépendre de rien d'autre.
import QtQuick

FocusScope {
    id: champ

    property int chiffres: 0                 // longueur du code à chiffres ; 0 : champ classique
    property alias text: saisie.text
    property bool showPassword: false
    property bool verifie: false             // la réponse est partie, on attend le verdict
    property bool bienvenue: false           // c'est bon
    property string texteAction: "Autoriser"
    property string texteSucces: "Autorisé"
    property bool pret: true                 // le système attend la réponse
    property bool erreur: false              // mauvais mot de passe (liseré rubis un instant)
    property string invite: "Mot de passe"
    signal accepted()
    function clear() { saisie.text = "" }
    function prendreLaMain() { saisie.forceActiveFocus() }

    readonly property bool code: chiffres >= 4 && chiffres <= 8 && !clavierComplet
    property bool clavierComplet: false
    onChiffresChanged: clavierComplet = false

    readonly property color cyan: "#00C2FF"
    readonly property color cyanVif: "#7BEFFF"
    readonly property color cyanPale: "#E6FCFF"
    readonly property color surCyan: "#001F2E"
    readonly property color rubis: "#FF4757"
    readonly property color pistache: "#8FCF6A"
    readonly property color encre: "#f5f5f7"
    readonly property color encreDouce: "#a1a1a6"
    readonly property color teinte: erreur ? rubis : cyan
    function voile(a) { return Qt.rgba(1, 1, 1, a) }
    function ton(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }

    readonly property real marge: 14
    property real rayon: 18
    readonly property real rayonDedans: Math.max(rayon - marge, rayon / 2)   // coins concentriques
    readonly property int duree: 200

    implicitWidth: 320
    implicitHeight: carte.height
    onErreurChanged: if (erreur) finErreur.restart()
    // le code était déjà complet quand le système s'est mis à écouter : il part
    onPretChanged: if (pret && code && saisie.text.length === chiffres) envoi.restart()
    Timer { id: finErreur; interval: 900; onTriggered: champ.erreur = false }

    Rectangle {
        id: carte
        width: parent.width
        height: contenu.height + 2 * champ.marge
        radius: champ.rayon
        color: Qt.rgba(0.07, 0.08, 0.12, 0.66)
        border.width: 1
        border.color: champ.erreur ? champ.ton(champ.rubis, 0.55) : champ.voile(0.12)
        Behavior on border.color { ColorAnimation { duration: champ.duree } }
        // liseré : le filet de lumière en haut de la carte
        Rectangle {
            x: champ.rayon; y: 0.5; width: parent.width - 2 * x; height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 0.5; color: champ.ton(champ.teinte, 0.8) }
                GradientStop { position: 1; color: "transparent" }
            }
        }

        Column {
            id: contenu
            x: champ.marge; y: champ.marge
            width: parent.width - 2 * champ.marge
            spacing: 10

            // ---- la clé et la saisie
            Item {
                width: parent.width
                height: 46

                // la clé
                Rectangle {
                    id: cle
                    width: 46; height: 46
                    radius: champ.rayonDedans
                    color: champ.ton(champ.teinte, 0.12)
                    border.width: 1
                    border.color: champ.ton(champ.teinte, 0.35)
                    Canvas {
                        id: dessinCle
                        anchors.centerIn: parent
                        width: 22; height: 22
                        property color trait: champ.erreur ? champ.rubis : champ.cyanVif
                        onTraitChanged: requestPaint()
                        onPaint: {
                            var c = getContext("2d"); c.reset()
                            c.strokeStyle = trait; c.lineWidth = 1.7; c.lineCap = "round"; c.lineJoin = "round"
                            c.beginPath(); c.arc(7.5, 14.5, 4.5, 0, 2 * Math.PI); c.stroke()
                            c.beginPath(); c.moveTo(10.7, 11.3); c.lineTo(19, 3)
                            c.moveTo(16, 6); c.lineTo(19, 9)
                            c.moveTo(13.4, 8.6); c.lineTo(15.6, 10.8); c.stroke()
                        }
                    }
                }

                // la vraie saisie : toujours la même, visible (champ) ou cachée (cases)
                Rectangle {
                    id: cadre
                    visible: !champ.code
                    anchors.left: cle.right; anchors.leftMargin: 8
                    anchors.right: parent.right
                    height: 46
                    radius: champ.rayonDedans
                    color: champ.voile(saisie.activeFocus ? 0.085 : 0.055)
                    border.width: 1
                    border.color: champ.erreur ? champ.ton(champ.rubis, 0.7)
                                               : saisie.activeFocus ? champ.ton(champ.cyan, 0.7) : champ.voile(0.1)
                    Behavior on border.color { ColorAnimation { duration: 120 } }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 14
                        visible: saisie.text.length === 0
                        text: champ.invite
                        color: champ.encreDouce
                        font.family: "Inter"; font.pixelSize: 15
                    }
                }
                TextInput {
                    id: saisie
                    focus: true
                    enabled: !champ.verifie && !champ.bienvenue
                    anchors.left: cadre.left; anchors.leftMargin: 14
                    anchors.right: oeil.left; anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    opacity: champ.code ? 0 : 1
                    clip: true
                    color: champ.encre
                    selectionColor: champ.ton(champ.cyan, 0.45)
                    selectedTextColor: champ.encre
                    font.family: "Inter"; font.pixelSize: 15
                    echoMode: champ.showPassword && !champ.code ? TextInput.Normal : TextInput.Password
                    passwordCharacter: "•"
                    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                                      | (champ.code ? Qt.ImhDigitsOnly : Qt.ImhNone)
                    maximumLength: champ.code ? champ.chiffres : 32767
                    validator: champ.code ? chiffresSeuls : null
                    cursorVisible: activeFocus && visible && !champ.code
                    onAccepted: if (text.length > 0 && champ.pret) champ.accepted()
                    onTextChanged: {
                        if (text.length > 0) champ.erreur = false      // on retape : le rouge s'efface
                        if (champ.code && text.length === champ.chiffres) envoi.restart()
                    }
                }
                RegularExpressionValidator { id: chiffresSeuls; regularExpression: /[0-9]*/ }
                // le dernier chiffre se pose, puis le code part tout seul
                Timer { id: envoi; interval: 140; onTriggered: if (champ.code && champ.pret && saisie.text.length === champ.chiffres) champ.accepted() }

                // l'œil : voir le mot de passe (champ classique)
                Item {
                    id: oeil
                    visible: !champ.code
                    width: 40; height: 46
                    anchors.right: parent.right
                    Canvas {
                        anchors.centerIn: parent
                        width: 20; height: 20
                        opacity: zoneOeil.containsMouse ? 1 : 0.6
                        property bool ouvert: champ.showPassword
                        onOuvertChanged: requestPaint()
                        onPaint: {
                            var c = getContext("2d"); c.reset()
                            c.strokeStyle = champ.encre; c.lineWidth = 1.5; c.lineCap = "round"
                            c.beginPath(); c.moveTo(2, 10); c.quadraticCurveTo(10, 2, 18, 10); c.quadraticCurveTo(10, 18, 2, 10); c.stroke()
                            c.beginPath(); c.arc(10, 10, 2.6, 0, 2 * Math.PI); c.stroke()
                            if (!ouvert) { c.beginPath(); c.moveTo(4, 16); c.lineTo(16, 4); c.stroke() }
                        }
                    }
                    MouseArea {
                        id: zoneOeil
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { champ.showPassword = !champ.showPassword; saisie.forceActiveFocus() }
                    }
                }

                // les cases du code à chiffres
                MouseArea {
                    visible: champ.code
                    anchors.left: cle.right; anchors.leftMargin: 8
                    anchors.right: parent.right
                    height: 46
                    onClicked: saisie.forceActiveFocus()
                }
                Row {
                    id: cases
                    visible: champ.code
                    x: cle.width + 8
                    width: parent.width - x
                    height: 46
                    spacing: 6
                    Repeater {
                        model: champ.code ? champ.chiffres : 0
                        delegate: Item {
                            id: caseCode
                            required property int index
                            readonly property bool pleine: index < saisie.text.length
                            readonly property bool courante: index === saisie.text.length && saisie.activeFocus
                            width: (cases.width - (champ.chiffres - 1) * cases.spacing) / champ.chiffres
                            height: 46
                            Rectangle {
                                width: parent.width; height: parent.height
                                // la case remplie se soulève
                                y: caseCode.pleine ? -3 : 0
                                Behavior on y { NumberAnimation { duration: champ.duree; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
                                radius: champ.rayonDedans
                                color: caseCode.pleine ? champ.ton(champ.teinte, 0.16) : champ.voile(0.055)
                                border.width: 1
                                border.color: champ.erreur ? champ.ton(champ.rubis, 0.7)
                                              : caseCode.pleine ? champ.ton(champ.cyan, 0.6)
                                              : caseCode.courante ? champ.ton(champ.cyan, 0.85) : champ.voile(0.1)
                                Behavior on color { ColorAnimation { duration: 120 } }
                                Behavior on border.color { ColorAnimation { duration: 120 } }
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 9; height: 9; radius: 4.5
                                    color: champ.erreur ? champ.rubis : champ.cyanVif
                                    scale: caseCode.pleine ? 1 : 0
                                    Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                                }
                            }
                        }
                    }
                }
            }

            // ---- le bouton, qui dit ce qui se passe
            Rectangle {
                id: bouton
                width: parent.width
                height: 42
                radius: champ.rayonDedans
                readonly property bool pret: champ.pret && saisie.text.length > 0 && !champ.verifie && !champ.bienvenue
                color: champ.bienvenue ? champ.pistache
                     : champ.verifie ? champ.ton(champ.cyan, 0.55)
                     : zoneBouton.pressed ? Qt.darker(champ.cyan, 1.12) : champ.cyan
                opacity: pret || champ.verifie || champ.bienvenue ? 1 : 0.45
                scale: zoneBouton.pressed && pret ? 0.97 : 1
                activeFocusOnTab: true
                Keys.onReturnPressed: if (pret) champ.accepted()
                Keys.onEnterPressed: if (pret) champ.accepted()
                Keys.onSpacePressed: if (pret) champ.accepted()
                Accessible.role: Accessible.Button
                Accessible.name: libelle.text
                Behavior on color { ColorAnimation { duration: champ.duree } }
                Behavior on opacity { NumberAnimation { duration: 120 } }
                Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
                // liseré du bouton principal
                Rectangle {
                    anchors.fill: parent; radius: parent.radius
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.22) }
                        GradientStop { position: 0.55; color: Qt.rgba(1, 1, 1, 0) }
                    }
                }
                Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 2; border.color: champ.cyanPale; visible: bouton.activeFocus }
                Text {
                    id: libelle
                    anchors.centerIn: parent
                    text: champ.bienvenue ? champ.texteSucces : champ.verifie ? "Vérification…" : champ.texteAction
                    color: champ.surCyan
                    font.family: "Inter"; font.pixelSize: 14; font.weight: Font.DemiBold
                }
                MouseArea {
                    id: zoneBouton
                    anchors.fill: parent
                    cursorShape: bouton.pret ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: if (bouton.pret) champ.accepted()
                }
            }

            // ---- code à chiffres : la porte de sortie vers le champ classique
            Text {
                visible: champ.chiffres >= 4 && champ.chiffres <= 8
                anchors.horizontalCenter: parent.horizontalCenter
                text: champ.clavierComplet ? "Utiliser le code à chiffres" : "Utiliser le mot de passe complet"
                color: zoneLien.containsMouse ? champ.cyanVif : champ.encreDouce
                font.family: "Inter"; font.pixelSize: 12
                MouseArea {
                    id: zoneLien
                    anchors.fill: parent; anchors.margins: -6
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { saisie.text = ""; champ.clavierComplet = !champ.clavierComplet; saisie.forceActiveFocus() }
                }
            }
        }
    }
}
