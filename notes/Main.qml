// Bloc-notes : l'éditeur de texte simple d'AetherOS.
// Reçoit l'objet `backend` (voir aetheros_notes.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: (win.modifie ? "• " : "") + backend.nom + " – Bloc-notes"
    width: backend.largeur
    height: backend.hauteur
    minimumWidth: 420
    minimumHeight: 300
    color: dark ? "#05060a" : "#e9edf3"

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: Theme.ink
    readonly property color inkSoft: Theme.inkSoft
    readonly property color inkFaint: Theme.inkFaint
    readonly property color popup: Theme.popup
    function veil(a) { return Theme.veil(a) }

    readonly property var r: backend.reglages
    // ---- onglets : un texte chacun (son éditeur garde son curseur et ses annulations)
    ListModel { id: docs }                 // { doc: numéro de l'onglet chez backend, modifie: bool }
    property int courant: 0                // le rang de l'onglet montré
    property var zone: zoneVide            // son éditeur
    readonly property int doc: backend.courant
    readonly property bool modifie: zone.textDocument.modified
    // rien d'écrit et pas de fichier : ouvrir un texte peut se faire ici sans rien perdre
    readonly property bool vierge: backend.chemin === "" && zone.length === 0
    property string apres: ""              // une fois le texte enregistré : « fermer » son onglet, ou « quitter »
    property bool quitte: false            // la fenêtre se ferme : on passe les textes changés en revue
    property bool sur: false               // la fermeture a été confirmée
    TextArea { id: zoneVide; visible: false }       // tant qu'aucun onglet n'existe

    function rangDe(no) { for (var i = 0; i < docs.count; i++) if (docs.get(i).doc === no) return i; return -1 }
    function zoneDe(no) { var e = editeurs.itemAt(rangDe(no)); return e ? e.zone : null }
    // l'onglet montré a changé (ou celui qui était à ce rang)
    function actualiser() {
        var e = docs.count > 0 ? editeurs.itemAt(courant) : null
        zone = e ? e.zone : zoneVide
        backend.courant = e ? docs.get(courant).doc : 0
        situer()
        if (cherche) recompter()
        if (e && !question.visible && !dehors.visible && !boiteImprimer.visible && !cherche) zone.forceActiveFocus()
    }
    onCourantChanged: actualiser()
    function aGarder(i) {                  // un texte changé, qu'on ne ferme pas sans le demander
        var e = editeurs.itemAt(i)
        return e !== null && e.zone.textDocument.modified && !(backend.cheminDe(docs.get(i).doc) === "" && e.zone.length === 0)
    }
    function fermerOnglet(i) {
        if (i < 0 || i >= docs.count) return
        if (aGarder(i)) { courant = i; quitte = false; question.open(); return }
        retirer(i)
    }
    function retirer(i) {
        if (docs.count <= 1) { sur = true; win.close(); return }       // le dernier onglet : la fenêtre se ferme
        var no = docs.get(i).doc
        docs.remove(i)
        backend.fermer(no)
        if (i < courant || courant >= docs.count) courant = courant - 1
        else actualiser()
    }
    function voisin(pas) { if (docs.count > 1) courant = (courant + pas + docs.count) % docs.count }
    property int ligne: 1
    property int colonne: 1

    readonly property var traces: ({
        nouveau: "M5.500 3h6l3.500 3.500V16a1 1 0 0 1-1 1h-8.500a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11.500 3v3.500H15M10 9.500v4M8 11.500h4",
        ouvrir: "M3 6.200A1.700 1.700 0 0 1 4.700 4.500h3.100l1.700 1.900h5.800A1.700 1.700 0 0 1 17 8.100v5.900a1.700 1.700 0 0 1-1.700 1.700H4.700A1.700 1.700 0 0 1 3 14z",
        enregistrer: "M4.500 3.500h8.800L16.500 6.700v8.800a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1v-11a1 1 0 0 1 1-1zM6.800 3.500v3.800h5.400V3.500M6.500 16.500v-5h7v5",
        chercher: "M8.800 3.600a5.200 5.200 0 1 0 0 10.400a5.200 5.200 0 1 0 0-10.400zM12.600 12.600l3.800 3.800",
        plus: "M5 10h.1M10 10h.1M15 10h.1",
        fermer: "M6 6l8 8M14 6l-8 8",
        ajouter: "M10 4.500v11M4.500 10h11",
        imprimer: "M6 7.500V3.500h8v4M6 13.500H4.500a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1h11a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H14M6 11.500h8v5H6z",
        moins: "M5 10h10",
        haut: "M6 12l4-4 4 4",
        bas: "M6 8l4 4 4-4",
        casse: "M3.500 14.500L7 5.500l3.500 9M4.700 11.500h4.600M13 11.200a2.300 2.300 0 1 0 4.600 0a2.300 2.300 0 1 0-4.600 0zM17.600 8.900v5.600",
        coche: "M5 10.500l3.200 3.200L15 7"
    })

    // ---- gestes
    function enregistrer() { backend.enregistrer(win.doc, zone.text, false) }
    function enregistrerSous() { backend.enregistrerSous(win.doc, zone.text) }
    function zoom(pas) { backend.regler("taille", pas === 0 ? 14 : win.r.taille + pas) }
    function dater() { zone.insert(zone.cursorPosition, backend.horodatage()) }
    function situer() {
        var avant = zone.getText(0, zone.cursorPosition)
        var n = 1, i = avant.indexOf("\n")
        while (i >= 0) { n++; i = avant.indexOf("\n", i + 1) }
        ligne = n
        colonne = avant.length - avant.lastIndexOf("\n")
    }
    function nombre(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ") }

    // ---- rechercher et remplacer
    property bool cherche: false           // la barre de recherche est ouverte
    property bool remplace: false          // … avec la ligne « Remplacer par »
    property bool casse: false             // majuscules et minuscules distinguées
    property var trouves: []               // où le texte cherché se trouve
    property int rang: -1                  // celui qui est sélectionné
    function ouvrirRecherche(avecRemplacer) {
        if (zone.selectedText !== "" && zone.selectedText.indexOf("\n") < 0 && zone.selectedText.length < 200)
            champCherche.text = zone.selectedText
        cherche = true
        if (avecRemplacer) remplace = true
        champCherche.forceActiveFocus()
        champCherche.selectAll()
        recompter()
    }
    function fermerRecherche() { cherche = false; remplace = false; zone.forceActiveFocus() }
    function positions(aiguille) {
        var liste = []
        if (aiguille === "") return liste
        var t = casse ? zone.text : zone.text.toLowerCase()
        var m = casse ? aiguille : aiguille.toLowerCase()
        var i = t.indexOf(m)
        while (i >= 0) { liste.push(i); i = t.indexOf(m, i + m.length) }
        return liste
    }
    function recompter() {
        trouves = positions(champCherche.text)
        rang = zone.selectionEnd - zone.selectionStart === champCherche.text.length ? trouves.indexOf(zone.selectionStart) : -1
    }
    // sens : 1 le suivant, -1 le précédent, 0 le premier à partir de la sélection (pendant la frappe)
    function aller(sens) {
        var n = trouves.length
        if (n === 0) return
        var k = -1, j
        if (sens < 0) {
            for (j = n - 1; j >= 0; j--) if (trouves[j] < zone.selectionStart) { k = j; break }
            if (k < 0) k = n - 1
        } else {
            var depuis = sens === 0 ? zone.selectionStart : zone.selectionEnd
            if (sens > 0 && rang >= 0 && trouves[rang] === zone.selectionStart) depuis = zone.selectionStart + 1
            for (j = 0; j < n; j++) if (trouves[j] >= depuis) { k = j; break }
            if (k < 0) k = 0
        }
        rang = k
        zone.select(trouves[k], trouves[k] + champCherche.text.length)
    }
    function remplacerUn() {
        if (trouves.length === 0) return
        if (rang < 0 || trouves[rang] !== zone.selectionStart) { aller(0); return }
        var debut = zone.selectionStart
        zone.remove(debut, zone.selectionEnd)
        zone.insert(debut, champRemplace.text)
        zone.cursorPosition = debut + champRemplace.text.length
        recompter()
        aller(0)
    }
    function remplacerTout() {
        var liste = positions(champCherche.text), n = champCherche.text.length
        if (liste.length === 0) return
        var t = zone.text, morceaux = [], d = 0
        for (var i = 0; i < liste.length; i++) { morceaux.push(t.substring(d, liste[i])); d = liste[i] + n }
        morceaux.push(t.substring(d))
        zone.remove(0, zone.length)
        zone.insert(0, morceaux.join(champRemplace.text))
        zone.cursorPosition = 0
        recompter()
        backend.dire(liste.length === 1 ? "1 remplacement." : nombre(liste.length) + " remplacements.")
    }

    Connections {
        target: backend
        function onNouveau(no) {
            docs.append({ doc: no, modifie: false })
            if (win.courant === docs.count - 1) win.actualiser(); else win.courant = docs.count - 1
        }
        function onCharge(no, texte) {
            var z = win.zoneDe(no)
            if (!z) return
            z.text = texte
            z.textDocument.modified = false
            z.cursorPosition = 0
            if (z === win.zone) { win.situer(); if (win.cherche) win.recompter() }
        }
        function onMontre(no) { var i = win.rangDe(no); if (i >= 0) win.courant = i }
        function onEnregistre(no) {
            var z = win.zoneDe(no)
            if (z) z.textDocument.modified = false
            var suite = win.apres
            win.apres = ""
            if (suite === "fermer") win.retirer(win.rangDe(no))
            else if (suite === "quitter") win.close()
        }
        function onAbandon(no) { win.apres = ""; win.quitte = false }
        function onChangeDehors(no) { var i = win.rangDe(no); if (i >= 0) { win.courant = i; dehors.open() } }
        function onLever() { win.showNormal(); win.raise(); win.requestActivate() }
        function onImprime() { boiteImprimer.close() }
    }
    Component.onCompleted: backend.demarrer()
    onClosing: (close) => {
        if (!win.sur) {
            for (var i = 0; i < docs.count; i++) {
                var j = (win.courant + i) % docs.count          // celui qu'on regarde d'abord
                if (win.aGarder(j)) {
                    close.accepted = false
                    win.courant = j
                    win.quitte = true
                    question.open()
                    return
                }
            }
        }
        if (win.visibility === Window.Windowed) backend.fermeture(win.width, win.height)
    }

    readonly property bool libre: !question.visible && !dehors.visible && !boiteImprimer.visible
    Shortcut { sequences: ["Ctrl+N", "Ctrl+T"]; enabled: win.libre; onActivated: backend.creer() }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: backend.nouvelleFenetre() }
    Shortcut { sequence: "Ctrl+O"; enabled: win.libre; onActivated: backend.ouvrirChoisi(win.vierge) }
    Shortcut { sequence: "Ctrl+S"; enabled: win.libre; onActivated: win.enregistrer() }
    Shortcut { sequence: "Ctrl+Shift+S"; enabled: win.libre; onActivated: win.enregistrerSous() }
    Shortcut { sequence: "Ctrl+P"; enabled: win.libre; onActivated: boiteImprimer.open() }
    Shortcut { sequence: "Ctrl+W"; enabled: win.libre; onActivated: win.fermerOnglet(win.courant) }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; enabled: win.libre; onActivated: win.voisin(1) }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+PgUp"]; enabled: win.libre; onActivated: win.voisin(-1) }
    Shortcut { sequence: "Ctrl+F"; onActivated: win.ouvrirRecherche(false) }
    Shortcut { sequence: "Ctrl+H"; onActivated: win.ouvrirRecherche(true) }
    Shortcut { sequence: "F3"; onActivated: { if (!win.cherche) win.ouvrirRecherche(false); else win.aller(1) } }
    Shortcut { sequence: "Shift+F3"; onActivated: win.aller(-1) }
    Shortcut { sequence: "F5"; onActivated: win.dater() }
    Shortcut { sequence: "Ctrl+Y"; onActivated: zone.redo() }
    Shortcut { sequences: ["Ctrl++", "Ctrl+="]; onActivated: win.zoom(1) }
    Shortcut { sequence: "Ctrl+-"; onActivated: win.zoom(-1) }
    Shortcut { sequence: "Ctrl+0"; onActivated: win.zoom(0) }
    Shortcut { sequence: "Escape"; enabled: win.cherche && !question.visible && !dehors.visible; onActivated: win.fermerRecherche() }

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
    // bouton à pictogramme : son nom apparaît au survol
    component Outil: Item {
        id: outil
        property string trace: ""
        property string nom: ""
        property bool actif: false
        property real taille: 20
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
        Glyph { anchors.centerIn: parent; taille: outil.taille; d: outil.trace; tint: outil.actif ? Theme.accentInk : win.ink }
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
    // champ de la barre de recherche
    component Champ: Rectangle {
        id: champ
        property alias text: saisie.text
        property alias saisie: saisie
        property string invite: ""
        property string note: ""           // à droite dans le champ : « 3 sur 12 »
        property bool rate: false          // rien de trouvé
        signal valide()
        signal retour()
        implicitWidth: 280; implicitHeight: 32
        radius: Theme.rayonBouton
        color: win.veil(saisie.activeFocus ? 0.09 : 0.05)
        border.width: 1
        border.color: saisie.activeFocus ? Theme.accentInk : win.veil(0.07)
        function forceActiveFocus() { saisie.forceActiveFocus() }
        function selectAll() { saisie.selectAll() }
        TextField {
            id: saisie
            anchors.fill: parent
            leftPadding: 10
            rightPadding: noteChamp.implicitWidth + 18
            font.family: "Inter"; font.pixelSize: 13
            color: win.ink
            placeholderText: champ.invite
            placeholderTextColor: win.inkFaint
            selectionColor: Theme.accent
            selectedTextColor: Theme.surAccent
            background: null
            Keys.onReturnPressed: (e) => { if (e.modifiers & Qt.ShiftModifier) champ.retour(); else champ.valide() }
            Keys.onEnterPressed: champ.valide()
        }
        Label { id: noteChamp; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                text: champ.note; font.pixelSize: 11; color: champ.rate ? Theme.red : win.inkFaint }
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
    // menu en liste : { t: texte, a: action, r: raccourci, coche: bool, ok: bool } ; { trait: true } sépare
    component Menu_: Popup {
        id: m
        property var actions: []
        signal choisi(string action)
        readonly property real rayon: 12
        width: 268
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
                        Label { x: 30; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.t || "" }
                        Label { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.r || ""; color: win.inkFaint; font.pixelSize: 11 }
                        MouseArea { id: zoneMenu; anchors.fill: parent; hoverEnabled: true; onClicked: if (ligneMenu.possible) { m.close(); m.choisi(ligneMenu.modelData.a) } }
                    }
                }
            }
        }
    }

    // liste déroulante : options { t: texte, v: valeur }
    component Choix: Item {
        id: choix
        property var options: []
        property string valeur: ""
        signal change(string v)
        implicitWidth: 230; implicitHeight: 32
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
            actions: choix.options.map(function(o) { return { t: o.t, a: o.v, coche: o.v === choix.valeur } })
            onChoisi: (a) => choix.change(a)
        }
    }
    component Coche: Item {
        id: coche
        property bool cochee: false
        signal bascule()
        implicitWidth: 26; implicitHeight: 26
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox
        Accessible.checked: cochee
        Keys.onSpacePressed: bascule()
        Keys.onReturnPressed: bascule()
        Rectangle {
            width: 18; height: 18; radius: 6
            anchors.centerIn: parent
            color: coche.cochee ? Theme.accent : "transparent"
            border.width: 1
            border.color: coche.activeFocus ? Theme.accentInk : coche.cochee ? Theme.accent : win.veil(0.3)
            Glyph { anchors.centerIn: parent; taille: 14; d: win.traces.coche; tint: Theme.surAccent; visible: coche.cochee }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: coche.bascule() }
    }

    function faire(a) {
        if (a === "nouveau") backend.creer()
        else if (a === "fenetre") backend.nouvelleFenetre()
        else if (a === "imprimer") boiteImprimer.open()
        else if (a === "ouvrir") backend.ouvrirChoisi(win.vierge)
        else if (a === "enregistrer") win.enregistrer()
        else if (a === "sous") win.enregistrerSous()
        else if (a === "chercher") win.ouvrirRecherche(false)
        else if (a === "remplacer") win.ouvrirRecherche(true)
        else if (a === "date") win.dater()
        else if (a === "retour") backend.regler("retour", !win.r.retour)
        else if (a === "fixe") backend.regler("fixe", !win.r.fixe)
        else if (a === "grand") win.zoom(1)
        else if (a === "petit") win.zoom(-1)
        else if (a === "origine") win.zoom(0)
        else if (a === "annuler") zone.undo()
        else if (a === "retablir") zone.redo()
        else if (a === "couper") zone.cut()
        else if (a === "copier") zone.copy()
        else if (a === "coller") zone.paste()
        else if (a === "tout") zone.selectAll()
    }

    // clic droit dans le texte
    Menu_ {
        id: menuTexte
        width: 240
        function ouvrir(x, y) {
            menuTexte.x = Math.max(8, Math.min(x, win.width - width - 8))
            menuTexte.y = Math.max(8, Math.min(y, win.height - height - 8))
            open()
        }
        actions: [{ t: "Annuler", a: "annuler", r: "Ctrl+Z", ok: zone.canUndo }, { t: "Rétablir", a: "retablir", r: "Ctrl+Y", ok: zone.canRedo }, { trait: true },
                  { t: "Couper", a: "couper", r: "Ctrl+X", ok: zone.selectedText !== "" }, { t: "Copier", a: "copier", r: "Ctrl+C", ok: zone.selectedText !== "" },
                  { t: "Coller", a: "coller", r: "Ctrl+V", ok: zone.canPaste }, { trait: true },
                  { t: "Tout sélectionner", a: "tout", r: "Ctrl+A" }]
        onChoisi: (a) => { win.faire(a); zone.forceActiveFocus() }
    }

    // fermer un texte changé : on le demande, rien n'est perdu sans l'avoir dit
    Popup {
        id: question
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        padding: 22
        closePolicy: Popup.NoAutoClose
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onOpened: boutonEnregistrer.forceActiveFocus()
        Shortcut { sequence: "Escape"; enabled: question.visible; onActivated: { win.quitte = false; question.close() } }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Enregistrer les changements ?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "« " + backend.nom + " » a été modifié. Sans enregistrement, ces changements seront perdus."
                    color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { objectName: "questionAnnuler"; texte: "Annuler"; onActive: { win.quitte = false; question.close() } }
                Bouton { objectName: "questionPerdre"; texte: "Ne pas enregistrer"; alerte: true
                         onActive: {
                             question.close()
                             win.zone.textDocument.modified = false         // ce texte est abandonné
                             if (win.quitte) win.close(); else win.retirer(win.courant)
                         } }
                Bouton { id: boutonEnregistrer; objectName: "questionEnregistrer"; texte: "Enregistrer"; principal: true
                         onActive: { question.close(); win.apres = win.quitte ? "quitter" : "fermer"; win.enregistrer() } }
            }
        }
    }
    // le fichier a changé sur le disque depuis qu'on l'a ouvert : on n'écrase pas sans le dire
    Popup {
        id: dehors
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 460
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onClosed: if (!dehors.suite) { win.apres = ""; win.quitte = false }
        property bool suite: false
        onAboutToShow: suite = false
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Ce fichier a changé sur le disque"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "Un autre programme a modifié « " + backend.nom + " » depuis son ouverture. L'enregistrer ici remplacera ce qu'il a écrit."
                    color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: dehors.close() }
                Bouton { texte: "Enregistrer sous…"; onActive: { dehors.suite = true; dehors.close(); win.enregistrerSous() } }
                Bouton { objectName: "dehorsRemplacer"; texte: "Remplacer"; alerte: true; onActive: { dehors.suite = true; dehors.close(); backend.enregistrer(win.doc, zone.text, true) } }
            }
        }
    }

    // imprimer : par le système d'impression, ou dans un PDF
    Popup {
        id: boiteImprimer
        objectName: "boiteImprimer"
        property string imprimante: ""
        property int copies: 1
        property bool rectoVerso: false
        readonly property var choisie: {
            var l = backend.imprimantes
            for (var i = 0; i < l.length; i++) if (l[i].id === imprimante) return l[i]
            return null
        }
        readonly property bool aucune: backend.impression !== "cherche" && backend.imprimantes.length === 0
        readonly property bool envoi: backend.impression === "envoi"
        function retenir() { if (choisie === null && backend.imprimantes.length > 0) imprimante = backend.imprimantes[0].id }
        function valider() {
            if (!envoi && choisie !== null && backend.pagesValides(champPages.text))
                backend.imprimer(win.doc, zone.text, imprimante, copies, champPages.text, rectoVerso && choisie.rectoVerso === true)
        }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 470
        padding: 22
        closePolicy: Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        onAboutToShow: { copies = 1; champPages.text = ""; backend.dire(""); backend.chercherImprimantes() }
        onClosed: zone.forceActiveFocus()
        Connections { target: backend; function onImpressionChanged() { if (boiteImprimer.visible) boiteImprimer.retenir() } }
        contentItem: ColumnLayout {
            spacing: 10
            Label { text: "Imprimer « " + backend.nom + " »"; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideMiddle }
            Label { objectName: "imprimerEtat"; visible: backend.impression === "cherche" || boiteImprimer.aucune; color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true
                    text: backend.impression === "cherche" ? "Recherche des imprimantes…"
                          : backend.sansImpression ? "Le système d'impression n'est pas installé ici. Le texte peut être enregistré en PDF."
                          : "Aucune imprimante n'est installée. Ajoutez-en une dans les Paramètres, ou enregistrez le texte en PDF." }
            Label {
                visible: boiteImprimer.aucune && !backend.sansImpression
                text: "Ouvrir Paramètres › Imprimantes"
                color: lienImprimantes.containsMouse ? Theme.accentInk : win.inkSoft
                MouseArea { id: lienImprimantes; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { boiteImprimer.close(); backend.ouvrirImprimantes() } }
            }
            RowLayout {
                visible: backend.imprimantes.length > 0
                Layout.fillWidth: true
                Label { text: "Imprimante"; Layout.fillWidth: true }
                Label { objectName: "imprimanteSeule"; visible: backend.imprimantes.length === 1; text: boiteImprimer.choisie ? boiteImprimer.choisie.nom : ""; color: win.inkSoft
                        Layout.maximumWidth: 260 }
                Choix { objectName: "choixImprimante"; visible: backend.imprimantes.length > 1; valeur: boiteImprimer.imprimante
                        options: backend.imprimantes.map(function(i) { return { t: i.nom, v: i.id } }); onChange: (v) => boiteImprimer.imprimante = v }
            }
            RowLayout {
                visible: backend.imprimantes.length > 0
                Layout.fillWidth: true
                spacing: 4
                Label { text: "Copies"; Layout.fillWidth: true }
                Outil { implicitWidth: 30; implicitHeight: 30; taille: 16; trace: win.traces.moins; nom: "Une de moins"; enabled: boiteImprimer.copies > 1; onActive: boiteImprimer.copies-- }
                Label { objectName: "copies"; text: boiteImprimer.copies; horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 28; font.pixelSize: 14 }
                Outil { implicitWidth: 30; implicitHeight: 30; taille: 16; trace: win.traces.ajouter; nom: "Une de plus"; enabled: boiteImprimer.copies < 99; onActive: boiteImprimer.copies++ }
            }
            RowLayout {
                visible: backend.imprimantes.length > 0
                Layout.fillWidth: true
                Label { text: "Pages"; Layout.fillWidth: true }
                Champ { id: champPages; objectName: "champPages"; implicitWidth: 230; invite: "Toutes (ou 1-3, 5)"; rate: !backend.pagesValides(text)
                        note: rate ? "1-3, 5" : ""; onValide: boiteImprimer.valider() }
            }
            RowLayout {
                visible: boiteImprimer.choisie !== null && boiteImprimer.choisie.rectoVerso === true
                Layout.fillWidth: true
                Label { text: "Recto verso"; Layout.fillWidth: true }
                Coche { objectName: "cocheRectoVerso"; cochee: boiteImprimer.rectoVerso; onBascule: boiteImprimer.rectoVerso = !boiteImprimer.rectoVerso }
            }
            Label { text: "Format A4, le nom du texte en haut de page, le numéro en bas."; color: win.inkFaint; font.pixelSize: 11; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Label { objectName: "imprimerAvis"; text: backend.alerte ? backend.avis : ""; color: Theme.red; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
            RowLayout {
                Layout.topMargin: 8
                Layout.fillWidth: true
                spacing: 10
                Bouton { objectName: "boutonPdf"; texte: "Enregistrer en PDF…"; enabled: !boiteImprimer.envoi; onActive: backend.enPdf(win.doc, zone.text) }
                Item { Layout.fillWidth: true }
                Bouton { texte: "Annuler"; onActive: boiteImprimer.close() }
                Bouton { objectName: "boutonImprimer"; visible: backend.imprimantes.length > 0; principal: true; texte: boiteImprimer.envoi ? "Envoi…" : "Imprimer"
                         enabled: !boiteImprimer.envoi && boiteImprimer.choisie !== null && !champPages.rate; onActive: boiteImprimer.valider() }
            }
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
            Label { text: "Bloc-notes"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.inkSoft; Layout.leftMargin: 2; Layout.rightMargin: 12 }
            // les onglets : une capsule de verre, et la pilule d'accent qui glisse sous l'onglet ouvert
            Item {
                id: placeOnglets
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                readonly property real large: Math.max(92, Math.min(184, (width - 46) / Math.max(1, docs.count)))
                Rectangle { width: bande.width + 6; height: 34; radius: 17; color: win.veil(0.04); border.width: 1; border.color: win.veil(0.07) }
                ListView {
                    id: bande
                    objectName: "onglets"
                    x: 3; y: 3
                    width: Math.min(placeOnglets.width - 46, contentWidth)
                    height: 28
                    orientation: ListView.Horizontal
                    model: docs
                    clip: true
                    currentIndex: win.courant
                    boundsBehavior: Flickable.StopAtBounds
                    interactive: contentWidth > width
                    highlightMoveDuration: Theme.duree
                    highlightMoveVelocity: -1
                    highlightResizeDuration: 0
                    highlight: Rectangle {
                        radius: Theme.rayonDedans(17, 3)
                        color: Theme.teinte(Theme.accent, Theme.dark ? 0.17 : 0.14)
                        border.width: 1
                        border.color: Theme.teinte(Theme.accent, Theme.dark ? 0.45 : 0.4)
                        Lisere { halo: false; force: 0.6; teinte: Theme.accent }
                    }
                    delegate: Item {
                        id: onglet
                        required property int index
                        required property int doc
                        required property bool modifie
                        readonly property bool choisi: index === win.courant
                        readonly property string nom: backend.noms[doc] || "Sans titre"
                        objectName: "onglet"
                        width: placeOnglets.large
                        height: 28
                        HoverHandler { id: survolOnglet }
                        // texte changé depuis le dernier enregistrement
                        Rectangle { objectName: "pointModifie"; visible: onglet.modifie; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 6; height: 6; radius: 3; color: Theme.accent }
                        Label { x: onglet.modifie ? 23 : 13; width: parent.width - x - (fermeOnglet.visible ? 28 : 10); anchors.verticalCenter: parent.verticalCenter
                                text: onglet.nom; color: onglet.choisi ? win.ink : win.inkSoft; font.weight: Font.Medium }
                        MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                                    onClicked: (m) => { if (m.button === Qt.MiddleButton) win.fermerOnglet(onglet.index); else win.courant = onglet.index } }
                        Outil { id: fermeOnglet; objectName: "fermeOnglet"; visible: survolOnglet.hovered || onglet.choisi
                                anchors.right: parent.right; anchors.rightMargin: 3; anchors.verticalCenter: parent.verticalCenter
                                implicitWidth: 22; implicitHeight: 22; taille: 14; trace: win.traces.fermer; nom: "Fermer l'onglet (Ctrl+W)"; onActive: win.fermerOnglet(onglet.index) }
                    }
                }
                Outil { objectName: "outilOnglet"; x: bande.width + 12; trace: win.traces.ajouter; nom: "Nouvel onglet (Ctrl+N)"; onActive: backend.creer() }
            }
            Outil { trace: win.traces.ouvrir; nom: "Ouvrir (Ctrl+O)"; onActive: win.faire("ouvrir") }
            Outil { objectName: "outilEnregistrer"; trace: win.traces.enregistrer; nom: "Enregistrer (Ctrl+S)"; enabled: win.modifie || backend.chemin === ""; onActive: win.faire("enregistrer") }
            Outil { trace: win.traces.chercher; nom: "Rechercher (Ctrl+F)"; actif: win.cherche; onActive: win.cherche ? win.fermerRecherche() : win.ouvrirRecherche(false) }
            Outil {
                id: outilPlus
                trace: win.traces.plus; nom: menuPlus.visible ? "" : "Autres commandes"; actif: menuPlus.visible
                onActive: menuPlus.visible ? menuPlus.close() : menuPlus.open()
                Menu_ {
                    id: menuPlus
                    objectName: "menuPlus"
                    x: outilPlus.width - width
                    y: outilPlus.height + 6
                    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                    actions: [{ t: "Enregistrer sous…", a: "sous", r: "Ctrl+Maj+S" }, { t: "Imprimer…", a: "imprimer", r: "Ctrl+P" },
                              { t: "Nouvelle fenêtre", a: "fenetre", r: "Ctrl+Maj+N" }, { trait: true },
                              { t: "Remplacer", a: "remplacer", r: "Ctrl+H" }, { t: "Insérer la date et l'heure", a: "date", r: "F5" }, { trait: true },
                              { t: "Retour à la ligne", a: "retour", coche: win.r.retour }, { t: "Police à largeur fixe", a: "fixe", coche: win.r.fixe }, { trait: true },
                              { t: "Texte plus grand", a: "grand", r: "Ctrl++", ok: win.r.taille < 40 }, { t: "Texte plus petit", a: "petit", r: "Ctrl+-", ok: win.r.taille > 9 },
                              { t: "Taille d'origine", a: "origine", r: "Ctrl+0", ok: win.r.taille !== 14 }]
                    onChoisi: (a) => { win.faire(a); if (a !== "remplacer" && a !== "imprimer") zone.forceActiveFocus() }
                }
            }
            Rectangle { Layout.leftMargin: 4; implicitWidth: 1; implicitHeight: 18; color: win.veil(0.1) }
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

        // ------------------------------------------------------------ rechercher et remplacer
        Item {
            id: barreCherche
            objectName: "barreCherche"
            anchors.top: horizon.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            height: win.cherche ? (win.remplace ? 88 : 48) : 0
            clip: true
            visible: height > 0
            Behavior on height { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
            Column {
                x: 20
                y: 8
                width: parent.width - 34
                spacing: 8
                RowLayout {
                    width: parent.width
                    spacing: 6
                    Champ {
                        id: champCherche
                        objectName: "champCherche"
                        invite: "Rechercher"
                        note: text === "" ? "" : win.trouves.length === 0 ? "Introuvable" : win.rang >= 0 ? (win.rang + 1) + " sur " + win.nombre(win.trouves.length) : win.nombre(win.trouves.length)
                        rate: text !== "" && win.trouves.length === 0
                        onTextChanged: { win.recompter(); win.aller(0) }
                        onValide: win.aller(1)
                        onRetour: win.aller(-1)
                    }
                    Outil { trace: win.traces.haut; nom: "Précédent (Maj+F3)"; enabled: win.trouves.length > 0; onActive: win.aller(-1) }
                    Outil { trace: win.traces.bas; nom: "Suivant (F3)"; enabled: win.trouves.length > 0; onActive: win.aller(1) }
                    Outil { objectName: "outilCasse"; trace: win.traces.casse; nom: "Respecter les majuscules"; actif: win.casse; onActive: { win.casse = !win.casse; win.recompter(); win.aller(0) } }
                    Label {
                        objectName: "lienRemplacer"
                        text: win.remplace ? "Masquer « Remplacer »" : "Remplacer…"
                        color: lienZone.containsMouse ? Theme.accentInk : win.inkSoft
                        Layout.leftMargin: 8
                        MouseArea { id: lienZone; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: { win.remplace = !win.remplace; if (win.remplace) champRemplace.forceActiveFocus() } }
                    }
                    Item { Layout.fillWidth: true }
                    Outil { trace: win.traces.fermer; nom: "Fermer la recherche (Échap)"; onActive: win.fermerRecherche() }
                }
                RowLayout {
                    width: parent.width
                    spacing: 8
                    visible: win.remplace
                    Champ { id: champRemplace; objectName: "champRemplace"; invite: "Remplacer par"; onValide: win.remplacerUn() }
                    Bouton { objectName: "boutonRemplacer"; texte: "Remplacer"; enabled: win.trouves.length > 0; onActive: win.remplacerUn() }
                    Bouton { objectName: "boutonToutRemplacer"; texte: "Tout remplacer"; enabled: win.trouves.length > 0; onActive: win.remplacerTout() }
                    Item { Layout.fillWidth: true }
                }
            }
            Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: win.veil(0.06) }
        }

        // ------------------------------------------------------------ le texte (un éditeur par onglet)
        Item {
            id: pile
            anchors.top: barreCherche.bottom
            anchors.bottom: etat.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.topMargin: 2
            Repeater {
                id: editeurs
                model: docs
                delegate: Flickable {
                    id: defile
                    required property int index
                    required property int doc
                    property alias zone: texte
                    anchors.fill: parent
                    visible: index === win.courant
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    Molette { acceptedModifiers: Qt.NoModifier }
                    // Ctrl + molette : la taille du texte
                    WheelHandler {
                        target: null
                        acceptedModifiers: Qt.ControlModifier
                        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                        onWheel: (e) => { if (e.angleDelta.y !== 0) win.zoom(e.angleDelta.y > 0 ? 1 : -1) }
                    }
                    ScrollBar.vertical: Ascenseur {}
                    ScrollBar.horizontal: Ascenseur {}
                    TextArea.flickable: TextArea {
                        id: texte
                        objectName: "zone"
                        textFormat: TextEdit.PlainText
                        wrapMode: win.r.retour ? TextEdit.Wrap : TextEdit.NoWrap
                        font.family: win.r.fixe ? backend.policeFixe : "Inter"
                        font.pixelSize: win.r.taille
                        color: win.ink
                        selectionColor: Theme.accent
                        selectedTextColor: Theme.surAccent
                        leftPadding: 22; rightPadding: 22; topPadding: 12; bottomPadding: 16
                        tabStopDistance: Math.max(8, mesure.advanceWidth(" ") * 4)
                        selectByMouse: true
                        persistentSelection: true      // la sélection reste visible pendant qu'on tape dans la recherche
                        background: null
                        ContextMenu.menu: null         // le clic droit ouvre notre menu, pas celui du style
                        onCursorPositionChanged: if (defile.visible) situation.restart()
                        onTextChanged: if (defile.visible) { situation.restart(); if (win.cherche) recompte.restart() }
                        MouseArea {
                            anchors.fill: parent
                            acceptedButtons: Qt.RightButton
                            cursorShape: Qt.IBeamCursor
                            onClicked: (m) => { var p = mapToItem(win.contentItem, m.x, m.y); menuTexte.ouvrir(p.x, p.y) }
                        }
                    }
                    // le point de l'onglet : texte changé depuis le dernier enregistrement
                    Connections {
                        target: texte.textDocument
                        function onModifiedChanged() { if (defile.index >= 0 && defile.index < docs.count) docs.setProperty(defile.index, "modifie", texte.textDocument.modified) }
                    }
                }
            }
        }
        FontMetrics { id: mesure; font.family: win.r.fixe ? backend.policeFixe : "Inter"; font.pixelSize: win.r.taille }
        Timer { id: situation; interval: 60; onTriggered: win.situer() }
        Timer { id: recompte; interval: 200; onTriggered: win.recompter() }
        // un fichier déposé sur la fenêtre s'ouvre : dans l'onglet s'il est vierge, sinon dans un autre
        DropArea {
            anchors.fill: pile
            keys: ["text/uri-list"]
            onDropped: (d) => {
                if (!d.hasUrls) return
                for (var i = 0; i < Math.min(10, d.urls.length); i++) backend.ouvrir(d.urls[i], win.vierge)
                d.accept()
            }
        }

        // ------------------------------------------------------------ ligne d'état
        Item {
            id: etat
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
                Label {
                    objectName: "avis"
                    Layout.fillWidth: true
                    text: backend.avis !== "" ? backend.avis : backend.dossier
                    color: backend.avis === "" ? win.inkFaint : backend.alerte ? Theme.red : win.inkSoft
                    font.pixelSize: 12
                    elide: backend.avis !== "" ? Text.ElideRight : Text.ElideMiddle
                }
                Label { objectName: "position"; text: "Ligne " + win.nombre(win.ligne) + ", colonne " + win.nombre(win.colonne); color: win.inkFaint; font.pixelSize: 12 }
                Label { text: zone.length === 1 ? "1 caractère" : win.nombre(zone.length) + " caractères"; color: win.inkFaint; font.pixelSize: 12; visible: win.width > 620 }
                Label { objectName: "codage"; text: backend.codage; color: win.inkFaint; font.pixelSize: 12; visible: win.width > 720 }
                Label { objectName: "fins"; text: backend.fins; color: win.inkFaint; font.pixelSize: 12; visible: win.width > 720 }
            }
        }
    }
    Bords {}
}
