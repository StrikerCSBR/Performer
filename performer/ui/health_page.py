"""Aba Saúde do sistema: diagnóstico rápido e reparos oficiais do Windows com andamento."""
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import admin, alerts
from performer.core import health as hl
from performer.core.i18n import STRINGS, i18n, tr
from performer.core.tasks import run_async, track
from performer.ui import theme
from performer.ui.disks_card import DisksCard
from performer.ui.pages import BasePage
from performer.ui.ux import mode
from performer.ui.programs_page import human_size

ICON = {"ok": "✓", "warn": "⚠", "bad": "✗", "info": "•"}
COLOR = {"ok": "ok", "warn": "warn", "bad": "accent_fg", "info": "muted"}


def fmt_dt(text: str | None) -> str:
    if not text:
        return "—"
    day, _, clock = text.partition(" ")
    y, m, d = day.split("-")
    return (f"{d}/{m}/{y} {clock}" if i18n.lang == "pt" else f"{day} {clock}").strip()


class RepairWorker(QThread):
    """Roda uma sequência de reparos, um após o outro, informando o andamento."""
    step_started = Signal(str)
    line = Signal(str)
    percent = Signal(float)
    step_done = Signal(str, str)  # passo, resultado (ok/repaired/problem/skipped/error)

    def __init__(self, steps):
        super().__init__()
        self.steps = steps

    def run(self):
        for step in self.steps:
            self.step_started.emit(step)
            try:
                code, out = hl.run_repair(step, self.line.emit, self.percent.emit)
                self.step_done.emit(step, hl.interpret(step, code, out))
            except Exception as exc:  # noqa: BLE001
                self.line.emit(str(exc))
                self.step_done.emit(step, "error")


class HealthPage(BasePage):
    def __init__(self, on_elevate):
        super().__init__("health")
        self.data = None
        self.loaded = False
        self.worker = None
        self.results = {}
        self.on_elevate = on_elevate

        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(12)
        scroll.setWidget(inner)
        self.body.addWidget(scroll, 1)

        # --- Diagnóstico
        self.diag_card = QFrame(objectName="card")
        dlay = QVBoxLayout(self.diag_card)
        dlay.setContentsMargins(20, 18, 20, 18)
        head = QHBoxLayout()
        self.diag_title = QLabel(objectName="cardTitle")
        self.recheck_btn = QPushButton()
        self.recheck_btn.clicked.connect(self.reload)
        head.addWidget(self.diag_title, 1)
        head.addWidget(self.recheck_btn)
        dlay.addLayout(head)
        self.diag_grid = QGridLayout()
        self.diag_grid.setHorizontalSpacing(14)
        self.diag_grid.setVerticalSpacing(8)
        self.diag_grid.setColumnStretch(2, 1)
        dlay.addLayout(self.diag_grid)
        col.addWidget(self.diag_card)

        # --- Discos (SMART e teste de superfície)
        self.disks_card = DisksCard(self.on_elevate)
        col.addWidget(self.disks_card)

        # --- Reparos
        self.rep_card = QFrame(objectName="card")
        rlay = QVBoxLayout(self.rep_card)
        rlay.setContentsMargins(20, 18, 20, 18)
        rlay.setSpacing(10)
        self.rep_title = QLabel(objectName="cardTitle")
        self.rep_desc = QLabel(objectName="muted", wordWrap=True)
        self.admin_note = QLabel(wordWrap=True)
        self.elevate_btn = QPushButton(objectName="primary")
        self.elevate_btn.clicked.connect(self.on_elevate)
        admin_row = QHBoxLayout()
        admin_row.addWidget(self.admin_note, 1)
        admin_row.addWidget(self.elevate_btn)
        self.full_btn = QPushButton(objectName="primary")
        self.full_btn.clicked.connect(lambda: self._start(list(hl.FULL_SEQUENCE)))
        self.step_btns = {}
        row = QHBoxLayout()
        for step in hl.REPAIRS:
            b = QPushButton()
            b.clicked.connect(lambda _=False, s=step: self._start([s]))
            self.step_btns[step] = b
            row.addWidget(b)
        row.addStretch()
        self.step_label = QLabel(wordWrap=True)
        self.progress = QProgressBar(textVisible=True)
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.results_label = QLabel(wordWrap=True)
        self.results_label.setTextFormat(Qt.RichText)
        self.log_btn = QPushButton()
        self.log_btn.setCheckable(True)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setFont(QFont("Consolas", 9))
        self.log.setMaximumBlockCount(2000)
        self.log.setMinimumHeight(180)
        self.log.hide()
        self.log_btn.toggled.connect(self.log.setVisible)
        for w in (self.rep_title, self.rep_desc):
            rlay.addWidget(w)
        rlay.addLayout(admin_row)
        rlay.addWidget(self.full_btn, 0, Qt.AlignLeft)
        rlay.addLayout(row)
        for w in (self.step_label, self.progress, self.results_label):
            rlay.addWidget(w)
        rlay.addWidget(self.log_btn, 0, Qt.AlignLeft)
        rlay.addWidget(self.log)
        col.addWidget(self.rep_card)
        col.addStretch()
        self.step_row = row
        mode.changed.connect(self._apply_mode)
        self._apply_mode()

        self._retranslate()

    # ------------------------------------------------------------ diagnóstico

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            self.reload()
            self.disks_card.ensure_loaded()

    def reload(self):
        self.recheck_btn.setEnabled(False)
        self.busy(True)
        self._fill_diag([("info", tr("health.checking"), "")])
        run_async(hl.quick_check, on_done=self._checked, on_error=self._check_failed)

    def _checked(self, data):
        self.busy(False)
        self.recheck_btn.setEnabled(True)
        self.data = data
        self._render_diag()

    def _check_failed(self, exc):
        self.busy(False)
        self.recheck_btn.setEnabled(True)
        self._fill_diag([("bad", tr("hw.error", e=exc), "")])

    def _fill_diag(self, rows):
        while self.diag_grid.count():
            item = self.diag_grid.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for r, row in enumerate(rows):
            level, title, detail = row[:3]
            action = row[3] if len(row) > 3 else None
            icon = QLabel(ICON[level])
            icon.setStyleSheet(f"color: {theme.current[COLOR[level]]}; font-weight: 700; font-size: 12pt;")
            name = QLabel(f"<b>{title}</b>")
            info = QLabel(detail, objectName="muted", wordWrap=True)
            info.setTextFormat(Qt.RichText)
            self.diag_grid.addWidget(icon, r, 0, Qt.AlignTop)
            self.diag_grid.addWidget(name, r, 1, Qt.AlignTop)
            self.diag_grid.addWidget(info, r, 2)
            if action:
                btn = QPushButton(tr("home.ignore") if action[0] == "ignore" else tr("home.unignore"),
                                  objectName="linkButton")
                btn.setCursor(Qt.PointingHandCursor)
                btn.setToolTip(tr(f"health.{action[0]}.tip"))
                btn.clicked.connect(lambda _=False, a=action: self._ignore_action(a))
                self.diag_grid.addWidget(btn, r, 3, Qt.AlignTop)

    def _render_diag(self):
        d = self.data
        if not d:
            return
        rows = []
        # Desligamentos e telas azuis: "Ignorar" esconde os que já aconteceram; um novo volta a avisar
        events = d.get("Shutdowns") or []
        events = [events] if isinstance(events, dict) else events
        new, old, until = alerts.new_events("health.shutdowns", sorted(e["Time"] for e in events))
        if new:
            n = len(new)
            extra = "<br>" + tr("health.ignored.before", n=old, d=fmt_dt(until)) if old else ""
            rows.append(("warn" if n < 3 else "bad", tr("health.shutdowns", n=n, days=hl.DAYS),
                         tr("health.shutdowns.detail", last=fmt_dt(max(new))) + extra,
                         ("ignore", "health.shutdowns", {"until": max(new)})))
        elif old:
            rows.append(("ok", tr("health.shutdowns.since", d=fmt_dt(until)),
                         tr("health.ignored.n", n=old), ("unignore", "health.shutdowns")))
        else:
            rows.append(("ok", tr("health.shutdowns.none", days=hl.DAYS), ""))
        bsods = d.get("Bsods") or []
        bsods = [bsods] if isinstance(bsods, str) else bsods
        new, old, until = alerts.new_events("health.bsod", sorted(bsods))
        if new:
            rows.append(("bad", tr("health.bsod", n=len(new)), tr("health.bsod.detail", last=fmt_dt(max(new))),
                         ("ignore", "health.bsod", {"until": max(new)})))
        elif old:
            rows.append(("ok", tr("health.bsod.since", d=fmt_dt(until)), tr("health.ignored.n", n=old),
                         ("unignore", "health.bsod")))
        else:
            rows.append(("ok", tr("health.bsod.none"), ""))
        whea = d.get("Whea") or 0
        if whea and alerts.over("health.whea", whea):
            rows.append(("bad", tr("health.whea", n=whea), tr("health.whea.detail"),
                         ("ignore", "health.whea", {"count": whea})))
        elif whea:
            rows.append(("ok", tr("health.whea.ignored", n=whea), "", ("unignore", "health.whea")))
        else:
            rows.append(("ok", tr("health.whea.none"), ""))
        disks = d.get("Disks") or []
        bad = [x for x in disks if x["Health"] not in ("Healthy", "")]
        details = []
        for x in disks:
            parts = [x["Name"], tr(f"hw.disk.{x['Health'].lower()}") if x["Health"] in ("Healthy", "Warning", "Unhealthy")
                     else x["Health"]]
            if x.get("Temp"):
                parts.append(f"{x['Temp']} °C")
            if x.get("Wear") is not None:
                parts.append(tr("health.wear", w=x["Wear"]))
            details.append(" · ".join(parts))
        if not d.get("IsAdmin"):
            details.append(f"<i>{tr('health.disks.admin')}</i>")
        rows.append(("bad" if bad else "ok", tr("health.disks", n=len(disks)) if not bad else
                     tr("health.disks.bad", n=len(bad)), "<br>".join(details)))
        vols = d.get("Volumes") or []
        low = [v for v in vols if v["Size"] and v["Free"] / v["Size"] < 0.10]
        vol_text = "<br>".join(
            tr("health.volume", drive=v["Drive"], label=v.get("Label") or "", free=human_size(v["Free"]),
               size=human_size(v["Size"]), pct=round(100 * v["Free"] / v["Size"]) if v["Size"] else 0)
            for v in vols)
        if low and alerts.over("health.space", len(low)):
            rows.append(("warn", tr("health.space.low", n=len(low)), vol_text,
                         ("ignore", "health.space", {"count": len(low)})))
        elif low:
            rows.append(("ok", tr("health.space.ignored", n=len(low)), vol_text, ("unignore", "health.space")))
        else:
            rows.append(("ok", tr("health.space.ok"), vol_text))
        rows.append(("warn", tr("health.reboot"), tr("health.reboot.detail")) if d.get("RebootPending")
                    else ("ok", tr("health.reboot.none"), ""))
        restore = d.get("Restore")
        if restore is None:
            rows.append(("info", tr("health.restore.unknown"), tr("health.restore.admin")))
        elif restore.get("Count"):
            rows.append(("ok", tr("health.restore.ok", n=restore["Count"]), tr("health.restore.last", last=fmt_dt(restore["Last"]))))
        elif alerts.is_ignored("health.restore"):
            rows.append(("info", tr("health.restore.none"), tr("health.ignored.simple"),
                         ("unignore", "health.restore")))
        else:
            rows.append(("warn", tr("health.restore.none"), tr("health.restore.none.detail"),
                         ("ignore", "health.restore", {"count": 0})))
        rows.append(("info", tr("health.uptime", h=round(hl.uptime_hours(d), 1)), ""))
        self._fill_diag(rows)

    def _ignore_action(self, action):
        if action[0] == "ignore":
            alerts.ignore(action[1], action[2])
        else:
            alerts.unignore(action[1])
        self._render_diag()

    # ------------------------------------------------------------ reparos

    def _update_admin(self):
        is_admin = admin.is_admin()
        running = bool(self.worker and self.worker.isRunning())
        self.admin_note.setVisible(not is_admin)
        self.elevate_btn.setVisible(not is_admin)
        self.full_btn.setEnabled(is_admin and not running)
        for b in self.step_btns.values():
            b.setEnabled(is_admin and not running)

    def _start(self, steps):
        names = "\n".join(f"• {tr(f'health.step.{s}')} — {tr(f'health.step.{s}.time')}" for s in steps)
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Question)
        box.setText(tr("health.confirm.title"))
        box.setInformativeText(names + "\n\n" + tr("health.confirm.note"))
        yes = box.addButton(tr("health.confirm.start"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self.results = {}
        self.log.clear()
        self.results_label.clear()
        self.progress.setValue(0)
        self.progress.show()
        self.busy(True)
        self.worker = RepairWorker(steps)
        self.worker.step_started.connect(self._step_started)
        self.worker.line.connect(self.log.appendPlainText)
        self.worker.percent.connect(lambda p: self.progress.setValue(int(p)))
        self.worker.step_done.connect(self._step_done)
        self.worker.finished.connect(self._all_done)
        track(self.worker).start()
        self._update_admin()

    def _step_started(self, step):
        self.progress.setRange(0, 0 if step == "restore" else 100)  # ponto de restauração não informa %
        self.progress.setValue(0)
        self.step_label.setText(tr("health.running", step=tr(f"health.step.{step}"), time=tr(f"health.step.{step}.time")))
        self.log.appendPlainText(f"\n=== {tr(f'health.step.{step}')} ===")

    def _step_done(self, step, result):
        self.results[step] = result
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self._render_results()

    def _render_results(self):
        level = {"ok": "ok", "repaired": "ok", "skipped": "info", "problem": "bad", "error": "warn"}
        lines = []
        for step, result in self.results.items():
            lv = level[result]
            lines.append(f"<span style='color:{theme.current[COLOR[lv]]}'>{ICON[lv]}</span> "
                         f"<b>{tr(f'health.step.{step}')}</b>: {self._result_text(step, result)}")
        self.results_label.setText("<br>".join(lines))

    @staticmethod
    def _result_text(step, result):
        specific = f"health.res.{step}.{result}"
        return tr(specific) if specific in STRINGS else tr(f"health.res.{result}")

    def _all_done(self):
        self.busy(False)
        self.step_label.setText(tr("health.finished"))
        self.progress.hide()
        self._update_admin()
        self.reload()

    def _apply_mode(self):
        """Simples: só a verificação completa (recomendada). Avançado: cada reparo e o registro técnico."""
        adv = mode.advanced
        for b in self.step_btns.values():
            b.setVisible(adv)
        self.log_btn.setVisible(adv)
        if not adv:
            self.log_btn.setChecked(False)

    def is_working(self) -> bool:
        return bool(self.worker and self.worker.isRunning())

    # ------------------------------------------------------------ idioma

    def retranslate(self):
        self.diag_title.setText(tr("health.diag"))
        self.disks_card.retranslate()
        self.recheck_btn.setText(tr("health.recheck"))
        self.rep_title.setText(tr("health.repairs"))
        self.rep_desc.setText(tr("health.repairs.desc"))
        self.admin_note.setText(tr("health.admin.note"))
        self.elevate_btn.setText(tr("btn.elevate"))
        self.full_btn.setText(tr("health.full"))
        for step, b in self.step_btns.items():
            b.setText(tr(f"health.step.{step}"))
            b.setToolTip(tr(f"health.step.{step}.tip"))
        self.log_btn.setText(tr("health.log"))
        self._update_admin()
        self._render_diag()
        if self.results:
            self._render_results()
