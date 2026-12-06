# Prépare un PC Windows à démarrer l'installateur d'AetherOS sans clé USB.
#
# Ce que fait la préparation, et rien d'autre :
#   1. réduit la partition de Windows de la taille de l'installateur (environ 6 Go) ;
#   2. crée dans cet espace une partition et y écrit l'installateur ;
#   3. copie le chargeur de démarrage d'AetherOS sur la partition système EFI ;
#   4. ajoute une entrée de démarrage utilisée UNE SEULE FOIS, au prochain redémarrage.
# Aucun fichier n'est effacé. Le choix de garder ou de remplacer Windows se fait dans l'installateur.
# Tout est annulable : -Annuler supprime la partition, rend l'espace à Windows et retire l'entrée.
#
# Sans option, le script SIMULE : il vérifie le PC et affiche ce qu'il ferait, sans rien modifier.
#
#   powershell -ExecutionPolicy Bypass -File preparer.ps1 -Iso aetheros.iso               simulation
#   powershell -ExecutionPolicy Bypass -File preparer.ps1 -Iso aetheros.iso -Appliquer    préparation réelle
#   powershell -ExecutionPolicy Bypass -File preparer.ps1 -Annuler                        retour en arrière
#
# -Appliquer et -Annuler demandent une console ouverte en tant qu'administrateur.

param(
    [string]$Iso,
    [switch]$Appliquer,
    [switch]$Annuler,
    [switch]$Redemarrer,
    [string]$Choix,           # rapport d'analyse.ps1 (dossiers, logiciels), remis à l'installateur
    [int]$EspaceGo = -1       # place libérée d'avance pour AetherOS à côté de Windows ; -1 = calculée, 0 = aucune
)
$ErrorActionPreference = 'Stop'
# Journal de la préparation, à joindre au rapport d'essai : tout ce qui s'affiche est aussi écrit ici
try { Start-Transcript -Append -LiteralPath (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AetherOS-preparation.log') | Out-Null } catch { }
# Le journal est refermé quoi qu'il arrive (« exit » compris) : sinon la console continue d'y écrire après le script.
# Tout le reste du script tient dans ce « try », laissé sans retrait.
try {
# Sans -Choix, on reprend le rapport qu'analyse.ps1 laisse sur le bureau, s'il existe
if (-not $Choix) {
    $parDefaut = Join-Path ([Environment]::GetFolderPath('Desktop')) 'AetherOS-analyse.json'
    if (Test-Path -LiteralPath $parDefaut) { $Choix = $parDefaut }
}
$ETAT = Join-Path $env:ProgramData 'AetherOS\preparation.json'
$TYPE_LINUX = '{0FC63DAF-8483-4772-8E79-3D69D8477DE4}'   # partition que Windows laisse tranquille
$TYPE_EFI = '{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}'
$NOM_ENTREE = 'AetherOS installateur'
$MARGE = 16MB

function Dire($texte) { Write-Host $texte }
function Etape($texte) { Write-Host "  - $texte" }
function Arret($texte) { Write-Host ''; Write-Host "IMPOSSIBLE : $texte" -ForegroundColor Red; exit 1 }
function Taille($o) { if ($o -ge 1GB) { '{0:N1} Go' -f ($o / 1GB) } else { '{0:N0} Mo' -f ($o / 1MB) } }
function EstAdmin {
    $moi = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    return $moi.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# ------------------------------------------------------------------ écriture brute sur le disque
# .NET ne sait pas ouvrir un disque physique : on passe par CreateFile de Windows.
Add-Type -Namespace Aether -Name Disque -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string nom, uint acces, uint partage,
    IntPtr securite, uint creation, uint attributs, IntPtr modele);
'@

function OuvrirDisque([int]$numero, [bool]$ecriture) {
    # GENERIC_READ | GENERIC_WRITE (0xC0000000) ou GENERIC_READ (0x80000000), écrits en décimal :
    # PowerShell lit un hexadécimal de 32 bits comme un entier signé, que [uint32] refuse.
    $acces = if ($ecriture) { 3221225472 } else { 2147483648 }
    $h = [Aether.Disque]::CreateFile("\\.\PhysicalDrive$numero", [uint32]$acces, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    if ($h.IsInvalid) { throw "ouverture du disque $numero refusée (code $([Runtime.InteropServices.Marshal]::GetLastWin32Error()))" }
    $mode = if ($ecriture) { [IO.FileAccess]::ReadWrite } else { [IO.FileAccess]::Read }
    return New-Object IO.FileStream($h, $mode, 4MB)
}

function EmpreinteFlux($flux, [long]$longueur) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $tampon = New-Object byte[] (4MB)
    $reste = $longueur
    while ($reste -gt 0) {
        $lu = $flux.Read($tampon, 0, [int][Math]::Min([long]$tampon.Length, [long]$reste))
        if ($lu -le 0) { throw 'lecture interrompue' }
        [void]$sha.TransformBlock($tampon, 0, $lu, $null, 0)
        $reste -= $lu
    }
    [void]$sha.TransformFinalBlock($tampon, 0, 0)
    return -join ($sha.Hash | ForEach-Object { $_.ToString('x2') })
}

# ------------------------------------------------------------------ retour en arrière
if ($Annuler) {
    if (-not (EstAdmin)) { Arret 'ouvrez la console en tant qu''administrateur.' }
    if (-not (Test-Path $ETAT)) { Arret "aucune préparation enregistrée sur ce PC ($ETAT introuvable)." }
    $e = Get-Content -Raw -Encoding UTF8 $ETAT | ConvertFrom-Json
    Dire 'Retour en arrière'
    $installe = $false
    if ($e.entree) { & bcdedit /delete $e.entree /f | Out-Null; Etape "entrée de démarrage de l'installateur retirée" }
    if ($e.dossierEfi) {
        $esp = Get-Partition -DiskNumber $e.disque | Where-Object GptType -eq $TYPE_EFI | Select-Object -First 1
        $lettre = (69..90 | ForEach-Object { [char]$_ } | Where-Object { -not (Test-Path "${_}:\") } | Select-Object -Last 1)
        $esp | Add-PartitionAccessPath -AccessPath "${lettre}:\"
        try {
            # Une fois AetherOS installé, ce dossier contient SON chargeur de démarrage : on n'y touche plus.
            # Celui de l'installateur se reconnaît à son menu, qui démarre le système d'installation.
            $menu = "${lettre}:\$($e.dossierEfi)\grub.cfg"
            $installe = (Test-Path -LiteralPath $menu) -and -not (Select-String -LiteralPath $menu -SimpleMatch 'root=live:' -Quiet)
            if ($installe) { Etape 'AetherOS est installé : son chargeur de démarrage est laissé en place' }
            elseif (Test-Path -LiteralPath "${lettre}:\$($e.dossierEfi)") {
                Remove-Item -LiteralPath "${lettre}:\$($e.dossierEfi)" -Recurse -Force; Etape "chargeur de démarrage retiré"
            }
        }
        finally { $esp | Remove-PartitionAccessPath -AccessPath "${lettre}:\" }
    }
    $p = if ($e.partition) { Get-Partition -DiskNumber $e.disque | Where-Object { $_.Guid -eq $e.partition } }
    if ($p) {
        if ($p.GptType -ne $TYPE_LINUX -or $p.Size -ne [long]$e.taille) { Arret 'la partition enregistrée ne correspond plus : rien n''a été supprimé.' }
        $p | Remove-Partition -Confirm:$false
        Etape "partition de l'installateur supprimée"
    }
    # l'espace libre qui suit la partition de Windows lui est rendu, que la partition ait été créée ou non
    $actuelle = (Get-Partition -DriveLetter $e.lettre).Size
    $max = (Get-PartitionSupportedSize -DriveLetter $e.lettre).SizeMax
    if ($max -gt $actuelle) {
        Resize-Partition -DriveLetter $e.lettre -Size $max
        Etape "espace rendu à Windows ($(Taille ($max - $actuelle)))"
    }
    if ($e.demarrageRapide -and $installe) {
        Etape 'démarrage rapide de Windows laissé désactivé (nécessaire tant qu''AetherOS est installé à côté)'
    } elseif ($e.demarrageRapide) {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' HiberbootEnabled 1
        Etape 'démarrage rapide de Windows réactivé'
    }
    Remove-Item -LiteralPath $ETAT -Force
    Dire $(if ($installe) { 'Terminé : la place de l''installateur est rendue à Windows. AetherOS reste installé.' }
           else { 'Terminé : le PC est revenu à son état d''avant la préparation.' })
    exit 0
}

# ------------------------------------------------------------------ vérifications (aucune modification)
Dire ''
Dire $(if ($Appliquer) { 'PRÉPARATION DU PC POUR AETHEROS' } else { 'SIMULATION : rien ne sera modifié' })
Dire ''
if (-not $Iso) { Arret 'indiquez l''installateur avec -Iso.' }
if (-not (Test-Path -LiteralPath $Iso)) { Arret "fichier introuvable : $Iso" }
$Iso = (Resolve-Path -LiteralPath $Iso).Path
$tailleIso = (Get-Item -LiteralPath $Iso).Length
if ($tailleIso % 512 -ne 0 -or $tailleIso -lt 1GB) { Arret 'ce fichier ne ressemble pas à une ISO d''AetherOS.' }
if (Test-Path -LiteralPath $ETAT) { Arret 'ce PC est déjà préparé. Redémarrez pour lancer l''installateur, ou annulez avec -Annuler.' }

$uefi = ($env:firmware_type -eq 'UEFI') -or (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State')
if (-not $uefi) { Arret 'ce PC démarre en mode ancien (BIOS). AetherOS demande l''UEFI, par cette préparation comme par clé USB.' }

$lettre = $env:SystemDrive.TrimEnd(':')
$windows = Get-Partition -DriveLetter $lettre
$disque = Get-Disk -Number $windows.DiskNumber
if ($disque.PartitionStyle -ne 'GPT') { Arret 'le disque de Windows n''utilise pas une table GPT.' }
$esp = Get-Partition -DiskNumber $disque.Number | Where-Object GptType -eq $TYPE_EFI | Select-Object -First 1
if (-not $esp) { Arret 'partition système EFI introuvable sur le disque de Windows.' }
$chiffre = (New-Object -ComObject Shell.Application).NameSpace("${lettre}:").Self.ExtendedProperty('System.Volume.BitLockerProtection')
if ($chiffre -in 1, 3, 5) { Arret 'le disque de Windows est chiffré par BitLocker. Désactivez BitLocker, attendez la fin du déchiffrement, puis relancez.' }
# Le « chiffrement de l'appareil » de Windows 11 chiffre aussi le disque sans que la protection soit
# active : seul l'état du volume le dit (lecture réservée à l'administrateur).
if (EstAdmin) {
    $etatChiffre = try { [string](Get-BitLockerVolume -MountPoint "${lettre}:" -ErrorAction Stop).VolumeStatus } catch { '' }
    if ($etatChiffre -and $etatChiffre -ne 'FullyDecrypted') {
        Arret "le disque de Windows est chiffré (état : $etatChiffre). Désactivez le chiffrement de l'appareil (Paramètres, Confidentialité et sécurité), attendez la fin du déchiffrement, puis relancez."
    }
}

# l'empreinte publiée à côté de l'ISO, si elle est là, doit correspondre
$fichierEmpreinte = "$Iso.sha256"
$attendue = if (Test-Path -LiteralPath $fichierEmpreinte) { ((Get-Content -LiteralPath $fichierEmpreinte -TotalCount 1) -split '\s+')[0].ToLower() } else { '' }
Etape "installateur : $(Split-Path -Leaf $Iso), $(Taille $tailleIso)"
$flux = [IO.File]::OpenRead($Iso)
try { $empreinte = EmpreinteFlux $flux $tailleIso } finally { $flux.Dispose() }
if ($attendue -and $attendue -ne $empreinte) { Arret 'l''empreinte de l''ISO ne correspond pas à celle publiée : téléchargement abîmé ou modifié.' }
Etape $(if ($attendue) { 'empreinte vérifiée' } else { 'empreinte non vérifiée (fichier .sha256 absent)' })

$besoin = [long]([Math]::Ceiling(($tailleIso + $MARGE) / 1MB) * 1MB)
$volume = Get-Volume -DriveLetter $lettre

# Place d'AetherOS à côté de Windows : libérée ici, par Windows lui-même, pour que l'installateur
# n'ait pas à toucher à la partition de Windows. 64 Go pour le système, plus les dossiers à importer.
# Windows garde au moins 20 Go libres ; si la place manque, rien n'est réservé et on le dit.
$aImporter = 0
if ($Choix) {
    if (-not (Test-Path -LiteralPath $Choix)) { Arret "fichier des choix introuvable : $Choix" }
    $aImporter = [long](Get-Content -Raw -Encoding UTF8 -LiteralPath $Choix | ConvertFrom-Json).aTransferer
}
if ($EspaceGo -gt 0 -and $EspaceGo -lt 32) { Arret '-EspaceGo : 32 au minimum pour AetherOS (ou 0 pour ne rien réserver).' }
# Sans -EspaceGo, la place s'adapte : 64 Go (plus les dossiers à importer) si le disque les a, sinon ce
# qui reste, jusqu'au minimum d'AetherOS (32 Go, plus les dossiers).
$ideal = [long](64GB + $aImporter * 1.1)
$plancher = [long](32GB + $aImporter * 1.1)
$voulu = if ($EspaceGo -ge 0) { [long]$EspaceGo * 1GB } else { $ideal }
$possible = $volume.SizeRemaining - $besoin - 20GB
$espace = if ($voulu -le $possible) { $voulu } elseif ($EspaceGo -lt 0 -and $possible -ge $plancher) { $possible } else { 0 }
$espace = [long]([Math]::Floor($espace / 1MB) * 1MB)
$reduction = $besoin + $espace
if ($espace -eq 0 -and $EspaceGo -ne 0) {
    $faute = if ($EspaceGo -gt 0) { $voulu } else { $plancher }
    Arret "pas assez de place libre sur ${lettre}: pour installer AetherOS à côté de Windows (il faudrait $(Taille ($besoin + $faute + 20GB)) libres, il reste $(Taille $volume.SizeRemaining)). Libérez de la place ou utilisez une clé USB."
}
if ($volume.SizeRemaining -lt $besoin + 20GB) { Arret "pas assez de place libre sur ${lettre}: (il faut $(Taille ($besoin + 20GB)), il reste $(Taille $volume.SizeRemaining))." }
$reductible = $null
if (EstAdmin) {
    $reductible = $windows.Size - (Get-PartitionSupportedSize -DriveLetter $lettre).SizeMin
    if ($reductible -lt $besoin) { Arret "Windows ne peut réduire sa partition que de $(Taille $reductible) (fichiers inamovibles en fin de disque). Il en faut $(Taille $besoin)." }
    if ($reductible -lt $reduction -and $EspaceGo -lt 0 -and ($reductible - $besoin) -ge $plancher) {
        # Windows ne peut pas céder autant (fichiers inamovibles en fin de disque) : on prend ce qu'il peut céder
        $espace = [long]([Math]::Floor(($reductible - $besoin) / 1MB) * 1MB); $reduction = $besoin + $espace
    } elseif ($reductible -lt $reduction -and $EspaceGo -ne 0) {
        Arret "Windows ne peut réduire sa partition que de $(Taille $reductible) (fichiers inamovibles en fin de disque) : il en faut au moins $(Taille ($besoin + $(if ($EspaceGo -gt 0) { $voulu } else { $plancher }))) pour l'installateur et AetherOS. Utilisez une clé USB."
    }
}
$libreEsp = (Get-Volume -Partition $esp).SizeRemaining
$rapide = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -ErrorAction SilentlyContinue).HiberbootEnabled -eq 1
$secure = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' -ErrorAction SilentlyContinue).UEFISecureBootEnabled -eq 1

Dire ''
Dire 'Ce PC'
Etape "disque de Windows : n° $($disque.Number), $($disque.FriendlyName), $(Taille $disque.Size)"
Etape "partition ${lettre}: $(Taille $windows.Size), dont $(Taille $volume.SizeRemaining) libres"
Etape "partition système EFI : $(Taille $esp.Size)$(if ($libreEsp) { ", $(Taille $libreEsp) libres" })"
Etape "Secure Boot : $(if ($secure) { 'actif' } else { 'inactif' })"
Dire ''
Dire 'Ce qui sera fait'
Etape "réduire ${lettre}: de $(Taille $reduction) (il restera $(Taille ($volume.SizeRemaining - $reduction)) libres pour Windows)"
if ($null -eq $reductible) { Etape '  (possibilité de réduction non vérifiée : relancez en administrateur pour la vérifier)' }
Etape "créer une partition de $(Taille $besoin) et y écrire l'installateur"
if ($espace -gt 0) {
    Etape "laisser $(Taille $espace) libres pour AetherOS à côté de Windows$(if ($aImporter) { " (dont $(Taille $aImporter) de dossiers à importer)" })"
    # $espace est arrondi au Mo : sans cette marge, 64,0 Go passaient pour « moins que conseillé »
    if ($EspaceGo -lt 0 -and $espace -lt $ideal - 1MB) { Etape "  (moins que les $(Taille $ideal) conseillés : le disque n'a pas plus de place à donner)" }
}
else { Etape 'aucune place réservée pour AetherOS (-EspaceGo 0) : il faudra l''installer sur un autre disque' }
Etape 'copier le chargeur de démarrage d''AetherOS sur la partition système EFI (environ 7 Mo)'
if ($libreEsp -and $libreEsp -lt 12MB) { Arret 'la partition système EFI n''a pas 12 Mo libres pour le chargeur de démarrage.' }
if ($rapide) { Etape 'désactiver le démarrage rapide de Windows (sinon AetherOS ne peut pas lire le disque de Windows)' }
Etape "ajouter l'entrée de démarrage « $NOM_ENTREE », utilisée une seule fois"
if ($Choix) { Etape "remettre à l'installateur le rapport d'analyse ($(Split-Path -Leaf $Choix)) : dossiers et logiciels à reprendre" }
else { Etape 'aucun rapport d''analyse : rien ne sera repris de Windows (lancez d''abord analyse.ps1)' }
Dire ''
Dire 'Ce qui ne sera pas fait : aucun fichier effacé, Windows reste installé et démarrable.'
Dire ''
if (-not $Appliquer) {
    Dire 'Simulation terminée. Pour préparer réellement : même commande avec -Appliquer, dans une console administrateur.'
    exit 0
}

# ------------------------------------------------------------------ préparation réelle
if (-not (EstAdmin)) { Arret 'ouvrez la console en tant qu''administrateur.' }
$reponse = Read-Host 'Tapez OUI pour lancer la préparation'
if ($reponse -cne 'OUI') { Dire 'Abandon : rien n''a été modifié.'; exit 0 }

# Attention : PowerShell confond majuscules et minuscules dans les noms de variables. La table
# ci-dessous ne doit pas s'appeler $etat : elle écraserait $ETAT, le chemin du fichier d'état.
New-Item -ItemType Directory -Force -Path (Split-Path $ETAT) | Out-Null
$memo = [ordered]@{ date = (Get-Date).ToString('s'); disque = $disque.Number; lettre = $lettre; taille = $besoin
                    partition = ''; entree = ''; dossierEfi = ''; demarrageRapide = [bool]$rapide }
function NoterEtat { $memo | ConvertTo-Json | Set-Content -LiteralPath $ETAT -Encoding UTF8 }

try {
    if ($rapide) {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' HiberbootEnabled 0
        Etape 'démarrage rapide désactivé'
    }

    NoterEtat      # noté avant toute modification du disque : -Annuler sait alors toujours quoi défaire
    Resize-Partition -DriveLetter $lettre -Size ($windows.Size - $reduction)
    Etape "partition ${lettre}: réduite"
    $nouvelle = New-Partition -DiskNumber $disque.Number -Size $besoin -GptType $TYPE_LINUX
    $nouvelle = Get-Partition -DiskNumber $disque.Number -PartitionNumber $nouvelle.PartitionNumber
    $memo.partition = [string]$nouvelle.Guid; $memo.taille = [long]$nouvelle.Size; NoterEtat
    Etape "partition de l'installateur créée (n° $($nouvelle.PartitionNumber))"

    # Garde-fous avant d'écrire sur le disque : la partition est bien la nôtre, assez grande,
    # et elle se trouve après celle de Windows, pas dedans.
    $apres = Get-Partition -DriveLetter $lettre
    if ($nouvelle.GptType -ne $TYPE_LINUX) { throw 'la partition créée n''a pas le type attendu' }
    if ($nouvelle.Size -lt $tailleIso) { throw 'la partition créée est trop petite' }
    if ($nouvelle.Offset -lt ($apres.Offset + $apres.Size)) { throw 'la partition créée chevauche celle de Windows' }
    if ($nouvelle.Offset % 512 -ne 0) { throw 'la partition créée est mal alignée' }

    Etape 'écriture de l''installateur (plusieurs minutes)...'
    $source = [IO.File]::OpenRead($Iso)
    $cible = OuvrirDisque $disque.Number $true
    try {
        [void]$cible.Seek([long]$nouvelle.Offset, [IO.SeekOrigin]::Begin)
        $tampon = New-Object byte[] (4MB)
        $reste = $tailleIso
        while ($reste -gt 0) {
            $part = [int][Math]::Min([long]$tampon.Length, [long]$reste)
            $lu = 0
            while ($lu -lt $part) {
                $n = $source.Read($tampon, $lu, $part - $lu)
                if ($n -le 0) { throw 'lecture de l''ISO interrompue' }
                $lu += $n
            }
            # Un disque s'écrit par secteurs entiers (512 ou 4096 octets) : le dernier bloc est complété de zéros
            $bloc = [int]([Math]::Ceiling($lu / 4096) * 4096)
            if ($bloc -gt $lu) { [Array]::Clear($tampon, $lu, $bloc - $lu) }
            $cible.Write($tampon, 0, $bloc)
            $reste -= $lu
            $fait = $tailleIso - $reste
            Write-Progress -Activity 'Écriture de l''installateur' -Status "$(Taille $fait) sur $(Taille $tailleIso)" -PercentComplete ([int](100 * $fait / $tailleIso))
        }
        Write-Progress -Activity 'Écriture de l''installateur' -Completed
        $cible.Flush()
    } finally { $cible.Dispose(); $source.Dispose() }

    $relecture = OuvrirDisque $disque.Number $false
    try {
        [void]$relecture.Seek([long]$nouvelle.Offset, [IO.SeekOrigin]::Begin)
        $relue = EmpreinteFlux $relecture $tailleIso
    } finally { $relecture.Dispose() }
    if ($relue -ne $empreinte) { throw 'l''installateur relu sur le disque ne correspond pas à l''ISO' }
    Etape 'installateur écrit et relu : identique à l''ISO'

    # Chargeur de démarrage : celui de l'ISO, signé, copié tel quel dans son dossier d'origine
    $image = Mount-DiskImage -ImagePath $Iso -PassThru
    $lettreIso = $null
    foreach ($essai in 1..10) {
        $lettreIso = ($image | Get-Volume).DriveLetter
        if ($lettreIso) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $lettreIso) { Dismount-DiskImage -ImagePath $Iso | Out-Null; throw 'Windows n''a pas donné de lettre à l''ISO montée' }
    if (-not (Test-Path "${lettreIso}:\EFI\fedora\shimx64.efi")) { Dismount-DiskImage -ImagePath $Iso | Out-Null; throw 'chargeur de démarrage introuvable dans l''ISO (EFI\fedora\shimx64.efi)' }
    $lettreEsp = (69..90 | ForEach-Object { [char]$_ } | Where-Object { -not (Test-Path "${_}:\") } | Select-Object -Last 1)
    $esp | Add-PartitionAccessPath -AccessPath "${lettreEsp}:\"
    try {
        if (Test-Path "${lettreEsp}:\EFI\fedora") { throw 'un dossier EFI\fedora existe déjà sur ce PC (un Linux est déjà installé ?)' }
        Copy-Item -LiteralPath "${lettreIso}:\EFI\fedora" -Destination "${lettreEsp}:\EFI\fedora" -Recurse
        $memo.dossierEfi = 'EFI\fedora'; NoterEtat
        if ($Choix -and (Test-Path -LiteralPath $Choix)) { Copy-Item -LiteralPath $Choix -Destination "${lettreEsp}:\EFI\fedora\migration.json" }
    } finally {
        $esp | Remove-PartitionAccessPath -AccessPath "${lettreEsp}:\"
        Dismount-DiskImage -ImagePath $Iso | Out-Null
    }
    Etape 'chargeur de démarrage copié'

    # Entrée de démarrage : copie de celle de Windows, pointée sur le chargeur d'AetherOS, jouée une seule fois
    $sortie = & bcdedit /copy '{bootmgr}' /d $NOM_ENTREE
    $guid = [regex]::Match(($sortie -join ' '), '\{[0-9a-fA-F-]{36}\}').Value
    if (-not $guid) { throw "bcdedit n'a pas créé l'entrée : $sortie" }
    $memo.entree = $guid; NoterEtat
    $sortie = & bcdedit /set $guid path '\EFI\fedora\shimx64.efi'
    if ($LASTEXITCODE -ne 0) { throw "bcdedit n'a pas réglé le chemin du chargeur : $sortie" }
    $sortie = & bcdedit /set '{fwbootmgr}' bootsequence $guid
    if ($LASTEXITCODE -ne 0) { throw "bcdedit n'a pas programmé le prochain démarrage : $sortie" }
    Etape "entrée de démarrage ajoutée ($guid)"
}
catch {
    Write-Host ''
    Write-Host "ÉCHEC : $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Windows n''a pas été touché au-delà de ce qui est listé ci-dessus. Pour tout remettre en état : preparer.ps1 -Annuler'
    exit 1
}

Dire ''
Dire 'Le PC est prêt. Au prochain redémarrage, il lancera l''installateur d''AetherOS.'
Dire 'Si vous quittez l''installateur sans installer, le PC redémarrera sous Windows ; -Annuler rend alors l''espace.'
if ($Redemarrer) { & shutdown /r /t 5 /c 'Redémarrage vers l''installateur AetherOS' }
} finally { try { Stop-Transcript | Out-Null } catch { } }
