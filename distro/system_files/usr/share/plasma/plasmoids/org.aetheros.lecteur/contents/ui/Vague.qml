// Barre de progression ondulée : la partie déjà lue ondule tant que la lecture tourne,
// le reste est un trait fin. Un clic ou un glissé déplace la lecture quand le lecteur le permet.
import QtQuick

Item {
    id: vague

    property real progression: 0            // de 0 à 1
    property bool enLecture: false
    property bool deplacable: false
    property color couleur: "#5ad1f0"
    property color couleurReste: Qt.rgba(1, 1, 1, 0.25)
    signal deplace(real fraction)

    // Pendant un glissé, la vague suit le doigt et non le lecteur.
    readonly property real affichee: zone.pressed ? zone.fraction : Math.max(0, Math.min(1, progression))
    property real phase: 0
    property real amplitude: enLecture ? 3.2 : 0
    Behavior on amplitude { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }

    implicitHeight: 22

    NumberAnimation on phase {
        from: 0
        to: 2 * Math.PI
        duration: 1600
        loops: Animation.Infinite
        running: vague.enLecture && vague.visible
    }

    onPhaseChanged: toile.requestPaint()
    onAfficheeChanged: toile.requestPaint()
    onAmplitudeChanged: toile.requestPaint()
    onCouleurChanged: toile.requestPaint()
    onWidthChanged: toile.requestPaint()

    Canvas {
        id: toile
        anchors.fill: parent
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = width, milieu = height / 2
            const x = Math.round(w * vague.affichee)
            const longueur = 18
            ctx.lineCap = "round"
            ctx.lineWidth = 2.6

            // Partie lue
            ctx.strokeStyle = vague.couleur
            ctx.beginPath()
            for (let i = 0; i <= x; i += 1) {
                const y = milieu + vague.amplitude * Math.sin(i / longueur * 2 * Math.PI - vague.phase)
                if (i === 0) ctx.moveTo(i, y); else ctx.lineTo(i, y)
            }
            ctx.stroke()

            // Reste à lire
            if (x + 8 < w) {
                ctx.strokeStyle = vague.couleurReste
                ctx.lineWidth = 2
                ctx.beginPath()
                ctx.moveTo(x + 8, milieu)
                ctx.lineTo(w - 1, milieu)
                ctx.stroke()
            }
        }
    }

    // Repère de position
    Rectangle {
        width: 4
        height: 16
        radius: 2
        color: "white"
        anchors.verticalCenter: parent.verticalCenter
        x: Math.round(vague.width * vague.affichee) - width / 2
        visible: vague.width > 0
    }

    MouseArea {
        id: zone
        property real fraction: 0
        anchors.fill: parent
        anchors.topMargin: -6
        anchors.bottomMargin: -6
        enabled: vague.deplacable
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        function calculer(px) { fraction = Math.max(0, Math.min(1, px / vague.width)) }
        onPressed: mouse => calculer(mouse.x)
        onPositionChanged: mouse => calculer(mouse.x)
        onReleased: vague.deplace(fraction)
    }
}
