// Magasin d'AetherOS. Reçoit l'objet `backend` (voir aetheros_magasin.py).
// Même système de design que les Paramètres (dossier commun/AetherOS) : panneau en verre sur le fond
// d'écran flouté, horizon sous la barre de titre, barre flottante des rayons, un seul accent cyan.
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
    title: backend.modeJeux ? "Jeux" : "Magasin"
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
    // « Jeux » : la bibliothèque et les lanceurs. Magasin : les lanceurs, les applications, les programmes.
    readonly property var rayons: tousRayons.filter(r => backend.modeJeux ? r.groupe === "jeux" || r.key === "lanceurs" : r.groupe !== "jeux")
    readonly property var tousRayons: [
        { key: "bibliotheque", groupe: "jeux", title: "Bibliothèque", sub: "Tous vos jeux, quel que soit le launcher", glyph: "M4 4.2h3.2v11.6H4zM8.4 4.2h3.2v11.6H8.4zM13 5.3l2.9-.8 2.9 10.7-2.9.8z" },
        { key: "lanceurs", groupe: "magasin", title: "Launchers de jeux", sub: "Steam, Epic, Battle.net et les autres, prêts en un clic", glyph: "M6.5 7.2h7a3.3 3.3 0 0 1 3.3 3.3v.6a2.900 2.900 0 0 1-5.200 1.800l-.4-.5H8.800l-.4.500A2.900 2.900 0 0 1 3.200 11.100v-.6a3.300 3.300 0 0 1 3.300-3.300zM6.800 9.400v2M5.800 10.400h2M13.200 10.400h.1" },
        { key: "applications", groupe: "magasin", title: "Applications", sub: "Les applications Linux du catalogue Flathub", glyph: "M4.200 4.200h4.600v4.600H4.200zM11.200 4.200h4.600v4.600h-4.600zM4.200 11.200h4.600v4.600H4.200zM11.200 11.200h4.600v4.600h-4.600z" },
        { key: "programmes", groupe: "moi", title: "Mes programmes", sub: "Les programmes Windows installés par double-clic", glyph: "M5 4.2h10a2 2 0 0 1 2 2v7.600a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6.2a2 2 0 0 1 2-2zM3 8.100h14" }
    ]

    // ---- bibliothèque de jeux
    readonly property bool biblio: backend.rayon === "bibliotheque"
    property int filtreJeux: 0              // 0 : tous, 1 : installés, 2 : à installer
    property var jeuxVus: []                // les jeux affichés (sans leur avancement : il change sans cesse)
    property var parts: ({})                // clé du jeu -> part téléchargée
    property string empreinteJeux: ""
    property int suivi: 0                   // après une installation demandée : on relit le disque un moment
    // la fiche ouverte (clé du jeu, vide : la grille) ; le jeu est relu dans la liste à chaque changement
    property string ficheCle: ""
    readonly property var ficheJeu: {
        if (ficheCle === "") return null
        var tous = (backend.data.bibliotheque || {}).jeux || []
        for (var i = 0; i < tous.length; i++) if (tous[i].cle === ficheCle) return tous[i]
        return null
    }
    function jeuComplet(cle) {
        var tous = (backend.data.bibliotheque || {}).jeux || []
        for (var i = 0; i < tous.length; i++) if (tous[i].cle === cle) return tous[i]
        return null
    }
    function ouvrirFiche(cle) {
        ficheCle = cle
        backend.demanderVisuel(cle, "fond")
        backend.demanderVisuel(cle, "banniere")
        backend.demanderFiche(cle)
    }
    function sansAccents(t) { return (t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "") }
    // Les jeux à montrer : installés d'abord, puis par nom. La vue n'est refaite que si la liste change
    // vraiment ; l'avancement d'un téléchargement passe par `parts`, sans la refaire.
    function majJeux(haut) {
        var tous = (backend.data.bibliotheque || {}).jeux || [], vus = [], p = {}
        var mots = sansAccents(recherche.text).split(/\s+/).filter(function (m) { return m !== "" })
        for (var i = 0; i < tous.length; i++) {
            var j = tous[i]
            p[j.cle] = j.part
            if (!win.biblio) continue
            if (filtreJeux === 1 && j.etat === "a_installer") continue
            if (filtreJeux === 2 && j.etat !== "a_installer") continue
            var texte = sansAccents(j.nom + " " + j.lanceur)
            if (!mots.every(function (m) { return texte.indexOf(m) >= 0 })) continue
            vus.push({ cle: j.cle, source: j.source, lanceur: j.lanceur, nom: j.nom, image: j.image, etat: j.etat, taille: j.taille, dossier: j.dossier,
                       forcable: j.forcable, forcee: j.forcee || "", rang: i })
        }
        vus.sort(function (a, b) { return ((a.etat === "a_installer") - (b.etat === "a_installer")) || (a.rang - b.rang) })
        parts = p
        var e = JSON.stringify(vus)
        if (e === empreinteJeux) return
        empreinteJeux = e
        var y = haut ? 0 : grille.contentY
        jeuxVus = vus
        grille.contentY = Math.max(0, Math.min(y, grille.contentHeight - grille.height))
    }
    onFiltreJeuxChanged: majJeux(true)
    onActiveChanged: if (active && biblio) backend.refresh("bibliotheque")
    // Ce que chaque lanceur apporte (une case par lanceur dont on sait lire le compte), et ce qu'il manque
    // pour voir les autres jeux
    readonly property var sourcesJeux: {
        var s = (backend.data.bibliotheque || {}).sources || [], r = []
        for (var i = 0; i < s.length; i++)
            if (s[i].nombre > 0 || s[i].duCompte > 0 || (s[i].connectable && (s[i].connecte || s[i].etat !== "absent"))) r.push(s[i])
        return r
    }
    function texteSource(s) {
        if (s.coche === false && s.duCompte > 0)
            return s.nom + " · " + (s.nombre > 0 ? s.nombre + (s.nombre > 1 ? " installés" : " installé") : "compte non repris")
        if (s.nombre === 0) return s.nom
        return s.nom + " · " + s.nombre + (s.nombre > 1 ? " jeux" : " jeu")
    }
    readonly property string manqueJeux: {
        var b = backend.data.bibliotheque || {}, s = b.sources || [], r = []
        var steam = s.find(function (x) { return x.id === "steam" })
        if (steam && steam.etat === "installes") r.push("Steam : seuls les jeux installés sont visibles pour l'instant. Ouvrez Steam une fois, connecté à votre compte.")
        else if (steam && steam.etat === "deconnecte") r.push("Steam : ouvrez-le une fois et connectez-vous pour voir vos jeux.")
        if (b.heroic === false) r.push("Epic, GOG et Amazon : installez Heroic dans l'onglet Launchers.")
        else if (s.length && !s.some(function (x) { return (x.id === "legendary" || x.id === "gog" || x.id === "nile") && x.etat === "pret" }))
            r.push("Epic, GOG et Amazon : connectez vos comptes dans Heroic.")
        return r.join("  ")
    }
    Timer {
        interval: 5000; repeat: true
        running: win.biblio && win.visible && (((backend.data.bibliotheque || {}).enCours || 0) > 0 || win.suivi > 0)
        onTriggered: { if (win.suivi > 0) win.suivi--; backend.refresh("bibliotheque") }
    }

    function badgeColor(b) { return b === "natif" ? win.good : b === "compatible" ? Theme.info : b === "reglages" ? win.amber : win.red }

    Connections {
        target: backend
        function onRaiseRequested() { win.hide(); reopen.restart() }
        function onNoticeChanged() { if (backend.notice.text) noticeTimer.restart() }
        function onRechercheDemandee(texte) { recherche.text = texte; frappe.stop() }
        function onDataChanged() { win.majJeux(false) }
        // le champ de recherche filtre la bibliothèque, ou cherche dans le catalogue : il repart vide
        function onRayonChanged() { win.ficheCle = ""; if (win.biblio || win.dernierRayon === "bibliotheque") { recherche.text = ""; frappe.stop() } win.dernierRayon = backend.rayon; win.majJeux(true) }
    }
    property string dernierRayon: ""
    Component.onCompleted: { dernierRayon = backend.rayon; majJeux(true) }
    Timer { id: reopen; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }
    Timer { id: noticeTimer; interval: 9000; onTriggered: backend.clearNotice() }
    Shortcut { sequence: "Ctrl+F"; onActivated: { backend.open(backend.modeJeux ? "bibliotheque" : "applications"); recherche.forceActiveFocus() } }
    Shortcut { sequence: "F5"; onActivated: backend.refresh(backend.rayon) }
    Shortcut { sequence: "Escape"; enabled: win.ficheCle !== "" && !menuJeu.opened && !editeur.opened; onActivated: win.ficheCle = "" }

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
        font.family: win.face
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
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
    component Pill: Button {
        id: pill
        // réponse au clic : le bouton s'enfonce à peine, et revient avec un léger rebond
        scale: down ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        property bool primary: false
        property bool danger: false
        property bool accentue: false       // contour et texte cyan tant qu'il n'est pas `primary`
        property real rayon: Theme.rayonBouton    // à régler d'après le contenant quand il n'est pas une carte
        implicitHeight: 32
        leftPadding: 14; rightPadding: 14
        font.family: win.face; font.pixelSize: 13; font.weight: Font.DemiBold
        contentItem: Text {
            text: pill.text; font: pill.font
            color: pill.primary ? Theme.surAccent : pill.danger ? win.red : pill.accentue ? win.accentInk : win.ink
            opacity: pill.enabled ? 1 : 0.45
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: pill.rayon
            color: pill.primary ? (pill.down ? Qt.darker(win.accent, 1.12) : win.accent)
                                : (pill.down ? win.veil(0.11) : pill.hovered ? win.veil(0.08) : win.veil(0.045))
            border.width: 1
            border.color: pill.activeFocus ? win.ink : pill.primary ? "transparent"
                        : pill.accentue ? Qt.rgba(win.accentInk.r, win.accentInk.g, win.accentInk.b, 0.45) : win.hairline
            Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
            Lisere { force: pill.primary && pill.enabled ? 1 : 0; halo: force > 0; teinte: win.accent; Behavior on force { NumberAnimation { duration: Theme.dureeBreve } } }
        }
    }
    // Un champ de formulaire : son titre au-dessus, la saisie dans un cadre qui s'éclaire quand on y écrit
    component Champ: Column {
        id: champ
        property string titre: ""
        property alias text: saisieChamp.text
        property alias placeholder: saisieChamp.placeholderText
        property alias lectureSeule: saisieChamp.readOnly
        property alias saisie: saisieChamp
        signal frappe()         // la personne a tapé (pas un remplissage par le programme)
        signal valide()         // Entrée
        spacing: 5
        Caption { text: champ.titre; color: win.inkFaint }
        Rectangle {
            width: champ.width
            height: 34
            radius: Theme.rayonDedans(Theme.rayonPanneau, 22)
            color: win.veil(saisieChamp.activeFocus ? 0.09 : 0.05)
            border.width: 1
            border.color: saisieChamp.activeFocus ? win.accentInk : win.hairline
            TextField {
                id: saisieChamp
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                verticalAlignment: TextInput.AlignVCenter
                background: null
                color: win.ink
                font.family: win.face; font.pixelSize: 13
                selectionColor: win.accent
                selectedTextColor: Theme.surAccent
                placeholderTextColor: win.inkFaint
                selectByMouse: true
                Accessible.name: champ.titre
                onTextEdited: champ.frappe()
                onAccepted: champ.valide()
            }
        }
    }
    // Niveau de compatibilité : un petit anneau, comme l'estimation de la fenêtre de compatibilité.
    // Plein : natif. Trois quarts : compatible. Moitié : des réglages à faire. Quart : Windows seulement.
    component Niveau: Row {
        id: niveau
        property string kind: ""
        property string label: ""
        readonly property real part: kind === "natif" ? 1 : kind === "compatible" ? 0.75 : kind === "reglages" ? 0.5 : 0.25
        spacing: 7
        Shape {
            width: 14; height: 14
            anchors.verticalCenter: parent.verticalCenter
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: win.veil(0.16); strokeWidth: 2; fillColor: "transparent"
                PathAngleArc { centerX: 7; centerY: 7; radiusX: 6; radiusY: 6; startAngle: 0; sweepAngle: 360 }
            }
            ShapePath {
                strokeColor: win.badgeColor(niveau.kind); strokeWidth: 2; fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                PathAngleArc { centerX: 7; centerY: 7; radiusX: 6; radiusY: 6; startAngle: -90; sweepAngle: 360 * niveau.part }
            }
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: niveau.label
            color: win.ink
            font.family: win.face; font.pixelSize: 12; font.weight: Font.Medium
        }
    }

    // Icône de l'application (catalogue Flathub), ou logo du lanceur, au centre d'une orbite.
    // À défaut des deux : l'initiale. Pendant un téléchargement, l'orbite se remplit (trait fixe)
    // et une étoile filante en fait le tour.
    component Tile: Item {
        id: tile
        property string source: ""
        property string letter: "?"
        property string logo: ""            // tracé SVG du logo, dans une case de 24
        property var prog: null             // téléchargement en cours : { texte, pourcent }
        readonly property bool image: tileImage.status === Image.Ready
        readonly property bool actif: !!prog
        readonly property real part: actif ? Math.max(0, Math.min(1, prog.pourcent / 100)) : 0
        implicitWidth: 52; implicitHeight: 52
        Image {
            id: tileImage
            anchors.fill: parent; anchors.margins: 2
            source: tile.source
            sourceSize.width: 128; sourceSize.height: 128
            fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true
            scale: tile.actif ? 0.7 : 1
            Behavior on scale { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
        }
        Item {
            anchors.centerIn: parent
            width: 52; height: 52
            scale: tile.width / 52
            Rectangle { anchors.centerIn: parent; visible: !tile.image; width: 38; height: 38; radius: 19; color: win.veil(0.06) }
            Shape {
                anchors.fill: parent
                visible: !tile.image || tile.actif
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: win.veil(0.14); strokeWidth: 1; fillColor: "transparent"
                    PathAngleArc { centerX: 26; centerY: 26; radiusX: 25; radiusY: 25; startAngle: 0; sweepAngle: 360 }
                }
            }
            // avancement : un trait fixe qui se remplit depuis le haut
            Shape {
                anchors.fill: parent
                visible: tile.actif
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: Qt.rgba(win.accentInk.r, win.accentInk.g, win.accentInk.b, 0.42); strokeWidth: 1.4; fillColor: "transparent"
                    capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: 26; centerY: 26; radiusX: 25; radiusY: 25; startAngle: -90; sweepAngle: 360 * trainee.part }
                }
            }
            QtObject { id: trainee; property real part: tile.part; Behavior on part { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } } }
            // l'étoile filante : une tête brillante avec son halo, et une traînée qui s'affine en pointe
            Item {
                id: bille
                anchors.fill: parent
                visible: tile.actif
                RotationAnimation on rotation { running: tile.actif; loops: Animation.Infinite; from: 0; to: 360; duration: 1500 }
                Repeater {
                    model: 44
                    delegate: Rectangle {
                        required property int index
                        readonly property real recul: (index + 1) / 44                 // 0 : tête, 1 : pointe
                        readonly property real a: (-90 - 125 * recul) * Math.PI / 180
                        readonly property real taille: 3.8 * (1 - recul) + 0.4
                        width: taille; height: taille; radius: taille / 2
                        x: 26 + 25 * Math.cos(a) - taille / 2
                        y: 26 + 25 * Math.sin(a) - taille / 2
                        color: win.dark ? Qt.rgba(0.9 * (1 - recul) * (1 - recul), 0.76 + 0.23 * (1 - recul), 1, 1) : win.accentInk
                        opacity: (1 - recul) * (1 - recul)
                    }
                }
                Shape {
                    x: 26 - 11; y: 1 - 11; width: 22; height: 22
                    ShapePath {
                        strokeColor: "transparent"
                        fillGradient: RadialGradient {
                            centerX: 11; centerY: 11; focalX: 11; focalY: 11
                            centerRadius: 11
                            GradientStop { position: 0; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, win.dark ? 0.7 : 0.5) }
                            GradientStop { position: 0.4; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.2) }
                            GradientStop { position: 1; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0) }
                        }
                        PathAngleArc { centerX: 11; centerY: 11; radiusX: 11; radiusY: 11; startAngle: 0; sweepAngle: 360 }
                    }
                }
                Rectangle { x: 26 - 2.4; y: 1 - 2.4; width: 4.8; height: 4.8; radius: 2.4; color: win.dark ? Theme.accentPale : win.accentInk }
            }
            Label { anchors.centerIn: parent; visible: !tile.image && tile.logo === ""; text: tile.letter; font.pixelSize: 18; font.weight: Font.DemiBold }
            // Logo du lanceur : dessiné une fois en image à partir de son tracé (rendu identique sur
            // toutes les cartes graphiques ; le tracé rempli à la volée laissait un trait sur certaines).
            Image {
                visible: !tile.image && tile.logo !== ""
                anchors.centerIn: parent
                width: 22; height: 22
                sourceSize: Qt.size(66, 66)
                smooth: true
                mipmap: true
                source: tile.logo === "" ? "" : "data:image/svg+xml;utf8," + encodeURIComponent(
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="' + (win.dark ? "#f5f5f7" : "#1d1d1f") + '" d="' + tile.logo + '"/></svg>')
            }
        }
    }

    // Fiche d'une application ou d'un lanceur : un carreau de verre éclairé par le haut. Au survol,
    // le reflet devient une ligne d'horizon et l'action principale s'allume.
    component AppCard: Item {
        id: card
        required property var modelData
        required property int index
        readonly property var prog: backend.progress[modelData.type === "windows" ? modelData.id : (modelData.flatpak || modelData.id)]
        readonly property bool eveil: hover.hovered || action.visualFocus
        width: grid.cellWidth - 14
        height: grid.cellHeight - 14
        HoverHandler { id: hover }
        // les fiches de la première vue arrivent l'une après l'autre ; celles qu'on fait défiler, tout de suite
        Apparition { cible: card; rang: card.index; actif: card.index < 9 && grid.contentY < 20 }
        Rectangle {
            id: fiche
            anchors.fill: parent
            radius: Theme.rayonFiche
            color: card.eveil ? (win.dark ? win.veil(0.085) : Qt.rgba(1, 1, 1, 0.9)) : win.surface
            border.width: 1
            border.color: win.veil(0.045)
            Behavior on color { ColorAnimation { duration: Theme.duree } }
        }
        // lueur de l'horizon, au survol
        Item {
            id: lueur
            width: card.width * 0.7; height: width
            x: (card.width - width) / 2
            y: -height / 2
            opacity: card.eveil ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.duree } }
            transform: Scale { origin.y: lueur.height / 2; yScale: 40 / lueur.height }
            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeColor: "transparent"
                    fillGradient: RadialGradient {
                        centerX: lueur.width / 2; centerY: lueur.height / 2; focalX: centerX; focalY: centerY
                        centerRadius: lueur.width / 2
                        GradientStop { position: 0; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, win.dark ? 0.26 : 0.34) }
                        GradientStop { position: 0.4; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.08) }
                        GradientStop { position: 1; color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0) }
                    }
                    PathAngleArc { centerX: lueur.width / 2; centerY: lueur.height / 2; radiusX: lueur.width / 2; radiusY: lueur.width / 2; startAngle: 0; sweepAngle: 360 }
                }
            }
        }
        // reflet du bord haut
        Rectangle {
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 32
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 0.5; color: card.eveil ? win.accentInk : (win.dark ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.95)) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10
            RowLayout {
                spacing: 14
                Tile { prog: card.prog || null; source: card.modelData.icone || ""; logo: card.modelData.logo || ""; letter: (card.modelData.lettre || card.modelData.nom || "?").charAt(0).toUpperCase() }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label { text: card.modelData.nom; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Label { text: card.modelData.resume || ""; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true }
                }
            }
            Text {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: card.modelData.raison || ""
                color: win.inkFaint
                font.family: win.face
                font.pixelSize: 12
                lineHeight: 1.15
                wrapMode: Text.WordWrap
                elide: Text.ElideRight
                maximumLineCount: 2
            }
            RowLayout {
                spacing: 8
                Niveau { visible: !card.prog; kind: card.modelData.badge; label: card.modelData.badgeTexte }
                Label {
                    visible: !card.prog
                    Layout.fillWidth: true
                    text: card.modelData.methode ? "·  " + card.modelData.methode : ""
                    color: win.inkFaint
                    font.pixelSize: 12
                }
                // téléchargement : la bille tourne autour du logo, l'avancement s'écrit ici
                Label {
                    visible: !!card.prog
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    verticalAlignment: Text.AlignVCenter
                    text: card.prog ? card.prog.texte.replace("…", "") + (card.prog.pourcent > 0 ? "  ·  " + card.prog.pourcent + " %" : "") : ""
                    color: win.accentInk
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }
                Pill {
                    visible: !card.prog && card.modelData.installe
                             && ((card.modelData.type === "flatpak" && !card.modelData.flatpak) || card.modelData.type === "web")
                    rayon: Theme.rayonDedans(fiche.radius, 16)
                    text: "Retirer"
                    danger: true
                    onClicked: card.modelData.type === "web" ? backend.removeWeb(card.modelData.id) : backend.removeFlatpak(card.modelData.id)
                }
                Pill {
                    id: action
                    visible: !card.prog
                    rayon: Theme.rayonDedans(fiche.radius, 16)      // dans le coin de la fiche, à 16 de ses bords
                    accentue: !card.modelData.installe
                    primary: !card.modelData.installe && (card.eveil || hovered)
                    text: card.modelData.installe ? "Ouvrir" : card.modelData.type === "web" ? "Ajouter au menu" : "Installer"
                    onClicked: {
                        if (card.modelData.type === "systeme")
                            backend.openSystem(card.modelData.id)
                        else if (card.modelData.type === "winget")
                            card.modelData.installe ? backend.open("programmes") : backend.installWindows(card.modelData.id)
                        else if (card.modelData.type === "web")
                            card.modelData.installe ? backend.openWeb(card.modelData.id) : backend.addWeb(card.modelData.id)
                        else if (card.modelData.installe)
                            card.modelData.type === "flatpak" && !card.modelData.flatpak ? backend.openFlatpak(card.modelData.id) : backend.openLauncher(card.modelData.id)
                        else
                            card.modelData.flatpak !== undefined || card.modelData.type === "windows" ? backend.installLauncher(card.modelData.id) : backend.installFlatpak(card.modelData.id)
                    }
                }
            }
        }
    }

    // Un jeu de la bibliothèque : sa jaquette, son nom, son lanceur et son état. L'action (jouer,
    // installer) apparaît sur la jaquette au survol ; Entrée la déclenche aussi ; un clic ouvre la fiche du jeu.
    component Jeu: Item {
        id: jeu
        required property var modelData
        required property int index
        readonly property bool eveil: survol.hovered || activeFocus || action.visualFocus
        readonly property bool present: modelData.etat === "installe"
        readonly property bool enCours: modelData.etat === "telechargement"
        readonly property real part: { var p = win.parts[modelData.cle]; return p === undefined ? 0 : p }
        width: grille.cellWidth - 14
        height: grille.cellHeight - 14
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: modelData.nom + ", " + etatTexte.text
        function agir() {
            if (jeu.enCours) return
            if (jeu.present) backend.jouer(modelData.cle)
            else { win.suivi = 36; backend.installerJeu(modelData.cle) }
        }
        Keys.onReturnPressed: agir()
        Keys.onEnterPressed: agir()
        Keys.onSpacePressed: win.ouvrirFiche(modelData.cle)
        Keys.onMenuPressed: menuJeu.ouvrir(jeu.modelData, jeu.mapToItem(null, 20, 40))
        HoverHandler { id: survol }
        Apparition { cible: jeu; rang: jeu.index; actif: jeu.index < 12 && grille.contentY < 20 }
        Item {
            id: affiche
            width: parent.width
            height: Math.round(width * 1.5)
            Rectangle { anchors.fill: parent; radius: Theme.rayonFiche; color: win.surface }
            // pas de jaquette (jeu ancien, hors connexion) : le nom, simplement
            Text {
                visible: jaquette.status !== Image.Ready
                anchors.centerIn: parent
                width: parent.width - 28
                text: jeu.modelData.nom
                color: win.inkSoft
                font.family: win.face; font.pixelSize: 15; font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                maximumLineCount: 5
                elide: Text.ElideRight
            }
            Image {
                id: jaquette
                anchors.fill: parent
                // l'image mesurée par la recherche quand elle est arrivée ; d'ici là, celle du lanceur
                source: { var v = backend.visuels[jeu.modelData.cle + "|affiche"]; return v !== undefined ? v : jeu.modelData.image }
                sourceSize.width: 400
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                visible: false
            }
            Rectangle { id: forme; anchors.fill: parent; radius: Theme.rayonFiche; visible: false; layer.enabled: true }
            MultiEffect { anchors.fill: parent; visible: jaquette.status === Image.Ready; source: jaquette; maskEnabled: true; maskSource: forme }
            // téléchargement : la jaquette se couvre d'un voile, le trait du bas avance
            Rectangle { anchors.fill: parent; radius: Theme.rayonFiche; visible: jeu.enCours; color: Qt.rgba(0, 0, 0, 0.5) }
            Item {
                visible: jeu.enCours
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 14
                height: 4
                Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(1, 1, 1, 0.22) }
                Rectangle {
                    height: parent.height; radius: 2; color: win.accent
                    width: parent.width * Math.max(0, Math.min(1, jeu.part))
                    Behavior on width { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } }
                }
            }
            // l'action, au survol : sur un dégradé qui garde le bouton lisible quelle que soit l'image
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                height: 86
                radius: Theme.rayonFiche
                visible: opacity > 0
                opacity: jeu.eveil && !jeu.enCours ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.dureeBreve } }
                gradient: Gradient {
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.78) }
                }
            }
            Pill {
                id: action
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 12
                rayon: Theme.rayonDedans(Theme.rayonFiche, 12)
                visible: opacity > 0
                opacity: jeu.eveil && !jeu.enCours ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.dureeBreve } }
                primary: true
                text: jeu.present ? "Jouer" : "Installer"
                onClicked: jeu.agir()
            }
            Rectangle {
                anchors.fill: parent
                radius: Theme.rayonFiche
                color: "transparent"
                border.width: 1
                border.color: jeu.activeFocus ? win.ink : jeu.eveil ? Qt.rgba(win.accentInk.r, win.accentInk.g, win.accentInk.b, 0.6) : win.veil(0.07)
                Behavior on border.color { ColorAnimation { duration: Theme.dureeBreve } }
            }
            TapHandler {
                acceptedButtons: Qt.LeftButton
                onTapped: { jeu.forceActiveFocus(); win.ouvrirFiche(jeu.modelData.cle) }
            }
            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: (point) => menuJeu.ouvrir(jeu.modelData, affiche.mapToItem(null, point.position.x, point.position.y))
            }
        }
        Label {
            anchors.top: affiche.bottom; anchors.topMargin: 8
            anchors.left: parent.left; anchors.right: parent.right
            anchors.leftMargin: 2
            text: jeu.modelData.nom
            font.pixelSize: 13; font.weight: Font.DemiBold
        }
        Label {
            id: etatTexte
            anchors.top: affiche.bottom; anchors.topMargin: 27
            anchors.left: parent.left; anchors.right: parent.right
            anchors.leftMargin: 2
            text: jeu.enCours ? "Téléchargement" + (jeu.part >= 0 ? " · " + Math.round(jeu.part * 100) + " %" : "")
                              : jeu.modelData.source === "perso" ? jeu.modelData.lanceur
                              : jeu.modelData.lanceur + " · " + (jeu.present ? (jeu.modelData.forcee ? "manette forcée" : (jeu.modelData.taille || "installé")) : "à installer")
            color: jeu.enCours ? win.accentInk : win.inkFaint
            font.pixelSize: 12
        }
    }

    // menu d'un jeu (clic droit)
    Popup {
        id: menuJeu
        property var jeu: ({})
        // la bannière du jeu (image large), en tête du menu quand elle existe
        readonly property string banniere: backend.visuels[(jeu.cle || "") + "|banniere"] || ""
        function ouvrir(j, p) {
            jeu = j
            backend.demanderVisuel(j.cle, "banniere")
            x = Math.max(8, Math.min(p.x, win.width - width - 8))
            y = Math.max(8, Math.min(p.y, win.height - height - 8))
            open()
        }
        readonly property var actions: {
            var l = [{ t: "Voir la fiche", a: "fiche" }]
            if (jeu.etat === "installe") l.push({ t: "Jouer", a: "jouer" })
            else if (jeu.etat === "a_installer") l.push({ t: "Installer", a: "installer" })
            if (jeu.forcable) l.push(jeu.forcee ? { t: "Ne plus forcer la manette", a: "liberer" } : { t: "Forcer la manette", a: "forcer" })
            if (jeu.dossier) l.push({ t: "Ouvrir le dossier du jeu", a: "dossier" })
            l.push({ t: "Modifier la fiche", a: "modifier" })
            if (jeu.source === "steam" && jeu.etat !== "a_installer") l.push({ t: "Désinstaller", a: "retirer" })
            if (jeu.source === "perso") l.push({ t: "Retirer de la bibliothèque", a: "oter" })
            return l
        }
        function faire(a) {
            close()
            if (a === "fiche") win.ouvrirFiche(jeu.cle)
            else if (a === "jouer") backend.jouer(jeu.cle)
            else if (a === "installer") { win.suivi = 36; backend.installerJeu(jeu.cle) }
            else if (a === "forcer") backend.forcerManette(jeu.cle, true)
            else if (a === "liberer") backend.forcerManette(jeu.cle, false)
            else if (a === "dossier") backend.openFolder(jeu.dossier)
            else if (a === "retirer") { win.suivi = 36; backend.desinstallerJeu(jeu.cle) }
            else if (a === "modifier") editeur.ouvrirPour(win.jeuComplet(jeu.cle))
            else if (a === "oter") { if (win.ficheCle === jeu.cle) win.ficheCle = ""; backend.retirerJeu(jeu.cle) }
        }
        width: 230
        padding: 6
        readonly property real rayon: 12
        background: Rectangle { radius: menuJeu.rayon; color: Theme.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: Column {
            Item {
                visible: menuJeu.banniere !== "" && enTete.status === Image.Ready
                width: menuJeu.width - 12
                height: visible ? Math.round(width * 215 / 460) + 6 : 0
                Image {
                    id: enTete
                    width: parent.width
                    height: Math.round(width * 215 / 460)
                    source: menuJeu.banniere
                    sourceSize.width: 460
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    visible: false
                }
                Rectangle { id: formeEnTete; anchors.fill: enTete; radius: Theme.rayonDedans(menuJeu.rayon, menuJeu.padding); visible: false; layer.enabled: true }
                MultiEffect { anchors.fill: enTete; source: enTete; maskEnabled: true; maskSource: formeEnTete }
            }
            Repeater {
                model: menuJeu.actions
                delegate: Rectangle {
                    id: ligneMenu
                    required property var modelData
                    width: menuJeu.width - 12
                    height: 32
                    radius: Theme.rayonDedans(menuJeu.rayon, menuJeu.padding)
                    color: zoneMenu.containsMouse ? win.veil(0.08) : "transparent"
                    Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.t; color: ligneMenu.modelData.a === "retirer" || ligneMenu.modelData.a === "oter" ? win.red : win.ink }
                    MouseArea { id: zoneMenu; anchors.fill: parent; hoverEnabled: true; onClicked: menuJeu.faire(ligneMenu.modelData.a) }
                }
            }
        }
    }

    // menu du compte d'un lanceur (les trois points de sa ligne, dans la bibliothèque)
    Popup {
        id: menuCompte
        property var source: ({})
        function ouvrir(src, p) {
            source = src
            x = Math.max(8, Math.min(p.x, win.width - width - 8))
            y = Math.max(8, Math.min(p.y, win.height - height - 8))
            open()
        }
        function faire(a) {
            close()
            if (a === "actualiser") backend.actualiserCompte(source.id)
            else if (a === "deconnecter") backend.deconnecterCompte(source.id)
        }
        width: 250
        padding: 6
        readonly property real rayon: 12
        background: Rectangle { radius: menuCompte.rayon; color: Theme.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: Column {
            Item {
                width: menuCompte.width - 12
                height: 34
                Label {
                    x: 10; width: parent.width - 20
                    anchors.verticalCenter: parent.verticalCenter
                    text: (menuCompte.source.nom || "") + (menuCompte.source.compte ? " · " + menuCompte.source.compte : "")
                    color: win.inkSoft
                    font.pixelSize: 12
                }
            }
            Repeater {
                model: [{ t: "Actualiser les jeux du compte", a: "actualiser" }, { t: "Se déconnecter", a: "deconnecter" }]
                delegate: Rectangle {
                    id: ligneCompte
                    required property var modelData
                    width: menuCompte.width - 12
                    height: 32
                    radius: Theme.rayonDedans(menuCompte.rayon, menuCompte.padding)
                    color: zoneCompte.containsMouse ? win.veil(0.08) : "transparent"
                    Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneCompte.modelData.t }
                    MouseArea { id: zoneCompte; anchors.fill: parent; hoverEnabled: true; onClicked: menuCompte.faire(ligneCompte.modelData.a) }
                }
            }
        }
    }

    // Forcer la manette d'un jeu Steam : Steam réécrit ses réglages en se fermant, il doit donc être
    // fermé pendant qu'on écrit le nôtre. On le dit avant de le faire.
    Connections {
        target: backend
        function onSteamARedemarrer(cle, actif, nom) { redemarrage.cle = cle; redemarrage.actif = actif; redemarrage.nom = nom; redemarrage.open() }
    }
    Popup {
        id: redemarrage
        property string cle: ""
        property bool actif: true
        property string nom: ""
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 420
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: Theme.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Redémarrer Steam ?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label {
                Layout.fillWidth: true
                text: "Le réglage de la manette pour « " + redemarrage.nom + " » s'écrit dans les options de Steam, qui doit être fermé pendant ce temps. Steam se ferme puis revient automatiquement. Un téléchargement en cours reprendra."
                color: win.inkSoft
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
            }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Pill { text: "Annuler"; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); onClicked: redemarrage.close() }
                Pill { text: "Redémarrer Steam"; primary: true; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); onClicked: { redemarrage.close(); backend.forcerManetteSteam(redemarrage.cle, redemarrage.actif) } }
            }
        }
    }

    // ------------------------------------------------------------------ ajouter un jeu à la main, ou modifier
    // la fiche de n'importe quel jeu. Le nom sert à retrouver le jeu dans la boutique Steam (celle qui donne
    // déjà les fiches et les images) : sa description et ses images sont proposées, et tout reste modifiable.
    Popup {
        id: editeur
        objectName: "editeur"
        property string cle: ""                 // vide : un jeu à ajouter
        property var jeu: ({})
        readonly property bool nouveau: cle === ""
        readonly property bool perso: nouveau || jeu.source === "perso"
        readonly property bool associable: nouveau || jeu.source !== "steam"
        property int steam: 0                   // jeu de la boutique associé (0 : aucun)
        property string steamNom: ""
        property int attendu: 0                 // jeu de la boutique dont la fiche est en route
        property string attenduRef: ""          // jeu trouvé hors de Steam dont la fiche est en route
        property string prisRef: ""             // … et celui dont la fiche vient de remplir le formulaire
        property var apercus: ({})              // images du jeu qu'on vient d'associer, pour les montrer
        property var choix: ({})                // type d'image -> fichier choisi, ou "" : rendre celle trouvée
        property bool cherche: false            // la liste des jeux trouvés est montrée
        property bool rempli: false             // la fiche trouvée a été versée dans le formulaire
        property string remarque: ""            // ce qu'il faut savoir de l'image qu'on vient de prendre sur le web
        readonly property var types: [{ g: "affiche", t: "Jaquette", l: 80 }, { g: "banniere", t: "Bannière", l: 257 }, { g: "fond", t: "Fond de la fiche", l: 257 }]
        function verser(dit, tout) {
            if (tout || descChamp.text === "") descChamp.text = dit.description || ""
            if (tout || studioChamp.text === "") studioChamp.text = dit.studio || ""
            if (tout || editeurChamp.text === "") editeurChamp.text = dit.editeur || ""
            if (tout || sortieChamp.text === "") sortieChamp.text = dit.sortie || ""
            if (tout || genresChamp.text === "") genresChamp.text = (dit.genres || []).join(", ")
        }
        function ouvrirPour(j) {
            cle = j ? j.cle : ""
            jeu = j || ({})
            var dit = j ? (backend.fiches[j.cle] || ({})) : ({})
            nomChamp.text = j ? j.nom : ""
            exeChamp.text = j ? (j.exe || "") : ""
            optionsChamp.text = j ? (j.arguments || "") : ""
            rempli = !j || (dit.description !== undefined && !dit.attente)
            verser(dit, true)
            steam = j ? (j.steamChoisi || 0) : 0
            steamNom = ""; attendu = 0; attenduRef = ""; prisRef = ""; apercus = ({}); choix = ({}); cherche = false; remarque = ""
            backend.chercherJeu("")
            backend.clearNotice()
            if (j) { backend.demanderFiche(j.cle); backend.demanderVisuel(j.cle, "banniere"); backend.demanderVisuel(j.cle, "fond") }
            defile.contentY = 0
            open()
            nomChamp.saisie.forceActiveFocus()
        }
        function chemin(c) { return "file://" + c.split("/").map(encodeURIComponent).join("/") }
        // l'image montrée pour ce type : le fichier qu'on vient de choisir, sinon celle du jeu qu'on vient
        // d'associer, sinon celle que la fiche montre déjà
        function image(g) {
            var c = choix[g]
            if (c) return chemin(c)
            if (apercus[g] && steam !== (jeu.steamChoisi || 0)) return apercus[g]
            if (c === "" || nouveau) return ""
            var v = backend.visuels[cle + "|" + g]
            return v !== undefined ? v : (g === "affiche" ? (jeu.image || "") : "")
        }
        function choisie(g) {
            var c = choix[g]
            if (c !== undefined) return c !== ""
            return !nouveau && (backend.visuels[cle + "|" + g] || (g === "affiche" ? (jeu.image || "") : "")).indexOf("/aetheros/jeux/images/") >= 0
        }
        function choisir(g, c) { var n = Object.assign({}, choix); n[g] = c; choix = n }
        function enregistrer() {
            var v = { nom: nomChamp.text, description: descChamp.text, studio: studioChamp.text, editeur: editeurChamp.text,
                      sortie: sortieChamp.text, genres: genresChamp.text, steam: steam, images: choix }
            if (perso) { v.exe = exeChamp.text; v.arguments = optionsChamp.text }
            if (backend.enregistrerJeu(cle, v)) close()
        }
        readonly property bool pret: nomChamp.text.trim() !== "" && (!perso || exeChamp.text !== "")
        anchors.centerIn: Overlay.overlay
        modal: true
        closePolicy: Popup.CloseOnEscape
        width: Math.min(720, win.width - 60)
        height: Math.min(700, win.height - 50)
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: Theme.popup; border.width: 1; border.color: win.veil(0.13) }
        onClosed: { rechercheNom.stop(); backend.chercherJeu("") }
        Timer { id: rechercheNom; interval: 500; onTriggered: { editeur.cherche = true; backend.chercherJeu(nomChamp.text) } }
        Connections {
            target: backend
            enabled: editeur.opened
            function onFichesChanged() {
                var dit = backend.fiches[editeur.cle]
                if (editeur.rempli || editeur.nouveau || !dit || dit.attente) return
                editeur.rempli = true
                editeur.verser(dit, false)
            }
            function onApercuArrive(ident, dit) {
                if (ident !== editeur.attendu) return
                editeur.attendu = 0
                if (!dit.trouve) return                    // la boutique n'a pas répondu : rien n'est associé
                editeur.steam = ident
                editeur.apercus = dit.images || ({})
                editeur.verser(dit, true)
                if (dit.nom) { editeur.steamNom = dit.nom; if (editeur.nouveau) nomChamp.text = dit.nom }
                editeur.cherche = false
                editeur.rempli = true
            }
            function onApercuWebArrive(ref, dit) {
                if (ref !== editeur.attenduRef) return
                editeur.attenduRef = ""
                if (!dit.trouve) return                    // la source n'a pas répondu : rien ne change
                editeur.steam = 0
                editeur.apercus = ({})
                editeur.verser(dit, true)
                if (dit.nom && editeur.nouveau) nomChamp.text = dit.nom
                var vues = dit.images || ({})
                for (var g in vues) editeur.choisir(g, vues[g])
                editeur.prisRef = ref
                editeur.cherche = false
                editeur.rempli = true
                editeur.remarque = "Fiche reprise de " + (dit.source || "la recherche") + " : vérifiez-la, complétez les images, puis enregistrez."
            }
            function onFichierChoisi(quoi, c) {
                if (c === "") return
                if (quoi === "exe") {
                    exeChamp.text = c
                    // un nom d'après le fichier, pour lancer la recherche sans rien taper
                    if (editeur.nouveau && nomChamp.text.trim() === "") {
                        var n = c.split("/").pop().replace(/\.[A-Za-z0-9_]{1,9}$/, "").replace(/[_.\-]+/g, " ").trim()
                        if (/^(launcher|start|game|setup|run|play)$/i.test(n)) n = (c.split("/").slice(-2, -1)[0] || n)
                        nomChamp.text = n
                        rechercheNom.restart()
                    }
                } else editeur.choisir(quoi, c)
            }
        }
        contentItem: ColumnLayout {
            spacing: 14
            Label { text: editeur.nouveau ? "Ajouter un jeu" : "Modifier la fiche"; font.pixelSize: 18; font.weight: Font.DemiBold }
            Flickable {
                id: defile
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                contentHeight: champs.height
                Molette {}
                Column {
                    id: champs
                    width: defile.width - 8
                    spacing: 14
                    Row {
                        width: parent.width
                        spacing: 10
                        Champ { id: nomChamp; objectName: "nomJeu"; width: parent.width - (retrouver.visible ? retrouver.width + 10 : 0); titre: "Nom"; placeholder: "Le nom du jeu"
                                onFrappe: if (editeur.nouveau) rechercheNom.restart()
                                onValide: if (editeur.associable) { rechercheNom.stop(); editeur.cherche = true; backend.chercherJeu(text) } }
                        Pill {
                            id: retrouver
                            objectName: "retrouverJeu"
                            visible: editeur.associable
                            anchors.bottom: parent.bottom
                            implicitHeight: 34
                            rayon: Theme.rayonDedans(Theme.rayonPanneau, 22)
                            enabled: nomChamp.text.trim().length >= 2
                            text: "Retrouver ce jeu"
                            onClicked: { rechercheNom.stop(); editeur.cherche = true; backend.chercherJeu(nomChamp.text) }
                        }
                    }
                    // les jeux qui portent ce nom, où qu'ils soient vendus : on choisit le bon, sa fiche et ses images arrivent
                    Column {
                        visible: editeur.cherche && editeur.associable && backend.candidats.etat !== ""
                        width: parent.width
                        spacing: 2
                        Label {
                            visible: backend.candidats.etat !== "pret" || backend.candidats.jeux.length === 0
                            width: parent.width
                            color: backend.candidats.etat === "panne" ? win.amber : win.inkFaint
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            elide: Text.ElideNone
                            text: backend.candidats.etat === "cherche" ? "Recherche de « " + backend.candidats.texte + " »…"
                                : backend.candidats.etat === "panne" ? "La recherche n'a pas répondu. Vous pouvez remplir la fiche manuellement, ou réessayer."
                                : "Aucun jeu trouvé sous ce nom. Essayez un nom plus court, ou remplissez la fiche manuellement."
                        }
                        Repeater {
                            model: backend.candidats.etat === "pret" ? backend.candidats.jeux : []
                            delegate: Rectangle {
                                id: candidat
                                required property var modelData
                                readonly property bool deSteam: modelData.id > 0
                                readonly property bool enRoute: deSteam ? editeur.attendu === modelData.id : editeur.attenduRef === modelData.ref
                                readonly property bool pris: enRoute || (deSteam ? editeur.steam === modelData.id : editeur.prisRef === modelData.ref)
                                width: parent.width
                                height: 46
                                radius: Theme.rayonDedans(Theme.rayonPanneau, 22)
                                color: zoneCandidat.containsMouse || activeFocus ? win.veil(0.08) : "transparent"
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: "Associer à " + modelData.nom
                                function prendre() {
                                    if (deSteam) { editeur.attenduRef = ""; editeur.prisRef = ""; editeur.attendu = modelData.id; editeur.steamNom = modelData.nom; backend.apercuJeu(modelData.id) }
                                    else { editeur.attendu = 0; editeur.attenduRef = modelData.ref; backend.apercuWeb(modelData.ref) }
                                }
                                Keys.onReturnPressed: prendre()
                                Image { id: vignette; x: 6; anchors.verticalCenter: parent.verticalCenter; width: 92; height: 35; source: candidat.modelData.image; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 184 }
                                Rectangle { anchors.fill: vignette; visible: vignette.status !== Image.Ready; radius: 4; color: win.veil(0.06) }
                                Column {
                                    anchors.left: vignette.right; anchors.leftMargin: 12; anchors.right: marque.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                                    spacing: 1
                                    Label { width: parent.width; text: candidat.modelData.nom; font.pixelSize: 13 }
                                    Label { width: parent.width; text: candidat.modelData.source + (candidat.modelData.detail ? " · " + candidat.modelData.detail : ""); color: win.inkFaint; font.pixelSize: 11 }
                                }
                                Label { id: marque; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; visible: candidat.pris; text: candidat.enRoute ? "lecture…" : candidat.deSteam ? "associé" : "repris"; color: win.accentInk; font.pixelSize: 12 }
                                MouseArea { id: zoneCandidat; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: candidat.prendre() }
                            }
                        }
                    }
                    Row {
                        visible: editeur.steam > 0 && editeur.associable
                        spacing: 12
                        Label {
                            text: "Fiche et images reprises de la boutique Steam : " + (editeur.steamNom || "jeu n° " + editeur.steam)
                            color: win.inkSoft; font.pixelSize: 12
                            width: Math.min(implicitWidth, champs.width - 140)
                        }
                        Label {
                            id: lienDissocier
                            text: "Ne plus associer"
                            color: win.accentInk; font.pixelSize: 12; font.weight: Font.DemiBold
                            font.underline: zoneDissocier.containsMouse
                            activeFocusOnTab: visible
                            Accessible.role: Accessible.Button
                            Keys.onReturnPressed: { editeur.steam = 0; editeur.apercus = ({}) }
                            MouseArea { id: zoneDissocier; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { editeur.steam = 0; editeur.apercus = ({}) } }
                        }
                    }
                    // le programme : seulement pour un jeu ajouté à la main (les autres sont lancés par leur lanceur)
                    Row {
                        visible: editeur.perso
                        width: parent.width
                        spacing: 10
                        Champ { id: exeChamp; objectName: "exeJeu"; width: parent.width - choisirExe.width - 10; titre: "Programme du jeu"; placeholder: "Le fichier qui lance le jeu (.exe de Windows, ou programme Linux)"; lectureSeule: true }
                        Pill { id: choisirExe; anchors.bottom: parent.bottom; implicitHeight: 34; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); text: "Choisir…"; onClicked: backend.choisirFichier("exe") }
                    }
                    Champ { id: optionsChamp; visible: editeur.perso; width: parent.width; titre: "Options de lancement"; placeholder: "Facultatif, par exemple -windowed" }
                    Column {
                        width: parent.width
                        spacing: 5
                        Caption { text: "Description"; color: win.inkFaint }
                        Rectangle {
                            width: parent.width
                            height: 118
                            radius: Theme.rayonDedans(Theme.rayonPanneau, 22)
                            color: win.veil(descChamp.activeFocus ? 0.09 : 0.05)
                            border.width: 1
                            border.color: descChamp.activeFocus ? win.accentInk : win.hairline
                            Flickable {
                                id: descDefile
                                anchors.fill: parent
                                anchors.margins: 3
                                clip: true
                                TextArea.flickable: TextArea {
                                    id: descChamp
                                    objectName: "descriptionJeu"
                                    wrapMode: TextArea.Wrap
                                    background: null
                                    padding: 7
                                    color: win.ink
                                    font.family: win.face; font.pixelSize: 13
                                    selectionColor: win.accent
                                    selectedTextColor: Theme.surAccent
                                    selectByMouse: true
                                    placeholderText: "Ce qu'on dit du jeu"
                                    placeholderTextColor: win.inkFaint
                                    Accessible.name: "Description"
                                    Keys.onTabPressed: nextItemInFocusChain().forceActiveFocus()
                                }
                            }
                        }
                    }
                    Row {
                        width: parent.width
                        spacing: 10
                        Champ { id: studioChamp; width: (parent.width - 20) * 0.37; titre: "Studio" }
                        Champ { id: editeurChamp; width: (parent.width - 20) * 0.37; titre: "Éditeur" }
                        Champ { id: sortieChamp; width: (parent.width - 20) * 0.26; titre: "Sortie"; placeholder: "12 mars 2024" }
                    }
                    Champ { id: genresChamp; width: parent.width; titre: "Genres"; placeholder: "Séparés par des virgules : Action, Aventure" }
                    // les images : celle qui est trouvée toute seule, ou un fichier à soi
                    Row {
                        spacing: 18
                        Repeater {
                            model: editeur.types
                            delegate: Column {
                                id: vue
                                required property var modelData
                                readonly property string source: editeur.image(modelData.g)
                                readonly property bool aSoi: editeur.choisie(modelData.g)
                                spacing: 6
                                Caption { text: vue.modelData.t; color: win.inkFaint }
                                Item {
                                    width: vue.modelData.l; height: 120
                                    Rectangle {
                                        id: cadre
                                        anchors.fill: parent
                                        radius: 10
                                        color: win.veil(0.05)
                                        border.width: 1
                                        border.color: win.hairline
                                        Label { anchors.centerIn: parent; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; elide: Text.ElideNone; visible: apercu.status !== Image.Ready; text: editeur.choix[vue.modelData.g] === "" ? "automatique" : vue.source === "" ? "aucune image" : apercu.status === Image.Error ? "illisible" : "…"; color: win.inkFaint; font.pixelSize: 11 }
                                        Image { id: apercu; anchors.fill: parent; source: vue.source; sourceSize.width: 428; fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false }
                                        Rectangle { id: formeApercu; anchors.fill: parent; radius: cadre.radius; visible: false; layer.enabled: true }
                                        MultiEffect { anchors.fill: parent; visible: apercu.status === Image.Ready; source: apercu; maskEnabled: true; maskSource: formeApercu }
                                    }
                                }
                                Flow {
                                    width: vue.modelData.l
                                    spacing: 12
                                    Label {
                                        id: lienChoisir
                                        text: "Un fichier…"
                                        color: win.accentInk; font.pixelSize: 12; font.weight: Font.DemiBold
                                        font.underline: zoneChoisir.containsMouse
                                        activeFocusOnTab: true
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Choisir un fichier image : " + vue.modelData.t
                                        Keys.onReturnPressed: backend.choisirFichier(vue.modelData.g)
                                        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienChoisir.activeFocus ? 1 : 0; border.color: win.inkSoft }
                                        MouseArea { id: zoneChoisir; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.choisirFichier(vue.modelData.g) }
                                    }
                                    Label {
                                        id: lienWeb
                                        objectName: "imageWeb-" + vue.modelData.g
                                        text: "Sur le web…"
                                        color: win.accentInk; font.pixelSize: 12; font.weight: Font.DemiBold
                                        font.underline: zoneWeb.containsMouse
                                        activeFocusOnTab: true
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Chercher une image sur le web : " + vue.modelData.t
                                        Keys.onReturnPressed: chercheur.ouvrirPour(vue.modelData.g, vue.modelData.t)
                                        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienWeb.activeFocus ? 1 : 0; border.color: win.inkSoft }
                                        MouseArea { id: zoneWeb; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: chercheur.ouvrirPour(vue.modelData.g, vue.modelData.t) }
                                    }
                                    Label {
                                        id: lienRendre
                                        visible: vue.aSoi
                                        text: "Automatique"
                                        color: win.inkSoft; font.pixelSize: 12
                                        font.underline: zoneRendre.containsMouse
                                        activeFocusOnTab: visible
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Reprendre l'image automatique : " + vue.modelData.t
                                        Keys.onReturnPressed: editeur.choisir(vue.modelData.g, "")
                                        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienRendre.activeFocus ? 1 : 0; border.color: win.inkSoft }
                                        MouseArea { id: zoneRendre; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: editeur.choisir(vue.modelData.g, "") }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Label {
                Layout.fillWidth: true
                visible: text !== ""
                text: editeur.remarque
                color: win.inkSoft
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
            }
            // ce qui ne va pas se dit ici : le message habituel est derrière cette fenêtre
            Label {
                Layout.fillWidth: true
                visible: text !== ""
                text: backend.notice.level === "bad" ? backend.notice.text : ""
                color: win.red
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
            }
            RowLayout {
                spacing: 10
                Pill {
                    visible: !editeur.nouveau && editeur.jeu.modifie === true
                    rayon: Theme.rayonDedans(Theme.rayonPanneau, 22)
                    text: "Réinitialiser la fiche"
                    onClicked: { editeur.close(); backend.remettreJeu(editeur.cle) }
                }
                Pill {
                    visible: !editeur.nouveau && editeur.jeu.source === "perso"
                    rayon: Theme.rayonDedans(Theme.rayonPanneau, 22)
                    danger: true
                    text: "Retirer de la bibliothèque"
                    onClicked: { editeur.close(); if (win.ficheCle === editeur.cle) win.ficheCle = ""; backend.retirerJeu(editeur.cle) }
                }
                Item { Layout.fillWidth: true }
                Pill { rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); text: "Annuler"; onClicked: editeur.close() }
                Pill { objectName: "enregistrerJeu"; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); primary: true; enabled: editeur.pret; text: editeur.nouveau ? "Ajouter" : "Enregistrer"; onClicked: editeur.enregistrer() }
            }
        }
    }
    // ------------------------------------------------------------------ une image cherchée sur le web
    // Par-dessus la fiche qu'on modifie : on écrit ce qu'on cherche, les images trouvées s'affichent en grille
    // et on désigne celle qu'on veut. On peut aussi coller l'adresse d'une image trouvée ailleurs.
    Popup {
        id: chercheur
        objectName: "chercheur"
        property string genre: ""
        property string titre: ""
        property string attente: ""             // l'image en cours de téléchargement
        property string refus: ""
        readonly property bool debout: genre === "affiche"
        readonly property var dit: backend.imagesWeb
        function ouvrirPour(g, t) {
            genre = g; titre = t; attente = ""; refus = ""
            texteChamp.text = backend.texteImages(nomChamp.text, g)
            adresseChamp.text = ""
            open()
            texteChamp.saisie.forceActiveFocus()
            texteChamp.saisie.selectAll()
            lancer(false)
        }
        function lancer(suite) { refus = ""; if (!suite) grilleImages.contentY = 0; backend.chercherImages(genre, texteChamp.text, nomChamp.text, suite) }
        function prendre(adresse, vignette) {
            if (attente !== "" || adresse === "") return
            attente = adresse; refus = ""
            backend.prendreImage(genre, adresse, vignette)
        }
        anchors.centerIn: Overlay.overlay
        modal: true
        closePolicy: Popup.CloseOnEscape
        width: Math.min(900, win.width - 36)
        height: Math.min(720, win.height - 30)
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
        background: Rectangle { radius: Theme.rayonPanneau; color: Theme.popup; border.width: 1; border.color: win.veil(0.13) }
        onClosed: { attente = ""; backend.chercherImages(genre, "", "", false) }
        Connections {
            target: backend
            enabled: chercheur.opened
            function onImagePrise(g, c, dire) {
                if (g !== chercheur.genre) return
                chercheur.attente = ""
                if (c === "") { chercheur.refus = dire; return }
                editeur.choisir(g, c)
                editeur.remarque = dire
                chercheur.close()
            }
        }
        contentItem: ColumnLayout {
            spacing: 12
            Label { text: chercheur.titre + " : chercher sur le web"; font.pixelSize: 18; font.weight: Font.DemiBold }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Champ { id: texteChamp; objectName: "texteImages"; Layout.fillWidth: true; titre: "Recherche"; placeholder: "Le nom du jeu, et ce qu'on veut : cover, banner, wallpaper…"; onValide: chercheur.lancer(false) }
                Pill { objectName: "chercherImages"; Layout.alignment: Qt.AlignBottom; implicitHeight: 34; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); primary: true; enabled: texteChamp.text.trim().length >= 2 && chercheur.dit.etat !== "cherche"; text: "Chercher"; onClicked: chercheur.lancer(false) }
            }
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Label {
                    anchors.centerIn: parent
                    width: Math.min(parent.width - 40, 520)
                    visible: text !== ""
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                    color: chercheur.dit.etat === "panne" ? win.amber : win.inkFaint
                    font.pixelSize: 13
                    text: chercheur.dit.images.length > 0 ? ""
                        : chercheur.dit.etat === "cherche" ? "Recherche de « " + chercheur.dit.texte + " »…"
                        : chercheur.dit.etat === "panne" ? "La recherche d'images n'a pas répondu. Vous pouvez réessayer, ouvrir la recherche dans le navigateur, ou coller ci-dessous l'adresse d'une image."
                        : chercheur.dit.etat === "pret" ? "Aucune image trouvée pour « " + chercheur.dit.texte + " ». Essayez d'autres mots, ou collez ci-dessous l'adresse d'une image."
                        : ""
                }
                GridView {
                    id: grilleImages
                    objectName: "grilleImages"
                    anchors.fill: parent
                    clip: true
                    visible: count > 0
                    readonly property int colonnes: Math.max(2, Math.floor(width / (chercheur.debout ? 150 : 270)))
                    cellWidth: Math.floor(width / colonnes)
                    cellHeight: (chercheur.debout ? Math.round((cellWidth - 12) * 1.5) : Math.round((cellWidth - 12) * 0.5)) + 46
                    model: chercheur.dit.images
                    Molette {}
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    footer: Item {
                        width: grilleImages.width
                        height: chercheur.dit.suite || chercheur.dit.etat === "cherche" ? 52 : 0
                        visible: height > 0
                        Pill { objectName: "plusImages"; anchors.centerIn: parent; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); enabled: chercheur.dit.etat !== "cherche"; text: chercheur.dit.etat === "cherche" ? "Recherche…" : "Plus d'images"; onClicked: chercheur.lancer(true) }
                    }
                    delegate: Item {
                        id: trouvee
                        required property var modelData
                        required property int index
                        readonly property string adresse: modelData.image || modelData.vignette
                        readonly property bool enRoute: chercheur.attente !== "" && chercheur.attente === adresse
                        width: grilleImages.cellWidth
                        height: grilleImages.cellHeight
                        opacity: chercheur.attente !== "" && !enRoute ? 0.45 : 1
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: "Prendre cette image : " + (modelData.titre || modelData.source)
                        Keys.onReturnPressed: chercheur.prendre(adresse, modelData.vignette)
                        Rectangle {
                            id: cadreTrouvee
                            x: 6; y: 6
                            width: parent.width - 12
                            height: parent.height - 46
                            radius: 10
                            color: win.veil(zoneTrouvee.containsMouse || trouvee.activeFocus ? 0.10 : 0.05)
                            border.width: zoneTrouvee.containsMouse || trouvee.activeFocus || trouvee.enRoute ? 2 : 1
                            border.color: zoneTrouvee.containsMouse || trouvee.activeFocus || trouvee.enRoute ? win.accentInk : win.hairline
                            Image { id: vueTrouvee; anchors.fill: parent; anchors.margins: 4; source: trouvee.modelData.vignette; sourceSize.width: 520; fillMode: Image.PreserveAspectFit; asynchronous: true }
                            Label { anchors.centerIn: parent; visible: vueTrouvee.status !== Image.Ready; text: vueTrouvee.status === Image.Error ? "illisible" : "…"; color: win.inkFaint; font.pixelSize: 11 }
                            Rectangle {
                                anchors.fill: parent
                                radius: parent.radius
                                visible: trouvee.enRoute
                                color: Qt.rgba(0, 0, 0, 0.55)
                                Label { anchors.centerIn: parent; text: "téléchargement…"; color: "#ffffff"; font.pixelSize: 12 }
                            }
                        }
                        Label { x: 8; anchors.top: cadreTrouvee.bottom; anchors.topMargin: 5; width: parent.width - 16; text: trouvee.modelData.taille !== "" ? trouvee.modelData.taille : (trouvee.modelData.titre || " "); font.pixelSize: 12 }
                        Label { x: 8; anchors.top: cadreTrouvee.bottom; anchors.topMargin: 22; width: parent.width - 16; text: trouvee.modelData.source; color: win.inkFaint; font.pixelSize: 11 }
                        MouseArea { id: zoneTrouvee; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: chercheur.prendre(trouvee.adresse, trouvee.modelData.vignette) }
                        ToolTip.visible: zoneTrouvee.containsMouse && trouvee.modelData.titre !== ""
                        ToolTip.delay: 700
                        ToolTip.text: trouvee.modelData.titre
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Champ { id: adresseChamp; objectName: "adresseImage"; Layout.fillWidth: true; titre: "Ou l'adresse d'une image"; placeholder: "Collez ici une adresse qui commence par https://"; onValide: chercheur.prendre(text.trim(), "") }
                Pill { objectName: "prendreAdresse"; Layout.alignment: Qt.AlignBottom; implicitHeight: 34; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); enabled: adresseChamp.text.trim().length > 8 && chercheur.attente === ""; text: "Prendre"; onClicked: chercheur.prendre(adresseChamp.text.trim(), "") }
            }
            Label {
                Layout.fillWidth: true
                visible: text !== ""
                text: chercheur.refus
                color: win.red
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 14
                Label {
                    Layout.fillWidth: true
                    text: "Images officielles de Steam, puis résultats de Bing Images : le texte cherché est envoyé à Bing."
                    color: win.inkFaint; font.pixelSize: 11
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                }
                Label {
                    id: lienNavigateur
                    text: "Ouvrir dans le navigateur"
                    color: win.accentInk; font.pixelSize: 12; font.weight: Font.DemiBold
                    font.underline: zoneNavigateur.containsMouse
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    function ouvrir() { if (texteChamp.text.trim() !== "") Qt.openUrlExternally(backend.rechercheNavigateur(texteChamp.text)) }
                    Keys.onReturnPressed: ouvrir()
                    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienNavigateur.activeFocus ? 1 : 0; border.color: win.inkSoft }
                    MouseArea { id: zoneNavigateur; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: lienNavigateur.ouvrir() }
                }
                Pill { objectName: "fermerChercheur"; rayon: Theme.rayonDedans(Theme.rayonPanneau, 22); text: "Fermer"; onClicked: chercheur.close() }
            }
        }
    }
    Connections {
        target: backend
        // la bibliothèque est relue après un ajout ou un changement : on montre la fiche du jeu
        function onJeuEnregistre(cle) { if (win.biblio && win.jeuComplet(cle)) win.ouvrirFiche(cle) }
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
                Label { text: win.title; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft }
            }
            // recherche : dans le catalogue des applications, ou dans la bibliothèque de jeux
            Rectangle {
                visible: !backend.modeJeux || win.biblio
                anchors.centerIn: parent
                width: Math.min(420, Math.max(220, panel.width - 520))
                height: 36
                radius: 11
                color: win.veil(recherche.activeFocus ? 0.09 : 0.05)
                border.width: 1
                border.color: recherche.activeFocus ? win.accentInk : win.hairline
                Glyph { x: 10; anchors.verticalCenter: parent.verticalCenter; tint: recherche.activeFocus ? win.accentInk : win.inkFaint; d: "M8.6 3.6a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM12.3 12.3l4 4" }
                TextField {
                    id: recherche
                    objectName: "recherche"
                    anchors.fill: parent
                    anchors.leftMargin: 34
                    anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter
                    background: null
                    color: win.ink
                    font.family: win.face; font.pixelSize: 13
                    selectionColor: win.accent
                    selectedTextColor: Theme.surAccent
                    placeholderText: win.biblio ? "Rechercher dans vos jeux" : "Rechercher une application, un jeu, un launcher"
                    placeholderTextColor: win.inkFaint
                    Accessible.name: "Rechercher dans le magasin"
                    Component.onCompleted: if (backend.rechercheInitiale) { text = backend.rechercheInitiale; frappe.stop() }
                    onAccepted: if (!win.biblio) { frappe.stop(); backend.search(text) }
                    onTextChanged: {
                        if (win.biblio) win.majJeux(true)
                        else if (text !== "" || backend.rayon === "applications") frappe.restart()
                    }
                    Timer { id: frappe; interval: 350; onTriggered: backend.search(recherche.text) }
                }
            }
            BoutonsFenetre {
                id: commandes
                anchors.right: parent.right
                anchors.rightMargin: 13
                anchors.verticalCenter: parent.verticalCenter
            }
            Rectangle { id: filet; anchors.right: commandes.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; width: 1; height: 18; color: win.veil(0.1) }
            Item {
                id: refresh
                anchors.right: filet.left
                anchors.rightMargin: 6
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
            vivant: win.active
        }

        // ---- contenu
        ColumnLayout {
            visible: !fiche.visible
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
                // Bibliothèque : tous les jeux, ou seulement ceux qui sont installés ou à installer
                Onglets {
                    visible: win.biblio && ((win.d.jeux || []).length > 0)
                    Layout.alignment: Qt.AlignBottom
                    titres: ["Tous", "Installés", "À installer"]
                    courant: win.filtreJeux
                    onChoisi: (i) => win.filtreJeux = i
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

            // Applications : les rayons, sur leur propre ligne (ils sont trop nombreux pour tenir à côté du
            // titre) ; la pilule suit la section lue, et la ligne glisse de côté dans une fenêtre étroite.
            Flickable {
                id: rayonsApps
                visible: backend.rayon === "applications" && (win.d.sections || []).length > 1 && appsFlick.contentHeight - appsFlick.height > 60
                Layout.fillWidth: true
                Layout.rightMargin: 14
                implicitHeight: ongletsApps.implicitHeight
                contentWidth: ongletsApps.implicitWidth
                contentHeight: height
                clip: true
                flickableDirection: Flickable.HorizontalFlick
                boundsBehavior: Flickable.StopAtBounds
                // le rayon lu reste en vue quand la ligne est plus large que la fenêtre
                function montrer(i) {
                    if (contentWidth <= width) { contentX = 0; return }
                    contentX = Math.max(0, Math.min(contentWidth - width, contentWidth * i / Math.max(1, ongletsApps.titres.length) - width / 3))
                }
                Behavior on contentX { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
                Onglets {
                    id: ongletsApps
                    titres: (win.d.sections || []).map(function (s) { return s.titre })
                    courant: appsFlick.rubrique
                    onCourantChanged: rayonsApps.montrer(courant)
                    onChoisi: (i) => appsFlick.aller(i)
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

            Label { visible: !!win.d.erreur; text: "Cet onglet n'a pas pu être chargé : " + (win.d.erreur || ""); color: win.red; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Label {
                visible: backend.rayon === "applications" && win.d.catalogue === false
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Le catalogue des applications arrive (quelques instants, avec une connexion à Internet). En attendant, voici une sélection : elle s'installe déjà."
                color: win.amber
            }

            // Bibliothèque : ce que chaque lanceur apporte, puis les jaquettes
            // Une ligne par lanceur. Une case : cochée, la bibliothèque reprend les jeux de son compte ; décochée,
            // seuls ses jeux installés restent. Les lanceurs dont le compte ne se lit plus sur le disque (Ubisoft
            // Connect, EA App) proposent « Se connecter » : la page de l'éditeur s'ouvre dans une fenêtre à nous.
            Flow {
                visible: win.biblio && win.sourcesJeux.length > 0
                Layout.fillWidth: true
                Layout.rightMargin: 14
                Layout.topMargin: -6
                spacing: 22
                Repeater {
                    model: win.sourcesJeux
                    delegate: Row {
                        id: src
                        required property var modelData
                        readonly property bool cochable: modelData.duCompte > 0
                        readonly property bool coche: modelData.coche !== false
                        readonly property bool occupe: backend.comptesOccupes.indexOf(modelData.id) >= 0
                        readonly property bool aConnecter: modelData.connectable === true && (!modelData.connecte || modelData.expiree === true)
                        height: 22
                        spacing: 8
                        Item {
                            id: caseSrc
                            anchors.verticalCenter: parent.verticalCenter
                            implicitWidth: ligneSrc.implicitWidth
                            implicitHeight: 22
                            width: implicitWidth; height: implicitHeight
                            activeFocusOnTab: src.cochable
                            Accessible.role: src.cochable ? Accessible.CheckBox : Accessible.StaticText
                            Accessible.name: src.cochable ? "Reprendre les jeux du compte " + src.modelData.nom : win.texteSource(src.modelData)
                            Accessible.checked: src.coche
                            Keys.onSpacePressed: if (src.cochable) backend.cocherCompte(src.modelData.id, !src.coche)
                            Row {
                                id: ligneSrc
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 8
                                Rectangle {
                                    visible: src.cochable
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 16; height: 16; radius: 5
                                    color: src.coche ? Theme.teinte(win.accent, 0.22) : "transparent"
                                    border.width: 1
                                    border.color: src.coche ? Theme.teinte(win.accent, 0.7) : win.veil(zoneSrc.containsMouse || caseSrc.activeFocus ? 0.4 : 0.22)
                                    Canvas {
                                        anchors.fill: parent
                                        visible: src.coche
                                        onVisibleChanged: requestPaint()
                                        onPaint: {
                                            var c = getContext("2d"); c.reset()
                                            c.strokeStyle = win.accentInk; c.lineWidth = 1.8; c.lineCap = "round"; c.lineJoin = "round"
                                            c.beginPath(); c.moveTo(4, 8.4); c.lineTo(7, 11.2); c.lineTo(12, 5.2); c.stroke()
                                        }
                                    }
                                }
                                Label {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: win.texteSource(src.modelData)
                                    color: zoneSrc.containsMouse && src.cochable ? win.ink : win.inkSoft
                                    font.pixelSize: 12
                                }
                            }
                            MouseArea {
                                id: zoneSrc
                                anchors.fill: parent
                                enabled: src.cochable
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: backend.cocherCompte(src.modelData.id, !src.coche)
                            }
                            ToolTip.visible: zoneSrc.containsMouse && src.cochable
                            ToolTip.delay: 600
                            ToolTip.text: (src.modelData.compte ? "Compte " + src.modelData.compte + ". " : "")
                                          + (src.coche ? "Décocher : ne garder que les jeux installés de ce launcher" : "Cocher : reprendre aussi les jeux de votre compte, à installer")
                        }
                        // compte à connecter (ou à reconnecter quand l'éditeur ne veut plus de la session)
                        Label {
                            id: lienSrc
                            visible: src.aConnecter
                            anchors.verticalCenter: parent.verticalCenter
                            text: src.occupe ? "connexion en cours…" : src.modelData.expiree ? "Se reconnecter" : "Se connecter"
                            color: src.occupe ? win.inkFaint : win.accentInk
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            font.underline: zoneLien.containsMouse && !src.occupe
                            activeFocusOnTab: visible && !src.occupe
                            Accessible.role: Accessible.Button
                            Accessible.name: text + " à " + src.modelData.nom
                            Keys.onReturnPressed: if (!src.occupe) backend.connecterCompte(src.modelData.id)
                            Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienSrc.activeFocus ? 1 : 0; border.color: win.inkSoft }
                            MouseArea {
                                id: zoneLien
                                anchors.fill: parent
                                anchors.margins: -4
                                enabled: !src.occupe
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: backend.connecterCompte(src.modelData.id)
                            }
                            ToolTip.visible: zoneLien.containsMouse && !src.occupe
                            ToolTip.delay: 600
                            ToolTip.text: "Ouvre la page de connexion de l'éditeur. AetherOS ne voit pas votre mot de passe."
                        }
                        // compte connecté : actualiser la liste, se déconnecter
                        Item {
                            id: plusSrc
                            visible: src.modelData.connecte === true
                            anchors.verticalCenter: parent.verticalCenter
                            width: 22; height: 22
                            activeFocusOnTab: visible
                            Accessible.role: Accessible.Button
                            Accessible.name: "Compte " + src.modelData.nom
                            function ouvrir() { menuCompte.ouvrir(src.modelData, plusSrc.mapToItem(null, 0, plusSrc.height + 4)) }
                            Keys.onReturnPressed: ouvrir()
                            Rectangle { anchors.fill: parent; radius: 6; color: win.veil(zonePlus.containsMouse || menuCompte.source.id === src.modelData.id && menuCompte.visible ? 0.09 : 0); border.width: plusSrc.activeFocus ? 1 : 0; border.color: win.inkSoft }
                            Row {
                                anchors.centerIn: parent
                                spacing: 2.5
                                opacity: src.occupe ? 0.35 : 1
                                Repeater { model: 3; delegate: Rectangle { width: 3; height: 3; radius: 1.5; color: win.inkSoft } }
                            }
                            MouseArea { id: zonePlus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: plusSrc.ouvrir() }
                            ToolTip.visible: zonePlus.containsMouse && !menuCompte.visible
                            ToolTip.delay: 600
                            ToolTip.text: src.occupe ? "La liste des jeux est redemandée…" : "Compte " + (src.modelData.compte || src.modelData.nom)
                        }
                    }
                }
                // un jeu qui ne vient d'aucun lanceur : on l'ajoute à la main
                Label {
                    id: lienAjout
                    objectName: "ajouterJeu"
                    height: 22
                    verticalAlignment: Text.AlignVCenter
                    text: "+ Ajouter un jeu"
                    color: win.accentInk
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    font.underline: zoneAjout.containsMouse
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Ajouter un jeu manuellement"
                    Keys.onReturnPressed: editeur.ouvrirPour(null)
                    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 5; color: "transparent"; border.width: lienAjout.activeFocus ? 1 : 0; border.color: win.inkSoft }
                    MouseArea { id: zoneAjout; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: editeur.ouvrirPour(null) }
                    ToolTip.visible: zoneAjout.containsMouse
                    ToolTip.delay: 600
                    ToolTip.text: "Un jeu qui ne vient d'aucun launcher : choisissez son programme, sa fiche et ses images sont proposées d'après son nom"
                }
            }
            Label {
                visible: win.biblio && win.manqueJeux !== "" && (win.d.jeux || []).length > 0
                Layout.fillWidth: true
                Layout.rightMargin: 14
                Layout.topMargin: -8
                text: win.manqueJeux
                color: win.inkFaint
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                elide: Text.ElideNone
            }
            GridView {
                id: grille
                objectName: "grille"
                visible: win.biblio
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Molette {}
                readonly property int colonnes: Math.max(2, Math.floor(width / 158))
                cellWidth: Math.floor(width / colonnes)
                cellHeight: Math.round((cellWidth - 14) * 1.5) + 14 + 56
                bottomMargin: 84
                model: win.jeuxVus
                delegate: Jeu {}
                Column {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -30
                    visible: win.biblio && grille.count === 0 && !win.loading && !win.d.erreur
                    spacing: 6
                    width: Math.min(parent.width - 40, 520)
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 56; height: 56; radius: 28
                        color: win.veil(0.05)
                        border.width: 1
                        border.color: Theme.glassEdge
                        Glyph { anchors.centerIn: parent; tint: win.accentInk; d: win.rayon.glyph }
                    }
                    Item { width: 1; height: 6 }
                    Label {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: (win.d.jeux || []).length ? "Aucun jeu ne correspond" : "Aucun jeu pour l'instant"
                        font.pixelSize: 15; font.weight: Font.DemiBold
                    }
                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        visible: !(win.d.jeux || []).length
                        text: "Les jeux de vos comptes arrivent ici dès qu'un launcher est installé et connecté. " + win.manqueJeux
                        color: win.inkSoft; font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        elide: Text.ElideNone
                    }
                    Item { width: 1; height: 8; visible: !(win.d.jeux || []).length }
                    Pill {
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: !(win.d.jeux || []).length
                        accentue: true
                        text: "Voir les launchers"
                        onClicked: backend.open("lanceurs")
                    }
                    Pill {
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: !(win.d.jeux || []).length
                        text: "Ajouter un jeu manuellement"
                        onClicked: editeur.ouvrirPour(null)
                    }
                }
            }

            // Lanceurs : une grille
            GridView {
                id: grid
                visible: backend.rayon === "lanceurs"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Molette {}
                cellWidth: Math.floor(width / Math.max(1, Math.floor(width / 330)))
                cellHeight: 194
                bottomMargin: 84
                model: backend.rayon === "lanceurs" ? (win.d.fiches || []) : []
                delegate: AppCard {}
            }

            // Applications : sections
            Flickable {
                id: appsFlick
                visible: backend.rayon === "applications"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                Molette { id: appsMolette; onBouge: appsFlick.lacher() }
                onMovementStarted: lacher()
                contentHeight: sectionsCol.implicitHeight + 84
                // section choisie d'un clic : la pilule y reste tant qu'on ne fait pas défiler soi-même
                property int choisie: -1
                // Section lue. Ligne de lecture : en haut de la vue au début de la page, en bas à la fin ;
                // chaque section a ainsi son tour, même quand la page défile peu.
                readonly property int rubrique: {
                    var n = sectionsRep.count, r = 0
                    if (choisie >= 0 && choisie < n) return choisie
                    var max = Math.max(0, contentHeight - height)
                    var ligne = contentY + 30 + (max > 0 ? Math.min(1, contentY / max) : 0) * Math.max(0, height - 144)
                    for (var i = 1; i < n; i++) { var it = sectionsRep.itemAt(i); if (it && it.y <= ligne) r = i }
                    return r
                }
                function aller(i) {
                    var it = sectionsRep.itemAt(i)
                    choisie = i
                    appsMolette.glisse.stop()
                    glisse.stop()
                    glisse.to = Math.max(0, Math.min(it ? it.y : 0, contentHeight - height))
                    glisse.start()
                    if (it) it.signaler()
                }
                function lacher() { glisse.stop(); choisie = -1 }
                NumberAnimation { id: glisse; target: appsFlick; property: "contentY"; duration: Theme.dureeLongue; easing.type: Theme.courbeDeplacement }
                ColumnLayout {
                    id: sectionsCol
                    width: parent.width
                    spacing: 12
                    Repeater {
                        id: sectionsRep
                        model: backend.rayon === "applications" ? (win.d.sections || []) : []
                        onModelChanged: appsFlick.choisie = -1
                        delegate: ColumnLayout {
                            id: section
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10
                            function signaler() { titreSection.signaler() }
                            Caption { id: titreSection; text: section.modelData.titre; Layout.topMargin: 8 }
                            Label { visible: !!section.modelData.sous; text: section.modelData.sous || ""; color: win.inkSoft; font.pixelSize: 13; wrapMode: Text.WordWrap; elide: Text.ElideNone; Layout.fillWidth: true; Layout.rightMargin: 14; Layout.topMargin: -4 }
                            Label { visible: section.modelData.fiches.length === 0; text: section.modelData.vide || "Aucun résultat."; color: win.inkSoft; wrapMode: Text.WordWrap; elide: Text.ElideNone; Layout.fillWidth: true; Layout.rightMargin: 14 }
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
                Molette {}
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
                    required property int index
                    Apparition { cible: prog; rang: prog.index; actif: prog.index < 6 }
                    width: liste.width - 14
                    height: progCol.implicitHeight + 28
                    radius: Theme.rayonPanneau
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
                            Tile { letter: prog.modelData.nom.charAt(0).toUpperCase(); implicitWidth: 40; implicitHeight: 40 }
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
        // ---- fiche d'un jeu : son image en grand, ce qu'on y a fait, ce qu'on en dit, et ses actions
        Flickable {
            id: fiche
            objectName: "fiche"
            readonly property var j: win.ficheJeu || ({})
            readonly property bool present: j.etat === "installe"
            readonly property bool enCours: j.etat === "telechargement"
            readonly property real part: { var p = win.parts[j.cle]; return p === undefined ? 0 : p }
            readonly property var dit: backend.fiches[j.cle || ""] || ({})
            readonly property string fond: backend.visuels[(j.cle || "") + "|fond"] || backend.visuels[(j.cle || "") + "|banniere"] || ""
            readonly property string jaquette: { var v = backend.visuels[(j.cle || "") + "|affiche"]; return v !== undefined ? v : (j.image || "") }
            visible: win.biblio && win.ficheJeu !== null
            anchors.top: horizon.bottom
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            clip: true
            contentHeight: corps.height + 110
            onVisibleChanged: if (visible) contentY = 0
            Molette {}
            MouseArea { anchors.fill: parent; acceptedButtons: Qt.BackButton; onClicked: win.ficheCle = "" }
            Column {
                id: corps
                width: fiche.width
                Item {
                    width: parent.width
                    height: 290
                    Image {
                        id: grande
                        anchors.fill: parent
                        source: fiche.fond
                        sourceSize.width: 1920
                        fillMode: Image.PreserveAspectCrop
                        verticalAlignment: Image.AlignTop
                        asynchronous: true
                        visible: false
                    }
                    // l'image se fond dans la fenêtre par le bas, sans trait
                    Rectangle {
                        id: fondu
                        anchors.fill: parent
                        visible: false
                        layer.enabled: true
                        gradient: Gradient {
                            GradientStop { position: 0; color: "white" }
                            GradientStop { position: 0.45; color: "white" }
                            GradientStop { position: 1; color: "transparent" }
                        }
                    }
                    MultiEffect {
                        anchors.fill: parent
                        source: grande
                        maskEnabled: true
                        maskSource: fondu
                        maskThresholdMin: 0.5     // un vrai fondu : sans ces deux réglages le masque coupe net
                        maskSpreadAtMin: 1
                        opacity: grande.status === Image.Ready ? 0.85 : 0
                        Behavior on opacity { NumberAnimation { duration: Theme.dureeLongue } }
                    }
                    Pill {
                        x: 28; y: 14
                        text: "‹  Bibliothèque"
                        onClicked: win.ficheCle = ""
                        background: Rectangle {
                            radius: Theme.rayonBouton
                            color: parent.hovered ? Qt.rgba(0, 0, 0, 0.62) : Qt.rgba(0, 0, 0, 0.45)
                            border.width: 1
                            border.color: parent.activeFocus ? "white" : Qt.rgba(1, 1, 1, 0.16)
                        }
                        contentItem: Text { text: parent.text; font: parent.font; color: "white"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    }
                }
                Item {
                    width: parent.width
                    height: Math.max(entete.height, 252 - 96) + 6
                    Item {
                        id: pochette
                        x: 28; y: -96
                        width: 168; height: 252
                        Rectangle { anchors.fill: parent; radius: Theme.rayonFiche; color: win.surface }
                        Image { id: pochetteImage; anchors.fill: parent; source: fiche.jaquette; sourceSize.width: 400; fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false }
                        Rectangle { id: formePochette; anchors.fill: parent; radius: Theme.rayonFiche; visible: false; layer.enabled: true }
                        MultiEffect { anchors.fill: parent; visible: pochetteImage.status === Image.Ready; source: pochetteImage; maskEnabled: true; maskSource: formePochette }
                        Rectangle { anchors.fill: parent; radius: Theme.rayonFiche; color: "transparent"; border.width: 1; border.color: win.veil(0.10) }
                    }
                    Column {
                        id: entete
                        anchors.left: pochette.right
                        anchors.leftMargin: 24
                        anchors.right: parent.right
                        anchors.rightMargin: 28
                        y: -6
                        spacing: 6
                        Label { width: parent.width; text: fiche.j.nom || ""; font.pixelSize: 28; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                        Label {
                            width: parent.width
                            color: fiche.enCours ? win.accentInk : win.inkSoft
                            font.pixelSize: 13
                            text: fiche.j.source === "perso" ? (fiche.j.lanceur || "")
                                : (fiche.j.lanceur || "") + " · " + (fiche.enCours ? "téléchargement" + (fiche.part >= 0 ? " · " + Math.round(fiche.part * 100) + " %" : "")
                                                                   : fiche.present ? "installé" : "à installer")
                        }
                        Item { width: 1; height: 8 }
                        Flow {
                            width: parent.width
                            spacing: 10
                            Pill {
                                primary: true
                                visible: !fiche.enCours
                                implicitHeight: 38
                                leftPadding: 26; rightPadding: 26
                                text: fiche.present ? "Jouer" : "Installer"
                                onClicked: { if (fiche.present) backend.jouer(fiche.j.cle); else { win.suivi = 36; backend.installerJeu(fiche.j.cle) } }
                            }
                            // téléchargement : le trait avance à la place du bouton
                            Item {
                                visible: fiche.enCours
                                width: 220; height: 38
                                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 4; radius: 2; color: win.veil(0.12) }
                                Rectangle {
                                    anchors.verticalCenter: parent.verticalCenter
                                    height: 4; radius: 2; color: win.accent
                                    width: parent.width * Math.max(0, Math.min(1, fiche.part))
                                    Behavior on width { NumberAnimation { duration: Theme.dureeMesure; easing.type: Theme.courbeEntree } }
                                }
                            }
                            Pill {
                                visible: fiche.j.forcable === true
                                implicitHeight: 38
                                text: fiche.j.forcee ? "Ne plus forcer la manette" : "Forcer la manette"
                                onClicked: backend.forcerManette(fiche.j.cle, !fiche.j.forcee)
                            }
                            Pill { visible: !!fiche.j.dossier; implicitHeight: 38; text: "Ouvrir le dossier"; onClicked: backend.openFolder(fiche.j.dossier) }
                            Pill { objectName: "modifierFiche"; implicitHeight: 38; text: "Modifier la fiche"; onClicked: editeur.ouvrirPour(fiche.j) }
                            Pill {
                                visible: fiche.j.source === "steam" && fiche.j.etat !== "a_installer"
                                implicitHeight: 38
                                danger: true
                                text: "Désinstaller"
                                onClicked: { win.suivi = 36; backend.desinstallerJeu(fiche.j.cle) }
                            }
                        }
                    }
                }
                Item { width: 1; height: 22 }
                // ce qu'on y a fait
                Row {
                    x: 28
                    spacing: 44
                    Repeater {
                        model: [
                            { t: "Temps de jeu", v: fiche.j.temps || (fiche.j.compte && !fiche.j.derniere ? "Pas encore joué" : "") },
                            { t: "Dernière partie", v: fiche.j.derniere || "" },
                            { t: "Sur le disque", v: fiche.present ? (fiche.j.taille || "") : "" },
                            { t: "Sortie", v: fiche.dit.sortie || "" },
                            { t: "Studio", v: fiche.dit.studio || "" },
                            { t: "Éditeur", v: fiche.dit.editeur && fiche.dit.editeur !== fiche.dit.studio ? fiche.dit.editeur : "" }
                        ].filter(x => x.v !== "")
                        delegate: Column {
                            required property var modelData
                            spacing: 5
                            Caption { text: modelData.t }
                            Label { text: modelData.v; font.pixelSize: 15; width: Math.min(implicitWidth, 220) }
                        }
                    }
                }
                Item { width: 1; height: 26 }
                Label {
                    x: 28
                    width: Math.min(parent.width - 56, 760)
                    visible: text !== ""
                    text: fiche.dit.description || (fiche.dit.attente ? "Recherche de la description…" : "")
                    color: fiche.dit.description ? win.inkSoft : win.inkFaint
                    font.pixelSize: 14
                    lineHeight: 1.35
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                }
                Item { width: 1; height: 14; visible: (fiche.dit.genres || []).length > 0 }
                Label {
                    x: 28
                    visible: (fiche.dit.genres || []).length > 0
                    text: (fiche.dit.genres || []).join(" · ")
                    color: win.inkFaint
                    font.pixelSize: 12
                }
            }
        }

        // premier chargement : le noyau du logo, au centre du panneau
        Column {
            anchors.centerIn: parent
            visible: win.loading && !win.d.fiches && !win.d.sections && !win.d.jeux
            spacing: 8
            Atome { anchors.horizontalCenter: parent.horizontalCenter; vivant: parent.visible }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Chargement"; color: win.inkSoft; font.pixelSize: 13 }
        }
    }

    // ------------------------------------------------------------------ message : au-dessus de la barre,
    // toujours visible (une installation se termine souvent quand on a fait défiler la page)
    Rectangle {
        id: bandeau
        anchors.horizontalCenter: panel.horizontalCenter
        anchors.bottom: panel.bottom
        anchors.bottomMargin: 86
        z: 11
        property bool montre: backend.notice.text !== ""
        property color teinte: backend.notice.level === "bad" ? win.red : backend.notice.level === "ok" ? win.good : win.accentInk
        width: Math.min(panel.width - 64, bandeauTexte.implicitWidth + 58)
        height: Math.max(44, bandeauTexte.height + 22)
        radius: 14
        color: Theme.dark ? Qt.rgba(0.02, 0.026, 0.04, 0.96) : Qt.rgba(1, 1, 1, 0.96)
        border.width: 1
        border.color: Qt.rgba(teinte.r, teinte.g, teinte.b, 0.75)
        opacity: montre ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.duree } }
        Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: bandeau.teinte }
        Label {
            id: bandeauTexte
            x: 34
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, panel.width - 64 - 58)
            text: backend.notice.text || ""
            color: win.ink
            font.pixelSize: 13
            wrapMode: Text.WordWrap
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

    // Un programme Windows glissé n'importe où dans la fenêtre : l'outil de compatibilité l'analyse
    ZoneDepot {
        anchors.fill: parent
        z: 40
        extensions: ["exe", "msi"]
        invite: "Déposez un programme Windows"
        refus: "Ce n'est pas un programme Windows (.exe, .msi)"
        bas: 100
        onDepose: (url) => backend.deposer(url)
    }

    // bords et coins qu'on tire pour redimensionner (la fenêtre n'a plus le cadre du système)
    Bords {}
}
