"""eventos: parte do Claudinho (ver claudinho_app/__init__.py)."""
import json
import os
import socketserver
import sys
import threading
from .constantes import ARQ, CHEGADAS, PORTA_HTTP, PRIORIDADE, VELHO_SUAVEZ, VELHO_TRABALHO
from .util import agora_ms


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
