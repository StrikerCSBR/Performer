# StrikerCSBR - Performer

Otimizador de sistema para Windows 10/11, com interface gráfica, que você abre quando precisa.
*A Windows 10/11 system optimizer with a friendly GUI that you open whenever you need it.*

**O Performer lê tudo livremente, mas nunca altera nada sem mostrar o que vai fazer e pedir sua confirmação.**

## Instalação

1. Baixe o `Performer-Setup-x.y.z.exe` mais recente em **[Releases](https://github.com/StrikerCSBR/Performer/releases)**.
2. Execute. Não precisa de administrador nem de Python instalado — funciona em um Windows recém-formatado.
3. Na primeira vez, o Windows pode mostrar **“O Windows protegeu o computador”** (o programa não tem assinatura digital paga). Clique em **Mais informações → Executar assim mesmo**.

O Performer verifica sozinho se há uma versão nova ao abrir e atualiza com um clique (dá para desligar em Configurações).

## O que ele faz

| Aba | Recursos |
|---|---|
| **Início** | Resumo do PC em segundos: cada ponto de atenção com um botão que leva direto à solução e a opção de **ignorar** (o aviso volta se algo novo acontecer ou piorar) |
| **Tour guiado** | Na primeira abertura, destaca cada parte do programa e explica em poucas palavras (pode ser revisto em Configurações) |
| **Programas** | Lista completa (tradicionais e Microsoft Store), tamanho real, busca, recomendação (*Pode remover / Remova se não usa / Manter*), desinstalação de **vários de uma vez** (modo rápido opcional) e **busca de restos** (pastas, atalhos e registro — pastas vão para a Lixeira e o registro ganha backup) |
| **Modos** | Modo Normal de fábrica + modos criados por você (Gamer, Design...): programas priorizados quando abertos, programas fechados ao ativar, plano de energia, notificações, indexação — e **Voltar ao normal** |
| **Saúde do sistema** | Desligamentos inesperados, telas azuis, erros de hardware, saúde dos discos, espaço livre; reparos oficiais (ponto de restauração, DISM, SFC, CHKDSK) com andamento |
| **Hardware e drivers** | Inventário completo, drivers com erro ou antigos, versão mais recente do driver NVIDIA e busca no Windows Update (sem instalar nada) |
| **Inicialização** | O que abre com o Windows, com ativar/desativar reversível (o mesmo mecanismo do Gerenciador de Tarefas) |
| **Discos** (em Saúde do sistema) | SMART de cada disco como o CrystalDiskInfo (Bom/Atenção/Ruim, vida útil, horas ligado, tabela completa) e testes como o HDDScan: leitura de superfície com mapa de blocos e escrita + verificação num arquivo temporário (nunca apaga dados); **velocidade comparada com a especificação de fábrica**; no modo Avançado, **apagar o disco inteiro** (com várias confirmações; nunca o disco do Windows) |
| **Monitor** | CPU, GPU (qualquer marca: NVIDIA, AMD ou Intel, inclusive vídeo integrado), memória, discos, rede e temperaturas em tempo real; programas que mais consomem; **monitor compacto** sempre visível com **FPS de qualquer jogo** (itens à escolha, atalho Ctrl+Shift+O) |
| **Limpeza** | Temporários, relatórios de erro, caches (Windows Update, navegadores, shaders), miniaturas e Lixeira — você escolhe o que apagar |
| **Configurações** | Tema claro/escuro/igual ao Windows, português/inglês, modo Simples/Avançado, tamanho do texto, permissão única ao abrir, atualizações |

Ações que exigem administrador (reparos, itens do sistema) pedem a permissão do Windows só quando você as usa.

## Desenvolvimento

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m performer                 # abre o programa
.venv\Scripts\python -m performer --selftest r.json   # testa todas as leituras (nada é alterado)
powershell -ExecutionPolicy Bypass -File packaging\build.ps1   # gera dist\Performer-Setup-x.y.z.exe
```

O instalador é gerado com PyInstaller + [Inno Setup 6](https://jrsoftware.org/isinfo.php). Para publicar uma
atualização: aumente `__version__` em `performer/__init__.py`, gere o instalador e crie uma *release* `vX.Y.Z`
anexando o `Performer-Setup-X.Y.Z.exe`.

Tecnologia: Python, PySide6 (Qt), psutil.
