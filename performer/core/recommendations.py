"""Recomendações de remoção: lista curada e conservadora.

Só entram itens conhecidos. Na dúvida, o item fica de fora — o Performer nunca recomenda
remover Xbox/serviços de jogos, Loja, extensões de mídia, drivers ou componentes do sistema.
"""
import re
from dataclasses import dataclass

SAFE = "safe"          # pode remover sem impacto no uso normal
OPTIONAL = "optional"  # remova se você não usa


@dataclass(frozen=True)
class Advice:
    level: str
    reason_pt: str
    reason_en: str

    def reason(self, lang: str) -> str:
        return self.reason_pt if lang == "pt" else self.reason_en


def _a(level, pt, en):
    return Advice(level, pt, en)


# Apps da Microsoft Store, pelo nome do pacote (Get-AppxPackage .Name)
STORE = {
    # Pré-instalados que quase ninguém usa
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
    # Úteis para alguns, dispensáveis para outros
    "Clipchamp.Clipchamp": _a(OPTIONAL, "Editor de vídeo simples. Remova se usa outro editor (ex.: DaVinci).",
                              "Simple video editor. Remove if you use another editor (e.g. DaVinci)."),
    "Microsoft.Todos": _a(OPTIONAL, "Lista de tarefas. Remova se não usa.", "Task list. Remove if unused."),
    "Microsoft.PowerAutomateDesktop": _a(OPTIONAL, "Automação de tarefas. Remova se não usa.",
                                         "Task automation. Remove if unused."),
    "Microsoft.OutlookForWindows": _a(OPTIONAL, "Novo Outlook. Remova se usa o e-mail pelo navegador ou outro programa.",
                                      "New Outlook. Remove if you use webmail or another client."),
    "Microsoft.WindowsSoundRecorder": _a(OPTIONAL, "Gravador de som. Remova se não usa.", "Sound recorder. Remove if unused."),
    "Microsoft.YourPhone": _a(OPTIONAL, "Vincular ao Celular. Remova se não conecta o celular ao PC.",
                              "Phone Link. Remove if you don't connect your phone."),
    "MSTeams": _a(OPTIONAL, "Teams pessoal. Remova se não usa.", "Personal Teams. Remove if unused."),
    "MicrosoftTeams": _a(OPTIONAL, "Teams pessoal. Remova se não usa.", "Personal Teams. Remove if unused."),
    "MicrosoftCorporationII.QuickAssist": _a(OPTIONAL, "Assistência remota. Remova se ninguém acessa seu PC para ajudar.",
                                             "Remote assistance. Remove if nobody helps you remotely."),
    "MicrosoftCorporationII.MicrosoftFamily": _a(OPTIONAL, "Controle dos pais. Remova se não usa.",
                                                 "Parental controls. Remove if unused."),
    "Microsoft.Copilot": _a(OPTIONAL, "Assistente Copilot. Remova se não usa.", "Copilot assistant. Remove if unused."),
    "Microsoft.WindowsAlarms": _a(OPTIONAL, "Relógio e alarmes. Remova se não usa.", "Clock & alarms. Remove if unused."),
}

# Prefixos de pacotes de terceiros que vêm pré-instalados (jogos, redes sociais)
STORE_PREFIXES = {
    "king.com.": _a(SAFE, "Jogo pré-instalado (Candy Crush e similares).", "Preinstalled game (Candy Crush etc.)."),
    "Disney.": _a(OPTIONAL, "Atalho pré-instalado. Remova se não usa.", "Preinstalled shortcut. Remove if unused."),
    "BytedancePte.Ltd.TikTok": _a(OPTIONAL, "Atalho pré-instalado. Remova se não usa.", "Preinstalled shortcut. Remove if unused."),
    "Facebook.": _a(OPTIONAL, "Atalho pré-instalado. Remova se não usa.", "Preinstalled shortcut. Remove if unused."),
    "AmazonVideo.PrimeVideo": _a(OPTIONAL, "Atalho pré-instalado. Remova se não usa.", "Preinstalled shortcut. Remove if unused."),
}

# Programas tradicionais, pelo nome exibido
DESKTOP = [
    (re.compile(r"\bmcafee\b", re.I), _a(OPTIONAL,
     "Antivírus pré-instalado. O Windows Defender já protege — remova se não é assinante.",
     "Preinstalled antivirus. Windows Defender already protects you — remove if you're not subscribed.")),
    (re.compile(r"\bnorton\b", re.I), _a(OPTIONAL,
     "Antivírus pré-instalado. O Windows Defender já protege — remova se não é assinante.",
     "Preinstalled antivirus. Windows Defender already protects you — remove if you're not subscribed.")),
    (re.compile(r"wildtangent", re.I), _a(SAFE, "Jogos com anúncios pré-instalados.", "Preinstalled ad-supported games.")),
    (re.compile(r"booking\.com", re.I), _a(SAFE, "Atalho de propaganda pré-instalado.", "Preinstalled ad shortcut.")),
]


def advise(kind: str, ident: str, name: str) -> Advice | None:
    if kind == "store":
        if ident in STORE:
            return STORE[ident]
        for prefix, advice in STORE_PREFIXES.items():
            if ident.startswith(prefix):
                return advice
        return None
    for pattern, advice in DESKTOP:
        if pattern.search(name):
            return advice
    return None
