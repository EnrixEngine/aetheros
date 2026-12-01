@echo off
rem Revenir sur AetherOS : redemarre ce PC sur AetherOS, une seule fois.
rem Rien n'est modifie durablement dans le demarrage de Windows.
net session >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t = Get-Content -Raw -LiteralPath '%~f0'; Invoke-Expression $t.Substring($t.LastIndexOf('#POWERSHELL'))"
exit /b

#POWERSHELL
Add-Type -AssemblyName System.Windows.Forms
function Dire($texte) { [void][System.Windows.Forms.MessageBox]::Show($texte, 'Revenir sur AetherOS') }

# Les entrees de demarrage de la carte mere (ou un fichier d'exemple, pour les essais)
if ($env:AETHEROS_ESSAI) { $sortie = Get-Content -Raw -LiteralPath $env:AETHEROS_ESSAI }
else { $sortie = (bcdedit /enum firmware | Out-String) }

$cible = $null
foreach ($bloc in ($sortie -split '(\r?\n){2,}')) {
    if ($bloc -notmatch '(?im)^(description|path)\s+.*(aetheros|fedora|bazzite)') { continue }
    $m = [regex]::Match($bloc, '\{[0-9a-fA-F-]{36}\}')
    if ($m.Success) { $cible = $m.Value; break }
}

if ($env:AETHEROS_ESSAI) { Write-Output "cible=$cible"; return }
if (-not $cible) {
    Dire "AetherOS n'a pas ete trouve dans les entrees de demarrage de ce PC."
    return
}
bcdedit /set '{fwbootmgr}' bootsequence $cible | Out-Null
if ($LASTEXITCODE -ne 0) {
    Dire "Le demarrage sur AetherOS n'a pas pu etre prepare."
    return
}
shutdown /r /t 0
