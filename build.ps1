param([string]$Python = "$PSScriptRoot\.venv\Scripts\python.exe")
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    & $Python -m PyInstaller --noconfirm --onefile --windowed --name RunPilot --icon pilot.ico --add-data "assets;assets" --add-data "pilot.ico;." --add-data "sample.jpg;." --exclude-module scipy --exclude-module sympy --exclude-module matplotlib --exclude-module pip app.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    & $Python notices.py
    if ($LASTEXITCODE -ne 0) { throw 'Cannot collect dependency notices' }
    $bundle = 'dist\RunPilot-Windows-x64.zip'
    Compress-Archive -LiteralPath 'dist\RunPilot.exe','LICENSE','README.md','dist\THIRD-PARTY.txt' -DestinationPath $bundle -Force
    $hash = (Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  RunPilot-Windows-x64.zip" | Set-Content -Encoding ASCII -LiteralPath 'dist\SHA256SUMS.txt'
} finally {
    Pop-Location
}
