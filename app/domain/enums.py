"""Enumeraciones del dominio gastronómico, seguridad y eventos internos."""

from __future__ import annotations

from enum import Enum


class RolUsuario(str, Enum):
    """Roles operativos con permisos diferenciados."""

    ADMIN = "ADMIN"
    CAJERO = "CAJERO"
    MOZO = "MOZO"
    COCINA = "COCINA"


class EstadoMesa(str, Enum):
    """Estados posibles en el ciclo de vida de una mesa."""

    DISPONIBLE = "DISPONIBLE"
    OCUPADA = "OCUPADA"
    POR_COBRAR = "POR_COBRAR"


class EstadoPedido(str, Enum):
    """Estados posibles en el ciclo de vida de un pedido."""

    REGISTRADO = "REGISTRADO"
    EN_PREPARACION = "EN_PREPARACION"
    LISTO = "LISTO"
    ENTREGADO = "ENTREGADO"
    PAGADO = "PAGADO"
    ANULADO = "ANULADO"


class EstadoItemPedido(str, Enum):
    """Estados posibles de cada ítem dentro de un pedido."""

    REGISTRADO = "REGISTRADO"
    EN_PREPARACION = "EN_PREPARACION"
    LISTO = "LISTO"
    ENTREGADO = "ENTREGADO"
    ANULADO = "ANULADO"


class MetodoPago(str, Enum):
    """Métodos de pago admitidos en caja."""

    EFECTIVO = "EFECTIVO"
    TARJETA = "TARJETA"
    TRANSFERENCIA = "TRANSFERENCIA"
    YAPE_PLIN = "YAPE_PLIN"


class EventoDominio(str, Enum):
    """Tipos de eventos publicados por los servicios tras confirmar transacciones."""

    MESA_ACTUALIZADA = "mesa_actualizada"
    PEDIDO_ACTUALIZADO = "pedido_actualizado"
    MENU_ACTUALIZADO = "menu_actualizado"
    PAGO_REGISTRADO = "pago_registrado"
    USUARIO_ACTUALIZADO = "usuario_actualizado"
    AUDITORIA_REGISTRADA = "auditoria_registrada"
