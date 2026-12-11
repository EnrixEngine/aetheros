// Disposition du bureau AetherOS : une seule barre flottante et arrondie, centrée en bas.
// De gauche à droite : menu, applications, lecteur de musique (visible seulement pendant l'écoute),
// réseau / son / batterie / notifications, heure et date, paramètres.
var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.ceil(gridUnit * 2.9 / 2)
panel.alignment = "center"
panel.lengthMode = "fit"
// La barre esquive les fenêtres : elles prennent tout l'écran, la barre se range quand l'une d'elles
// la recouvre et ressort quand la souris touche le bas (demande d'Enrix, 6 déc. 2026).
// Pour un compte déjà créé : /usr/libexec/aetheros-bureau-maj.
panel.hiding = "dodgewindows"
panel.floating = true

// Menu AetherOS (touche Windows) : panneau de verre, recherche, catégories qui se déplient.
// Le menu de Plasma (Kickoff) reste installé : clic droit sur la barre pour le remettre.
panel.addWidget("org.aetheros.menu")

panel.addWidget("org.aetheros.separateur")

// Applications : fichiers, navigateur, magasin, jeux, terminal
var tasks = panel.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "applications:org.mozilla.firefox.desktop",   // nom exact : reste épinglé même tant que le navigateur s'installe
    "applications:aetheros-magasin.desktop",
    "applications:aetheros-jeux.desktop",          // la bibliothèque : les jeux de tous les lanceurs (Steam s'ouvre depuis elle)
    "applications:aetheros-coffre.desktop",        // Mots de passe : à portée de clic
    "applications:aetheros-peripheriques.desktop", // Périphériques : idem
    "applications:aetheros-parametres.desktop",    // Paramètres : réglages, périphériques, espace disque
    "applications:org.kde.konsole.desktop"
])
tasks.reloadConfig()

panel.addWidget("org.aetheros.separateur")

// Lecteur de musique : pochette et pause, carte en verre au clic. Ne prend aucune place sans musique.
panel.addWidget("org.aetheros.musique")

// Zone de notification : réseau, son, batterie et notifications visibles, le reste derrière la flèche.
var tray = panel.addWidget("org.kde.plasma.systemtray")
// Selon la version de Plasma, les réglages sont portés par le widget ou par son conteneur interne.
var trayId = tray.readConfig("SystrayContainmentId")
if (trayId && desktopById(trayId)) {
    tray = desktopById(trayId)
}
tray.currentConfigGroup = ["General"]
tray.writeConfig("shownItems", [
    "org.kde.plasma.networkmanagement",
    "org.kde.plasma.volume",
    "org.kde.plasma.battery"
])
// Seuls ces éléments existent dans la zone : pas d'entrées de KDE derrière la flèche (météo, coffres-forts,
// KDE Connect, écrans, luminosité…), tout cela se règle dans nos Paramètres. Le presse-papiers reste, caché :
// c'est lui qui garde ce qu'on a copié (Windows+V). Les icônes des applications (Steam, Discord…) restent.
// Les notifications sont les nôtres (service aetheros-notifications, sa cloche vient se poser ici d'elle-même) et
// les clés USB s'éjectent depuis Fichiers : ni l'élément « Notifications » ni « Disques et périphériques » de KDE.
// Pour un compte déjà créé : /usr/libexec/aetheros-bureau-maj (changements n° 3 et 4).
tray.writeConfig("extraItems", [
    "org.kde.plasma.networkmanagement",
    "org.kde.plasma.volume",
    "org.kde.plasma.battery",
    "org.kde.plasma.clipboard",
    "org.kde.plasma.cameraindicator"
])
// connus : Plasma n'ajoute de lui-même que les éléments qu'il ne connaît pas encore
tray.writeConfig("knownItems", [
    "org.kde.plasma.networkmanagement",
    "org.kde.plasma.volume",
    "org.kde.plasma.battery",
    "org.kde.plasma.notifications",
    "org.kde.plasma.clipboard",
    "org.kde.plasma.devicenotifier",
    "org.kde.plasma.cameraindicator",
    "org.kde.plasma.bluetooth",
    "org.kde.plasma.brightness",
    "org.kde.plasma.mediacontroller",
    "org.kde.plasma.keyboardlayout",
    "org.kde.plasma.keyboardindicator",
    "org.kde.plasma.manage-inputmethod",
    "org.kde.plasma.printmanager",
    "org.kde.plasma.vault",
    "org.kde.plasma.weather",
    "org.kde.plasma.nightcolorcontrol",
    "org.kde.plasma.powerprofiles",
    "org.kde.kscreen",
    "org.kde.kdeconnect"
])
tray.writeConfig("hiddenItems", [
    "org.kde.plasma.clipboard",
    "org.kde.plasma.cameraindicator",
    "steam"
])
tray.reloadConfig()

// Heure et date l'une sous l'autre, dans la barre
var clock = panel.addWidget("org.kde.plasma.digitalclock")
clock.currentConfigGroup = ["Appearance"]
clock.writeConfig("showDate", true)
clock.writeConfig("autoFontAndSize", false)
clock.writeConfig("fontFamily", "Inter")
clock.writeConfig("fontWeight", 500)
clock.writeConfig("fontSize", 11)
clock.writeConfig("dateDisplayFormat", "BelowTime")
clock.writeConfig("dateFormat", "custom")
clock.writeConfig("customDateFormat", "dd/MM/yyyy")
clock.reloadConfig()

panel.addWidget("org.aetheros.separateur")
panel.addWidget("org.aetheros.reglages")

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = "org.kde.image";
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "/usr/share/wallpapers/AetherOS");
}
