# Partie UTILISATEUR de l'installation du compte agent, SANS admin, a lancer
# APRES agent-setup-admin.ps1 dans ta fenetre PowerShell normale :
#   powershell -ExecutionPolicy Bypass -File scripts\agent-setup.ps1 [-Jeton]
# Range le mot de passe remis dans ton coffre et efface le fichier, copie le CLI
# du SDK, donne la lecture-execution sur les outils. Avec -Jeton (ou
# `tessera.ps1 agent jeton`), lit un jeton `claude setup-token` dans le
# presse-papiers et le range sous AGENT_OAUTH_TOKEN.
param([switch]$Jeton)
$ErrorActionPreference = 'Stop'
$Compte  = 'tessera-agent'
$Moi     = $env:USERPROFILE
$Racine  = Split-Path -Parent $PSScriptRoot
$PyVenv  = Join-Path $Racine 'backend\.venv\Scripts\python.exe'
$Partage = 'C:\ProgramData\Tessera'
$Remise  = Join-Path $Partage 'remise-mot-de-passe.txt'
$Outils  = Join-Path $Partage 'toolchain'
# Meme version que @playwright/test du frontend (frontend/package.json).
$VersionPlaywright = '1.65.1'

$id = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if ($id.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Ce script se lance SANS admin, depuis ta fenetre normale.'
}
if (-not (Test-Path $PyVenv)) { throw "Introuvable : $PyVenv (lance d'abord tessera.ps1 setup)" }

function Save-Secret([string]$Nom, [string]$Valeur) {
    # Par l'entree standard : jamais en argument ni a l'ecran (ADR-073).
    $Valeur | & $PyVenv -m tessera.coffre_cli set $Nom
    if ($LASTEXITCODE -ne 0) { throw "Echec du rangement de $Nom dans le coffre." }
}

function Set-AgentPassword {
    if (-not (Get-LocalUser -Name $Compte -ErrorAction SilentlyContinue)) {
        throw "Le compte $Compte n'existe pas : lance d'abord agent-setup-admin.ps1."
    }
    if (-not (Test-Path -LiteralPath $Remise)) {
        Write-Host '-> pas de fichier de remise : mot de passe deja range, on continue'
        return
    }
    $mdp = (Get-Content -LiteralPath $Remise -Raw).Trim()
    if ($mdp.Length -lt 24) { throw 'Fichier de remise illisible : relance agent-setup-admin.ps1.' }
    Save-Secret 'AGENT_LOGON_PASSWORD' $mdp
    # Pas de Remove-Item -Force : il veut changer les attributs, droit que ce compte n'a pas.
    [IO.File]::Delete($Remise)
    Write-Host '-> mot de passe range dans ton coffre (AGENT_LOGON_PASSWORD), fichier efface'
}

function Copy-AgentCli {
    $source = Join-Path $Racine 'backend\.venv\Lib\site-packages\claude_agent_sdk\_bundled\claude.exe'
    New-Item -ItemType Directory -Force -Path "$Partage\bin" | Out-Null
    Copy-Item $source "$Partage\bin\claude.exe" -Force
    Write-Host "-> CLI copie dans $Partage\bin"
}

# Les droits RX que les anciennes versions donnaient sur le profil se retirent
# (/T : l'heritage les avait poses sur chaque enfant) et ne se redonnent plus.
function Remove-ProfileRights {
    foreach ($d in @("$Moi\scoop\apps", "$Moi\AppData\Roaming\uv\python", "$Moi\.local\bin")) {
        if (Test-Path $d) {
            icacls $d /remove $Compte /T /Q | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "icacls a echoue ($LASTEXITCODE) sur $d" }
            Write-Host "-> droits de $Compte retires : $d"
        }
    }
}

# Copie $Source dans $Cible sauf si le marqueur de version est deja a jour.
function Sync-Tool([string]$Source, [string]$Cible, [string]$Version) {
    $marque = Join-Path $Cible '.version'
    if ((Test-Path -LiteralPath $marque) -and ((Get-Content -LiteralPath $marque -Raw).Trim() -eq $Version)) {
        Write-Host "-> $Cible deja a jour ($Version)"
        return
    }
    if (Test-Path -LiteralPath $Cible) { Remove-Item -LiteralPath $Cible -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $Cible | Out-Null
    Copy-Item -Path (Join-Path $Source '*') -Destination $Cible -Recurse -Force
    Set-Content -LiteralPath $marque -Value $Version -Encoding ASCII
    Write-Host "-> $Cible copie ($Version)"
}

function Get-RealDir([string]$Exe) {
    $dir = Split-Path -Parent (Get-Command $Exe -ErrorAction Stop).Source
    $item = Get-Item -LiteralPath $dir
    # Jonction `current` de scoop : on copie la vraie version, pas le lien.
    if ($item.LinkType -and $item.Target) { return @($item.Target)[0] }
    return $dir
}

function Copy-Toolchain {
    if (-not (Test-Path -LiteralPath $Outils)) {
        throw "Introuvable : $Outils (lance d'abord agent-setup-admin.ps1)"
    }
    $nodeDir = Get-RealDir 'node'
    Sync-Tool $nodeDir "$Outils\node" ((& "$nodeDir\node.exe" --version) | Select-Object -First 1)
    # Le npmrc integre, copie de scoop, vise le profil de l'utilisateur (ticket-988) :
    # vide, ni prefix= ni cache= ne pointe sous C:\Users.
    Set-Content -LiteralPath "$Outils\node\node_modules\npm\npmrc" -Value '' -Encoding ASCII

    $uvDir = Get-RealDir 'uv'
    $uvTmp = Join-Path $env:TEMP 'tessera-uv-src'
    if (Test-Path $uvTmp) { Remove-Item -LiteralPath $uvTmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $uvTmp | Out-Null
    foreach ($f in 'uv.exe', 'uvx.exe') { Copy-Item "$uvDir\$f" $uvTmp -Force }
    Sync-Tool $uvTmp "$Outils\uv" ((& "$uvDir\uv.exe" --version) | Select-Object -First 1)
    Remove-Item -LiteralPath $uvTmp -Recurse -Force

    # uv laisse en place un Python deja installe dans ce dossier.
    $env:UV_PYTHON_INSTALL_DIR = "$Outils\python"
    & "$Outils\uv\uv.exe" python install
    if ($LASTEXITCODE -ne 0) { throw "uv python install a echoue ($LASTEXITCODE)" }
    Write-Host "-> Python dans $Outils\python"
}

# Playwright et son Chromium dans la chaine d'outils (ticket-1136) : ecrits par
# l'utilisateur, lus et executes par le compte via l'heritage (OI)(CI)RX du dossier.
# Edge reste le premier essai d'agent doctor ; le Chromium est le second.
function Install-Playwright {
    $pw = Join-Path $Outils 'playwright'
    New-Item -ItemType Directory -Force -Path $pw | Out-Null
    $env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = '1'
    & "$Outils\node\npm.cmd" install --prefix $pw --no-audit --no-fund "playwright@$VersionPlaywright"
    if ($LASTEXITCODE -ne 0) { throw "npm install playwright a echoue ($LASTEXITCODE)" }
    Remove-Item Env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD
    $env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $Outils 'ms-playwright'
    & "$Outils\node\node.exe" "$pw\node_modules\playwright\cli.js" install chromium
    if ($LASTEXITCODE -ne 0) { throw "playwright install chromium a echoue ($LASTEXITCODE)" }
    Remove-Item Env:PLAYWRIGHT_BROWSERS_PATH
    Write-Host "-> Playwright $VersionPlaywright et Chromium dans $Outils"
}

function Set-AgentToken {
    Write-Host 'Lance `claude setup-token` sous ton compte, puis copie le jeton sk-ant-oat... affiche.'
    Write-Host '(copier une autre commande avant ecraserait le jeton)'
    Read-Host 'Entree une fois le jeton copie' | Out-Null
    $jeton = (Get-Clipboard -Raw)
    if ($jeton) { $jeton = ($jeton -replace '\s', '') }
    if (-not $jeton -or -not $jeton.StartsWith('sk-ant-oat')) {
        throw 'Le presse-papiers ne contient pas un jeton sk-ant-oat... : copie celui que claude setup-token a affiche.'
    }
    Save-Secret 'AGENT_OAUTH_TOKEN' $jeton
    Set-Clipboard -Value ' '
    Write-Host '-> jeton range dans ton coffre (AGENT_OAUTH_TOKEN), presse-papiers vide'
}

if ($Jeton) { Set-AgentToken; exit 0 }
Set-AgentPassword
Copy-AgentCli
Remove-ProfileRights
Copy-Toolchain
Install-Playwright
Set-AgentToken
Write-Host '-> Installation terminee. Verifie : .\scripts\tessera.ps1 agent doctor'
