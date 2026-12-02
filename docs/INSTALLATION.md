# Installer AetherOS

AetherOS s'installe depuis une clé USB. La même clé permet d'essayer le système sans rien
modifier sur l'ordinateur.

## Ce qu'il faut

- Un PC 64 bits (Intel ou AMD) démarrant en UEFI, avec 8 Go de mémoire et 64 Go de disque libres.
- Une clé USB de 8 Go ou plus (son contenu sera effacé).
- **Une connexion à Internet pendant l'installation** : la clé contient l'installateur, le système
  lui-même (environ 6 Go) est téléchargé à ce moment-là, toujours dans sa dernière version.
- Une sauvegarde de vos fichiers importants, comme avant toute installation de système.

## 1. Préparer la clé

L'ISO se construit sur GitHub (Actions > « Construire l'ISO d'installation » > Run workflow) et se
récupère dans les fichiers produits par l'exécution, avec son empreinte `.sha256`.

Depuis Windows, écrire l'ISO sur la clé avec Rufus (mode image DD) ou balenaEtcher.
Depuis Linux : `sudo dd if=aetheros-AAAAMMJJ.iso of=/dev/sdX bs=4M status=progress oflag=sync`.

## 2. Démarrer sur la clé

Brancher la clé, redémarrer et ouvrir le menu de démarrage de la carte mère (souvent F12, F11,
F8 ou Échap). Choisir la clé, puis « AetherOS : essayer ou installer ». Si l'écran reste noir,
redémarrer et choisir « affichage de secours ».

Le bureau AetherOS apparaît au bout d'une à deux minutes et l'installateur s'ouvre tout seul.
Le fermer permet d'essayer le système ; l'icône du bureau le rouvre.

## 3. Installer

L'installateur pose six questions : langue et clavier, date et heure, disque, chiffrement,
compte, puis un récapitulatif. Rien n'est écrit sur le disque avant le dernier bouton.

- **Disque vide ou à effacer** : « Utiliser le disque tout entier ». Si le disque contient déjà
  quelque chose, une case de confirmation est exigée.
- **À côté de Windows** : « Partager le disque avec d'autres systèmes d'exploitation ».
  L'installateur propose de réduire une partition pour faire de la place.
  Avant cela, depuis Windows : désactiver BitLocker sur le disque concerné (un disque chiffré ne
  peut pas être réduit ; l'installateur le signale) et désactiver le démarrage rapide.
- **Compte** : le compte créé est administrateur. Le mot de passe peut rester vide.

L'installation dure de dix à trente minutes selon la connexion. À la fin, redémarrer et retirer la clé.

## 4. Premier démarrage

Si Secure Boot est actif, un écran bleu « MOK management » apparaît une seule fois : choisir
« Enroll MOK », « Continue », « Yes », saisir le mot de passe `aetheros`, puis « Reboot ».
Cette étape autorise le noyau d'AetherOS sur cette carte mère.

Le navigateur et les applications de base (visionneuses, calculatrice, outils de jeu) se
téléchargent tout seuls dans les minutes qui suivent le premier démarrage ; l'icône du navigateur
est déjà dans la barre et devient utilisable dès la fin de son installation.

À la première connexion, une notification demande si le réseau est un réseau de confiance (celui de
la maison) ou un réseau public. Sur un réseau public, ou sans réponse, l'ordinateur reste invisible des
autres appareils ; le choix se modifie dans Paramètres > Sécurité.

Les mises à jour arrivent ensuite toutes seules ; Paramètres > Mises à jour indique quand un
redémarrage les applique.

## Limites connues de cette version

- L'installateur est celui de Fedora (Anaconda), en français mais pas encore à l'apparence d'AetherOS.
- L'installation hors connexion n'est pas possible.
- Le parcours complet (démarrage sur l'ISO, installation sur disque vierge, premier démarrage, compte,
  langue, clavier, applications) a été validé dans une machine virtuelle VirtualBox. L'installation à
  côté d'un vrai Windows et l'étape Secure Boot n'ont pas encore été essayées sur un PC réel.
- Dans VirtualBox, le démarrage du système installé s'est figé deux fois tout au début (écran de
  chargement immobile) ; une relance de la machine virtuelle a suffi. Cause non identifiée, à
  surveiller sur du vrai matériel.
- Le tout premier démarrage dure deux à quatre minutes (préparation du système).
