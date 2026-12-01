# AETHERos

Une distribution Linux orientée jeu, pensée pour les utilisateurs de Windows :
compatibilité maximale avec les `.exe` / `.msi`, interface épurée et entièrement
personnalisable, sécurité qui prévient sans restreindre, installation simple.

## Organisation du dossier

| Dossier | Contenu |
|---|---|
| `docs/` | Documents du projet. `OBJECTIFS.md` : vision, objectifs validés, feuille de route. `ENVIRONNEMENT.md` : PC de développement, VM de test, emplacement des gros fichiers. |
| `exedoctor/` | L'outil de compatibilité : analyse un `.exe` avant lancement, propose et applique la bonne configuration. |
| `branding/` | Logo AETHERos en SVG : symbole, icône, logo complet, versions fond clair et une couleur. `apercu.png` montre le rendu. |
| `distro/` | Définition de l'OS (image, paquets, réglages système). Vide pour l'instant, prévu pour la v0.1. |

## État actuel

- Objectifs et feuille de route validés (`docs/OBJECTIFS.md`).
- `exedoctor` : prototype en ligne de commande, testé sous Linux dans la VM (Bazzite 42).
  Fonctionne : analyse du système et du `.exe`, détection d'une machine virtuelle et du rendu 3D
  logiciel, téléchargement vérifié de Proton, choix d'un Proton compatible avec le lanceur umu
  installé, lancement réel d'un programme Windows en ligne de commande, remontée des erreurs.
  Pas encore testé : fenêtre graphique, programmes avec interface, installateurs, dépendances
  (winetricks), jeux (impossible dans la VM, faute de carte graphique).
- Environnement de test en place : VM VirtualBox accessible en SSH (`docs/ENVIRONNEMENT.md`).

## Prochaine étape

v0.1 : OS de base prêt pour le jeu, `exedoctor` simple, Firefox configuré,
raccourcis Windows, explorateur de fichiers préconfiguré.

## Licence

Code sous licence GPL version 3 (voir `LICENSE`). Projet gratuit, sans compte, sans télémétrie.
