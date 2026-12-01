# AetherOS

Une distribution Linux orientée jeu, pensée pour les utilisateurs de Windows :
compatibilité maximale avec les `.exe` / `.msi`, interface épurée et entièrement
personnalisable, sécurité qui prévient sans restreindre, installation simple.

## Organisation du dossier

| Dossier | Contenu |
|---|---|
| `docs/` | Documents du projet. `OBJECTIFS.md` : vision, objectifs validés, feuille de route. `ENVIRONNEMENT.md` : PC de développement, VM de test, emplacement des gros fichiers. |
| `exedoctor/` | L'outil de compatibilité : analyse un `.exe` avant lancement, propose et applique la bonne configuration. |
| `branding/` | Logo AetherOS en SVG : symbole, icône, logo complet, versions fond clair et une couleur. `apercu.png` montre le rendu. |
| `distro/` | Définition de l'OS (image, paquets, réglages système). Vide pour l'instant, prévu pour la v0.1. |

## État actuel

Version en cours : **0.1** (début de la feuille de route).

- **Image système** : construite automatiquement sur GitHub et publiée sur
  `ghcr.io/enrixengine/aetheros`. Détails dans `distro/README.md`.
- **exedoctor** (outil de compatibilité Windows) : analyse du système et du programme, choix et
  téléchargement vérifié de Proton, lancement dans un environnement isolé, ajout au menu des
  applications des programmes installés. Fenêtre « Compatibilité » conforme à la direction
  visuelle : identité du programme, estimation, verdict, lignes Carte graphique / Moteur /
  Dépendances / Sécurité, volet Détails.
- **Interface** (cible : `branding/direction-visuelle.png`) : barre flottante en pastille de verre
  avec icônes au trait, menu en pastille, filets de séparation et court trait cyan sous
  l'application active ; heure et date en texte seul en haut à droite ; application Paramètres maison (`parametres/` : écran,
  son, réseau, Bluetooth, thème sombre ou clair, fond d'écran, programmes Windows, mises à jour) ;
  sécurité qui prévient sans bloquer (antivirus ClamAV et vérification de la signature à l'ouverture d'un
  programme Windows, page Sécurité, détection des anti-triche incompatibles) ;
  bouton « Redémarrer sous Windows » pour les jeux dont l'anti-triche refuse Linux (double démarrage) ;
  thème clair complet (`org.aetheros.desktop.clair`) ; son et appels d'un téléphone Bluetooth sur le PC ; explorateur de fichiers façon Windows (barre de commandes, Accueil en
  tuiles, liste détaillée ailleurs, dossiers en couleur par type, réseau et disques séparés) ; fond d'écran AetherOS (bureau, connexion, verrouillage), couleurs AETHER, police Inter,
  écran de chargement de session avec le logo à l'atome.
- **Vérifié en machine virtuelle** : ouverture d'un `.exe` et d'un `.msi` depuis l'explorateur de
  fichiers avec une seule fenêtre de confirmation ; installation complète de Notepad++ (`.exe`) et
  de 7-Zip (`.msi`), raccourcis créés dans le menu, relance du programme installé ; les six
  extensions Firefox installées et actives ; habillage appliqué à un nouveau compte.
- **Pas encore testé** : jeux (la machine virtuelle n'a pas de carte graphique), installation des
  dépendances Windows.
- **Limites connues** : l'estimation de compatibilité est un calcul simple à partir des
  vérifications, pas une mesure ; la ligne Sécurité indique seulement si le programme est signé
  (pas encore d'analyse antivirus) ; l'écran de démarrage de la machine et l'assistant de premier
  lancement sont encore ceux de Bazzite ; un compte créé avant cette version garde son ancien
  habillage ; seules six applications ont une icône au trait.
- **Pas encore fait** : écran de démarrage animé, explorateur et paramètres façon Windows,
  magasin, module sécurité, installateur et ISO, et le reste de `docs/OBJECTIFS.md`.

Captures d'écran : `docs/captures/`.

## Essayer

Sur un Bazzite existant :

```
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/enrixengine/aetheros:latest
```

## Licence

Code sous licence GPL version 3 (voir `LICENSE`). Projet gratuit, sans compte, sans télémétrie.
