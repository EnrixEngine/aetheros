
# ---------------------------------------------------------------- AetherOS
# Installateur avancé (Anaconda) : disque, partage avec Windows et compte sont choisis à l'écran.
# L'installateur AetherOS (aetheros-installateur) écrit son propre kickstart et inclut les mêmes
# sections communes.

%include /usr/share/aetheros/installateur/commun.ks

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

# PC préparé sous Windows : rappel de ce qui sera repris (dossiers, logiciels) et choix à décocher.
# À faire avant l'installation, qui efface EFI/fedora où l'outil Windows a déposé son rapport.
%pre --log=/tmp/aetheros_installation/rappel.log
/usr/libexec/aetheros-rappel || :
%end

