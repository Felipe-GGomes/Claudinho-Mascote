"""conversa: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import os
import sys
import time
import tkinter as tk
from .constantes import ALT, ENVIAR_SOZINHO, FONTE, LARANJA, LARG, PH, PW
from .sprites import CH, CW
from .tema import APAGADO, B_CAMPO, B_SOBRE, FUNDO_BALAO, TEXTO


class ConversaMixin:
    # conversa: caixinha de texto com microfone, que leva a pergunta para o app do Claude --------
    def abrir_conversa(self):
        self.clique_pendente = None
        if getattr(self, 'caixa', None):
            self.fechar_conversa()
            return
        self.aberto = False
        cx = tk.Toplevel(self.raiz)
        cx.overrideredirect(True)
        cx.attributes('-topmost', True)
        cx.configure(bg=LARANJA)
        dentro = tk.Frame(cx, bg=FUNDO_BALAO, padx=10, pady=8)
        dentro.pack(padx=2, pady=2)
        topo = tk.Frame(dentro, bg=FUNDO_BALAO)
        topo.pack(fill='x')
        tk.Label(topo, text='Fala comigo! Eu levo pro Claude', bg=FUNDO_BALAO, fg=TEXTO,
                 font=(FONTE, 9, 'bold')).pack(side='left')
        tk.Button(topo, text='✕', command=self.fechar_conversa, bg=FUNDO_BALAO, fg=APAGADO, bd=0,
                  activebackground=FUNDO_BALAO, activeforeground=TEXTO, cursor='hand2').pack(side='right')
        linha = tk.Frame(dentro, bg=FUNDO_BALAO)
        linha.pack(fill='x', pady=(6, 2))
        self.var_pergunta = tk.StringVar()
        ent = tk.Entry(linha, textvariable=self.var_pergunta, width=34, font=(FONTE, 10), bg=B_CAMPO, fg=TEXTO,
                       insertbackground=TEXTO, relief='flat')
        ent.pack(side='left', ipady=5, padx=(0, 6))
        tk.Button(linha, text='🎤', command=self.ditado, bg=B_CAMPO, fg=TEXTO, bd=0, width=3,
                  activebackground=B_SOBRE, cursor='hand2').pack(side='left', ipady=3, padx=(0, 4))
        tk.Button(linha, text='Enviar', command=self.enviar_pergunta, bg=LARANJA, fg='white', bd=0,
                  activebackground='#C4654A', activeforeground='white', cursor='hand2',
                  font=(FONTE, 9, 'bold')).pack(side='left', ipady=4, ipadx=6)
        tk.Label(dentro, text='🎤 liga o ditado do Windows (Win + H) · Enter envia · Esc fecha',
                 bg=FUNDO_BALAO, fg=APAGADO, font=(FONTE, 8)).pack(anchor='w')
        ent.bind('<Return>', lambda e: self.enviar_pergunta())
        ent.bind('<Escape>', lambda e: self.fechar_conversa())
        self.caixa, self.caixa_ent = cx, ent
        cx.update_idletasks()
        # em cima do boneco, sem sair do monitor
        w, h = cx.winfo_reqwidth(), cx.winfo_reqheight()
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cxx = self.ox + bx + CW * PW / 2 - getattr(self, '_desloc', 0)
        topo_boneco = self.oy + by + CH * PH - (CH * PH + 40) * self.escala
        m = self.monitor_atual(self.monitores())
        x = int(min(max(cxx - w / 2, m[0] + 8), m[2] - w - 8))
        y = int(max(topo_boneco - h - 10, m[1] + 8))
        cx.geometry(f'+{x}+{y}')
        cx.lift()
        cx.after(50, lambda: (cx.focus_force(), ent.focus_set()))
        self.pulo = time.time()
        self.desenhar()

    def fechar_conversa(self):
        if getattr(self, 'caixa', None):
            try:
                self.caixa.destroy()
            except tk.TclError:
                pass
        self.caixa = None

    def ditado(self):
        """Liga o ditado por voz do Windows (Win + H) na caixinha de texto."""
        if not getattr(self, 'caixa', None):
            return
        self.caixa.focus_force()
        self.caixa_ent.focus_set()
        if sys.platform != 'win32':
            self.falar('o microfone usa o ditado do Windows', 2.5)
            return

        def apertar():
            u = ctypes.windll.user32
            u.keybd_event(0x5B, 0, 0, 0)  # Win
            u.keybd_event(0x48, 0, 0, 0)  # H
            u.keybd_event(0x48, 0, 2, 0)
            u.keybd_event(0x5B, 0, 2, 0)
        self.raiz.after(120, apertar)
        self.falar('pode falar!', 2)

    def enviar_pergunta(self):
        texto = (self.var_pergunta.get() if getattr(self, 'caixa', None) else '').strip()
        if not texto:
            self.falar('escreve ou fala alguma coisa primeiro', 2)
            return
        self.fechar_conversa()
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto)
        self.raiz.update()
        if sys.platform == 'win32':
            try:
                achou = self.focar_janela_claude()
            except Exception:
                achou = False
            if achou:
                def colar():
                    u = ctypes.windll.user32
                    u.keybd_event(0x11, 0, 0, 0)  # Ctrl
                    u.keybd_event(0x56, 0, 0, 0)  # V
                    u.keybd_event(0x56, 0, 2, 0)
                    u.keybd_event(0x11, 0, 2, 0)
                    if ENVIAR_SOZINHO:
                        u.keybd_event(0x0D, 0, 0, 0)  # Enter
                        u.keybd_event(0x0D, 0, 2, 0)
                self.raiz.after(450, colar)
                self.falar('mandei pro Claude!' if ENVIAR_SOZINHO else 'colei no Claude, é só dar Enter', 3)
                return
        self.abrir_app()
        self.falar('copiei sua pergunta, é só colar (Ctrl+V)', 4)

    def abrir_app(self):
        """Traz o app do Claude para a frente; se não estiver aberto, abre; sem app, abre o site."""
        import webbrowser
        if sys.platform == 'win32':
            try:
                if self.focar_janela_claude():
                    return
            except Exception:
                pass
            locais = [os.path.join(os.environ.get('LOCALAPPDATA', ''), 'AnthropicClaude', 'claude.exe'),
                      os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Claude', 'Claude.exe')]
            for exe in locais:
                if os.path.isfile(exe):
                    os.startfile(exe)
                    self.falar('abrindo o Claude…', 2)
                    return
            try:
                os.startfile('claude://')  # o app registra esse endereço quando está instalado
                self.falar('abrindo o Claude…', 2)
                return
            except OSError:
                pass
        elif sys.platform == 'darwin':
            import subprocess
            if subprocess.run(['open', '-a', 'Claude'], capture_output=True).returncode == 0:
                return
        webbrowser.open('https://claude.ai')
        self.falar('abri no navegador', 2)

    def focar_janela_claude(self):
        """Acha a janela visível do app desktop do Claude e traz para a frente."""
        import ctypes.wintypes as wt
        k, u, PE, _ = self.desktop._api()
        pids = set(self.desktop.processos(k, PE, wt))
        if not pids:
            return False
        achadas = []
        PROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def cada(hwnd, _):
            pid = wt.DWORD(0)
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd) > 0:
                achadas.append(hwnd)
            return True
        u.EnumWindows(PROC(cada), 0)
        if not achadas:
            # minimizado na bandeja: a janela existe mas está escondida; pega a primeira com título
            def cada2(hwnd, _):
                pid = wt.DWORD(0)
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in pids and u.GetWindowTextLengthW(hwnd) > 0:
                    achadas.append(hwnd)
                return True
            u.EnumWindows(PROC(cada2), 0)
        if not achadas:
            return False
        h = achadas[0]
        u.ShowWindow(h, 9)  # SW_RESTORE
        u.SetForegroundWindow(h)
        return True
