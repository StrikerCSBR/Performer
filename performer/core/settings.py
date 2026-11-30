"""Preferências do usuário (ficam salvas no registro do Windows, em HKCU)."""
from PySide6.QtCore import QSettings

from performer import APP_NAME, ORG_NAME

THEMES = ("system", "dark", "light")
LANGUAGES = ("pt", "en")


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
