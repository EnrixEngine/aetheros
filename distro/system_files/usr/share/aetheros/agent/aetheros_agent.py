#!/usr/bin/python3
"""Demande du mot de passe administrateur, aux couleurs d'AetherOS.

Quand un programme a besoin des droits d'administrateur, le système (polkit) demande à « l'agent » de
la session de faire taper le mot de passe. Cet agent remplace la fenêtre de KDE par notre carte de
verre (Demande.qml). Il ne vérifie rien lui-même : le mot de passe est remis à la bibliothèque de
polkit (PolkitAgent.Session), qui le passe à PAM, exactement comme le fait l'agent de KDE.

Si quoi que ce soit manque au démarrage, il s'arrête avec le code 3 et le lanceur
(/usr/libexec/aetheros-agent-admin) démarre l'agent de KDE à sa place : on n'est jamais sans agent.
"""
import ctypes
import os
import pwd
import re
import signal
import sys

INUTILISABLE = 3
CHEMIN = "/org/aetheros/AgentAdmin"
NOM_KDE = "org.kde.polkit-kde-authentication-agent-1"   # le nom que la session attend de son agent
ESSAIS = 3
ICI = os.path.dirname(os.path.abspath(__file__))

try:
    import gi
    gi.require_version("Polkit", "1.0")
    gi.require_version("PolkitAgent", "1.0")
    from gi.repository import Gio, GLib, Polkit, PolkitAgent
    from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
except Exception as e:                                   # noqa: BLE001
    print(f"aetheros-agent : bibliothèque manquante ({e})", file=sys.stderr)
    sys.exit(INUTILISABLE)

AGENT_XML = """<node>
  <interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
    <method name="BeginAuthentication">
      <arg type="s" name="action_id" direction="in"/>
      <arg type="s" name="message" direction="in"/>
      <arg type="s" name="icon_name" direction="in"/>
      <arg type="a{ss}" name="details" direction="in"/>
      <arg type="s" name="cookie" direction="in"/>
      <arg type="a(sa{sv})" name="identities" direction="in"/>
    </method>
    <method name="CancelAuthentication">
      <arg type="s" name="cookie" direction="in"/>
    </method>
  </interface>
</node>"""
# Les applications KDE préviennent l'agent de la fenêtre qui demande : on s'en sert pour que la carte
# arrive au premier plan (jeton d'activation Wayland).
KDE_XML = """<node>
  <interface name="org.kde.Polkit1AuthAgent">
    <method name="setWIdForAction"><arg type="s" direction="in"/><arg type="t" direction="in"/></method>
    <method name="setWindowHandleForAction"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
    <method name="setActivationTokenForAction"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
  </interface>
</node>"""
ERREUR_ECHEC = "org.freedesktop.PolicyKit1.Error.Failed"
ERREUR_ANNULE = "org.freedesktop.PolicyKit1.Error.Cancelled"


def nom_affiche(uid):
    try:
        p = pwd.getpwuid(uid)
        return (p.pw_gecos.split(",")[0] or p.pw_name), p.pw_name
    except KeyError:
        return str(uid), str(uid)


def code_chiffres():
    """Longueur du code à chiffres de la personne (notée à l'installation), 0 pour un mot de passe."""
    try:
        with open(os.path.expanduser("~/.config/aetheros/code-chiffres"), encoding="utf-8") as f:
            n = int(f.read().strip())
        return n if 4 <= n <= 8 else 0
    except (OSError, ValueError):
        return 0


def sujet_de_la_session():
    """La session graphique pour laquelle on répond (celle de ce processus, ou celle de l'écran)."""
    return Polkit.UnixSession.new_for_process_sync(os.getpid(), None)


class Agent(QObject):
    """L'état d'une demande, vu par Demande.qml."""
    change = Signal()
    montrer = Signal()
    cacher = Signal()
    secouer = Signal()

    def __init__(self):
        super().__init__()
        self._appel = None          # la demande de polkit en cours (Gio.DBusMethodInvocation)
        self._cookie = ""
        self._session = None
        self._liens = []
        self._identites = []        # [(uid, nom affiché, identifiant)]
        self._choisi = 0
        self._essais = 0
        self._annule = False
        self._etat = "repos"        # repos, attente, saisie, verification, accorde
        self._message = ""
        self._action = ""
        self._info = ""
        self._erreur = False
        self._jetons = {}           # action -> jeton d'activation Wayland

    # ---- ce que lit la fenêtre
    etat = Property(str, lambda s: s._etat, notify=change)
    message = Property(str, lambda s: s._message, notify=change)
    action = Property(str, lambda s: s._action, notify=change)
    info = Property(str, lambda s: s._info, notify=change)
    erreur = Property(bool, lambda s: s._erreur, notify=change)
    comptes = Property(list, lambda s: [i[1] for i in s._identites], notify=change)
    compte = Property(int, lambda s: s._choisi, notify=change)

    @Property(bool, notify=change)
    def autreCompte(self):
        """Le mot de passe demandé n'est pas celui de la personne (elle n'est pas administratrice)."""
        return bool(self._identites) and self._identites[self._choisi][0] != os.getuid()

    @Property(int, notify=change)
    def chiffres(self):
        if not self._identites or self._identites[self._choisi][0] != os.getuid():
            return 0
        return code_chiffres()

    def _dire(self, **quoi):
        for cle, valeur in quoi.items():
            setattr(self, "_" + cle, valeur)
        self.change.emit()

    # ---- polkit nous appelle
    def commencer(self, appel, action, message, cookie, identites):
        if self._appel is not None:
            appel.return_dbus_error(ERREUR_ECHEC, "Une autre demande de mot de passe est déjà affichée.")
            return
        connus = []
        for genre, details in identites:
            if genre == "unix-user" and "uid" in details:
                uid = int(details["uid"])
                connus.append((uid, *nom_affiche(uid)))
        if not connus:
            appel.return_dbus_error(ERREUR_ECHEC, "Aucun compte administrateur à qui demander le mot de passe.")
            return
        moi = os.getuid()
        self._appel, self._cookie, self._identites = appel, cookie, connus
        self._choisi = next((i for i, c in enumerate(connus) if c[0] == moi), 0)
        self._essais, self._annule = 0, False
        self._dire(etat="attente", message=message, action=action, info="", erreur=False)
        jeton = self._jetons.pop(action, "")
        if jeton:
            os.environ["XDG_ACTIVATION_TOKEN"] = jeton
        self.montrer.emit()
        self._ouvrir_session()

    def annuler_depuis_polkit(self, cookie):
        if self._appel is not None and cookie == self._cookie:
            self._abandonner()

    def noter_jeton(self, action, jeton):
        self._jetons = {action: jeton}

    # ---- la conversation avec PAM, tenue par la bibliothèque de polkit
    def _ouvrir_session(self):
        self._fermer_session()
        uid = self._identites[self._choisi][0]
        s = PolkitAgent.Session.new(Polkit.UnixUser.new(uid), self._cookie)
        self._liens = [s.connect("request", self._on_demande), s.connect("show-info", self._on_info),
                       s.connect("show-error", self._on_info), s.connect("completed", self._on_fini)]
        self._session = s
        s.initiate()

    def _fermer_session(self):
        s, self._session = self._session, None
        if s is not None:
            for lien in self._liens:
                s.disconnect(lien)
            self._liens = []

    def _on_demande(self, _session, _invite, _echo):
        self._dire(etat="saisie")

    def _on_info(self, _session, texte):
        self._dire(info=str(texte))

    def _on_fini(self, _session, accorde):
        self._fermer_session()
        if self._appel is None:
            return
        if accorde:
            self._dire(etat="accorde", info="", erreur=False)
            self._terminer()
            QTimer.singleShot(450, self._ranger)
            return
        if self._annule:
            return
        self._essais += 1
        self.secouer.emit()
        if self._essais >= ESSAIS:
            self._terminer()
            QTimer.singleShot(700, self._ranger)
            return
        self._dire(etat="attente", erreur=True,
                   info="Mot de passe incorrect." if not self._info else self._info)
        self._ouvrir_session()

    def _terminer(self, erreur=None):
        """Répond à polkit : sans erreur, c'est lui qui sait si l'autorisation a été obtenue."""
        appel, self._appel = self._appel, None
        if appel is None:
            return
        if erreur:
            appel.return_dbus_error(*erreur)
        else:
            appel.return_value(None)

    def _ranger(self):
        if self._appel is None:
            self.cacher.emit()
            self._dire(etat="repos", message="", info="", erreur=False)

    def _abandonner(self):
        self._annule = True
        s = self._session
        self._fermer_session()
        if s is not None:
            s.cancel()
        self._terminer((ERREUR_ANNULE, "Demande annulée."))
        self._ranger()

    # ---- la fenêtre nous appelle
    @Slot(str)
    def repondre(self, mot_de_passe):
        if self._etat != "saisie" or self._session is None:
            return
        self._dire(etat="verification", erreur=False, info="")
        self._session.response(mot_de_passe)

    @Slot()
    def annuler(self):
        if self._appel is not None:
            self._abandonner()

    @Slot(int)
    def choisirCompte(self, rang):
        if self._appel is None or not 0 <= rang < len(self._identites) or rang == self._choisi:
            return
        if self._etat not in ("attente", "saisie"):
            return
        ancienne = self._session
        self._fermer_session()
        if ancienne is not None:
            ancienne.cancel()
        self._choisi = rang
        self._dire(etat="attente", info="", erreur=False)
        self._ouvrir_session()


# Ce que demandent les actions du système, dit par nous : polkit devrait les traduire, mais sur l'image elles
# arrivent en anglais (« Authentication is required to set the system timezone »). Du plus précis au plus large ;
# une action qui n'est pas ici garde la phrase de polkit.
ACTIONS = [
    ("org.freedesktop.timedate1.set-timezone", "Changer le fuseau horaire de l'ordinateur."),
    ("org.freedesktop.timedate1.set-ntp", "Activer ou couper l'heure automatique."),
    ("org.freedesktop.timedate1.", "Régler la date et l'heure de l'ordinateur."),
    ("org.freedesktop.hostname1.", "Changer le nom de l'ordinateur."),
    ("org.freedesktop.locale1.set-keyboard", "Changer la disposition du clavier pour tout l'ordinateur."),
    ("org.freedesktop.locale1.", "Changer la langue et la région de l'ordinateur."),
    ("org.freedesktop.login1.set-reboot-to-", "Choisir ce qui démarrera au prochain redémarrage."),
    ("org.freedesktop.login1.reboot", "Redémarrer l'ordinateur."),
    ("org.freedesktop.login1.power-off", "Éteindre l'ordinateur."),
    ("org.freedesktop.login1.halt", "Éteindre l'ordinateur."),
    ("org.freedesktop.login1.suspend", "Mettre l'ordinateur en veille."),
    ("org.freedesktop.login1.hibernate", "Mettre l'ordinateur en veille prolongée."),
    ("org.freedesktop.systemd1.", "Démarrer, arrêter ou régler un service du système."),
    ("org.projectatomic.rpmostree1.rollback", "Revenir à la version précédente du système."),
    ("org.projectatomic.rpmostree1.rebase", "Changer de version du système."),
    ("org.projectatomic.rpmostree1.upgrade", "Mettre à jour le système."),
    ("org.projectatomic.rpmostree1.deploy", "Mettre à jour le système."),
    ("org.projectatomic.rpmostree1.cleanup", "Faire le ménage dans les anciennes versions du système."),
    ("org.projectatomic.rpmostree1.", "Modifier le système."),
    ("org.freedesktop.udisks2.encrypted-unlock", "Déverrouiller un disque chiffré."),
    ("org.freedesktop.udisks2.filesystem-mount", "Ouvrir un disque de cet ordinateur."),
    ("org.freedesktop.udisks2.filesystem-unmount", "Retirer un disque ouvert par un autre compte."),
    ("org.freedesktop.udisks2.eject-media", "Éjecter un disque."),
    ("org.freedesktop.udisks2.power-off-drive", "Éteindre un disque."),
    ("org.freedesktop.udisks2.", "Modifier un disque de cet ordinateur."),
    ("org.freedesktop.NetworkManager.settings.modify.hostname", "Changer le nom de l'ordinateur."),
    ("org.freedesktop.NetworkManager.settings.modify", "Modifier une connexion réseau."),
    ("org.freedesktop.NetworkManager.enable-disable", "Activer ou couper le réseau."),
    ("org.freedesktop.NetworkManager.", "Changer un réglage du réseau."),
    ("org.freedesktop.Flatpak.app-uninstall", "Désinstaller une application."),
    ("org.freedesktop.Flatpak.runtime-uninstall", "Désinstaller un composant d'application."),
    ("org.freedesktop.Flatpak.app-update", "Mettre à jour une application."),
    ("org.freedesktop.Flatpak.runtime-update", "Mettre à jour un composant d'application."),
    ("org.freedesktop.Flatpak.app-install", "Installer une application."),
    ("org.freedesktop.Flatpak.runtime-install", "Installer un composant d'application."),
    ("org.freedesktop.Flatpak.", "Changer un réglage des applications du Magasin."),
    ("org.freedesktop.accounts.", "Modifier un compte de cet ordinateur."),
    ("org.opensuse.cupspkhelper.mechanism.", "Régler les imprimantes."),
    ("org.freedesktop.fwupd.", "Mettre à jour le logiciel interne d'un appareil."),
]


def en_francais(action, message, details):
    """La demande, en français. Deux cas où polkit nous la donne en anglais :
    - une action du système (heure, disques, réseau, mises à jour…) : notre phrase, d'après son identifiant ;
    - pkexec : polkit ne transmet pas le programme dans les détails, on le relit dans sa phrase anglaise.
    Une demande déjà traduite par son logiciel, ou inconnue de nous, est rendue telle quelle.
    """
    if not os.environ.get("LANG", "fr").startswith("fr"):
        return message
    if action != "org.freedesktop.policykit.exec":
        if message.startswith(("Authentication is required", "Authentication is needed", "Authentication required")):
            return next((phrase for debut, phrase in ACTIONS if action.startswith(debut)), message)
        return message
    if not message.startswith(("Authentication is needed to run", "Authentication is required to run")):
        return message
    trouve = re.match(r"Authentication is needed to run [`'‘’\"](.+)[`'‘’\"] as (the super user|user (.+))$",
                      message.strip(), re.S)
    programme = (trouve.group(1) if trouve else (details or {}).get("program", "")).strip()
    programme = " ".join(programme.split())
    if len(programme) > 90:
        programme = programme[:89] + "…"
    if not programme:
        return "Une application demande les droits d'administrateur."
    if trouve and trouve.group(3):
        return f"Une application veut lancer « {programme} » au nom de {trouve.group(3).strip()}."
    return f"Une application veut lancer « {programme} » avec les droits d'administrateur."


def brancher(agent):
    """Publie l'agent sur le bus du système et l'inscrit auprès de polkit pour cette session."""
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)

    def appel(_bus, _qui, _chemin, _interface, methode, parametres, invocation):
        try:
            if methode == "BeginAuthentication":
                action, message, _icone, details, cookie, identites = parametres.unpack()
                agent.commencer(invocation, action, en_francais(action, message, details), cookie, identites)
            elif methode == "CancelAuthentication":
                agent.annuler_depuis_polkit(parametres.unpack()[0])
                invocation.return_value(None)
        except Exception as e:                           # noqa: BLE001
            print(f"aetheros-agent : {e!r}", file=sys.stderr)
            agent._appel = None
            agent._ranger()
            invocation.return_dbus_error(ERREUR_ECHEC, "La demande de mot de passe a échoué.")

    interface = Gio.DBusNodeInfo.new_for_xml(AGENT_XML).interfaces[0]
    bus.register_object(CHEMIN, interface, appel, None, None)
    autorite = Polkit.Authority.get_sync(None)
    # la langue complète, jeu de caractères compris : sans « .UTF-8 », les messages que polkit traduit
    # lui-même (ceux du système : heure, disques…) arrivent mal codés et retombent en anglais
    langue = os.environ.get("LANG") or "fr_FR.UTF-8"
    if "." not in langue:
        langue += ".UTF-8"
    autorite.register_authentication_agent_sync(sujet_de_la_session(), langue, CHEMIN, None)
    return bus


def brancher_kde(agent):
    """Tient sur le bus de la session le nom et l'interface que KDE attend de son agent."""
    def appel(_bus, _qui, _chemin, _interface, methode, parametres, invocation):
        if methode == "setActivationTokenForAction":
            agent.noter_jeton(*parametres.unpack())
        invocation.return_value(None)

    def pret(bus, _nom):
        interface = Gio.DBusNodeInfo.new_for_xml(KDE_XML).interfaces[0]
        try:
            bus.register_object("/org/kde/Polkit1AuthAgent", interface, appel, None, None)
        except GLib.Error as e:
            print(f"aetheros-agent : {e.message}", file=sys.stderr)

    Gio.bus_own_name(Gio.BusType.SESSION, NOM_KDE, Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
                     pret, None, None)


def main():
    # le mot de passe passe par ce processus : personne ne doit pouvoir le lire dans sa mémoire
    try:
        ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)      # PR_SET_DUMPABLE = 0
    except (OSError, AttributeError):
        pass
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("aetheros-agent")
    app.setDesktopFileName("org.aetheros.agent")
    app.setQuitOnLastWindowClosed(False)
    agent = Agent()
    moteur = QQmlApplicationEngine()
    moteur.rootContext().setContextProperty("agent", agent)
    moteur.load(QUrl.fromLocalFile(os.path.join(ICI, "Demande.qml")))
    if not moteur.rootObjects():
        print("aetheros-agent : Demande.qml ne se charge pas", file=sys.stderr)
        return INUTILISABLE
    try:
        liens = brancher(agent)                           # noqa: F841 (gardé en vie)
    except Exception as e:                               # noqa: BLE001
        print(f"aetheros-agent : inscription refusée ({e})", file=sys.stderr)
        return INUTILISABLE
    brancher_kde(agent)
    try:                                                 # GLib récent : le nom d'origine est déprécié
        gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix
        signal_unix = GLibUnix.signal_add
    except Exception:                                    # noqa: BLE001
        signal_unix = GLib.unix_signal_add
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal_unix(GLib.PRIORITY_DEFAULT, sig, lambda: (agent.annuler(), app.exit(0), False)[2])
    print("aetheros-agent : prêt", file=sys.stderr)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
