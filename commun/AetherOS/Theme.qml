// Couleurs et police communes aux applis AetherOS. Chaque appli règle `dark` d'après le thème du système.
pragma Singleton
import QtQuick

QtObject {
    property bool dark: true
    // Rendu logiciel (machine virtuelle, mode sans échec) : pas d'animation d'ambiance, qui y occupe
    // plusieurs cœurs en continu. Réglé par aetheros_commun.regler_moteur().
    readonly property bool calme: typeof aetherosCalme !== "undefined" && aetherosCalme === true
    // Thème clair : tous les textes tiennent au moins 4,5 : 1 sur le blanc comme sur le verre posé sur un ciel
    // bleu (WCAG AA). Les couleurs vives (cyan #00c2ff, rouge, vert) restent pour les aplats ; un texte ou un
    // trait fin prend sa version foncée (accentInk, red, good, amber, info).
    readonly property color ink: dark ? "#f5f5f7" : "#1a1b1e"
    readonly property color inkSoft: dark ? "#a1a1a6" : "#55565d"
    readonly property color inkFaint: dark ? "#6e6e73" : "#666770"
    // ---- Palette (choisie par Enrix le 2026-12-05). Le cyan est le seul accent ; le bleu glacier
    // sert de contraste (information, second plan) ; le rouge et le vert ne disent qu'un état.
    readonly property var cyan: ["#001F2E", "#003E5C", "#007EA7", "#00C2FF", "#7BEFFF", "#E6FCFF"]   // Electric Cyan
    readonly property var glacier: ["#0A1F44", "#0D3E7C", "#1579E6", "#5BAFF9"]                     // Glacier Blue
    readonly property var rubis: ["#E11D3A", "#FF4757"]                                             // Ruby Red
    readonly property var pistache: ["#5B8F43", "#8FCF6A"]                                          // Pistachio
    readonly property color accent: cyan[3]
    readonly property color accentInk: dark ? cyan[3] : "#00607f"       // accent lisible en texte et en trait fin
    readonly property color accentVif: cyan[4]                           // lueur, liseré, point lumineux
    readonly property color accentPale: cyan[5]                          // cœur blanc d'une lueur
    readonly property color surAccent: cyan[0]                           // texte posé sur l'accent
    readonly property color info: dark ? glacier[3] : "#0e5cba"
    readonly property color good: dark ? pistache[1] : "#3a6a24"
    readonly property color amber: dark ? "#f5c56b" : "#80530a"
    readonly property color red: dark ? rubis[1] : "#bf1229"
    function teinte(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    readonly property color hairline: veil(0.07)
    readonly property color surface: dark ? Qt.rgba(1, 1, 1, 0.042) : Qt.rgba(1, 1, 1, 0.72)
    readonly property color popup: dark ? "#0e1015" : "#ffffff"
    // Verre dépoli : panneau principal, bord clair des cartes
    readonly property color glass: dark ? Qt.rgba(0.012, 0.016, 0.028, 0.7) : Qt.rgba(1, 1, 1, 0.68)
    readonly property color glassEdge: dark ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.85)
    readonly property color window: dark ? "#05060a" : "#e9edf3"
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

    // ---- Mouvement (charte commune à toutes les applis)
    // 1. Répondre tout de suite : un geste a un effet visible dès la première image, et rien ne dure
    //    plus de 0,4 s (au-delà, on a l'impression d'attendre).
    // 2. Tout s'interrompt : une animation repart de l'endroit où elle en est (Behavior), jamais de
    //    file d'attente ni d'écran bloqué le temps qu'elle finisse.
    // 3. Départ doux, arrivée douce ; ce qui entre ralentit en arrivant, ce qui sort accélère.
    // 4. Les éléments d'une page arrivent l'un après l'autre (Apparition), les premiers d'abord.
    // 5. Un léger dépassement (courbeRebond) seulement pour ce qui suit un geste : clic, glisser.
    // `allure` suit le réglage « Vitesse des animations » du bureau ; à 0, tout est immédiat.
    readonly property real allure: typeof aetherosAllure === "number" ? aetherosAllure : 1
    readonly property int dureeBreve: Math.round(120 * allure)      // réponse à un geste : survol, clic
    readonly property int duree: Math.round(200 * allure)           // changement d'état ou de place
    readonly property int dureeLongue: Math.round(320 * allure)     // panneau, zone qui s'ouvre
    readonly property int dureeApparition: Math.round(220 * allure) // entrée d'une carte
    readonly property int decalage: Math.round(30 * allure)         // entre deux cartes qui se suivent
    // Seule exception aux 0,4 s : une mesure (jauge, avancement) qui glisse vers sa nouvelle valeur.
    // Ce n'est pas la réponse à un geste, et un glissement lent se lit mieux.
    readonly property int dureeMesure: Math.round(600 * allure)
    readonly property int rangMax: 6                                // au-delà, elles arrivent ensemble : 6 × 30 + 220 = 400 ms
    readonly property int courbeEntree: Easing.OutCubic
    readonly property int courbeSortie: Easing.InCubic
    readonly property int courbeDeplacement: Easing.InOutCubic
    readonly property int courbeRebond: Easing.OutBack
    readonly property real rebond: 1.4                              // dépassement de courbeRebond, discret
    readonly property real enfonce: 0.97                            // échelle d'un bouton pendant le clic
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
}
