"""Vista modular exclusiva de Administración de Mesas y Usuarios (solo rol ADMIN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio, RolUsuario
from app.domain.models import Mesa, SesionActiva, Usuario
from app.ui.app_controller import AppController
from app.ui.components.dialogs import mostrar_advertencia
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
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
    obtener_etiqueta_estado,
)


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
        self._rol_actual = RolUsuario.MOZO.value
        self._conteo_mesas_var = tk.StringVar(value="")
        self._conteo_usuarios_var = tk.StringVar(value="")
        self._refs_img: list[Any] = []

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
        self.columnconfigure(0, weight=4)
        self.columnconfigure(1, weight=6)
        self.rowconfigure(1, weight=1)

        # Cabecera principal
        header = SectionHeader(
            self,
            titulo="Mesas y Usuarios",
            subtitulo="Configure las mesas del restaurante y administre usuarios y roles",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))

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

        # --------------------------------------------------------------
        # Panel izquierdo: Gestión de Mesas
        # --------------------------------------------------------------
        card_mesas = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_mesas.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        card_mesas.body.columnconfigure(0, weight=1)
        card_mesas.body.rowconfigure(1, weight=1)

        cab_mesas = tk.Frame(card_mesas.body, bg=PALETA["superficie"])
        cab_mesas.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(cab_mesas, "salon").pack(side="left", padx=(0, 10))
        tk.Label(
            cab_mesas,
            text="Gestión de Mesas",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")
        tk.Label(
            cab_mesas,
            textvariable=self._conteo_mesas_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_mesas = RoundedCard(
            card_mesas.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_mesas.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        marco_mesas.body.columnconfigure(0, weight=1)
        marco_mesas.body.rowconfigure(0, weight=1)

        self._tabla_mesas = SortableTable(
            marco_mesas.body,
            columnas=(
                ColumnaTabla("numero", "N°", ancho=46, anclaje="center", numerica=True),
                ColumnaTabla("capacidad", "Cap.", ancho=50, anclaje="center", numerica=True),
                ColumnaTabla("ubicacion", "Ubicación", ancho=115),
                ColumnaTabla("estado", "Estado", ancho=86, anclaje="center"),
                ColumnaTabla("activo", "Act.", ancho=50, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_mesa,
        )
        self._tabla_mesas.grid(row=0, column=0, sticky="nsew")
        self._tabla_mesas.tree.bind(
            "<FocusIn>",
            lambda _e: marco_mesas.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_mesas.tree.bind(
            "<FocusOut>",
            lambda _e: marco_mesas.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Divisor + formulario de mesa
        tk.Frame(card_mesas.body, bg=PALETA["borde_suave"], height=1).grid(
            row=2, column=0, sticky="ew", pady=(0, 10)
        )

        form_mesa = tk.Frame(card_mesas.body, bg=PALETA["superficie"])
        form_mesa.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        form_mesa.columnconfigure(0, weight=1)
        form_mesa.columnconfigure(1, weight=1)

        blk_mnum = tk.Frame(form_mesa, bg=PALETA["superficie"])
        blk_mnum.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))
        tk.Label(
            blk_mnum,
            text="Número de mesa",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_mesa_num = ModernEntry(
            blk_mnum,
            placeholder="Ej. 9",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_mesa_num.pack(fill="x")

        blk_mcap = tk.Frame(form_mesa, bg=PALETA["superficie"])
        blk_mcap.grid(row=0, column=1, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_mcap,
            text="Capacidad (personas)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_mesa_cap = ModernEntry(
            blk_mcap,
            placeholder="4",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_mesa_cap.establecer_valor("4")
        self._entry_mesa_cap.pack(fill="x")

        blk_mubic = tk.Frame(form_mesa, bg=PALETA["superficie"])
        blk_mubic.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Label(
            blk_mubic,
            text="Ubicación",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_mesa_ubic = ModernEntry(
            blk_mubic,
            placeholder="Salón Principal / Terraza...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_mesa_ubic.establecer_valor("Salón Principal")
        self._entry_mesa_ubic.pack(fill="x")

        btns_m = tk.Frame(card_mesas.body, bg=PALETA["superficie"])
        btns_m.grid(row=4, column=0, sticky="ew")

        PillButton(
            btns_m,
            texto="Crear mesa",
            icono="plus",
            variante="primary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._crear_mesa,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_m,
            texto="Guardar",
            variante="secondary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._guardar_mesa,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_m,
            texto="Act/Desact",
            variante="warning",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._toggle_mesa,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel derecho: Gestión de Usuarios
        # --------------------------------------------------------------
        card_usr = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_usr.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        card_usr.body.columnconfigure(0, weight=1)
        card_usr.body.rowconfigure(1, weight=1)

        cab_usr = tk.Frame(card_usr.body, bg=PALETA["superficie"])
        cab_usr.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self._crear_icono_cabecera(
            cab_usr,
            "admin",
            color=PALETA["exito"],
            fondo=PALETA["exito_suave"],
        ).pack(side="left", padx=(0, 10))

        tk.Label(
            cab_usr,
            text="Gestión de Usuarios",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_usr,
            textvariable=self._conteo_usuarios_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_usr = RoundedCard(
            card_usr.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_usr.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        marco_usr.body.columnconfigure(0, weight=1)
        marco_usr.body.rowconfigure(0, weight=1)

        self._tabla_usuarios = SortableTable(
            marco_usr.body,
            columnas=(
                ColumnaTabla("username", "Usuario", ancho=95),
                ColumnaTabla("nombres", "Nombres", ancho=105),
                ColumnaTabla("apellidos", "Apellidos", ancho=105),
                ColumnaTabla("rol", "Rol", ancho=100, anclaje="center"),
                ColumnaTabla("activo", "Estado", ancho=68, anclaje="center"),
            ),
            altura=10,
            al_seleccionar=self._al_seleccionar_usuario,
        )
        self._tabla_usuarios.grid(row=0, column=0, sticky="nsew")
        self._tabla_usuarios.tree.bind(
            "<FocusIn>",
            lambda _e: marco_usr.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_usuarios.tree.bind(
            "<FocusOut>",
            lambda _e: marco_usr.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # Divisor + formulario de usuario
        tk.Frame(card_usr.body, bg=PALETA["borde_suave"], height=1).grid(
            row=2, column=0, sticky="ew", pady=(0, 10)
        )

        form_usr = tk.Frame(card_usr.body, bg=PALETA["superficie"])
        form_usr.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        form_usr.columnconfigure(0, weight=1)
        form_usr.columnconfigure(1, weight=1)

        # Fila 1: Username + Rol
        blk_user = tk.Frame(form_usr, bg=PALETA["superficie"])
        blk_user.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))
        tk.Label(
            blk_user,
            text="Usuario (username)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_usr_username = ModernEntry(
            blk_user,
            placeholder="ej. mozo_carlos",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_usr_username.pack(fill="x")

        blk_rol = tk.Frame(form_usr, bg=PALETA["superficie"])
        blk_rol.grid(row=0, column=1, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_rol,
            text="Rol",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        opciones_rol = [(r.value, obtener_etiqueta_estado(r.value)) for r in RolUsuario]
        self._dropdown_rol = ModernDropdown(
            blk_rol,
            opciones=opciones_rol,
            valor_inicial=self._rol_actual,
            al_cambiar=self._al_cambiar_rol,
            ancho=160,
            altura=32,
            bg_padre=PALETA["superficie"],
            icono_izq="admin",
        )
        self._dropdown_rol.pack(fill="x")

        # Fila 2: Nombres + Apellidos
        blk_nom = tk.Frame(form_usr, bg=PALETA["superficie"])
        blk_nom.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(0, 8))
        tk.Label(
            blk_nom,
            text="Nombres",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_usr_nombres = ModernEntry(
            blk_nom,
            placeholder="Nombres...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_usr_nombres.pack(fill="x")

        blk_ape = tk.Frame(form_usr, bg=PALETA["superficie"])
        blk_ape.grid(row=1, column=1, sticky="ew", pady=(0, 8))
        tk.Label(
            blk_ape,
            text="Apellidos",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_usr_apellidos = ModernEntry(
            blk_ape,
            placeholder="Apellidos...",
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_usr_apellidos.pack(fill="x")

        # Fila 3: Contraseña
        blk_pass = tk.Frame(form_usr, bg=PALETA["superficie"])
        blk_pass.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Label(
            blk_pass,
            text="Contraseña (para nuevo usuario o cambio de clave)",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
        ).pack(anchor="w", pady=(0, 3))
        self._entry_usr_pass = ModernEntry(
            blk_pass,
            placeholder="••••••••",
            es_clave=True,
            altura=32,
            radio=8,
            bg_padre=PALETA["superficie"],
        )
        self._entry_usr_pass.pack(fill="x")

        # Botones de usuario
        btns_u = tk.Frame(card_usr.body, bg=PALETA["superficie"])
        btns_u.grid(row=4, column=0, sticky="ew")

        PillButton(
            btns_u,
            texto="Crear",
            icono="plus",
            variante="primary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._crear_usuario,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_u,
            texto="Guardar datos",
            variante="secondary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._guardar_usuario,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_u,
            texto="Cambiar clave",
            variante="secondary",
            altura=31,
            radio=8,
            pad_x=11,
            bg_padre=PALETA["superficie"],
            command=self._cambiar_clave_usuario,
        ).pack(side="left", padx=(0, 6))

        PillButton(
            btns_u,
            texto="Act/Desact",
            variante="warning",
            altura=31,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._toggle_usuario,
        ).pack(side="right")

    def _al_cambiar_rol(self, rol: str) -> None:
        self._rol_actual = rol

    def refrescar(self) -> None:
        mesas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.listar_mesas(solo_activas=None),
            parent=self,
        )
        if mesas is not None:
            self._mesas = {m.id: m for m in mesas}
            total_m = len(mesas)
            self._conteo_mesas_var.set("1 mesa" if total_m == 1 else f"{total_m} mesas")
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
            total_u = len(usuarios)
            self._conteo_usuarios_var.set("1 usuario" if total_u == 1 else f"{total_u} usuarios")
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
        self._entry_mesa_num.establecer_valor(str(m.numero))
        self._entry_mesa_cap.establecer_valor(str(m.capacidad))
        self._entry_mesa_ubic.establecer_valor(m.ubicacion)

    def _crear_mesa(self) -> None:
        try:
            numero = int(self._entry_mesa_num.obtener_valor().strip())
            capacidad = int(self._entry_mesa_cap.obtener_valor().strip())
        except ValueError:
            mostrar_advertencia(self, "Número y capacidad deben ser enteros positivos.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.crear_mesa(
                numero=numero,
                capacidad=capacidad,
                ubicacion=self._entry_mesa_ubic.obtener_valor(),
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
            numero = int(self._entry_mesa_num.obtener_valor().strip())
            capacidad = int(self._entry_mesa_cap.obtener_valor().strip())
        except ValueError:
            mostrar_advertencia(self, "Número y capacidad deben ser enteros positivos.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.actualizar_mesa(
                mid,
                numero=numero,
                capacidad=capacidad,
                ubicacion=self._entry_mesa_ubic.obtener_valor(),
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
        self._entry_usr_username.establecer_valor(u.username)
        self._entry_usr_nombres.establecer_valor(u.nombres)
        self._entry_usr_apellidos.establecer_valor(u.apellidos)
        self._rol_actual = u.rol.value
        self._dropdown_rol.actualizar_opciones(
            [(r.value, obtener_etiqueta_estado(r.value)) for r in RolUsuario],
            self._rol_actual,
        )
        self._entry_usr_pass.establecer_valor("")

    def _crear_usuario(self) -> None:
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.crear_usuario(
                username=self._entry_usr_username.obtener_valor(),
                nombres=self._entry_usr_nombres.obtener_valor(),
                apellidos=self._entry_usr_apellidos.obtener_valor(),
                password=self._entry_usr_pass.obtener_valor(),
                rol=RolUsuario(self._rol_actual),
            ),
            parent=self,
            mensaje_exito="Usuario creado.",
        )
        if res is not None:
            self._entry_usr_pass.establecer_valor("")
            self.refrescar()

    def _guardar_usuario(self) -> None:
        uid = self._tabla_usuarios.obtener_id_seleccionado()
        if uid is None:
            mostrar_advertencia(self, "Seleccione un usuario.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.actualizar_usuario(
                uid,
                nombres=self._entry_usr_nombres.obtener_valor(),
                apellidos=self._entry_usr_apellidos.obtener_valor(),
                rol=RolUsuario(self._rol_actual),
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
        nueva = self._entry_usr_pass.obtener_valor()
        if not nueva:
            mostrar_advertencia(self, "Ingrese la nueva contraseña en el campo correspondiente.")
            return
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.cambiar_password(uid, nueva),
            parent=self,
            mensaje_exito="Contraseña actualizada.",
        )
        self._entry_usr_pass.establecer_valor("")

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
