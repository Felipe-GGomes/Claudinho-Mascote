"""sistema_win: parte do Claudinho (ver claudinho_app/__init__.py)."""
import os
import sys
from .constantes import ARQ_PYW


# iniciar com o Windows -------------------------------------------------------------------
CHAVE_RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'


def comando_inicio():
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), 'pythonw.exe')
    if os.path.exists(w):
        exe = w
    return f'"{exe}" "{ARQ_PYW}"'


def inicia_com_windows():
    if sys.platform != 'win32':
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as k:
            winreg.QueryValueEx(k, 'Claudinho')
        return True
    except OSError:
        return False


def definir_inicio(ligar):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
            if ligar:
                winreg.SetValueEx(k, 'Claudinho', 0, winreg.REG_SZ, comando_inicio())
            else:
                try:
                    winreg.DeleteValue(k, 'Claudinho')
                except OSError:
                    pass
    except OSError:
        pass


def tela_cheia():
    """True quando o Windows está segurando notificações por causa de um app em tela cheia,
    jogo ou modo de apresentação (SHQueryUserNotificationState: 2, 3 ou 4)."""
    if sys.platform != 'win32':
        return False
    try:
        import ctypes
        estado = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(estado)) != 0:
            return False
        return estado.value in (2, 3, 4)
    except Exception:
        return False
