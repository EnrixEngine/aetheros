// Écran de chargement de la session AETHERos.
import QtQuick
import QtQuick.Shapes

Rectangle {
    id: root
    color: "#030407"
    property int stage

    onStageChanged: {
        if (stage == 2) {
            intro.running = true
        } else if (stage == 5) {
            outro.running = true
        }
    }
    Component.onCompleted: stage = 2

    Item {
        id: content
        anchors.fill: parent
        opacity: 0

        // Halo qui respire derrière le symbole
        Shape {
            id: halo
            anchors.centerIn: logo
            width: logo.width * 3.2
            height: width
            ShapePath {
                strokeWidth: 0
                strokeColor: "transparent"
                fillGradient: RadialGradient {
                    centerX: halo.width / 2; centerY: halo.height / 2
                    focalX: centerX; focalY: centerY
                    centerRadius: halo.width / 2
                    GradientStop { position: 0.0; color: Qt.rgba(0.24, 0.88, 0.88, 0.16) }
                    GradientStop { position: 0.45; color: Qt.rgba(0.24, 0.88, 0.88, 0.05) }
                    GradientStop { position: 1.0; color: Qt.rgba(0.24, 0.88, 0.88, 0.0) }
                }
                startX: 0; startY: 0
                PathLine { x: halo.width; y: 0 }
                PathLine { x: halo.width; y: halo.height }
                PathLine { x: 0; y: halo.height }
                PathLine { x: 0; y: 0 }
            }
            SequentialAnimation on opacity {
                loops: Animation.Infinite
                NumberAnimation { from: 0.45; to: 1.0; duration: 1600; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.0; to: 0.45; duration: 1600; easing.type: Easing.InOutSine }
            }
        }

        Image {
            id: logo
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -root.height * 0.03
            readonly property real size: Math.round(Math.min(root.width, root.height) * 0.16)
            width: size
            height: size
            sourceSize.width: size
            sourceSize.height: size
            source: "images/aetheros.svg"
            asynchronous: true
        }

        // Fine barre d'avancement
        Item {
            id: track
            width: logo.width * 1.1
            height: 2
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logo.bottom
            anchors.topMargin: logo.height * 0.42
            clip: true
            Rectangle { anchors.fill: parent; color: Qt.rgba(1, 1, 1, 0.10) }
            Rectangle {
                id: runner
                width: parent.width * 0.3
                height: parent.height
                color: "#3ee0e0"
                SequentialAnimation on x {
                    loops: Animation.Infinite
                    NumberAnimation { from: -runner.width; to: track.width; duration: 1400; easing.type: Easing.InOutCubic }
                }
            }
        }
    }

    OpacityAnimator { id: intro; target: content; from: 0; to: 1; duration: 500; easing.type: Easing.InOutQuad }
    OpacityAnimator { id: outro; target: track; from: 1; to: 0; duration: 400; easing.type: Easing.InOutQuad }
}
