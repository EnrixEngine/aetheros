// Lecture en cours, dans la barre : la pochette et un bouton pause tant qu'une musique ou
// une vidéo joue (n'importe quel lecteur compatible MPRIS : Spotify, navigateur, VLC...).
// Un clic sur la pochette ouvre le lecteur en verre : titre, artiste, commandes et vague.
// Sans rien en cours, le widget disparaît de la barre.
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.private.mpris as Mpris

PlasmoidItem {
    id: root

    Mpris.Mpris2Model { id: mpris }

    readonly property var lecteur: mpris.currentPlayer
    readonly property string titre: lecteur?.track ?? ""
    readonly property string artiste: lecteur?.artist ?? ""
    readonly property string pochette: lecteur?.artUrl ?? ""
    readonly property string iconeLecteur: lecteur?.iconName ?? ""
    readonly property bool enLecture: (lecteur?.playbackStatus ?? 0) === Mpris.PlaybackStatus.Playing
    readonly property bool actif: lecteur !== null && lecteur !== undefined && titre !== ""
    readonly property real position: lecteur?.position ?? 0     // microsecondes
    readonly property real duree: lecteur?.length ?? 0          // microsecondes

    Plasmoid.status: actif ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.HiddenStatus
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.icon: "media-playback-start"
    toolTipMainText: titre || "Rien en lecture"
    toolTipSubText: artiste

    // La position n'est pas poussée par les lecteurs : on la redemande chaque seconde.
    Timer {
        interval: 1000
        repeat: true
        running: root.enLecture
        onTriggered: root.lecteur?.updatePosition()
    }

    function basculer() { lecteur?.PlayPause() }
    function precedent() { lecteur?.Previous() }
    function suivant() { lecteur?.Next() }
    function aller(fraction) {
        if (lecteur && lecteur.canSeek && duree > 0)
            lecteur.position = Math.round(fraction * duree)
    }
    function horodatage(us) {
        const s = Math.max(0, Math.floor(us / 1000000))
        const m = Math.floor(s / 60)
        const r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    component Pochette: Item {
        id: cadre
        property real rayon: 8
        Kirigami.ShadowedRectangle {
            anchors.fill: parent
            radius: cadre.rayon
            color: Qt.rgba(1, 1, 1, 0.08)
            Kirigami.Icon {
                anchors.centerIn: parent
                width: Math.round(parent.width * 0.5)
                height: width
                source: root.iconeLecteur || "media-album-cover"
                visible: image.status !== Image.Ready
            }
        }
        Kirigami.ShadowedImage {
            id: image
            anchors.fill: parent
            radius: cadre.rayon
            source: root.pochette
            fillMode: Image.PreserveAspectCrop
            // Taille fixe : une taille liée au gabarit relançait le décodage à chaque mise en page.
            sourceSize.width: 256
            sourceSize.height: 256
            asynchronous: true
            visible: status === Image.Ready
        }
    }

    // Dans la barre : la pochette, puis le bouton pause.
    compactRepresentation: RowLayout {
        id: compact
        readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
        readonly property int cote: vertical ? width : height
        spacing: 2
        visible: root.actif
        Layout.minimumWidth: root.actif ? implicitWidth : 0
        Layout.maximumWidth: root.actif ? implicitWidth : 0

        MouseArea {
            id: zonePochette
            Layout.preferredWidth: compact.cote + 4
            Layout.fillHeight: true
            hoverEnabled: true
            Accessible.role: Accessible.Button
            Accessible.name: "Ouvrir le lecteur"
            onClicked: root.expanded = !root.expanded

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: Kirigami.Theme.textColor
                opacity: zonePochette.pressed ? 0.11 : (zonePochette.containsMouse ? 0.07 : 0)
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
            Pochette {
                anchors.centerIn: parent
                width: Math.round(compact.cote * 0.66)
                height: width
                rayon: 6
            }
        }

        MouseArea {
            id: zonePause
            Layout.preferredWidth: Math.round(compact.cote * 0.7)
            Layout.fillHeight: true
            hoverEnabled: true
            Accessible.role: Accessible.Button
            Accessible.name: root.enLecture ? "Pause" : "Lecture"
            onClicked: root.basculer()

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: Kirigami.Theme.textColor
                opacity: zonePause.pressed ? 0.11 : (zonePause.containsMouse ? 0.07 : 0)
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
            Kirigami.Icon {
                anchors.centerIn: parent
                width: Math.round(compact.cote * 0.4)
                height: width
                source: root.enLecture ? "media-playback-pause" : "media-playback-start"
            }
        }
    }

    // Le lecteur ouvert.
    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 25
        Layout.preferredHeight: colonne.implicitHeight + Kirigami.Units.largeSpacing * 2
        Layout.minimumWidth: Kirigami.Units.gridUnit * 20

        ColumnLayout {
            id: colonne
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing

            PlasmaComponents3.Label {
                Layout.fillWidth: true
                visible: !root.actif
                horizontalAlignment: Text.AlignHCenter
                text: "Rien en lecture"
                opacity: 0.6
            }

            RowLayout {
                visible: root.actif
                spacing: Kirigami.Units.largeSpacing

                Item {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 4.5
                    Layout.preferredHeight: Layout.preferredWidth
                    Pochette {
                        anchors.fill: parent
                        rayon: 12
                    }
                    // Pastille de l'application qui joue, dans le coin de la pochette.
                    Rectangle {
                        visible: root.iconeLecteur !== "" && root.pochette !== ""
                        width: Kirigami.Units.gridUnit * 1.5
                        height: width
                        radius: 7
                        color: Kirigami.Theme.highlightColor
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.rightMargin: -4
                        anchors.bottomMargin: -4
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: Math.round(parent.width * 0.68)
                            height: width
                            source: root.iconeLecteur
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    PlasmaComponents3.Label {
                        Layout.fillWidth: true
                        text: root.titre
                        font.weight: Font.DemiBold
                        font.pixelSize: Math.round(Kirigami.Theme.defaultFont.pixelSize * 1.35)
                        elide: Text.ElideRight
                    }
                    PlasmaComponents3.Label {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: root.artiste
                        color: Kirigami.Theme.highlightColor
                        elide: Text.ElideRight
                    }
                }

                PlasmaComponents3.ToolButton {
                    icon.name: "media-skip-backward"
                    enabled: root.lecteur?.canGoPrevious ?? false
                    onClicked: root.precedent()
                    Accessible.name: "Précédent"
                }
                PlasmaComponents3.ToolButton {
                    icon.name: root.enLecture ? "media-playback-pause" : "media-playback-start"
                    icon.width: Kirigami.Units.iconSizes.medium
                    icon.height: Kirigami.Units.iconSizes.medium
                    onClicked: root.basculer()
                    Accessible.name: root.enLecture ? "Pause" : "Lecture"
                }
                PlasmaComponents3.ToolButton {
                    icon.name: "media-skip-forward"
                    enabled: root.lecteur?.canGoNext ?? false
                    onClicked: root.suivant()
                    Accessible.name: "Suivant"
                }
            }

            Vague {
                Layout.fillWidth: true
                visible: root.actif && root.duree > 0
                progression: root.duree > 0 ? root.position / root.duree : 0
                enLecture: root.enLecture
                deplacable: root.lecteur?.canSeek ?? false
                couleur: Qt.lighter(Kirigami.Theme.highlightColor, 1.25)
                couleurReste: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.25)
                onDeplace: fraction => root.aller(fraction)
            }

            RowLayout {
                visible: root.actif && root.duree > 0
                PlasmaComponents3.Label {
                    text: root.horodatage(root.position)
                    font.features: ({ "tnum": 1 })
                    opacity: 0.7
                }
                Item { Layout.fillWidth: true }
                PlasmaComponents3.Label {
                    text: "-" + root.horodatage(root.duree - root.position)
                    font.features: ({ "tnum": 1 })
                    opacity: 0.7
                }
            }
        }
    }
}
