#!/bin/bash
# Simule, sur un disque d'essai, un PC Windows préparé pour AetherOS : pour valider en machine
# virtuelle l'écran de reprise de l'installateur, l'installation à côté de Windows et l'import des
# dossiers au premier démarrage, sans vrai Windows.
#
# À lancer en root dans la session live de l'ISO, AVANT d'utiliser l'installateur (le fermer, puis
# le rouvrir par l'icône du bureau une fois le disque prêt) :
#
#     simuler-windows.sh /dev/sdX [taille de la partition Windows en Go, 18 par défaut] [--effacer]
#
# Le disque reçoit : une partition système EFI (avec le rapport d'analyse dans EFI/fedora/migration.json,
# là où preparer.ps1 le dépose), la partition réservée de Microsoft, une partition NTFS « Windows »
# avec des dossiers personnels remplis de fichiers d'essai, puis de l'espace libre pour AetherOS.
# N'EFFACE QU'UN DISQUE VIDE, sauf avec --effacer. Jamais sur un vrai PC.
set -euo pipefail

disque="${1:?usage : simuler-windows.sh /dev/sdX [Go] [--effacer]}"
taille=18
effacer=0
for arg in "${@:2}"; do
    case "$arg" in
        --effacer) effacer=1 ;;
        *[!0-9]*) echo "argument inconnu : $arg" >&2; exit 2 ;;
        *) taille="$arg" ;;
    esac
done

[ "$(id -u)" -eq 0 ] || { echo "à lancer en root (sudo)" >&2; exit 1; }
[ -b "$disque" ] || { echo "$disque n'est pas un disque" >&2; exit 1; }
case "$(lsblk -dnro TYPE "$disque")" in disk|loop) ;; *) echo "$disque n'est pas un disque entier" >&2; exit 1 ;; esac
for outil in sfdisk wipefs mkfs.vfat mkfs.ntfs partprobe python3; do
    command -v "$outil" >/dev/null || { echo "outil manquant : $outil" >&2; exit 1; }
done
if lsblk -nro MOUNTPOINTS "$disque" | grep -q .; then
    echo "$disque a des partitions montées : ce n'est pas un disque d'essai libre" >&2; exit 1
fi
if [ "$effacer" -eq 0 ] && [ -n "$(lsblk -nro FSTYPE,PARTTYPE "$disque" | tr -d ' \n')" ]; then
    echo "$disque n'est pas vide : ajoutez --effacer pour le réécrire" >&2; exit 1
fi

attendre() { if command -v udevadm >/dev/null; then udevadm settle; else sleep 2; fi; }

wipefs -a "$disque" >/dev/null
sfdisk --quiet "$disque" <<TABLE
label: gpt
size=260MiB, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="EFI system partition"
size=16MiB, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE, name="Microsoft reserved partition"
size=${taille}GiB, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Basic data partition"
TABLE
partprobe "$disque"
attendre
mapfile -t parts < <(lsblk -nrpo PATH,TYPE "$disque" | awk '$2 == "part" { print $1 }')
[ "${#parts[@]}" -eq 3 ] || { echo "partitions inattendues : ${parts[*]}" >&2; exit 1; }
esp="${parts[0]}"; windows="${parts[2]}"

mkfs.vfat -F32 -n SYSTEM "$esp" >/dev/null
mkfs.ntfs -Q -L Windows "$windows" >/dev/null
attendre

tmp="$(mktemp -d)"
trap 'umount "$tmp/w" "$tmp/e" 2>/dev/null || :; rm -rf "$tmp"' EXIT
mkdir -p "$tmp/w" "$tmp/e"
mount -t ntfs3 "$windows" "$tmp/w" 2>/dev/null || mount -t ntfs-3g "$windows" "$tmp/w" || mount "$windows" "$tmp/w"
mount "$esp" "$tmp/e"

# ---- un Windows vraisemblable : dossiers personnels, fichiers à ne pas reprendre, système
u="$tmp/w/Users/Enrix"
mkdir -p "$u"/{Desktop,Documents/Cours,Pictures/Vacances,Music,Videos,Downloads} \
         "$tmp/w/Windows/System32" "$tmp/w/Program Files" "$tmp/w/\$RECYCLE.BIN"
echo "Note laissée sur le bureau de Windows." > "$u/Desktop/note.txt"
printf 'raccourci' > "$u/Desktop/Jeu.lnk"                       # ne doit pas être repris
printf '[.ShellClassInfo]\r\n' > "$u/Desktop/desktop.ini"       # ne doit pas être repris
echo "Rapport de stage, version finale." > "$u/Documents/rapport.txt"
echo "Cours de maths, chapitre 3 : é à ç œ" > "$u/Documents/Cours/maths chapitre 3.txt"
head -c 50M /dev/urandom > "$u/Documents/archive.bin"
head -c 2M /dev/urandom > "$u/Pictures/photo 1.jpg"
head -c 3M /dev/urandom > "$u/Pictures/Vacances/été 2026.jpg"
printf 'vignettes' > "$u/Pictures/Thumbs.db"                    # ne doit pas être repris
head -c 20M /dev/urandom > "$u/Videos/clip.mp4"
head -c 5M /dev/urandom > "$u/Downloads/installateur.exe"
echo "noyau factice" > "$tmp/w/Windows/System32/ntoskrnl.exe"

mkdir -p "$tmp/e/EFI/Microsoft/Boot" "$tmp/e/EFI/Boot" "$tmp/e/EFI/fedora"
echo "chargeur factice" > "$tmp/e/EFI/Microsoft/Boot/bootmgfw.efi"

# ---- le rapport, tel que l'écrit analyse.ps1 et que preparer.ps1 le dépose
partuuid="$(blkid -s PARTUUID -o value "$windows" | tr 'A-Z' 'a-z')"
RACINE="$tmp/w" PARTUUID="$partuuid" SORTIE="$tmp/e/EFI/fedora/migration.json" python3 - <<'PY'
import datetime
import json
import os

racine, partuuid = os.environ["RACINE"], os.environ["PARTUUID"]
noms = [("Bureau", "Desktop"), ("Documents", "Documents"), ("Images", "Pictures"), ("Vidéos", "Videos"),
        ("Musique", "Music"), ("Téléchargements", "Downloads")]
dossiers = []
for nom, sous in noms:
    relatif = "Users/Enrix/" + sous
    octets = fichiers = 0
    for base, _, liste in os.walk(os.path.join(racine, relatif)):
        for f in liste:
            octets += os.path.getsize(os.path.join(base, f))
            fichiers += 1
    dossiers.append({"nom": nom, "chemin": "C:\\" + relatif.replace("/", "\\"), "octets": octets,
                     "fichiers": fichiers, "dansLeNuage": False, "partition": partuuid, "relatif": relatif})
logiciels = [
    {"nom": "VLC media player", "editeur": "VideoLAN", "statut": "natif", "remplace": "VLC",
     "flatpak": "org.videolan.VLC", "note": ""},
    {"nom": "Xournal++", "editeur": "Xournal++ Team", "statut": "natif", "remplace": "Xournal++",
     "flatpak": "com.github.xournalpp.xournalpp", "note": ""},
    {"nom": "Steam", "editeur": "Valve", "statut": "inclus", "remplace": "Steam", "flatpak": "", "note": ""},
    {"nom": "Microsoft Office", "editeur": "Microsoft", "statut": "equivalent", "remplace": "ONLYOFFICE",
     "flatpak": "", "note": ""},
    {"nom": "Valorant", "editeur": "Riot Games", "statut": "windows", "remplace": "", "flatpak": "", "note": ""},
    {"nom": "Logiciel inconnu 3000", "editeur": "Inconnu", "statut": "essayer", "remplace": "", "flatpak": "",
     "note": ""},
]
rapport = {
    "version": 1, "date": datetime.datetime.now().isoformat(timespec="seconds"), "utilisateur": "Enrix",
    "machine": {"nom": "PC simulé (essai)", "processeur": "essai", "memoire": 8 * 1024 ** 3, "graphique": ["essai"],
                "windows": "Microsoft Windows 11 (simulé)", "uefi": True, "secureBoot": False,
                "demarrageRapide": False},
    "disques": [], "volumes": [], "dossiers": dossiers, "aTransferer": sum(d["octets"] for d in dossiers),
    "logiciels": logiciels, "obstacles": [],
}
with open(os.environ["SORTIE"], "w", encoding="utf-8-sig") as f:      # UTF-8 avec BOM, comme PowerShell
    json.dump(rapport, f, ensure_ascii=False, indent=1)
print(f"rapport : {len(dossiers)} dossiers, {rapport['aTransferer'] // 1024 ** 2} Mo, {len(logiciels)} logiciels")
PY

sync
umount "$tmp/w" "$tmp/e"
echo "Disque d'essai prêt :"
lsblk -o NAME,SIZE,FSTYPE,LABEL,PARTLABEL,PARTUUID "$disque"
echo "Partition de Windows : $windows (PARTUUID $partuuid). Rouvrez l'installateur par l'icône du bureau."
