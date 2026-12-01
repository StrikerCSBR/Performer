"""Saúde dos discos (como o CrystalDiskInfo) e teste de superfície somente leitura (como o HDDScan).

SMART: lido pelo PerformerSensors.exe --disks (DiskInfoToolkit). Exige administrador.
Teste de superfície: só LÊ o disco, bloco a bloco, medindo o tempo de cada leitura. Nunca grava nada.
"""
import ctypes
import json
import os
import re
import subprocess
import time
from ctypes import wintypes
from dataclasses import dataclass, field

from performer.core import admin, sensors, winapi

# Atributos SMART que o CrystalDiskInfo usa para "Atenção" (setores problemáticos)
WATCH = {0x05: "realloc", 0xC5: "pending", 0xC6: "uncorrectable"}


@dataclass
class Disk:
    n: int
    model: str
    fw: str = ""
    nvme: bool = False
    ssd: bool = False
    bus: str = ""
    size: int = 0
    removable: bool = False
    link: str = ""  # velocidade da conexão SATA (Sata150/300/600)
    temp: float | None = None
    temp_warn: float | None = None
    life: int | None = None
    reads_gb: int | None = None
    writes_gb: int | None = None
    poh: int = 0
    cycles: int = 0
    attrs: list = field(default_factory=list)
    status: str = "unknown"  # good, caution, bad, unknown
    notes: list = field(default_factory=list)  # (nível, chave i18n, valores)

    @property
    def kind(self) -> str:
        return "nvme" if self.nvme else ("ssd" if self.ssd else "hdd")

    def attr(self, name: str = "", aid: int | None = None):
        for a in self.attrs:
            if (aid is not None and a["id"] == aid and not self.nvme) or (name and a["name"] == name):
                return a
        return None


def _low32(raw) -> int:
    return int(raw or 0) & 0xFFFFFFFF


def evaluate(d: Disk) -> Disk:
    """Classifica como o CrystalDiskInfo: Ruim, Atenção ou Bom, e explica o motivo em português."""
    status = "good"
    notes = []
    if not d.attrs:
        d.status = "unknown"
        return d
    if d.nvme:
        crit = d.attr("Critical Warning")
        spare, spare_thr = d.attr("Available Spare"), d.attr("Available Spare Threshold")
        media = d.attr("Media and Data Integrity Errors")
        unsafe = d.attr("Unsafe Shutdowns")
        if crit and crit["raw"]:
            status = "bad"
            notes.append(("bad", "disk.note.nvme_critical", {}))
        if spare and spare_thr and spare["raw"] < spare_thr["raw"]:
            status = "bad"
            notes.append(("bad", "disk.note.spare", {"v": spare["raw"]}))
        if media and media["raw"]:
            status = "caution" if status == "good" else status
            notes.append(("warn", "disk.note.media", {"v": media["raw"]}))
        if unsafe and unsafe["raw"] >= 50:
            notes.append(("info", "disk.note.unsafe", {"v": unsafe["raw"]}))
    else:
        for a in d.attrs:
            if a["thr"] and a["cur"] and a["cur"] <= a["thr"]:
                status = "bad"
                notes.append(("bad", "disk.note.threshold", {"name": a["name"], "id": f"{a['id']:02X}"}))
        for aid, key in WATCH.items():
            a = d.attr(aid=aid)
            if a and _low32(a["raw"]) > 0:
                status = "caution" if status == "good" else status
                notes.append(("warn", f"disk.note.{key}", {"v": _low32(a["raw"])}))
        crc = d.attr(aid=0xC7)
        if crc and _low32(crc["raw"]) > 0:
            notes.append(("info", "disk.note.crc", {"v": _low32(crc["raw"])}))
    if d.life is not None and d.ssd:
        if d.life <= 10:
            status = "caution" if status == "good" else status
            notes.append(("warn", "disk.note.life", {"v": d.life}))
    if d.temp is not None:
        limit = d.temp_warn or (70 if d.ssd else 50)
        if d.temp >= limit:
            notes.append(("warn", "disk.note.hot", {"v": round(d.temp), "limit": round(limit)}))
    d.status = status
    d.notes = notes
    return d


def _clean(text) -> str:
    """Nomes vindos do firmware às vezes trazem caracteres nulos ou de controle no fim."""
    return re.sub(r"[\x00-\x1f\x7f\ufffd]", "", str(text or "")).strip()


def read_disks() -> list[Disk]:
    """Lista os discos com SMART. Sem administrador o Windows não entrega esses dados: devolve []."""
    if not sensors.available() or not admin.is_admin():
        return []
    out = subprocess.run([str(sensors.helper()), "--disks"], cwd=str(sensors.runtime_dir()), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=90,
                         creationflags=winapi.CREATE_NO_WINDOW).stdout.strip()
    line = next((x for x in out.splitlines() if x.startswith("[")), "[]")
    disks = []
    for item in json.loads(line, strict=False):
        d = Disk(n=int(item.get("n", -1)), model=_clean(item.get("model")))
        for k in ("fw", "nvme", "ssd", "bus", "size", "removable", "link", "temp", "temp_warn", "life", "reads_gb",
                  "writes_gb", "poh", "cycles", "attrs"):
            if item.get(k) is not None:
                setattr(d, k, item[k])
        disks.append(evaluate(d))
    return sorted(disks, key=lambda d: d.n)


# ------------------------------------------------------------------ teste de superfície (somente leitura)

BLOCK = 256 * 1024
# Faixas de tempo por bloco, como no HDDScan/Victoria (ms). A última faixa é "erro de leitura".
BANDS = (5, 20, 50, 150, 500)
CELLS = 1200

GENERIC_READ = 0x80000000
FILE_SHARE_READ, FILE_SHARE_WRITE = 0x1, 0x2
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000  # lê do disco de verdade, sem o cache do Windows
INVALID_HANDLE = wintypes.HANDLE(-1).value


class _Overlapped(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p), ("Offset", wintypes.DWORD),
                ("OffsetHigh", wintypes.DWORD), ("hEvent", wintypes.HANDLE)]


def band_of(ms: float | None) -> int:
    """0..5 = faixas de tempo; 6 = erro."""
    if ms is None:
        return len(BANDS) + 1
    for i, limit in enumerate(BANDS):
        if ms < limit:
            return i
    return len(BANDS)


class _Reader:
    """Abre \\\\.\\PhysicalDriveN SÓ PARA LEITURA."""

    def __init__(self, n: int, path: str | None = None):
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                                 ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(_Overlapped)]
        k32.VirtualAlloc.restype = ctypes.c_void_p
        k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
        k32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
        self.k32 = k32
        self.h = k32.CreateFileW(path or rf"\\.\PhysicalDrive{int(n)}", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                 None, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING, None)
        if self.h in (None, INVALID_HANDLE):
            raise ctypes.WinError(ctypes.get_last_error())
        self.buf = k32.VirtualAlloc(None, BLOCK, 0x1000 | 0x2000, 0x04)  # alinhado à página (exigido)

    def read_ms(self, offset: int, length: int = BLOCK) -> float | None:
        """Tempo da leitura em ms, ou None se o setor não pôde ser lido."""
        ov = _Overlapped(Offset=offset & 0xFFFFFFFF, OffsetHigh=offset >> 32)
        got = wintypes.DWORD()
        t = time.perf_counter()
        ok = self.k32.ReadFile(self.h, self.buf, length, ctypes.byref(got), ctypes.byref(ov))
        ms = (time.perf_counter() - t) * 1000
        return ms if ok and got.value == length else None

    def close(self):
        self.k32.VirtualFree(self.buf, 0, 0x8000)
        self.k32.CloseHandle(self.h)


def surface_scan(n: int, size: int, full: bool, progress, cancelled=lambda: False, path: str | None = None) -> dict:
    """progress(cells, counts, done_fraction, mb_s): cells = faixa mais lenta de cada pedaço do disco.
    Rápido: ~CELLS amostras espalhadas pelo disco. Completo: lê o disco inteiro."""
    usable = (size // 4096) * 4096 - BLOCK
    if usable <= 0:
        raise ValueError("disco sem tamanho")
    cells = [-1] * CELLS
    counts = [0] * (len(BANDS) + 2)
    reader = _Reader(n, path)
    start = time.perf_counter()
    last_emit = 0.0
    read_bytes = 0
    try:
        if full:
            total_blocks = usable // BLOCK + 1
            for b in range(total_blocks):
                if cancelled():
                    break
                off = b * BLOCK
                band = band_of(reader.read_ms(off))
                counts[band] += 1
                read_bytes += BLOCK
                c0 = min(CELLS - 1, b * CELLS // total_blocks)
                for c in range(c0, max(c0 + 1, min(CELLS, (b + 1) * CELLS // total_blocks))):
                    cells[c] = max(cells[c], band)
                now = time.perf_counter()
                if now - last_emit > 0.25:
                    last_emit = now
                    progress(list(cells), list(counts), (b + 1) / total_blocks, read_bytes / 1e6 / (now - start))
        else:
            for c in range(CELLS):
                if cancelled():
                    break
                off = (usable * c // CELLS) // BLOCK * BLOCK
                reader.read_ms(off)  # posiciona a cabeça (não conta: em HD é o tempo de busca)
                band = band_of(reader.read_ms(off + BLOCK))
                counts[band] += 1
                read_bytes += 2 * BLOCK
                cells[c] = band
                now = time.perf_counter()
                if now - last_emit > 0.25:
                    last_emit = now
                    progress(list(cells), list(counts), (c + 1) / CELLS, read_bytes / 1e6 / (now - start))
    finally:
        reader.close()
    elapsed = time.perf_counter() - start
    result = {"cells": cells, "counts": counts, "seconds": elapsed, "mb_s": read_bytes / 1e6 / max(elapsed, 0.001),
              "cancelled": cancelled(), "full": full}
    progress(list(cells), list(counts), 1.0 if not result["cancelled"] else None, result["mb_s"])
    return result


# ------------------------------------------------------------------ teste de escrita (não destrutivo)
#
# Diferente do "Erase" do HDDScan (que apaga o disco inteiro), aqui a escrita acontece SÓ num arquivo
# temporário no espaço livre. O arquivo é aberto com "apagar ao fechar": some sozinho ao terminar,
# ao parar o teste ou até se o Performer fechar no meio. Depois de gravar, tudo é lido de volta e
# conferido byte a byte.

WBLOCK = 1024 * 1024
GENERIC_WRITE = 0x40000000
FILE_SHARE_DELETE = 0x4
CREATE_NEW = 1
FILE_FLAG_WRITE_THROUGH = 0x80000000
FILE_FLAG_DELETE_ON_CLOSE = 0x04000000
WRITE_SIZES_GB = (1, 4, 16)
FREE_MARGIN = 2 * 1024 ** 3  # sempre deixa pelo menos 2 GB livres além do arquivo


def volumes_of(n: int) -> list[dict]:
    """Unidades (C:, D:...) que ficam neste disco, com o espaço livre."""
    script = (f"@(Get-Partition -DiskNumber {int(n)} -ErrorAction SilentlyContinue | Where-Object DriveLetter | "
              "ForEach-Object { $v = $_ | Get-Volume; [pscustomobject]@{Letter=[string]$_.DriveLetter; "
              "Free=[int64]$v.SizeRemaining; Label=$v.FileSystemLabel} }) | ConvertTo-Json -Compress")
    out = winapi.powershell(script, timeout=60).stdout.strip()
    if not out:
        return []
    data = json.loads(out)
    if isinstance(data, dict):
        data = [data]
    return [{"letter": d["Letter"], "free": int(d.get("Free") or 0), "label": (d.get("Label") or "").strip()}
            for d in data if d.get("Letter")]


def write_test_folder(letter: str) -> str:
    """Pasta do arquivo temporário: na unidade do Windows usa a pasta TEMP; nas outras, a raiz."""
    system = os.environ.get("SystemDrive", "C:").rstrip("\\").upper()
    if f"{letter.upper()}:" == system:
        return os.environ.get("TEMP", f"{letter}:\\")
    return f"{letter}:\\"


def write_test(letter: str, size: int, progress, cancelled=lambda: False) -> dict:
    """Grava 'size' bytes num arquivo temporário (medindo cada bloco), lê de volta e confere.
    progress(cells, counts, fração, MB/s, fase) com fase 'write' ou 'verify'."""
    import random

    size = max(WBLOCK, size // WBLOCK * WBLOCK)
    blocks = size // WBLOCK
    path = os.path.join(write_test_folder(letter), f"PerformerTeste-{os.getpid()}-{int(time.time())}.tmp")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                              ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(_Overlapped)]
    k32.ReadFile.argtypes = k32.WriteFile.argtypes
    k32.VirtualAlloc.restype = ctypes.c_void_p
    k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    k32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    memcmp = ctypes.cdll.msvcrt.memcmp
    memcmp.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    h = k32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_DELETE, None, CREATE_NEW,
                        FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH | FILE_FLAG_DELETE_ON_CLOSE, None)
    if h in (None, INVALID_HANDLE):
        raise ctypes.WinError(ctypes.get_last_error())
    wbuf = k32.VirtualAlloc(None, WBLOCK, 0x1000 | 0x2000, 0x04)
    rbuf = k32.VirtualAlloc(None, WBLOCK, 0x1000 | 0x2000, 0x04)
    pattern = random.Random(blocks).randbytes(WBLOCK)  # dados "difíceis" (não compressíveis)
    ctypes.memmove(wbuf, pattern, WBLOCK)
    stamp = ctypes.cast(wbuf, ctypes.POINTER(ctypes.c_uint64))
    cells = [-1] * CELLS
    counts = [0] * (len(BANDS) + 2)
    mismatches = 0
    speeds = {"write": 0.0, "verify": 0.0}
    done = {"write": 0, "verify": 0}
    try:
        for phase in ("write", "verify"):
            start = last = time.perf_counter()
            for b in range(blocks):
                if cancelled():
                    break
                off = b * WBLOCK
                ov = _Overlapped(Offset=off & 0xFFFFFFFF, OffsetHigh=off >> 32)
                got = wintypes.DWORD()
                stamp[0] = b  # cada bloco leva o próprio número: detecta bloco gravado no lugar errado
                t = time.perf_counter()
                if phase == "write":
                    ok = k32.WriteFile(h, wbuf, WBLOCK, ctypes.byref(got), ctypes.byref(ov))
                else:
                    ok = k32.ReadFile(h, rbuf, WBLOCK, ctypes.byref(got), ctypes.byref(ov))
                ms = (time.perf_counter() - t) * 1000
                good = ok and got.value == WBLOCK
                if good and phase == "verify" and memcmp(wbuf, rbuf, WBLOCK) != 0:
                    good = False
                    mismatches += 1
                band = band_of(ms if good else None)
                counts[band] += 1
                done[phase] += 1
                c0 = min(CELLS - 1, b * CELLS // blocks)
                for c in range(c0, max(c0 + 1, min(CELLS, (b + 1) * CELLS // blocks))):
                    cells[c] = max(cells[c], band) if phase == "verify" else band
                now = time.perf_counter()
                speeds[phase] = done[phase] * WBLOCK / 1e6 / max(now - start, 0.001)
                if now - last > 0.25:
                    last = now
                    frac = (b + 1) / blocks / 2 + (0.5 if phase == "verify" else 0)
                    progress(list(cells), list(counts), frac, speeds[phase], phase)
            if cancelled():
                break
    finally:
        k32.VirtualFree(wbuf, 0, 0x8000)
        k32.VirtualFree(rbuf, 0, 0x8000)
        k32.CloseHandle(h)  # "apagar ao fechar": o arquivo some aqui
    result = {"cells": cells, "counts": counts, "write_mb_s": speeds["write"], "read_mb_s": speeds["verify"],
              "mismatches": mismatches, "cancelled": cancelled(), "size": size, "leftover": os.path.exists(path)}
    progress(list(cells), list(counts), None if result["cancelled"] else 1.0, speeds["verify"], "done")
    return result
