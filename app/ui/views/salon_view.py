"""Vista modular de Salón / Mesas con tarjetas redondeadas modernas y estado en vivo."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from app.domain.enums import EstadoMesa, EventoDominio, RolUsuario
from app.domain.models import Mesa, Pedido, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.icons import obtener_icono_outline
from app.ui.components.widgets import (
    KPIStatCard,
    ModernDropdown,
    PillButton,
    RoundedCard,
    ScrollableFrame,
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


class SalonView(ttk.Frame):
    """Muestra las mesas activas, su estado actual y accesos rápidos por rol."""

    _OPCIONES_FILTRO: list[tuple[str, str]] = [
        ("TODOS", "Todos los estados"),
        ("DISPONIBLE", "Disponible"),
        ("OCUPADA", "Ocupada"),
        ("POR_COBRAR", "Por cobrar"),
    ]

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
        self._filtro_estado = "TODOS"
        self._resumen_var = tk.StringVar(value="")

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # Cabecera de la vista
        header = SectionHeader(
            self,
            titulo="Salón y Mesas",
            subtitulo="Estado en vivo de mesas, pedidos activos y solicitudes de cuenta",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))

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

        # Tarjetas de resumen (KPIs)
        kpi_frame = tk.Frame(self, bg=PALETA["fondo"])
        kpi_frame.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        for idx in range(3):
            kpi_frame.columnconfigure(idx, weight=1, uniform="kpi_col")

        self._kpi_disponibles = KPIStatCard(
            kpi_frame,
            etiqueta="Disponibles",
            valor="0",
            subtitulo="Listas para asignar",
            acento=PALETA["exito_acento"],
            fondo=PALETA["exito_suave"],
            icono="check_circle",
        )
        self._kpi_disponibles.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self._kpi_ocupadas = KPIStatCard(
            kpi_frame,
            etiqueta="Ocupadas",
            valor="0",
            subtitulo="Con servicio en curso",
            acento=PALETA["advertencia_acento"],
            fondo=PALETA["advertencia_suave"],
            icono="clock",
        )
        self._kpi_ocupadas.grid(row=0, column=1, sticky="ew", padx=8)

        self._kpi_por_cobrar = KPIStatCard(
            kpi_frame,
            etiqueta="Por cobrar",
            valor="0",
            subtitulo="Cuenta solicitada",
            acento=PALETA["peligro_acento"],
            fondo=PALETA["peligro_suave"],
            icono="receipt",
        )
        self._kpi_por_cobrar.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        # Barra de filtros estilizada
        filtros = tk.Frame(self, bg=PALETA["fondo"])
        filtros.grid(row=2, column=0, sticky="ew", pady=(2, ESPACIADO["md"]))

        tk.Label(
            filtros,
            text="Filtrar por estado",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).pack(side="left", padx=(0, 10))

        self._dropdown_estado = ModernDropdown(
            filtros,
            opciones=self._OPCIONES_FILTRO,
            valor_inicial=self._filtro_estado,
            al_cambiar=self._al_cambiar_filtro,
            ancho=196,
            altura=34,
            bg_padre=PALETA["fondo"],
        )
        self._dropdown_estado.pack(side="left")

        tk.Label(
            filtros,
            textvariable=self._resumen_var,
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        # Grilla desplazable de tarjetas de mesas
        self._scroll = ScrollableFrame(self, bg=PALETA["fondo"])
        self._scroll.grid(row=3, column=0, sticky="nsew")

    def _al_cambiar_filtro(self, nuevo_estado: str) -> None:
        self._filtro_estado = nuevo_estado
        self.refrescar()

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

        if self._filtro_estado != "TODOS":
            mesas_filtradas = [m for m in mesas if m.estado.value == self._filtro_estado]
        else:
            mesas_filtradas = list(mesas)

        total = len(mesas_filtradas)
        etiqueta_total = "1 mesa" if total == 1 else f"{total} mesas"
        self._resumen_var.set(f"Mostrando {etiqueta_total}")

        self._renderizar_tarjetas(mesas_filtradas, mapa_pedidos)

    def _renderizar_tarjetas(
        self,
        mesas: list[Mesa],
        mapa_pedidos: dict[str, Pedido],
    ) -> None:
        contenedor = self._scroll.interior
        for hijo in contenedor.winfo_children():
            hijo.destroy()

        if not mesas:
            vacio = RoundedCard(
                contenedor,
                padding=28,
                radio=14,
                bg_padre=PALETA["fondo"],
                sombra=False,
            )
            vacio.pack(fill="x", padx=4, pady=12)
            tk.Label(
                vacio.body,
                text="No hay mesas que coincidan con el filtro seleccionado.",
                bg=PALETA["superficie"],
                fg=PALETA["texto_secundario"],
                font=(FAMILIA_FUENTE, 10),
            ).pack(pady=8)
            return

        columnas = 3
        for col in range(columnas):
            contenedor.columnconfigure(col, weight=1, uniform="mesa_col")

        puede_operar_pedidos = self._sesion.rol in (
            RolUsuario.ADMIN,
            RolUsuario.MOZO,
        )
        puede_cobrar = self._sesion.rol in (RolUsuario.ADMIN, RolUsuario.CAJERO)

        colores_acento = {
            EstadoMesa.DISPONIBLE: PALETA["exito_acento"],
            EstadoMesa.OCUPADA: PALETA["advertencia_acento"],
            EstadoMesa.POR_COBRAR: PALETA["peligro_acento"],
        }

        ico_pin = obtener_icono_outline(
            "map_pin", color=PALETA["texto_secundario"], tamano=13, grosor=1.7
        )
        ico_users = obtener_icono_outline(
            "users", color=PALETA["texto_secundario"], tamano=13, grosor=1.7
        )

        for idx, mesa in enumerate(mesas):
            fila = idx // columnas
            col = idx % columnas
            pedido = mapa_pedidos.get(mesa.id)

            tarjeta = RoundedCard(
                contenedor,
                padding=14,
                radio=14,
                bg_padre=PALETA["fondo"],
                bg_card=PALETA["superficie"],
                borde=PALETA["borde"],
                acento_superior=colores_acento.get(mesa.estado, PALETA["borde"]),
                alto_acento=4,
                sombra=True,
            )
            tarjeta.grid(
                row=fila,
                column=col,
                sticky="nsew",
                padx=6,
                pady=5,
            )

            # 1) Cabecera: nombre de mesa + badge pill de estado
            cabecera = tk.Frame(tarjeta.body, bg=PALETA["superficie"])
            cabecera.pack(fill="x", pady=(0, 8))

            tk.Label(
                cabecera,
                text=f"Mesa {mesa.numero}",
                bg=PALETA["superficie"],
                fg=PALETA["texto"],
                font=(FAMILIA_DISPLAY, 13, "bold"),
                anchor="w",
            ).pack(side="left")

            StatusBadge(
                cabecera,
                mesa.estado.value,
                bg_padre=PALETA["superficie"],
            ).pack(side="right")

            # 2) Chips compactos de ubicación y capacidad con iconos outline
            chips = tk.Frame(tarjeta.body, bg=PALETA["superficie"])
            chips.pack(fill="x", pady=(0, 9))

            self._crear_chip_meta(chips, mesa.ubicacion, ico_pin).pack(
                side="left", padx=(0, 8)
            )
            self._crear_chip_meta(
                chips,
                f"{mesa.capacidad} personas",
                ico_users,
            ).pack(side="left")

            # 3) Información de pedido activo o estado libre
            info_pedido = tk.Frame(tarjeta.body, bg=PALETA["superficie"])
            info_pedido.pack(fill="x", pady=(0, 9))

            if pedido is not None:
                tk.Label(
                    info_pedido,
                    text=f"Pedido {obtener_etiqueta_estado(pedido.estado.value)}",
                    bg=PALETA["superficie"],
                    fg=PALETA["texto_secundario"],
                    font=(FAMILIA_FUENTE, 9),
                ).pack(side="left")

                tk.Label(
                    info_pedido,
                    text=formatear_moneda(pedido.total),
                    bg=PALETA["superficie"],
                    fg=PALETA["texto"],
                    font=(FAMILIA_DISPLAY, 11, "bold"),
                ).pack(side="right")
            else:
                tk.Label(
                    info_pedido,
                    text="Sin pedido activo",
                    bg=PALETA["superficie"],
                    fg=PALETA["texto_terciario"],
                    font=(FAMILIA_FUENTE, 9),
                ).pack(side="left")

            # 4) Divisor sutil + acciones compactas redondeadas
            tk.Frame(tarjeta.body, bg=PALETA["borde_suave"], height=1).pack(
                fill="x", pady=(0, 9)
            )

            acciones = tk.Frame(tarjeta.body, bg=PALETA["superficie"])
            acciones.pack(fill="x")

            if puede_operar_pedidos and self._al_abrir_pedidos is not None:
                es_disponible = mesa.estado == EstadoMesa.DISPONIBLE
                PillButton(
                    acciones,
                    texto="Abrir pedido" if es_disponible else "Ver pedido",
                    icono="plus" if es_disponible else "arrow_right",
                    icono_derecha=not es_disponible,
                    variante="primary" if es_disponible else "primary_soft",
                    altura=30,
                    radio=8,
                    pad_x=11,
                    bg_padre=PALETA["superficie"],
                    command=lambda mid=mesa.id: self._al_abrir_pedidos(mid),  # type: ignore[misc]
                ).pack(side="left", padx=(0, 6))

            if puede_operar_pedidos and mesa.estado == EstadoMesa.OCUPADA:
                PillButton(
                    acciones,
                    texto="Pedir cuenta",
                    variante="warning",
                    altura=30,
                    radio=8,
                    pad_x=10,
                    bg_padre=PALETA["superficie"],
                    command=lambda m=mesa: self._solicitar_cuenta(m),
                ).pack(side="left", padx=(0, 6))

            if puede_operar_pedidos and mesa.estado == EstadoMesa.POR_COBRAR:
                PillButton(
                    acciones,
                    texto="Reabrir",
                    icono="reopen",
                    variante="secondary",
                    altura=30,
                    radio=8,
                    pad_x=10,
                    bg_padre=PALETA["superficie"],
                    command=lambda m=mesa: self._reabrir_mesa(m),
                ).pack(side="left", padx=(0, 6))

            if puede_cobrar and pedido is not None and self._al_ir_a_caja is not None:
                PillButton(
                    acciones,
                    texto="Cobrar",
                    variante="success",
                    altura=30,
                    radio=8,
                    pad_x=11,
                    bg_padre=PALETA["superficie"],
                    command=lambda pid=pedido.id: self._al_ir_a_caja(pid),  # type: ignore[misc]
                ).pack(side="right")

    @staticmethod
    def _crear_chip_meta(
        parent: tk.Misc,
        texto: str,
        icono: Any,
    ) -> tk.Frame:
        chip = tk.Frame(
            parent,
            bg=PALETA["superficie_alt"],
            padx=8,
            pady=4,
            bd=0,
            highlightthickness=0,
        )
        if icono is not None:
            tk.Label(
                chip,
                image=icono,
                bg=PALETA["superficie_alt"],
                bd=0,
            ).pack(side="left", padx=(0, 5))
        tk.Label(
            chip,
            text=texto,
            bg=PALETA["superficie_alt"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(side="left")
        return chip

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
