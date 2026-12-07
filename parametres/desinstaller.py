"""Fiche de l'installation d'AetherOS, pour l'outil « Désinstaller AetherOS » qui tourne sous Windows.

Un système ne peut pas effacer le disque d'où il tourne : la désinstallation se fait depuis Windows.
Pour que l'outil ne supprime QUE les partitions d'AetherOS, c'est AetherOS qui les lui désigne, par leur
identifiant unique (celui de la table de partitions) et leur taille. L'outil refuse toute partition qui
ne correspond pas exactement, ou qui porte un type de Windows.

Sans Qt : seulement lsblk et efibootmgr.
"""
import json
import re
import socket
import subprocess
import time

LSBLK = ["lsblk", "-J", "-b", "-o", "PATH,TYPE,PARTUUID,PARTTYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS,MODEL"]
A_NOUS = {"/", "/sysroot", "/etc", "/var", "/var/home", "/home", "/boot"}
TYPE_EFI = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
# types de partition que Windows utilise : jamais dans la fiche
TYPES_WINDOWS = {"ebd0a0a2-b9e5-4433-87c0-68b6b72699c7", "e3c9e316-0b5c-4db8-817d-f92df00215ae",
                 "de94bba4-06d1-4d40-a16a-bfd50179d6ac", "5808c8aa-7e8f-42e0-85d2-e1e90434cfb3",
                 "af9b60a0-1431-4f62-bc68-3311714a69ad"}


def _lancer(commande):
    try:
        return subprocess.run(commande, capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _montages(noeud):
    """Tout ce qui est monté depuis cette partition, y compris à travers un chiffrement."""
    vus = {m for m in (noeud.get("mountpoints") or []) if m}
    for enfant in noeud.get("children") or []:
        vus |= _montages(enfant)
    return vus


def _systeme(noeud):
    """Le système de fichiers de la partition, ou celui qu'elle porte sous son chiffrement."""
    fs = (noeud.get("fstype") or "").lower()
    if fs == "crypto_luks":
        return "chiffré"
    return fs


def partitions(arbre):
    """(partitions d'AetherOS, partition de démarrage EFI) d'après la sortie de lsblk -J."""
    a_nous, efi = [], None

    def voir(noeud, disque):
        nonlocal efi
        if noeud.get("type") != "part":
            for enfant in noeud.get("children") or []:
                voir(enfant, noeud if noeud.get("type") == "disk" else disque)
            return
        montages = _montages(noeud)
        genre = (noeud.get("parttype") or "").lower()
        roles = sorted(montages & (A_NOUS | {"/boot/efi"}), key=lambda m: (m not in ("/", "/sysroot"), m))
        fiche = {"guid": (noeud.get("partuuid") or "").lower(), "taille": int(noeud.get("size") or 0),
                 "genre": _systeme(noeud), "role": roles[0] if roles else "", "uuid": noeud.get("uuid") or "",
                 "disque": " ".join((disque.get("model") or "").split())}
        if not fiche["guid"] or not fiche["taille"]:
            return
        if "/boot/efi" in montages:
            if genre == TYPE_EFI:
                efi = fiche
        elif montages & A_NOUS and genre not in TYPES_WINDOWS and genre != TYPE_EFI:
            a_nous.append(fiche)

    for disque in arbre.get("blockdevices") or []:
        voir(disque, disque)
    return a_nous, efi


def entree_de_demarrage(sortie):
    """(nom, dossier sur la partition EFI) de l'entrée d'où ce système a démarré, d'après efibootmgr."""
    courant = re.search(r"^BootCurrent:\s*([0-9A-Fa-f]{4})", sortie, re.M)
    if not courant:
        return "", ""
    ligne = re.search(rf"^Boot{courant.group(1)}\*?\s+(.*)$", sortie, re.M | re.I)
    if not ligne:
        return "", ""
    texte = ligne.group(1)
    nom = re.split(r"\t|\s+HD\(|\s+PciRoot\(", texte)[0].strip()
    dossier = re.search(r"\\EFI\\([^\\)]+)\\", texte, re.I)
    return nom, ("EFI\\" + dossier.group(1)) if dossier else ""


def fiche():
    """La fiche complète, ou None si ce système ne sait pas désigner ses partitions avec certitude."""
    try:
        arbre = json.loads(_lancer(LSBLK) or "{}")
    except ValueError:
        return None
    a_nous, efi = partitions(arbre)
    if not any(p["role"] in ("/", "/sysroot") for p in a_nous):
        return None
    nom, dossier = entree_de_demarrage(_lancer(["efibootmgr", "-v"]) or _lancer(["efibootmgr"]))
    demarrage = next((p["uuid"] for p in a_nous if p["role"] == "/boot"), "")
    return {"aetheros": 1, "ordinateur": socket.gethostname(), "date": time.strftime("%d/%m/%Y %H:%M"),
            "partitions": [{k: p[k] for k in ("guid", "taille", "genre", "role", "disque")} for p in a_nous],
            "efi": {"guid": efi["guid"], "taille": efi["taille"]} if efi and efi["guid"] else None,
            "entree": nom, "dossierEfi": dossier, "uuidDemarrage": demarrage}


if __name__ == "__main__":
    print(json.dumps(fiche(), ensure_ascii=False, indent=2))
