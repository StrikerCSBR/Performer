"""Sensores de temperatura e ventoinhas de todos os componentes (via PerformerSensors.exe).

Sem nada instalado: GPU (núcleo, ponto mais quente, ventoinhas).
Com o driver PawnIO + administrador: também processador, placa-mãe (VRM, chipset...), ventoinhas
do gabinete e discos. O driver é opcional e só é instalado se a pessoa clicar e confirmar.
"""
import json
import os
import subprocess
import sys
import threading
import winreg
from pathlib import Path

from performer.core import admin, winapi


def runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "sensors"
    return Path(__file__).resolve().parents[2] / "sensors_runtime"


def helper() -> Path:
    return runtime_dir() / "PerformerSensors.exe"


def available() -> bool:
    return helper().is_file()


def pawnio_installed() -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\PawnIO"))
        return True
    except OSError:
        return False


def install_pawnio() -> int | None:
    """Instala o driver PawnIO (assinado pelo autor). O Windows pede permissão de administrador."""
    setup = runtime_dir() / "PawnIO_setup.exe"
    if not setup.is_file():
        raise FileNotFoundError(str(setup))
    return winapi.shell_run(str(setup), "-install -silent", verb="runas")


_bad_saved = False


def _remember_bad_line(line: str):
    """Guarda (uma vez) uma leitura que não deu para entender, para diagnóstico."""
    global _bad_saved
    if _bad_saved:
        return
    _bad_saved = True
    try:
        Path(os.environ.get("TEMP", "."), "performer-sensors-bad.txt").write_text(line, encoding="utf-8")
    except OSError:
        pass


class SensorReader:
    """Mantém o PerformerSensors.exe rodando e guarda a leitura mais recente."""

    def __init__(self):
        self.proc = None
        self.latest: list[dict] = []
        self._thread = None

    def start(self):
        if self.proc or not available():
            return
        self.proc = subprocess.Popen(
            [str(helper())], cwd=str(runtime_dir()), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
            creationflags=winapi.CREATE_NO_WINDOW)
        self._thread = threading.Thread(target=self._read, args=(self.proc,), daemon=True)
        self._thread.start()

    def _read(self, proc):
        for line in proc.stdout:
            line = line.strip()
            if line.startswith("["):
                try:
                    # strict=False: nomes de peças (ex.: memória RAM) às vezes trazem caracteres de controle
                    self.latest = json.loads(line, strict=False)
                except ValueError:
                    _remember_bad_line(line)
                    continue

    def stop(self, wait: bool = True):
        """Fecha a entrada do leitor (ele encerra sozinho). wait=False: confere o fim em segundo plano."""
        proc, self.proc = self.proc, None
        if not proc:
            return

        def finish():
            try:
                proc.stdin.close()  # o leitor percebe e encerra sozinho
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()

        if wait:
            finish()
        else:
            threading.Thread(target=finish, daemon=True).start()


# ------------------------------------------------------------------ organização para a tela

GROUPS = (  # ordem e rótulo de cada tipo de componente
    ("Cpu", "cpu"), ("Motherboard", "board"), ("SuperIO", "board"), ("GpuNvidia", "gpu"), ("GpuAmd", "gpu"),
    ("GpuIntel", "gpu"), ("Memory", "ram"), ("Storage", "disk"), ("Psu", "psu"), ("Cooler", "cooler"),
    ("EmbeddedController", "board"),
)
WARN = {"cpu": 85, "gpu": 83, "board": 75, "disk": 65, "ram": 70, "psu": 70, "cooler": 70}


def organize(readings: list[dict]) -> list[dict]:
    """Agrupa por componente: [{'group','hw','temps':[(nome,valor,alerta)],'fans':[(nome,rpm)]}]."""
    order = {k: i for i, (k, _) in enumerate(GROUPS)}
    group_of = dict(GROUPS)
    by_hw = {}
    for r in readings:
        value = r.get("value")
        if value is None:
            continue
        key = (r.get("kind", ""), r.get("hw", ""))
        entry = by_hw.setdefault(key, {"group": group_of.get(key[0], "other"), "hw": key[1],
                                       "temps": [], "fans": [], "order": order.get(key[0], 99)})
        if r.get("type") == "Temperature":
            if 0 < value < 125:  # 0 = sem leitura (sem driver); valores absurdos são descartados
                entry["temps"].append((r.get("sensor", ""), value, value >= WARN.get(entry["group"], 80)))
        elif r.get("type") == "Fan" and value >= 0:
            entry["fans"].append((r.get("sensor", ""), value))  # 0 = parada (ex.: modo silencioso da GPU)
    groups = [e for e in by_hw.values() if e["temps"] or e["fans"]]
    return sorted(groups, key=lambda e: (e["order"], e["hw"]))


def cpu_readable(readings: list[dict]) -> bool:
    return any(r.get("kind") == "Cpu" and r.get("type") == "Temperature" and (r.get("value") or 0) > 0
               for r in readings)


def advanced_state() -> str:
    """ok (tudo disponível), need_admin (driver instalado, falta administrador) ou need_driver."""
    if pawnio_installed():
        return "ok" if admin.is_admin() else "need_admin"
    return "need_driver"


GPU_KINDS = ("GpuNvidia", "GpuAmd", "GpuIntel")


def gpu_extras(readings: list[dict]) -> dict:
    """Temperatura, clock e consumo da placa de vídeo principal (NVIDIA, AMD ou Intel), quando o leitor tem."""
    gpus = {}
    for r in readings:
        if r.get("kind") in GPU_KINDS and r.get("value") is not None:
            gpus.setdefault(r.get("hw"), []).append(r)
    if not gpus:
        return {}
    # Placa principal: a dedicada (NVIDIA/AMD) antes da integrada (Intel), se houver as duas
    name = sorted(gpus, key=lambda n: (gpus[n][0]["kind"] == "GpuIntel", n))[0]
    rows = gpus[name]

    def pick(kind, prefer):
        values = [r for r in rows if r["type"] == kind and r["value"] > 0]
        for p in prefer:
            for r in values:
                if r["sensor"] == p:
                    return r["value"]
        return max((r["value"] for r in values), default=None)

    return {"temp": pick("Temperature", ("GPU Core",)),
            "clock": pick("Clock", ("GPU Core",)),
            "power": pick("Power", ("GPU Package", "GPU Total", "GPU Core", "GPU Power")),
            "util": pick("Load", ("GPU Core", "D3D 3D")),
            "name": name}
