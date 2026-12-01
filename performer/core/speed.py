"""Velocidade do disco comparada com o esperado (fábrica ou categoria), medida como os fabricantes medem.

Medição: sequencial, blocos de 1 MB, 8 operações ao mesmo tempo (como o "SEQ1M Q8" do CrystalDiskMark),
num arquivo temporário de 1 GB no espaço livre — que é apagado sozinho no fim (nunca toca nos seus arquivos).

Referência, do mais preciso ao mais genérico:
1. Especificação de fábrica dos modelos conhecidos (tabela abaixo: "até X MB/s", o máximo anunciado);
2. Faixa típica da categoria (HD, SSD SATA, NVMe);
3. Limite da conexão (um SSD numa porta SATA II nunca passa de ~280 MB/s).
"""
import ctypes
import os
import re
import time
from ctypes import wintypes
from dataclasses import dataclass, field

from performer.core import admin
from performer.core import disks as dk

TEST_SIZE = 1024 ** 3
BLOCK = 1024 * 1024
QUEUE = 8
OVERLAPPED_FLAG = 0x40000000
MIN_SECONDS = 3.0

# Especificações oficiais ("até", em MB/s): (padrão no nome do modelo, nome, leitura, escrita)
SPECS = (
    (r"SA400S37\s*/?\s*120G", "Kingston A400 120 GB", 500, 320),
    (r"SA400S37\s*/?\s*240G", "Kingston A400 240 GB", 500, 350),
    (r"SA400S37\s*/?\s*(480|960)G", "Kingston A400 480/960 GB", 500, 450),
    (r"ST1000DM010", "Seagate BarraCuda 1 TB (ST1000DM010)", 210, 210),
    (r"ST1000DM003", "Seagate BarraCuda 1 TB (ST1000DM003)", 210, 210),
    (r"ST2000DM00[58]", "Seagate BarraCuda 2 TB", 220, 220),
    (r"Samsung SSD 860 EVO", "Samsung 860 EVO", 550, 520),
    (r"Samsung SSD 870 EVO", "Samsung 870 EVO", 560, 530),
    (r"Samsung SSD 970 EVO Plus", "Samsung 970 EVO Plus", 3500, 3300),
    (r"Samsung SSD 980 PRO", "Samsung 980 PRO", 7000, 5100),
    (r"Samsung SSD 980(?! PRO)", "Samsung 980", 3500, 3000),
    (r"Samsung SSD 990 PRO", "Samsung 990 PRO", 7450, 6900),
    (r"CT\d+MX500", "Crucial MX500", 560, 510),
    (r"CT\d+P3(?!P)", "Crucial P3", 3500, 3000),
    (r"CT\d+P3PSSD", "Crucial P3 Plus", 5000, 4200),
    (r"WDS\d+G2B0A|WD Blue SA510", "WD Blue SATA", 560, 530),
    (r"WD Blue SN570", "WD Blue SN570", 3500, 3000),
    (r"WD_BLACK SN850X|WDS\d+G2X0E", "WD Black SN850X", 7300, 6600),
    (r"SNV2S", "Kingston NV2", 3500, 2800),
    (r"SKC3000", "Kingston KC3000", 7000, 7000),
)

# Faixas típicas por categoria (leitura sequencial MB/s): (mínimo esperado, máximo típico)
CATEGORY = {
    "hdd": (100, 220),
    "ssd": (450, 560),
    "nvme": (1500, 7400),
}
LINK_LIMIT = {"Sata150": 140, "Sata300": 280, "Sata600": 560}


@dataclass
class Reference:
    source: str            # "spec" (fábrica), "category"
    label: str             # ex.: "Kingston A400 480/960 GB" ou "SSD SATA"
    read: float            # MB/s esperados (fábrica) ou mínimo típico (categoria)
    write: float
    top: float = 0         # máximo típico da categoria
    link_limit: float = 0  # teto da conexão SATA, se for menor que o esperado


def reference(d: dk.Disk) -> Reference:
    for pattern, name, r, w in SPECS:
        if re.search(pattern, d.model, re.IGNORECASE):
            ref = Reference("spec", name, r, w)
            break
    else:
        low, top = CATEGORY[d.kind]
        ref = Reference("category", d.kind, low, low, top)
    limit = LINK_LIMIT.get(getattr(d, "link", "") or "")
    if limit and limit < max(ref.read, ref.write) and not d.nvme:
        ref.link_limit = limit
    return ref


# ------------------------------------------------------------------ medição

GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
SHARE_ALL = 0x1 | 0x2 | 0x4
CREATE_NEW, OPEN_EXISTING = 1, 3
NO_BUFFERING, WRITE_THROUGH, DELETE_ON_CLOSE = 0x20000000, 0x80000000, 0x04000000
INVALID = wintypes.HANDLE(-1).value


def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                            ctypes.POINTER(dk._Overlapped)]
    k.ReadFile.argtypes = k.WriteFile.argtypes
    k.VirtualAlloc.restype = ctypes.c_void_p
    k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    k.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    k.ResetEvent.argtypes = [wintypes.HANDLE]
    k.GetOverlappedResult.argtypes = [wintypes.HANDLE, ctypes.POINTER(dk._Overlapped),
                                      ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]
    return k


def _io(k, handle, buf, write: bool, offset: int) -> bool:
    ov = dk._Overlapped(Offset=offset & 0xFFFFFFFF, OffsetHigh=offset >> 32)
    got = wintypes.DWORD()
    fn = k.WriteFile if write else k.ReadFile
    return bool(fn(handle, buf, BLOCK, ctypes.byref(got), ctypes.byref(ov))) and got.value == BLOCK


def _queued(k, path, write: bool, cancelled, progress, phase) -> float:
    """Uma tarefa com 8 pedidos em andamento, sempre em ordem sequencial (como o CrystalDiskMark Q8T1).
    Em ordem, o HD não perde tempo movendo a cabeça; o SSD/NVMe recebe vários pedidos ao mesmo tempo."""
    blocks = TEST_SIZE // BLOCK
    access = GENERIC_WRITE | GENERIC_READ if write else GENERIC_READ
    h = k.CreateFileW(path, access, SHARE_ALL, None, OPEN_EXISTING, NO_BUFFERING | OVERLAPPED_FLAG, None)
    if h in (None, INVALID):
        raise ctypes.WinError(ctypes.get_last_error())
    bufs = [k.VirtualAlloc(None, BLOCK, 0x1000 | 0x2000, 0x04) for _ in range(QUEUE)]
    for b in bufs:
        ctypes.memmove(b, os.urandom(BLOCK), BLOCK)  # não compressível
    ovs = [dk._Overlapped() for _ in range(QUEUE)]
    events = [k.CreateEventW(None, True, False, None) for _ in range(QUEUE)]
    fn = k.WriteFile if write else k.ReadFile
    done = 0
    nxt = 0
    start = time.perf_counter()
    deadline = start + MIN_SECONDS
    last = start
    try:
        def issue(slot):
            nonlocal nxt
            off = (nxt % blocks) * BLOCK
            nxt += 1
            ov = ovs[slot]
            ov.Offset, ov.OffsetHigh, ov.hEvent = off & 0xFFFFFFFF, off >> 32, events[slot]
            k.ResetEvent(events[slot])
            if not fn(h, bufs[slot], BLOCK, None, ctypes.byref(ov)) and ctypes.get_last_error() != 997:
                raise ctypes.WinError(ctypes.get_last_error())  # 997 = em andamento (normal)

        for slot in range(QUEUE):
            issue(slot)
        slot = 0
        total = blocks * 4  # no máximo 4 voltas no arquivo
        while True:
            got = wintypes.DWORD()
            if not k.GetOverlappedResult(h, ctypes.byref(ovs[slot]), ctypes.byref(got), True) or got.value != BLOCK:
                raise OSError(f"falha de {'escrita' if write else 'leitura'} (código {ctypes.get_last_error()})")
            done += 1
            now = time.perf_counter()
            if now - last > 0.2:
                last = now
                progress(phase, done * BLOCK / 1e6 / (now - start))
            if cancelled() or done >= total or (now >= deadline and done >= blocks):
                # espera os pedidos que ainda estão em andamento antes de fechar
                for s2 in range(QUEUE):
                    if s2 != slot:
                        k.GetOverlappedResult(h, ctypes.byref(ovs[s2]), ctypes.byref(got), True)
                break
            issue(slot)
            slot = (slot + 1) % QUEUE
        return done * BLOCK / 1e6 / max(time.perf_counter() - start, 0.001)
    finally:
        for e in events:
            k.CloseHandle(e)
        for b in bufs:
            k.VirtualFree(b, 0, 0x8000)
        k.CloseHandle(h)


def measure(letter: str, progress=lambda phase, mb_s: None, cancelled=lambda: False,
            raw_disk: int | None = None) -> dict | None:
    """Mede leitura e escrita sequenciais (Q8) num arquivo temporário de 1 GB. None se cancelado.
    raw_disk (HD, com administrador): a leitura é feita no começo do disco — a borda externa, onde o
    fabricante mede o máximo (no meio do disco um HD é bem mais lento). Só leitura."""
    k = _k32()
    path = os.path.join(dk.write_test_folder(letter), f"PerformerVelocidade-{os.getpid()}-{int(time.time())}.tmp")
    # O primeiro acesso cria o arquivo e é o "dono": com "apagar ao fechar", o arquivo some quando
    # todos os acessos fecham — inclusive se o Performer for fechado no meio.
    owner = k.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, SHARE_ALL, None, CREATE_NEW,
                          NO_BUFFERING | DELETE_ON_CLOSE, None)
    if owner in (None, INVALID):
        raise ctypes.WinError(ctypes.get_last_error())
    buf = k.VirtualAlloc(None, BLOCK, 0x1000 | 0x2000, 0x04)
    ctypes.memmove(buf, os.urandom(BLOCK), BLOCK)  # dados não compressíveis (como os testes de fábrica)
    try:
        # Preparação: grava o arquivo inteiro uma vez (não conta na medição, como no CrystalDiskMark)
        for b in range(TEST_SIZE // BLOCK):
            if cancelled():
                return None
            if not _io(k, owner, buf, True, b * BLOCK):
                raise ctypes.WinError(ctypes.get_last_error())
            if b % 64 == 0:
                progress("prepare", (b + 1) / (TEST_SIZE // BLOCK))
        write = _queued(k, path, True, cancelled, progress, "write")
        if cancelled():
            return None
        read_path = rf"\\.\PhysicalDrive{int(raw_disk)}" if raw_disk is not None and admin.is_admin() else path
        read = _queued(k, read_path, False, cancelled, progress, "read")
        if cancelled():
            return None
        return {"read": read, "write": write, "raw_read": read_path != path}
    finally:
        k.VirtualFree(buf, 0, 0x8000)
        k.CloseHandle(owner)


# ------------------------------------------------------------------ comparação

@dataclass
class Verdict:
    level: str                    # ok, warn, bad
    read_pct: float
    write_pct: float
    reasons: list = field(default_factory=list)  # (chave i18n, valores)


def compare(d: dk.Disk, ref: Reference, result: dict, free_pct: float | None = None) -> Verdict:
    expected_r = min(ref.read, ref.link_limit or ref.read)
    expected_w = min(ref.write, ref.link_limit or ref.write)
    rp = 100 * result["read"] / expected_r
    wp = 100 * result["write"] / expected_w
    # HD: a escrita cai no meio do disco (área livre), naturalmente mais lenta — vale a leitura na borda
    worst = rp if (not d.ssd and result.get("raw_read")) else min(rp, wp)
    level = "ok" if worst >= 80 else ("warn" if worst >= 50 else "bad")
    reasons = []
    if ref.link_limit:
        reasons.append(("speed.why.link", {"link": d.link.replace("Sata", "SATA "), "v": ref.link_limit}))
    if level != "ok":
        if free_pct is not None and free_pct < 15 and d.ssd:
            reasons.append(("speed.why.full", {"v": round(free_pct)}))
        if d.temp is not None and d.temp >= (70 if d.nvme else 55):
            reasons.append(("speed.why.hot", {"v": round(d.temp)}))
        crc = d.attr(aid=0xC7)
        if crc and dk._low32(crc["raw"]) > 0:
            reasons.append(("speed.why.cable", {"v": dk._low32(crc["raw"])}))
        if not d.ssd and not result.get("raw_read"):
            reasons.append(("speed.why.hdd", {}))
        if ref.source == "spec" and d.ssd and wp < rp:
            reasons.append(("speed.why.cache", {}))
        reasons.append(("speed.why.busy", {}))
    if not d.ssd and result.get("raw_read"):
        reasons.append(("speed.why.hdd_write", {}))
    return Verdict(level, rp, wp, reasons)
