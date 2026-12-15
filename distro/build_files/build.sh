#!/usr/bin/bash
# Construction de la couche AetherOS par-dessus l'image de base.
# Règle : n'écrire que dans /usr et /etc (jamais dans /var, qui n'appartient pas à l'image).
set -euxo pipefail

VERSION="0.1"

# --- Paquets ajoutés à la base
# python3-pyside6 : interface Qt des outils AetherOS. rsms-inter-fonts : police de l'identité.
# clamav : analyse antivirus des programmes Windows. osslsigncode : vérification de leur signature.
# freerdp : fenêtres des programmes du mode Windows intégré (aetheros-mode-windows).
# xcb-util-cursor : sans elle, les outils AetherOS ne peuvent pas s'ouvrir en session X11.
# python3-gobject-base : l'agent du mot de passe administrateur parle à polkit par sa bibliothèque.
# keepassxc : chiffre et tient le coffre de « Mots de passe » (nous pilotons sa commande keepassxc-cli, sans sa fenêtre).
dnf5 -y install --setopt=install_weak_deps=False python3-pyside6 python3-gobject-base rsms-inter-fonts     clamav clamav-freshclam osslsigncode yara bubblewrap freerdp xcb-util-cursor keepassxc bsdtar
# les définitions antivirus se téléchargent et se tiennent à jour toutes seules
systemctl enable clamav-freshclam.service
# openrgb : l'éclairage RGB de presque toutes les marques, piloté par notre page Périphériques (sans sa fenêtre) ;
# openrgb-udev-rules : le droit, pour la personne connectée, de parler aux appareils USB. Non bloquant : sans lui, la
# page n'affiche pas la carte d'éclairage.
dnf5 -y install --setopt=install_weak_deps=False openrgb openrgb-udev-rules || echo "ATTENTION : openrgb n'a pas pu être installé, éclairage RGB indisponible"
if [ -f /usr/share/applications/org.openrgb.OpenRGB.desktop ]; then
    sed -i '/^NoDisplay=/d; 0,/^\[Desktop Entry\]$/s//[Desktop Entry]\nNoDisplay=true/' /usr/share/applications/org.openrgb.OpenRGB.desktop
fi
dnf5 clean all

# --- Outil de compatibilité Windows
install -Dm755 /ctx/exedoctor.py /usr/bin/exedoctor
install -d /usr/share/aetheros/exedoctor
install -m644 /ctx/exedoctor-ui/* /usr/share/aetheros/exedoctor/
python3 /usr/bin/exedoctor --help > /dev/null

# Système de design partagé par les applis AetherOS (fond en verre, horizon, noyau, barre flottante)
install -d /usr/share/aetheros/commun/AetherOS
install -m644 /ctx/commun/*.py /usr/share/aetheros/commun/
install -m644 /ctx/commun/AetherOS/* /usr/share/aetheros/commun/AetherOS/
python3 -m py_compile /usr/share/aetheros/commun/aetheros_commun.py

# Application Paramètres
install -d /usr/share/aetheros/parametres
install -m644 /ctx/parametres/* /usr/share/aetheros/parametres/
python3 -m py_compile /usr/share/aetheros/parametres/aetheros_parametres.py /usr/share/aetheros/parametres/hdr.py /usr/share/aetheros/parametres/maj.py /usr/share/aetheros/parametres/mire.py /usr/share/aetheros/parametres/espace.py /usr/share/aetheros/parametres/rgb.py

# Fichiers : notre explorateur (page « Ce PC », dossiers, disques ; s'appuie sur le module des Paramètres)
install -d /usr/share/aetheros/fichiers
install -m644 /ctx/fichiers/*.py /ctx/fichiers/*.qml /usr/share/aetheros/fichiers/
python3 -m py_compile /usr/share/aetheros/fichiers/aetheros_fichiers.py /usr/share/aetheros/fichiers/archives.py /usr/share/aetheros/fichiers/ouvrir_avec.py
# Bloc-notes : notre éditeur de texte simple (ne dépend que du module commun, pour s'ouvrir vite)
install -d /usr/share/aetheros/notes
install -m644 /ctx/notes/*.py /ctx/notes/*.qml /usr/share/aetheros/notes/
python3 -m py_compile /usr/share/aetheros/notes/aetheros_notes.py
# Notifications : nos bulles et notre centre de notifications, à la place de ceux de KDE
install -d /usr/share/aetheros/notifications
install -m644 /ctx/notifications/*.py /ctx/notifications/*.qml /usr/share/aetheros/notifications/
python3 -m py_compile /usr/share/aetheros/notifications/aetheros_notifications.py /usr/share/aetheros/notifications/aetheros_notifications_bus.py
python3 -c "import PySide6.QtWidgets"
# le service démarre avec la session, avant la barre de Plasma (voir l'unité), et aussi à la demande par D-Bus
install -d /usr/lib/systemd/user/plasma-core.target.wants
ln -sf ../aetheros-notifications.service /usr/lib/systemd/user/plasma-core.target.wants/aetheros-notifications.service
# un seul fichier d'activation pour org.freedesktop.Notifications : le nôtre (celui de KDE ne faisait qu'attendre Plasma)
for f in /usr/share/dbus-1/services/*.service; do
    [ "$f" = /usr/share/dbus-1/services/org.aetheros.Notifications.service ] && continue
    if grep -q '^Name=org.freedesktop.Notifications$' "$f"; then rm -f "$f"; fi
done
[ -f /usr/lib64/qt6/qml/org/kde/layershell/qmldir ] || echo "ATTENTION : module org.kde.layershell absent, les bulles passeront par X11"
# Mots de passe : notre coffre local, sur un fichier KeePass tenu par KeePassXC
install -d /usr/share/aetheros/coffre
install -m644 /ctx/coffre/*.py /ctx/coffre/*.qml /usr/share/aetheros/coffre/
python3 -m py_compile /usr/share/aetheros/coffre/aetheros_coffre.py /usr/share/aetheros/coffre/moteur.py /usr/share/aetheros/coffre/saisie.py
# la saisie automatique parle au portail du bureau par la bibliothèque GLib du système
python3 -c 'import gi; gi.require_version("Gio", "2.0"); from gi.repository import Gio, GLib'
# un vrai coffre créé, rempli, changé et relu avec le KeePassXC de cette image : s'il répond autrement que prévu, on s'arrête ici
essai_coffre="$(mktemp -d)"
HOME="$essai_coffre" python3 /usr/share/aetheros/coffre/moteur.py --essai
rm -rf "$essai_coffre"       # KeePassXC y a écrit ses réglages : rien de cela ne reste dans l'image
# une seule entrée « Mots de passe » dans le menu : la fenêtre de KeePassXC reste installée, sans y figurer
if [ -f /usr/share/applications/org.keepassxc.KeePassXC.desktop ]; then
    sed -i '/^NoDisplay=/d; 0,/^\[Desktop Entry\]$/s//[Desktop Entry]\nNoDisplay=true/' /usr/share/applications/org.keepassxc.KeePassXC.desktop
fi

# Magasin (lanceurs, applications Flathub, programmes Windows)
install -d /usr/share/aetheros/magasin/logos
install -m644 /ctx/magasin/*.py /ctx/magasin/*.qml /ctx/magasin/web.json /ctx/magasin/battlenet.json /ctx/magasin/ubisoft.json /ctx/magasin/recherche.json /ctx/magasin/windows.tsv /usr/share/aetheros/magasin/
install -m644 /ctx/magasin/logos/*.svg /usr/share/aetheros/magasin/logos/
python3 -m py_compile /usr/share/aetheros/magasin/aetheros_magasin.py /usr/share/aetheros/magasin/bibliotheque.py /usr/share/aetheros/magasin/manette.py /usr/share/aetheros/magasin/images.py /usr/share/aetheros/magasin/images_web.py /usr/share/aetheros/magasin/jeux_web.py /usr/share/aetheros/magasin/fiches.py /usr/share/aetheros/magasin/comptes.py /usr/share/aetheros/magasin/aetheros_compte.py /usr/share/aetheros/magasin/perso.py /usr/share/aetheros/magasin/recherche.py /usr/share/aetheros/magasin/windows.py
python3 -c "import PySide6.QtQml, PySide6.QtGui"
# Connexion aux comptes des lanceurs (bibliothèque des jeux, aetheros_compte.py) : la fenêtre a besoin de
# QtWebEngine, déjà dans l'image de base (vérifié à la construction du 7 décembre 2026 : qt6-qtwebengine et
# les modules QtWebEngine de python3-pyside6). S'il venait à manquer, le Magasin dit que la fenêtre de
# connexion ne s'ouvre pas ; on le signale ici sans arrêter la construction.
python3 -c "import PySide6.QtWebEngineQuick, PySide6.QtWebEngineCore" \
    || echo "ATTENTION : QtWebEngine absent de PySide6, la connexion aux comptes des lanceurs ne s'ouvrira pas"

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
    sed -i -E 's#^(application/x-ms-dos-executable|application/x-msi|application/vnd.ms-msi|application/x-msdownload)=.*#\1=aetheros-compat.desktop;#' \
        /usr/share/applications/mimeapps.list
fi
# --- Un dossier s'ouvre dans Fichiers, notre explorateur (Dolphin reste installé, en second choix).
# L'icône de la barre (« preferred://filemanager ») et « Ouvrir le dossier » des applications suivent.
touch /etc/xdg/mimeapps.list
grep -q '^\[Default Applications\]$' /etc/xdg/mimeapps.list || printf '[Default Applications]\n' >> /etc/xdg/mimeapps.list
sed -i '/^inode\/directory=/d' /etc/xdg/mimeapps.list
sed -i '0,/^\[Default Applications\]$/s//[Default Applications]\ninode\/directory=aetheros-fichiers.desktop;org.kde.dolphin.desktop;/' /etc/xdg/mimeapps.list
grep -q '^inode/directory=aetheros-fichiers.desktop' /etc/xdg/mimeapps.list
# --- Une archive (.zip, .tar.gz, .7z, .rar) s'ouvre dans Fichiers comme un dossier. Ark, l'outil de KDE, ne
# se montre plus nulle part (ni menu, ni « Ouvrir avec », ni choix laissé dans les réglages d'un compte).
for f in /usr/share/applications/org.kde.ark*.desktop; do
    [ -f "$f" ] || continue
    sed -i '/^NoDisplay=/d; /^Hidden=/d; 0,/^\[Desktop Entry\]$/s//[Desktop Entry]\nHidden=true/' "$f"
    grep -q '^Hidden=true$' "$f"
done
for genre in application/zip application/x-zip-compressed application/x-tar application/x-compressed-tar application/x-xz-compressed-tar application/x-bzip2-compressed-tar application/x-bzip-compressed-tar application/x-zstd-compressed-tar application/x-7z-compressed application/vnd.rar application/x-rar application/x-rar-compressed; do
    sed -i "\\#^$genre=#d" /etc/xdg/mimeapps.list /usr/share/applications/mimeapps.list 2>/dev/null || true
    sed -i "0,/^\\[Default Applications\\]\$/s##[Default Applications]\\n$genre=aetheros-fichiers.desktop;#" /etc/xdg/mimeapps.list
done
grep -q '^application/zip=aetheros-fichiers.desktop' /etc/xdg/mimeapps.list
command -v bsdtar >/dev/null || echo "ATTENTION : bsdtar absent, les .7z et .rar ne s'ouvriront pas dans Fichiers"
# --- « Afficher dans le dossier » des applications (org.freedesktop.FileManager1) : notre explorateur répond,
# plus Dolphin. Deux fichiers d'activation pour le même nom se disputeraient : celui de Dolphin est retiré.
rm -f /usr/share/dbus-1/services/org.kde.dolphin.FileManager1.service
! grep -rlq '^Name=org.freedesktop.FileManager1$' /usr/share/dbus-1/services --exclude=org.aetheros.FileManager1.service \
    || echo "ATTENTION : un autre service répond encore à org.freedesktop.FileManager1"
# --- Un texte (.txt, journal, fichier vide) s'ouvre dans le Bloc-notes ; les éditeurs de KDE restent en second choix.
for genre in text/plain text/x-log application/x-zerosize; do
    sed -i "\\#^$genre=#d" /etc/xdg/mimeapps.list
    sed -i "0,/^\\[Default Applications\\]\$/s##[Default Applications]\\n$genre=aetheros-notes.desktop;org.kde.kwrite.desktop;org.kde.kate.desktop;#" /etc/xdg/mimeapps.list
done
grep -q '^text/plain=aetheros-notes.desktop' /etc/xdg/mimeapps.list
# --- Un coffre KeePass (.kdbx) s'ouvre dans « Mots de passe ».
sed -i '\#^application/x-keepass2=#d' /etc/xdg/mimeapps.list
sed -i '0,/^\[Default Applications\]$/s##[Default Applications]\napplication/x-keepass2=aetheros-coffre.desktop;org.keepassxc.KeePassXC.desktop;#' /etc/xdg/mimeapps.list
grep -q '^application/x-keepass2=aetheros-coffre.desktop' /etc/xdg/mimeapps.list
chmod 755 /usr/libexec/aetheros-notifications /usr/libexec/aetheros-gestionnaire /usr/libexec/aetheros-bureau-maj /usr/libexec/aetheros-a-part /usr/libexec/aetheros-run-exe /usr/libexec/aetheros-places /usr/libexec/aetheros-appels /usr/libexec/aetheros-windows /usr/libexec/aetheros-applications /usr/libexec/aetheros-lancer /usr/libexec/aetheros-essai /usr/bin/aetheros-parametres /usr/bin/aetheros-rapport /usr/bin/aetheros-magasin /usr/bin/aetheros-fichiers
# --- Pare-feu : invisible sur tout réseau non reconnu, ouvert comme la base sur un réseau de confiance.
# La zone par défaut devient AetherPublic (rien n'entre, pas de réponse au ping) ; l'utilisateur
# marque son réseau de la maison comme réseau de confiance (zone AetherMaison). Les refus sont
# journalisés pour qu'aetheros-reseau puisse signaler un appareil qui insiste.
install -m755 /usr/libexec/aetheros-parefeu-ouvrir /usr/libexec/aetheros-parefeu-proteger
chmod 755 /usr/libexec/aetheros-parefeu-ouvrir /usr/libexec/aetheros-reseau
# Appareils USB confiés au Windows du mode intégré : la règle d'accès s'écrit avec le mot de passe.
chmod 755 /usr/libexec/aetheros-usb-windows
python3 -m py_compile /usr/libexec/aetheros-usb-windows
for conf in /etc/firewalld/firewalld.conf /usr/etc/firewalld/firewalld.conf; do
    [ -e "$conf" ] || continue
    sed -i --follow-symlinks -e 's/^DefaultZone=.*/DefaultZone=AetherPublic/' -e 's/^LogDenied=.*/LogDenied=unicast/' "$conf"
    grep -q '^DefaultZone=AetherPublic$' "$conf"
    grep -q '^LogDenied=unicast$' "$conf"
done
[ -e /etc/firewalld/firewalld.conf ] || [ -e /usr/etc/firewalld/firewalld.conf ]
# Navigateur et applications de base : installés au premier démarrage (voir aetheros-applications)
systemctl enable aetheros-applications.service
# Venue de Windows : import des dossiers personnels au premier démarrage (voir migration/)
chmod 755 /usr/libexec/aetheros-import /usr/libexec/aetheros-import-avis
systemctl enable aetheros-import.service
# Venue d'une partition d'installateur sur le disque (préparation sous Windows) : retirée au premier démarrage
chmod 755 /usr/libexec/aetheros-retrait-installateur /usr/libexec/aetheros-retrait-avis
systemctl enable aetheros-retrait-installateur.service
# Menu de démarrage : thème GRUB (fond, logo, police Inter), posé dans /boot à chaque démarrage s'il a changé
systemctl enable aetheros-demarrage.service
# Ventilateurs : détection et profils (Paramètres > Ventilateurs). Tant qu'aucun profil n'est choisi, le
# service charge seulement les pilotes des puces de carte mère et laisse le BIOS régler.
chmod 755 /usr/libexec/aetheros-ventilateurs
python3 -m py_compile /usr/libexec/aetheros-ventilateurs
systemctl enable aetheros-ventilateurs.service
# L'écran de connexion reçoit la disposition des écrans de la session (sinon plusieurs écrans s'y recouvrent)
chmod 755 /usr/libexec/aetheros-ecran-connexion
python3 -m py_compile /usr/libexec/aetheros-ecran-connexion
systemctl enable aetheros-ecran-connexion.service
# Un système sans disposition de clavier en reçoit une au démarrage (voir aetheros-clavier --systeme)
systemctl enable aetheros-clavier.service
# Ctrl+Alt comme AltGr dans toutes les applications, navigateurs compris : keyd, construit à l'étape
# « keyd » du Containerfile, avec notre seul réglage (/usr/share/aetheros/keyd). Le service ne démarre
# que sur un système en AZERTY.
if [ -x /ctx-keyd/keyd ]; then
    install -Dm755 /ctx-keyd/keyd /usr/bin/keyd
    install -Dm644 /ctx-keyd/LICENSE /usr/share/licenses/keyd/LICENSE
    /usr/bin/keyd --version
    /usr/bin/keyd check /usr/share/aetheros/keyd/aetheros.conf
    systemctl enable aetheros-ctrlalt.service
else
    echo "ATTENTION : keyd n'a pas pu être construit, Ctrl+Alt reste sans effet dans les navigateurs"
fi
# Sécurité : règles YARA mises à jour chaque semaine (indices de comportement suspect)
chmod 755 /usr/libexec/aetheros-yara /usr/libexec/aetheros-clavier-virtuel /usr/libexec/aetheros-capture

# « Choisir un fichier » dans les applications (navigateur, messagerie…) : notre explorateur à la
# place de la fenêtre de KDE. Les demandes passent par xdg-desktop-portal ; on lui dit de confier la
# partie fichiers à aetheros-portail, et tout le reste à KDE comme avant (aetheros-portail lui
# repasse aussi la demande si notre fenêtre ne s'ouvre pas). Un fichier de /etc remplace en entier
# celui de /usr/share : on repart donc du sien.
chmod 755 /usr/libexec/aetheros-portail /usr/libexec/aetheros-clavier
mkdir -p /etc/xdg-desktop-portal
portails=/etc/xdg-desktop-portal/kde-portals.conf
if [ -f /usr/share/xdg-desktop-portal/kde-portals.conf ]; then
    grep -v '^org\.freedesktop\.impl\.portal\.FileChooser=' /usr/share/xdg-desktop-portal/kde-portals.conf > "$portails"
else
    printf '[preferred]\ndefault=kde\n' > "$portails"
fi
grep -q '^\[preferred\]$' "$portails"
sed -i 's/^\[preferred\]$/[preferred]\norg.freedesktop.impl.portal.FileChooser=aetheros;kde/' "$portails"
grep -q '^org.freedesktop.impl.portal.FileChooser=aetheros;kde$' "$portails"
cat "$portails"
/usr/bin/python3 -c 'import gi; from gi.repository import Gio, GLib'
systemctl enable aetheros-yara.timer

# Plusieurs écrans : la souris passe de l'un à l'autre sans accrocher. D'origine, KWin retient le
# pointeur un instant au bord d'un écran qui porte une barre ou un coin actif, et il faut pousser.
kwriteconfig6 --file /etc/xdg/kwinrc --group EdgeBarrier --key EdgeBarrier 0
kwriteconfig6 --file /etc/xdg/kwinrc --group EdgeBarrier --key CornerBarrier false
grep -A2 '^\[EdgeBarrier\]' /etc/xdg/kwinrc | grep -q '^EdgeBarrier=0'
if grep -rqs '^EdgeBarrier=\|^CornerBarrier=' /usr/share/kde-settings/kde-profile/default/xdg/kwinrc; then
    echo "kwinrc : le profil de Fedora règle déjà la retenue du pointeur, le nôtre ne s'appliquerait pas" >&2; exit 1
fi

# Écrans de tailles différentes : la souris passe quand même de l'un à l'autre (script de KWin
# « aetheros-passage » et son service, qui pose le pointeur par un périphérique virtuel). Réglable
# dans Paramètres > Affichage.
chmod 755 /usr/libexec/aetheros-passage
python3 -m py_compile /usr/libexec/aetheros-passage
chmod 755 /usr/libexec/aetheros-fonds /usr/libexec/aetheros-theme-installation /usr/libexec/aetheros-rgb
python3 -m py_compile /usr/libexec/aetheros-fonds
python3 -c 'import json; m = json.load(open("/usr/share/kwin/scripts/aetheros-passage/metadata.json")); assert m["KPlugin"]["Id"] == "aetheros-passage"'
test -s /usr/share/kwin/scripts/aetheros-passage/contents/code/main.js
kwriteconfig6 --file /etc/xdg/kwinrc --group Plugins --key aetheros-passageEnabled true
grep -A4 '^\[Plugins\]' /etc/xdg/kwinrc | grep -q '^aetheros-passageEnabled=true'
ls /usr/share/kwin/scripts | head -20
grep -rs 'uinput' /usr/lib/udev/rules.d/ | head -5 || true

# Verr. maj comme sous Windows sur les claviers AZERTY : l'option « aetheros:verrmaj » de /etc/xkb
# (posée par /usr/libexec/aetheros-clavier à l'ouverture de session) doit se compiler avec le
# clavier français de cette version, et laisser les autres dispositions comme elles étaient.
# Vérifié avec la bibliothèque dont KWin se sert (xkbcli n'est pas dans l'image) : si la disposition ne se
# compile pas, KWin retombe sur le clavier anglais.
rpm -q libxkbcommon xkeyboard-config || true
python3 /ctx/build/verifier_clavier.py

# Capture d'ecran facon Windows : Impr. ecran et Meta+Maj+S ouvrent la selection de zone, puis
# l'image est copiee et enregistree sans ouvrir de fenetre (aetheros-capture.desktop).
sed -i 's/^X-KDE-Shortcuts=Print,Meta+Shift+S$/X-KDE-Shortcuts=/' /usr/share/applications/org.kde.spectacle.desktop
grep -q '^X-KDE-Shortcuts=$' /usr/share/applications/org.kde.spectacle.desktop
ln -sf ../applications/aetheros-capture.desktop /usr/share/kglobalaccel/aetheros-capture.desktop
# --- Verr. num allumé à l'écran de connexion et à l'ouverture de session, comme sous Windows
# (KWin lit ce réglage en démarrant ; l'interrupteur est dans Paramètres > Périphériques > Clavier)
kwriteconfig6 --file /etc/xdg/kcminputrc --group Keyboard --key NumLock 0
grep -A3 '^\[Keyboard\]' /etc/xdg/kcminputrc | grep -q '^NumLock=0'

# Autres raccourcis façon Windows : Win+I (Paramètres), Win+E (Explorateur), Win+R (Exécuter),
# Ctrl+Maj+Échap (Gestionnaire des tâches). Win+L, Win+D, Win+V, Win+P, Alt+Tab sont ceux de Plasma ;
# Win+Tab (vue d'ensemble) est réglé dans /etc/xdg/kglobalshortcutsrc.
ln -sf ../applications/aetheros-parametres.desktop /usr/share/kglobalaccel/aetheros-parametres.desktop
ajouter_raccourci() {   # fichier .desktop, raccourci : ajoute le raccourci s'il manque
    [ -f "$1" ] || return 0
    if grep -q '^X-KDE-Shortcuts=' "$1"; then
        grep -q "^X-KDE-Shortcuts=.*$2" "$1" || sed -i "s/^X-KDE-Shortcuts=\(.\+\)$/X-KDE-Shortcuts=\1,$2/; s/^X-KDE-Shortcuts=$/X-KDE-Shortcuts=$2/" "$1"
    else
        sed -i "0,/^\[Desktop Entry\]$/s//[Desktop Entry]\nX-KDE-Shortcuts=$2/" "$1"
    fi
    ln -sf "../applications/$(basename "$1")" "/usr/share/kglobalaccel/$(basename "$1")"
    grep "^X-KDE-Shortcuts=" "$1"
}
# Win+E ouvre Fichiers : le raccourci quitte Dolphin pour notre explorateur
if [ -f /usr/share/applications/org.kde.dolphin.desktop ]; then
    sed -i -E '/^X-KDE-Shortcuts=/{s/Meta\+E,?//; s/,$//}' /usr/share/applications/org.kde.dolphin.desktop
fi
ln -sf ../applications/aetheros-fichiers.desktop /usr/share/kglobalaccel/aetheros-fichiers.desktop
ajouter_raccourci /usr/share/applications/org.kde.krunner.desktop Meta+R
ajouter_raccourci /usr/share/applications/org.kde.plasma-systemmonitor.desktop Ctrl+Shift+Esc
# L'outil de capture porte un nom parlant, dans le menu comme dans ses notifications
for f in /usr/share/applications/org.kde.spectacle.desktop /usr/share/knotifications6/spectacle.notifyrc; do
    sed -i -e "s/^Name=Spectacle$/Name=Screen/" -e "s/^Name\[fr\]=Spectacle$/Name[fr]=Screen/" "$f"
    grep -q "^Name=Screen$" "$f"
done

# Clic droit du bureau : « Personnaliser » et « Affichage » ouvrent les Paramètres d'AetherOS
python3 /ctx/build/menu_bureau.py
update-desktop-database /usr/share/applications || true
gtk-update-icon-cache -f /usr/share/icons/hicolor || true

# --- Habillage : fond d'écran, thème global, écran de connexion, police
WP=/usr/share/wallpapers/AetherOS/contents/images
LNF=/usr/share/plasma/look-and-feel/org.aetheros.desktop
VAPOR=/usr/share/plasma/look-and-feel/com.valve.vapor.desktop
install -d "$WP" "$LNF/contents/previews" "$LNF/contents/splash/images"
# le léger grain évite les bandes dans les dégradés ; graine fixe pour un résultat stable
magick -seed 7 -background none /ctx/branding/aetheros-fond.svg -attenuate 0.15 +noise Gaussian \
    -depth 8 -quality 93 "$WP/3840x2160.jpg"
# Photos du fond (branding/photos, voir son LISEZMOI) : quand elles sont là, elles remplacent le fond dessiné.
# La grande photo sert à aetheros-fonds (une seule image continue sur plusieurs écrans) ; le paquet de fond
# d'écran en reçoit le cadrage de l'écran principal.
PHOTOS=/ctx/branding/photos
FONDS=/usr/share/aetheros/fonds
photo_du_fond() {       # photo_du_fond sombre|clair dossier_du_paquet
    [ -f "$PHOTOS/$1.jpg" ] && [ -f "$PHOTOS/fonds.json" ] || return 0
    install -d "$FONDS"
    install -m644 "$PHOTOS/fonds.json" "$FONDS/fonds.json"
    magick "$PHOTOS/$1.jpg" -auto-orient -resize '7680x7680>' -strip -sampling-factor 4:4:4 -quality 94 "$FONDS/$1.jpg"
    read -r cx cy part < <(python3 -c "import json,sys; r=json.load(open(sys.argv[1]))[sys.argv[2]]; print(r['centre'][0], r['centre'][1], r['part'])" "$PHOTOS/fonds.json" "$1")
    /usr/libexec/aetheros-fonds --cadre "$FONDS/$1.jpg" "$cx" "$cy" "$part" 3840x2160 "$2/3840x2160.jpg"
    [ "$(magick identify -format '%wx%h' "$2/3840x2160.jpg")" = 3840x2160 ]
}
photo_du_fond sombre "$WP"
magick "$WP/3840x2160.jpg" -resize 600x338 "$LNF/contents/previews/preview.png"
magick "$WP/3840x2160.jpg" -quality 92 /usr/share/backgrounds/aetheros.jxl
ln -sf /usr/share/backgrounds/aetheros.jxl /usr/share/backgrounds/default.jxl
ln -sf /usr/share/backgrounds/aetheros.jxl /usr/share/backgrounds/default-dark.jxl
# variante claire : même horizon, en plein jour
WPC=/usr/share/wallpapers/AetherOS-clair/contents/images
LNFC=/usr/share/plasma/look-and-feel/org.aetheros.desktop.clair
install -d "$WPC" "$LNFC/contents/previews"
magick -seed 7 -background none /ctx/branding/aetheros-fond-clair.svg -attenuate 0.08 +noise Gaussian     -depth 8 -quality 93 "$WPC/3840x2160.jpg"
photo_du_fond clair "$WPC"
magick "$WPC/3840x2160.jpg" -resize 600x338 "$LNFC/contents/previews/preview.png"
cp -a "$LNF/contents/splash" "$LNFC/contents/" 2>/dev/null || true
# logo de l'écran de chargement : rendu en image fixe (les filtres du SVG ne sont pas gérés par Qt)
magick -background none -density 300 /ctx/branding/aetheros-symbole-atome.svg -resize 720x720 "$LNF/contents/splash/images/aetheros.png"
install -Dm644 /ctx/branding/aetheros-symbole.svg /usr/share/icons/hicolor/scalable/apps/aetheros-symbol.svg
# menu de démarrage (GRUB) : fond assombri, logo, sélection arrondie, police Inter en .pf2
GT=/usr/share/aetheros/grub
# Toutes les images en PNG RVBA 8 bits (« PNG32: ») : le lecteur PNG de GRUB ne lit pas tous les formats.
magick "$WP/3840x2160.jpg" -resize 1920x1080^ -gravity center -extent 1920x1080 \
    -fill '#05070b' -colorize 45% -depth 8 "PNG32:$GT/fond.png"
magick -background none -density 300 /ctx/branding/aetheros-symbole.svg -resize 88x110 \
    -gravity center -extent 88x110 -depth 8 "PNG32:$GT/logo.png"
magick -size 24x46 xc:none -fill 'rgba(255,255,255,0.10)' -draw 'roundrectangle 0,0 47,45 12,12' \
    -crop 12x46+0+0 +repage -depth 8 "PNG32:$GT/choix_w.png"
magick "$GT/choix_w.png" -flop -depth 8 "PNG32:$GT/choix_e.png"
magick -size 8x46 xc:'rgba(255,255,255,0.10)' -depth 8 "PNG32:$GT/choix_c.png"
magick -size 8x8 xc:'rgba(5,7,11,0.85)' -depth 8 "PNG32:$GT/terminal_c.png"
dnf5 -y install --setopt=install_weak_deps=False grub2-tools-extra || true
police=$(find /usr/share/fonts -iname 'Inter*.[ot]tf' | grep -iv italic | sort | head -n1)
# Police du terminal graphique de GRUB, chargée avant celles du thème (voir aetheros-demarrage)
unicode=$(find /usr/share/grub /usr/lib/grub /boot -name unicode.pf2 2>/dev/null | head -n1)
if [ -n "$unicode" ]; then
    cp "$unicode" "$GT/terminal.pf2"
elif command -v grub2-mkfont >/dev/null && [ -n "$police" ]; then
    grub2-mkfont -s 14 -o "$GT/terminal.pf2" "$police"
fi
if command -v grub2-mkfont >/dev/null && [ -n "$police" ]; then
    for taille in 16 20 32; do
        grub2-mkfont -n Inter -s "$taille" -o "$GT/inter-$taille.pf2" "$police"
    done
else
    for taille in 16 20 32; do cp "$unicode" "$GT/inter-$taille.pf2"; done
fi
ls "$GT"/inter-20.pf2 "$GT"/terminal.pf2 "$GT"/fond.png "$GT"/logo.png
magick identify "$GT"/*.png
cp -n "$VAPOR/contents/plasmoidsetupscripts/org.kde.plasma.systemtray.js" "$LNF/contents/plasmoidsetupscripts/" || true
sed -i -e 's|^LookAndFeelPackage=.*|LookAndFeelPackage=org.aetheros.desktop|' \
       -e 's|=Noto Sans,|=Inter,|' /etc/xdg/kdeglobals
grep -q '^LookAndFeelPackage=org.aetheros.desktop' /etc/xdg/kdeglobals
# AetherOS est silencieux par défaut : pas de sons de notification du bureau (réglage « Sons du
# système » de Plasma, réactivable dans les Paramètres du système).
if grep -q '^\[Sounds\]' /etc/xdg/kdeglobals; then
    sed -i '/^\[Sounds\]/,/^\[/{/^Enable=/d}' /etc/xdg/kdeglobals
    sed -i 's|^\[Sounds\]$|[Sounds]\nEnable=false|' /etc/xdg/kdeglobals
else
    printf '\n[Sounds]\nEnable=false\n' >> /etc/xdg/kdeglobals
fi
grep -A3 '^\[Sounds\]' /etc/xdg/kdeglobals | grep -q '^Enable=false'
# Nos fenêtres (Paramètres, Magasin, Compatibilité) dessinent leur propre barre : le décor Breeze
# leur retire la sienne et garde l'ombre, les coins arrondis et les bords qui redimensionnent.
# Ajouté à la suite de ce que Bazzite aurait déjà mis dans ce fichier.
if grep -qs '^\[Windeco Exception 0\]' /etc/xdg/breezerc; then
    echo "breezerc : une exception n° 0 existe déjà, la nôtre est à renuméroter" >&2; exit 1
fi
{ [ ! -s /etc/xdg/breezerc ] || echo; grep -v '^#' /usr/share/aetheros/breezerc-fenetres; } >> /etc/xdg/breezerc
grep -q '^HideTitleBar=true' /etc/xdg/breezerc

# Une seule fenêtre de réglages : les roues dentées du bureau (notifications, volume, réseau…) ouvrent
# nos Paramètres quand ils savent faire le réglage. La « Configuration du système » de KDE est rangée
# à côté et sert pour tout le reste (voir /usr/share/aetheros/systemsettings-aetheros).
if [ -x /usr/bin/systemsettings ] && [ ! -L /usr/bin/systemsettings ]; then
    mv /usr/bin/systemsettings /usr/libexec/aetheros-systemsettings-kde
    install -m 755 /usr/share/aetheros/systemsettings-aetheros /usr/bin/systemsettings
    [ -x /usr/libexec/aetheros-systemsettings-kde ]
else
    echo "systemsettings introuvable ou inattendu : la fenêtre de KDE garde ses réglages" >&2
fi
if [ -f /etc/xdg/kscreenlockerrc ]; then
    sed -i 's|/usr/share/wallpapers/convergence.jxl|/usr/share/backgrounds/aetheros.jxl|g' /etc/xdg/kscreenlockerrc
fi

# --- Demande du mot de passe administrateur : notre carte de verre (/usr/share/aetheros/agent) à la
# place de la fenêtre de KDE. L'écran de verrouillage, lui, reste celui de Plasma, complet.
# Si la bibliothèque de polkit ou le service de Plasma manquent, on retire notre réglage : l'agent de
# KDE reste alors seul en place.
python3 -m py_compile /usr/share/aetheros/agent/aetheros_agent.py
if [ -f /usr/lib/systemd/user/plasma-polkit-agent.service ] \
   && python3 -c "import gi; gi.require_version('Polkit', '1.0'); gi.require_version('PolkitAgent', '1.0'); from gi.repository import Polkit, PolkitAgent, Gio, GLib; import PySide6.QtQuick"; then
    echo "agent : demande du mot de passe administrateur AetherOS en place"
    # la carte reste au-dessus des autres fenêtres et hors de la barre des tâches
    if [ ! -e /etc/xdg/kwinrulesrc ]; then
        printf '%s\n' '[General]' 'count=1' 'rules=aetheros-agent' '' '[aetheros-agent]' \
            'Description=Demande du mot de passe administrateur AetherOS' \
            'wmclass=org.aetheros.agent' 'wmclassmatch=1' 'above=true' 'aboverule=2' \
            'skiptaskbar=true' 'skiptaskbarrule=2' 'skippager=true' 'skippagerrule=2' > /etc/xdg/kwinrulesrc
    fi
else
    echo "agent : polkit (gi) ou plasma-polkit-agent.service introuvable, la fenêtre de KDE est gardée"
    rm -rf /usr/lib/systemd/user/plasma-polkit-agent.service.d
fi
gtk-update-icon-cache -f /usr/share/icons/hicolor || true

# --- Session sobre : Steam ne s'ouvre plus tout seul à chaque ouverture de session
rm -f /etc/skel/.config/autostart/steam.desktop

# --- Accueils de la base : la fenêtre « Bazzite Portal » (en anglais) ne s'ouvre plus à la première
# session, ni les annonces Bazzite, ni la bannière Bazzite du terminal. Les outils restent installés.
rm -f /etc/skel/.config/autostart/bazzite-portal.desktop /etc/xdg/autostart/bazzite-announcement.desktop
rm -f /etc/profile.d/user-motd.sh

# --- Nom affiché (on garde ID=bazzite : les outils de la base s'y fient)
# PRETTY_NAME est aussi le titre de l'entrée du menu de démarrage ; DEFAULT_HOSTNAME le nom de la machine.
# Après une mise à jour, le menu propose la version en cours et la précédente : la date de fabrication
# les distingue (sans elle, deux lignes « AetherOS 0.1 » identiques). Sans accent : le menu peut être en texte.
fabrication="$(TZ=Europe/Paris date '+%d/%m/%Y %H:%M')"
sed -i -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"AetherOS ${VERSION} (${fabrication})\"|" \
       -e "s|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME=\"aetheros\"|" \
       -e "s|^BOOTLOADER_NAME=.*|BOOTLOADER_NAME=\"AetherOS ${VERSION}\"|" /usr/lib/os-release
grep -q '^DEFAULT_HOSTNAME="aetheros"$' /usr/lib/os-release
grep -Eq '^PRETTY_NAME="AetherOS [0-9.]+ \([0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}\)"$' /usr/lib/os-release
# Le nom de l'entrée de démarrage dans le micrologiciel (menu de démarrage du PC, touche F12) est tiré
# par l'installation de /etc/system-release, où la base écrit « Bazzite release … ».
publication="$(readlink -f /etc/system-release)"
sed -i -E 's/^.*( release .*)$/AetherOS\1/' "$publication"
grep -q '^AetherOS release ' "$publication" || echo "AetherOS release ${VERSION}" > "$publication"
cat "$publication"

# --- Écran de chargement du système installé : le message de préparation du premier démarrage est
# en français, et le logo AetherOS (themes/spinner/watermark.png) remplace celui de la base. Le logo
# est lu depuis l'image de démarrage, qu'il faut donc refabriquer avec les réglages de la base.
if [ -f /usr/libexec/bazzite-hardware-setup ]; then
    sed -i 's|--text="Preparing System - Please wait, this may take a while"|--text="Préparation du système, merci de patienter"|' \
        /usr/libexec/bazzite-hardware-setup
fi
# Thème de chargement AetherOS : le logo à l'atome animé au centre, le nom en dessous. Les images de
# saisie (mot de passe d'un disque chiffré) sont reprises du thème d'origine.
theme=/usr/share/plymouth/themes/aetheros
python3 /ctx/build/ecran_demarrage.py "${theme}"
cp /usr/share/plymouth/themes/spinner/{bullet,capslock,entry,keyboard,keymap-render,lock}.png "${theme}/"
[ -f "${theme}/throbber-0180.png" ]
plymouth-set-default-theme aetheros
[ "$(plymouth-set-default-theme)" = "aetheros" ]
noyau="$(basename "$(dirname "$(ls /usr/lib/modules/*/vmlinuz | head -n 1)")")"
[ -n "${noyau}" ] && [ -f "/usr/lib/modules/${noyau}/initramfs.img" ]
DRACUT_NO_XATTR=1 dracut --force --reproducible --no-hostonly --kver "${noyau}" "/usr/lib/modules/${noyau}/initramfs.img"
chmod 0600 "/usr/lib/modules/${noyau}/initramfs.img"
# (liste écrite dans un fichier : avec pipefail, un grep -q qui s'arrête tôt ferait échouer la commande)
lsinitrd "/usr/lib/modules/${noyau}/initramfs.img" > /tmp/contenu-demarrage.txt
grep -q 'themes/aetheros/throbber-0001.png' /tmp/contenu-demarrage.txt
grep -q 'themes/aetheros/aetheros.plymouth' /tmp/contenu-demarrage.txt
grep -q 'ostree-prepare-root' /tmp/contenu-demarrage.txt
rm -f /tmp/contenu-demarrage.txt
echo "${VERSION}" > /usr/share/aetheros/version
