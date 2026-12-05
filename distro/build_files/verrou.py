#!/usr/bin/env python3
"""Pose la carte de déverrouillage AetherOS sur l'écran de verrouillage de Plasma.

L'écran de verrouillage vient du paquet « shell » de Plasma (contents/lockscreen). On y remplace
seulement MainBlock.qml (le champ du mot de passe) par le nôtre, on ajoute le réglage « code à
chiffres » et on laisse « Bienvenue » s'afficher un instant avant de rendre la session.
LockScreenUi.qml, qui dialogue avec le système, reste celui de KDE.

Rien n'est posé si l'écran de KDE a changé de forme (autre version de Plasma) : mieux vaut l'écran
d'origine qu'un écran cassé. Le script le dit et s'arrête sans erreur.

    verrou.py [dossier lockscreen de Plasma] [dossier de nos fichiers]
"""
import os
import re
import shutil
import sys

PLASMA = "/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen"
NOTRES = "/usr/share/aetheros/verrou"
# ce que LockScreenUi.qml demande à MainBlock, et que le nôtre fournit
FOURNI = {"enabled", "mainPasswordBox", "passwordInputVisible", "showPassword", "userList",
          "lockScreenUiVisible", "showUserList", "userListModel", "authenticationTypeItem",
          "notificationMessage", "actionItems", "onPasswordResult"}
REGLAGE = """    <entry name="codeChiffres" type="Int">
      <label>AetherOS : longueur du code à chiffres (0 : mot de passe classique).</label>
      <default>0</default>
    </entry>
"""
MINUTERIE = """    // AetherOS : « Bienvenue » reste un instant à l'écran avant de rendre la session
    Timer {
        id: aetherosSortie
        interval: 420
        onTriggered: Qt.quit()
    }

"""


def bloc(texte, debut):
    """Le texte d'un bloc { … } qui commence à la première accolade après `debut`."""
    i = texte.index("{", debut)
    niveau, j = 0, i
    while j < len(texte):
        niveau += {"{": 1, "}": -1}.get(texte[j], 0)
        if niveau == 0:
            return i, j + 1
        j += 1
    raise ValueError("accolades")


def demandes(ui):
    """Ce que LockScreenUi.qml utilise de MainBlock : mainBlock.x et les propriétés qu'il lui donne."""
    noms = set(re.findall(r"\bmainBlock\.([A-Za-z_]\w*)", ui))
    m = re.search(r"initialItem:\s*MainBlock\s*", ui)
    if not m:
        raise ValueError("MainBlock n'est plus la page de départ")
    a, b = bloc(ui, m.end() - 1)
    corps, niveau = ui[a + 1:b - 1], 0
    for ligne in corps.split("\n"):
        if niveau == 0:
            p = re.match(r"\s*([A-Za-z_]\w*)\s*:", ligne)
            if p and p.group(1) != "id":
                noms.add(p.group(1))
        niveau += ligne.count("{") + ligne.count("[") - ligne.count("}") - ligne.count("]")
    return noms


def poser(plasma, notres):
    ui_chemin = os.path.join(plasma, "LockScreenUi.qml")
    bloc_chemin = os.path.join(plasma, "MainBlock.qml")
    for f in (ui_chemin, bloc_chemin, os.path.join(plasma, "PasswordSync.qml")):
        if not os.path.isfile(f):
            return f"{f} introuvable"
    ui = open(ui_chemin, encoding="utf-8").read()
    origine = open(bloc_chemin, encoding="utf-8").read()
    if "ChampVerrou" in origine:
        return ""                                   # déjà posée
    if "SessionManagementScreen" not in origine or "signal passwordResult(string password)" not in origine:
        return "MainBlock.qml de KDE a changé de forme"
    try:
        inconnus = demandes(ui) - FOURNI
    except ValueError as e:
        return f"LockScreenUi.qml : {e}"
    if inconnus:
        return "LockScreenUi.qml demande à MainBlock ce que le nôtre n'a pas : " + ", ".join(sorted(inconnus))
    for besoin in ("function onFailed(kind)", "function onSucceeded()", "authenticator.respond("):
        if besoin not in ui:
            return f"LockScreenUi.qml : « {besoin} » introuvable"

    # 1. notre carte à la place du champ de KDE (l'original reste à côté, pour comparer)
    shutil.copyfile(bloc_chemin, os.path.join(plasma, "MainBlock.kde.qml.orig"))
    for f in ("MainBlock.qml", "ChampVerrou.qml"):
        shutil.copyfile(os.path.join(notres, f), os.path.join(plasma, f))

    # 2. le réglage « code à chiffres » (kscreenlockerrc, [Greeter][LnF][General] codeChiffres)
    notes = []
    xml_chemin = os.path.join(plasma, "config.xml")
    xml = open(xml_chemin, encoding="utf-8").read() if os.path.isfile(xml_chemin) else ""
    if "codeChiffres" in xml:
        pass
    elif xml.count("</group>") == 1 and '<group name="General">' in xml:
        open(xml_chemin, "w", encoding="utf-8").write(xml.replace("  </group>", REGLAGE + "  </group>"))
    else:
        notes.append("config.xml inattendu : pas de code à chiffres, champ classique pour tous")

    # 3. « Bienvenue » : la sortie attend 0,4 s (seulement dans onSucceeded, le mot de passe est déjà bon)
    m = re.search(r"function onSucceeded\(\)\s*", ui)
    a, b = bloc(ui, m.end() - 1)
    succes = ui[a:b]
    ancre = "    SessionManagement {\n"
    if "aetherosSortie" in ui:
        pass
    elif succes.count("Qt.quit()") >= 1 and ui.count(ancre) == 1:
        succes = re.sub(r"Qt\.quit\(\)", "aetherosSortie.start()", succes)
        ui = ui[:a] + succes + ui[b:]
        ui = ui.replace(ancre, MINUTERIE + ancre)
        open(ui_chemin, "w", encoding="utf-8").write(ui)
    else:
        notes.append("sortie de LockScreenUi.qml inattendue : « Bienvenue » ne s'affichera pas")
    for n in notes:
        print("verrou : " + n)
    return ""


if __name__ == "__main__":
    plasma = sys.argv[1] if len(sys.argv) > 1 else PLASMA
    notres = sys.argv[2] if len(sys.argv) > 2 else NOTRES
    refus = poser(plasma, notres)
    if refus:
        print("verrou : écran de déverrouillage de KDE gardé tel quel (" + refus + ")")
    else:
        print("verrou : carte de déverrouillage AetherOS posée dans " + plasma)
