# Photos du fond d'écran

Le fond d'AetherOS est une photo, pas un dessin : la Terre de nuit pour le thème sombre, des sommets
enneigés pour le thème clair. Tant que ce dossier ne contient pas les photos, l'image du système garde
le fond dessiné (`branding/aetheros-fond*.svg`).

Fichiers attendus :

- `sombre.jpg`, `clair.jpg` : les photos entières, dans leur plus grande taille. Uniquement des photos
  libres de droits (domaine public de la NASA, CC0), avec leur origine notée plus bas.
- `fonds.json` : pour chaque photo, le point que vise le centre de l'écran principal (`centre`, en
  fractions de la largeur et de la hauteur) et la part de la largeur que cet écran montre (`part`).

```json
{"sombre": {"image": "sombre.jpg", "centre": [0.5, 0.4], "part": 0.5},
 "clair":  {"image": "clair.jpg",  "centre": [0.5, 0.5], "part": 0.6}}
```

À la construction (`distro/build_files/build.sh`, `photo_du_fond`), chaque photo est posée dans
`/usr/share/aetheros/fonds/` et le paquet de fond d'écran reçoit le cadrage de l'écran principal.
Sur plusieurs écrans, `/usr/libexec/aetheros-fonds` découpe la photo d'après la disposition des écrans :
l'écran principal en montre le cœur, les autres la suite, à la même échelle.

## Origine des photos

Choisies par Enrix le 7 décembre 2026.

- `sombre.jpg` : « Europe at Night », photographie d'astronaute ISS070-E-75895 prise le 19 janvier 2024
  depuis la Station spatiale internationale (Nikon D5, 24 mm). Fournie par l'ISS Crew Earth Observations
  Facility et l'Earth Science and Remote Sensing Unit, Johnson Space Center (NASA). Domaine public.
  <https://science.nasa.gov/earth/earth-observatory/europe-at-night-152693/>
- `clair.jpg` : chaîne de sommets enneigés au crépuscule, par Milan Hamal, publiée le 12 avril 2025 dans
  le répertoire de photos de WordPress (6000 × 4000). Licence CC0.
  <https://wordpress.org/photos/photo/26567fa872/>
