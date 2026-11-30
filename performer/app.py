"""Ponto de entrada do programa."""
import ctypes
import os
import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from performer import APP_NAME, ORG_NAME, __version__
from performer.core.i18n import i18n
from performer.core.settings import Settings
from performer.core.tasks import wait_all
from performer.ui import theme
from performer.ui.main_window import MainWindow


def selftest(out_path: str) -> int:
    """Performer.exe --selftest <arquivo.json>: roda cada leitura do programa (nada é alterado)
    e grava o resultado. Serve para conferir a versão instalada em outro PC."""
    import json
    import time
    import traceback

    from performer.core import cleanup, hardware, health, modes, monitor, programs, startup, updater

    checks = {
        "programs": lambda: len(programs.list_programs()),
        "hardware": lambda: hardware.inventory()["Cpu"]["Name"],
        "drivers": lambda: len(hardware.drivers()),
        "startup": lambda: len(startup.list_items()),
        "health": lambda: health.summarize_shutdowns(health.quick_check())[0],
        "cleanup": lambda: round(sum(s.size for s in cleanup.scan_all().values()) / 2**30, 2),
        "modes": lambda: list(modes.load_configs()),
        "power_plan": lambda: modes.active_plan(),
        "monitor": lambda: (lambda s: (time.sleep(1), s.sample()["cpu"])[1])(monitor.Sampler()),
        "gpu": lambda: (monitor.Sampler().gpu() or {}).get("util"),
        "updater": lambda: updater.check()["available"],
        "icon": lambda: (Path(__file__).resolve().parent / "assets" / "icon.ico").exists(),
    }
    results = {"version": __version__, "frozen": bool(getattr(sys, "frozen", False))}
    for name, fn in checks.items():
        start = time.perf_counter()
        try:
            results[name] = {"ok": True, "value": fn(), "ms": round((time.perf_counter() - start) * 1000)}
        except Exception:  # noqa: BLE001
            results[name] = {"ok": False, "error": traceback.format_exc(limit=3)}
    Path(out_path).write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0 if all(v.get("ok", True) for v in results.values() if isinstance(v, dict)) else 1


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2])
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    icon = Path(__file__).resolve().parent / "assets" / "icon.ico"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    # Faz o Windows agrupar a janela com o ícone do Performer (e não do Python) na barra de tarefas
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StrikerCSBR.Performer")
    except (AttributeError, OSError):
        pass

    settings = Settings()
    i18n.lang = settings.language

    def change_theme(name: str):
        settings.theme = name
        theme.apply(app, name)

    theme.apply(app, settings.theme)
    # Se o tema for "Igual ao Windows", acompanha quando o Windows mudar
    QGuiApplication.styleHints().colorSchemeChanged.connect(
        lambda _: settings.theme == "system" and theme.apply(app, "system"))

    window = MainWindow(settings, change_theme)
    window.show()
    code = app.exec()
    # Tarefas em segundo plano (ex.: leitura de programas) podem estar no meio do caminho ao fechar.
    # Espera um pouco; se alguma demorar (ex.: consulta ao Windows Update), encerra direto, sem
    # deixar o Qt destruir uma thread em execução (o que fecharia com erro).
    if not wait_all(3000):
        sys.stdout.flush()
        os._exit(code)
    return code
