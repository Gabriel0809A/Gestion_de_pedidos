"""Repositorio SQLite para `categorias` y `platos` (UUIDv4, borrado lógico y cascada)."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.data.database import (
    DatabaseManager,
    cursor_seguro,
    generar_uuid,
    validar_uuid,
    verificar_filas_afectadas,
)


_COLUMNAS_ORDEN_CATEGORIAS: dict[str, str] = {
    "orden_visual": "orden_visual",
    "nombre": "nombre",
    "activo": "activo",
}

_COLUMNAS_ORDEN_PLATOS: dict[str, str] = {
    "nombre": "p.nombre",
    "precio": "p.precio",
    "stock": "p.stock",
    "disponible": "p.disponible",
    "categoria": "c.nombre",
    "orden_categoria": "c.orden_visual",
}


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


class MenuRepository:
    """Operaciones de persistencia parametrizadas para categorías y platos."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Categorías
    # ------------------------------------------------------------------

    def crear_categoria(
        self,
        *,
        nombre: str,
        descripcion: str = "",
        orden_visual: int = 0,
        activo: bool = True,
        categoria_id: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Crea una categoría con UUIDv4."""
        cid = validar_uuid(categoria_id) if categoria_id else generar_uuid()
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO categorias (id, nombre, descripcion, orden_visual, activo)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (cid, nombre.strip(), descripcion.strip(), orden_visual, activo_int),
                )
            return self.obtener_categoria_por_id(cid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_categoria_por_id(
        self,
        categoria_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene una categoría por su UUIDv4."""
        cid = validar_uuid(categoria_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id, nombre, descripcion, orden_visual, activo
                    FROM categorias
                    WHERE id = ?;
                    """,
                    (cid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar_categorias(
        self,
        *,
        solo_activas: bool | None = True,
        ordenar_por: str = "orden_visual",
        direccion: str = "ASC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista categorías con filtro opcional y ordenamiento seguro."""
        columna, dir_sql = _validar_orden(
            _COLUMNAS_ORDEN_CATEGORIAS, ordenar_por, direccion
        )
        condiciones: list[str] = []
        parametros: list[Any] = []

        if solo_activas is not None:
            condiciones.append("activo = ?")
            parametros.append(1 if solo_activas else 0)

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT id, nombre, descripcion, orden_visual, activo
            FROM categorias
            {where_sql}
            ORDER BY {columna} {dir_sql}, nombre ASC;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def actualizar_categoria(
        self,
        categoria_id: str,
        *,
        nombre: str,
        descripcion: str,
        orden_visual: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza los datos editables de una categoría."""
        cid = validar_uuid(categoria_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE categorias
                    SET nombre = ?, descripcion = ?, orden_visual = ?
                    WHERE id = ?;
                    """,
                    (nombre.strip(), descripcion.strip(), orden_visual, cid),
                )
                verificar_filas_afectadas(cursor, "categorias", cid)
            return self.obtener_categoria_por_id(cid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def cambiar_estado_activo_categoria(
        self,
        categoria_id: str,
        *,
        activo: bool,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Aplica borrado lógico (`activo = 0`) o reactivación (`activo = 1`)."""
        cid = validar_uuid(categoria_id)
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE categorias
                    SET activo = ?
                    WHERE id = ?;
                    """,
                    (activo_int, cid),
                )
                verificar_filas_afectadas(cursor, "categorias", cid)
            return self.obtener_categoria_por_id(cid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def eliminar_categoria_en_cascada(
        self,
        categoria_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> None:
        """Elimina físicamente una categoría y sus platos asociados (ON DELETE CASCADE).

        Si algún plato de la categoría está referenciado en `detalle_pedidos`,
        SQLite rechaza el borrado por `ON DELETE RESTRICT` preservando el historial.
        """
        cid = validar_uuid(categoria_id)

        def _ejecutar(conn: sqlite3.Connection) -> None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    "DELETE FROM categorias WHERE id = ?;",
                    (cid,),
                )
                verificar_filas_afectadas(cursor, "categorias", cid)

        if conexion is not None:
            _ejecutar(conexion)
            return
        with self._db.transaccion() as conn:
            _ejecutar(conn)

    # ------------------------------------------------------------------
    # Platos
    # ------------------------------------------------------------------

    def crear_plato(
        self,
        *,
        categoria_id: str,
        nombre: str,
        precio: float,
        descripcion: str = "",
        disponible: bool = True,
        stock: int | None = None,
        activo: bool = True,
        plato_id: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Crea un plato con UUIDv4 asociado a una categoría."""
        pid = validar_uuid(plato_id) if plato_id else generar_uuid()
        cid = validar_uuid(categoria_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO platos (
                        id, categoria_id, nombre, descripcion,
                        precio, disponible, stock, activo
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        pid,
                        cid,
                        nombre.strip(),
                        descripcion.strip(),
                        precio,
                        1 if disponible else 0,
                        stock,
                        1 if activo else 0,
                    ),
                )
            return self.obtener_plato_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_plato_por_id(
        self,
        plato_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un plato por su UUIDv4 junto con el nombre de su categoría."""
        pid = validar_uuid(plato_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT p.id, p.categoria_id, c.nombre AS categoria_nombre,
                           p.nombre, p.descripcion, p.precio,
                           p.disponible, p.stock, p.activo
                    FROM platos AS p
                    INNER JOIN categorias AS c ON c.id = p.categoria_id
                    WHERE p.id = ?;
                    """,
                    (pid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def listar_platos(
        self,
        *,
        categoria_id: str | None = None,
        solo_activos: bool | None = True,
        solo_disponibles: bool | None = None,
        busqueda: str | None = None,
        ordenar_por: str = "orden_categoria",
        direccion: str = "ASC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista platos con filtros parametrizados y ordenamiento seguro."""
        columna, dir_sql = _validar_orden(
            _COLUMNAS_ORDEN_PLATOS, ordenar_por, direccion
        )
        condiciones: list[str] = []
        parametros: list[Any] = []

        if categoria_id is not None:
            condiciones.append("p.categoria_id = ?")
            parametros.append(validar_uuid(categoria_id))
        if solo_activos is not None:
            condiciones.append("p.activo = ?")
            parametros.append(1 if solo_activos else 0)
            if solo_activos:
                condiciones.append("c.activo = 1")
        if solo_disponibles is not None:
            condiciones.append("p.disponible = ?")
            parametros.append(1 if solo_disponibles else 0)
        if busqueda and busqueda.strip():
            patron = f"%{busqueda.strip()}%"
            condiciones.append("(p.nombre LIKE ? OR p.descripcion LIKE ?)")
            parametros.extend([patron, patron])

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT p.id, p.categoria_id, c.nombre AS categoria_nombre,
                   p.nombre, p.descripcion, p.precio,
                   p.disponible, p.stock, p.activo
            FROM platos AS p
            INNER JOIN categorias AS c ON c.id = p.categoria_id
            {where_sql}
            ORDER BY {columna} {dir_sql}, p.nombre ASC;
        """

        def _ejecutar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(consulta, tuple(parametros))
                return [dict(fila) for fila in cursor.fetchall()]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def actualizar_plato(
        self,
        plato_id: str,
        *,
        categoria_id: str,
        nombre: str,
        descripcion: str,
        precio: float,
        disponible: bool,
        stock: int | None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza los datos de un plato existente."""
        pid = validar_uuid(plato_id)
        cid = validar_uuid(categoria_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE platos
                    SET categoria_id = ?, nombre = ?, descripcion = ?,
                        precio = ?, disponible = ?, stock = ?
                    WHERE id = ?;
                    """,
                    (
                        cid,
                        nombre.strip(),
                        descripcion.strip(),
                        precio,
                        1 if disponible else 0,
                        stock,
                        pid,
                    ),
                )
                verificar_filas_afectadas(cursor, "platos", pid)
            return self.obtener_plato_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def ajustar_stock_plato(
        self,
        plato_id: str,
        *,
        delta: int,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Ajusta atómicamente el stock de un plato con control de inventario (stock NOT NULL).

        Si `stock` es NULL (ilimitado), conserva NULL sin alterar el registro.
        """
        pid = validar_uuid(plato_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE platos
                    SET stock = CASE
                        WHEN stock IS NULL THEN NULL
                        ELSE stock + ?
                    END
                    WHERE id = ?;
                    """,
                    (delta, pid),
                )
                verificar_filas_afectadas(cursor, "platos", pid)
            return self.obtener_plato_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def cambiar_estado_activo_plato(
        self,
        plato_id: str,
        *,
        activo: bool,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Aplica borrado lógico (`activo = 0`) o reactivación (`activo = 1`) de un plato."""
        pid = validar_uuid(plato_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE platos
                    SET activo = ?
                    WHERE id = ?;
                    """,
                    (1 if activo else 0, pid),
                )
                verificar_filas_afectadas(cursor, "platos", pid)
            return self.obtener_plato_por_id(pid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def eliminar_plato_fisico(
        self,
        plato_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> None:
        """Elimina físicamente un plato sin historial en `detalle_pedidos` (`ON DELETE RESTRICT`)."""
        pid = validar_uuid(plato_id)

        def _ejecutar(conn: sqlite3.Connection) -> None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    "DELETE FROM platos WHERE id = ?;",
                    (pid,),
                )
                verificar_filas_afectadas(cursor, "platos", pid)

        if conexion is not None:
            _ejecutar(conexion)
            return
        with self._db.transaccion() as conn:
            _ejecutar(conn)
