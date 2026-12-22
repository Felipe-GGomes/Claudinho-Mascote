"""ferramentas: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import json
import os
import queue
import sys
import threading
import tkinter as tk
from .guardadores import GuardadorPS, GuardadorSQL, GuardadorSenhas
from .sistema import LIMPAR_SENHA_S, decifrar, rodar_ps
from .util import curto


class FerramentasMixin:
    def abrir_sql(self):
        self.abrir_janela('janela_sql', GuardadorSQL)

    def abrir_ps(self):
        self.abrir_janela('janela_ps', GuardadorPS)

    def abrir_senhas(self):
        if sys.platform != 'win32' and not os.environ.get('CLAUDINHO_TESTE'):
            self.falar('senhas criptografadas só no Windows', 3)
            return
        self.abrir_janela('janela_senhas', GuardadorSenhas)

    def copiar_texto(self, texto):
        self.raiz.clipboard_clear()
        self.raiz.clipboard_append(texto)
        self.raiz.update()

    def limpar_depois(self, texto):
        def limpar():
            try:
                if self.raiz.clipboard_get() == texto:
                    self.raiz.clipboard_clear()
            except tk.TclError:
                pass
        self.raiz.after(LIMPAR_SENHA_S * 1000, limpar)

    def colar_no_foco(self):
        """Ctrl+V na janela em foco, esperando você soltar as teclas do atalho."""
        if sys.platform != 'win32':
            return
        u = ctypes.windll.user32

        def tentar(n=0):
            if n < 40 and any(u.GetAsyncKeyState(vk) & 0x8000 for vk in (0x11, 0x12, 0x10, 0x5B, 0x5C)):
                self.raiz.after(40, lambda: tentar(n + 1))
                return
            for vk, flag in ((0x11, 0), (0x56, 0), (0x56, 2), (0x11, 2)):
                u.keybd_event(vk, 0, flag, 0)
        self.raiz.after(60, tentar)

    def ler_json(self, arq):
        try:
            with open(arq, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, list) else []
        except (OSError, ValueError):
            return []

    def achar_item(self, arq, nome):
        for it in self.ler_json(arq):
            if it.get('nome', '').strip().lower() == nome.strip().lower():
                return it
        raise KeyError(nome)

    def trabalhos_prontos(self):
        """Roda no laço principal o que as threads (PowerShell, Jira) deixaram na fila."""
        while True:
            try:
                self.fila_main.get_nowait()()
            except queue.Empty:
                break
            except Exception:
                pass

    # comandos PowerShell -------------------------------------------------------------------
    def executar_ps(self, nome, cmd, confirmar=True, parent=None, depois=None, colar=False, limpar=False):
        if confirmar:
            from tkinter import messagebox
            if not messagebox.askyesno('Rodar comando', f'Rodar "{nome}"?\n\n{cmd[:600]}', parent=parent or self.raiz):
                return
        self.falar(f'rodando {curto(nome, 24)}…', 30)

        def trabalho():
            ok, txt = rodar_ps(cmd)
            self.fila_main.put(lambda: self.fim_ps(nome, ok, txt, depois, colar, limpar))
        threading.Thread(target=trabalho, daemon=True).start()

    def fim_ps(self, nome, ok, txt, depois, colar, limpar):
        if ok and txt:
            self.copiar_texto(txt)
            if limpar:
                self.limpar_depois(txt)
            self.falar(f'{curto(nome, 24)}: resultado copiado!', 3.5)
            self.tocar('ok')
            if colar:
                self.colar_no_foco()
        elif ok:
            self.falar(f'{curto(nome, 24)}: terminou, sem resultado', 3)
        else:
            self.falar(f'{curto(nome, 24)}: deu erro', 3.5)
            self.tocar('erro')
        if depois:
            depois(ok, txt or '(sem resultado)')

    def copiar_senha(self, it):
        try:
            senha = decifrar(it['seg'])
        except (OSError, KeyError) as e:
            self.falar(str(e), 4)
            return
        self.copiar_texto(senha)
        self.limpar_depois(senha)
        self.falar(f'senha copiada (some em {LIMPAR_SENHA_S} s)', 3)
