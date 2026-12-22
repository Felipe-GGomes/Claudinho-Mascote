"""aparencia: parte do Claudinho (ver claudinho_app/__init__.py)."""
from datetime import datetime
import time
from .config import salvar_cfg
from .constantes import AMARELO, BRANCO_ESTRELA, PH, PW, SONO_FUNDO, VERMELHO
from .sprites import MASCOTES, OLHOS
from .util import CABECAS, PESCOCOS, ROSTOS


class AparenciaMixin:
    def trocar_mascote(self, nome=None):
        """Claudinho <-> Galinha. Sem argumento, alterna (é o que o atalho faz)."""
        ordem = ['claudinho', 'galinha', 'gato']
        if nome is None:
            nome = ordem[(ordem.index(self.cfg.get('mascote', 'claudinho')) + 1) % len(ordem)]
        self.cfg['mascote'] = nome
        salvar_cfg(self.cfg)
        self.sprite = MASCOTES[nome]
        self.var_mascote.set(nome)
        self.falar({'galinha': 'có có! agora sou galinha', 'gato': 'miau! agora sou gato'}.get(nome, 'voltei a ser o Claudinho!'), 2.5)
        self.pulo = time.time()
        self.refazer_cama()  # a galinha dorme em ninho

    def trocar_acessorio(self):
        self.cabeca, self.rosto, self.pescoco = self.var_cabeca.get(), self.var_rosto.get(), self.var_pescoco.get()
        self.salvar_tudo()
        self.desenhar()

    def acessorios(self, x, y, alto):
        """Chapéu e óculos por cima do boneco. Grade de u x u px; (0, 0) é o canto de cima à
        esquerda da cabeça, que tem 12 u de largura."""
        u = PW
        hx = x + 2 * PW
        cabeca = self.chapeu_atual()

        def q(c0, r0, w, h, cor):  # colunas e linhas da grade
            self.ret(hx + c0 * u, y + r0 * u, w * u, h * u, cor)
        if cabeca == 'mago':
            roxo, escuro = '#5B3FA8', '#3F2A7A'
            q(-1, -1, 14, 1, escuro)
            for i, (c0, w) in enumerate([(1, 10), (2, 8), (2, 8), (3, 6), (3, 6), (4, 4), (5, 3), (6, 2), (7, 2), (8, 1)]):
                q(c0, -2 - i, w, 1, roxo)
            q(4, -4, 1, 1, AMARELO)
            q(7, -6, 1, 1, AMARELO)
            q(3, -2, 1, 1, BRANCO_ESTRELA)
            q(9, -12, 1, 1, AMARELO)
        elif cabeca == 'cartola':
            preto = '#1E1E22'
            q(0, -1, 12, 1, preto)
            q(2, -8, 8, 7, preto)
            q(2, -3, 8, 1, VERMELHO)
            q(3, -8, 1, 4, '#3A3A40')
        elif cabeca == 'bone':
            azul, aba = '#3A6FD8', '#2B55AA'
            q(1, -1, 10, 1, azul)
            q(2, -3, 8, 2, azul)
            q(4, -4, 4, 1, azul)
            q(10, -1, 5, 1, aba)
            q(5, -5, 2, 1, BRANCO_ESTRELA)
        elif cabeca == 'coroa':
            q(1, -2, 10, 2, AMARELO)
            q(1, -1, 10, 1, '#C99A2E')
            for c0 in (1, 5, 6, 10):
                q(c0, -4, 1, 2, AMARELO)
            q(5, -5, 2, 1, VERMELHO)
        elif cabeca in ('natal', 'touca'):
            corpo, borda, pompom = ('#D63B3B', '#FFFFFF', '#FFFFFF') if cabeca == 'natal' else ('#3F5FC4', '#C9D6FF', '#FFE27A')
            for c0, r0, w in ((1, -3, 10), (2, -4, 9), (3, -5, 7), (5, -6, 5), (8, -7, 3), (10, -6, 2), (11, -5, 2)):
                q(c0, r0, w, 1, corpo)
            if cabeca == 'touca':
                for c0, r0 in ((3, -4), (7, -3), (6, -5), (9, -7)):
                    q(c0, r0, 1, 1, '#FFE27A')
            q(-1, -2, 14, 2, borda)
            q(12, -5, 2, 2, pompom)
        elif cabeca == 'festa':
            listras = ('#FF6F91', '#FFE27A')
            for i, (c0, w) in enumerate(((2, 8), (3, 6), (3, 6), (4, 4), (4, 4), (5, 2), (5, 2))):
                q(c0, -1 - i, w, 1, listras[i % 2])
            q(4, -9, 4, 2, '#7FB8E8')
            q(5, -10, 2, 1, '#7FB8E8')
        elif cabeca == 'fone':
            escuro = '#2D2D33'
            q(0, -2, 12, 1, escuro)
            q(-1, -1, 1, 2, escuro)
            q(12, -1, 1, 2, escuro)
            q(-2, 1, 2, 5, escuro)
            q(12, 1, 2, 5, escuro)
            q(-2, 2, 1, 3, VERMELHO)
            q(13, 2, 1, 3, VERMELHO)
        elif cabeca == 'obra':
            amarelo, sombra = '#F2B705', '#C99400'
            q(-1, -1, 14, 1, sombra)
            q(1, -2, 10, 1, amarelo)
            q(2, -3, 8, 1, amarelo)
            q(3, -4, 6, 1, amarelo)
            q(5, -4, 2, 3, sombra)
        elif cabeca == 'pirata':
            preto = '#1C1C1C'
            q(-1, -2, 14, 2, preto)
            q(1, -4, 10, 2, preto)
            q(3, -5, 6, 1, preto)
            q(5, -4, 2, 1, '#F2F2F2')
            q(4, -3, 1, 1, '#F2F2F2')
            q(7, -3, 1, 1, '#F2F2F2')
        elif cabeca == 'flor':
            q(0, -1, 12, 1, '#3E8E41')
            for c0, petala in ((0, '#F48FB1'), (4.5, '#FFFFFF'), (9, '#B388FF')):
                q(c0, -3, 3, 1, petala)
                q(c0 + 1, -4, 1, 3, petala)
                q(c0 + 1, -3, 1, 1, AMARELO)
        elif cabeca == 'boina':
            boina = '#2C3E50'
            q(0, -1, 12, 1, '#1F2D3A')
            q(-1, -2, 12, 1, boina)
            q(0, -3, 10, 1, boina)
            q(5, -4, 1, 1, boina)
        if self.rosto in ('oculos', 'escuros'):
            moldura = '#141414'
            t = 2
            caixas = []
            for ex, ey in OLHOS:
                x0, x1 = x + (ex - 1) * PW, x + (ex + 2) * PW
                y0, y1 = y + ey * alto - alto * 0.25, y + (ey + 1) * alto + alto * 0.25
                caixas.append((x0, x1, y0, y1))
                if self.rosto == 'escuros':
                    self.ret(x0, y0, x1 - x0, y1 - y0, moldura)
                    self.ret(x0 + t + 1, y0 + t + 1, 3, 3, '#5A5A5A')
                else:
                    self.ret(x0, y0, x1 - x0, t, moldura)
                    self.ret(x0, y1 - t, x1 - x0, t, moldura)
                    self.ret(x0, y0, t, y1 - y0, moldura)
                    self.ret(x1 - t, y0, t, y1 - y0, moldura)
            (a0, a1, ay0, ay1), (b0, b1, by0, by1) = caixas
            meio = (ay0 + ay1) / 2
            self.ret(a1, meio - 1, b0 - a1, t, moldura)  # ponte
            self.ret(x + 2 * PW, meio - 1, a0 - (x + 2 * PW), t, moldura)  # hastes
            self.ret(b1, meio - 1, x + 14 * PW - b1, t, moldura)
        elif self.rosto == 'nerd':
            moldura, t = '#141414', 3
            caixas = []
            for ex, ey in OLHOS:
                x0, x1 = x + (ex - 1.4) * PW, x + (ex + 2.4) * PW
                y0, y1 = y + ey * alto - alto * 0.35, y + (ey + 1) * alto + alto * 0.35
                caixas.append((x0, x1))
                self.ret(x0, y0, x1 - x0, t, moldura)
                self.ret(x0, y1 - t, x1 - x0, t, moldura)
                self.ret(x0, y0, t, y1 - y0, moldura)
                self.ret(x1 - t, y0, t, y1 - y0, moldura)
            meio = y + 1.5 * alto
            self.ret(caixas[0][1], meio - 2, caixas[1][0] - caixas[0][1], 3, moldura)
            self.ret((caixas[0][1] + caixas[1][0]) / 2 - 3, meio - 4, 6, 7, '#F5F5F5')  # a fita
        elif self.rosto == 'monoculo':
            ex, ey = OLHOS[1]
            cx, cy, r = x + (ex + 0.5) * PW, y + (ey + 0.5) * alto, max(7, alto * 0.75)
            self.tela.create_oval(round(cx - r), round(cy - r), round(cx + r), round(cy + r), outline='#D4A82A', width=2)
            self.tela.create_line(round(cx), round(cy + r), round(cx + 4), round(y + 3.6 * alto), fill='#D4A82A', width=1)
        elif self.rosto == 'bigode':
            cor = '#3B2416'
            by0 = y + 2.15 * alto
            self.ret(hx + 3.5 * u, by0, 5 * u, max(3, alto * 0.35), cor)
            self.ret(hx + 2.5 * u, by0 + 2, u, max(3, alto * 0.35), cor)
            self.ret(hx + 8.5 * u, by0 + 2, u, max(3, alto * 0.35), cor)
            self.ret(hx + 2 * u, by0 - 1, u * 0.6, 3, cor)
            self.ret(hx + 9.4 * u, by0 - 1, u * 0.6, 3, cor)
        elif self.rosto == 'mascara':
            cor = '#1F2A60'
            top, base = y + alto * 0.55, y + alto * 2.45
            buracos = [(x + (ex - 1) * PW, x + (ex + 2) * PW) for ex, ey in OLHOS]
            iy0, iy1 = y + alto * 0.85, y + alto * 2.15
            esq, dire = x + 2 * PW - u, x + 14 * PW + u
            self.ret(esq, top, dire - esq, iy0 - top, cor)
            self.ret(esq, iy1, dire - esq, base - iy1, cor)
            for a0, a1 in ((esq, buracos[0][0]), (buracos[0][1], buracos[1][0]), (buracos[1][1], dire)):
                self.ret(a0, iy0, a1 - a0, iy1 - iy0, cor)
            self.ret(esq - 2 * u, top + 2, 2 * u, 3, cor)  # pontas do nó
            self.ret(esq - 3 * u, top + 6, 2 * u, 3, cor)
        self.pescoco_desenho(x, y, alto)

    def pescoco_desenho(self, x, y, alto):
        u = PW
        hx = x + 2 * PW
        cx = hx + 6 * u
        if self.pescoco == 'gravata':
            cy = y + 3.45 * alto
            cor, sombra = '#C0392B', '#8E2A20'
            self.ret(cx - 11, cy - 5, 8, 10, cor)
            self.ret(cx + 3, cy - 5, 8, 10, cor)
            self.ret(cx - 11, cy - 5, 2, 10, sombra)
            self.ret(cx + 9, cy - 5, 2, 10, sombra)
            self.ret(cx - 3, cy - 3, 6, 6, sombra)
        elif self.pescoco == 'cachecol':
            topo, alt = y + 2.65 * alto, max(5, alto * 0.75)
            for i in range(14):
                self.ret(hx + (i - 1) * u, topo, u, alt, '#D64541' if (i // 2) % 2 == 0 else '#F2F2F2')
            for i in range(3):
                self.ret(hx + 8 * u, topo + alt + i * (alto * 0.45), 2 * u, alto * 0.45, '#D64541' if i % 2 == 0 else '#F2F2F2')
            self.ret(hx + 8 * u, topo + alt + 3 * alto * 0.45, 2, 3, '#D64541')
            self.ret(hx + 9.5 * u, topo + alt + 3 * alto * 0.45, 2, 3, '#D64541')
        elif self.pescoco == 'cracha':
            # crachá preso no peito com uma presilha, letrinhas "QA" em pixel (escala junto)
            azul, k = '#2B55AA', alto / PH
            cw, ch = 17 * k, 13 * k
            x0, y0 = cx - cw / 2 + 3 * k, y + 4 * alto - ch - 1 * k
            self.ret(x0 - 1, y0 - 1, cw + 2, ch + 2, '#9A5A40')  # sombrinha no corpo
            self.ret(x0, y0, cw, ch, '#FFFFFF')
            self.ret(x0, y0, cw, 3 * k, azul)
            self.ret(x0 + cw / 2 - 3 * k, y0 - 3 * k, 6 * k, 4 * k, '#C9CDD3')  # presilha
            self.ret(x0 + cw / 2 - 1.5 * k, y0 - 2 * k, 3 * k, 1.5 * k, '#8E949C')
            letras = {'Q': ('0110', '1001', '1001', '1011', '0111'), 'A': ('010', '101', '111', '101', '101')}
            pz = 1.6 * k
            lx = x0 + (cw - 8 * pz) / 2
            for letra in 'QA':
                for r, linha in enumerate(letras[letra]):
                    for col, bit in enumerate(linha):
                        if bit == '1':  # sem contorno: pixel tão pequeno com contorno vira borrão
                            px0, py0 = lx + col * pz, y0 + 3.9 * k + r * pz
                            self.tela.create_rectangle(px0, py0, px0 + pz, py0 + pz, fill='#1A1A1A', outline='')
                lx += (len(letras[letra][0]) + 1) * pz

    def chapeu_atual(self):
        """O chapéu que aparece agora: touca para dormir à noite, chapéu de festa no aniversário,
        gorro em dezembro (se você não escolheu outro), senão o escolhido."""
        hora = time.localtime().tm_hour
        if self._sono and self.cfg.get('pijama', True) and (hora >= 22 or hora < 7):
            return 'touca'
        if self.cfg.get('sazonal', True):
            if self.cfg.get('aniversario') == time.strftime('%d/%m'):
                return 'festa'
            if time.localtime().tm_mon == 12 and self.cabeca == 'nenhum':
                return 'natal'
        return self.cabeca

    def salvar_tudo(self):
        self.cfg.update({'cabeca': self.cabeca, 'rosto': self.rosto, 'pescoco': self.pescoco,
                         'sazonal': self.var_sazonal.get(), 'pijama': self.var_pijama.get()})
        salvar_cfg(self.cfg)

    def sortear_visual(self):
        import random
        self.var_cabeca.set(random.choice([c for c, _ in CABECAS if c != 'nenhum']))
        self.var_rosto.set(random.choice([c for c, _ in ROSTOS]))
        self.var_pescoco.set(random.choice([c for c, _ in PESCOCOS]))
        self.trocar_acessorio()
        self.pulo = time.time()
        self.falar(random.choice(['visual novo!', 'que tal?', 'tô na moda']), 2)

    def pedir_aniversario(self):
        from tkinter import simpledialog
        atual = self.cfg.get('aniversario', '')
        r = simpledialog.askstring('Claudinho', 'Seu aniversário (DD/MM):', initialvalue=atual, parent=self.raiz)
        if r is None:
            return
        r = r.strip()
        try:
            d, m = (int(x) for x in r.split('/'))
            datetime(2000, m, d)
            self.cfg['aniversario'] = f'{d:02d}/{m:02d}'
            salvar_cfg(self.cfg)
            self.falar('anotado!', 2)
        except (ValueError, TypeError):
            self.falar('não entendi a data (use DD/MM)', 3)

    def mudar_tamanho(self, f):
        f = round(min(1.6, max(0.5, f)), 2)
        if f == self.escala:
            return
        self.escala = f
        self.var_tamanho.set(f)
        self.cfg['tamanho'] = f
        salvar_cfg(self.cfg)
        self.falar(f'{round(f * 100)}%', 1.2)
        self.desenhar()

    def dar_biscoito(self):
        import random
        self.biscoito = time.time()
        self.ultimo_evento = max(self.ultimo_evento, time.time() - SONO_FUNDO + 60)
        self.raiz.after(900, lambda: self.falar(random.choice(['nham nham!', 'hmm, biscoito!', 'obrigado!']), 2.5))
        self.cfg['biscoitos'] = self.cfg.get('biscoitos', 0) + 1
        salvar_cfg(self.cfg)
