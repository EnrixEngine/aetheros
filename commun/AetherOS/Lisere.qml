// Liseré lumineux : un filet clair sur le bord haut, un léger dégradé intérieur et un halo de la teinte
// de l'élément. Réservé à quelques éléments (bouton principal, interrupteur allumé, page ouverte de la
// barre, voyant d'état) : posé partout, il ne distinguerait plus rien.
//
//     Rectangle { id: bouton; radius: 12; color: Theme.accent; Lisere { teinte: Theme.accent } }
//
// Rien n'est animé : le halo est calculé une fois, puis seulement quand l'élément change de taille.
import QtQuick
import QtQuick.Effects

Item {
    id: l
    property color teinte: Theme.accent
    property real rayon: parent && parent.radius !== undefined ? parent.radius : 0
    property bool halo: true
    property real force: 1                  // 0 à 1 : éteint à plein
    anchors.fill: parent

    // Le halo passe sous l'élément (z négatif chez son parent) ; le reste se pose sur son fond.
    RectangularShadow {
        parent: l.parent
        visible: l.visible && l.halo && l.force > 0
        anchors.fill: parent
        z: -1
        radius: l.rayon
        blur: 16
        spread: -2
        offset.y: 2
        color: Theme.teinte(l.teinte, (Theme.dark ? 0.42 : 0.30) * l.force)
    }
    // dégradé intérieur : la lumière vient du haut
    Rectangle {
        anchors.fill: parent
        radius: l.rayon
        opacity: l.force
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.20) }
            GradientStop { position: 0.55; color: Qt.rgba(1, 1, 1, 0) }
        }
    }
    // filet du bord haut, plus vif au milieu
    Rectangle {
        x: l.rayon * 0.6
        y: 0.5
        width: parent.width - 2 * x
        height: 1
        opacity: l.force
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.75) }
            GradientStop { position: 1; color: "transparent" }
        }
    }
}
