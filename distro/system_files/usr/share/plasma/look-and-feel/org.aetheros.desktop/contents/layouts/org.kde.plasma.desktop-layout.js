// Disposition du bureau AetherOS : une barre flottante centrée en bas, l'heure en haut à droite.
var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.ceil(gridUnit * 2.9 / 2)
panel.alignment = "center"
panel.lengthMode = "fit"
panel.hiding = "none"
panel.floating = true

// Menu : le symbole AETHER dans sa pastille
var menu = panel.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "aetheros-menu")
menu.reloadConfig()

panel.addWidget("org.aetheros.separateur")

// Applications : fichiers, navigateur, magasin, jeux, terminal
var tasks = panel.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "applications:org.mozilla.firefox.desktop",   // nom exact : reste épinglé même tant que le navigateur s'installe
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:steam.desktop",
    "applications:org.kde.konsole.desktop"
])
tasks.reloadConfig()

// Lecture en cours : pochette et pause, visibles seulement quand une musique ou une vidéo joue
panel.addWidget("org.aetheros.lecteur")

panel.addWidget("org.aetheros.separateur")
panel.addWidget("org.aetheros.reglages")

// Heure et date : texte seul en haut à droite, sans fond, qui s'efface sous les fenêtres.
// La zone de notification se réduit à sa flèche : son, réseau et le reste s'ouvrent d'un clic.
var status = new Panel
status.location = "top"
status.height = 2 * Math.ceil(gridUnit * 3.0 / 2)
status.alignment = "right"
status.lengthMode = "fit"
status.hiding = "dodgewindows"
status.floating = true

var tray = status.addWidget("org.kde.plasma.systemtray")
// Selon la version de Plasma, les réglages sont portés par le widget ou par son conteneur interne.
var trayId = tray.readConfig("SystrayContainmentId")
if (trayId && desktopById(trayId)) {
    tray = desktopById(trayId)
}
tray.currentConfigGroup = ["General"]
tray.writeConfig("hiddenItems", [
    "org.kde.plasma.volume",
    "org.kde.plasma.networkmanagement",
    "org.kde.plasma.bluetooth",
    "org.kde.plasma.brightness",
    "org.kde.plasma.clipboard",
    "org.kde.plasma.notifications",
    "org.kde.plasma.devicenotifier",
    "org.kde.plasma.mediacontroller",
    "org.kde.plasma.keyboardlayout",
    "org.kde.plasma.keyboardindicator",
    "org.kde.plasma.manage-inputmethod",
    "org.kde.plasma.printmanager",
    "org.kde.plasma.vault",
    "org.kde.plasma.cameraindicator",
    "org.kde.plasma.weather",
    "org.kde.kscreen",
    "org.kde.kdeconnect",
    "steam"
])
tray.reloadConfig()

var clock = status.addWidget("org.kde.plasma.digitalclock")
clock.currentConfigGroup = ["Appearance"]
clock.writeConfig("showDate", true)
clock.writeConfig("autoFontAndSize", false)
clock.writeConfig("fontFamily", "Inter")
clock.writeConfig("fontWeight", 500)
clock.writeConfig("fontSize", 14)
clock.writeConfig("dateDisplayFormat", "BelowTime")
clock.writeConfig("dateFormat", "custom")
clock.writeConfig("customDateFormat", "dddd d MMMM")
clock.reloadConfig()

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = "org.kde.image";
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "/usr/share/wallpapers/AetherOS");
}
