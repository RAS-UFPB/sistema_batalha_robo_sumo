from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from .. import config, estado
from .. import torneio as tor
from . import tema
from .componentes import DialogoResultado
from .paginas import (PaginaAoVivo, PaginaClassificacao, PaginaConfiguracao, PaginaCronograma,
                      PaginaMataMata, PaginaPartidas)

PAGINAS = [
    ("config", "⚙  Configuração", PaginaConfiguracao),
    ("partidas", "⚔  Partidas", PaginaPartidas),
    ("classificacao", "≡  Classificação", PaginaClassificacao),
    ("mata", "◆  Mata-mata", PaginaMataMata),
    ("cronograma", "◷  Cronograma", PaginaCronograma),
    ("aovivo", "●  Ao vivo", PaginaAoVivo),
]


class App:
    def __init__(self, root: tk.Tk, caminho_config: Path):
        self.root = root
        tema.aplicar(root)
        root.geometry("1280x800")
        root.minsize(1024, 640)

        self.caminho_config = caminho_config
        self.cfg: dict = config.validar({})
        self.torneio = tor.Torneio()
        self._toast: Optional[str] = None
        self._horarios: Optional[list[tor.Horario]] = None
        self.config_com_erro = False

        self._montar_layout()
        self._montar_menu()
        self.carregar_config(caminho_config)
        self.mostrar("partidas" if self.torneio.gerado else "config")

    def _montar_layout(self) -> None:
        lateral = tk.Frame(self.root, bg=tema.SUPERFICIE, width=230)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        tema.rotulo(lateral, "SUMÔ", tema.DESTAQUE, "grande").pack(anchor="w", padx=22, pady=(24, 0))
        tema.rotulo(lateral, "gerenciador de competição", tema.TEXTO_SUAVE, "pequena").pack(anchor="w", padx=22)

        self.botoes_nav: dict[str, tk.Label] = {}
        nav = tk.Frame(lateral, bg=tema.SUPERFICIE)
        nav.pack(fill="x", pady=24)
        for chave, texto, _ in PAGINAS:
            botao = tk.Label(nav, text=texto, anchor="w", padx=22, pady=11, cursor="hand2",
                             bg=tema.SUPERFICIE, fg=tema.TEXTO_SUAVE, font=tema.FONTES["negrito"])
            botao.pack(fill="x")
            botao.bind("<Button-1>", lambda _e, c=chave: self.mostrar(c))
            self.botoes_nav[chave] = botao

        self.rotulo_arquivo = tema.rotulo(lateral, "", tema.TEXTO_SUAVE, "pequena", wraplength=200, justify="left")
        self.rotulo_arquivo.pack(side="bottom", anchor="w", padx=22, pady=16)

        principal = ttk.Frame(self.root, padding=(24, 18))
        principal.pack(side="left", fill="both", expand=True)

        cabecalho = ttk.Frame(principal)
        cabecalho.pack(fill="x")
        self.titulo = tema.rotulo(cabecalho, "", fonte="titulo", fundo=tema.FUNDO)
        self.titulo.pack(side="left")
        self.progresso = tema.rotulo(cabecalho, "", tema.TEXTO_SUAVE, fundo=tema.FUNDO)
        self.progresso.pack(side="right")
        self.subtitulo = tema.rotulo(principal, "", tema.TEXTO_SUAVE, fundo=tema.FUNDO)
        self.subtitulo.pack(anchor="w")

        self.aviso = tema.rotulo(principal, "", tema.FUNDO, "negrito", fundo=tema.ALERTA, padx=12, pady=6,
                                 anchor="w", cursor="hand2")
        self.aviso.bind("<Button-1>", lambda _e: self.mostrar("config"))

        self.barra = tema.rotulo(principal, "", tema.TEXTO_SUAVE, "pequena", fundo=tema.FUNDO, anchor="w")
        self.barra.pack(side="bottom", fill="x", pady=(8, 0))
        self.area = ttk.Frame(principal)
        self.area.pack(fill="both", expand=True, pady=(14, 0))
        self.paginas = {chave: classe(self.area, self) for chave, _, classe in PAGINAS}
        self.pagina_atual = ""


    def _montar_menu(self) -> None:
        barra = tk.Menu(self.root)
        arquivo = tk.Menu(barra, tearoff=0)
        arquivo.add_command(label="Abrir configuração...", command=self._abrir_config)
        arquivo.add_command(label="Salvar configuração", accelerator="Ctrl+S",
                            command=lambda: self.paginas["config"].salvar())
        arquivo.add_command(label="Salvar configuração como...", command=self._salvar_config_como)
        arquivo.add_separator()
        arquivo.add_command(label="Reiniciar competição", command=self.reiniciar)
        arquivo.add_separator()
        arquivo.add_command(label="Sair", command=self.root.quit)
        barra.add_cascade(label="Arquivo", menu=arquivo)
        exibir = tk.Menu(barra, tearoff=0)
        exibir.add_command(label="Tela cheia", accelerator="F11", command=self.alternar_tela_cheia)
        barra.add_cascade(label="Exibir", menu=exibir)
        self.root.configure(menu=barra)
        self.root.bind("<Control-s>", lambda _e: self.paginas["config"].salvar())
        self.root.bind("<F11>", lambda _e: self.alternar_tela_cheia())

    def mostrar(self, chave: str) -> None:
        if self.pagina_atual:
            self.paginas[self.pagina_atual].pack_forget()
        self.pagina_atual = chave
        self.paginas[chave].pack(fill="both", expand=True)
        self.paginas[chave].atualizar()
        for c, botao in self.botoes_nav.items():
            ativo = c == chave
            botao.configure(bg=tema.SUPERFICIE_2 if ativo else tema.SUPERFICIE,
                            fg=tema.TEXTO if ativo else tema.TEXTO_SUAVE)

    def alternar_tela_cheia(self) -> None:
        self.root.attributes("-fullscreen", not self.root.attributes("-fullscreen"))

    def notificar(self, mensagem: str, cor: str = tema.SUCESSO) -> None:
        self.barra.configure(text="●  " + mensagem, fg=cor)
        if self._toast:
            self.root.after_cancel(self._toast)
        self._toast = self.root.after(6000, lambda: self.barra.configure(text=""))

    def carregar_config(self, caminho: Path) -> None:
        self.caminho_config = caminho
        self.config_com_erro = False
        try:
            self.cfg, criado = config.carregar_ou_criar(caminho)
            if criado:
                self.notificar(f"Arquivo {caminho.name} não existia e foi criado com valores padrão.")
        except (config.ErroConfig, OSError) as exc:
            self.cfg = config.validar({})
            self.config_com_erro = True
            messagebox.showerror("Configuração inválida",
                                 f"Não foi possível ler {caminho}:\n\n{exc}\n\n"
                                 "Usando valores padrão. Corrija o arquivo ou salve por cima pela aba Configuração.")
        caminho_resultados = estado.caminho_estado(caminho)
        try:
            self.torneio = estado.carregar(caminho_resultados) or tor.Torneio()
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            self.torneio = tor.Torneio()
            copia = estado.guardar_copia_corrompida(caminho_resultados)
            messagebox.showwarning("Resultados ilegíveis",
                                   f"Os resultados salvos não puderam ser lidos:\n{exc}\n\n"
                                   f"Uma cópia foi guardada em {copia.name if copia else '—'}.")
        self.rotulo_arquivo.configure(text=f"Configuração:\n{caminho}")
        self.paginas["config"].carregar_formulario()
        self.atualizar_tudo()

    def salvar_estado(self) -> None:
        try:
            estado.salvar(estado.caminho_estado(self.caminho_config), self.torneio)
        except OSError as exc:
            self.notificar(f"Falha ao salvar resultados: {exc}", tema.PERIGO)

    def aplicar_config(self, novo: dict, caminho: Optional[Path] = None,
                       renomeacoes: Optional[dict[str, str]] = None) -> bool:
        try:
            cfg = config.validar(novo)
        except config.ErroConfig as exc:
            messagebox.showerror("Configuração inválida", str(exc))
            return False
        destino = caminho or self.caminho_config
        if self.config_com_erro and destino == self.caminho_config and not messagebox.askyesno(
                "Substituir arquivo", f"{destino.name} tem erro de leitura. Substituí-lo pela configuração da tela?"):
            return False
        try:
            config.salvar(destino, cfg)
        except OSError as exc:
            messagebox.showerror("Erro ao salvar", str(exc))
            return False
        self.caminho_config = destino
        self.rotulo_arquivo.configure(text=f"Configuração:\n{destino}")
        self.config_com_erro = False
        aviso = ""
        if renomeacoes and self.torneio.gerado:
            if self.torneio.renomeacao_valida(renomeacoes, cfg["equipes"]):
                self.torneio.renomear_equipes(renomeacoes)
            else:
                aviso = " · renomeação misturada com remoção: gere a tabela de novo"
        self.salvar_estado()
        self.cfg = cfg
        self.notificar(f"Configuração salva em {destino.name}{aviso}", tema.ALERTA if aviso else tema.SUCESSO)
        self.atualizar_tudo()
        return True

    def _abrir_config(self) -> None:
        caminho = filedialog.askopenfilename(filetypes=[("YAML", "*.yaml *.yml"), ("Todos", "*.*")])
        if caminho:
            self.carregar_config(Path(caminho))

    def _salvar_config_como(self) -> None:
        caminho = filedialog.asksaveasfilename(defaultextension=".yaml", initialfile=self.caminho_config.name,
                                               filetypes=[("YAML", "*.yaml *.yml")])
        if caminho:
            self.paginas["config"].salvar(Path(caminho))

    def config_divergente(self) -> bool:
        if not self.torneio.gerado:
            return False
        grupos = self.cfg["fase_grupos"]
        esperado = sum(len(g) * (len(g) - 1) // 2 for g in self.torneio.grupos)
        if grupos["ida_e_volta"]:
            esperado *= 2
        return (sorted(self.torneio.equipes) != sorted(self.cfg["equipes"])
                or len(self.torneio.grupos) != grupos["num_grupos"]
                or len(self.torneio.de_grupos()) != esperado)

    def gerar_competicao(self, sortear: bool) -> None:
        problemas = config.problemas_para_gerar(self.cfg)
        if problemas:
            messagebox.showerror("Não dá para gerar ainda", "\n".join(problemas))
            return
        if self.torneio.gerado and not messagebox.askyesno(
                "Gerar nova competição", "Isso apaga todos os resultados já registrados. Continuar?"):
            return
        self.torneio = tor.gerar_torneio(self.cfg, sortear)
        self.salvar_estado()
        self.atualizar_tudo()
        self.notificar(f"{len(self.torneio.partidas)} partidas geradas.")
        self.mostrar("partidas")

    def gerar_mata_mata(self) -> None:
        if not self.torneio.grupos_concluidos() and not messagebox.askyesno(
                "Fase de grupos incompleta",
                "Ainda há partidas de grupo sem resultado. Gerar o mata-mata com a classificação atual?"):
            return
        if self.torneio.mata_mata_gerado and not messagebox.askyesno(
                "Refazer mata-mata", "O mata-mata atual e seus resultados serão descartados. Continuar?"):
            return
        try:
            tor.gerar_mata_mata(self.torneio, self.cfg)
        except ValueError as exc:
            messagebox.showerror("Mata-mata", str(exc))
            return
        self.salvar_estado()
        self.atualizar_tudo()
        self.notificar("Chaveamento gerado.")

    def abrir_partida(self, pid: int) -> None:
        partida = self.torneio.partida(pid)
        if not partida.pronta:
            self.notificar("Essa partida ainda não tem as duas equipes definidas.", tema.ALERTA)
            return
        empate = partida.fase == tor.GRUPOS and self.cfg["fase_grupos"]["permitir_empate"]
        DialogoResultado(self.root, partida, empate, self.cfg["tempo"]["duracao_luta_min"],
                         ao_salvar=lambda v, pa, pb: self._registrar(partida, v, pa, pb),
                         ao_limpar=lambda: self._registrar(partida, None, None, None, limpar=True))

    def _registrar(self, partida: tor.Partida, vencedor, pa, pb, limpar: bool = False) -> None:
        if partida.fase == tor.GRUPOS and self.torneio.mata_mata_gerado:
            if not messagebox.askyesno("Mata-mata já gerado",
                                       "Alterar a fase de grupos descarta o mata-mata atual. Continuar?"):
                return
            self.torneio.descartar_mata_mata()
        muda_vencedor = limpar or vencedor != partida.vencedor
        if (partida.fase != tor.GRUPOS and muda_vencedor and self.torneio.tem_sequencia_realizada(partida)
                and not messagebox.askyesno("Fases seguintes", "As fases seguintes já têm resultado e serão "
                                                               "apagadas. Continuar?")):
            return
        podio_antes = tor.podio(self.torneio, self.cfg)
        if limpar:
            partida.limpar()
        else:
            partida.registrar(vencedor, pa, pb)
        tor.atualizar_mata_mata(self.torneio)
        self.salvar_estado()
        self.atualizar_tudo()
        resultado = "Resultado removido" if limpar else f"Vitória de {vencedor}" if vencedor else "Empate registrado"
        self.notificar(f"{partida.rotulo}: {resultado}")
        podio = tor.podio(self.torneio, self.cfg)
        if podio and not podio_antes:
            messagebox.showinfo("Temos um campeão!", f"🏆 {podio[0][1][0]}")
            self.mostrar("aovivo")

    def reiniciar(self) -> None:
        if not messagebox.askyesno("Reiniciar", "Apagar a tabela e todos os resultados? A configuração é mantida."):
            return
        self.torneio = tor.Torneio()
        self.salvar_estado()
        self.atualizar_tudo()
        self.mostrar("config")

    def horarios(self) -> list[tor.Horario]:
        if self._horarios is None:
            self._horarios = tor.cronograma(self.torneio, self.cfg)
        return self._horarios

    def atualizar_tudo(self) -> None:
        self._horarios = None
        competicao = self.cfg["competicao"]
        self.titulo.configure(text=competicao["nome"] or "Competição de Robô Sumô")
        self.root.title(f"Sumô · {competicao['nome']}")
        detalhes = [d for d in (competicao.get("local"), competicao.get("data")) if d]
        detalhes.append(f"{len(self.cfg['equipes'])} equipes")
        self.subtitulo.configure(text="  ·  ".join(str(d) for d in detalhes))

        jogos = [p for p in self.torneio.partidas if not p.bye]
        feitos = sum(p.realizada for p in jogos)
        self.progresso.configure(text=f"{feitos}/{len(jogos)} partidas realizadas" if jogos else "")

        if self.config_divergente():
            self.aviso.configure(text="⚠  A configuração mudou desde que a tabela foi gerada. "
                                      "Clique aqui e use \"Gerar competição\" para aplicar.")
            self.aviso.pack(fill="x", pady=(10, 0), before=self.area)
        else:
            self.aviso.pack_forget()
        if self.pagina_atual:
            self.paginas[self.pagina_atual].atualizar()


def iniciar(caminho_config: Path) -> None:
    root = tk.Tk()
    App(root, caminho_config)
    root.mainloop()
