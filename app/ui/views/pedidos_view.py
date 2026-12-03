"""Vista modular de Toma y Seguimiento de Pedidos con diseño moderno tipo POS."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EstadoItemPedido, EventoDominio, RolUsuario
from app.domain.models import Categoria, DetallePedido, Mesa, Pedido, Plato, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import (
    confirmar_accion,
    mostrar_advertencia,
    solicitar_motivo,
)
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
    render_rect_redondeado,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    ModernDropdown,
    ModernEntry,
    PillButton,
    RoundedCard,
    SectionHeader,
    StatusBadge,
)
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    PALETA,
    formatear_moneda,
    obtener_etiqueta_estado,
)


class _CantidadStepper(tk.Canvas):
    """Control compacto redondeado (- 1 +) para seleccionar cantidad de platos."""

    def __init__(self, parent: tk.Misc, *, bg: str = PALETA["superficie"]) -> None:
        super().__init__(
            parent,
            width=92,
            height=32,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._var = tk.StringVar(value="1")
        self._img_bg: Any = None

        if TIENE_PIL:
            self._img_bg = render_rect_redondeado(
                92,
                32,
                radio=8,
                fill=PALETA["superficie_alt"],
                outline=PALETA["borde"],
                outline_width=1.0,
                bg=bg,
            )
            self.create_image(0, 0, image=self._img_bg, anchor="nw")
        else:
            self.create_rectangle(1, 1, 91, 31, fill=PALETA["superficie_alt"], outline=PALETA["borde"])

        btn_menos = tk.Label(
            self,
            text="−",
            bg=PALETA["superficie_alt"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 11, "bold"),
            width=2,
            cursor="hand2",
        )
        btn_menos.bind("<Button-1>", lambda _e: self._ajustar(-1))
        btn_menos.bind("<Enter>", lambda _e: btn_menos.configure(fg=PALETA["primario"]))
        btn_menos.bind("<Leave>", lambda _e: btn_menos.configure(fg=PALETA["texto"]))
        self.create_window(15, 16, window=btn_menos, anchor="center")

        self._entry = tk.Entry(
            self,
            textvariable=self._var,
            width=3,
            justify="center",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9, "bold"),
            relief="flat",
            bd=0,
            insertbackground=PALETA["primario"],
        )
        self.create_window(46, 16, window=self._entry, anchor="center", width=34, height=24)

        btn_mas = tk.Label(
            self,
            text="+",
            bg=PALETA["superficie_alt"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 11, "bold"),
            width=2,
            cursor="hand2",
        )
        btn_mas.bind("<Button-1>", lambda _e: self._ajustar(1))
        btn_mas.bind("<Enter>", lambda _e: btn_mas.configure(fg=PALETA["primario"]))
        btn_mas.bind("<Leave>", lambda _e: btn_mas.configure(fg=PALETA["texto"]))
        self.create_window(77, 16, window=btn_mas, anchor="center")

    def _ajustar(self, delta: int) -> None:
        try:
            actual = int(self._var.get().strip())
        except ValueError:
            actual = 1
        nuevo = max(1, min(99, actual + delta))
        self._var.set(str(nuevo))

    def obtener_texto(self) -> str:
        return self._var.get().strip()

    def reiniciar(self) -> None:
        self._var.set("1")


class PedidosView(ttk.Frame):
    """Permite abrir pedidos, agregar/anular ítems, marcar entregas y pedir cuenta."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
        *,
        mesa_inicial_id: str | None = None,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._mesa_seleccionada_id: str | None = mesa_inicial_id

        self._mesas: list[Mesa] = []
        self._categorias: list[Categoria] = []
        self._platos: list[Plato] = []
        self._pedido_actual: Pedido | None = None
        self._detalles_actuales: list[DetallePedido] = []
        self._categoria_activa = "Todas"
        self._botones_cat: dict[str, tk.Label] = {}
        self._refs_img: list[Any] = []

        self._conteo_platos_var = tk.StringVar(value="")
        self._feedback_var = tk.StringVar(value="")
        self._subtotal_var = tk.StringVar(value="S/ 0.00")
        self._descuento_var = tk.StringVar(value="S/ 0.00")
        self._total_var = tk.StringVar(value="S/ 0.00")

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
            circ = render_circulo_badge(
                32, fill=fondo, bg=PALETA["superficie"]
            )
            ico = obtener_icono_outline(nombre_icono, color=color, tamano=16, grosor=1.75)
            self._refs_img.append(circ)
            c.create_image(0, 0, image=circ, anchor="nw")
            if ico is not None:
                c.create_image(16, 16, image=ico, anchor="center")
        else:
            c.create_oval(2, 2, 30, 30, fill=fondo, outline="")
        return c

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=5)
        self.columnconfigure(1, weight=6)
        self.rowconfigure(1, weight=1)

        # Cabecera principal de la vista
        header = SectionHeader(
            self,
            titulo="Toma y Seguimiento de Pedidos",
            subtitulo="Seleccione una mesa, agregue platos de la carta y gestione sus ítems",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))

        PillButton(
            header.acciones,
            texto="Actualizar",
            icono="refresh",
            variante="secondary",
            altura=34,
            radio=9,
            pad_x=14,
            bg_padre=PALETA["fondo"],
            command=self.refrescar,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel izquierdo: Mesa y Carta Disponible
        # --------------------------------------------------------------
        izq = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        izq.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        izq.body.columnconfigure(0, weight=1)
        izq.body.rowconfigure(4, weight=1)

        # Cabecera panel izquierdo
        cab_izq = tk.Frame(izq.body, bg=PALETA["superficie"])
        cab_izq.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(cab_izq, "menu").pack(side="left", padx=(0, 10))
        tk.Label(
            cab_izq,
            text="Mesa y Carta Disponible",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_izq,
            textvariable=self._conteo_platos_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        # Selector de Mesa moderno
        fila_mesa = tk.Frame(izq.body, bg=PALETA["superficie"])
        fila_mesa.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        fila_mesa.columnconfigure(1, weight=1)

        tk.Label(
            fila_mesa,
            text="Mesa",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))

        self._dropdown_mesa = ModernDropdown(
            fila_mesa,
            opciones=[],
            valor_inicial="",
            al_cambiar=self._al_cambiar_mesa,
            ancho=280,
            altura=34,
            bg_padre=PALETA["superficie"],
            icono_izq="salon",
        )
        self._dropdown_mesa.grid(row=0, column=1, sticky="ew")

        # Buscador moderno redondeado
        self._entry_buscar = ModernEntry(
            izq.body,
            placeholder="Buscar plato por nombre...",
            icono="search",
            altura=34,
            radio=9,
            bg_padre=PALETA["superficie"],
            al_escribir=lambda _txt: self._cargar_platos(),
        )
        self._entry_buscar.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        # Barra de categorías estilo pills (1 clic)
        self._barra_cats = tk.Frame(izq.body, bg=PALETA["superficie"])
        self._barra_cats.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        # Tabla de carta disponible en contenedor redondeado
        marco_platos = RoundedCard(
            izq.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_platos.grid(row=4, column=0, sticky="nsew", pady=(0, 12))
        marco_platos.body.columnconfigure(0, weight=1)
        marco_platos.body.rowconfigure(0, weight=1)

        self._tabla_platos = SortableTable(
            marco_platos.body,
            columnas=(
                ColumnaTabla("nombre", "Plato", ancho=165),
                ColumnaTabla("categoria", "Categoría", ancho=95),
                ColumnaTabla("precio", "Precio", ancho=70, anclaje="e", numerica=True),
                ColumnaTabla("stock", "Stock", ancho=52, anclaje="center", numerica=True),
            ),
            altura=10,
            al_doble_clic=lambda _pid: self._agregar_plato_seleccionado(),
        )
        self._tabla_platos.grid(row=0, column=0, sticky="nsew")
        self._tabla_platos.tree.bind(
            "<FocusIn>",
            lambda _e: marco_platos.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_platos.tree.bind(
            "<FocusOut>",
            lambda _e: marco_platos.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Divisor + barra inferior de agregar plato
        tk.Frame(izq.body, bg=PALETA["borde_suave"], height=1).grid(
            row=5, column=0, sticky="ew", pady=(0, 10)
        )

        form_add = tk.Frame(izq.body, bg=PALETA["superficie"])
        form_add.grid(row=6, column=0, sticky="ew")
        form_add.columnconfigure(1, weight=1)

        self._stepper_cant = _CantidadStepper(form_add)
        self._stepper_cant.grid(row=0, column=0, sticky="w", padx=(0, 8))

        self._entry_notas = ModernEntry(
            form_add,
            placeholder="Nota cocina (ej. sin ají)...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
            al_enter=self._agregar_plato_seleccionado,
        )
        self._entry_notas.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        self._btn_agregar = PillButton(
            form_add,
            texto="Abrir pedido y agregar",
            icono="plus",
            variante="primary",
            altura=32,
            radio=8,
            pad_x=12,
            bg_padre=PALETA["superficie"],
            command=self._agregar_plato_seleccionado,
        )
        self._btn_agregar.grid(row=0, column=2, sticky="e")

        tk.Label(
            izq.body,
            textvariable=self._feedback_var,
            bg=PALETA["superficie"],
            fg=PALETA["exito"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            anchor="w",
        ).grid(row=7, column=0, sticky="w", pady=(6, 0))

        # --------------------------------------------------------------
        # Panel derecho: Pedido Activo de la Mesa
        # --------------------------------------------------------------
        der = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        der.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        der.body.columnconfigure(0, weight=1)
        der.body.rowconfigure(2, weight=1)

        # Cabecera panel derecho
        cab_der = tk.Frame(der.body, bg=PALETA["superficie"])
        cab_der.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        cab_der.columnconfigure(1, weight=1)

        self._crear_icono_cabecera(cab_der, "pedidos").grid(
            row=0, column=0, rowspan=2, sticky="w", padx=(0, 10)
        )

        tk.Label(
            cab_der,
            text="Pedido Activo de la Mesa",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="w")

        self._lbl_info_pedido = tk.Label(
            cab_der,
            text="Seleccione una mesa para ver o iniciar un pedido.",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
            anchor="w",
        )
        self._lbl_info_pedido.grid(row=1, column=1, sticky="w", pady=(1, 0))

        self._badge_pedido = StatusBadge(
            cab_der,
            "DISPONIBLE",
            texto="Sin pedido",
            bg_padre=PALETA["superficie"],
        )
        self._badge_pedido.grid(row=0, column=2, rowspan=2, sticky="e", padx=(8, 0))

        # Observaciones del pedido
        fila_obs = tk.Frame(der.body, bg=PALETA["superficie"])
        fila_obs.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        fila_obs.columnconfigure(0, weight=1)

        self._entry_obs = ModernEntry(
            fila_obs,
            placeholder="Observaciones generales del pedido...",
            altura=34,
            radio=9,
            bg_padre=PALETA["superficie"],
        )
        self._entry_obs.grid(row=0, column=0, sticky="ew")

        if self._sesion.rol == RolUsuario.ADMIN:
            PillButton(
                fila_obs,
                texto="Guardar obs.",
                variante="secondary",
                altura=34,
                radio=9,
                pad_x=12,
                bg_padre=PALETA["superficie"],
                command=self._guardar_observaciones_pedido,
            ).grid(row=0, column=1, padx=(8, 0))

        # Tabla de detalles del pedido en contenedor redondeado
        marco_det = RoundedCard(
            der.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_det.grid(row=2, column=0, sticky="nsew", pady=(0, 12))
        marco_det.body.columnconfigure(0, weight=1)
        marco_det.body.rowconfigure(0, weight=1)

        self._tabla_detalles = SortableTable(
            marco_det.body,
            columnas=(
                ColumnaTabla("plato", "Plato", ancho=115),
                ColumnaTabla("cant", "Cant.", ancho=52, anclaje="center", numerica=True),
                ColumnaTabla("precio", "P. Unit.", ancho=68, anclaje="e", numerica=True),
                ColumnaTabla("subtotal", "Subtotal", ancho=78, anclaje="e", numerica=True),
                ColumnaTabla("estado", "Estado", ancho=80, anclaje="center"),
                ColumnaTabla("notas", "Notas", ancho=70),
            ),
            altura=10,
        )
        self._tabla_detalles.grid(row=0, column=0, sticky="nsew")
        self._tabla_detalles.tree.bind(
            "<FocusIn>",
            lambda _e: marco_det.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_detalles.tree.bind(
            "<FocusOut>",
            lambda _e: marco_det.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Resumen de totales redondeado (estilo Cart Details)
        resumen_card = RoundedCard(
            der.body,
            padding=12,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["fondo"],
            borde=PALETA["borde"],
            sombra=False,
        )
        resumen_card.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        resumen_totales = resumen_card.body
        resumen_totales.columnconfigure(2, weight=1)

        # Subtotal
        sub_blk = tk.Frame(resumen_totales, bg=PALETA["fondo"])
        sub_blk.grid(row=0, column=0, sticky="w", padx=(0, 20))
        tk.Label(
            sub_blk,
            text="Subtotal",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="w")
        tk.Label(
            sub_blk,
            textvariable=self._subtotal_var,
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 10, "bold"),
        ).pack(anchor="w")

        # Descuento
        desc_blk = tk.Frame(resumen_totales, bg=PALETA["fondo"])
        desc_blk.grid(row=0, column=1, sticky="w")
        tk.Label(
            desc_blk,
            text="Descuento",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="w")
        tk.Label(
            desc_blk,
            textvariable=self._descuento_var,
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 10, "bold"),
        ).pack(anchor="w")

        # Total destacado a la derecha
        tot_blk = tk.Frame(resumen_totales, bg=PALETA["fondo"])
        tot_blk.grid(row=0, column=2, sticky="e")
        tk.Label(
            tot_blk,
            text="Total a pagar",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="e")
        tk.Label(
            tot_blk,
            textvariable=self._total_var,
            bg=PALETA["fondo"],
            fg=PALETA["primario"],
            font=(FAMILIA_DISPLAY, 15, "bold"),
        ).pack(anchor="e")

        # Acciones principales de ítems y cuenta
        acciones_item = tk.Frame(der.body, bg=PALETA["superficie"])
        acciones_item.grid(row=4, column=0, sticky="ew")

        PillButton(
            acciones_item,
            texto="Marcar entregado",
            icono="check_circle",
            variante="success",
            altura=32,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._marcar_item_entregado,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            acciones_item,
            texto="Anular ítem",
            icono="trash",
            variante="danger_soft",
            altura=32,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._anular_item_seleccionado,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            acciones_item,
            texto="Solicitar cuenta",
            icono="receipt",
            variante="warning",
            altura=32,
            radio=8,
            pad_x=12,
            bg_padre=PALETA["superficie"],
            command=self._solicitar_cuenta_mesa,
        ).pack(side="right")

        # Acciones administrativas (solo ADMIN)
        if self._sesion.rol == RolUsuario.ADMIN:
            tk.Frame(der.body, bg=PALETA["borde_suave"], height=1).grid(
                row=5, column=0, sticky="ew", pady=(10, 8)
            )
            acciones_admin = tk.Frame(der.body, bg=PALETA["superficie"])
            acciones_admin.grid(row=6, column=0, sticky="ew")

            PillButton(
                acciones_admin,
                texto="Anular pedido completo",
                icono="trash",
                variante="danger_soft",
                altura=30,
                radio=8,
                pad_x=10,
                bg_padre=PALETA["superficie"],
                command=self._anular_pedido_completo,
            ).pack(side="left", padx=(0, 8))

            PillButton(
                acciones_admin,
                texto="Descartar borrador",
                variante="secondary",
                altura=30,
                radio=8,
                pad_x=10,
                bg_padre=PALETA["superficie"],
                command=self._descartar_borrador,
            ).pack(side="left")

    # ------------------------------------------------------------------
    # Carga de datos y pills de categoría
    # ------------------------------------------------------------------

    def refrescar(self) -> None:
        self._cargar_mesas()
        self._cargar_categorias()
        self._cargar_platos()
        self._cargar_pedido_mesa()

    def _cargar_mesas(self) -> None:
        mesas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.listar_mesas(solo_activas=True),
            parent=self,
        )
        if mesas is None:
            return
        self._mesas = mesas
        opciones = [
            (
                m.id,
                f"Mesa {m.numero} — {m.ubicacion} ({obtener_etiqueta_estado(m.estado.value)})",
            )
            for m in self._mesas
        ]

        if not self._mesas:
            self._mesa_seleccionada_id = None
            self._dropdown_mesa.actualizar_opciones([], "")
            return

        ids_validos = {m.id for m in self._mesas}
        if self._mesa_seleccionada_id not in ids_validos:
            self._mesa_seleccionada_id = self._mesas[0].id

        self._dropdown_mesa.actualizar_opciones(opciones, self._mesa_seleccionada_id)

    def _cargar_categorias(self) -> None:
        categorias = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_categorias(solo_activas=True),
            parent=self,
        )
        if categorias is None:
            return
        self._categorias = categorias
        nombres = ["Todas", *(c.nombre for c in self._categorias)]
        if self._categoria_activa not in nombres:
            self._categoria_activa = "Todas"
        self._renderizar_pills_categoria(nombres)

    def _renderizar_pills_categoria(self, nombres: list[str]) -> None:
        for hijo in self._barra_cats.winfo_children():
            hijo.destroy()
        self._botones_cat.clear()

        for nombre in nombres:
            es_activa = nombre == self._categoria_activa
            pill = PillButton(
                self._barra_cats,
                texto=nombre,
                variante="primary_soft" if es_activa else "secondary",
                altura=27,
                radio=13,
                pad_x=11,
                bg_padre=PALETA["superficie"],
                command=lambda n=nombre: self._seleccionar_categoria(n),
            )
            pill.pack(side="left", padx=(0, 6))
            self._botones_cat[nombre] = pill  # type: ignore[assignment]

    def _seleccionar_categoria(self, nombre: str) -> None:
        if nombre == self._categoria_activa:
            return
        self._categoria_activa = nombre
        self._renderizar_pills_categoria(list(self._botones_cat.keys()))
        self._cargar_platos()

    def _cargar_platos(self) -> None:
        categoria_id = None
        if self._categoria_activa != "Todas":
            for cat in self._categorias:
                if cat.nombre == self._categoria_activa:
                    categoria_id = cat.id
                    break

        busqueda = self._entry_buscar.obtener_valor().strip() or None
        platos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_platos(
                categoria_id=categoria_id,
                solo_activos=True,
                solo_disponibles=True,
                busqueda=busqueda,
            ),
            parent=self,
        )
        if platos is None:
            return
        self._platos = platos
        total = len(platos)
        self._conteo_platos_var.set("1 plato" if total == 1 else f"{total} platos")
        filas = [
            (
                p.id,
                (
                    p.nombre,
                    p.categoria_nombre,
                    formatear_moneda(p.precio),
                    "∞" if p.stock is None else str(p.stock),
                ),
            )
            for p in platos
        ]
        self._tabla_platos.cargar_filas(filas)

    def _obtener_mesa_actual(self) -> Mesa | None:
        for mesa in self._mesas:
            if mesa.id == self._mesa_seleccionada_id:
                return mesa
        return None

    def _al_cambiar_mesa(self, mesa_id: str) -> None:
        self._mesa_seleccionada_id = mesa_id
        self._cargar_pedido_mesa()

    def _cargar_pedido_mesa(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            self._pedido_actual = None
            self._detalles_actuales = []
            self._tabla_detalles.limpiar()
            self._lbl_info_pedido.configure(text="No hay mesas activas registradas.")
            self._badge_pedido.actualizar_estado("INACTIVO", texto="Sin mesa")
            self._subtotal_var.set("S/ 0.00")
            self._descuento_var.set("S/ 0.00")
            self._total_var.set("S/ 0.00")
            return

        resultado = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.obtener_pedido_activo_por_mesa(
                mesa.id
            ),
            parent=self,
        )
        if resultado is None:
            self._pedido_actual = None
            self._detalles_actuales = []
            self._tabla_detalles.limpiar()
            self._entry_obs.establecer_valor("")
            self._btn_agregar.establecer_texto("Abrir pedido y agregar")
            self._lbl_info_pedido.configure(
                text=f"Mesa {mesa.numero} libre — Seleccione un plato para iniciar."
            )
            self._badge_pedido.actualizar_estado(mesa.estado.value)
            self._subtotal_var.set("S/ 0.00")
            self._descuento_var.set("S/ 0.00")
            self._total_var.set("S/ 0.00")
            return

        pedido, detalles = resultado
        self._pedido_actual = pedido
        self._detalles_actuales = detalles
        self._entry_obs.establecer_valor(pedido.observaciones)
        self._btn_agregar.establecer_texto("Agregar ítem")
        self._lbl_info_pedido.configure(
            text=f"Mesa {pedido.mesa_numero}  •  Mozo: {pedido.mozo_nombre_mostrar}"
        )
        self._badge_pedido.actualizar_estado(pedido.estado.value)
        self._subtotal_var.set(formatear_moneda(pedido.subtotal))
        self._descuento_var.set(formatear_moneda(pedido.descuento))
        self._total_var.set(formatear_moneda(pedido.total))

        filas = []
        for det in detalles:
            tags: tuple[str, ...] = ()
            if det.estado == EstadoItemPedido.ANULADO:
                tags = ("anulado",)
            elif det.estado == EstadoItemPedido.LISTO:
                tags = ("listo",)
            elif det.estado == EstadoItemPedido.EN_PREPARACION:
                tags = ("preparacion",)
            filas.append(
                (
                    det.id,
                    (
                        det.plato_nombre,
                        det.cantidad,
                        formatear_moneda(det.precio_unitario),
                        formatear_moneda(det.subtotal),
                        obtener_etiqueta_estado(det.estado.value),
                        det.notas_cocina,
                    ),
                    tags,
                )
            )
        self._tabla_detalles.cargar_filas(filas)

    # ------------------------------------------------------------------
    # Acciones de negocio
    # ------------------------------------------------------------------

    def _agregar_plato_seleccionado(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            mostrar_advertencia(self, "Seleccione una mesa primero.")
            return

        plato_id = self._tabla_platos.obtener_id_seleccionado()
        if plato_id is None:
            mostrar_advertencia(self, "Seleccione un plato de la carta.")
            return

        try:
            cantidad = int(self._stepper_cant.obtener_texto())
            if cantidad <= 0:
                raise ValueError
        except ValueError:
            mostrar_advertencia(self, "La cantidad debe ser un número entero mayor a cero.")
            return

        notas = self._entry_notas.obtener_valor().strip()
        observaciones = self._entry_obs.obtener_valor().strip()

        if self._pedido_actual is None:
            res = self._controller.ejecutar_servicio(
                lambda: self._controller.servicios.pedidos.crear_pedido(
                    mesa_id=mesa.id,
                    items=[(plato_id, cantidad, notas)],
                    observaciones=observaciones,
                    mesa_version_esperada=mesa.version,
                ),
                parent=self,
                al_conflicto_concurrencia=self.refrescar,
            )
        else:
            pedido = self._pedido_actual
            res = self._controller.ejecutar_servicio(
                lambda: self._controller.servicios.pedidos.agregar_item(
                    pedido_id=pedido.id,
                    plato_id=plato_id,
                    cantidad=cantidad,
                    notas_cocina=notas,
                    pedido_version_esperada=pedido.version,
                ),
                parent=self,
                al_conflicto_concurrencia=self.refrescar,
            )

        if res is not None:
            plato_obj = next((p for p in self._platos if p.id == plato_id), None)
            nombre_plato = plato_obj.nombre if plato_obj else "ítem"
            self._feedback_var.set(
                f"✓ Agregado {cantidad}x {nombre_plato} a la Mesa {mesa.numero}."
            )
            self._stepper_cant.reiniciar()
            self._entry_notas.establecer_valor("")
            self.refrescar()

    def _guardar_observaciones_pedido(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(
                self,
                "Las observaciones se guardarán automáticamente al abrir el pedido con el primer plato.",
            )
            return
        pedido = self._pedido_actual
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.actualizar_observaciones_y_descuento(
                pedido.id,
                observaciones=self._entry_obs.obtener_valor().strip(),
                descuento=pedido.descuento,
                pedido_version_esperada=pedido.version,
            ),
            parent=self,
            mensaje_exito="Observaciones del pedido actualizadas.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _marcar_item_entregado(self) -> None:
        detalle_id = self._tabla_detalles.obtener_id_seleccionado()
        if detalle_id is None:
            mostrar_advertencia(self, "Seleccione un ítem del detalle del pedido.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.marcar_item_entregado(detalle_id),
            parent=self,
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _anular_item_seleccionado(self) -> None:
        detalle_id = self._tabla_detalles.obtener_id_seleccionado()
        if detalle_id is None:
            mostrar_advertencia(self, "Seleccione el ítem que desea anular.")
            return
        if not confirmar_accion(
            self,
            "¿Confirma que desea anular el ítem seleccionado? El stock se restituirá automáticamente.",
            titulo="Confirmar anulación de ítem",
        ):
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.anular_item(detalle_id),
            parent=self,
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _solicitar_cuenta_mesa(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.solicitar_cuenta(
                mesa.id, version_esperada=mesa.version
            ),
            parent=self,
            mensaje_exito=f"Cuenta solicitada para la Mesa {mesa.numero}.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _anular_pedido_completo(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(self, "No hay un pedido activo en la mesa seleccionada.")
            return
        motivo = solicitar_motivo(
            self,
            titulo="Anular pedido",
            etiqueta="Ingrese el motivo obligatorio para anular el pedido completo:",
        )
        if not motivo:
            return
        pedido = self._pedido_actual
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.anular_pedido(
                pedido.id,
                motivo=motivo,
                pedido_version_esperada=pedido.version,
            ),
            parent=self,
            mensaje_exito="Pedido anulado y mesa liberada.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _descartar_borrador(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(self, "No hay un pedido activo en la mesa seleccionada.")
            return
        if not confirmar_accion(
            self,
            "Esta acción eliminará físicamente el pedido borrador y sus ítems "
            "(solo permitido si ningún ítem entró a cocina). ¿Desea continuar?",
            titulo="Descartar borrador",
        ):
            return
        pedido_id = self._pedido_actual.id
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.descartar_pedido_borrador_en_cascada(
                pedido_id
            ),
            parent=self,
            mensaje_exito="Pedido borrador descartado",
            al_conflicto_concurrencia=self.refrescar,
        )
        self.refrescar()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (
            EventoDominio.MESA_ACTUALIZADA,
            EventoDominio.PEDIDO_ACTUALIZADO,
            EventoDominio.MENU_ACTUALIZADO,
            EventoDominio.PAGO_REGISTRADO,
        ):
            self.refrescar()
