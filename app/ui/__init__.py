"""Capa de presentación modular en Tkinter (desacoplada de SQLite y reglas de negocio)."""

from app.ui.app_controller import AppController, ContenedorServicios
from app.ui.theme import PALETA, aplicar_tema, formatear_moneda

__all__ = [
    "AppController",
    "ContenedorServicios",
    "PALETA",
    "aplicar_tema",
    "formatear_moneda",
]
