import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Formulaire de connexion AetherOS : une carte de verre à deux coins biseautés, bordée d'un liseré
// lumineux, pour tout ce qui demande un identifiant ou un mot de passe (réseau Wi-Fi, compte…).
// Elle s'ouvre au milieu de la fenêtre, qui s'assombrit derrière ; Entrée valide, Échap referme.
//
//   Connexion {
//       id: cle
//       titre: "Rejoindre « Maison »"; detail: "Réseau protégé"
//       action: "Se connecter"
//       onValide: (identifiant, secret) => backend.connectWifiSecret(identifiant, secret)
//   }
//   cle.ouvrir()
Popup {
    id: c
    property string titre: ""
    property string detail: ""
    property string trace: ""                    // tracé SVG (20 × 20) du dessin à gauche du titre
    property bool avecIdentifiant: false         // un premier champ, en clair (nom du réseau, compte)
    property string inviteIdentifiant: "Identifiant"
    property string inviteSecret: "Mot de passe"
    property int minimum: 1                      // longueur à partir de laquelle le bouton s'allume
    property string action: "Se connecter"
    signal valide(string identifiant, string secret)

    readonly property real biseau: 22
    readonly property real rayon: Theme.rayonPanneau
    readonly property bool pret: secret.text.length >= minimum && (!avecIdentifiant || identifiant.text.trim() !== "")

    function ouvrir() {
        identifiant.text = ""; secret.text = ""; montre = false
        open()
    }
    function valider() {
        if (!pret) return
        var i = identifiant.text.trim(), s = secret.text
        secret.text = ""                         // le mot de passe ne reste pas dans la fenêtre
        close()
        valide(i, s)
    }
    property bool montre: false

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(400, (parent ? parent.width : 400) - 48)
    modal: true
    focus: true
    padding: 24
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onOpened: (avecIdentifiant ? identifiant : secret).forceActiveFocus()
    onClosed: secret.text = ""

    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, Theme.dark ? 0.55 : 0.32) }
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.duree; easing.type: Theme.courbeEntree }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: Theme.duree; easing.type: Theme.courbeEntree }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.dureeBreve; easing.type: Theme.courbeSortie } }

    // La carte : coins haut-droit et bas-gauche coupés, les deux autres arrondis. Dessinée une fois
    // (et quand elle change de taille ou de thème), sans forme vectorielle animée.
    background: Canvas {
        id: fond
        readonly property bool sombre: Theme.dark
        onSombreChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        function contour(ctx, e) {
            var w = width - e, h = height - e, b = c.biseau, r = c.rayon
            ctx.beginPath()
            ctx.moveTo(e + r, e)
            ctx.lineTo(w - b, e)
            ctx.lineTo(w, e + b)
            ctx.lineTo(w, h - r)
            ctx.arcTo(w, h, w - r, h, r)
            ctx.lineTo(e + b, h)
            ctx.lineTo(e, h - b)
            ctx.lineTo(e, e + r)
            ctx.arcTo(e, e, e + r, e, r)
            ctx.closePath()
        }
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            // le verre
            contour(ctx, 0.5)
            var verre = ctx.createLinearGradient(0, 0, 0, height)
            if (sombre) { verre.addColorStop(0, "#f2131722"); verre.addColorStop(1, "#f207090d") }
            else { verre.addColorStop(0, "#fbffffff"); verre.addColorStop(1, "#f6f1f5fa") }
            ctx.fillStyle = verre
            ctx.fill()
            // le bord
            ctx.lineWidth = 1
            ctx.strokeStyle = sombre ? "rgba(255,255,255,0.10)" : "rgba(0,0,0,0.10)"
            ctx.stroke()
            // le liseré lumineux : il part du haut, suit le biseau et s'éteint en descendant
            var w = width - 0.5, b = c.biseau
            var lueur = ctx.createLinearGradient(c.rayon, 0, w, b * 3.2)
            lueur.addColorStop(0, "rgba(0,194,255,0)")
            lueur.addColorStop(0.55, sombre ? "rgba(123,239,255,0.95)" : "rgba(0,126,167,0.9)")
            lueur.addColorStop(0.8, "rgba(0,194,255,0.85)")
            lueur.addColorStop(1, "rgba(0,194,255,0)")
            ctx.beginPath()
            ctx.moveTo(c.rayon, 0.5)
            ctx.lineTo(w - b, 0.5)
            ctx.lineTo(w, 0.5 + b)
            ctx.lineTo(w, b * 3.2)
            ctx.lineWidth = 1.5
            ctx.strokeStyle = lueur
            ctx.stroke()
            // son reflet, à l'autre biseau
            var h = height - 0.5
            var reflet = ctx.createLinearGradient(b * 2.6, h, 0, h - b * 2.6)
            reflet.addColorStop(0, "rgba(0,194,255,0)")
            reflet.addColorStop(0.5, "rgba(0,194,255,0.55)")
            reflet.addColorStop(1, "rgba(0,194,255,0)")
            ctx.beginPath()
            ctx.moveTo(b * 2.6, h)
            ctx.lineTo(0.5 + b, h)
            ctx.lineTo(0.5, h - b)
            ctx.lineTo(0.5, h - b * 2.6)
            ctx.strokeStyle = reflet
            ctx.stroke()
        }
    }

    component Saisie: TextField {
        id: s
        Layout.fillWidth: true
        implicitHeight: 40
        leftPadding: 13
        font.family: Theme.face
        font.pixelSize: 14
        color: Theme.ink
        placeholderTextColor: Theme.inkFaint
        selectionColor: Theme.accent
        selectedTextColor: Theme.surAccent
        background: Rectangle {
            radius: Theme.rayonBouton
            color: Theme.veil(0.05)
            border.width: 1
            border.color: s.activeFocus ? Theme.accentInk : Theme.hairline
        }
    }
    component Touche: Button {
        id: t
        property bool principal: false
        implicitHeight: 38
        leftPadding: 18
        rightPadding: 18
        font.family: Theme.face
        font.pixelSize: 13
        font.weight: Font.DemiBold
        scale: down ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        contentItem: Text {
            text: t.text
            font: t.font
            color: t.principal ? Theme.surAccent : Theme.ink
            opacity: t.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: Theme.rayonBouton
            color: t.principal ? (t.down ? Qt.darker(Theme.accent, 1.12) : Theme.accent)
                               : (t.down ? Theme.veil(0.11) : t.hovered ? Theme.veil(0.08) : Theme.veil(0.045))
            opacity: t.enabled ? 1 : 0.5
            border.width: 1
            border.color: t.activeFocus ? Theme.ink : (t.principal ? "transparent" : Theme.hairline)
            Lisere { visible: t.principal && t.enabled; teinte: Theme.accent }
        }
    }

    contentItem: ColumnLayout {
        spacing: 14
        RowLayout {
            Layout.fillWidth: true
            Layout.rightMargin: c.biseau - 8          // le titre ne passe pas sous le coin coupé
            spacing: 12
            Canvas {
                id: dessin
                visible: c.trace !== ""
                Layout.preferredWidth: 26
                Layout.preferredHeight: 26
                readonly property color teinte: Theme.accentInk
                readonly property string trace: c.trace
                onTeinteChanged: requestPaint()
                onTraceChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    if (c.trace === "") return
                    ctx.scale(1.3, 1.3)
                    ctx.lineWidth = 1.6
                    ctx.lineCap = "round"
                    ctx.lineJoin = "round"
                    ctx.strokeStyle = teinte
                    ctx.path = c.trace
                    ctx.stroke()
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: c.titre
                    color: Theme.ink
                    font.family: Theme.face
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: c.detail
                    color: Theme.inkSoft
                    font.family: Theme.face
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                }
            }
        }
        Saisie {
            id: identifiant
            visible: c.avecIdentifiant
            placeholderText: c.inviteIdentifiant
            onAccepted: secret.forceActiveFocus()
        }
        Saisie {
            id: secret
            placeholderText: c.inviteSecret
            echoMode: c.montre ? TextInput.Normal : TextInput.Password
            rightPadding: voir.width + 18
            onAccepted: c.valider()
            // « Afficher » en toutes lettres, dans le champ : pas une icône de plus à deviner
            Text {
                id: voir
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: c.montre ? "Masquer" : "Afficher"
                color: zoneVoir.containsMouse ? Theme.ink : Theme.inkSoft
                font.family: Theme.face
                font.pixelSize: 12
                MouseArea {
                    id: zoneVoir
                    anchors.fill: parent
                    anchors.margins: -8
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { c.montre = !c.montre; secret.forceActiveFocus() }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            Layout.leftMargin: c.biseau - 8
            spacing: 10
            Item { Layout.fillWidth: true }
            Touche { text: "Annuler"; onClicked: c.close() }
            Touche { text: c.action; principal: true; enabled: c.pret; onClicked: c.valider() }
        }
    }
}
