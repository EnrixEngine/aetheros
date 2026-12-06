#!/usr/bin/bash
# Transforme l'image AetherOS en système « live » démarrable depuis une clé USB, avec l'installateur.
# Recette reprise de l'exemple Bazzite de Titanoboa (ublue-os/titanoboa, examples/bazzite),
# réduite à ce dont AetherOS a besoin et adaptée à une installation depuis le registre.
set -exo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${PAYLOAD_IMAGE:?image à installer manquante}"

mkdir -p "$(realpath /root)"

# ---------------------------------------------------------------- noyau du support
# Le support démarre avec le noyau Fedora d'origine, signé pour Secure Boot. Le système installé
# garde le noyau de l'image AetherOS : celui-ci ne sert qu'à la clé USB.
kernel_pkgs=(kernel kernel-core kernel-devel kernel-devel-matched kernel-modules kernel-modules-core kernel-modules-extra)
dnf -qy versionlock clear || true
dnf --setopt=protect_running_kernel=False -y remove "${kernel_pkgs[@]}" || true
(cd /usr/lib/modules && rm -rf -- ./*)
dnf -y --repo fedora,updates --setopt=tsflags=noscripts install kernel kernel-core
kernel=$(find /usr/lib/modules -maxdepth 1 -type d -printf '%P\n' | grep .)
depmod "$kernel"
dnf install -yq nvidia-gpu-firmware || true

# ---------------------------------------------------------------- démarrage depuis un support amovible
dnf install -y dracut-live
DRACUT_NO_XATTR=1 dracut -v --force --zstd --reproducible --no-hostonly \
    --add "dmsquash-live dmsquash-live-autooverlay" \
    "/usr/lib/modules/${kernel}/initramfs.img" "${kernel}"

# Session de démonstration : compte « liveuser » ouvert automatiquement
dnf install -y livesys-scripts
sed -i "s/^livesys_session=.*/livesys_session=kde/" /etc/sysconfig/livesys
systemctl enable livesys.service livesys-late.service

# La session live tient en mémoire : rien de ce que le système installé télécharge à son premier
# démarrage (applications Flatpak, définitions de l'antivirus) ne doit s'y lancer. Ces services
# rempliraient la mémoire et occuperaient le réseau pendant l'installation.
systemctl mask aetheros-applications.service clamav-freshclam.service
# Ces services règlent le système installé (chargeur de démarrage, contrôle après mise à jour,
# réglages matériels par rpm-ostree) : sur la session live ils échouent tous et ralentissent le démarrage.
systemctl mask bootloader-update.service greenboot-healthcheck.service bazzite-hardware-setup.service
# Le menu de démarrage du système installé n'a rien à habiller ici (pas de /boot à rouvrir)
systemctl mask aetheros-demarrage.service

# ---------------------------------------------------------------- installateur
# Anaconda fait le travail délicat (partitionnement, cohabitation avec Windows, comptes, chargeur
# de démarrage). Firefox en paquet : l'interface d'Anaconda s'affiche dans un navigateur.
dnf install -qy --enable-repo=fedora-cisco-openh264 --allowerasing firefox anaconda-live libblockdev-{btrfs,lvm,dm}
dnf install -qy --setopt=install_weak_deps=0 yad
mkdir -p /var/lib/rpm-state

# systemd 262 renvoie le code 73 quand il saute des lignes qui dépendent de l'identifiant de la
# machine (pas encore créé sur un système tout juste déposé). Les dossiers demandés sont bien créés,
# mais Anaconda n'accepte que 0 et 65 et arrête l'installation : on lui fait accepter 73 aussi.
tmpfiles_py=$(find /usr/lib64/python3*/site-packages/pyanaconda/modules/payloads/payload/rpm_ostree -name installation.py)
grep -q 'successful_return_codes=(0, 65)' "$tmpfiles_py"
sed -i 's/successful_return_codes=(0, 65)/successful_return_codes=(0, 65, 73)/' "$tmpfiles_py"
python3 -m py_compile "$tmpfiles_py"

# D'origine, « anaconda --liveinst » ignore le fichier donné par --kickstart et n'installe pas de
# façon automatique : notre installateur, qui écrit ce fichier d'après les choix faits à l'écran,
# n'aurait aucun effet (disque et compte « non renseignés »). On retire cette exception.
demarrage_py=$(find /usr/lib64/python3*/site-packages/pyanaconda -maxdepth 1 -name startup_utils.py)
grep -q 'if options.ksfile and not options.liveinst:' "$demarrage_py"
sed -i 's/if options.ksfile and not options.liveinst:/if options.ksfile:/' "$demarrage_py"
python3 -m py_compile "$demarrage_py"

# Préparation depuis Windows (migration/preparer.ps1) : la session d'installation démarre d'une
# partition du disque sur lequel on installe. D'origine, Anaconda protège alors le disque entier et
# toutes ses partitions (« No usable disks ») ; pour ce seul cas, signalé par notre installateur
# (/run/aetheros-installateur/partition), il ne protège que la partition de l'installateur.
modele_py=$(find /usr/lib64/python3*/site-packages/pyanaconda/modules/storage/devicetree -name model.py)
python3 - "$modele_py" <<'PY'
import sys
chemin = sys.argv[1]
source = open(chemin, encoding="utf-8").read()
ancre = """        device.protected = True
        log.debug("Marking device %s as protected.", device.name)
        if include_subtree:
"""
assert source.count(ancre) == 1, "model.py d'Anaconda a changé : rustine à revoir"
ajout = """        # AetherOS : installateur sur le disque de destination, on ne protège que sa partition
        try:
            with open("/run/aetheros-installateur/partition") as _f:
                if include_subtree and device.type == "partition" and device.name == _f.read().strip():
                    include_subtree = False
                    log.debug("AetherOS: only the installer partition %s is protected.", device.name)
        except OSError:
            pass
"""
ligne = '        log.debug("Marking device %s as protected.", device.name)\n'
open(chemin, "w", encoding="utf-8").write(source.replace(ancre, ancre.replace(ligne, ligne + ajout)))
PY
python3 -m py_compile "$modele_py"

# En français, certains libellés des formulaires (« Confirmez la phrase secrète ») sont plus larges
# que leur colonne et passent sous le champ voisin : on élargit la colonne des libellés.
css=/usr/share/cockpit/anaconda-webui/index.css
[ -f "${css}.gz" ]
gunzip "${css}.gz"
cat >> "${css}" <<'CSS'

/* AetherOS : colonne des libellés assez large pour les textes français */
.pf-v6-c-form{--pf-v6-c-form--m-horizontal__group-label--md--GridColumnWidth:15rem}
CSS
grep -q -- '--pf-v6-c-form--m-horizontal__group-label--md--GridColumnWidth: 9.375rem' "${css}"
gzip -9 "${css}"

install -Dm755 "$SRC/aetheros-rappel" /usr/libexec/aetheros-rappel
install -Dm644 "$SRC/aetheros.conf" /etc/anaconda/profile.d/aetheros.conf
# L'installateur reprend le nom du système du support : il doit dire « AetherOS »
# (l'identifiant technique de la base, ID=bazzite, ne change pas).
sed -i -e 's/^NAME=.*/NAME="AetherOS"/' -e 's/^PRETTY_NAME=.*/PRETTY_NAME="AetherOS 0.1"/' /usr/lib/os-release
echo "AetherOS 0.1" > /etc/system-release
install -d /usr/share/aetheros/installateur
sed "s|@PAYLOAD_IMAGE@|${PAYLOAD_IMAGE}|g" "$SRC/commun.ks" > /usr/share/aetheros/installateur/commun.ks
cat "$SRC/installation.ks" >> /usr/share/anaconda/interactive-defaults.ks
# Installateur AetherOS : même interface du début à la fin ; Anaconda reste l'installateur avancé
install -m644 "$SRC"/installateur/* /usr/share/aetheros/installateur/
install -Dm755 "$SRC/aetheros-installateur" /usr/bin/aetheros-installateur
install -Dm755 "$SRC/aetheros-installateur-racine" /usr/libexec/aetheros-installateur-racine
# Ce qui demande les droits d'administrateur passe par un seul outil, permis sans mot de passe en session live
echo 'liveuser ALL=(root) NOPASSWD: /usr/libexec/aetheros-installateur-racine' > /etc/sudoers.d/aetheros-installateur
chmod 440 /etc/sudoers.d/aetheros-installateur
python3 -m py_compile /usr/share/aetheros/installateur/aetheros_installateur.py

# L'installateur s'ouvre tout seul à l'arrivée sur le bureau
install -Dm644 "$SRC/aetheros-installer.desktop" /etc/xdg/autostart/aetheros-installer.desktop
install -Dm644 "$SRC/aetheros-installer.desktop" /usr/share/applications/aetheros-installateur.desktop

# Session live : ni lanceur de jeux ni magasin. Leur contenu se téléchargerait dans la mémoire vive
# (le dossier personnel de la session live y tient) : essai en machine virtuelle, Steam ouvert par
# mégarde y a écrit 1,3 Go, la mémoire était pleine et plus rien ne s'installait.
install -Dm755 "$SRC/aetheros-apres-installation" /usr/libexec/aetheros-apres-installation
# Par nom de fichier, et par commande : Bazzite ajoute d'autres entrées qui lancent Steam (« Mode Big
# Picture », bazzite-steam-bpm) ou Lutris (ouverture d'un fichier d'installation).
lanceurs='^Exec=(env +([A-Za-z_][A-Za-z0-9_]*=[^ ]* +)*)?([^ ]*/)?(steam|steam-runtime|bazzite-steam[a-z-]*|lutris|heroic)( |$)'
for fichier in /usr/share/applications/*.desktop; do
    case "$(basename "$fichier" .desktop)" in
        steam|net.lutris.Lutris|com.heroicgameslauncher.hgl|aetheros-magasin|aetheros-jeux) ;;
        *) grep -Eq "$lanceurs" "$fichier" || continue ;;
    esac
    nom="$(sed -n 's/^Name=//p' "$fichier" | head -n1 | tr -d '|&"\\')"
    sed -i -e "s|^Exec=.*|Exec=/usr/libexec/aetheros-apres-installation \"${nom:-Cette application}\"|" \
           -e '/^DBusActivatable=/d' -e '/^TryExec=/d' "$fichier"
    echo "session live, lanceur neutralisé : $fichier"
done
grep -H '^Exec=' /usr/share/applications/steam.desktop /usr/share/applications/aetheros-magasin.desktop || :

# Pas de verrouillage d'écran en session live : il masquerait l'installation en cours
cat >> /etc/xdg/kscreenlockerrc <<'CFG'

[Daemon]
Autolock=false
LockOnResume=false
CFG

# Session en français, clavier français (l'installateur permet d'en choisir d'autres)
echo 'LANG=fr_FR.UTF-8' > /etc/locale.conf
echo 'KEYMAP=fr' > /etc/vconsole.conf
install -Dm644 "$SRC/kxkbrc" /etc/xdg/kxkbrc
# Le bureau suit la disposition du système (celle que rend localectl) : sans elle, clavier américain.
mkdir -p /etc/X11/xorg.conf.d
cat > /etc/X11/xorg.conf.d/00-keyboard.conf <<'CFG'
Section "InputClass"
        Identifier "system-keyboard"
        MatchIsKeyboard "on"
        Option "XkbLayout" "fr"
        Option "XkbModel" "pc105"
EndSection
CFG

# ---------------------------------------------------------------- ce que la fabrication de l'ISO attend
dnf install -y grub2-efi-x64-cdboot xorriso isomd5sum
mkdir -p /boot/efi
cp -av /usr/lib/efi/*/*/EFI /boot/efi/
cp -v /boot/efi/EFI/fedora/grubx64.efi /boot/efi/EFI/BOOT/fbx64.efi

rm -f /etc/localtime
systemd-firstboot --timezone UTC || true

# En session live, / est une surcouche en mémoire : /var/tmp y serait trop petit pour l'installation.
rm -rf /var/tmp || :
mkdir -p /var/tmp
cat >/etc/systemd/system/var-tmp.mount <<'EOF'
[Unit]
Description=Espace temporaire plus grand pour la session live

[Mount]
What=tmpfs
Where=/var/tmp
Type=tmpfs
Options=size=50%%,nr_inodes=1m,x-systemd.graceful-option=usrquota

[Install]
WantedBy=local-fs.target
EOF
systemctl enable var-tmp.mount

install -Dm644 "$SRC/iso.yaml" /usr/lib/bootc-image-builder/iso.yaml

dnf clean all
rm -rf /var/cache/libdnf5 /var/cache/dnf /var/log/dnf5.log* || true
