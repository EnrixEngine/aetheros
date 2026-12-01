# Image système AETHERos

Définition de l'image du système. Elle est construite automatiquement par GitHub
(`.github/workflows/build.yml`) et publiée sur `ghcr.io/enrixengine/aetheros`.

## Principe

AETHERos est une **couche par-dessus Bazzite** (Fedora Atomic, bureau KDE). La base fournit le
noyau, les pilotes graphiques, Steam, Proton et les réglages pour le jeu. Cette couche ajoute ce qui
est propre à AETHERos. Le système est en lecture seule et se met à jour d'un bloc, avec retour en
arrière possible.

## Contenu de la v0.1

| Élément | Fichier | Effet |
|---|---|---|
| Outil de compatibilité Windows | `/usr/bin/exedoctor` | analyse et lance les programmes Windows, ajoute au menu ceux qui sont installés |
| Double-clic sur un `.exe` | `aetheros-compat.desktop`, `kde-mimeapps.list` | ouvre le programme avec l'outil de compatibilité |
| Firefox | `policies.json`, `aetheros-firefox.conf` | six extensions préinstallées, télémétrie désactivée |
| Identité | icône `aetheros`, `/usr/share/aetheros/branding/` | logo disponible pour le système |
| Nom affiché | `/usr/lib/os-release` | « AETHERos 0.1 (base Bazzite) » |

Extensions Firefox : uBlock Origin, SponsorBlock, Consent-O-Matic, PopUpOFF, Port Authority,
Malwarebytes Browser Guard. Elles sont installées d'office ; l'utilisateur peut les désactiver,
mais pas les supprimer (limite du mode d'installation choisi).

## Pas encore dans l'image

Écran de démarrage et thème AETHERos, fond d'écran, explorateur de fichiers préconfiguré,
raccourcis clavier façon Windows, paramètres simplifiés, magasin, module sécurité, installateur
maison, ISO d'installation.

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
