#!/usr/bin/python3
"""Les fonds d'AetherOS : l'horizon de la Terre, de nuit au lever du soleil (thème sombre) ou de jour (thème clair).

Image calculée de bout en bout (aucune photo, aucune texture venue d'ailleurs) : elle est à nous, nette à
n'importe quelle taille, et toujours la même (les tirages au sort partent d'une graine fixe).

    terre_de_nuit.py sortie.jpg [largeur [graine [jour]]]      (7680 par défaut ; il faut numpy et ffmpeg)

Avec « jour », c'est le même endroit (mêmes terres, mêmes nuages) vu en plein jour.

La Terre est une sphère vue de très près du bord : un grand cercle dont on ne voit que le haut. Chaque
point du sol est repéré par deux angles, `a` le long de l'horizon et `b` en s'éloignant de lui ; près de
l'horizon le sol est vu rasant, donc très tassé, comme en vrai.
"""
import subprocess
import sys

import numpy as np

REF = 7680                      # largeur pour laquelle les tailles ci-dessous sont données
RAPPORT = 9 / 16
RAYON = 10000                   # rayon du cercle de la Terre
SOMMET = 0.5 + 80 / 4320        # hauteur du point le plus haut de l'horizon (part de la hauteur)
DOMAINE = 0.96                  # étendue, en radians, du morceau de sol décrit (dans les deux sens)
GRAINE = 7                      # le tirage retenu : c'est lui qui dessine les terres et les villes
f4 = np.float32


def lisse(x):
    return x * x * (3 - 2 * x)


def bruit(rng, n, octaves, base=3, persistance=0.5):
    """Bruit fractal n×n dans [0, 1] : des grilles de valeurs au hasard, lissées, de plus en plus fines."""
    total = np.zeros((n, n), f4)
    poids, somme = 1.0, 0.0
    for o in range(octaves):
        g = base * 2 ** o
        grille = rng.random((g + 1, g + 1), dtype=f4)
        x = np.linspace(0, g, n, endpoint=False, dtype=f4)
        i = np.minimum(x.astype(np.int32), g - 1)
        f = lisse(x - i)
        haut = grille[np.ix_(i, i)] * (1 - f)[None, :] + grille[np.ix_(i, i + 1)] * f[None, :]
        bas = grille[np.ix_(i + 1, i)] * (1 - f)[None, :] + grille[np.ix_(i + 1, i + 1)] * f[None, :]
        total += poids * (haut * (1 - f)[:, None] + bas * f[:, None])
        somme += poids
        poids *= persistance
    return total / somme


def lire(champ, u, v):
    """Valeur d'un champ carré aux points (u, v) de [0, 1], entre les cases."""
    n = champ.shape[0]
    x = np.clip(u, 0, 1) * (n - 1)
    y = np.clip(v, 0, 1) * (n - 1)
    i = np.minimum(x.astype(np.int32), n - 2)
    j = np.minimum(y.astype(np.int32), n - 2)
    fx, fy = x - i, y - j
    return ((champ[j, i] * (1 - fx) + champ[j, i + 1] * fx) * (1 - fy)
            + (champ[j + 1, i] * (1 - fx) + champ[j + 1, i + 1] * fx) * fy)


def flou(image, rayon):
    """Flou doux (trois moyennes glissantes de suite, presque une cloche)."""
    r = max(1, int(round(rayon)))
    for _ in range(3):
        for axe in (0, 1):
            c = np.cumsum(np.pad(image, [(r + 1, r) if a == axe else (0, 0) for a in (0, 1)], mode="edge"),
                          axis=axe, dtype=np.float64)
            n = image.shape[axe]
            coupe = [slice(None)] * 2
            coupe[axe] = slice(2 * r + 1, 2 * r + 1 + n)
            debut = [slice(None)] * 2
            debut[axe] = slice(0, n)
            image = ((c[tuple(coupe)] - c[tuple(debut)]) / (2 * r + 1)).astype(f4)
    return image


def poser(image, x, y, force):
    """Ajoute des points lumineux à des positions entre les pixels."""
    h, l = image.shape
    ok = (x >= 0) & (x < l - 1) & (y >= 0) & (y < h - 1)
    x, y, force = x[ok], y[ok], force[ok]
    i, j = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - i).astype(f4), (y - j).astype(f4)
    plat = image.reshape(-1)
    for di, dj, p in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        np.add.at(plat, (j + dj) * l + i + di, force * p)


# ---------------------------------------------------------------- le sol : terres, nuages, lumières
def sol(rng):
    """Les champs du sol sur le domaine [a, b] : terres (0 mer, 1 terre), nuages, peuplement."""
    n = 2048
    relief = bruit(rng, n, 7, base=2, persistance=0.55)
    terres = lisse(np.clip((relief - 0.475) / 0.035, 0, 1))
    cote = np.exp(-((relief - 0.49) / 0.03) ** 2)                  # près du rivage
    peuple = bruit(rng, n, 6, base=3, persistance=0.6)
    peuple = np.clip((peuple - 0.36) / 0.4, 0, 1) ** 2 * terres * (0.35 + 1.6 * cote)
    # le monde est inventé : on peuple surtout la bande que les écrans montrent, sous l'horizon
    b = np.linspace(0, DOMAINE, n, dtype=f4)[:, None]
    bande = lisse(np.clip((b - 0.05) / 0.06, 0, 1)) * (0.30 + 0.70 * (1 - lisse(np.clip((b - 0.40) / 0.22, 0, 1))))
    peuple = peuple * bande
    # nuages : un bruit étiré dans le sens du vent, déformé par un autre pour faire des volutes
    u, v = np.meshgrid(np.linspace(0, 1, n, dtype=f4), np.linspace(0, 1, n, dtype=f4))
    pli = bruit(rng, n, 4, base=2)
    pli2 = bruit(rng, n, 4, base=2)
    brut = bruit(rng, n, 8, base=3, persistance=0.58)
    nuages = lire(brut, u * 0.55 + 0.22 * pli, v * 0.80 + 0.16 * pli2)
    nuages = lisse(np.clip((nuages - 0.50) / 0.20, 0, 1))
    voile = bruit(rng, n, 5, base=2)
    nuages = np.clip(nuages * (0.35 + 0.9 * voile), 0, 1)
    return terres, nuages, peuple, relief


def lumieres(rng, peuple):
    """Les lumières des villes : (a, b, force). Des agglomérations de toutes tailles, faites de quartiers,
    les routes entre elles et les villages semés autour."""
    px = 1 / RAYON                                                               # un pixel de sol, en radians
    n = 60000
    a = (rng.random(n) - 0.5) * DOMAINE
    b = rng.random(n) * DOMAINE
    garde = rng.random(n) < lire(peuple, a / DOMAINE + 0.5, b / DOMAINE) * 0.8
    a, b = a[garde], b[garde]
    taille = np.minimum((1 - rng.random(a.size)) ** (-1 / 1.1), 160.0)           # quelques très grandes villes
    ordre = np.argsort(-taille)
    a, b, taille = a[ordre], b[ordre], taille[ordre]
    pa, pb, pf = [], [], []
    for xa, xb, t in zip(a, b, taille):
        rayon = 13.0 * t ** 0.5 * px
        quartiers = 1 + int(t ** 0.62)
        qd = rng.exponential(1.0, quartiers) * rayon * 0.42
        qd[0] = 0
        qang = rng.random(quartiers) * 2 * np.pi
        qa, qb = xa + qd * np.cos(qang), xb + qd * np.sin(qang)
        qpoids = np.exp(-qd / (rayon * 0.6)) * rng.lognormal(0, 0.5, quartiers)
        k = int(130 * t ** 0.92) + 8
        q = rng.choice(quartiers, k, p=qpoids / qpoids.sum())
        d = rng.exponential(1.0, k) ** 1.2 * rayon * (0.10 + 0.22 * qpoids[q] / qpoids.max())
        angle = rng.random(k) * 2 * np.pi
        pa.append(qa[q] + d * np.cos(angle))
        pb.append(qb[q] + d * np.sin(angle))
        pf.append(rng.lognormal(-0.2, 0.8, k) * (0.45 + np.exp(-d / (rayon * 0.12))))
    # les routes : chaque ville rejoint ses voisines plus grandes, en pointillé de bourgs
    for i in range(1, a.size):
        if taille[i] < 2.0 and rng.random() < 0.5:
            continue
        da, db = a[:i] - a[i], b[:i] - b[i]
        dist = np.hypot(da, db)
        for j in np.argsort(dist)[:2 if taille[i] > 8 else 1]:
            if dist[j] > 800 * px:
                continue
            k = max(3, int(dist[j] / px / 2.2))
            s = np.sort(rng.random(k))
            courbe = (np.sin(s * np.pi) * rng.normal(0, 0.14) + np.sin(s * 2 * np.pi) * rng.normal(0, 0.06)) * dist[j]
            bourg = np.maximum(0, np.sin(s * rng.uniform(6, 30) + rng.random() * 6)) ** 6      # des grappes le long du chemin
            pa.append(a[i] + da[j] * s - db[j] / (dist[j] + 1e-9) * courbe + rng.normal(0, 3.5 * px, k))
            pb.append(b[i] + db[j] * s + da[j] / (dist[j] + 1e-9) * courbe + rng.normal(0, 3.5 * px, k))
            pf.append(rng.lognormal(-1.9, 0.9, k) * (0.25 + 1.6 * bourg) * (rng.random(k) < 0.6))
    # villages
    n = 1500000
    va, vb = (rng.random(n) - 0.5) * DOMAINE, rng.random(n) * DOMAINE
    garde = rng.random(n) < lire(peuple, va / DOMAINE + 0.5, vb / DOMAINE) ** 0.8 * 0.9
    pa.append(va[garde])
    pb.append(vb[garde])
    pf.append(rng.lognormal(-1.9, 1.0, int(garde.sum())))
    return np.concatenate(pa).astype(f4), np.concatenate(pb).astype(f4), np.concatenate(pf).astype(f4)


# ---------------------------------------------------------------- l'image
def rendre(largeur=REF, graine=None, jour=False):
    rng = np.random.default_rng(GRAINE if graine is None else graine)
    k = largeur / REF
    l, h = largeur, int(round(largeur * RAPPORT))
    rayon = RAYON * k
    cx, sommet = l / 2, h * SOMMET
    cy = sommet + rayon
    terres, nuages, peuple, relief = sol(rng)
    if jour:
        return rendre_jour(rng, l, h, k, rayon, cx, cy, sommet, terres, nuages, relief)
    la, lb, lf = lumieres(rng, peuple)

    # --- les lumières des villes, posées là où on les voit (tassées vers l'horizon)
    villes = np.zeros((h, l), f4)
    r = rayon * np.cos(lb)
    x, y = cx + r * np.sin(la), cy - r * np.cos(la)
    couvert = lire(nuages, la / DOMAINE + 0.5, lb / DOMAINE)
    rasant = np.sin(np.clip(lb, 0, None))                         # 0 à l'horizon : l'air épais éteint les lumières
    force = lf * (1 - 0.92 * couvert) * np.exp(-0.16 / (rasant + 0.02)) * (lb > 0)
    poser(villes, x.astype(np.float64), y.astype(np.float64), (force * 1.25).astype(f4))
    net = flou(villes, 0.8 * k) if k >= 1.25 else villes
    halo = flou(villes, 3 * k) * 0.45 + flou(villes, 14 * k) * 0.22 + flou(villes, 60 * k) * 0.25
    villes = net + halo

    # --- les étoiles
    etoiles = np.zeros((h, l, 3), f4)
    n = max(300, int(42000 * k * k))
    sx, sy = rng.random(n) * (l - 1), rng.random(n) * (h - 1)
    eclat = np.minimum(0.012 * (1 - rng.random(n)) ** -0.75, 2.5).astype(f4)
    chaud = rng.random(n).astype(f4)[:, None]
    teinte = (1 - chaud) * np.array([0.72, 0.84, 1.0], f4) + chaud * np.array([1.0, 0.90, 0.76], f4)
    gros = np.clip(0.75 + 0.5 * np.log10(eclat / 0.012 + 1), 0.75, 2.4) * max(k, 0.6)
    portee = int(np.ceil(3 * gros.max()))
    for dy in range(-portee, portee + 1):
        for dx in range(-portee, portee + 1):
            ix, iy = np.rint(sx).astype(np.int64) + dx, np.rint(sy).astype(np.int64) + dy
            ok = (ix >= 0) & (ix < l) & (iy >= 0) & (iy < h)
            p = np.exp(-((ix - sx) ** 2 + (iy - sy) ** 2) / (2 * gros ** 2)) / (gros ** 2) * eclat
            p = np.where(p > 1e-4, p, 0).astype(f4)
            for c in range(3):
                np.add.at(etoiles[:, :, c].reshape(-1), (iy * l + ix)[ok], (p * teinte[:, c])[ok])

    # --- le reste se calcule ligne par ligne, par bandes
    image = np.zeros((h, l, 3), np.uint8)
    xs = (np.arange(l, dtype=f4) + 0.5 - cx)[None, :]
    soleil_y = sommet - 1 * k
    bleu_nuit, terre_nuit = np.array([0.0016, 0.0030, 0.0075], f4), np.array([0.0030, 0.0034, 0.0050], f4)
    pas = 256
    for y0 in range(0, h, pas):
        y1 = min(h, y0 + pas)
        ys = (np.arange(y0, y1, dtype=f4) + 0.5)[:, None]
        monte = cy - ys
        r = np.hypot(xs, monte)
        d = (r - rayon) / k                                         # distance à l'horizon, en pixels de référence (+ : le ciel)
        dedans = np.clip(0.5 - d * k, 0, 1)[:, :, None]             # 1 sur la Terre, bord adouci
        a = np.arctan2(xs, monte)
        b = np.arccos(np.clip(r / rayon, 0, 1))
        u, v = a / DOMAINE + 0.5, b / DOMAINE
        nuage = lire(nuages, u, v)[:, :, None]
        terre = lire(terres, u, v)[:, :, None]
        rs = np.hypot(xs, ys - soleil_y) / k                        # distance au soleil
        cote_soleil = np.exp(-(a / 0.12) ** 2)[:, :, None]         # 1 sous le soleil, 0 loin le long de l'horizon
        fond = np.clip(-d, 0, None)[:, :, None]                     # profondeur sous l'horizon
        haut = np.clip(d, 0, None)[:, :, None]

        # la Terre de nuit : mers, terres, nuages à peine visibles
        sol_ = bleu_nuit * (1 - terre) + terre_nuit * terre
        sol_ = sol_ * (1 - 0.6 * nuage) + nuage * np.array([0.012, 0.0135, 0.018], f4)
        # l'aube : sous le soleil, l'air et les nuages s'éclairent, de plus en plus faiblement en s'éloignant
        aube = 0.20 * cote_soleil * np.exp(-fond / 420) + 0.05 * np.exp(-(a / 0.30) ** 2)[:, :, None] * np.exp(-fond / 900)
        sol_ = sol_ + aube * (np.array([0.030, 0.046, 0.075], f4) * (1 - 0.3 * terre)
                              + nuage * np.array([0.26, 0.20, 0.16], f4))
        # reflet du soleil sur la mer, juste sous lui
        reflet = np.exp(-(xs / k / 230) ** 2)[:, :, None] * np.exp(-fond / 260) * (1 - terre) * (1 - nuage)
        sol_ = sol_ + reflet * np.array([0.040, 0.022, 0.012], f4)
        # les villes
        lum = villes[y0:y1][:, :, None]
        sol_ = sol_ + lum * np.array([1.0, 0.49, 0.16], f4) + (lum ** 2) * np.array([0.10, 0.10, 0.08], f4)
        # l'air vu par la tranche, juste sous l'horizon : un liseré bleu
        lisere = (0.22 + 0.78 * np.exp(-np.abs(a) / 0.17))[:, :, None]
        sol_ = sol_ + lisere * (np.exp(-fond / 26) * np.array([0.11, 0.30, 0.70], f4)
                                + np.exp(-fond / 170) * np.array([0.010, 0.030, 0.085], f4))

        # le ciel : étoiles, puis la fine ligne de l'atmosphère et son halo
        ciel = etoiles[y0:y1] + np.array([0.0006, 0.0008, 0.0016], f4)
        ciel = ciel + lisere * (np.exp(-haut / 9) * np.array([0.95, 1.25, 1.75], f4)
                                + np.exp(-haut / 42) * np.array([0.045, 0.14, 0.42], f4)
                                + np.exp(-haut / 260) * np.array([0.0015, 0.006, 0.020], f4))
        lin = sol_ * dedans + ciel * (1 - dedans)

        # le soleil, tout au début de son lever : il n'est pas encore sorti, on n'en voit qu'un éclat écrasé sur
        # l'horizon, puis des lueurs chaudes de plus en plus larges et faibles
        rs = rs[:, :, None]
        ecrase = np.hypot(xs / 2.6, ys - soleil_y)[:, :, None] / k
        voile_terre = 1 - 0.55 * dedans * (1 - np.exp(-fond / 500))
        lin = lin + (np.exp(-(ecrase / 7) ** 2) * 2.6
                     + np.exp(-ecrase / 22) * np.array([1.0, 0.74, 0.50], f4)
                     + np.exp(-rs / 95) * np.array([0.20, 0.105, 0.058], f4) * voile_terre
                     + np.exp(-rs / 300) * np.array([0.045, 0.026, 0.019], f4) * voile_terre
                     + (0.004 / (1 + (rs / 900) ** 2)) * np.array([1.0, 0.62, 0.52], f4) * voile_terre)
        # le long de l'horizon, la lumière file de part et d'autre : orangée contre la Terre, plus claire au centre
        file_ = np.exp(-np.abs(d)[:, :, None] / 5) * np.exp(-np.abs(xs / k)[:, :, None] / 800)
        lin = lin + file_ * np.array([0.95, 0.60, 0.36], f4)

        # du linéaire à l'écran : épaules douces, gamma, et un grain infime contre les bandes dans les dégradés
        image[y0:y1] = ecran(rng, lin)
    return image


def ecran(rng, lin, expo=1.35):
    """Du linéaire à l'écran : épaules douces, gamma, et un grain infime contre les bandes dans les dégradés."""
    lin = 1 - np.exp(-lin * expo)
    vu = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 1e-9), 1 / 2.4) - 0.055)
    grain = (rng.random(vu.shape, dtype=f4) + rng.random(vu.shape, dtype=f4) - 1) / 255
    return np.clip((vu + grain) * 255 + 0.5, 0, 255).astype(np.uint8)


def rendre_jour(rng, l, h, k, rayon, cx, cy, sommet, terres, nuages, relief):
    """La même planète en plein jour : la mer bleue, quelques terres, des nuages blancs, et l'air qui
    blanchit tout vers l'horizon."""
    image = np.zeros((h, l, 3), np.uint8)
    xs = (np.arange(l, dtype=f4) + 0.5 - cx)[None, :]
    soleil_y = sommet - 46 * k
    n = 4096
    systemes = bruit(rng, 1024, 5, base=2)                          # où le ciel est chargé
    pli, pli2 = bruit(rng, 1024, 4, base=2), bruit(rng, 1024, 4, base=2)
    doux = bruit(rng, n, 5, base=5, persistance=0.6)                # les nuages vus de loin
    fin = bruit(rng, n, 4, base=160, persistance=0.6)               # leur grain, vu de près
    c = lambda *v: np.array(v, f4)

    def ciel_charge(u, v, net):
        """Épaisseur des nuages en (u, v) ; `net` : part du grain fin (il s'efface vers l'horizon, trop tassé)."""
        du, dv = lire(pli, u, v) - 0.5, lire(pli2, u, v) - 0.5
        uu, vv = u * 0.80 + 0.1 + 0.20 * du, v * 0.80 + 0.1 + 0.16 * dv
        champ = 0.72 * lire(doux, uu, vv) + 0.28 * (0.5 + (lire(fin, uu, vv) - 0.5) * net)
        seuil = 0.60 - 0.17 * lisse(np.clip((lire(systemes, u, v) - 0.40) / 0.25, 0, 1))
        return np.clip((champ - seuil) / 0.085, 0, 6)

    pas = 256
    for y0 in range(0, h, pas):
        y1 = min(h, y0 + pas)
        ys = (np.arange(y0, y1, dtype=f4) + 0.5)[:, None]
        monte = cy - ys
        r = np.hypot(xs, monte)
        d = (r - rayon) / k
        dedans = np.clip(0.5 - d * k, 0, 1)[:, :, None]
        a = np.arctan2(xs, monte)
        b = np.arccos(np.clip(r / rayon, 0, 1))
        u, v = a / DOMAINE + 0.5, b / DOMAINE
        rasant = np.sqrt(np.clip(1 - (r / rayon) ** 2, 0, 1))
        net = lisse(np.clip((rasant - 0.06) / 0.22, 0, 1))
        haut_sol = lire(relief, u, v)
        terre = lisse(np.clip((haut_sol - 0.555) / 0.03, 0, 1))[:, :, None]         # de jour, on ne garde que les hautes terres
        epais = ciel_charge(u, v, net)
        vers = ciel_charge(u, v + 0.0025, net)
        nuage = lisse(np.clip(epais, 0, 1))[:, :, None]
        fond = np.clip(-d, 0, None)[:, :, None]
        haut = np.clip(d, 0, None)[:, :, None]
        cote_soleil = np.exp(-(a / 0.22) ** 2)[:, :, None]

        # la mer (plus claire près des côtes), les terres (ocre, neige sur les sommets), puis les nuages
        rivage = np.exp(-((haut_sol - 0.548) / 0.012) ** 2)[:, :, None]
        mer = c(0.006, 0.060, 0.280) + rivage * c(0.0, 0.07, 0.06)
        monts = np.clip((haut_sol - 0.56) / 0.10, 0, 1)[:, :, None]
        pays = c(0.050, 0.070, 0.030) * (1 - monts) + c(0.150, 0.118, 0.072) * monts
        pays = pays + lisse(np.clip((monts - 0.70) / 0.2, 0, 1)) * (c(0.74, 0.77, 0.82) - pays)
        sol_ = mer * (1 - terre) + pays * terre
        # reflet du soleil sur la mer, large et doux
        reflet = np.exp(-(xs / k / 620) ** 2)[:, :, None] * np.exp(-fond / 620) * (1 - terre)
        sol_ = sol_ + reflet * c(0.03, 0.045, 0.06)
        # les nuages, éclairés depuis l'horizon : le bord tourné vers le soleil est blanc, le cœur un peu gris
        eclaire = np.clip(0.88 + 0.50 * (vers - epais), 0.62, 1.12)[:, :, None]
        coeur = 1 - 0.10 * np.clip((epais - 1) / 3, 0, 1)[:, :, None]
        sol_ = sol_ * (1 - nuage) + c(0.74, 0.76, 0.80) * eclaire * coeur * nuage
        # l'air : vu rasant, il bleuit puis blanchit le sol de plus en plus vers l'horizon
        air = 1 - np.exp(-0.050 / (rasant[:, :, None] + 0.010))
        brume = c(0.16, 0.40, 0.85) * (1 - air) + (c(0.42, 0.60, 0.88) * (0.88 + 0.12 * cote_soleil)
                                                  + cote_soleil * c(0.10, 0.06, 0.01)) * air
        sol_ = sol_ * (1 - air) + brume * air

        # le ciel : blanc lumineux sur l'horizon, puis de plus en plus bleu
        ciel = (np.exp(-haut / 30) * (c(0.30, 0.27, 0.19) + cote_soleil * c(0.08, 0.05, 0.01))
                + np.exp(-haut / 210) * c(0.10, 0.15, 0.20)
                + np.exp(-haut / 1150) * c(0.040, 0.100, 0.230)
                + c(0.030, 0.085, 0.300))
        lin = sol_ * dedans + ciel * (1 - dedans)

        # le soleil du matin, bas dans la brume : une lueur blanche, sans disque dur
        rs = (np.hypot(xs, ys - soleil_y) / k)[:, :, None]
        lin = lin + (np.exp(-(rs / 20) ** 2) * 0.9 + np.exp(-rs / 55) * c(0.30, 0.27, 0.22)
                     + np.exp(-rs / 300) * c(0.08, 0.07, 0.055))
        image[y0:y1] = ecran(rng, lin, 1.1)
    return image


def main(args):
    if not args:
        print(__doc__)
        return 2
    largeur = int(args[1]) if len(args) > 1 else REF
    image = rendre(largeur, int(args[2]) if len(args) > 2 else GRAINE, len(args) > 3 and args[3] == "jour")
    h, l = image.shape[:2]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{l}x{h}",
                    "-i", "-", *(["-q:v", "1", "-pix_fmt", "yuvj444p"] if args[0].endswith(".jpg") else []), args[0]],
                   input=image.tobytes(), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
