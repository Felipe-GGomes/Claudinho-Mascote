"""util: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import sys
import time
from .constantes import ERROS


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
