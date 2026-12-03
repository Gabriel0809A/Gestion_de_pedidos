"""Sistema visual coherente para Tkinter: paleta, tipografía, espaciados y estilos ttk."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk


PALETA: dict[str, str] = {
    "fondo": "#F8F7F5",
    "superficie": "#FFFFFF",
    "superficie_alt": "#F3F0EC",
    "borde": "#E7E2DC",
    "borde_suave": "#F0ECE7",
    "texto": "#1C1917",
    "texto_secundario": "#78716C",
    "texto_terciario": "#A8A29E",
    "primario": "#C2410C",
    "primario_hover": "#9A3412",
    "primario_pressed": "#7C2D12",
    "primario_suave": "#FFF1E6",
    "exito": "#15803D",
    "exito_hover": "#166534",
    "exito_suave": "#DCFCE7",
    "exito_acento": "#16A34A",
    "advertencia": "#B45309",
    "advertencia_hover": "#92400E",
    "advertencia_suave": "#FEF3C7",
    "advertencia_acento": "#F59E0B",
    "peligro": "#B91C1C",
    "peligro_hover": "#991B1B",
    "peligro_suave": "#FEE2E2",
    "peligro_acento": "#EF4444",
    "neutro": "#57534E",
    "neutro_suave": "#EDEAE6",
    "header_bg": "#FFFFFF",
    "header_fg": "#1C1917",
    "sidebar_bg": "#FAF9F7",
    "sidebar_hover": "#F2EFEA",
    "seleccion_bg": "#FED7AA",
    "seleccion_fg": "#7C2D12",
}

ESPACIADO: dict[str, int] = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 18,
    "xl": 24,
}

FAMILIA_FUENTE = "Segoe UI Variable Text"
FAMILIA_DISPLAY = "Segoe UI Variable Display"

FUENTES: dict[str, tuple[str, int] | tuple[str, int, str]] = {
    "titulo": (FAMILIA_DISPLAY, 17, "bold"),
    "subtitulo": (FAMILIA_DISPLAY, 12, "bold"),
    "cuerpo": (FAMILIA_FUENTE, 10),
    "cuerpo_negrita": (FAMILIA_FUENTE, 10, "bold"),
    "secundario": (FAMILIA_FUENTE, 9),
    "secundario_negrita": (FAMILIA_FUENTE, 9, "bold"),
    "badge": (FAMILIA_FUENTE, 8, "bold"),
    "kpi": (FAMILIA_DISPLAY, 24, "bold"),
    "nav": (FAMILIA_FUENTE, 10),
    "nav_activo": (FAMILIA_FUENTE, 10, "bold"),
}

# Mapa semántico (color_texto, color_fondo) para badges de estados y roles
COLORES_ESTADO: dict[str, tuple[str, str]] = {
    # Mesas
    "DISPONIBLE": (PALETA["exito"], PALETA["exito_suave"]),
    "OCUPADA": (PALETA["advertencia"], PALETA["advertencia_suave"]),
    "POR_COBRAR": (PALETA["peligro"], PALETA["peligro_suave"]),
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


def _resolver_tipografias(root: tk.Tk) -> None:
    """Verifica disponibilidad de fuentes modernas y aplica respaldo seguro si falta alguna."""
    global FAMILIA_FUENTE, FAMILIA_DISPLAY
    try:
        disponibles = set(tkfont.families(root))
    except tk.TclError:
        return

    candidatas_texto = (
        "Segoe UI Variable Text",
        "Inter",
        "Roboto",
        "Open Sans",
        "Lato",
        "Segoe UI",
        "Arial",
    )
    candidatas_display = (
        "Segoe UI Variable Display",
        "Inter",
        "Roboto",
        "Open Sans",
        "Lato",
        "Segoe UI",
        "Arial",
    )
    texto = next((f for f in candidatas_texto if f in disponibles), "Segoe UI")
    display = next((f for f in candidatas_display if f in disponibles), texto)

    FAMILIA_FUENTE = texto
    FAMILIA_DISPLAY = display

    FUENTES.update(
        {
            "titulo": (display, 17, "bold"),
            "subtitulo": (display, 12, "bold"),
            "cuerpo": (texto, 10),
            "cuerpo_negrita": (texto, 10, "bold"),
            "secundario": (texto, 9),
            "secundario_negrita": (texto, 9, "bold"),
            "badge": (texto, 8, "bold"),
            "kpi": (display, 24, "bold"),
            "nav": (texto, 10),
            "nav_activo": (texto, 10, "bold"),
        }
    )


_FUENTES_TK: dict[str, tkfont.Font] = {}


def _crear_fuente_tk(
    root: tk.Tk,
    clave: str,
    spec: tuple[str, int] | tuple[str, int, str],
) -> tkfont.Font:
    familia = spec[0]
    tamano = spec[1]
    peso = "bold" if len(spec) > 2 and spec[2] == "bold" else "normal"
    fuente = tkfont.Font(root=root, family=familia, size=tamano, weight=peso)
    _FUENTES_TK[clave] = fuente
    return fuente


def aplicar_tema(root: tk.Tk) -> ttk.Style:
    """Aplica la paleta cromática y estilos ttk globales a la ventana raíz."""
    _resolver_tipografias(root)
    f = {clave: _crear_fuente_tk(root, clave, spec) for clave, spec in FUENTES.items()}

    root.configure(bg=PALETA["fondo"])
    root.option_add("*Font", f["cuerpo"])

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
        font=f["cuerpo"],
    )
    estilo.configure(
        "Card.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=f["cuerpo"],
    )
    estilo.configure(
        "CardBold.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=f["cuerpo_negrita"],
    )
    estilo.configure(
        "CardSecundario.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto_secundario"],
        font=f["secundario"],
    )
    estilo.configure(
        "Titulo.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto"],
        font=f["titulo"],
    )
    estilo.configure(
        "CardTitulo.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=f["titulo"],
    )
    estilo.configure(
        "Subtitulo.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto"],
        font=f["subtitulo"],
    )
    estilo.configure(
        "CardSubtitulo.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=f["subtitulo"],
    )
    estilo.configure(
        "Secundario.TLabel",
        background=PALETA["fondo"],
        foreground=PALETA["texto_secundario"],
        font=f["secundario"],
    )
    estilo.configure(
        "HeaderTitulo.TLabel",
        background=PALETA["header_bg"],
        foreground=PALETA["header_fg"],
        font=f["subtitulo"],
    )
    estilo.configure(
        "HeaderTexto.TLabel",
        background=PALETA["header_bg"],
        foreground=PALETA["texto_secundario"],
        font=f["cuerpo"],
    )
    estilo.configure(
        "KPIValor.TLabel",
        background=PALETA["superficie"],
        foreground=PALETA["texto"],
        font=f["kpi"],
    )

    # Botones semánticos
    estilo.configure(
        "TButton",
        font=f["cuerpo_negrita"],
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
        font=f["cuerpo"],
    )

    # Notebook
    estilo.configure("TNotebook", background=PALETA["fondo"], borderwidth=0)
    estilo.configure(
        "TNotebook.Tab",
        background=PALETA["neutro_suave"],
        foreground=PALETA["texto"],
        font=f["cuerpo_negrita"],
        padding=(14, 8),
    )
    estilo.map(
        "TNotebook.Tab",
        background=[("selected", PALETA["superficie"])],
        foreground=[("selected", PALETA["primario"])],
    )

    # Tablas Treeview (sin borde cuadrado rígido; el marco redondeado lo aporta el contenedor)
    estilo.layout(
        "Treeview",
        [("Treeview.treearea", {"sticky": "nswe"})],
    )
    estilo.configure(
        "Treeview",
        background=PALETA["superficie"],
        fieldbackground=PALETA["superficie"],
        foreground=PALETA["texto"],
        bordercolor=PALETA["superficie"],
        borderwidth=0,
        relief="flat",
        rowheight=30,
        font=f["cuerpo"],
    )
    estilo.configure(
        "Treeview.Heading",
        background=PALETA["superficie_alt"],
        foreground=PALETA["texto"],
        font=f["cuerpo_negrita"],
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
