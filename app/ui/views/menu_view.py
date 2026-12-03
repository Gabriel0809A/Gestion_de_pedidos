"""Vista modular exclusiva de Menú y Catálogo (solo rol ADMIN) con diseño moderno."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio
from app.domain.models import Categoria, Plato, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion, mostrar_advertencia
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    ModernDropdown,
    ModernEntry,
    PillButton,
    RoundedCard,
    SectionHeader,
)
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    PALETA,
    formatear_moneda,
)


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
        self._plato_cat_actual = ""
        self._plato_disp_var = tk.BooleanVar(value=True)
        self._conteo_cats_var = tk.StringVar(value="")
        self._conteo_platos_var = tk.StringVar(value="")
        self._refs_img: list[Any] = []

        self._construir_ui()
        self.refrescar()

    def _crear_icono_cabecera(
        self,
        parent: tk.Misc,
        nombre_icono: str,
        *,
        color: str = PALETA["primario"],
        fondo: str = PALETA["primario_suave"],
    ) -> tk.Canvas:
        c = tk.Canvas(
            parent,
            width=32,
            height=32,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        if TIENE_PIL:
            circ = render_circulo_badge(32, fill=fondo, bg=PALETA["superficie"])
            ico = obtener_icono_outline(nombre_icono, color=color, tamano=16, grosor=1.75)
            self._refs_img.append(circ)
            c.create_image(0, 0, image=circ, anchor="nw")
            if ico is not None:
                c.create_image(16, 16, image=ico, anchor="center")
        else:
            c.create_oval(2, 2, 30, 30, fill=fondo, outline="")
        return c

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=4)
        self.columnconfigure(1, weight=6)
        self.rowconfigure(1, weight=1)

        # Cabecera principal
        header = SectionHeader(
            self,
            titulo="Menú y Catálogo",
            subtitulo="Administre categorías, platos, precios, disponibilidad y stock de la carta",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))

        PillButton(
            header.acciones,
            texto="Actualizar menú",
            icono="refresh",
            variante="secondary",
            altura=34,
            radio=9,
            pad_x=14,
            bg_padre=PALETA["fondo"],
            command=self.refrescar,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel izquierdo: Categorías
        # --------------------------------------------------------------
        card_cat = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_cat.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        card_cat.body.columnconfigure(0, weight=1)
        card_cat.body.rowconfigure(1, weight=1)

        cab_cat = tk.Frame(card_cat.body, bg=PALETA["superficie"])
        cab_cat.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(cab_cat, "menu").pack(side="left", padx=(0, 10))
        tk.Label(
            cab_cat,
            text="Categorías",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")
        tk.Label(
            cab_cat,
            textvariable=self._conteo_cats_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_cat = RoundedCard(
            card_cat.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_cat.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        marco_cat.body.columnconfigure(0, weight=1)
        marco_cat.body.rowconfigure(0, weight=1)

        self._tabla_cat = SortableTable(
            marco_cat.body,
            columnas=(
                ColumnaTabla("orden", "#", ancho=38, anclaje="center", numerica=True),
                ColumnaTabla("nombre", "Nombre", ancho=150),
                ColumnaTabla("activo", "Estado", ancho=75, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_categoria,
        )
        self._tabla_cat.grid(row=0, column=0, sticky="nsew")
        self._tabla_cat.tree.bind(
            "<FocusIn>",
            lambda _e: marco_cat.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_cat.tree.bind(
            "<FocusOut>",
            lambda _e: marco_cat.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Divisor + formulario de categoría
        tk.Frame(card_cat.body, bg=PALETA["borde_suave"], height=1).grid(
            row=2, column=0, sticky="ew", pady=(0, 10)
        )

        form_cat = tk.Frame(card_cat.body, bg=PALETA["superficie"])
        form_cat.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        form_cat.columnconfigure(0, weight=3)
        form_cat.columnconfigure(1, weight=1)

        # Fila 1: Nombre + Orden
        blk_cnom = tk.Frame(form_cat, bg=PALETA["superficie"])
        blk_cnom.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))
        tk.Label(
            blk_cnom,
            text="Nombre",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_cat_nombre = ModernEntry(
            blk_cnom,
            placeholder="Ej. Entradas",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_cat_nombre.pack(fill="x")

        blk_cord = tk.Frame(form_cat, bg=PALETA["superficie"])
        blk_cord.grid(row=0, column=1, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_cord,
            text="Orden",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_cat_orden = ModernEntry(
            blk_cord,
            placeholder="1",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_cat_orden.configure(width=76)
        self._entry_cat_orden.establecer_valor("1")
        self._entry_cat_orden.pack(fill="x")

        # Fila 2: Descripción
        blk_cdesc = tk.Frame(form_cat, bg=PALETA["superficie"])
        blk_cdesc.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Label(
            blk_cdesc,
            text="Descripción",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_cat_desc = ModernEntry(
            blk_cdesc,
            placeholder="Descripción breve de la categoría...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_cat_desc.pack(fill="x")

        # Botones de categoría
        btns_cat = tk.Frame(card_cat.body, bg=PALETA["superficie"])
        btns_cat.grid(row=4, column=0, sticky="ew")

        PillButton(
            btns_cat,
            texto="Nueva",
            icono="plus",
            variante="primary",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._crear_categoria,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_cat,
            texto="Guardar",
            variante="secondary",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._guardar_categoria,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_cat,
            texto="Act/Desact",
            variante="warning",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._toggle_categoria,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_cat,
            texto="Borrar",
            icono="trash",
            variante="danger_soft",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._eliminar_categoria,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel derecho: Platos de la carta
        # --------------------------------------------------------------
        card_plato = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_plato.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        card_plato.body.columnconfigure(0, weight=1)
        card_plato.body.rowconfigure(1, weight=1)

        cab_plato = tk.Frame(card_plato.body, bg=PALETA["superficie"])
        cab_plato.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(
            cab_plato,
            "cocina",
            color=PALETA["advertencia"],
            fondo=PALETA["advertencia_suave"],
        ).pack(side="left", padx=(0, 10))

        tk.Label(
            cab_plato,
            text="Platos de la carta",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_plato,
            textvariable=self._conteo_platos_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_platos = RoundedCard(
            card_plato.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_platos.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        marco_platos.body.columnconfigure(0, weight=1)
        marco_platos.body.rowconfigure(0, weight=1)

        self._tabla_platos_admin = SortableTable(
            marco_platos.body,
            columnas=(
                ColumnaTabla("nombre", "Plato", ancho=140),
                ColumnaTabla("categoria", "Categoría", ancho=90),
                ColumnaTabla("precio", "Precio", ancho=66, anclaje="e", numerica=True),
                ColumnaTabla("stock", "Stock", ancho=48, anclaje="center", numerica=True),
                ColumnaTabla("estado", "Disp./Act.", ancho=82, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_plato,
        )
        self._tabla_platos_admin.grid(row=0, column=0, sticky="nsew")
        self._tabla_platos_admin.tree.bind(
            "<FocusIn>",
            lambda _e: marco_platos.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_platos_admin.tree.bind(
            "<FocusOut>",
            lambda _e: marco_platos.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Divisor + formulario de plato
        tk.Frame(card_plato.body, bg=PALETA["borde_suave"], height=1).grid(
            row=2, column=0, sticky="ew", pady=(0, 10)
        )

        form_plato = tk.Frame(card_plato.body, bg=PALETA["superficie"])
        form_plato.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        form_plato.columnconfigure(0, weight=1)
        form_plato.columnconfigure(1, weight=1)

        # Fila 1: Categoría + Nombre
        blk_pcat = tk.Frame(form_plato, bg=PALETA["superficie"])
        blk_pcat.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))
        tk.Label(
            blk_pcat,
            text="Categoría",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._dropdown_plato_cat = ModernDropdown(
            blk_pcat,
            opciones=[],
            valor_inicial="",
            al_cambiar=self._al_cambiar_cat_plato,
            ancho=180,
            altura=32,
            bg_padre=PALETA["superficie"],
            icono_izq="menu",
        )
        self._dropdown_plato_cat.pack(fill="x")

        blk_pnom = tk.Frame(form_plato, bg=PALETA["superficie"])
        blk_pnom.grid(row=0, column=1, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_pnom,
            text="Nombre del plato",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_plato_nombre = ModernEntry(
            blk_pnom,
            placeholder="Ej. Lomo Saltado",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_plato_nombre.pack(fill="x")

        # Fila 2: Descripción
        blk_pdesc = tk.Frame(form_plato, bg=PALETA["superficie"])
        blk_pdesc.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_pdesc,
            text="Descripción",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_plato_desc = ModernEntry(
            blk_pdesc,
            placeholder="Descripción del plato...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_plato_desc.pack(fill="x")

        # Fila 3: Precio + Stock + Disponible
        fila_num = tk.Frame(form_plato, bg=PALETA["superficie"])
        fila_num.grid(row=2, column=0, columnspan=2, sticky="ew")
        fila_num.columnconfigure(0, weight=1)
        fila_num.columnconfigure(1, weight=1)

        blk_prec = tk.Frame(fila_num, bg=PALETA["superficie"])
        blk_prec.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tk.Label(
            blk_prec,
            text="Precio (S/)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_plato_precio = ModernEntry(
            blk_prec,
            placeholder="0.00",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_plato_precio.establecer_valor("0.00")
        self._entry_plato_precio.pack(fill="x")

        blk_stk = tk.Frame(fila_num, bg=PALETA["superficie"])
        blk_stk.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        tk.Label(
            blk_stk,
            text="Stock (vacío = ∞)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_plato_stock = ModernEntry(
            blk_stk,
            placeholder="Ilimitado",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_plato_stock.pack(fill="x")

        chk_wrap = tk.Frame(fila_num, bg=PALETA["superficie"])
        chk_wrap.grid(row=0, column=2, sticky="s", pady=(0, 4))
        ttk.Checkbutton(
            chk_wrap,
            text="Disponible",
            variable=self._plato_disp_var,
        ).pack(anchor="w")

        # Botones de plato
        btns_plato = tk.Frame(card_plato.body, bg=PALETA["superficie"])
        btns_plato.grid(row=4, column=0, sticky="ew")

        PillButton(
            btns_plato,
            texto="Nuevo plato",
            icono="plus",
            variante="primary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._crear_plato,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_plato,
            texto="Guardar cambios",
            variante="secondary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._guardar_plato,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_plato,
            texto="Act/Desact",
            variante="warning",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._toggle_plato,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_plato,
            texto="Eliminar",
            icono="trash",
            variante="danger_soft",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._eliminar_plato,
        ).pack(side="right")

    def _al_cambiar_cat_plato(self, nombre_cat: str) -> None:
        self._plato_cat_actual = nombre_cat

    def refrescar(self) -> None:
        cats = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_categorias(solo_activas=None),
            parent=self,
        )
        if cats is not None:
            self._categorias = cats
            total_c = len(cats)
            self._conteo_cats_var.set("1 categoría" if total_c == 1 else f"{total_c} categorías")
            self._tabla_cat.cargar_filas(
                [
                    (c.id, (c.orden_visual, c.nombre, "Activa" if c.activo else "Inactiva"))
                    for c in cats
                ]
            )
            opciones_cat = [(c.nombre, c.nombre) for c in cats]
            nombres_cat = [c.nombre for c in cats]
            if nombres_cat and self._plato_cat_actual not in nombres_cat:
                self._plato_cat_actual = nombres_cat[0]
            self._dropdown_plato_cat.actualizar_opciones(opciones_cat, self._plato_cat_actual)

        platos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_platos(solo_activos=None),
            parent=self,
        )
        if platos is not None:
            self._platos = {p.id: p for p in platos}
            total_p = len(platos)
            self._conteo_platos_var.set("1 plato" if total_p == 1 else f"{total_p} platos")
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
                self._entry_cat_nombre.establecer_valor(cat.nombre)
                self._entry_cat_desc.establecer_valor(cat.descripcion)
                self._entry_cat_orden.establecer_valor(str(cat.orden_visual))
                break

    def _crear_categoria(self) -> None:
        try:
            orden = int(self._entry_cat_orden.obtener_valor().strip() or 0)
        except ValueError:
            mostrar_advertencia(self, "El orden visual debe ser un número entero.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.crear_categoria(
                nombre=self._entry_cat_nombre.obtener_valor(),
                descripcion=self._entry_cat_desc.obtener_valor(),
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
            orden = int(self._entry_cat_orden.obtener_valor().strip() or 0)
        except ValueError:
            mostrar_advertencia(self, "El orden visual debe ser un número entero.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.actualizar_categoria(
                cid,
                nombre=self._entry_cat_nombre.obtener_valor(),
                descripcion=self._entry_cat_desc.obtener_valor(),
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
        self._plato_cat_actual = p.categoria_nombre
        self._dropdown_plato_cat.actualizar_opciones(
            [(c.nombre, c.nombre) for c in self._categorias],
            self._plato_cat_actual,
        )
        self._entry_plato_nombre.establecer_valor(p.nombre)
        self._entry_plato_desc.establecer_valor(p.descripcion)
        self._entry_plato_precio.establecer_valor(f"{p.precio:.2f}")
        self._entry_plato_stock.establecer_valor("" if p.stock is None else str(p.stock))
        self._plato_disp_var.set(p.disponible)

    def _leer_campos_plato(self) -> tuple[str, str, str, float, int | None, bool] | None:
        cat_nombre = self._plato_cat_actual
        cat = next((c for c in self._categorias if c.nombre == cat_nombre), None)
        if cat is None:
            mostrar_advertencia(self, "Seleccione una categoría válida.")
            return None
        try:
            precio = float(self._entry_plato_precio.obtener_valor().strip())
        except ValueError:
            mostrar_advertencia(self, "Ingrese un precio numérico válido.")
            return None
        stock_txt = self._entry_plato_stock.obtener_valor().strip()
        stock: int | None = None
        if stock_txt:
            try:
                stock = int(stock_txt)
            except ValueError:
                mostrar_advertencia(self, "El stock debe ser un entero o quedar vacío.")
                return None
        return (
            cat.id,
            self._entry_plato_nombre.obtener_valor(),
            self._entry_plato_desc.obtener_valor(),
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
