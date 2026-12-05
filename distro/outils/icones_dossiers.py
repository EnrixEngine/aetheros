"""Génère les icônes de dossiers AETHER : une couleur par type de contenu.

Grandes tailles : dossier détaillé avec pictogramme. Petites tailles (colonne de gauche,
menus) : même couleur, forme simplifiée.

    python distro/outils/icones_dossiers.py
"""
import os
import shutil

ROOT = os.path.join(os.path.dirname(__file__), "..", "system_files", "usr", "share", "icons", "AETHER")

# couleur : (face haut, face bas, dos haut, dos bas)
COLORS = {
    "cyan":   ("#7befff", "#007ea7", "#005f86", "#003e5c"),
    "bleu":   ("#78aaff", "#3f6fe0", "#2f55b8", "#243f8c"),
    "vert":   ("#66e3ad", "#2aa873", "#1f8259", "#176143"),
    "rose":   ("#ff97a8", "#e0506e", "#b33d58", "#872c42"),
    "violet": ("#ad96ff", "#7353e0", "#5a3fb8", "#432e8c"),
    "ambre":  ("#ffd684", "#e39a2e", "#b87a1f", "#8c5c16"),
    "ardoise": ("#a3b0c2", "#6c7888", "#556070", "#414a57"),
    "indigo": ("#989fff", "#5a60e0", "#4449b8", "#33378c"),
}

BIG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="dos" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{b1}"/>
      <stop offset="1" stop-color="{b2}"/>
    </linearGradient>
    <linearGradient id="face" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{f1}"/>
      <stop offset="1" stop-color="{f2}"/>
    </linearGradient>
    <linearGradient id="reflet" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <path d="M6 16a5 5 0 0 1 5-5h13.4a4 4 0 0 1 3.1 1.5l2.4 2.9a4 4 0 0 0 3.1 1.5H53a5 5 0 0 1 5 5v25a5 5 0 0 1-5 5H11a5 5 0 0 1-5-5z" fill="url(#dos)"/>
  <rect x="9" y="19.5" width="46" height="8" rx="2.5" fill="#ffffff" fill-opacity="0.16"/>
  <rect x="6" y="22" width="52" height="31" rx="6" fill="url(#face)"/>
  <rect x="6" y="22" width="52" height="13" rx="6" fill="url(#reflet)"/>
  <path d="M12 23h40" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1.2" stroke-linecap="round"/>
{glyph}</svg>
'''
G = ('  <g fill="none" stroke="#ffffff" stroke-opacity="0.95" stroke-width="2.1" '
     'stroke-linecap="round" stroke-linejoin="round">{}</g>\n')

SMALL = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16">
  <path d="M1.5 4.2A1.7 1.7 0 0 1 3.2 2.5h2.9a1.3 1.3 0 0 1 1 .5l.7.9a1.3 1.3 0 0 0 1 .5h4A1.7 1.7 0 0 1 14.500 6.1v5.700A1.7 1.7 0 0 1 12.800 13.500H3.200A1.7 1.7 0 0 1 1.500 11.800z" fill="{b1}"/>
  <rect x="1.5" y="5.6" width="13" height="7.9" rx="1.7" fill="{f1}"/>
  <rect x="1.5" y="9.4" width="13" height="4.1" rx="1.7" fill="{f2}" fill-opacity="0.55"/>
</svg>
'''

# type : (couleur, pictogramme, noms d'icônes)
TYPES = {
    "dossier": ("cyan", "", ["folder", "folder-open", "inode-directory", "folder-cyan"]),
    "documents": ("bleu", '<path d="M26 30.5h7.2l4.8 4.8v10.2H26z"/><path d="M33 30.8v4.6h4.6"/>',
                  ["folder-documents", "folder-document", "folder-text"]),
    "telechargements": ("ambre", '<path d="M32 30v10.5M27.4 36.4l4.6 4.6 4.6-4.6M25.5 45.5h13"/>',
                        ["folder-download", "folder-downloads"]),
    "musique": ("rose", '<path d="M29.5 43.5v-11.5l8-1.8v11"/><circle cx="27.3" cy="43.6" r="2.2"/>'
                        '<circle cx="35.3" cy="41.4" r="2.2"/>', ["folder-music", "folder-sound"]),
    "images": ("vert", '<rect x="24" y="30.5" width="16" height="14" rx="2.4"/>'
                       '<path d="M24.6 42l4.6-4.4 3.4 3.2 2.4-2.2 4.4 4"/><circle cx="35.4" cy="34.6" r="1.1"/>',
               ["folder-pictures", "folder-image", "folder-images"]),
    "videos": ("violet", '<rect x="24" y="30.5" width="16" height="14" rx="2.6"/><path d="M30.4 34.5v6l5-3z"/>',
               ["folder-videos", "folder-video"]),
    "bureau": ("cyan", '<rect x="23.5" y="30.5" width="17" height="11.5" rx="2"/><path d="M32 42v3.5M28 45.5h8"/>',
               ["user-desktop", "folder-desktop", "desktop"]),
    "accueil": ("cyan", '<path d="M24.5 37.5l7.5-6.8 7.5 6.8"/><path d="M26.6 36.4v8.8h10.8v-8.8"/>',
                ["user-home", "folder-home"]),
    "public": ("ardoise", '<circle cx="29.2" cy="34.2" r="2.7"/><path d="M24.2 45v-1.2a5 5 0 0 1 10 0V45"/>'
                          '<circle cx="37" cy="35.6" r="2.1"/><path d="M36.6 40.4a3.8 3.8 0 0 1 4 3.8V45"/>',
               ["folder-publicshare", "folder-public"]),
    "modeles": ("ardoise", '<path d="M25 44.5l13.5-13.5v13.5z"/>', ["folder-templates"]),
    "jeux": ("indigo", '<rect x="23" y="32.5" width="18" height="10.5" rx="5.2"/><path d="M28 36v3.5M26.2 37.8h3.6"/>'
                       '<path d="M35.2 38.6h.1M37.6 36.6h.1"/>', ["folder-games"]),
}

shutil.rmtree(os.path.join(ROOT, "places"), ignore_errors=True)
count = 0
for _key, (color, glyph, names) in TYPES.items():
    f1, f2, b1, b2 = COLORS[color]
    big = BIG.format(f1=f1, f2=f2, b1=b1, b2=b2, glyph=G.format(glyph) if glyph else "")
    small = SMALL.format(f1=f1, f2=f2, b1=b1)
    for name in names:
        for folder, text in (("scalable", big), ("16", small), ("22", small), ("24", small)):
            path = os.path.join(ROOT, "places", folder, name + ".svg")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        count += 1

with open(os.path.join(ROOT, "index.theme"), "w", encoding="utf-8", newline="\n") as f:
    f.write('''[Icon Theme]
Name=AETHER
Comment=Icônes d'AetherOS : applications principales au trait, dossiers en couleur
Inherits=breeze-dark
Directories=apps/scalable,places/scalable,places/16,places/22,places/24
FollowsColorScheme=true

[apps/scalable]
Size=48
MinSize=8
MaxSize=512
Context=Applications
Type=Scalable

[places/scalable]
Size=64
MinSize=32
MaxSize=512
Context=Places
Type=Scalable

[places/16]
Size=16
Context=Places
Type=Fixed

[places/22]
Size=22
Context=Places
Type=Fixed

[places/24]
Size=24
Context=Places
Type=Fixed
''')
print(count, "icônes de dossiers écrites")
