"""Génère les thèmes de panneaux AETHER et AETHER-clair (barre, fenêtres surgissantes, indicateurs des tâches).

Les fichiers produits sont versionnés dans distro/system_files : relancer ce script après
avoir changé une forme ou une couleur.

    python distro/outils/theme_plasma.py
"""
import json
import os

BASE = os.path.join(os.path.dirname(__file__), "..", "system_files", "usr", "share", "plasma",
                    "desktoptheme")
OUT = ""


def write(rel, text):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rgba(hexa, alpha):
    return f'fill="{hexa}" fill-opacity="{alpha}"'


def frame(prefix, x0, y0, r, mid, fill, border, radius=None, cw=None, underline=None):
    """Cadre en neuf morceaux. `cw` : largeur des coins (>= rayon). `underline` : trait sous le cadre."""
    radius = r if radius is None else radius
    cw = r if cw is None else cw
    p = (prefix + "-") if prefix else ""
    f_fill, f_border = rgba(*fill), rgba(*border)
    W, H = cw * 2 + mid, r * 2 + mid
    out = []

    def corner(name, cx, cy, sx, sy):
        # cx, cy : coin extérieur ; sx, sy : sens vers l'intérieur
        R = radius
        ox, oy = cx, cy
        # contour (anneau d'un pixel) puis remplissage, sans recouvrement
        ring = (f'M{ox},{oy + sy * R} A{R},{R} 0 0 {1 if sx * sy > 0 else 0} {ox + sx * R},{oy} '
                f'L{ox + sx * R},{oy + sy} A{R - 1},{R - 1} 0 0 {0 if sx * sy > 0 else 1} {ox + sx},{oy + sy * R} Z')
        inner = (f'M{ox + sx},{oy + sy * R} A{R - 1},{R - 1} 0 0 {1 if sx * sy > 0 else 0} {ox + sx * R},{oy + sy} '
                 f'L{ox + sx * cw},{oy + sy} L{ox + sx * cw},{oy + sy * r} L{ox + sx},{oy + sy * r} Z')
        x = min(cx, cx + sx * cw)
        y = min(cy, cy + sy * r)
        parts = [f'<rect x="{x}" y="{y}" width="{cw}" height="{r}" fill="#000" fill-opacity="0"/>',
                 f'<path d="{ring}" {f_border}/>', f'<path d="{inner}" {f_fill}/>']
        if cw > R:      # bord droit du coin élargi
            bx = min(ox + sx * R, ox + sx * cw)
            parts.append(f'<rect x="{bx}" y="{min(oy, oy + sy) if sy > 0 else oy - 1}" width="{cw - R}" height="1" {f_border}/>')
        if R < r:       # bord vertical sous l'arc
            by = min(oy + sy * R, oy + sy * r)
            parts.append(f'<rect x="{ox if sx > 0 else ox - 1}" y="{by}" width="1" height="{r - R}" {f_border}/>')
        out.append(f'<g id="{p}{name}">' + "".join(parts) + '</g>')

    corner("topleft", x0, y0, 1, 1)
    corner("topright", x0 + W, y0, -1, 1)
    corner("bottomleft", x0, y0 + H, 1, -1)
    corner("bottomright", x0 + W, y0 + H, -1, -1)
    ex, ey = x0 + cw, y0 + r
    out.append(f'<g id="{p}top"><rect x="{ex}" y="{y0}" width="{mid}" height="1" {f_border}/>'
               f'<rect x="{ex}" y="{y0 + 1}" width="{mid}" height="{r - 1}" {f_fill}/></g>')
    bottom = (f'<rect x="{ex}" y="{y0 + H - 1}" width="{mid}" height="1" {f_border}/>'
              f'<rect x="{ex}" y="{y0 + H - r}" width="{mid}" height="{r - 1}" {f_fill}/>')
    if underline:
        bottom += f'<rect x="{ex}" y="{y0 + H - 2}" width="{mid}" height="2" rx="1" {rgba(*underline)}/>'
    out.append(f'<g id="{p}bottom">{bottom}</g>')
    out.append(f'<g id="{p}left"><rect x="{x0}" y="{ey}" width="1" height="{mid}" {f_border}/>'
               f'<rect x="{x0 + 1}" y="{ey}" width="{cw - 1}" height="{mid}" {f_fill}/></g>')
    out.append(f'<g id="{p}right"><rect x="{x0 + W - 1}" y="{ey}" width="1" height="{mid}" {f_border}/>'
               f'<rect x="{x0 + W - cw}" y="{ey}" width="{cw - 1}" height="{mid}" {f_fill}/></g>')
    out.append(f'<rect id="{p}center" x="{ex}" y="{ey}" width="{mid}" height="{mid}" {f_fill}/>')
    return "\n".join(out), W, H


def hints(prefix, top, bottom, left, right, y):
    p = (prefix + "-") if prefix else ""
    t = 'fill="#000" fill-opacity="0"'
    return "\n".join([
        f'<rect id="{p}hint-top-margin" x="-200" y="{y}" width="8" height="{top}" {t}/>',
        f'<rect id="{p}hint-bottom-margin" x="-180" y="{y}" width="8" height="{bottom}" {t}/>',
        f'<rect id="{p}hint-left-margin" x="-160" y="{y}" width="{left}" height="8" {t}/>',
        f'<rect id="{p}hint-right-margin" x="-140" y="{y}" width="{right}" height="8" {t}/>',
    ])


def svg(body, w, h):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="-220 -60 {w + 240} {h + 80}">\n'
            f'{body}\n<rect id="hint-stretch-borders" x="-100" y="-40" width="8" height="8" fill="#000" fill-opacity="0"/>\n</svg>\n')


CYAN = "#00c2ff"
AMBER = "#f5c56b"


def build(name, label, ink, panel, dialog, tooltip, focus, panel_alpha, border_alpha):
    """Écrit un thème complet. `ink` : couleur des filets et des repères ; `focus` : repère de l'application active."""
    global OUT
    OUT = os.path.join(BASE, name)

    # --- Barre du bas : pastille de verre très arrondie, filet de lumière d'un pixel.
    # --- Panneau du haut (s'il est ajouté) : aucun fond, le texte repose directement sur le fond d'écran.
    body, w, h = frame("", 0, 0, 22, 32, (panel, panel_alpha), (ink, border_alpha))
    clear, _, h2 = frame("north", 0, h + 20, 16, 32, (ink, 0.0), (ink, 0.0))
    write("widgets/panel-background.svg",
          svg("\n".join([body, hints("", 5, 5, 14, 14, -50), clear, hints("north", 4, 4, 6, 6, -30)]), w, h + 20 + h2))

    # --- Fenêtres surgissantes (menu, zone de notification, infobulles)
    body, w, h = frame("", 0, 0, 14, 32, (dialog, 0.94), (ink, border_alpha))
    write("dialogs/background.svg", svg(body + "\n" + hints("", 8, 8, 8, 8, -50), w, h))
    body, w, h = frame("", 0, 0, 8, 24, (tooltip, 0.96), (ink, border_alpha))
    write("widgets/tooltip.svg", svg(body + "\n" + hints("", 6, 6, 8, 8, -50), w, h))

    # --- Tâches : icône fine, fond discret au survol, court trait sous l'application ouverte ou active.
    # Le trait occupe la seule partie étirable du bas du cadre : les coins larges le gardent court.
    states = [
        ("normal", (ink, 0.0), (ink, 0.34)),
        ("hover", (ink, 0.07), (ink, 0.55)),
        ("focus", (ink, 0.0), (focus, 1.0)),
        ("attention", (AMBER, 0.12), (AMBER, 1.0)),
        ("minimized", (ink, 0.0), (ink, 0.18)),
    ]
    parts, y = [], 0
    for state, fill, line in states:
        body, w, h = frame(state, 0, y, 8, 8, fill, (ink, 0.0), radius=8, cw=18, underline=line)
        parts.append(body)
        parts.append(hints(state, 10, 10, 2, 2, -50 + 12 * len(parts)))
        y += h + 20
    write("widgets/tasks.svg", svg("\n".join(parts), 44, y))

    write("metadata.json", json.dumps({
        "KPlugin": {"Authors": [{"Name": "AETHER"}], "Description": label,
                    "Id": name, "License": "GPL-3.0", "Name": name, "Version": "0.1",
                    "Website": "https://github.com/EnrixEngine/aetheros"},
        "X-Plasma-API": "5.0"}, indent=4, ensure_ascii=False) + "\n")
    write("plasmarc", "[ContrastEffect]\nenabled=true\ncontrast=0.3\nintensity=0.5\nsaturation=1.5\n\n"
                      "[BlurBehindEffect]\nenabled=true\n")
    print("thème écrit dans", os.path.normpath(OUT))


build("AETHER", "Panneaux de verre sombre d'AetherOS", "#ffffff", "#06070a", "#07080b", "#0b0c10", CYAN, 0.82, 0.11)
build("AETHER-clair", "Panneaux de verre clair d'AetherOS", "#000000", "#ffffff", "#fbfbfc", "#ffffff", "#0398c9", 0.78, 0.10)
