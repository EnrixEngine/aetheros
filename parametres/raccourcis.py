"""Raccourcis clavier du bureau : les lire, et en changer un.

Plasma range ses raccourcis globaux dans ~/.config/kglobalshortcutsrc et les tient par le service
org.kde.kglobalaccel. Nous lisons le fichier (c'est ce que le bureau applique) et nous demandons un
changement au service, puis nous relisons auprès de lui ce qu'il a retenu : si ce n'est pas ce qui était
demandé, le changement est dit raté.

Un raccourci se compose ici en cochant des touches (Ctrl, Alt, Maj, Windows) et en choisissant une
touche dans une liste : rien n'est « écouté » au clavier, donc rien ne peut bloquer les raccourcis du bureau.

Sans Qt : GLib du système pour parler au service.
"""
import os
import re

CTRL, ALT, MAJ, WIN = "Ctrl", "Alt", "Shift", "Meta"
MODIFICATEURS = [(CTRL, "Ctrl", 0x04000000), (ALT, "Alt", 0x08000000), (MAJ, "Maj", 0x02000000), (WIN, "Windows", 0x10000000)]
# (nom dans le fichier de Plasma, nom montré, code de la touche pour Qt)
TOUCHES = ([(chr(c), chr(c), c) for c in range(ord("A"), ord("Z") + 1)]
           + [(str(n), str(n), ord(str(n))) for n in range(10)]
           + [(f"F{n}", f"F{n}", 0x01000030 + n - 1) for n in range(1, 13)]
           + [("Print", "Impr. écran", 0x01000009), ("Space", "Espace", 0x20), ("Tab", "Tab", 0x01000001),
              ("Esc", "Échap", 0x01000000), ("Return", "Entrée", 0x01000004), ("Backspace", "Retour arrière", 0x01000003),
              ("Del", "Suppr", 0x01000007), ("Ins", "Inser", 0x01000006), ("Home", "Début", 0x01000010),
              ("End", "Fin", 0x01000011), ("PgUp", "Page préc.", 0x01000016), ("PgDown", "Page suiv.", 0x01000017),
              ("Left", "Flèche gauche", 0x01000012), ("Right", "Flèche droite", 0x01000014),
              ("Up", "Flèche haut", 0x01000013), ("Down", "Flèche bas", 0x01000015), ("Pause", "Pause", 0x01000008)])
NOM_TOUCHE = {k: nom for k, nom, _ in TOUCHES}
CODE_TOUCHE = {k: code for k, _, code in TOUCHES}
TOUCHE_DU_CODE = {code: k for k, _, code in TOUCHES}
NOM_MOD = {k: nom for k, nom, _ in MODIFICATEURS}
CODE_MOD = {k: code for k, _, code in MODIFICATEURS}
MASQUE_MODS = 0x1E000000
AUTRES = {"Volume Up": "Volume +", "Volume Down": "Volume −", "Volume Mute": "Muet", "Media Play": "Lecture",
          "Media Next": "Suivant", "Media Previous": "Précédent", "Meta": "Windows", "Microphone Mute": "Micro muet",
          "Screensaver": "touche de verrouillage"}
# composants montrés, dans cet ordre ; les autres (jeux, applications tierces) ne sont pas listés
GROUPES = [("kwin", "Fenêtres et bureaux"), ("ksmserver", "Session"), ("plasmashell", "Bureau"),
           ("services", "Applications"), ("kmix", "Son"), ("org_kde_powerdevil", "Énergie")]
SERVICE, CHEMIN, INTERFACE = "org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel"


class Refus(Exception):
    """Ce qui a empêché le changement, dit pour la personne."""


def fichiers():
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return ["/etc/xdg/kglobalshortcutsrc", os.path.join(config, "kglobalshortcutsrc")]


def decoder(texte):
    """« Meta+Shift+E » → (["Meta", "Shift"], "E"). La touche peut ne pas être de notre liste."""
    morceaux = [m for m in (texte or "").strip().split("+") if m]
    if (texte or "").strip().endswith("++"):
        morceaux.append("+")
    mods = [m for m in morceaux[:-1] if m in CODE_MOD]
    return mods, (morceaux[-1] if morceaux else "")


def dire(texte):
    """« Meta+Shift+E » → « Windows + Maj + E »."""
    mods, touche = decoder(texte)
    if not touche:
        return ""
    ordre = [m for m, _, _ in MODIFICATEURS if m in mods]
    return " + ".join([NOM_MOD[m] for m in ordre] + [NOM_TOUCHE.get(touche) or AUTRES.get(touche) or touche])


def code(mods, touche):
    """Le nombre que Qt donne à cette combinaison ; Refus si elle ne se compose pas ici."""
    if touche not in CODE_TOUCHE:
        raise Refus("Cette touche n'est pas dans la liste.")
    mods = [m for m in mods if m in CODE_MOD]
    seule_permise = touche.startswith("F") and touche[1:].isdigit() or touche in ("Print", "Pause")
    if not mods and not seule_permise:
        raise Refus("Ajoutez au moins Ctrl, Alt ou Windows : une touche seule ne pourrait plus servir à écrire.")
    if mods == [MAJ] and not seule_permise:
        raise Refus("Maj seule ne suffit pas : ajoutez Ctrl, Alt ou Windows.")
    return CODE_TOUCHE[touche] + sum(CODE_MOD[m] for m in set(mods))


def ecrire(mods, touche):
    """La combinaison comme Plasma l'écrit : « Meta+Shift+E »."""
    return "+".join([m for m, _, _ in MODIFICATEURS if m in mods] + [touche])


def du_code(nombre):
    """L'inverse de code() : « Meta+E », ou '' si la touche n'est pas de notre liste."""
    touche = TOUCHE_DU_CODE.get(nombre & ~MASQUE_MODS)
    if not touche:
        return ""
    return ecrire([m for m, _, c in MODIFICATEURS if nombre & c], touche)


def _valeurs(valeur):
    """Découpe « actuel,défaut,nom » (les virgules d'une touche sont écrites « \\, »)."""
    return [m.replace("\\,", ",") for m in re.split(r"(?<!\\),", valeur)]


def _alternatives(champ):
    return [a for a in champ.replace("\\t", "\t").split("\t") if a and a != "none"]


def _noms_des_lanceurs(dossiers):
    """Pour la rubrique « Applications » : {fichier.desktop: (nom, {action: nom})}."""
    noms = {}
    for dossier in dossiers:
        try:
            liste = sorted(os.listdir(dossier))
        except OSError:
            continue
        for fichier in liste:
            if not fichier.endswith(".desktop") or fichier in noms:
                continue
            nom, actions, section = "", {}, ""
            try:
                with open(os.path.join(dossier, fichier), encoding="utf-8", errors="replace") as f:
                    for ligne in f:
                        ligne = ligne.strip()
                        if ligne.startswith("["):
                            section = ligne.strip("[]")
                        elif ligne.startswith("Name[fr]=") or (ligne.startswith("Name=") and not (
                                nom if section == "Desktop Entry" else actions.get(section))):
                            valeur = ligne.split("=", 1)[1]
                            if section == "Desktop Entry":
                                nom = valeur
                            elif section.startswith("Desktop Action "):
                                actions[section] = valeur
            except OSError:
                continue
            noms[fichier] = (nom or fichier[:-8], {s[len("Desktop Action "):]: n for s, n in actions.items()})
    return noms


def lire(chemins=None, dossiers_lanceurs=None):
    """Tous les raccourcis connus : [{id, groupe, nom, actuel: [..], defaut: [..]}], système puis utilisateur."""
    connus = {}
    for chemin in chemins or fichiers():
        try:
            with open(chemin, encoding="utf-8", errors="replace") as f:
                lignes = f.read().splitlines()
        except OSError:
            continue
        groupe = ""
        for ligne in lignes:
            net = ligne.strip()
            if net.startswith("[") and net.endswith("]"):
                groupe = net
                continue
            if not groupe or "=" not in net or net.startswith("#"):
                continue
            cle, _, valeur = net.partition("=")
            if cle.startswith("_k_"):
                continue
            parties = groupe[1:-1].split("][")
            if parties[0] == "services" and len(parties) == 2:
                composant, genre = parties[1], "services"
                champs = [valeur, "", ""]
            elif len(parties) == 1:
                composant, genre = parties[0], parties[0]
                champs = (_valeurs(valeur) + ["", ""])[:3]
            else:
                continue
            connus[(composant, cle)] = {"composant": composant, "action": cle, "genre": genre,
                                        "actuel": _alternatives(champs[0]), "defaut": _alternatives(champs[1]),
                                        "nom": champs[2]}
    if dossiers_lanceurs is None:
        import defauts
        dossiers_lanceurs = defauts.dossiers_applications() + ["/usr/share/kglobalaccel"]
    lanceurs = _noms_des_lanceurs(dossiers_lanceurs)
    rendu = []
    for (composant, action), r in connus.items():
        if r["genre"] == "services":
            nom, actions = lanceurs.get(composant, (composant.rsplit(".desktop", 1)[0], {}))
            r["nom"] = nom if action == "_launch" else f"{nom} : {actions.get(action, action)}"
        r["id"] = composant + "|" + action
        rendu.append(r)
    return rendu


def montrer(tous):
    """Ce que la page affiche : les raccourcis des composants du bureau qui ont une touche, rangés."""
    ordre = {g: i for i, (g, _) in enumerate(GROUPES)}
    titres = dict(GROUPES)
    lignes = []
    for r in tous:
        if r["genre"] not in ordre or not r["nom"] or not (r["actuel"] or r["defaut"]):
            continue
        mods, touche = decoder(r["actuel"][0]) if r["actuel"] else ([], "")
        lignes.append({"id": r["id"], "groupe": titres[r["genre"]], "rang": ordre[r["genre"]], "nom": r["nom"],
                       "touches": " ou ".join(dire(a) for a in r["actuel"]) or "Aucun",
                       "mods": mods, "touche": touche if touche in CODE_TOUCHE else "",
                       "aDefaut": bool(r["defaut"]) or r["genre"] == "services",
                       "parDefaut": bool(r["defaut"]) and r["actuel"] == r["defaut"]})
    lignes.sort(key=lambda l: (l["rang"], l["nom"].lower()))
    return lignes


def pris_par(tous, combinaison, sauf):
    """Le nom de l'action qui a déjà cette combinaison, ou ''."""
    for r in tous:
        if r["id"] != sauf and combinaison in r["actuel"]:
            return r["nom"] or r["action"]
    return ""


# ------------------------------------------------------------------ le service de Plasma
def _bus():
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        return Gio, GLib, Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except Exception:
        raise Refus("Les raccourcis ne peuvent pas être changés sur ce système.") from None


def _appel(methode, parametres, retour):
    Gio, GLib, bus = _bus()
    try:
        return bus.call_sync(SERVICE, CHEMIN, INTERFACE, methode, parametres, GLib.VariantType(retour),
                             Gio.DBusCallFlags.NONE, 5000, None).unpack()
    except GLib.Error:
        raise Refus("Le bureau n'a pas accepté ce changement.") from None


def _action(tous, ident):
    r = next((x for x in tous if x["id"] == ident), None)
    if not r:
        raise Refus("Ce raccourci n'existe plus.")
    return r, [r["composant"], r["action"], r["composant"], r["nom"] or r["action"]]


def _poser(identite, codes):
    """Donne ces combinaisons à l'action, puis vérifie auprès du service que c'est retenu."""
    _, GLib, _ = _bus()
    suites = [([c, 0, 0, 0],) for c in codes]
    _appel("setForeignShortcutKeys", GLib.Variant("(asa(ai))", (identite, suites)), "()")
    retenu = [s[0][0] for s in _appel("shortcutKeys", GLib.Variant("(as)", (identite,)), "(a(ai))")[0] if s[0] and s[0][0]]
    if retenu != list(codes):
        raise Refus("Le bureau n'a pas retenu ce raccourci.")
    return retenu


def regler(tous, ident, mods, touche):
    """Donne la combinaison à l'action. Rend le texte « Meta+E » retenu."""
    r, identite = _action(tous, ident)
    nombre = code(mods, touche)
    combinaison = ecrire(mods, touche)
    autre = pris_par(tous, combinaison, ident)
    if autre:
        raise Refus(f"{dire(combinaison)} sert déjà à « {autre} ». Changez d'abord celui-là, ou choisissez une autre combinaison.")
    _poser(identite, [nombre])
    return combinaison


def retirer(tous, ident):
    _, identite = _action(tous, ident)
    _poser(identite, [])


def remettre(tous, ident):
    """Revient aux touches d'origine de l'action, sauf celles qu'une autre action a prises depuis."""
    r, identite = _action(tous, ident)
    _, GLib, _ = _bus()
    origine = [s[0][0] for s in _appel("defaultShortcutKeys", GLib.Variant("(as)", (identite,)), "(a(ai))")[0] if s[0] and s[0][0]]
    libres = [c for c in origine if not (du_code(c) and pris_par(tous, du_code(c), ident))]
    if origine and not libres:
        raise Refus(f"La touche d'origine sert maintenant à « {pris_par(tous, du_code(origine[0]), ident)} ».")
    _poser(identite, libres)
