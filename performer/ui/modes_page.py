"""Aba Modos: Gamer, Programação e Edição de vídeo, com prévia, confirmação e "Voltar ao normal"."""
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QTabWidget,
    QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import modes as md
from performer.core import programs as prog
from performer.core.i18n import i18n, tr
from performer.core.tasks import run_async
from performer.ui.pages import BasePage
from performer.ui.programs_page import fold

ICONS = {"gamer": "🎮", "dev": "💻", "video": "🎬"}


# ================================================================== diálogo de configuração

class PickList(QWidget):
    """Lista com busca e caixas de seleção."""

    def __init__(self, items: list[md.AppRef], chosen: list[md.AppRef], key: str, hint: str):
        super().__init__()
        self.key = key
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        info = QLabel(hint, objectName="muted", wordWrap=True)
        self.search = QLineEdit(clearButtonEnabled=True, placeholderText=tr("modes.cfg.search"))
        self.only_checked = QCheckBox(tr("modes.cfg.only_checked"))
        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.only_checked)
        self.list = QListWidget()
        chosen_keys = {getattr(a, key) for a in chosen}
        for app in items:
            it = QListWidgetItem(app.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if getattr(app, key) in chosen_keys else Qt.Unchecked)
            it.setData(Qt.UserRole, app)
            self.list.addItem(it)
        for w in (info,):
            lay.addWidget(w)
        lay.addLayout(top)
        lay.addWidget(self.list, 1)
        self.search.textChanged.connect(self._filter)
        self.only_checked.toggled.connect(self._filter)

    def _filter(self):
        text = fold(self.search.text())
        only = self.only_checked.isChecked()
        for i in range(self.list.count()):
            it = self.list.item(i)
            hide = (text and text not in fold(it.text())) or (only and it.checkState() != Qt.Checked)
            it.setHidden(bool(hide))

    def selected(self) -> list[md.AppRef]:
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked]


class ConfigDialog(QDialog):
    def __init__(self, parent, mode: str, cfg: md.ModeConfig, start_apps, programs):
        super().__init__(parent)
        self.setWindowTitle(f"{tr('modes.configure')} — {tr(f'modes.{mode}')}")
        self.resize(640, 620)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()

        self.open_list = PickList(start_apps, cfg.open, "appid", tr("modes.cfg.open_hint"))
        closable = []
        for p in programs:
            folder = md.program_folder(p)
            if folder and p.advice.level != "keep":
                closable.append(md.AppRef(name=p.name, folder=folder))
        self.close_list = PickList(closable, cfg.close, "folder", tr("modes.cfg.close_hint"))

        settings = QWidget()
        form = QFormLayout(settings)
        form.setContentsMargins(4, 14, 4, 4)
        form.setVerticalSpacing(14)
        self.plan = QComboBox()
        for choice in md.PLAN_CHOICES:
            self.plan.addItem(tr(f"modes.plan.{choice}"), choice)
        self.plan.setCurrentIndex(md.PLAN_CHOICES.index(cfg.plan))
        self.mute = QCheckBox(tr("modes.opt.mute"))
        self.mute.setChecked(cfg.mute_notifications)
        self.boost = QCheckBox(tr("modes.opt.boost"))
        self.boost.setChecked(cfg.boost_foreground)
        self.index = QCheckBox(tr("modes.opt.index"))
        self.index.setChecked(cfg.pause_indexing)
        form.addRow(tr("modes.opt.plan"), self.plan)
        for box, tip in ((self.mute, "modes.opt.mute.tip"), (self.boost, "modes.opt.boost.tip"),
                         (self.index, "modes.opt.index.tip")):
            form.addRow(box)
            form.addRow(QLabel(tr(tip), objectName="muted", wordWrap=True))

        tabs.addTab(self.open_list, tr("modes.cfg.tab.open"))
        tabs.addTab(self.close_list, tr("modes.cfg.tab.close"))
        tabs.addTab(settings, tr("modes.cfg.tab.settings"))
        lay.addWidget(tabs, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("common.save"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("common.cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def result_config(self) -> md.ModeConfig:
        return md.ModeConfig(
            open=self.open_list.selected(), close=self.close_list.selected(),
            plan=self.plan.currentData(), mute_notifications=self.mute.isChecked(),
            boost_foreground=self.boost.isChecked(), pause_indexing=self.index.isChecked(),
        )


# ================================================================== página

class ModesPage(BasePage):
    def __init__(self):
        super().__init__("modes")
        self.configs = md.load_configs()
        self.start_apps = None
        self.programs = None
        self.working = False
        self.booster = md.ForegroundBooster()
        self.boost_timer = QTimer(self, interval=2000)
        self.boost_timer.timeout.connect(self.booster.tick)

        # Faixa do modo ativo
        self.active_card = QFrame(objectName="banner")
        alay = QHBoxLayout(self.active_card)
        alay.setContentsMargins(16, 12, 12, 12)
        self.active_text = QLabel(wordWrap=True)
        self.active_text.setTextFormat(Qt.RichText)
        self.restore_btn = QPushButton(objectName="primary")
        self.restore_btn.clicked.connect(self._restore)
        alay.addWidget(self.active_text, 1)
        alay.addWidget(self.restore_btn)
        self.body.addWidget(self.active_card)
        self.body.addSpacing(10)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = {}
        for i, mode in enumerate(md.MODE_IDS):
            frame = QFrame(objectName="card")
            lay = QVBoxLayout(frame)
            lay.setContentsMargins(20, 18, 20, 18)
            lay.setSpacing(8)
            title = QLabel(objectName="cardTitle")
            desc = QLabel(objectName="muted", wordWrap=True)
            summary = QLabel(wordWrap=True)
            summary.setTextFormat(Qt.RichText)
            btns = QHBoxLayout()
            cfg_btn, act_btn = QPushButton(), QPushButton(objectName="primary")
            cfg_btn.clicked.connect(lambda _=False, m=mode: self._configure(m))
            act_btn.clicked.connect(lambda _=False, m=mode: self._activate(m))
            btns.addWidget(cfg_btn)
            btns.addStretch()
            btns.addWidget(act_btn)
            for w in (title, desc, summary):
                lay.addWidget(w)
            lay.addStretch()
            lay.addLayout(btns)
            grid.addWidget(frame, 0, i)
            self.cards[mode] = dict(title=title, desc=desc, summary=summary, cfg=cfg_btn, act=act_btn)
        self.body.addLayout(grid)
        self.status = QLabel(objectName="muted", wordWrap=True)
        self.body.addSpacing(8)
        self.body.addWidget(self.status)
        self.body.addStretch()

        self._retranslate()
        self._refresh_active()

    # ------------------------------------------------------------ catálogo (carregado sob demanda)

    def _with_catalog(self, then):
        if self.start_apps is not None and self.programs is not None:
            return then()
        self.status.setText(tr("modes.loading"))
        self.busy(True)

        def load():
            return md.start_apps(), prog.list_programs()

        def done(result):
            self.busy(False)
            self.start_apps, self.programs = result
            self.status.setText("")
            then()

        def failed(e):
            self.busy(False)
            self.status.setText(tr("hw.error", e=e))

        run_async(load, on_done=done, on_error=failed)

    # ------------------------------------------------------------ textos

    def _plan_name(self, choice):
        return tr(f"modes.plan.{choice}")

    def _summary(self, cfg: md.ModeConfig) -> str:
        def names(apps):
            if not apps:
                return f"<span style='opacity:.6'>{tr('modes.none')}</span>"
            shown = ", ".join(a.name for a in apps[:4])
            return shown + (f" +{len(apps) - 4}" if len(apps) > 4 else "")
        lines = [
            f"<b>{tr('modes.sum.open')}:</b> {names(cfg.open)}",
            f"<b>{tr('modes.sum.close')}:</b> {names(cfg.close)}",
            f"<b>{tr('modes.sum.plan')}:</b> {self._plan_name(cfg.plan)}",
        ]
        extras = [tr(k) for k, on in (("modes.sum.mute", cfg.mute_notifications),
                                      ("modes.sum.boost", cfg.boost_foreground),
                                      ("modes.sum.index", cfg.pause_indexing)) if on]
        if extras:
            lines.append(" · ".join(extras))
        return "<br>".join(lines)

    def retranslate(self):
        for mode, w in self.cards.items():
            w["title"].setText(f"{ICONS[mode]}  {tr(f'modes.{mode}')}")
            w["desc"].setText(tr(f"modes.{mode}.desc"))
            w["summary"].setText(self._summary(self.configs[mode]))
            w["cfg"].setText(tr("modes.configure"))
            w["act"].setText(tr("modes.activate"))
        self.restore_btn.setText(tr("modes.restore"))
        self._refresh_active()

    def _refresh_active(self):
        state = md.active_state()
        if not state:
            self.active_card.hide()
            self.boost_timer.stop()
            self.booster.stop()
            for w in self.cards.values():
                w["act"].setEnabled(not self.working)
            return
        mode = state.get("mode", "")
        since = state.get("since", "")
        try:
            since = datetime.fromisoformat(since).strftime("%d/%m %H:%M" if i18n.lang == "pt" else "%m/%d %H:%M")
        except ValueError:
            pass
        text = tr("modes.active", icon=ICONS.get(mode, ""), mode=tr(f"modes.{mode}"), since=since)
        if state.get("not_closed"):
            text += "<br>" + tr("modes.not_closed", names=", ".join(state["not_closed"]))
        self.active_text.setText(text)
        self.active_card.show()
        for m, w in self.cards.items():
            w["act"].setEnabled(not self.working and m != mode)
        if state.get("boost"):
            self.boost_timer.start()
        else:
            self.boost_timer.stop()
            self.booster.stop()

    # ------------------------------------------------------------ ações

    def _configure(self, mode):
        def show():
            dlg = ConfigDialog(self, mode, self.configs[mode], self.start_apps, self.programs)
            if dlg.exec() == QDialog.Accepted:
                self.configs[mode] = dlg.result_config()
                md.save_configs(self.configs)
                self.cards[mode]["summary"].setText(self._summary(self.configs[mode]))
        self._with_catalog(show)

    def _step_text(self, step: md.Step) -> str:
        a = step.args
        if step.key == "plan":
            return tr("modes.step.plan", frm=a["from"], to=self._plan_name(a["to"]))
        if step.key in ("close", "open"):
            return tr(f"modes.step.{step.key}", names=", ".join(a["names"]))
        text = tr(f"modes.step.{step.key}")
        return text + (" " + tr("modes.needs_admin") if step.needs_admin else "")

    def _activate(self, mode):
        if self.working:
            return
        cfg = self.configs[mode]
        self.status.setText(tr("modes.preparing"))
        self.busy(True)

        def failed(e):
            self.busy(False)
            self.status.setText(tr("hw.error", e=e))

        run_async(md.preview, mode, cfg, on_done=lambda steps: self._confirm(mode, cfg, steps), on_error=failed)

    def _confirm(self, mode, cfg, steps):
        self.busy(False)
        self.status.setText("")
        if not steps:
            QMessageBox.information(self, APP_NAME, tr("modes.nothing"))
            return
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Question)
        box.setText(tr("modes.confirm.title", mode=f"{ICONS[mode]} {tr(f'modes.{mode}')}"))
        lines = ["• " + self._step_text(s) for s in steps]
        if any(s.key == "close" for s in steps):
            lines += ["", tr("modes.confirm.save")]
        lines += ["", tr("modes.confirm.undo")]
        box.setInformativeText("\n".join(lines))
        yes = box.addButton(tr("modes.activate"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self._set_busy(True, tr("modes.applying"))
        run_async(md.activate, mode, cfg, on_done=self._activated,
                  on_error=lambda e: self._failed(e))

    def _activated(self, state):
        self._set_busy(False)
        self._refresh_active()
        problems = [p for p in state.get("problems", []) if not p.endswith("uac")]
        if any(p.endswith("uac") for p in state.get("problems", [])):
            QMessageBox.information(self, APP_NAME, tr("prog.uac_denied"))
        if problems:
            QMessageBox.warning(self, APP_NAME, tr("modes.partial", e="\n".join(problems)))
        self.status.setText(tr("modes.done"))

    def _restore(self):
        state = md.active_state() or {}
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Question)
        box.setText(tr("modes.restore.title"))
        lines = []
        if state.get("plan_before"):
            lines.append("• " + tr("modes.restore.plan", name=md.power_plans().get(state["plan_before"], "?")))
        if state.get("notifications_before"):
            lines.append("• " + tr("modes.restore.mute"))
        if state.get("indexing_stopped"):
            lines.append("• " + tr("modes.restore.index"))
        if state.get("boost"):
            lines.append("• " + tr("modes.restore.boost"))
        box.setInformativeText("\n".join(lines) or tr("modes.restore.nothing"))
        reopen = QCheckBox(tr("modes.restore.reopen", n=len(state.get("closed", []))))
        reopen.setChecked(True)
        reopen.setVisible(bool(state.get("closed")))
        box.setCheckBox(reopen)
        yes = box.addButton(tr("modes.restore"), QMessageBox.AcceptRole)
        box.addButton(tr("common.cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self.boost_timer.stop()
        self.booster.stop()
        self._set_busy(True, tr("modes.restoring"))
        run_async(md.restore, reopen.isChecked(), on_done=self._restored, on_error=lambda e: self._failed(e))

    def _restored(self, problems):
        self._set_busy(False)
        self._refresh_active()
        if problems:
            QMessageBox.warning(self, APP_NAME, tr("modes.partial", e="\n".join(problems)))
        self.status.setText(tr("modes.restored"))

    def _failed(self, exc):
        self._set_busy(False)
        self._refresh_active()
        QMessageBox.warning(self, APP_NAME, tr("modes.partial", e=exc))

    def _set_busy(self, busy, message=""):
        if busy != self.working:
            self.busy(busy)
        self.working = busy
        self.restore_btn.setEnabled(not busy)
        for w in self.cards.values():
            w["act"].setEnabled(not busy)
            w["cfg"].setEnabled(not busy)
        if message:
            self.status.setText(message)

    def shutdown(self):
        """Ao fechar o Performer, devolve a prioridade normal ao programa em foco."""
        self.boost_timer.stop()
        self.booster.stop()
