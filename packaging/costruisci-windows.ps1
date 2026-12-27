# Costruisce "dist\Viva voce Setup.exe" su un PC Windows: tasto destro > "Esegui con PowerShell", oppure da Claude Code.
# Fa tutto da solo: uv (Python), eseguibile, prova dell'eseguibile, Inno Setup, installatore.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function Check($what) { if ($LASTEXITCODE -ne 0) { Write-Host "Errore: $what" -ForegroundColor Red; Read-Host "Premi Invio"; exit 1 } }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "Installo uv..."
  irm https://astral.sh/uv/install.ps1 | iex
  $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}
$deps = @("--with", "pyinstaller>=6.10,<8", "--with", "pymupdf>=1.24,<2", "--with", "python-docx>=1.1,<2")
uv run --no-project --python 3.12 @deps python -m PyInstaller packaging\vivavoce.spec --noconfirm --distpath dist --workpath build
Check "PyInstaller"
uv run --no-project --python 3.12 packaging\smoke_test.py dist\VivaVoce\VivaVoce.exe tests\fixtures\prova_grafici.pdf
Check "prova dell'eseguibile"

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  Write-Host "Installo Inno Setup..."
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
  $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) { Write-Host "Inno Setup non trovato: installalo da https://jrsoftware.org/isdl.php" -ForegroundColor Red; Read-Host "Premi Invio"; exit 1 }
$version = (Select-String -Path vv\server.py -Pattern 'VERSION = "([^"]+)"').Matches[0].Groups[1].Value
$nome = (Select-String -Path vv\nome.py -Encoding utf8 -Pattern '^NOME = "([^"]+)"').Matches[0].Groups[1].Value
& $iscc "/DAppVersion=$version" "/DNome=$nome" packaging\windows\VivaVoce.iss
Check "Inno Setup"
Write-Host "Pronto: dist\$nome Setup.exe" -ForegroundColor Green
