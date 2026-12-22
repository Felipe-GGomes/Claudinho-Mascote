"""atalhos: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import os
import re
import sys
import threading
from .constantes import DIR


# atalhos de teclado (.hk) ---------------------------------------------------------------
HK_MODS = {'ctrl': 2, 'control': 2, 'alt': 1, 'shift': 4, 'win': 8, 'windows': 8}


HK_TECLAS = {'space': 0x20, 'espaco': 0x20, 'enter': 0x0D, 'tab': 0x09, 'esc': 0x1B, 'up': 0x26, 'down': 0x28,
             'left': 0x25, 'right': 0x27, 'home': 0x24, 'end': 0x23, 'pgup': 0x21, 'pgdn': 0x22, 'insert': 0x2D,
             'delete': 0x2E, 'backspace': 0x08}


HK_ACOES = ('colar', 'copiar', 'abrir', 'ps', 'sql', 'senha', 'colar-ps', 'colar-sql', 'colar-senha')


HK_EXEMPLO = """# Atalhos do Claudinho (.hk). Uma linha por atalho:   atalho = ação: valor
# Mexeu aqui? Salva e ele recarrega sozinho em poucos segundos.
#
# Ações:
#   colar:  texto          escreve o texto onde o cursor estiver (use \\n para quebrar linha)
#   copiar: texto          só copia o texto
#   abrir:  endereço       abre um site, pasta ou programa
#   ps:     comando        roda um comando PowerShell e copia o resultado
#   colar-ps: comando      roda o PowerShell e cola o resultado
#   sql:    nome           copia um SQL do guardador (colar-sql: cola direto)
#   senha:  nome           copia uma senha guardada (colar-senha: cola direto)
#
# Teclas: ctrl, alt, shift, win + letra, número, F1..F12, space, enter, tab, esc, setas...
#
# Exemplos (tire o # do começo para ligar):
# ctrl+alt+1 = colar: Bom dia! Segue o retorno do chamado.
# ctrl+alt+g = abrir: https://github.com
# ctrl+alt+s = colar-senha: senha do dia
# ctrl+alt+d = ps: Get-Date -Format dd/MM/yyyy
"""


# funcionalidades que podem ganhar um atalho global: (id, nome no menu, método, atalho de fábrica)
ACOES_FIXAS = [
    ('jira', 'Jira: abrir a lista dos meus DEC', 'abrir_jira', 'ctrl+alt+j'),
    ('trabalhei', 'No que trabalhei hoje (conversas do Claude)', 'abrir_trabalhei', ''),
    ('atualizar', 'Procurar atualização no GitHub', 'procurar_atualizacao', ''),
    ('claude', 'Abrir o Claude', 'abrir_app', ''),
    ('conversar', 'Conversar com o Claudinho', 'abrir_conversa', ''),
    ('lista', 'Abrir / fechar a lista de informações', 'alternar', ''),
    ('sql', 'Guardador de SQL', 'abrir_sql', ''),
    ('ps', 'Comandos PowerShell', 'abrir_ps', ''),
    ('senhas', 'Senhas', 'abrir_senhas', ''),
    ('som', 'Silenciar / ligar os sons', 'alternar_som', ''),
    ('esconder', 'Esconder por 1 hora', 'esconder_1h', ''),
    ('dormir', 'Dormir agora', 'ir_dormir', ''),
    ('tela_toda', 'Andar pela tela toda (liga / desliga)', 'atalho_tela_toda', ''),
    ('fixar', 'Fixar aqui (liga / desliga)', 'atalho_fixar', ''),
    ('cesta', 'Cesta de basquete (liga / desliga)', 'atalho_cesta', ''),
    ('pomodoro', 'Começar um pomodoro de 25 min', 'atalho_pomodoro', ''),
    ('biscoito', 'Dar um biscoito', 'dar_biscoito', ''),
    ('visual', 'Sortear um visual', 'sortear_visual', ''),
    ('mascote', 'Trocar de mascote (Claudinho, Galinha, Gatinho)', 'trocar_mascote', ''),
    ('tema', 'Alternar tema claro / escuro (tudo)', 'atalho_tema', ''),
]


TECLAS_TK = {'return': 'enter', 'escape': 'esc', 'prior': 'pgup', 'next': 'pgdn', 'backspace': 'backspace',
             'delete': 'delete', 'insert': 'insert', 'home': 'home', 'end': 'end', 'left': 'left', 'right': 'right',
             'up': 'up', 'down': 'down', 'tab': 'tab', 'space': 'space'}


def parse_atalho(txt):
    """'ctrl+alt+1' -> (mods, vk) ou None se não entender."""
    mods, vk = 0, None
    for p in [p.strip().lower() for p in txt.split('+') if p.strip()]:
        if p in HK_MODS:
            mods |= HK_MODS[p]
        elif vk is not None:
            return None
        elif len(p) == 1 and (p.isalpha() and p.isascii() or p.isdigit()):
            vk = ord(p.upper())
        elif p in HK_TECLAS:
            vk = HK_TECLAS[p]
        elif re.fullmatch(r'f([1-9]|1\d|2[0-4])', p):
            vk = 0x70 + int(p[1:]) - 1
        else:
            return None
    if vk is None or not mods & 0b1011:  # precisa de Ctrl, Alt ou Win (só Shift atrapalharia a digitação)
        return None
    return mods, vk


def ler_hk(texto):
    """Lê o texto de um .hk. Devolve (atalhos, erros): atalhos = [{atalho, mods, vk, acao, valor}]."""
    itens, erros = [], []
    for n, linha in enumerate(texto.splitlines(), 1):
        s = linha.strip()
        if not s or s.startswith('#'):
            continue
        if '=' not in s or ':' not in s.split('=', 1)[1]:
            erros.append((n, 'esperava: atalho = ação: valor'))
            continue
        tecla, resto = s.split('=', 1)
        acao, valor = resto.split(':', 1)
        acao, valor, tecla = acao.strip().lower(), valor.strip(), tecla.strip()
        p = parse_atalho(tecla)
        if not p:
            erros.append((n, f'não entendi o atalho "{tecla}"'))
        elif acao not in HK_ACOES:
            erros.append((n, f'ação "{acao}" não existe'))
        elif not valor:
            erros.append((n, 'falta o valor depois dos dois pontos'))
        else:
            itens.append({'atalho': tecla, 'mods': p[0], 'vk': p[1], 'acao': acao, 'valor': valor})
    return itens, erros


def arquivos_hk():
    try:
        return sorted(os.path.join(DIR, n) for n in os.listdir(DIR) if n.lower().endswith('.hk'))
    except OSError:
        return []


class Atalhos:
    """Atalhos globais do Windows (RegisterHotKey) dos arquivos .hk. Cada vez que um é apertado,
    o número dele vai para a fila e o Claudinho executa no laço principal."""

    def __init__(self, fila):
        self.fila, self.tid, self.th, self.status = fila, None, None, {}

    def iniciar(self, itens):
        self.parar()
        self.status = {}
        if sys.platform != 'win32' or not itens:
            return
        pronto = threading.Event()

        def laco():
            import ctypes.wintypes as wt
            u, k = ctypes.windll.user32, ctypes.windll.kernel32
            msg = wt.MSG()
            u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # cria a fila de mensagens desta thread
            self.tid = k.GetCurrentThreadId()
            for n, it in enumerate(itens, 1):
                self.status[n] = bool(u.RegisterHotKey(None, n, it['mods'] | 0x4000, it['vk']))  # 0x4000: sem repetir
            pronto.set()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    self.fila.put(int(msg.wParam))
            for n in list(self.status):
                u.UnregisterHotKey(None, n)
        self.th = threading.Thread(target=laco, daemon=True)
        self.th.start()
        pronto.wait(2)

    def parar(self):
        if self.th and self.tid and sys.platform == 'win32':
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)  # WM_QUIT
            self.th.join(1)
        self.th = self.tid = None
