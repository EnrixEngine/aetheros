// Le panneau du menu AetherOS : recherche, catégories qui se déplient, paramètres et arrêt.
// Il ne connaît que ce qu'on lui donne (modèles de Plasma, session) : main.qml fait le lien.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore

FocusScope {
    id: panneau

    required property var applis          // Kicker.RootModel : les catégories
    required property var runner          // Kicker.RunnerModel : la recherche
    required property var session         // SessionManagement : verrouiller, veille, arrêt
    property bool ouvert: true            // le menu est déplié à l'écran
    signal fermer()
    signal lancer(string commande)

    // Charte AetherOS (commun/AetherOS/Theme.qml) : Electric Cyan, coins concentriques
    readonly property bool sombre: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color cyan: "#00C2FF"
    readonly property color cyanEncre: sombre ? "#7BEFFF" : "#007EA7"
    readonly property color encre: Kirigami.Theme.textColor
    readonly property real rayon: 12
    readonly property int duree: Kirigami.Units.longDuration
    function voile(a) { return Qt.rgba(encre.r, encre.g, encre.b, a) }
    function ton(a) { return Qt.rgba(cyan.r, cyan.g, cyan.b, a) }

    property int ouverte: 0               // rang de la catégorie dépliée (-1 : aucune)
    property string recherche: ""
    Layout.minimumWidth: Kirigami.Units.gridUnit * 20
    Layout.preferredWidth: Kirigami.Units.gridUnit * 21
    Layout.maximumWidth: Kirigami.Units.gridUnit * 24
    Layout.minimumHeight: Kirigami.Units.gridUnit * 24
    Layout.preferredHeight: Kirigami.Units.gridUnit * 31
    Layout.maximumHeight: Kirigami.Units.gridUnit * 40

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
    onOuvertChanged: {
        saisie.text = ""
        courant = 0
        if (ouvert) saisie.forceActiveFocus()
    }
    Component.onCompleted: saisie.forceActiveFocus()
    Keys.onEscapePressed: {
        if (cherche) { saisie.text = "" } else { panneau.fermer() }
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
        property NumberAnimation glisse: NumberAnimation { target: molette.cible; property: "contentY"; duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
    }

    // une ligne : icône, nom, et ce qu'on met à droite
    component Ligne: MouseArea {
        id: ligne
        property var icone: ""
        property string texte: ""
        property string detail: ""
        property bool active: false
        property bool retrait: false
        property real pivot: -1            // angle du chevron ; -1 : pas de chevron
                height: detail !== "" ? 46 : 40
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        activeFocusOnTab: true
        Accessible.role: Accessible.MenuItem
        Accessible.name: texte
        Keys.onReturnPressed: clicked(null)
        Rectangle {
            anchors.fill: parent
            anchors.leftMargin: ligne.retrait ? 12 : 0
            radius: panneau.rayon
            color: ligne.active ? panneau.ton(panneau.sombre ? 0.14 : 0.12)
                 : panneau.voile(ligne.pressed ? 0.11 : (ligne.containsMouse || ligne.activeFocus ? 0.07 : 0))
            border.width: ligne.active ? 1 : 0
            border.color: panneau.ton(0.42)
            Behavior on color { ColorAnimation { duration: Kirigami.Units.shortDuration } }
            // liseré : le filet de lumière en haut de la ligne active
            Rectangle {
                visible: ligne.active
                x: parent.radius; y: 0.5; width: parent.width - 2 * x; height: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, panneau.sombre ? 0.6 : 0.9) }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
        }
        Kirigami.Icon {
            id: image
            x: (ligne.retrait ? 12 : 0) + 10
            anchors.verticalCenter: parent.verticalCenter
            width: ligne.retrait ? 26 : 22
            height: width
            source: ligne.icone
        }
        Column {
            anchors.left: image.right; anchors.leftMargin: 12
            anchors.right: chevron.left; anchors.rightMargin: 8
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
        Kirigami.Icon {
            id: chevron
            visible: ligne.pivot >= 0
            anchors.right: parent.right; anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: visible ? 16 : 0; height: 16
            source: "go-next-symbolic"
            color: ligne.active ? panneau.cyanEncre : panneau.encre
            isMask: true
            opacity: 0.8
            rotation: Math.max(0, ligne.pivot)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        // ---- recherche
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 42
            radius: panneau.rayon
            color: panneau.voile(saisie.activeFocus ? 0.085 : 0.055)
            border.width: 1
            border.color: saisie.activeFocus ? panneau.ton(0.7) : panneau.voile(0.1)
            Behavior on border.color { ColorAnimation { duration: Kirigami.Units.shortDuration } }
            Kirigami.Icon {
                id: loupe
                x: 12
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
                focus: true
                anchors.left: loupe.right; anchors.leftMargin: 10
                anchors.right: parent.right; anchors.rightMargin: 12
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

        // ---- résultats de la recherche
        ListView {
            id: trouves
            Molette {}
            visible: panneau.cherche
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
                onClicked: { panneau.resultats.trigger(index, "", null); panneau.fermer() }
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
            visible: panneau.cherche
            Layout.fillWidth: true
            icone: "aetheros-magasin"
            texte: "Chercher « " + panneau.recherche + " » dans le Magasin"
            detail: "Pour l'installer"
            active: panneau.courant >= panneau.nombre
            onClicked: panneau.magasin()
        }

        // ---- catégories, qui se déplient
        ListView {
            id: categories
            Molette {}
            visible: !panneau.cherche
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: panneau.applis
            delegate: Column {
                id: categorie
                required property int index
                required property var model
                readonly property bool separateur: model.isSeparator === true
                readonly property bool dossier: model.hasChildren === true
                readonly property bool ouverte: dossier && panneau.ouverte === index
                width: ListView.view.width
                visible: !separateur
                height: separateur ? 0 : implicitHeight
                Ligne {
                    width: parent.width
                    icone: categorie.model.decoration
                    texte: categorie.model.display ?? ""
                    active: categorie.ouverte
                    pivot: categorie.dossier ? (categorie.ouverte ? 90 : 0) : -1
                    Behavior on pivot { enabled: categorie.dossier; NumberAnimation { duration: panneau.duree; easing.type: Easing.InOutCubic } }
                    onClicked: {
                        if (categorie.dossier) {
                            panneau.ouverte = categorie.ouverte ? -1 : categorie.index
                        } else {
                            panneau.applis.trigger(categorie.index, "", null)
                            panneau.fermer()
                        }
                    }
                }
                // les applications de la catégorie : la hauteur s'ouvre en douceur
                Item {
                    id: tiroir
                    width: parent.width
                    height: categorie.ouverte ? contenu.implicitHeight + 6 : 0
                    clip: true
                    Behavior on height { NumberAnimation { duration: panneau.duree; easing.type: Easing.InOutCubic } }
                    Loader {
                        id: contenu
                        y: 4
                        width: parent.width
                        active: categorie.ouverte || tiroir.height > 0
                        sourceComponent: Column {
                            id: liste
                            readonly property var applications: panneau.applis.modelForRow(categorie.index)
                            spacing: 2
                            Repeater {
                                model: liste.applications
                                delegate: Ligne {
                                    required property int index
                                    required property var model
                                    width: liste.width
                                    visible: model.isSeparator !== true
                                    height: visible ? 40 : 0
                                    retrait: true
                                    icone: model.decoration
                                    texte: model.display ?? ""
                                    onClicked: { liste.applications.trigger(index, "", null); panneau.fermer() }
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---- en bas : paramètres et arrêt
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: panneau.voile(0.08) }
        RowLayout {
            Layout.fillWidth: true
            spacing: 4
            Ligne {
                Layout.fillWidth: true
                icone: "systemsettings"
                texte: "Paramètres"
                onClicked: panneau.lancer("aetheros-parametres")
            }
            Repeater {
                model: [
                    { nom: "Verrouiller", icone: "system-lock-screen-symbolic", peut: panneau.session.canLock, faire: function () { panneau.session.lock() } },
                    { nom: "Mettre en veille", icone: "system-suspend-symbolic", peut: panneau.session.canSuspend, faire: function () { panneau.session.suspend() } },
                    { nom: "Redémarrer", icone: "system-reboot-symbolic", peut: panneau.session.canReboot, faire: function () { panneau.session.requestReboot() } },
                    { nom: "Éteindre", icone: "system-shutdown-symbolic", peut: panneau.session.canShutdown, faire: function () { panneau.session.requestShutdown() } }
                ]
                delegate: MouseArea {
                    id: arret
                    required property var modelData
                    visible: modelData.peut
                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.nom
                    onClicked: { panneau.fermer(); modelData.faire() }
                    Keys.onReturnPressed: clicked(null)
                    Rectangle {
                        anchors.fill: parent
                        radius: panneau.rayon
                        color: panneau.voile(arret.pressed ? 0.11 : (arret.containsMouse || arret.activeFocus ? 0.07 : 0))
                    }
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 18; height: 18
                        source: arret.modelData.icone
                        color: panneau.encre; isMask: true
                    }
                    PlasmaCore.ToolTipArea { anchors.fill: parent; mainText: arret.modelData.nom }
                }
            }
        }
    }
}
