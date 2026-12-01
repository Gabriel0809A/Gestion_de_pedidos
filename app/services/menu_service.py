"""Servicio de gestión del menú: categorías, platos, precios, stock y borrado seguro."""

from __future__ import annotations

from app.data.database import DatabaseManager
from app.data.repositories.menu_repo import MenuRepository
from app.domain.enums import EventoDominio, RolUsuario
from app.domain.exceptions import (
    ErrorIntegridadDatos,
    ErrorRecursoNoEncontrado,
    ErrorValidacion,
)
from app.domain.models import Categoria, Plato
from app.services._errores import traducir_errores_datos
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.event_bus import EventBus


def _validar_nombre(valor: str, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacion(f"El campo '{campo}' es obligatorio.")
    return valor.strip()


def _validar_precio(precio: float) -> float:
    try:
        valor = round(float(precio), 2)
    except (TypeError, ValueError) as exc:
        raise ErrorValidacion("El precio debe ser un valor numérico válido.") from exc
    if valor < 0:
        raise ErrorValidacion("El precio no puede ser negativo.")
    return valor


def _validar_stock(stock: int | None) -> int | None:
    if stock is None:
        return None
    if isinstance(stock, bool) or not isinstance(stock, int) or stock < 0:
        raise ErrorValidacion("El stock debe ser un entero mayor o igual a cero.")
    return stock


class MenuService:
    """Orquesta validaciones, permisos y persistencia de categorías y platos."""

    def __init__(
        self,
        db: DatabaseManager,
        menu_repo: MenuRepository,
        auth_service: AuthService,
        auditoria_service: AuditoriaService,
        event_bus: EventBus | None = None,
    ) -> None:
        self._db = db
        self._menu_repo = menu_repo
        self._auth = auth_service
        self._auditoria = auditoria_service
        self._event_bus = event_bus

    # ------------------------------------------------------------------
    # Consultas (cualquier usuario autenticado)
    # ------------------------------------------------------------------

    def listar_categorias(self, *, solo_activas: bool | None = True) -> list[Categoria]:
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            filas = self._menu_repo.listar_categorias(solo_activas=solo_activas)
        return [Categoria.from_row(fila) for fila in filas]

    def listar_platos(
        self,
        *,
        categoria_id: str | None = None,
        solo_activos: bool | None = True,
        solo_disponibles: bool | None = None,
        busqueda: str | None = None,
        ordenar_por: str = "orden_categoria",
        direccion: str = "ASC",
    ) -> list[Plato]:
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            filas = self._menu_repo.listar_platos(
                categoria_id=categoria_id,
                solo_activos=solo_activos,
                solo_disponibles=solo_disponibles,
                busqueda=busqueda,
                ordenar_por=ordenar_por,
                direccion=direccion,
            )
        return [Plato.from_row(fila) for fila in filas]

    # ------------------------------------------------------------------
    # Categorías (solo ADMIN_CAJERO)
    # ------------------------------------------------------------------

    def crear_categoria(
        self,
        *,
        nombre: str,
        descripcion: str = "",
        orden_visual: int = 0,
    ) -> Categoria:
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="categorias",
            accion="CREAR_CATEGORIA",
        )
        nombre_ok = _validar_nombre(nombre, "nombre")
        if isinstance(orden_visual, bool) or not isinstance(orden_visual, int) or orden_visual < 0:
            raise ErrorValidacion("El orden visual debe ser un entero mayor o igual a cero.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                creada = Categoria.from_row(
                    self._menu_repo.crear_categoria(
                        nombre=nombre_ok,
                        descripcion=descripcion or "",
                        orden_visual=orden_visual,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="categorias",
                    accion="CREAR_CATEGORIA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=creada.id,
                    detalle=f"Categoría '{creada.nombre}' creada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"categoria_id": creada.id}
            )
        return creada

    def actualizar_categoria(
        self,
        categoria_id: str,
        *,
        nombre: str,
        descripcion: str = "",
        orden_visual: int = 0,
    ) -> Categoria:
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="categorias",
            accion="ACTUALIZAR_CATEGORIA",
        )
        nombre_ok = _validar_nombre(nombre, "nombre")
        if isinstance(orden_visual, bool) or not isinstance(orden_visual, int) or orden_visual < 0:
            raise ErrorValidacion("El orden visual debe ser un entero mayor o igual a cero.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                actualizada = Categoria.from_row(
                    self._menu_repo.actualizar_categoria(
                        categoria_id,
                        nombre=nombre_ok,
                        descripcion=descripcion or "",
                        orden_visual=orden_visual,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="categorias",
                    accion="ACTUALIZAR_CATEGORIA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizada.id,
                    detalle=f"Categoría '{actualizada.nombre}' actualizada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"categoria_id": actualizada.id}
            )
        return actualizada

    def cambiar_estado_activo_categoria(
        self,
        categoria_id: str,
        *,
        activo: bool,
    ) -> Categoria:
        """Borrado lógico o reactivación de una categoría."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="categorias",
            accion="CAMBIAR_ACTIVO_CATEGORIA",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                actualizada = Categoria.from_row(
                    self._menu_repo.cambiar_estado_activo_categoria(
                        categoria_id, activo=activo, conexion=conn
                    )
                )
                self._auditoria.registrar(
                    entidad="categorias",
                    accion="DESACTIVAR_CATEGORIA" if not activo else "REACTIVAR_CATEGORIA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizada.id,
                    estado_nuevo="ACTIVA" if actualizada.activo else "INACTIVA",
                    detalle=f"Categoría '{actualizada.nombre}' actualizada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"categoria_id": actualizada.id}
            )
        return actualizada

    def eliminar_categoria_en_cascada(self, categoria_id: str) -> None:
        """Elimina físicamente una categoría y sus platos (ON DELETE CASCADE) si no tienen historial."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="categorias",
            accion="ELIMINAR_CATEGORIA_CASCADA",
        )
        try:
            with traducir_errores_datos():
                with self._db.transaccion() as conn:
                    previa = self._menu_repo.obtener_categoria_por_id(
                        categoria_id, conexion=conn
                    )
                    if previa is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No existe la categoría '{categoria_id}'."
                        )
                    self._menu_repo.eliminar_categoria_en_cascada(
                        categoria_id, conexion=conn
                    )
                    self._auditoria.registrar(
                        entidad="categorias",
                        accion="ELIMINAR_CATEGORIA_CASCADA",
                        usuario_id=sesion.usuario_id,
                        rol_usuario=sesion.rol,
                        entidad_id=categoria_id,
                        detalle=(
                            f"Categoría '{previa['nombre']}' y sus platos sin historial "
                            "eliminados en cascada."
                        ),
                        conexion=conn,
                    )
        except ErrorIntegridadDatos as exc:
            raise ErrorIntegridadDatos(
                "No se puede eliminar físicamente la categoría porque al menos uno "
                "de sus platos tiene historial en pedidos. Use la desactivación lógica."
            ) from exc

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"categoria_id": categoria_id}
            )

    # ------------------------------------------------------------------
    # Platos (solo ADMIN_CAJERO)
    # ------------------------------------------------------------------

    def crear_plato(
        self,
        *,
        categoria_id: str,
        nombre: str,
        precio: float,
        descripcion: str = "",
        disponible: bool = True,
        stock: int | None = None,
    ) -> Plato:
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="platos",
            accion="CREAR_PLATO",
        )
        nombre_ok = _validar_nombre(nombre, "nombre")
        precio_ok = _validar_precio(precio)
        stock_ok = _validar_stock(stock)

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                if self._menu_repo.obtener_categoria_por_id(categoria_id, conexion=conn) is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe la categoría '{categoria_id}'."
                    )
                creado = Plato.from_row(
                    self._menu_repo.crear_plato(
                        categoria_id=categoria_id,
                        nombre=nombre_ok,
                        precio=precio_ok,
                        descripcion=descripcion or "",
                        disponible=disponible,
                        stock=stock_ok,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="platos",
                    accion="CREAR_PLATO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=creado.id,
                    detalle=f"Plato '{creado.nombre}' creado (precio {creado.precio:.2f}).",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"plato_id": creado.id}
            )
        return creado

    def actualizar_plato(
        self,
        plato_id: str,
        *,
        categoria_id: str,
        nombre: str,
        descripcion: str,
        precio: float,
        disponible: bool,
        stock: int | None,
    ) -> Plato:
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="platos",
            accion="ACTUALIZAR_PLATO",
        )
        nombre_ok = _validar_nombre(nombre, "nombre")
        precio_ok = _validar_precio(precio)
        stock_ok = _validar_stock(stock)

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                actualizado = Plato.from_row(
                    self._menu_repo.actualizar_plato(
                        plato_id,
                        categoria_id=categoria_id,
                        nombre=nombre_ok,
                        descripcion=descripcion or "",
                        precio=precio_ok,
                        disponible=disponible,
                        stock=stock_ok,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="platos",
                    accion="ACTUALIZAR_PLATO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizado.id,
                    detalle=(
                        f"Plato '{actualizado.nombre}' actualizado "
                        f"(precio {actualizado.precio:.2f}, stock={actualizado.stock})."
                    ),
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"plato_id": actualizado.id}
            )
        return actualizado

    def cambiar_estado_activo_plato(self, plato_id: str, *, activo: bool) -> Plato:
        """Aplica borrado lógico (`activo = False`) o reactivación de un plato."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="platos",
            accion="CAMBIAR_ACTIVO_PLATO",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                actualizado = Plato.from_row(
                    self._menu_repo.cambiar_estado_activo_plato(
                        plato_id, activo=activo, conexion=conn
                    )
                )
                self._auditoria.registrar(
                    entidad="platos",
                    accion="DESACTIVAR_PLATO" if not activo else "REACTIVAR_PLATO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizado.id,
                    estado_nuevo="ACTIVO" if actualizado.activo else "INACTIVO",
                    detalle=f"Plato '{actualizado.nombre}' actualizado.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"plato_id": actualizado.id}
            )
        return actualizado

    def eliminar_plato_fisico(self, plato_id: str) -> None:
        """Elimina físicamente un plato solo si nunca fue usado en pedidos."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="platos",
            accion="ELIMINAR_PLATO_FISICO",
        )
        try:
            with traducir_errores_datos():
                with self._db.transaccion() as conn:
                    previo = self._menu_repo.obtener_plato_por_id(plato_id, conexion=conn)
                    if previo is None:
                        raise ErrorRecursoNoEncontrado(f"No existe el plato '{plato_id}'.")
                    self._menu_repo.eliminar_plato_fisico(plato_id, conexion=conn)
                    self._auditoria.registrar(
                        entidad="platos",
                        accion="ELIMINAR_PLATO_FISICO",
                        usuario_id=sesion.usuario_id,
                        rol_usuario=sesion.rol,
                        entidad_id=plato_id,
                        detalle=f"Plato '{previo['nombre']}' eliminado físicamente.",
                        conexion=conn,
                    )
        except ErrorIntegridadDatos as exc:
            raise ErrorIntegridadDatos(
                "No se puede eliminar físicamente el plato porque tiene historial "
                "en pedidos. Use la desactivación lógica."
            ) from exc

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MENU_ACTUALIZADO, {"plato_id": plato_id}
            )
