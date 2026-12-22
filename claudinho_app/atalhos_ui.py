"""atalhos_ui: parte do Claudinho (ver claudinho_app/__init__.py)."""
import os
import queue
import sys
import tkinter as tk
from .atalhos import ACOES_FIXAS, HK_EXEMPLO, TECLAS_TK, arquivos_hk, ler_hk, parse_atalho
from .config import salvar_cfg
from .constantes import DIR, LARANJA, MAC, SQLS
from .sistema import SENHAS, decifrar
from .util import curto


class AtalhosUiMixin:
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
