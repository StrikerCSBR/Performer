"""Aba Inicialização: o que abre junto com o Windows, com ativar/desativar reversível."""
import os

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
    QPushButton, QSizePolicy, QTableView, QWidget,
)

from performer import APP_NAME
from performer.core import admin, alerts
from performer.core import programs as prog
from performer.core import startup as st
from performer.core.i18n import tr
from performer.core.tasks import run_async
from performer.ui import icons, theme
from performer.ui.flow import FlowLayout
from performer.ui.pages import BasePage
from performer.ui.programs_page import fixed_rows, fold

COLUMNS = ("name", "state", "advice", "source", "command")
ADVICE_ORDER = {"disable": 0, "optional": 1, "keep": 2, "kept": 3}
ADVICE_COLOR = {"disable": "ok", "optional": "warn", "keep": "muted", "kept": "text"}


class StartupModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.items: list[st.StartupItem] = []
        self.ignored: dict = {}  # recomendações que a pessoa decidiu ignorar (Manter ativo)
        self._icons = icons.loader()
        self._icons.loaded.connect(self._icons_loaded)

    def _icons_loaded(self):
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, 0), [Qt.DecorationRole])

    def set_items(self, items):
        self.beginResetModel()
        self.items = items
        self.ignored = alerts._prefs().ignored
        self.endResetModel()

    def refresh_row(self, row):
        self.dataChanged.emit(self.index(row, 0), self.index(row, len(COLUMNS) - 1))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(f"start.col.{COLUMNS[section]}")
        return None

    def _icon(self, it):
        path = it.exe if it.exe and os.path.isfile(it.exe) else (it.command if it.source.endswith("folder") else "")
        return self._icons.get(path, "computer")

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        it = self.items[index.row()]
        col = COLUMNS[index.column()]
        adv = st.effective_advice(it, self.ignored)
        if role == Qt.DisplayRole:
            # Já desativado: a recomendação de desativar não se aplica mais
            advice_text = "—" if (not it.enabled and adv != "keep") else tr(f"start.advice.{adv}")
            return {"name": it.label, "state": tr("start.on") if it.enabled else tr("start.off"),
                    "advice": advice_text, "source": tr(f"start.src.{it.source}"),
                    "command": it.command}[col]
        if role == Qt.UserRole:
            return {"name": fold(it.label), "state": 0 if it.enabled else 1, "advice": ADVICE_ORDER[adv],
                    "source": it.source, "command": it.command.lower()}[col]
        if role == Qt.ForegroundRole:
            if col == "state":
                return QColor(theme.current["text" if it.enabled else "muted"])
            if col == "advice":
                return QColor(theme.current[ADVICE_COLOR[adv]])
        if role == Qt.DecorationRole and col == "name":
            return self._icon(it)
        if role == Qt.ToolTipRole:
            if col == "advice":
                return tr(f"start.advice.{adv}.tip")
            return it.command
        return None


class StartupPage(BasePage):
    def __init__(self, on_elevate):
        super().__init__("startup")
        self.loaded = False
        self.on_elevate = on_elevate

        self.banner = QFrame(objectName="banner")
        blay = QHBoxLayout(self.banner)
        blay.setContentsMargins(14, 10, 10, 10)
        self.banner_text = QLabel(wordWrap=True)
        self.bulk_btn = QPushButton()
        self.bulk_btn.clicked.connect(self._disable_recommended)
        blay.addWidget(self.banner_text, 1)
        blay.addWidget(self.bulk_btn)
        self.body.addWidget(self.banner)
        self.body.addSpacing(8)

        self.model = StartupModel()
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.UserRole)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        fixed_rows(self.table)
        header = self.table.horizontalHeader()
        for i, key in enumerate(COLUMNS):
            header.setSectionResizeMode(i, QHeaderView.Stretch if key == "command" else QHeaderView.Interactive)
        for key, width in (("name", 240), ("state", 100), ("advice", 170), ("source", 170)):
            header.resizeSection(COLUMNS.index(key), width)
        self.body.addWidget(self.table, 1)

        foot = QHBoxLayout()
        self.status = QLabel(objectName="muted", wordWrap=True)
        self.status.setMinimumWidth(80)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.elevate_btn = QPushButton()
        self.elevate_btn.clicked.connect(self.on_elevate)
        self.refresh_btn = QPushButton()
        self.refresh_btn.clicked.connect(self.reload)
        self.toggle_btn = QPushButton(objectName="primary")
        self.toggle_btn.clicked.connect(self._toggle_selected)
        self.keep_btn = QPushButton()
        self.keep_btn.clicked.connect(self._toggle_keep)
        foot.addWidget(self.status, 1)
        # Botões quebram para a linha de baixo quando a janela é estreita (sem rolagem lateral)
        actions = QWidget()
        flow = FlowLayout(actions, spacing=6)
        for b in (self.elevate_btn, self.refresh_btn, self.keep_btn, self.toggle_btn):
            flow.addWidget(b)
        actions.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        foot.addWidget(actions, 0)
        self.body.addSpacing(8)
        self.body.addLayout(foot)

        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self.table.doubleClicked.connect(self._toggle_selected)
        self._retranslate()
        self._update_buttons()

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            self.reload()

    def reload(self):
        self.busy(True)
        self.refresh_btn.setEnabled(False)

        def load():
            names = {p.ident.split("_")[0]: p.name for p in prog.list_programs() if p.kind == "store"}
            return st.list_items(names)

        run_async(load, on_done=self._loaded, on_error=self._failed)

    def _loaded(self, items):
        self.busy(False)
        self.refresh_btn.setEnabled(True)
        self.model.set_items(items)
        self._update_summary()
        self._update_buttons()

    def _failed(self, exc):
        self.busy(False)
        self.refresh_btn.setEnabled(True)
        self.status.setText(tr("hw.error", e=exc))

    def _update_summary(self):
        items = self.model.items
        on = [i for i in items if i.enabled]
        rec = [i for i in on if st.effective_advice(i, self.model.ignored) == "disable" and i.can_toggle]
        self.status.setText(tr("start.count", on=len(on), total=len(items)))
        names = ", ".join(i.label for i in rec)
        self.banner_text.setText(tr("start.banner.which", n=len(rec), names=names) if rec else tr("start.banner.none"))
        self.bulk_btn.setVisible(bool(rec))
        needs_admin = any(i.needs_admin for i in items) and not admin.is_admin()
        self.elevate_btn.setVisible(needs_admin)

    def selected(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None, -1
        row = self.proxy.mapToSource(rows[0]).row()
        return self.model.items[row], row

    def _update_buttons(self):
        it, _ = self.selected()
        self.toggle_btn.setText(tr("start.disable") if (not it or it.enabled) else tr("start.enable"))
        self.toggle_btn.setEnabled(bool(it and it.can_toggle))
        adv = st.effective_advice(it, self.model.ignored) if it else None
        self.keep_btn.setText(tr("start.unkeep") if adv == "kept" else tr("start.keep"))
        self.keep_btn.setToolTip(tr("start.keep.tip"))
        self.keep_btn.setEnabled(adv in ("disable", "optional", "kept"))

    def _toggle_keep(self):
        """Manter ativo = ignorar a recomendação de desativar (sai do aviso e da contagem do Início)."""
        it, row = self.selected()
        if not it:
            return
        key = st.kept_key(it)
        if key in self.model.ignored:
            alerts.unignore(key)
        else:
            alerts.ignore(key, "keep")
        self.model.ignored = alerts._prefs().ignored
        self.model.refresh_row(row)
        self._update_summary()
        self._update_buttons()

    def _apply(self, it, row, enabled) -> bool:
        try:
            st.set_enabled(it, enabled)
        except PermissionError as exc:
            QMessageBox.information(self, APP_NAME, tr("start.need_admin") if str(exc) == "admin" else tr("start.store_locked"))
            return False
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, tr("hw.error", e=exc))
            return False
        self.model.refresh_row(row)
        return True

    def _toggle_selected(self, *_):
        it, row = self.selected()
        if not it or not it.can_toggle:
            return
        enable = not it.enabled
        msg = tr("start.confirm.enable" if enable else "start.confirm.disable", name=it.label)
        if QMessageBox.question(self, APP_NAME, msg + "\n\n" + tr("start.confirm.note")) != QMessageBox.Yes:
            return
        if self._apply(it, row, enable):
            self._update_summary()
            self._update_buttons()

    def _disable_recommended(self):
        targets = [(i, r) for r, i in enumerate(self.model.items)
                   if i.enabled and i.can_toggle and st.effective_advice(i, self.model.ignored) == "disable"]
        if not targets:
            return
        names = "\n".join(f"• {i.label}" for i, _ in targets)
        if QMessageBox.question(self, APP_NAME, tr("start.bulk.confirm") + "\n\n" + names + "\n\n" +
                                tr("start.confirm.note")) != QMessageBox.Yes:
            return
        failed = [i.label for i, r in targets if not self._apply(i, r, False)]
        self._update_summary()
        self._update_buttons()
        if failed:
            QMessageBox.information(self, APP_NAME, tr("start.bulk.failed", names=", ".join(failed)))

    def retranslate(self):
        self.bulk_btn.setText(tr("start.bulk"))
        self.refresh_btn.setText(tr("prog.refresh"))
        self.elevate_btn.setText(tr("btn.elevate"))
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(COLUMNS) - 1)
        if self.model.items:
            self.model.dataChanged.emit(self.model.index(0, 0),
                                        self.model.index(len(self.model.items) - 1, len(COLUMNS) - 1))
            self._update_summary()
        self._update_buttons()
