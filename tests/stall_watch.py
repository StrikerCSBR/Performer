"""Vigia de travadas: percorre as abas e, sempre que a janela passa de 120 ms sem responder, anota o
código que estava rodando naquele instante (pilha da thread principal).
Uso: python tests/stall_watch.py [--real]"""
import os
import sys
import threading
import time
import traceback
from pathlib import Path

if "--real" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

LIMIT = 0.12
s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub
main_id = threading.get_ident()
beat = [time.perf_counter()]
stalls = []
label = ["início"]
running = [True]


def watchdog():
    reported = None
    while running[0]:
        time.sleep(0.02)
        gap = time.perf_counter() - beat[0]
        if gap > LIMIT and reported != beat[0]:
            reported = beat[0]
            frame = sys._current_frames().get(main_id)
            stack = [f for f in traceback.extract_stack(frame) if "performer" in f.filename]
            where = " > ".join(f"{Path(f.filename).name}:{f.lineno} {f.name}" for f in stack[-4:]) or "(Qt: layout/desenho)"
            stalls.append([label[0], where, gap])
        elif gap > LIMIT and reported == beat[0] and stalls:
            stalls[-1][2] = gap  # mesma travada, ainda durando


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        beat[0] = time.perf_counter()
        time.sleep(0.005)


threading.Thread(target=watchdog, daemon=True).start()
try:
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(2560, 1380)
    if "--real" in sys.argv:
        w.setWindowOpacity(0.0)
    w.show()
    pump(1.5)
    for rnd in (1, 2):
        for r, key in enumerate(w.page_keys):
            label[0] = f"{rnd}ª visita: {key}"
            beat[0] = time.perf_counter()
            w.nav.setCurrentRow(r)
            pump(2.5 if rnd == 1 else 0.8)
        pump(4)
    running[0] = False
    w.close()
    wait_all(10000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
print(f"{len(stalls)} travada(s) acima de {LIMIT * 1000:.0f} ms:")
for where_label, where, gap in stalls:
    print(f"  {gap * 1000:5.0f} ms  [{where_label}]  {where}")
sys.stdout.flush()
hard_exit(0)
