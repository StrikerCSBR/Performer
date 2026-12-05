"""Ponto de entrada do programa."""
import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QTimer, QTranslator
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from performer import APP_NAME, ORG_NAME, __version__
from performer.core import admin
from performer.core.i18n import i18n
from performer.core.settings import Settings
from performer.core.tasks import hard_exit, wait_all
from performer.ui import theme
from performer.ui.main_window import MainWindow


def selftest(out_path: str) -> int:
    """Performer.exe --selftest <arquivo.json>: roda cada leitura do programa (nada é alterado)
    e grava o resultado. Serve para conferir a versão instalada em outro PC."""
    import json
    import time
    import traceback

    from performer.core import (cleanup, disks, hardware, health, modes, monitor, programs, sensors, startup,
                                tweaks, updater)

    def _sensors_once():
        import subprocess
        out = subprocess.run([str(sensors.helper()), "--once"], capture_output=True, text=True, timeout=60,
                             cwd=str(sensors.runtime_dir()), creationflags=0x08000000).stdout
        groups = sensors.organize(json.loads(out.strip().splitlines()[-1]))
        return [f"{g['hw']}: {len(g['temps'])} temp, {len(g['fans'])} vent." for g in groups]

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
        "sensors": lambda: _sensors_once(),
        "tweaks": lambda: {k: g() for k, (g, _) in tweaks.TWEAKS.items()},
        "disks": lambda: [(d.model, d.status) for d in disks.read_disks()],  # vazio sem administrador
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
    # "Sempre abrir com permissão total": pede o UAC uma vez e abre já como administrador.
    # Se a pessoa recusar, segue normalmente (sem permissão).
    if settings.always_admin and not admin.is_admin() and "--no-elevate" not in sys.argv:
        if admin.relaunch_as_admin():
            return 0
    from performer.ui.ux import mode
    mode.advanced = settings.ui_mode == "advanced"
    theme.scale = theme.SCALES.get(settings.text_size, 1.0)

    # Botões padrão do Qt (Sim/Não, OK, Cancelar) no idioma escolhido
    translator = QTranslator(app)

    def load_qt_translation():
        app.removeTranslator(translator)
        if i18n.lang == "pt" and translator.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(translator)

    load_qt_translation()
    i18n.changed.connect(load_qt_translation)

    def change_theme(name: str):
        settings.theme = name
        theme.apply(app, name)

    theme.apply(app, settings.theme)
    # Se o tema for "Igual ao Windows", acompanha quando o Windows mudar
    QGuiApplication.styleHints().colorSchemeChanged.connect(
        lambda _: settings.theme == "system" and theme.apply(app, "system"))

    window = MainWindow(settings, change_theme)
    window.show()
    if not settings.tour_done:
        QTimer.singleShot(400, window.show_tour)
    code = app.exec()
    # Tarefas em segundo plano (ex.: leitura de programas) podem estar no meio do caminho ao fechar.
    # Espera um pouco; se alguma demorar (ex.: consulta ao Windows Update), encerra direto, sem
    # deixar o Qt destruir uma thread em execução (o que fecharia com erro).
    if not wait_all(3000):
        sys.stdout.flush()
        hard_exit(code)
    return code
