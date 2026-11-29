"""Saúde do sistema: diagnóstico (somente leitura) e reparos oficiais do Windows (DISM, SFC, CHKDSK).

Os reparos usam apenas as ferramentas da própria Microsoft e exigem administrador.
"""
import json
import re
import subprocess
from datetime import datetime, timedelta

from performer.core import admin, winapi

DAYS = 90

_CHECK_SCRIPT = r"""
$since = (Get-Date).AddDays(-%DAYS%)
function Get-Events($filter) { @(Get-WinEvent -FilterHashtable $filter -ErrorAction SilentlyContinue) }

$shutdowns = Get-Events @{LogName='System'; Id=41; ProviderName='Microsoft-Windows-Kernel-Power'; StartTime=$since} |
  ForEach-Object {
    $d = @{}; ([xml]$_.ToXml()).Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
    [pscustomobject]@{ Time = $_.TimeCreated.ToString('yyyy-MM-dd HH:mm'); Bugcheck = [int64]$d.BugcheckCode
                       Sleep = [int]$d.SleepInProgress; Button = ($d.PowerButtonTimestamp -ne '0') }
  }
$bsods = Get-Events @{LogName='System'; Id=1001; ProviderName='Microsoft-Windows-WER-SystemErrorReporting'; StartTime=$since} |
  ForEach-Object { $_.TimeCreated.ToString('yyyy-MM-dd HH:mm') }
$whea = (Get-Events @{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime=$since}).Count

$disks = @(Get-PhysicalDisk | ForEach-Object {
  $r = $null
  try { $r = $_ | Get-StorageReliabilityCounter -ErrorAction Stop } catch {}
  [pscustomobject]@{ Name = $_.FriendlyName; Media = "$($_.MediaType)"; Health = "$($_.HealthStatus)"
                     Temp = if ($r) { $r.Temperature } else { $null }; Wear = if ($r) { $r.Wear } else { $null }
                     ReadErrors = if ($r) { $r.ReadErrorsUncorrected } else { $null }
                     Hours = if ($r) { $r.PowerOnHours } else { $null } }
})
$volumes = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
  [pscustomobject]@{ Drive = $_.DeviceID; Label = $_.VolumeName; Size = [int64]$_.Size; Free = [int64]$_.FreeSpace }
})
$reboot = (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired') -or
          (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending')
$restore = $null
try {
  $p = @(Get-ComputerRestorePoint -ErrorAction Stop)
  $restore = [pscustomobject]@{ Count = $p.Count
    Last = if ($p.Count) { ([Management.ManagementDateTimeConverter]::ToDateTime($p[-1].CreationTime)).ToString('yyyy-MM-dd HH:mm') } else { $null } }
} catch {}
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyy-MM-dd HH:mm')

[pscustomobject]@{ Shutdowns = @($shutdowns); Bsods = @($bsods); Whea = $whea; Disks = $disks; Volumes = $volumes
                   RebootPending = $reboot; Restore = $restore; Boot = $boot } | ConvertTo-Json -Depth 4 -Compress
"""


def quick_check() -> dict:
    """Diagnóstico rápido, somente leitura (alguns itens só aparecem como administrador)."""
    result = winapi.powershell(_CHECK_SCRIPT.replace("%DAYS%", str(DAYS)), timeout=180)
    if not result.stdout.strip():
        raise RuntimeError(result.stderr.strip() or "Sem resposta do Windows")
    data = json.loads(result.stdout)
    data["IsAdmin"] = admin.is_admin()
    return data


# ------------------------------------------------------------------ reparos

REPAIRS = ("restore", "dism", "sfc", "chkdsk")
FULL_SEQUENCE = ("restore", "dism", "sfc", "chkdsk")  # ordem recomendada pela Microsoft: DISM antes do SFC


def _command(step: str, drive: str = "C:") -> list[str]:
    if step == "restore":
        script = ("Checkpoint-Computer -Description 'Performer - antes dos reparos' "
                  "-RestorePointType MODIFY_SETTINGS -ErrorAction Stop; Write-Output 'OK'")
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
    if step == "dism":
        return ["dism.exe", "/Online", "/Cleanup-Image", "/RestoreHealth"]
    if step == "sfc":
        return ["sfc.exe", "/scannow"]
    if step == "chkdsk":
        return ["chkdsk.exe", drive, "/scan"]
    raise ValueError(step)


def _decode(chunk: bytes) -> str:
    # SFC escreve em UTF-16 quando a saída é redirecionada; os demais usam a página de código do console
    if chunk.count(b"\x00") > len(chunk) // 4:
        return chunk.decode("utf-16-le", "replace").replace("\x00", "")
    for enc in ("utf-8", "oem", "mbcs"):
        try:
            return chunk.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return chunk.decode("latin-1", "replace")


_PERCENT = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")


def run_repair(step: str, on_line, on_percent, should_stop=lambda: False) -> tuple[int, str]:
    """Executa um reparo e repassa o andamento. Retorna (código de saída, texto completo)."""
    if not admin.is_admin():
        raise PermissionError("admin")
    proc = subprocess.Popen(_command(step), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=winapi.CREATE_NO_WINDOW)
    text, pending = [], b""
    while True:
        chunk = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
        if not chunk:
            break
        pending += chunk
        if len(pending) % 2 and b"\x00" in pending:  # UTF-16 pela metade: espera o próximo pedaço
            continue
        piece = _decode(pending)
        pending = b""
        text.append(piece)
        for part in re.split(r"[\r\n]+", piece):
            part = part.strip()
            if not part:
                continue
            m = _PERCENT.findall(part)
            if m:
                try:
                    on_percent(min(100.0, float(m[-1].replace(",", "."))))
                except ValueError:
                    pass
            if not _PERCENT.fullmatch(part) and not re.fullmatch(r"[\[\]=\s\d.,%-]+", part):
                on_line(part)
        if should_stop():
            proc.terminate()
            break
    proc.wait()
    return proc.returncode, "".join(text)


def interpret(step: str, code: int, output: str) -> str:
    """Resume o resultado em: ok, repaired, problem, skipped, error."""
    low = output.lower()
    if step == "restore":
        if code == 0 and "ok" in low:
            return "ok"
        recent = "1440" in low or "frequency" in low or ("24" in low and ("hora" in low or "hour" in low))
        return "skipped" if recent else "error"  # Windows só cria 1 ponto a cada 24 h
    if step == "dism":
        return "ok" if code == 0 else "problem"
    if step == "sfc":
        if re.search(r"não encontrou nenhuma viola|did not find any integrity", low):
            return "ok"
        if re.search(r"reparou com êxito|reparou-os com êxito|successfully repaired", low):
            return "repaired"
        if re.search(r"não pôde|não conseguiu|unable to fix|could not perform", low):
            return "problem"
        return "ok" if code == 0 else "error"
    if step == "chkdsk":
        return {0: "ok", 1: "repaired", 2: "ok", 3: "problem"}.get(code, "error")
    return "error"


def summarize_shutdowns(data: dict) -> tuple[int, str | None]:
    events = data.get("Shutdowns") or []
    if isinstance(events, dict):
        events = [events]
    last = max((e["Time"] for e in events), default=None)
    return len(events), last


def uptime_hours(data: dict) -> float:
    try:
        boot = datetime.strptime(data["Boot"], "%Y-%m-%d %H:%M")
        return max(0.0, (datetime.now() - boot) / timedelta(hours=1))
    except (KeyError, ValueError):
        return 0.0
