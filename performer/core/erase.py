"""Apagar um disco inteiro (como o "Erase" do HDDScan) — DESTRUTIVO E IRREVERSÍVEL.

Remove as partições e grava zeros em todo o disco, medindo o tempo de cada bloco (mapa como no HDDScan).
Travas: nunca o disco do Windows, nem o disco de onde o Performer roda, nem disco com arquivo de paginação.
A tela exige aviso lido + caixa marcada + nome do disco digitado + confirmação final.
"""
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes

from performer.core import admin, winapi
from performer.core import disks as dk

BLOCK = 1024 * 1024
GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
SHARE_RW = 0x1 | 0x2
OPEN_EXISTING = 3
NO_BUFFERING, WRITE_THROUGH = 0x20000000, 0x80000000
INVALID = wintypes.HANDLE(-1).value

_INFO = r"""
$d = Get-Disk -Number {n} -ErrorAction Stop
$letters = @(Get-Partition -DiskNumber {n} -ErrorAction SilentlyContinue | Where-Object DriveLetter |
             ForEach-Object {{ [string]$_.DriveLetter }})
$vols = @($letters | ForEach-Object {{ $v = Get-Volume -DriveLetter $_ -ErrorAction SilentlyContinue
          if ($v) {{ [pscustomobject]@{{Letter=$_; Size=[int64]$v.Size; Free=[int64]$v.SizeRemaining; Label=$v.FileSystemLabel}} }} }})
$page = @(Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue | ForEach-Object {{ $_.Name.Substring(0,1) }})
[pscustomobject]@{{
  Number=$d.Number; Name=$d.FriendlyName; Size=[int64]$d.Size; IsBoot=$d.IsBoot; IsSystem=$d.IsSystem;
  ReadOnly=$d.IsReadOnly; Bus=[string]$d.BusType; Letters=$letters; Volumes=$vols; PageFile=$page
}} | ConvertTo-Json -Compress -Depth 4
"""


def disk_info(n: int) -> dict:
    out = winapi.powershell(_INFO.format(n=int(n)), timeout=60).stdout.strip()
    if not out:
        raise OSError("disco não encontrado")
    info = json.loads(out)
    for key in ("Letters", "Volumes", "PageFile"):
        value = info.get(key) or []
        info[key] = value if isinstance(value, list) else [value]
    return info


def blocked_reason(info: dict) -> str | None:
    """Motivo para NÃO permitir apagar este disco (chave de texto), ou None."""
    if not admin.is_admin():
        return "erase.block.admin"
    letters = {str(x).upper() for x in info.get("Letters") or []}
    system = os.environ.get("SystemDrive", "C:")[0].upper()
    if info.get("IsBoot") or info.get("IsSystem") or system in letters:
        return "erase.block.system"
    here = os.path.abspath(sys.executable)[0].upper()  # unidade de onde o Performer está rodando
    if here in letters:
        return "erase.block.performer"
    if letters & {str(x).upper() for x in info.get("PageFile") or []}:
        return "erase.block.pagefile"
    if info.get("ReadOnly"):
        return "erase.block.readonly"
    return None


def erase(n: int, expected_name: str, expected_size: int, progress, cancelled=lambda: False) -> dict:
    """Apaga TUDO do disco n. Confere de novo nome, tamanho e travas logo antes de começar."""
    info = disk_info(n)
    if info["Name"] != expected_name or int(info["Size"]) != int(expected_size):
        raise OSError("o disco mudou desde a confirmação (outro disco no mesmo número?) — nada foi apagado")
    reason = blocked_reason(info)
    if reason:
        raise OSError(reason)
    # 1) Remove as partições (o Windows não deixa gravar por cima de partições montadas)
    clear = winapi.powershell(f"Set-Disk -Number {int(n)} -IsOffline $false -ErrorAction SilentlyContinue; "
                              f"Set-Disk -Number {int(n)} -IsReadOnly $false -ErrorAction SilentlyContinue; "
                              f"Clear-Disk -Number {int(n)} -RemoveData -RemoveOEM -Confirm:$false "
                              f"-ErrorAction SilentlyContinue; "
                              f"@(Get-Partition -DiskNumber {int(n)} -ErrorAction SilentlyContinue).Count", timeout=300)
    if clear.stdout.strip().splitlines()[-1:] != ["0"]:
        raise OSError(clear.stderr.strip() or "não foi possível remover as partições — nada foi gravado")
    # 2) Grava zeros no disco inteiro, bloco a bloco, medindo o tempo (mapa como no teste de superfície)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                            ctypes.POINTER(dk._Overlapped)]
    k.VirtualAlloc.restype = ctypes.c_void_p
    k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    k.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    h = k.CreateFileW(rf"\\.\PhysicalDrive{int(n)}", GENERIC_READ | GENERIC_WRITE, SHARE_RW, None, OPEN_EXISTING,
                      NO_BUFFERING | WRITE_THROUGH, None)
    if h in (None, INVALID):
        raise ctypes.WinError(ctypes.get_last_error())
    buf = k.VirtualAlloc(None, BLOCK, 0x1000 | 0x2000, 0x04)  # memória nova já vem zerada
    size = int(info["Size"])
    blocks = (size + BLOCK - 1) // BLOCK
    cells = [-1] * dk.CELLS
    counts = [0] * (len(dk.BANDS) + 2)
    written = 0
    start = last = time.perf_counter()
    try:
        for b in range(blocks):
            if cancelled():
                break
            off = b * BLOCK
            length = min(BLOCK, size - off)
            length -= length % 512
            if length <= 0:
                break
            ov = dk._Overlapped(Offset=off & 0xFFFFFFFF, OffsetHigh=off >> 32)
            got = wintypes.DWORD()
            t = time.perf_counter()
            ok = k.WriteFile(h, buf, length, ctypes.byref(got), ctypes.byref(ov)) and got.value == length
            band = dk.band_of((time.perf_counter() - t) * 1000 if ok else None)
            counts[band] += 1
            written += length if ok else 0
            c0 = min(dk.CELLS - 1, b * dk.CELLS // blocks)
            for c in range(c0, max(c0 + 1, min(dk.CELLS, (b + 1) * dk.CELLS // blocks))):
                cells[c] = max(cells[c], band)
            now = time.perf_counter()
            if now - last > 0.25:
                last = now
                progress(list(cells), list(counts), (b + 1) / blocks, written / 1e6 / (now - start))
    finally:
        k.VirtualFree(buf, 0, 0x8000)
        k.CloseHandle(h)
    elapsed = time.perf_counter() - start
    result = {"cells": cells, "counts": counts, "written": written, "size": size, "seconds": elapsed,
              "mb_s": written / 1e6 / max(elapsed, 0.001), "cancelled": cancelled()}
    progress(list(cells), list(counts), None if result["cancelled"] else 1.0, result["mb_s"])
    return result


def prepare(n: int, label: str = "Disco") -> str:
    """Deixa o disco apagado pronto para uso: tabela GPT + uma partição NTFS com letra. Devolve a letra."""
    safe = "".join(c for c in label if c.isalnum() or c in " -_")[:32] or "Disco"
    script = (f"Initialize-Disk -Number {int(n)} -PartitionStyle GPT -ErrorAction SilentlyContinue; "
              f"$p = New-Partition -DiskNumber {int(n)} -UseMaximumSize -AssignDriveLetter -ErrorAction Stop; "
              f"$null = Format-Volume -Partition $p -FileSystem NTFS -NewFileSystemLabel '{safe}' -Confirm:$false "
              f"-ErrorAction Stop; [string]$p.DriveLetter")
    res = winapi.powershell(script, timeout=600)
    letter = res.stdout.strip()[-1:] if res.returncode == 0 and res.stdout.strip() else ""
    if not letter:
        raise OSError(res.stderr.strip() or "não foi possível preparar o disco")
    return letter
