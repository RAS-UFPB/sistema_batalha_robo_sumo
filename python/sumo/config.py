from __future__ import annotations

import copy
import math
from pathlib import Path

import yaml

NOME_ARQUIVO_PADRAO = "sumo_config.yaml"

PADRAO = {
    "competicao": {
        "nome": "Competição de Robô Sumô",
        "local": "",
        "data": "",
    },
    "equipes": [f"Equipe {i}" for i in range(1, 9)],
    "fase_grupos": {
        "num_grupos": 1,
        "ida_e_volta": False,
        "permitir_empate": True,
        "pontos_vitoria": 3,
        "pontos_empate": 1,
        "pontos_derrota": 0,
    },
    "mata_mata": {
        "ativo": True,
        "classificados_por_grupo": 4,
        "disputa_terceiro": True,
    },
    "tempo": {
        "inicio": "09:00",
        "duracao_luta_min": 3.0,
        "preparacao_min": 2.0,
        "num_arenas": 1,
        "tempo_disponivel_min": 240.0,
    },
}

CABECALHO = """\
# Configuração da competição de robô sumô.
# Pode ser editado à mão ou pela interface (aba Configuração).
#
# equipes: lista com o nome de cada equipe (sem repetir).
# fase_grupos.num_grupos: as equipes são distribuídas entre os grupos;
#   dentro de cada grupo todos jogam contra todos.
# mata_mata.classificados_por_grupo: quantas equipes de cada grupo avançam.
#   Se o total não for potência de 2, os melhores colocados ganham "bye".
# tempo.inicio: horário de início no formato HH:MM.

"""


class ErroConfig(ValueError):
    pass


ROTULOS = {
    "num_grupos": "Número de grupos",
    "pontos_vitoria": "Pontos por vitória",
    "pontos_empate": "Pontos por empate",
    "pontos_derrota": "Pontos por derrota",
    "classificados_por_grupo": "Classificados por grupo",
    "num_arenas": "Arenas em paralelo",
    "duracao_luta_min": "Duração da luta",
    "preparacao_min": "Preparação/troca",
    "tempo_disponivel_min": "Tempo disponível",
    "ida_e_volta": "Ida e volta",
    "permitir_empate": "Permitir empate",
    "ativo": "Ter mata-mata",
    "disputa_terceiro": "Disputa de 3º lugar",
}


def _mesclar(base: dict, extra: dict) -> dict:
    """Seções vazias no YAML (ex.: "tempo:" sem filhos) chegam como None e mantêm o padrão."""
    resultado = copy.deepcopy(base)
    for chave, valor in (extra or {}).items():
        if valor is None:
            continue
        if isinstance(valor, dict) and isinstance(resultado.get(chave), dict):
            resultado[chave] = _mesclar(resultado[chave], valor)
        else:
            resultado[chave] = valor
    return resultado


def _normalizar_equipes(bruto) -> list[str]:
    if not isinstance(bruto, list):
        raise ErroConfig("'equipes' deve ser uma lista de nomes.")
    nomes = []
    for item in bruto:
        nome = item.get("nome") if isinstance(item, dict) else item
        if isinstance(nome, bool):
            raise ErroConfig(f"Nome de equipe lido como {nome} no YAML: coloque entre aspas (ex.: \"No\").")
        nome = str(nome if nome is not None else "").strip()
        if nome:
            nomes.append(nome)
    return nomes


def _numero(valor, campo: str, inteiro: bool, minimo: float, maximo: float) -> float:
    tipo = "um número inteiro" if inteiro else "um número"
    if isinstance(valor, bool):
        raise ErroConfig(f'"{ROTULOS[campo]}" deve ser {tipo}.')
    try:
        n = float(str(valor).strip().replace(",", "."))
    except ValueError:
        raise ErroConfig(f'"{ROTULOS[campo]}" deve ser {tipo}.') from None
    if not math.isfinite(n) or (inteiro and not n.is_integer()):
        raise ErroConfig(f'"{ROTULOS[campo]}" deve ser {tipo}.')
    if not minimo <= n <= maximo:
        raise ErroConfig(f'"{ROTULOS[campo]}" deve estar entre {minimo:g} e {maximo:g}.')
    return int(n) if inteiro else n


def _inteiro(valor, campo: str, minimo: int = 0, maximo: int = 999) -> int:
    return int(_numero(valor, campo, True, minimo, maximo))


def _minutos(valor, campo: str, minimo: float = 0) -> float:
    return _numero(valor, campo, False, minimo, 24 * 60)


def _booleano(valor, campo: str) -> bool:
    if isinstance(valor, bool):
        return valor
    texto = str(valor).strip().lower()
    if texto in ("true", "sim", "s", "yes", "1"):
        return True
    if texto in ("false", "nao", "não", "n", "no", "0"):
        return False
    raise ErroConfig(f'"{ROTULOS[campo]}" deve ser true ou false.')


def validar(config: dict) -> dict:
    cfg = _mesclar(PADRAO, config)
    for secao in ("competicao", "fase_grupos", "mata_mata", "tempo"):
        if not isinstance(cfg[secao], dict):
            raise ErroConfig(f"'{secao}' deve ser um bloco de chaves no YAML.")
    cfg["equipes"] = _normalizar_equipes(cfg["equipes"])

    nomes = cfg["equipes"]
    repetidos = {n for n in nomes if nomes.count(n) > 1}
    if repetidos:
        raise ErroConfig(f"Nomes de equipe repetidos: {', '.join(sorted(repetidos))}")

    for chave in ("nome", "local", "data"):
        valor = cfg["competicao"][chave]
        cfg["competicao"][chave] = str(valor if valor is not None else "").strip()

    grupos = cfg["fase_grupos"]
    grupos["num_grupos"] = _inteiro(grupos["num_grupos"], "num_grupos", 1, 64)
    for chave in ("pontos_vitoria", "pontos_empate", "pontos_derrota"):
        grupos[chave] = _inteiro(grupos[chave], chave, -99)
    for chave in ("ida_e_volta", "permitir_empate"):
        grupos[chave] = _booleano(grupos[chave], chave)

    mata = cfg["mata_mata"]
    mata["ativo"] = _booleano(mata["ativo"], "ativo")
    mata["disputa_terceiro"] = _booleano(mata["disputa_terceiro"], "disputa_terceiro")
    mata["classificados_por_grupo"] = _inteiro(mata["classificados_por_grupo"], "classificados_por_grupo", 1, 256)

    tempo = cfg["tempo"]
    if isinstance(tempo["inicio"], int) and not isinstance(tempo["inicio"], bool):
        # YAML 1.1 lê 10:30 sem aspas como número sexagesimal (630)
        tempo["inicio"] = f"{tempo['inicio'] // 60:02d}:{tempo['inicio'] % 60:02d}"
    tempo["inicio"] = str(tempo["inicio"]).strip()
    tempo["num_arenas"] = _inteiro(tempo["num_arenas"], "num_arenas", 1, 64)
    tempo["duracao_luta_min"] = _minutos(tempo["duracao_luta_min"], "duracao_luta_min", 0.5)
    tempo["preparacao_min"] = _minutos(tempo["preparacao_min"], "preparacao_min")
    tempo["tempo_disponivel_min"] = _minutos(tempo["tempo_disponivel_min"], "tempo_disponivel_min")

    if not _horario_valido(tempo["inicio"]):
        raise ErroConfig("Horário de início deve estar no formato HH:MM.")
    return cfg


def problemas_para_gerar(cfg: dict) -> list[str]:
    problemas = []
    n = len(cfg["equipes"])
    grupos = cfg["fase_grupos"]["num_grupos"]
    if n < 2:
        problemas.append("Cadastre pelo menos 2 equipes.")
    elif n < grupos * 2:
        problemas.append(f"{n} equipes não bastam para {grupos} grupos (mínimo 2 por grupo).")
    if cfg["mata_mata"]["ativo"] and n >= 2:
        menor_grupo = n // grupos
        if cfg["mata_mata"]["classificados_por_grupo"] > menor_grupo:
            problemas.append(
                f"Classificados por grupo ({cfg['mata_mata']['classificados_por_grupo']}) "
                f"é maior que o menor grupo ({menor_grupo} equipes)."
            )
        if cfg["mata_mata"]["classificados_por_grupo"] * grupos < 2:
            problemas.append("O mata-mata precisa de pelo menos 2 classificados no total.")
    if not cfg["mata_mata"]["ativo"] and grupos > 1:
        problemas.append("Sem mata-mata o campeão sai da tabela: use 1 grupo só.")
    return problemas


def _horario_valido(texto: str) -> bool:
    partes = texto.split(":")
    if len(partes) != 2 or not all(p.isdigit() for p in partes):
        return False
    h, m = map(int, partes)
    return 0 <= h < 24 and 0 <= m < 60


def carregar_ou_criar(caminho: Path) -> tuple[dict, bool]:
    """Retorna (config, criado). Gera o arquivo com valores padrão se ele não existir."""
    if not caminho.exists():
        cfg = validar({})
        salvar(caminho, cfg)
        return cfg, True
    try:
        bruto = yaml.safe_load(caminho.read_text(encoding="utf-8-sig")) or {}
    except UnicodeDecodeError as exc:
        raise ErroConfig("O arquivo não está em UTF-8. Salve-o com essa codificação.") from exc
    except yaml.YAMLError as exc:
        raise ErroConfig(f"Erro de sintaxe no YAML: {exc}") from exc
    if not isinstance(bruto, dict):
        raise ErroConfig("O arquivo YAML deve conter um mapa de chaves no nível principal.")
    return validar(bruto), False


def salvar(caminho: Path, cfg: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    texto = yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, default_flow_style=False)
    caminho.write_text(CABECALHO + texto, encoding="utf-8")
