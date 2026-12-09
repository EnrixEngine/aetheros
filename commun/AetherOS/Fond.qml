// Le fond des fenêtres AetherOS : le fond d'écran du bureau, flouté, avec deux halos de couleur.
// Les panneaux posés dessus ont l'air en verre dépoli.
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: backdrop
    property url source: ""     // image du fond d'écran (voir aetheros_commun.fond_image)
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.dark ? "#080a0f" : "#eef1f6" }
            GradientStop { position: 1; color: Theme.dark ? "#020304" : "#dfe4ec" }
        }
    }
    // Sans fond d'écran lisible : deux halos de couleur donnent sa profondeur au verre
    Image {
        id: wall
        anchors.fill: parent
        source: backdrop.source
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: 640
        asynchronous: true
        visible: false
    }
    MultiEffect {
        anchors.fill: parent
        source: wall
        visible: wall.status === Image.Ready
        blurEnabled: true
        blur: 1
        blurMax: 64
        saturation: 0.3
        brightness: Theme.dark ? -0.06 : 0
    }
    // Deux halos de couleur : ils donnent sa profondeur au verre, même sur un fond d'écran très sombre
    Shape {
        anchors.fill: parent
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: backdrop.width * 0.08; centerY: backdrop.height * 0.05
                focalX: centerX; focalY: centerY
                centerRadius: backdrop.width * 0.55
                GradientStop { position: 0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, Theme.dark ? 0.26 : 0.16) }
                GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
            }
            PathRectangle { width: backdrop.width; height: backdrop.height }
        }
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: backdrop.width * 0.95; centerY: backdrop.height
                focalX: centerX; focalY: centerY
                centerRadius: backdrop.width * 0.55
                GradientStop { position: 0; color: Qt.rgba(0.545, 0.486, 1, Theme.dark ? 0.28 : 0.14) }
                GradientStop { position: 1; color: Qt.rgba(0.545, 0.486, 1, 0) }
            }
            PathRectangle { width: backdrop.width; height: backdrop.height }
        }
    }
    Rectangle { anchors.fill: parent; color: Theme.dark ? Qt.rgba(0, 0.004, 0.012, 0.5) : Qt.rgba(0.96, 0.97, 0.99, 0.4) }
}
