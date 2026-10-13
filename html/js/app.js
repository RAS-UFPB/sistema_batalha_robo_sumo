const T = Torneio;

const estado = {
  cfg: Config.validar({}),
  torneio: T.vazio(),
  pagina: "config",
  pastaPendente: null,
  filtroStatus: "todas",
  erros: [],
  configComErro: false,
};

const $ = (seletor) => document.querySelector(seletor);
const $$ = (seletor) => [...document.querySelectorAll(seletor)];

const esc = (texto) => String(texto ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[c]);

// ---------- utilidades de interface ----------

let temporizadorToast;
function notificar(mensagem, tipo = "ok") {
  const toast = $("#toast");
  toast.textContent = mensagem;
  toast.className = `toast visivel ${tipo}`;
  clearTimeout(temporizadorToast);
  temporizadorToast = setTimeout(() => toast.classList.remove("visivel"), 4000);
}

function mostrar(pagina, renderizar = true) {
  estado.pagina = pagina;
  $$(".pagina").forEach((el) => el.classList.toggle("ativa", el.id === `pagina-${pagina}`));
  for (const botao of $$("#nav button")) {
    const ativo = botao.dataset.pagina === pagina;
    botao.classList.toggle("ativo", ativo);
    if (ativo) botao.setAttribute("aria-current", "page");
    else botao.removeAttribute("aria-current");
  }
  if (renderizar) renderizarPagina();
}

async function protegido(acao) {
  try {
    await acao();
  } catch (erro) {
    if (erro.name === "AbortError") return;
    console.error(erro);
    notificar(erro.message || String(erro), "erro");
  }
}

class Cronometro {
  constructor(container, minutos) {
    this.total = minutos * 60;
    this.restante = this.total;
    this.inicio = null;
    container.querySelector(".relogio")?.remove();
    this.raiz = document.createElement("div");
    this.raiz.className = "relogio";
    this.raiz.innerHTML = `<div class="visor"></div>
      <div class="botoes"><button class="botao" data-acao="alternar">▶ Iniciar</button>
      <button class="botao" data-acao="zerar">↺ Zerar</button></div>`;
    container.append(this.raiz);
    this.visor = this.raiz.querySelector(".visor");
    this.botao = this.raiz.querySelector('[data-acao="alternar"]');
    this.botao.onclick = () => this.alternar();
    this.raiz.querySelector('[data-acao="zerar"]').onclick = () => this.zerar();
    this.desenhar();
  }

  segundos() {
    return this.inicio === null ? this.restante : this.restante - (performance.now() - this.inicio) / 1000;
  }

  alternar() {
    if (this.segundos() <= 0) this.restante = this.total;
    if (this.inicio === null) {
      this.inicio = performance.now();
      this.botao.textContent = "⏸ Pausar";
      this.intervalo = setInterval(() => this.tique(), 200);
    } else {
      this.restante = this.segundos();
      this.inicio = null;
      this.botao.textContent = "▶ Continuar";
      clearInterval(this.intervalo);
    }
  }

  zerar() {
    clearInterval(this.intervalo);
    this.inicio = null;
    this.restante = this.total;
    this.botao.textContent = "▶ Iniciar";
    this.desenhar();
  }

  parar() {
    clearInterval(this.intervalo);
  }

  tique() {
    this.desenhar();
    if (this.segundos() <= 0) this.finalizar();
  }

  finalizar() {
    clearInterval(this.intervalo);
    this.inicio = null;
    this.restante = 0;
    this.botao.textContent = "▶ Iniciar";
    this.desenhar();
    this.bipar();
  }

  bipar() {
    try {
      const audio = new AudioContext();
      const osc = audio.createOscillator();
      osc.frequency.value = 880;
      osc.connect(audio.destination);
      osc.onended = () => audio.close();
      osc.start();
      osc.stop(audio.currentTime + 0.6);
    } catch {
      // sem áudio disponível
    }
  }

  desenhar() {
    const s = Math.max(0, Math.round(this.segundos()));
    this.visor.textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
    this.visor.classList.toggle("alerta", s <= 30 && s > 10);
    this.visor.classList.toggle("fim", s <= 10);
  }
}

// ---------- carregamento e gravação ----------

// Problemas de leitura ficam num aviso fixo até o usuário fechar (um toast seria sobrescrito logo depois).
function avisarErro(mensagem) {
  estado.erros.push(mensagem);
  renderizarAvisos();
}

function aplicarDados({ textoConfig, estado: dadosEstado, erroEstado, criado }) {
  estado.erros = [];
  estado.configComErro = false;
  try {
    estado.cfg = Config.lerYaml(textoConfig);
  } catch (erro) {
    estado.cfg = Config.validar({});
    estado.configComErro = true;
    avisarErro(`${Config.NOME_ARQUIVO} tem um erro (${erro.message}). Usando valores padrão até você corrigir o arquivo ou salvar por cima.`);
  }
  if (erroEstado) {
    avisarErro(`Os resultados salvos não puderam ser lidos (${erroEstado}). Uma cópia foi guardada como ".corrompido".`);
  }
  estado.torneio = dadosEstado ?? T.vazio();
  if (criado) notificar(`${Config.NOME_ARQUIVO} não existia e foi criado com valores padrão.`);
  preencherFormulario();
  estado.pagina = T.gerado(estado.torneio) ? "partidas" : "config";
  atualizarTudo();
  mostrar(estado.pagina, false);
}

async function salvarEstado() {
  try {
    await Armazenamento.salvarEstado(estado.torneio);
    return true;
  } catch (erro) {
    avisarErro(`Falha ao gravar os resultados na pasta (${erro.message}). Eles continuam salvos neste navegador.`);
    return false;
  }
}

async function iniciar() {
  ligarEventos();
  let tema = "dark";
  try {
    tema = localStorage.getItem("sumo.tema") || tema;
  } catch {
    // sem localStorage fica o tema escuro
  }
  aplicarTema(tema);
  let dados = null;
  if (Armazenamento.suportaPasta()) {
    try {
      dados = await Armazenamento.reconectar(Config.validar({}));
    } catch (erro) {
      console.warn(erro);
    }
  }
  if (dados?.pendente) {
    estado.pastaPendente = dados.pendente;
    dados = null;
  }
  aplicarDados(dados ?? Armazenamento.carregarDoNavegador(Config.validar({})));
}

async function escolherPasta() {
  const dados = await Armazenamento.escolherPasta(estado.cfg);
  estado.pastaPendente = null;
  // Pasta nova e vazia: leva junto a competição que estava no navegador.
  if (dados.criado && !dados.estado && !dados.erroEstado && T.gerado(estado.torneio)) {
    dados.estado = estado.torneio;
    await Armazenamento.salvarEstado(estado.torneio);
  }
  aplicarDados(dados);
  if (!estado.configComErro) {
    notificar(`Pasta conectada. ${Config.NOME_ARQUIVO} ${dados.criado ? "criado" : "carregado"}.`);
  }
}

async function reconectarPasta() {
  const dados = await Armazenamento.reconectar(estado.cfg, true);
  if (!dados || dados.pendente) {
    notificar("Permissão negada para a pasta.", "alerta");
    return;
  }
  estado.pastaPendente = null;
  aplicarDados(dados);
}

function aplicarTema(tema) {
  document.documentElement.dataset.theme = tema;
  try {
    localStorage.setItem("sumo.tema", tema);
  } catch {
    // preferência não persistida
  }
}

// ---------- configuração ----------

const caminho = (obj, rota) => rota.split(".").reduce((o, k) => o[k], obj);

function definir(obj, rota, valor) {
  const chaves = rota.split(".");
  const ultima = chaves.pop();
  chaves.reduce((o, k) => (o[k] ??= {}), obj)[ultima] = valor;
}

function preencherFormulario() {
  for (const input of $$("[data-cfg]")) {
    const valor = caminho(estado.cfg, input.dataset.cfg);
    if (input.type === "checkbox") input.checked = valor;
    else input.value = valor;
  }
  $("#lista-equipes").innerHTML = "";
  estado.cfg.equipes.forEach((nome) => adicionarLinhaEquipe(nome, nome));
  atualizarResumo();
}

function lerFormulario() {
  const dados = { equipes: linhasEquipes().map((l) => l.input.value.trim()).filter(Boolean) };
  for (const input of $$("[data-cfg]")) {
    definir(dados, input.dataset.cfg, input.type === "checkbox" ? input.checked : input.value);
  }
  return dados;
}

function linhasEquipes() {
  return $$("#lista-equipes .equipe-linha").map((linha) => ({ linha, input: linha.querySelector("input") }));
}

function adicionarLinhaEquipe(nome, original = "") {
  const linha = document.createElement("div");
  linha.className = "equipe-linha";
  linha.dataset.original = original;
  linha.innerHTML = `<span class="num"></span><input type="text" aria-label="Nome da equipe">
    <button class="botao icone-so" data-mover="-1" title="Subir">↑</button>
    <button class="botao icone-so" data-mover="1" title="Descer">↓</button>
    <button class="botao icone-so perigo" data-remover title="Remover">✕</button>`;
  linha.querySelector("input").value = nome;
  $("#lista-equipes").append(linha);
}

function numerarEquipes() {
  const linhas = linhasEquipes();
  linhas.forEach(({ linha }, i) => (linha.querySelector(".num").textContent = i + 1));
  $("#contador-equipes").textContent = `${linhas.filter((l) => l.input.value.trim()).length} equipes`;
}

function renomeacoes() {
  const mapa = {};
  for (const { linha, input } of linhasEquipes()) {
    const original = linha.dataset.original;
    const atual = input.value.trim();
    if (original && atual && original !== atual) mapa[original] = atual;
  }
  return mapa;
}

function atualizarResumo() {
  numerarEquipes();
  const resumo = $("#resumo");
  let cfg;
  try {
    cfg = Config.validar(lerFormulario());
  } catch (erro) {
    resumo.className = "resumo ruim";
    resumo.textContent = `⚠ ${erro.message}`;
    return;
  }
  const problemas = Config.problemasParaGerar(cfg);
  if (problemas.length) {
    resumo.className = "resumo ruim";
    resumo.textContent = problemas.map((p) => `⚠ ${p}`).join("\n");
    return;
  }
  const previa = T.gerar(cfg);
  const horarios = T.cronograma(previa, cfg);
  const info = T.resumoTempo(horarios, cfg);
  const jogosGrupo = T.deGrupos(previa).length;
  const tamanhos = previa.grupos.map((g, i) => `${T.nomeGrupo(i)}: ${g.length}`).join(", ");
  const linhas = [
    `Grupos → ${tamanhos}`,
    `${jogosGrupo} partidas de grupo + ${horarios.length - jogosGrupo} de mata-mata`,
    `Duração estimada: ${T.formatarMinutos(info.total_min)} (disponível: ${T.formatarMinutos(info.disponivel_min)})`,
    `Término previsto: ${T.formatarHorario(info.termino)}`,
  ];
  if (info.excede) linhas.push("⚠ Não cabe no tempo disponível — aumente as arenas ou reduza as lutas.");
  resumo.className = `resumo ${info.excede ? "excede" : "ok"}`;
  resumo.textContent = linhas.join("\n");
}

async function salvarConfig() {
  const pendente = $("#nova-equipe").value.trim();
  if (pendente && !linhasEquipes().some((l) => l.input.value.trim() === pendente)) {
    adicionarLinhaEquipe(pendente);
    $("#nova-equipe").value = "";
  }
  let cfg;
  try {
    cfg = Config.validar(lerFormulario());
  } catch (erro) {
    notificar(erro.message, "erro");
    return false;
  }
  if (estado.configComErro && Armazenamento.usandoPasta()
    && !confirm(`O ${Config.NOME_ARQUIVO} atual tem erro de leitura. Substituí-lo pela configuração da tela?`)) return false;
  await Armazenamento.salvarConfig(cfg);
  estado.configComErro = false;
  const mapa = renomeacoes();
  if (Object.keys(mapa).length && T.gerado(estado.torneio)) {
    if (T.renomeacaoValida(estado.torneio, mapa, cfg.equipes)) {
      T.renomearEquipes(estado.torneio, mapa);
      await salvarEstado();
    } else {
      notificar("Renomeação misturada com remoção de equipes: a tabela precisa ser gerada de novo.", "alerta");
    }
  }
  estado.cfg = cfg;
  preencherFormulario();
  atualizarTudo();
  notificar(Armazenamento.usandoPasta() ? `Configuração salva em ${Config.NOME_ARQUIVO}` : "Configuração salva no navegador");
  return true;
}

async function recarregarConfig() {
  const texto = await Armazenamento.recarregarConfig();
  if (texto === null) {
    notificar("Nenhum arquivo salvo ainda.", "alerta");
    return;
  }
  estado.cfg = Config.lerYaml(texto);
  preencherFormulario();
  atualizarTudo();
  notificar("Configuração recarregada.");
}

async function importarYaml(arquivo) {
  const cfg = Config.lerYaml(await arquivo.text());
  estado.cfg = cfg;
  preencherFormulario();
  await Armazenamento.salvarConfig(cfg);
  atualizarTudo();
  notificar(`${arquivo.name} importado.`);
}

function configDivergente() {
  const t = estado.torneio;
  if (!T.gerado(t)) return false;
  const g = estado.cfg.fase_grupos;
  const esperado = t.grupos.reduce((s, grupo) => s + (grupo.length * (grupo.length - 1)) / 2, 0) * (g.ida_e_volta ? 2 : 1);
  const ordenado = (lista) => JSON.stringify([...lista].sort());
  return ordenado(t.equipes) !== ordenado(estado.cfg.equipes)
    || t.grupos.length !== g.num_grupos
    || T.deGrupos(t).length !== esperado;
}

async function gerarCompeticao() {
  if (!(await salvarConfig())) return;
  const problemas = Config.problemasParaGerar(estado.cfg);
  if (problemas.length) {
    notificar(problemas.join(" "), "erro");
    return;
  }
  if (T.gerado(estado.torneio) && !confirm("Gerar uma nova competição apaga todos os resultados já registrados. Continuar?")) return;
  estado.torneio = T.gerar(estado.cfg, $("#sortear").checked);
  await salvarEstado();
  atualizarTudo();
  notificar(`${estado.torneio.partidas.length} partidas geradas.`);
  mostrar("partidas");
}

// ---------- resultados ----------

let cronometroModal = null;
let partidaAberta = null;

function abrirPartida(id) {
  const p = T.partida(estado.torneio, id);
  if (!p || !T.pronta(p)) {
    notificar("Essa partida ainda não tem as duas equipes definidas.", "alerta");
    return;
  }
  partidaAberta = p;
  $("#modal-titulo").textContent = p.rotulo;
  $("#modal-a").textContent = p.a;
  $("#modal-b").textContent = p.b;
  $("#modal-pa").value = p.pontos_a ?? "";
  $("#modal-pb").value = p.pontos_b ?? "";
  $("#modal-vence-a").textContent = `🏆 ${p.a}`;
  $("#modal-vence-b").textContent = `🏆 ${p.b}`;
  $("#modal-empate").hidden = !(p.fase === T.GRUPOS && estado.cfg.fase_grupos.permitir_empate);
  $("#modal-limpar").style.visibility = T.realizada(p) ? "visible" : "hidden";
  cronometroModal?.parar();
  cronometroModal = new Cronometro($("#cronometro-modal"), estado.cfg.tempo.duracao_luta_min);
  focoAntesDoModal = document.activeElement;
  $("#modal").classList.add("aberto");
  $("#modal-vence-a").focus();
}

let focoAntesDoModal = null;

function prenderFoco(evento) {
  const focaveis = $$("#modal button:not([hidden]), #modal input").filter((el) => el.offsetParent !== null);
  const primeiro = focaveis[0];
  const ultimo = focaveis.at(-1);
  if (evento.shiftKey && document.activeElement === primeiro) {
    evento.preventDefault();
    ultimo.focus();
  } else if (!evento.shiftKey && document.activeElement === ultimo) {
    evento.preventDefault();
    primeiro.focus();
  }
}

function fecharModal() {
  $("#modal").classList.remove("aberto");
  cronometroModal?.parar();
  partidaAberta = null;
  focoAntesDoModal?.focus?.();
}

const lerPlacar = (seletor) => {
  const valor = $(seletor).value.trim();
  return valor === "" ? null : Math.min(99, Math.max(0, parseInt(valor, 10) || 0));
};

async function registrar(p, vencedor, limpar = false) {
  const t = estado.torneio;
  if (p.fase === T.GRUPOS && t.mata_mata_gerado
    && !confirm("O mata-mata já foi gerado. Alterar a fase de grupos descarta o mata-mata atual. Continuar?")) return;
  const mudaVencedor = limpar || vencedor !== p.vencedor;
  if (p.fase !== T.GRUPOS && mudaVencedor && T.temSequenciaRealizada(t, p)
    && !confirm("As fases seguintes já têm resultado e serão apagadas. Continuar?")) return;
  const pa = lerPlacar("#modal-pa");
  const pb = lerPlacar("#modal-pb");
  fecharModal();
  if (p.fase === T.GRUPOS && t.mata_mata_gerado) {
    t.partidas = T.deGrupos(t);
    t.mata_mata_gerado = false;
  }
  const tinhaPodio = T.podio(t, estado.cfg).length > 0;
  if (limpar) T.limpar(p);
  else T.registrar(p, vencedor, pa, pb);
  T.atualizarMataMata(t);
  const salvou = await salvarEstado();
  atualizarTudo();
  if (salvou) notificar(`${p.rotulo}: ${limpar ? "resultado removido" : vencedor ? `vitória de ${vencedor}` : "empate"}`);
  const podio = T.podio(t, estado.cfg);
  if (podio.length && !tinhaPodio) {
    notificar(`🏆 Campeão: ${podio[0][1][0]}!`);
    mostrar("aovivo");
  }
}

async function gerarMataMata() {
  const t = estado.torneio;
  if (!T.gruposConcluidos(t)
    && !confirm("Ainda há partidas de grupo sem resultado. Gerar o mata-mata com a classificação atual?")) return;
  if (t.mata_mata_gerado && !confirm("O mata-mata atual e seus resultados serão descartados. Continuar?")) return;
  T.gerarMataMata(t, estado.cfg);
  await salvarEstado();
  atualizarTudo();
  notificar("Chaveamento gerado.");
}

function proximasProntas() {
  return T.cronograma(estado.torneio, estado.cfg)
    .map((h) => h.partida)
    .filter((p) => p.id > 0 && T.pronta(p) && !T.realizada(p));
}

// ---------- renderização ----------

function atualizarTudo() {
  const { cfg, torneio } = estado;
  $("#titulo").textContent = cfg.competicao.nome || "Competição de Robô Sumô";
  document.title = `Sumô · ${cfg.competicao.nome}`;
  $("#subtitulo").textContent = [cfg.competicao.local, cfg.competicao.data, `${cfg.equipes.length} equipes`]
    .filter(Boolean).join("  ·  ");

  const jogos = torneio.partidas.filter((p) => !p.bye);
  const feitos = jogos.filter(T.realizada).length;
  $("#progresso").innerHTML = jogos.length
    ? `${feitos}/${jogos.length} partidas realizadas<div class="barra-progresso"><span style="width:${(100 * feitos) / jogos.length}%"></span></div>`
    : "";

  $("#origem-arquivo").innerHTML = `<strong>${esc(Armazenamento.descricao())}</strong>`;
  $("#btn-pasta").hidden = !Armazenamento.suportaPasta();
  renderizarAvisos();
  renderizarPagina();
}

function renderizarAvisos() {
  const avisos = estado.erros.map((mensagem, i) => `<div class="aviso erro">⚠ ${esc(mensagem)}
    <div class="acoes"><button class="botao pequeno" data-fechar-erro="${i}">Fechar</button></div></div>`);
  if (estado.pastaPendente) {
    avisos.push(`<div class="aviso info">📁 Pasta "${esc(estado.pastaPendente)}" usada da última vez.
      <div class="acoes"><button class="botao pequeno primario" data-acao="reconectar">Reconectar</button></div></div>`);
  } else if (!Armazenamento.usandoPasta()) {
    avisos.push(Armazenamento.suportaPasta()
      ? `<div class="aviso info">Os dados estão só neste navegador. Escolha uma pasta para criar/ler o <b>${Config.NOME_ARQUIVO}</b>.
          <div class="acoes"><button class="botao pequeno primario" data-acao="pasta">📁 Escolher pasta</button></div></div>`
      : `<div class="aviso info">Este navegador não grava arquivos direto. Use <b>Baixar YAML</b> / <b>Importar YAML</b> na Configuração.</div>`);
  }
  if (configDivergente()) {
    avisos.push(`<div class="aviso">⚠ A configuração mudou desde que a tabela foi gerada.
      <div class="acoes"><button class="botao pequeno" data-acao="ir-config">Revisar e gerar novamente</button></div></div>`);
  }
  $("#avisos").innerHTML = avisos.join("");
}

function renderizarPagina() {
  const renderizadores = {
    config: atualizarResumo,
    partidas: renderizarPartidas,
    classificacao: renderizarClassificacao,
    mata: renderizarMataMata,
    cronograma: renderizarCronograma,
    aovivo: renderizarAoVivo,
  };
  renderizadores[estado.pagina]();
}

function descreverResultado(p) {
  if (!T.realizada(p)) return "—";
  const placar = p.pontos_a !== null && p.pontos_b !== null ? `${p.pontos_a} × ${p.pontos_b}` : "";
  if (p.empate) return `Empate ${placar}`.trim();
  return `${p.vencedor === p.a ? "◀" : "▶"} ${placar}`.trim();
}

const vazio = (mensagem) => `<div class="vazio">${mensagem}</div>`;

function renderizarPartidas() {
  const t = estado.torneio;
  if (!T.gerado(t)) {
    $("#partidas").innerHTML = vazio("Nenhuma competição gerada ainda.<br>Vá em <b>Configuração</b> e clique em <b>Gerar competição</b>.");
    return;
  }
  const select = $("#filtro-fase");
  const opcoes = [["todas", "Todas as fases"]];
  if (t.grupos.length === 1) opcoes.push(["g0", "Fase de grupos"]);
  else t.grupos.forEach((_, i) => opcoes.push([`g${i}`, `Grupo ${T.nomeGrupo(i)}`]));
  if (t.mata_mata_gerado) opcoes.push(["mata", "Mata-mata"]);
  const atual = opcoes.some(([v]) => v === select.value) ? select.value : "todas";
  select.innerHTML = opcoes.map(([v, r]) => `<option value="${v}">${r}</option>`).join("");
  select.value = atual;

  const proxima = proximasProntas()[0];
  const linhas = t.partidas.filter((p) => !p.bye).map((p, i) => ({ p, n: i + 1 })).filter(({ p }) => {
    if (atual === "mata" && p.fase === T.GRUPOS) return false;
    if (atual.startsWith("g") && (p.fase !== T.GRUPOS || `g${p.grupo}` !== atual)) return false;
    if (estado.filtroStatus === "pendentes" && T.realizada(p)) return false;
    if (estado.filtroStatus === "realizadas" && !T.realizada(p)) return false;
    return true;
  });

  const corpo = linhas.map(({ p, n }) => {
    const classe = proxima?.id === p.id ? "proxima" : T.realizada(p) ? "feito" : "";
    const situacao = T.realizada(p) ? '<span class="etiqueta ok">✓ Realizada</span>'
      : T.pronta(p) ? '<span class="etiqueta pendente">Pendente</span>' : '<span class="etiqueta">Aguardando</span>';
    const nome = (equipe) => `<span class="${p.vencedor && p.vencedor === equipe ? "vencedor" : ""}">${esc(equipe ?? "a definir")}</span>`;
    return `<tr class="clicavel ${classe}" data-partida="${p.id}" tabindex="0" role="button">
      <td class="c">${n}</td><td>${esc(p.rotulo)}</td><td class="d">${nome(p.a)}</td>
      <td class="c">${descreverResultado(p)}</td><td>${nome(p.b)}</td><td class="c">${situacao}</td></tr>`;
  }).join("");
  $("#partidas").innerHTML = `<div class="tabela-moldura"><table>
    <thead><tr><th class="c">#</th><th>Rodada</th><th class="d">Equipe A</th><th class="c">Resultado</th><th>Equipe B</th><th class="c">Situação</th></tr></thead>
    <tbody>${corpo || `<tr><td colspan="6" class="c suave">Nenhuma partida neste filtro.</td></tr>`}</tbody></table></div>`;
}

function renderizarClassificacao() {
  const { torneio: t, cfg } = estado;
  if (!T.gerado(t)) {
    $("#classificacao").innerHTML = vazio("Gere a competição para ver a classificação.");
    return;
  }
  const avancam = cfg.mata_mata.ativo ? cfg.mata_mata.classificados_por_grupo : 0;
  $("#classificacao").style.gridTemplateColumns = t.grupos.length > 1 ? "" : "1fr";
  $("#classificacao").innerHTML = t.grupos.map((_, g) => {
    const linhas = T.classificacao(t, g, cfg).map((l, i) => `<tr class="${i < avancam ? "classificado" : ""}">
      <td class="c">${i + 1}</td><td><b>${esc(l.equipe)}</b></td><td class="c"><b>${l.pontos}</b></td>
      <td class="c">${l.jogos}</td><td class="c">${l.vitorias}</td><td class="c">${l.empates}</td><td class="c">${l.derrotas}</td>
      <td class="c">${l.yukos_pro}:${l.yukos_contra}</td><td class="c">${T.saldo(l) >= 0 ? "+" : ""}${T.saldo(l)}</td></tr>`).join("");
    return `<div class="card"><h3>${t.grupos.length > 1 ? `Grupo ${T.nomeGrupo(g)}` : "Classificação geral"}</h3>
      <div class="tabela-moldura"><table><thead><tr><th class="c">#</th><th>Equipe</th><th class="c">Pts</th><th class="c">J</th>
      <th class="c">V</th><th class="c">E</th><th class="c">D</th><th class="c">Yukos</th><th class="c">Saldo</th></tr></thead>
      <tbody>${linhas}</tbody></table></div></div>`;
  }).join("");
}

function renderizarMataMata() {
  const { torneio: t, cfg } = estado;
  const botao = $("#btn-mata");
  botao.disabled = !(cfg.mata_mata.ativo && T.gerado(t));
  botao.textContent = t.mata_mata_gerado ? "↺ Refazer mata-mata" : "◆ Gerar mata-mata";
  const info = $("#info-mata");
  const chave = $("#chave");

  if (!cfg.mata_mata.ativo) {
    info.textContent = "Mata-mata desativado na configuração.";
    chave.innerHTML = vazio("Sem mata-mata: o campeão é o líder da classificação.");
    return;
  }
  if (!T.gerado(t)) {
    info.textContent = "";
    chave.innerHTML = vazio("Gere a competição primeiro.");
    return;
  }
  if (!t.mata_mata_gerado) {
    const pendentes = T.deGrupos(t).filter((p) => !T.realizada(p)).length;
    info.textContent = pendentes ? `Faltam ${pendentes} partida(s) de grupo.` : "Fase de grupos concluída — pronto para gerar!";
    const sementes = T.classificados(t, cfg).map((s, i) => `<div class="semente"><b>${i + 1}ª</b><b>${esc(s.equipe)}</b>
      <span class="suave">${esc(s.descricao)}</span></div>`).join("");
    chave.innerHTML = `<div style="padding: 20px"><h3 style="margin-bottom: 12px">${pendentes ? "Classificados (parcial)" : "Classificados"}</h3>
      <div class="sementes">${sementes}</div></div>`;
    return;
  }
  info.textContent = "Clique em uma partida destacada para registrar o resultado.";
  chave.innerHTML = desenharChave(t);
}

function desenharChave(t) {
  const LARGURA = 240;
  const ALTURA = 66;
  const ESPACO_X = 70;
  const ESPACO_Y = 26;
  const TOPO = 50;

  const mata = T.doMataMata(t).filter((p) => p.fase === T.MATA);
  const rodadas = new Map();
  for (const p of mata) rodadas.set(p.rodada, [...(rodadas.get(p.rodada) || []), p]);
  const alturaTotal = rodadas.get(1).length * (ALTURA + ESPACO_Y);
  const centros = new Map();
  const caixas = [];
  const linhas = [];
  const titulos = [];

  for (const [r, partidas] of [...rodadas.entries()].sort((a, b) => a[0] - b[0])) {
    const x = 20 + (r - 1) * (LARGURA + ESPACO_X);
    titulos.push(`<div class="titulo-rodada" style="left:${x}px">${esc(partidas[0].rotulo.replace(/\s\d+$/, ""))}</div>`);
    const fatia = alturaTotal / partidas.length;
    partidas.forEach((p, i) => {
      const y = TOPO + fatia * i + (fatia - ALTURA) / 2;
      centros.set(p.id, { x, y: y + ALTURA / 2 });
      for (const [origem, fracao] of [[p.origem_a, 0.25], [p.origem_b, 0.75]]) {
        const o = origem && centros.get(origem.partida);
        if (!o) continue;
        const meio = o.x + LARGURA + ESPACO_X / 2;
        const destinoY = y + ALTURA * fracao;
        linhas.push(`M${o.x + LARGURA} ${o.y} H${meio} V${destinoY} H${x}`);
      }
      caixas.push(caixaJogo(p, x, y));
    });
  }

  const final = mata.at(-1);
  const posFinal = centros.get(final.id);
  const terceiro = T.doMataMata(t).find((p) => p.fase === T.TERCEIRO);
  let alturaExtra = 0;
  if (terceiro) {
    const y = posFinal.y + ALTURA / 2 + 60;
    titulos.push(`<div class="titulo-rodada" style="left:${posFinal.x}px; top:${y - 26}px">Disputa de 3º lugar</div>`);
    caixas.push(caixaJogo(terceiro, posFinal.x, y));
    alturaExtra = Math.max(0, y + ALTURA - (TOPO + alturaTotal)) + 20;
  }

  const podio = T.podio(t, estado.cfg);
  if (podio.length) {
    const cores = ["l1", "l2", "l3"];
    caixas.push(`<div class="podio-chave podio" style="left:${posFinal.x + LARGURA + 40}px; top:${posFinal.y - 70}px">
      <div class="trofeu">🏆</div>${podio.map(([lugar, equipes], i) =>
      `<div class="lugar ${cores[i]}">${lugar} ${equipes.map(esc).join(" / ")}</div>`).join("")}</div>`);
  }

  const largura = 20 + rodadas.size * (LARGURA + ESPACO_X) + 280;
  const altura = TOPO + alturaTotal + alturaExtra + 20;
  return `<div class="chave" style="width:${largura}px; height:${altura}px">
    <svg width="${largura}" height="${altura}"><path d="${linhas.join(" ")}" fill="none" stroke="var(--borda)" stroke-width="2"/></svg>
    ${titulos.join("")}${caixas.join("")}</div>`;
}

function caixaJogo(p, x, y) {
  const clicavel = T.pronta(p);
  const lado = (equipe, pontos) => {
    const ganhou = p.vencedor !== null && equipe === p.vencedor && !p.bye;
    const classe = ganhou ? "ganhou" : !equipe ? "indefinido" : T.realizada(p) && !p.bye ? "perdeu" : "";
    const nome = equipe ?? (p.bye ? "— bye —" : "a definir");
    return `<div class="lado ${classe}"><span>${esc(nome)}</span><span>${pontos ?? ""}</span></div>`;
  };
  const classes = clicavel ? `clicavel ${T.realizada(p) ? "" : "disponivel"}` : "";
  return `<div class="jogo ${classes}" style="left:${x}px; top:${y}px"
    ${clicavel ? `data-partida="${p.id}" title="${esc(p.rotulo)}" tabindex="0" role="button"` : ""}>
    ${lado(p.a, p.pontos_a)}${lado(p.b, p.pontos_b)}</div>`;
}

function renderizarCronograma() {
  const { cfg, torneio } = estado;
  const base = T.gerado(torneio) ? torneio : Config.problemasParaGerar(cfg).length ? null : T.gerar(cfg);
  const horarios = base ? T.cronograma(base, cfg) : [];
  const info = T.resumoTempo(horarios, cfg);
  const folga = info.disponivel_min - info.total_min;
  const kpi = (rotulo, valor, classe = "") => `<div class="card kpi"><div class="rotulo">${rotulo}</div><div class="valor ${classe}">${valor}</div></div>`;
  $("#kpis").innerHTML = [
    kpi("Partidas", info.partidas),
    kpi("Duração estimada", T.formatarMinutos(info.total_min)),
    kpi("Término previsto", info.termino === null ? "—" : T.formatarHorario(info.termino)),
    kpi("Folga", `${folga < 0 ? "−" : ""}${T.formatarMinutos(Math.abs(folga))}`, folga < 0 ? "ruim" : "bom"),
  ].join("");

  if (!horarios.length) {
    $("#cronograma").innerHTML = vazio("Configure as equipes para ver o cronograma.");
    return;
  }
  const aviso = T.gerado(torneio) ? "" : `<p class="suave pequeno">Prévia com base na configuração atual (competição ainda não gerada).</p>`;
  const corpo = horarios.map(({ partida: p, arena, inicio }) => {
    const situacao = T.realizada(p) ? '<span class="etiqueta ok">✓</span>'
      : p.id < 0 ? '<span class="etiqueta">prevista</span>' : '<span class="etiqueta pendente">pendente</span>';
    return `<tr class="${T.realizada(p) ? "feito" : ""} ${p.id > 0 && T.gerado(torneio) ? "clicavel" : ""}" ${p.id > 0 && T.gerado(torneio) ? `data-partida="${p.id}" tabindex="0" role="button"` : ""}>
      <td class="c"><b>${T.formatarHorario(inicio)}</b></td><td class="c">${arena}</td><td>${esc(p.rotulo)}</td>
      <td class="d">${esc(p.a ?? "a definir")}</td><td class="c suave">×</td><td>${esc(p.b ?? "a definir")}</td><td class="c">${situacao}</td></tr>`;
  }).join("");
  $("#cronograma").innerHTML = `${aviso}<div class="tabela-moldura"><table><thead><tr><th class="c">Horário</th><th class="c">Arena</th>
    <th>Partida</th><th class="d">Equipe A</th><th></th><th>Equipe B</th><th class="c">Situação</th></tr></thead><tbody>${corpo}</tbody></table></div>`;
}

let cronometroVivo = null;
let minutosVivo = null;

function renderizarAoVivo() {
  const { cfg, torneio } = estado;
  if (minutosVivo !== cfg.tempo.duracao_luta_min) {
    cronometroVivo?.parar();
    cronometroVivo = new Cronometro($("#cronometro-vivo"), cfg.tempo.duracao_luta_min);
    minutosVivo = cfg.tempo.duracao_luta_min;
  }

  const blocos = [];
  const podio = T.podio(torneio, cfg);
  if (podio.length) {
    blocos.push(`<div class="card"><h3>🏆 Pódio</h3><div class="podio">${podio.map(([lugar, equipes], i) =>
      `<div class="lugar l${i + 1}">${lugar}  ${equipes.map(esc).join(" / ")}</div>`).join("")}</div></div>`);
  }

  const prontas = proximasProntas();
  const emQuadra = [];
  const ocupadas = new Set();
  for (const p of prontas) {
    if (emQuadra.length === cfg.tempo.num_arenas) break;
    if (ocupadas.has(p.a) || ocupadas.has(p.b)) continue;
    emQuadra.push(p);
    ocupadas.add(p.a).add(p.b);
  }
  emQuadra.forEach((p, i) => blocos.push(`<div class="card arena">
    <div class="topo"><b>ARENA ${i + 1}</b><span>${esc(p.rotulo)}</span></div>
    <div class="confronto"><div class="equipe a">${esc(p.a)}</div><div class="vs">VS</div><div class="equipe b">${esc(p.b)}</div></div>
    <div class="acoes"><button class="botao primario" data-partida="${p.id}">Registrar resultado</button></div></div>`));

  if (!T.gerado(torneio)) blocos.push(vazio("Nenhuma competição em andamento."));
  else if (!emQuadra.length && !podio.length) blocos.push(vazio("Aguardando a próxima fase.<br>Gere o mata-mata quando os grupos terminarem."));
  $("#arenas").innerHTML = blocos.join("");

  const fila = prontas.filter((p) => !emQuadra.includes(p)).slice(0, 10);
  $("#fila").innerHTML = fila.length
    ? fila.map((p) => `<div class="item"><small>${esc(p.rotulo)}</small><b>${esc(p.a)}</b> × <b>${esc(p.b)}</b></div>`).join("")
    : `<span class="suave">Nada na fila.</span>`;
}

async function alternarTelao() {
  if (document.fullscreenElement) {
    await document.exitFullscreen();
    return;
  }
  mostrar("aovivo");
  await document.documentElement.requestFullscreen?.();
  document.body.classList.add("telao");
}

// ---------- eventos ----------

function ligarEventos() {
  $("#nav").addEventListener("click", (e) => {
    const botao = e.target.closest("button[data-pagina]");
    if (botao) mostrar(botao.dataset.pagina);
  });

  document.body.addEventListener("click", (e) => {
    const alvo = e.target.closest("[data-partida]");
    if (alvo && !e.target.closest("#modal")) abrirPartida(Number(alvo.dataset.partida));
    const acao = e.target.closest("[data-acao]")?.dataset.acao;
    if (acao === "pasta") protegido(escolherPasta);
    if (acao === "reconectar") protegido(reconectarPasta);
    if (acao === "ir-config") mostrar("config");
    const erro = e.target.closest("[data-fechar-erro]");
    if (erro) {
      estado.erros.splice(Number(erro.dataset.fecharErro), 1);
      renderizarAvisos();
    }
  });

  $("#btn-pasta").onclick = () => protegido(escolherPasta);
  $("#btn-tema").onclick = () => aplicarTema(document.documentElement.dataset.theme === "light" ? "dark" : "light");

  let resumoAgendado;
  const agendarResumo = () => {
    numerarEquipes();
    clearTimeout(resumoAgendado);
    resumoAgendado = setTimeout(atualizarResumo, 250);
  };
  $("#pagina-config").addEventListener("input", agendarResumo);
  $("#pagina-config").addEventListener("change", agendarResumo);

  $("#form-equipe").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("#nova-equipe");
    const nome = input.value.trim();
    if (!nome) return;
    if (linhasEquipes().some((l) => l.input.value.trim() === nome)) {
      notificar(`Já existe uma equipe chamada "${nome}".`, "alerta");
      return;
    }
    adicionarLinhaEquipe(nome);
    input.value = "";
    atualizarResumo();
  });

  $("#lista-equipes").addEventListener("click", (e) => {
    const linha = e.target.closest(".equipe-linha");
    if (!linha) return;
    if (e.target.closest("[data-remover]")) linha.remove();
    const mover = e.target.closest("[data-mover]")?.dataset.mover;
    if (mover === "-1" && linha.previousElementSibling) linha.previousElementSibling.before(linha);
    if (mover === "1" && linha.nextElementSibling) linha.nextElementSibling.after(linha);
    atualizarResumo();
  });

  $("#btn-colar").onclick = () => {
    $("#area-colar").hidden = !$("#area-colar").hidden;
    $("#texto-colar").focus();
  };
  $("#btn-confirmar-colar").onclick = () => {
    const existentes = new Set(linhasEquipes().map((l) => l.input.value.trim()));
    for (const nome of $("#texto-colar").value.split("\n").map((n) => n.trim())) {
      if (nome && !existentes.has(nome)) {
        adicionarLinhaEquipe(nome);
        existentes.add(nome);
      }
    }
    $("#texto-colar").value = "";
    $("#area-colar").hidden = true;
    atualizarResumo();
  };
  $("#btn-limpar-equipes").onclick = () => {
    if (confirm("Remover todas as equipes da lista?")) {
      $("#lista-equipes").innerHTML = "";
      atualizarResumo();
    }
  };

  $("#btn-salvar").onclick = () => protegido(salvarConfig);
  $("#btn-recarregar").onclick = () => protegido(recarregarConfig);
  $("#btn-baixar-yaml").onclick = () => protegido(async () => Armazenamento.baixarYaml(Config.validar(lerFormulario())));
  $("#input-yaml").onchange = (e) => {
    const arquivo = e.target.files[0];
    e.target.value = "";
    if (arquivo) protegido(() => importarYaml(arquivo));
  };
  $("#btn-gerar").onclick = () => protegido(gerarCompeticao);

  $("#filtro-fase").onchange = renderizarPartidas;
  $("#filtro-status").addEventListener("click", (e) => {
    const botao = e.target.closest("button");
    if (!botao) return;
    estado.filtroStatus = botao.dataset.valor;
    $$("#filtro-status button").forEach((b) => b.classList.toggle("ativo", b === botao));
    renderizarPartidas();
  });
  $("#btn-proxima").onclick = () => {
    const proxima = proximasProntas()[0];
    if (proxima) abrirPartida(proxima.id);
    else notificar("Não há partidas pendentes com equipes definidas.", "alerta");
  };

  $("#btn-mata").onclick = () => protegido(gerarMataMata);
  $("#btn-telao").onclick = () => protegido(alternarTelao);
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement) document.body.classList.remove("telao");
  });

  $("#modal-vence-a").onclick = () => protegido(() => registrar(partidaAberta, partidaAberta.a));
  $("#modal-vence-b").onclick = () => protegido(() => registrar(partidaAberta, partidaAberta.b));
  $("#modal-empate").onclick = () => protegido(() => registrar(partidaAberta, null));
  $("#modal-limpar").onclick = () => protegido(() => registrar(partidaAberta, null, true));
  $("#modal-cancelar").onclick = fecharModal;
  $("#modal").addEventListener("click", (e) => {
    if (e.target.id === "modal") fecharModal();
  });

  document.addEventListener("keydown", (e) => {
    const modalAberto = $("#modal").classList.contains("aberto");
    if (e.key === "Escape" && modalAberto) fecharModal();
    if (e.key === "Tab" && modalAberto) prenderFoco(e);
    const alvo = e.target.closest?.("[data-partida][role=button]");
    if (alvo && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      abrirPartida(Number(alvo.dataset.partida));
    }
    if ((e.ctrlKey || e.metaKey) && e.key === "s") {
      e.preventDefault();
      protegido(salvarConfig);
    }
  });
}

protegido(iniciar);
