"""Repositorio SQLite para la entidad `usuarios` (UUIDv4, nombres y apellidos)."""

from __future__ import annotations

from datetime import datetime
import sqlite3
from typing import Any

from app.data.database import (
    DatabaseManager,
    cursor_seguro,
    generar_uuid,
    validar_uuid,
    verificar_filas_afectadas,
)


_COLUMNAS_ORDEN_USUARIOS: dict[str, str] = {
    "username": "username",
    "nombres": "nombres",
    "apellidos": "apellidos",
    "rol": "rol",
    "activo": "activo",
    "creado_en": "creado_en",
}


def _ahora_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _validar_orden(ordenar_por: str, direccion: str) -> tuple[str, str]:
    columna = _COLUMNAS_ORDEN_USUARIOS.get(ordenar_por)
    if columna is None:
        raise ValueError(f"Columna de ordenamiento no permitida: {ordenar_por!r}")
    dir_norm = direccion.upper()
    if dir_norm not in ("ASC", "DESC"):
        raise ValueError(f"Dirección de ordenamiento no permitida: {direccion!r}")
    return columna, dir_norm


class UsuarioRepository:
    """Operaciones de persistencia parametrizadas para `usuarios`."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def crear(
        self,
        *,
        username: str,
        nombres: str,
        apellidos: str,
        password_hash: str,
        password_salt: str,
        rol: str,
        activo: bool = True,
        usuario_id: str | None = None,
        creado_en: str | None = None,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Inserta un usuario con UUIDv4 y retorna el registro persistido."""
        uid = validar_uuid(usuario_id) if usuario_id else generar_uuid()
        timestamp = creado_en or _ahora_iso()
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    INSERT INTO usuarios (
                        id, username, nombres, apellidos,
                        password_hash, password_salt, rol, activo, creado_en
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        uid,
                        username.strip(),
                        nombres.strip(),
                        apellidos.strip(),
                        password_hash,
                        password_salt,
                        rol,
                        activo_int,
                        timestamp,
                    ),
                )
            return self.obtener_por_id(uid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def obtener_por_id(
        self,
        usuario_id: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un usuario por su UUIDv4 o None si no existe."""
        uid = validar_uuid(usuario_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id, username, nombres, apellidos,
                           password_hash, password_salt, rol, activo, creado_en
                    FROM usuarios
                    WHERE id = ?;
                    """,
                    (uid,),
                )
                fila = cursor.fetchone()
                return dict(fila) if fila is not None else None

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.conexion_lectura() as conn:
            return _ejecutar(conn)

    def obtener_por_username(
        self,
        username: str,
        *,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        """Obtiene un usuario por su nombre de acceso (username)."""

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any] | None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    SELECT id, username, nombres, apellidos,
                           password_hash, password_salt, rol, activo, creado_en
                    FROM usuarios
                    WHERE LOWER(username) = LOWER(?);
                    """,
                    (username.strip(),),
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
        rol: str | None = None,
        solo_activos: bool | None = None,
        busqueda: str | None = None,
        ordenar_por: str = "apellidos",
        direccion: str = "ASC",
        conexion: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        """Lista usuarios aplicando filtros parametrizados y ordenamiento seguro."""
        columna, dir_sql = _validar_orden(ordenar_por, direccion)
        condiciones: list[str] = []
        parametros: list[Any] = []

        if rol is not None:
            condiciones.append("rol = ?")
            parametros.append(rol)
        if solo_activos is not None:
            condiciones.append("activo = ?")
            parametros.append(1 if solo_activos else 0)
        if busqueda and busqueda.strip():
            patron = f"%{busqueda.strip()}%"
            condiciones.append(
                "(username LIKE ? OR nombres LIKE ? OR apellidos LIKE ?)"
            )
            parametros.extend([patron, patron, patron])

        where_sql = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
        consulta = f"""
            SELECT id, username, nombres, apellidos, rol, activo, creado_en
            FROM usuarios
            {where_sql}
            ORDER BY {columna} {dir_sql}, username ASC;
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
        usuario_id: str,
        *,
        nombres: str,
        apellidos: str,
        rol: str,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Actualiza nombres, apellidos y rol de un usuario existente."""
        uid = validar_uuid(usuario_id)

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET nombres = ?, apellidos = ?, rol = ?
                    WHERE id = ?;
                    """,
                    (nombres.strip(), apellidos.strip(), rol, uid),
                )
                verificar_filas_afectadas(cursor, "usuarios", uid)
            return self.obtener_por_id(uid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)

    def actualizar_credenciales(
        self,
        usuario_id: str,
        *,
        password_hash: str,
        password_salt: str,
        conexion: sqlite3.Connection | None = None,
    ) -> None:
        """Actualiza el hash y salt de contraseña de un usuario."""
        uid = validar_uuid(usuario_id)

        def _ejecutar(conn: sqlite3.Connection) -> None:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET password_hash = ?, password_salt = ?
                    WHERE id = ?;
                    """,
                    (password_hash, password_salt, uid),
                )
                verificar_filas_afectadas(cursor, "usuarios", uid)

        if conexion is not None:
            _ejecutar(conexion)
            return
        with self._db.transaccion() as conn:
            _ejecutar(conn)

    def cambiar_estado_activo(
        self,
        usuario_id: str,
        *,
        activo: bool,
        conexion: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Aplica borrado lógico (`activo = 0`) o reactivación (`activo = 1`)."""
        uid = validar_uuid(usuario_id)
        activo_int = 1 if activo else 0

        def _ejecutar(conn: sqlite3.Connection) -> dict[str, Any]:
            with cursor_seguro(conn) as cursor:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET activo = ?
                    WHERE id = ?;
                    """,
                    (activo_int, uid),
                )
                verificar_filas_afectadas(cursor, "usuarios", uid)
            return self.obtener_por_id(uid, conexion=conn)  # type: ignore[return-value]

        if conexion is not None:
            return _ejecutar(conexion)
        with self._db.transaccion() as conn:
            return _ejecutar(conn)
