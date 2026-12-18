"""Aba Início: responde "meu PC está bem?" em segundos, com um atalho para resolver cada ponto."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from performer.core import admin, alerts, cleanup, components, disks, hardware, health, modes, programs, startup
from performer.core.i18n import tr
from performer.core.tasks import run_async
from performer.ui import glyphs, theme
from performer.ui.pages import BasePage
from performer.ui.programs_page import human_size

ICON = {"ok": "ok", "warn": "warn", "bad": "bad", "info": "info", "wait": "wait", "ignored": "ignored"}
COLOR = {"ok": "ok", "warn": "warn", "bad": "accent_fg", "info": "muted", "wait": "muted", "ignored": "muted"}
SEVERITY = {"info": 1, "warn": 2, "bad": 3}  # um aviso ignorado volta se ficar mais grave
TILES = ("system", "disks", "cleanup", "programs", "startup", "drivers", "mode")
CLEAN_MIN = 500 * 1024 ** 2  # abaixo disso não vale incomodar


class Tile(QFrame):
    def __init__(self, key: str, settings, changed):
        super().__init__(objectName="tile")
        self.key, self.settings, self.changed = key, settings, changed
        self._last = None  # último aviso recebido (para reexibir sem verificar de novo)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 14, 14)
        lay.setSpacing(12)
        self.icon = QLabel()
        self.icon.setFixedWidth(26)
        self.icon.setContentsMargins(0, 2, 0, 0)
        self.icon.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = QLabel(wordWrap=True)
        self.detail = QLabel(objectName="muted", wordWrap=True)
        text.addWidget(self.title)
        text.addWidget(self.detail)
        text.addStretch(1)
        self.btn = QPushButton()
        self.btn.hide()
        self._action = None
        self.btn.clicked.connect(lambda: self._action and self._action())
        self.ignore_btn = QPushButton(objectName="linkButton")
        self.ignore_btn.setCursor(Qt.PointingHandCursor)
        self.ignore_btn.hide()
        self.ignore_btn.clicked.connect(self._toggle_ignore)
        lay.addWidget(self.icon)
        lay.addLayout(text, 1)
        lay.addWidget(self.ignore_btn, 0, Qt.AlignVCenter)
        lay.addWidget(self.btn, 0, Qt.AlignVCenter)
        self.level = "wait"

    def set(self, level, title, detail="", button="", action=None):
        self._last = (level, title, detail, button, action)
        ignored = self.settings.ignored.get(self.key) if self.settings else None
        if level in SEVERITY and ignored in SEVERITY and SEVERITY[level] <= SEVERITY[ignored]:
            self._paint("ignored", title, tr("home.ignored.detail"), button, action)
            self.ignore_btn.setText(tr("home.unignore"))
            self.ignore_btn.setToolTip(detail)
            self.ignore_btn.show()
            return
        self._paint(level, title, detail, button, action)
        can_ignore = level in SEVERITY and self.settings is not None
        self.ignore_btn.setText(tr("home.ignore"))
        self.ignore_btn.setToolTip(tr("home.ignore.tip"))
        self.ignore_btn.setVisible(can_ignore)

    def _toggle_ignore(self):
        if not self._last:
            return
        level = self._last[0]
        if self.level == "ignored":
            self.settings.unignore(self.key)
        elif level in SEVERITY:
            self.settings.ignore(self.key, level)
        self.set(*self._last)
        self.changed()

    def _paint(self, level, title, detail, button, action):
        self.level = level
        self.icon.setPixmap(glyphs.pixmap(ICON[level], theme.current[COLOR[level]], 22))
        self.title.setText(f"<b>{title}</b>")
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))
        self._action = action
        self.btn.setText(button)
        self.btn.setVisible(bool(button and action))
        self.btn.setObjectName("primary" if level in ("warn", "bad") else "")
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)


class HomePage(BasePage):
    def __init__(self, navigate, elevate, open_overlay, settings=None):
        super().__init__("home")
        self.navigate, self.elevate, self.open_overlay = navigate, elevate, open_overlay
        self.settings = settings
        self.loaded = False
        self.pending = 0

        hero = QHBoxLayout()
        self.hero_icon = QLabel()
        self.hero = QLabel(objectName="heroOk")
        self.when = QLabel(objectName="muted")
        self.refresh_btn = QPushButton()
        self.refresh_btn.clicked.connect(self.reload)
        left = QVBoxLayout()
        self.pc = QLabel(wordWrap=True)
        self.pc_icon = QLabel()
        pc_row = QHBoxLayout()
        pc_row.setSpacing(8)
        pc_row.addWidget(self.pc_icon, 0, Qt.AlignTop)
        pc_row.addWidget(self.pc, 1)
        left.addLayout(pc_row)
        hero_row = QHBoxLayout()
        hero_row.setSpacing(10)
        hero_row.addWidget(self.hero_icon)
        hero_row.addWidget(self.hero, 1)
        left.addLayout(hero_row)
        left.addWidget(self.when)
        hero.addLayout(left, 1)
        hero.addWidget(self.refresh_btn, 0, Qt.AlignTop)
        self.body.addLayout(hero)
        self.body.addSpacing(12)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.grid = grid
        self.columns = 0
        self.tiles = {}
        for key in TILES:
            self.tiles[key] = Tile(key, settings, self._update_hero)
        self._arrange(2)
        self.body.addLayout(grid)
        self.body.addSpacing(16)

        quick = QHBoxLayout()
        self.quick_title = QLabel(objectName="cardTitle")
        self.q_overlay, self.q_clean, self.q_check = QPushButton(), QPushButton(), QPushButton()
        self.q_overlay.clicked.connect(self.open_overlay)
        self.q_clean.clicked.connect(lambda: self.navigate("cleanup"))
        self.q_check.clicked.connect(lambda: self.navigate("health"))
        quick.addWidget(self.quick_title)
        quick.addStretch(1)
        for b in (self.q_overlay, self.q_clean, self.q_check):
            quick.addWidget(b)
        self.body.addLayout(quick)
        self.body.addStretch(1)
        self._retranslate()

    def _arrange(self, columns: int):
        """2 colunas de cartões em janelas largas; 1 coluna quando a janela fica estreita."""
        if columns == self.columns:
            return
        self.columns = columns
        for t in self.tiles.values():
            self.grid.removeWidget(t)
        for i, t in enumerate(self.tiles.values()):
            self.grid.addWidget(t, i // columns, i % columns)
        for c in range(2):
            self.grid.setColumnStretch(c, 1 if c < columns else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange(1 if self.width() < 980 else 2)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.loaded:
            self.loaded = True
            self.reload()

    # ------------------------------------------------------------ verificação

    def reload(self):
        if self.pending:
            return
        self.refresh_btn.setEnabled(False)
        for t in self.tiles.values():
            t.set("wait", tr("home.checking"))
        jobs = {
            "system": health.quick_check,
            "disks": disks.read_disks,
            "cleanup": lambda: cleanup.scan_all(),
            "programs": lambda: programs.list_programs(),
            "startup": lambda: startup.list_items(),
            "drivers": hardware.drivers,
            "mode": modes.active_state,
        }
        self.pending = len(jobs)
        self.busy(True)
        for key, fn in jobs.items():
            run_async(fn, on_done=lambda res, k=key: self._done(k, res),
                      on_error=lambda exc, k=key: self._done(k, None, exc))

    def _done(self, key, result, error=None):
        try:
            if error is not None:
                self.tiles[key].set("info", tr(f"home.{key}.title"), tr("home.error", e=error))
            else:
                getattr(self, f"_show_{key}")(result)
        except Exception as exc:  # noqa: BLE001 — um cartão com problema não derruba os outros
            self.tiles[key].set("info", tr(f"home.{key}.title"), tr("home.error", e=exc))
        self.pending -= 1
        if self.pending == 0:
            self.busy(False)
            self.refresh_btn.setEnabled(True)
            self.when.setText(tr("home.when", t=datetime.now().strftime("%H:%M")))
        self._update_hero()

    def _update_hero(self):
        levels = [t.level for t in self.tiles.values()]
        issues = sum(1 for lv in levels if lv in ("warn", "bad"))
        c = theme.current
        if self.pending:
            self.hero.setText(tr("home.hero.checking"))
            self.hero.setObjectName("heroWait")
            self.hero_icon.setPixmap(glyphs.pixmap("wait", c["muted"], 26))
        elif issues:
            self.hero.setText(tr("home.hero.issues", n=issues))
            self.hero.setObjectName("heroWarn")
            self.hero_icon.setPixmap(glyphs.pixmap("warn", c["warn"], 26))
        else:
            self.hero.setText(tr("home.hero.ok"))
            self.hero.setObjectName("heroOk")
            self.hero_icon.setPixmap(glyphs.pixmap("ok", c["ok"], 26))
        self.hero.style().unpolish(self.hero)
        self.hero.style().polish(self.hero)

    # ------------------------------------------------------------ cartões

    def _show_system(self, d):
        t, go = self.tiles["system"], lambda: self.navigate("health")
        problems = []
        events = d.get("Shutdowns") or []
        events = [events] if isinstance(events, dict) else events
        shutdowns, _, _ = alerts.new_events("health.shutdowns", sorted(e["Time"] for e in events))
        n = len(shutdowns)
        bsods = d.get("Bsods") or []
        bsods, _, _ = alerts.new_events("health.bsod", sorted([bsods] if isinstance(bsods, str) else bsods))
        if bsods:
            problems.append(("bad", tr("home.system.bsod", n=len(bsods))))
        if d.get("Whea") and alerts.over("health.whea", d["Whea"]):
            problems.append(("bad", tr("home.system.whea", n=d["Whea"])))
        if n:
            problems.append(("warn" if n < 3 else "bad", tr("home.system.shutdowns", n=n)))
        low = [v["Drive"] for v in d.get("Volumes") or [] if v["Size"] and v["Free"] / v["Size"] < 0.10]
        if low and alerts.over("health.space", len(low)):
            problems.append(("warn", tr("home.system.space", d=", ".join(low))))
        if d.get("RebootPending"):
            problems.append(("warn", tr("home.system.reboot")))
        if not problems:
            t.set("ok", tr("home.system.ok"), tr("home.system.ok.detail"), tr("home.see"), go)
            return
        level = "bad" if any(lv == "bad" for lv, _ in problems) else "warn"
        t.set(level, tr("home.system.title"), " · ".join(text for _, text in problems), tr("home.see"), go)

    def _show_disks(self, items):
        t = self.tiles["disks"]
        if not admin.is_admin():
            t.set("info", tr("home.disks.title"), tr("home.disks.admin"), tr("btn.elevate"), self.elevate)
            return
        if not items:
            t.set("info", tr("home.disks.title"), tr("home.disks.none"))
            return
        bad = [d.model for d in items if alerts.disk_status(d) == "bad"]
        warn = [d.model for d in items if alerts.disk_status(d) == "caution"]
        go = lambda: self.navigate("health")  # noqa: E731
        if bad:
            t.set("bad", tr("home.disks.bad", n=len(bad)), ", ".join(bad), tr("home.see"), go)
        elif warn:
            t.set("warn", tr("home.disks.warn", n=len(warn)), ", ".join(warn), tr("home.see"), go)
        else:
            temps = [d.temp for d in items if d.temp is not None]
            detail = tr("home.disks.temp", t=f"{max(temps):.0f}") if temps else ""
            t.set("ok", tr("home.disks.ok", n=len(items)), detail, tr("home.see"), go)

    def _show_cleanup(self, scans):
        t, go = self.tiles["cleanup"], lambda: self.navigate("cleanup")
        recommended = {c.id for c in cleanup.CATEGORIES if c.default}
        size = sum(s.size for cid, s in scans.items() if cid in recommended)
        if size >= CLEAN_MIN:
            t.set("warn", tr("home.cleanup.some", size=human_size(size)), tr("home.cleanup.detail"),
                  tr("home.cleanup.btn"), go)
        else:
            t.set("ok", tr("home.cleanup.ok"), tr("home.cleanup.ok.detail", size=human_size(size)) if size else "",
                  tr("home.see"), go)

    def _show_programs(self, items):
        t = self.tiles["programs"]
        safe = sum(1 for p in items if p.advice.level == "safe")
        optional = sum(1 for p in items if p.advice.level == "optional")
        if safe:
            t.set("warn", tr("home.programs.safe", n=safe), tr("home.programs.safe.detail"),
                  tr("home.see"), lambda: self.navigate("programs", filter="safe"))
        elif optional:
            t.set("info", tr("home.programs.optional", n=optional), tr("home.programs.optional.detail"),
                  tr("home.see"), lambda: self.navigate("programs", filter="optional"))
        else:
            t.set("ok", tr("home.programs.ok", n=len(items)))

    def _show_startup(self, items):
        t, go = self.tiles["startup"], lambda: self.navigate("startup")
        on = [i for i in items if i.enabled]
        ignored = self.settings.ignored if self.settings else {}
        extra = [i for i in on if startup.effective_advice(i, ignored) == "disable"]
        if extra:
            names = ", ".join(i.label for i in extra[:4]) + ("…" if len(extra) > 4 else "")
            t.set("warn", tr("home.startup.which", names=names),
                  tr("home.startup.detail", total=len(on)), tr("home.see"), go)
        else:
            t.set("ok", tr("home.startup.ok", n=len(on)), "", tr("home.see"), go)

    def _show_drivers(self, items):
        t, go = self.tiles["drivers"], lambda: self.navigate("hardware")
        errors = [d.device for d in items if d.status == "error"]
        if errors:
            t.set("bad", tr("home.drivers.error", n=len(errors)), ", ".join(errors[:3]), tr("home.see"), go)
        else:
            t.set("ok", tr("home.drivers.ok"), tr("home.drivers.ok.detail"), tr("home.see"), go)

    def _show_mode(self, state):
        t, go = self.tiles["mode"], lambda: self.navigate("modes")
        if state and state.get("mode"):
            from performer.ui.modes_page import mode_name  # mesmo nome mostrado na aba Modos
            cfg = modes.load_configs().get(state["mode"])
            name = mode_name(state["mode"], cfg) if cfg else state["mode"]
            t.set("info", tr("home.mode.active", name=name), tr("home.mode.active.detail"), tr("home.see"), go)
        else:
            t.set("ok", tr("home.mode.normal"), tr("home.mode.normal.detail"), tr("home.see"), go)

    def _pc_line(self) -> str:
        s = components.summary()
        parts = [s["cpu"], *s["gpus"], tr("home.pc.ram", n=round(s["ram"] / 1024 ** 3)), s["os"]]
        return "  ·  ".join(p for p in parts if p)

    def retranslate(self):
        self.pc.setText(self._pc_line())
        self.refresh_btn.setText(tr("home.refresh"))
        self.quick_title.setText(tr("home.quick"))
        self.q_overlay.setText(tr("home.quick.overlay"))
        self.q_clean.setText(tr("home.quick.clean"))
        self.q_check.setText(tr("home.quick.check"))
        self.refresh_theme()

    def refresh_theme(self):
        """Repinta os ícones nas cores do tema atual."""
        c = theme.current
        for btn, name in ((self.q_overlay, "screen"), (self.q_clean, "broom"), (self.q_check, "stethoscope")):
            btn.setIcon(glyphs.icon(name, c["text"]))
        self.pc_icon.setPixmap(glyphs.pixmap("hardware", c["muted"], 18))
        for t in self.tiles.values():
            if t._last:
                t.set(*t._last)
        self._update_hero()
        if self.loaded and not self.pending:
            self.reload()
        else:
            self._update_hero()
