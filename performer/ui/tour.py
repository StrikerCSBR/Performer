"""Tour da primeira abertura: 4 telas curtas explicando o Performer."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from performer.core import admin
from performer.core.i18n import tr

STEPS = ("welcome", "tabs", "safety", "permission")


class TourDialog(QDialog):
    def __init__(self, parent, settings):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle(tr("tour.title"))
        self.setMinimumSize(620, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 20)
        self.stack = QStackedWidget()
        self.always = None
        for step in STEPS:
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.setSpacing(12)
            icon = QLabel(tr(f"tour.{step}.icon"))
            icon.setStyleSheet("font-size: 30pt;")
            title = QLabel(tr(f"tour.{step}.title"), objectName="pageTitle", wordWrap=True)
            text = QLabel(tr(f"tour.{step}.text"), wordWrap=True)
            text.setTextFormat(Qt.RichText)
            for w in (icon, title, text):
                pl.addWidget(w)
            if step == "permission" and not admin.is_admin():
                self.always = QCheckBox(tr("set.always_admin"))
                self.always.setChecked(True)
                pl.addWidget(self.always)
            pl.addStretch(1)
            self.stack.addWidget(page)
        lay.addWidget(self.stack, 1)
        foot = QHBoxLayout()
        self.dots = QLabel(objectName="muted")
        self.back = QPushButton(tr("tour.back"))
        self.next = QPushButton(objectName="primary")
        self.skip = QPushButton(tr("tour.skip"))
        self.back.clicked.connect(lambda: self._go(-1))
        self.next.clicked.connect(lambda: self._go(1))
        self.skip.clicked.connect(self.accept)
        foot.addWidget(self.dots)
        foot.addStretch(1)
        foot.addWidget(self.skip)
        foot.addWidget(self.back)
        foot.addWidget(self.next)
        lay.addLayout(foot)
        self._go(0)

    def _go(self, delta):
        i = self.stack.currentIndex() + delta
        if i >= self.stack.count():
            self.accept()
            return
        self.stack.setCurrentIndex(max(0, i))
        i = self.stack.currentIndex()
        last = i == self.stack.count() - 1
        self.back.setVisible(i > 0)
        self.skip.setVisible(not last)
        self.next.setText(tr("tour.start") if last else tr("tour.next"))
        self.dots.setText("  ".join("●" if n == i else "○" for n in range(self.stack.count())))

    def accept(self):
        self.settings.tour_done = True
        if self.always is not None:
            self.settings.always_admin = self.always.isChecked()
        super().accept()
