// Installateur d'AetherOS.
// Reçoit l'objet `backend` (voir aetheros_installateur.py).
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
    title: "Installer AetherOS"
    width: 1040
    height: 700
    minimumWidth: 760
    minimumHeight: 520
    // Petit écran : la fenêtre prend toute la place, pour que les boutons du bas restent visibles
    Component.onCompleted: if (Screen.desktopAvailableWidth < 1200 || Screen.desktopAvailableHeight < 800) showMaximized()
    color: Theme.window

    // Même système de design que les Paramètres et le Magasin (dossier commun/AetherOS). L'installateur prend
    // tout de suite le thème choisi à l'étape « Apparence » (sombre au départ).
    Binding { target: Theme; property: "dark"; value: backend.choix.theme !== "clair" }
    readonly property color ink: Theme.ink
    readonly property color inkSoft: Theme.inkSoft
    readonly property color inkFaint: Theme.inkFaint
    readonly property color accent: Theme.accent
    readonly property color good: Theme.good
    readonly property color amber: Theme.amber
    readonly property color red: Theme.red
    readonly property color hairline: Theme.hairline
    readonly property color surface: Theme.surface
    readonly property color popup: Theme.popup
    function veil(a) { return Theme.veil(a) }
    readonly property string face: Theme.face

    readonly property var c: backend.choix
    readonly property var mig: backend.migration
    readonly property bool avecWindows: mig.dossiers !== undefined
    readonly property var disque: {
        for (var i = 0; i < backend.disques.length; i++)
            if (backend.disques[i].path === c.disque) return backend.disques[i]
        return null
    }
    readonly property var etapes: {
        var l = [{ key: "bienvenue", title: "Bienvenue" }]
        if (avecWindows) l.push({ key: "windows", title: "Reprise de Windows" })
        l.push({ key: "disque", title: "Disque" }, { key: "compte", title: "Votre compte" },
               { key: "apparence", title: "Apparence" },
               { key: "resume", title: "Récapitulatif" }, { key: "installation", title: "Installation" })
        return l
    }
    function indexEtape(k) {
        if (k === "fin" || k === "erreur") k = "installation"
        for (var i = 0; i < etapes.length; i++) if (etapes[i].key === k) return i
        return 0
    }
    function suivant() { backend.aller(etapes[Math.min(indexEtape(backend.page) + 1, etapes.length - 1)].key) }
    function precedent() { backend.aller(etapes[Math.max(indexEtape(backend.page) - 1, 0)].key) }

    onClosing: function(close) { if (backend.page === "installation") close.accepted = false }
    Connections {
        target: backend
        function onRaiseRequested() { win.hide(); reopen.restart() }
    }
    Timer { id: reopen; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }

    // ------------------------------------------------------------------ composants
    component Glyph: Shape {
        property string d: ""
        property color tint: win.ink
        property real weight: 1.6
        implicitWidth: 20; implicitHeight: 20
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
        wrapMode: Text.Wrap
    }

    component Titre: Label {
        font.pixelSize: 28
        font.weight: Font.Bold
        Layout.fillWidth: true
    }

    component Sous: Label {
        color: win.inkSoft
        font.pixelSize: 15
        lineHeight: 1.25
        Layout.fillWidth: true
    }

    component Caption: Text {
        color: win.inkFaint
        font.family: win.face
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
        Layout.topMargin: 8
    }

    component Card: Rectangle {
        default property alias content: cardColumn.data
        Layout.fillWidth: true
        implicitHeight: cardColumn.implicitHeight
        radius: Theme.rayonFiche
        color: win.surface
        border.width: 1
        border.color: win.veil(0.045)
        ColumnLayout {
            id: cardColumn
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 0
        }
        Apparition {}
    }

    component Row: Item {
        id: row
        property string title: ""
        property string sub: ""
        property bool last: false
        default property alias controls: rowSide.data
        Layout.fillWidth: true
        implicitHeight: Math.max(60, texts.implicitHeight + 26, rowSide.implicitHeight + 20)
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 16
            spacing: 14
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
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            height: 1
            color: win.veil(0.06)
        }
    }

    component Toggle: Item {
        id: tg
        property bool on: false
        signal toggled(bool value)
        implicitWidth: 44; implicitHeight: 26
        activeFocusOnTab: true
        Keys.onSpacePressed: toggled(!on)
        Rectangle {
            anchors.fill: parent
            radius: 13
            color: tg.on ? win.accent : win.veil(0.16)
            border.width: tg.activeFocus ? 1 : 0
            border.color: win.ink
            Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
            Lisere { force: tg.on ? 1 : 0; halo: tg.on; teinte: win.accent; Behavior on force { NumberAnimation { duration: Theme.dureeBreve } } }
            Rectangle {
                implicitWidth: 20; implicitHeight: 20; radius: 10
                y: 3
                x: tg.on ? parent.width - width - 3 : 3
                color: tg.on ? Theme.surAccent : win.ink
                Behavior on x { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
            }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: tg.toggled(!tg.on) }
    }

    component Check: Item {
        id: ck
        property bool on: false
        signal toggled()
        implicitWidth: 22; implicitHeight: 22
        activeFocusOnTab: true
        Keys.onSpacePressed: toggled()
        Rectangle {
            anchors.fill: parent
            radius: 6
            color: ck.on ? win.accent : "transparent"
            border.width: ck.on ? 0 : 1.5
            border.color: ck.activeFocus ? win.ink : win.veil(0.3)
        }
        Glyph { visible: ck.on; anchors.centerIn: parent; width: 14; height: 14; d: "M2.5 7.5l3 3 6-7"; tint: Theme.surAccent; weight: 2 }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: ck.toggled() }
    }

    component Pill: Button {
        id: pill
        // réponse au clic : le bouton s'enfonce à peine, et revient avec un léger rebond
        scale: down ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        property bool primary: false
        property bool danger: false
        property real rayon: 12             // rayon propre ; à régler d'après le contenant près d'un coin
        implicitHeight: 40
        leftPadding: 20
        rightPadding: 20
        font.family: win.face
        font.pixelSize: 14
        font.weight: Font.DemiBold
        contentItem: Text {
            text: pill.text
            font: pill.font
            color: pill.primary ? (pill.danger ? "#2a0606" : Theme.surAccent) : pill.danger ? win.red : win.ink
            opacity: pill.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: pill.rayon
            readonly property color base: pill.danger ? win.red : win.accent
            color: pill.primary ? (pill.down ? Qt.darker(base, 1.12) : base)
                                : (pill.down ? win.veil(0.11) : pill.hovered ? win.veil(0.08) : win.veil(0.045))
            opacity: pill.enabled ? 1 : 0.4
            border.width: 1
            border.color: pill.activeFocus ? win.ink : (pill.primary ? "transparent" : win.hairline)
            Lisere { visible: pill.primary && pill.enabled; teinte: parent.base }
        }
    }

    component Lien: Text {
        id: lien
        signal clicked()
        color: lienArea.containsMouse ? win.ink : Theme.accentInk
        font.family: win.face
        font.pixelSize: 13
        font.underline: lienArea.containsMouse
        MouseArea { id: lienArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: lien.clicked() }
    }

    component Champ: TextField {
        id: champ
        implicitWidth: 300
        implicitHeight: 40
        leftPadding: 13
        font.family: win.face
        font.pixelSize: 14
        color: win.ink
        placeholderTextColor: win.inkFaint
        selectionColor: win.accent
        selectedTextColor: Theme.surAccent
        background: Rectangle {
            radius: Theme.rayonDedans(Theme.rayonFiche, 16)     // champ posé dans une carte
            color: win.veil(0.05)
            border.width: 1
            border.color: champ.activeFocus ? win.accent : win.hairline
        }
    }

    component Choice: Item {
        id: ch
        property var model: []
        property string value: ""
        signal picked(string code)
        readonly property int current: {
            for (var i = 0; i < model.length; i++) if (model[i].code === value) return i
            return -1
        }
        implicitWidth: 300; implicitHeight: 40
        activeFocusOnTab: true
        Keys.onSpacePressed: pop.open()
        Keys.onReturnPressed: pop.open()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonDedans(Theme.rayonFiche, 16)
            color: chArea.containsMouse || pop.opened ? win.veil(0.08) : win.veil(0.045)
            border.width: 1
            border.color: ch.activeFocus ? win.ink : win.hairline
        }
        Label {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: chevron.left
            anchors.leftMargin: 13
            elide: Text.ElideRight
            wrapMode: Text.NoWrap
            text: ch.current >= 0 ? ch.model[ch.current].label : ch.value
        }
        Glyph { id: chevron; d: "M6 8l4 4 4-4"; tint: win.inkSoft; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter }
        MouseArea { id: chArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pop.opened ? pop.close() : pop.open() }
        Popup {
            id: pop
            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent      // un clic sur le bandeau la referme, sans la rouvrir
            y: ch.height + 5
            width: ch.width
            height: Math.min(options.contentHeight + 12, 300)
            padding: 6
            onOpened: options.positionViewAtIndex(Math.max(ch.current, 0), ListView.Center)
            readonly property real rayon: 11
            background: Rectangle { radius: pop.rayon; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
            contentItem: ListView {
                id: options
                clip: true
                model: ch.model
                currentIndex: ch.current
                focus: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                Keys.onReturnPressed: { pop.close(); ch.picked(ch.model[currentIndex].code) }
                delegate: Rectangle {
                    required property int index
                    required property var modelData
                    width: options.width - 8
                    height: 34
                    radius: Theme.rayonDedans(pop.rayon, pop.padding)
                    color: optArea.containsMouse || options.currentIndex === index ? win.veil(0.08) : "transparent"
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        wrapMode: Text.NoWrap
                        text: modelData.label
                        color: index === ch.current ? Theme.accentInk : win.ink
                    }
                    MouseArea { id: optArea; anchors.fill: parent; hoverEnabled: true; onClicked: { pop.close(); ch.picked(modelData.code) } }
                }
            }
        }
    }

    // Grande carte à choisir (disque, façon d'installer)
    component Option: Rectangle {
        id: opt
        property string title: ""
        property string sub: ""
        property string note: ""
        property string glyph: ""
        property bool selected: false
        property bool danger: false
        signal clicked()
        Layout.fillWidth: true
        implicitHeight: optCol.implicitHeight + 32
        radius: Theme.rayonFiche
        color: selected ? (danger ? Theme.teinte(Theme.red, 0.07) : Theme.teinte(Theme.accent, 0.08)) : optArea.containsMouse && enabled ? win.veil(0.06) : win.surface
        border.width: selected ? 1.5 : 1
        border.color: selected ? (danger ? win.red : win.accent) : win.hairline
        opacity: enabled ? 1 : 0.55
        activeFocusOnTab: enabled
        Keys.onSpacePressed: clicked()
        Apparition {}
        RowLayout {
            anchors.fill: parent
            anchors.margins: 16
            anchors.leftMargin: 18
            spacing: 16
            Rectangle {
                Layout.alignment: Qt.AlignTop
                implicitWidth: 40; implicitHeight: 40; radius: Theme.rayonDedans(opt.radius, 16)
                color: opt.selected ? (opt.danger ? Theme.teinte(Theme.red, 0.16) : Theme.teinte(Theme.accent, 0.16)) : win.veil(0.06)
                Glyph { anchors.centerIn: parent; d: opt.glyph; tint: opt.selected ? (opt.danger ? win.red : win.accent) : win.inkSoft }
            }
            ColumnLayout {
                id: optCol
                Layout.fillWidth: true
                spacing: 4
                Label { text: opt.title; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Label { visible: text !== ""; text: opt.sub; color: win.inkSoft; font.pixelSize: 13; Layout.fillWidth: true }
                Label { visible: text !== ""; text: opt.note; color: opt.danger ? win.red : win.amber; font.pixelSize: 12; Layout.fillWidth: true }
            }
            Rectangle {
                Layout.alignment: Qt.AlignTop
                implicitWidth: 20; implicitHeight: 20; radius: 10
                color: "transparent"
                border.width: opt.selected ? 6 : 1.5
                border.color: opt.selected ? (opt.danger ? win.red : win.accent) : win.veil(0.3)
            }
        }
        MouseArea { id: optArea; anchors.fill: parent; hoverEnabled: true; enabled: opt.enabled; cursorShape: Qt.PointingHandCursor; onClicked: opt.clicked() }
    }

    // ------------------------------------------------------------------ fond en verre
    Fond { anchors.fill: parent; source: backend.fonds[c.theme] || "" }

    // ------------------------------------------------------------------ panneau principal
    Rectangle {
        id: panel
        anchors.fill: parent
        anchors.margins: 14
        radius: Theme.rayonPanneau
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
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.3) }
                GradientStop { position: 1; color: "transparent" }
            }
        }

        // ---- barre de titre
        Item {
            id: topbar
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 56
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
                Label { text: "Installer AetherOS"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft }
                Label { visible: backend.modeEssai; text: "·  démonstration"; font.pixelSize: 13; color: win.inkFaint }
            }
            Lien {
                id: avance
                visible: backend.page !== "installation" && backend.page !== "fin"
                anchors.right: parent.right
                anchors.rightMargin: 24
                anchors.verticalCenter: parent.verticalCenter
                text: "Options avancées (Anaconda)"
                onClicked: backend.avance()
                HoverHandler { id: avanceSurvol }
                ToolTip.visible: avanceSurvol.hovered
                ToolTip.delay: 400
                ToolTip.text: "Partitions manuelles, plusieurs disques, réduction de Windows…"
            }
        }

        // ---- l'horizon : les étapes sont posées dessus, la bille de lumière avance de l'une à l'autre
        Horizon {
            id: horizon
            anchors.top: topbar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            vivant: win.visible
        }
        Item {
            id: chemin
            anchors.top: horizon.top
            anchors.left: horizon.left
            anchors.right: horizon.right
            height: 50
            readonly property int ici: win.indexEtape(backend.page)
            readonly property bool fini: backend.page === "fin"
            function part(i) { return (i + 1) / (win.etapes.length + 1) }
            function haut(t) { return horizon.bow * (1 - 2 * t) * (1 - 2 * t) + 1 }     // l'arc de l'horizon
            Repeater {
                model: win.etapes
                delegate: Item {
                    id: etape
                    required property int index
                    required property var modelData
                    readonly property bool fait: index < chemin.ici || chemin.fini
                    readonly property bool courant: index === chemin.ici && !chemin.fini
                    x: chemin.width * chemin.part(index)
                    y: chemin.haut(chemin.part(index))
                    Rectangle {
                        x: -3.5; y: -3.5; width: 7; height: 7; radius: 3.5
                        color: etape.fait ? win.accent : Theme.window
                        border.width: etape.fait ? 0 : 1.2
                        border.color: win.veil(0.34)
                    }
                    Label {
                        y: 13
                        x: -width / 2
                        text: etape.modelData.title
                        font.pixelSize: 12
                        font.weight: etape.courant ? Font.DemiBold : Font.Normal
                        color: etape.courant ? win.ink : etape.fait ? win.inkSoft : win.inkFaint
                    }
                }
            }
            Item {
                id: bille
                visible: !chemin.fini
                property real t: chemin.part(chemin.ici)
                Behavior on t { NumberAnimation { duration: Theme.dureeLongue; easing.type: Theme.courbeDeplacement } }
                x: chemin.width * t
                y: chemin.haut(t)
                Shape {
                    x: -16; y: -16; width: 32; height: 32
                    ShapePath {
                        strokeColor: "transparent"
                        fillGradient: RadialGradient {
                            centerX: 16; centerY: 16; focalX: 16; focalY: 16
                            centerRadius: 16
                            GradientStop { position: 0; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.55) }
                            GradientStop { position: 0.4; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.14) }
                            GradientStop { position: 1; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0) }
                        }
                        PathAngleArc { centerX: 16; centerY: 16; radiusX: 16; radiusY: 16; startAngle: 0; sweepAngle: 360 }
                    }
                }
                Rectangle { x: -4.5; y: -4.5; width: 9; height: 9; radius: 4.5; color: Theme.accentPale }
            }
        }

        // ---- contenu de l'étape
        ScrollView {
            id: scroll
            anchors.top: chemin.bottom
            anchors.bottom: actions.visible ? actions.top : parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 2
            anchors.rightMargin: 2
            anchors.bottomMargin: actions.visible ? 0 : 14
            contentWidth: availableWidth
            clip: true
            Loader {
                width: Math.min(scroll.availableWidth, 880)
                x: (scroll.availableWidth - width) / 2
                sourceComponent: {
                    switch (backend.page) {
                    case "windows": return pageWindows
                    case "disque": return pageDisque
                    case "compte": return pageCompte
                    case "apparence": return pageApparence
                    case "resume": return pageResume
                    case "installation": return pageInstallation
                    case "fin": return pageFin
                    case "erreur": return pageErreur
                    default: return pageBienvenue
                    }
                }
            }
        }

        // ---- boutons du bas
        Item {
            id: actions
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            height: 72
            visible: backend.page !== "installation"
            Rectangle { anchors.top: parent.top; x: 18; width: parent.width - 36; height: 1; color: win.hairline }
            RowLayout {
                anchors.verticalCenter: parent.verticalCenter
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width, 880) - 80
                spacing: 12
                Label {
                    id: manque
                    Layout.fillWidth: true
                    color: win.amber
                    font.pixelSize: 13
                    text: backend.page === "disque" ? backend.verification.disque
                        : backend.page === "compte" ? backend.verification.compte : ""
                }
                Pill {
                    visible: backend.page === "bienvenue"
                    text: "Essayer d'abord"
                    onClicked: backend.quitter()
                }
                Pill {
                    visible: ["windows", "disque", "compte", "apparence", "resume"].indexOf(backend.page) >= 0
                    text: "Retour"
                    onClicked: win.precedent()
                }
                Pill {
                    visible: ["bienvenue", "windows", "disque", "compte", "apparence"].indexOf(backend.page) >= 0
                    primary: true
                    text: "Continuer"
                    enabled: manque.text === ""
                    onClicked: win.suivant()
                }
                Pill {
                    visible: backend.page === "resume"
                    primary: true
                    danger: c.mode === "effacer"
                    enabled: backend.reseau && backend.verification.disque === "" && backend.verification.compte === ""
                    text: c.mode === "effacer" ? "Effacer et installer" : "Installer"
                    onClicked: backend.installer()
                }
                Pill {
                    visible: backend.page === "erreur"
                    text: "Voir le journal"
                    onClicked: backend.ouvrirJournal()
                }
                Pill {
                    visible: backend.page === "erreur"
                    primary: true
                    text: "Réessayer"
                    onClicked: backend.aller("disque")
                }
                Pill {
                    visible: backend.page === "fin"
                    primary: true
                    text: "Redémarrer"
                    onClicked: backend.redemarrer()
                }
            }
        }
    }

    // ------------------------------------------------------------------ pages
    Component {
        id: pageBienvenue
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Bienvenue dans AetherOS" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "Quelques questions, puis AetherOS s'installe automatiquement. Comptez une vingtaine de minutes, selon la connexion à Internet. Rien n'est modifié sur votre PC avant la dernière étape."
            }
            ColumnLayout {
                Layout.margins: 40
                Layout.topMargin: 10
                spacing: 10
                Caption { text: "Langue et région" }
                Card {
                    Row {
                        title: "Langue"
                        sub: "Celle des menus et des applications"
                        Choice { model: backend.langues; value: c.langue; onPicked: (code) => backend.regler("langue", code) }
                    }
                    Row {
                        title: "Clavier"
                        sub: "La disposition des touches"
                        Choice { model: backend.claviers; value: c.clavier; onPicked: (code) => backend.regler("clavier", code) }
                    }
                    Row {
                        title: "Fuseau horaire"
                        sub: "Pour l'heure de l'horloge"
                        last: true
                        Choice { model: backend.fuseaux; value: c.fuseau; onPicked: (code) => backend.regler("fuseau", code) }
                    }
                }
                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    color: win.inkFaint
                    font.pixelSize: 12
                    text: "Le clavier choisi s'applique tout de suite, et sera celui du système installé. Vérifiez-le dans le champ ci-dessous avant d'écrire votre mot de passe."
                }
                Champ { placeholderText: "Essayez le clavier ici (é, à, @, chiffres…)"; Layout.preferredWidth: 380 }
            }
        }
    }

    Component {
        id: pageWindows
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Ce qui sera repris de Windows" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "Ce PC a été préparé depuis Windows. Au premier démarrage d'AetherOS, vos dossiers sont copiés en arrière-plan et les logiciels qui existent sous Linux sont téléchargés. Windows n'est pas modifié. Décochez ce que vous ne voulez pas."
            }
            ColumnLayout {
                Layout.margins: 40
                Layout.topMargin: 10
                spacing: 10
                Caption { text: "Vos dossiers"; visible: (mig.dossiers || []).length > 0 }
                Card {
                    visible: (mig.dossiers || []).length > 0
                    Repeater {
                        model: mig.dossiers || []
                        delegate: Row {
                            required property int index
                            required property var modelData
                            title: modelData.nom
                            sub: modelData.taille + " · " + modelData.fichiers + (modelData.fichiers === 1 ? " fichier" : " fichiers") + (modelData.remarque ? " · " + modelData.remarque : "")
                            last: index === (mig.dossiers || []).length - 1
                            Check { on: modelData.garder; onToggled: backend.basculer("dossiers", index) }
                        }
                    }
                }
                Caption { text: "Logiciels installés automatiquement"; visible: (mig.logiciels || []).length > 0 }
                Card {
                    visible: (mig.logiciels || []).length > 0
                    Repeater {
                        model: mig.logiciels || []
                        delegate: Row {
                            required property int index
                            required property var modelData
                            title: modelData.nom
                            sub: modelData.windows !== modelData.nom ? "À la place de " + modelData.windows : "Version Linux du même logiciel"
                            last: index === (mig.logiciels || []).length - 1
                            Check { on: modelData.garder; onToggled: backend.basculer("logiciels", index) }
                        }
                    }
                }
                Label { visible: text !== ""; Layout.fillWidth: true; text: mig.autres || ""; color: win.inkSoft; font.pixelSize: 13 }
                Label {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    color: win.inkFaint
                    font.pixelSize: 12
                    text: "Pour reprendre vos dossiers, gardez Windows à l'étape suivante. Si vous effacez le disque, ils sont effacés avec lui."
                }
            }
        }
    }

    Component {
        id: pageDisque
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Où installer AetherOS ?" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "Choisissez le disque, puis la façon d'installer. La clé USB d'installation n'apparaît pas."
            }
            ColumnLayout {
                Layout.margins: 40
                Layout.topMargin: 10
                spacing: 10
                RowLayout {
                    Layout.fillWidth: true
                    Caption { text: "Disques"; Layout.fillWidth: true }
                    Lien { text: "Actualiser"; Layout.topMargin: 8; onClicked: backend.rafraichirDisques() }
                }
                Label {
                    visible: backend.disques.length === 0
                    Layout.fillWidth: true
                    color: win.amber
                    text: "Aucun disque utilisable n'a été trouvé. Branchez un disque d'au moins 30 Go, puis « Actualiser »."
                }
                Repeater {
                    model: backend.disques
                    delegate: Option {
                        required property var modelData
                        title: modelData.nom + " · " + modelData.taille
                        sub: modelData.genre + " · " + modelData.contenu + (modelData.vide ? "" : " · " + modelData.libre + " libres")
                        glyph: modelData.usb ? "M7 2.5h6v5H7zM5.5 7.5h9v8a2 2 0 0 1-2 2h-5a2 2 0 0 1-2-2z" : "M4 5.5h12a1.5 1.5 0 0 1 1.5 1.5v6a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 13V7A1.5 1.5 0 0 1 4 5.5zM13.5 10h.5"
                        note: modelData.usb ? "Disque externe : AetherOS ne démarrera que s'il est branché." : ""
                        selected: c.disque === modelData.path
                        enabled: modelData.cote || modelData.effacer
                        onClicked: backend.regler("disque", modelData.path)
                    }
                }

                Caption { text: "Façon d'installer"; visible: disque !== null }
                Option {
                    visible: disque !== null && !disque.vide
                    enabled: disque !== null && disque.cote
                    selected: c.mode === "cote"
                    glyph: "M3 4.5h6.5v11H3zM10.5 4.5H17v11h-6.5z"
                    title: disque && disque.windows ? "À côté de Windows (conseillé)" : "Dans l'espace libre"
                    sub: disque ? (disque.cote ? "AetherOS utilise les " + disque.libre + " libres. Ce qui est déjà sur le disque est gardé" + (disque.windows ? ". Pour passer sur Windows : « Redémarrer sous Windows » dans les Paramètres, ou le menu de démarrage du PC." : ".") : disque.raisonCote) : ""
                    note: disque && disque.bitlocker && disque.cote ? "Windows est chiffré par BitLocker : gardez votre clé de récupération à portée de main, Windows peut la demander au prochain démarrage." : ""
                    onClicked: backend.regler("mode", "cote")
                }
                Option {
                    visible: disque !== null
                    enabled: disque !== null && disque.effacer
                    selected: c.mode === "effacer"
                    danger: disque !== null && !disque.vide
                    glyph: "M4.5 6h11M8 6V4.5h4V6M6 6l.8 10a1.5 1.5 0 0 0 1.5 1.4h3.4a1.5 1.5 0 0 0 1.5-1.4L14 6"
                    title: disque && disque.vide ? "Utiliser tout le disque" : "Effacer le disque et installer AetherOS"
                    sub: disque ? (disque.effacer ? (disque.vide ? "Le disque est vide : AetherOS l'occupe entièrement." : "Tout ce qui se trouve sur ce disque est supprimé" + (disque.windows ? ", Windows et vos fichiers compris." : ".")) : disque.raisonEffacer) : ""
                    onClicked: backend.regler("mode", "effacer")
                }
                RowLayout {
                    visible: c.mode === "effacer" && disque !== null && !disque.vide
                    Layout.fillWidth: true
                    Layout.leftMargin: 6
                    spacing: 12
                    Check { on: c.confirme; onToggled: backend.regler("confirme", !c.confirme) }
                    Label {
                        Layout.fillWidth: true
                        color: win.red
                        text: disque ? "J'ai sauvegardé ce que je veux garder : tout le contenu de « " + disque.nom + " » (" + disque.taille + ") sera effacé." : ""
                    }
                }

                Caption { text: "Sécurité"; visible: disque !== null }
                Card {
                    visible: disque !== null
                    Row {
                        title: "Chiffrer le disque"
                        sub: "Conseillé sur un portable : sans la phrase secrète, personne ne peut lire vos fichiers. Elle sera demandée à chaque démarrage."
                        last: !c.chiffrer
                        Toggle { on: c.chiffrer; onToggled: (v) => backend.regler("chiffrer", v) }
                    }
                    Row {
                        visible: c.chiffrer
                        title: "Phrase secrète"
                        sub: "Au moins 8 caractères. Si vous l'oubliez, vos fichiers sont perdus."
                        ColumnLayout {
                            spacing: 8
                            Champ { id: phrase1; echoMode: TextInput.Password; placeholderText: "Phrase secrète"; Layout.preferredWidth: 260; onTextChanged: backend.secret("phrase", phrase1.text === phrase2.text ? phrase1.text : "") }
                            Champ { id: phrase2; echoMode: TextInput.Password; placeholderText: "Confirmez-la"; Layout.preferredWidth: 260; onTextChanged: backend.secret("phrase", phrase1.text === phrase2.text ? phrase1.text : "") }
                            Label { visible: phrase2.text !== "" && phrase1.text !== phrase2.text; text: "Les deux ne correspondent pas."; color: win.amber; font.pixelSize: 12 }
                        }
                        last: true
                    }
                }
            }
        }
    }

    Component {
        id: pageCompte
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Votre compte" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "C'est le compte principal : il peut installer des logiciels et modifier les réglages. D'autres comptes pourront être ajoutés ensuite dans les Paramètres."
            }
            ColumnLayout {
                Layout.margins: 40
                Layout.topMargin: 10
                spacing: 10
                Card {
                    Row {
                        title: "Votre nom"
                        sub: "Affiché à l'ouverture de session"
                        Champ { text: c.nom; placeholderText: "Prénom Nom"; onTextEdited: backend.regler("nom", text) }
                    }
                    Row {
                        title: "Identifiant"
                        sub: "Le nom court du compte et de votre dossier personnel"
                        Champ { text: c.identifiant; placeholderText: "prenom"; onTextEdited: backend.regler("identifiant", text.toLowerCase()) }
                    }
                    Row {
                        title: "Mot de passe"
                        sub: "Pour ouvrir la session et confirmer les changements importants"
                        ColumnLayout {
                            spacing: 8
                            Champ { id: mdp1; echoMode: TextInput.Password; placeholderText: "Mot de passe"; onTextChanged: backend.secret("motdepasse", mdp1.text === mdp2.text ? mdp1.text : "") }
                            Champ { id: mdp2; echoMode: TextInput.Password; placeholderText: "Confirmez-le"; onTextChanged: backend.secret("motdepasse", mdp1.text === mdp2.text ? mdp1.text : "") }
                            Label { visible: mdp2.text !== "" && mdp1.text !== mdp2.text; text: "Les deux ne correspondent pas."; color: win.amber; font.pixelSize: 12 }
                        }
                    }
                    Row {
                        title: "Ouvrir la session automatiquement"
                        sub: "Sans taper le mot de passe au démarrage. Déconseillé sur un portable."
                        Toggle { on: c.autologin; onToggled: (v) => backend.regler("autologin", v) }
                    }
                    Row {
                        title: "Nom de l'ordinateur"
                        sub: "Comme il apparaît sur le réseau et dans KDE Connect"
                        last: true
                        Champ { text: c.ordinateur; onEditingFinished: backend.regler("ordinateur", text) }
                    }
                }
            }
        }
    }

    Component {
        id: pageApparence
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Clair ou sombre ?" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "Choisissez l'apparence d'AetherOS : les fenêtres, la barre des tâches et le fond d'écran suivent. Vous pourrez en changer à tout moment dans Paramètres > Apparence."
            }
            RowLayout {
                Layout.margins: 40
                Layout.topMargin: 14
                spacing: 18
                Repeater {
                    model: [
                        { key: "sombre", title: "Sombre", bg: "#07080b", card: "#15171c", line: "#f5f5f7" },
                        { key: "clair", title: "Clair", bg: "#dfe6f0", card: "#ffffff", line: "#1d1d1f" }
                    ]
                    // Un petit bureau : le fond d'écran du thème, une fenêtre et la barre des tâches
                    delegate: Item {
                        id: apercu
                        required property var modelData
                        readonly property bool choisi: c.theme === modelData.key
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        implicitHeight: cadre.height + 40
                        activeFocusOnTab: true
                        Keys.onReturnPressed: backend.regler("theme", modelData.key)
                        Keys.onSpacePressed: backend.regler("theme", modelData.key)
                        Rectangle {
                            id: cadre
                            width: parent.width
                            height: Math.round(width * 9 / 16)
                            radius: Theme.rayonFiche
                            color: apercu.modelData.bg
                            Image {
                                id: photo
                                anchors.fill: parent
                                source: backend.fonds[apercu.modelData.key] || ""
                                fillMode: Image.PreserveAspectCrop
                                sourceSize.width: 800
                                asynchronous: true
                                visible: false
                            }
                            Rectangle { id: masque; anchors.fill: parent; radius: cadre.radius; visible: false; layer.enabled: true }
                            MultiEffect {
                                anchors.fill: parent
                                source: photo
                                maskEnabled: true
                                maskSource: masque
                                visible: photo.status === Image.Ready
                            }
                            Rectangle {
                                id: fenetre
                                x: Math.round(parent.width * 0.09); y: Math.round(parent.height * 0.14)
                                width: Math.round(parent.width * 0.44); height: Math.round(parent.height * 0.48)
                                radius: Theme.rayonDedans(cadre.radius, 12, 8)
                                color: apercu.modelData.card
                                opacity: 0.94
                                border.width: 1
                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.25)
                                Rectangle { x: 14; y: 16; width: parent.width * 0.42; height: 6; radius: 3; color: apercu.modelData.line; opacity: 0.85 }
                                Rectangle { x: 14; y: 32; width: parent.width * 0.70; height: 4; radius: 2; color: apercu.modelData.line; opacity: 0.3 }
                                Rectangle { x: 14; y: 43; width: parent.width * 0.56; height: 4; radius: 2; color: apercu.modelData.line; opacity: 0.3 }
                                Rectangle { x: parent.width - width - 14; y: parent.height - height - 13; width: 44; height: 15; radius: 7.5; color: win.accent }
                            }
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: parent.height - height - 10
                                width: Math.round(parent.width * 0.40); height: 18; radius: 9
                                color: apercu.modelData.card
                                opacity: 0.9
                                border.width: 1
                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.25)
                                RowLayout {
                                    anchors.centerIn: parent
                                    spacing: 7
                                    Repeater {
                                        model: 5
                                        delegate: Rectangle {
                                            required property int index
                                            implicitWidth: 7; implicitHeight: 7; radius: 3.5
                                            color: index === 0 ? win.accent : apercu.modelData.line
                                            opacity: index === 0 ? 1 : 0.4
                                        }
                                    }
                                }
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: cadre.radius
                                color: "transparent"
                                border.width: apercu.choisi || apercu.activeFocus ? 2 : 1
                                border.color: apercu.choisi ? Theme.accentInk : apercu.activeFocus ? win.ink : win.veil(0.14)
                            }
                        }
                        Label {
                            y: cadre.height + 14
                            width: parent.width
                            text: apercu.modelData.title
                            horizontalAlignment: Text.AlignHCenter
                            font.pixelSize: 15
                            color: apercu.choisi ? win.ink : win.inkSoft
                            font.weight: apercu.choisi ? Font.DemiBold : Font.Normal
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.regler("theme", apercu.modelData.key) }
                    }
                }
            }
        }
    }

    Component {
        id: pageResume
        ColumnLayout {
            spacing: 14
            Item { Layout.preferredHeight: 26 }
            Titre { Layout.leftMargin: 40; Layout.rightMargin: 40; text: "Tout est prêt" }
            Sous {
                Layout.leftMargin: 40; Layout.rightMargin: 40
                text: "Vérifiez vos choix. L'installation commence quand vous cliquez sur le bouton, et AetherOS est téléchargé pendant l'installation."
            }
            ColumnLayout {
                Layout.margins: 40
                Layout.topMargin: 10
                spacing: 10
                Card {
                    Row {
                        title: "Disque"
                        sub: disque ? disque.nom + " · " + disque.taille + "\n" + (c.mode === "effacer" ? (disque.vide ? "Tout le disque" : "Le disque est entièrement effacé") : (disque.windows ? "À côté de Windows (" : "À côté de ce qui s'y trouve (") + disque.libre + " libres)") + (c.chiffrer ? " · chiffré" : "") : ""
                        Lien { text: "Modifier"; onClicked: backend.aller("disque") }
                    }
                    Row {
                        title: "Compte"
                        sub: c.nom + " (" + c.identifiant + ")" + (c.autologin ? " · session ouverte automatiquement" : "") + "\nOrdinateur : " + c.ordinateur
                        Lien { text: "Modifier"; onClicked: backend.aller("compte") }
                    }
                    Row {
                        title: "Apparence"
                        sub: c.theme === "clair" ? "Thème clair" : "Thème sombre"
                        Lien { text: "Modifier"; onClicked: backend.aller("apparence") }
                    }
                    Row {
                        title: "Langue et région"
                        sub: {
                            var t = function(l, code) { for (var i = 0; i < l.length; i++) if (l[i].code === code) return l[i].label; return code }
                            return t(backend.langues, c.langue) + " · clavier " + t(backend.claviers, c.clavier) + "\n" + c.fuseau.replace("_", " ")
                        }
                        Lien { text: "Modifier"; onClicked: backend.aller("bienvenue") }
                    }
                    Row {
                        visible: win.avecWindows
                        title: "Reprise de Windows"
                        sub: {
                            if (c.mode === "effacer" && disque && disque.windows) return "Windows est effacé : vos dossiers ne pourront pas être repris."
                            var d = (mig.dossiers || []).filter(function(x) { return x.garder }).length
                            var l = (mig.logiciels || []).filter(function(x) { return x.garder }).length
                            return d + " dossier" + (d > 1 ? "s" : "") + " et " + l + " logiciel" + (l > 1 ? "s" : "") + " au premier démarrage"
                        }
                        last: true
                        Lien { text: "Modifier"; onClicked: backend.aller("windows") }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.topMargin: 6
                    implicitHeight: reseauRow.implicitHeight + 28
                    radius: 14
                    color: backend.reseau ? Theme.teinte(Theme.good, 0.08) : Theme.teinte(Theme.amber, 0.1)
                    RowLayout {
                        id: reseauRow
                        anchors.fill: parent
                        anchors.margins: 14
                        anchors.leftMargin: 18
                        spacing: 14
                        Glyph { d: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"; tint: backend.reseau ? win.good : win.amber }
                        Label {
                            Layout.fillWidth: true
                            text: backend.reseau ? "Connecté à Internet." : "Pas de connexion à Internet. AetherOS est téléchargé pendant l'installation : connectez-vous (Wi-Fi ou câble)."
                            color: backend.reseau ? win.good : win.amber
                        }
                        Pill { visible: !backend.reseau; rayon: Theme.rayonDedans(14, 14); text: "Se connecter"; onClicked: backend.ouvrirReseau() }
                    }
                }
                Label {
                    visible: c.mode === "effacer" && disque !== null && !disque.vide
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    color: win.red
                    text: "Attention : « " + (disque ? disque.nom : "") + " » sera entièrement effacé dès le début de l'installation."
                }
            }
        }
    }

    Component {
        id: pageInstallation
        ColumnLayout {
            id: installation
            readonly property var p: backend.progression
            spacing: 12
            Item { Layout.preferredHeight: 16 }
            Item {
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: 190; implicitHeight: 190
                Atome { anchors.centerIn: parent; scale: 1.25; vivant: win.visible && !Theme.calme }
                QtObject {
                    id: tour
                    property real pct: Math.max(1.5, installation.p.pct || 0)
                    Behavior on pct { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } }
                }
                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: win.veil(0.1); strokeWidth: 3; fillColor: "transparent"
                        PathAngleArc { centerX: 95; centerY: 95; radiusX: 88; radiusY: 88; startAngle: 0; sweepAngle: 360 }
                    }
                    ShapePath {
                        strokeColor: win.accent; strokeWidth: 3; fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: 95; centerY: 95; radiusX: 88; radiusY: 88; startAngle: -90; sweepAngle: 3.6 * tour.pct }
                    }
                }
                Rectangle {
                    width: 9; height: 9; radius: 4.5
                    color: Theme.accentPale
                    x: 95 + 88 * Math.cos((3.6 * tour.pct - 90) * Math.PI / 180) - 4.5
                    y: 95 + 88 * Math.sin((3.6 * tour.pct - 90) * Math.PI / 180) - 4.5
                }
            }
            Titre { Layout.leftMargin: 60; Layout.rightMargin: 60; Layout.topMargin: 6; horizontalAlignment: Text.AlignHCenter; text: "Installation d'AetherOS" }
            Sous {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                horizontalAlignment: Text.AlignHCenter
                text: (p.etape || "Préparation…").replace(/…$/, "") + "  ·  " + Math.floor(p.pct || 0) + " %"
            }
            Lien {
                Layout.alignment: Qt.AlignHCenter
                text: details.visible ? "Masquer les détails" : "Afficher les détails"
                onClicked: details.visible = !details.visible
            }
            Rectangle {
                id: details
                visible: false
                Layout.leftMargin: 60; Layout.rightMargin: 60
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                radius: 12
                color: Qt.rgba(0, 0, 0, 0.3)
                border.width: 1
                border.color: win.hairline
                Text {
                    anchors.fill: parent
                    anchors.margins: 14
                    text: p.journal
                    color: win.inkSoft
                    font.family: "monospace"
                    font.pixelSize: 11
                    wrapMode: Text.WrapAnywhere
                    verticalAlignment: Text.AlignBottom
                    clip: true
                }
            }
            Label {
                visible: !details.visible
                Layout.leftMargin: 60; Layout.rightMargin: 60
                Layout.fillWidth: true
                Layout.topMargin: 14
                horizontalAlignment: Text.AlignHCenter
                color: win.inkFaint
                font.pixelSize: 13
                text: "Laissez le PC allumé et branché. Vous pouvez continuer à utiliser la session en attendant : cette fenêtre restera ouverte jusqu'à la fin."
            }
        }
    }

    Component {
        id: pageFin
        ColumnLayout {
            spacing: 16
            Item { Layout.preferredHeight: 80 }
            Rectangle {
                Layout.leftMargin: 60
                implicitWidth: 64; implicitHeight: 64; radius: 32
                color: Theme.teinte(Theme.good, 0.14)
                Glyph { anchors.centerIn: parent; width: 28; height: 28; d: "M5 14.5l5.5 5.5 12-13"; tint: win.good; weight: 2.6 }
            }
            Titre { Layout.leftMargin: 60; Layout.rightMargin: 60; text: "AetherOS est installé" }
            Sous {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                // PC préparé depuis Windows : l'installateur tourne depuis le disque, il n'y a pas de clé à retirer
                text: (disque && disque.prepare ? "Redémarrez : le PC démarrera sur AetherOS. Windows reste proposé au menu de démarrage."
                                                : "Redémarrez, puis retirez la clé USB quand l'écran s'éteint.") +
                      (c.chiffrer ? " La phrase secrète du disque sera demandée au démarrage." : "") +
                      (win.avecWindows && !(c.mode === "effacer" && disque && disque.windows) ? " Vos dossiers de Windows seront copiés en arrière-plan à la première ouverture de session." : "")
            }
            Label {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                Layout.fillWidth: true
                color: win.inkFaint
                font.pixelSize: 13
                textFormat: Text.StyledText
                text: "Si Secure Boot est activé, un écran bleu « MOK » apparaît au redémarrage : choisissez « Enroll MOK », puis « Continue », « Yes », tapez le mot de passe <b>ether</b> et choisissez « Reboot ». Cela n'arrive qu'une fois."
            }
        }
    }

    Component {
        id: pageErreur
        ColumnLayout {
            spacing: 16
            Item { Layout.preferredHeight: 80 }
            Rectangle {
                Layout.leftMargin: 60
                implicitWidth: 64; implicitHeight: 64; radius: 32
                color: Theme.teinte(Theme.red, 0.14)
                Glyph { anchors.centerIn: parent; width: 28; height: 28; d: "M14 7v9M14 20.5v.5"; tint: win.red; weight: 2.6 }
            }
            Titre { Layout.leftMargin: 60; Layout.rightMargin: 60; text: "L'installation n'a pas abouti" }
            Sous {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                text: (disque && disque.prepare ? "Vos fichiers de Windows n'ont pas été touchés." : "Rien n'est perdu sur la clé USB.") + " Un rapport (AetherOS-rapport-installation.txt) et le journal ont été déposés sur le bureau : ils expliquent ce qui s'est passé."
            }
            Rectangle {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                Layout.fillWidth: true
                implicitHeight: raison.implicitHeight + 28
                radius: 12
                color: Qt.rgba(0, 0, 0, 0.3)
                border.width: 1
                border.color: win.hairline
                Text {
                    id: raison
                    anchors.fill: parent
                    anchors.margins: 14
                    text: backend.progression.erreur
                    color: win.inkSoft
                    font.family: "monospace"
                    font.pixelSize: 12
                    wrapMode: Text.WrapAnywhere
                }
            }
            Label {
                Layout.leftMargin: 60; Layout.rightMargin: 60
                Layout.fillWidth: true
                color: win.inkFaint
                font.pixelSize: 13
                text: "Vous pouvez réessayer après avoir vérifié la connexion, ou passer par les options avancées (en haut à droite)."
            }
        }
    }
}
