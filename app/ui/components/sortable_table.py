"""Tabla ordenable reutilizable basada en ttk.Treeview con formato uniforme."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Sequence

from app.ui.components.widgets import AutoHideScrollbar
from app.ui.theme import PALETA


@dataclass(frozen=True)
class ColumnaTabla:
    """Definición declarativa de una columna para SortableTable."""

    clave: str
    titulo: str
    ancho: int = 120
    anclaje: str = "w"
    estirable: bool = True
    numerica: bool = False


class SortableTable(ttk.Frame):
    """Treeview ordenable con barras de desplazamiento, zebra striping y selección por ID."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        columnas: Sequence[ColumnaTabla],
        altura: int = 10,
        al_seleccionar: Callable[[str | None], None] | None = None,
        al_doble_clic: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent, style="Card.TFrame")
        self._columnas = tuple(columnas)
        self._al_seleccionar = al_seleccionar
        self._al_doble_clic = al_doble_clic
        self._orden_actual: tuple[str, bool] | None = None

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        claves = tuple(col.clave for col in self._columnas)
        self.tree = ttk.Treeview(
            self,
            columns=claves,
            show="headings",
            selectmode="browse",
            height=altura,
        )

        scroll_y = AutoHideScrollbar(self, orient="vertical", command=self.tree.yview)
        scroll_x = AutoHideScrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )

        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns", padx=(2, 0))
        scroll_x.grid(row=1, column=0, sticky="ew", pady=(2, 0))

        self.tree.tag_configure("par", background=PALETA["superficie"])
        self.tree.tag_configure("impar", background=PALETA["superficie_alt"])
        self.tree.tag_configure("anulado", foreground=PALETA["peligro"])
        self.tree.tag_configure("listo", foreground=PALETA["exito"])
        self.tree.tag_configure("preparacion", foreground=PALETA["advertencia"])

        for col in self._columnas:
            self.tree.heading(
                col.clave,
                text=col.titulo,
                anchor=col.anclaje,
                command=lambda c=col: self.ordenar_por(c),
            )
            self.tree.column(
                col.clave,
                width=col.ancho,
                minwidth=min(col.ancho, 60),
                anchor=col.anclaje,
                stretch=col.estirable,
            )

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", self._on_double_click)

    def limpiar(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

    def cargar_filas(
        self,
        filas: Sequence[tuple[str, Sequence[Any], tuple[str, ...]]]
        | Sequence[tuple[str, Sequence[Any]]],
    ) -> None:
        """Carga filas como `(id_uuid, valores)` o `(id_uuid, valores, tags_extra)`."""
        seleccion_previa = self.obtener_id_seleccionado()
        self.limpiar()

        for indice, fila in enumerate(filas):
            tag_zebra = "par" if indice % 2 == 0 else "impar"
            if len(fila) == 3:
                iid, valores, tags_extra = fila  # type: ignore[misc]
                tags = (tag_zebra, *tags_extra)
            else:
                iid, valores = fila  # type: ignore[misc]
                tags = (tag_zebra,)
            self.tree.insert("", "end", iid=str(iid), values=tuple(valores), tags=tags)

        if seleccion_previa and self.tree.exists(seleccion_previa):
            self.tree.selection_set(seleccion_previa)
            self.tree.see(seleccion_previa)

    def obtener_id_seleccionado(self) -> str | None:
        seleccion = self.tree.selection()
        return str(seleccion[0]) if seleccion else None

    def obtener_valores_seleccionados(self) -> tuple[Any, ...] | None:
        iid = self.obtener_id_seleccionado()
        if iid is None:
            return None
        return tuple(self.tree.item(iid, "values"))

    def ordenar_por(self, columna: ColumnaTabla) -> None:
        """Ordena localmente las filas visibles alternando ascendente/descendente."""
        reverso = False
        if self._orden_actual and self._orden_actual[0] == columna.clave:
            reverso = not self._orden_actual[1]
        self._orden_actual = (columna.clave, reverso)

        def _clave_orden(item_id: str) -> Any:
            valor = self.tree.set(item_id, columna.clave)
            if columna.numerica:
                limpio = (
                    str(valor)
                    .replace("S/", "")
                    .replace(",", "")
                    .strip()
                )
                try:
                    return float(limpio)
                except ValueError:
                    return float("-inf")
            return str(valor).lower()

        items = list(self.tree.get_children(""))
        items.sort(key=_clave_orden, reverse=reverso)

        for indice, item_id in enumerate(items):
            self.tree.move(item_id, "", indice)
            tags_actuales = [
                t for t in self.tree.item(item_id, "tags") if t not in ("par", "impar")
            ]
            tag_zebra = "par" if indice % 2 == 0 else "impar"
            self.tree.item(item_id, tags=(tag_zebra, *tags_actuales))

        for col in self._columnas:
            sufijo = ""
            if col.clave == columna.clave:
                sufijo = " ▼" if reverso else " ▲"
            self.tree.heading(col.clave, text=f"{col.titulo}{sufijo}")

    def _on_select(self, _event: tk.Event) -> None:
        if self._al_seleccionar is not None:
            self._al_seleccionar(self.obtener_id_seleccionado())

    def _on_double_click(self, _event: tk.Event) -> None:
        if self._al_doble_clic is not None:
            iid = self.obtener_id_seleccionado()
            if iid is not None:
                self._al_doble_clic(iid)
