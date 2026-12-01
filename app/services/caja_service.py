"""Servicio de caja: cobro atómico, liberación de mesa y reportes de recaudación."""

from __future__ import annotations

from datetime import datetime

from app.data.database import DatabaseManager
from app.data.repositories.mesa_repo import MesaRepository
from app.data.repositories.pago_repo import PagoRepository
from app.data.repositories.pedido_repo import PedidoRepository
from app.domain.enums import (
    EstadoMesa,
    EstadoPedido,
    EventoDominio,
    MetodoPago,
    RolUsuario,
)
from app.domain.exceptions import (
    ErrorRecursoNoEncontrado,
    ErrorTransicionEstado,
    ErrorValidacion,
)
from app.domain.models import Mesa, Pago, Pedido, ResumenCaja, ResumenMetodoPago
from app.services._errores import traducir_errores_datos
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.event_bus import EventBus


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class CajaService:
    """Gestiona cobros atómicos, cierre de cuentas y resúmenes de caja (ADMIN y CAJERO)."""

    def __init__(
        self,
        db: DatabaseManager,
        pago_repo: PagoRepository,
        pedido_repo: PedidoRepository,
        mesa_repo: MesaRepository,
        auth_service: AuthService,
        auditoria_service: AuditoriaService,
        event_bus: EventBus | None = None,
    ) -> None:
        self._db = db
        self._pago_repo = pago_repo
        self._pedido_repo = pedido_repo
        self._mesa_repo = mesa_repo
        self._auth = auth_service
        self._auditoria = auditoria_service
        self._event_bus = event_bus

    def listar_cuentas_pendientes(self) -> list[Pedido]:
        """Lista los pedidos activos pendientes de cobro."""
        self._auth.requerir_rol(
            RolUsuario.ADMIN,
            RolUsuario.CAJERO,
            entidad="pagos",
            accion="LISTAR_CUENTAS_PENDIENTES",
        )
        with traducir_errores_datos():
            filas = self._pedido_repo.listar_pedidos(
                solo_activos=True, ordenar_por="mesa_numero", direccion="ASC"
            )
        return [Pedido.from_row(fila) for fila in filas]

    def cobrar_pedido(
        self,
        *,
        pedido_id: str,
        metodo_pago: MetodoPago,
        monto_recibido: float,
        descuento: float | None = None,
        pedido_version_esperada: int | None = None,
    ) -> Pago:
        """Cobra un pedido, lo marca PAGADO y libera la mesa en una transacción atómica."""
        sesion = self._auth.requerir_rol(
            RolUsuario.ADMIN,
            RolUsuario.CAJERO,
            entidad="pagos",
            accion="COBRAR_PEDIDO",
        )
        try:
            recibido_ok = round(float(monto_recibido), 2)
        except (TypeError, ValueError) as exc:
            raise ErrorValidacion("El monto recibido debe ser un valor numérico.") from exc

        descuento_ok: float | None = None
        if descuento is not None:
            try:
                descuento_ok = round(float(descuento), 2)
            except (TypeError, ValueError) as exc:
                raise ErrorValidacion("El descuento debe ser un valor numérico.") from exc
            if descuento_ok < 0:
                raise ErrorValidacion("El descuento no puede ser negativo.")

        ahora = _ahora_iso()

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
                        f"No se puede cobrar un pedido en estado '{pedido.estado.value}'."
                    )

                detalles_activos = self._pedido_repo.listar_detalles_por_pedido(
                    pedido.id, incluir_anulados=False, conexion=conn
                )
                if not detalles_activos:
                    raise ErrorValidacion(
                        "No se puede cobrar un pedido que no tiene ítems vigentes."
                    )

                version_actual = (
                    pedido.version
                    if pedido_version_esperada is None
                    else pedido_version_esperada
                )

                if descuento_ok is not None:
                    if descuento_ok > round(pedido.subtotal, 2):
                        raise ErrorValidacion(
                            f"El descuento ({descuento_ok:.2f}) no puede superar "
                            f"el subtotal ({pedido.subtotal:.2f})."
                        )
                    pedido = Pedido.from_row(
                        self._pedido_repo.actualizar_observaciones_y_descuento(
                            pedido.id,
                            observaciones=pedido.observaciones,
                            descuento=descuento_ok,
                            version_esperada=version_actual,
                            conexion=conn,
                        )
                    )
                    version_actual = pedido.version

                monto_total = round(max(pedido.subtotal - pedido.descuento, 0.0), 2)
                if recibido_ok < monto_total:
                    raise ErrorValidacion(
                        f"El monto recibido ({recibido_ok:.2f}) es menor al total a pagar ({monto_total:.2f})."
                    )

                pago = Pago.from_row(
                    self._pago_repo.registrar_pago(
                        pedido_id=pedido.id,
                        cajero_id=sesion.usuario_id,
                        metodo_pago=metodo_pago.value,
                        monto_total=monto_total,
                        monto_recibido=recibido_ok,
                        pagado_en=ahora,
                        conexion=conn,
                    )
                )

                self._pedido_repo.actualizar_estado_pedido(
                    pedido.id,
                    nuevo_estado=EstadoPedido.PAGADO.value,
                    version_esperada=version_actual,
                    cerrado_en=ahora,
                    conexion=conn,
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
                    entidad="pagos",
                    accion="COBRAR_PEDIDO",
                    usuario_id=sesion.usuario_id,
                    rol_usuario=sesion.rol,
                    entidad_id=pago.id,
                    estado_anterior=pedido.estado.value,
                    estado_nuevo=EstadoPedido.PAGADO.value,
                    detalle=(
                        f"Cobro de mesa {pedido.mesa_numero} por {monto_total:.2f} "
                        f"({metodo_pago.value}, vuelto {pago.vuelto:.2f})."
                    ),
                    conexion=conn,
                )

        if self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.PAGO_REGISTRADO, {"pago_id": pago.id, "pedido_id": pedido_id}
            )
            self._event_bus.publicar(
                EventoDominio.PEDIDO_ACTUALIZADO, {"pedido_id": pedido_id}
            )
            self._event_bus.publicar(
                EventoDominio.MESA_ACTUALIZADA, {"mesa_id": pago.mesa_id}
            )
        return pago

    def listar_pagos(
        self,
        *,
        metodo_pago: MetodoPago | None = None,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
    ) -> list[Pago]:
        """Lista comprobantes de pago registrados (ADMIN y CAJERO)."""
        self._auth.requerir_rol(
            RolUsuario.ADMIN,
            RolUsuario.CAJERO,
            entidad="pagos",
            accion="LISTAR_PAGOS",
        )
        with traducir_errores_datos():
            filas = self._pago_repo.listar(
                metodo_pago=metodo_pago.value if metodo_pago is not None else None,
                desde_iso=desde_iso,
                hasta_iso=hasta_iso,
            )
        return [Pago.from_row(fila) for fila in filas]

    def obtener_resumen_caja(
        self,
        *,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
    ) -> ResumenCaja:
        """Obtiene el consolidado de ventas por método de pago (ADMIN y CAJERO)."""
        self._auth.requerir_rol(
            RolUsuario.ADMIN,
            RolUsuario.CAJERO,
            entidad="pagos",
            accion="CONSULTAR_RESUMEN_CAJA",
        )
        with traducir_errores_datos():
            filas = self._pago_repo.resumen_por_metodo(
                desde_iso=desde_iso, hasta_iso=hasta_iso
            )

        desglose = tuple(
            ResumenMetodoPago(
                metodo_pago=MetodoPago(fila["metodo_pago"]),
                cantidad_pagos=int(fila["cantidad_pagos"]),
                total_recaudado=round(float(fila["total_recaudado"]), 2),
            )
            for fila in filas
        )
        cantidad_total = sum(item.cantidad_pagos for item in desglose)
        total_recaudado = round(sum(item.total_recaudado for item in desglose), 2)
        return ResumenCaja(
            cantidad_total_pagos=cantidad_total,
            total_recaudado=total_recaudado,
            desglose_por_metodo=desglose,
        )
