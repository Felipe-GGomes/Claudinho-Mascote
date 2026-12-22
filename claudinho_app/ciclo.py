"""ciclo: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import json
import os
import queue
import sys
import time
import tkinter as tk
from .config import salvar_cfg
from .constantes import ALT, ARQ, CHEGADAS, COMENTARIO_MAX, COMENTARIO_MIN, FRASES, LARG, MAC, PH, PW, SONO_FUNDO
from .sistema import JIRA_CADA, PSS, SENHAS, SONS, gerar_sons
from .sistema_win import tela_cheia
from .sprites import CH, CW, FRASES_GALINHA, FRASES_GATO
from .tema import estilo_menu
from .util import MARCOS_RESPOSTAS, agora_ms, curto, traduzir


class CicloMixin:
    def frase(self, espontanea=False):
        """Uma frase sobre o que está acontecendo agora ou, metade das vezes, uma das FRASES."""
        import random
        agora = agora_ms()
        vivas = self.estado.vivas(agora)
        s = vivas[0] if vivas else None
        m = s.modo_atual(agora) if s else 'ocioso'
        p = s.projeto if s else ''
        minutos = int((agora - s.desde) / 60000) if s and s.desde else 0
        sobre_agora = {
            'atencao': f'ei, preciso de você no {p}!',
            'erro': f'deu ruim no {p}… me ajuda?',
            'trabalhando': (random.choice(['tô pegando fogo aqui!', 'a equipe toda tá rodando', 'alguém traz um extintor?'])
                            if self.em_chamas(vivas, agora)
                            else f'{minutos} min no {p}, mas tá andando' if minutos >= 10
                            else f'tô no {p}, já já termino'),
            'compactando': 'organizando as ideias, rapidinho',
            'suavez': (f'o {p} tá te esperando faz {minutos} min' if minutos >= 10
                       else f'terminei no {p}! sua vez'),
        }
        hora = time.localtime().tm_hour
        if espontanea and hora >= 19:
            return random.choice(['já passou das 19h, hein', 'amanhã tem mais', 'fecha o dia com um commit?'])
        if espontanea and 12 <= hora < 13 and random.random() < 0.5:
            return 'hora do almoço, eu seguro as pontas'
        if m in sobre_agora and (m in ('atencao', 'erro') or random.random() < 0.5):
            return sobre_agora[m]
        extra = {'Galinha': FRASES_GALINHA, 'Gato': FRASES_GATO}.get(self.sprite['nome'])
        if extra and random.random() < 0.4:
            return random.choice(extra)
        return random.choice(FRASES)

    def falar(self, texto, segundos):
        self.fala_txt = texto
        self.fala_ate = time.time() + segundos

    def agendar_comentario(self):
        import random
        self.proximo_comentario = time.time() + random.uniform(COMENTARIO_MIN, COMENTARIO_MAX)

    def dormindo_agora(self, modo):
        """Dormindo de verdade: sem sessão há 40 min. Mas indo para a caminha ele ainda está acordado."""
        if self.andando and self.andando.get('cama'):
            return False
        return modo == 'ocioso' and time.time() - self.ultimo_evento > SONO_FUNDO

    def comentar_de_vez_em_quando(self, modo):
        """Solta um comentário sozinho de vez em quando. Fica quieto quando alguém precisa de você
        (o boneco já está acenando), no sono fundo, com o balão aberto ou se você desligou."""
        if time.time() < self.proximo_comentario:
            return
        self.agendar_comentario()
        dormindo = self.dormindo_agora(modo)
        if (not self.comentarios or dormindo or modo in ('atencao', 'erro') or self.aberto or self.sobre
                or time.time() < self.fala_ate):
            return
        self.falar(self.frase(espontanea=True), 5)

    def alternar_comentarios(self):
        self.comentarios = not self.comentarios
        if self.comentarios:
            self.agendar_comentario()

    def menu(self, ev):
        # nada de balão, frase, lista ou caixa de conversa por baixo do menu: tudo fecha antes
        self.menu_aberto = True
        self.sobre = False
        self.aberto = False
        self.fala_ate = 0.0
        self.fechar_conversa()
        self.desenhar()
        self.montar_submenus()
        self.menu_comp.entryconfigure(self.i_som, label='Ligar sons' if self.mudo else 'Silenciar sons')
        self.menu_comp.entryconfigure(self.i_coment, label='Parar de comentar' if self.comentarios else 'Voltar a comentar')
        estilo_menu(self.cardapio)
        try:
            self.cardapio.tk_popup(ev.x_root, ev.y_root)
        finally:
            self.cardapio.grab_release()
        if sys.platform == 'win32' or MAC:  # lá o tk_popup só volta quando o menu fecha
            self.menu_fechou()

    def menu_fechou(self):
        self.menu_aberto = False
        self.sem_balao_ate = time.time() + 0.8  # o mouse ainda está em cima: não abre o balão de novo na hora

    def sair(self):
        self.atalhos.parar()
        self.raiz.destroy()

    def montar_submenus(self):
        m = self.sub_ps
        m.delete(0, 'end')
        for it in self.ler_json(PSS)[:25]:
            m.add_command(label=curto(it.get('nome', '?'), 40),
                          command=lambda it=it: self.executar_ps(it['nome'], it['cmd'], it.get('conf', True),
                                                                 limpar=it.get('limpar', False)))
        if m.index('end') is not None:
            m.add_separator()
        m.add_command(label='Editar comandos…', command=self.abrir_ps)
        m = self.sub_senhas
        m.delete(0, 'end')
        if sys.platform == 'win32' or os.environ.get('CLAUDINHO_TESTE'):
            for it in self.ler_json(SENHAS)[:25]:
                m.add_command(label=curto(it.get('nome', '?'), 40), command=lambda it=it: self.copiar_senha(it))
            if m.index('end') is not None:
                m.add_separator()
        m.add_command(label='Editar senhas…', command=self.abrir_senhas)
        m = self.sub_jira
        m.delete(0, 'end')
        if self.jira_configurado():
            tecla = self.atalhos_fixos().get('jira')
            m.add_command(label='Abrir a lista dos DEC' + (f'   ({tecla})' if tecla else ''), command=self.abrir_jira)
            m.add_separator()
            for it in (self.jira['itens'] or [])[:12]:
                m.add_command(label=curto(f"{it['chave']} · {it['resumo']}", 50), command=lambda k=it['chave']: self.abrir_dec(k))
            if m.index('end') is not None:
                m.add_separator()
            m.add_command(label='Atualizar agora', command=lambda: self.atualizar_jira(manual=True))
        m.add_command(label='Configurar (site, e-mail, token)…' if self.jira_configurado()
                      else 'Configurar (falta o token)…', command=self.configurar_jira)

    def alternar(self):
        self.fechar_conversa()
        self.aberto = not self.aberto
        self.desenhar()

    def pairar(self, sobre):
        if sobre and (self.menu_aberto or time.time() < self.sem_balao_ate):
            return
        self.sobre = sobre
        self.desenhar()

    def alternar_som(self):
        self.mudo = not self.mudo
        self.cfg['mudo'] = self.mudo
        salvar_cfg(self.cfg)

    def esconder_1h(self):
        self.esconder_ate = time.time() + 3600
        self.aberto = False

    def manter_por_cima(self):
        """O Windows tira o "sempre por cima" de janelas sem borda de vez em quando (ao trocar de
        app, abrir o navegador em tela cheia, voltar do bloqueio). Uma vez por segundo ele se
        coloca de novo no topo, sem roubar o foco de quem você está usando."""
        try:
            if sys.platform == 'win32':
                for janela in (self.janela_cama, self.janela_cesta, self.raiz):  # o boneco por último: fica na frente
                    if janela:
                        hwnd = int(janela.wm_frame(), 16)
                        # HWND_TOPMOST, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
                        ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(-1), 0, 0, 0, 0,
                                                          0x0001 | 0x0002 | 0x0010)
            else:
                for janela in (self.janela_cama, self.janela_cesta):
                    if janela:
                        janela.attributes('-topmost', True)
                        janela.lift()
                self.raiz.attributes('-topmost', True)
                self.raiz.lift()
        except Exception:
            pass

    def enxugar_memoria(self, agora):
        """Windows: de minuto em minuto devolve ao sistema as páginas de memória que ele não está
        usando (o que o Gerenciador de Tarefas mostra cai bastante; o que ele precisar volta sozinho)."""
        if sys.platform != 'win32' or agora - getattr(self, '_enxugou', 0) < 60:
            return
        self._enxugou = agora
        try:
            ctypes.windll.kernel32.SetProcessWorkingSetSize(ctypes.c_void_p(-1), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
        except Exception:
            pass

    def checar_visibilidade(self):
        """Some quando há um app em tela cheia ou apresentação (o próprio Windows diz, o mesmo
        sinal que ele usa para segurar as notificações) ou quando você pediu para esconder."""
        agora = time.time()
        if agora - self.ultima_checagem < 1:
            return
        self.ultima_checagem = agora
        self.enxugar_memoria(agora)
        self.manter_na_tela()
        if not self.escondido:
            self.manter_por_cima()
        sumir =agora < self.esconder_ate or tela_cheia()
        if sumir and not self.escondido:
            self.raiz.withdraw()
            for janela in (self.janela_cama, self.janela_cesta):
                if janela:
                    janela.withdraw()
            self.escondido = True
        elif not sumir and self.escondido:
            for janela in (self.janela_cama, self.janela_cesta):
                if janela:
                    janela.deiconify()
            self.raiz.deiconify()
            self.raiz.attributes('-topmost', True)
            self.escondido = False

    # som -----------------------------------------------------------------------
    def tocar(self, tipo):
        if self.mudo or self.escondido:
            return  # escondido = provavelmente em reunião: sem barulho
        try:
            arq = self.arquivo_som(tipo)
            if sys.platform == 'win32':
                import winsound
                if arq:  # sininho macio, bem mais baixo que o bipe do Windows
                    winsound.PlaySound(arq, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                    return
                som = {'atencao': winsound.MB_ICONEXCLAMATION, 'erro': winsound.MB_ICONHAND}.get(tipo, winsound.MB_OK)
                winsound.MessageBeep(som)
            elif MAC:
                import subprocess
                subprocess.Popen(['afplay', arq] if arq else ['afplay', '/System/Library/Sounds/Glass.aiff'],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    # laço ----------------------------------------------------------------------
    def passo(self):
        agora = agora_ms()
        # o que os hooks entregaram desde o último passo
        novos = []
        while True:
            try:
                novos += traduzir(CHEGADAS.get_nowait())
            except queue.Empty:
                break
        if novos:
            if time.time() - self.ultimo_evento > SONO_FUNDO:
                self.espreguica = time.time()  # acorda se espreguiçando
            self.ultimo_evento = time.time()
            try:
                with open(ARQ, 'a', encoding='utf-8') as f:
                    f.write(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in novos))
            except OSError:
                pass
        for ev in novos:
            modo_novo = self.estado.aplicar(ev)
            s = self.estado.sessoes.get(ev.get('s') or '?')
            if modo_novo in ('atencao', 'erro'):
                self.tocar(modo_novo)
            elif modo_novo == 'suavez':
                # fecha o notebook (0,75 s), depois pula com o joinha
                self.fechando = time.time()
                self.pulo = self.fechando + 0.85
                if not (self.aberto or self.sobre):
                    self.falar('ufa! acabei!', 3.5)
                self.esticar = self.fechando + 4.5  # e depois estica as pernas
                if s and s.trabalhou > 45_000:
                    self.tocar('suavez')
        vivas = self.estado.vivas(agora)
        modo = vivas[0].modo_atual(agora) if vivas else 'ocioso'
        self.checar_visibilidade()
        if self.escondido:  # segue recebendo os eventos, mas não desenha nada
            self.raiz.after(500, self.passo)
            return
        self.quadro += 1
        self.trabalhos_prontos()
        self.atalhos_prontos()
        agora_s = time.time()
        if agora_s >= self.prox_jira:
            self.prox_jira = agora_s + JIRA_CADA
            self.atualizar_jira()
        if agora_s >= self.prox_hk:
            self.prox_hk = agora_s + 3
            if self.mtime_hk() != self.hk_mtime:
                self.carregar_atalhos(avisar=True)
        self.checar_timer()
        self.rotinas(modo)
        self.comentar_de_vez_em_quando(modo)
        self.cair()
        self.passear(modo)
        # voando: a janela anda a ~60 quadros/s, mas o desenho em si só precisa de ~30
        if not (self.queda and self.quadro % 2):
            self.desenhar()
        # ritmo do desenho: rápido só quando ele se mexe; parado, quase não acorda
        mexendo = (modo in ('trabalhando', 'atencao', 'erro', 'compactando') or self.sobre or self.segurando
                   or self.andando or self.queda
                   or time.time() < self.tonto_ate or time.time() - self.fechando < 1.2
                   or time.time() - self.pulo < 0.8 or time.time() < self.fala_ate or self.animando())
        if self.queda:
            ritmo = 16  # voo e quique bem lisinhos
        elif self.andando or self.segurando:
            ritmo = 33
        else:
            ritmo = 80 if mexendo else 300 if modo == 'suavez' else 500
        self.raiz.after(ritmo, self.passo)

    # som ----------------------------------------------------------------------------------------
    def arquivo_som(self, tipo):
        nome = tipo if tipo in ('suavez', 'atencao', 'erro', 'cesta') else 'ok'
        try:
            if not getattr(self, '_sons_prontos', False):
                gerar_sons()
                self._sons_prontos = True
        except Exception:
            return None
        arq = os.path.join(SONS, nome + '.wav')
        return arq if os.path.exists(arq) else None

    def rotinas(self, modo):
        """Café de vez em quando e festa nos marcos do dia."""
        import random
        agora = time.time()
        if (modo == 'ocioso' and not self._sono and not self.andando and not self.sobre and not self.aberto
                and agora >= self.prox_cafe and agora > self.cafe_ate):
            self.cafe_ate = agora + 10
            self.prox_cafe = agora + random.uniform(4 * 60, 9 * 60)
            if random.random() < 0.5 and agora >= self.fala_ate:
                self.falar(random.choice(['pausa pro café', 'um cafezinho…', 'hmm, café']), 2.5)
        self.rotina_cama(modo)
        if int(agora) % 2 == 0:
            hoje = time.strftime('%Y-%m-%d')
            n = self.desktop.dia.get('respostas', 0) if self.desktop.ligado else 0
            for marco in MARCOS_RESPOSTAS:
                chave = (hoje, 'desk', marco)
                if n >= marco and chave not in self.festejados:
                    self.festejados.add(chave)
                    if n < marco + 3:  # só festeja na hora (não ao abrir o app com o número já passado)
                        self.festejar(f'{marco} respostas hoje!')
                    break

    def seguir_mouse(self, agora):
        """O mouse desceu até a barra do monitor dele: vai andando na direção do cursor."""
        import random
        self.prox_seguir = agora + 0.7
        try:
            px, py = self.raiz.winfo_pointerxy()
        except tk.TclError:
            return False
        mons = self.mons_cache()
        atual = self.monitor_atual(mons)
        if not (atual[0] <= px < atual[2] and atual[3] - 60 <= py <= atual[3] + 70):
            return False
        bx = LARG - CW * PW - 26
        cx = self.ox + bx + CW * PW / 2
        if abs(px - cx) < 110:
            return False
        lado = 1 if px > cx else -1
        minx, maxx, _, _ = self.limites_passeio(atual)
        alvo = min(max(self.ox + (px - cx) - lado * 60, minx), maxx)
        if abs(alvo - self.ox) < 30:
            return False
        self.andando = {'alvo': alvo, 'alvo_y': self.linha_barra(atual), 'dir': lado}
        if random.random() < 0.15 and agora >= self.fala_ate:
            self.falar(random.choice(['oi! tô indo', 'me chamou?', 'espera aí!']), 1.8)
        return True

    def mexer_mouse(self, ev):
        """Passar o mouse de um lado para o outro em cima dele = carinho."""
        import random
        bx, by = LARG - CW * PW - 26, ALT - CH * PH - 12
        f = self.escala
        cx, pe = bx + CW * PW / 2 - getattr(self, '_desloc', 0), by + CH * PH
        dentro = abs(ev.x - cx) <= (CW * PW / 2 + 8) * f and pe - (CH * PH + 14) * f <= ev.y <= pe + 6
        a = self.afago
        agora = time.time()
        if not dentro:
            a['x'], a['dir'] = None, 0
            return
        if a['x'] is None:
            a['x'] = a['ext'] = ev.x
            return
        d = 1 if ev.x > a['x'] else -1 if ev.x < a['x'] else 0
        a['x'] = ev.x
        if not d:
            return
        if d != a['dir']:
            if abs(ev.x - a.get('ext', ev.x)) > 8 or a['dir'] == 0:
                a['viradas'] = [v for v in a['viradas'] if agora - v < 1.6] + [agora]
            a['dir'], a['ext'] = d, ev.x
        if len(a['viradas']) >= 4:
            a['viradas'] = []
            if agora >= self.carinho_ate:
                self.falar(random.choice(['hehe', 'que carinho bom', 'mais!', '♥']), 2)
            self.carinho_ate = agora + 2.5
