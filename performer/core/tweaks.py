"""Ajustes do Windows usados pelos Modos (todos reversíveis e sem administrador) e pela Saúde (HAGS).

Cada ajuste sabe ler o estado atual e aplicar um novo; o modo guarda o estado anterior e o
"Voltar ao normal" devolve exatamente o que estava antes.
"""
import ctypes
import winreg
from ctypes import wintypes

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
SPIF = 0x01 | 0x02  # grava e avisa os programas da mudança


def _reg_get(hive, path, name, default):
    try:
        with winreg.OpenKey(hive, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return default


def _reg_set(hive, path, name, value):
    with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))


# ------------------------------------------------------------------ animações (SystemParametersInfo)

class _AnimationInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("iMinAnimate", ctypes.c_int)]


def _spi():
    return ctypes.windll.user32.SystemParametersInfoW


def animations_on() -> bool:
    info = _AnimationInfo(ctypes.sizeof(_AnimationInfo), 0)
    _spi()(0x0048, info.cbSize, ctypes.byref(info), 0)            # SPI_GETANIMATION (minimizar/maximizar)
    client = wintypes.BOOL()
    _spi()(0x1042, 0, ctypes.byref(client), 0)                     # SPI_GETCLIENTAREAANIMATION
    return bool(info.iMinAnimate) or bool(client.value)


def set_animations(on: bool):
    info = _AnimationInfo(ctypes.sizeof(_AnimationInfo), 1 if on else 0)
    _spi()(0x0049, info.cbSize, ctypes.byref(info), SPIF)          # SPI_SETANIMATION
    _spi()(0x1043, 0, ctypes.c_void_p(1 if on else 0), SPIF)       # SPI_SETCLIENTAREAANIMATION


# ------------------------------------------------------------------ ajustes de registro (usuário atual)

_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_GAMEBAR = r"Software\Microsoft\GameBar"
_GAMEDVR = r"Software\Microsoft\Windows\CurrentVersion\GameDVR"
_GAMECONFIG = r"System\GameConfigStore"


def transparency_on() -> bool:
    return _reg_get(HKCU, _PERSONALIZE, "EnableTransparency", 1) != 0


def set_transparency(on: bool):
    _reg_set(HKCU, _PERSONALIZE, "EnableTransparency", 1 if on else 0)
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 0x0002, 1000, None)


def game_mode_on() -> bool:
    return _reg_get(HKCU, _GAMEBAR, "AutoGameModeEnabled", 1) != 0  # o padrão do Windows é ligado


def set_game_mode(on: bool):
    _reg_set(HKCU, _GAMEBAR, "AutoGameModeEnabled", 1 if on else 0)
    _reg_set(HKCU, _GAMEBAR, "AllowAutoGameMode", 1 if on else 0)


def game_dvr_on() -> bool:
    return (_reg_get(HKCU, _GAMECONFIG, "GameDVR_Enabled", 1) != 0
            or _reg_get(HKCU, _GAMEDVR, "AppCaptureEnabled", 1) != 0)


def set_game_dvr(on: bool):
    _reg_set(HKCU, _GAMECONFIG, "GameDVR_Enabled", 1 if on else 0)
    _reg_set(HKCU, _GAMEDVR, "AppCaptureEnabled", 1 if on else 0)


# Ajustes usados pelos Modos: nome -> (ler estado, aplicar estado)
TWEAKS = {
    "animations": (animations_on, set_animations),
    "transparency": (transparency_on, set_transparency),
    "game_mode": (game_mode_on, set_game_mode),
    "game_dvr": (game_dvr_on, set_game_dvr),
}


# ------------------------------------------------------------------ HAGS (permanente, administrador + reiniciar)

_GRAPHICS = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"


def hags_state() -> str:
    """on, off ou unsupported (o driver de vídeo não oferece o recurso)."""
    mode = _reg_get(HKLM, _GRAPHICS, "HwSchMode", None)
    if mode is None:
        return "off"
    return "on" if mode == 2 else "off"


def set_hags(on: bool):
    _reg_set(HKLM, _GRAPHICS, "HwSchMode", 2 if on else 1)  # exige administrador; vale após reiniciar
