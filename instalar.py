# Instala (ou remove) o Claudinho de mesa nesta máquina. Uma vez por computador:
#   python instalar.py            instala ou atualiza (pode rodar de novo quando atualizar os arquivos)
#   python instalar.py --remover  tira os hooks do Claude Code (os arquivos ficam)
#
# O que faz:
#   1. confere se este Python tem tkinter (no Mac precisa do Tk 8.6: brew install python-tk)
#   2. copia claudinho.pyw, a pasta claudinho_app/ e hook.py para ~/.claude/claudinho/
#   3. registra os hooks no ~/.claude/settings.json do Claude Code (com cópia do settings antes).
#      SessionStart abre o boneco; os outros eventos vão por http para ele (só no próprio PC).
#      Quem não usa o Claude Code pode ignorar: o boneco funciona do mesmo jeito.
#   4. abre o Claudinho na hora
# Não precisa de Node nem de administrador.
import json
import os
import shutil
import subprocess
import sys
import time

ORIGEM = os.path.dirname(os.path.abspath(__file__))
CASA = os.path.expanduser('~')
DESTINO = os.path.join(CASA, '.claude', 'claudinho')
SETTINGS = os.path.join(CASA, '.claude', 'settings.json')
URL = 'http://127.0.0.1:47790/evento'
EVENTOS_HTTP = ['SessionEnd', 'UserPromptSubmit', 'Stop', 'StopFailure', 'Notification', 'SubagentStart',
                'SubagentStop', 'PreToolUse', 'PreCompact', 'PostCompact']
remover = '--remover' in sys.argv


def barra(p):
    return p.replace('\\', '/')


def sair(msg):
    print('\n' + msg + '\n', file=sys.stderr)
    sys.exit(1)


def python_janela():
    """O Python que vai rodar o boneco: no Windows, o pythonw ao lado deste (abre sem console)."""
    exe = sys.executable
    if sys.platform == 'win32':
        w = os.path.join(os.path.dirname(exe), 'pythonw.exe')
        if os.path.exists(w):
            return w
    return exe


def nosso(grupo):
    for h in grupo.get('hooks') or []:
        cmd, url = str(h.get('command') or ''), str(h.get('url') or '')
        if 'claudinho/hook.' in cmd or ':47790/' in url:
            return True
    return False


def ler_settings():
    if not os.path.exists(SETTINGS):
        return {}
    with open(SETTINGS, encoding='utf-8-sig') as f:
        txt = f.read()
    quando = time.strftime('%Y%m%d%H%M%S')
    with open(SETTINGS + '.bak-claudinho-' + quando, 'w', encoding='utf-8') as f:
        f.write(txt)
    return json.loads(txt or '{}')


def gravar_settings(s):
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS, 'w', encoding='utf-8') as f:
        f.write(json.dumps(s, indent=2, ensure_ascii=False) + '\n')


try:
    s = ler_settings()
except ValueError:
    sair(f'O arquivo {SETTINGS} está com JSON inválido. Arrume ou apague ele e rode de novo.')
s['hooks'] = s.get('hooks') or {}
for ev in list(s['hooks']):
    s['hooks'][ev] = [g for g in s['hooks'][ev] if not nosso(g)]
    if not s['hooks'][ev]:
        del s['hooks'][ev]

if remover:
    if not s['hooks']:
        del s['hooks']
    gravar_settings(s)
    print('Claudinho removido do ~/.claude/settings.json. Para apagar os arquivos: ' + barra(DESTINO))
    print('Feche o boneco com o botão direito > Fechar o Claudinho.')
    sys.exit(0)

# 1. tkinter ---------------------------------------------------------------------------------
try:
    import tkinter
    tk_versao = float(tkinter.TkVersion)
except Exception:
    sair('Este Python não tem tkinter. Instale o Python 3 pelo python.org (marque "tcl/tk")\n'
         'ou rode: winget install -e --id Python.Python.3.13 --scope user')
if sys.platform == 'darwin' and tk_versao < 8.6:
    sair('Precisa do Tk 8.6. Instale com:\n  brew install python python-tk\ne rode este instalador de novo.')

# 2. arquivos --------------------------------------------------------------------------------
os.makedirs(DESTINO, exist_ok=True)
for f in ('claudinho.pyw', 'hook.py'):
    shutil.copyfile(os.path.join(ORIGEM, f), os.path.join(DESTINO, f))
shutil.rmtree(os.path.join(DESTINO, 'claudinho_app'), ignore_errors=True)  # o código fica nesta pasta (um módulo por assunto)
shutil.copytree(os.path.join(ORIGEM, 'claudinho_app'), os.path.join(DESTINO, 'claudinho_app'), ignore=shutil.ignore_patterns('__pycache__'))
for velho in ('hook.js',):  # restos da versão antiga, que usava Node
    try:
        os.remove(os.path.join(DESTINO, velho))
    except OSError:
        pass
py = python_janela()
with open(os.path.join(DESTINO, 'python.txt'), 'w', encoding='utf-8') as f:
    f.write(py + '\n')

# 3. hooks do Claude Code --------------------------------------------------------------------
comando = f'"{barra(py)}" "{barra(os.path.join(DESTINO, "hook.py"))}"'
s['hooks'].setdefault('SessionStart', []).append({'hooks': [{'type': 'command', 'command': comando, 'timeout': 5}]})
for ev in EVENTOS_HTTP:
    g = {'hooks': [{'type': 'http', 'url': URL, 'timeout': 2}]}
    if ev == 'PreToolUse':
        g['matcher'] = '*'
    s['hooks'].setdefault(ev, []).append(g)
gravar_settings(s)

# 4. abre agora ------------------------------------------------------------------------------
subprocess.run([py, os.path.join(DESTINO, 'hook.py'), '--abrir'], stdin=subprocess.DEVNULL,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print(f'''Claudinho instalado em {barra(DESTINO)}
  Python: {py}
  Hooks no ~/.claude/settings.json (cópia do anterior ao lado, .bak-claudinho-*).
  Ele aparece no canto da tela. Se você usa o Claude Code, ele também abre sozinho a cada
  sessão nova (as sessões que já estavam abertas só avisam o boneco depois de reabertas).''')
