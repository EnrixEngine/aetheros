// Le noyau du logo, animé : halo qui respire, trois orbites fines parcourues par un point de
// lumière et sa traînée, cœur qui vacille (voir branding/aetheros-symbole-atome.svg).
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: atome
    property bool vivant: true
    implicitWidth: 104; implicitHeight: 104

    Item {
        id: halo
        anchors.centerIn: parent
        width: 104; height: 104
        SequentialAnimation on scale {
            running: atome.vivant; loops: Animation.Infinite
            NumberAnimation { to: 1.1; duration: 2600; easing.type: Easing.InOutSine }
            NumberAnimation { to: 0.96; duration: 2600; easing.type: Easing.InOutSine }
        }
        Shape {
            anchors.fill: parent
            ShapePath {
                strokeColor: "transparent"
                fillGradient: RadialGradient {
                    centerX: 52; centerY: 52; focalX: 52; focalY: 52
                    centerRadius: 52
                    GradientStop { position: 0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, Theme.dark ? 0.5 : 0.34) }
                    GradientStop { position: 0.45; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, Theme.dark ? 0.13 : 0.1) }
                    GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
                }
                PathAngleArc { centerX: 52; centerY: 52; radiusX: 52; radiusY: 52; startAngle: 0; sweepAngle: 360 }
            }
        }
    }
    Repeater {
        model: [ { angle: -22, tour: 3400, depart: 0 }, { angle: 38, tour: 4300, depart: 0.3 }, { angle: 98, tour: 5500, depart: 0.56 } ]
        delegate: Item {
            id: electron
            required property var modelData
            anchors.centerIn: parent
            width: 76; height: 26
            rotation: modelData.angle
            property real t: modelData.depart
            NumberAnimation on t { running: atome.vivant; loops: Animation.Infinite; from: electron.modelData.depart; to: electron.modelData.depart + 1; duration: electron.modelData.tour }
            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: Qt.rgba(Theme.accentInk.r, Theme.accentInk.g, Theme.accentInk.b, Theme.dark ? 0.2 : 0.3)
                    strokeWidth: 1
                    fillColor: "transparent"
                    PathAngleArc { centerX: 38; centerY: 13; radiusX: 37; radiusY: 12; startAngle: 0; sweepAngle: 360 }
                }
            }
            // traînée puis tête brillante
            Repeater {
                model: 12
                delegate: Rectangle {
                    required property int index
                    readonly property real a: 2 * Math.PI * (electron.t - index * 0.016)
                    readonly property real taille: index === 0 ? 4.4 : 3.2 - index * 0.16
                    x: 38 + 37 * Math.cos(a) - width / 2
                    y: 13 + 12 * Math.sin(a) - height / 2
                    width: taille; height: taille; radius: taille / 2
                    color: index === 0 ? (Theme.dark ? Theme.accentPale : Theme.accentInk) : Theme.accent
                    opacity: index === 0 ? 1 : 0.55 * (1 - index / 12)
                }
            }
        }
    }
    Item {
        id: coeur
        anchors.centerIn: parent
        width: 60; height: 60
        SequentialAnimation on opacity {
            running: atome.vivant; loops: Animation.Infinite
            NumberAnimation { to: 1; duration: 270 }
            NumberAnimation { to: 0.74; duration: 340 }
            NumberAnimation { to: 0.97; duration: 360 }
            NumberAnimation { to: 0.8; duration: 300 }
            NumberAnimation { to: 1; duration: 440 }
            NumberAnimation { to: 0.9; duration: 390 }
        }
        // deux rayons fins en croix
        Rectangle {
            id: rayonH
            anchors.centerIn: parent
            width: 34; height: 1.4
            SequentialAnimation on width {
                running: atome.vivant; loops: Animation.Infinite
                NumberAnimation { to: 44; duration: 600; easing.type: Easing.InOutSine }
                NumberAnimation { to: 30; duration: 760; easing.type: Easing.InOutSine }
                NumberAnimation { to: 40; duration: 700; easing.type: Easing.InOutSine }
                NumberAnimation { to: 34; duration: 640; easing.type: Easing.InOutSine }
            }
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
                GradientStop { position: 0.5; color: Theme.dark ? Qt.rgba(1, 1, 1, 0.95) : Theme.accentInk }
                GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
            }
        }
        Rectangle {
            anchors.centerIn: parent
            width: 1.4; height: 26
            SequentialAnimation on height {
                running: atome.vivant; loops: Animation.Infinite
                NumberAnimation { to: 34; duration: 820; easing.type: Easing.InOutSine }
                NumberAnimation { to: 22; duration: 830; easing.type: Easing.InOutSine }
                NumberAnimation { to: 30; duration: 920; easing.type: Easing.InOutSine }
                NumberAnimation { to: 26; duration: 730; easing.type: Easing.InOutSine }
            }
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
                GradientStop { position: 0.5; color: Theme.dark ? Qt.rgba(1, 1, 1, 0.95) : Theme.accentInk }
                GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
            }
        }
        // le cœur de lumière
        Item {
            anchors.centerIn: parent
            width: 30; height: 30
            SequentialAnimation on scale {
                running: atome.vivant; loops: Animation.Infinite
                NumberAnimation { to: 1.16; duration: 1200; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0.96; duration: 1200; easing.type: Easing.InOutSine }
            }
            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeColor: "transparent"
                    fillGradient: RadialGradient {
                        centerX: 15; centerY: 15; focalX: 15; focalY: 15
                        centerRadius: 15
                        GradientStop { position: 0; color: "#ffffff" }
                        GradientStop { position: 0.22; color: Theme.dark ? "#e6fcff" : "#b3f6ff" }
                        GradientStop { position: 0.5; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.78) }
                        GradientStop { position: 1; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0) }
                    }
                    PathAngleArc { centerX: 15; centerY: 15; radiusX: 15; radiusY: 15; startAngle: 0; sweepAngle: 360 }
                }
            }
        }
    }
}
