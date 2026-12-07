// Lecteur de musique AetherOS.
// Dans la barre : la pochette du morceau en cours et un bouton pause, rien quand aucune musique ne joue.
// Au clic sur la pochette : une carte en verre avec une rangée de raccourcis, la pochette, le titre,
// l'artiste, précédent / lecture / suivant et une barre de progression en vague cyan.
// Fonctionne avec tout lecteur qui s'annonce au système (MPRIS) : Spotify, Firefox, VLC, Elisa…
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.plasma.private.mpris as Mpris

PlasmoidItem {
    id: root

    readonly property var lecteur: mpris2Model.currentPlayer
    readonly property int etat: lecteur?.playbackStatus ?? 0
    readonly property bool actif: lecteur !== null && lecteur !== undefined && etat > Mpris.PlaybackStatus.Stopped
    readonly property bool joue: etat === Mpris.PlaybackStatus.Playing
    readonly property string titre: lecteur?.track ?? ""
    readonly property string artiste: lecteur?.artist ?? ""
    readonly property string pochette: lecteur?.artUrl ?? ""
    readonly property string source: lecteur?.identity ?? ""
    readonly property double duree: lecteur?.length ?? 0          // microsecondes
    readonly property double position: lecteur?.position ?? 0
    readonly property bool peutAvancer: lecteur?.canSeek ?? false

    // Couleurs AETHER
    readonly property color cyan: "#00c2ff"

    Plasmoid.status: actif ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.PassiveStatus
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    switchWidth: Kirigami.Units.gridUnit * 18
    switchHeight: Kirigami.Units.gridUnit * 8
    toolTipMainText: actif ? titre : "Aucune musique en cours"
    toolTipSubText: actif ? (artiste ? artiste + (source ? " · " + source : "") : source) : ""

    Mpris.Mpris2Model { id: mpris2Model }

    P5Support.DataSource {
        id: lanceur
        engine: "executable"
        connectedSources: []
        onNewData: source => disconnectSource(source)
    }
    function lancer(commande) { lanceur.connectSource(commande) }

    function lectureOuPause() { if (lecteur) { lecteur.PlayPause() } }
    function precedent() { if (lecteur && lecteur.canGoPrevious) { lecteur.Previous() } }
    function suivant() { if (lecteur && lecteur.canGoNext) { lecteur.Next() } }
    function aller(fraction) {
        if (lecteur && peutAvancer && duree > 0) {
            lecteur.position = Math.max(0, Math.min(1, fraction)) * duree
        }
    }
    function temps(us) {
        const s = Math.max(0, Math.floor(us / 1000000))
        const m = Math.floor(s / 60)
        return m + ":" + String(s % 60).padStart(2, "0")
    }

    // La position n'est pas toujours poussée par le lecteur : on la redemande pendant l'écoute.
    Timer {
        interval: 1000
        repeat: true
        running: root.joue && root.expanded
        onTriggered: root.lecteur?.updatePosition()
    }

    // ------------------------------------------------------------------ dans la barre
    compactRepresentation: MouseArea {
        id: compact
        readonly property int cote: height
        Layout.minimumWidth: root.actif ? cote * 2 + 4 : 0
        Layout.maximumWidth: Layout.minimumWidth
        Layout.preferredWidth: Layout.minimumWidth
        // Sans musique, la place est nulle et rien ne doit dépasser sur le voisin (la cloche). Plasma
        // remet lui-même « visible » à vrai sur cet élément : on coupe donc au bord et on éteint le
        // contenu, au lieu de compter sur « visible ».
        clip: true
        opacity: root.actif ? 1 : 0
        enabled: root.actif
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: mouse => {
            if (mouse.button === Qt.MiddleButton) { root.lectureOuPause() }
            else { root.expanded = !root.expanded }
        }
        onWheel: wheel => {
            if (wheel.angleDelta.y > 0) { root.suivant() } else if (wheel.angleDelta.y < 0) { root.precedent() }
        }

        Rectangle {
            anchors.fill: parent
            radius: 8
            color: Kirigami.Theme.textColor
            opacity: compact.pressed ? 0.11 : (compact.containsMouse ? 0.07 : 0)
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }
        Kirigami.ShadowedImage {
            id: miniature
            anchors.left: parent.left
            anchors.leftMargin: Math.round(compact.cote * 0.16)
            anchors.verticalCenter: parent.verticalCenter
            width: Math.round(compact.cote * 0.66)
            height: width
            radius: 6
            source: root.pochette
            fillMode: Image.PreserveAspectCrop
            color: "#12141a"
            Kirigami.Icon {
                anchors.centerIn: parent
                width: parent.width * 0.6
                height: width
                visible: !root.pochette
                source: "audio-x-generic"
            }
        }
        MouseArea {
            id: pause
            anchors.left: miniature.right
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            hoverEnabled: true
            onClicked: root.lectureOuPause()
            Kirigami.Icon {
                anchors.centerIn: parent
                width: Math.round(compact.cote * 0.42)
                height: width
                source: root.joue ? "media-playback-pause" : "media-playback-start"
                opacity: pause.containsMouse ? 1 : 0.85
            }
        }
    }

    // ------------------------------------------------------------------ la carte en verre
    fullRepresentation: Item {
        id: carte
        Layout.preferredWidth: Kirigami.Units.gridUnit * 24
        Layout.preferredHeight: colonne.implicitHeight + Kirigami.Units.largeSpacing * 2
        Layout.minimumWidth: Kirigami.Units.gridUnit * 20
        Layout.minimumHeight: Layout.preferredHeight

        ColumnLayout {
            id: colonne
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing

            // Raccourcis
            RowLayout {
                Layout.fillWidth: true
                spacing: 2
                Repeater {
                    model: [
                        { icone: "media-playback-start", nom: "Lecteur", action: "lecteur", actif: true },
                        { icone: "internet-web-browser", nom: "Navigateur", action: "aetheros-lancer org.mozilla.firefox" },
                        { icone: "folder", nom: "Fichiers", action: "aetheros-lancer aetheros-fichiers" },
                        { icone: "applets-screenshooter", nom: "Capture d'écran", action: "aetheros-lancer org.kde.spectacle" },
                        { icone: "smartphone", nom: "Téléphone", action: "aetheros-lancer org.kde.kdeconnect.app" },
                        { icone: "audio-headphones", nom: "Son", action: "systemsettings kcm_pulseaudio" }
                    ]
                    delegate: MouseArea {
                        id: raccourci
                        required property var modelData
                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium + 10
                        Layout.preferredHeight: Layout.preferredWidth
                        hoverEnabled: true
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.nom
                        onClicked: {
                            if (modelData.action === "lecteur") { root.lecteur?.Raise() }
                            else { root.lancer(modelData.action) }
                            root.expanded = false
                        }
                        Rectangle {
                            anchors.fill: parent
                            radius: 9
                            color: raccourci.modelData.actif ? root.cyan : Kirigami.Theme.textColor
                            opacity: raccourci.modelData.actif ? 0.16 : (raccourci.containsMouse ? 0.08 : 0)
                        }
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: Kirigami.Units.iconSizes.small
                            height: width
                            source: raccourci.modelData.icone
                            color: raccourci.modelData.actif ? root.cyan : Kirigami.Theme.textColor
                            isMask: true
                        }
                        PlasmaCore.ToolTipArea {
                            anchors.fill: parent
                            mainText: raccourci.modelData.nom
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                MouseArea {
                    id: reglages
                    Layout.preferredWidth: Kirigami.Units.iconSizes.medium + 10
                    Layout.preferredHeight: Layout.preferredWidth
                    hoverEnabled: true
                    onClicked: { root.lancer("aetheros-parametres"); root.expanded = false }
                    Rectangle { anchors.fill: parent; radius: 9; color: Kirigami.Theme.textColor; opacity: reglages.containsMouse ? 0.08 : 0 }
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: Kirigami.Units.iconSizes.small
                        height: width
                        source: "systemsettings"
                    }
                }
            }

            // Onglets des lecteurs : seulement quand plusieurs s'annoncent en même temps (de la musique et une
            // vidéo dans le navigateur, par exemple). Le premier, « Auto », suit celui qui joue ; les autres
            // gardent la carte sur un lecteur précis. Une capsule de verre, une pilule cyan qui glisse.
            Item {
                id: sources
                readonly property real marge: 3
                // chaque onglet a la largeur de son nom ; s'ils ne tiennent pas tous, seuls les plus longs sont
                // coupés, à une même largeur « plafond » (un nom court comme « Auto » reste entier)
                property real plafond: 100000
                onWidthChanged: mesurer()
                function mesurer() {
                    var l = []
                    for (var i = 0; i < lecteurs.count; i++) { var o = lecteurs.itemAt(i); if (o) l.push(o.voulu) }
                    l.sort(function (a, b) { return a - b })
                    var reste = width - 2 * marge
                    for (var k = 0; k < l.length; k++) {
                        var part = reste / (l.length - k)
                        if (l[k] > part) { plafond = part; return }
                        reste -= l[k]
                    }
                    plafond = 100000
                }
                Layout.fillWidth: true
                Layout.preferredHeight: 32
                visible: lecteurs.count > 2
                Rectangle {
                    id: capsule
                    anchors.fill: parent
                    radius: height / 2
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.04)
                    border.width: 1
                    border.color: Qt.alpha(Kirigami.Theme.textColor, 0.07)
                }
                Rectangle {
                    id: pilule
                    readonly property Item cible: mpris2Model.currentIndex < lecteurs.count ? lecteurs.itemAt(mpris2Model.currentIndex) : null
                    property bool pret: false          // posée à sa place à l'ouverture, elle ne glisse qu'ensuite
                    Timer { running: sources.visible; interval: 50; onTriggered: pilule.pret = true }
                    visible: cible !== null
                    x: cible ? rang.x + cible.x : 0
                    width: cible ? cible.width : 0
                    y: sources.marge
                    height: sources.height - 2 * sources.marge
                    radius: height / 2
                    color: Qt.alpha(root.cyan, 0.17)
                    border.width: 1
                    border.color: Qt.alpha(root.cyan, 0.45)
                    Behavior on x { enabled: pilule.pret; NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.2 } }
                    Behavior on width { enabled: pilule.pret; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                }
                Row {
                    id: rang
                    x: sources.marge
                    y: sources.marge
                    height: sources.height - 2 * sources.marge
                    Repeater {
                        id: lecteurs
                        model: mpris2Model
                        onItemAdded: sources.mesurer()
                        onItemRemoved: Qt.callLater(sources.mesurer)
                        delegate: MouseArea {
                            id: onglet
                            required property int index
                            required property string identity
                            required property bool isMultiplexer
                            readonly property bool ouvert: index === mpris2Model.currentIndex
                            readonly property real voulu: nom.implicitWidth + 24
                            onVouluChanged: sources.mesurer()
                            width: Math.min(voulu, sources.plafond)
                            height: rang.height
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.PageTab
                            Accessible.name: nom.text
                            onClicked: mpris2Model.currentIndex = index
                            Rectangle {
                                anchors.fill: parent
                                radius: height / 2
                                color: Kirigami.Theme.textColor
                                opacity: !onglet.ouvert && onglet.containsMouse ? 0.06 : 0
                            }
                            Text {
                                id: nom
                                anchors.centerIn: parent
                                width: Math.min(implicitWidth, parent.width - 16)
                                text: onglet.isMultiplexer ? "Auto" : onglet.identity
                                color: onglet.ouvert ? root.cyan : Kirigami.Theme.disabledTextColor
                                font.family: "Inter"
                                font.pixelSize: 13
                                font.weight: onglet.ouvert ? Font.DemiBold : Font.Normal
                                elide: Text.ElideRight
                                Behavior on color { ColorAnimation { duration: 140 } }
                            }
                            PlasmaCore.ToolTipArea {
                                anchors.fill: parent
                                mainText: onglet.isMultiplexer ? "Suivre le lecteur qui joue" : onglet.identity
                            }
                        }
                    }
                }
            }

            // Morceau en cours
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.largeSpacing

                Item {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 5
                    Layout.preferredHeight: Layout.preferredWidth
                    Kirigami.ShadowedImage {
                        anchors.fill: parent
                        radius: 14
                        source: root.pochette
                        fillMode: Image.PreserveAspectCrop
                        color: "#12141a"
                        shadow.size: 18
                        shadow.color: Qt.rgba(0, 0, 0, 0.45)
                        shadow.yOffset: 4
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: parent.width * 0.45
                            height: width
                            visible: !root.pochette
                            source: "audio-x-generic"
                        }
                    }
                    // Pastille cyan : rappelle que c'est de la musique
                    Rectangle {
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.margins: -4
                        width: Kirigami.Units.gridUnit * 1.5
                        height: width
                        radius: 7
                        color: root.cyan
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: parent.width * 0.6
                            height: width
                            source: "media-playback-start"
                            color: "#05080c"
                            isMask: true
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        Layout.fillWidth: true
                        text: root.actif ? (root.titre || root.source) : "Aucune musique en cours"
                        color: Kirigami.Theme.textColor
                        font.family: "Inter"
                        font.pixelSize: 18
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: root.actif ? (root.artiste || root.source) : "Lancez un morceau dans votre lecteur"
                        color: root.actif ? root.cyan : Kirigami.Theme.disabledTextColor
                        font.family: "Inter"
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                }

                RowLayout {
                    spacing: 4
                    enabled: root.actif
                    opacity: enabled ? 1 : 0.4
                    Bouton { icone: "media-skip-backward"; taille: 0.9; onActive: root.precedent(); enabled: root.lecteur?.canGoPrevious ?? false }
                    Bouton { icone: root.joue ? "media-playback-pause" : "media-playback-start"; taille: 1.25; onActive: root.lectureOuPause() }
                    Bouton { icone: "media-skip-forward"; taille: 0.9; onActive: root.suivant(); enabled: root.lecteur?.canGoNext ?? false }
                }
            }

            // Progression en vague
            Vague {
                id: vague
                Layout.fillWidth: true
                Layout.preferredHeight: 22
                visible: root.actif && root.duree > 0
                avance: root.duree > 0 ? Math.min(1, root.position / root.duree) : 0
                anime: root.joue && root.expanded
                couleur: root.cyan
                interactive: root.peutAvancer
                onDemande: fraction => root.aller(fraction)
            }
            RowLayout {
                Layout.fillWidth: true
                visible: vague.visible
                Text {
                    text: root.temps(root.position)
                    color: Kirigami.Theme.disabledTextColor
                    font.family: "Inter"; font.pixelSize: 12; font.features: { "tnum": 1 }
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: "-" + root.temps(root.duree - root.position)
                    color: Kirigami.Theme.disabledTextColor
                    font.family: "Inter"; font.pixelSize: 12; font.features: { "tnum": 1 }
                }
            }
        }
    }

    // ------------------------------------------------------------------ éléments
    component Bouton: MouseArea {
        id: bouton
        property string icone
        property real taille: 1
        signal active()
        implicitWidth: Math.round(Kirigami.Units.iconSizes.medium * taille) + 8
        implicitHeight: implicitWidth
        hoverEnabled: true
        onClicked: active()
        // charte de mouvement : le bouton s'enfonce à peine et revient avec un léger rebond
        scale: pressed ? 0.93 : 1
        Behavior on scale { NumberAnimation { duration: Kirigami.Units.shortDuration; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: Kirigami.Theme.textColor
            opacity: bouton.pressed ? 0.14 : (bouton.containsMouse ? 0.08 : 0)
            Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.round(Kirigami.Units.iconSizes.smallMedium * bouton.taille)
            height: width
            source: bouton.icone
            color: Kirigami.Theme.textColor
            isMask: true
            opacity: bouton.enabled ? 1 : 0.35
        }
    }

    component Vague: Item {
        id: vague
        property real avance: 0           // 0 à 1
        property bool anime: false
        property color couleur: "#00c2ff"
        property bool interactive: false
        property real phase: 0
        signal demande(real fraction)

        NumberAnimation on phase {
            from: 0; to: Math.PI * 2
            duration: 1800
            loops: Animation.Infinite
            running: vague.anime
        }
        onPhaseChanged: dessin.requestPaint()
        onAvanceChanged: dessin.requestPaint()
        onWidthChanged: dessin.requestPaint()

        Canvas {
            id: dessin
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const milieu = height / 2
                const x = Math.max(0, Math.min(width, vague.avance * width))
                // partie restante : trait fin et discret
                ctx.strokeStyle = Qt.rgba(1, 1, 1, 0.18)
                ctx.lineWidth = 2
                ctx.lineCap = "round"
                ctx.beginPath()
                ctx.moveTo(x + 6, milieu)
                ctx.lineTo(width - 1, milieu)
                ctx.stroke()
                // partie écoutée : vague cyan
                ctx.strokeStyle = vague.couleur
                ctx.lineWidth = 2.5
                ctx.beginPath()
                const amplitude = 3.5
                const longueur = 14
                for (let i = 0; i <= x; i += 1) {
                    const y = milieu + amplitude * Math.sin(i / longueur * Math.PI * 2 - vague.phase)
                    if (i === 0) { ctx.moveTo(i, y) } else { ctx.lineTo(i, y) }
                }
                ctx.stroke()
                // curseur
                ctx.fillStyle = "#f5f5f7"
                ctx.beginPath()
                ctx.roundedRect(x - 2, milieu - 8, 4, 16, 2, 2)
                ctx.fill()
            }
        }
        MouseArea {
            anchors.fill: parent
            enabled: vague.interactive
            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: mouse => vague.demande(mouse.x / width)
            onPositionChanged: mouse => { if (pressed) { vague.demande(mouse.x / width) } }
        }
    }
}
