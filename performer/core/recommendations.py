"""Classificação de cada programa quanto à remoção.

Três níveis:
- SAFE ("Pode remover"): dispensável para quase todo mundo (pré-instalados sem uso).
- OPTIONAL ("Remova se não usa"): tudo o que o Windows não precisa para funcionar.
- KEEP ("Manter"): necessário ao Windows, aos drivers ou a outros programas.

Na dúvida sobre um componente do sistema, o item fica como KEEP.
"""
import re
from dataclasses import dataclass

SAFE = "safe"
OPTIONAL = "optional"
KEEP = "keep"
LEVELS = (SAFE, OPTIONAL, KEEP)


@dataclass(frozen=True)
class Advice:
    level: str
    reason_pt: str
    reason_en: str

    def reason(self, lang: str) -> str:
        return self.reason_pt if lang == "pt" else self.reason_en


def _a(level, pt, en):
    return Advice(level, pt, en)


GENERIC = _a(OPTIONAL, "Não é necessário para o Windows funcionar. Remova se não usa.",
             "Windows doesn't need it to work. Remove it if you don't use it.")

# ------------------------------------------------------------------ motivos reutilizados
_RUNTIME = _a(KEEP, "Biblioteca usada por outros programas e jogos. Remover pode impedir que eles abram.",
              "Library used by other programs and games. Removing it may stop them from opening.")
_DRIVER = _a(KEEP, "Driver ou componente de hardware. Remover pode fazer um dispositivo parar de funcionar.",
             "Driver or hardware component. Removing it may stop a device from working.")
_SYSTEM = _a(KEEP, "Componente do Windows. Necessário para o sistema funcionar corretamente.",
             "Windows component. Needed for the system to work properly.")
_BASIC = _a(KEEP, "App básico do Windows (abre arquivos, capturas, cálculos). Sem ele, alguns arquivos "
                  "ficam sem programa para abrir.",
            "Basic Windows app (opens files, screenshots, calculations). Without it, some files have "
            "no app to open them.")
_CODEC = _a(KEEP, "Extensão de mídia: permite ao Windows abrir vídeos e imagens nesse formato.",
            "Media extension: lets Windows open videos and images in this format.")
_GAMES = _a(KEEP, "Usado pelos jogos para login Xbox e conquistas. Remover pode impedir jogos de abrir.",
            "Used by games for Xbox sign-in and achievements. Removing it may stop games from opening.")
_OFFICE = _a(KEEP, "Componente do Office instalado. Só sai junto com o Office.",
             "Component of the installed Office. Only remove it together with Office.")

# ------------------------------------------------------------------ apps da Store (nome do pacote)
STORE = {
    # Manter
    "Microsoft.WindowsStore": _a(KEEP, "Microsoft Store: necessária para instalar e atualizar apps.",
                                 "Microsoft Store: needed to install and update apps."),
    "Microsoft.StorePurchaseApp": _a(KEEP, "Compras da Microsoft Store.", "Microsoft Store purchases."),
    "Microsoft.DesktopAppInstaller": _a(KEEP, "Instalador de apps e winget do Windows.",
                                        "Windows app installer and winget."),
    "Microsoft.Winget.Source": _a(KEEP, "Catálogo do winget, usado para instalar e atualizar programas.",
                                  "winget catalog, used to install and update programs."),
    "Microsoft.MicrosoftEdge.Stable": _a(KEEP, "O Windows depende do Edge para várias funções.",
                                         "Windows relies on Edge for several features."),
    "Microsoft.ApplicationCompatibilityEnhancements": _SYSTEM,
    "Microsoft.StartExperiencesApp": _SYSTEM,
    "aimgr": _SYSTEM,
    "AIToolkit.Inference.Agent": _SYSTEM,
    "Microsoft.Windows.Photos": _BASIC,
    "Microsoft.WindowsNotepad": _BASIC,
    "Microsoft.Paint": _BASIC,
    "Microsoft.WindowsCalculator": _BASIC,
    "Microsoft.ScreenSketch": _BASIC,
    "Microsoft.ZuneMusic": _BASIC,
    "Microsoft.WindowsCamera": _BASIC,
    "Microsoft.WindowsTerminal": _BASIC,
    "Microsoft.Xbox.TCUI": _GAMES,
    "Microsoft.XboxIdentityProvider": _GAMES,
    "NVIDIACorp.NVIDIAControlPanel": _a(KEEP, "Painel de controle do driver da placa de vídeo NVIDIA.",
                                        "NVIDIA graphics driver control panel."),
    "AppUp.IntelGraphicsExperience": _a(KEEP, "Painel de controle do vídeo Intel (resolução, cores, energia).",
                                        "Intel graphics control panel (resolution, colors, power)."),
    "AdvancedMicroDevicesInc-2.AMDRadeonSoftware": _a(KEEP, "Painel de controle da placa de vídeo AMD.",
                                                      "AMD graphics card control panel."),
    "Microsoft.Office.ActionsServer": _OFFICE,
    "Microsoft.OfficePushNotificationUtility": _OFFICE,
    # Pode remover: pré-instalados que quase ninguém usa
    "Microsoft.BingNews": _a(SAFE, "Notícias do MSN pré-instaladas.", "Preinstalled MSN news."),
    "Microsoft.BingWeather": _a(SAFE, "Previsão do tempo pré-instalada; o navegador ou o celular fazem o mesmo.",
                                "Preinstalled weather app; your browser or phone does the same."),
    "Microsoft.BingFinance": _a(SAFE, "App de finanças do MSN, descontinuado.", "Discontinued MSN finance app."),
    "Microsoft.BingSports": _a(SAFE, "App de esportes do MSN, descontinuado.", "Discontinued MSN sports app."),
    "Microsoft.BingTravel": _a(SAFE, "App de viagens do MSN, descontinuado.", "Discontinued MSN travel app."),
    "Microsoft.GetHelp": _a(SAFE, "Atalho para o suporte online da Microsoft.", "Shortcut to Microsoft online support."),
    "Microsoft.Getstarted": _a(SAFE, "Dicas do Windows para iniciantes.", "Windows tips for beginners."),
    "Microsoft.MicrosoftSolitaireCollection": _a(SAFE, "Jogos de cartas com anúncios.", "Card games with ads."),
    "Microsoft.WindowsFeedbackHub": _a(SAFE, "Envio de sugestões à Microsoft.", "Sends feedback to Microsoft."),
    "Microsoft.MicrosoftOfficeHub": _a(
        SAFE, "App “Microsoft 365 Copilot” (antigo Office Hub): só atalhos e propaganda do Microsoft 365. "
              "O Office instalado e o Copilot do Windows não dependem dele.",
        "“Microsoft 365 Copilot” app (formerly Office Hub): just Microsoft 365 shortcuts and ads. "
        "Your installed Office and Windows Copilot don't depend on it."),
    "Microsoft.People": _a(SAFE, "Contatos, descontinuado.", "Contacts app, discontinued."),
    "Microsoft.WindowsMaps": _a(SAFE, "Mapas, descontinuado.", "Maps app, discontinued."),
    "Microsoft.SkypeApp": _a(SAFE, "Skype foi encerrado pela Microsoft.", "Skype was shut down by Microsoft."),
    "Microsoft.MixedReality.Portal": _a(SAFE, "Só serve para óculos de realidade mista.", "Only for mixed-reality headsets."),
    "Microsoft.Microsoft3DViewer": _a(SAFE, "Visualizador 3D raramente usado.", "Rarely used 3D viewer."),
    "Microsoft.3DBuilder": _a(SAFE, "Editor 3D descontinuado.", "Discontinued 3D editor."),
    "Microsoft.Print3D": _a(SAFE, "Impressão 3D da Microsoft, descontinuado.", "Discontinued Microsoft 3D printing app."),
    "Microsoft.ZuneVideo": _a(SAFE, "Filmes e TV, descontinuado.", "Movies & TV, discontinued."),
    "Microsoft.Messaging": _a(SAFE, "Mensagens antigo, sem uso.", "Legacy messaging app."),
    "Microsoft.Wallet": _a(SAFE, "Carteira antiga, sem uso.", "Legacy wallet app."),
    "Microsoft.OneConnect": _a(SAFE, "Planos de dados móveis, sem uso em PC.", "Mobile data plans, unused on PCs."),
    "Microsoft.549981C3F5F10": _a(SAFE, "Cortana, descontinuada.", "Cortana, discontinued."),
    "Microsoft.Windows.DevHome": _a(SAFE, "Dev Home foi descontinuado pela Microsoft.", "Dev Home was discontinued by Microsoft."),
    # Remova se não usa — com motivo específico
    "Clipchamp.Clipchamp": _a(OPTIONAL, "Editor de vídeo simples. Remova se usa outro editor (ex.: DaVinci).",
                              "Simple video editor. Remove if you use another editor (e.g. DaVinci)."),
    "Microsoft.GamingApp": _a(OPTIONAL, "App Xbox: necessário para Game Pass e jogos da Microsoft Store.",
                              "Xbox app: needed for Game Pass and Microsoft Store games."),
    "Microsoft.XboxGamingOverlay": _a(OPTIONAL, "Xbox Game Bar (Win+G): gravação e capturas em jogos.",
                                      "Xbox Game Bar (Win+G): in-game recording and screenshots."),
    "Microsoft.XboxSpeechToTextOverlay": _a(OPTIONAL, "Legendas de voz em chats de jogos (acessibilidade).",
                                            "Voice captions for game chat (accessibility)."),
    "MicrosoftWindows.Client.WebExperience": _a(OPTIONAL, "Widgets da barra de tarefas (notícias, clima).",
                                                "Taskbar widgets (news, weather)."),
    "Microsoft.WidgetsPlatformRuntime": _a(OPTIONAL, "Base dos Widgets. Só é usada se você usa os Widgets.",
                                           "Widgets runtime. Only used if you use Widgets."),
    "Microsoft.BingSearch": _a(OPTIONAL, "Resultados do Bing na pesquisa do menu Iniciar.",
                               "Bing results in Start menu search."),
    "Microsoft.YourPhone": _a(OPTIONAL, "Vincular ao Celular. Remova se não conecta o celular ao PC.",
                              "Phone Link. Remove if you don't connect your phone."),
    "MicrosoftWindows.CrossDevice": _a(OPTIONAL, "Integração com o celular (parte do Vincular ao Celular).",
                                       "Phone integration (part of Phone Link)."),
    "Microsoft.OneDriveSync": _a(OPTIONAL, "Sincronização do OneDrive. Remova se não usa o OneDrive.",
                                 "OneDrive sync. Remove if you don't use OneDrive."),
    "Microsoft.OneDrive.Photos": _a(OPTIONAL, "Fotos do OneDrive. Remova se não usa o OneDrive.",
                                    "OneDrive photos. Remove if you don't use OneDrive."),
    "MicrosoftCorporationII.QuickAssist": _a(OPTIONAL, "Assistência remota. Remova se ninguém acessa seu PC para ajudar.",
                                             "Remote assistance. Remove if nobody helps you remotely."),
    "WinRAR.ShellExtension": _a(OPTIONAL, "Menu do botão direito do WinRAR. Sai junto com o WinRAR.",
                                "WinRAR right-click menu. Goes away together with WinRAR."),
    "MicrosoftCorporationII.WindowsHDRCalibration": _a(OPTIONAL, "Calibração de HDR. Só útil com monitor HDR.",
                                                       "HDR calibration. Only useful with an HDR monitor."),
}

STORE_KEEP_PATTERNS = [
    (re.compile(r"^Microsoft\..*Extensions?$", re.I), _CODEC),
    (re.compile(r"^Microsoft\.LanguageExperiencePack"), _a(KEEP, "Idioma do Windows.", "Windows display language.")),
    (re.compile(r"^Microsoft\.Ink\.Handwriting"), _a(KEEP, "Reconhecimento de escrita do Windows.",
                                                     "Windows handwriting recognition.")),
    (re.compile(r"WinAppRuntime|WindowsAppRuntime|VCLibs|NET\.Native|UI\.Xaml"), _RUNTIME),
]

STORE_PREFIXES = {
    "king.com.": _a(SAFE, "Jogo pré-instalado (Candy Crush e similares).", "Preinstalled game (Candy Crush etc.)."),
}

# ------------------------------------------------------------------ programas tradicionais (nome exibido)
DESKTOP_KEEP = [
    (re.compile(r"visual c\+\+|redistributable|\.net (runtime|framework)|desktop runtime|"
                r"directx|webview2|windows app runtime|vulkan run|physx|gameinput", re.I), _RUNTIME),
    (re.compile(r"\bdriver\b|pacote de driver|chipset|realtek|intel\(r\)|amd software|"
                r"\bwinusb\b|libusb", re.I), _DRIVER),
    (re.compile(r"^microsoft edge$|update health tools|^fotos$|^photos$", re.I), _SYSTEM),
]

# Atualizadores/painéis extras das placas de vídeo (qualquer marca): o driver funciona sem eles.
# Vêm antes da regra de drivers ("Intel(R) Driver & Support Assistant" tem "driver" no nome).
GPU_TOOLS = (re.compile(r"^nvidia app\b|geforce experience|driver (&|and) support assistant|^amd adrenalin", re.I),
             _a(OPTIONAL, "Atualizador e painel extra da placa de vídeo. Ajuda a manter o driver em dia e a gravar "
                          "jogos; o vídeo funciona sem ele. Remova se não usa.",
                "Extra updater and panel for the graphics card. Helps keep the driver current and record games; "
                "video works without it. Remove if you don't use it."))

DESKTOP_SPECIFIC = [
    (re.compile(r"assistente de instala[cç][aã]o do windows|windows 11 installation assistant", re.I),
     _a(SAFE, "Só serve para atualizar para o Windows 11 — você já está nele.",
        "Only used to upgrade to Windows 11 — you're already on it.")),
    (re.compile(r"wildtangent", re.I), _a(SAFE, "Jogos com anúncios pré-instalados.", "Preinstalled ad-supported games.")),
    (re.compile(r"booking\.com", re.I), _a(SAFE, "Atalho de propaganda pré-instalado.", "Preinstalled ad shortcut.")),
    (re.compile(r"\bmcafee\b|\bnorton\b", re.I), _a(OPTIONAL,
     "Antivírus pré-instalado. O Windows Defender já protege — remova se não é assinante.",
     "Preinstalled antivirus. Windows Defender already protects you — remove if you're not subscribed.")),
    (re.compile(r"\baura\b|armoury crate|rog live|asus framework|gamesdk service", re.I), _a(OPTIONAL,
     "Software da ASUS para iluminação RGB e ajustes da placa-mãe. Remova se não usa esses recursos.",
     "ASUS software for RGB lighting and motherboard tweaks. Remove if you don't use those features.")),
    (re.compile(r"^microsoft onedrive$", re.I), _a(OPTIONAL,
     "Sincronização de arquivos na nuvem. Remova se não usa o OneDrive.",
     "Cloud file sync. Remove if you don't use OneDrive.")),
    (re.compile(r"^nvidia app|geforce experience|frameview", re.I), _a(OPTIONAL,
     "Ferramenta extra da NVIDIA (o driver continua funcionando sem ela). Útil para atualizar o driver "
     "e gravar jogos.",
     "Extra NVIDIA tool (the driver keeps working without it). Useful for driver updates and game capture.")),
]


def advise(kind: str, ident: str, name: str) -> Advice:
    if kind == "store":
        if ident in STORE:
            return STORE[ident]
        for pattern, advice in STORE_KEEP_PATTERNS:
            if pattern.search(ident):
                return advice
        for prefix, advice in STORE_PREFIXES.items():
            if ident.startswith(prefix):
                return advice
        return GENERIC
    if GPU_TOOLS[0].search(name):
        return GPU_TOOLS[1]
    for pattern, advice in DESKTOP_KEEP:
        if pattern.search(name):
            return advice
    for pattern, advice in DESKTOP_SPECIFIC:
        if pattern.search(name):
            return advice
    return GENERIC
