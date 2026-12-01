"""Vista modular de Salón / Mesas con tarjetas de estado en vivo."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from app.domain.enums import EstadoMesa, EventoDominio, RolUsuario
from app.domain.models import Mesa, Pedido, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.widgets import (
    CardFrame,
    KPIStatCard,
    ScrollableFrame,
    SectionHeader,
    StatusBadge,
)
from app.ui.theme import ESPACIADO, PALETA, formatear_moneda


class SalonView(ttk.Frame):
    """Muestra las mesas activas, su estado actual y accesos rápidos por rol."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
        *,
        al_abrir_pedidos: Callable[[str], None] | None = None,
        al_ir_a_caja: Callable[[str | None], None] | None = None,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._al_abrir_pedidos = al_abrir_pedidos
        self._al_ir_a_caja = al_ir_a_caja
        self._filtro_estado_var = tk.StringVar(value="TODOS")

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        header = SectionHeader(
            self,
            titulo="Salón y Mesas",
            subtitulo="Estado en vivo de mesas, pedidos activos y solicitudes de cuenta",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))

        ttk.Button(
            header.acciones,
            text="Actualizar",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # Tarjetas KPI
        kpi_frame = ttk.Frame(self, style="Fondo.TFrame")
        kpi_frame.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        for idx in range(3):
            kpi_frame.columnconfigure(idx, weight=1)

        self._kpi_disponibles = KPIStatCard(
            kpi_frame,
            etiqueta="Disponibles",
            valor="0",
            acento=PALETA["exito"],
            fondo="#F0FDF4",
            borde="#BBF7D0",
        )
        self._kpi_disponibles.grid(row=0, column=0, sticky="ew", padx=(0, ESPACIADO["sm"]))

        self._kpi_ocupadas = KPIStatCard(
            kpi_frame,
            etiqueta="Ocupadas",
            valor="0",
            acento=PALETA["advertencia"],
            fondo="#FFFBEB",
            borde="#FDE68A",
        )
        self._kpi_ocupadas.grid(row=0, column=1, sticky="ew", padx=ESPACIADO["sm"])

        self._kpi_por_cobrar = KPIStatCard(
            kpi_frame,
            etiqueta="Por cobrar",
            valor="0",
            acento=PALETA["peligro"],
            fondo="#FEF2F2",
            borde="#FECACA",
        )
        self._kpi_por_cobrar.grid(row=0, column=2, sticky="ew", padx=(ESPACIADO["sm"], 0))

        # Barra de filtros
        filtros = ttk.Frame(self, style="Fondo.TFrame")
        filtros.grid(row=2, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))

        ttk.Label(filtros, text="Filtrar por estado:", style="TLabel").pack(
            side="left", padx=(0, ESPACIADO["sm"])
        )
        combo_estado = ttk.Combobox(
            filtros,
            textvariable=self._filtro_estado_var,
            state="readonly",
            width=18,
            values=("TODOS", "DISPONIBLE", "OCUPADA", "POR_COBRAR"),
        )
        combo_estado.pack(side="left")
        combo_estado.bind("<<ComboboxSelected>>", lambda _e: self.refrescar())

        # Grilla desplazable de mesas
        self._scroll = ScrollableFrame(self)
        self._scroll.grid(row=3, column=0, sticky="nsew")

    def refrescar(self) -> None:
        mesas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.listar_mesas(solo_activas=True),
            parent=self,
        )
        if mesas is None:
            return

        pedidos_activos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.listar_pedidos(solo_activos=True),
            parent=self,
        )
        mapa_pedidos: dict[str, Pedido] = (
            {p.mesa_id: p for p in pedidos_activos} if pedidos_activos else {}
        )

        self._kpi_disponibles.actualizar_valor(
            str(sum(1 for m in mesas if m.estado == EstadoMesa.DISPONIBLE))
        )
        self._kpi_ocupadas.actualizar_valor(
            str(sum(1 for m in mesas if m.estado == EstadoMesa.OCUPADA))
        )
        self._kpi_por_cobrar.actualizar_valor(
            str(sum(1 for m in mesas if m.estado == EstadoMesa.POR_COBRAR))
        )

        filtro = self._filtro_estado_var.get()
        if filtro != "TODOS":
            mesas = [m for m in mesas if m.estado.value == filtro]

        self._renderizar_tarjetas(mesas, mapa_pedidos)

    def _renderizar_tarjetas(
        self,
        mesas: list[Mesa],
        mapa_pedidos: dict[str, Pedido],
    ) -> None:
        contenedor = self._scroll.interior
        for hijo in contenedor.winfo_children():
            hijo.destroy()

        if not mesas:
            ttk.Label(
                contenedor,
                text="No hay mesas que coincidan con el filtro seleccionado.",
                style="Secundario.TLabel",
            ).pack(pady=ESPACIADO["xl"])
            return

        columnas = 3
        for col in range(columnas):
            contenedor.columnconfigure(col, weight=1, uniform="mesa_col")

        puede_operar_pedidos = self._sesion.rol in (
            RolUsuario.ADMIN,
            RolUsuario.MOZO,
        )
        puede_cobrar = self._sesion.rol in (RolUsuario.ADMIN, RolUsuario.CAJERO)

        colores_borde_mesa = {
            EstadoMesa.DISPONIBLE: PALETA["exito"],
            EstadoMesa.OCUPADA: PALETA["advertencia"],
            EstadoMesa.POR_COBRAR: PALETA["peligro"],
        }

        for idx, mesa in enumerate(mesas):
            fila = idx // columnas
            col = idx % columnas
            pedido = mapa_pedidos.get(mesa.id)

            tarjeta = CardFrame(
                contenedor,
                padding=ESPACIADO["md"],
                acento_superior=colores_borde_mesa.get(mesa.estado, PALETA["borde"]),
            )
            tarjeta.grid(
                row=fila,
                column=col,
                sticky="nsew",
                padx=ESPACIADO["sm"],
                pady=ESPACIADO["sm"],
            )

            cabecera = ttk.Frame(tarjeta.body, style="Card.TFrame")
            cabecera.pack(fill="x", pady=(0, ESPACIADO["sm"]))

            ttk.Label(
                cabecera,
                text=f"Mesa {mesa.numero}",
                style="CardSubtitulo.TLabel",
            ).pack(side="left")

            StatusBadge(cabecera, mesa.estado.value).pack(side="right")

            ttk.Label(
                tarjeta.body,
                text=f"{mesa.ubicacion}  •  Capacidad: {mesa.capacidad} personas",
                style="CardSecundario.TLabel",
            ).pack(anchor="w", pady=(0, ESPACIADO["sm"]))

            if pedido is not None:
                ttk.Label(
                    tarjeta.body,
                    text=(
                        f"Pedido: {pedido.estado.value.replace('_', ' ')}  •  "
                        f"Total: {formatear_moneda(pedido.total)}"
                    ),
                    style="CardBold.TLabel",
                ).pack(anchor="w", pady=(0, ESPACIADO["md"]))
            else:
                ttk.Label(
                    tarjeta.body,
                    text="Sin pedido activo",
                    style="CardSecundario.TLabel",
                ).pack(anchor="w", pady=(0, ESPACIADO["md"]))

            acciones = ttk.Frame(tarjeta.body, style="Card.TFrame")
            acciones.pack(fill="x")

            if puede_operar_pedidos and self._al_abrir_pedidos is not None:
                etiqueta_btn = (
                    "Abrir pedido"
                    if mesa.estado == EstadoMesa.DISPONIBLE
                    else "Ver / Editar pedido"
                )
                ttk.Button(
                    acciones,
                    text=etiqueta_btn,
                    style="Primary.TButton",
                    command=lambda mid=mesa.id: self._al_abrir_pedidos(mid),  # type: ignore[misc]
                ).pack(side="left", padx=(0, ESPACIADO["xs"]))

            if puede_operar_pedidos and mesa.estado == EstadoMesa.OCUPADA:
                ttk.Button(
                    acciones,
                    text="Pedir cuenta",
                    style="Warning.TButton",
                    command=lambda m=mesa: self._solicitar_cuenta(m),
                ).pack(side="left", padx=(0, ESPACIADO["xs"]))

            if puede_operar_pedidos and mesa.estado == EstadoMesa.POR_COBRAR:
                ttk.Button(
                    acciones,
                    text="Reabrir",
                    style="Secondary.TButton",
                    command=lambda m=mesa: self._reabrir_mesa(m),
                ).pack(side="left", padx=(0, ESPACIADO["xs"]))

            if puede_cobrar and pedido is not None and self._al_ir_a_caja is not None:
                ttk.Button(
                    acciones,
                    text="Cobrar",
                    style="Success.TButton",
                    command=lambda pid=pedido.id: self._al_ir_a_caja(pid),  # type: ignore[misc]
                ).pack(side="right")

    def _solicitar_cuenta(self, mesa: Mesa) -> None:
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.solicitar_cuenta(
                mesa.id, version_esperada=mesa.version
            ),
            parent=self,
            mensaje_exito=f"Mesa {mesa.numero} marcada como POR COBRAR.",
            al_conflicto_concurrencia=self.refrescar,
        )

    def _reabrir_mesa(self, mesa: Mesa) -> None:
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.reabrir_mesa(
                mesa.id, version_esperada=mesa.version
            ),
            parent=self,
            mensaje_exito=f"Mesa {mesa.numero} reabierta a OCUPADA.",
            al_conflicto_concurrencia=self.refrescar,
        )

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (
            EventoDominio.MESA_ACTUALIZADA,
            EventoDominio.PEDIDO_ACTUALIZADO,
            EventoDominio.PAGO_REGISTRADO,
        ):
            self.refrescar()
