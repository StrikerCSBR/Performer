"""Detecção e pedido de permissão de administrador (UAC)."""
import ctypes
import os
import subprocess
import sys


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def relaunch_as_admin() -> bool:
    """Abre uma nova instância elevada. Retorna True se o usuário aceitou o UAC."""
    if getattr(sys, "frozen", False):  # executável empacotado
        exe, args = sys.executable, sys.argv[1:]
    else:  # rodando pelo Python: python -m performer
        exe, args = sys.executable, ["-m", "performer", *sys.argv[1:]]
    project_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    rc = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", exe, subprocess.list2cmdline(args), project_dir, 1
    )
    return rc > 32
