# Annonces de la borne avec une voix Windows (hors ligne). Écrit un WAV par phrase dans .\voix
#   powershell -ExecutionPolicy Bypass -File voix_windows.ps1 [-Voix "Microsoft Mark"]
param([string]$Voix = 'Microsoft Mark', [string]$Dossier = (Join-Path $PSScriptRoot 'voix'))
$ErrorActionPreference = 'Stop'
$phrases = [ordered]@{
  'award_ton80' = 'Ton eighty!'; 'award_hat_trick' = 'Hat trick!'; 'award_high_ton' = 'High ton!'
  'award_low_ton' = 'Low ton!'; 'award_three_bed' = 'Three in a bed!'; 'award_three_black' = 'Three in the black!'
  'award_white_horse' = 'White horse!'; 'award_marks9' = 'Nine marks!'; 'award_marks8' = 'Eight marks!'
  'award_marks7' = 'Seven marks!'; 'award_marks6' = 'Six marks!'; 'award_marks5' = 'Five marks!'
  'award_shanghai' = 'Shanghai!'; 'award_jackpot' = 'Jackpot!'; 'award_checkout' = 'Check out!'
  'award_killer' = 'Killer!'; 'award_perfect' = 'Perfect!'; 'award_half' = 'Half it!'
  'game_start' = 'Game on!'; 'win' = 'Winner!'
}
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -eq $Voix } | Select-Object -First 1
if (-not $v) { throw "Voix introuvable : $Voix" }
$synth.Voice = $v
New-Item -ItemType Directory -Force -Path $Dossier | Out-Null
foreach ($k in $phrases.Keys) {
  # un peu plus lent et plus grave qu'une lecture normale : ton d'annonceur
  $ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><prosody rate='-8%' pitch='-6%' volume='x-loud'>$($phrases[$k])</prosody></speak>"
  $stream = Await ($synth.SynthesizeSsmlToStreamAsync($ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
  $n = [uint32]$stream.Size
  Await ($reader.LoadAsync($n)) ([uint32]) | Out-Null
  $bytes = New-Object byte[] $n
  $reader.ReadBytes($bytes)
  [IO.File]::WriteAllBytes((Join-Path $Dossier "$k.wav"), $bytes)
  "$k.wav  $n octets"
}
