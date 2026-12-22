"""janelas: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import sys
import tkinter as tk
from .config import salvar_cfg
from .constantes import LARANJA
from .tema import J_APAGADO, J_BORDA, J_BOTAO, J_BOTAO_SOBRE, J_CAMPO, J_DESTAQUE, J_FONTE, J_FUNDO, J_HOVER, J_SEL, J_TEXTO, J_ZEBRA, TEMA_J, aplicar_tema


class JanelasMixin:
    # guardador de SQL -----------------------------------------------------------------
    # janelas, área de transferência e fila de trabalho ---------------------------------------
    def estilizar(self, raiz_j):
        """Dá o mesmo visual (do tema escolhido) a todos os widgets de uma janela de ferramenta.
        Pode ser chamado de novo com a janela aberta: é assim que a troca claro/escuro vale na hora."""
        from tkinter import ttk
        est = ttk.Style()
        if 'clam' in est.theme_names():
            est.theme_use('clam')
        est.configure('Treeview', background=J_CAMPO, fieldbackground=J_CAMPO, foreground=J_TEXTO, rowheight=26,
                      borderwidth=0, **({'font': J_FONTE} if J_FONTE else {}))
        est.configure('Treeview.Heading', background=J_BOTAO, foreground=J_TEXTO, relief='flat', padding=(6, 5),
                      **({'font': (J_FONTE[0], 9, 'bold')} if J_FONTE else {}))
        est.map('Treeview', background=[('selected', J_SEL)], foreground=[('selected', J_TEXTO)])
        est.map('Treeview.Heading', background=[('active', J_BOTAO_SOBRE)])
        est.configure('Vertical.TScrollbar', background=J_BOTAO, troughcolor=J_FUNDO, borderwidth=0, arrowsize=12)

        def sobre(b, cor_normal, cor_sobre):
            b.bind('<Enter>', lambda e: b.config(bg=cor_sobre))
            b.bind('<Leave>', lambda e: b.config(bg=cor_normal))

        def passar(w):
            cls = w.winfo_class()
            try:
                if cls in ('Frame', 'Toplevel', 'Tk'):
                    if w is not getattr(raiz_j, '_faixa', None):
                        w.config(bg=J_FUNDO)
                elif cls == 'Label':
                    papel = getattr(w, '_papel', None)
                    if papel is None:
                        fg = str(w.cget('fg')).lower()
                        papel = ('apagado' if fg in ('#777777', '#777') else 'texto' if fg in ('#000000', 'black') or not fg.startswith('#')
                                 else 'cor')
                        w._papel = papel
                        w._cor = fg
                    w.config(bg=J_FUNDO)
                    if papel != 'cor':
                        w.config(fg=J_APAGADO if papel == 'apagado' else J_TEXTO)
                    if J_FONTE:
                        w.config(font=J_FONTE)
                elif cls == 'Button':
                    forte = getattr(w, '_forte', None)
                    if forte is None:
                        forte = w._forte = str(w.cget('bg')).lower() == LARANJA.lower()
                    base = LARANJA if forte else J_BOTAO
                    w.config(bg=base, fg='white' if forte else J_TEXTO, activebackground=J_HOVER if forte else J_BOTAO_SOBRE,
                             activeforeground='white' if forte else J_TEXTO, relief='flat', bd=0, padx=5, pady=5,
                             cursor='hand2', highlightthickness=0)
                    if J_FONTE:
                        w.config(font=J_FONTE)
                    sobre(w, base, J_HOVER if forte else J_BOTAO_SOBRE)
                elif cls in ('Entry', 'Text', 'Listbox'):
                    w.config(bg=J_CAMPO, fg=J_TEXTO, relief='flat', highlightthickness=1, highlightbackground=J_BORDA,
                             highlightcolor=LARANJA, selectbackground=J_SEL, selectforeground=J_TEXTO)
                    if cls == 'Entry':
                        w.config(insertbackground=J_TEXTO)
                        if J_FONTE:
                            w.config(font=J_FONTE)
                    elif cls == 'Text':
                        w.config(insertbackground=J_TEXTO)
                    elif cls == 'Listbox':
                        w.config(activestyle='none', borderwidth=0)
                        if J_FONTE:
                            w.config(font=J_FONTE)
                elif cls in ('Checkbutton', 'Radiobutton'):
                    w.config(bg=J_FUNDO, activebackground=J_FUNDO, selectcolor=J_CAMPO, fg=J_TEXTO,
                             activeforeground=J_TEXTO, highlightthickness=0)
                    if J_FONTE:
                        w.config(font=J_FONTE)
            except tk.TclError:
                pass
            for f in w.winfo_children():
                passar(f)
        if not getattr(raiz_j, '_faixa', None):  # uma faixa laranja fina no topo, a "cara" do Claudinho
            filhos = raiz_j.pack_slaves()
            raiz_j._faixa = tk.Frame(raiz_j, bg=LARANJA, height=4)
            raiz_j._faixa.pack(side='top', fill='x', **({'before': filhos[0]} if filhos else {}))
        passar(raiz_j)
        if self.janela_lista_jira is raiz_j:
            self.arv_jira.tag_configure('zebra', background=J_ZEBRA)
            self.arv_jira.tag_configure('teste', foreground=J_DESTAQUE)
        if sys.platform == 'win32':  # barra de título escura junto com o tema escuro
            try:
                hwnd = ctypes.windll.user32.GetParent(raiz_j.winfo_id()) or raiz_j.winfo_id()
                v = ctypes.c_int(1 if TEMA_J == 'escuro' else 0)
                for attr in (20, 19):
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x37)  # só redesenha a moldura
            except (OSError, AttributeError, tk.TclError):
                pass

    def mudar_tema(self, janelas=None, baloes=None):
        if janelas:
            self.cfg['tema_janelas'] = janelas
        if baloes:
            self.cfg['tema_baloes'] = baloes
        salvar_cfg(self.cfg)
        aplicar_tema(self.cfg.get('tema_janelas', 'claro'), self.cfg.get('tema_baloes', 'escuro'))
        for a in ('janela_sql', 'janela_ps', 'janela_senhas', 'janela_jira', 'janela_lista_jira', 'janela_atalhos'):
            w = getattr(self, a, None)
            if w:
                try:
                    self.estilizar(w)
                except tk.TclError:
                    pass
        if getattr(self, 'caixa', None):  # a caixa de conversa nasce de novo com as cores certas
            self.fechar_conversa()

    def atalho_tema(self):
        """Atalho: alterna tudo (janelas e balões) entre claro e escuro."""
        novo = 'escuro' if TEMA_J == 'claro' else 'claro'
        self.var_tema_j.set(novo)
        self.var_tema_b.set(novo)
        self.mudar_tema(novo, novo)

    def trazer_frente(self, j):
        """Abre a janela por cima de tudo e com o foco, mesmo se outro programa estiver na frente.
        O Windows barra quem não está em primeiro plano, então usamos o truque do Alt + AttachThreadInput."""
        try:
            j.deiconify()
            j.lift()
            j.attributes('-topmost', True)
            j.update_idletasks()
            if sys.platform == 'win32':
                u = ctypes.windll.user32
                hwnd = u.GetParent(j.winfo_id()) or j.winfo_id()
                if u.IsIconic(hwnd):
                    u.ShowWindow(hwnd, 9)
                u.keybd_event(0x12, 0, 0, 0)  # um Alt "solto" libera o SetForegroundWindow
                u.keybd_event(0x12, 0, 2, 0)
                frente = u.GetForegroundWindow()
                meu = ctypes.windll.kernel32.GetCurrentThreadId()
                outro = u.GetWindowThreadProcessId(frente, None) if frente else 0
                if outro and outro != meu:
                    u.AttachThreadInput(outro, meu, True)
                u.BringWindowToTop(hwnd)
                u.SetForegroundWindow(hwnd)
                if outro and outro != meu:
                    u.AttachThreadInput(outro, meu, False)
            j.focus_force()
            # fica por cima só ao abrir; depois volta ao normal para não atrapalhar o resto
            j.after(400, lambda: j.winfo_exists() and j.attributes('-topmost', False))
        except tk.TclError:
            pass

    def apresentar(self, j):
        """Visual + frente. Chamado sempre que uma janela de ferramenta abre ou é reaberta."""
        self.estilizar(j)
        self.trazer_frente(j)

    def canto_nova_janela(self):
        n = sum(1 for a in ('janela_sql', 'janela_ps', 'janela_senhas', 'janela_jira', 'janela_lista_jira', 'janela_trabalhei') if getattr(self, a, None))
        return 140 + 36 * n, 90 + 36 * n

    def abrir_janela(self, attr, classe):
        j = getattr(self, attr)
        if j:
            try:
                self.trazer_frente(j)
                return
            except tk.TclError:
                setattr(self, attr, None)
        classe(self)
        self.apresentar(getattr(self, attr))
