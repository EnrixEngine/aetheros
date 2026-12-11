import QtQuick
import QtQuick.Controls

// Onglets AetherOS : une capsule de verre, et une pilule cyan qui glisse sous l'onglet ouvert.
// Pas de bulle ni d'effet gadget : la pilule suit le geste (léger rebond), le texte s'éclaire.
//   Onglets { titres: ["Thème", "Couleur"]; courant: 0; onChoisi: (i) => ... }
Item {
    id: o
    property var titres: []          // textes, ou objets { title: … }
    property int courant: 0
    property int taille: 13
    signal choisi(int index)

    readonly property real marge: 3
    implicitWidth: rang.implicitWidth + 2 * marge
    implicitHeight: 32

    // où est l'onglet i dans la rangée (pour la faire défiler jusqu'à lui) : { x, w } ou null
    function geometrie(i) {
        var t = onglets.itemAt(i)
        return t ? { x: rang.x + t.x, w: t.width } : null
    }

    function titre(t) { return typeof t === "string" ? t : (t && t.title !== undefined ? t.title : "") }

    // la capsule
    Rectangle {
        id: capsule
        anchors.fill: parent
        radius: height / 2
        color: Theme.veil(0.04)
        border.width: 1
        border.color: Theme.veil(0.07)
    }

    // la pilule qui glisse (posée sous les textes)
    Rectangle {
        id: pilule
        readonly property Item cible: o.courant >= 0 && o.courant < onglets.count ? onglets.itemAt(o.courant) : null
        // pas de glissement à l'ouverture : la pilule est d'abord posée à sa place
        property bool pret: false
        Timer { running: true; interval: 50; onTriggered: pilule.pret = true }
        visible: cible !== null
        x: cible ? rang.x + cible.x : 0
        width: cible ? cible.width : 0
        y: o.marge
        height: o.height - 2 * o.marge
        radius: Theme.rayonDedans(capsule.radius, o.marge)
        color: Theme.teinte(Theme.accent, Theme.dark ? 0.17 : 0.14)
        border.width: 1
        border.color: Theme.teinte(Theme.accent, Theme.dark ? 0.45 : 0.4)
        Behavior on x { enabled: pilule.pret; NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }
        Behavior on width { enabled: pilule.pret; NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
        Lisere { halo: false; force: 0.6; teinte: Theme.accent }
    }

    Row {
        id: rang
        x: o.marge
        y: o.marge
        height: o.height - 2 * o.marge
        Repeater {
            id: onglets
            model: o.titres
            delegate: Item {
                id: tab
                required property var modelData
                required property int index
                readonly property bool actif: index === o.courant
                width: etiquette.implicitWidth + 24
                height: rang.height
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: etiquette.text
                Keys.onReturnPressed: o.choisi(index)
                Keys.onSpacePressed: o.choisi(index)
                Rectangle {
                    anchors.fill: parent
                    radius: pilule.radius
                    color: !tab.actif && (zone.containsMouse || tab.activeFocus) ? Theme.veil(0.05) : "transparent"
                }
                Label {
                    id: etiquette
                    anchors.centerIn: parent
                    text: o.titre(tab.modelData)
                    font.family: Theme.face
                    font.pixelSize: o.taille
                    font.weight: tab.actif ? Font.DemiBold : Font.Normal
                    color: tab.actif ? (Theme.dark ? Theme.accentPale : Theme.cyan[1]) : Theme.inkSoft
                    Behavior on color { ColorAnimation { duration: Theme.dureeBreve } }
                }
                MouseArea { id: zone; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: o.choisi(tab.index) }
            }
        }
    }
}
