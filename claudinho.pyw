# Claudinho de mesa: um Claude pequeno no canto da tela que acompanha todas as sessões do
# Claude Code abertas, de qualquer projeto, e avisa quando alguma precisa de você.
#
# Lê o eventos.jsonl que o hook.py desta pasta grava (registrado no ~/.claude/settings.json).
# Janela sem borda, sempre por cima, arrastável; o fundo é transparente e deixa o clique passar.
#
#   Clique no boneco: abre/fecha a lista por projeto.
#   Mouse por cima: o resumo.
#   Botão direito: silenciar, fechar.
#   Ligar na mão: pythonw ~/.claude/claudinho/claudinho.pyw  (o hook de SessionStart liga sozinho)
#
# Os eventos chegam por hooks do tipo "http" (settings global) num servidorzinho local, sem abrir
# processo nenhum por chamada. Cada evento também vai para eventos.jsonl, só para o boneco
# lembrar onde as sessões estavam se for fechado e aberto de novo.
import ctypes
import json
import os
import queue
import socket
import sys
import threading
import time
import re
import tkinter as tk
from datetime import datetime, timedelta
import socketserver

DIR = os.path.dirname(os.path.abspath(__file__))
ARQ = os.path.join(DIR, 'eventos.jsonl')
POS = os.path.join(DIR, 'claudinho.pos.json')
PORTA_UNICA = 47781  # só fora do Windows; no Windows a trava é um mutex
PORTA_HTTP = 47790  # onde os hooks entregam: http://127.0.0.1:47790/evento
CHEGADAS = queue.Queue()

LARANJA = '#D97757'
ESCURO = '#2B1A14'
AMARELO = '#F2C14E'
VERDE = '#5BB974'
CHAVE = '#010203'  # cor que vira transparente (Windows)
MAC = sys.platform == 'darwin'
FONTE = 'Segoe UI' if sys.platform == 'win32' else 'Helvetica Neue' if MAC else 'DejaVu Sans'
FUNDO_BALAO = '#1F1F1F'
VERSAO = '2.0'
# visual das janelas de ferramenta e dos balões: dois temas cada, trocáveis no menu (Aparência > Tema)
PALETA_J = {
    'claro': dict(fundo='#FAF6F2', campo='#FFFFFF', texto='#2B2623', apagado='#8A7F76', borda='#E3D8CF', botao='#EDE5DD',
                  sobre='#E2D6CB', sel='#F8DCCD', hover='#C4623F', zebra='#FBF8F5', destaque='#B4532F'),
    'escuro': dict(fundo='#1E1B19', campo='#2A2623', texto='#F0E9E2', apagado='#A0948A', borda='#3D3733', botao='#37312D',
                   sobre='#463E39', sel='#5A3A2D', hover='#E58A6A', zebra='#24201E', destaque='#F0A583'),
}
PALETA_B = {
    'escuro': dict(fundo='#1F1F1F', texto='#F2F2F2', apagado='#A8A8A8', borda='#3A3A3A', campo='#2C2C2C', sobre='#3A3A3A'),
    'claro': dict(fundo='#FFFDFB', texto='#2B2623', apagado='#7A7068', borda='#DDD1C7', campo='#F1EAE3', sobre='#E5DCD3'),
}
J_FONTE = ('Segoe UI', 10) if sys.platform == 'win32' else None
TEMA_J = 'claro'
FUNDO_BALAO, TEXTO, APAGADO, B_BORDA, B_CAMPO, B_SOBRE = '#1F1F1F', '#F2F2F2', '#A8A8A8', '#3A3A3A', '#2C2C2C', '#3A3A3A'
J_FUNDO = J_CAMPO = J_TEXTO = J_APAGADO = J_BORDA = J_BOTAO = J_BOTAO_SOBRE = J_SEL = J_HOVER = J_ZEBRA = J_DESTAQUE = ''


def estilo_menu(m):
    """Pinta um menu (e os submenus) com o tema das janelas."""
    try:
        m.config(bg=J_CAMPO, fg=J_TEXTO, activebackground=LARANJA, activeforeground='white',
                 disabledforeground=J_APAGADO, selectcolor=J_TEXTO, bd=1, relief='flat')
        for f in m.winfo_children():
            if f.winfo_class() == 'Menu':
                estilo_menu(f)
    except tk.TclError:
        pass


def aplicar_tema(janelas='claro', baloes='escuro'):
    """Troca as cores globais. Tudo o que for desenhado depois já usa o tema novo."""
    global TEMA_J, FUNDO_BALAO, TEXTO, APAGADO, B_BORDA, B_CAMPO, B_SOBRE
    global J_FUNDO, J_CAMPO, J_TEXTO, J_APAGADO, J_BORDA, J_BOTAO, J_BOTAO_SOBRE, J_SEL, J_HOVER, J_ZEBRA, J_DESTAQUE
    j = PALETA_J.get(janelas) or PALETA_J['claro']
    b = PALETA_B.get(baloes) or PALETA_B['escuro']
    TEMA_J = janelas if janelas in PALETA_J else 'claro'
    J_FUNDO, J_CAMPO, J_TEXTO, J_APAGADO, J_BORDA = j['fundo'], j['campo'], j['texto'], j['apagado'], j['borda']
    J_BOTAO, J_BOTAO_SOBRE, J_SEL, J_HOVER, J_ZEBRA, J_DESTAQUE = j['botao'], j['sobre'], j['sel'], j['hover'], j['zebra'], j['destaque']
    FUNDO_BALAO, TEXTO, APAGADO = b['fundo'], b['texto'], b['apagado']
    B_BORDA, B_CAMPO, B_SOBRE = b['borda'], b['campo'], b['sobre']


aplicar_tema()

LARG, ALT = 440, 460
TROCA_MONITOR = 'alternar'  # barras em alturas diferentes: 'pulo', 'portal' ou 'alternar' (um de cada vez)
PORTAL_DUR = 1.8  # segundos da passagem pelo portal
GRAVIDADE = 2600  # px/s² da queda quando você solta ele
# modo desktop: percebe o app do Claude (conversas normais, não o Code) pelo uso de processador
MODO_DESKTOP = True
DESKTOP_EXE = 'claude.exe'
DESKTOP_IGNORAR = ('\\.local\\bin\\', '\\npm\\', 'node_modules')  # o claude.exe do Claude Code não conta
CPU_COMECOU = 10.0  # % de um núcleo: acima disso por 2 s seguidos = está respondendo
CPU_ACABOU = 4.0    # abaixo disso por 3 s seguidos = terminou
ENVIAR_SOZINHO = False  # True: depois de colar no app do Claude, aperta Enter sozinho
CFG = os.path.join(DIR, 'claudinho.cfg.json')
SQLS = os.path.join(DIR, 'claudinho.sql.json')  # consultas do guardador de SQL
CAMA_W, CAMA_H, CAMA_COLCHAO = 120, 46, 22  # tamanho da caminha e altura do colchão nela  # acessórios escolhidos
AFUNDAR_NA_BARRA = 0  # px que os pés afundam na barra de tarefas (0 = em pé em cima dela)

# O Clawd: os pixels do boneco que o Claude Code desenha ao abrir (caracteres de quadrante, cada
# pixel duas vezes mais alto que largo, como uma célula de terminal), separados em corpo, braços
# e pernas para cada parte mexer. Arte e jeito de animar adaptados do projeto Claudinho de
# Luis Roberto (github.com/Lu1sR0/claudinho, licença MIT). Clawd é marca da Anthropic.
#   trabalhando: quica rápido, olha para o lado, braços digitando e pernas alternando
#   atencao:     balança, olha para você, braço direito erguido acenando e um "!" piscando
#   suavez:      pula quando termina e fica com o joinha
#   ocioso:      olhos fechados, afundado, "z" subindo
#   mouse por cima: acena; parado, os olhos seguem o mouse


def _clawd():
    linhas = [' ▐▛███▜▌', '▝▜█████▛▘', '  ▘▘ ▝▝']
    quad = {' ': (0, 0, 0, 0), '█': (1, 1, 1, 1), '▐': (0, 1, 0, 1), '▌': (1, 0, 1, 0), '▛': (1, 1, 1, 0),
            '▜': (1, 1, 0, 1), '▝': (0, 1, 0, 0), '▘': (1, 0, 0, 0)}
    px = [(i * 2 + (k & 1), j * 2 + (k >> 1)) for j, l in enumerate(linhas) for i, c in enumerate(l)
          for k, v in enumerate(quad[c]) if v]
    x0, y0 = min(p[0] for p in px), min(p[1] for p in px)
    pix = [(x - x0, y - y0) for x, y in px]
    bracos = [p for p in pix if p[1] == 2 and (p[0] < 2 or p[0] > 13)]
    pernas = [p for p in pix if p[1] == 4]
    corpo = [p for p in pix if p not in bracos and p not in pernas]
    return corpo, bracos, pernas


CORPO, BRACOS, PERNAS = _clawd()
OLHOS = [(4, 1), (11, 1)]


def _galinha():
    """A galinha: mesma grade 16x5 do Clawd, de frente. Cabeça menor, corpo de pera (mais largo embaixo),
    crista descendo pela testa, bico de duas cores e asinhas coladas nas laterais."""
    corpo, cores = [], {}
    for x in range(6, 10):
        corpo.append((x, 0))
        cores[(x, 0)] = '#E5534B'  # crista
    for x in range(3, 13):
        corpo.append((x, 1))
    for x in (3, 12):
        cores[(x, 1)] = '#EFE7DA'
    for x in (7, 8):
        cores[(x, 1)] = '#E5534B'  # a crista desce até a testa
        cores[(x, 2)] = '#F2A93B'  # bico
    for x in range(2, 14):
        corpo.append((x, 2))
        corpo.append((x, 3))
        cores[(x, 3)] = '#EFE7DA' if x in (2, 3, 12, 13) else '#EAE1D2'  # sombra da barriga
    for x in (2, 13):
        cores[(x, 2)] = '#EFE7DA'
    bracos = [(1, 2), (1, 3), (14, 2), (14, 3)]  # asinhas pendentes nas laterais
    pernas = [(5, 4), (10, 4)]  # galinha tem duas pernas (o Clawd é que tem quatro)
    return dict(corpo=corpo, bracos=bracos, pernas=pernas, olhos=OLHOS, cor='#FBF7EF', cores=cores,
                cor_bracos='#E6D9C6', cor_pernas='#F2A93B', nome='Galinha', olho_alto=0.55, bate_asas=True)


def _gato():
    """O gatinho: gato laranja de listras, orelhas pontudas, focinho claro, e um rabo grosso que balança."""
    corpo, cores = [(3, 0), (12, 0)], {}  # orelhas: duas pontas finas (o pixel é alto e estreito)
    for x in range(3, 13):
        corpo.append((x, 1))
    for x in range(2, 14):
        corpo.append((x, 2))
    for x in range(3, 13):
        corpo.append((x, 3))
    for x in (6, 9):
        cores[(x, 1)] = '#B8662A'  # listras da testa
    for x in (2, 13):
        cores[(x, 2)] = '#B8662A'  # listras das bochechas
    for x in (6, 9):
        cores[(x, 2)] = '#F6E3C8'  # focinho claro
    for x in (7, 8):
        cores[(x, 2)] = '#F28FA8'  # nariz
    for x in range(5, 11):
        cores[(x, 3)] = '#F6E3C8'  # barriguinha
    bracos = []  # gato anda em quatro patas: sem braços (as patas da frente levantam no lugar)
    pernas = [(5, 4), (10, 4), (6, 4), (9, 4)]
    cr, es = '#D98A45', '#B8662A'
    rabo = [(14, 3, cr, False), (15, 3, es, False), (14, 4, cr, False), (15, 4, cr, False), (15, 2, es, True)]
    return dict(corpo=corpo, bracos=bracos, pernas=pernas, olhos=OLHOS, cor='#E9A15B', cores=cores,
                cor_bracos='#E9A15B', cor_pernas=cr, nome='Gato', extras=rabo, olho_alto=0.7, patas_braco=True)


MASCOTES = {'claudinho': dict(corpo=CORPO, bracos=BRACOS, pernas=PERNAS, olhos=OLHOS, cor=LARANJA, cores={},
                              cor_bracos=LARANJA, cor_pernas=LARANJA, nome='Claudinho'),
            'galinha': _galinha(), 'gato': _gato()}
FRASES_GALINHA = ['có có có!', 'cocoricó!', 'tô ciscando aqui', 'bica bica bica', 'sem ovo hoje, só código', 'có? ah, é commit']
FRASES_GATO = ['miau', 'prrrr…', 'derrubei um copo, foi sem querer', 'tô no teclado, não ligue', 'quero colo… ou ração', 'sentei no seu commit']
CW, CH = 16, 5  # o Clawd em pixels (largura, altura)
PW, PH = 5, 10  # tamanho de cada pixel na tela
OLHO = '#1A1A1A'
BRANCO_ESTRELA = '#FFF6D6'

VERMELHO = '#E5534B'
AZUL = '#7FB8E8'
PRIORIDADE = {'atencao': 3, 'erro': 3, 'compactando': 2, 'trabalhando': 2, 'suavez': 1, 'ocioso': 0}
COR_MODO = {'atencao': AMARELO, 'erro': VERMELHO, 'compactando': AZUL, 'trabalhando': LARANJA, 'suavez': VERDE}
NOME_MODO = {'atencao': 'precisa de você', 'erro': 'deu erro', 'compactando': 'compactando', 'trabalhando': 'trabalhando',
             'suavez': 'sua vez'}
SONO_FUNDO = 40 * 60  # sem nenhuma sessão viva há 40 min: deita e dorme de verdade
FRASES = [
    'tô de olho em tudo aqui do canto',
    'pode ir pegar um café, eu aviso',
    'commit pequeno é commit feliz',
    'já leu o handoff de hoje?',
    'se eu pular, é porque terminei',
    'testou antes de subir? só conferindo',
    'menos abas, mais foco',
    'eu não durmo, eu economizo bateria',
    'um passo de cada vez',
    'sem pressa, mas sem pausa',
    'bebe uma água aí',
    'alonga as costas, rapidinho',
    'olha pra longe da tela uns segundos',
    'quem escreve o teste dorme tranquilo',
    'nome bom de variável vale ouro',
]
# o que ele fala quando é pego pelo mouse
FRASES_COLO = ['ei! me põe no chão', 'ei! me solta!', 'aaah, tô voando!', 'cuidado comigo!']
# comentário espontâneo: um a cada 5-10 min, só quando ninguém está precisando de você
COMENTARIO_MIN, COMENTARIO_MAX = 5 * 60, 10 * 60
# pegando fogo: a mesma vez trabalhando há 20 min ou 3+ especialistas ao mesmo tempo (somando as sessões)
FOGO_MIN, FOGO_AGENTES = 20 * 60_000, 3
FOGO = ('#E5534B', '#F28C38', AMARELO)  # base, meio e ponta da chama
# o código de erro que o Claude Code manda quando a vez termina com falha (StopFailure)
ERROS = {
    'rate_limit': 'Bateu o limite do plano',
    'overloaded': 'API sobrecarregada',
    'server_error': 'Erro no servidor da Anthropic',
    'max_output_tokens': 'A resposta passou do limite de tamanho',
    'invalid_request': 'Pedido recusado (contexto cheio?)',
    'authentication_failed': 'O login expirou',
    'oauth_org_not_allowed': 'Organização sem acesso',
    'account_on_hold': 'Conta suspensa',
    'verification_required': 'Precisa verificar a conta',
    'billing_error': 'Problema de cobrança',
    'model_not_found': 'Modelo não encontrado',
    'cloud_credential_error': 'Credencial da nuvem com problema',
}
VELHO_TRABALHO = 30 * 60 * 1000  # sem sinal há 30 min: sai da lista
VELHO_SUAVEZ = 3 * 60 * 60 * 1000  # o ✓ fica até você responder (no máximo 3 h)


def agora_ms():
    return int(time.time() * 1000)


def curto(s, n):
    s = ' '.join(str(s or '').split())
    return s if len(s) <= n else s[: n - 1] + '…'


def tempo(ms):
    s = max(0, ms // 1000)
    return f'{s}s' if s < 60 else f'{s // 60}m{s % 60:02d}'


def base(p):
    partes = [x for x in str(p or '').replace('\\', '/').split('/') if x]
    return partes[-1] if partes else ''


def pt(msg):
    import re
    m = re.search(r'needs your permission to use (.+?)\.?$', msg, re.I)
    if m:
        return 'Pede permissão para usar ' + m.group(1)
    if re.search(r'needs your permission', msg, re.I):
        return 'Pede permissão'
    if re.search(r'needs your attention', msg, re.I):
        return 'Precisa da sua atenção'
    return msg or 'Precisa da sua atenção'


def fala(tool, a):
    if tool in ('Bash', 'PowerShell'):
        return curto(a.get('description'), 70) if a.get('description') else 'Rodando: ' + curto(a.get('command'), 50)
    if tool == 'Read':
        return 'Lendo ' + base(a.get('file_path'))
    if tool in ('Edit', 'MultiEdit'):
        return 'Editando ' + base(a.get('file_path'))
    if tool == 'Write':
        return 'Escrevendo ' + base(a.get('file_path'))
    if tool == 'Grep':
        return 'Procurando “' + curto(a.get('pattern'), 40) + '”'
    if tool == 'Glob':
        return 'Procurando arquivos ' + curto(a.get('pattern'), 40)
    if tool in ('WebFetch', 'WebSearch'):
        return 'Pesquisando na web'
    return None


def traduzir(h):
    """O que o hook do Claude Code mandou -> eventos do Claudinho (mesmo formato do jsonl)."""
    ev = h.get('hook_event_name')
    ts = agora_ms()
    out = []
    aid, atipo = h.get('agent_id'), h.get('agent_type')
    if ev == 'SessionEnd':
        out.append({'ts': ts, 'type': 'end'})
    elif ev == 'Notification':
        msg = str(h.get('message') or '')
        if h.get('notification_type') == 'idle_prompt' or 'waiting for your input' in msg.lower():
            out.append({'ts': ts, 'type': 'waiting', 'kind': 'idle'})
        else:
            out.append({'ts': ts, 'type': 'attention', 'agent': atipo or '', 'text': curto(pt(msg), 160)})
    elif ev == 'Stop' and not aid:
        out.append({'ts': ts, 'type': 'waiting'})
    elif ev == 'UserPromptSubmit':
        p = str(h.get('prompt') or '').strip()
        # entregas de especialista e avisos do sistema também chegam como "mensagem" (começam com <)
        out.append({'ts': ts, 'type': 'resume', 'auto': True} if p.startswith('<') else {'ts': ts, 'type': 'resume', 'title': curto(p, 60)})
    elif ev == 'PreCompact':
        out.append({'ts': ts, 'type': 'compact', 'auto': h.get('trigger') == 'auto'})
    elif ev == 'PostCompact':
        out.append({'ts': ts, 'type': 'compacted'})
    elif ev == 'StopFailure' and not aid:
        codigo = str(h.get('error') or 'unknown')
        out.append({'ts': ts, 'type': 'error', 'text': ERROS.get(codigo, 'Erro: ' + codigo)})
    elif ev == 'SubagentStart' and atipo:
        out.append({'ts': ts, 'type': 'start', 'agent': atipo, 'id': aid})
    elif ev == 'SubagentStop' and atipo:
        out.append({'ts': ts, 'type': 'stop', 'agent': atipo, 'id': aid})
    elif ev == 'PreToolUse':
        tool, a = h.get('tool_name'), h.get('tool_input') or {}
        if tool in ('Agent', 'Task') and not aid and a.get('subagent_type'):
            out.append({'ts': ts, 'type': 'dispatch', 'agent': a['subagent_type'], 'task': curto(a.get('description'), 60)})
        elif aid and atipo and tool == 'SubagentHandback':
            out.append({'ts': ts, 'type': 'done', 'agent': atipo, 'id': aid})
        elif aid and atipo:
            t = fala(tool, a)
            if t:
                out.append({'ts': ts, 'type': 'say', 'agent': atipo, 'id': aid, 'text': t})
    s, p = str(h.get('session_id') or '')[:8], base(h.get('cwd'))
    for e in out:
        e['s'], e['p'] = s, p
    return out


class Receptor(socketserver.BaseRequestHandler):
    """Recebe o POST de cada hook, responde vazio na hora e enfileira para a janela. É um
    receptor mínimo em vez do http.server, que sozinho pesa uns 7 MB de memória."""

    def handle(self):
        sock = self.request
        sock.settimeout(5)
        try:
            cab = b''
            while b'\r\n\r\n' not in cab and len(cab) < 65536:
                p = sock.recv(4096)
                if not p:
                    return
                cab += p
            topo, _, corpo = cab.partition(b'\r\n\r\n')
            n = 0
            for ln in topo.split(b'\r\n')[1:]:
                k, _, v = ln.partition(b':')
                if k.strip().lower() == b'content-length':
                    n = min(int(v.strip() or 0), 4 << 20)
            while len(corpo) < n:
                p = sock.recv(65536)
                if not p:
                    break
                corpo += p
            sock.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            CHEGADAS.put(json.loads(corpo[:n].decode('utf-8')))
        except (OSError, ValueError):
            pass


class Servidor(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != 'win32'


def ouvir():
    try:
        srv = Servidor(('127.0.0.1', PORTA_HTTP), Receptor)
    except OSError:
        return False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return True


class Sessao:
    def __init__(self, sid, projeto):
        self.sid = sid
        self.projeto = projeto or '?'
        self.titulo = ''
        self.modo = 'ocioso'
        self.aviso = ''
        self.desde = 0
        self.ultimo = 0
        self.trabalhou = 0
        self.agentes = {}  # id -> dict(tipo, tarefa, fala, desde)
        self.pendentes = {}  # tipo -> [tarefa]

    def modo_atual(self, agora):
        if self.modo in ('trabalhando', 'atencao', 'compactando') and agora - self.ultimo > VELHO_TRABALHO:
            return 'ocioso'
        if self.modo in ('suavez', 'erro') and agora - self.ultimo > VELHO_SUAVEZ:
            return 'ocioso'
        return self.modo

    def nome(self):
        return self.titulo or 'sessão ' + self.sid

    def equipe_rodando(self, agora):
        """Algum especialista desta sessão ainda trabalhando (com notícia nos últimos 30 min)."""
        return any(agora - g.get('ult', g['desde']) < VELHO_TRABALHO for g in self.agentes.values())


class Estado:
    def __init__(self):
        self.sessoes = {}

    def aplicar(self, ev):
        """Aplica um evento; devolve 'atencao' ou 'suavez' quando a sessão muda para isso."""
        sid = ev.get('s') or '?'
        tipo = ev.get('type')
        if tipo == 'end':
            self.sessoes.pop(sid, None)
            return None
        s = self.sessoes.get(sid)
        if not s:
            s = self.sessoes[sid] = Sessao(sid, ev.get('p'))
        if ev.get('p'):
            s.projeto = ev['p']
        ts = ev.get('ts') or agora_ms()
        antes = s.modo
        s.ultimo = ts

        if tipo == 'resume':
            if ev.get('title'):
                s.titulo = ev['title']
            if s.modo != 'trabalhando':
                s.desde = ts
            s.modo, s.aviso = 'trabalhando', ''
        elif tipo == 'waiting' and s.equipe_rodando(ts):
            # o orquestrador terminou a vez dele, mas mandou especialistas em segundo plano: a
            # sessão segue trabalhando; quando eles acabarem, ele acorda e termina de novo
            s.modo, s.aviso = 'trabalhando', ''
        elif tipo == 'waiting':
            if s.modo != 'suavez':
                s.trabalhou = ts - s.desde if s.modo in ('trabalhando', 'atencao') else 0
                s.desde = ts
            s.modo, s.aviso, s.agentes = 'suavez', '', {}
        elif tipo == 'compact':
            # guarda o que ele estava fazendo para voltar quando o resumo terminar
            if s.modo != 'compactando':
                s.antes_compactar = s.modo if s.modo != 'ocioso' else 'suavez'
            s.modo = 'compactando'
        elif tipo == 'compacted':
            if s.modo == 'compactando':
                s.modo = getattr(s, 'antes_compactar', 'trabalhando')
        elif tipo == 'error':
            s.modo, s.aviso, s.desde, s.agentes = 'erro', ev.get('text') or 'Deu erro', ts, {}
        elif tipo == 'attention':
            quem = ev.get('agent') or ''
            texto = ev.get('text') or 'Precisa da sua atenção'
            s.modo, s.aviso, s.desde = 'atencao', (f'{quem} {texto[0].lower()}{texto[1:]}' if quem else texto), ts
        elif tipo == 'dispatch':
            s.pendentes.setdefault(ev.get('agent'), []).append(ev.get('task') or '')
        elif tipo == 'start':
            fila = s.pendentes.get(ev.get('agent')) or []
            tarefa = fila.pop(0) if fila else ''
            s.agentes[ev.get('id')] = {'tipo': ev.get('agent'), 'tarefa': tarefa, 'fala': 'Começando', 'desde': ts}
            if s.modo != 'atencao':
                s.modo = 'trabalhando'
        elif tipo == 'say':
            g = s.agentes.get(ev.get('id'))
            if g:
                g['fala'] = ev.get('text') or g['fala']
                g['ult'] = ts
            # o especialista seguiu trabalhando: o pedido de permissão foi respondido
            if s.modo == 'atencao':
                s.modo, s.aviso = 'trabalhando', ''
        elif tipo in ('stop', 'done'):
            s.agentes.pop(ev.get('id'), None)

        if s.modo != antes and s.modo in ('atencao', 'suavez', 'erro'):
            return s.modo
        return None

    def vivas(self, agora):
        v = [s for s in self.sessoes.values() if s.modo_atual(agora) != 'ocioso']
        v.sort(key=lambda s: (PRIORIDADE[s.modo_atual(agora)], s.ultimo), reverse=True)
        return v


class Leitor:
    """Lê só o que foi acrescentado ao eventos.jsonl desde a última vez."""

    def __init__(self, estado):
        self.estado = estado
        self.pos = 0
        self.resto = b''
        try:
            self.pos = max(0, os.path.getsize(ARQ) - 400_000)
        except OSError:
            pass
        self.ler(inicial=True)

    def ler(self, inicial=False):
        mudancas = []
        try:
            tam = os.path.getsize(ARQ)
        except OSError:
            return mudancas
        if tam < self.pos:  # o hook aparou o arquivo
            self.pos, self.resto = 0, b''
        if tam == self.pos:
            return mudancas
        cortado = inicial and self.pos > 0
        with open(ARQ, 'rb') as f:
            f.seek(self.pos)
            bloco = f.read(tam - self.pos)
        self.pos = tam
        linhas = (self.resto + bloco).split(b'\n')
        self.resto = linhas.pop()
        if cortado and linhas:
            linhas = linhas[1:]  # a primeira veio cortada
        for ln in linhas:
            try:
                ev = json.loads(ln.decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                continue
            m = self.estado.aplicar(ev)
            if m and not inicial:
                mudancas.append((m, self.estado.sessoes.get(ev.get('s') or '?')))
        return mudancas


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


GAP_ATIVO = 10 * 60  # pausa maior que 10 min não conta como tempo trabalhado


def _texto_msg(msg):
    c = msg.get('content') if isinstance(msg, dict) else msg
    if isinstance(c, list):
        c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
    return c if isinstance(c, str) else ''


def resumo_do_dia(dia=None):
    """Conversas do Claude Code usadas num dia (00:00 a 23:59 locais): título, projeto, início, fim e tempo ativo."""
    dia = dia or datetime.now().date()
    ini = datetime.combine(dia, datetime.min.time())
    fim = ini + timedelta(days=1)
    saida = []
    for raiz in pastas_projetos():
        for dp, _, arqs in os.walk(raiz):
            for nome in arqs:
                if not nome.endswith('.jsonl'):
                    continue
                arq = os.path.join(dp, nome)
                try:
                    if datetime.fromtimestamp(os.path.getmtime(arq)) < ini:
                        continue
                    marcas, titulo, ai, resumo, primeira, cwd_de = [], '', '', '', '', {}
                    with open(arq, encoding='utf-8', errors='replace') as f:
                        for linha in f:
                            if '"timestamp"' not in linha and 'itle' not in linha and '"summary"' not in linha:
                                continue
                            try:
                                d = json.loads(linha)
                            except ValueError:
                                continue
                            if not isinstance(d, dict):
                                continue
                            titulo = d.get('customTitle') or titulo
                            ai = d.get('aiTitle') or ai
                            if d.get('type') == 'summary' and d.get('summary'):
                                resumo = d['summary']
                            ts = d.get('timestamp')
                            if not isinstance(ts, str):
                                continue
                            try:
                                t = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                                t = t.astimezone().replace(tzinfo=None) if t.tzinfo else t
                            except ValueError:
                                continue
                            marcas.append(t)
                            cwd_de[t] = d.get('cwd') or ''
                            if not primeira and d.get('type') == 'user' and not d.get('isMeta'):
                                txt = _texto_msg(d.get('message')).strip()
                                if txt and not txt.startswith(('<', 'Caveat', '[Request')):
                                    primeira = txt
                    marcas = sorted(t for t in marcas if ini <= t < fim)
                    if not marcas:
                        continue
                    ativo = sum((b - a).total_seconds() for a, b in zip(marcas, marcas[1:]) if (b - a).total_seconds() < GAP_ATIVO)
                    nome_chat = titulo or ai or resumo or re.sub(r'\s+', ' ', primeira)[:70] or nome[:-6]
                    cwd = next((cwd_de[t] for t in reversed(marcas) if cwd_de.get(t)), '')
                    projeto = os.path.basename((cwd or '').rstrip('/\\')) or os.path.basename(dp)
                    saida.append({'chat': nome_chat, 'projeto': projeto, 'ini': marcas[0], 'fim': marcas[-1], 'ativo': ativo})
                except OSError:
                    continue
    return sorted(saida, key=lambda r: r['ini'])


def texto_resumo(itens, dia):
    if not itens:
        return f'{dia.strftime("%d/%m/%Y")}: nenhuma conversa do Claude Code.'
    linhas = [f'No que trabalhei em {dia.strftime("%d/%m/%Y")}:']
    for r in itens:
        h = int(r['ativo'] // 60)
        linhas.append(f"- {r['chat']} ({r['projeto']}): {r['ini']:%H:%M} às {r['fim']:%H:%M}, {h // 60}h{h % 60:02d} ativo")
    total = int(sum(r['ativo'] for r in itens) // 60)
    linhas.append(f'Total ativo: {total // 60}h{total % 60:02d}')
    return '\n'.join(linhas)


# atualização pelo GitHub ------------------------------------------------------------------
GITHUB_REPO = 'Felipe-GGomes/Claudinho-Mascote'
GITHUB_API = os.environ.get('CLAUDINHO_API', 'https://api.github.com')
GITHUB_RAW = os.environ.get('CLAUDINHO_RAW', 'https://raw.githubusercontent.com')


def _versao_tupla(v):
    return tuple(int(x) for x in re.findall(r'\d+', v or '0')[:3]) or (0,)


def buscar_atualizacao(repo):
    """(tag_mais_nova, erro). Só pergunta ao GitHub qual é a última versão publicada."""
    import urllib.error
    import urllib.request
    cab = {'Accept': 'application/vnd.github+json', 'User-Agent': 'claudinho'}
    try:
        try:
            with urllib.request.urlopen(urllib.request.Request(f'{GITHUB_API}/repos/{repo}/releases/latest', headers=cab), timeout=15) as r:
                return json.loads(r.read().decode('utf-8')).get('tag_name', ''), ''
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        with urllib.request.urlopen(urllib.request.Request(f'{GITHUB_API}/repos/{repo}/tags', headers=cab), timeout=15) as r:
            tags = [t.get('name', '') for t in json.loads(r.read().decode('utf-8'))]
        return (max(tags, key=_versao_tupla) if tags else ''), ''
    except urllib.error.HTTPError as e:
        return '', ('repositório não encontrado (privado ou nome errado)' if e.code == 404 else f'GitHub respondeu {e.code}')
    except (urllib.error.URLError, OSError, ValueError):
        return '', 'sem conexão com o GitHub'


def baixar_versao(repo, tag):
    """(código, erro): baixa o claudinho.pyw daquela tag e confere que é um programa válido."""
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(f'{GITHUB_RAW}/{repo}/{tag}/claudinho.pyw', headers={'User-Agent': 'claudinho'}), timeout=30) as r:
            cod = r.read().decode('utf-8')
        compile(cod, 'claudinho.pyw', 'exec')
        if 'VERSAO =' not in cod or 'class Claudinho' not in cod:
            return '', 'o arquivo baixado não parece o Claudinho'
        return cod, ''
    except SyntaxError:
        return '', 'o arquivo baixado está corrompido'
    except Exception:
        return '', 'não consegui baixar a nova versão'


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


# modo desktop -------------------------------------------------------------------------------
class MonitorDesktop:
    """Olha o app desktop do Claude no Windows: se está aberto, se está em foco e se está gastando
    processador (= gerando resposta). Quando começa e termina, manda para a fila os mesmos eventos
    que o Claude Code mandaria, então o boneco reage igual (notebook, "ufa! acabei!", sono)."""
    ARQ_DIA = os.path.join(DIR, 'claudinho.desktop.json')
    ARQ_HIST = os.path.join(DIR, 'claudinho.historico.json')

    def __init__(self):
        self.ligado = MODO_DESKTOP and sys.platform == 'win32'
        self.aberto = False
        self.cpu = 0.0
        self.trabalhando = False
        self.sessao_viva = False
        self.ult_foco = 0.0
        self.inicio = self.fim = 0.0
        self.alto = self.baixo = 0
        self.tempos = {}
        self.dia = self.carregar()
        if self.ligado:
            threading.Thread(target=self.rodar, daemon=True).start()

    def carregar(self):
        hoje = time.strftime('%Y-%m-%d')
        try:
            with open(self.ARQ_DIA, encoding='utf-8') as f:
                d = json.load(f)
            if d.get('dia') == hoje:
                return d
        except (OSError, ValueError):
            pass
        return {'dia': hoje, 'foco': 0, 'respostas': 0}

    def salvar(self):
        try:
            with open(self.ARQ_DIA, 'w', encoding='utf-8') as f:
                json.dump(self.dia, f)
        except OSError:
            pass
        # histórico: foco e respostas de cada dia (para a semana e a sequência de dias)
        h = self.historico()
        h[self.dia['dia']] = [round(self.dia['foco']), self.dia['respostas']]
        try:
            with open(self.ARQ_HIST, 'w', encoding='utf-8') as f:
                json.dump(dict(sorted(h.items())[-120:]), f)
        except OSError:
            pass

    def historico(self):
        try:
            with open(self.ARQ_HIST, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def semana(self):
        """Minutos de foco dos últimos 7 dias, terminando hoje."""
        from datetime import date, timedelta
        h = self.historico()
        h[self.dia['dia']] = [self.dia['foco'], self.dia['respostas']]
        hoje = date.today()
        return [round(h.get((hoje - timedelta(days=6 - i)).isoformat(), [0, 0])[0] / 60) for i in range(7)]

    def sequencia(self):
        """Dias seguidos usando o app (pelo menos 1 min de foco), contando hoje se já usou."""
        from datetime import date, timedelta
        h = self.historico()
        h[self.dia['dia']] = [self.dia['foco'], self.dia['respostas']]
        d = date.today()
        if h.get(d.isoformat(), [0])[0] < 60:
            d -= timedelta(days=1)
        n = 0
        while h.get(d.isoformat(), [0])[0] >= 60:
            n += 1
            d -= timedelta(days=1)
        return n

    def _api(self):
        import ctypes.wintypes as wt
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        u = ctypes.WinDLL('user32', use_last_error=True)
        k.CreateToolhelp32Snapshot.restype = wt.HANDLE
        k.OpenProcess.restype = wt.HANDLE
        u.GetForegroundWindow.restype = wt.HWND

        class PE(ctypes.Structure):
            _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD),
                        ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD),
                        ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD),
                        ('szExeFile', ctypes.c_wchar * 260)]
        return k, u, PE, wt

    def processos(self, k, PE, wt):
        """{pid: tempo de CPU em segundos} dos claude.exe do app desktop."""
        out = {}
        snap = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        if not snap or snap == ctypes.c_void_p(-1).value:
            return out
        try:
            pe = PE()
            pe.dwSize = ctypes.sizeof(PE)
            ok = k.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.lower() == DESKTOP_EXE:
                    h = k.OpenProcess(0x1000, False, pe.th32ProcessID)  # PROCESS_QUERY_LIMITED_INFORMATION
                    if h:
                        try:
                            buf = ctypes.create_unicode_buffer(1024)
                            n = wt.DWORD(1024)
                            caminho = buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ''
                            if not any(x.lower() in caminho.lower() for x in DESKTOP_IGNORAR):
                                c, e, kt, ut = (ctypes.c_ulonglong() for _ in range(4))
                                if k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)):
                                    out[pe.th32ProcessID] = (kt.value + ut.value) / 1e7
                        finally:
                            k.CloseHandle(h)
                ok = k.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k.CloseHandle(snap)
        return out

    def janela_em_foco(self, u, wt):
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return 0, ''
        pid = wt.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        buf = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, buf, 256)
        return pid.value, buf.value

    def enviar(self, evento, titulo=''):
        CHEGADAS.put({'hook_event_name': evento, 'session_id': 'desktop', 'cwd': 'Claude Desktop',
                      'prompt': titulo or 'conversa no app'})

    def passo(self, tempos, pid_foco, txt_foco, agora, dt):
        """Uma leitura (1 por segundo). Separado do rodar() para dar para testar sem Windows."""
        if self.dia['dia'] != time.strftime('%Y-%m-%d'):
            self.dia = {'dia': time.strftime('%Y-%m-%d'), 'foco': 0, 'respostas': 0}
        self.aberto = bool(tempos)
        gasto = sum(t - self.tempos[pid] for pid, t in tempos.items() if pid in self.tempos)
        self.tempos = tempos
        self.cpu = max(0.0, gasto / max(dt, 0.001) * 100)
        if pid_foco in tempos:
            self.ult_foco = agora
            self.dia['foco'] += dt
            if txt_foco and txt_foco.strip().lower() != 'claude':
                self.titulo = txt_foco.strip()
        if not self.trabalhando:
            # só conta se o app esteve em foco há pouco (você acabou de mandar a mensagem)
            self.alto = self.alto + 1 if self.cpu >= CPU_COMECOU and agora - self.ult_foco < 120 else 0
            if self.alto >= 2:
                self.trabalhando, self.inicio, self.baixo, self.sessao_viva = True, agora, 0, True
                self.enviar('UserPromptSubmit', getattr(self, 'titulo', ''))
        else:
            self.baixo = self.baixo + 1 if self.cpu < CPU_ACABOU else 0
            if self.baixo >= 3 or not self.aberto or agora - self.inicio > 15 * 60:
                self.trabalhando, self.fim, self.alto = False, agora, 0
                self.dia['respostas'] += 1
                dur = agora - self.inicio
                self.dia['maior'] = max(self.dia.get('maior', 0), dur)
                self.dia['soma'] = self.dia.get('soma', 0) + dur
                self.enviar('Stop')
                self.salvar()
        # 10 min sem mexer no app: a conversa sai da lista (e depois de um tempo ele dorme)
        if self.sessao_viva and not self.trabalhando and agora - max(self.ult_foco, self.fim) > 600:
            self.sessao_viva = False
            self.enviar('SessionEnd')

    def rodar(self):
        try:
            k, u, PE, wt = self._api()
        except Exception:
            return
        ult = ult_salvo = time.time()
        while True:
            time.sleep(1)
            try:
                agora = time.time()
                dt, ult = agora - ult, agora
                pid, txt = self.janela_em_foco(u, wt)
                self.passo(self.processos(k, PE, wt), pid, txt, agora, dt)
                if agora - ult_salvo > 30:
                    ult_salvo = agora
                    self.salvar()
            except Exception:
                pass


def tempo_fmt(seg):
    m = int(seg // 60)
    return f'{m // 60}h{m % 60:02d}' if m >= 60 else f'{m} min'


# acessórios -------------------------------------------------------------------------------
CABECAS = [('nenhum', 'Nenhum'), ('mago', 'Chapéu de mago'), ('cartola', 'Cartola'), ('bone', 'Boné'), ('coroa', 'Coroa'),
           ('natal', 'Gorro de Natal'), ('festa', 'Chapéu de festa'), ('fone', 'Fone de ouvido'), ('obra', 'Capacete de obra'),
           ('pirata', 'Chapéu de pirata'), ('flor', 'Tiara de flor'), ('boina', 'Boina')]
ROSTOS = [('nenhum', 'Nenhum'), ('oculos', 'Óculos'), ('escuros', 'Óculos escuros'), ('nerd', 'Óculos de nerd'),
          ('monoculo', 'Monóculo'), ('bigode', 'Bigode'), ('mascara', 'Máscara de herói')]
PESCOCOS = [('nenhum', 'Nenhum'), ('gravata', 'Gravata borboleta'), ('cachecol', 'Cachecol'), ('cracha', 'Crachá QA')]
MARCOS_RESPOSTAS = (10, 25, 50, 100, 200)  # respostas no dia que viram festa com confete
FAISCAS = '▁▂▃▄▅▆▇█'


def faisca(valores):
    """Gráfico de uma linha: [3, 9, 0, 5] -> '▃█▁▅'."""
    top = max(valores) if valores else 0
    if top <= 0:
        return FAISCAS[0] * len(valores)
    return ''.join(FAISCAS[min(7, int(v / top * 7.99))] for v in valores)


def info_pc():
    """(bateria em % ou None, carregando, segundos ligado)."""
    bat, tomada, ligado = None, False, None
    if sys.platform == 'win32':
        try:
            class SPS(ctypes.Structure):
                _fields_ = [('ac', ctypes.c_ubyte), ('flag', ctypes.c_ubyte), ('pct', ctypes.c_ubyte),
                            ('sf', ctypes.c_ubyte), ('vida', ctypes.c_ulong), ('cheia', ctypes.c_ulong)]
            st = SPS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)) and st.flag != 128 and st.pct <= 100:
                bat, tomada = st.pct, st.ac == 1
            ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
            ligado = ctypes.windll.kernel32.GetTickCount64() / 1000
        except Exception:
            pass
    else:
        try:
            with open('/proc/uptime') as f:
                ligado = float(f.read().split()[0])
        except (OSError, ValueError):
            pass
    return bat, tomada, ligado


PSS = os.path.join(DIR, 'claudinho.ps.json')  # comandos PowerShell salvos
SENHAS = os.path.join(DIR, 'claudinho.senhas.json')  # senhas (criptografadas pelo Windows)
SONS = os.path.join(DIR, 'sons')  # sons suaves, gerados na primeira vez
JIRA_ESQUEMA = 'https'  # só muda nos testes
JIRA_CADA = 10 * 60  # de quanto em quanto tempo olha os DEC
JIRA_JQL = 'project = {proj} AND assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC'
LIMPAR_SENHA_S = 20  # a senha copiada some da área de transferência depois disso
# cesta de basquete: janela da cesta e onde fica o aro (coordenadas da janela)
CESTA_W, CESTA_H = 132, 150
ARO_Y, ARO_X0, ARO_X1, TABELA_X = 66, 28, 100, 104


def gerar_sons():
    """Sons curtinhos e macios (sino de seno com decaimento), gerados em vez de baixados: não
    dependem de internet nem de licença, e ficam bem mais baixos que os bipes do Windows."""
    import math
    import struct
    import wave
    taxa = 44100
    receitas = {  # lista de (frequência Hz, início s, duração s, volume)
        'suavez': [(659, 0.00, 0.35, 0.22), (988, 0.11, 0.55, 0.20)],
        'atencao': [(784, 0.00, 0.30, 0.20), (784, 0.20, 0.45, 0.20)],
        'erro': [(494, 0.00, 0.35, 0.20), (370, 0.15, 0.55, 0.20)],
        'cesta': [(523, 0.00, 0.2, 0.18), (659, 0.07, 0.2, 0.18), (784, 0.14, 0.2, 0.18), (1047, 0.21, 0.55, 0.20)],
        'ok': [(880, 0.00, 0.4, 0.18)],
    }
    os.makedirs(SONS, exist_ok=True)
    for nome, notas in receitas.items():
        arq = os.path.join(SONS, nome + '.wav')
        if os.path.exists(arq):
            continue
        total = max(i + d for _, i, d, _ in notas) + 0.05
        amostras = [0.0] * int(total * taxa)
        for freq, ini, dur, vol in notas:
            a = int(ini * taxa)
            for n in range(int(dur * taxa)):
                t = n / taxa
                ataque = min(1.0, t / 0.008)  # entra sem estalo
                queda = math.exp(-t * 7.0 / dur)  # some devagar, como um sininho
                v = (math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)) * ataque * queda * vol
                if a + n < len(amostras):
                    amostras[a + n] += v
        with wave.open(arq, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(taxa)
            w.writeframes(b''.join(struct.pack('<h', int(max(-1.0, min(1.0, s)) * 32767)) for s in amostras))


def _blob(dados):
    class Blob(ctypes.Structure):
        _fields_ = [('cbData', ctypes.c_ulong), ('pbData', ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(dados, len(dados))
    return Blob, Blob(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def cifrar(texto):
    """Texto -> texto criptografado. No Windows usa a proteção de dados do próprio Windows (DPAPI):
    só abre com o seu usuário, neste PC. Fora do Windows não guarda (só em teste)."""
    import base64
    dados = texto.encode('utf-8')
    if sys.platform == 'win32':
        Blob, entra, _manter = _blob(dados)
        sai = Blob()
        cr, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        if not cr.CryptProtectData(ctypes.byref(entra), 'Claudinho', None, None, None, 0, ctypes.byref(sai)):
            raise OSError('o Windows não conseguiu criptografar')
        try:
            bruto = ctypes.string_at(ctypes.cast(sai.pbData, ctypes.c_void_p), sai.cbData)
        finally:
            k32.LocalFree(ctypes.cast(sai.pbData, ctypes.c_void_p))
        return 'dpapi:' + base64.b64encode(bruto).decode()
    if os.environ.get('CLAUDINHO_TESTE'):
        return 'teste:' + base64.b64encode(dados).decode()
    raise OSError('criptografia só no Windows')


def decifrar(texto):
    import base64
    if texto.startswith('teste:') and os.environ.get('CLAUDINHO_TESTE'):
        return base64.b64decode(texto[6:]).decode('utf-8')
    if not texto.startswith('dpapi:') or sys.platform != 'win32':
        raise OSError('não consegui abrir (outro usuário ou outro PC?)')
    bruto = base64.b64decode(texto[6:])
    Blob, entra, _manter = _blob(bruto)
    sai = Blob()
    cr, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    if not cr.CryptUnprotectData(ctypes.byref(entra), None, None, None, None, 0, ctypes.byref(sai)):
        raise OSError('não consegui abrir (outro usuário ou outro PC?)')
    try:
        return ctypes.string_at(ctypes.cast(sai.pbData, ctypes.c_void_p), sai.cbData).decode('utf-8')
    finally:
        k32.LocalFree(ctypes.cast(sai.pbData, ctypes.c_void_p))


def achar_powershell():
    import shutil
    if sys.platform == 'win32':
        return shutil.which('powershell') or shutil.which('pwsh')
    return shutil.which('pwsh')


def rodar_ps(comando, limite=60):
    """Roda um comando PowerShell sem abrir janela, sem admin. Devolve (deu_certo, texto)."""
    import subprocess
    exe = achar_powershell()
    if not exe:
        return False, 'não achei o PowerShell neste PC'
    pre = '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; '
    try:
        r = subprocess.run([exe, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', pre + comando],
                           capture_output=True, timeout=limite, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000 if sys.platform == 'win32' else 0)
    except subprocess.TimeoutExpired:
        return False, f'passou de {limite} s e eu parei'
    except OSError as e:
        return False, f'não consegui rodar: {e}'
    saida = r.stdout.decode('utf-8', 'replace').strip()
    erro = r.stderr.decode('utf-8', 'replace').strip()
    if r.returncode != 0 or (erro and not saida):
        return False, (erro or saida or f'terminou com código {r.returncode}')
    return True, saida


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


def jira_buscar(j):
    """DEC (ou o projeto configurado) em aberto e atribuídos a você. Devolve (itens, erro)."""
    import base64
    import urllib.error
    import urllib.parse
    import urllib.request
    try:
        token = decifrar(j['token']) if j.get('token') else ''
    except OSError as e:
        return [], str(e)
    site = j.get('site', '').strip().replace('https://', '').replace('http://', '').strip('/')
    if not (site and j.get('email', '').strip() and token):
        return [], 'falta configurar o Jira'
    proj = (j.get('projeto') or 'DEC').strip()
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{1,9}', proj):
        return [], 'o projeto é a sigla (chave), tipo DEC, e não o nome do espaço'
    jql = j.get('jql') or JIRA_JQL.format(proj=proj)
    campo = j.get('campo_sprint') or 'customfield_10020'  # o campo Sprint muda de site para site
    if not re.fullmatch(r'customfield_\d+', campo):
        campo = 'customfield_10020'
    url = f'{JIRA_ESQUEMA}://{site}/rest/api/3/search/jql?' + urllib.parse.urlencode(
        {'jql': jql, 'fields': f'summary,status,priority,{campo}', 'maxResults': 50})
    cred = base64.b64encode(f"{j['email'].strip()}:{token}".encode('utf-8')).decode()
    req = urllib.request.Request(url, headers={'Authorization': 'Basic ' + cred, 'Accept': 'application/json'})
    try:
        # confere quem está logado: com e-mail ou token errado o Jira às vezes trata como visitante e
        # devolve "0 chamados" em vez de erro
        quem = urllib.request.Request(f'{JIRA_ESQUEMA}://{site}/rest/api/3/myself',
                                      headers={'Authorization': 'Basic ' + cred, 'Accept': 'application/json'})
        with urllib.request.urlopen(quem, timeout=15) as r:
            if not json.load(r).get('accountId'):
                return [], 'e-mail ou token não bateu'
        with urllib.request.urlopen(req, timeout=15) as r:
            dados = json.load(r)
    except urllib.error.HTTPError as e:
        return [], {401: 'e-mail ou token não bateu', 403: 'sem permissão no Jira', 404: 'site ou projeto não achado',
                    400: 'a busca (JQL) deu erro'}.get(e.code, f'o Jira respondeu {e.code}')
    except (urllib.error.URLError, OSError, ValueError):
        return [], 'sem conexão com o Jira'
    if dados.get('errorMessages'):
        return [], str(dados['errorMessages'][0])[:120]
    itens = []
    for i in dados.get('issues', []):
        f = i.get('fields', {})
        sps = [x for x in (f.get(campo) or []) if isinstance(x, dict)] if isinstance(f.get(campo), list) else []
        sp = ([x for x in sps if x.get('state') == 'active'] or sps or [{}])[-1]  # a sprint ativa, senão a última
        itens.append({'chave': i.get('key', '?'), 'resumo': f.get('summary', ''),
                      'status': (f.get('status') or {}).get('name', ''), 'prioridade': (f.get('priority') or {}).get('name', ''),
                      'sprint': sp.get('name', ''), 'sprint_estado': sp.get('state', ''), 'quadro': sp.get('boardId')})
    return itens, ''


def ler_cfg():
    try:
        with open(CFG, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar_cfg(cfg):
    try:
        with open(CFG, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except OSError:
        pass


class Guardador:
    """Janela simples para guardar itens: lista com busca, nome, texto, copiar. O guardador de SQL
    é esta janela pura; comandos PowerShell e senhas herdam dela e mudam só o que é diferente."""
    ARQ = SQLS
    TITULO = 'Claudinho · Guardador de SQL'
    ROTULO = 'SQL'
    CAMPO = 'sql'
    JANELA = 'janela_sql'
    MSG = 'SQL copiado!'
    DICA = 'duplo clique na lista copia'
    ALTURA = 14
    GEO = '800x520'

    def __init__(self, dono):
        self.dono = dono
        self.itens = self.carregar()
        self.atual = None
        j = self.j = tk.Toplevel(dono.raiz)
        setattr(dono, self.JANELA, j)
        j.title(self.TITULO)
        j.geometry('%s+%d+%d' % ((self.GEO,) + dono.canto_nova_janela()))
        j.minsize(560, 340)
        j.attributes('-topmost', False)
        j.protocol('WM_DELETE_WINDOW', self.fechar)
        esq = tk.Frame(j, padx=8, pady=8)
        esq.pack(side='left', fill='y')
        tk.Label(esq, text='Buscar').pack(anchor='w')
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add('write', lambda *a: self.listar())
        tk.Entry(esq, textvariable=self.var_busca, width=28).pack(fill='x', pady=(0, 6))
        self.lista = tk.Listbox(esq, width=30, activestyle='none', exportselection=False)
        self.lista.pack(fill='y', expand=True)
        self.lista.bind('<<ListboxSelect>>', lambda e: self.escolher())
        self.lista.bind('<Double-Button-1>', lambda e: self.copiar())
        dir_ = tk.Frame(j, padx=8, pady=8)
        dir_.pack(side='left', fill='both', expand=True)
        tk.Label(dir_, text='Nome').pack(anchor='w')
        self.var_nome = tk.StringVar()
        tk.Entry(dir_, textvariable=self.var_nome).pack(fill='x', pady=(0, 6))
        tk.Label(dir_, text=self.ROTULO).pack(anchor='w')
        self.montar_campo(dir_)
        self.extras(dir_)
        botoes = tk.Frame(dir_, pady=6)
        botoes.pack(fill='x')
        for rotulo, cmd in (('Novo', self.novo), ('Salvar', self.salvar), ('Copiar', self.copiar),
                            ('Apagar', self.apagar)):
            tk.Button(botoes, text=rotulo, command=cmd, width=9).pack(side='left', padx=(0, 6))
        self.botoes_extras(botoes)
        self.aviso = tk.Label(dir_, text=self.DICA, fg='#777777', anchor='w')
        self.aviso.pack(fill='x')
        j.bind('<Control-s>', lambda e: self.salvar())
        self.listar()

    # o que muda de um guardador para outro
    def montar_campo(self, pai):
        self.texto = tk.Text(pai, wrap='none', font=('Consolas' if sys.platform == 'win32' else 'Courier', 10),
                             undo=True, height=self.ALTURA)
        self.texto.pack(fill='both', expand=True)

    def extras(self, pai):
        pass

    def botoes_extras(self, botoes):
        pass

    def ler_texto(self):
        return self.texto.get('1.0', 'end').rstrip()

    def por_texto(self, s):
        self.texto.delete('1.0', 'end')
        self.texto.insert('1.0', s)

    def ler_valor(self, it):
        return it[self.CAMPO]

    def montar_item(self, nome, texto):
        return {'nome': nome, self.CAMPO: texto}

    def texto_busca(self, it):
        return it[self.CAMPO]

    def ao_escolher(self, it):
        pass

    def depois_copiar(self, texto):
        pass

    # o resto é igual para todos
    def carregar(self):
        try:
            with open(self.ARQ, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def gravar(self):
        try:
            with open(self.ARQ, 'w', encoding='utf-8') as f:
                json.dump(self.itens, f, ensure_ascii=False, indent=1)
        except OSError:
            self.avisar('não consegui salvar o arquivo')

    def avisar(self, txt):
        self.aviso.config(text=txt)
        self.j.after(2500, lambda: self.aviso.config(text=self.DICA))

    def visiveis(self):
        b = self.var_busca.get().strip().lower()
        return [i for i, it in enumerate(self.itens) if not b or b in it['nome'].lower() or b in self.texto_busca(it).lower()]

    def listar(self):
        self.idx = self.visiveis()
        self.lista.delete(0, 'end')
        for i in self.idx:
            self.lista.insert('end', self.itens[i]['nome'])

    def escolher(self):
        sel = self.lista.curselection()
        if not sel:
            return
        self.atual = self.idx[sel[0]]
        it = self.itens[self.atual]
        self.var_nome.set(it['nome'])
        try:
            self.por_texto(self.ler_valor(it))
        except OSError as e:
            self.por_texto('')
            self.avisar(str(e))
        self.ao_escolher(it)

    def novo(self):
        self.atual = None
        self.lista.selection_clear(0, 'end')
        self.var_nome.set('')
        self.por_texto('')
        self.ao_escolher({})

    def salvar(self):
        nome = self.var_nome.get().strip()
        texto = self.ler_texto()
        if not texto:
            self.avisar(f'escreve o {self.ROTULO} primeiro')
            return
        if not nome:
            nome = texto.split('\n', 1)[0][:40]
        try:
            item = self.montar_item(nome, texto)
        except OSError as e:
            self.avisar(str(e))
            return
        if self.atual is None:
            self.itens.append(item)
            self.atual = len(self.itens) - 1
        else:
            self.itens[self.atual] = item
        self.gravar()
        self.listar()
        if self.atual in self.idx:
            self.lista.selection_set(self.idx.index(self.atual))
        self.avisar('salvo!')

    def copiar(self):
        texto = self.ler_texto()
        sel = self.lista.curselection()
        if sel and not texto:
            try:
                texto = self.ler_valor(self.itens[self.idx[sel[0]]])
            except OSError as e:
                self.avisar(str(e))
                return
        if not texto:
            return
        self.dono.copiar_texto(texto)
        self.depois_copiar(texto)
        self.avisar('copiado!')
        self.dono.falar(self.MSG, 1.5)

    def apagar(self):
        if self.atual is None:
            return
        from tkinter import messagebox
        if not messagebox.askyesno('Apagar', f"Apagar \"{self.itens[self.atual]['nome']}\"?", parent=self.j):
            return
        del self.itens[self.atual]
        self.gravar()
        self.novo()
        self.listar()

    def fechar(self):
        setattr(self.dono, self.JANELA, None)
        self.j.destroy()


class GuardadorSQL(Guardador):
    pass


class GuardadorPS(Guardador):
    """Comandos PowerShell salvos. 'Rodar' executa (sem admin, sem janela preta) e copia o resultado."""
    ARQ = PSS
    TITULO = 'Claudinho · Comandos PowerShell'
    ROTULO = 'Comando PowerShell'
    CAMPO = 'cmd'
    JANELA = 'janela_ps'
    MSG = 'comando copiado!'
    DICA = 'duplo clique copia o comando · Rodar executa'
    ALTURA = 7
    GEO = '860x600'

    def extras(self, pai):
        self.var_conf = tk.BooleanVar(value=True)
        tk.Checkbutton(pai, text='Perguntar antes de rodar', variable=self.var_conf).pack(anchor='w')
        self.var_limpar = tk.BooleanVar(value=False)
        tk.Checkbutton(pai, text=f'Limpar o resultado da área de transferência em {LIMPAR_SENHA_S} s',
                       variable=self.var_limpar).pack(anchor='w')
        tk.Label(pai, text='Resultado').pack(anchor='w')
        self.saida = tk.Text(pai, height=5, wrap='word', bg='#F4F4F4', font=('Consolas' if sys.platform == 'win32' else 'Courier', 10))
        self.saida.pack(fill='x')

    def botoes_extras(self, botoes):
        tk.Button(botoes, text='▶ Rodar', command=self.rodar, width=9, bg='#D97757', fg='white').pack(side='left', padx=(12, 6))

    def montar_item(self, nome, texto):
        return {'nome': nome, 'cmd': texto, 'conf': bool(self.var_conf.get()), 'limpar': bool(self.var_limpar.get())}

    def ao_escolher(self, it):
        self.var_conf.set(it.get('conf', True))
        self.var_limpar.set(it.get('limpar', False))

    def mostrar(self, txt):
        self.saida.delete('1.0', 'end')
        self.saida.insert('1.0', txt)

    def rodar(self):
        cmd = self.ler_texto()
        if not cmd:
            self.avisar('escreve o comando primeiro')
            return
        self.mostrar('rodando…')
        self.dono.executar_ps(self.var_nome.get().strip() or 'comando', cmd, self.var_conf.get(), parent=self.j,
                              limpar=self.var_limpar.get(),
                              depois=lambda ok, txt: (self.mostrar(txt) if self.j.winfo_exists() else None))


class GuardadorSenhas(Guardador):
    """Nome e senha, só isso. A senha fica criptografada pelo Windows (só abre no seu usuário)."""
    ARQ = SENHAS
    TITULO = 'Claudinho · Senhas'
    ROTULO = 'Senha'
    CAMPO = 'seg'
    JANELA = 'janela_senhas'
    MSG = 'senha copiada (some em %d s)' % LIMPAR_SENHA_S
    DICA = 'duplo clique copia a senha'

    def montar_campo(self, pai):
        self.var_senha = tk.StringVar()
        self.entrada = tk.Entry(pai, textvariable=self.var_senha, show='•', font=('Consolas', 11))
        self.entrada.pack(fill='x')
        self.var_ver = tk.BooleanVar(value=False)
        tk.Checkbutton(pai, text='Mostrar a senha', variable=self.var_ver,
                       command=lambda: self.entrada.config(show='' if self.var_ver.get() else '•')).pack(anchor='w')
        tk.Label(pai, justify='left', fg='#777777', wraplength=420,
                 text='Fica criptografada com o seu usuário do Windows: o arquivo não abre em outro PC '
                      'nem em outra conta. Nada vai pra internet.').pack(anchor='w', pady=(14, 0))

    def ler_texto(self):
        return self.var_senha.get()

    def por_texto(self, s):
        self.var_senha.set(s)

    def ler_valor(self, it):
        return decifrar(it['seg'])

    def montar_item(self, nome, texto):
        return {'nome': nome, 'seg': cifrar(texto)}

    def texto_busca(self, it):
        return ''  # busca só pelo nome

    def depois_copiar(self, texto):
        self.dono.limpar_depois(texto)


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


class Claudinho:
    def __init__(self):
        self.estado = Estado()
        self.leitor = Leitor(self.estado)
        self.consumo = Consumo()
        self.desktop = MonitorDesktop()
        cfg = self.cfg = ler_cfg()
        aplicar_tema(cfg.get('tema_janelas', 'claro'), cfg.get('tema_baloes', 'escuro'))
        self.sprite = MASCOTES.get(cfg.get('mascote'), MASCOTES['claudinho'])
        self.cabeca, self.rosto = cfg.get('cabeca', 'nenhum'), cfg.get('rosto', 'nenhum')
        self.pescoco = cfg.get('pescoco', 'nenhum')
        self.escala = min(1.6, max(0.5, float(cfg.get('tamanho', 1.0))))
        self.tela_toda = bool(cfg.get('tela_toda', False))
        self.fixo = bool(cfg.get('fixo', False))
        self.na_cama = False
        self._dormiu_na_cama = False
        self.janela_cama = None
        self.janela_sql = self.janela_ps = self.janela_senhas = self.janela_jira = self.janela_cesta = None
        self.janela_lista_jira = self.janela_atalhos = self.janela_trabalhei = None
        self.menu_aberto = False
        self.sem_balao_ate = 0.0
        self.fila_main, self.fila_hk = queue.Queue(), queue.Queue()
        self.jira = {'itens': None, 'erro': '', 'buscando': False}
        self.prox_jira = time.time() + 20
        self.placar, self.cesta_cool = 0, 0.0
        self.hk_itens, self.hk_erros, self.hk_mtime = [], [], []
        self.prox_hk = time.time() + 3
        self.atalhos = Atalhos(self.fila_hk)
        self._sono = False
        # animações extras (cada uma guarda quando começou / até quando vai)
        agora0 = time.time()
        self.cafe_ate, self.prox_cafe = 0.0, agora0 + 120
        self.espreguica = 0.0
        self.tropeco = 0.0
        self.confete = 0.0
        self.carinho_ate = 0.0
        self.biscoito = 0.0
        self.alerta_ate = 0.0
        self.festejados = set()
        # interações
        self.cliques = []
        self.vel = (0.0, 0.0)
        self.afago = {'x': None, 'dir': 0, 'viradas': []}
        self.prox_seguir = agora0 + 5
        self.timer = None  # {'fim': t, 'tipo': 'lembrete' | 'foco' | 'pausa', 'min': n}
        self._mons = (0.0, None)
        self.aberto = False
        self.mudo = bool(cfg.get('mudo', False))
        self.comentarios = True
        self.agendar_comentario()
        self.quadro = 0
        self.ultima_leitura = 0
        self.arraste = (0, 0, 0, 0, False)
        self.segurando = False  # no colo do mouse
        self.queda = None  # caindo de volta para a barra: {'vy', 't', 'chao'}
        self.frase_pouso = None
        self.mov, self.agito, self.tonto_ate = (0.0, 0, 0), 0.0, 0.0  # sacudida = fica tonto
        self.fechando = 0.0  # quando começou a fechar o notebook (acabou a vez)
        self.andando = None  # passeio em curso: {'alvo': x, 'dir': -1 ou 1}
        self.prox_passeio = time.time() + 3
        self.esticar = 0.0  # quando esticar as pernas depois de acabar um trabalho
        self.ult_passo = time.time()

        r = self.raiz = tk.Tk()
        r.title('Claudinho')
        r.overrideredirect(True)
        r.attributes('-topmost', True)
        if MAC:
            # no Mac a transparência é da janela inteira, sem cor-chave
            fundo = 'systemTransparent'
            r.attributes('-transparent', True)
        else:
            fundo = CHAVE
            try:
                r.attributes('-transparentcolor', CHAVE)
            except tk.TclError:
                pass
        r.configure(bg=fundo)
        # (ox, oy) é o canto de cima da área inteira (LARG x ALT); no Mac a janela encolhe para o
        # canto de baixo à direita quando não há balão, para não segurar cliques de quem está atrás
        self.ox, self.oy = self.posicao_inicial()
        self.tamanho = (LARG, ALT)

        self.tela = tk.Canvas(r, width=LARG, height=ALT, bg=fundo, highlightthickness=0, bd=0)
        self.aplicar_geometria()
        self.tela.bind('<ButtonPress-1>', self.pegar)
        self.tela.bind('<B1-Motion>', self.arrastar)
        self.tela.bind('<ButtonRelease-1>', self.soltar)
        self.tela.bind('<Button-3>', self.menu)
        if MAC:  # botão direito no Mac
            self.tela.bind('<Button-2>', self.menu)
            self.tela.bind('<Control-Button-1>', self.menu)
        # passar o mouse por cima mostra o resumo; sem mouse, só o boneco
        self.sobre = False
        self.pulo = 0.0  # quando terminou (ele pula)
        self.pisca_ate = 0.0
        self.prox_pisca = time.time() + 2.5
        self.tela.bind('<Enter>', lambda e: self.pairar(True))
        self.tela.bind('<Leave>', lambda e: self.pairar(False))
        # some em reunião/apresentação (app em tela cheia) e quando você pede
        self.escondido = False
        self.esconder_ate = 0.0
        self.ultima_checagem = 0.0
        # sono de verdade e clique duplo
        self.ultimo_evento = time.time()
        self.fala_txt, self.fala_ate = '', 0.0
        self.clique_pendente = None
        self.ignorar_soltar = False
        self.tela.bind('<Double-Button-1>', self.duplo)
        self.tela.bind('<Motion>', self.mexer_mouse)
        self.tela.bind('<MouseWheel>', lambda e: self.mudar_tamanho(self.escala + (0.1 if e.delta > 0 else -0.1)))
        self.tela.bind('<Button-4>', lambda e: self.mudar_tamanho(self.escala + 0.1))  # rodinha no Linux
        self.tela.bind('<Button-5>', lambda e: self.mudar_tamanho(self.escala - 0.1))

        def novo_menu(pai):
            return tk.Menu(pai, tearoff=0)
        self.cardapio = c0 = novo_menu(r)
        c0.add_command(label='Abrir o Claude', command=self.abrir_app)
        c0.add_command(label='Conversar com ele (clique)', command=self.abrir_conversa)
        c0.add_command(label='Abrir / fechar a lista', command=self.alternar)
        c0.add_separator()

        # Aparência: acessórios e tamanho
        self.var_cabeca = tk.StringVar(value=self.cabeca)
        self.var_rosto = tk.StringVar(value=self.rosto)
        self.var_pescoco = tk.StringVar(value=self.pescoco)
        self.var_sazonal = tk.BooleanVar(value=self.cfg.get('sazonal', True))
        self.var_pijama = tk.BooleanVar(value=self.cfg.get('pijama', True))
        apar = novo_menu(c0)
        self.var_mascote = tk.StringVar(value=self.cfg.get('mascote', 'claudinho'))
        masc = novo_menu(apar)
        for chave, nome in (('claudinho', 'Claudinho (o Clawd laranja)'), ('galinha', 'Galinha'), ('gato', 'Gatinho')):
            masc.add_radiobutton(label=nome, value=chave, variable=self.var_mascote,
                                 command=lambda: self.trocar_mascote(self.var_mascote.get()))
        apar.add_cascade(label='Mascote', menu=masc)
        self.var_tema_j = tk.StringVar(value=self.cfg.get('tema_janelas', 'claro'))
        self.var_tema_b = tk.StringVar(value=self.cfg.get('tema_baloes', 'escuro'))
        tema = novo_menu(apar)
        for titulo, var, chave in (('Janelas (SQL, senhas, Jira…)', self.var_tema_j, 'janelas'),
                                   ('Balões e caixa de conversa', self.var_tema_b, 'baloes')):
            sub_t = novo_menu(tema)
            for valor, nome in (('claro', 'Claro'), ('escuro', 'Escuro')):
                sub_t.add_radiobutton(label=nome, value=valor, variable=var,
                                      command=lambda c=chave, v=var: self.mudar_tema(**{c: v.get()}))
            tema.add_cascade(label=titulo, menu=sub_t)
        apar.add_cascade(label='Tema', menu=tema)
        apar.add_separator()
        for titulo, itens, var in (('Cabeça', CABECAS, self.var_cabeca), ('Rosto', ROSTOS, self.var_rosto),
                                   ('Pescoço', PESCOCOS, self.var_pescoco)):
            sub = novo_menu(apar)
            for chave, nome in itens:
                sub.add_radiobutton(label=nome, value=chave, variable=var, command=self.trocar_acessorio)
            apar.add_cascade(label=titulo, menu=sub)
        self.var_tamanho = tk.DoubleVar(value=self.escala)
        tam = novo_menu(apar)
        for f, nome in ((0.6, 'Mini (60%)'), (0.8, 'Pequeno (80%)'), (1.0, 'Normal'), (1.3, 'Grande (130%)'),
                        (1.6, 'Gigante (160%)')):
            tam.add_radiobutton(label=nome, value=f, variable=self.var_tamanho,
                                command=lambda: self.mudar_tamanho(self.var_tamanho.get()))
        tam.add_separator()
        tam.add_command(label='Dica: gire a rodinha do mouse em cima dele', state='disabled')
        apar.add_cascade(label='Tamanho', menu=tam)
        apar.add_separator()
        apar.add_command(label='Sortear um visual', command=self.sortear_visual)
        apar.add_checkbutton(label='Visual da estação (Natal, aniversário)', variable=self.var_sazonal,
                             command=self.trocar_acessorio)
        apar.add_checkbutton(label='Touca de dormir à noite', variable=self.var_pijama, command=self.trocar_acessorio)
        apar.add_command(label='Meu aniversário…', command=self.pedir_aniversario)
        c0.add_cascade(label='Aparência', menu=apar)

        # Jeito dele: som, comentários, onde anda, sono
        comp = self.menu_comp = novo_menu(c0)
        comp.add_command(label='Silenciar sons', command=self.alternar_som)
        self.i_som = comp.index('end')
        comp.add_command(label='Parar de comentar', command=self.alternar_comentarios)
        self.i_coment = comp.index('end')
        comp.add_command(label='Esconder por 1 hora', command=self.esconder_1h)
        comp.add_separator()
        self.var_tela_toda = tk.BooleanVar(value=self.tela_toda)
        comp.add_checkbutton(label='Andar pela tela toda', variable=self.var_tela_toda, command=self.alternar_tela_toda)
        self.var_fixo = tk.BooleanVar(value=self.fixo)
        comp.add_checkbutton(label='Fixar aqui (não passear)', variable=self.var_fixo, command=self.alternar_fixo)
        comp.add_separator()
        comp.add_command(label='Dormir agora', command=self.ir_dormir)
        cama = novo_menu(comp)
        cama.add_command(label='Colocar a caminha', command=self.colocar_cama)
        cama.add_command(label='Ir pra caminha agora', command=lambda: self.ir_pra_cama(dormir=False))
        cama.add_separator()
        cama.add_command(label='Aumentar', command=lambda: self.tamanho_cama(1.2))
        cama.add_command(label='Diminuir', command=lambda: self.tamanho_cama(1 / 1.2))
        cama.add_command(label='Tamanho normal', command=lambda: self.tamanho_cama(None))
        cama.add_separator()
        cama.add_command(label='Tirar a caminha', command=self.tirar_cama)
        comp.add_cascade(label='Caminha (ninho, para a galinha)', menu=cama)
        c0.add_cascade(label='Jeito dele', menu=comp)

        # Ferramentas: o que você guarda e roda
        ferr = novo_menu(c0)
        self.sub_ps, self.sub_senhas, self.sub_jira = novo_menu(ferr), novo_menu(ferr), novo_menu(ferr)
        ferr.add_cascade(label='Comandos PowerShell', menu=self.sub_ps)
        ferr.add_cascade(label='Senhas', menu=self.sub_senhas)
        ferr.add_command(label='Guardador de SQL…', command=self.abrir_sql)
        hk = novo_menu(ferr)
        hk.add_command(label='Editar atalhos extras (.hk)…', command=self.editar_atalhos)
        hk.add_command(label='Recarregar agora', command=lambda: self.carregar_atalhos(avisar=True))
        hk.add_command(label='Ver atalhos ligados', command=self.ver_atalhos)
        hk.add_separator()
        hk.add_command(label='Atalhos das funcionalidades…', command=self.configurar_atalhos)
        ferr.add_cascade(label='Atalhos de teclado', menu=hk)
        ferr.add_command(label='No que trabalhei hoje…', command=self.abrir_trabalhei)
        ferr.add_cascade(label='Jira (meus DEC)', menu=self.sub_jira)
        lemb = novo_menu(ferr)
        for n in (5, 15, 25, 50):
            lemb.add_command(label=f'Me lembra em {n} min', command=lambda n=n: self.iniciar_timer('lembrete', n))
        lemb.add_separator()
        lemb.add_command(label='Pomodoro (25 min de foco + 5 de pausa)', command=lambda: self.iniciar_timer('foco', 25))
        lemb.add_command(label='Cancelar', command=self.cancelar_timer)
        ferr.add_cascade(label='Lembrete / Pomodoro', menu=lemb)
        c0.add_cascade(label='Ferramentas', menu=ferr)

        # Diversão
        div = novo_menu(c0)
        self.var_cesta = tk.BooleanVar(value=bool(self.cfg.get('cesta', False)))
        div.add_checkbutton(label='Cesta de basquete (me joga nela!)', variable=self.var_cesta, command=self.alternar_cesta)
        div.add_command(label='Girar a cesta (virar pro outro lado)', command=self.girar_cesta)
        div.add_command(label='Aumentar a cesta', command=lambda: self.tamanho_cesta(1.2))
        div.add_command(label='Diminuir a cesta', command=lambda: self.tamanho_cesta(1 / 1.2))
        div.add_command(label='Tamanho normal da cesta', command=lambda: self.tamanho_cesta(None))
        div.add_command(label='Zerar o placar', command=self.zerar_placar)
        div.add_separator()
        div.add_command(label='Dar um biscoito', command=self.dar_biscoito)
        c0.add_cascade(label='Diversão', menu=div)

        c0.add_separator()
        if sys.platform == 'win32':
            self.var_inicio = tk.BooleanVar(value=inicia_com_windows())
            c0.add_checkbutton(label='Iniciar com o Windows', variable=self.var_inicio,
                               command=lambda: definir_inicio(self.var_inicio.get()))
        c0.add_command(label='Procurar atualização (GitHub)…', command=self.procurar_atualizacao)
        c0.add_command(label=f'Claudinho {VERSAO}', state='disabled')
        c0.add_command(label='Fechar o Claudinho', command=self.sair)
        if not (sys.platform == 'win32' or MAC):  # no Linux o menu não trava: avisa quando fechar
            c0.bind('<Unmap>', lambda e: self.menu_fechou())

        if self.cfg.get('cesta'):
            self.mostrar_cesta()
        self.carregar_atalhos()
        self.mostrar_cama()
        self.passo()

    # posição ------------------------------------------------------------------
    def posicao_inicial(self):
        try:
            with open(POS, encoding='utf-8') as f:
                p = json.load(f)
            return int(p['x']), int(p['y'])
        except (OSError, ValueError, KeyError):
            pass
        w, h = self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight()
        return w - LARG - 16, h - ALT - (90 if MAC else 56)  # acima da barra de tarefas / do Dock

    def area_da_tela(self):
        """(x, y, largura, altura) de todos os monitores juntos. No Windows, a tela virtual; nos
        outros, a tela que o Tk conhece."""
        if sys.platform == 'win32':
            try:
                u = ctypes.windll.user32
                w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
                if w and h:
                    return u.GetSystemMetrics(76), u.GetSystemMetrics(77), w, h
            except Exception:
                pass
        return 0, 0, self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight()

    def monitores(self):
        """Área útil (sem barra de tarefas) de cada monitor: [(esq, topo, dir, base)]."""
        if sys.platform == 'win32':
            try:
                import ctypes.wintypes as wt

                class MI(ctypes.Structure):
                    _fields_ = [('cbSize', wt.DWORD), ('rcMonitor', wt.RECT), ('rcWork', wt.RECT), ('dwFlags', wt.DWORD)]
                res = []
                u = ctypes.windll.user32

                def cb(h, dc, r, l):
                    m = MI()
                    m.cbSize = ctypes.sizeof(MI)
                    if u.GetMonitorInfoW(h, ctypes.byref(m)):
                        res.append((m.rcWork.left, m.rcWork.top, m.rcWork.right, m.rcWork.bottom))
                    return 1
                PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)
                u.EnumDisplayMonitors(None, None, PROC(cb), 0)
                if res:
                    return res
            except Exception:
                pass
        vx, vy, vw, vh = self.area_da_tela()
        return [(vx, vy + 30, vx + vw, vy + vh - (90 if MAC else 48))]

    def linha_barra(self, mon):
        """oy em que os pés do boneco ficam em cima da barra de tarefas deste monitor."""
        return mon[3] - ALT + 12 + AFUNDAR_NA_BARRA

    def limites_passeio(self, mon):
        """Faixa de (ox, oy) em que o boneco inteiro fica dentro deste monitor."""
        esq, topo, dir_, base = mon
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        return esq - bx + 10, dir_ - LARG, topo - by + 10, base - ALT

    def monitor_atual(self, mons):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cx, cy = self.ox + bx + CW * PW / 2, self.oy + by + CH * PH / 2
        for m in mons:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m
        return min(mons, key=lambda m: abs(cx - (m[0] + m[2]) / 2) + abs(cy - (m[1] + m[3]) / 2))

    def salvar_posicao(self):
        try:
            with open(POS, 'w', encoding='utf-8') as f:
                json.dump({'x': int(self.ox), 'y': int(self.oy)}, f)
        except OSError:
            pass

    def passear(self, modo):
        """À toa (nenhuma sessão trabalhando, ou só esperando você), de vez em quando ele dá uma
        volta: anda de lado pela mesma altura, para e fica onde parou. Trabalhando, fica no lugar."""
        import random
        agora = time.time()
        dt = min(0.5, agora - self.ult_passo)
        self.ult_passo = agora
        sono = self.dormindo_agora(modo)
        if modo in ('trabalhando', 'atencao', 'compactando', 'erro'):
            self.esticar = 0  # o trabalho já recomeçou: fica para a próxima
        livre = (modo in ('ocioso', 'suavez') and not sono and not self.segurando and not self.aberto
                 and not self.sobre and not self.escondido and agora >= self.tonto_ate
                 and agora - self.fechando > 4 and not self.queda)
        # indo para a caminha: segue mesmo se o sono chegar no caminho
        indo_cama = bool(self.andando and self.andando.get('cama') and not self.segurando and not self.queda
                         and not self.escondido)
        if self.andando:
            if not livre and not indo_cama:  # algo aconteceu (sessão começou, mouse por cima, pego): para onde está
                a = self.andando
                if a.get('portal') and not a.get('saiu'):  # no meio do portal: termina a passagem
                    self.ox, self.oy = a['alvo'], a.get('alvo_y', self.oy)
                    self.aplicar_geometria()
                self.portal = None
                self.andando = None
                self.salvar_posicao()
                return
            if agora - self.tropeco < 1.3:  # tropeçou: fica um pouco no chão antes de seguir
                return
            if (not (self.andando.get('arco') or self.andando.get('portal') or self.andando.get('cama'))
                    and random.random() < dt * 0.012):
                self.tropeco = agora
                self.raiz.after(1300, lambda: self.falar(random.choice(['opa…', 'ninguém viu isso', 'tá tudo bem!']), 2))
                return
            a = self.andando
            ty = a.get('alvo_y', self.oy)
            if a.get('portal'):
                # abre um portal na frente, entra encolhendo, sai crescendo do portal da outra tela
                if 'ini' not in a:
                    a['ini'] = agora
                    self.portal = {'ini': agora, 'dir': a['dir']}
                    if agora >= self.fala_ate and random.random() < 0.35:
                        self.falar(random.choice(['abracadabra!', 'atalho!', 'até já!']), 1.2)
                k = agora - a['ini']
                if k >= PORTAL_DUR * 0.5 and not a.get('saiu'):
                    a['saiu'] = True
                    self.ox, self.oy = a['alvo'], ty
                    self.aplicar_geometria()
                if k >= PORTAL_DUR:
                    self.andando = a.get('depois')
                    if a.get('cama'):
                        self.chegou_na_cama(a)
                return
            if a.get('teleporte'):  # igual o pacman: sai por um lado e aparece no outro monitor
                self.ox, self.oy = a['alvo'], ty
                self.andando = a.get('depois')
                self.aplicar_geometria()
                return
            if a.get('arco'):  # pulão de uma barra para a outra
                if 'ini' not in a:
                    a['ini'] = (self.ox, self.oy, agora)
                x0, y0, t0 = a['ini']
                k = min(1.0, (agora - t0) / 0.7)
                altura = 70 + abs(ty - y0)
                self.ox = x0 + (a['alvo'] - x0) * k
                self.oy = y0 + (ty - y0) * k - altura * 4 * k * (1 - k)
                if k >= 1:
                    self.andando = a.get('depois')
                    self.pulo = agora
                self.aplicar_geometria()
                return
            ddx, ddy = a['alvo'] - self.ox, ty - self.oy
            dist = (ddx * ddx + ddy * ddy) ** 0.5
            passo = 70 * dt  # px por segundo
            if dist > passo:
                self.ox += ddx / dist * passo
                self.oy += ddy / dist * passo
            else:
                self.ox, self.oy = a['alvo'], ty
                if a.get('depois'):
                    self.andando = a['depois']
                elif a.get('volta') is not None:
                    # esticando as pernas entre um trabalho e outro: vira e volta para o lugar
                    self.andando = {'alvo': a['volta'], 'dir': -a['dir']}
                else:
                    self.andando = None
                    self.salvar_posicao()
                    self.prox_passeio = agora + random.uniform(1, 4)  # pausa curta e segue andando
                    if a.get('cama'):
                        self.chegou_na_cama(a)
            self.aplicar_geometria()
        elif self.fixo or self.na_cama:
            pass  # fixado (ou deitado na caminha): não sai passeando
        elif livre and self.esticar and agora >= self.esticar:
            # acabou um trabalho: depois do "ufa! acabei!", uma voltinha curta, ida e volta
            self.esticar = 0
            vx, vy, vw, vh = self.area_da_tela()
            bx = LARG - CW * PW - 26
            minimo, maximo = vx - bx + 10, vx + vw - LARG
            dirc = -1 if self.ox + 140 > maximo else 1 if self.ox - 140 < minimo else random.choice((-1, 1))
            self.andando = {'alvo': self.ox + dirc * random.uniform(70, 140), 'dir': dirc, 'volta': self.ox}
            self.falar(random.choice(['esticando as pernas', 'uma voltinha e já volto', 'alongando…']), 2.5)
        elif livre and agora >= self.prox_seguir and self.seguir_mouse(agora):
            pass
        elif livre and agora >= self.prox_passeio:
            mons = self.monitores()
            atual = self.monitor_atual(mons)
            if self.tela_toda:
                # passeio pela tela toda: um ponto qualquer da área útil, às vezes em outro monitor
                destino = random.choice(mons) if len(mons) > 1 and random.random() < 0.3 else atual
                minx, maxx, miny, maxy = self.limites_passeio(destino)
                alvo, alvo_y = random.uniform(minx, maxx), random.uniform(miny, maxy)
                if destino == atual and abs(alvo - self.ox) + abs(alvo_y - self.oy) < 80:
                    self.prox_passeio = agora + 1
                    return
                self.andando = {'alvo': alvo, 'alvo_y': alvo_y, 'dir': 1 if alvo >= self.ox else -1}
                if random.random() < 0.1 and agora >= self.fala_ate:
                    self.falar(random.choice(['vou dar uma volta', 'explorando a tela', 'passeando…']), 2.2)
                return
            # passeio só pela barra de tarefas: anda de lado e às vezes atravessa para o outro monitor
            outros = [m for m in mons if m != atual and (m[0] >= atual[2] or m[2] <= atual[0])]
            destino = random.choice(outros) if outros and random.random() < 0.4 else atual
            minx, maxx, _, _ = self.limites_passeio(destino)
            alvo, alvo_y = random.uniform(minx, maxx), self.linha_barra(destino)
            if destino == atual and abs(alvo - self.ox) < 60:
                self.prox_passeio = agora + 1
                return
            perna = {'alvo': alvo, 'alvo_y': alvo_y, 'dir': 1 if alvo >= self.ox else -1}
            if destino != atual:
                # vai até a borda deste monitor e passa para a barra do outro
                ax0, ax1, _, _ = self.limites_passeio(atual)
                ya = self.linha_barra(atual)
                if destino[0] >= atual[2]:
                    ponte, entrada = (ax1, ya), (minx, alvo_y)
                else:
                    ponte, entrada = (ax0, ya), (maxx, alvo_y)
                perna = {'alvo': entrada[0], 'alvo_y': entrada[1], 'dir': 1 if entrada[0] >= ponte[0] else -1,
                         'depois': perna}
                if abs(ya - alvo_y) > 2:  # barras desalinhadas: não sobe andando, pula ou teletransporta
                    if TROCA_MONITOR in ('pulo', 'portal'):
                        jeito = TROCA_MONITOR
                    elif TROCA_MONITOR == 'alternar':
                        jeito = self._troca = 'portal' if getattr(self, '_troca', 'portal') == 'pulo' else 'pulo'
                    else:
                        jeito = random.choice(('pulo', 'portal'))
                    perna['arco' if jeito == 'pulo' else 'portal'] = True
                perna = {'alvo': ponte[0], 'alvo_y': ponte[1], 'dir': 1 if ponte[0] >= self.ox else -1,
                         'depois': perna}
            self.andando = perna
            if random.random() < 0.1 and agora >= self.fala_ate:
                self.falar(random.choice(['vou dar uma volta', 'esticando as pernas', 'passeando…']), 2.2)

    def manter_na_tela(self):
        """Mantém o boneco em pé na barra de tarefas do monitor em que ele está (também traz de
        volta se ele ficou fora da tela, ou se você soltou ele no meio da tela)."""
        if self.segurando or self.andando or self.queda or self.na_cama:
            return
        m = self.monitor_atual(self.monitores())
        minx, maxx, miny, maxy = self.limites_passeio(m)
        if self.tela_toda:  # pode ficar em qualquer lugar: só não deixa sair da tela
            x, y = min(max(self.ox, minx), maxx), min(max(self.oy, miny), self.linha_barra(m))
            if (round(x), round(y)) != (round(self.ox), round(self.oy)):
                self.ox, self.oy = x, y
                self.aplicar_geometria()
            return
        x, y = min(max(self.ox, minx), maxx), self.linha_barra(m)
        if self.oy < y - 2:
            self.comecar_queda()
        elif (round(x), round(y)) != (round(self.ox), round(self.oy)):
            self.ox, self.oy = x, y
            self.aplicar_geometria()

    def mons_cache(self):
        t, m = self._mons
        if not m or time.time() - t > 2:
            m = self.monitores()
            self._mons = (time.time(), m)
        return m

    def monitor_sob_x(self, mons):
        """Monitor embaixo do boneco olhando só o x (para quando ele está voando)."""
        bx = LARG - CW * PW - 26
        cx = self.ox + bx + CW * PW / 2
        for m in mons:
            if m[0] <= cx < m[2]:
                return m
        return min(mons, key=lambda m: abs(cx - (m[0] + m[2]) / 2))

    def comecar_queda(self, vx=0.0, vy=0.0):
        """Solto no ar: cai com gravidade até a barra de tarefas. Jogado (soltou com o mouse
        rápido), sai voando com a velocidade do mouse, bate nas bordas e quica na barra."""
        m = self.monitor_atual(self.mons_cache())
        minx, maxx, _, _ = self.limites_passeio(m)
        self.ox = min(max(self.ox, minx), maxx)
        chao = self.linha_barra(m)
        jogado = abs(vx) + abs(vy) > 0
        if not jogado and self.oy >= chao - 2:
            self.oy = chao
            self.aplicar_geometria()
            self.pousar()
            return
        self.queda = {'vx': vx, 'vy': vy, 't': time.time(), 'quiques': 0}
        if jogado and (abs(vx) > 900 or vy < -700):
            self.falar('uiiii!', 1.2)
        elif chao - self.oy > 60:
            self.falar('aaaah!', 1.0)

    def cair(self):
        q = self.queda
        if not q or self.segurando:
            return
        agora = time.time()
        dt = min(0.1, agora - q['t'])
        q['t'] = agora
        mons = self.mons_cache()
        x0, y0 = self.centro_boneco()
        q['vy'] += GRAVIDADE * dt
        self.ox += q['vx'] * dt
        self.oy += q['vy'] * dt
        # bate nas bordas de fora dos monitores
        lims = [self.limites_passeio(m) for m in mons]
        esq, dire = min(l[0] for l in lims), max(l[1] for l in lims)
        if self.ox < esq:
            self.ox, q['vx'] = esq, abs(q['vx']) * 0.6
        elif self.ox > dire:
            self.ox, q['vx'] = dire, -abs(q['vx']) * 0.6
        m = self.monitor_sob_x(mons)
        teto = m[1] - (ALT - CH * PH - 12) + 10
        if self.oy < teto:
            self.oy, q['vy'] = teto, abs(q['vy']) * 0.4
        x1, y1 = self.centro_boneco()
        self.checar_cesta(x0, y0, x1, y1, q)
        chao = self.linha_barra(m)
        if self.oy >= chao and q['vy'] >= 0:
            self.oy = chao
            if q['vy'] > 280 and q['quiques'] < 4:  # quica, cada vez mais baixo
                q['vy'] = -q['vy'] * 0.45
                q['vx'] *= 0.7
                q['quiques'] += 1
            else:
                self.queda = None
                self.pousar()
        self.aplicar_geometria()

    def pousar(self):
        self.pulo = time.time()  # pousa com um pulinho
        self.salvar_posicao()
        if self.frase_pouso:
            self.falar(*self.frase_pouso)
            self.frase_pouso = None

    def aplicar_geometria(self):
        w, h = self.tamanho
        pos = (round(self.ox + LARG - w), round(self.oy + ALT - h))
        if getattr(self, '_geo', None) == (w, h, pos):
            return
        if getattr(self, '_geo', (None, None))[:2] == (w, h):
            self.raiz.geometry(f'+{pos[0]}+{pos[1]}')  # só move: bem mais leve que redimensionar
        else:
            self.raiz.geometry(f'{w}x{h}+{pos[0]}+{pos[1]}')
            self.tela.place(x=-(LARG - w), y=-(ALT - h))
        self._geo = (w, h, pos)

    def ajustar_tamanho(self, com_balao):
        if not MAC:
            return  # no Windows o fundo transparente já deixa o clique passar
        novo = (LARG, ALT) if com_balao else (CW * PW + 60, CH * PH + 70)
        if novo != self.tamanho:
            self.tamanho = novo
            self.aplicar_geometria()

    def pegar(self, ev):
        import random
        self.arraste = (ev.x_root, ev.y_root, self.ox, self.oy, False)
        self.mov = (time.time(), ev.x_root, ev.y_root)
        self.agito = 0.0
        self.vel = (0.0, 0.0)
        agora = time.time()
        if self._sono:  # cutucou dormindo: acorda se espreguiçando
            self.ultimo_evento = agora
            self.espreguica = agora
        self.na_cama = False
        self._dormiu_na_cama = False
        if agora < self.alerta_ate:  # clicou nele durante o aviso do lembrete: para de chamar
            self.alerta_ate = 0
            self.falar('beleza!', 1.5)
        # muitos cliques seguidos: fica tonto
        self.cliques = [c for c in self.cliques if agora - c < 1.4] + [agora]
        if len(self.cliques) >= 5:
            self.cliques = []
            self.tonto_ate = agora + 2.5
            self.falar(random.choice(['para de me cutucar!', 'ai ai ai…', 'tô vendo estrelas']), 2.5)

    def arrastar(self, ev):
        import random
        x0, y0, wx, wy, ja = self.arraste
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if abs(dx) + abs(dy) > 3:
            self.arraste = (x0, y0, wx, wy, True)
            self.ox, self.oy = wx + dx, wy + dy
            self.aplicar_geometria()
            agora = time.time()
            if not ja:  # acabou de ser pego
                self.segurando = True
                self.falar(random.choice(FRASES_COLO), 999)
            # sacudida: soma o caminho percorrido em alta velocidade, que vai esfriando sozinho
            t0, mx, my = self.mov
            passo = max(1e-3, agora - t0)
            dist = ((ev.x_root - mx) ** 2 + (ev.y_root - my) ** 2) ** 0.5
            self.agito *= 0.5 ** (passo / 0.35)
            if dist / passo > 1400:  # px/s
                self.agito += dist
            self.mov = (agora, ev.x_root, ev.y_root)
            vx, vy = (ev.x_root - mx) / passo, (ev.y_root - my) / passo
            self.vel = (self.vel[0] * 0.4 + vx * 0.6, self.vel[1] * 0.4 + vy * 0.6)
            if self.agito > 900:
                if agora >= self.tonto_ate:
                    self.falar(random.choice(['tô tonto…', 'para, para, para!', 'tudo girando…']), 999)
                self.tonto_ate = agora + 2.5

    def soltar(self, ev):
        if self.ignorar_soltar:  # o soltar do segundo clique de um clique duplo
            self.ignorar_soltar = False
            return
        if self.segurando:
            import random
            self.segurando = False
            # a frase sai quando ele pousar na barra
            if time.time() < self.tonto_ate:
                self.frase_pouso = (random.choice(['ufa… o mundo tá rodando', 'onde eu tô?']), 2.5)
            else:
                self.frase_pouso = (random.choice(['ufa, chão firme!', 'obrigado!', 'gostei daqui']), 1.6)
        if self.arraste[4] or self.frase_pouso:
            vx, vy = self.vel
            if time.time() - self.mov[0] > 0.12:  # parou o mouse antes de soltar: não foi jogado
                vx = vy = 0.0
            if (vx * vx + vy * vy) ** 0.5 > 500:
                lim = 2600
                self.comecar_queda(max(-lim, min(lim, vx)), max(-lim, min(lim, vy)))
            elif self.tela_toda:
                self.manter_na_tela()  # tela toda: fica onde você soltou
                self.pousar()
            else:
                self.comecar_queda()  # soltou no meio da tela: cai de volta na barra
            try:
                with open(POS, 'w', encoding='utf-8') as f:
                    json.dump({'x': int(self.ox), 'y': int(self.oy)}, f)
            except OSError:
                pass
        else:
            # espera um pouco: se vier o segundo clique, é clique duplo e a conversa não abre
            self.clique_pendente = self.raiz.after(260, self.abrir_conversa)

    def duplo(self, ev):
        """Clique duplo: ele pula e fala uma frase curta."""
        import random
        if self.clique_pendente:
            self.raiz.after_cancel(self.clique_pendente)
            self.clique_pendente = None
        self.ignorar_soltar = True
        if self._sono:
            self.espreguica = time.time()
            self.falar('hmm… oi! tava dormindo', 2.8)
        else:
            self.falar(self.frase(), 2.8)
            self.pulo = time.time()
        self.ultimo_evento = max(self.ultimo_evento, time.time() - SONO_FUNDO + 60)  # acorda por um minuto

    def frase(self, espontanea=False):
        """Uma frase sobre o que está acontecendo agora ou, metade das vezes, uma das FRASES."""
        import random
        agora = agora_ms()
        vivas = self.estado.vivas(agora)
        s = vivas[0] if vivas else None
        m = s.modo_atual(agora) if s else 'ocioso'
        p = s.projeto if s else ''
        minutos = int((agora - s.desde) / 60000) if s and s.desde else 0
        sobre_agora = {
            'atencao': f'ei, preciso de você no {p}!',
            'erro': f'deu ruim no {p}… me ajuda?',
            'trabalhando': (random.choice(['tô pegando fogo aqui!', 'a equipe toda tá rodando', 'alguém traz um extintor?'])
                            if self.em_chamas(vivas, agora)
                            else f'{minutos} min no {p}, mas tá andando' if minutos >= 10
                            else f'tô no {p}, já já termino'),
            'compactando': 'organizando as ideias, rapidinho',
            'suavez': (f'o {p} tá te esperando faz {minutos} min' if minutos >= 10
                       else f'terminei no {p}! sua vez'),
        }
        hora = time.localtime().tm_hour
        if espontanea and hora >= 19:
            return random.choice(['já passou das 19h, hein', 'amanhã tem mais', 'fecha o dia com um commit?'])
        if espontanea and 12 <= hora < 13 and random.random() < 0.5:
            return 'hora do almoço, eu seguro as pontas'
        if m in sobre_agora and (m in ('atencao', 'erro') or random.random() < 0.5):
            return sobre_agora[m]
        extra = {'Galinha': FRASES_GALINHA, 'Gato': FRASES_GATO}.get(self.sprite['nome'])
        if extra and random.random() < 0.4:
            return random.choice(extra)
        return random.choice(FRASES)

    def falar(self, texto, segundos):
        self.fala_txt = texto
        self.fala_ate = time.time() + segundos

    def agendar_comentario(self):
        import random
        self.proximo_comentario = time.time() + random.uniform(COMENTARIO_MIN, COMENTARIO_MAX)

    def dormindo_agora(self, modo):
        """Dormindo de verdade: sem sessão há 40 min. Mas indo para a caminha ele ainda está acordado."""
        if self.andando and self.andando.get('cama'):
            return False
        return modo == 'ocioso' and time.time() - self.ultimo_evento > SONO_FUNDO

    def comentar_de_vez_em_quando(self, modo):
        """Solta um comentário sozinho de vez em quando. Fica quieto quando alguém precisa de você
        (o boneco já está acenando), no sono fundo, com o balão aberto ou se você desligou."""
        if time.time() < self.proximo_comentario:
            return
        self.agendar_comentario()
        dormindo = self.dormindo_agora(modo)
        if (not self.comentarios or dormindo or modo in ('atencao', 'erro') or self.aberto or self.sobre
                or time.time() < self.fala_ate):
            return
        self.falar(self.frase(espontanea=True), 5)

    def alternar_comentarios(self):
        self.comentarios = not self.comentarios
        if self.comentarios:
            self.agendar_comentario()

    def menu(self, ev):
        # nada de balão, frase, lista ou caixa de conversa por baixo do menu: tudo fecha antes
        self.menu_aberto = True
        self.sobre = False
        self.aberto = False
        self.fala_ate = 0.0
        self.fechar_conversa()
        self.desenhar()
        self.montar_submenus()
        self.menu_comp.entryconfigure(self.i_som, label='Ligar sons' if self.mudo else 'Silenciar sons')
        self.menu_comp.entryconfigure(self.i_coment, label='Parar de comentar' if self.comentarios else 'Voltar a comentar')
        estilo_menu(self.cardapio)
        try:
            self.cardapio.tk_popup(ev.x_root, ev.y_root)
        finally:
            self.cardapio.grab_release()
        if sys.platform == 'win32' or MAC:  # lá o tk_popup só volta quando o menu fecha
            self.menu_fechou()

    def menu_fechou(self):
        self.menu_aberto = False
        self.sem_balao_ate = time.time() + 0.8  # o mouse ainda está em cima: não abre o balão de novo na hora

    def sair(self):
        self.atalhos.parar()
        self.raiz.destroy()

    def montar_submenus(self):
        m = self.sub_ps
        m.delete(0, 'end')
        for it in self.ler_json(PSS)[:25]:
            m.add_command(label=curto(it.get('nome', '?'), 40),
                          command=lambda it=it: self.executar_ps(it['nome'], it['cmd'], it.get('conf', True),
                                                                 limpar=it.get('limpar', False)))
        if m.index('end') is not None:
            m.add_separator()
        m.add_command(label='Editar comandos…', command=self.abrir_ps)
        m = self.sub_senhas
        m.delete(0, 'end')
        if sys.platform == 'win32' or os.environ.get('CLAUDINHO_TESTE'):
            for it in self.ler_json(SENHAS)[:25]:
                m.add_command(label=curto(it.get('nome', '?'), 40), command=lambda it=it: self.copiar_senha(it))
            if m.index('end') is not None:
                m.add_separator()
        m.add_command(label='Editar senhas…', command=self.abrir_senhas)
        m = self.sub_jira
        m.delete(0, 'end')
        if self.jira_configurado():
            tecla = self.atalhos_fixos().get('jira')
            m.add_command(label='Abrir a lista dos DEC' + (f'   ({tecla})' if tecla else ''), command=self.abrir_jira)
            m.add_separator()
            for it in (self.jira['itens'] or [])[:12]:
                m.add_command(label=curto(f"{it['chave']} · {it['resumo']}", 50), command=lambda k=it['chave']: self.abrir_dec(k))
            if m.index('end') is not None:
                m.add_separator()
            m.add_command(label='Atualizar agora', command=lambda: self.atualizar_jira(manual=True))
        m.add_command(label='Configurar (site, e-mail, token)…' if self.jira_configurado()
                      else 'Configurar (falta o token)…', command=self.configurar_jira)

    def alternar(self):
        self.fechar_conversa()
        self.aberto = not self.aberto
        self.desenhar()

    def pairar(self, sobre):
        if sobre and (self.menu_aberto or time.time() < self.sem_balao_ate):
            return
        self.sobre = sobre
        self.desenhar()

    def alternar_som(self):
        self.mudo = not self.mudo
        self.cfg['mudo'] = self.mudo
        salvar_cfg(self.cfg)

    def esconder_1h(self):
        self.esconder_ate = time.time() + 3600
        self.aberto = False

    def manter_por_cima(self):
        """O Windows tira o "sempre por cima" de janelas sem borda de vez em quando (ao trocar de
        app, abrir o navegador em tela cheia, voltar do bloqueio). Uma vez por segundo ele se
        coloca de novo no topo, sem roubar o foco de quem você está usando."""
        try:
            if sys.platform == 'win32':
                for janela in (self.janela_cama, self.janela_cesta, self.raiz):  # o boneco por último: fica na frente
                    if janela:
                        hwnd = int(janela.wm_frame(), 16)
                        # HWND_TOPMOST, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
                        ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(-1), 0, 0, 0, 0,
                                                          0x0001 | 0x0002 | 0x0010)
            else:
                for janela in (self.janela_cama, self.janela_cesta):
                    if janela:
                        janela.attributes('-topmost', True)
                        janela.lift()
                self.raiz.attributes('-topmost', True)
                self.raiz.lift()
        except Exception:
            pass

    def enxugar_memoria(self, agora):
        """Windows: de minuto em minuto devolve ao sistema as páginas de memória que ele não está
        usando (o que o Gerenciador de Tarefas mostra cai bastante; o que ele precisar volta sozinho)."""
        if sys.platform != 'win32' or agora - getattr(self, '_enxugou', 0) < 60:
            return
        self._enxugou = agora
        try:
            ctypes.windll.kernel32.SetProcessWorkingSetSize(ctypes.c_void_p(-1), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
        except Exception:
            pass

    def checar_visibilidade(self):
        """Some quando há um app em tela cheia ou apresentação (o próprio Windows diz, o mesmo
        sinal que ele usa para segurar as notificações) ou quando você pediu para esconder."""
        agora = time.time()
        if agora - self.ultima_checagem < 1:
            return
        self.ultima_checagem = agora
        self.enxugar_memoria(agora)
        self.manter_na_tela()
        if not self.escondido:
            self.manter_por_cima()
        sumir =agora < self.esconder_ate or tela_cheia()
        if sumir and not self.escondido:
            self.raiz.withdraw()
            for janela in (self.janela_cama, self.janela_cesta):
                if janela:
                    janela.withdraw()
            self.escondido = True
        elif not sumir and self.escondido:
            for janela in (self.janela_cama, self.janela_cesta):
                if janela:
                    janela.deiconify()
            self.raiz.deiconify()
            self.raiz.attributes('-topmost', True)
            self.escondido = False

    # som -----------------------------------------------------------------------
    def tocar(self, tipo):
        if self.mudo or self.escondido:
            return  # escondido = provavelmente em reunião: sem barulho
        try:
            arq = self.arquivo_som(tipo)
            if sys.platform == 'win32':
                import winsound
                if arq:  # sininho macio, bem mais baixo que o bipe do Windows
                    winsound.PlaySound(arq, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                    return
                som = {'atencao': winsound.MB_ICONEXCLAMATION, 'erro': winsound.MB_ICONHAND}.get(tipo, winsound.MB_OK)
                winsound.MessageBeep(som)
            elif MAC:
                import subprocess
                subprocess.Popen(['afplay', arq] if arq else ['afplay', '/System/Library/Sounds/Glass.aiff'],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    # laço ----------------------------------------------------------------------
    def passo(self):
        agora = agora_ms()
        # o que os hooks entregaram desde o último passo
        novos = []
        while True:
            try:
                novos += traduzir(CHEGADAS.get_nowait())
            except queue.Empty:
                break
        if novos:
            if time.time() - self.ultimo_evento > SONO_FUNDO:
                self.espreguica = time.time()  # acorda se espreguiçando
            self.ultimo_evento = time.time()
            try:
                with open(ARQ, 'a', encoding='utf-8') as f:
                    f.write(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in novos))
            except OSError:
                pass
        for ev in novos:
            modo_novo = self.estado.aplicar(ev)
            s = self.estado.sessoes.get(ev.get('s') or '?')
            if modo_novo in ('atencao', 'erro'):
                self.tocar(modo_novo)
            elif modo_novo == 'suavez':
                # fecha o notebook (0,75 s), depois pula com o joinha
                self.fechando = time.time()
                self.pulo = self.fechando + 0.85
                if not (self.aberto or self.sobre):
                    self.falar('ufa! acabei!', 3.5)
                self.esticar = self.fechando + 4.5  # e depois estica as pernas
                if s and s.trabalhou > 45_000:
                    self.tocar('suavez')
        vivas = self.estado.vivas(agora)
        modo = vivas[0].modo_atual(agora) if vivas else 'ocioso'
        self.checar_visibilidade()
        if self.escondido:  # segue recebendo os eventos, mas não desenha nada
            self.raiz.after(500, self.passo)
            return
        self.quadro += 1
        self.trabalhos_prontos()
        self.atalhos_prontos()
        agora_s = time.time()
        if agora_s >= self.prox_jira:
            self.prox_jira = agora_s + JIRA_CADA
            self.atualizar_jira()
        if agora_s >= self.prox_hk:
            self.prox_hk = agora_s + 3
            if self.mtime_hk() != self.hk_mtime:
                self.carregar_atalhos(avisar=True)
        self.checar_timer()
        self.rotinas(modo)
        self.comentar_de_vez_em_quando(modo)
        self.cair()
        self.passear(modo)
        # voando: a janela anda a ~60 quadros/s, mas o desenho em si só precisa de ~30
        if not (self.queda and self.quadro % 2):
            self.desenhar()
        # ritmo do desenho: rápido só quando ele se mexe; parado, quase não acorda
        mexendo = (modo in ('trabalhando', 'atencao', 'erro', 'compactando') or self.sobre or self.segurando
                   or self.andando or self.queda
                   or time.time() < self.tonto_ate or time.time() - self.fechando < 1.2
                   or time.time() - self.pulo < 0.8 or time.time() < self.fala_ate or self.animando())
        if self.queda:
            ritmo = 16  # voo e quique bem lisinhos
        elif self.andando or self.segurando:
            ritmo = 33
        else:
            ritmo = 80 if mexendo else 300 if modo == 'suavez' else 500
        self.raiz.after(ritmo, self.passo)

    # desenho -------------------------------------------------------------------
    def desenhar(self):
        c = self.tela
        c.delete('all')
        agora = agora_ms()
        vivas = self.estado.vivas(agora)
        modo = vivas[0].modo_atual(agora) if vivas else 'ocioso'
        sono = self.dormindo_agora(modo)
        self._sono = sono
        self._deitado = False  # o boneco avisa se de fato deitou (cobertor e ninho só aparecem aí)
        self._livro = (modo == 'trabalhando' and vivas and vivas[0].desde and agora - vivas[0].desde > 5 * 60_000
                       and int(time.time() / 20) % 2 == 1)
        quieto = modo == 'ocioso' and not (self.aberto or self.sobre or self.andando or time.time() < self.fala_ate
                                           or self.animando() or self.timer)
        self.raiz.attributes('-alpha', (0.4 if sono else 0.55) if quieto else 1.0)

        bx = LARG - CW * PW - 26  # sobra à direita para o "!"
        by = ALT - CH * PH - 12
        agentes = len(vivas[0].agentes) if vivas and modo == 'trabalhando' else 0
        n_atencao = sum(1 for s in vivas if s.modo_atual(agora) == 'atencao')
        self.boneco(bx, by, modo, agentes, n_atencao, sono, self.em_chamas(vivas, agora))
        self.desenhar_portal(bx, by)
        if self.na_cama and self._deitado:  # cobertorzinho (galinha: a palha do ninho); só se ele está mesmo deitado
            ct = by + CH * PH - 2.2 * PH * 0.55
            if self.sprite['nome'] == 'Galinha':
                self.ret(bx - 4, ct + 2, CW * PW + 8, CH * PH - (ct - by) - 1, '#C98F2B')
                self.ret(bx - 4, ct, CW * PW + 8, 4, '#D9A441')
                for i, (dx_, dy_) in enumerate(((6, 5), (22, 7), (41, 4), (58, 8), (73, 5), (86, 7))):
                    self.ret(bx - 2 + dx_, ct + dy_, 9, 2, '#9A651B')
                    self.ret(bx + dx_ + 3, ct - 3 + (i % 2) * 2, 2, 5, '#E3B955')
            else:
                self.ret(bx - 2, ct, CW * PW + 4, CH * PH - (ct - by) + 1, '#5B7BD5')
                self.ret(bx - 2, ct, CW * PW + 4, 3, '#8FA8EE')
        # tamanho: desenha no normal e escala tudo a partir dos pés (o balão vem depois, sem escala)
        f = self.escala
        # grande demais: puxa para a esquerda para o chapéu e o "!" não cortarem na borda da janela
        self._desloc = max(0.0, (CW * PW / 2 + 22) * f - (LARG - bx - CW * PW / 2))
        if f != 1:
            c.scale('all', bx + CW * PW / 2, by + CH * PH, f, f)
        if self._desloc:
            c.move('all', -self._desloc, 0)

        # balão só sob demanda: mouse por cima (resumo), clique (lista) ou a frase do clique duplo
        if self.aberto:
            linhas = (self.lista(vivas, agora) + self.linhas_timer() + self.linhas_desktop(True)
                      + self.linhas_consumo(True) + self.linhas_jira(True) + self.linhas_basquete(True) + self.linhas_pc())
        elif self.sobre:
            extra = (self.linhas_timer() + self.linhas_desktop() + self.linhas_consumo() + self.linhas_jira()
                     + self.linhas_basquete())
            linhas = (self.resumo(vivas, agora) or ([] if extra else [('Nenhuma sessão ativa', APAGADO, False)])) + extra
        elif time.time() < self.fala_ate and not self.menu_aberto:
            linhas = [(self.fala_txt, TEXTO, False)]
        else:
            linhas = []
        self.ajustar_tamanho(bool(linhas))
        if linhas:
            self.balao(bx + CW * PW / 2 * (1 - self.escala) - self._desloc - 10, ALT - 12, linhas, modo)

    def em_chamas(self, vivas, agora):
        """Trabalhando pesado: a vez mais longa passou de 20 min, ou há 3+ especialistas ao mesmo
        tempo somando todas as sessões (o orquestrador da NATTO despachando a equipe)."""
        trabalhando = [s for s in vivas if s.modo_atual(agora) == 'trabalhando']
        if not trabalhando or vivas[0].modo_atual(agora) != 'trabalhando':
            return False
        if sum(len(s.agentes) for s in trabalhando) >= FOGO_AGENTES:
            return True
        return any(s.desde and agora - s.desde >= FOGO_MIN for s in trabalhando)

    def ret(self, x, y, w, h, cor):
        self.tela.create_rectangle(round(x), round(y), round(x + w), round(y + h), fill=cor, outline=cor)

    def clawd(self, x, y, olhar=(0, 0), fechado=False, braco=(0, 0), pernas=(0, 0, 0, 0), polegar=False, alto=PH,
              apertado=False, pendurado=None):
        """Desenha o Clawd com o canto de cima à esquerda em (x, y). braco: quantos pixels cada braço
        sobe (esquerdo, direito); pernas: quanto cada perna levanta, em pontos de tela; alto: altura
        de cada pixel (menor que PH = achatado, deitado). apertado: olhos ">  <" (segurado pelo
        mouse); pendurado: fase do balanço das pernas compridas, penduradas no ar."""
        import math
        PH = alto

        m = self.sprite
        if m.get('bate_asas') and pendurado is not None:  # voando: a galinha bate as asas
            bate = 1 + abs(math.sin(pendurado * 1.3)) * 1.6
            braco = (bate, bate)

        def p(px, py, dy=0, dx=0, cor=None):
            self.ret(x + px * PW + dx, y + py * PH + dy, PW, PH, cor or m['cor'])
        for px, py in m['corpo']:
            p(px, py, cor=m['cores'].get((px, py)))
        for px, py in m['bracos']:
            p(px, py - (braco[0] if px < 8 else braco[1]), cor=m['cor_bracos'])
        if polegar and m['bracos']:  # joinha: um pixel em pé em cima do braço direito erguido
            p(15, 2 - braco[1] - 1, cor=m['cor_bracos'])
        for ex_, ey_, cor_, balanca in m.get('extras', ()):  # rabo
            p(ex_, ey_, math.sin(time.time() * 3) * PH * 0.35 if balanca else 0, cor=cor_)
        for i, (px, py) in enumerate(m['pernas']):
            if pendurado is None:
                lev = pernas[i] if i < len(pernas) else 0
                if m.get('patas_braco') and i < 2 and not any(pernas):  # gato: "acena" com as patas da frente
                    lev += braco[0 if px < 8 else 1] * PH * 0.8
                p(px, py, -lev, cor=m['cor_pernas'])
            else:
                # pernas compridas balançando, cada uma num ritmo (esperneando no ar)
                ginga = math.sin(pendurado + i * 1.7) * 2
                p(px, py, 0, ginga * 0.5, cor=m['cor_pernas'])
                p(px, py + 1, 0, ginga, cor=m['cor_pernas'])
        for ex, ey in OLHOS:
            p(ex, ey)  # tapa o buraco do olho e corta de novo para onde ele olha
            ox, oy = ex + olhar[0], ey + olhar[1]
            if apertado:
                # ">" no olho esquerdo e "<" no direito: três tracinhos em cada
                ox0, oy0 = x + ox * PW, y + oy * PH
                ponta, costas = (PW - 2, 0) if ex < 8 else (0, PW - 2)
                self.ret(ox0 + costas, oy0 + PH * 0.05, 2, PH * 0.3, OLHO)
                self.ret(ox0 + ponta, oy0 + PH * 0.35, 2, PH * 0.3, OLHO)
                self.ret(ox0 + costas, oy0 + PH * 0.65, 2, PH * 0.3, OLHO)
            elif fechado:
                self.ret(x + ox * PW, y + oy * PH + PH * 0.42, PW, max(2, PH * 0.16), OLHO)
            else:
                fr = m.get('olho_alto', 1.0)  # olho menor nos bichinhos claros (o do Clawd é o pixel inteiro)
                self.ret(x + ox * PW, y + oy * PH + PH * (1 - fr) / 2, PW, PH * fr, OLHO)
        self.acessorios(x, y, PH)

    def boneco(self, x0, y0, modo, agentes, n_atencao, sono_fundo=False, fogo=False):
        """Só o Clawd: o estado está no jeito de mexer, nos olhos, nos braços e em poucos pixels em volta."""
        import math
        import random
        t = time.time()
        if t > self.prox_pisca:
            self.pisca_ate = t + 0.13
            self.prox_pisca = t + 2.5 + random.random() * 4
        piscando = t < self.pisca_ate
        W = CW * PW

        dy, olhar, braco, pernas, polegar = 0.0, (0, 0), (0, 0), (0, 0, 0, 0), False
        if modo == 'trabalhando':
            # concentrado: quase parado, olhos lendo a tela de um lado para o outro,
            # mãos tocando o teclado de leve, uma de cada vez
            dy = -abs(math.sin(t * 2)) * 0.8
            olhar = ([0, 1, 1, 0, -1, -1][int(t * 2.5) % 6], 0)
            toque = 0.3 if int(t * 5) % 2 else 0
            braco = (toque, 0.3 - toque)
        elif modo == 'atencao':
            dy = math.sin(t * 6) * 2.5
            braco = (0, 1 + int(t * 4) % 2)
        elif modo == 'suavez':
            dy = math.sin(t * 1.6) * 1.5
            braco, polegar = (0, 1), True
        elif modo == 'erro':
            # tonto: balança de um lado para o outro, olhos rodando, braços caídos
            dy = 2
            x0 = x0 + math.sin(t * 3) * 4
            olhar = [(-1, 0), (0, -1), (1, 0), (0, 0)][int(t * 6) % 4]
            braco = (-0.5, -0.5)
        elif modo == 'compactando':
            # se espreguiçando: os dois braços sobem e descem devagar, olhos apertados
            estica = 1 + (math.sin(t * 1.8) > 0)
            braco = (estica, estica)
            dy = -estica
        else:
            dy = 4 + math.sin(t * 0.9) * 1.5
        # olhos seguem o mouse quando ele está à toa
        if modo in ('suavez', 'ocioso') or self.sobre:
            try:
                centro = self.raiz.winfo_rootx() + x0 + W / 2
                olhar = (max(-1, min(1, round((self.raiz.winfo_pointerx() - centro) / 160))), 0)
            except tk.TclError:
                pass
        # fixado aqui: os olhos acompanham o mouse por toda a tela, também para cima e para baixo
        seguindo = False
        if (self.fixo and not self.andando and not self.segurando and not self.queda and not (sono_fundo and not self.sobre)
                and modo in ('ocioso', 'suavez', 'trabalhando', 'atencao')):
            try:
                dx = self.raiz.winfo_pointerx() - (self.raiz.winfo_rootx() + x0 + W / 2)
                dy_ = self.raiz.winfo_pointery() - (self.raiz.winfo_rooty() + y0 + CH * PH * 0.35)
                vy = 0 if abs(dy_) < 60 else (1 if dy_ > 0 else -1)
                if self.sprite['nome'] != 'Claudinho':
                    vy = max(0, vy)  # a crista e as orelhas ficam em cima: o olho só desce
                olhar = (0 if abs(dx) < 70 else (1 if dx > 0 else -1), vy)
                seguindo = True
            except tk.TclError:
                pass
        # mouse por cima: ele acena (a não ser que já esteja com o braço ocupado)
        if self.sobre and modo in ('ocioso', 'trabalhando'):
            braco = (braco[0], 1 + int(t * 5) % 2)
        # pulo de quando termina
        dt = t - self.pulo
        if 0 <= dt < 0.6:
            dy -= 16 * math.sin(math.pi * dt / 0.6)
        fechado = (modo in ('ocioso', 'compactando') and not self.sobre and not seguindo) or piscando
        if self.andando:
            # andando: pernas alternando (duas sobem, duas descem), quicando, olhando para onde vai
            fase = int(t * 7) % 2
            pernas = (3, 0, 3, 0) if fase else (0, 3, 0, 3)
            braco = (0.4, 0) if fase else (0, 0.4)
            dy = -abs(math.sin(t * 7 * math.pi / 2)) * 1.5
            olhar = (self.andando['dir'], 0)
            polegar = False
            fechado = piscando
        tonto = t < self.tonto_ate
        if self.queda and not self.segurando:
            # voando / caindo: braços para cima, pernas balançando, olhos apertados
            self.clawd(x0, y0, (0, 0), False, (2, 2), pernas, False, PH, apertado=True, pendurado=t * 12)
            return
        # tropeção no meio do passeio: cai sentado, levanta uma poeirinha
        tr = t - self.tropeco
        if 0 <= tr < 1.3 and not self.segurando:
            k = max(0.0, 1 - tr / 1.3)
            self.clawd(x0 + math.sin(tr * 30) * 2 * k, y0 + 4 * k, (0, 1), tr < 0.5, (-0.5, -0.5), (0, 0, 0, 0))
            for i in range(5):
                f = min(1.0, tr / 0.9)
                px = x0 + W / 2 + (i - 2) * 9 * (0.4 + f)
                self.ret(px, y0 + CH * PH - 6 - f * 8 - (i % 2) * 3, 3, 3, '#B8B8B8')
            return

        if self.segurando or tonto:
            # no colo do mouse: braços para cima, pernas penduradas esperneando, olhos ">  <".
            # Sacudido rápido (ou logo depois): estrelinhas girando e olhos rodando, tonto.
            if self.segurando:
                self.clawd(x0, y0 - 6, olhar, False, (2, 2), pernas, False, PH,
                           apertado=not tonto, pendurado=t * 9)
            else:
                self.clawd(x0 + math.sin(t * 3) * 4, y0 + 2, olhar, False, (-0.5, -0.5), pernas)
            if tonto:
                # os olhos rodando por cima do desenho (tapa e corta de novo)
                rodar = [(-1, 0), (0, -1), (1, 0), (0, 0)][int(t * 8) % 4]
                bx0 = x0 if self.segurando else x0 + math.sin(t * 3) * 4
                by0 = y0 - 6 if self.segurando else y0 + 2
                for ex, ey in OLHOS:
                    self.ret(bx0 + ex * PW - PW, by0 + ey * PH - PH * 0.2, PW * 3, PH * 1.4, self.sprite['cor'])
                    self.ret(bx0 + (ex + rodar[0] * 0.4) * PW, by0 + (ey + rodar[1] * 0.3) * PH, PW, PH, OLHO)
                for i in range(3):
                    a = t * 5 + i * 2 * math.pi / 3
                    cx, cy = bx0 + W / 2 + math.cos(a) * W * 0.45, by0 - 9 + math.sin(a) * 5
                    self.ret(cx - 2, cy - 2, 4, 4, AMARELO if i else BRANCO_ESTRELA)
            return

        fech = t - self.fechando if self.fechando else 99
        if modo == 'suavez' and fech < 1.0 and not self.sobre:
            # acabou: olha para baixo e fecha o notebook; depois pula com o joinha ("ufa! acabei!")
            self.clawd(x0, y0, (0, 0.3), False, (0.3, 0.3), pernas)
            f = min(1.0, fech / 0.75)
            lx, ly, lw, lh = x0 + 1 * PW, y0 + 2.5 * PH, 14 * PW, 3 * PH
            tampa = lh * (1 - f)
            if tampa > 1:
                self.ret(lx, ly + lh - tampa, lw, tampa, '#4A5059')
                self.ret(lx, ly + lh - tampa, lw, 2, '#9FD3FF')
            self.ret(lx - 4, ly + lh - (3 if f >= 1 else 0), lw + 8, 3 if f < 1 else 6, '#2E3238')
            return

        if sono_fundo and not self.sobre:
            # dormindo de verdade: achatado no chão, respirando devagar, "Z" grande subindo
            self._deitado = True
            alto = PH * 0.55 + math.sin(t * 1.2) * 0.6
            y = y0 + CH * PH - CH * alto
            self.clawd(x0, y, (0, 0), True, (-0.3, -0.3), pernas, False, alto)
            for k in range(2):
                f = (t * 0.25 + k / 2) % 1
                if f < 0.85:
                    self.tela.create_text(x0 + W + 4 + f * 10, y - 4 - f * 22, text='Z' if k else 'z', fill=APAGADO,
                                          font=(FONTE, 11 if k else 9, 'bold'))
            return

        # alarme do lembrete: acena com os dois braços, "!" piscando
        alerta = t < self.alerta_ate
        if alerta:
            dy = math.sin(t * 6) * 2.5
            braco = (1 + int(t * 4) % 2, 1 + (int(t * 4) + 1) % 2)
            fechado = False
        livre_anim = modo == 'ocioso' and not self.sobre and not self.andando and not alerta
        cafe = livre_anim and t < self.cafe_ate
        gole = cafe and (self.cafe_ate - t) % 4 < 1.5
        if cafe:
            braco = (braco[0], 1.6 if gole else 0.7)
            fechado = gole or piscando
        # lendo um livro no lugar do notebook (trabalho comprido)
        if modo == 'trabalhando' and getattr(self, '_livro', False) and not self.sobre:
            olhar, braco = (0, 0.3), (0.6, 0.6)
        # espreguiçando ao acordar
        esp = t - self.espreguica
        if 0 <= esp < 1.8:
            k = math.sin(math.pi * esp / 1.8)
            braco, dy, fechado = (2.6 * k, 2.6 * k), dy - 4 * k, True
        # bocejo nos últimos segundos antes de dormir
        falta = SONO_FUNDO - (t - self.ultimo_evento)
        bocejo = livre_anim and 0 < falta < 7
        if bocejo:
            fechado, braco = True, (0, 1.2)
        # carinho: olhinhos fechados de felicidade, balançando
        carinho = t < self.carinho_ate
        if carinho:
            fechado = True
            dy -= abs(math.sin(t * 8)) * 2
        # biscoito: cai do céu, ele pega e come
        bis = t - self.biscoito
        comendo = 0.8 <= bis < 3.6
        if 0 <= bis < 3.6:
            braco = (braco[0], 1.4)
            if comendo:
                fechado = int(t * 6) % 2 == 0
        y = y0 + dy
        self.clawd(x0, y, olhar, fechado, braco, pernas, polegar)
        if cafe:
            mx, my = x0 + 15 * PW + 1, y + (2 - braco[1]) * PH - 4
            self.ret(mx, my, 9, 10, '#EDEDED')
            self.ret(mx + 1, my + 1, 7, 2, '#6B3F22')
            self.ret(mx + 9, my + 2, 3, 2, '#EDEDED')
            self.ret(mx + 11, my + 2, 2, 5, '#EDEDED')
            self.ret(mx + 9, my + 6, 3, 2, '#EDEDED')
            for i in range(3):
                f = (t * 0.8 + i / 3) % 1
                self.ret(mx + 3 + math.sin(t * 4 + i * 2) * 2, my - 3 - f * 14, 2, 3, '#CFCFCF' if f < 0.7 else '#9E9E9E')
        if bocejo:
            k = min(1.0, (7 - falta) / 2) if falta > 5 else min(1.0, falta / 2)
            self.ret(x0 + 7 * PW, y + 2.1 * PH, 2 * PW, max(2, PH * 1.1 * k), '#5A1E14')
        if carinho:
            for i in range(3):
                f = (t * 0.7 + i / 3) % 1
                lado = (-14, W + 6, W / 2 - 3)[i]
                hx0, hy0 = x0 + lado + math.sin(t * 3 + i) * 3, y + 6 - f * 40 - (30 if i == 2 else 0)
                cor = '#FF6F91' if f < 0.75 else '#FFB3C6'
                for cx, cy, w in ((0, 0, 3), (4, 0, 3), (0, 2, 7), (1, 4, 5), (2, 6, 3)):
                    self.ret(hx0 + cx, hy0 + cy, w, 2, cor)
        if 0 <= bis < 3.6:
            mx, my = x0 + 15 * PW, y + (2 - 1.4) * PH - 2
            if bis < 0.8:
                f = bis / 0.8
                my = (y - 70) + (my - (y - 70)) * f * f
            tam = 10 if bis < 1.4 else 8 if bis < 2.2 else 5 if bis < 3.0 else 2
            self.ret(mx, my, tam, tam, '#C68B4E')
            if tam >= 5:
                self.ret(mx + 2, my + 2, 2, 2, '#5A3A1E')
                self.ret(mx + tam - 4, my + tam - 3, 2, 2, '#5A3A1E')
            if comendo:
                for i in range(3):
                    f = ((t - self.biscoito) * 1.5 + i / 3) % 1
                    self.ret(mx - 2 + i * 4, my + tam + f * 16, 2, 2, '#C68B4E')
        if alerta and int(t * 3) % 2:
            self.ret(x0 + W + 6, y - 6, 4, 13, AMARELO)
            self.ret(x0 + W + 6, y + 10, 4, 4, AMARELO)
        # confete de comemoração
        cf = t - self.confete
        if 0 <= cf < 3.2:
            cores = (AMARELO, VERMELHO, AZUL, VERDE, '#FF6F91', '#B388FF')
            for i in range(26):
                sx = math.sin(i * 12.9898) * 43758.5453 % 1
                sv = math.sin(i * 78.233) * 12345.678 % 1
                px = x0 + W / 2 + (sx - 0.5) * W * 2.2 + math.sin(cf * 5 + i) * 4
                py = y0 - 70 - sv * 40 + cf * (60 + sv * 50)
                if py < y0 + CH * PH:
                    self.ret(px, py, 4, 3 if (i + int(cf * 8)) % 2 else 4, cores[i % len(cores)])

        if modo == 'compactando':
            # gotinhas de suor caindo dos lados da cabeça
            for i, lado in enumerate((-1, 1)):
                f = (t * 1.2 + i / 2) % 1
                gx = x0 + W / 2 + lado * (W / 2 + 4)
                self.ret(gx - 2, y + f * 18, 4, 6, AZUL)
        elif modo == 'erro':
            # estrelinhas girando em volta da cabeça
            for i in range(3):
                a = t * 4 + i * 2 * math.pi / 3
                cx, cy = x0 + W / 2 + math.cos(a) * W * 0.45, y - 8 + math.sin(a) * 5
                self.ret(cx - 2, cy - 2, 4, 4, AMARELO if i else BRANCO_ESTRELA)
        elif modo == 'atencao' and int(t * 3) % 2:
            # "!" ao lado, piscando
            self.ret(x0 + W + 6, y - 6, 4, 13, AMARELO)
            self.ret(x0 + W + 6, y + 10, 4, 4, AMARELO)
        elif modo == 'trabalhando' and getattr(self, '_livro', False) and not self.sobre:
            # trabalho comprido: alterna o notebook com um livrinho aberto, virando a página
            lx, ly, lw, lh = x0 + 3 * PW, y0 + 2.6 * PH, 10 * PW, 2.4 * PH
            self.ret(lx - 2, ly - 2, lw + 4, lh + 4, '#7A3E1D')
            self.ret(lx, ly, lw / 2 - 1, lh, '#FFF8E7')
            self.ret(lx + lw / 2 + 1, ly, lw / 2 - 1, lh, '#FFF8E7')
            for i in range(3):
                self.ret(lx + 4, ly + 5 + i * 6, lw / 2 - 9, 2, '#C9BFA8')
                self.ret(lx + lw / 2 + 5, ly + 5 + i * 6, lw / 2 - 9, 2, '#C9BFA8')
            f = (t % 3) / 0.6
            if f < 1:  # virando a página
                self.ret(lx + lw / 2 + (lw / 2 - 2) * (1 - 2 * f) * (1 if f < 0.5 else -1), ly, 3, lh, '#FFFFFF')
            for i in range(3):
                sobe = 4 if int(t * 4) % 3 == i else 0
                self.ret(x0 + W / 2 - 2 + (i - 1) * 9, y0 - 12 - sobe, 4, 4, LARANJA)
        elif modo == 'trabalhando':
            # o notebook na frente: a tampa (vista de trás) cobre o corpo do meio para baixo,
            # e ele espia por cima. O filete azul na borda de cima é a luz da tela.
            lx, ly, lw, lh = x0 + 1 * PW, y0 + 2.5 * PH, 14 * PW, 3 * PH
            self.ret(lx, ly, lw, lh, '#4A5059')
            self.ret(lx, ly, lw, 2, '#9FD3FF')
            self.ret(lx + lw / 2 - 3, ly + lh / 2 - 3, 6, 6, LARANJA)  # o logo
            self.ret(lx - 4, ly + lh, lw + 8, 3, '#2E3238')  # a base, na mesa
            if fogo:
                # pegando fogo: chamas de pixel tremulando em cima da cabeça, mais altas no meio,
                # vermelho na base, laranja no meio, amarelo na ponta
                for i, px in enumerate(range(2, 14)):
                    meio = 1 - abs(px - 7.5) / 6.5
                    alt = 2 + meio * 4 + math.sin(t * 11 + i * 1.9) * 1.2 + math.sin(t * 7 - i) * 0.8
                    n = max(1, int(alt))
                    for k in range(n):
                        cor = FOGO[0] if k < n * 0.45 else FOGO[1] if k < n - 1 else FOGO[2]
                        self.ret(x0 + px * PW, y - 4 - k * 4, PW, 4, cor)
            else:
                # três pontinhos de "pensando" em cima da cabeça, subindo em onda;
                # um fica amarelo para cada especialista trabalhando (até 3)
                for i in range(3):
                    sobe = 4 if int(t * 4) % 3 == i else 0
                    cor = AMARELO if i < min(agentes, 3) else LARANJA
                    self.ret(x0 + W / 2 - 2 + (i - 1) * 9, y0 - 12 - sobe, 4, 4, cor)
        elif modo == 'ocioso' and not self.sobre and not self.andando and not (cafe or bocejo or carinho or alerta
                                                                              or 0 <= bis < 3.6 or 0 <= esp < 1.8):
            for k in range(2):
                f = (t * 0.5 + k / 2) % 1
                if f < 0.85:
                    self.tela.create_text(x0 + W + 2 + f * 8, y - 2 - f * 16, text='z', fill=APAGADO,
                                          font=(FONTE, 9, 'bold'))
        if n_atencao > 1:
            # mais de uma sessão esperando: um contador pequeno no canto
            cx, cy = x0 + W + 14, y0 - 10
            self.tela.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill=AMARELO, outline=AMARELO)
            self.tela.create_text(cx, cy, text=str(n_atencao), fill=ESCURO, font=(FONTE, 8, 'bold'))

    def resumo(self, vivas, agora):
        """Balão fechado: a sessão mais urgente e quantas mais há. Linhas: (texto, cor, negrito)."""
        if not vivas:
            return []
        s = vivas[0]
        m = s.modo_atual(agora)
        out = []
        if m == 'atencao':
            out.append(('Precisa de você', AMARELO, True))
            out.append((curto(f'{s.projeto} · {s.aviso}', 50), TEXTO, False))
        elif m == 'erro':
            out.append(('Deu erro', VERMELHO, True))
            out.append((curto(f'{s.projeto} · {s.aviso}', 50), TEXTO, False))
        elif m == 'suavez':
            out.append(('Sua vez', VERDE, True))
            out.append((curto(f'{s.projeto} · {s.nome()}', 50), APAGADO, False))
        else:
            out.append((curto(f'{s.projeto} · {s.nome()}', 50), TEXTO, True))
            ags = sorted(s.agentes.values(), key=lambda g: g['desde'], reverse=True)
            if ags:
                out.append((curto(f"{ags[0]['tipo']}: {ags[0]['fala']}", 50), LARANJA, False))
            else:
                out.append((f'Trabalhando · {tempo(agora - s.desde)}', APAGADO, False))
        outras = vivas[1:]
        n_atencao = sum(1 for x in outras if x.modo_atual(agora) in ('atencao', 'erro'))
        n_trab = sum(1 for x in outras if x.modo_atual(agora) == 'trabalhando')
        n_vez = sum(1 for x in outras if x.modo_atual(agora) == 'suavez')
        extra = []
        if n_atencao:
            extra.append(f'+{n_atencao} esperando você')
        if n_trab:
            extra.append(f'+{n_trab} trabalhando')
        if n_vez:
            extra.append(f'+{n_vez} sua vez')
        if extra:
            out.append((' · '.join(extra), AMARELO if n_atencao else APAGADO, False))
        return out

    def lista(self, vivas, agora):
        """Balão aberto: as sessões agrupadas por projeto."""
        if not vivas:
            return [('Nenhuma sessão ativa', APAGADO, False)]
        grupos = {}
        for s in vivas:  # já vem por urgência: o projeto mais urgente fica em cima
            grupos.setdefault(s.projeto, []).append(s)
        out = []
        for projeto, sessoes in grupos.items():
            out.append((projeto, TEXTO, True))
            for s in sessoes:
                m = s.modo_atual(agora)
                out.append((('●', COR_MODO[m]), f' {NOME_MODO[m]:<16}' + curto(s.nome(), 30), TEXTO))
                if m in ('atencao', 'erro'):
                    out.append(('      ' + curto(s.aviso, 46), COR_MODO[m], False))
                elif m == 'trabalhando':
                    for g in sorted(s.agentes.values(), key=lambda g: g['desde'])[:3]:
                        out.append((curto(f"      ↳ {g['tipo']} · {g['fala']}", 46) + f" · {tempo(agora - g['desde'])}", APAGADO, False))
        return out[:8]

    def trocar_mascote(self, nome=None):
        """Claudinho <-> Galinha. Sem argumento, alterna (é o que o atalho faz)."""
        ordem = ['claudinho', 'galinha', 'gato']
        if nome is None:
            nome = ordem[(ordem.index(self.cfg.get('mascote', 'claudinho')) + 1) % len(ordem)]
        self.cfg['mascote'] = nome
        salvar_cfg(self.cfg)
        self.sprite = MASCOTES[nome]
        self.var_mascote.set(nome)
        self.falar({'galinha': 'có có! agora sou galinha', 'gato': 'miau! agora sou gato'}.get(nome, 'voltei a ser o Claudinho!'), 2.5)
        self.pulo = time.time()
        self.refazer_cama()  # a galinha dorme em ninho

    def trocar_acessorio(self):
        self.cabeca, self.rosto, self.pescoco = self.var_cabeca.get(), self.var_rosto.get(), self.var_pescoco.get()
        self.salvar_tudo()
        self.desenhar()

    def acessorios(self, x, y, alto):
        """Chapéu e óculos por cima do boneco. Grade de u x u px; (0, 0) é o canto de cima à
        esquerda da cabeça, que tem 12 u de largura."""
        u = PW
        hx = x + 2 * PW
        cabeca = self.chapeu_atual()

        def q(c0, r0, w, h, cor):  # colunas e linhas da grade
            self.ret(hx + c0 * u, y + r0 * u, w * u, h * u, cor)
        if cabeca == 'mago':
            roxo, escuro = '#5B3FA8', '#3F2A7A'
            q(-1, -1, 14, 1, escuro)
            for i, (c0, w) in enumerate([(1, 10), (2, 8), (2, 8), (3, 6), (3, 6), (4, 4), (5, 3), (6, 2), (7, 2), (8, 1)]):
                q(c0, -2 - i, w, 1, roxo)
            q(4, -4, 1, 1, AMARELO)
            q(7, -6, 1, 1, AMARELO)
            q(3, -2, 1, 1, BRANCO_ESTRELA)
            q(9, -12, 1, 1, AMARELO)
        elif cabeca == 'cartola':
            preto = '#1E1E22'
            q(0, -1, 12, 1, preto)
            q(2, -8, 8, 7, preto)
            q(2, -3, 8, 1, VERMELHO)
            q(3, -8, 1, 4, '#3A3A40')
        elif cabeca == 'bone':
            azul, aba = '#3A6FD8', '#2B55AA'
            q(1, -1, 10, 1, azul)
            q(2, -3, 8, 2, azul)
            q(4, -4, 4, 1, azul)
            q(10, -1, 5, 1, aba)
            q(5, -5, 2, 1, BRANCO_ESTRELA)
        elif cabeca == 'coroa':
            q(1, -2, 10, 2, AMARELO)
            q(1, -1, 10, 1, '#C99A2E')
            for c0 in (1, 5, 6, 10):
                q(c0, -4, 1, 2, AMARELO)
            q(5, -5, 2, 1, VERMELHO)
        elif cabeca in ('natal', 'touca'):
            corpo, borda, pompom = ('#D63B3B', '#FFFFFF', '#FFFFFF') if cabeca == 'natal' else ('#3F5FC4', '#C9D6FF', '#FFE27A')
            for c0, r0, w in ((1, -3, 10), (2, -4, 9), (3, -5, 7), (5, -6, 5), (8, -7, 3), (10, -6, 2), (11, -5, 2)):
                q(c0, r0, w, 1, corpo)
            if cabeca == 'touca':
                for c0, r0 in ((3, -4), (7, -3), (6, -5), (9, -7)):
                    q(c0, r0, 1, 1, '#FFE27A')
            q(-1, -2, 14, 2, borda)
            q(12, -5, 2, 2, pompom)
        elif cabeca == 'festa':
            listras = ('#FF6F91', '#FFE27A')
            for i, (c0, w) in enumerate(((2, 8), (3, 6), (3, 6), (4, 4), (4, 4), (5, 2), (5, 2))):
                q(c0, -1 - i, w, 1, listras[i % 2])
            q(4, -9, 4, 2, '#7FB8E8')
            q(5, -10, 2, 1, '#7FB8E8')
        elif cabeca == 'fone':
            escuro = '#2D2D33'
            q(0, -2, 12, 1, escuro)
            q(-1, -1, 1, 2, escuro)
            q(12, -1, 1, 2, escuro)
            q(-2, 1, 2, 5, escuro)
            q(12, 1, 2, 5, escuro)
            q(-2, 2, 1, 3, VERMELHO)
            q(13, 2, 1, 3, VERMELHO)
        elif cabeca == 'obra':
            amarelo, sombra = '#F2B705', '#C99400'
            q(-1, -1, 14, 1, sombra)
            q(1, -2, 10, 1, amarelo)
            q(2, -3, 8, 1, amarelo)
            q(3, -4, 6, 1, amarelo)
            q(5, -4, 2, 3, sombra)
        elif cabeca == 'pirata':
            preto = '#1C1C1C'
            q(-1, -2, 14, 2, preto)
            q(1, -4, 10, 2, preto)
            q(3, -5, 6, 1, preto)
            q(5, -4, 2, 1, '#F2F2F2')
            q(4, -3, 1, 1, '#F2F2F2')
            q(7, -3, 1, 1, '#F2F2F2')
        elif cabeca == 'flor':
            q(0, -1, 12, 1, '#3E8E41')
            for c0, petala in ((0, '#F48FB1'), (4.5, '#FFFFFF'), (9, '#B388FF')):
                q(c0, -3, 3, 1, petala)
                q(c0 + 1, -4, 1, 3, petala)
                q(c0 + 1, -3, 1, 1, AMARELO)
        elif cabeca == 'boina':
            boina = '#2C3E50'
            q(0, -1, 12, 1, '#1F2D3A')
            q(-1, -2, 12, 1, boina)
            q(0, -3, 10, 1, boina)
            q(5, -4, 1, 1, boina)
        if self.rosto in ('oculos', 'escuros'):
            moldura = '#141414'
            t = 2
            caixas = []
            for ex, ey in OLHOS:
                x0, x1 = x + (ex - 1) * PW, x + (ex + 2) * PW
                y0, y1 = y + ey * alto - alto * 0.25, y + (ey + 1) * alto + alto * 0.25
                caixas.append((x0, x1, y0, y1))
                if self.rosto == 'escuros':
                    self.ret(x0, y0, x1 - x0, y1 - y0, moldura)
                    self.ret(x0 + t + 1, y0 + t + 1, 3, 3, '#5A5A5A')
                else:
                    self.ret(x0, y0, x1 - x0, t, moldura)
                    self.ret(x0, y1 - t, x1 - x0, t, moldura)
                    self.ret(x0, y0, t, y1 - y0, moldura)
                    self.ret(x1 - t, y0, t, y1 - y0, moldura)
            (a0, a1, ay0, ay1), (b0, b1, by0, by1) = caixas
            meio = (ay0 + ay1) / 2
            self.ret(a1, meio - 1, b0 - a1, t, moldura)  # ponte
            self.ret(x + 2 * PW, meio - 1, a0 - (x + 2 * PW), t, moldura)  # hastes
            self.ret(b1, meio - 1, x + 14 * PW - b1, t, moldura)
        elif self.rosto == 'nerd':
            moldura, t = '#141414', 3
            caixas = []
            for ex, ey in OLHOS:
                x0, x1 = x + (ex - 1.4) * PW, x + (ex + 2.4) * PW
                y0, y1 = y + ey * alto - alto * 0.35, y + (ey + 1) * alto + alto * 0.35
                caixas.append((x0, x1))
                self.ret(x0, y0, x1 - x0, t, moldura)
                self.ret(x0, y1 - t, x1 - x0, t, moldura)
                self.ret(x0, y0, t, y1 - y0, moldura)
                self.ret(x1 - t, y0, t, y1 - y0, moldura)
            meio = y + 1.5 * alto
            self.ret(caixas[0][1], meio - 2, caixas[1][0] - caixas[0][1], 3, moldura)
            self.ret((caixas[0][1] + caixas[1][0]) / 2 - 3, meio - 4, 6, 7, '#F5F5F5')  # a fita
        elif self.rosto == 'monoculo':
            ex, ey = OLHOS[1]
            cx, cy, r = x + (ex + 0.5) * PW, y + (ey + 0.5) * alto, max(7, alto * 0.75)
            self.tela.create_oval(round(cx - r), round(cy - r), round(cx + r), round(cy + r), outline='#D4A82A', width=2)
            self.tela.create_line(round(cx), round(cy + r), round(cx + 4), round(y + 3.6 * alto), fill='#D4A82A', width=1)
        elif self.rosto == 'bigode':
            cor = '#3B2416'
            by0 = y + 2.15 * alto
            self.ret(hx + 3.5 * u, by0, 5 * u, max(3, alto * 0.35), cor)
            self.ret(hx + 2.5 * u, by0 + 2, u, max(3, alto * 0.35), cor)
            self.ret(hx + 8.5 * u, by0 + 2, u, max(3, alto * 0.35), cor)
            self.ret(hx + 2 * u, by0 - 1, u * 0.6, 3, cor)
            self.ret(hx + 9.4 * u, by0 - 1, u * 0.6, 3, cor)
        elif self.rosto == 'mascara':
            cor = '#1F2A60'
            top, base = y + alto * 0.55, y + alto * 2.45
            buracos = [(x + (ex - 1) * PW, x + (ex + 2) * PW) for ex, ey in OLHOS]
            iy0, iy1 = y + alto * 0.85, y + alto * 2.15
            esq, dire = x + 2 * PW - u, x + 14 * PW + u
            self.ret(esq, top, dire - esq, iy0 - top, cor)
            self.ret(esq, iy1, dire - esq, base - iy1, cor)
            for a0, a1 in ((esq, buracos[0][0]), (buracos[0][1], buracos[1][0]), (buracos[1][1], dire)):
                self.ret(a0, iy0, a1 - a0, iy1 - iy0, cor)
            self.ret(esq - 2 * u, top + 2, 2 * u, 3, cor)  # pontas do nó
            self.ret(esq - 3 * u, top + 6, 2 * u, 3, cor)
        self.pescoco_desenho(x, y, alto)

    def pescoco_desenho(self, x, y, alto):
        u = PW
        hx = x + 2 * PW
        cx = hx + 6 * u
        if self.pescoco == 'gravata':
            cy = y + 3.45 * alto
            cor, sombra = '#C0392B', '#8E2A20'
            self.ret(cx - 11, cy - 5, 8, 10, cor)
            self.ret(cx + 3, cy - 5, 8, 10, cor)
            self.ret(cx - 11, cy - 5, 2, 10, sombra)
            self.ret(cx + 9, cy - 5, 2, 10, sombra)
            self.ret(cx - 3, cy - 3, 6, 6, sombra)
        elif self.pescoco == 'cachecol':
            topo, alt = y + 2.65 * alto, max(5, alto * 0.75)
            for i in range(14):
                self.ret(hx + (i - 1) * u, topo, u, alt, '#D64541' if (i // 2) % 2 == 0 else '#F2F2F2')
            for i in range(3):
                self.ret(hx + 8 * u, topo + alt + i * (alto * 0.45), 2 * u, alto * 0.45, '#D64541' if i % 2 == 0 else '#F2F2F2')
            self.ret(hx + 8 * u, topo + alt + 3 * alto * 0.45, 2, 3, '#D64541')
            self.ret(hx + 9.5 * u, topo + alt + 3 * alto * 0.45, 2, 3, '#D64541')
        elif self.pescoco == 'cracha':
            # crachá preso no peito com uma presilha, letrinhas "QA" em pixel (escala junto)
            azul, k = '#2B55AA', alto / PH
            cw, ch = 17 * k, 13 * k
            x0, y0 = cx - cw / 2 + 3 * k, y + 4 * alto - ch - 1 * k
            self.ret(x0 - 1, y0 - 1, cw + 2, ch + 2, '#9A5A40')  # sombrinha no corpo
            self.ret(x0, y0, cw, ch, '#FFFFFF')
            self.ret(x0, y0, cw, 3 * k, azul)
            self.ret(x0 + cw / 2 - 3 * k, y0 - 3 * k, 6 * k, 4 * k, '#C9CDD3')  # presilha
            self.ret(x0 + cw / 2 - 1.5 * k, y0 - 2 * k, 3 * k, 1.5 * k, '#8E949C')
            letras = {'Q': ('0110', '1001', '1001', '1011', '0111'), 'A': ('010', '101', '111', '101', '101')}
            pz = 1.6 * k
            lx = x0 + (cw - 8 * pz) / 2
            for letra in 'QA':
                for r, linha in enumerate(letras[letra]):
                    for col, bit in enumerate(linha):
                        if bit == '1':  # sem contorno: pixel tão pequeno com contorno vira borrão
                            px0, py0 = lx + col * pz, y0 + 3.9 * k + r * pz
                            self.tela.create_rectangle(px0, py0, px0 + pz, py0 + pz, fill='#1A1A1A', outline='')
                lx += (len(letras[letra][0]) + 1) * pz

    def chapeu_atual(self):
        """O chapéu que aparece agora: touca para dormir à noite, chapéu de festa no aniversário,
        gorro em dezembro (se você não escolheu outro), senão o escolhido."""
        hora = time.localtime().tm_hour
        if self._sono and self.cfg.get('pijama', True) and (hora >= 22 or hora < 7):
            return 'touca'
        if self.cfg.get('sazonal', True):
            if self.cfg.get('aniversario') == time.strftime('%d/%m'):
                return 'festa'
            if time.localtime().tm_mon == 12 and self.cabeca == 'nenhum':
                return 'natal'
        return self.cabeca

    def salvar_tudo(self):
        self.cfg.update({'cabeca': self.cabeca, 'rosto': self.rosto, 'pescoco': self.pescoco,
                         'sazonal': self.var_sazonal.get(), 'pijama': self.var_pijama.get()})
        salvar_cfg(self.cfg)

    def sortear_visual(self):
        import random
        self.var_cabeca.set(random.choice([c for c, _ in CABECAS if c != 'nenhum']))
        self.var_rosto.set(random.choice([c for c, _ in ROSTOS]))
        self.var_pescoco.set(random.choice([c for c, _ in PESCOCOS]))
        self.trocar_acessorio()
        self.pulo = time.time()
        self.falar(random.choice(['visual novo!', 'que tal?', 'tô na moda']), 2)

    def pedir_aniversario(self):
        from tkinter import simpledialog
        atual = self.cfg.get('aniversario', '')
        r = simpledialog.askstring('Claudinho', 'Seu aniversário (DD/MM):', initialvalue=atual, parent=self.raiz)
        if r is None:
            return
        r = r.strip()
        try:
            d, m = (int(x) for x in r.split('/'))
            datetime(2000, m, d)
            self.cfg['aniversario'] = f'{d:02d}/{m:02d}'
            salvar_cfg(self.cfg)
            self.falar('anotado!', 2)
        except (ValueError, TypeError):
            self.falar('não entendi a data (use DD/MM)', 3)

    # conversa: caixinha de texto com microfone, que leva a pergunta para o app do Claude --------
    def abrir_conversa(self):
        self.clique_pendente = None
        if getattr(self, 'caixa', None):
            self.fechar_conversa()
            return
        self.aberto = False
        cx = tk.Toplevel(self.raiz)
        cx.overrideredirect(True)
        cx.attributes('-topmost', True)
        cx.configure(bg=LARANJA)
        dentro = tk.Frame(cx, bg=FUNDO_BALAO, padx=10, pady=8)
        dentro.pack(padx=2, pady=2)
        topo = tk.Frame(dentro, bg=FUNDO_BALAO)
        topo.pack(fill='x')
        tk.Label(topo, text='Fala comigo! Eu levo pro Claude', bg=FUNDO_BALAO, fg=TEXTO,
                 font=(FONTE, 9, 'bold')).pack(side='left')
        tk.Button(topo, text='✕', command=self.fechar_conversa, bg=FUNDO_BALAO, fg=APAGADO, bd=0,
                  activebackground=FUNDO_BALAO, activeforeground=TEXTO, cursor='hand2').pack(side='right')
        linha = tk.Frame(dentro, bg=FUNDO_BALAO)
        linha.pack(fill='x', pady=(6, 2))
        self.var_pergunta = tk.StringVar()
        ent = tk.Entry(linha, textvariable=self.var_pergunta, width=34, font=(FONTE, 10), bg=B_CAMPO, fg=TEXTO,
                       insertbackground=TEXTO, relief='flat')
        ent.pack(side='left', ipady=5, padx=(0, 6))
        tk.Button(linha, text='🎤', command=self.ditado, bg=B_CAMPO, fg=TEXTO, bd=0, width=3,
                  activebackground=B_SOBRE, cursor='hand2').pack(side='left', ipady=3, padx=(0, 4))
        tk.Button(linha, text='Enviar', command=self.enviar_pergunta, bg=LARANJA, fg='white', bd=0,
                  activebackground='#C4654A', activeforeground='white', cursor='hand2',
                  font=(FONTE, 9, 'bold')).pack(side='left', ipady=4, ipadx=6)
        tk.Label(dentro, text='🎤 liga o ditado do Windows (Win + H) · Enter envia · Esc fecha',
                 bg=FUNDO_BALAO, fg=APAGADO, font=(FONTE, 8)).pack(anchor='w')
        ent.bind('<Return>', lambda e: self.enviar_pergunta())
        ent.bind('<Escape>', lambda e: self.fechar_conversa())
        self.caixa, self.caixa_ent = cx, ent
        cx.update_idletasks()
        # em cima do boneco, sem sair do monitor
        w, h = cx.winfo_reqwidth(), cx.winfo_reqheight()
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cxx = self.ox + bx + CW * PW / 2 - getattr(self, '_desloc', 0)
        topo_boneco = self.oy + by + CH * PH - (CH * PH + 40) * self.escala
        m = self.monitor_atual(self.monitores())
        x = int(min(max(cxx - w / 2, m[0] + 8), m[2] - w - 8))
        y = int(max(topo_boneco - h - 10, m[1] + 8))
        cx.geometry(f'+{x}+{y}')
        cx.lift()
        cx.after(50, lambda: (cx.focus_force(), ent.focus_set()))
        self.pulo = time.time()
        self.desenhar()

    def fechar_conversa(self):
        if getattr(self, 'caixa', None):
            try:
                self.caixa.destroy()
            except tk.TclError:
                pass
        self.caixa = None

    def ditado(self):
        """Liga o ditado por voz do Windows (Win + H) na caixinha de texto."""
        if not getattr(self, 'caixa', None):
            return
        self.caixa.focus_force()
        self.caixa_ent.focus_set()
        if sys.platform != 'win32':
            self.falar('o microfone usa o ditado do Windows', 2.5)
            return

        def apertar():
            u = ctypes.windll.user32
            u.keybd_event(0x5B, 0, 0, 0)  # Win
            u.keybd_event(0x48, 0, 0, 0)  # H
            u.keybd_event(0x48, 0, 2, 0)
            u.keybd_event(0x5B, 0, 2, 0)
        self.raiz.after(120, apertar)
        self.falar('pode falar!', 2)

    def enviar_pergunta(self):
        texto = (self.var_pergunta.get() if getattr(self, 'caixa', None) else '').strip()
        if not texto:
            self.falar('escreve ou fala alguma coisa primeiro', 2)
            return
        self.fechar_conversa()
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto)
        self.raiz.update()
        if sys.platform == 'win32':
            try:
                achou = self.focar_janela_claude()
            except Exception:
                achou = False
            if achou:
                def colar():
                    u = ctypes.windll.user32
                    u.keybd_event(0x11, 0, 0, 0)  # Ctrl
                    u.keybd_event(0x56, 0, 0, 0)  # V
                    u.keybd_event(0x56, 0, 2, 0)
                    u.keybd_event(0x11, 0, 2, 0)
                    if ENVIAR_SOZINHO:
                        u.keybd_event(0x0D, 0, 0, 0)  # Enter
                        u.keybd_event(0x0D, 0, 2, 0)
                self.raiz.after(450, colar)
                self.falar('mandei pro Claude!' if ENVIAR_SOZINHO else 'colei no Claude, é só dar Enter', 3)
                return
        self.abrir_app()
        self.falar('copiei sua pergunta, é só colar (Ctrl+V)', 4)

    # fixar, dormir e caminha --------------------------------------------------------------
    def alternar_fixo(self):
        self.fixo = self.var_fixo.get()
        self.cfg['fixo'] = self.fixo
        salvar_cfg(self.cfg)
        if self.fixo:
            self.andando = None
        self.falar('fico aqui!' if self.fixo else 'livre de novo!', 2)

    def adormecer(self):
        self.andando = None
        self.ultimo_evento = time.time() - SONO_FUNDO - 1
        self.falar('boa noite…', 2)

    def ir_dormir(self):
        if not self.ir_pra_cama(dormir=True):
            self.adormecer()

    def cama_k(self):
        return min(2.2, max(0.6, float(self.cfg.get('cama_k', 1.0))))

    def cama_dim(self):
        k = self.cama_k()
        return CAMA_W * k, CAMA_H * k, CAMA_COLCHAO * k

    def alvo_cama(self):
        """(ox, oy) que deixa os pés dele em cima do colchão."""
        pos = self.cfg.get('cama')
        if not pos:
            return None
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        x, y = pos
        cw, _, col = self.cama_dim()
        return x + cw / 2 - (bx + CW * PW / 2), y + col - (by + CH * PH)

    def ir_pra_cama(self, dormir):
        alvo = self.alvo_cama()
        if not alvo:
            if not dormir:
                self.falar('ainda não tenho caminha (botão direito > Caminha)', 3)
            return False
        self.na_cama = False
        x, y = alvo
        dist = ((x - self.ox) ** 2 + (y - self.oy) ** 2) ** 0.5
        if dist < 4:
            self.chegou_na_cama({'dormir': dormir})
            return True
        mons = self.mons_cache()
        longe = dist > 650 or self.monitor_atual(mons) != self.monitor_sob_ponto(mons, x, y)
        self.andando = {'alvo': x, 'alvo_y': y, 'dir': 1 if x >= self.ox else -1, 'cama': True, 'dormir': dormir}
        if longe:
            self.andando['portal'] = True
        self.falar('indo pra caminha…', 2)
        return True

    def monitor_sob_ponto(self, mons, ox, oy):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cx, cy = ox + bx + CW * PW / 2, oy + by + CH * PH / 2
        for m in mons:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m
        return None

    def chegou_na_cama(self, a):
        self.na_cama = True
        self._dormiu_na_cama = False
        self.pulo = time.time()
        if a.get('dormir'):
            self.adormecer()

    def rotina_cama(self, modo):
        agora = time.time()
        ocioso = agora - self.ultimo_evento
        if self.na_cama:
            if self._sono:
                self._dormiu_na_cama = True
            elif agora - self.espreguica > 1.9 and (self._dormiu_na_cama or ocioso < SONO_FUNDO - 45):
                # acordou (ou você voltou a usar o PC antes de ele dormir): sai da cama
                self.na_cama = False
                self._dormiu_na_cama = False
                self.falar('bom dia!', 2)
                if not self.tela_toda:
                    self.comecar_queda()  # desce da cama de volta pra barra, sem teleporte
            return
        # quase na hora de dormir: vai sozinho pra caminha
        passeio_comum = not self.andando or not any(self.andando.get(k) for k in ('cama', 'portal', 'arco', 'depois'))
        if (self.cfg.get('cama') and not self.fixo and passeio_comum and not self.queda and not self.segurando
                and modo == 'ocioso' and ocioso > SONO_FUNDO - 180 and not self.sobre and not self.aberto
                and not self.escondido and time.time() > getattr(self, '_cama_tentou', 0)):
            self._cama_tentou = time.time() + 20  # se algo atrapalhar o caminho, tenta de novo em 20 s
            self.ir_pra_cama(dormir=False)

    def colocar_cama(self):
        if not self.cfg.get('cama'):
            # aparece perto dele; depois é só arrastar
            bx = LARG - CW * PW - 26
            m = self.monitor_atual(self.mons_cache())
            cw, ch, _ = self.cama_dim()
            x = self.ox + bx - cw - 30
            if x < m[0] + 10:
                x = self.ox + bx + CW * PW + 30
            self.cfg['cama'] = [int(x), int(m[3] - ch)]
            salvar_cfg(self.cfg)
        self.mostrar_cama()
        self.falar('arrasta a caminha pra onde quiser!', 3)

    def tirar_cama(self):
        self.cfg.pop('cama', None)
        salvar_cfg(self.cfg)
        if self.janela_cama:
            self.janela_cama.destroy()
            self.janela_cama = None
        if self.na_cama:
            self.na_cama = False
            self.comecar_queda() if not self.tela_toda else None

    def desenhar_cama(self):
        """A caminha (e, para a galinha, um ninho de palha), no tamanho escolhido."""
        cv = self.cv_cama
        cv.delete('all')

        def r(x, y, w, h, cor):
            cv.create_rectangle(x, y, x + w, y + h, fill=cor, outline=cor)
        if self.sprite['nome'] == 'Galinha':
            palha = ((22, 4, 112, '#D9A441'), (26, 2, 116, '#C98F2B'), (30, 1, 118, '#C98F2B'), (34, 2, 116, '#B57A22'),
                     (38, 6, 108, '#9A651B'), (42, 16, 88, '#7C5014'))
            for y, x, w, cor in palha:
                r(x, y, w, 4, cor)
            for x, y in ((10, 27), (30, 31), (52, 28), (70, 33), (92, 29), (18, 36), (60, 39), (84, 36), (40, 41)):
                r(x, y, 10, 2, '#E3B955')
            for x, y in ((6, 19), (20, 18), (44, 19), (70, 18), (96, 19), (108, 20)):
                r(x, y, 2, 5, '#E3B955')  # palhinhas para fora do ninho
            cv.create_oval(10, 12, 21, 25, fill='#FBF7EF', outline='#E3D6BF')  # um ovinho
            cv.create_oval(98, 12, 109, 25, fill='#F1E3C8', outline='#D9C7A5')
        else:
            madeira, escura = '#8B5A2B', '#5E3A1A'
            r(2, 6, 10, CAMA_H - 8, madeira)            # cabeceira
            r(4, 8, 6, 6, '#A9713A')
            r(CAMA_W - 12, 22, 10, CAMA_H - 24, madeira)  # pé da cama
            r(8, CAMA_COLCHAO, CAMA_W - 16, 8, '#F4F1EA')  # colchão
            r(8, CAMA_COLCHAO + 8, CAMA_W - 16, 8, madeira)
            r(8, CAMA_COLCHAO + 8, CAMA_W - 16, 2, escura)
            r(14, CAMA_COLCHAO - 7, 22, 8, '#FFFFFF')      # travesseiro
            r(14, CAMA_COLCHAO - 1, 22, 2, '#DADADA')
            r(6, CAMA_H - 4, 5, 4, escura)
            r(CAMA_W - 11, CAMA_H - 4, 5, 4, escura)
        k = self.cama_k()
        if k != 1:
            cv.scale('all', 0, 0, k, k)

    def tamanho_cama(self, fator):
        """Aumenta ou diminui a partir do tamanho de agora (None volta ao normal). O chão e o centro ficam no lugar."""
        antigo = self.cama_dim()
        k = 1.0 if fator is None else min(2.2, max(0.6, self.cama_k() * fator))
        self.cfg['cama_k'] = round(k, 3)
        if not self.cfg.get('cama'):
            salvar_cfg(self.cfg)
            self.falar('primeiro coloca a caminha (Jeito dele > Caminha)', 3)
            return
        novo = self.cama_dim()
        x, y = self.cfg['cama']
        self.cfg['cama'] = [int(x + (antigo[0] - novo[0]) / 2), int(y + antigo[1] - novo[1])]
        salvar_cfg(self.cfg)
        self.refazer_cama()
        if self.na_cama:  # ele estava em cima: ajusta os pés no colchão novo
            self.ir_pra_cama(dormir=self._sono)

    def refazer_cama(self):
        """Redesenha a cama (tamanho novo, ou ninho de galinha / cama dos outros)."""
        if not self.janela_cama:
            return
        cw, ch, _ = self.cama_dim()
        self.cv_cama.config(width=cw, height=ch)
        self.desenhar_cama()
        x, y = self.cfg['cama']
        self.janela_cama.geometry(f'{int(cw)}x{int(ch)}+{x}+{y}')

    def mostrar_cama(self):
        pos = self.cfg.get('cama')
        if not pos:
            return
        if self.janela_cama:
            self.janela_cama.geometry(f'+{pos[0]}+{pos[1]}')
            return
        j = tk.Toplevel(self.raiz)
        j.overrideredirect(True)
        j.attributes('-topmost', True)
        fundo = CHAVE
        if MAC:
            fundo = 'systemTransparent'
            j.attributes('-transparent', True)
        else:
            try:
                j.attributes('-transparentcolor', CHAVE)
            except tk.TclError:
                pass
        cw, ch, _ = self.cama_dim()
        cv = self.cv_cama = tk.Canvas(j, width=cw, height=ch, bg=fundo, highlightthickness=0, bd=0)
        cv.pack()
        self.desenhar_cama()
        estado = {}

        def pega(ev):
            estado['d'] = (ev.x_root, ev.y_root, *self.cfg['cama'])

        def arrasta(ev):
            if 'd' in estado:
                x0, y0, cx0, cy0 = estado['d']
                nx, ny = cx0 + ev.x_root - x0, cy0 + ev.y_root - y0
                j.geometry(f'+{int(nx)}+{int(ny)}')
                self.cfg['cama'] = [int(nx), int(ny)]

        def solta(ev):
            estado.pop('d', None)
            salvar_cfg(self.cfg)
            self.manter_por_cima()
            if self.na_cama:  # mudou a cama de lugar com ele em cima: ele vai junto
                self.ir_pra_cama(dormir=self._sono)
        menu = tk.Menu(j, tearoff=0)
        estilo_menu(menu)
        menu.add_command(label='Dormir agora', command=self.ir_dormir)
        menu.add_command(label='Aumentar', command=lambda: self.tamanho_cama(1.2))
        menu.add_command(label='Diminuir', command=lambda: self.tamanho_cama(1 / 1.2))
        menu.add_command(label='Tamanho normal', command=lambda: self.tamanho_cama(None))
        menu.add_command(label='Tirar a caminha', command=self.tirar_cama)
        cv.bind('<ButtonPress-1>', pega)
        cv.bind('<B1-Motion>', arrasta)
        cv.bind('<ButtonRelease-1>', solta)
        cv.bind('<Button-3>', lambda e: menu.tk_popup(e.x_root, e.y_root))
        j.geometry(f'+{pos[0]}+{pos[1]}')
        self.janela_cama = j
        self.raiz.after(60, self.manter_por_cima)  # o boneco fica na frente da cama

    # guardador de SQL -----------------------------------------------------------------
    # janelas, área de transferência e fila de trabalho ---------------------------------------
    def estilizar(self, raiz_j):
        """Dá o mesmo visual (do tema escolhido) a todos os widgets de uma janela de ferramenta.
        Pode ser chamado de novo com a janela aberta: é assim que a troca claro/escuro vale na hora."""
        from tkinter import ttk
        est = ttk.Style()
        if 'clam' in est.theme_names():
            est.theme_use('clam')
        est.configure('Treeview', background=J_CAMPO, fieldbackground=J_CAMPO, foreground=J_TEXTO, rowheight=26,
                      borderwidth=0, **({'font': J_FONTE} if J_FONTE else {}))
        est.configure('Treeview.Heading', background=J_BOTAO, foreground=J_TEXTO, relief='flat', padding=(6, 5),
                      **({'font': (J_FONTE[0], 9, 'bold')} if J_FONTE else {}))
        est.map('Treeview', background=[('selected', J_SEL)], foreground=[('selected', J_TEXTO)])
        est.map('Treeview.Heading', background=[('active', J_BOTAO_SOBRE)])
        est.configure('Vertical.TScrollbar', background=J_BOTAO, troughcolor=J_FUNDO, borderwidth=0, arrowsize=12)

        def sobre(b, cor_normal, cor_sobre):
            b.bind('<Enter>', lambda e: b.config(bg=cor_sobre))
            b.bind('<Leave>', lambda e: b.config(bg=cor_normal))

        def passar(w):
            cls = w.winfo_class()
            try:
                if cls in ('Frame', 'Toplevel', 'Tk'):
                    if w is not getattr(raiz_j, '_faixa', None):
                        w.config(bg=J_FUNDO)
                elif cls == 'Label':
                    papel = getattr(w, '_papel', None)
                    if papel is None:
                        fg = str(w.cget('fg')).lower()
                        papel = ('apagado' if fg in ('#777777', '#777') else 'texto' if fg in ('#000000', 'black') or not fg.startswith('#')
                                 else 'cor')
                        w._papel = papel
                        w._cor = fg
                    w.config(bg=J_FUNDO)
                    if papel != 'cor':
                        w.config(fg=J_APAGADO if papel == 'apagado' else J_TEXTO)
                    if J_FONTE:
                        w.config(font=J_FONTE)
                elif cls == 'Button':
                    forte = getattr(w, '_forte', None)
                    if forte is None:
                        forte = w._forte = str(w.cget('bg')).lower() == LARANJA.lower()
                    base = LARANJA if forte else J_BOTAO
                    w.config(bg=base, fg='white' if forte else J_TEXTO, activebackground=J_HOVER if forte else J_BOTAO_SOBRE,
                             activeforeground='white' if forte else J_TEXTO, relief='flat', bd=0, padx=5, pady=5,
                             cursor='hand2', highlightthickness=0)
                    if J_FONTE:
                        w.config(font=J_FONTE)
                    sobre(w, base, J_HOVER if forte else J_BOTAO_SOBRE)
                elif cls in ('Entry', 'Text', 'Listbox'):
                    w.config(bg=J_CAMPO, fg=J_TEXTO, relief='flat', highlightthickness=1, highlightbackground=J_BORDA,
                             highlightcolor=LARANJA, selectbackground=J_SEL, selectforeground=J_TEXTO)
                    if cls == 'Entry':
                        w.config(insertbackground=J_TEXTO)
                        if J_FONTE:
                            w.config(font=J_FONTE)
                    elif cls == 'Text':
                        w.config(insertbackground=J_TEXTO)
                    elif cls == 'Listbox':
                        w.config(activestyle='none', borderwidth=0)
                        if J_FONTE:
                            w.config(font=J_FONTE)
                elif cls in ('Checkbutton', 'Radiobutton'):
                    w.config(bg=J_FUNDO, activebackground=J_FUNDO, selectcolor=J_CAMPO, fg=J_TEXTO,
                             activeforeground=J_TEXTO, highlightthickness=0)
                    if J_FONTE:
                        w.config(font=J_FONTE)
            except tk.TclError:
                pass
            for f in w.winfo_children():
                passar(f)
        if not getattr(raiz_j, '_faixa', None):  # uma faixa laranja fina no topo, a "cara" do Claudinho
            filhos = raiz_j.pack_slaves()
            raiz_j._faixa = tk.Frame(raiz_j, bg=LARANJA, height=4)
            raiz_j._faixa.pack(side='top', fill='x', **({'before': filhos[0]} if filhos else {}))
        passar(raiz_j)
        if self.janela_lista_jira is raiz_j:
            self.arv_jira.tag_configure('zebra', background=J_ZEBRA)
            self.arv_jira.tag_configure('teste', foreground=J_DESTAQUE)
        if sys.platform == 'win32':  # barra de título escura junto com o tema escuro
            try:
                hwnd = ctypes.windll.user32.GetParent(raiz_j.winfo_id()) or raiz_j.winfo_id()
                v = ctypes.c_int(1 if TEMA_J == 'escuro' else 0)
                for attr in (20, 19):
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x37)  # só redesenha a moldura
            except (OSError, AttributeError, tk.TclError):
                pass

    def mudar_tema(self, janelas=None, baloes=None):
        if janelas:
            self.cfg['tema_janelas'] = janelas
        if baloes:
            self.cfg['tema_baloes'] = baloes
        salvar_cfg(self.cfg)
        aplicar_tema(self.cfg.get('tema_janelas', 'claro'), self.cfg.get('tema_baloes', 'escuro'))
        for a in ('janela_sql', 'janela_ps', 'janela_senhas', 'janela_jira', 'janela_lista_jira', 'janela_atalhos'):
            w = getattr(self, a, None)
            if w:
                try:
                    self.estilizar(w)
                except tk.TclError:
                    pass
        if getattr(self, 'caixa', None):  # a caixa de conversa nasce de novo com as cores certas
            self.fechar_conversa()

    def atalho_tema(self):
        """Atalho: alterna tudo (janelas e balões) entre claro e escuro."""
        novo = 'escuro' if TEMA_J == 'claro' else 'claro'
        self.var_tema_j.set(novo)
        self.var_tema_b.set(novo)
        self.mudar_tema(novo, novo)

    def trazer_frente(self, j):
        """Abre a janela por cima de tudo e com o foco, mesmo se outro programa estiver na frente.
        O Windows barra quem não está em primeiro plano, então usamos o truque do Alt + AttachThreadInput."""
        try:
            j.deiconify()
            j.lift()
            j.attributes('-topmost', True)
            j.update_idletasks()
            if sys.platform == 'win32':
                u = ctypes.windll.user32
                hwnd = u.GetParent(j.winfo_id()) or j.winfo_id()
                if u.IsIconic(hwnd):
                    u.ShowWindow(hwnd, 9)
                u.keybd_event(0x12, 0, 0, 0)  # um Alt "solto" libera o SetForegroundWindow
                u.keybd_event(0x12, 0, 2, 0)
                frente = u.GetForegroundWindow()
                meu = ctypes.windll.kernel32.GetCurrentThreadId()
                outro = u.GetWindowThreadProcessId(frente, None) if frente else 0
                if outro and outro != meu:
                    u.AttachThreadInput(outro, meu, True)
                u.BringWindowToTop(hwnd)
                u.SetForegroundWindow(hwnd)
                if outro and outro != meu:
                    u.AttachThreadInput(outro, meu, False)
            j.focus_force()
            # fica por cima só ao abrir; depois volta ao normal para não atrapalhar o resto
            j.after(400, lambda: j.winfo_exists() and j.attributes('-topmost', False))
        except tk.TclError:
            pass

    def apresentar(self, j):
        """Visual + frente. Chamado sempre que uma janela de ferramenta abre ou é reaberta."""
        self.estilizar(j)
        self.trazer_frente(j)

    def canto_nova_janela(self):
        n = sum(1 for a in ('janela_sql', 'janela_ps', 'janela_senhas', 'janela_jira', 'janela_lista_jira', 'janela_trabalhei') if getattr(self, a, None))
        return 140 + 36 * n, 90 + 36 * n

    def abrir_janela(self, attr, classe):
        j = getattr(self, attr)
        if j:
            try:
                self.trazer_frente(j)
                return
            except tk.TclError:
                setattr(self, attr, None)
        classe(self)
        self.apresentar(getattr(self, attr))

    def abrir_sql(self):
        self.abrir_janela('janela_sql', GuardadorSQL)

    def abrir_ps(self):
        self.abrir_janela('janela_ps', GuardadorPS)

    def abrir_senhas(self):
        if sys.platform != 'win32' and not os.environ.get('CLAUDINHO_TESTE'):
            self.falar('senhas criptografadas só no Windows', 3)
            return
        self.abrir_janela('janela_senhas', GuardadorSenhas)

    def copiar_texto(self, texto):
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto)
        self.raiz.update()

    def limpar_depois(self, texto):
        def limpar():
            try:
                if self.raiz.clipboard_get() == texto:
                    self.raiz.clipboard_clear()
            except tk.TclError:
                pass
        self.raiz.after(LIMPAR_SENHA_S * 1000, limpar)

    def colar_no_foco(self):
        """Ctrl+V na janela em foco, esperando você soltar as teclas do atalho."""
        if sys.platform != 'win32':
            return
        u = ctypes.windll.user32

        def tentar(n=0):
            if n < 40 and any(u.GetAsyncKeyState(vk) & 0x8000 for vk in (0x11, 0x12, 0x10, 0x5B, 0x5C)):
                self.raiz.after(40, lambda: tentar(n + 1))
                return
            for vk, flag in ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2)):
                u.keybd_event(vk, 0, flag, 0)
        self.raiz.after(60, tentar)

    def ler_json(self, arq):
        try:
            with open(arq, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, list) else []
        except (OSError, ValueError):
            return []

    def achar_item(self, arq, nome):
        for it in self.ler_json(arq):
            if it.get('nome', '').strip().lower() == nome.strip().lower():
                return it
        raise KeyError(nome)

    def trabalhos_prontos(self):
        """Roda no laço principal o que as threads (PowerShell, Jira) deixaram na fila."""
        while True:
            try:
                self.fila_main.get_nowait()()
            except queue.Empty:
                break
            except Exception:
                pass

    # comandos PowerShell -------------------------------------------------------------------
    def executar_ps(self, nome, cmd, confirmar=True, parent=None, depois=None, colar=False, limpar=False):
        if confirmar:
            from tkinter import messagebox
            if not messagebox.askyesno('Rodar comando', f'Rodar "{nome}"?\n\n{cmd[:600]}', parent=parent or self.raiz):
                return
        self.falar(f'rodando {curto(nome, 24)}…', 30)

        def trabalho():
            ok, txt = rodar_ps(cmd)
            self.fila_main.put(lambda: self.fim_ps(nome, ok, txt, depois, colar, limpar))
        threading.Thread(target=trabalho, daemon=True).start()

    def fim_ps(self, nome, ok, txt, depois, colar, limpar):
        if ok and txt:
            self.copiar_texto(txt)
            if limpar:
                self.limpar_depois(txt)
            self.falar(f'{curto(nome, 24)}: resultado copiado!', 3.5)
            self.tocar('ok')
            if colar:
                self.colar_no_foco()
        elif ok:
            self.falar(f'{curto(nome, 24)}: terminou, sem resultado', 3)
        else:
            self.falar(f'{curto(nome, 24)}: deu erro', 3.5)
            self.tocar('erro')
        if depois:
            depois(ok, txt or '(sem resultado)')

    def copiar_senha(self, it):
        try:
            senha = decifrar(it['seg'])
        except (OSError, KeyError) as e:
            self.falar(str(e), 4)
            return
        self.copiar_texto(senha)
        self.limpar_depois(senha)
        self.falar(f'senha copiada (some em {LIMPAR_SENHA_S} s)', 3)

    # Jira ---------------------------------------------------------------------------------------
    def jira_configurado(self):
        j = self.cfg.get('jira') or {}
        return bool(j.get('site') and j.get('email') and j.get('token'))

    def atualizar_jira(self, manual=False):
        if self.jira['buscando']:
            return
        if not self.jira_configurado():
            if manual:
                self.falar('falta configurar o Jira (site, e-mail e token)', 4)
            return
        self.jira['buscando'] = True
        j = dict(self.cfg['jira'])

        def trabalho():
            itens, erro = jira_buscar(j)
            self.fila_main.put(lambda: self.fim_jira(itens, erro, manual))
        threading.Thread(target=trabalho, daemon=True).start()

    def fim_jira(self, itens, erro, manual):
        self.jira['buscando'] = False
        if erro:
            self.jira['erro'] = erro
            self.raiz.after(50, self.preencher_lista_jira)
            if manual:
                self.falar(f'Jira: {erro}', 4)
            return
        self.jira['erro'] = ''
        vistos = set(self.cfg.get('jira_vistos', []))
        self.raiz.after(50, self.preencher_lista_jira)
        novos = [i for i in itens if i['chave'] not in vistos]
        self.jira['itens'] = itens
        if novos and vistos:  # na primeira busca de todas não avisa: seria tudo "novo"
            extra = f' (+{len(novos) - 1})' if len(novos) > 1 else ''
            self.falar(f"chegou {novos[0]['chave']}!{extra}", 6)
            self.tocar('atencao')
            self.pulo = time.time()
        elif manual:
            self.falar(f'{len(itens)} DEC pra você' if itens else 'nenhum DEC pra você', 3)
        self.cfg['jira_vistos'] = sorted(vistos | {i['chave'] for i in itens})[-300:]
        salvar_cfg(self.cfg)

    def abrir_jira(self):
        """A lista dos DEC (com status e sprint) numa janela. É o que o Ctrl+Alt+J abre."""
        if not self.jira_configurado():
            self.configurar_jira()
            return
        if self.janela_lista_jira:
            try:
                self.trazer_frente(self.janela_lista_jira)
                self.atualizar_jira(manual=False)
                return
            except tk.TclError:
                self.janela_lista_jira = None
        from tkinter import ttk
        j = self.janela_lista_jira = tk.Toplevel(self.raiz)
        j.title('Claudinho · Meus DEC')
        j.geometry('980x420+%d+%d' % self.canto_nova_janela())
        j.minsize(640, 260)
        topo = tk.Frame(j, padx=8, pady=6)
        topo.pack(fill='x')
        self.res_jira = tk.Label(topo, text='', anchor='w')
        self.res_jira.pack(side='left')
        tk.Button(topo, text='Abrir o quadro', command=self.abrir_quadro).pack(side='right')
        tk.Button(topo, text='Atualizar', command=lambda: self.atualizar_jira(manual=True)).pack(side='right', padx=6)
        cols = ('chave', 'resumo', 'status', 'sprint', 'prio')
        arv = self.arv_jira = ttk.Treeview(j, columns=cols, show='headings', selectmode='browse')
        for c, t, w in (('chave', 'Chamado', 80), ('resumo', 'Resumo', 330), ('status', 'Status', 160),
                        ('sprint', 'Sprint', 250), ('prio', 'Prioridade', 90)):
            arv.heading(c, text=t)
            arv.column(c, width=w, anchor='w', stretch=(c == 'resumo'))
        barra = ttk.Scrollbar(j, orient='vertical', command=arv.yview)
        arv.configure(yscrollcommand=barra.set)
        barra.pack(side='right', fill='y')
        arv.pack(fill='both', expand=True, padx=(8, 0), pady=(0, 8))
        arv.bind('<Double-Button-1>', lambda e: self.abrir_dec_selecionado())
        arv.bind('<Return>', lambda e: self.abrir_dec_selecionado())
        j.bind('<Escape>', lambda e: self.fechar_lista_jira())
        j.protocol('WM_DELETE_WINDOW', self.fechar_lista_jira)
        arv.tag_configure('zebra', background=J_ZEBRA)
        arv.tag_configure('teste', foreground=J_DESTAQUE)
        self.preencher_lista_jira()
        self.atualizar_jira()
        self.apresentar(j)

    # no que trabalhei ----------------------------------------------------------------
    def abrir_trabalhei(self):
        if self.janela_trabalhei:
            try:
                self.trazer_frente(self.janela_trabalhei)
                return
            except tk.TclError:
                self.janela_trabalhei = None
        from tkinter import ttk
        j = self.janela_trabalhei = tk.Toplevel(self.raiz)
        j.title('Claudinho · No que trabalhei')
        j.geometry('900x380+%d+%d' % self.canto_nova_janela())
        j.minsize(600, 240)
        self.dia_trab = datetime.now().date()
        topo = tk.Frame(j, padx=8, pady=6)
        topo.pack(fill='x')
        self.tit_trab = tk.Label(topo, text='', anchor='w')
        self.tit_trab.pack(side='left')
        tk.Button(topo, text='Copiar resumo', command=self.copiar_trabalhei).pack(side='right')
        tk.Button(topo, text='Dia seguinte', command=lambda: self.dia_trabalhei(1)).pack(side='right', padx=6)
        tk.Button(topo, text='Dia anterior', command=lambda: self.dia_trabalhei(-1)).pack(side='right')
        cols = ('chat', 'projeto', 'ini', 'fim', 'ativo')
        arv = self.arv_trab = ttk.Treeview(j, columns=cols, show='headings', selectmode='browse')
        for c, t, w in (('chat', 'Conversa', 380), ('projeto', 'Projeto', 160), ('ini', 'Início', 70), ('fim', 'Fim', 70), ('ativo', 'Ativo', 80)):
            arv.heading(c, text=t)
            arv.column(c, width=w, anchor='w', stretch=(c == 'chat'))
        barra = ttk.Scrollbar(j, orient='vertical', command=arv.yview)
        arv.configure(yscrollcommand=barra.set)
        barra.pack(side='right', fill='y')
        arv.pack(fill='both', expand=True, padx=(8, 0), pady=(0, 8))
        arv.tag_configure('zebra', background=J_ZEBRA)
        j.bind('<Escape>', lambda e: self.fechar_trabalhei())
        j.protocol('WM_DELETE_WINDOW', self.fechar_trabalhei)
        self.carregar_trabalhei()
        self.apresentar(j)

    def fechar_trabalhei(self):
        if self.janela_trabalhei:
            self.janela_trabalhei.destroy()
        self.janela_trabalhei = None

    def dia_trabalhei(self, delta):
        self.dia_trab += timedelta(days=delta)
        self.carregar_trabalhei()

    def carregar_trabalhei(self):
        self.itens_trab = resumo_do_dia(self.dia_trab)
        arv = self.arv_trab
        arv.delete(*arv.get_children())
        for i, r in enumerate(self.itens_trab):
            m = int(r['ativo'] // 60)
            arv.insert('', 'end', tags=(('zebra',) if i % 2 else ()),
                       values=(r['chat'], r['projeto'], f"{r['ini']:%H:%M}", f"{r['fim']:%H:%M}", f'{m // 60}h{m % 60:02d}'))
        total = int(sum(r['ativo'] for r in self.itens_trab) // 60)
        self.tit_trab.config(text=f"{self.dia_trab.strftime('%d/%m/%Y')} · {len(self.itens_trab)} conversa(s) · {total // 60}h{total % 60:02d} ativo"
                             if self.itens_trab else f"{self.dia_trab.strftime('%d/%m/%Y')} · nenhuma conversa do Claude Code")

    def copiar_trabalhei(self):
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto_resumo(self.itens_trab, self.dia_trab))
        self.falar('resumo copiado!', 2)

    # atualização pelo GitHub ----------------------------------------------------------
    def procurar_atualizacao(self):
        repo = self.cfg.get('repo') or GITHUB_REPO
        self.falar('procurando atualização…', 2)

        def trabalho():
            self.res_atual = (repo,) + buscar_atualizacao(repo)
        self.res_atual = None
        threading.Thread(target=trabalho, daemon=True).start()
        self.raiz.after(300, self._esperar_atualizacao)

    def _esperar_atualizacao(self):
        if self.res_atual is None:
            self.raiz.after(300, self._esperar_atualizacao)
            return
        repo, tag, erro = self.res_atual
        if erro:
            if 'não encontrado' in erro:
                from tkinter import simpledialog
                novo = simpledialog.askstring('Claudinho', 'Não achei esse repositório. Digite dono/nome (ex.: Felipe-GGomes/Claudinho-Mascote):',
                                              initialvalue=repo, parent=self.raiz)
                if novo and '/' in novo:
                    self.cfg['repo'] = novo.strip()
                    salvar_cfg(self.cfg)
                    self.procurar_atualizacao()
                return
            self.falar(erro, 4)
            return
        if not tag or _versao_tupla(tag) <= _versao_tupla(VERSAO):
            self.falar(f'já estou na última versão ({VERSAO})!', 3.5)
            return
        from tkinter import messagebox
        if messagebox.askyesno('Claudinho', f'Tem versão nova: {tag} (você está na {VERSAO}).\nBaixar e atualizar agora? Ele reinicia sozinho.', parent=self.raiz):
            self.atualizar_agora(repo, tag)

    def atualizar_agora(self, repo, tag):
        cod, erro = baixar_versao(repo, tag)
        if erro:
            self.falar(erro, 4)
            return
        arq = os.path.abspath(__file__)
        try:
            with open(arq, 'rb') as f:
                antigo = f.read()
            with open(arq + '.bak', 'wb') as f:
                f.write(antigo)  # a versão de antes fica guardada ao lado
            with open(arq, 'w', encoding='utf-8', newline='') as f:
                f.write(cod)
        except OSError:
            self.falar('não consegui gravar o arquivo novo', 4)
            return
        self.falar(f'atualizado para {tag}! reiniciando…', 2)
        if not os.environ.get('CLAUDINHO_TESTE'):
            import subprocess
            subprocess.Popen([sys.executable, '-c', 'import time,subprocess,sys;time.sleep(2.5);subprocess.Popen([sys.executable,sys.argv[1]])', arq],
                             creationflags=0x08000000 if sys.platform == 'win32' else 0)
            self.raiz.after(600, self.sair)

    def fechar_lista_jira(self):
        if self.janela_lista_jira:
            self.janela_lista_jira.destroy()
        self.janela_lista_jira = None

    def preencher_lista_jira(self):
        if not self.janela_lista_jira:
            return
        arv = self.arv_jira
        arv.delete(*arv.get_children())
        itens = self.jira['itens'] or []
        for it in itens:
            sp = it.get('sprint') or 'sem sprint'
            arv.insert('', 'end', iid=it['chave'], tags=(('zebra',) if len(arv.get_children()) % 2 else ()) +
                       (('teste',) if 'test' in it['status'].lower() else ()), values=(it['chave'], it['resumo'], it['status'],
                                                           sp + (' (ativa)' if it.get('sprint_estado') == 'active' else ''),
                                                           it.get('prioridade', '')))
        por = {}
        for it in itens:
            por[it['status']] = por.get(it['status'], 0) + 1
        resumo = ' · '.join(f'{k} {v}' for k, v in sorted(por.items(), key=lambda kv: -kv[1]))
        self.res_jira.config(text=(f'{len(itens)} pra você: ' + resumo) if itens else
                             (self.jira['erro'] or ('nenhum em aberto' if self.jira['itens'] is not None else 'buscando…')))

    def abrir_dec_selecionado(self):
        sel = self.arv_jira.selection()
        if sel:
            self.abrir_dec(sel[0])

    def abrir_quadro(self):
        import webbrowser
        j = self.cfg.get('jira') or {}
        site = j.get('site', '').replace('https://', '').strip('/')
        quadros = [i.get('quadro') for i in (self.jira['itens'] or []) if i.get('quadro')]
        proj = j.get('projeto') or 'DEC'
        if site:
            webbrowser.open(f'https://{site}/jira/software/projects/{proj}/boards/{quadros[0]}' if quadros
                            else f'https://{site}/jira/software/projects/{proj}/summary')

    def abrir_dec(self, chave):
        import webbrowser
        site = (self.cfg.get('jira') or {}).get('site', '').replace('https://', '').strip('/')
        if site:
            webbrowser.open(f'https://{site}/browse/{chave}')

    def configurar_jira(self):
        if self.janela_jira:
            try:
                self.trazer_frente(self.janela_jira)
                return
            except tk.TclError:
                self.janela_jira = None
        j = self.janela_jira = tk.Toplevel(self.raiz)
        j.title('Claudinho · Jira')
        j.geometry('+%d+%d' % self.canto_nova_janela())
        j.resizable(False, False)
        atual = self.cfg.get('jira') or {}
        corpo = tk.Frame(j, padx=14, pady=12)
        corpo.pack()
        vars_ = {}
        for rotulo, chave, oculto in (('Site do Jira (ex.: empresa.atlassian.net)', 'site', False),
                                      ('Seu e-mail do Jira', 'email', False),
                                      ('Token de API', 'token', True),
                                      ('Projeto dos chamados', 'projeto', False)):
            tk.Label(corpo, text=rotulo).pack(anchor='w', pady=(6, 0))
            v = tk.StringVar(value='' if chave == 'token' else atual.get(chave, 'DEC' if chave == 'projeto' else ''))
            tk.Entry(corpo, textvariable=v, width=44, show='•' if oculto else '').pack(fill='x')
            vars_[chave] = v
        tk.Label(corpo, justify='left', fg='#777777', wraplength=360,
                 text='O token fica criptografado com o seu usuário do Windows e só é enviado ao site acima. '
                      'Se já salvou o token, deixe o campo vazio para manter.').pack(anchor='w', pady=(8, 0))
        aviso = tk.Label(corpo, text='', fg='#B04A2E', wraplength=360, justify='left')
        aviso.pack(anchor='w', pady=(6, 0))

        def criar_token():
            import webbrowser
            webbrowser.open('https://id.atlassian.com/manage-profile/security/api-tokens')

        def fechar():
            self.janela_jira = None
            j.destroy()

        def salvar():
            site = vars_['site'].get().strip().replace('https://', '').replace('http://', '').strip('/')
            if site and not re.fullmatch(r'[A-Za-z0-9.-]+(:\d+)?', site):
                aviso.config(text='o site tem que ser só o endereço, tipo empresa.atlassian.net')
                return
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{1,9}', vars_['projeto'].get().strip() or 'DEC'):
                aviso.config(text='projeto é a sigla dos chamados, tipo DEC (a parte antes do número, como DEC-23)')
                return
            token = vars_['token'].get().strip()
            novo = {'site': site, 'email': vars_['email'].get().strip(),
                    'projeto': vars_['projeto'].get().strip().upper() or 'DEC', 'token': atual.get('token', '')}
            if token:
                try:
                    novo['token'] = cifrar(token)
                except OSError as e:
                    aviso.config(text=str(e))
                    return
            self.cfg['jira'] = novo
            salvar_cfg(self.cfg)
            if not self.jira_configurado():
                faltam = [n for n, k in (('site', 'site'), ('e-mail', 'email'), ('token', 'token')) if not novo.get(k)]
                aviso.config(text='salvo! falta só: ' + ', '.join(faltam), fg='#2E7D32')
                return
            aviso.config(text='testando…', fg='#777777')

            def trabalho():
                itens, erro = jira_buscar(novo)

                def mostrar():
                    if self.janela_jira is j and j.winfo_exists():
                        aviso.config(text=f'erro: {erro}' if erro else f'funcionou! {len(itens)} em aberto pra você',
                                     fg='#B04A2E' if erro else '#2E7D32')
                    if not erro:
                        self.jira['erro'] = ''
                        self.jira['buscando'] = False
                        self.fim_jira(itens, '', False)
                self.fila_main.put(mostrar)
            threading.Thread(target=trabalho, daemon=True).start()
        linha = tk.Frame(corpo)
        linha.pack(fill='x', pady=(10, 0))
        tk.Button(linha, text='Criar token no Atlassian', command=criar_token).pack(side='left')
        tk.Button(linha, text='Fechar', command=fechar, width=8).pack(side='right')
        tk.Button(linha, text='Testar e salvar', command=salvar, bg=LARANJA, fg='white').pack(side='right', padx=6)
        self.apresentar(j)
        j.protocol('WM_DELETE_WINDOW', fechar)

    def linhas_jira(self, completo=False):
        j = self.jira
        if not self.jira_configurado():
            return [('Jira DEC', APAGADO, True), ('falta configurar (botão direito > Ferramentas > Jira)', APAGADO, False)] \
                if completo else []
        if j['itens'] is None:
            txt = j['erro'] or 'buscando…'
            return [('Jira DEC', APAGADO, True), (txt, APAGADO, False)] if completo else (
                [(f'Jira: {txt}', APAGADO, False)] if j['erro'] else [])
        itens = j['itens']
        if not completo:
            return [(f'Jira: {len(itens)} DEC pra você', LARANJA, False)] if itens else []
        ativas = [i.get('sprint') for i in itens if i.get('sprint_estado') == 'active']
        sprint = max(set(ativas), key=ativas.count) if ativas else ''
        out = [(f'Jira · DEC pra você ({len(itens)})' + (f' · {curto(sprint, 24)}' if sprint else ''), APAGADO, True)]
        for it in itens[:6]:
            extra = '' if it.get('sprint') == sprint else f" · {curto(it.get('sprint') or 'sem sprint', 18)}"
            out.append((f"{it['chave']} · {it['status']} · {curto(it['resumo'], 30)}{extra}", TEXTO, False))
        if len(itens) > 6:
            out.append((f'… e mais {len(itens) - 6}', APAGADO, False))
        if not itens:
            out.append(('nenhum em aberto', TEXTO, False))
        if j['erro']:
            out.append((f"última busca falhou: {j['erro']}", APAGADO, False))
        return out

    # atalhos .hk -----------------------------------------------------------------------------------
    def mtime_hk(self):
        out = []
        for a in arquivos_hk():
            try:
                out.append((a, os.path.getmtime(a)))
            except OSError:
                pass
        return out

    def carregar_atalhos(self, avisar=False):
        itens, erros = [], []
        for i, texto in self.atalhos_fixos().items():  # as funcionalidades do próprio Claudinho
            p = parse_atalho(texto) if texto else None
            if p:
                itens.append({'atalho': texto, 'mods': p[0], 'vk': p[1], 'acao': 'interno', 'valor': i})
        for arq in arquivos_hk():
            try:
                with open(arq, encoding='utf-8-sig') as f:
                    texto = f.read()
            except OSError:
                continue
            i, e = ler_hk(texto)
            itens += i
            erros += [(os.path.basename(arq), n, m) for n, m in e]
        self.hk_itens, self.hk_erros, self.hk_mtime = itens, erros, self.mtime_hk()
        self.atalhos.iniciar(itens)
        if avisar:
            self.falar(f'{len(itens)} atalhos ligados' + (f' ({len(erros)} com erro)' if erros else ''), 3)

    def editar_atalhos(self):
        import subprocess
        arqs = arquivos_hk()
        if not arqs:
            arq = os.path.join(DIR, 'claudinho.hk')
            try:
                with open(arq, 'w', encoding='utf-8') as f:
                    f.write(HK_EXEMPLO)
            except OSError:
                self.falar('não consegui criar o arquivo .hk', 3)
                return
        else:
            arq = arqs[0]
        try:
            if sys.platform == 'win32':
                subprocess.Popen(['notepad.exe', arq])
            elif MAC:
                subprocess.Popen(['open', '-t', arq])
            else:
                subprocess.Popen(['xdg-open', arq], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.falar('não consegui abrir o editor', 3)

    def ver_atalhos(self):
        from tkinter import messagebox
        linhas = []
        for n, it in enumerate(self.hk_itens, 1):
            ok = self.atalhos.status.get(n)
            marca = '✓' if ok else '✗ (outro programa já usa)' if ok is False else '·'
            linhas.append(f"{marca} {it['atalho']}  →  {it['acao']}: {curto(it['valor'], 40)}")
        for arq, n, msg in self.hk_erros:
            linhas.append(f'! {arq}, linha {n}: {msg}')
        messagebox.showinfo('Atalhos (.hk)', '\n'.join(linhas) if linhas else 'Nenhum atalho ainda. Use "Editar atalhos".',
                            parent=self.raiz)

    def abrir_algo(self, destino):
        import subprocess
        import webbrowser
        try:
            if destino.lower().startswith(('http://', 'https://')):
                webbrowser.open(destino)
            elif sys.platform == 'win32':
                os.startfile(destino)
            elif MAC:
                subprocess.Popen(['open', destino])
            else:
                subprocess.Popen(['xdg-open', destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.falar('não consegui abrir isso', 3)

    def rodar_atalho(self, it):
        acao, valor = it['acao'], it['valor']
        if acao == 'interno':
            for i, _, metodo, _ in ACOES_FIXAS:
                if i == valor:
                    getattr(self, metodo)()
            return
        colar = acao.startswith('colar')
        base = 'texto' if acao in ('colar', 'copiar') else acao.replace('colar-', '')
        if base == 'abrir':
            self.abrir_algo(valor)
            return
        if base == 'ps':
            self.executar_ps(it['atalho'], valor, False, colar=colar)
            return
        senha = False
        try:
            if base == 'texto':
                texto = valor.replace('\\n', '\n')
            elif base == 'sql':
                texto = self.achar_item(SQLS, valor)['sql']
            else:
                texto, senha = decifrar(self.achar_item(SENHAS, valor)['seg']), True
        except KeyError:
            self.falar(f'não achei "{curto(valor, 24)}"', 3)
            return
        except OSError as e:
            self.falar(str(e), 4)
            return
        self.copiar_texto(texto)
        if senha:
            self.limpar_depois(texto)
        if colar:
            self.colar_no_foco()
        self.falar('colado!' if colar else 'copiado!', 1.5)

    def atalhos_fixos(self):
        """id -> texto do atalho (o que você configurou; sem configurar, o de fábrica)."""
        guardados = self.cfg.get('atalhos_fixos') or {}
        return {i: guardados.get(i, padrao) for i, _, _, padrao in ACOES_FIXAS}

    def atalho_tela_toda(self):
        self.var_tela_toda.set(not self.var_tela_toda.get())
        self.alternar_tela_toda()

    def atalho_fixar(self):
        self.var_fixo.set(not self.var_fixo.get())
        self.alternar_fixo()

    def atalho_cesta(self):
        self.var_cesta.set(not self.var_cesta.get())
        self.alternar_cesta()

    def atalho_pomodoro(self):
        self.iniciar_timer('foco', 25)

    def configurar_atalhos(self):
        if getattr(self, 'janela_atalhos', None):
            try:
                self.trazer_frente(self.janela_atalhos)
                return
            except tk.TclError:
                self.janela_atalhos = None
        j = self.janela_atalhos = tk.Toplevel(self.raiz)
        j.title('Claudinho · Atalhos das funcionalidades')
        j.geometry('+%d+%d' % self.canto_nova_janela())
        j.resizable(False, False)
        corpo = tk.Frame(j, padx=14, pady=10)
        corpo.pack()
        tk.Label(corpo, justify='left', fg='#777777', wraplength=470,
                 text='Clique no campo e aperte a combinação que você quer (precisa de Ctrl, Alt ou Win). '
                      'Backspace limpa. Os atalhos valem em qualquer programa. No teclado ABNT2, Ctrl+Alt+letra é o AltGr e pode roubar '
                      'um caractere (€, ¢…); se algo parar de digitar, use Ctrl+Shift+Alt ou a tecla Win.').grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 8))
        atuais = self.atalhos_fixos()
        vars_ = {}
        alt_bit = 0x20000 if sys.platform == 'win32' else 0x8

        def capturar(ev, var):
            nome = ev.keysym
            if nome in ('Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R', 'Super_L', 'Super_R', 'Meta_L',
                        'Meta_R', 'ISO_Level3_Shift', 'Caps_Lock', 'Num_Lock'):
                return 'break'
            if nome == 'BackSpace' and not ev.state & (0x4 | alt_bit):
                var.set('')
                return 'break'
            partes = []
            if ev.state & 0x4:
                partes.append('ctrl')
            if ev.state & alt_bit:
                partes.append('alt')
            if ev.state & 0x1:
                partes.append('shift')
            tecla = TECLAS_TK.get(nome.lower(), nome.lower())
            if partes and parse_atalho('+'.join(partes + [tecla])):
                var.set('+'.join(partes + [tecla]))
            return 'break'
        for n, (i, nome, _, _) in enumerate(ACOES_FIXAS, 1):
            tk.Label(corpo, text=nome, anchor='w').grid(row=n, column=0, sticky='w', pady=2)
            v = tk.StringVar(value=atuais[i])
            e = tk.Entry(corpo, textvariable=v, width=20, justify='center')
            e.grid(row=n, column=1, padx=8)
            e.bind('<KeyPress>', lambda ev, v=v: capturar(ev, v))
            tk.Button(corpo, text='limpar', command=lambda v=v: v.set(''), width=6).grid(row=n, column=2)
            vars_[i] = v
        aviso = tk.Label(corpo, text='', fg='#B04A2E', wraplength=470, justify='left')
        aviso.grid(row=len(ACOES_FIXAS) + 1, column=0, columnspan=3, sticky='w', pady=(8, 0))

        def salvar():
            novo, usados = {}, {}
            for i, v in vars_.items():
                t = v.get().strip().lower()
                if t:
                    p = parse_atalho(t)
                    if not p:
                        aviso.config(text=f'não entendi "{t}"')
                        return
                    if p in usados:
                        aviso.config(text=f'"{t}" está em duas funcionalidades')
                        return
                    usados[p] = i
                novo[i] = t
            self.cfg['atalhos_fixos'] = novo
            salvar_cfg(self.cfg)
            self.carregar_atalhos()
            ocupados = [it['atalho'] for n, it in enumerate(self.hk_itens, 1) if self.atalhos.status.get(n) is False]
            if ocupados:
                aviso.config(text='salvo, mas já em uso por outro programa: ' + ', '.join(ocupados), fg='#B04A2E')
            else:
                aviso.config(text='salvo!', fg='#2E7D32')

        def fechar():
            self.janela_atalhos = None
            j.destroy()
        linha = tk.Frame(corpo)
        linha.grid(row=len(ACOES_FIXAS) + 2, column=0, columnspan=3, sticky='e', pady=(10, 0))
        tk.Button(linha, text='Salvar', command=salvar, bg=LARANJA, fg='white', width=9).pack(side='left', padx=6)
        tk.Button(linha, text='Fechar', command=fechar, width=9).pack(side='left')
        j.protocol('WM_DELETE_WINDOW', fechar)
        self.apresentar(j)

    def atalhos_prontos(self):
        while True:
            try:
                n = self.fila_hk.get_nowait()
            except queue.Empty:
                break
            if 1 <= n <= len(self.hk_itens):
                self.rodar_atalho(self.hk_itens[n - 1])

    # cesta de basquete ----------------------------------------------------------------------
    def alternar_cesta(self):
        ligar = bool(self.var_cesta.get())
        self.cfg['cesta'] = ligar
        salvar_cfg(self.cfg)
        if ligar:
            self.mostrar_cesta()
            self.falar('cesta ligada! me joga nela!', 3)
        else:
            self.tirar_cesta()

    def cesta_k(self):
        return min(2.2, max(0.5, float(self.cfg.get('cesta_k', 1.0))))

    def cesta_esq(self):
        return self.cfg.get('cesta_lado') == 'esquerda'

    def girar_cesta(self):
        self.cfg['cesta_lado'] = 'direita' if self.cesta_esq() else 'esquerda'
        salvar_cfg(self.cfg)
        if self.janela_cesta:
            self.desenhar_cesta()
        else:
            self.falar('liga a cesta primeiro (Diversão)', 2.5)

    def tamanho_cesta(self, fator):
        """Aumenta ou diminui a partir do tamanho de agora (None volta ao normal); o pé do poste fica no lugar."""
        k0 = self.cesta_k()
        k = 1.0 if fator is None else min(2.2, max(0.5, k0 * fator))
        self.cfg['cesta_k'] = round(k, 3)
        if self.janela_cesta:
            x, y = self.cfg.get('cesta_pos', [0, 0])
            self.cfg['cesta_pos'] = [int(x + CESTA_W * (k0 - k) / 2), int(y + CESTA_H * (k0 - k))]
            self.cv_cesta.config(width=CESTA_W * k, height=CESTA_H * k)
            self.janela_cesta.geometry(f"{int(CESTA_W * k)}x{int(CESTA_H * k)}+{self.cfg['cesta_pos'][0]}+{self.cfg['cesta_pos'][1]}")
            self.desenhar_cesta()
        salvar_cfg(self.cfg)

    def pos_cesta(self):
        pos = self.cfg.get('cesta_pos')
        m = self.monitor_atual(self.monitores())
        k = self.cesta_k()
        if not pos:
            pos = [m[2] - CESTA_W * k - 6, m[3] - 300 - ARO_Y * k]
        return [int(pos[0]), int(pos[1])]

    def mostrar_cesta(self):
        if self.janela_cesta:
            return
        pos = self.pos_cesta()
        self.cfg['cesta_pos'] = pos
        j = self.janela_cesta = tk.Toplevel(self.raiz)
        j.overrideredirect(True)
        j.attributes('-topmost', True)
        fundo = CHAVE
        if MAC:
            fundo = 'systemTransparent'
            j.attributes('-transparent', True)
        else:
            try:
                j.attributes('-transparentcolor', CHAVE)
            except tk.TclError:
                pass
        self.cv_cesta = tk.Canvas(j, width=CESTA_W * self.cesta_k(), height=CESTA_H * self.cesta_k(), bg=fundo, highlightthickness=0, bd=0)
        self.cv_cesta.pack()
        estado = {}

        def pega(ev):
            estado['d'] = (ev.x_root, ev.y_root, *self.cfg['cesta_pos'])

        def arrasta(ev):
            if 'd' in estado:
                x0, y0, cx0, cy0 = estado['d']
                nx, ny = cx0 + ev.x_root - x0, cy0 + ev.y_root - y0
                j.geometry(f'+{int(nx)}+{int(ny)}')
                self.cfg['cesta_pos'] = [int(nx), int(ny)]

        def solta(ev):
            if estado.pop('d', None):
                salvar_cfg(self.cfg)
        menu = tk.Menu(j, tearoff=0)
        estilo_menu(menu)
        menu.add_command(label='Girar a cesta', command=self.girar_cesta)
        menu.add_command(label='Aumentar', command=lambda: self.tamanho_cesta(1.2))
        menu.add_command(label='Diminuir', command=lambda: self.tamanho_cesta(1 / 1.2))
        menu.add_command(label='Tamanho normal', command=lambda: self.tamanho_cesta(None))
        menu.add_command(label='Zerar o placar', command=self.zerar_placar)
        menu.add_command(label='Tirar a cesta', command=self.tirar_cesta_pelo_menu)
        cv = self.cv_cesta
        cv.bind('<ButtonPress-1>', pega)
        cv.bind('<B1-Motion>', arrasta)
        cv.bind('<ButtonRelease-1>', solta)
        cv.bind('<Button-3>', lambda e: menu.tk_popup(e.x_root, e.y_root))
        j.geometry(f'+{pos[0]}+{pos[1]}')
        self.desenhar_cesta()
        self.raiz.after(60, self.manter_por_cima)

    def tirar_cesta(self):
        if self.janela_cesta:
            try:
                self.janela_cesta.destroy()
            except tk.TclError:
                pass
        self.janela_cesta = None

    def tirar_cesta_pelo_menu(self):
        self.var_cesta.set(False)
        self.cfg['cesta'] = False
        salvar_cfg(self.cfg)
        self.tirar_cesta()

    def zerar_placar(self):
        self.placar = 0
        self.desenhar_cesta()

    def desenhar_cesta(self, balanco=0):
        cv = self.cv_cesta
        cv.delete('all')
        esp = self.cesta_esq()  # virada: tudo espelhado (poste na esquerda, aro apontando pra direita)
        k = self.cesta_k()

        def X(x, w=0):
            return CESTA_W - x - w if esp else x

        def r(x, y, w, h, cor):
            cv.create_rectangle(X(x, w), y, X(x, w) + w, y + h, fill=cor, outline='')
        # placar
        r(2, 2, 90, 34, '#1F1F1F')
        r(2, 2, 90, 2, LARANJA)
        cv.create_text(X(47), 14, text=f'CESTAS  {self.placar}', fill='#FFFFFF', font=(FONTE, max(6, round(9 * k)), 'bold'))
        cv.create_text(X(47), 27, text=f"recorde {self.cfg.get('cesta_recorde', 0)}", fill=APAGADO, font=(FONTE, max(5, round(7 * k))))
        # poste, tabela e aro
        r(TABELA_X + 4, ARO_Y + 14, 4, CESTA_H - ARO_Y - 14, '#555555')
        r(TABELA_X, 38, 12, ARO_Y + 12 - 38, '#F2F2F2')
        r(TABELA_X, 38, 2, ARO_Y + 12 - 38, '#BDBDBD')
        r(TABELA_X + 3, 50, 7, 14, '#E5534B')
        r(TABELA_X + 5, 52, 3, 10, '#F2F2F2')
        r(ARO_X0 - 3, ARO_Y - 2, TABELA_X - ARO_X0 + 3, 4, '#E8590C')
        r(ARO_X0 - 3, ARO_Y - 3, 3, 7, '#C2410C')
        # rede (balança um pouco quando alguém faz a cesta)
        base_y = ARO_Y + 40
        larg = ARO_X1 - ARO_X0

        def ponta(i, k_):  # nível i (0 = aro, 4 = fundo), fio k_ (0..4)
            t = i / 4
            esq = ARO_X0 + larg * 0.12 * t + balanco * t
            dir_ = ARO_X1 - larg * 0.12 * t + balanco * t
            return X(esq + (dir_ - esq) * k_ / 4), ARO_Y + 2 + (base_y - ARO_Y - 2) * t
        for i in range(1, 5):
            (xa, ya), (xb, yb) = ponta(i, 0), ponta(i, 4)
            cv.create_line(xa, ya, xb, yb, fill='#E8E8E8')
        for i in range(4):
            for k_ in range(5):
                (xa, ya), (xb, yb) = ponta(i, k_), ponta(i + 1, k_)
                cv.create_line(xa, ya, xb, yb, fill='#E8E8E8')
        if k != 1:
            cv.scale('all', 0, 0, k, k)

    def centro_boneco(self):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        return (self.ox + bx + CW * PW / 2 - getattr(self, '_desloc', 0),
                self.oy + by + CH * PH - CH * PH * self.escala / 2)

    def checar_cesta(self, x0, y0, x1, y1, q):
        """O centro do boneco passou de cima pra baixo pelo aro = cesta! A tabela rebate de lado."""
        if not self.janela_cesta or self.escondido:
            return
        jx, jy = self.cfg.get('cesta_pos', [0, 0])
        k = self.cesta_k()
        ay = jy + ARO_Y * k
        if self.cesta_esq():  # virada: a tabela fica na esquerda, o aro à direita dela
            lado = jx + (CESTA_W - TABELA_X) * k
            a0, a1 = jx + (CESTA_W - ARO_X1) * k, jx + (CESTA_W - ARO_X0) * k
            if q['vx'] < 0 and x1 <= lado < x0 and jy + 38 * k <= y1 <= ay + 12 * k:
                self.ox += (lado - x1) + 2
                q['vx'] = -q['vx'] * 0.5
                return
        else:
            lado = jx + TABELA_X * k
            a0, a1 = jx + ARO_X0 * k, jx + ARO_X1 * k
            if q['vx'] > 0 and x0 < lado <= x1 and jy + 38 * k <= y1 <= ay + 12 * k:
                self.ox -= (x1 - lado) + 2
                q['vx'] = -q['vx'] * 0.5
                return
        if y1 > y0 and y0 < ay <= y1 and time.time() > self.cesta_cool:
            xc = x0 + (ay - y0) / (y1 - y0) * (x1 - x0)
            if a0 <= xc <= a1:
                self.marcar_cesta()

    def marcar_cesta(self):
        import random
        self.cesta_cool = time.time() + 1.0
        self.placar += 1
        if self.placar > self.cfg.get('cesta_recorde', 0):
            self.cfg['cesta_recorde'] = self.placar
            salvar_cfg(self.cfg)
        self.falar(random.choice(['cesta!', 'swish!', 'é ponto!', 'que arremesso!']), 2)
        self.confete = time.time()
        self.tocar('cesta')
        for i, b in enumerate((0, 7, -6, 4, -2, 0)):
            self.raiz.after(70 * i, lambda b=b: self.janela_cesta and self.desenhar_cesta(b))

    def linhas_basquete(self, completo=False):
        if not self.janela_cesta or not (self.placar or completo):
            return []
        if not completo:
            return [(f'Basquete: {self.placar} {"cesta" if self.placar == 1 else "cestas"}', APAGADO, False)]
        return [('Basquete', APAGADO, True),
                (f"{self.placar} agora · recorde {self.cfg.get('cesta_recorde', 0)}", TEXTO, False)]

    # som ----------------------------------------------------------------------------------------
    def arquivo_som(self, tipo):
        nome = tipo if tipo in ('suavez', 'atencao', 'erro', 'cesta') else 'ok'
        try:
            if not getattr(self, '_sons_prontos', False):
                gerar_sons()
                self._sons_prontos = True
        except Exception:
            return None
        arq = os.path.join(SONS, nome + '.wav')
        return arq if os.path.exists(arq) else None

    def alternar_tela_toda(self):
        self.tela_toda = self.var_tela_toda.get()
        self.cfg['tela_toda'] = self.tela_toda
        salvar_cfg(self.cfg)
        self.andando = None
        self.prox_passeio = time.time() + 1
        self.falar('agora vou pra todo lado!' if self.tela_toda else 'de volta pra barra', 2)
        if not self.tela_toda:
            self.comecar_queda()

    def abrir_app(self):
        """Traz o app do Claude para a frente; se não estiver aberto, abre; sem app, abre o site."""
        import webbrowser
        if sys.platform == 'win32':
            try:
                if self.focar_janela_claude():
                    return
            except Exception:
                pass
            locais = [os.path.join(os.environ.get('LOCALAPPDATA', ''), 'AnthropicClaude', 'claude.exe'),
                      os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Claude', 'Claude.exe')]
            for exe in locais:
                if os.path.isfile(exe):
                    os.startfile(exe)
                    self.falar('abrindo o Claude…', 2)
                    return
            try:
                os.startfile('claude://')  # o app registra esse endereço quando está instalado
                self.falar('abrindo o Claude…', 2)
                return
            except OSError:
                pass
        elif sys.platform == 'darwin':
            import subprocess
            if subprocess.run(['open', '-a', 'Claude'], capture_output=True).returncode == 0:
                return
        webbrowser.open('https://claude.ai')
        self.falar('abri no navegador', 2)

    def focar_janela_claude(self):
        """Acha a janela visível do app desktop do Claude e traz para a frente."""
        import ctypes.wintypes as wt
        k, u, PE, _ = self.desktop._api()
        pids = set(self.desktop.processos(k, PE, wt))
        if not pids:
            return False
        achadas = []
        PROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def cada(hwnd, _):
            pid = wt.DWORD(0)
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd) > 0:
                achadas.append(hwnd)
            return True
        u.EnumWindows(PROC(cada), 0)
        if not achadas:
            # minimizado na bandeja: a janela existe mas está escondida; pega a primeira com título
            def cada2(hwnd, _):
                pid = wt.DWORD(0)
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids and u.GetWindowTextLengthW(hwnd) > 0:
                    achadas.append(hwnd)
                return True
            u.EnumWindows(PROC(cada2), 0)
        if not achadas:
            return False
        h = achadas[0]
        u.ShowWindow(h, 9)  # SW_RESTORE
        u.SetForegroundWindow(h)
        return True

    def desenhar_portal(self, bx, by):
        """Passagem pelo portal: abre na frente dele, ele encolhe para dentro; do outro lado o
        portal abre atrás e ele sai crescendo. Usa o tempo desde o começo da passagem."""
        import math
        pt = getattr(self, 'portal', None)
        if not pt:
            return
        t = time.time() - pt['ini']
        if t >= PORTAL_DUR:
            self.portal = None
            return
        c = self.tela
        meio = PORTAL_DUR / 2
        W, H = CW * PW, CH * PH
        cx, pe = bx + W / 2, by + H
        entrando = t < meio
        lado = pt['dir'] if entrando else -pt['dir']
        px, py = cx + lado * (W / 2 + 5), pe - H / 2 - 4
        # tamanho do portal (0 a 1): abre, fica, fecha, dos dois lados
        u = t if entrando else t - meio
        abre, fecha = 0.25, meio - 0.3
        p = u / abre if u < abre else 1.0 if u < fecha else max(0.0, (meio - u) / 0.3)
        # o boneco: inteiro, depois some para dentro (ou surge de dentro do outro lado)
        if entrando:
            k = 1.0 if u < abre else max(0.0, 1 - (u - abre) / (fecha - abre))
        else:
            k = 0.0 if u < abre * 0.6 else min(1.0, (u - abre * 0.6) / (fecha - abre * 0.6))
        if k < 1:
            c.scale('all', px, py, k, k) if k > 0 else c.delete('all')
        if p <= 0:
            return
        rx, ry = 13 * p, 34 * p
        cores = ('#E9DDFF', '#B388FF', '#7B3FE4', '#3A1C71')
        for i, cor in enumerate(cores):
            f = 1 - i * 0.22
            c.create_oval(px - rx * f, py - ry * f, px + rx * f, py + ry * f, fill=cor, outline='')
        # faíscas girando em volta do portal
        for i in range(6):
            a = t * 6 + i * math.pi / 3
            sx, sy = px + math.cos(a) * (rx + 4), py + math.sin(a) * (ry + 3)
            c.create_rectangle(sx - 1.5, sy - 1.5, sx + 1.5, sy + 1.5, fill='#FFFFFF' if i % 2 else '#D1B3FF',
                               outline='')

    def mudar_tamanho(self, f):
        f = round(min(1.6, max(0.5, f)), 2)
        if f == self.escala:
            return
        self.escala = f
        self.var_tamanho.set(f)
        self.cfg['tamanho'] = f
        salvar_cfg(self.cfg)
        self.falar(f'{round(f * 100)}%', 1.2)
        self.desenhar()

    def dar_biscoito(self):
        import random
        self.biscoito = time.time()
        self.ultimo_evento = max(self.ultimo_evento, time.time() - SONO_FUNDO + 60)
        self.raiz.after(900, lambda: self.falar(random.choice(['nham nham!', 'hmm, biscoito!', 'obrigado!']), 2.5))
        self.cfg['biscoitos'] = self.cfg.get('biscoitos', 0) + 1
        salvar_cfg(self.cfg)

    # lembrete e pomodoro --------------------------------------------------------
    def iniciar_timer(self, tipo, minutos):
        self.timer = {'fim': time.time() + minutos * 60, 'tipo': tipo, 'min': minutos}
        self.alerta_ate = 0
        self.falar({'lembrete': f'beleza, te chamo em {minutos} min', 'foco': 'foco! 25 min valendo',
                    'pausa': 'pausa de 5 min'}[tipo], 2.5)

    def cancelar_timer(self):
        if self.timer:
            self.falar('cancelado', 1.5)
        self.timer = None
        self.alerta_ate = 0

    def pomodoros_hoje(self):
        p = self.cfg.get('pomodoros') or {}
        return p.get(time.strftime('%Y-%m-%d'), 0)

    def checar_timer(self):
        tm = self.timer
        if not tm or time.time() < tm['fim']:
            return
        agora = time.time()
        self.ultimo_evento = max(self.ultimo_evento, agora - SONO_FUNDO + 120)  # acorda para avisar
        if tm['tipo'] == 'lembrete':
            self.timer = None
            self.alerta_ate = agora + 15
            self.falar(f"ei! deu {tm['min']} min!", 15)
        elif tm['tipo'] == 'foco':
            hoje = time.strftime('%Y-%m-%d')
            p = self.cfg.get('pomodoros') or {}
            p = {hoje: p.get(hoje, 0) + 1}
            self.cfg['pomodoros'] = p
            salvar_cfg(self.cfg)
            self.alerta_ate = agora + 8
            self.falar(f'pomodoro {p[hoje]} feito! pausa de 5 min', 8)
            self.timer = {'fim': agora + 5 * 60, 'tipo': 'pausa', 'min': 5}
            if p[hoje] % 4 == 0:
                self.festejar(f'{p[hoje]} pomodoros hoje!')
        else:
            self.alerta_ate = agora + 8
            self.falar('acabou a pausa, bora mais um?', 8)
            self.timer = {'fim': agora + 25 * 60, 'tipo': 'foco', 'min': 25}
        self.tocar('atencao')

    def linhas_timer(self):
        tm = self.timer
        n = self.pomodoros_hoje()
        if not tm:
            return [(f'Pomodoro: {n} hoje', APAGADO, False)] if n else []
        falta = max(0, tm['fim'] - time.time())
        relogio = f'{int(falta // 60)}:{int(falta % 60):02d}'
        nome = {'lembrete': 'Lembrete', 'foco': 'Pomodoro · foco', 'pausa': 'Pomodoro · pausa'}[tm['tipo']]
        extra = f' · {n} hoje' if tm['tipo'] != 'lembrete' else ''
        return [(f'{nome}: faltam {relogio}{extra}', VERDE if tm['tipo'] == 'pausa' else LARANJA, False)]

    # animações de rotina ----------------------------------------------------------
    def animando(self):
        t = time.time()
        return (t < self.cafe_ate or t - self.espreguica < 1.8 or t - self.tropeco < 1.4 or t - self.confete < 3.2
                or t < self.carinho_ate or t - self.biscoito < 3.6 or t < self.alerta_ate
                or 0 < SONO_FUNDO - (t - self.ultimo_evento) < 7)

    def festejar(self, texto):
        self.confete = time.time()
        self.pulo = time.time()
        self.falar(texto, 4)
        self.tocar('suavez')

    def rotinas(self, modo):
        """Café de vez em quando e festa nos marcos do dia."""
        import random
        agora = time.time()
        if (modo == 'ocioso' and not self._sono and not self.andando and not self.sobre and not self.aberto
                and agora >= self.prox_cafe and agora > self.cafe_ate):
            self.cafe_ate = agora + 10
            self.prox_cafe = agora + random.uniform(4 * 60, 9 * 60)
            if random.random() < 0.5 and agora >= self.fala_ate:
                self.falar(random.choice(['pausa pro café', 'um cafezinho…', 'hmm, café']), 2.5)
        self.rotina_cama(modo)
        if int(agora) % 2 == 0:
            hoje = time.strftime('%Y-%m-%d')
            n = self.desktop.dia.get('respostas', 0) if self.desktop.ligado else 0
            for marco in MARCOS_RESPOSTAS:
                chave = (hoje, 'desk', marco)
                if n >= marco and chave not in self.festejados:
                    self.festejados.add(chave)
                    if n < marco + 3:  # só festeja na hora (não ao abrir o app com o número já passado)
                        self.festejar(f'{marco} respostas hoje!')
                    break

    def seguir_mouse(self, agora):
        """O mouse desceu até a barra do monitor dele: vai andando na direção do cursor."""
        import random
        self.prox_seguir = agora + 0.7
        try:
            px, py = self.raiz.winfo_pointerxy()
        except tk.TclError:
            return False
        mons = self.mons_cache()
        atual = self.monitor_atual(mons)
        if not (atual[0] <= px < atual[2] and atual[3] - 60 <= py <= atual[3] + 70):
            return False
        bx = LARG - CW * PW - 26
        cx = self.ox + bx + CW * PW / 2
        if abs(px - cx) < 110:
            return False
        lado = 1 if px > cx else -1
        minx, maxx, _, _ = self.limites_passeio(atual)
        alvo = min(max(self.ox + (px - cx) - lado * 60, minx), maxx)
        if abs(alvo - self.ox) < 30:
            return False
        self.andando = {'alvo': alvo, 'alvo_y': self.linha_barra(atual), 'dir': lado}
        if random.random() < 0.15 and agora >= self.fala_ate:
            self.falar(random.choice(['oi! tô indo', 'me chamou?', 'espera aí!']), 1.8)
        return True

    def mexer_mouse(self, ev):
        """Passar o mouse de um lado para o outro em cima dele = carinho."""
        import random
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        f = self.escala
        cx, pe = bx + CW * PW / 2 - getattr(self, '_desloc', 0), by + CH * PH
        dentro = abs(ev.x - cx) <= (CW * PW / 2 + 8) * f and pe - (CH * PH + 14) * f <= ev.y <= pe + 6
        a = self.afago
        agora = time.time()
        if not dentro:
            a['x'], a['dir'] = None, 0
            return
        if a['x'] is None:
            a['x'] = a['ext'] = ev.x
            return
        d = 1 if ev.x > a['x'] else -1 if ev.x < a['x'] else 0
        a['x'] = ev.x
        if not d:
            return
        if d != a['dir']:
            if abs(ev.x - a.get('ext', ev.x)) > 8 or a['dir'] == 0:
                a['viradas'] = [v for v in a['viradas'] if agora - v < 1.6] + [agora]
            a['dir'], a['ext'] = d, ev.x
        if len(a['viradas']) >= 4:
            a['viradas'] = []
            if agora >= self.carinho_ate:
                self.falar(random.choice(['hehe', 'que carinho bom', 'mais!', '♥']), 2)
            self.carinho_ate = agora + 2.5

    def linhas_pc(self):
        bat, tomada, ligado = info_pc()
        partes = [time.strftime('%H:%M')]
        if bat is not None:
            partes.append(f"bateria {bat}%{' (carregando)' if tomada else ''}")
        if ligado:
            partes.append(f'PC ligado há {tempo_fmt(ligado)}')
        return [('Seu PC', APAGADO, True), (' · '.join(partes), TEXTO, False)]

    def linhas_desktop(self, completo=False):
        d = self.desktop
        if not d.ligado or not (d.aberto or d.dia['foco'] > 0):
            return []
        estado = 'respondendo' if d.trabalhando else 'aberto' if d.aberto else 'fechado'
        out = [('Claude Desktop', APAGADO, True),
               (f"{estado} · em foco {tempo_fmt(d.dia['foco'])} hoje · ~{d.dia['respostas']} respostas", TEXTO, False)]
        if completo:
            n = d.dia['respostas']
            if n:
                out.append((f"resposta mais longa {int(d.dia.get('maior', 0))} s · média {int(d.dia.get('soma', 0) / n)} s",
                            TEXTO, False))
            sem = d.semana()
            seq = d.sequencia()
            out.append(('#barras', 'semana ', sem, f" {tempo_fmt(sum(sem) * 60)} em foco"
                        + (f" · {seq} {'dia' if seq == 1 else 'dias'} seguidos" if seq else '')))
            out.append((f'CPU do app agora: {d.cpu:.0f}%', APAGADO, False))
        return out

    def linhas_consumo(self, completo=False):
        """Tokens de hoje e do mês e o modelo que mais respondeu no mês."""
        c = self.consumo.resumo()
        if not c['achou'] or not (c['mes'][1] or completo and any(c['semana'])):
            return []
        if not completo:
            return [(f"Claude Code hoje: {tokens_fmt(c['hoje'][0])} tokens · {c['hoje'][1]} respostas", APAGADO, False)]
        out = [('Seu consumo', APAGADO, True),
               (f"Hoje: {tokens_fmt(c['hoje'][0])} tokens · {c['hoje'][1]} respostas", TEXTO, False),
               (f"Mês: {tokens_fmt(c['mes'][0])} tokens · {c['mes'][1]} respostas", TEXTO, False)]
        if c['favorito']:
            out.append((f"Modelo favorito: {c['favorito'][0]} ({c['favorito'][1]}% das respostas)", LARANJA, False))
        out.append(('#barras', '7 dias ', c['semana'], f" {tokens_fmt(sum(c['semana']))} tokens"))
        return out

    def balao(self, direita, base, linhas, modo):
        c = self.tela
        lh = 17
        pad = 9
        fonte = (FONTE, 9)
        ids = []
        y = base - pad - lh * len(linhas) + lh // 2
        maior = 0
        for linha in linhas:
            if linha[0] == '#barras':  # mini gráfico: rótulo, 7 barrinhas e um texto depois
                _, rotulo, valores, depois = linha
                a = c.create_text(0, y, text=rotulo, fill=TEXTO, anchor='w', font=fonte)
                xx = c.bbox(a)[2] + 2
                topo = max(valores) or 1
                ids.append(a)
                for i, v in enumerate(valores):
                    hb = max(2, round(v / topo * 12))
                    ids.append(c.create_rectangle(xx, y + 6 - hb, xx + 5, y + 6, fill=LARANJA if i == 6 else '#8A8A8A',
                                                  outline=''))
                    xx += 7
                b = c.create_text(xx + 2, y, text=depois, fill=TEXTO, anchor='w', font=fonte)
                ids.append(b)
                maior = max(maior, c.bbox(b)[2])
                y += lh
                continue
            if isinstance(linha[0], tuple):  # linha com bolinha de cor na frente
                (bolinha, cor_b), texto, cor = linha
                a = c.create_text(0, y, text=bolinha, fill=cor_b, anchor='w', font=fonte)
                bb = c.bbox(a)
                b = c.create_text(bb[2] - bb[0], y, text=texto, fill=cor, anchor='w', font=fonte)
                ids += [a, b]
                largura = c.bbox(b)[2]
            else:
                texto, cor, negrito = linha
                a = c.create_text(0, y, text=texto, fill=cor, anchor='w', font=(fonte[0], fonte[1], 'bold' if negrito else 'normal'))
                limite = direita - 4 - 2 * pad
                while len(texto) > 6 and c.bbox(a)[2] - c.bbox(a)[0] > limite:  # não cabe: corta com reticências
                    texto = texto[:-4].rstrip() + '…'
                    c.itemconfigure(a, text=texto)
                ids.append(a)
                bb = c.bbox(a)
                largura = bb[2] - bb[0]
            maior = max(maior, largura)
            y += lh
        largura = min(maior + 2 * pad, direita - 4)
        esquerda = direita - largura
        topo = base - lh * len(linhas) - 2 * pad
        borda = AMARELO if modo == 'atencao' and self.quadro % 6 < 3 else B_BORDA
        self.retangulo_redondo(esquerda, topo, direita, base, 10, FUNDO_BALAO, borda)
        c.create_polygon(direita - 2, base - 22, direita + 8, base - 14, direita - 2, base - 10, fill=FUNDO_BALAO, outline=FUNDO_BALAO)
        for i in ids:
            c.move(i, esquerda + pad, 0)
            c.tag_raise(i)

    def retangulo_redondo(self, x1, y1, x2, y2, r, fundo, borda):
        p = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.tela.create_polygon(p, smooth=True, fill=fundo, outline=borda, width=2)


# iniciar com o Windows -------------------------------------------------------------------
CHAVE_RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'


def comando_inicio():
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), 'pythonw.exe')
    if os.path.exists(w):
        exe = w
    return f'"{exe}" "{os.path.abspath(__file__)}"'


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


if __name__ == '__main__':
    main()
