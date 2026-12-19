"""Módulo de conexión, transacciones atómicas y cierre seguro para SQLite.

Responsabilidades:
- Administrar la apertura y cierre ordenado de conexiones y cursores SQLite.
- Aplicar PRAGMAs obligatorios de integridad referencial, WAL y busy_timeout.
- Proveer transacciones atómicas (BEGIN IMMEDIATE / COMMIT / ROLLBACK).
- Traducir errores de sqlite3 a excepciones de persistencia controladas.
- Generar y validar identificadores UUIDv4.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
import sys
import threading
from typing import Iterator
import uuid


def _ruta_bd_por_defecto() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "data" / "restaurante.db"
    return Path(__file__).resolve().parents[2] / "data" / "restaurante.db"


RUTA_BD_POR_DEFECTO = _ruta_bd_por_defecto()
BUSY_TIMEOUT_MS_POR_DEFECTO = 5000
TIMEOUT_CONEXION_SEGUNDOS = 5.0


class ErrorPersistencia(Exception):
    """Error base de la capa de persistencia en SQLite."""


class ErrorIntegridadDatos(ErrorPersistencia):
    """Violación de restricciones UNIQUE, NOT NULL, CHECK o FOREIGN KEY."""


class ErrorBloqueoBaseDatos(ErrorPersistencia):
    """Error operativo por contención o bloqueo temporal de la base de datos."""


class ErrorConexionBaseDatos(ErrorPersistencia):
    """Error operativo al abrir, consultar o cerrar la base de datos."""


class ErrorRecursoNoEncontrado(ErrorPersistencia):
    """Se intentó actualizar o eliminar un identificador inexistente."""


class ErrorConcurrencia(ErrorPersistencia):
    """Conflicto de versión optimista: el registro fue modificado por otra operación."""


def generar_uuid() -> str:
    """Genera un identificador único UUIDv4 en formato canónico de 36 caracteres."""
    return str(uuid.uuid4())


def validar_uuid(valor: str) -> str:
    """Valida que una cadena corresponda a un UUIDv4 canónico de 36 caracteres."""
    if not isinstance(valor, str):
        raise ValueError("El identificador UUID debe ser una cadena de texto.")
    limpio = valor.strip()
    try:
        parsed = uuid.UUID(limpio, version=4)
    except ValueError as exc:
        raise ValueError(f"Identificador UUIDv4 inválido: {valor!r}") from exc
    if str(parsed) != limpio.lower():
        raise ValueError(f"El UUIDv4 debe tener formato canónico: {valor!r}")
    return str(parsed)


def traducir_error_sqlite(exc: sqlite3.Error) -> ErrorPersistencia:
    """Traduce una excepción de sqlite3 a una excepción de persistencia tipada."""
    if isinstance(exc, sqlite3.IntegrityError):
        return ErrorIntegridadDatos(
            f"Violación de integridad de datos en SQLite: {exc}"
        )
    if isinstance(exc, sqlite3.OperationalError):
        mensaje = str(exc).lower()
        if "locked" in mensaje or "busy" in mensaje:
            return ErrorBloqueoBaseDatos(
                "La base de datos está temporalmente ocupada por otra operación."
            )
        return ErrorConexionBaseDatos(
            f"Error operativo en la base de datos SQLite: {exc}"
        )
    return ErrorConexionBaseDatos(f"Error de persistencia en SQLite: {exc}")


@contextmanager
def cursor_seguro(conexion: sqlite3.Connection) -> Iterator[sqlite3.Cursor]:
    """Entrega un cursor y garantiza su cierre incluso ante excepciones."""
    cursor = conexion.cursor()
    try:
        yield cursor
    finally:
        cursor.close()


def verificar_filas_afectadas(
    cursor: sqlite3.Cursor,
    entidad: str,
    identificador: str,
) -> None:
    """Verifica explícitamente que una actualización o borrado afectó al menos una fila."""
    if cursor.rowcount == 0:
        raise ErrorRecursoNoEncontrado(
            f"No se encontró el registro en '{entidad}' con id '{identificador}'."
        )


class DatabaseManager:
    """Gestor modular de conexiones y transacciones atómicas para SQLite."""

    def __init__(
        self,
        db_path: str | Path = RUTA_BD_POR_DEFECTO,
        busy_timeout_ms: int = BUSY_TIMEOUT_MS_POR_DEFECTO,
        timeout_segundos: float = TIMEOUT_CONEXION_SEGUNDOS,
    ) -> None:
        self._es_memoria = str(db_path) == ":memory:"
        self.db_path = Path(db_path) if not self._es_memoria else Path(":memory:")
        self.busy_timeout_ms = busy_timeout_ms
        self.timeout_segundos = timeout_segundos
        self._write_lock = threading.RLock()

    def _asegurar_directorio(self) -> None:
        if not self._es_memoria:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _configurar_conexion(self, conexion: sqlite3.Connection) -> None:
        conexion.row_factory = sqlite3.Row
        with cursor_seguro(conexion) as cursor:
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)};")
            if not self._es_memoria:
                cursor.execute("PRAGMA journal_mode = WAL;")
                cursor.execute("PRAGMA synchronous = NORMAL;")

    def _abrir_conexion(self) -> sqlite3.Connection:
        self._asegurar_directorio()
        destino = ":memory:" if self._es_memoria else str(self.db_path)
        try:
            conexion = sqlite3.connect(
                destino,
                timeout=self.timeout_segundos,
                isolation_level=None,
            )
            self._configurar_conexion(conexion)
            return conexion
        except sqlite3.Error as exc:
            raise traducir_error_sqlite(exc) from exc

    @contextmanager
    def conexion_lectura(self) -> Iterator[sqlite3.Connection]:
        """Abre una conexión de solo lectura con cierre garantizado."""
        conexion = self._abrir_conexion()
        try:
            yield conexion
        except sqlite3.Error as exc:
            raise traducir_error_sqlite(exc) from exc
        finally:
            conexion.close()

    @contextmanager
    def transaccion(self) -> Iterator[sqlite3.Connection]:
        """Ejecuta un bloque dentro de una transacción atómica BEGIN IMMEDIATE.

        Confirma con COMMIT si finaliza sin errores o revierte con ROLLBACK
        ante cualquier excepción, cerrando siempre la conexión y liberando el lock.
        """
        with self._write_lock:
            conexion = self._abrir_conexion()
            try:
                conexion.execute("BEGIN IMMEDIATE;")
                yield conexion
                conexion.execute("COMMIT;")
            except sqlite3.Error as exc:
                if conexion.in_transaction:
                    conexion.execute("ROLLBACK;")
                raise traducir_error_sqlite(exc) from exc
            except Exception:
                if conexion.in_transaction:
                    conexion.execute("ROLLBACK;")
                raise
            finally:
                conexion.close()
