"""FPS do jogo em primeiro plano, via PresentMon (Intel, MIT) — o mesmo método das ferramentas de medição.

O PresentMon lê os eventos de "quadro apresentado" que o próprio Windows registra (ETW): nada é injetado
no jogo (seguro com antitrapaças). Exige administrador. Cada linha do CSV é um quadro; o FPS é a
quantidade de quadros do processo em primeiro plano no último segundo.
"""
import collections
import ctypes
import subprocess
import threading
import time
from ctypes import wintypes

from performer.core import admin, sensors, winapi

SESSION = "PerformerFPS"


def presentmon() -> str | None:
    exe = sensors.runtime_dir() / "PresentMon.exe"
    return str(exe) if exe.is_file() else None


def available() -> bool:
    return presentmon() is not None


def state() -> str:
    """ok, need_admin ou missing (componente não incluído nesta versão)."""
    if not available():
        return "missing"
    return "ok" if admin.is_admin() else "need_admin"


def foreground_pid() -> int:
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


class FpsReader:
    """Mantém o PresentMon rodando e calcula o FPS por processo a partir da saída CSV."""

    def __init__(self):
        self.proc = None
        self._frames: dict[int, collections.deque] = {}
        self._names: dict[int, str] = {}
        self._lock = threading.Lock()

    def start(self) -> bool:
        if self.proc or state() != "ok":
            return False
        # --no_track_input: o Performer não precisa saber de teclado/mouse (mais leve e mais privado)
        args = [presentmon(), "--output_stdout", "--stop_existing_session", "--session_name", SESSION,
                "--no_console_stats", "--no_track_input"]
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                     creationflags=winapi.CREATE_NO_WINDOW)
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
        return True

    def _read(self, proc):
        cols = None
        for line in proc.stdout:
            parts = line.rstrip("\r\n").split(",")
            if cols is None:
                if "ProcessID" in parts:
                    cols = {name: i for i, name in enumerate(parts)}
                continue
            try:
                pid = int(parts[cols["ProcessID"]])
            except (ValueError, IndexError):
                continue
            now = time.monotonic()
            with self._lock:
                q = self._frames.setdefault(pid, collections.deque())
                q.append(now)
                if "Application" in cols and pid not in self._names:
                    self._names[pid] = parts[cols["Application"]]

    def fps(self, pid: int | None = None) -> tuple[float | None, str]:
        """(FPS do processo — por padrão o da janela em primeiro plano —, nome do programa)."""
        pid = pid or foreground_pid()
        now = time.monotonic()
        with self._lock:
            for q in self._frames.values():
                while q and now - q[0] > 1.0:
                    q.popleft()
            q = self._frames.get(pid)
            if not q:
                return None, ""
            return float(len(q)), self._names.get(pid, "")

    def stop(self):
        proc, self.proc = self.proc, None
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()
            # Encerra a sessão de rastreamento do Windows, caso tenha ficado aberta
            subprocess.run(["logman", "stop", SESSION, "-ets"], capture_output=True,
                           creationflags=winapi.CREATE_NO_WINDOW)
