// Couleurs et police communes aux applis AetherOS. Chaque appli règle `dark` d'après le thème du système.
pragma Singleton
import QtQuick

QtObject {
    property bool dark: true
    // Rendu logiciel (machine virtuelle, mode sans échec) : pas d'animation d'ambiance, qui y occupe
    // plusieurs cœurs en continu. Réglé par aetheros_commun.regler_moteur().
    readonly property bool calme: typeof aetherosCalme !== "undefined" && aetherosCalme === true
    readonly property color ink: dark ? "#f5f5f7" : "#1d1d1f"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#62636a"
    readonly property color inkFaint: dark ? "#6e6e73" : "#93949b"
    readonly property color accent: "#3ee0e0"
    readonly property color accentInk: dark ? "#3ee0e0" : "#0a959b"     // accent lisible en trait fin
    readonly property color good: dark ? "#4ade9c" : "#12925a"
    readonly property color amber: dark ? "#f5c56b" : "#b97800"
    readonly property color red: dark ? "#ff6b6b" : "#d1383f"
    readonly property color hairline: veil(0.07)
    readonly property color surface: dark ? Qt.rgba(1, 1, 1, 0.055) : Qt.rgba(1, 1, 1, 0.72)
    readonly property color popup: dark ? "#1a1d24" : "#ffffff"
    // Verre dépoli : panneau principal, bord clair des cartes
    readonly property color glass: dark ? Qt.rgba(0.08, 0.09, 0.13, 0.52) : Qt.rgba(1, 1, 1, 0.55)
    readonly property color glassEdge: dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.85)
    readonly property color window: dark ? "#0b0d12" : "#e9edf3"
    readonly property string face: "Inter"

    // ---- Coins arrondis
    // Un élément logé près du bord d'un contenant arrondi en suit la courbe : les deux arcs ont le même
    // centre (coins concentriques). Aucun rayon intérieur ne s'écrit donc à la main, il se déduit du
    // contenant par rayonDedans().
    readonly property real rayonPanneau: 18     // panneau de verre des fenêtres, cartes, barre flottante
    readonly property real rayonFiche: 16       // fiches du Magasin, cartes et options de l'installateur
    // Boutons, champs et listes posés dans une carte, à une marge ordinaire de son bord
    readonly property real rayonBouton: rayonDedans(rayonPanneau, 18, 10)
    //   dehors : rayon du contenant ; ecart : distance entre les deux bords (bordure + marge) ;
    //   propre : rayon que l'élément aurait seul, loin de tout bord (par défaut celui du contenant).
    // Près du bord, rayon = dehors - ecart. Il ne descend pas sous la moitié du rayon du contenant
    // (sinon le coin paraît carré), puis revient au rayon propre quand l'élément s'éloigne du coin.
    function rayonDedans(dehors, ecart, propre) {
        var moitie = dehors / 2
        if (propre === undefined)
            propre = dehors
        if (ecart <= moitie)
            return dehors - ecart
        if (ecart <= dehors * 1.25)
            return moitie
        if (ecart >= dehors * 2)
            return propre
        return moitie + (propre - moitie) * (ecart - dehors * 1.25) / (dehors * 0.75)
    }
    // Dans l'autre sens : un anneau ou une lueur autour d'un élément (ecart = distance vers l'extérieur)
    function rayonDehors(dedans, ecart) { return dedans + ecart }
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
}
