"""Widgets reutilizables: tarjetas, badges semánticos, encabezados y contenedores."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.ui.theme import (
    ESPACIADO,
    FUENTES,
    PALETA,
    obtener_colores_estado,
    obtener_etiqueta_estado,
)


class StatusBadge(tk.Label):
    """Insignia visual compacta con contraste semántico para estados y roles."""

    def __init__(
        self,
        parent: tk.Misc,
        estado: str,
        *,
        texto: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            font=FUENTES["badge"],
            padx=8,
            pady=3,
            bd=0,
            relief="flat",
        )
        self.actualizar_estado(estado, texto=texto)

    def actualizar_estado(self, estado: str, *, texto: str | None = None) -> None:
        fg, bg = obtener_colores_estado(estado)
        etiqueta = texto if texto is not None else obtener_etiqueta_estado(estado)
        self.configure(text=etiqueta, fg=fg, bg=bg)


class CardFrame(tk.Frame):
    """Panel visual con fondo blanco, borde sutil y espaciado interior uniforme."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        titulo: str | None = None,
        padding: int = ESPACIADO["md"],
    ) -> None:
        super().__init__(
            parent,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            bd=0,
        )
        contenedor = ttk.Frame(self, style="Card.TFrame", padding=padding)
        contenedor.pack(fill="both", expand=True)

        if titulo:
            ttk.Label(
                contenedor,
                text=titulo,
                style="CardSubtitulo.TLabel",
            ).pack(anchor="w", pady=(0, ESPACIADO["sm"]))

        self.body = ttk.Frame(contenedor, style="Card.TFrame")
        self.body.pack(fill="both", expand=True)


class SectionHeader(ttk.Frame):
    """Encabezado uniforme de vista con título, subtítulo y zona de acciones."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        titulo: str,
        subtitulo: str = "",
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self.columnconfigure(0, weight=1)

        izquierda = ttk.Frame(self, style="Fondo.TFrame")
        izquierda.grid(row=0, column=0, sticky="w")

        ttk.Label(izquierda, text=titulo, style="Titulo.TLabel").pack(anchor="w")
        if subtitulo:
            ttk.Label(izquierda, text=subtitulo, style="Secundario.TLabel").pack(
                anchor="w", pady=(2, 0)
            )

        self.acciones = ttk.Frame(self, style="Fondo.TFrame")
        self.acciones.grid(row=0, column=1, sticky="e")


class KPIStatCard(CardFrame):
    """Tarjeta compacta de indicador numérico (mesas libres, ventas del día, etc.)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        etiqueta: str,
        valor: str = "0",
        acento: str | None = None,
    ) -> None:
        super().__init__(parent, padding=ESPACIADO["md"])
        ttk.Label(
            self.body,
            text=etiqueta,
            style="CardSecundario.TLabel",
        ).pack(anchor="w")
        self._valor_lbl = ttk.Label(
            self.body,
            text=valor,
            style="KPIValor.TLabel",
            foreground=acento or PALETA["texto"],
        )
        self._valor_lbl.pack(anchor="w", pady=(ESPACIADO["xs"], 0))

    def actualizar_valor(self, valor: str) -> None:
        self._valor_lbl.configure(text=valor)


class AutoHideScrollbar(ttk.Scrollbar):
    """Barra deslizadora moderna que se oculta automáticamente si el contenido cabe."""

    def set(self, first: str | float, last: str | float) -> None:
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.grid_remove()
        else:
            self.grid()
        super().set(first, last)


class ScrollableFrame(ttk.Frame):
    """Contenedor desplazable verticalmente para grillas dinámicas (ej. salón de mesas)."""

    def __init__(self, parent: tk.Misc, *, bg: str = PALETA["fondo"]) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            self,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._scrollbar = AutoHideScrollbar(
            self,
            orient="vertical",
            command=self._canvas.yview,
        )
        self.interior = ttk.Frame(self._canvas, style="Fondo.TFrame")

        self._window_id = self._canvas.create_window(
            (0, 0), window=self.interior, anchor="nw"
        )
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        self._canvas.grid(row=0, column=0, sticky="nsew")
        self._scrollbar.grid(row=0, column=1, sticky="ns")

        self.interior.bind("<Configure>", self._ajustar_scrollregion)
        self._canvas.bind("<Configure>", self._ajustar_ancho)
        self._canvas.bind("<Enter>", self._vincular_rueda)
        self._canvas.bind("<Leave>", self._desvincular_rueda)

    def _ajustar_scrollregion(self, _event: tk.Event) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _ajustar_ancho(self, event: tk.Event) -> None:
        self._canvas.itemconfigure(self._window_id, width=event.width)

    def _al_mover_rueda(self, event: tk.Event) -> None:
        if self._canvas.winfo_exists() and event.delta:
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _vincular_rueda(self, _event: tk.Event) -> None:
        self._canvas.bind_all("<MouseWheel>", self._al_mover_rueda)

    def _desvincular_rueda(self, _event: tk.Event) -> None:
        self._canvas.unbind_all("<MouseWheel>")

    def destroy(self) -> None:
        try:
            self._canvas.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass
        super().destroy()
