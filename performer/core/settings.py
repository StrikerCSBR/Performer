"""Preferências do usuário (ficam salvas no registro do Windows, em HKCU)."""
import json

from PySide6.QtCore import QSettings

from performer import APP_NAME, ORG_NAME

THEMES = ("system", "dark", "light")
LANGUAGES = ("pt", "en")
UI_MODES = ("simple", "advanced")
TEXT_SIZES = ("normal", "large", "xlarge")
OVERLAY_ITEMS = ("fps", "cpu", "cpu_temp", "gpu", "gpu_temp", "gpu_clock", "gpu_power", "vram", "ram", "clock")
OVERLAY_DEFAULT = ("fps", "cpu", "cpu_temp", "gpu", "gpu_temp", "ram")
OVERLAY_CORNERS = ("top_left", "top_right", "bottom_left", "bottom_right", "custom")


class Settings:
    def __init__(self):
        self._qs = QSettings(ORG_NAME, APP_NAME)

    def _get(self, key, default, allowed):
        value = self._qs.value(key, default)
        return value if value in allowed else default

    @property
    def theme(self) -> str:
        return self._get("ui/theme", "system", THEMES)

    @theme.setter
    def theme(self, value: str):
        self._qs.setValue("ui/theme", value)

    @property
    def language(self) -> str:
        return self._get("ui/language", "pt", LANGUAGES)

    @language.setter
    def language(self, value: str):
        self._qs.setValue("ui/language", value)

    @property
    def last_page(self) -> int:
        try:
            return int(self._qs.value("ui/last_page", 0))
        except (TypeError, ValueError):
            return 0

    @last_page.setter
    def last_page(self, value: int):
        self._qs.setValue("ui/last_page", int(value))

    @property
    def auto_update(self) -> bool:
        return str(self._qs.value("updates/auto_check", "true")).lower() == "true"

    @auto_update.setter
    def auto_update(self, value: bool):
        self._qs.setValue("updates/auto_check", "true" if value else "false")

    # ------------------------------------------------------------ facilidade de uso

    def _bool(self, key, default: bool) -> bool:
        return str(self._qs.value(key, "true" if default else "false")).lower() == "true"

    def _set_bool(self, key, value: bool):
        self._qs.setValue(key, "true" if value else "false")

    @property
    def always_admin(self) -> bool:
        """Pede a permissão do Windows uma vez ao abrir: todas as funções ficam liberadas."""
        return self._bool("ui/always_admin", False)

    @always_admin.setter
    def always_admin(self, value: bool):
        self._set_bool("ui/always_admin", value)

    @property
    def ui_mode(self) -> str:
        return self._get("ui/mode", "simple", UI_MODES)

    @ui_mode.setter
    def ui_mode(self, value: str):
        self._qs.setValue("ui/mode", value)

    @property
    def text_size(self) -> str:
        return self._get("ui/text_size", "normal", TEXT_SIZES)

    @text_size.setter
    def text_size(self, value: str):
        self._qs.setValue("ui/text_size", value)

    @property
    def tour_done(self) -> bool:
        return self._bool("ui/tour_done", False)

    @tour_done.setter
    def tour_done(self, value: bool):
        self._set_bool("ui/tour_done", value)

    @property
    def geometry(self):
        return self._qs.value("ui/geometry")

    @geometry.setter
    def geometry(self, value):
        self._qs.setValue("ui/geometry", value)

    # ------------------------------------------------------------ avisos ignorados

    @property
    def ignored(self) -> dict:
        """{aviso: gravidade quando foi ignorado}. Se o aviso piorar, ele volta a aparecer."""
        try:
            data = json.loads(str(self._qs.value("ui/ignored", "{}") or "{}"))
            return {str(k): v for k, v in data.items()} if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def ignore(self, key: str, value):
        """value: gravidade ("warn"...), {"until": data do último evento} ou {"count": número}."""
        data = self.ignored
        data[key] = value
        self._qs.setValue("ui/ignored", json.dumps(data))

    def unignore(self, key: str | None = None):
        """Volta a mostrar um aviso (ou todos, sem chave)."""
        data = {} if key is None else {k: v for k, v in self.ignored.items() if k != key}
        self._qs.setValue("ui/ignored", json.dumps(data))

    # ------------------------------------------------------------ monitor compacto (overlay)

    @property
    def overlay_items(self) -> list[str]:
        raw = self._qs.value("overlay/items", "")
        items = [x for x in str(raw or "").split(",") if x in OVERLAY_ITEMS]
        return items if raw not in (None, "") else list(OVERLAY_DEFAULT)

    @overlay_items.setter
    def overlay_items(self, items: list[str]):
        self._qs.setValue("overlay/items", ",".join(i for i in OVERLAY_ITEMS if i in items))

    @property
    def overlay_corner(self) -> str:
        return self._get("overlay/corner", "top_left", OVERLAY_CORNERS)

    @overlay_corner.setter
    def overlay_corner(self, value: str):
        self._qs.setValue("overlay/corner", value)

    @property
    def overlay_opacity(self) -> int:
        try:
            return max(30, min(100, int(self._qs.value("overlay/opacity", 85))))
        except (TypeError, ValueError):
            return 85

    @overlay_opacity.setter
    def overlay_opacity(self, value: int):
        self._qs.setValue("overlay/opacity", int(value))

    @property
    def overlay_size(self) -> str:
        return self._get("overlay/size", "normal", TEXT_SIZES)

    @overlay_size.setter
    def overlay_size(self, value: str):
        self._qs.setValue("overlay/size", value)

    @property
    def overlay_locked(self) -> bool:
        """Travado = os cliques passam através (não atrapalha o jogo)."""
        return self._bool("overlay/locked", True)

    @overlay_locked.setter
    def overlay_locked(self, value: bool):
        self._set_bool("overlay/locked", value)

    @property
    def overlay_pos(self):
        return self._qs.value("overlay/pos")

    @overlay_pos.setter
    def overlay_pos(self, value):
        self._qs.setValue("overlay/pos", value)
