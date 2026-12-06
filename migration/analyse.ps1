# Analyse d'un PC Windows avant le passage à AetherOS.
#
# Ce script ne modifie rien et n'envoie rien : il lit la liste des logiciels installés, la taille des
# dossiers personnels et la configuration du disque, puis écrit un rapport. Le rapport dit, pour chaque
# logiciel, ce qu'il devient sous AetherOS (voir catalogue.json), ce qui peut être transféré, et ce qui
# empêcherait une installation automatique.
#
#   powershell -ExecutionPolicy Bypass -File analyse.ps1 [-Sortie rapport.json] [-SansDossiers]

param(
    [string]$Sortie = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AetherOS-analyse.json'),
    [switch]$SansDossiers
)
$ErrorActionPreference = 'SilentlyContinue'
$ici = Split-Path -Parent $MyInvocation.MyCommand.Path
$catalogue = (Get-Content -Raw -Encoding UTF8 (Join-Path $ici 'catalogue.json') | ConvertFrom-Json).logiciels

# ---------------------------------------------------------------- logiciels installés
$cles = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
$noms = @{}
Get-ItemProperty $cles | Where-Object { $_.DisplayName -and -not $_.SystemComponent -and -not $_.ParentKeyName } | ForEach-Object {
    $nom = ($_.DisplayName -replace '\s+', ' ').Trim()
    if (-not $noms.ContainsKey($nom)) { $noms[$nom] = [string]$_.Publisher }
}
# applications du Microsoft Store : seulement celles que le catalogue reconnaît, les autres sont du système
Get-AppxPackage | Where-Object { -not $_.IsFramework -and $_.SignatureKind -eq 'Store' } | ForEach-Object {
    $nom = ($_.Name -replace '^[^.]+\.', '' -replace '([a-z])([A-Z])', '$1 $2')
    foreach ($entree in $catalogue) {
        if ($entree.statut -ne 'ignore' -and $nom -match $entree.motif) {
            if (-not $noms.ContainsKey($nom)) { $noms[$nom] = 'Microsoft Store' }
            break
        }
    }
}

$logiciels = foreach ($nom in ($noms.Keys | Sort-Object)) {
    $trouve = $null
    foreach ($entree in $catalogue) { if ($nom -match $entree.motif) { $trouve = $entree; break } }
    if ($trouve -and $trouve.statut -eq 'ignore') { continue }
    [pscustomobject]@{
        nom      = $nom
        editeur  = $noms[$nom]
        statut   = if ($trouve) { $trouve.statut } else { 'essayer' }
        remplace = if ($trouve) { [string]$trouve.remplace } else { '' }
        flatpak  = if ($trouve) { [string]$trouve.flatpak } else { '' }
        note     = if ($trouve) { [string]$trouve.note } else { "Inconnu du catalogue : à essayer avec l'outil de compatibilité Windows d'AetherOS." }
    }
}

# ---------------------------------------------------------------- dossiers personnels
function Mesure($chemin) {
    $octets = 0; $fichiers = 0
    if (Test-Path -LiteralPath $chemin) {
        # desktop.ini et Thumbs.db sont à Windows, pas à la personne : un dossier vide reste « 0 fichier »
        Get-ChildItem -LiteralPath $chemin -Recurse -File -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -notin 'desktop.ini', 'Thumbs.db' } | ForEach-Object {
            $octets += $_.Length; $fichiers++
        }
    }
    return @{ octets = $octets; fichiers = $fichiers }
}
$telechargements = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders').'{374DE290-123F-4565-9164-39C4925E467B}'
if ($telechargements) { $telechargements = [Environment]::ExpandEnvironmentVariables($telechargements) }
else { $telechargements = Join-Path $env:USERPROFILE 'Downloads' }
$emplacements = [ordered]@{
    'Bureau'          = [Environment]::GetFolderPath('Desktop')
    'Documents'       = [Environment]::GetFolderPath('MyDocuments')
    'Images'          = [Environment]::GetFolderPath('MyPictures')
    'Vidéos'          = [Environment]::GetFolderPath('MyVideos')
    'Musique'         = [Environment]::GetFolderPath('MyMusic')
    'Téléchargements' = $telechargements
}
$dossiers = foreach ($nom in $emplacements.Keys) {
    $chemin = $emplacements[$nom]
    $m = if ($SansDossiers) { @{ octets = 0; fichiers = 0 } } else { Mesure $chemin }
    # Pour qu'AetherOS retrouve le dossier après le redémarrage : l'identifiant de la partition qui le
    # porte et son chemin à l'intérieur de celle-ci (les lettres de lecteur n'existent que sous Windows).
    $partition = if ($chemin -match '^([A-Za-z]):\\') { (Get-Partition -DriveLetter $Matches[1]).Guid } else { '' }
    [pscustomobject]@{ nom = $nom; chemin = $chemin; octets = [long]$m.octets; fichiers = [int]$m.fichiers
                       dansLeNuage = ($chemin -match '\\OneDrive')
                       partition = ([string]$partition).Trim('{}').ToLower()
                       relatif = ($chemin -replace '^[A-Za-z]:\\', '' -replace '\\', '/') }
}

# ---------------------------------------------------------------- machine et disques
$systeme = Get-CimInstance Win32_ComputerSystem
# trois indices, parce qu'aucun n'est disponible partout : la variable du système, la clé Secure Boot
# (elle n'existe qu'en UEFI) et la table de partitions du disque de Windows
$uefi = ($env:firmware_type -eq 'UEFI') -or (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State') -or ((Get-Disk | Where-Object IsBoot).PartitionStyle -eq 'GPT')
$secureBoot = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State').UEFISecureBootEnabled -eq 1
$demarrageRapide = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled -eq 1
$coquille = New-Object -ComObject Shell.Application
$volumes = foreach ($v in (Get-Volume | Where-Object { $_.DriveLetter -and $_.DriveType -eq 'Fixed' })) {
    $lettre = "$($v.DriveLetter):"
    # 1, 3 et 5 : volume chiffré ou en cours de chiffrement ; lisible sans droits administrateur
    $etat = $coquille.NameSpace($lettre).Self.ExtendedProperty('System.Volume.BitLockerProtection')
    $partition = Get-Partition -DriveLetter $v.DriveLetter
    [pscustomobject]@{ lettre = $lettre; nom = [string]$v.FileSystemLabel; format = [string]$v.FileSystem
                       octets = [long]$v.Size; libres = [long]$v.SizeRemaining; disque = [int]$partition.DiskNumber
                       systeme = ($lettre -eq $env:SystemDrive); chiffre = ($etat -in 1, 3, 5) }
}
$disques = foreach ($d in Get-Disk) {
    [pscustomobject]@{ numero = [int]$d.Number; nom = [string]$d.FriendlyName; octets = [long]$d.Size
                       table = [string]$d.PartitionStyle; windows = [bool]$d.IsBoot; amovible = ($d.BusType -eq 'USB') }
}
$machine = [pscustomobject]@{
    nom             = [string]$systeme.Model
    processeur      = [string](Get-CimInstance Win32_Processor | Select-Object -First 1).Name
    memoire         = [long]$systeme.TotalPhysicalMemory
    graphique       = @(Get-CimInstance Win32_VideoController | ForEach-Object { [string]$_.Name })
    windows         = [string](Get-CimInstance Win32_OperatingSystem).Caption
    uefi            = [bool]$uefi
    secureBoot      = [bool]$secureBoot
    demarrageRapide = [bool]$demarrageRapide
}

# ---------------------------------------------------------------- ce qui gênerait l'installation
$Go = 1GB
$aTransferer = ($dossiers | Measure-Object octets -Sum).Sum
$volumeWindows = $volumes | Where-Object systeme
$obstacles = @()
if (-not $machine.uefi) { $obstacles += "Ce PC démarre en mode ancien (BIOS) : AetherOS demande l'UEFI, par cette préparation comme par clé USB. Si le PC propose l'UEFI dans ses réglages de démarrage, Windows doit d'abord être converti ; ne changez pas ce réglage avant." }
if ($machine.memoire -lt 7.5 * $Go) { $obstacles += "Moins de 8 Go de mémoire : AetherOS fonctionnera, mais lentement." }
if ($volumeWindows.chiffre) { $obstacles += "Le disque de Windows est chiffré par BitLocker : il faut le déchiffrer avant de pouvoir lui prendre de la place." }
# Le « chiffrement de l'appareil » de Windows 11 chiffre le disque tout seul dès que Secure Boot et le TPM
# sont là, sans que l'état ci-dessus le montre. Son état exact ne se lit qu'en administrateur.
$etatChiffre = try { [string](Get-BitLockerVolume -MountPoint $env:SystemDrive -ErrorAction Stop).VolumeStatus } catch { '' }
if (-not $volumeWindows.chiffre) {
    if ($etatChiffre -and $etatChiffre -ne 'FullyDecrypted') { $obstacles += "Le disque de Windows est chiffré (chiffrement de l'appareil, état : $etatChiffre) : désactivez-le dans Paramètres, Confidentialité et sécurité, Chiffrement de l'appareil, puis attendez la fin du déchiffrement avant de préparer le PC." }
    elseif (-not $etatChiffre -and $machine.secureBoot) { $obstacles += "Secure Boot est actif : Windows 11 a pu chiffrer le disque tout seul (« chiffrement de l'appareil »), ce que l'analyse ne voit pas sans droits d'administrateur. Vérifiez dans Paramètres, Confidentialité et sécurité, Chiffrement de l'appareil (ou BitLocker) qu'il est désactivé ; la préparation le contrôle et refuse de continuer sinon." }
}
if ($volumeWindows -and $volumeWindows.libres -lt 80 * $Go) { $obstacles += "Moins de 80 Go libres sur le disque de Windows : pas assez de place pour installer AetherOS à côté sans libérer de l'espace." }
if ($machine.demarrageRapide) { $obstacles += "Le démarrage rapide de Windows est actif : il sera désactivé avant l'installation, sans quoi AetherOS ne pourrait pas lire le disque de Windows." }
if ($dossiers | Where-Object dansLeNuage) { $obstacles += "Certains dossiers personnels sont dans OneDrive : les fichiers présents seulement en ligne ne seront pas copiés." }

$rapport = [pscustomobject]@{
    version     = 1
    date        = (Get-Date).ToString('s')
    utilisateur = [string]$env:USERNAME
    machine     = $machine
    disques     = @($disques)
    volumes     = @($volumes)
    dossiers    = @($dossiers)
    aTransferer = [long]$aTransferer
    logiciels   = @($logiciels)
    obstacles   = @($obstacles)
}
$rapport | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $Sortie -Encoding UTF8

# ---------------------------------------------------------------- résumé à l'écran
function Taille($o) { if ($o -ge $Go) { '{0:N1} Go' -f ($o / $Go) } else { '{0:N0} Mo' -f ($o / 1MB) } }
$titres = [ordered]@{
    'inclus'     = 'Déjà dans AetherOS'
    'natif'      = 'Existe sous AetherOS (installé automatiquement quand c''est possible)'
    'equivalent' = 'Remplacé par un autre logiciel'
    'jeu'        = 'Jeux connus pour fonctionner'
    'compat'     = 'À réinstaller avec l''outil de compatibilité Windows'
    'essayer'    = 'Inconnu du catalogue : à essayer'
    'windows'    = 'Ne fonctionne pas sous AetherOS : garder Windows à côté'
}
''
"ANALYSE AVANT LE PASSAGE À AETHEROS : $($machine.nom)"
"$($machine.processeur), $(Taille $machine.memoire) de mémoire, $($machine.windows)"
''
'DOSSIERS PERSONNELS'
foreach ($d in $dossiers) { '  {0,-16} {1,10}   {2,7} {3}{4}' -f $d.nom, (Taille $d.octets), $d.fichiers, $(if ($d.fichiers -gt 1) { 'fichiers' } else { 'fichier' }), $(if ($d.dansLeNuage) { '   (OneDrive)' } else { '' }) }
"  Total à transférer : $(Taille $aTransferer)"
foreach ($cle in $titres.Keys) {
    $groupe = @($logiciels | Where-Object statut -eq $cle)
    if ($groupe.Count -eq 0) { continue }
    ''
    "$($titres[$cle].ToUpper()) ($($groupe.Count))"
    foreach ($l in $groupe) {
        $suite = if ($l.remplace -and $l.remplace -ne $l.nom) { " -> $($l.remplace)" } else { '' }
        "  $($l.nom)$suite"
    }
}
''
if ($obstacles.Count) { 'POINTS À RÉGLER AVANT UNE INSTALLATION AUTOMATIQUE'; foreach ($o in $obstacles) { "  - $o" } }
else { 'Rien ne s''oppose à une installation automatique à côté de Windows.' }
''
"Rapport complet : $Sortie"
