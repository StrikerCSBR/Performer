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
    "status.user": ("Usuário comum", "Standard user"),
    "status.user.tip": (
        "O programa não está como administrador. Tudo pode ser lido normalmente; ações que "
        "precisam de administrador fazem o Windows pedir permissão na hora. Nada é alterado "
        "sem a sua confirmação.",
        "The app is not running as administrator. Everything can be read normally; actions "
        "that need administrator rights make Windows ask for permission at that moment. "
        "Nothing changes without your confirmation.",
    ),
    "btn.elevate": ("Abrir como administrador", "Run as administrator"),
    "elevate.fail": ("A permissão de administrador não foi concedida.", "Administrator permission was not granted."),
    # Programas
    "prog.col.name": ("Nome", "Name"),
    "prog.col.publisher": ("Fabricante", "Publisher"),
    "prog.col.version": ("Versão", "Version"),
    "prog.col.size": ("Tamanho", "Size"),
    "prog.col.installed": ("Instalado em", "Installed"),
    "prog.col.source": ("Origem", "Source"),
    "prog.src.desktop": ("Programa", "Desktop"),
    "prog.src.store": ("Microsoft Store", "Microsoft Store"),
    "prog.col.advice": ("Recomendação", "Recommendation"),
    "prog.advice.safe": ("Pode remover", "Safe to remove"),
    "prog.advice.optional": ("Remova se não usa", "Remove if unused"),
    "prog.advice.keep": ("Manter", "Keep"),
    "prog.filter.safe": ("Pode remover", "Safe to remove"),
    "prog.filter.optional": ("Remova se não usa", "Remove if unused"),
    "prog.filter.keep": ("Manter", "Keep"),
    "prog.banner": (
        "{safe} podem sair sem impacto · {opt} não são necessários ao Windows (remova se não "
        "usa) · {keep} devem ser mantidos. Passe o mouse sobre a recomendação para ver o motivo.",
        "{safe} can go with no impact · {opt} aren't needed by Windows (remove if unused) · "
        "{keep} should be kept. Hover a recommendation to see why.",
    ),
    "prog.banner.show": ("Ver os que podem sair", "Show safe to remove"),
    "prog.filter.all": ("Todos", "All"),
    "prog.filter.desktop": ("Programas", "Desktop programs"),
    "prog.filter.store": ("Microsoft Store", "Microsoft Store"),
    "prog.search": ("Buscar por nome ou fabricante…", "Search by name or publisher…"),
    "prog.refresh": ("Atualizar", "Refresh"),
    "prog.open": ("Abrir pasta", "Open folder"),
    "prog.copy": ("Copiar nome", "Copy name"),
    "prog.uninstall": ("Desinstalar", "Uninstall"),
    "prog.loading": ("Lendo os programas instalados…", "Reading installed programs…"),
    "prog.load_error": ("Não foi possível ler a lista: {e}", "Could not read the list: {e}"),
    "prog.count": ("{n} programas · {size} no total", "{n} programs · {size} total"),
    "prog.sizing": ("calculando tamanhos…", "calculating sizes…"),
    "prog.confirm.title": ("Desinstalar “{name}”?", "Uninstall “{name}”?"),
    "prog.confirm.desktop": (
        "O desinstalador oficial do programa será aberto. Siga as instruções dele.",
        "The program's official uninstaller will open. Follow its instructions.",
    ),
    "prog.confirm.store": (
        "O app será removido pelo Windows para a sua conta de usuário.",
        "Windows will remove the app for your user account.",
    ),
    "prog.confirm.sensitive": (
        "ATENÇÃO: o Performer recomenda MANTER este item. Removê-lo pode fazer o Windows, "
        "um dispositivo ou outros programas pararem de funcionar. Continue apenas se tiver certeza.",
        "WARNING: Performer recommends KEEPING this item. Removing it may break Windows, a "
        "device or other programs. Continue only if you are sure.",
    ),
    "prog.confirm.cmd": ("Comando que será executado:", "Command that will run:"),
    "prog.waiting": ("Aguardando o desinstalador de {name}…", "Waiting for {name}'s uninstaller…"),
    "prog.checking": ("Conferindo se foi removido…", "Checking whether it was removed…"),
    "prog.removed": ("“{name}” foi desinstalado.", "“{name}” was uninstalled."),
    "prog.not_removed": (
        "“{name}” ainda aparece como instalado. O desinstalador pode ter sido cancelado "
        "ou ainda estar terminando — use “Atualizar” em instantes.",
        "“{name}” still shows as installed. The uninstaller may have been cancelled or "
        "may still be finishing — use “Refresh” in a moment.",
    ),
    "prog.uac_denied": (
        "A permissão de administrador foi recusada. Nada foi alterado.",
        "Administrator permission was declined. Nothing was changed.",
    ),
    "prog.failed": ("Não foi possível desinstalar “{name}”:\n{e}", "Could not uninstall “{name}”:\n{e}"),
    "common.cancel": ("Cancelar", "Cancel"),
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
