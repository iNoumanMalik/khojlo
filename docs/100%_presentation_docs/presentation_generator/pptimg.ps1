param([string]$pptx,[string]$outdir,[int]$w=1280)
New-Item -ItemType Directory -Force $outdir | Out-Null
$app = New-Object -ComObject PowerPoint.Application
try {
  $p = $app.Presentations.Open($pptx, $true, $false, $false)
  $h = [int]($w * $p.PageSetup.SlideHeight / $p.PageSetup.SlideWidth)
  $p.Export($outdir, "PNG", $w, $h)
  Write-Output ("slides: " + $p.Slides.Count + " size " + $p.PageSetup.SlideWidth + "x" + $p.PageSetup.SlideHeight)
  $p.Close()
} finally { $app.Quit() }
