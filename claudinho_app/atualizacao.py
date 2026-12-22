"""atualizacao: parte do Claudinho (ver claudinho_app/__init__.py)."""
import json
import os
import re


# atualização pelo GitHub ------------------------------------------------------------------
GITHUB_REPO = 'Felipe-GGomes/Claudinho-Mascote'


GITHUB_API = os.environ.get('CLAUDINHO_API', 'https://api.github.com')


GITHUB_ZIP = os.environ.get('CLAUDINHO_ZIP', 'https://github.com')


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
    """({caminho: bytes}, erro): baixa o zip daquela tag e confere que os arquivos do programa são válidos."""
    import io
    import urllib.request
    import zipfile
    try:
        req = urllib.request.Request(f'{GITHUB_ZIP}/{repo}/archive/refs/tags/{tag}.zip', headers={'User-Agent': 'claudinho'})
        with urllib.request.urlopen(req, timeout=60) as r:
            zf = zipfile.ZipFile(io.BytesIO(r.read()))
        arquivos = {}
        for nome in zf.namelist():
            rel = nome.split('/', 1)[1] if '/' in nome else nome  # tira a pasta "repo-tag/" do zip
            if rel == 'claudinho.pyw' or (rel.startswith('claudinho_app/') and rel.endswith('.py') and rel.count('/') == 1):
                arquivos[rel] = zf.read(nome)
        if 'claudinho.pyw' not in arquivos or 'claudinho_app/principal.py' not in arquivos:
            return {}, 'a versão baixada não parece o Claudinho'
        for rel, dados in arquivos.items():
            compile(dados, rel, 'exec')
        if b'VERSAO =' not in arquivos.get('claudinho_app/constantes.py', b''):
            return {}, 'a versão baixada está incompleta'
        return arquivos, ''
    except SyntaxError:
        return {}, 'a versão baixada está corrompida'
    except Exception:
        return {}, 'não consegui baixar a nova versão'


def aplicar_versao(arquivos, destino):
    """Guarda a versão de antes em claudinho_anterior/ e grava os arquivos novos. Levanta OSError se falhar."""
    import shutil
    velho = os.path.join(destino, 'claudinho_anterior')
    shutil.rmtree(velho, ignore_errors=True)
    os.makedirs(velho)
    if os.path.isfile(os.path.join(destino, 'claudinho.pyw')):
        shutil.copyfile(os.path.join(destino, 'claudinho.pyw'), os.path.join(velho, 'claudinho.pyw'))
    pacote = os.path.join(destino, 'claudinho_app')
    if os.path.isdir(pacote):
        shutil.copytree(pacote, os.path.join(velho, 'claudinho_app'), ignore=shutil.ignore_patterns('__pycache__'))
        for nome in os.listdir(pacote):  # módulos que a versão nova não tem mais
            if nome.endswith('.py') and f'claudinho_app/{nome}' not in arquivos:
                os.remove(os.path.join(pacote, nome))
    os.makedirs(pacote, exist_ok=True)
    for rel, dados in arquivos.items():
        with open(os.path.join(destino, *rel.split('/')), 'wb') as f:
            f.write(dados)
