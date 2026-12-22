"""tema: parte do Claudinho (ver claudinho_app/__init__.py)."""
import sys
import tkinter as tk
from .constantes import LARANJA


FUNDO_BALAO = '#1F1F1F'


# visual das janelas de ferramenta e dos balões: dois temas cada, trocáveis no menu (Aparência > Tema)
PALETA_J = {
    'claro': dict(fundo='#FAF6F2', campo='#FFFFFF', texto='#2B2623', apagado='#8A7F76', borda='#E3D8CF', botao='#EDE5DD',
                  sobre='#E2D6CB', sel='#F8DCCD', hover='#C4623F', zebra='#FBF8F5', destaque='#B4532F'),
    'escuro': dict(fundo='#1E1B19', campo='#2A2623', texto='#F0E9E2', apagado='#A0948A', borda='#3D3733', botao='#37312D',
                   sobre='#463E39', sel='#5A3A2D', hover='#E58A6A', zebra='#24201E', destaque='#F0A583'),
}


PALETA_B = {
    'escuro': dict(fundo='#1F1F1F', texto='#F2F2F2', apagado='#A8A8A8', borda='#3A3A3A', campo='#2C2C2C', sobre='#3A3A3A'),
    'claro': dict(fundo='#FFFDFB', texto='#2B2623', apagado='#7A7068', borda='#DDD1C7', campo='#F1EAE3', sobre='#E5DCD3'),
}


J_FONTE = ('Segoe UI', 10) if sys.platform == 'win32' else None


TEMA_J = 'claro'


FUNDO_BALAO, TEXTO, APAGADO, B_BORDA, B_CAMPO, B_SOBRE = '#1F1F1F', '#F2F2F2', '#A8A8A8', '#3A3A3A', '#2C2C2C', '#3A3A3A'


J_FUNDO = J_CAMPO = J_TEXTO = J_APAGADO = J_BORDA = J_BOTAO = J_BOTAO_SOBRE = J_SEL = J_HOVER = J_ZEBRA = J_DESTAQUE = ''


def estilo_menu(m):
    """Pinta um menu (e os submenus) com o tema das janelas."""
    try:
        m.config(bg=J_CAMPO, fg=J_TEXTO, activebackground=LARANJA, activeforeground='white',
                 disabledforeground=J_APAGADO, selectcolor=J_TEXTO, bd=1, relief='flat')
        for f in m.winfo_children():
            if f.winfo_class() == 'Menu':
                estilo_menu(f)
    except tk.TclError:
        pass


NOMES_TEMA = ('TEMA_J', 'FUNDO_BALAO', 'TEXTO', 'APAGADO', 'B_BORDA', 'B_CAMPO', 'B_SOBRE', 'J_FUNDO', 'J_CAMPO', 'J_TEXTO',
              'J_APAGADO', 'J_BORDA', 'J_BOTAO', 'J_BOTAO_SOBRE', 'J_SEL', 'J_HOVER', 'J_ZEBRA', 'J_DESTAQUE')


def aplicar_tema(janelas='claro', baloes='escuro'):
    """Troca as cores globais. Tudo o que for desenhado depois já usa o tema novo."""
    global TEMA_J, FUNDO_BALAO, TEXTO, APAGADO, B_BORDA, B_CAMPO, B_SOBRE
    global J_FUNDO, J_CAMPO, J_TEXTO, J_APAGADO, J_BORDA, J_BOTAO, J_BOTAO_SOBRE, J_SEL, J_HOVER, J_ZEBRA, J_DESTAQUE
    j = PALETA_J.get(janelas) or PALETA_J['claro']
    b = PALETA_B.get(baloes) or PALETA_B['escuro']
    TEMA_J = janelas if janelas in PALETA_J else 'claro'
    J_FUNDO, J_CAMPO, J_TEXTO, J_APAGADO, J_BORDA = j['fundo'], j['campo'], j['texto'], j['apagado'], j['borda']
    J_BOTAO, J_BOTAO_SOBRE, J_SEL, J_HOVER, J_ZEBRA, J_DESTAQUE = j['botao'], j['sobre'], j['sel'], j['hover'], j['zebra'], j['destaque']
    FUNDO_BALAO, TEXTO, APAGADO = b['fundo'], b['texto'], b['apagado']
    B_BORDA, B_CAMPO, B_SOBRE = b['borda'], b['campo'], b['sobre']
    # os outros módulos importaram estes nomes por valor: repassa os valores novos para eles
    valores = {n: globals()[n] for n in NOMES_TEMA}
    for nome, mod in list(sys.modules.items()):
        if nome.startswith(__package__ + '.') and mod is not None and mod is not sys.modules[__name__]:
            d = mod.__dict__
            for k, v in valores.items():
                if k in d:
                    d[k] = v


aplicar_tema()
