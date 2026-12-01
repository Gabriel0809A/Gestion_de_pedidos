"""Vista modular del Monitor de Cocina (KDS)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EstadoItemPedido, EventoDominio, RolUsuario
from app.domain.models import SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import mostrar_advertencia
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, KPIStatCard, SectionHeader
from app.ui.theme import ESPACIADO, PALETA, obtener_etiqueta_estado


class CocinaView(ttk.Frame):
    """Tablero operativo de platos solicitados con filtros y avance en un clic."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
        *,
        intervalo_autorefresco_ms: int = 8000,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._intervalo_ms = intervalo_autorefresco_ms
        self._after_id: str | None = None

        self._filtro_var = tk.StringVar(value="ACTIVOS")
        self._construir_ui()
        self.refrescar()
        self._programar_autorefresco()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        header = SectionHeader(
            self,
            titulo="Monitor de Cocina",
            subtitulo="Gestione la preparación de platos solicitados en orden de llegada",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))

        ttk.Button(
            header.acciones,
            text="Actualizar ahora",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # KPIs
        kpis = ttk.Frame(self, style="Fondo.TFrame")
        kpis.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        for idx in range(3):
            kpis.columnconfigure(idx, weight=1)

        self._kpi_registrados = KPIStatCard(
            kpis,
            etiqueta="Pendientes (Registrado)",
            valor="0",
            acento=PALETA["primario"],
            fondo="#EFF6FF",
            borde="#BFDBFE",
        )
        self._kpi_registrados.grid(row=0, column=0, sticky="ew", padx=(0, ESPACIADO["sm"]))

        self._kpi_preparacion = KPIStatCard(
            kpis,
            etiqueta="En preparación",
            valor="0",
            acento=PALETA["advertencia"],
            fondo="#FFFBEB",
            borde="#FDE68A",
        )
        self._kpi_preparacion.grid(row=0, column=1, sticky="ew", padx=ESPACIADO["sm"])

        self._kpi_listos = KPIStatCard(
            kpis,
            etiqueta="Listos para entregar",
            valor="0",
            acento=PALETA["exito"],
            fondo="#F0FDF4",
            borde="#BBF7D0",
        )
        self._kpi_listos.grid(row=0, column=2, sticky="ew", padx=(ESPACIADO["sm"], 0))

        # Filtros y acciones
        barra = ttk.Frame(self, style="Fondo.TFrame")
        barra.grid(row=2, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))

        ttk.Label(barra, text="Mostrar:", style="TLabel").pack(
            side="left", padx=(0, ESPACIADO["sm"])
        )
        combo = ttk.Combobox(
            barra,
            textvariable=self._filtro_var,
            state="readonly",
            width=24,
            values=(
                "ACTIVOS",
                "REGISTRADO",
                "EN_PREPARACION",
                "LISTO",
            ),
        )
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self.refrescar())

        if self._sesion.rol in (RolUsuario.COCINA, RolUsuario.ADMIN):
            ttk.Button(
                barra,
                text="Marcar LISTO",
                style="Success.TButton",
                command=lambda: self._avanzar_item(EstadoItemPedido.LISTO),
            ).pack(side="right")

            ttk.Button(
                barra,
                text="Iniciar PREPARACIÓN",
                style="Warning.TButton",
                command=lambda: self._avanzar_item(EstadoItemPedido.EN_PREPARACION),
            ).pack(side="right", padx=(0, ESPACIADO["sm"]))

        # Tabla de platos solicitados
        card = CardFrame(self)
        card.grid(row=3, column=0, sticky="nsew")
        card.body.columnconfigure(0, weight=1)
        card.body.rowconfigure(0, weight=1)

        self._tabla = SortableTable(
            card.body,
            columnas=(
                ColumnaTabla("mesa", "Mesa", ancho=70, anclaje="center", numerica=True),
                ColumnaTabla("plato", "Plato", ancho=220),
                ColumnaTabla("cant", "Cant.", ancho=60, anclaje="center", numerica=True),
                ColumnaTabla("notas", "Notas de cocina", ancho=220),
                ColumnaTabla("estado", "Estado", ancho=130, anclaje="center"),
                ColumnaTabla("hora", "Actualizado", ancho=140, anclaje="center"),
            ),
            altura=15,
        )
        self._tabla.grid(row=0, column=0, sticky="nsew")

    def _estados_filtro(self) -> tuple[EstadoItemPedido, ...]:
        seleccion = self._filtro_var.get()
        if seleccion == "REGISTRADO":
            return (EstadoItemPedido.REGISTRADO,)
        if seleccion == "EN_PREPARACION":
            return (EstadoItemPedido.EN_PREPARACION,)
        if seleccion == "LISTO":
            return (EstadoItemPedido.LISTO,)
        return (
            EstadoItemPedido.REGISTRADO,
            EstadoItemPedido.EN_PREPARACION,
            EstadoItemPedido.LISTO,
        )

    def refrescar(self) -> None:
        todas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.listar_comandas_cocina(),
            parent=self,
        )
        if todas is None:
            return

        self._kpi_registrados.actualizar_valor(
            str(sum(1 for c in todas if c.estado == EstadoItemPedido.REGISTRADO))
        )
        self._kpi_preparacion.actualizar_valor(
            str(sum(1 for c in todas if c.estado == EstadoItemPedido.EN_PREPARACION))
        )
        self._kpi_listos.actualizar_valor(
            str(sum(1 for c in todas if c.estado == EstadoItemPedido.LISTO))
        )

        permitidos = set(self._estados_filtro())
        visibles = [c for c in todas if c.estado in permitidos]

        filas = []
        for com in visibles:
            tags: tuple[str, ...] = ()
            if com.estado == EstadoItemPedido.LISTO:
                tags = ("listo",)
            elif com.estado == EstadoItemPedido.EN_PREPARACION:
                tags = ("preparacion",)
            hora_corta = com.actualizado_en.replace("T", " ")[:19]
            filas.append(
                (
                    com.detalle_id,
                    (
                        com.mesa_numero,
                        com.plato_nombre,
                        com.cantidad,
                        com.notas_cocina or "—",
                        obtener_etiqueta_estado(com.estado.value),
                        hora_corta,
                    ),
                    tags,
                )
            )
        self._tabla.cargar_filas(filas)

    def _avanzar_item(self, nuevo_estado: EstadoItemPedido) -> None:
        detalle_id = self._tabla.obtener_id_seleccionado()
        if detalle_id is None:
            mostrar_advertencia(self, "Seleccione un plato solicitado de la tabla.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.avanzar_estado_item_cocina(
                detalle_id, nuevo_estado=nuevo_estado
            ),
            parent=self,
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _programar_autorefresco(self) -> None:
        if not self.winfo_exists():
            return
        self._after_id = self.after(self._intervalo_ms, self._ciclo_autorefresco)

    def _ciclo_autorefresco(self) -> None:
        self._after_id = None
        if not self.winfo_exists():
            return
        if self._controller.servicios.auth.sesion_activa is not None:
            self.refrescar()
            self._programar_autorefresco()

    def destroy(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        super().destroy()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (EventoDominio.PEDIDO_ACTUALIZADO, EventoDominio.PAGO_REGISTRADO):
            self.refrescar()
