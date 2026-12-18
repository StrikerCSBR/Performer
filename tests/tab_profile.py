"""Perfila o que trava a janela numa aba: a troca (visita) e a chegada dos dados.
Uso: python tests/tab_profile.py <aba> [--real]"""
import cProfile
import io
import os
import pstats
import sys
import time
from pathlib import Path

if "--real" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

key = sys.argv[1]
s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub
prof = cProfile.Profile()


def pump(sec, profile=False):
    t = time.time()
    while time.time() - t < sec:
        if profile:
            prof.enable()
        app.processEvents()
        if profile:
            prof.disable()
        time.sleep(0.005)


try:
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(2560, 1380)
    if "--real" in sys.argv:
        w.setWindowOpacity(0.0)
    w.show()
    pump(1.5)
    row = w.page_keys.index(key)
    prof.enable()
    w.nav.setCurrentRow(row)
    prof.disable()
    pump(6, profile=True)         # 1ª visita + chegada dos dados
    w.nav.setCurrentRow(0)
    pump(1)
    prof.enable()
    w.nav.setCurrentRow(row)      # 2ª visita
    prof.disable()
    pump(1, profile=True)
    out = io.StringIO()
    pstats.Stats(prof, stream=out).sort_stats("cumulative").print_stats(28)
    lines = [ln for ln in out.getvalue().splitlines() if ln.strip()]
    print("\n".join(lines[:45]))
    w.close()
    wait_all(10000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
sys.stdout.flush()
hard_exit(0)
