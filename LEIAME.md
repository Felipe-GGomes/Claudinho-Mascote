# Claudinho de mesa

O Clawd (o boneco do Claude Code) no canto da tela, sempre por cima das janelas, acompanhando
todas as sessões do Claude Code abertas na máquina, de qualquer projeto. Em vez de ficar olhando
o terminal, você olha para ele:

| Ele está | Quer dizer |
| --- | --- |
| espiando atrás de um notebook, com três pontinhos na cabeça | trabalhando (um pontinho amarelo por especialista ativo) |
| espiando atrás do notebook com a cabeça pegando fogo | trabalhando pesado: a vez já passa de 20 min ou há 3+ especialistas ao mesmo tempo |
| acenando com a mão erguida e um **!** piscando | precisa de você (permissão, pergunta) |
| fechando o notebook ("ufa! acabei!"), pulando e fazendo joinha | terminou: sua vez |
| tonto, com estrelinhas | a vez terminou em erro (limite do plano, API fora…) |
| se espreguiçando e suando | compactando a conversa |
| de olhos fechados, com "z" | nenhuma sessão ativa (depois de 40 min, deita e dorme) |

- **Mouse por cima**: o resumo da sessão mais urgente e o seu consumo (tokens de hoje e do mês, quantas respostas e o modelo favorito, lidos dos logs em `~/.claude/projects`). **Clique**: a lista por projeto.
  **Clique duplo**: ele pula e fala uma frase. **Arraste** para mudar de lugar: no colo do mouse ele esperneia com olhos ">  <" e pede para descer; sacudido rápido, fica tonto com estrelinhas.
- À toa (sem sessão trabalhando), de vez em quando ele dá uma volta: anda de lado pela tela, para e
  fica onde parou. Com sessão trabalhando, fica no lugar. Quando acaba um trabalho, depois do
  "ufa! acabei!" ele estica as pernas: uma voltinha curta, ida e volta para o mesmo lugar.
- De vez em quando (a cada 5-10 min) ele solta um comentário sozinho: sobre a sessão em andamento,
  a hora do dia ou uma dica. Fica quieto quando alguém precisa de você ou quando está dormindo.
- **Botão direito** (no Mac, Control + clique): menu curto com 4 grupos. **Aparência** (acessórios, tamanho), **Jeito dele** (sons, comentários, esconder, tela toda, fixar, dormir, caminha), **Ferramentas** (PowerShell, senhas, SQL, atalhos .hk, Jira, lembretes) e **Diversão** (cesta, biscoito). Ao abrir o menu, balão, frase e caixa de conversa se fecham para não ficar nada por baixo.
- Some sozinho com app em tela cheia ou apresentação (só no Windows; no Mac use "Esconder por 1 hora").
- Toca um sininho suave quando precisa de você, quando dá erro e quando termina uma vez longa. Os sons são gerados pelo próprio Claudinho (pasta `sons`), bem mais baixos que os bipes do Windows. Botão direito → Jeito dele → Silenciar sons (fica salvo).

Inspirado no projeto Claudinho de Luis Roberto (github.com/Lu1sR0/claudinho, MIT). Clawd é marca
da Anthropic; uso interno.

## Modo desktop (conversas no app do Claude)

Além do Claude Code, ele percebe o **app desktop do Claude** (as conversas normais) no Windows:

- O app gastando processador logo depois de você usar ele = está respondendo (puxa o notebook). Quando o processador volta ao normal = terminou ("ufa! acabei!").
- No balão: se o app está aberto, quanto tempo ficou em foco hoje e quantas respostas (estimado).
- 10 min sem mexer no app, a conversa sai da lista; depois de um tempo sem nada, ele dorme.
- É uma estimativa: tokens e modelo das conversas do app não ficam no seu PC, então não aparecem.
- Calibrar: o balão mostra "CPU do app agora". Se ele puxar o notebook à toa, aumente `CPU_COMECOU` no `claudinho_app/constantes.py`; se não perceber as respostas, diminua. `MODO_DESKTOP = False` desliga.

## Acessórios

Botão direito → **Acessórios**, com três partes que dá para combinar:

- **Cabeça:** chapéu de mago, cartola, boné, coroa, gorro de Natal, chapéu de festa, fone de ouvido, capacete de obra, chapéu de pirata, tiara de flor e boina
- **Rosto:** óculos, óculos escuros, óculos de nerd, monóculo, bigode e máscara de herói
- **Pescoço:** gravata borboleta, cachecol e crachá QA
- **Sortear um visual**, **Visual da estação** (gorro em dezembro se você não escolheu chapéu, chapéu de festa no seu aniversário), **Touca de dormir à noite** e **Meu aniversário…**

## Conversar com ele

**Clique nele** (um clique só) e abre uma caixinha em cima dele. Escreva, ou aperte o 🎤 pra ligar o ditado por voz do Windows (Win + H), e dê Enter. Ele traz o app do Claude pra frente e cola sua pergunta lá; aí é só apertar Enter no app. Se o app não estiver aberto, ele abre e deixa a pergunta copiada (Ctrl+V). Quer que ele já envie sozinho? Mude `ENVIAR_SOZINHO = True` no `claudinho_app/constantes.py`.

A lista completa de informações agora fica no botão direito → **Abrir / fechar a lista**.

## Troca de monitor

Quando as barras de tarefas dos monitores estão em alturas diferentes, ele alterna: uma vez dá um pulão de uma barra pra outra, na outra abre um portal, entra nele e sai de outro portal na outra tela. Pra fixar um só, mude `TROCA_MONITOR` no `claudinho_app/constantes.py` para `'pulo'` ou `'portal'`.

## Dormir, caminha e fixar

- Botão direito → **Dormir agora**: ele deita na hora (ou vai pra caminha, se tiver uma). Acorda quando você clica nele ou quando o Claude responde.
- Botão direito → **Caminha → Colocar a caminha**: aparece uma caminha que você arrasta pra qualquer lugar da tela. Quando vai chegando a hora de dormir, ele vai sozinho até ela (passando pelo portal se estiver longe) e dorme de cobertor. Ao acordar, ele desce. Botão direito na própria caminha: dormir agora ou tirar a caminha.
- Botão direito → **Fixar aqui (não passear)**: ele para de passear e de seguir o mouse e fica onde está.

## Guardador de SQL

Botão direito → **Guardador de SQL…**: uma janela com suas consultas salvas. Dá pra buscar por nome ou pelo próprio SQL, editar, salvar (Ctrl+S), apagar e copiar (botão Copiar ou duplo clique na lista). Fica salvo em `claudinho.sql.json`, na pasta do Claudinho.

## Comandos PowerShell salvos

Botão direito → **Ferramentas → Comandos PowerShell**: lista os comandos que você salvou (clique roda) e abre o editor. Serve para aquele comando que você sempre digita, por exemplo o que mostra a senha do dia: o resultado é copiado sozinho. Cada comando tem duas opções: **perguntar antes de rodar** (mostra o comando e espera o sim) e **limpar a área de transferência em 20 s**. Roda sem janela preta, **nunca como administrador**, com limite de 60 s. Fica em `claudinho.ps.json`.

## Senhas (nome e senha)

Botão direito → **Ferramentas → Senhas**: clique num nome e a senha é copiada; some da área de transferência em 20 s. As senhas ficam **criptografadas pelo próprio Windows (DPAPI)**: o arquivo `claudinho.senhas.json` só abre no seu usuário, neste PC. Se trocar de PC ou reinstalar o Windows, as senhas não vêm junto (use um gerenciador de verdade como o Bitwarden ou o KeePass para ter backup). Só funciona no Windows.

## Atalhos de teclado (.hk)

Botão direito → **Ferramentas → Atalhos de teclado (.hk) → Editar**: abre o `claudinho.hk` no Bloco de notas (já com exemplos). Uma linha por atalho:

```
ctrl+alt+1 = colar: Bom dia! Segue o retorno do chamado.
ctrl+alt+g = abrir: https://github.com
ctrl+alt+s = colar-senha: senha do dia
ctrl+alt+d = ps: Get-Date -Format dd/MM/yyyy
```

Ações: `colar`, `copiar`, `abrir` (site, pasta ou programa), `ps` (roda PowerShell e copia o resultado), `sql` (copia um SQL do guardador pelo nome), `senha` (copia uma senha pelo nome), e `colar-ps`, `colar-sql`, `colar-senha` (já colam onde o cursor estiver). Use `\n` para quebrar linha. Salvou o arquivo, ele recarrega sozinho em poucos segundos. Qualquer arquivo `*.hk` na pasta vale. Os atalhos são globais (funcionam com qualquer app aberto); se outro programa já usa a combinação, ela aparece com ✗ em "Ver atalhos ligados".

## Jira (meus DEC)

Botão direito → **Ferramentas → Jira → Configurar**: site (ex.: `empresa.atlassian.net`), e-mail, token de API (botão "Criar token no Atlassian") e projeto (DEC). Daí a cada 10 min ele busca os chamados em aberto atribuídos a você, mostra no balão (resumo ao passar o mouse, lista completa no botão direito → Abrir / fechar a lista), avisa quando chega um novo e deixa abrir cada um no navegador pelo menu. O token fica criptografado pelo Windows e só é enviado ao site que você informou (além da checagem de atualização, que só roda quando você pede).

**Ctrl+Alt+J** abre a lista dos seus DEC numa janela: chamado, resumo, **status**, **sprint** e prioridade (duplo clique abre no Jira; "Abrir o quadro" abre o quadro da sprint). O campo Sprint do Jira muda de site para site; o padrão é `customfield_10020`, e dá para trocar com `campo_sprint` em `claudinho.cfg.json`.

## Mascotes e tema (versões 1.7 e 1.8)

Botão direito → Aparência → **Mascote**: Claudinho, Galinha ou Gatinho (mesmas animações, acessórios e atalhos; galinha e gato têm frases próprias). Aparência → **Tema**: claro ou escuro, separado para as *janelas* (SQL, senhas, PowerShell, Jira, atalhos) e para os *balões e a caixa de conversa*. A troca vale na hora, com as janelas abertas, e fica salva. O menu do botão direito segue o tema das janelas. Nos atalhos das funcionalidades há também "Trocar de mascote" e "Alternar tema claro / escuro".

## Visual das janelas

Todas as janelas de ferramenta (lista do Jira, PowerShell, Senhas, SQL, atalhos, Jira) usam o mesmo visual claro, com faixa laranja no topo. É só cor e fonte, sem imagens, então não pesa na memória. Ao abrir (por atalho ou pelo menu) a janela vem **forçada na frente de tudo** e com o foco; depois ela volta a se comportar como janela normal.

## Atalhos das funcionalidades

Ferramentas → Atalhos de teclado → **Atalhos das funcionalidades**: cada função do Claudinho (abrir o Claude, conversar, SQL, PowerShell, senhas, sons, dormir, tela toda, fixar, cesta, pomodoro, biscoito, visual, Jira) pode ter um atalho global. Clique no campo e aperte a combinação (precisa de Ctrl, Alt ou Win). De fábrica só o Ctrl+Alt+J está ligado.

## Cesta de basquete

Botão direito → **Diversão → Cesta de basquete**: aparece uma cesta (arraste pra onde quiser). **Jogue o Claudinho** (arraste rápido e solte) e, se ele passar de cima pra baixo pelo aro, marca 1 ponto com confete e sininho; a tabela rebate. O placar e o recorde aparecem na cesta. Botão direito na cesta: zerar o placar ou tirar.

## Atalhos novos

- Botão direito → **Abrir o Claude**: traz o app do Claude pra frente (ou abre, se estiver fechado). Sem o app instalado, abre o claude.ai no navegador.
- Botão direito → **Andar pela tela toda**: liga e desliga. Ligado, ele passeia pelo monitor inteiro e fica onde você soltar. Desligado, volta pra barra de tarefas.

## Tamanho

Botão direito → **Tamanho** (Mini 60%, Pequeno 80%, Normal, Grande 130%, Gigante 160%) ou gire a rodinha do mouse em cima dele (de 10 em 10%, entre 50% e 160%). O tamanho fica salvo.

## Animações

Café de vez em quando quando está parado, livrinho no lugar do notebook em respostas longas, espreguiça ao acordar, boceja antes de dormir, tropeça de vez em quando no passeio, confete nos marcos do dia (10, 25, 50, 100, 200 respostas e a cada 4 pomodoros) e touca à noite quando dorme.

## Interações

- **Clique duplo:** pula. **5 cliques seguidos:** fica tonto.
- **Carinho:** passe o mouse de um lado para o outro em cima dele.
- **Jogar:** arraste rápido e solte; ele voa, bate nas bordas e quica na barra.
- **Biscoito:** botão direito → Dar um biscoito.
- **Lembrete / Pomodoro:** botão direito → lembrete de 5, 15, 25 ou 50 min, ou pomodoro 25 + 5. Clique nele para parar o aviso.
- **Seguir o mouse:** quando o cursor desce até a barra de tarefas, ele vai andando até perto dele.

## Informações

- **Mouse por cima:** resumo curto (sessões, pomodoro, app desktop hoje).
- **Botão direito → Abrir / fechar a lista:** tudo: app desktop (foco, respostas, resposta mais longa, média, gráfico da semana e dias seguidos), Claude Code (tokens, modelo, gráfico de 7 dias, se você usar), hora, bateria e quanto tempo o PC está ligado.

## Instalar (uma vez por computador)

**Jeito fácil (Windows):** descompacte o zip e dê dois cliques em `instalar.bat`. Ele confere o Python (e oferece instalar pelo winget só pro seu usuário, sem precisar de administrador) e faz o resto. Não precisa de Node. Para tirar, `desinstalar.bat`.

**Jeito manual:**

Requisito: Python 3 com tkinter.

- **Mac**: `brew install python python-tk` (o Python que vem com o macOS tem um Tk antigo).
- **Windows**: o Python 3 do python.org ou da Microsoft Store já vem com tkinter.

1. Descompacte o zip numa pasta qualquer (por exemplo `Documentos/Claudinho`).
2. Abra um terminal **dentro dessa pasta** e rode:

```
python instalar.py
```

O instalador copia o boneco para `~/.claude/claudinho/`, registra os hooks no
`~/.claude/settings.json` (global; guarda uma cópia do anterior ao lado, e não mexe nos hooks que
você já tinha) e abre o Claudinho. Depois disso a pasta do zip pode até ser apagada: ele abre
sozinho em toda sessão nova do Claude Code (se você usar o Claude Code).

- **Atualizar**: descompacte o zip novo e rode o `instalar.bat` (ou `python instalar.py`) de novo.
- **Fechar por agora**: botão direito nele → Fechar (volta na próxima sessão).
- **Não abrir sozinho**: crie um arquivo vazio `SEM_CLAUDINHO` em `~/.claude/claudinho/`.
- **Desinstalar**: `desinstalar.bat` ou `python instalar.py --remover` (tira os hooks; depois pode apagar `~/.claude/claudinho/`).

## Como funciona

- `SessionStart` roda o `hook.py` (comando), que só abre o boneco se ele não estiver aberto.
- Os outros eventos (mensagem enviada, fim da vez, erro, aviso de permissão, especialistas,
  ferramentas, compactação) vão por **hook http** direto para o boneco, que escuta em
  `127.0.0.1:47790`. Nenhum processo é aberto por chamada (2-7 ms por evento).
- As únicas conexões com a internet são a busca do Jira (só se você configurar) e a checagem de atualização no GitHub (só quando você clica). Tudo o mais fica no seu PC.
- O boneco guarda os eventos em `~/.claude/claudinho/eventos.jsonl` só para lembrar onde as
  sessões estavam se for fechado; o hook apara o arquivo quando passa de 2 MB.

## No Mac

- O Python do Tk aparece no Dock enquanto o Claudinho está aberto; é o preço de não usar Electron.
- A janela encolhe para o tamanho do boneco quando não há balão, para não segurar os cliques de
  quem está atrás dela.
- Não foi testado num Mac ainda: se algo sair estranho (fundo preto em vez de transparente,
  clique que não passa), avise quem te passou o Claudinho.

## Novidades da 2.0

- **Atualizar**: botão direito → *Procurar atualização (GitHub)…*. O repositório padrão é `Felipe-GGomes/Claudinho-Mascote`; para outro, ponha `"repo": "dono/nome"` no `claudinho.cfg.json`.
- **No que trabalhei hoje**: botão direito → Ferramentas (ou atalho em *Atalhos das funcionalidades*). Mostra as conversas do Claude Code do dia com início, fim e tempo ativo.
- **Fixar aqui** faz os olhos seguirem o mouse.
- **Cesta**: Diversão → Girar / Aumentar / Diminuir. **Caminha**: Jeito dele → Caminha → Aumentar / Diminuir. A galinha dorme em um ninho.

## Organização do código (2.1)

`claudinho.pyw` só liga o programa. O código fica em `claudinho_app/`, um módulo por assunto:

| Módulo | O que tem |
|---|---|
| `constantes`, `tema`, `config` | números ajustáveis, cores dos temas claro e escuro, leitura e gravação do `claudinho.cfg.json` |
| `sprites` | os desenhos do Claudinho, da Galinha e do Gatinho |
| `eventos`, `consumo`, `desktop` | recebe os hooks do Claude Code, soma tokens e acompanha o app desktop |
| `nucleo` | a classe `Claudinho`, montada a partir dos módulos abaixo |
| `movimento`, `ciclo`, `desenho`, `info`, `aparencia` | andar e cair, o laço principal, o desenho, os balões, acessórios e mascotes |
| `cama`, `cesta`, `timer`, `conversa` | caminha e ninho, basquete, pomodoro, caixa de conversa |
| `janelas`, `ferramentas`, `guardadores`, `sistema` | janelas de ferramenta, SQL, PowerShell e senhas (DPAPI) |
| `jira`, `jira_ui`, `trabalho`, `trabalho_ui`, `atualizacao` | Jira, "No que trabalhei", atualização pelo GitHub |
| `atalhos`, `atalhos_ui` | atalhos globais e arquivos `.hk` |

Testes (sem abrir janela): `python -m unittest discover -s tests`.
A atualização pelo GitHub agora baixa o repositório inteiro da versão nova e guarda a anterior em `claudinho_anterior/`.
