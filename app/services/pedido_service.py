"""Servicio de pedidos, ítems, flujo de cocina, stock y concurrencia optimista."""

from __future__ import annotations

from datetime import datetime
import sqlite3
from typing import Sequence

from app.data.database import DatabaseManager
from app.data.repositories.menu_repo import MenuRepository
from app.data.repositories.mesa_repo import MesaRepository
from app.data.repositories.pedido_repo import PedidoRepository
from app.domain.enums import (
    EstadoItemPedido,
    EstadoMesa,
    EstadoPedido,
    EventoDominio,
    RolUsuario,
)
from app.domain.exceptions import (
    ErrorAutorizacion,
    ErrorRecursoNoEncontrado,
    ErrorTransicionEstado,
    ErrorValidacion,
)
from app.domain.models import ComandaCocina, DetallePedido, Mesa, Pedido, Plato
from app.services._errores import traducir_errores_datos
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.event_bus import EventBus
from app.services.mesa_service import validar_transicion_mesa


TRANSICIONES_ITEM: dict[EstadoItemPedido, frozenset[EstadoItemPedido]] = {
    EstadoItemPedido.REGISTRADO: frozenset(
        {EstadoItemPedido.EN_PREPARACION, EstadoItemPedido.ANULADO}
    ),
    EstadoItemPedido.EN_PREPARACION: frozenset(
        {EstadoItemPedido.LISTO, EstadoItemPedido.ANULADO}
    ),
    EstadoItemPedido.LISTO: frozenset({EstadoItemPedido.ENTREGADO}),
    EstadoItemPedido.ENTREGADO: frozenset(),
    EstadoItemPedido.ANULADO: frozenset(),
}


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_cantidad(cantidad: int) -> int:
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad <= 0:
        raise ErrorValidacion("La cantidad debe ser un entero mayor que cero.")
    return cantidad


def derivar_estado_pedido(detalles: Sequence[DetallePedido]) -> EstadoPedido:
    """Deriva el estado consolidado del pedido a partir de sus ítems vigentes."""
    activos = [d for d in detalles if d.estado != EstadoItemPedido.ANULADO]
    if not activos:
        return EstadoPedido.ANULADO

    estados = {d.estado for d in activos}
    if estados == {EstadoItemPedido.REGISTRADO}:
        return EstadoPedido.REGISTRADO
    if estados == {EstadoItemPedido.ENTREGADO}:
        return EstadoPedido.ENTREGADO
    if estados.issubset({EstadoItemPedido.LISTO, EstadoItemPedido.ENTREGADO}):
        return EstadoPedido.LISTO
    return EstadoPedido.EN_PREPARACION


class PedidoService:
    """Coordina el ciclo de vida de pedidos, ítems, cocina y control de stock."""

    def __init__(
        self,
        db: DatabaseManager,
        pedido_repo: PedidoRepository,
        mesa_repo: MesaRepository,
        menu_repo: MenuRepository,
        auth_service: AuthService,
        auditoria_service: AuditoriaService,
        event_bus: EventBus | None = None,
    ) -> None:
        self._db = db
        self._pedido_repo = pedido_repo
        self._mesa_repo = mesa_repo
        self._menu_repo = menu_repo
        self._auth = auth_service
        self._auditoria = auditoria_service
        self._event_bus = event_bus

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def obtener_pedido_con_detalles(
        self,
        pedido_id: str,
        *,
        incluir_anulados: bool = True,
    ) -> tuple[Pedido, list[DetallePedido]]:
        """Obtiene la cabecera de un pedido junto con su lista de ítems."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            fila = self._pedido_repo.obtener_pedido_por_id(pedido_id)
            if fila is None:
                raise ErrorRecursoNoEncontrado(f"No existe el pedido '{pedido_id}'.")
            filas_det = self._pedido_repo.listar_detalles_por_pedido(
                pedido_id, incluir_anulados=incluir_anulados
            )
        return Pedido.from_row(fila), [DetallePedido.from_row(d) for d in filas_det]

    def obtener_pedido_activo_por_mesa(
        self,
        mesa_id: str,
    ) -> tuple[Pedido, list[DetallePedido]] | None:
        """Retorna el pedido activo de una mesa con sus ítems, o None si está libre."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            fila = self._pedido_repo.obtener_pedido_activo_por_mesa(mesa_id)
            if fila is None:
                return None
            filas_det = self._pedido_repo.listar_detalles_por_pedido(
                str(fila["id"]), incluir_anulados=True
            )
        return Pedido.from_row(fila), [DetallePedido.from_row(d) for d in filas_det]

    def listar_pedidos(
        self,
        *,
        estado: EstadoPedido | None = None,
        solo_activos: bool = False,
        mesa_id: str | None = None,
    ) -> list[Pedido]:
        """Lista pedidos aplicando filtros opcionales."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            filas = self._pedido_repo.listar_pedidos(
                estado=estado.value if estado is not None else None,
                solo_activos=solo_activos,
                mesa_id=mesa_id,
            )
        return [Pedido.from_row(fila) for fila in filas]

    def listar_comandas_cocina(
        self,
        *,
        estados: tuple[EstadoItemPedido, ...] = (
            EstadoItemPedido.REGISTRADO,
            EstadoItemPedido.EN_PREPARACION,
            EstadoItemPedido.LISTO,
        ),
    ) -> list[ComandaCocina]:
        """Lista las comandas activas para la pantalla de cocina."""
        self._auth.requerir_sesion()
        with traducir_errores_datos():
            filas = self._pedido_repo.listar_comandas_cocina(
                estados=tuple(e.value for e in estados)
            )
        return [ComandaCocina.from_row(fila) for fila in filas]

    # ------------------------------------------------------------------
    # Helpers transaccionales internos
    # ------------------------------------------------------------------

    def _validar_y_descontar_plato(
        self,
        plato_id: str,
        cantidad: int,
        conn: sqlite3.Connection,
    ) -> tuple[Plato, bool]:
        """Valida disponibilidad/stock del plato y descuenta inventario si aplica."""
        fila_plato = self._menu_repo.obtener_plato_por_id(plato_id, conexion=conn)
        if fila_plato is None:
            raise ErrorRecursoNoEncontrado(f"No existe el plato '{plato_id}'.")
        plato = Plato.from_row(fila_plato)
        if not plato.activo:
            raise ErrorValidacion(f"El plato '{plato.nombre}' está desactivado.")
        if not plato.disponible:
            raise ErrorValidacion(
                f"El plato '{plato.nombre}' no está disponible en este momento."
            )
        stock_modificado = False
        if plato.stock is not None:
            if plato.stock < cantidad:
                raise ErrorValidacion(
                    f"Stock insuficiente para '{plato.nombre}' "
                    f"(disponible: {plato.stock}, solicitado: {cantidad})."
                )
            self._menu_repo.ajustar_stock_plato(
                plato.id, delta=-cantidad, conexion=conn
            )
            stock_modificado = True
        return plato, stock_modificado

    def _sincronizar_estado_pedido(
        self,
        pedido: Pedido,
        conn: sqlite3.Connection,
    ) -> Pedido:
        """Recalcula el estado del pedido según sus ítems y actualiza su versión."""
        detalles = [
            DetallePedido.from_row(f)
            for f in self._pedido_repo.listar_detalles_por_pedido(
                pedido.id, incluir_anulados=True, conexion=conn
            )
        ]
        nuevo_estado = derivar_estado_pedido(detalles)
        cerrado_en = _ahora_iso() if nuevo_estado == EstadoPedido.ANULADO else None
        fila_act = self._pedido_repo.actualizar_estado_pedido(
            pedido.id,
            nuevo_estado=nuevo_estado.value,
            version_esperada=pedido.version,
            cerrado_en=cerrado_en,
            conexion=conn,
        )
        return Pedido.from_row(fila_act)

    # ------------------------------------------------------------------
    # Operaciones mutables atómicas
    # ------------------------------------------------------------------

    def crear_pedido(
        self,
        *,
        mesa_id: str,
        items: Sequence[tuple[str, int, str]],
        observaciones: str = "",
        mesa_version_esperada: int | None = None,
    ) -> tuple[Pedido, list[DetallePedido]]:
        """Crea un pedido con ítems iniciales, descuenta stock y ocupa la mesa."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="pedidos",
            accion="CREAR_PEDIDO",
        )
        if not items:
            raise ErrorValidacion("Un pedido debe incluir al menos un ítem.")

        items_validados: list[tuple[str, int, str]] = []
        for plato_id, cantidad, notas in items:
            items_validados.append((plato_id, _validar_cantidad(cantidad), notas or ""))

        hubo_cambio_stock = False
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_mesa = self._mesa_repo.obtener_por_id(mesa_id, conexion=conn)
                if fila_mesa is None:
                    raise ErrorRecursoNoEncontrado(f"No existe la mesa '{mesa_id}'.")
                mesa = Mesa.from_row(fila_mesa)
                if not mesa.activo:
                    raise ErrorValidacion("No se puede abrir un pedido en una mesa inactiva.")
                if mesa.estado != EstadoMesa.DISPONIBLE:
                    raise ErrorTransicionEstado(
                        f"La mesa {mesa.numero} no está disponible (estado: {mesa.estado.value})."
                    )
                if self._pedido_repo.obtener_pedido_activo_por_mesa(mesa.id, conexion=conn):
                    raise ErrorValidacion(
                        f"La mesa {mesa.numero} ya tiene un pedido activo."
                    )

                validar_transicion_mesa(mesa.estado, EstadoMesa.OCUPADA)
                cabecera = self._pedido_repo.crear_pedido(
                    mesa_id=mesa.id,
                    mozo_id=sesion.usuario_id,
                    observaciones=observaciones or "",
                    conexion=conn,
                )
                pedido_id = str(cabecera["id"])

                detalles_creados: list[DetallePedido] = []
                for plato_id, cantidad, notas in items_validados:
                    plato, cambio_stock = self._validar_y_descontar_plato(
                        plato_id, cantidad, conn
                    )
                    hubo_cambio_stock = hubo_cambio_stock or cambio_stock
                    det = self._pedido_repo.agregar_detalle(
                        pedido_id=pedido_id,
                        plato_id=plato.id,
                        cantidad=cantidad,
                        precio_unitario=plato.precio,
                        notas_cocina=notas,
                        actualizado_por=sesion.usuario_id,
                        conexion=conn,
                    )
                    detalles_creados.append(DetallePedido.from_row(det))

                version_mesa = (
                    mesa.version
                    if mesa_version_esperada is None
                    else mesa_version_esperada
                )
                self._mesa_repo.actualizar_estado(
                    mesa.id,
                    nuevo_estado=EstadoMesa.OCUPADA.value,
                    version_esperada=version_mesa,
                    conexion=conn,
                )
                pedido_final = Pedido.from_row(
                    self._pedido_repo.obtener_pedido_por_id(pedido_id, conexion=conn)  # type: ignore[arg-type]
                )
                self._auditoria.registrar(
                    entidad="pedidos",
                    accion="CREAR_PEDIDO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=pedido_final.id,
                    estado_nuevo=pedido_final.estado.value,
                    detalle=(
                        f"Pedido creado en mesa {mesa.numero} con "
                        f"{len(detalles_creados)} ítem(s)."
                    ),
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_final.id}
            )
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": pedido_final.mesa_id}
            )
            if hubo_cambio_stock:
                self._event_bus.publicar(EventoDominio.MENU_ACTUALIZADO, {})
        return pedido_final, detalles_creados

    def agregar_item(
        self,
        *,
        pedido_id: str,
        plato_id: str,
        cantidad: int,
        notas_cocina: str = "",
        pedido_version_esperada: int | None = None,
    ) -> tuple[Pedido, DetallePedido]:
        """Agrega un ítem a un pedido activo, descuenta stock y sincroniza estados."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="pedidos",
            accion="AGREGAR_ITEM",
        )
        cantidad_ok = _validar_cantidad(cantidad)
        hubo_cambio_stock = False
        mesa_reabierta = False

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_pedido = self._pedido_repo.obtener_pedido_por_id(
                    pedido_id, conexion=conn
                )
                if fila_pedido is None:
                    raise ErrorRecursoNoEncontrado(f"No existe el pedido '{pedido_id}'.")
                pedido = Pedido.from_row(fila_pedido)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se pueden agregar ítems a un pedido en estado '{pedido.estado.value}'."
                    )
                if (
                    pedido_version_esperada is not None
                    and pedido.version != pedido_version_esperada
                ):
                    # Delega la detección consistente al update con versión esperada
                    pedido_para_sync = Pedido(
                        **{**pedido.__dict__, "version": pedido_version_esperada}
                    )
                else:
                    pedido_para_sync = pedido

                plato, hubo_cambio_stock = self._validar_y_descontar_plato(
                    plato_id, cantidad_ok, conn
                )
                detalle = DetallePedido.from_row(
                    self._pedido_repo.agregar_detalle(
                        pedido_id=pedido.id,
                        plato_id=plato.id,
                        cantidad=cantidad_ok,
                        precio_unitario=plato.precio,
                        notas_cocina=notas_cocina or "",
                        actualizado_por=sesion.usuario_id,
                        conexion=conn,
                    )
                )
                pedido_actualizado = self._sincronizar_estado_pedido(
                    pedido_para_sync, conn
                )

                fila_mesa = self._mesa_repo.obtener_por_id(pedido.mesa_id, conexion=conn)
                if fila_mesa is not None:
                    mesa = Mesa.from_row(fila_mesa)
                    if mesa.estado == EstadoMesa.POR_COBRAR:
                        self._mesa_repo.actualizar_estado(
                            mesa.id,
                            nuevo_estado=EstadoMesa.OCUPADA.value,
                            version_esperada=mesa.version,
                            conexion=conn,
                        )
                        mesa_reabierta = True

                self._auditoria.registrar(
                    entidad="detalle_pedidos",
                    accion="AGREGAR_ITEM",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=detalle.id,
                    estado_nuevo=detalle.estado.value,
                    detalle=(
                        f"Agregado {cantidad_ok}x '{plato.nombre}' al pedido "
                        f"de mesa {pedido.mesa_numero}."
                    ),
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_actualizado.id}
            )
            if mesa_reabierta:
                self._event_bus.publicar(
                    EventoDominio.MESA_ACTUALIZADA, {"mesa_id": pedido_actualizado.mesa_id}
                )
            if hubo_cambio_stock:
                self._event_bus.publicar(EventoDominio.MENU_ACTUALIZADO, {})
        return pedido_actualizado, detalle

    def avanzar_estado_item_cocina(
        self,
        detalle_id: str,
        *,
        nuevo_estado: EstadoItemPedido,
    ) -> tuple[Pedido, DetallePedido]:
        """Transición de cocina: REGISTRADO -> EN_PREPARACION -> LISTO."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.COCINA,
            entidad="detalle_pedidos",
            accion="ACTUALIZAR_ESTADO_COCINA",
        )
        if nuevo_estado not in (
            EstadoItemPedido.EN_PREPARACION,
            EstadoItemPedido.LISTO,
        ):
            raise ErrorTransicionEstado(
                "Cocina solo puede cambiar un ítem a EN_PREPARACION o LISTO."
            )

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_det = self._pedido_repo.obtener_detalle_por_id(
                    detalle_id, conexion=conn
                )
                if fila_det is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el ítem de pedido '{detalle_id}'."
                    )
                detalle = DetallePedido.from_row(fila_det)
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    detalle.pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el pedido '{detalle.pedido_id}'."
                    )
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se puede actualizar un ítem de un pedido '{pedido.estado.value}'."
                    )
                if nuevo_estado not in TRANSICIONES_ITEM.get(detalle.estado, frozenset()):
                    raise ErrorTransicionEstado(
                        f"Transición inválida en cocina: '{detalle.estado.value}' -> '{nuevo_estado.value}'."
                    )

                detalle_act = DetallePedido.from_row(
                    self._pedido_repo.actualizar_estado_detalle(
                        detalle.id,
                        nuevo_estado=nuevo_estado.value,
                        actualizado_por=sesion.usuario_id,
                        conexion=conn,
                    )
                )
                pedido_act = self._sincronizar_estado_pedido(pedido, conn)
                self._auditoria.registrar(
                    entidad="detalle_pedidos",
                    accion="CAMBIAR_ESTADO_COCINA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=detalle_act.id,
                    estado_anterior=detalle.estado.value,
                    estado_nuevo=detalle_act.estado.value,
                    detalle=f"Ítem '{detalle_act.plato_nombre}' (mesa {pedido.mesa_numero}).",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_act.id}
            )
        return pedido_act, detalle_act

    def marcar_item_entregado(self, detalle_id: str) -> tuple[Pedido, DetallePedido]:
        """Marca un ítem LISTO como ENTREGADO en mesa (MOZO o ADMIN_CAJERO)."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="detalle_pedidos",
            accion="MARCAR_ITEM_ENTREGADO",
        )
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_det = self._pedido_repo.obtener_detalle_por_id(
                    detalle_id, conexion=conn
                )
                if fila_det is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el ítem de pedido '{detalle_id}'."
                    )
                detalle = DetallePedido.from_row(fila_det)
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    detalle.pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el pedido '{detalle.pedido_id}'."
                    )
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se puede entregar un ítem de un pedido '{pedido.estado.value}'."
                    )
                if detalle.estado != EstadoItemPedido.LISTO:
                    raise ErrorTransicionEstado(
                        f"Solo se puede entregar un ítem en estado LISTO "
                        f"(estado actual: {detalle.estado.value})."
                    )

                detalle_act = DetallePedido.from_row(
                    self._pedido_repo.actualizar_estado_detalle(
                        detalle.id,
                        nuevo_estado=EstadoItemPedido.ENTREGADO.value,
                        actualizado_por=sesion.usuario_id,
                        conexion=conn,
                    )
                )
                pedido_act = self._sincronizar_estado_pedido(pedido, conn)
                self._auditoria.registrar(
                    entidad="detalle_pedidos",
                    accion="MARCAR_ITEM_ENTREGADO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=detalle_act.id,
                    estado_anterior=detalle.estado.value,
                    estado_nuevo=detalle_act.estado.value,
                    detalle=f"Ítem '{detalle_act.plato_nombre}' entregado en mesa {pedido.mesa_numero}.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_act.id}
            )
        return pedido_act, detalle_act

    def anular_item(
        self,
        detalle_id: str,
        *,
        motivo: str = "",
    ) -> tuple[Pedido, DetallePedido]:
        """Anula un ítem, restituye stock y libera la mesa si todos los ítems quedan anulados."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            RolUsuario.MOZO,
            entidad="detalle_pedidos",
            accion="ANULAR_ITEM",
        )
        mesa_liberada = False
        stock_restituido = False

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_det = self._pedido_repo.obtener_detalle_por_id(
                    detalle_id, conexion=conn
                )
                if fila_det is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el ítem de pedido '{detalle_id}'."
                    )
                detalle = DetallePedido.from_row(fila_det)
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    detalle.pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(
                        f"No existe el pedido '{detalle.pedido_id}'."
                    )
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se pueden anular ítems de un pedido '{pedido.estado.value}'."
                    )
                if EstadoItemPedido.ANULADO not in TRANSICIONES_ITEM.get(
                    detalle.estado, frozenset()
                ):
                    raise ErrorTransicionEstado(
                        f"No se puede anular un ítem en estado '{detalle.estado.value}'."
                    )
                if (
                    detalle.estado == EstadoItemPedido.EN_PREPARACION
                    and sesion.rol != RolUsuario.ADMIN_CAJERO
                ):
                    self._auditoria.registrar(
                        entidad="detalle_pedidos",
                        accion="ACCESO_DENEGADO",
                        usuario_id=sesion.usuario_id,
                        rol_usuario=sesion.rol,
                        entidad_id=detalle.id,
                        detalle="Solo ADMIN_CAJERO puede anular un ítem EN_PREPARACION.",
                        conexion=conn,
                    )
                    raise ErrorAutorizacion(
                        "Solo un Administrador/Cajero puede anular un ítem que ya está en preparación."
                    )

                detalle_act = DetallePedido.from_row(
                    self._pedido_repo.actualizar_estado_detalle(
                        detalle.id,
                        nuevo_estado=EstadoItemPedido.ANULADO.value,
                        actualizado_por=sesion.usuario_id,
                        conexion=conn,
                    )
                )
                plato_act = self._menu_repo.ajustar_stock_plato(
                    detalle.plato_id, delta=detalle.cantidad, conexion=conn
                )
                stock_restituido = plato_act["stock"] is not None

                pedido_act = self._sincronizar_estado_pedido(pedido, conn)
                if pedido_act.estado == EstadoPedido.ANULADO:
                    fila_mesa = self._mesa_repo.obtener_por_id(
                        pedido.mesa_id, conexion=conn
                    )
                    if fila_mesa is not None:
                        mesa = Mesa.from_row(fila_mesa)
                        if mesa.estado != EstadoMesa.DISPONIBLE:
                            self._mesa_repo.actualizar_estado(
                                mesa.id,
                                nuevo_estado=EstadoMesa.DISPONIBLE.value,
                                version_esperada=mesa.version,
                                conexion=conn,
                            )
                            mesa_liberada = True

                self._auditoria.registrar(
                    entidad="detalle_pedidos",
                    accion="ANULAR_ITEM",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=detalle_act.id,
                    estado_anterior=detalle.estado.value,
                    estado_nuevo=EstadoItemPedido.ANULADO.value,
                    detalle=motivo.strip() or f"Ítem '{detalle_act.plato_nombre}' anulado.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_act.id}
            )
            if mesa_liberada:
                self._event_bus.publicar(
                    EventoDominio.MESA_ACTUALIZADA, {"mesa_id": pedido_act.mesa_id}
                )
            if stock_restituido:
                self._event_bus.publicar(EventoDominio.MENU_ACTUALIZADO, {})
        return pedido_act, detalle_act

    def anular_pedido(
        self,
        pedido_id: str,
        *,
        motivo: str,
        pedido_version_esperada: int | None = None,
    ) -> Pedido:
        """Anula lógicamente un pedido completo, restituye stock y libera la mesa."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="pedidos",
            accion="ANULAR_PEDIDO",
        )
        if not isinstance(motivo, str) or not motivo.strip():
            raise ErrorValidacion("Debe indicar un motivo para anular el pedido.")

        stock_restituido = False
        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(f"No existe el pedido '{pedido_id}'.")
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se puede anular un pedido en estado '{pedido.estado.value}'."
                    )

                detalles_activos = self._pedido_repo.listar_detalles_por_pedido(
                    pedido.id, incluir_anulados=False, conexion=conn
                )
                for det in detalles_activos:
                    plato_act = self._menu_repo.ajustar_stock_plato(
                        str(det["plato_id"]),
                        delta=int(det["cantidad"]),
                        conexion=conn,
                    )
                    if plato_act["stock"] is not None:
                        stock_restituido = True

                version = (
                    pedido.version
                    if pedido_version_esperada is None
                    else pedido_version_esperada
                )
                pedido_anulado = Pedido.from_row(
                    self._pedido_repo.anular_pedido(
                        pedido.id,
                        motivo_anulacion=motivo.strip(),
                        anulado_por=sesion.usuario_id,
                        version_esperada=version,
                        conexion=conn,
                    )
                )

                fila_mesa = self._mesa_repo.obtener_por_id(pedido.mesa_id, conexion=conn)
                if fila_mesa is not None:
                    mesa = Mesa.from_row(fila_mesa)
                    if mesa.estado != EstadoMesa.DISPONIBLE:
                        self._mesa_repo.actualizar_estado(
                            mesa.id,
                            nuevo_estado=EstadoMesa.DISPONIBLE.value,
                            version_esperada=mesa.version,
                            conexion=conn,
                        )

                self._auditoria.registrar(
                    entidad="pedidos",
                    accion="ANULAR_PEDIDO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=pedido_anulado.id,
                    estado_anterior=pedido.estado.value,
                    estado_nuevo=EstadoPedido.ANULADO.value,
                    detalle=motivo.strip(),
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_anulado.id}
            )
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": pedido_anulado.mesa_id}
            )
            if stock_restituido:
                self._event_bus.publicar(EventoDominio.MENU_ACTUALIZADO, {})
        return pedido_anulado

    def descartar_pedido_borrador_en_cascada(self, pedido_id: str) -> None:
        """Elimina físicamente en cascada un pedido que aún no entró a cocina ni fue cobrado."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="pedidos",
            accion="DESCARTAR_PEDIDO_CASCADA",
        )
        stock_restituido = False
        mesa_id_afectada: str | None = None

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(f"No existe el pedido '{pedido_id}'.")
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado != EstadoPedido.REGISTRADO:
                    raise ErrorTransicionEstado(
                        "Solo se puede descartar en cascada un pedido en estado REGISTRADO; "
                        "para pedidos en curso use la anulación lógica."
                    )
                detalles = [
                    DetallePedido.from_row(f)
                    for f in self._pedido_repo.listar_detalles_por_pedido(
                        pedido.id, incluir_anulados=True, conexion=conn
                    )
                ]
                if any(d.estado != EstadoItemPedido.REGISTRADO for d in detalles):
                    raise ErrorTransicionEstado(
                        "El pedido tiene ítems que ya cambiaron de estado; use anulación lógica."
                    )

                for det in detalles:
                    plato_act = self._menu_repo.ajustar_stock_plato(
                        det.plato_id, delta=det.cantidad, conexion=conn
                    )
                    if plato_act["stock"] is not None:
                        stock_restituido = True

                self._pedido_repo.eliminar_pedido_en_cascada(pedido.id, conexion=conn)
                mesa_id_afectada = pedido.mesa_id

                fila_mesa = self._mesa_repo.obtener_por_id(pedido.mesa_id, conexion=conn)
                if fila_mesa is not None:
                    mesa = Mesa.from_row(fila_mesa)
                    if mesa.estado != EstadoMesa.DISPONIBLE:
                        self._mesa_repo.actualizar_estado(
                            mesa.id,
                            nuevo_estado=EstadoMesa.DISPONIBLE.value,
                            version_esperada=mesa.version,
                            conexion=conn,
                        )

                self._auditoria.registrar(
                    entidad="pedidos",
                    accion="DESCARTAR_PEDIDO_CASCADA",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=pedido.id,
                    estado_anterior=pedido.estado.value,
                    detalle=f"Pedido borrador de mesa {pedido.mesa_numero} eliminado en cascada.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_id}
            )
            if mesa_id_afectada:
                self._event_bus.publicar(
                    EventoDominio.MESA_ACTUALIZADA, {"mesa_id": mesa_id_afectada}
                )
            if stock_restituido:
                self._event_bus.publicar(EventoDominio.MENU_ACTUALIZADO, {})

    def actualizar_observaciones_y_descuento(
        self,
        pedido_id: str,
        *,
        observaciones: str,
        descuento: float,
        pedido_version_esperada: int | None = None,
    ) -> Pedido:
        """Actualiza observaciones y descuento de un pedido activo (solo ADMIN_CAJERO)."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN_CAJERO,
            entidad="pedidos",
            accion="ACTUALIZAR_PEDIDO",
        )
        try:
            descuento_ok = round(float(descuento), 2)
        except (TypeError, ValueError) as exc:
            raise ErrorValidacion("El descuento debe ser un valor numérico.") from exc
        if descuento_ok < 0:
            raise ErrorValidacion("El descuento no puede ser negativo.")

        with traducir_errores_datos():
            with self._db.transaccion() as conn:
                fila_ped = self._pedido_repo.obtener_pedido_por_id(
                    pedido_id, conexion=conn
                )
                if fila_ped is None:
                    raise ErrorRecursoNoEncontrado(f"No existe el pedido '{pedido_id}'.")
                pedido = Pedido.from_row(fila_ped)
                if pedido.estado in (EstadoPedido.PAGADO, EstadoPedido.ANULADO):
                    raise ErrorTransicionEstado(
                        f"No se puede editar un pedido en estado '{pedido.estado.value}'."
                    )
                if descuento_ok > round(pedido.subtotal, 2):
                    raise ErrorValidacion(
                        f"El descuento ({descuento_ok:.2f}) no puede superar el subtotal ({pedido.subtotal:.2f})."
                    )

                version = (
                    pedido.version
                    if pedido_version_esperada is None
                    else pedido_version_esperada
                )
                actualizado = Pedido.from_row(
                    self._pedido_repo.actualizar_observaciones_y_descuento(
                        pedido.id,
                        observaciones=observaciones or "",
                        descuento=descuento_ok,
                        version_esperada=version,
                        conexion=conn,
                    )
                )
                self._auditoria.registrar(
                    entidad="pedidos",
                    accion="ACTUALIZAR_PEDIDO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=actualizado.id,
                    detalle=f"Descuento actualizado a {descuento_ok:.2f}.",
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": actualizado.id}
            )
        return actualizado
