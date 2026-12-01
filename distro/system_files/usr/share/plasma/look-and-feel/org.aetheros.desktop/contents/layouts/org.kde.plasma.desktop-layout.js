// Disposition du bureau AETHERos : une barre flottante centrée en bas, l'état du système en haut à droite.
var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.ceil(gridUnit * 2.7 / 2)
panel.alignment = "center"
panel.lengthMode = "fit"
panel.hiding = "none"
panel.floating = true

var menu = panel.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "aetheros-symbol")
menu.reloadConfig()

panel.addWidget("org.kde.plasma.marginsseparator")

var tasks = panel.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser",
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:steam.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop"
])
tasks.reloadConfig()

// Zone de notification et horloge : petite pastille en haut à droite, qui s'efface sous les fenêtres
var status = new Panel
status.location = "top"
status.height = 2 * Math.ceil(gridUnit * 2.0 / 2)
status.alignment = "right"
status.lengthMode = "fit"
status.hiding = "dodgewindows"
status.floating = true

status.addWidget("org.kde.plasma.systemtray")

var clock = status.addWidget("org.kde.plasma.digitalclock")
clock.currentConfigGroup = ["Appearance"]
clock.writeConfig("showDate", true)
clock.writeConfig("autoFontAndSize", false)
clock.writeConfig("fontFamily", "Inter")
clock.writeConfig("fontWeight", 500)
clock.writeConfig("fontSize", 10)
clock.writeConfig("dateDisplayFormat", "BesideTime")
clock.writeConfig("dateFormat", "custom")
clock.writeConfig("customDateFormat", "ddd d MMM")
clock.reloadConfig()

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = "org.kde.image";
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "/usr/share/wallpapers/AETHERos");
}
