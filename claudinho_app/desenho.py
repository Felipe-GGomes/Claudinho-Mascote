"""desenho: parte do Claudinho (ver claudinho_app/__init__.py)."""
import time
import tkinter as tk
from .constantes import ALT, AMARELO, AZUL, BRANCO_ESTRELA, ESCURO, FOGO, FOGO_AGENTES, FOGO_MIN, FONTE, LARANJA, LARG, OLHO, PH, PW, SONO_FUNDO, VERDE, VERMELHO
from .sprites import CH, CW, OLHOS
from .tema import APAGADO, TEXTO
from .util import agora_ms


class DesenhoMixin:
    # desenho -------------------------------------------------------------------
    def desenhar(self):
        c = self.tela
        c.delete('all')
        agora = agora_ms()
        vivas = self.estado.vivas(agora)
        modo = vivas[0].modo_atual(agora) if vivas else 'ocioso'
        sono = self.dormindo_agora(modo)
        self._sono = sono
        self._deitado = False  # o boneco avisa se de fato deitou (cobertor e ninho só aparecem aí)
        self._livro = (modo == 'trabalhando' and vivas and vivas[0].desde and agora - vivas[0].desde > 5 * 60_000
                       and int(time.time() / 20) % 2 == 1)
        quieto = modo == 'ocioso' and not (self.aberto or self.sobre or self.andando or time.time() < self.fala_ate
                                           or self.animando() or self.timer)
        alfa = (0.4 if sono else 0.55) if quieto else 1.0
        if alfa != getattr(self, '_alfa', None):  # só mexe na janela quando a transparência muda
            self._alfa = alfa
            self.raiz.attributes('-alpha', alfa)

        bx = LARG - CW * PW - 26  # sobra à direita para o "!"
        by = ALT - CH * PH - 12
        agentes = len(vivas[0].agentes) if vivas and modo == 'trabalhando' else 0
        n_atencao = sum(1 for s in vivas if s.modo_atual(agora) == 'atencao')
        self.boneco(bx, by, modo, agentes, n_atencao, sono, self.em_chamas(vivas, agora))
        self.desenhar_portal(bx, by)
        if self.na_cama and self._deitado:  # cobertorzinho (galinha: a palha do ninho); só se ele está mesmo deitado
            ct = by + CH * PH - 2.2 * PH * 0.55
            if self.sprite['nome'] == 'Galinha':
                self.ret(bx - 4, ct + 2, CW * PW + 8, CH * PH - (ct - by) - 1, '#C98F2B')
                self.ret(bx - 4, ct, CW * PW + 8, 4, '#D9A441')
                for i, (dx_, dy_) in enumerate(((6, 5), (22, 7), (41, 4), (58, 8), (73, 5), (86, 7))):
                    self.ret(bx - 2 + dx_, ct + dy_, 9, 2, '#9A651B')
                    self.ret(bx + dx_ + 3, ct - 3 + (i % 2) * 2, 2, 5, '#E3B955')
            else:
                self.ret(bx - 2, ct, CW * PW + 4, CH * PH - (ct - by) + 1, '#5B7BD5')
                self.ret(bx - 2, ct, CW * PW + 4, 3, '#8FA8EE')
        # tamanho: desenha no normal e escala tudo a partir dos pés (o balão vem depois, sem escala)
        f = self.escala
        # grande demais: puxa para a esquerda para o chapéu e o "!" não cortarem na borda da janela
        self._desloc = max(0.0, (CW * PW / 2 + 22) * f - (LARG - bx - CW * PW / 2))
        if f != 1:
            c.scale('all', bx + CW * PW / 2, by + CH * PH, f, f)
        if self._desloc:
            c.move('all', -self._desloc, 0)

        # balão só sob demanda: mouse por cima (resumo), clique (lista) ou a frase do clique duplo
        if self.aberto:
            linhas = (self.lista(vivas, agora) + self.linhas_timer() + self.linhas_desktop(True)
                      + self.linhas_consumo(True) + self.linhas_jira(True) + self.linhas_basquete(True) + self.linhas_pc())
        elif self.sobre:
            extra = (self.linhas_timer() + self.linhas_desktop() + self.linhas_consumo() + self.linhas_jira()
                     + self.linhas_basquete())
            linhas = (self.resumo(vivas, agora) or ([] if extra else [('Nenhuma sessão ativa', APAGADO, False)])) + extra
        elif time.time() < self.fala_ate and not self.menu_aberto:
            linhas = [(self.fala_txt, TEXTO, False)]
        else:
            linhas = []
        self.ajustar_tamanho(bool(linhas))
        if linhas:
            self.balao(bx + CW * PW / 2 * (1 - self.escala) - self._desloc - 10, ALT - 12, linhas, modo)

    def em_chamas(self, vivas, agora):
        """Trabalhando pesado: a vez mais longa passou de 20 min, ou há 3+ especialistas ao mesmo
        tempo somando todas as sessões (o orquestrador da NATTO despachando a equipe)."""
        trabalhando = [s for s in vivas if s.modo_atual(agora) == 'trabalhando']
        if not trabalhando or vivas[0].modo_atual(agora) != 'trabalhando':
            return False
        if sum(len(s.agentes) for s in trabalhando) >= FOGO_AGENTES:
            return True
        return any(s.desde and agora - s.desde >= FOGO_MIN for s in trabalhando)

    def ret(self, x, y, w, h, cor):
        self.tela.create_rectangle(round(x), round(y), round(x + w), round(y + h), fill=cor, outline=cor)

    def clawd(self, x, y, olhar=(0, 0), fechado=False, braco=(0, 0), pernas=(0, 0, 0, 0), polegar=False, alto=PH,
              apertado=False, pendurado=None):
        """Desenha o Clawd com o canto de cima à esquerda em (x, y). braco: quantos pixels cada braço
        sobe (esquerdo, direito); pernas: quanto cada perna levanta, em pontos de tela; alto: altura
        de cada pixel (menor que PH = achatado, deitado). apertado: olhos ">  <" (segurado pelo
        mouse); pendurado: fase do balanço das pernas compridas, penduradas no ar."""
        import math
        PH = alto

        m = self.sprite
        if m.get('bate_asas') and pendurado is not None:  # voando: a galinha bate as asas
            bate = 1 + abs(math.sin(pendurado * 1.3)) * 1.6
            braco = (bate, bate)

        def p(px, py, dy=0, dx=0, cor=None):
            self.ret(x + px * PW + dx, y + py * PH + dy, PW, PH, cor or m['cor'])
        for px, py in m['corpo']:
            p(px, py, cor=m['cores'].get((px, py)))
        for px, py in m['bracos']:
            p(px, py - (braco[0] if px < 8 else braco[1]), cor=m['cor_bracos'])
        if polegar and m['bracos']:  # joinha: um pixel em pé em cima do braço direito erguido
            p(15, 2 - braco[1] - 1, cor=m['cor_bracos'])
        for ex_, ey_, cor_, balanca in m.get('extras', ()):  # rabo
            p(ex_, ey_, math.sin(time.time() * 3) * PH * 0.35 if balanca else 0, cor=cor_)
        for i, (px, py) in enumerate(m['pernas']):
            if pendurado is None:
                lev = pernas[i] if i < len(pernas) else 0
                if m.get('patas_braco') and i < 2 and not any(pernas):  # gato: "acena" com as patas da frente
                    lev += braco[0 if px < 8 else 1] * PH * 0.8
                p(px, py, -lev, cor=m['cor_pernas'])
            else:
                # pernas compridas balançando, cada uma num ritmo (esperneando no ar)
                ginga = math.sin(pendurado + i * 1.7) * 2
                p(px, py, 0, ginga * 0.5, cor=m['cor_pernas'])
                p(px, py + 1, 0, ginga, cor=m['cor_pernas'])
        for ex, ey in OLHOS:
            p(ex, ey)  # tapa o buraco do olho e corta de novo para onde ele olha
            ox, oy = ex + olhar[0], ey + olhar[1]
            if apertado:
                # ">" no olho esquerdo e "<" no direito: três tracinhos em cada
                ox0, oy0 = x + ox * PW, y + oy * PH
                ponta, costas = (PW - 2, 0) if ex < 8 else (0, PW - 2)
                self.ret(ox0 + costas, oy0 + PH * 0.05, 2, PH * 0.3, OLHO)
                self.ret(ox0 + ponta, oy0 + PH * 0.35, 2, PH * 0.3, OLHO)
                self.ret(ox0 + costas, oy0 + PH * 0.65, 2, PH * 0.3, OLHO)
            elif fechado:
                self.ret(x + ox * PW, y + oy * PH + PH * 0.42, PW, max(2, PH * 0.16), OLHO)
            else:
                fr = m.get('olho_alto', 1.0)  # olho menor nos bichinhos claros (o do Clawd é o pixel inteiro)
                self.ret(x + ox * PW, y + oy * PH + PH * (1 - fr) / 2, PW, PH * fr, OLHO)
        self.acessorios(x, y, PH)

    def boneco(self, x0, y0, modo, agentes, n_atencao, sono_fundo=False, fogo=False):
        """Só o Clawd: o estado está no jeito de mexer, nos olhos, nos braços e em poucos pixels em volta."""
        import math
        import random
        t = time.time()
        if t > self.prox_pisca:
            self.pisca_ate = t + 0.13
            self.prox_pisca = t + 2.5 + random.random() * 4
        piscando = t < self.pisca_ate
        W = CW * PW

        dy, olhar, braco, pernas, polegar = 0.0, (0, 0), (0, 0), (0, 0, 0, 0), False
        if modo == 'trabalhando':
            # concentrado: quase parado, olhos lendo a tela de um lado para o outro,
            # mãos tocando o teclado de leve, uma de cada vez
            dy = -abs(math.sin(t * 2)) * 0.8
            olhar = ([0, 1, 1, 0, -1, -1][int(t * 2.5) % 6], 0)
            toque = 0.3 if int(t * 5) % 2 else 0
            braco = (toque, 0.3 - toque)
        elif modo == 'atencao':
            dy = math.sin(t * 6) * 2.5
            braco = (0, 1 + int(t * 4) % 2)
        elif modo == 'suavez':
            dy = math.sin(t * 1.6) * 1.5
            braco, polegar = (0, 1), True
        elif modo == 'erro':
            # tonto: balança de um lado para o outro, olhos rodando, braços caídos
            dy = 2
            x0 = x0 + math.sin(t * 3) * 4
            olhar = [(-1, 0), (0, -1), (1, 0), (0, 0)][int(t * 6) % 4]
            braco = (-0.5, -0.5)
        elif modo == 'compactando':
            # se espreguiçando: os dois braços sobem e descem devagar, olhos apertados
            estica = 1 + (math.sin(t * 1.8) > 0)
            braco = (estica, estica)
            dy = -estica
        else:
            dy = 4 + math.sin(t * 0.9) * 1.5
        # olhos seguem o mouse quando ele está à toa
        if modo in ('suavez', 'ocioso') or self.sobre:
            try:
                centro = self.raiz.winfo_rootx() + x0 + W / 2
                olhar = (max(-1, min(1, round((self.raiz.winfo_pointerx() - centro) / 160))), 0)
            except tk.TclError:
                pass
        # fixado aqui: os olhos acompanham o mouse por toda a tela, também para cima e para baixo
        seguindo = False
        if (self.fixo and not self.andando and not self.segurando and not self.queda and not (sono_fundo and not self.sobre)
                and modo in ('ocioso', 'suavez', 'trabalhando', 'atencao')):
            try:
                dx = self.raiz.winfo_pointerx() - (self.raiz.winfo_rootx() + x0 + W / 2)
                dy_ = self.raiz.winfo_pointery() - (self.raiz.winfo_rooty() + y0 + CH * PH * 0.35)
                vy = 0 if abs(dy_) < 60 else (1 if dy_ > 0 else -1)
                if self.sprite['nome'] != 'Claudinho':
                    vy = max(0, vy)  # a crista e as orelhas ficam em cima: o olho só desce
                olhar = (0 if abs(dx) < 70 else (1 if dx > 0 else -1), vy)
                seguindo = True
            except tk.TclError:
                pass
        # mouse por cima: ele acena (a não ser que já esteja com o braço ocupado)
        if self.sobre and modo in ('ocioso', 'trabalhando'):
            braco = (braco[0], 1 + int(t * 5) % 2)
        # pulo de quando termina
        dt = t - self.pulo
        if 0 <= dt < 0.6:
            dy -= 16 * math.sin(math.pi * dt / 0.6)
        fechado = (modo in ('ocioso', 'compactando') and not self.sobre and not seguindo) or piscando
        if self.andando:
            # andando: pernas alternando (duas sobem, duas descem), quicando, olhando para onde vai
            fase = int(t * 7) % 2
            pernas = (3, 0, 3, 0) if fase else (0, 3, 0, 3)
            braco = (0.4, 0) if fase else (0, 0.4)
            dy = -abs(math.sin(t * 7 * math.pi / 2)) * 1.5
            olhar = (self.andando['dir'], 0)
            polegar = False
            fechado = piscando
        tonto = t < self.tonto_ate
        if self.queda and not self.segurando:
            # voando / caindo: braços para cima, pernas balançando, olhos apertados
            self.clawd(x0, y0, (0, 0), False, (2, 2), pernas, False, PH, apertado=True, pendurado=t * 12)
            return
        # tropeção no meio do passeio: cai sentado, levanta uma poeirinha
        tr = t - self.tropeco
        if 0 <= tr < 1.3 and not self.segurando:
            k = max(0.0, 1 - tr / 1.3)
            self.clawd(x0 + math.sin(tr * 30) * 2 * k, y0 + 4 * k, (0, 1), tr < 0.5, (-0.5, -0.5), (0, 0, 0, 0))
            for i in range(5):
                f = min(1.0, tr / 0.9)
                px = x0 + W / 2 + (i - 2) * 9 * (0.4 + f)
                self.ret(px, y0 + CH * PH - 6 - f * 8 - (i % 2) * 3, 3, 3, '#B8B8B8')
            return

        if self.segurando or tonto:
            # no colo do mouse: braços para cima, pernas penduradas esperneando, olhos ">  <".
            # Sacudido rápido (ou logo depois): estrelinhas girando e olhos rodando, tonto.
            if self.segurando:
                self.clawd(x0, y0 - 6, olhar, False, (2, 2), pernas, False, PH,
                           apertado=not tonto, pendurado=t * 9)
            else:
                self.clawd(x0 + math.sin(t * 3) * 4, y0 + 2, olhar, False, (-0.5, -0.5), pernas)
            if tonto:
                # os olhos rodando por cima do desenho (tapa e corta de novo)
                rodar = [(-1, 0), (0, -1), (1, 0), (0, 0)][int(t * 8) % 4]
                bx0 = x0 if self.segurando else x0 + math.sin(t * 3) * 4
                by0 = y0 - 6 if self.segurando else y0 + 2
                for ex, ey in OLHOS:
                    self.ret(bx0 + ex * PW - PW, by0 + ey * PH - PH * 0.2, PW * 3, PH * 1.4, self.sprite['cor'])
                    self.ret(bx0 + (ex + rodar[0] * 0.4) * PW, by0 + (ey + rodar[1] * 0.3) * PH, PW, PH, OLHO)
                for i in range(3):
                    a = t * 5 + i * 2 * math.pi / 3
                    cx, cy = bx0 + W / 2 + math.cos(a) * W * 0.45, by0 - 9 + math.sin(a) * 5
                    self.ret(cx - 2, cy - 2, 4, 4, AMARELO if i else BRANCO_ESTRELA)
            return

        fech = t - self.fechando if self.fechando else 99
        if modo == 'suavez' and fech < 1.0 and not self.sobre:
            # acabou: olha para baixo e fecha o notebook; depois pula com o joinha ("ufa! acabei!")
            self.clawd(x0, y0, (0, 0.3), False, (0.3, 0.3), pernas)
            f = min(1.0, fech / 0.75)
            lx, ly, lw, lh = x0 + 1 * PW, y0 + 2.5 * PH, 14 * PW, 3 * PH
            tampa = lh * (1 - f)
            if tampa > 1:
                self.ret(lx, ly + lh - tampa, lw, tampa, '#4A5059')
                self.ret(lx, ly + lh - tampa, lw, 2, '#9FD3FF')
            self.ret(lx - 4, ly + lh - (3 if f >= 1 else 0), lw + 8, 3 if f < 1 else 6, '#2E3238')
            return

        if sono_fundo and not self.sobre:
            # dormindo de verdade: achatado no chão, respirando devagar, "Z" grande subindo
            self._deitado = True
            alto = PH * 0.55 + math.sin(t * 1.2) * 0.6
            y = y0 + CH * PH - CH * alto
            self.clawd(x0, y, (0, 0), True, (-0.3, -0.3), pernas, False, alto)
            for k in range(2):
                f = (t * 0.25 + k / 2) % 1
                if f < 0.85:
                    self.tela.create_text(x0 + W + 4 + f * 10, y - 4 - f * 22, text='Z' if k else 'z', fill=APAGADO,
                                          font=(FONTE, 11 if k else 9, 'bold'))
            return

        # alarme do lembrete: acena com os dois braços, "!" piscando
        alerta = t < self.alerta_ate
        if alerta:
            dy = math.sin(t * 6) * 2.5
            braco = (1 + int(t * 4) % 2, 1 + (int(t * 4) + 1) % 2)
            fechado = False
        livre_anim = modo == 'ocioso' and not self.sobre and not self.andando and not alerta
        cafe = livre_anim and t < self.cafe_ate
        gole = cafe and (self.cafe_ate - t) % 4 < 1.5
        if cafe:
            braco = (braco[0], 1.6 if gole else 0.7)
            fechado = gole or piscando
        # lendo um livro no lugar do notebook (trabalho comprido)
        if modo == 'trabalhando' and getattr(self, '_livro', False) and not self.sobre:
            olhar, braco = (0, 0.3), (0.6, 0.6)
        # espreguiçando ao acordar
        esp = t - self.espreguica
        if 0 <= esp < 1.8:
            k = math.sin(math.pi * esp / 1.8)
            braco, dy, fechado = (2.6 * k, 2.6 * k), dy - 4 * k, True
        # bocejo nos últimos segundos antes de dormir
        falta = SONO_FUNDO - (t - self.ultimo_evento)
        bocejo = livre_anim and 0 < falta < 7
        if bocejo:
            fechado, braco = True, (0, 1.2)
        # carinho: olhinhos fechados de felicidade, balançando
        carinho = t < self.carinho_ate
        if carinho:
            fechado = True
            dy -= abs(math.sin(t * 8)) * 2
        # biscoito: cai do céu, ele pega e come
        bis = t - self.biscoito
        comendo = 0.8 <= bis < 3.6
        if 0 <= bis < 3.6:
            braco = (braco[0], 1.4)
            if comendo:
                fechado = int(t * 6) % 2 == 0
        y = y0 + dy
        self.clawd(x0, y, olhar, fechado, braco, pernas, polegar)
        if cafe:
            mx, my = x0 + 15 * PW + 1, y + (2 - braco[1]) * PH - 4
            self.ret(mx, my, 9, 10, '#EDEDED')
            self.ret(mx + 1, my + 1, 7, 2, '#6B3F22')
            self.ret(mx + 9, my + 2, 3, 2, '#EDEDED')
            self.ret(mx + 11, my + 2, 2, 5, '#EDEDED')
            self.ret(mx + 9, my + 6, 3, 2, '#EDEDED')
            for i in range(3):
                f = (t * 0.8 + i / 3) % 1
                self.ret(mx + 3 + math.sin(t * 4 + i * 2) * 2, my - 3 - f * 14, 2, 3, '#CFCFCF' if f < 0.7 else '#9E9E9E')
        if bocejo:
            k = min(1.0, (7 - falta) / 2) if falta > 5 else min(1.0, falta / 2)
            self.ret(x0 + 7 * PW, y + 2.1 * PH, 2 * PW, max(2, PH * 1.1 * k), '#5A1E14')
        if carinho:
            for i in range(3):
                f = (t * 0.7 + i / 3) % 1
                lado = (-14, W + 6, W / 2 - 3)[i]
                hx0, hy0 = x0 + lado + math.sin(t * 3 + i) * 3, y + 6 - f * 40 - (30 if i == 2 else 0)
                cor = '#FF6F91' if f < 0.75 else '#FFB3C6'
                for cx, cy, w in ((0, 0, 3), (4, 0, 3), (0, 2, 7), (1, 4, 5), (2, 6, 3)):
                    self.ret(hx0 + cx, hy0 + cy, w, 2, cor)
        if 0 <= bis < 3.6:
            mx, my = x0 + 15 * PW, y + (2 - 1.4) * PH - 2
            if bis < 0.8:
                f = bis / 0.8
                my = (y - 70) + (my - (y - 70)) * f * f
            tam = 10 if bis < 1.4 else 8 if bis < 2.2 else 5 if bis < 3.0 else 2
            self.ret(mx, my, tam, tam, '#C68B4E')
            if tam >= 5:
                self.ret(mx + 2, my + 2, 2, 2, '#5A3A1E')
                self.ret(mx + tam - 4, my + tam - 3, 2, 2, '#5A3A1E')
            if comendo:
                for i in range(3):
                    f = ((t - self.biscoito) * 1.5 + i / 3) % 1
                    self.ret(mx - 2 + i * 4, my + tam + f * 16, 2, 2, '#C68B4E')
        if alerta and int(t * 3) % 2:
            self.ret(x0 + W + 6, y - 6, 4, 13, AMARELO)
            self.ret(x0 + W + 6, y + 10, 4, 4, AMARELO)
        # confete de comemoração
        cf = t - self.confete
        if 0 <= cf < 3.2:
            cores = (AMARELO, VERMELHO, AZUL, VERDE, '#FF6F91', '#B388FF')
            for i in range(26):
                sx = math.sin(i * 12.9898) * 43758.5453 % 1
                sv = math.sin(i * 78.233) * 12345.678 % 1
                px = x0 + W / 2 + (sx - 0.5) * W * 2.2 + math.sin(cf * 5 + i) * 4
                py = y0 - 70 - sv * 40 + cf * (60 + sv * 50)
                if py < y0 + CH * PH:
                    self.ret(px, py, 4, 3 if (i + int(cf * 8)) % 2 else 4, cores[i % len(cores)])

        if modo == 'compactando':
            # gotinhas de suor caindo dos lados da cabeça
            for i, lado in enumerate((-1, 1)):
                f = (t * 1.2 + i / 2) % 1
                gx = x0 + W / 2 + lado * (W / 2 + 4)
                self.ret(gx - 2, y + f * 18, 4, 6, AZUL)
        elif modo == 'erro':
            # estrelinhas girando em volta da cabeça
            for i in range(3):
                a = t * 4 + i * 2 * math.pi / 3
                cx, cy = x0 + W / 2 + math.cos(a) * W * 0.45, y - 8 + math.sin(a) * 5
                self.ret(cx - 2, cy - 2, 4, 4, AMARELO if i else BRANCO_ESTRELA)
        elif modo == 'atencao' and int(t * 3) % 2:
            # "!" ao lado, piscando
            self.ret(x0 + W + 6, y - 6, 4, 13, AMARELO)
            self.ret(x0 + W + 6, y + 10, 4, 4, AMARELO)
        elif modo == 'trabalhando' and getattr(self, '_livro', False) and not self.sobre:
            # trabalho comprido: alterna o notebook com um livrinho aberto, virando a página
            lx, ly, lw, lh = x0 + 3 * PW, y0 + 2.6 * PH, 10 * PW, 2.4 * PH
            self.ret(lx - 2, ly - 2, lw + 4, lh + 4, '#7A3E1D')
            self.ret(lx, ly, lw / 2 - 1, lh, '#FFF8E7')
            self.ret(lx + lw / 2 + 1, ly, lw / 2 - 1, lh, '#FFF8E7')
            for i in range(3):
                self.ret(lx + 4, ly + 5 + i * 6, lw / 2 - 9, 2, '#C9BFA8')
                self.ret(lx + lw / 2 + 5, ly + 5 + i * 6, lw / 2 - 9, 2, '#C9BFA8')
            f = (t % 3) / 0.6
            if f < 1:  # virando a página
                self.ret(lx + lw / 2 + (lw / 2 - 2) * (1 - 2 * f) * (1 if f < 0.5 else -1), ly, 3, lh, '#FFFFFF')
            for i in range(3):
                sobe = 4 if int(t * 4) % 3 == i else 0
                self.ret(x0 + W / 2 - 2 + (i - 1) * 9, y0 - 12 - sobe, 4, 4, LARANJA)
        elif modo == 'trabalhando':
            # o notebook na frente: a tampa (vista de trás) cobre o corpo do meio para baixo,
            # e ele espia por cima. O filete azul na borda de cima é a luz da tela.
            lx, ly, lw, lh = x0 + 1 * PW, y0 + 2.5 * PH, 14 * PW, 3 * PH
            self.ret(lx, ly, lw, lh, '#4A5059')
            self.ret(lx, ly, lw, 2, '#9FD3FF')
            self.ret(lx + lw / 2 - 3, ly + lh / 2 - 3, 6, 6, LARANJA)  # o logo
            self.ret(lx - 4, ly + lh, lw + 8, 3, '#2E3238')  # a base, na mesa
            if fogo:
                # pegando fogo: chamas de pixel tremulando em cima da cabeça, mais altas no meio,
                # vermelho na base, laranja no meio, amarelo na ponta
                for i, px in enumerate(range(2, 14)):
                    meio = 1 - abs(px - 7.5) / 6.5
                    alt = 2 + meio * 4 + math.sin(t * 11 + i * 1.9) * 1.2 + math.sin(t * 7 - i) * 0.8
                    n = max(1, int(alt))
                    for k in range(n):
                        cor = FOGO[0] if k < n * 0.45 else FOGO[1] if k < n - 1 else FOGO[2]
                        self.ret(x0 + px * PW, y - 4 - k * 4, PW, 4, cor)
            else:
                # três pontinhos de "pensando" em cima da cabeça, subindo em onda;
                # um fica amarelo para cada especialista trabalhando (até 3)
                for i in range(3):
                    sobe = 4 if int(t * 4) % 3 == i else 0
                    cor = AMARELO if i < min(agentes, 3) else LARANJA
                    self.ret(x0 + W / 2 - 2 + (i - 1) * 9, y0 - 12 - sobe, 4, 4, cor)
        elif modo == 'ocioso' and not self.sobre and not self.andando and not (cafe or bocejo or carinho or alerta
                                                                              or 0 <= bis < 3.6 or 0 <= esp < 1.8):
            for k in range(2):
                f = (t * 0.5 + k / 2) % 1
                if f < 0.85:
                    self.tela.create_text(x0 + W + 2 + f * 8, y - 2 - f * 16, text='z', fill=APAGADO,
                                          font=(FONTE, 9, 'bold'))
        if n_atencao > 1:
            # mais de uma sessão esperando: um contador pequeno no canto
            cx, cy = x0 + W + 14, y0 - 10
            self.tela.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill=AMARELO, outline=AMARELO)
            self.tela.create_text(cx, cy, text=str(n_atencao), fill=ESCURO, font=(FONTE, 8, 'bold'))
