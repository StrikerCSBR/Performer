"""Janela principal: menu lateral, faixa de atualização e área de páginas."""
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import admin, updater
from performer.core.i18n import i18n, tr
from performer.core.tasks import run_async
from performer.ui.cleanup_page import CleanupPage
from performer.ui.hardware_page import HardwarePage
from performer.ui.health_page import HealthPage
from performer.ui.modes_page import ModesPage
from performer.ui.monitor_page import MonitorPage
from performer.ui.pages import SettingsPage
from performer.ui.programs_page import ProgramsPage
from performer.ui.startup_page import StartupPage

ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"
PAGES = ("programs", "modes", "health", "hardware", "startup", "monitor", "cleanup")


class _Relay(QObject):
    """Leva o andamento do download (thread de fundo) para a tela com segurança."""
    value = Signal(int)


class MainWindow(QMainWindow):
    def __init__(self, settings, on_theme_change):
        super().__init__()
        self.settings = settings
        self.is_admin = admin.is_admin()
        self.update_info = None
        self.setWindowTitle(APP_NAME)
        if ICON.exists():
            self.setWindowIcon(QIcon(str(ICON)))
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
        factories = {
            "programs": ProgramsPage,
            "modes": ModesPage,
            "health": lambda: HealthPage(on_elevate=self._elevate),
            "hardware": HardwarePage,
            "startup": lambda: StartupPage(on_elevate=self._elevate),
            "monitor": MonitorPage,
            "cleanup": lambda: CleanupPage(on_elevate=self._elevate),
        }
        # Abas são montadas só quando abertas pela primeira vez (abre mais rápido e usa menos memória)
        self.factories = factories
        for key in PAGES:
            self._add_page(key, QWidget())
        self.settings_page = SettingsPage(settings)
        self.settings_page.theme_changed.connect(on_theme_change)
        self.settings_page.language_changed.connect(self._change_language)
        self.settings_page.check_updates.connect(lambda: self._check_updates(manual=True))
        self._add_page("settings", self.settings_page)
        side.addWidget(self.nav, 1)

        self.badge = QLabel(objectName="badgeAdmin" if self.is_admin else "badgeUser", wordWrap=True)
        side.addWidget(self.badge)
        self.elevate_btn = QPushButton(objectName="primary")
        self.elevate_btn.clicked.connect(self._elevate)
        self.elevate_btn.setVisible(not self.is_admin)
        side.addSpacing(6)
        side.addWidget(self.elevate_btn)

        # --- Área da direita: faixa de atualização + páginas ---
        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(0)
        self.update_bar = QFrame(objectName="updateBar")
        ulay = QHBoxLayout(self.update_bar)
        ulay.setContentsMargins(24, 8, 16, 8)
        self.update_text = QLabel(wordWrap=True)
        self.update_progress = QProgressBar(textVisible=True)
        self.update_progress.setFixedWidth(180)
        self.update_progress.hide()
        self._relay = _Relay()
        self._relay.value.connect(self.update_progress.setValue)
        self.update_btn = QPushButton(objectName="primary")
        self.update_btn.clicked.connect(self._install_update)
        self.later_btn = QPushButton()
        self.later_btn.clicked.connect(self.update_bar.hide)
        ulay.addWidget(self.update_text, 1)
        ulay.addWidget(self.update_progress)
        ulay.addWidget(self.later_btn)
        ulay.addWidget(self.update_btn)
        self.update_bar.hide()
        rlay.addWidget(self.update_bar)
        rlay.addWidget(self.stack, 1)

        layout.addWidget(sidebar)
        layout.addWidget(right, 1)

        self.nav.currentRowChanged.connect(self._on_page)
        start = self.settings.last_page
        self.nav.setCurrentRow(start if 0 <= start < self.nav.count() else 0)

        i18n.changed.connect(self._retranslate)
        self._retranslate()
        if self.settings.auto_update:
            self._check_updates(manual=False)

    def _add_page(self, key, widget):
        self.page_keys.append(key)
        self.nav.addItem(QListWidgetItem())
        self.stack.addWidget(widget)

    def page(self, row):
        """Devolve a aba (montando-a na primeira vez)."""
        key = self.page_keys[row]
        current = self.stack.widget(row)
        if key in self.factories and type(current) is QWidget:
            built = self.factories[key]()
            self.stack.insertWidget(row, built)
            self.stack.removeWidget(current)
            current.deleteLater()
            current = built
        return current

    def _on_page(self, row):
        self.page(row)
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
        self.later_btn.setText(tr("upd.later"))
        self.update_btn.setText(tr("upd.install"))
        if self.update_info:
            self.update_text.setText(self._available_text())

    # ------------------------------------------------------------ atualizações

    def _available_text(self):
        key = "upd.available" if updater.is_installed() else "upd.available.dev"
        return tr(key, v=self.update_info["version"])

    def _check_updates(self, manual: bool):
        self.settings_page.set_update_status("upd.checking")

        def done(result):
            info = result.get("info")
            if result.get("available"):
                self.update_info = info
                self.update_text.setText(self._available_text())
                self.update_btn.setVisible(updater.is_installed())
                self.update_bar.show()
                self.settings_page.set_update_status("upd.status.new", v=info["version"])
            else:
                self.settings_page.set_update_status("upd.latest")
                if manual:
                    QMessageBox.information(self, APP_NAME, tr("upd.latest"))

        def failed(_exc):
            self.settings_page.set_update_status("upd.offline")
            if manual:
                QMessageBox.information(self, APP_NAME, tr("upd.offline"))

        run_async(updater.check, on_done=done, on_error=failed)

    def _install_update(self):
        info = self.update_info
        if not info or not updater.is_installed():
            return
        if QMessageBox.question(self, APP_NAME, tr("upd.confirm", v=info["version"])) != QMessageBox.Yes:
            return
        self.update_btn.setEnabled(False)
        self.later_btn.setEnabled(False)
        self.update_progress.setValue(0)
        self.update_progress.show()

        def downloaded(path):
            updater.run_installer(path)
            self.close()

        def failed(exc):
            self.update_progress.hide()
            self.update_btn.setEnabled(True)
            self.later_btn.setEnabled(True)
            QMessageBox.warning(self, APP_NAME, tr("upd.failed", e=exc))

        run_async(updater.download, info, on_done=downloaded, on_error=failed,
                  progress=lambda d, t: self._relay.value.emit(int(d * 100 / t)) if t else None)

    # ------------------------------------------------------------ janela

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
