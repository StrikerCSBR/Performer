"""Janela principal: menu lateral, faixa de atualização e área de páginas."""
from pathlib import Path

from PySide6.QtCore import QObject, QSize, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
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
from performer.ui.home_page import HomePage
from performer.ui.overlay import HotkeyFilter, OverlayDialog, OverlayWindow, register_hotkey, unregister_hotkey
from performer.ui.modes_page import ModesPage
from performer.ui.monitor_page import MonitorPage
from performer.ui.pages import SettingsPage
from performer.ui.programs_page import ProgramsPage
from performer.ui.startup_page import StartupPage
from performer.ui.ux import install_interaction, polish_tree, toast

ICON = Path(__file__).resolve().parent.parent / "assets" / "icon.ico"
PAGES = ("home", "programs", "modes", "health", "hardware", "startup", "monitor", "cleanup")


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
        self.setMinimumSize(720, 480)
        if settings.geometry is not None:
            self.restoreGeometry(settings.geometry)  # volta do tamanho e lugar em que estava
        self.fit_to_screen()
        # Monitor compacto (overlay) e o atalho global Ctrl+Shift+O
        # Monitor compacto: criado só quando for usado (criar na abertura custava ~0,8 s para todos)
        self._overlay = None
        self._hotkey = HotkeyFilter(lambda: self.overlay.toggle())
        self._hotkey_on = False

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(root)

        # --- Menu lateral ---
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(230)
        self.sidebar = sidebar
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 20, 14, 16)
        side.setSpacing(2)
        side.addWidget(QLabel("StrikerCSBR", objectName="brand"))
        side.addWidget(QLabel("PERFORMER", objectName="brandSub"))
        side.addSpacing(20)

        self.nav = QListWidget(objectName="nav")
        self.nav.setIconSize(QSize(18, 18))
        install_interaction(QApplication.instance())
        self.stack = QStackedWidget()
        self.page_keys = []
        factories = {
            "home": lambda: HomePage(navigate=self.navigate, elevate=self._elevate, open_overlay=self.open_overlay,
                                     settings=self.settings),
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
        self.settings_page.tour_requested.connect(self.show_tour)
        from performer.ui import theme as _theme
        _theme.notifier.changed.connect(self.refresh_icons)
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
        # Sempre abre no Início. A janela aparece primeiro e o Início é montado logo em seguida:
        # o programa "abre" mais rápido para quem está olhando.
        self.nav.blockSignals(True)
        self.nav.setCurrentRow(0)
        self.nav.blockSignals(False)
        QTimer.singleShot(0, lambda: self.nav.currentRow() == 0 and self._on_page(0))

        polish_tree(self.centralWidget())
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        self.sidebar.setFixedWidth(230 if w >= 1100 else (190 if w >= 900 else 172))

    def fit_to_screen(self):
        """Ajusta a janela ao monitor: notebook pequeno, escala alta, 4K ou monitor que mudou desde a última
        vez (ex.: notebook desconectado do monitor grande) — a janela sempre cabe e fica visível."""
        screen = (self.screen() or QApplication.primaryScreen())
        if screen is None:
            return
        area = screen.availableGeometry()
        # Folga para a barra de título e barras de tarefas maiores: nunca encosta nas bordas da tela
        max_w, max_h = int(area.width() * 0.96), int(area.height() * 0.9)
        min_w, min_h = min(720, int(max_w * 0.9)), min(480, int(max_h * 0.9))
        self.setMinimumSize(min_w, min_h)
        w = max(min_w, min(self.width(), max_w))
        h = max(min_h, min(self.height(), max_h))
        if (w, h) != (self.width(), self.height()):
            self.resize(w, h)
        frame = self.frameGeometry()
        if not area.intersects(frame) or not area.contains(frame.topLeft()):
            self.move(area.left() + (area.width() - self.width()) // 2,
                      area.top() + (area.height() - self.height()) // 2)

    def navigate(self, key: str, **opts):
        """Vai para uma aba (usado pelos atalhos do Início). opts: filter= para a aba Programas."""
        row = self.page_keys.index(key)
        self.nav.setCurrentRow(row)
        page = self.page(row)
        if opts.get("filter") and hasattr(page, "show_filter"):
            page.show_filter(opts["filter"])

    @property
    def overlay(self) -> OverlayWindow:
        if self._overlay is None:
            self._overlay = OverlayWindow(self.settings)
        return self._overlay

    def open_overlay(self):
        OverlayDialog(self, self.settings, self.overlay).exec()

    def show_tour(self):
        """Tour guiado: destaca cada parte do programa, navegando sozinho pelas abas."""
        from performer.ui.guided_tour import GuidedTour
        if getattr(self, "_tour", None) is not None:
            return
        self._tour = GuidedTour(self, self.settings, on_close=lambda: setattr(self, "_tour", None))
        self._tour.start()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._hotkey_on:
            self._hotkey_on = True
            QApplication.instance().installNativeEventFilter(self._hotkey)
            register_hotkey(int(self.winId()))
            QTimer.singleShot(600, self._warm_next)

    def _warm_next(self):
        """Monta e prepara (aparência + layout) a próxima aba ainda não aberta, uma de cada vez, com
        pausas entre elas: a janela continua respondendo e a 1ª visita a cada aba fica instantânea.
        Só monta a tela — nenhuma aba começa a ler dados antes de ser aberta."""
        for row, key in enumerate(self.page_keys):
            if key in self.factories and type(self.stack.widget(row)) is QWidget:
                page = self.page(row)
                page.resize(self.stack.size())
                page.ensurePolished()
                for child in page.findChildren(QWidget):
                    child.ensurePolished()
                if page.layout():
                    page.layout().activate()
                QTimer.singleShot(120, self._warm_next)
                return

    def _on_page(self, row):
        polish_tree(self.page(row))
        self.stack.setCurrentIndex(row)
        self.settings.last_page = row

    def _change_language(self, lang):
        self.settings.language = lang
        i18n.set_language(lang)

    def refresh_icons(self):
        """Ícones do menu lateral nas cores do tema atual (cinza; claro quando selecionado)."""
        from performer.ui import glyphs, theme
        c = theme.current
        for row, key in enumerate(self.page_keys):
            self.nav.item(row).setIcon(glyphs.icon(key, c["muted"], selected=c["accent_fg"]))
            page = self.stack.widget(row)
            if hasattr(page, "refresh_theme"):
                page.refresh_theme()

    def _retranslate(self):
        for row, key in enumerate(self.page_keys):
            self.nav.item(row).setText(tr(f"nav.{key}"))
        self.refresh_icons()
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
                    toast(self, tr("upd.latest"))

        def failed(exc):
            # 403/429 = o GitHub limitou as consultas por um tempo (a internet está ok)
            busy = getattr(exc, "code", None) in (403, 429)
            key = "upd.busy" if busy else "upd.offline"
            self.settings_page.set_update_status(key)
            if manual:
                toast(self, tr(key), "warn")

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
        self.settings.geometry = self.saveGeometry()
        if self._overlay is not None:
            self._overlay.stop_worker()
            self._overlay.close()
        if self._hotkey_on:
            unregister_hotkey(int(self.winId()))
        super().closeEvent(event)

    def _elevate(self):
        if admin.relaunch_as_admin():
            self.close()
        else:
            QMessageBox.information(self, APP_NAME, tr("elevate.fail"))
