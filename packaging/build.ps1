# Gera o executável e o instalador do Performer.
# Uso (na pasta do projeto):  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
# Saída: dist\Performer-Setup-<versão>.exe
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"

# 1) Versão a partir de performer/__init__.py
$version = (& $py -c "import performer; print(performer.__version__)").Trim()
$parts = ($version.Split(".") + @("0", "0", "0"))[0..3] -join ", "
Write-Host "Versao $version"

# 2) Informações de versão do Performer.exe (aparecem em Propriedades > Detalhes)
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($parts), prodvers=($parts)),
  kids=[
    StringFileInfo([StringTable('041604B0', [
      StringStruct('CompanyName', 'StrikerCSBR'),
      StringStruct('FileDescription', 'StrikerCSBR - Performer'),
      StringStruct('FileVersion', '$version'),
      StringStruct('ProductName', 'StrikerCSBR - Performer'),
      StringStruct('ProductVersion', '$version'),
      StringStruct('OriginalFilename', 'Performer.exe')])]),
    VarFileInfo([VarStruct('Translation', [1046, 1200])])
  ]
)
"@ | Set-Content -Encoding utf8 (Join-Path $PSScriptRoot "version_info.txt")

# 3) Ícone
& $py (Join-Path $PSScriptRoot "make_icon.py")

# 3b) Sensores avançados (baixa versões fixas e confere o SHA-256)
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "build_sensors.ps1")
if ($LASTEXITCODE -ne 0) { throw "Falha ao montar os sensores" }

# 4) Executável (PyInstaller)
& $py -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller (Join-Path $PSScriptRoot "performer.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou" }

# 5) Instalador (Inno Setup)
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 nao encontrado (winget install JRSoftware.InnoSetup)" }
& $iscc "/DAppVersion=$version" /Q (Join-Path $PSScriptRoot "installer.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup falhou" }

$setup = Join-Path $root "dist\Performer-Setup-$version.exe"
Write-Host ("Pronto: {0} ({1:N1} MB)" -f $setup, ((Get-Item $setup).Length / 1MB))
