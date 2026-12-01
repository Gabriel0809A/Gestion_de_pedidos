"""Contenedor principal de navegación modular filtrada por rol."""

from __future__ import annotations

from datetime import datetime
import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, RolUsuario
from app.domain.models import SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion
from app.ui.components.widgets import StatusBadge
from app.ui.theme import ESPACIADO, PALETA
from app.ui.views.admin_view import AdminView
from app.ui.views.auditoria_view import AuditoriaView
from app.ui.views.caja_view import CajaView
from app.ui.views.cocina_view import CocinaView
from app.ui.views.menu_view import MenuView
from app.ui.views.pedidos_view import PedidosView
from app.ui.views.salon_view import SalonView


class MainShell(ttk.Frame):
    """Ventana operativa con barra superior, menú lateral por rol y área de vistas."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._clave_actual: str | None = None
        self._vista_activa: ttk.Frame | None = None
        self._botones_nav: dict[str, ttk.Button] = {}
        self._estado_barra_var = tk.StringVar(value="Listo.")

        self._secciones = self._definir_secciones_por_rol(sesion.rol)
        self._construir_ui()

        if self._secciones:
            self.mostrar_seccion(self._secciones[0][0])

    def _definir_secciones_por_rol(
        self, rol: RolUsuario
    ) -> list[tuple[str, str]]:
        if rol == RolUsuario.ADMIN:
            return [
                ("salon", "Salón y Mesas"),
                ("pedidos", "Toma de Pedidos"),
                ("cocina", "Monitor de Cocina"),
                ("caja", "Caja y Cobros"),
                ("menu", "Menú y Catálogo"),
                ("admin", "Mesas y Usuarios"),
                ("auditoria", "Auditoría"),
            ]
        if rol == RolUsuario.CAJERO:
            return [
                ("caja", "Caja y Cobros"),
                ("salon", "Consulta de Mesas"),
            ]
        if rol == RolUsuario.MOZO:
            return [
                ("salon", "Salón y Mesas"),
                ("pedidos", "Toma de Pedidos"),
            ]
        return [
            ("cocina", "Monitor de Cocina"),
            ("salon", "Consulta de Salón"),
        ]

    def _construir_ui(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        # Barra superior
        header = ttk.Frame(self, style="Header.TFrame", padding=(ESPACIADO["lg"], ESPACIADO["md"]))
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.columnconfigure(1, weight=1)

        ttk.Label(
            header,
            text="Restaurante — Sistema de Gestión de Pedidos",
            style="HeaderTitulo.TLabel",
        ).grid(row=0, column=0, sticky="w")

        derecha = ttk.Frame(header, style="Header.TFrame")
        derecha.grid(row=0, column=2, sticky="e")

        ttk.Label(
            derecha,
            text=self._sesion.usuario.nombre_mostrar,
            style="HeaderTexto.TLabel",
        ).pack(side="left", padx=(0, ESPACIADO["sm"]))

        badge_rol = StatusBadge(derecha, self._sesion.rol.value)
        badge_rol.pack(side="left", padx=(0, ESPACIADO["md"]))

        ttk.Button(
            derecha,
            text="Cerrar sesión",
            style="Secondary.TButton",
            command=self._confirmar_logout,
        ).pack(side="left")

        # Barra lateral
        sidebar_border = tk.Frame(
            self,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            width=210,
        )
        sidebar_border.grid(row=1, column=0, sticky="ns")
        sidebar_border.grid_propagate(False)

        sidebar = ttk.Frame(
            sidebar_border,
            style="Sidebar.TFrame",
            padding=(ESPACIADO["sm"], ESPACIADO["md"]),
        )
        sidebar.pack(fill="both", expand=True)

        ttk.Label(
            sidebar,
            text="NAVEGACIÓN",
            style="CardSecundario.TLabel",
        ).pack(anchor="w", padx=ESPACIADO["sm"], pady=(0, ESPACIADO["sm"]))

        for clave, titulo in self._secciones:
            boton = ttk.Button(
                sidebar,
                text=titulo,
                style="Nav.TButton",
                command=lambda c=clave: self.mostrar_seccion(c),
            )
            boton.pack(fill="x", pady=2)
            self._botones_nav[clave] = boton

        # Área principal de vistas
        self._contenedor_vista = ttk.Frame(
            self,
            style="Fondo.TFrame",
            padding=ESPACIADO["lg"],
        )
        self._contenedor_vista.grid(row=1, column=1, sticky="nsew")
        self._contenedor_vista.columnconfigure(0, weight=1)
        self._contenedor_vista.rowconfigure(0, weight=1)

        # Barra de estado inferior
        status_border = tk.Frame(
            self,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
        )
        status_border.grid(row=2, column=0, columnspan=2, sticky="ew")
        status_bar = ttk.Frame(
            status_border,
            style="StatusBar.TFrame",
            padding=(ESPACIADO["md"], ESPACIADO["xs"]),
        )
        status_bar.pack(fill="x")
        ttk.Label(
            status_bar,
            textvariable=self._estado_barra_var,
            style="CardSecundario.TLabel",
        ).pack(side="left")

    def mostrar_seccion(
        self,
        clave: str,
        *,
        mesa_id: str | None = None,
        pedido_id: str | None = None,
    ) -> None:
        """Cambia la vista activa en el área central."""
        claves_permitidas = {c for c, _ in self._secciones}
        if clave not in claves_permitidas:
            return

        if self._vista_activa is not None and self._vista_activa.winfo_exists():
            self._vista_activa.destroy()

        if clave == "salon":
            nueva: ttk.Frame = SalonView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
                al_abrir_pedidos=self.navegar_a_pedidos,
                al_ir_a_caja=self.navegar_a_caja,
            )
        elif clave == "pedidos":
            nueva = PedidosView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
                mesa_inicial_id=mesa_id,
            )
        elif clave == "cocina":
            nueva = CocinaView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
            )
        elif clave == "caja":
            nueva = CajaView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
                pedido_inicial_id=pedido_id,
            )
        elif clave == "menu":
            nueva = MenuView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
            )
        elif clave == "admin":
            nueva = AdminView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
            )
        else:
            nueva = AuditoriaView(
                self._controller,
                self._contenedor_vista,
                self._sesion,
            )

        self._vista_activa = nueva
        self._vista_activa.grid(row=0, column=0, sticky="nsew")
        self._clave_actual = clave

        for c, boton in self._botones_nav.items():
            boton.configure(style="NavActive.TButton" if c == clave else "Nav.TButton")

        self.actualizar_barra_estado(f"Vista activa: {clave.replace('_', ' ').title()}")

    def navegar_a_pedidos(self, mesa_id: str | None = None) -> None:
        self.mostrar_seccion("pedidos", mesa_id=mesa_id)

    def navegar_a_caja(self, pedido_id: str | None = None) -> None:
        self.mostrar_seccion("caja", pedido_id=pedido_id)

    def actualizar_barra_estado(self, texto: str) -> None:
        hora = datetime.now().strftime("%H:%M:%S")
        self._estado_barra_var.set(f"{texto}  •  Actualizado {hora}")

    def refrescar(self) -> None:
        vista = self._vista_activa
        if vista is not None and vista.winfo_exists():
            fn = getattr(vista, "refrescar", None)
            if callable(fn):
                fn()

    def al_evento_dominio(self, evento: EventoDominio, payload: dict[str, Any]) -> None:
        vista = self._vista_activa
        if vista is not None and vista.winfo_exists():
            fn = getattr(vista, "al_evento_dominio", None)
            if callable(fn):
                fn(evento, payload)
        self.actualizar_barra_estado(f"Evento: {evento.value.replace('_', ' ')}")

    def _confirmar_logout(self) -> None:
        if confirmar_accion(
            self,
            "¿Desea cerrar su sesión actual y volver a la pantalla de acceso?",
            titulo="Cerrar sesión",
        ):
            self._controller.cerrar_sesion()
