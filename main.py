"""Punto de entrada y Composition Root del Sistema de Gestión de Pedidos."""

from __future__ import annotations

import logging
import tkinter as tk

from app.config import AppConfig
from app.data.database import DatabaseManager
from app.data.repositories import (
    AuditoriaRepository,
    MenuRepository,
    MesaRepository,
    PagoRepository,
    PedidoRepository,
    UsuarioRepository,
)
from app.data.schema import inicializar_base_datos
from app.services import (
    AuditoriaService,
    AuthService,
    CajaService,
    EventBus,
    MenuService,
    MesaService,
    PedidoService,
)
from app.ui.app_controller import AppController, ContenedorServicios
from app.ui.views import LoginView, MainShell


def configurar_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def construir_servicios(config: AppConfig) -> ContenedorServicios:
    """Inicializa SQLite y ensambla repositorios y servicios mediante inyección."""
    db = DatabaseManager(
        db_path=config.db_path,
        busy_timeout_ms=config.busy_timeout_ms,
        timeout_segundos=config.timeout_conexion_segundos,
    )
    inicializar_base_datos(db, incluir_datos_prueba=config.incluir_datos_prueba)

    usuario_repo = UsuarioRepository(db)
    mesa_repo = MesaRepository(db)
    menu_repo = MenuRepository(db)
    pedido_repo = PedidoRepository(db)
    pago_repo = PagoRepository(db)
    auditoria_repo = AuditoriaRepository(db)

    event_bus = EventBus()
    auditoria_service = AuditoriaService(auditoria_repo, event_bus=event_bus)
    auth_service = AuthService(
        db=db,
        usuario_repo=usuario_repo,
        auditoria_service=auditoria_service,
        event_bus=event_bus,
        iteraciones_pbkdf2=config.iteraciones_pbkdf2,
    )
    mesa_service = MesaService(
        db=db,
        mesa_repo=mesa_repo,
        pedido_repo=pedido_repo,
        auth_service=auth_service,
        auditoria_service=auditoria_service,
        event_bus=event_bus,
    )
    menu_service = MenuService(
        db=db,
        menu_repo=menu_repo,
        auth_service=auth_service,
        auditoria_service=auditoria_service,
        event_bus=event_bus,
    )
    pedido_service = PedidoService(
        db=db,
        pedido_repo=pedido_repo,
        mesa_repo=mesa_repo,
        menu_repo=menu_repo,
        auth_service=auth_service,
        auditoria_service=auditoria_service,
        event_bus=event_bus,
    )
    caja_service = CajaService(
        db=db,
        pago_repo=pago_repo,
        pedido_repo=pedido_repo,
        mesa_repo=mesa_repo,
        auth_service=auth_service,
        auditoria_service=auditoria_service,
        event_bus=event_bus,
    )

    return ContenedorServicios(
        auth=auth_service,
        mesas=mesa_service,
        menu=menu_service,
        pedidos=pedido_service,
        caja=caja_service,
        auditoria=auditoria_service,
        event_bus=event_bus,
    )


def main() -> None:
    configurar_logging()
    config = AppConfig()
    servicios = construir_servicios(config)

    root = tk.Tk()
    controlador = AppController(
        root=root,
        servicios=servicios,
        crear_login_view=lambda ctrl, parent: LoginView(ctrl, parent),
        crear_main_shell=lambda ctrl, parent, sesion: MainShell(ctrl, parent, sesion),
        titulo_app=config.titulo_app,
        geometria_inicial=config.geometria_inicial,
        min_ancho=config.min_ancho,
        min_alto=config.min_alto,
    )
    controlador.iniciar()
    root.mainloop()


if __name__ == "__main__":
    main()
