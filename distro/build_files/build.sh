#!/usr/bin/bash
# Construction de la couche AETHERos par-dessus l'image de base.
# Règle : n'écrire que dans /usr et /etc (jamais dans /var, qui n'appartient pas à l'image).
set -euxo pipefail

VERSION="0.1"

# --- Outil de compatibilité Windows
install -Dm755 /ctx/exedoctor.py /usr/bin/exedoctor
python3 /usr/bin/exedoctor --help > /dev/null

# --- Fichiers système (associations de fichiers, Firefox, etc.)
cp -a /ctx/system_files/. /

# --- Identité visuelle
install -Dm644 /ctx/branding/aetheros-icone-premium.svg /usr/share/icons/hicolor/scalable/apps/aetheros.svg
install -Dm644 /ctx/branding/aetheros-icone-premium.svg /usr/share/pixmaps/aetheros.svg
install -d /usr/share/aetheros/branding
install -m644 /ctx/branding/*.svg /usr/share/aetheros/branding/

# --- Double-clic sur un .exe : ouvrir avec l'outil de compatibilité
# (l'image de base l'associait à un gestionnaire d'archives)
if [ -f /usr/share/applications/mimeapps.list ]; then
    sed -i 's|^application/x-ms-dos-executable=.*|application/x-ms-dos-executable=aetheros-compat.desktop;|' \
        /usr/share/applications/mimeapps.list
fi
update-desktop-database /usr/share/applications || true
gtk-update-icon-cache -f /usr/share/icons/hicolor || true

# --- Nom affiché (on garde ID=bazzite : les outils de la base s'y fient)
sed -i "s|^PRETTY_NAME=.*|PRETTY_NAME=\"AETHERos ${VERSION} (base Bazzite)\"|" /usr/lib/os-release
echo "${VERSION}" > /usr/share/aetheros/version
