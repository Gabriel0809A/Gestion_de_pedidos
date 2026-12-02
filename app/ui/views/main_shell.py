"""Contenedor principal de navegación modular filtrada por rol con diseño minimalista."""

from __future__ import annotations

from datetime import datetime
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from app.domain.enums import EventoDominio, RolUsuario
from app.domain.models import SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import confirmar_accion
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
    render_rect_redondeado,
)
from app.ui.components.widgets import PillButton, RoundedCard, StatusBadge
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    FUENTES,
    PALETA,
    obtener_etiqueta_estado,
)
from app.ui.views.admin_view import AdminView
from app.ui.views.auditoria_view import AuditoriaView
from app.ui.views.caja_view import CajaView
from app.ui.views.cocina_view import CocinaView
from app.ui.views.menu_view import MenuView
from app.ui.views.pedidos_view import PedidosView
from app.ui.views.salon_view import SalonView


class _NavItem(tk.Canvas):
    """Ítem de navegación minimalista con icono outline y acento vertical terracota."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        clave: str,
        titulo: str,
        command: Callable[[], None],
        altura: int = 40,
    ) -> None:
        super().__init__(
            parent,
            height=altura,
            bg=PALETA["sidebar_bg"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._clave = clave
        self._titulo = titulo
        self._command = command
        self._altura = altura
        self._activo = False
        self._hover = False
        self._img_bg: Any = None
        self._img_bar: Any = None
        self._ico_normal = obtener_icono_outline(
            clave, color=PALETA["texto_secundario"], tamano=17, grosor=1.65
        )
        self._ico_activo = obtener_icono_outline(
            clave, color=PALETA["primario"], tamano=17, grosor=1.85
        )

        self.bind("<Configure>", lambda _e: self._redibujar())
        self.bind("<Enter>", self._al_entrar)
        self.bind("<Leave>", self._al_salir)
        self.bind("<Button-1>", lambda _e: self._command())

    def establecer_activo(self, activo: bool) -> None:
        if self._activo != activo:
            self._activo = activo
            self._redibujar()

    def _al_entrar(self, _e: tk.Event) -> None:
        self._hover = True
        self._redibujar()

    def _al_salir(self, _e: tk.Event) -> None:
        self._hover = False
        self._redibujar()

    def _redibujar(self) -> None:
        w = self.winfo_width()
        h = self._altura
        if w < 20:
            return

        self.delete("all")

        # Fondo redondeado suave solo si está activo o en hover
        if self._activo:
            bg_fill = PALETA["primario_suave"]
        elif self._hover:
            bg_fill = PALETA["sidebar_hover"]
        else:
            bg_fill = None

        if bg_fill is not None:
            if TIENE_PIL:
                self._img_bg = render_rect_redondeado(
                    w,
                    h,
                    radio=10,
                    fill=bg_fill,
                    bg=PALETA["sidebar_bg"],
                )
                self.create_image(0, 0, image=self._img_bg, anchor="nw")
            else:
                self.create_rectangle(0, 0, w, h, fill=bg_fill, outline="")

        # Sutil línea vertical de acento terracota a la izquierda cuando está activo
        if self._activo:
            bar_h = 20
            bar_y = (h - bar_h) // 2
            if TIENE_PIL:
                self._img_bar = render_rect_redondeado(
                    4,
                    bar_h,
                    radio=2,
                    fill=PALETA["primario"],
                    bg=PALETA["primario_suave"],
                )
                self.create_image(2, bar_y, image=self._img_bar, anchor="nw")
            else:
                self.create_rectangle(2, bar_y, 6, bar_y + bar_h, fill=PALETA["primario"], outline="")

        # Icono outline
        icono = self._ico_activo if self._activo else self._ico_normal
        if icono is not None:
            self.create_image(24, h // 2, image=icono, anchor="center")

        # Texto con tipografía moderna
        fg = PALETA["primario"] if self._activo else PALETA["texto"]
        fuente = FUENTES["nav_activo"] if self._activo else FUENTES["nav"]
        self.create_text(
            42,
            h // 2,
            text=self._titulo,
            fill=fg,
            font=fuente,
            anchor="w",
        )


def _obtener_iniciales(nombre: str) -> str:
    partes = [p for p in nombre.strip().split() if p]
    if not partes:
        return "US"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[1][0]).upper()


class MainShell(ttk.Frame):
    """Ventana operativa con barra superior clara, menú lateral minimalista y área de vistas."""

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
        self._items_nav: dict[str, _NavItem] = {}
        self._estado_barra_var = tk.StringVar(value="Listo.")
        self._img_logo: Any = None
        self._img_avatar: Any = None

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

        # ------------------------------------------------------------------
        # Cabecera superior clara e integrada
        # ------------------------------------------------------------------
        header_wrap = tk.Frame(self, bg=PALETA["header_bg"], bd=0, highlightthickness=0)
        header_wrap.grid(row=0, column=0, columnspan=2, sticky="ew")

        header = tk.Frame(
            header_wrap,
            bg=PALETA["header_bg"],
            padx=20,
            pady=11,
        )
        header.pack(fill="x")
        header.columnconfigure(1, weight=1)

        # Izquierda: Emblema GP + título de la app
        marca = tk.Frame(header, bg=PALETA["header_bg"])
        marca.grid(row=0, column=0, sticky="w")

        logo = tk.Canvas(
            marca,
            width=34,
            height=34,
            bg=PALETA["header_bg"],
            highlightthickness=0,
            bd=0,
        )
        logo.pack(side="left", padx=(0, 11))
        if TIENE_PIL:
            self._img_logo = render_circulo_badge(
                34,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
                outline_width=1.8,
                bg=PALETA["header_bg"],
            )
            logo.create_image(0, 0, image=self._img_logo, anchor="nw")
        else:
            logo.create_oval(
                2, 2, 32, 32,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
                width=2,
            )
        logo.create_text(
            17,
            17,
            text="GP",
            fill=PALETA["primario"],
            font=(FAMILIA_DISPLAY, 10, "bold"),
        )

        titulos = tk.Frame(marca, bg=PALETA["header_bg"])
        titulos.pack(side="left")

        tk.Label(
            titulos,
            text="Restaurante — Sistema de Gestión de Pedidos",
            bg=PALETA["header_bg"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 12, "bold"),
            anchor="w",
        ).pack(anchor="w")

        # Línea divisoria inferior de cabecera
        tk.Frame(header_wrap, bg=PALETA["borde"], height=1).pack(fill="x")

        # ------------------------------------------------------------------
        # Barra de navegación lateral (Izquierda) — minimalista y clara
        # ------------------------------------------------------------------
        sidebar_wrap = tk.Frame(
            self,
            bg=PALETA["sidebar_bg"],
            width=232,
            bd=0,
            highlightthickness=0,
        )
        sidebar_wrap.grid(row=1, column=0, sticky="ns")
        sidebar_wrap.grid_propagate(False)
        sidebar_wrap.columnconfigure(0, weight=1)
        sidebar_wrap.rowconfigure(0, weight=1)

        sidebar = tk.Frame(
            sidebar_wrap,
            bg=PALETA["sidebar_bg"],
            padx=12,
            pady=16,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")

        # Borde derecho sutil separando sidebar del área principal
        tk.Frame(sidebar_wrap, bg=PALETA["borde"], width=1).grid(
            row=0, column=1, sticky="ns"
        )

        # Zona superior: título y 7 opciones de navegación
        nav_lista = tk.Frame(sidebar, bg=PALETA["sidebar_bg"])
        nav_lista.pack(side="top", fill="x")

        tk.Label(
            nav_lista,
            text="NAVEGACIÓN",
            bg=PALETA["sidebar_bg"],
            fg=PALETA["texto_terciario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            anchor="w",
        ).pack(fill="x", padx=12, pady=(0, 10))

        for clave, titulo in self._secciones:
            item = _NavItem(
                nav_lista,
                clave=clave,
                titulo=titulo,
                command=lambda c=clave: self.mostrar_seccion(c),
            )
            item.pack(fill="x", pady=2)
            self._items_nav[clave] = item

        # Zona inferior: tarjeta compacta de perfil de usuario y cerrar sesión
        pie_usuario = tk.Frame(sidebar, bg=PALETA["sidebar_bg"])
        pie_usuario.pack(side="bottom", fill="x", pady=(12, 0))

        tk.Frame(pie_usuario, bg=PALETA["borde"], height=1).pack(
            fill="x", pady=(0, 12)
        )

        tarjeta_perfil = RoundedCard(
            pie_usuario,
            padding=11,
            radio=12,
            bg_padre=PALETA["sidebar_bg"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
        )
        tarjeta_perfil.pack(fill="x")

        fila_perfil = tk.Frame(tarjeta_perfil.body, bg=PALETA["superficie"])
        fila_perfil.pack(fill="x", pady=(0, 10))

        avatar = tk.Canvas(
            fila_perfil,
            width=36,
            height=36,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        avatar.pack(side="left", padx=(0, 10))
        if TIENE_PIL:
            self._img_avatar = render_circulo_badge(
                36,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
                outline_width=1.3,
                bg=PALETA["superficie"],
            )
            avatar.create_image(0, 0, image=self._img_avatar, anchor="nw")
        else:
            avatar.create_oval(
                1, 1, 35, 35,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
            )
        avatar.create_text(
            18,
            18,
            text=_obtener_iniciales(self._sesion.usuario.nombre_mostrar),
            fill=PALETA["primario"],
            font=(FAMILIA_DISPLAY, 9, "bold"),
        )

        datos_usuario = tk.Frame(fila_perfil, bg=PALETA["superficie"])
        datos_usuario.pack(side="left", fill="x", expand=True)

        tk.Label(
            datos_usuario,
            text=self._sesion.usuario.nombre_mostrar,
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            datos_usuario,
            text=obtener_etiqueta_estado(self._sesion.rol.value),
            bg=PALETA["superficie"],
            fg=PALETA["primario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(1, 0))

        tk.Frame(tarjeta_perfil.body, bg=PALETA["borde_suave"], height=1).pack(
            fill="x", pady=(0, 9)
        )

        PillButton(
            tarjeta_perfil.body,
            texto="Cerrar sesión",
            icono="logout",
            variante="secondary",
            altura=30,
            radio=8,
            pad_x=10,
            bg_padre=PALETA["superficie"],
            command=self._confirmar_logout,
        ).pack(fill="x")

        # ------------------------------------------------------------------
        # Área principal de vistas
        # ------------------------------------------------------------------
        self._contenedor_vista = ttk.Frame(
            self,
            style="Fondo.TFrame",
            padding=(24, 20, 24, 16),
        )
        self._contenedor_vista.grid(row=1, column=1, sticky="nsew")
        self._contenedor_vista.columnconfigure(0, weight=1)
        self._contenedor_vista.rowconfigure(0, weight=1)

        # ------------------------------------------------------------------
        # Barra de estado inferior discreta
        # ------------------------------------------------------------------
        status_wrap = tk.Frame(self, bg=PALETA["superficie"], bd=0, highlightthickness=0)
        status_wrap.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Frame(status_wrap, bg=PALETA["borde"], height=1).pack(fill="x")

        status_bar = tk.Frame(
            status_wrap,
            bg=PALETA["superficie"],
            padx=16,
            pady=5,
        )
        status_bar.pack(fill="x")
        tk.Label(
            status_bar,
            textvariable=self._estado_barra_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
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

        for c, item in self._items_nav.items():
            item.establecer_activo(c == clave)

        etiquetas = dict(self._secciones)
        self.actualizar_barra_estado(f"Vista activa: {etiquetas.get(clave, clave.title())}")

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
