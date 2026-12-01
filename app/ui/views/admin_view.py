"""Vista modular exclusiva de Administración de Mesas y Usuarios (solo rol ADMIN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, RolUsuario
from app.domain.models import Mesa, SesionActiva, Usuario
from app.ui.app_controller import AppController
from app.ui.components.dialogs import mostrar_advertencia
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, SectionHeader
from app.ui.theme import ESPACIADO, obtener_etiqueta_estado


class AdminView(ttk.Frame):
    """Gestión administrativa de mesas del salón y cuentas de usuario."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._mesas: dict[str, Mesa] = {}
        self._usuarios: dict[str, Usuario] = {}

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=2)
        self.columnconfigure(1, weight=3)
        self.rowconfigure(1, weight=1)

        header = SectionHeader(
            self,
            titulo="Mesas y Usuarios",
            subtitulo="Configure las mesas del restaurante y administre usuarios y roles",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Actualizar",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # Mesas
        card_mesas = CardFrame(self, titulo="Gestión de Mesas")
        card_mesas.grid(row=1, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]))
        card_mesas.body.columnconfigure(1, weight=1)
        card_mesas.body.rowconfigure(0, weight=1)

        self._tabla_mesas = SortableTable(
            card_mesas.body,
            columnas=(
                ColumnaTabla("numero", "N°", ancho=50, anclaje="center", numerica=True),
                ColumnaTabla("capacidad", "Cap.", ancho=55, anclaje="center", numerica=True),
                ColumnaTabla("ubicacion", "Ubicación", ancho=125),
                ColumnaTabla("estado", "Estado", ancho=90, anclaje="center"),
                ColumnaTabla("activo", "Act.", ancho=55, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_mesa,
        )
        self._tabla_mesas.grid(
            row=0, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._mesa_num_var = tk.StringVar()
        self._mesa_cap_var = tk.StringVar(value="4")
        self._mesa_ubic_var = tk.StringVar(value="Salón Principal")

        ttk.Label(card_mesas.body, text="Número:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_num_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(card_mesas.body, text="Capacidad:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_cap_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_mesas.body, text="Ubicación:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_mesas.body, textvariable=self._mesa_ubic_var).grid(row=3, column=1, sticky="ew", pady=2)

        btns_m = ttk.Frame(card_mesas.body, style="Card.TFrame")
        btns_m.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_m, text="Crear mesa", style="Primary.TButton", command=self._crear_mesa).pack(side="left", padx=(0, 4))
        ttk.Button(btns_m, text="Guardar", style="Secondary.TButton", command=self._guardar_mesa).pack(side="left", padx=(0, 4))
        ttk.Button(btns_m, text="Act/Desact", style="Warning.TButton", command=self._toggle_mesa).pack(side="right")

        # Usuarios
        card_usr = CardFrame(self, titulo="Gestión de Usuarios")
        card_usr.grid(row=1, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0))
        card_usr.body.columnconfigure(1, weight=1)
        card_usr.body.rowconfigure(0, weight=1)

        self._tabla_usuarios = SortableTable(
            card_usr.body,
            columnas=(
                ColumnaTabla("username", "Usuario", ancho=100),
                ColumnaTabla("nombres", "Nombres", ancho=115),
                ColumnaTabla("apellidos", "Apellidos", ancho=115),
                ColumnaTabla("rol", "Rol", ancho=110, anclaje="center"),
                ColumnaTabla("activo", "Estado", ancho=70, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_usuario,
        )
        self._tabla_usuarios.grid(
            row=0, column=0, columnspan=2, sticky="nsew", pady=(0, ESPACIADO["sm"])
        )

        self._usr_username_var = tk.StringVar()
        self._usr_nombres_var = tk.StringVar()
        self._usr_apellidos_var = tk.StringVar()
        self._usr_rol_var = tk.StringVar(value=RolUsuario.MOZO.value)
        self._usr_pass_var = tk.StringVar()

        ttk.Label(card_usr.body, text="Username:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_username_var).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Nombres:", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_nombres_var).grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Apellidos:", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_apellidos_var).grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Rol:", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Combobox(
            card_usr.body,
            textvariable=self._usr_rol_var,
            state="readonly",
            values=tuple(r.value for r in RolUsuario),
        ).grid(row=4, column=1, sticky="ew", pady=2)
        ttk.Label(card_usr.body, text="Contraseña (nuevo/cambio):", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        ttk.Entry(card_usr.body, textvariable=self._usr_pass_var, show="•").grid(row=5, column=1, sticky="ew", pady=2)

        btns_u = ttk.Frame(card_usr.body, style="Card.TFrame")
        btns_u.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(ESPACIADO["sm"], 0))
        ttk.Button(btns_u, text="Crear", style="Primary.TButton", command=self._crear_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Guardar datos", style="Secondary.TButton", command=self._guardar_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Cambiar clave", style="Secondary.TButton", command=self._cambiar_clave_usuario).pack(side="left", padx=(0, 4))
        ttk.Button(btns_u, text="Act/Desact", style="Warning.TButton", command=self._toggle_usuario).pack(side="right")

    def refrescar(self) -> None:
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
            self.refrescar()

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
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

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
            self.refrescar()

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
            self.refrescar()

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
            self.refrescar()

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
            self.refrescar()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (EventoDominio.MESA_ACTUALIZADA, EventoDominio.USUARIO_ACTUALIZADO):
            self.refrescar()
