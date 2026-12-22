"""jira_ui: parte do Claudinho (ver claudinho_app/__init__.py)."""
import re
import threading
import time
import tkinter as tk
from .config import salvar_cfg
from .constantes import LARANJA
from .jira import jira_buscar
from .sistema import cifrar
from .tema import J_DESTAQUE, J_ZEBRA


class JiraUiMixin:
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
