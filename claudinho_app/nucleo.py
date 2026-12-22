"""nucleo: parte do Claudinho (ver claudinho_app/__init__.py)."""
import queue
import sys
import time
import tkinter as tk
from .atalhos import Atalhos
from .config import ler_cfg
from .constantes import ALT, CHAVE, LARG, MAC, VERSAO
from .consumo import Consumo
from .desktop import MonitorDesktop
from .eventos import Estado, Leitor
from .sistema_win import definir_inicio, inicia_com_windows
from .sprites import MASCOTES
from .tema import aplicar_tema
from .util import CABECAS, PESCOCOS, ROSTOS
from .movimento import MovimentoMixin
from .ciclo import CicloMixin
from .desenho import DesenhoMixin
from .info import InfoMixin
from .aparencia import AparenciaMixin
from .conversa import ConversaMixin
from .cama import CamaMixin
from .janelas import JanelasMixin
from .ferramentas import FerramentasMixin
from .jira_ui import JiraUiMixin
from .trabalho_ui import TrabalhoUiMixin
from .atalhos_ui import AtalhosUiMixin
from .cesta import CestaMixin
from .timer import TimerMixin


class Claudinho(MovimentoMixin, CicloMixin, DesenhoMixin, InfoMixin, AparenciaMixin, ConversaMixin, CamaMixin, JanelasMixin, FerramentasMixin, JiraUiMixin, TrabalhoUiMixin, AtalhosUiMixin, CestaMixin, TimerMixin):
    def __init__(self):
        self.estado = Estado()
        self.leitor = Leitor(self.estado)
        self.consumo = Consumo()
        self.desktop = MonitorDesktop()
        cfg = self.cfg = ler_cfg()
        aplicar_tema(cfg.get('tema_janelas', 'claro'), cfg.get('tema_baloes', 'escuro'))
        self.sprite = MASCOTES.get(cfg.get('mascote'), MASCOTES['claudinho'])
        self.cabeca, self.rosto = cfg.get('cabeca', 'nenhum'), cfg.get('rosto', 'nenhum')
        self.pescoco = cfg.get('pescoco', 'nenhum')
        self.escala = min(1.6, max(0.5, float(cfg.get('tamanho', 1.0))))
        self.tela_toda = bool(cfg.get('tela_toda', False))
        self.fixo = bool(cfg.get('fixo', False))
        self.na_cama = False
        self._dormiu_na_cama = False
        self.janela_cama = None
        self.janela_sql = self.janela_ps = self.janela_senhas = self.janela_jira = self.janela_cesta = None
        self.janela_lista_jira = self.janela_atalhos = self.janela_trabalhei = None
        self.menu_aberto = False
        self.sem_balao_ate = 0.0
        self.fila_main, self.fila_hk = queue.Queue(), queue.Queue()
        self.jira = {'itens': None, 'erro': '', 'buscando': False}
        self.prox_jira = time.time() + 20
        self.placar, self.cesta_cool = 0, 0.0
        self.hk_itens, self.hk_erros, self.hk_mtime = [], [], []
        self.prox_hk = time.time() + 3
        self.atalhos = Atalhos(self.fila_hk)
        self._sono = False
        # animações extras (cada uma guarda quando começou / até quando vai)
        agora0 = time.time()
        self.cafe_ate, self.prox_cafe = 0.0, agora0 + 120
        self.espreguica = 0.0
        self.tropeco = 0.0
        self.confete = 0.0
        self.carinho_ate = 0.0
        self.biscoito = 0.0
        self.alerta_ate = 0.0
        self.festejados = set()
        # interações
        self.cliques = []
        self.vel = (0.0, 0.0)
        self.afago = {'x': None, 'dir': 0, 'viradas': []}
        self.prox_seguir = agora0 + 5
        self.timer = None  # {'fim': t, 'tipo': 'lembrete' | 'foco' | 'pausa', 'min': n}
        self._mons = (0.0, None)
        self.aberto = False
        self.mudo = bool(cfg.get('mudo', False))
        self.comentarios = True
        self.agendar_comentario()
        self.quadro = 0
        self.ultima_leitura = 0
        self.arraste = (0, 0, 0, 0, False)
        self.segurando = False  # no colo do mouse
        self.queda = None  # caindo de volta para a barra: {'vy', 't', 'chao'}
        self.frase_pouso = None
        self.mov, self.agito, self.tonto_ate = (0.0, 0, 0), 0.0, 0.0  # sacudida = fica tonto
        self.fechando = 0.0  # quando começou a fechar o notebook (acabou a vez)
        self.andando = None  # passeio em curso: {'alvo': x, 'dir': -1 ou 1}
        self.prox_passeio = time.time() + 3
        self.esticar = 0.0  # quando esticar as pernas depois de acabar um trabalho
        self.ult_passo = time.time()

        r = self.raiz = tk.Tk()
        r.title('Claudinho')
        r.overrideredirect(True)
        r.attributes('-topmost', True)
        if MAC:
            # no Mac a transparência é da janela inteira, sem cor-chave
            fundo = 'systemTransparent'
            r.attributes('-transparent', True)
        else:
            fundo = CHAVE
            try:
                r.attributes('-transparentcolor', CHAVE)
            except tk.TclError:
                pass
        r.configure(bg=fundo)
        # (ox, oy) é o canto de cima da área inteira (LARG x ALT); no Mac a janela encolhe para o
        # canto de baixo à direita quando não há balão, para não segurar cliques de quem está atrás
        self.ox, self.oy = self.posicao_inicial()
        self.tamanho = (LARG, ALT)

        self.tela = tk.Canvas(r, width=LARG, height=ALT, bg=fundo, highlightthickness=0, bd=0)
        self.aplicar_geometria()
        self.tela.bind('<ButtonPress-1>', self.pegar)
        self.tela.bind('<B1-Motion>', self.arrastar)
        self.tela.bind('<ButtonRelease-1>', self.soltar)
        self.tela.bind('<Button-3>', self.menu)
        if MAC:  # botão direito no Mac
            self.tela.bind('<Button-2>', self.menu)
            self.tela.bind('<Control-Button-1>', self.menu)
        # passar o mouse por cima mostra o resumo; sem mouse, só o boneco
        self.sobre = False
        self.pulo = 0.0  # quando terminou (ele pula)
        self.pisca_ate = 0.0
        self.prox_pisca = time.time() + 2.5
        self.tela.bind('<Enter>', lambda e: self.pairar(True))
        self.tela.bind('<Leave>', lambda e: self.pairar(False))
        # some em reunião/apresentação (app em tela cheia) e quando você pede
        self.escondido = False
        self.esconder_ate = 0.0
        self.ultima_checagem = 0.0
        # sono de verdade e clique duplo
        self.ultimo_evento = time.time()
        self.fala_txt, self.fala_ate = '', 0.0
        self.clique_pendente = None
        self.ignorar_soltar = False
        self.tela.bind('<Double-Button-1>', self.duplo)
        self.tela.bind('<Motion>', self.mexer_mouse)
        self.tela.bind('<MouseWheel>', lambda e: self.mudar_tamanho(self.escala + (0.1 if e.delta > 0 else -0.1)))
        self.tela.bind('<Button-4>', lambda e: self.mudar_tamanho(self.escala + 0.1))  # rodinha no Linux
        self.tela.bind('<Button-5>', lambda e: self.mudar_tamanho(self.escala - 0.1))

        def novo_menu(pai):
            return tk.Menu(pai, tearoff=0)
        self.cardapio = c0 = novo_menu(r)
        c0.add_command(label='Abrir o Claude', command=self.abrir_app)
        c0.add_command(label='Conversar com ele (clique)', command=self.abrir_conversa)
        c0.add_command(label='Abrir / fechar a lista', command=self.alternar)
        c0.add_separator()

        # Aparência: acessórios e tamanho
        self.var_cabeca = tk.StringVar(value=self.cabeca)
        self.var_rosto = tk.StringVar(value=self.rosto)
        self.var_pescoco = tk.StringVar(value=self.pescoco)
        self.var_sazonal = tk.BooleanVar(value=self.cfg.get('sazonal', True))
        self.var_pijama = tk.BooleanVar(value=self.cfg.get('pijama', True))
        apar = novo_menu(c0)
        self.var_mascote = tk.StringVar(value=self.cfg.get('mascote', 'claudinho'))
        masc = novo_menu(apar)
        for chave, nome in (('claudinho', 'Claudinho (o Clawd laranja)'), ('galinha', 'Galinha'), ('gato', 'Gatinho')):
            masc.add_radiobutton(label=nome, value=chave, variable=self.var_mascote,
                                 command=lambda: self.trocar_mascote(self.var_mascote.get()))
        apar.add_cascade(label='Mascote', menu=masc)
        self.var_tema_j = tk.StringVar(value=self.cfg.get('tema_janelas', 'claro'))
        self.var_tema_b = tk.StringVar(value=self.cfg.get('tema_baloes', 'escuro'))
        tema = novo_menu(apar)
        for titulo, var, chave in (('Janelas (SQL, senhas, Jira…)', self.var_tema_j, 'janelas'),
                                   ('Balões e caixa de conversa', self.var_tema_b, 'baloes')):
            sub_t = novo_menu(tema)
            for valor, nome in (('claro', 'Claro'), ('escuro', 'Escuro')):
                sub_t.add_radiobutton(label=nome, value=valor, variable=var,
                                      command=lambda c=chave, v=var: self.mudar_tema(**{c: v.get()}))
            tema.add_cascade(label=titulo, menu=sub_t)
        apar.add_cascade(label='Tema', menu=tema)
        apar.add_separator()
        for titulo, itens, var in (('Cabeça', CABECAS, self.var_cabeca), ('Rosto', ROSTOS, self.var_rosto),
                                   ('Pescoço', PESCOCOS, self.var_pescoco)):
            sub = novo_menu(apar)
            for chave, nome in itens:
                sub.add_radiobutton(label=nome, value=chave, variable=var, command=self.trocar_acessorio)
            apar.add_cascade(label=titulo, menu=sub)
        self.var_tamanho = tk.DoubleVar(value=self.escala)
        tam = novo_menu(apar)
        for f, nome in ((0.6, 'Mini (60%)'), (0.8, 'Pequeno (80%)'), (1.0, 'Normal'), (1.3, 'Grande (130%)'),
                        (1.6, 'Gigante (160%)')):
            tam.add_radiobutton(label=nome, value=f, variable=self.var_tamanho,
                                command=lambda: self.mudar_tamanho(self.var_tamanho.get()))
        tam.add_separator()
        tam.add_command(label='Dica: gire a rodinha do mouse em cima dele', state='disabled')
        apar.add_cascade(label='Tamanho', menu=tam)
        apar.add_separator()
        apar.add_command(label='Sortear um visual', command=self.sortear_visual)
        apar.add_checkbutton(label='Visual da estação (Natal, aniversário)', variable=self.var_sazonal,
                             command=self.trocar_acessorio)
        apar.add_checkbutton(label='Touca de dormir à noite', variable=self.var_pijama, command=self.trocar_acessorio)
        apar.add_command(label='Meu aniversário…', command=self.pedir_aniversario)
        c0.add_cascade(label='Aparência', menu=apar)

        # Jeito dele: som, comentários, onde anda, sono
        comp = self.menu_comp = novo_menu(c0)
        comp.add_command(label='Silenciar sons', command=self.alternar_som)
        self.i_som = comp.index('end')
        comp.add_command(label='Parar de comentar', command=self.alternar_comentarios)
        self.i_coment = comp.index('end')
        comp.add_command(label='Esconder por 1 hora', command=self.esconder_1h)
        comp.add_separator()
        self.var_tela_toda = tk.BooleanVar(value=self.tela_toda)
        comp.add_checkbutton(label='Andar pela tela toda', variable=self.var_tela_toda, command=self.alternar_tela_toda)
        self.var_fixo = tk.BooleanVar(value=self.fixo)
        comp.add_checkbutton(label='Fixar aqui (não passear)', variable=self.var_fixo, command=self.alternar_fixo)
        comp.add_separator()
        comp.add_command(label='Dormir agora', command=self.ir_dormir)
        cama = novo_menu(comp)
        cama.add_command(label='Colocar a caminha', command=self.colocar_cama)
        cama.add_command(label='Ir pra caminha agora', command=lambda: self.ir_pra_cama(dormir=False))
        cama.add_separator()
        cama.add_command(label='Aumentar', command=lambda: self.tamanho_cama(1.2))
        cama.add_command(label='Diminuir', command=lambda: self.tamanho_cama(1 / 1.2))
        cama.add_command(label='Tamanho normal', command=lambda: self.tamanho_cama(None))
        cama.add_separator()
        cama.add_command(label='Tirar a caminha', command=self.tirar_cama)
        comp.add_cascade(label='Caminha (ninho, para a galinha)', menu=cama)
        c0.add_cascade(label='Jeito dele', menu=comp)

        # Ferramentas: o que você guarda e roda
        ferr = novo_menu(c0)
        self.sub_ps, self.sub_senhas, self.sub_jira = novo_menu(ferr), novo_menu(ferr), novo_menu(ferr)
        ferr.add_cascade(label='Comandos PowerShell', menu=self.sub_ps)
        ferr.add_cascade(label='Senhas', menu=self.sub_senhas)
        ferr.add_command(label='Guardador de SQL…', command=self.abrir_sql)
        hk = novo_menu(ferr)
        hk.add_command(label='Editar atalhos extras (.hk)…', command=self.editar_atalhos)
        hk.add_command(label='Recarregar agora', command=lambda: self.carregar_atalhos(avisar=True))
        hk.add_command(label='Ver atalhos ligados', command=self.ver_atalhos)
        hk.add_separator()
        hk.add_command(label='Atalhos das funcionalidades…', command=self.configurar_atalhos)
        ferr.add_cascade(label='Atalhos de teclado', menu=hk)
        ferr.add_command(label='No que trabalhei hoje…', command=self.abrir_trabalhei)
        ferr.add_cascade(label='Jira (meus DEC)', menu=self.sub_jira)
        lemb = novo_menu(ferr)
        for n in (5, 15, 25, 50):
            lemb.add_command(label=f'Me lembra em {n} min', command=lambda n=n: self.iniciar_timer('lembrete', n))
        lemb.add_separator()
        lemb.add_command(label='Pomodoro (25 min de foco + 5 de pausa)', command=lambda: self.iniciar_timer('foco', 25))
        lemb.add_command(label='Cancelar', command=self.cancelar_timer)
        ferr.add_cascade(label='Lembrete / Pomodoro', menu=lemb)
        c0.add_cascade(label='Ferramentas', menu=ferr)

        # Diversão
        div = novo_menu(c0)
        self.var_cesta = tk.BooleanVar(value=bool(self.cfg.get('cesta', False)))
        div.add_checkbutton(label='Cesta de basquete (me joga nela!)', variable=self.var_cesta, command=self.alternar_cesta)
        div.add_command(label='Girar a cesta (virar pro outro lado)', command=self.girar_cesta)
        div.add_command(label='Aumentar a cesta', command=lambda: self.tamanho_cesta(1.2))
        div.add_command(label='Diminuir a cesta', command=lambda: self.tamanho_cesta(1 / 1.2))
        div.add_command(label='Tamanho normal da cesta', command=lambda: self.tamanho_cesta(None))
        div.add_command(label='Zerar o placar', command=self.zerar_placar)
        div.add_separator()
        div.add_command(label='Dar um biscoito', command=self.dar_biscoito)
        c0.add_cascade(label='Diversão', menu=div)

        c0.add_separator()
        if sys.platform == 'win32':
            self.var_inicio = tk.BooleanVar(value=inicia_com_windows())
            c0.add_checkbutton(label='Iniciar com o Windows', variable=self.var_inicio,
                               command=lambda: definir_inicio(self.var_inicio.get()))
        c0.add_command(label='Procurar atualização (GitHub)…', command=self.procurar_atualizacao)
        c0.add_command(label=f'Claudinho {VERSAO}', state='disabled')
        c0.add_command(label='Fechar o Claudinho', command=self.sair)
        if not (sys.platform == 'win32' or MAC):  # no Linux o menu não trava: avisa quando fechar
            c0.bind('<Unmap>', lambda e: self.menu_fechou())

        if self.cfg.get('cesta'):
            self.mostrar_cesta()
        self.carregar_atalhos()
        self.mostrar_cama()
        self.passo()
