"""cesta: parte do Claudinho (ver claudinho_app/__init__.py)."""
import time
import tkinter as tk
from .config import salvar_cfg
from .constantes import CHAVE, FONTE, LARANJA, MAC
from .sistema import ARO_X0, ARO_X1, ARO_Y, CESTA_H, CESTA_W, TABELA_X
from .tema import APAGADO, estilo_menu


class CestaMixin:
    # cesta de basquete ----------------------------------------------------------------------
    def alternar_cesta(self):
        ligar = bool(self.var_cesta.get())
        self.cfg['cesta'] = ligar
        salvar_cfg(self.cfg)
        if ligar:
            self.mostrar_cesta()
            self.falar('cesta ligada! me joga nela!', 3)
        else:
            self.tirar_cesta()

    def cesta_k(self):
        return min(2.2, max(0.5, float(self.cfg.get('cesta_k', 1.0))))

    def cesta_esq(self):
        return self.cfg.get('cesta_lado') == 'esquerda'

    def girar_cesta(self):
        self.cfg['cesta_lado'] = 'direita' if self.cesta_esq() else 'esquerda'
        salvar_cfg(self.cfg)
        if self.janela_cesta:
            self.desenhar_cesta()
        else:
            self.falar('liga a cesta primeiro (Diversão)', 2.5)

    def tamanho_cesta(self, fator):
        """Aumenta ou diminui a partir do tamanho de agora (None volta ao normal); o pé do poste fica no lugar."""
        k0 = self.cesta_k()
        k = 1.0 if fator is None else min(2.2, max(0.5, k0 * fator))
        self.cfg['cesta_k'] = round(k, 3)
        if self.janela_cesta:
            x, y = self.cfg.get('cesta_pos', [0, 0])
            self.cfg['cesta_pos'] = [int(x + CESTA_W * (k0 - k) / 2), int(y + CESTA_H * (k0 - k))]
            self.cv_cesta.config(width=CESTA_W * k, height=CESTA_H * k)
            self.janela_cesta.geometry(f"{int(CESTA_W * k)}x{int(CESTA_H * k)}+{self.cfg['cesta_pos'][0]}+{self.cfg['cesta_pos'][1]}")
            self.desenhar_cesta()
        salvar_cfg(self.cfg)

    def pos_cesta(self):
        pos = self.cfg.get('cesta_pos')
        m = self.monitor_atual(self.monitores())
        k = self.cesta_k()
        if not pos:
            pos = [m[2] - CESTA_W * k - 6, m[3] - 300 - ARO_Y * k]
        return [int(pos[0]), int(pos[1])]

    def mostrar_cesta(self):
        if self.janela_cesta:
            return
        pos = self.pos_cesta()
        self.cfg['cesta_pos'] = pos
        j = self.janela_cesta = tk.Toplevel(self.raiz)
        j.overrideredirect(True)
        j.attributes('-topmost', True)
        fundo = CHAVE
        if MAC:
            fundo = 'systemTransparent'
            j.attributes('-transparent', True)
        else:
            try:
                j.attributes('-transparentcolor', CHAVE)
            except tk.TclError:
                pass
        self.cv_cesta = tk.Canvas(j, width=CESTA_W * self.cesta_k(), height=CESTA_H * self.cesta_k(), bg=fundo, highlightthickness=0, bd=0)
        self.cv_cesta.pack()
        estado = {}

        def pega(ev):
            estado['d'] = (ev.x_root, ev.y_root, *self.cfg['cesta_pos'])

        def arrasta(ev):
            if 'd' in estado:
                x0, y0, cx0, cy0 = estado['d']
                nx, ny = cx0 + ev.x_root - x0, cy0 + ev.y_root - y0
                j.geometry(f'+{int(nx)}+{int(ny)}')
                self.cfg['cesta_pos'] = [int(nx), int(ny)]

        def solta(ev):
            if estado.pop('d', None):
                salvar_cfg(self.cfg)
        menu = tk.Menu(j, tearoff=0)
        estilo_menu(menu)
        menu.add_command(label='Girar a cesta', command=self.girar_cesta)
        menu.add_command(label='Aumentar', command=lambda: self.tamanho_cesta(1.2))
        menu.add_command(label='Diminuir', command=lambda: self.tamanho_cesta(1 / 1.2))
        menu.add_command(label='Tamanho normal', command=lambda: self.tamanho_cesta(None))
        menu.add_command(label='Zerar o placar', command=self.zerar_placar)
        menu.add_command(label='Tirar a cesta', command=self.tirar_cesta_pelo_menu)
        cv = self.cv_cesta
        cv.bind('<ButtonPress-1>', pega)
        cv.bind('<B1-Motion>', arrasta)
        cv.bind('<ButtonRelease-1>', solta)
        cv.bind('<Button-3>', lambda e: menu.tk_popup(e.x_root, e.y_root))
        j.geometry(f'+{pos[0]}+{pos[1]}')
        self.desenhar_cesta()
        self.raiz.after(60, self.manter_por_cima)

    def tirar_cesta(self):
        if self.janela_cesta:
            try:
                self.janela_cesta.destroy()
            except tk.TclError:
                pass
        self.janela_cesta = None

    def tirar_cesta_pelo_menu(self):
        self.var_cesta.set(False)
        self.cfg['cesta'] = False
        salvar_cfg(self.cfg)
        self.tirar_cesta()

    def zerar_placar(self):
        self.placar = 0
        self.desenhar_cesta()

    def desenhar_cesta(self, balanco=0):
        cv = self.cv_cesta
        cv.delete('all')
        esp = self.cesta_esq()  # virada: tudo espelhado (poste na esquerda, aro apontando pra direita)
        k = self.cesta_k()

        def X(x, w=0):
            return CESTA_W - x - w if esp else x

        def r(x, y, w, h, cor):
            cv.create_rectangle(X(x, w), y, X(x, w) + w, y + h, fill=cor, outline='')
        # placar
        r(2, 2, 90, 34, '#1F1F1F')
        r(2, 2, 90, 2, LARANJA)
        cv.create_text(X(47), 14, text=f'CESTAS  {self.placar}', fill='#FFFFFF', font=(FONTE, max(6, round(9 * k)), 'bold'))
        cv.create_text(X(47), 27, text=f"recorde {self.cfg.get('cesta_recorde', 0)}", fill=APAGADO, font=(FONTE, max(5, round(7 * k))))
        # poste, tabela e aro
        r(TABELA_X + 4, ARO_Y + 14, 4, CESTA_H - ARO_Y - 14, '#555555')
        r(TABELA_X, 38, 12, ARO_Y + 12 - 38, '#F2F2F2')
        r(TABELA_X, 38, 2, ARO_Y + 12 - 38, '#BDBDBD')
        r(TABELA_X + 3, 50, 7, 14, '#E5534B')
        r(TABELA_X + 5, 52, 3, 10, '#F2F2F2')
        r(ARO_X0 - 3, ARO_Y - 2, TABELA_X - ARO_X0 + 3, 4, '#E8590C')
        r(ARO_X0 - 3, ARO_Y - 3, 3, 7, '#C2410C')
        # rede (balança um pouco quando alguém faz a cesta)
        base_y = ARO_Y + 40
        larg = ARO_X1 - ARO_X0

        def ponta(i, k_):  # nível i (0 = aro, 4 = fundo), fio k_ (0..4)
            t = i / 4
            esq = ARO_X0 + larg * 0.12 * t + balanco * t
            dir_ = ARO_X1 - larg * 0.12 * t + balanco * t
            return X(esq + (dir_ - esq) * k_ / 4), ARO_Y + 2 + (base_y - ARO_Y - 2) * t
        for i in range(1, 5):
            (xa, ya), (xb, yb) = ponta(i, 0), ponta(i, 4)
            cv.create_line(xa, ya, xb, yb, fill='#E8E8E8')
        for i in range(4):
            for k_ in range(5):
                (xa, ya), (xb, yb) = ponta(i, k_), ponta(i + 1, k_)
                cv.create_line(xa, ya, xb, yb, fill='#E8E8E8')
        if k != 1:
            cv.scale('all', 0, 0, k, k)

    def checar_cesta(self, x0, y0, x1, y1, q):
        """O centro do boneco passou de cima pra baixo pelo aro = cesta! A tabela rebate de lado."""
        if not self.janela_cesta or self.escondido:
            return
        jx, jy = self.cfg.get('cesta_pos', [0, 0])
        k = self.cesta_k()
        ay = jy + ARO_Y * k
        if self.cesta_esq():  # virada: a tabela fica na esquerda, o aro à direita dela
            lado = jx + (CESTA_W - TABELA_X) * k
            a0, a1 = jx + (CESTA_W - ARO_X1) * k, jx + (CESTA_W - ARO_X0) * k
            if q['vx'] < 0 and x1 <= lado < x0 and jy + 38 * k <= y1 <= ay + 12 * k:
                self.ox += (lado - x1) + 2
                q['vx'] = -q['vx'] * 0.5
                return
        else:
            lado = jx + TABELA_X * k
            a0, a1 = jx + ARO_X0 * k, jx + ARO_X1 * k
            if q['vx'] > 0 and x0 < lado <= x1 and jy + 38 * k <= y1 <= ay + 12 * k:
                self.ox -= (x1 - lado) + 2
                q['vx'] = -q['vx'] * 0.5
                return
        if y1 > y0 and y0 < ay <= y1 and time.time() > self.cesta_cool:
            xc = x0 + (ay - y0) / (y1 - y0) * (x1 - x0)
            if a0 <= xc <= a1:
                self.marcar_cesta()

    def marcar_cesta(self):
        import random
        self.cesta_cool = time.time() + 1.0
        self.placar += 1
        if self.placar > self.cfg.get('cesta_recorde', 0):
            self.cfg['cesta_recorde'] = self.placar
            salvar_cfg(self.cfg)
        self.falar(random.choice(['cesta!', 'swish!', 'é ponto!', 'que arremesso!']), 2)
        self.confete = time.time()
        self.tocar('cesta')
        for i, b in enumerate((0, 7, -6, 4, -2, 0)):
            self.raiz.after(70 * i, lambda b=b: self.janela_cesta and self.desenhar_cesta(b))
