"""La place d'AetherOS et de Windows sur un disque : ce qui est possible, et pourquoi.

Ce module ne modifie rien : il lit la table des partitions (sfdisk --json) et ce que lsblk sait de
chaque partition, puis dit quelles opérations sont sûres. Les opérations elles-mêmes viendront après,
et ne feront que ce que ce module a autorisé.

Ce qui limite tout est le voisinage sur le disque. Une partition ne peut grandir que vers la fin du disque,
dans la place libre qui la suit immédiatement : faire grandir son début obligerait à déplacer toutes ses
données, ce que personne ne fait sans risque sur un système en marche. De même, en réduisant une partition
on libère sa fin. Il en découle :

  - AetherOS grandit s'il y a de la place libre juste derrière lui ;
  - réduire AetherOS libère de la place derrière lui, utilisable par AetherOS plus tard ou par une nouvelle
    partition de données, mais pas par la partition qui le précède ;
  - Windows reprend la place libre qui suit immédiatement sa partition (par exemple celle que laisse
    l'installateur une fois supprimé), avec l'outil de disques de Windows ;
  - réduire Windows libère la fin de sa partition, c'est-à-dire la place juste avant AetherOS : AetherOS ne
    peut pas la prendre sans déplacer son début.

Mesures en octets partout, alignées sur 1 Mio.
"""
import math

MIO = 1024 ** 2
GIO = 1024 ** 3
MARGE_MIN = 10 * GIO           # AetherOS ne descend jamais sous ce qu'il occupe + cette marge
MARGE_PART = 0.10              # ... + 10 % de ce qu'il occupe
PLUS_PETITE_LIBRE = 512 * MIO  # une place libre plus petite n'est pas proposée

GPT_EFI = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
GPT_WINDOWS = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
GPT_RECUPERATION = "de94bba4-06d1-4d40-a16a-bfd50179d6ac"
GPT_RESERVEE = "e3c9e316-0b5c-4db8-817d-f92df00215ae"
GPT_LINUX = "0fc63daf-8483-4772-8e79-3d69d8477de4"


def _haut(valeur, pas=MIO):
    return int(math.ceil(valeur / pas) * pas)


def _bas(valeur, pas=MIO):
    return int(valeur // pas * pas)


def role(partition, infos):
    """Ce qu'est une partition pour l'utilisateur : efi, windows, aetheros, installateur, recuperation, linux, autre."""
    genre = (partition.get("type") or "").lower()
    fs = (infos.get("fstype") or "").lower()
    montages = [m for m in (infos.get("montages") or []) if m]
    if genre == GPT_EFI or any(m in ("/boot", "/boot/efi") for m in montages):
        return "efi"
    if genre in (GPT_RECUPERATION, GPT_RESERVEE):
        return "recuperation"
    if any(m in ("/", "/sysroot", "/var", "/var/home") for m in montages):
        return "aetheros"
    if fs == "iso9660":
        return "installateur"
    if fs in ("ntfs", "bitlocker") or (genre == GPT_WINDOWS and fs not in ("btrfs", "ext4", "xfs")):
        return "windows"
    if fs in ("btrfs", "ext4", "xfs", "crypto_luks"):
        return "linux"
    return "autre"


def disposition(table, infos):
    """table : la sortie JSON de « sfdisk --json <disque> » ; infos : {noeud: {fstype, label, montages, taille, libre}}.

    Rend {"disque", "taille", "parts": [...], "libres": [...]} ordonné par position, avec pour chaque partition
    sa place sur le disque, son rôle et la place libre qui la suit immédiatement."""
    t = table["partitiontable"]
    secteur = int(t.get("sectorsize") or 512)
    debut_utile, fin_utile = int(t["firstlba"]) * secteur, (int(t["lastlba"]) + 1) * secteur
    parts = []
    for p in t.get("partitions", []):
        debut, taille = int(p["start"]) * secteur, int(p["size"]) * secteur
        info = infos.get(p["node"], {})
        parts.append({"noeud": p["node"], "numero": _numero(p["node"]), "debut": debut, "fin": debut + taille,
                      "taille": taille, "type": (p.get("type") or "").lower(), "nom": p.get("name") or "",
                      "uuid": (p.get("uuid") or "").lower(), "fstype": (info.get("fstype") or "").lower(),
                      "etiquette": info.get("label") or "", "montages": [m for m in info.get("montages") or [] if m],
                      "utilise": info.get("utilise"), "role": role(p, info)})
    parts.sort(key=lambda p: p["debut"])
    libres, curseur = [], debut_utile
    for p in parts + [{"debut": fin_utile, "fin": fin_utile}]:
        trou = (_haut(curseur), _bas(p["debut"]))
        if trou[1] - trou[0] >= PLUS_PETITE_LIBRE:
            libres.append({"debut": trou[0], "fin": trou[1], "taille": trou[1] - trou[0]})
        curseur = max(curseur, p["fin"])
    for p in parts:
        p["libre_apres"] = next((l["taille"] for l in libres if abs(l["debut"] - _haut(p["fin"])) < MIO), 0)
        p["libre_avant"] = next((l["taille"] for l in libres if abs(l["fin"] - _bas(p["debut"])) < MIO), 0)
    return {"disque": t.get("device", ""), "taille": fin_utile - debut_utile, "secteur": secteur,
            "parts": parts, "libres": libres}


def _numero(noeud):
    chiffres = ""
    for c in reversed(noeud):
        if not c.isdigit():
            break
        chiffres = c + chiffres
    return int(chiffres) if chiffres else 0


def plus_petite_taille_aetheros(utilise):
    """Ce que doit garder AetherOS : ce qu'il occupe, 10 % de plus et 10 Gio de marge."""
    return _haut(utilise + max(MARGE_MIN, utilise * MARGE_PART))


def possibilites(d):
    """Ce qui est possible sur ce disque, partition par partition.

    Rend une liste de dicts {partition, action, taille_max, ou, pourquoi} avec action parmi
    « agrandir », « reduire », « rendre » (la place libre qui suit une partition Windows lui revient) et
    « refus » (une partition qu'on ne touche pas, avec la raison)."""
    sortie = []
    for p in d["parts"]:
        if p["role"] == "aetheros":
            if p["libre_apres"] >= PLUS_PETITE_LIBRE:
                sortie.append({"partition": p["noeud"], "action": "agrandir", "taille_max": _bas(p["libre_apres"]),
                               "pourquoi": "de la place libre suit AetherOS : il peut s'y étendre, à chaud."})
            if p.get("utilise") is not None:
                mini = plus_petite_taille_aetheros(p["utilise"])
                reductible = _bas(p["taille"] - mini)
                if reductible >= PLUS_PETITE_LIBRE:
                    sortie.append({"partition": p["noeud"], "action": "reduire", "taille_max": reductible,
                                   "pourquoi": "AetherOS peut rendre cette place ; elle devient libre derrière lui."})
                else:
                    sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                                   "pourquoi": "AetherOS occupe presque toute sa partition : rien à rendre."})
            else:
                sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                               "pourquoi": "la place occupée n'a pas pu être mesurée : on ne réduit pas sans la connaître."})
        elif p["role"] == "windows":
            if p["fstype"] == "bitlocker":
                sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                               "pourquoi": "ce disque Windows est chiffré (BitLocker) : désactivez-le depuis Windows avant."})
                continue
            if p["libre_apres"] >= PLUS_PETITE_LIBRE:
                sortie.append({"partition": p["noeud"], "action": "rendre", "taille_max": _bas(p["libre_apres"]),
                               "pourquoi": "cette place libre suit Windows : l'outil de disques de Windows peut la lui rendre."})
            sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                           "pourquoi": "réduire Windows se fait depuis Windows (outil de disques) : la place libérée "
                                       "se trouve avant AetherOS, qui ne peut pas la prendre sans déplacer son début."
                           if p["libre_apres"] < PLUS_PETITE_LIBRE else
                           "réduire Windows se fait depuis Windows (outil de disques)."})
        elif p["role"] == "installateur":
            sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                           "pourquoi": "c'est la partition de l'installateur : elle est retirée toute seule au démarrage."})
        elif p["role"] in ("efi", "recuperation"):
            sortie.append({"partition": p["noeud"], "action": "refus", "taille_max": 0,
                           "pourquoi": "partition de démarrage ou de récupération : on n'y touche pas."})
    return sortie


def verifier_agrandir(d, noeud, ajout):
    """Peut-on ajouter « ajout » octets à la partition « noeud » ? Rend (ok, raison)."""
    p = next((x for x in d["parts"] if x["noeud"] == noeud), None)
    if not p or p["role"] != "aetheros":
        return False, "cette partition n'est pas celle d'AetherOS."
    if ajout < MIO:
        return False, "agrandissement trop petit."
    if ajout > p["libre_apres"]:
        return False, "il n'y a pas assez de place libre juste derrière AetherOS."
    return True, ""


def depuis_lsblk(disque):
    """Un disque de « lsblk -b -J » (avec START, SIZE, PARTTYPE, PARTLABEL, FSTYPE, LABEL, MOUNTPOINTS, FSUSED)
    → (table, infos) comme les attend disposition(). Sans droits particuliers : les limites utiles du disque
    sont déduites de sa taille (table GPT : 34 secteurs de réserve au début, 33 à la fin)."""
    taille = int(disque.get("size") or 0)
    parts, infos = [], {}
    for e in sorted(disque.get("children") or [], key=lambda c: int(c.get("start") or 0)):
        if e.get("type") != "part" or not e.get("start"):
            continue
        noeud = e.get("path") or ("/dev/" + (e.get("name") or ""))
        parts.append({"node": noeud, "start": int(e["start"]), "size": int(e["size"]) // 512,
                      "type": e.get("parttype") or "", "name": e.get("partlabel") or "",
                      "uuid": e.get("partuuid") or ""})
        utilise = e.get("fsused")
        infos[noeud] = {"fstype": e.get("fstype") or "", "label": e.get("label") or "",
                        "montages": [m for m in e.get("mountpoints") or [] if m],
                        "utilise": int(utilise) if utilise not in (None, "") else None}
    return ({"partitiontable": {"label": "gpt", "device": disque.get("path") or "", "sectorsize": 512,
                                "firstlba": 2048, "lastlba": taille // 512 - 34, "partitions": parts}}, infos)


NOMS = {"efi": "Démarrage", "windows": "Windows", "aetheros": "AetherOS", "installateur": "Installateur AetherOS",
        "recuperation": "Récupération", "linux": "Linux", "autre": "Autre partition"}
