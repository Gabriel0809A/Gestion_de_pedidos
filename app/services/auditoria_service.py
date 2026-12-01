"""Servicio de auditoría y trazabilidad de eventos de negocio y seguridad."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from app.data.repositories.auditoria_repo import AuditoriaRepository
from app.domain.enums import EventoDominio, RolUsuario
from app.domain.models import EventoAuditoria
from app.services._errores import traducir_errores_datos
from app.services.event_bus import EventBus

if TYPE_CHECKING:
    from app.services.auth_service import AuthService


class AuditoriaService:
    """Registra y consulta eventos auditables garantizando trazabilidad por rol."""

    def __init__(
        self,
        auditoria_repo: AuditoriaRepository,
        event_bus: EventBus | None = None,
    ) -> None:
        self._repo = auditoria_repo
        self._event_bus = event_bus

    def registrar(
        self,
        *,
        entidad: str,
        accion: str,
        usuario_id: str | None = None,
        rol_usuario: RolUsuario | str | None = None,
        entidad_id: str | None = None,
        estado_anterior: str | None = None,
        estado_nuevo: str | None = None,
        detalle: str = "",
        conexion: sqlite3.Connection | None = None,
    ) -> EventoAuditoria:
        """Registra un evento auditable (puede participar en una transacción activa)."""
        rol_str = (
            rol_usuario.value
            if isinstance(rol_usuario, RolUsuario)
            else rol_usuario
        )
        with traducir_errores_datos():
            fila = self._repo.registrar_evento(
                entidad=entidad,
                accion=accion,
                usuario_id=usuario_id,
                rol_usuario=rol_str,
                entidad_id=entidad_id,
                estado_anterior=estado_anterior,
                estado_nuevo=estado_nuevo,
                detalle=detalle,
                conexion=conexion,
            )
        evento = EventoAuditoria.from_row(fila)
        if conexion is None and self._event_bus is not None:
            self._event_bus.publicar(
                EventoDominio.AUDITORIA_REGISTRADA,
                {"evento_id": evento.id, "entidad": evento.entidad, "accion": evento.accion},
            )
        return evento

    def listar_eventos(
        self,
        auth_service: AuthService,
        *,
        entidad: str | None = None,
        entidad_id: str | None = None,
        usuario_id: str | None = None,
        accion: str | None = None,
        solo_operativa: bool = True,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
        limite: int = 200,
    ) -> list[EventoAuditoria]:
        """Consulta el historial de auditoría (restringido exclusivamente a ADMIN)."""
        auth_service.requerir_rol(
            RolUsuario.ADMIN,
            entidad="auditoria_eventos",
            accion="CONSULTAR_AUDITORIA",
        )
        with traducir_errores_datos():
            filas = self._repo.listar_eventos(
                entidad=entidad,
                entidad_id=entidad_id,
                usuario_id=usuario_id,
                accion=accion,
                solo_operativa=solo_operativa,
                desde_iso=desde_iso,
                hasta_iso=hasta_iso,
                limite=limite,
            )
        return [EventoAuditoria.from_row(fila) for fila in filas]
