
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
