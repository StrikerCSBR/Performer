"""Modos de desempenho: configuração, prévia, ativação e "Voltar ao normal".

Tudo o que é alterado fica registrado em active.json, para poder ser desfeito mesmo
depois de reiniciar o computador.
"""
import ctypes
import json
import threading
import os
import re
import subprocess
import winreg
from ctypes import wintypes
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import psutil

from performer.core import admin, tweaks, winapi

DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "StrikerCSBR" / "Performer"
CONFIG_FILE = DATA_DIR / "modes.json"
ACTIVE_FILE = DATA_DIR / "active.json"

MODE_IDS = ("gamer", "dev", "video")
ULTIMATE_TEMPLATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
PLAN_CHOICES = ("keep", "balanced", "high", "ultimate")

# Nunca fechar processos daqui, nem o próprio Performer
PROTECTED_DIRS = [os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows"))]
PROTECTED_NAMES = {"explorer.exe", "python.exe", "pythonw.exe", "performer.exe", "dwm.exe",
                   "csrss.exe", "winlogon.exe", "svchost.exe", "lsass.exe", "services.exe"}


@dataclass
class AppRef:
    """Um programa escolhido pelo usuário, reconhecido pela pasta de onde roda."""
    name: str
    folder: str = ""


@dataclass
class ModeConfig:
    apps: list[AppRef] = field(default_factory=list)   # programas do modo (priorizados quando abertos)
    close: list[AppRef] = field(default_factory=list)  # fechados ao ativar
    plan: str = "keep"
    mute_notifications: bool = True
    boost_apps: bool = True
    pause_indexing: bool = False
    reduce_effects: bool = False   # sem animações e sem transparência
    game_mode: bool = False        # Modo de Jogo do Windows ligado
    no_game_dvr: bool = False      # sem gravação em segundo plano do Xbox
    # Aparência. Vazio nos modos originais = texto traduzido automaticamente (pt/en)
    name: str = ""
    icon: str = ""
    desc: str = ""


DEFAULTS = {
    "gamer": dict(plan="ultimate", mute_notifications=True, boost_apps=True, icon="🎮"),
    "dev": dict(plan="keep", mute_notifications=True, boost_apps=True, icon="💻"),
    "video": dict(plan="high", mute_notifications=True, boost_apps=True, icon="🎬"),
}
ICON_CHOICES = ("🎮", "💻", "🎬", "🎨", "🎵", "📚", "🖥️", "🚀", "🧠", "📷", "🛠️", "⭐")


def new_mode_id(existing) -> str:
    n = 1
    while f"custom{n}" in existing:
        n += 1
    return f"custom{n}"


# ------------------------------------------------------------------ arquivos

def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_json(path: Path, data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _parse_mode(mid: str, data: dict) -> ModeConfig:
    def refs(items):
        # Versões antigas guardavam atalhos sem pasta; esses são descartados
        return [AppRef(name=a.get("name", ""), folder=a.get("folder", "")) for a in items if a.get("folder")]

    default_icon = DEFAULTS.get(mid, {}).get("icon", "⭐")
    return ModeConfig(
        apps=refs(data.get("apps", [])),
        close=refs(data.get("close", [])),
        plan=data.get("plan", "keep") if data.get("plan") in PLAN_CHOICES else "keep",
        mute_notifications=bool(data.get("mute_notifications", True)),
        boost_apps=bool(data.get("boost_apps", data.get("boost_foreground", True))),
        pause_indexing=bool(data.get("pause_indexing", False)),
        reduce_effects=bool(data.get("reduce_effects", False)),
        game_mode=bool(data.get("game_mode", False)),
        no_game_dvr=bool(data.get("no_game_dvr", False)),
        name=str(data.get("name") or ""),
        icon=str(data.get("icon") or default_icon),
        desc=str(data.get("desc") or ""),
    )


def load_configs() -> dict[str, ModeConfig]:
    """Modos criados pelo usuário, na ordem em que aparecem.

    De fábrica não há nenhum: só o modo Normal (o Windows sem alterações), que não é
    configurável e por isso não fica salvo aqui. Aceita o formato antigo (3 modos fixos)."""
    raw = _read_json(CONFIG_FILE)
    if not raw:
        return {}
    if "modes" in raw:  # formato atual: {"order": [...], "modes": {...}}
        modes = raw.get("modes") or {}
        order = [m for m in raw.get("order", []) if m in modes] + [m for m in modes if m not in raw.get("order", [])]
        return {mid: _parse_mode(mid, modes[mid]) for mid in order}
    return {mid: _parse_mode(mid, raw[mid]) for mid in MODE_IDS if raw.get(mid)}  # formato antigo


def save_configs(configs: dict[str, ModeConfig]):
    _write_json(CONFIG_FILE, {"order": list(configs), "modes": {mid: asdict(cfg) for mid, cfg in configs.items()}})


def active_state() -> dict | None:
    return _read_json(ACTIVE_FILE)


# ------------------------------------------------------------------ catálogo de programas

def catalog(programs) -> list[AppRef]:
    """Programas instalados que podem fazer parte de um modo: com pasta conhecida e que não são
    componentes do Windows, drivers ou bibliotecas (esses ficam como 'Manter')."""
    seen, apps = set(), []
    for p in programs:
        if p.advice.level == "keep":
            continue
        folder = program_folder(p)
        key = os.path.normcase(folder)
        if not folder or key in seen:
            continue
        seen.add(key)
        apps.append(AppRef(name=p.name, folder=folder))
    return sorted(apps, key=lambda a: a.name.casefold())


def program_folder(p) -> str:
    """Pasta de onde os processos do programa rodam (para poder fechá-los)."""
    candidates = [p.location]
    if p.icon:
        candidates.append(os.path.dirname(p.icon))
    if p.uninstall_cmd and "msiexec" not in p.uninstall_cmd.lower():
        candidates.append(os.path.dirname(winapi.split_command(p.uninstall_cmd)[0]))
    for c in candidates:
        c = (c or "").strip().strip('"')
        if not c or not os.path.isdir(c):
            continue
        norm = os.path.normcase(os.path.normpath(c))
        if any(norm.startswith(d) for d in PROTECTED_DIRS):
            continue
        if len(norm.rstrip("\\").split("\\")) < 3:  # muito genérica (ex.: C:\Program Files)
            continue
        folder = os.path.normpath(c)
        # Subpasta de versão (ex.: ...\Microsoft OneDrive\26.212.1029.0006): o programa roda da pasta acima
        if re.fullmatch(r"\d+(\.\d+)+", os.path.basename(folder)):
            folder = os.path.dirname(folder)
        return folder
    return ""


# ------------------------------------------------------------------ processos

def _processes_in(folder: str) -> list[psutil.Process]:
    folder = os.path.normcase(os.path.normpath(folder)) + os.sep
    if any(folder.startswith(d + os.sep) or folder == d + os.sep for d in PROTECTED_DIRS):
        return []  # nunca mexe em processos do Windows, mesmo que uma pasta do sistema chegue aqui
    found = []
    for proc in psutil.process_iter(["exe", "name", "pid"]):
        exe = proc.info.get("exe")
        if not exe or proc.info["pid"] == os.getpid():
            continue
        if (proc.info.get("name") or "").lower() in PROTECTED_NAMES:
            continue
        if os.path.normcase(exe).startswith(folder):
            found.append(proc)
    return found


def running_in(folder: str) -> int:
    return len(_processes_in(folder)) if folder else 0


def _windows_of(pids: set[int]) -> list[int]:
    user32 = ctypes.windll.user32
    handles = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                handles.append(hwnd)
        return True

    user32.EnumWindows(callback, 0)
    return handles


def close_programs(folders: list[str], wait: float = 8.0) -> tuple[list[str], list[str]]:
    """Pede para fechar (como clicar no X). Processos de fundo restantes são encerrados.
    Janelas que continuam abertas (ex.: pedindo para salvar) NÃO são forçadas.
    Retorna (executáveis para reabrir depois, nomes que não fecharam)."""
    procs = [p for f in folders for p in _processes_in(f)]
    if not procs:
        return [], []
    pids = {p.pid for p in procs}
    # Programas "raiz" (não iniciados por outro processo do mesmo grupo) para reabrir depois
    reopen = []
    for p in procs:
        try:
            if p.ppid() not in pids and p.exe() not in reopen:
                reopen.append(p.exe())
        except psutil.Error:
            pass
    for hwnd in _windows_of(pids):
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    psutil.wait_procs(procs, timeout=wait)
    still = [p for p in procs if p.is_running()]
    with_window = set()
    for hwnd in _windows_of({p.pid for p in still}):
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        with_window.add(pid.value)
    background = [p for p in still if p.pid not in with_window]
    for p in background:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(background, timeout=5)
    not_closed = []
    for p in still:
        if p.pid in with_window and p.is_running():
            try:
                not_closed.append(p.name())
            except psutil.Error:
                pass
    return reopen, sorted(set(not_closed))


# ------------------------------------------------------------------ plano de energia

def power_plans() -> dict[str, str]:
    out = subprocess.run(["powercfg", "/list"], capture_output=True, text=True,
                         encoding="mbcs", errors="replace", creationflags=winapi.CREATE_NO_WINDOW).stdout
    return {m.group(1).lower(): m.group(2) for m in re.finditer(r"([0-9a-f-]{36})\s+\((.+?)\)", out, re.I)}


def active_plan() -> str:
    out = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True,
                         encoding="mbcs", errors="replace", creationflags=winapi.CREATE_NO_WINDOW).stdout
    m = re.search(r"([0-9a-f-]{36})", out, re.I)
    return m.group(1).lower() if m else ""


def _ultimate_guid(create: bool) -> str:
    for guid, name in power_plans().items():
        if guid == ULTIMATE_TEMPLATE or re.search(r"ultimate|m[aá]ximo", name, re.I):
            return guid
    if not create:
        return ""
    out = subprocess.run(["powercfg", "-duplicatescheme", ULTIMATE_TEMPLATE], capture_output=True, text=True,
                         encoding="mbcs", errors="replace", creationflags=winapi.CREATE_NO_WINDOW).stdout
    m = re.search(r"([0-9a-f-]{36})", out, re.I)
    return m.group(1).lower() if m else ""


def plan_guid(choice: str, create: bool = False) -> str:
    return {"balanced": BALANCED, "high": HIGH_PERF, "keep": ""}.get(choice) or (
        _ultimate_guid(create) if choice == "ultimate" else "")


def set_plan(guid: str):
    subprocess.run(["powercfg", "/setactive", guid], check=True, creationflags=winapi.CREATE_NO_WINDOW)


# ------------------------------------------------------------------ notificações

_NOTIF_KEY = r"Software\Microsoft\Windows\CurrentVersion\PushNotifications"


def notifications_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _NOTIF_KEY) as k:
            return winreg.QueryValueEx(k, "ToastEnabled")[0] != 0
    except OSError:
        return True


def set_notifications(enabled: bool):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _NOTIF_KEY) as k:
        winreg.SetValueEx(k, "ToastEnabled", 0, winreg.REG_DWORD, 1 if enabled else 0)
    # Avisa o Windows que a configuração mudou
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Policy", 0x0002, 1000, None)


# ------------------------------------------------------------------ indexação (requer administrador)

def _service(action: str, name: str = "WSearch"):
    # Só o Stop-Service aceita -Force; o Start-Service não tem esse parâmetro (falhava ao voltar ao normal)
    if action == "stop":
        cmd = f"Stop-Service -Name {name} -Force -ErrorAction Stop"
    else:
        cmd = f"Start-Service -Name {name} -ErrorAction Stop"
    if admin.is_admin():
        r = winapi.powershell(cmd)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip())
    else:
        code = winapi.shell_run("powershell.exe", f'-NoProfile -WindowStyle Hidden -Command "{cmd}"', verb="runas")
        if code:
            raise RuntimeError(f"código {code}")


def indexing_running() -> bool:
    try:
        return psutil.win_service_get("WSearch").status() == "running"
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ prévia, ativar, voltar

@dataclass
class Step:
    key: str                 # identificador do texto (traduzido na interface)
    args: dict = field(default_factory=dict)
    needs_admin: bool = False


def preview(mode: str, cfg: ModeConfig) -> list[Step]:
    steps = []
    if cfg.plan != "keep":
        plans = power_plans()
        current = active_plan()
        target = plan_guid(cfg.plan)
        if target != current:
            steps.append(Step("plan", {"from": plans.get(current, "?"), "to": cfg.plan}))
    running = [(a.name, running_in(a.folder)) for a in cfg.close if a.folder]
    open_now = [n for n, c in running if c]
    if open_now:
        steps.append(Step("close", {"names": open_now}))
    if cfg.mute_notifications and notifications_enabled():
        steps.append(Step("mute"))
    if cfg.boost_apps and cfg.apps:
        steps.append(Step("boost", {"names": [a.name for a in cfg.apps]}))
    if cfg.pause_indexing and indexing_running():
        steps.append(Step("index", needs_admin=not admin.is_admin()))
    for key in wanted_tweaks(cfg):
        steps.append(Step(f"tweak_{key}"))
    return steps


def wanted_tweaks(cfg: ModeConfig) -> dict[str, bool]:
    """Ajustes do Windows que este modo quer mudar (só os que ainda não estão como o modo pede)."""
    want = {}
    if cfg.reduce_effects:
        want["animations"] = False
        want["transparency"] = False
    if cfg.game_mode:
        want["game_mode"] = True
    if cfg.no_game_dvr:
        want["game_dvr"] = False
    out = {}
    for key, value in want.items():
        try:
            if tweaks.TWEAKS[key][0]() != value:
                out[key] = value
        except OSError:
            continue
    return out


def activate(mode: str, cfg: ModeConfig) -> dict:
    """Aplica o modo. Se outro modo estiver ativo, o estado original dele é preservado."""
    previous = active_state()
    state = {
        "mode": mode,
        "since": datetime.now().isoformat(timespec="minutes"),
        # Guarda sempre o estado de ANTES do primeiro modo, para "Voltar ao normal" ser fiel
        "plan_before": previous.get("plan_before") if previous else None,
        "notifications_before": previous.get("notifications_before") if previous else None,
        "indexing_stopped": previous.get("indexing_stopped", False) if previous else False,
        "closed": previous.get("closed", []) if previous else [],
        "boost": bool(cfg.boost_apps and cfg.apps),
        "tweaks_before": dict(previous.get("tweaks_before", {})) if previous else {},
        "problems": [],
        "not_closed": [],
    }
    _write_json(ACTIVE_FILE, state)

    if cfg.plan != "keep":
        try:
            target = plan_guid(cfg.plan, create=True)
            current = active_plan()
            if target and target != current:
                if state["plan_before"] is None:
                    state["plan_before"] = current
                set_plan(target)
        except Exception as exc:  # noqa: BLE001
            state["problems"].append(f"plan: {exc}")
    _write_json(ACTIVE_FILE, state)

    if cfg.close:
        reopen, not_closed = close_programs([a.folder for a in cfg.close if a.folder])
        state["closed"] += [e for e in reopen if e not in state["closed"]]
        state["not_closed"] = not_closed
        _write_json(ACTIVE_FILE, state)

    if cfg.mute_notifications and notifications_enabled():
        if state["notifications_before"] is None:
            state["notifications_before"] = True
        set_notifications(False)
        _write_json(ACTIVE_FILE, state)

    for key, value in wanted_tweaks(cfg).items():
        get, set_ = tweaks.TWEAKS[key]
        try:
            state["tweaks_before"].setdefault(key, get())  # guarda o estado de antes do primeiro modo
            set_(value)
        except OSError as exc:
            state["problems"].append(f"{key}: {exc}")
    _write_json(ACTIVE_FILE, state)

    if cfg.pause_indexing and indexing_running():
        try:
            _service("stop")
            state["indexing_stopped"] = True
        except winapi.Cancelled:
            state["problems"].append("index: uac")
        except Exception as exc:  # noqa: BLE001
            state["problems"].append(f"index: {exc}")
        _write_json(ACTIVE_FILE, state)
    return state


def restore(reopen_closed: bool = True) -> list[str]:
    """Desfaz tudo o que os modos alteraram. Retorna a lista de problemas (vazia = tudo certo)."""
    state = active_state()
    if not state:
        return []
    problems = []
    if state.get("plan_before"):
        try:
            set_plan(state["plan_before"])
        except Exception as exc:  # noqa: BLE001
            problems.append(f"plan: {exc}")
    if state.get("notifications_before"):
        try:
            set_notifications(True)
        except OSError as exc:
            problems.append(f"notifications: {exc}")
    for key, original in (state.get("tweaks_before") or {}).items():
        try:
            tweaks.TWEAKS[key][1](bool(original))
        except (OSError, KeyError) as exc:
            problems.append(f"{key}: {exc}")
    if state.get("indexing_stopped"):
        try:
            _service("start")
        except winapi.Cancelled:
            problems.append("index: uac")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"index: {exc}")
    if reopen_closed:
        for exe in state.get("closed", []):
            if os.path.isfile(exe):
                try:
                    subprocess.Popen([exe], cwd=os.path.dirname(exe), creationflags=0x00000008)  # DETACHED
                except OSError as exc:
                    problems.append(f"reopen {os.path.basename(exe)}: {exc}")
    if not problems or all(p.startswith("reopen") for p in problems):
        ACTIVE_FILE.unlink(missing_ok=True)
    return problems


# ------------------------------------------------------------------ prioridade dos programas do modo

class AppBooster:
    """Enquanto um modo está ativo (e o Performer aberto), prioriza só os programas do modo:
    - aberto (rodando)            -> prioridade "acima do normal"
    - em uso (janela em primeiro plano) -> prioridade "alta"
    Programas fora da lista não são tocados. Ao parar, tudo volta à prioridade original."""

    ABOVE = psutil.ABOVE_NORMAL_PRIORITY_CLASS
    HIGH = psutil.HIGH_PRIORITY_CLASS

    def __init__(self):
        self._lock = threading.Lock()          # a passada roda em segundo plano; parar/trocar espera ela
        self.folders: list[str] = []
        self.known: dict[int, bool] = {}       # pid -> pertence ao modo?
        self.original: dict[int, int] = {}     # pid -> prioridade antes de mexermos
        self.focused: int | None = None

    def set_apps(self, folders: list[str]):
        self.stop()
        with self._lock:
            self._set_apps(folders)

    def _set_apps(self, folders: list[str]):
        self.folders = [os.path.normcase(os.path.normpath(f)) + os.sep for f in folders if f]
        self.folders = [f for f in self.folders if not any(f.startswith(d + os.sep) for d in PROTECTED_DIRS)]

    def _belongs(self, pid: int) -> bool:
        if pid not in self.known:
            try:
                exe = os.path.normcase(psutil.Process(pid).exe() or "")
                self.known[pid] = bool(exe) and any(exe.startswith(f) for f in self.folders)
            except psutil.Error:
                self.known[pid] = False  # processos protegidos/de outro usuário: ignorados
        return self.known[pid]

    def _set(self, pid: int, level: int):
        try:
            proc = psutil.Process(pid)
            if pid not in self.original:
                current = proc.nice()
                if current not in (psutil.NORMAL_PRIORITY_CLASS, self.ABOVE, self.HIGH):
                    self.known[pid] = False  # prioridade definida por outro (ex.: baixa de propósito)
                    return
                self.original[pid] = current
            if proc.nice() != level:
                proc.nice(level)
        except psutil.Error:
            self.original.pop(pid, None)

    def tick(self):
        with self._lock:
            self._tick()

    def _tick(self):
        if not self.folders:
            return
        pids = set(psutil.pids())
        for gone in [p for p in self.known if p not in pids]:
            self.known.pop(gone, None)
            self.original.pop(gone, None)
        for pid in pids:
            if pid != os.getpid() and self._belongs(pid) and pid not in self.original:
                self._set(pid, self.ABOVE)
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        fg = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(fg))
        fg = fg.value if fg.value in self.original else None
        if fg != self.focused:
            if self.focused in self.original:
                self._set(self.focused, self.ABOVE)
            if fg:
                self._set(fg, self.HIGH)
            self.focused = fg

    def stop(self):
        with self._lock:
            self._stop()

    def _stop(self):
        for pid, level in list(self.original.items()):
            try:
                psutil.Process(pid).nice(level)
            except psutil.Error:
                pass
        self.original.clear()
        self.known.clear()
        self.focused = None
