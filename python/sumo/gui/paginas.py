from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Optional

from .. import config
from .. import torneio as tor
from . import tema
from .componentes import AreaRolavel, Cronometro, Tabela

if TYPE_CHECKING:
    from .app import App


class Pagina(ttk.Frame):
    def __init__(self, pai: tk.Misc, app: "App"):
        super().__init__(pai)
        self.app = app

    def atualizar(self) -> None:
        pass


def encurtar(texto: str, largura_px: int, fonte) -> str:
    medida = tkfont.Font(font=fonte)
    if medida.measure(texto) <= largura_px:
        return texto
    while texto and medida.measure(texto + "…") > largura_px:
        texto = texto[:-1]
    return texto + "…"


def descrever_resultado(p: tor.Partida) -> str:
    if p.bye:
        return "bye"
    if not p.realizada:
        return "—"
    placar = f"{p.pontos_a} × {p.pontos_b}" if p.pontos_a is not None and p.pontos_b is not None else ""
    if p.empate:
        return f"Empate {placar}".strip()
    seta = "◀" if p.vencedor == p.a else "▶"
    return f"{seta} {placar}".strip() if placar else seta


class PaginaConfiguracao(Pagina):
    CAMPOS = {
        ("competicao", "nome"): "Nome da competição",
        ("competicao", "local"): "Local",
        ("competicao", "data"): "Data",
        ("fase_grupos", "num_grupos"): "Número de grupos",
        ("fase_grupos", "pontos_vitoria"): "Pontos por vitória",
        ("fase_grupos", "pontos_empate"): "Pontos por empate",
        ("fase_grupos", "pontos_derrota"): "Pontos por derrota",
        ("mata_mata", "classificados_por_grupo"): "Classificados por grupo",
        ("tempo", "inicio"): "Horário de início (HH:MM)",
        ("tempo", "duracao_luta_min"): "Duração da luta (min)",
        ("tempo", "preparacao_min"): "Preparação/troca (min)",
        ("tempo", "num_arenas"): "Arenas em paralelo",
        ("tempo", "tempo_disponivel_min"): "Tempo disponível (min)",
    }
    MARCADORES = {
        ("fase_grupos", "ida_e_volta"): "Ida e volta (cada dupla se enfrenta 2 vezes)",
        ("fase_grupos", "permitir_empate"): "Permitir empate na fase de grupos",
        ("mata_mata", "ativo"): "Ter mata-mata depois dos grupos",
        ("mata_mata", "disputa_terceiro"): "Disputa de 3º lugar",
    }

    def __init__(self, pai, app):
        super().__init__(pai, app)
        self.vars: dict[tuple[str, str], tk.Variable] = {}
        self.renomeacoes: dict[str, str] = {}
        self._carregando = False
        self._resumo_agendado: Optional[str] = None
        self.sortear = tk.BooleanVar(value=False)

        rodape = ttk.Frame(self)
        rodape.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(rodape, text="💾 Salvar configuração", style="Primario.TButton",
                   command=self.salvar).pack(side="left")
        ttk.Button(rodape, text="↺ Recarregar do arquivo",
                   command=lambda: self.app.carregar_config(self.app.caminho_config)).pack(side="left", padx=8)
        ttk.Button(rodape, text="▶ Gerar competição", style="Primario.TButton",
                   command=self._gerar).pack(side="right")
        tk.Checkbutton(rodape, text="Sortear grupos", variable=self.sortear, bg=tema.FUNDO, fg=tema.TEXTO,
                       selectcolor=tema.SUPERFICIE_2, activebackground=tema.FUNDO,
                       activeforeground=tema.TEXTO).pack(side="right", padx=12)

        colunas = ttk.Frame(self)
        colunas.pack(fill="both", expand=True)
        colunas.columnconfigure(0, weight=1, uniform="c")
        colunas.columnconfigure(1, weight=1, uniform="c")
        colunas.rowconfigure(0, weight=1)

        esquerda = ttk.Frame(colunas)
        esquerda.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        rolavel = AreaRolavel(colunas)
        rolavel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        direita = rolavel.interno

        evento = tema.card(esquerda, "Evento", fill="x")
        for chave in (("competicao", "nome"), ("competicao", "local"), ("competicao", "data")):
            self._campo(evento, chave, largura=34)

        self._montar_equipes(esquerda)

        grupos = tema.card(direita, "Fase de grupos", fill="x")
        self._campo(grupos, ("fase_grupos", "num_grupos"), spin=(1, 26))
        for chave in ("pontos_vitoria", "pontos_empate", "pontos_derrota"):
            self._campo(grupos, ("fase_grupos", chave), spin=(0, 10))
        self._marcador(grupos, ("fase_grupos", "ida_e_volta"))
        self._marcador(grupos, ("fase_grupos", "permitir_empate"))

        mata = tema.card(direita, "Mata-mata", fill="x", pady=(12, 0))
        self._marcador(mata, ("mata_mata", "ativo"))
        self._campo(mata, ("mata_mata", "classificados_por_grupo"), spin=(1, 64))
        self._marcador(mata, ("mata_mata", "disputa_terceiro"))

        tempo = tema.card(direita, "Tempo", fill="x", pady=(12, 0))
        for chave in ("inicio", "duracao_luta_min", "preparacao_min", "num_arenas", "tempo_disponivel_min"):
            self._campo(tempo, ("tempo", chave), spin=(1, 20) if chave == "num_arenas" else None)

        self.resumo = tema.rotulo(tema.card(direita, "Resumo", fill="x", pady=(12, 0)), "",
                                  justify="left", anchor="w")
        self.resumo.pack(fill="x")

    def _linha(self, pai, texto):
        linha = tk.Frame(pai, bg=tema.SUPERFICIE)
        linha.pack(fill="x", pady=3)
        tema.rotulo(linha, texto, tema.TEXTO_SUAVE, width=26, anchor="w").pack(side="left")
        return linha

    def _campo(self, pai, chave, largura=12, spin: Optional[tuple[int, int]] = None):
        variavel = tk.StringVar()
        variavel.trace_add("write", lambda *_: self._agendar_resumo())
        linha = self._linha(pai, self.CAMPOS[chave])
        if spin:
            ttk.Spinbox(linha, from_=spin[0], to=spin[1], textvariable=variavel, width=largura).pack(side="left")
        else:
            ttk.Entry(linha, textvariable=variavel, width=largura).pack(side="left", fill="x", expand=True)
        self.vars[chave] = variavel

    def _marcador(self, pai, chave):
        variavel = tk.BooleanVar()
        variavel.trace_add("write", lambda *_: self._agendar_resumo())
        ttk.Checkbutton(pai, text=self.MARCADORES[chave], variable=variavel).pack(anchor="w", pady=3)
        self.vars[chave] = variavel

    def _montar_equipes(self, pai):
        bloco = tema.card(pai, "Equipes", fill="both", expand=True, pady=(12, 0))
        self.contador = tema.rotulo(bloco, "", tema.TEXTO_SUAVE, "pequena")
        self.contador.pack(anchor="w")

        entrada_linha = tk.Frame(bloco, bg=tema.SUPERFICIE)
        entrada_linha.pack(fill="x", pady=(6, 8))
        self.nova_equipe = tk.StringVar()
        entrada = ttk.Entry(entrada_linha, textvariable=self.nova_equipe)
        entrada.pack(side="left", fill="x", expand=True)
        entrada.bind("<Return>", lambda _e: self._adicionar())
        ttk.Button(entrada_linha, text="+ Adicionar", command=self._adicionar).pack(side="left", padx=(8, 0))

        corpo = tk.Frame(bloco, bg=tema.SUPERFICIE)
        corpo.pack(fill="both", expand=True)
        self.lista = tk.Listbox(corpo, bg=tema.SUPERFICIE_2, fg=tema.TEXTO, selectbackground=tema.DESTAQUE,
                                selectforeground="#fff", highlightthickness=0, borderwidth=0,
                                activestyle="none", font=tema.FONTES["normal"])
        self.lista.pack(side="left", fill="both", expand=True)
        self.lista.bind("<Double-Button-1>", lambda _e: self._renomear())
        self.lista.bind("<Delete>", lambda _e: self._remover())

        acoes = tk.Frame(bloco, bg=tema.SUPERFICIE)
        acoes.pack(fill="x", pady=(8, 0))
        botoes = (("↑ Subir", lambda: self._mover(-1)), ("↓ Descer", lambda: self._mover(1)),
                  ("Renomear", self._renomear), ("Remover", self._remover),
                  ("Colar lista", self._colar_lista), ("Limpar", self._limpar_equipes))
        for i, (texto, comando) in enumerate(botoes):
            acoes.columnconfigure(i % 3, weight=1, uniform="b")
            ttk.Button(acoes, text=texto, command=comando).grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)

    def _equipes(self) -> list[str]:
        return list(self.lista.get(0, "end"))

    def _adicionar(self):
        nome = self.nova_equipe.get().strip()
        if not nome:
            return
        if nome in self._equipes():
            messagebox.showwarning("Equipe repetida", f"Já existe uma equipe chamada \"{nome}\".")
            return
        self.lista.insert("end", nome)
        self.nova_equipe.set("")
        self._atualizar_resumo()

    def _selecionada(self) -> Optional[int]:
        selecao = self.lista.curselection()
        return selecao[0] if selecao else None

    def _remover(self):
        i = self._selecionada()
        if i is not None:
            self.lista.delete(i)
            self.lista.selection_set(min(i, self.lista.size() - 1))
            self._atualizar_resumo()

    def _mover(self, delta: int):
        i = self._selecionada()
        if i is None or not 0 <= i + delta < self.lista.size():
            return
        nome = self.lista.get(i)
        self.lista.delete(i)
        self.lista.insert(i + delta, nome)
        self.lista.selection_set(i + delta)

    def _renomear(self):
        i = self._selecionada()
        if i is None:
            return
        antigo = self.lista.get(i)
        novo = simpledialog.askstring("Renomear equipe", "Novo nome:", initialvalue=antigo, parent=self)
        novo = (novo or "").strip()
        if not novo or novo == antigo:
            return
        if novo in self._equipes():
            messagebox.showwarning("Equipe repetida", f"Já existe uma equipe chamada \"{novo}\".")
            return
        self.lista.delete(i)
        self.lista.insert(i, novo)
        original = next((k for k, v in self.renomeacoes.items() if v == antigo), antigo)
        self.renomeacoes[original] = novo
        self._atualizar_resumo()

    def _colar_lista(self):
        janela = tk.Toplevel(self)
        janela.title("Colar lista de equipes")
        janela.configure(bg=tema.FUNDO)
        janela.transient(self.winfo_toplevel())
        corpo = tema.card(janela, "Uma equipe por linha", fill="both", expand=True, padx=12, pady=12)
        texto = tk.Text(corpo, width=40, height=16, bg=tema.SUPERFICIE_2, fg=tema.TEXTO,
                        insertbackground=tema.TEXTO, borderwidth=0)
        texto.pack(fill="both", expand=True)
        texto.focus_set()

        def confirmar():
            existentes = self._equipes()
            for linha in texto.get("1.0", "end").splitlines():
                nome = linha.strip()
                if nome and nome not in existentes:
                    self.lista.insert("end", nome)
                    existentes.append(nome)
            janela.destroy()
            self._atualizar_resumo()

        ttk.Button(corpo, text="Adicionar", style="Primario.TButton", command=confirmar).pack(pady=(10, 0))
        janela.wait_visibility()
        janela.grab_set()

    def _limpar_equipes(self):
        if self.lista.size() and messagebox.askyesno("Limpar", "Remover todas as equipes da lista?"):
            self.lista.delete(0, "end")
            self._atualizar_resumo()

    def carregar_formulario(self):
        self._carregando = True
        cfg = self.app.cfg
        for (secao, chave), variavel in self.vars.items():
            valor = cfg[secao][chave]
            if isinstance(valor, float) and valor.is_integer():
                valor = int(valor)
            variavel.set(valor)
        self.lista.delete(0, "end")
        for nome in cfg["equipes"]:
            self.lista.insert("end", nome)
        self.renomeacoes = {}
        self._carregando = False
        self._atualizar_resumo()

    def ler_formulario(self) -> dict:
        dados: dict = {"equipes": self._equipes()}
        for (secao, chave), variavel in self.vars.items():
            dados.setdefault(secao, {})[chave] = variavel.get()
        return dados

    def _agendar_resumo(self):
        if self._carregando:
            return
        self.contador.configure(text=f"{self.lista.size()} equipe(s) · duplo clique para renomear")
        if self._resumo_agendado:
            self.after_cancel(self._resumo_agendado)
        self._resumo_agendado = self.after(250, self._atualizar_resumo)

    def _atualizar_resumo(self):
        self._resumo_agendado = None
        self.contador.configure(text=f"{self.lista.size()} equipe(s) · duplo clique para renomear")
        try:
            cfg = config.validar(self.ler_formulario())
        except (config.ErroConfig, tk.TclError) as exc:
            self.resumo.configure(text=f"⚠ {exc}", fg=tema.ALERTA)
            return
        problemas = config.problemas_para_gerar(cfg)
        if problemas:
            self.resumo.configure(text="⚠ " + "\n⚠ ".join(problemas), fg=tema.ALERTA)
            return
        previa = tor.gerar_torneio(cfg)
        horarios = tor.cronograma(previa, cfg)
        info = tor.resumo_tempo(horarios, cfg)
        jogos_grupo = len(previa.de_grupos())
        tamanhos = ", ".join(f"{tor.nome_grupo(i)}: {len(g)}" for i, g in enumerate(previa.grupos))
        linhas = [
            f"Grupos → {tamanhos}",
            f"{jogos_grupo} partidas de grupo + {len(horarios) - jogos_grupo} de mata-mata",
            f"Duração estimada: {tor.formatar_minutos(info['total_min'])} "
            f"(disponível: {tor.formatar_minutos(info['disponivel_min'])})",
        ]
        if info["termino"]:
            linhas.append(f"Término previsto: {info['termino']:%H:%M}")
        cor = tema.PERIGO if info["excede"] else tema.SUCESSO
        if info["excede"]:
            linhas.append("⚠ Não cabe no tempo disponível — aumente as arenas ou reduza as lutas.")
        self.resumo.configure(text="\n".join(linhas), fg=cor)

    def salvar(self, caminho: Optional[Path] = None):
        if self.app.aplicar_config(self.ler_formulario(), caminho, self.renomeacoes):
            self.renomeacoes = {}

    def _gerar(self):
        if self.app.aplicar_config(self.ler_formulario(), renomeacoes=self.renomeacoes):
            self.renomeacoes = {}
            self.app.gerar_competicao(self.sortear.get())


class PaginaPartidas(Pagina):
    def __init__(self, pai, app):
        super().__init__(pai, app)
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 10))
        self.filtro_fase = tk.StringVar(value="Todas as fases")
        self.filtro_status = tk.StringVar(value="Todas")
        self.combo_fase = ttk.Combobox(barra, textvariable=self.filtro_fase, state="readonly", width=18)
        self.combo_fase.pack(side="left")
        ttk.Combobox(barra, textvariable=self.filtro_status, state="readonly", width=12,
                     values=["Todas", "Pendentes", "Realizadas"]).pack(side="left", padx=8)
        for variavel in (self.filtro_fase, self.filtro_status):
            variavel.trace_add("write", lambda *_: self.atualizar())
        ttk.Button(barra, text="▶ Próxima partida", style="Primario.TButton",
                   command=self._proxima).pack(side="right")
        ttk.Button(barra, text="Registrar resultado", command=self._abrir_selecionada).pack(side="right", padx=8)

        self.tabela = Tabela(self, [
            ("n", "#", 50, "center"), ("rodada", "Rodada", 200, "w"), ("a", "Equipe A", 200, "e"),
            ("res", "Resultado", 120, "center"), ("b", "Equipe B", 200, "w"), ("status", "Situação", 110, "center"),
        ], altura=18)
        self.tabela.pack(fill="both", expand=True)
        self.tabela.arvore.bind("<Double-Button-1>", lambda _e: self._abrir_selecionada())
        self.tabela.arvore.bind("<Return>", lambda _e: self._abrir_selecionada())
        self.vazio = tema.rotulo(self, "Nenhuma competição gerada ainda.\n"
                                       "Vá em Configuração e clique em \"Gerar competição\".",
                                 tema.TEXTO_SUAVE, "subtitulo", fundo=tema.FUNDO)

    def _proxima_partida(self) -> Optional[tor.Partida]:
        for h in self.app.horarios():
            if not h.partida.prevista and h.partida.pronta and not h.partida.realizada:
                return h.partida
        return None

    def _proxima(self):
        p = self._proxima_partida()
        if p is None:
            self.app.notificar("Não há partidas pendentes com equipes definidas.", tema.ALERTA)
            return
        self.app.abrir_partida(p.id)

    def _abrir_selecionada(self):
        iid = self.tabela.selecionado()
        if iid:
            self.app.abrir_partida(int(iid))

    def atualizar(self):
        torneio = self.app.torneio
        if not torneio.gerado:
            self.tabela.pack_forget()
            self.vazio.pack(expand=True)
            return
        self.vazio.pack_forget()
        self.tabela.pack(fill="both", expand=True)

        fases = {"Todas as fases": lambda p: True}
        if len(torneio.grupos) == 1:
            fases["Fase de grupos"] = lambda p: p.fase == tor.GRUPOS
        else:
            for g in range(len(torneio.grupos)):
                fases[f"Grupo {tor.nome_grupo(g)}"] = lambda p, g=g: p.fase == tor.GRUPOS and p.grupo == g
        if torneio.mata_mata_gerado:
            fases["Mata-mata"] = lambda p: p.fase != tor.GRUPOS
        self.combo_fase.configure(values=list(fases))
        if self.filtro_fase.get() not in fases:
            self.filtro_fase.set("Todas as fases")
            return

        filtro = fases[self.filtro_fase.get()]
        status = self.filtro_status.get()
        proxima = self._proxima_partida()
        linhas = []
        for n, p in enumerate((p for p in torneio.partidas if not p.bye), start=1):
            if not filtro(p):
                continue
            if (status == "Pendentes" and p.realizada) or (status == "Realizadas" and not p.realizada):
                continue
            situacao = "✓ Realizada" if p.realizada else "Aguardando" if not p.pronta else "Pendente"
            tags = ("proxima",) if proxima and p.id == proxima.id else ("feito",) if p.realizada else ()
            linhas.append((str(p.id), (n, p.rotulo, p.a or "a definir", descrever_resultado(p),
                                       p.b or "a definir", situacao), tags))
        self.tabela.preencher(linhas)


class PaginaClassificacao(Pagina):
    COLUNAS = [("pos", "#", 40, "center"), ("equipe", "Equipe", 220, "w"), ("pts", "Pts", 60, "center"),
               ("j", "J", 45, "center"), ("v", "V", 45, "center"), ("e", "E", 45, "center"),
               ("d", "D", 45, "center"), ("yk", "Yukos", 80, "center"), ("saldo", "Saldo", 60, "center")]

    def __init__(self, pai, app):
        super().__init__(pai, app)
        tema.rotulo(self, "Critérios de desempate: pontos › vitórias › confronto direto › saldo de yukos › "
                          "yukos pró › ordem alfabética. Linhas verdes avançam ao mata-mata.",
                    tema.TEXTO_SUAVE, "pequena", fundo=tema.FUNDO).pack(anchor="w", pady=(0, 8))
        self.area = AreaRolavel(self)
        self.area.pack(fill="both", expand=True)
        self._assinatura = None
        self.tabelas: list[Tabela] = []

    def atualizar(self):
        torneio, cfg = self.app.torneio, self.app.cfg
        assinatura = len(torneio.grupos)
        if assinatura != self._assinatura:
            for filho in self.area.interno.winfo_children():
                filho.destroy()
            self.tabelas = []
            self._assinatura = assinatura
            colunas = 2 if assinatura > 1 else 1
            for c in range(colunas):
                self.area.interno.columnconfigure(c, weight=1, uniform="g")
            for g in range(assinatura):
                titulo = f"Grupo {tor.nome_grupo(g)}" if assinatura > 1 else "Classificação geral"
                bloco = tema.card(self.area.interno, titulo)
                bloco.grid(row=g // colunas, column=g % colunas, sticky="nsew", padx=6, pady=6)
                tabela = Tabela(bloco, self.COLUNAS, altura=len(torneio.grupos[g]))
                tabela.pack(fill="both", expand=True)
                self.tabelas.append(tabela)
            if not assinatura:
                tema.rotulo(self.area.interno, "Gere a competição para ver a classificação.",
                            tema.TEXTO_SUAVE, "subtitulo", fundo=tema.FUNDO).grid(pady=40)

        avancam = cfg["mata_mata"]["classificados_por_grupo"] if cfg["mata_mata"]["ativo"] else 0
        for g, tabela in enumerate(self.tabelas):
            linhas = []
            for i, l in enumerate(tor.classificacao(torneio, g, cfg)):
                tags = ("classificado",) if i < avancam else ()
                linhas.append((l.equipe, (i + 1, l.equipe, l.pontos, l.jogos, l.vitorias, l.empates, l.derrotas,
                                          f"{l.yukos_pro}:{l.yukos_contra}", f"{l.saldo_yukos:+d}"), tags))
            tabela.preencher(linhas)


class PaginaMataMata(Pagina):
    LARGURA, ALTURA, ESPACO_X, ESPACO_Y = 230, 62, 70, 26

    def __init__(self, pai, app):
        super().__init__(pai, app)
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 10))
        self.botao = ttk.Button(barra, text="◆ Gerar mata-mata", style="Primario.TButton",
                                command=lambda: self.app.gerar_mata_mata())
        self.botao.pack(side="left")
        self.info = tema.rotulo(barra, "", tema.TEXTO_SUAVE, fundo=tema.FUNDO)
        self.info.pack(side="left", padx=12)

        moldura = ttk.Frame(self, style="Card.TFrame")
        moldura.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(moldura, bg=tema.SUPERFICIE, highlightthickness=0)
        rolagem_x = ttk.Scrollbar(moldura, orient="horizontal", command=self.canvas.xview)
        rolagem_y = ttk.Scrollbar(moldura, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=rolagem_x.set, yscrollcommand=rolagem_y.set)
        rolagem_y.pack(side="right", fill="y")
        rolagem_x.pack(side="bottom", fill="x")
        self.canvas.pack(fill="both", expand=True)

    def atualizar(self):
        torneio, cfg = self.app.torneio, self.app.cfg
        self.canvas.delete("all")
        ativo = cfg["mata_mata"]["ativo"] and torneio.gerado
        self.botao.configure(state="normal" if ativo else "disabled",
                             text="↺ Refazer mata-mata" if torneio.mata_mata_gerado else "◆ Gerar mata-mata")
        if not cfg["mata_mata"]["ativo"]:
            self.info.configure(text="Mata-mata desativado na configuração.")
            return
        if not torneio.gerado:
            self.info.configure(text="Gere a competição primeiro.")
            return
        if not torneio.mata_mata_gerado:
            self._desenhar_previa()
            return
        self.info.configure(text="Clique em uma partida para registrar o resultado.")
        self._desenhar_chave(torneio)

    def _desenhar_previa(self):
        torneio = self.app.torneio
        pendentes = sum(not p.realizada for p in torneio.de_grupos())
        self.info.configure(text=f"Faltam {pendentes} partida(s) de grupo." if pendentes
                            else "Fase de grupos concluída — pronto para gerar!")
        y = 30
        self.canvas.create_text(30, y, text="Classificados (parcial)" if pendentes else "Classificados",
                                anchor="w", fill=tema.TEXTO, font=tema.FONTES["subtitulo"])
        for semente in tor.classificados(torneio, self.app.cfg):
            y += 34
            self.canvas.create_text(30, y, text=f"{semente.numero}ª", anchor="w", fill=tema.DESTAQUE,
                                    font=tema.FONTES["negrito"])
            self.canvas.create_text(70, y, text=encurtar(semente.equipe, 240, tema.FONTES["negrito"]), anchor="w",
                                    fill=tema.TEXTO, font=tema.FONTES["negrito"])
            self.canvas.create_text(330, y, text=semente.descricao, anchor="w", fill=tema.TEXTO_SUAVE)
        self.canvas.configure(scrollregion=(0, 0, 600, y + 40))

    def _desenhar_chave(self, torneio: tor.Torneio):
        mata = [p for p in torneio.do_mata_mata() if p.fase == tor.MATA]
        rodadas: dict[int, list[tor.Partida]] = {}
        for p in mata:
            rodadas.setdefault(p.rodada, []).append(p)
        primeira = len(rodadas[1])
        altura_total = primeira * (self.ALTURA + self.ESPACO_Y)
        centros: dict[int, tuple[float, float]] = {}

        for r, partidas in sorted(rodadas.items()):
            x = 30 + (r - 1) * (self.LARGURA + self.ESPACO_X)
            self.canvas.create_text(x, 20, text=tor.nome_fase(len(partidas)), anchor="w",
                                    fill=tema.TEXTO_SUAVE, font=tema.FONTES["negrito"])
            fatia = altura_total / len(partidas)
            for i, p in enumerate(partidas):
                y = 50 + fatia * i + (fatia - self.ALTURA) / 2
                centros[p.id] = (x, y + self.ALTURA / 2)
                for origem in (p.origem_a, p.origem_b):
                    if origem and origem.partida in centros:
                        ox, oy = centros[origem.partida]
                        meio = ox + self.LARGURA + self.ESPACO_X / 2
                        destino_y = y + (self.ALTURA / 4 if origem is p.origem_a else self.ALTURA * 3 / 4)
                        self.canvas.create_line(ox + self.LARGURA, oy, meio, oy, meio, destino_y, x, destino_y,
                                                fill=tema.BORDA, width=2)
                self._caixa(p, x, y)

        terceiro = next((p for p in torneio.do_mata_mata() if p.fase == tor.TERCEIRO), None)
        final = mata[-1]
        if terceiro:
            fx, fy = centros[final.id]
            self.canvas.create_text(fx, fy + self.ALTURA + 30, text="Disputa de 3º lugar", anchor="w",
                                    fill=tema.TEXTO_SUAVE, font=tema.FONTES["negrito"])
            self._caixa(terceiro, fx, fy + self.ALTURA + 45)

        podio = tor.podio(torneio, self.app.cfg)
        if podio:
            fx, fy = centros[final.id]
            x = fx + self.LARGURA + 40
            self.canvas.create_text(x, fy - 40, text="🏆", anchor="w", font=tema.FONTES["grande"], fill=tema.OURO)
            cores = [tema.OURO, tema.PRATA, tema.BRONZE]
            for i, (lugar, equipes) in enumerate(podio):
                self.canvas.create_text(x, fy + i * 28, text=f"{lugar}  {' / '.join(equipes)}", anchor="w",
                                        fill=cores[i], font=tema.FONTES["subtitulo"])
        largura = 30 + len(rodadas) * (self.LARGURA + self.ESPACO_X) + 260
        self.canvas.configure(scrollregion=(0, 0, largura, altura_total + 200))

    def _caixa(self, p: tor.Partida, x: float, y: float):
        tag = f"p{p.id}"
        clicavel = p.pronta
        borda = tema.DESTAQUE if clicavel and not p.realizada else tema.BORDA
        self.canvas.create_rectangle(x, y, x + self.LARGURA, y + self.ALTURA, fill=tema.SUPERFICIE_2,
                                     outline=borda, width=2, tags=tag)
        metade = self.ALTURA / 2
        self.canvas.create_line(x, y + metade, x + self.LARGURA, y + metade, fill=tema.BORDA, tags=tag)
        for i, (equipe, pontos) in enumerate(((p.a, p.pontos_a), (p.b, p.pontos_b))):
            cy = y + metade * i + metade / 2
            venceu = p.vencedor is not None and equipe == p.vencedor
            perdeu = p.realizada and not venceu
            cor = tema.OURO if venceu else tema.TEXTO_SUAVE if perdeu or not equipe else tema.TEXTO
            fonte = tema.FONTES["negrito"] if venceu else tema.FONTES["normal"]
            texto = encurtar(equipe, self.LARGURA - 50, fonte) if equipe else ("— bye —" if p.bye else "a definir")
            self.canvas.create_text(x + 10, cy, text=texto, anchor="w", fill=cor, font=fonte, tags=tag)
            if pontos is not None:
                self.canvas.create_text(x + self.LARGURA - 10, cy, text=str(pontos), anchor="e", fill=cor,
                                        font=tema.FONTES["negrito"], tags=tag)
        if clicavel:
            self.canvas.tag_bind(tag, "<Button-1>", lambda _e, pid=p.id: self.app.abrir_partida(pid))
            self.canvas.tag_bind(tag, "<Enter>", lambda _e: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind(tag, "<Leave>", lambda _e: self.canvas.configure(cursor=""))


class PaginaCronograma(Pagina):
    def __init__(self, pai, app):
        super().__init__(pai, app)
        self.cartoes = ttk.Frame(self)
        self.cartoes.pack(fill="x", pady=(0, 12))
        self.valores = {}
        for i, (chave, titulo) in enumerate((("partidas", "Partidas"), ("duracao", "Duração estimada"),
                                             ("termino", "Término previsto"), ("folga", "Folga"))):
            self.cartoes.columnconfigure(i, weight=1, uniform="k")
            cartao = tema.card(self.cartoes)
            cartao.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            ttk.Label(cartao, text=titulo, style="Suave.TLabel").pack(anchor="w")
            self.valores[chave] = tema.rotulo(cartao, "—", fonte="grande")
            self.valores[chave].pack(anchor="w")

        self.tabela = Tabela(self, [
            ("hora", "Horário", 90, "center"), ("arena", "Arena", 70, "center"), ("rodada", "Partida", 220, "w"),
            ("a", "Equipe A", 190, "e"), ("x", "", 30, "center"), ("b", "Equipe B", 190, "w"),
            ("status", "Situação", 110, "center"),
        ], altura=16)
        self.tabela.pack(fill="both", expand=True)
        self.tabela.arvore.bind("<Double-Button-1>", self._abrir)

    def _abrir(self, _evento):
        iid = self.tabela.selecionado()
        if iid and int(iid) > 0 and self.app.torneio.gerado:
            self.app.abrir_partida(int(iid))

    def atualizar(self):
        torneio, cfg = self.app.torneio, self.app.cfg
        base = torneio if torneio.gerado else self._previa()
        horarios = tor.cronograma(base, cfg) if base else []
        info = tor.resumo_tempo(horarios, cfg)
        folga = info["disponivel_min"] - info["total_min"]
        self.valores["partidas"].configure(text=str(info["partidas"]))
        self.valores["duracao"].configure(text=tor.formatar_minutos(info["total_min"]))
        self.valores["termino"].configure(text=f"{info['termino']:%H:%M}" if info["termino"] else "—")
        self.valores["folga"].configure(text=("−" if folga < 0 else "") + tor.formatar_minutos(abs(folga)),
                                        fg=tema.PERIGO if folga < 0 else tema.SUCESSO)
        linhas = []
        for h in horarios:
            p = h.partida
            situacao = "✓" if p.realizada else "prevista" if p.prevista else "pendente"
            linhas.append((str(p.id), (f"{h.inicio:%H:%M}", h.arena, p.rotulo, p.a or "a definir", "×",
                                       p.b or "a definir", situacao), ("feito",) if p.realizada else ()))
        self.tabela.preencher(linhas)

    def _previa(self) -> Optional[tor.Torneio]:
        if config.problemas_para_gerar(self.app.cfg):
            return None
        return tor.gerar_torneio(self.app.cfg)


class PaginaAoVivo(Pagina):
    def __init__(self, pai, app):
        super().__init__(pai, app)
        self.colunas = ttk.Frame(self)
        self.colunas.pack(fill="both", expand=True)
        self.colunas.columnconfigure(0, weight=3)
        self.colunas.columnconfigure(1, weight=2)
        self.colunas.rowconfigure(0, weight=1)

        self.esquerda = AreaRolavel(self.colunas)
        self.esquerda.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.direita = ttk.Frame(self.colunas)
        self.direita.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.cronometro_card = tema.card(self.direita, "Cronômetro da luta", fill="x")
        self.cronometro: Optional[Cronometro] = None
        self._minutos_cronometro = None

        self.seguinte = tema.card(self.direita, "A seguir", fill="both", expand=True, pady=(12, 0))
        self.lista_seguinte = tk.Frame(self.seguinte, bg=tema.SUPERFICIE)
        self.lista_seguinte.pack(fill="both", expand=True)

    def _em_quadra(self) -> tuple[list[tor.Partida], list[tor.Partida]]:
        prontas = [h.partida for h in self.app.horarios()
                   if not h.partida.prevista and h.partida.pronta and not h.partida.realizada]
        arenas, ocupadas = [], set()
        for p in prontas:
            if len(arenas) == self.app.cfg["tempo"]["num_arenas"]:
                break
            if not {p.a, p.b} & ocupadas:
                arenas.append(p)
                ocupadas |= {p.a, p.b}
        restantes = [p for p in prontas if p not in arenas]
        return arenas, restantes

    def atualizar(self):
        minutos = self.app.cfg["tempo"]["duracao_luta_min"]
        if minutos != self._minutos_cronometro:
            if self.cronometro:
                self.cronometro.destroy()
            self.cronometro = Cronometro(self.cronometro_card, minutos, fonte="enorme")
            self.cronometro.pack()
            self._minutos_cronometro = minutos

        for filho in self.esquerda.interno.winfo_children():
            filho.destroy()
        for filho in self.lista_seguinte.winfo_children():
            filho.destroy()

        torneio = self.app.torneio
        podio = tor.podio(torneio, self.app.cfg)
        if podio:
            self._desenhar_podio(podio)
        if not torneio.gerado:
            tema.rotulo(self.esquerda.interno, "Nenhuma competição em andamento.", tema.TEXTO_SUAVE,
                        "subtitulo", fundo=tema.FUNDO).pack(pady=40)
            return

        arenas, restantes = self._em_quadra()
        for numero, p in enumerate(arenas, start=1):
            self._cartao_arena(numero, p)
        if not arenas and not podio:
            tema.rotulo(self.esquerda.interno, "Aguardando a próxima fase.\nGere o mata-mata quando os grupos "
                                               "terminarem.", tema.TEXTO_SUAVE, "subtitulo",
                        fundo=tema.FUNDO).pack(pady=40)

        for p in restantes[:10]:
            linha = tk.Frame(self.lista_seguinte, bg=tema.SUPERFICIE)
            linha.pack(fill="x", pady=4)
            tema.rotulo(linha, p.rotulo, tema.TEXTO_SUAVE, "pequena").pack(anchor="w")
            tema.rotulo(linha, f"{p.a}  ×  {p.b}", fonte="negrito").pack(anchor="w")
        if not restantes:
            tema.rotulo(self.lista_seguinte, "Nada na fila.", tema.TEXTO_SUAVE).pack(anchor="w")

    def _cartao_arena(self, numero: int, p: tor.Partida):
        cartao = tema.card(self.esquerda.interno, fill="x", pady=(0, 12))
        topo = tk.Frame(cartao, bg=tema.SUPERFICIE)
        topo.pack(fill="x")
        tema.rotulo(topo, f"ARENA {numero}", tema.DESTAQUE, "negrito").pack(side="left")
        tema.rotulo(topo, p.rotulo, tema.TEXTO_SUAVE, "pequena").pack(side="right")
        confronto = tk.Frame(cartao, bg=tema.SUPERFICIE)
        confronto.pack(fill="x", pady=14)
        for coluna in (0, 2):
            confronto.columnconfigure(coluna, weight=1, uniform="lado")
        tema.rotulo(confronto, p.a, tema.DESTAQUE, "grande", wraplength=320).grid(row=0, column=0)
        tema.rotulo(confronto, "VS", tema.TEXTO_SUAVE, "subtitulo").grid(row=0, column=1, padx=16)
        tema.rotulo(confronto, p.b, tema.AZUL, "grande", wraplength=320).grid(row=0, column=2)
        ttk.Button(cartao, text="Registrar resultado", style="Primario.TButton",
                   command=lambda: self.app.abrir_partida(p.id)).pack()

    def _desenhar_podio(self, podio):
        cartao = tema.card(self.esquerda.interno, fill="x", pady=(0, 12))
        tema.rotulo(cartao, "🏆  PÓDIO", tema.OURO, "titulo").pack(anchor="w")
        cores = [tema.OURO, tema.PRATA, tema.BRONZE]
        for i, (lugar, equipes) in enumerate(podio):
            tema.rotulo(cartao, f"{lugar}  {' / '.join(equipes)}", cores[i], "grande" if i == 0 else "subtitulo"
                        ).pack(anchor="w", pady=4)
