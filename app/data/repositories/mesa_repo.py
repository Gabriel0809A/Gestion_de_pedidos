"""Repositorio SQLite para la entidad `mesas` con UUIDv4 y control de versión."""

from __future__ import annotations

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


_COLUMNAS_ORDEN_MESAS: dict[str, str] = {
    "numero": "numero",
    "capacidad": "capacidad",
    "ubicacion": "ubicacion",
    "estado": "estado",
    "activo": "activo",
}


def _validar_orden(ordenar_por: str, direccion: str) -> tuple[str, str]:
    columna = _COLUMNAS_ORDEN_MESAS.get(ordenar_por)
    if columna is None:
        raise ValueError(f"Columna de ordenamiento no permitida: {ordenar_por!r}")
    dir_norm = direccion.upper()
    if dir_norm not in ("ASC", "DESC"):
        raise ValueError(f"Dirección de ordenamiento no permitida: {direccion!r}")
    return columna, dir_norm


class MesaRepository:
    """Operaciones de persistencia parametrizadas y control optimista para `mesas`."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def crear(
        self,
        *,
        numero: int,
        capacidad: int,
        ubicacion: str,
        estado: str = "DISPONIBLE",
        activo: bool = True,
        mesa_id: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Crea una mesa nueva con UUIDv4 y versión inicial 1."""
        mid = validar_uuid(mesa_id) if mesa_id else generar_uuid()
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO mesas (
                        id, numero, capacidad, ubicacion, estado, activo, version
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 1);
                    """,
                    (mid, numero, capacidad, ubicacion.strip(), estado, activo_int),
                )
            return self.obtener_por_id(mid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_por_id(
        self,
        mesa_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene una mesa por su UUIDv4 o None si no existe."""
        mid = validar_uuid(mesa_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id, numero, capacidad, ubicacion, estado, activo, version
                    FROM mesas
                    WHERE id = ?;
                    """,
                    (mid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def obtener_por_numero(
        self,
        numero: int,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene una mesa por su número visible."""

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id, numero, capacidad, ubicacion, estado, activo, version
                    FROM mesas
                    WHERE numero = ?;
                    """,
                    (numero,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar(
        self,
        *,
        estado: str | None = None,
        ubicacion: str | None = None,
        solo_activas: bool | None = True,
        ordenar_por: str = "numero",
        direccion: str = "ASC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista mesas con filtros parametrizados y ordenamiento por lista blanca."""
        columna, dir_sql = _validar_orden(ordenar_por, direccion)
        condiciones: list[str] = []
        parametros: list[Any] = []

        if estado is not None:
            condiciones.append("estado = ?")
            parametros.append(estado)
        if ubicacion and ubicacion.strip():
            condiciones.append("ubicacion = ?")
            parametros.append(ubicacion.strip())
        if solo_activas is not None:
            condiciones.append("activo = ?")
            parametros.append(1 if solo_activas else 0)

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT id, numero, capacidad, ubicacion, estado, activo, version
            FROM mesas
            {where_sql}
            ORDER BY {columna} {dir_sql}, numero ASC;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def actualizar_datos(
        self,
        mesa_id: str,
        *,
        numero: int,
        capacidad: int,
        ubicacion: str,
        version_esperada: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza atributos de la mesa validando concurrencia optimista."""
        mid = validar_uuid(mesa_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE mesas
                    SET numero = ?, capacidad = ?, ubicacion = ?, version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (numero, capacidad, ubicacion.strip(), mid, version_esperada),
                )
                if cursor.rowcount == 0:
                    if self.obtener_por_id(mid, conexion=conn) is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No se encontró la mesa con id '{mid}'."
                        )
                    raise ErrorConcurrencia(
                        f"La mesa '{mid}' fue modificada por otra operación; recargue los datos."
                    )
            return self.obtener_por_id(mid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def actualizar_estado(
        self,
        mesa_id: str,
        *,
        nuevo_estado: str,
        version_esperada: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza el estado de la mesa verificando su versión optimista."""
        mid = validar_uuid(mesa_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE mesas
                    SET estado = ?, version = version + 1
                    WHERE id = ? AND version = ?;
                    """,
                    (nuevo_estado, mid, version_esperada),
                )
                if cursor.rowcount == 0:
                    if self.obtener_por_id(mid, conexion=conn) is None:
                        raise ErrorRecursoNoEncontrado(
                            f"No se encontró la mesa con id '{mid}'."
                        )
                    raise ErrorConcurrencia(
                        f"La mesa '{mid}' cambió de estado desde otra vista; actualice la pantalla."
                    )
            return self.obtener_por_id(mid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def cambiar_estado_activo(
        self,
        mesa_id: str,
        *,
        activo: bool,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Aplica borrado lógico (`activo = 0`) o reactivación (`activo = 1`)."""
        mid = validar_uuid(mesa_id)
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE mesas
                    SET activo = ?, version = version + 1
                    WHERE id = ?;
                    """,
                    (activo_int, mid),
                )
                verificar_filas_afectadas(cursor, "mesas", mid)
            return self.obtener_por_id(mid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)
