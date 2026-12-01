"""Génère les icônes de dossiers AETHER (grandes tailles).

Les petites tailles (barres latérales, menus) restent celles de Breeze, au trait.

    python distro/outils/icones_dossiers.py
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "system_files", "usr", "share", "icons",
                   "AETHER", "places", "scalable")

BASE = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="dos" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#1f7880"/>
      <stop offset="1" stop-color="#165860"/>
    </linearGradient>
    <linearGradient id="face" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#57d8da"/>
      <stop offset="1" stop-color="#2a9aa3"/>
    </linearGradient>
  </defs>
  <path d="M6 16a5 5 0 0 1 5-5h13.4a4 4 0 0 1 3.1 1.5l2.4 2.9a4 4 0 0 0 3.1 1.5H53a5 5 0 0 1 5 5v25a5 5 0 0 1-5 5H11a5 5 0 0 1-5-5z" fill="url(#dos)"/>
  <rect x="6" y="22" width="52" height="31" rx="6" fill="url(#face)"/>
  <path d="M12 23h40" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1.2" stroke-linecap="round"/>
@GLYPH@</svg>
'''
G = ('  <g fill="none" stroke="#ffffff" stroke-opacity="0.94" stroke-width="2.1" '
     'stroke-linecap="round" stroke-linejoin="round">{}</g>\n')

GLYPHS = {
    "": "",
    "documents": '<path d="M26 30.5h7.2l4.8 4.8v10.2H26z"/><path d="M33 30.8v4.6h4.6"/>',
    "download": '<path d="M32 30v10.5M27.4 36.4l4.6 4.6 4.6-4.6M25.5 45.5h13"/>',
    "music": '<path d="M29.5 43.5v-11.5l8-1.8v11"/><circle cx="27.3" cy="43.6" r="2.2"/><circle cx="35.3" cy="41.4" r="2.2"/>',
    "pictures": '<rect x="24" y="30.5" width="16" height="14" rx="2.4"/><path d="M24.6 42l4.6-4.4 3.4 3.2 2.4-2.2 4.4 4"/><circle cx="35.4" cy="34.6" r="1.1"/>',
    "videos": '<rect x="24" y="30.5" width="16" height="14" rx="2.6"/><path d="M30.4 34.5v6l5-3z"/>',
    "desktop": '<rect x="23.5" y="30.5" width="17" height="11.5" rx="2"/><path d="M32 42v3.5M28 45.5h8"/>',
    "home": '<path d="M24.5 37.5l7.5-6.8 7.5 6.8"/><path d="M26.6 36.4v8.8h10.8v-8.8"/>',
    "public": '<circle cx="29.2" cy="34.2" r="2.7"/><path d="M24.2 45v-1.2a5 5 0 0 1 10 0V45"/><circle cx="37" cy="35.6" r="2.1"/><path d="M36.6 40.4a3.8 3.8 0 0 1 4 3.8V45"/>',
    "templates": '<path d="M25 44.5l13.5-13.5v13.5z"/>',
    "games": '<rect x="23" y="32.5" width="18" height="10.5" rx="5.2"/><path d="M28 36v3.5M26.2 37.8h3.6"/><path d="M35.2 38.6h.1M37.6 36.6h.1"/>',
}
NAMES = {
    "": ["folder", "folder-open", "inode-directory", "folder-cyan"],
    "documents": ["folder-documents", "folder-document", "folder-text"],
    "download": ["folder-download", "folder-downloads"],
    "music": ["folder-music", "folder-sound"],
    "pictures": ["folder-pictures", "folder-image", "folder-images"],
    "videos": ["folder-videos", "folder-video"],
    "desktop": ["user-desktop", "folder-desktop", "desktop"],
    "home": ["user-home", "folder-home"],
    "public": ["folder-publicshare", "folder-public"],
    "templates": ["folder-templates"],
    "games": ["folder-games"],
}

os.makedirs(OUT, exist_ok=True)
count = 0
for key, glyph in GLYPHS.items():
    svg = BASE.replace("@GLYPH@", G.format(glyph) if glyph else "")
    for name in NAMES[key]:
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        count += 1

index = os.path.join(OUT, "..", "..", "index.theme")
with open(index, "w", encoding="utf-8", newline="\n") as f:
    f.write('''[Icon Theme]
Name=AETHER
Comment=Icônes d'AETHERos : applications principales au trait, dossiers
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

# Petites tailles : copies des icônes au trait de Breeze, faites à la construction de l'image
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
