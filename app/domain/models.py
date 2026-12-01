"""Modelos de datos (DTOs inmutables) de la capa de dominio con UUIDv4."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.enums import (
    EstadoItemPedido,
    EstadoMesa,
    EstadoPedido,
    MetodoPago,
    RolUsuario,
)


@dataclass(frozen=True)
class Usuario:
    """Representación pública de un usuario (sin exponer hash ni salt)."""

    id: str
    username: str
    nombres: str
    apellidos: str
    rol: RolUsuario
    activo: bool
    creado_en: str

    @property
    def nombre_mostrar(self) -> str:
        return f"{self.nombres} {self.apellidos}".strip()

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Usuario:
        return cls(
            id=str(fila["id"]),
            username=str(fila["username"]),
            nombres=str(fila["nombres"]),
            apellidos=str(fila["apellidos"]),
            rol=RolUsuario(fila["rol"]),
            activo=bool(fila["activo"]),
            creado_en=str(fila["creado_en"]),
        )


@dataclass(frozen=True)
class SesionActiva:
    """Contexto inmutable del usuario actualmente autenticado."""

    usuario: Usuario
    iniciada_en: str

    @property
    def usuario_id(self) -> str:
        return self.usuario.id

    @property
    def rol(self) -> RolUsuario:
        return self.usuario.rol


@dataclass(frozen=True)
class Mesa:
    """Mesa física del restaurante con control de versión optimista."""

    id: str
    numero: int
    capacidad: int
    ubicacion: str
    estado: EstadoMesa
    activo: bool
    version: int

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Mesa:
        return cls(
            id=str(fila["id"]),
            numero=int(fila["numero"]),
            capacidad=int(fila["capacidad"]),
            ubicacion=str(fila["ubicacion"]),
            estado=EstadoMesa(fila["estado"]),
            activo=bool(fila["activo"]),
            version=int(fila["version"]),
        )


@dataclass(frozen=True)
class Categoria:
    """Categoría del menú del restaurante."""

    id: str
    nombre: str
    descripcion: str
    orden_visual: int
    activo: bool

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Categoria:
        return cls(
            id=str(fila["id"]),
            nombre=str(fila["nombre"]),
            descripcion=str(fila["descripcion"]),
            orden_visual=int(fila["orden_visual"]),
            activo=bool(fila["activo"]),
        )


@dataclass(frozen=True)
class Plato:
    """Plato o bebida disponible en la carta."""

    id: str
    categoria_id: str
    categoria_nombre: str
    nombre: str
    descripcion: str
    precio: float
    disponible: bool
    stock: int | None
    activo: bool

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Plato:
        return cls(
            id=str(fila["id"]),
            categoria_id=str(fila["categoria_id"]),
            categoria_nombre=str(fila.get("categoria_nombre", "")),
            nombre=str(fila["nombre"]),
            descripcion=str(fila["descripcion"]),
            precio=float(fila["precio"]),
            disponible=bool(fila["disponible"]),
            stock=None if fila["stock"] is None else int(fila["stock"]),
            activo=bool(fila["activo"]),
        )


@dataclass(frozen=True)
class DetallePedido:
    """Ítem individual de un pedido con precio histórico y subtotal calculado."""

    id: str
    pedido_id: str
    plato_id: str
    plato_nombre: str
    cantidad: int
    precio_unitario: float
    subtotal: float
    notas_cocina: str
    estado: EstadoItemPedido
    actualizado_en: str
    actualizado_por: str | None

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> DetallePedido:
        return cls(
            id=str(fila["id"]),
            pedido_id=str(fila["pedido_id"]),
            plato_id=str(fila["plato_id"]),
            plato_nombre=str(fila.get("plato_nombre", "")),
            cantidad=int(fila["cantidad"]),
            precio_unitario=float(fila["precio_unitario"]),
            subtotal=float(fila["subtotal_calculado"]),
            notas_cocina=str(fila["notas_cocina"]),
            estado=EstadoItemPedido(fila["estado"]),
            actualizado_en=str(fila["actualizado_en"]),
            actualizado_por=(
                None if fila["actualizado_por"] is None else str(fila["actualizado_por"])
            ),
        )


@dataclass(frozen=True)
class Pedido:
    """Cabecera de pedido con totales calculados (4FN) y control de versión."""

    id: str
    mesa_id: str
    mesa_numero: int
    mozo_id: str
    mozo_nombres: str
    mozo_apellidos: str
    estado: EstadoPedido
    observaciones: str
    descuento: float
    subtotal: float
    total: float
    creado_en: str
    actualizado_en: str
    cerrado_en: str | None
    motivo_anulacion: str | None
    anulado_por: str | None
    version: int

    @property
    def mozo_nombre_mostrar(self) -> str:
        return f"{self.mozo_nombres} {self.mozo_apellidos}".strip()

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Pedido:
        return cls(
            id=str(fila["id"]),
            mesa_id=str(fila["mesa_id"]),
            mesa_numero=int(fila["mesa_numero"]),
            mozo_id=str(fila["mozo_id"]),
            mozo_nombres=str(fila.get("mozo_nombres", "")),
            mozo_apellidos=str(fila.get("mozo_apellidos", "")),
            estado=EstadoPedido(fila["estado"]),
            observaciones=str(fila["observaciones"]),
            descuento=float(fila["descuento"]),
            subtotal=float(fila["subtotal_calculado"]),
            total=float(fila["total_calculado"]),
            creado_en=str(fila["creado_en"]),
            actualizado_en=str(fila["actualizado_en"]),
            cerrado_en=None if fila["cerrado_en"] is None else str(fila["cerrado_en"]),
            motivo_anulacion=(
                None
                if fila["motivo_anulacion"] is None
                else str(fila["motivo_anulacion"])
            ),
            anulado_por=(
                None if fila["anulado_por"] is None else str(fila["anulado_por"])
            ),
            version=int(fila["version"]),
        )


@dataclass(frozen=True)
class ComandaCocina:
    """Proyección operativa de un ítem activo para la vista de cocina (KDS)."""

    detalle_id: str
    pedido_id: str
    mesa_id: str
    mesa_numero: int
    plato_id: str
    plato_nombre: str
    cantidad: int
    notas_cocina: str
    estado: EstadoItemPedido
    pedido_creado_en: str
    actualizado_en: str

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> ComandaCocina:
        return cls(
            detalle_id=str(fila["id"]),
            pedido_id=str(fila["pedido_id"]),
            mesa_id=str(fila["mesa_id"]),
            mesa_numero=int(fila["mesa_numero"]),
            plato_id=str(fila["plato_id"]),
            plato_nombre=str(fila["plato_nombre"]),
            cantidad=int(fila["cantidad"]),
            notas_cocina=str(fila["notas_cocina"]),
            estado=EstadoItemPedido(fila["estado"]),
            pedido_creado_en=str(fila["pedido_creado_en"]),
            actualizado_en=str(fila["actualizado_en"]),
        )


@dataclass(frozen=True)
class Pago:
    """Comprobante inmutable de pago con vuelto calculado (4FN)."""

    id: str
    pedido_id: str
    mesa_id: str
    mesa_numero: int
    cajero_id: str
    cajero_nombres: str
    cajero_apellidos: str
    metodo_pago: MetodoPago
    monto_total: float
    monto_recibido: float
    vuelto: float
    pagado_en: str

    @property
    def cajero_nombre_mostrar(self) -> str:
        return f"{self.cajero_nombres} {self.cajero_apellidos}".strip()

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> Pago:
        return cls(
            id=str(fila["id"]),
            pedido_id=str(fila["pedido_id"]),
            mesa_id=str(fila["mesa_id"]),
            mesa_numero=int(fila["mesa_numero"]),
            cajero_id=str(fila["cajero_id"]),
            cajero_nombres=str(fila.get("cajero_nombres", "")),
            cajero_apellidos=str(fila.get("cajero_apellidos", "")),
            metodo_pago=MetodoPago(fila["metodo_pago"]),
            monto_total=float(fila["monto_total"]),
            monto_recibido=float(fila["monto_recibido"]),
            vuelto=float(fila["vuelto_calculado"]),
            pagado_en=str(fila["pagado_en"]),
        )


@dataclass(frozen=True)
class ResumenMetodoPago:
    """Subtotal recaudado por un método de pago específico."""

    metodo_pago: MetodoPago
    cantidad_pagos: int
    total_recaudado: float


@dataclass(frozen=True)
class ResumenCaja:
    """Resumen agregado de ventas y cobros en un rango de tiempo."""

    cantidad_total_pagos: int
    total_recaudado: float
    desglose_por_metodo: tuple[ResumenMetodoPago, ...]


@dataclass(frozen=True)
class EventoAuditoria:
    """Registro inmutable de trazabilidad de negocio o seguridad."""

    id: str
    usuario_id: str | None
    usuario_username: str | None
    usuario_nombres: str | None
    usuario_apellidos: str | None
    rol_usuario: RolUsuario | None
    entidad: str
    entidad_id: str | None
    accion: str
    estado_anterior: str | None
    estado_nuevo: str | None
    detalle: str
    creado_en: str
    mesa_numero: int | None = None
    pedido_relacionado_id: str | None = None

    @property
    def usuario_nombre_mostrar(self) -> str:
        if self.usuario_nombres or self.usuario_apellidos:
            completo = f"{self.usuario_nombres or ''} {self.usuario_apellidos or ''}".strip()
            if self.usuario_username:
                return f"{completo} ({self.usuario_username})"
            return completo
        return self.usuario_username or "—"

    @classmethod
    def from_row(cls, fila: dict[str, Any]) -> EventoAuditoria:
        return cls(
            id=str(fila["id"]),
            usuario_id=None if fila["usuario_id"] is None else str(fila["usuario_id"]),
            usuario_username=(
                None
                if fila.get("usuario_username") is None
                else str(fila["usuario_username"])
            ),
            usuario_nombres=(
                None
                if fila.get("usuario_nombres") is None
                else str(fila["usuario_nombres"])
            ),
            usuario_apellidos=(
                None
                if fila.get("usuario_apellidos") is None
                else str(fila["usuario_apellidos"])
            ),
            rol_usuario=(
                None if fila["rol_usuario"] is None else RolUsuario(fila["rol_usuario"])
            ),
            entidad=str(fila["entidad"]),
            entidad_id=None if fila["entidad_id"] is None else str(fila["entidad_id"]),
            accion=str(fila["accion"]),
            estado_anterior=(
                None
                if fila["estado_anterior"] is None
                else str(fila["estado_anterior"])
            ),
            estado_nuevo=(
                None if fila["estado_nuevo"] is None else str(fila["estado_nuevo"])
            ),
            detalle=str(fila["detalle"]),
            creado_en=str(fila["creado_en"]),
            mesa_numero=(
                None
                if fila.get("mesa_numero") is None
                else int(fila["mesa_numero"])
            ),
            pedido_relacionado_id=(
                None
                if fila.get("pedido_relacionado_id") is None
                else str(fila["pedido_relacionado_id"])
            ),
        )
