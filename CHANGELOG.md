# Histórico de versões

## 2.1
- refactor: o arquivo único de 5 mil linhas virou o pacote `claudinho_app/` (31 módulos por assunto); `claudinho.pyw` é só a entrada
- refactor: a classe principal foi dividida em mixins (movimento, desenho, cama, cesta, Jira, atalhos e outros), com imports explícitos
- refactor: o tema claro/escuro agora é repassado a todos os módulos ao trocar
- feat(atualizacao): atualiza o pacote inteiro (zip da tag), valida cada arquivo antes de gravar e guarda a versão anterior em `claudinho_anterior/`
- perf: a transparência da janela só é mexida quando muda (menos chamadas por quadro)
- test: testes automáticos sem janela (`tests/`) e GitHub Actions com pyflakes + unittest
- chore: instalador copia a pasta `claudinho_app/`; `.gitignore` ignora `claudinho_anterior/` e `*.bak`

## 2.0
- feat(atualizacao): botão "Procurar atualização (GitHub)" no menu: vê a última versão publicada, pergunta e atualiza sozinho (guarda um .bak e reinicia)
- feat(trabalho): "No que trabalhei hoje" (Ferramentas): conversas do Claude Code do dia (00:00 a 23:59) com início, fim e tempo ativo, dia anterior/seguinte e copiar resumo
- feat(olhos): com "Fixar aqui" ligado, os olhos acompanham o mouse pela tela toda
- feat(cesta): girar a cesta para o outro lado, aumentar e diminuir a partir do tamanho atual
- feat(cama): aumentar e diminuir a caminha a partir do tamanho atual; a galinha dorme num ninho de palha com ovinhos
- fix(sono): cobertor/palha só aparece quando ele está mesmo deitado (não mais por cima dele em pé), vai para a caminha com mais antecedência, desce dela ao acordar
- fix(mascotes): galinha com 2 pernas e asas que batem ao voar; gato com 4 patas (sem braços extras)

## 1.8
- feat(aparencia): mascote Gatinho (gato laranja de listras, orelhas pontudas e rabo grosso que balança)
- fix(aparencia): menu do botão direito agora segue o tema (antes ficava sempre claro)
- fix(aparencia): galinha redesenhada (corpo de pera, crista na testa, asinhas coladas, olhos menores) e barra de título do tema escuro redesenhada na hora
- fix(balao): linha comprida não vaza mais para fora do balão (corta com reticências)
- fix(jira): colunas da lista mais largas, sprint não corta mais
- docs: aviso sobre Ctrl+Alt+letra no teclado ABNT2 (AltGr)

## 1.7
- feat(aparencia): mascote Galinha, além do Claudinho (menu Aparência > Mascote)
- feat(aparencia): tema claro ou escuro, separado para janelas e para balões e caixa de conversa
- feat(jira): janela com os DEC mostrando status, sprint e prioridade; abre com Ctrl+Alt+J
- feat(atalhos): tela para configurar o atalho global de cada funcionalidade
- feat(ui): visual único nas janelas de ferramenta, abertas forçadas na frente de tudo
- fix(jira): valida a sigla do projeto e confere e-mail e token antes de buscar
- perf: menos memória parado (cerca de 42 MB para 27 MB)

## 1.6
- feat: comandos PowerShell salvos, senhas, atalhos `.hk`, Jira, cesta de basquete, sons suaves
- fix(menu): botão direito reorganizado, sem sobreposição

## 1.0 a 1.5
- Base do projeto: reações ao Claude Code e ao app desktop, andar na barra de tarefas, acessórios, caminha, lembretes e pomodoro, guardador de SQL, instalador sem Node e sem administrador.
