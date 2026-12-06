// Connexion au compte d'un lanceur : la vraie page de l'éditeur, dans une fenêtre AetherOS.
// Reçoit `backend` (Connexion, voir aetheros_compte.py) et `profilWeb` (profil web sans mémoire).
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtWebEngine
import AetherOS

ApplicationWindow {
    id: win
    visible: true
    title: "Connexion à " + backend.nom
    width: 540
    height: 780
    minimumWidth: 420
    minimumHeight: 560
    color: Theme.window
    Binding { target: Theme; property: "dark"; value: backend.dark }

    component Label: Text {
        color: Theme.ink
        font.family: Theme.face
        font.pixelSize: 13
        elide: Text.ElideRight
    }

    Fond { anchors.fill: parent; source: backend.fond }
    Poignee { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: tete.height }

    Rectangle {
        anchors.fill: parent
        color: Theme.glass

        // ---- en-tête : ce que c'est, et ce qu'AetherOS garde
        Item {
            id: tete
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 78
            ColumnLayout {
                anchors.left: parent.left
                anchors.leftMargin: 22
                anchors.right: commandes.left
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3
                Label { text: win.title; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Label {
                    Layout.fillWidth: true
                    text: "Cette page est celle d'" + backend.editeur + ". AetherOS ne voit pas votre mot de passe : il garde seulement la session, comme un navigateur."
                    color: Theme.inkSoft
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                    maximumLineCount: 2
                }
            }
            BoutonsFenetre {
                id: commandes
                anchors.right: parent.right
                anchors.rightMargin: 13
                anchors.top: parent.top
                anchors.topMargin: 12
            }
        }

        // ---- la page de l'éditeur
        WebEngineView {
            id: vue
            objectName: "vue"
            anchors.top: tete.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            profile: profilWeb
            url: backend.adresse
            backgroundColor: Theme.window
            settings.javascriptCanOpenWindows: false
            settings.errorPageEnabled: false        // une page qui ne s'ouvre pas : notre message, pas celui du moteur
            property bool echec: false
            onLoadingChanged: function (chargement) {
                if (chargement.status === WebEngineView.LoadSucceededStatus) {
                    echec = false
                    if (backend.etat === "lecture") {
                        // la liste des jeux, que la page du compte donne en texte (Battle.net)
                        var lue = vue.url.toString()
                        vue.runJavaScript("document.body ? document.body.innerText : ''", function (t) { backend.texte(lue, typeof t === "string" ? t : "") })
                    } else {
                        backend.pageChargee(vue.url.toString())
                    }
                } else if (chargement.status === WebEngineView.LoadFailedStatus) {
                    if (backend.etat === "lecture") backend.texte(vue.url.toString(), "")
                    else echec = true
                } else if (chargement.status === WebEngineView.LoadStartedStatus) {
                    echec = false
                }
            }
            Connections { target: backend; function onNaviguer(adresse) { vue.url = adresse } }
            // une page qui veut ouvrir une autre fenêtre (connexion par un autre service) : elle s'ouvre ici
            onNewWindowRequested: function (demande) { vue.url = demande.requestedUrl }
            // la session se lit sur la page de l'éditeur une fois la connexion faite (Ubisoft)
            Timer {
                interval: 1000
                repeat: true
                running: backend.lecture !== "" && backend.etat === "page"
                onTriggered: if (!vue.loading && backend.chezEditeur(vue.url.toString()))
                                 vue.runJavaScript(backend.lecture, function (lu) { if (typeof lu === "string") backend.lu(lu) })
            }
        }
        // avancement du chargement : un trait fin sous l'en-tête
        Rectangle {
            anchors.top: tete.bottom
            anchors.left: parent.left
            height: 2
            width: parent.width * vue.loadProgress / 100
            color: Theme.accent
            visible: vue.loading
        }
        Rectangle { anchors.top: tete.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: Theme.hairline; visible: !vue.loading }

        // ---- la page ne s'est pas ouverte
        Rectangle {
            anchors.fill: vue
            visible: vue.echec && backend.etat === "page"
            color: Theme.window
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(360, parent.width - 48)
                spacing: 10
                Label { Layout.fillWidth: true; text: "La page de connexion ne s'est pas ouverte"; font.pixelSize: 16; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter }
                Label {
                    Layout.fillWidth: true
                    text: "Vérifiez la connexion à Internet, puis réessayez."
                    color: Theme.inkSoft
                    wrapMode: Text.WordWrap
                    elide: Text.ElideNone
                    horizontalAlignment: Text.AlignHCenter
                }
                Button {
                    id: encore
                    Layout.alignment: Qt.AlignHCenter
                    Layout.topMargin: 6
                    text: "Réessayer"
                    implicitHeight: 32
                    leftPadding: 16; rightPadding: 16
                    font.family: Theme.face; font.pixelSize: 13; font.weight: Font.DemiBold
                    contentItem: Text { text: encore.text; font: encore.font; color: Theme.surAccent; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    background: Rectangle { radius: Theme.rayonBouton; color: encore.down ? Qt.darker(Theme.accent, 1.12) : Theme.accent }
                    onClicked: { vue.echec = false; vue.url = backend.adresse }
                }
            }
        }

        // ---- connecté : on le dit (pendant qu'on lit la liste des jeux, puis une fois fini), la fenêtre se ferme toute seule
        Rectangle {
            anchors.fill: vue
            visible: backend.etat === "fini" || backend.etat === "lecture"
            color: Theme.window
            ColumnLayout {
                anchors.centerIn: parent
                spacing: 8
                Label { Layout.alignment: Qt.AlignHCenter; text: "Connecté à " + backend.nom; font.pixelSize: 17; font.weight: Font.DemiBold }
                Label { Layout.alignment: Qt.AlignHCenter; text: backend.etat === "lecture" ? "Lecture de vos jeux…" : "Vos jeux arrivent dans la bibliothèque."; color: Theme.inkSoft }
            }
        }
    }
}
