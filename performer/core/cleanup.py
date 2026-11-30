"""Limpeza de arquivos temporários e caches.

Regras de segurança:
- Só apaga DENTRO das pastas de cada categoria; atalhos/junções (que podem apontar para outros
  lugares) nunca são seguidos nem apagados.
- Arquivos em uso são simplesmente pulados.
- Temporários só saem se tiverem mais de 24 h (instalações em andamento não são afetadas).
- Caches de navegador só são limpos com o navegador fechado, e só o cache (nunca senhas,
  histórico ou cookies).
"""
import ctypes
import glob
import os
import stat
import time
from ctypes import wintypes
from dataclasses import dataclass, field

import psutil

from performer.core import admin, winapi

ENV = os.environ.get
LOCAL = ENV("LOCALAPPDATA", "")
WIN = ENV("SystemRoot", r"C:\Windows")
PROGRAMDATA = ENV("ProgramData", r"C:\ProgramData")


@dataclass
class Category:
    id: str
    roots: callable                 # -> list[str] pastas (ou arquivos) a limpar
    min_age_h: float = 0            # só apaga arquivos mais velhos que isso
    needs_admin: bool = False
    default: bool = True
    blockers: tuple = ()            # processos que precisam estar fechados
    special: str = ""               # "recycle" ou "delivery"
    pattern: str = ""               # filtro de nome (glob) dentro das pastas


def _existing(paths):
    return [p for p in paths if p and os.path.exists(p)]


def _browser_caches():
    chromium = {
        "chrome": os.path.join(LOCAL, r"Google\Chrome\User Data"),
        "msedge": os.path.join(LOCAL, r"Microsoft\Edge\User Data"),
        "brave": os.path.join(LOCAL, r"BraveSoftware\Brave-Browser\User Data"),
    }
    out = []
    for base in chromium.values():
        for profile in glob.glob(os.path.join(base, "*")):
            for sub in ("Cache", "Code Cache", "GPUCache"):
                out.append(os.path.join(profile, sub))
    for opera in glob.glob(os.path.join(LOCAL, r"Opera Software\*")):
        out += [os.path.join(opera, s) for s in ("Cache", "Code Cache", "GPUCache")]
    for prof in glob.glob(os.path.join(LOCAL, r"Mozilla\Firefox\Profiles\*")):
        out.append(os.path.join(prof, "cache2"))
    return _existing(out)


CATEGORIES = [
    Category("temp_user", lambda: _existing([ENV("TEMP")]), min_age_h=24),
    Category("temp_windows", lambda: _existing([os.path.join(WIN, "Temp")]), min_age_h=24, needs_admin=True),
    Category("crash", lambda: _existing([os.path.join(LOCAL, "CrashDumps"), os.path.join(WIN, "Minidump"),
                                         os.path.join(WIN, "MEMORY.DMP"),
                                         os.path.join(LOCAL, r"Microsoft\Windows\WER"),
                                         os.path.join(PROGRAMDATA, r"Microsoft\Windows\WER\ReportArchive"),
                                         os.path.join(PROGRAMDATA, r"Microsoft\Windows\WER\ReportQueue")])),
    Category("wu", lambda: _existing([os.path.join(WIN, r"SoftwareDistribution\Download")]), min_age_h=24,
             needs_admin=True),
    Category("delivery", lambda: _existing([os.path.join(WIN, r"ServiceProfiles\NetworkService\AppData\Local"
                                                              r"\Microsoft\Windows\DeliveryOptimization\Cache")]),
             needs_admin=True, special="delivery"),
    Category("browsers", _browser_caches,
             blockers=("chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "firefox.exe")),
    Category("shaders", lambda: _existing([os.path.join(LOCAL, "D3DSCache"), os.path.join(LOCAL, r"NVIDIA\DXCache"),
                                           os.path.join(LOCAL, r"NVIDIA\GLCache"), os.path.join(LOCAL, r"AMD\DxCache"),
                                           os.path.join(LOCAL, r"AMD\GLCache")]), default=False),
    Category("thumbs", lambda: _existing([os.path.join(LOCAL, r"Microsoft\Windows\Explorer")]), default=False,
             pattern="thumbcache_*.db"),
    Category("recycle", lambda: [], default=False, special="recycle"),
]
BY_ID = {c.id: c for c in CATEGORIES}


# ------------------------------------------------------------------ percorrer com segurança

def _is_link(entry) -> bool:
    try:
        if entry.is_symlink():
            return True
        attrs = entry.stat(follow_symlinks=False).st_file_attributes
        return bool(attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT)  # junções e outros redirecionamentos
    except OSError:
        return True


def _walk_files(root: str, pattern: str = ""):
    """Gera (caminho, tamanho, mtime) de arquivos dentro de root, sem seguir links/junções."""
    if os.path.isfile(root):
        try:
            st = os.stat(root)
            yield root, st.st_size, st.st_mtime
        except OSError:
            pass
        return
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if _is_link(e):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not pattern:
                                stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            if pattern and not glob.fnmatch.fnmatch(e.name.lower(), pattern.lower()):
                                continue
                            st = e.stat(follow_symlinks=False)
                            yield e.path, st.st_size, st.st_mtime
                    except OSError:
                        continue
        except OSError:
            continue


# ------------------------------------------------------------------ lixeira

class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


def _recycle_size() -> tuple[int, int]:
    info = _SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return 0, 0
    return info.i64Size, info.i64NumItems


def _empty_recycle():
    # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)


# ------------------------------------------------------------------ análise e limpeza

@dataclass
class Scan:
    size: int = 0
    files: int = 0
    available: bool = True
    reason: str = ""                    # "admin", "running:<nomes>", "empty"
    roots: list = field(default_factory=list)


FRIENDLY = {"chrome.exe": "Chrome", "msedge.exe": "Edge", "opera.exe": "Opera GX", "brave.exe": "Brave",
            "firefox.exe": "Firefox"}


def _running(names) -> list[str]:
    wanted = {n.lower() for n in names}
    found = set()
    for p in psutil.process_iter(["name"]):
        n = (p.info.get("name") or "").lower()
        if n in wanted:
            found.add(FRIENDLY.get(n, n))
    return sorted(found)


def _age_limit(cat: Category, include_recent: bool) -> float | None:
    """Data mínima de idade dos arquivos, ou None para não filtrar."""
    if not cat.min_age_h or include_recent:
        return None
    return time.time() - cat.min_age_h * 3600


def scan(cat: Category, include_recent: bool = False) -> Scan:
    if cat.needs_admin and not admin.is_admin():
        return Scan(available=False, reason="admin")
    if cat.special == "recycle":
        size, items = _recycle_size()
        return Scan(size=size, files=items)
    roots = cat.roots()
    result = Scan(roots=roots)
    limit = _age_limit(cat, include_recent)
    for root in roots:
        for _, size, mtime in _walk_files(root, cat.pattern):
            if limit and mtime > limit:
                continue
            result.size += size
            result.files += 1
    if cat.blockers:
        running = _running(cat.blockers)
        if running:
            result.available = False
            result.reason = "running:" + ", ".join(running)
    return result


def scan_all(include_recent: bool = False) -> dict[str, Scan]:
    return {c.id: scan(c, include_recent) for c in CATEGORIES}


def clean(cat: Category, progress=lambda: None, include_recent: bool = False) -> tuple[int, int]:
    """Apaga o que a análise encontrou. Retorna (bytes liberados, arquivos pulados por estarem em uso)."""
    if cat.needs_admin and not admin.is_admin():
        return 0, 0
    if cat.special == "recycle":
        size, _ = _recycle_size()
        _empty_recycle()
        return size - _recycle_size()[0], 0
    if cat.blockers and _running(cat.blockers):
        return 0, 0
    if cat.special == "delivery":
        before = sum(s for _, s, _ in (x for r in cat.roots() for x in _walk_files(r)))
        winapi.powershell("Delete-DeliveryOptimizationCache -Force", timeout=300)
        after = sum(s for _, s, _ in (x for r in cat.roots() for x in _walk_files(r)))
        return max(0, before - after), 0
    freed = skipped = 0
    limit = _age_limit(cat, include_recent)
    for root in cat.roots():
        root_norm = os.path.normcase(os.path.abspath(root))
        for path, size, mtime in list(_walk_files(root, cat.pattern)):
            if limit and mtime > limit:
                continue
            # Garantia final: o arquivo precisa estar dentro da pasta da categoria
            if not os.path.normcase(os.path.abspath(path)).startswith(root_norm):
                continue
            try:
                os.chmod(path, stat.S_IWRITE)
                os.remove(path)
                freed += size
            except OSError:
                skipped += 1
            progress()
        if os.path.isdir(root) and not cat.pattern:
            _remove_empty_dirs(root)
    return freed, skipped


def _remove_empty_dirs(root: str):
    """Remove subpastas que ficaram vazias (nunca a própria pasta raiz)."""
    for folder, dirs, files in os.walk(root, topdown=False):
        if os.path.normcase(folder) == os.path.normcase(root):
            continue
        try:
            if os.path.islink(folder) or (os.stat(folder, follow_symlinks=False).st_file_attributes
                                          & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                continue
            os.rmdir(folder)  # só funciona se estiver vazia
        except OSError:
            pass
