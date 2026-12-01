"""Capa de acceso a datos y persistencia modular en SQLite."""

from app.data.database import (
    DatabaseManager,
    ErrorBloqueoBaseDatos,
    ErrorConcurrencia,
    ErrorConexionBaseDatos,
    ErrorIntegridadDatos,
    ErrorPersistencia,
    ErrorRecursoNoEncontrado,
    cursor_seguro,
    generar_uuid,
    validar_uuid,
    verificar_filas_afectadas,
)
from app.data.schema import crear_esquema, inicializar_base_datos, sembrar_datos_prueba

__all__ = [
    "DatabaseManager",
    "ErrorBloqueoBaseDatos",
    "ErrorConcurrencia",
    "ErrorConexionBaseDatos",
    "ErrorIntegridadDatos",
    "ErrorPersistencia",
    "ErrorRecursoNoEncontrado",
    "crear_esquema",
    "cursor_seguro",
    "generar_uuid",
    "inicializar_base_datos",
    "sembrar_datos_prueba",
    "validar_uuid",
    "verificar_filas_afectadas",
]
