// Zone de dépôt : quand un fichier est glissé au-dessus de la fenêtre, une capsule en pointillé cyan
// apparaît et son bord s'étire vers le fichier, comme attirée ; on relâche, elle l'avale.
//
//     ZoneDepot {
//         anchors.fill: parent                                  toute la fenêtre reçoit le dépôt
//         extensions: ["exe", "msi"]
//         invite: "Déposez un programme Windows"
//         refus: "Ce fichier n'est pas un programme Windows"
//         onDepose: function(url) { backend.deposer(url) }
//     }
//
// Rien n'est affiché tant qu'aucun fichier n'est glissé. Le dépôt est accepté partout dans la zone
// (cible large, facile à viser) ; seul un fichier d'une extension attendue est accepté.
import QtQuick
import QtQuick.Shapes

Item {
    id: zone
    property var extensions: []
    property string invite: "Déposez un fichier"
    property string refus: "Ce fichier ne peut pas être ouvert ici"
    property real bas: 96                   // distance entre la capsule et le bas de la zone (au-dessus de la barre)
    signal depose(url url)

    // ---- état du glisser (pilotable aussi de l'extérieur, pour les aperçus)
    property bool survol: false             // un fichier est au-dessus de la fenêtre
    property bool bon: true                 // il est d'un type attendu
    property string nom: ""
    property point pointe: Qt.point(width / 2, height / 2)

    function convient(url) {
        var t = String(url).toLowerCase().split("?")[0], p = t.lastIndexOf(".")
        return p >= 0 && extensions.indexOf(t.substring(p + 1)) >= 0
    }
    function court(url) {
        var t = decodeURIComponent(String(url)).replace(/\/+$/, "")
        return t.substring(t.lastIndexOf("/") + 1)
    }

    DropArea {
        anchors.fill: parent
        onEntered: function(drag) {
            if (!drag.hasUrls || drag.urls.length === 0) { drag.accepted = false; return }
            zone.bon = zone.convient(drag.urls[0])
            zone.nom = zone.court(drag.urls[0])
            zone.pointe = Qt.point(drag.x, drag.y)
            zone.survol = true
        }
        onPositionChanged: function(drag) { zone.pointe = Qt.point(drag.x, drag.y) }
        onExited: zone.survol = false
        onDropped: function(drop) {
            zone.survol = false
            if (drop.hasUrls && drop.urls.length > 0 && zone.convient(drop.urls[0])) {
                drop.accept(Qt.CopyAction)
                zone.depose(drop.urls[0])
            }
        }
    }

    Item {
        id: capsule
        readonly property color teinte: zone.bon ? Theme.accent : Theme.amber
        readonly property real rayon: height / 2
        // le fichier vu depuis la capsule
        readonly property real px: zone.pointe.x - x
        readonly property real py: zone.pointe.y - y
        readonly property bool dessus: px >= 0 && px <= width && py >= 0 && py <= height
        // Étirement : le bord haut monte vers le fichier quand il approche par le dessus (jusqu'à
        // `portee` pixels), en s'amortissant : plus il est loin, moins la capsule le suit.
        readonly property real portee: 190
        readonly property real ecart: Math.max(0, -py)
        readonly property real vise: !zone.survol || !zone.bon || dessus || ecart > portee ? 0
                                     : Math.min(ecart, 14 + 46 * (1 - ecart / portee))
        property real bosse: vise
        property real bosseX: Math.max(rayon + 40, Math.min(width - rayon - 40, px))
        // Le rebond : le bord suit le fichier avec un peu d'élasticité, et revient en place seul
        Behavior on bosse { enabled: Theme.allure > 0; SpringAnimation { spring: 4.2; damping: 0.36; epsilon: 0.2 } }
        Behavior on bosseX { enabled: Theme.allure > 0 && zone.survol; SmoothedAnimation { velocity: 900; duration: Theme.dureeBreve } }

        width: Math.min(zone.width - 48, Math.max(340, texte.implicitWidth + 96))
        height: 56
        x: (zone.width - width) / 2
        y: zone.height - zone.bas - height + (zone.survol ? 0 : 14)
        opacity: zone.survol ? 1 : 0
        scale: zone.survol ? (dessus ? 1.03 : 1) : 0.96
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
        Behavior on y { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeEntree } }
        Behavior on scale { NumberAnimation { duration: Theme.duree; easing.type: Theme.courbeRebond; easing.overshoot: Theme.rebond } }

        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                id: contour
                readonly property real w: capsule.width
                readonly property real h: capsule.height
                readonly property real r: capsule.rayon
                readonly property real b: capsule.bosse
                readonly property real bx: capsule.bosseX
                readonly property real l: 30 + capsule.bosse * 0.7         // demi-largeur de la bosse
                fillColor: Qt.rgba(capsule.teinte.r, capsule.teinte.g, capsule.teinte.b, capsule.dessus ? 0.22 : 0.12)
                strokeColor: capsule.teinte
                strokeWidth: 1.5
                strokeStyle: ShapePath.DashLine
                dashPattern: [4, 3]
                capStyle: ShapePath.RoundCap
                startX: r; startY: 0
                PathLine { x: Math.max(contour.r, contour.bx - contour.l); y: 0 }
                PathCubic {
                    x: contour.bx; y: -contour.b
                    control1X: contour.bx - contour.l * 0.5; control1Y: 0
                    control2X: contour.bx - contour.l * 0.4; control2Y: -contour.b
                }
                PathCubic {
                    x: Math.min(contour.w - contour.r, contour.bx + contour.l); y: 0
                    control1X: contour.bx + contour.l * 0.4; control1Y: -contour.b
                    control2X: contour.bx + contour.l * 0.5; control2Y: 0
                }
                PathLine { x: contour.w - contour.r; y: 0 }
                PathArc { x: contour.w - contour.r; y: contour.h; radiusX: contour.r; radiusY: contour.r }
                PathLine { x: contour.r; y: contour.h }
                PathArc { x: contour.r; y: 0; radiusX: contour.r; radiusY: contour.r }
                // les pointillés avancent tant qu'un fichier est attendu
                NumberAnimation on dashOffset {
                    running: zone.survol && !Theme.calme && Theme.allure > 0
                    from: 7; to: 0; duration: 520; loops: Animation.Infinite
                }
            }
        }
        // fond opaque derrière le verre teinté, pour que le texte reste lisible sur n'importe quelle page
        Rectangle {
            anchors.fill: parent
            z: -1
            radius: capsule.rayon
            color: Theme.popup
            opacity: 0.94
        }
        Row {
            anchors.centerIn: parent
            spacing: 12
            Trait {
                anchors.verticalCenter: parent.verticalCenter
                d: zone.bon ? "M10 13V4M6.5 7.5L10 4l3.5 3.5M4 13v2a1.5 1.5 0 0 0 1.5 1.5h9A1.5 1.5 0 0 0 16 15v-2"
                            : "M10 6v5M10 14v.2M10 2.5l8 14H2z"
                tint: capsule.teinte
                weight: 1.6
            }
            Text {
                id: texte
                anchors.verticalCenter: parent.verticalCenter
                text: !zone.bon ? zone.refus : capsule.dessus || capsule.bosse > 8 ? "Relâchez pour ouvrir " + zone.nom : zone.invite
                color: Theme.ink
                font.family: Theme.face
                font.pixelSize: 14
                font.weight: Font.DemiBold
                elide: Text.ElideMiddle
                width: Math.min(implicitWidth, zone.width - 160)
            }
        }
    }
}
