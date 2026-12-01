"""Utilidad interna para traducir errores de la capa de datos a errores de dominio."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from app.data.database import (
    ErrorBloqueoBaseDatos as ErrorBloqueoBD,
    ErrorConcurrencia as ErrorConcurrenciaBD,
    ErrorIntegridadDatos as ErrorIntegridadBD,
    ErrorPersistencia as ErrorPersistenciaBD,
    ErrorRecursoNoEncontrado as ErrorNoEncontradoBD,
)
from app.domain.exceptions import (
    ErrorConcurrencia,
    ErrorIntegridadDatos,
    ErrorPersistencia,
    ErrorRecursoNoEncontrado,
    ErrorValidacion,
)


@contextmanager
def traducir_errores_datos() -> Iterator[None]:
    """Convierte excepciones de SQLite/repositorios a excepciones del dominio."""
    try:
        yield
    except ErrorConcurrenciaBD as exc:
        raise ErrorConcurrencia(str(exc)) from exc
    except ErrorNoEncontradoBD as exc:
        raise ErrorRecursoNoEncontrado(str(exc)) from exc
    except ErrorIntegridadBD as exc:
        raise ErrorIntegridadDatos(
            "La operación incumple una restricción de integridad de datos "
            "(valor duplicado o registro vinculado a historial)."
        ) from exc
    except ErrorBloqueoBD as exc:
        raise ErrorPersistencia(
            "La base de datos está temporalmente ocupada. Intente nuevamente en unos segundos."
        ) from exc
    except ErrorPersistenciaBD as exc:
        raise ErrorPersistencia(
            f"Ocurrió un error al acceder a la base de datos: {exc}"
        ) from exc
    except ValueError as exc:
        raise ErrorValidacion(str(exc)) from exc
