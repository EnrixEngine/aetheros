// Menu AetherOS (touche Windows) : un panneau de verre.
// En haut la recherche ; au milieu les catégories, qui se déplient en douceur (le chevron pivote, la
// catégorie ouverte passe en cyan avec son liseré) ; en bas les Paramètres et l'arrêt.
// Les applications viennent des modèles du menu de Plasma (les mêmes que Kickoff) : rien à entretenir.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.plasma.private.kicker as Kicker
import org.kde.plasma.private.sessions as Sessions

PlasmoidItem {
    id: root

    Plasmoid.icon: Plasmoid.configuration.icon || "aetheros-menu"
    toolTipMainText: "Menu"
    toolTipSubText: "Applications, recherche, paramètres"
    switchWidth: Kirigami.Units.gridUnit * 10
    switchHeight: Kirigami.Units.gridUnit * 10

    function fermer() { root.expanded = false }
    onExpandedChanged: if (!root.expanded) modeleRecherche.query = ""

    P5Support.DataSource {
        id: lanceur
        engine: "executable"
        connectedSources: []
        onNewData: source => disconnectSource(source)
    }
    function lancer(commande) { lanceur.connectSource(commande); fermer() }

    Sessions.SessionManagement { id: gestionSession }

    Kicker.RootModel {
        id: modeleApplis
        autoPopulate: false
        appletInterface: root
        appNameFormat: 0
        flat: true
        sorted: true
        showSeparators: false
        showAllApps: false
        showTopLevelItems: true
        showRecentApps: true
        showRecentDocs: false
        showPowerSession: false
        Component.onCompleted: {
            // les favoris de Plasma ne sont pas affichés ici, mais leur modèle doit être rattaché
            try { favoritesModel.initForClient("org.aetheros.menu.favorites.instance-" + Plasmoid.id) } catch (e) {}
            refresh()
        }
    }
    Kicker.RunnerModel {
        id: modeleRecherche
        appletInterface: root
        mergeResults: true
        runners: ["krunner_services", "krunner_systemsettings"]
    }

    Component.onCompleted: {
        if (Plasmoid.hasOwnProperty("activationTogglesExpanded")) {
            Plasmoid.activationTogglesExpanded = true
        }
    }

    // ------------------------------------------------------------------ dans la barre
    compactRepresentation: MouseArea {
        id: bouton
        readonly property int cote: Math.min(width, height)
        Layout.minimumWidth: height + 4
        Layout.maximumWidth: height + 4
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: "Menu"
        onClicked: root.expanded = !root.expanded
        Keys.onReturnPressed: root.expanded = !root.expanded
        Rectangle {
            anchors.fill: parent
            radius: 8
            color: Kirigami.Theme.textColor
            opacity: bouton.pressed ? 0.11 : (bouton.containsMouse || root.expanded ? 0.07 : 0)
            Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.max(16, Math.round(bouton.cote * 0.72))
            height: width
            source: Plasmoid.icon
            scale: bouton.pressed ? 0.92 : 1
            Behavior on scale { NumberAnimation { duration: Kirigami.Units.shortDuration; easing.type: Easing.OutBack } }
        }
    }

    // ------------------------------------------------------------------ le panneau
    fullRepresentation: Panneau {
        applis: modeleApplis
        runner: modeleRecherche
        session: gestionSession
        ouvert: root.expanded
        onFermer: root.fermer()
        onLancer: commande => root.lancer(commande)
    }
}
