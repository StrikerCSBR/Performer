"""Abre só uma aba, fecha e sai — para achar qual aba deixa algo rodando que trava ao encerrar.
Uso: python tests/exit_probe.py <aba>   (ex.: home, monitor, health...)"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub
theme.apply(app, "dark")
w = MainWindow(s, lambda *_: None)
w.show()
key = sys.argv[1]
if key != "none":
    w.navigate(key)
t = time.time()
while time.time() - t < 4:
    app.processEvents()
    time.sleep(0.03)
w.close()
clean = wait_all(15000)
s._qs.clear()
for k, v in backup.items():
    s._qs.setValue(k, v)
s._qs.sync()
print(key, "encerramento limpo:", clean)
sys.stdout.flush()
hard_exit(0)
