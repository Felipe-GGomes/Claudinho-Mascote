"""config: parte do Claudinho (ver claudinho_app/__init__.py)."""
import json
from .constantes import CFG


def ler_cfg():
    try:
        with open(CFG, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar_cfg(cfg):
    try:
        with open(CFG, 'w', encoding='utf-8') as f:
            json.dump(cfg, f)
    except OSError:
        pass
