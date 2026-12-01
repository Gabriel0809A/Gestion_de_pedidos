"""Vista modular exclusiva de Caja y Cobros (roles CAJERO y ADMIN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, MetodoPago
from app.domain.models import Pedido, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion, mostrar_advertencia
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, KPIStatCard, SectionHeader
from app.ui.theme import ESPACIADO, PALETA, formatear_moneda, obtener_etiqueta_estado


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

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(2, weight=1)
        self.rowconfigure(3, weight=1)

        header = SectionHeader(
            self,
            titulo="Caja y Cobros",
            subtitulo="Cobro de cuentas pendientes, registro de pagos y resumen de recaudación",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Actualizar caja",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # KPIs de recaudación
        kpis = ttk.Frame(self, style="Fondo.TFrame")
        kpis.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        kpis.columnconfigure(0, weight=1)
        kpis.columnconfigure(1, weight=1)

        self._kpi_recaudado = KPIStatCard(
            kpis,
            etiqueta="Total recaudado",
            valor="S/ 0.00",
            acento=PALETA["exito"],
            fondo="#F0FDF4",
            borde="#BBF7D0",
        )
        self._kpi_recaudado.grid(row=0, column=0, sticky="ew", padx=(0, ESPACIADO["sm"]))

        self._kpi_pagos = KPIStatCard(
            kpis,
            etiqueta="Pagos registrados",
            valor="0",
            acento=PALETA["primario"],
            fondo="#EFF6FF",
            borde="#BFDBFE",
        )
        self._kpi_pagos.grid(row=0, column=1, sticky="ew", padx=(ESPACIADO["sm"], 0))

        # Cuentas pendientes
        card_pend = CardFrame(self, titulo="Cuentas pendientes de cobro")
        card_pend.grid(
            row=2, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]), pady=(0, ESPACIADO["sm"])
        )
        card_pend.body.columnconfigure(0, weight=1)
        card_pend.body.rowconfigure(0, weight=1)

        self._tabla_cuentas = SortableTable(
            card_pend.body,
            columnas=(
                ColumnaTabla("mesa", "Mesa", ancho=65, anclaje="center", numerica=True),
                ColumnaTabla("mozo", "Mozo", ancho=150),
                ColumnaTabla("estado", "Estado", ancho=115, anclaje="center"),
                ColumnaTabla("subtotal", "Subtotal", ancho=85, anclaje="e", numerica=True),
                ColumnaTabla("total", "Total", ancho=85, anclaje="e", numerica=True),
            ),
            altura=7,
            al_seleccionar=self._al_seleccionar_cuenta,
        )
        self._tabla_cuentas.grid(row=0, column=0, sticky="nsew")

        # Formulario de cobro
        card_cobro = CardFrame(self, titulo="Procesar pago")
        card_cobro.grid(
            row=2, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0), pady=(0, ESPACIADO["sm"])
        )
        card_cobro.body.columnconfigure(1, weight=1)

        self._lbl_cuenta_sel = ttk.Label(
            card_cobro.body,
            text="Seleccione una cuenta pendiente.",
            style="CardBold.TLabel",
        )
        self._lbl_cuenta_sel.grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, ESPACIADO["sm"])
        )

        self._caja_descuento_var = tk.StringVar(value="0.00")
        self._caja_metodo_var = tk.StringVar(value=MetodoPago.EFECTIVO.value)
        self._caja_recibido_var = tk.StringVar(value="0.00")
        self._caja_vuelto_var = tk.StringVar(value="S/ 0.00")

        ttk.Label(card_cobro.body, text="Descuento:", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=3
        )
        entry_desc = ttk.Entry(card_cobro.body, textvariable=self._caja_descuento_var)
        entry_desc.grid(row=1, column=1, sticky="ew", pady=3)
        entry_desc.bind("<KeyRelease>", lambda _e: self._recalcular_vuelto())

        ttk.Label(card_cobro.body, text="Método de pago:", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=3
        )
        ttk.Combobox(
            card_cobro.body,
            textvariable=self._caja_metodo_var,
            state="readonly",
            values=tuple(m.value for m in MetodoPago),
        ).grid(row=2, column=1, sticky="ew", pady=3)

        ttk.Label(card_cobro.body, text="Monto recibido:", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", pady=3
        )
        entry_rec = ttk.Entry(card_cobro.body, textvariable=self._caja_recibido_var)
        entry_rec.grid(row=3, column=1, sticky="ew", pady=3)
        entry_rec.bind("<KeyRelease>", lambda _e: self._recalcular_vuelto())

        ttk.Label(card_cobro.body, text="Vuelto estimado:", style="CardBold.TLabel").grid(
            row=4, column=0, sticky="w", pady=6
        )
        ttk.Label(
            card_cobro.body,
            textvariable=self._caja_vuelto_var,
            style="CardSubtitulo.TLabel",
            foreground=PALETA["exito"],
        ).grid(row=4, column=1, sticky="e", pady=6)

        ttk.Button(
            card_cobro.body,
            text="Confirmar cobro y liberar mesa",
            style="Success.TButton",
            command=self._procesar_cobro,
        ).grid(row=5, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))

        # Historial de pagos registrados
        card_hist = CardFrame(self, titulo="Pagos registrados")
        card_hist.grid(row=3, column=0, columnspan=2, sticky="nsew")
        card_hist.body.columnconfigure(0, weight=1)
        card_hist.body.rowconfigure(0, weight=1)

        self._tabla_pagos = SortableTable(
            card_hist.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=150),
                ColumnaTabla("mesa", "Mesa", ancho=65, anclaje="center", numerica=True),
                ColumnaTabla("cajero", "Cajero", ancho=155),
                ColumnaTabla("metodo", "Método", ancho=115, anclaje="center"),
                ColumnaTabla("total", "Total", ancho=90, anclaje="e", numerica=True),
                ColumnaTabla("recibido", "Recibido", ancho=90, anclaje="e", numerica=True),
                ColumnaTabla("vuelto", "Vuelto", ancho=85, anclaje="e", numerica=True),
            ),
            altura=7,
        )
        self._tabla_pagos.grid(row=0, column=0, sticky="nsew")

    def refrescar(self) -> None:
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
