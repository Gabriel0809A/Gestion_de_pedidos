"""Repositorio SQLite para la entidad `pagos` (UUIDv4, 4FN e inmutabilidad contable)."""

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


_COLUMNAS_ORDEN_PAGOS: dict[str, str] = {
    "pagado_en": "pg.pagado_en",
    "monto_total": "pg.monto_total",
    "metodo_pago": "pg.metodo_pago",
    "mesa_numero": "m.numero",
}


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_orden(ordenar_por: str, direccion: str) -> tuple[str, str]:
    columna = _COLUMNAS_ORDEN_PAGOS.get(ordenar_por)
    if columna is None:
        raise ValueError(f"Columna de ordenamiento no permitida: {ordenar_por!r}")
    dir_norm = direccion.upper()
    if dir_norm not in ("ASC", "DESC"):
        raise ValueError(f"Dirección de ordenamiento no permitida: {direccion!r}")
    return columna, dir_norm


class PagoRepository:
    """Operaciones de persistencia parametrizadas para pagos y cierres de caja."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def registrar_pago(
        self,
        *,
        pedido_id: str,
        cajero_id: str,
        metodo_pago: str,
        monto_total: float,
        monto_recibido: float,
        pago_id: str | None = None,
        pagado_en: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Inserta un registro de pago inmutable con UUIDv4 y retorna el comprobante."""
        pgid = validar_uuid(pago_id) if pago_id else generar_uuid()
        pid = validar_uuid(pedido_id)
        cid = validar_uuid(cajero_id)
        timestamp = pagado_en or _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO pagos (
                        id, pedido_id, cajero_id, metodo_pago,
                        monto_total, monto_recibido, pagado_en
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        pgid,
                        pid,
                        cid,
                        metodo_pago,
                        monto_total,
                        monto_recibido,
                        timestamp,
                    ),
                )
            return self.obtener_por_id(pgid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_por_id(
        self,
        pago_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un pago por su UUIDv4 con vuelto calculado (4FN)."""
        pgid = validar_uuid(pago_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT
                        pg.id,
                        pg.pedido_id,
                        p.mesa_id,
                        m.numero AS mesa_numero,
                        pg.cajero_id,
                        u.nombres AS cajero_nombres,
                        u.apellidos AS cajero_apellidos,
                        pg.metodo_pago,
                        pg.monto_total,
                        pg.monto_recibido,
                        (pg.monto_recibido - pg.monto_total) AS vuelto_calculado,
                        pg.pagado_en
                    FROM pagos AS pg
                    INNER JOIN pedidos AS p ON p.id = pg.pedido_id
                    INNER JOIN mesas AS m ON m.id = p.mesa_id
                    INNER JOIN usuarios AS u ON u.id = pg.cajero_id
                    WHERE pg.id = ?;
                    """,
                    (pgid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def obtener_por_pedido(
        self,
        pedido_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene el pago asociado a un pedido por UUIDv4."""
        pid = validar_uuid(pedido_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    "SELECT id FROM pagos WHERE pedido_id = ?;",
                    (pid,),
                )
                fila = cursor.fetchone()
                if fila is None:
                    return None
                return self.obtener_por_id(fila["id"], conexion=conn)

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar(
        self,
        *,
        metodo_pago: str | None = None,
        cajero_id: str | None = None,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
        ordenar_por: str = "pagado_en",
        direccion: str = "DESC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista pagos con filtros parametrizados y ordenamiento seguro."""
        columna, dir_sql = _validar_orden(ordenar_por, direccion)
        condiciones: list[str] = []
        parametros: list[Any] = []

        if metodo_pago is not None:
            condiciones.append("pg.metodo_pago = ?")
            parametros.append(metodo_pago)
        if cajero_id is not None:
            condiciones.append("pg.cajero_id = ?")
            parametros.append(validar_uuid(cajero_id))
        if desde_iso is not None:
            condiciones.append("pg.pagado_en >= ?")
            parametros.append(desde_iso)
        if hasta_iso is not None:
            condiciones.append("pg.pagado_en <= ?")
            parametros.append(hasta_iso)

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT
                pg.id,
                pg.pedido_id,
                p.mesa_id,
                m.numero AS mesa_numero,
                pg.cajero_id,
                u.nombres AS cajero_nombres,
                u.apellidos AS cajero_apellidos,
                pg.metodo_pago,
                pg.monto_total,
                pg.monto_recibido,
                (pg.monto_recibido - pg.monto_total) AS vuelto_calculado,
                pg.pagado_en
            FROM pagos AS pg
            INNER JOIN pedidos AS p ON p.id = pg.pedido_id
            INNER JOIN mesas AS m ON m.id = p.mesa_id
            INNER JOIN usuarios AS u ON u.id = pg.cajero_id
            {where_sql}
            ORDER BY {columna} {dir_sql};
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def resumen_por_metodo(
        self,
        *,
        desde_iso: str | None = None,
        hasta_iso: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Agrupa cantidad de pagos y monto recaudado por método de pago."""
        condiciones: list[str] = []
        parametros: list[Any] = []

        if desde_iso is not None:
            condiciones.append("pagado_en >= ?")
            parametros.append(desde_iso)
        if hasta_iso is not None:
            condiciones.append("pagado_en <= ?")
            parametros.append(hasta_iso)

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT
                metodo_pago,
                COUNT(*) AS cantidad_pagos,
                COALESCE(SUM(monto_total), 0.0) AS total_recaudado
            FROM pagos
            {where_sql}
            GROUP BY metodo_pago
            ORDER BY metodo_pago ASC;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)
