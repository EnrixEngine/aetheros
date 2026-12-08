"""« Ouvrir avec » : quelles applications savent ouvrir un fichier, laquelle le fait d'office, et le changer.

La règle est celle de tous les bureaux libres : chaque application dit dans son lanceur (.desktop) les
types de contenu qu'elle sait ouvrir, et ~/.config/mimeapps.list dit laquelle est choisie pour un type.
La lecture et l'écriture de ce fichier sont celles de la page « Applications par défaut » des Paramètres
(parametres/defauts.py), pour qu'il n'y ait qu'une seule façon de faire.

Sans Qt.
"""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
for dossier in (os.path.join(ICI, "../parametres"), "/usr/share/aetheros/parametres"):
    if os.path.isfile(os.path.join(dossier, "defauts.py")):
        if os.path.normpath(dossier) not in sys.path:
            sys.path.insert(0, os.path.normpath(dossier))
        break
import defauts  # noqa: E402

VAGUE = "application/octet-stream"      # « des données » : presque tout en hérite, ce n'est pas un savoir-faire


def chemins():
    """{identifiant.desktop: chemin du fichier} ; le lanceur de l'utilisateur passe devant celui du système."""
    trouves = {}
    for dossier in defauts.dossiers_applications():
        try:
            noms = os.listdir(dossier)
        except OSError:
            continue
        for nom in noms:
            if nom.endswith(".desktop"):
                trouves.setdefault(nom, os.path.join(dossier, nom))
    return trouves


def icone(chemin):
    """Le nom (ou le chemin) de l'icône que le lanceur déclare, ou ''."""
    dedans = False
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith("["):
                    if dedans:
                        break
                    dedans = ligne == "[Desktop Entry]"
                elif dedans and ligne.startswith("Icon") and ligne.partition("=")[0].strip() == "Icon":
                    return ligne.partition("=")[2].strip()
    except OSError:
        pass
    return ""


def applications(types):
    """Les applications qui savent ouvrir un contenu, la plus précise d'abord.

    types : le type du fichier puis ceux dont il hérite (« text/x-python », « text/plain »…).
    Rend [{"id", "nom", "icone", "defaut"}] ; « defaut » marque celle qui est réglée pour ce type, s'il y en a une.
    """
    types = [t for i, t in enumerate(types) if t and (t != VAGUE or i == 0)]
    connus = defauts.lanceurs()
    ou = chemins()
    reglee = ""
    for t in types:
        reglee = defauts._defaut(t, connus)
        if reglee:
            break
    capables = []
    for ident, fiche in connus.items():
        rang = next((i for i, t in enumerate(types) if t in fiche["types"]), None)
        if rang is None or (fiche["cachee"] and ident != reglee):
            continue
        capables.append((ident != reglee, rang, fiche["nom"].lower(), ident))
    if reglee and reglee in connus and all(c[3] != reglee for c in capables):
        capables.append((False, 0, connus[reglee]["nom"].lower(), reglee))      # réglée à la main, sans le déclarer
    return [{"id": ident, "nom": connus[ident]["nom"], "icone": icone(ou.get(ident, "")), "defaut": ident == reglee}
            for _, _, _, ident in sorted(capables)]


def regler(type_mime, lanceur):
    """Fait de ce lanceur l'application qui ouvre ce type de fichier. Rend False si rien n'a été écrit."""
    if not type_mime or lanceur not in defauts.lanceurs():
        return False
    return defauts.ecrire([type_mime], lanceur)


def commande(lanceur, fichiers):
    """La commande qui ouvre ces fichiers avec cette application, ou None si le lanceur n'existe plus.

    « gio launch » lit lui-même la ligne Exec du lanceur (ses %f, %U, ses guillemets) : rien de ce qui
    vient d'un nom de fichier ne passe par un interpréteur de commandes.
    """
    chemin = chemins().get(lanceur)
    if not chemin or not fichiers:
        return None
    return ["gio", "launch", chemin] + list(fichiers)
