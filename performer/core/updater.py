"""Atualização automática pelo GitHub Releases (repositório público StrikerCSBR/Performer).

O Performer só consulta a versão mais recente; baixar e instalar acontece apenas depois que a
pessoa clica em "Atualizar". O instalador é o mesmo da primeira instalação, rodando em modo
silencioso, e reabre o programa ao terminar.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

from performer import __version__

REPO = "StrikerCSBR/Performer"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
HEADERS = {"User-Agent": "Performer-Updater", "Accept": "application/vnd.github+json"}


def is_installed() -> bool:
    """Só a versão instalada (empacotada) pode se atualizar sozinha."""
    return bool(getattr(sys, "frozen", False))


def _parts(version: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", version)[:4]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return _parts(remote) > _parts(local)


def latest() -> dict | None:
    """Última versão publicada, ou None se ainda não houver nenhuma."""
    req = urllib.request.Request(API, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    version = (data.get("tag_name") or "").lstrip("vV")
    asset = next((a for a in data.get("assets", [])
                  if a.get("name", "").lower().endswith(".exe") and "setup" in a.get("name", "").lower()), None)
    return {
        "version": version,
        "notes": (data.get("body") or "").strip(),
        "page": data.get("html_url") or f"https://github.com/{REPO}/releases",
        "url": asset.get("browser_download_url") if asset else None,
        "size": asset.get("size", 0) if asset else 0,
        "name": asset.get("name") if asset else None,
    }


def check() -> dict:
    """{'available': bool, 'info': dict|None}"""
    info = latest()
    return {"available": bool(info and info["url"] and is_newer(info["version"])), "info": info}


def download(info: dict, progress=lambda done, total: None) -> str:
    dest = os.path.join(tempfile.gettempdir(), info["name"] or "Performer-Setup.exe")
    req = urllib.request.Request(info["url"], headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest + ".part", "wb") as out:
        total = int(resp.headers.get("Content-Length") or info.get("size") or 0)
        done = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            progress(done, total)
    if total and os.path.getsize(dest + ".part") != total:
        os.remove(dest + ".part")
        raise IOError("download incompleto")
    os.replace(dest + ".part", dest)
    return dest


def run_installer(path: str):
    """Inicia o instalador em modo silencioso; ele fecha o Performer, atualiza e o reabre."""
    subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                     creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
