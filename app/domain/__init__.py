"""Capa de dominio puro: enumeraciones, modelos (DTOs) y excepciones tipadas.

No depende de SQLite ni de Tkinter.
"""

from app.domain.enums import (
    EstadoItemPedido,
    EstadoMesa,
    EstadoPedido,
    EventoDominio,
    MetodoPago,
    RolUsuario,
)
from app.domain.exceptions import (
    ErrorAplicacion,
    ErrorAutenticacion,
    ErrorAutorizacion,
    ErrorConcurrencia,
    ErrorIntegridadDatos,
    ErrorPersistencia,
    ErrorRecursoNoEncontrado,
    ErrorTransicionEstado,
    ErrorValidacion,
)
from app.domain.models import (
    Categoria,
    ComandaCocina,
    DetallePedido,
    EventoAuditoria,
    Mesa,
    Pago,
    Pedido,
    Plato,
    ResumenCaja,
    ResumenMetodoPago,
    SesionActiva,
    Usuario,
)

__all__ = [
    "Categoria",
    "ComandaCocina",
    "DetallePedido",
    "ErrorAplicacion",
    "ErrorAutenticacion",
    "ErrorAutorizacion",
    "ErrorConcurrencia",
    "ErrorIntegridadDatos",
    "ErrorPersistencia",
    "ErrorRecursoNoEncontrado",
    "ErrorTransicionEstado",
    "ErrorValidacion",
    "EstadoItemPedido",
    "EstadoMesa",
    "EstadoPedido",
    "EventoAuditoria",
    "EventoDominio",
    "Mesa",
    "MetodoPago",
    "Pago",
    "Pedido",
    "Plato",
    "ResumenCaja",
    "ResumenMetodoPago",
    "RolUsuario",
    "SesionActiva",
    "Usuario",
]
