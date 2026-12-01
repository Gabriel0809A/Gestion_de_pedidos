"""Vista modular exclusiva de Menú y Catálogo (solo rol ADMIN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio
from app.domain.models import Categoria, Plato, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion, mostrar_advertencia
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, SectionHeader
from app.ui.theme import ESPACIADO, formatear_moneda


class MenuView(ttk.Frame):
    """Administración de categorías, platos, precios, stock y disponibilidad."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._categorias: list[Categoria] = []
        self._platos: dict[str, Plato] = {}

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=2)
        self.columnconfigure(1, weight=3)
        self.rowconfigure(1, weight=1)

        header = SectionHeader(
            self,
            titulo="Menú y Catálogo",
            subtitulo="Administre categorías, platos, precios, disponibilidad y stock de la carta",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Actualizar menú",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # Categorías
        card_cat = CardFrame(self, titulo="Categorías")
        card_cat.grid(row=1, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]))
        card_cat.body.columnconfigure(1, weight=1)
        card_cat.body.rowconfigure(0, weight=1)

        self._tabla_cat = SortableTable(
            card_cat.body,
            columnas=(
                ColumnaTabla("orden", "#", ancho=40, anclaje="center", numerica=True),
                ColumnaTabla("nombre", "Nombre", ancho=150),
                ColumnaTabla("activo", "Estado", ancho=80, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_categoria,
        )
        self._tabla_cat.grid(
            row=0, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._cat_nombre_var = tk.StringVar()
        self._cat_desc_var = tk.StringVar()
        self._cat_orden_var = tk.StringVar(value="1")

        ttk.Label(card_cat.body, text="Nombre:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_nombre_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(card_cat.body, text="Descripción:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_desc_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_cat.body, text="Orden:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_orden_var, width=8).grid(row=3, column=1, sticky="w", pady=2)

        btns_cat = ttk.Frame(card_cat.body, style="Card.TFrame")
        btns_cat.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_cat, text="Nueva", style="Primary.TButton", command=self._crear_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Guardar", style="Secondary.TButton", command=self._guardar_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Act/Desact", style="Warning.TButton", command=self._toggle_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Borrar cascada", style="Danger.TButton", command=self._eliminar_categoria).pack(side="right")

        # Platos
        card_plato = CardFrame(self, titulo="Platos de la carta")
        card_plato.grid(row=1, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0))
        card_plato.body.columnconfigure(1, weight=1)
        card_plato.body.rowconfigure(0, weight=1)

        self._tabla_platos_admin = SortableTable(
            card_plato.body,
            columnas=(
                ColumnaTabla("nombre", "Plato", ancho=165),
                ColumnaTabla("categoria", "Categoría", ancho=115),
                ColumnaTabla("precio", "Precio", ancho=75, anclaje="e", numerica=True),
                ColumnaTabla("stock", "Stock", ancho=60, anclaje="center", numerica=True),
                ColumnaTabla("estado", "Disp./Act.", ancho=95, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_plato,
        )
        self._tabla_platos_admin.grid(
            row=0, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._plato_cat_var = tk.StringVar()
        self._plato_nombre_var = tk.StringVar()
        self._plato_desc_var = tk.StringVar()
        self._plato_precio_var = tk.StringVar(value="0.00")
        self._plato_stock_var = tk.StringVar()
        self._plato_disp_var = tk.BooleanVar(value=True)

        ttk.Label(card_plato.body, text="Categoría:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self._combo_plato_cat = ttk.Combobox(card_plato.body, textvariable=self._plato_cat_var, state="readonly")
        self._combo_plato_cat.grid(row=1, column=1, sticky="ew", pady=2)

        ttk.Label(card_plato.body, text="Nombre:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_plato.body, textvariable=self._plato_nombre_var).grid(row=2, column=1, sticky="ew", pady=2)

        ttk.Label(card_plato.body, text="Descripción:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_plato.body, textvariable=self._plato_desc_var).grid(row=3, column=1, sticky="ew", pady=2)

        fila_num = ttk.Frame(card_plato.body, style="Card.TFrame")
        fila_num.grid(row=4, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Label(fila_num, text="Precio:", style="Card.TLabel").pack(side="left")
        ttk.Entry(fila_num, textvariable=self._plato_precio_var, width=10).pack(side="left", padx=(4, 12))
        ttk.Label(fila_num, text="Stock (vacío = ∞):", style="Card.TLabel").pack(side="left")
        ttk.Entry(fila_num, textvariable=self._plato_stock_var, width=8).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(fila_num, text="Disponible", variable=self._plato_disp_var).pack(side="left")

        btns_plato = ttk.Frame(card_plato.body, style="Card.TFrame")
        btns_plato.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_plato, text="Nuevo plato", style="Primary.TButton", command=self._crear_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Guardar cambios", style="Secondary.TButton", command=self._guardar_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Act/Desact", style="Warning.TButton", command=self._toggle_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Eliminar físico", style="Danger.TButton", command=self._eliminar_plato).pack(side="right")

    def refrescar(self) -> None:
        cats = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_categorias(solo_activas=None),
            parent=self,
        )
        if cats is not None:
            self._categorias = cats
            self._tabla_cat.cargar_filas(
                [
                    (c.id, (c.orden_visual, c.nombre, "Activa" if c.activo else "Inactiva"))
                    for c in cats
                ]
            )
            nombres_cat = [c.nombre for c in cats]
            self._combo_plato_cat.configure(values=nombres_cat)
            if nombres_cat and self._plato_cat_var.get() not in nombres_cat:
                self._plato_cat_var.set(nombres_cat[0])

        platos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_platos(solo_activos=None),
            parent=self,
        )
        if platos is not None:
            self._platos = {p.id: p for p in platos}
            self._tabla_platos_admin.cargar_filas(
                [
                    (
                        p.id,
                        (
                            p.nombre,
                            p.categoria_nombre,
                            formatear_moneda(p.precio),
                            "∞" if p.stock is None else str(p.stock),
                            f"{'Sí' if p.disponible else 'No'} / {'Act' if p.activo else 'Inact'}",
                        ),
                    )
                    for p in platos
                ]
            )

    def _al_seleccionar_categoria(self, cid: str | None) -> None:
        for cat in self._categorias:
            if cat.id == cid:
                self._cat_nombre_var.set(cat.nombre)
                self._cat_desc_var.set(cat.descripcion)
                self._cat_orden_var.set(str(cat.orden_visual))
                break

    def _crear_categoria(self) -> None:
        try:
            orden = int(self._cat_orden_var.get().strip() or 0)
        except ValueError:
            mostrar_advertencia(self, "El orden visual debe ser un número entero.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.crear_categoria(
                nombre=self._cat_nombre_var.get(),
                descripcion=self._cat_desc_var.get(),
                orden_visual=orden,
            ),
            parent=self,
            mensaje_exito="Categoría creada.",
        )
        if res is not None:
            self.refrescar()

    def _guardar_categoria(self) -> None:
        cid = self._tabla_cat.obtener_id_seleccionado()
        if cid is None:
            mostrar_advertencia(self, "Seleccione una categoría.")
            return
        try:
            orden = int(self._cat_orden_var.get().strip() or 0)
        except ValueError:
            mostrar_advertencia(self, "El orden visual debe ser un número entero.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.actualizar_categoria(
                cid,
                nombre=self._cat_nombre_var.get(),
                descripcion=self._cat_desc_var.get(),
                orden_visual=orden,
            ),
            parent=self,
            mensaje_exito="Categoría actualizada.",
        )
        if res is not None:
            self.refrescar()

    def _toggle_categoria(self) -> None:
        cid = self._tabla_cat.obtener_id_seleccionado()
        if cid is None:
            mostrar_advertencia(self, "Seleccione una categoría.")
            return
        cat = next((c for c in self._categorias if c.id == cid), None)
        if cat is None:
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.cambiar_estado_activo_categoria(
                cid, activo=not cat.activo
            ),
            parent=self,
        )
        if res is not None:
            self.refrescar()

    def _eliminar_categoria(self) -> None:
        cid = self._tabla_cat.obtener_id_seleccionado()
        if cid is None:
            mostrar_advertencia(self, "Seleccione una categoría.")
            return
        if not confirmar_accion(
            self,
            "¿Eliminar físicamente esta categoría y todos sus platos en cascada? "
            "(Se rechazará si algún plato tiene historial en pedidos).",
            titulo="Confirmar borrado en cascada",
        ):
            return
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.eliminar_categoria_en_cascada(cid),
            parent=self,
            mensaje_exito="Categoría eliminada en cascada.",
        )
        self.refrescar()

    def _al_seleccionar_plato(self, pid: str | None) -> None:
        if pid is None or pid not in self._platos:
            return
        p = self._platos[pid]
        self._plato_cat_var.set(p.categoria_nombre)
        self._plato_nombre_var.set(p.nombre)
        self._plato_desc_var.set(p.descripcion)
        self._plato_precio_var.set(f"{p.precio:.2f}")
        self._plato_stock_var.set("" if p.stock is None else str(p.stock))
        self._plato_disp_var.set(p.disponible)

    def _leer_campos_plato(self) -> tuple[str, str, str, float, int | None, bool] | None:
        cat_nombre = self._plato_cat_var.get()
        cat = next((c for c in self._categorias if c.nombre == cat_nombre), None)
        if cat is None:
            mostrar_advertencia(self, "Seleccione una categoría válida.")
            return None
        try:
            precio = float(self._plato_precio_var.get().strip())
        except ValueError:
            mostrar_advertencia(self, "Ingrese un precio numérico válido.")
            return None
        stock_txt = self._plato_stock_var.get().strip()
        stock: int | None = None
        if stock_txt:
            try:
                stock = int(stock_txt)
            except ValueError:
                mostrar_advertencia(self, "El stock debe ser un entero o quedar vacío.")
                return None
        return (
            cat.id,
            self._plato_nombre_var.get(),
            self._plato_desc_var.get(),
            precio,
            stock,
            self._plato_disp_var.get(),
        )

    def _crear_plato(self) -> None:
        datos = self._leer_campos_plato()
        if datos is None:
            return
        cat_id, nombre, desc, precio, stock, disp = datos
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.crear_plato(
                categoria_id=cat_id,
                nombre=nombre,
                descripcion=desc,
                precio=precio,
                stock=stock,
                disponible=disp,
            ),
            parent=self,
            mensaje_exito="Plato creado.",
        )
        if res is not None:
            self.refrescar()

    def _guardar_plato(self) -> None:
        pid = self._tabla_platos_admin.obtener_id_seleccionado()
        if pid is None:
            mostrar_advertencia(self, "Seleccione un plato.")
            return
        datos = self._leer_campos_plato()
        if datos is None:
            return
        cat_id, nombre, desc, precio, stock, disp = datos
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.actualizar_plato(
                pid,
                categoria_id=cat_id,
                nombre=nombre,
                descripcion=desc,
                precio=precio,
                stock=stock,
                disponible=disp,
            ),
            parent=self,
            mensaje_exito="Plato actualizado.",
        )
        if res is not None:
            self.refrescar()

    def _toggle_plato(self) -> None:
        pid = self._tabla_platos_admin.obtener_id_seleccionado()
        if pid is None or pid not in self._platos:
            mostrar_advertencia(self, "Seleccione un plato.")
            return
        plato = self._platos[pid]
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.cambiar_estado_activo_plato(
                pid, activo=not plato.activo
            ),
            parent=self,
        )
        if res is not None:
            self.refrescar()

    def _eliminar_plato(self) -> None:
        pid = self._tabla_platos_admin.obtener_id_seleccionado()
        if pid is None:
            mostrar_advertencia(self, "Seleccione un plato.")
            return
        if not confirmar_accion(
            self,
            "¿Eliminar físicamente este plato? (Solo se permite si no tiene historial en pedidos).",
            titulo="Confirmar eliminación física",
        ):
            return
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.eliminar_plato_fisico(pid),
            parent=self,
            mensaje_exito="Plato eliminado.",
        )
        self.refrescar()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento == EventoDominio.MENU_ACTUALIZADO:
            self.refrescar()
