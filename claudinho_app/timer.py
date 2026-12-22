"""timer: parte do Claudinho (ver claudinho_app/__init__.py)."""
import time
from .config import salvar_cfg
from .constantes import SONO_FUNDO


class TimerMixin:
    # lembrete e pomodoro --------------------------------------------------------
    def iniciar_timer(self, tipo, minutos):
        self.timer = {'fim': time.time() + minutos * 60, 'tipo': tipo, 'min': minutos}
        self.alerta_ate = 0
        self.falar({'lembrete': f'beleza, te chamo em {minutos} min', 'foco': 'foco! 25 min valendo',
                    'pausa': 'pausa de 5 min'}[tipo], 2.5)

    def cancelar_timer(self):
        if self.timer:
            self.falar('cancelado', 1.5)
        self.timer = None
        self.alerta_ate = 0

    def pomodoros_hoje(self):
        p = self.cfg.get('pomodoros') or {}
        return p.get(time.strftime('%Y-%m-%d'), 0)

    def checar_timer(self):
        tm = self.timer
        if not tm or time.time() < tm['fim']:
            return
        agora = time.time()
        self.ultimo_evento = max(self.ultimo_evento, agora - SONO_FUNDO + 120)  # acorda para avisar
        if tm['tipo'] == 'lembrete':
            self.timer = None
            self.alerta_ate = agora + 15
            self.falar(f"ei! deu {tm['min']} min!", 15)
        elif tm['tipo'] == 'foco':
            hoje = time.strftime('%Y-%m-%d')
            p = self.cfg.get('pomodoros') or {}
            p = {hoje: p.get(hoje, 0) + 1}
            self.cfg['pomodoros'] = p
            salvar_cfg(self.cfg)
            self.alerta_ate = agora + 8
            self.falar(f'pomodoro {p[hoje]} feito! pausa de 5 min', 8)
            self.timer = {'fim': agora + 5 * 60, 'tipo': 'pausa', 'min': 5}
            if p[hoje] % 4 == 0:
                self.festejar(f'{p[hoje]} pomodoros hoje!')
        else:
            self.alerta_ate = agora + 8
            self.falar('acabou a pausa, bora mais um?', 8)
            self.timer = {'fim': agora + 25 * 60, 'tipo': 'foco', 'min': 25}
        self.tocar('atencao')

    # animações de rotina ----------------------------------------------------------
    def animando(self):
        t = time.time()
        return (t < self.cafe_ate or t - self.espreguica < 1.8 or t - self.tropeco < 1.4 or t - self.confete < 3.2
                or t < self.carinho_ate or t - self.biscoito < 3.6 or t < self.alerta_ate
                or 0 < SONO_FUNDO - (t - self.ultimo_evento) < 7)

    def festejar(self, texto):
        self.confete = time.time()
        self.pulo = time.time()
        self.falar(texto, 4)
        self.tocar('suavez')
