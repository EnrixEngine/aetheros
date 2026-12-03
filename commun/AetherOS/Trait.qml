// Icône au trait : un tracé SVG dans une case de 20 px, épaisseur constante.
import QtQuick
import QtQuick.Shapes

Shape {
    property string d: ""
    property color tint: Theme.ink
    property real weight: 1.5
    width: 20; height: 20
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
        strokeColor: tint
        strokeWidth: weight
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin
        PathSvg { path: d }
    }
}
