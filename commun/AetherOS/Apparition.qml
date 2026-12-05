// Entrée d'un élément : il apparaît en fondu en montant de quelques pixels, après ses voisins de rang
// inférieur (les cartes d'une page arrivent l'une après l'autre, toute la page en moins de 0,4 s).
//
//     Card { id: carte; Apparition { cible: carte } }              rang = sa place dans son parent
//     delegate: Fiche { id: f; Apparition { cible: f; rang: index } }
//
// L'animation ne retient rien : l'élément est utilisable dès qu'il est là, et s'il disparaît en route
// elle s'arrête avec lui. Sans animations (Theme.allure à 0), il est affiché tel quel.
import QtQuick

Item {
    id: app
    property Item cible: parent
    property int rang: -1                 // -1 : la place de la cible parmi les enfants visibles de son parent
    property real course: 10              // pixels parcourus en montant
    property bool actif: true             // faux : la cible s'affiche directement
    visible: false
    width: 0; height: 0

    function place() {
        if (rang >= 0 || !cible || !cible.parent)
            return Math.max(0, rang)
        var freres = cible.parent.children, n = 0
        for (var i = 0; i < freres.length; i++) {
            if (freres[i] === cible)
                return n
            if (freres[i].visible && freres[i].height > 0)
                n++
        }
        return 0
    }
    property real but: 1                  // l'opacité de la cible une fois arrivée (la sienne au départ)
    function jouer() {
        if (!cible || !actif || Theme.allure <= 0)
            return
        entree.stop()
        but = cible.opacity
        attente.duration = Math.min(place(), Theme.rangMax) * Theme.decalage
        cible.transform = [glisse]
        entree.start()
    }
    Translate { id: glisse }
    // Les animations écrivent dans la cible sans défaire ses liaisons : une opacité liée à un état
    // (carte désactivée, par exemple) continue de suivre cet état ensuite.
    SequentialAnimation {
        id: entree
        PropertyAction { target: app.cible; property: "opacity"; value: 0 }
        PropertyAction { target: glisse; property: "y"; value: app.course }
        PauseAnimation { id: attente }
        ParallelAnimation {
            NumberAnimation { target: app.cible; property: "opacity"; to: app.but; duration: Theme.dureeApparition; easing.type: Theme.courbeEntree }
            NumberAnimation { target: glisse; property: "y"; to: 0; duration: Theme.dureeApparition; easing.type: Theme.courbeEntree }
        }
    }
    Component.onCompleted: jouer()
}
