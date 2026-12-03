"""Vista modular del Monitor de Cocina (KDS) con diseño moderno y bordes redondeados."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EstadoItemPedido, EventoDominio, RolUsuario
from app.domain.models import SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import mostrar_advertencia
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    KPIStatCard,
    PillButton,
    RoundedCard,
    SectionHeader,
)
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    PALETA,
    obtener_etiqueta_estado,
)


class CocinaView(ttk.Frame):
    """Tablero operativo de platos solicitados con filtros rápidos y avance en un clic."""

    _OPCIONES_FILTRO: tuple[tuple[str, str], ...] = (
        ("ACTIVOS", "Todos activos"),
        ("REGISTRADO", "Pendientes"),
        ("EN_PREPARACION", "En preparación"),
        ("LISTO", "Listos"),
    )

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
        self._filtro_actual = "ACTIVOS"
        self._resumen_var = tk.StringVar(value="")
        self._refs_img: list[Any] = []

        self._construir_ui()
        self.refrescar()
        self._programar_autorefresco()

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
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # Cabecera principal de la vista
        header = SectionHeader(
            self,
            titulo="Monitor de Cocina",
            subtitulo="Gestione la preparación de platos solicitados en orden de llegada",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))

        PillButton(
            header.acciones,
            texto="Actualizar ahora",
            icono="refresh",
            variante="secondary",
            altura=34,
            radio=9,
            pad_x=14,
            bg_padre=PALETA["fondo"],
            command=self.refrescar,
        ).pack(side="right")

        # Tarjetas KPI redondeadas con sombra sutil
        kpis = tk.Frame(self, bg=PALETA["fondo"])
        kpis.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        for idx in range(3):
            kpis.columnconfigure(idx, weight=1, uniform="kpi_cocina")

        self._kpi_registrados = KPIStatCard(
            kpis,
            etiqueta="Pendientes",
            valor="0",
            subtitulo="En cola de cocina",
            acento=PALETA["primario"],
            fondo=PALETA["primario_suave"],
            icono="pedidos",
        )
        self._kpi_registrados.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self._kpi_preparacion = KPIStatCard(
            kpis,
            etiqueta="En preparación",
            valor="0",
            subtitulo="Cocción en curso",
            acento=PALETA["advertencia_acento"],
            fondo=PALETA["advertencia_suave"],
            icono="cocina",
        )
        self._kpi_preparacion.grid(row=0, column=1, sticky="ew", padx=8)

        self._kpi_listos = KPIStatCard(
            kpis,
            etiqueta="Listos para entregar",
            valor="0",
            subtitulo="Esperando servicio",
            acento=PALETA["exito_acento"],
            fondo=PALETA["exito_suave"],
            icono="check_circle",
        )
        self._kpi_listos.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        # Barra de filtros (pills de 1 clic) y acciones rápidas redondeadas
        barra = tk.Frame(self, bg=PALETA["fondo"])
        barra.grid(row=2, column=0, sticky="ew", pady=(2, ESPACIADO["md"]))

        self._barra_pills = tk.Frame(barra, bg=PALETA["fondo"])
        self._barra_pills.pack(side="left")
        self._renderizar_pills_filtro()

        if self._sesion.rol in (RolUsuario.COCINA, RolUsuario.ADMIN):
            PillButton(
                barra,
                texto="Marcar listo",
                icono="check_circle",
                variante="success",
                altura=34,
                radio=9,
                pad_x=13,
                bg_padre=PALETA["fondo"],
                command=lambda: self._avanzar_item(EstadoItemPedido.LISTO),
            ).pack(side="right")

            PillButton(
                barra,
                texto="Iniciar preparación",
                icono="clock",
                variante="warning",
                altura=34,
                radio=9,
                pad_x=13,
                bg_padre=PALETA["fondo"],
                command=lambda: self._avanzar_item(EstadoItemPedido.EN_PREPARACION),
            ).pack(side="right", padx=(0, 8))

        # Panel principal de comandas en tarjeta redondeada
        card = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card.grid(row=3, column=0, sticky="nsew")
        card.body.columnconfigure(0, weight=1)
        card.body.rowconfigure(1, weight=1)

        # Cabecera interna de la tarjeta de comandas
        cab_card = tk.Frame(card.body, bg=PALETA["superficie"])
        cab_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(cab_card, "cocina").pack(side="left", padx=(0, 10))

        tk.Label(
            cab_card,
            text="Comandas en Cola",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")

        segs = max(1, self._intervalo_ms // 1000)
        tk.Label(
            cab_card,
            text=f"Auto-actualización cada {segs}s",
            bg=PALETA["superficie"],
            fg=PALETA["texto_terciario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(side="right")

        tk.Label(
            cab_card,
            textvariable=self._resumen_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).pack(side="right", padx=(0, 14))

        # Marco redondeado de la tabla con borde negro de foco activo
        marco_tabla = RoundedCard(
            card.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_tabla.grid(row=1, column=0, sticky="nsew")
        marco_tabla.body.columnconfigure(0, weight=1)
        marco_tabla.body.rowconfigure(0, weight=1)

        self._tabla = SortableTable(
            marco_tabla.body,
            columnas=(
                ColumnaTabla("mesa", "Mesa", ancho=70, anclaje="center", numerica=True),
                ColumnaTabla("plato", "Plato", ancho=220),
                ColumnaTabla("cant", "Cant.", ancho=60, anclaje="center", numerica=True),
                ColumnaTabla("notas", "Notas de cocina", ancho=220),
                ColumnaTabla("estado", "Estado", ancho=130, anclaje="center"),
                ColumnaTabla("hora", "Actualizado", ancho=140, anclaje="center"),
            ),
            altura=14,
        )
        self._tabla.grid(row=0, column=0, sticky="nsew")
        self._tabla.tree.bind(
            "<FocusIn>",
            lambda _e: marco_tabla.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla.tree.bind(
            "<FocusOut>",
            lambda _e: marco_tabla.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

    def _renderizar_pills_filtro(self) -> None:
        for hijo in self._barra_pills.winfo_children():
            hijo.destroy()

        for clave, etiqueta in self._OPCIONES_FILTRO:
            es_activo = clave == self._filtro_actual
            PillButton(
                self._barra_pills,
                texto=etiqueta,
                variante="primary_soft" if es_activo else "secondary",
                altura=30,
                radio=15,
                pad_x=13,
                bg_padre=PALETA["fondo"],
                command=lambda c=clave: self._seleccionar_filtro(c),
            ).pack(side="left", padx=(0, 6))

    def _seleccionar_filtro(self, clave: str) -> None:
        if clave == self._filtro_actual:
            return
        self._filtro_actual = clave
        self._renderizar_pills_filtro()
        self.refrescar()

    def _estados_filtro(self) -> tuple[EstadoItemPedido, ...]:
        if self._filtro_actual == "REGISTRADO":
            return (EstadoItemPedido.REGISTRADO,)
        if self._filtro_actual == "EN_PREPARACION":
            return (EstadoItemPedido.EN_PREPARACION,)
        if self._filtro_actual == "LISTO":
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
        total = len(visibles)
        self._resumen_var.set("1 plato en lista" if total == 1 else f"{total} platos en lista")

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
