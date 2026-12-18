# Funcionalidades do Claudinho

## Movimento
- Anda de um lado para o outro em cima da barra de tarefas, em um ou dois monitores.
- Troca de monitor por pulo ou por portal (alternando) quando as barras estão em alturas diferentes.
- Modo **andar pela tela toda** e opção **fixar aqui** (para de passear).
- Cai com gravidade quando você solta, quica na barra e nas bordas.
- Pode ser arremessado: arraste rápido e solte.
- Segue o mouse quando o cursor chega perto da barra.
- Tamanho de 50% a 160% (menu ou rodinha do mouse), salvo entre uso.
- Some sozinho com app em tela cheia (jogo, apresentação) ou por 1 hora, a pedido.
- Inicia com o Windows (opcional).

## Reações ao Claude
- **Claude Code:** puxa o notebook enquanto o Claude trabalha, avisa quando termina, quando pede permissão ou dá erro, e mostra as sessões abertas por hooks.
- **App desktop do Claude:** percebe que o Claude está respondendo pelo uso de CPU e reage igual.
- Lê um livrinho em respostas longas e pega fogo quando há muito trabalho em paralelo.
- Dorme depois de um tempo sem uso e acorda se espreguiçando.

## Conversa
- Clique nele: caixa de texto com microfone (ditado do Windows). A pergunta vai para o app do Claude.
- **Abrir o Claude** pelo menu (ou o claude.ai, se o app não estiver instalado).
- Frases espontâneas sobre a sessão, a hora e dicas, que podem ser desligadas.

## Informações
- Ao passar o mouse: resumo das sessões, pomodoro, app desktop, Claude Code, Jira e basquete.
- Lista completa (botão direito): foco e respostas no app, resposta mais longa e média, gráfico da semana, dias seguidos, tokens do dia e do mês, modelo favorito, gráfico de 7 dias, hora, bateria e tempo de PC ligado.

## Ferramentas
- **Guardador de SQL:** salvar, buscar, editar, apagar e copiar consultas.
- **Comandos PowerShell salvos:** roda com 1 clique, copia o resultado, pergunta antes (opcional) e limpa a área de transferência (opcional). Sem janela e sem administrador.
- **Senhas (nome e senha):** criptografadas pelo Windows (DPAPI), copiadas com 1 clique e apagadas da área de transferência em 20 s.
- **Atalhos de teclado `.hk`:** atalhos globais em arquivo de texto, com as ações colar, copiar, abrir, ps, sql e senha. Recarrega sozinho ao salvar.
- **Jira:** mostra os DEC em aberto atribuídos a você, avisa quando chega um novo e abre no navegador.
- **Lembretes** de 5, 15, 25 e 50 min e **pomodoro** 25 + 5, com contagem de ciclos.

## Interações
- Clique duplo: pula e fala. Cinco cliques seguidos: fica tonto.
- Carinho com o mouse: coraçõezinhos.
- Sacudir: fica tonto, com estrelinhas.
- Dar um biscoito.

## Diversão
- **Cesta de basquete:** arremesse o Claudinho e, se passar pelo aro, marca ponto, com placar, recorde, confete e som.
- **Caminha:** ele vai sozinho para ela na hora de dormir e dorme de cobertor.
- Confete nos marcos do dia e a cada 4 pomodoros.
- Visual da estação: gorro de Natal em dezembro e chapéu de festa no seu aniversário.

## Acessórios
- **Cabeça:** chapéu de mago, cartola, boné, coroa, gorro de Natal, chapéu de festa, fone, capacete de obra, chapéu de pirata, tiara de flor, boina.
- **Rosto:** óculos, óculos escuros, óculos de nerd, monóculo, bigode, máscara de herói.
- **Pescoço:** gravata borboleta, cachecol, crachá QA.
- Sortear visual e touca de dormir à noite.

## Sons
- Sininhos suaves gerados pelo próprio programa, para atenção, erro, fim de resposta e cesta. Dá para silenciar (fica salvo).

## Instalação e leveza
- `instalar.bat` faz tudo: instala o Python se precisar (sem administrador), registra os hooks e abre o boneco.
- `desinstalar.bat` remove os hooks e o início com o Windows.
- Sem dependências externas e com uso baixo de memória (cerca de 27 MB parado).
- Nenhuma conexão com a internet, exceto a busca do Jira, se configurada.
