"""Leitura dos programas instalados e desinstalação pelo desinstalador oficial."""
import json
import os
import re
import time
import winreg
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import psutil

from performer.core import winapi
from performer.core.recommendations import KEEP, Advice, advise

UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
SOURCES = (
    (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY, "machine"),
    (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY, "machine"),
    (winreg.HKEY_CURRENT_USER, 0, "user"),
)
SKIP_RELEASE_TYPES = {"update", "hotfix", "security update", "service pack"}

# Desinstaladores conhecidos por reiniciar o computador sozinhos ao terminar
RESTARTS_PC = re.compile(
    r"armoury crate|\baura\b|rog live|asus framework|gamesdk|ambient ?hal|"
    r"nvidia .*driver|amd software|amd chipset|realtek .*(audio|ethernet|lan)|intel\(r\) .*driver|"
    r"virtualbox|vmware|hyper-v",
    re.IGNORECASE,
)


@dataclass
class Program:
    name: str
    publisher: str = ""
    version: str = ""
    size: int = 0  # bytes; 0 = desconhecido
    installed: date | None = None
    kind: str = "desktop"  # "desktop" ou "store"
    scope: str = "machine"  # "machine" (todos os usuários) ou "user"
    location: str = ""
    icon: str = ""
    uninstall_cmd: str = ""
    quiet_cmd: str = ""  # QuietUninstallString: desinstalação sem perguntas informada pelo próprio programa
    package: str = ""  # PackageFullName dos apps da Store
    ident: str = ""  # nome técnico do pacote da Store (ex.: Microsoft.BingNews)
    extra: dict = field(default_factory=dict)

    @property
    def advice(self) -> Advice:
        return advise(self.kind, self.ident, self.name)

    @property
    def can_uninstall(self) -> bool:
        return bool(self.uninstall_cmd or self.package)

    @property
    def broken(self) -> bool:
        """O desinstalador registrado não existe mais (programa apagado à mão, instalação quebrada)."""
        if self.kind != "desktop" or not self.uninstall_cmd:
            return False
        exe, _ = winapi.split_command(self.uninstall_cmd)
        if not os.path.isabs(exe) or os.path.basename(exe).lower() == "msiexec.exe":
            return False
        return not os.path.exists(exe)

    @property
    def can_quick(self) -> bool:
        return quick_command(self) is not None

    @property
    def reg_key(self) -> tuple | None:
        """(hive, visão 32/64, caminho) da entrada deste programa em Programas e Recursos."""
        return self.extra.get("reg")

    @property
    def restarts_pc(self) -> bool:
        return bool(RESTARTS_PC.search(f"{self.name} {self.ident}"))

    @property
    def sensitive(self) -> bool:
        """Necessário ao Windows, a drivers ou a outros programas: pede atenção extra."""
        return self.advice.level == KEEP


# ---------------------------------------------------------------- leitura

def _value(key, name):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def _parse_date(raw, key) -> date | None:
    if isinstance(raw, str) and re.fullmatch(r"\d{8}", raw.strip()):
        try:
            return datetime.strptime(raw.strip(), "%Y%m%d").date()
        except ValueError:
            pass
    # Sem data registrada: usa a última modificação da chave no registro
    try:
        ticks = winreg.QueryInfoKey(key)[2]  # 100 ns desde 1601
        return (datetime(1601, 1, 1) + timedelta(microseconds=ticks // 10)).date()
    except OSError:
        return None


def _read_desktop() -> list[Program]:
    found = []
    for hive, view, scope in SOURCES:
        try:
            root = winreg.OpenKey(hive, UNINSTALL, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    sub = winreg.EnumKey(root, i)
                    with winreg.OpenKey(root, sub) as key:
                        prog = _program_from_key(key, scope)
                except OSError:
                    continue
                if prog:
                    prog.extra["reg"] = (hive, view, UNINSTALL + "\\" + sub)
                    found.append(prog)
    return found


def _program_from_key(key, scope) -> Program | None:
    name = _value(key, "DisplayName")
    if not name or not str(name).strip():
        return None
    if _value(key, "SystemComponent") == 1 or _value(key, "ParentKeyName"):
        return None
    if str(_value(key, "ReleaseType") or "").lower() in SKIP_RELEASE_TYPES:
        return None
    if re.match(r"^KB\d+", str(name)):
        return None
    size_kb = _value(key, "EstimatedSize")
    icon = str(_value(key, "DisplayIcon") or "").split(",")[0].strip().strip('"')
    return Program(
        name=str(name).strip(),
        publisher=str(_value(key, "Publisher") or "").strip(),
        version=str(_value(key, "DisplayVersion") or "").strip(),
        size=int(size_kb) * 1024 if isinstance(size_kb, int) else 0,
        installed=_parse_date(_value(key, "InstallDate"), key),
        kind="desktop",
        scope=scope,
        location=str(_value(key, "InstallLocation") or "").strip().strip('"'),
        icon=os.path.expandvars(icon),
        uninstall_cmd=str(_value(key, "UninstallString") or "").strip(),
        quiet_cmd=str(_value(key, "QuietUninstallString") or "").strip(),
    )


_STORE_SCRIPT = r"""
$start = @{}
Get-StartApps | ForEach-Object {
    $pfn = ($_.AppID -split '!')[0]
    if (-not $start.ContainsKey($pfn)) { $start[$pfn] = $_.Name }
}
@(Get-AppxPackage | Where-Object {
    -not $_.IsFramework -and -not $_.NonRemovable -and $_.SignatureKind -ne 'System'
} | ForEach-Object {
    $pubName = $null
    try {
        $m = [xml](Get-Content -LiteralPath (Join-Path $_.InstallLocation 'AppxManifest.xml') -Raw -ErrorAction Stop)
        $pubName = $m.Package.Properties.PublisherDisplayName
    } catch {}
    [pscustomobject]@{
        Name = $_.Name; Display = $start[$_.PackageFamilyName]; Full = $_.PackageFullName
        Publisher = $_.Publisher; PublisherName = $pubName; Version = $_.Version
        Location = $_.InstallLocation
    }
}) | ConvertTo-Json -Compress
"""


def _read_store() -> list[Program]:
    result = winapi.powershell(_STORE_SCRIPT)
    text = result.stdout.strip()
    if not text:
        return []
    data = json.loads(text)
    if isinstance(data, dict):
        data = [data]
    apps = []
    for item in data:
        publisher = (item.get("PublisherName") or "").strip()
        if not publisher or publisher.startswith("ms-resource:"):
            cn = re.search(r"CN=([^,]+)", item.get("Publisher") or "")
            publisher = cn.group(1).strip('"') if cn else ""
        if re.fullmatch(r"[0-9A-Fa-f-]{36}", publisher):  # só um código, sem nome legível
            publisher = ""
        location = item.get("Location") or ""
        installed = None
        if location and os.path.isdir(location):
            installed = date.fromtimestamp(os.path.getctime(location))
        apps.append(Program(
            name=item.get("Display") or item.get("Name") or "",
            publisher=publisher,
            version=item.get("Version") or "",
            installed=installed,
            kind="store",
            scope="user",
            location=location,
            package=item.get("Full") or "",
            ident=item.get("Name") or "",
        ))
    return apps


_CACHE: dict = {}
_CACHE_SECONDS = 180


def list_programs(include_store: bool = True, fresh: bool = False) -> list[Program]:
    """Programas instalados. Guarda o resultado por alguns minutos (várias abas usam a mesma lista);
    fresh=True lê de novo (botão Atualizar, depois de desinstalar)."""
    key = include_store
    hit = _CACHE.get(key)
    if not fresh and hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
        return list(hit[1])
    result = _list_programs(include_store)
    _CACHE[key] = (time.monotonic(), result)
    return list(result)


def _list_programs(include_store: bool = True) -> list[Program]:
    programs = _read_desktop()
    if include_store:
        try:
            programs += _read_store()
        except (OSError, ValueError, json.JSONDecodeError):
            pass  # a lista tradicional continua valendo mesmo sem os apps da Store
    unique = {}
    for p in programs:  # o mesmo programa pode aparecer em 32 e 64 bits
        unique.setdefault((p.name.lower(), p.version, p.kind), p)
    return sorted(unique.values(), key=lambda p: p.name.casefold())


def _too_broad(path: str) -> bool:
    """Evita somar pastas genéricas (ex.: 'C:\\Program Files') quando o registro está incompleto."""
    norm = os.path.normcase(os.path.normpath(path))
    broad = {os.path.normcase(os.path.normpath(os.environ.get(v, ""))) for v in (
        "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "SystemRoot", "LOCALAPPDATA",
        "APPDATA", "USERPROFILE", "SystemDrive")}
    return norm in broad or len(norm.rstrip("\\").split("\\")) < 2


def folder_size(path: str, cancelled=lambda: False) -> int:
    if not path or not os.path.isdir(path) or _too_broad(path):
        return 0
    total, stack = 0, [path]
    while stack:
        if cancelled():
            return 0
        try:
            with os.scandir(stack.pop()) as entries:
                for e in entries:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


# ---------------------------------------------------------------- desinstalação

INNO = re.compile(r"(?i)^unins\d{3}\.exe$")


def quick_command(p: Program) -> tuple[str, str] | None:
    """Desinstalação sem as perguntas do desinstalador, só quando o próprio programa oferece isso:
    QuietUninstallString, pacotes MSI (barra de progresso, sem perguntas) e instaladores Inno Setup."""
    if p.kind != "desktop":
        return None
    if p.quiet_cmd:
        exe, args = winapi.split_command(p.quiet_cmd)
        return exe, winapi.msi_to_uninstall(exe, args)
    if not p.uninstall_cmd:
        return None
    exe, args = winapi.split_command(p.uninstall_cmd)
    name = os.path.basename(exe).lower()
    if name in ("msiexec.exe", "msiexec") and re.search(r"(?i)/[IX]\s*\{", args):
        return exe, winapi.msi_to_uninstall(exe, args) + " /passive /norestart"
    if INNO.match(name):
        return exe, (args + " /SILENT /SUPPRESSMSGBOXES /NORESTART").strip()
    return None


def _command(p: Program, quick: bool) -> tuple[str, str]:
    if quick and (cmd := quick_command(p)):
        return cmd
    exe, args = winapi.split_command(p.uninstall_cmd)
    return exe, winapi.msi_to_uninstall(exe, args)


def uninstall_preview(p: Program, quick: bool = False) -> str:
    """Comando exato que será executado, para mostrar ao usuário antes de confirmar."""
    if p.kind == "store":
        return f"Remove-AppxPackage -Package {p.package}"
    exe, args = _command(p, quick)
    return f'"{exe}" {args}'.strip()


def uninstall(p: Program, quick: bool = False, cancelled=None) -> int | None:
    """Abre o desinstalador oficial e espera ele fechar. Levanta winapi.Cancelled se o UAC for recusado."""
    if p.kind == "store":
        safe = p.package.replace("'", "''")
        result = winapi.powershell(f"Remove-AppxPackage -Package '{safe}'", timeout=600)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Remove-AppxPackage falhou")
        return 0
    exe, args = _command(p, quick)
    return winapi.shell_run(exe, args, cancelled=cancelled)


def entry_exists(p: Program) -> bool:
    """O programa ainda aparece em Programas e Recursos? (leitura direta da chave: instantâneo)"""
    if p.kind == "store":
        safe = p.ident.replace("'", "''")
        out = winapi.powershell(f"@(Get-AppxPackage -Name '{safe}').Count", timeout=60).stdout.strip()
        return out not in ("", "0")
    if not p.reg_key:
        return still_installed(p)
    hive, view, path = p.reg_key
    try:
        winreg.CloseKey(winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view))
        return True
    except OSError:
        return False


# Muitos desinstaladores (Inno Setup, NSIS...) se copiam para a pasta temporária e fecham o original
# na hora: o trabalho de verdade continua nessa cópia. Estes nomes indicam que ainda há um rodando.
_HELPER_NAME = re.compile(r"(?i)unins|uninst|^_iu|^au_|^un_a|^un_\w\.|setup|remov")


def _uninstaller_running(since: float) -> bool:
    temp = os.path.normcase(os.environ.get("TEMP", "")) or None
    me = os.getpid()
    for proc in psutil.process_iter(["pid", "name", "create_time", "exe"]):
        info = proc.info
        if info["pid"] == me or (info["create_time"] or 0) < since - 2:
            continue
        name = info["name"] or ""
        if name.lower() == "msiexec.exe":
            continue  # o serviço do Windows Installer fica aberto minutos depois; o msiexec /x já foi esperado
        exe = os.path.normcase(info["exe"] or "")
        if _HELPER_NAME.search(name) or (temp and exe.startswith(temp)):
            return True
    return False


def wait_removed(p: Program, since: float, cancelled=lambda: False, timeout: float = 3600) -> bool | None:
    """Depois que o desinstalador fecha: espera as cópias temporárias dele terminarem.
    True = removido, False = continua instalado (cancelado/falhou), None = a pessoa parou de esperar."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cancelled():
            return None
        if not entry_exists(p):
            return True
        if not _uninstaller_running(since):
            for _ in range(3):  # alguns apagam a entrada logo depois de fechar
                time.sleep(1)
                if not entry_exists(p):
                    return True
            return False
        time.sleep(1)
    return False


def still_installed(p: Program) -> bool:
    return any(q.name == p.name and q.kind == p.kind
               for q in list_programs(include_store=p.kind == "store", fresh=True))
