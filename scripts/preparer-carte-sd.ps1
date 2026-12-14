# Prépare une carte SD Raspberry Pi OS (écrite avec Raspberry Pi Imager) pour que
# HIKARI DARTS s'installe tout seul au premier démarrage.
# Usage : preparer-carte-sd.bat            (trouve la carte tout seul)
#         preparer-carte-sd.bat E:         (si la carte est le lecteur E:)
param([string]$Drive = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

Write-Host ''
Write-Host '  HIKARI DARTS - preparation de la carte SD' -ForegroundColor Cyan
Write-Host ''

# 1. La partition de démarrage de la carte (lecteur « bootfs » qui contient config.txt et cmdline.txt)
$boot = $null
# (attention : PowerShell ne distingue pas majuscules et minuscules dans les noms de variables)
if ($Drive) {
    if ($Drive.Length -eq 1) { $Drive = $Drive + ':' }
    if (-not $Drive.EndsWith('\')) { $Drive = $Drive + '\' }
    if (Test-Path -LiteralPath (Join-Path $Drive 'config.txt')) { $boot = $Drive }
}
if (-not $boot) { foreach ($d in Get-PSDrive -PSProvider FileSystem) {
    $r = $d.Root
    if ($r -and (Test-Path -LiteralPath (Join-Path $r 'config.txt')) -and (Test-Path -LiteralPath (Join-Path $r 'cmdline.txt'))) {
        $boot = $r
        break
    }
} }
if (-not $boot) {
    Write-Host '  Carte SD introuvable. Apres Raspberry Pi Imager, retirez puis remettez la carte dans le PC,' -ForegroundColor Yellow
    Write-Host '  attendez que le lecteur "bootfs" apparaisse, puis relancez.' -ForegroundColor Yellow
    exit 1
}
Write-Host "  Carte trouvee : $boot"

$ud = Join-Path $boot 'user-data'
if (-not (Test-Path -LiteralPath $ud)) {
    Write-Host '  Pas de fichier user-data sur la carte.' -ForegroundColor Yellow
    Write-Host '  Ecrivez la carte avec Raspberry Pi Imager 2 et Raspberry Pi OS (Trixie), en remplissant' -ForegroundColor Yellow
    Write-Host '  la personnalisation (nom d''utilisateur, mot de passe, Wi-Fi), puis relancez.' -ForegroundColor Yellow
    exit 1
}

# La personnalisation d'Imager doit avoir créé un utilisateur et le Wi-Fi : sans clavier,
# l'assistant « Welcome to the Raspberry Pi Desktop » bloquerait le Raspberry.
$udText = [System.IO.File]::ReadAllText($ud)
$nc = Join-Path $boot 'network-config'
$ncText = ''
if (Test-Path -LiteralPath $nc) { $ncText = [System.IO.File]::ReadAllText($nc) }
$hasUser = [regex]::IsMatch($udText, '(?m)^users?:\s*$') -and [regex]::IsMatch($udText, '(?m)^\s*(-\s*)?name:\s*\S')
$hasWifi = [regex]::IsMatch($ncText, '(?m)^\s*access-points:')
if (-not $hasUser -or -not $hasWifi) {
    Write-Host ''
    if (-not $hasUser) { Write-Host '  Aucun utilisateur sur la carte : la personnalisation de Raspberry Pi Imager n''a pas ete appliquee.' -ForegroundColor Yellow }
    if (-not $hasWifi) { Write-Host '  Aucun Wi-Fi sur la carte : la personnalisation de Raspberry Pi Imager n''a pas ete appliquee.' -ForegroundColor Yellow }
    Write-Host '  Sans clavier, le Raspberry resterait bloque sur "Welcome to the Raspberry Pi Desktop".' -ForegroundColor Yellow
    Write-Host '  Refaites la carte dans Imager en remplissant nom d''utilisateur, mot de passe et Wi-Fi, puis relancez.' -ForegroundColor Yellow
    exit 1
}
Write-Host '  Utilisateur et Wi-Fi trouves sur la carte.'

# 2. Copie du logiciel sur la carte
$dest = Join-Path $boot 'hikari-darts'
Write-Host '  Copie du logiciel...'
if (Get-Command robocopy -ErrorAction SilentlyContinue) {
    & robocopy $root $dest /E /XD .venv __pycache__ .pytest_cache .git /XF *.pyc /NFL /NDL /NJH /NJS /NP | Out-Null
} else {
    Copy-Item -LiteralPath $root -Destination $dest -Recurse -Force
    $global:LASTEXITCODE = 0
}
if ($LASTEXITCODE -ge 8) {
    Write-Host "  Echec de la copie (code $LASTEXITCODE). La carte est-elle pleine ou protegee en ecriture ?" -ForegroundColor Red
    exit 1
}

# 3. Ajout du lancement de l'installation dans user-data (cloud-init, premier démarrage)
$item = '[systemd-run, --unit=hikari-firstboot-run, /bin/bash, /boot/firmware/hikari-darts/scripts/hikari-firstboot.sh]'
$text = [System.IO.File]::ReadAllText($ud)
if ($text -match 'hikari-firstboot') {
    Write-Host '  user-data contient deja le lancement de HIKARI DARTS.'
} else {
    $nl = "`n"
    if ($text.Contains("`r`n")) { $nl = "`r`n" }
    $lines = New-Object System.Collections.Generic.List[string]
    foreach ($l in ($text -split "`r?`n")) { $lines.Add($l) }
    $idx = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^runcmd:\s*$') { $idx = $i; break }
    }
    if ($idx -ge 0) {
        # même indentation que les lignes déjà présentes sous runcmd:
        $indent = '  '
        for ($j = $idx + 1; $j -lt $lines.Count; $j++) {
            if ($lines[$j].Trim().Length -gt 0) {
                if ($lines[$j] -match '^(\s*)- ') { $indent = $Matches[1] }
                break
            }
        }
        $lines.Insert($idx + 1, "$indent- $item")
    } else {
        while ($lines.Count -gt 0 -and $lines[$lines.Count - 1].Trim().Length -eq 0) { $lines.RemoveAt($lines.Count - 1) }
        $lines.Add('')
        $lines.Add('runcmd:')
        $lines.Add("  - $item")
    }
    $out = ($lines -join $nl) + $nl
    Copy-Item -LiteralPath $ud -Destination (Join-Path $boot 'user-data.avant-hikari') -Force
    # UTF-8 sans BOM : la première ligne doit rester exactement « #cloud-config »
    [System.IO.File]::WriteAllText($ud, $out, (New-Object System.Text.UTF8Encoding $false))
    Write-Host '  user-data mis a jour (copie de l''original : user-data.avant-hikari).'
}

Write-Host ''
Write-Host '  Termine. Ejectez la carte, mettez-la dans le Raspberry, allumez le partage de connexion' -ForegroundColor Green
Write-Host '  de l''iPhone puis le Raspberry. Comptez 15 a 20 minutes : il installe tout, redemarre' -ForegroundColor Green
Write-Host '  et ouvre la borne tout seul. Journal : hikari-install.log sur la carte.' -ForegroundColor Green
Write-Host ''
