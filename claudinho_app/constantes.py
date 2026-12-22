"""constantes: parte do Claudinho (ver claudinho_app/__init__.py)."""
import os
import queue
import sys


DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # a pasta do claudinho.pyw (onde ficam os dados)
ARQ_PYW = os.path.join(DIR, 'claudinho.pyw')


ARQ = os.path.join(DIR, 'eventos.jsonl')


POS = os.path.join(DIR, 'claudinho.pos.json')


PORTA_UNICA = 47781  # só fora do Windows; no Windows a trava é um mutex


PORTA_HTTP = 47790  # onde os hooks entregam: http://127.0.0.1:47790/evento


CHEGADAS = queue.Queue()


LARANJA = '#D97757'


ESCURO = '#2B1A14'


AMARELO = '#F2C14E'


VERDE = '#5BB974'


CHAVE = '#010203'  # cor que vira transparente (Windows)


MAC = sys.platform == 'darwin'


FONTE = 'Segoe UI' if sys.platform == 'win32' else 'Helvetica Neue' if MAC else 'DejaVu Sans'


VERSAO = '2.1'


LARG, ALT = 440, 460


TROCA_MONITOR = 'alternar'  # barras em alturas diferentes: 'pulo', 'portal' ou 'alternar' (um de cada vez)


PORTAL_DUR = 1.8  # segundos da passagem pelo portal


GRAVIDADE = 2600  # px/s² da queda quando você solta ele


# modo desktop: percebe o app do Claude (conversas normais, não o Code) pelo uso de processador
MODO_DESKTOP = True


DESKTOP_EXE = 'claude.exe'


DESKTOP_IGNORAR = ('\\.local\\bin\\', '\\npm\\', 'node_modules')  # o claude.exe do Claude Code não conta


CPU_COMECOU = 10.0  # % de um núcleo: acima disso por 2 s seguidos = está respondendo


CPU_ACABOU = 4.0    # abaixo disso por 3 s seguidos = terminou


ENVIAR_SOZINHO = False  # True: depois de colar no app do Claude, aperta Enter sozinho


CFG = os.path.join(DIR, 'claudinho.cfg.json')


SQLS = os.path.join(DIR, 'claudinho.sql.json')  # consultas do guardador de SQL


CAMA_W, CAMA_H, CAMA_COLCHAO = 120, 46, 22  # tamanho da caminha e altura do colchão nela  # acessórios escolhidos


AFUNDAR_NA_BARRA = 0  # px que os pés afundam na barra de tarefas (0 = em pé em cima dela)


PW, PH = 5, 10  # tamanho de cada pixel na tela


OLHO = '#1A1A1A'


BRANCO_ESTRELA = '#FFF6D6'


VERMELHO = '#E5534B'


AZUL = '#7FB8E8'


PRIORIDADE = {'atencao': 3, 'erro': 3, 'compactando': 2, 'trabalhando': 2, 'suavez': 1, 'ocioso': 0}


COR_MODO = {'atencao': AMARELO, 'erro': VERMELHO, 'compactando': AZUL, 'trabalhando': LARANJA, 'suavez': VERDE}


NOME_MODO = {'atencao': 'precisa de você', 'erro': 'deu erro', 'compactando': 'compactando', 'trabalhando': 'trabalhando',
             'suavez': 'sua vez'}


SONO_FUNDO = 40 * 60  # sem nenhuma sessão viva há 40 min: deita e dorme de verdade


FRASES = [
    'tô de olho em tudo aqui do canto',
    'pode ir pegar um café, eu aviso',
    'commit pequeno é commit feliz',
    'já leu o handoff de hoje?',
    'se eu pular, é porque terminei',
    'testou antes de subir? só conferindo',
    'menos abas, mais foco',
    'eu não durmo, eu economizo bateria',
    'um passo de cada vez',
    'sem pressa, mas sem pausa',
    'bebe uma água aí',
    'alonga as costas, rapidinho',
    'olha pra longe da tela uns segundos',
    'quem escreve o teste dorme tranquilo',
    'nome bom de variável vale ouro',
]


# o que ele fala quando é pego pelo mouse
FRASES_COLO = ['ei! me põe no chão', 'ei! me solta!', 'aaah, tô voando!', 'cuidado comigo!']


# comentário espontâneo: um a cada 5-10 min, só quando ninguém está precisando de você
COMENTARIO_MIN, COMENTARIO_MAX = 5 * 60, 10 * 60


# pegando fogo: a mesma vez trabalhando há 20 min ou 3+ especialistas ao mesmo tempo (somando as sessões)
FOGO_MIN, FOGO_AGENTES = 20 * 60_000, 3


FOGO = ('#E5534B', '#F28C38', AMARELO)  # base, meio e ponta da chama


# o código de erro que o Claude Code manda quando a vez termina com falha (StopFailure)
ERROS = {
    'rate_limit': 'Bateu o limite do plano',
    'overloaded': 'API sobrecarregada',
    'server_error': 'Erro no servidor da Anthropic',
    'max_output_tokens': 'A resposta passou do limite de tamanho',
    'invalid_request': 'Pedido recusado (contexto cheio?)',
    'authentication_failed': 'O login expirou',
    'oauth_org_not_allowed': 'Organização sem acesso',
    'account_on_hold': 'Conta suspensa',
    'verification_required': 'Precisa verificar a conta',
    'billing_error': 'Problema de cobrança',
    'model_not_found': 'Modelo não encontrado',
    'cloud_credential_error': 'Credencial da nuvem com problema',
}


VELHO_TRABALHO = 30 * 60 * 1000  # sem sinal há 30 min: sai da lista


VELHO_SUAVEZ = 3 * 60 * 60 * 1000  # o ✓ fica até você responder (no máximo 3 h)
