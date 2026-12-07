# Image système AetherOS

Définition de l'image du système. Elle est construite automatiquement par GitHub
(`.github/workflows/build.yml`) et publiée sur `ghcr.io/enrixengine/aetheros`.

## Principe

AetherOS est une **couche par-dessus Bazzite** (Fedora Atomic, bureau KDE). La base fournit le
noyau, les pilotes graphiques, Steam, Proton et les réglages pour le jeu. Cette couche ajoute ce qui
est propre à AetherOS. Le système est en lecture seule et se met à jour d'un bloc, avec retour en
arrière possible.

## Contenu de la v0.1

| Élément | Fichier | Effet |
|---|---|---|
| Outil de compatibilité Windows | `/usr/bin/exedoctor`, `/usr/share/aetheros/exedoctor/` | analyse et lance les programmes Windows, ajoute au menu ceux qui sont installés |
| Ouverture d'un `.exe` ou `.msi` | `aetheros-compat.desktop`, `kde-mimeapps.list`, `kiorc` | une seule fenêtre : celle de l'outil de compatibilité |
| `.exe` marqué exécutable | `binfmt.d/aetheros-exe.conf`, `/usr/libexec/aetheros-run-exe` | passe aussi par l'outil de compatibilité |
| Firefox | `policies.json`, `aetheros-firefox.conf` | sept extensions préinstallées (dont Proton Pass), télémétrie désactivée |
| Fond d'écran | `/usr/share/wallpapers/AetherOS`, `/usr/share/backgrounds/aetheros.jxl` | bureau, écran de connexion, verrouillage |
| Thème global | `look-and-feel/org.aetheros.desktop`, `color-schemes/AETHER.colors` | couleurs, écran de chargement de session, icône du menu |
| Bureau | `look-and-feel/org.aetheros.desktop/contents/layouts/` | une seule barre flottante très arrondie, centrée : menu, applications, lecteur de musique, réseau / son / batterie / notifications, heure et date, paramètres |
| Lecteur de musique | `/usr/share/plasma/plasmoids/org.aetheros.musique`, `/usr/libexec/aetheros-lancer` | pochette et pause dans la barre pendant l'écoute (n'importe quel lecteur MPRIS) ; carte en verre au clic : raccourcis, titre, artiste, précédent / lecture / suivant, progression en vague cyan |
| Rapport d'essai | `/usr/bin/aetheros-rapport`, `aetheros-rapport.desktop` | fichier texte sur le bureau avec matériel, démarrage, installation, import, applications et erreurs ; rien n'est envoyé |
| Reprise de Windows | `aetheros-import`, `aetheros-import.service`, `aetheros-import-avis`, `aetheros-applications` | au premier démarrage : copie des dossiers choisis depuis la partition Windows (lecture seule), installation des logiciels reconnus ; choix déposés par l'installateur (`distro/live/src/aetheros-rappel`) |
| Paramètres | `/usr/bin/aetheros-parametres`, `/usr/share/aetheros/parametres/` | fenêtre unique pour les réglages courants ; « Réglages avancés » ouvre le module KDE correspondant |
| Thème clair | `color-schemes/AETHERClair.colors`, `icons/AETHER-clair`, `desktoptheme/AETHER-clair`, `look-and-feel/org.aetheros.desktop.clair`, `wallpapers/AetherOS-clair` | généré par `distro/outils/theme_clair.py` et `theme_plasma.py` ; se choisit dans Paramètres > Apparence |
| Téléphone en Bluetooth | `/usr/share/wireplumber/wireplumber.conf.d/60-aetheros-telephone.conf` | le PC reçoit la musique et les appels du téléphone (rôles A2DP et mains-libres) ; non testé sur matériel réel |
| Appels du téléphone | `/usr/libexec/aetheros-appels`, `/etc/xdg/autostart/aetheros-appels.desktop` | notification d'appel avec Décrocher / Refuser / Raccrocher (service `org.pipewire.Telephony`), bascule du téléphone en mode appel le temps de la conversation ; `--essai` affiche un faux appel |
| Sécurité | `clamav`, `clamav-freshclam.service`, `osslsigncode`, `/usr/lib/tmpfiles.d/aetheros-clamav.conf` | exedoctor vérifie la signature puis lance l'antivirus en arrière-plan ; résultats mémorisés dans `~/.local/state/aetheros/securite.json` ; réglage dans `~/.config/aetheros/securite.json` |
| Double démarrage | `/usr/libexec/aetheros-windows`, `polkit-1/actions/org.aetheros.windows.policy`, `aetheros-windows.desktop` | démarre Windows une seule fois (UEFI BootNext) puis redémarre, sans mot de passe pour la session ouverte ; proposé dans Paramètres > Système et dans la fenêtre de compatibilité quand un anti-triche bloque |
| Retour depuis Windows | `/usr/share/aetheros/windows/Revenir sur AetherOS.cmd` (généré par `distro/outils/retour_windows.py`) | à poser sur le bureau de Windows : démarre AetherOS une seule fois (`bcdedit ... bootsequence`) puis redémarre |
| Widgets de la barre | `/usr/share/plasma/plasmoids/org.aetheros.separateur`, `org.aetheros.reglages`, `org.aetheros.musique` | filet de séparation, bouton des paramètres, lecteur de musique |
| Panneaux | `/usr/share/plasma/desktoptheme/AETHER/` | pastilles de verre sombre, trait cyan sous l'application active |
| Icônes | `/usr/share/icons/AETHER/` | applications principales au trait ; dossiers en couleur, une teinte par type (hérite de Breeze sombre) |
| Explorateur de fichiers | `/etc/xdg/dolphinrc`, `/etc/skel/.local/share/kxmlgui5/dolphin/dolphinui.rc` | barre de commandes façon Windows, barre d'état, liste détaillée par défaut |
| Préparation de l'explorateur | `/usr/libexec/aetheros-places`, `autostart/aetheros-places.desktop` | une fois par compte : dossier personnel présenté comme « Accueil » en tuiles, colonne rangée dans l'ordre de Windows, sections Réseau, disques et périphériques amovibles visibles, Récent et Recherche masqués |
| Réseau | `kio/servicemenus/aetheros-reseau.desktop` | entrée « Connecter un lecteur réseau… » au clic droit sur les éléments réseau |
| Session sobre | `autostart/bazzite-announcement.desktop`, `/etc/skel` | plus d'annonces de la base ni de Steam à l'ouverture de session |
| Police | paquet `rsms-inter-fonts`, `/etc/xdg/kdeglobals` | Inter par défaut |
| Identité | icônes `aetheros` et `aetheros-symbol`, `/usr/share/aetheros/branding/` | logo disponible pour le système |
| Nom affiché | `/usr/lib/os-release`, `kcm-about-distrorc` | « AetherOS 0.1 (base Bazzite) » |

Paquets ajoutés à la base : `python3-pyside6` (interface Qt des outils AetherOS) et
`rsms-inter-fonts`.

Conséquence du réglage `kiorc` : l'explorateur ne demande plus confirmation avant de lancer un
script déjà marqué exécutable. Un fichier téléchargé ne l'est pas par défaut.

Extensions Firefox : uBlock Origin, SponsorBlock, Consent-O-Matic, PopUpOFF, Port Authority,
Malwarebytes Browser Guard. Elles sont installées d'office ; l'utilisateur peut les désactiver,
mais pas les supprimer (limite du mode d'installation choisi).

## Pas encore dans l'image

Écran de démarrage de la machine (Plymouth), explorateur de fichiers préconfiguré, raccourcis
clavier façon Windows, paramètres simplifiés, magasin, module sécurité, installateur maison,
ISO d'installation.

## Fichiers générés

Le thème de panneaux et les icônes de dossiers sont produits par `distro/outils/theme_plasma.py`
et `distro/outils/icones_dossiers.py`, puis versionnés. Relancer le script après une modification.

La barre d'outils de l'explorateur (`dolphinui.rc`) est copiée dans le dossier des nouveaux
comptes : un compte existant garde la sienne. Elle porte le numéro de version de Dolphin 26.08 ;
si une mise à jour de Dolphin change ce numéro, la barre d'origine revient et le fichier est à refaire.

## Organisation

- `Containerfile` : recette de l'image.
- `build_files/build.sh` : script exécuté pendant la construction.
- `system_files/` : fichiers copiés tels quels dans le système (même arborescence que `/`).

Règle : la construction n'écrit que dans `/usr` et `/etc`. `/var` n'appartient pas à l'image ;
ce qui doit s'y trouver est créé au démarrage (voir `usr/lib/tmpfiles.d/`).

## Essayer l'image sur un Bazzite existant

```
sudo rpm-ostree rebase ostree-unverified-registry:ghcr.io/enrixengine/aetheros:latest
```

Puis redémarrer. Pour revenir en arrière : `sudo rpm-ostree rollback`.
L'image n'est pas encore signée, d'où le préfixe `ostree-unverified-registry`.
