"""Ajoute au clic droit du bureau deux entrées qui ouvrent les Paramètres d'AetherOS.

Le menu du bureau de Plasma propose « Bureau et fond d'écran » et « Configuration d'affichage »,
qui ouvrent des fenêtres de KDE. AetherOS les masque (voir etc/skel) et les remplace ici par
« Personnaliser » et « Affichage », déclarées comme actions du bureau lui-même.

Le fichier modifié appartient à Plasma : si ses repères changent, le script s'arrête avec une
erreur plutôt que de produire une image où les entrées manquent sans prévenir.

    python3 menu_bureau.py [chemin de FolderViewLayer.qml]
"""
import sys

PATH = (sys.argv[1] if len(sys.argv) > 1 else
        "/usr/share/plasma/plasmoids/org.kde.desktopcontainment/contents/ui/FolderViewLayer.qml")

IMPORT_ANCHOR = "import org.kde.plasma.core as PlasmaCore\n"
IMPORT = "import org.kde.plasma.plasma5support as AetherSupport\n"

BLOCK_ANCHOR = "    PlasmaCore.Action {\n        id: actionSeparator\n"
BLOCK = '''    // AetherOS : entrées du bureau vers les Paramètres
    AetherSupport.DataSource {
        id: aetherLanceur
        engine: "executable"
        connectedSources: []
        onNewData: source => disconnectSource(source)
    }
    PlasmaCore.Action {
        id: aetherPersonnaliser
        text: "Personnaliser"
        icon.name: "preferences-desktop-wallpaper"
        onTriggered: aetherLanceur.connectSource("aetheros-parametres apparence")
    }
    PlasmaCore.Action {
        id: aetherAffichage
        text: "Affichage"
        icon.name: "preferences-desktop-display"
        onTriggered: aetherLanceur.connectSource("aetheros-parametres affichage")
    }
'''

PUSH_ANCHOR = "        Plasmoid.contextualActions.push(actionSeparator);\n"
PUSH = '''        if (Plasmoid.isContainment) {
            Plasmoid.contextualActions.push(aetherPersonnaliser);
            Plasmoid.contextualActions.push(aetherAffichage);
        }
'''

with open(PATH, encoding="utf-8") as f:
    text = f.read()

if "aetherPersonnaliser" in text:
    print("menu du bureau : déjà en place")
    sys.exit(0)

for anchor in (IMPORT_ANCHOR, BLOCK_ANCHOR, PUSH_ANCHOR):
    if text.count(anchor) != 1:
        sys.exit(f"menu du bureau : repère introuvable ou ambigu dans {PATH} : {anchor.strip()!r}")

text = text.replace(IMPORT_ANCHOR, IMPORT_ANCHOR + IMPORT)
text = text.replace(BLOCK_ANCHOR, BLOCK + BLOCK_ANCHOR)
text = text.replace(PUSH_ANCHOR, PUSH_ANCHOR + PUSH)

with open(PATH, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)
print("menu du bureau : entrées Personnaliser et Affichage ajoutées")
