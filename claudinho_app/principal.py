"""principal: parte do Claudinho (ver claudinho_app/__init__.py)."""
import socket
import sys
from .constantes import PORTA_UNICA
from .eventos import ouvir
from .nucleo import Claudinho


def ja_aberto():
    """Uma cópia só por máquina. No Windows, um mutex com nome (portas podem estar reservadas
    pelo Docker/Hyper-V); fora dele, uma porta local."""
    global _trava
    if sys.platform == 'win32':
        import ctypes
        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        _trava = k32.CreateMutexW(None, False, 'Local\\ClaudinhoTAGAT')
        return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
    _trava = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        _trava.bind(('127.0.0.1', PORTA_UNICA))
        return False
    except OSError:
        return True


def main():
    if ja_aberto() or not ouvir():
        return
    Claudinho().raiz.mainloop()
