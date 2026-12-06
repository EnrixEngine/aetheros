"""Calibrage du HDR d'un écran : ce que KWin en sait, ce qu'on lui demande, import et export.

Un écran HDR annonce lui-même ses limites (la lumière la plus forte, la moyenne qu'il tient, son noir),
et il se trompe souvent. Le calibrage consiste à les corriger, et à choisir la luminosité du contenu
qui n'est pas en HDR (le bureau, la plupart des applications). KWin garde ces valeurs par écran ; on
les lit et on les pose par kscreen-doctor.

    etat(texte, nom)             les valeurs d'un écran, lues dans « kscreen-doctor -o »
    commandes(nom, reglages)     les arguments de kscreen-doctor qui posent ces réglages
    exporter(ecran, reglages)    le calibrage, en JSON à nous
    importer(contenu)            un calibrage : notre JSON, ou un profil de couleurs (ICC) de Windows

Réglages : {"pic", "moyenne", "noir"} en nits (None : la valeur annoncée par l'écran), {"sdr"} en nits,
{"couleurs"} de 0 à 100.
"""
import datetime
import json
import re
import struct

FORMAT = "aetheros-hdr"
BORNES = {"pic": (100, 10000), "moyenne": (50, 10000), "noir": (0.0, 5.0), "sdr": (50, 1000), "couleurs": (0, 100)}


def sans_couleurs(texte):
    return re.sub(r"\x1b\[[0-9;]*m", "", texte)


def _nombre(motif, bloc):
    trouve = re.search(motif, bloc)
    return float(trouve.group(1)) if trouve else None


def etat(texte, nom):
    """Ce que KWin sait du HDR de cet écran, ou None si l'écran n'y est pas ou n'est pas en HDR :
    {"sdr", "couleurs", "annonce": {"pic", "moyenne", "noir"}, "pic", "moyenne", "noir"} ; les trois derniers
    valent None tant que la valeur de l'écran n'est pas corrigée."""
    for bloc in re.split(r"^Output: ", sans_couleurs(texte), flags=re.M)[1:]:
        entete = bloc.split("\n", 1)[0].split()
        if len(entete) < 2 or entete[1] != nom:
            continue
        if not re.search(r"^\s*HDR: enabled", bloc, re.M):
            return None
        noir = _nombre(r"Min brightness: [\d.e+-]+ nits, overridden with: ([\d.e+-]+) nits", bloc)
        if noir is not None and noir * 10000 <= BORNES["noir"][1]:
            noir *= 10000           # kscreen-doctor affiche cette valeur divisée par 10 000
        entier = lambda v: None if v is None else int(round(v))  # noqa: E731
        return {
            "sdr": entier(_nombre(r"SDR brightness: ([\d.]+) nits", bloc)) or 200,
            "couleurs": entier(_nombre(r"SDR gamut wideness: ([\d.]+)%", bloc)) or 0,
            "annonce": {"pic": entier(_nombre(r"Peak brightness: ([\d.]+) nits", bloc)) or 0,
                        "moyenne": entier(_nombre(r"Max average brightness: ([\d.]+) nits", bloc)) or 0,
                        "noir": _nombre(r"Min brightness: ([\d.e+-]+) nits", bloc) or 0.0},
            "pic": entier(_nombre(r"Peak brightness: [^\n,]*, overridden with: ([\d.]+) nits", bloc)),
            "moyenne": entier(_nombre(r"Max average brightness: [^\n,]*, overridden with: ([\d.]+) nits", bloc)),
            "noir": None if noir is None else round(noir, 4),
        }
    return None


def propres(reglages):
    """Les réglages remis dans leurs bornes ; lève ValueError si l'un d'eux n'est pas un nombre."""
    if not isinstance(reglages, dict):
        raise ValueError("réglages illisibles")
    rendus = {}
    for cle, (mini, maxi) in BORNES.items():
        if cle not in reglages:
            continue
        valeur = reglages[cle]
        if valeur is None and cle in ("pic", "moyenne", "noir"):
            rendus[cle] = None
            continue
        if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur != valeur:
            raise ValueError(f"valeur illisible pour « {cle} »")
        valeur = max(mini, min(maxi, valeur))
        rendus[cle] = round(float(valeur), 4) if cle == "noir" else int(round(valeur))
    if rendus.get("pic") and rendus.get("moyenne") and rendus["moyenne"] > rendus["pic"]:
        rendus["moyenne"] = rendus["pic"]       # la moyenne tenue ne dépasse pas le pic
    return rendus


def commandes(nom, reglages):
    """Les arguments de kscreen-doctor pour ces réglages (un seul appel les pose tous)."""
    r = propres(reglages)
    args = []
    if "pic" in r:
        args.append(f"output.{nom}.maxBrightnessOverride.{r['pic'] if r['pic'] else 'disable'}")
    if "moyenne" in r:
        args.append(f"output.{nom}.maxAverageBrightnessOverride.{r['moyenne'] if r['moyenne'] else 'disable'}")
    if "noir" in r:
        args.append(f"output.{nom}.minBrightnessOverride.{'disable' if r['noir'] is None else int(round(r['noir'] * 10000))}")
    if "sdr" in r:
        args.append(f"output.{nom}.sdr-brightness.{r['sdr']}")
    if "couleurs" in r:
        args.append(f"output.{nom}.sdrGamut.{r['couleurs']}")
    return args


def exporter(ecran, reglages, quand=None):
    """Le calibrage d'un écran, en texte JSON."""
    quand = quand or datetime.datetime.now()
    return json.dumps({"format": FORMAT, "version": 1, "ecran": str(ecran), "date": quand.strftime("%Y-%m-%d %H:%M"),
                       "reglages": propres(reglages)}, ensure_ascii=False, indent=2) + "\n"


def _s15(octets, pos):
    return struct.unpack_from(">i", octets, pos)[0] / 65536


def profil_icc(contenu):
    """Les luminosités écrites dans un profil de couleurs (ICC) : {"pic", "noir"} en nits, ce qui s'y trouve.
    L'outil de calibrage HDR de Windows les range dans la balise « MHC2 » ; « lumi » donne la luminosité de l'écran."""
    if len(contenu) < 132 or contenu[36:40] != b"acsp":
        raise ValueError("ce fichier n'est pas un profil de couleurs")
    (nombre,) = struct.unpack_from(">I", contenu, 128)
    if nombre > 500 or 132 + 12 * nombre > len(contenu):
        raise ValueError("profil de couleurs abîmé")
    balises = {}
    for i in range(nombre):
        signature, debut, taille = struct.unpack_from(">4sII", contenu, 132 + 12 * i)
        if debut + taille <= len(contenu):
            balises[signature] = contenu[debut:debut + taille]
    trouve = {}
    mhc2 = balises.get(b"MHC2")
    if mhc2 and len(mhc2) >= 20 and mhc2[:4] == b"MHC2":
        noir, pic = _s15(mhc2, 12), _s15(mhc2, 16)
        if 50 <= pic <= 10000:
            trouve["pic"] = pic
            if 0 <= noir <= 5:
                trouve["noir"] = noir
    lumi = balises.get(b"lumi")
    if "pic" not in trouve and lumi and len(lumi) >= 20 and lumi[:4] == b"XYZ ":
        pic = _s15(lumi, 12)
        if 50 <= pic <= 10000:
            trouve["pic"] = pic
    if not trouve:
        raise ValueError("ce profil de couleurs ne contient pas de calibrage HDR")
    return propres(trouve)


def importer(contenu):
    """Un calibrage lu dans un fichier : ({réglages}, d'où il vient). Lève ValueError avec la raison, dite simplement."""
    if contenu[36:40] == b"acsp":
        return profil_icc(contenu), "profil de couleurs"
    try:
        lu = json.loads(contenu.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("ce fichier n'est ni un calibrage AetherOS, ni un profil de couleurs") from None
    if not isinstance(lu, dict) or lu.get("format") != FORMAT or not isinstance(lu.get("reglages"), dict):
        raise ValueError("ce fichier n'est pas un calibrage AetherOS")
    reglages = propres(lu["reglages"])
    if not reglages:
        raise ValueError("ce calibrage est vide")
    return reglages, str(lu.get("ecran") or "")[:80]
