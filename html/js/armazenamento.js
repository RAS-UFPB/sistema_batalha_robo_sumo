// Guarda configuração (YAML) e resultados (JSON). Com a File System Access API (Chrome/Edge) os arquivos
// ficam numa pasta escolhida pelo usuário; nos demais navegadores ficam no navegador, com download/upload.
const Armazenamento = (() => {
  const CHAVE_CONFIG = "sumo.config.yaml";
  const CHAVE_ESTADO = "sumo.estado.json";
  const ARQUIVO_ESTADO = Config.NOME_ARQUIVO.replace(/\.ya?ml$/, ".estado.json");
  const ARQUIVO_CORROMPIDO = ARQUIVO_ESTADO.replace(".json", ".corrompido.json");

  let pasta = null;

  const suportaPasta = () => "showDirectoryPicker" in window;

  function lerLocal(chave) {
    try {
      return localStorage.getItem(chave);
    } catch {
      return null;
    }
  }

  function gravarLocal(chave, valor) {
    try {
      localStorage.setItem(chave, valor);
    } catch {
      // armazenamento do navegador indisponível (aba anônima, cota cheia)
    }
  }

  function banco() {
    return new Promise((resolve, reject) => {
      const pedido = indexedDB.open("sumo", 1);
      pedido.onupgradeneeded = () => pedido.result.createObjectStore("handles");
      pedido.onsuccess = () => resolve(pedido.result);
      pedido.onerror = () => reject(pedido.error);
    });
  }

  async function guardarPasta(handle) {
    try {
      const db = await banco();
      await new Promise((resolve, reject) => {
        const transacao = db.transaction("handles", "readwrite");
        transacao.objectStore("handles").put(handle, "pasta");
        transacao.oncomplete = resolve;
        transacao.onerror = () => reject(transacao.error);
      });
      db.close();
    } catch {
      // sem IndexedDB a pasta só não é lembrada na próxima visita
    }
  }

  async function pastaLembrada() {
    try {
      const db = await banco();
      return await new Promise((resolve) => {
        const pedido = db.transaction("handles").objectStore("handles").get("pasta");
        pedido.onsuccess = () => resolve(pedido.result || null);
        pedido.onerror = () => resolve(null);
      });
    } catch {
      return null;
    }
  }

  async function lerArquivo(diretorio, nome) {
    try {
      const handle = await diretorio.getFileHandle(nome);
      return await (await handle.getFile()).text();
    } catch (erro) {
      if (erro.name === "NotFoundError") return null;
      throw erro;
    }
  }

  async function escreverArquivo(diretorio, nome, texto) {
    const handle = await diretorio.getFileHandle(nome, { create: true });
    const gravavel = await handle.createWritable();
    await gravavel.write(texto);
    await gravavel.close();
  }

  // Gravações em fila: duas gravações rápidas nunca terminam fora de ordem.
  let fila = Promise.resolve();
  function enfileirar(nome, texto) {
    const diretorio = pasta;
    const gravacao = fila.then(() => escreverArquivo(diretorio, nome, texto));
    fila = gravacao.catch(() => {});
    return gravacao;
  }

  // Resultados ilegíveis são copiados para um arquivo à parte antes de qualquer gravação nova.
  function lerEstado(texto) {
    if (!texto) return { estado: null, erroEstado: null };
    try {
      return { estado: Torneio.validarEstado(JSON.parse(texto)), erroEstado: null };
    } catch (erro) {
      return { estado: null, erroEstado: erro.message, textoCorrompido: texto };
    }
  }

  // Lê a configuração e o estado da pasta; cria o YAML (com `cfgPadrao`) se ele não existir.
  async function carregarDaPasta(diretorio, cfgPadrao) {
    const texto = await lerArquivo(diretorio, Config.NOME_ARQUIVO);
    const criado = texto === null;
    if (criado) await escreverArquivo(diretorio, Config.NOME_ARQUIVO, Config.paraYaml(cfgPadrao));
    const leitura = lerEstado(await lerArquivo(diretorio, ARQUIVO_ESTADO));
    if (leitura.textoCorrompido) await escreverArquivo(diretorio, ARQUIVO_CORROMPIDO, leitura.textoCorrompido);
    pasta = diretorio;
    return { textoConfig: texto ?? Config.paraYaml(cfgPadrao), criado, ...leitura };
  }

  async function escolherPasta(cfgPadrao) {
    const handle = await window.showDirectoryPicker({ id: "sumo", mode: "readwrite" });
    const dados = await carregarDaPasta(handle, cfgPadrao);
    await guardarPasta(handle);
    return dados;
  }

  // Tenta reabrir a pasta da visita anterior. `pedirPermissao` só funciona dentro de um clique.
  async function reconectar(cfgPadrao, pedirPermissao = false) {
    const handle = await pastaLembrada();
    if (!handle) return null;
    let permissao = await handle.queryPermission({ mode: "readwrite" });
    if (permissao === "prompt" && pedirPermissao) permissao = await handle.requestPermission({ mode: "readwrite" });
    if (permissao !== "granted") return { pendente: handle.name };
    return carregarDaPasta(handle, cfgPadrao);
  }

  function carregarDoNavegador(cfgPadrao) {
    const texto = lerLocal(CHAVE_CONFIG);
    const textoConfig = texto ?? Config.paraYaml(cfgPadrao);
    if (texto === null) gravarLocal(CHAVE_CONFIG, textoConfig);
    const leitura = lerEstado(lerLocal(CHAVE_ESTADO));
    if (leitura.textoCorrompido) gravarLocal(`${CHAVE_ESTADO}.corrompido`, leitura.textoCorrompido);
    return { textoConfig, criado: texto === null, ...leitura };
  }

  async function salvarConfig(cfg) {
    const texto = Config.paraYaml(cfg);
    gravarLocal(CHAVE_CONFIG, texto);
    if (pasta) await enfileirar(Config.NOME_ARQUIVO, texto);
  }

  async function salvarEstado(estado) {
    const texto = JSON.stringify(estado, null, 2);
    gravarLocal(CHAVE_ESTADO, texto);
    if (pasta) await enfileirar(ARQUIVO_ESTADO, texto);
  }

  async function recarregarConfig() {
    if (pasta) return lerArquivo(pasta, Config.NOME_ARQUIVO);
    return lerLocal(CHAVE_CONFIG);
  }

  function baixar(nome, texto, tipo) {
    const url = URL.createObjectURL(new Blob([texto], { type: tipo }));
    const link = Object.assign(document.createElement("a"), { href: url, download: nome });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const baixarYaml = (cfg) => baixar(Config.NOME_ARQUIVO, Config.paraYaml(cfg), "text/yaml");

  const descricao = () => (pasta ? `Pasta: ${pasta.name}` : "Salvo no navegador");

  return {
    suportaPasta, escolherPasta, reconectar, carregarDoNavegador, salvarConfig, salvarEstado,
    recarregarConfig, baixarYaml, descricao, usandoPasta: () => Boolean(pasta),
  };
})();
