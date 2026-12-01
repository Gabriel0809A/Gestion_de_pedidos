"""Repositorio SQLite para `auditoria_eventos` (trazabilidad inmutable con UUIDv4)."""

from __future__ import annotations

from datetime import datetime
import sqlite3
from typing import Any

from app.data.database import (
    DatabaseManager,
    cursor_seguro,
    generar_uuid,
    validar_uuid,
)


_COLUMNAS_ORDEN_AUDITORIA: dict[str, str] = {
    "creado_en": "a.creado_en",
    "entidad": "a.entidad",
    "accion": "a.accion",
    "rol_usuario": "a.rol_usuario",
}


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_orden(ordenar_por: str, direccion: str) -> tuple[str, str]:
    columna = _COLUMNAS_ORDEN_AUDITORIA.get(ordenar_por)
    if columna is None:
        raise ValueError(f"Columna de ordenamiento no permitida: {ordenar_por!r}")
    dir_norm = direccion.upper()
    if dir_norm not in ("ASC", "DESC"):
        raise ValueError(f"Dirección de ordenamiento no permitida: {direccion!r}")
    return columna, dir_norm


class AuditoriaRepository:
    """Operaciones de solo inserción y consulta para trazabilidad de eventos."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def registrar_evento(
        self,
        *,
        entidad: str,
        accion: str,
        usuario_id: str | None = None,
        rol_usuario: str | None = None,
        entidad_id: str | None = None,
        estado_anterior: str | None = None,
        estado_nuevo: str | None = None,
        detalle: str = "",
        evento_id: str | None = None,
        creado_en: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Registra un evento de auditoría de negocio o seguridad con UUIDv4."""
        eid = validar_uuid(evento_id) if evento_id else generar_uuid()
        uid = validar_uuid(usuario_id) if usuario_id else None
        ent_id = validar_uuid(entidad_id) if entidad_id else None
        timestamp = creado_en or _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO auditoria_eventos (
                        id, usuario_id, rol_usuario, entidad, entidad_id,
                        accion, estado_anterior, estado_nuevo, detalle, creado_en
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        eid,
                        uid,
                        rol_usuario,
                        entidad.strip(),
                        ent_id,
                        accion.strip(),
                        estado_anterior,
                        estado_nuevo,
                        detalle.strip(),
                        timestamp,
                    ),
                )
            return {
                "id": eid,
                "usuario_id": uid,
                "rol_usuario": rol_usuario,
                "entidad": entidad.strip(),
                "entidad_id": ent_id,
                "accion": accion.strip(),
                "estado_anterior": estado_anterior,
                "estado_nuevo": estado_nuevo,
                "detalle": detalle.strip(),
                "creado_en": timestamp,
            }

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def listar_eventos(
        self,
        *,
        entidad: str | None = None,
        entidad_id: str | None = None,
        usuario_id: str | None = None,
        accion: str | None = None,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
        limite: int = 200,
        ordenar_por: str = "creado_en",
        direccion: str = "DESC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Consulta eventos de auditoría con filtros parametrizados y límite acotado."""
        columna, dir_sql = _validar_orden(ordenar_por, direccion)
        if limite <= 0:
            raise ValueError("El límite de eventos debe ser mayor que cero.")

        condiciones: list[str] = []
        parametros: list[Any] = []

        if entidad and entidad.strip():
            condiciones.append("a.entidad = ?")
            parametros.append(entidad.strip())
        if entidad_id is not None:
            condiciones.append("a.entidad_id = ?")
            parametros.append(validar_uuid(entidad_id))
        if usuario_id is not None:
            condiciones.append("a.usuario_id = ?")
            parametros.append(validar_uuid(usuario_id))
        if accion and accion.strip():
            condiciones.append("a.accion = ?")
            parametros.append(accion.strip())
        if desde_iso is not None:
            condiciones.append("a.creado_en >= ?")
            parametros.append(desde_iso)
        if hasta_iso is not None:
            condiciones.append("a.creado_en <= ?")
            parametros.append(hasta_iso)

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        parametros.append(int(limite))
        consulta = f"""
            SELECT
                a.id,
                a.usuario_id,
                u.username AS usuario_username,
                u.nombres AS usuario_nombres,
                u.apellidos AS usuario_apellidos,
                a.rol_usuario,
                a.entidad,
                a.entidad_id,
                a.accion,
                a.estado_anterior,
                a.estado_nuevo,
                a.detalle,
                a.creado_en
            FROM auditoria_eventos AS a
            LEFT JOIN usuarios AS u ON u.id = a.usuario_id
            {where_sql}
            ORDER BY {columna} {dir_sql}
            LIMIT ?;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)
