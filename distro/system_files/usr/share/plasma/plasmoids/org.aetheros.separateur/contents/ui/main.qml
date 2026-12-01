// Filet de lumière vertical entre deux groupes d'icônes de la barre.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    fullRepresentation: Item {
        readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
        Layout.minimumWidth: vertical ? 0 : 13
        Layout.maximumWidth: vertical ? Infinity : 13
        Layout.minimumHeight: vertical ? 13 : 0
        Layout.maximumHeight: vertical ? 13 : Infinity
        Rectangle {
            anchors.centerIn: parent
            width: parent.vertical ? Math.round(parent.width * 0.42) : 1
            height: parent.vertical ? 1 : Math.round(parent.height * 0.42)
            color: Kirigami.Theme.textColor
            opacity: 0.16
        }
    }
}
