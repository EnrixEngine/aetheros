// L'horizon : la ligne de lumière du fond d'écran AetherOS, à la place d'un filet droit
// entre la barre de titre et le contenu.
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: horizon
    property bool vivant: true      // la lueur respire
    implicitHeight: 22
    readonly property real bow: 12           // flèche de l'arc
    // la lueur : comme sur le fond d'écran, une clarté diffuse qui déborde au-dessus de l'arc
    // et s'éteint sans bord net. Deux nappes aplaties (large et douce, étroite et vive).
    Repeater {
        model: [
            { large: 0.8, haut: 90, force: 0.26, dy: -2 },
            { large: 0.42, haut: 34, force: 0.3, dy: 0 }
        ]
        delegate: Item {
            id: nappe
            required property var modelData
            width: horizon.width * modelData.large
            height: width
            x: (horizon.width - width) / 2
            y: modelData.dy - height / 2
            transform: Scale { origin.y: nappe.height / 2; yScale: nappe.modelData.haut / nappe.height }
            opacity: Theme.dark ? 1 : 0.7
            SequentialAnimation on opacity {
                running: horizon.vivant && Theme.dark && !Theme.calme
                loops: Animation.Infinite
                NumberAnimation { to: 0.78; duration: 3200; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1; duration: 3200; easing.type: Easing.InOutSine }
            }
            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeColor: "transparent"
                    fillGradient: RadialGradient {
                        centerX: nappe.width / 2; centerY: nappe.height / 2
                        focalX: centerX; focalY: centerY
                        centerRadius: nappe.width / 2
                        GradientStop { position: 0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, nappe.modelData.force) }
                        GradientStop { position: 0.25; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, nappe.modelData.force * 0.55) }
                        GradientStop { position: 0.55; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, nappe.modelData.force * 0.18) }
                        GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
                    }
                    PathAngleArc { centerX: nappe.width / 2; centerY: nappe.height / 2; radiusX: nappe.width / 2; radiusY: nappe.width / 2; startAngle: 0; sweepAngle: 360 }
                }
            }
        }
    }
    // l'arc : un croissant très fin, lumineux au centre, qui s'éteint vers les bords
    // Dessiné trois fois plus grand puis réduit : à moins d'un pixel d'épaisseur, le tracé direct
    // marchait en escalier le long de la pente. Rien n'y bouge, l'image n'est calculée qu'une fois.
    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        layer.enabled: width > 0
        layer.textureSize: Qt.size(Math.ceil(width) * 3, Math.ceil(height) * 3)
        layer.smooth: true
        layer.mipmap: true
        ShapePath {
            strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: horizon.width; y2: 0
                GradientStop { position: 0.04; color: Qt.rgba(Theme.accentInk.r, Theme.accentInk.g, Theme.accentInk.b, 0) }
                GradientStop { position: 0.32; color: Qt.rgba(Theme.accentInk.r, Theme.accentInk.g, Theme.accentInk.b, 0.6) }
                GradientStop { position: 0.5; color: Theme.dark ? Theme.accentPale : Theme.accentInk }
                GradientStop { position: 0.68; color: Qt.rgba(Theme.accentInk.r, Theme.accentInk.g, Theme.accentInk.b, 0.6) }
                GradientStop { position: 0.96; color: Qt.rgba(Theme.accentInk.r, Theme.accentInk.g, Theme.accentInk.b, 0) }
            }
            startX: 0; startY: horizon.bow
            PathQuad { x: horizon.width; y: horizon.bow; controlX: horizon.width / 2; controlY: -horizon.bow }
            PathQuad { x: 0; y: horizon.bow; controlX: horizon.width / 2; controlY: -horizon.bow + 3.6 }
        }
    }
}
