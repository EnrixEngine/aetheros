#!/usr/bin/python3
"""Fabrique le thème de l'écran de chargement d'AetherOS (Plymouth).

Au centre de l'écran : le logo à l'atome, animé (orbites parcourues par des traînées de lumière,
noyau qui respire), et le nom du système juste en dessous. L'animation de branding/
aetheros-symbole-atome.svg est recalculée image par image, sur une boucle exacte, puis chaque
image est rendue en PNG : Plymouth ne sait afficher que des suites d'images.

    ecran_demarrage.py <dossier du thème> [nombre d'images]
"""
import math
import os
import subprocess
import sys

LARGEUR, HAUTEUR = 300, 375      # taille à l'écran, en pixels
BOUCLE = 180                     # images par boucle : six secondes à trente images par seconde
# tours par boucle et décalage de départ de chacune des trois orbites (des entiers : la boucle se referme)
ORBITES = ((-22, 2, 0.00), (38, 1, 0.30), (98, 3, 0.56))

MODELE = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     viewBox="0 0 512 640" width="{largeur}" height="{hauteur}">
  <defs>
    <linearGradient id="panG" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c4c8d2"/>
    </linearGradient>
    <linearGradient id="panD" x1="0" y1="0" x2="-0.2" y2="1">
      <stop offset="0" stop-color="#e2e4ea"/><stop offset="1" stop-color="#7d828f"/>
    </linearGradient>
    <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#3ee0e0" stop-opacity="0.50"/>
      <stop offset="0.45" stop-color="#3ee0e0" stop-opacity="0.13"/>
      <stop offset="1" stop-color="#3ee0e0" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="noyau" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffffff"/>
      <stop offset="0.22" stop-color="#d9ffff"/>
      <stop offset="0.5" stop-color="#3ee0e0" stop-opacity="0.75"/>
      <stop offset="1" stop-color="#3ee0e0" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rayon" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.95"/>
      <stop offset="0.35" stop-color="#9af4f4" stop-opacity="0.45"/>
      <stop offset="1" stop-color="#3ee0e0" stop-opacity="0"/>
    </radialGradient>
    <filter id="flou" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2"/></filter>
  </defs>
  <rect width="512" height="640" fill="#000000"/>
  <circle cx="256" cy="346" r="{halo_r:.2f}" fill="url(#halo)" opacity="{halo_o:.3f}"/>
  <g fill="none" stroke-linecap="round">
{orbites}  </g>
  <g opacity="{noyau_o:.3f}">
    <ellipse cx="256" cy="346" rx="{rayon_x:.2f}" ry="2.2" fill="url(#rayon)"/>
    <ellipse cx="256" cy="346" rx="2.2" ry="{rayon_y:.2f}" fill="url(#rayon)"/>
    <circle cx="256" cy="346" r="{noyau_r:.2f}" fill="url(#noyau)"/>
  </g>
  <polygon fill="url(#panD)" points="256,92 452,420 388,420 256,199"/>
  <polygon fill="url(#panG)" points="256,92 60,420 124,420 256,199"/>
  <line x1="256" y1="93" x2="256" y2="198" stroke="#ffffff" stroke-opacity="0.55" stroke-width="1.5"/>
  <line x1="255" y1="94" x2="61" y2="419" stroke="#ffffff" stroke-opacity="0.9" stroke-width="1.5"/>
  <text x="263" y="566" text-anchor="middle" font-family="Inter" font-size="38" fill="#f5f5f7"
        ><tspan font-weight="600" letter-spacing="15">AETHER</tspan><tspan font-weight="300" letter-spacing="3" fill="#3ee0e0">os</tspan></text>
</svg>
"""


def arc(tour):
    """Un point de l'orbite (ellipse 70 x 23 autour du noyau), tour compté de 0 à 1."""
    a = 2 * math.pi * tour
    return 256 + 70 * math.cos(a), 346 + 23 * math.sin(a)


def trainee(debut, longueur, pas=24):
    """Le morceau d'orbite parcouru de `debut` à `debut + longueur` (en fraction de tour)."""
    points = [arc(debut + longueur * i / pas) for i in range(pas + 1)]
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in points)


def orbites(t):
    out = ""
    for angle, tours, depart in ORBITES:
        tete = tours * t + depart
        out += (f'    <g transform="rotate({angle} 256 346)">\n'
                f'      <ellipse cx="256" cy="346" rx="70" ry="23" stroke="#3ee0e0" stroke-opacity="0.16" stroke-width="1.2"/>\n'
                f'      <path d="{trainee(tete - 0.26, 0.26)}" stroke="#3ee0e0" stroke-opacity="0.55" stroke-width="3" filter="url(#flou)"/>\n'
                f'      <path d="{trainee(tete - 0.09, 0.09)}" stroke="#e6ffff" stroke-width="2.2"/>\n'
                f'    </g>\n')
    return out


def image(t):
    """Le dessin à l'instant t (de 0 à 1 sur la boucle). Tous les rythmes sont des multiples entiers."""
    onde = lambda n, phase=0.0: math.sin(2 * math.pi * (n * t + phase))
    return MODELE.format(
        largeur=LARGEUR, hauteur=HAUTEUR, orbites=orbites(t),
        halo_r=154 - 8 * math.cos(2 * math.pi * t), halo_o=0.88 + 0.10 * onde(2),
        noyau_o=0.90 + 0.09 * onde(3, 0.1), rayon_x=63 + 8 * onde(2), rayon_y=47 + 6 * onde(2, 0.3),
        noyau_r=28.5 - 2.5 * math.cos(2 * math.pi * 3 * t))


def main():
    dossier = sys.argv[1]
    total = int(sys.argv[2]) if len(sys.argv) > 2 else BOUCLE
    os.makedirs(dossier, exist_ok=True)
    source = os.path.join(dossier, "image.svg")
    for i in range(total):
        with open(source, "w", encoding="utf-8") as f:
            f.write(image(i / total))
        cible = os.path.join(dossier, f"throbber-{i + 1:04d}.png")
        subprocess.run(["magick", "-background", "black", source, "-alpha", "off", "-depth", "8", "PNG24:" + cible],
                       check=True)
    os.remove(source)
    print(f"{total} images écrites dans {dossier}")


if __name__ == "__main__":
    main()
