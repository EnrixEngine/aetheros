// Paramètres d'AetherOS.
// Reçoit l'objet `backend` (voir aetheros_parametres.py).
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
    title: Qt.application.name || "Paramètres"
    width: 1100
    height: 740
    minimumWidth: 860
    minimumHeight: 600
    color: dark ? "#05060a" : "#e9edf3"

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: dark ? "#f5f5f7" : "#1d1d1f"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#62636a"
    readonly property color inkFaint: dark ? "#6e6e73" : "#93949b"
    readonly property color accent: Theme.accent
    readonly property color accentInk: Theme.accentInk
    readonly property color good: Theme.good
    readonly property color amber: Theme.amber
    readonly property color red: Theme.red
    readonly property color hairline: veil(0.07)
    readonly property color surface: Theme.surface
    // Verre dépoli : panneau principal, barre latérale, bord clair des cartes
    readonly property color glass: Theme.glass
    readonly property color glassEdge: dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.85)
    readonly property color popup: dark ? "#0e1015" : "#ffffff"
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
    readonly property string face: "Inter"
    readonly property var d: backend.data
    readonly property bool loading: backend.busy.indexOf(backend.page) >= 0

    // ---- recherche : les pages dont le titre, la description ou les mots-clés correspondent
    function plain(t) { return t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "") }
    readonly property var found: {
        var q = plain(search.text.trim())
        if (q === "") return []
        var words = q.split(/\s+/), out = []
        for (var i = 0; i < pages.length; i++) {
            var hay = plain(pages[i].title + " " + pages[i].sub + " " + pages[i].mots), ok = true
            for (var j = 0; j < words.length; j++)
                if (hay.indexOf(words[j]) < 0) { ok = false; break }
            if (ok) out.push(pages[i])
        }
        return out.slice(0, 6)
    }
    function pick(key) { search.text = ""; backend.open(key); scroll.forceActiveFocus() }

    // ---- rubriques de la page ouverte (ses Caption visibles), affichées à droite du titre
    readonly property var sections: {
        var page = pageLoader.item, caps = []
        if (!page) return []
        for (var i = 0; i < page.children.length; i++) {
            var it = page.children[i]
            if (it.isCaption === true) {
                if (it.visible && it.text !== "") caps.push({ title: it.text, item: it, top: it.y })
            } else if (it.isCard !== true && it.visible && it.children) {
                // rubrique posée sur une ligne avec un bouton (titre à gauche, action à droite)
                for (var j = 0; j < it.children.length; j++) {
                    var sub = it.children[j]
                    if (sub.isCaption === true && sub.visible && sub.text !== "") caps.push({ title: sub.text, item: sub, top: it.y })
                }
            }
        }
        // « Aperçu » ramène en haut ; inutile quand la page commence déjà par une rubrique
        if (caps.length && caps[0].top > 24) caps.unshift({ title: "Aperçu", item: null, top: 0 })
        return caps
    }
    function sectionY(i) {
        var it = sections[i] ? sections[i].item : null
        return it ? Math.max(0, it.mapToItem(scroll.contentItem, 0, 0).y - 14) : 0
    }
    // rubrique choisie d'un clic : la pilule y reste tant qu'on ne fait pas défiler soi-même
    property int choisie: -1
    readonly property int section: {
        if (choisie >= 0 && choisie < sections.length) return choisie
        // Ligne de lecture : en haut de la vue au début de la page, en bas à la fin. Chaque rubrique
        // a ainsi son tour, même sur une page qui défile peu.
        var max = Math.max(0, scroll.contentHeight - scroll.height)
        var y = scroll.contentY, last = 0
        var ligne = y + 30 + (max > 0 ? Math.min(1, y / max) : 0) * Math.max(0, scroll.height - 164)
        for (var i = 1; i < sections.length; i++)
            if (sectionY(i) <= ligne) last = i
        return last
    }
    function reveal(i) {
        choisie = i
        molette.glisse.stop()
        glisse.stop()
        glisse.to = Math.min(sectionY(i), Math.max(0, scroll.contentHeight - scroll.height))
        glisse.start()
        // la rubrique visée s'éclaire un instant : on la repère même si la page ne peut pas l'amener en haut
        if (sections[i] && sections[i].item) sections[i].item.signaler()
    }
    // on reprend la main (molette, glisser, barre de défilement) : la pilule suit de nouveau la lecture
    function lacher() { glisse.stop(); choisie = -1 }
    NumberAnimation { id: glisse; target: scroll; property: "contentY"; duration: Theme.dureeLongue; easing.type: Theme.courbeDeplacement }

    readonly property var pages: [
        { key: "systeme", groupe: "appareil", mots: "à propos stockage disque mémoire ram processeur carte graphique noyau version date heure fuseau horloge région applications par défaut navigateur courrier désinstaller windows double démarrage", title: "Système", sub: "Votre appareil et la version d'AetherOS",
          glyph: "M10 2.6a7.4 7.4 0 1 0 0 14.8a7.4 7.4 0 1 0 0-14.8zM10 9.2v4.4M10 6.3v.4" },
        { key: "espace", groupe: "appareil", mots: "partition disque espace agrandir réduire taille windows double démarrage aetheros", title: "Espace disque", sub: "La place d'AetherOS et de Windows sur le disque",
          glyph: "M4.600 4h10.800a1.600 1.600 0 0 1 1.600 1.600v8.800a1.600 1.600 0 0 1-1.600 1.600H4.600A1.600 1.600 0 0 1 3 14.400V5.600A1.600 1.600 0 0 1 4.600 4zM8 4v12M12.500 4v12" },
        { key: "affichage", groupe: "appareil", mots: "écran moniteur résolution hz hertz échelle zoom luminosité", title: "Affichage", sub: "Définition, fréquence et taille des éléments",
          glyph: "M5 4.2h10a2 2 0 0 1 2 2v5.4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM7.4 16.6h5.200M10 13.600v3" },
        { key: "son", groupe: "appareil", mots: "audio volume casque micro haut-parleur enceinte", title: "Son", sub: "Sortie, micro et volume",
          glyph: "M4.300 8h2l3.300-2.700a.6.6 0 0 1 1 .5v8.400a.6.6 0 0 1-1 .5L6.300 12h-2a.8.8 0 0 1-.8-.8V8.800a.8.8 0 0 1 .8-.8zM13.300 7.600a3.400 3.400 0 0 1 0 4.800M15.400 5.600a6.200 6.200 0 0 1 0 8.800" },
        { key: "notifications", groupe: "appareil", mots: "notification ne pas déranger silence alerte message bulle cloche", title: "Notifications", sub: "Ne pas déranger, emplacement et applications",
          glyph: "M10 3.200a4.600 4.600 0 0 0-4.600 4.600v2.900l-1.300 2.600h11.800l-1.300-2.600V7.800A4.600 4.600 0 0 0 10 3.200zM8.300 15.900a1.800 1.800 0 0 0 3.400 0" },
        { key: "energie", groupe: "appareil", mots: "veille écran éteindre alimentation batterie bouton économie", title: "Énergie", sub: "Extinction de l'écran, veille et bouton d'alimentation",
          glyph: "M10 3v6.200M6.300 5.400a6.200 6.200 0 1 0 7.400 0" },
        { key: "ventilateurs", groupe: "appareil", mots: "ventilateur ventilo refroidissement température chaleur bruit silence pompe watercooling", title: "Ventilateurs", sub: "Températures, vitesses et profil de refroidissement",
          glyph: "M10.0 8.5C8.0 7.2 7.8 4.3 10.2 2.9C12.4 4.6 12.2 7.3 10.0 8.5zM11.3 10.8C13.4 9.7 16.0 10.9 16.0 13.7C13.5 14.8 11.2 13.3 11.3 10.8zM8.7 10.8C8.6 13.1 6.2 14.8 3.8 13.4C4.1 10.6 6.6 9.4 8.7 10.8zM10 8.5a1.5 1.5 0 1 0 0 3a1.5 1.5 0 1 0 0-3z" },
        { key: "reseau", groupe: "appareil", mots: "wifi wi-fi internet ethernet câble connexion adresse ip fixe dns vpn wireguard openvpn réseau masqué", title: "Réseau", sub: "Wi-Fi et connexion par câble",
          glyph: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3" },
        { key: "bluetooth", groupe: "appareil", mots: "casque manette écouteurs téléphone appairer", title: "Bluetooth", sub: "Casques, manettes, et le son de votre téléphone",
          glyph: "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7" },
        { key: "apparence", groupe: "perso", mots: "thème sombre clair couleur accent fond d'écran style personnaliser", title: "Apparence", sub: "Thème, couleur d'accent, fond d'écran et styles",
          glyph: "M10 2.600a7.400 7.400 0 1 0 0 14.800a7.400 7.400 0 1 0 0-14.800zM10 5.800a4.200 4.200 0 0 1 0 8.400z" },
        { key: "comptes", groupe: "perso", mots: "utilisateur mot de passe administrateur session ajouter", title: "Comptes", sub: "Les personnes qui utilisent ce PC",
          glyph: "M10 3.400a3.100 3.100 0 1 0 0 6.200a3.100 3.100 0 1 0 0-6.200zM4 16.600a6 6 0 0 1 12 0" },
        { key: "jeux", groupe: "usages", mots: "fps mangohud enregistrement capture gpu carte graphique dédiée performances", title: "Jeux", sub: "Performances, enregistrement et carte graphique",
          glyph: "M6.500 6h7a3.500 3.500 0 0 1 3.400 4.300l-.8 3.500a1.800 1.800 0 0 1-3.100.8L11.600 13H8.400l-1.400 1.600a1.800 1.800 0 0 1-3.100-.8l-.8-3.500A3.500 3.500 0 0 1 6.500 6zM6.500 8.500v2M5.500 9.500h2M13.500 9.300v.2" },
        { key: "peripheriques", groupe: "usages", mots: "souris clavier rgb éclairage logitech razer tablette manette raccourcis imprimante disposition", title: "Périphériques", sub: "Souris, claviers, casques, éclairage et manettes",
          glyph: "M10 2.800c-3 0-4.800 2-4.800 5v4.400c0 3 1.800 5 4.800 5s4.800-2 4.800-5V7.800c0-3-1.800-5-4.800-5zM10 5.400v2.800" },
        { key: "windows", groupe: "usages", mots: "exe wine proton compatibilité mode windows machine virtuelle", title: "Programmes Windows", sub: "Les programmes installés par double-clic",
          glyph: "M5 4.2h10a2 2 0 0 1 2 2v7.600a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM3 8.100h14" },
        { key: "securite", groupe: "protection", mots: "antivirus pare-feu chiffrement bac à sable virus", title: "Sécurité", sub: "Prévient en cas de danger, sans jamais bloquer",
          glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z" },
        { key: "maj", groupe: "protection", mots: "mise à jour version précédente retour réinitialiser récupération", title: "Mises à jour", sub: "Version installée et nouvelles versions",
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
        function onPageChanged() { win.lacher(); scroll.contentY = 0 }
    }
    // page ouverte sur une rubrique précise (« aetheros-parametres systeme date ») : on y va une fois la page prête
    property int essaisRubrique: 0
    function versRubrique() {
        var voulue = plain(backend.rubrique)
        if (voulue === "") return
        for (var i = 0; i < sections.length; i++)
            if (plain(sections[i].title).indexOf(voulue) >= 0) { backend.rubriqueVue(); reveal(i); return }
        if (++essaisRubrique < 12) attenteRubrique.restart(); else backend.rubriqueVue()
    }
    Timer { id: attenteRubrique; interval: 350; onTriggered: win.versRubrique() }
    Connections {
        target: backend
        function onRubriqueChanged() { if (backend.rubrique !== "") { win.essaisRubrique = 0; attenteRubrique.restart() } }
    }
    Component.onCompleted: if (backend.rubrique !== "") attenteRubrique.restart()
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
        font.family: win.face
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
        Layout.topMargin: 6
        readonly property bool isCaption: true      // repère pour les onglets du bas
        // s'éclaire un instant quand on y arrive par son onglet
        property real eclat: 0
        function signaler() { eclair.restart() }
        color: eclat > 0 ? Qt.tint(win.inkFaint, Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, eclat)) : win.inkFaint
        SequentialAnimation on eclat {
            id: eclair
            running: false
            NumberAnimation { to: 1; duration: Theme.dureeBreve }
            PauseAnimation { duration: 900 }
            NumberAnimation { to: 0; duration: Theme.dureeLongue }
        }
    }

    component Card: Rectangle {
        default property alias content: cardColumn.data
        Layout.fillWidth: true
        implicitHeight: cardColumn.implicitHeight
        radius: Theme.rayonPanneau
        color: win.surface
        border.width: 1
        border.color: win.glassEdge
        readonly property bool isCard: true
        Apparition {}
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
        implicitHeight: Math.max(64, texts.implicitHeight + 28)
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 18
            spacing: 14
            Glyph { visible: row.glyph !== ""; d: row.glyph; tint: row.glyphTint; Layout.alignment: Qt.AlignVCenter }
            ColumnLayout {
                id: texts
                Layout.fillWidth: true
                spacing: 3
                Label { text: row.title; Layout.fillWidth: true }
                // une explication longue passe sur deux lignes au lieu d'être coupée
                Label { visible: text !== ""; text: row.sub; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; maximumLineCount: 2 }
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
        Keys.onReturnPressed: toggled(!on)
        Rectangle {
            anchors.fill: parent
            radius: 13
            color: tg.on ? win.accent : win.veil(0.16)
            border.width: tg.activeFocus ? 1 : 0
            border.color: win.ink
            Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
            Lisere { force: tg.on ? 1 : 0; halo: tg.on; teinte: win.accent; Behavior on force { NumberAnimation { duration: Theme.dureeBreve } } }
            Rectangle {
                width: 20; height: 20; radius: 10
                y: 3
                x: tg.on ? parent.width - width - 3 : 3
                color: tg.on ? Theme.surAccent : (win.dark ? win.ink : "#ffffff")
                Behavior on x { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
            }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: tg.toggled(!tg.on) }
    }

    component Pill: Button {
        id: pill
        // réponse au clic : le bouton s'enfonce à peine, et revient avec un léger rebond
        scale: down ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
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
            color: pill.primary ? Theme.surAccent : pill.danger ? win.red : win.ink
            opacity: pill.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: Theme.rayonBouton
            color: pill.primary ? (pill.down ? Qt.darker(win.accent, 1.12) : win.accent)
                                : (pill.down ? win.veil(0.11) : pill.hovered ? win.veil(0.08) : win.veil(0.045))
            opacity: pill.enabled ? 1 : 0.5
            border.width: 1
            border.color: pill.activeFocus ? win.ink : (pill.primary ? "transparent" : win.hairline)
            Lisere { visible: pill.primary && pill.enabled; teinte: win.accent }
        }
    }

    // Touche de clavier à tenir (Ctrl, Alt, Maj, Windows) : dessinée comme une touche, éclairée quand elle est tenue
    component Touche: Button {
        id: tc
        property bool tenue: false
        implicitHeight: 36
        leftPadding: 12
        rightPadding: 12
        font.family: win.face
        font.pixelSize: 13
        font.weight: tenue ? Font.DemiBold : Font.Normal
        Accessible.checkable: true
        Accessible.checked: tenue
        contentItem: Text {
            text: tc.text
            font: tc.font
            color: tc.tenue ? win.accentInk : win.inkSoft
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 7
            color: tc.tenue ? Theme.teinte(Theme.accent, win.dark ? 0.14 : 0.12) : (tc.hovered ? win.veil(0.08) : win.veil(0.045))
            border.width: 1
            border.color: tc.activeFocus ? win.ink : (tc.tenue ? Theme.teinte(Theme.accent, 0.5) : win.hairline)
            // le dessous de la touche, plus sombre : elle a une épaisseur
            Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 1; height: 3; radius: 2; color: win.veil(tc.tenue ? 0 : 0.06) }
        }
    }

    component IconButton: Item {
        id: ib
        property string glyph: ""
        property string hint: ""
        property color tint: win.inkSoft
        signal clicked()
        implicitWidth: 36; implicitHeight: 36
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: hint
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        Rectangle {
            anchors.fill: parent
            radius: 18
            color: ibArea.pressed ? win.veil(0.12) : ibArea.containsMouse ? win.veil(0.08) : "transparent"
            border.width: ib.activeFocus ? 1 : 0
            border.color: win.inkSoft
        }
        Glyph { anchors.centerIn: parent; d: ib.glyph; tint: ibArea.containsMouse ? win.ink : ib.tint }
        MouseArea { id: ibArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ib.clicked() }
        ToolTip.visible: ibArea.containsMouse && hint !== ""
        ToolTip.delay: 600
        ToolTip.text: hint
    }

    component Choice: Item {
        id: ch
        property var model: []
        property int current: 0
        property string invite: ""          // ce qui est écrit tant que rien n'est choisi
        signal picked(int index)
        implicitWidth: 180; implicitHeight: 36
        activeFocusOnTab: true
        Keys.onSpacePressed: pop.open()
        Keys.onReturnPressed: pop.open()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: chArea.containsMouse || pop.opened ? win.veil(0.08) : win.veil(0.045)
            border.width: 1
            border.color: ch.activeFocus ? win.ink : win.hairline
        }
        Label {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: chevron.left
            anchors.leftMargin: 13
            font.pixelSize: 13
            elide: Text.ElideRight
            text: ch.model && ch.model[ch.current] ? ch.model[ch.current].label : ch.invite
            color: ch.model && ch.model[ch.current] ? win.ink : win.inkSoft
        }
        Glyph { id: chevron; d: "M6 8l4 4 4-4"; tint: win.inkSoft; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter }
        MouseArea { id: chArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pop.opened ? pop.close() : pop.open() }
        Popup {
            id: pop
            // un clic sur le bandeau ne ferme pas la liste par-dessous (elle se rouvrirait aussitôt) : c'est le bandeau qui la referme
            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
            // vers le bas, sauf s'il n'y a pas la place avant le bord de la fenêtre
            property bool dessus: false
            readonly property real prevue: Math.min((ch.model ? ch.model.length : 0) * 32 + 12, 268)
            onAboutToShow: {
                var haut = ch.mapToItem(null, 0, 0).y
                dessus = haut + ch.height + 5 + prevue > win.height - 16 && haut - 5 - prevue > 16
            }
            y: dessus ? -height - 5 : ch.height + 5
            width: ch.width
            height: Math.min(options.contentHeight + 12, 268)
            padding: 6
            readonly property real rayon: 11
            background: Rectangle { radius: pop.rayon; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
            contentItem: ListView {
                id: options
                clip: true
                Molette { pas: 72 }
                model: ch.model
                currentIndex: ch.current
                focus: true
                Keys.onReturnPressed: { pop.close(); ch.picked(currentIndex) }
                delegate: Rectangle {
                    required property int index
                    required property var modelData
                    width: options.width
                    height: 32
                    radius: Theme.rayonDedans(pop.rayon, pop.padding)
                    color: optArea.containsMouse || options.currentIndex === index ? win.veil(0.08) : "transparent"
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 10
                        font.pixelSize: 13
                        text: modelData.label
                        color: index === ch.current ? win.accentInk : win.ink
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
            color: win.veil(0.12)
            Rectangle { width: lv.visualPosition * parent.width; height: 4; radius: 2; color: lv.enabled ? win.accentInk : win.inkFaint }
        }
        handle: Rectangle {
            x: lv.leftPadding + lv.visualPosition * (lv.availableWidth - width)
            y: lv.topPadding + lv.availableHeight / 2 - height / 2
            width: 16; height: 16; radius: 8
            color: win.dark ? win.ink : "#ffffff"
            border.width: lv.activeFocus ? 2 : (win.dark ? 0 : 1)
            border.color: lv.activeFocus ? win.accent : win.veil(0.25)
        }
    }

    component Field: TextField {
        id: field
        implicitWidth: 240
        implicitHeight: 36
        leftPadding: 12
        font.family: win.face
        font.pixelSize: 13
        color: win.ink
        placeholderTextColor: win.inkFaint
        selectionColor: win.accent
        selectedTextColor: Theme.surAccent
        background: Rectangle {
            radius: Theme.rayonBouton
            color: win.veil(0.045)
            border.width: 1
            border.color: field.activeFocus ? win.accentInk : win.hairline
        }
    }

    // jauge fine : une part entre 0 et 1, teintée seulement quand ça chauffe
    component Part: Item {
        property real part: 0
        property color teinte: win.accent
        implicitWidth: 120; implicitHeight: 4
        Rectangle { anchors.fill: parent; radius: 2; color: win.veil(0.09) }
        Rectangle {
            width: Math.max(4, parent.width * Math.min(1, Math.max(0, parent.part))); height: 4; radius: 2
            color: parent.teinte
            Behavior on width { NumberAnimation { duration: Theme.dureeLongue; easing.type: Theme.courbeEntree } }
        }
    }

    // Courbe d'un ventilateur : température en bas, vitesse à gauche, des points qu'on déplace à la souris.
    // Double-clic dans le vide : un point de plus ; double-clic sur un point : il est retiré.
    component Courbe: Item {
        id: cb
        property var points: []             // [[°C, %], …] rangés par température
        property int plancher: 0            // vitesse la plus basse permise (%)
        property int limite: 95             // jusqu'où la courbe se trace : la limite du processeur
        property real mesure: -1            // température suivie en ce moment (°C), -1 si inconnue
        property real actuelle: -1          // vitesse demandée au ventilateur en ce moment (%), -1 si inconnue
        signal change(var points)
        readonly property int tMin: 20
        readonly property int tMax: limite
        readonly property real gauche: 46
        readonly property real droite: 14
        readonly property real haut: 14
        readonly property real bas: 30
        readonly property real lw: Math.max(1, width - gauche - droite)
        readonly property real lh: Math.max(1, height - haut - bas)
        property int saisi: -1
        property int survole: -1
        readonly property int montre: saisi >= 0 ? saisi : survole
        Layout.fillWidth: true
        implicitHeight: 260
        function px(t) { return gauche + (t - tMin) / (tMax - tMin) * lw }
        function py(p) { return haut + (1 - p / 100) * lh }
        function temp(x) { return tMin + (x - gauche) / lw * (tMax - tMin) }
        function part(y) { return (1 - (y - haut) / lh) * 100 }
        function vitesse(i) { return Math.max(plancher, Math.min(100, points[i][1])) }
        function pres(x, y) {
            if (plate && x >= gauche && x <= px(limite))        // à plat : toute la ligne se saisit, pas seulement ses points
                return Math.abs(py(vitesse(0)) - y) < 14 ? 0 : -1
            var mieux = -1, d = 16 * 16
            for (var i = 0; i < points.length; i++) {
                var dx = px(points[i][0]) - x, dy = py(vitesse(i)) - y
                if (dx * dx + dy * dy < d) { d = dx * dx + dy * dy; mieux = i }
            }
            return mieux
        }
        function copie() { return points.map(q => [q[0], q[1]]) }
        // à plat : la même vitesse à toutes les températures. Tirer un point déplace alors toute la ligne.
        readonly property bool plate: { for (var i = 1; i < points.length; i++) if (vitesse(i) !== vitesse(0)) return false; return points.length > 1 }
        function deplacer(i, x, y) {
            var l = copie()
            var t = Math.round(temp(x)), v = Math.round(part(y))
            if (plate) {
                v = Math.max(plancher, Math.min(100, v))
                if (vitesse(0) === v) return
                change(l.map(q => [q[0], v]))
                return
            }
            t = Math.max(i > 0 ? l[i - 1][0] + 1 : tMin, Math.min(i < l.length - 1 ? l[i + 1][0] - 1 : limite, t))
            v = Math.max(plancher, Math.min(100, v))
            if (l[i][0] === t && l[i][1] === v) return
            l[i] = [t, v]
            change(l)
        }
        function ajouterOuRetirer(x, y) {
            var i = pres(x, y), l = copie()
            if (i >= 0) {
                if (l.length <= 2) return
                l.splice(i, 1)
            } else {
                var t = Math.round(temp(x)), v = plate ? vitesse(0) : Math.max(plancher, Math.min(100, Math.round(part(y))))
                if (l.length >= 8 || t < tMin || t > limite) return
                for (var k = 0; k < l.length; k++) if (l[k][0] === t) return
                l.push([t, v])
                l.sort((a, b) => a[0] - b[0])
            }
            change(l)
        }
        onPointsChanged: toile.requestPaint()
        onMesureChanged: toile.requestPaint()
        onActuelleChanged: toile.requestPaint()
        onLimiteChanged: toile.requestPaint()
        onPlancherChanged: toile.requestPaint()
        Connections { target: win; function onDarkChanged() { toile.requestPaint() } }
        Canvas {
            id: toile
            anchors.fill: parent
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                var c = getContext("2d")
                c.reset()
                var x0 = cb.gauche, x1 = cb.gauche + cb.lw, y0 = cb.haut, y1 = cb.haut + cb.lh
                // quadrillage et repères
                c.lineWidth = 1
                c.font = "11px '" + win.face + "'"
                c.textBaseline = "middle"
                for (var v = 0; v <= 100; v += 25) {
                    var y = Math.round(cb.py(v)) + 0.5
                    c.strokeStyle = win.veil(v === 0 ? 0.16 : 0.07)
                    c.beginPath(); c.moveTo(x0, y); c.lineTo(x1, y); c.stroke()
                    c.fillStyle = win.inkFaint; c.textAlign = "right"
                    c.fillText(v + " %", x0 - 8, y)
                }
                c.textAlign = "center"
                for (var t = cb.tMin; t <= cb.tMax; t += 10) {
                    var x = Math.round(cb.px(t)) + 0.5
                    c.strokeStyle = win.veil(0.05)
                    c.beginPath(); c.moveTo(x, y0); c.lineTo(x, y1); c.stroke()
                    c.fillStyle = win.inkFaint
                    c.fillText(t + " °C", x, y1 + 16)
                }
                if (cb.points.length < 2) return
                // la courbe suivie : plate avant le premier point et après le dernier
                var trace = [[cb.tMin, cb.vitesse(0)]]
                for (var i = 0; i < cb.points.length; i++) trace.push([cb.points[i][0], cb.vitesse(i)])
                var dernier = trace[trace.length - 1]
                if (dernier[0] < cb.tMax) trace.push([cb.tMax, dernier[1]])
                c.beginPath()
                c.moveTo(cb.px(trace[0][0]), y1)
                for (var k = 0; k < trace.length; k++) c.lineTo(cb.px(trace[k][0]), cb.py(trace[k][1]))
                c.lineTo(x1, y1); c.closePath()
                c.fillStyle = Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.10)
                c.fill()
                c.beginPath()
                for (var m = 0; m < trace.length; m++) {
                    if (m === 0) c.moveTo(cb.px(trace[m][0]), cb.py(trace[m][1]))
                    else c.lineTo(cb.px(trace[m][0]), cb.py(trace[m][1]))
                }
                c.strokeStyle = win.accent; c.lineWidth = 2; c.lineJoin = "round"
                c.stroke()
                // la température du moment
                if (cb.mesure >= cb.tMin && cb.mesure <= cb.tMax) {
                    var xm = Math.round(cb.px(cb.mesure)) + 0.5
                    c.strokeStyle = win.veil(0.45); c.lineWidth = 1
                    c.setLineDash([3, 4])
                    c.beginPath(); c.moveTo(xm, y0); c.lineTo(xm, y1); c.stroke()
                    c.setLineDash([])
                    // là où le ventilateur en est vraiment : il rejoint la courbe par paliers
                    if (cb.actuelle >= 0) {
                        c.beginPath(); c.arc(xm, cb.py(Math.min(100, cb.actuelle)), 4, 0, 2 * Math.PI)
                        c.fillStyle = win.ink; c.fill()
                    }
                }
            }
        }
        Repeater {
            model: cb.points.length
            delegate: Rectangle {
                required property int index
                readonly property bool vif: cb.montre === index || (cb.plate && cb.montre >= 0)
                x: cb.px(cb.points[index][0]) - width / 2
                y: cb.py(cb.vitesse(index)) - height / 2
                width: vif ? 16 : 12; height: width; radius: width / 2
                color: vif ? win.accent : win.popup
                border.width: 2
                border.color: win.accent
                Behavior on width { NumberAnimation { duration: Theme.dureeBreve } }
            }
        }
        // ce que vaut le point touché
        Rectangle {
            visible: cb.montre >= 0 && cb.montre < cb.points.length
            readonly property var q: visible ? cb.points[cb.montre] : [0, 0]
            width: valeur.implicitWidth + 16; height: 24; radius: 8
            color: win.popup; border.width: 1; border.color: win.veil(0.13)
            x: cb.plate ? cb.gauche + (cb.lw - width) / 2 : Math.max(cb.gauche, Math.min(cb.width - width - 4, cb.px(q[0]) - width / 2))
            y: cb.py(Math.max(cb.plancher, q[1])) - height - 12 < 0 ? cb.py(Math.max(cb.plancher, q[1])) + 14 : cb.py(Math.max(cb.plancher, q[1])) - height - 12
            Label { id: valeur; anchors.centerIn: parent; font.pixelSize: 12; text: (cb.plate ? "" : parent.q[0] + " °C · ") + Math.max(cb.plancher, parent.q[1]) + " %" }
        }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            preventStealing: true           // tirer un point ne doit pas faire défiler la page
            cursorShape: cb.montre < 0 ? Qt.ArrowCursor : cb.plate ? Qt.SizeVerCursor : Qt.SizeAllCursor
            onPressed: mouse => { cb.saisi = cb.pres(mouse.x, mouse.y) }
            onReleased: cb.saisi = -1
            onCanceled: cb.saisi = -1
            onExited: cb.survole = -1
            onPositionChanged: mouse => {
                if (cb.saisi >= 0) cb.deplacer(cb.saisi, mouse.x, mouse.y)
                else cb.survole = cb.pres(mouse.x, mouse.y)
            }
            onDoubleClicked: mouse => { cb.saisi = -1; cb.ajouterOuRetirer(mouse.x, mouse.y); cb.survole = cb.pres(mouse.x, mouse.y) }
        }
    }

    component Empty: Item {
        property string text: ""
        Layout.fillWidth: true
        implicitHeight: 64
        Label { anchors.centerIn: parent; text: parent.text; color: win.inkSoft; font.pixelSize: 13 }
    }

    // ------------------------------------------------------------------ fond en verre
    Fond { anchors.fill: parent; source: backend.fond }
    // la fenêtre n'a plus la barre de titre du système : on l'attrape par le haut du panneau
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 74 }

    // ------------------------------------------------------------------ panneau principal
    Rectangle {
        id: panel
        // Le panneau de verre est la fenêtre elle-même, bord à bord : pas de bande de fond autour,
        // qui faisait « une fenêtre dans une fenêtre ». Les coins sont arrondis par le système.
        anchors.fill: parent
        color: win.glass
        // reflet en haut du panneau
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

        // ---- barre de titre : logo, recherche, compte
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
                    ShapePath {
                        strokeColor: "transparent"; fillColor: win.ink
                        PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" }
                    }
                    Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: win.accent }
                }
                Label { text: "Paramètres"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft }
            }

            Rectangle {
                id: searchPill
                anchors.centerIn: parent
                width: Math.min(380, Math.max(220, panel.width - 480))
                height: 36
                radius: 11
                color: win.veil(search.activeFocus ? 0.09 : 0.05)
                border.width: 1
                border.color: search.activeFocus ? win.accentInk : win.hairline
                Glyph { x: 10; anchors.verticalCenter: parent.verticalCenter; tint: search.activeFocus ? win.accentInk : win.inkFaint; d: "M8.800 3.600a5.200 5.200 0 1 0 0 10.400a5.200 5.200 0 1 0 0-10.400zM12.600 12.600l3.800 3.800" }
                TextField {
                    id: search
                    objectName: "search"
                    anchors.fill: parent
                    anchors.leftMargin: 34
                    anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter
                    placeholderText: "Rechercher un réglage"
                    placeholderTextColor: win.inkFaint
                    color: win.ink
                    font.family: win.face
                    font.pixelSize: 13
                    selectionColor: win.accent
                    selectedTextColor: Theme.surAccent
                    background: Item {}
                    Accessible.name: "Rechercher un réglage"
                    Keys.onEscapePressed: { text = ""; scroll.forceActiveFocus() }
                    Keys.onReturnPressed: if (win.found.length) win.pick(win.found[0].key)
                    Keys.onDownPressed: if (win.found.length) results.itemAt(0).forceActiveFocus()
                }
            }

            RowLayout {
                anchors.right: parent.right
                anchors.rightMargin: 13
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                IconButton {
                    id: refresh
                    glyph: "M16.5 10a6.5 6.5 0 0 1-11.6 4M3.5 10a6.5 6.5 0 0 1 11.6-4M15.4 3v3.2h-3.2M4.6 17v-3.2h3.2"
                    hint: "Actualiser (F5)"
                    tint: win.loading ? win.accentInk : win.inkSoft
                    onClicked: backend.refresh(backend.page)
                    RotationAnimation on rotation { running: win.loading; loops: Animation.Infinite; from: 0; to: 360; duration: 900; alwaysRunToEnd: true }
                }
                Item {
                    id: account
                    Layout.leftMargin: 4
                    implicitWidth: accountRow.implicitWidth
                    implicitHeight: 36
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Comptes"
                    Keys.onReturnPressed: backend.open("comptes")
                    RowLayout {
                        id: accountRow
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 9
                        Rectangle {
                            implicitWidth: 32; implicitHeight: 32; radius: 16
                            color: win.veil(0.08)
                            border.width: 1
                            border.color: account.activeFocus || accountArea.containsMouse ? win.accentInk : win.veil(0.16)
                            Label { anchors.centerIn: parent; text: backend.utilisateur.initiales; font.pixelSize: 12; font.weight: Font.DemiBold }
                        }
                        Label {
                            visible: panel.width > 760
                            text: backend.utilisateur.prenom
                            font.pixelSize: 13
                            color: win.inkSoft
                            Layout.maximumWidth: 120
                        }
                    }
                    MouseArea { id: accountArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.open("comptes") }
                }
                Rectangle { Layout.leftMargin: 6; Layout.rightMargin: 2; implicitWidth: 1; implicitHeight: 18; color: win.veil(0.1) }
                BoutonsFenetre {}
            }
        }

        Horizon {
            id: horizon
            anchors.top: topbar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            vivant: win.active
        }

        // ---- titre de la page et ses rubriques
        Item {
            id: pagebar
            anchors.top: horizon.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            height: 66
            ColumnLayout {
                anchors.left: parent.left
                anchors.leftMargin: scroll.gutter + 4
                anchors.right: sectionBox.left
                anchors.rightMargin: 20
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Label { id: pageTitre; text: win.current.title; font.pixelSize: 24; font.weight: Font.DemiBold; Layout.fillWidth: true; Layout.minimumWidth: implicitWidth }
                // masquée plutôt que coupée quand les rubriques prennent la place
                Label { text: win.current.sub; color: win.inkSoft; font.pixelSize: 13; Layout.fillWidth: true; opacity: implicitWidth <= width + 1 ? 1 : 0 }
            }
            // rubriques de la page : onglets en pilule qui glisse vers la rubrique lue
            // Beaucoup de rubriques : la rangée garde la place du titre et défile de côté au lieu de passer dessous
            Item {
                id: sectionBox
                // seulement quand la page est assez longue pour défiler : sinon un clic ne mènerait nulle part
                visible: win.sections.length > 1 && scroll.contentHeight - scroll.height > 60
                readonly property real place: pagebar.width - (scroll.gutter + 4) - pageTitre.implicitWidth - 20 - (scroll.gutter + 2)
                width: visible ? Math.max(0, Math.min(sectionRow.implicitWidth, place)) : 0
                height: sectionRow.implicitHeight
                anchors.right: parent.right
                anchors.rightMargin: scroll.gutter + 2
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 10
                clip: width < sectionRow.implicitWidth
                Flickable {
                    id: sectionDefile
                    anchors.fill: parent
                    contentWidth: sectionRow.implicitWidth
                    contentHeight: height
                    interactive: contentWidth > width
                    boundsBehavior: Flickable.StopAtBounds
                    flickableDirection: Flickable.HorizontalFlick
                    // la rubrique lue reste visible dans la rangée
                    function montrer() {
                        if (contentWidth <= width) { contentX = 0; return }
                        var c = sectionRow.geometrie(win.section)
                        if (!c) return
                        if (c.x < contentX) contentX = Math.max(0, c.x - 8)
                        else if (c.x + c.w > contentX + width) contentX = Math.min(contentWidth - width, c.x + c.w - width + 8)
                    }
                    // une fois la rangée remise en place (les rubriques arrivent avec les données de la page)
                    Connections { target: win; function onSectionChanged() { Qt.callLater(sectionDefile.montrer) } }
                    Connections { target: win; function onSectionsChanged() { sectionDefile.contentX = 0; Qt.callLater(sectionDefile.montrer) } }
                    // la molette fait aussi défiler la rangée
                    WheelHandler {
                        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                        onWheel: event => {
                            var d = event.angleDelta.y !== 0 ? event.angleDelta.y : event.angleDelta.x
                            sectionDefile.contentX = Math.max(0, Math.min(sectionDefile.contentWidth - sectionDefile.width, sectionDefile.contentX - d))
                        }
                    }
                    Onglets {
                        id: sectionRow
                        titres: win.sections
                        courant: win.section
                        onChoisi: (i) => win.reveal(i)
                    }
                }
            }
        }

        // ---- contenu
        Flickable {
            id: scroll
            readonly property real gutter: Math.max(24, (width - body.width) / 2)
            anchors.top: pagebar.bottom
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 2
            anchors.left: parent.left
            anchors.right: parent.right
            contentWidth: width
            contentHeight: body.implicitHeight + 104       // place pour la barre flottante du bas
            clip: true
            // Rendu dans une couche : les icônes dessinées (Shape) ne dépassent plus du cadre
            layer.enabled: true
            boundsBehavior: Flickable.StopAtBounds
            Molette { id: molette; onBouge: win.lacher() }
            onMovementStarted: win.lacher()
            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
                onPressedChanged: if (pressed) win.lacher()
                contentItem: Rectangle { implicitWidth: 5; radius: 2.5; color: win.veil(0.18) }
            }

            ColumnLayout {
                id: body
                x: scroll.gutter
                y: 4
                width: Math.min(scroll.width - 48, backend.page === "systeme" ? 940 : 780)
                spacing: 18

                Loader {
                    id: pageLoader
                    Layout.fillWidth: true
                    sourceComponent: backend.page === "systeme" ? pageSysteme
                                   : backend.page === "affichage" ? pageAffichage
                                   : backend.page === "son" ? pageSon
                                   : backend.page === "notifications" ? pageNotifications
                                   : backend.page === "energie" ? pageEnergie
                                   : backend.page === "ventilateurs" ? pageVentilateurs
                                   : backend.page === "reseau" ? pageReseau
                                   : backend.page === "bluetooth" ? pageBluetooth
                                   : backend.page === "apparence" ? pageApparence
                                   : backend.page === "comptes" ? pageComptes
                                   : backend.page === "jeux" ? pageJeux
                                   : backend.page === "peripheriques" ? pagePeripheriques
                                   : backend.page === "windows" ? pageWindows
                                   : backend.page === "espace" ? pageEspace
                                   : backend.page === "securite" ? pageSecurite : pageMaj
                }

            }
        }

        // ---- résultats de la recherche
        Rectangle {
            id: resultsBox
            visible: search.text.trim() !== ""
            x: searchPill.x + (searchPill.width - width) / 2
            y: searchPill.y + searchPill.height + 6
            z: 5
            width: Math.max(searchPill.width, 380)
            height: resultsColumn.implicitHeight + 12
            radius: 14
            color: win.popup
            border.width: 1
            border.color: win.veil(0.12)
            ColumnLayout {
                id: resultsColumn
                x: 6; y: 6
                width: parent.width - 12
                spacing: 2
                Label {
                    visible: win.found.length === 0
                    text: "Aucun réglage ne correspond."
                    color: win.inkSoft
                    font.pixelSize: 13
                    Layout.margins: 12
                }
                Repeater {
                    id: results
                    model: win.found
                    delegate: Item {
                        id: hit
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        implicitHeight: 48
                        activeFocusOnTab: true
                        Keys.onReturnPressed: win.pick(modelData.key)
                        Keys.onDownPressed: if (index + 1 < win.found.length) results.itemAt(index + 1).forceActiveFocus()
                        Keys.onUpPressed: index > 0 ? results.itemAt(index - 1).forceActiveFocus() : search.forceActiveFocus()
                        Keys.onEscapePressed: { search.text = ""; scroll.forceActiveFocus() }
                        Rectangle { anchors.fill: parent; radius: Theme.rayonDedans(resultsBox.radius, resultsColumn.x); color: hit.activeFocus || hitArea.containsMouse ? win.veil(0.07) : "transparent" }
                        Glyph { x: 12; anchors.verticalCenter: parent.verticalCenter; d: hit.modelData.glyph; tint: win.accentInk }
                        Column {
                            x: 44
                            width: parent.width - 54
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 1
                            Label { text: hit.modelData.title; width: parent.width; font.weight: Font.Medium }
                            Label { text: hit.modelData.sub; width: parent.width; color: win.inkSoft; font.pixelSize: 12 }
                        }
                        MouseArea { id: hitArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.pick(hit.modelData.key) }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ barre flottante des pages
    Barre {
        anchors.horizontalCenter: panel.horizontalCenter
        anchors.bottom: panel.bottom
        anchors.bottomMargin: 16
        z: 10
        largeurMax: panel.width - 32
        model: win.pages
        current: backend.page
        onChoisi: (key) => backend.open(key)
    }

    // ------------------------------------------------------------------ message
    Rectangle {
        id: toast
        readonly property bool shown: backend.notice.text !== undefined && backend.notice.text !== ""
        x: panel.x + (panel.width - width) / 2
        anchors.bottom: parent.bottom
        anchors.bottomMargin: shown ? 98 : -60
        z: 30
        width: toastText.implicitWidth + 44
        height: 42
        radius: 12
        color: win.popup
        border.width: 1
        border.color: backend.notice.level === "bad" ? Theme.teinte(Theme.red, 0.5)
                    : backend.notice.level === "ok" ? Theme.teinte(Theme.good, 0.45) : win.veil(0.14)
        opacity: shown ? 1 : 0
        Behavior on anchors.bottomMargin { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        Behavior on opacity { NumberAnimation { duration: Theme.duree } }
        Label { id: toastText; anchors.centerIn: parent; text: backend.notice.text || ""; font.pixelSize: 13 }
    }

    // ================================================================== pages
    // Les orbites : trois anneaux autour du cœur cyan du logo, un par mesure (du plus grand au plus petit).
    component Orbits: Item {
        id: orb
        property var rings: []          // [{ratio, alerte}], de l'extérieur vers l'intérieur
        implicitWidth: 208; implicitHeight: 208
        readonly property real c: width / 2
        Atome { anchors.centerIn: parent; vivant: win.active && !Theme.calme }
        Repeater {
            model: orb.rings
            delegate: Item {
                id: ring
                required property var modelData
                required property int index
                anchors.fill: parent
                readonly property real r: 96 - index * 24
                readonly property real sweep: 360 * Math.max(0.004, Math.min(1, modelData.ratio || 0))
                property real shown: sweep
                Behavior on shown { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } }
                readonly property color tone: modelData.alerte ? win.amber : win.accent
                readonly property real force: 1 - index * 0.24
                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: win.veil(0.09); strokeWidth: 6; fillColor: "transparent"
                        PathAngleArc { centerX: orb.c; centerY: orb.c; radiusX: ring.r; radiusY: ring.r; startAngle: 0; sweepAngle: 360 }
                    }
                    ShapePath {
                        strokeColor: Qt.rgba(ring.tone.r, ring.tone.g, ring.tone.b, ring.force)
                        strokeWidth: 6
                        fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: orb.c; centerY: orb.c; radiusX: ring.r; radiusY: ring.r; startAngle: -90; sweepAngle: ring.shown }
                    }
                }
                // point de lumière au bout de l'arc
                Rectangle {
                    readonly property real a: (ring.shown - 90) * Math.PI / 180
                    x: orb.c + ring.r * Math.cos(a) - width / 2
                    y: orb.c + ring.r * Math.sin(a) - height / 2
                    width: 10; height: 10; radius: 5
                    color: win.dark ? Theme.accentPale : "#ffffff"
                    border.width: 2
                    border.color: ring.tone
                }
            }
        }
    }

    Component {
        id: pageSysteme
        ColumnLayout {
            id: sys
            spacing: 18
            readonly property var s: win.d.systeme
            property string asking: ""
            property var m: backend.mesures()
            readonly property bool wide: width >= 700
            readonly property var mesures: [
                { label: "Stockage", m: m.disque },
                { label: "Mémoire", m: m.memoire },
                { label: "Processeur", m: m.processeur }
            ]
            Timer { interval: 2500; running: win.visible; repeat: true; onTriggered: sys.m = backend.mesures() }
            Timer { interval: 500; running: true; onTriggered: sys.m = backend.mesures() }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: hero.implicitHeight + 44
                radius: 18
                color: win.surface
                border.width: 1
                border.color: win.glassEdge
                GridLayout {
                    id: hero
                    x: 26; y: 22
                    width: parent.width - 52
                    columns: sys.wide ? 3 : 1
                    columnSpacing: 30
                    rowSpacing: 22

                    Orbits {
                        Layout.alignment: Qt.AlignHCenter | Qt.AlignVCenter
                        rings: [sys.m.disque, sys.m.memoire, sys.m.processeur]
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignVCenter
                        spacing: 0
                        Repeater {
                            model: sys.mesures
                            delegate: Item {
                                id: line
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                implicitHeight: 62
                                Rectangle { visible: line.index > 0; anchors.top: parent.top; width: parent.width; height: 1; color: win.veil(0.06) }
                                // repère : quel anneau
                                Item {
                                    id: mark
                                    width: 22; height: 22
                                    anchors.verticalCenter: parent.verticalCenter
                                    Repeater {
                                        model: 3
                                        delegate: Rectangle {
                                            required property int index
                                            anchors.centerIn: parent
                                            width: 20 - index * 7; height: width; radius: width / 2
                                            color: "transparent"
                                            border.width: index === line.index ? 2 : 1
                                            border.color: index === line.index ? (line.modelData.m.alerte ? win.amber : win.accentInk) : win.veil(0.16)
                                        }
                                    }
                                }
                                Column {
                                    anchors.left: mark.right
                                    anchors.leftMargin: 14
                                    anchors.right: value.left
                                    anchors.rightMargin: 12
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    Label { text: line.modelData.label; width: parent.width; font.weight: Font.DemiBold }
                                    Label { text: line.modelData.m.detail || ""; width: parent.width; color: win.inkSoft; font.pixelSize: 12 }
                                }
                                Label {
                                    id: value
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: line.modelData.m.pct || ""
                                    font.pixelSize: 22
                                    font.weight: Font.DemiBold
                                    color: line.modelData.m.alerte ? win.amber : win.ink
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.preferredWidth: sys.wide ? 230 : -1
                        Layout.fillWidth: !sys.wide
                        Layout.alignment: Qt.AlignVCenter
                        spacing: 6
                        Caption { text: "Cet appareil"; Layout.topMargin: 0 }
                        Label { text: (s.rows && s.rows.length) ? s.rows[0].value : ""; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Label { text: s.name || "AetherOS"; color: win.inkSoft; Layout.fillWidth: true }
                        Label {
                            text: "Allumé depuis " + ((sys.m.processeur.stats && sys.m.processeur.stats.length > 2) ? sys.m.processeur.stats[2][1] : "")
                            color: win.inkFaint; font.pixelSize: 12; Layout.fillWidth: true
                        }
                        Pill { text: "Mises à jour"; primary: true; Layout.fillWidth: true; Layout.topMargin: 10; onClicked: backend.open("maj") }
                    }
                }
            }

            // ---- disques : place prise et place libre, comme « Ce PC » sous Windows
            Caption { visible: (s.disques || []).length > 0; text: "Disques"; Layout.leftMargin: 4 }
            // un disque par tuile, à la manière de « Ce PC » : la jauge sur toute la largeur, la place libre en grand
            GridLayout {
                visible: (s.disques || []).length > 0
                Layout.fillWidth: true
                columns: sys.wide ? 2 : 1
                columnSpacing: 14
                rowSpacing: 14
                Repeater {
                    model: s.disques || []
                    delegate: Rectangle {
                        id: disque
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        implicitHeight: 138
                        radius: Theme.rayonPanneau
                        color: win.surface
                        border.width: 1
                        border.color: win.glassEdge
                        Apparition {}
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 20
                            anchors.rightMargin: 18
                            anchors.topMargin: 16
                            anchors.bottomMargin: 16
                            spacing: 0
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12
                                Glyph {
                                    d: "M4.600 4h10.800a1.600 1.600 0 0 1 1.600 1.600v8.800a1.600 1.600 0 0 1-1.600 1.600H4.600A1.600 1.600 0 0 1 3 14.400V5.600A1.600 1.600 0 0 1 4.600 4zM3 11.500h14M13.800 13.800h.1"
                                    tint: disque.modelData.systeme ? win.accentInk : win.inkSoft
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Label { text: disque.modelData.nom; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Label { visible: text !== ""; text: disque.modelData.modele; color: win.inkSoft; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true }
                                }
                                Pill { text: "Ouvrir"; onClicked: backend.ouvrirDisque(disque.modelData.chemin) }
                            }
                            Item { Layout.fillHeight: true }
                            // la jauge : cyan, rouge quand il reste moins d'un dixième
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 12
                                radius: 6
                                color: win.veil(0.1)
                                Rectangle {
                                    visible: disque.modelData.mesure
                                    width: Math.max(parent.height, parent.width * disque.modelData.ratio)
                                    height: parent.height
                                    radius: 6
                                    color: disque.modelData.plein ? win.red : win.accent
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                Layout.topMargin: 10
                                spacing: 6
                                Label {
                                    text: disque.modelData.mesure ? disque.modelData.libre + " libres" : disque.modelData.total
                                    font.pixelSize: 18
                                    font.weight: Font.DemiBold
                                    color: disque.modelData.plein ? win.red : win.ink
                                    Layout.alignment: Qt.AlignBaseline
                                }
                                Label {
                                    text: disque.modelData.mesure ? "sur " + disque.modelData.total : "ouvrez-le pour voir la place libre"
                                    color: win.inkSoft
                                    font.pixelSize: 13
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                    Layout.alignment: Qt.AlignBaseline
                                }
                                Label {
                                    visible: disque.modelData.mesure
                                    text: disque.modelData.pris + " utilisés"
                                    color: win.inkSoft
                                    font.pixelSize: 13
                                    Layout.alignment: Qt.AlignBaseline
                                }
                            }
                        }
                    }
                }
            }

            Caption { text: "Matériel"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: (s.rows || []).slice(1)
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.label
                        last: index === (s.rows || []).length - 2
                        implicitHeight: 54
                        Label { text: modelData.value; color: win.inkSoft; font.pixelSize: 13; Layout.maximumWidth: sys.wide ? 520 : 260; horizontalAlignment: Text.AlignRight }
                    }
                }
            }

            Caption { visible: heureCarte.visible; text: "Date, heure et région"; Layout.leftMargin: 4 }
            Card {
                id: heureCarte
                readonly property var h: s.heure || ({})
                readonly property var reg: s.region || ({})
                // continent choisi à la main, tant que la ville n'est pas encore prise ; -1 : celui du système
                property int continent: -1
                readonly property int continentMontre: continent >= 0 ? continent : (h.continent === undefined ? -1 : h.continent)
                onHChanged: continent = -1
                visible: h.possible === true || reg.possible === true
                SettingRow {
                    visible: heureCarte.h.possible === true && heureCarte.h.autoPossible === true
                    title: "Heure automatique"
                    sub: "L'horloge se règle automatiquement par Internet"
                    glyph: "M10 2.800a7.200 7.200 0 1 0 0 14.400 7.200 7.200 0 0 0 0-14.400zM10 6v4.200l2.800 1.700"
                    Toggle { on: heureCarte.h.auto === true; onToggled: value => backend.setHeureAuto(value) }
                }
                SettingRow {
                    id: heureMain
                    // l'horloge se règle à la main seulement quand elle ne se règle plus toute seule
                    visible: heureCarte.h.possible === true && heureCarte.h.auto !== true
                    title: "Date et heure"
                    sub: "Écrites comme 07/12/2026 et 15:02"
                    function remplir() { var n = new Date(); jourMain.text = Qt.formatDate(n, "dd/MM/yyyy"); heureMainChamp.text = Qt.formatTime(n, "HH:mm") }
                    onVisibleChanged: if (visible) remplir()
                    Component.onCompleted: remplir()
                    Field { id: jourMain; implicitWidth: 118; placeholderText: "jj/mm/aaaa"; onAccepted: heureMainChamp.forceActiveFocus() }
                    Field { id: heureMainChamp; implicitWidth: 76; placeholderText: "hh:mm"; onAccepted: backend.setHeure(jourMain.text, text) }
                    Pill { text: "Régler"; onClicked: backend.setHeure(jourMain.text, heureMainChamp.text) }
                }
                SettingRow {
                    visible: heureCarte.h.possible === true
                    last: heureCarte.reg.possible !== true
                    title: "Fuseau horaire"
                    sub: heureCarte.continent >= 0 ? "Choisissez la ville la plus proche" : "L'heure d'été et l'heure d'hiver suivent automatiquement"
                    Choice {
                        implicitWidth: 150
                        model: heureCarte.h.continents || []
                        current: heureCarte.continentMontre
                        onPicked: index => heureCarte.continent = index === heureCarte.h.continent ? -1 : index
                    }
                    Choice {
                        id: villeChoix
                        readonly property var villes: (heureCarte.h.villes || [])[heureCarte.continentMontre] || []
                        implicitWidth: 210
                        model: villes
                        current: heureCarte.continent >= 0 ? -1 : (heureCarte.h.ville === undefined ? -1 : heureCarte.h.ville)
                        onPicked: index => backend.setFuseau(villes[index].code)
                    }
                }
                SettingRow {
                    visible: heureCarte.reg.possible === true
                    last: true
                    title: "Région"
                    sub: heureCarte.reg.enAttente === true ? "Prise en compte à la prochaine ouverture de session"
                                                           : "Format des dates, des nombres et de la monnaie"
                    Choice {
                        model: heureCarte.reg.options || []
                        current: heureCarte.reg.courante || 0
                        onPicked: index => backend.setRegion(index)
                    }
                }
            }

            Caption { visible: defautsCarte.visible; text: "Applications par défaut"; Layout.leftMargin: 4 }
            Card {
                id: defautsCarte
                readonly property var roles: (s.defauts || []).filter(r => r.options.length > 0)
                visible: roles.length > 0
                Repeater {
                    model: defautsCarte.roles
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        last: index === defautsCarte.roles.length - 1
                        title: modelData.nom
                        sub: modelData.detail
                        // une seule application capable : on la nomme, il n'y a rien à choisir
                        Label { visible: modelData.options.length === 1; text: modelData.options[0].label; color: win.inkSoft; font.pixelSize: 13 }
                        Choice {
                            visible: modelData.options.length > 1
                            implicitWidth: 250
                            model: modelData.options
                            current: modelData.courante
                            invite: "Choisir"
                            onPicked: i => backend.setDefaut(modelData.cle, i)
                        }
                    }
                }
            }

            Caption { visible: s.windows === true; text: "Double démarrage"; Layout.leftMargin: 4 }
            Card {
                visible: s.windows === true
                SettingRow {
                    implicitHeight: 84
                    title: "Windows est installé sur cet appareil"
                    sub: asking === "windows" ? "L'appareil redémarre tout de suite sous Windows : enregistrez votre travail avant. Les applications ouvertes seront fermées."
                                              : "Pour les jeux dont l'anti-triche refuse Linux. Au redémarrage suivant, vous revenez sur AetherOS."
                    glyph: "M3.200 4.800l5.800-.8v5.600H3.200zM10.200 3.800l6.600-1v6.800h-6.600zM3.200 10.800H9v5.600l-5.800-.8zM10.200 10.800h6.600v6.800l-6.600-1z"
                    Pill { visible: asking !== "windows"; text: "Redémarrer sous Windows"; onClicked: asking = "windows" }
                    Pill { visible: asking === "windows"; text: "Annuler"; onClicked: asking = "" }
                    Pill { visible: asking === "windows"; text: "Redémarrer"; primary: true; onClicked: { asking = ""; backend.restartToWindows() } }
                }
                SettingRow {
                    title: "Bouton de retour, côté Windows"
                    sub: "Un fichier à poser sur le bureau de Windows : un double-clic redémarre sur AetherOS"
                    Pill { text: "Obtenir le fichier"; onClicked: backend.exportWindowsTool() }
                }
                SettingRow {
                    last: true
                    implicitHeight: 84
                    title: "Désinstaller AetherOS"
                    sub: "Se fait depuis Windows, avec un outil qui ne connaît que cette installation : il montre ce qu'il va supprimer, attend votre accord, puis rend la place à Windows."
                    Pill { text: "Obtenir l'outil"; onClicked: backend.exportUninstallTool() }
                }
            }
        }
    }

    Component {
        id: pageAffichage
        ColumnLayout {
            id: pageEcrans
            spacing: 18
            readonly property var outs: win.d.affichage.outputs || []
            readonly property var ecrans: win.d.affichage.ecrans || []       // allumés, avec leur place
            readonly property var eteints: win.d.affichage.eteints || []
            // l'écran dont on voit les réglages : celui qu'on a touché dans le plan, sinon le principal
            property string touche: ""
            readonly property string choisi: {
                if (ecrans.some(e => e.name === touche)) return touche
                var p = ecrans.filter(e => e.principal)
                return p.length ? p[0].name : ecrans.length ? ecrans[0].name : ""
            }
            readonly property var montres: ecrans.length > 1 ? outs.filter(o => o.name === choisi) : outs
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
                color: Theme.teinte(Theme.accent, 0.09)
                border.width: 1
                border.color: Theme.teinte(Theme.accent, 0.4)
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
            // ---- disposition : le plan du bureau, où l'on pose les écrans comme ils sont sur la table
            Caption { visible: ecrans.length > 1; text: "Disposition"; Layout.leftMargin: 4 }
            Card {
                visible: ecrans.length > 1
                Item {
                    id: plan
                    Layout.fillWidth: true
                    implicitHeight: 236
                    readonly property real large: Math.max(1, Math.max.apply(null, ecrans.map(e => e.x + e.w)))
                    readonly property real haut: Math.max(1, Math.max.apply(null, ecrans.map(e => e.y + e.h)))
                    readonly property real k: Math.min((width - 120) / large, (height - 64) / haut)
                    readonly property real ox: (width - large * k) / 2
                    readonly property real oy: (height - haut * k) / 2
                    readonly property string choisi: pageEcrans.choisi
                    function toucher(nom) { pageEcrans.touche = nom }
                    Repeater {
                        model: ecrans
                        delegate: Rectangle {
                            id: ecran
                            required property var modelData
                            readonly property real px: plan.ox + modelData.x * plan.k + 2
                            readonly property real py: plan.oy + modelData.y * plan.k + 2
                            x: px; y: py
                            z: prise.active ? 2 : 1
                            width: modelData.w * plan.k - 4
                            height: modelData.h * plan.k - 4
                            radius: 9
                            readonly property bool choisi: modelData.name === plan.choisi
                            color: prise.active ? Qt.tint(win.popup, Theme.teinte(Theme.accent, 0.22))     // opaque : il passe devant les autres
                                 : choisi ? Theme.teinte(Theme.accent, 0.12) : win.veil(survol.hovered ? 0.09 : 0.055)
                            border.width: 1
                            border.color: prise.active || choisi ? win.accentInk : win.veil(survol.hovered || activeFocus ? 0.34 : 0.2)
                            Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
                            Lisere { force: ecran.choisi ? 1 : 0; halo: false; teinte: win.accent }
                            activeFocusOnTab: true
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: modelData.label
                            Accessible.checked: choisi
                            Keys.onReturnPressed: plan.toucher(modelData.name)
                            Keys.onSpacePressed: plan.toucher(modelData.name)
                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 12
                                spacing: 2
                                Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: ecran.modelData.label; font.pixelSize: 13; font.weight: Font.DemiBold }
                                Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: ecran.modelData.definition; font.pixelSize: 11; color: win.inkSoft }
                                Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; visible: ecran.modelData.principal; text: "Principal"; font.pixelSize: 11; color: win.inkSoft }
                            }
                            HoverHandler { id: survol; cursorShape: prise.active ? Qt.ClosedHandCursor : Qt.PointingHandCursor }
                            TapHandler { onTapped: plan.toucher(ecran.modelData.name) }
                            DragHandler {
                                id: prise
                                target: ecran
                                onActiveChanged: if (active) plan.toucher(ecran.modelData.name); else {
                                    var lx = (ecran.x - 2 - plan.ox) / plan.k, ly = (ecran.y - 2 - plan.oy) / plan.k
                                    ecran.x = Qt.binding(() => ecran.px); ecran.y = Qt.binding(() => ecran.py)
                                    backend.placerEcran(ecran.modelData.name, lx, ly)
                                }
                            }
                        }
                    }
                }
                Rectangle { Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; implicitHeight: 1; color: win.veil(0.06) }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    Layout.rightMargin: 14
                    Layout.preferredHeight: 60
                    spacing: 10
                    Label {
                        Layout.fillWidth: true
                        text: win.d.affichage.attente ? "Nouvelle disposition, pas encore appliquée."
                                                      : "Cliquez sur un écran pour voir ses réglages, faites-le glisser pour le placer."
                        color: win.d.affichage.attente ? win.ink : win.inkSoft
                        font.pixelSize: 13
                    }
                    Pill { visible: win.d.affichage.attente === true; text: "Annuler"; onClicked: backend.annulerDisposition() }
                    Pill { visible: win.d.affichage.attente === true; text: "Appliquer"; primary: true; onClicked: backend.appliquerDisposition() }
                }
                Rectangle { visible: passageLigne.visible; Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; implicitHeight: 1; color: win.veil(0.06) }
                SettingRow {
                    id: passageLigne
                    readonly property var r: win.d.affichage.passage || ({})
                    visible: r.possible === true
                    last: true
                    title: "Passage de la souris entre les écrans"
                    sub: "Elle passe à l'écran voisin même là où leurs bords ne se touchent pas"
                    glyph: "M3 10h9M9.200 6.800l3.200 3.200-3.200 3.200M15.500 4.500v11"
                    Toggle { on: passageLigne.r.actif === true; onToggled: value => backend.setPassage(value) }
                }
            }
            Repeater {
                model: montres
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: outs.length + eteints.length > 1 ? modelData.label : "Écran"; Layout.leftMargin: 4 }
                    Card {
                        SettingRow {
                            title: "Définition"
                            sub: "Le nombre de points affichés ; la plus élevée est la plus nette"
                            glyph: "M5 4.2h10a2 2 0 0 1 2 2v5.4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM7.4 16.6h5.200M10 13.600v3"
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
                            title: "Taille des éléments"
                            sub: "Agrandit le texte et les fenêtres sur les écrans très fins"
                            glyph: "M3.5 16.5l4-11 4 11M5 12.8h5M12.5 16.5l2.4-6.4 2.4 6.4M13.4 14.4h3"
                            Choice {
                                model: modelData.scales
                                current: modelData.scaleIndex
                                onPicked: index => backend.setScale(modelData.name, modelData.scales[index].value)
                            }
                        }
                        SettingRow {
                            last: !(modelData.vrr.length > 0 || modelData.hdrPossible || ecrans.length > 1)
                            title: "Orientation"
                            sub: "Pour un écran posé debout ou retourné"
                            glyph: "M4.6 10a5.4 5.4 0 1 0 1.700-3.900M4.600 3.400v3h3"
                            Choice {
                                implicitWidth: 250
                                model: modelData.orientations
                                current: modelData.orientationIndex
                                onPicked: index => backend.setOrientation(modelData.name, modelData.orientations[index].key)
                            }
                        }
                        SettingRow {
                            visible: modelData.vrr.length > 0
                            last: !(modelData.hdrPossible || ecrans.length > 1)
                            title: "Fréquence variable"
                            sub: "L'écran suit le rythme du jeu (FreeSync, G-Sync) : moins de déchirures"
                            glyph: "M3 12.500c2-5.500 3.500-5.500 5 0s3 5.500 5 0 2.500-4 4-4"
                            Choice {
                                implicitWidth: 250
                                model: modelData.vrr
                                current: modelData.vrrIndex
                                onPicked: index => backend.setVrr(modelData.name, modelData.vrr[index].key)
                            }
                        }
                        SettingRow {
                            visible: modelData.hdrPossible
                            last: ecrans.length < 2 && !modelData.calibrage
                            title: "HDR"
                            sub: "Des lumières plus vives et des noirs plus profonds, dans les jeux et les films prévus pour"
                            glyph: "M10 5.400a4.600 4.600 0 1 0 0 9.200a4.600 4.600 0 1 0 0-9.200zM10 2.200v1.400M10 16.400v1.400M2.200 10h1.400M16.400 10h1.400"
                            Toggle { on: modelData.hdr; onToggled: value => backend.setHdr(modelData.name, value) }
                        }
                        // calibrage HDR : les limites de l'écran, corrigées à la main, et le contenu qui n'est pas en HDR.
                        // Chaque curseur agit quand on le lâche.
                        SettingRow {
                            readonly property var c: modelData.calibrage || ({})
                            visible: !!modelData.calibrage
                            title: "Luminosité maximale"
                            sub: "Le plus fort que cet écran sait afficher" + (c.picAnnonce ? ". Il annonce " + c.picAnnonce + " nits" : ". Il n'annonce rien : voyez sa fiche technique")
                            Label { Layout.preferredWidth: 72; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: Math.round(hdrPic.value) + " nits" }
                            Level {
                                id: hdrPic
                                implicitWidth: 190
                                from: 100; to: Math.max(2000, modelData.calibrage ? modelData.calibrage.pic : 0); stepSize: 10
                                value: modelData.calibrage ? modelData.calibrage.pic : 400
                                onPressedChanged: if (!pressed && modelData.calibrage && Math.round(value) !== modelData.calibrage.pic) backend.setCalibrageHdr(modelData.name, { pic: Math.round(value) })
                            }
                        }
                        SettingRow {
                            visible: !!modelData.calibrage
                            title: "Noir le plus profond"
                            sub: "Proche de zéro sur un écran OLED, plus haut sur les autres"
                            Label { Layout.preferredWidth: 72; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: hdrNoir.value.toFixed(3).replace(".", ",") + " nit" }
                            Level {
                                id: hdrNoir
                                implicitWidth: 190
                                from: 0; to: 1; stepSize: 0.005
                                value: modelData.calibrage ? Math.min(1, modelData.calibrage.noir) : 0
                                onPressedChanged: if (!pressed && modelData.calibrage && Math.abs(value - modelData.calibrage.noir) > 0.002) backend.setCalibrageHdr(modelData.name, { noir: Math.round(value * 1000) / 1000 })
                            }
                        }
                        SettingRow {
                            visible: !!modelData.calibrage
                            title: "Luminosité du contenu normal"
                            sub: "Le bureau et tout ce qui n'est pas en HDR"
                            Label { Layout.preferredWidth: 72; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: Math.round(hdrSdr.value) + " nits" }
                            Level {
                                id: hdrSdr
                                implicitWidth: 190
                                from: 50; to: 600; stepSize: 5
                                value: modelData.calibrage ? Math.min(600, modelData.calibrage.sdr) : 200
                                onPressedChanged: if (!pressed && modelData.calibrage && Math.round(value) !== modelData.calibrage.sdr) backend.setCalibrageHdr(modelData.name, { sdr: Math.round(value) })
                            }
                        }
                        SettingRow {
                            visible: !!modelData.calibrage
                            title: "Couleurs du contenu normal"
                            sub: "Fidèles à gauche, plus vives vers la droite"
                            Label { Layout.preferredWidth: 72; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: Math.round(hdrCouleurs.value) + " %" }
                            Level {
                                id: hdrCouleurs
                                implicitWidth: 190
                                from: 0; to: 100; stepSize: 1
                                value: modelData.calibrage ? modelData.calibrage.couleurs : 0
                                onPressedChanged: if (!pressed && modelData.calibrage && Math.round(value) !== modelData.calibrage.couleurs) backend.setCalibrageHdr(modelData.name, { couleurs: Math.round(value) })
                            }
                        }
                        SettingRow {
                            visible: !!modelData.calibrage
                            last: ecrans.length < 2
                            title: "Calibrage HDR"
                            sub: "La mire trouve la luminosité maximale à l'œil"
                            Pill { visible: !!modelData.calibrage && modelData.calibrage.corrige; text: "Valeurs de l'écran"; onClicked: backend.reinitCalibrageHdr(modelData.name) }
                            Pill { objectName: "mireHdr"; text: "Mire"; onClicked: backend.mireHdr(modelData.name) }
                            Pill { text: "Importer"; onClicked: backend.importerCalibrageHdr(modelData.name) }
                            Pill { text: "Exporter"; onClicked: backend.exporterCalibrageHdr(modelData.name) }
                        }
                        SettingRow {
                            visible: ecrans.length > 1
                            title: "Écran principal"
                            sub: "Il porte la barre, et les jeux s'y ouvrent"
                            glyph: "M10 3.200l2 4.200 4.600.6-3.400 3.200.9 4.600L10 13.500l-4.100 2.300.9-4.600L3.400 8l4.600-.6z"
                            Toggle { on: modelData.principal; onToggled: value => { if (value) backend.setPrincipal(modelData.name) } }
                        }
                        SettingRow {
                            visible: ecrans.length > 1
                            last: true
                            title: "Utiliser cet écran"
                            sub: "Éteint ici, il reste branché et se rallume d'un clic"
                            glyph: "M10 3v6.200M6.300 5.600a5.600 5.600 0 1 0 7.400 0"
                            Toggle { on: true; onToggled: value => backend.setEcranActif(modelData.name, value) }
                        }
                    }
                }
            }
            // écrans branchés mais éteints
            Repeater {
                model: eteints
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: modelData.label; Layout.leftMargin: 4 }
                    Card {
                        SettingRow {
                            last: true
                            title: "Utiliser cet écran"
                            sub: "Branché, mais éteint pour le moment"
                            glyph: "M10 3v6.200M6.300 5.600a5.600 5.600 0 1 0 7.400 0"
                            Toggle { on: false; onToggled: value => backend.setEcranActif(modelData.name, value) }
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
                  glyph: "M4.300 8h2l3.300-2.700a.6.6 0 0 1 1 .5v8.400a.6.6 0 0 1-1 .5L6.300 12h-2a.8.8 0 0 1-.8-.8V8.800a.8.8 0 0 1 .8-.8zM13.300 7.600a3.400 3.400 0 0 1 0 4.800M15.400 5.600a6.200 6.200 0 0 1 0 8.800" },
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
                                glyphTint: modelData.isDefault ? win.accentInk : win.inkSoft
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
                                IconButton {
                                    glyph: modelData.mute ? "M4.300 8h2l3.300-2.700a.6.6 0 0 1 1 .5v8.400a.6.6 0 0 1-1 .5L6.300 12h-2a.8.8 0 0 1-.8-.8V8.800a.8.8 0 0 1 .8-.8zM13.400 8l3.600 4M17 8l-3.600 4" : "M4.300 8h2l3.300-2.700a.6.6 0 0 1 1 .5v8.400a.6.6 0 0 1-1 .5L6.300 12h-2a.8.8 0 0 1-.8-.8V8.800a.8.8 0 0 1 .8-.8zM13.300 7.600a3.400 3.400 0 0 1 0 4.800M15.400 5.600a6.200 6.200 0 0 1 0 8.800"
                                    tint: modelData.mute ? win.red : win.inkSoft
                                    hint: modelData.mute ? "Rétablir le son" : "Couper le son"
                                    onClicked: backend.setMute(group.modelData.kind, modelData.name, !modelData.mute)
                                }
                            }
                        }
                        Empty { visible: group.modelData.items.length === 0; text: win.loading ? "Lecture des périphériques…" : group.modelData.none }
                    }
                }
            }
            // chaque application sur la sortie voulue (casque, enceintes, canaux d'une carte son de diffusion)
            Caption { text: "Applications"; Layout.leftMargin: 4 }
            Card {
                id: applisSon
                readonly property var applis: win.d.son.applis || []
                Repeater {
                    model: applisSon.applis
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.nom
                        sub: modelData.titre
                        last: index === applisSon.applis.length - 1
                        Choice {
                            implicitWidth: 260
                            model: win.d.son.sorties || []
                            current: modelData.sortie
                            onPicked: i => backend.setSortieAppli(modelData.id, win.d.son.sinks[i].name)
                        }
                    }
                }
                Empty { visible: applisSon.applis.length === 0; text: win.loading ? "Lecture…" : "Une application apparaît ici dès qu'elle joue du son : vous choisissez alors sa sortie." }
            }
        }
    }

    Component {
        id: pageReseau
        ColumnLayout {
            id: reseauPage
            spacing: 18
            readonly property var r: win.d.reseau
            readonly property var devices: r.devices || []
            readonly property var networks: r.networks || []
            readonly property var vpns: r.vpns || []
            property string adresseDe: ""           // appareil dont la ligne « adresse » est ouverte
            property string asking: ""
            Timer { running: true; interval: 12000; repeat: true; onTriggered: backend.refresh("reseau") }
            Caption { text: "Connexions"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: devices
                    delegate: ColumnLayout {
                        id: appareil
                        required property var modelData
                        required property int index
                        // la ligne « adresse » de cet appareil est ouverte
                        readonly property bool ouvert: reseauPage.adresseDe === modelData.device
                        readonly property var adr: modelData.adresse || ({})
                        Layout.fillWidth: true
                        spacing: 0
                        SettingRow {
                            title: appareil.modelData.title
                            sub: appareil.modelData.sub
                            glyph: appareil.modelData.wifi ? "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"
                                                  : "M5.500 3.600h9a1.500 1.500 0 0 1 1.500 1.500v4.200a1.500 1.500 0 0 1-1.500 1.500h-9A1.500 1.500 0 0 1 4 9.300V5.100a1.500 1.500 0 0 1 1.500-1.500zM7.200 10.800v1.400a1.200 1.200 0 0 0 1.200 1.200h3.200a1.200 1.200 0 0 0 1.200-1.200v-1.400M10 13.400v3.200"
                            glyphTint: appareil.modelData.connected ? win.accentInk : win.inkSoft
                            last: appareil.index === devices.length - 1 && !r.hasWifi && !appareil.ouvert
                            Label { visible: appareil.modelData.connected; text: appareil.modelData.connection; color: win.inkSoft; font.pixelSize: 12 }
                            Pill {
                                visible: appareil.modelData.connected && appareil.modelData.connection !== ""
                                text: appareil.ouvert ? "Fermer" : "Adresse"
                                onClicked: reseauPage.adresseDe = appareil.ouvert ? "" : appareil.modelData.device
                            }
                        }
                        // Adresse fixe : préremplie avec ce que la box a donné, pour n'avoir qu'à valider
                        SettingRow {
                            visible: appareil.ouvert
                            implicitHeight: 128
                            last: appareil.index === devices.length - 1 && !r.hasWifi
                            title: appareil.adr.fixe === true ? "Adresse fixe" : "Adresse donnée par la box"
                            sub: appareil.adr.fixe === true ? "Cet appareil garde cette adresse sur ce réseau"
                                                             : "« Fixer » : elle ne changera plus"
                            onVisibleChanged: if (visible) { adrChamp.text = (appareil.adr.adresse || "").replace("/24", ""); boxChamp.text = appareil.adr.passerelle || ""; dnsChamp.text = appareil.adr.dns || "" }
                            GridLayout {
                                columns: 3
                                rowSpacing: 5
                                columnSpacing: 8
                                // le nom de chaque case reste écrit au-dessus : une case préremplie n'a plus son invite
                                Label { text: "Adresse de l'appareil"; color: win.inkSoft; font.pixelSize: 11 }
                                Label { text: "Box (passerelle)"; color: win.inkSoft; font.pixelSize: 11 }
                                Label { text: "DNS (facultatif)"; color: win.inkSoft; font.pixelSize: 11 }
                                Field { id: adrChamp; implicitWidth: 150; placeholderText: "192.168.1.50"; onAccepted: boxChamp.forceActiveFocus() }
                                Field { id: boxChamp; implicitWidth: 150; placeholderText: "192.168.1.1"; onAccepted: dnsChamp.forceActiveFocus() }
                                Field { id: dnsChamp; implicitWidth: 170; placeholderText: "celui de la box"; onAccepted: fixer.clicked() }
                                Item { Layout.columnSpan: 3; Layout.fillWidth: true; implicitHeight: 36
                                    RowLayout {
                                        anchors.right: parent.right
                                        spacing: 8
                                        Pill { visible: appareil.adr.fixe === true; text: "Automatique"; onClicked: { reseauPage.adresseDe = ""; backend.setAdresseAuto(appareil.modelData.connection) } }
                                        Pill { id: fixer; primary: true; text: appareil.adr.fixe === true ? "Appliquer" : "Fixer"
                                               onClicked: backend.setAdresseFixe(appareil.modelData.connection, adrChamp.text, boxChamp.text, dnsChamp.text) }
                                    }
                                }
                            }
                        }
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
                        id: reseauLigne
                        required property var modelData
                        required property int index
                        title: modelData.ssid
                        sub: (modelData.active ? "Connecté · " : "") + (modelData.secure ? "Protégé" : "Ouvert") + " · signal " + modelData.signal + " %"
                        glyph: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"
                        glyphTint: modelData.active ? win.accentInk : win.inkSoft
                        Pill {
                            visible: !modelData.active
                            text: "Se connecter"
                            onClicked: {
                                // réseau protégé jamais rejoint : son mot de passe se donne dans le formulaire de verre
                                if (modelData.secure && !modelData.connu) cleWifi.demander(modelData.ssid, modelData.signal)
                                else backend.connectWifi(modelData.ssid)
                            }
                        }
                    }
                }
                Empty { visible: networks.length === 0; text: win.loading ? "Recherche des réseaux…" : "Aucun réseau à portée." }
                SettingRow {
                    last: true
                    title: "Réseau masqué"
                    sub: "Un réseau qui ne donne pas son nom : il faut le connaître"
                    Pill { text: "Rejoindre"; onClicked: cleWifi.demander("", 0) }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 4
                Caption { text: "VPN"; Layout.fillWidth: true }
                Pill { text: "Ajouter un VPN"; onClicked: backend.importVpn() }
            }
            Card {
                Repeater {
                    model: vpns
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        last: index === vpns.length - 1
                        title: modelData.nom
                        sub: asking === modelData.nom ? "Ce VPN sera retiré de cet appareil. Le fichier du fournisseur n'est pas touché."
                                                      : modelData.genre + (modelData.actif ? " · connecté" : "")
                        glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
                        glyphTint: modelData.actif ? win.accentInk : win.inkSoft
                        Pill { visible: asking !== modelData.nom && !modelData.actif; text: "Retirer"; onClicked: asking = modelData.nom }
                        Pill { visible: asking === modelData.nom; text: "Annuler"; onClicked: asking = "" }
                        Pill { visible: asking === modelData.nom; text: "Retirer"; danger: true; onClicked: { asking = ""; backend.removeVpn(modelData.nom) } }
                        Toggle { visible: asking !== modelData.nom; on: modelData.actif === true; onToggled: value => backend.setVpn(modelData.nom, value) }
                    }
                }
                SettingRow {
                    visible: vpns.length === 0
                    last: true
                    title: "Aucun VPN pour le moment"
                    sub: "« Ajouter un VPN » prend le fichier donné par le fournisseur (WireGuard .conf ou OpenVPN .ovpn). Proton VPN a aussi son application, dans le Magasin."
                }
            }
            Connexion {
                id: cleWifi
                property string reseau: ""
                function demander(ssid, signal) {
                    reseau = ssid
                    titre = ssid !== "" ? "Rejoindre « " + ssid + " »" : "Rejoindre un réseau masqué"
                    detail = ssid !== "" ? "Réseau protégé · signal " + signal + " %" : "Son nom exact, puis son mot de passe"
                    ouvrir()
                }
                trace: "M2.8 8.2a10.5 10.5 0 0 1 14.4 0M5.3 10.9a6.8 6.8 0 0 1 9.4 0M7.8 13.5a3.2 3.2 0 0 1 4.4 0M10 16v.3"
                avecIdentifiant: reseau === ""
                inviteIdentifiant: "Nom du réseau"
                inviteSecret: "Mot de passe du réseau"
                minimum: 5
                onValide: (identifiant, secret) => {
                    if (reseau !== "") backend.connectWifiSecret(reseau, secret)
                    else backend.connectWifiHidden(identifiant, secret)
                }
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
                    glyphTint: b.on ? win.accentInk : win.inkSoft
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
                        glyphTint: modelData.connected ? win.accentInk : win.inkSoft
                        glyph: modelData.phone ? "M7.200 2.800h5.600a1.600 1.600 0 0 1 1.600 1.600v11.200a1.600 1.600 0 0 1-1.600 1.600H7.200a1.600 1.600 0 0 1-1.600-1.600V4.400a1.600 1.600 0 0 1 1.600-1.600zM9.200 14.700h1.600" : "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7"
                        last: index === devices.length - 1
                        Choice {
                            visible: modelData.connected && modelData.profiles.length > 1
                            implicitWidth: 290
                            model: modelData.profiles
                            current: modelData.profileIndex
                            onPicked: index => backend.setCardProfile(modelData.card, modelData.profiles[index].id)
                        }
                        Pill {
                            text: modelData.connected ? "Déconnecter" : "Connecter"
                            onClicked: backend.setBluetoothDevice(modelData.mac, !modelData.connected)
                        }
                    }
                }
                Empty { visible: devices.length === 0; text: "Aucun appareil enregistré." }
            }
            Caption { visible: b.present === true; text: "Téléphone"; Layout.leftMargin: 4 }
            Card {
                visible: b.present === true
                SettingRow {
                    title: "Le son du téléphone sur ce PC"
                    sub: "Reliez votre téléphone en Bluetooth : sa musique passe par la sortie audio du PC"
                    glyph: "M7.200 2.800h5.600a1.600 1.600 0 0 1 1.600 1.600v11.200a1.600 1.600 0 0 1-1.600 1.600H7.200a1.600 1.600 0 0 1-1.600-1.600V4.400a1.600 1.600 0 0 1 1.600-1.600zM9.200 14.700h1.600"
                }
                SettingRow {
                    last: true
                    title: "Appels avec le casque et le micro du PC"
                    sub: "Une notification propose de décrocher ; la voix arrive dans votre casque et le micro du PC est transmis"
                    glyph: "M10 2.8a2.4 2.4 0 0 1 2.4 2.4v4.2a2.4 2.4 0 0 1-4.8 0V5.2A2.4 2.4 0 0 1 10 2.8zM5 9.6a5 5 0 0 0 10 0M10 14.6v2.6"
                }
            }
            // ajout d'un appareil : recherche de dix secondes, puis association d'un clic
            Caption { visible: b.on === true; text: "Ajouter un appareil"; Layout.leftMargin: 4 }
            Card {
                id: ajoutBt
                readonly property var proches: b.proches || []
                visible: b.on === true
                SettingRow {
                    last: ajoutBt.proches.length === 0
                    title: b.recherche === true ? "Recherche en cours…" : "Chercher les appareils à portée"
                    sub: "Mettez d'abord l'appareil en mode association (souvent un appui long sur son bouton)"
                    glyph: "M9 3.400a5.600 5.600 0 1 0 0 11.200a5.600 5.600 0 1 0 0-11.200zM13.200 13.200l3.600 3.600"
                    glyphTint: b.recherche === true ? win.accentInk : win.inkSoft
                    Pill { text: b.cherche === true ? "Chercher encore" : "Chercher"; primary: b.cherche !== true; enabled: b.recherche !== true; onClicked: backend.chercherBluetooth() }
                }
                Repeater {
                    model: ajoutBt.proches
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        sub: "À portée"
                        glyph: "M6 6.5l8 7-4 3.3V3.2l4 3.3-8 7"
                        last: index === ajoutBt.proches.length - 1
                        Pill { text: "Associer"; primary: true; onClicked: backend.associerBluetooth(modelData.mac, modelData.name) }
                    }
                }
                Empty { visible: b.cherche === true && b.recherche !== true && ajoutBt.proches.length === 0; text: "Aucun nouvel appareil trouvé." }
            }
        }
    }

    Component {
        id: pageApparence
        ColumnLayout {
            spacing: 18
            readonly property var a: win.d.apparence
            Caption { text: "Thème"; Layout.leftMargin: 4 }
            RowLayout {
                Layout.fillWidth: true
                spacing: 14
                Repeater {
                    model: [
                        { key: "sombre", title: "Sombre", bg: "#07080b", card: "#15171c", line: "#f5f5f7" },
                        { key: "clair", title: "Clair", bg: "#f3f4f6", card: "#ffffff", line: "#1d1d1f" }
                    ]
                    delegate: Item {
                        id: mode
                        required property var modelData
                        readonly property bool chosen: a.theme === modelData.key
                        Layout.preferredWidth: 220
                        implicitHeight: 168
                        activeFocusOnTab: true
                        Keys.onReturnPressed: backend.setTheme(modelData.key)
                        Keys.onSpacePressed: backend.setTheme(modelData.key)
                        Rectangle {
                            id: sample
                            width: parent.width; height: 132
                            radius: 14
                            color: mode.modelData.bg
                            border.width: mode.chosen || mode.activeFocus ? 2 : 1
                            border.color: mode.chosen ? win.accentInk : mode.activeFocus ? win.ink : win.veil(0.14)
                            Rectangle {
                                x: 22; y: 20; width: 120; height: 76; radius: Theme.rayonDedans(sample.radius, y, 9)
                                color: mode.modelData.card
                                border.width: 1
                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.25)
                                Rectangle { x: 12; y: 14; width: 54; height: 5; radius: 2.5; color: mode.modelData.line; opacity: 0.85 }
                                Rectangle { x: 12; y: 27; width: 84; height: 4; radius: 2; color: mode.modelData.line; opacity: 0.3 }
                                Rectangle { x: 12; y: 37; width: 66; height: 4; radius: 2; color: mode.modelData.line; opacity: 0.3 }
                                Rectangle { x: 72; y: 52; width: 36; height: 13; radius: 6.5; color: win.accent }
                            }
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: 108; width: 92; height: 14; radius: 7
                                color: mode.modelData.card
                                border.width: 1
                                border.color: Qt.rgba(0.5, 0.5, 0.5, 0.25)
                            }
                        }
                        Label {
                            y: 142
                            width: parent.width
                            text: mode.modelData.title
                            horizontalAlignment: Text.AlignHCenter
                            color: mode.chosen ? win.ink : win.inkSoft
                            font.weight: mode.chosen ? Font.DemiBold : Font.Normal
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.setTheme(mode.modelData.key) }
                    }
                }
                Item { Layout.fillWidth: true }
            }
            Caption { text: "Couleur d'accent"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    last: true
                    title: a.accentFond ? "Du fond d'écran" : "Accent"
                    sub: ""
                    Repeater {
                        model: ["#00c2ff", "#4c8dff", "#9a7bff", "#ff6ba6", "#ff5c5c", "#ff9f43", "#f5c56b", "#4ade9c", "#9aa0a6"]
                        delegate: Item {
                            id: sw
                            required property string modelData
                            readonly property bool chosen: !a.accentFond && (a.accent || "").toLowerCase() === modelData
                            implicitWidth: 26; implicitHeight: 26
                            activeFocusOnTab: true
                            Keys.onSpacePressed: backend.setAccent(modelData)
                            Rectangle {
                                anchors.centerIn: parent
                                width: 22; height: 22; radius: 11
                                color: sw.modelData
                                border.width: sw.chosen || sw.activeFocus ? 2 : 0
                                border.color: win.ink
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.setAccent(sw.modelData) }
                            ToolTip.visible: swHover.hovered
                            ToolTip.delay: 600
                            ToolTip.text: sw.modelData === "#00c2ff" ? "Cyan AetherOS (par défaut)" : sw.modelData
                            HoverHandler { id: swHover }
                        }
                    }
                    Pill { text: "Du fond d'écran"; primary: a.accentFond === true; onClicked: backend.setAccent("fond") }
                }
            }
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
                        Rectangle { width: 176; height: 104; radius: 11; color: win.veil(0.05) }
                        MultiEffect { width: 176; height: 104; source: picture; maskEnabled: true; maskSource: shape }
                        Rectangle {
                            width: 176; height: 104; radius: 11
                            color: "transparent"
                            border.width: tile.chosen || tile.activeFocus ? 2 : 1
                            border.color: tile.chosen ? win.accentInk : tile.activeFocus ? win.ink : win.hairline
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
            Caption { text: "Mes styles"; Layout.leftMargin: 4; Layout.topMargin: 10 }
            Card {
                id: stylesCard
                property string naming: "no"
                Repeater {
                    model: a.styles || []
                    delegate: SettingRow {
                        required property var modelData
                        title: modelData.nom
                        sub: (modelData.accentFond ? "Accent du fond d'écran" : "Accent " + modelData.accent) + (modelData.date ? " · enregistré le " + modelData.date : "")
                        glyph: "M10 2.600a7.400 7.400 0 1 0 0 14.800a7.400 7.400 0 1 0 0-14.800zM10 5.800a4.200 4.200 0 0 1 0 8.400z"
                        glyphTint: modelData.accentFond ? win.inkSoft : modelData.accent
                        IconButton { glyph: "M10 3v9M6.500 8.500l3.500 3.500 3.500-3.500M4 15.500h12"; hint: "Exporter pour le partager"; onClicked: backend.exportStyle(modelData.id) }
                        IconButton { glyph: "M4.400 6h11.200M8 6V4.700a.9.9 0 0 1 .9-.9h2.200a.9.9 0 0 1 .9.9V6M5.900 6l.6 8.700a1.500 1.500 0 0 0 1.500 1.400h4a1.500 1.500 0 0 0 1.500-1.400L14.100 6"; hint: "Supprimer ce style"; onClicked: backend.deleteStyle(modelData.id) }
                        Pill { text: "Appliquer"; onClicked: backend.applyStyle(modelData.id) }
                    }
                }
                SettingRow {
                    last: a.precedent !== true
                    title: stylesCard.naming === "yes" ? "Nom du style" : "Enregistrer le style actuel"
                    sub: stylesCard.naming === "yes" ? "" : "Thème, couleurs, accent et fond d'écran, à réappliquer ou partager"
                    glyph: "M10 4.500v11M4.500 10h11"
                    glyphTint: win.accentInk
                    Field { id: styleName; visible: stylesCard.naming === "yes"; placeholderText: "Mon style"; onAccepted: saveBtn.clicked() }
                    Pill { visible: stylesCard.naming === "yes"; text: "Annuler"; onClicked: { stylesCard.naming = "no"; styleName.text = "" } }
                    Pill { id: saveBtn; visible: stylesCard.naming === "yes"; primary: true; text: "Enregistrer"; enabled: styleName.text.trim() !== ""
                           onClicked: { backend.saveStyle(styleName.text); stylesCard.naming = "no"; styleName.text = "" } }
                    Pill { visible: stylesCard.naming !== "yes"; text: "Importer…"; onClicked: backend.importStyle() }
                    Pill { visible: stylesCard.naming !== "yes"; text: "Enregistrer"; onClicked: stylesCard.naming = "yes" }
                }
                SettingRow {
                    last: true
                    visible: a.precedent === true
                    title: "Revenir au style précédent"
                    sub: "Annule le dernier changement d'apparence"
                    glyph: "M4.500 8.500h8a3.500 3.500 0 0 1 0 7H9M7.500 5.500l-3 3 3 3"
                    Pill { text: "Revenir"; onClicked: backend.applyStyle(".precedent") }
                }
            }
        }
    }

    Component {
        id: pageComptes
        ColumnLayout {
            spacing: 18
            readonly property var users: win.d.comptes.users || []
            property string asking: ""
            property bool adding: false
            Caption { text: "Comptes de ce PC"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: users
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name + (modelData.me ? " (vous)" : "")
                        sub: asking === modelData.login ? "Le compte et tous ses fichiers seront supprimés définitivement."
                             : modelData.login + " · " + (modelData.admin ? "Administrateur : peut installer et tout régler" : "Standard : ses propres fichiers et réglages")
                        glyph: "M10 3.400a3.100 3.100 0 1 0 0 6.200a3.100 3.100 0 1 0 0-6.200zM4 16.600a6 6 0 0 1 12 0"
                        glyphTint: modelData.admin ? win.accentInk : win.inkSoft
                        last: index === users.length - 1
                        Label { visible: asking !== modelData.login; text: "Administrateur"; color: win.inkSoft; font.pixelSize: 12 }
                        Toggle {
                            visible: asking !== modelData.login
                            enabled: !(modelData.admin && (win.d.comptes.admins || 0) <= 1)
                            opacity: enabled ? 1 : 0.5
                            on: modelData.admin
                            onToggled: value => backend.setAdmin(modelData.login, value)
                        }
                        IconButton { visible: !modelData.me && asking !== modelData.login; glyph: "M4.400 6h11.200M8 6V4.700a.9.9 0 0 1 .9-.9h2.200a.9.9 0 0 1 .9.9V6M5.900 6l.6 8.700a1.500 1.500 0 0 0 1.500 1.400h4a1.500 1.500 0 0 0 1.500-1.400L14.100 6"; hint: "Supprimer ce compte"; onClicked: asking = modelData.login }
                        Pill { visible: asking === modelData.login; text: "Annuler"; onClicked: asking = "" }
                        Pill { visible: asking === modelData.login; text: "Supprimer"; danger: true; onClicked: { asking = ""; backend.removeAccount(modelData.login) } }
                    }
                }
                Empty { visible: users.length === 0; text: win.loading ? "Lecture des comptes…" : "Aucun compte trouvé." }
            }
            Card {
                SettingRow {
                    last: !adding
                    title: "Ajouter un compte"
                    sub: "Chacun a sa session, ses fichiers et ses réglages"
                    glyph: "M10 4.500v11M4.500 10h11"
                    glyphTint: win.accentInk
                    Pill { visible: !adding; text: "Ajouter"; onClicked: adding = true }
                }
                ColumnLayout {
                    visible: adding
                    Layout.fillWidth: true
                    Layout.margins: 20
                    Layout.topMargin: 6
                    spacing: 10
                    property bool loginEdited: false
                    GridLayout {
                        columns: 2
                        columnSpacing: 14
                        rowSpacing: 10
                        Label { text: "Nom"; color: win.inkSoft; font.pixelSize: 13 }
                        Field { id: newName; placeholderText: "Prénom Nom"; onTextEdited: if (!newLogin.edited) newLogin.text = backend.loginFor(text) }
                        Label { text: "Identifiant"; color: win.inkSoft; font.pixelSize: 13 }
                        Field { id: newLogin; property bool edited: false; placeholderText: "prenom"; onTextEdited: edited = true
                                validator: RegularExpressionValidator { regularExpression: /[a-z_][a-z0-9_-]{0,31}/ } }
                        Label { text: "Mot de passe"; color: win.inkSoft; font.pixelSize: 13 }
                        Field { id: newPass; echoMode: TextInput.Password; placeholderText: "Au moins 4 caractères" }
                        Label { text: "Confirmation"; color: win.inkSoft; font.pixelSize: 13 }
                        Field { id: newPass2; echoMode: TextInput.Password }
                        Label { text: "Administrateur"; color: win.inkSoft; font.pixelSize: 13 }
                        Toggle { id: newAdmin; on: false; onToggled: value => on = value }
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.pixelSize: 12
                        color: newPass2.text !== "" && newPass.text !== newPass2.text ? win.amber : win.inkFaint
                        text: newPass2.text !== "" && newPass.text !== newPass2.text ? "Les deux mots de passe ne correspondent pas."
                            : "Un compte standard ne peut pas installer de logiciels pour tout le monde ni changer les réglages du système. Le mot de passe d'un administrateur sera demandé pour créer le compte."
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignRight
                        spacing: 10
                        Pill { text: "Annuler"; onClicked: { adding = false; newName.text = ""; newLogin.text = ""; newLogin.edited = false; newPass.text = ""; newPass2.text = "" } }
                        Pill {
                            text: "Créer le compte"
                            primary: true
                            enabled: newName.text.trim() !== "" && newLogin.acceptableInput && newPass.text.length >= 4 && newPass.text === newPass2.text
                            onClicked: {
                                backend.addAccount(newName.text.trim(), newLogin.text, newPass.text, newAdmin.on)
                                adding = false; newName.text = ""; newLogin.text = ""; newLogin.edited = false; newPass.text = ""; newPass2.text = ""
                            }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: pageJeux
        ColumnLayout {
            spacing: 18
            readonly property var j: win.d.jeux
            Caption { text: "Pendant le jeu"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Overlay FPS"
                    sub: j.mangohud === false ? "MangoHud n'est pas installé sur ce système"
                       : "Images/s, températures, processeur. En jeu : Maj droite + F12"
                    glyph: "M3.500 14.500l4-5 3 3 6-7.500M13 5h3.500v3.500"
                    glyphTint: j.performances ? win.accentInk : win.inkSoft
                    Toggle { visible: j.mangohud === true; on: j.performances === true; onToggled: value => backend.setPerformances(value) }
                }
                SettingRow {
                    last: true
                    title: "Replay instantané"
                    sub: j.enregistreur ? "GPU Screen Recorder. En jeu : Alt + Z ouvre son menu"
                                        : "GPU Screen Recorder, l'équivalent de la Game Bar"
                    glyph: "M10 6.200a3.800 3.800 0 1 0 0 7.600a3.800 3.800 0 1 0 0-7.600zM10 2.800a7.200 7.200 0 1 0 0 14.400a7.200 7.200 0 1 0 0-14.400z"
                    glyphTint: j.enregistreur ? win.accentInk : win.inkSoft
                    Pill { text: j.enregistreur ? "Ouvrir" : "Installer"; primary: !j.enregistreur; onClicked: backend.openRecorder() }
                }
            }
            Caption { text: "Carte graphique"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: (j.cartes || []).length > 1 ? "Deux cartes graphiques" : "Carte graphique"
                    sub: (j.cartes || []).join("\n") || "Lecture…"
                    glyph: "M3 6h14v8H3zM6 14v2.500M14 14v2.500M7.500 10a1.500 1.500 0 1 0 3 0a1.500 1.500 0 1 0-3 0"
                    last: !j.deuxCartes
                }
                SettingRow {
                    visible: j.deuxCartes === true
                    last: true
                    title: "Jeux sur la carte dédiée"
                    sub: "Pour les jeux Windows. Ailleurs : clic droit, « Utiliser la carte dédiée »"
                    glyph: "M11 2.500L5 11h4.500L8.500 17.500 15 9h-4.500z"
                    Toggle { on: j.carteDediee === true; onToggled: value => backend.setDedicatedGpu(value) }
                }
            }
            Card {
                visible: j.gamemode === true
                SettingRow {
                    last: true
                    title: "Mode jeu"
                    sub: "Processeur en performances pendant les jeux Windows"
                    glyph: "M10 2.800l2 4.200 4.600.6-3.400 3.200.9 4.600L10 13.200 5.900 15.400l.9-4.600L3.400 7.600 8 7z"
                }
            }
        }
    }

    Component {
        id: pageNotifications
        ColumnLayout {
            spacing: 18
            readonly property var n: win.d.notifications
            readonly property var applis: n.applis || []
            Caption { text: "Ne pas déranger"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Ne pas déranger"
                    sub: n.silence === true ? "Les notifications arrivent sans s'afficher : elles attendent dans la liste"
                                            : "Les notifications s'affichent dès qu'elles arrivent"
                    glyph: "M10 3.200a4.600 4.600 0 0 0-4.600 4.600v2.900l-1.300 2.600h11.800l-1.300-2.600V7.800A4.600 4.600 0 0 0 10 3.200zM8.300 15.900a1.800 1.800 0 0 0 3.400 0M4 4l12 12"
                    glyphTint: n.silence === true ? win.accentInk : win.inkSoft
                    Toggle { visible: n.possible === true; on: n.silence === true; onToggled: value => backend.setNePasDeranger(value) }
                }
                SettingRow {
                    title: "En plein écran"
                    sub: "Silence automatique pendant un jeu ou une vidéo en plein écran"
                    Toggle { visible: n.possible === true; on: n.WhenFullscreen === true; onToggled: value => backend.setNotification("WhenFullscreen", value) }
                }
                SettingRow {
                    title: "Pendant un partage d'écran"
                    sub: "Rien ne s'affiche quand vous montrez votre écran à quelqu'un"
                    Toggle { visible: n.possible === true; on: n.WhenScreenSharing === true; onToggled: value => backend.setNotification("WhenScreenSharing", value) }
                }
                SettingRow {
                    last: true
                    title: "Laisser passer les alertes importantes"
                    sub: "Batterie faible ou erreur du système, même en mode ne pas déranger"
                    Toggle { visible: n.possible === true; on: n.CriticalInDndMode === true; onToggled: value => backend.setNotification("CriticalInDndMode", value) }
                }
            }
            Caption { text: "À l'écran"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Emplacement"
                    sub: "Où les notifications apparaissent"
                    Choice {
                        visible: n.possible === true
                        model: n.positions || []
                        current: n.position || 0
                        onPicked: index => backend.setNotificationPosition(index)
                    }
                }
                SettingRow {
                    title: "Durée d'affichage"
                    sub: "Ensuite, la notification reste dans la liste de la cloche"
                    Choice {
                        visible: n.possible === true
                        model: n.durees || []
                        current: n.duree || 0
                        onPicked: index => backend.setNotificationDuree(n.dureesMs[index])
                    }
                }
                SettingRow {
                    last: true
                    title: "Notifications peu importantes"
                    sub: "Désactivé, elles vont directement dans la liste sans s'afficher"
                    Toggle { visible: n.possible === true; on: n.LowPriorityPopups === true; onToggled: value => backend.setNotification("LowPriorityPopups", value) }
                }
            }
            Caption { text: "Aussi affiché"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Téléchargements et copies de fichiers"
                    sub: "Leur progression apparaît dans les notifications"
                    Toggle { visible: n.possible === true; on: n.InNotifications === true; onToggled: value => backend.setNotification("InNotifications", value) }
                }
                SettingRow {
                    last: true
                    title: "Badges sur les icônes"
                    sub: "Le nombre de messages non lus, sur l'icône de l'application"
                    Toggle { visible: n.possible === true; on: n.InTaskManager === true; onToggled: value => backend.setNotification("InTaskManager", value) }
                }
            }
            Caption { text: "Applications"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: applis
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.nom
                        sub: modelData.bulles ? "Ses notifications s'affichent" : "Ses notifications vont dans la liste sans s'afficher"
                        last: index === applis.length - 1
                        Toggle { visible: n.possible === true; on: modelData.bulles === true; onToggled: value => backend.setNotificationAppli(modelData.id, "ShowPopups", value) }
                    }
                }
                Empty { visible: applis.length === 0; text: win.loading ? "Lecture…" : "Une application apparaît ici après sa première notification." }
            }
        }
    }

    Component {
        id: pageEnergie
        ColumnLayout {
            spacing: 18
            readonly property var e: win.d.energie
            Caption { text: "Quand le PC ne sert pas"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Éteindre l'écran"
                    sub: "Après ce temps sans toucher à la souris ni au clavier"
                    glyph: "M5 4.2h10a2 2 0 0 1 2 2v5.4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM7.4 16.6h5.200M10 13.600v3"
                    Choice { visible: e.possible === true; model: e.ecrans || []; current: e.ecran || 0; onPicked: index => backend.setEnergie("ecran", index) }
                }
                SettingRow {
                    last: true
                    title: "Mettre en veille"
                    sub: "Le PC s'endort et reprend où vous en étiez"
                    glyph: "M15.800 12.200A6.600 6.600 0 0 1 7.800 4.200a6.600 6.600 0 1 0 8 8z"
                    Choice { visible: e.possible === true; model: e.veilles || []; current: e.veille || 0; onPicked: index => backend.setEnergie("veille", index) }
                }
            }
            Caption { text: "Bouton d'alimentation"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    last: true
                    title: "Quand on appuie sur le bouton"
                    sub: e.batterie === true ? "Réglé pareil sur secteur et sur batterie" : "Un appui court ; l'appui long éteint toujours le PC"
                    glyph: "M10 3v6.200M6.300 5.400a6.200 6.200 0 1 0 7.400 0"
                    Choice { visible: e.possible === true; implicitWidth: 220; model: e.boutons || []; current: e.bouton || 0; onPicked: index => backend.setEnergie("bouton", index) }
                }
            }
        }
    }

    Component {
        id: pageVentilateurs
        ColumnLayout {
            id: vent
            spacing: 18
            readonly property var v: win.d.ventilateurs
            // ce qui bouge (températures, vitesses) est relu toutes les deux secondes, sans refaire la page
            property var vif: ({})
            readonly property var temperatures: vif.temperatures || v.temperatures || []
            readonly property string glyphe: "M10.0 8.5C8.0 7.2 7.8 4.3 10.2 2.9C12.4 4.6 12.2 7.3 10.0 8.5zM11.3 10.8C13.4 9.7 16.0 10.9 16.0 13.7C13.5 14.8 11.2 13.3 11.3 10.8zM8.7 10.8C8.6 13.1 6.2 14.8 3.8 13.4C4.1 10.6 6.6 9.4 8.7 10.8zM10 8.5a1.5 1.5 0 1 0 0 3a1.5 1.5 0 1 0 0-3z"
            // courbes : une par ventilateur. Celle qu'on voit est celle du profil en place (la conseillée tant que la
            // carte mère règle) ; un point déplacé ouvre un brouillon, qui n'agit qu'une fois appliqué
            property int rang: 0
            readonly property var courbables: v.courbables || []
            readonly property var fan: courbables[Math.min(rang, courbables.length - 1)] || ({ id: "", cle: "processeur", courbe: [], transition: 0, plancher: 0 })
            property var brouillon: null
            function enPlace(f) {
                if (v.profil === v.perso) return f.courbe
                var c = (v.courbes || [])[v.profil || 0]
                if (!c || !c[f.cle]) c = (v.courbes || [])[v.conseille || 0] || ({})
                return c[f.cle] || []
            }
            function montree(f) { return brouillon !== null && brouillon[f.id] ? brouillon[f.id] : enPlace(f) }
            function modifier(points) {
                var b = {}
                for (var k in (brouillon || {})) b[k] = brouillon[k]
                b[fan.id] = points
                brouillon = b
            }
            // vitesse fixe : la courbe du ventilateur montré, mise à plat (ou remise en pente jusqu'à 100 %)
            readonly property bool fixe: {
                var p = montree(fan)
                for (var i = 1; i < p.length; i++) if (Math.max(fan.plancher || 0, p[i][1]) !== Math.max(fan.plancher || 0, p[0][1])) return false
                return p.length > 1
            }
            function fixer(part) {
                var v = Math.max(fan.plancher || 0, Math.min(100, Math.round(part)))
                modifier(montree(fan).map(q => [q[0], v]))
            }
            function enPente() {
                // la courbe conseillée pour ce genre de ventilateur ; si elle est plate elle aussi (pompe), une pente jusqu'à 100 %
                var c = ((v.courbes || [])[v.conseille || 0] || ({}))[fan.cle] || []
                if (c.length > 1 && c[0][1] !== c[c.length - 1][1]) { modifier(JSON.parse(JSON.stringify(c))); return }
                var p = montree(fan), n = p.length - 1, bas = Math.max(fan.plancher || 0, Math.min(p[0][1], 60))
                modifier(p.map((q, i) => [q[0], Math.round(bas + (100 - bas) * i / n)]))
            }
            // ce que fait ce ventilateur en ce moment (relu toutes les deux secondes)
            readonly property var enDirect: {
                var l = vif.ventilateurs || v.ventilateurs || []
                for (var i = 0; i < l.length; i++) if (l[i].id === fan.id) return l[i]
                return ({ tours: "", part: -1, sortie: "" })
            }
            // appliquer : chaque ventilateur garde la courbe qu'on voit à l'écran, modifiée ou non
            function appliquer() {
                var tout = {}
                for (var i = 0; i < courbables.length; i++) tout[courbables[i].id] = montree(courbables[i])
                brouillon = tout
                backend.setCourbes(tout)
            }
            // le brouillon s'efface quand il est devenu le réglage en place (mot de passe donné), pas avant
            onVChanged: {
                if (brouillon === null || v.profil !== v.perso) return
                var l = v.courbables || []      // la liste qui vient d'arriver (la propriété liée peut ne pas être encore à jour)
                for (var i = 0; i < l.length; i++)
                    if (brouillon[l[i].id] && JSON.stringify(brouillon[l[i].id]) !== JSON.stringify(l[i].courbe)) return
                brouillon = null
            }
            Timer {
                interval: 2000; running: win.visible; repeat: true; triggeredOnStart: true
                onTriggered: {
                    vent.vif = backend.ventilateursVivants()
                    // un ventilateur de plus ou de moins (celui de la carte graphique s'arrête au repos) : la liste est refaite
                    var avant = (v.ventilateurs || []).map(x => x.id).join(" "), apres = (vent.vif.ventilateurs || []).map(x => x.id).join(" ")
                    if (v.lu === true && vent.vif.lu === true && avant !== apres) backend.refresh("ventilateurs")
                }
            }

            Card {
                visible: (v.arret || "") !== ""
                SettingRow {
                    last: true
                    title: "La carte mère a repris le réglage"
                    sub: (v.arret || "") + " Le profil est revenu sur « Carte mère » ; vérifiez le ventilateur avant d'en choisir un autre."
                    glyph: "M10 3.200l7 12.200H3zM10 8v3.600M10 13.700v.300"
                    glyphTint: win.amber
                }
            }

            Caption { text: "Réglage"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    last: v.possible !== true
                    title: v.possible === true ? "Profil" : "Réglés par le PC lui-même"
                    sub: v.possible === true ? (v.explications || [])[v.profil || 0] || "" : v.raison || ""
                    glyph: vent.glyphe
                    Choice { visible: v.possible === true; implicitWidth: 210; model: v.profils || []; current: v.profil || 0; onPicked: index => backend.setVentilateurs(index) }
                }
                SettingRow {
                    visible: v.possible === true
                    title: "Conseillé pour ce PC : " + ((v.profils || [])[v.conseille || 0] || { label: "" }).label.replace(" (conseillé)", "")
                    sub: (v.puce ? v.puce + ". " : "") + "Les courbes proposées sont calées dessus."
                    glyph: "M10 2.600a7.400 7.400 0 1 0 0 14.800a7.400 7.400 0 1 0 0-14.800zM6.700 10.200l2.300 2.300 4.300-4.600"
                    Pill { visible: v.profil !== v.conseille; text: "Appliquer"; onClicked: { vent.brouillon = null; backend.setVentilateurs(v.conseille) } }
                }
                SettingRow {
                    visible: v.possible === true
                    last: true
                    title: "Ce qui ne change jamais"
                    sub: "Aucun ventilateur n'est arrêté, et la carte mère reprend la main au moindre doute."
                    glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
                }
            }

            Caption { visible: vent.courbables.length > 0; text: "Courbes"; Layout.leftMargin: 4 }
            Card {
                visible: vent.courbables.length > 0
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.margins: 18
                    spacing: 12
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        Onglets { titres: vent.courbables.map(f => f.nom); courant: Math.min(vent.rang, vent.courbables.length - 1); onChoisi: i => vent.rang = i }
                        Item { Layout.fillWidth: true }
                        Label {
                            readonly property real t: { var x = (vent.vif.suivies || v.suivies || ({}))[vent.fan.cle]; return x === undefined ? -1 : x }
                            text: [vent.enDirect.sortie || "", t >= 0 ? Math.round(t) + " °C" : "", vent.enDirect.tours || "",
                                   vent.enDirect.pct || ""].filter(x => x !== "").join(" · ")
                            color: win.inkSoft; font.pixelSize: 12
                        }
                    }
                    Courbe {
                        points: vent.montree(vent.fan)
                        plancher: vent.fan.plancher || 0
                        limite: v.limite || 95
                        mesure: { var t = (vent.vif.suivies || v.suivies || ({}))[vent.fan.cle]; return t === undefined ? -1 : t }
                        actuelle: vent.enDirect.pct ? vent.enDirect.part * 100 : -1
                        onChange: points => vent.modifier(points)
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            elide: Text.ElideNone
                            color: win.inkSoft
                            font.pixelSize: 12
                            text: vent.brouillon !== null ? "Courbes modifiées : elles n'agissent sur les ventilateurs qu'une fois appliquées."
                                : v.profil === 0 ? "La carte mère règle pour l'instant. Voici la courbe conseillée : déplacez un point pour la faire vôtre, double-cliquez pour en ajouter ou en retirer un."
                                : vent.fixe ? "Vitesse fixe : tirez la ligne vers le haut ou le bas pour la changer. Elle ne bouge plus avec la température."
                                : "Déplacez un point pour changer la courbe ; double-cliquez pour en ajouter ou en retirer un."
                                  + (vent.fan.cle === "boitier" ? " Un ventilateur de boîtier suit le processeur et la carte graphique." : "")
                        }
                        Pill { visible: vent.brouillon === null && v.profil === v.perso; text: "Reprendre la courbe conseillée"; onClicked: vent.modifier(JSON.parse(JSON.stringify(((v.courbes || [])[v.conseille || 0] || ({}))[vent.fan.cle] || []))) }
                        Pill { visible: vent.brouillon !== null; text: "Annuler"; onClicked: vent.brouillon = null }
                        Pill { visible: vent.brouillon !== null; primary: true; text: "Appliquer"; onClicked: vent.appliquer() }
                    }
                }
                Rectangle { Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; implicitHeight: 1; color: win.veil(0.06) }
                SettingRow {
                    title: "Vitesse fixe"
                    sub: vent.fan.cle === "pompe" ? "La pompe garde la même vitesse à toutes les températures, jamais sous " + (vent.fan.plancher || 40) + " %."
                         : "Ce ventilateur garde la même vitesse à toutes les températures."
                    Label {
                        visible: vent.fixe
                        Layout.preferredWidth: 44
                        horizontalAlignment: Text.AlignRight
                        font.pixelSize: 13
                        color: win.inkSoft
                        text: vent.fixe ? Math.max(vent.fan.plancher || 0, vent.montree(vent.fan)[0][1]) + " %" : ""
                    }
                    Level {
                        visible: vent.fixe
                        implicitWidth: 170
                        from: vent.fan.plancher || 0; to: 100
                        value: vent.fixe ? Math.max(vent.fan.plancher || 0, vent.montree(vent.fan)[0][1]) : 100
                        onMoved: vent.fixer(value)
                    }
                    Toggle {
                        on: vent.fixe
                        onToggled: value => value ? vent.fixer(vent.fan.cle === "pompe" ? 50 : Math.max(50, vent.montree(vent.fan)[0][1])) : vent.enPente()
                    }
                }
                SettingRow {
                    last: true
                    title: "Changement de vitesse de ce ventilateur"
                    sub: (v.transitionsTextes || [])[vent.fan.transition || 0] || ""
                    Choice { model: v.transitions || []; current: vent.fan.transition || 0; onPicked: index => backend.setTransitionVentilateur(vent.fan.id, index) }
                }
            }

            Caption { visible: (v.ventilateurs || []).length > 0; text: "Ventilateurs"; Layout.leftMargin: 4 }
            Card {
                visible: (v.ventilateurs || []).length > 0
                Repeater {
                    model: v.ventilateurs || []
                    delegate: SettingRow {
                        id: ligne
                        required property var modelData
                        required property int index
                        // la ligne reste en place ; seules ses mesures sont relues
                        readonly property var mesure: (vent.vif.ventilateurs || [])[index] && vent.vif.ventilateurs[index].id === modelData.id ? vent.vif.ventilateurs[index] : modelData
                        last: index === (v.ventilateurs || []).length - 1
                        title: modelData.nom
                        sub: mesure.detail
                        glyph: vent.glyphe
                        ColumnLayout {
                            spacing: 6
                            Layout.alignment: Qt.AlignVCenter
                            Label {
                                Layout.alignment: Qt.AlignRight
                                font.pixelSize: 13
                                color: win.inkSoft
                                text: ligne.mesure.pct !== "" ? ligne.mesure.tours + " · " + ligne.mesure.pct : ligne.mesure.tours
                            }
                            Part { visible: ligne.mesure.pct !== ""; part: ligne.mesure.part }
                        }
                        Choice {
                            visible: ligne.modelData.reglable === true && v.possible === true
                            implicitWidth: 150
                            model: v.roles || []
                            current: ligne.modelData.role
                            onPicked: index => backend.setRoleVentilateur(ligne.modelData.id, index)
                        }
                    }
                }
            }
            Label {
                visible: v.possible === true
                Layout.fillWidth: true
                Layout.leftMargin: 4
                Layout.rightMargin: 4
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
                color: win.inkSoft
                font.pixelSize: 12
                text: "Ce que refroidit chaque ventilateur est deviné d'après la carte mère" + (v.carte ? " (" + v.carte + ")" : "") + ". Si l'un d'eux est mal reconnu, corrigez-le dans sa liste. Une pompe de refroidissement liquide doit être marquée « Pompe » : elle reste à fond tant que vous ne lui tracez pas de courbe, et ne descend jamais sous 40 %."
            }

            Caption { visible: vent.temperatures.length > 0; text: "Températures"; Layout.leftMargin: 4 }
            Card {
                visible: vent.temperatures.length > 0
                Repeater {
                    model: vent.temperatures.length
                    delegate: SettingRow {
                        id: chaleur
                        required property int index
                        readonly property var t: vent.temperatures[index] || ({})
                        readonly property color teinte: t.etat === "chaud" ? win.red : t.etat === "tiede" ? win.amber : win.accent
                        last: index === vent.temperatures.length - 1
                        title: t.nom || ""
                        sub: t.etat === "chaud" ? "Très chaud" : t.etat === "tiede" ? "Chaud" : ""
                        Part { part: chaleur.t.part || 0; teinte: chaleur.teinte; implicitWidth: 160 }
                        Label { text: chaleur.t.texte || ""; font.pixelSize: 13; horizontalAlignment: Text.AlignRight; Layout.preferredWidth: 52 }
                    }
                }
            }
        }
    }

    Component {
        id: pagePeripheriques
        ColumnLayout {
            spacing: 18
            readonly property var p: win.d.peripheriques
            readonly property var appareils: p.appareils || []
            // souris et pavé tactile : réglages appliqués tout de suite, retenus par appareil
            Repeater {
                model: [{ genre: "souris", titre: "Souris" }, { genre: "pave", titre: "Pavé tactile" }]
                delegate: ColumnLayout {
                    id: pointeur
                    required property var modelData
                    readonly property var r: (p.pointeurs || {})[modelData.genre] || null
                    visible: r !== null
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: pointeur.modelData.titre; Layout.leftMargin: 4 }
                    Card {
                        SettingRow {
                            title: "Vitesse du pointeur"
                            sub: pointeur.r ? pointeur.r.nom : ""
                            glyph: "M10 2.800c-3 0-4.800 2-4.800 5v4.400c0 3 1.800 5 4.800 5s4.800-2 4.800-5V7.800c0-3-1.800-5-4.800-5zM10 5.400v2.800"
                            Level {
                                value: pointeur.r ? pointeur.r.vitesse : 50
                                onMoved: backend.setPointeur(pointeur.modelData.genre, "vitesse", value)
                                // un simple clic sur la piste compte aussi, même si aucun déplacement n'a été vu
                                onPressedChanged: if (!pressed) backend.setPointeur(pointeur.modelData.genre, "vitesse", value)
                            }
                        }
                        SettingRow {
                            title: "Accélération"
                            sub: "Le pointeur va plus loin quand le geste est rapide. Désactivée : déplacement constant, utile en jeu"
                            Toggle { on: pointeur.r ? !pointeur.r.plat : true; onToggled: value => backend.setPointeur(pointeur.modelData.genre, "plat", value ? 0 : 1) }
                        }
                        SettingRow {
                            title: "Vitesse de défilement"
                            sub: "Dans toutes les applications"
                            Choice { model: p.defilements || []; current: pointeur.r ? pointeur.r.defilement : 2; onPicked: index => backend.setPointeur(pointeur.modelData.genre, "defilement", index) }
                        }
                        SettingRow {
                            title: "Défilement inversé"
                            sub: "Le contenu suit le doigt, comme sur un téléphone"
                            Toggle { on: pointeur.r ? pointeur.r.inverse : false; onToggled: value => backend.setPointeur(pointeur.modelData.genre, "inverse", value ? 1 : 0) }
                        }
                        SettingRow {
                            visible: pointeur.modelData.genre === "pave"
                            title: "Toucher pour cliquer"
                            sub: "Un tapotement vaut un clic"
                            Toggle { on: pointeur.r ? pointeur.r.toucher : false; onToggled: value => backend.setPointeur("pave", "toucher", value ? 1 : 0) }
                        }
                        SettingRow {
                            last: true
                            title: "Gaucher"
                            sub: "Inverse le bouton gauche et le bouton droit"
                            Toggle { on: pointeur.r ? pointeur.r.gaucher : false; onToggled: value => backend.setPointeur(pointeur.modelData.genre, "gaucher", value ? 1 : 0) }
                        }
                    }
                }
            }
            Repeater {
                model: appareils
                delegate: ColumnLayout {
                    id: groupe
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: modelData.marque; Layout.leftMargin: 4 }
                    Card {
                        Repeater {
                            model: groupe.modelData.noms
                            delegate: SettingRow {
                                required property string modelData
                                required property int index
                                title: modelData
                                sub: "Branché"
                                glyph: "M10 2.800c-3 0-4.800 2-4.800 5v4.400c0 3 1.800 5 4.800 5s4.800-2 4.800-5V7.800c0-3-1.800-5-4.800-5zM10 5.400v2.800"
                                glyphTint: win.accentInk
                                last: groupe.modelData.outils.length === 0 && index === groupe.modelData.noms.length - 1
                            }
                        }
                        Repeater {
                            model: modelData.outils
                            delegate: SettingRow {
                                required property var modelData
                                required property int index
                                title: modelData.nom
                                sub: modelData.role
                                last: index === groupe.modelData.outils.length - 1
                                Pill {
                                    visible: modelData.id !== "manette"
                                    text: modelData.installe ? "Ouvrir" : "Installer"
                                    primary: !modelData.installe
                                    onClicked: backend.deviceTool(modelData.id)
                                }
                            }
                        }
                    }
                }
            }
            // Éclairage RGB : un réglage pour tous les appareils (OpenRGB en coulisse, voir rgb.py)
            Caption { visible: rgbCarte.visible; text: "Éclairage RGB"; Layout.leftMargin: 4 }
            Card {
                id: rgbCarte
                readonly property var g: p.rgb || ({})
                visible: g.present === true
                SettingRow {
                    visible: rgbCarte.g.cherches !== true
                    last: true
                    title: "Appareils d'éclairage"
                    sub: "Cherche vos claviers, souris, ventilateurs et cartes mères qui s'éclairent. Quelques secondes"
                    glyph: "M10 2.500a5 5 0 0 0-3 9v2.500h6V11.500a5 5 0 0 0-3-9zM8 16.500h4"
                    Pill { text: "Chercher"; primary: true; onClicked: backend.rgbChercher() }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true
                    title: "Éclairage"
                    sub: "Tous les appareils compatibles, au démarrage aussi"
                    glyph: "M10 2.500a5 5 0 0 0-3 9v2.500h6V11.500a5 5 0 0 0-3-9zM8 16.500h4"
                    Toggle { on: rgbCarte.g.actif === true; onToggled: value => backend.rgbActif(value) }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true && rgbCarte.g.actif === true
                    title: "Effet"
                    Choice { implicitWidth: 220; model: rgbCarte.g.effets || []; current: rgbCarte.g.effet || 0; onPicked: index => backend.rgbEffet(index) }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true && rgbCarte.g.actif === true && rgbCarte.g.effet !== 2
                    title: "Couleur"
                    Rectangle { width: 22; height: 22; radius: 11; color: rgbCarte.g.apercu || "#00c2ff"; border.width: 1; border.color: win.veil(0.25) }
                    Choice { implicitWidth: 220; model: rgbCarte.g.presets || []; current: rgbCarte.g.couleur || 0; onPicked: index => backend.rgbCouleur(index) }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true && rgbCarte.g.actif === true && rgbCarte.g.effet !== 2 && rgbCarte.g.couleur === 9
                    title: "Teinte"
                    Level {
                        to: 359
                        value: rgbCarte.g.teinte || 0
                        onPressedChanged: if (!pressed) backend.rgbTeinte(Math.round(value))
                    }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true && rgbCarte.g.actif === true && rgbCarte.g.effet !== 2
                    title: "Luminosité"
                    Level {
                        from: 1
                        value: rgbCarte.g.luminosite || 100
                        onPressedChanged: if (!pressed) backend.rgbLuminosite(Math.round(value))
                    }
                }
                Repeater {
                    model: rgbCarte.g.cherches === true ? (rgbCarte.g.appareils || []) : []
                    delegate: SettingRow {
                        required property var modelData
                        title: modelData.nom
                        sub: modelData.type + (modelData.effets.length === 0 ? " · effets non reconnus" : "")
                        Toggle { on: modelData.inclus === true; onToggled: value => backend.rgbExclure(modelData.nom, !value) }
                    }
                }
                SettingRow {
                    visible: rgbCarte.g.cherches === true
                    last: true
                    title: "Chercher à nouveau"
                    sub: "Après avoir branché un appareil. L'éclairage de la mémoire vive et de certaines cartes mères n'est volontairement pas touché"
                    Pill { text: "Chercher"; onClicked: backend.rgbChercher() }
                }
            }

            Caption { visible: clavierCarte.visible; text: "Clavier"; Layout.leftMargin: 4 }
            Card {
                id: clavierCarte
                readonly property var c: p.clavier || ({})
                visible: (c.options || []).length > 0
                SettingRow {
                    title: "Disposition des touches"
                    sub: "Appliquée tout de suite, dans toutes les applications"
                    glyph: "M4 6h12a1.500 1.500 0 0 1 1.500 1.500v5a1.500 1.500 0 0 1-1.500 1.500H4a1.500 1.500 0 0 1-1.500-1.500v-5A1.500 1.500 0 0 1 4 6zM5.500 9h.2M8.400 9h.2M11.400 9h.2M14.300 9h.2M7 11.500h6"
                    Choice { visible: p.clavierPossible === true; implicitWidth: 260; model: clavierCarte.c.options || []; current: clavierCarte.c.courant || 0; onPicked: index => backend.setClavier(index) }
                }
                SettingRow {
                    id: verrMajLigne
                    readonly property var v: p.verrMaj || ({})
                    visible: v.azerty === true
                    title: "Clavier comme sous Windows"
                    sub: "Verr. maj donne les chiffres et le %, Maj le relâche, Ctrl+Alt vaut AltGr"
                    glyph: "M10 3.500l5.500 6h-3v4h-5v-4h-3zM7.500 16.500h5"
                    Toggle { on: verrMajLigne.v.actif === true; onToggled: value => backend.setVerrMaj(value) }
                }
                SettingRow {
                    objectName: "verrNumLigne"
                    last: true
                    title: "Verr. num allumé au démarrage"
                    sub: "Le pavé numérique donne les chiffres dès l'ouverture de session"
                    glyph: "M5 4h10a1.500 1.500 0 0 1 1.500 1.500v9a1.500 1.500 0 0 1-1.500 1.500H5a1.500 1.500 0 0 1-1.500-1.500v-9A1.500 1.500 0 0 1 5 4zM7.500 8.500l1.500-1v5M11.500 7.500h1.500v5"
                    Toggle { objectName: "verrNum"; on: p.verrNum === true; onToggled: value => backend.setVerrNum(value) }
                }
            }

            // Raccourcis du bureau : une combinaison se compose (touches à cocher + une touche dans la liste),
            // elle n'est pas « écoutée » au clavier : rien ne peut donc bloquer les raccourcis pendant le réglage.
            Caption { visible: raccCarte.visible; text: "Raccourcis"; Layout.leftMargin: 4 }
            Card {
                id: raccCarte
                readonly property var tous: p.raccourcis || []
                readonly property var touches: p.touches || []
                property string cherche: ""
                property int groupe: 0
                property string ouvert: ""           // la ligne en cours de changement
                property var mods: []
                property int touche: -1
                readonly property var groupes: {
                    var vus = [], g = [{ label: "Tous" }]
                    for (var i = 0; i < tous.length; i++) if (vus.indexOf(tous[i].groupe) < 0) { vus.push(tous[i].groupe); g.push({ label: tous[i].groupe }) }
                    return g
                }
                readonly property var lignes: {
                    var mot = win.plain(cherche.trim()), rendu = []
                    for (var i = 0; i < tous.length; i++) {
                        var l = tous[i]
                        if (groupe > 0 && groupes[groupe] && l.groupe !== groupes[groupe].label) continue
                        if (mot !== "" && win.plain(l.nom + " " + l.touches).indexOf(mot) < 0) continue
                        rendu.push(l)
                    }
                    return rendu
                }
                function ouvrir(l) {
                    if (ouvert === l.id) { ouvert = ""; return }
                    mods = l.mods.slice()
                    touche = -1
                    for (var i = 0; i < touches.length; i++) if (touches[i].cle === l.touche) touche = i
                    ouvert = l.id
                }
                function bascule(m) {
                    var k = mods.slice(), i = k.indexOf(m)
                    if (i >= 0) k.splice(i, 1); else k.push(m)
                    mods = k
                }
                visible: tous.length > 0
                SettingRow {
                    title: "Raccourcis du bureau"
                    sub: raccCarte.lignes.length + (raccCarte.lignes.length > 1 ? " raccourcis" : " raccourci")
                    glyph: "M4 6h12a1.500 1.500 0 0 1 1.500 1.500v5a1.500 1.500 0 0 1-1.500 1.500H4a1.500 1.500 0 0 1-1.500-1.500v-5A1.500 1.500 0 0 1 4 6zM5.500 9h.2M8.400 9h.2M11.400 9h.2M14.300 9h.2M7 11.500h6"
                    Field { implicitWidth: 200; placeholderText: "Chercher (fenêtre, capture…)"; onTextChanged: { raccCarte.cherche = text; raccCarte.ouvert = "" } }
                    Choice { implicitWidth: 190; model: raccCarte.groupes; current: raccCarte.groupe; onPicked: index => { raccCarte.groupe = index; raccCarte.ouvert = "" } }
                }
                Repeater {
                    model: raccCarte.lignes
                    delegate: ColumnLayout {
                        id: racc
                        required property var modelData
                        required property int index
                        readonly property bool ouvert: raccCarte.ouvert === modelData.id
                        readonly property bool dernier: index === raccCarte.lignes.length - 1
                        Layout.fillWidth: true
                        spacing: 0
                        SettingRow {
                            last: racc.dernier && !racc.ouvert
                            implicitHeight: 54
                            title: racc.modelData.nom
                            sub: raccCarte.groupe === 0 ? racc.modelData.groupe : ""
                            Label { text: racc.modelData.touches; color: racc.modelData.touches === "Aucun" ? win.inkFaint : win.accentInk; font.pixelSize: 13; font.weight: Font.DemiBold }
                            Pill { text: racc.ouvert ? "Fermer" : "Changer"; onClicked: raccCarte.ouvrir(racc.modelData) }
                        }
                        // créée seulement pour la ligne ouverte : des dizaines de raccourcis n'ont pas chacun leur liste de touches
                        Loader {
                            Layout.fillWidth: true
                            active: racc.ouvert
                            visible: active
                            sourceComponent: Component {
                                SettingRow {
                                    last: racc.dernier
                                    title: "Combinaison"
                                    sub: "Touches à tenir, puis la touche"
                                    Repeater {
                                        model: [{ cle: "Ctrl", nom: "Ctrl" }, { cle: "Alt", nom: "Alt" }, { cle: "Shift", nom: "Maj" }, { cle: "Meta", nom: "Windows" }]
                                        delegate: Touche {
                                            required property var modelData
                                            text: modelData.nom
                                            tenue: raccCarte.mods.indexOf(modelData.cle) >= 0
                                            onClicked: raccCarte.bascule(modelData.cle)
                                        }
                                    }
                                    Choice { implicitWidth: 150; model: raccCarte.touches; current: raccCarte.touche; invite: "Touche"; onPicked: index => raccCarte.touche = index }
                                    Pill { visible: racc.modelData.touches !== "Aucun"; text: "Aucun"; onClicked: { raccCarte.ouvert = ""; backend.raccourciAucun(racc.modelData.id) } }
                                    Pill { visible: racc.modelData.aDefaut === true && racc.modelData.parDefaut !== true; text: "Par défaut"; onClicked: { raccCarte.ouvert = ""; backend.raccourciOrigine(racc.modelData.id) } }
                                    Pill {
                                        primary: true
                                        enabled: raccCarte.touche >= 0
                                        text: "Appliquer"
                                        onClicked: { var id = racc.modelData.id, t = raccCarte.touches[raccCarte.touche].cle; raccCarte.ouvert = ""; backend.setRaccourci(id, raccCarte.mods, t) }
                                    }
                                }
                            }
                        }
                    }
                }
                Empty { visible: raccCarte.lignes.length === 0; text: "Aucun raccourci ne correspond." }
            }
            Caption { visible: imprimantesCarte.visible; text: "Imprimantes"; Layout.leftMargin: 4 }
            Card {
                id: imprimantesCarte
                readonly property var liste: p.imprimantes || []
                visible: p.imprimantes !== undefined && p.imprimantes !== null
                Repeater {
                    model: imprimantesCarte.liste
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.nom
                        sub: modelData.defaut ? modelData.etat + " · utilisée par défaut" : modelData.etat
                        glyph: "M6 7V3.500h8V7M6 13.500H4.500A1.500 1.500 0 0 1 3 12V8.500A1.500 1.500 0 0 1 4.500 7h11A1.500 1.500 0 0 1 17 8.500V12a1.500 1.500 0 0 1-1.500 1.500H14M6 11.500h8v5H6z"
                        glyphTint: modelData.defaut ? win.accentInk : win.inkSoft
                        last: index === imprimantesCarte.liste.length - 1
                        Pill { visible: modelData.attente > 0; text: "Annuler les impressions"; onClicked: backend.viderImprimante(modelData.id) }
                        Pill { visible: !modelData.defaut; text: "Par défaut"; onClicked: backend.setImprimanteDefaut(modelData.id) }
                        Pill { text: "Page d'essai"; onClicked: backend.essaiImprimante(modelData.id) }
                    }
                }
                SettingRow {
                    visible: imprimantesCarte.liste.length === 0
                    last: true
                    title: "Aucune imprimante"
                    sub: "Une imprimante du réseau, ou branchée en USB, apparaît ici automatiquement"
                    glyph: "M6 7V3.500h8V7M6 13.500H4.500A1.500 1.500 0 0 1 3 12V8.500A1.500 1.500 0 0 1 4.500 7h11A1.500 1.500 0 0 1 17 8.500V12a1.500 1.500 0 0 1-1.500 1.500H14M6 11.500h8v5H6z"
                }
            }
            Card {
                visible: appareils.length === 0
                Empty { text: win.loading ? "Recherche des appareils branchés…" : "Aucun appareil de marque à régler n'est branché." }
            }
            Caption { text: "Appareil non reconnu"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    last: true
                    title: "Utiliser le logiciel du fabricant"
                    sub: "Dans le mode Windows intégré : confiez-lui l'appareil, installez son logiciel, puis ouvrez-le depuis le menu"
                    glyph: "M3 4.500h6.300v5.300H3zM10.700 4.500H17v5.300h-6.300zM3 11.200h6.300v4.300H3zM10.700 11.200H17v4.300h-6.300z"
                    Pill { visible: p.modeWindows === true; text: "Mode Windows"; onClicked: backend.open("windows") }
                }
            }
        }
    }

    Component {
        id: pageWindows
        ColumnLayout {
            spacing: 18
            readonly property var items: win.d.windows.items || []
            readonly property var mode: win.d.windows.mode || {}
            property string asking: ""
            // l'installation dure une demi-heure : la page se relit toute seule pour dire quand Windows est prêt
            // on revient sur la fenêtre après un redémarrage ou un autre travail : l'état de Windows se relit
            Connections {
                target: win
                function onActiveChanged() { if (win.active && win.visible) backend.refresh("windows") }
            }
            Timer {
                objectName: "windowsSuiviInstallation"
                interval: 8000; repeat: true
                running: win.visible && mode.etat === "installation"
                onTriggered: backend.refresh("windows")
            }
            Card {
                SettingRow {
                    last: true
                    title: "Ouvrir un programme Windows"
                    sub: "Double-cliquez sur un fichier .exe ou .msi : AetherOS prépare ce qu'il faut et le lance"
                    glyph: "M5 4.2h10a2 2 0 0 1 2 2v7.600a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM3 8.100h14"
                    glyphTint: win.accentInk
                }
            }
            Caption { text: "Mode Windows intégré"; Layout.leftMargin: 4; visible: mode.etat !== undefined }
            Card {
                visible: mode.etat !== undefined
                SettingRow {
                    last: asking !== "mode" && !ligneActif.visible
                    title: mode.etat === "pret" ? "Windows est prêt" : mode.etat === "arrete" ? (mode.actif === false ? "Windows est désactivé" : "Windows est arrêté")
                         : mode.etat === "installation" ? "Windows s'installe" : "Pour ce qui refuse Linux"
                    sub: mode.etat === "pret" ? "Ses programmes s'ouvrent en fenêtres, avec vos fichiers"
                       : mode.etat === "arrete" ? (mode.actif === false ? "Il ne démarre plus du tout. Ses logiciels et son disque sont gardés"
                                                   : mode.fond === true ? "Il démarre en arrière-plan à l'ouverture de session"
                                                   : "Il démarre quand on ouvre un de ses logiciels, et s'éteint tout seul à la fermeture")
                       : mode.etat === "installation" ? "Téléchargé depuis Microsoft et installé sans intervention, 30 à 60 minutes"
                       : (mode.manque ? mode.manque : "Logiciels de périphériques, pilotes, anti-triche : un Windows 11 allégé dans une machine virtuelle, éteint tant qu'il ne sert pas (4 Go de mémoire au départ ; son disque ne prend sur le vôtre que ce qu'il utilise)")
                    glyph: "M3 4.500h6.300v5.300H3zM10.700 4.500H17v5.300h-6.300zM3 11.200h6.300v4.300H3zM10.700 11.200H17v4.300h-6.300z"
                    glyphTint: mode.etat === "pret" ? win.good : win.inkSoft
                    Pill { visible: mode.etat === "absent" && !mode.manque; text: "Installer"; primary: true; onClicked: asking = "mode" }
                    Pill { visible: mode.etat === "installation"; text: "Voir l'écran"; onClicked: backend.openFolder(mode.ecran) }
                    Pill { visible: (mode.etat === "pret" || mode.etat === "arrete") && mode.actif !== false; text: "Bureau Windows"; onClicked: backend.windowsMode("bureau") }
                    Pill { visible: mode.etat === "pret"; text: "Arrêter"; onClicked: backend.windowsMode("arreter") }
                    IconButton { visible: mode.etat === "arrete"; glyph: "M4.400 6h11.200M8 6V4.700a.9.9 0 0 1 .9-.9h2.200a.9.9 0 0 1 .9.9V6M5.900 6l.6 8.700a1.500 1.500 0 0 0 1.500 1.400h4a1.500 1.500 0 0 0 1.500-1.400L14.100 6"; hint: "Supprimer le mode Windows"; onClicked: backend.windowsMode("supprimer") }
                }
                SettingRow {
                    id: ligneRessources
                    objectName: "windowsRessources"
                    readonly property var r: mode.ressources || ({})
                    visible: (mode.etat === "pret" || mode.etat === "arrete") && mode.ressources !== undefined && mode.actif !== false
                    last: false
                    title: "Ressources de Windows"
                    sub: r.ram + " Go de mémoire · " + r.processeurs + " cœurs · " + r.disque + " Go de disque"
                         + (mode.occupe !== undefined ? " (" + mode.occupe.toLocaleString(Qt.locale("fr_FR"), "f", 1) + " Go pris sur le vôtre)" : "")
                    Pill {
                        objectName: "windowsRegler"
                        visible: asking !== "ressources"
                        text: "Régler"
                        onClicked: { ressources.memoire = ligneRessources.r.ram; ressources.coeurs = ligneRessources.r.processeurs; ressources.disque = ligneRessources.r.disque; ressources.garde = ligneRessources.r.garde; asking = "ressources" }
                    }
                }
                ColumnLayout {
                    id: ressources
                    objectName: "windowsReglages"
                    visible: asking === "ressources" && ligneRessources.visible
                    spacing: 0
                    Layout.fillWidth: true
                    property int memoire: 4
                    property int coeurs: 2
                    property int disque: 64
                    property bool garde: true
                    readonly property var mini: mode.mini || ({ ram: 4, processeurs: 2, disque: 64 })
                    readonly property var haut: (mode.limites ? (garde ? mode.limites.avec : mode.limites.sans) : null) || ({ ram: 4, processeurs: 2, disque: 64 })
                    readonly property var profils: mode.profils || []
                    readonly property int profil: { for (var i = 0; i < profils.length; i++) if (profils[i].ram === memoire && profils[i].processeurs === coeurs) return i; return -1 }
                    readonly property bool change: ligneRessources.r.ram !== memoire || ligneRessources.r.processeurs !== coeurs || ligneRessources.r.disque !== disque || ligneRessources.r.garde !== garde
                    // la sécurité remise : ce qui dépassait revient dans la réserve
                    onHautChanged: { memoire = Math.min(memoire, Math.max(haut.ram, ligneRessources.r.ram || 0)); coeurs = Math.min(coeurs, Math.max(haut.processeurs, ligneRessources.r.processeurs || 0)); disque = Math.min(disque, haut.disque) }
                    SettingRow {
                        visible: ressources.profils.length > 1
                        title: "Profil"
                        sub: ressources.profil >= 0 ? ressources.profils[ressources.profil].detail : "Réglage personnalisé"
                        Choice {
                            objectName: "windowsProfil"
                            implicitWidth: 200
                            invite: "Personnalisé"
                            model: ressources.profils.map(function (p) { return { label: p.nom + " (" + p.ram + " Go, " + p.processeurs + " cœurs)" } })
                            current: ressources.profil
                            onPicked: index => { ressources.memoire = ressources.profils[index].ram; ressources.coeurs = ressources.profils[index].processeurs }
                        }
                    }
                    SettingRow {
                        title: "Mémoire"
                        sub: "Cet ordinateur en a " + (mode.machine ? mode.machine.memoire : "?") + " Go"
                        Label { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: ressources.memoire + " Go" }
                        Level { objectName: "windowsMemoire"; implicitWidth: 190; from: ressources.mini.ram; to: Math.max(ressources.haut.ram, ressources.mini.ram + 1); stepSize: 1; enabled: ressources.haut.ram > ressources.mini.ram; value: ressources.memoire; onMoved: ressources.memoire = Math.round(value) }
                    }
                    SettingRow {
                        title: "Cœurs du processeur"
                        sub: "Cet ordinateur en a " + (mode.machine ? mode.machine.coeurs : "?")
                        Label { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: ressources.coeurs }
                        Level { objectName: "windowsCoeurs"; implicitWidth: 190; from: ressources.mini.processeurs; to: Math.max(ressources.haut.processeurs, ressources.mini.processeurs + 1); stepSize: 1; enabled: ressources.haut.processeurs > ressources.mini.processeurs; value: ressources.coeurs; onMoved: ressources.coeurs = Math.round(value) }
                    }
                    SettingRow {
                        title: "Disque"
                        sub: ressources.disque > (ligneRessources.r.disque || 0) ? "Après l'agrandissement, il faudra étendre le volume C: dans la Gestion des disques de Windows" : "Il peut grandir, pas rétrécir"
                        Label { Layout.preferredWidth: 60; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; color: win.inkSoft; text: ressources.disque + " Go" }
                        Level { objectName: "windowsDisque"; implicitWidth: 190; from: ligneRessources.r.disque || 64; to: Math.max(ressources.haut.disque, (ligneRessources.r.disque || 64) + 1); stepSize: 4; enabled: ressources.haut.disque > (ligneRessources.r.disque || 64); value: ressources.disque; onMoved: ressources.disque = Math.min(ressources.haut.disque, Math.round(value)) }
                    }
                    SettingRow {
                        title: "Sécurité"
                        sub: ressources.garde ? "AetherOS garde toujours une réserve de mémoire, de cœurs et de disque pour rester fluide"
                                              : "Désactivée : si Windows prend presque tout, AetherOS peut ralentir ou se figer"
                        glyphTint: win.inkSoft
                        Toggle { objectName: "windowsGarde"; on: ressources.garde; onToggled: value => ressources.garde = value }
                    }
                    SettingRow {
                        title: ""
                        sub: mode.etat === "pret" ? "Windows redémarre pour prendre ces réglages : enregistrez ce qui y est ouvert" : "Windows est arrêté : il peut démarrer tout de suite avec ces réglages"
                        Pill { text: "Annuler"; onClicked: asking = "" }
                        Pill { objectName: "windowsAppliquer"; text: "Appliquer"; primary: mode.etat === "pret"; enabled: ressources.change; onClicked: { asking = ""; backend.windowsResources(ressources.memoire, ressources.coeurs, ressources.disque, ressources.garde, false) } }
                        Pill { objectName: "windowsAppliquerDemarrer"; visible: mode.etat === "arrete"; text: "Appliquer et démarrer"; primary: true; onClicked: { asking = ""; backend.windowsResources(ressources.memoire, ressources.coeurs, ressources.disque, ressources.garde, true) } }
                    }
                }
                SettingRow {
                    id: ligneUsb
                    objectName: "windowsUsb"
                    readonly property var liste: mode.usb || []
                    readonly property var confies: liste.filter(function (u) { return u.confie })
                    visible: (mode.etat === "pret" || mode.etat === "arrete") && mode.usb !== undefined && mode.actif !== false
                    last: false
                    title: "Appareils USB pour Windows"
                    sub: confies.length ? confies.map(function (u) { return u.nom + (!u.branche ? " (débranché)" : u.windows ? " (chez Windows en ce moment)" : "") }).join(", ")
                                        : "Aucun. À confier pour le logiciel d'un périphérique (table de mixage, souris, volant…)"
                    Pill {
                        objectName: "windowsUsbChoisir"
                        visible: asking !== "usb"
                        text: "Choisir"
                        onClicked: { appareils.choisis = ligneUsb.confies.map(function (u) { return u.id }); asking = "usb" }
                    }
                }
                ColumnLayout {
                    id: appareils
                    objectName: "windowsAppareils"
                    visible: asking === "usb" && ligneUsb.visible
                    spacing: 0
                    Layout.fillWidth: true
                    property var choisis: []
                    readonly property bool garde: (mode.ressources || ({})).garde !== false
                    readonly property bool change: choisis.slice().sort().join(" ") !== ligneUsb.confies.map(function (u) { return u.id }).sort().join(" ")
                    function basculer(id, oui) { var l = choisis.filter(function (i) { return i !== id }); if (oui) l.push(id); choisis = l }
                    SettingRow {
                        visible: ligneUsb.liste.length === 0
                        title: "Aucun appareil USB branché"
                        sub: "Branchez l'appareil, puis rouvrez cette liste"
                    }
                    Repeater {
                        model: ligneUsb.liste
                        delegate: SettingRow {
                            required property var modelData
                            // sécurité : un clavier ou une souris confiés ne répondent plus dans AetherOS
                            readonly property bool bloque: (modelData.saisie && appareils.garde || !!modelData.systeme) && !modelData.confie
                            title: modelData.nom
                            sub: !modelData.branche ? "Débranché"
                               : modelData.systeme === "bluetooth" && bloque ? "Antenne Bluetooth : AetherOS s'en sert pour la manette et le casque, elle ne se confie pas à Windows"
                               : modelData.systeme === "stockage" && bloque ? "Disque ou clé ouvert dans AetherOS : il ne se confie pas à Windows"
                               : bloque ? "Clavier ou souris : désactivez la sécurité, dans les ressources de Windows, pour le confier"
                               : modelData.saisie ? "Clavier ou souris : il ne répondra plus dans AetherOS tant que son logiciel Windows est ouvert" : "Branché"
                            Toggle {
                                objectName: "windowsUsb-" + modelData.id
                                enabled: !bloque
                                opacity: bloque ? 0.4 : 1
                                on: appareils.choisis.indexOf(modelData.id) >= 0
                                onToggled: value => appareils.basculer(modelData.id, value)
                            }
                        }
                    }
                    SettingRow {
                        title: ""
                        sub: (mode.etat === "pret" ? "Windows redémarre : enregistrez ce qui y est ouvert. " : "") + "Un appareil confié reste à AetherOS ; il passe à Windows le temps que son logiciel est ouvert"
                        Pill { text: "Annuler"; onClicked: asking = "" }
                        Pill { objectName: "windowsUsbAppliquer"; text: "Appliquer"; primary: true; enabled: appareils.change; onClicked: { asking = ""; backend.windowsUsb(appareils.choisis) } }
                    }
                }
                SettingRow {
                    id: ligneLogiciels
                    objectName: "windowsLogiciels"
                    readonly property var liste: mode.logiciels || []
                    readonly property var auMenu: liste.filter(function (l) { return l.menu })
                    visible: ligneUsb.visible
                    title: "Logiciels et jeux de Windows"
                    sub: auMenu.length ? auMenu.map(function (l) { return l.nom }).join(", ") + " : dans le menu d'AetherOS"
                                       : "Aucun. Installez un logiciel d'ici, sans voir Windows : il s'ouvrira ensuite depuis le menu d'AetherOS"
                    Pill { objectName: "windowsLogicielsChoisir"; visible: asking !== "logiciels"; text: "Choisir"; onClicked: asking = "logiciels" }
                }
                ColumnLayout {
                    id: logiciels
                    objectName: "windowsLogicielsListe"
                    visible: asking === "logiciels" && ligneLogiciels.visible
                    spacing: 0
                    Layout.fillWidth: true
                    // les appareils qu'un logiciel peut recevoir : ceux qui sont confiés à Windows
                    readonly property var appareils: ligneUsb.confies
                    readonly property var profils: mode.profils || []
                    SettingRow {
                        visible: ligneLogiciels.liste.length === 0
                        title: "Aucun logiciel trouvé dans Windows"
                        sub: "« Installer un logiciel… » ci-dessous : il apparaîtra ici une fois installé"
                    }
                    Repeater {
                        model: ligneLogiciels.liste
                        delegate: SettingRow {
                            id: ligneLogiciel
                            required property var modelData
                            // un appareil par logiciel suffit ici ; « Sans appareil » pour un logiciel qui n'en a pas besoin
                            property string appareil: (modelData.appareils || [])[0] || ""
                            readonly property int rang: { for (var i = 0; i < logiciels.appareils.length; i++) if (logiciels.appareils[i].id === appareil) return i + 1; return 0 }
                            // les ressources qu'il lui faut : Windows les prend seul à son ouverture, et les rend ensuite
                            property string profil: modelData.profil || ""
                            readonly property int rangProfil: { for (var i = 0; i < logiciels.profils.length; i++) if (logiciels.profils[i].cle === profil) return i + 1; return 0 }
                            title: modelData.nom
                            sub: !modelData.menu ? "Pas dans le menu"
                               : (rang > 0 ? "Dans le menu. Reçoit " + logiciels.appareils[rang - 1].nom : "Dans le menu, sans appareil")
                                 + (rangProfil > 0 ? ". " + logiciels.profils[rangProfil - 1].ram + " Go et " + logiciels.profils[rangProfil - 1].processeurs + " cœurs à l'ouverture" : "")
                            Image {
                                visible: modelData.logo !== ""
                                source: modelData.logo !== "" ? "file://" + modelData.logo : ""
                                sourceSize.width: 48; sourceSize.height: 48
                                Layout.preferredWidth: 24; Layout.preferredHeight: 24
                                fillMode: Image.PreserveAspectFit
                            }
                            Choice {
                                objectName: "windowsLogicielAppareil-" + modelData.id
                                visible: logiciels.appareils.length > 0
                                implicitWidth: 180
                                model: [{ label: "Sans appareil" }].concat(logiciels.appareils.map(function (u) { return { label: u.nom } }))
                                current: ligneLogiciel.rang
                                onPicked: index => {
                                    ligneLogiciel.appareil = index > 0 ? logiciels.appareils[index - 1].id : ""
                                    if (modelData.menu) backend.windowsSoftware(modelData.id, ligneLogiciel.appareil, ligneLogiciel.profil, true)
                                }
                            }
                            Choice {
                                objectName: "windowsLogicielProfil-" + modelData.id
                                implicitWidth: 190
                                model: [{ label: "Ressources habituelles" }].concat(logiciels.profils.map(function (p) { return { label: p.nom + " (" + p.ram + " Go, " + p.processeurs + " cœurs)" } }))
                                current: ligneLogiciel.rangProfil
                                onPicked: index => {
                                    ligneLogiciel.profil = index > 0 ? logiciels.profils[index - 1].cle : ""
                                    if (modelData.menu) backend.windowsSoftware(modelData.id, ligneLogiciel.appareil, ligneLogiciel.profil, true)
                                }
                            }
                            Toggle {
                                objectName: "windowsLogiciel-" + modelData.id
                                on: modelData.menu
                                onToggled: value => backend.windowsSoftware(modelData.id, ligneLogiciel.appareil, ligneLogiciel.profil, value)
                            }
                        }
                    }
                    SettingRow {
                        title: "Garder Windows prêt en arrière-plan"
                        sub: mode.fond === true ? "Ses logiciels s'ouvrent tout de suite, mais Windows garde sa mémoire (" + ((mode.ressources || ({})).ram || 4) + " Go) toute la session"
                                                : "Désactivé : Windows démarre à l'ouverture d'un logiciel et s'éteint une minute après sa fermeture"
                        Toggle { objectName: "windowsFond"; on: mode.fond === true; onToggled: value => backend.windowsBackground(value) }
                    }
                    SettingRow {
                        title: ""
                        sub: "Choisissez l'installateur du logiciel (.exe ou .msi) : il s'ouvre seul, sans le bureau de Windows, et le logiciel apparaît ici ensuite"
                        Pill { text: "Fermer"; onClicked: asking = "" }
                        Pill { objectName: "windowsLogicielsActualiser"; text: "Actualiser"; onClicked: backend.windowsPrograms() }
                        Pill { objectName: "windowsLogicielInstaller"; text: "Installer un logiciel…"; primary: true; onClicked: backend.windowsInstallSoftware() }
                    }
                }
                SettingRow {
                    id: ligneActif
                    objectName: "windowsActifLigne"
                    visible: mode.etat === "pret" || mode.etat === "arrete"
                    last: asking !== "mode"
                    title: "Mode Windows activé"
                    sub: mode.actif === false ? "Désactivé : Windows ne démarre plus du tout, rien n'est effacé" : "À désactiver pour que Windows ne démarre plus du tout, sans rien effacer"
                    Toggle { objectName: "windowsActif"; on: mode.actif !== false; onToggled: value => backend.windowsEnabled(value) }
                }
                SettingRow {
                    id: ligneAntivirus
                    objectName: "windowsAntivirusLigne"
                    property bool garde: false
                    visible: asking === "mode"
                    title: "Antivirus de Windows"
                    sub: garde ? "Gardé : Windows est plus lourd, mais il examine ce que vous y installez"
                               : "Coupé : Windows est plus léger. À garder si vous y installez des logiciels dont vous n'êtes pas sûr"
                    Toggle { objectName: "windowsAntivirus"; on: ligneAntivirus.garde; onToggled: value => ligneAntivirus.garde = value }
                }
                SettingRow {
                    visible: asking === "mode"
                    last: true
                    title: "Licence et conditions de Microsoft"
                    sub: "Windows 11 est téléchargé depuis Microsoft. Son activation (clé de licence) et l'acceptation de ses conditions sont à votre charge."
                    Pill { text: "Annuler"; onClicked: asking = "" }
                    Pill { objectName: "windowsInstaller"; text: "J'accepte, installer"; primary: true; onClicked: { asking = ""; backend.windowsInstall(ligneAntivirus.garde) } }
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
                        IconButton { visible: asking !== modelData.path; glyph: "M3.400 6.500a2 2 0 0 1 2-2h2.400a1.600 1.600 0 0 1 1.300.6l.6.800a1.600 1.600 0 0 0 1.300.6h3.600a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2H5.400a2 2 0 0 1-2-2z"; hint: "Ouvrir le dossier"; onClicked: backend.openFolder(modelData.path) }
                        IconButton { visible: asking !== modelData.path; glyph: "M4.400 6h11.200M8 6V4.700a.9.9 0 0 1 .9-.9h2.200a.9.9 0 0 1 .9.9V6M5.900 6l.6 8.700a1.500 1.500 0 0 0 1.500 1.400h4a1.500 1.500 0 0 0 1.500-1.400L14.100 6"; hint: "Retirer ce programme"; onClicked: asking = modelData.path }
                        Pill { visible: asking === modelData.path; text: "Annuler"; onClicked: asking = "" }
                        Pill { visible: asking === modelData.path; text: "Mettre à la corbeille"; danger: true; onClicked: { asking = ""; backend.removePrefix(modelData.path) } }
                    }
                }
                Empty { visible: items.length === 0; text: win.loading ? "Lecture des programmes…" : "Aucun programme Windows n'a encore été lancé." }
            }
        }
    }

    Component {
        id: pageSecurite
        ColumnLayout {
            spacing: 18
            readonly property var s: win.d.securite
            readonly property var history: s.history || []
            readonly property var networks: s.networks || []
            readonly property var banned: s.banned || []
            function tint(state) { return state === "bad" ? win.red : state === "ok" ? win.good : win.inkSoft }
            function mark(state) {
                return state === "bad" ? "M10 2.600a7.400 7.400 0 1 0 0 14.800a7.400 7.400 0 1 0 0-14.800zM10 6.300v4.600M10 13.500v.4"
                     : state === "ok" ? "M4 10.600l4 4 8-9" : "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
            }
            Caption { text: "Programmes Windows"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Analyser les programmes à l'ouverture"
                    sub: s.installed === false ? "L'antivirus n'est pas installé sur ce système"
                       : "Chaque .exe ou .msi est vérifié par l'antivirus avant son premier lancement"
                    glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
                    glyphTint: s.enabled ? win.accentInk : win.inkSoft
                    Toggle { visible: s.installed === true; on: s.enabled === true; onToggled: value => backend.setAntivirus(value) }
                }
                SettingRow {
                    title: "Vérification en ligne"
                    sub: "Seule l'empreinte du fichier est envoyée à une base publique, jamais le fichier"
                    glyph: "M10 2.600a7.400 7.400 0 1 0 0 14.800a7.400 7.400 0 1 0 0-14.800zM2.600 10h14.800M10 2.600c2 2.100 3 4.600 3 7.400s-1 5.300-3 7.400c-2-2.100-3-4.600-3-7.400s1-5.300 3-7.400z"
                    glyphTint: s.reputation ? win.accentInk : win.inkSoft
                    Toggle { on: s.reputation === true; onToggled: value => backend.setReputation(value) }
                }
                SettingRow {
                    title: "Définitions antivirus"
                    sub: "Mises à jour automatiquement en arrière-plan"
                    Label { text: s.definitions ? "du " + s.definitions : "Pas encore téléchargées"; color: s.definitions ? win.inkSoft : win.amber; font.pixelSize: 13 }
                }
                SettingRow {
                    last: true
                    title: "Signature des éditeurs"
                    sub: "Un programme modifié après sa signature est signalé avant le lancement"
                    Label { text: "Vérifiée"; color: win.inkSoft; font.pixelSize: 13 }
                }
            }
            Caption { text: "Réseau"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: networks
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        sub: modelData.trusted ? "Réseau de confiance : cet appareil y est visible et joignable"
                                               : "Réseau public : cet appareil y est invisible"
                        glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
                        glyphTint: modelData.trusted ? win.inkSoft : win.accentInk
                        last: index === networks.length - 1
                        Label { text: "Réseau de confiance"; color: win.inkSoft; font.pixelSize: 13 }
                        Toggle { on: modelData.trusted === true; onToggled: value => backend.setNetworkTrust(modelData.uuid, value) }
                    }
                }
                Empty { visible: networks.length === 0; text: win.loading ? "Lecture…" : "Aucun réseau connecté." }
            }
            Caption { text: "Appareils bloqués"; Layout.leftMargin: 4 }
            Card {
                Repeater {
                    model: banned
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData
                        sub: "Plus rien n'est accepté de cette adresse"
                        glyph: mark("bad")
                        glyphTint: win.red
                        last: index === banned.length - 1
                        Pill { text: "Débloquer"; onClicked: backend.unban(modelData) }
                    }
                }
                Empty { visible: banned.length === 0; text: win.loading ? "Lecture…" : "Aucun appareil bloqué." }
            }
            Caption { text: "Système"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Pare-feu"
                    sub: "Refuse les connexions entrantes non sollicitées"
                    Label { text: s.firewall ? "Actif" : "Inactif"; color: s.firewall ? win.good : win.amber; font.pixelSize: 13 }
                }
                SettingRow {
                    title: "Système en lecture seule"
                    sub: "Les fichiers du système ne peuvent pas être modifiés par un programme"
                    Label { text: "Actif"; color: win.good; font.pixelSize: 13 }
                }
                SettingRow {
                    last: true
                    title: "Sandbox"
                    sub: "Chaque application du système est limitée à ce dont elle a besoin (SELinux)"
                    Label { text: s.selinux ? "Actif" : "Inactif"; color: s.selinux ? win.good : win.amber; font.pixelSize: 13 }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Caption { text: "Dernières analyses"; Layout.leftMargin: 4; Layout.fillWidth: true }
                Pill { text: "Analyser un fichier…"; onClicked: backend.scanFile() }
            }
            Card {
                Repeater {
                    model: history
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        sub: modelData.title
                        glyph: mark(modelData.state)
                        glyphTint: tint(modelData.state)
                        last: index === history.length - 1
                        Label { text: modelData.date; color: win.inkFaint; font.pixelSize: 12 }
                    }
                }
                Empty { visible: history.length === 0; text: win.loading ? "Lecture…" : "Aucun programme analysé pour l'instant." }
            }
        }
    }

    Component {
        id: pageEspace
        ColumnLayout {
            spacing: 18
            readonly property var disques: (win.d.espace || {}).disques || []
            Label {
                Layout.fillWidth: true; Layout.leftMargin: 4; Layout.rightMargin: 4
                wrapMode: Text.WordWrap; color: win.inkSoft; font.pixelSize: 13
                text: "Cette page montre comment le disque est partagé et ce qui est possible. Elle ne modifie rien."
            }
            Repeater {
                model: parent.disques
                delegate: ColumnLayout {
                    id: unDisque
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 10
                    Caption { text: unDisque.modelData.nom + " · " + unDisque.modelData.taille; Layout.leftMargin: 4 }
                    Card {
                        // la barre du disque : chaque partition à sa largeur, la place libre en creux
                        Item {
                            Layout.fillWidth: true
                            implicitHeight: 54
                            Row {
                                id: barreDisque
                                x: 18; y: 18; width: parent.width - 36; height: 18
                                spacing: 2
                                Repeater {
                                    model: unDisque.modelData.segments
                                    delegate: Rectangle {
                                        required property var modelData
                                        width: Math.max(4, (barreDisque.width - 2 * (unDisque.modelData.segments.length - 1)) * modelData.part)
                                        height: barreDisque.height
                                        radius: 4
                                        color: modelData.role === "aetheros" ? win.accent
                                             : modelData.role === "windows" ? win.inkSoft
                                             : modelData.role === "libre" ? "transparent" : win.veil(0.22)
                                        border.width: modelData.role === "libre" ? 1 : 0
                                        border.color: win.veil(0.35)
                                    }
                                }
                            }
                        }
                        Repeater {
                            model: unDisque.modelData.segments
                            delegate: SettingRow {
                                required property var modelData
                                required property int index
                                title: modelData.nom
                                sub: modelData.detail
                                last: index === unDisque.modelData.segments.length - 1
                                glyph: "M4.600 4h10.800a1.600 1.600 0 0 1 1.600 1.600v8.800a1.600 1.600 0 0 1-1.600 1.600H4.600A1.600 1.600 0 0 1 3 14.400V5.600A1.600 1.600 0 0 1 4.600 4z"
                                glyphTint: modelData.role === "aetheros" ? win.accentInk : win.inkSoft
                                Label { text: modelData.taille; color: win.inkSoft; font.pixelSize: 13 }
                            }
                        }
                    }
                    Caption { text: "Ce qui est possible"; Layout.leftMargin: 4 }
                    Card {
                        Repeater {
                            model: unDisque.modelData.lignes
                            delegate: SettingRow {
                                required property var modelData
                                required property int index
                                title: modelData.titre
                                sub: modelData.sub
                                last: index === unDisque.modelData.lignes.length - 1
                                glyph: modelData.action === "refus" ? "M10 3.600a6.400 6.400 0 1 0 0 12.800a6.400 6.400 0 1 0 0-12.800zM5.500 14.500l9-9"
                                                                    : "M4 10.600l4 4 8-9"
                                glyphTint: modelData.action === "refus" ? win.inkFaint : win.good
                            }
                        }
                    }
                }
            }
            Empty { visible: parent.disques.length === 0; text: win.loading ? "Lecture…" : "Aucun disque fixe à afficher." }
        }
    }

    Component {
        id: pageMaj
        ColumnLayout {
            spacing: 18
            readonly property var m: win.d.maj
            readonly property var u: backend.update
            readonly property bool running: u.state === "running"
            property string asking: ""
            Card {
                SettingRow {
                    implicitHeight: 92
                    last: !running
                    title: u.state === "newer" && !running ? "Une version plus récente est disponible"
                         : m.restart ? "Une nouvelle version est prête"
                         : u.state === "uptodate" ? "AetherOS est à jour"
                         : running ? "Mise à jour en cours"
                         : u.state === "error" ? "La mise à jour n'a pas abouti" : "Version installée"
                    sub: u.state === "newer" && !running ? "Installez-la avant de redémarrer : un seul redémarrage suffira."
                       : m.restart ? "Elle sera active après un redémarrage. Vos fichiers ne sont pas modifiés."
                       : running ? u.text + (u.part < 0 ? "…" : "")
                       : u.state === "error" ? u.text
                       : (m.version ? "Version " + m.version + (m.date ? " · du " + m.date : "") : "Lecture de la version…")
                    glyph: m.restart && u.state !== "newer" ? "M4 10.6l4 4 8-9"
                         : "M16.5 10a6.5 6.5 0 0 1-11.6 4M3.5 10a6.5 6.5 0 0 1 11.6-4M15.4 3v3.2h-3.2M4.6 17v-3.2h3.2"
                    glyphTint: u.state === "error" ? win.red : m.restart && u.state !== "newer" ? win.good : win.accentInk
                    Label {
                        visible: running && u.part >= 0
                        text: Math.floor(u.part * 100) + " %"
                        color: win.ink; font.pixelSize: 22; font.weight: Font.DemiBold
                    }
                    Pill { visible: !m.restart && !running; text: "Mettre à jour"; primary: true; onClicked: backend.startUpdate() }
                    Pill { visible: m.restart === true && !running && u.state !== "newer"; text: "Chercher une autre version"; onClicked: backend.chercherPlusRecent() }
                    Pill { visible: m.restart === true && !running && u.state === "newer"; text: "Installer"; primary: true; onClicked: backend.startUpdate() }
                    Pill { visible: m.restart === true && !running; text: "Redémarrer"; primary: u.state !== "newer"; onClicked: backend.restart() }
                }
                // La barre : où en est la mise à jour (le téléchargement en fait les neuf dixièmes, la
                // préparation de la version le reste), ou un trait qui passe tant qu'on ne le sait pas
                // (recherche). Dessous : ce qui est reçu à gauche, la vitesse et le temps restant à droite.
                Item {
                    visible: running
                    Layout.fillWidth: true
                    implicitHeight: u.detail ? 44 : 22
                    Label {
                        visible: !!u.detail
                        x: 18; y: 16
                        text: u.detail || ""
                        color: win.inkSoft; font.pixelSize: 12
                    }
                    Label {
                        visible: !!u.rythme
                        anchors.right: parent.right; anchors.rightMargin: 18; y: 16
                        text: u.rythme || ""
                        color: win.inkSoft; font.pixelSize: 12
                    }
                    Rectangle {
                        id: voie
                        x: 18; width: parent.width - 36; height: 6; radius: 3
                        color: win.veil(0.1)
                        clip: true
                        Rectangle {
                            visible: u.part >= 0
                            width: Math.max(u.part > 0 ? 6 : 0, voie.width * Math.max(0, u.part)); height: 6; radius: 3
                            color: win.accent
                            Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                        }
                        Rectangle {
                            visible: u.part < 0
                            width: voie.width * 0.3; height: 6; radius: 3; color: win.accent
                            NumberAnimation on x { running: pageMajBarre.visible && u.part < 0; from: -voie.width * 0.3; to: voie.width; duration: 1500; loops: Animation.Infinite }
                        }
                    }
                    id: pageMajBarre
                }
            }
            Caption { text: "Fonctionnement"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Rollback"
                    sub: "La version précédente reste disponible au démarrage"
                    glyph: "M10 2.600l5.400 2a.6.6 0 0 1 .4.600v4c0 3.600-2.300 6.300-5.500 7.900a.7.7 0 0 1-.6 0c-3.200-1.600-5.500-4.300-5.500-7.900v-4a.6.6 0 0 1 .4-.600z"
                }
                SettingRow {
                    last: true
                    title: "Données conservées"
                    sub: "Fichiers, jeux et réglages ne sont jamais touchés"
                    glyph: "M3.400 6.500a2 2 0 0 1 2-2h2.400a1.600 1.600 0 0 1 1.300.6l.6.800a1.600 1.600 0 0 0 1.300.6h3.600a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2H5.400a2 2 0 0 1-2-2z"
                }
            }
            Caption { text: "Récupération"; Layout.leftMargin: 4 }
            Card {
                SettingRow {
                    title: "Rollback"
                    sub: m.previous && m.previous.version ? (asking === "rollback" ? "Le système redémarrera sur la version " + m.previous.version + ". Vos fichiers ne changent pas."
                                                                                     : "Version " + m.previous.version + (m.previous.date ? " · du " + m.previous.date : ""))
                                                          : "Aucune version précédente pour le moment"
                    glyph: "M4.500 8.500h8a3.500 3.500 0 0 1 0 7H9M7.500 5.500l-3 3 3 3"
                    Pill { visible: !!(m.previous && m.previous.version) && asking !== "rollback"; text: "Rollback"; onClicked: asking = "rollback" }
                    Pill { visible: asking === "rollback"; text: "Annuler"; onClicked: asking = "" }
                    Pill { visible: asking === "rollback"; text: "Confirmer"; primary: true; onClicked: { asking = ""; backend.rollback() } }
                }
                SettingRow {
                    title: "Réinitialiser le bureau"
                    sub: asking === "bureau" ? "Barre des tâches, raccourcis, thème et fenêtres reprennent leurs réglages par défaut. La session se ferme ; vos fichiers et programmes ne changent pas."
                                             : "Si le bureau est dérangé. Les anciens réglages sont gardés dans une sauvegarde."
                    glyph: "M3 4.500h14v9H3zM7 16.500h6"
                    Pill { visible: asking !== "bureau"; text: "Réinitialiser"; onClicked: asking = "bureau" }
                    Pill { visible: asking === "bureau"; text: "Annuler"; onClicked: asking = "" }
                    Pill { visible: asking === "bureau"; text: "Réinitialiser et fermer la session"; danger: true; onClicked: { asking = ""; backend.resetDesktop() } }
                }
                SettingRow {
                    last: true
                    title: "Reset complet"
                    sub: "Depuis la clé USB d'AetherOS, option « Effacer le disque » (sauvegardez avant)"
                    glyph: "M10 3v9M6.500 8.500l3.500 3.500 3.500-3.500M4 15.500h12"
                }
            }
        }
    }

    // bords et coins qu'on tire pour redimensionner (la fenêtre n'a plus le cadre du système)
    Bords {}
}
