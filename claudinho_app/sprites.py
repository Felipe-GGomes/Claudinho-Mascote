"""sprites: parte do Claudinho (ver claudinho_app/__init__.py)."""
from .constantes import LARANJA


# O Clawd: os pixels do boneco que o Claude Code desenha ao abrir (caracteres de quadrante, cada
# pixel duas vezes mais alto que largo, como uma célula de terminal), separados em corpo, braços
# e pernas para cada parte mexer. Arte e jeito de animar adaptados do projeto Claudinho de
# Luis Roberto (github.com/Lu1sR0/claudinho, licença MIT). Clawd é marca da Anthropic.
#   trabalhando: quica rápido, olha para o lado, braços digitando e pernas alternando
#   atencao:     balança, olha para você, braço direito erguido acenando e um "!" piscando
#   suavez:      pula quando termina e fica com o joinha
#   ocioso:      olhos fechados, afundado, "z" subindo
#   mouse por cima: acena; parado, os olhos seguem o mouse


def _clawd():
    linhas = [' ▐▛███▜▌', '▝▜█████▛▘', '  ▘▘ ▝▝']
    quad = {' ': (0, 0, 0, 0), '█': (1, 1, 1, 1), '▐': (0, 1, 0, 1), '▌': (1, 0, 1, 0), '▛': (1, 1, 1, 0),
            '▜': (1, 1, 0, 1), '▝': (0, 1, 0, 0), '▘': (1, 0, 0, 0)}
    px = [(i * 2 + (k & 1), j * 2 + (k >> 1)) for j, l in enumerate(linhas) for i, c in enumerate(l)
          for k, v in enumerate(quad[c]) if v]
    x0, y0 = min(p[0] for p in px), min(p[1] for p in px)
    pix = [(x - x0, y - y0) for x, y in px]
    bracos = [p for p in pix if p[1] == 2 and (p[0] < 2 or p[0] > 13)]
    pernas = [p for p in pix if p[1] == 4]
    corpo = [p for p in pix if p not in bracos and p not in pernas]
    return corpo, bracos, pernas


CORPO, BRACOS, PERNAS = _clawd()


OLHOS = [(4, 1), (11, 1)]


def _galinha():
    """A galinha: mesma grade 16x5 do Clawd, de frente. Cabeça menor, corpo de pera (mais largo embaixo),
    crista descendo pela testa, bico de duas cores e asinhas coladas nas laterais."""
    corpo, cores = [], {}
    for x in range(6, 10):
        corpo.append((x, 0))
        cores[(x, 0)] = '#E5534B'  # crista
    for x in range(3, 13):
        corpo.append((x, 1))
    for x in (3, 12):
        cores[(x, 1)] = '#EFE7DA'
    for x in (7, 8):
        cores[(x, 1)] = '#E5534B'  # a crista desce até a testa
        cores[(x, 2)] = '#F2A93B'  # bico
    for x in range(2, 14):
        corpo.append((x, 2))
        corpo.append((x, 3))
        cores[(x, 3)] = '#EFE7DA' if x in (2, 3, 12, 13) else '#EAE1D2'  # sombra da barriga
    for x in (2, 13):
        cores[(x, 2)] = '#EFE7DA'
    bracos = [(1, 2), (1, 3), (14, 2), (14, 3)]  # asinhas pendentes nas laterais
    pernas = [(5, 4), (10, 4)]  # galinha tem duas pernas (o Clawd é que tem quatro)
    return dict(corpo=corpo, bracos=bracos, pernas=pernas, olhos=OLHOS, cor='#FBF7EF', cores=cores,
                cor_bracos='#E6D9C6', cor_pernas='#F2A93B', nome='Galinha', olho_alto=0.55, bate_asas=True)


def _gato():
    """O gatinho: gato laranja de listras, orelhas pontudas, focinho claro, e um rabo grosso que balança."""
    corpo, cores = [(3, 0), (12, 0)], {}  # orelhas: duas pontas finas (o pixel é alto e estreito)
    for x in range(3, 13):
        corpo.append((x, 1))
    for x in range(2, 14):
        corpo.append((x, 2))
    for x in range(3, 13):
        corpo.append((x, 3))
    for x in (6, 9):
        cores[(x, 1)] = '#B8662A'  # listras da testa
    for x in (2, 13):
        cores[(x, 2)] = '#B8662A'  # listras das bochechas
    for x in (6, 9):
        cores[(x, 2)] = '#F6E3C8'  # focinho claro
    for x in (7, 8):
        cores[(x, 2)] = '#F28FA8'  # nariz
    for x in range(5, 11):
        cores[(x, 3)] = '#F6E3C8'  # barriguinha
    bracos = []  # gato anda em quatro patas: sem braços (as patas da frente levantam no lugar)
    pernas = [(5, 4), (10, 4), (6, 4), (9, 4)]
    cr, es = '#D98A45', '#B8662A'
    rabo = [(14, 3, cr, False), (15, 3, es, False), (14, 4, cr, False), (15, 4, cr, False), (15, 2, es, True)]
    return dict(corpo=corpo, bracos=bracos, pernas=pernas, olhos=OLHOS, cor='#E9A15B', cores=cores,
                cor_bracos='#E9A15B', cor_pernas=cr, nome='Gato', extras=rabo, olho_alto=0.7, patas_braco=True)


MASCOTES = {'claudinho': dict(corpo=CORPO, bracos=BRACOS, pernas=PERNAS, olhos=OLHOS, cor=LARANJA, cores={},
                              cor_bracos=LARANJA, cor_pernas=LARANJA, nome='Claudinho'),
            'galinha': _galinha(), 'gato': _gato()}


FRASES_GALINHA = ['có có có!', 'cocoricó!', 'tô ciscando aqui', 'bica bica bica', 'sem ovo hoje, só código', 'có? ah, é commit']


FRASES_GATO = ['miau', 'prrrr…', 'derrubei um copo, foi sem querer', 'tô no teclado, não ligue', 'quero colo… ou ração', 'sentei no seu commit']


CW, CH = 16, 5  # o Clawd em pixels (largura, altura)
