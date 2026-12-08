// Fichiers : l'explorateur d'AetherOS.
// Reçoit l'objet `backend` (voir aetheros_fichiers.py).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Window
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: c.actif ? c.titre : backend.titre + " – Fichiers"
    width: c.actif ? 980 : 1120
    height: c.actif ? 640 : 720
    minimumWidth: 720
    minimumHeight: 460
    color: dark ? "#05060a" : "#e9edf3"

    readonly property bool dark: backend.dark
    Binding { target: Theme; property: "dark"; value: backend.dark }
    readonly property color ink: dark ? "#f5f5f7" : "#1d1d1f"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#62636a"
    readonly property color inkFaint: dark ? "#6e6e73" : "#93949b"
    readonly property color glassEdge: dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.85)
    readonly property color popup: dark ? "#0e1015" : "#ffffff"
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }

    readonly property var e: backend.etat
    // fenêtre « choisir un fichier » ouverte pour une autre application (navigateur, messagerie…)
    readonly property var c: backend.choix
    function valider(remplacer) { backend.valider(c.mode === "enregistrer" ? nomFichier.text : "", remplacer === true) }
    readonly property bool cepc: backend.lieu === "cepc"
    readonly property bool corbeille: backend.lieu === "corbeille"
    readonly property bool archive: backend.lieu.indexOf("archive:") === 0     // une archive ouverte comme un dossier
    readonly property bool ordinaire: !cepc && !corbeille && !archive            // un vrai dossier du disque
    readonly property bool occupe: backend.travail.texte !== ""
    property int renomme: -1               // rang de l'entrée dont le nom est en saisie
    property int courant: -1               // entrée où se trouve le clavier
    property string lieuVu: backend.lieu    // le dossier pour lequel la fenêtre est réglée (voir onLieuChanged)

    // ---- tracés des pictogrammes (grille de 20)
    readonly property var traces: ({
        dossier: "M3 6.200A1.700 1.700 0 0 1 4.700 4.500h3.100l1.700 1.900h5.800A1.700 1.700 0 0 1 17 8.100v5.900a1.700 1.700 0 0 1-1.700 1.700H4.700A1.700 1.700 0 0 1 3 14z",
        fichier: "M5.500 3h6l3.500 3.500V16a1 1 0 0 1-1 1h-8.500a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11.500 3v3.500H15",
        document: "M5.500 3h6l3.500 3.500V16a1 1 0 0 1-1 1h-8.500a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM11.500 3v3.500H15M7.500 10h5M7.500 12.500h5M7.500 7.500h2",
        image: "M4.500 4h11A1.500 1.500 0 0 1 17 5.500v9a1.500 1.500 0 0 1-1.500 1.500h-11A1.500 1.500 0 0 1 3 14.500v-9A1.500 1.500 0 0 1 4.500 4zM3.500 13.500l3.500-3.500 3 3 2.500-2.500 4 4M12.800 7.100a.9.9 0 1 0 0 1.800.9.9 0 0 0 0-1.800z",
        video: "M4.500 4.500h11A1.500 1.500 0 0 1 17 6v8a1.500 1.500 0 0 1-1.500 1.500h-11A1.500 1.500 0 0 1 3 14V6a1.500 1.500 0 0 1 1.500-1.500zM8.500 7.500v5l4.200-2.500z",
        audio: "M8 14.500V5l7-1.500v9.500M8 14.500a2 2 0 1 1-4 0 2 2 0 0 1 4 0zM15 13a2 2 0 1 1-4 0 2 2 0 0 1 4 0z",
        archive: "M4.500 4h11A1.500 1.500 0 0 1 17 5.500v9a1.500 1.500 0 0 1-1.500 1.500h-11A1.500 1.500 0 0 1 3 14.500v-9A1.500 1.500 0 0 1 4.500 4zM10 4v2M10 7.500v1.500M10 10.500v2",
        programme: "M4.500 4h11A1.500 1.500 0 0 1 17 5.500v9a1.500 1.500 0 0 1-1.500 1.500h-11A1.500 1.500 0 0 1 3 14.500v-9A1.500 1.500 0 0 1 4.500 4zM3 7.500h14M6.500 10.500l2 1.500-2 1.500M10.500 13.500h3",
        accueil: "M3.500 9.200L10 3.600l6.500 5.600M5.200 8v7.600a.8.8 0 0 0 .8.8h8a.8.8 0 0 0 .8-.8V8M8.300 16.400v-4.200h3.400v4.200",
        ejecter: "M5.200 11.200L10 5l4.800 6.200zM5.200 14.600h9.600",
        disque: "M4.600 4h10.800a1.600 1.600 0 0 1 1.600 1.600v8.800a1.600 1.600 0 0 1-1.600 1.600H4.600A1.600 1.600 0 0 1 3 14.400V5.600A1.600 1.600 0 0 1 4.600 4zM3 11.500h14M13.800 13.800h.1",
        cepc: "M4.500 4.500h11A1.500 1.500 0 0 1 17 6v6.500a1.500 1.500 0 0 1-1.500 1.500h-11A1.500 1.500 0 0 1 3 12.500V6a1.500 1.500 0 0 1 1.500-1.500zM7.500 16.500h5M10 14v2.500",
        corbeille: "M4.500 6h11M8 6V4.200h4V6M5.800 6l.7 9.600a1 1 0 0 0 1 .9h5a1 1 0 0 0 1-.9l.7-9.600M8.500 9v4.500M11.500 9v4.500",
        retour: "M11.500 5.500L7 10l4.500 4.500",
        suivant: "M8.500 5.500L13 10l-4.500 4.500",
        parent: "M10 15V5.500M6 9.500l4-4 4 4",
        nouveau: "M3 6.200A1.700 1.700 0 0 1 4.700 4.500h3.100l1.700 1.900h5.800A1.700 1.700 0 0 1 17 8.100v5.900a1.700 1.700 0 0 1-1.700 1.700H4.700A1.700 1.700 0 0 1 3 14zM10 9v4M8 11h4",
        couper: "M6 5.500a1.800 1.800 0 1 0 0 3.600 1.800 1.800 0 0 0 0-3.600zM6 10.900a1.800 1.800 0 1 0 0 3.600 1.800 1.800 0 0 0 0-3.600zM7.500 8.300L16 14M7.500 11.700L16 6",
        copier: "M7.500 7.500h7a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1h-7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1zM4.500 12.500v-8a1 1 0 0 1 1-1h8",
        coller: "M7 4.500H5.500a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1v-10a1 1 0 0 0-1-1H13M7.500 3.500h5v2.500h-5z",
        renommer: "M4 16l.8-3.200L13.500 4.100a1.300 1.300 0 0 1 1.800 0l.6.6a1.300 1.300 0 0 1 0 1.800L7.200 15.200z",
        details: "M4 6h12M4 10h12M4 14h12",
        icones: "M4 4h5v5H4zM11 4h5v5h-5zM4 11h5v5H4zM11 11h5v5h-5z",
        caches: "M2.500 10s2.700-5 7.500-5 7.500 5 7.500 5-2.700 5-7.500 5-7.500-5-7.500-5zM10 7.800a2.200 2.200 0 1 0 0 4.400 2.200 2.200 0 0 0 0-4.400z",
        chercher: "M8.800 3.600a5.200 5.200 0 1 0 0 10.400a5.200 5.200 0 1 0 0-10.400zM12.600 12.600l3.800 3.800",
        restaurer: "M4.500 9.500a5.500 5.500 0 1 1 1.700 4M4.500 5.500v4h4",
        chevron: "M8 6l4 4-4 4",
        coche: "M5 10.500l3.200 3.200L15 7"
    })

    Connections {
        target: backend
        // Sous Wayland, une fenêtre ne peut pas se placer elle-même au premier plan : on la rouvre.
        function onRaiseRequested() { win.hide(); reouvrir.restart() }
        // « lieuChanged » est aussi émis quand seuls les disques changent (place libre, clé branchée) :
        // on ne lâche la saisie en cours et le filtre que si l'on a vraiment changé de dossier.
        function onLieuChanged() {
            if (backend.lieu === win.lieuVu) return
            win.lieuVu = backend.lieu
            win.renomme = -1; win.courant = -1; recherche.text = ""; saisie.visible = false
        }
        function onRenommerDemande(rang) { win.renomme = rang }
        function onMontrer(rang) { liste.positionViewAtIndex(rang, ListView.Contain); grille.positionViewAtIndex(rang, GridView.Contain) }
    }
    Timer { id: reouvrir; interval: 60; onTriggered: { win.show(); win.raise(); win.requestActivate() } }
    // la place libre change pendant qu'on regarde (copie, téléchargement, clé qu'on branche)
    Timer { running: win.visible && win.active; interval: 5000; repeat: true; onTriggered: backend.relireDisques() }
    // et tout de suite quand on revient à la fenêtre : ce qui a été fait ailleurs (terminal, autre application) se voit
    onActiveChanged: if (active) backend.relireDisques()

    // ---- clavier
    function vue() { return win.e.vue === "icones" ? grille : liste }
    function deplacer(pas, maj) {
        var n = win.e.compte
        if (n === 0) return
        courant = Math.max(0, Math.min(n - 1, courant < 0 ? 0 : courant + pas))
        backend.choisir(courant, false, maj)
        vue().positionViewAtIndex(courant, ListView.Contain)
    }
    Shortcut { sequences: ["Alt+Left", "Backspace"]; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.reculer() }
    Shortcut { sequence: "Alt+Right"; onActivated: backend.avancer() }
    Shortcut { sequence: "Alt+Up"; onActivated: backend.monter() }
    Shortcut { sequence: "F5"; onActivated: backend.relire() }
    Shortcut { sequences: ["Return", "Enter"]; enabled: win.c.actif && win.renomme < 0 && !saisie.visible && !recherche.activeFocus && !nomFichier.activeFocus && !remplacement.visible; onActivated: win.valider() }
    Shortcut { sequence: "Ctrl+L"; onActivated: saisie.ouvrir() }
    Shortcut { sequence: "Ctrl+F"; onActivated: recherche.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+H"; onActivated: backend.setCaches(!win.e.caches) }
    Shortcut { sequence: "Ctrl+N"; onActivated: backend.nouvelleFenetre() }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: backend.nouveauDossier() }
    Shortcut { sequence: "Ctrl+A"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.toutChoisir() }
    Shortcut { sequence: "Ctrl+C"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.copier() }
    Shortcut { sequence: "Ctrl+X"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.couper() }
    Shortcut { sequence: "Ctrl+V"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.coller() }
    Shortcut { sequence: "Delete"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus; onActivated: backend.supprimer() }
    Shortcut { sequence: "Shift+Delete"; enabled: win.renomme < 0 && !saisie.visible && !recherche.activeFocus && !confirmation.opened; onActivated: confirmation.demander("definitif") }
    Shortcut { sequence: "F2"; enabled: win.e.seul && win.ordinaire; onActivated: win.renommerChoisi() }
    Shortcut { sequences: ["Alt+Return", "Alt+Enter"]; enabled: win.ordinaire && win.renomme < 0 && !saisie.visible; onActivated: fenetreProprietes.montrer(win.e.choisis > 0) }
    Shortcut { sequence: "Escape"; onActivated: { if (win.renomme >= 0) win.renomme = -1; else if (saisie.visible) saisie.visible = false; else if (recherche.text !== "") recherche.text = ""; else backend.rienChoisir() } }
    function renommerChoisi() {
        var i = backend.premierChoisi()
        if (i >= 0) { renomme = i; vue().positionViewAtIndex(i, ListView.Contain) }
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
                strokeWidth: g.taille > 30 ? 1.1 : 1.5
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
    component Caption: Label {
        color: win.inkFaint
        font.pixelSize: 11
        font.weight: Font.DemiBold
        font.letterSpacing: 1.4
        font.capitalization: Font.AllUppercase
    }
    // bouton à pictogramme de la barre : son nom apparaît au survol
    component Outil: Item {
        id: outil
        property string trace: ""
        property string nom: ""
        property bool actif: false         // état enfoncé (affichage choisi)
        property bool alerte: false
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
        Glyph { anchors.centerIn: parent; d: outil.trace; tint: outil.actif ? Theme.accentInk : outil.alerte && zoneOutil.containsMouse ? Theme.red : win.ink }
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
    // bouton à texte (corbeille, arrêt d'une copie)
    component Bouton: Item {
        id: bouton
        property string texte: ""
        property bool alerte: false
        property bool principal: false     // le geste attendu : plein, à la couleur d'accent
        signal active()
        implicitWidth: libelle.implicitWidth + 28; implicitHeight: 32
        opacity: enabled ? 1 : 0.35
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: bouton.principal ? (zoneBouton.containsMouse ? Qt.lighter(Theme.accent, 1.12) : Theme.accent)
                                    : zoneBouton.containsMouse ? win.veil(0.12) : win.veil(0.07)
            border.width: bouton.principal ? 0 : 1
            border.color: win.veil(0.08)
            scale: zoneBouton.pressed ? Theme.enfonce : 1
        }
        Label { id: libelle; anchors.centerIn: parent; text: bouton.texte; font.weight: bouton.principal ? Font.DemiBold : Font.Medium
                color: bouton.principal ? Theme.surAccent : bouton.alerte ? Theme.red : win.ink }
        MouseArea { id: zoneBouton; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bouton.active() }
    }
    // ligne de la colonne de gauche
    component Lieu: Item {
        id: lieu
        property string nom: ""
        property string trace: ""
        property bool ouvert: false
        property string detail: ""         // disque : place libre
        property real ratio: -1            // disque : part occupée, -1 sans jauge
        property bool plein: false
        property bool amovible: false      // clé ou disque externe : un bouton pour le retirer proprement
        signal active()
        signal ejecte()
        Layout.fillWidth: true
        implicitHeight: ratio >= 0 || detail !== "" ? 52 : 34
        Rectangle {
            anchors.fill: parent
            radius: Theme.rayonBouton
            color: lieu.ouvert ? Theme.teinte(Theme.accent, 0.13) : zoneLieu.containsMouse ? win.veil(0.06) : "transparent"
        }
        Glyph { id: pictoLieu; x: 10; y: 7; d: lieu.trace; tint: lieu.ouvert ? Theme.accentInk : win.inkSoft }
        Label {
            anchors.left: pictoLieu.right; anchors.leftMargin: 10
            anchors.right: parent.right; anchors.rightMargin: lieu.amovible ? 36 : 10
            y: 8
            text: lieu.nom
            font.weight: lieu.ouvert ? Font.DemiBold : Font.Normal
        }
        Rectangle {
            visible: lieu.ratio >= 0
            x: 40; y: 31; width: parent.width - 52; height: 4; radius: 2
            color: win.veil(0.1)
            Rectangle { width: Math.max(4, parent.width * Math.max(0, lieu.ratio)); height: 4; radius: 2; color: lieu.plein ? Theme.red : Theme.accent }
        }
        Label { visible: lieu.detail !== ""; x: 40; y: lieu.ratio >= 0 ? 37 : 28; width: parent.width - 52; text: lieu.detail; font.pixelSize: 11; color: lieu.plein ? Theme.red : win.inkSoft }
        MouseArea { id: zoneLieu; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: lieu.active() }
        Outil { visible: lieu.amovible; objectName: "ejecter"; anchors.right: parent.right; anchors.rightMargin: 2; y: 0; trace: win.traces.ejecter; nom: "Éjecter"; enabled: !win.occupe; onActive: lieu.ejecte() }
    }
    // tuile de verre de la page « Ce PC »
    component Tuile: Rectangle {
        id: tuile
        signal active()
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        radius: Theme.rayonPanneau
        color: zoneTuile.containsMouse ? Theme.teinte(Theme.accent, 0.07) : Theme.surface
        border.width: 1
        border.color: zoneTuile.containsMouse ? Theme.teinte(Theme.accent, 0.45) : win.glassEdge
        scale: zoneTuile.pressed ? Theme.enfonce : 1
        Behavior on scale { NumberAnimation { duration: Theme.dureeBreve } }
        Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
        Apparition {}
        MouseArea { id: zoneTuile; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tuile.active() }
    }
    // champ de saisie du nom, posé sur l'entrée qu'on renomme
    component ChampNom: TextField {
        id: champ
        property int rang: -1
        property string depart: ""
        font.family: "Inter"; font.pixelSize: 13
        color: win.ink
        selectionColor: Theme.accent
        selectedTextColor: Theme.surAccent
        leftPadding: 6; rightPadding: 6; topPadding: 2; bottomPadding: 2
        background: Rectangle { radius: 6; color: win.popup; border.width: 1; border.color: Theme.accentInk }
        Component.onCompleted: {
            text = depart
            forceActiveFocus()
            var point = depart.lastIndexOf(".")
            select(0, point > 0 ? point : depart.length)        // le nom sans son extension
        }
        // l'entrée est désignée par son nom : son rang a pu changer si le dossier a été relu pendant la saisie
        onAccepted: { var d = depart, t = text; win.renomme = -1; backend.renommerDe(d, t) }
        onActiveFocusChanged: if (!activeFocus && win.renomme === rang) { var d = depart, t = text; win.renomme = -1; backend.renommerDe(d, t) }
        Keys.onEscapePressed: win.renomme = -1
    }

    component Coche: Item {
        id: coche
        property bool cochee: false
        signal bascule()
        implicitWidth: 26; implicitHeight: 26
        opacity: enabled ? 1 : 0.4
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox
        Accessible.checked: cochee
        Keys.onSpacePressed: bascule()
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

    // ---- menu du clic droit
    Popup {
        id: menu
        property bool surEntree: false
        function ouvrir(surUneEntree, x, y) {
            surEntree = surUneEntree
            menu.x = Math.max(8, Math.min(x, win.width - width - 8))
            menu.y = Math.max(8, Math.min(y, win.height - height - 8))
            open()
        }
        readonly property var actions: {
            if (win.corbeille)
                return surEntree ? [{ t: "Restaurer", a: "restaurer" }, { t: "Supprimer définitivement", a: "definitif", r: "Maj+Suppr" }] : [{ t: "Vider la corbeille", a: "vider" }]
            var liste = []
            if (win.archive) {
                if (surEntree && win.e.seul) liste.push({ t: "Ouvrir", a: "ouvrir" })
                liste.push({ t: surEntree ? "Extraire la sélection" : "Extraire tout", a: "extraire" }, { t: "Extraire vers…", a: "extraireVers" },
                           { t: "Tout sélectionner", a: "tout", r: "Ctrl+A" })
                return liste
            }
            if (surEntree) {
                if (win.e.seul) liste.push({ t: "Ouvrir", a: "ouvrir" })
                if (win.e.seul && !win.c.actif) liste.push({ t: "Ouvrir avec…", a: "ouvrirAvec" })
                if (win.e.archives) liste.push({ t: "Extraire ici", a: "extraire", ok: backend.ecriture }, { t: "Extraire vers…", a: "extraireVers" })
                liste.push({ t: "Couper", a: "couper", r: "Ctrl+X" }, { t: "Copier", a: "copier", r: "Ctrl+C" })
                if (win.e.seul) liste.push({ t: "Renommer", a: "renommer", r: "F2" })
                liste.push({ t: "Compresser en .zip", a: "compresser", ok: backend.ecriture })
                liste.push({ t: "Supprimer", a: "supprimer", r: "Suppr" }, { t: "Supprimer définitivement", a: "definitif", r: "Maj+Suppr" })
                liste.push({ t: "Propriétés", a: "proprietes", r: "Alt+Entrée" })
            } else {
                liste.push({ t: "Nouveau dossier", a: "nouveau", ok: backend.ecriture }, { t: "Coller", a: "coller", r: "Ctrl+V", ok: backend.ecriture && backend.aColler },
                           { t: "Tout sélectionner", a: "tout", r: "Ctrl+A" },
                           { t: win.e.caches ? "Masquer les fichiers cachés" : "Afficher les fichiers cachés", a: "caches", r: "Ctrl+H" },
                           { t: "Ouvrir dans une nouvelle fenêtre", a: "fenetre" }, { t: "Propriétés", a: "proprietesDossier" })
            }
            return liste
        }
        function faire(a) {
            close()
            if (a === "ouvrir") backend.ouvrir(backend.premierChoisi())
            else if (a === "couper") backend.couper()
            else if (a === "copier") backend.copier()
            else if (a === "coller") backend.coller()
            else if (a === "renommer") win.renommerChoisi()
            else if (a === "supprimer") backend.supprimer()
            else if (a === "nouveau") backend.nouveauDossier()
            else if (a === "tout") backend.toutChoisir()
            else if (a === "caches") backend.setCaches(!win.e.caches)
            else if (a === "fenetre") backend.nouvelleFenetre()
            else if (a === "restaurer") backend.restaurer()
            else if (a === "vider") confirmation.demander("vider")
            else if (a === "definitif") confirmation.demander("definitif")
            else if (a === "extraire") backend.extraire(false)
            else if (a === "extraireVers") backend.extraire(true)
            else if (a === "compresser") backend.compresser()
            else if (a === "ouvrirAvec") ouvrirAvec.montrer()
            else if (a === "proprietes") fenetreProprietes.montrer(true)
            else if (a === "proprietesDossier") fenetreProprietes.montrer(false)
        }
        width: 250
        padding: 6
        readonly property real rayon: 12
        background: Rectangle { radius: menu.rayon; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: Column {
            Repeater {
                model: menu.actions
                delegate: Rectangle {
                    id: ligneMenu
                    required property var modelData
                    readonly property bool possible: modelData.ok === undefined || modelData.ok === true
                    width: menu.width - 12
                    height: 32
                    radius: Theme.rayonDedans(menu.rayon, menu.padding)
                    color: zoneMenu.containsMouse && possible ? win.veil(0.08) : "transparent"
                    opacity: possible ? 1 : 0.4
                    Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.t; color: ligneMenu.modelData.a === "vider" || ligneMenu.modelData.a === "definitif" ? Theme.red : win.ink }
                    Label { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneMenu.modelData.r || ""; color: win.inkFaint; font.pixelSize: 11 }
                    MouseArea { id: zoneMenu; anchors.fill: parent; hoverEnabled: true; onClicked: if (ligneMenu.possible) menu.faire(ligneMenu.modelData.a) }
                }
            }
        }
    }
    // vider la corbeille ou supprimer sans la corbeille (Maj+Suppr) ne se défait pas : on le demande
    Popup {
        id: confirmation
        objectName: "confirmation"
        property string quoi: "vider"           // vider | definitif
        property string nom: ""
        property int nombre: 0
        function demander(q) {
            if (q === "definitif") {
                if (win.e.choisis < 1 || win.cepc || win.archive || win.occupe) return
                nombre = win.e.choisis
                nom = nombre === 1 ? backend.nomPremier() : ""
            }
            quoi = q
            open()
            oui.forceActiveFocus()
        }
        function faire() {
            close()
            if (quoi === "vider") backend.viderCorbeille()
            else backend.supprimerDefinitivement()
        }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 420
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: confirmation.quoi === "vider" ? "Vider la corbeille ?" : "Supprimer définitivement ?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label {
                objectName: "confirmationTexte"
                text: confirmation.quoi === "vider" ? "Ce qu'elle contient sera supprimé définitivement."
                    : (confirmation.nombre === 1 ? "« " + confirmation.nom + " » sera supprimé" : "Ces " + confirmation.nombre + " éléments seront supprimés")
                      + " définitivement, sans passer par la corbeille."
                color: win.inkSoft; wrapMode: Text.Wrap; elide: Text.ElideNone; Layout.fillWidth: true
            }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: confirmation.close() }
                Bouton { id: oui; objectName: "confirmationOui"; texte: confirmation.quoi === "vider" ? "Vider" : "Supprimer"; alerte: true; onActive: confirmation.faire(); Keys.onReturnPressed: confirmation.faire(); Keys.onEnterPressed: confirmation.faire() }
            }
        }
    }
    // ---- ouvrir avec : les applications qui savent ouvrir ce fichier, avec leur vrai logo
    Popup {
        id: ouvrirAvec
        objectName: "ouvrirAvec"
        property var quoi: ({})
        property int choisie: 0
        property bool toujours: false
        readonly property var applis: quoi.applis || []
        function montrer() {
            var q = backend.applicationsPour()
            if (q.nom === undefined) return
            quoi = q
            choisie = 0
            toujours = false
            open()
            listeApplis.forceActiveFocus()
        }
        function faire() {
            if (choisie < 0 || choisie >= applis.length) return
            close()
            backend.ouvrirAvec(applis[choisie].id, toujours)
        }
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 440
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Ouvrir avec"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { objectName: "ouvrirAvecNom"; text: "« " + (ouvrirAvec.quoi.nom || "") + " »"; color: win.inkSoft; elide: Text.ElideMiddle; Layout.fillWidth: true }
            Label {
                objectName: "ouvrirAvecVide"
                visible: ouvrirAvec.applis.length === 0
                text: "Aucune application installée ne sait ouvrir ce type de fichier. Le Magasin en propose peut-être une."
                color: win.inkSoft; wrapMode: Text.Wrap; elide: Text.ElideNone
                Layout.fillWidth: true; Layout.topMargin: 10
            }
            ListView {
                id: listeApplis
                objectName: "ouvrirAvecListe"
                visible: ouvrirAvec.applis.length > 0
                Layout.fillWidth: true
                Layout.topMargin: 8
                Layout.preferredHeight: Math.min(contentHeight, 6 * 44)
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: ouvrirAvec.applis
                currentIndex: ouvrirAvec.choisie
                Keys.onUpPressed: ouvrirAvec.choisie = Math.max(0, ouvrirAvec.choisie - 1)
                Keys.onDownPressed: ouvrirAvec.choisie = Math.min(ouvrirAvec.applis.length - 1, ouvrirAvec.choisie + 1)
                Keys.onReturnPressed: ouvrirAvec.faire()
                Keys.onEnterPressed: ouvrirAvec.faire()
                onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
                Molette {}
                delegate: Rectangle {
                    id: ligneAppli
                    required property var modelData
                    required property int index
                    readonly property bool prise: index >= 0 && index === ouvrirAvec.choisie
                    width: ListView.view.width
                    height: 44
                    radius: Theme.rayonBouton
                    color: prise ? Theme.teinte(Theme.accent, 0.14) : zoneAppli.containsMouse ? win.veil(0.06) : "transparent"
                    Image {
                        id: logoAppli
                        x: 10; anchors.verticalCenter: parent.verticalCenter
                        width: 28; height: 28
                        sourceSize: Qt.size(56, 56)
                        source: "image://logo/" + encodeURIComponent(ligneAppli.modelData.icone || "")
                    }
                    Label { anchors.left: logoAppli.right; anchors.leftMargin: 12; anchors.right: defautAppli.left; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneAppli.modelData.nom }
                    Label { id: defautAppli; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: ligneAppli.modelData.defaut ? "par défaut" : ""; color: win.inkFaint; font.pixelSize: 11 }
                    MouseArea { id: zoneAppli; anchors.fill: parent; hoverEnabled: true; onClicked: ouvrirAvec.choisie = ligneAppli.index; onDoubleClicked: { ouvrirAvec.choisie = ligneAppli.index; ouvrirAvec.faire() } }
                }
            }
            RowLayout {
                visible: ouvrirAvec.applis.length > 0
                Layout.topMargin: 6
                spacing: 6
                Coche { objectName: "ouvrirAvecToujours"; cochee: ouvrirAvec.toujours; onBascule: ouvrirAvec.toujours = !ouvrirAvec.toujours }
                Label {
                    text: "Toujours utiliser cette application pour ce type de fichier"
                    color: win.inkSoft; wrapMode: Text.Wrap; elide: Text.ElideNone; Layout.fillWidth: true
                    MouseArea { anchors.fill: parent; onClicked: ouvrirAvec.toujours = !ouvrirAvec.toujours }
                }
            }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: ouvrirAvec.applis.length > 0 ? "Annuler" : "Fermer"; onActive: ouvrirAvec.close() }
                Bouton { objectName: "ouvrirAvecOui"; visible: ouvrirAvec.applis.length > 0; texte: "Ouvrir"; principal: true; onActive: ouvrirAvec.faire() }
            }
        }
    }
    // ---- propriétés d'un fichier, d'un dossier ou d'une sélection
    Popup {
        id: fenetreProprietes
        objectName: "proprietes"
        readonly property var p: backend.proprietes
        function montrer(selection) {
            backend.montrerProprietes(selection)
            if (backend.proprietes.titre !== undefined) open()
        }
        onClosed: backend.fermerProprietes()
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 480
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 6
            RowLayout {
                spacing: 14
                Layout.bottomMargin: 10
                Glyph { taille: 36; d: win.traces[fenetreProprietes.p.famille] || win.traces.fichier; tint: fenetreProprietes.p.famille === "dossier" ? Theme.accentInk : win.inkSoft }
                Label { objectName: "proprietesTitre"; text: fenetreProprietes.p.titre || ""; font.pixelSize: 16; font.weight: Font.DemiBold; wrapMode: Text.WrapAnywhere; maximumLineCount: 3; Layout.fillWidth: true }
            }
            Repeater {
                model: fenetreProprietes.p.lignes || []
                delegate: RowLayout {
                    id: ligneProp
                    required property var modelData
                    spacing: 12
                    Layout.fillWidth: true
                    Label { text: ligneProp.modelData.n; color: win.inkFaint; Layout.preferredWidth: 110; Layout.alignment: Qt.AlignTop }
                    Label { objectName: "prop" + ligneProp.modelData.n; text: ligneProp.modelData.v; wrapMode: Text.WrapAnywhere; elide: Text.ElideNone; Layout.fillWidth: true }
                }
            }
            RowLayout {
                visible: fenetreProprietes.p.ouvre !== undefined
                spacing: 12
                Layout.fillWidth: true
                Label { text: "S'ouvre avec"; color: win.inkFaint; Layout.preferredWidth: 110 }
                Label { objectName: "propOuvre"; text: fenetreProprietes.p.ouvre || "" }
                Label {
                    objectName: "propChanger"
                    text: "Changer…"
                    color: Theme.accentInk
                    Layout.fillWidth: true
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { fenetreProprietes.close(); ouvrirAvec.montrer() } }
                }
            }
            RowLayout {
                visible: fenetreProprietes.p.programme !== undefined
                Layout.topMargin: 6
                spacing: 6
                Coche {
                    objectName: "propProgramme"
                    enabled: fenetreProprietes.p.programme !== undefined && fenetreProprietes.p.programme.possible
                    cochee: fenetreProprietes.p.programme !== undefined && fenetreProprietes.p.programme.coche
                    onBascule: backend.setProgramme(!cochee)
                }
                Label { text: "Autoriser ce fichier à se lancer comme un programme"; color: win.inkSoft; wrapMode: Text.Wrap; elide: Text.ElideNone; Layout.fillWidth: true }
            }
            RowLayout {
                Layout.topMargin: 14
                Layout.alignment: Qt.AlignRight
                Bouton { texte: "Fermer"; onActive: fenetreProprietes.close() }
            }
        }
    }
    Popup {
        id: remplacement
        property string nom: ""
        anchors.centerIn: Overlay.overlay
        modal: true
        width: 400
        padding: 22
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
        background: Rectangle { radius: Theme.rayonPanneau; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: ColumnLayout {
            spacing: 8
            Label { text: "Remplacer ce fichier ?"; font.pixelSize: 16; font.weight: Font.DemiBold }
            Label { text: "« " + remplacement.nom + " » existe déjà dans ce dossier. Son contenu actuel sera perdu."; color: win.inkSoft; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            RowLayout {
                Layout.topMargin: 12
                Layout.alignment: Qt.AlignRight
                spacing: 10
                Bouton { texte: "Annuler"; onActive: remplacement.close() }
                Bouton { texte: "Remplacer"; alerte: true; onActive: { remplacement.close(); win.valider(true) } }
            }
        }
    }
    Popup {
        id: menuFiltres
        padding: 6
        background: Rectangle { radius: 12; color: win.popup; border.width: 1; border.color: win.veil(0.13) }
        contentItem: Column {
            Repeater {
                model: win.c.filtres
                delegate: Rectangle {
                    id: ligneFiltre
                    required property string modelData
                    required property int index
                    width: Math.max(220, texteFiltre.implicitWidth + 28); height: 32; radius: 8
                    color: zoneFiltre.containsMouse ? win.veil(0.08) : "transparent"
                    Label { id: texteFiltre; x: 12; anchors.verticalCenter: parent.verticalCenter; text: ligneFiltre.modelData
                            color: ligneFiltre.index === backend.choixFiltre ? Theme.accentInk : win.ink }
                    MouseArea { id: zoneFiltre; anchors.fill: parent; hoverEnabled: true; onClicked: { backend.setChoixFiltre(ligneFiltre.index); menuFiltres.close() } }
                }
            }
        }
    }
    Connections {
        target: backend
        function onRemplacerDemande(nom) { remplacement.nom = nom; remplacement.open() }
        // « Enregistrer sous » : cliquer un fichier reprend son nom
        function onEtatChanged() { if (win.c.mode === "enregistrer") { var n = backend.nomChoisi(); if (n !== "") nomFichier.text = n } }
    }

    Fond { anchors.fill: parent; source: backend.fond }
    // la fenêtre n'a pas la barre de titre du système : on l'attrape par le haut du panneau
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 74 }

    Rectangle {
        id: panneau
        // Le panneau de verre est la fenêtre elle-même, bord à bord : pas de bande de fond autour,
        // qui faisait « une fenêtre dans une fenêtre ». Les coins sont arrondis par le système.
        anchors.fill: parent
        color: Theme.glass

        // ------------------------------------------------------------ barre du haut : navigation, chemin, recherche
        RowLayout {
            id: haut
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 20
            anchors.rightMargin: 14
            height: 60
            spacing: 8
            Shape {
                implicitWidth: 22; implicitHeight: 22
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: "transparent"; fillColor: win.ink
                    PathSvg { path: "M11 3.4L19.6 17.8h-2.8L11 8.1 5.2 17.8H2.4z" }
                }
                Rectangle { x: 9.8; y: 13.6; width: 2.4; height: 2.4; radius: 1.2; color: Theme.accent }
            }
            Label { text: win.c.actif ? win.c.titre : "Fichiers"; font.pixelSize: 14; font.weight: Font.DemiBold; color: win.c.actif ? win.ink : win.inkSoft
                    elide: Text.ElideRight; Layout.maximumWidth: 240; Layout.rightMargin: 14 }
            Outil { trace: win.traces.retour; nom: "Retour (Alt+←)"; enabled: backend.peutReculer; onActive: backend.reculer() }
            Outil { trace: win.traces.suivant; nom: "Suivant (Alt+→)"; enabled: backend.peutAvancer; onActive: backend.avancer() }
            Outil { trace: win.traces.parent; nom: "Dossier parent (Alt+↑)"; enabled: backend.peutMonter; onActive: backend.monter() }

            // le chemin : un maillon par dossier, sur lequel on clique ; un clic à côté le passe en saisie
            Rectangle {
                id: chemin
                Layout.fillWidth: true
                Layout.leftMargin: 4
                implicitHeight: 36
                radius: 11
                color: win.veil(saisie.visible ? 0.09 : 0.05)
                border.width: 1
                border.color: saisie.visible ? Theme.accentInk : win.veil(0.07)
                MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onClicked: saisie.ouvrir() }
                Item {
                    anchors.fill: parent
                    anchors.leftMargin: 6
                    anchors.rightMargin: 6
                    clip: true
                    visible: !saisie.visible
                    Row {
                        id: maillons
                        // trop long : on garde la fin du chemin, là où l'on se trouve
                        x: Math.min(0, parent.width - width)
                        anchors.verticalCenter: parent.verticalCenter
                        Repeater {
                            model: backend.fil
                            delegate: Row {
                                id: maillon
                                required property var modelData
                                required property int index
                                readonly property bool dernier: index === backend.fil.length - 1
                                Glyph { visible: maillon.index > 0; d: win.traces.chevron; tint: win.inkFaint; taille: 16; anchors.verticalCenter: parent.verticalCenter }
                                Rectangle {
                                    width: nomMaillon.implicitWidth + 14; height: 26; radius: 7
                                    color: zoneMaillon.containsMouse ? win.veil(0.09) : "transparent"
                                    Label { id: nomMaillon; anchors.centerIn: parent; text: maillon.modelData.nom; elide: Text.ElideNone; font.weight: maillon.dernier ? Font.DemiBold : Font.Normal; color: maillon.dernier ? win.ink : win.inkSoft }
                                    MouseArea { id: zoneMaillon; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.aller(maillon.modelData.chemin) }
                                }
                            }
                        }
                    }
                }
                TextField {
                    id: saisie
                    function ouvrir() { text = win.cepc || win.corbeille ? "" : win.archive ? backend.archive.fichier : backend.lieu; visible = true; forceActiveFocus(); selectAll() }
                    visible: false
                    anchors.fill: parent
                    leftPadding: 12
                    font.family: "Inter"; font.pixelSize: 13
                    color: win.ink
                    placeholderText: "Chemin d'un dossier"
                    placeholderTextColor: win.inkFaint
                    selectionColor: Theme.accent
                    selectedTextColor: Theme.surAccent
                    background: null
                    onAccepted: { visible = false; if (text.trim() !== "") backend.allerSaisi(text) }
                    onActiveFocusChanged: if (!activeFocus) visible = false
                }
            }
            Rectangle {
                Layout.preferredWidth: Math.min(220, Math.max(140, panneau.width * 0.18))
                implicitHeight: 36
                radius: 11
                opacity: win.cepc ? 0.4 : 1
                color: win.veil(recherche.activeFocus ? 0.09 : 0.05)
                border.width: 1
                border.color: recherche.activeFocus ? Theme.accentInk : win.veil(0.07)
                Glyph { x: 10; anchors.verticalCenter: parent.verticalCenter; d: win.traces.chercher; tint: recherche.activeFocus ? Theme.accentInk : win.inkFaint }
                TextField {
                    id: recherche
                    enabled: !win.cepc
                    anchors.fill: parent
                    leftPadding: 36
                    font.family: "Inter"; font.pixelSize: 13
                    color: win.ink
                    placeholderText: "Filtrer ce dossier"
                    placeholderTextColor: win.inkFaint
                    selectionColor: Theme.accent
                    selectedTextColor: Theme.surAccent
                    background: null
                    onTextChanged: backend.setFiltre(text)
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

        // ------------------------------------------------------------ colonne de gauche
        Flickable {
            id: colonne
            anchors.top: horizon.bottom
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.topMargin: 4
            anchors.bottomMargin: 10
            width: 214
            contentHeight: lieux.implicitHeight + 8
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Molette {}
            ColumnLayout {
                id: lieux
                x: 12
                width: colonne.width - 20
                spacing: 2
                Lieu { nom: "Ce PC"; trace: win.traces.cepc; ouvert: win.cepc; onActive: backend.aller("cepc") }
                Caption { text: "Dossiers"; Layout.leftMargin: 10; Layout.topMargin: 14; Layout.bottomMargin: 4 }
                Repeater {
                    model: backend.dossiers
                    delegate: Lieu {
                        required property var modelData
                        nom: modelData.nom
                        trace: modelData.genre === "accueil" ? win.traces.accueil : win.traces.dossier
                        ouvert: backend.lieu === modelData.chemin
                        onActive: backend.aller(modelData.chemin)
                    }
                }
                Lieu { nom: "Corbeille"; trace: win.traces.corbeille; ouvert: win.corbeille; onActive: backend.aller("corbeille") }
                Caption { visible: backend.disques.length > 0; text: "Disques"; Layout.leftMargin: 10; Layout.topMargin: 14; Layout.bottomMargin: 4 }
                Repeater {
                    model: backend.disques
                    delegate: Lieu {
                        required property var modelData
                        nom: modelData.nom
                        trace: win.traces.disque
                        // le disque du système s'ouvre sur le dossier personnel : c'est « Accueil » qui s'allume alors
                        ouvert: !modelData.systeme && modelData.dossier !== "" && (backend.lieu === modelData.dossier || backend.lieu.indexOf(modelData.dossier + "/") === 0)
                        ratio: modelData.mesure ? modelData.ratio : -1
                        plein: modelData.plein
                        detail: modelData.mesure ? modelData.libre + " libres sur " + modelData.total : modelData.total + " · pas encore ouvert"
                        amovible: modelData.amovible === true
                        onActive: backend.ouvrirDisque(modelData.chemin)
                        onEjecte: backend.ejecter(modelData.chemin)
                    }
                }
            }
        }
        Rectangle { anchors.left: colonne.right; anchors.top: colonne.top; anchors.bottom: parent.bottom; anchors.bottomMargin: 14; anchors.topMargin: 6; width: 1; color: win.veil(0.06) }

        // ------------------------------------------------------------ contenu
        Item {
            id: contenu
            anchors.top: horizon.bottom
            anchors.bottom: barreChoix.visible ? barreChoix.top : bas.top
            anchors.left: colonne.right
            anchors.right: parent.right
            anchors.leftMargin: 1

            // titre du dossier et gestes courants
            RowLayout {
                id: gestes
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 24
                anchors.rightMargin: 16
                height: 52
                spacing: 2
                Label { text: backend.titre; font.pixelSize: 21; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Bouton { visible: win.corbeille; texte: "Restaurer"; enabled: win.e.choisis > 0; onActive: backend.restaurer() }
                Bouton { visible: win.corbeille; texte: "Vider la corbeille"; alerte: true; enabled: win.e.compte > 0 && !win.occupe; Layout.leftMargin: 8; onActive: confirmation.demander("vider") }
                Bouton { visible: win.archive; objectName: "extraire"; principal: true; texte: win.e.choisis > 0 ? "Extraire la sélection" : "Extraire tout"; enabled: !win.occupe && win.e.erreur === ""; onActive: backend.extraire(false) }
                Bouton { visible: win.archive; objectName: "extraireVers"; texte: "Extraire vers…"; enabled: !win.occupe && win.e.erreur === ""; Layout.leftMargin: 8; onActive: backend.extraire(true) }
                Outil { visible: win.ordinaire; trace: win.traces.nouveau; nom: "Nouveau dossier (Ctrl+Maj+N)"; enabled: backend.ecriture; onActive: backend.nouveauDossier() }
                Rectangle { visible: win.ordinaire; Layout.leftMargin: 6; Layout.rightMargin: 6; implicitWidth: 1; implicitHeight: 18; color: win.veil(0.1) }
                Outil { visible: win.ordinaire; trace: win.traces.couper; nom: "Couper (Ctrl+X)"; enabled: win.e.choisis > 0; onActive: backend.couper() }
                Outil { visible: win.ordinaire; trace: win.traces.copier; nom: "Copier (Ctrl+C)"; enabled: win.e.choisis > 0; onActive: backend.copier() }
                Outil { visible: win.ordinaire; trace: win.traces.coller; nom: "Coller (Ctrl+V)"; enabled: backend.aColler && backend.ecriture && !win.occupe; onActive: backend.coller() }
                Outil { visible: win.ordinaire; trace: win.traces.renommer; nom: "Renommer (F2)"; enabled: win.e.seul; onActive: win.renommerChoisi() }
                Outil { visible: win.ordinaire; trace: win.traces.corbeille; nom: "Supprimer (Suppr)"; alerte: true; enabled: win.e.choisis > 0 && !win.occupe; onActive: backend.supprimer() }
                Rectangle { visible: !win.cepc; Layout.leftMargin: 6; Layout.rightMargin: 6; implicitWidth: 1; implicitHeight: 18; color: win.veil(0.1) }
                Outil { visible: win.ordinaire; trace: win.traces.caches; nom: "Fichiers cachés (Ctrl+H)"; actif: win.e.caches; onActive: backend.setCaches(!win.e.caches) }
                Outil { visible: !win.cepc; trace: win.traces.details; nom: "Liste détaillée"; actif: win.e.vue === "details"; onActive: backend.setVue("details") }
                Outil { visible: !win.cepc; trace: win.traces.icones; nom: "Grandes icônes"; actif: win.e.vue === "icones"; onActive: backend.setVue("icones") }
            }

            // ---- « Ce PC » : dossiers personnels et disques
            Flickable {
                id: accueil
                visible: win.cepc
                anchors.top: gestes.bottom
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                contentHeight: tuiles.implicitHeight + 30
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Molette {}
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                ColumnLayout {
                    id: tuiles
                    x: 24
                    y: 4
                    width: accueil.width - 48
                    spacing: 14
                    Caption { text: "Dossiers"; Layout.leftMargin: 4 }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: accueil.width >= 760 ? 4 : accueil.width >= 520 ? 3 : 2
                        columnSpacing: 12
                        rowSpacing: 12
                        Repeater {
                            model: backend.dossiers
                            delegate: Tuile {
                                id: dossier
                                required property var modelData
                                implicitHeight: 56
                                onActive: backend.aller(modelData.chemin)
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 16
                                    anchors.rightMargin: 14
                                    spacing: 12
                                    Glyph { tint: Theme.accentInk; d: dossier.modelData.genre === "accueil" ? win.traces.accueil : win.traces.dossier }
                                    Label { text: dossier.modelData.nom; font.pixelSize: 14; Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                    Caption { text: "Disques"; Layout.leftMargin: 4; Layout.topMargin: 12 }
                    // un disque par tuile : la jauge sur toute la largeur, la place libre en grand
                    GridLayout {
                        Layout.fillWidth: true
                        columns: accueil.width >= 640 ? 2 : 1
                        columnSpacing: 14
                        rowSpacing: 14
                        Repeater {
                            model: backend.disques
                            delegate: Tuile {
                                id: disque
                                required property var modelData
                                implicitHeight: 138
                                onActive: backend.ouvrirDisque(modelData.chemin)
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 20
                                    anchors.rightMargin: 20
                                    anchors.topMargin: 16
                                    anchors.bottomMargin: 16
                                    spacing: 0
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 12
                                        Glyph { d: win.traces.disque; tint: disque.modelData.systeme ? Theme.accentInk : win.inkSoft }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 2
                                            Label { text: disque.modelData.nom; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                            Label { visible: text !== ""; text: disque.modelData.modele; color: win.inkSoft; font.pixelSize: 12; Layout.fillWidth: true }
                                        }
                                        Bouton { visible: disque.modelData.amovible === true; texte: "Éjecter"; enabled: !win.occupe; onActive: backend.ejecter(disque.modelData.chemin) }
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
                                            color: disque.modelData.plein ? Theme.red : Theme.accent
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
                                            color: disque.modelData.plein ? Theme.red : win.ink
                                            Layout.alignment: Qt.AlignBaseline
                                        }
                                        Label {
                                            text: disque.modelData.mesure ? "sur " + disque.modelData.total : "cliquez pour l'ouvrir et voir la place libre"
                                            color: win.inkSoft
                                            Layout.fillWidth: true
                                            Layout.alignment: Qt.AlignBaseline
                                        }
                                        Label {
                                            visible: disque.modelData.mesure
                                            text: disque.modelData.pris + " utilisés"
                                            color: win.inkSoft
                                            Layout.alignment: Qt.AlignBaseline
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ---- un dossier : en-têtes de colonnes puis la liste, ou la grille de grandes icônes
            Item {
                id: dossierVue
                visible: !win.cepc
                anchors.top: gestes.bottom
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 12
                anchors.rightMargin: 6
                readonly property bool avecGenre: width >= 640
                readonly property bool avecDate: width >= 470
                readonly property real largeurDate: 142
                readonly property real largeurGenre: 190
                readonly property real largeurTaille: 86

                component Entete: Item {
                    id: entete
                    property string cle: ""
                    property string texte: ""
                    property bool aDroite: false
                    height: 30
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: entete.aDroite ? undefined : parent.left
                        anchors.right: entete.aDroite ? parent.right : undefined
                        anchors.leftMargin: 4; anchors.rightMargin: 12
                        text: entete.texte + (win.e.tri === entete.cle ? (win.e.inverse ? "  ↓" : "  ↑") : "")
                        font.pixelSize: 12
                        color: win.e.tri === entete.cle ? win.ink : zoneEntete.containsMouse ? win.ink : win.inkSoft
                    }
                    MouseArea { id: zoneEntete; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.trier(entete.cle) }
                }
                Row {
                    id: entetes
                    visible: win.e.vue === "details"
                    x: 12
                    width: parent.width - 30
                    height: visible ? 30 : 0
                    Entete { cle: "nom"; texte: "Nom"; width: parent.width - (dossierVue.avecDate ? dossierVue.largeurDate : 0) - (dossierVue.avecGenre ? dossierVue.largeurGenre : 0) - dossierVue.largeurTaille }
                    Entete { visible: dossierVue.avecDate; cle: "modifie"; texte: "Modifié le"; width: dossierVue.largeurDate }
                    Entete { visible: dossierVue.avecGenre; cle: "genre"; texte: "Type"; width: dossierVue.largeurGenre }
                    Entete { cle: "taille"; texte: "Taille"; aDroite: true; width: dossierVue.largeurTaille }
                }
                Rectangle { visible: entetes.visible; anchors.top: entetes.bottom; x: 12; width: parent.width - 30; height: 1; color: win.veil(0.07) }

                // fichiers lâchés dans le dossier ouvert, depuis une autre application ou un autre dossier
                DropArea {
                    id: depotDossier
                    anchors.fill: parent
                    keys: ["text/uri-list"]
                    onDropped: (drop) => { backend.deposer(drop.urls, ""); drop.accept(Qt.CopyAction) }
                }
                // clic dans le vide : plus rien de choisi ; clic droit : coller, nouveau dossier…
                MouseArea {
                    anchors.top: entetes.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onClicked: (mouse) => {
                        win.renomme = -1
                        backend.rienChoisir()
                        if (mouse.button === Qt.RightButton) { var p = mapToItem(null, mouse.x, mouse.y); menu.ouvrir(false, p.x, p.y) }
                    }
                }

                ListView {
                    id: liste
                    visible: win.e.vue === "details"
                    anchors.top: entetes.bottom
                    anchors.topMargin: 5
                    anchors.left: parent.left
                    anchors.right: parent.right
                    model: visible ? backend.entrees : null
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    interactive: contentHeight > height
                    // la liste s'arrête au dernier fichier : en dessous, le clic va au fond (désélection, menu)
                    height: Math.min(contentHeight, parent.height - entetes.height - 5)
                    Molette {}
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: Item {
                        id: ligne
                        required property int index
                        required property string nom
                        required property string chemin
                        required property bool dossier
                        required property string taille
                        required property string modifie
                        required property string genre
                        required property string famille
                        required property bool cache
                        required property bool choisi
                        width: liste.width - 12
                        height: 36
                        // ce par quoi on attrape la ligne pour l'emporter : son pictogramme et son nom (toute la colonne
                        // pendant qu'on la renomme). Ailleurs sur la ligne, la souris trace un cadre de sélection.
                        function prise(x, y) {
                            if (win.renomme === index) return x < 12 + colonneNom.width
                            return x >= 6 && x <= 12 + picto.width + 12 + Math.min(nomLigne.implicitWidth, nomLigne.width) + 10
                        }
                        Rectangle {
                            anchors.fill: parent
                            anchors.rightMargin: 6
                            radius: 9
                            color: depotLigne.containsDrag ? Theme.teinte(Theme.accent, 0.3) : ligne.choisi ? Theme.teinte(Theme.accent, zoneLigne.containsMouse ? 0.2 : 0.15) : zoneLigne.containsMouse ? win.veil(0.055) : "transparent"
                        }
                        DropArea {
                            id: depotLigne
                            anchors.fill: parent
                            enabled: ligne.dossier
                            keys: ["text/uri-list"]
                            onDropped: (drop) => { backend.deposer(drop.urls, ligne.chemin); drop.accept(Qt.CopyAction) }
                        }
                        MouseArea {
                            id: zoneLigne
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            // Glisser : on emporte ce qui est choisi. Un appui sur une entrée déjà choisie
                            // garde donc la sélection ; elle ne se réduit à cette entrée qu'au relâcher.
                            property point appui: Qt.point(0, 0)
                            property bool enAttente: false
                            property bool parti: false
                            onPressed: (mouse) => {
                                win.renomme = -1
                                win.courant = ligne.index
                                appui = Qt.point(mouse.x, mouse.y)
                                parti = false
                                enAttente = false
                                if (mouse.button === Qt.RightButton) backend.choisirPourMenu(ligne.index)
                                else if (ligne.choisi && !(mouse.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))) enAttente = true
                                else backend.choisir(ligne.index, mouse.modifiers & Qt.ControlModifier, mouse.modifiers & Qt.ShiftModifier)
                            }
                            onPositionChanged: (mouse) => {
                                if (!(mouse.buttons & Qt.LeftButton) || parti) return
                                if (Math.abs(mouse.x - appui.x) + Math.abs(mouse.y - appui.y) < 12) return
                                parti = true
                                enAttente = false
                                Qt.callLater(backend.glisser)
                            }
                            onClicked: (mouse) => {
                                if (mouse.button === Qt.RightButton) { var p = mapToItem(null, mouse.x, mouse.y); menu.ouvrir(true, p.x, p.y) }
                                else if (enAttente) backend.choisir(ligne.index, false, false)
                                enAttente = false
                            }
                            onDoubleClicked: (mouse) => { if (mouse.button === Qt.LeftButton) backend.ouvrir(ligne.index) }
                        }
                        Row {
                            x: 12
                            width: parent.width - 18
                            height: parent.height
                            opacity: ligne.cache ? 0.55 : 1
                            Item {
                                id: colonneNom
                                width: parent.width - (dossierVue.avecDate ? dossierVue.largeurDate : 0) - (dossierVue.avecGenre ? dossierVue.largeurGenre : 0) - dossierVue.largeurTaille
                                height: parent.height
                                Glyph { id: picto; anchors.verticalCenter: parent.verticalCenter; d: win.traces[ligne.famille] || win.traces.fichier; tint: ligne.dossier ? Theme.accentInk : win.inkSoft }
                                Label {
                                    id: nomLigne
                                    visible: win.renomme !== ligne.index
                                    anchors.left: picto.right; anchors.leftMargin: 12
                                    anchors.right: parent.right; anchors.rightMargin: 14
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: ligne.nom
                                    font.pixelSize: 14
                                }
                                Loader {
                                    // rang -1 : la ligne est en cours de fabrication ; sans ce garde-fou elle créait un champ
                                    // de saisie d'un instant qui prenait le clavier (au filtre, au nouveau dossier)
                                    active: ligne.index >= 0 && win.renomme === ligne.index
                                    anchors.left: picto.right; anchors.leftMargin: 6
                                    anchors.right: parent.right; anchors.rightMargin: 14
                                    anchors.verticalCenter: parent.verticalCenter
                                    sourceComponent: ChampNom { rang: ligne.index; depart: ligne.nom }
                                }
                            }
                            Label { visible: dossierVue.avecDate; width: dossierVue.largeurDate; anchors.verticalCenter: parent.verticalCenter; text: ligne.modifie; color: win.inkSoft; leftPadding: 4 }
                            Label { visible: dossierVue.avecGenre; width: dossierVue.largeurGenre; anchors.verticalCenter: parent.verticalCenter; text: ligne.genre; color: win.inkSoft; leftPadding: 4; rightPadding: 10 }
                            Label { width: dossierVue.largeurTaille; anchors.verticalCenter: parent.verticalCenter; text: ligne.taille; color: win.inkSoft; horizontalAlignment: Text.AlignRight; rightPadding: 12 }
                        }
                    }
                }

                GridView {
                    id: grille
                    visible: win.e.vue === "icones"
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 6
                    height: Math.min(contentHeight, parent.height)
                    model: visible ? backend.entrees : null
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    interactive: contentHeight > height
                    readonly property int colonnes: Math.max(2, Math.floor((width - 12) / 132))
                    cellWidth: Math.floor((width - 12) / colonnes)
                    cellHeight: 136
                    Molette {}
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: Item {
                        id: tuileFichier
                        required property int index
                        required property string nom
                        required property string chemin
                        required property bool dossier
                        required property string famille
                        required property bool image
                        required property bool cache
                        required property bool choisi
                        width: grille.cellWidth
                        height: grille.cellHeight
                        // ce par quoi on attrape la tuile : son image et son nom ; autour, la souris trace un cadre
                        function prise(x, y) {
                            if (win.renomme === index) return y >= visuel.y - 4
                            var demi = Math.max(visuel.width, Math.min(nomTuile.contentWidth, nomTuile.width)) / 2 + 8
                            return Math.abs(x - width / 2) <= demi && y >= visuel.y - 4 && y <= nomTuile.y + nomTuile.contentHeight + 6
                        }
                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 4
                            radius: 12
                            color: depotTuile.containsDrag ? Theme.teinte(Theme.accent, 0.3) : tuileFichier.choisi ? Theme.teinte(Theme.accent, zoneTuileFichier.containsMouse ? 0.2 : 0.15) : zoneTuileFichier.containsMouse ? win.veil(0.055) : "transparent"
                        }
                        DropArea {
                            id: depotTuile
                            anchors.fill: parent
                            anchors.margins: 4
                            enabled: tuileFichier.dossier
                            keys: ["text/uri-list"]
                            onDropped: (drop) => { backend.deposer(drop.urls, tuileFichier.chemin); drop.accept(Qt.CopyAction) }
                        }
                        MouseArea {
                            id: zoneTuileFichier
                            anchors.fill: parent
                            anchors.margins: 4
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            // Glisser : on emporte ce qui est choisi. Un appui sur une entrée déjà choisie
                            // garde donc la sélection ; elle ne se réduit à cette entrée qu'au relâcher.
                            property point appui: Qt.point(0, 0)
                            property bool enAttente: false
                            property bool parti: false
                            onPressed: (mouse) => {
                                win.renomme = -1
                                win.courant = tuileFichier.index
                                appui = Qt.point(mouse.x, mouse.y)
                                parti = false
                                enAttente = false
                                if (mouse.button === Qt.RightButton) backend.choisirPourMenu(tuileFichier.index)
                                else if (tuileFichier.choisi && !(mouse.modifiers & (Qt.ControlModifier | Qt.ShiftModifier))) enAttente = true
                                else backend.choisir(tuileFichier.index, mouse.modifiers & Qt.ControlModifier, mouse.modifiers & Qt.ShiftModifier)
                            }
                            onPositionChanged: (mouse) => {
                                if (!(mouse.buttons & Qt.LeftButton) || parti) return
                                if (Math.abs(mouse.x - appui.x) + Math.abs(mouse.y - appui.y) < 12) return
                                parti = true
                                enAttente = false
                                Qt.callLater(backend.glisser)
                            }
                            onClicked: (mouse) => {
                                if (mouse.button === Qt.RightButton) { var p = mapToItem(null, mouse.x, mouse.y); menu.ouvrir(true, p.x, p.y) }
                                else if (enAttente) backend.choisir(tuileFichier.index, false, false)
                                enAttente = false
                            }
                            onDoubleClicked: (mouse) => { if (mouse.button === Qt.LeftButton) backend.ouvrir(tuileFichier.index) }
                        }
                        Item {
                            id: visuel
                            y: 14
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 88; height: 64
                            opacity: tuileFichier.cache ? 0.55 : 1
                            Glyph {
                                visible: apercu.status !== Image.Ready
                                anchors.centerIn: parent
                                taille: 52
                                d: win.traces[tuileFichier.famille] || win.traces.fichier
                                tint: tuileFichier.dossier ? Theme.accentInk : win.inkSoft
                            }
                            // une image se montre elle-même, en petit
                            Image {
                                id: apercu
                                anchors.centerIn: parent
                                width: 88; height: 64
                                source: tuileFichier.image ? "file://" + encodeURI(tuileFichier.chemin).replace(/#/g, "%23").replace(/\?/g, "%3F") : ""
                                sourceSize: Qt.size(176, 128)
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                                cache: false
                                smooth: true
                            }
                        }
                        Label {
                            id: nomTuile
                            visible: win.renomme !== tuileFichier.index
                            anchors.top: visuel.bottom; anchors.topMargin: 8
                            x: 10; width: parent.width - 20
                            text: tuileFichier.nom
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            font.pixelSize: 12
                        }
                        Loader {
                            active: tuileFichier.index >= 0 && win.renomme === tuileFichier.index
                            anchors.top: visuel.bottom; anchors.topMargin: 6
                            x: 8; width: parent.width - 16
                            sourceComponent: ChampNom { rang: tuileFichier.index; depart: tuileFichier.nom; horizontalAlignment: Text.AlignHCenter }
                        }
                    }
                }

                // ---- le cadre de sélection : on appuie hors d'un nom ou d'une image, on tire, tout ce que le cadre
                // touche est choisi (avec Ctrl, en plus de ce qui l'était). Sans tirer, c'est un clic ordinaire.
                // Posé au-dessus des vues : il laisse passer aux lignes ce qui les concerne (prise, clic droit, molette).
                MouseArea {
                    id: cadre
                    readonly property Item v: win.e.vue === "icones" ? grille : liste
                    visible: backend.plusieurs && !win.e.chargement
                    // il déborde sur les marges du volet : on peut partir du bord, à gauche des pictogrammes comme à droite
                    x: -dossierVue.anchors.leftMargin
                    y: v.y
                    width: parent.width + dossierVue.anchors.leftMargin + dossierVue.anchors.rightMargin
                    height: parent.height - v.y
                    acceptedButtons: Qt.LeftButton
                    preventStealing: true
                    property bool trace: false                // le cadre est en cours
                    property point depart: Qt.point(0, 0)     // où l'on a appuyé, dans le contenu (il défile avec lui)
                    property point ici: Qt.point(0, 0)        // où est la souris, dans la vue
                    property point appui: Qt.point(0, 0)
                    property int sur: -1                      // l'entrée sous l'appui, ou -1
                    property bool garder: false               // Ctrl était tenu à l'appui : le cadre ajoute
                    readonly property point debut: { v.contentY; v.contentX; return v.contentItem.mapToItem(cadre, depart.x, depart.y) }

                    function rangEn(x, y) {
                        var c = cadre.mapToItem(v.contentItem, x, y)
                        return v.indexAt(c.x, c.y)
                    }
                    function touches() {
                        var a = depart, b = cadre.mapToItem(v.contentItem, ici.x, ici.y)
                        var x1 = Math.min(a.x, b.x), x2 = Math.max(a.x, b.x), y1 = Math.min(a.y, b.y), y2 = Math.max(a.y, b.y)
                        var n = win.e.compte, pris = []
                        if (win.e.vue === "icones") {
                            var cw = grille.cellWidth, ch = grille.cellHeight, cols = grille.colonnes
                            var r1 = Math.max(0, Math.floor((y1 - ch + 4) / ch) + 1), r2 = Math.floor((y2 - 4) / ch)
                            var c1 = Math.max(0, Math.floor((x1 - cw + 4) / cw) + 1), c2 = Math.min(cols - 1, Math.floor((x2 - 4) / cw))
                            for (var r = r1; r <= r2; r++)
                                for (var c = c1; c <= c2; c++)
                                    if (r * cols + c < n) pris.push(r * cols + c)
                        } else if (x1 <= liste.width - 18) {
                            var h = 36
                            for (var i = Math.max(0, Math.floor(y1 / h)); i <= Math.min(n - 1, Math.floor(y2 / h)); i++) pris.push(i)
                        }
                        return pris
                    }
                    onPressed: (mouse) => {
                        // la barre de défilement, quand il y en a une, reste à elle
                        var bord = cadre.mapToItem(v, mouse.x, mouse.y).x
                        if (v.interactive && bord > v.width - 14 && bord <= v.width) { mouse.accepted = false; return }
                        var i = rangEn(mouse.x, mouse.y)
                        var item = i >= 0 ? v.itemAtIndex(i) : null
                        if (item) {
                            var p = cadre.mapToItem(item, mouse.x, mouse.y)
                            if (item.prise(p.x, p.y)) { mouse.accepted = false; return }      // à la ligne de jouer
                        }
                        if (win.renomme >= 0) dossierVue.forceActiveFocus()      // le nom en saisie est validé
                        sur = i
                        garder = (mouse.modifiers & Qt.ControlModifier) !== 0
                        trace = false
                        appui = Qt.point(mouse.x, mouse.y)
                        ici = appui
                        depart = cadre.mapToItem(v.contentItem, mouse.x, mouse.y)
                    }
                    onPositionChanged: (mouse) => {
                        if (!pressed) return
                        ici = Qt.point(Math.max(0, Math.min(width, mouse.x)), mouse.y)
                        if (!trace) {
                            if (Math.abs(mouse.x - appui.x) + Math.abs(mouse.y - appui.y) < 6) return
                            trace = true
                            backend.cadreDebut(garder || (mouse.modifiers & Qt.ControlModifier) !== 0)
                        }
                        backend.cadre(touches())
                    }
                    onReleased: (mouse) => {
                        if (trace) { trace = false; return }
                        // pas de cadre : un clic. Sur une ligne, il la choisit ; dans le vide, plus rien n'est choisi.
                        win.renomme = -1
                        if (sur >= 0) { win.courant = sur; backend.choisir(sur, mouse.modifiers & Qt.ControlModifier, mouse.modifiers & Qt.ShiftModifier) }
                        else backend.rienChoisir()
                    }
                    onCanceled: trace = false
                    onDoubleClicked: (mouse) => { if (sur >= 0 && rangEn(mouse.x, mouse.y) === sur) backend.ouvrir(sur) }
                    // la souris au bord pendant le tracé : la vue défile, le cadre suit
                    Timer {
                        interval: 30; repeat: true
                        running: cadre.trace && (cadre.ici.y < 12 || cadre.ici.y > cadre.v.height - 12)
                        onTriggered: {
                            var v = cadre.v, haut = v.originY, bas = Math.max(haut, v.originY + v.contentHeight - v.height)
                            var pas = cadre.ici.y < 12 ? -Math.min(28, 6 + (12 - cadre.ici.y) / 3) : Math.min(28, 6 + (cadre.ici.y - v.height + 12) / 3)
                            var y = Math.max(haut, Math.min(bas, v.contentY + pas))
                            if (y !== v.contentY) { v.contentY = y; backend.cadre(cadre.touches()) }
                        }
                    }
                    Rectangle {
                        objectName: "cadreSelection"
                        visible: cadre.trace
                        x: Math.min(cadre.debut.x, cadre.ici.x)
                        y: Math.max(-1, Math.min(cadre.debut.y, cadre.ici.y))
                        width: Math.abs(cadre.ici.x - cadre.debut.x)
                        height: Math.min(cadre.height + 1, Math.max(cadre.debut.y, cadre.ici.y)) - y
                        radius: 4
                        color: Theme.teinte(Theme.accent, 0.14)
                        border.width: 1
                        border.color: Theme.teinte(Theme.accentInk, 0.75)
                    }
                }

                Label {
                    visible: win.e.compte === 0 && !win.e.chargement
                    anchors.centerIn: parent
                    text: win.e.erreur !== "" ? win.e.erreur : win.e.filtre !== "" ? "Rien ne correspond à « " + win.e.filtre + " » dans ce dossier." : win.corbeille ? "La corbeille est vide." : "Ce dossier est vide."
                    color: win.inkSoft
                    font.pixelSize: 14
                }
                // le clavier : flèches, Entrée
                Keys.onUpPressed: (event) => win.deplacer(win.e.vue === "icones" ? -grille.colonnes : -1, event.modifiers & Qt.ShiftModifier)
                Keys.onDownPressed: (event) => win.deplacer(win.e.vue === "icones" ? grille.colonnes : 1, event.modifiers & Qt.ShiftModifier)
                Keys.onLeftPressed: (event) => { if (win.e.vue === "icones") win.deplacer(-1, event.modifiers & Qt.ShiftModifier) }
                Keys.onRightPressed: (event) => { if (win.e.vue === "icones") win.deplacer(1, event.modifiers & Qt.ShiftModifier) }
                Keys.onReturnPressed: { if (win.courant >= 0 && win.renomme < 0) backend.ouvrir(win.courant) }
                focus: true
            }
        }

        // ------------------------------------------------------------ choisir un fichier : nom, types acceptés, boutons
        Item {
            id: barreChoix
            visible: win.c.actif
            anchors.bottom: bas.top
            anchors.left: colonne.right
            anchors.right: parent.right
            height: 60
            Rectangle { anchors.top: parent.top; x: 13; width: parent.width - 26; height: 1; color: win.veil(0.06) }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 26
                anchors.rightMargin: 20
                spacing: 10
                Label { visible: win.c.mode === "enregistrer"; text: "Nom"; color: win.inkSoft }
                TextField {
                    id: nomFichier
                    visible: win.c.mode === "enregistrer"
                    Layout.fillWidth: true
                    implicitHeight: 34
                    text: win.c.nom
                    font.family: "Inter"; font.pixelSize: 13
                    color: win.ink
                    selectionColor: Theme.accent
                    selectedTextColor: Theme.surAccent
                    leftPadding: 10; rightPadding: 10
                    background: Rectangle { radius: Theme.rayonBouton; color: win.veil(0.06); border.width: 1; border.color: nomFichier.activeFocus ? Theme.accentInk : win.veil(0.1) }
                    onAccepted: win.valider()
                    Component.onCompleted: if (visible) { forceActiveFocus(); var p = text.lastIndexOf("."); select(0, p > 0 ? p : text.length) }
                }
                Label {
                    visible: win.c.mode !== "enregistrer"
                    Layout.fillWidth: true
                    elide: Text.ElideMiddle
                    color: win.inkSoft
                    text: win.c.mode === "dossier" ? (win.cepc || win.corbeille ? "Ouvrez le dossier voulu" : "Dossier : " + backend.titre)
                        : win.e.choisis > 0 ? win.e.choisis + (win.e.choisis > 1 ? " fichiers choisis" : " fichier choisi") : "Choisissez un fichier"
                }
                Bouton {
                    id: boutonFiltres
                    visible: win.c.filtres.length > 0
                    texte: (win.c.filtres[backend.choixFiltre] || "") + (win.c.filtres.length > 1 ? "  ▾" : "")
                    Layout.maximumWidth: 260
                    enabled: win.c.filtres.length > 1
                    opacity: 1
                    onActive: { var p = boutonFiltres.mapToItem(null, 0, 0); menuFiltres.x = p.x; menuFiltres.y = p.y - menuFiltres.implicitHeight - 6; menuFiltres.open() }
                }
                Bouton { texte: "Annuler"; onActive: backend.annulerChoix() }
                Bouton { texte: win.c.accepter; principal: true; onActive: win.valider() }
            }
        }

        // ------------------------------------------------------------ bas : compte, messages, copie en cours, place du disque
        Item {
            id: bas
            anchors.bottom: parent.bottom
            anchors.left: colonne.right
            anchors.right: parent.right
            height: 40
            Rectangle { anchors.top: parent.top; x: 13; width: parent.width - 26; height: 1; color: win.veil(0.06) }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 26
                anchors.rightMargin: 20
                spacing: 14
                Label {
                    text: win.occupe ? backend.travail.texte : backend.avis !== "" ? backend.avis : win.cepc ? ""
                        : win.archive && win.e.choisis === 0 && backend.archive.resume !== "" ? "Archive  ·  " + backend.archive.resume : win.e.texte
                    color: !win.occupe && backend.avis !== "" ? win.ink : win.inkSoft
                    font.pixelSize: 12
                    Layout.fillWidth: true
                }
                Rectangle {
                    visible: win.occupe && backend.travail.ratio >= 0
                    implicitWidth: 180; implicitHeight: 6; radius: 3
                    color: win.veil(0.1)
                    Rectangle { width: Math.max(6, parent.width * backend.travail.ratio); height: 6; radius: 3; color: Theme.accent }
                }
                Bouton { visible: win.occupe && backend.travail.ratio >= 0; texte: "Arrêter"; implicitHeight: 26; onActive: backend.arreter() }
                Label { visible: !win.occupe && backend.place.texte !== undefined; text: backend.place.texte || ""; color: backend.place.plein ? Theme.red : win.inkSoft; font.pixelSize: 12 }
                Rectangle {
                    visible: !win.occupe && backend.place.texte !== undefined
                    implicitWidth: 110; implicitHeight: 6; radius: 3
                    color: win.veil(0.1)
                    Rectangle { width: Math.max(6, parent.width * (backend.place.ratio || 0)); height: 6; radius: 3; color: backend.place.plein ? Theme.red : Theme.accent }
                }
            }
        }
    }

    Bords {}
}
