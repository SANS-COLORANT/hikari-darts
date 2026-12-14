# Lance le rendu des animations HIKARI (images puis vidéo maître) en empêchant le PC de se mettre en veille
# pendant le calcul. Rien n'est modifié dans les réglages d'alimentation : la demande s'arrête avec ce script.
#   powershell -ExecutionPolicy Bypass -File rendre.ps1 award_ton80,award_hat_trick
#   powershell -ExecutionPolicy Bypass -File rendre.ps1            (toutes les animations)
param([string]$quoi = '')
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
Add-Type -Namespace HK -Name Veille -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[HK.Veille]::SetThreadExecutionState([uint32]2147483649) | Out-Null   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$only = @()
if ($quoi) { $only = @('--only', $quoi) }
& $blender -b --factory-startup --python hikari_animations.py -- rendu @only *> (Join-Path $PSScriptRoot 'rendu.log')
& $blender -b --factory-startup --python hikari_animations.py -- video @only *> (Join-Path $PSScriptRoot 'video.log')
[HK.Veille]::SetThreadExecutionState([uint32]2147483648) | Out-Null   # ES_CONTINUOUS : fin de la demande
Add-Content (Join-Path $PSScriptRoot 'progression.txt') ((Get-Date -Format 'HH:mm:ss') + ' LANCEUR TERMINE ' + $quoi)
