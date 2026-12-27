<#
.SYNOPSIS
    Lanceur Tessera pour Windows — équivalent du Makefile (ticket-056).

.DESCRIPTION
    Le Makefile repose sur `make`, qui n'est pas installé par défaut sous
    Windows, et sur `trap`/`wait`, sémantiques POSIX. Toute la procédure
    documentée était donc inutilisable telle quelle.

    Ce script couvre les mêmes tâches sans dépendance supplémentaire.

.EXAMPLE
    .\scripts\tessera.ps1 doctor
    .\scripts\tessera.ps1 run
    .\scripts\tessera.ps1 stop
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('help', 'setup', 'doctor', 'run', 'dev', 'dev-frontend', 'stop', 'test', 'lint', 'verify', 'check-tickets', 'secrets', 'agent', 'hooks')]
    [string]$Task = 'help',

    # Identifiant du projet, pour `check-tickets` ; sous-verbe, pour `secrets`.
    [Parameter(Position = 1)]
    [string]$Projet = '',

    # Nom du secret, pour `secrets set` et `secrets supprimer`.
    [Parameter(Position = 2)]
    [string]$Nom = ''
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot

function Show-Help {
    Write-Host ''
    Write-Host '  .\scripts\tessera.ps1 setup        Installe les dependances et cree .env'
    Write-Host '  .\scripts\tessera.ps1 doctor       Verifie les prerequis (a faire en premier)'
    Write-Host '  .\scripts\tessera.ps1 run          Lance backend + frontend'
    Write-Host '  .\scripts\tessera.ps1 dev          Lance le backend seul'
    Write-Host '  .\scripts\tessera.ps1 dev-frontend Lance le frontend seul'
    Write-Host '  .\scripts\tessera.ps1 stop         Arrete tout, worker orphelin compris'
    Write-Host '  .\scripts\tessera.ps1 test         Suite de tests backend'
    Write-Host '  .\scripts\tessera.ps1 lint         Type-check mypy'
    Write-Host '  .\scripts\tessera.ps1 check-tickets <id>  Verifie les tickets d un projet avant de les committer'
    Write-Host '  .\scripts\tessera.ps1 secrets migrer      Range les secrets de .env dans le coffre du systeme'
    Write-Host '  .\scripts\tessera.ps1 secrets lister      Dit ou vit chaque secret (coffre, .env, absent)'
    Write-Host '  .\scripts\tessera.ps1 secrets set <NOM>   Range un secret, saisi masque'
    Write-Host '  .\scripts\tessera.ps1 secrets supprimer <NOM>  Retire un secret du coffre'
    Write-Host '  .\scripts\tessera.ps1 hooks            Pose le hook pre-push des termes interdits dans chaque projet'
    Write-Host '  .\scripts\tessera.ps1 agent setup         Installe le compte agent (voir docs/agent-isolation.md)'
    Write-Host '  .\scripts\tessera.ps1 agent jeton         Change le jeton d abonnement de l agent'
    Write-Host '  .\scripts\tessera.ps1 agent doctor        Verifie le compte agent, son coffre et son CLI'
    Write-Host ''
}

function Test-Port5173Libre {
    # Un intrus sur 5173 aurait l'origine de l'interface (ticket-942).
    $tenu = @(Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue)
    if ($tenu.Count -gt 0) {
        Write-Host "[KO] Le port 5173 est deja pris (PID $($tenu[0].OwningProcess)) : le liberer avant de lancer Vite." -ForegroundColor Red
        return $false
    }
    Write-Host '[OK] Le port 5173 est libre.' -ForegroundColor Green
    return $true
}

function Invoke-Doctor {
    $null = Test-Port5173Libre
    Push-Location (Join-Path $Root 'backend')
    try { & uv run python -m tessera.doctor }
    finally { Pop-Location }
}

function Invoke-Setup {
    $envFile = Join-Path $Root '.env'
    if (-not (Test-Path $envFile)) {
        Copy-Item (Join-Path $Root '.env.example') $envFile
        Write-Host "-> .env cree depuis .env.example"
        Write-Host "-> Secrets : range-les dans le coffre du systeme, pas dans .env :"
        Write-Host "   .\scripts\tessera.ps1 secrets set <NOM>, ou secrets migrer apres les avoir mis dans .env"
    }
    Push-Location (Join-Path $Root 'backend')
    try { & uv sync --extra dev } finally { Pop-Location }
    Push-Location (Join-Path $Root 'frontend')
    try { & npm install } finally { Pop-Location }
}

function Invoke-Secrets([string]$SousVerbe, [string]$NomSecret) {
    # ADR-073 : aucune valeur en argument ni a l'ecran. `set` la saisit
    # masquee et la passe par l'entree standard.
    $permis = @('migrer', 'set', 'supprimer', 'lister')
    $avecNom = @('set', 'supprimer')
    if (($permis -notcontains $SousVerbe) -or (($avecNom -contains $SousVerbe) -and -not $NomSecret)) {
        Write-Host 'usage : .\scripts\tessera.ps1 secrets migrer|lister|set <NOM>|supprimer <NOM>' -ForegroundColor Red
        exit 2
    }
    Push-Location (Join-Path $Root 'backend')
    try {
        if ($SousVerbe -eq 'set') {
            $saisie = Read-Host -AsSecureString "Valeur de $NomSecret"
            $clair = [System.Net.NetworkCredential]::new('', $saisie).Password
            $clair | & uv run python -m tessera.coffre_cli set $NomSecret
            $clair = $null
        } elseif ($SousVerbe -eq 'supprimer') {
            & uv run python -m tessera.coffre_cli supprimer $NomSecret
        } else {
            & uv run python -m tessera.coffre_cli $SousVerbe
        }
    } finally { Pop-Location }
    exit $LASTEXITCODE
}

function Invoke-Hooks {
    # ticket-968 : le hook pre-push de Tessera dans le depot de chaque projet.
    Push-Location (Join-Path $Root 'backend')
    try { & uv run python -m tessera.services.creation_projet.hook_pre_push }
    finally { Pop-Location }
    exit $LASTEXITCODE
}

function Invoke-Agent([string]$SousVerbe) {
    # ticket-896 : installation et controle du compte agent (AGENT_USER).
    switch ($SousVerbe) {
        'setup' { & (Join-Path $PSScriptRoot 'agent-setup.ps1') }
        'jeton' { & (Join-Path $PSScriptRoot 'agent-setup.ps1') -Jeton }
        'doctor' { Invoke-AgentDoctor }
        default {
            Write-Host 'usage : .\scripts\tessera.ps1 agent setup|jeton|doctor' -ForegroundColor Red
            exit 2
        }
    }
    exit $LASTEXITCODE
}

function Test-Etape([string]$Libelle, [bool]$Ok, [string]$Remede) {
    if ($Ok) { Write-Host "[ok]    $Libelle" }
    else { Write-Host "[echec] $Libelle -> $Remede" -ForegroundColor Red; $script:AgentEchecs++ }
}

function Get-SecretsAgent([string]$PyVenv) {
    # `coffre_cli lister` ne montre aucune valeur : seulement coffre, .env ou absent.
    if (-not (Test-Path $PyVenv)) { return @() }
    Push-Location (Join-Path $Root 'backend')
    try { return @(& $PyVenv -m tessera.coffre_cli lister 2>$null) } finally { Pop-Location }
}

function Get-VersionCli([string]$Chemin) {
    if (-not (Test-Path -LiteralPath $Chemin)) { return '' }
    return ([string](& $Chemin --version 2>$null)).Trim()
}

function Test-DossierWorktreesAgent {
    # IDE_WORKTREES_DIR_AGENT : absent, c'est normal avant le 1er run ; present, son ACL est sans heritage.
    $dossier = if ($env:IDE_WORKTREES_DIR_AGENT) { $env:IDE_WORKTREES_DIR_AGENT } else { 'C:\ProgramData\Tessera\worktrees' }
    if (-not (Test-Path -LiteralPath $dossier)) {
        Write-Host "[info]  dossier des worktrees agent absent ($dossier) : cree au premier run"
        return
    }
    # Par SID, pas par nom : sur un Windows en francais, icacls ecrit
    # « AUTORITE NT\Systeme » et « BUILTIN\Administrateurs ».
    $acl = Get-Acl -LiteralPath $dossier
    $heritage = -not $acl.AreAccessRulesProtected
    $complets = @($acl.Access | Where-Object { $_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band [System.Security.AccessControl.FileSystemRights]::FullControl) -eq [System.Security.AccessControl.FileSystemRights]::FullControl } | ForEach-Object {
        try { $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value } catch { $null }
    })
    $droits = ($complets -contains 'S-1-5-18') -and ($complets -contains 'S-1-5-32-544')
    # Un droit herite pour l'agent ou pour Users ouvre le dossier a plus que prevu.
    $agent = if ($env:AGENT_USER) { $env:AGENT_USER } else { 'tessera-agent' }
    $herites = @($acl.Access | Where-Object { $_.IsInherited -and $_.AccessControlType -eq 'Allow' } | Where-Object {
        $nom = ($_.IdentityReference.Value.Split('\'))[-1]
        $sid = try { $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value } catch { '' }
        ($nom -eq $agent) -or ($sid -eq 'S-1-5-32-545')
    })
    Test-Etape "dossier des worktrees agent ($dossier) sans droit herite pour $agent ou Users" ($herites.Count -eq 0) "icacls '$dossier' /inheritance:r"
    Test-Etape "dossier des worktrees agent ($dossier) sans heritage" (-not $heritage) "icacls '$dossier' /inheritance:r"
    Test-Etape 'dossier des worktrees agent : SYSTEM et Administrateurs (F)' $droits "icacls '$dossier' /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F"
}

function Invoke-AgentDoctor {
    $script:AgentEchecs = 0
    $compte = 'tessera-agent'
    $partage = 'C:\ProgramData\Tessera\bin\claude.exe'
    $pyVenv = Join-Path $Root 'backend\.venv\Scripts\python.exe'
    $embarque = Join-Path $Root 'backend\.venv\Lib\site-packages\claude_agent_sdk\_bundled\claude.exe'
    $admin = 'fenetre administrateur : .\scripts\agent-setup-admin.ps1 -Proprietaire <ton compte>'
    $secrets = Get-SecretsAgent $pyVenv
    Test-Etape "compte $compte present" ([bool](Get-LocalUser -Name $compte -ErrorAction SilentlyContinue)) $admin
    Test-Etape 'mot de passe dans le coffre (AGENT_LOGON_PASSWORD)' ($secrets -contains 'AGENT_LOGON_PASSWORD : coffre') '.\scripts\tessera.ps1 agent setup'
    Test-Etape 'jeton dans le coffre (AGENT_OAUTH_TOKEN)' ($secrets -contains 'AGENT_OAUTH_TOKEN : coffre') '.\scripts\tessera.ps1 agent jeton'
    $partagee = Get-VersionCli $partage
    $sdk = Get-VersionCli $embarque
    Test-Etape "CLI partage present ($partage)" ($partagee -ne '') '.\scripts\tessera.ps1 agent setup'
    $recopie = "Copy-Item '$embarque' '$partage' -Force (ou agent setup)"
    Test-Etape "CLI partage de la version du SDK (partage '$partagee', SDK '$sdk')" (($partagee -ne '') -and ($partagee -eq $sdk)) $recopie
    # Les outils se lancent SOUS le compte agent (ticket-983) : une recherche sur le PATH
    # tourne sous le compte de l'utilisateur et laissait passer un EPERM.
    Push-Location (Join-Path $Root 'backend')
    try { $sortieOutils = & $pyVenv -m tessera.agent_doctor_cli 2>&1; $codeOutils = $LASTEXITCODE } finally { Pop-Location }
    $sortieOutils | ForEach-Object { Write-Host "  $_" }
    Test-Etape 'node, uv, python et le cache npm sous le compte agent' ($codeOutils -eq 0) '.\scripts\tessera.ps1 agent setup'
    # Playwright pilote un navigateur sous le compte, sur sa station (ticket-1136) :
    # Edge, sinon le Chromium pose dans la chaine d'outils ; jamais la session de l'utilisateur.
    Push-Location (Join-Path $Root 'backend')
    try { $sortieNav = & $pyVenv -m tessera.agent_doctor_navigateur 2>&1; $codeNav = $LASTEXITCODE } finally { Pop-Location }
    $sortieNav | ForEach-Object { Write-Host "  $_" }
    Test-Etape 'navigateur pilote par Playwright sous le compte agent' ($codeNav -eq 0) '.\scripts\tessera.ps1 agent setup'
    $profil = $env:USERPROFILE
    $droitsProfil = @(Get-Acl -LiteralPath $profil -ErrorAction SilentlyContinue | ForEach-Object { $_.Access } | Where-Object { "$($_.IdentityReference)" -like "*\$compte" })
    Test-Etape "aucun droit de $compte sur le profil de l'utilisateur" ($droitsProfil.Count -eq 0) "icacls '$profil' /remove $compte"
    Test-DossierWorktreesAgent
    if ($script:AgentEchecs -gt 0) { exit 1 }
    Write-Host 'Compte agent pret.' -ForegroundColor Green
    exit 0
}

function Get-ProcessusTessera {
    # Le worker `uvicorn --reload` orphelin est le piege principal : tuer le
    # parent laisse l'enfant vivant, qui garde le port 8100. Mais le filtre
    # ne doit viser que Tessera (ticket-423) : la selection est faite par
    # scripts/arreter_tessera.py (testee), ce script ne fait que lister et tuer.
    $processus = @(Get-CimInstance Win32_Process |
            Where-Object { $_.Name -in 'python.exe', 'node.exe' } |
            ForEach-Object { @{ pid = [int]$_.ProcessId; nom = $_.Name; commande = [string]$_.CommandLine } })
    $ecoutes = @{}
    foreach ($port in 8100, 5173) {
        $ecoutes["$port"] = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
                ForEach-Object { [int]$_.OwningProcess })
    }
    $entree = ConvertTo-Json -Compress -Depth 4 -InputObject @{ processus = $processus; ecoutes = $ecoutes }
    $ancien = $OutputEncoding
    $OutputEncoding = [Text.UTF8Encoding]::new($false)
    Push-Location (Join-Path $Root 'backend')
    try { $sortie = $entree | & uv run python (Join-Path $PSScriptRoot 'arreter_tessera.py') $Root }
    finally { Pop-Location; $OutputEncoding = $ancien }
    if ($LASTEXITCODE -ne 0) { throw "arreter_tessera.py a echoue (code $LASTEXITCODE)" }
    $json = [string]::Join('', $sortie)
    if ([string]::IsNullOrWhiteSpace($json)) { return @() }
    # Windows PowerShell 5.1 ne deroule pas un tableau JSON : `[]` revient comme
    # un objet unique (un tableau vide), d'ou une iteration a vide. Le passage
    # par le pipeline le deroule dans les deux versions ; le filtre ecarte tout
    # element sans PID.
    return @(ConvertFrom-Json $json | ForEach-Object { $_ } | Where-Object { $null -ne $_ -and $null -ne $_.pid })
}

function Stop-Tessera {
    $stopped = 0
    foreach ($p in Get-ProcessusTessera) {
        if ($p.pid -eq $PID) { continue }
        Stop-Process -Id $p.pid -Force -ErrorAction SilentlyContinue
        Write-Host "-> arrete PID $($p.pid) ($($p.nom)) : $($p.debut)"
        $stopped++
    }
    Write-Host "-> $stopped processus arrete(s)"

    foreach ($port in 8100, 5173) {
        $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if ($conn) {
            Write-Warning "Le port $port est encore tenu par le PID $($conn.OwningProcess)."
            Write-Warning "Si Get-Process ne le trouve pas, c'est un worker orphelin : taskkill /F /PID $($conn.OwningProcess)"
        }
    }
}

function Start-Backend {
    # Pas de `--reload` : c'est lui qui engendre les workers orphelins.
    # Deux pieges constates en verifiant reellement (ticket-056) :
    #  1. `cmd /c "cd ... && ..."` ne marche pas : Start-Process re-quote la
    #     liste d'arguments et la chaine `&&` y est perdue. D'ou
    #     `-WorkingDirectory`, qui fait le travail sans intermediaire.
    #  2. Depuis une session NON interactive (un agent, un pipeline CI), la
    #     nouvelle console ne demarre pas. `-NoNewWindow` la ferait demarrer
    #     mais bloquerait le terminal appelant : ce lanceur est prevu pour un
    #     PowerShell interactif. En session non interactive, lancer les deux
    #     commandes directement (voir README).
    #  3. `Start-Process` rattache le backend a la console qui le lance : il
    #     meurt avec elle (ticket-667). `Win32_Process.Create` (WMI) le demarre
    #     hors de cette console, puis on attend /health avant de rendre la main.
    #  4. Sans fenetre (ticket-901) : la sortie va dans un journal.
    $uv = (Get-Command uv -ErrorAction Stop).Source
    $commande = "`"$uv`" run python -m uvicorn tessera.main:app --host 127.0.0.1 --port 8100"
    $backendPid = Start-Cache -Commande $commande -Dossier (Join-Path $Root 'backend') -Journal 'backend-console.log'
    Wait-Health -Url 'http://127.0.0.1:8100/health' -BackendPid $backendPid
}

function Get-DossierJournaux {
    # Hors du depot : le dossier d'etat de Tessera, comme le jeton de session.
    $dossier = Join-Path $env:LOCALAPPDATA 'Tessera\logs'
    New-Item -ItemType Directory -Force -Path $dossier | Out-Null
    return $dossier
}

function Start-Cache([string]$Commande, [string]$Dossier, [string]$Journal) {
    # `Win32_Process.Create` detache le processus de la console qui le lance
    # (ticket-667) ; `ShowWindow = 0` lui retire sa fenetre (ticket-901). La
    # sortie, qu'aucune fenetre ne montre plus, est ecrite dans le journal,
    # ecrase a chaque lancement.
    $chemin = Join-Path (Get-DossierJournaux) $Journal
    $demarrage = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
    $resultat = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine               = "cmd.exe /d /c `"$Commande > `"$chemin`" 2>&1`""
        CurrentDirectory          = $Dossier
        ProcessStartupInformation = $demarrage
    }
    if ($resultat.ReturnValue -ne 0) { throw "Win32_Process.Create a echoue (code $($resultat.ReturnValue))" }
    return [int]$resultat.ProcessId
}

function Wait-Health([string]$Url, [int]$BackendPid, [int]$TimeoutSec = 90) {
    # `$Pid` serait le PID automatique de PowerShell, en lecture seule.
    $limite = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $limite) {
        try {
            $reponse = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($reponse.StatusCode -eq 200) { Write-Host "-> backend pret (PID $BackendPid)"; return }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    $journal = Join-Path (Get-DossierJournaux) 'backend-console.log'
    throw "Le backend ne repond pas sur $Url apres $TimeoutSec s (PID $BackendPid). Journal : $journal"
}

function Start-Frontend {
    Start-Cache -Commande 'npm.cmd run dev' -Dossier (Join-Path $Root 'frontend') -Journal 'vite.log' | Out-Null
}

switch ($Task) {
    'help' { Show-Help }
    'setup' { Invoke-Setup }
    'doctor' { Invoke-Doctor }
    'secrets' { Invoke-Secrets $Projet $Nom }
    'agent' { Invoke-Agent $Projet }
    'hooks' { Invoke-Hooks }
    'stop' { Stop-Tessera }
    'dev' { Start-Backend; Write-Host '-> http://localhost:8100/docs' }
    'dev-frontend' { Start-Frontend; Write-Host '-> http://localhost:5173' }
    'run' {
        Invoke-Doctor
        # Un controle en echec (checkout hors develop, port pris...) arrete le
        # lancement : demarrer quand meme, c'est servir le mauvais code.
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Start-Backend
        Start-Frontend
        Write-Host ''
        Write-Host '-> Backend  : http://localhost:8100/docs'
        Write-Host '-> Frontend : http://localhost:5173'
        # Le jeton de session est ecrit par le backend dans le dossier d'etat, jamais
        # dans le code servi par Vite : il voyage dans le fragment de l'URL.
        $FichierJeton = Join-Path $env:LOCALAPPDATA 'Tessera\jeton-de-session'
        if (Test-Path -LiteralPath $FichierJeton) {
            $Jeton = (Get-Content -LiteralPath $FichierJeton -Raw).Trim()
            Write-Host "-> Avec jeton : http://localhost:5173/#jeton=$Jeton"
        }
        Write-Host "-> Journaux : $(Get-DossierJournaux) (sans fenetre de console)"
        Write-Host '-> Arreter  : .\scripts\tessera.ps1 stop'
    }
    'test' {
        Push-Location (Join-Path $Root 'backend')
        try { & uv run pytest -q } finally { Pop-Location }
    }
    'verify' {
        # Les memes verifications que la CI, dans le meme ordre. Utile quand
        # les minutes GitHub Actions sont epuisees, et de toute facon plus
        # sur : la CI lancait `npx tsc --noEmit`, qui ne verifiait aucun
        # fichier, et `mypy || true`, qui avalait ses erreurs (ticket-095).
        $etapes = @(
            @{ Titre = '1/5 Backend - pytest';   Dossier = 'backend';  Commande = { & uv run pytest -q -m 'not integration' } },
            # Deux passes : mypy n'analyse qu'une plateforme a la fois, celle
            # sur laquelle il tourne. Du code Windows-only typait ici et
            # cassait la CI Linux, que rien en local ne pouvait voir (ticket-153).
            @{ Titre = '2/5 Backend - mypy';     Dossier = 'backend';  Commande = { & uv run mypy src/; if ($LASTEXITCODE -eq 0) { & uv run mypy --platform linux src/ } } },
            @{ Titre = '3/5 Frontend - lint';    Dossier = 'frontend'; Commande = { & npm run lint } },
            @{ Titre = '4/5 Frontend - types';   Dossier = 'frontend'; Commande = { & npm run typecheck; if ($LASTEXITCODE -eq 0) { & npm run test -- --run } } },
            @{ Titre = '5/5 E2E - playwright';   Dossier = 'frontend'; Commande = { & npm run test:e2e } }
        )
        foreach ($etape in $etapes) {
            Write-Host ''
            Write-Host "-> $($etape.Titre)"
            Push-Location (Join-Path $Root $etape.Dossier)
            try { & $etape.Commande } finally { Pop-Location }
            if ($LASTEXITCODE -ne 0) {
                Write-Host ''
                Write-Host "ECHEC : $($etape.Titre)" -ForegroundColor Red
                exit 1
            }
        }
        Write-Host ''
        Write-Host 'Vert.' -ForegroundColor Green
        Write-Host 'Hors de portee ici : cargo check (Rust absent de ce poste).'
        Write-Host 'Il ne tourne en CI que si frontend/src-tauri/ a change.'
    }
    'check-tickets' {
        # Sort en erreur au moindre probleme : utilisable avant un commit (ticket-433).
        if ([string]::IsNullOrWhiteSpace($Projet)) {
            Write-Host 'usage : .\scripts\tessera.ps1 check-tickets <id>' -ForegroundColor Red
            exit 2
        }
        Push-Location (Join-Path $Root 'backend')
        try { & uv run python -m tessera.services.projets.ticket_check $Projet }
        finally { Pop-Location }
        exit $LASTEXITCODE
    }
    'lint' {
        Push-Location (Join-Path $Root 'backend')
        try {
            & uv run mypy src/
            if ($LASTEXITCODE -eq 0) { & uv run mypy --platform linux src/ }
        } finally { Pop-Location }
    }
}
