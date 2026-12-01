"""Vistas modulares de la interfaz gráfica en Tkinter."""

from app.ui.views.admin_view import AdminView
from app.ui.views.auditoria_view import AuditoriaView
from app.ui.views.caja_view import CajaView
from app.ui.views.cocina_view import CocinaView
from app.ui.views.login_view import LoginView
from app.ui.views.main_shell import MainShell
from app.ui.views.menu_view import MenuView
from app.ui.views.pedidos_view import PedidosView
from app.ui.views.salon_view import SalonView

__all__ = [
    "AdminView",
    "AuditoriaView",
    "CajaView",
    "CocinaView",
    "LoginView",
    "MainShell",
    "MenuView",
    "PedidosView",
    "SalonView",
]
