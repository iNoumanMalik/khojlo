param([string]$src,[string]$dst)
$app = New-Object -ComObject PowerPoint.Application
try { $p = $app.Presentations.Open($src, $true, $false, $false); $p.SaveAs($dst, 24); Write-Output ("slides: " + $p.Slides.Count + " " + $p.PageSetup.SlideWidth + "x" + $p.PageSetup.SlideHeight); $p.Close() } finally { $app.Quit() }
