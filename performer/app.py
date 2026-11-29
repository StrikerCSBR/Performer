"""Ponto de entrada do programa."""
import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from performer import APP_NAME, ORG_NAME, __version__
from performer.core.i18n import i18n
from performer.core.settings import Settings
from performer.ui import theme
from performer.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")

    settings = Settings()
    i18n.lang = settings.language

    def change_theme(name: str):
        settings.theme = name
        theme.apply(app, name)

    theme.apply(app, settings.theme)
    # Se o tema for "Igual ao Windows", acompanha quando o Windows mudar
    QGuiApplication.styleHints().colorSchemeChanged.connect(
        lambda _: settings.theme == "system" and theme.apply(app, "system"))

    window = MainWindow(settings, change_theme)
    window.show()
    return app.exec()
