"""Controlador principal de la aplicación Tkinter.

Responsabilidades:
- Configurar la ventana raíz, el tema visual y el cierre ordenado.
- Garantizar el arranque obligatorio en la pantalla de login (sin sesión activa).
- Coordinar la transición entre LoginView y MainShell.
- Despachar notificaciones del EventBus en el hilo principal de Tkinter (`root.after`).
- Centralizar el manejo uniforme de excepciones de la capa de servicios.
"""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from typing import Any, Callable, Protocol, TypeVar

from app.domain.enums import EventoDominio
from app.domain.exceptions import ErrorAutenticacion, ErrorConcurrencia
from app.domain.models import SesionActiva
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.caja_service import CajaService
from app.services.event_bus import EventBus
from app.services.menu_service import MenuService
from app.services.mesa_service import MesaService
from app.services.pedido_service import PedidoService
from app.ui.components.dialogs import manejar_error_ui, mostrar_exito
from app.ui.theme import aplicar_tema


T = TypeVar("T")


class VistaRefrescable(Protocol):
    """Contrato mínimo de cualquier vista gestionada por AppController."""

    def destroy(self) -> None: ...
    def winfo_exists(self) -> int: ...


@dataclass(frozen=True)
class ContenedorServicios:
    """Agrupa las instancias inyectadas de la capa de servicios (sin acceso a SQL)."""

    auth: AuthService
    mesas: MesaService
    menu: MenuService
    pedidos: PedidoService
    caja: CajaService
    auditoria: AuditoriaService
    event_bus: EventBus


LoginViewFactory = Callable[["AppController", tk.Tk], tk.Widget]
MainShellFactory = Callable[["AppController", tk.Tk, SesionActiva], tk.Widget]


class AppController:
    """Orquestador de navegación, ciclo de vida de sesión y refresco seguro en Tkinter."""

    def __init__(
        self,
        root: tk.Tk,
        servicios: ContenedorServicios,
        *,
        crear_login_view: LoginViewFactory,
        crear_main_shell: MainShellFactory,
        titulo_app: str = "Sistema de Gestión de Pedidos - Restaurante",
        geometria_inicial: str = "1220x740",
        min_ancho: int = 1024,
        min_alto: int = 660,
    ) -> None:
        self.root = root
        self.servicios = servicios
        self._crear_login_view = crear_login_view
        self._crear_main_shell = crear_main_shell
        self._vista_actual: tk.Widget | None = None
        self._cerrando = False

        self.root.title(titulo_app)
        self.root.geometry(geometria_inicial)
        self.root.minsize(min_ancho, min_alto)
        aplicar_tema(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._al_cerrar_ventana)

        self._suscribir_eventos_dominio()

    # ------------------------------------------------------------------
    # Arranque y navegación obligatoria por login
    # ------------------------------------------------------------------

    def iniciar(self) -> None:
        """Arranca la interfaz exigiendo siempre inicio de sesión (sin sesión previa)."""
        if self.servicios.auth.sesion_activa is not None:
            self.servicios.auth.logout()
        self.mostrar_login()

    def mostrar_login(self) -> None:
        """Destruye cualquier vista protegida y muestra la pantalla de acceso."""
        self._reemplazar_vista(self._crear_login_view(self, self.root))

    def al_autenticar(self, sesion: SesionActiva) -> None:
        """Monta el contenedor principal tras un login validado por AuthService."""
        self._reemplazar_vista(self._crear_main_shell(self, self.root, sesion))

    def cerrar_sesion(self) -> None:
        """Cierra la sesión en AuthService y regresa obligatoriamente al login."""
        try:
            self.servicios.auth.logout()
        finally:
            self.mostrar_login()

    def _reemplazar_vista(self, nueva_vista: tk.Widget) -> None:
        if self._vista_actual is not None and self._vista_actual.winfo_exists():
            self._vista_actual.destroy()
        self._vista_actual = nueva_vista
        self._vista_actual.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Refresco seguro en el hilo principal de Tkinter
    # ------------------------------------------------------------------

    def ejecutar_en_hilo_ui(self, callback: Callable[[], None]) -> None:
        """Programa una actualización de widgets de forma segura en el hilo principal."""
        if self._cerrando:
            return
        try:
            if self.root.winfo_exists():
                self.root.after(0, callback)
        except tk.TclError:
            pass

    def _suscribir_eventos_dominio(self) -> None:
        for evento in EventoDominio:
            self.servicios.event_bus.suscribir(evento, self._al_recibir_evento_dominio)

    def _desuscribir_eventos_dominio(self) -> None:
        for evento in EventoDominio:
            self.servicios.event_bus.desuscribir(evento, self._al_recibir_evento_dominio)

    def _al_recibir_evento_dominio(
        self,
        evento: EventoDominio,
        payload: dict[str, Any],
    ) -> None:
        """Reenvía eventos del EventBus hacia la vista activa en el hilo principal."""

        def _notificar() -> None:
            if self._cerrando:
                return
            vista = self._vista_actual
            if vista is None or not vista.winfo_exists():
                return
            manejador = getattr(vista, "al_evento_dominio", None)
            if callable(manejador):
                manejador(evento, payload)

        self.ejecutar_en_hilo_ui(_notificar)

    # ------------------------------------------------------------------
    # Ejecución uniforme de acciones hacia la capa de servicios
    # ------------------------------------------------------------------

    def ejecutar_servicio(
        self,
        accion: Callable[[], T],
        *,
        parent: tk.Misc | None = None,
        mensaje_exito: str | None = None,
        al_conflicto_concurrencia: Callable[[], None] | None = None,
    ) -> T | None:
        """Ejecuta una llamada a servicio traduciendo errores a diálogos claros."""
        ventana_padre = parent or self.root
        try:
            resultado = accion()
        except ErrorAutenticacion as exc:
            manejar_error_ui(ventana_padre, exc)
            if self.servicios.auth.sesion_activa is None:
                self.mostrar_login()
            return None
        except ErrorConcurrencia as exc:
            manejar_error_ui(ventana_padre, exc)
            if al_conflicto_concurrencia is not None:
                self.ejecutar_en_hilo_ui(al_conflicto_concurrencia)
            else:
                self._refrescar_vista_actual()
            return None
        except Exception as exc:
            manejar_error_ui(ventana_padre, exc)
            return None

        if mensaje_exito:
            mostrar_exito(ventana_padre, mensaje_exito)
        return resultado

    def _refrescar_vista_actual(self) -> None:
        vista = self._vista_actual
        if vista is not None and vista.winfo_exists():
            refrescar = getattr(vista, "refrescar", None)
            if callable(refrescar):
                refrescar()

    def _al_cerrar_ventana(self) -> None:
        self._cerrando = True
        self._desuscribir_eventos_dominio()
        if self.servicios.auth.sesion_activa is not None:
            try:
                self.servicios.auth.logout()
            except Exception:
                pass
        self.root.destroy()
