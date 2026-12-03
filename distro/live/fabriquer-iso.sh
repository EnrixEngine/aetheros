#!/usr/bin/env -S bash -exo pipefail
# Fabrique l'ISO « live » d'AetherOS à partir de l'image live (montée dans /rootfs).
# Repris de Titanoboa (ublue-os/titanoboa, build_iso.sh, licence Apache 2.0), avec en plus le menu
# de démarrage aux couleurs d'AetherOS : le même thème que sur le système installé.
#
# S'exécute dans un conteneur Fedora (voir .github/workflows/iso.yml) :
#   /rootfs  l'image live, en lecture seule        /output  où déposer l'ISO
# Réglages lus dans /rootfs/usr/lib/bootc-image-builder/iso.yaml (nom du support, entrées du menu).

dnf install -y squashfs-tools xorriso yq mtools dosfstools

mkdir -p /work/iso-root/boot/grub2 /work/iso-root/images/pxeboot /work/iso-root/LiveOS
cd /work

# Le système live, compressé
mksquashfs /rootfs /work/iso-root/LiveOS/squashfs.img -all-root -noappend -e sysroot -e ostree -comp zstd -Xcompression-level 19

config=/rootfs/usr/lib/bootc-image-builder/iso.yaml
[ -f "$config" ] || { echo >&2 "ERREUR : $config manquant"; exit 1; }
nom_support=$(yq '.label' <"$config")

# Noyau et disque mémoire de démarrage
cp -av /rootfs/usr/lib/modules/*/initramfs.img /work/iso-root/images/pxeboot/initrd.img
cp -av /rootfs/usr/lib/modules/*/vmlinuz /work/iso-root/images/pxeboot/vmlinuz

# Chargeur de démarrage UEFI (shim et GRUB signés)
cp -avT /rootfs/boot/efi/EFI /work/EFI

# Thème du menu : copié sur le support, chargé seulement si ses polices sont lisibles
theme=/rootfs/usr/share/aetheros/grub
bloc_theme=""
if [ -f "$theme/theme.txt" ] && [ -f "$theme/inter-20.pf2" ] && [ -f "$theme/terminal.pf2" ]; then
    mkdir -p /work/iso-root/boot/grub2/themes
    cp -aT "$theme" /work/iso-root/boot/grub2/themes/aetheros
    { bloc_theme="$(</dev/stdin)"; } <<'CFG'
# AetherOS : menu de démarrage
# Le terminal graphique prend la dernière police chargée et refuse de démarrer s'il n'y tient pas
# 40 colonnes (« glyphs too large to fit on screen ») : on l'ouvre donc avec la police du terminal
# seule, et les polices Inter du thème ne sont chargées qu'ensuite.
if loadfont /boot/grub2/themes/aetheros/terminal.pf2 ; then
  insmod all_video
  insmod gfxterm
  set gfxmode=auto
  terminal_output gfxterm
  insmod gfxmenu
  insmod png
  loadfont /boot/grub2/themes/aetheros/inter-16.pf2
  loadfont /boot/grub2/themes/aetheros/inter-20.pf2
  loadfont /boot/grub2/themes/aetheros/inter-32.pf2
  set theme=/boot/grub2/themes/aetheros/theme.txt
  export theme
fi
CFG
fi

# grub.cfg
{ grub_cfg="$(</dev/stdin)"; } <<CFG
set timeout=$(yq '.grub2.timeout // 10' <"$config")
set default="$(yq '.grub2.default // 0' <"$config")"
set menu_auto_hide=false

function load_video {
  insmod all_video
}

load_video
set gfxpayload=keep
insmod gzio
insmod part_gpt
insmod chain

search --no-floppy --set=root -l '$nom_support'

$bloc_theme
CFG
for i in $(yq '.grub2.entries | keys | .[]' <"$config"); do
    entree_nom=$(yq ".grub2.entries[$i].name" <"$config")
    entree_linux=$(yq ".grub2.entries[$i].linux" <"$config")
    entree_initrd=$(yq ".grub2.entries[$i].initrd" <"$config")
    grub_cfg+=$'\n'"menuentry '$entree_nom' {"$'\n'"  linux $entree_linux"
    [ "$entree_initrd" = "null" ] || grub_cfg+=$'\n'"  initrd $entree_initrd"
    grub_cfg+=$'\n'"}"
done

for dossier in /work/EFI/* /work/iso-root/boot/grub2; do
    echo "$grub_cfg" >"$dossier/grub.cfg"
done
echo "$grub_cfg"

# Fedora garde aussi une copie de EFI à la racine du support (préfixe figé dans GRUB et shim)
cp -avT /work/EFI /work/iso-root/EFI

# Partition de démarrage UEFI, puis l'ISO
truncate -s 100M /work/uefi.img
mkfs.fat -F32 /work/uefi.img
mcopy -v -i /work/uefi.img -s /work/EFI ::
xorriso -as mkisofs \
    -R \
    -V "$nom_support" \
    -partition_offset 16 \
    -appended_part_as_gpt \
    -append_partition 2 C12A7328-F81F-11D2-BA4B-00A0C93EC93B ./uefi.img \
    -iso_mbr_part_type EBD0A0A2-B9E5-4433-87C0-68B6B72699C7 \
    -e --interval:appended_partition_2:all:: \
    -no-emul-boot \
    -iso-level 3 \
    -o "/output/$nom_support.iso" \
    iso-root
