"""Executa funções demoradas fora da tela, sem travar a janela."""
from PySide6.QtCore import QThread, Signal

_running: set = set()


class _Task(QThread):
    done = Signal(object)
    failed = Signal(object)

    def __init__(self, fn, args, kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs

    def run(self):
        try:
            self.done.emit(self.fn(*self.args, **self.kwargs))
        except Exception as exc:  # noqa: BLE001 — repassado para a interface
            self.failed.emit(exc)


def run_async(fn, *args, on_done=None, on_error=None, **kwargs):
    task = _Task(fn, args, kwargs)
    if on_done:
        task.done.connect(on_done)
    if on_error:
        task.failed.connect(on_error)
    _running.add(task)
    task.finished.connect(lambda: _running.discard(task))
    task.start()
    return task
