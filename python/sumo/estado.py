from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from .torneio import Torneio


def caminho_estado(caminho_config: Path) -> Path:
    return caminho_config.with_name(caminho_config.stem + ".estado.json")


def salvar(caminho: Path, torneio: Torneio) -> None:
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(torneio.para_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, caminho)


def carregar(caminho: Path) -> Torneio | None:
    if not caminho.exists():
        return None
    return Torneio.de_dict(json.loads(caminho.read_text(encoding="utf-8")))


def guardar_copia_corrompida(caminho: Path) -> Path | None:
    """Preserva um arquivo de resultados ilegível antes que a próxima gravação o substitua."""
    if not caminho.exists():
        return None
    copia = caminho.with_name(caminho.stem + ".corrompido.json")
    shutil.copyfile(caminho, copia)
    return copia
