// Fenêtre de compatibilité AetherOS.
// Reçoit l'objet `backend` (voir exedoctor_ui.py).
// Même système de design que les Paramètres et le Magasin (dossier commun/AetherOS).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: "Compatibilité"
    width: 704
    height: Math.min(page.implicitHeight + 96, 840)
    minimumWidth: 624
    minimumHeight: 320
    color: Theme.window

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: Theme.ink
    readonly property color inkSoft: Theme.inkSoft
    readonly property color inkFaint: Theme.inkFaint
    readonly property color accent: Theme.accent
    readonly property color accentInk: Theme.accentInk
    readonly property color good: Theme.good
    readonly property color amber: Theme.amber
    readonly property color red: Theme.red
    readonly property color hairline: Theme.veil(0.09)
    readonly property color surface: Theme.surface
    function veil(a) { return Theme.veil(a) }
    readonly property string face: backend.fontFamily
    readonly property var info: backend.info
    readonly property string level: backend.state === "error" ? "bad" : info.level

    function tone(l) {
        return l === "bad" ? red : l === "warn" ? amber : accentInk
    }
    function stateColor(s) {
        return s === "ok" ? good : s === "todo" || s === "warn" ? amber : s === "bad" ? red : inkSoft
    }
    function stateGlyph(s) {
        if (s === "ok") return "M4 10.6l4 4 8-9"
        if (s === "todo") return "M10 3.2v8.6M6.6 8.6l3.4 3.4 3.4-3.4M4.2 16h11.6"
        if (s === "warn") return "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 6.3v4.6M10 13.5v.4"
        if (s === "bad") return "M5.6 5.6l8.8 8.8M14.4 5.6l-8.8 8.8"
        return "M10 2.6l5.8 2.1v4.6c0 3.7-2.4 6.4-5.8 8c-3.4-1.6-5.8-4.3-5.8-8V4.7z"
    }

    onClosing: function (close) { backend.cancel() }

    // Fond d'écran flouté, puis le panneau en verre qui porte tout le contenu
    Fond { anchors.fill: parent; source: backend.fond }
    // la fenêtre n'a plus la barre de titre du système : on l'attrape par le haut du panneau
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 60 }
    Rectangle {
        id: panel
        // Le panneau de verre est la fenêtre elle-même, bord à bord : pas de bande de fond autour,
        // qui faisait « une fenêtre dans une fenêtre ». Les coins sont arrondis par le système.
        anchors.fill: parent
        color: Theme.glass
        Rectangle {
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 2 * parent.radius
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 0.5; color: win.dark ? Qt.rgba(1, 1, 1, 0.3) : Qt.rgba(1, 1, 1, 0.95) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
        BoutonsFenetre { anchors.top: parent.top; anchors.right: parent.right; anchors.topMargin: 8; anchors.rightMargin: 8; z: 5 }
    }

    component Glyph: Shape {
        property string d: ""
        property color tint: win.ink
        property real weight: 1.6
        width: 20; height: 20
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: tint
            strokeWidth: weight
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: d }
        }
    }

    component ActionButton: Button {
        id: btn
        // réponse au clic : le bouton s'enfonce à peine, et revient avec un léger rebond
        scale: down ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        property bool primary: false
        implicitHeight: 42
        leftPadding: 22
        rightPadding: 22
        font.family: win.face
        font.pixelSize: 14
        font.weight: Font.DemiBold
        contentItem: Text {
            text: btn.text
            font: btn.font
            color: btn.primary ? Theme.surAccent : win.ink
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Item {
            Rectangle {          // lueur du bouton principal
                visible: btn.primary
                anchors.fill: face
                anchors.margins: -1
                radius: Theme.rayonDehors(face.radius, 1)
                color: win.accent
                opacity: btn.hovered ? 0.55 : 0.38
                layer.enabled: btn.primary
                layer.effect: MultiEffect { blurEnabled: true; blur: 1.0; blurMax: 28 }
            }
            Rectangle {
                id: face
                anchors.fill: parent
                radius: 11
                color: btn.primary ? (btn.down ? Qt.darker(win.accent, 1.12) : win.accent)
                                   : (btn.down ? win.veil(0.11) : btn.hovered ? win.veil(0.08) : win.veil(0.045))
                border.width: 1
                border.color: btn.primary ? win.veil(0.35) : win.hairline
            }
            Rectangle {          // anneau de focus clavier
                anchors.fill: parent
                anchors.margins: -4
                radius: Theme.rayonDehors(face.radius, 4)
                color: "transparent"
                border.width: btn.visualFocus && !btn.primary ? 2 : 0
                border.color: Theme.teinte(Theme.accent, 0.6)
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
        anchors.margins: 40
        anchors.topMargin: 52          // sous les commandes de la fenêtre
        spacing: 0

        // --- En-tête : programme et estimation
        RowLayout {
            Layout.fillWidth: true
            spacing: 20
            Rectangle {
                width: 64; height: 64; radius: 17
                border.width: 1
                border.color: win.hairline
                gradient: Gradient {
                    GradientStop { position: 0.0; color: backend.programIcon !== "" ? win.veil(0.07) : Theme.cyan[1] }
                    GradientStop { position: 1.0; color: backend.programIcon !== "" ? win.veil(0.03) : Theme.cyan[0] }
                }
                Image {
                    visible: backend.programIcon !== ""
                    anchors.centerIn: parent
                    width: 44; height: 44
                    sourceSize.width: 88; sourceSize.height: 88
                    fillMode: Image.PreserveAspectFit
                    source: backend.programIcon
                    smooth: true
                }
                Text {
                    visible: backend.programIcon === ""
                    anchors.centerIn: parent
                    text: win.info.name.charAt(0).toUpperCase()
                    color: "#f5f5f7"
                    font.family: win.face
                    font.pixelSize: 28
                    font.weight: Font.Bold
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 5
                Text {
                    text: win.info.name
                    color: win.ink
                    font.family: win.face
                    font.pixelSize: 23
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Text {
                    text: [win.info.file, win.info.size, win.info.kind].filter(function (x) { return x !== "" }).join("  ·  ")
                    color: win.inkSoft
                    font.family: win.face
                    font.pixelSize: 13
                    elide: Text.ElideMiddle
                    Layout.fillWidth: true
                }
            }
            Item {
                width: 80; height: 80
                Atome { anchors.centerIn: parent; scale: 0.82; visible: backend.state === "running"; vivant: visible }
                Shape {
                    anchors.fill: parent
                    visible: backend.state !== "running"
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: win.veil(0.08); strokeWidth: 4; fillColor: "transparent"
                        PathAngleArc { centerX: 40; centerY: 40; radiusX: 36; radiusY: 36; startAngle: 0; sweepAngle: 360 }
                    }
                    ShapePath {
                        strokeColor: win.tone(win.level); strokeWidth: 4; fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc {
                            centerX: 40; centerY: 40; radiusX: 36; radiusY: 36
                            startAngle: -90; sweepAngle: 3.6 * ring.shown
                        }
                    }
                }
                QtObject {
                    id: ring
                    property real shown: 0
                    Component.onCompleted: shown = win.info.score
                    Behavior on shown { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } }
                }
                Row {
                    anchors.centerIn: parent
                    visible: backend.state !== "running"
                    spacing: 2
                    Text {
                        text: Math.round(ring.shown)
                        color: win.ink
                        font.family: win.face
                        font.pixelSize: 21
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: "%"
                        color: win.inkSoft
                        font.family: win.face
                        font.pixelSize: 11
                        anchors.baseline: parent.children[0].baseline
                    }
                }
                HoverHandler { id: ringHover }
                ToolTip.visible: ringHover.hovered && backend.state !== "running"
                ToolTip.delay: 400
                ToolTip.text: "Estimation de compatibilité, calculée à partir des vérifications ci-dessous."
            }
        }

        // --- L'horizon, d'un bord à l'autre du panneau
        Horizon {
            Layout.fillWidth: true
            Layout.topMargin: 18
            Layout.leftMargin: -27
            Layout.rightMargin: -27
            vivant: win.active
        }

        // --- Bandeau de verdict ou d'état
        Rectangle {
            Layout.fillWidth: true
            Layout.topMargin: 8
            implicitHeight: bannerRow.implicitHeight + 28
            radius: 12
            color: Qt.rgba(win.tone(win.level).r, win.tone(win.level).g, win.tone(win.level).b, 0.09)
            border.width: 1
            border.color: Qt.rgba(win.tone(win.level).r, win.tone(win.level).g, win.tone(win.level).b, 0.34)
            RowLayout {
                id: bannerRow
                anchors.fill: parent
                anchors.margins: 14
                anchors.leftMargin: 18
                spacing: 14
                Glyph {
                    tint: win.tone(win.level)
                    d: win.level === "ok" ? "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM6.6 10.3l2.3 2.3 4.5-4.9"
                                          : "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 6.3v4.6M10 13.5v.4"
                    Layout.alignment: Qt.AlignTop
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    Text {
                        text: backend.state === "report" ? win.info.banner : backend.headline
                        color: win.ink
                        font.family: win.face
                        font.pixelSize: 14
                        font.weight: Font.Medium
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    Text {
                        visible: backend.state !== "report" && text !== ""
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

        // --- Avancement pendant la préparation
        Item {
            visible: backend.state === "running"
            Layout.fillWidth: true
            Layout.topMargin: 14
            implicitHeight: 3
            clip: true
            Rectangle { anchors.fill: parent; radius: 2; color: win.veil(0.08) }
            Rectangle {
                id: runner
                width: parent.width * 0.28
                height: parent.height
                radius: 2
                color: win.accent
                SequentialAnimation on x {
                    running: backend.state === "running"
                    loops: Animation.Infinite
                    NumberAnimation { from: -runner.width; to: runner.parent.width; duration: 1500; easing.type: Easing.InOutCubic }
                }
            }
        }

        // --- Vérifications
        ColumnLayout {
            Layout.fillWidth: true
            Layout.topMargin: 10
            spacing: 0
            Repeater {
                model: win.info.rows
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Rectangle {
                        visible: index > 0
                        Layout.fillWidth: true
                        implicitHeight: 1
                        color: win.hairline
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: 15
                        Layout.bottomMargin: 15
                        spacing: 0
                        Text {
                            text: modelData.label
                            color: win.inkSoft
                            font.family: win.face
                            font.pixelSize: 14
                            Layout.preferredWidth: 166
                            Layout.alignment: Qt.AlignVCenter
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                text: modelData.title
                                color: win.ink
                                font.family: win.face
                                font.pixelSize: 14
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Text {
                                text: modelData.sub
                                color: win.inkFaint
                                font.family: win.face
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                        }
                        Glyph {
                            d: win.stateGlyph(modelData.state)
                            tint: win.stateColor(modelData.state)
                            Layout.leftMargin: 16
                            Layout.alignment: Qt.AlignVCenter
                        }
                    }
                }
            }
        }

        // --- Détails techniques
        Rectangle {
            id: detailsBox
            property bool open: false
            visible: open
            Layout.fillWidth: true
            Layout.topMargin: 6
            implicitHeight: Math.min(detailsCol.implicitHeight + 28, 150)
            radius: 12
            color: win.dark ? Qt.rgba(0, 0, 0, 0.28) : Qt.rgba(0, 0, 0, 0.05)
            border.width: 1
            border.color: win.hairline
            clip: true
            Flickable {
                anchors.fill: parent
                anchors.margins: 14
                contentHeight: detailsCol.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                Molette { pas: 72 }
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                ColumnLayout {
                    id: detailsCol
                    width: parent.width - 10
                    spacing: 8
                    Repeater {
                        model: backend.details
                        RowLayout {
                            spacing: 10
                            Layout.fillWidth: true
                            Rectangle {
                                width: 5; height: 5; radius: 3
                                color: modelData.level === "bad" ? win.red : modelData.level === "warn" ? win.amber
                                     : modelData.level === "ok" ? win.good : win.inkFaint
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

        // --- Actions
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 20
            spacing: 12
            Item { Layout.fillWidth: true }
            ActionButton {
                text: detailsBox.open ? "Masquer les détails" : "Détails"
                onClicked: detailsBox.open = !detailsBox.open
            }
            ActionButton {
                visible: backend.state === "report" && backend.hasFixes
                text: "Lancer sans corriger"
                onClicked: backend.launch(false)
            }
            ActionButton {
                visible: backend.state !== "report"
                text: backend.state === "running" ? "Masquer" : "Fermer"
                onClicked: { backend.cancel(); if (backend.state !== "running") win.close() }
            }
            // Après un plantage : journal et pages d'aide (ProtonDB, PCGamingWiki, WineHQ)
            ActionButton {
                visible: backend.state === "error"
                text: "Journal"
                onClicked: backend.openLog()
            }
            Repeater {
                model: backend.state === "error" ? backend.helpLinks.slice(0, 2) : []
                delegate: ActionButton {
                    required property var modelData
                    text: modelData.name
                    onClicked: backend.openUrl(modelData.url)
                }
            }
            ActionButton {
                visible: backend.state === "report" && win.info.sandbox === true
                text: "Bac à sable"
                onClicked: backend.launchSandbox()
                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "Lancer isolé : sans accès à vos fichiers ni à Internet"
            }
            ActionButton {
                visible: (backend.state === "report" || backend.state === "error") && win.info.modeWindows === true
                text: "Mode Windows"
                onClicked: backend.openInWindowsMode()
                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "Ouvrir dans le Windows intégré, dans une fenêtre"
            }
            ActionButton {
                visible: backend.state === "report" && win.info.windows === true
                // deux clics : le premier arme, le second redémarre ; sans second clic, le bouton se désarme seul
                property bool arme: false
                text: arme ? "Confirmer le redémarrage" : "Redémarrer sous Windows"
                primary: arme
                onClicked: { if (arme) { arme = false; backend.restartToWindows() } else arme = true }
                Timer { interval: 6000; running: parent.arme; onTriggered: parent.arme = false }
                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: arme ? "L'appareil redémarre tout de suite : enregistrez votre travail avant"
                                   : "Pour les jeux dont l'anti-triche refuse Linux"
            }
            ActionButton {
                id: go
                visible: backend.state === "report"
                primary: true
                focus: true
                text: backend.hasFixes ? "Corriger et lancer" : (win.info.level === "bad" ? "Lancer quand même" : "Lancer")
                onClicked: backend.launch(backend.hasFixes)
            }
        }
    }

    Shortcut { sequence: "Escape"; onActivated: { backend.cancel(); if (backend.state !== "running") win.close() } }
    Connections {
        target: backend
        function onHideWindow() { win.hide() }
        function onShowWindow() { win.show(); win.raise(); win.requestActivate() }
    }
    Component.onCompleted: go.forceActiveFocus()

    ZoneDepot {
        anchors.fill: parent
        z: 40
        extensions: ["exe", "msi"]
        invite: "Déposez un autre programme Windows"
        refus: "Ce n'est pas un programme Windows (.exe, .msi)"
        bas: 40
        onDepose: (url) => backend.deposer(url)
    }

    // bords et coins qu'on tire pour redimensionner (la fenêtre n'a plus le cadre du système)
    Bords {}
}
