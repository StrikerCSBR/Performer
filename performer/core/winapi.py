"""Chamadas de baixo nível ao Windows usadas em mais de um lugar."""
import ctypes
import os
import re
import subprocess
from ctypes import wintypes

CREATE_NO_WINDOW = 0x08000000
ERROR_CANCELLED = 1223  # usuário recusou o UAC


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
        ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE),
    ]


class Cancelled(Exception):
    """O usuário recusou a janela de permissão do Windows."""


def shell_run(file: str, params: str = "", verb: str = "open", wait: bool = True,
              cancelled=None) -> int | None:
    """Executa como se fosse aberto pelo Explorer: o Windows pede UAC sozinho quando o
    programa exige administrador. Com wait=True, espera terminar e devolve o código de saída.
    cancelled(): se devolver True, para de esperar (o programa continua rodando) e devolve None."""
    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x40  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb, info.lpFile, info.lpParameters, info.nShow = verb, file, params or None, 1
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.windll.kernel32
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_ShellExecuteInfo)]
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        err = ctypes.get_last_error()
        if err == ERROR_CANCELLED:
            raise Cancelled()
        raise ctypes.WinError(err)
    if not info.hProcess:
        return None
    try:
        if not wait:
            return None
        if cancelled is None:
            kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
        else:
            while kernel32.WaitForSingleObject(info.hProcess, 300) == 0x102:  # WAIT_TIMEOUT
                if cancelled():
                    return None
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
        return code.value
    finally:
        kernel32.CloseHandle(info.hProcess)


def split_command(cmd: str) -> tuple[str, str]:
    """Separa '"C:\\x\\a.exe" /S' ou 'C:\\Program Files\\x\\a.exe /S' em (executável, argumentos)."""
    cmd = os.path.expandvars(cmd.strip())
    if cmd.startswith('"'):
        end = cmd.find('"', 1)
        if end > 0:
            return cmd[1:end], cmd[end + 1:].strip()
    low = cmd.lower()
    for ext in (".exe", ".cmd", ".bat"):
        i = low.find(ext)
        if i != -1:
            return cmd[: i + len(ext)], cmd[i + len(ext):].strip()
    exe, _, args = cmd.partition(" ")
    return exe, args.strip()


def msi_to_uninstall(exe: str, args: str) -> str:
    """Alguns MSI registram 'MsiExec /I{GUID}' (modificar). Troca para /X (remover)."""
    if os.path.basename(exe).lower() == "msiexec.exe" or exe.lower() == "msiexec":
        return re.sub(r"(?i)/I(?=\s*\{)", "/X", args)
    return args


def powershell(script: str, timeout: int = 120) -> subprocess.CompletedProcess:
    prefix = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; "
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-Command", prefix + script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, creationflags=CREATE_NO_WINDOW,
    )
