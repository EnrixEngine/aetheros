#!/usr/bin/python3
"""Installateur d'AetherOS (Qt Quick), lancé à l'arrivée sur le bureau de la clé USB.

Il pose les questions dans l'ordre d'un débutant (langue, reprise de Windows, disque, compte),
écrit le fichier d'installation automatique (kickstart) correspondant, puis laisse Anaconda faire
le travail sans rien afficher d'autre que sa propre fenêtre et une barre de progression.

Le fichier d'installation inclut les sections communes (commun.ks) : image AetherOS à télécharger,
langue et clavier reportés, choix de migration déposés, journaux gardés, Secure Boot.

Ce qui demande les droits d'administrateur (lire le rapport laissé par Windows, lancer Anaconda,
redémarrer) passe par aetheros-installateur-racine, autorisé sans mot de passe pour liveuser.

L'installateur avancé (Anaconda, interface web) reste accessible par « Options avancées ».

    aetheros-installateur              l'installateur
    aetheros-installateur --essai      interface seule : rien n'est installé (« installation » simulée)
"""
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _commun():
    """Le dossier du système de design partagé (dépôt ou système installé)."""
    for relatif in ("../commun", "../../../../commun"):
        dossier = os.path.normpath(os.path.join(HERE, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
sys.path.insert(0, COMMUN)
from aetheros_commun import fond_du_theme, regler_moteur  # noqa: E402

RACINE = "/usr/libexec/aetheros-installateur-racine"
TRAVAIL = "/tmp/aetheros-installateur"           # dossier de liveuser : choix, kickstart, journal
# Nom distinct du dossier de travail : Qt crée ce socket dans /tmp, au même endroit
SOCKET = "aetheros-installateur-instance"
THEMES = ("sombre", "clair")
# Le thème choisi est noté ici dans le dossier personnel ; /usr/libexec/aetheros-theme-installation l'applique
# à la première ouverture de session (le thème sombre est celui d'origine : rien à noter).
MARQUE_THEME = ".config/aetheros/theme-installation"
GO = 1024 ** 3
MINIMUM = 30 * GO                                  # place nécessaire pour AetherOS et ses mises à jour
CONSEILLE = 60 * GO
TYPE_EFI = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
TYPE_MSR = "e3c9e316-0b5c-4db8-817d-f92df00215ae"
RESERVES = {"root", "bin", "daemon", "adm", "lp", "sync", "shutdown", "halt", "mail", "operator", "games",
            "ftp", "nobody", "liveuser", "admin", "wheel", "users", "systemd", "dbus", "polkitd", "sddm"}

# code, nom affiché, clavier conseillé, fuseau conseillé
LANGUES = [
    ("fr_FR", "Français (France)", "fr", "Europe/Paris"),
    ("fr_BE", "Français (Belgique)", "be", "Europe/Brussels"),
    ("fr_CH", "Français (Suisse)", "ch:fr", "Europe/Zurich"),
    ("fr_CA", "Français (Canada)", "ca", "America/Toronto"),
    ("fr_LU", "Français (Luxembourg)", "fr", "Europe/Luxembourg"),
    ("en_US", "English (United States)", "us", "America/New_York"),
    ("en_GB", "English (United Kingdom)", "gb", "Europe/London"),
    ("de_DE", "Deutsch", "de", "Europe/Berlin"),
    ("es_ES", "Español", "es", "Europe/Madrid"),
    ("it_IT", "Italiano", "it", "Europe/Rome"),
    ("pt_PT", "Português (Portugal)", "pt", "Europe/Lisbon"),
    ("pt_BR", "Português (Brasil)", "br", "America/Sao_Paulo"),
    ("nl_NL", "Nederlands", "us", "Europe/Amsterdam"),
]
# code (disposition[:variante]), nom affiché, clavier de la console texte
CLAVIERS = [
    ("fr", "Français (AZERTY)", "fr"),
    ("fr:bepo", "Français (BÉPO)", "fr-bepo"),
    ("fr:mac", "Français (Mac)", "fr-mac"),
    ("be", "Belge (AZERTY)", "be-latin1"),
    ("ch:fr", "Suisse romand (QWERTZ)", "fr_CH"),
    ("ca", "Canadien français", "cf"),
    ("us", "Anglais américain (QWERTY)", "us"),
    ("us:intl", "Anglais américain international", "us-acentos"),
    ("gb", "Anglais britannique", "uk"),
    ("de", "Allemand (QWERTZ)", "de"),
    ("es", "Espagnol", "es"),
    ("it", "Italien", "it"),
    ("pt", "Portugais", "pt-latin1"),
    ("br", "Brésilien (ABNT2)", "br-abnt2"),
]


def sh(cmd, timeout=30, entree=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=entree,
                           stdin=None if entree is not None else subprocess.DEVNULL)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.SubprocessError) as err:
        return 1, "", str(err)


def appliquer_clavier(code):
    """Donne à la session live la disposition choisie : ce qu'on tape est ce qu'aura le système installé.

    Le bureau suit la disposition du système (localed) : c'est elle qu'on change, par l'outil
    administrateur. Le réglage de KDE (kxkbrc) reçoit la même valeur, pour que les deux s'accordent."""
    disposition, _, variante = code.partition(":")
    for cle, valeur in (("Use", "true"), ("LayoutList", disposition), ("VariantList", variante)):
        sh(["kwriteconfig6", "--notify", "--file", "kxkbrc", "--group", "Layout", "--key", cle, valeur], 5)
    sh(racine("clavier", disposition, variante), 15)


# La dernière question d'Anaconda (« Press ENTER to quit », traduite selon la langue choisie)
INVITE = re.compile(r"\b(enter|entr[ée]e|eingabetaste|invio|intro|enter-toets)\b", re.IGNORECASE)


def suivre(cmd, journal, sur_ligne, patience=8):
    """Lance cmd, écrit sa sortie dans journal, appelle sur_ligne(ligne) ; rend son code de retour.

    Anaconda finit sur une question sans retour à la ligne (« Appuyez sur ENTRÉE pour quitter : ») :
    la sortie est donc lue par morceaux, et une ligne restée ouverte qui demande ENTRÉE, ou qui
    attend derrière un « : » depuis `patience` secondes, reçoit sa réponse."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE,
                         bufsize=0, env=dict(os.environ, LANG="C.UTF-8", LC_ALL="C.UTF-8"))
    sortie = p.stdout.fileno()
    tampon, depuis = b"", time.time()

    def repondre():
        try:
            p.stdin.write(b"\n")
            p.stdin.flush()
        except (OSError, ValueError):
            pass

    with open(journal, "w", encoding="utf-8") as log:
        def passer(brut):
            ligne = brut.decode("utf-8", "replace")
            log.write(ligne + "\n")
            log.flush()
            ligne = ligne.strip()
            if ligne:
                sur_ligne(ligne)
            return ligne

        while True:
            pret, _, _ = select.select([sortie], [], [], 1)
            if pret:
                morceau = os.read(sortie, 65536)
                if not morceau:
                    break
                depuis = time.time()
                *lignes, tampon = re.split(rb"[\r\n]", tampon + morceau)
                for brut in lignes:
                    if INVITE.search(passer(brut)):
                        repondre()
            reste = tampon.decode("utf-8", "replace").rstrip()
            if reste and (INVITE.search(reste) or
                          (reste.endswith((":", "?")) and time.time() - depuis >= patience)):
                passer(tampon)
                tampon = b""
                repondre()
        if tampon:
            passer(tampon)
    return p.wait()


def taille(octets):
    octets = float(octets or 0)
    if octets >= 1000 * GO:
        return f"{octets / 1024 ** 4:.1f} To".replace(".", ",")
    if octets >= GO:
        return f"{octets / GO:.0f} Go"
    if octets < 1024 ** 2:
        return "moins de 1 Mo"
    return f"{octets / 1024 ** 2:.0f} Mo"


def racine(*args):
    """Commande de l'outil administrateur. En essai (pas de root possible), rien n'est lancé."""
    if os.geteuid() == 0:
        return [RACINE, *args]
    return ["sudo", "-n", RACINE, *args]


def sans_accents(texte):
    texte = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in texte if not unicodedata.combining(c))


def identifiant_depuis(nom):
    base = sans_accents(nom).lower().split()
    ident = re.sub(r"[^a-z0-9_-]", "", base[0] if base else "")
    if ident and not ident[0].isalpha():
        ident = "u" + ident
    return ident[:32]


def ident_valide(ident):
    return bool(re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", ident or "")) and ident not in RESERVES


def nom_machine(texte):
    texte = re.sub(r"[^a-z0-9-]+", "-", sans_accents(texte).lower()).strip("-")
    return texte[:63].strip("-") or "aetheros"


def fuseaux():
    code, sortie, _ = sh(["timedatectl", "list-timezones"], 15)
    liste = [l.strip() for l in sortie.splitlines() if "/" in l] if code == 0 else []
    if not liste:
        racine_zi = "/usr/share/zoneinfo"
        for zone in ("Europe", "America", "Africa", "Asia", "Australia", "Pacific", "Atlantic", "Indian"):
            try:
                for nom in sorted(os.listdir(os.path.join(racine_zi, zone))):
                    if nom[0].isupper() and os.path.isfile(os.path.join(racine_zi, zone, nom)):
                        liste.append(f"{zone}/{nom}")
            except OSError:
                pass
    return liste or ["Europe/Paris"]


# --------------------------------------------------------------------------- disques
def porte_installateur(x):
    """Vrai si ce disque ou cette partition (une entrée de lsblk) contient l'installateur en cours."""
    return ((x.get("label") or "") == "AetherOS-Live" or (x.get("fstype") or "") == "iso9660" or
            any((m or "").startswith(("/run/initramfs", "/run/rootfsbase")) for m in x.get("mountpoints") or []))


def disques():
    """Les disques où installer, avec ce qu'on peut y faire. Lit lsblk (aucun droit nécessaire)."""
    code, sortie, _ = sh(["lsblk", "-J", "-b", "-o",
                          "NAME,PATH,SIZE,TYPE,TRAN,MODEL,VENDOR,RM,RO,FSTYPE,PARTTYPE,LABEL,PARTLABEL,MOUNTPOINTS,START"])
    if code != 0:
        return []
    try:
        liste = json.loads(sortie).get("blockdevices", [])
    except ValueError:
        return []
    rendu = []
    for d in liste:
        if d.get("type") != "disk" or d.get("ro") or (d.get("name") or "").startswith(("zram", "loop", "sr")):
            continue
        parts = [p for p in d.get("children") or [] if p.get("type") == "part"]
        amovible = (d.get("tran") or "").lower() == "usb" or bool(d.get("rm"))
        if porte_installateur(d) or (amovible and any(porte_installateur(p) for p in parts)):
            continue                                       # la clé USB d'installation elle-même
        # PC préparé depuis Windows (preparer.ps1) : l'installateur tourne depuis une partition de ce
        # disque. On peut installer dans l'espace libre, pas effacer le disque d'où l'on tourne.
        prepare = any(porte_installateur(p) for p in parts)
        total = int(d.get("size") or 0)
        if total < 8 * GO:
            continue
        # Plus grand espace libre d'un seul tenant (secteurs de 512 octets, comme lsblk)
        occupes = sorted((int(p.get("start") or 0) * 512, int(p.get("size") or 0)) for p in parts)
        debut, libre = 1024 ** 2, 0
        for s, t in occupes:
            libre = max(libre, s - debut)
            debut = max(debut, s + t)
        libre = max(libre, total - 1024 ** 2 - debut) if parts else total
        fs = {(p.get("fstype") or "") for p in parts}
        types = {(p.get("parttype") or "").lower() for p in parts}
        windows = "ntfs" in fs or "BitLocker" in fs or TYPE_MSR in types
        linux = bool(fs & {"btrfs", "ext4", "xfs", "crypto_LUKS"})
        bitlocker = "BitLocker" in fs
        nom = " ".join(x for x in ((d.get("vendor") or "").strip(), (d.get("model") or "").strip()) if x)
        tran = (d.get("tran") or "").lower()
        genre = ("Disque USB" if amovible else "SSD NVMe" if tran == "nvme"
                 else "Disque virtuel" if tran == "virtio" else "Disque")
        contenu = []
        if windows:
            contenu.append("Windows" + (" (chiffré par BitLocker)" if bitlocker else ""))
        if linux:
            contenu.append("Linux")
        if parts and not contenu:
            contenu.append(f"{len(parts)} partition" + ("s" if len(parts) > 1 else ""))
        cote = parts and libre >= MINIMUM
        if not parts:
            raison_cote = "Le disque est vide : choisissez « Utiliser tout le disque »."
        elif cote:
            raison_cote = ""
        elif windows:
            raison_cote = (f"Il n'y a que {taille(libre)} de libre. Préparez le PC depuis Windows (outil de "
                           "préparation d'AetherOS) pour lui faire de la place, ou utilisez les options avancées.")
        else:
            raison_cote = f"Il n'y a que {taille(libre)} de libre ({taille(MINIMUM)} au minimum)."
        rendu.append({
            "path": d.get("path"), "nom": nom or genre, "genre": genre, "taille": taille(total),
            "octets": total, "libre": taille(libre), "libreOctets": libre, "windows": windows,
            "linux": linux, "bitlocker": bitlocker, "vide": not parts, "contenu": ", ".join(contenu) or "Vide",
            "cote": bool(cote), "raisonCote": raison_cote, "effacer": total >= MINIMUM and not prepare,
            "raisonEffacer": ("L'installateur tourne depuis ce disque (PC préparé depuis Windows) : il ne peut pas "
                              "l'effacer en entier. Installez AetherOS à côté de Windows, ou utilisez une clé USB."
                              if prepare else
                              "" if total >= MINIMUM else f"Disque trop petit ({taille(MINIMUM)} au minimum)."),
            "usb": amovible, "prepare": prepare,
        })
    # Le disque interne d'abord, celui qui a de la place en tête
    rendu.sort(key=lambda x: (x["usb"], not x["cote"], -x["octets"]))
    return rendu


# --------------------------------------------------------------------------- reprise de Windows
def lire_migration(chemin):
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            plan = json.load(f)
    except (OSError, ValueError):
        return None
    dossiers = [d for d in plan.get("dossiers", []) if d.get("octets", 0) > 0 and d.get("partition")]
    logiciels = plan.get("logiciels", [])
    auto = [l for l in logiciels if l.get("statut") == "natif" and l.get("flatpak")]
    autres = {}
    for l in logiciels:
        if l not in auto:
            autres[l.get("statut", "essayer")] = autres.get(l.get("statut", "essayer"), 0) + 1
    resume = []
    for cle, un, plusieurs in (
            ("inclus", "déjà inclus dans AetherOS", "déjà inclus dans AetherOS"),
            ("equivalent", "remplacé par un équivalent", "remplacés par un équivalent"),
            ("jeu", "jeu à réinstaller depuis sa boutique", "jeux à réinstaller depuis leur boutique"),
            ("compat", "à réinstaller avec l'outil de compatibilité", "à réinstaller avec l'outil de compatibilité"),
            ("essayer", "inconnu, à essayer", "inconnus, à essayer"),
            ("windows", "reste sous Windows", "restent sous Windows")):
        if autres.get(cle):
            resume.append(f"{autres[cle]} {un if autres[cle] == 1 else plusieurs}")
    return {
        "plan": plan,
        "dossiers": [{"nom": d.get("nom", ""), "taille": taille(d.get("octets")), "fichiers": d.get("fichiers", 0),
                      "remarque": "Fichiers OneDrive en ligne non copiés" if d.get("dansLeNuage") else "",
                      "garder": not d.get("ignorer")} for d in dossiers],
        "logiciels": [{"nom": l.get("remplace") or l.get("nom", ""), "windows": l.get("nom", ""),
                       "garder": not l.get("ignorer")} for l in auto],
        "autres": ("Les autres logiciels : " + ", ".join(resume) + ".") if resume else "",
        "_dossiers": dossiers, "_auto": auto,
    }


# --------------------------------------------------------------------------- kickstart
def kickstart(c, mot_de_passe_chiffre):
    """Le fichier d'installation automatique. Les secrets n'y sont que le temps de l'installation."""
    langue = c["langue"] + ".UTF-8"
    disposition, _, variante = c["clavier"].partition(":")
    xlayout = f"{disposition} ({variante})" if variante else disposition
    disque = os.path.basename(c["disque"])
    l = ["# Installation AetherOS, écrite par l'installateur AetherOS", "cmdline",
         f"lang {langue}", f"keyboard --xlayouts='{xlayout}'", f"timezone {c['fuseau']} --utc",
         f"network --hostname={c['ordinateur']}", "rootpw --lock",
         # sans cela, une installation en mode texte fait démarrer le système installé en console
         "xconfig --startxonboot",
         f"ignoredisk --only-use={disque}"]
    if c["mode"] == "effacer":
        l += ["zerombr", f"clearpart --all --initlabel --drives={disque}"]
    else:
        l += ["clearpart --none"]
    auto = "autopart --type=btrfs --nohome"
    if c["chiffrer"]:
        auto += " --encrypted --luks-version=luks2 --passphrase=" + json.dumps(c["phrase"])
    l.append(auto)
    gecos = c["nom"].replace('"', "").replace(":", "")
    l.append(f'user --name={c["identifiant"]} --gecos="{gecos}" --groups=wheel --iscrypted '
             f"--password={mot_de_passe_chiffre}")
    l += ["", "%include /usr/share/aetheros/installateur/commun.ks", ""]
    if c["autologin"]:
        l += ["%post --log=/var/log/aetheros-autologin.log",
              "mkdir -p /etc/sddm.conf.d",
              "cat > /etc/sddm.conf.d/zz-aetheros-autologin.conf <<'EOF'",
              "[Autologin]", f"User={c['identifiant']}", "Session=plasma", "Relogin=false", "EOF", "%end", ""]
    # Mot de passe tout en chiffres : la demande du mot de passe administrateur affichera une case par
    # chiffre (elle garde un lien vers le champ classique). Seule la longueur est notée, jamais le code.
    mot = c.get("motdepasse", "")
    if mot.isascii() and mot.isdigit() and 4 <= len(mot) <= 8:
        l += note_personnelle(c["identifiant"], "code-chiffres", str(len(mot)), "aetheros-code.log")
    # Thème clair : appliqué à la première ouverture de session
    if c.get("theme") == "clair":
        l += note_personnelle(c["identifiant"], os.path.basename(MARQUE_THEME), "clair", "aetheros-theme.log")
    return "\n".join(l) + "\n"


def note_personnelle(qui, nom, valeur, journal):
    """Les lignes du fichier d'installation qui déposent ~/.config/aetheros/<nom> chez le nouveau compte.
    `valeur` : des lettres ou des chiffres seulement (elle passe par une ligne de commande)."""
    assert valeur.isalnum() and nom.replace("-", "").isalnum()
    return [f"%post --log=/var/log/{journal}",
            f'd=$(getent passwd {qui} | cut -d: -f6)',
            '[ -d "$d" ] || exit 0',
            f'install -d -o {qui} -g {qui} "$d/.config" "$d/.config/aetheros"',
            f'echo {valeur} > "$d/.config/aetheros/{nom}"',
            f'chown {qui}:{qui} "$d/.config/aetheros/{nom}"',
            'restorecon -RF "$d/.config" 2>/dev/null || true',
            "%end", ""]


def chiffrer(mot):
    code, sortie, _ = sh(["openssl", "passwd", "-6", "-stdin"], 20, entree=mot + "\n")
    sortie = sortie.strip()
    return sortie if code == 0 and sortie.startswith("$6$") else ""


# Étapes d'Anaconda (messages anglais, LANG=C) : début de l'étape, libellé
ETAPES = [
    (("Starting installer", "Starting automated install", "Setting up the installation environment"),
     2, "Préparation de l'installation"),
    (("Running pre-installation scripts",), 4, "Préparation de l'installation"),
    (("Configuring storage", "Creating disklabel", "Creating btrfs", "Creating efi", "Creating luks",
      "Creating biosboot", "Creating xfs", "Creating ext4", "Resizing"), 7, "Préparation du disque"),
    (("Running pre-installation tasks",), 12, "Préparation du disque"),
    (("Installing.", "Installing the software", "Starting package installation", "Pulling", "Deploying",
      "Deployment starting", "Fetching", "Importing", "ostree container", "Copying blob"),
     15, "Téléchargement et copie d'AetherOS"),
    (("Deployment complete",), 80, "Réglages du système"),
    (("Performing post-installation setup tasks",), 82, "Réglages du système"),
    (("Configuring installed system",), 85, "Réglages du système"),
    (("Creating users", "Creating groups"), 88, "Création de votre compte"),
    (("Generating initramfs",), 90, "Préparation du démarrage"),
    (("Installing boot loader", "Installing bootloader"), 93, "Installation du menu de démarrage"),
    (("Running post-installation scripts", "Running post install scripts"), 96, "Dernières touches"),
    (("Installation complete", "Installation finished", "Installation is complete", "Installation terminée"),
     100, "Terminé"),
]


class Backend(QObject):
    changed = Signal()
    pageChanged = Signal()
    disquesChanged = Signal()
    migrationChanged = Signal()
    reseauChanged = Signal()
    progressionChanged = Signal()
    raiseRequested = Signal()
    _progres = Signal(int, str, str)
    _fin = Signal(bool, str)
    _disques = Signal("QVariantList")
    _migration = Signal()
    _reseau = Signal(bool)

    def __init__(self, essai):
        super().__init__()
        self.essai = essai
        self._page = "bienvenue"
        self._disques_l = []
        self._mig = self._mig_lu = None
        self._reseau_ok = True
        self._prog = {"pct": 0, "etape": "", "ligne": "", "erreur": "", "debut": 0}
        self._journal = []
        self._fuseaux = fuseaux()
        langue = (os.environ.get("LANG") or "fr_FR").split(".")[0]
        if langue not in [x[0] for x in LANGUES]:
            langue = "fr_FR"
        conseil = next(x for x in LANGUES if x[0] == langue)
        self._c = {"langue": langue, "clavier": conseil[2], "fuseau": conseil[3], "disque": "", "mode": "",
                   "confirme": False, "chiffrer": False, "phrase": "", "nom": "", "identifiant": "",
                   "identManuel": False, "motdepasse": "", "ordinateur": "", "ordiManuel": False,
                   "autologin": False, "theme": "sombre"}
        self._clavier_applique = ""
        self._clavier()
        self._progres.connect(self._sur_progres)
        self._fin.connect(self._sur_fin)
        self._disques.connect(self._sur_disques)
        self._migration.connect(self._sur_migration)
        self._reseau.connect(self._sur_reseau)
        self._minuteur = QTimer(self)
        self._minuteur.setInterval(1000)
        self._minuteur.timeout.connect(self._avancer)
        self._veille_reseau = QTimer(self)
        self._veille_reseau.setInterval(5000)
        self._veille_reseau.timeout.connect(self.verifierReseau)
        os.makedirs(TRAVAIL, mode=0o700, exist_ok=True)
        self.rafraichirDisques()
        self._chercher_migration()
        self.verifierReseau()

    # ------------------------------------------------------------------ propriétés
    @Property(str, notify=pageChanged)
    def page(self):
        return self._page

    @Property("QVariantMap", notify=changed)
    def choix(self):
        c = dict(self._c)
        c.pop("motdepasse", None)
        c.pop("phrase", None)
        return c

    @Property("QVariantList", constant=True)
    def langues(self):
        return [{"code": c, "label": n} for c, n, _, _ in LANGUES]

    @Property("QVariantList", constant=True)
    def claviers(self):
        return [{"code": c, "label": n} for c, n, _ in CLAVIERS]

    @Property("QVariantList", constant=True)
    def fuseaux(self):
        return [{"code": z, "label": z.replace("_", " ").replace("/", " · ")} for z in self._fuseaux]

    @Property("QVariantList", notify=disquesChanged)
    def disques(self):
        return self._disques_l

    @Property("QVariantMap", notify=migrationChanged)
    def migration(self):
        if not self._mig:
            return {}
        return {k: v for k, v in self._mig.items() if not k.startswith("_") and k != "plan"}

    @Property(bool, notify=reseauChanged)
    def reseau(self):
        return self._reseau_ok

    @Property("QVariantMap", notify=progressionChanged)
    def progression(self):
        p = dict(self._prog)
        p["journal"] = "\n".join(self._journal[-14:])
        return p

    @Property("QVariantMap", constant=True)
    def fonds(self):
        """Adresses des images des deux fonds d'écran (« sombre », « clair ») : aperçus du choix du thème, et
        fond flouté derrière le panneau en verre."""
        fait = {}
        for theme in THEMES:
            chemin = fond_du_theme(theme == "sombre")
            fait[theme] = QUrl.fromLocalFile(chemin).toString() if chemin else ""
        return fait

    @Property(bool, constant=True)
    def modeEssai(self):
        return self.essai

    @Property("QVariantMap", notify=changed)
    def verification(self):
        """Ce qui manque pour passer à la suite, page par page ('' : tout va bien)."""
        c = self._c
        d = next((x for x in self._disques_l if x["path"] == c["disque"]), None)
        disque = ""
        if not d:
            disque = "Choisissez un disque."
        elif not c["mode"]:
            disque = "Choisissez comment installer AetherOS sur ce disque."
        elif c["mode"] == "effacer" and not c["confirme"] and not d.get("vide"):
            disque = "Confirmez que le disque peut être effacé."
        elif c["chiffrer"] and len(self._c["phrase"]) < 8:
            disque = "La phrase de chiffrement doit faire au moins 8 caractères."
        compte = ""
        if not c["nom"].strip():
            compte = "Indiquez votre nom."
        elif not ident_valide(c["identifiant"]):
            compte = "L'identifiant : lettres minuscules sans accent, chiffres, - ou _ (pas « root » ni « admin »)."
        elif len(self._c["motdepasse"]) < 4:
            compte = "Le mot de passe doit faire au moins 4 caractères."
        return {"disque": disque, "compte": compte}

    # ------------------------------------------------------------------ navigation et choix
    @Slot(str)
    def aller(self, page):
        if self._page in ("installation",) and page != "fin":
            return
        self._page = page
        self.pageChanged.emit()
        if page == "resume":
            self.verifierReseau()
            self._veille_reseau.start()
        else:
            self._veille_reseau.stop()
        if page == "disque":
            self.rafraichirDisques()

    @Slot(str, "QVariant")
    def regler(self, cle, valeur):
        if cle not in self._c or (cle == "theme" and valeur not in THEMES):
            return
        c = self._c
        c[cle] = valeur
        if cle == "langue":
            conseil = next((x for x in LANGUES if x[0] == valeur), None)
            if conseil:
                c["clavier"], c["fuseau"] = conseil[2], conseil[3]
        elif cle == "disque":
            d = next((x for x in self._disques_l if x["path"] == valeur), {})
            c["mode"] = "cote" if d.get("cote") else ("effacer" if d.get("vide") else "")
            c["confirme"] = False
        elif cle == "mode":
            c["confirme"] = False
        elif cle == "nom":
            if not c["identManuel"]:
                c["identifiant"] = identifiant_depuis(valeur)
            if not c["ordiManuel"]:
                c["ordinateur"] = nom_machine("pc-" + (c["identifiant"] or "aetheros"))
        elif cle == "identifiant":
            c["identManuel"] = True
            if not c["ordiManuel"]:
                c["ordinateur"] = nom_machine("pc-" + (valeur or "aetheros"))
        elif cle == "ordinateur":
            c["ordiManuel"] = True
            c["ordinateur"] = nom_machine(valeur)
        self._clavier()
        self.changed.emit()

    def _clavier(self):
        """La session live prend le clavier choisi (pas en démonstration : on ne touche pas au bureau)."""
        code = self._c["clavier"]
        if self.essai or code == self._clavier_applique:
            return
        self._clavier_applique = code
        threading.Thread(target=appliquer_clavier, args=(code,), daemon=True).start()

    @Slot(result=str)
    def resume(self):
        c = self._c
        d = next((x for x in self._disques_l if x["path"] == c["disque"]), {})
        return d.get("nom", "") + " (" + d.get("taille", "") + ")"

    @Slot()
    def rafraichirDisques(self):
        threading.Thread(target=lambda: self._disques.emit(disques()), daemon=True).start()

    def _sur_disques(self, liste):
        self._disques_l = liste
        if self._c["disque"] and not any(d["path"] == self._c["disque"] for d in liste):
            self._c["disque"], self._c["mode"] = "", ""
        if not self._c["disque"] and liste:
            self.regler("disque", liste[0]["path"])
        self.disquesChanged.emit()
        self.changed.emit()

    # ------------------------------------------------------------------ reprise de Windows
    def _chercher_migration(self):
        def travail():
            chemin = ""
            if self.essai:
                chemin = os.environ.get("AETHEROS_RAPPORT_WINDOWS", "")
            else:
                code, sortie, _ = sh(racine("rapport"), 90)
                if code == 0 and sortie.strip():
                    chemin = sortie.strip().splitlines()[-1]
            # Gardé tel quel (un passage par un signal Qt en ferait une copie, détachée du rapport)
            self._mig_lu = lire_migration(chemin) if chemin else None
            self._migration.emit()
        threading.Thread(target=travail, daemon=True).start()

    def _sur_migration(self):
        self._mig = self._mig_lu
        self.migrationChanged.emit()

    @Slot(str, int)
    def basculer(self, liste, index):
        if not self._mig or liste not in ("dossiers", "logiciels"):
            return
        try:
            self._mig[liste][index]["garder"] = not self._mig[liste][index]["garder"]
        except IndexError:
            return
        self.migrationChanged.emit()

    def _migration_finale(self, effacer_windows):
        """Le rapport de Windows avec les cases décochées (lu par aetheros-import au premier démarrage)."""
        plan = self._mig["plan"]
        if effacer_windows:
            for d in plan.get("dossiers", []):
                d["ignorer"] = True
        for d, vue in zip(self._mig["_dossiers"], self._mig["dossiers"]):
            d["ignorer"] = effacer_windows or not vue["garder"]
        for l, vue in zip(self._mig["_auto"], self._mig["logiciels"]):
            l["ignorer"] = not vue["garder"]
        plan["windows"] = "remplacer" if effacer_windows else "garder"
        return plan

    # ------------------------------------------------------------------ réseau
    @Slot()
    def verifierReseau(self):
        def travail():
            try:
                socket.create_connection(("ghcr.io", 443), 6).close()
                self._reseau.emit(True)
            except OSError:
                self._reseau.emit(False)
        threading.Thread(target=travail, daemon=True).start()

    def _sur_reseau(self, ok):
        if ok != self._reseau_ok:
            self._reseau_ok = ok
            self.reseauChanged.emit()

    @Slot()
    def ouvrirReseau(self):
        for cmd in (["kcmshell6", "kcm_networkmanagement"], ["systemsettings", "kcm_networkmanagement"]):
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd, stdin=subprocess.DEVNULL, start_new_session=True)
                return

    # ------------------------------------------------------------------ installation
    @Slot(str, str)
    def secret(self, cle, valeur):
        """Mot de passe et phrase de chiffrement : gardés ici, jamais renvoyés à l'interface."""
        if cle in ("motdepasse", "phrase"):
            self._c[cle] = valeur
            self.changed.emit()

    @Slot()
    def installer(self):
        v = self.verification
        if v["disque"] or v["compte"] or self._page == "installation":
            return
        c = dict(self._c)
        d = next(x for x in self._disques_l if x["path"] == c["disque"])
        hache = chiffrer(c["motdepasse"])
        if not hache:
            self._prog.update(erreur="Le mot de passe n'a pas pu être préparé (openssl).")
            self.aller("erreur")
            self.progressionChanged.emit()
            return
        disposition, _, variante = c["clavier"].partition(":")
        console = next((x[2] for x in CLAVIERS if x[0] == c["clavier"]), disposition)
        fichiers = {
            "ks.cfg": kickstart(c, hache),
            "langue.env": (f"LANGUE={c['langue']}.UTF-8\nDISPOSITION={disposition}\n"
                           f"VARIANTE={variante}\nCONSOLE={console}\n"),
            "choix.txt": (f"disque={c['disque']} ({d['nom']}, {d['taille']})\nmode={c['mode']}\n"
                          f"chiffrement={'oui' if c['chiffrer'] else 'non'}\nlangue={c['langue']}\n"
                          f"clavier={c['clavier']}\nfuseau={c['fuseau']}\nordinateur={c['ordinateur']}\n"
                          f"ouverture automatique={'oui' if c['autologin'] else 'non'}\n"),
        }
        if self._mig:
            plan = self._migration_finale(c["mode"] == "effacer" and d["windows"])
            fichiers["migration.json"] = json.dumps(plan, ensure_ascii=False, indent=1)
        for nom in ("ks.cfg", "langue.env", "choix.txt", "migration.json"):
            try:
                os.remove(os.path.join(TRAVAIL, nom))
            except OSError:
                pass
        for nom, contenu in fichiers.items():
            fd = os.open(os.path.join(TRAVAIL, nom), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(contenu)
        self._c["motdepasse"] = self._c["phrase"] = ""
        self._journal = []
        self._prog = {"pct": 0, "etape": "Préparation de l'installation", "ligne": "", "erreur": "",
                      "debut": time.time(), "palier": 0}
        self._page = "installation"
        self.pageChanged.emit()
        self.progressionChanged.emit()
        self._minuteur.start()
        threading.Thread(target=self._lancer, daemon=True).start()

    def _lancer(self):
        if self.essai:
            cmd = [sys.executable, "-c", (
                "import time,sys\n"
                "for l in ['Starting automated install', 'Configuring storage', 'Creating btrfs on /dev/vda3',"
                "'Running pre-installation tasks', 'Installing.', 'Pulling ghcr.io/enrixengine/aetheros:essai']:\n"
                "    print(l, flush=True); time.sleep(1.2)\n"
                "for i in range(8): print('Copying blob %d' % i, flush=True); time.sleep(.8)\n"
                "for l in ['Performing post-installation setup tasks', 'Creating users', 'Installing boot loader',"
                "'Running post-installation scripts', 'Installation complete']:\n"
                "    print(l, flush=True); time.sleep(1)\n")]
        else:
            cmd = racine("installer", TRAVAIL)
        journal = os.path.join(TRAVAIL, "installation.log")
        etat = {"termine": False, "derniere": ""}

        def sur_ligne(ligne):
            if not INVITE.search(ligne):
                etat["derniere"] = ligne
            pct, etape = -1, ""
            for cles, palier, libelle in ETAPES:
                if any(ligne.startswith(k) or k in ligne for k in cles):
                    pct, etape = palier, libelle
            if pct == 100:
                etat["termine"] = True
            self._progres.emit(pct, etape, ligne)

        try:
            code = suivre(cmd, journal, sur_ligne)
        except OSError as err:
            code, etat["derniere"] = 1, str(err)
        termine, derniere = etat["termine"], etat["derniere"]
        if code == 0 and (termine or self._prog["pct"] >= 80):
            self._fin.emit(True, "")
        else:
            raison = derniere or f"code {code}"
            if code == 1 and "sudo" in raison:
                raison = "Les droits d'administrateur ont été refusés."
            self._fin.emit(False, raison)

    def _sur_progres(self, pct, etape, ligne):
        p = self._prog
        if ligne:
            self._journal.append(ligne)
            del self._journal[:-200]
            p["ligne"] = ligne
        if pct >= 0 and pct >= p.get("palier", 0):
            p["palier"] = pct
            p["pct"] = max(p["pct"], pct)
            p["etape"] = etape
            p["palierDebut"] = time.time()
        self.progressionChanged.emit()

    def _avancer(self):
        """Pendant le téléchargement (la plus longue étape), la barre avance doucement vers 80 %."""
        p = self._prog
        if p.get("palier") == 15:
            ecoule = time.time() - p.get("palierDebut", time.time())
            p["pct"] = max(p["pct"], 15 + 64 * (1 - 0.5 ** (ecoule / 360)))
            self.progressionChanged.emit()

    def _sur_fin(self, ok, raison):
        self._minuteur.stop()
        if ok:
            self._prog.update(pct=100, etape="Terminé")
            self._page = "fin"
        else:
            self._prog["erreur"] = raison
            self._page = "erreur"
            if not self.essai:
                threading.Thread(target=self._rapport, daemon=True).start()
        self.progressionChanged.emit()
        self.pageChanged.emit()

    def _rapport(self):
        bureau = next((b for b in (os.path.expanduser("~/Bureau"), os.path.expanduser("~/Desktop"))
                       if os.path.isdir(b)), os.path.expanduser("~"))
        sh(["aetheros-rapport", "--sortie", os.path.join(bureau, "AetherOS-rapport-installation.txt")], 600)
        try:
            shutil.copyfile(os.path.join(TRAVAIL, "installation.log"),
                            os.path.join(bureau, "AetherOS-journal-installation.txt"))
        except OSError:
            pass

    # ------------------------------------------------------------------ fin
    @Slot()
    def ouvrirJournal(self):
        journal = os.path.join(TRAVAIL, "installation.log")
        if os.path.exists(journal):
            subprocess.Popen(["xdg-open", journal], stdin=subprocess.DEVNULL, start_new_session=True)

    @Slot()
    def avance(self):
        """L'installateur avancé (Anaconda) prend la suite."""
        if self._page == "installation":
            return
        subprocess.Popen(["liveinst"], stdin=subprocess.DEVNULL, start_new_session=True)
        QGuiApplication.quit()

    @Slot()
    def redemarrer(self):
        if self.essai:
            QGuiApplication.quit()
            return
        if sh(["systemctl", "reboot"], 30)[0] != 0:
            sh(racine("redemarrer"), 30)

    @Slot()
    def quitter(self):
        if self._page != "installation":
            QGuiApplication.quit()


def main():
    essai = "--essai" in sys.argv
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Installer AetherOS")
    app.setDesktopFileName("aetheros-installateur")
    app.setWindowIcon(QIcon.fromTheme("aetheros", QIcon.fromTheme("system-software-install")))

    probe = QLocalSocket()
    probe.connectToServer(SOCKET)
    if probe.waitForConnected(300):
        probe.write(b"-")
        probe.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SOCKET)
    server = QLocalServer()
    server.listen(SOCKET)

    backend = Backend(essai)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), backend.raiseRequested.emit()))

    engine = QQmlApplicationEngine()
    engine.addImportPath(COMMUN)
    regler_moteur(engine)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Main.qml")))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
