"""Pantalla obligatoria de inicio de sesión en Tkinter."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.ui.app_controller import AppController
from app.ui.components.widgets import CardFrame
from app.ui.theme import ESPACIADO, PALETA


class LoginView(ttk.Frame):
    """Formulario de acceso inicial sin sesión previa."""

    def __init__(self, controller: AppController, parent: tk.Misc) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._username_var = tk.StringVar()
        self._password_var = tk.StringVar()
        self._error_var = tk.StringVar()

        self._construir_ui()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        envoltura = ttk.Frame(self, style="Fondo.TFrame")
        envoltura.grid(row=0, column=0)

        tarjeta = CardFrame(envoltura, padding=ESPACIADO["xl"])
        tarjeta.pack(ipadx=36, ipady=10)

        ttk.Label(
            tarjeta.body,
            text="Gestión de Pedidos",
            style="CardTitulo.TLabel",
        ).pack(anchor="center")

        ttk.Label(
            tarjeta.body,
            text="Inicie sesión con su usuario y contraseña",
            style="CardSecundario.TLabel",
        ).pack(anchor="center", pady=(ESPACIADO["xs"], ESPACIADO["lg"]))

        ttk.Label(tarjeta.body, text="Usuario", style="CardBold.TLabel").pack(
            anchor="w", pady=(0, ESPACIADO["xs"])
        )
        self._entry_user = ttk.Entry(
            tarjeta.body,
            textvariable=self._username_var,
            width=34,
        )
        self._entry_user.pack(fill="x", pady=(0, ESPACIADO["md"]))

        ttk.Label(tarjeta.body, text="Contraseña", style="CardBold.TLabel").pack(
            anchor="w", pady=(0, ESPACIADO["xs"])
        )
        self._entry_pass = ttk.Entry(
            tarjeta.body,
            textvariable=self._password_var,
            show="•",
            width=34,
        )
        self._entry_pass.pack(fill="x", pady=(0, ESPACIADO["sm"]))

        self._lbl_error = ttk.Label(
            tarjeta.body,
            textvariable=self._error_var,
            style="CardSecundario.TLabel",
            foreground=PALETA["peligro"],
            wraplength=290,
        )
        self._lbl_error.pack(anchor="w", pady=(0, ESPACIADO["md"]))

        self._btn_ingresar = ttk.Button(
            tarjeta.body,
            text="Iniciar sesión",
            style="Primary.TButton",
            command=self._intentar_login,
        )
        self._btn_ingresar.pack(fill="x", pady=(0, ESPACIADO["md"]))

        ttk.Separator(tarjeta.body, orient="horizontal").pack(
            fill="x", pady=(0, ESPACIADO["sm"])
        )
        ttk.Label(
            tarjeta.body,
            text=(
                "Usuarios ficticios de prueba:\n"
                "• admin_demo / Admin123! (Administrador)\n"
                "• cajero_demo / Cajero123! (Cajero)\n"
                "• mozo_demo / Mozo123! (Mozo)\n"
                "• cocina_demo / Cocina123! (Cocina)"
            ),
            style="CardSecundario.TLabel",
            justify="left",
        ).pack(anchor="w")

        self._entry_user.bind("<Return>", lambda _e: self._entry_pass.focus_set())
        self._entry_pass.bind("<Return>", lambda _e: self._intentar_login())
        self._entry_user.focus_set()

    def _intentar_login(self) -> None:
        usuario = self._username_var.get().strip()
        clave = self._password_var.get()

        if not usuario or not clave:
            self._error_var.set("Ingrese su usuario y contraseña para continuar.")
            if not usuario:
                self._entry_user.focus_set()
            else:
                self._entry_pass.focus_set()
            return

        self._error_var.set("")
        sesion = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.login(usuario, clave),
            parent=self,
        )
        if sesion is not None:
            self._password_var.set("")
            self._controller.al_autenticar(sesion)
        else:
            self._password_var.set("")
            self._entry_pass.focus_set()
