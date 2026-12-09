"""Ce que les applis AetherOS partagent côté Python (le QML commun est dans le dossier AetherOS)."""
import os
import pwd
import re

HOME = os.path.expanduser("~")
WALLPAPERS = "/usr/share/wallpapers"
IMAGES = (".jpg", ".jpeg", ".png", ".webp", ".svg")
# Sur plusieurs écrans, le fond d'AetherOS est une seule photo découpée écran par écran (aetheros-fonds).
FONDS = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share"), "aetheros/fonds")
OUTIL_FONDS = "/usr/libexec/aetheros-fonds"


def current_wallpaper():
    """Le fond d'écran du bureau Plasma : un fichier image ou un dossier de fond d'écran, ou ''."""
    try:
        with open(os.path.join(HOME, ".config/plasma-org.kde.plasma.desktop-appletsrc"), encoding="utf-8",
                  errors="replace") as f:
            for line in f:
                if line.startswith("Image="):
                    chemin = line[6:].strip().replace("file://", "").rstrip("/")
                    if os.path.dirname(chemin) == FONDS:    # un de nos recadrages : c'est le fond d'AetherOS
                        clair = os.path.basename(chemin).startswith("clair-")
                        return os.path.join(WALLPAPERS, "AetherOS-clair" if clair else "AetherOS")
                    return chemin
    except OSError:
        pass
    return ""


def _image_de(chemin, sombre):
    """Le fichier image d'un fond d'écran (un fichier, ou un dossier de fond d'écran de Plasma), ou ''."""
    if not chemin:
        return ""
    if os.path.isfile(chemin):
        return chemin
    for sous in (("contents", "images_dark"), ("contents", "images")) if sombre else (("contents", "images"),):
        dossier = os.path.join(chemin, *sous)
        try:
            images = [os.path.join(dossier, f) for f in os.listdir(dossier) if f.lower().endswith(IMAGES)]
        except OSError:
            continue
        if images:
            return min(images, key=os.path.getsize)
    return ""


def fond_du_theme(sombre=True):
    """Le fichier image du fond d'écran d'AetherOS pour le thème sombre ou clair, ou ''."""
    return _image_de(os.path.join(WALLPAPERS, "AetherOS" if sombre else "AetherOS-clair"), sombre)


def fond_image(sombre=True):
    """Le fichier image du fond d'écran actuel (flouté derrière les panneaux en verre), ou ''."""
    return _image_de(current_wallpaper(), sombre) or fond_du_theme(sombre)


def utilisateur():
    """Nom affiché, prénom et initiales du compte qui a ouvert la session."""
    try:
        fiche = pwd.getpwuid(os.getuid())
        nom = fiche.pw_gecos.split(",")[0].strip() or fiche.pw_name
    except KeyError:
        nom = os.environ.get("USER", "")
    mots = [m for m in re.split(r"[\s._-]+", nom) if m]
    initiales = "".join(m[0] for m in mots[:2]).upper() or "?"
    return {"nom": nom, "prenom": mots[0] if mots else nom, "initiales": initiales}


def rendu_logiciel():
    """Vrai quand l'affichage est calculé par le processeur (machine virtuelle sans accélération,
    démarrage en mode graphique sans échec) : chaque image animée y coûte plusieurs cœurs.
    À appeler une fois l'application Qt créée."""
    if os.environ.get("AETHEROS_CALME"):
        return os.environ["AETHEROS_CALME"] != "0"
    try:
        from PySide6.QtGui import QOffscreenSurface, QOpenGLContext
        contexte = QOpenGLContext()
        if not contexte.create():
            return True
        surface = QOffscreenSurface()
        surface.setFormat(contexte.format())
        surface.create()
        if not contexte.makeCurrent(surface):
            return True
        moteur = str(contexte.functions().glGetString(0x1F01) or "").lower()      # GL_RENDERER
        contexte.doneCurrent()
        return any(m in moteur for m in ("llvmpipe", "softpipe", "swrast", "software"))
    except Exception:
        return False


def allure_animations():
    """Le réglage « Vitesse des animations » du bureau (kdeglobals, AnimationDurationFactor) : 1 d'origine,
    0 quand l'utilisateur ne veut aucune animation. Borné à 1,25 pour que la plus longue de nos
    animations reste sous 0,4 s. AETHEROS_ALLURE le remplace (essais)."""
    valeur = os.environ.get("AETHEROS_ALLURE", "")
    if not valeur:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
        groupe = ""
        try:
            with open(os.path.join(base, "kdeglobals"), encoding="utf-8", errors="replace") as f:
                for ligne in f:
                    ligne = ligne.strip()
                    if ligne.startswith("["):
                        groupe = ligne
                    elif groupe == "[KDE]" and ligne.startswith("AnimationDurationFactor="):
                        valeur = ligne.split("=", 1)[1]
        except OSError:
            pass
    try:
        return max(0.0, min(1.25, float(valeur)))
    except ValueError:
        return 1.0


def regler_moteur(engine):
    """Renseigne le thème commun : Theme.calme (pas d'animation d'ambiance en rendu logiciel) et
    Theme.allure (vitesse des animations voulue par l'utilisateur)."""
    engine.rootContext().setContextProperty("aetherosCalme", rendu_logiciel())
    engine.rootContext().setContextProperty("aetherosAllure", allure_animations())
