"""info: parte do Claudinho (ver claudinho_app/__init__.py)."""
import time
from .constantes import AMARELO, COR_MODO, FONTE, LARANJA, NOME_MODO, VERDE, VERMELHO
from .consumo import tokens_fmt
from .tema import APAGADO, B_BORDA, FUNDO_BALAO, TEXTO
from .util import curto, info_pc, tempo, tempo_fmt


class InfoMixin:
    def resumo(self, vivas, agora):
        """Balão fechado: a sessão mais urgente e quantas mais há. Linhas: (texto, cor, negrito)."""
        if not vivas:
            return []
        s = vivas[0]
        m = s.modo_atual(agora)
        out = []
        if m == 'atencao':
            out.append(('Precisa de você', AMARELO, True))
            out.append((curto(f'{s.projeto} · {s.aviso}', 50), TEXTO, False))
        elif m == 'erro':
            out.append(('Deu erro', VERMELHO, True))
            out.append((curto(f'{s.projeto} · {s.aviso}', 50), TEXTO, False))
        elif m == 'suavez':
            out.append(('Sua vez', VERDE, True))
            out.append((curto(f'{s.projeto} · {s.nome()}', 50), APAGADO, False))
        else:
            out.append((curto(f'{s.projeto} · {s.nome()}', 50), TEXTO, True))
            ags = sorted(s.agentes.values(), key=lambda g: g['desde'], reverse=True)
            if ags:
                out.append((curto(f"{ags[0]['tipo']}: {ags[0]['fala']}", 50), LARANJA, False))
            else:
                out.append((f'Trabalhando · {tempo(agora - s.desde)}', APAGADO, False))
        outras = vivas[1:]
        n_atencao = sum(1 for x in outras if x.modo_atual(agora) in ('atencao', 'erro'))
        n_trab = sum(1 for x in outras if x.modo_atual(agora) == 'trabalhando')
        n_vez = sum(1 for x in outras if x.modo_atual(agora) == 'suavez')
        extra = []
        if n_atencao:
            extra.append(f'+{n_atencao} esperando você')
        if n_trab:
            extra.append(f'+{n_trab} trabalhando')
        if n_vez:
            extra.append(f'+{n_vez} sua vez')
        if extra:
            out.append((' · '.join(extra), AMARELO if n_atencao else APAGADO, False))
        return out

    def lista(self, vivas, agora):
        """Balão aberto: as sessões agrupadas por projeto."""
        if not vivas:
            return [('Nenhuma sessão ativa', APAGADO, False)]
        grupos = {}
        for s in vivas:  # já vem por urgência: o projeto mais urgente fica em cima
            grupos.setdefault(s.projeto, []).append(s)
        out = []
        for projeto, sessoes in grupos.items():
            out.append((projeto, TEXTO, True))
            for s in sessoes:
                m = s.modo_atual(agora)
                out.append((('●', COR_MODO[m]), f' {NOME_MODO[m]:<16}' + curto(s.nome(), 30), TEXTO))
                if m in ('atencao', 'erro'):
                    out.append(('      ' + curto(s.aviso, 46), COR_MODO[m], False))
                elif m == 'trabalhando':
                    for g in sorted(s.agentes.values(), key=lambda g: g['desde'])[:3]:
                        out.append((curto(f"      ↳ {g['tipo']} · {g['fala']}", 46) + f" · {tempo(agora - g['desde'])}", APAGADO, False))
        return out[:8]

    def linhas_jira(self, completo=False):
        j = self.jira
        if not self.jira_configurado():
            return [('Jira DEC', APAGADO, True), ('falta configurar (botão direito > Ferramentas > Jira)', APAGADO, False)] \
                if completo else []
        if j['itens'] is None:
            txt = j['erro'] or 'buscando…'
            return [('Jira DEC', APAGADO, True), (txt, APAGADO, False)] if completo else (
                [(f'Jira: {txt}', APAGADO, False)] if j['erro'] else [])
        itens = j['itens']
        if not completo:
            return [(f'Jira: {len(itens)} DEC pra você', LARANJA, False)] if itens else []
        ativas = [i.get('sprint') for i in itens if i.get('sprint_estado') == 'active']
        sprint = max(set(ativas), key=ativas.count) if ativas else ''
        out = [(f'Jira · DEC pra você ({len(itens)})' + (f' · {curto(sprint, 24)}' if sprint else ''), APAGADO, True)]
        for it in itens[:6]:
            extra = '' if it.get('sprint') == sprint else f" · {curto(it.get('sprint') or 'sem sprint', 18)}"
            out.append((f"{it['chave']} · {it['status']} · {curto(it['resumo'], 30)}{extra}", TEXTO, False))
        if len(itens) > 6:
            out.append((f'… e mais {len(itens) - 6}', APAGADO, False))
        if not itens:
            out.append(('nenhum em aberto', TEXTO, False))
        if j['erro']:
            out.append((f"última busca falhou: {j['erro']}", APAGADO, False))
        return out

    def linhas_basquete(self, completo=False):
        if not self.janela_cesta or not (self.placar or completo):
            return []
        if not completo:
            return [(f'Basquete: {self.placar} {"cesta" if self.placar == 1 else "cestas"}', APAGADO, False)]
        return [('Basquete', APAGADO, True),
                (f"{self.placar} agora · recorde {self.cfg.get('cesta_recorde', 0)}", TEXTO, False)]

    def linhas_timer(self):
        tm = self.timer
        n = self.pomodoros_hoje()
        if not tm:
            return [(f'Pomodoro: {n} hoje', APAGADO, False)] if n else []
        falta = max(0, tm['fim'] - time.time())
        relogio = f'{int(falta // 60)}:{int(falta % 60):02d}'
        nome = {'lembrete': 'Lembrete', 'foco': 'Pomodoro · foco', 'pausa': 'Pomodoro · pausa'}[tm['tipo']]
        extra = f' · {n} hoje' if tm['tipo'] != 'lembrete' else ''
        return [(f'{nome}: faltam {relogio}{extra}', VERDE if tm['tipo'] == 'pausa' else LARANJA, False)]

    def linhas_pc(self):
        bat, tomada, ligado = info_pc()
        partes = [time.strftime('%H:%M')]
        if bat is not None:
            partes.append(f"bateria {bat}%{' (carregando)' if tomada else ''}")
        if ligado:
            partes.append(f'PC ligado há {tempo_fmt(ligado)}')
        return [('Seu PC', APAGADO, True), (' · '.join(partes), TEXTO, False)]

    def linhas_desktop(self, completo=False):
        d = self.desktop
        if not d.ligado or not (d.aberto or d.dia['foco'] > 0):
            return []
        estado = 'respondendo' if d.trabalhando else 'aberto' if d.aberto else 'fechado'
        out = [('Claude Desktop', APAGADO, True),
               (f"{estado} · em foco {tempo_fmt(d.dia['foco'])} hoje · ~{d.dia['respostas']} respostas", TEXTO, False)]
        if completo:
            n = d.dia['respostas']
            if n:
                out.append((f"resposta mais longa {int(d.dia.get('maior', 0))} s · média {int(d.dia.get('soma', 0) / n)} s",
                            TEXTO, False))
            sem = d.semana()
            seq = d.sequencia()
            out.append(('#barras', 'semana ', sem, f" {tempo_fmt(sum(sem) * 60)} em foco"
                        + (f" · {seq} {'dia' if seq == 1 else 'dias'} seguidos" if seq else '')))
            out.append((f'CPU do app agora: {d.cpu:.0f}%', APAGADO, False))
        return out

    def linhas_consumo(self, completo=False):
        """Tokens de hoje e do mês e o modelo que mais respondeu no mês."""
        c = self.consumo.resumo()
        if not c['achou'] or not (c['mes'][1] or completo and any(c['semana'])):
            return []
        if not completo:
            return [(f"Claude Code hoje: {tokens_fmt(c['hoje'][0])} tokens · {c['hoje'][1]} respostas", APAGADO, False)]
        out = [('Seu consumo', APAGADO, True),
               (f"Hoje: {tokens_fmt(c['hoje'][0])} tokens · {c['hoje'][1]} respostas", TEXTO, False),
               (f"Mês: {tokens_fmt(c['mes'][0])} tokens · {c['mes'][1]} respostas", TEXTO, False)]
        if c['favorito']:
            out.append((f"Modelo favorito: {c['favorito'][0]} ({c['favorito'][1]}% das respostas)", LARANJA, False))
        out.append(('#barras', '7 dias ', c['semana'], f" {tokens_fmt(sum(c['semana']))} tokens"))
        return out

    def balao(self, direita, base, linhas, modo):
        c = self.tela
        lh = 17
        pad = 9
        fonte = (FONTE, 9)
        ids = []
        y = base - pad - lh * len(linhas) + lh // 2
        maior = 0
        for linha in linhas:
            if linha[0] == '#barras':  # mini gráfico: rótulo, 7 barrinhas e um texto depois
                _, rotulo, valores, depois = linha
                a = c.create_text(0, y, text=rotulo, fill=TEXTO, anchor='w', font=fonte)
                xx = c.bbox(a)[2] + 2
                topo = max(valores) or 1
                ids.append(a)
                for i, v in enumerate(valores):
                    hb = max(2, round(v / topo * 12))
                    ids.append(c.create_rectangle(xx, y + 6 - hb, xx + 5, y + 6, fill=LARANJA if i == 6 else '#8A8A8A',
                                                  outline=''))
                    xx += 7
                b = c.create_text(xx + 2, y, text=depois, fill=TEXTO, anchor='w', font=fonte)
                ids.append(b)
                maior = max(maior, c.bbox(b)[2])
                y += lh
                continue
            if isinstance(linha[0], tuple):  # linha com bolinha de cor na frente
                (bolinha, cor_b), texto, cor = linha
                a = c.create_text(0, y, text=bolinha, fill=cor_b, anchor='w', font=fonte)
                bb = c.bbox(a)
                b = c.create_text(bb[2] - bb[0], y, text=texto, fill=cor, anchor='w', font=fonte)
                ids += [a, b]
                largura = c.bbox(b)[2]
            else:
                texto, cor, negrito = linha
                a = c.create_text(0, y, text=texto, fill=cor, anchor='w', font=(fonte[0], fonte[1], 'bold' if negrito else 'normal'))
                limite = direita - 4 - 2 * pad
                while len(texto) > 6 and c.bbox(a)[2] - c.bbox(a)[0] > limite:  # não cabe: corta com reticências
                    texto = texto[:-4].rstrip() + '…'
                    c.itemconfigure(a, text=texto)
                ids.append(a)
                bb = c.bbox(a)
                largura = bb[2] - bb[0]
            maior = max(maior, largura)
            y += lh
        largura = min(maior + 2 * pad, direita - 4)
        esquerda = direita - largura
        topo = base - lh * len(linhas) - 2 * pad
        borda = AMARELO if modo == 'atencao' and self.quadro % 6 < 3 else B_BORDA
        self.retangulo_redondo(esquerda, topo, direita, base, 10, FUNDO_BALAO, borda)
        c.create_polygon(direita - 2, base - 22, direita + 8, base - 14, direita - 2, base - 10, fill=FUNDO_BALAO, outline=FUNDO_BALAO)
        for i in ids:
            c.move(i, esquerda + pad, 0)
            c.tag_raise(i)

    def retangulo_redondo(self, x1, y1, x2, y2, r, fundo, borda):
        p = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.tela.create_polygon(p, smooth=True, fill=fundo, outline=borda, width=2)
