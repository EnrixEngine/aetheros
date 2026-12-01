// Bouton des paramètres, à droite de la barre : même gabarit que les icônes des applications.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "Paramètres"
    toolTipSubText: "Régler le système et son apparence"

    P5Support.DataSource {
        id: lanceur
        engine: "executable"
        connectedSources: []
        onNewData: source => disconnectSource(source)
    }

    // Un second lancement réveille la fenêtre déjà ouverte (voir aetheros_parametres.py).
    function ouvrir() {
        lanceur.connectSource("aetheros-parametres")
    }

    fullRepresentation: MouseArea {
        id: zone
        readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
        readonly property int cote: vertical ? width : height
        Layout.minimumWidth: vertical ? 0 : cote + 4
        Layout.maximumWidth: vertical ? Infinity : cote + 4
        Layout.minimumHeight: vertical ? cote + 4 : 0
        Layout.maximumHeight: vertical ? cote + 4 : Infinity
        hoverEnabled: true
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: root.toolTipMainText
        onClicked: root.ouvrir()
        Keys.onReturnPressed: root.ouvrir()

        Rectangle {
            anchors.fill: parent
            radius: 8
            color: Kirigami.Theme.textColor
            opacity: zone.pressed ? 0.11 : (zone.containsMouse ? 0.07 : 0)
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.max(16, Math.round(zone.cote * 0.62))
            height: width
            source: "systemsettings"
        }
    }
}
