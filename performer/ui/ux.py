"""Facilidades de uso compartilhadas: modo Simples/Avançado e avisos discretos ("toasts")."""
from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractButton, QComboBox, QGraphicsOpacityEffect, QLabel, QPushButton, QToolButton, QWidget,
)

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


def polish_tree(root: QWidget):
    """Cursor de mãozinha em tudo que é clicável e botões que só recebem foco pelo teclado (Tab): o anel de
    foco aparece para quem navega pelo teclado, e não a cada clique. Aplicado quando a aba ou janela aparece
    (observar todos os eventos do programa deixava a interface mais lenta)."""
    if root is None:
        return
    for w in [root, *root.findChildren(QWidget)]:
        if isinstance(w, (QAbstractButton, QComboBox)):
            if w.cursor().shape() != Qt.PointingHandCursor:
                w.setCursor(Qt.PointingHandCursor)
            if isinstance(w, (QPushButton, QToolButton)) and w.focusPolicy() != Qt.TabFocus:
                w.setFocusPolicy(Qt.TabFocus)
        elif w.objectName() == "nav":
            w.viewport().setCursor(Qt.PointingHandCursor)


_installed = False


def install_interaction(app):
    """Janelas de diálogo recebem o polimento ao abrir (exec)."""
    global _installed
    if _installed:
        return
    _installed = True
    from PySide6.QtWidgets import QDialog, QMessageBox
    for cls in (QDialog, QMessageBox):
        original = cls.exec

        def exec_(self, _original=original):
            polish_tree(self)
            return _original(self)
        cls.exec = exec_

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
    color = {"ok": c["ok"], "warn": c["warn"], "info": c["accent_fg"]}.get(kind, c["ok"])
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
