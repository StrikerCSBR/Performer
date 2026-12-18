"""Testa 'Ignorar' em cada módulo com os dados reais do PC (sem aparecer na tela; preferências restauradas).

Uso: python tests/test_ignore.py [pasta_para_capturas]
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
from performer.core import alerts  # noqa: E402
from performer.core import disks as dk  # noqa: E402
from performer.core.settings import Settings  # noqa: E402
from performer.core.tasks import hard_exit, wait_all  # noqa: E402
from performer.ui import theme  # noqa: E402
from performer.ui.main_window import MainWindow  # noqa: E402

s = Settings()
backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
s.auto_update = False  # testes não consultam o GitHub
checks = {}


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.03)


def grid_texts(grid):
    return [grid.itemAt(i).widget().text() for i in range(grid.count())
            if grid.itemAt(i).widget() and hasattr(grid.itemAt(i).widget(), "text")]


try:
    s.unignore()
    theme.apply(app, "dark")
    w = MainWindow(s, lambda *_: None)
    w.resize(1500, 1000)
    w.show()

    # ---------------- Saúde: desligamentos
    w.navigate("health")
    health = w.page(w.page_keys.index("health"))
    t = time.time()
    while health.data is None and time.time() - t < 120:
        pump(0.2)
    pump(0.3)
    before = [x for x in grid_texts(health.diag_grid) if "deslig" in x.lower()]
    print("Saúde antes:", before[:1])
    btn = [health.diag_grid.itemAt(i).widget() for i in range(health.diag_grid.count())
           if getattr(health.diag_grid.itemAt(i).widget(), "text", lambda: "")() == "Ignorar"][0]
    btn.click()
    pump(0.3)
    after = [x for x in grid_texts(health.diag_grid) if "deslig" in x.lower()]
    print("Saúde depois de ignorar:", after[:2])
    checks["saúde: desligamentos ignorados viram OK"] = any("desde" in x for x in after)
    if out:
        w.grab().save(str(out / "ignore_health.png"))
    # Um desligamento NOVO volta a avisar: simula ignorando só até uma data antiga
    s.ignore("health.shutdowns", {"until": "2000-01-01 00:00"})
    health._render_diag()
    pump(0.2)
    checks["saúde: evento novo volta a avisar"] = any("inesperado(s)" in x for x in grid_texts(health.diag_grid))
    s.ignore("health.shutdowns", {"until": "2999-01-01 00:00"})

    # ---------------- Início: sem os desligamentos ignorados
    w.navigate("home")
    home = w.page(0)
    home.reload()
    t = time.time()
    pump(0.5)
    while home.pending and time.time() - t < 120:
        pump(0.2)
    print("Início:", home.hero.text(), "| Windows:", home.tiles["system"].title.text(),
          "| Inicialização:", home.tiles["startup"].title.text())
    detail = home.tiles["system"].detail.text()
    print("   detalhe do cartão Windows:", detail)
    checks["início: Windows sem desligamentos ignorados"] = (home.tiles["system"].level == "ok"
                                                            or "deslig" not in detail.lower())
    checks["início: inicialização diz o nome"] = "AnyDesk" in home.tiles["startup"].title.text() or \
        home.tiles["startup"].level == "ok"

    # ---------------- Inicialização: Manter ativo
    w.navigate("startup")
    sp = w.page(w.page_keys.index("startup"))
    t = time.time()
    while not sp.model.items and time.time() - t < 60:
        pump(0.2)
    print("Inicialização aviso:", sp.banner_text.text())
    names = [i.label for i in sp.model.items]
    if "AnyDesk" in names:
        row = names.index("AnyDesk")
        sp.table.selectRow(sp.proxy.mapFromSource(sp.model.index(row, 0)).row())
        pump(0.1)
        print("botão:", sp.keep_btn.text(), "| habilitado:", sp.keep_btn.isEnabled())
        sp.keep_btn.click()
        pump(0.2)
        adv = sp.model.data(sp.model.index(row, 2))
        print("depois de Manter ativo:", adv, "|", sp.banner_text.text())
        checks["inicialização: mantido por você"] = adv == "Mantido por você"
        if out:
            w.grab().save(str(out / "ignore_startup.png"))
        sp.keep_btn.click()
        pump(0.1)
        checks["inicialização: voltar a recomendar"] = sp.model.data(sp.model.index(row, 2)) == "Pode desativar"

    # ---------------- Discos: aviso de cabo volta se o número subir
    d = dk.Disk(n=0, model="ST1000DM010-2EP102", status="good",
                notes=[("info", "disk.note.crc", {"v": 3470})])
    alerts.ignore(alerts.disk_key(d.model, "disk.note.crc"), {"count": 3470})
    shown, hidden = alerts.split_disk_notes(d)
    checks["discos: aviso ignorado some"] = not shown and len(hidden) == 1
    d.notes = [("info", "disk.note.crc", {"v": 3471})]
    shown, _ = alerts.split_disk_notes(d)
    checks["discos: volta se o número subir"] = len(shown) == 1
    d2 = dk.Disk(n=1, model="X", status="caution", notes=[("warn", "disk.note.realloc", {"v": 8})])
    alerts.ignore(alerts.disk_key("X", "disk.note.realloc"), {"count": 8})
    checks["discos: atenção ignorada conta como Bom"] = alerts.disk_status(d2) == "good"

    # ---------------- Hardware: drivers antigos
    w.navigate("hardware")
    hp = w.page(w.page_keys.index("hardware"))
    t = time.time()
    while not hp.model.items and time.time() - t < 120:
        pump(0.3)
    pump(0.3)
    text = hp.check_summary.text()
    if "ignore|hw.old" in text:
        old = text.split("ignore|hw.old|")[1].split("'")[0]
        hp._summary_link(f"ignore|hw.old|{old}")
        pump(0.1)
        checks["hardware: drivers antigos ignorados"] = "aviso ignorado" in hp.check_summary.text()
    w.close()
    wait_all(8000)
finally:
    s._qs.clear()
    for k, v in backup.items():
        s._qs.setValue(k, v)
    s._qs.sync()
for k, v in checks.items():
    print(("OK    " if v else "FALHA ") + k)
print("erros:", len(errors), *errors, sep="\n")
sys.stdout.flush()
hard_exit(0 if all(checks.values()) and not errors else 1)
