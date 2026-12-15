# Sections communes à toutes les installations d'AetherOS : installateur AetherOS (kickstart généré)
# et installateur avancé (Anaconda, installation.ks). Lu par %include.

%pre
mkdir -p /tmp/aetheros_installation
%end

# Le dossier de démarrage de la base est recréé par l'installation (doit suivre efi_dir du profil)
%pre-install --erroronfail
rm -rf /mnt/sysroot/boot/efi/EFI/fedora
%end

%onerror
# Rapport d'essai sur le bureau de la session live, à transmettre (rien n'est envoyé)
bureau=/home/liveuser/Bureau; [ -d "$bureau" ] || bureau=/home/liveuser/Desktop; mkdir -p "$bureau"
/usr/bin/aetheros-rapport --sortie "$bureau/AetherOS-rapport-installation.txt" || :
chown -R liveuser: "$bureau" || :
# L'installateur AetherOS affiche lui-même l'erreur ; la fenêtre ne sert qu'à l'installateur avancé
if [ ! -e /run/aetheros-installateur/ks.cfg ]; then
    run0 --user=liveuser --setenv=XDG_RUNTIME_DIR="/run/user/$(id -u liveuser)" --setenv=WAYLAND_DISPLAY=wayland-0 \
        --setenv=DISPLAY=:0 yad --center --text-info --width=700 --height=420 --title="AetherOS" \
        --text="L'installation a rencontré une erreur. Voici le journal :" --button="Fermer":0 < /tmp/anaconda.log || :
fi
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
# Choix faits dans l'installateur AetherOS, prioritaires sur ceux de la session
if [ -r /tmp/aetheros_installation/langue.env ]; then
    . /tmp/aetheros_installation/langue.env
    langue="${LANGUE:-$langue}"; disposition="${DISPOSITION:-$disposition}"
    variante="${VARIANTE:-}"; console="${CONSOLE:-$disposition}"
fi

# Le système déposé : sa racine telle qu'Anaconda la monte, et son dossier dans le dépôt du disque
for racine in /mnt/sysroot /mnt/sysimage /mnt/sysroot/ostree/deploy/*/deploy/*.[0-9]* /mnt/sysimage/ostree/deploy/*/deploy/*.[0-9]*; do
    [ -d "$racine/etc" ] && [ -e "$racine/usr/lib/os-release" ] || continue
    echo "LANG=$langue" > "$racine/etc/locale.conf"
    # XKBLAYOUT : c'est là que localed lit d'abord la disposition du bureau. Sans elle, le PC d'Enrix
    # s'est retrouvé avec « X11 Layout: (unset) », donc en clavier américain (6 décembre 2026).
    {
        echo "KEYMAP=$console"
        echo "XKBLAYOUT=$disposition"
        echo "XKBMODEL=pc105"
        [ -z "$variante" ] || [ "$variante" = "(unset)" ] || echo "XKBVARIANT=$variante"
    } > "$racine/etc/vconsole.conf"
    mkdir -p "$racine/etc/X11/xorg.conf.d"
    {
        echo 'Section "InputClass"'
        echo '        Identifier "system-keyboard"'
        echo '        MatchIsKeyboard "on"'
        echo "        Option \"XkbLayout\" \"$disposition\""
        [ -z "$variante" ] || [ "$variante" = "(unset)" ] || echo "        Option \"XkbVariant\" \"$variante\""
        echo 'EndSection'
    } > "$racine/etc/X11/xorg.conf.d/00-keyboard.conf"
    # Le système installé démarre sur le bureau, même après une installation en mode texte
    # (Anaconda choisit sinon multi-user.target, la console).
    mkdir -p "$racine/etc/systemd/system"
    ln -sfn /usr/lib/systemd/system/graphical.target "$racine/etc/systemd/system/default.target"
    echo "écrit dans $racine : langue=$langue disposition=$disposition console=$console, démarrage sur le bureau"
done
%end

# Menu de démarrage du système installé : le thème d'AetherOS et, s'il y a un Windows sur le PC, son
# entrée, dès le premier démarrage (aetheros-demarrage.service les tient ensuite à jour).
%post --nochroot --log=/tmp/aetheros_installation/demarrage.log
for racine in /mnt/sysroot/ostree/deploy/*/deploy/*.[0-9]* /mnt/sysimage/ostree/deploy/*/deploy/*.[0-9]*; do
    [ -f "$racine/usr/libexec/aetheros-demarrage" ] || continue
    for grub in /mnt/sysroot/boot/grub2 /mnt/sysimage/boot/grub2; do
        [ -d "$grub" ] || continue
        if AETHEROS_GRUB="$grub" AETHEROS_THEME="$racine/usr/share/aetheros/grub" bash "$racine/usr/libexec/aetheros-demarrage"; then
            echo "menu de démarrage préparé dans $grub"; ls -la "$grub"
        else
            echo "menu de démarrage non préparé dans $grub"
        fi
        break 2
    done
done
%end

# Reprise de Windows : les choix faits à l'écran de rappel sont déposés dans le système installé.
# aetheros-import (dossiers) et aetheros-applications (logiciels) les lisent au premier démarrage.
%post --nochroot --log=/tmp/aetheros_installation/migration.log
choix=/tmp/aetheros_installation/migration.json
if [ -s "$choix" ]; then
    for var in /mnt/sysroot/ostree/deploy/*/var /mnt/sysimage/ostree/deploy/*/var; do
        [ -d "$var" ] || continue
        mkdir -p "$var/lib/aetheros"
        install -m 600 "$choix" "$var/lib/aetheros/migration.json"
        echo "choix de migration déposés dans $var/lib/aetheros"
    done
fi
# Installateur lancé depuis une partition du disque : le système installé la retire à son premier démarrage
if [ -s /tmp/aetheros_installation/retrait-installateur.json ]; then
    for var in /mnt/sysroot/ostree/deploy/*/var /mnt/sysimage/ostree/deploy/*/var; do
        [ -d "$var" ] || continue
        mkdir -p "$var/lib/aetheros"
        install -m 600 /tmp/aetheros_installation/retrait-installateur.json "$var/lib/aetheros/retrait-installateur.json"
        echo "partition de l'installateur notée pour retrait dans $var/lib/aetheros"
    done
fi
# Disposition des écrans de la session d'installation : l'écran de connexion la reçoit dès le premier
# démarrage (aetheros-ecran-connexion). Sans elle, plusieurs écrans s'y recouvrent (horloges dédoublées).
ecrans=/home/liveuser/.config/kwinoutputconfig.json
if [ -s "$ecrans" ]; then
    for var in /mnt/sysroot/ostree/deploy/*/var /mnt/sysimage/ostree/deploy/*/var; do
        [ -d "$var" ] || continue
        mkdir -p "$var/lib/aetheros"
        install -m 644 "$ecrans" "$var/lib/aetheros/ecrans-installation.json"
        echo "disposition des écrans déposée dans $var/lib/aetheros"
    done
fi
# Journaux de l'installation, gardés pour le rapport d'essai
for var in /mnt/sysroot/ostree/deploy/*/var /mnt/sysimage/ostree/deploy/*/var; do
    [ -d "$var" ] || continue
    mkdir -p "$var/log/aetheros-installation"
    cp -a /tmp/aetheros_installation/. /tmp/anaconda.log /tmp/storage.log /tmp/program.log /tmp/packaging.log \
        "$var/log/aetheros-installation/" 2>/dev/null || :
done
%end

# Secure Boot : le noyau d'AetherOS est signé par la clé de sa base (Universal Blue). Quand Secure Boot
# est actif, on demande à la carte mère d'accepter cette clé ; elle le confirmera au redémarrage
# par un écran bleu « MOK » où l'on saisit une seule fois le mot de passe ci-dessous.
%post --nochroot --log=/tmp/aetheros_installation/secureboot.log
key=/etc/pki/akmods/certs/akmods-ublue.der
if [ -d /sys/firmware/efi ] && [ -f "$key" ] && mokutil --sb-state 2>/dev/null | grep -qi enabled; then
    # « ether » : l'écran MOK lit le clavier comme un clavier américain ; ces lettres sont aux mêmes
    # touches sur un clavier français (avec « aetheros », il fallait taper Q pour A).
    # Sans cela l'écran MOK ne reste que 10 secondes : passé ce délai la demande est perdue et le noyau
    # d'AetherOS est refusé au démarrage. Avec -1, l'écran attend qu'on appuie sur une touche.
    mokutil --timeout -1 || :
    printf '%s\n%s\n' ether ether | mokutil --import "$key" || :
fi
%end

# Le système installé : l'image AetherOS publiée, téléchargée pendant l'installation
ostreecontainer --url=@PAYLOAD_IMAGE@ --transport=registry --no-signature-verification
