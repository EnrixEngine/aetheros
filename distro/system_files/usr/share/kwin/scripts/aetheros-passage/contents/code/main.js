// AetherOS : la souris passe d'un écran à l'autre même quand ils n'ont pas la même taille.
//
// KWin retient le pointeur dans l'écran le plus proche : là où le bord d'un écran ne touche pas son
// voisin (un écran moins haut posé à côté d'un plus grand), la souris bute. Sous Windows elle
// saute sur l'écran voisin (« faciliter le déplacement du curseur entre les écrans ») : c'est ce
// que fait ce script. Retour d'Enrix du 6 décembre 2026 : « l'écran étant pas de même taille ça bloque ».
//
// Un script de KWin sait où est le pointeur mais ne peut pas le déplacer : le saut est demandé au
// service org.aetheros.Passage (/usr/libexec/aetheros-passage), qui le fait par un pointeur virtuel.
// Rien ne se passe en plein écran (un jeu garde sa souris), ni quand tous les bords se touchent
// (le script ne suit alors même pas le pointeur).

var MARGE = 3;          // le pointeur arrive à quelques points du bord, pas dessus
var REPOS = 150;        // millisecondes sans nouveau saut après un saut

function rect(g) {
    var x = g.x !== undefined ? g.x : g.left, y = g.y !== undefined ? g.y : g.top;
    return { x: Math.round(x), y: Math.round(y), w: Math.round(g.width), h: Math.round(g.height) };
}

// Les morceaux de [a, b) que ne couvre aucun des intervalles donnés.
function decouverts(a, b, couverts) {
    var libres = [[a, b]];
    couverts.forEach(function (c) {
        var suite = [];
        libres.forEach(function (l) {
            if (c[1] <= l[0] || c[0] >= l[1]) { suite.push(l); return; }
            if (c[0] > l[0]) suite.push([l[0], c[0]]);
            if (c[1] < l[1]) suite.push([c[1], l[1]]);
        });
        libres = suite;
    });
    return libres;
}

function ecart(a0, a1, b0, b1) {        // distance entre deux intervalles (0 s'ils se recouvrent)
    return Math.max(0, Math.max(a0, b0) - Math.min(a1, b1));
}

// Les bords sans voisin derrière lesquels un autre écran existe pourtant.
// Chaque zone : { cote, bord (coordonnée où le pointeur bute), de, a (étendue le long du bord), vers (l'écran d'arrivée) }
function zones(ecrans) {
    var liste = [];
    ecrans.forEach(function (A) {
        var autres = ecrans.filter(function (B) { return B !== A; });
        // côté gauche et côté droit : le bord est vertical, on se déplace en x
        [["gauche", A.x - 1, A.x], ["droite", A.x + A.w, A.x + A.w - 1]].forEach(function (c) {
            var dehors = c[1];
            var touche = autres.filter(function (B) { return dehors >= B.x && dehors < B.x + B.w; })
                               .map(function (B) { return [B.y, B.y + B.h]; });
            var plus_loin = autres.filter(function (B) { return c[0] === "gauche" ? B.x + B.w <= A.x : B.x >= A.x + A.w; });
            decouverts(A.y, A.y + A.h, touche).forEach(function (l) {
                var mieux = null, note = Infinity;
                plus_loin.forEach(function (B) {
                    var n = ecart(l[0], l[1], B.y, B.y + B.h) * 4 + (c[0] === "gauche" ? A.x - (B.x + B.w) : B.x - (A.x + A.w));
                    if (n < note) { note = n; mieux = B; }
                });
                if (mieux) liste.push({ cote: c[0], bord: c[2], de: l[0], a: l[1], vers: mieux });
            });
        });
        // haut et bas : le bord est horizontal, on se déplace en y
        [["haut", A.y - 1, A.y], ["bas", A.y + A.h, A.y + A.h - 1]].forEach(function (c) {
            var dehors = c[1];
            var touche = autres.filter(function (B) { return dehors >= B.y && dehors < B.y + B.h; })
                               .map(function (B) { return [B.x, B.x + B.w]; });
            var plus_loin = autres.filter(function (B) { return c[0] === "haut" ? B.y + B.h <= A.y : B.y >= A.y + A.h; });
            decouverts(A.x, A.x + A.w, touche).forEach(function (l) {
                var mieux = null, note = Infinity;
                plus_loin.forEach(function (B) {
                    var n = ecart(l[0], l[1], B.x, B.x + B.w) * 4 + (c[0] === "haut" ? A.y - (B.y + B.h) : B.y - (A.y + A.h));
                    if (n < note) { note = n; mieux = B; }
                });
                if (mieux) liste.push({ cote: c[0], bord: c[2], de: l[0], a: l[1], vers: mieux });
            });
        });
    });
    return liste;
}

function borne(v, a, b) { return Math.max(a, Math.min(b, v)); }

// Où poser le pointeur qui bute en (x, y) sur cette zone : le point le plus proche de l'écran d'arrivée.
function arrivee(zone, x, y) {
    var B = zone.vers;
    var px = borne(x, B.x + MARGE, B.x + B.w - 1 - MARGE), py = borne(y, B.y + MARGE, B.y + B.h - 1 - MARGE);
    if (zone.cote === "gauche") px = B.x + B.w - 1 - MARGE;
    else if (zone.cote === "droite") px = B.x + MARGE;
    else if (zone.cote === "haut") py = B.y + B.h - 1 - MARGE;
    else py = B.y + MARGE;
    return { x: px, y: py };
}

// Le pointeur vient de passer de (ax, ay) à (x, y) : faut-il sauter, et où ? Il saute quand il
// ARRIVE sur un bord sans voisin en allant vers lui ; glisser le long du bord ne déclenche rien.
function saut(liste, ax, ay, x, y) {
    for (var i = 0; i < liste.length; i++) {
        var z = liste[i], vertical = z.cote === "gauche" || z.cote === "droite";
        var sur = vertical ? x : y, le_long = vertical ? y : x, avant = vertical ? ax : ay;
        if (sur !== z.bord || le_long < z.de || le_long >= z.a) continue;
        var venait = (z.cote === "gauche" || z.cote === "haut") ? avant > z.bord : avant < z.bord;
        if (venait) return arrivee(z, x, y);
    }
    return null;
}

if (typeof workspace !== "undefined") {
    var liste = [], suivi = false, ax = 0, ay = 0, dernier = 0, suivis = [];

    var bouge = function () {
        var p = workspace.cursorPos, x = p.x, y = p.y;
        var ou = saut(liste, ax, ay, x, y);
        ax = x; ay = y;
        if (!ou) return;
        var t = Date.now();
        if (t - dernier < REPOS) return;
        var w = workspace.activeWindow;
        if (w && w.fullScreen) return;
        dernier = t;
        var g = workspace.virtualScreenGeometry;
        callDBus("org.aetheros.Passage", "/org/aetheros/Passage", "org.aetheros.Passage", "Aller",
                 (ou.x - g.x) + " " + (ou.y - g.y) + " " + g.width + " " + g.height);
    };

    var refaire = function () {
        var vues = workspace.screens, sorties = [], ecrans = [];
        for (var n = 0; n < vues.length; n++) sorties.push(vues[n]);
        suivis = suivis.filter(function (s) { return sorties.indexOf(s) >= 0; });
        for (var i = 0; i < sorties.length; i++) {
            ecrans.push(rect(sorties[i].geometry));
            if (suivis.indexOf(sorties[i]) < 0 && sorties[i].geometryChanged) {     // un écran déplacé ou redéfini
                suivis.push(sorties[i]);
                sorties[i].geometryChanged.connect(refaire);
            }
        }
        liste = zones(ecrans);
        if (liste.length && !suivi) {
            suivi = true;
            workspace.cursorPosChanged.connect(bouge);
            // réveille le service : son pointeur virtuel doit exister avant le premier saut
            callDBus("org.aetheros.Passage", "/org/aetheros/Passage", "org.aetheros.Passage", "Pret");
        } else if (!liste.length && suivi) {
            suivi = false;
            workspace.cursorPosChanged.disconnect(bouge);
        }
    };

    workspace.screensChanged.connect(refaire);
    workspace.virtualScreenGeometryChanged.connect(refaire);
    refaire();
} else if (typeof module !== "undefined") {
    module.exports = { zones: zones, saut: saut, decouverts: decouverts };      // pour les essais hors de KWin
}
