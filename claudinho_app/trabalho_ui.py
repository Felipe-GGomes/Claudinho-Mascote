"""trabalho_ui: parte do Claudinho (ver claudinho_app/__init__.py)."""
import os
import sys
import threading
from datetime import datetime, timedelta
import tkinter as tk
from .atualizacao import GITHUB_REPO, _versao_tupla, aplicar_versao, baixar_versao, buscar_atualizacao
from .config import salvar_cfg
from .constantes import ARQ_PYW, DIR, VERSAO
from .tema import J_ZEBRA
from .trabalho import resumo_do_dia, texto_resumo


class TrabalhoUiMixin:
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
        arquivos, erro = baixar_versao(repo, tag)
        if erro:
            self.falar(erro, 4)
            return
        try:
            aplicar_versao(arquivos, DIR)  # a versão de antes fica em claudinho_anterior/
        except OSError:
            self.falar('não consegui gravar os arquivos novos', 4)
            return
        arq = ARQ_PYW
        self.falar(f'atualizado para {tag}! reiniciando…', 2)
        if not os.environ.get('CLAUDINHO_TESTE'):
            import subprocess
            subprocess.Popen([sys.executable, '-c', 'import time,subprocess,sys;time.sleep(2.5);subprocess.Popen([sys.executable,sys.argv[1]])', arq],
                             creationflags=0x08000000 if sys.platform == 'win32' else 0)
            self.raiz.after(600, self.sair)
