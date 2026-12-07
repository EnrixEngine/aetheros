#!/usr/bin/python3
"""Saisie automatique : écrit un texte dans la fenêtre qui a le clavier, comme si on le tapait.

Sous Wayland, un programme n'a pas le droit de taper dans la fenêtre d'un autre. Le bureau le permet par son
portail « bureau à distance » (org.freedesktop.portal.RemoteDesktop), après avoir demandé l'accord de la
personne (« Contrôle à distance demandé ») ; l'accord est retenu par un jeton pour les fois suivantes.
Chaque caractère est donné tel quel au bureau (son « keysym »), qui trouve la touche d'après la disposition
du clavier : un mot de passe s'écrit donc juste sur un clavier français comme sur un autre (Plasma 6.5 ou plus).

Lancé par la fenêtre du coffre, à qui il parle par ses tubes (rien ne passe par la ligne de commande) :
    entrée, 1re ligne   {"jeton": "…"}                         le jeton retenu, ou vide
    sortie              pret                                    le bureau a donné son accord
                        jeton <…>                               le jeton à retenir
    entrée, 2e ligne    {"touches": [["t", "texte"], ["k", "Tab"], …]}
    sortie              fait            ou            erreur <ce qui a manqué, dit pour la personne>

Sans Qt : seulement la bibliothèque GLib du système.
"""
import json
import secrets
import sys
import time

PORTAIL = "org.freedesktop.portal.Desktop"
OBJET = "/org/freedesktop/portal/desktop"
BUREAU = "org.freedesktop.portal.RemoteDesktop"
TOUCHES = {"Tab": 0xFF09, "Return": 0xFF0D}
PAUSE = 0.012                       # entre deux gestes de touche : le bureau les traite dans l'ordre


class Refus(Exception):
    """Ce qui a empêché la saisie, dit pour la personne."""


def keysym(caractere):
    """Le nom que le bureau donne à ce caractère (keysym de X11)."""
    point = ord(caractere)
    if 0x20 <= point <= 0x7E or 0xA0 <= point <= 0xFF:
        return point
    if point < 0x20 or point == 0x7F:
        raise Refus("Ce texte contient un caractère qui ne se tape pas.")
    return 0x01000000 | point


def dire(ligne):
    sys.stdout.write(ligne + "\n")
    sys.stdout.flush()


class Seance:
    def __init__(self):
        try:
            import gi
            gi.require_version("Gio", "2.0")
            from gi.repository import Gio, GLib
        except (ImportError, ValueError):
            raise Refus("La saisie automatique n'est pas disponible sur ce système.") from None
        self.Gio, self.GLib = Gio, GLib
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            lu = self.bus.call_sync(PORTAIL, OBJET, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (BUREAU, "version")),
                                    GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 5000, None)
            self.version = int(lu.unpack()[0])
        except GLib.Error:
            raise Refus("Ce bureau ne permet pas la saisie automatique.") from None
        self.moi = self.bus.get_unique_name()[1:].replace(".", "_")
        self.seance = ""

    def _demander(self, methode, parametres, options, attente):
        """Un appel du portail qui répond plus tard par un signal « Response » : rend ses résultats."""
        Gio, GLib = self.Gio, self.GLib
        jeton = "aetheros" + secrets.token_hex(6)
        chemin = f"/org/freedesktop/portal/desktop/request/{self.moi}/{jeton}"
        recu, boucle = {}, GLib.MainLoop()

        def reponse(_bus, _qui, _chemin, _interface, _signal, valeurs):
            recu["code"], recu["resultats"] = valeurs.unpack()
            boucle.quit()
        abonnement = self.bus.signal_subscribe(PORTAIL, "org.freedesktop.portal.Request", "Response", chemin, None,
                                               Gio.DBusSignalFlags.NONE, reponse)
        minuterie = GLib.timeout_add_seconds(attente, boucle.quit)
        try:
            options = dict(options, handle_token=GLib.Variant("s", jeton))
            self.bus.call_sync(PORTAIL, OBJET, BUREAU, methode, GLib.Variant(parametres[0], parametres[1] + (options,)),
                               None, Gio.DBusCallFlags.NONE, 10000, None)
            if "code" not in recu:
                boucle.run()
        except GLib.Error:
            raise Refus("Le bureau n'a pas répondu à la demande de saisie automatique.") from None
        finally:
            self.bus.signal_unsubscribe(abonnement)
            if "code" in recu:
                GLib.source_remove(minuterie)
        if "code" not in recu:
            raise Refus("Le bureau n'a pas répondu à la demande de saisie automatique.")
        if recu["code"] == 1:
            raise Refus("Vous n'avez pas donné l'accord pour la saisie automatique.")
        if recu["code"] != 0:
            raise Refus("Le bureau a refusé la saisie automatique.")
        return recu["resultats"]

    def ouvrir(self, jeton):
        """Demande le clavier au bureau (il pose sa question la première fois) : rend le jeton à retenir."""
        GLib = self.GLib
        resultats = self._demander("CreateSession", ("(a{sv})", ()),
                                   {"session_handle_token": GLib.Variant("s", "aetheros" + secrets.token_hex(6))}, 15)
        self.seance = str(resultats.get("session_handle") or "")
        if not self.seance:
            raise Refus("Le bureau a refusé la saisie automatique.")
        options = {"types": GLib.Variant("u", 1)}              # 1 : le clavier seulement
        if self.version >= 2:                                   # retenir l'accord : pas de question à chaque fois
            options["persist_mode"] = GLib.Variant("u", 2)
            if jeton:
                options["restore_token"] = GLib.Variant("s", jeton)
        self._demander("SelectDevices", ("(oa{sv})", (self.seance,)), options, 15)
        resultats = self._demander("Start", ("(osa{sv})", (self.seance, "")), {}, 180)     # le temps de lire la question
        if "devices" in resultats and not int(resultats["devices"]) & 1:
            raise Refus("Le bureau n'a pas accordé le clavier.")
        return str(resultats.get("restore_token") or "")

    def _touche(self, code):
        Gio, GLib = self.Gio, self.GLib
        for etat in (1, 0):                 # enfoncée, relâchée
            self.bus.call_sync(PORTAIL, OBJET, BUREAU, "NotifyKeyboardKeysym", GLib.Variant("(oa{sv}iu)", (self.seance, {}, code, etat)),
                               None, Gio.DBusCallFlags.NONE, 5000, None)
            time.sleep(PAUSE)

    def taper(self, touches):
        codes = []
        for genre, valeur in touches:       # tout est vérifié avant la première touche : pas de saisie à moitié
            if genre == "k":
                if valeur not in TOUCHES:
                    raise Refus("Touche inconnue.")
                codes.append(TOUCHES[valeur])
            else:
                codes.extend(keysym(c) for c in str(valeur))
        try:
            for code in codes:
                self._touche(code)
        except self.GLib.Error:
            raise Refus("La saisie automatique s'est interrompue : vérifiez ce qui a été écrit.") from None

    def fermer(self):
        if self.seance:
            try:
                self.bus.call_sync(PORTAIL, self.seance, "org.freedesktop.portal.Session", "Close", None, None,
                                   self.Gio.DBusCallFlags.NONE, 3000, None)
            except self.GLib.Error:
                pass
            self.seance = ""


def main():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))       # un mot de passe passe par ici : pas d'image mémoire
    except (ImportError, ValueError, OSError):
        pass
    seance = None
    try:
        try:
            jeton = str(json.loads(sys.stdin.readline() or "{}").get("jeton") or "")
        except ValueError:
            jeton = ""
        seance = Seance()
        nouveau = seance.ouvrir(jeton)
        if nouveau:
            dire("jeton " + nouveau)
        dire("pret")
        ligne = sys.stdin.readline()
        if not ligne.strip():               # la fenêtre a renoncé
            return 0
        seance.taper(json.loads(ligne).get("touches") or [])
        dire("fait")
        return 0
    except Refus as e:
        dire(f"erreur {e}")
        return 1
    except (ValueError, TypeError, AttributeError):
        dire("erreur La saisie automatique a reçu une demande illisible.")
        return 1
    finally:
        if seance is not None:
            seance.fermer()


if __name__ == "__main__":
    sys.exit(main())
