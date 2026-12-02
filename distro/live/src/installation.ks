
# ---------------------------------------------------------------- AetherOS
# L'installation reste interactive : disque, partage avec Windows et compte sont choisis à l'écran.

%pre
mkdir -p /tmp/aetheros_installation
%end

# Un disque Windows chiffré par BitLocker ne peut pas être redimensionné : on prévient avant de commencer.
%pre --log=/tmp/aetheros_installation/bitlocker.log
if lsblk -o FSTYPE --json | jq -e '.blockdevices | map(select(.fstype == "BitLocker")) | . != []' >/dev/null; then
    run0 --user=liveuser yad --on-top --center --width=520 --title="AetherOS" \
        --text="<span size='large'>Un disque Windows chiffré (BitLocker) a été détecté</span>\n\nPour installer AetherOS à côté de Windows sur ce disque, désactivez d'abord BitLocker depuis Windows, ou choisissez un autre disque.\n\nRien n'est modifié tant que vous n'avez pas confirmé l'installation." \
        --button="Continuer":0 --button="Annuler l'installation":10
    if [ $? -eq 10 ]; then
        pkill liveinst
        pkill firefox
    fi
fi
%end

# Le dossier de démarrage de la base est recréé par l'installation (doit suivre efi_dir du profil)
%pre-install --erroronfail
rm -rf /mnt/sysroot/boot/efi/EFI/fedora
%end

%onerror
run0 --user=liveuser yad --center --text-info --width=700 --height=420 --title="AetherOS" \
    --text="L'installation a rencontré une erreur. Voici le journal :" --button="Fermer":0 < /tmp/anaconda.log
%end

# Langue et clavier : ceux de la session d'installation sont reportés sur le système installé
# (sans cela il démarre en anglais avec un clavier américain).
%post --nochroot --log=/tmp/aetheros_installation/langue.log
langue="${LANG:-}"
case "$langue" in
    [a-z][a-z]_[A-Z][A-Z]*) ;;
    *) langue="$(sed -n 's/^LANG=//p' /etc/locale.conf | tr -d '"')" ;;
esac
case "$langue" in [a-z][a-z]_[A-Z][A-Z]*) ;; *) langue="fr_FR.UTF-8" ;; esac
case "$langue" in *.*) ;; *) langue="$langue.UTF-8" ;; esac

disposition="$(localectl status | sed -n 's/^ *X11 Layout: *//p')"
variante="$(localectl status | sed -n 's/^ *X11 Variant: *//p')"
console="$(localectl status | sed -n 's/^ *VC Keymap: *//p')"
case "$disposition" in ""|"(unset)"|"n/a") disposition="fr" ;; esac
case "$console" in ""|"(unset)"|"n/a") console="$disposition" ;; esac

# Le système déposé : sa racine telle qu'Anaconda la monte, et son dossier dans le dépôt du disque
for racine in /mnt/sysroot /mnt/sysimage /mnt/sysimage/ostree/deploy/*/deploy/*.[0-9]*; do
    [ -d "$racine/etc" ] && [ -e "$racine/usr/lib/os-release" ] || continue
    echo "LANG=$langue" > "$racine/etc/locale.conf"
    echo "KEYMAP=$console" > "$racine/etc/vconsole.conf"
    mkdir -p "$racine/etc/X11/xorg.conf.d"
    {
        echo 'Section "InputClass"'
        echo '        Identifier "system-keyboard"'
        echo '        MatchIsKeyboard "on"'
        echo "        Option \"XkbLayout\" \"$disposition\""
        [ -z "$variante" ] || [ "$variante" = "(unset)" ] || echo "        Option \"XkbVariant\" \"$variante\""
        echo 'EndSection'
    } > "$racine/etc/X11/xorg.conf.d/00-keyboard.conf"
    echo "écrit dans $racine : langue=$langue disposition=$disposition console=$console"
done
%end

# Secure Boot : le noyau d'AetherOS est signé par la clé de sa base (Universal Blue). Quand Secure Boot
# est actif, on demande à la carte mère d'accepter cette clé ; elle le confirmera au redémarrage
# par un écran bleu « MOK » où l'on saisit une seule fois le mot de passe ci-dessous.
%post --nochroot --log=/tmp/aetheros_installation/secureboot.log
key=/etc/pki/akmods/certs/akmods-ublue.der
if [ -d /sys/firmware/efi ] && [ -f "$key" ] && mokutil --sb-state 2>/dev/null | grep -qi enabled; then
    printf '%s\n%s\n' aetheros aetheros | mokutil --import "$key" || :
fi
%end

# Le système installé : l'image AetherOS publiée, téléchargée pendant l'installation
ostreecontainer --url=@PAYLOAD_IMAGE@ --transport=registry --no-signature-verification
