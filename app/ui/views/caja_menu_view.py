"""Vista modular de Caja, Menú, Administración (Mesas/Usuarios) y Auditoría."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, MetodoPago, RolUsuario
from app.domain.models import Categoria, Mesa, Pedido, Plato, SesionActiva, Usuario
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion, mostrar_advertencia
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, KPIStatCard, SectionHeader
from app.ui.theme import ESPACIADO, PALETA, formatear_moneda, obtener_etiqueta_estado


class CajaMenuView(ttk.Frame):
    """Panel administrativo con pestañas de Caja, Menú, Mesas/Usuarios y Auditoría."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
        *,
        pedido_inicial_id: str | None = None,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._pedido_inicial_id = pedido_inicial_id

        self._cuentas: dict[str, Pedido] = {}
        self._categorias: list[Categoria] = []
        self._platos: dict[str, Plato] = {}
        self._mesas: dict[str, Mesa] = {}
        self._usuarios: dict[str, Usuario] = {}

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = SectionHeader(
            self,
            titulo="Caja, Menú y Administración",
            subtitulo="Cobro de cuentas, gestión de carta, mesas, usuarios y auditoría",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Actualizar todo",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        self._notebook = ttk.Notebook(self)
        self._notebook.grid(row=1, column=0, sticky="nsew")

        self._tab_caja = ttk.Frame(self._notebook, style="Fondo.TFrame", padding=ESPACIADO["md"])
        self._tab_menu = ttk.Frame(self._notebook, style="Fondo.TFrame", padding=ESPACIADO["md"])
        self._tab_admin = ttk.Frame(self._notebook, style="Fondo.TFrame", padding=ESPACIADO["md"])
        self._tab_auditoria = ttk.Frame(
            self._notebook, style="Fondo.TFrame", padding=ESPACIADO["md"]
        )

        self._notebook.add(self._tab_caja, text="Caja y Cobros")
        self._notebook.add(self._tab_menu, text="Menú y Catálogo")
        self._notebook.add(self._tab_admin, text="Mesas y Usuarios")
        self._notebook.add(self._tab_auditoria, text="Auditoría")

        self._construir_tab_caja()
        self._construir_tab_menu()
        self._construir_tab_admin()
        self._construir_tab_auditoria()

    # ==================================================================
    # Pestaña 1: Caja y Cobros
    # ==================================================================

    def _construir_tab_caja(self) -> None:
        tab = self._tab_caja
        tab.columnconfigure(0, weight=3)
        tab.columnconfigure(1, weight=2)
        tab.rowconfigure(1, weight=1)
        tab.rowconfigure(2, weight=1)

        kpis = ttk.Frame(tab, style="Fondo.TFrame")
        kpis.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        kpis.columnconfigure(0, weight=1)
        kpis.columnconfigure(1, weight=1)

        self._kpi_recaudado = KPIStatCard(
            kpis, etiqueta="Total recaudado", valor="S/ 0.00", acento=PALETA["exito"]
        )
        self._kpi_recaudado.grid(row=0, column=0, sticky="ew", padx=(0, ESPACIADO["sm"]))

        self._kpi_pagos = KPIStatCard(
            kpis, etiqueta="Pagos registrados", valor="0", acento=PALETA["primario"]
        )
        self._kpi_pagos.grid(row=0, column=1, sticky="ew", padx=(ESPACIADO["sm"], 0))

        # Cuentas pendientes
        card_pend = CardFrame(tab, titulo="Cuentas pendientes de cobro")
        card_pend.grid(
            row=1, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]), pady=(0, ESPACIADO["sm"])
        )
        card_pend.body.columnconfigure(0, weight=1)
        card_pend.body.rowconfigure(1, weight=1)

        self._tabla_cuentas = SortableTable(
            card_pend.body,
            columnas=(
                ColumnaTabla("mesa", "Mesa", ancho=65, anclaje="center", numerica=True),
                ColumnaTabla("mozo", "Mozo", ancho=140),
                ColumnaTabla("estado", "Estado", ancho=110, anclaje="center"),
                ColumnaTabla("subtotal", "Subtotal", ancho=85, anclaje="e", numerica=True),
                ColumnaTabla("total", "Total", ancho=85, anclaje="e", numerica=True),
            ),
            altura=7,
            al_seleccionar=self._al_seleccionar_cuenta,
        )
        self._tabla_cuentas.grid(row=1, column=0, sticky="nsew")

        # Formulario de cobro
        card_cobro = CardFrame(tab, titulo="Procesar pago")
        card_cobro.grid(
            row=1, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0), pady=(0, ESPACIADO["sm"])
        )
        card_cobro.body.columnconfigure(1, weight=1)

        self._lbl_cuenta_sel = ttk.Label(
            card_cobro.body,
            text="Seleccione una cuenta pendiente.",
            style="CardBold.TLabel",
        )
        self._lbl_cuenta_sel.grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, ESPACIADO["sm"])
        )

        self._caja_descuento_var = tk.StringVar(value="0.00")
        self._caja_metodo_var = tk.StringVar(value=MetodoPago.EFECTIVO.value)
        self._caja_recibido_var = tk.StringVar(value="0.00")
        self._caja_vuelto_var = tk.StringVar(value="S/ 0.00")

        ttk.Label(card_cobro.body, text="Descuento:", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=3
        )
        entry_desc = ttk.Entry(card_cobro.body, textvariable=self._caja_descuento_var)
        entry_desc.grid(row=2, column=1, sticky="ew", pady=3)
        entry_desc.bind("<KeyRelease>", lambda _e: self._recalcular_vuelto())

        ttk.Label(card_cobro.body, text="Método de pago:", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", pady=3
        )
        ttk.Combobox(
            card_cobro.body,
            textvariable=self._caja_metodo_var,
            state="readonly",
            values=tuple(m.value for m in MetodoPago),
        ).grid(row=3, column=1, sticky="ew", pady=3)

        ttk.Label(card_cobro.body, text="Monto recibido:", style="Card.TLabel").grid(
            row=4, column=0, sticky="w", pady=3
        )
        entry_rec = ttk.Entry(card_cobro.body, textvariable=self._caja_recibido_var)
        entry_rec.grid(row=4, column=1, sticky="ew", pady=3)
        entry_rec.bind("<KeyRelease>", lambda _e: self._recalcular_vuelto())

        ttk.Label(card_cobro.body, text="Vuelto estimado:", style="CardBold.TLabel").grid(
            row=5, column=0, sticky="w", pady=6
        )
        ttk.Label(
            card_cobro.body,
            textvariable=self._caja_vuelto_var,
            style="CardSubtitulo.TLabel",
            foreground=PALETA["exito"],
        ).grid(row=5, column=1, sticky="e", pady=6)

        ttk.Button(
            card_cobro.body,
            text="Confirmar cobro y liberar mesa",
            style="Success.TButton",
            command=self._procesar_cobro,
        ).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))

        # Historial de pagos recientes
        card_hist = CardFrame(tab, titulo="Pagos registrados")
        card_hist.grid(row=2, column=0, columnspan=2, sticky="nsew")
        card_hist.body.columnconfigure(0, weight=1)
        card_hist.body.rowconfigure(1, weight=1)

        self._tabla_pagos = SortableTable(
            card_hist.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=150),
                ColumnaTabla("mesa", "Mesa", ancho=65, anclaje="center", numerica=True),
                ColumnaTabla("cajero", "Cajero", ancho=150),
                ColumnaTabla("metodo", "Método", ancho=115, anclaje="center"),
                ColumnaTabla("total", "Total", ancho=90, anclaje="e", numerica=True),
                ColumnaTabla("recibido", "Recibido", ancho=90, anclaje="e", numerica=True),
                ColumnaTabla("vuelto", "Vuelto", ancho=85, anclaje="e", numerica=True),
            ),
            altura=6,
        )
        self._tabla_pagos.grid(row=1, column=0, sticky="nsew")

    def _refrescar_caja(self) -> None:
        cuentas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.caja.listar_cuentas_pendientes(),
            parent=self,
        )
        if cuentas is not None:
            self._cuentas = {p.id: p for p in cuentas}
            self._tabla_cuentas.cargar_filas(
                [
                    (
                        p.id,
                        (
                            p.mesa_numero,
                            p.mozo_nombre_mostrar,
                            obtener_etiqueta_estado(p.estado.value),
                            formatear_moneda(p.subtotal),
                            formatear_moneda(p.total),
                        ),
                    )
                    for p in cuentas
                ]
            )
            if self._pedido_inicial_id and self._tabla_cuentas.tree.exists(
                self._pedido_inicial_id
            ):
                self._tabla_cuentas.tree.selection_set(self._pedido_inicial_id)
                self._al_seleccionar_cuenta(self._pedido_inicial_id)
                self._pedido_inicial_id = None

        resumen = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.caja.obtener_resumen_caja(),
            parent=self,
        )
        if resumen is not None:
            self._kpi_recaudado.actualizar_valor(formatear_moneda(resumen.total_recaudado))
            self._kpi_pagos.actualizar_valor(str(resumen.cantidad_total_pagos))

        pagos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.caja.listar_pagos(),
            parent=self,
        )
        if pagos is not None:
            self._tabla_pagos.cargar_filas(
                [
                    (
                        pg.id,
                        (
                            pg.pagado_en.replace("T", " ")[:19],
                            pg.mesa_numero,
                            pg.cajero_nombre_mostrar,
                            pg.metodo_pago.value,
                            formatear_moneda(pg.monto_total),
                            formatear_moneda(pg.monto_recibido),
                            formatear_moneda(pg.vuelto),
                        ),
                    )
                    for pg in pagos
                ]
            )

    def _al_seleccionar_cuenta(self, pedido_id: str | None) -> None:
        if pedido_id is None or pedido_id not in self._cuentas:
            self._lbl_cuenta_sel.configure(text="Seleccione una cuenta pendiente.")
            return
        pedido = self._cuentas[pedido_id]
        self._lbl_cuenta_sel.configure(
            text=(
                f"Mesa {pedido.mesa_numero}  •  "
                f"Subtotal: {formatear_moneda(pedido.subtotal)}"
            )
        )
        self._caja_descuento_var.set(f"{pedido.descuento:.2f}")
        self._caja_recibido_var.set(f"{pedido.total:.2f}")
        self._recalcular_vuelto()

    def _recalcular_vuelto(self) -> None:
        pid = self._tabla_cuentas.obtener_id_seleccionado()
        if pid is None or pid not in self._cuentas:
            self._caja_vuelto_var.set("S/ 0.00")
            return
        pedido = self._cuentas[pid]
        try:
            desc = max(float(self._caja_descuento_var.get().strip() or 0), 0.0)
            rec = float(self._caja_recibido_var.get().strip() or 0)
        except ValueError:
            self._caja_vuelto_var.set("—")
            return
        total = max(pedido.subtotal - desc, 0.0)
        vuelto = rec - total
        self._caja_vuelto_var.set(
            formatear_moneda(vuelto) if vuelto >= 0 else "Monto insuficiente"
        )

    def _procesar_cobro(self) -> None:
        pid = self._tabla_cuentas.obtener_id_seleccionado()
        if pid is None or pid not in self._cuentas:
            mostrar_advertencia(self, "Seleccione una cuenta pendiente para cobrar.")
            return
        pedido = self._cuentas[pid]
        try:
            descuento = float(self._caja_descuento_var.get().strip() or 0)
            recibido = float(self._caja_recibido_var.get().strip())
        except ValueError:
            mostrar_advertencia(self, "Ingrese valores numéricos válidos para descuento y monto.")
            return

        metodo = MetodoPago(self._caja_metodo_var.get())
        total_est = max(pedido.subtotal - descuento, 0.0)
        if not confirmar_accion(
            self,
            f"¿Confirmar cobro de la Mesa {pedido.mesa_numero} por "
            f"{formatear_moneda(total_est)} ({metodo.value})?",
            titulo="Confirmar cobro",
        ):
            return

        pago = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.caja.cobrar_pedido(
                pedido_id=pedido.id,
                metodo_pago=metodo,
                monto_recibido=recibido,
                descuento=descuento,
                pedido_version_esperada=pedido.version,
            ),
            parent=self,
            al_conflicto_concurrencia=self._refrescar_caja,
        )
        if pago is not None:
            self._controller.ejecutar_en_hilo_ui(self._refrescar_caja)
            self._lbl_cuenta_sel.configure(
                text=f"Cobro registrado. Vuelto: {formatear_moneda(pago.vuelto)}"
            )

    # ==================================================================
    # Pestaña 2: Menú y Catálogo (Categorías y Platos)
    # ==================================================================

    def _construir_tab_menu(self) -> None:
        tab = self._tab_menu
        tab.columnconfigure(0, weight=2)
        tab.columnconfigure(1, weight=3)
        tab.rowconfigure(0, weight=1)

        # Categorías
        card_cat = CardFrame(tab, titulo="Categorías")
        card_cat.grid(row=0, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]))
        card_cat.body.columnconfigure(1, weight=1)
        card_cat.body.rowconfigure(1, weight=1)

        self._tabla_cat = SortableTable(
            card_cat.body,
            columnas=(
                ColumnaTabla("orden", "#", ancho=40, anclaje="center", numerica=True),
                ColumnaTabla("nombre", "Nombre", ancho=140),
                ColumnaTabla("activo", "Estado", ancho=80, anclaje="center"),
            ),
            altura=8,
            al_seleccionar=self._al_seleccionar_categoria,
        )
        self._tabla_cat.grid(
            row=1, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._cat_nombre_var = tk.StringVar()
        self._cat_desc_var = tk.StringVar()
        self._cat_orden_var = tk.StringVar(value="1")

        ttk.Label(card_cat.body, text="Nombre:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_nombre_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_cat.body, text="Descripción:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_desc_var).grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(card_cat.body, text="Orden:", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(card_cat.body, textvariable=self._cat_orden_var, width=8).grid(row=4, column=1, sticky="w", pady=2)

        btns_cat = ttk.Frame(card_cat.body, style="Card.TFrame")
        btns_cat.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_cat, text="Nueva", style="Primary.TButton", command=self._crear_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Guardar", style="Secondary.TButton", command=self._guardar_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Act/Desact", style="Warning.TButton", command=self._toggle_categoria).pack(side="left", padx=(0, 4))
        ttk.Button(btns_cat, text="Borrar cascada", style="Danger.TButton", command=self._eliminar_categoria).pack(side="right")

        # Platos
        card_plato = CardFrame(tab, titulo="Platos de la carta")
        card_plato.grid(row=0, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0))
        card_plato.body.columnconfigure(1, weight=1)
        card_plato.body.rowconfigure(1, weight=1)

        self._tabla_platos_admin = SortableTable(
            card_plato.body,
            columnas=(
                ColumnaTabla("nombre", "Plato", ancho=160),
                ColumnaTabla("categoria", "Categoría", ancho=110),
                ColumnaTabla("precio", "Precio", ancho=75, anclaje="e", numerica=True),
                ColumnaTabla("stock", "Stock", ancho=60, anclaje="center", numerica=True),
                ColumnaTabla("estado", "Disp./Act.", ancho=95, anclaje="center"),
            ),
            altura=8,
            al_seleccionar=self._al_seleccionar_plato,
        )
        self._tabla_platos_admin.grid(
            row=1, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._plato_cat_var = tk.StringVar()
        self._plato_nombre_var = tk.StringVar()
        self._plato_desc_var = tk.StringVar()
        self._plato_precio_var = tk.StringVar(value="0.00")
        self._plato_stock_var = tk.StringVar()
        self._plato_disp_var = tk.BooleanVar(value=True)

        ttk.Label(card_plato.body, text="Categoría:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self._combo_plato_cat = ttk.Combobox(card_plato.body, textvariable=self._plato_cat_var, state="readonly")
        self._combo_plato_cat.grid(row=2, column=1, sticky="ew", pady=2)

        ttk.Label(card_plato.body, text="Nombre:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_plato.body, textvariable=self._plato_nombre_var).grid(row=3, column=1, sticky="ew", pady=2)

        ttk.Label(card_plato.body, text="Descripción:", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(card_plato.body, textvariable=self._plato_desc_var).grid(row=4, column=1, sticky="ew", pady=2)

        fila_num = ttk.Frame(card_plato.body, style="Card.TFrame")
        fila_num.grid(row=5, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Label(fila_num, text="Precio:", style="Card.TLabel").pack(side="left")
        ttk.Entry(fila_num, textvariable=self._plato_precio_var, width=10).pack(side="left", padx=(4, 12))
        ttk.Label(fila_num, text="Stock (vacío = ∞):", style="Card.TLabel").pack(side="left")
        ttk.Entry(fila_num, textvariable=self._plato_stock_var, width=8).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(fila_num, text="Disponible", variable=self._plato_disp_var).pack(side="left")

        btns_plato = ttk.Frame(card_plato.body, style="Card.TFrame")
        btns_plato.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_plato, text="Nuevo plato", style="Primary.TButton", command=self._crear_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Guardar cambios", style="Secondary.TButton", command=self._guardar_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Act/Desact", style="Warning.TButton", command=self._toggle_plato).pack(side="left", padx=(0, 4))
        ttk.Button(btns_plato, text="Eliminar físico", style="Danger.TButton", command=self._eliminar_plato).pack(side="right")

    def _refrescar_menu(self) -> None:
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
            self._refrescar_menu()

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
            self._refrescar_menu()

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
            self._refrescar_menu()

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
        self._refrescar_menu()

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
            self._refrescar_menu()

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
            self._refrescar_menu()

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
            self._refrescar_menu()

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
        self._refrescar_menu()

    # ==================================================================
    # Pestaña 3: Mesas y Usuarios (nombres y apellidos separados)
    # ==================================================================

    def _construir_tab_admin(self) -> None:
        tab = self._tab_admin
        tab.columnconfigure(0, weight=2)
        tab.columnconfigure(1, weight=3)
        tab.rowconfigure(0, weight=1)

        # Mesas
        card_mesas = CardFrame(tab, titulo="Gestión de Mesas")
        card_mesas.grid(row=0, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]))
        card_mesas.body.columnconfigure(1, weight=1)
        card_mesas.body.rowconfigure(1, weight=1)

        self._tabla_mesas = SortableTable(
            card_mesas.body,
            columnas=(
                ColumnaTabla("numero", "N°", ancho=50, anclaje="center", numerica=True),
                ColumnaTabla("capacidad", "Cap.", ancho=55, anclaje="center", numerica=True),
                ColumnaTabla("ubicacion", "Ubicación", ancho=120),
                ColumnaTabla("estado", "Estado", ancho=90, anclaje="center"),
                ColumnaTabla("activo", "Act.", ancho=55, anclaje="center"),
            ),
            altura=8,
            al_seleccionar=self._al_seleccionar_mesa,
        )
        self._tabla_mesas.grid(
            row=1, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._mesa_num_var = tk.StringVar()
        self._mesa_cap_var = tk.StringVar(value="4")
        self._mesa_ubic_var = tk.StringVar(value="Salón Principal")

        ttk.Label(card_mesas.body, text="Número:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_num_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_mesas.body, text="Capacidad:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_cap_var).grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(card_mesas.body, text="Ubicación:", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_ubic_var).grid(row=4, column=1, sticky="ew", pady=2)

        btns_m = ttk.Frame(card_mesas.body, style="Card.TFrame")
        btns_m.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_m, text="Crear mesa", style="Primary.TButton", command=self._crear_mesa).pack(side="left", padx=(0, 4))
        ttk.Button(btns_m, text="Guardar", style="Secondary.TButton", command=self._guardar_mesa).pack(side="left", padx=(0, 4))
        ttk.Button(btns_m, text="Act/Desact", style="Warning.TButton", command=self._toggle_mesa).pack(side="right")

        # Usuarios
        card_usr = CardFrame(tab, titulo="Gestión de Usuarios")
        card_usr.grid(row=0, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0))
        card_usr.body.columnconfigure(1, weight=1)
        card_usr.body.rowconfigure(1, weight=1)

        self._tabla_usuarios = SortableTable(
            card_usr.body,
            columnas=(
                ColumnaTabla("username", "Usuario", ancho=100),
                ColumnaTabla("nombres", "Nombres", ancho=110),
                ColumnaTabla("apellidos", "Apellidos", ancho=110),
                ColumnaTabla("rol", "Rol", ancho=110, anclaje="center"),
                ColumnaTabla("activo", "Estado", ancho=70, anclaje="center"),
            ),
            altura=8,
            al_seleccionar=self._al_seleccionar_usuario,
        )
        self._tabla_usuarios.grid(
            row=1, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._usr_username_var = tk.StringVar()
        self._usr_nombres_var = tk.StringVar()
        self._usr_apellidos_var = tk.StringVar()
        self._usr_rol_var = tk.StringVar(value=RolUsuario.MOZO.value)
        self._usr_pass_var = tk.StringVar()

        ttk.Label(card_usr.body, text="Username:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_username_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Nombres:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_nombres_var).grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Apellidos:", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_apellidos_var).grid(row=4, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Rol:", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        ttk.Combobox(
            card_usr.body,
            textvariable=self._usr_rol_var,
            state="readonly",
            values=tuple(r.value for r in RolUsuario),
        ).grid(row=5, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Contraseña (nuevo/cambio):", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_pass_var, show="•").grid(row=6, column=1, sticky="ew", pady=2)

        btns_u = ttk.Frame(card_usr.body, style="Card.TFrame")
        btns_u.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_u, text="Crear", style="Primary.TButton", command=self._crear_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Guardar datos", style="Secondary.TButton", command=self._guardar_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Cambiar clave", style="Secondary.TButton", command=self._cambiar_clave_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Act/Desact", style="Warning.TButton", command=self._toggle_usuario).pack(side="right")

    def _refrescar_admin(self) -> None:
        mesas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.listar_mesas(solo_activas=None),
            parent=self,
        )
        if mesas is not None:
            self._mesas = {m.id: m for m in mesas}
            self._tabla_mesas.cargar_filas(
                [
                    (
                        m.id,
                        (
                            m.numero,
                            m.capacidad,
                            m.ubicacion,
                            obtener_etiqueta_estado(m.estado.value),
                            "Sí" if m.activo else "No",
                        ),
                    )
                    for m in mesas
                ]
            )

        usuarios = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.listar_usuarios(solo_activos=None),
            parent=self,
        )
        if usuarios is not None:
            self._usuarios = {u.id: u for u in usuarios}
            self._tabla_usuarios.cargar_filas(
                [
                    (
                        u.id,
                        (
                            u.username,
                            u.nombres,
                            u.apellidos,
                            obtener_etiqueta_estado(u.rol.value),
                            "Activo" if u.activo else "Inactivo",
                        ),
                    )
                    for u in usuarios
                ]
            )

    def _al_seleccionar_mesa(self, mid: str | None) -> None:
        if mid is None or mid not in self._mesas:
            return
        m = self._mesas[mid]
        self._mesa_num_var.set(str(m.numero))
        self._mesa_cap_var.set(str(m.capacidad))
        self._mesa_ubic_var.set(m.ubicacion)

    def _crear_mesa(self) -> None:
        try:
            numero = int(self._mesa_num_var.get().strip())
            capacidad = int(self._mesa_cap_var.get().strip())
        except ValueError:
            mostrar_advertencia(self, "Número y capacidad deben ser enteros positivos.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.crear_mesa(
                numero=numero,
                capacidad=capacidad,
                ubicacion=self._mesa_ubic_var.get(),
            ),
            parent=self,
            mensaje_exito="Mesa creada.",
        )
        if res is not None:
            self._refrescar_admin()

    def _guardar_mesa(self) -> None:
        mid = self._tabla_mesas.obtener_id_seleccionado()
        if mid is None or mid not in self._mesas:
            mostrar_advertencia(self, "Seleccione una mesa.")
            return
        mesa = self._mesas[mid]
        try:
            numero = int(self._mesa_num_var.get().strip())
            capacidad = int(self._mesa_cap_var.get().strip())
        except ValueError:
            mostrar_advertencia(self, "Número y capacidad deben ser enteros positivos.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.actualizar_mesa(
                mid,
                numero=numero,
                capacidad=capacidad,
                ubicacion=self._mesa_ubic_var.get(),
                version_esperada=mesa.version,
            ),
            parent=self,
            mensaje_exito="Mesa actualizada.",
            al_conflicto_concurrencia=self._refrescar_admin,
        )
        if res is not None:
            self._refrescar_admin()

    def _toggle_mesa(self) -> None:
        mid = self._tabla_mesas.obtener_id_seleccionado()
        if mid is None or mid not in self._mesas:
            mostrar_advertencia(self, "Seleccione una mesa.")
            return
        mesa = self._mesas[mid]
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.cambiar_estado_activo_mesa(
                mid, activo=not mesa.activo
            ),
            parent=self,
        )
        if res is not None:
            self._refrescar_admin()

    def _al_seleccionar_usuario(self, uid: str | None) -> None:
        if uid is None or uid not in self._usuarios:
            return
        u = self._usuarios[uid]
        self._usr_username_var.set(u.username)
        self._usr_nombres_var.set(u.nombres)
        self._usr_apellidos_var.set(u.apellidos)
        self._usr_rol_var.set(u.rol.value)
        self._usr_pass_var.set("")

    def _crear_usuario(self) -> None:
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.crear_usuario(
                username=self._usr_username_var.get(),
                nombres=self._usr_nombres_var.get(),
                apellidos=self._usr_apellidos_var.get(),
                password=self._usr_pass_var.get(),
                rol=RolUsuario(self._usr_rol_var.get()),
            ),
            parent=self,
            mensaje_exito="Usuario creado.",
        )
        if res is not None:
            self._usr_pass_var.set("")
            self._refrescar_admin()

    def _guardar_usuario(self) -> None:
        uid = self._tabla_usuarios.obtener_id_seleccionado()
        if uid is None:
            mostrar_advertencia(self, "Seleccione un usuario.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.actualizar_usuario(
                uid,
                nombres=self._usr_nombres_var.get(),
                apellidos=self._usr_apellidos_var.get(),
                rol=RolUsuario(self._usr_rol_var.get()),
            ),
            parent=self,
            mensaje_exito="Datos de usuario actualizados.",
        )
        if res is not None:
            self._refrescar_admin()

    def _cambiar_clave_usuario(self) -> None:
        uid = self._tabla_usuarios.obtener_id_seleccionado()
        if uid is None:
            mostrar_advertencia(self, "Seleccione un usuario.")
            return
        nueva = self._usr_pass_var.get()
        if not nueva:
            mostrar_advertencia(self, "Ingrese la nueva contraseña en el campo correspondiente.")
            return
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.cambiar_password(uid, nueva),
            parent=self,
            mensaje_exito="Contraseña actualizada.",
        )
        self._usr_pass_var.set("")

    def _toggle_usuario(self) -> None:
        uid = self._tabla_usuarios.obtener_id_seleccionado()
        if uid is None or uid not in self._usuarios:
            mostrar_advertencia(self, "Seleccione un usuario.")
            return
        usr = self._usuarios[uid]
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.cambiar_estado_activo_usuario(
                uid, activo=not usr.activo
            ),
            parent=self,
        )
        if res is not None:
            self._refrescar_admin()

    # ==================================================================
    # Pestaña 4: Auditoría
    # ==================================================================

    def _construir_tab_auditoria(self) -> None:
        tab = self._tab_auditoria
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        filtros = ttk.Frame(tab, style="Fondo.TFrame")
        filtros.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))

        self._aud_entidad_var = tk.StringVar(value="TODAS")
        ttk.Label(filtros, text="Entidad:", style="TLabel").pack(side="left", padx=(0, 6))
        combo = ttk.Combobox(
            filtros,
            textvariable=self._aud_entidad_var,
            state="readonly",
            width=20,
            values=(
                "TODAS",
                "seguridad",
                "pedidos",
                "detalle_pedidos",
                "mesas",
                "pagos",
                "categorias",
                "platos",
                "usuarios",
            ),
        )
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self._refrescar_auditoria())

        ttk.Button(
            filtros,
            text="Recargar auditoría",
            style="Secondary.TButton",
            command=self._refrescar_auditoria,
        ).pack(side="right")

        card = CardFrame(tab)
        card.grid(row=1, column=0, sticky="nsew")
        card.body.columnconfigure(0, weight=1)
        card.body.rowconfigure(0, weight=1)

        self._tabla_auditoria = SortableTable(
            card.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=145),
                ColumnaTabla("usuario", "Usuario", ancho=120),
                ColumnaTabla("rol", "Rol", ancho=100, anclaje="center"),
                ColumnaTabla("entidad", "Entidad", ancho=105),
                ColumnaTabla("accion", "Acción", ancho=145),
                ColumnaTabla("transicion", "Cambio", ancho=130),
                ColumnaTabla("detalle", "Detalle", ancho=240),
            ),
            altura=15,
        )
        self._tabla_auditoria.grid(row=0, column=0, sticky="nsew")

    def _refrescar_auditoria(self) -> None:
        entidad = self._aud_entidad_var.get()
        eventos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auditoria.listar_eventos(
                self._controller.servicios.auth,
                entidad=None if entidad == "TODAS" else entidad,
                limite=200,
            ),
            parent=self,
        )
        if eventos is None:
            return
        filas = []
        for ev in eventos:
            usuario_txt = ev.usuario_username or "—"
            rol_txt = ev.rol_usuario.value if ev.rol_usuario else "—"
            cambio = ""
            if ev.estado_anterior or ev.estado_nuevo:
                cambio = f"{ev.estado_anterior or '—'} → {ev.estado_nuevo or '—'}"
            filas.append(
                (
                    ev.id,
                    (
                        ev.creado_en.replace("T", " ")[:19],
                        usuario_txt,
                        rol_txt,
                        ev.entidad,
                        ev.accion,
                        cambio,
                        ev.detalle,
                    ),
                )
            )
        self._tabla_auditoria.cargar_filas(filas)

    # ==================================================================
    # Refresco global y eventos de dominio
    # ==================================================================

    def refrescar(self) -> None:
        self._refrescar_caja()
        self._refrescar_menu()
        self._refrescar_admin()
        self._refrescar_auditoria()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (EventoDominio.PEDIDO_ACTUALIZADO, EventoDominio.PAGO_REGISTRADO):
            self._refrescar_caja()
        if evento == EventoDominio.MENU_ACTUALIZADO:
            self._refrescar_menu()
        if evento in (EventoDominio.MESA_ACTUALIZADA, EventoDominio.USUARIO_ACTUALIZADO):
            self._refrescar_admin()
        self._refrescar_auditoria()
