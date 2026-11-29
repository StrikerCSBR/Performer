"""Traduções português / inglês, trocáveis com o programa aberto."""
from PySide6.QtCore import QObject, Signal

STRINGS = {
    # Navegação
    "nav.programs": ("Programas", "Programs"),
    "nav.modes": ("Modos", "Modes"),
    "nav.health": ("Saúde do sistema", "System health"),
    "nav.hardware": ("Hardware e drivers", "Hardware & drivers"),
    "nav.startup": ("Inicialização", "Startup"),
    "nav.monitor": ("Monitor", "Monitor"),
    "nav.cleanup": ("Limpeza", "Cleanup"),
    "nav.settings": ("Configurações", "Settings"),
    # Descrições das páginas
    "desc.programs": (
        "Todos os programas instalados, com busca e desinstalação pelo desinstalador oficial.",
        "Every installed program, with search and removal through its official uninstaller.",
    ),
    "desc.modes": (
        "Modos Gamer, Programação e Edição de vídeo, com os programas que você escolher.",
        "Gamer, Programming and Video editing modes, using the programs you choose.",
    ),
    "desc.health": (
        "Verificação e reparo do Windows (SFC, DISM, CHKDSK) e saúde do disco.",
        "Windows check and repair (SFC, DISM, CHKDSK) and disk health.",
    ),
    "desc.hardware": (
        "Inventário do hardware e drivers, com aviso de drivers desatualizados.",
        "Hardware and driver inventory, with outdated driver warnings.",
    ),
    "desc.startup": (
        "Programas que abrem junto com o Windows — o maior ganho de desempenho.",
        "Programs that start with Windows — the biggest performance win.",
    ),
    "desc.monitor": (
        "CPU, GPU, memória e temperaturas em tempo real.",
        "Real-time CPU, GPU, memory and temperatures.",
    ),
    "desc.cleanup": (
        "Arquivos temporários e caches que podem ser removidos com segurança.",
        "Temporary files and caches that can be safely removed.",
    ),
    "desc.settings": ("Aparência, idioma e informações do programa.", "Appearance, language and app info."),
    "soon": ("Em construção — chega na etapa {n}.", "Under construction — arrives in stage {n}."),
    # Status de permissão
    "status.admin": ("Administrador", "Administrator"),
    "status.user": ("Modo leitura", "Read-only mode"),
    "status.user.tip": (
        "Ler o sistema funciona normalmente. Algumas ações pedem permissão de administrador.",
        "Reading the system works normally. Some actions require administrator rights.",
    ),
    "btn.elevate": ("Abrir como administrador", "Run as administrator"),
    "elevate.fail": ("A permissão de administrador não foi concedida.", "Administrator permission was not granted."),
    # Configurações
    "set.appearance": ("Aparência", "Appearance"),
    "set.theme": ("Tema", "Theme"),
    "set.theme.system": ("Igual ao Windows", "Match Windows"),
    "set.theme.dark": ("Escuro", "Dark"),
    "set.theme.light": ("Claro", "Light"),
    "set.language": ("Idioma", "Language"),
    "set.about": ("Sobre", "About"),
    "set.version": ("Versão {v}", "Version {v}"),
    "set.principle": (
        "O Performer lê o sistema livremente, mas nunca altera nada sem mostrar o que vai "
        "fazer e pedir sua confirmação.",
        "Performer reads your system freely, but never changes anything without showing "
        "what it will do and asking for your confirmation.",
    ),
}

LANG_INDEX = {"pt": 0, "en": 1}
LANG_NAMES = {"pt": "Português", "en": "English"}


class I18n(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.lang = "pt"

    def set_language(self, lang: str):
        if lang in LANG_INDEX and lang != self.lang:
            self.lang = lang
            self.changed.emit()

    def t(self, key: str, **kwargs) -> str:
        entry = STRINGS.get(key)
        if entry is None:
            return key
        text = entry[LANG_INDEX[self.lang]]
        return text.format(**kwargs) if kwargs else text


i18n = I18n()


def tr(key: str, **kwargs) -> str:
    return i18n.t(key, **kwargs)
