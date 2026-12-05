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


def track(thread: QThread) -> QThread:
    """Registra uma thread própria (reparos, limpeza, monitor) no controle de encerramento."""
    _running.add(thread)
    thread.finished.connect(lambda: _running.discard(thread))
    return thread


def hard_exit(code: int = 0):
    """Encerra o processo na hora, sem descarregar bibliotecas (o os._exit pode travar nesse momento
    quando algo do Windows/Qt ainda está carregado). Usado só quando uma tarefa não terminou a tempo."""
    import ctypes
    import sys
    sys.stdout.flush()
    sys.stderr.flush()
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    k32.TerminateProcess(k32.GetCurrentProcess(), int(code) & 0xFFFFFFFF)


def wait_all(timeout_ms: int = 3000) -> bool:
    """Espera as tarefas em andamento terminarem. Retorna False se alguma ainda estiver rodando."""
    deadline = timeout_ms
    for task in list(_running):
        if not task.wait(max(0, deadline)):
            return False
    return not any(t.isRunning() for t in list(_running))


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
