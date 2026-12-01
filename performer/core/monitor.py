"""Coleta de uso do sistema em tempo real (roda numa thread, só enquanto a aba Monitor está aberta)."""
import os
import shutil
import subprocess
import time

import psutil

from performer.core import admin, winapi

NVSMI_FIELDS = ("util", "temp", "power", "power_limit", "clock", "mem_clock", "vram_used", "vram_total", "fan")


def _nvidia_smi() -> str:
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    guess = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
    return guess if os.path.isfile(guess) else ""


class Sampler:
    def __init__(self):
        self.nvsmi = _nvidia_smi()
        self._generic = None  # contadores do Windows (criados na primeira leitura)
        self.cores = psutil.cpu_count() or 1
        self._last_disk = psutil.disk_io_counters()
        self._last_net = psutil.net_io_counters()
        self._last_t = time.monotonic()
        self._procs: dict[int, psutil.Process] = {}
        self._tick = 0
        self._acpi_cache = (0.0, None)
        psutil.cpu_percent(None)

    def _nvidia_gpu(self) -> dict | None:
        if not self.nvsmi:
            return None
        try:
            out = subprocess.run(
                [self.nvsmi, "--query-gpu=utilization.gpu,temperature.gpu,power.draw,power.limit,clocks.gr,"
                 "clocks.mem,memory.used,memory.total,fan.speed", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5, creationflags=winapi.CREATE_NO_WINDOW).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        line = out.strip().splitlines()[0] if out.strip() else ""
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != len(NVSMI_FIELDS):
            return None
        result = {}
        for key, val in zip(NVSMI_FIELDS, parts):
            try:
                result[key] = float(val)
            except ValueError:
                result[key] = None
        return result

    def gpu(self) -> dict | None:
        """Placa de vídeo de qualquer marca. NVIDIA com a ferramenta dela (mais precisa); as demais — AMD,
        Intel, vídeo integrado — pelos contadores do Windows. Temperatura/clock/consumo completam depois."""
        if self.nvsmi:
            g = self._nvidia_gpu()
            if g:
                g["vendor"] = "nvidia"
                return g
        if self._generic is None:
            try:
                from performer.core.gpu import GpuCounters
                self._generic = GpuCounters()
            except OSError:
                self._generic = False
        return self._generic.sample() if self._generic else None

    def acpi_temp(self) -> float | None:
        """Sensor térmico da placa-mãe (ACPI). Só acessível como administrador; consultado a cada 10 s."""
        now = time.monotonic()
        if now - self._acpi_cache[0] < 10:
            return self._acpi_cache[1]
        value = None
        if admin.is_admin():
            r = winapi.powershell("(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature "
                                  "-ErrorAction Stop | Select-Object -First 1).CurrentTemperature", timeout=10)
            try:
                value = round(float(r.stdout.strip()) / 10 - 273.15, 1)
                if not 0 < value < 120:
                    value = None
            except ValueError:
                value = None
        self._acpi_cache = (now, value)
        return value

    def disk_temps(self) -> list[tuple[str, float]] | None:
        """Temperatura de cada disco (SMART). Só como administrador; consultado a cada 30 s."""
        now = time.monotonic()
        cache = getattr(self, "_disk_cache", (0.0, None))
        if now - cache[0] < 30:
            return cache[1]
        temps = None
        if admin.is_admin():
            r = winapi.powershell(
                "Get-PhysicalDisk | ForEach-Object { $t = ($_ | Get-StorageReliabilityCounter -ErrorAction "
                "SilentlyContinue).Temperature; if ($t) { '{0}|{1}' -f $_.FriendlyName, $t } }", timeout=20)
            temps = []
            for line in r.stdout.splitlines():
                name, _, t = line.rpartition("|")
                try:
                    if 0 < float(t) < 120:
                        temps.append((name.strip(), float(t)))
                except ValueError:
                    continue
        self._disk_cache = (now, temps)
        return temps

    def top_processes(self, n=8) -> list[dict] | None:
        priming = not self._procs  # a 1ª leitura só zera os contadores: não mostra uma tabela toda em 0%
        alive = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            proc = self._procs.get(p.pid, p)
            alive[p.pid] = proc
            if p.pid not in self._procs:
                try:
                    proc.cpu_percent(None)  # primeira leitura só "zera" o contador
                except psutil.Error:
                    pass
        self._procs = alive
        if priming:
            return None
        rows = []
        for pid, proc in alive.items():
            if pid in (0, 4):
                continue
            try:
                cpu = proc.cpu_percent(None) / self.cores
                mem = proc.info["memory_info"].rss if proc.info.get("memory_info") else 0
                rows.append({"pid": pid, "name": proc.info.get("name") or "?", "cpu": cpu, "mem": mem})
            except psutil.Error:
                continue
        # Agrupa processos com o mesmo nome (ex.: vários do navegador) para ficar legível
        grouped = {}
        for r in rows:
            g = grouped.setdefault(r["name"], {"name": r["name"], "cpu": 0.0, "mem": 0, "count": 0})
            g["cpu"] += r["cpu"]
            g["mem"] += r["mem"]
            g["count"] += 1
        return sorted(grouped.values(), key=lambda g: (g["cpu"], g["mem"]), reverse=True)[:n]

    def sample(self) -> dict:
        now = time.monotonic()
        dt = max(0.001, now - self._last_t)
        self._last_t = now
        disk, net = psutil.disk_io_counters(), psutil.net_io_counters()
        d_read = (disk.read_bytes - self._last_disk.read_bytes) / dt if disk and self._last_disk else 0
        d_write = (disk.write_bytes - self._last_disk.write_bytes) / dt if disk and self._last_disk else 0
        n_down = (net.bytes_recv - self._last_net.bytes_recv) / dt
        n_up = (net.bytes_sent - self._last_net.bytes_sent) / dt
        self._last_disk, self._last_net = disk, net
        vm = psutil.virtual_memory()
        self._tick += 1
        data = {
            "cpu": psutil.cpu_percent(None),
            "cores": psutil.cpu_percent(None, percpu=True),
            "freq": (psutil.cpu_freq().current if psutil.cpu_freq() else None),
            "ram_used": vm.used, "ram_total": vm.total, "ram_pct": vm.percent,
            "disk_read": max(0.0, d_read), "disk_write": max(0.0, d_write),
            "net_down": max(0.0, n_down), "net_up": max(0.0, n_up),
            "gpu": self.gpu(),
            "acpi": self.acpi_temp(),
            "disks": self.disk_temps(),
            "procs": self.top_processes() if self._tick % 2 == 0 else None,
            "uptime": time.time() - psutil.boot_time(),
        }
        return data
