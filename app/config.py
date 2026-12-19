"""Configuración centralizada de la aplicación."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys


def _resolver_raiz_datos() -> Path:
    """Retorna la carpeta base persistente (junto al .exe si está congelado)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


RAIZ_PROYECTO = _resolver_raiz_datos()


@dataclass(frozen=True)
class AppConfig:
    """Parámetros de persistencia, seguridad y presentación."""

    titulo_app: str = "Sistema de Gestión de Pedidos - Restaurante"
    db_path: Path = RAIZ_PROYECTO / "data" / "restaurante.db"
    busy_timeout_ms: int = 5000
    timeout_conexion_segundos: float = 5.0
    iteraciones_pbkdf2: int = 200_000
    incluir_datos_prueba: bool = True
    geometria_inicial: str = "1240x760"
    min_ancho: int = 1040
    min_alto: int = 680
    intervalo_refresco_cocina_ms: int = 8000
