param([string]$docx,[string]$pdf)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
  $d = $w.Documents.Open($docx, $false, $true)
  $d.ExportAsFixedFormat($pdf, 17)
  Write-Output ("pages: " + $d.ComputeStatistics(2))
  $d.Close(0)
} finally { $w.Quit() }
