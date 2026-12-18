# Hook de SessionStart do Claudinho de mesa (o único hook "command"; os outros eventos vão por
# hook "http" direto para o claudinho.pyw, em http://127.0.0.1:47790/evento, só no próprio PC).
# Abre o Claudinho se ele não estiver aberto (ele mesmo garante uma cópia só) e apara o
# eventos.jsonl. Nunca bloqueia nada: sai sempre com 0 e sem saída.
# Para não abrir sozinho: crie um arquivo vazio SEM_CLAUDINHO nesta pasta.
import os
import subprocess
import sys

DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DIR, 'eventos.jsonl')
LIMITE = 2 * 1024 * 1024  # passou disso, guarda só o fim


def python():
    try:
        with open(os.path.join(DIR, 'python.txt'), encoding='utf-8') as f:
            p = f.read().strip()
        if p:
            return p
    except OSError:
        pass
    return sys.executable


def abrir():
    if os.path.exists(os.path.join(DIR, 'SEM_CLAUDINHO')):
        return
    try:
        extra = {}
        if sys.platform == 'win32':
            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
            extra['creationflags'] = 0x00000008 | 0x00000200 | 0x08000000
        else:
            extra['start_new_session'] = True
        subprocess.Popen([python(), os.path.join(DIR, 'claudinho.pyw')], cwd=DIR, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **extra)
    except Exception:
        pass


def aparar():
    try:
        tam = os.path.getsize(OUT)
        if tam < LIMITE:
            return
        with open(OUT, 'rb') as f:
            f.seek(tam - LIMITE // 4)
            resto = f.read().decode('utf-8', 'ignore')
        with open(OUT, 'w', encoding='utf-8') as f:
            f.write(resto[resto.find('\n') + 1:])
    except OSError:
        pass


if '--abrir' in sys.argv:  # chamado pelo instalador para abrir na hora
    abrir()
else:
    try:  # o Claude Code manda os dados da sessão pela entrada; só lemos para não travar o pipe
        if sys.stdin:
            sys.stdin.read()
    except Exception:
        pass
    abrir()
    aparar()
sys.exit(0)
