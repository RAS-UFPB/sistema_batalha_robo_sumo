const Torneio = (() => {
  const GRUPOS = "grupos";
  const MATA = "mata";
  const TERCEIRO = "terceiro";

  const nomeGrupo = (i) => (i < 26 ? String.fromCharCode(65 + i) : `G${i + 1}`);

  function novaPartida(campos) {
    return {
      id: 0, fase: GRUPOS, rotulo: "", a: null, b: null, grupo: null, rodada: 0,
      vencedor: null, empate: false, pontos_a: null, pontos_b: null, bye: false,
      info_a: "", info_b: "", origem_a: null, origem_b: null,
      ...campos,
    };
  }

  const realizada = (p) => p.empate || p.vencedor !== null;
  const pronta = (p) => p.a !== null && p.b !== null && !p.bye;
  const perdedor = (p) => (p.vencedor === null || p.bye ? null : p.vencedor === p.a ? p.b : p.a);

  function registrar(p, vencedor, pontosA = null, pontosB = null) {
    p.vencedor = vencedor;
    p.empate = vencedor === null;
    p.pontos_a = pontosA;
    p.pontos_b = pontosB;
  }

  function limpar(p) {
    Object.assign(p, { vencedor: null, empate: false, pontos_a: null, pontos_b: null });
  }

  const vazio = () => ({ versao: 2, equipes: [], grupos: [], partidas: [], mata_mata_gerado: false });

  function validarEstado(dados) {
    const ok = dados && Array.isArray(dados.equipes) && Array.isArray(dados.grupos) && Array.isArray(dados.partidas)
      && dados.partidas.every((p) => p && Number.isInteger(p.id) && typeof p.fase === "string");
    if (!ok) throw new Error("Arquivo de resultados em formato inesperado.");
    return { ...vazio(), ...dados, partidas: dados.partidas.map((p) => novaPartida(p)) };
  }
  const gerado = (t) => t.partidas.length > 0;
  const deGrupos = (t) => t.partidas.filter((p) => p.fase === GRUPOS);
  const doMataMata = (t) => t.partidas.filter((p) => p.fase !== GRUPOS);
  const gruposConcluidos = (t) => deGrupos(t).every(realizada);
  const partida = (t, id) => t.partidas.find((p) => p.id === id);

  function renomearEquipes(t, mapa) {
    const trocar = (n) => (n !== null && Object.hasOwn(mapa, n) ? mapa[n] : n);
    t.equipes = t.equipes.map(trocar);
    t.grupos = t.grupos.map((g) => g.map(trocar));
    for (const p of t.partidas) {
      p.a = trocar(p.a);
      p.b = trocar(p.b);
      p.vencedor = trocar(p.vencedor);
    }
  }

  // Só aceita renomear se o resultado bater exatamente com a nova lista de equipes, sem duplicar ninguém.
  function renomeacaoValida(t, mapa, novasEquipes) {
    const renomeadas = t.equipes.map((n) => (Object.hasOwn(mapa, n) ? mapa[n] : n));
    const ordenar = (lista) => JSON.stringify([...lista].sort());
    return new Set(renomeadas).size === renomeadas.length && ordenar(renomeadas) === ordenar(novasEquipes);
  }

  function temSequenciaRealizada(t, p) {
    return doMataMata(t).some((x) => realizada(x) && !x.bye
      && [x.origem_a, x.origem_b].some((o) => o && o.partida === p.id));
  }

  function embaralhar(lista) {
    const copia = [...lista];
    for (let i = copia.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [copia[i], copia[j]] = [copia[j], copia[i]];
    }
    return copia;
  }

  function distribuirGrupos(equipes, numGrupos, sortear = false) {
    const ordem = sortear ? embaralhar(equipes) : [...equipes];
    const grupos = Array.from({ length: numGrupos }, () => []);
    ordem.forEach((e, i) => grupos[i % numGrupos].push(e));
    return grupos;
  }

  // Método do círculo: em cada rodada nenhuma equipe joga duas vezes.
  function rodadasTodosContraTodos(equipes) {
    let lista = [...equipes];
    if (lista.length % 2) lista.push(null);
    const n = lista.length;
    const rodadas = [];
    for (let r = 0; r < n - 1; r++) {
      const jogos = [];
      for (let i = 0; i < n / 2; i++) {
        const a = lista[i];
        const b = lista[n - 1 - i];
        if (a !== null && b !== null) jogos.push(r % 2 === 0 ? [a, b] : [b, a]);
      }
      rodadas.push(jogos);
      lista = [lista[0], lista[n - 1], ...lista.slice(1, n - 1)];
    }
    return rodadas;
  }

  function gerar(cfg, sortear = false) {
    const grupos = distribuirGrupos(cfg.equipes, cfg.fase_grupos.num_grupos, sortear);
    const rodadasPorGrupo = grupos.map((membros) => {
      const rodadas = rodadasTodosContraTodos(membros);
      return cfg.fase_grupos.ida_e_volta ? [...rodadas, ...rodadas.map((j) => j.map(([a, b]) => [b, a]))] : rodadas;
    });

    const partidas = [];
    const totalRodadas = Math.max(...rodadasPorGrupo.map((r) => r.length));
    for (let r = 0; r < totalRodadas; r++) {
      rodadasPorGrupo.forEach((rodadas, g) => {
        for (const [a, b] of rodadas[r] || []) {
          const rotulo = grupos.length > 1 ? `Grupo ${nomeGrupo(g)} · Rodada ${r + 1}` : `Rodada ${r + 1}`;
          partidas.push(novaPartida({ id: partidas.length + 1, rotulo, a, b, grupo: g, rodada: r + 1 }));
        }
      });
    }
    return { ...vazio(), equipes: [...cfg.equipes], grupos, partidas };
  }

  function classificacao(t, grupo, cfg) {
    const pts = cfg.fase_grupos;
    const linhas = new Map(
      t.grupos[grupo].map((e) => [e, {
        equipe: e, jogos: 0, vitorias: 0, empates: 0, derrotas: 0, pontos: 0,
        yukos_pro: 0, yukos_contra: 0, confronto: new Map(),
      }]),
    );
    const somarConfronto = (linha, adversario, valor) => {
      linha.confronto.set(adversario, (linha.confronto.get(adversario) || 0) + valor);
    };

    for (const p of deGrupos(t)) {
      if (p.grupo !== grupo || !realizada(p)) continue;
      const la = linhas.get(p.a);
      const lb = linhas.get(p.b);
      for (const [linha, pro, contra] of [[la, p.pontos_a, p.pontos_b], [lb, p.pontos_b, p.pontos_a]]) {
        linha.jogos++;
        linha.yukos_pro += pro || 0;
        linha.yukos_contra += contra || 0;
      }
      if (p.empate) {
        for (const [linha, adversario] of [[la, p.b], [lb, p.a]]) {
          linha.empates++;
          linha.pontos += pts.pontos_empate;
          somarConfronto(linha, adversario, pts.pontos_empate);
        }
      } else {
        const [venc, perd] = p.vencedor === p.a ? [la, lb] : [lb, la];
        venc.vitorias++;
        venc.pontos += pts.pontos_vitoria;
        somarConfronto(venc, perd.equipe, pts.pontos_vitoria);
        perd.derrotas++;
        perd.pontos += pts.pontos_derrota;
        somarConfronto(perd, venc.equipe, pts.pontos_derrota);
      }
    }
    return ordenar([...linhas.values()]);
  }

  const saldo = (l) => l.yukos_pro - l.yukos_contra;
  // Comparação por code point, igual ao Python (independe do idioma do navegador).
  const comparaNome = (a, b) => {
    const [x, y] = [a.equipe.toLowerCase(), b.equipe.toLowerCase()];
    return x < y ? -1 : x > y ? 1 : 0;
  };

  // Critérios: pontos, vitórias, confronto direto entre os empatados, saldo de yukos, yukos pró, nome.
  function ordenar(linhas) {
    linhas.sort((x, y) => y.pontos - x.pontos || y.vitorias - x.vitorias);
    const resultado = [];
    for (let i = 0; i < linhas.length;) {
      let j = i;
      while (j < linhas.length && linhas[j].pontos === linhas[i].pontos && linhas[j].vitorias === linhas[i].vitorias) j++;
      const bloco = linhas.slice(i, j);
      const nomes = new Set(bloco.map((l) => l.equipe));
      const direto = (l) => [...l.confronto].reduce((s, [adv, v]) => s + (nomes.has(adv) ? v : 0), 0);
      bloco.sort((x, y) => direto(y) - direto(x) || saldo(y) - saldo(x) || y.yukos_pro - x.yukos_pro || comparaNome(x, y));
      resultado.push(...bloco);
      i = j;
    }
    return resultado;
  }

  // Posições no chaveamento para que 1º e 2º só se encontrem na final (8 -> 1,8,4,5,2,7,3,6).
  function ordemSementes(tamanho) {
    let ordem = [1];
    while (ordem.length < tamanho) {
      const n = ordem.length * 2;
      ordem = ordem.flatMap((s) => [s, n + 1 - s]);
    }
    return ordem;
  }

  const nomeFase = (partidasNaRodada) =>
    ({ 1: "Final", 2: "Semifinal", 4: "Quartas de final", 8: "Oitavas de final" })[partidasNaRodada]
    || `Rodada de ${partidasNaRodada * 2}`;

  const potenciaDe2 = (n) => {
    let tamanho = 1;
    while (tamanho < n) tamanho *= 2;
    return tamanho;
  };

  function classificados(t, cfg) {
    const porGrupo = cfg.mata_mata.classificados_por_grupo;
    const varios = t.grupos.length > 1;
    const candidatos = [];
    t.grupos.forEach((_, g) => {
      classificacao(t, g, cfg).slice(0, porGrupo).forEach((linha, pos) => {
        const descricao = varios ? `${pos + 1}º Grupo ${nomeGrupo(g)}` : `${pos + 1}º colocado`;
        candidatos.push({ pos, linha, descricao, grupo: g });
      });
    });
    // Entre grupos de tamanhos diferentes compara-se o aproveitamento (pontos por jogo), não o total.
    const media = (l, campo) => l[campo] / Math.max(1, l.jogos);
    candidatos.sort((x, y) => x.pos - y.pos || media(y.linha, "pontos") - media(x.linha, "pontos")
      || media(y.linha, "vitorias") - media(x.linha, "vitorias")
      || saldo(y.linha) - saldo(x.linha) || y.linha.yukos_pro - x.linha.yukos_pro || comparaNome(x.linha, y.linha));
    return candidatos.map((c, i) => ({ equipe: c.linha.equipe, descricao: c.descricao, grupo: c.grupo, semente: i + 1 }));
  }

  // Pares da 1ª rodada pela ordem de sementes; troca o lado mais fraco entre jogos para que
  // equipes do mesmo grupo não se reencontrem logo de cara (quando houver troca possível).
  function paresPrimeiraRodada(sementes, tamanho) {
    const ordem = ordemSementes(tamanho);
    const pares = [];
    for (let i = 0; i < tamanho; i += 2) pares.push([sementes[ordem[i] - 1] || null, sementes[ordem[i + 1] - 1] || null]);
    const mesmoGrupo = ([a, b]) => Boolean(a && b) && a.grupo === b.grupo;
    for (const par of pares) {
      if (!mesmoGrupo(par)) continue;
      const outro = pares.find((o) => o !== par && o[1]
        && !mesmoGrupo([par[0], o[1]]) && !mesmoGrupo([o[0], par[1]]));
      if (outro) [par[1], outro[1]] = [outro[1], par[1]];
    }
    return pares;
  }

  function gerarMataMata(t, cfg) {
    const sementes = classificados(t, cfg);
    if (sementes.length < 2) throw new Error("São necessárias pelo menos 2 equipes classificadas.");

    t.partidas = deGrupos(t);
    const tamanho = potenciaDe2(sementes.length);
    let proximoId = Math.max(0, ...t.partidas.map((p) => p.id)) + 1;
    let rodadaAtual = [];
    const rotuloInicial = nomeFase(tamanho / 2);
    paresPrimeiraRodada(sementes, tamanho).forEach(([a, b], i) => {
      const p = novaPartida({
        id: proximoId++, fase: MATA, rodada: 1,
        rotulo: tamanho > 2 ? `${rotuloInicial} ${i + 1}` : rotuloInicial,
        a: a?.equipe ?? null, b: b?.equipe ?? null,
        info_a: a ? `${a.semente}ª semente · ${a.descricao}` : "",
        info_b: b ? `${b.semente}ª semente · ${b.descricao}` : "",
      });
      if (!a || !b) {
        p.bye = true;
        p.vencedor = (a || b).equipe;
      }
      rodadaAtual.push(p);
    });
    const todas = [...rodadaAtual];

    let numeroRodada = 1;
    let semifinais = [];
    while (rodadaAtual.length > 1) {
      numeroRodada++;
      if (rodadaAtual.length === 2) semifinais = rodadaAtual;
      const rotulo = nomeFase(rodadaAtual.length / 2);
      const nova = [];
      for (let i = 0; i < rodadaAtual.length; i += 2) {
        nova.push(novaPartida({
          id: proximoId++, fase: MATA, rodada: numeroRodada,
          rotulo: rodadaAtual.length > 2 ? `${rotulo} ${i / 2 + 1}` : rotulo,
          origem_a: { partida: rodadaAtual[i].id, resultado: "vencedor" },
          origem_b: { partida: rodadaAtual[i + 1].id, resultado: "vencedor" },
        }));
      }
      todas.push(...nova);
      rodadaAtual = nova;
    }

    if (cfg.mata_mata.disputa_terceiro && semifinais.length && !semifinais.some((s) => s.bye)) {
      const final = todas.pop();
      todas.push(novaPartida({
        id: proximoId++, fase: TERCEIRO, rodada: numeroRodada, rotulo: "Disputa de 3º lugar",
        origem_a: { partida: semifinais[0].id, resultado: "perdedor" },
        origem_b: { partida: semifinais[1].id, resultado: "perdedor" },
      }));
      todas.push(final);
    }

    t.partidas.push(...todas);
    t.mata_mata_gerado = true;
    atualizarMataMata(t);
  }

  // Propaga vencedores/perdedores para as fases seguintes e limpa resultados que ficaram inválidos.
  function atualizarMataMata(t) {
    const porId = new Map(t.partidas.map((p) => [p.id, p]));
    const ordem = doMataMata(t).sort((x, y) => x.rodada - y.rodada || x.id - y.id);
    for (const p of ordem) {
      for (const lado of ["a", "b"]) {
        const origem = p[`origem_${lado}`];
        if (!origem) continue;
        const anterior = porId.get(origem.partida);
        const equipe = origem.resultado === "vencedor" ? anterior.vencedor : perdedor(anterior);
        if (equipe !== p[lado]) {
          p[lado] = equipe;
          limpar(p);
        }
      }
    }
  }

  function podio(t, cfg) {
    if (!gerado(t)) return [];
    if (t.mata_mata_gerado) {
      const mata = doMataMata(t);
      const final = mata.filter((p) => p.fase === MATA).at(-1);
      if (!final || !realizada(final)) return [];
      const resultado = [["1º", [final.vencedor]]];
      if (perdedor(final)) resultado.push(["2º", [perdedor(final)]]);
      const terceiro = mata.find((p) => p.fase === TERCEIRO);
      if (terceiro) {
        if (realizada(terceiro)) resultado.push(["3º", [terceiro.vencedor]]);
      } else {
        const perdedoresSemi = mata.filter((p) => p.rodada === final.rodada - 1 && perdedor(p)).map(perdedor);
        if (perdedoresSemi.length) resultado.push(["3º", perdedoresSemi]);
      }
      return resultado;
    }
    if (cfg.mata_mata.ativo || t.grupos.length !== 1 || !gruposConcluidos(t)) return [];
    return classificacao(t, 0, cfg).slice(0, 3).map((l, i) => [`${i + 1}º`, [l.equipe]]);
  }

  function mataMataPrevisto(numGrupos, cfg) {
    const total = cfg.mata_mata.classificados_por_grupo * numGrupos;
    if (total < 2) return [];
    const tamanho = potenciaDe2(total);
    const previstas = [];
    let partidasRodada = tamanho / 2;
    let rodada = 1;
    while (partidasRodada >= 1) {
      const quantidade = rodada === 1 ? total - tamanho / 2 : partidasRodada;
      for (let i = 0; i < quantidade; i++) {
        previstas.push(novaPartida({ id: -(previstas.length + 1), fase: MATA, rodada,
          rotulo: `${nomeFase(partidasRodada)} (prevista)` }));
      }
      if (partidasRodada === 1 && cfg.mata_mata.disputa_terceiro && total >= 4) {
        previstas.splice(previstas.length - 1, 0, novaPartida({ id: -(previstas.length + 1), fase: TERCEIRO,
          rodada, rotulo: "Disputa de 3º lugar (prevista)" }));
      }
      partidasRodada /= 2;
      rodada++;
    }
    return previstas;
  }

  function ordemDeJogo(t, cfg) {
    const jogos = t.partidas.filter((p) => !p.bye);
    if (t.mata_mata_gerado || !cfg.mata_mata.ativo || !gerado(t)) return jogos;
    return [...jogos, ...mataMataPrevisto(t.grupos.length, cfg)];
  }

  // Alocação gulosa: cada partida vai para a arena livre mais cedo, sem pôr uma equipe em duas lutas
  // ao mesmo tempo. Fases do mata-mata só começam quando a anterior termina.
  function cronograma(t, cfg) {
    const [h, m] = cfg.tempo.inicio.split(":").map(Number);
    const inicio = h * 60 + m;
    const duracao = cfg.tempo.duracao_luta_min + cfg.tempo.preparacao_min;
    const arenas = Array(cfg.tempo.num_arenas).fill(inicio);
    const livreEquipe = new Map();
    const livre = (equipe) => (equipe ? livreEquipe.get(equipe) ?? inicio : inicio);

    const pendentes = ordemDeJogo(t, cfg);
    const etapa = (p) => (p.fase === GRUPOS ? 0 : p.rodada);
    const etapas = [...new Set(pendentes.map(etapa))].sort((a, b) => a - b);
    let etapaFim = inicio;
    const horarios = [];

    for (const chave of etapas) {
      const bloco = pendentes.filter((p) => etapa(p) === chave);
      const piso = etapaFim;
      while (bloco.length) {
        let melhor = null;
        for (let idx = 0; idx < bloco.length; idx++) {
          const p = bloco[idx];
          const arena = arenas.indexOf(Math.min(...arenas));
          const base = Math.max(arenas[arena], piso);
          const comeco = Math.max(base, livre(p.a), livre(p.b));
          if (!melhor || comeco < melhor.comeco) melhor = { comeco, idx, arena };
          if (comeco === base) break;
        }
        const p = bloco.splice(melhor.idx, 1)[0];
        const fim = melhor.comeco + duracao;
        arenas[melhor.arena] = fim;
        for (const equipe of [p.a, p.b]) if (equipe) livreEquipe.set(equipe, fim);
        horarios.push({ partida: p, arena: melhor.arena + 1, inicio: melhor.comeco, fim });
        etapaFim = Math.max(etapaFim, fim);
      }
    }
    return horarios;
  }

  function resumoTempo(horarios, cfg) {
    const inicio = Math.min(...horarios.map((h) => h.inicio));
    const termino = horarios.length ? Math.max(...horarios.map((h) => h.fim)) : null;
    const total = horarios.length ? termino - inicio : 0;
    return {
      partidas: horarios.length,
      total_min: total,
      disponivel_min: cfg.tempo.tempo_disponivel_min,
      excede: total > cfg.tempo.tempo_disponivel_min,
      termino,
    };
  }

  function formatarMinutos(minutos) {
    const total = Math.max(0, Math.round(minutos));
    const horas = Math.floor(total / 60);
    const resto = total % 60;
    return horas ? `${horas}h${String(resto).padStart(2, "0")}min` : `${resto}min`;
  }

  function formatarHorario(minutosDoDia) {
    const total = Math.round(minutosDoDia) % (24 * 60);
    return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
  }

  return {
    GRUPOS, MATA, TERCEIRO, nomeGrupo, realizada, pronta, perdedor, registrar, limpar, vazio, validarEstado, renomeacaoValida, temSequenciaRealizada, gerado,
    deGrupos, doMataMata, gruposConcluidos, partida, renomearEquipes, gerar, classificacao, classificados,
    gerarMataMata, atualizarMataMata, podio, cronograma, resumoTempo, formatarMinutos, formatarHorario, saldo,
  };
})();
