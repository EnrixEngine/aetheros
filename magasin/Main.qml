// Magasin d'AetherOS. Reçoit l'objet `backend` (voir aetheros_magasin.py).
// Même système de design que les Paramètres (dossier commun/AetherOS) : panneau en verre sur le fond
// d'écran flouté, horizon sous la barre de titre, barre flottante des rayons, un seul accent cyan.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: "Magasin"
    width: 1120
    height: 720
    minimumWidth: 860
    minimumHeight: 560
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
    readonly property color hairline: Theme.hairline
    readonly property color surface: Theme.surface
    function veil(a) { return Theme.veil(a) }
    readonly property string face: Theme.face
    readonly property var d: backend.data[backend.rayon] || ({})
    readonly property bool loading: backend.busy.indexOf(backend.rayon) >= 0

    readonly property string puce: "M7 5h6a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zM8.5 8.5h3v3h-3zM8 2.8V5M12 2.8V5M8 15v2.2M12 15v2.2M2.8 8H5M2.8 12H5M15 8h2.2M15 12h2.2"
    readonly property var rayon: rayons.find(r => r.key === backend.rayon) || rayons[0]
    readonly property var rayons: [
        { key: "lanceurs", groupe: "magasin", title: "Lanceurs de jeux", sub: "Steam, Epic, Battle.net et les autres, prêts en un clic", glyph: "M6.5 7.2h7a3.3 3.3 0 0 1 3.3 3.3v.6a2.900 2.900 0 0 1-5.200 1.800l-.4-.5H8.800l-.4.500A2.900 2.900 0 0 1 3.200 11.100v-.6a3.300 3.300 0 0 1 3.300-3.300zM6.800 9.400v2M5.800 10.400h2M13.200 10.400h.1" },
        { key: "applications", groupe: "magasin", title: "Applications", sub: "Les applications Linux du catalogue Flathub", glyph: "M4.200 4.200h4.600v4.600H4.200zM11.200 4.200h4.600v4.600h-4.600zM4.200 11.200h4.600v4.600H4.200zM11.200 11.200h4.600v4.600h-4.600z" },
        { key: "programmes", groupe: "moi", title: "Mes programmes", sub: "Les programmes Windows installés par double-clic", glyph: "M5 4.2h10a2 2 0 0 1 2 2v7.600a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM3 8.100h14" }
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
        radius: 18
        color: hover.hovered ? win.veil(0.09) : win.surface
        border.width: 1
        border.color: hover.hovered ? Qt.rgba(win.accentInk.r, win.accentInk.g, win.accentInk.b, 0.45) : Theme.glassEdge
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

    // ------------------------------------------------------------------ fond en verre
    Fond { anchors.fill: parent; source: backend.fond }

    // ------------------------------------------------------------------ panneau principal
    Rectangle {
        id: panel
        anchors.fill: parent
        anchors.margins: 14
        radius: 18
        color: Theme.glass
        border.width: 1
        border.color: Theme.glassEdge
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

        // ---- barre de titre : logo, recherche, actualisation
        Item {
            id: topbar
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 60
            RowLayout {
                anchors.left: parent.left
                anchors.leftMargin: 22
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                Shape {
                    implicitWidth: 22; implicitHeight: 22
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath { strokeColor: "transparent"; fillColor: win.ink; PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" } }
                    Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: win.accent }
                }
                Label { text: "Magasin"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft }
            }
            // recherche (applications Linux)
            Rectangle {
                anchors.centerIn: parent
                width: Math.min(420, Math.max(240, panel.width - 420))
                height: 36
                radius: 11
                color: win.veil(recherche.activeFocus ? 0.09 : 0.05)
                border.width: 1
                border.color: recherche.activeFocus ? win.accentInk : win.hairline
                Glyph { x: 10; anchors.verticalCenter: parent.verticalCenter; tint: recherche.activeFocus ? win.accentInk : win.inkFaint; d: "M8.6 3.6a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM12.3 12.3l4 4" }
                TextField {
                    id: recherche
                    anchors.fill: parent
                    anchors.leftMargin: 34
                    anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter
                    background: null
                    color: win.ink
                    font.family: win.face; font.pixelSize: 13
                    selectionColor: win.accent
                    selectedTextColor: "#04181a"
                    placeholderText: "Rechercher une application, un jeu, un lanceur"
                    placeholderTextColor: win.inkFaint
                    Accessible.name: "Rechercher dans le magasin"
                    onAccepted: { backend.open("applications"); backend.search(text) }
                    onTextChanged: if (text === "" && backend.rayon === "applications") backend.search("")
                }
            }
            Item {
                id: refresh
                anchors.right: parent.right
                anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                width: 36; height: 36
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Actualiser"
                Keys.onReturnPressed: backend.refresh(backend.rayon)
                Keys.onSpacePressed: backend.refresh(backend.rayon)
                Rectangle { anchors.fill: parent; radius: 18; color: refreshArea.pressed ? win.veil(0.12) : refreshArea.containsMouse ? win.veil(0.08) : "transparent"; border.width: refresh.activeFocus ? 1 : 0; border.color: win.inkSoft }
                Glyph {
                    anchors.centerIn: parent
                    tint: win.loading ? win.accentInk : refreshArea.containsMouse ? win.ink : win.inkSoft
                    d: "M16.5 10a6.5 6.5 0 0 1-11.6 4M3.5 10a6.5 6.5 0 0 1 11.6-4M15.4 3v3.2h-3.2M4.6 17v-3.2h3.2"
                    RotationAnimation on rotation { running: win.loading; loops: Animation.Infinite; from: 0; to: 360; duration: 900; alwaysRunToEnd: true }
                }
                MouseArea { id: refreshArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.refresh(backend.rayon) }
                ToolTip.visible: refreshArea.containsMouse
                ToolTip.delay: 600
                ToolTip.text: "Actualiser (F5)"
            }
        }

        Horizon {
            id: horizon
            anchors.top: topbar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            vivant: win.visible
        }

        // ---- contenu
        ColumnLayout {
            anchors.top: horizon.bottom
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 28
            anchors.rightMargin: 14
            anchors.topMargin: 8
            anchors.bottomMargin: 2
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Layout.rightMargin: 14
                spacing: 16
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label { text: win.rayon.title; font.pixelSize: 24; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Label { text: win.rayon.sub; color: win.inkSoft; font.pixelSize: 13; Layout.fillWidth: true }
                }
                // ce PC : la compatibilité affichée est calculée pour lui
                Rectangle {
                    visible: backend.rayon === "lanceurs" && !!win.d.pc && !win.d.pc.probleme
                    Layout.alignment: Qt.AlignVCenter
                    implicitWidth: pcRow.implicitWidth + 26
                    implicitHeight: 34
                    radius: 11
                    color: win.veil(0.05)
                    border.width: 1
                    border.color: win.hairline
                    RowLayout {
                        id: pcRow
                        anchors.centerIn: parent
                        spacing: 8
                        Glyph { tint: win.accentInk; d: win.puce }
                        Label { text: win.d.pc ? (win.d.pc.carte || "Carte graphique non identifiée") : ""; color: win.inkSoft; font.pixelSize: 12; Layout.maximumWidth: 320 }
                    }
                }
            }
            RowLayout {
                visible: backend.rayon === "lanceurs" && !!win.d.pc && !!win.d.pc.probleme
                Layout.fillWidth: true
                Layout.rightMargin: 14
                spacing: 8
                Glyph { tint: win.amber; d: win.puce; Layout.alignment: Qt.AlignTop }
                Label {
                    Layout.fillWidth: true
                    text: win.d.pc ? ((win.d.pc.carte || "Carte graphique non identifiée") + " · " + (win.d.pc.probleme || "")) : ""
                    color: win.amber
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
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
                cellHeight: 194
                bottomMargin: 84
                model: backend.rayon === "lanceurs" ? (win.d.fiches || []) : []
                delegate: AppCard {}
            }

            // Applications : sections
            Flickable {
                visible: backend.rayon === "applications"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                contentHeight: sectionsCol.implicitHeight + 84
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
                                cellHeight: 194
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
                bottomMargin: 84
                model: backend.rayon === "programmes" ? (win.d.fiches || []) : []
                Column {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -30
                    visible: liste.count === 0 && !win.loading
                    spacing: 6
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 56; height: 56; radius: 28
                        color: win.veil(0.05)
                        border.width: 1
                        border.color: Theme.glassEdge
                        Glyph { anchors.centerIn: parent; tint: win.accentInk; d: win.rayon.glyph }
                    }
                    Item { width: 1; height: 6 }
                    Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Aucun programme Windows pour l'instant"; font.pixelSize: 15; font.weight: Font.DemiBold }
                    Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Double-cliquez sur un fichier .exe : AetherOS l'installe et le range ici."; color: win.inkSoft; font.pixelSize: 13 }
                }
                delegate: Rectangle {
                    id: prog
                    required property var modelData
                    width: liste.width - 14
                    height: progCol.implicitHeight + 28
                    radius: 18
                    color: win.surface
                    border.width: 1
                    border.color: Theme.glassEdge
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

        // premier chargement : le noyau du logo, au centre du panneau
        Column {
            anchors.centerIn: parent
            visible: win.loading && !win.d.fiches && !win.d.sections
            spacing: 8
            Atome { anchors.horizontalCenter: parent.horizontalCenter; vivant: parent.visible }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Chargement"; color: win.inkSoft; font.pixelSize: 13 }
        }
    }

    // ------------------------------------------------------------------ barre flottante des rayons
    Barre {
        anchors.horizontalCenter: panel.horizontalCenter
        anchors.bottom: panel.bottom
        anchors.bottomMargin: 16
        z: 10
        largeurMax: panel.width - 32
        model: win.rayons
        current: backend.rayon
        onChoisi: (key) => backend.open(key)
    }
}
