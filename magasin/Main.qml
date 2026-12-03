// Magasin d'AetherOS. Reçoit l'objet `backend` (voir aetheros_magasin.py).
// Même système de design que les Paramètres et la fenêtre de compatibilité : verre sombre,
// un seul accent cyan, Inter, icônes au trait.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window

ApplicationWindow {
    id: win
    visible: true
    title: "Magasin"
    width: 1120
    height: 720
    minimumWidth: 860
    minimumHeight: 540
    color: dark ? "#111318" : "#f3f4f6"

    readonly property bool dark: backend.dark
    readonly property color ink: dark ? "#f5f5f7" : "#1d1d1f"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#62636a"
    readonly property color inkFaint: dark ? "#6e6e73" : "#93949b"
    readonly property color accent: "#3ee0e0"
    readonly property color accentInk: dark ? "#3ee0e0" : "#0a959b"
    readonly property color good: dark ? "#4ade9c" : "#12925a"
    readonly property color amber: dark ? "#f5c56b" : "#b97800"
    readonly property color red: dark ? "#ff6b6b" : "#d1383f"
    readonly property color hairline: veil(0.07)
    readonly property color surface: dark ? Qt.rgba(1, 1, 1, 0.04) : "#ffffff"
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
    readonly property string face: "Inter"
    readonly property var d: backend.data[backend.rayon] || ({})
    readonly property bool loading: backend.busy.indexOf(backend.rayon) >= 0

    readonly property var rayons: [
        { key: "lanceurs", title: "Lanceurs de jeux", glyph: "M6.5 7.2h7a3.3 3.3 0 0 1 3.3 3.3v.6a2.900 2.900 0 0 1-5.200 1.800l-.4-.5H8.800l-.4.500A2.900 2.900 0 0 1 3.200 11.100v-.6a3.300 3.300 0 0 1 3.300-3.300zM6.800 9.400v2M5.800 10.400h2M13.200 10.400h.1" },
        { key: "applications", title: "Applications", glyph: "M4.200 4.200h4.600v4.600H4.200zM11.200 4.200h4.600v4.600h-4.600zM4.200 11.200h4.600v4.600H4.200zM11.200 11.200h4.600v4.600h-4.600z" },
        { key: "programmes", title: "Mes programmes", glyph: "M5 4.2h10a2 2 0 0 1 2 2v7.600a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM3 8.100h14" }
    ]

    function badgeColor(b) { return b === "natif" ? win.good : b === "compatible" ? win.accentInk : b === "reglages" ? win.amber : win.red }

    Connections {
        target: backend
        function onRaiseRequested() { win.hide(); reopen.restart() }
        function onNoticeChanged() { if (backend.notice.text) noticeTimer.restart() }
    }
    Timer { id: reopen; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }
    Timer { id: noticeTimer; interval: 6000; onTriggered: backend.clearNotice() }
    Shortcut { sequence: "Ctrl+F"; onActivated: { backend.open("applications"); recherche.forceActiveFocus() } }
    Shortcut { sequence: "F5"; onActivated: backend.refresh(backend.rayon) }

    // ------------------------------------------------------------------ composants
    component Glyph: Shape {
        property string d: ""
        property color tint: win.ink
        width: 20; height: 20
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: tint; strokeWidth: 1.5; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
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
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
    }
    component Pill: Button {
        id: pill
        property bool primary: false
        property bool danger: false
        implicitHeight: 32
        leftPadding: 14; rightPadding: 14
        font.family: win.face; font.pixelSize: 13; font.weight: Font.DemiBold
        contentItem: Text {
            text: pill.text; font: pill.font
            color: pill.primary ? "#04181a" : pill.danger ? win.red : win.ink
            opacity: pill.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 10
            color: pill.primary ? (pill.down ? Qt.darker(win.accent, 1.12) : win.accent)
                                : (pill.down ? win.veil(0.11) : pill.hovered ? win.veil(0.08) : win.veil(0.045))
            border.width: 1
            border.color: pill.activeFocus ? win.ink : (pill.primary ? "transparent" : win.hairline)
        }
    }
    component Badge: Rectangle {
        property string kind: ""
        property string label: ""
        implicitWidth: badgeText.implicitWidth + 18
        implicitHeight: 22
        radius: 11
        color: "transparent"
        border.width: 1
        border.color: win.badgeColor(kind)
        Text { id: badgeText; anchors.centerIn: parent; text: parent.label; color: win.badgeColor(parent.kind); font.family: win.face; font.pixelSize: 11; font.weight: Font.DemiBold }
    }
    component Tile: Rectangle {
        // icône de l'application, ou sa première lettre sur un carré dégradé
        property string source: ""
        property string letter: "?"
        implicitWidth: 52; implicitHeight: 52
        radius: 13
        gradient: Gradient {
            GradientStop { position: 0; color: tileImage.status === Image.Ready ? "transparent" : "#2a6f73" }
            GradientStop { position: 1; color: tileImage.status === Image.Ready ? "transparent" : "#16383b" }
        }
        Image { id: tileImage; anchors.fill: parent; anchors.margins: 2; source: parent.source; sourceSize.width: 128; sourceSize.height: 128; fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true }
        Label { anchors.centerIn: parent; visible: tileImage.status !== Image.Ready; text: parent.letter; font.pixelSize: 22; font.weight: Font.DemiBold; color: "#f5f5f7" }
    }

    // Fiche d'une application ou d'un lanceur
    component AppCard: Rectangle {
        id: card
        required property var modelData
        readonly property var prog: backend.progress[modelData.type === "windows" ? modelData.id : (modelData.flatpak || modelData.id)]
        width: grid.cellWidth - 14
        height: grid.cellHeight - 14
        radius: 16
        color: hover.hovered ? win.veil(0.06) : win.surface
        border.width: 1
        border.color: win.hairline
        HoverHandler { id: hover }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10
            RowLayout {
                spacing: 12
                Tile { source: card.modelData.icone || ""; letter: (card.modelData.lettre || card.modelData.nom || "?").charAt(0) }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label { text: card.modelData.nom; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Label { text: card.modelData.resume || ""; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true }
                }
                Badge { kind: card.modelData.badge; label: card.modelData.badgeTexte; Layout.alignment: Qt.AlignTop }
            }
            Text {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: card.modelData.raison || ""
                color: win.inkFaint
                font.family: win.face
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                elide: Text.ElideRight
                maximumLineCount: 3
            }
            RowLayout {
                spacing: 8
                Label { visible: !!card.modelData.methode; text: card.modelData.methode || ""; color: win.inkFaint; font.pixelSize: 11; Layout.fillWidth: true }
                Item { visible: !card.modelData.methode; Layout.fillWidth: true }
                // progression
                ColumnLayout {
                    visible: !!card.prog
                    spacing: 4
                    Layout.preferredWidth: 130
                    Label { text: card.prog ? card.prog.texte : ""; color: win.inkSoft; font.pixelSize: 11 }
                    Rectangle {
                        Layout.fillWidth: true; height: 4; radius: 2; color: win.veil(0.12)
                        Rectangle { width: parent.width * (card.prog ? card.prog.pourcent : 0) / 100; height: 4; radius: 2; color: win.accent }
                    }
                }
                Pill {
                    visible: !card.prog && card.modelData.installe
                    text: "Ouvrir"
                    onClicked: card.modelData.type === "flatpak" && !card.modelData.flatpak ? backend.openFlatpak(card.modelData.id) : backend.openLauncher(card.modelData.id)
                }
                Pill {
                    visible: !card.prog && card.modelData.installe && card.modelData.type === "flatpak" && !card.modelData.flatpak
                    text: "Retirer"
                    danger: true
                    onClicked: backend.removeFlatpak(card.modelData.id)
                }
                Pill {
                    visible: !card.prog && !card.modelData.installe
                    primary: true
                    text: "Installer"
                    onClicked: card.modelData.flatpak !== undefined || card.modelData.type === "windows" ? backend.installLauncher(card.modelData.id) : backend.installFlatpak(card.modelData.id)
                }
            }
        }
    }

    // ------------------------------------------------------------------ colonne de gauche
    Rectangle {
        id: side
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
        width: 236
        color: "transparent"
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 2
            RowLayout {
                Layout.leftMargin: 8; Layout.topMargin: 8; Layout.bottomMargin: 18
                spacing: 10
                Shape {
                    width: 22; height: 22
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath { strokeColor: "transparent"; fillColor: win.ink; PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" } }
                    Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: win.accent }
                }
                Label { text: "Magasin"; font.pixelSize: 16; font.weight: Font.DemiBold }
            }
            Repeater {
                model: win.rayons
                delegate: Item {
                    id: nav
                    required property var modelData
                    readonly property bool active: backend.rayon === modelData.key
                    Layout.fillWidth: true
                    implicitHeight: 40
                    Rectangle { anchors.fill: parent; radius: 10; color: nav.active ? win.veil(0.08) : navArea.containsMouse ? win.veil(0.04) : "transparent" }
                    Glyph { x: 14; anchors.verticalCenter: parent.verticalCenter; d: nav.modelData.glyph; tint: nav.active ? win.accentInk : win.inkSoft }
                    Label { x: 46; width: parent.width - 54; anchors.verticalCenter: parent.verticalCenter; text: nav.modelData.title; color: nav.active ? win.ink : win.inkSoft; font.weight: nav.active ? Font.DemiBold : Font.Normal }
                    MouseArea { id: navArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.open(nav.modelData.key) }
                }
            }
            Item { Layout.fillHeight: true }
            Text {
                Layout.fillWidth: true
                Layout.margins: 8
                text: "Gratuit, sans compte, sans publicité. La compatibilité est calculée pour ce PC."
                color: win.inkFaint; font.family: win.face; font.pixelSize: 11; wrapMode: Text.WordWrap
            }
        }
    }

    // ------------------------------------------------------------------ contenu
    ColumnLayout {
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.left: side.right; anchors.right: parent.right
        anchors.margins: 22
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Label { text: (win.rayons.find(r => r.key === backend.rayon) || {}).title || ""; font.pixelSize: 24; font.weight: Font.DemiBold }
            Item { Layout.fillWidth: true }
            // recherche (applications Linux)
            Rectangle {
                Layout.preferredWidth: 320
                implicitHeight: 38
                radius: 11
                color: win.veil(0.045)
                border.width: 1
                border.color: recherche.activeFocus ? win.accentInk : win.hairline
                Glyph { x: 11; anchors.verticalCenter: parent.verticalCenter; tint: win.inkFaint; d: "M8.6 3.6a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM12.3 12.3l4 4" }
                TextField {
                    id: recherche
                    anchors.fill: parent
                    anchors.leftMargin: 34
                    background: null
                    color: win.ink
                    font.family: win.face; font.pixelSize: 13
                    placeholderText: "Rechercher une application, un jeu, un lanceur"
                    placeholderTextColor: win.inkFaint
                    onAccepted: { backend.open("applications"); backend.search(text) }
                    onTextChanged: if (text === "" && backend.rayon === "applications") backend.search("")
                }
            }
        }

        // message
        Rectangle {
            Layout.fillWidth: true
            visible: backend.notice.text !== ""
            implicitHeight: 40
            radius: 11
            color: Qt.rgba(0, 0, 0, 0)
            border.width: 1
            border.color: backend.notice.level === "bad" ? win.red : backend.notice.level === "ok" ? win.good : win.accentInk
            Label { anchors.verticalCenter: parent.verticalCenter; x: 14; width: parent.width - 28; text: backend.notice.text || ""; font.pixelSize: 13 }
        }

        // ce PC (lanceurs)
        Label {
            visible: backend.rayon === "lanceurs" && !!win.d.pc
            Layout.fillWidth: true
            text: win.d.pc ? ("Ce PC : " + (win.d.pc.carte || "carte graphique non identifiée") + (win.d.pc.probleme ? " · " + win.d.pc.probleme : "")) : ""
            color: win.inkSoft
            font.pixelSize: 12
        }

        Label { visible: win.loading && !win.d.fiches && !win.d.sections; text: "Chargement…"; color: win.inkSoft }
        Label { visible: !!win.d.erreur; text: "Ce rayon n'a pas pu être chargé : " + (win.d.erreur || ""); color: win.red; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        Label {
            visible: backend.rayon === "applications" && win.d.catalogue === false
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: "Le catalogue des applications n'est pas encore sur ce PC : il arrive avec la première connexion à Internet."
            color: win.amber
        }

        // Lanceurs : une grille
        GridView {
            id: grid
            visible: backend.rayon === "lanceurs"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            cellWidth: Math.floor(width / Math.max(1, Math.floor(width / 330)))
            cellHeight: 178
            model: backend.rayon === "lanceurs" ? (win.d.fiches || []) : []
            delegate: AppCard {}
        }

        // Applications : sections
        Flickable {
            visible: backend.rayon === "applications"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentHeight: sectionsCol.implicitHeight
            ColumnLayout {
                id: sectionsCol
                width: parent.width
                spacing: 12
                Repeater {
                    model: backend.rayon === "applications" ? (win.d.sections || []) : []
                    delegate: ColumnLayout {
                        id: section
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 10
                        Caption { text: section.modelData.titre; Layout.topMargin: 8 }
                        Label { visible: section.modelData.fiches.length === 0; text: "Aucun résultat."; color: win.inkSoft }
                        GridView {
                            id: sgrid
                            Layout.fillWidth: true
                            interactive: false
                            cellWidth: Math.floor(width / Math.max(1, Math.floor(width / 330)))
                            cellHeight: 178
                            Layout.preferredHeight: Math.ceil(count / Math.max(1, Math.floor(width / cellWidth))) * cellHeight
                            model: section.modelData.fiches
                            delegate: AppCard { width: sgrid.cellWidth - 14; height: sgrid.cellHeight - 14 }
                        }
                    }
                }
            }
        }

        // Mes programmes : liste
        ListView {
            id: liste
            visible: backend.rayon === "programmes"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 10
            model: backend.rayon === "programmes" ? (win.d.fiches || []) : []
            Label {
                anchors.centerIn: parent
                visible: liste.count === 0 && !win.loading
                text: "Aucun programme Windows installé. Double-cliquez sur un .exe pour en ajouter un."
                color: win.inkSoft
            }
            delegate: Rectangle {
                id: prog
                required property var modelData
                width: liste.width
                height: progCol.implicitHeight + 28
                radius: 16
                color: win.surface
                border.width: 1
                border.color: win.hairline
                ColumnLayout {
                    id: progCol
                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                    anchors.margins: 14
                    spacing: 8
                    RowLayout {
                        spacing: 12
                        Tile { letter: prog.modelData.nom.charAt(0); implicitWidth: 40; implicitHeight: 40; radius: 10 }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Label { text: prog.modelData.nom; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Label {
                                Layout.fillWidth: true
                                text: "Proton : " + prog.modelData.proton + (prog.modelData.reglages ? " · réglages mémorisés : " + prog.modelData.reglages : "")
                                color: win.inkSoft; font.pixelSize: 12
                            }
                        }
                        Repeater {
                            model: prog.modelData.raccourcis.slice(0, 1)
                            delegate: Pill { required property var modelData; primary: true; text: "Lancer"; onClicked: backend.launchShortcut(modelData.fichier) }
                        }
                    }
                    RowLayout {
                        spacing: 8
                        Pill { text: "Réanalyser"; onClicked: backend.reanalyse(prog.modelData.id) }
                        Pill { text: "Réparer"; onClicked: backend.repair(prog.modelData.id) }
                        ComboBox {
                            id: protonChoix
                            implicitHeight: 32
                            implicitWidth: 220
                            model: win.d.protons || []
                            textRole: "label"
                            font.family: win.face; font.pixelSize: 12
                            displayText: "Proton : " + prog.modelData.proton
                            onActivated: index => backend.setProton(prog.modelData.id, (win.d.protons || [])[index].chemin)
                        }
                        Pill { text: "Dossier"; onClicked: backend.openFolder(prog.modelData.id) }
                        Item { Layout.fillWidth: true }
                        Pill { text: "Retirer"; danger: true; onClicked: backend.removeProgram(prog.modelData.id) }
                    }
                }
            }
        }
    }
}
