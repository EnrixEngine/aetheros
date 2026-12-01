"""Écrit l'outil Windows « Revenir sur AetherOS » (fins de ligne Windows, encodage ASCII).

C'est le pendant du bouton « Redémarrer sous Windows » : lancé depuis Windows, il demande à la
carte mère de démarrer AetherOS une seule fois, puis redémarre.

    python distro/outils/retour_windows.py
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "system_files", "usr", "share", "aetheros", "windows")

CMD = r'''@echo off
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
'''

LISEZMOI = '''Revenir sur AetherOS
====================

Copiez le fichier "Revenir sur AetherOS.cmd" sur le bureau de Windows.

Un double-clic redemarre le PC sur AetherOS, une seule fois : rien n'est modifie
durablement dans le demarrage de Windows. Windows demande une confirmation
d'administrateur, necessaire pour choisir le systeme du prochain demarrage.

Depuis AetherOS, le chemin inverse est le bouton "Redemarrer sous Windows"
(Parametres > Systeme).
'''

os.makedirs(OUT, exist_ok=True)
for name, text in (("Revenir sur AetherOS.cmd", CMD), ("LISEZMOI.txt", LISEZMOI)):
    with open(os.path.join(OUT, name), "w", encoding="ascii", newline="\r\n") as f:
        f.write(text)
print("outil Windows ecrit dans", os.path.normpath(OUT))
