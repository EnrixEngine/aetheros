// Menu AetherOS (touche Windows) : un panneau de verre.
// En haut la recherche ; au milieu les applications épinglées en grille et les plus utilisées, avec
// « Toutes les applications » rangées par lettre ; en bas le compte, les Paramètres et l'arrêt.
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

    // Les rangs du modèle (lus dans rootmodel.cpp de Plasma 6.8) : 0 = les applications les plus utilisées,
    // 1 = toutes les applications (liste à plat, triée), puis les catégories, que ce menu ne montre pas.
    property int relu: 0
    readonly property var modeleUtilisees: relu >= 0 && modeleApplis.count > 0 ? modeleApplis.modelForRow(0) : null
    readonly property var modeleToutes: relu >= 0 && modeleApplis.count > 1 ? modeleApplis.modelForRow(1) : null
    // épinglées d'office, la première fois : ce qu'on ouvre le plus sur un PC neuf
    readonly property var epingleesDefaut: ["aetheros-fichiers.desktop", "org.mozilla.firefox.desktop", "aetheros-magasin.desktop",
        "aetheros-jeux.desktop", "aetheros-parametres.desktop", "aetheros-notes.desktop", "aetheros-coffre.desktop",
        "aetheros-peripheriques.desktop", "aetheros-capture.desktop", "org.kde.konsole.desktop"]
    // version 1 : la liste ci-dessus ; version 2 : Mots de passe et Paramètres ajoutés (menus déjà créés sans eux) ; version 3 : Périphériques
    readonly property int epingleesVersion: 3
    readonly property var epingleesAjoutees: ["aetheros-coffre.desktop", "aetheros-parametres.desktop", "aetheros-peripheriques.desktop"]

    Kicker.RootModel {
        id: modeleApplis
        autoPopulate: false
        appletInterface: root
        appNameFormat: 0
        flat: true
        sorted: true
        showSeparators: false
        showRootSeparator: false
        showAllApps: true
        showAllAppsCategorized: false
        showTopLevelItems: true
        showRecentApps: true
        showRecentDocs: false
        showRecentFolders: false
        recentOrdering: 1                  // 1 : les plus utilisées (0 : les dernières ouvertes)
        showPowerSession: false
        onRefreshed: root.relu += 1
        Component.onCompleted: {
            try {
                favoritesModel.initForClient("org.aetheros.menu.favorites.instance-" + Plasmoid.id)
                if (Plasmoid.configuration.epingleesPosees !== true) {
                    if (favoritesModel.count < 1) favoritesModel.portOldFavorites(root.epingleesDefaut)
                    Plasmoid.configuration.epingleesPosees = true
                    Plasmoid.configuration.epingleesVersion = root.epingleesVersion
                }
                // une liste d'office qui s'allonge : les applications ajoutées depuis sont épinglées une seule fois
                // (la personne peut les désépingler ensuite : la version est retenue, elles ne reviennent pas)
                if (Plasmoid.configuration.epingleesVersion < root.epingleesVersion) {
                    for (const ident of root.epingleesAjoutees)
                        if (!favoritesModel.isFavorite(ident)) favoritesModel.addFavorite(ident, -1)
                    Plasmoid.configuration.epingleesVersion = root.epingleesVersion
                }
            } catch (e) { console.warn("menu AetherOS : favoris", e) }
            refresh()
        }
    }
    // le nom du compte : s'il ne peut pas être lu, le menu s'ouvre quand même
    property var compte: null
    readonly property string personne: compte ? (compte.fullName || compte.loginName || "") : ""
    Kicker.RunnerModel {
        id: modeleRecherche
        appletInterface: root
        mergeResults: true
        runners: ["krunner_services", "krunner_systemsettings"]
    }

    Component.onCompleted: {
        try { root.compte = Qt.createQmlObject('import org.kde.coreaddons as KCoreAddons; KCoreAddons.KUser {}', root, "compte") } catch (e) { root.compte = null }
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
        epinglees: modeleApplis.favoritesModel
        utilisees: root.modeleUtilisees
        toutes: root.modeleToutes
        personne: root.personne
        runner: modeleRecherche
        session: gestionSession
        ouvert: root.expanded
        onFermer: root.fermer()
        onLancer: commande => root.lancer(commande)
    }
}
