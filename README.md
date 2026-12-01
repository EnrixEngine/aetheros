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

Version en cours : **0.1** (début de la feuille de route).

- **Image système** : construite automatiquement sur GitHub et publiée sur
  `ghcr.io/enrixengine/aetheros`. Testée dans une machine virtuelle : elle démarre, s'identifie
  comme « AETHERos 0.1 », et contient l'outil de compatibilité, l'association des `.exe`,
  la configuration de Firefox et le logo. Détails dans `distro/README.md`.
- **exedoctor** (outil de compatibilité Windows) : analyse du système et du programme, choix et
  téléchargement vérifié de Proton, lancement dans un environnement isolé, fenêtre de confirmation,
  ajout au menu des applications des programmes installés.
- **Vérifié en machine virtuelle** : programmes en ligne de commande ; ouverture d'un `.exe` depuis
  l'explorateur de fichiers ; installation complète de Notepad++ puis lancement du programme
  installé ; les six extensions Firefox installées et actives au premier démarrage du navigateur.
- **Pas encore testé** : jeux (la machine virtuelle n'a pas de carte graphique), installation des
  dépendances Windows, fichiers `.msi`.
- **Limites connues** : à l'ouverture d'un `.exe`, l'explorateur de fichiers affiche sa propre
  confirmation avant celle d'exedoctor (deux fenêtres) ; la fenêtre d'exedoctor est encore une
  boîte de dialogue en texte brut, pas l'interface définitive.
- **Pas encore fait** : habillage du système (démarrage, thème, fond d'écran), magasin, module
  sécurité, installateur et ISO, et le reste de `docs/OBJECTIFS.md`.

## Essayer

Sur un Bazzite existant :

```
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/enrixengine/aetheros:latest
```

## Licence

Code sous licence GPL version 3 (voir `LICENSE`). Projet gratuit, sans compte, sans télémétrie.
