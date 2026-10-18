$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskOutput = Join-Path $taskRoot 'data\qa\word-render'
New-Item -ItemType Directory -Force -Path $taskOutput | Out-Null
Add-Type -AssemblyName System.Drawing
Write-Output 'Creating Word automation instance'
$taskWord = New-Object -ComObject Word.Application
Write-Output 'Created Word automation instance'
$taskWord.Visible = $false
$taskWord.DisplayAlerts = 0
$taskWord.AutomationSecurity = 3
$taskWord.Options.UpdateLinksAtOpen = $false
try {
  foreach ($taskName in @('01_Witness_statement','02_Alibi_statement')) {
    Write-Output "Opening $taskName"
    $taskDocument = $taskWord.Documents.Open((Join-Path $taskRoot "data\pitch-demo\$taskName.docx"), $false, $true)
    Write-Output "Opened $taskName"
    try {
      $taskBits = $taskDocument.Content.EnhMetaFileBits
      Write-Output "Captured $taskName"
      $taskStream = [IO.MemoryStream]::new([byte[]]$taskBits)
      $taskImage = [Drawing.Image]::FromStream($taskStream)
      $taskBitmap = [Drawing.Bitmap]::new($taskImage.Width,$taskImage.Height)
      $taskGraphics = [Drawing.Graphics]::FromImage($taskBitmap)
      $taskGraphics.Clear([Drawing.Color]::White)
      $taskGraphics.DrawImage($taskImage,0,0,$taskImage.Width,$taskImage.Height)
      $taskBitmap.Save((Join-Path $taskOutput "$taskName.png"),[Drawing.Imaging.ImageFormat]::Png)
      $taskGraphics.Dispose(); $taskBitmap.Dispose(); $taskImage.Dispose(); $taskStream.Dispose()
      Write-Output "Rendered $taskName"
    }
    finally { $taskDocument.Close(0) }
  }
} finally { $taskWord.Quit() }
