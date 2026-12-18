"""Percorre o tour guiado e salva uma imagem de cada passo (sem aparecer na tela; preferências restauradas).
Uso: python tests/tour_shots.py <pasta> [largura altura]"""
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
errors = []
sys.excepthook = lambda t, v, tb: errors.append("".join(traceback.format_exception(t, v, tb))[-800:])
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
size = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1500, 950)
s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.02)


try:
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(*size)
    w.show()
    pump(1)
    w.show_tour()
    tour = w._tour
    n = len(tour.steps)
    for i in range(n):
        pump(0.8)
        inside = tour.bubble.geometry()
        ok = w.rect().contains(inside)
        print(f"passo {i + 1}/{n}: {tour.title.text()[:40]:40} | balão dentro da janela: {ok}")
        w.grab().save(str(out / f"tour_{size[0]}_{i + 1:02d}.png"))
        if i < n - 1:
            QApplication.sendEvent(tour, QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
    tour.next_btn.click()
    pump(0.3)
    print("tour encerrado:", w._tour is None, "| tour_done:", s.tour_done)
    w.close()
    wait_all(8000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
print("erros:", len(errors), *errors, sep="\n")
sys.stdout.flush()
hard_exit(0)
