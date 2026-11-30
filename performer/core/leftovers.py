"""Restos de programas desinstalados, como no Revo Uninstaller: pastas, atalhos e chaves de registro
que o desinstalador oficial deixou para trás.

Regras de segurança (nada aqui apaga sem a pessoa marcar e confirmar):
- só entra o que tem o nome do programa removido; nomes genéricos nunca contam;
- nada usado por outro programa ainda instalado (pasta, nome ou fabricante em comum) aparece;
- pastas do sistema e pastas raiz nunca aparecem; pastas com algo em execução ficam bloqueadas;
- pastas vão para a Lixeira e as chaves de registro são salvas em .reg antes de sair.
"""
import ctypes
import os
import re
import subprocess
import unicodedata
import winreg
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psutil

from performer.core import admin, winapi
from performer.core.programs import Program, folder_size

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
V64, V32 = winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY
BACKUPS = Path(os.environ.get("APPDATA", ".")) / "StrikerCSBR" / "Performer" / "backups"

# Nunca são resto de um programa específico, mesmo que o nome bata
NEVER = {
    "microsoft", "windows", "windowsapps", "common", "commonfiles", "programs", "program", "programfiles",
    "programdata", "update", "updates", "temp", "tmp", "cache", "caches", "data", "packages", "package", "users",
    "user", "system", "system32", "classes", "policies", "wow6432node", "clients", "registeredapplications",
    "odbc", "drivers", "driver", "fonts", "installer", "setup", "logs", "log", "default", "public", "desktop",
    "startmenu", "startup", "accessories", "administrativetools", "maintenance", "windowspowershell",
    "systemtools", "accessibility", "appdata", "local", "roaming", "locallow", "intel", "amd", "nvidia",
    "nvidiacorporation", "google", "adobe", "apple", "mozilla", "oracle", "java", "python", "steam",
    "steamapps", "msbuild", "referenceassemblies", "dotnet", "windowsdefender", "windowsmail",
    "windowsmediaplayer", "windowsnt", "windowsphotoviewer", "internetexplorer", "packagecache", "crashdumps",
    "d3dscache", "nvidiacorporation", "comms", "connecteddevicesplatform", "virtualstore", "inetpub",
}
# Palavras que, sozinhas, não identificam um programa (não servem para correspondência parcial)
WEAK = NEVER | {
    "app", "apps", "tools", "tool", "software", "service", "services", "client", "launcher", "studio",
    "online", "edition", "version", "plugin", "plugins", "components", "component", "runtime",
    "redistributable", "shared", "the", "and", "for", "inc", "corp", "corporation", "ltd", "llc", "gmbh",
    "games", "game", "technologies", "technology", "systems", "media", "center", "manager", "helper",
    "agent", "player", "viewer", "editor", "desktop", "pro", "free", "lite", "home", "suite", "studios",
}
_STRIP = re.compile(
    r"\((?:[^)]*)\)|\[(?:[^]]*)\]|\bv?\d+(?:[.,_]\d+)+\b|\b(?:x64|x86|64-?bit|32-?bit|amd64|win(?:32|64))\b",
    re.IGNORECASE)


def compact(text: str) -> str:
    """'Arduino IDE 2.3' e 'arduino-ide' viram 'arduinoide2 3'→ só letras e números, sem acento."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    plain = "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()
    return re.sub(r"[^a-z0-9]", "", plain)


def variants(name: str, publisher: str = "") -> set[str]:
    """Formas como o nome do programa costuma aparecer em pastas e chaves."""
    out = {compact(name)}
    clean = _STRIP.sub(" ", name)
    no_year = re.sub(r"\b(19|20)\d{2}\b", " ", clean)
    out |= {compact(clean), compact(no_year)}
    pub_word = compact((publisher or "").split()[0]) if publisher and publisher.split() else ""
    for v in (compact(clean), compact(no_year)):
        rest = v[len(pub_word):]
        if pub_word and len(pub_word) >= 3 and v.startswith(pub_word) and len(rest) >= 6 and rest not in WEAK:
            out.add(rest)  # 'Adobe Photoshop' → 'Photoshop' (nunca sobra só 'Print' ou 'IDE')
    return {v for v in out if len(v) >= 4 and v not in NEVER}


def publisher_key(publisher: str) -> str:
    words = re.sub(r"(?i)\b(inc|corp|corporation|ltd|llc|gmbh|co|s\.?a|ag|limited)\b\.?", " ", publisher or "")
    return compact(words)


@dataclass
class Leftover:
    owner: str          # nome do programa
    kind: str           # folder, shortcut ou registry
    path: str           # caminho no disco ou 'HKCU\Software\X'
    size: int = 0
    sure: bool = True   # já vem marcado
    needs_admin: bool = False
    in_use: bool = False
    hive: int = 0
    view: int = 0
    subkey: str = ""

    @property
    def blocked(self) -> bool:
        return self.in_use or (self.needs_admin and not admin.is_admin())


# ------------------------------------------------------------------ o que está em uso por outros

def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(os.path.expandvars(path))).rstrip("\\") if path else ""


def _env_dir(var: str, *parts) -> str:
    base = os.environ.get(var)
    return _norm(os.path.join(base, *parts)) if base else ""


def _system_roots() -> set[str]:
    roots = {_env_dir(v) for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432",
                                   "ProgramData", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "PUBLIC",
                                   "CommonProgramFiles", "CommonProgramFiles(x86)", "SystemDrive")}
    roots |= {_env_dir("LOCALAPPDATA", "Programs"), _env_dir("USERPROFILE", "AppData", "LocalLow"),
              _env_dir("USERPROFILE", "Desktop"), _env_dir("USERPROFILE", "Documents")}
    return {r for r in roots if r}


class _Others:
    """Tudo o que pertence aos programas que continuam instalados."""

    def __init__(self, remaining: list[Program], removed: list[Program]):
        roots = _system_roots()
        self.dirs = set()
        self.names = set()
        self.publishers = set()
        removed_names = {compact(p.name) for p in removed}
        for p in remaining:
            if compact(p.name) in removed_names:
                continue  # a mesma entrada (ainda listada por um instante) não protege a si mesma
            self.names |= variants(p.name, p.publisher)
            if p.publisher:
                self.publishers.add(publisher_key(p.publisher))
            paths = [p.location, p.icon]
            if p.uninstall_cmd:
                paths.append(winapi.split_command(p.uninstall_cmd)[0])
            for raw in paths:
                d = _norm(raw)
                if not d:
                    continue
                if os.path.splitext(d)[1]:  # arquivo → pasta dele
                    d = os.path.dirname(d)
                if d and d not in roots and len(d.split("\\")) >= 3:
                    self.dirs.add(d)
        self.publishers.discard("")

    def owns_path(self, path: str) -> bool:
        n = _norm(path)
        return any(d == n or d.startswith(n + "\\") or n.startswith(d + "\\") for d in self.dirs)

    def owns_name(self, key: str) -> bool:
        return key in self.names or key in self.publishers


def _running_dirs() -> list[str]:
    dirs = []
    for proc in psutil.process_iter(["exe"]):
        exe = proc.info.get("exe")
        if exe:
            dirs.append(_norm(os.path.dirname(exe)))
    return dirs


# ------------------------------------------------------------------ busca

def _folder_roots() -> list[tuple[str, bool]]:
    """(pasta, exige administrador)"""
    roots = [
        (os.environ.get("ProgramFiles"), True), (os.environ.get("ProgramFiles(x86)"), True),
        (os.environ.get("ProgramData"), True), (os.environ.get("APPDATA"), False),
        (os.environ.get("LOCALAPPDATA"), False),
        (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"), False),
        (os.path.join(os.environ.get("USERPROFILE", ""), "AppData", "LocalLow"), False),
    ]  # Documentos fica de fora de propósito: lá estão arquivos e projetos da pessoa
    seen, out = set(), []
    for path, needs in roots:
        if path and os.path.isdir(path) and _norm(path) not in seen:
            seen.add(_norm(path))
            out.append((path, needs))
    return out


def _shortcut_roots() -> list[tuple[str, bool]]:
    start = os.path.join("Microsoft", "Windows", "Start Menu", "Programs")
    roots = [(os.path.join(os.environ.get("APPDATA", ""), start), False),
             (os.path.join(os.environ.get("ProgramData", ""), start), True),
             (os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"), False),
             (os.path.join(os.environ.get("PUBLIC", ""), "Desktop"), True)]
    return [(p, n) for p, n in roots if os.path.isdir(p)]


def _match(key: str, names: set[str]) -> str | None:
    """'sure' = nome igual ao do programa; 'maybe' = começa igual (fica desmarcado)."""
    if not key or key in NEVER:
        return None
    if key in names:
        return "sure"
    if key.startswith(("microsoft", "windows")):
        return None  # 'Microsoft.NET', 'Microsoft Office'... são compartilhados: só nome exato vale
    for n in names:
        if len(key) >= 5 and key not in WEAK and (n.startswith(key) or key.startswith(n)):
            return "maybe"
    return None


def _is_dir(entry) -> bool:
    try:
        return entry.is_dir(follow_symlinks=False)
    except OSError:
        return False


def _children(path: str):
    try:
        with os.scandir(path) as it:
            return [e for e in it]
    except OSError:
        return []


def _scan_folders(p: Program, names: set[str], pub: str, others: _Others, found: dict):
    for root, needs in _folder_roots():
        for entry in _children(root):
            try:
                if not entry.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            key = compact(entry.name)
            hit = _match(key, names)
            if hit:
                _add_folder(p, entry.path, hit == "sure", needs, others, found)
            elif pub and len(pub) >= 3 and key == pub and pub not in NEVER:
                # Pasta do fabricante (ex.: 'Blackmagic Design\\DaVinci Resolve')
                inner = [e for e in _children(entry.path) if _is_dir(e)]
                hits = [e for e in inner if _match(compact(e.name), names)]
                for e in hits:
                    _add_folder(p, e.path, _match(compact(e.name), names) == "sure", needs, others, found)
                sure_hits = [e for e in hits if _match(compact(e.name), names) == "sure"]
                only_ours = sure_hits and len(_children(entry.path)) == len(sure_hits)
                if only_ours and not others.owns_name(pub):
                    _add_folder(p, entry.path, True, needs, others, found)
    if p.location:
        loc = _norm(p.location)
        if os.path.isdir(loc) and loc not in _system_roots() and len(loc.split("\\")) >= 3:
            _add_folder(p, p.location, True, _needs_admin(loc), others, found)


def _needs_admin(path: str) -> bool:
    """Pastas fora do perfil do usuário (Arquivos de Programas, ProgramData...) exigem administrador."""
    profile = _env_dir("USERPROFILE")
    n = _norm(path)
    return not (profile and n.startswith(profile + "\\"))


def _add_folder(p, path, sure, needs, others: _Others, found: dict, kind="folder"):
    n = _norm(path)
    if n in found or n in _system_roots() or others.owns_path(n):
        return
    if others.owns_name(compact(os.path.basename(n))) and kind == "folder":
        return
    windir = _env_dir("SystemRoot")
    if windir and (n == windir or n.startswith(windir + "\\")):
        return
    found[n] = Leftover(owner=p.name, kind=kind, path=path, sure=sure, needs_admin=needs)


def _scan_shortcuts(p: Program, names: set[str], others: _Others, found: dict):
    for root, needs in _shortcut_roots():
        for entry in _children(root):
            stem, ext = os.path.splitext(entry.name)
            key = compact(stem if ext.lower() in (".lnk", ".url") else entry.name)
            if key in NEVER or others.owns_name(key):
                continue
            if _is_dir(entry):
                if key in names:
                    _add_folder(p, entry.path, True, needs, others, found, kind="shortcut")
            elif ext.lower() in (".lnk", ".url") and key in names:
                n = _norm(entry.path)
                if n not in found:
                    found[n] = Leftover(owner=p.name, kind="shortcut", path=entry.path, needs_admin=needs)


_REG_ROOTS = ((HKCU, 0, "HKCU", "Software", False), (HKLM, V64, "HKLM", "SOFTWARE", True),
              (HKLM, V32, "HKLM", "SOFTWARE", True))


def _subkeys(hive, view, path) -> list[str]:
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as k:
            return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    except OSError:
        return []


def _values_count(hive, view, path) -> int:
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as k:
            return winreg.QueryInfoKey(k)[1]
    except OSError:
        return -1


def _reg_label(hive_name, view, path) -> str:
    if view == V32 and path.upper().startswith("SOFTWARE\\") and "WOW6432NODE" not in path.upper():
        path = "SOFTWARE\\WOW6432Node\\" + path[len("SOFTWARE\\"):]
    return f"{hive_name}\\{path}"


def _add_key(p, hive, view, hive_name, path, sure, needs, found):
    label = _reg_label(hive_name, view, path)
    if label.lower() in found:
        return
    found[label.lower()] = Leftover(owner=p.name, kind="registry", path=label, sure=sure, needs_admin=needs,
                                    hive=hive, view=view, subkey=path)


def _scan_registry(p: Program, names: set[str], pub: str, others: _Others, found: dict):
    for hive, view, hive_name, base, needs in _REG_ROOTS:
        for sub in _subkeys(hive, view, base):
            key = compact(sub)
            if key in NEVER or others.owns_name(key):
                continue
            hit = _match(key, names)
            if hit:
                _add_key(p, hive, view, hive_name, f"{base}\\{sub}", hit == "sure", needs, found)
            elif pub and len(pub) >= 3 and key == pub and pub not in NEVER:
                inner = _subkeys(hive, view, f"{base}\\{sub}")
                hits = []
                for child in inner:
                    ck = compact(child)
                    h = _match(ck, names)
                    if h and not others.owns_name(ck):
                        if h == "sure":
                            hits.append(child)
                        _add_key(p, hive, view, hive_name, f"{base}\\{sub}\\{child}", h == "sure", needs, found)
                if hits and len(hits) == len(inner) and _values_count(hive, view, f"{base}\\{sub}") == 0:
                    _add_key(p, hive, view, hive_name, f"{base}\\{sub}", True, needs, found)
    # Entrada órfã em Programas e Recursos (desinstalador sumiu ou não limpou a própria entrada)
    if p.reg_key:
        hive, view, path = p.reg_key
        if _values_count(hive, view, path) >= 0:
            _add_key(p, hive, view, "HKLM" if hive == HKLM else "HKCU", path, True, hive == HKLM, found)


def scan(removed: list[Program], remaining: list[Program], cancelled=lambda: False) -> list[Leftover]:
    """Procura restos dos programas removidos. Os da Store o Windows já limpa sozinho."""
    removed = [p for p in removed if p.kind == "desktop"]
    if not removed:
        return []
    others = _Others(remaining, removed)
    found: dict[str, Leftover] = {}
    for p in removed:
        if cancelled():
            return []
        names = variants(p.name, p.publisher)
        if not names:
            continue
        pub = publisher_key(p.publisher)
        _scan_folders(p, names, pub, others, found)
        _scan_shortcuts(p, names, others, found)
        _scan_registry(p, names, pub, others, found)
    items = list(found.values())
    # Uma pasta dentro de outra já listada sai junto com ela
    folders = sorted((_norm(i.path) for i in items if i.kind != "registry"), key=len)
    items = [i for i in items if i.kind == "registry"
             or not any(_norm(i.path).startswith(f + "\\") for f in folders if f != _norm(i.path))]
    running = _running_dirs()
    for i in items:
        if cancelled():
            return []
        if i.kind != "registry":
            n = _norm(i.path)
            i.in_use = any(d == n or d.startswith(n + "\\") for d in running)
            if os.path.isdir(i.path):
                i.size = folder_size(i.path, cancelled=cancelled)
            elif os.path.isfile(i.path):
                try:
                    i.size = os.path.getsize(i.path)
                except OSError:
                    pass
    order = {"folder": 0, "shortcut": 1, "registry": 2}
    return sorted(items, key=lambda i: (i.owner.casefold(), order[i.kind], i.path.casefold()))


# ------------------------------------------------------------------ remoção

class _SHFileOp(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]


def to_recycle_bin(path: str):
    """Manda para a Lixeira (dá para restaurar). Levanta OSError se não conseguir."""
    op = _SHFileOp()
    op.wFunc = 3  # FO_DELETE
    op.pFrom = os.path.abspath(path) + "\0"
    # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING (avisa se for grande demais
    # para a Lixeira, em vez de apagar de vez sem perguntar)
    op.fFlags = 0x40 | 0x10 | 0x04 | 0x400 | 0x4000
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code or op.fAnyOperationsAborted or os.path.exists(path):
        raise OSError(f"não foi possível mover para a Lixeira (código {code})")


def _export_key(item: Leftover, folder: Path, index: int):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{index:02d}-{re.sub(r'[^A-Za-z0-9_-]+', '_', item.path)[-80:]}.reg"
    flag = "/reg:32" if item.view == V32 else "/reg:64"
    hive_name = "HKLM" if item.hive == HKLM else "HKCU"
    result = subprocess.run(["reg.exe", "export", f"{hive_name}\\{item.subkey}", str(target), "/y", flag],
                            capture_output=True, creationflags=winapi.CREATE_NO_WINDOW)
    if result.returncode != 0 or not target.is_file():
        raise OSError("não foi possível salvar o backup do registro; nada foi apagado")


def _delete_key(item: Leftover):
    parent, _, leaf = item.subkey.rpartition("\\")
    if not parent or not leaf:
        raise OSError("chave inválida")
    advapi = ctypes.WinDLL("advapi32")
    advapi.RegDeleteTreeW.argtypes = [wintypes.HKEY, wintypes.LPCWSTR]
    advapi.RegDeleteTreeW.restype = wintypes.LONG
    with winreg.OpenKey(item.hive, parent, 0, winreg.KEY_ALL_ACCESS | item.view) as k:
        code = advapi.RegDeleteTreeW(wintypes.HKEY(int(k)), leaf)
    if code not in (0, 2):  # 2 = já não existe
        raise ctypes.WinError(code)


def remove(items: list[Leftover]) -> tuple[list[Leftover], list[tuple[Leftover, str]], Path | None]:
    """Remove os itens escolhidos. Devolve (removidos, falhas, pasta do backup do registro)."""
    done, failed = [], []
    backup = None
    regs = [i for i in items if i.kind == "registry"]
    if regs:
        backup = BACKUPS / datetime.now().strftime("restos-%Y%m%d-%H%M%S")
    for n, item in enumerate(items, 1):
        if item.blocked:
            failed.append((item, "bloqueado"))
            continue
        try:
            if item.kind == "registry":
                _export_key(item, backup, n)
                _delete_key(item)
            elif os.path.exists(item.path):
                to_recycle_bin(item.path)
            done.append(item)
        except OSError as exc:
            failed.append((item, str(exc)))
    return done, failed, backup
