# Monta a pasta sensors_runtime\ (leitor de sensores + LibreHardwareMonitorLib + instalador do PawnIO).
# Baixa versões FIXAS e confere o SHA-256: se um arquivo não bater, o processo para.
# Uso: powershell -ExecutionPolicy Bypass -File packaging\build_sensors.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "sensors_runtime"
$cache = Join-Path $root "build\sensors_cache"
New-Item -ItemType Directory -Force $out, $cache | Out-Null
$ProgressPreference = "SilentlyContinue"

$downloads = @(
    @{ Name = "LHM.zip"; Url = "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/download/v0.9.6/LibreHardwareMonitor.zip";
       Sha = "086D9F1B5A99E643EDC2CFAAAC16051685B551E4C5AC0B32A57C58C0E529C001" },
    @{ Name = "PawnIO_setup.exe"; Url = "https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe";
       Sha = "1F519A22E47187F70A1379A48CA604981C4FCF694F4E65B734AAA74A9FBA3032" },
    # PresentMon (Intel, MIT): FPS de qualquer jogo/placa, lendo os eventos do próprio Windows
    @{ Name = "PresentMon-2.6.0-x64.exe"; Url = "https://github.com/GameTechDev/PresentMon/releases/download/v2.6.0/PresentMon-2.6.0-x64.exe";
       Sha = "B2A706BC6AD475749E3B7E3409263AA1E6906D45BDCF993F6DBC0F660188F1AF" }
)
foreach ($d in $downloads) {
    $file = Join-Path $cache $d.Name
    if (-not (Test-Path $file) -or (Get-FileHash $file -Algorithm SHA256).Hash -ne $d.Sha) {
        Write-Host "Baixando $($d.Name)..."
        Invoke-WebRequest $d.Url -OutFile $file -UseBasicParsing
    }
    $hash = (Get-FileHash $file -Algorithm SHA256).Hash
    if ($hash -ne $d.Sha) { Remove-Item $file; throw "SHA-256 de $($d.Name) não confere ($hash). Abortado por segurança." }
}

# Instalador do PawnIO: precisa ter assinatura válida do autor
$pawn = Join-Path $cache "PawnIO_setup.exe"
$sig = Get-AuthenticodeSignature $pawn
if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "namazso") { throw "Assinatura do PawnIO inválida" }
Copy-Item $pawn $out -Force

# PresentMon: precisa ter assinatura válida da Intel
$pm = Join-Path $cache "PresentMon-2.6.0-x64.exe"
$sig = Get-AuthenticodeSignature $pm
if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "O=Intel Corporation") { throw "Assinatura do PresentMon inválida" }
Copy-Item $pm (Join-Path $out "PresentMon.exe") -Force

# Bibliotecas (sem as de interface gráfica do LibreHardwareMonitor)
$lhm = Join-Path $cache "LHM"
if (Test-Path $lhm) { Remove-Item $lhm -Recurse -Force }
Expand-Archive (Join-Path $cache "LHM.zip") $lhm -Force
$skip = @("Aga.Controls.dll", "OxyPlot.dll", "OxyPlot.WindowsForms.dll", "Microsoft.Win32.TaskScheduler.dll")
Get-ChildItem $lhm -Filter *.dll | Where-Object { $skip -notcontains $_.Name } | Copy-Item -Destination $out -Force
Get-ChildItem $lhm -Filter "LICENSE*" -ErrorAction SilentlyContinue | Copy-Item -Destination (Join-Path $out "LibreHardwareMonitor-LICENSE.txt") -Force

# Leitor de sensores (compilador C# que já vem no Windows)
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$fw = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319"
& $csc /nologo /target:exe /platform:x64 /optimize+ /out:"$out\PerformerSensors.exe" `
    /r:"$out\LibreHardwareMonitorLib.dll" /r:"$out\DiskInfoToolkit.dll" /r:"$fw\netstandard.dll" /r:System.dll `
    (Join-Path $PSScriptRoot "sensors\PerformerSensors.cs")
if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar o leitor de sensores" }
Copy-Item (Join-Path $lhm "LibreHardwareMonitor.exe.config") "$out\PerformerSensors.exe.config" -Force
Copy-Item (Join-Path $PSScriptRoot "sensors\THIRD_PARTY_NOTICES.txt") $out -Force

Write-Host ("Sensores prontos em {0} ({1:N1} MB)" -f $out, ((Get-ChildItem $out -Recurse | Measure-Object Length -Sum).Sum / 1MB))
