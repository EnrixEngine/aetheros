// Les bulles : les notifications qui viennent d'arriver, empilées dans un coin de l'écran.
// La fenêtre qui les porte (Couche.qml ou Simple.qml) prend exactement cette taille.
import QtQuick
import AetherOS

Item {
    id: bulles
    readonly property int marge: 16
    readonly property bool enHaut: backend.position.indexOf("Top") === 0
    implicitWidth: 380 + 2 * marge
    implicitHeight: liste.contentHeight + 2 * marge
    Binding { target: Theme; property: "dark"; value: backend.dark }

    ListView {
        id: liste
        objectName: "bulles"
        x: bulles.marge; y: bulles.marge
        width: 380
        height: contentHeight
        interactive: false
        spacing: 10
        // la plus récente du côté du bord de l'écran
        verticalLayoutDirection: bulles.enHaut ? ListView.BottomToTop : ListView.TopToBottom
        model: backend.modeleBulles
        delegate: Item {
            id: ligne
            required property var fiche
            width: 380
            height: carte.height
            Carte {
                id: carte
                fiche: ligne.fiche
                onFerme: backend.fermer(ligne.fiche.id)
                onClic: backend.clic(ligne.fiche.id)
                onAction: (cle) => backend.action(ligne.fiche.id, cle)
                onSurvole: (dessus) => backend.survol(ligne.fiche.id, dessus)
                onLien: (adresse) => backend.ouvrirLien(adresse)
            }
        }
        add: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.duree; easing.type: Easing.OutCubic }
            NumberAnimation { property: "x"; from: 28; to: 0; duration: Theme.duree; easing.type: Easing.OutCubic }
        }
        remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.dureeBreve } }
        displaced: Transition { NumberAnimation { properties: "y"; duration: Theme.duree; easing.type: Easing.OutCubic } }
    }
}
