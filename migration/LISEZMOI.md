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

- Validé de bout en bout dans une machine virtuelle Windows 11 (VirtualBox, UEFI), avec et sans Secure
  Boot : analyse, simulation, préparation réelle (réduction, écriture, entrée de démarrage), démarrage
  de l'installateur depuis le disque, installation à côté de Windows, import des dossiers et reprise
  des logiciels reconnus, entrée Windows du menu de démarrage, « Redémarrer sous Windows », retour en
  arrière (`-Annuler`) avant comme après l'installation.
- Pas encore essayé sur un PC réel.
- Chiffrement : Windows 11 chiffre le disque tout seul dès que Secure Boot et le TPM sont actifs
  (« chiffrement de l'appareil »). `analyse.ps1` le signale et `preparer.ps1` refuse de continuer tant
  qu'il n'est pas désactivé (Paramètres, Confidentialité et sécurité, Chiffrement de l'appareil).
- Secure Boot : s'il est actif pendant l'installation, un écran bleu « MOK » demande une fois le mot de
  passe `ether` au premier redémarrage. S'il est activé seulement après l'installation, AetherOS ne
  démarre pas (clé non enregistrée) : le laisser dans l'état où il était à l'installation.
- Après l'installation, la partition de l'installateur (5 Go) reste sur le disque : `-Annuler`, lancé
  depuis Windows, la rend à Windows sans toucher à AetherOS.
- Remplacer Windows n'est pas proposé par ce chemin (l'installateur tourne depuis le disque) : il
  faut une clé USB pour effacer le disque entier.
