"""Tour guiado da primeira abertura: escurece a janela, destaca a parte explicada e mostra um balão.

Navega sozinho pelas abas. Teclado: → / Enter avança, ← volta, Esc encerra.
Pode ser revisto em Configurações → "Ver o tour de novo".
"""
from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from performer.core import admin
from performer.core.i18n import tr
from performer.ui import theme


def _steps(win):
    """(aba a abrir ou None, função que devolve os widgets a destacar, chave do texto)."""
    def page(key):
        return win.page(win.page_keys.index(key))

    return [
        (None, lambda: [], "welcome"),
        (None, lambda: [win.nav], "nav"),
        ("home", lambda: list(page("home").tiles.values()), "home"),
        ("programs", lambda: [page("programs").kind], "programs"),
        ("modes", lambda: [page("modes").new_btn.parentWidget()], "modes"),
        ("health", lambda: [page("health").diag_card], "health"),
        ("monitor", lambda: [page("monitor").overlay_btn], "monitor"),
        ("cleanup", lambda: [page("cleanup").clean_btn], "cleanup"),
        ("settings", lambda: [win.settings_page.mode_combo.parentWidget()], "settings"),
        (None, lambda: [win.badge], "finish"),
    ]


class GuidedTour(QWidget):
    PAD = 8

    def __init__(self, win, settings, on_close=None):
        super().__init__(win)
        self.win, self.settings, self.on_close = win, settings, on_close
        self.steps = _steps(win)
        self.index = 0
        self.hole = QRect()
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.StrongFocus)
        c = theme.current

        self.bubble = QFrame(self)
        self.bubble.setObjectName("tourBubble")
        self.bubble.setStyleSheet(f"#tourBubble {{ background: {c['surface']}; border: 2px solid {c['accent']}; "
                                  f"border-radius: 12px; }} #tourBubble QLabel {{ background: transparent; }}")
        lay = QVBoxLayout(self.bubble)
        lay.setContentsMargins(20, 16, 20, 14)
        lay.setSpacing(8)
        self.step_label = QLabel(objectName="muted")
        self.title = QLabel(objectName="cardTitle", wordWrap=True)
        self.text = QLabel(wordWrap=True)
        self.text.setTextFormat(Qt.RichText)
        self.always = QCheckBox(tr("set.always_admin"))
        self.always.setChecked(True)
        self.always.setVisible(False)
        for wdg in (self.step_label, self.title, self.text, self.always):
            lay.addWidget(wdg)
        row = QHBoxLayout()
        self.skip_btn = QPushButton(tr("tour.skip"), objectName="linkButton")
        self.back_btn = QPushButton(tr("tour.back"))
        self.next_btn = QPushButton(objectName="primary")
        self.skip_btn.clicked.connect(self.finish)
        self.back_btn.clicked.connect(lambda: self.go(self.index - 1))
        self.next_btn.clicked.connect(lambda: self.go(self.index + 1))
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.back_btn)
        row.addWidget(self.next_btn)
        lay.addLayout(row)
        win.installEventFilter(self)

    # ------------------------------------------------------------ ciclo

    def start(self):
        self.setGeometry(self.win.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.go(0)

    def go(self, i):
        if i < 0:
            return
        if i >= len(self.steps):
            self.finish()
            return
        self.index = i
        nav_key, _, text_key = self.steps[i]
        if nav_key:
            self.win.navigate(nav_key)
        last = i == len(self.steps) - 1
        self.step_label.setText(tr("tour.step", i=i + 1, n=len(self.steps)))
        self.title.setText(tr(f"tour.g.{text_key}.title"))
        self.text.setText(tr(f"tour.g.{text_key}.text"))
        self.always.setVisible(last and not admin.is_admin())
        self.back_btn.setVisible(i > 0)
        self.skip_btn.setVisible(not last)
        self.next_btn.setText(tr("tour.start") if last else tr("tour.next"))
        self.next_btn.setFocus()
        self._layout()

    def finish(self):
        self.settings.tour_done = True
        if self.always.isVisible():
            self.settings.always_admin = self.always.isChecked()
        self.win.removeEventFilter(self)
        self.hide()
        self.deleteLater()
        if self.on_close:
            self.on_close()

    # ------------------------------------------------------------ posição do destaque e do balão

    def _layout(self):
        self.setGeometry(self.win.rect())
        widgets = [w for w in self.steps[self.index][1]() if w is not None and w.isVisible()]
        rect = QRect()
        for w in widgets:
            r = QRect(w.mapTo(self.win, QPoint(0, 0)), w.size())
            rect = r if rect.isNull() else rect.united(r)
        self.hole = rect.adjusted(-self.PAD, -self.PAD, self.PAD, self.PAD) if not rect.isNull() else QRect()
        bw = min(440, self.width() - 32)
        self.bubble.setFixedWidth(bw)
        self.bubble.adjustSize()
        bh = self.bubble.height()
        W, H, m = self.width(), self.height(), 16
        if self.hole.isNull():
            x, y = (W - bw) // 2, (H - bh) // 2
        else:
            h = self.hole
            # Posições candidatas (ao lado, abaixo, acima e nos cantos): fica a que menos cobre o destaque
            candidates = [(h.right() + m, h.top()), (h.left() - m - bw, h.top()), (h.left(), h.bottom() + m),
                          (h.left(), h.top() - m - bh), (W - bw - m, H - bh - m), (m, H - bh - m),
                          (W - bw - m, m), (m, m)]
            best = None
            for cx, cy in candidates:
                cx, cy = max(m, min(cx, W - bw - m)), max(m, min(cy, H - bh - m))
                inter = QRect(cx, cy, bw, bh).intersected(h)
                cover = inter.width() * inter.height()
                if best is None or cover < best[0]:
                    best = (cover, cx, cy)
            _, x, y = best
        x = max(m, min(x, W - bw - m))
        y = max(m, min(y, H - bh - m))
        self.bubble.move(x, y)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shade = QPainterPath()
        shade.addRect(QRectF(self.rect()))
        if not self.hole.isNull():
            hole = QPainterPath()
            hole.addRoundedRect(QRectF(self.hole), 10, 10)
            shade = shade.subtracted(hole)
        p.fillPath(shade, QColor(0, 0, 0, 165))
        if not self.hole.isNull():
            p.setPen(QPen(QColor(theme.current["accent"]), 2))
            p.drawRoundedRect(QRectF(self.hole), 10, 10)

    # ------------------------------------------------------------ eventos

    def eventFilter(self, obj, event):
        if obj is self.win and event.type() in (QEvent.Resize, QEvent.LayoutRequest):
            self._layout()
        return False

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter):
            self.go(self.index + 1)
        elif e.key() == Qt.Key_Left:
            self.go(self.index - 1)
        elif e.key() == Qt.Key_Escape:
            self.finish()

    def mousePressEvent(self, e):
        e.accept()  # cliques fora do balão não mexem no programa durante o tour
