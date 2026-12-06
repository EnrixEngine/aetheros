#!/usr/bin/python3
"""Fenêtre de connexion au compte d'un lanceur (Ubisoft Connect, EA App), ouverte par la bibliothèque des jeux.

    aetheros_compte.py <lanceur>

Elle montre la vraie page de connexion de l'éditeur, dans une vue web sans mémoire (rien n'est gardé de la
navigation elle-même). AetherOS ne lit ni ne garde ce qui est tapé : il attend que la page ait fini, puis garde
la session qu'elle a obtenue (voir comptes.py), et la fenêtre se ferme.

  Ubisoft : la page range son ticket chez elle (localStorage, PRODloginData) ; on le lit quand il y est.
  EA      : la connexion pose des cookies ; quand la page revient sur ea.com, on demande un jeton avec eux.
  Battle.net : une fois la page du compte atteinte, la fenêtre lit elle-même la liste des jeux (deux adresses
            de la page du compte), puis se ferme. Ses cookies restent dans le dossier du compte (comme dans un
            navigateur) : « Actualiser » rouvre la fenêtre, qui relit la liste sans rien redemander.

C'est un programme à part pour que le Magasin ne charge pas le moteur web (lourd) tant qu'on n'en a pas besoin.
Code de sortie : 0 connecté, 1 fenêtre fermée sans connexion, 2 mauvais appel, 3 moteur web absent.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def _commun():
    for relatif in ("../commun", "../../commun"):
        dossier = os.path.normpath(os.path.join(HERE, relatif))
        if os.path.isdir(os.path.join(dossier, "AetherOS")):
            return dossier
    return "/usr/share/aetheros/commun"


COMMUN = _commun()
sys.path.insert(0, COMMUN)
sys.path.insert(0, HERE)
import comptes  # noqa: E402

LIRE_UBISOFT = ('(function () { try { return JSON.stringify([localStorage.getItem("PRODloginData"), '
                'localStorage.getItem("PRODrememberMe"), localStorage.getItem("PRODlastProfile")]) } '
                'catch (e) { return "" } })()')
EDITEURS = {"ubisoft": "Ubisoft", "eaapp": "Electronic Arts", "battlenet": "Blizzard"}


def moteur_present():
    """Vrai quand la vue web de Qt est installée (sans la charger dans le programme qui demande)."""
    import importlib.util
    try:
        return all(importlib.util.find_spec(m) is not None for m in ("PySide6.QtWebEngineQuick", "PySide6.QtWebEngineCore"))
    except (ImportError, ValueError):
        return False


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) != 2 or argv[1] not in comptes.LANCEURS:
        print("usage : aetheros_compte.py ubisoft|eaapp|battlenet", file=sys.stderr)
        return 2
    lanceur = argv[1]
    try:
        from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
        from PySide6.QtGui import QGuiApplication, QIcon
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtWebEngineQuick import QQuickWebEngineProfile, QtWebEngineQuick
    except ImportError as err:
        print(f"moteur web absent : {err}", file=sys.stderr)
        return 3
    from aetheros_commun import fond_image, regler_moteur

    class Connexion(QObject):
        etatChanged = Signal()
        naviguer = Signal(str)          # la fenêtre doit aller à cette adresse
        _fini = Signal(bool)

        def __init__(self, profil):
            super().__init__()
            self._profil = profil
            self._etat = "page"             # page (on attend la personne), lecture (on lit la liste des jeux), fini
            self._lectures = list(comptes.LANCEURS[lanceur].get("lectures") or ())
            self._a_lire, self._textes = [], {}
            self._tentatives = 0            # lectures essayées ; la première peut se faire d'entrée (déjà connecté)
            self._vu_autre = False          # une autre page que l'accueil du compte a été vue (celle de connexion)
            self._vus = None                # ce que la page avait rangé à la dernière lecture (pour le journal)
            self._cookies = {}              # (nom, domaine, chemin) -> cookie, pour EA
            self._essai = 0.0               # dernier essai de jeton EA
            self._en_cours = False
            self._fini.connect(self._terminer)
            if lanceur == "eaapp":
                magasin = profil.cookieStore()
                magasin.cookieAdded.connect(self._cookie)
                magasin.cookieRemoved.connect(self._cookie_retire)
            try:
                sortie = subprocess.run(["kreadconfig6", "--group", "General", "--key", "ColorScheme"],
                                        capture_output=True, text=True, timeout=5).stdout
            except (OSError, subprocess.SubprocessError):
                sortie = ""
            self._sombre = "clair" not in sortie.lower()

        # --- ce que la fenêtre affiche
        @Property(str, constant=True)
        def nom(self):
            return comptes.LANCEURS[lanceur]["nom"]

        @Property(str, constant=True)
        def editeur(self):
            return EDITEURS.get(lanceur, comptes.LANCEURS[lanceur]["nom"])

        @Property(str, constant=True)
        def adresse(self):
            return comptes.LANCEURS[lanceur]["connexion"]

        @Property(bool, constant=True)
        def dark(self):
            return self._sombre

        @Property(str, constant=True)
        def fond(self):
            chemin = fond_image(self._sombre)
            return QUrl.fromLocalFile(chemin).toString() if chemin else ""

        @Property(str, notify=etatChanged)
        def etat(self):
            return self._etat

        @Property(str, constant=True)
        def lecture(self):
            """Ce que la fenêtre demande à la page, chaque seconde, quand elle est chez l'éditeur ; vide : rien."""
            return LIRE_UBISOFT if lanceur == "ubisoft" else ""

        @Slot(str, result=bool)
        def chezEditeur(self, adresse):
            """Vrai sur les pages où la session peut se lire (l'adresse de la page de connexion et de son retour)."""
            return QUrl(adresse).host() in comptes.LANCEURS[lanceur]["hotes"]

        # --- Ubisoft : la page a rangé son ticket
        @Slot(str)
        def lu(self, texte):
            if self._etat != "page" or lanceur != "ubisoft":
                return
            try:
                valeurs = json.loads(texte)
            except (TypeError, ValueError):
                return
            valeurs = valeurs if isinstance(valeurs, list) else []
            # journal : les noms des champs que la page a rangés (jamais leurs valeurs), quand ils changent
            champs = []
            for v in valeurs:
                try:
                    lu = json.loads(v) if isinstance(v, str) else None
                except ValueError:
                    lu = None
                champs.append(sorted(k for k, w in lu.items() if w not in (None, "")) if isinstance(lu, dict) else None)
            if champs != self._vus:
                self._vus = champs
                comptes.noter(f"fenêtre ubisoft : la page a rangé {champs}")
            sess = comptes.ubisoft_depuis_page(valeurs)
            if sess:
                comptes.garder(lanceur, sess)
                self._terminer(True)

        # --- EA : les cookies de la connexion, puis un jeton
        def _cookie(self, c):
            domaine = c.domain()
            if not domaine.lstrip(".").endswith("ea.com"):
                return
            fin = c.expirationDate()
            self._cookies[(bytes(c.name()), domaine, c.path())] = {
                "nom": bytes(c.name()).decode("latin-1"), "valeur": bytes(c.value()).decode("latin-1"),
                "domaine": domaine, "chemin": c.path(), "expire": fin.toSecsSinceEpoch() if fin.isValid() else 0}

        def _cookie_retire(self, c):
            self._cookies.pop((bytes(c.name()), c.domain(), c.path()), None)

        @Slot(str)
        def pageChargee(self, adresse):
            """Une page vient de finir de se charger. Pour EA, de retour sur ea.com : la connexion est peut-être
            faite, on le sait en demandant un jeton (hors du fil de l'affichage)."""
            comptes.noter(f"fenêtre {lanceur} : page {comptes.sans_parametres(adresse)}")
            if self._lectures and self._etat == "page":
                self._peut_etre_connecte(adresse)
                return
            if lanceur != "eaapp" or self._etat != "page" or self._en_cours or not self.chezEditeur(adresse):
                return
            if time.monotonic() - self._essai < 2 or not self._cookies:
                return
            self._essai, self._en_cours = time.monotonic(), True
            sess = {"cookies": list(self._cookies.values())}
            comptes.noter("fenêtre eaapp : cookies " + ", ".join(sorted({f"{c['nom']}@{c['domaine']}" for c in sess["cookies"]})))

            def demander():
                try:
                    comptes.ea_jeton(sess)
                    comptes.garder(lanceur, sess)
                    self._fini.emit(True)
                except (comptes.Expiree, comptes.Injoignable, OSError) as err:
                    comptes.noter(f"fenêtre eaapp : pas de jeton ({type(err).__name__} {err})")
                    self._fini.emit(False)          # pas encore connecté : la personne continue sur la page
            threading.Thread(target=demander, daemon=True).start()

        # --- Battle.net : la page du compte donne elle-même la liste des jeux
        def _peut_etre_connecte(self, adresse):
            """Arrivé sur l'accueil du compte, la connexion est sans doute faite : on va lire la liste. D'entrée
            (cookies gardés d'une autre fois) on essaie une fois ; ensuite seulement après être passé par la
            page de connexion, pour ne pas tourner en rond."""
            url = QUrl(adresse)
            if not self.chezEditeur(adresse) or (url.path() or "/") not in comptes.LANCEURS[lanceur]["accueils"]:
                self._vu_autre = True
                return
            if self._tentatives and not self._vu_autre:
                return
            self._tentatives += 1
            self._vu_autre = False
            self._a_lire, self._textes = list(self._lectures), {}
            self._etat = "lecture"
            self.etatChanged.emit()
            self.naviguer.emit(self._a_lire[0])

        @Slot(str, str)
        def texte(self, adresse, contenu):
            """Le texte d'une page que la fenêtre vient de lire pour nous."""
            if self._etat != "lecture" or not self._a_lire:
                return
            if comptes.sans_parametres(adresse) != self._a_lire[0]:
                # on a été renvoyé ailleurs (la page de connexion) : pas connecté, la personne continue là
                comptes.noter(f"fenêtre {lanceur} : renvoyé vers {comptes.sans_parametres(adresse)} au lieu de la liste")
                self._etat, self._vu_autre = "page", True
                self.etatChanged.emit()
                return
            self._textes[self._a_lire.pop(0)] = contenu
            if self._a_lire:
                self.naviguer.emit(self._a_lire[0])
                return
            try:
                jeux = comptes.battlenet_depuis_pages(self._textes)
            except (ValueError, TypeError, KeyError):
                # pas la liste : pas connecté. On renvoie vers la connexion et on attend la personne.
                comptes.noter(f"fenêtre {lanceur} : pas encore la liste des jeux, retour à la connexion")
                self._etat = "page"
                self.etatChanged.emit()
                self.naviguer.emit(comptes.LANCEURS[lanceur]["reconnexion"])
                return
            comptes.garder(lanceur, {"web": True, "quand": int(time.time())})
            comptes.garder_jeux(lanceur, jeux)
            self._terminer(True)

        def _terminer(self, reussi):
            self._en_cours = False
            if reussi and self._etat in ("page", "lecture"):
                comptes.noter(f"fenêtre {lanceur} : connecté, session gardée")
                self._etat = "fini"
                self.etatChanged.emit()
                QTimer.singleShot(900, lambda: QGuiApplication.exit(0))

    comptes.noter(f"fenêtre {lanceur} : ouverte")
    QtWebEngineQuick.initialize()
    app = QGuiApplication(argv[:1])
    app.setApplicationName("Jeux")
    app.setDesktopFileName("aetheros-jeux")         # même décor de fenêtre et même icône que la bibliothèque
    app.setWindowIcon(QIcon.fromTheme("aetheros-jeux", QIcon.fromTheme("applications-games")))
    profil = QQuickWebEngineProfile()
    if comptes.LANCEURS[lanceur].get("lectures"):
        # la liste se relit par la page du compte : ses cookies sont gardés, dans le dossier du compte
        dossier = os.path.join(comptes.DOSSIER, lanceur, "navigateur")
        os.makedirs(dossier, mode=0o700, exist_ok=True)
        for d in (comptes.DOSSIER, os.path.dirname(dossier), dossier):
            os.chmod(d, 0o700)
        profil.setStorageName("aetheros-" + lanceur)
        profil.setOffTheRecord(False)           # un profil neuf est sans mémoire, même une fois nommé
        profil.setPersistentStoragePath(dossier)
        profil.setCachePath(os.path.join(os.path.expanduser("~/.cache/aetheros/comptes"), lanceur))
        profil.setPersistentCookiesPolicy(QQuickWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    else:
        profil.setOffTheRecord(True)
    # la page doit voir un navigateur ordinaire, pas un moteur embarqué qu'elle pourrait refuser
    profil.setHttpUserAgent(re.sub(r"\s*QtWebEngine/\S+", "", profil.httpUserAgent()))
    profil.setHttpAcceptLanguage("fr-FR,fr;q=0.9,en;q=0.6")
    connexion = Connexion(profil)
    engine = QQmlApplicationEngine()
    # une fenêtre qui ne se charge pas : la raison va au journal (ce sont les messages de notre QML, pas ceux des pages)
    engine.warnings.connect(lambda messages: [comptes.noter(f"fenêtre {lanceur} : {m.toString()}") for m in messages[:5]])
    engine.addImportPath(COMMUN)
    regler_moteur(engine)
    engine.rootContext().setContextProperty("backend", connexion)
    engine.rootContext().setContextProperty("profilWeb", profil)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Compte.qml")))
    if not engine.rootObjects():
        comptes.noter(f"fenêtre {lanceur} : Compte.qml ne s'est pas chargé")
        return 3
    code = app.exec()
    del engine
    if connexion.etat != "fini":
        comptes.noter(f"fenêtre {lanceur} : fermée sans connexion")
    return 0 if connexion.etat == "fini" else (code or 1)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:        # une panne inattendue : la raison au journal, et le Magasin dit que la fenêtre ne s'est pas ouverte
        comptes.noter(f"fenêtre : erreur {type(err).__name__} : {err}")
        sys.exit(3)
