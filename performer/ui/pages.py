"""Páginas do programa. Cada aba real substitui seu PlaceholderPage na etapa correspondente."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout,
    QWidget,
)

from performer import APP_NAME, __version__
from performer.core.i18n import LANG_NAMES, i18n, tr
from performer.core.settings import LANGUAGES, THEMES


class BasePage(QWidget):
    """Cabeçalho padrão (título + descrição) com troca de idioma automática."""

    def __init__(self, key: str):
        super().__init__()
        self.key = key
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(32, 28, 32, 28)
        self.body.setSpacing(6)
        self.title = QLabel(objectName="pageTitle")
        self.desc = QLabel(objectName="muted", wordWrap=True)
        self.body.addWidget(self.title)
        self.body.addWidget(self.desc)
        self.body.addSpacing(8)
        # Barra fina animada: aparece sempre que algo está em andamento nesta aba
        self.busy_bar = QProgressBar(objectName="busyBar", textVisible=False)
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setFixedHeight(4)
        self.busy_bar.setVisible(False)
        self._busy_count = 0
        self.body.addWidget(self.busy_bar)
        self.body.addSpacing(10)
        i18n.changed.connect(self._retranslate)

    def busy(self, on: bool):
        """Liga/desliga o indicador. Aceita várias tarefas ao mesmo tempo (contador)."""
        self._busy_count = max(0, self._busy_count + (1 if on else -1))
        self.busy_bar.setVisible(self._busy_count > 0)

    def _retranslate(self):
        self.title.setText(tr(f"nav.{self.key}"))
        self.desc.setText(tr(f"desc.{self.key}"))
        self.retranslate()

    def retranslate(self):
        """Subclasses atualizam os próprios textos aqui."""


def card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame(objectName="card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(10)
    return frame, layout


class PlaceholderPage(BasePage):
    def __init__(self, key: str, stage: int):
        super().__init__(key)
        self.stage = stage
        frame, lay = card()
        self.soon = QLabel(objectName="muted", alignment=Qt.AlignCenter)
        lay.addWidget(self.soon)
        frame.setMinimumHeight(160)
        self.body.addWidget(frame)
        self.body.addStretch()
        self._retranslate()

    def retranslate(self):
        self.soon.setText(tr("soon", n=self.stage))


class SettingsPage(BasePage):
    theme_changed = Signal(str)
    language_changed = Signal(str)
    check_updates = Signal()

    def __init__(self, settings):
        super().__init__("settings")
        self.settings = settings

        frame, lay = card()
        self.appearance = QLabel(objectName="cardTitle")
        lay.addWidget(self.appearance)
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        self.theme_label, self.lang_label = QLabel(), QLabel()
        self.theme_combo, self.lang_combo = QComboBox(), QComboBox()
        for combo in (self.theme_combo, self.lang_combo):
            combo.setMaximumWidth(280)
        for lang in LANGUAGES:
            self.lang_combo.addItem(LANG_NAMES[lang], lang)
        self.lang_combo.setCurrentIndex(LANGUAGES.index(settings.language))
        form.addRow(self.theme_label, self.theme_combo)
        form.addRow(self.lang_label, self.lang_combo)
        lay.addLayout(form)
        self.body.addWidget(frame)
        self.body.addSpacing(12)

        upd, ulay = card()
        self.upd_title = QLabel(objectName="cardTitle")
        self.auto_update = QCheckBox()
        self.auto_update.setChecked(settings.auto_update)
        self.auto_update.toggled.connect(lambda on: setattr(self.settings, "auto_update", on))
        self.upd_status = QLabel(objectName="muted", wordWrap=True)
        self.upd_btn = QPushButton()
        self.upd_btn.clicked.connect(self.check_updates.emit)
        row = QHBoxLayout()
        row.addWidget(self.upd_status, 1)
        row.addWidget(self.upd_btn)
        ulay.addWidget(self.upd_title)
        ulay.addWidget(self.auto_update)
        ulay.addLayout(row)
        self.body.addWidget(upd)
        self.body.addSpacing(12)

        about, alay = card()
        self.about_title = QLabel(objectName="cardTitle")
        self.version = QLabel(objectName="muted")
        self.principle = QLabel(wordWrap=True)
        for w in (self.about_title, self.version, self.principle):
            alay.addWidget(w)
        self.body.addWidget(about)
        self.body.addStretch()

        self.theme_combo.currentIndexChanged.connect(
            lambda: self.theme_changed.emit(self.theme_combo.currentData()))
        self.lang_combo.currentIndexChanged.connect(
            lambda: self.language_changed.emit(self.lang_combo.currentData()))
        self._retranslate()

    def set_update_status(self, key: str, **kwargs):
        # Guarda a chave (não o texto) para traduzir de novo se o idioma mudar
        self._upd_status = (key, kwargs)
        self.upd_status.setText(tr(key, **kwargs))

    def retranslate(self):
        self.upd_title.setText(tr("upd.title"))
        self.auto_update.setText(tr("upd.auto"))
        self.upd_btn.setText(tr("upd.check"))
        if getattr(self, "_upd_status", None):
            key, kwargs = self._upd_status
            self.upd_status.setText(tr(key, **kwargs))
        self.appearance.setText(tr("set.appearance"))
        self.theme_label.setText(tr("set.theme"))
        self.lang_label.setText(tr("set.language"))
        self.about_title.setText(f"{tr('set.about')} — {APP_NAME}")
        self.version.setText(tr("set.version", v=__version__))
        self.principle.setText(tr("set.principle"))
        # Recria as opções de tema no idioma atual sem disparar mudança
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()
        for theme in THEMES:
            self.theme_combo.addItem(tr(f"set.theme.{theme}"), theme)
        self.theme_combo.setCurrentIndex(THEMES.index(self.settings.theme))
        self.theme_combo.blockSignals(False)
