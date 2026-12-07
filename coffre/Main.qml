// Mots de passe : le coffre local d'AetherOS.
// Reçoit l'objet `backend` (voir aetheros_coffre.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: "Mots de passe"
    width: backend.largeur
    height: backend.hauteur
    minimumWidth: 760
    minimumHeight: 480
    color: dark ? "#05060a" : "#e9edf3"

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: Theme.ink
    readonly property color inkSoft: Theme.inkSoft
    readonly property color inkFaint: Theme.inkFaint
    readonly property color popup: Theme.popup
    function veil(a) { return Theme.veil(a) }

    readonly property string etat: backend.etat
    readonly property bool ouvert: etat === "ouvert"
    readonly property bool occupe: backend.occupe !== ""
    property int choisie: -1               // la fiche montrée à droite (son numéro)
    property var detail: ({})              // ce qu'on en montre
    property bool montre: false            // son mot de passe est affiché en clair
    property bool edition: false           // le formulaire est ouvert
    property int editee: -1                // la fiche qu'il modifie (-1 : une nouvelle)
    property var depart: ({})              // les valeurs du formulaire à son ouverture
    property bool generateur: false
    property var forceForm: ({ bits: 0, niveau: 0, texte: "" })
    property var forceNeuf: ({ bits: 0, niveau: 0, texte: "" })
    property bool sur: false               // la fermeture a été confirmée
    property var code: ({})                // le code à usage unique de la fiche montrée, s'il y en a un

    readonly property var traces: ({
        cadenas: "M6.500 9V6.800a3.500 3.500 0 0 1 7 0V9M5.200 9h9.600a1 1 0 0 1 1 1v5.800a1 1 0 0 1-1 1H5.200a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1zM10 12.300v2.200",
        ajouter: "M10 4.500v11M4.500 10h11",
        chercher: "M8.800 3.600a5.200 5.200 0 1 0 0 10.400a5.200 5.200 0 1 0 0-10.400zM12.600 12.600l3.800 3.800",
        plus: "M5 10h.1M10 10h.1M15 10h.1",
        fermer: "M6 6l8 8M14 6l-8 8",
        bas: "M6 8l4 4 4-4",
        coche: "M5 10.500l3.200 3.200L15 7",
        oeil: "M2.500 10s2.800-5 7.500-5 7.500 5 7.500 5-2.800 5-7.500 5-7.500-5-7.500-5zM10 7.800a2.200 2.200 0 1 0 0 4.400a2.200 2.200 0 1 0 0-4.400z",
        oeilBarre: "M2.500 10s2.800-5 7.500-5 7.500 5 7.500 5-2.800 5-7.500 5-7.500-5-7.500-5zM10 7.800a2.200 2.200 0 1 0 0 4.400a2.200 2.200 0 1 0 0-4.400zM4 4l12 12",
        copier: "M8 7.500h7.500a1 1 0 0 1 1 1V16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V8.500a1 1 0 0 1 1-1zM4.500 12.500H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h7.500a1 1 0 0 1 1 1v.500",
        lien: "M11.500 4h4.500v4.500M16 4l-7 7M14 11.500V15a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h3.500",
        corbeille: "M4.500 6h11M8 6V4.500h4V6M6 6l.700 9.600a1 1 0 0 0 1 .900h4.600a1 1 0 0 0 1-.900L14 6M8.500 9v4.500M11.500 9v4.500",
        dossier: "M3 6.200A1.700 1.700 0 0 1 4.700 4.500h3.100l1.700 1.900h5.800A1.700 1.700 0 0 1 17 8.100v5.900a1.700 1.700 0 0 1-1.700 1.700H4.700A1.700 1.700 0 0 1 3 14z",
        cle: "M12.500 3.500a4 4 0 1 0 0 8a4 4 0 1 0 0-8zM9.700 10.300L3.500 16.500M5.500 14.500l2 2M7.700 12.300l1.500 1.500",
        tirer: "M15.500 10a5.500 5.500 0 1 1-1.600-3.900M15.500 3.800v2.700h-2.700",
        crayon: "M4 16l.800-3.300L13.500 4a1.400 1.400 0 0 1 2 0l.500.500a1.400 1.400 0 0 1 0 2L7.300 15.200zM12.300 5.200l2.500 2.500",
        trombone: "M14.800 9.400l-5.300 5.300a2.700 2.700 0 0 1-3.800-3.800l5.800-5.800a1.800 1.800 0 0 1 2.500 2.500l-5.700 5.700a.900.900 0 0 1-1.300-1.300l4.900-4.900",
        recevoir: "M10 4v8.500M6.500 9.500l3.500 3.500 3.500-3.500M4.500 15.500h11",
        clavier: "M3.500 6h13a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1zM5.500 8.500h.1M8.500 8.500h.1M11.500 8.500h.1M14.500 8.500h.1M6.500 11.500h7"
    })

    // ---- la fiche montrée
    function presente(no) {
        var l = backend.fiches
        for (var i = 0; i < l.length; i++) if (l[i].no === no) return true
        return false
    }
    // la fiche montrée suit la liste : si elle n'y est plus (supprimée, autre dossier), on ne la montre plus
    function relire() {
        if (choisie >= 0) {
            var f = backend.fiche(choisie)
            if (f.no === undefined || !presente(choisie)) { choisie = -1; detail = ({}) } else detail = f
        } else detail = ({})
        code = detail.code === true ? backend.code(choisie) : ({})
    }
    // le code change toutes les 30 secondes : on le recalcule chaque seconde tant qu'il est à l'écran
    Timer { interval: 1000; repeat: true; running: win.ouvert && win.visible && !win.edition && win.detail.code === true
            onTriggered: win.code = backend.code(win.choisie) }
    function choisir(no) {
        garder(function() { win.montre = false; win.choisie = no; win.relire() })
    }
    onChoisieChanged: montre = false

    // ---- le formulaire
    readonly property bool change: edition && (fTitre.text !== depart.titre || fIdentifiant.text !== depart.identifiant
                                               || fMdp.text !== depart.mdp || fUrl.text !== depart.url
                                               || fDossier.text !== depart.dossier || fNotes.text !== depart.notes)
    // quitter le formulaire : s'il a changé, on le demande d'abord
    function garder(suite) {
        if (edition && change) { abandon.suite = suite; abandon.open() }
        else { edition = false; suite() }
    }
    function ouvrirForm(no) {
        var f = no >= 0 ? backend.fiche(no) : ({})
        depart = { titre: no >= 0 ? f.titre : "", identifiant: f.identifiant || "", mdp: no >= 0 ? backend.motDePasse(no) : "",
                   url: f.url || "", notes: f.notes || "", dossier: no >= 0 ? f.dossier : backend.groupe }
        fTitre.text = depart.titre; fIdentifiant.text = depart.identifiant; fMdp.text = depart.mdp
        fUrl.text = depart.url; fDossier.text = depart.dossier; fNotes.text = depart.notes
        fMdp.cache = true
        generateur = false
        editee = no
        edition = true
        backend.dire("")
        fTitre.forceActiveFocus()
    }
    function nouvelle() { garder(function() { win.ouvrirForm(-1) }) }
    // « Changer maintenant » : le formulaire, avec un nouveau mot de passe déjà tiré
    function changerMdp(no) { ouvrirForm(no); generateur = true; tirer() }
    function saisir(quoi) { if (ouvert && !occupe && choisie >= 0 && !edition) backend.saisir(choisie, quoi) }
    function enregistrer() {
        if (win.occupe) return
        backend.enregistrer(editee, { titre: fTitre.text, identifiant: fIdentifiant.text, mdp: fMdp.text, url: fUrl.text,
                                      dossier: fDossier.text, notes: fNotes.text })
    }
    // générateur
    property int gLong: 20
    property bool gMaj: true
    property bool gChiffres: true
    property bool gSymboles: true
    property bool gLisible: false
    function tirer() { fMdp.text = backend.generer(gLong, gMaj, gChiffres, gSymboles, gLisible); fMdp.cache = false }

    function faire(a) {
        if (a === "mdp") { boiteMdp.open() }
        else if (a === "exporter") backend.exporter()
        else if (a === "autre") garder(function() { backend.ouvrirAutre() })
        else if (a === "defaut") garder(function() { backend.coffreDefaut() })
        else if (a === "reglages") boiteReglages.open()
    }
    function nombre(n, un, plusieurs) { return n === 0 ? "Aucune " + un : n === 1 ? "1 " + un : n + " " + plusieurs }

    Connections {
        target: backend
        function onVueChanged() { win.relire() }
        function onContenuChanged() { win.relire() }
        function onEtatChanged() {
            if (!win.ouvert) {
                win.edition = false; win.choisie = -1; win.detail = ({}); win.montre = false
                recherche.text = ""; fMdp.text = ""; win.depart = ({})
                boiteMdp.close(); boiteReglages.close(); abandon.close(); confirme.close(); boiteCode.close(); boiteDossier.close()
                win.code = ({})
                champOuvrir.text = ""
                if (win.etat === "verrouille") champOuvrir.forceActiveFocus()
                else if (win.etat === "nouveau") neuf1.forceActiveFocus()
            }
        }
        function onEnregistre(no) {
            win.edition = false
            if (!win.presente(no)) { recherche.text = ""; backend.choisirDossier("") }      // rangée ailleurs : on va la montrer
            win.choisie = no
            win.relire()
        }
        function onFait(quoi) {
            if (quoi === "mdp") boiteMdp.close()
            else if (quoi === "code") boiteCode.close()
            else if (quoi === "renommer") boiteDossier.close()
            else { champOuvrir.text = ""; neuf1.text = ""; neuf2.text = ""; recherche.forceActiveFocus() }
        }
        function onMontrer() { win.showNormal(); win.raise(); win.requestActivate() }
        // saisie automatique : la fenêtre se range, celle d'avant reprend le clavier et reçoit le texte
        function onCacher() { win.showMinimized() }
    }
    Component.onCompleted: {
        if (etat === "verrouille") champOuvrir.forceActiveFocus()
        else if (etat === "nouveau") neuf1.forceActiveFocus()
    }
    onClosing: (close) => {
        if (win.edition && win.change && !win.sur) {
            close.accepted = false
            abandon.suite = function() { win.sur = true; win.close() }
            abandon.open()
        } else if (win.visibility === Window.Windowed) {
            backend.fermeture(win.width, win.height)
        }
    }

    readonly property bool libre: ouvert && !boiteMdp.visible && !boiteReglages.visible && !abandon.visible && !confirme.visible
                                  && !boiteCode.visible && !boiteDossier.visible
    Shortcut { sequence: "Ctrl+F"; enabled: win.libre; onActivated: { recherche.forceActiveFocus(); recherche.selectAll() } }
    Shortcut { sequence: "Ctrl+N"; enabled: win.libre; onActivated: win.nouvelle() }
    Shortcut { sequence: "Ctrl+L"; enabled: win.libre; onActivated: win.garder(function() { backend.verrouiller() }) }
    Shortcut { sequence: "Ctrl+S"; enabled: win.libre && win.edition; onActivated: win.enregistrer() }
    Shortcut { sequence: "Ctrl+Shift+V"; enabled: win.libre; onActivated: win.saisir("tout") }
    Shortcut { sequence: "Ctrl+W"; onActivated: win.close() }
    Shortcut {
        sequence: "Escape"; enabled: win.libre && (win.edition || recherche.text !== "")
        onActivated: { if (win.edition) win.garder(function() {}); else recherche.text = "" }
    }

    // ---- éléments communs
    component Glyph: Item {
        id: g
        property string d: ""
        property color tint: win.inkSoft
        property real taille: 20
        implicitWidth: taille; implicitHeight: taille
        Shape {
            width: 20; height: 20
            scale: g.taille / 20
            transformOrigin: Item.TopLeft
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: g.tint
                strokeWidth: 1.5
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin
                PathSvg { path: g.d }
            }
        }
    }
    component Label: Text {
        color: win.ink
        font.family: "Inter"
        font.pixelSize: 13
        elide: Text.ElideRight
    }
    component Lien: Label {
        id: lien
        signal active()
        color: zoneLien.containsMouse || activeFocus ? Theme.accentInk : win.inkSoft
        activeFocusOnTab: true
        Accessible.role: Accessible.Link
        Accessible.name: text
        Keys.onReturnPressed: active()
        Keys.onSpacePressed: active()
        MouseArea { id: zoneLien; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: lien.active() }
    }
    // bouton à pictogramme : son nom apparaît au survol
    component Outil: Item {
        id: outil
        property string trace: ""
        property string nom: ""
        property bool actif: false
        signal active()
        implicitWidth: 34; implicitHeight: 34
        opacity: enabled ? 1 : 0.35
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: nom
        Accessible.onPressAction: active()
        Keys.onReturnPressed: active()
        Keys.onSpacePressed: active()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: outil.actif ? Theme.teinte(Theme.accent, 0.14) : zoneOutil.containsMouse ? win.veil(0.08) : "transparent"
            border.width: outil.activeFocus ? 1 : 0
            border.color: Theme.accentInk
            scale: zoneOutil.pressed ? Theme.enfonce : 1
        }
        Glyph { anchors.centerIn: parent; d: outil.trace; tint: outil.actif ? Theme.accentInk : win.ink }
        MouseArea { id: zoneOutil; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: outil.active() }
        ToolTip {
            visible: zoneOutil.containsMouse && outil.nom !== ""
            delay: 500
            text: outil.nom
            font.family: "Inter"; font.pixelSize: 12
            palette.toolTipText: win.ink
            background: Rectangle { radius: 8; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        }
    }
    component Bouton: Item {
        id: bouton
        property string texte: ""
        property bool alerte: false
        property bool principal: false     // le geste attendu : plein, à la couleur d'accent
        signal active()
        implicitWidth: libelle.implicitWidth + 28; implicitHeight: 32
        opacity: enabled ? 1 : 0.35
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: texte
        Accessible.onPressAction: active()
        Keys.onReturnPressed: active()
        Keys.onSpacePressed: active()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: bouton.principal ? (zoneBouton.containsMouse ? Qt.lighter(Theme.accent, 1.12) : Theme.accent)
                                    : zoneBouton.containsMouse ? win.veil(0.12) : win.veil(0.07)
            border.width: bouton.principal && !bouton.activeFocus ? 0 : 1
            border.color: bouton.activeFocus ? Theme.accentInk : win.veil(0.08)
            scale: zoneBouton.pressed ? Theme.enfonce : 1
        }
        Label { id: libelle; anchors.centerIn: parent; text: bouton.texte; font.weight: bouton.principal ? Font.DemiBold : Font.Medium
                color: bouton.principal ? Theme.surAccent : bouton.alerte ? Theme.red : win.ink }
        MouseArea { id: zoneBouton; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bouton.active() }
    }
    // champ de saisie ; `cache` : un mot de passe (points) ; les outils posés dedans se rangent à droite
    component Champ: Rectangle {
        id: champ
        property alias text: saisie.text
        property alias saisie: saisie
        property string invite: ""
        property bool cache: false
        default property alias outils: rangee.data
        signal valide()
        implicitWidth: 280; implicitHeight: 34
        radius: Theme.rayonBouton
        color: win.veil(saisie.activeFocus ? 0.09 : 0.05)
        border.width: 1
        border.color: saisie.activeFocus ? Theme.accentInk : win.veil(0.07)
        function forceActiveFocus() { saisie.forceActiveFocus() }
        function selectAll() { saisie.selectAll() }
        TextField {
            id: saisie
            anchors.fill: parent
            leftPadding: 11
            rightPadding: rangee.width + 8
            font.family: champ.cache || !champ.fixe ? "Inter" : "monospace"
            font.pixelSize: 13
            color: win.ink
            echoMode: champ.cache ? TextInput.Password : TextInput.Normal
            passwordCharacter: "•"
            passwordMaskDelay: 0
            inputMethodHints: champ.cache ? Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase : Qt.ImhNone
            placeholderText: champ.invite
            placeholderTextColor: win.inkFaint
            selectionColor: Theme.accent
            selectedTextColor: Theme.surAccent
            selectByMouse: true
            background: null
            Keys.onReturnPressed: champ.valide()
            Keys.onEnterPressed: champ.valide()
        }
        property bool fixe: false          // en clair, des lettres qui ne se confondent pas (l et 1, O et 0)
        Row { id: rangee; anchors.right: parent.right; anchors.rightMargin: 2; anchors.verticalCenter: parent.verticalCenter; spacing: 0 }
    }
    component Ascenseur: ScrollBar {
        id: ascenseur
        padding: 3
        minimumSize: 0.06
        contentItem: Rectangle {
            implicitWidth: 6; implicitHeight: 6
            radius: 3
            color: win.veil(ascenseur.pressed ? 0.4 : ascenseur.hovered ? 0.3 : 0.18)
            opacity: ascenseur.size < 1 ? 1 : 0
        }
        background: null
    }
    // menu en liste : { t: texte, a: action, coche: bool, ok: bool } ; { trait: true } sépare
    component Menu_: Popup {
        id: m
        property var actions: []
        signal choisi(string action)
        readonly property real rayon: 12
        width: 288
        padding: 6
        background: Rectangle { radius: m.rayon; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: Column {
            Repeater {
                model: m.actions
                delegate: Item {
                    id: ligneMenu
                    required property var modelData
                    readonly property bool trait: modelData.trait === true
                    readonly property bool possible: modelData.ok === undefined || modelData.ok === true
                    width: m.width - 12
                    height: trait ? 9 : 32
                    Rectangle { visible: ligneMenu.trait; anchors.centerIn: parent; width: parent.width - 16; height: 1; color: win.veil(0.08) }
                    Rectangle {
                        visible: !ligneMenu.trait
                        anchors.fill: parent
                        radius: Theme.rayonDedans(m.rayon, m.padding)
                        color: zoneMenu.containsMouse && ligneMenu.possible ? win.veil(0.08) : "transparent"
                        opacity: ligneMenu.possible ? 1 : 0.4
                        Glyph { x: 6; anchors.verticalCenter: parent.verticalCenter; taille: 16; d: win.traces.coche; tint: Theme.accentInk; visible: ligneMenu.modelData.coche === true }
                        Label { x: 30; width: parent.width - 40; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.t || "" }
                        MouseArea { id: zoneMenu; anchors.fill: parent; hoverEnabled: true; onClicked: if (ligneMenu.possible) { m.close(); m.choisi(ligneMenu.modelData.a) } }
                    }
                }
            }
        }
    }
    // choix dans une liste déroulante : options [{ v, t }]
    component Choix: Item {
        id: choix
        property var options: []
        property int valeur: 0
        signal change(int v)
        implicitWidth: 170; implicitHeight: 32
        activeFocusOnTab: true
        Keys.onReturnPressed: menuChoix.visible ? menuChoix.close() : menuChoix.open()
        Keys.onSpacePressed: menuChoix.visible ? menuChoix.close() : menuChoix.open()
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: zoneChoix.containsMouse ? win.veil(0.12) : win.veil(0.07)
            border.width: 1
            border.color: choix.activeFocus ? Theme.accentInk : win.veil(0.08)
        }
        Label {
            x: 12; width: parent.width - 40; anchors.verticalCenter: parent.verticalCenter
            text: { for (var i = 0; i < choix.options.length; i++) if (choix.options[i].v === choix.valeur) return choix.options[i].t; return "" }
        }
        Glyph { anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; taille: 16; d: win.traces.bas }
        MouseArea { id: zoneChoix; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: menuChoix.visible ? menuChoix.close() : menuChoix.open() }
        Menu_ {
            id: menuChoix
            y: choix.height + 4
            width: choix.width
            closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
            actions: choix.options.map(function(o) { return { t: o.t, a: String(o.v), coche: o.v === choix.valeur } })
            onChoisi: (a) => choix.change(parseInt(a))
        }
    }
    // case à cocher du générateur
    component Coche: Item {
        id: coche
        property string texte: ""
        property bool cochee: false
        signal bascule()
        implicitWidth: 22 + libelleCoche.implicitWidth + 8; implicitHeight: 26
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox
        Accessible.name: texte
        Accessible.checked: cochee
        Keys.onSpacePressed: bascule()
        Keys.onReturnPressed: bascule()
        Rectangle {
            id: boite
            width: 16; height: 16; radius: 5
            anchors.verticalCenter: parent.verticalCenter
            color: coche.cochee ? Theme.accent : "transparent"
            border.width: 1
            border.color: coche.activeFocus ? Theme.accentInk : coche.cochee ? Theme.accent : win.veil(0.3)
            Glyph { anchors.centerIn: parent; taille: 14; d: win.traces.coche; tint: Theme.surAccent; visible: coche.cochee }
        }
        Label { id: libelleCoche; x: 24; anchors.verticalCenter: parent.verticalCenter; text: coche.texte; color: win.inkSoft }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: coche.bascule() }
    }
    // une ligne de la colonne des dossiers
    component Rang: Item {
        id: rang
        property string texte: ""
        property string trace: ""
        property int nombre: 0
        property int niveau: 0
        property bool choisi: false
        property bool retirable: false
        property bool renommable: false
        readonly property int outils: survol.hovered ? (retirable ? 1 : 0) + (renommable ? 1 : 0) : 0
        signal active()
        signal retire()
        signal renomme()
        width: 188; height: 32
        HoverHandler { id: survol }
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: rang.choisi ? Theme.teinte(Theme.accent, 0.14) : survol.hovered ? win.veil(0.07) : "transparent"
        }
        Glyph { x: 8 + rang.niveau * 14; anchors.verticalCenter: parent.verticalCenter; taille: 16; d: rang.trace; tint: rang.choisi ? Theme.accentInk : win.inkSoft }
        Label { x: 32 + rang.niveau * 14; width: parent.width - x - Math.max(40, 8 + rang.outils * 28); anchors.verticalCenter: parent.verticalCenter; text: rang.texte
                font.weight: rang.choisi ? Font.DemiBold : Font.Normal }
        Label { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                visible: rang.outils === 0; text: rang.nombre; color: win.inkFaint; font.pixelSize: 11 }
        MouseArea { id: zoneRang; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rang.active() }
        Row {
            visible: rang.outils > 0
            anchors.right: parent.right; anchors.rightMargin: 2; anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Outil { objectName: "outilRenommer"; visible: rang.renommable; implicitWidth: 26; implicitHeight: 26; trace: win.traces.crayon; nom: "Renommer ce dossier"; onActive: rang.renomme() }
            Outil { visible: rang.retirable; implicitWidth: 26; implicitHeight: 26; trace: win.traces.fermer; nom: "Retirer ce dossier vide"; onActive: rang.retire() }
        }
    }
    // nom d'un champ du formulaire, au-dessus de lui
    component Nom: Label { color: win.inkFaint; font.pixelSize: 11; Layout.topMargin: 6 }
    // une ligne de la fiche montrée : son nom, sa valeur, et à droite ce qu'on peut en faire
    component Info: Item {
        id: info
        property string nom: ""
        property string valeur: ""
        property bool fixe: false
        default property alias outils: rangeeInfo.data
        Layout.fillWidth: true
        implicitHeight: Math.max(52, 24 + valeurInfo.height + 10)
        Label { y: 6; text: info.nom; color: win.inkFaint; font.pixelSize: 11 }
        // un mot de passe affiché se lit en entier : il passe à la ligne au lieu d'être coupé
        Label { id: valeurInfo; y: 24; width: parent.width - rangeeInfo.width - 10; text: info.valeur; font.pixelSize: 14
                font.family: info.fixe ? "monospace" : "Inter"
                wrapMode: info.fixe ? Text.WrapAnywhere : Text.NoWrap; elide: info.fixe ? Text.ElideNone : Text.ElideRight }
        Row { id: rangeeInfo; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 2 }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.veil(0.06) }
    }
    // « Force : bon (82 bits) » ; la couleur ne dit que les deux bouts
    component Force: Label {
        property var mesure: ({ bits: 0, niveau: 0, texte: "" })
        text: mesure.texte === "" ? "" : mesure.texte + " (" + mesure.bits + " bits)"
        color: mesure.niveau === 0 ? Theme.red : mesure.niveau === 3 ? Theme.good : win.inkSoft
        font.pixelSize: 12
    }

    // ---- boîtes
    Popup {
        id: abandon
        property var suite: null
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 420
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Abandonner les changements ?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "Ce que vous avez tapé dans cette fiche n'est pas enregistré."; color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { objectName: "abandonRester"; texte: "Continuer la fiche"; onActive: abandon.close() }
                Bouton { objectName: "abandonPerdre"; texte: "Abandonner"; alerte: true
                         onActive: { var s = abandon.suite; abandon.suite = null; abandon.close(); win.edition = false; if (s) s() } }
            }
        }
    }
    Popup {
        id: confirme
        property string titre: ""
        property string texte: ""
        property string action: ""
        property var suite: null
        function demander(t, x, a, s) { titre = t; texte = x; action = a; suite = s; open() }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: confirme.titre; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: confirme.texte; color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: confirme.close() }
                Bouton { objectName: "confirmeOui"; texte: confirme.action; alerte: true
                         onActive: { var s = confirme.suite; confirme.suite = null; confirme.close(); if (s) s() } }
            }
        }
    }
    Popup {
        id: boiteMdp
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onOpened: { ancien.text = ""; change1.text = ""; change2.text = ""; backend.dire(""); ancien.forceActiveFocus() }
        onClosed: { ancien.text = ""; change1.text = ""; change2.text = "" }
        function valider() { if (!win.occupe) backend.changerMdp(ancien.text, change1.text, change2.text) }
        contentItem: ColumnLayout {
            spacing: 6
            Label { text: "Changer le mot de passe du coffre"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "Le coffre est rechiffré avec le nouveau mot de passe. Les copies faites avant gardent l'ancien."
                    color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.bottomMargin: 4 }
            Nom { text: "Mot de passe actuel" }
            Champ { id: ancien; objectName: "mdpAncien"; cache: true; Layout.fillWidth: true; onValide: change1.forceActiveFocus() }
            Nom { text: "Nouveau mot de passe" }
            Champ { id: change1; objectName: "mdpNouveau"; cache: true; Layout.fillWidth: true; onValide: change2.forceActiveFocus() }
            Force { mesure: change1.text === "" ? ({ bits: 0, niveau: 0, texte: "" }) : backend.force(change1.text) }
            Nom { text: "Encore une fois" }
            Champ { id: change2; objectName: "mdpEncore"; cache: true; Layout.fillWidth: true; onValide: boiteMdp.valider() }
            Label { objectName: "mdpAvis"; text: backend.alerte ? backend.avis : ""; color: Theme.red; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: boiteMdp.close() }
                Bouton { objectName: "mdpChanger"; texte: backend.occupe === "mdp" ? "Rechiffrement…" : "Changer"; principal: true
                         enabled: !win.occupe && ancien.text !== "" && change1.text !== ""; onActive: boiteMdp.valider() }
            }
        }
    }
    Popup {
        id: boiteCode
        objectName: "boiteCode"
        property bool ajout: true
        readonly property bool empeche: (win.detail.joints || []).length > 0      // KeePassXC viderait les pièces jointes
        function ouvrir(a) { ajout = a; open() }
        function valider() {
            if (!win.occupe && !empeche && mdpCode.text !== "" && (!ajout || cleCode.text.trim() !== ""))
                backend.reglerCode(win.choisie, ajout ? cleCode.text : "", mdpCode.text)
        }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 460
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onOpened: { cleCode.text = ""; mdpCode.text = ""; backend.dire(""); if (ajout) cleCode.forceActiveFocus(); else mdpCode.forceActiveFocus() }
        onClosed: { cleCode.text = ""; mdpCode.text = "" }
        contentItem: ColumnLayout {
            spacing: 6
            Label { text: boiteCode.ajout ? "Ajouter un code à usage unique" : "Retirer le code à usage unique"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.bottomMargin: 4
                    text: boiteCode.empeche ? "Cette fiche porte des pièces jointes, et KeePassXC les viderait en changeant son code. Enregistrez-les ailleurs, retirez-les de la fiche, puis revenez ici : vous les remettrez après."
                          : boiteCode.ajout ? "Quand un site propose la validation en deux étapes avec une application, il montre un QR code et, à côté, une clé à recopier (« saisir la clé à la main »). Collez cette clé ici : la fiche donnera le code demandé à chaque connexion."
                          : "La fiche ne donnera plus de code. Coupez d'abord la validation en deux étapes sur le site, sinon vous ne pourrez plus vous y connecter." }
            Nom { visible: boiteCode.ajout && !boiteCode.empeche; text: "Clé donnée par le site" }
            Champ { id: cleCode; objectName: "cleCode"; visible: boiteCode.ajout && !boiteCode.empeche; fixe: true; invite: "JBSW Y3DP EHPK 3PXP"; Layout.fillWidth: true
                    onValide: mdpCode.forceActiveFocus() }
            Nom { visible: !boiteCode.empeche; text: "Mot de passe du coffre" }
            Champ { id: mdpCode; objectName: "mdpCode"; visible: !boiteCode.empeche; cache: true; Layout.fillWidth: true; onValide: boiteCode.valider() }
            Label { visible: !boiteCode.empeche; text: "Le coffre le redemande pour ce changement : il ne le garde pas en mémoire."; color: win.inkFaint; font.pixelSize: 11
                    wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Label { objectName: "codeAvis"; text: backend.alerte ? backend.avis : ""; color: Theme.red; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: boiteCode.empeche ? "Fermer" : "Annuler"; onActive: boiteCode.close() }
                Bouton { objectName: "codeValider"; visible: !boiteCode.empeche; principal: boiteCode.ajout; alerte: !boiteCode.ajout
                         texte: backend.occupe === "code" ? "Un instant…" : boiteCode.ajout ? "Ajouter" : "Retirer le code"
                         enabled: !win.occupe && mdpCode.text !== "" && (!boiteCode.ajout || cleCode.text.trim() !== ""); onActive: boiteCode.valider() }
            }
        }
    }
    Popup {
        id: boiteDossier
        objectName: "boiteDossier"
        property string chemin: ""
        function ouvrir(c) { chemin = c; open() }
        function valider() { if (!win.occupe && nomDossier.text.trim() !== "") backend.renommerDossier(chemin, nomDossier.text) }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 420
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onOpened: { nomDossier.text = chemin.split("/").pop(); backend.dire(""); nomDossier.forceActiveFocus(); nomDossier.selectAll() }
        contentItem: ColumnLayout {
            spacing: 6
            Label { text: "Renommer le dossier"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "Ses fiches et ses sous-dossiers le suivent."; color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.bottomMargin: 4 }
            Champ { id: nomDossier; objectName: "nomDossier"; Layout.fillWidth: true; onValide: boiteDossier.valider() }
            Label { objectName: "dossierAvis"; text: backend.alerte ? backend.avis : ""; color: Theme.red; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: boiteDossier.close() }
                Bouton { objectName: "dossierValider"; principal: true; texte: backend.occupe === "renommer" ? "Un instant…" : "Renommer"
                         enabled: !win.occupe && nomDossier.text.trim() !== ""; onActive: boiteDossier.valider() }
            }
        }
    }
    Popup {
        id: boiteReglages
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 540
        padding: 22
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 12
            Label { text: "Réglages du coffre"; font.pixelSize: 16; font.weight: Font.DemiBold }
            RowLayout {
                Layout.fillWidth: true
                Label { text: "Verrouiller après un temps sans activité"; Layout.fillWidth: true }
                Choix { objectName: "choixVerrou"; options: backend.verrous; valeur: backend.reglages.verrou; onChange: (v) => backend.regler("verrou", v) }
            }
            RowLayout {
                Layout.fillWidth: true
                Label { text: "Effacer un mot de passe copié après"; Layout.fillWidth: true }
                Choix { objectName: "choixEfface"; options: backend.effaces; valeur: backend.reglages.efface; onChange: (v) => backend.regler("efface", v) }
            }
            RowLayout {
                Layout.fillWidth: true
                Label { text: "Proposer de changer un mot de passe après"; Layout.fillWidth: true }
                Choix { objectName: "choixRappel"; options: backend.rappels; valeur: backend.reglages.rappel; onChange: (v) => backend.regler("rappel", v) }
            }
            Coche { objectName: "cocheEntree"; texte: "Appuyer sur Entrée à la fin de la saisie automatique"; cochee: backend.reglages.entree
                    onBascule: backend.regler("entree", backend.reglages.entree ? 0 : 1) }
            Label { text: "Le coffre se verrouille aussi quand l'écran se verrouille, à la mise en veille et quand cette fenêtre se ferme."
                    color: win.inkSoft; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Bouton { texte: "Fermer"; Layout.alignment: Qt.AlignRight; onActive: boiteReglages.close() }
        }
    }

    Fond { anchors.fill: parent; source: backend.fond }
    // la fenêtre n'a pas la barre de titre du système : on l'attrape par le haut du panneau
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 60 }

    Rectangle {
        id: panneau
        anchors.fill: parent
        color: Theme.glass

        // ------------------------------------------------------------ barre du haut
        RowLayout {
            id: haut
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 20
            anchors.rightMargin: 14
            height: 56
            spacing: 6
            Shape {
                implicitWidth: 22; implicitHeight: 22
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: "transparent"; fillColor: win.ink
                    PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" }
                }
                Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: Theme.accent }
            }
            Label { text: "Mots de passe"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft; Layout.leftMargin: 2; Layout.rightMargin: 14 }
            Champ {
                id: recherche
                objectName: "recherche"
                visible: win.ouvert
                invite: "Rechercher dans le coffre"
                Layout.fillWidth: true
                Layout.maximumWidth: 360
                onTextChanged: backend.filtre = text
                saisie.leftPadding: 34
                Outil { visible: recherche.text !== ""; implicitWidth: 30; implicitHeight: 30; trace: win.traces.fermer; nom: "Effacer la recherche"; onActive: { recherche.text = ""; recherche.forceActiveFocus() } }
                Glyph { parent: recherche; x: 9; anchors.verticalCenter: parent.verticalCenter; taille: 16; d: win.traces.chercher; tint: win.inkFaint }
            }
            Item { Layout.fillWidth: true }
            Outil { objectName: "outilNouvelle"; visible: win.ouvert; trace: win.traces.ajouter; nom: "Nouvelle fiche (Ctrl+N)"; onActive: win.nouvelle() }
            Outil { objectName: "outilVerrou"; visible: win.ouvert; trace: win.traces.cadenas; nom: "Verrouiller le coffre (Ctrl+L)"; onActive: win.garder(function() { backend.verrouiller() }) }
            Outil {
                id: outilPlus
                visible: win.ouvert
                trace: win.traces.plus; nom: menuPlus.visible ? "" : "Autres commandes"; actif: menuPlus.visible
                onActive: menuPlus.visible ? menuPlus.close() : menuPlus.open()
                Menu_ {
                    id: menuPlus
                    objectName: "menuPlus"
                    x: outilPlus.width - width
                    y: outilPlus.height + 6
                    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                    actions: [{ t: "Changer le mot de passe du coffre…", a: "mdp" }, { t: "Enregistrer une copie du coffre…", a: "exporter" }, { trait: true },
                              { t: "Ouvrir un autre coffre KeePass…", a: "autre" }].concat(
                                 backend.ailleurs ? [{ t: "Revenir au coffre d'AetherOS", a: "defaut" }] : []).concat(
                                 [{ trait: true }, { t: "Réglages…", a: "reglages" }])
                    onChoisi: (a) => win.faire(a)
                }
            }
            Rectangle { visible: win.ouvert; Layout.leftMargin: 4; implicitWidth: 1; implicitHeight: 18; color: win.veil(0.1) }
            BoutonsFenetre {}
        }
        Horizon {
            id: horizon
            anchors.top: haut.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            vivant: win.active
        }

        // ------------------------------------------------------------ pas de coffre ouvert
        Item {
            anchors.top: horizon.bottom
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            visible: !win.ouvert

            // KeePassXC manque
            ColumnLayout {
                visible: win.etat === "absent"
                anchors.centerIn: parent
                width: 400
                spacing: 8
                Label { text: "KeePassXC n'est pas installé"; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
                Label { text: "Le coffre s'appuie sur KeePassXC pour chiffrer vos mots de passe, et il manque sur ce système. Une mise à jour d'AetherOS le remettra."
                        color: win.inkSoft; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
            }

            // premier lancement : créer le coffre
            ColumnLayout {
                visible: win.etat === "nouveau"
                anchors.centerIn: parent
                width: 400
                spacing: 6
                Glyph { d: win.traces.cadenas; taille: 40; tint: Theme.accentInk; Layout.alignment: Qt.AlignHCenter; Layout.bottomMargin: 6 }
                Label { text: "Créer votre coffre"; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
                Label { text: "Vos mots de passe seront gardés dans un fichier chiffré, sur ce PC, sans compte ni serveur. Un seul mot de passe l'ouvre : celui que vous choisissez ici."
                        color: win.inkSoft; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
                Label { text: "Personne ne peut le retrouver à votre place. S'il est oublié, le coffre est perdu."
                        wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true; Layout.bottomMargin: 6 }
                Nom { text: "Mot de passe du coffre" }
                Champ {
                    id: neuf1; objectName: "neuf1"; cache: true; fixe: true; Layout.fillWidth: true
                    onValide: neuf2.forceActiveFocus()
                    onTextChanged: mesureNeuf.restart()
                    Outil { implicitWidth: 30; implicitHeight: 30; trace: neuf1.cache ? win.traces.oeil : win.traces.oeilBarre; nom: neuf1.cache ? "Afficher" : "Masquer"; onActive: neuf1.cache = !neuf1.cache }
                }
                Force { objectName: "forceNeuf"; mesure: win.forceNeuf }
                Nom { text: "Encore une fois" }
                Champ { id: neuf2; objectName: "neuf2"; cache: neuf1.cache; fixe: true; Layout.fillWidth: true; onValide: backend.creer(neuf1.text, neuf2.text) }
                Label { objectName: "avisNeuf"; text: backend.avis; color: backend.alerte ? Theme.red : win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
                Bouton { objectName: "boutonCreer"; texte: backend.occupe === "creer" ? "Création…" : "Créer le coffre"; principal: true; Layout.fillWidth: true; Layout.topMargin: 10
                         enabled: !win.occupe && neuf1.text !== ""; onActive: backend.creer(neuf1.text, neuf2.text) }
                Lien { text: "Ouvrir un coffre KeePass existant…"; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 10; onActive: backend.ouvrirAutre() }
            }
            Timer { id: mesureNeuf; interval: 200; onTriggered: win.forceNeuf = backend.force(neuf1.text) }

            // coffre verrouillé
            ColumnLayout {
                visible: win.etat === "verrouille"
                anchors.centerIn: parent
                width: 360
                spacing: 6
                Glyph { d: win.traces.cadenas; taille: 40; tint: Theme.accentInk; Layout.alignment: Qt.AlignHCenter; Layout.bottomMargin: 6 }
                Label { text: "Coffre verrouillé"; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
                Label { objectName: "cheminCoffre"; text: backend.chemin; color: win.inkFaint; font.pixelSize: 12; elide: Text.ElideMiddle
                        horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true; Layout.bottomMargin: 8 }
                Champ {
                    id: champOuvrir; objectName: "champOuvrir"; cache: true; fixe: true; invite: "Mot de passe du coffre"; Layout.fillWidth: true
                    onValide: if (!win.occupe) backend.deverrouiller(text)
                    Outil { implicitWidth: 30; implicitHeight: 30; trace: champOuvrir.cache ? win.traces.oeil : win.traces.oeilBarre; nom: champOuvrir.cache ? "Afficher" : "Masquer"; onActive: champOuvrir.cache = !champOuvrir.cache }
                }
                Label { objectName: "avisOuvrir"; text: backend.avis; color: backend.alerte ? Theme.red : win.inkSoft; wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true; visible: text !== "" }
                Bouton { objectName: "boutonOuvrir"; texte: backend.occupe === "ouvrir" ? "Ouverture…" : "Déverrouiller"; principal: true; Layout.fillWidth: true; Layout.topMargin: 6
                         enabled: !win.occupe && champOuvrir.text !== ""; onActive: backend.deverrouiller(champOuvrir.text) }
                Lien { text: "Ouvrir un autre coffre KeePass…"; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 10; onActive: backend.ouvrirAutre() }
                Lien { visible: backend.ailleurs; text: "Revenir au coffre d'AetherOS"; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 4; onActive: backend.coffreDefaut() }
            }
        }

        // ------------------------------------------------------------ le coffre ouvert
        Item {
            id: corps
            anchors.top: horizon.bottom
            anchors.bottom: etatBas.top
            anchors.left: parent.left
            anchors.right: parent.right
            visible: win.ouvert

            // ---- dossiers
            Flickable {
                id: colonne
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                width: 204
                contentHeight: listeDossiers.height + 20
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Molette {}
                ScrollBar.vertical: Ascenseur {}
                Column {
                    id: listeDossiers
                    x: 10; y: 10
                    spacing: 2
                    Rang { objectName: "rangTout"; texte: "Toutes les fiches"; trace: win.traces.cle; nombre: backend.compte.tout
                           choisi: backend.groupe === "" && !backend.dansCorbeille && !backend.vueAChanger; onActive: backend.choisirDossier("") }
                    Rang { objectName: "rangChanger"; visible: backend.compte.changer > 0; texte: "À changer"; trace: win.traces.tirer; nombre: backend.compte.changer
                           choisi: backend.vueAChanger; onActive: backend.choisirAChanger() }
                    Repeater {
                        model: backend.dossiers
                        delegate: Rang {
                            required property var modelData
                            texte: modelData.nom; trace: win.traces.dossier; nombre: modelData.nombre; niveau: modelData.niveau
                            choisi: backend.groupe === modelData.chemin
                            retirable: modelData.vide && !win.occupe
                            renommable: !win.occupe
                            onActive: backend.choisirDossier(modelData.chemin)
                            onRetire: backend.supprimerDossier(modelData.chemin)
                            onRenomme: win.garder(function() { boiteDossier.ouvrir(modelData.chemin) })
                        }
                    }
                    Rang { objectName: "rangCorbeille"; visible: backend.compte.corbeille > 0; texte: "Corbeille"; trace: win.traces.corbeille; nombre: backend.compte.corbeille
                           choisi: backend.dansCorbeille; onActive: backend.choisirCorbeille() }
                }
            }
            Rectangle { anchors.left: colonne.right; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 1; color: win.veil(0.06) }

            // ---- liste des fiches
            Item {
                id: milieu
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.left: colonne.right
                anchors.leftMargin: 1
                anchors.right: droite.left
                RowLayout {
                    id: enTete
                    x: 16; y: 10
                    width: parent.width - 28
                    height: 32
                    Label { objectName: "titreListe"; Layout.fillWidth: true; font.weight: Font.DemiBold
                            text: backend.filtre !== "" ? (backend.dansCorbeille ? "Dans la corbeille" : "Résultats") : backend.dansCorbeille ? "Corbeille"
                                  : backend.vueAChanger ? "Mots de passe à changer" : backend.groupe === "" ? "Toutes les fiches" : backend.groupe.replace(/\//g, " › ") }
                    Label { objectName: "nombreListe"; text: win.nombre(liste.count, "fiche", "fiches"); color: win.inkFaint; font.pixelSize: 12 }
                    Bouton { objectName: "boutonVider"; visible: backend.dansCorbeille && backend.filtre === ""; texte: "Vider"; alerte: true; enabled: !win.occupe
                             onActive: confirme.demander("Vider la corbeille du coffre ?", "Les fiches de la corbeille seront supprimées pour de bon. Elles ne pourront plus être retrouvées.",
                                                         "Vider la corbeille", function() { backend.viderCorbeille() }) }
                }
                ListView {
                    id: liste
                    objectName: "liste"
                    anchors.top: enTete.bottom
                    anchors.topMargin: 6
                    anchors.bottom: parent.bottom
                    anchors.left: parent.left
                    anchors.right: parent.right
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: backend.fiches
                    spacing: 2
                    Molette {}
                    ScrollBar.vertical: Ascenseur {}
                    activeFocusOnTab: true
                    function rangChoisi() { for (var i = 0; i < count; i++) if (model[i].no === win.choisie) return i; return -1 }
                    function pas(sens) {
                        if (count === 0) return
                        var i = Math.max(0, Math.min(count - 1, rangChoisi() + sens))
                        win.choisir(model[i].no)
                        positionViewAtIndex(i, ListView.Contain)
                    }
                    Keys.onDownPressed: pas(1)
                    Keys.onUpPressed: pas(-1)
                    Keys.onReturnPressed: if (win.choisie >= 0) backend.copier(win.choisie, "mdp")
                    delegate: Item {
                        id: ligne
                        required property var modelData
                        readonly property bool choisi: modelData.no === win.choisie
                        width: liste.width
                        height: 52
                        Rectangle {
                            anchors.fill: parent
                            anchors.leftMargin: 8; anchors.rightMargin: 10
                            radius: Theme.rayonBouton
                            color: ligne.choisi ? Theme.teinte(Theme.accent, 0.14) : zoneLigne.containsMouse ? win.veil(0.06) : "transparent"
                            border.width: ligne.choisi && liste.activeFocus ? 1 : 0
                            border.color: Theme.accentInk
                        }
                        Rectangle {
                            x: 18; anchors.verticalCenter: parent.verticalCenter
                            width: 32; height: 32; radius: 16
                            color: win.veil(0.07)
                            Label { anchors.centerIn: parent; text: ligne.modelData.initiale; font.weight: Font.DemiBold; color: ligne.choisi ? Theme.accentInk : win.inkSoft }
                        }
                        Label { x: 62; y: 9; width: parent.width - 84; text: ligne.modelData.titre; font.pixelSize: 14; font.weight: Font.Medium }
                        Label { x: 62; y: 29; width: parent.width - 84; color: win.inkFaint; font.pixelSize: 12
                                text: ligne.modelData.identifiant !== "" ? ligne.modelData.identifiant : ligne.modelData.url }
                        MouseArea {
                            id: zoneLigne
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: { liste.forceActiveFocus(); win.choisir(ligne.modelData.no) }
                            onDoubleClicked: backend.copier(ligne.modelData.no, "mdp")
                        }
                    }
                }
                // rien à montrer
                ColumnLayout {
                    visible: liste.count === 0
                    anchors.centerIn: parent
                    width: Math.min(parent.width - 40, 320)
                    spacing: 8
                    Label { objectName: "vide"; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; color: win.inkSoft
                            text: backend.filtre !== "" ? "Aucune fiche ne correspond à « " + backend.filtre + " »."
                                  : backend.compte.tout === 0 && !backend.dansCorbeille ? "Votre coffre est vide. Ajoutez votre premier mot de passe."
                                  : "Aucune fiche dans ce dossier." }
                    Bouton { visible: backend.filtre === "" && !backend.dansCorbeille && !backend.vueAChanger && !win.edition; texte: "Nouvelle fiche"; principal: true; Layout.alignment: Qt.AlignHCenter; onActive: win.nouvelle() }
                }
            }
            Rectangle { anchors.right: droite.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 1; color: win.veil(0.06) }

            // ---- à droite : la fiche choisie, ou le formulaire
            Item {
                id: droite
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.right: parent.right
                width: Math.max(340, Math.min(430, win.width * 0.38))

                // la fiche
                Flickable {
                    anchors.fill: parent
                    visible: !win.edition && win.choisie >= 0
                    contentHeight: vue.implicitHeight + 36
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    Molette {}
                    ScrollBar.vertical: Ascenseur {}
                    ColumnLayout {
                        id: vue
                        x: 22; y: 18
                        width: droite.width - 44
                        spacing: 0
                        Label { objectName: "detailTitre"; text: win.detail.titre || ""; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Label { objectName: "detailLieu"; Layout.fillWidth: true; Layout.topMargin: 2; color: win.inkFaint; font.pixelSize: 12
                                text: win.detail.corbeille ? "Dans la corbeille du coffre" : win.detail.dossier ? String(win.detail.dossier).replace(/\//g, " › ") : "Sans dossier" }
                        RowLayout {
                            Layout.topMargin: 14
                            Layout.bottomMargin: 8
                            spacing: 8
                            Bouton { objectName: "copierMdp"; visible: !win.detail.corbeille; texte: "Copier le mot de passe"; principal: true; enabled: win.detail.aMdp === true
                                     onActive: backend.copier(win.choisie, "mdp") }
                            Bouton { objectName: "boutonRestaurer"; visible: win.detail.corbeille === true; texte: "Remettre dans le coffre"; principal: true; enabled: !win.occupe && !win.detail.fige
                                     onActive: backend.restaurer(win.choisie) }
                            Item { Layout.fillWidth: true }
                            Outil { objectName: "boutonModifier"; visible: !win.detail.corbeille; trace: win.traces.crayon; nom: "Modifier la fiche"
                                    enabled: !win.occupe && !win.detail.fige; onActive: win.ouvrirForm(win.choisie) }
                            Outil { objectName: "outilSupprimer"; trace: win.traces.corbeille; enabled: !win.occupe && !win.detail.fige
                                    nom: win.detail.corbeille ? "Supprimer pour de bon" : "Mettre à la corbeille du coffre"
                                    onActive: {
                                        if (win.detail.corbeille)
                                            confirme.demander("Supprimer cette fiche pour de bon ?", "« " + win.detail.titre + " » ne pourra plus être retrouvée.", "Supprimer",
                                                              function() { backend.supprimer(win.choisie) })
                                        else backend.supprimer(win.choisie)
                                    } }
                        }
                        // saisie automatique : écrit à votre place dans la fenêtre où vous étiez
                        RowLayout {
                            visible: !win.detail.corbeille
                            Layout.bottomMargin: 8
                            spacing: 2
                            Bouton { objectName: "boutonSaisir"; texte: backend.occupe === "saisie" ? "Saisie en cours…" : "Saisie automatique"
                                     enabled: !win.occupe && (win.detail.aMdp === true || !!win.detail.identifiant); onActive: win.saisir("tout") }
                            Outil {
                                id: outilSaisie
                                trace: win.traces.bas; nom: menuSaisie.visible ? "" : "Choisir ce qui est écrit"; actif: menuSaisie.visible; enabled: !win.occupe
                                onActive: menuSaisie.visible ? menuSaisie.close() : menuSaisie.open()
                                Menu_ {
                                    id: menuSaisie
                                    y: outilSaisie.height + 6
                                    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                                    actions: [{ t: "Identifiant, puis mot de passe", a: "tout", ok: win.detail.aMdp === true || !!win.detail.identifiant },
                                              { t: "Mot de passe seulement", a: "mdp", ok: win.detail.aMdp === true },
                                              { t: "Identifiant seulement", a: "identifiant", ok: !!win.detail.identifiant }]
                                    onChoisi: (a) => win.saisir(a)
                                }
                            }
                            Label { Layout.fillWidth: true; Layout.leftMargin: 8; text: "Écrit à votre place dans la fenêtre où vous étiez"; color: win.inkFaint; font.pixelSize: 11
                                    wrapMode: Text.WordWrap; maximumLineCount: 2 }
                        }
                        Label { objectName: "detailFige"; visible: !!win.detail.fige; text: win.detail.fige || ""; color: win.inkSoft; font.pixelSize: 12; wrapMode: Text.WordWrap
                                Layout.fillWidth: true; Layout.bottomMargin: 6 }
                        Info {
                            nom: "Identifiant"; valeur: win.detail.identifiant || "—"
                            Outil { visible: !!win.detail.identifiant; trace: win.traces.copier; nom: "Copier l'identifiant"; onActive: backend.copier(win.choisie, "identifiant") }
                        }
                        Info {
                            objectName: "detailMdp"
                            nom: "Mot de passe"; fixe: win.montre
                            valeur: !win.detail.aMdp ? "—" : win.montre ? backend.motDePasse(win.choisie) : "••••••••••"
                            Outil { objectName: "outilMontrer"; visible: win.detail.aMdp === true; trace: win.montre ? win.traces.oeilBarre : win.traces.oeil; nom: win.montre ? "Masquer" : "Afficher"
                                    onActive: win.montre = !win.montre }
                            Outil { visible: win.detail.aMdp === true; trace: win.traces.copier; nom: "Copier le mot de passe"; onActive: backend.copier(win.choisie, "mdp") }
                        }
                        RowLayout {
                            visible: !!win.detail.age && !win.detail.corbeille
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            spacing: 10
                            Label { objectName: "detailAge"; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.pixelSize: 12
                                    color: win.detail.aChanger ? win.ink : win.inkFaint
                                    text: "Mot de passe changé " + (win.detail.age || "") + (win.detail.aChanger ? ". Il est temps de le changer." : ".") }
                            Bouton { objectName: "boutonChanger"; visible: win.detail.aChanger === true; texte: "Changer maintenant"; enabled: !win.occupe && !win.detail.fige
                                     onActive: win.changerMdp(win.choisie) }
                        }
                        Info {
                            nom: "Adresse"; valeur: win.detail.url || "—"
                            Outil { visible: !!win.detail.url; trace: win.traces.lien; nom: "Ouvrir dans le navigateur"; onActive: backend.ouvrirAdresse(win.choisie) }
                            Outil { visible: !!win.detail.url; trace: win.traces.copier; nom: "Copier l'adresse"; onActive: backend.copier(win.choisie, "url") }
                        }
                        // le code de la validation en deux étapes : calculé ici, il ne demande rien au site
                        Info {
                            objectName: "detailCode"
                            visible: win.detail.code === true
                            nom: "Code à usage unique"; fixe: true
                            valeur: win.code.lisible || "—"
                            Label { objectName: "codeReste"; anchors.verticalCenter: parent.verticalCenter; rightPadding: 8; font.pixelSize: 12
                                    text: win.code.reste === undefined ? "" : "change dans " + win.code.reste + " s"
                                    color: win.code.reste <= 5 ? win.ink : win.inkFaint }
                            Outil { objectName: "copierCode"; trace: win.traces.copier; nom: "Copier le code"; onActive: backend.copierCode(win.choisie) }
                        }
                        Label { visible: !!win.detail.notes; text: "Notes"; color: win.inkFaint; font.pixelSize: 11; Layout.topMargin: 8 }
                        Label { objectName: "detailNotes"; visible: !!win.detail.notes; text: win.detail.notes || ""; wrapMode: Text.Wrap; elide: Text.ElideNone
                                Layout.fillWidth: true; Layout.topMargin: 4; lineHeight: 1.25 }
                        Label { visible: joints.count > 0; text: "Pièces jointes"; color: win.inkFaint; font.pixelSize: 11; Layout.topMargin: 10 }
                        Repeater {
                            id: joints
                            model: win.detail.joints || []
                            delegate: RowLayout {
                                id: jointe
                                required property string modelData
                                objectName: "jointe"
                                Layout.fillWidth: true
                                spacing: 2
                                Glyph { d: win.traces.trombone; taille: 16 }
                                Label { Layout.fillWidth: true; Layout.leftMargin: 6; text: jointe.modelData; elide: Text.ElideMiddle }
                                Outil { objectName: "jointeEnregistrer"; trace: win.traces.recevoir; nom: "Enregistrer une copie ailleurs"; enabled: !win.occupe && !win.detail.fige
                                        onActive: backend.extraire(win.choisie, jointe.modelData) }
                                Outil { objectName: "jointeRetirer"; visible: !win.detail.corbeille; trace: win.traces.fermer; nom: "Retirer de la fiche"; enabled: !win.occupe && !win.detail.fige
                                        onActive: confirme.demander("Retirer cette pièce jointe ?", "« " + jointe.modelData + " » sera retirée de la fiche. Si vous n'en avez pas de copie ailleurs, enregistrez-la d'abord.",
                                                                    "Retirer", function() { backend.detacher(win.choisie, jointe.modelData) }) }
                            }
                        }
                        RowLayout {
                            visible: !win.detail.corbeille && !win.detail.fige
                            Layout.topMargin: 12
                            spacing: 20
                            Lien { objectName: "lienJoindre"; text: backend.occupe === "joindre" ? "Chiffrement…" : "Joindre un fichier"; font.pixelSize: 12; enabled: !win.occupe
                                   onActive: backend.joindre(win.choisie) }
                            Lien { objectName: "lienCode"; text: win.detail.code ? "Retirer le code" : "Ajouter un code à usage unique"; font.pixelSize: 12; enabled: !win.occupe
                                   onActive: boiteCode.ouvrir(!win.detail.code) }
                            Item { Layout.fillWidth: true }
                        }
                        Label { visible: win.detail.autres === true; Layout.fillWidth: true; Layout.topMargin: 12; color: win.inkSoft; font.pixelSize: 12; wrapMode: Text.WordWrap
                                text: "Cette fiche porte aussi d'autres champs, écrits par un autre logiciel. Cette fenêtre ne les montre pas, et le coffre les garde." }
                        Label { visible: !!win.detail.modifie; text: "Modifiée " + (win.detail.modifie || ""); color: win.inkFaint; font.pixelSize: 11; Layout.topMargin: 14 }
                    }
                }
                // rien de choisi
                Label {
                    visible: !win.edition && win.choisie < 0
                    anchors.centerIn: parent
                    width: parent.width - 60
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    color: win.inkFaint
                    text: "Choisissez une fiche pour la voir.\nUn double-clic copie son mot de passe."
                }

                // le formulaire
                Flickable {
                    id: formulaire
                    anchors.fill: parent
                    visible: win.edition
                    contentHeight: champs.implicitHeight + 36
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    Molette {}
                    ScrollBar.vertical: Ascenseur {}
                    ColumnLayout {
                        id: champs
                        x: 22; y: 18
                        width: droite.width - 44
                        spacing: 4
                        Label { objectName: "titreForm"; text: win.editee < 0 ? "Nouvelle fiche" : "Modifier la fiche"; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.bottomMargin: 2 }
                        Nom { text: "Nom" }
                        Champ { id: fTitre; objectName: "fTitre"; invite: "Ma banque, Steam, Netflix…"; Layout.fillWidth: true; onValide: fIdentifiant.forceActiveFocus() }
                        Nom { text: "Identifiant" }
                        Champ { id: fIdentifiant; objectName: "fIdentifiant"; invite: "Adresse e-mail ou nom de compte"; Layout.fillWidth: true; onValide: fMdp.forceActiveFocus() }
                        Nom { text: "Mot de passe" }
                        Champ {
                            id: fMdp; objectName: "fMdp"; cache: true; fixe: true; Layout.fillWidth: true
                            onValide: fUrl.forceActiveFocus()
                            onTextChanged: mesureForm.restart()
                            Outil { implicitWidth: 30; implicitHeight: 30; trace: fMdp.cache ? win.traces.oeil : win.traces.oeilBarre; nom: fMdp.cache ? "Afficher" : "Masquer"; onActive: fMdp.cache = !fMdp.cache }
                            Outil { objectName: "outilGenerer"; implicitWidth: 30; implicitHeight: 30; trace: win.traces.tirer; nom: "Générer un mot de passe"; actif: win.generateur
                                    onActive: { win.generateur = !win.generateur; if (win.generateur) win.tirer() } }
                        }
                        Force { objectName: "forceForm"; mesure: win.forceForm; visible: text !== "" }
                        Timer { id: mesureForm; interval: 200; onTriggered: win.forceForm = backend.force(fMdp.text) }
                        // le générateur
                        ColumnLayout {
                            objectName: "generateur"
                            visible: win.generateur
                            Layout.fillWidth: true
                            Layout.topMargin: 4
                            spacing: 4
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10
                                Label { text: "Longueur"; color: win.inkSoft }
                                Slider {
                                    id: glisse
                                    objectName: "gLong"
                                    Layout.fillWidth: true
                                    from: 8; to: 64; stepSize: 1
                                    value: win.gLong
                                    onMoved: { win.gLong = Math.round(value); win.tirer() }
                                    background: Rectangle {
                                        x: glisse.leftPadding; y: glisse.topPadding + glisse.availableHeight / 2 - 2
                                        width: glisse.availableWidth; height: 4; radius: 2; color: win.veil(0.12)
                                        Rectangle { width: glisse.visualPosition * parent.width; height: 4; radius: 2; color: Theme.accent }
                                    }
                                    handle: Rectangle {
                                        x: glisse.leftPadding + glisse.visualPosition * (glisse.availableWidth - width)
                                        y: glisse.topPadding + glisse.availableHeight / 2 - height / 2
                                        width: 16; height: 16; radius: 8
                                        color: win.dark ? "#f5f5f7" : "#ffffff"
                                        border.width: 1; border.color: glisse.activeFocus ? Theme.accentInk : win.veil(0.25)
                                    }
                                }
                                Label { text: win.gLong; Layout.preferredWidth: 22; horizontalAlignment: Text.AlignRight }
                                Outil { objectName: "outilTirer"; implicitWidth: 30; implicitHeight: 30; trace: win.traces.tirer; nom: "Un autre"; onActive: win.tirer() }
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 10
                                Coche { texte: "Majuscules"; cochee: win.gMaj; onBascule: { win.gMaj = !win.gMaj; win.tirer() } }
                                Coche { texte: "Chiffres"; cochee: win.gChiffres; onBascule: { win.gChiffres = !win.gChiffres; win.tirer() } }
                                Coche { objectName: "cocheSymboles"; texte: "Symboles"; cochee: win.gSymboles; onBascule: { win.gSymboles = !win.gSymboles; win.tirer() } }
                                Coche { texte: "Sans lettres qui se confondent (l, 1, O, 0)"; cochee: win.gLisible; onBascule: { win.gLisible = !win.gLisible; win.tirer() } }
                            }
                        }
                        Label { objectName: "rappelSite"; visible: win.editee >= 0 && win.depart.mdp !== "" && fMdp.text !== win.depart.mdp
                                text: "Changez-le aussi sur le site ou dans l'application : le coffre ne peut pas le faire à votre place."
                                color: win.inkSoft; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true; Layout.topMargin: 2 }
                        Nom { text: "Adresse du site" }
                        Champ { id: fUrl; objectName: "fUrl"; invite: "https://…"; Layout.fillWidth: true; saisie.inputMethodHints: Qt.ImhUrlCharactersOnly; onValide: fDossier.forceActiveFocus() }
                        Nom { text: "Dossier" }
                        Champ {
                            id: fDossier; objectName: "fDossier"; invite: "Aucun (ou un nouveau nom : Jeux, Banque…)"; Layout.fillWidth: true
                            onValide: fNotes.forceActiveFocus()
                            Outil {
                                id: outilDossiers
                                visible: backend.dossiers.length > 0
                                implicitWidth: 30; implicitHeight: 30; trace: win.traces.bas; nom: menuDossiers.visible ? "" : "Dossiers du coffre"; actif: menuDossiers.visible
                                onActive: menuDossiers.visible ? menuDossiers.close() : menuDossiers.open()
                                Menu_ {
                                    id: menuDossiers
                                    x: outilDossiers.width - width
                                    y: outilDossiers.height + 6
                                    width: 260
                                    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                                    actions: [{ t: "Aucun dossier", a: "", coche: fDossier.text === "" }].concat(
                                                 backend.dossiers.map(function(d) { return { t: d.chemin, a: d.chemin, coche: fDossier.text === d.chemin } }))
                                    onChoisi: (a) => fDossier.text = a
                                }
                            }
                        }
                        Nom { text: "Notes" }
                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 96
                            radius: Theme.rayonBouton
                            color: win.veil(fNotes.activeFocus ? 0.09 : 0.05)
                            border.width: 1
                            border.color: fNotes.activeFocus ? Theme.accentInk : win.veil(0.07)
                            Flickable {
                                id: defileNotes
                                anchors.fill: parent
                                anchors.margins: 1
                                clip: true
                                boundsBehavior: Flickable.StopAtBounds
                                ScrollBar.vertical: Ascenseur {}
                                TextArea.flickable: TextArea {
                                    id: fNotes
                                    objectName: "fNotes"
                                    textFormat: TextEdit.PlainText
                                    wrapMode: TextEdit.Wrap
                                    font.family: "Inter"; font.pixelSize: 13
                                    color: win.ink
                                    selectionColor: Theme.accent
                                    selectedTextColor: Theme.surAccent
                                    leftPadding: 10; rightPadding: 10; topPadding: 8; bottomPadding: 8
                                    selectByMouse: true
                                    background: null
                                    KeyNavigation.priority: KeyNavigation.BeforeItem
                                    KeyNavigation.tab: boutonEnregistrer
                                }
                            }
                        }
                        RowLayout {
                            Layout.topMargin: 14
                            Layout.alignment: Qt.AlignRight
                            spacing: 10
                            Bouton { objectName: "boutonAnnuler"; texte: "Annuler"; onActive: win.garder(function() {}) }
                            Bouton { id: boutonEnregistrer; objectName: "boutonEnregistrer"; principal: true
                                     texte: backend.occupe === "enregistrer" ? "Enregistrement…" : "Enregistrer"
                                     enabled: !win.occupe && fTitre.text.trim() !== "" && (win.editee < 0 || win.change); onActive: win.enregistrer() }
                        }
                    }
                }
            }
        }

        // ------------------------------------------------------------ ligne d'état
        Item {
            id: etatBas
            visible: win.ouvert
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            height: 30
            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: win.veil(0.06) }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22
                anchors.rightMargin: 22
                spacing: 20
                Label { objectName: "avis"; Layout.fillWidth: true; text: boiteMdp.visible ? "" : backend.avis; color: backend.alerte ? Theme.red : win.inkSoft; font.pixelSize: 12 }
                Label { visible: backend.ailleurs; text: backend.chemin; color: win.inkFaint; font.pixelSize: 12; elide: Text.ElideMiddle; Layout.maximumWidth: 320 }
                Label { objectName: "travail"; visible: win.occupe; text: backend.occupe === "saisie" ? "Saisie automatique…" : "Écriture dans le coffre…"; color: win.inkFaint; font.pixelSize: 12 }
            }
        }
    }
    Bords {}
}
