# Instalează fonturile Barlow (licență SIL OFL, vezi fonts/OFL.txt) doar pentru utilizatorul curent, fără drepturi de administrator.
# PowerPoint le folosește în prezentare și le încorporează în .pptx, ca să arate la fel și pe alt calculator.
$src = Join-Path $PSScriptRoot 'fonts'
$dst = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Fonts'
$reg = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
New-Item -ItemType Directory -Force -Path $dst | Out-Null
$names = @{
  'Barlow_400Regular.ttf'               = 'Barlow Regular'
  'Barlow_500Medium.ttf'                = 'Barlow Medium'
  'Barlow_600SemiBold.ttf'              = 'Barlow SemiBold'
  'BarlowCondensed_600SemiBold.ttf'     = 'Barlow Condensed SemiBold'
  'BarlowCondensed_700Bold.ttf'         = 'Barlow Condensed Bold'
  'BarlowSemiCondensed_600SemiBold.ttf' = 'Barlow Semi Condensed SemiBold'
  'BarlowSemiCondensed_700Bold.ttf'     = 'Barlow Semi Condensed Bold'
}
foreach ($f in $names.Keys) {
  $to = Join-Path $dst $f
  Copy-Item -Force (Join-Path $src $f) $to
  New-ItemProperty -Path $reg -Name "$($names[$f]) (TrueType)" -Value $to -PropertyType String -Force | Out-Null
  Write-Host "instalat: $($names[$f])"
}
Write-Host 'Gata. Repornește PowerPoint dacă era deschis.'
