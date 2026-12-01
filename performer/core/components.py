"""Modelo de cada componente, de qualquer marca (AMD, Intel, NVIDIA...), lido direto do Windows — instantâneo.

Processador: o nome que o próprio fabricante grava no chip (ex.: "AMD Ryzen 7 5700X", "Intel Core i5-10400").
Placas de vídeo: o nome informado pelo driver (ex.: "NVIDIA GeForce RTX 3060", "Intel UHD Graphics 630").
"""
import functools
import platform
import re
import winreg

import psutil

CPU_KEY = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
VIDEO_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
# Adaptadores que não são uma placa de vídeo de verdade
VIRTUAL = re.compile(r"basic (display|render)|remote|virtual|parsec|mirror|dameware|citrix|vmware|hyper-v|"
                     r"indirect display|spacedesk|meta", re.I)


def clean_cpu(name: str) -> str:
    """'AMD Ryzen 7 5700X 8-Core Processor' -> 'AMD Ryzen 7 5700X';
    'Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz' -> 'Intel Core i5-10400'."""
    s = re.sub(r"\((R|TM|C)\)|®|™", "", name or "", flags=re.I)
    s = re.sub(r"\s+@\s*[\d.]+\s*GHz", "", s, flags=re.I)
    s = re.sub(r"\b(\d+|Six|Eight|Quad|Dual|Twelve|Sixteen)-Core Processor\b", "", s, flags=re.I)
    s = re.sub(r"\b(CPU|Processor)\b", "", s, flags=re.I)
    return re.sub(r"\s{2,}", " ", s).strip()


def clean_gpu(name: str) -> str:
    s = re.sub(r"\((R|TM)\)|®|™", "", name or "", flags=re.I)
    return re.sub(r"\s{2,}", " ", s).strip()


@functools.lru_cache(maxsize=1)
def cpu() -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CPU_KEY) as k:
            return clean_cpu(winreg.QueryValueEx(k, "ProcessorNameString")[0])
    except OSError:
        return clean_cpu(platform.processor())


@functools.lru_cache(maxsize=1)
def gpus() -> list[dict]:
    """[{'name', 'vram' (bytes, 0 = integrada)}], a principal (mais memória dedicada) primeiro."""
    found = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, VIDEO_CLASS) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                        name = winreg.QueryValueEx(k, "DriverDesc")[0]
                        try:
                            vram = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                        except OSError:
                            vram = 0
                except OSError:
                    continue
                if isinstance(vram, bytes):
                    vram = int.from_bytes(vram[:8], "little")
                name = clean_gpu(str(name))
                if not name or VIRTUAL.search(name):
                    continue
                found[name] = max(found.get(name, 0), int(vram or 0))
    except OSError:
        pass
    return [{"name": n, "vram": v} for n, v in sorted(found.items(), key=lambda kv: -kv[1])]


def main_gpu() -> str:
    items = gpus()
    return items[0]["name"] if items else ""


def ram_total() -> int:
    return psutil.virtual_memory().total


@functools.lru_cache(maxsize=1)
def os_name() -> str:
    """'Windows 11 Pro', 'Windows 10 Home'... (o registro diz "Windows 10" até no 11: corrige pelo build)."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            name = winreg.QueryValueEx(k, "ProductName")[0]
            build = int(winreg.QueryValueEx(k, "CurrentBuildNumber")[0])
    except (OSError, ValueError):
        return f"{platform.system()} {platform.release()}"
    if build >= 22000:
        name = name.replace("Windows 10", "Windows 11")
    return name


def summary() -> dict:
    return {"cpu": cpu(), "gpu": main_gpu(), "gpus": [g["name"] for g in gpus()], "ram": ram_total(),
            "os": os_name()}
