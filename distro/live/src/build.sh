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

# ---------------------------------------------------------------- installateur
# Anaconda fait le travail délicat (partitionnement, cohabitation avec Windows, comptes, chargeur
# de démarrage). Firefox en paquet : l'interface d'Anaconda s'affiche dans un navigateur.
dnf install -qy --enable-repo=fedora-cisco-openh264 --allowerasing firefox anaconda-live libblockdev-{btrfs,lvm,dm}
dnf install -qy --setopt=install_weak_deps=0 yad
mkdir -p /var/lib/rpm-state

install -Dm644 "$SRC/aetheros.conf" /etc/anaconda/profile.d/aetheros.conf
echo "AetherOS 0.1" > /etc/system-release
sed "s|@PAYLOAD_IMAGE@|${PAYLOAD_IMAGE}|g" "$SRC/installation.ks" >> /usr/share/anaconda/interactive-defaults.ks

# L'installateur s'ouvre tout seul à l'arrivée sur le bureau
install -Dm644 "$SRC/aetheros-installer.desktop" /etc/xdg/autostart/aetheros-installer.desktop

# Session en français, clavier français (l'installateur permet d'en choisir d'autres)
echo 'LANG=fr_FR.UTF-8' > /etc/locale.conf
echo 'KEYMAP=fr' > /etc/vconsole.conf
install -Dm644 "$SRC/kxkbrc" /etc/xdg/kxkbrc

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
