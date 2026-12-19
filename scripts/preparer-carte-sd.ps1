# Prépare une carte SD Raspberry Pi OS (écrite avec Raspberry Pi Imager) pour que
# HIKARI DARTS s'installe tout seul au premier démarrage.
# Usage : preparer-carte-sd.bat            (trouve la carte tout seul)
#         preparer-carte-sd.bat E:         (si la carte est le lecteur E:)
param([string]$Drive = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

# Empreinte SHA-512 « crypt » ($6$...) du mot de passe, comme Raspberry Pi Imager (algorithme de glibc)
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
public static class HikariCrypt {
    const string Alph = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
    static byte[] Hash(List<byte> data) {
        using (SHA512 s = SHA512.Create()) { return s.ComputeHash(data.ToArray()); }
    }
    static byte[] Repeat(byte[] src, int len) {
        byte[] r = new byte[len];
        for (int i = 0; i < len; i++) r[i] = src[i % src.Length];
        return r;
    }
    static void B64(StringBuilder o, int b2, int b1, int b0, int k) {
        int w = (b2 << 16) | (b1 << 8) | b0;
        for (int i = 0; i < k; i++) { o.Append(Alph[w & 63]); w >>= 6; }
    }
    public static string Salt() {
        byte[] b = new byte[16];
        using (RNGCryptoServiceProvider r = new RNGCryptoServiceProvider()) { r.GetBytes(b); }
        StringBuilder o = new StringBuilder();
        foreach (byte x in b) o.Append(Alph[x & 63]);
        return o.ToString();
    }
    public static string Sha512Crypt(string password, string salt) {
        byte[] pw = Encoding.UTF8.GetBytes(password);
        byte[] sl = Encoding.ASCII.GetBytes(salt.Length > 16 ? salt.Substring(0, 16) : salt);
        List<byte> t = new List<byte>(); t.AddRange(pw); t.AddRange(sl); t.AddRange(pw);
        byte[] B = Hash(t);
        List<byte> a = new List<byte>(); a.AddRange(pw); a.AddRange(sl);
        int n = pw.Length;
        while (n > 64) { a.AddRange(B); n -= 64; }
        for (int k = 0; k < n; k++) a.Add(B[k]);
        for (int i = pw.Length; i > 0; i >>= 1) a.AddRange((i & 1) != 0 ? B : pw);
        byte[] A = Hash(a);
        List<byte> dp = new List<byte>();
        for (int i = 0; i < pw.Length; i++) dp.AddRange(pw);
        byte[] P = Repeat(Hash(dp), pw.Length);
        List<byte> ds = new List<byte>();
        for (int i = 0; i < 16 + A[0]; i++) ds.AddRange(sl);
        byte[] S = Repeat(Hash(ds), sl.Length);
        byte[] C = A;
        using (SHA512 s = SHA512.Create()) {
            for (int r = 0; r < 5000; r++) {
                List<byte> c = new List<byte>();
                c.AddRange((r & 1) != 0 ? P : C);
                if (r % 3 != 0) c.AddRange(S);
                if (r % 7 != 0) c.AddRange(P);
                c.AddRange((r & 1) != 0 ? C : P);
                C = s.ComputeHash(c.ToArray());
            }
        }
        StringBuilder o = new StringBuilder("$6$");
        o.Append(Encoding.ASCII.GetString(sl)); o.Append('$');
        int[] T = { 0,21,42, 22,43,1, 44,2,23, 3,24,45, 25,46,4, 47,5,26, 6,27,48, 28,49,7, 50,8,29, 9,30,51, 31,52,10,
                    53,11,32, 12,33,54, 34,55,13, 56,14,35, 15,36,57, 37,58,16, 59,17,38, 18,39,60, 40,61,19, 62,20,41 };
        for (int i = 0; i < T.Length; i += 3) B64(o, C[T[i]], C[T[i + 1]], C[T[i + 2]], 4);
        B64(o, 0, 0, C[63], 2);
        return o.ToString();
    }
}
'@

function Read-Plain([string]$prompt) {
    $sec = Read-Host $prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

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
    Write-Host ''
    Write-Host '  Je peux les ecrire sur la carte maintenant, a la place d''Imager.'
    $rep = Read-Host '  Les saisir maintenant ? (O/N)'
    if ($rep -notmatch '^\s*[oOyY]') {
        Write-Host '  Refaites la carte dans Imager en remplissant nom d''utilisateur, mot de passe et Wi-Fi, puis relancez.' -ForegroundColor Yellow
        exit 1
    }
    Write-Host ''
    Write-Host '  (les mots de passe ne s''affichent pas pendant la saisie)'
    Write-Host ''
    if (-not $hasUser) {
        $user = ''
        while ($user -notmatch '^[a-z][a-z0-9_-]{0,30}$' -or $user -in @('root', 'pi-first-boot', 'rpi-first-boot-wizard')) {
            $user = (Read-Host '  Nom d''utilisateur (minuscules, sans espace, ex. hikari)').Trim().ToLower()
        }
        $pw = ''
        while ($true) {
            $pw = Read-Plain '  Mot de passe du Raspberry'
            if ($pw.Length -lt 4) { Write-Host '  Au moins 4 caracteres.' -ForegroundColor Yellow; continue }
            $pw2 = Read-Plain '  Le meme, une deuxieme fois'
            if ($pw -ceq $pw2) { break }
            Write-Host '  Les deux saisies sont differentes, on recommence.' -ForegroundColor Yellow
        }
        $hostName = (Read-Host '  Nom du Raspberry sur le reseau [hikari]').Trim().ToLower()
        if ($hostName -notmatch '^[a-z0-9][a-z0-9-]{0,30}$') { $hostName = 'hikari' }
        # le mot de passe n'est jamais ecrit en clair sur la carte : seulement son empreinte SHA-512 (format $6$)
        $hash = [HikariCrypt]::Sha512Crypt($pw, [HikariCrypt]::Salt())
        $pw = $null; $pw2 = $null
        $ud_new = @(
            '#cloud-config',
            '# Ecrit par HIKARI DARTS (preparer-carte-sd), comme la personnalisation de Raspberry Pi Imager.',
            "hostname: $hostName",
            'manage_etc_hosts: true',
            'timezone: Europe/Paris',
            'keyboard:',
            '  model: pc105',
            '  layout: "fr"',
            'users:',
            "- name: $user",
            '  groups: users,adm,dialout,audio,netdev,video,plugdev,cdrom,games,input,gpio,spi,i2c,render,sudo',
            '  shell: /bin/bash',
            '  lock_passwd: false',
            "  passwd: $hash",
            'ssh_pwauth: true',
            'runcmd:',
            '  - [systemctl, enable, --now, ssh]'
        ) -join "`n"
        if (Test-Path -LiteralPath $ud) { Copy-Item -LiteralPath $ud -Destination (Join-Path $boot 'user-data.origine') -Force }
        [System.IO.File]::WriteAllText($ud, $ud_new + "`n", (New-Object System.Text.UTF8Encoding $false))
        [System.IO.File]::WriteAllText((Join-Path $boot 'ssh'), '')
        Write-Host "  Utilisateur $user ecrit sur la carte (Raspberry : $hostName, SSH actif)."
    }
    if (-not $hasWifi) {
        Write-Host ''
        Write-Host '  Wi-Fi : le partage de connexion de l''iPhone ("Maximiser la compatibilite" active),'
        Write-Host '  ou la box. Ecrivez le nom exactement (majuscules, espaces). Nom de l''iPhone :'
        Write-Host '  Reglages > General > Informations > Nom.'
        $ssid = ''
        while ($ssid.Length -eq 0 -or $ssid.Length -gt 32) { $ssid = Read-Host '  Nom du Wi-Fi' }
        $wpw = ''
        while ($wpw.Length -lt 8 -or $wpw.Length -gt 63) {
            $wpw = Read-Plain '  Mot de passe du Wi-Fi (8 caracteres minimum)'
        }
        # YAML entre apostrophes : une apostrophe s'ecrit en double.
        $q = { param($v) "'" + $v.Replace("'", "''") + "'" }
        # L'iPhone nomme son partage « iPhone d’Untel » avec une apostrophe typographique, difficile a taper :
        # on ecrit les deux variantes (apostrophe droite et typographique), le Raspberry prend celle qui existe.
        $typo = [string][char]0x2019
        $names = New-Object System.Collections.Generic.List[string]
        # les noms de Wi-Fi sont sensibles aux majuscules : « Iphone de… » tapé au lieu de « iPhone de… » ne marcherait pas
        $bases = @($ssid)
        if ($ssid -match '^(?i)iphone(.*)$') { $bases += ('iPhone' + $Matches[1]) }
        foreach ($s0 in $bases) {
            foreach ($v in @($s0, $s0.Replace("'", $typo), $s0.Replace($typo, "'"))) { if (-not $names.Contains($v)) { $names.Add($v) } }
        }
        $lines = New-Object System.Collections.Generic.List[string]
        foreach ($l in @('# Ecrit par HIKARI DARTS (preparer-carte-sd), comme la personnalisation de Raspberry Pi Imager.',
                         'network:', '  version: 2', '  wifis:', '    renderer: NetworkManager', '    wlan0:',
                         '      dhcp4: true', '      regulatory-domain: "FR"', '      access-points:')) { $lines.Add($l) }
        foreach ($v in $names) {
            $lines.Add("        $(& $q $v):")
            $lines.Add("          password: $(& $q $wpw)")
        }
        $lines.Add('      optional: true')
        $nc_new = $lines -join "`n"
        $wpw = $null
        if (Test-Path -LiteralPath $nc) { Copy-Item -LiteralPath $nc -Destination (Join-Path $boot 'network-config.origine') -Force }
        [System.IO.File]::WriteAllText($nc, $nc_new + "`n", (New-Object System.Text.UTF8Encoding $false))
        Write-Host "  Wi-Fi ""$ssid"" ecrit sur la carte."
    }
    Write-Host ''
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

# 3. Carte déjà installée : mise à jour au prochain démarrage, sans clavier.
#    cloud-init est relancé une fois (option du noyau « cloud-init=enabled » + nouvel identifiant d'instance)
#    et exécute hikari-maj-carte.sh, qui copie la nouvelle version, l'installe et redémarre.
$u8 = New-Object System.Text.UTF8Encoding $false
if (Test-Path -LiteralPath (Join-Path $boot 'hikari-installe.txt')) {
    $md = Join-Path $boot 'meta-data'
    $mdText = ''
    if (Test-Path -LiteralPath $md) { $mdText = [System.IO.File]::ReadAllText($md) }
    $iid = 'hikari-maj-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    if ($mdText -match '(?m)^instance_id:') { $mdText = [regex]::Replace($mdText, '(?m)^instance_id:.*$', "instance_id: $iid") }
    else { $mdText = $mdText.TrimEnd() + "`ninstance_id: $iid`n" }
    [System.IO.File]::WriteAllText($md, $mdText, $u8)
    $maj = '  - [systemd-run, --unit=hikari-maj-run, /bin/bash, /boot/firmware/hikari-darts/scripts/hikari-maj-carte.sh]'
    $out = New-Object System.Collections.Generic.List[string]
    $added = $false
    foreach ($l in ([System.IO.File]::ReadAllText($ud) -split "`r?`n")) {
        if ($l -match '/boot/firmware/hikari-darts/scripts/hikari-') {
            if (-not $added) { $out.Add($maj); $added = $true }
        } else { $out.Add($l) }
        if (-not $added -and $l -match '^runcmd:\s*$') { $out.Add($maj); $added = $true }
    }
    if (-not $added) { $out.Add('runcmd:'); $out.Add($maj) }
    [System.IO.File]::WriteAllText($ud, (($out -join "`n").TrimEnd() + "`n"), $u8)
    $cl = Join-Path $boot 'cmdline.txt'
    $clText = [System.IO.File]::ReadAllText($cl).Trim()
    if ($clText.Length -lt 40 -or $clText -notmatch 'root=') {
        Write-Host '  cmdline.txt de la carte est abime : je n''y touche pas. Dites-le a Claude ou refaites la carte.' -ForegroundColor Red
        exit 1
    }
    if ($clText -notmatch 'cloud-init=enabled') { [System.IO.File]::WriteAllText($cl, $clText + ' cloud-init=enabled' + "`n", $u8) }
    Write-Host ''
    Write-Host '  Mise a jour prete. Ejectez la carte (clic droit > Ejecter), remettez-la dans le Raspberry' -ForegroundColor Green
    Write-Host '  et allumez-le : il installe la nouvelle version et redemarre tout seul (2 a 5 minutes).' -ForegroundColor Green
    Write-Host '  Internet n''est necessaire que si la nouvelle version demande un nouveau paquet.' -ForegroundColor Green
    Write-Host ''
    exit 0
}

# 4. Première installation : lancement de l'installation dans user-data (cloud-init, premier démarrage)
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
