"""movimento: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import json
import sys
import time
from .config import salvar_cfg
from .constantes import AFUNDAR_NA_BARRA, ALT, FRASES_COLO, GRAVIDADE, LARG, MAC, PH, PORTAL_DUR, POS, PW, SONO_FUNDO, TROCA_MONITOR
from .sprites import CH, CW


class MovimentoMixin:
    # posição ------------------------------------------------------------------
    def posicao_inicial(self):
        try:
            with open(POS, encoding='utf-8') as f:
                p = json.load(f)
            return int(p['x']), int(p['y'])
        except (OSError, ValueError, KeyError):
            pass
        w, h = self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight()
        return w - LARG - 16, h - ALT - (90 if MAC else 56)  # acima da barra de tarefas / do Dock

    def area_da_tela(self):
        """(x, y, largura, altura) de todos os monitores juntos. No Windows, a tela virtual; nos
        outros, a tela que o Tk conhece."""
        if sys.platform == 'win32':
            try:
                u = ctypes.windll.user32
                w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
                if w and h:
                    return u.GetSystemMetrics(76), u.GetSystemMetrics(77), w, h
            except Exception:
                pass
        return 0, 0, self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight()

    def monitores(self):
        """Área útil (sem barra de tarefas) de cada monitor: [(esq, topo, dir, base)]."""
        if sys.platform == 'win32':
            try:
                import ctypes.wintypes as wt

                class MI(ctypes.Structure):
                    _fields_ = [('cbSize', wt.DWORD), ('rcMonitor', wt.RECT), ('rcWork', wt.RECT), ('dwFlags', wt.DWORD)]
                res = []
                u = ctypes.windll.user32

                def cb(h, dc, r, l):
                    m = MI()
                    m.cbSize = ctypes.sizeof(MI)
                    if u.GetMonitorInfoW(h, ctypes.byref(m)):
                        res.append((m.rcWork.left, m.rcWork.top, m.rcWork.right, m.rcWork.bottom))
                    return 1
                PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)
                u.EnumDisplayMonitors(None, None, PROC(cb), 0)
                if res:
                    return res
            except Exception:
                pass
        vx, vy, vw, vh = self.area_da_tela()
        return [(vx, vy + 30, vx + vw, vy + vh - (90 if MAC else 48))]

    def linha_barra(self, mon):
        """oy em que os pés do boneco ficam em cima da barra de tarefas deste monitor."""
        return mon[3] - ALT + 12 + AFUNDAR_NA_BARRA

    def limites_passeio(self, mon):
        """Faixa de (ox, oy) em que o boneco inteiro fica dentro deste monitor."""
        esq, topo, dir_, base = mon
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        return esq - bx + 10, dir_ - LARG, topo - by + 10, base - ALT

    def monitor_atual(self, mons):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cx, cy = self.ox + bx + CW * PW / 2, self.oy + by + CH * PH / 2
        for m in mons:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m
        return min(mons, key=lambda m: abs(cx - (m[0] + m[2]) / 2) + abs(cy - (m[1] + m[3]) / 2))

    def salvar_posicao(self):
        try:
            with open(POS, 'w', encoding='utf-8') as f:
                json.dump({'x': int(self.ox), 'y': int(self.oy)}, f)
        except OSError:
            pass

    def passear(self, modo):
        """À toa (nenhuma sessão trabalhando, ou só esperando você), de vez em quando ele dá uma
        volta: anda de lado pela mesma altura, para e fica onde parou. Trabalhando, fica no lugar."""
        import random
        agora = time.time()
        dt = min(0.5, agora - self.ult_passo)
        self.ult_passo = agora
        sono = self.dormindo_agora(modo)
        if modo in ('trabalhando', 'atencao', 'compactando', 'erro'):
            self.esticar = 0  # o trabalho já recomeçou: fica para a próxima
        livre = (modo in ('ocioso', 'suavez') and not sono and not self.segurando and not self.aberto
                 and not self.sobre and not self.escondido and agora >= self.tonto_ate
                 and agora - self.fechando > 4 and not self.queda)
        # indo para a caminha: segue mesmo se o sono chegar no caminho
        indo_cama = bool(self.andando and self.andando.get('cama') and not self.segurando and not self.queda
                         and not self.escondido)
        if self.andando:
            if not livre and not indo_cama:  # algo aconteceu (sessão começou, mouse por cima, pego): para onde está
                a = self.andando
                if a.get('portal') and not a.get('saiu'):  # no meio do portal: termina a passagem
                    self.ox, self.oy = a['alvo'], a.get('alvo_y', self.oy)
                    self.aplicar_geometria()
                self.portal = None
                self.andando = None
                self.salvar_posicao()
                return
            if agora - self.tropeco < 1.3:  # tropeçou: fica um pouco no chão antes de seguir
                return
            if (not (self.andando.get('arco') or self.andando.get('portal') or self.andando.get('cama'))
                    and random.random() < dt * 0.012):
                self.tropeco = agora
                self.raiz.after(1300, lambda: self.falar(random.choice(['opa…', 'ninguém viu isso', 'tá tudo bem!']), 2))
                return
            a = self.andando
            ty = a.get('alvo_y', self.oy)
            if a.get('portal'):
                # abre um portal na frente, entra encolhendo, sai crescendo do portal da outra tela
                if 'ini' not in a:
                    a['ini'] = agora
                    self.portal = {'ini': agora, 'dir': a['dir']}
                    if agora >= self.fala_ate and random.random() < 0.35:
                        self.falar(random.choice(['abracadabra!', 'atalho!', 'até já!']), 1.2)
                k = agora - a['ini']
                if k >= PORTAL_DUR * 0.5 and not a.get('saiu'):
                    a['saiu'] = True
                    self.ox, self.oy = a['alvo'], ty
                    self.aplicar_geometria()
                if k >= PORTAL_DUR:
                    self.andando = a.get('depois')
                    if a.get('cama'):
                        self.chegou_na_cama(a)
                return
            if a.get('teleporte'):  # igual o pacman: sai por um lado e aparece no outro monitor
                self.ox, self.oy = a['alvo'], ty
                self.andando = a.get('depois')
                self.aplicar_geometria()
                return
            if a.get('arco'):  # pulão de uma barra para a outra
                if 'ini' not in a:
                    a['ini'] = (self.ox, self.oy, agora)
                x0, y0, t0 = a['ini']
                k = min(1.0, (agora - t0) / 0.7)
                altura = 70 + abs(ty - y0)
                self.ox = x0 + (a['alvo'] - x0) * k
                self.oy = y0 + (ty - y0) * k - altura * 4 * k * (1 - k)
                if k >= 1:
                    self.andando = a.get('depois')
                    self.pulo = agora
                self.aplicar_geometria()
                return
            ddx, ddy = a['alvo'] - self.ox, ty - self.oy
            dist = (ddx * ddx + ddy * ddy) ** 0.5
            passo = 70 * dt  # px por segundo
            if dist > passo:
                self.ox += ddx / dist * passo
                self.oy += ddy / dist * passo
            else:
                self.ox, self.oy = a['alvo'], ty
                if a.get('depois'):
                    self.andando = a['depois']
                elif a.get('volta') is not None:
                    # esticando as pernas entre um trabalho e outro: vira e volta para o lugar
                    self.andando = {'alvo': a['volta'], 'dir': -a['dir']}
                else:
                    self.andando = None
                    self.salvar_posicao()
                    self.prox_passeio = agora + random.uniform(1, 4)  # pausa curta e segue andando
                    if a.get('cama'):
                        self.chegou_na_cama(a)
            self.aplicar_geometria()
        elif self.fixo or self.na_cama:
            pass  # fixado (ou deitado na caminha): não sai passeando
        elif livre and self.esticar and agora >= self.esticar:
            # acabou um trabalho: depois do "ufa! acabei!", uma voltinha curta, ida e volta
            self.esticar = 0
            vx, vy, vw, vh = self.area_da_tela()
            bx = LARG - CW * PW - 26
            minimo, maximo = vx - bx + 10, vx + vw - LARG
            dirc = -1 if self.ox + 140 > maximo else 1 if self.ox - 140 < minimo else random.choice((-1, 1))
            self.andando = {'alvo': self.ox + dirc * random.uniform(70, 140), 'dir': dirc, 'volta': self.ox}
            self.falar(random.choice(['esticando as pernas', 'uma voltinha e já volto', 'alongando…']), 2.5)
        elif livre and agora >= self.prox_seguir and self.seguir_mouse(agora):
            pass
        elif livre and agora >= self.prox_passeio:
            mons = self.monitores()
            atual = self.monitor_atual(mons)
            if self.tela_toda:
                # passeio pela tela toda: um ponto qualquer da área útil, às vezes em outro monitor
                destino = random.choice(mons) if len(mons) > 1 and random.random() < 0.3 else atual
                minx, maxx, miny, maxy = self.limites_passeio(destino)
                alvo, alvo_y = random.uniform(minx, maxx), random.uniform(miny, maxy)
                if destino == atual and abs(alvo - self.ox) + abs(alvo_y - self.oy) < 80:
                    self.prox_passeio = agora + 1
                    return
                self.andando = {'alvo': alvo, 'alvo_y': alvo_y, 'dir': 1 if alvo >= self.ox else -1}
                if random.random() < 0.1 and agora >= self.fala_ate:
                    self.falar(random.choice(['vou dar uma volta', 'explorando a tela', 'passeando…']), 2.2)
                return
            # passeio só pela barra de tarefas: anda de lado e às vezes atravessa para o outro monitor
            outros = [m for m in mons if m != atual and (m[0] >= atual[2] or m[2] <= atual[0])]
            destino = random.choice(outros) if outros and random.random() < 0.4 else atual
            minx, maxx, _, _ = self.limites_passeio(destino)
            alvo, alvo_y = random.uniform(minx, maxx), self.linha_barra(destino)
            if destino == atual and abs(alvo - self.ox) < 60:
                self.prox_passeio = agora + 1
                return
            perna = {'alvo': alvo, 'alvo_y': alvo_y, 'dir': 1 if alvo >= self.ox else -1}
            if destino != atual:
                # vai até a borda deste monitor e passa para a barra do outro
                ax0, ax1, _, _ = self.limites_passeio(atual)
                ya = self.linha_barra(atual)
                if destino[0] >= atual[2]:
                    ponte, entrada = (ax1, ya), (minx, alvo_y)
                else:
                    ponte, entrada = (ax0, ya), (maxx, alvo_y)
                perna = {'alvo': entrada[0], 'alvo_y': entrada[1], 'dir': 1 if entrada[0] >= ponte[0] else -1,
                         'depois': perna}
                if abs(ya - alvo_y) > 2:  # barras desalinhadas: não sobe andando, pula ou teletransporta
                    if TROCA_MONITOR in ('pulo', 'portal'):
                        jeito = TROCA_MONITOR
                    elif TROCA_MONITOR == 'alternar':
                        jeito = self._troca = 'portal' if getattr(self, '_troca', 'portal') == 'pulo' else 'pulo'
                    else:
                        jeito = random.choice(('pulo', 'portal'))
                    perna['arco' if jeito == 'pulo' else 'portal'] = True
                perna = {'alvo': ponte[0], 'alvo_y': ponte[1], 'dir': 1 if ponte[0] >= self.ox else -1,
                         'depois': perna}
            self.andando = perna
            if random.random() < 0.1 and agora >= self.fala_ate:
                self.falar(random.choice(['vou dar uma volta', 'esticando as pernas', 'passeando…']), 2.2)

    def manter_na_tela(self):
        """Mantém o boneco em pé na barra de tarefas do monitor em que ele está (também traz de
        volta se ele ficou fora da tela, ou se você soltou ele no meio da tela)."""
        if self.segurando or self.andando or self.queda or self.na_cama:
            return
        m = self.monitor_atual(self.monitores())
        minx, maxx, miny, maxy = self.limites_passeio(m)
        if self.tela_toda:  # pode ficar em qualquer lugar: só não deixa sair da tela
            x, y = min(max(self.ox, minx), maxx), min(max(self.oy, miny), self.linha_barra(m))
            if (round(x), round(y)) != (round(self.ox), round(self.oy)):
                self.ox, self.oy = x, y
                self.aplicar_geometria()
            return
        x, y = min(max(self.ox, minx), maxx), self.linha_barra(m)
        if self.oy < y - 2:
            self.comecar_queda()
        elif (round(x), round(y)) != (round(self.ox), round(self.oy)):
            self.ox, self.oy = x, y
            self.aplicar_geometria()

    def mons_cache(self):
        t, m = self._mons
        if not m or time.time() - t > 2:
            m = self.monitores()
            self._mons = (time.time(), m)
        return m

    def monitor_sob_x(self, mons):
        """Monitor embaixo do boneco olhando só o x (para quando ele está voando)."""
        bx = LARG - CW * PW - 26
        cx = self.ox + bx + CW * PW / 2
        for m in mons:
            if m[0] <= cx < m[2]:
                return m
        return min(mons, key=lambda m: abs(cx - (m[0] + m[2]) / 2))

    def comecar_queda(self, vx=0.0, vy=0.0):
        """Solto no ar: cai com gravidade até a barra de tarefas. Jogado (soltou com o mouse
        rápido), sai voando com a velocidade do mouse, bate nas bordas e quica na barra."""
        m = self.monitor_atual(self.mons_cache())
        minx, maxx, _, _ = self.limites_passeio(m)
        self.ox = min(max(self.ox, minx), maxx)
        chao = self.linha_barra(m)
        jogado = abs(vx) + abs(vy) > 0
        if not jogado and self.oy >= chao - 2:
            self.oy = chao
            self.aplicar_geometria()
            self.pousar()
            return
        self.queda = {'vx': vx, 'vy': vy, 't': time.time(), 'quiques': 0}
        if jogado and (abs(vx) > 900 or vy < -700):
            self.falar('uiiii!', 1.2)
        elif chao - self.oy > 60:
            self.falar('aaaah!', 1.0)

    def cair(self):
        q = self.queda
        if not q or self.segurando:
            return
        agora = time.time()
        dt = min(0.1, agora - q['t'])
        q['t'] = agora
        mons = self.mons_cache()
        x0, y0 = self.centro_boneco()
        q['vy'] += GRAVIDADE * dt
        self.ox += q['vx'] * dt
        self.oy += q['vy'] * dt
        # bate nas bordas de fora dos monitores
        lims = [self.limites_passeio(m) for m in mons]
        esq, dire = min(l[0] for l in lims), max(l[1] for l in lims)
        if self.ox < esq:
            self.ox, q['vx'] = esq, abs(q['vx']) * 0.6
        elif self.ox > dire:
            self.ox, q['vx'] = dire, -abs(q['vx']) * 0.6
        m = self.monitor_sob_x(mons)
        teto = m[1] - (ALT - CH * PH - 12) + 10
        if self.oy < teto:
            self.oy, q['vy'] = teto, abs(q['vy']) * 0.4
        x1, y1 = self.centro_boneco()
        self.checar_cesta(x0, y0, x1, y1, q)
        chao = self.linha_barra(m)
        if self.oy >= chao and q['vy'] >= 0:
            self.oy = chao
            if q['vy'] > 280 and q['quiques'] < 4:  # quica, cada vez mais baixo
                q['vy'] = -q['vy'] * 0.45
                q['vx'] *= 0.7
                q['quiques'] += 1
            else:
                self.queda = None
                self.pousar()
        self.aplicar_geometria()

    def pousar(self):
        self.pulo = time.time()  # pousa com um pulinho
        self.salvar_posicao()
        if self.frase_pouso:
            self.falar(*self.frase_pouso)
            self.frase_pouso = None

    def aplicar_geometria(self):
        w, h = self.tamanho
        pos = (round(self.ox + LARG - w), round(self.oy + ALT - h))
        if getattr(self, '_geo', None) == (w, h, pos):
            return
        if getattr(self, '_geo', (None, None))[:2] == (w, h):
            self.raiz.geometry(f'+{pos[0]}+{pos[1]}')  # só move: bem mais leve que redimensionar
        else:
            self.raiz.geometry(f'{w}x{h}+{pos[0]}+{pos[1]}')
            self.tela.place(x=-(LARG - w), y=-(ALT - h))
        self._geo = (w, h, pos)

    def ajustar_tamanho(self, com_balao):
        if not MAC:
            return  # no Windows o fundo transparente já deixa o clique passar
        novo = (LARG, ALT) if com_balao else (CW * PW + 60, CH * PH + 70)
        if novo != self.tamanho:
            self.tamanho = novo
            self.aplicar_geometria()

    def pegar(self, ev):
        import random
        self.arraste = (ev.x_root, ev.y_root, self.ox, self.oy, False)
        self.mov = (time.time(), ev.x_root, ev.y_root)
        self.agito = 0.0
        self.vel = (0.0, 0.0)
        agora = time.time()
        if self._sono:  # cutucou dormindo: acorda se espreguiçando
            self.ultimo_evento = agora
            self.espreguica = agora
        self.na_cama = False
        self._dormiu_na_cama = False
        if agora < self.alerta_ate:  # clicou nele durante o aviso do lembrete: para de chamar
            self.alerta_ate = 0
            self.falar('beleza!', 1.5)
        # muitos cliques seguidos: fica tonto
        self.cliques = [c for c in self.cliques if agora - c < 1.4] + [agora]
        if len(self.cliques) >= 5:
            self.cliques = []
            self.tonto_ate = agora + 2.5
            self.falar(random.choice(['para de me cutucar!', 'ai ai ai…', 'tô vendo estrelas']), 2.5)

    def arrastar(self, ev):
        import random
        x0, y0, wx, wy, ja = self.arraste
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if abs(dx) + abs(dy) > 3:
            self.arraste = (x0, y0, wx, wy, True)
            self.ox, self.oy = wx + dx, wy + dy
            self.aplicar_geometria()
            agora = time.time()
            if not ja:  # acabou de ser pego
                self.segurando = True
                self.falar(random.choice(FRASES_COLO), 999)
            # sacudida: soma o caminho percorrido em alta velocidade, que vai esfriando sozinho
            t0, mx, my = self.mov
            passo = max(1e-3, agora - t0)
            dist = ((ev.x_root - mx) ** 2 + (ev.y_root - my) ** 2) ** 0.5
            self.agito *= 0.5 ** (passo / 0.35)
            if dist / passo > 1400:  # px/s
                self.agito += dist
            self.mov = (agora, ev.x_root, ev.y_root)
            vx, vy = (ev.x_root - mx) / passo, (ev.y_root - my) / passo
            self.vel = (self.vel[0] * 0.4 + vx * 0.6, self.vel[1] * 0.4 + vy * 0.6)
            if self.agito > 900:
                if agora >= self.tonto_ate:
                    self.falar(random.choice(['tô tonto…', 'para, para, para!', 'tudo girando…']), 999)
                self.tonto_ate = agora + 2.5

    def soltar(self, ev):
        if self.ignorar_soltar:  # o soltar do segundo clique de um clique duplo
            self.ignorar_soltar = False
            return
        if self.segurando:
            import random
            self.segurando = False
            # a frase sai quando ele pousar na barra
            if time.time() < self.tonto_ate:
                self.frase_pouso = (random.choice(['ufa… o mundo tá rodando', 'onde eu tô?']), 2.5)
            else:
                self.frase_pouso = (random.choice(['ufa, chão firme!', 'obrigado!', 'gostei daqui']), 1.6)
        if self.arraste[4] or self.frase_pouso:
            vx, vy = self.vel
            if time.time() - self.mov[0] > 0.12:  # parou o mouse antes de soltar: não foi jogado
                vx = vy = 0.0
            if (vx * vx + vy * vy) ** 0.5 > 500:
                lim = 2600
                self.comecar_queda(max(-lim, min(lim, vx)), max(-lim, min(lim, vy)))
            elif self.tela_toda:
                self.manter_na_tela()  # tela toda: fica onde você soltou
                self.pousar()
            else:
                self.comecar_queda()  # soltou no meio da tela: cai de volta na barra
            try:
                with open(POS, 'w', encoding='utf-8') as f:
                    json.dump({'x': int(self.ox), 'y': int(self.oy)}, f)
            except OSError:
                pass
        else:
            # espera um pouco: se vier o segundo clique, é clique duplo e a conversa não abre
            self.clique_pendente = self.raiz.after(260, self.abrir_conversa)

    def duplo(self, ev):
        """Clique duplo: ele pula e fala uma frase curta."""
        if self.clique_pendente:
            self.raiz.after_cancel(self.clique_pendente)
            self.clique_pendente = None
        self.ignorar_soltar = True
        if self._sono:
            self.espreguica = time.time()
            self.falar('hmm… oi! tava dormindo', 2.8)
        else:
            self.falar(self.frase(), 2.8)
            self.pulo = time.time()
        self.ultimo_evento = max(self.ultimo_evento, time.time() - SONO_FUNDO + 60)  # acorda por um minuto

    # fixar, dormir e caminha --------------------------------------------------------------
    def alternar_fixo(self):
        self.fixo = self.var_fixo.get()
        self.cfg['fixo'] = self.fixo
        salvar_cfg(self.cfg)
        if self.fixo:
            self.andando = None
        self.falar('fico aqui!' if self.fixo else 'livre de novo!', 2)

    def monitor_sob_ponto(self, mons, ox, oy):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        cx, cy = ox + bx + CW * PW / 2, oy + by + CH * PH / 2
        for m in mons:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m
        return None

    def centro_boneco(self):
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        return (self.ox + bx + CW * PW / 2 - getattr(self, '_desloc', 0),
                self.oy + by + CH * PH - CH * PH * self.escala / 2)

    def alternar_tela_toda(self):
        self.tela_toda = self.var_tela_toda.get()
        self.cfg['tela_toda'] = self.tela_toda
        salvar_cfg(self.cfg)
        self.andando = None
        self.prox_passeio = time.time() + 1
        self.falar('agora vou pra todo lado!' if self.tela_toda else 'de volta pra barra', 2)
        if not self.tela_toda:
            self.comecar_queda()

    def desenhar_portal(self, bx, by):
        """Passagem pelo portal: abre na frente dele, ele encolhe para dentro; do outro lado o
        portal abre atrás e ele sai crescendo. Usa o tempo desde o começo da passagem."""
        import math
        pt = getattr(self, 'portal', None)
        if not pt:
            return
        t = time.time() - pt['ini']
        if t >= PORTAL_DUR:
            self.portal = None
            return
        c = self.tela
        meio = PORTAL_DUR / 2
        W, H = CW * PW, CH * PH
        cx, pe = bx + W / 2, by + H
        entrando = t < meio
        lado = pt['dir'] if entrando else -pt['dir']
        px, py = cx + lado * (W / 2 + 5), pe - H / 2 - 4
        # tamanho do portal (0 a 1): abre, fica, fecha, dos dois lados
        u = t if entrando else t - meio
        abre, fecha = 0.25, meio - 0.3
        p = u / abre if u < abre else 1.0 if u < fecha else max(0.0, (meio - u) / 0.3)
        # o boneco: inteiro, depois some para dentro (ou surge de dentro do outro lado)
        if entrando:
            k = 1.0 if u < abre else max(0.0, 1 - (u - abre) / (fecha - abre))
        else:
            k = 0.0 if u < abre * 0.6 else min(1.0, (u - abre * 0.6) / (fecha - abre * 0.6))
        if k < 1:
            c.scale('all', px, py, k, k) if k > 0 else c.delete('all')
        if p <= 0:
            return
        rx, ry = 13 * p, 34 * p
        cores = ('#E9DDFF', '#B388FF', '#7B3FE4', '#3A1C71')
        for i, cor in enumerate(cores):
            f = 1 - i * 0.22
            c.create_oval(px - rx * f, py - ry * f, px + rx * f, py + ry * f, fill=cor, outline='')
        # faíscas girando em volta do portal
        for i in range(6):
            a = t * 6 + i * math.pi / 3
            sx, sy = px + math.cos(a) * (rx + 4), py + math.sin(a) * (ry + 3)
            c.create_rectangle(sx - 1.5, sy - 1.5, sx + 1.5, sy + 1.5, fill='#FFFFFF' if i % 2 else '#D1B3FF',
                               outline='')
