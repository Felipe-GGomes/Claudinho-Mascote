"""consumo: parte do Claudinho (ver claudinho_app/__init__.py)."""
from datetime import datetime
import json
import os
import re
import threading
import time


# consumo de tokens ----------------------------------------------------------------------
# Lê os logs das conversas do Claude Code (~/.claude/projects/**/*.jsonl) aos poucos, numa
# thread separada, e soma tokens por dia e respostas por modelo.
def pastas_projetos():
    casa = os.path.expanduser('~')
    pastas = []
    for d in (os.environ.get('CLAUDE_CONFIG_DIR') or '').split(','):
        if d.strip():
            pastas.append(os.path.join(d.strip(), 'projects'))
    pastas += [os.path.join(casa, '.config', 'claude', 'projects'), os.path.join(casa, '.claude', 'projects')]
    unicas = []
    for d in pastas:
        if d not in unicas and os.path.isdir(d):
            unicas.append(d)
    return unicas


def nome_modelo(m):
    """claude-opus-4-5-20251101 -> Opus 4.5"""
    m = re.sub(r'-\d{8}$', '', re.sub(r'^claude-', '', m or ''))
    partes = m.split('-')
    familia = next((x for x in partes if x.isalpha()), None)
    nums = [x for x in partes if x.isdigit()]
    if not familia:
        return m or '?'
    return familia.capitalize() + (' ' + '.'.join(nums) if nums else '')


def dia_local(ts):
    try:
        return datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone().strftime('%Y-%m-%d')
    except Exception:
        return time.strftime('%Y-%m-%d')


def tokens_fmt(n):
    for lim, suf in ((1e9, ' bi'), (1e6, ' mi'), (1e3, ' mil')):
        if n >= lim:
            return f'{n / lim:.1f}'.replace('.', ',') + suf
    return str(n)


class Consumo:
    CAMPOS = ('input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')

    def __init__(self):
        self.arquivos = {}  # caminho -> (posição lida, pedaço de linha que sobrou)
        self.vistos = {}  # arquivo -> hashes das respostas já contadas (a mesma resposta se repete no log)
        self.arq_atual = ''
        self.dias = {}  # 'AAAA-MM-DD' -> [tokens, respostas, {modelo: respostas}]
        self.trava = threading.Lock()
        self.achou = False
        threading.Thread(target=self.rodar, daemon=True).start()

    def rodar(self):
        while True:
            try:
                pastas = pastas_projetos()
                self.achou = bool(pastas)
                # só importa o mês atual e os últimos 7 dias: log parado há mais que isso nem é aberto
                corte = time.time() - 40 * 86400
                for pasta in pastas:
                    for raiz, _, nomes in os.walk(pasta):
                        for n in nomes:
                            if n.endswith('.jsonl'):
                                self.ler(os.path.join(raiz, n), corte)
            except Exception:
                pass
            time.sleep(8)

    def ler(self, arq, corte=0):
        try:
            st = os.stat(arq)
        except OSError:
            return
        tam = st.st_size
        pos, resto = self.arquivos.get(arq, (0, b''))
        if st.st_mtime < corte and pos == 0:
            return  # antigo e nunca lido: fora da conta
        if st.st_mtime < time.time() - 86400:
            self.vistos.pop(arq, None)  # parado há um dia: não precisa mais lembrar das respostas dele
        if tam < pos:
            pos, resto = 0, b''
        if tam == pos:
            return
        self.arq_atual = arq
        try:
            with open(arq, 'rb') as f:
                f.seek(pos)
                while pos < tam:  # em pedaços de 1 MB: nunca carrega o arquivo inteiro na memória
                    bloco = f.read(min(1 << 20, tam - pos))
                    if not bloco:
                        break
                    pos += len(bloco)
                    linhas = (resto + bloco).split(b'\n')
                    resto = linhas.pop()
                    for ln in linhas:
                        if b'"usage"' not in ln:
                            continue
                        try:
                            self.contar(json.loads(ln.decode('utf-8')))
                        except (ValueError, UnicodeDecodeError):
                            continue
        except OSError:
            pass
        self.arquivos[arq] = (pos, resto if len(resto) < (4 << 20) else b'')

    def contar(self, o):
        if o.get('type') != 'assistant':
            return
        msg = o.get('message') or {}
        uso, modelo = msg.get('usage'), msg.get('model')
        if not uso or not modelo or modelo == '<synthetic>':
            return
        chave = f"{msg.get('id', '')}:{o.get('requestId', '')}"
        if chave != ':':
            h = hash(chave)
            vistos = self.vistos.setdefault(self.arq_atual, set())
            if h in vistos:
                return
            vistos.add(h)
        tokens = sum(int(uso.get(k) or 0) for k in self.CAMPOS)
        with self.trava:
            d = self.dias.setdefault(dia_local(o.get('timestamp') or ''), [0, 0, {}])
            d[0] += tokens
            d[1] += 1
            d[2][modelo] = d[2].get(modelo, 0) + 1

    def resumo(self):
        hoje = time.strftime('%Y-%m-%d')
        mes = hoje[:7]
        h, m, modelos = [0, 0], [0, 0], {}
        with self.trava:
            for dia, (tok, resp, mods) in self.dias.items():
                if dia == hoje:
                    h[0] += tok
                    h[1] += resp
                if dia.startswith(mes):
                    m[0] += tok
                    m[1] += resp
                    for k, v in mods.items():
                        modelos[k] = modelos.get(k, 0) + v
        fav = None
        if modelos:
            top = max(modelos, key=modelos.get)
            fav = (nome_modelo(top), round(100 * modelos[top] / sum(modelos.values())))
        from datetime import date, timedelta
        with self.trava:
            semana = [self.dias.get((date.today() - timedelta(days=6 - i)).isoformat(), [0])[0] for i in range(7)]
        return {'achou': self.achou, 'hoje': h, 'mes': m, 'favorito': fav, 'semana': semana}
