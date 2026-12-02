#!/usr/bin/python3
"""Fabrique widgets/button.svg des thèmes de bureau AETHER et AETHER-clair.

Les boutons des éléments du bureau (notifications, fenêtres surgissantes de la barre) reprennent
ainsi ceux des Paramètres : fond voilé, liseré fin, coins arrondis, sans relief ni ombre.

    theme_boutons.py <dossier desktoptheme>
"""
import os
import sys

R = 8            # rayon des coins
S = 40           # côté d'un bouton modèle
PAD = 4          # marge vide autour des états dessinés en débord
ACCENT = {"AETHER": "#3ee0e0", "AETHER-clair": "#0a959b"}
INK = {"AETHER": "#ffffff", "AETHER-clair": "#000000"}


def piece(prefix, ox, ink, fill, line, line_ink=None, pad=0):
    """Les neuf morceaux d'un état : fond d'opacité `fill`, liseré d'un pixel d'opacité `line`.

    Plasma dessine le survol, le focus et l'ombre dans un cadre qui déborde du bouton de la largeur
    de leurs marges. Pour ces états, `pad` réserve cette marge, vide, autour du dessin : le contour
    retombe alors exactement sur le bord du bouton au lieu de flotter autour.
    """
    li = line_ink or ink
    a, t = ox + pad, pad                    # coin haut-gauche du bouton dessiné
    b, u = a + S, t + S                     # coin bas-droit
    r1 = R - 1
    c = R + pad                             # côté d'un morceau de coin
    w = S - 2 * R
    x0, x1, x2 = ox, ox + c, ox + c + w     # colonnes des morceaux
    y0, y1, y2 = 0, c, c + w                # lignes des morceaux

    def box(name, x, y, bw, bh, inner):
        return (f'<g id="{prefix}-{name}"><rect x="{x}" y="{y}" width="{bw}" height="{bh}" fill="#000" fill-opacity="0"/>'
                f'{inner}</g>\n')

    def p(d, color, op):
        return f'<path d="{d}" fill="{color}" fill-opacity="{op}"/>' if op else ""

    def r(x, y, rw, rh, color, op):
        return f'<rect x="{x}" y="{y}" width="{rw}" height="{rh}" fill="{color}" fill-opacity="{op}"/>' if op else ""

    out = ""
    out += box("topleft", x0, y0, c, c,
               p(f"M{a},{t+R} A{R},{R} 0 0 1 {a+R},{t} L{a+R},{t+1} A{r1},{r1} 0 0 0 {a+1},{t+R} Z", li, line)
               + p(f"M{a+1},{t+R} A{r1},{r1} 0 0 1 {a+R},{t+1} L{a+R},{t+R} Z", ink, fill))
    out += box("topright", x2, y0, c, c,
               p(f"M{b},{t+R} A{R},{R} 0 0 0 {b-R},{t} L{b-R},{t+1} A{r1},{r1} 0 0 1 {b-1},{t+R} Z", li, line)
               + p(f"M{b-1},{t+R} A{r1},{r1} 0 0 0 {b-R},{t+1} L{b-R},{t+R} Z", ink, fill))
    out += box("bottomleft", x0, y2, c, c,
               p(f"M{a},{u-R} A{R},{R} 0 0 0 {a+R},{u} L{a+R},{u-1} A{r1},{r1} 0 0 1 {a+1},{u-R} Z", li, line)
               + p(f"M{a+1},{u-R} A{r1},{r1} 0 0 0 {a+R},{u-1} L{a+R},{u-R} Z", ink, fill))
    out += box("bottomright", x2, y2, c, c,
               p(f"M{b},{u-R} A{R},{R} 0 0 1 {b-R},{u} L{b-R},{u-1} A{r1},{r1} 0 0 0 {b-1},{u-R} Z", li, line)
               + p(f"M{b-1},{u-R} A{r1},{r1} 0 0 1 {b-R},{u-1} L{b-R},{u-R} Z", ink, fill))
    out += box("top", x1, y0, w, c, r(x1, t, w, 1, li, line) + r(x1, t + 1, w, R - 1, ink, fill))
    out += box("bottom", x1, y2, w, c, r(x1, u - 1, w, 1, li, line) + r(x1, u - R, w, R - 1, ink, fill))
    out += box("left", x0, y1, c, w, r(a, y1, 1, w, li, line) + r(a + 1, y1, R - 1, w, ink, fill))
    out += box("right", x2, y1, c, w, r(b - 1, y1, 1, w, li, line) + r(b - R, y1, R - 1, w, ink, fill))
    out += box("center", x1, y1, w, w, r(x1, y1, w, w, ink, fill))
    if pad:
        for i, side in enumerate(("left", "top", "right", "bottom")):
            out += (f'<rect id="{prefix}-hint-{side}-margin" x="{ox + i * (pad + 2)}" y="{S + 2 * pad + 4}" '
                    f'width="{pad}" height="{pad}" fill="#000" fill-opacity="0"/>\n')
    return out


def button(theme):
    ink, accent = INK[theme], ACCENT[theme]
    states = [("normal", 0.05, 0.10, None), ("pressed", 0.12, 0.14, None), ("hover", 0.04, 0.10, None),
              ("focus", 0, 0.9, accent), ("shadow", 0, 0, None),
              ("toolbutton-hover", 0.08, 0, None), ("toolbutton-pressed", 0.13, 0, None),
              ("toolbutton-focus", 0, 0.9, accent)]
    outset = ("hover", "focus", "shadow")          # états que Plasma dessine en débordant du bouton
    step = S + 2 * PAD + 10
    body = "".join(piece(name, i * step, ink, fill, line, li, PAD if name in outset else 0)
                   for i, (name, fill, line, li) in enumerate(states))
    width, height = len(states) * step, S + 3 * PAD + 6
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
            f'{body}</svg>\n')


def main():
    root = sys.argv[1]
    for theme in ACCENT:
        path = os.path.join(root, theme, "widgets", "button.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(button(theme))
        print("écrit", path)


if __name__ == "__main__":
    main()
