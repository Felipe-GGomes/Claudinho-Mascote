"""guardadores: parte do Claudinho (ver claudinho_app/__init__.py)."""
import json
import sys
import tkinter as tk
from .constantes import SQLS
from .sistema import LIMPAR_SENHA_S, PSS, SENHAS, cifrar, decifrar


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
