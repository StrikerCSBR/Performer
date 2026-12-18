"""Aba Modos: modos criados pelo usuário (Gamer, Programação, Design...), com prévia, confirmação
e "Voltar ao normal"."""
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea,
    QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from performer import APP_NAME
from performer.core import modes as md
from performer.core import programs as prog
from performer.core.i18n import i18n, tr
from performer.core.tasks import run_async
from performer.ui import theme
from performer.ui.pages import BasePage
from performer.ui.ux import toast
from performer.ui.programs_page import fold

COLUMNS = 3


def mode_name(mid: str, cfg: md.ModeConfig) -> str:
    """Nome escolhido pelo usuário; nos modos originais sem nome próprio, o nome traduzido."""
    if cfg.name:
        return cfg.name
    return tr(f"modes.{mid}") if mid in md.MODE_IDS else mid


def mode_desc(mid: str, cfg: md.ModeConfig) -> str:
    if cfg.desc:
        return cfg.desc
    return tr(f"modes.{mid}.desc") if mid in md.MODE_IDS else ""


def mode_label(mid: str, cfg: md.ModeConfig) -> str:
    return f"{cfg.icon or '⭐'}  {mode_name(mid, cfg)}"


# ================================================================== diálogo de configuração

class PickList(QWidget):
    """Lista com busca e caixas de seleção."""

    def __init__(self, items: list[md.AppRef], chosen: list[md.AppRef], hint: str):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        info = QLabel(hint, objectName="muted", wordWrap=True)
        self.search = QLineEdit(clearButtonEnabled=True, placeholderText=tr("modes.cfg.search"))
        self.only_checked = QCheckBox(tr("modes.cfg.only_checked"))
        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(self.only_checked)
        self.list = QListWidget()
        chosen_keys = {a.folder.lower() for a in chosen}
        for app in items:
            it = QListWidgetItem(app.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if app.folder.lower() in chosen_keys else Qt.Unchecked)
            it.setData(Qt.UserRole, app)
            it.setToolTip(app.folder)
            self.list.addItem(it)
        lay.addWidget(info)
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
    def __init__(self, parent, mid: str, cfg: md.ModeConfig, catalog: list[md.AppRef], is_new: bool = False):
        super().__init__(parent)
        self.mid, self.cfg = mid, cfg
        title = tr("modes.new") if is_new else f"{tr('modes.configure')} — {mode_name(mid, cfg)}"
        self.setWindowTitle(title)
        self.resize(660, 640)
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # --- Geral: nome, ícone, descrição
        general = QWidget()
        gform = QFormLayout(general)
        gform.setContentsMargins(4, 14, 4, 4)
        gform.setVerticalSpacing(14)
        self.name = QLineEdit(mode_name(mid, cfg) if not is_new else "", placeholderText=tr("modes.cfg.name.ph"))
        self.name.setMaxLength(40)
        self.icon = QComboBox()
        for ic in md.ICON_CHOICES:
            self.icon.addItem(ic, ic)
        self.icon.setCurrentIndex(max(0, md.ICON_CHOICES.index(cfg.icon) if cfg.icon in md.ICON_CHOICES else 0))
        self.icon.setFixedWidth(90)
        self.desc = QLineEdit(mode_desc(mid, cfg) if not is_new else "", placeholderText=tr("modes.cfg.desc.ph"))
        self.desc.setMaxLength(90)
        gform.addRow(tr("modes.cfg.name"), self.name)
        gform.addRow(tr("modes.cfg.icon"), self.icon)
        gform.addRow(tr("modes.cfg.desc"), self.desc)

        self.apps_list = PickList(catalog, cfg.apps, tr("modes.cfg.apps_hint"))
        self.close_list = PickList(catalog, cfg.close, tr("modes.cfg.close_hint"))

        # --- Ajustes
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
        self.boost.setChecked(cfg.boost_apps)
        self.index = QCheckBox(tr("modes.opt.index"))
        self.index.setChecked(cfg.pause_indexing)
        self.effects = QCheckBox(tr("modes.opt.effects"))
        self.effects.setChecked(cfg.reduce_effects)
        self.gamemode = QCheckBox(tr("modes.opt.gamemode"))
        self.gamemode.setChecked(cfg.game_mode)
        self.gamedvr = QCheckBox(tr("modes.opt.gamedvr"))
        self.gamedvr.setChecked(cfg.no_game_dvr)
        form.addRow(tr("modes.opt.plan"), self.plan)
        for box, tip in ((self.mute, "modes.opt.mute.tip"), (self.boost, "modes.opt.boost.tip"),
                         (self.effects, "modes.opt.effects.tip"), (self.gamemode, "modes.opt.gamemode.tip"),
                         (self.gamedvr, "modes.opt.gamedvr.tip"), (self.index, "modes.opt.index.tip")):
            form.addRow(box)
            form.addRow(QLabel(tr(tip), objectName="muted", wordWrap=True))

        self.tabs.addTab(general, tr("modes.cfg.tab.general"))
        self.tabs.addTab(self.apps_list, tr("modes.cfg.tab.apps"))
        self.tabs.addTab(self.close_list, tr("modes.cfg.tab.close"))
        self.tabs.addTab(settings, tr("modes.cfg.tab.settings"))
        if not is_new:
            self.tabs.setCurrentIndex(1)
        lay.addWidget(self.tabs, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("common.save"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("common.cancel"))
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _accept(self):
        if not self.name.text().strip():
            self.tabs.setCurrentIndex(0)
            self.name.setFocus()
            QMessageBox.information(self, APP_NAME, tr("modes.cfg.name.required"))
            return
        self.accept()

    def result_config(self) -> md.ModeConfig:
        name, desc = self.name.text().strip(), self.desc.text().strip()
        # Nos modos originais, manter o texto padrão deixa o campo vazio (assim ele segue o idioma)
        if self.mid in md.MODE_IDS and name == tr(f"modes.{self.mid}"):
            name = ""
        if self.mid in md.MODE_IDS and desc == tr(f"modes.{self.mid}.desc"):
            desc = ""
        return md.ModeConfig(
            apps=self.apps_list.selected(), close=self.close_list.selected(),
            plan=self.plan.currentData(), mute_notifications=self.mute.isChecked(),
            boost_apps=self.boost.isChecked(), pause_indexing=self.index.isChecked(),
            reduce_effects=self.effects.isChecked(), game_mode=self.gamemode.isChecked(),
            no_game_dvr=self.gamedvr.isChecked(),
            name=name, icon=self.icon.currentData(), desc=desc,
        )


# ================================================================== página

class ModesPage(BasePage):
    def __init__(self):
        super().__init__("modes")
        self.configs = md.load_configs()
        self.catalog = None
        self.working = False
        self.booster = md.AppBooster()
        self.boost_mode = None  # modo cujos programas o booster está acompanhando
        self.boost_timer = QTimer(self, interval=2000)
        self._boost_running = False
        self.boost_timer.timeout.connect(self._boost_tick)
        self.cards = {}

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

        # Cartões (com rolagem, para caber quantos modos o usuário criar)
        scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        holder = QWidget()
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 6, 0)
        self.grid.setSpacing(12)
        scroll.setWidget(holder)
        self.body.addWidget(scroll, 1)

        self.status = QLabel(objectName="muted", wordWrap=True)
        self.body.addSpacing(8)
        self.body.addWidget(self.status)

        self._build_cards()
        self._retranslate()

    # ------------------------------------------------------------ cartões

    def _build_cards(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()          # some na hora (deleteLater só roda depois)
                widget.setParent(None)
                widget.deleteLater()
        self.cards = {}
        # Posição 0: o modo Normal (de fábrica, não pode ser excluído)
        self.grid.addWidget(self._make_normal_card(), 0, 0)
        for i, mid in enumerate(self.configs, start=1):
            self.grid.addWidget(self._make_card(mid), i // COLUMNS, i % COLUMNS)
        n = len(self.configs) + 1
        self.new_btn = QPushButton(objectName="newMode")
        self.new_btn.setMinimumHeight(120)
        self.new_btn.clicked.connect(self._new_mode)
        self.grid.addWidget(self.new_btn, n // COLUMNS, n % COLUMNS)
        for c in range(COLUMNS):
            self.grid.setColumnStretch(c, 1)
        self.grid.setRowStretch(n // COLUMNS + 1, 1)
        self._update_texts()
        self._refresh_active()

    def _make_normal_card(self):
        frame = QFrame(objectName="card")
        frame.setMinimumHeight(250)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(8)
        title = QLabel(objectName="cardTitle")
        desc = QLabel(objectName="muted", wordWrap=True)
        state = QLabel(wordWrap=True)
        state.setTextFormat(Qt.RichText)
        btn = QPushButton(objectName="primary")
        btn.clicked.connect(self._restore)
        btns = QHBoxLayout()
        btns.addStretch()
        btns.addWidget(btn)
        for w in (title, desc, state):
            lay.addWidget(w)
        lay.addStretch()
        lay.addLayout(btns)
        self.normal = dict(title=title, desc=desc, state=state, btn=btn)
        return frame

    def _make_card(self, mid):
        frame = QFrame(objectName="card")
        frame.setMinimumHeight(250)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 18, 14, 18)
        lay.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel(objectName="cardTitle")
        more = QToolButton(objectName="cardMenu", text="⋯")
        more.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(more)
        act_edit = menu.addAction("")
        act_delete = menu.addAction("")
        act_edit.triggered.connect(lambda _=False, m=mid: self._configure(m, tab=0))
        act_delete.triggered.connect(lambda _=False, m=mid: self._delete(m))
        more.setMenu(menu)
        head.addWidget(title, 1)
        head.addWidget(more)
        desc = QLabel(objectName="muted", wordWrap=True)
        summary = QLabel(wordWrap=True)
        summary.setTextFormat(Qt.RichText)
        btns = QHBoxLayout()
        cfg_btn, act_btn = QPushButton(), QPushButton(objectName="primary")
        cfg_btn.clicked.connect(lambda _=False, m=mid: self._configure(m))
        act_btn.clicked.connect(lambda _=False, m=mid: self._activate(m))
        btns.addWidget(cfg_btn)
        btns.addStretch()
        btns.addWidget(act_btn)
        lay.addLayout(head)
        lay.addWidget(desc)
        lay.addWidget(summary)
        lay.addStretch()
        lay.addLayout(btns)
        self.cards[mid] = dict(title=title, desc=desc, summary=summary, cfg=cfg_btn, act=act_btn,
                               edit=act_edit, delete=act_delete)
        return frame

    # ------------------------------------------------------------ catálogo (carregado sob demanda)

    def _with_catalog(self, then):
        if self.catalog is not None:
            return then()
        self.status.setText(tr("modes.loading"))
        self.busy(True)

        def done(result):
            self.busy(False)
            self.catalog = result
            self.status.setText("")
            then()

        def failed(e):
            self.busy(False)
            self.status.setText(tr("hw.error", e=e))

        run_async(lambda: md.catalog(prog.list_programs()), on_done=done, on_error=failed)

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
            f"<b>{tr('modes.sum.apps')}:</b> {names(cfg.apps)}",
            f"<b>{tr('modes.sum.close')}:</b> {names(cfg.close)}",
            f"<b>{tr('modes.sum.plan')}:</b> {self._plan_name(cfg.plan)}",
        ]
        extras = [tr(k) for k, on in (("modes.sum.mute", cfg.mute_notifications),
                                      ("modes.sum.boost", cfg.boost_apps and bool(cfg.apps)),
                                      ("modes.sum.index", cfg.pause_indexing),
                                      ("modes.sum.effects", cfg.reduce_effects),
                                      ("modes.sum.gamemode", cfg.game_mode),
                                      ("modes.sum.gamedvr", cfg.no_game_dvr)) if on]
        if extras:
            lines.append(" · ".join(extras))
        return "<br>".join(lines)

    def _update_texts(self):
        if hasattr(self, "normal"):
            self.normal["title"].setText("🏠  " + tr("modes.normal"))
            self.normal["desc"].setText(tr("modes.normal.desc"))
        for mid, w in self.cards.items():
            cfg = self.configs[mid]
            w["title"].setText(mode_label(mid, cfg))
            w["desc"].setText(mode_desc(mid, cfg))
            w["desc"].setVisible(bool(mode_desc(mid, cfg)))
            w["summary"].setText(self._summary(cfg))
            w["cfg"].setText(tr("modes.configure"))
            w["act"].setText(tr("modes.activate"))
            w["edit"].setText(tr("modes.menu.edit"))
            w["delete"].setText(tr("modes.menu.delete"))
        if hasattr(self, "new_btn"):
            self.new_btn.setText("＋  " + tr("modes.new"))

    def retranslate(self):
        self._update_texts()
        self.restore_btn.setText(tr("modes.restore"))
        self._refresh_active()

    def _refresh_active(self):
        state = md.active_state()
        for w in self.cards.values():
            w["act"].setText(tr("modes.activate"))
        if not state:
            self.active_card.hide()
            self._stop_boost()
            for w in self.cards.values():
                w["act"].setEnabled(not self.working)
                w["delete"].setEnabled(True)
            if hasattr(self, "normal"):
                self.normal["state"].setText(f"<b style='color:{theme.current['ok']}'>✓ {tr('modes.normal.inuse')}</b>")
                self.normal["btn"].setText(tr("modes.normal.active"))
                self.normal["btn"].setEnabled(False)
            return
        mode = state.get("mode", "")
        cfg = self.configs.get(mode)
        since = state.get("since", "")
        try:
            since = datetime.fromisoformat(since).strftime("%d/%m %H:%M" if i18n.lang == "pt" else "%m/%d %H:%M")
        except ValueError:
            pass
        label = mode_label(mode, cfg) if cfg else mode
        text = tr("modes.active", mode=label, since=since)
        if state.get("not_closed"):
            text += "<br>" + tr("modes.not_closed", names=", ".join(state["not_closed"]))
        self.active_text.setText(text)
        self.active_card.show()
        for m, w in self.cards.items():
            w["act"].setEnabled(not self.working and m != mode)
            w["delete"].setEnabled(m != mode)  # não dá para excluir o modo ativo
            if m == mode:
                w["act"].setText("✓ " + tr("modes.normal.active"))
        if hasattr(self, "normal"):
            self.normal["state"].setText(tr("modes.normal.other", mode=label))
            self.normal["btn"].setText(tr("modes.restore"))
            self.normal["btn"].setEnabled(not self.working)
        if cfg and cfg.boost_apps and cfg.apps:
            if self.boost_mode != mode:
                self.booster.set_apps([a.folder for a in cfg.apps])
                self.boost_mode = mode
            self.boost_timer.start()
        else:
            self._stop_boost()

    def _boost_tick(self):
        """Ajusta as prioridades em segundo plano: a primeira passada consulta centenas de processos e
        travaria a janela (inclusive durante o jogo)."""
        if self._boost_running:
            return
        self._boost_running = True

        def done(*_):
            self._boost_running = False

        run_async(self.booster.tick, on_done=done, on_error=done)

    def _stop_boost(self):
        self.boost_timer.stop()
        self.booster.stop()
        self.boost_mode = None

    # ------------------------------------------------------------ criar, editar, excluir

    def _new_mode(self):
        def show():
            mid = md.new_mode_id(self.configs)
            cfg = md.ModeConfig(plan="high", icon="🎨")
            dlg = ConfigDialog(self, mid, cfg, self.catalog, is_new=True)
            if dlg.exec() == QDialog.Accepted:
                self.configs[mid] = dlg.result_config()
                md.save_configs(self.configs)
                self._build_cards()
        self._with_catalog(show)

    def _configure(self, mid, tab=None):
        def show():
            dlg = ConfigDialog(self, mid, self.configs[mid], self.catalog)
            if tab is not None:
                dlg.tabs.setCurrentIndex(tab)
            if dlg.exec() == QDialog.Accepted:
                self.configs[mid] = dlg.result_config()
                md.save_configs(self.configs)
                if self.boost_mode == mid:  # modo ativo: passa a acompanhar a lista nova
                    self._stop_boost()
                self._update_texts()
                self._refresh_active()
        self._with_catalog(show)

    def _delete(self, mid):
        state = md.active_state()
        if state and state.get("mode") == mid:
            QMessageBox.information(self, APP_NAME, tr("modes.delete.active"))
            return
        answer = QMessageBox.question(self, APP_NAME, tr("modes.delete.confirm", mode=mode_label(mid, self.configs[mid])))
        if answer != QMessageBox.Yes:
            return
        self.configs.pop(mid, None)
        md.save_configs(self.configs)
        self._build_cards()

    # ------------------------------------------------------------ ativar

    def _step_text(self, step: md.Step) -> str:
        a = step.args
        if step.key == "plan":
            return tr("modes.step.plan", frm=a["from"], to=self._plan_name(a["to"]))
        if step.key in ("close", "boost"):
            return tr(f"modes.step.{step.key}", names=", ".join(a["names"]))
        text = tr(f"modes.step.{step.key}")
        return text + (" " + tr("modes.needs_admin") if step.needs_admin else "")

    def _activate(self, mid):
        if self.working:
            return
        cfg = self.configs[mid]
        self.status.setText(tr("modes.preparing"))
        self.busy(True)

        def failed(e):
            self.busy(False)
            self.status.setText(tr("hw.error", e=e))

        run_async(md.preview, mid, cfg, on_done=lambda steps: self._confirm(mid, cfg, steps), on_error=failed)

    def _confirm(self, mid, cfg, steps):
        self.busy(False)
        self.status.setText("")
        if not steps:
            QMessageBox.information(self, APP_NAME, tr("modes.nothing"))
            return
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Question)
        box.setText(tr("modes.confirm.title", mode=mode_label(mid, cfg)))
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
        run_async(md.activate, mid, cfg, on_done=self._activated, on_error=lambda e: self._failed(e))

    def _activated(self, state):
        self._set_busy(False)
        self._refresh_active()
        problems = [p for p in state.get("problems", []) if not p.endswith("uac")]
        if any(p.endswith("uac") for p in state.get("problems", [])):
            QMessageBox.information(self, APP_NAME, tr("prog.uac_denied"))
        if problems:
            QMessageBox.warning(self, APP_NAME, tr("modes.partial", e="\n".join(problems)))
        self.status.setText(tr("modes.done"))
        toast(self, tr("modes.done"))

    # ------------------------------------------------------------ voltar ao normal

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
        if state.get("tweaks_before"):
            lines.append("• " + tr("modes.restore.tweaks"))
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
        self._stop_boost()
        self._set_busy(True, tr("modes.restoring"))
        run_async(md.restore, reopen.isChecked(), on_done=self._restored, on_error=lambda e: self._failed(e))

    def _restored(self, problems):
        self._set_busy(False)
        self._refresh_active()
        if problems:
            QMessageBox.warning(self, APP_NAME, tr("modes.partial", e="\n".join(problems)))
        self.status.setText(tr("modes.restored"))
        toast(self, tr("modes.restored"))

    def _failed(self, exc):
        self._set_busy(False)
        self._refresh_active()
        QMessageBox.warning(self, APP_NAME, tr("modes.partial", e=exc))

    def _set_busy(self, busy, message=""):
        if busy != self.working:
            self.busy(busy)
        self.working = busy
        self.restore_btn.setEnabled(not busy)
        self.new_btn.setEnabled(not busy)
        self.normal["btn"].setEnabled(not busy and bool(md.active_state()))
        for w in self.cards.values():
            w["act"].setEnabled(not busy)
            w["cfg"].setEnabled(not busy)
        if message:
            self.status.setText(message)
        if not busy:
            self._refresh_active()

    def shutdown(self):
        """Ao fechar o Performer, devolve a prioridade original aos programas."""
        self._stop_boost()
