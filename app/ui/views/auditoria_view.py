"""Vista modular exclusiva de Auditoría Operativa (solo rol ADMIN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio
from app.domain.models import SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, SectionHeader
from app.ui.theme import ESPACIADO, obtener_etiqueta_estado


class AuditoriaView(ttk.Frame):
    """Consulta trazable de actividad operativa y eventos de seguridad (solo ADMIN)."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion

        self._aud_entidad_var = tk.StringVar(value="TODAS")
        self._aud_solo_operativa_var = tk.BooleanVar(value=True)

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = SectionHeader(
            self,
            titulo="Auditoría de Actividad",
            subtitulo="Seguimiento de pedidos, mesas atendidas, cobros y acciones administrativas",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Recargar auditoría",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        filtros = ttk.Frame(self, style="Fondo.TFrame")
        filtros.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))

        ttk.Label(filtros, text="Entidad:", style="TLabel").pack(side="left", padx=(0, 6))
        combo = ttk.Combobox(
            filtros,
            textvariable=self._aud_entidad_var,
            state="readonly",
            width=20,
            values=(
                "TODAS",
                "pedidos",
                "detalle_pedidos",
                "pagos",
                "mesas",
                "categorias",
                "platos",
                "usuarios",
                "seguridad",
            ),
        )
        combo.pack(side="left", padx=(0, ESPACIADO["md"]))
        combo.bind("<<ComboboxSelected>>", lambda _e: self.refrescar())

        ttk.Checkbutton(
            filtros,
            text="Solo actividad operativa (ocultar inicios/cierres de sesión)",
            variable=self._aud_solo_operativa_var,
            command=self.refrescar,
        ).pack(side="left")

        card = CardFrame(self)
        card.grid(row=2, column=0, sticky="nsew")
        card.body.columnconfigure(0, weight=1)
        card.body.rowconfigure(0, weight=1)

        self._tabla_auditoria = SortableTable(
            card.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=145),
                ColumnaTabla("usuario", "Usuario", ancho=165),
                ColumnaTabla("rol", "Rol", ancho=100, anclaje="center"),
                ColumnaTabla("mesa", "Mesa", ancho=75, anclaje="center"),
                ColumnaTabla("entidad", "Pedido / Entidad", ancho=135),
                ColumnaTabla("accion", "Acción", ancho=155),
                ColumnaTabla("detalle", "Detalle", ancho=260),
            ),
            altura=16,
        )
        self._tabla_auditoria.grid(row=0, column=0, sticky="nsew")

    def refrescar(self) -> None:
        entidad = self._aud_entidad_var.get()
        solo_operativa = self._aud_solo_operativa_var.get() and entidad != "seguridad"
        eventos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auditoria.listar_eventos(
                self._controller.servicios.auth,
                entidad=None if entidad == "TODAS" else entidad,
                solo_operativa=solo_operativa,
                limite=200,
            ),
            parent=self,
        )
        if eventos is None:
            return

        filas = []
        for ev in eventos:
            rol_txt = (
                obtener_etiqueta_estado(ev.rol_usuario.value) if ev.rol_usuario else "—"
            )
            mesa_txt = f"Mesa {ev.mesa_numero}" if ev.mesa_numero is not None else "—"
            if ev.pedido_relacionado_id:
                entidad_txt = f"Pedido #{ev.pedido_relacionado_id[:8]}"
            else:
                entidad_txt = ev.entidad.replace("_", " ").title()
            accion_txt = ev.accion.replace("_", " ").capitalize()
            detalle_txt = ev.detalle
            if ev.estado_anterior or ev.estado_nuevo:
                transicion = f"[{ev.estado_anterior or '—'} → {ev.estado_nuevo or '—'}]"
                detalle_txt = f"{transicion} {detalle_txt}".strip()
            filas.append(
                (
                    ev.id,
                    (
                        ev.creado_en.replace("T", " ")[:19],
                        ev.usuario_nombre_mostrar,
                        rol_txt,
                        mesa_txt,
                        entidad_txt,
                        accion_txt,
                        detalle_txt,
                    ),
                )
            )
        self._tabla_auditoria.cargar_filas(filas)

    def al_evento_dominio(self, _evento: EventoDominio, _payload: dict[str, Any]) -> None:
        self.refrescar()
