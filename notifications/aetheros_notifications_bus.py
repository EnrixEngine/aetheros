#!/usr/bin/python3
"""Le service de notifications d'AetherOS côté bus : il reçoit ce que les applications envoient
(org.freedesktop.Notifications) et le passe, ligne par ligne, à la fenêtre qui l'affiche.

Lancé par aetheros_notifications.py, jamais seul : il écrit sur sa sortie une ligne JSON par événement et lit
sur son entrée ce que la fenêtre a à dire aux applications (bulle fermée, bouton cliqué).

    sortie  {"t": "nom", "tenu": bool}                 le nom du service est à nous (ou à un autre : on attend)
            {"t": "notif", "id", "appli", "entree", "icone", "image", "titre", "texte", "actions": [[clé, texte]],
             "urgence": 0|1|2, "duree": ms (-1 : celle du bureau, 0 : jusqu'à ce qu'on la ferme), "passagere",
             "reste": elle reste après un clic sur un bouton, "remplace": elle met à jour la bulle du même numéro}
            {"t": "retirer", "id"}                     l'application retire sa notification
            {"t": "silence", "n"}                      nombre d'applications qui demandent de ne pas déranger
            {"t": "centre"}                            ouvrir ou fermer le centre (org.aetheros.Notifications.BasculerCentre)
    entrée  {"t": "ferme", "id", "raison": 1 expirée | 2 fermée par la personne | 3 retirée}
            {"t": "action", "id", "cle"}

Rien de ce que disent les notifications n'est écrit dans un journal.
"""
import json
import os
import struct
import sys
import threading
import zlib

from gi.repository import Gio, GLib

NOM = "org.freedesktop.Notifications"
CHEMIN = "/org/freedesktop/Notifications"
VERSION = "1"
IMAGES = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache"), "aetheros-notifications")
PIXELS_MAXI = 2048 * 2048
CAPACITES = ["body", "body-markup", "body-hyperlinks", "actions", "icon-static", "persistence"]

INTERFACE = Gio.DBusNodeInfo.new_for_xml("""<node>
  <interface name="org.freedesktop.Notifications">
    <method name="GetCapabilities"><arg type="as" direction="out"/></method>
    <method name="Notify">
      <arg type="s" name="app_name" direction="in"/><arg type="u" name="replaces_id" direction="in"/>
      <arg type="s" name="app_icon" direction="in"/><arg type="s" name="summary" direction="in"/>
      <arg type="s" name="body" direction="in"/><arg type="as" name="actions" direction="in"/>
      <arg type="a{sv}" name="hints" direction="in"/><arg type="i" name="expire_timeout" direction="in"/>
      <arg type="u" direction="out"/>
    </method>
    <method name="CloseNotification"><arg type="u" name="id" direction="in"/></method>
    <method name="GetServerInformation">
      <arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/>
    </method>
    <method name="Inhibit">
      <arg type="s" name="desktop_entry" direction="in"/><arg type="s" name="reason" direction="in"/>
      <arg type="a{sv}" name="hints" direction="in"/><arg type="u" direction="out"/>
    </method>
    <method name="UnInhibit"><arg type="u" name="cookie" direction="in"/></method>
    <signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
    <signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
    <property name="Inhibited" type="b" access="read"/>
  </interface>
  <interface name="org.aetheros.Notifications">
    <method name="BasculerCentre"/>
  </interface>
</node>""").interfaces

boucle = GLib.MainLoop()
verrou = threading.Lock()
etat = {"numero": 0, "connexion": None, "silences": {}, "cookie": 0, "vivantes": set()}


def dire(**evenement):
    with verrou:
        sys.stdout.write(json.dumps(evenement, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def png(largeur, hauteur, pas, alpha, canaux, donnees):
    """Les pixels bruts d'une notification (indice « image-data »), mis en PNG. None s'ils ne tiennent pas debout."""
    if largeur <= 0 or hauteur <= 0 or largeur * hauteur > PIXELS_MAXI or canaux not in (3, 4) or (canaux == 4) != bool(alpha):
        return None
    if pas < largeur * canaux or len(donnees) < pas * (hauteur - 1) + largeur * canaux:
        return None
    lignes = b"".join(b"\0" + donnees[y * pas:y * pas + largeur * canaux] for y in range(hauteur))

    def bloc(genre, contenu):
        return struct.pack(">I", len(contenu)) + genre + contenu + struct.pack(">I", zlib.crc32(genre + contenu) & 0xFFFFFFFF)
    entete = struct.pack(">IIBBBBB", largeur, hauteur, 8, 6 if canaux == 4 else 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", entete) + bloc(b"IDAT", zlib.compress(lignes, 3)) + bloc(b"IEND", b"")


def image_de(numero, indices):
    """Le fichier de l'image jointe à la notification (indice « image-path » ou pixels « image-data »), ou ''."""
    for cle in ("image-data", "image_data", "icon_data"):
        v = indices.get(cle)
        if isinstance(v, tuple) and len(v) == 7:
            try:
                largeur, hauteur, pas, alpha, _bits, canaux, donnees = v
                brut = png(int(largeur), int(hauteur), int(pas), bool(alpha), int(canaux), bytes(donnees))
            except (TypeError, ValueError, OverflowError):
                brut = None
            if brut:
                try:
                    os.makedirs(IMAGES, mode=0o700, exist_ok=True)
                    chemin = os.path.join(IMAGES, f"{numero}.png")
                    with open(chemin, "wb") as f:
                        f.write(brut)
                    return chemin
                except OSError:
                    return ""
    for cle in ("image-path", "image_path"):
        v = indices.get(cle)
        if isinstance(v, str) and v:
            return v
    return ""


def notifier(parametres):
    appli, remplace, icone, titre, texte, actions, indices, duree = parametres.unpack()
    remplace = int(remplace)
    with verrou:
        if remplace and remplace in etat["vivantes"]:
            numero, mise_a_jour = remplace, True
        else:
            etat["numero"] = etat["numero"] % 0xFFFFFFF0 + 1
            numero, mise_a_jour = etat["numero"], False
        etat["vivantes"].add(numero)
    urgence = indices.get("urgency", 1)
    paires = [[str(actions[i]), str(actions[i + 1])] for i in range(0, len(actions) - 1, 2)]
    dire(t="notif", id=numero, appli=str(appli)[:200], entree=str(indices.get("desktop-entry") or "")[:200], icone=str(icone)[:2000],
         image=image_de(numero, indices)[:2000], titre=str(titre)[:500], texte=str(texte)[:4000], actions=paires[:6],
         urgence=urgence if urgence in (0, 1, 2) else 1, duree=int(duree), passagere=bool(indices.get("transient")),
         reste=bool(indices.get("resident")), remplace=mise_a_jour)
    return numero


def appel(connexion, expediteur, _chemin, _interface, methode, parametres, reponse):
    if methode == "Notify":
        reponse.return_value(GLib.Variant("(u)", (notifier(parametres),)))
    elif methode == "CloseNotification":
        (numero,) = parametres.unpack()
        dire(t="retirer", id=int(numero))
        reponse.return_value(None)
    elif methode == "BasculerCentre":          # ouvrir ou fermer le centre de notifications (raccourci, menu…)
        dire(t="centre")
        reponse.return_value(None)
    elif methode == "GetCapabilities":
        reponse.return_value(GLib.Variant("(as)", (CAPACITES,)))
    elif methode == "GetServerInformation":
        reponse.return_value(GLib.Variant("(ssss)", ("AetherOS", "AetherOS", VERSION, "1.2")))
    elif methode == "Inhibit":
        with verrou:
            etat["cookie"] += 1
            cookie = etat["cookie"]
            etat["silences"][cookie] = expediteur
            n = len(etat["silences"])
        dire(t="silence", n=n)
        reponse.return_value(GLib.Variant("(u)", (cookie,)))
    elif methode == "UnInhibit":
        (cookie,) = parametres.unpack()
        with verrou:
            etat["silences"].pop(int(cookie), None)
            n = len(etat["silences"])
        dire(t="silence", n=n)
        reponse.return_value(None)
    else:
        reponse.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", methode)


def propriete(_connexion, _expediteur, _chemin, _interface, nom):
    return GLib.Variant("b", bool(etat["silences"])) if nom == "Inhibited" else None


def parti(_connexion, _expediteur, _chemin, _interface, _signal, parametres):
    """Une application qui avait demandé le silence a quitté le bus : sa demande tombe."""
    nom, _ancien, nouveau = parametres.unpack()
    if nouveau:
        return
    with verrou:
        avant = len(etat["silences"])
        etat["silences"] = {c: e for c, e in etat["silences"].items() if e != nom}
        n = len(etat["silences"])
    if n != avant:
        dire(t="silence", n=n)


def signal(nom, *valeurs):
    types = {"NotificationClosed": "(uu)", "ActionInvoked": "(us)"}[nom]
    try:
        etat["connexion"].emit_signal(None, CHEMIN, NOM, nom, GLib.Variant(types, valeurs))
    except GLib.Error:
        pass


def ecouter():
    """Ce que la fenêtre nous dit, ligne par ligne ; quand elle se ferme, on s'arrête."""
    for ligne in sys.stdin:
        try:
            m = json.loads(ligne)
            numero = int(m.get("id", 0))
        except (ValueError, TypeError, AttributeError):
            continue
        if m.get("t") == "action":
            GLib.idle_add(signal, "ActionInvoked", numero, str(m.get("cle", "")))
        elif m.get("t") == "ferme":
            with verrou:
                etat["vivantes"].discard(numero)
            try:
                os.unlink(os.path.join(IMAGES, f"{numero}.png"))
            except OSError:
                pass
            GLib.idle_add(signal, "NotificationClosed", numero, int(m.get("raison", 2)) if m.get("raison") in (1, 2, 3) else 2)
    GLib.idle_add(boucle.quit)


def main():
    try:                                        # les images d'une session précédente
        for f in os.listdir(IMAGES):
            if f.endswith(".png"):
                os.unlink(os.path.join(IMAGES, f))
    except OSError:
        pass
    connexion = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    etat["connexion"] = connexion
    for interface in INTERFACE:
        connexion.register_object(CHEMIN, interface, appel, propriete, None)
    connexion.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", "/org/freedesktop/DBus",
                               None, Gio.DBusSignalFlags.NONE, parti)
    # Sans « autoriser le remplacement » : le bureau de KDE ne peut pas reprendre le nom. S'il le tient déjà, on
    # attend dans la file : le nom nous revient dès qu'il le lâche.
    Gio.bus_own_name_on_connection(connexion, NOM, Gio.BusNameOwnerFlags.NONE,
                                   lambda *_: dire(t="nom", tenu=True), lambda *_: dire(t="nom", tenu=False))
    threading.Thread(target=ecouter, daemon=True).start()
    boucle.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
