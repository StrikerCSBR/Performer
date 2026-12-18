"""Separa o custo de layout e de desenho de cada aba, e conta o que costuma pesar no Qt.
Uso: python tests/tab_render.py [--real]"""
import os
import sys
import time
from pathlib import Path

if "--real" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication, QLabel, QWidget  # noqa: E402

app = QApplication([])
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.005)


try:
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(2560, 1380)
    if "--real" in sys.argv:
        w.setWindowOpacity(0.0)
    w.show()
    pump(1)
    for r in range(w.nav.count()):
        w.nav.setCurrentRow(r)
        pump(2.5)
    pump(6)
    print(f"{'aba':10} {'widgets':>8} {'quebra':>7} {'estilo':>7} {'layout':>8} {'desenho':>8}")
    for r, key in enumerate(w.page_keys):
        page = w.page(r)
        widgets = page.findChildren(QWidget)
        wraps = sum(1 for x in widgets if isinstance(x, QLabel) and x.wordWrap())
        styled = sum(1 for x in widgets if x.styleSheet())
        w.nav.setCurrentRow(r)
        pump(0.3)
        page.resize(page.width() - 1, page.height())   # força recalcular o layout
        t = time.perf_counter()
        page.layout().activate()
        app.processEvents()
        lay_ms = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        page.grab()
        paint_ms = (time.perf_counter() - t) * 1000
        print(f"{key:10} {len(widgets):8} {wraps:7} {styled:7} {lay_ms:7.0f}ms {paint_ms:7.0f}ms")
    w.close()
    wait_all(10000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
sys.stdout.flush()
hard_exit(0)
