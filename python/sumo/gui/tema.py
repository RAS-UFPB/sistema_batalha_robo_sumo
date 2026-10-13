import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FUNDO = "#0f1420"
SUPERFICIE = "#171e2e"
SUPERFICIE_2 = "#1f2840"
BORDA = "#2a3550"
TEXTO = "#e6ebf5"
TEXTO_SUAVE = "#8a96b0"
DESTAQUE = "#ff5a36"
DESTAQUE_ESCURO = "#d9431f"
AZUL = "#3fb6ff"
SUCESSO = "#34c97a"
ALERTA = "#ffb020"
PERIGO = "#ff4d6d"
OURO = "#f5c542"
PRATA = "#c0c8d8"
BRONZE = "#d08a4a"

FONTES = {}


def _familia(root: tk.Misc) -> str:
    disponiveis = set(tkfont.families(root))
    for nome in ("Inter", "Segoe UI", "SF Pro Text", "Ubuntu", "Cantarell", "Noto Sans", "DejaVu Sans"):
        if nome in disponiveis:
            return nome
    return "Helvetica"


def aplicar(root: tk.Tk) -> None:
    familia = _familia(root)
    FONTES.update(
        normal=(familia, 11),
        pequena=(familia, 9),
        negrito=(familia, 11, "bold"),
        titulo=(familia, 18, "bold"),
        subtitulo=(familia, 13, "bold"),
        grande=(familia, 28, "bold"),
        enorme=(familia, 44, "bold"),
        mono=("DejaVu Sans Mono", 40, "bold"),
    )
    root.configure(bg=FUNDO)
    root.option_add("*Font", FONTES["normal"])
    root.option_add("*TCombobox*Listbox.background", SUPERFICIE_2)
    root.option_add("*TCombobox*Listbox.foreground", TEXTO)
    root.option_add("*TCombobox*Listbox.selectBackground", DESTAQUE)

    estilo = ttk.Style(root)
    estilo.theme_use("clam")
    estilo.configure(".", background=FUNDO, foreground=TEXTO, fieldbackground=SUPERFICIE_2,
                     bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA, troughcolor=SUPERFICIE,
                     font=FONTES["normal"], focuscolor=DESTAQUE)
    estilo.configure("TFrame", background=FUNDO)
    estilo.configure("Card.TFrame", background=SUPERFICIE)
    estilo.configure("TLabel", background=FUNDO, foreground=TEXTO)
    estilo.configure("Card.TLabel", background=SUPERFICIE)
    estilo.configure("Suave.TLabel", background=SUPERFICIE, foreground=TEXTO_SUAVE, font=FONTES["pequena"])
    estilo.configure("Titulo.TLabel", font=FONTES["titulo"])
    estilo.configure("Subtitulo.TLabel", background=SUPERFICIE, font=FONTES["subtitulo"])

    estilo.configure("TButton", background=SUPERFICIE_2, foreground=TEXTO, padding=(14, 8),
                     borderwidth=0, font=FONTES["negrito"])
    estilo.map("TButton", background=[("disabled", SUPERFICIE), ("active", BORDA)],
               foreground=[("disabled", TEXTO_SUAVE)])
    estilo.configure("Primario.TButton", background=DESTAQUE, foreground="#ffffff")
    estilo.map("Primario.TButton", background=[("disabled", SUPERFICIE), ("active", DESTAQUE_ESCURO)])
    estilo.configure("Perigo.TButton", background=SUPERFICIE_2, foreground=PERIGO)

    for tipo in ("TEntry", "TSpinbox", "TCombobox"):
        estilo.configure(tipo, fieldbackground=SUPERFICIE_2, foreground=TEXTO, insertcolor=TEXTO,
                         arrowcolor=TEXTO, padding=6, background=SUPERFICIE_2)
        estilo.map(tipo, bordercolor=[("focus", DESTAQUE)], lightcolor=[("focus", DESTAQUE)],
                   fieldbackground=[("readonly", SUPERFICIE_2)])
    estilo.configure("TCheckbutton", background=SUPERFICIE, foreground=TEXTO, indicatorbackground=SUPERFICIE_2)
    estilo.map("TCheckbutton", background=[("active", SUPERFICIE)],
               indicatorbackground=[("selected", DESTAQUE)])

    estilo.configure("Treeview", background=SUPERFICIE, fieldbackground=SUPERFICIE, foreground=TEXTO,
                     rowheight=32, borderwidth=0)
    estilo.map("Treeview", background=[("selected", SUPERFICIE_2)], foreground=[("selected", TEXTO)])
    estilo.configure("Treeview.Heading", background=SUPERFICIE_2, foreground=TEXTO_SUAVE,
                     font=FONTES["negrito"], relief="flat", padding=6)
    estilo.map("Treeview.Heading", background=[("active", BORDA)])
    estilo.configure("Vertical.TScrollbar", background=SUPERFICIE_2, arrowcolor=TEXTO_SUAVE, borderwidth=0)


def card(pai: tk.Misc, titulo: str = "", **pack) -> ttk.Frame:
    externo = ttk.Frame(pai, style="Card.TFrame", padding=16)
    if pack:
        externo.pack(**pack)
    if titulo:
        ttk.Label(externo, text=titulo, style="Subtitulo.TLabel").pack(anchor="w", pady=(0, 10))
    return externo


def rotulo(pai: tk.Misc, texto: str = "", cor: str = TEXTO, fonte: str = "normal",
           fundo: str = SUPERFICIE, **kwargs) -> tk.Label:
    return tk.Label(pai, text=texto, fg=cor, bg=fundo, font=FONTES[fonte], **kwargs)
