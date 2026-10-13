const Config = (() => {
  const NOME_ARQUIVO = "sumo_config.yaml";

  const PADRAO = {
    competicao: { nome: "Competição de Robô Sumô", local: "", data: "" },
    equipes: Array.from({ length: 8 }, (_, i) => `Equipe ${i + 1}`),
    fase_grupos: {
      num_grupos: 1,
      ida_e_volta: false,
      permitir_empate: true,
      pontos_vitoria: 3,
      pontos_empate: 1,
      pontos_derrota: 0,
    },
    mata_mata: { ativo: true, classificados_por_grupo: 4, disputa_terceiro: true },
    tempo: {
      inicio: "09:00",
      duracao_luta_min: 3,
      preparacao_min: 2,
      num_arenas: 1,
      tempo_disponivel_min: 240,
    },
  };

  const CABECALHO = `# Configuração da competição de robô sumô.
# Pode ser editado à mão ou pela interface (aba Configuração).
#
# equipes: lista com o nome de cada equipe (sem repetir).
# fase_grupos.num_grupos: as equipes são distribuídas entre os grupos;
#   dentro de cada grupo todos jogam contra todos.
# mata_mata.classificados_por_grupo: quantas equipes de cada grupo avançam.
#   Se o total não for potência de 2, os melhores colocados ganham "bye".
# tempo.inicio: horário de início no formato HH:MM.

`;

  class ErroConfig extends Error {}

  const ehObjeto = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

  const ROTULOS = {
    num_grupos: "Número de grupos",
    pontos_vitoria: "Pontos por vitória",
    pontos_empate: "Pontos por empate",
    pontos_derrota: "Pontos por derrota",
    classificados_por_grupo: "Classificados por grupo",
    num_arenas: "Arenas em paralelo",
    duracao_luta_min: "Duração da luta",
    preparacao_min: "Preparação/troca",
    tempo_disponivel_min: "Tempo disponível",
    ida_e_volta: "Ida e volta",
    permitir_empate: "Permitir empate",
    ativo: "Ter mata-mata",
    disputa_terceiro: "Disputa de 3º lugar",
  };

  // Seções vazias no YAML (ex.: "tempo:" sem filhos) chegam como null e mantêm o padrão.
  function mesclar(base, extra) {
    const resultado = structuredClone(base);
    for (const [chave, valor] of Object.entries(extra || {})) {
      if (valor === null || valor === undefined) continue;
      resultado[chave] = ehObjeto(valor) && ehObjeto(resultado[chave]) ? mesclar(resultado[chave], valor) : valor;
    }
    return resultado;
  }

  function numero(valor, campo, { inteiro = false, min = -Infinity, max = Infinity } = {}) {
    const texto = String(valor ?? "").trim().replace(",", ".");
    const n = Number(texto);
    const tipo = inteiro ? "um número inteiro" : "um número";
    if (texto === "" || !Number.isFinite(n) || (inteiro && !Number.isInteger(n))) {
      throw new ErroConfig(`"${ROTULOS[campo]}" deve ser ${tipo}.`);
    }
    if (n < min || n > max) {
      throw new ErroConfig(`"${ROTULOS[campo]}" deve estar entre ${min} e ${max === Infinity ? "∞" : max}.`);
    }
    return n;
  }

  const inteiro = (valor, campo, min = 0, max = 999) => numero(valor, campo, { inteiro: true, min, max });
  const decimal = (valor, campo, min = 0) => numero(valor, campo, { min, max: 24 * 60 });

  function booleano(valor, campo) {
    if (typeof valor === "boolean") return valor;
    const texto = String(valor).trim().toLowerCase();
    if (["true", "sim", "s", "yes", "1"].includes(texto)) return true;
    if (["false", "nao", "não", "n", "no", "0"].includes(texto)) return false;
    throw new ErroConfig(`"${ROTULOS[campo]}" deve ser true ou false.`);
  }

  function validar(bruto) {
    const cfg = mesclar(PADRAO, bruto);
    for (const secao of ["competicao", "fase_grupos", "mata_mata", "tempo"]) {
      if (!ehObjeto(cfg[secao])) throw new ErroConfig(`'${secao}' deve ser um bloco de chaves no YAML.`);
    }
    if (!Array.isArray(cfg.equipes)) throw new ErroConfig("'equipes' deve ser uma lista de nomes.");
    cfg.equipes = cfg.equipes
      .map((item) => {
        const nome = ehObjeto(item) ? item.nome : item;
        if (typeof nome === "boolean") throw new ErroConfig(`Nome de equipe lido como ${nome} no YAML: coloque entre aspas.`);
        return String(nome ?? "").trim();
      })
      .filter(Boolean);

    const repetidos = [...new Set(cfg.equipes.filter((n, i) => cfg.equipes.indexOf(n) !== i))];
    if (repetidos.length) throw new ErroConfig(`Nomes de equipe repetidos: ${repetidos.join(", ")}`);

    for (const chave of ["nome", "local", "data"]) {
      const valor = cfg.competicao[chave];
      cfg.competicao[chave] = valor instanceof Date ? valor.toISOString().slice(0, 10) : String(valor ?? "").trim();
    }

    const g = cfg.fase_grupos;
    g.num_grupos = inteiro(g.num_grupos, "num_grupos", 1, 64);
    for (const chave of ["pontos_vitoria", "pontos_empate", "pontos_derrota"]) g[chave] = inteiro(g[chave], chave, -99);
    g.ida_e_volta = booleano(g.ida_e_volta, "ida_e_volta");
    g.permitir_empate = booleano(g.permitir_empate, "permitir_empate");

    const m = cfg.mata_mata;
    m.ativo = booleano(m.ativo, "ativo");
    m.disputa_terceiro = booleano(m.disputa_terceiro, "disputa_terceiro");
    m.classificados_por_grupo = inteiro(m.classificados_por_grupo, "classificados_por_grupo", 1, 256);

    const t = cfg.tempo;
    t.inicio = String(t.inicio).trim();
    t.num_arenas = inteiro(t.num_arenas, "num_arenas", 1, 64);
    t.duracao_luta_min = decimal(t.duracao_luta_min, "duracao_luta_min", 0.5);
    t.preparacao_min = decimal(t.preparacao_min, "preparacao_min");
    t.tempo_disponivel_min = decimal(t.tempo_disponivel_min, "tempo_disponivel_min");

    if (!horarioValido(t.inicio)) throw new ErroConfig("Horário de início deve estar no formato HH:MM.");
    return cfg;
  }

  function horarioValido(texto) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(texto);
    return Boolean(m) && Number(m[1]) < 24 && Number(m[2]) < 60;
  }

  function problemasParaGerar(cfg) {
    const problemas = [];
    const n = cfg.equipes.length;
    const grupos = cfg.fase_grupos.num_grupos;
    const porGrupo = cfg.mata_mata.classificados_por_grupo;
    if (n < 2) problemas.push("Cadastre pelo menos 2 equipes.");
    else if (n < grupos * 2) problemas.push(`${n} equipes não bastam para ${grupos} grupos (mínimo 2 por grupo).`);
    if (cfg.mata_mata.ativo && n >= 2) {
      const menorGrupo = Math.floor(n / grupos);
      if (porGrupo > menorGrupo) {
        problemas.push(`Classificados por grupo (${porGrupo}) é maior que o menor grupo (${menorGrupo} equipes).`);
      }
      if (porGrupo * grupos < 2) problemas.push("O mata-mata precisa de pelo menos 2 classificados no total.");
    }
    if (!cfg.mata_mata.ativo && grupos > 1) problemas.push("Sem mata-mata o campeão sai da tabela: use 1 grupo só.");
    return problemas;
  }

  function lerYaml(texto) {
    let bruto;
    try {
      bruto = jsyaml.load(texto) ?? {};
    } catch (erro) {
      throw new ErroConfig(`Erro de sintaxe no YAML: ${erro.message}`);
    }
    if (!ehObjeto(bruto)) throw new ErroConfig("O arquivo YAML deve conter um mapa de chaves no nível principal.");
    return validar(bruto);
  }

  function paraYaml(cfg) {
    return CABECALHO + jsyaml.dump(cfg, { lineWidth: -1, noCompatMode: false, quotingType: '"' });
  }

  return { NOME_ARQUIVO, PADRAO, ErroConfig, validar, problemasParaGerar, lerYaml, paraYaml };
})();
