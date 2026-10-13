#!/usr/bin/env python3
"""Gerenciador de competição de robô sumô.

Uso:
    python main.py                      # usa sumo_config.yaml ao lado deste arquivo
    python main.py minha_competicao.yaml
"""
import sys
from pathlib import Path

try:
    import yaml  # noqa: F401
except ImportError:
    sys.exit("Falta a biblioteca PyYAML. Instale com:  pip install pyyaml")

from sumo.config import NOME_ARQUIVO_PADRAO
from sumo.gui.app import iniciar

if __name__ == "__main__":
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / NOME_ARQUIVO_PADRAO
    iniciar(caminho.resolve())
