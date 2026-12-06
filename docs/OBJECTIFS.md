# AetherOS — objectifs validés (2026-12-01)

## Vision
1. **Compatibilité maximale avec les `.exe` / `.msi`** : double-clic et ça marche. Ce qui ne peut pas
   tourner sous Linux (anti-cheat bloquant, pilotes Windows) passe par le mode Windows intégré ou le dual boot.
2. **Interface entièrement personnalisable**, mais **épurée par défaut** : aussi claire que Windows, en mieux.
3. **Sécurité qui protège sans restreindre** : elle prévient, explique, et laisse toujours le choix.
4. **Facilité d'installation et de personnalisation** : tout se fait en quelques clics, sans terminal.

### Philosophie AETHER
La marque AETHER n'a pas de but lucratif : elle propose des alternatives **gratuites, sans compte**,
avec des fonctions habituellement payantes. Pour l'OS, cela veut dire : gratuit, aucun compte en
ligne (comptes locaux uniquement, store sans inscription), aucune télémétrie, aucune publicité,
toutes les fonctions incluses. Licence : open source (GPL version 3). Infrastructure à coût nul
(hébergement GitHub pour le code, la construction de l'OS, les mises à jour et les catalogues).

Priorité absolue : rendre les `.exe` Windows le plus accessibles et fonctionnels possible.
Principe : l'utilisateur télécharge ce qu'il trouve, double-clique, le système choisit la meilleure méthode.

## 1. exedoctor (cœur du projet)
- Analyse **avant** lancement : GPU, pilote, Vulkan, noyau, Mesa, Wine/Proton, dépendances du `.exe`, anti-cheat.
- Configuration adaptée au matériel et aux versions (Proton/Wine, version, ntsync, DLSS…).
- Un environnement isolé (préfixe) par programme ; raccourcis menu / bureau / Steam.
- **Module sécurité** (désactivable) : ClamAV, règles YARA, signature numérique, heuristiques,
  réputation en ligne par empreinte seule (base publique sans compte, activée par défaut, désactivable).
  **Prévient, ne bloque jamais.**
- **Bac à sable** pour les fichiers inconnus/suspects (sans accès au dossier perso, réseau optionnel).
- **Diagnostic après plantage** : lecture des logs, explication en français clair, nouvel essai
  automatique avec une autre configuration, mémorisation de celle qui marche.
- Installation automatique des bonnes versions ; sinon **liens d'aide** (ProtonDB, PCGamingWiki,
  WineHQ, Lutris, doc officielle).
- Émulateurs et launchers reconnus ; proposition de la **version Linux native** quand elle existe.
- `.deb` / `.rpm` : Flatpak équivalent d'abord, sinon Distrobox. `.AppImage` : double-clic.
- Base de correctifs mise à jour automatiquement (umu / ProtonDB + recettes maison).
- Page de réglages : un interrupteur par module.

## 2. Mode Windows intégré (logiciels qui ont besoin d'un pilote)
- Petite VM Windows en arrière-plan + passage USB ; l'appli s'affiche comme une fenêtre native
  (type WinApps / WinBoat). Proposé automatiquement par exedoctor.
- Prérequis : licence Windows, ~4 Go RAM, virtualisation activée.

## 3. Générateur d'outils de périphériques
- But : **compatibilité uniquement**. On ne redistribue jamais le code ni le design du fabricant.
- Mode auto : analyse statique (Ghidra headless + IA) → robot qui manipule le vrai logiciel dans la VM
  pendant la capture USB → vérification par relecture → interface native générée.
- Mode guidé pour les réglages incertains ; mode Windows intégré en dernier recours.
- Sécurité appareil : uniquement des messages observés, jamais de firmware, sauvegarde avant.
- Profils d'appareils partageables.
- **Processus invisible** : tout tourne dans un environnement isolé ; le code décompilé reste en
  mémoire vive uniquement, n'est jamais écrit sur disque ni affiché, et est effacé à la fin.
  L'utilisateur ne voit qu'une fenêtre de progression (Analyse → Apprentissage → Vérification → Création).
- Seul résultat conservé : le **profil de l'appareil** (réglages, valeurs, messages USB),
  sans aucun code ni design du fabricant.

## 4. OS prêt pour le jeu
- Base Fedora Atomic / Bazzite, ISO installable, variantes NVIDIA et AMD/Intel.
- Steam, Proton, Wine, umu-launcher, Heroic, Lutris, GameMode, réglages système optimisés.

## 5. Intégration
- Double-clic `.exe` / `.msi` / `.bat` / `.deb` / `.rpm` → exedoctor.
- Magasin de launchers Windows en un clic.
- **Explorateur de fichiers clair, organisé comme celui de Windows** (Dolphin préconfiguré) :
  panneau Accueil / Bureau / Documents / Téléchargements / Images / Musique / Vidéos + « Ce PC »
  avec les disques (barre de remplissage, espace libre) ; barre d'adresse cliquable ; vue Détails
  par défaut ; volet d'aperçu ; onglets ; raccourcis identiques à Windows (F2, Suppr, Maj+Suppr,
  Alt+←…) ; dossiers système Linux cachés ; disques Windows montés avec un nom lisible ;
  raccourci « Programmes Windows ». Même organisation, mais notre propre style (pas d'éléments Microsoft).

- **Paramètres simplifiés** : grandes catégories claires (Système, Écrans, Son, Périphériques, Jeux,
  Sécurité, Apparence) + accès aux réglages avancés KDE.
- **Écrans, aussi simple que Windows** : disposition par glisser-déposer, bouton « Identifier »,
  résolution / Hz / échelle / HDR par écran, raccourci Super+P (PC seul, Dupliquer, Étendre,
  Second écran seul), mémorisation de la disposition au rebranchement.
- **Navigateur par défaut : Firefox** avec extensions préinstallées via les politiques Firefox
  (installées et actives d'office, mais désactivables / supprimables) : uBlock Origin, SponsorBlock,
  Consent-O-Matic, PopUpOFF, Port Authority, Malwarebytes Browser Guard. Mises à jour automatiques.
  Réglages de confidentialité préchargés (télémétrie désactivée).

## 8. Installation et démarrage
- Installateur maison (Qt/QML), même interface du début à la fin, style épuré type Windows 11 mais à nous.
- Dual boot au choix : Windows présent → partage du disque ; Windows absent → téléchargement de l'ISO
  officielle Windows 11 (Microsoft) installée sur la partie réservée, ou autre OS au choix.
  Licence/activation Windows et acceptation des conditions Microsoft : à la charge de l'utilisateur.
  Pas de contournement des exigences Windows 11.
- La distro fonctionne avec Secure Boot activé → les jeux à anti-cheat bloquant restent jouables côté Windows.
- Récupération des fichiers Windows (documents, images, sauvegardes de jeux, favoris).
- Comptes : avec ou sans mot de passe, plusieurs profils, choix de l'administrateur (au moins un admin requis).
- Menu de démarrage au même style (thème de chargeur de démarrage) : choix des OS + « Version précédente ».
- **Aucun écran de texte technique visible** : démarrage et extinction silencieux, avec notre propre
  écran animé (Plymouth) du logo jusqu'à l'écran de connexion ; écran de connexion (SDDM) et écran
  de verrouillage à notre style. Les messages techniques restent accessibles par une touche (Échap).
- **Animation de logo au démarrage** (type révélation avec particules, créée dans After Effects ou
  Blender puis exportée en séquence d'images) : révélation en 2-3 s puis boucle discrète ; version
  courte à l'extinction ; transition animée vers le bureau à l'ouverture de session ; son de
  démarrage optionnel (à partir de l'écran de connexion) ; option « démarrage rapide sans animation ».
  Dépend du nom et du logo (section 12).

## 9. Mises à jour et sauvegardes
- Notification → téléchargement/installation en arrière-plan → redémarrage proposé si nécessaire.
- Système précédent toujours disponible au démarrage (natif Fedora Atomic).
- Instantanés des fichiers utilisateur restaurables depuis les paramètres.

## 10. Magasin d'applications maison
- Même style que le reste. Applis Linux (Flathub), launchers Windows en un clic, outils de périphériques
  générés, programmes Windows avec recette exedoctor prête.
- **exedoctor intégré** : chaque fiche affiche la compatibilité calculée pour le PC de l'utilisateur
  (avec la raison), la méthode recommandée (natif / Proton / Wine / mode Windows) et le résultat de
  l'analyse de sécurité. « Installer » lance exedoctor (téléchargement, dépendances, config, raccourcis)
  avec une seule barre de progression.
- Section « Mes programmes » : réparer, réanalyser, changer de version de Proton.
- Visuel épuré : logos et visuels officiels des applis (données Flathub, icônes extraites du .exe),
  grandes vignettes, espace, typographie nette, pas de pub ni d'effets superflus.

## 11. Jeu et multimédia
- Audio : PipeWire + EasyEffects (égaliseur, effets).
- Enregistrement type Game Bar : GPU Screen Recorder (replay « 30 dernières secondes » par raccourci).
- Streaming : OBS Studio. Discord : Vesktop (partage d'écran avec son).
- Manettes Xbox / PlayStation / Switch automatiques + Steam Input.
- Overlay : MangoHud (FPS, températures, GPU/CPU) par raccourci.

## 12. Identité (à choisir)
- **Nom retenu : « AetherOS »**, sous la marque AETHER (site web, application mobile, application
  sur le Microsoft Store). Vérification du 2026-12-01 : aucun système connu ne porte ce nom ;
  quelques petits projets l'utilisent (prototypes « AetherOS » sur GitHub, « Linux Aether » sur
  SourceForge, un bureau en ligne « Aether OS » en alpha).
- **Origine du nom** : Éther (Aithêr), dieu grec primordial du ciel supérieur, l'air pur et lumineux
  que respirent les dieux ; chez Aristote, le cinquième élément (la quintessence), matière des astres.
  Fil conducteur visuel : lumière venue d'en haut, altitude, cœur lumineux du logo comme
  quintessence, fonds d'écran de haute atmosphère et d'étoiles. Rester subtil : aucun décor antique.
  Piste à valider pour les noms de composants : Hermès (compatibilité Windows), Égide (sécurité),
  Iris (thèmes), Agora (magasin), Mnémosyne (sauvegardes), constellations pour les versions.
- **Logo animé** : `branding/aetheros-symbole-atome.svg` (aperçu : `branding/logo-anime.html`).
  Le cœur du logo évoque un atome, clin d'œil à Proton, traité comme un objet de lumière et non
  comme un schéma exact : un noyau lumineux qui respire et vacille, deux rayons fins en croix, trois
  orbites parcourues par des traînées lumineuses. L'idée prime sur la réalité physique. Prévu pour l'animation de démarrage, l'écran de
  connexion et les écrans de chargement. Pour le démarrage (Plymouth), il faudra l'exporter en
  séquence d'images. Aux petites tailles, on garde le logo fixe.
- **Logo** : dans `branding/`. Adapté du logo AETHER d'origine (pensé pour l'application GPS moto) :
  on garde le « A » en chevron blanc et l'accent cyan `#3ee0e0`, on retire les découpes de montagne
  et la route, remplacées par un simple point. Couleurs : noir `#000000`, blanc `#f5f5f7`, cyan
  `#3ee0e0`. Police : Inter. Reste à faire : vectoriser le texte du logo complet, dépôt de marque
  éventuel (INPI / EUIPO).
- Écarté : « SparkOS » (déjà un système Android de ce nom, et trop proche de SparkyOS / SparkyLinux).
- Piste précédente : « Zephira OS », logo en Z ailé bleu (proposition générée par IA, modifiable).
  Version plate sur fond sombre retenue comme base ; la version néon / galaxie peut inspirer
  l'animation de démarrage. À faire : redessiner le logo en vectoriel (SVG), versions monochrome et
  petite taille. Point d'attention : proximité avec « Zephyr » (système d'exploitation embarqué de la
  Linux Foundation) et la gamme ASUS Zephyrus, à vérifier avant de figer le nom.
- Autres propositions : Relay, Atrium, Vanta, Meridian, Onyx. Vérifier disponibilité (autres distros, marques).
- exedoctor pourra être renommé en accord avec la marque (par exemple « AETHER Compat »).

## 13. Matériel
- PC portables à deux GPU (Intel/AMD + NVIDIA) : basculement automatique + option « lancer avec la
  carte dédiée » dans exedoctor.
- Batterie et modes d'alimentation (économie / équilibré / performance).
- Wi-Fi, Bluetooth, imprimantes, scanners détectés automatiquement.
- VRR (FreeSync / G-Sync) et HDR pour les jeux.

## 14. Habitudes Windows
- Raccourcis identiques : Win+E (explorateur), Win+L (verrouiller), Win+D (bureau),
  Win+Shift+S (capture d'écran), Alt+Tab.
- Polices compatibles Microsoft.
- Suite bureautique compatible .docx / .xlsx (OnlyOffice ou LibreOffice).
- OneDrive / Google Drive synchronisés dans l'explorateur.
- Lien avec le téléphone (KDE Connect).
- « Réinitialiser ce PC » : retour à zéro, en gardant ou non ses fichiers.

## 15. Sécurité et données
- Chiffrement du disque (équivalent BitLocker).
- Lecture des partitions Windows chiffrées BitLocker (nécessaire pour la récupération des fichiers).
- Pare-feu avec interface simple.
- Aucune télémétrie de notre côté.
- Gestionnaire de mots de passe intégré (choix d'Enrix, 2026-12-06) : le moteur et le coffre de
  KeePassXC dessous, une interface à nous par-dessus (verre, cyan ; demande d'Enrix : « tant qu'on a
  une interface à nous »), pour les navigateurs (extension) et les applications (saisie automatique, service de
  secrets du bureau). On n'écrit pas notre propre chiffrement. À faire après le test sur le portable ;
  à vérifier alors : l'extension avec les navigateurs en Flatpak, le poids au démarrage.

## 16. Dual boot
- Partition partagée entre Windows et Linux pour les fichiers communs.

## 17. Côté projet
- Serveurs : mises à jour de l'OS, base de correctifs, catalogue du store (GitHub au début).
- Licence de notre code : **open source, GPL version 3** (fichier `LICENSE`). Elle garantit que le
  code et ses dérivés restent libres et vérifiables.
- Aide intégrée en français + endroit pour signaler les problèmes.
- Configuration minimale requise à définir.

## Feuille de route
- **v0.1** : OS de base prêt pour le jeu (Fedora Atomic / Bazzite), exedoctor simple
  (analyse + lancement), Firefox configuré, raccourcis Windows, Dolphin préconfiguré.
- **v0.2** : interface exedoctor (Qt/QML), module sécurité, diagnostic après plantage, store maison,
  paramètres simplifiés.
- **v0.3** : installateur maison, dual boot, récupération des fichiers Windows, comptes,
  menu de démarrage stylé.
- **v0.4** : gestionnaire de thèmes, overlay / enregistrement, portables deux GPU, réinitialisation.
- **Plus tard** : mode Windows intégré, puis générateur d'outils de périphériques.

## Plus tard
- Duplication / découpe d'écran (reporté).

## 6. Gestionnaire de thèmes
- KDE d'abord (Hyprland en option plus tard). Thèmes complets en un clic, couleurs générées depuis
  le fond d'écran, thèmes sauvegardables/partageables, retour arrière.

## 7. Construction et tests
- Image construite automatiquement, ISO, tests sur un vrai Linux.

## Principes d'interface (toutes nos applis)
- Sobre, propre, professionnelle : **aucun emoji**, rien de gadget ou de « cheap ».
- Application Qt / QML (intégration native KDE), icônes vectorielles cohérentes, typographie soignée,
  animations discrètes.
- Un seul système de design partagé (exedoctor, mode Windows, périphériques, thèmes).
- Suit le thème actif (clair, sombre, personnalisé).
- Le prototype kdialog/zenity actuel est temporaire.
- **Droits d'administrateur** (demande d'Enrix, 2026-12-06) : quand une action a besoin d'un accord, on le
  demande (carte du mot de passe, via polkit) ; on ne refuse pas et on ne reste pas bloqué en silence.
  Vaut pour les applis comme pour nos commandes (`aetheros-windows`, `aetheros-comptes`,
  `aetheros-parefeu-ouvrir` se relancent d'elles-mêmes par `pkexec`).
- **Coins concentriques** (demande d'Enrix, 2026-12-04) : un élément arrondi logé dans un contenant arrondi
  suit sa courbe. Rayon intérieur = rayon du contenant − bordure − marge ; jamais sous la moitié du rayon
  du contenant ; l'élément retrouve son rayon propre quand il est loin du coin (au moins deux fois le
  rayon). Les rayons intérieurs ne s'écrivent pas à la main : `Theme.rayonDedans(dehors, ecart, propre)`
  dans `commun/AetherOS/Theme.qml`, avec `Theme.rayonPanneau`, `Theme.rayonFiche` et `Theme.rayonBouton`.
- **Mouvement** (charte d'Enrix, 2026-12-04) : tout geste a un effet visible tout de suite et aucune
  animation ne dépasse 0,4 s ; tout s'interrompt (jamais d'attente qu'une animation finisse) ; départ et
  arrivée doux ; les cartes d'une page arrivent l'une après l'autre (`Apparition`) ; léger rebond
  seulement pour ce qui suit un geste (clic, glisser, trait de la barre qui glisse vers la page ouverte).
  Durées et courbes : `Theme.duree*`, `Theme.courbe*`, multipliées par le réglage « Vitesse des
  animations » du bureau (0 = aucune animation). Zone de dépôt commune (`ZoneDepot`) : une capsule en
  pointillé cyan qui s'étire vers le fichier glissé (Magasin, Compatibilité). Pas d'animation d'ambiance
  en rendu logiciel (`Theme.calme`).
- **Palette** (choisie par Enrix le 2026-12-05, dans `Theme.qml`) : Electric Cyan en gamme principale
  (`#001F2E #003E5C #007EA7 #00C2FF #7BEFFF #E6FCFF`), Glacier Blue pour le contraste et les
  informations (`#0A1F44 #0D3E7C #1579E6 #5BAFF9`), Ruby Red pour les alertes et erreurs
  (`#E11D3A #FF4757`), Pistachio pour le succès (`#5B8F43 #8FCF6A`), ambre `#f5c56b` pour
  « attention ». Le cyan reste le seul accent ; rouge et vert ne servent qu'aux états. Jamais de
  couleur écrite à la main dans une appli : `Theme.accent`, `Theme.surAccent`, `Theme.red`,
  `Theme.teinte(couleur, opacité)`…
- **Liseré lumineux** (`Lisere`) : filet clair en haut, dégradé intérieur et halo de la couleur de
  l'élément, sur quelques éléments choisis seulement : le bouton principal, les interrupteurs allumés,
  la page ouverte dans la barre. Jamais sur tout un écran.
- **Onglets** (`Onglets`) : une capsule de verre et une pilule cyan qui glisse sous l'onglet ouvert
  (rubriques des Paramètres, sections du Magasin). Pas d'effet gadget.
- **Demande du mot de passe administrateur** (`distro/system_files/usr/share/aetheros/agent`) : quand
  un programme a besoin des droits d'administrateur, une carte de verre à la place de la fenêtre de
  KDE : une clé, le bouton qui dit ce qui se passe (« Autoriser », « Vérification… », « Autorisé »),
  liseré rubis et légère secousse si le mot de passe est faux. Mot de passe avec des lettres : champ
  classique. Code tout en chiffres (4 à 8) : une case par chiffre, qui se soulève quand on la remplit,
  avec toujours un lien vers le champ classique. L'agent ne vérifie rien lui-même (c'est polkit et PAM,
  comme avec KDE) et l'agent de KDE reprend la main si le nôtre ne peut pas servir.
  L'écran de verrouillage reste celui de Plasma, complet (choix d'Enrix, 2026-12-05).
- **Menu de la touche Windows** (`org.aetheros.menu`) : un panneau de verre, recherche en haut,
  catégories qui se déplient en douceur (chevron qui pivote, catégorie ouverte en cyan avec son
  liseré), Paramètres et arrêt en bas. Applications fournies par les modèles de Plasma.
- **Style « tableau de bord en verre », à la sauce AetherOS** (idée générale reprise d'une inspiration du
  2026-12-03, sans la copier), à décliner dans les applis maison (Paramètres, Compatibilité,
  Périphériques, Magasin). Fait dans Paramètres :
  - un seul panneau en verre dépoli posé sur le fond d'écran flouté ;
  - **l'horizon** : l'arc de lumière du fond d'écran AetherOS sépare la barre de titre du contenu ;
  - **la barre flottante** en bas, la même que la barre des tâches (icônes au trait, trait cyan sous la
    page ouverte, filets entre familles de pages, nom au survol) ;
  - **les orbites** : les mesures clés en anneaux concentriques autour du cœur cyan du logo, avec un
    point de lumière au bout de chaque arc ;
  - recherche en haut au centre, rubriques de la page à droite du titre ;
  - un seul accent (cyan), jamais de cartes multicolores.
- **Rendu premium : épuré, mais avec du détail.** Planche de référence : `branding/direction-visuelle.png`
  (source `branding/direction-visuelle.html`).
  - Verre sombre : panneaux translucides avec flou d'arrière-plan, coins arrondis (18 px, 11 px pour
    les éléments internes).
  - Filets de lumière : bordures d'un pixel, reflet discret en haut des panneaux, ombres profondes et douces.
  - Un seul accent, le cyan `#00c2ff`, réservé à l'action principale et aux états actifs
    (palette ci-dessous).
  - Fond : noir profond avec halos de couleur très diffus (cyan, bleu).
  - Typographie Inter : titres en semi-gras, texte courant 14 px, étiquettes en capitales espacées.
  - Icônes au trait, épaisseur constante.
  - Logo premium (`branding/aetheros-symbole-premium.svg`) : le A en deux pans éclairés comme du
    métal plié, cœur cyan lumineux avec halo et orbite fine. La version plate reste pour les
    petites tailles et l'impression.

## Limites assumées
- Anti-cheat bloquant Linux (Vanguard, FACEIT, GTA Online, Fortnite, R6…) : jamais compatibles.
- Pilotes Windows : pas via Wine → mode Windows intégré ou outil généré.
- BIOS / firmware de consoles : non fournis.
