# Run from a Windows x64 build machine with Python 3.12 available.
# The resulting folder runs without Python on the destination machine.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
python -m pip install -r requirements.txt "pyinstaller>=6,<7"
if ($LASTEXITCODE -ne 0) { throw "No se instalaron las dependencias." }
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Las pruebas fallaron." }
python -m PyInstaller --noconfirm --clean --onedir --windowed --name PDF-MASTER --version-file packaging/windows-version.txt --collect-all pypdfium2 --collect-all pypdfium2_raw run.py
if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el ejecutable." }
$target = Join-Path $PWD "dist\PDF-MASTER"
$exe = Join-Path $target "PDF-MASTER.exe"
if (-not (Test-Path $exe)) { throw "No se genero el EXE." }
$info = (Get-Item $exe).VersionInfo
if ($info.CompanyName -ne "Nah086" -or $info.ProductVersion -ne "1.1.1" -or $info.FileDescription -ne "PDF MASTER - Nah086") {
    throw "No se incorporaron correctamente los datos del autor al ejecutable."
}
Write-Host "Metadatos de autor verificados: $($info.CompanyName) | $($info.ProductVersion)"

# Package the OCR engine when it is installed on the build machine.
# The engine is a third-party dependency, not a cloud service.
$ocr = Join-Path $env:ProgramFiles "Tesseract-OCR"
if (-not (Test-Path (Join-Path $ocr "tesseract.exe"))) {
    throw "Instala Tesseract OCR en la maquina de compilacion antes de empaquetar."
}
Copy-Item $ocr (Join-Path $target "tesseract") -Recurse -Force
$tessdata = Join-Path $target "tesseract\tessdata"
New-Item -ItemType Directory -Path $tessdata -Force | Out-Null
foreach ($lang in @("eng", "spa")) {
    if (-not (Test-Path (Join-Path $tessdata "$lang.traineddata"))) {
        Invoke-WebRequest -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$lang.traineddata" -OutFile (Join-Path $tessdata "$lang.traineddata")
    }
}
# Keep the installed engine's license materials and the model license.
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/LICENSE" -OutFile (Join-Path $tessdata "LICENSE")
$print = Join-Path $target "LEEME.txt"
@"
PDF MASTER 1.1.1 - Edicion portatil para Windows x64
Desarrollado por Nah086

1. Extrae TODA la carpeta PDF-MASTER.
2. Ejecuta PDF-MASTER.exe.
3. Conserva _internal y tesseract junto al EXE.

No necesitas instalar Python, ni Tesseract en el computador de destino.
No se suben documentos. El OCR usa los modelos de espanol e ingles incluidos.
Los archivos originales nunca se reemplazan.

Nah086 es la firma de autor visible y la identidad declarada en los metadatos.
El ejecutable no cuenta con firma digital de editor (certificado Authenticode).
El codigo fuente y la documentacion estan en el repositorio PDF-MASTER.
"@ | Set-Content -Encoding UTF8 $print
python packaging/collect-licenses.py $target
if ($LASTEXITCODE -ne 0) { throw "No se recopilaron las licencias." }
$reportDir = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { $env:TEMP }
$report = Join-Path $reportDir "pdf-master-selftest.txt"
$process = Start-Process -FilePath $exe -ArgumentList "--self-test --require-ocr --report `"$report`"" -PassThru -Wait
if (Test-Path $report) { Get-Content $report }
if ($process.ExitCode -ne 0 -or -not (Test-Path $report)) { throw "Fallo la prueba del EXE empaquetado." }
if ((Get-Content $report -Raw) -notmatch "^PASS:") { throw "Reporte de prueba invalido." }
$archive = Join-Path $PWD "dist\PDF-MASTER-Windows-x64.zip"
Compress-Archive -Path $target -DestinationPath $archive -Force
Get-FileHash -Path $archive -Algorithm SHA256 | ForEach-Object {
    "$($_.Hash)  PDF-MASTER-Windows-x64.zip" | Set-Content -Encoding ascii "dist\SHA256SUMS.txt"
}
Write-Host "Paquete listo: $archive"
