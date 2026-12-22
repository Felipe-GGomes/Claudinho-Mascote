"""Testes que não abrem janela nenhuma: rodam com `python -m unittest discover tests`."""
import importlib
import io
import json
import os
import pkgutil
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import claudinho_app  # noqa: E402


def ler(caminho):
    with open(caminho, encoding='utf-8') as f:
        return f.read()


def carregar(nome):
    return importlib.import_module(f'claudinho_app.{nome}')


class Modulos(unittest.TestCase):
    def test_todos_importam(self):
        nomes = [m.name for m in pkgutil.iter_modules(claudinho_app.__path__)]
        self.assertGreaterEqual(len(nomes), 25)
        for n in nomes:
            carregar(n)

    def test_versao(self):
        v = carregar('constantes').VERSAO
        self.assertRegex(v, r'^\d+\.\d+(\.\d+)?$')

    def test_entrada_fina(self):
        with open(os.path.join(RAIZ, 'claudinho.pyw'), encoding='utf-8') as f:
            self.assertLess(len(f.read().splitlines()), 30)


class Atalhos(unittest.TestCase):
    def setUp(self):
        self.a = carregar('atalhos')

    def test_parse(self):
        self.assertEqual(self.a.parse_atalho('ctrl+alt+j'), (self.a.HK_MODS['ctrl'] | self.a.HK_MODS['alt'], ord('J')))
        self.assertIsNone(self.a.parse_atalho('j'))
        self.assertIsNone(self.a.parse_atalho('shift+j'))
        self.assertIsNone(self.a.parse_atalho('ctrl+alt+'))

    def test_ler_hk(self):
        itens, erros = self.a.ler_hk('# comentário\nctrl+alt+1 = colar: oi\nxx = colar: a\nctrl+alt+2 = nada: b\n')
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['valor'], 'oi')
        self.assertEqual(len(erros), 2)


class Sprites(unittest.TestCase):
    def test_mascotes(self):
        m = carregar('sprites').MASCOTES
        self.assertEqual(set(m), {'claudinho', 'galinha', 'gato'})
        self.assertEqual(len(m['galinha']['pernas']), 2)
        self.assertEqual(len(m['gato']['pernas']), 4)
        self.assertEqual(m['gato']['bracos'], [])


class Tema(unittest.TestCase):
    def test_propaga_para_os_modulos(self):
        t = carregar('tema')
        info = carregar('info')
        t.aplicar_tema('escuro', 'claro')
        self.assertEqual(info.TEXTO, t.PALETA_B['claro']['texto'])
        t.aplicar_tema('claro', 'escuro')
        self.assertEqual(info.TEXTO, t.PALETA_B['escuro']['texto'])


class Trabalho(unittest.TestCase):
    def test_resumo_do_dia(self):
        t = carregar('trabalho')
        c = carregar('consumo')
        base = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
        with tempfile.TemporaryDirectory() as d:
            proj = os.path.join(d, 'projects', 'p1')
            os.makedirs(proj)
            with open(os.path.join(proj, 'a.jsonl'), 'w', encoding='utf-8') as f:
                f.write(json.dumps({'type': 'custom-title', 'customTitle': 'Meu chat'}) + '\n')
                for m in (0, 3, 6, 50):
                    ts = (base + timedelta(minutes=m)).astimezone().isoformat()
                    f.write(json.dumps({'type': 'user', 'timestamp': ts, 'cwd': '/x/Proj', 'message': {'content': 'oi'}}) + '\n')
            antigo = c.pastas_projetos
            t.pastas_projetos = lambda: [os.path.join(d, 'projects')]
            try:
                itens = t.resumo_do_dia(base.date())
            finally:
                t.pastas_projetos = antigo
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['chat'], 'Meu chat')
        self.assertEqual(itens[0]['projeto'], 'Proj')
        self.assertEqual(int(itens[0]['ativo'] // 60), 6)  # a pausa de 44 min não conta
        self.assertIn('Meu chat', t.texto_resumo(itens, base.date()))


class Atualizacao(unittest.TestCase):
    def test_versao_tupla(self):
        a = carregar('atualizacao')
        self.assertGreater(a._versao_tupla('v2.10'), a._versao_tupla('v2.9'))
        self.assertEqual(a._versao_tupla('2.1'), (2, 1))

    def test_aplicar_versao_guarda_a_anterior(self):
        a = carregar('atualizacao')
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'claudinho_app'))
            for rel, txt in (('claudinho.pyw', 'velho'), ('claudinho_app/x.py', 'velho'), ('claudinho_app/some.py', 'velho')):
                with open(os.path.join(d, *rel.split('/')), 'w') as f:
                    f.write(txt)
            a.aplicar_versao({'claudinho.pyw': b'novo', 'claudinho_app/x.py': b'novo'}, d)
            self.assertEqual(ler(os.path.join(d, 'claudinho_app', 'x.py')), 'novo')
            self.assertFalse(os.path.exists(os.path.join(d, 'claudinho_app', 'some.py')))
            self.assertEqual(ler(os.path.join(d, 'claudinho_anterior', 'claudinho.pyw')), 'velho')
            self.assertTrue(os.path.exists(os.path.join(d, 'claudinho_anterior', 'claudinho_app', 'some.py')))

    def _servir(self, dados):
        import http.server
        import threading

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(dados)

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f'http://127.0.0.1:{srv.server_port}'

    def _zip(self, principal='def main(): pass'):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('repo-v9/claudinho.pyw', 'import os\n')
            z.writestr('repo-v9/claudinho_app/principal.py', principal)
            z.writestr('repo-v9/claudinho_app/constantes.py', "VERSAO = '9.9'\n")
            z.writestr('repo-v9/README.md', 'ignorado')
        return buf.getvalue()

    def test_baixar_versao_zip_valido(self):
        a = carregar('atualizacao')
        a.GITHUB_ZIP = self._servir(self._zip())
        arquivos, erro = a.baixar_versao('u/r', 'v9')
        self.assertEqual(erro, '')
        self.assertEqual(set(arquivos), {'claudinho.pyw', 'claudinho_app/principal.py', 'claudinho_app/constantes.py'})

    def test_baixar_versao_zip_corrompido(self):
        a = carregar('atualizacao')
        a.GITHUB_ZIP = self._servir(self._zip('def main(:'))
        arquivos, erro = a.baixar_versao('u/r', 'v9')
        self.assertEqual(arquivos, {})
        self.assertTrue(erro)


if __name__ == '__main__':
    unittest.main()
