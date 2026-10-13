from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Optional

GRUPOS = "grupos"
MATA = "mata"
TERCEIRO = "terceiro"


def nome_grupo(indice: int) -> str:
    return chr(ord("A") + indice) if indice < 26 else f"G{indice + 1}"


@dataclass
class Origem:
    partida: int
    resultado: str  # "vencedor" ou "perdedor"


@dataclass
class Partida:
    id: int
    fase: str
    rotulo: str
    a: Optional[str] = None
    b: Optional[str] = None
    grupo: Optional[int] = None
    rodada: int = 0
    vencedor: Optional[str] = None
    empate: bool = False
    pontos_a: Optional[int] = None
    pontos_b: Optional[int] = None
    bye: bool = False
    info_a: str = ""
    info_b: str = ""
    origem_a: Optional[Origem] = None
    origem_b: Optional[Origem] = None

    @property
    def realizada(self) -> bool:
        return self.empate or self.vencedor is not None

    @property
    def pronta(self) -> bool:
        return self.a is not None and self.b is not None and not self.bye

    @property
    def prevista(self) -> bool:
        """Partida estimada do mata-mata que ainda não foi gerado (só existe no cronograma)."""
        return self.id < 0

    @property
    def perdedor(self) -> Optional[str]:
        if self.vencedor is None or self.bye:
            return None
        return self.b if self.vencedor == self.a else self.a

    def registrar(self, vencedor: Optional[str], pontos_a=None, pontos_b=None) -> None:
        self.vencedor = vencedor
        self.empate = vencedor is None
        self.pontos_a = pontos_a
        self.pontos_b = pontos_b

    def limpar(self) -> None:
        self.vencedor = None
        self.empate = False
        self.pontos_a = None
        self.pontos_b = None

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict) -> "Partida":
        dados = dict(dados)
        for chave in ("origem_a", "origem_b"):
            if dados.get(chave):
                dados[chave] = Origem(**dados[chave])
        return cls(**dados)


@dataclass
class Linha:
    equipe: str
    jogos: int = 0
    vitorias: int = 0
    empates: int = 0
    derrotas: int = 0
    pontos: int = 0
    yukos_pro: int = 0
    yukos_contra: int = 0
    confronto: dict = field(default_factory=dict)

    @property
    def saldo_yukos(self) -> int:
        return self.yukos_pro - self.yukos_contra


@dataclass
class Torneio:
    equipes: list[str] = field(default_factory=list)
    grupos: list[list[str]] = field(default_factory=list)
    partidas: list[Partida] = field(default_factory=list)
    mata_mata_gerado: bool = False

    @property
    def gerado(self) -> bool:
        return bool(self.partidas)

    def partida(self, pid: int) -> Partida:
        return next(p for p in self.partidas if p.id == pid)

    def de_grupos(self) -> list[Partida]:
        return [p for p in self.partidas if p.fase == GRUPOS]

    def do_mata_mata(self) -> list[Partida]:
        return [p for p in self.partidas if p.fase in (MATA, TERCEIRO)]

    def grupos_concluidos(self) -> bool:
        return all(p.realizada for p in self.de_grupos())

    def renomeacao_valida(self, mapa: dict[str, str], novas_equipes: list[str]) -> bool:
        """Só aceita renomear se o resultado bater exatamente com a nova lista, sem duplicar ninguém."""
        renomeadas = [mapa.get(e, e) for e in self.equipes]
        return len(set(renomeadas)) == len(renomeadas) and sorted(renomeadas) == sorted(novas_equipes)

    def renomear_equipes(self, mapa: dict[str, str]) -> None:
        def trocar(nome):
            return mapa.get(nome, nome)

        self.equipes = [trocar(e) for e in self.equipes]
        self.grupos = [[trocar(e) for e in g] for g in self.grupos]
        for p in self.partidas:
            p.a, p.b, p.vencedor = trocar(p.a), trocar(p.b), trocar(p.vencedor)

    def tem_sequencia_realizada(self, partida: Partida) -> bool:
        return any(p.realizada and not p.bye and partida.id in (o.partida for o in (p.origem_a, p.origem_b) if o)
                   for p in self.do_mata_mata())

    def descartar_mata_mata(self) -> None:
        self.partidas = self.de_grupos()
        self.mata_mata_gerado = False

    def para_dict(self) -> dict:
        return {
            "versao": 2,
            "equipes": self.equipes,
            "grupos": self.grupos,
            "mata_mata_gerado": self.mata_mata_gerado,
            "partidas": [p.para_dict() for p in self.partidas],
        }

    @classmethod
    def de_dict(cls, dados: dict) -> "Torneio":
        if not isinstance(dados, dict):
            raise ValueError("arquivo de resultados em formato inesperado")
        torneio = cls(
            equipes=list(dados.get("equipes", [])),
            grupos=[list(g) for g in dados.get("grupos", [])],
            partidas=[Partida.de_dict(p) for p in dados.get("partidas", [])],
            mata_mata_gerado=bool(dados.get("mata_mata_gerado", False)),
        )
        nomes = {e for g in torneio.grupos for e in g}
        ids = [p.id for p in torneio.partidas]
        if (len(set(ids)) != len(ids) or set(torneio.equipes) != nomes
                or any(p.fase not in (GRUPOS, MATA, TERCEIRO) for p in torneio.partidas)
                or any(e is not None and e not in nomes for p in torneio.partidas for e in (p.a, p.b, p.vencedor))):
            raise ValueError("arquivo de resultados inconsistente")
        return torneio


def distribuir_grupos(equipes: list[str], num_grupos: int, sortear: bool = False) -> list[list[str]]:
    ordem = list(equipes)
    if sortear:
        random.shuffle(ordem)
    grupos: list[list[str]] = [[] for _ in range(num_grupos)]
    for i, equipe in enumerate(ordem):
        grupos[i % num_grupos].append(equipe)
    return grupos


def rodadas_todos_contra_todos(equipes: list[str]) -> list[list[tuple[str, str]]]:
    """Método do círculo: em cada rodada nenhuma equipe joga duas vezes."""
    lista: list[Optional[str]] = list(equipes)
    if len(lista) % 2:
        lista.append(None)
    n = len(lista)
    rodadas = []
    for r in range(n - 1):
        jogos = []
        for i in range(n // 2):
            a, b = lista[i], lista[n - 1 - i]
            if a is not None and b is not None:
                jogos.append((a, b) if r % 2 == 0 else (b, a))
        rodadas.append(jogos)
        lista = [lista[0], lista[-1], *lista[1:-1]]
    return rodadas


def gerar_torneio(cfg: dict, sortear: bool = False) -> Torneio:
    equipes = list(cfg["equipes"])
    grupos = distribuir_grupos(equipes, cfg["fase_grupos"]["num_grupos"], sortear)
    ida_e_volta = cfg["fase_grupos"]["ida_e_volta"]

    rodadas_por_grupo = []
    for membros in grupos:
        rodadas = rodadas_todos_contra_todos(membros)
        if ida_e_volta:
            rodadas += [[(b, a) for a, b in jogos] for jogos in rodadas]
        rodadas_por_grupo.append(rodadas)

    partidas = []
    total_rodadas = max(len(r) for r in rodadas_por_grupo)
    for r in range(total_rodadas):
        for g, rodadas in enumerate(rodadas_por_grupo):
            if r >= len(rodadas):
                continue
            for a, b in rodadas[r]:
                rotulo = f"Grupo {nome_grupo(g)} · Rodada {r + 1}" if len(grupos) > 1 else f"Rodada {r + 1}"
                partidas.append(Partida(id=len(partidas) + 1, fase=GRUPOS, rotulo=rotulo,
                                        a=a, b=b, grupo=g, rodada=r + 1))
    return Torneio(equipes=equipes, grupos=grupos, partidas=partidas)


def classificacao(torneio: Torneio, grupo: int, cfg: dict) -> list[Linha]:
    pts = cfg["fase_grupos"]
    linhas = {e: Linha(e) for e in torneio.grupos[grupo]}

    for p in torneio.de_grupos():
        if p.grupo != grupo or not p.realizada:
            continue
        la, lb = linhas[p.a], linhas[p.b]
        for linha, pro, contra in ((la, p.pontos_a, p.pontos_b), (lb, p.pontos_b, p.pontos_a)):
            linha.jogos += 1
            linha.yukos_pro += pro or 0
            linha.yukos_contra += contra or 0
        if p.empate:
            for linha, adversario in ((la, p.b), (lb, p.a)):
                linha.empates += 1
                linha.pontos += pts["pontos_empate"]
                linha.confronto[adversario] = linha.confronto.get(adversario, 0) + pts["pontos_empate"]
        else:
            vencedor, perdedor = (la, lb) if p.vencedor == p.a else (lb, la)
            vencedor.vitorias += 1
            vencedor.pontos += pts["pontos_vitoria"]
            vencedor.confronto[perdedor.equipe] = vencedor.confronto.get(perdedor.equipe, 0) + pts["pontos_vitoria"]
            perdedor.derrotas += 1
            perdedor.pontos += pts["pontos_derrota"]
            perdedor.confronto[vencedor.equipe] = perdedor.confronto.get(vencedor.equipe, 0) + pts["pontos_derrota"]

    return _ordenar(list(linhas.values()))


def _ordenar(linhas: list[Linha]) -> list[Linha]:
    """Critérios: pontos, vitórias, confronto direto entre os empatados, saldo de yukos, yukos pró, nome."""
    linhas.sort(key=lambda l: (-l.pontos, -l.vitorias))
    resultado = []
    i = 0
    while i < len(linhas):
        j = i
        while j < len(linhas) and (linhas[j].pontos, linhas[j].vitorias) == (linhas[i].pontos, linhas[i].vitorias):
            j += 1
        bloco = linhas[i:j]
        nomes = {l.equipe for l in bloco}

        def chave(l: Linha):
            direto = sum(v for adv, v in l.confronto.items() if adv in nomes)
            return (-direto, -l.saldo_yukos, -l.yukos_pro, l.equipe.lower())

        resultado.extend(sorted(bloco, key=chave))
        i = j
    return resultado


def ordem_sementes(tamanho: int) -> list[int]:
    """Posições no chaveamento para que 1º e 2º só se encontrem na final (ex.: 8 -> 1,8,4,5,2,7,3,6)."""
    ordem = [1]
    while len(ordem) < tamanho:
        n = len(ordem) * 2
        ordem = [x for s in ordem for x in (s, n + 1 - s)]
    return ordem


def nome_fase(partidas_na_rodada: int) -> str:
    return {1: "Final", 2: "Semifinal", 4: "Quartas de final", 8: "Oitavas de final"}.get(
        partidas_na_rodada, f"Rodada de {partidas_na_rodada * 2}"
    )


@dataclass
class Semente:
    equipe: str
    descricao: str
    grupo: int
    numero: int = 0


def classificados(torneio: Torneio, cfg: dict) -> list[Semente]:
    """Lista (equipe, descrição) ordenada como semente: 1ºs de cada grupo, depois 2ºs, ..."""
    por_grupo = cfg["mata_mata"]["classificados_por_grupo"]
    varios = len(torneio.grupos) > 1
    candidatos = []
    for g in range(len(torneio.grupos)):
        for pos, linha in enumerate(classificacao(torneio, g, cfg)[:por_grupo]):
            descricao = f"{pos + 1}º Grupo {nome_grupo(g)}" if varios else f"{pos + 1}º colocado"
            candidatos.append((pos, linha, Semente(linha.equipe, descricao, g)))

    def media(linha: Linha, valor: int) -> float:
        return valor / max(1, linha.jogos)

    # Entre grupos de tamanhos diferentes compara-se o aproveitamento (pontos por jogo), não o total.
    candidatos.sort(key=lambda c: (c[0], -media(c[1], c[1].pontos), -media(c[1], c[1].vitorias),
                                   -c[1].saldo_yukos, -c[1].yukos_pro, c[1].equipe.lower()))
    sementes = [c[2] for c in candidatos]
    for numero, semente in enumerate(sementes, start=1):
        semente.numero = numero
    return sementes


def pares_primeira_rodada(sementes: list[Semente], tamanho: int) -> list[list[Optional[Semente]]]:
    """Pares pela ordem de sementes; troca o lado mais fraco entre jogos para que equipes do mesmo
    grupo não se reencontrem logo de cara (quando houver troca possível)."""
    ordem = ordem_sementes(tamanho)
    pares = [[sementes[s - 1] if s <= len(sementes) else None for s in ordem[i:i + 2]] for i in range(0, tamanho, 2)]

    def mesmo_grupo(a: Optional[Semente], b: Optional[Semente]) -> bool:
        return a is not None and b is not None and a.grupo == b.grupo

    for par in pares:
        if not mesmo_grupo(*par):
            continue
        outro = next((o for o in pares if o is not par and o[1] is not None
                      and not mesmo_grupo(par[0], o[1]) and not mesmo_grupo(o[0], par[1])), None)
        if outro:
            par[1], outro[1] = outro[1], par[1]
    return pares


def gerar_mata_mata(torneio: Torneio, cfg: dict) -> None:
    sementes = classificados(torneio, cfg)
    if len(sementes) < 2:
        raise ValueError("São necessárias pelo menos 2 equipes classificadas.")

    torneio.partidas = torneio.de_grupos()
    tamanho = 1
    while tamanho < len(sementes):
        tamanho *= 2

    proximo_id = max((p.id for p in torneio.partidas), default=0) + 1
    rodada_atual: list[Partida] = []
    rotulo = nome_fase(tamanho // 2)
    for i, (a, b) in enumerate(pares_primeira_rodada(sementes, tamanho)):
        p = Partida(id=proximo_id, fase=MATA, rodada=1, rotulo=f"{rotulo} {i + 1}" if tamanho > 2 else rotulo,
                    a=a.equipe if a else None, b=b.equipe if b else None,
                    info_a=f"{a.numero}ª semente · {a.descricao}" if a else "",
                    info_b=f"{b.numero}ª semente · {b.descricao}" if b else "")
        presente = a or b
        if (a is None or b is None) and presente:
            p.bye = True
            p.vencedor = presente.equipe
        rodada_atual.append(p)
        proximo_id += 1
    todas = list(rodada_atual)

    numero_rodada = 1
    semifinais: list[Partida] = []
    while len(rodada_atual) > 1:
        numero_rodada += 1
        if len(rodada_atual) == 2:
            semifinais = rodada_atual
        nova = []
        rotulo = nome_fase(len(rodada_atual) // 2)
        for i in range(0, len(rodada_atual), 2):
            p = Partida(id=proximo_id, fase=MATA, rodada=numero_rodada,
                        rotulo=f"{rotulo} {i // 2 + 1}" if len(rodada_atual) > 2 else rotulo,
                        origem_a=Origem(rodada_atual[i].id, "vencedor"),
                        origem_b=Origem(rodada_atual[i + 1].id, "vencedor"))
            nova.append(p)
            proximo_id += 1
        todas.extend(nova)
        rodada_atual = nova

    if cfg["mata_mata"]["disputa_terceiro"] and semifinais and not any(s.bye for s in semifinais):
        final = todas.pop()
        todas.append(Partida(id=proximo_id, fase=TERCEIRO, rodada=numero_rodada, rotulo="Disputa de 3º lugar",
                             origem_a=Origem(semifinais[0].id, "perdedor"),
                             origem_b=Origem(semifinais[1].id, "perdedor")))
        todas.append(final)

    torneio.partidas.extend(todas)
    torneio.mata_mata_gerado = True
    atualizar_mata_mata(torneio)


def atualizar_mata_mata(torneio: Torneio) -> None:
    """Propaga vencedores/perdedores para as fases seguintes e limpa resultados que ficaram inválidos."""
    por_id = {p.id: p for p in torneio.partidas}
    for p in sorted(torneio.do_mata_mata(), key=lambda x: (x.rodada, x.fase == MATA, x.id)):
        for lado in ("a", "b"):
            origem: Optional[Origem] = getattr(p, f"origem_{lado}")
            if origem is None:
                continue
            anterior = por_id[origem.partida]
            equipe = anterior.vencedor if origem.resultado == "vencedor" else anterior.perdedor
            if equipe != getattr(p, lado):
                setattr(p, lado, equipe)
                p.limpar()


def podio(torneio: Torneio, cfg: dict) -> list[tuple[str, list[str]]]:
    """Retorna [(colocação, [equipes])] com o que já estiver definido."""
    if not torneio.gerado:
        return []
    if torneio.mata_mata_gerado:
        mata = torneio.do_mata_mata()
        final = next((p for p in reversed(mata) if p.fase == MATA), None)
        if final is None or not final.realizada:
            return []
        resultado = [("1º", [final.vencedor])]
        if final.perdedor:
            resultado.append(("2º", [final.perdedor]))
        terceiro = next((p for p in mata if p.fase == TERCEIRO), None)
        if terceiro is not None:
            if terceiro.realizada:
                resultado.append(("3º", [terceiro.vencedor]))
        else:
            semis = [p for p in mata if p.rodada == final.rodada - 1 and p.perdedor]
            if semis:
                resultado.append(("3º", [p.perdedor for p in semis]))
        return resultado
    if cfg["mata_mata"]["ativo"] or len(torneio.grupos) != 1 or not torneio.grupos_concluidos():
        return []
    tabela = classificacao(torneio, 0, cfg)
    return [(f"{i + 1}º", [l.equipe]) for i, l in enumerate(tabela[:3])]


@dataclass
class Horario:
    partida: Partida
    arena: int
    inicio: datetime
    fim: datetime


def ordem_de_jogo(torneio: Torneio, cfg: dict) -> list[Partida]:
    """Partidas reais na ordem planejada; inclui mata-mata previsto mesmo antes de gerado."""
    jogos = [p for p in torneio.partidas if not p.bye]
    if torneio.mata_mata_gerado or not cfg["mata_mata"]["ativo"] or not torneio.gerado:
        return jogos
    return jogos + mata_mata_previsto(len(torneio.grupos), cfg)


def mata_mata_previsto(num_grupos: int, cfg: dict) -> list[Partida]:
    total = cfg["mata_mata"]["classificados_por_grupo"] * num_grupos
    if total < 2:
        return []
    tamanho = 1
    while tamanho < total:
        tamanho *= 2
    previstas = []
    reais_primeira = total - tamanho // 2
    partidas_rodada = tamanho // 2
    rodada = 1
    while partidas_rodada >= 1:
        quantidade = reais_primeira if rodada == 1 else partidas_rodada
        for _ in range(quantidade):
            previstas.append(Partida(id=-(len(previstas) + 1), fase=MATA, rodada=rodada,
                                     rotulo=f"{nome_fase(partidas_rodada)} (prevista)"))
        if partidas_rodada == 1 and cfg["mata_mata"]["disputa_terceiro"] and total >= 4:
            previstas.insert(-1, Partida(id=-(len(previstas) + 1), fase=TERCEIRO, rodada=rodada,
                                         rotulo="Disputa de 3º lugar (prevista)"))
        partidas_rodada //= 2
        rodada += 1
    return previstas


def cronograma(torneio: Torneio, cfg: dict) -> list[Horario]:
    """Alocação gulosa: cada partida vai para a arena livre mais cedo, sem pôr uma equipe
    em duas lutas ao mesmo tempo. Fases do mata-mata só começam quando a anterior termina."""
    tempo = cfg["tempo"]
    h, m = map(int, tempo["inicio"].split(":"))
    inicio = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
    duracao = timedelta(minutes=tempo["duracao_luta_min"] + tempo["preparacao_min"])
    arenas = [inicio] * tempo["num_arenas"]
    livre_equipe: dict[str, datetime] = {}

    pendentes = ordem_de_jogo(torneio, cfg)
    etapa_fim = inicio
    horarios: list[Horario] = []

    def etapa(p: Partida):
        return 0 if p.fase == GRUPOS else p.rodada

    for chave_etapa in sorted({etapa(p) for p in pendentes}):
        bloco = [p for p in pendentes if etapa(p) == chave_etapa]
        piso = etapa_fim
        while bloco:
            melhor = None
            for idx, p in enumerate(bloco):
                arena = min(range(len(arenas)), key=lambda i: arenas[i])
                comeco = max(arenas[arena], piso,
                             livre_equipe.get(p.a, inicio) if p.a else inicio,
                             livre_equipe.get(p.b, inicio) if p.b else inicio)
                if melhor is None or comeco < melhor[0]:
                    melhor = (comeco, idx, arena)
                if comeco == max(arenas[arena], piso):
                    break
            comeco, idx, arena = melhor
            p = bloco.pop(idx)
            fim = comeco + duracao
            arenas[arena] = fim
            for equipe in (p.a, p.b):
                if equipe:
                    livre_equipe[equipe] = fim
            horarios.append(Horario(p, arena + 1, comeco, fim))
            etapa_fim = max(etapa_fim, fim)
    return horarios


def resumo_tempo(horarios: list[Horario], cfg: dict) -> dict:
    tempo = cfg["tempo"]
    if not horarios:
        total_min = 0.0
    else:
        inicio = min(h.inicio for h in horarios)
        fim = max(h.fim for h in horarios)
        total_min = (fim - inicio).total_seconds() / 60
    return {
        "partidas": len(horarios),
        "total_min": total_min,
        "disponivel_min": tempo["tempo_disponivel_min"],
        "excede": total_min > tempo["tempo_disponivel_min"],
        "termino": max((h.fim for h in horarios), default=None),
    }


def formatar_minutos(minutos: float) -> str:
    minutos = max(0, round(minutos))
    horas, resto = divmod(minutos, 60)
    return f"{horas}h{resto:02d}min" if horas else f"{resto}min"
