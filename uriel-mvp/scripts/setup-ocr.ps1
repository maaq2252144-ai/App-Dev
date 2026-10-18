$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$tesseractExe = Join-Path $env:ProgramFiles 'Tesseract-OCR\tesseract.exe'
if (-not (Test-Path -LiteralPath $tesseractExe)) {
    winget install --id UB-Mannheim.TesseractOCR --exact --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw 'Tesseract installation failed.' }
}
$languageDir = Join-Path $projectRoot '.tools\tessdata'
New-Item -ItemType Directory -Force -Path $languageDir | Out-Null
foreach ($language in @('eng', 'fil')) {
    $destination = Join-Path $languageDir "$language.traineddata"
    if (-not (Test-Path -LiteralPath $destination)) {
        Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$language.traineddata" -OutFile $destination
    }
}
& $tesseractExe --tessdata-dir $languageDir --list-langs
if ($LASTEXITCODE -ne 0) { throw 'Tesseract language verification failed.' }
