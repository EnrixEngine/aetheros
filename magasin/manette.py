"""Manette forcée : pour les vieux jeux Windows qui ne voient pas la manette alors que le système la voit.

Un vieux jeu ne connaît souvent qu'une seule manette, la première que Windows lui présente, et
seulement si elle a la forme d'une manette Xbox. Sous Proton, d'autres appareils (claviers et souris
de jeu, boîtiers audio, volants) peuvent se présenter avant elle, ou la manette peut arriver sous une
forme que le jeu ne comprend pas. « Forcer la manette » règle les deux, pour un jeu donné :

  - la manette passe par SDL, qui la présente au jeu comme une manette Xbox
    (PROTON_PREFER_SDL pour GE-Proton, PROTON_DISABLE_HIDRAW pour le Proton de Valve) ;
  - tous les autres appareils sont cachés au jeu (SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT, que le
    pilote de manettes de Proton lit lui aussi).

Le réglage est rangé là où le lanceur du jeu garde ses options : options de lancement de Steam,
réglages du jeu dans Heroic, réglages du programme pour l'outil de compatibilité. Ce module ne dépend
pas de Qt.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import time

HOME = os.path.expanduser("~")
APPAREILS = "/proc/bus/input/devices"
CLE = "SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT"
FIXES = {"PROTON_PREFER_SDL": "1", "PROTON_DISABLE_HIDRAW": "1"}
NOTRES = (CLE,) + tuple(FIXES)
_OPTION = re.compile(r"(?:^|\s)(?:%s)=\S*" % "|".join(NOTRES))


# ------------------------------------------------------------------ les manettes branchées
def manettes(source=APPAREILS):
    """Ce que le système présente comme manette (/dev/input/js*) : [{nom, vid, pid, ident, vraie}].
    « vraie » : l'appareil a les boutons d'une manette (A, B, X, Y). Les autres sont des claviers,
    souris ou boîtiers qui se déclarent comme manette : ce sont eux qui trompent les vieux jeux."""
    try:
        with open(source, encoding="utf-8", errors="replace") as f:
            blocs = f.read().split("\n\n")
    except OSError:
        return []
    trouvees = []
    for bloc in blocs:
        if not re.search(r"^H: Handlers=.*\bjs\d+", bloc, re.M):
            continue
        ident = re.search(r"^I: .*Vendor=([0-9a-fA-F]{4}) Product=([0-9a-fA-F]{4})", bloc, re.M)
        nom = re.search(r'^N: Name="(.*)"', bloc, re.M)
        touches = re.search(r"^B: KEY=(.*)$", bloc, re.M)
        if not ident:
            continue
        bits = 0
        for mot in (touches.group(1).split() if touches else []):       # mots de 64 bits, le plus fort d'abord
            bits = (bits << 64) | int(mot, 16)
        vid, pid = ident.group(1).lower(), ident.group(2).lower()
        if vid == "28de" and pid == "11ff":         # manette virtuelle de Steam : ce n'est pas un appareil branché
            continue
        trouvees.append({"nom": nom.group(1).strip() if nom else "Manette", "vid": vid, "pid": pid,
                         "ident": f"0x{vid}/0x{pid}", "vraie": bool(bits >> 0x130 & 1)})
    uniques = {m["ident"]: m for m in reversed(trouvees)}
    return sorted(uniques.values(), key=lambda m: (not m["vraie"], m["nom"].lower()))


def variables(ident):
    """Les variables d'environnement qui forcent cette manette (« 0x3537/0x1033 ») pour un jeu."""
    return dict(FIXES, **{CLE: ident}) if re.fullmatch(r"0x[0-9a-f]{4}/0x[0-9a-f]{4}", ident or "") else {}


# ------------------------------------------------------------------ options de lancement (Steam)
def options_avec(options, env):
    """Ajoute nos variables à des options de lancement de Steam, sans toucher au reste."""
    reste = options_sans(options)
    devant = " ".join(f"{k}={v}" for k, v in env.items())
    if "%command%" in reste:
        return f"{devant} {reste}"
    return f"{devant} %command%" + (f" {reste}" if reste else "")


def options_sans(options):
    """Retire nos variables, et le « %command% » qui ne sert plus à rien en tête."""
    reste = " ".join(_OPTION.sub(" ", options or "").split())
    if reste == "%command%" or reste.startswith("%command% "):      # « %command% -x » et « -x » : la même chose pour Steam
        reste = reste[len("%command%"):].strip()
    return reste


def forcee_dans(options):
    """L'identifiant de la manette forcée par ces options, ou ''."""
    m = re.search(r"(?:^|\s)%s=(\S+)" % CLE, options or "")
    return m.group(1) if m else ""


# ---- le fichier de Steam (userdata/<compte>/config/localconfig.vdf) est modifié sur place, au plus près
_JETON = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')
_CHEMIN = ["userlocalconfigstore", "software", "valve", "steam", "apps"]


def _bloc(texte, chemin, debut=0, fin=None):
    """Les positions (après « { », avant « } ») du groupe atteint par ce chemin de clés, ou None."""
    fin = len(texte) if fin is None else fin
    if not chemin:
        return debut, fin
    niveau, cle, ouverture, bon = 0, None, None, False
    for m in _JETON.finditer(texte, debut, fin):
        if m.group(2) == "{":
            niveau += 1
            if niveau == 1:
                bon, ouverture = (cle or "").lower() == chemin[0], m.end()
            cle = None
        elif m.group(2) == "}":
            niveau -= 1
            if niveau == 0 and bon:
                return _bloc(texte, chemin[1:], ouverture, m.start())
            if niveau < 0:
                return None
            cle = None
        elif niveau == 0:
            cle = None if cle is not None else m.group(1)       # une valeur simple suit sa clé : on repart à vide
    return None


def _valeur(texte, debut, fin, nom):
    """La position (début, fin, texte) de la valeur de cette clé, directement dans le groupe ; None sinon."""
    niveau, cle = 0, None
    for m in _JETON.finditer(texte, debut, fin):
        if m.group(2) == "{":
            niveau += 1
            cle = None
        elif m.group(2) == "}":
            niveau -= 1
            cle = None
        elif niveau == 0:
            if cle is None:
                cle = m.group(1)
            else:
                if cle.lower() == nom.lower():
                    return m.start(1), m.end(1), re.sub(r"\\(.)", r"\1", m.group(1))
                cle = None
    return None


def _echappe(valeur):
    return valeur.replace("\\", "\\\\").replace('"', '\\"')


def lire_options(texte, appid):
    """Les options de lancement de ce jeu dans le texte de localconfig.vdf ('' s'il n'en a pas)."""
    jeu = _bloc(texte, _CHEMIN + [str(appid)])
    trouve = _valeur(texte, jeu[0], jeu[1], "LaunchOptions") if jeu else None
    return trouve[2] if trouve else ""


def ecrire_options(texte, appid, options):
    """Le texte de localconfig.vdf avec ces options de lancement pour ce jeu. Rien d'autre ne bouge.
    Rend None si le fichier n'a pas la forme attendue (on ne l'écrit alors pas)."""
    apps = _bloc(texte, _CHEMIN)
    if not apps:
        return None
    jeu = _bloc(texte, [str(appid)], apps[0], apps[1])
    if jeu:
        trouve = _valeur(texte, jeu[0], jeu[1], "LaunchOptions")
        if trouve:
            return texte[:trouve[0]] + _echappe(options) + texte[trouve[1]:]
        ligne = '\n\t\t\t\t\t\t"LaunchOptions"\t\t"%s"' % _echappe(options)
        return texte[:jeu[0]] + ligne + texte[jeu[0]:]
    groupe = '\n\t\t\t\t\t"%s"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LaunchOptions"\t\t"%s"\n\t\t\t\t\t}' % (appid, _echappe(options))
    return texte[:apps[0]] + groupe + texte[apps[0]:]


def steam_config(racine):
    """Le fichier de réglages du compte Steam utilisé en dernier sur ce PC, ou ''."""
    fichiers = glob.glob(os.path.join(racine, "userdata", "*", "config", "localconfig.vdf"))
    return max(fichiers, key=os.path.getmtime) if fichiers else ""


def steam_ouvert():
    """Vrai si Steam tourne : il réécrit ses réglages en se fermant, on ne peut pas les modifier pendant."""
    try:
        return subprocess.run(["pgrep", "-x", "steam"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def steam_fermer(commande, attente=40):
    """Demande à Steam de se fermer et attend qu'il l'ait fait. Rend True quand il est fermé."""
    try:
        subprocess.Popen(commande + ["-shutdown"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    for _ in range(attente * 2):
        time.sleep(0.5)
        if not steam_ouvert():
            time.sleep(1.5)         # le temps qu'il finisse d'écrire ses réglages
            return True
    return False


def steam_regler(racine, appid, ident):
    """Force (ident) ou ne force plus ('') la manette pour ce jeu Steam. Steam doit être fermé.
    Rend '' si c'est fait, sinon la raison."""
    fichier = steam_config(racine)
    if not fichier:
        return "Steam n'a pas encore de compte connecté sur ce PC."
    try:
        with open(fichier, encoding="utf-8", errors="surrogateescape", newline="") as f:
            texte = f.read()
    except OSError:
        return "Les réglages de Steam n'ont pas pu être lus."
    avant = lire_options(texte, appid)
    apres = options_avec(avant, variables(ident)) if ident else options_sans(avant)
    if apres == avant:
        return ""
    nouveau = ecrire_options(texte, appid, apres)
    if nouveau is None or lire_options(nouveau, appid) != apres:
        return "Les réglages de Steam n'ont pas la forme attendue : rien n'a été modifié."
    try:
        if not os.path.exists(fichier + ".aetheros"):
            shutil.copy2(fichier, fichier + ".aetheros")        # l'état d'avant notre première modification
        with open(fichier + ".part", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(nouveau)
        os.replace(fichier + ".part", fichier)
    except OSError:
        return "Les réglages de Steam n'ont pas pu être écrits."
    return ""


def steam_forcees(racine):
    """{identifiant du jeu: manette forcée} pour les jeux Steam qui ont le réglage."""
    fichier = steam_config(racine)
    if not fichier:
        return {}
    try:
        with open(fichier, encoding="utf-8", errors="surrogateescape", newline="") as f:
            texte = f.read()
    except OSError:
        return {}
    if CLE not in texte:
        return {}
    apps = _bloc(texte, _CHEMIN)
    forcees = {}
    for m in re.finditer(r'"(\d+)"\s*\{', texte[apps[0]:apps[1]] if apps else ""):
        ident = forcee_dans(lire_options(texte, m.group(1)))
        if ident:
            forcees[m.group(1)] = ident
    return forcees


# ------------------------------------------------------------------ Heroic (GamesConfig/<jeu>.json)
def heroic_fichier(racine, app):
    return os.path.join(racine, "GamesConfig", f"{app}.json")


def heroic_forcee(racine, app):
    try:
        with open(heroic_fichier(racine, app), encoding="utf-8") as f:
            reglages = json.load(f).get(app) or {}
    except (OSError, ValueError, AttributeError):
        return ""
    return next((str(v.get("value", "")) for v in reglages.get("enviromentOptions") or []
                 if isinstance(v, dict) and v.get("key") == CLE), "")


def heroic_regler(racine, app, ident):
    """Rend '' si c'est fait, sinon la raison."""
    fichier = heroic_fichier(racine, app)
    try:
        with open(fichier, encoding="utf-8") as f:
            tout = json.load(f)
        reglages = tout[app]
        assert isinstance(reglages, dict)
    except (OSError, ValueError, KeyError, AssertionError, TypeError):
        return "Heroic n'a pas encore de réglages pour ce jeu : lancez-le une fois, puis réessayez."
    gardees = [v for v in reglages.get("enviromentOptions") or [] if not (isinstance(v, dict) and v.get("key") in NOTRES)]
    reglages["enviromentOptions"] = gardees + [{"key": k, "value": v} for k, v in variables(ident).items()]
    try:
        with open(fichier + ".part", "w", encoding="utf-8") as f:
            json.dump(tout, f, indent=2)
        os.replace(fichier + ".part", fichier)
    except OSError:
        return "Les réglages de Heroic n'ont pas pu être écrits."
    return ""


# ------------------------------------------------------------------ programmes Windows (exedoctor.json du préfixe)
def prefixe_forcee(prefixe):
    try:
        with open(os.path.join(prefixe, "exedoctor.json"), encoding="utf-8") as f:
            return str(((json.load(f).get("corrections") or {}).get("env") or {}).get(CLE, ""))
    except (OSError, ValueError, AttributeError):
        return ""


def prefixe_regler(prefixe, ident):
    """Le réglage vaut pour tout ce qui tourne dans ce préfixe (un lanceur et ses jeux)."""
    recette = os.path.join(prefixe, "exedoctor.json")
    try:
        with open(recette, encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict)
    except (OSError, ValueError, AssertionError):
        data = {}
    corrections = data.get("corrections") if isinstance(data.get("corrections"), dict) else {}
    env = {k: v for k, v in (corrections.get("env") or {}).items() if k not in NOTRES}
    env.update(variables(ident))
    corrections["env"] = env
    data["corrections"] = corrections
    try:
        with open(recette + ".part", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(recette + ".part", recette)
    except OSError:
        return "Les réglages de ce programme n'ont pas pu être écrits."
    return ""
