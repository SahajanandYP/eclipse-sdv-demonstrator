param([string]$Deck, [string]$OutDir, [int]$From = 1, [int]$To = 0)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $OutDir | Out-Null
$out = (Resolve-Path $OutDir).Path
$pp = New-Object -ComObject PowerPoint.Application
try {
  $d = $pp.Presentations.Open((Resolve-Path $Deck).Path, $true, $false, $false)
  $n = $d.Slides.Count
  if ($To -le 0 -or $To -gt $n) { $To = $n }
  for ($i = $From; $i -le $To; $i++) {
    $d.Slides($i).Export((Join-Path $out ("s{0:00}.png" -f $i)), "PNG", 1600, 900)
  }
  "slides: $n"
  $d.Close()
} finally {
  $pp.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp) | Out-Null
}
