"""Uso e memória da placa de vídeo para QUALQUER marca (NVIDIA, AMD, Intel — inclusive vídeo integrado).

Usa os contadores de desempenho do próprio Windows ("GPU Engine" e "GPU Adapter Memory"), os mesmos do
Gerenciador de Tarefas. Não exige administrador nem programa do fabricante.
Temperatura, clock e consumo vêm do leitor de sensores (sensors.gpu_extras), que também reconhece as três.
"""
import ctypes
import re
import winreg
from ctypes import wintypes

PDH_FMT_DOUBLE = 0x00000200
PDH_MORE_DATA = 0x800007D2
VIDEO_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


class _FmtValue(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("_pad", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _FmtItem(ctypes.Structure):
    _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _FmtValue)]


def dedicated_vram() -> int:
    """Maior memória de vídeo dedicada informada pelos drivers (bytes). 0 = só vídeo integrado."""
    best = 0
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, VIDEO_CLASS) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                        value = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                except OSError:
                    continue
                if isinstance(value, bytes):
                    value = int.from_bytes(value[:8], "little")
                if isinstance(value, int):
                    best = max(best, value)
    except OSError:
        pass
    return best


class GpuCounters:
    """Lê os contadores a cada chamada de sample(). O uso é calculado entre uma chamada e a seguinte."""

    def __init__(self):
        self.pdh = ctypes.WinDLL("pdh")
        self.query = wintypes.HANDLE()
        self.ok = self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query)) == 0
        self.counters = {}
        for key, path in (("engine", r"\GPU Engine(*)\Utilization Percentage"),
                          ("dedicated", r"\GPU Adapter Memory(*)\Dedicated Usage"),
                          ("shared", r"\GPU Adapter Memory(*)\Shared Usage")):
            h = wintypes.HANDLE()
            if self.ok and self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(h)) == 0:
                self.counters[key] = h
        self.ok = self.ok and "engine" in self.counters
        if self.ok:
            self.pdh.PdhCollectQueryData(self.query)  # primeira leitura: base para calcular o uso
        self.vram_total = dedicated_vram()

    def _values(self, key) -> dict[str, float]:
        h = self.counters.get(key)
        if not h:
            return {}
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        rc = self.pdh.PdhGetFormattedCounterArrayW(h, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), None)
        if (rc & 0xFFFFFFFF) != PDH_MORE_DATA or not size.value:  # o código chega com sinal no ctypes
            return {}
        buf = (ctypes.c_byte * size.value)()
        rc = self.pdh.PdhGetFormattedCounterArrayW(h, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buf)
        if rc != 0:
            return {}
        items = ctypes.cast(buf, ctypes.POINTER(_FmtItem))
        return {items[i].szName: items[i].FmtValue.doubleValue for i in range(count.value)
                if items[i].FmtValue.CStatus in (0, 1)}

    def sample(self) -> dict | None:
        """{'util', 'vram_used', 'vram_total', 'shared'} da placa principal, ou None se indisponível."""
        if not self.ok or self.pdh.PdhCollectQueryData(self.query) != 0:
            return None
        # Uso como no Gerenciador de Tarefas: soma por motor (3D, vídeo, cópia...) e pega o mais ocupado
        engines: dict[tuple[str, str], float] = {}
        for name, value in self._values("engine").items():
            m = re.search(r"luid_(0x[0-9a-f]+_0x[0-9a-f]+)_phys_\d+_eng_(\d+)", name, re.I)
            if m:
                key = (m.group(1).lower(), m.group(2))
                engines[key] = engines.get(key, 0.0) + value
        dedicated = {self._luid(n): v for n, v in self._values("dedicated").items()}
        shared = {self._luid(n): v for n, v in self._values("shared").items()}
        luids = {k[0] for k in engines} | set(dedicated)
        if not luids:
            return None
        # Placa principal: a que usa mais memória dedicada (a dedicada, se houver; senão a integrada)
        main = max(luids, key=lambda lu: (dedicated.get(lu, 0), max((v for (l2, _), v in engines.items()
                                                                     if l2 == lu), default=0)))
        util = max((v for (lu, _), v in engines.items() if lu == main), default=0.0)
        is_shared = self.vram_total < 512 * 1024 ** 2  # integrada: usa a memória do sistema
        used = (shared if is_shared else dedicated).get(main, 0.0)
        return {"util": min(100.0, util), "vram_used": used / 1024 ** 2,
                "vram_total": None if is_shared else self.vram_total / 1024 ** 2, "shared": is_shared,
                "temp": None, "power": None, "clock": None, "vendor": "generic"}

    @staticmethod
    def _luid(name: str) -> str:
        m = re.search(r"luid_(0x[0-9a-f]+_0x[0-9a-f]+)", name or "", re.I)
        return m.group(1).lower() if m else name

    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query = wintypes.HANDLE()
