# Claudinho

Um mascote de mesa em pixel art que vive na barra de tarefas do Windows e acompanha o seu Claude.
Ele puxa o notebook quando o Claude está respondendo, dorme quando fica tempo demais sem uso e mostra
seu consumo ao passar o mouse. Feito em Python + tkinter, sem dependências externas.

> Projeto de fã, não oficial. Não é afiliado nem apoiado pela Anthropic.

## O que ele faz

- **Reage ao Claude:** acompanha o Claude Code (por hooks) e o app desktop do Claude (pelo uso de CPU).
- **Anda na barra de tarefas**, passa entre monitores por pulo ou portal, cai com gravidade quando você solta e pode ser arremessado.
- **Mostra informações:** tokens e modelo favorito do Claude Code, foco e respostas no app, bateria, hora.
- **Conversa:** clique nele, escreva ou dite, e a pergunta vai para o app do Claude.
- **Ferramentas:** guardador de SQL, comandos PowerShell salvos, senhas (criptografadas pelo Windows), atalhos de teclado `.hk`, lembretes e pomodoro, seus chamados do Jira (com status e sprint, abre no Ctrl+Alt+J).
- **Diversão:** acessórios, caminha, cesta de basquete, biscoito, animações.
- **Aparência:** três mascotes (Claudinho, Galinha e Gatinho) e tema claro ou escuro para janelas e balões.

Detalhes de cada recurso no [LEIAME.md](LEIAME.md).

## Instalar (Windows)

1. Baixe o repositório (Code → Download ZIP) e extraia.
2. Dê dois cliques em `instalar.bat`. Ele instala o Python se precisar (sem administrador), registra os hooks e abre o boneco.

Para remover: `desinstalar.bat`.

## Como ele é

Três mascotes (Claudinho, Galinha e Gatinho), andando pela barra de tarefas e voando quando você pega no colo:

![Os três mascotes andando e voando](docs/mascotes.png)

Dormindo na caminha (a galinha dorme num ninho de palha):

![Dormindo](docs/dormindo.png)

Cesta de basquete, menu com tema escuro e a lista do Jira:

![Cesta de basquete](docs/cesta.png)
![Menu do botão direito](docs/menu.png)
![Lista do Jira](docs/jira.png)

## Para quem quer mexer no código

`claudinho.pyw` é só a porta de entrada; o programa fica em `claudinho_app/`, dividido por assunto (movimento, desenho, Jira, cama, cesta, atalhos e assim por diante). O mapa dos módulos está no [LEIAME.md](LEIAME.md). Testes sem janela: `python -m unittest discover -s tests`. A cada push, o GitHub Actions roda o pyflakes e os testes.

## Privacidade

Tudo roda no seu PC. As únicas conexões com a internet são a busca do Jira (só se você configurar) e a checagem de atualização no GitHub (só quando você clica). Senhas e token ficam criptografados com o Windows (DPAPI).

## Créditos e licença

Baseado no [Claudinho de Luis Roberto](https://github.com/Lu1sR0/claudinho) (licença MIT). As modificações são de Felipe Gabriel Gomes. Veja [LICENSE](LICENSE).
O personagem lembra o Clawd, mascote do Claude Code, que é marca da Anthropic.
