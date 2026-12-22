"""jira: parte do Claudinho (ver claudinho_app/__init__.py)."""
import json
import re
from .sistema import JIRA_ESQUEMA, JIRA_JQL, decifrar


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
