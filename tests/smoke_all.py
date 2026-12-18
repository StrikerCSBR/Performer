"""Teste geral da interface: percorre todas as abas em pt/en e escuro/claro, sem aparecer na tela.

Uso: python tests/smoke_all.py [pasta_para_capturas]
Conta erros (inclusive os silenciosos, que só aparecem no console) e confere o encerramento limpo.
As preferências do usuário são restauradas no fim.
"""
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
errors = []
sys.excepthook = lambda t, v, tb: errors.append("".join(traceback.format_exception(t, v, tb))[-800:])

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
app.setStyle("Fusion")
from performer.core.i18n import i18n  # noqa: E402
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
        time.sleep(0.03)


visited = 0
clean = False
try:
    theme.apply(app, "dark")
    i18n.set_language("pt")
    w = MainWindow(s, lambda name: theme.apply(app, name))
    w.resize(1400, 900)
    w.show()
    for lang, th in (("pt", "dark"), ("en", "light")):
        i18n.set_language(lang)
        theme.apply(app, th)
        for row in range(w.nav.count()):
            w.nav.setCurrentRow(row)
            pump(2.5)
            visited += 1
            if out:
                out.mkdir(parents=True, exist_ok=True)
                w.grab().save(str(out / f"smoke_{lang}_{th}_{w.page_keys[row]}.png"))
    i18n.set_language("pt")
    w.close()
    clean = wait_all(15000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
print(f"abas percorridas: {visited} | erros: {len(errors)} | encerramento limpo: {clean}")
for e in errors:
    print(e)
sys.stdout.flush()
hard_exit(0 if not errors and clean else 1)
