# Passer de Windows à AetherOS sans clé USB

Deux outils, à lancer sous Windows (PowerShell, fourni avec Windows) :

| Outil | Rôle | Modifie le PC |
| --- | --- | --- |
| `analyse.ps1` | Liste les logiciels installés et ce qu'ils deviennent sous AetherOS, mesure les dossiers personnels, relève ce qui gênerait l'installation. | Non |
| `preparer.ps1` | Met l'installateur sur le disque et fait redémarrer le PC dessus, une seule fois. | Oui, de façon annulable |

`catalogue.json` est la table de correspondance des logiciels. Elle est indicative : chaque ligne doit
être vérifiée avant de servir à installer quoi que ce soit automatiquement.

## Ce que fait la préparation

1. Réduit la partition de Windows de la taille de l'installateur (environ 5 Go).
2. Crée dans cet espace une partition et y écrit l'installateur, puis le relit pour vérifier.
3. Copie le chargeur de démarrage d'AetherOS (celui de l'ISO, signé) sur la partition système EFI.
4. Ajoute une entrée de démarrage jouée une seule fois.

Aucun fichier n'est effacé. Le choix de garder Windows ou de le remplacer se fait dans l'installateur.
Si l'on quitte l'installateur sans installer, le PC redémarre sous Windows.

## Essai sur un PC de test

À faire d'abord sur une machine sans données importantes. Copier le dossier `migration` et l'ISO
(avec son fichier `.sha256`) sur le PC, puis dans une console PowerShell :

    powershell -ExecutionPolicy Bypass -File analyse.ps1
    powershell -ExecutionPolicy Bypass -File preparer.ps1 -Iso aetheros-AAAAMMJJ.iso

`analyse.ps1` laisse son rapport sur le bureau (`AetherOS-analyse.json`) ; `preparer.ps1` le reprend tout
seul et le remet à l'installateur. Au démarrage de l'installateur, un écran rappelle les dossiers et les
logiciels qui seront repris, laisse décocher ce qu'on ne veut pas, et rappelle comment garder Windows.

La seconde commande ne fait que simuler : elle affiche ce qui serait fait. Pour préparer réellement,
ouvrir la console en tant qu'administrateur et ajouter `-Appliquer` (le script demande de taper OUI),
puis redémarrer. Pour revenir en arrière depuis Windows :

    powershell -ExecutionPolicy Bypass -File preparer.ps1 -Annuler

## État d'avancement

- Vérifié : l'analyse et la simulation sur un PC Windows 11 ; le démarrage de l'installateur depuis une
  partition du disque, dans une machine virtuelle, à partir d'un chargeur Linux déjà installé.
- Pas encore exécuté : la préparation réelle sous Windows (réduction, écriture, entrée de démarrage)
  et le retour en arrière ; le démarrage par le chargeur copié sur la partition EFI ; Secure Boot.
- Écrit, vérifié en machine virtuelle : l'import des dossiers au premier démarrage.
- Écrit, pas encore essayé en machine virtuelle : l'écran de rappel de l'installateur
  (`distro/live/src/aetheros-rappel`), le dépôt des choix dans le système installé, la réinstallation
  des logiciels reconnus.
- Pas encore écrit : le nettoyage de la partition de l'installateur après installation.
- Point ouvert : l'installateur tourne depuis une partition du disque qu'il installe. Remplacer Windows
  ne pourra donc pas effacer cette partition pendant l'installation ; elle devra être récupérée ensuite.
