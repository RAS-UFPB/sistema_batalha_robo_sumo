from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from ..torneio import Partida
from . import tema


class Cronometro(tk.Frame):
    def __init__(self, pai: tk.Misc, minutos: float, fundo: str = tema.SUPERFICIE, fonte: str = "mono"):
        super().__init__(pai, bg=fundo)
        self.total = minutos * 60
        self.restante = self.total
        self._inicio: Optional[float] = None
        self._agendado: Optional[str] = None

        self.visor = tema.rotulo(self, fonte=fonte, fundo=fundo)
        self.visor.pack()
        botoes = tk.Frame(self, bg=fundo)
        botoes.pack(pady=(4, 0))
        self.botao = ttk.Button(botoes, text="▶ Iniciar", command=self.alternar)
        self.botao.pack(side="left", padx=4)
        ttk.Button(botoes, text="↺ Zerar", command=self.zerar).pack(side="left", padx=4)
        self._desenhar()
        self.bind("<Destroy>", lambda _e: self._cancelar())

    def alternar(self) -> None:
        if self._inicio is None:
            self._inicio = time.monotonic()
            self.botao.configure(text="⏸ Pausar")
            self._tique()
        else:
            self.restante -= time.monotonic() - self._inicio
            self._inicio = None
            self.botao.configure(text="▶ Continuar")
            self._cancelar()

    def zerar(self) -> None:
        self._cancelar()
        self._inicio = None
        self.restante = self.total
        self.botao.configure(text="▶ Iniciar")
        self._desenhar()

    def _segundos(self) -> float:
        if self._inicio is None:
            return self.restante
        return self.restante - (time.monotonic() - self._inicio)

    def _tique(self) -> None:
        self._desenhar()
        if self._segundos() <= 0:
            self.restante, self._inicio = 0, None
            self.botao.configure(text="▶ Iniciar")
            self.bell()
            return
        self._agendado = self.after(200, self._tique)

    def _desenhar(self) -> None:
        segundos = max(0, int(round(self._segundos())))
        cor = tema.PERIGO if segundos <= 10 else tema.ALERTA if segundos <= 30 else tema.TEXTO
        self.visor.configure(text=f"{segundos // 60:02d}:{segundos % 60:02d}", fg=cor)

    def _cancelar(self) -> None:
        if self._agendado:
            self.after_cancel(self._agendado)
            self._agendado = None


class DialogoResultado(tk.Toplevel):
    def __init__(self, pai: tk.Misc, partida: Partida, permitir_empate: bool, minutos_luta: float,
                 ao_salvar: Callable[[Optional[str], Optional[int], Optional[int]], None],
                 ao_limpar: Callable[[], None]):
        super().__init__(pai)
        self.title(partida.rotulo)
        self.configure(bg=tema.FUNDO)
        self.resizable(False, False)
        self.transient(pai.winfo_toplevel())
        self.partida = partida
        self.ao_salvar = ao_salvar

        corpo = tema.card(self, fill="both", expand=True, padx=12, pady=12)
        tema.rotulo(corpo, partida.rotulo.upper(), tema.TEXTO_SUAVE, "pequena").pack()

        placar = tk.Frame(corpo, bg=tema.SUPERFICIE)
        placar.pack(pady=12)
        self.yukos = {}
        for coluna, (lado, nome, cor) in enumerate((("a", partida.a, tema.DESTAQUE), ("b", partida.b, tema.AZUL))):
            bloco = tk.Frame(placar, bg=tema.SUPERFICIE)
            bloco.grid(row=0, column=coluna * 2, padx=18)
            tema.rotulo(bloco, nome, cor, "subtitulo", wraplength=220).pack()
            tema.rotulo(bloco, "yukos (opcional)", tema.TEXTO_SUAVE, "pequena").pack(pady=(10, 2))
            valor = getattr(partida, f"pontos_{lado}")
            variavel = tk.StringVar(value="" if valor is None else str(valor))
            ttk.Spinbox(bloco, from_=0, to=9, width=4, textvariable=variavel, justify="center").pack()
            self.yukos[lado] = variavel
        tema.rotulo(placar, "VS", tema.TEXTO_SUAVE, "titulo").grid(row=0, column=1)

        Cronometro(corpo, minutos_luta).pack(pady=8)

        botoes = tk.Frame(corpo, bg=tema.SUPERFICIE)
        botoes.pack(fill="x", pady=(12, 0))
        ttk.Button(botoes, text=f"🏆 {partida.a}", style="Primario.TButton",
                   command=lambda: self._salvar(partida.a)).pack(side="left", expand=True, fill="x", padx=4)
        if permitir_empate:
            ttk.Button(botoes, text="Empate", command=lambda: self._salvar(None)).pack(
                side="left", expand=True, fill="x", padx=4)
        ttk.Button(botoes, text=f"🏆 {partida.b}", style="Primario.TButton",
                   command=lambda: self._salvar(partida.b)).pack(side="left", expand=True, fill="x", padx=4)

        rodape = tk.Frame(corpo, bg=tema.SUPERFICIE)
        rodape.pack(fill="x", pady=(10, 0))
        if partida.realizada:
            ttk.Button(rodape, text="Limpar resultado", style="Perigo.TButton",
                       command=lambda: (self.destroy(), ao_limpar())).pack(side="left")
        ttk.Button(rodape, text="Cancelar", command=self.destroy).pack(side="right")
        self.bind("<Escape>", lambda _e: self.destroy())

        self.update_idletasks()
        x = pai.winfo_rootx() + (pai.winfo_width() - self.winfo_width()) // 2
        y = pai.winfo_rooty() + (pai.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.wait_visibility()
        self.grab_set()

    def _ler_yuko(self, lado: str) -> Optional[int]:
        texto = self.yukos[lado].get().strip()
        return min(int(texto), 99) if texto.isascii() and texto.isdigit() else None

    def _salvar(self, vencedor: Optional[str]) -> None:
        pa, pb = self._ler_yuko("a"), self._ler_yuko("b")
        self.destroy()
        self.ao_salvar(vencedor, pa, pb)


class Tabela(ttk.Frame):
    """Treeview com barra de rolagem e larguras de coluna declarativas."""

    def __init__(self, pai: tk.Misc, colunas: list[tuple[str, str, int, str]], altura: int = 10):
        super().__init__(pai, style="Card.TFrame")
        self.arvore = ttk.Treeview(self, columns=[c[0] for c in colunas], show="headings", height=altura)
        for chave, titulo, largura, alinhamento in colunas:
            self.arvore.heading(chave, text=titulo, anchor=alinhamento)
            self.arvore.column(chave, width=largura, minwidth=30, anchor=alinhamento, stretch=True)
        rolagem = ttk.Scrollbar(self, orient="vertical", command=self.arvore.yview)
        self.arvore.configure(yscrollcommand=rolagem.set)
        self.arvore.pack(side="left", fill="both", expand=True)
        rolagem.pack(side="right", fill="y")
        self.arvore.tag_configure("feito", foreground=tema.TEXTO_SUAVE)
        self.arvore.tag_configure("classificado", background="#1d3326")
        self.arvore.tag_configure("proxima", background="#3a2418")
        self.arvore.tag_configure("par", background=tema.SUPERFICIE)
        self.arvore.tag_configure("impar", background="#1a2234")

    def preencher(self, linhas: list[tuple[str, tuple, tuple[str, ...]]]) -> None:
        selecao = self.arvore.selection()
        self.arvore.delete(*self.arvore.get_children())
        for i, (iid, valores, tags) in enumerate(linhas):
            self.arvore.insert("", "end", iid=iid, values=valores, tags=tags or ("par" if i % 2 else "impar",))
        existentes = [s for s in selecao if self.arvore.exists(s)]
        if existentes:
            self.arvore.selection_set(existentes)

    def selecionado(self) -> Optional[str]:
        selecao = self.arvore.selection()
        return selecao[0] if selecao else None


class AreaRolavel(ttk.Frame):
    """Frame com rolagem vertical; coloque os filhos em `self.interno`."""

    def __init__(self, pai: tk.Misc, fundo: str = tema.FUNDO):
        super().__init__(pai)
        self.canvas = tk.Canvas(self, bg=fundo, highlightthickness=0)
        rolagem = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.interno = tk.Frame(self.canvas, bg=fundo)
        self._janela = self.canvas.create_window((0, 0), window=self.interno, anchor="nw")
        self.canvas.configure(yscrollcommand=rolagem.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        rolagem.pack(side="right", fill="y")
        self.interno.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._janela, width=e.width))
        self.canvas.bind("<Enter>", lambda _e: self._ligar_roda(True))
        self.canvas.bind("<Leave>", lambda _e: self._ligar_roda(False))

    def _ligar_roda(self, ligar: bool) -> None:
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            if ligar:
                self.canvas.bind_all(evento, self._rolar)
            else:
                self.canvas.unbind_all(evento)

    def _rolar(self, evento: tk.Event) -> None:
        if evento.num == 4 or evento.delta > 0:
            self.canvas.yview_scroll(-2, "units")
        else:
            self.canvas.yview_scroll(2, "units")
