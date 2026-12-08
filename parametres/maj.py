"""Avancement d'une mise à jour du système, lu dans ce que rpm-ostree écrit au fil de l'eau.

rpm-ostree n'annonce qu'un début et une fin par couche de la nouvelle version :

    ostree chunk layers needed: 12 (1.3 GB)
    custom layers needed: 2 (412.7 MB)
    [5/14] Fetching ostree chunk sha256:494771edcc5 (89.2 MB)...done

Une mise à jour d'AetherOS tient souvent en une ou deux grosses couches : avec ces seules lignes, la
barre restait à 0 % pendant tout le téléchargement. Entre le début et la fin d'une couche, on suit
donc ce que les cartes réseau ont reçu depuis son début, sans jamais dépasser son poids annoncé (un
autre téléchargement en cours peut faire avancer la barre trop vite dans une couche, pas au-delà).

Le pourcentage est celui de toute la mise à jour, partagé d'après le temps : la préparation de la
version (dont rpm-ostree ne dit rien) dure environ une minute quelle que soit la connexion, le
téléchargement ce que la vitesse mesurée laisse prévoir. Avec une connexion rapide, la barre ne file
donc pas à 90 % en quinze secondes pour y rester une minute.

Le service de rpm-ostree écrit les poids dans la langue du système, pas dans celle qu'on lui demande :
« (489,1 Mo) » sur un système en français, « (489.1 MB) » en anglais. On lit les deux.

    a = Avancement()
    a.ligne(texte, recu, quand)     une ligne de rpm-ostree
    a.point(recu, quand)            (titre, part de 0 à 1 ou -1 si inconnue, détail, rythme)
"""
import math
import os
import re

TELECHARGEMENT = (0.10, 0.90)   # part de la barre donnée au téléchargement : jamais moins, jamais plus
SEUIL_MUET = 30 * 1024 ** 2  # reçu sans rien d'annoncé : au-delà, on parle de téléchargement
PREPARATION = 70.0          # secondes que dure d'ordinaire la préparation (68 s mesurées sur un SSD NVMe)

# « [5/26] Fetching ostree chunk 494771edcc5 (89.2 MB)... done » : une couche de la nouvelle version.
POIDS = r"\(([\d.,]+)\s*([kKMGT]?)(?:i?B|o|bytes?|octets?)\)"
COUCHE = re.compile(r"\[(\d+)/(\d+)\] Fetching [^(]*" + POIDS)


def octets(nombre, unite):
    """« 1.7 », « G » → octets. Les tailles de rpm-ostree sont en puissances de 1000."""
    try:
        return int(float(nombre.replace(",", ".")) * 1000 ** " kMGT".index((unite or " ").replace("K", "k")))
    except ValueError:
        return 0


def poids_rond(n):
    """Un poids de téléchargement sans chiffres inutiles : « 382 Mo », « 1,2 Go »."""
    return f"{n / 1024 ** 2:.0f} Mo" if n < 1024 ** 3 else f"{n / 1024 ** 3:.1f} Go".replace(".", ",")


def poids_annonce(ligne):
    """Le poids à télécharger qu'annonce une ligne de rpm-ostree (« … layers needed: 12 (1.3 GB) »),
    en octets ; 0 si la ligne n'en dit rien."""
    m = re.search(r"needed: \d+ " + POIDS, ligne)
    return octets(m.group(1), m.group(2)) if m else 0


def vitesse_ronde(par_seconde):
    """« 12,4 Mo/s », « 850 ko/s »."""
    if par_seconde >= 1024 ** 2:
        return f"{par_seconde / 1024 ** 2:.1f} Mo/s".replace(".", ",")
    return f"{par_seconde / 1024:.0f} ko/s"


def temps_restant(secondes):
    """« moins d'une minute », « environ 3 min », « environ 1 h 10 »."""
    if secondes < 55:
        return "moins d'une minute"
    minutes = int(round(secondes / 60))
    if minutes < 60:
        return f"environ {minutes} min"
    return f"environ {minutes // 60} h {minutes % 60:02d}"


def recu_reseau(racine="/sys/class/net"):
    """Les octets reçus par les cartes réseau depuis le démarrage, ou None si on ne peut pas le lire.
    Seulement les vraies cartes (celles qui ont un matériel derrière) : un VPN compterait deux fois."""
    def lu(nom):
        try:
            with open(f"{racine}/{nom}/statistics/rx_bytes", encoding="ascii") as f:
                return int(f.read())
        except (OSError, ValueError):
            return None
    try:
        noms = [n for n in os.listdir(racine) if n != "lo"]
    except OSError:
        return None
    vraies = [n for n in noms if os.path.exists(f"{racine}/{n}/device")]
    valeurs = [v for v in map(lu, vraies or noms) if v is not None]
    return sum(valeurs) if valeurs else None


class Avancement:
    def __init__(self):
        self.etape = "recherche"        # recherche, telechargement, preparation
        self.annonce = 0                # octets annoncés avant les couches
        self.couches = {}               # rang → octets
        self.finies = set()
        self.rang = None                # la couche en cours
        self.depart = None              # compteur réseau au début de la couche en cours
        self.rien = False               # « No upgrade available »
        self.derniere = ""              # dernière ligne qui n'est pas une couche (le motif d'une erreur)
        self.mesures = []               # (quand, octets reçus) des dernières secondes, pour la vitesse
        self.debut_preparation = None
        self.debut_telechargement = None    # quand la première couche a commencé
        self.partage = TELECHARGEMENT[0]    # part de la barre donnée au téléchargement, revue avec la vitesse
        self.base = None                # où en était la barre quand la préparation a commencé
        self.haut = 0.0                 # la barre ne recule jamais
        self.premier = None             # compteur réseau au premier point, tant que rien n'est annoncé

    def ligne(self, ligne, recu=None, quand=0.0):
        self.rien = self.rien or "No upgrade available" in ligne
        self.annonce += poids_annonce(ligne)
        couche = COUCHE.search(ligne)
        if couche:
            rang, combien = int(couche.group(1)), int(couche.group(2))
            if self.debut_telechargement is None:
                self.debut_telechargement = quand
            if rang != self.rang:
                # les couches arrivent l'une après l'autre : celles d'avant sont là
                self.finies.update(self.couches)
                self.rang, self.depart = rang, recu
            self.couches[rang] = octets(couche.group(3), couche.group(4))
            if ligne.endswith("done"):
                self.finies.add(rang)
            self.etape = "telechargement"
            if len(self.finies) >= combien and rang in self.finies:
                self._preparer(quand)
            return
        self.derniere = ligne
        if ligne.startswith(("Importing", "Receiving", "Storing")) or "layers needed" in ligne:
            if self.etape == "recherche":
                self.etape = "telechargement"
        elif ligne.startswith(("Staging", "Writing", "Checking out")) or self.rang in self.finies:
            # rpm-ostree ne dit rien d'autre entre deux couches : une autre ligne après une couche
            # finie, c'est que tout est reçu
            self._preparer(quand)

    def _preparer(self, quand):
        if self.etape != "preparation":
            self.etape, self.debut_preparation = "preparation", quand

    def _part(self, part):
        self.haut = max(self.haut, part)
        return self.haut

    def point(self, recu=None, quand=0.0):
        """Où en est la mise à jour : (titre, part de 0 à 1 ou -1, détail, rythme)."""
        if self.etape == "recherche" or (self.etape == "telechargement" and not max(self.annonce, sum(self.couches.values()))):
            # Rien d'annoncé (ou des lignes que nous ne savons pas lire) : si le réseau reçoit beaucoup,
            # c'est le téléchargement. Sans le poids total, pas de pourcentage, mais on dit ce qui arrive.
            if recu is not None:
                if self.premier is None:
                    self.premier = recu
                arrive = max(0, recu - self.premier)
                if arrive >= SEUIL_MUET:
                    self.mesures = [(t, o) for t, o in self.mesures if quand - t <= 8.0] + [(quand, arrive)]
                    (t0, o0) = self.mesures[0]
                    rythme = vitesse_ronde((arrive - o0) / (quand - t0)) if quand - t0 >= 2.0 and arrive > o0 else ""
                    return "Téléchargement de la nouvelle version", -1.0, f"{poids_rond(arrive)} reçus", rythme
            if self.etape == "recherche":
                return "Recherche d'une nouvelle version", -1.0, "", ""
        if self.etape == "preparation":
            passe = max(0.0, quand - (self.debut_preparation or quand))
            if self.base is None:
                self.base = max(self.haut, TELECHARGEMENT[0])
            # régulière pendant la durée habituelle, puis de plus en plus lente : jamais 100 % avant la fin
            if passe < PREPARATION:
                avance = 0.9 * passe / PREPARATION
            else:
                avance = 0.9 + 0.09 * (1 - math.exp(-(passe - PREPARATION) / PREPARATION))
            reste = temps_restant(PREPARATION - passe) if passe < PREPARATION else ""
            return ("Préparation de la nouvelle version", self._part(self.base + (1 - self.base) * avance),
                    "Téléchargement terminé", reste)
        titre = "Téléchargement de la nouvelle version"
        total = max(self.annonce, sum(self.couches.values()))
        if not total:
            return titre, -1.0, "", ""
        fait = sum(o for r, o in self.couches.items() if r in self.finies)
        if self.rang is not None and self.rang not in self.finies and recu is not None and self.depart is not None:
            fait += min(int(self.couches[self.rang] * 0.98), max(0, recu - self.depart))
        fait = min(fait, total)
        self.mesures = [(t, o) for t, o in self.mesures if quand - t <= 8.0] + [(quand, fait)]
        rythme = ""
        (t0, o0) = self.mesures[0]
        if quand - t0 >= 2.0 and fait > o0:
            vitesse = (fait - o0) / (quand - t0)
            rythme = f"{vitesse_ronde(vitesse)} · {temps_restant((total - fait) / vitesse + PREPARATION)}"
        # le partage de la barre, d'après la vitesse depuis le début du téléchargement
        depuis = quand - (self.debut_telechargement if self.debut_telechargement is not None else quand)
        if depuis >= 2.0 and fait > 0:
            duree = depuis * total / fait
            self.partage = min(TELECHARGEMENT[1], max(TELECHARGEMENT[0], duree / (duree + PREPARATION)))
        return titre, self._part(self.partage * fait / total), f"{poids_rond(fait)} sur {poids_rond(total)}", rythme
