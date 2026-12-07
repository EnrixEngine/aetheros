// Le panneau du menu AetherOS (touche Windows).
// Accueil : la recherche, les applications épinglées en grille, les plus utilisées, puis le compte,
// les Paramètres et l'arrêt. « Toutes les applications » glisse à la place de l'accueil, rangées par
// lettre. Taper cherche tout de suite. Un clic droit sur une application : l'épingler ou la détacher.
// Il ne connaît que ce qu'on lui donne (modèles de Plasma, session) : main.qml fait le lien.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore

FocusScope {
    id: panneau

    required property var epinglees       // modèle des favoris du menu : les applications épinglées
    required property var utilisees       // modèle des applications les plus utilisées (peut être nul)
    required property var toutes          // modèle de toutes les applications, par ordre alphabétique (peut être nul)
    required property var runner          // Kicker.RunnerModel : la recherche
    required property var session         // SessionManagement : verrouiller, veille, arrêt
    property string personne: ""          // le nom affiché du compte
    property bool ouvert: true            // le menu est déplié à l'écran
    signal fermer()
    signal lancer(string commande)

    // Charte AetherOS (commun/AetherOS/Theme.qml) : Electric Cyan, coins concentriques
    readonly property bool sombre: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color cyan: "#00C2FF"
    readonly property color cyanEncre: sombre ? "#7BEFFF" : "#007EA7"
    readonly property color encre: Kirigami.Theme.textColor
    readonly property real rayon: 12
    readonly property int duree: 220
    function voile(a) { return Qt.rgba(encre.r, encre.g, encre.b, a) }
    function ton(a) { return Qt.rgba(cyan.r, cyan.g, cyan.b, a) }

    property string vue: "accueil"        // accueil | toutes
    property string recherche: ""
    Layout.minimumWidth: 600
    Layout.preferredWidth: 640
    Layout.maximumWidth: 720
    Layout.minimumHeight: 560
    Layout.preferredHeight: 680
    Layout.maximumHeight: 760

    readonly property bool cherche: panneau.recherche.length > 0
    readonly property var resultats: cherche && panneau.runner && panneau.runner.count > 0 ? panneau.runner.modelForRow(0) : null
    property int courant: 0

    // dernière ligne de la recherche : la même, dans le Magasin (ce qui n'est pas encore installé)
    readonly property int nombre: resultats ? resultats.count : 0
    function magasin() {
        // le texte part dans une commande : entre apostrophes, les siennes échappées
        panneau.lancer("aetheros-magasin 'chercher:" + panneau.recherche.replace(/'/g, "'\\''") + "'")
    }
    function ouvrirCourant() {
        if (!cherche) return
        if (courant < nombre) {
            resultats.trigger(courant, "", null)
            panneau.fermer()
        } else {
            magasin()
        }
    }
    function ouvrir(modele, rang) {
        if (!modele) return
        modele.trigger(rang, "", null)
        panneau.fermer()
    }
    onOuvertChanged: {
        saisie.text = ""
        courant = 0
        vue = "accueil"
        choix.fermer()
        if (ouvert) saisie.forceActiveFocus()
    }
    Component.onCompleted: saisie.forceActiveFocus()
    Keys.onEscapePressed: {
        if (choix.visible) choix.fermer()
        else if (cherche) saisie.text = ""
        else if (vue !== "accueil") vue = "accueil"
        else panneau.fermer()
    }

    // ---- épingler : les favoris du menu de Plasma
    function epinglee(ident) {
        try { return !!ident && !!panneau.epinglees && panneau.epinglees.isFavorite(ident) } catch (e) { return false }
    }
    function epingler(ident, oui) {
        try {
            if (oui) panneau.epinglees.addFavorite(ident, -1)
            else panneau.epinglees.removeFavorite(ident)
        } catch (e) {}
    }

    // la molette : un cran fait avancer d'un vrai pas, lissé (comme commun/AetherOS/Molette.qml)
    component Molette: WheelHandler {
        id: molette
        readonly property Flickable cible: parent instanceof Flickable ? parent : parent.parent
        property real but: 0
        target: null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: (event) => {
            const debut = cible.originY
            const fin = Math.max(debut, cible.originY + cible.contentHeight - cible.height)
            if (event.phase !== Qt.NoScrollPhase) {     // pavé tactile : au pixel près
                glisse.stop()
                cible.contentY = Math.max(debut, Math.min(fin, cible.contentY - event.pixelDelta.y))
                return
            }
            but = Math.max(debut, Math.min(fin, (glisse.running ? but : cible.contentY) - event.angleDelta.y / 120 * 126))
            glisse.to = but
            glisse.restart()
        }
        property NumberAnimation glisse: NumberAnimation { target: molette.cible; property: "contentY"; duration: 200; easing.type: Easing.OutCubic }
    }

    component Titre: Text {
        color: panneau.encre; opacity: 0.6
        font.family: "Inter"; font.pixelSize: 11; font.weight: Font.DemiBold
        font.letterSpacing: 1.4; font.capitalization: Font.AllUppercase
    }

    // une ligne : icône, nom, et ce qu'on met à droite
    component Ligne: MouseArea {
        id: ligne
        property var icone: ""
        property string texte: ""
        property string detail: ""
        property bool active: false
        property int cote: 28              // taille de l'icône
        property string ident: ""          // identifiant de favori : donne le clic droit « épingler »
        property var modele: null
        property int rang: -1
        height: detail !== "" ? 48 : 42
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        activeFocusOnTab: true
        Accessible.role: Accessible.MenuItem
        Accessible.name: texte
        Keys.onReturnPressed: declenche()
        signal declenche()
        onClicked: (mouse) => {
            if (mouse.button === Qt.RightButton) { if (ident !== "") choix.ouvrirPour(ligne, mouse.x, mouse.y) }
            else declenche()
        }
        Rectangle {
            anchors.fill: parent
            radius: panneau.rayon
            color: ligne.active ? panneau.ton(panneau.sombre ? 0.14 : 0.12)
                 : panneau.voile(ligne.pressed ? 0.11 : (ligne.containsMouse || ligne.activeFocus ? 0.07 : 0))
            border.width: ligne.active ? 1 : 0
            border.color: panneau.ton(0.42)
            Behavior on color { ColorAnimation { duration: 110 } }
        }
        Kirigami.Icon {
            id: image
            x: 10
            anchors.verticalCenter: parent.verticalCenter
            width: ligne.cote; height: width
            source: ligne.icone
        }
        Column {
            anchors.left: image.right; anchors.leftMargin: 12
            anchors.right: parent.right; anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            spacing: 1
            Text {
                width: parent.width
                text: ligne.texte
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: ligne.active ? panneau.cyanEncre : panneau.encre
                font.family: "Inter"; font.pixelSize: 14
                font.weight: ligne.active ? Font.DemiBold : Font.Medium
            }
            Text {
                visible: ligne.detail !== ""
                width: parent.width
                text: ligne.detail
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: panneau.encre; opacity: 0.6
                font.family: "Inter"; font.pixelSize: 12
            }
        }
    }

    // une tuile de la grille : grande icône, nom dessous
    component Tuile: MouseArea {
        id: tuile
        property var icone: ""
        property string texte: ""
        property string ident: ""
        property var modele: null
        property int rang: -1
        signal declenche()
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        activeFocusOnTab: true
        Accessible.role: Accessible.MenuItem
        Accessible.name: texte
        Keys.onReturnPressed: declenche()
        onClicked: (mouse) => {
            if (mouse.button === Qt.RightButton) { if (ident !== "") choix.ouvrirPour(tuile, mouse.x, mouse.y) }
            else declenche()
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 3
            radius: panneau.rayon
            color: panneau.voile(tuile.pressed ? 0.12 : (tuile.containsMouse || tuile.activeFocus ? 0.08 : 0))
            border.width: tuile.activeFocus ? 1 : 0
            border.color: panneau.ton(0.6)
            Behavior on color { ColorAnimation { duration: 110 } }
        }
        Kirigami.Icon {
            id: logo
            anchors.horizontalCenter: parent.horizontalCenter
            y: 12
            width: 40; height: 40
            source: tuile.icone
            scale: tuile.pressed ? 0.92 : (tuile.containsMouse ? 1.06 : 1)
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutBack } }
        }
        Text {
            anchors.top: logo.bottom; anchors.topMargin: 7
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 10
            horizontalAlignment: Text.AlignHCenter
            text: tuile.texte
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            lineHeight: 0.95
            color: panneau.encre
            font.family: "Inter"; font.pixelSize: 12; font.weight: Font.Medium
        }
    }

    // un bouton rond du bas (verrouiller, veille, redémarrer, éteindre)
    component Rond: MouseArea {
        id: rond
        property string icone: ""
        property string nom: ""
        Layout.preferredWidth: 38
        Layout.preferredHeight: 38
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: nom
        Keys.onReturnPressed: clicked(null)
        Rectangle {
            anchors.fill: parent
            radius: panneau.rayon
            color: panneau.voile(rond.pressed ? 0.12 : (rond.containsMouse || rond.activeFocus ? 0.08 : 0))
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: 18; height: 18
            source: rond.icone
            color: panneau.encre; isMask: true
        }
        PlasmaCore.ToolTipArea { anchors.fill: parent; mainText: rond.nom }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        // ---- recherche
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            radius: 22
            color: panneau.voile(saisie.activeFocus ? 0.085 : 0.055)
            border.width: 1
            border.color: saisie.activeFocus ? panneau.ton(0.7) : panneau.voile(0.1)
            Behavior on border.color { ColorAnimation { duration: 110 } }
            Kirigami.Icon {
                id: loupe
                x: 16
                anchors.verticalCenter: parent.verticalCenter
                width: 18; height: 18
                source: "search-symbolic"
                color: panneau.encre; isMask: true; opacity: 0.7
            }
            Text {
                anchors.left: saisie.left
                anchors.verticalCenter: parent.verticalCenter
                visible: saisie.text.length === 0
                text: "Rechercher une application, un réglage"
                color: panneau.encre; opacity: 0.55
                font.family: "Inter"; font.pixelSize: 14
            }
            TextInput {
                id: saisie
                objectName: "saisie"
                focus: true
                anchors.left: loupe.right; anchors.leftMargin: 10
                anchors.right: parent.right; anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                clip: true
                color: panneau.encre
                selectionColor: panneau.ton(0.45)
                selectedTextColor: panneau.encre
                font.family: "Inter"; font.pixelSize: 14
                onTextChanged: { panneau.recherche = text; panneau.runner.query = text; panneau.courant = 0 }
                onAccepted: panneau.ouvrirCourant()
                Keys.onDownPressed: panneau.courant = Math.min(panneau.courant + 1, panneau.nombre)
                Keys.onUpPressed: panneau.courant = Math.max(panneau.courant - 1, 0)
            }
        }

        // ---- le milieu : la recherche, l'accueil ou toutes les applications
        Item {
            id: milieu
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            // résultats de la recherche
            ColumnLayout {
                anchors.fill: parent
                visible: panneau.cherche
                spacing: 4
                ListView {
                    id: trouves
                    objectName: "trouves"
                    Molette {}
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 2
                    boundsBehavior: Flickable.StopAtBounds
                    model: panneau.resultats
                    currentIndex: panneau.courant
                    delegate: Ligne {
                        required property int index
                        required property var model
                        width: ListView.view.width
                        icone: model.decoration
                        texte: model.display ?? ""
                        detail: model.description ?? ""
                        active: index === panneau.courant
                        onDeclenche: { panneau.resultats.trigger(index, "", null); panneau.fermer() }
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: trouves.count === 0 && panneau.runner && !panneau.runner.querying
                        text: "Pas installé sur ce PC"
                        color: panneau.encre; opacity: 0.6
                        font.family: "Inter"; font.pixelSize: 14
                    }
                }
                Ligne {
                    Layout.fillWidth: true
                    icone: "aetheros-magasin"
                    texte: "Chercher « " + panneau.recherche + " » dans le Magasin"
                    detail: "Pour l'installer"
                    active: panneau.courant >= panneau.nombre
                    onDeclenche: panneau.magasin()
                }
            }

            // l'accueil : épinglées, puis les plus utilisées
            Flickable {
                id: accueil
                objectName: "accueil"
                Molette {}
                width: parent.width; height: parent.height
                visible: !panneau.cherche && opacity > 0
                opacity: panneau.vue === "accueil" ? 1 : 0
                x: panneau.vue === "accueil" ? 0 : -40
                Behavior on opacity { NumberAnimation { duration: panneau.duree } }
                Behavior on x { NumberAnimation { duration: panneau.duree; easing.type: Easing.OutCubic } }
                contentHeight: pageAccueil.height
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                Column {
                    id: pageAccueil
                    width: accueil.width
                    spacing: 6
                    Item {
                        width: parent.width; height: 30
                        Titre { x: 8; anchors.verticalCenter: parent.verticalCenter; text: "Épinglées" }
                        MouseArea {
                            id: versToutes
                            objectName: "versToutes"
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            width: libelleToutes.implicitWidth + 40; height: 30
                            visible: !!panneau.toutes
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: "Toutes les applications"
                            onClicked: panneau.vue = "toutes"
                            Keys.onReturnPressed: panneau.vue = "toutes"
                            Rectangle { anchors.fill: parent; radius: 15; color: panneau.voile(versToutes.pressed ? 0.13 : versToutes.containsMouse || versToutes.activeFocus ? 0.10 : 0.06); border.width: 1; border.color: panneau.voile(0.08) }
                            Text { id: libelleToutes; x: 14; anchors.verticalCenter: parent.verticalCenter; text: "Toutes les applications"; color: panneau.encre; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold }
                            Kirigami.Icon { anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; source: "go-next-symbolic"; color: panneau.encre; isMask: true; opacity: 0.8 }
                        }
                    }
                    Grid {
                        id: grille
                        objectName: "epinglees"
                        width: parent.width
                        columns: 6
                        readonly property real pas: Math.floor(width / columns)
                        Repeater {
                            model: panneau.epinglees
                            delegate: Tuile {
                                required property int index
                                required property var model
                                width: grille.pas; height: 96
                                visible: index < 18 && model.isSeparator !== true
                                icone: model.decoration
                                texte: model.display ?? ""
                                ident: model.favoriteId ?? ""
                                modele: panneau.epinglees
                                rang: index
                                onDeclenche: panneau.ouvrir(panneau.epinglees, index)
                            }
                        }
                    }
                    Text {
                        visible: !panneau.epinglees || panneau.epinglees.count === 0
                        x: 8; width: parent.width - 16
                        wrapMode: Text.Wrap
                        text: "Aucune application épinglée. Clic droit sur une application, puis « Épingler au menu »."
                        color: panneau.encre; opacity: 0.6
                        font.family: "Inter"; font.pixelSize: 13
                    }
                    Item { width: 1; height: 6 }
                    Titre { x: 8; visible: frequentes.count > 0; text: "Les plus utilisées" }
                    Grid {
                        id: grilleFrequentes
                        objectName: "utilisees"
                        width: parent.width
                        columns: 2
                        columnSpacing: 6
                        rowSpacing: 2
                        Repeater {
                            id: frequentes
                            model: panneau.utilisees
                            delegate: Ligne {
                                required property int index
                                required property var model
                                width: (grilleFrequentes.width - grilleFrequentes.columnSpacing) / 2
                                visible: index < 6 && model.isSeparator !== true
                                cote: 30
                                icone: model.decoration
                                texte: model.display ?? ""
                                ident: model.favoriteId ?? ""
                                modele: panneau.utilisees
                                rang: index
                                onDeclenche: panneau.ouvrir(panneau.utilisees, index)
                            }
                        }
                    }
                }
            }

            // toutes les applications, par lettre
            Item {
                id: pageToutes
                width: parent.width; height: parent.height
                visible: !panneau.cherche && opacity > 0
                opacity: panneau.vue === "toutes" ? 1 : 0
                x: panneau.vue === "toutes" ? 0 : 40
                Behavior on opacity { NumberAnimation { duration: panneau.duree } }
                Behavior on x { NumberAnimation { duration: panneau.duree; easing.type: Easing.OutCubic } }
                Item {
                    id: enteteToutes
                    width: parent.width; height: 30
                    MouseArea {
                        id: retour
                        objectName: "retour"
                        width: libelleRetour.implicitWidth + 40; height: 30
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: "Retour"
                        onClicked: panneau.vue = "accueil"
                        Keys.onReturnPressed: panneau.vue = "accueil"
                        Rectangle { anchors.fill: parent; radius: 15; color: panneau.voile(retour.pressed ? 0.13 : retour.containsMouse || retour.activeFocus ? 0.10 : 0.06); border.width: 1; border.color: panneau.voile(0.08) }
                        Kirigami.Icon { x: 8; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; source: "go-previous-symbolic"; color: panneau.encre; isMask: true; opacity: 0.8 }
                        Text { id: libelleRetour; x: 26; anchors.verticalCenter: parent.verticalCenter; text: "Retour"; color: panneau.encre; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold }
                    }
                    Titre { anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; text: "Toutes les applications" }
                }
                ListView {
                    id: listeToutes
                    objectName: "toutes"
                    Molette {}
                    anchors.top: enteteToutes.bottom; anchors.topMargin: 8
                    anchors.bottom: parent.bottom
                    width: parent.width
                    clip: true
                    spacing: 2
                    boundsBehavior: Flickable.StopAtBounds
                    model: panneau.vue === "toutes" || pageToutes.opacity > 0 ? panneau.toutes : null
                    // la lettre au-dessus de chaque groupe (la liste arrive déjà triée)
                    section.property: "display"
                    section.criteria: ViewSection.FirstCharacter
                    section.delegate: Item {
                        required property string section
                        width: ListView.view.width; height: 30
                        Text { x: 12; anchors.bottom: parent.bottom; anchors.bottomMargin: 4; text: /[0-9]/.test(parent.section) ? "0-9" : parent.section.toUpperCase(); color: panneau.cyanEncre; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.DemiBold }
                    }
                    delegate: Ligne {
                        required property int index
                        required property var model
                        width: ListView.view.width
                        visible: model.isSeparator !== true
                        height: visible ? 42 : 0
                        icone: model.decoration
                        texte: model.display ?? ""
                        ident: model.favoriteId ?? ""
                        modele: panneau.toutes
                        rang: index
                        onDeclenche: panneau.ouvrir(panneau.toutes, index)
                    }
                }
            }
        }

        // ---- en bas : le compte, les paramètres et l'arrêt
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: panneau.voile(0.08) }
        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            MouseArea {
                id: compte
                objectName: "compte"
                Layout.preferredHeight: 42
                Layout.preferredWidth: Math.min(260, nomCompte.implicitWidth + 62)
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: "Votre compte : " + panneau.personne
                onClicked: panneau.lancer("aetheros-parametres comptes")
                Keys.onReturnPressed: clicked(null)
                Rectangle { anchors.fill: parent; radius: panneau.rayon; color: panneau.voile(compte.pressed ? 0.11 : (compte.containsMouse || compte.activeFocus ? 0.07 : 0)) }
                Rectangle {
                    id: pastille
                    x: 8; anchors.verticalCenter: parent.verticalCenter
                    width: 28; height: 28; radius: 14
                    color: panneau.ton(0.22)
                    border.width: 1; border.color: panneau.ton(0.5)
                    Text {
                        anchors.centerIn: parent
                        text: panneau.personne.charAt(0).toUpperCase()
                        color: panneau.cyanEncre
                        font.family: "Inter"; font.pixelSize: 13; font.weight: Font.DemiBold
                    }
                }
                Text {
                    id: nomCompte
                    anchors.left: pastille.right; anchors.leftMargin: 10
                    anchors.right: parent.right; anchors.rightMargin: 10
                    anchors.verticalCenter: parent.verticalCenter
                    text: panneau.personne
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                    color: panneau.encre
                    font.family: "Inter"; font.pixelSize: 14; font.weight: Font.Medium
                }
            }
            Item { Layout.fillWidth: true }
            Rond { objectName: "parametres"; icone: "systemsettings"; nom: "Paramètres"; onClicked: panneau.lancer("aetheros-parametres") }
            Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 20; Layout.leftMargin: 4; Layout.rightMargin: 4; color: panneau.voile(0.1) }
            Rond { visible: panneau.session.canLock; icone: "system-lock-screen-symbolic"; nom: "Verrouiller"; onClicked: { panneau.fermer(); panneau.session.lock() } }
            Rond { visible: panneau.session.canSuspend; icone: "system-suspend-symbolic"; nom: "Mettre en veille"; onClicked: { panneau.fermer(); panneau.session.suspend() } }
            Rond { visible: panneau.session.canReboot; icone: "system-reboot-symbolic"; nom: "Redémarrer"; onClicked: { panneau.fermer(); panneau.session.requestReboot() } }
            Rond { visible: panneau.session.canShutdown; icone: "system-shutdown-symbolic"; nom: "Éteindre"; onClicked: { panneau.fermer(); panneau.session.requestShutdown() } }
        }
    }

    // ---- clic droit sur une application : épingler au menu, à la barre des tâches
    MouseArea {
        id: choix
        objectName: "choix"
        anchors.fill: parent
        visible: false
        acceptedButtons: Qt.AllButtons
        property string ident: ""
        property var modele: null
        property int rang: -1
        property var lignes: []
        function ouvrirPour(objet, x, y) {
            ident = objet.ident; modele = objet.modele; rang = objet.rang
            var l = [panneau.epinglee(ident) ? { t: "Détacher du menu", a: "detacher" } : { t: "Épingler au menu", a: "epingler" }]
            // ce que Plasma propose pour cette application : on n'en garde que l'épinglage à la barre des tâches
            var proposees = []
            try { proposees = modele && rang >= 0 ? (modele.data(modele.index(rang, 0), 0x0100 + 9) || []) : [] } catch (e) { proposees = [] }
            for (var i = 0; i < proposees.length; i++) {
                var p = proposees[i]
                if (p && p.actionId === "addToTaskManager") l.push({ t: "Épingler à la barre des tâches", a: "plasma", id: p.actionId, arg: p.actionArgument })
            }
            lignes = l
            var p0 = objet.mapToItem(panneau, x, y)
            carte.x = Math.max(4, Math.min(p0.x, panneau.width - carte.width - 4))
            carte.y = Math.max(4, Math.min(p0.y, panneau.height - carte.height - 4))
            visible = true
        }
        function fermer() { visible = false }
        function faire(l) {
            fermer()
            if (l.a === "epingler") panneau.epingler(ident, true)
            else if (l.a === "detacher") panneau.epingler(ident, false)
            else if (l.a === "plasma" && modele) { try { modele.trigger(rang, l.id, l.arg) } catch (e) {} }
        }
        onClicked: fermer()
        Rectangle {
            id: carte
            width: 250
            height: colonneChoix.implicitHeight + 12
            radius: panneau.rayon
            color: panneau.sombre ? Qt.rgba(0.07, 0.08, 0.11, 0.98) : Qt.rgba(1, 1, 1, 0.98)
            border.width: 1
            border.color: panneau.voile(0.14)
            Column {
                id: colonneChoix
                x: 6; y: 6
                width: parent.width - 12
                Repeater {
                    model: choix.lignes
                    delegate: MouseArea {
                        id: ligneChoix
                        required property var modelData
                        width: colonneChoix.width; height: 34
                        hoverEnabled: true
                        onClicked: choix.faire(modelData)
                        Rectangle { anchors.fill: parent; radius: panneau.rayon - 4; color: panneau.voile(ligneChoix.containsMouse ? 0.08 : 0) }
                        Text { x: 10; anchors.verticalCenter: parent.verticalCenter; text: ligneChoix.modelData.t; color: panneau.encre; font.family: "Inter"; font.pixelSize: 13 }
                    }
                }
            }
        }
    }
}
