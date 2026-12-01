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

    readonly property real unit: Math.min(width, height)

    Item {
        id: content
        anchors.fill: parent
        opacity: 0

        // Halo qui respire derrière le symbole
        Shape {
            id: halo
            anchors.centerIn: logo
            width: logo.width * 3.4
            height: width
            ShapePath {
                strokeWidth: 0
                strokeColor: "transparent"
                fillGradient: RadialGradient {
                    centerX: halo.width / 2; centerY: halo.height / 2
                    focalX: centerX; focalY: centerY
                    centerRadius: halo.width / 2
                    GradientStop { position: 0.0; color: Qt.rgba(0.24, 0.88, 0.88, 0.17) }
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
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -root.unit * 0.09
            readonly property real size: Math.round(root.unit * 0.24)
            width: size
            height: size
            sourceSize.width: size
            sourceSize.height: size
            source: "images/aetheros.png"
            smooth: true
            asynchronous: true
        }

        // Mot-symbole
        Row {
            id: wordmark
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logo.bottom
            anchors.topMargin: root.unit * 0.035
            spacing: root.unit * 0.012
            Text {
                id: name
                text: "AETHER"
                color: "#f5f5f7"
                font.family: "Inter"
                font.weight: Font.DemiBold
                font.pixelSize: Math.round(root.unit * 0.034)
                font.letterSpacing: Math.round(root.unit * 0.034) * 0.42
            }
            Text {
                text: "OS"
                color: "#3ee0e0"
                font.family: "Inter"
                font.pixelSize: Math.round(root.unit * 0.022)
                font.letterSpacing: Math.round(root.unit * 0.022) * 0.18
                anchors.baseline: name.baseline
            }
        }

        // Fine ligne d'avancement
        Item {
            id: track
            width: root.unit * 0.26
            height: 2
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: wordmark.bottom
            anchors.topMargin: root.unit * 0.05
            clip: true
            Rectangle { anchors.fill: parent; color: Qt.rgba(1, 1, 1, 0.10) }
            Rectangle {
                id: runner
                width: parent.width * 0.42
                height: parent.height
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 1.0; color: "#3ee0e0" }
                }
                SequentialAnimation on x {
                    loops: Animation.Infinite
                    NumberAnimation { from: -runner.width; to: track.width; duration: 1500; easing.type: Easing.InOutCubic }
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: track.bottom
            anchors.topMargin: root.unit * 0.022
            text: "OUVERTURE DE SESSION"
            color: "#6e6e73"
            font.family: "Inter"
            font.pixelSize: Math.round(root.unit * 0.013)
            font.letterSpacing: Math.round(root.unit * 0.013) * 0.22
        }
    }

    OpacityAnimator { id: intro; target: content; from: 0; to: 1; duration: 500; easing.type: Easing.InOutQuad }
    OpacityAnimator { id: outro; target: track; from: 1; to: 0; duration: 400; easing.type: Easing.InOutQuad }
}
