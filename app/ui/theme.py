"""Sistema visual coherente para Tkinter: paleta, tipografía, espaciados y estilos ttk."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


PALETA: dict[str, str] = {
    "fondo": "#FAF7F5",
    "superficie": "#FFFFFF",
    "superficie_alt": "#F5F0EC",
    "borde": "#E7DFD8",
    "texto": "#1C1917",
    "texto_secundario": "#78716C",
    "primario": "#C2410C",
    "primario_hover": "#9A3412",
    "primario_suave": "#FFEDD5",
    "exito": "#15803D",
    "exito_hover": "#166534",
    "exito_suave": "#DCFCE7",
    "advertencia": "#D97706",
    "advertencia_hover": "#B45309",
    "advertencia_suave": "#FEF3C7",
    "peligro": "#B91C1C",
    "peligro_hover": "#991B1B",
    "peligro_suave": "#FEE2E2",
    "neutro": "#57534E",
    "neutro_suave": "#E7E5E4",
    "header_bg": "#1C1917",
    "header_fg": "#FAF7F5",
    "sidebar_bg": "#FFFFFF",
    "seleccion_bg": "#FFF7ED",
    "seleccion_fg": "#9A3412",
}

ESPACIADO: dict[str, int] = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
}

FAMILIA_FUENTE = "Segoe UI"

FUENTES: dict[str, tuple[str, int] | tuple[str, int, str]] = {
    "titulo": (FAMILIA_FUENTE, 16, "bold"),
    "subtitulo": (FAMILIA_FUENTE, 12, "bold"),
    "cuerpo": (FAMILIA_FUENTE, 10),
    "cuerpo_negrita": (FAMILIA_FUENTE, 10, "bold"),
    "secundario": (FAMILIA_FUENTE, 9),
    "badge": (FAMILIA_FUENTE, 9, "bold"),
    "kpi": (FAMILIA_FUENTE, 18, "bold"),
}

# Mapa semántico (color_texto, color_fondo) para badges de estados y roles
COLORES_ESTADO: dict[str, tuple[str, str]] = {
    # Mesas
    "DISPONIBLE": (PALETA["exito"], PALETA["exito_suave"]),
    "OCUPADA": (PALETA["advertencia"], PALETA["advertencia_suave"]),
    "POR_COBRAR": (PALETA["peligro"], PALETA["advertencia_suave"]),
    # Pedidos e ítems
    "REGISTRADO": (PALETA["primario"], PALETA["primario_suave"]),
    "EN_PREPARACION": (PALETA["advertencia"], PALETA["advertencia_suave"]),
    "LISTO": (PALETA["exito"], PALETA["exito_suave"]),
    "ENTREGADO": (PALETA["primario"], PALETA["primario_suave"]),
    "PAGADO": (PALETA["exito"], PALETA["exito_suave"]),
    "ANULADO": (PALETA["peligro"], PALETA["peligro_suave"]),
    # Roles
    "ADMIN": (PALETA["primario"], PALETA["primario_suave"]),
    "CAJERO": ("#0F766E", "#CCFBF1"),
    "MOZO": (PALETA["exito"], PALETA["exito_suave"]),
    "COCINA": (PALETA["advertencia"], PALETA["advertencia_suave"]),
    # Estados genéricos
    "ACTIVO": (PALETA["exito"], PALETA["exito_suave"]),
    "INACTIVO": (PALETA["neutro"], PALETA["neutro_suave"]),
}

ETIQUETAS_ESTADO: dict[str, str] = {
    "DISPONIBLE": "Disponible",
    "OCUPADA": "Ocupada",
    "POR_COBRAR": "Por cobrar",
    "REGISTRADO": "Registrado",
    "EN_PREPARACION": "En preparación",
    "LISTO": "Listo",
    "ENTREGADO": "Entregado",
    "PAGADO": "Pagado",
    "ANULADO": "Anulado",
    "ADMIN": "Administrador",
    "CAJERO": "Cajero",
    "MOZO": "Mozo",
    "COCINA": "Cocina",
    "ACTIVO": "Activo",
    "INACTIVO": "Inactivo",
}

SIMBOLO_MONEDA = "S/"


def obtener_colores_estado(clave: str) -> tuple[str, str]:
    """Retorna (fg, bg) para un estado o rol, con respaldo neutro."""
    return COLORES_ESTADO.get(
        clave.upper(), (PALETA["neutro"], PALETA["neutro_suave"])
    )


def obtener_etiqueta_estado(clave: str) -> str:
    """Retorna una etiqueta legible para un estado o rol."""
    return ETIQUETAS_ESTADO.get(clave.upper(), clave.replace("_", " ").title())


def formatear_moneda(monto: float, simbolo: str = SIMBOLO_MONEDA) -> str:
    """Formatea un importe monetario con dos decimales."""
    return f"{simbolo} {monto:,.2f}"


def aplicar_tema(root: tk.Tk) -> ttk.Style:
    """Aplica la paleta cromática y estilos ttk globales a la ventana raíz."""
    root.configure(bg=PALETA["fondo"])
    root.option_add("*Font", FUENTES["cuerpo"])

    estilo = ttk.Style(root)
    if "clam" in estilo.theme_names():
        estilo.theme_use("clam")

    # Contenedores base
    estilo.configure("TFrame", background=PALETA["fondo"])
    estilo.configure("Fondo.TFrame", background=PALETA["fondo"])
    estilo.configure("Card.TFrame", background=PALETA["superficie"])
    estilo.configure("Header.TFrame", background=PALETA["header_bg"])
    estilo.configure("Sidebar.TFrame", background=PALETA["sidebar_bg"])
    estilo.configure("StatusBar.TFrame", background=PALETA["superficie"])

    # Etiquetas
    estilo.configure(
        "TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo"],
    )
    estilo.configure(
        "Card.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo"],
    )
    estilo.configure(
        "CardBold.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo_negrita"],
    )
    estilo.configure(
        "CardSecundario.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto_secundario"],
        font=FUENTES["secundario"],
    )
    estilo.configure(
        "Titulo.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto"],
        font=FUENTES["titulo"],
    )
    estilo.configure(
        "CardTitulo.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["titulo"],
    )
    estilo.configure(
        "Subtitulo.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto"],
        font=FUENTES["subtitulo"],
    )
    estilo.configure(
        "CardSubtitulo.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["subtitulo"],
    )
    estilo.configure(
        "Secundario.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto_secundario"],
        font=FUENTES["secundario"],
    )
    estilo.configure(
        "HeaderTitulo.TLabel",
        background=PALETA["header_bg"],
        foreground=PALETA["header_fg"],
        font=FUENTES["subtitulo"],
    )
    estilo.configure(
        "HeaderTexto.TLabel",
        background=PALETA["header_bg"],
        foreground="#D6D3D1",
        font=FUENTES["cuerpo"],
    )
    estilo.configure(
        "KPIValor.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["kpi"],
    )

    # Botones semánticos
    estilo.configure(
        "TButton",
        font=FUENTES["cuerpo_negrita"],
        padding=(12, 6),
        borderwidth=1,
        relief="flat",
    )
    estilo.configure(
        "Primary.TButton",
        background=PALETA["primario"],
        foreground="#FFFFFF",
        bordercolor=PALETA["primario"],
    )
    estilo.map(
        "Primary.TButton",
        background=[
            ("active", PALETA["primario_hover"]),
            ("disabled", PALETA["neutro_suave"]),
        ],
        foreground=[("disabled", PALETA["texto_secundario"])],
    )

    estilo.configure(
        "Success.TButton",
        background=PALETA["exito"],
        foreground="#FFFFFF",
        bordercolor=PALETA["exito"],
    )
    estilo.map(
        "Success.TButton",
        background=[
            ("active", PALETA["exito_hover"]),
            ("disabled", PALETA["neutro_suave"]),
        ],
        foreground=[("disabled", PALETA["texto_secundario"])],
    )

    estilo.configure(
        "Warning.TButton",
        background=PALETA["advertencia"],
        foreground="#FFFFFF",
        bordercolor=PALETA["advertencia"],
    )
    estilo.map(
        "Warning.TButton",
        background=[
            ("active", PALETA["advertencia_hover"]),
            ("disabled", PALETA["neutro_suave"]),
        ],
        foreground=[("disabled", PALETA["texto_secundario"])],
    )

    estilo.configure(
        "Danger.TButton",
        background=PALETA["peligro"],
        foreground="#FFFFFF",
        bordercolor=PALETA["peligro"],
    )
    estilo.map(
        "Danger.TButton",
        background=[
            ("active", PALETA["peligro_hover"]),
            ("disabled", PALETA["neutro_suave"]),
        ],
        foreground=[("disabled", PALETA["texto_secundario"])],
    )

    estilo.configure(
        "LoginPrimary.TButton",
        background=PALETA["primario"],
        foreground="#FFFFFF",
        bordercolor=PALETA["primario"],
        font=(FAMILIA_FUENTE, 11, "bold"),
        padding=(16, 10),
        borderwidth=0,
    )
    estilo.map(
        "LoginPrimary.TButton",
        background=[
            ("active", PALETA["primario_hover"]),
            ("disabled", PALETA["neutro_suave"]),
        ],
        foreground=[("disabled", PALETA["texto_secundario"])],
    )

    estilo.configure(
        "Secondary.TButton",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        bordercolor=PALETA["borde"],
    )
    estilo.map(
        "Secondary.TButton",
        background=[("active", PALETA["neutro_suave"])],
    )

    # Navegación lateral
    estilo.configure(
        "Nav.TButton",
        background=PALETA["sidebar_bg"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo_negrita"],
        anchor="w",
        padding=(14, 10),
        borderwidth=0,
    )
    estilo.map(
        "Nav.TButton",
        background=[("active", PALETA["fondo"])],
    )
    estilo.configure(
        "NavActive.TButton",
        background=PALETA["primario_suave"],
        foreground=PALETA["primario"],
        font=FUENTES["cuerpo_negrita"],
        anchor="w",
        padding=(14, 10),
        borderwidth=0,
    )

    # Entradas y combos
    estilo.configure(
        "TEntry",
        fieldbackground=PALETA["superficie"],
        foreground=PALETA["texto"],
        bordercolor=PALETA["borde"],
        padding=(6, 5),
    )
    estilo.configure(
        "TCombobox",
        fieldbackground=PALETA["superficie"],
        foreground=PALETA["texto"],
        bordercolor=PALETA["borde"],
        padding=(6, 5),
    )
    estilo.configure(
        "TCheckbutton",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo"],
    )

    # Notebook
    estilo.configure("TNotebook", background=PALETA["fondo"], borderwidth=0)
    estilo.configure(
        "TNotebook.Tab",
        background=PALETA["neutro_suave"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo_negrita"],
        padding=(14, 8),
    )
    estilo.map(
        "TNotebook.Tab",
        background=[("selected", PALETA["superficie"])],
        foreground=[("selected", PALETA["primario"])],
    )

    # Tablas Treeview
    estilo.configure(
        "Treeview",
        background=PALETA["superficie"],
        fieldbackground=PALETA["superficie"],
        foreground=PALETA["texto"],
        bordercolor=PALETA["borde"],
        rowheight=28,
        font=FUENTES["cuerpo"],
    )
    estilo.configure(
        "Treeview.Heading",
        background=PALETA["superficie_alt"],
        foreground=PALETA["texto"],
        font=FUENTES["cuerpo_negrita"],
        relief="flat",
        padding=(8, 6),
    )
    estilo.map(
        "Treeview",
        background=[("selected", PALETA["seleccion_bg"])],
        foreground=[("selected", PALETA["seleccion_fg"])],
    )

    # Barras deslizadoras modernas (planas, delgadas y sin flechas clásicas)
    estilo.layout(
        "Vertical.TScrollbar",
        [
            (
                "Vertical.Scrollbar.trough",
                {
                    "sticky": "ns",
                    "children": [
                        (
                            "Vertical.Scrollbar.thumb",
                            {"expand": "1", "sticky": "nswe"},
                        )
                    ],
                },
            )
        ],
    )
    estilo.layout(
        "Horizontal.TScrollbar",
        [
            (
                "Horizontal.Scrollbar.trough",
                {
                    "sticky": "ew",
                    "children": [
                        (
                            "Horizontal.Scrollbar.thumb",
                            {"expand": "1", "sticky": "nswe"},
                        )
                    ],
                },
            )
        ],
    )
    for orientacion in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        estilo.configure(
            orientacion,
            troughcolor=PALETA["superficie_alt"],
            background="#D6D3D1",
            darkcolor="#D6D3D1",
            lightcolor="#D6D3D1",
            bordercolor=PALETA["superficie_alt"],
            gripcount=0,
            borderwidth=0,
            relief="flat",
            width=9,
        )
        estilo.map(
            orientacion,
            background=[
                ("pressed", "#78716C"),
                ("active", "#A8A29E"),
                ("disabled", PALETA["superficie_alt"]),
            ],
            darkcolor=[
                ("pressed", "#78716C"),
                ("active", "#A8A29E"),
            ],
            lightcolor=[
                ("pressed", "#78716C"),
                ("active", "#A8A29E"),
            ],
        )

    return estilo
