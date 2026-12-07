@echo off
rem Desinstaller AetherOS : supprime les partitions d'AetherOS et rend leur place a Windows.
rem A lancer depuis Windows. Rien n'est supprime avant que vous ayez tape DESINSTALLER.
rem Cet outil ne connait que l'installation d'AetherOS d'ou il a ete obtenu (Parametres > Systeme).
set "AETHEROS_OUTIL=%~f0"
net session >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process -FilePath $env:AETHEROS_OUTIL -Verb RunAs"
    exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t = Get-Content -Raw -LiteralPath $env:AETHEROS_OUTIL; Invoke-Expression $t.Substring($t.LastIndexOf('#POWERSHELL'))"
exit /b

#POWERSHELL
$ErrorActionPreference = 'Stop'
# La fiche de l'installation, ecrite par AetherOS : ses partitions, par identifiant unique et par taille.
$FICHE = '@@FICHE@@'
$TYPE_EFI = 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
# Types de partition de Windows (donnees, reserve, recuperation, stockage) : jamais supprimes.
$TYPES_WINDOWS = @('ebd0a0a2-b9e5-4433-87c0-68b6b72699c7', 'e3c9e316-0b5c-4db8-817d-f92df00215ae',
                   'de94bba4-06d1-4d40-a16a-bfd50179d6ac', '5808c8aa-7e8f-42e0-85d2-e1e90434cfb3',
                   'af9b60a0-1431-4f62-bc68-3311714a69ad')

function Dire($texte) { Write-Host $texte }
function Fin($texte) {
    Write-Host ''
    Write-Host $texte
    Write-Host ''
    [void](Read-Host 'Appuyez sur Entree pour fermer cette fenetre')
    exit
}
function Taille($o) { if ($o -ge 1GB) { '{0:N1} Go' -f ($o / 1GB) } else { '{0:N0} Mo' -f ($o / 1MB) } }
function Nu($g) { return ([string]$g).Trim('{}').ToLower() }
function Lettre($p) { return ([string]$p.DriveLetter).Trim([char]0).Trim() }
function Retrouver($toutes, $guid) {
    $g = Nu $guid
    if (-not $g) { return @() }
    return @($toutes | Where-Object { $_.Guid -and ((Nu $_.Guid) -eq $g) })
}

$e = $null
try { $e = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($FICHE)) | ConvertFrom-Json } catch { }
if (-not $e -or -not $e.partitions) {
    Fin 'Cet outil est incomplet. Obtenez-le de nouveau depuis AetherOS : Parametres > Systeme > Double demarrage.'
}

Dire ''
Dire 'DESINSTALLER AETHEROS'
Dire "Outil obtenu le $($e.date) sur l'ordinateur ""$($e.ordinateur)""."
Dire ''

# ------------------------------------------------------------------ ce qui serait supprime (aucune modification)
$toutes = @(Get-Partition)
$cibles = @()
$refus = ''
foreach ($v in @($e.partitions)) {
    $p = @(Retrouver $toutes $v.guid)
    if ($p.Count -eq 0) { continue }                      # deja supprimee
    if ($p.Count -gt 1) { $refus = 'deux partitions portent le meme identifiant'; break }
    $p = $p[0]
    $type = Nu $p.GptType
    if (($TYPES_WINDOWS -contains $type) -or ($type -eq $TYPE_EFI)) { $refus = 'une partition designee porte un type de Windows'; break }
    if ([Math]::Abs([long]$p.Size - [long]$v.taille) -gt 1MB) { $refus = 'une partition designee n''a plus la taille attendue'; break }
    if ((Lettre $p) -ne '') { $refus = "une partition designee est un lecteur de Windows ($(Lettre $p):)"; break }
    if ($p.IsBoot -or $p.IsSystem) { $refus = 'une partition designee sert au demarrage de Windows'; break }
    $cibles += $p
}
if ($refus) { Fin "ARRET : $refus. Rien n'a ete modifie." }
if ($cibles.Count -eq 0) {
    Fin "Aucune partition d'AetherOS n'a ete retrouvee sur ce PC : il est deja desinstalle, ou cet outil vient d'un autre ordinateur. Rien n'a ete modifie."
}

# La partition de demarrage (EFI) : celle de Windows est gardee, on n'y retire que le dossier d'AetherOS ;
# une partition EFI creee pour AetherOS seul (autre disque que Windows) est supprimee avec lui.
$esp = $null
$espSeule = $false
$dossierANous = $false
if ($e.efi -and $e.efi.guid) {
    $trouvee = @(Retrouver $toutes $e.efi.guid)
    if ($trouvee.Count -eq 1 -and ((Nu $trouvee[0].GptType) -eq $TYPE_EFI)) { $esp = $trouvee[0] }
}
if ($esp) {
    try {
        $lettre = (69..90 | ForEach-Object { [char]$_ } | Where-Object { -not (Test-Path "${_}:\") } | Select-Object -Last 1)
        $esp | Add-PartitionAccessPath -AccessPath "${lettre}:\"
        try {
            $windowsDessus = Test-Path -LiteralPath "${lettre}:\EFI\Microsoft"
            $espSeule = (-not $windowsDessus) -and (-not $esp.IsSystem) -and (-not $esp.IsBoot) -and ([Math]::Abs([long]$esp.Size - [long]$e.efi.taille) -le 1MB)
            if ($e.dossierEfi -and $e.uuidDemarrage) {
                foreach ($nom in @('grub.cfg', 'bootuuid.cfg')) {
                    $f = "${lettre}:\$($e.dossierEfi)\$nom"
                    if ((Test-Path -LiteralPath $f) -and (Select-String -LiteralPath $f -SimpleMatch ([string]$e.uuidDemarrage) -Quiet)) { $dossierANous = $true }
                }
            }
        }
        finally { $esp | Remove-PartitionAccessPath -AccessPath "${lettre}:\" }
    }
    catch {
        # partition de demarrage illisible : on n'y touche pas, et l'entree de demarrage reste
        $esp = $null; $espSeule = $false; $dossierANous = $false
    }
}

# Le lecteur de Windows qui precede la place d'AetherOS la recupere.
$retirees = @($cibles)
if ($espSeule) { $retirees += $esp }
$agrandir = @()
foreach ($w in @($toutes | Where-Object { (Lettre $_) -ne '' })) {
    $fin = [long]$w.Offset + [long]$w.Size
    $suite = @($retirees | Where-Object { $_.DiskNumber -eq $w.DiskNumber -and [long]$_.Offset -ge $fin -and ([long]$_.Offset - $fin) -le 64MB })
    if ($suite.Count -gt 0) { $agrandir += $w }
}

Dire 'Ce qui sera supprime, definitivement :'
foreach ($p in $retirees) {
    $d = Get-Disk -Number $p.DiskNumber
    $quoi = if ($espSeule -and $p.Guid -eq $esp.Guid) { 'demarrage d''AetherOS' } else { 'AetherOS' }
    Dire ("  - disque {0} ({1}), partition {2}, {3} : {4}" -f $p.DiskNumber, $d.FriendlyName, $p.PartitionNumber, (Taille $p.Size), $quoi)
}
Dire ''
Dire 'Tous les fichiers ranges dans AetherOS (documents, jeux, reglages) seront perdus.'
Dire 'Windows, ses lecteurs et leurs fichiers ne sont pas touches.'
foreach ($w in $agrandir) { Dire "Le lecteur $(Lettre $w): recuperera la place liberee a sa suite." }
if ($agrandir.Count -eq 0) { Dire 'La place liberee restera non allouee : vous pourrez l''attribuer dans Gestion des disques.' }
Dire ''
if ($env:AETHEROS_ESSAI) { Fin 'Simulation : rien n''a ete modifie.' }
$mot = Read-Host 'Pour desinstaller, tapez DESINSTALLER puis Entree (toute autre reponse : rien n''est modifie)'
if ($mot -cne 'DESINSTALLER') { Fin 'Rien n''a ete modifie.' }

# ------------------------------------------------------------------ desinstallation
$etape = 'le retrait de l''entree de demarrage'
try {
    Dire ''
    # 1. l'entree de demarrage d'AetherOS dans la carte mere (seulement si son dossier est bien le notre)
    if ($e.dossierEfi -and ($espSeule -or $dossierANous)) {
        $chemin = [regex]::Escape('\' + [string]$e.dossierEfi + '\')
        $sortie = (bcdedit /enum firmware | Out-String)
        foreach ($bloc in ($sortie -split '(\r?\n){2,}')) {
            if ($bloc -notmatch $chemin) { continue }
            if ($bloc -match '\\EFI\\Microsoft\\' -or $bloc -match '\{bootmgr\}' -or $bloc -match '\{fwbootmgr\}') { continue }
            $m = [regex]::Match($bloc, '\{[0-9a-fA-F-]{36}\}')
            if ($m.Success) { & bcdedit /delete $m.Value /f | Out-Null; Dire '  - entree de demarrage d''AetherOS retiree' }
        }
    } else {
        Dire '  - entree de demarrage laissee en place (elle n''a pas pu etre reconnue avec certitude ; elle ne gene pas Windows)'
    }
    # 2. le dossier d'AetherOS sur la partition de demarrage de Windows
    $etape = 'le retrait du chargeur de demarrage'
    if ($esp -and (-not $espSeule) -and $dossierANous) {
        $lettre = (69..90 | ForEach-Object { [char]$_ } | Where-Object { -not (Test-Path "${_}:\") } | Select-Object -Last 1)
        $esp | Add-PartitionAccessPath -AccessPath "${lettre}:\"
        try {
            $dossier = "${lettre}:\$($e.dossierEfi)"
            if (Test-Path -LiteralPath $dossier) { Remove-Item -LiteralPath $dossier -Recurse -Force; Dire '  - chargeur de demarrage d''AetherOS retire' }
        }
        finally { $esp | Remove-PartitionAccessPath -AccessPath "${lettre}:\" }
    }
    # 3. les partitions d'AetherOS
    $etape = 'la suppression des partitions'
    foreach ($p in $retirees) {
        Remove-Partition -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -Confirm:$false
        Dire ("  - partition {0} du disque {1} supprimee ({2})" -f $p.PartitionNumber, $p.DiskNumber, (Taille $p.Size))
    }
}
catch {
    Fin "ARRET pendant $etape : $($_.Exception.Message) Ce qui est liste au-dessus a ete fait, le reste est inchange. Vous pouvez relancer cet outil."
}
# 4. la place rendue au lecteur de Windows qui precede
foreach ($w in $agrandir) {
    try {
        $max = (Get-PartitionSupportedSize -DiskNumber $w.DiskNumber -PartitionNumber $w.PartitionNumber).SizeMax
        if ($max -gt ([long]$w.Size + 16MB)) {
            Resize-Partition -DiskNumber $w.DiskNumber -PartitionNumber $w.PartitionNumber -Size $max
            Dire "  - place rendue au lecteur $(Lettre $w): ($(Taille ($max - [long]$w.Size)))"
        }
    }
    catch { Dire "  - la place n'a pas pu etre rendue au lecteur $(Lettre $w): ; faites-le dans Gestion des disques (Etendre le volume)" }
}
Fin 'AetherOS est desinstalle. Ce PC demarre de nouveau directement sous Windows.'
