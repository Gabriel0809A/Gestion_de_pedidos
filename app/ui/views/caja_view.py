"""Vista modular exclusiva de Caja y Cobros (roles CAJERO y ADMIN) con diseño moderno."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, MetodoPago
from app.domain.models import Pedido, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion, mostrar_advertencia
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    KPIStatCard,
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
    obtener_etiqueta_estado,
)


class CajaView(ttk.Frame):
    """Operación de caja: cuentas pendientes, cobro atómico, vuelto y pagos."""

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
        self._metodo_actual = MetodoPago.EFECTIVO.value
        self._refs_img: list[Any] = []

        self._conteo_pendientes_var = tk.StringVar(value="")
        self._conteo_pagos_var = tk.StringVar(value="")
        self._total_cobrar_var = tk.StringVar(value="S/ 0.00")
        self._caja_vuelto_var = tk.StringVar(value="S/ 0.00")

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
        self.columnconfigure(0, weight=13)
        self.columnconfigure(1, weight=8)
        self.rowconfigure(2, weight=0)
        self.rowconfigure(3, weight=1)

        # Cabecera principal
        header = SectionHeader(
            self,
            titulo="Caja y Cobros",
            subtitulo="Cobro de cuentas pendientes, registro de pagos y resumen de recaudación",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        PillButton(
            header.acciones,
            texto="Actualizar caja",
            icono="refresh",
            variante="secondary",
            altura=32,
            radio=9,
            pad_x=14,
            bg_padre=PALETA["fondo"],
            command=self.refrescar,
        ).pack(side="right")

        # 3 Tarjetas KPI redondeadas
        kpis = tk.Frame(self, bg=PALETA["fondo"])
        kpis.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        for idx in range(3):
            kpis.columnconfigure(idx, weight=1, uniform="kpi_caja")

        self._kpi_recaudado = KPIStatCard(
            kpis,
            etiqueta="Total recaudado",
            valor="S/ 0.00",
            subtitulo="Ingresos confirmados",
            acento=PALETA["exito_acento"],
            fondo=PALETA["exito_suave"],
            icono="caja",
        )
        self._kpi_recaudado.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self._kpi_pagos = KPIStatCard(
            kpis,
            etiqueta="Pagos registrados",
            valor="0",
            subtitulo="Operaciones cobradas",
            acento=PALETA["primario"],
            fondo=PALETA["primario_suave"],
            icono="receipt",
        )
        self._kpi_pagos.grid(row=0, column=1, sticky="ew", padx=8)

        self._kpi_pendientes = KPIStatCard(
            kpis,
            etiqueta="Cuentas pendientes",
            valor="0",
            subtitulo="Mesas por cobrar",
            acento=PALETA["advertencia_acento"],
            fondo=PALETA["advertencia_suave"],
            icono="clock",
        )
        self._kpi_pendientes.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        # --------------------------------------------------------------
        # Fila 2 Izquierda: Cuentas pendientes de cobro
        # --------------------------------------------------------------
        card_pend = RoundedCard(
            self,
            padding=14,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_pend.grid(row=2, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))
        card_pend.body.columnconfigure(0, weight=1)
        card_pend.body.rowconfigure(1, weight=1)

        cab_pend = tk.Frame(card_pend.body, bg=PALETA["superficie"])
        cab_pend.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self._crear_icono_cabecera(
            cab_pend,
            "clock",
            color=PALETA["advertencia"],
            fondo=PALETA["advertencia_suave"],
        ).pack(side="left", padx=(0, 10))

        tk.Label(
            cab_pend,
            text="Cuentas pendientes de cobro",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_pend,
            textvariable=self._conteo_pendientes_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_cuentas = RoundedCard(
            card_pend.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_cuentas.grid(row=1, column=0, sticky="nsew")
        marco_cuentas.body.columnconfigure(0, weight=1)
        marco_cuentas.body.rowconfigure(0, weight=1)

        self._tabla_cuentas = SortableTable(
            marco_cuentas.body,
            columnas=(
                ColumnaTabla("mesa", "Mesa", ancho=58, anclaje="center", numerica=True),
                ColumnaTabla("mozo", "Mozo", ancho=135),
                ColumnaTabla("estado", "Estado", ancho=100, anclaje="center"),
                ColumnaTabla("subtotal", "Subtotal", ancho=80, anclaje="e", numerica=True),
                ColumnaTabla("total", "Total", ancho=80, anclaje="e", numerica=True),
            ),
            altura=4,
            al_seleccionar=self._al_seleccionar_cuenta,
        )
        self._tabla_cuentas.grid(row=0, column=0, sticky="nsew")
        self._tabla_cuentas.tree.bind(
            "<FocusIn>",
            lambda _e: marco_cuentas.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_cuentas.tree.bind(
            "<FocusOut>",
            lambda _e: marco_cuentas.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # --------------------------------------------------------------
        # Fila 2 Derecha: Formulario de cobro
        # --------------------------------------------------------------
        card_cobro = RoundedCard(
            self,
            padding=12,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=False,
        )
        card_cobro.grid(row=2, column=1, sticky="nsew", padx=(8, 0), pady=(0, 8))
        card_cobro.body.columnconfigure(0, weight=1)
        card_cobro.body.columnconfigure(1, weight=1)

        cab_cobro = tk.Frame(card_cobro.body, bg=PALETA["superficie"])
        cab_cobro.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        self._crear_icono_cabecera(
            cab_cobro,
            "caja",
            color=PALETA["exito"],
            fondo=PALETA["exito_suave"],
        ).pack(side="left", padx=(0, 10))

        tit_cobro = tk.Frame(cab_cobro, bg=PALETA["superficie"])
        tit_cobro.pack(side="left", fill="x", expand=True)

        tk.Label(
            tit_cobro,
            text="Procesar pago",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
        ).pack(anchor="w")

        self._lbl_cuenta_sel = tk.Label(
            tit_cobro,
            text="Seleccione una cuenta pendiente.",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
            anchor="w",
        )
        self._lbl_cuenta_sel.pack(anchor="w", pady=(1, 0))

        # Fila 1: Método de pago (ancho completo)
        fila_met = tk.Frame(card_cobro.body, bg=PALETA["superficie"])
        fila_met.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        fila_met.columnconfigure(1, weight=1)

        tk.Label(
            fila_met,
            text="Método",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))

        opciones_metodo = [
            (m.value, m.value.replace("_", " ").title()) for m in MetodoPago
        ]
        self._dropdown_metodo = ModernDropdown(
            fila_met,
            opciones=opciones_metodo,
            valor_inicial=self._metodo_actual,
            al_cambiar=self._al_cambiar_metodo,
            ancho=180,
            altura=30,
            bg_padre=PALETA["superficie"],
            icono_izq="caja",
        )
        self._dropdown_metodo.grid(row=0, column=1, sticky="ew")

        # Fila 2: Descuento y Monto recibido lado a lado
        col_desc = tk.Frame(card_cobro.body, bg=PALETA["superficie"])
        col_desc.grid(row=2, column=0, sticky="ew", padx=(0, 5), pady=(0, 6))
        tk.Label(
            col_desc,
            text="Descuento (S/)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_descuento = ModernEntry(
            col_desc,
            placeholder="0.00",
            altura=30,
            radio=8,
            bg_padre=PALETA["superficie"],
            al_escribir=lambda _v: self._recalcular_vuelto(),
        )
        self._entry_descuento.establecer_valor("0.00")
        self._entry_descuento.pack(fill="x")

        col_rec = tk.Frame(card_cobro.body, bg=PALETA["superficie"])
        col_rec.grid(row=2, column=1, sticky="ew", padx=(5, 0), pady=(0, 6))
        tk.Label(
            col_rec,
            text="Monto recibido (S/)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_recibido = ModernEntry(
            col_rec,
            placeholder="0.00",
            altura=30,
            radio=8,
            bg_padre=PALETA["superficie"],
            al_escribir=lambda _v: self._recalcular_vuelto(),
            al_enter=self._procesar_cobro,
        )
        self._entry_recibido.establecer_valor("0.00")
        self._entry_recibido.pack(fill="x")

        # Resumen redondeado de Total y Vuelto
        resumen_pago = RoundedCard(
            card_cobro.body,
            padding=8,
            radio=10,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["fondo"],
            borde=PALETA["borde"],
            sombra=False,
        )
        resumen_pago.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 8))
        resumen_pago.body.columnconfigure(1, weight=1)

        blk_tot = tk.Frame(resumen_pago.body, bg=PALETA["fondo"])
        blk_tot.grid(row=0, column=0, sticky="w")
        tk.Label(
            blk_tot,
            text="Total a cobrar",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="w")
        tk.Label(
            blk_tot,
            textvariable=self._total_cobrar_var,
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
        ).pack(anchor="w")

        blk_vuelto = tk.Frame(resumen_pago.body, bg=PALETA["fondo"])
        blk_vuelto.grid(row=0, column=1, sticky="e")
        tk.Label(
            blk_vuelto,
            text="Vuelto estimado",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="e")
        self._lbl_vuelto = tk.Label(
            blk_vuelto,
            textvariable=self._caja_vuelto_var,
            bg=PALETA["fondo"],
            fg=PALETA["exito"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
        )
        self._lbl_vuelto.pack(anchor="e")

        PillButton(
            card_cobro.body,
            texto="Confirmar cobro y liberar mesa",
            icono="check_circle",
            variante="success",
            altura=32,
            radio=9,
            pad_x=12,
            bg_padre=PALETA["superficie"],
            command=self._procesar_cobro,
        ).grid(row=4, column=0, columnspan=2, sticky="ew")

        # --------------------------------------------------------------
        # Fila 3 (ancho completo): Historial de pagos registrados
        # --------------------------------------------------------------
        card_hist = RoundedCard(
            self,
            padding=14,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_hist.grid(row=3, column=0, columnspan=2, sticky="nsew")
        card_hist.body.columnconfigure(0, weight=1)
        card_hist.body.rowconfigure(1, weight=1)

        cab_hist = tk.Frame(card_hist.body, bg=PALETA["superficie"])
        cab_hist.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self._crear_icono_cabecera(cab_hist, "receipt").pack(side="left", padx=(0, 10))

        tk.Label(
            cab_hist,
            text="Historial de Pagos Registrados",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_hist,
            textvariable=self._conteo_pagos_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_pagos = RoundedCard(
            card_hist.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_pagos.grid(row=1, column=0, sticky="nsew")
        marco_pagos.body.columnconfigure(0, weight=1)
        marco_pagos.body.rowconfigure(0, weight=1)

        self._tabla_pagos = SortableTable(
            marco_pagos.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=155),
                ColumnaTabla("mesa", "Mesa", ancho=65, anclaje="center", numerica=True),
                ColumnaTabla("cajero", "Cajero", ancho=160),
                ColumnaTabla("metodo", "Método", ancho=115, anclaje="center"),
                ColumnaTabla("total", "Total", ancho=95, anclaje="e", numerica=True),
                ColumnaTabla("recibido", "Recibido", ancho=95, anclaje="e", numerica=True),
                ColumnaTabla("vuelto", "Vuelto", ancho=90, anclaje="e", numerica=True),
            ),
            altura=4,
        )
        self._tabla_pagos.grid(row=0, column=0, sticky="nsew")
        self._tabla_pagos.tree.bind(
            "<FocusIn>",
            lambda _e: marco_pagos.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_pagos.tree.bind(
            "<FocusOut>",
            lambda _e: marco_pagos.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

    def _al_cambiar_metodo(self, metodo: str) -> None:
        self._metodo_actual = metodo

    def refrescar(self) -> None:
        cuentas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.caja.listar_cuentas_pendientes(),
            parent=self,
        )
        if cuentas is not None:
            self._cuentas = {p.id: p for p in cuentas}
            total_pend = len(cuentas)
            self._kpi_pendientes.actualizar_valor(str(total_pend))
            self._conteo_pendientes_var.set(
                "1 pendiente" if total_pend == 1 else f"{total_pend} pendientes"
            )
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
            total_pg = len(pagos)
            self._conteo_pagos_var.set(
                "1 pago" if total_pg == 1 else f"{total_pg} pagos"
            )
            self._tabla_pagos.cargar_filas(
                [
                    (
                        pg.id,
                        (
                            pg.pagado_en.replace("T", " ")[:19],
                            pg.mesa_numero,
                            pg.cajero_nombre_mostrar,
                            pg.metodo_pago.value.replace("_", " ").title(),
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
            self._total_cobrar_var.set("S/ 0.00")
            self._caja_vuelto_var.set("S/ 0.00")
            self._lbl_vuelto.configure(fg=PALETA["exito"])
            return
        pedido = self._cuentas[pedido_id]
        self._lbl_cuenta_sel.configure(
            text=(
                f"Mesa {pedido.mesa_numero}  •  "
                f"Subtotal: {formatear_moneda(pedido.subtotal)}"
            )
        )
        self._entry_descuento.establecer_valor(f"{pedido.descuento:.2f}")
        self._entry_recibido.establecer_valor(f"{pedido.total:.2f}")
        self._recalcular_vuelto()

    def _recalcular_vuelto(self) -> None:
        pid = self._tabla_cuentas.obtener_id_seleccionado()
        if pid is None or pid not in self._cuentas:
            self._total_cobrar_var.set("S/ 0.00")
            self._caja_vuelto_var.set("S/ 0.00")
            self._lbl_vuelto.configure(fg=PALETA["exito"])
            return
        pedido = self._cuentas[pid]
        try:
            desc = max(float(self._entry_descuento.obtener_valor().strip() or 0), 0.0)
            rec = float(self._entry_recibido.obtener_valor().strip() or 0)
        except ValueError:
            self._caja_vuelto_var.set("—")
            self._lbl_vuelto.configure(fg=PALETA["texto_secundario"])
            return
        total = max(pedido.subtotal - desc, 0.0)
        self._total_cobrar_var.set(formatear_moneda(total))
        vuelto = rec - total
        if vuelto >= 0:
            self._caja_vuelto_var.set(formatear_moneda(vuelto))
            self._lbl_vuelto.configure(fg=PALETA["exito"])
        else:
            self._caja_vuelto_var.set("Monto insuficiente")
            self._lbl_vuelto.configure(fg=PALETA["peligro"])

    def _procesar_cobro(self) -> None:
        pid = self._tabla_cuentas.obtener_id_seleccionado()
        if pid is None or pid not in self._cuentas:
            mostrar_advertencia(self, "Seleccione una cuenta pendiente para cobrar.")
            return
        pedido = self._cuentas[pid]
        try:
            descuento = float(self._entry_descuento.obtener_valor().strip() or 0)
            recibido = float(self._entry_recibido.obtener_valor().strip())
        except ValueError:
            mostrar_advertencia(self, "Ingrese valores numéricos válidos para descuento y monto.")
            return

        metodo = MetodoPago(self._metodo_actual)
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
            mensaje_exito=f"Cobro registrado para la Mesa {pedido.mesa_numero}.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if pago is not None:
            self._lbl_cuenta_sel.configure(
                text=f"Cobro registrado. Vuelto: {formatear_moneda(pago.vuelto)}"
            )
            self.refrescar()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (EventoDominio.PEDIDO_ACTUALIZADO, EventoDominio.PAGO_REGISTRADO):
            self.refrescar()
