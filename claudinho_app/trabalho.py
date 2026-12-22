"""trabalho: parte do Claudinho (ver claudinho_app/__init__.py)."""
from datetime import datetime
import json
import os
import re
from datetime import timedelta
from .consumo import pastas_projetos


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
