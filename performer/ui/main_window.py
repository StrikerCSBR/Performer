"""Janela principal: menu lateral + área de páginas."""
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import admin
from performer.core.i18n import i18n, tr
from performer.ui.hardware_page import HardwarePage
from performer.ui.cleanup_page import CleanupPage
from performer.ui.health_page import HealthPage
from performer.ui.modes_page import ModesPage
from performer.ui.pages import PlaceholderPage, SettingsPage
from performer.ui.programs_page import ProgramsPage

# (chave, etapa em que a página fica pronta)
PAGES = [
    ("programs", 2),
    ("modes", 4),
    ("health", 5),
    ("hardware", 3),
    ("startup", 6),
    ("monitor", 6),
    ("cleanup", 5),
]


class MainWindow(QMainWindow):
    def __init__(self, settings, on_theme_change):
        super().__init__()
        self.settings = settings
        self.is_admin = admin.is_admin()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 700)
        self.setMinimumSize(860, 560)

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(root)

        # --- Menu lateral ---
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(230)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 20, 14, 16)
        side.setSpacing(2)
        side.addWidget(QLabel("StrikerCSBR", objectName="brand"))
        side.addWidget(QLabel("PERFORMER", objectName="brandSub"))
        side.addSpacing(20)

        self.nav = QListWidget(objectName="nav")
        self.stack = QStackedWidget()
        self.page_keys = []
        for key, stage in PAGES:
            if key == "programs":
                page = ProgramsPage()
            elif key == "hardware":
                page = HardwarePage()
            elif key == "modes":
                page = ModesPage()
            elif key == "health":
                page = HealthPage(on_elevate=self._elevate)
            elif key == "cleanup":
                page = CleanupPage(on_elevate=self._elevate)
            else:
                page = PlaceholderPage(key, stage)
            self._add_page(key, page)
        self.settings_page = SettingsPage(settings)
        self.settings_page.theme_changed.connect(on_theme_change)
        self.settings_page.language_changed.connect(self._change_language)
        self._add_page("settings", self.settings_page)
        side.addWidget(self.nav, 1)

        self.badge = QLabel(objectName="badgeAdmin" if self.is_admin else "badgeUser", wordWrap=True)
        side.addWidget(self.badge)
        self.elevate_btn = QPushButton(objectName="primary")
        self.elevate_btn.clicked.connect(self._elevate)
        self.elevate_btn.setVisible(not self.is_admin)
        side.addSpacing(6)
        side.addWidget(self.elevate_btn)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)

        self.nav.currentRowChanged.connect(self._on_page)
        start = self.settings.last_page
        self.nav.setCurrentRow(start if 0 <= start < self.nav.count() else 0)

        i18n.changed.connect(self._retranslate)
        self._retranslate()

    def _add_page(self, key, widget):
        self.page_keys.append(key)
        self.nav.addItem(QListWidgetItem())
        self.stack.addWidget(widget)

    def _on_page(self, row):
        self.stack.setCurrentIndex(row)
        self.settings.last_page = row

    def _change_language(self, lang):
        self.settings.language = lang
        i18n.set_language(lang)

    def _retranslate(self):
        for row, key in enumerate(self.page_keys):
            self.nav.item(row).setText(tr(f"nav.{key}"))
        if self.is_admin:
            self.badge.setText("● " + tr("status.admin"))
            self.badge.setToolTip("")
        else:
            self.badge.setText("● " + tr("status.user"))
            self.badge.setToolTip(tr("status.user.tip"))
        self.elevate_btn.setText(tr("btn.elevate"))

    def closeEvent(self, event):
        working = [self.stack.widget(i) for i in range(self.stack.count())
                   if getattr(self.stack.widget(i), "is_working", lambda: False)()]
        if working and QMessageBox.question(self, APP_NAME, tr("app.close.working")) != QMessageBox.Yes:
            event.ignore()
            return
        for i in range(self.stack.count()):
            page = self.stack.widget(i)
            if hasattr(page, "shutdown"):
                page.shutdown()
        super().closeEvent(event)

    def _elevate(self):
        if admin.relaunch_as_admin():
            self.close()
        else:
            QMessageBox.information(self, APP_NAME, tr("elevate.fail"))
