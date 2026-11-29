"""Inventário de hardware, drivers e verificação de atualizações (somente leitura)."""
import json
import re
import urllib.parse
import urllib.request
from datetime import date, datetime

from performer.core import winapi

# ------------------------------------------------------------------ inventário

_INVENTORY_SCRIPT = r"""
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$bb = Get-CimInstance Win32_BaseBoard
$bios = Get-CimInstance Win32_BIOS
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$disp = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'

# VRAM real fica no registro (Win32_VideoController limita a 4 GB)
$vram = @{}
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' -ErrorAction SilentlyContinue |
  ForEach-Object {
    $p = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
    if ($p.MatchingDeviceId -and $p.'HardwareInformation.qwMemorySize') {
      $vram[$p.DriverDesc] = [int64]$p.'HardwareInformation.qwMemorySize'
    }
  }

$monitors = @()
try {
  $monitors = @(Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorID -ErrorAction Stop | ForEach-Object {
    $n = ($_.UserFriendlyName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join ''
    $m = ($_.ManufacturerName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join ''
    [pscustomobject]@{ Name = $n; Maker = $m }
  })
} catch {}

[pscustomobject]@{
  OS = [pscustomobject]@{ Caption = $os.Caption; Version = $disp.DisplayVersion; Build = "$($os.BuildNumber).$($disp.UBR)"
                          Arch = $os.OSArchitecture; Installed = $os.InstallDate.ToString('yyyy-MM-dd')
                          LastBoot = $os.LastBootUpTime.ToString('yyyy-MM-dd HH:mm') }
  Computer = [pscustomobject]@{ Maker = $cs.Manufacturer; Model = $cs.Model; Ram = [int64]$cs.TotalPhysicalMemory }
  Board = [pscustomobject]@{ Maker = $bb.Manufacturer; Product = $bb.Product
                             Bios = $bios.SMBIOSBIOSVersion; BiosDate = $bios.ReleaseDate.ToString('yyyy-MM-dd') }
  Cpu = [pscustomobject]@{ Name = $cpu.Name.Trim(); Cores = $cpu.NumberOfCores; Threads = $cpu.NumberOfLogicalProcessors
                           Mhz = $cpu.MaxClockSpeed }
  Gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    [pscustomobject]@{ Name = $_.Name; Driver = $_.DriverVersion; DriverDate = $_.DriverDate.ToString('yyyy-MM-dd')
                       Vram = $vram[$_.Name]; PnpId = $_.PNPDeviceID
                       Res = "$($_.CurrentHorizontalResolution)x$($_.CurrentVerticalResolution)"; Hz = $_.CurrentRefreshRate }
  })
  Ram = @(Get-CimInstance Win32_PhysicalMemory | ForEach-Object {
    [pscustomobject]@{ Maker = $_.Manufacturer; Part = "$($_.PartNumber)".Trim(); Size = [int64]$_.Capacity
                       Speed = $_.ConfiguredClockSpeed; Slot = $_.DeviceLocator }
  })
  Disks = @(Get-PhysicalDisk | ForEach-Object {
    [pscustomobject]@{ Name = $_.FriendlyName; Media = "$($_.MediaType)"; Bus = "$($_.BusType)"; Size = [int64]$_.Size
                       Health = "$($_.HealthStatus)" }
  })
  Monitors = $monitors
  Network = @(Get-CimInstance Win32_NetworkAdapter -Filter 'PhysicalAdapter=True' | Where-Object { $_.PNPDeviceID -notlike 'ROOT\*' } |
    ForEach-Object { [pscustomobject]@{ Name = $_.Name; Connected = ($_.NetConnectionStatus -eq 2); Speed = $_.Speed } })
  Audio = @(Get-CimInstance Win32_SoundDevice | ForEach-Object { $_.Name })
} | ConvertTo-Json -Depth 5 -Compress
"""


def inventory() -> dict:
    result = winapi.powershell(_INVENTORY_SCRIPT, timeout=120)
    if not result.stdout.strip():
        raise RuntimeError(result.stderr.strip() or "Sem resposta do Windows")
    return json.loads(result.stdout)


# ------------------------------------------------------------------ drivers

_DRIVERS_SCRIPT = r"""
$problems = @{}
Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  ForEach-Object { $problems[$_.PNPDeviceID] = [int]$_.ConfigManagerErrorCode }
$list = @(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName } | ForEach-Object {
  [pscustomobject]@{
    Device = $_.DeviceName; Class = $_.DeviceClass; Provider = $_.DriverProviderName
    Maker = $_.Manufacturer; Version = $_.DriverVersion
    Date = if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { $null }
    Inf = $_.InfName; Id = $_.DeviceID; Error = $problems[$_.DeviceID]
  }
})
# Dispositivos com erro e sem driver nenhum
$known = @{}; $list | ForEach-Object { $known[$_.Id] = 1 }
$missing = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 -and -not $known[$_.PNPDeviceID] } |
  ForEach-Object { [pscustomobject]@{ Device = $_.Name; Class = $_.PNPClass; Provider = $null; Maker = $_.Manufacturer
                                      Version = $null; Date = $null; Inf = $null; Id = $_.PNPDeviceID
                                      Error = [int]$_.ConfigManagerErrorCode } })
@($list + $missing) | ConvertTo-Json -Compress
"""

# Significado dos códigos de erro mais comuns do Gerenciador de Dispositivos
ERROR_CODES = {
    1: ("Não configurado corretamente", "Not configured correctly"),
    3: ("Driver corrompido ou sem memória", "Driver corrupted or out of memory"),
    10: ("O dispositivo não pode iniciar", "Device cannot start"),
    12: ("Recursos insuficientes", "Not enough resources"),
    18: ("Reinstale o driver", "Reinstall the driver"),
    22: ("Desativado", "Disabled"),
    24: ("Dispositivo ausente ou com defeito", "Device missing or not working"),
    28: ("Driver não instalado", "Driver not installed"),
    31: ("O driver não carregou", "Driver failed to load"),
    39: ("Driver corrompido ou ausente", "Driver corrupted or missing"),
    43: ("O Windows parou o dispositivo após um erro", "Windows stopped the device after an error"),
    45: ("Dispositivo desconectado", "Device not connected"),
    52: ("Assinatura do driver inválida", "Driver signature invalid"),
}

OLD_DRIVER_YEARS = 3


class Driver:
    __slots__ = ("device", "dev_class", "provider", "maker", "version", "date", "inf", "device_id",
                 "error", "update")

    def __init__(self, raw: dict):
        self.device = raw.get("Device") or ""
        self.dev_class = raw.get("Class") or ""
        self.provider = raw.get("Provider") or ""
        self.maker = raw.get("Maker") or ""
        self.version = raw.get("Version") or ""
        self.date = _parse_date(raw.get("Date"))
        self.inf = raw.get("Inf") or ""
        self.device_id = raw.get("Id") or ""
        self.error = raw.get("Error")  # código do Gerenciador de Dispositivos, ou None
        self.update = None  # título da atualização encontrada no Windows Update

    @property
    def is_microsoft(self) -> bool:
        return "microsoft" in self.provider.lower() or not self.provider

    @property
    def is_old(self) -> bool:
        """Drivers de fabricantes com mais de X anos. Os da Microsoft têm data antiga de propósito."""
        if self.is_microsoft or not self.date:
            return False
        return (date.today() - self.date).days > OLD_DRIVER_YEARS * 365

    @property
    def status(self) -> str:
        if self.error and self.error != 22:
            return "error"
        if self.update:
            return "update"
        if self.error == 22:
            return "disabled"
        if self.is_old:
            return "old"
        return "ok"


def _parse_date(raw) -> date | None:
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date() if raw else None
    except ValueError:
        return None


def drivers() -> list[Driver]:
    result = winapi.powershell(_DRIVERS_SCRIPT, timeout=180)
    text = result.stdout.strip()
    if not text:
        raise RuntimeError(result.stderr.strip() or "Sem resposta do Windows")
    data = json.loads(text)
    items = [Driver(d) for d in (data if isinstance(data, list) else [data])]
    return sorted(items, key=lambda d: (d.dev_class.lower(), d.device.lower()))


# ------------------------------------------------------------------ Windows Update (somente busca)

_WU_SCRIPT = r"""
$s = New-Object -ComObject Microsoft.Update.Session
$q = $s.CreateUpdateSearcher()
$q.Online = $true
$r = $q.Search("IsInstalled=0 and Type='Driver' and IsHidden=0")
@($r.Updates | ForEach-Object {
  [pscustomobject]@{ Title = $_.Title; Model = $_.DriverModel; Class = $_.DriverClass
                     Provider = $_.DriverProvider
                     Date = if ($_.DriverVerDate) { $_.DriverVerDate.ToString('yyyy-MM-dd') } else { $null } }
}) | ConvertTo-Json -Compress
"""


def windows_update_drivers() -> list[dict]:
    """Pergunta ao Windows Update quais drivers novos existem. Não baixa nem instala nada."""
    result = winapi.powershell(_WU_SCRIPT, timeout=600)
    if result.returncode != 0 and not result.stdout.strip():
        raise RuntimeError(result.stderr.strip() or "Windows Update não respondeu")
    text = result.stdout.strip()
    if not text:
        return []
    data = json.loads(text)
    return data if isinstance(data, list) else [data]


def attach_updates(items: list[Driver], updates: list[dict]):
    """Marca os drivers que o Windows Update realmente melhora.

    O Windows prefere o driver do fabricante ao genérico da Microsoft mesmo que seja mais antigo;
    fora isso, só conta como atualização se a data oferecida for mais nova que a instalada."""
    for upd in updates:
        model = (upd.get("Model") or "").strip().lower()
        offered = _parse_date(upd.get("Date"))
        vendor_offer = "microsoft" not in (upd.get("Provider") or upd.get("Title") or "").lower()
        for d in items:
            if not model or d.device.strip().lower() != model:
                continue
            newer = offered and d.date and offered > d.date
            replaces_generic = d.is_microsoft and vendor_offer
            if newer or replaces_generic or not d.date:
                d.update = upd.get("Title")


# ------------------------------------------------------------------ NVIDIA

NVIDIA_LOOKUP = ("https://gfwsl.geforce.com/nvidia_web_services/controller.gfeclientcontent.NG.php/"
                 "com.nvidia.services.GFEClientContent_NG.getDispDrvrByDevid/")


def nvidia_version(windows_version: str) -> str:
    """32.0.16.2140 (versão do Windows) -> 621.40 (versão que a NVIDIA divulga)."""
    digits = "".join(windows_version.split(".")[-2:])
    if len(digits) < 5 or not digits.isdigit():
        return ""
    tail = digits[-5:]
    return f"{tail[:3]}.{tail[3:]}"


def nvidia_latest(pnp_id: str, lang: str = "pt") -> dict | None:
    """Consulta o serviço da NVIDIA (o mesmo usado pelo app da NVIDIA). Envia só o código do modelo da placa."""
    match = re.search(r"DEV_([0-9A-F]{4})", pnp_id, re.I)
    if not match:
        return None
    params = {"dIDa": [f"{match.group(1).upper()}_10DE"], "osC": "10.0", "osB": "", "is6": "1",
              "lg": "1046" if lang == "pt" else "1033", "iLp": "1", "prvMd": "0", "gcV": "",
              "gIsB": "0", "dch": "1", "upCRD": "0", "isCRD": "0"}
    url = NVIDIA_LOOKUP + urllib.parse.quote(json.dumps(params, separators=(",", ":")), safe="")
    req = urllib.request.Request(url, headers={"User-Agent": "Performer"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    info = data.get("DriverAttributes") or {}
    if not info.get("Version"):
        return None
    return {
        "version": info["Version"],
        "name": info.get("Name") or "",
        "date": (info.get("ReleaseDateTime") or "")[:10],
        "details": info.get("DetailsURL") or "",
    }


def compare_versions(a: str, b: str) -> int:
    pa = [int(x) for x in re.findall(r"\d+", a)]
    pb = [int(x) for x in re.findall(r"\d+", b)]
    return (pa > pb) - (pa < pb)
