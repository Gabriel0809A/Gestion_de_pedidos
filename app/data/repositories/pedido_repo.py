"""Repositorio SQLite para `pedidos` y `detalle_pedidos` (UUIDv4, 4FN, versión y cascada)."""

from __future__ import annotations

from datetime import datetime
import sqlite3
from typing import Any

from app.data.database import (
    DatabaseManager,
    ErrorConcurrencia,
    ErrorRecursoNoEncontrado,
    cursor_seguro,
    generar_uuid,
    validar_uuid,
    verificar_filas_afectadas,
)


_COLUMNAS_ORDEN_PEDIDOS: dict[str, str] = {
    "creado_en": "p.creado_en",
    "actualizado_en": "p.actualizado_en",
    "estado": "p.estado",
    "mesa_numero": "m.numero",
}

_COLUMNAS_ORDEN_DETALLES: dict[str, str] = {
    "actualizado_en": "dp.actualizado_en",
    "estado": "dp.estado",
    "plato_nombre": "pl.nombre",
    "mesa_numero": "m.numero",
}


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_orden(
    mapa: dict[str, str],
    ordenar_por: str,
    direccion: str,
) -> tuple[str, str]:
    columna = mapa.get(ordenar_por)
    if columna is None:
        raise ValueError(f"Columna de ordenamiento no permitida: {ordenar_por!r}")
    dir_norm = direccion.upper()
    if dir_norm not in ("ASC", "DESC"):
        raise ValueError(f"Dirección de ordenamiento no permitida: {direccion!r}")
    return columna, dir_norm


class PedidoRepository:
    """Operaciones de persistencia parametrizadas para pedidos y sus ítems."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Pedidos
    # ------------------------------------------------------------------

    def crear_pedido(
        self,
        *,
        mesa_id: str,
        mozo_id: str,
        observaciones: str = "",
        descuento: float = 0.0,
        pedido_id: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Crea una cabecera de pedido en estado REGISTRADO con UUIDv4 y versión 1."""
        pid = validar_uuid(pedido_id) if pedido_id else generar_uuid()
        mid = validar_uuid(mesa_id)
        uid = validar_uuid(mozo_id)
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO pedidos (
                        id, mesa_id, mozo_id, estado, observaciones,
                        descuento, creado_en, actualizado_en, version
                    )
                    VALUES (?, ?, ?, 'REGISTRADO', ?, ?, ?, ?, 1);
                    """,
                    (pid, mid, uid, observaciones.strip(), descuento, ahora, ahora),
                )
            return self.obtener_pedido_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_pedido_por_id(
        self,
        pedido_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un pedido por UUIDv4 con subtotal y total calculados (4FN)."""
        pid = validar_uuid(pedido_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT
                        p.id,
                        p.mesa_id,
                        m.numero AS mesa_numero,
                        p.mozo_id,
                        u.nombres AS mozo_nombres,
                        u.apellidos AS mozo_apellidos,
                        p.estado,
                        p.observaciones,
                        p.descuento,
                        COALESCE(
                            SUM(
                                CASE
                                    WHEN dp.estado != 'ANULADO'
                                    THEN dp.cantidad * dp.precio_unitario
                                    ELSE 0.0
                                END
                            ),
                            0.0
                        ) AS subtotal_calculado,
                        MAX(
                            COALESCE(
                                SUM(
                                    CASE
                                        WHEN dp.estado != 'ANULADO'
                                        THEN dp.cantidad * dp.precio_unitario
                                        ELSE 0.0
                                    END
                                ),
                                0.0
                            ) - p.descuento,
                            0.0
                        ) AS total_calculado,
                        p.creado_en,
                        p.actualizado_en,
                        p.cerrado_en,
                        p.motivo_anulacion,
                        p.anulado_por,
                        p.version
                    FROM pedidos AS p
                    INNER JOIN mesas AS m ON m.id = p.mesa_id
                    INNER JOIN usuarios AS u ON u.id = p.mozo_id
                    LEFT JOIN detalle_pedidos AS dp ON dp.pedido_id = p.id
                    WHERE p.id = ?
                    GROUP BY p.id;
                    """,
                    (pid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def obtener_pedido_activo_por_mesa(
        self,
        mesa_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene el pedido activo (no PAGADO ni ANULADO) de una mesa."""
        mid = validar_uuid(mesa_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id
                    FROM pedidos
                    WHERE mesa_id = ?
                      AND estado NOT IN ('PAGADO', 'ANULADO')
                    LIMIT 1;
                    """,
                    (mid,),
                )
                fila = cursor.fetchone()
                if fila is None:
                    return None
                return self.obtener_pedido_por_id(fila["id"], conexion=conn)

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar_pedidos(
        self,
        *,
        estado: str | None = None,
        solo_activos: bool = False,
        mesa_id: str | None = None,
        mozo_id: str | None = None,
        ordenar_por: str = "creado_en",
        direccion: str = "DESC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista pedidos con totales calculados, filtros parametrizados y orden seguro."""
        columna, dir_sql = _validar_orden(
            _COLUMNAS_ORDEN_PEDIDOS, ordenar_por, direccion
        )
        condiciones: list[str] = []
        parametros: list[Any] = []

        if estado is not None:
            condiciones.append("p.estado = ?")
            parametros.append(estado)
        if solo_activos:
            condiciones.append("p.estado NOT IN ('PAGADO', 'ANULADO')")
        if mesa_id is not None:
            condiciones.append("p.mesa_id = ?")
            parametros.append(validar_uuid(mesa_id))
        if mozo_id is not None:
            condiciones.append("p.mozo_id = ?")
            parametros.append(validar_uuid(mozo_id))

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT
                p.id,
                p.mesa_id,
                m.numero AS mesa_numero,
                p.mozo_id,
                u.nombres AS mozo_nombres,
                u.apellidos AS mozo_apellidos,
                p.estado,
                p.observaciones,
                p.descuento,
                COALESCE(
                    SUM(
                        CASE
                            WHEN dp.estado != 'ANULADO'
                            THEN dp.cantidad * dp.precio_unitario
                            ELSE 0.0
                        END
                    ),
                    0.0
                ) AS subtotal_calculado,
                MAX(
                    COALESCE(
                        SUM(
                            CASE
                                WHEN dp.estado != 'ANULADO'
                                THEN dp.cantidad * dp.precio_unitario
                                ELSE 0.0
                            END
                        ),
                        0.0
                    ) - p.descuento,
                    0.0
                ) AS total_calculado,
                p.creado_en,
                p.actualizado_en,
                p.cerrado_en,
                p.motivo_anulacion,
                p.anulado_por,
                p.version
            FROM pedidos AS p
            INNER JOIN mesas AS m ON m.id = p.mesa_id
            INNER JOIN usuarios AS u ON u.id = p.mozo_id
            LEFT JOIN detalle_pedidos AS dp ON dp.pedido_id = p.id
            {where_sql}
            GROUP BY p.id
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

    def actualizar_estado_pedido(
        self,
        pedido_id: str,
        *,
        nuevo_estado: str,
        version_esperada: int,
        cerrado_en: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza el estado de un pedido verificando su versión optimista."""
        pid = validar_uuid(pedido_id)
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE pedidos
                    SET estado = ?,
                        actualizado_en = ?,
                        cerrado_en = COALESCE(?, cerrado_en),
                        version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (nuevo_estado, ahora, cerrado_en, pid, version_esperada),
                )
                if cursor.rowcount == 0:
                    if self.obtener_pedido_por_id(pid, conexion=conn) is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No se encontró el pedido con id '{pid}'."
                        )
                    raise ErrorConcurrencia(
                        f"El pedido '{pid}' fue modificado desde otra vista; actualice los datos."
                    )
            return self.obtener_pedido_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def actualizar_observaciones_y_descuento(
        self,
        pedido_id: str,
        *,
        observaciones: str,
        descuento: float,
        version_esperada: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza observaciones y descuento de un pedido con control de versión."""
        pid = validar_uuid(pedido_id)
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE pedidos
                    SET observaciones = ?,
                        descuento = ?,
                        actualizado_en = ?,
                        version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (observaciones.strip(), descuento, ahora, pid, version_esperada),
                )
                if cursor.rowcount == 0:
                    if self.obtener_pedido_por_id(pid, conexion=conn) is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No se encontró el pedido con id '{pid}'."
                        )
                    raise ErrorConcurrencia(
                        f"El pedido '{pid}' cambió mientras se editaba; actualice los datos."
                    )
            return self.obtener_pedido_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def anular_pedido(
        self,
        pedido_id: str,
        *,
        motivo_anulacion: str,
        anulado_por: str,
        version_esperada: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Aplica borrado lógico (`estado = 'ANULADO'`) al pedido y sus ítems activos."""
        pid = validar_uuid(pedido_id)
        uid = validar_uuid(anulado_por)
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE pedidos
                    SET estado = 'ANULADO',
                        motivo_anulacion = ?,
                        anulado_por = ?,
                        actualizado_en = ?,
                        cerrado_en = ?,
                        version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (motivo_anulacion.strip(), uid, ahora, ahora, pid, version_esperada),
                )
                if cursor.rowcount == 0:
                    if self.obtener_pedido_por_id(pid, conexion=conn) is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No se encontró el pedido con id '{pid}'."
                        )
                    raise ErrorConcurrencia(
                        f"El pedido '{pid}' fue modificado antes de poder anularse."
                    )
                cursor.execute(
                    """
                    UPDATE detalle_pedidos
                    SET estado = 'ANULADO',
                        actualizado_en = ?,
                        actualizado_por = ?
                    WHERE pedido_id = ? AND estado != 'ANULADO';
                    """,
                    (ahora, uid, pid),
                )
            return self.obtener_pedido_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def eliminar_pedido_en_cascada(
        self,
        pedido_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> None:
        """Elimina físicamente un pedido borrador y sus ítems (`ON DELETE CASCADE`).

        Solo debe invocarse para descartes sin historial contable ni pago asociado;
        si existe pago, `pagos.pedido_id ON DELETE RESTRICT` bloquea el borrado.
        """
        pid = validar_uuid(pedido_id)

        def _ejecutar(conn: sqlite3.Connection) -> None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    "DELETE FROM pedidos WHERE id = ?;",
                    (pid,),
                )
                verificar_filas_afectadas(cursor, "pedidos", pid)

        if conexion is not None:
            _ejecutar(conexion)
            return
        with self._db.transaccion() as conn:
            _ejecutar(conn)

    # ------------------------------------------------------------------
    # Detalle de pedidos (ítems)
    # ------------------------------------------------------------------

    def agregar_detalle(
        self,
        *,
        pedido_id: str,
        plato_id: str,
        cantidad: int,
        precio_unitario: float,
        notas_cocina: str = "",
        actualizado_por: str | None = None,
        detalle_id: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Agrega un ítem al pedido con UUIDv4 y precio unitario histórico."""
        did = validar_uuid(detalle_id) if detalle_id else generar_uuid()
        pid = validar_uuid(pedido_id)
        plid = validar_uuid(plato_id)
        uid = validar_uuid(actualizado_por) if actualizado_por else None
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO detalle_pedidos (
                        id, pedido_id, plato_id, cantidad, precio_unitario,
                        notas_cocina, estado, actualizado_en, actualizado_por
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'REGISTRADO', ?, ?);
                    """,
                    (
                        did,
                        pid,
                        plid,
                        cantidad,
                        precio_unitario,
                        notas_cocina.strip(),
                        ahora,
                        uid,
                    ),
                )
            return self.obtener_detalle_por_id(did, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_detalle_por_id(
        self,
        detalle_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un ítem de pedido por UUIDv4 con subtotal calculado."""
        did = validar_uuid(detalle_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT
                        dp.id,
                        dp.pedido_id,
                        dp.plato_id,
                        pl.nombre AS plato_nombre,
                        dp.cantidad,
                        dp.precio_unitario,
                        (dp.cantidad * dp.precio_unitario) AS subtotal_calculado,
                        dp.notas_cocina,
                        dp.estado,
                        dp.actualizado_en,
                        dp.actualizado_por
                    FROM detalle_pedidos AS dp
                    INNER JOIN platos AS pl ON pl.id = dp.plato_id
                    WHERE dp.id = ?;
                    """,
                    (did,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar_detalles_por_pedido(
        self,
        pedido_id: str,
        *,
        incluir_anulados: bool = True,
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista todos los ítems de un pedido."""
        pid = validar_uuid(pedido_id)
        filtro_estado = "" if incluir_anulados else "AND dp.estado != 'ANULADO'"
        consulta = f"""
            SELECT
                dp.id,
                dp.pedido_id,
                dp.plato_id,
                pl.nombre AS plato_nombre,
                dp.cantidad,
                dp.precio_unitario,
                (dp.cantidad * dp.precio_unitario) AS subtotal_calculado,
                dp.notas_cocina,
                dp.estado,
                dp.actualizado_en,
                dp.actualizado_por
            FROM detalle_pedidos AS dp
            INNER JOIN platos AS pl ON pl.id = dp.plato_id
            WHERE dp.pedido_id = ? {filtro_estado}
            ORDER BY dp.actualizado_en ASC, pl.nombre ASC;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, (pid,))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar_comandas_cocina(
        self,
        *,
        estados: tuple[str, ...] = ("REGISTRADO", "EN_PREPARACION", "LISTO"),
        ordenar_por: str = "actualizado_en",
        direccion: str = "ASC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista ítems activos para el monitor de cocina con filtros parametrizados."""
        if not estados:
            return []
        columna, dir_sql = _validar_orden(
            _COLUMNAS_ORDEN_DETALLES, ordenar_por, direccion
        )
        marcadores = ", ".join("?" for _ in estados)
        consulta = f"""
            SELECT
                dp.id,
                dp.pedido_id,
                p.mesa_id,
                m.numero AS mesa_numero,
                dp.plato_id,
                pl.nombre AS plato_nombre,
                dp.cantidad,
                dp.notas_cocina,
                dp.estado,
                p.creado_en AS pedido_creado_en,
                dp.actualizado_en,
                dp.actualizado_por
            FROM detalle_pedidos AS dp
            INNER JOIN pedidos AS p ON p.id = dp.pedido_id
            INNER JOIN mesas AS m ON m.id = p.mesa_id
            INNER JOIN platos AS pl ON pl.id = dp.plato_id
            WHERE p.estado NOT IN ('PAGADO', 'ANULADO')
              AND dp.estado IN ({marcadores})
            ORDER BY {columna} {dir_sql};
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(estados))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def actualizar_estado_detalle(
        self,
        detalle_id: str,
        *,
        nuevo_estado: str,
        actualizado_por: str,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza el estado de un ítem de pedido verificando filas afectadas."""
        did = validar_uuid(detalle_id)
        uid = validar_uuid(actualizado_por)
        ahora = _ahora_iso()

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE detalle_pedidos
                    SET estado = ?, actualizado_en = ?, actualizado_por = ?
                    WHERE id = ?;
                    """,
                    (nuevo_estado, ahora, uid, did),
                )
                verificar_filas_afectadas(cursor, "detalle_pedidos", did)
            return self.obtener_detalle_por_id(did, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def eliminar_detalle_fisico(
        self,
        detalle_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> None:
        """Elimina físicamente un ítem de pedido por UUIDv4."""
        did = validar_uuid(detalle_id)

        def _ejecutar(conn: sqlite3.Connection) -> None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    "DELETE FROM detalle_pedidos WHERE id = ?;",
                    (did,),
                )
                verificar_filas_afectadas(cursor, "detalle_pedidos", did)

        if conexion is not None:
            _ejecutar(conexion)
            return
        with self._db.transaccion() as conn:
            _ejecutar(conn)
