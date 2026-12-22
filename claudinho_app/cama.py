"""cama: parte do Claudinho (ver claudinho_app/__init__.py)."""
import time
import tkinter as tk
from .config import salvar_cfg
from .constantes import ALT, CAMA_COLCHAO, CAMA_H, CAMA_W, CHAVE, LARG, MAC, PH, PW, SONO_FUNDO
from .sprites import CH, CW
from .tema import estilo_menu


class CamaMixin:
    def adormecer(self):
        self.andando = None
        self.ultimo_evento = time.time() - SONO_FUNDO - 1
        self.falar('boa noite…', 2)

    def ir_dormir(self):
        if not self.ir_pra_cama(dormir=True):
            self.adormecer()

    def cama_k(self):
        return min(2.2, max(0.6, float(self.cfg.get('cama_k', 1.0))))

    def cama_dim(self):
        k = self.cama_k()
        return CAMA_W * k, CAMA_H * k, CAMA_COLCHAO * k

    def alvo_cama(self):
        """(ox, oy) que deixa os pés dele em cima do colchão."""
        pos = self.cfg.get('cama')
        if not pos:
            return None
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        x, y = pos
        cw, _, col = self.cama_dim()
        return x + cw / 2 - (bx + CW * PW / 2), y + col - (by + CH * PH)

    def ir_pra_cama(self, dormir):
        alvo = self.alvo_cama()
        if not alvo:
            if not dormir:
                self.falar('ainda não tenho caminha (botão direito > Caminha)', 3)
            return False
        self.na_cama = False
        x, y = alvo
        dist = ((x - self.ox) ** 2 + (y - self.oy) ** 2) ** 0.5
        if dist < 4:
            self.chegou_na_cama({'dormir': dormir})
            return True
        mons = self.mons_cache()
        longe = dist > 650 or self.monitor_atual(mons) != self.monitor_sob_ponto(mons, x, y)
        self.andando = {'alvo': x, 'alvo_y': y, 'dir': 1 if x >= self.ox else -1, 'cama': True, 'dormir': dormir}
        if longe:
            self.andando['portal'] = True
        self.falar('indo pra caminha…', 2)
        return True

    def chegou_na_cama(self, a):
        self.na_cama = True
        self._dormiu_na_cama = False
        self.pulo = time.time()
        if a.get('dormir'):
            self.adormecer()

    def rotina_cama(self, modo):
        agora = time.time()
        ocioso = agora - self.ultimo_evento
        if self.na_cama:
            if self._sono:
                self._dormiu_na_cama = True
            elif agora - self.espreguica > 1.9 and (self._dormiu_na_cama or ocioso < SONO_FUNDO - 45):
                # acordou (ou você voltou a usar o PC antes de ele dormir): sai da cama
                self.na_cama = False
                self._dormiu_na_cama = False
                self.falar('bom dia!', 2)
                if not self.tela_toda:
                    self.comecar_queda()  # desce da cama de volta pra barra, sem teleporte
            return
        # quase na hora de dormir: vai sozinho pra caminha
        passeio_comum = not self.andando or not any(self.andando.get(k) for k in ('cama', 'portal', 'arco', 'depois'))
        if (self.cfg.get('cama') and not self.fixo and passeio_comum and not self.queda and not self.segurando
                and modo == 'ocioso' and ocioso > SONO_FUNDO - 180 and not self.sobre and not self.aberto
                and not self.escondido and time.time() > getattr(self, '_cama_tentou', 0)):
            self._cama_tentou = time.time() + 20  # se algo atrapalhar o caminho, tenta de novo em 20 s
            self.ir_pra_cama(dormir=False)

    def colocar_cama(self):
        if not self.cfg.get('cama'):
            # aparece perto dele; depois é só arrastar
            bx = LARG - CW * PW - 26
            m = self.monitor_atual(self.mons_cache())
            cw, ch, _ = self.cama_dim()
            x = self.ox + bx - cw - 30
            if x < m[0] + 10:
                x = self.ox + bx + CW * PW + 30
            self.cfg['cama'] = [int(x), int(m[3] - ch)]
            salvar_cfg(self.cfg)
        self.mostrar_cama()
        self.falar('arrasta a caminha pra onde quiser!', 3)

    def tirar_cama(self):
        self.cfg.pop('cama', None)
        salvar_cfg(self.cfg)
        if self.janela_cama:
            self.janela_cama.destroy()
            self.janela_cama = None
        if self.na_cama:
            self.na_cama = False
            self.comecar_queda() if not self.tela_toda else None

    def desenhar_cama(self):
        """A caminha (e, para a galinha, um ninho de palha), no tamanho escolhido."""
        cv = self.cv_cama
        cv.delete('all')

        def r(x, y, w, h, cor):
            cv.create_rectangle(x, y, x + w, y + h, fill=cor, outline=cor)
        if self.sprite['nome'] == 'Galinha':
            palha = ((22, 4, 112, '#D9A441'), (26, 2, 116, '#C98F2B'), (30, 1, 118, '#C98F2B'), (34, 2, 116, '#B57A22'),
                     (38, 6, 108, '#9A651B'), (42, 16, 88, '#7C5014'))
            for y, x, w, cor in palha:
                r(x, y, w, 4, cor)
            for x, y in ((10, 27), (30, 31), (52, 28), (70, 33), (92, 29), (18, 36), (60, 39), (84, 36), (40, 41)):
                r(x, y, 10, 2, '#E3B955')
            for x, y in ((6, 19), (20, 18), (44, 19), (70, 18), (96, 19), (108, 20)):
                r(x, y, 2, 5, '#E3B955')  # palhinhas para fora do ninho
            cv.create_oval(10, 12, 21, 25, fill='#FBF7EF', outline='#E3D6BF')  # um ovinho
            cv.create_oval(98, 12, 109, 25, fill='#F1E3C8', outline='#D9C7A5')
        else:
            madeira, escura = '#8B5A2B', '#5E3A1A'
            r(2, 6, 10, CAMA_H - 8, madeira)            # cabeceira
            r(4, 8, 6, 6, '#A9713A')
            r(CAMA_W - 12, 22, 10, CAMA_H - 24, madeira)  # pé da cama
            r(8, CAMA_COLCHAO, CAMA_W - 16, 8, '#F4F1EA')  # colchão
            r(8, CAMA_COLCHAO + 8, CAMA_W - 16, 8, madeira)
            r(8, CAMA_COLCHAO + 8, CAMA_W - 16, 2, escura)
            r(14, CAMA_COLCHAO - 7, 22, 8, '#FFFFFF')      # travesseiro
            r(14, CAMA_COLCHAO - 1, 22, 2, '#DADADA')
            r(6, CAMA_H - 4, 5, 4, escura)
            r(CAMA_W - 11, CAMA_H - 4, 5, 4, escura)
        k = self.cama_k()
        if k != 1:
            cv.scale('all', 0, 0, k, k)

    def tamanho_cama(self, fator):
        """Aumenta ou diminui a partir do tamanho de agora (None volta ao normal). O chão e o centro ficam no lugar."""
        antigo = self.cama_dim()
        k = 1.0 if fator is None else min(2.2, max(0.6, self.cama_k() * fator))
        self.cfg['cama_k'] = round(k, 3)
        if not self.cfg.get('cama'):
            salvar_cfg(self.cfg)
            self.falar('primeiro coloca a caminha (Jeito dele > Caminha)', 3)
            return
        novo = self.cama_dim()
        x, y = self.cfg['cama']
        self.cfg['cama'] = [int(x + (antigo[0] - novo[0]) / 2), int(y + antigo[1] - novo[1])]
        salvar_cfg(self.cfg)
        self.refazer_cama()
        if self.na_cama:  # ele estava em cima: ajusta os pés no colchão novo
            self.ir_pra_cama(dormir=self._sono)

    def refazer_cama(self):
        """Redesenha a cama (tamanho novo, ou ninho de galinha / cama dos outros)."""
        if not self.janela_cama:
            return
        cw, ch, _ = self.cama_dim()
        self.cv_cama.config(width=cw, height=ch)
        self.desenhar_cama()
        x, y = self.cfg['cama']
        self.janela_cama.geometry(f'{int(cw)}x{int(ch)}+{x}+{y}')

    def mostrar_cama(self):
        pos = self.cfg.get('cama')
        if not pos:
            return
        if self.janela_cama:
            self.janela_cama.geometry(f'+{pos[0]}+{pos[1]}')
            return
        j = tk.Toplevel(self.raiz)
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
        cw, ch, _ = self.cama_dim()
        cv = self.cv_cama = tk.Canvas(j, width=cw, height=ch, bg=fundo, highlightthickness=0, bd=0)
        cv.pack()
        self.desenhar_cama()
        estado = {}

        def pega(ev):
            estado['d'] = (ev.x_root, ev.y_root, *self.cfg['cama'])

        def arrasta(ev):
            if 'd' in estado:
                x0, y0, cx0, cy0 = estado['d']
                nx, ny = cx0 + ev.x_root - x0, cy0 + ev.y_root - y0
                j.geometry(f'+{int(nx)}+{int(ny)}')
                self.cfg['cama'] = [int(nx), int(ny)]

        def solta(ev):
            estado.pop('d', None)
            salvar_cfg(self.cfg)
            self.manter_por_cima()
            if self.na_cama:  # mudou a cama de lugar com ele em cima: ele vai junto
                self.ir_pra_cama(dormir=self._sono)
        menu = tk.Menu(j, tearoff=0)
        estilo_menu(menu)
        menu.add_command(label='Dormir agora', command=self.ir_dormir)
        menu.add_command(label='Aumentar', command=lambda: self.tamanho_cama(1.2))
        menu.add_command(label='Diminuir', command=lambda: self.tamanho_cama(1 / 1.2))
        menu.add_command(label='Tamanho normal', command=lambda: self.tamanho_cama(None))
        menu.add_command(label='Tirar a caminha', command=self.tirar_cama)
        cv.bind('<ButtonPress-1>', pega)
        cv.bind('<B1-Motion>', arrasta)
        cv.bind('<ButtonRelease-1>', solta)
        cv.bind('<Button-3>', lambda e: menu.tk_popup(e.x_root, e.y_root))
        j.geometry(f'+{pos[0]}+{pos[1]}')
        self.janela_cama = j
        self.raiz.after(60, self.manter_por_cima)  # o boneco fica na frente da cama
