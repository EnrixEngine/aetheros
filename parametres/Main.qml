// Paramètres d'AETHERos.
// Reçoit l'objet `backend` (voir aetheros_parametres.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window

ApplicationWindow {
    id: win
    visible: true
    title: "Paramètres"
    width: 1000
    height: 680
    minimumWidth: 820
    minimumHeight: 520
    color: "#111318"

    readonly property color ink: "#f5f5f7"
    readonly property color inkSoft: "#a1a1a6"
    readonly property color inkFaint: "#6e6e73"
    readonly property color accent: "#3ee0e0"
    readonly property color good: "#4ade9c"
    readonly property color amber: "#f5c56b"
    readonly property color red: "#ff6b6b"
    readonly property color hairline: Qt.rgba(1, 1, 1, 0.09)
    readonly property color surface: Qt.rgba(1, 1, 1, 0.04)
    readonly property string face: "Inter"
    readonly property var d: backend.data
    readonly property bool loading: backend.busy.indexOf(backend.page) >= 0

    readonly property var pages: [
        { key: "systeme", title: "Système", sub: "Votre appareil et la version d'AETHERos",
          glyph: "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 9.2v4.4M10 6.3v.4" },
        { key: "affichage", title: "Affichage", sub: "Définition, fréquence et taille des éléments",
          glyph: "M3 4.5h14v9H3zM7.5 16.5h5M10 13.5v3" },
        { key: "son", title: "Son", sub: "Sortie, micro et volume",
          glyph: "M3.5 8v4h2.8l3.7 3V5L6.3 8zM13 7.5a3.5 3.5 0 0 1 0 5M15 5.5a6.3 6.3 0 0 1 0 9" },
        { key: "reseau", title: "Réseau", sub: "Wi-Fi et connexion par câble",
          glyph: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3" },
        { key: "bluetooth", title: "Bluetooth", sub: "Manettes, casques et autres appareils sans fil",
          glyph: "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7" },
        { key: "apparence", title: "Apparence", sub: "Le fond d'écran du bureau",
          glyph: "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 2.6v14.8M10 6.2h6.2M10 10h7.4M10 13.8h6.2" },
        { key: "windows", title: "Programmes Windows", sub: "Les programmes installés par double-clic",
          glyph: "M3 4.5h14v11H3zM3 8h14M5.4 6.2h.2M7.6 6.2h.2" },
        { key: "maj", title: "Mises à jour", sub: "Version installée et nouvelles versions",
          glyph: "M16.5 10a6.5 6.5 0 0 1-11.6 4M3.5 10a6.5 6.5 0 0 1 11.6-4M15.4 3v3.2h-3.2M4.6 17v-3.2h3.2" }
    ]
    readonly property var current: {
        for (var i = 0; i < pages.length; i++)
            if (pages[i].key === backend.page) return pages[i]
        return pages[0]
    }

    Connections {
        target: backend
        // Sous Wayland, une fenêtre ne peut pas se placer elle-même au premier plan : on la rouvre.
        function onRaiseRequested() { win.hide(); reopen.restart() }
        function onNoticeChanged() { if (backend.notice.text) noticeTimer.restart() }
        function onPageChanged() { scroll.contentY = 0 }
    }
    Timer { id: reopen; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }
    Timer { id: noticeTimer; interval: 5000; onTriggered: backend.clearNotice() }
    Shortcut { sequence: "Ctrl+Tab"; onActivated: step(1) }
    Shortcut { sequence: "Ctrl+Shift+Tab"; onActivated: step(-1) }
    Shortcut { sequence: "F5"; onActivated: backend.refresh(backend.page) }
    function step(n) {
        var i = pages.indexOf(current)
        backend.open(pages[(i + n + pages.length) % pages.length].key)
    }

    // ------------------------------------------------------------------ composants
    component Glyph: Shape {
        property string d: ""
        property color tint: win.ink
        property real weight: 1.5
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

    component Label: Text {
        color: win.ink
        font.family: win.face
        font.pixelSize: 14
        elide: Text.ElideRight
    }

    component Caption: Text {
        color: win.inkFaint
        font.family: win.face
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.6
        font.capitalization: Font.AllUppercase
    }

    component Card: Rectangle {
        default property alias content: cardColumn.data
        Layout.fillWidth: true
        implicitHeight: cardColumn.implicitHeight
        radius: 14
        color: win.surface
        border.width: 1
        border.color: win.hairline
        ColumnLayout {
            id: cardColumn
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 0
        }
    }

    component SettingRow: Item {
        id: row
        property string title: ""
        property string sub: ""
        property string glyph: ""
        property color glyphTint: win.inkSoft
        property bool last: false
        default property alias controls: rowSide.data
        Layout.fillWidth: true
        implicitHeight: Math.max(60, texts.implicitHeight + 24)
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 16
            spacing: 14
            Glyph { visible: row.glyph !== ""; d: row.glyph; tint: row.glyphTint; Layout.alignment: Qt.AlignVCenter }
            ColumnLayout {
                id: texts
                Layout.fillWidth: true
                spacing: 3
                Label { text: row.title; Layout.fillWidth: true }
                Label { visible: text !== ""; text: row.sub; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true }
            }
            RowLayout { id: rowSide; spacing: 10; Layout.alignment: Qt.AlignVCenter }
        }
        Rectangle {
            visible: !row.last
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 18
            height: 1
            color: win.hairline
        }
    }

    component Toggle: Item {
        id: tg
        property bool on: false
        signal toggled(bool value)
        implicitWidth: 44; implicitHeight: 26
        activeFocusOnTab: true
        Keys.onSpacePressed: toggled(!on)
        Keys.onReturnPressed: toggled(!on)
        Rectangle {
            anchors.fill: parent
            radius: 13
            color: tg.on ? win.accent : Qt.rgba(1, 1, 1, 0.12)
            border.width: tg.activeFocus ? 1 : 0
            border.color: win.ink
            Behavior on color { ColorAnimation { duration: 140 } }
            Rectangle {
                width: 20; height: 20; radius: 10
                y: 3
                x: tg.on ? parent.width - width - 3 : 3
                color: tg.on ? "#04181a" : win.ink
                Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: tg.toggled(!tg.on) }
    }

    component Pill: Button {
        id: pill
        property bool primary: false
        property bool danger: false
        implicitHeight: 36
        leftPadding: 16
        rightPadding: 16
        font.family: win.face
        font.pixelSize: 13
        font.weight: Font.DemiBold
        contentItem: Text {
            text: pill.text
            font: pill.font
            color: pill.primary ? "#04181a" : pill.danger ? win.red : win.ink
            opacity: pill.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 10
            color: pill.primary ? (pill.down ? Qt.darker(win.accent, 1.12) : win.accent)
                                : (pill.down ? Qt.rgba(1, 1, 1, 0.11) : pill.hovered ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.045))
            opacity: pill.enabled ? 1 : 0.5
            border.width: 1
            border.color: pill.activeFocus ? win.ink : (pill.primary ? "transparent" : win.hairline)
        }
    }

    component Choice: Item {
        id: ch
        property var model: []
        property int current: 0
        signal picked(int index)
        implicitWidth: 180; implicitHeight: 36
        activeFocusOnTab: true
        Keys.onSpacePressed: pop.open()
        Keys.onReturnPressed: pop.open()
        Rectangle {
            anchors.fill: parent
            radius: 10
            color: chArea.containsMouse || pop.opened ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.045)
            border.width: 1
            border.color: ch.activeFocus ? win.ink : win.hairline
        }
        Label {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: chevron.left
            anchors.leftMargin: 13
            font.pixelSize: 13
            text: ch.model && ch.model[ch.current] ? ch.model[ch.current].label : ""
        }
        Glyph { id: chevron; d: "M6 8l4 4 4-4"; tint: win.inkSoft; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter }
        MouseArea { id: chArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pop.open() }
        Popup {
            id: pop
            y: ch.height + 5
            width: ch.width
            height: Math.min(options.contentHeight + 12, 268)
            padding: 6
            background: Rectangle { radius: 11; color: "#1a1d24"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.13) }
            contentItem: ListView {
                id: options
                clip: true
                model: ch.model
                currentIndex: ch.current
                focus: true
                Keys.onReturnPressed: { pop.close(); ch.picked(currentIndex) }
                delegate: Rectangle {
                    required property int index
                    required property var modelData
                    width: options.width
                    height: 32
                    radius: 7
                    color: optArea.containsMouse || options.currentIndex === index ? Qt.rgba(1, 1, 1, 0.08) : "transparent"
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        font.pixelSize: 13
                        text: modelData.label
                        color: index === ch.current ? win.accent : win.ink
                    }
                    MouseArea { id: optArea; anchors.fill: parent; hoverEnabled: true; onClicked: { pop.close(); ch.picked(index) } }
                }
            }
        }
    }

    component Level: Slider {
        id: lv
        from: 0; to: 100; stepSize: 1
        implicitWidth: 200; implicitHeight: 26
        background: Rectangle {
            x: lv.leftPadding
            y: lv.topPadding + lv.availableHeight / 2 - 2
            width: lv.availableWidth
            height: 4
            radius: 2
            color: Qt.rgba(1, 1, 1, 0.12)
            Rectangle { width: lv.visualPosition * parent.width; height: 4; radius: 2; color: lv.enabled ? win.accent : win.inkFaint }
        }
        handle: Rectangle {
            x: lv.leftPadding + lv.visualPosition * (lv.availableWidth - width)
            y: lv.topPadding + lv.availableHeight / 2 - height / 2
            width: 16; height: 16; radius: 8
            color: win.ink
            border.width: lv.activeFocus ? 2 : 0
            border.color: win.accent
        }
    }

    component Empty: Item {
        property string text: ""
        Layout.fillWidth: true
        implicitHeight: 64
        Label { anchors.centerIn: parent; text: parent.text; color: win.inkSoft; font.pixelSize: 13 }
    }

    // ------------------------------------------------------------------ fond
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 220
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.24, 0.88, 0.88, 0.05) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    // ------------------------------------------------------------------ colonne de gauche
    Rectangle {
        id: side
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        width: 244
        color: Qt.rgba(0, 0, 0, 0.22)
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: win.hairline }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 2

            RowLayout {
                Layout.leftMargin: 8
                Layout.topMargin: 8
                Layout.bottomMargin: 18
                spacing: 10
                Shape {
                    width: 22; height: 22
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: "transparent"; fillColor: win.ink
                        PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" }
                    }
                    Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: win.accent }
                }
                Label { text: "Paramètres"; font.pixelSize: 16; font.weight: Font.DemiBold }
            }

            Repeater {
                model: win.pages
                delegate: Item {
                    id: nav
                    required property var modelData
                    readonly property bool active: backend.page === modelData.key
                    Layout.fillWidth: true
                    implicitHeight: 40
                    activeFocusOnTab: true
                    Keys.onReturnPressed: backend.open(modelData.key)
                    Keys.onSpacePressed: backend.open(modelData.key)
                    Rectangle {
                        anchors.fill: parent
                        radius: 10
                        color: nav.active ? Qt.rgba(1, 1, 1, 0.075) : navArea.containsMouse ? Qt.rgba(1, 1, 1, 0.04) : "transparent"
                        border.width: nav.activeFocus ? 1 : 0
                        border.color: Qt.rgba(1, 1, 1, 0.3)
                    }
                    Rectangle { visible: nav.active; x: 0; y: 11; width: 3; height: 18; radius: 1.5; color: win.accent }
                    Glyph { x: 14; anchors.verticalCenter: parent.verticalCenter; d: nav.modelData.glyph; tint: nav.active ? win.accent : win.inkSoft }
                    Label {
                        x: 46
                        width: parent.width - 54
                        anchors.verticalCenter: parent.verticalCenter
                        text: nav.modelData.title
                        color: nav.active ? win.ink : win.inkSoft
                        font.weight: nav.active ? Font.DemiBold : Font.Normal
                    }
                    MouseArea { id: navArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.open(nav.modelData.key) }
                }
            }

            Item { Layout.fillHeight: true }

            Item {
                id: all
                Layout.fillWidth: true
                implicitHeight: 40
                activeFocusOnTab: true
                Keys.onReturnPressed: backend.openAdvanced("")
                Rectangle { anchors.fill: parent; radius: 10; color: allArea.containsMouse ? Qt.rgba(1, 1, 1, 0.05) : "transparent"; border.width: all.activeFocus ? 1 : 0; border.color: Qt.rgba(1, 1, 1, 0.3) }
                Glyph { x: 14; anchors.verticalCenter: parent.verticalCenter; tint: win.inkFaint; d: "M4 6h7M15 6h1M4 14h1M9 14h7M13 4.2v3.6M7 12.2v3.6" }
                Label { x: 46; anchors.verticalCenter: parent.verticalCenter; text: "Tous les réglages"; color: win.inkSoft; font.pixelSize: 13 }
                MouseArea { id: allArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.openAdvanced("") }
            }
        }
    }

    // ------------------------------------------------------------------ contenu
    Flickable {
        id: scroll
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.left: side.right
        anchors.right: parent.right
        contentWidth: width
        contentHeight: body.implicitHeight + 72
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle { implicitWidth: 5; radius: 2.5; color: Qt.rgba(1, 1, 1, 0.18) }
        }

        ColumnLayout {
            id: body
            x: 40
            y: 34
            width: Math.min(scroll.width - 80, 760)
            spacing: 18

            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 5
                    Label { text: win.current.title; font.pixelSize: 26; font.weight: Font.DemiBold }
                    Label { text: win.current.sub; color: win.inkSoft; Layout.fillWidth: true }
                }
                Pill {
                    visible: backend.advanced[backend.page] !== undefined
                    text: "Réglages avancés"
                    onClicked: backend.openAdvanced(backend.page)
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.topMargin: 6
                sourceComponent: backend.page === "systeme" ? pageSysteme
                               : backend.page === "affichage" ? pageAffichage
                               : backend.page === "son" ? pageSon
                               : backend.page === "reseau" ? pageReseau
                               : backend.page === "bluetooth" ? pageBluetooth
                               : backend.page === "apparence" ? pageApparence
                               : backend.page === "windows" ? pageWindows : pageMaj
            }
        }
    }

    // ------------------------------------------------------------------ message
    Rectangle {
        id: toast
        readonly property bool shown: backend.notice.text !== undefined && backend.notice.text !== ""
        anchors.horizontalCenter: scroll.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: shown ? 24 : -60
        width: toastText.implicitWidth + 44
        height: 42
        radius: 12
        color: "#1c2028"
        border.width: 1
        border.color: backend.notice.level === "bad" ? Qt.rgba(1, 0.42, 0.42, 0.5)
                    : backend.notice.level === "ok" ? Qt.rgba(0.29, 0.87, 0.61, 0.45) : Qt.rgba(1, 1, 1, 0.14)
        opacity: shown ? 1 : 0
        Behavior on anchors.bottomMargin { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Behavior on opacity { NumberAnimation { duration: 160 } }
        Label { id: toastText; anchors.centerIn: parent; text: backend.notice.text || ""; font.pixelSize: 13 }
    }

    // ================================================================== pages
    Component {
        id: pageSysteme
        ColumnLayout {
            spacing: 18
            readonly property var s: win.d.systeme
            Card {
                SettingRow {
                    last: true
                    implicitHeight: 92
                    title: s.name || "AETHERos"
                    sub: "Gratuit, sans compte, sans télémétrie"
                    Pill { text: "Mises à jour"; onClicked: backend.open("maj") }
                }
            }
            Caption { text: "Cet appareil"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: s.rows || []
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.label
                        last: index === (s.rows || []).length - 1
                        Label { text: modelData.value; color: win.inkSoft; font.pixelSize: 13; Layout.maximumWidth: 430; horizontalAlignment: Text.AlignRight }
                    }
                }
            }
            Caption { text: "Stockage"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    last: true
                    implicitHeight: 84
                    title: "Disque principal"
                    sub: s.disk ? s.disk.used + " utilisés sur " + s.disk.total + " · " + s.disk.free + " libres" : ""
                    Rectangle {
                        Layout.preferredWidth: 220
                        height: 6
                        radius: 3
                        color: Qt.rgba(1, 1, 1, 0.1)
                        Rectangle {
                            width: parent.width * Math.min(1, s.disk ? s.disk.ratio : 0)
                            height: 6
                            radius: 3
                            color: s.disk && s.disk.ratio > 0.9 ? win.amber : win.accent
                        }
                    }
                }
            }
        }
    }

    Component {
        id: pageAffichage
        ColumnLayout {
            spacing: 18
            readonly property var outs: win.d.affichage.outputs || []
            property int seconds: 15
            Timer {
                running: backend.displayPending
                interval: 1000
                repeat: true
                onRunningChanged: parent.seconds = 15
                onTriggered: { parent.seconds -= 1; if (parent.seconds <= 0) backend.revertDisplay() }
            }
            Rectangle {
                visible: backend.displayPending
                Layout.fillWidth: true
                implicitHeight: 64
                radius: 14
                color: Qt.rgba(0.24, 0.88, 0.88, 0.09)
                border.width: 1
                border.color: Qt.rgba(0.24, 0.88, 0.88, 0.4)
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 14
                    spacing: 10
                    Label { Layout.fillWidth: true; text: "Conserver cet affichage ? Retour automatique dans " + seconds + " s." }
                    Pill { text: "Rétablir"; onClicked: backend.revertDisplay() }
                    Pill { text: "Conserver"; primary: true; focus: backend.displayPending; onClicked: backend.keepDisplay() }
                }
            }
            Repeater {
                model: outs
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: outs.length > 1 ? "Écran " + modelData.name : "Écran"; Layout.leftMargin: 4 }
                    Card {
                        SettingRow {
                            title: "Définition"
                            sub: "Le nombre de points affichés ; la plus élevée est la plus nette"
                            glyph: "M3 4.5h14v9H3zM7.5 16.5h5M10 13.5v3"
                            Choice {
                                model: modelData.resolutions
                                current: modelData.resolutionIndex
                                onPicked: index => backend.setResolution(modelData.name, modelData.resolutions[index].w, modelData.resolutions[index].h)
                            }
                        }
                        SettingRow {
                            title: "Fréquence"
                            sub: "Une valeur élevée rend les jeux plus fluides"
                            glyph: "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 5.8V10l2.8 1.8"
                            Choice {
                                model: modelData.rates
                                current: modelData.rateIndex
                                onPicked: index => backend.setRate(modelData.name, modelData.rates[index].id)
                            }
                        }
                        SettingRow {
                            last: true
                            title: "Taille des éléments"
                            sub: "Agrandit le texte et les fenêtres sur les écrans très fins"
                            glyph: "M3.5 16.5l4-11 4 11M5 12.8h5M12.5 16.5l2.4-6.4 2.4 6.4M13.4 14.4h3"
                            Choice {
                                model: modelData.scales
                                current: modelData.scaleIndex
                                onPicked: index => backend.setScale(modelData.name, modelData.scales[index].value)
                            }
                        }
                    }
                }
            }
            Card { visible: outs.length === 0; Empty { text: win.loading ? "Lecture des écrans…" : "Aucun écran détecté." } }
        }
    }

    Component {
        id: pageSon
        ColumnLayout {
            spacing: 18
            readonly property var groups: [
                { kind: "sink", title: "Sortie", items: win.d.son.sinks || [], none: "Aucune sortie audio détectée.",
                  glyph: "M3.5 8v4h2.8l3.7 3V5L6.3 8zM13 7.5a3.5 3.5 0 0 1 0 5M15 5.5a6.3 6.3 0 0 1 0 9" },
                { kind: "source", title: "Micro", items: win.d.son.sources || [], none: "Aucun micro détecté.",
                  glyph: "M10 2.8a2.4 2.4 0 0 1 2.4 2.4v4.2a2.4 2.4 0 0 1-4.8 0V5.2A2.4 2.4 0 0 1 10 2.8zM5 9.6a5 5 0 0 0 10 0M10 14.6v2.6" }
            ]
            Repeater {
                model: groups
                delegate: ColumnLayout {
                    id: group
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: group.modelData.title; Layout.leftMargin: 4 }
                    Card {
                        Repeater {
                            model: group.modelData.items
                            delegate: SettingRow {
                                required property var modelData
                                required property int index
                                title: modelData.label
                                sub: modelData.isDefault ? "Utilisé actuellement" : ""
                                glyph: group.modelData.glyph
                                glyphTint: modelData.isDefault ? win.accent : win.inkSoft
                                last: index === group.modelData.items.length - 1
                                Pill {
                                    visible: !modelData.isDefault
                                    text: "Utiliser"
                                    onClicked: backend.setDefaultAudio(group.modelData.kind, modelData.name)
                                }
                                Level {
                                    id: level
                                    value: modelData.volume
                                    enabled: !modelData.mute
                                    onMoved: backend.setVolume(group.modelData.kind, modelData.name, Math.round(value))
                                }
                                Label { text: Math.round(level.value) + " %"; color: win.inkSoft; font.pixelSize: 12; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignRight }
                                Pill {
                                    text: modelData.mute ? "Rétablir" : "Couper"
                                    onClicked: backend.setMute(group.modelData.kind, modelData.name, !modelData.mute)
                                }
                            }
                        }
                        Empty { visible: group.modelData.items.length === 0; text: win.loading ? "Lecture des périphériques…" : group.modelData.none }
                    }
                }
            }
        }
    }

    Component {
        id: pageReseau
        ColumnLayout {
            spacing: 18
            readonly property var r: win.d.reseau
            readonly property var devices: r.devices || []
            readonly property var networks: r.networks || []
            Timer { running: true; interval: 12000; repeat: true; onTriggered: backend.refresh("reseau") }
            Caption { text: "Connexions"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: devices
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.title
                        sub: modelData.sub
                        glyph: modelData.wifi ? "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"
                                              : "M4 3.5h12v7.2H4zM7 10.7v2.6h6v-2.6M10 13.3v3.2M6.5 6v1.6M10 6v1.6M13.5 6v1.6"
                        glyphTint: modelData.connected ? win.accent : win.inkSoft
                        last: index === devices.length - 1 && !r.hasWifi
                        Label { visible: modelData.connected; text: modelData.connection; color: win.inkSoft; font.pixelSize: 12 }
                    }
                }
                SettingRow {
                    visible: r.hasWifi === true
                    last: true
                    title: "Wi-Fi"
                    sub: r.wifiOn ? "Activé" : "Désactivé"
                    Toggle { on: r.wifiOn === true; onToggled: value => backend.setWifi(value) }
                }
                Empty { visible: devices.length === 0; text: win.loading ? "Lecture des connexions…" : "Aucune carte réseau détectée." }
            }
            Caption { visible: r.hasWifi === true && r.wifiOn === true; text: "Réseaux Wi-Fi à portée"; Layout.leftMargin: 4 }
            Card {
                visible: r.hasWifi === true && r.wifiOn === true
                Repeater {
                    model: networks
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.ssid
                        sub: (modelData.active ? "Connecté · " : "") + (modelData.secure ? "Protégé" : "Ouvert") + " · signal " + modelData.signal + " %"
                        glyph: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"
                        glyphTint: modelData.active ? win.accent : win.inkSoft
                        last: index === networks.length - 1
                        Pill { visible: !modelData.active; text: "Se connecter"; onClicked: backend.connectWifi(modelData.ssid) }
                    }
                }
                Empty { visible: networks.length === 0; text: win.loading ? "Recherche des réseaux…" : "Aucun réseau à portée." }
            }
        }
    }

    Component {
        id: pageBluetooth
        ColumnLayout {
            spacing: 18
            readonly property var b: win.d.bluetooth
            readonly property var devices: b.devices || []
            Card {
                SettingRow {
                    last: true
                    title: "Bluetooth"
                    sub: b.present === undefined ? "Recherche de l'adaptateur…"
                       : b.present === false ? "Aucun adaptateur Bluetooth détecté sur cet appareil"
                       : b.on ? "Activé" : "Désactivé"
                    glyph: "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7"
                    glyphTint: b.on ? win.accent : win.inkSoft
                    Toggle { visible: b.present === true; on: b.on === true; onToggled: value => backend.setBluetooth(value) }
                }
            }
            Caption { visible: b.on === true; text: "Appareils enregistrés"; Layout.leftMargin: 4 }
            Card {
                visible: b.on === true
                Repeater {
                    model: devices
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        sub: modelData.connected ? "Connecté" : "Non connecté"
                        glyphTint: modelData.connected ? win.accent : win.inkSoft
                        glyph: "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7"
                        last: index === devices.length - 1
                        Pill {
                            text: modelData.connected ? "Déconnecter" : "Connecter"
                            onClicked: backend.setBluetoothDevice(modelData.mac, !modelData.connected)
                        }
                    }
                }
                Empty { visible: devices.length === 0; text: "Aucun appareil enregistré." }
            }
            Pill {
                visible: b.present === true
                text: "Ajouter un appareil"
                primary: true
                onClicked: backend.openAdvanced("bluetooth")
            }
        }
    }

    Component {
        id: pageApparence
        ColumnLayout {
            spacing: 18
            readonly property var a: win.d.apparence
            RowLayout {
                Layout.fillWidth: true
                Caption { text: "Fond d'écran"; Layout.leftMargin: 4; Layout.fillWidth: true }
                Pill { text: "Choisir une image…"; onClicked: backend.chooseWallpaper() }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 14
                Repeater {
                    model: a.wallpapers || []
                    delegate: Item {
                        id: tile
                        required property var modelData
                        readonly property bool chosen: a.wallpaper === modelData.path
                        width: 176; height: 134
                        activeFocusOnTab: true
                        Keys.onReturnPressed: backend.setWallpaper(modelData.path)
                        Image {
                            id: picture
                            width: 176; height: 104
                            source: tile.modelData.preview
                            sourceSize.width: 352
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            visible: false
                        }
                        Rectangle { id: shape; width: 176; height: 104; radius: 11; visible: false; layer.enabled: true }
                        Rectangle { width: 176; height: 104; radius: 11; color: Qt.rgba(1, 1, 1, 0.05) }
                        MultiEffect { width: 176; height: 104; source: picture; maskEnabled: true; maskSource: shape }
                        Rectangle {
                            width: 176; height: 104; radius: 11
                            color: "transparent"
                            border.width: tile.chosen || tile.activeFocus ? 2 : 1
                            border.color: tile.chosen ? win.accent : tile.activeFocus ? win.ink : win.hairline
                        }
                        Label {
                            y: 112
                            width: 176
                            text: tile.modelData.title
                            font.pixelSize: 12
                            color: tile.chosen ? win.ink : win.inkSoft
                            horizontalAlignment: Text.AlignHCenter
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.setWallpaper(tile.modelData.path) }
                    }
                }
            }
        }
    }

    Component {
        id: pageWindows
        ColumnLayout {
            spacing: 18
            readonly property var items: win.d.windows.items || []
            property string asking: ""
            Card {
                SettingRow {
                    last: true
                    title: "Ouvrir un programme Windows"
                    sub: "Double-cliquez sur un fichier .exe ou .msi : AETHERos prépare ce qu'il faut et le lance"
                    glyph: "M3 4.5h14v11H3zM3 8h14M5.4 6.2h.2M7.6 6.2h.2"
                    glyphTint: win.accent
                }
            }
            Caption { text: "Programmes préparés"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: items
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        sub: asking === modelData.path ? "Le programme et ses données iront dans la corbeille."
                             : modelData.size + (modelData.used ? " · utilisé le " + modelData.used : "")
                        last: index === items.length - 1
                        Pill { visible: asking !== modelData.path; text: "Ouvrir le dossier"; onClicked: backend.openFolder(modelData.path) }
                        Pill { visible: asking !== modelData.path; text: "Retirer"; onClicked: asking = modelData.path }
                        Pill { visible: asking === modelData.path; text: "Annuler"; onClicked: asking = "" }
                        Pill { visible: asking === modelData.path; text: "Mettre à la corbeille"; danger: true; onClicked: { asking = ""; backend.removePrefix(modelData.path) } }
                    }
                }
                Empty { visible: items.length === 0; text: win.loading ? "Lecture des programmes…" : "Aucun programme Windows n'a encore été lancé." }
            }
        }
    }

    Component {
        id: pageMaj
        ColumnLayout {
            spacing: 18
            readonly property var m: win.d.maj
            readonly property var u: backend.update
            readonly property bool running: u.state === "running"
            Card {
                SettingRow {
                    implicitHeight: 92
                    last: !running
                    title: m.restart ? "Une nouvelle version est prête"
                         : u.state === "uptodate" ? "AETHERos est à jour"
                         : running ? "Mise à jour en cours" : "Version installée"
                    sub: m.restart ? "Elle sera active après un redémarrage. Vos fichiers ne sont pas modifiés."
                       : running || u.state === "error" ? u.text
                       : (m.version ? "Version " + m.version + (m.date ? " · du " + m.date : "") : "Lecture de la version…")
                    glyph: m.restart ? "M4 10.6l4 4 8-9"
                         : "M16.5 10a6.5 6.5 0 0 1-11.6 4M3.5 10a6.5 6.5 0 0 1 11.6-4M15.4 3v3.2h-3.2M4.6 17v-3.2h3.2"
                    glyphTint: u.state === "error" ? win.red : m.restart ? win.good : win.accent
                    Pill { visible: !m.restart; enabled: !running; text: "Rechercher"; primary: true; onClicked: backend.startUpdate() }
                    Pill { visible: m.restart === true; text: "Redémarrer"; primary: true; onClicked: backend.restart() }
                }
                Item {
                    visible: running
                    Layout.fillWidth: true
                    implicitHeight: 14
                    Rectangle {
                        x: 18; width: parent.width - 36; height: 2; radius: 1
                        color: Qt.rgba(1, 1, 1, 0.1)
                        clip: true
                        Rectangle {
                            width: parent.width * 0.3; height: 2; radius: 1; color: win.accent
                            NumberAnimation on x { running: true; from: -200; to: 760; duration: 1500; loops: Animation.Infinite }
                        }
                    }
                }
            }
            Caption { text: "Fonctionnement"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Sans risque"
                    sub: "La version précédente est conservée : en cas de souci, elle reste disponible au démarrage"
                    glyph: "M10 2.6l5.8 2.1v4.6c0 3.7-2.4 6.4-5.8 8c-3.4-1.6-5.8-4.3-5.8-8V4.7z"
                }
                SettingRow {
                    last: true
                    title: "Vos fichiers et programmes sont conservés"
                    sub: "Une mise à jour remplace le système, jamais vos documents, vos jeux ni vos réglages"
                    glyph: "M3.5 6a1.5 1.5 0 0 1 1.5-1.5h3.2l1.6 1.8H15A1.5 1.5 0 0 1 16.500 7.8v6.700A1.5 1.5 0 0 1 15 16H5a1.5 1.5 0 0 1-1.500-1.500z"
                }
            }
        }
    }
}
