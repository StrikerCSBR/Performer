"""Valida a interface em vários monitores: resoluções de 1280x720 a 4K e escala do Windows de 100% a 200%.

Para cada combinação, abre todas as abas (sem aparecer na tela) e aponta:
- janela mínima maior que a tela disponível;
- conteúdo da aba maior que o espaço (cortado, sem barra de rolagem);
- botões espremidos (texto cortado) e textos de uma linha cortados.
Uso: python tests/responsive.py [pasta_para_capturas]
Cada combinação roda num processo separado (a escala do Qt é definida ao iniciar).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREENS = [(1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160)]
SCALES = [1.0, 1.25, 1.5, 2.0]
TASKBAR = 48  # barra de tarefas do Windows (px físicos)


def child(width, height, scale, shots):
    # Caminho relativo: o Qt separa as opções por ":" e o "C:" de um caminho absoluto quebraria a opção
    os.chdir(ROOT)
    cfg = Path("tests") / f".screen-{width}x{height}.json"
    cfg.write_text(json.dumps({"screens": [{"name": "Teste", "x": 0, "y": 0, "width": width, "height": height,
                                            "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}))
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={cfg.as_posix()}"
    os.environ["QT_SCALE_FACTOR"] = str(scale)
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
    sys.path.insert(0, str(ROOT))
    import time

    from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QLabel, QPushButton
    app = QApplication([])
    from performer.core.settings import Settings
    from performer.core.tasks import hard_exit, wait_all
    from performer.ui import theme
    from performer.ui.main_window import MainWindow

    s = Settings()
    backup = {k: s._qs.value(k) for k in s._qs.allKeys()}
    s.auto_update = False  # testes não consultam o GitHub
    s._qs.remove("ui/geometry")  # como numa instalação nova
    issues = []
    try:
        theme.apply(app, "dark")
        w = MainWindow(s, lambda *_: None)
        screen = app.primaryScreen().availableGeometry()
        avail_w, avail_h = screen.width(), screen.height() - int(TASKBAR / scale)
        w.show()
        if hasattr(w, "fit_to_screen"):
            w.fit_to_screen()
        for _ in range(20):
            app.processEvents()
        mins = w.minimumSize()
        if mins.width() > avail_w or mins.height() > avail_h:
            issues.append(f"janela mínima {mins.width()}x{mins.height()} maior que a tela {avail_w}x{avail_h}")
        if w.width() > avail_w or w.height() > avail_h:
            issues.append(f"janela abre com {w.width()}x{w.height()}, maior que a tela {avail_w}x{avail_h}")
        # Testa no menor tamanho que a pessoa consegue deixar a janela
        w.resize(max(mins.width(), 1), max(mins.height(), 1))
        for r, key in enumerate(w.page_keys):
            w.nav.setCurrentRow(r)
            t = time.time()
            while time.time() - t < 0.6:
                app.processEvents()
                time.sleep(0.01)
            page = w.page(r)
            bar = getattr(page, "scroll", None)
            if bar is not None and bar.horizontalScrollBar().maximum() > 4:
                issues.append(f"{key}: rolagem lateral ({bar.horizontalScrollBar().maximum()} px a mais)")
            need = page.minimumSizeHint()
            have = w.stack.size()
            if need.height() > have.height() + 2 or need.width() > have.width() + 2:
                issues.append(f"{key}: conteúdo precisa de {need.width()}x{need.height()}, cabe {have.width()}x{have.height()}")
            for b in page.findChildren(QPushButton):
                if b.isVisibleTo(page) and b.text() and b.width() + 2 < b.sizeHint().width():
                    issues.append(f"{key}: botão espremido “{b.text()[:30]}” ({b.width()} < {b.sizeHint().width()})")
            for lab in page.findChildren(QLabel):
                if (lab.isVisibleTo(page) and not lab.wordWrap() and lab.text() and "<" not in lab.text()
                        and lab.fontMetrics().horizontalAdvance(lab.text()) > lab.width() + 2
                        and not isinstance(lab.parent(), QAbstractScrollArea)):
                    issues.append(f"{key}: texto cortado “{lab.text()[:30]}”")
            if shots:
                Path(shots).mkdir(parents=True, exist_ok=True)
                w.grab().save(str(Path(shots) / f"resp_{width}x{height}_{int(scale * 100)}_{key}.png"))
        w.close()
        wait_all(8000)
    finally:
        s._qs.clear()
        for k, v in backup.items():
            s._qs.setValue(k, v)
        s._qs.sync()
    cfg.unlink(missing_ok=True)
    print("RESULT " + json.dumps(sorted(set(issues)), ensure_ascii=False))
    sys.stdout.flush()
    hard_exit(0)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--child":
        child(int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), sys.argv[5] if len(sys.argv) > 5 else "")
    shots = sys.argv[1] if len(sys.argv) > 1 else ""
    total = 0
    for (width, height) in SCREENS:
        for scale in SCALES:
            if width / scale < 1000 and scale > 1.5:
                continue  # combinação que o Windows não oferece (ex.: 1280x720 a 200%)
            out = subprocess.run([sys.executable, __file__, "--child", str(width), str(height), str(scale), shots],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
            line = next((x for x in out.stdout.splitlines() if x.startswith("RESULT ")), "RESULT [\"(falhou)\"]")
            issues = json.loads(line[7:])
            total += len(issues)
            mark = "OK " if not issues else f"{len(issues):2} "
            print(f"{mark} {width}x{height} @ {int(scale * 100)}%")
            for i in issues[:12]:
                print(f"       - {i}")
            if len(issues) > 12:
                print(f"       … e mais {len(issues) - 12}")
    print(f"\nTotal de problemas: {total}")
