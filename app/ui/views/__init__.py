"""Vistas modulares de la interfaz gráfica en Tkinter."""

from app.ui.views.caja_menu_view import CajaMenuView
from app.ui.views.cocina_view import CocinaView
from app.ui.views.login_view import LoginView
from app.ui.views.main_shell import MainShell
from app.ui.views.pedidos_view import PedidosView
from app.ui.views.salon_view import SalonView

__all__ = [
    "CajaMenuView",
    "CocinaView",
    "LoginView",
    "MainShell",
    "PedidosView",
    "SalonView",
]
