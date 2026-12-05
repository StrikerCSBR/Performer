# Teste de atualização: instala a versão PUBLICADA anterior numa pasta de teste, atualiza com o instalador
# NOVO (dist\) do jeito que a atualização automática faz, roda o autoteste e desinstala.
# Uso: powershell -ExecutionPolicy Bypass -File tests\upgrade_test.ps1 -Old 1.5.0 -New 1.5.1 [-Work pasta]
param([Parameter(Mandatory)][string]$Old, [Parameter(Mandatory)][string]$New, [string]$Work = "$env:TEMP\performer-upgrade-test")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$gh = "C:\Program Files\GitHub CLI\gh.exe"
$app = Join-Path $Work "app"
if (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" | Where-Object { $_.DisplayName -match 'Performer' }) {
    throw "Já existe um Performer instalado neste usuário: o teste não roda para não mexer nele."
}
New-Item -ItemType Directory -Force $Work | Out-Null
Remove-Item "$Work\*.exe", "$Work\*.json" -ErrorAction SilentlyContinue
& $gh release download "v$Old" --repo StrikerCSBR/Performer --pattern "Performer-Setup-$Old.exe" --dir $Work --clobber
Copy-Item (Join-Path $Root "dist\Performer-Setup-$New.exe") $Work -Force

function Invoke-Setup($exe, $argList) {
    $p = Start-Process $exe -ArgumentList $argList -PassThru
    $p.WaitForExit()  # espera só o instalador (não o Performer que ele reabre no fim)
    Start-Sleep 4
    Get-CimInstance Win32_Process -Filter "Name='Performer.exe'" |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($app, "OrdinalIgnoreCase") } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force; "  (Performer reaberto pelo instalador: fechado, PID $($_.ProcessId))" }
    "  instalador exit=$($p.ExitCode)"
}

function Test-Self($label) {
    $out = Join-Path $Work "self-$label.json"
    $p = Start-Process (Join-Path $app "Performer.exe") -ArgumentList "--selftest", $out -PassThru
    $p.WaitForExit()
    $j = Get-Content $out -Raw | ConvertFrom-Json
    $items = @($j.PSObject.Properties | Where-Object { $_.Value -is [psobject] -and $_.Value.PSObject.Properties['ok'] })
    $bad = @($items | Where-Object { -not $_.Value.ok } | ForEach-Object Name)
    "$label -> versão $($j.version), exit=$($p.ExitCode), itens OK: $($items.Count - $bad.Count)/$($items.Count) $(if ($bad) { 'FALHAS: ' + ($bad -join ',') })"
}

"1) Instalando a $Old publicada..."
Invoke-Setup "$Work\Performer-Setup-$Old.exe" @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=`"$app`"")
Test-Self $Old
"2) Atualizando para a $New (parâmetros da atualização automática)..."
Invoke-Setup "$Work\Performer-Setup-$New.exe" @("/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS")
Test-Self $New
"  PresentMon: $(Test-Path "$app\_internal\sensors\PresentMon.exe") | leitor de sensores: $(Test-Path "$app\_internal\sensors\PerformerSensors.exe")"
$entry = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" | Where-Object { $_.DisplayName -match 'Performer' }
"  Programas e Recursos: $($entry.DisplayName) $($entry.DisplayVersion)"
"3) Desinstalando..."
$p = Start-Process (Join-Path $app "unins000.exe") -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -PassThru
$p.WaitForExit()
Start-Sleep 4
$left = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" | Where-Object { $_.DisplayName -match 'Performer' }
"  entrada removida: $(-not $left) | pasta removida: $(-not (Test-Path (Join-Path $app 'Performer.exe')))"
