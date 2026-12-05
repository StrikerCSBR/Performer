"""Facilidades de uso compartilhadas: modo Simples/Avançado e avisos discretos ("toasts")."""
from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

from performer.ui import theme


class UiMode(QObject):
    """Simples = só o essencial, em linguagem do dia a dia. Avançado = todos os detalhes técnicos."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.advanced = False

    def set_advanced(self, on: bool):
        if on != self.advanced:
            self.advanced = on
            self.changed.emit()


mode = UiMode()

_ICONS = {"ok": "✓", "warn": "⚠", "info": "ℹ"}


def _alive(label) -> bool:
    try:
        return label.isVisible()
    except RuntimeError:  # já apagado
        return False


def toast(widget: QWidget | None, text: str, kind: str = "ok", ms: int = 4000):
    """Aviso no canto inferior direito da janela, que some sozinho (sem precisar clicar em OK)."""
    if widget is None:
        return
    win = widget.window()
    c = theme.current
    color = {"ok": c["ok"], "warn": c["warn"], "info": c["accent"]}.get(kind, c["ok"])
    old = getattr(win, "_toasts", [])
    label = QLabel(f"{_ICONS.get(kind, '•')}  {text}", win)
    label.setWordWrap(True)
    label.setMinimumWidth(320)
    label.setMaximumWidth(460)
    label.setAttribute(Qt.WA_TransparentForMouseEvents)
    label.setStyleSheet(f"background: {c['surface']}; color: {c['text']}; border: 1px solid {color}; "
                        f"border-left: 4px solid {color}; border-radius: 8px; padding: 12px 16px;")
    label.adjustSize()
    # Empilha acima dos avisos que ainda estão na tela
    old = [t for t in old if _alive(t)]
    bottom = win.height() - 24 - sum(t.height() + 8 for t in old)
    label.move(win.width() - label.width() - 24, bottom - label.height())
    effect = QGraphicsOpacityEffect(label)
    label.setGraphicsEffect(effect)
    label.show()
    label.raise_()
    win._toasts = old + [label]

    fade = QPropertyAnimation(effect, b"opacity", label)
    fade.setDuration(400)
    fade.setStartValue(1.0)
    fade.setEndValue(0.0)
    fade.setEasingCurve(QEasingCurve.InQuad)
    fade.finished.connect(label.deleteLater)
    QTimer.singleShot(ms, label, fade.start)
