import QtQuick
import QtQuick.Window

// La mire de calibrage HDR (voir mire.py). Dans cette fenêtre une teinte dit une lumière, pas une couleur :
// le blanc pur y vaut 10 000 nits. Tout est donc dessiné en gris donnés par mire.py, sans le thème et sans
// aucun contrôle tout fait (un bouton ordinaire y serait aveuglant).
Window {
    id: f
    width: 1280
    height: 800
    color: "#000000"
    title: "Mire HDR"

    property int rang: mire.depart
    readonly property var cran: mire.crans[rang]
    readonly property bool pret: mire.hdr === "oui"
    readonly property bool refus: mire.hdr === "non"
    readonly property string face: "Inter"
    // tant que la sortie HDR n'est pas sûre, des gris sages : lisibles sur une sortie ordinaire, sans danger sur l'autre
    readonly property color encre: pret ? mire.encre : "#8c8c8c"
    readonly property color encreDouce: pret ? mire.encreDouce : "#707070"
    readonly property real cote: Math.round(Math.sqrt(0.10 * width * height))     // le carré : un dixième de l'écran

    function teinte(code) { return Qt.rgba(code / 255, code / 255, code / 255, 1) }
    function bouger(pas) { if (pret) rang = Math.max(0, Math.min(mire.crans.length - 1, rang + pas)) }
    function nombre(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ") }

    component Touche: Rectangle {
        id: t
        property string texte: ""
        property bool repete: false
        signal active()
        implicitWidth: Math.max(44, libelle.implicitWidth + 36)
        implicitHeight: 42
        radius: 10
        color: "transparent"
        border.width: 1
        border.color: zone.containsMouse ? f.encre : f.encreDouce
        Text { id: libelle; anchors.centerIn: parent; text: t.texte; color: f.encre; font.family: f.face; font.pixelSize: 15 }
        MouseArea { id: zone; anchors.fill: parent; hoverEnabled: true; onClicked: t.active() }
        Timer { interval: 140; repeat: true; running: t.repete && zone.pressed && zone.containsMouse; onTriggered: t.active() }
    }

    Item {
        anchors.fill: parent
        focus: true
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Escape) mire.fermer()
            else if (!f.pret) { if (f.refus && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) mire.fermer() }
            else if (event.key === Qt.Key_Left || event.key === Qt.Key_Down) f.bouger(-1)
            else if (event.key === Qt.Key_Right || event.key === Qt.Key_Up) f.bouger(1)
            else if (event.key === Qt.Key_PageDown) f.bouger(-5)
            else if (event.key === Qt.Key_PageUp) f.bouger(5)
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) mire.garder(f.rang)
            else return
            event.accepted = true
        }

        // ---- la mire
        Rectangle {
            id: carre
            objectName: "carre"
            visible: f.pret
            width: f.cote
            height: f.cote
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.round((parent.height - height) / 2 - Math.min(90, parent.height * 0.08))
            color: mire.blanc
            // le dessin, à la lumière choisie : un anneau et son noyau
            Rectangle {
                objectName: "anneau"
                anchors.centerIn: parent
                width: Math.round(parent.width * 0.46)
                height: width
                radius: width / 2
                color: "transparent"
                border.width: Math.max(6, Math.round(parent.width * 0.05))
                border.color: f.teinte(f.cran.code)
                antialiasing: true
            }
            Rectangle {
                anchors.centerIn: parent
                width: Math.round(parent.width * 0.13)
                height: width
                radius: width / 2
                color: f.teinte(f.cran.code)
                antialiasing: true
            }
        }
        Column {
            visible: f.pret
            anchors.top: carre.bottom
            anchors.topMargin: 26
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width - 48, 680)
            spacing: 14
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 18
                Touche { texte: "−"; repete: true; anchors.verticalCenter: parent.verticalCenter; onActive: f.bouger(-1) }
                Text {
                    objectName: "valeur"
                    width: 220
                    horizontalAlignment: Text.AlignHCenter
                    text: f.nombre(f.cran.nits) + " nits"
                    color: f.encre
                    font.family: f.face
                    font.pixelSize: 40
                    font.weight: Font.DemiBold
                }
                Touche { texte: "+"; repete: true; anchors.verticalCenter: parent.verticalCenter; onActive: f.bouger(1) }
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: "Baissez la valeur jusqu'à voir un anneau dans le carré, puis remontez jusqu'à ce qu'il vienne tout juste de disparaître. "
                      + "Cette valeur est le plus fort que votre écran sait afficher."
                color: f.encreDouce
                font.family: f.face
                font.pixelSize: 15
                lineHeight: 1.25
            }
            Text {
                visible: mire.luminosite < 100
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: "La luminosité de cet écran est à " + mire.luminosite + " %. Le résultat sera plus juste à 100 %."
                color: f.encreDouce
                font.family: f.face
                font.pixelSize: 14
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 12
                Touche { objectName: "annuler"; texte: "Annuler"; onActive: mire.fermer() }
                Touche { objectName: "garder"; texte: "Garder cette valeur"; onActive: mire.garder(f.rang) }
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: "Flèches pour changer, Entrée pour garder, Échap pour annuler"
                color: f.encreDouce
                font.family: f.face
                font.pixelSize: 13
            }
        }

        // ---- pas de sortie HDR : on le dit, et la mire ne se montre pas
        Column {
            objectName: "refus"
            visible: f.refus
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, 620)
            spacing: 16
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: "La mire ne peut pas s'afficher en HDR ici"
                color: f.encre
                font.family: f.face
                font.pixelSize: 24
                font.weight: Font.DemiBold
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: "Cette fenêtre n'a pas obtenu de sortie HDR sur l'écran " + mire.ecran + ", et sans elle la mire donnerait une valeur fausse. "
                      + "Rien n'a été changé. La luminosité maximale reste réglable manuellement dans Paramètres, d'après la fiche technique de l'écran."
                color: f.encreDouce
                font.family: f.face
                font.pixelSize: 15
                lineHeight: 1.25
            }
            Touche { objectName: "fermer"; texte: "Fermer"; onActive: mire.fermer() }
        }
    }
}
