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
    function veil(a) { return dark ? Qt.rgba(1, 1, 1, a) : Qt.rgba(0, 0, 0, a * 0.75) }
}
