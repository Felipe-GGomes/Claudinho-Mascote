# Claudinho de mesa: um Claude pequeno no canto da tela que acompanha todas as sessões do
# Claude Code abertas, de qualquer projeto, e avisa quando alguma precisa de você.
#
# Este arquivo só liga o programa. O código fica na pasta claudinho_app/ (um módulo por assunto).
#   Ligar na mão: pythonw ~/.claude/claudinho/claudinho.pyw  (o hook de SessionStart liga sozinho)
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from claudinho_app.principal import main  # noqa: E402

if __name__ == '__main__':
    main()
