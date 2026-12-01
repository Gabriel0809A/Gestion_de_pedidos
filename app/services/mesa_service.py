"""Servicio de lógica de negocio y ciclo de vida de mesas."""

from __future__ import annotations

from app.data.database import DatabaseManager
from app.data.repositories.mesa_repo import MesaRepository
from app.data.repositories.pedido_repo import PedidoRepository
from app.domain.enums import EstadoMesa, EventoDominio, RolUsuario
from app.domain.exceptions import (
    ErrorRecursoNoEncontrado,
    ErrorTransicionEstado,
    ErrorValidacion,
)
from app.domain.models import Mesa
from app.services._errores import traducir_errores_datos
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.event_bus import EventBus


TRANSICIONES_MESA: dict[EstadoMesa, frozenset[EstadoMesa]] = {
    EstadoMesa.DISPONIBLE: frozenset({EstadoMesa.OCUPADA}),
    EstadoMesa.OCUPADA: frozenset({EstadoMesa.POR_COBRAR, EstadoMesa.DISPONIBLE}),
    EstadoMesa.POR_COBRAR: frozenset({EstadoMesa.OCUPADA, EstadoMesa.DISPONIBLE}),
}


def validar_transicion_mesa(actual: EstadoMesa, nuevo: EstadoMesa) -> None:
    """Valida que el cambio de estado de mesa esté permitido en la máquina de estados."""
    if actual == nuevo:
        return
    if nuevo not in TRANSICIONES_MESA.get(actual, frozenset()):
        raise ErrorTransicionEstado(
            f"Transición de mesa inválida: no se puede pasar de "
            f"'{actual.value}' a '{nuevo.value}'."
        )


class MesaService:
    """Gestiona consulta, transiciones de estado y administración de mesas."""

    def __init__(
        self,
        db: DatabaseManager,
        mesa_repo: MesaRepository,
        pedido_repo: PedidoRepository,
        auth_service: AuthService,
        auditoria_service: AuditoriaService,
        event_bus: EventBus | None = None,
    ) -> None:
        self._db = db
        self._mesa_repo = mesa_repo
        self._pedido_repo = pedido_repo
        self._auth = auth_service
        self._auditoria = auditoria_service
        self._event_bus = event_bus

    def listar_mesas(
        self,
        *,
        estado: EstadoMesa | None = None,
        ubicacion: str | None = None,
        solo_activas: bool | None = True,
    ) -> list[Mesa]:
        """Lista las mesas del salón (requiere sesión activa)."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            filas = self._mesa_repo.listar(
                estado=estado.value if estado is not None else None,
                ubicacion=ubicacion,
                solo_activas=solo_activas,
            )
        return [Mesa.from_row(fila) for fila in filas]

    def obtener_mesa(self, mesa_id: str) -> Mesa:
        """Obtiene una mesa por UUIDv4."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            fila = self._mesa_repo.obtener_por_id(mesa_id)
        if fila is None:
            raise ErrorRecursoNoEncontrado(f"No existe la mesa '{mesa_id}'.")
        return Mesa.from_row(fila)

    def solicitar_cuenta(
        self,
        mesa_id: str,
        *,
        version_esperada: int | None = None,
    ) -> Mesa:
        """Cambia una mesa de OCUPADA a POR_COBRAR si tiene pedido activo con ítems."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="mesas",
            accion="SOLICITAR_CUENTA",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_mesa = self._mesa_repo.obtener_por_id(mesa_id, conexion=conn)
                if fila_mesa is None:
                    raise ErrorRecursoNoEncontrado(f"No existe la mesa '{mesa_id}'.")
                mesa = Mesa.from_row(fila_mesa)
                if not mesa.activo:
                    raise ErrorValidacion("La mesa se encuentra desactivada.")
                if mesa.estado != EstadoMesa.OCUPADA:
                    raise ErrorTransicionEstado(
                        f"Solo se puede solicitar cuenta para una mesa OCUPADA "
                        f"(estado actual: {mesa.estado.value})."
                    )
                pedido_activo = self._pedido_repo.obtener_pedido_activo_por_mesa(
                    mesa.id, conexion=conn
                )
                if pedido_activo is None:
                    raise ErrorValidacion(
                        "La mesa no tiene un pedido activo para solicitar cuenta."
                    )
                detalles_activos = self._pedido_repo.listar_detalles_por_pedido(
                    str(pedido_activo["id"]), incluir_anulados=False, conexion=conn
                )
                if not detalles_activos:
                    raise ErrorValidacion(
                        "El pedido activo no tiene ítems vigentes para cobrar."
                    )

                validar_transicion_mesa(mesa.estado, EstadoMesa.POR_COBRAR)
                version = mesa.version if version_esperada is None else version_esperada
                actualizada = Mesa.from_row(
                    self._mesa_repo.actualizar_estado(
                        mesa.id,
                        nuevo_estado=EstadoMesa.POR_COBRAR.value,
                        version_esperada=version,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="mesas",
                    accion="SOLICITAR_CUENTA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=mesa.id,
                    estado_anterior=mesa.estado.value,
                    estado_nuevo=actualizada.estado.value,
                    detalle=f"Mesa {mesa.numero} marcada POR_COBRAR.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": actualizada.id}
            )
        return actualizada

    def reabrir_mesa(
        self,
        mesa_id: str,
        *,
        version_esperada: int | None = None,
    ) -> Mesa:
        """Devuelve una mesa POR_COBRAR a OCUPADA para seguir agregando ítems."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="mesas",
            accion="REABRIR_MESA",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_mesa = self._mesa_repo.obtener_por_id(mesa_id, conexion=conn)
                if fila_mesa is None:
                    raise ErrorRecursoNoEncontrado(f"No existe la mesa '{mesa_id}'.")
                mesa = Mesa.from_row(fila_mesa)
                if mesa.estado != EstadoMesa.POR_COBRAR:
                    raise ErrorTransicionEstado(
                        f"Solo se puede reabrir una mesa POR_COBRAR "
                        f"(estado actual: {mesa.estado.value})."
                    )
                pedido_activo = self._pedido_repo.obtener_pedido_activo_por_mesa(
                    mesa.id, conexion=conn
                )
                if pedido_activo is None:
                    raise ErrorValidacion(
                        "No existe un pedido activo asociado a la mesa."
                    )

                validar_transicion_mesa(mesa.estado, EstadoMesa.OCUPADA)
                version = mesa.version if version_esperada is None else version_esperada
                actualizada = Mesa.from_row(
                    self._mesa_repo.actualizar_estado(
                        mesa.id,
                        nuevo_estado=EstadoMesa.OCUPADA.value,
                        version_esperada=version,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="mesas",
                    accion="REABRIR_MESA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=mesa.id,
                    estado_anterior=mesa.estado.value,
                    estado_nuevo=actualizada.estado.value,
                    detalle=f"Mesa {mesa.numero} reabierta a OCUPADA.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": actualizada.id}
            )
        return actualizada

    # ------------------------------------------------------------------
    # Administración de mesas (solo ADMIN_CAJERO)
    # ------------------------------------------------------------------

    def crear_mesa(
        self,
        *,
        numero: int,
        capacidad: int,
        ubicacion: str,
    ) -> Mesa:
        """Crea una mesa nueva (solo ADMIN_CAJERO)."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="mesas",
            accion="CREAR_MESA",
        )
        if not isinstance(numero, int) or numero <= 0:
            raise ErrorValidacion("El número de mesa debe ser un entero positivo.")
        if not isinstance(capacidad, int) or capacidad <= 0:
            raise ErrorValidacion("La capacidad de la mesa debe ser mayor a cero.")
        if not isinstance(ubicacion, str) or not ubicacion.strip():
            raise ErrorValidacion("La ubicación de la mesa es obligatoria.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                creada = Mesa.from_row(
                    self._mesa_repo.crear(
                        numero=numero,
                        capacidad=capacidad,
                        ubicacion=ubicacion.strip(),
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="mesas",
                    accion="CREAR_MESA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=creada.id,
                    estado_nuevo=creada.estado.value,
                    detalle=f"Mesa {creada.numero} ({creada.ubicacion}) creada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": creada.id}
            )
        return creada

    def actualizar_mesa(
        self,
        mesa_id: str,
        *,
        numero: int,
        capacidad: int,
        ubicacion: str,
        version_esperada: int,
    ) -> Mesa:
        """Actualiza datos de una mesa con control de versión optimista."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="mesas",
            accion="ACTUALIZAR_MESA",
        )
        if not isinstance(numero, int) or numero <= 0:
            raise ErrorValidacion("El número de mesa debe ser un entero positivo.")
        if not isinstance(capacidad, int) or capacidad <= 0:
            raise ErrorValidacion("La capacidad de la mesa debe ser mayor a cero.")
        if not isinstance(ubicacion, str) or not ubicacion.strip():
            raise ErrorValidacion("La ubicación de la mesa es obligatoria.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                actualizada = Mesa.from_row(
                    self._mesa_repo.actualizar_datos(
                        mesa_id,
                        numero=numero,
                        capacidad=capacidad,
                        ubicacion=ubicacion.strip(),
                        version_esperada=version_esperada,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="mesas",
                    accion="ACTUALIZAR_MESA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizada.id,
                    detalle=f"Mesa {actualizada.numero} actualizada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": actualizada.id}
            )
        return actualizada

    def cambiar_estado_activo_mesa(self, mesa_id: str, *, activo: bool) -> Mesa:
        """Desactiva lógicamente o reactiva una mesa (solo si está DISPONIBLE)."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="mesas",
            accion="CAMBIAR_ACTIVO_MESA",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila = self._mesa_repo.obtener_por_id(mesa_id, conexion=conn)
                if fila is None:
                    raise ErrorRecursoNoEncontrado(f"No existe la mesa '{mesa_id}'.")
                mesa = Mesa.from_row(fila)
                if not activo and mesa.estado != EstadoMesa.DISPONIBLE:
                    raise ErrorValidacion(
                        "No se puede desactivar una mesa que está OCUPADA o POR_COBRAR."
                    )
                actualizada = Mesa.from_row(
                    self._mesa_repo.cambiar_estado_activo(
                        mesa_id, activo=activo, conexion=conn
                    )
                )
                self._auditoria.registrar(
                    entidad="mesas",
                    accion="DESACTIVAR_MESA" if not activo else "REACTIVAR_MESA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizada.id,
                    estado_anterior="ACTIVA" if mesa.activo else "INACTIVA",
                    estado_nuevo="ACTIVA" if actualizada.activo else "INACTIVA",
                    detalle=f"Mesa {actualizada.numero} actualizada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": actualizada.id}
            )
        return actualizada
