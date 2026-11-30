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
        "Crie modos para cada atividade e escolha os programas que cada um prioriza.",
        "Create a mode for each activity and choose which programs each one prioritizes.",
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
    "prog.waiting.hint": ("A janela do desinstalador pode estar atrás do Performer — você pode continuar usando a lista.",
                          "The uninstaller window may be behind Performer — you can keep using the list."),
    # Desinstalação em lote e restos (estilo Revo Uninstaller)
    "prog.broken.tip": ("O desinstalador deste programa não existe mais. O Performer pode remover a entrada "
                        "e os restos dele.",
                        "This program's uninstaller no longer exists. Performer can remove the entry and "
                        "its leftovers."),
    "prog.mark_visible": ("Marcar os da lista", "Check listed"),
    "prog.mark_visible.tip": ("Marca todos os programas mostrados agora (use a busca ou o filtro antes, ex.: "
                              "“Podem sair”).",
                              "Checks every program shown right now (use search or the filter first, e.g. "
                              "“Can go”)."),
    "prog.clear_marks": ("Desmarcar todos", "Uncheck all"),
    "prog.mark": ("Marcar para desinstalar", "Check to uninstall"),
    "prog.unmark": ("Desmarcar", "Uncheck"),
    "prog.marked": ("{n} marcados ({size})", "{n} checked ({size})"),
    "prog.batch.title": ("Desinstalar {n} programa(s)", "Uninstall {n} program(s)"),
    "prog.batch.head": ("Estes {n} programa(s) serão desinstalados, um de cada vez:",
                        "These {n} program(s) will be uninstalled, one at a time:"),
    "prog.batch.flag.broken": ("desinstalador sumiu: só limpar", "uninstaller missing: clean only"),
    "prog.batch.flag.quick": ("rápido", "quick"),
    "prog.batch.flag.restarts": ("pode reiniciar o PC", "may restart the PC"),
    "prog.batch.flag.sensitive": ("recomendado manter", "recommended to keep"),
    "prog.batch.sensitive": ("Há programas marcados como “Manter”: drivers ou peças usadas pelo Windows ou por "
                             "outros programas. Confira antes de continuar.",
                             "Some programs are marked “Keep”: drivers or parts used by Windows or other "
                             "programs. Double-check before continuing."),
    "prog.batch.restarts": ("Os que podem reiniciar o PC ficam para o final da fila. Salve seus trabalhos.",
                            "Those that may restart the PC go last in the queue. Save your work."),
    "prog.batch.quick": ("Modo rápido: desinstalar sem as perguntas do desinstalador, quando o programa permitir",
                         "Quick mode: uninstall without the uninstaller's questions, when the program allows it"),
    "prog.batch.quick.tip": ("Usa a desinstalação silenciosa oficial do próprio programa (MSI, Inno Setup ou a que "
                             "ele registra no Windows). Os demais abrem o desinstalador normal.",
                             "Uses the program's own official silent uninstall (MSI, Inno Setup or the one it "
                             "registers with Windows). The others open the normal uninstaller."),
    "prog.batch.quick.note": ("{n} de {total} aceitam o modo rápido (⚡). Os outros abrem o desinstalador "
                              "deles — responda às perguntas e a fila segue sozinha.",
                              "{n} of {total} support quick mode (⚡). The others open their own uninstaller — "
                              "answer its questions and the queue continues by itself."),
    "prog.batch.scan": ("Procurar restos ao terminar (pastas, atalhos e registro)",
                        "Look for leftovers when done (folders, shortcuts and registry)"),
    "prog.batch.scan.note": ("Você escolhe o que sai. Pastas vão para a Lixeira e o registro é salvo em backup "
                             "antes de remover. Nada que outro programa use aparece na lista.",
                             "You choose what goes. Folders go to the Recycle Bin and the registry is backed up "
                             "before removal. Nothing another program uses is listed."),
    "prog.batch.admin": ("Recomendado: abrir como administrador. Assim o Windows pede permissão uma vez só (e "
                         "não a cada programa) e os restos do sistema também podem ser removidos.",
                         "Recommended: run as administrator. Windows then asks for permission only once (not "
                         "for each program) and system leftovers can be removed too."),
    "prog.batch.cmds": ("Ver comandos", "Show commands"),
    "prog.batch.go": ("Desinstalar {n}", "Uninstall {n}"),
    "prog.batch.cmd.broken": ("(desinstalador não encontrado — só a busca por restos)",
                              "(uninstaller not found — leftover search only)"),
    "prog.batch.skip": ("Pular este", "Skip this one"),
    "prog.batch.skip.tip": ("Para de esperar por este desinstalador e passa para o próximo. A janela dele não "
                            "é fechada.",
                            "Stops waiting for this uninstaller and moves to the next. Its window is not closed."),
    "prog.batch.stop": ("Parar depois deste", "Stop after this one"),
    "prog.batch.stop.tip": ("Termina o atual e não começa os próximos.",
                            "Finishes the current one and does not start the next."),
    "prog.batch.now": ("Desinstalando {i} de {n}: {name}…", "Uninstalling {i} of {n}: {name}…"),
    "prog.batch.now.broken": ("{i} de {n}: {name} — desinstalador não existe, só os restos serão procurados",
                              "{i} of {n}: {name} — uninstaller missing, only leftovers will be searched"),
    "prog.batch.stopping": ("vai parar depois deste", "will stop after this one"),
    "prog.result.title": ("Resultado da desinstalação", "Uninstall result"),
    "prog.result.removed": ("desinstalado", "uninstalled"),
    "prog.result.kept": ("continua instalado (o desinstalador foi cancelado ou não terminou)",
                         "still installed (the uninstaller was cancelled or did not finish)"),
    "prog.result.skipped": ("pulado (o desinstalador pode continuar aberto)", "skipped (its uninstaller may still be open)"),
    "prog.result.uac": ("a permissão do Windows foi recusada", "Windows permission was declined"),
    "prog.result.error": ("erro: {e}", "error: {e}"),
    "prog.result.broken": ("desinstalador não existia; restos verificados",
                           "uninstaller was missing; leftovers checked"),
    "prog.result.notrun": ("não iniciado (fila parada)", "not started (queue stopped)"),
    "prog.left.title": ("Restos encontrados", "Leftovers found"),
    "prog.left.head": ("{n} resto(s) encontrado(s) dos programas removidos",
                       "{n} leftover(s) found from the removed programs"),
    "prog.left.note": ("Marcados = certamente do programa removido. Desmarcados (“provável”) = nome parecido: "
                       "confira antes. Pastas e atalhos vão para a Lixeira; chaves de registro são salvas em "
                       "um arquivo .reg antes de sair.",
                       "Checked = certainly from the removed program. Unchecked (“likely”) = similar name: "
                       "check first. Folders and shortcuts go to the Recycle Bin; registry keys are saved to a "
                       ".reg file before removal."),
    "prog.left.col.item": ("Item", "Item"),
    "prog.left.col.kind": ("Tipo", "Type"),
    "prog.left.col.size": ("Tamanho", "Size"),
    "prog.left.kind.folder": ("Pasta", "Folder"),
    "prog.left.kind.shortcut": ("Atalho", "Shortcut"),
    "prog.left.kind.registry": ("Registro", "Registry"),
    "prog.left.maybe": ("provável", "likely"),
    "prog.left.in_use": ("em uso agora", "in use now"),
    "prog.left.need_admin": ("precisa de administrador", "needs administrator"),
    "prog.left.admin_hint": ("Os itens bloqueados ficam em pastas do sistema e só saem com o Performer aberto "
                             "como administrador. Da próxima vez, abra como administrador antes de desinstalar.",
                             "Blocked items live in system folders and can only be removed with Performer running "
                             "as administrator. Next time, run as administrator before uninstalling."),
    "prog.left.none": ("Desmarcar tudo", "Uncheck all"),
    "prog.left.keep": ("Manter tudo", "Keep everything"),
    "prog.left.total": ("{n} selecionado(s) · {size}", "{n} selected · {size}"),
    "prog.left.remove": ("Remover {n} selecionado(s)", "Remove {n} selected"),
    "prog.left.scanning": ("Procurando restos dos programas removidos…", "Looking for leftovers of removed programs…"),
    "prog.left.error": ("Não foi possível procurar os restos: {e}", "Could not search for leftovers: {e}"),
    "prog.left.none_found": ("Nenhum resto encontrado — os desinstaladores limparam tudo.",
                             "No leftovers found — the uninstallers cleaned everything."),
    "prog.left.kept": ("{n} resto(s) mantido(s), nada foi removido.", "{n} leftover(s) kept, nothing removed."),
    "prog.left.removed": ("Restos: {n} item(ns) removido(s), {size} liberados.",
                          "Leftovers: {n} item(s) removed, {size} freed."),
    "prog.left.recycle": ("Pastas e atalhos estão na Lixeira, caso precise restaurar.",
                          "Folders and shortcuts are in the Recycle Bin if you need to restore them."),
    "prog.left.backup": ("Backup do registro (dê dois cliques no .reg para restaurar): {path}",
                         "Registry backup (double-click the .reg to restore): {path}"),
    "prog.stop_wait": ("Parar de esperar", "Stop waiting"),
    "prog.stop_wait.tip": ("Use se o desinstalador já fechou e o Performer continua esperando. "
                           "O desinstalador não é interrompido.",
                           "Use if the uninstaller already closed and Performer is still waiting. "
                           "The uninstaller is not interrupted."),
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
    "common.save": ("Salvar", "Save"),
    # Modos
    "modes.gamer": ("Modo Gamer", "Gamer mode"),
    "modes.dev": ("Modo Programação", "Programming mode"),
    "modes.video": ("Modo Edição de vídeo", "Video editing mode"),
    "modes.gamer.desc": ("Máximo desempenho para jogos, sem distrações.",
                         "Maximum performance for games, no distractions."),
    "modes.dev.desc": ("Prioriza suas ferramentas de trabalho e silencia as notificações.",
                       "Prioritizes your dev tools and silences notifications."),
    "modes.video.desc": ("Libera processador e memória para editar e renderizar.",
                         "Frees CPU and memory for editing and rendering."),
    "modes.configure": ("Configurar", "Configure"),
    "modes.activate": ("Ativar", "Activate"),
    "modes.restore": ("Voltar ao normal", "Back to normal"),
    "modes.none": ("nenhum — clique em Configurar", "none — click Configure"),
    "modes.sum.apps": ("Programas", "Programs"),
    "modes.sum.close": ("Fecha", "Closes"),
    "modes.sum.plan": ("Energia", "Power"),
    "modes.sum.mute": ("🔕 notificações pausadas", "🔕 notifications paused"),
    "modes.sum.boost": ("⚡ prioridade aos programas do modo", "⚡ mode programs prioritized"),
    "modes.sum.index": ("⏸ indexação pausada", "⏸ indexing paused"),
    "modes.plan.keep": ("Não alterar", "Don't change"),
    "modes.plan.balanced": ("Equilibrado", "Balanced"),
    "modes.plan.high": ("Alto desempenho", "High performance"),
    "modes.plan.ultimate": ("Desempenho máximo", "Ultimate performance"),
    "modes.loading": ("Lendo programas instalados…", "Reading installed programs…"),
    "modes.cfg.search": ("Buscar…", "Search…"),
    "modes.cfg.only_checked": ("Só os marcados", "Checked only"),
    "modes.normal": ("Normal", "Normal"),
    "modes.normal.desc": ("O Windows como ele é, sem nenhuma alteração do Performer. Desativar qualquer "
                          "modo traz o sistema de volta para cá.",
                          "Windows as it is, with no Performer changes. Turning off any mode brings the "
                          "system back here."),
    "modes.normal.inuse": ("Em uso", "In use"),
    "modes.normal.active": ("Ativo", "Active"),
    "modes.normal.other": ("Agora está ligado: <b>{mode}</b>", "Currently on: <b>{mode}</b>"),
    "modes.new": ("Novo modo", "New mode"),
    "modes.menu.edit": ("Editar nome e ícone", "Edit name and icon"),
    "modes.menu.delete": ("Excluir modo", "Delete mode"),
    "modes.delete.confirm": ("Excluir o modo “{mode}”? As configurações dele serão perdidas.",
                             "Delete the “{mode}” mode? Its settings will be lost."),
    "modes.delete.active": ("Este modo está ativo. Use “Voltar ao normal” antes de excluí-lo.",
                            "This mode is active. Use “Back to normal” before deleting it."),
    "modes.cfg.tab.general": ("Geral", "General"),
    "modes.cfg.name": ("Nome", "Name"),
    "modes.cfg.name.ph": ("Ex.: Design, Estudo, Música…", "E.g. Design, Study, Music…"),
    "modes.cfg.name.required": ("Dê um nome ao modo.", "Give the mode a name."),
    "modes.cfg.icon": ("Ícone", "Icon"),
    "modes.cfg.desc": ("Descrição", "Description"),
    "modes.cfg.desc.ph": ("Opcional — uma frase sobre o modo", "Optional — one line about the mode"),
    "modes.cfg.tab.apps": ("Programas do modo", "Mode programs"),
    "modes.cfg.tab.close": ("Fechar", "Close"),
    "modes.cfg.tab.settings": ("Ajustes", "Settings"),
    "modes.cfg.apps_hint": ("Marque os programas que você PODE usar neste modo. Nada é aberto "
                            "automaticamente: quando você abrir um deles, ele recebe prioridade, e o que "
                            "estiver em uso na frente recebe prioridade máxima.",
                            "Check the programs you MAY use in this mode. Nothing opens automatically: "
                            "when you open one, it gets priority, and the one in use up front gets the "
                            "highest priority."),
    "modes.cfg.close_hint": ("Marque os programas que devem FECHAR ao ativar o modo. Eles recebem o pedido "
                             "de fechar, como ao clicar no X — se algum pedir para salvar, nada é forçado.",
                             "Check the programs to CLOSE when the mode turns on. They're asked to close, "
                             "like clicking X — if one asks to save, nothing is forced."),
    "modes.opt.plan": ("Plano de energia", "Power plan"),
    "modes.opt.mute": ("Pausar notificações do Windows", "Pause Windows notifications"),
    "modes.opt.mute.tip": ("Os avisos deixam de aparecer na tela enquanto o modo estiver ativo.",
                           "Pop-up notifications stop while the mode is on."),
    "modes.opt.boost": ("Priorizar os programas do modo quando abertos", "Prioritize mode programs when open"),
    "modes.opt.boost.tip": ("Aberto: prioridade acima do normal. Em uso (na frente): prioridade alta. "
                            "Programas fora da lista não são alterados. Funciona enquanto o Performer "
                            "estiver aberto (pode ficar minimizado).",
                            "Open: above-normal priority. In use (in front): high priority. Programs "
                            "outside the list are untouched. Works while Performer is open (it can be "
                            "minimized)."),
    "modes.opt.index": ("Pausar a indexação de arquivos (pede administrador)",
                        "Pause file indexing (needs administrator)"),
    "modes.opt.index.tip": ("A pesquisa do Windows para de ler o disco em segundo plano. A busca por "
                            "arquivos fica mais lenta até você voltar ao normal.",
                            "Windows Search stops reading the disk in the background. File search is "
                            "slower until you go back to normal."),
    "modes.opt.effects": ("Reduzir efeitos visuais (animações e transparência)",
                          "Reduce visual effects (animations and transparency)"),
    "modes.opt.effects.tip": ("Janelas abrem e fecham sem animação e sem fundo translúcido: o Windows responde mais "
                              "rápido e sobra mais placa de vídeo para o que importa.",
                              "Windows open and close without animation or translucent backgrounds: Windows feels "
                              "snappier and the graphics card is freed for what matters."),
    "modes.opt.gamemode": ("Ligar o Modo de Jogo do Windows", "Turn on Windows Game Mode"),
    "modes.opt.gamemode.tip": ("O Windows prioriza o jogo e adia atualizações e tarefas em segundo plano enquanto você joga.",
                               "Windows prioritizes the game and postpones updates and background tasks while you play."),
    "modes.opt.gamedvr": ("Desligar a gravação em segundo plano do Xbox", "Turn off Xbox background recording"),
    "modes.opt.gamedvr.tip": ("Evita que o Windows fique gravando os últimos minutos do jogo o tempo todo (pesa na "
                              "placa de vídeo e no disco). A captura manual com Win+G continua funcionando.",
                              "Stops Windows from constantly recording the last minutes of gameplay (costs GPU and "
                              "disk). Manual capture with Win+G still works."),
    "modes.sum.effects": ("✨ efeitos reduzidos", "✨ effects reduced"),
    "modes.sum.gamemode": ("🎮 Modo de Jogo", "🎮 Game Mode"),
    "modes.sum.gamedvr": ("📹 sem gravação de fundo", "📹 no background recording"),
    "modes.step.tweak_animations": ("Desligar animações do Windows", "Turn off Windows animations"),
    "modes.step.tweak_transparency": ("Desligar a transparência do Windows", "Turn off Windows transparency"),
    "modes.step.tweak_game_mode": ("Ligar o Modo de Jogo do Windows", "Turn on Windows Game Mode"),
    "modes.step.tweak_game_dvr": ("Desligar a gravação em segundo plano do Xbox", "Turn off Xbox background recording"),
    "modes.restore.tweaks": ("Efeitos visuais, Modo de Jogo e gravação do Xbox voltam como estavam",
                             "Visual effects, Game Mode and Xbox recording return to how they were"),
    "modes.preparing": ("Preparando a prévia…", "Preparing preview…"),
    "modes.nothing": ("Nada a fazer: o sistema já está como este modo pede.",
                      "Nothing to do: the system is already set the way this mode asks."),
    "modes.confirm.title": ("Ativar {mode}? Isto será feito:", "Activate {mode}? This will happen:"),
    "modes.confirm.save": ("⚠ Salve seus trabalhos nos programas que serão fechados.",
                           "⚠ Save your work in the programs that will be closed."),
    "modes.confirm.undo": ("Tudo pode ser desfeito em “Voltar ao normal”.",
                           "Everything can be undone with “Back to normal”."),
    "modes.step.plan": ("Trocar o plano de energia: {frm} → {to}", "Switch power plan: {frm} → {to}"),
    "modes.step.close": ("Fechar: {names}", "Close: {names}"),
    "modes.step.mute": ("Pausar as notificações do Windows", "Pause Windows notifications"),
    "modes.step.boost": ("Priorizar quando abertos: {names}", "Prioritize when open: {names}"),
    "modes.step.index": ("Pausar a indexação de arquivos", "Pause file indexing"),
    "modes.needs_admin": ("(o Windows vai pedir permissão)", "(Windows will ask for permission)"),
    "modes.applying": ("Aplicando…", "Applying…"),
    "modes.done": ("Modo ativado.", "Mode activated."),
    "modes.partial": ("Algumas ações não funcionaram:\n{e}", "Some actions didn't work:\n{e}"),
    "modes.active": ("<b>{mode} ativo</b> desde {since}. O Performer guardou como o sistema estava.",
                     "<b>{mode} active</b> since {since}. Performer saved how the system was."),
    "modes.not_closed": ("Não fecharam (podem estar pedindo para salvar): {names}",
                         "Didn't close (may be asking to save): {names}"),
    "modes.restore.title": ("Voltar ao normal? Isto será desfeito:", "Go back to normal? This will be undone:"),
    "modes.restore.plan": ("Plano de energia volta para: {name}", "Power plan returns to: {name}"),
    "modes.restore.mute": ("Notificações voltam a aparecer", "Notifications come back"),
    "modes.restore.index": ("Indexação de arquivos volta a funcionar (pode pedir permissão)",
                            "File indexing resumes (may ask for permission)"),
    "modes.restore.boost": ("Prioridade dos programas do modo volta ao normal", "Mode programs return to normal priority"),
    "modes.restore.nothing": ("Nenhuma configuração foi alterada.", "No settings were changed."),
    "modes.restore.reopen": ("Reabrir os {n} programas que foram fechados", "Reopen the {n} programs that were closed"),
    "modes.restoring": ("Restaurando…", "Restoring…"),
    "modes.restored": ("Sistema de volta ao normal.", "System back to normal."),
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
    # Saúde do sistema
    "health.diag": ("Diagnóstico", "Diagnosis"),
    "health.recheck": ("Verificar de novo", "Check again"),
    "health.checking": ("Verificando o sistema…", "Checking the system…"),
    "health.shutdowns": ("{n} desligamento(s) inesperado(s) nos últimos {days} dias",
                         "{n} unexpected shutdown(s) in the last {days} days"),
    "health.shutdowns.detail": ("O PC apagou sem desligar corretamente (falta de energia, fonte ou travamento). "
                                "Último registrado ao religar em {last}.",
                                "The PC turned off without shutting down properly (power loss, PSU or freeze). "
                                "Last one logged on restart at {last}."),
    "health.shutdowns.none": ("Nenhum desligamento inesperado nos últimos {days} dias",
                              "No unexpected shutdowns in the last {days} days"),
    "health.bsod": ("{n} tela(s) azul(is)", "{n} blue screen(s)"),
    "health.bsod.detail": ("Última em {last}.", "Last one at {last}."),
    "health.bsod.none": ("Nenhuma tela azul", "No blue screens"),
    "health.whea": ("{n} erro(s) de hardware", "{n} hardware error(s)"),
    "health.whea.detail": ("O processador, a memória ou o barramento relataram erros ao Windows.",
                           "The CPU, memory or bus reported errors to Windows."),
    "health.whea.none": ("Nenhum erro de hardware registrado", "No hardware errors logged"),
    "health.disks": ("{n} disco(s) saudáveis", "{n} healthy disk(s)"),
    "health.disks.bad": ("{n} disco(s) com problema — faça backup", "{n} disk(s) failing — back up your data"),
    "health.disks.admin": ("Temperatura e desgaste aparecem ao abrir como administrador.",
                           "Temperature and wear show when running as administrator."),
    "health.wear": ("desgaste {w}%", "wear {w}%"),
    "health.space.ok": ("Espaço livre suficiente", "Enough free space"),
    "health.space.low": ("{n} unidade(s) com menos de 10% livre", "{n} drive(s) under 10% free"),
    "health.volume": ("{drive} {label} — {free} livres de {size} ({pct}%)",
                      "{drive} {label} — {free} free of {size} ({pct}%)"),
    "health.reboot": ("Reinício pendente", "Restart pending"),
    "health.reboot.detail": ("Uma atualização do Windows está esperando o PC reiniciar para terminar.",
                             "A Windows update is waiting for a restart to finish."),
    "health.reboot.none": ("Nenhum reinício pendente", "No restart pending"),
    "health.restore.unknown": ("Pontos de restauração", "Restore points"),
    "health.restore.admin": ("Visíveis ao abrir como administrador.", "Visible when running as administrator."),
    "health.restore.ok": ("{n} ponto(s) de restauração", "{n} restore point(s)"),
    "health.restore.last": ("Mais recente: {last}.", "Most recent: {last}."),
    "health.restore.none": ("Nenhum ponto de restauração", "No restore points"),
    "health.restore.none.detail": ("Crie um antes de reparos ou mudanças grandes no sistema.",
                                   "Create one before repairs or big system changes."),
    "health.uptime": ("Ligado há {h} h", "Up for {h} h"),
    "health.repairs": ("Reparos do Windows", "Windows repairs"),
    "health.repairs.desc": ("Ferramentas oficiais da Microsoft que procuram e corrigem arquivos corrompidos "
                            "do sistema e erros no disco. Seus arquivos pessoais não são alterados.",
                            "Official Microsoft tools that find and fix corrupted system files and disk "
                            "errors. Your personal files are not changed."),
    "health.admin.note": ("Os reparos exigem permissão de administrador.", "Repairs require administrator rights."),
    "health.full": ("Verificação completa (recomendado)", "Full check (recommended)"),
    "health.step.restore": ("Criar ponto de restauração", "Create restore point"),
    "health.step.dism": ("Reparar imagem do Windows (DISM)", "Repair Windows image (DISM)"),
    "health.step.sfc": ("Verificar arquivos do sistema (SFC)", "Check system files (SFC)"),
    "health.step.chkdsk": ("Verificar disco C: (CHKDSK)", "Check disk C: (CHKDSK)"),
    "health.step.restore.time": ("cerca de 1 min", "about 1 min"),
    "health.step.dism.time": ("5 a 20 min", "5 to 20 min"),
    "health.step.sfc.time": ("10 a 20 min", "10 to 20 min"),
    "health.step.chkdsk.time": ("2 a 10 min", "2 to 10 min"),
    "health.step.restore.tip": ("Uma cópia das configurações do sistema para voltar atrás, se precisar.",
                                "A snapshot of system settings to roll back if needed."),
    "health.step.dism.tip": ("Repara a cópia interna do Windows usada pelo SFC (baixa arquivos do Windows Update se precisar).",
                             "Repairs Windows' internal copy used by SFC (downloads files from Windows Update if needed)."),
    "health.step.sfc.tip": ("Procura arquivos do sistema corrompidos e os substitui pela cópia correta.",
                            "Finds corrupted system files and replaces them with the correct copy."),
    "health.step.chkdsk.tip": ("Procura erros no disco C: sem precisar reiniciar.",
                               "Looks for errors on drive C: without restarting."),
    "health.confirm.title": ("Executar estes reparos?", "Run these repairs?"),
    "health.confirm.note": ("Você pode continuar usando o PC enquanto roda, mas ele pode ficar um pouco mais lento. "
                            "Não desligue o computador até terminar.",
                            "You can keep using the PC meanwhile, but it may be a bit slower. Don't turn the "
                            "computer off until it finishes."),
    "health.confirm.start": ("Iniciar", "Start"),
    "health.running": ("Executando: {step} (leva {time})…", "Running: {step} (takes {time})…"),
    "health.finished": ("Reparos concluídos. Veja o resultado abaixo.", "Repairs finished. See the results below."),
    "health.log": ("Mostrar detalhes técnicos", "Show technical details"),
    "health.res.ok": ("nenhum problema encontrado", "no problems found"),
    "health.res.repaired": ("problemas encontrados e corrigidos", "problems found and fixed"),
    "health.res.problem": ("encontrou problemas que não conseguiu corrigir — veja os detalhes",
                           "found problems it couldn't fix — see details"),
    "health.res.error": ("não foi possível executar — veja os detalhes", "couldn't run — see details"),
    "health.res.skipped": ("ignorado", "skipped"),
    "health.res.restore.ok": ("ponto de restauração criado", "restore point created"),
    "health.res.restore.skipped": ("já existe um ponto criado nas últimas 24 h (o Windows só permite um por dia)",
                                   "a point was already created in the last 24 h (Windows allows one per day)"),
    "health.res.restore.error": ("não foi criado — a Proteção do Sistema pode estar desligada no disco C:",
                                 "not created — System Protection may be off on drive C:"),
    "health.res.chkdsk.problem": ("encontrou erros que exigem reparo ao reiniciar (chkdsk /f)",
                                  "found errors that need a repair on restart (chkdsk /f)"),
    "app.close.working": ("Um reparo ainda está em andamento. Fechar o Performer agora não interrompe o reparo, "
                          "mas você não verá o resultado. Fechar mesmo assim?",
                          "A repair is still running. Closing Performer won't stop it, but you won't see the "
                          "result. Close anyway?"),
    # Limpeza
    "clean.temp_user": ("Arquivos temporários do usuário", "User temporary files"),
    "clean.temp_user.desc": ("Restos de instalações e programas. Só os com mais de 24 h, para não atrapalhar o que está em uso.",
                             "Leftovers from installers and programs. Only those older than 24 h, so nothing in use is affected."),
    "clean.temp_windows": ("Arquivos temporários do Windows", "Windows temporary files"),
    "clean.temp_windows.desc": ("A pasta Temp do sistema. Também só com mais de 24 h.",
                                "The system Temp folder. Also only older than 24 h."),
    "clean.crash": ("Relatórios de erro e despejos de memória", "Error reports and memory dumps"),
    "clean.crash.desc": ("Gerados quando um programa ou o Windows trava. Não servem para nada depois de criados.",
                         "Created when a program or Windows crashes. Useless once created."),
    "clean.wu": ("Downloads antigos do Windows Update", "Old Windows Update downloads"),
    "clean.wu.desc": ("Instaladores de atualizações já aplicadas. O Windows baixa de novo se precisar.",
                      "Installers of updates already applied. Windows downloads again if needed."),
    "clean.delivery": ("Cache da Otimização de Entrega", "Delivery Optimization cache"),
    "clean.delivery.desc": ("Cópias de atualizações que o Windows compartilha. Removido pela ferramenta oficial do Windows.",
                            "Copies of updates Windows shares. Removed with Windows' official tool."),
    "clean.browsers": ("Cache dos navegadores", "Browser caches"),
    "clean.browsers.desc": ("Só o cache (Chrome, Edge, Opera GX, Brave, Firefox). Senhas, histórico, cookies e favoritos não são tocados.",
                            "Cache only (Chrome, Edge, Opera GX, Brave, Firefox). Passwords, history, cookies and bookmarks are untouched."),
    "clean.shaders": ("Cache de shaders (DirectX / NVIDIA)", "Shader cache (DirectX / NVIDIA)"),
    "clean.shaders.desc": ("Os jogos recriam este cache sozinhos, mas as primeiras partidas depois podem engasgar. Limpe só se precisar de espaço ou um jogo apresentar falhas gráficas.",
                           "Games rebuild it, but the first matches afterwards may stutter. Clean only if you need space or a game shows graphical glitches."),
    "clean.thumbs": ("Miniaturas do Explorer", "Explorer thumbnails"),
    "clean.thumbs.desc": ("Prévias de imagens nas pastas. O Windows recria quando você abrir as pastas.",
                          "Image previews in folders. Windows recreates them when you open the folders."),
    "clean.recycle": ("Lixeira", "Recycle Bin"),
    "clean.recycle.desc": ("Arquivos que você já apagou. Depois de esvaziar, não dá para recuperar.",
                           "Files you already deleted. Once emptied, they can't be recovered."),
    "clean.select.all": ("Marcar todos", "Select all"),
    "clean.select.recommended": ("Só recomendados", "Recommended only"),
    "clean.recent": ("Incluir temporários recentes (menos de 24 h)", "Include recent temporary files (under 24 h)"),
    "clean.recent.tip": ("Apaga também arquivos temporários criados hoje. Pode atrapalhar uma instalação ou "
                         "atualização em andamento — feche os programas antes.",
                         "Also deletes temporary files created today. May disrupt an installation or update "
                         "in progress — close your programs first."),
    "clean.warn.recent": ("⚠ Temporários recentes incluídos: feche instalações e atualizações em andamento.",
                          "⚠ Recent temporary files included: close any installation or update in progress."),
    "clean.scanning": ("Analisando…", "Analyzing…"),
    "clean.rescan": ("Analisar de novo", "Analyze again"),
    "clean.btn": ("Limpar", "Clean"),
    "clean.empty": ("vazio", "empty"),
    "clean.needs_admin": ("requer administrador", "needs administrator"),
    "clean.close_first": ("Feche {names} para limpar.", "Close {names} to clean."),
    "clean.admin.note": ("Alguns itens do Windows só podem ser analisados e limpos como administrador.",
                         "Some Windows items can only be analyzed and cleaned as administrator."),
    "clean.total": ("Selecionado: {size} em {n} item(ns)", "Selected: {size} in {n} item(s)"),
    "clean.confirm.title": ("Limpar {size}?", "Clean {size}?"),
    "clean.confirm.note": ("Arquivos em uso são pulados automaticamente. Nada fora destas pastas é apagado.",
                           "Files in use are skipped automatically. Nothing outside these folders is deleted."),
    "clean.warn.recycle": ("⚠ A Lixeira será esvaziada: esses arquivos não poderão ser recuperados.",
                           "⚠ The Recycle Bin will be emptied: those files can't be recovered."),
    "clean.warn.shaders": ("⚠ Cache de shaders: as primeiras partidas dos jogos podem engasgar até ele ser recriado.",
                           "⚠ Shader cache: the first game matches may stutter until it's rebuilt."),
    "clean.running": ("Limpando: {item}…", "Cleaning: {item}…"),
    "clean.done": ("Limpeza concluída: {size} liberados.", "Cleanup finished: {size} freed."),
    "clean.skipped": ("{n} arquivo(s) estavam em uso e foram pulados — é normal. Eles saem numa próxima limpeza.",
                      "{n} file(s) were in use and skipped — that's normal. They'll go in a later cleanup."),
    # Inicialização
    "start.col.name": ("Programa", "Program"),
    "start.col.state": ("Situação", "Status"),
    "start.col.advice": ("Recomendação", "Recommendation"),
    "start.col.source": ("Origem", "Source"),
    "start.col.command": ("Comando", "Command"),
    "start.on": ("Ativado", "Enabled"),
    "start.off": ("Desativado", "Disabled"),
    "start.advice.disable": ("Pode desativar", "Can disable"),
    "start.advice.optional": ("Desative se não precisa", "Disable if not needed"),
    "start.advice.keep": ("Manter ativado", "Keep enabled"),
    "start.advice.disable.tip": ("Não precisa abrir sozinho: o programa funciona normalmente quando você abrir.",
                                 "Doesn't need to start by itself: it works normally when you open it."),
    "start.advice.optional.tip": ("Desative se você não precisa dele assim que liga o PC.",
                                  "Disable it if you don't need it right when the PC starts."),
    "start.advice.keep.tip": ("Segurança, drivers, áudio ou sincronização de arquivos: melhor deixar ligado.",
                              "Security, drivers, audio or file sync: better keep it on."),
    "start.src.hkcu": ("Registro (usuário)", "Registry (user)"),
    "start.src.hklm": ("Registro (todos)", "Registry (all users)"),
    "start.src.hklm32": ("Registro (todos, 32 bits)", "Registry (all users, 32-bit)"),
    "start.src.user_folder": ("Pasta Inicializar", "Startup folder"),
    "start.src.common_folder": ("Pasta Inicializar (todos)", "Startup folder (all users)"),
    "start.src.store": ("App da Microsoft Store", "Microsoft Store app"),
    "start.count": ("{on} de {total} programas abrem com o Windows", "{on} of {total} programs start with Windows"),
    "start.banner": ("{n} programa(s) abrem com o Windows sem necessidade e deixam o início mais lento.",
                     "{n} program(s) start with Windows unnecessarily and slow down startup."),
    "start.banner.none": ("Nada desnecessário abre com o Windows. 👍", "Nothing unnecessary starts with Windows. 👍"),
    "start.bulk": ("Desativar recomendados", "Disable recommended"),
    "start.bulk.confirm": ("Desativar estes programas na inicialização?", "Disable these programs at startup?"),
    "start.bulk.failed": ("Não foi possível alterar: {names}", "Couldn't change: {names}"),
    "start.disable": ("Desativar", "Disable"),
    "start.enable": ("Ativar", "Enable"),
    "start.confirm.disable": ("Desativar “{name}” na inicialização?", "Disable “{name}” at startup?"),
    "start.confirm.enable": ("Ativar “{name}” na inicialização?", "Enable “{name}” at startup?"),
    "start.confirm.note": ("Nada é apagado: o programa só deixa de abrir sozinho ao ligar o PC. Dá para reverter "
                           "aqui ou no Gerenciador de Tarefas. Vale a partir do próximo início do Windows.",
                           "Nothing is deleted: the program just stops opening by itself. You can undo it here "
                           "or in Task Manager. Takes effect on the next Windows start."),
    "start.need_admin": ("Este item vale para todos os usuários e só pode ser alterado como administrador.",
                         "This item applies to all users and can only be changed as administrator."),
    "start.store_locked": ("Este app da Store só pode ser ativado pelo próprio app.",
                           "This Store app can only be enabled from the app itself."),
    # Monitor
    "mon.cpu": ("Processador", "Processor"),
    "mon.gpu": ("Placa de vídeo", "Graphics card"),
    "mon.ram": ("Memória", "Memory"),
    "mon.disk": ("Discos", "Disks"),
    "mon.net": ("Rede (download)", "Network (download)"),
    "mon.temps": ("Temperaturas", "Temperatures"),
    "mon.cpu.detail": ("{n} threads · a mais ocupada em {busiest}%", "{n} threads · busiest at {busiest}%"),
    "mon.gpu.detail": ("{temp} °C · {power} W · {clock} MHz<br>Memória de vídeo: {vram}",
                       "{temp} °C · {power} W · {clock} MHz<br>Video memory: {vram}"),
    "mon.gpu.none": ("Leitura disponível para placas NVIDIA.", "Reading available for NVIDIA cards."),
    "mon.ram.detail": ("{used} de {total} em uso", "{used} of {total} in use"),
    "mon.disk.detail": ("Leitura {r} · Escrita {w}", "Read {r} · Write {w}"),
    "mon.net.detail": ("↓ {down} · ↑ {up}", "↓ {down} · ↑ {up}"),
    "mon.temp.gpu": ("Placa de vídeo: {t} °C", "Graphics card: {t} °C"),
    "mon.temp.acpi": ("Placa-mãe (sensor ACPI): {t} °C", "Motherboard (ACPI sensor): {t} °C"),
    "mon.temp.disk": ("Disco {name}: {t} °C", "Disk {name}: {t} °C"),
    "mon.temp.disk_admin": ("A temperatura dos discos aparece ao abrir como administrador.",
                            "Disk temperatures show when running as administrator."),
    "mon.temp.hottest": ("Mais quente agora: {hw}", "Hottest right now: {hw}"),
    "mon.fan.stopped": ("parada (0 RPM)", "stopped (0 RPM)"),
    "mon.temp.word": ("Temperatura", "Temperature"),
    "mon.sensors": ("Temperaturas e ventoinhas", "Temperatures and fans"),
    "mon.sensors.none": ("Lendo sensores…", "Reading sensors…"),
    "mon.grp.cpu": ("processador", "processor"),
    "mon.grp.board": ("placa-mãe", "motherboard"),
    "mon.grp.gpu": ("placa de vídeo", "graphics card"),
    "mon.grp.ram": ("memória", "memory"),
    "mon.grp.disk": ("disco", "disk"),
    "mon.grp.psu": ("fonte", "power supply"),
    "mon.grp.cooler": ("refrigeração", "cooling"),
    "mon.adv.btn": ("Ativar sensores avançados", "Enable advanced sensors"),
    "mon.adv.need_driver": ("Processador, placa-mãe (VRM, chipset), ventoinhas do gabinete e discos precisam do "
                            "driver de leitura PawnIO, que é opcional.",
                            "Processor, motherboard (VRM, chipset), case fans and disks need the optional PawnIO "
                            "reading driver."),
    "mon.adv.need_admin": ("Driver instalado. Abra como administrador para ver processador, placa-mãe e discos.",
                           "Driver installed. Run as administrator to see processor, motherboard and disks."),
    "mon.adv.ok": ("", ""),
    "mon.adv.missing": ("Leitor de sensores não encontrado nesta instalação.", "Sensor reader not found in this installation."),
    "mon.adv.confirm.title": ("Instalar o driver de sensores PawnIO?", "Install the PawnIO sensor driver?"),
    "mon.adv.confirm.text": ("• É um driver assinado pelo autor (namazso), usado por ferramentas conhecidas como "
                             "LibreHardwareMonitor e FanControl.\n"
                             "• Ele só LÊ sensores de temperatura e ventoinhas; o Performer não altera nada do hardware.\n"
                             "• Roda no núcleo do Windows, por isso o Windows pede permissão de administrador.\n"
                             "• Pode ser removido quando quiser em Configurações → Aplicativos → PawnIO.",
                             "• It's a driver signed by its author (namazso), used by well-known tools such as "
                             "LibreHardwareMonitor and FanControl.\n"
                             "• It only READS temperature and fan sensors; Performer doesn't change any hardware.\n"
                             "• It runs in the Windows kernel, so Windows asks for administrator permission.\n"
                             "• You can remove it anytime in Settings → Apps → PawnIO."),
    "mon.adv.done": ("Sensores avançados ativados.", "Advanced sensors enabled."),
    "mon.adv.done_admin": ("Driver instalado. Abra o Performer como administrador para ver todos os sensores.",
                           "Driver installed. Run Performer as administrator to see every sensor."),
    "mon.adv.failed": ("Não foi possível instalar o driver: {e}", "Couldn't install the driver: {e}"),
    "mon.temp.cpu_note": ("A temperatura do processador AMD/Intel exige um driver especial que o Windows não "
                          "expõe; o Performer não instala drivers por segurança.",
                          "AMD/Intel CPU temperature needs a special driver Windows doesn't expose; "
                          "Performer doesn't install drivers for safety."),
    "mon.procs": ("Programas que mais consomem agora", "Programs using the most right now"),
    "mon.col.proc": ("Programa", "Program"),
    "mon.col.cpu": ("Processador", "CPU"),
    "mon.col.ram": ("Memória", "Memory"),
    "mon.gpu.idle_hint": ("💡 A placa de vídeo está no clock máximo mesmo quase parada (gasta energia e esquenta à toa). "
                          "No Painel de Controle NVIDIA → Gerenciar configurações 3D → “Modo de gerenciamento de energia”, "
                          "use “Normal” ou “Otimizado”. Monitores com taxa de atualização muito alta também podem causar isso.",
                          "💡 The graphics card is at max clock while almost idle (wastes power and heat). In NVIDIA "
                          "Control Panel → Manage 3D settings → “Power management mode”, use “Normal” or “Optimal”. "
                          "Very high refresh-rate monitors can also cause this."),
    # Atualizações
    "upd.title": ("Atualizações", "Updates"),
    "upd.auto": ("Verificar se há uma versão nova ao abrir o programa", "Check for a new version when the app opens"),
    "upd.check": ("Verificar agora", "Check now"),
    "upd.checking": ("Verificando…", "Checking…"),
    "upd.latest": ("Você está com a versão mais recente.", "You have the latest version."),
    "upd.offline": ("Não foi possível verificar agora (sem internet?).", "Couldn't check right now (no internet?)."),
    "upd.status.new": ("Versão {v} disponível.", "Version {v} available."),
    "upd.available": ("🎉 Nova versão {v} disponível.", "🎉 New version {v} available."),
    "upd.available.dev": ("🎉 Nova versão {v} disponível no GitHub (atualização automática só na versão instalada).",
                          "🎉 New version {v} on GitHub (automatic update only in the installed version)."),
    "upd.install": ("Atualizar agora", "Update now"),
    "upd.later": ("Depois", "Later"),
    "upd.confirm": ("Baixar e instalar a versão {v}? O Performer fecha, atualiza e abre de novo sozinho "
                    "(menos de 1 minuto). Suas configurações e modos são mantidos.",
                    "Download and install version {v}? Performer closes, updates and reopens by itself "
                    "(under a minute). Your settings and modes are kept."),
    "upd.failed": ("Não foi possível baixar a atualização:\n{e}", "Couldn't download the update:\n{e}"),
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
