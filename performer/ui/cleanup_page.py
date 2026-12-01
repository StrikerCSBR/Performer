"""Aba Limpeza: analisa e remove temporários e caches com confirmação."""
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import admin
from performer.core import cleanup as cl
from performer.core.i18n import tr
from performer.core.tasks import run_async, track
from performer.ui import theme
from performer.ui.pages import BasePage
from performer.ui.ux import toast
from performer.ui.programs_page import human_size


class CleanWorker(QThread):
    category_started = Signal(str)
    category_done = Signal(str, object, int)  # id, bytes liberados, arquivos pulados

    def __init__(self, ids, include_recent):
        super().__init__()
        self.ids = ids
        self.include_recent = include_recent

    def run(self):
        for cid in self.ids:
            self.category_started.emit(cid)
            try:
                freed, skipped = cl.clean(cl.BY_ID[cid], include_recent=self.include_recent)
            except Exception:  # noqa: BLE001
                freed, skipped = 0, 0
            self.category_done.emit(cid, freed, skipped)


class CleanupPage(BasePage):
    def __init__(self, on_elevate):
        super().__init__("cleanup")
        self.scans: dict[str, cl.Scan] = {}
        self.loaded = False
        self.worker = None
        self.freed_total = 0
        self.skipped_total = 0
        self.on_elevate = on_elevate

        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(12)
        scroll.setWidget(inner)
        self.body.addWidget(scroll, 1)

        self.admin_card = QFrame(objectName="banner")
        alay = QHBoxLayout(self.admin_card)
        alay.setContentsMargins(16, 10, 10, 10)
        self.admin_text = QLabel(wordWrap=True)
        self.elevate_btn = QPushButton(objectName="primary")
        self.elevate_btn.clicked.connect(self.on_elevate)
        alay.addWidget(self.admin_text, 1)
        alay.addWidget(self.elevate_btn)
        col.addWidget(self.admin_card)

        # Seleção: a pessoa decide o que apagar; os padrões são só uma sugestão
        sel = QHBoxLayout()
        self.all_btn = QPushButton()
        self.all_btn.clicked.connect(lambda: self._select(all_items=True))
        self.rec_btn = QPushButton()
        self.rec_btn.clicked.connect(lambda: self._select(all_items=False))
        self.recent = QCheckBox()
        self.recent.toggled.connect(self.reload)
        sel.addWidget(self.all_btn)
        sel.addWidget(self.rec_btn)
        sel.addSpacing(16)
        sel.addWidget(self.recent)
        sel.addStretch()
        col.addLayout(sel)

        card = QFrame(objectName="card")
        clay = QVBoxLayout(card)
        clay.setContentsMargins(20, 16, 20, 16)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(4)
        self.grid.setColumnStretch(1, 1)
        self.rows = {}
        for r, cat in enumerate(cl.CATEGORIES):
            box = QCheckBox()
            box.setChecked(cat.default)
            box.toggled.connect(self._update_total)
            name = QLabel()
            name.setStyleSheet("font-weight: 600;")
            desc = QLabel(objectName="muted", wordWrap=True)
            size = QLabel(alignment=Qt.AlignRight | Qt.AlignVCenter)
            size.setMinimumWidth(110)
            self.grid.addWidget(box, r * 2, 0, Qt.AlignTop)
            self.grid.addWidget(name, r * 2, 1)
            self.grid.addWidget(size, r * 2, 2, 2, 1, Qt.AlignTop | Qt.AlignRight)
            self.grid.addWidget(desc, r * 2 + 1, 1)
            self.grid.setRowMinimumHeight(r * 2 + 1, 0)
            self.rows[cat.id] = dict(box=box, name=name, desc=desc, size=size)
        clay.addLayout(self.grid)
        col.addWidget(card)
        col.addStretch()

        foot = QHBoxLayout()
        self.status = QLabel(objectName="muted", wordWrap=True)
        self.rescan_btn = QPushButton()
        self.rescan_btn.clicked.connect(self.reload)
        self.clean_btn = QPushButton(objectName="primary")
        self.clean_btn.clicked.connect(self._clean)
        foot.addWidget(self.status, 1)
        foot.addWidget(self.rescan_btn)
        foot.addWidget(self.clean_btn)
        self.body.addSpacing(8)
        self.body.addLayout(foot)

        self._retranslate()

    # ------------------------------------------------------------ análise

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            self.reload()

    def reload(self):
        self.busy(True)
        self.rescan_btn.setEnabled(False)
        self.clean_btn.setEnabled(False)
        self.status.setText(tr("clean.scanning"))
        for w in self.rows.values():
            w["size"].setText("…")
        run_async(cl.scan_all, self.recent.isChecked(), on_done=self._scanned, on_error=self._scan_failed)

    def _scanned(self, scans):
        self.busy(False)
        self.rescan_btn.setEnabled(True)
        self.scans = scans
        self._render()

    def _scan_failed(self, exc):
        self.busy(False)
        self.rescan_btn.setEnabled(True)
        self.status.setText(tr("hw.error", e=exc))

    def _render(self):
        for cid, w in self.rows.items():
            s = self.scans.get(cid)
            if not s:
                continue
            ok = s.available and s.size > 0
            w["box"].setEnabled(ok)
            if s.reason == "admin":
                w["size"].setText(tr("clean.needs_admin"))
                w["size"].setStyleSheet(f"color: {theme.current['muted']};")
            elif s.reason.startswith("running:"):
                w["size"].setText(human_size(s.size))
                w["size"].setStyleSheet(f"color: {theme.current['warn']};")
                w["size"].setToolTip(tr("clean.close_first", names=s.reason.split(":", 1)[1]))
            else:
                w["size"].setText(human_size(s.size) if s.size else tr("clean.empty"))
                w["size"].setStyleSheet("")
                w["size"].setToolTip("")
            extra = ""
            if s.reason.startswith("running:"):
                extra = "<br><span style='color:%s'>%s</span>" % (
                    theme.current["warn"], tr("clean.close_first", names=s.reason.split(":", 1)[1]))
            w["desc"].setText(tr(f"clean.{cid}.desc") + extra)
        needs_admin = any(s.reason == "admin" for s in self.scans.values())
        self.admin_card.setVisible(needs_admin and not admin.is_admin())
        self._update_total()

    def _select(self, all_items: bool):
        for cat in cl.CATEGORIES:
            self.rows[cat.id]["box"].setChecked(True if all_items else cat.default)

    def _selected(self):
        return [cid for cid, w in self.rows.items()
                if w["box"].isChecked() and w["box"].isEnabled() and self.scans.get(cid)]

    def _update_total(self):
        if not self.scans:
            return
        ids = self._selected()
        total = sum(self.scans[c].size for c in ids)
        self.status.setText(tr("clean.total", size=human_size(total), n=len(ids)))
        self.clean_btn.setEnabled(bool(ids) and not self.is_working())

    # ------------------------------------------------------------ limpeza

    def _clean(self):
        ids = self._selected()
        if not ids:
            return
        lines = [f"• {tr(f'clean.{c}')} — {human_size(self.scans[c].size)}" for c in ids]
        warnings = []
        if "recycle" in ids:
            warnings.append(tr("clean.warn.recycle"))
        if "shaders" in ids:
            warnings.append(tr("clean.warn.shaders"))
        if self.recent.isChecked():
            warnings.append(tr("clean.warn.recent"))
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Warning if warnings else QMessageBox.Question)
        box.setText(tr("clean.confirm.title", size=human_size(sum(self.scans[c].size for c in ids))))
        box.setInformativeText("\n".join(lines + ([""] + warnings if warnings else []) + ["", tr("clean.confirm.note")]))
        yes = box.addButton(tr("clean.btn"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self.freed_total = self.skipped_total = 0
        self.busy(True)
        self.clean_btn.setEnabled(False)
        self.rescan_btn.setEnabled(False)
        self.worker = CleanWorker(ids, self.recent.isChecked())
        self.worker.category_started.connect(lambda c: self.status.setText(tr("clean.running", item=tr(f"clean.{c}"))))
        self.worker.category_done.connect(self._category_done)
        self.worker.finished.connect(self._finished)
        track(self.worker).start()

    def _category_done(self, cid, freed, skipped):
        self.freed_total += freed
        self.skipped_total += skipped
        self.rows[cid]["size"].setText("✓ " + human_size(freed))
        self.rows[cid]["size"].setStyleSheet(f"color: {theme.current['ok']};")

    def _finished(self):
        self.busy(False)
        msg = tr("clean.done", size=human_size(self.freed_total))
        if self.skipped_total:
            msg += "\n\n" + tr("clean.skipped", n=self.skipped_total)
            QMessageBox.information(self, APP_NAME, msg)
        else:
            toast(self, msg)
        self.reload()

    def is_working(self) -> bool:
        return bool(self.worker and self.worker.isRunning())

    # ------------------------------------------------------------ idioma

    def retranslate(self):
        for cid, w in self.rows.items():
            w["name"].setText(tr(f"clean.{cid}"))
            w["desc"].setText(tr(f"clean.{cid}.desc"))
        self.admin_text.setText(tr("clean.admin.note"))
        self.elevate_btn.setText(tr("btn.elevate"))
        self.rescan_btn.setText(tr("clean.rescan"))
        self.all_btn.setText(tr("clean.select.all"))
        self.rec_btn.setText(tr("clean.select.recommended"))
        self.recent.setText(tr("clean.recent"))
        self.recent.setToolTip(tr("clean.recent.tip"))
        self.clean_btn.setText(tr("clean.btn"))
        if self.scans:
            self._render()
