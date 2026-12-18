"""Mede quanto a janela fica travada ao trocar de aba (1ª visita e visitas seguintes).

O tempo medido é o que a pessoa sente: do clique até a janela voltar a responder.
Uso: python tests/tab_timing.py
"""
import os
import sys
import time
from pathlib import Path

if "--real" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QElapsedTimer, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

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
        time.sleep(0.01)


def blocked_ms(action) -> float:
    """Tempo do clique até o evento seguinte da fila ser atendido (a janela 'responde de novo')."""
    timer = QElapsedTimer()
    done = []
    timer.start()
    action()
    QTimer.singleShot(0, lambda: done.append(timer.elapsed()))
    while not done:
        app.processEvents()
    return done[0]


def worst_freeze(sec) -> float:
    """Maior travada durante os próximos segundos (trabalho que roda depois do clique)."""
    worst, last = 0.0, time.perf_counter()
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        now = time.perf_counter()
        worst = max(worst, (now - last) * 1000)
        last = now
        time.sleep(0.005)
    return worst


try:
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(2560, 1380)
    if "--real" in sys.argv:
        w.setWindowOpacity(0.0)  # renderiza de verdade, mas fica invisível para não atrapalhar
    w.show()
    pump(1.5)
    rows = list(range(w.nav.count()))
    print(f"{'aba':10} {'1ª vez':>8} {'travada depois':>15} {'2ª vez':>8}")
    first = {}
    for r in rows:
        key = w.page_keys[r]
        ms = blocked_ms(lambda r=r: w.nav.setCurrentRow(r))
        freeze = worst_freeze(2.0)
        first[key] = (ms, freeze)
    pump(8)  # espera as leituras em segundo plano terminarem
    for r in rows:
        key = w.page_keys[r]
        ms2 = blocked_ms(lambda r=r: w.nav.setCurrentRow(r))
        worst_freeze(0.3)
        print(f"{key:10} {first[key][0]:7.0f}ms {first[key][1]:13.0f}ms {ms2:7.0f}ms")
    w.close()
    wait_all(10000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
sys.stdout.flush()
hard_exit(0)
