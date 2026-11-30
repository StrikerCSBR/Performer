"""Janelas da desinstalação em lote: confirmação (o que vai sair) e restos encontrados depois."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from performer.core import admin
from performer.core import leftovers as lo
from performer.core import programs as prog
from performer.core.i18n import i18n, tr
from performer.ui import theme


def _human(n: int) -> str:
    from performer.ui.programs_page import human_size
    return human_size(n)


class ConfirmUninstallDialog(QDialog):
    """Mostra tudo o que será desinstalado, com avisos, antes de começar."""

    def __init__(self, parent, items: list[prog.Program]):
        super().__init__(parent)
        # Os que podem reiniciar o PC vão por último, para não interromper a fila
        self.items = sorted(items, key=lambda p: p.restarts_pc)
        self.setWindowTitle(tr("prog.batch.title", n=len(items)))
        self.setMinimumSize(640, 520)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        head = QLabel(tr("prog.batch.head", n=len(items)), objectName="cardTitle", wordWrap=True)
        lay.addWidget(head)

        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setFocusPolicy(Qt.NoFocus)
        warn = theme.current["warn"]
        for p in self.items:
            flags = []
            if p.broken:
                flags.append("🧹 " + tr("prog.batch.flag.broken"))
            elif p.can_quick:
                flags.append("⚡ " + tr("prog.batch.flag.quick"))
            if p.restarts_pc:
                flags.append("⟳ " + tr("prog.batch.flag.restarts"))
            if p.sensitive:
                flags.append("⚠ " + tr("prog.batch.flag.sensitive"))
            text = p.name + (f"   ·   {'   '.join(flags)}" if flags else "")
            it = QListWidgetItem(text)
            it.setToolTip(f"{p.publisher or '—'} · {p.version or '—'}\n{p.advice.reason(i18n.lang)}\n\n"
                          f"{prog.uninstall_preview(p, quick=True)}")
            if p.sensitive:
                it.setForeground(QColor(warn))
            self.list.addItem(it)
        lay.addWidget(self.list, 1)

        if any(p.sensitive for p in self.items):
            lay.addWidget(QLabel("⚠ " + tr("prog.batch.sensitive"), wordWrap=True))
        if any(p.restarts_pc for p in self.items):
            lay.addWidget(QLabel("⟳ " + tr("prog.batch.restarts"), wordWrap=True))

        self.quick = QCheckBox(tr("prog.batch.quick"))
        self.quick.setChecked(True)
        self.quick.setToolTip(tr("prog.batch.quick.tip"))
        n_quick = sum(1 for p in self.items if p.can_quick and not p.broken)
        self.quick.setEnabled(n_quick > 0)
        quick_note = QLabel(tr("prog.batch.quick.note", n=n_quick, total=len(self.items)),
                            objectName="muted", wordWrap=True)
        self.scan = QCheckBox(tr("prog.batch.scan"))
        self.scan.setChecked(True)
        scan_note = QLabel(tr("prog.batch.scan.note"), objectName="muted", wordWrap=True)
        for w in (self.quick, quick_note, self.scan, scan_note):
            lay.addWidget(w)

        machine = any(p.scope == "machine" and p.kind == "desktop" for p in self.items)
        self.elevate_wanted = False
        if machine and not admin.is_admin():
            row = QHBoxLayout()
            row.addWidget(QLabel("🛡 " + tr("prog.batch.admin"), wordWrap=True), 1)
            elevate = QPushButton(tr("btn.elevate"))
            elevate.clicked.connect(self._elevate)
            row.addWidget(elevate)
            lay.addLayout(row)

        # Comandos exatos, para quem quiser conferir
        self.cmds = QPlainTextEdit(readOnly=True)
        self.cmds.setVisible(False)
        self.cmds.setMaximumHeight(130)
        self._fill_commands()
        self.quick.toggled.connect(self._fill_commands)
        show_cmds = QPushButton(tr("prog.batch.cmds"))
        show_cmds.setCheckable(True)
        show_cmds.toggled.connect(self.cmds.setVisible)

        buttons = QDialogButtonBox()
        go = buttons.addButton(tr("prog.batch.go", n=len(items)), QDialogButtonBox.AcceptRole)
        go.setObjectName("primary")
        buttons.addButton(tr("common.cancel"), QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        foot = QHBoxLayout()
        foot.addWidget(show_cmds)
        foot.addStretch(1)
        foot.addWidget(buttons)
        lay.addWidget(self.cmds)
        lay.addLayout(foot)

    def _fill_commands(self):
        quick = self.quick.isChecked()
        lines = []
        for p in self.items:
            cmd = tr("prog.batch.cmd.broken") if p.broken else prog.uninstall_preview(p, quick=quick)
            lines.append(f"{p.name}\n    {cmd}")
        self.cmds.setPlainText("\n".join(lines))

    def _elevate(self):
        self.elevate_wanted = True
        self.reject()


KIND_ICON = {"folder": "📁", "shortcut": "🔗", "registry": "🗝"}


class LeftoversDialog(QDialog):
    """Restos encontrados: a pessoa escolhe o que sai. Os 'prováveis' vêm desmarcados."""

    def __init__(self, parent, items: list[lo.Leftover]):
        super().__init__(parent)
        self.items = items
        self.setWindowTitle(tr("prog.left.title"))
        self.setMinimumSize(860, 560)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(QLabel(tr("prog.left.head", n=len(items)), objectName="cardTitle", wordWrap=True))
        lay.addWidget(QLabel(tr("prog.left.note"), objectName="muted", wordWrap=True))

        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([tr("prog.left.col.item"), tr("prog.left.col.kind"), tr("prog.left.col.size")])
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QTreeWidget.NoSelection)
        self.tree.setFocusPolicy(Qt.NoFocus)
        self.tree.setAlternatingRowColors(True)
        h = self.tree.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Fixed)
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        h.resizeSection(1, 190)
        h.resizeSection(2, 90)
        self._rows: list[tuple[QTreeWidgetItem, lo.Leftover]] = []
        groups: dict[str, QTreeWidgetItem] = {}
        muted = theme.current["muted"]
        for item in items:
            top = groups.get(item.owner)
            if top is None:
                top = QTreeWidgetItem([item.owner, "", ""])
                top.setFlags(top.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
                f = top.font(0)
                f.setBold(True)
                top.setFont(0, f)
                groups[item.owner] = top
                self.tree.addTopLevelItem(top)
            kind = tr(f"prog.left.kind.{item.kind}")
            if not item.sure:
                kind += " · " + tr("prog.left.maybe")
            row = QTreeWidgetItem([f"{KIND_ICON[item.kind]}  {item.path}", kind,
                                   _human(item.size) if item.kind != "registry" else ""])
            row.setTextAlignment(2, int(Qt.AlignRight | Qt.AlignVCenter))
            row.setToolTip(0, item.path)
            if item.blocked:
                row.setFlags(row.flags() & ~Qt.ItemIsUserCheckable & ~Qt.ItemIsEnabled)
                reason = tr("prog.left.in_use") if item.in_use else tr("prog.left.need_admin")
                row.setText(1, reason)
                row.setToolTip(1, reason)
                row.setCheckState(0, Qt.Unchecked)
            else:
                row.setFlags(row.flags() | Qt.ItemIsUserCheckable)
                row.setCheckState(0, Qt.Checked if item.sure else Qt.Unchecked)
            if not item.sure:
                row.setForeground(1, QColor(muted))
            top.addChild(row)
            self._rows.append((row, item))
        self.tree.expandAll()
        self.tree.itemChanged.connect(self._update_total)
        lay.addWidget(self.tree, 1)

        if any(i.needs_admin and not i.in_use for i in items) and not admin.is_admin():
            lay.addWidget(QLabel("🛡 " + tr("prog.left.admin_hint"), wordWrap=True))

        foot = QHBoxLayout()
        all_btn, none_btn = QPushButton(tr("clean.select.all")), QPushButton(tr("prog.left.none"))
        all_btn.clicked.connect(lambda: self._set_all(True))
        none_btn.clicked.connect(lambda: self._set_all(False))
        self.total = QLabel(objectName="muted")
        self.remove_btn = QPushButton(objectName="primary")
        self.remove_btn.clicked.connect(self.accept)
        keep = QPushButton(tr("prog.left.keep"))
        keep.clicked.connect(self.reject)
        foot.addWidget(all_btn)
        foot.addWidget(none_btn)
        foot.addWidget(self.total, 1)
        foot.addWidget(keep)
        foot.addWidget(self.remove_btn)
        lay.addLayout(foot)
        self._update_total()

    def _set_all(self, on: bool):
        self.tree.blockSignals(True)
        for row, item in self._rows:
            if not item.blocked:
                row.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self._update_total()

    def chosen(self) -> list[lo.Leftover]:
        return [item for row, item in self._rows if not item.blocked and row.checkState(0) == Qt.Checked]

    def _update_total(self, *_):
        chosen = self.chosen()
        size = sum(i.size for i in chosen)
        self.total.setText(tr("prog.left.total", n=len(chosen), size=_human(size)))
        self.remove_btn.setText(tr("prog.left.remove", n=len(chosen)))
        self.remove_btn.setEnabled(bool(chosen))


class ResultsDialog(QDialog):
    """Resumo do lote: o que saiu, o que ficou e por quê."""

    def __init__(self, parent, lines: list[str], extra: str = ""):
        super().__init__(parent)
        self.setWindowTitle(tr("prog.result.title"))
        self.setMinimumSize(560, 360)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("prog.result.title"), objectName="cardTitle"))
        text = QPlainTextEdit(readOnly=True)
        text.setPlainText("\n".join(lines))
        lay.addWidget(text, 1)
        if extra:
            lay.addWidget(QLabel(extra, objectName="muted", wordWrap=True))
        ok = QDialogButtonBox(QDialogButtonBox.Ok)
        ok.accepted.connect(self.accept)
        lay.addWidget(ok)
