# Photos du fond d'écran

Le fond d'AetherOS est une grande image, pas un dessin vectoriel : la Terre de nuit au lever du soleil pour
le thème sombre, la même planète de jour pour le thème clair. Tant que ce dossier ne contient pas l'image d'un thème, l'image
du système garde pour lui le fond dessiné (`branding/aetheros-fond*.svg`).

Fichiers attendus :

- `sombre.jpg`, `clair.jpg` : les images entières, dans leur plus grande taille. Uniquement des images à
  nous ou libres de droits (domaine public, CC0, CC BY, CC BY-SA), avec leur origine notée plus bas.
- `fonds.json` : pour chaque photo, le point que vise le centre de l'écran principal (`centre`, en
  fractions de la largeur et de la hauteur) et la part de la largeur que cet écran montre (`part`).

```json
{"sombre": {"image": "sombre.jpg", "centre": [0.5, 0.5], "part": 0.5},
 "clair":  {"image": "clair.jpg",  "centre": [0.5, 0.5], "part": 0.6}}
```

À la construction (`distro/build_files/build.sh`, `photo_du_fond`), chaque photo est posée dans
`/usr/share/aetheros/fonds/` et le paquet de fond d'écran reçoit le cadrage de l'écran principal.
Sur plusieurs écrans, `/usr/libexec/aetheros-fonds` découpe la photo d'après la disposition des écrans :
l'écran principal en montre le cœur, les autres la suite, à la même échelle.

## Origine des images

- `sombre.jpg` : l'horizon de la Terre de nuit au lever du soleil, 7680 × 4320. Image calculée par
  `terre_de_nuit.py` (dans ce dossier) : aucune photo ni texture venue d'ailleurs, les terres, les nuages,
  les villes et les étoiles sont tirés au sort à partir d'une graine fixe. Elle est à nous, sous la licence
  du projet. Demande d'Enrix du 9 décembre 2026 (une image nette, dans le style d'un rendu de la Terre vue
  de l'espace). Pour la refaire : `python3 terre_de_nuit.py sombre.jpg` (numpy et ffmpeg).
  Le soleil est au centre de l'image, à mi-hauteur : c'est le point que vise l'écran principal.
  Le lever de soleil est volontairement discret (un éclat sur l'horizon et des lueurs chaudes faibles).
- `clair.jpg` : la même planète en plein jour (mêmes terres et mêmes nuages), calculée par le même script :
  mer bleue, nuages blancs, horizon lumineux et petit soleil du matin au centre. Image à nous aussi.
  Pour la refaire : `python3 terre_de_nuit.py clair.jpg 7680 7 jour`. Enrix préférait d'abord une photo
  de sommets enneigés (`montagne.jpg`, sans fichier d'origine ni licence connus) : non retenue.
