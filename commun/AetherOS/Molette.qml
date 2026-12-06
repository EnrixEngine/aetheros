// Défilement à la molette : un cran fait avancer d'un vrai pas, d'un mouvement court et lissé.
// À poser dans une zone qui défile (Flickable, ListView, GridView) :
//     Flickable { Molette {} … }
// Au pavé tactile, le contenu suit le doigt, au pixel près.
import QtQuick

WheelHandler {
    id: molette
    // la zone qui défile : d'office, celle où la molette est posée (Qt la range dans son contenu)
    property Flickable cible: parent instanceof Flickable ? parent
                            : parent && parent.parent instanceof Flickable ? parent.parent : null
    property real pas: 132              // pixels par cran de molette
    property real but: 0                // où le défilement en cours s'arrête
    signal bouge()                      // la molette vient de faire défiler

    target: null
    // Souris et pavé tactile : sous Wayland, certains défilements (pavé, souris sans crans, machine
    // virtuelle) n'arrivent pas comme ceux d'une molette classique ; on les prend tous, et on distingue ici.
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    enabled: cible !== null && cible.interactive && cible.visible

    readonly property real debut: cible ? cible.originY - cible.topMargin : 0
    readonly property real fin: cible ? Math.max(debut, cible.originY + cible.contentHeight - cible.height + cible.bottomMargin) : 0

    onWheel: (event) => {
        if (fin <= debut)
            return
        // geste au pavé tactile (il a un début et une fin) : le contenu suit le doigt, au pixel près
        if (event.phase !== Qt.NoScrollPhase) {
            if (event.pixelDelta.y === 0)
                return
            glisse.stop()
            cible.cancelFlick()
            cible.contentY = Math.max(debut, Math.min(fin, cible.contentY - event.pixelDelta.y))
            bouge()
            return
        }
        const crans = event.angleDelta.y / 120
        if (crans === 0)
            return
        const depart = glisse.running ? but : cible.contentY
        but = Math.max(debut, Math.min(fin, depart - crans * pas))
        bouge()
        cible.cancelFlick()
        glisse.to = but
        glisse.restart()
    }

    property NumberAnimation glisse: NumberAnimation {
        target: molette.cible
        property: "contentY"
        duration: Theme.duree
        easing.type: Theme.courbeEntree
    }
}
