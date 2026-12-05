"""Programas que iniciam com o Windows.

Ativar/desativar usa o mesmo mecanismo do Gerenciador de Tarefas (chaves StartupApproved e o
estado das tarefas de inicialização dos apps da Store): nada é apagado, tudo é reversível e
fica sincronizado com o Gerenciador de Tarefas.
"""
import os
import re
import struct
import time
import winreg
from dataclasses import dataclass

from performer.core import admin, winapi

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
STORE_TASKS = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData"

# Estado das tarefas de inicialização dos apps da Store
STORE_DISABLED_BY_USER, STORE_ENABLED = 1, 2


@dataclass
class StartupItem:
    name: str
    command: str
    source: str           # hkcu, hklm, hklm32, user_folder, common_folder, store
    enabled: bool
    needs_admin: bool
    exe: str = ""
    store_key: str = ""   # caminho da tarefa (apps da Store)
    store_state: int = -1
    display: str = ""     # nome amigável

    @property
    def label(self) -> str:
        return self.display or self.name

    @property
    def can_toggle(self) -> bool:
        if self.source == "store":
            return self.store_state in (STORE_DISABLED_BY_USER, STORE_ENABLED)
        return True


# ------------------------------------------------------------------ leitura

def _values(hive, path, view=0):
    out = {}
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as k:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = value
                i += 1
    except OSError:
        pass
    return out


def _approved(hive, sub) -> dict:
    return _values(hive, f"{APPROVED}\\{sub}")


def _is_enabled(approved: dict, name: str) -> bool:
    data = approved.get(name)
    if not isinstance(data, (bytes, bytearray)) or not data:
        return True  # sem registro = ativado
    return data[0] % 2 == 0  # 02/06 = ativado; 03/07 = desativado


def list_items(store_names: dict | None = None) -> list[StartupItem]:
    items = []
    sources = (
        (HKCU, RUN, 0, "hkcu", HKCU, "Run", False),
        (HKLM, RUN, winreg.KEY_WOW64_64KEY, "hklm", HKLM, "Run", True),
        (HKLM, RUN, winreg.KEY_WOW64_32KEY, "hklm32", HKLM, "Run32", True),
    )
    seen = set()
    for hive, path, view, source, ahive, asub, need in sources:
        approved = _approved(ahive, asub)
        for name, cmd in _values(hive, path, view).items():
            if not isinstance(cmd, str) or (source, name) in seen:
                continue
            seen.add((source, name))
            exe = winapi.split_command(cmd)[0]
            items.append(StartupItem(name=name, command=cmd, source=source, needs_admin=need,
                                     enabled=_is_enabled(approved, name), exe=os.path.expandvars(exe)))
    folders = (
        (os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
         "user_folder", HKCU, False),
        (os.path.join(os.environ.get("ProgramData", ""), r"Microsoft\Windows\Start Menu\Programs\StartUp"),
         "common_folder", HKLM, True),
    )
    for folder, source, ahive, need in folders:
        approved = _approved(ahive, "StartupFolder")
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for fname in entries:
            if fname.lower() == "desktop.ini":
                continue
            items.append(StartupItem(name=fname, command=os.path.join(folder, fname), source=source,
                                     needs_admin=need, enabled=_is_enabled(approved, fname),
                                     display=os.path.splitext(fname)[0]))
    items += _store_items(store_names or {})
    return sorted(items, key=lambda i: i.label.casefold())


def _store_items(store_names: dict) -> list[StartupItem]:
    out = []
    try:
        root = winreg.OpenKey(HKCU, STORE_TASKS)
    except OSError:
        return out
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            pfn = winreg.EnumKey(root, i)
            try:
                with winreg.OpenKey(root, pfn) as pk:
                    for j in range(winreg.QueryInfoKey(pk)[0]):
                        task = winreg.EnumKey(pk, j)
                        try:
                            with winreg.OpenKey(pk, task) as tk:
                                state = winreg.QueryValueEx(tk, "State")[0]
                        except OSError:
                            continue
                        package = pfn.split("_")[0]
                        display = store_names.get(package) or package.split(".")[-1]
                        out.append(StartupItem(
                            name=task, command=pfn, source="store", needs_admin=False,
                            enabled=state in (STORE_ENABLED, 4), store_key=f"{STORE_TASKS}\\{pfn}\\{task}",
                            store_state=state, display=display))
            except OSError:
                continue
    return out


# ------------------------------------------------------------------ ativar / desativar

def _approved_location(item: StartupItem):
    return {
        "hkcu": (HKCU, "Run"), "hklm": (HKLM, "Run"), "hklm32": (HKLM, "Run32"),
        "user_folder": (HKCU, "StartupFolder"), "common_folder": (HKLM, "StartupFolder"),
    }[item.source]


def set_enabled(item: StartupItem, enabled: bool):
    if item.needs_admin and not admin.is_admin():
        raise PermissionError("admin")
    if item.source == "store":
        if not item.can_toggle:
            raise PermissionError("store")
        with winreg.OpenKey(HKCU, item.store_key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "State", 0, winreg.REG_DWORD, STORE_ENABLED if enabled else STORE_DISABLED_BY_USER)
        item.store_state = STORE_ENABLED if enabled else STORE_DISABLED_BY_USER
        item.enabled = enabled
        return
    hive, sub = _approved_location(item)
    if enabled:
        data = bytes([2]) + bytes(11)
    else:
        filetime = int((time.time() + 11644473600) * 10_000_000)  # agora, no formato do Windows
        data = bytes([3, 0, 0, 0]) + struct.pack("<Q", filetime)
    with winreg.CreateKeyEx(hive, f"{APPROVED}\\{sub}", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, item.name, 0, winreg.REG_BINARY, data)
    item.enabled = enabled


# ------------------------------------------------------------------ recomendação

KEEP = re.compile(r"securityhealth|windows defender|\brtk\w*|realtek|nvidia|\bamd\b|\bintel\b|synaptics|"
                  r"\belan\b|audio|maono|logitech|razer|corsair|steelseries|mouse|keyboard|teclado|"
                  r"onedrive|dropbox|google ?drive|backup", re.I)
DISABLE = re.compile(r"steam|discord|epic|ea ?app|origin|ubisoft|battle\.?net|riot|spotify|opera|chrome|"
                     r"edge|brave|firefox|teams|skype|zoom|slack|whatsapp|telegram|vdownloader|"
                     r"update|updater|helper|assistant|xbox|gamingapp|claude|terminal|openvpn|anydesk|"
                     r"ccleaner|adobe|creative cloud|java|cortana|copilot", re.I)


def kept_key(item: StartupItem) -> str:
    return f"startup:{item.name}"


def effective_advice(item: StartupItem, ignored: dict | None = None) -> str:
    """Recomendação considerando a escolha da pessoa: "kept" = ela decidiu manter ativo."""
    adv = advice(item)
    if adv in ("disable", "optional") and ignored is not None and kept_key(item) in ignored:
        return "kept"
    return adv


def advice(item: StartupItem) -> str:
    """keep (manter ligado), disable (pode desativar) ou optional (desative se não precisa ao ligar o PC)."""
    # Só o nome e o executável (o caminho completo tem palavras como "ProgramData" que confundem)
    text = f"{item.name} {item.display} {os.path.basename(item.exe or item.command)}"
    if KEEP.search(text) and not re.search(r"steam|discord|opera|update", text, re.I):
        # Sincronização de nuvem e drivers de hardware/áudio: melhor deixar ligado
        return "keep"
    if DISABLE.search(text):
        return "disable"
    return "optional"
