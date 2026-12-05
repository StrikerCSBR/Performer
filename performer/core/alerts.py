"""Avisos que a pessoa decidiu ignorar — a mesma regra em todo o programa:

- eventos com data (desligamentos inesperados, telas azuis): ignora os que já aconteceram e volta a
  avisar se acontecer um NOVO depois disso;
- contadores (erros de comunicação do disco, drivers antigos...): ignora o número atual e volta a
  avisar se ele SUBIR;
- os demais: ficam ignorados até a pessoa pedir para mostrar de novo.
"""
from performer.core.settings import Settings


def _prefs() -> Settings:
    return Settings()


def get(key: str):
    return _prefs().ignored.get(key)


def ignore(key: str, value):
    _prefs().ignore(key, value)


def unignore(key: str):
    _prefs().unignore(key)


def new_events(key: str, times: list[str]) -> tuple[list[str], int, str | None]:
    """(eventos novos, quantos foram ignorados, data até onde foi ignorado)."""
    base = get(key)
    until = base.get("until") if isinstance(base, dict) else None
    if not until:
        return list(times), 0, None
    new = [t for t in times if t > until]
    return new, len(times) - len(new), until


def over(key: str, value: float) -> bool:
    """Contador: True se deve avisar (nunca ignorado, ou passou do valor de quando foi ignorado)."""
    base = get(key)
    if not isinstance(base, dict) or "count" not in base:
        return True
    try:
        return float(value) > float(base["count"])
    except (TypeError, ValueError):
        return True


def is_ignored(key: str) -> bool:
    return get(key) is not None


# ------------------------------------------------------------------ discos (avisos do SMART)

def disk_key(model: str, note_key: str) -> str:
    return f"disk:{model}:{note_key}"


def note_value(values: dict) -> float:
    return float(values.get("v", 1)) if isinstance(values, dict) else 1.0


def split_disk_notes(d) -> tuple[list, list]:
    """(avisos a mostrar, avisos ignorados) de um disco."""
    shown, hidden = [], []
    for level, key, values in d.notes:
        k = disk_key(d.model, key)
        (shown if over(k, note_value(values)) else hidden).append((level, key, values))
    return shown, hidden


def disk_status(d) -> str:
    """Status para exibir: se todos os avisos que pesam (atenção/ruim) foram ignorados, conta como Bom."""
    if d.status not in ("caution", "bad"):
        return d.status
    shown, _ = split_disk_notes(d)
    return d.status if any(level in ("warn", "bad") for level, _, _ in shown) else "good"
