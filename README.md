# AetherOS

Une distribution Linux orientée jeu, pensée pour les utilisateurs de Windows :
compatibilité maximale avec les `.exe` / `.msi`, interface épurée et entièrement
personnalisable, sécurité qui prévient sans restreindre, installation simple.

## Organisation du dossier

| Dossier | Contenu |
|---|---|
| `docs/` | Documents du projet. `OBJECTIFS.md` : vision, objectifs validés, feuille de route. |
| `exedoctor/` | L'outil de compatibilité : analyse un `.exe` avant lancement, propose et applique la bonne configuration. |
| `branding/` | Logo AetherOS en SVG : symbole, icône, logo complet, versions fond clair et une couleur. `apercu.png` montre le rendu. |
| `distro/` | Définition de l'OS (image, paquets, réglages système) et de l'ISO d'installation (`distro/live/`). |
| `migration/` | Outils à lancer sous Windows pour passer à AetherOS sans clé USB en gardant ses dossiers. |
| `parametres/` | L'application Paramètres d'AetherOS. |
| `magasin/` | Le magasin : lanceurs de jeux, applications Flathub, programmes Windows installés. |

## État actuel

Version en cours : **0.1** (début de la feuille de route).

- **Image système** : construite automatiquement sur GitHub et publiée sur
  `ghcr.io/enrixengine/aetheros`. Détails dans `distro/README.md`.
- **exedoctor** (outil de compatibilité Windows) : analyse du système et du programme, choix et
  téléchargement vérifié de Proton, lancement dans un environnement isolé, ajout au menu des
  applications des programmes installés. Fenêtre « Compatibilité » conforme à la direction
  visuelle : identité du programme, estimation, verdict, lignes Carte graphique / Moteur /
  Dépendances / Sécurité, volet Détails.
- **Interface** (cible : `branding/direction-visuelle.png`) : une seule barre flottante très arrondie
  (menu, applications, lecteur de musique, réseau / son / batterie / notifications, heure et date,
  paramètres) ; lecteur de musique maison (pochette et pause dans la barre, carte en verre au clic avec
  progression en vague cyan) ; application Paramètres maison (`parametres/`) ; thème clair complet ;
  explorateur de fichiers façon Windows ; fond d'écran, couleurs AETHER, police Inter ; écran de
  démarrage (Plymouth) et de chargement de session avec le logo à l'atome.
- **Sécurité** qui prévient sans bloquer : antivirus ClamAV et vérification de la signature à
  l'ouverture d'un programme Windows, réputation en ligne par empreinte, pare-feu (appareil invisible
  hors réseau de confiance, alertes), détection des anti-triche incompatibles et bouton « Redémarrer
  sous Windows ».
- **Installation** : ISO avec session d'essai et installateur (Anaconda, en français), Secure Boot,
  langue et clavier reportés, applications de base installées au premier démarrage. Guide :
  `docs/INSTALLATION.md`.
- **Passage depuis Windows** (`migration/`) : analyse du PC, préparation sans clé USB, écran de rappel
  dans l'installateur, import des dossiers et réinstallation des logiciels reconnus au premier démarrage.
- **Magasin** (`magasin/`) : lanceurs de jeux en un clic (Steam, Heroic, Lutris en natif ; Battle.net,
  EA App, Ubisoft Connect, Rockstar par l'outil de compatibilité), applications Flathub avec sélection
  et recherche, « Mes programmes » (lancer, réanalyser, réparer, changer de Proton, retirer).
  Compatibilité calculée pour ce PC sur chaque fiche.
- **Diagnostic après plantage** (exedoctor) : journal de chaque lancement, explication en français,
  nouvel essai automatique avec une autre configuration, mémorisation de celle qui marche, liens
  ProtonDB / PCGamingWiki / WineHQ.
- **Rapport d'essai** : menu « Rapport d'essai », un fichier texte sur le bureau, rien n'est envoyé.
- **Vérifié en machine virtuelle** : `.exe` et `.msi` (Notepad++, 7-Zip), extensions Firefox,
  installation depuis l'ISO sur disque vierge, pare-feu, import des dossiers depuis une fausse
  partition Windows.
- **Pas encore essayé** : jeux (la machine virtuelle n'a pas de carte graphique), installation à
  côté d'un vrai Windows, Secure Boot sur un vrai PC, préparation réelle sous Windows, le lecteur de
  musique et la nouvelle barre.
- **Pas encore fait** : installateur à l'apparence d'AetherOS, bac à sable, gestionnaire de thèmes, et le reste de `docs/OBJECTIFS.md`.

Captures d'écran : `docs/captures/`.

## Essayer

Sur un Bazzite existant :

```
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/enrixengine/aetheros:latest
```

## Licence

Code sous licence GPL version 3 (voir `LICENSE`). Projet gratuit, sans compte, sans télémétrie.
