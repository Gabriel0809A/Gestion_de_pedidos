"""Jerarquía de excepciones tipadas de la capa de dominio y aplicación."""

from __future__ import annotations


class ErrorAplicacion(Exception):
    """Error base comprensible para las capas superiores (servicios y UI)."""


class ErrorAutenticacion(ErrorAplicacion):
    """Credenciales inválidas, usuario inactivo o ausencia de sesión activa."""


class ErrorAutorizacion(ErrorAplicacion):
    """El usuario autenticado no tiene permisos suficientes para la acción."""


class ErrorValidacion(ErrorAplicacion):
    """Datos de entrada inválidos o incumplimiento de una regla de negocio."""


class ErrorTransicionEstado(ErrorAplicacion):
    """Intento de ejecutar una transición de estado no permitida en el dominio."""


class ErrorRecursoNoEncontrado(ErrorAplicacion):
    """El registro solicitado (por UUID o clave) no existe."""


class ErrorIntegridadDatos(ErrorAplicacion):
    """Violación de unicidad o restricción referencial en la base de datos."""


class ErrorConcurrencia(ErrorAplicacion):
    """Conflicto optimista: otro flujo modificó el registro antes de guardar."""


class ErrorPersistencia(ErrorAplicacion):
    """Error técnico de acceso, bloqueo o conexión con la base de datos."""
