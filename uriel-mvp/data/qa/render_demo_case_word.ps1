$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskOutput = Join-Path $taskRoot 'data\qa\demo-case-previews'
Add-Type -AssemblyName System.Drawing
$taskWord = New-Object -ComObject Word.Application
$taskWord.Visible = $false
$taskWord.DisplayAlerts = 0
$taskWord.AutomationSecurity = 3
try {
  foreach ($taskSource in Get-ChildItem (Join-Path $taskRoot 'data\demo-case-formats\*.docx')) {
    $taskDocument = $taskWord.Documents.Open($taskSource.FullName, $false, $true)
    try {
      $taskStream = [IO.MemoryStream]::new([byte[]]$taskDocument.Content.EnhMetaFileBits)
      $taskImage = [Drawing.Image]::FromStream($taskStream)
      $taskBitmap = [Drawing.Bitmap]::new($taskImage.Width,$taskImage.Height)
      $taskGraphics = [Drawing.Graphics]::FromImage($taskBitmap)
      $taskGraphics.Clear([Drawing.Color]::White)
      $taskGraphics.DrawImage($taskImage,0,0,$taskImage.Width,$taskImage.Height)
      $taskBitmap.Save((Join-Path $taskOutput ($taskSource.BaseName+'-word.png')),[Drawing.Imaging.ImageFormat]::Png)
      $taskGraphics.Dispose(); $taskBitmap.Dispose(); $taskImage.Dispose(); $taskStream.Dispose()
      Write-Output "Rendered $($taskSource.Name)"
    } finally { $taskDocument.Close(0) }
  }
} finally { $taskWord.Quit() }
