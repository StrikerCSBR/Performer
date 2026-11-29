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
        "O desinstalador oficial do programa será aberto. Siga as instruções dele.\n\n"
        "⚠ Salve seus trabalhos abertos: alguns desinstaladores reiniciam o computador ao terminar.",
        "The program's official uninstaller will open. Follow its instructions.\n\n"
        "⚠ Save your open work: some uninstallers restart the computer when they finish.",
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
    "prog.confirm.restarts": (
        "ESTE DESINSTALADOR COSTUMA REINICIAR O COMPUTADOR SOZINHO ao terminar, sem perguntar. "
        "Salve e feche tudo antes de continuar.",
        "THIS UNINSTALLER USUALLY RESTARTS THE COMPUTER BY ITSELF when it finishes, without asking. "
        "Save and close everything before continuing.",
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
    # Hardware e drivers
    "hw.tab.summary": ("Resumo", "Summary"),
    "hw.tab.drivers": ("Drivers", "Drivers"),
    "hw.loading": ("Lendo o hardware…", "Reading hardware…"),
    "hw.error": ("Não foi possível ler: {e}", "Could not read: {e}"),
    "hw.card.system": ("Sistema", "System"),
    "hw.card.cpu": ("Processador", "Processor"),
    "hw.card.gpu": ("Placa de vídeo", "Graphics card"),
    "hw.card.ram": ("Memória", "Memory"),
    "hw.card.disks": ("Armazenamento", "Storage"),
    "hw.card.board": ("Placa-mãe", "Motherboard"),
    "hw.card.monitors": ("Monitores", "Monitors"),
    "hw.card.netaudio": ("Rede e áudio", "Network & audio"),
    "hw.windows": ("Windows", "Windows"),
    "hw.build": ("Compilação", "Build"),
    "hw.installed": ("Instalado em", "Installed"),
    "hw.lastboot": ("Ligado desde", "Running since"),
    "hw.model": ("Modelo", "Model"),
    "hw.maker": ("Fabricante", "Manufacturer"),
    "hw.cores": ("Núcleos", "Cores"),
    "hw.cores.value": ("{c} núcleos · {t} threads", "{c} cores · {t} threads"),
    "hw.clock": ("Frequência base", "Base clock"),
    "hw.vram": ("Memória de vídeo", "Video memory"),
    "hw.display": ("Tela", "Display"),
    "hw.driver": ("Driver", "Driver"),
    "hw.total": ("Total", "Total"),
    "hw.bios": ("BIOS", "BIOS"),
    "hw.network": ("Rede", "Network"),
    "hw.audio": ("Áudio", "Audio"),
    "hw.connected": ("conectado a {s} Mbps", "connected at {s} Mbps"),
    "hw.disconnected": ("desconectado", "disconnected"),
    "hw.disk.healthy": ("Saudável", "Healthy"),
    "hw.disk.warning": ("⚠ Atenção", "⚠ Warning"),
    "hw.disk.unhealthy": ("⚠ Com problema — faça backup", "⚠ Failing — back up your data"),
    "hw.disk.unknown": ("Saúde desconhecida", "Health unknown"),
    "hw.gpu.other": ("Verificação automática disponível só para NVIDIA.",
                     "Automatic check available for NVIDIA only."),
    "hw.nv.checking": ("Consultando a NVIDIA…", "Checking with NVIDIA…"),
    "hw.nv.ok": ("✓ Driver em dia — {v} é a versão mais recente", "✓ Driver up to date — {v} is the latest"),
    "hw.nv.new": ("Nova versão disponível: {v} (de {d})", "New version available: {v} ({d})"),
    "hw.nv.fail": ("Não foi possível consultar a NVIDIA agora.", "Could not reach NVIDIA right now."),
    "hw.nv.open": ("Ver no site da NVIDIA", "Open on NVIDIA site"),
    "hw.col.device": ("Dispositivo", "Device"),
    "hw.col.class": ("Tipo", "Type"),
    "hw.col.provider": ("Fornecedor", "Provider"),
    "hw.col.version": ("Versão", "Version"),
    "hw.col.date": ("Data", "Date"),
    "hw.col.status": ("Situação", "Status"),
    "hw.status.ok": ("OK", "OK"),
    "hw.status.old": ("Antigo — vale verificar", "Old — worth checking"),
    "hw.status.update": ("Atualização disponível", "Update available"),
    "hw.status.disabled": ("Desativado", "Disabled"),
    "hw.status.error": ("Erro: {text}", "Error: {text}"),
    "hw.tip.ok": ("Funcionando normalmente.", "Working normally."),
    "hw.tip.old": ("Driver de fabricante com mais de {years} anos. Pode existir versão mais nova no "
                   "site do fabricante (botão direito → procurar).",
                   "Vendor driver older than {years} years. A newer version may exist on the "
                   "manufacturer's site (right-click → search)."),
    "hw.tip.update": ("O Windows Update tem uma versão mais nova.", "Windows Update has a newer version."),
    "hw.tip.disabled": ("Dispositivo desativado no Gerenciador de Dispositivos.",
                        "Device disabled in Device Manager."),
    "hw.tip.error": ("O Windows relatou um problema com este dispositivo.",
                     "Windows reported a problem with this device."),
    "hw.filter.vendors": ("Drivers de fabricantes", "Vendor drivers"),
    "hw.filter.alerts": ("Somente com alerta", "Alerts only"),
    "hw.filter.all": ("Todos os drivers", "All drivers"),
    "hw.search": ("Buscar dispositivo ou fornecedor…", "Search device or provider…"),
    "hw.count": ("Mostrando {shown} de {total} drivers", "Showing {shown} of {total} drivers"),
    "hw.sum.errors": ("<b>{n} dispositivo(s) com erro</b>", "<b>{n} device(s) with errors</b>"),
    "hw.sum.noerrors": ("Nenhum dispositivo com erro", "No devices with errors"),
    "hw.sum.old": ("{n} driver(s) de fabricantes com mais de {years} anos",
                   "{n} vendor driver(s) older than {years} years"),
    "hw.sum.noold": ("Nenhum driver de fabricante muito antigo", "No very old vendor drivers"),
    "hw.sum.amdchipset": ("Dica: os drivers de chipset AMD estão antigos. Instalar o pacote “AMD Chipset "
                          "Drivers” do site da AMD costuma atualizar todos de uma vez.",
                          "Tip: AMD chipset drivers are old. Installing the “AMD Chipset Drivers” "
                          "package from AMD's site usually updates them all at once."),
    "hw.wu.btn": ("Procurar no Windows Update", "Check Windows Update"),
    "hw.wu.optional": ("Abrir atualizações opcionais", "Open optional updates"),
    "hw.wu.hint": ("Clique para perguntar ao Windows Update se existem drivers mais novos. Nada é "
                   "baixado nem instalado.",
                   "Click to ask Windows Update whether newer drivers exist. Nothing is downloaded "
                   "or installed."),
    "hw.wu.running": ("Consultando o Windows Update… (pode levar até 1 minuto)",
                      "Checking Windows Update… (may take up to a minute)"),
    "hw.wu.none": ("Windows Update: nenhum driver novo disponível.", "Windows Update: no new drivers available."),
    "hw.wu.found": ("Windows Update tem {n} driver(s) opcional(is). Para instalar, use “Abrir "
                    "atualizações opcionais”:",
                    "Windows Update has {n} optional driver(s). To install, use “Open optional updates”:"),
    "hw.wu.fail": ("Não foi possível consultar o Windows Update: {e}", "Could not check Windows Update: {e}"),
    "hw.menu.search": ("Procurar driver na internet", "Search driver online"),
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
