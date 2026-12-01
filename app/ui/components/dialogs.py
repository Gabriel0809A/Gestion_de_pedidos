"""Alertas, toasts y diálogos modales modernos propios de la aplicación (sin sonido del sistema)."""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import ttk

from app.domain.exceptions import (
    ErrorAplicacion,
    ErrorAutenticacion,
    ErrorAutorizacion,
    ErrorConcurrencia,
    ErrorIntegridadDatos,
    ErrorPersistencia,
    ErrorRecursoNoEncontrado,
    ErrorTransicionEstado,
    ErrorValidacion,
)
from app.ui.theme import ESPACIADO, FUENTES, PALETA


logger = logging.getLogger(__name__)


# Configuración visual por tipo de alerta: (icono, color_acento, fondo_suave, estilo_boton)
_ESTILOS_ALERTA: dict[str, tuple[str, str, str, str]] = {
    "exito": ("✓", PALETA["exito"], PALETA["exito_suave"], "Success.TButton"),
    "info": ("i", PALETA["primario"], PALETA["primario_suave"], "Primary.TButton"),
    "advertencia": ("!", PALETA["advertencia"], PALETA["advertencia_suave"], "Warning.TButton"),
    "error": ("✕", PALETA["peligro"], PALETA["peligro_suave"], "Danger.TButton"),
    "confirmar": ("?", PALETA["primario"], PALETA["primario_suave"], "Primary.TButton"),
}

_TOAST_ACTIVO: dict[int, tuple[tk.Frame, str | None]] = {}


def _obtener_toplevel(parent: tk.Misc | None) -> tk.Misc | None:
    if parent is None:
        return None
    try:
        if parent.winfo_exists():
            return parent.winfo_toplevel()
    except tk.TclError:
        return None
    return None


def _centrar_sobre_padre(ventana: tk.Toplevel, padre: tk.Misc | None) -> None:
    ventana.update_idletasks()
    ancho = ventana.winfo_reqwidth()
    alto = ventana.winfo_reqheight()

    if padre is not None and padre.winfo_exists():
        px = padre.winfo_rootx()
        py = padre.winfo_rooty()
        pw = padre.winfo_width()
        ph = padre.winfo_height()
        x = px + max((pw - ancho) // 2, 16)
        y = py + max((ph - alto) // 2, 16)
    else:
        sw = ventana.winfo_screenwidth()
        sh = ventana.winfo_screenheight()
        x = max((sw - ancho) // 2, 16)
        y = max((sh - alto) // 2, 16)

    ventana.geometry(f"+{x}+{y}")


def _mostrar_modal_app(
    parent: tk.Misc | None,
    *,
    tipo: str,
    titulo: str,
    mensaje: str,
    texto_aceptar: str = "Entendido",
    texto_cancelar: str | None = None,
) -> bool:
    """Muestra un diálogo modal moderno propio de la app, silencioso y centrado."""
    padre = _obtener_toplevel(parent)
    icono, acento, fondo_suave, estilo_btn = _ESTILOS_ALERTA.get(
        tipo, _ESTILOS_ALERTA["info"]
    )
    resultado = {"confirmado": False}

    ventana = tk.Toplevel(padre)
    ventana.title(titulo)
    ventana.configure(bg=PALETA["superficie"])
    ventana.resizable(False, False)
    if padre is not None:
        ventana.transient(padre)
    ventana.grab_set()

    # Franja superior de color semántico
    tk.Frame(ventana, bg=acento, height=4).pack(fill="x")

    cuerpo = tk.Frame(ventana, bg=PALETA["superficie"], padx=ESPACIADO["lg"], pady=ESPACIADO["lg"])
    cuerpo.pack(fill="both", expand=True)

    fila_superior = tk.Frame(cuerpo, bg=PALETA["superficie"])
    fila_superior.pack(fill="x", pady=(0, ESPACIADO["md"]))

    # Insignia circular de icono
    badge = tk.Label(
        fila_superior,
        text=icono,
        font=("Segoe UI", 13, "bold"),
        fg=acento,
        bg=fondo_suave,
        width=3,
        height=1,
        pady=5,
    )
    badge.pack(side="left", anchor="n", padx=(0, ESPACIADO["md"]))

    bloque_texto = tk.Frame(fila_superior, bg=PALETA["superficie"])
    bloque_texto.pack(side="left", fill="both", expand=True)

    tk.Label(
        bloque_texto,
        text=titulo,
        font=FUENTES["subtitulo"],
        fg=PALETA["texto"],
        bg=PALETA["superficie"],
        anchor="w",
        justify="left",
    ).pack(fill="x", pady=(0, ESPACIADO["xs"]))

    tk.Label(
        bloque_texto,
        text=mensaje,
        font=FUENTES["cuerpo"],
        fg=PALETA["texto_secundario"],
        bg=PALETA["superficie"],
        anchor="w",
        justify="left",
        wraplength=360,
    ).pack(fill="x")

    # Pie de botones
    pie = tk.Frame(cuerpo, bg=PALETA["superficie"])
    pie.pack(fill="x")

    def _aceptar(_event: tk.Event | None = None) -> None:
        resultado["confirmado"] = True
        ventana.destroy()

    def _cancelar(_event: tk.Event | None = None) -> None:
        resultado["confirmado"] = False
        ventana.destroy()

    btn_ok = ttk.Button(
        pie,
        text=texto_aceptar,
        style=estilo_btn,
        command=_aceptar,
    )
    btn_ok.pack(side="right")

    if texto_cancelar is not None:
        ttk.Button(
            pie,
            text=texto_cancelar,
            style="Secondary.TButton",
            command=_cancelar,
        ).pack(side="right", padx=(0, ESPACIADO["sm"]))

    ventana.bind("<Return>", _aceptar)
    ventana.bind("<Escape>", _cancelar if texto_cancelar is not None else _aceptar)
    ventana.protocol(
        "WM_DELETE_WINDOW",
        _cancelar if texto_cancelar is not None else _aceptar,
    )

    _centrar_sobre_padre(ventana, padre)
    btn_ok.focus_set()

    if padre is not None:
        padre.wait_window(ventana)
    else:
        ventana.wait_window()
    return resultado["confirmado"]


def mostrar_toast(
    parent: tk.Misc | None,
    mensaje: str,
    *,
    tipo: str = "exito",
    titulo: str | None = None,
    duracion_ms: int = 3400,
) -> None:
    """Muestra una notificación flotante moderna dentro de la app sin bloquear ni sonar."""
    padre = _obtener_toplevel(parent)
    if padre is None:
        _mostrar_modal_app(
            None,
            tipo=tipo,
            titulo=titulo or "Notificación",
            mensaje=mensaje,
        )
        return

    clave_padre = id(padre)
    previo = _TOAST_ACTIVO.pop(clave_padre, None)
    if previo is not None:
        frame_prev, after_prev = previo
        if after_prev is not None:
            try:
                padre.after_cancel(after_prev)
            except tk.TclError:
                pass
        if frame_prev.winfo_exists():
            frame_prev.destroy()

    icono, acento, fondo_suave, _ = _ESTILOS_ALERTA.get(tipo, _ESTILOS_ALERTA["info"])

    toast = tk.Frame(
        padre,
        bg=PALETA["superficie"],
        highlightbackground=acento,
        highlightthickness=1,
        bd=0,
    )

    # Barra lateral de acento
    tk.Frame(toast, bg=acento, width=5).pack(side="left", fill="y")

    contenido = tk.Frame(toast, bg=PALETA["superficie"], padx=12, pady=10)
    contenido.pack(side="left", fill="both", expand=True)

    tk.Label(
        contenido,
        text=icono,
        font=("Segoe UI", 10, "bold"),
        fg=acento,
        bg=fondo_suave,
        width=2,
        pady=2,
    ).pack(side="left", anchor="n", padx=(0, 10))

    textos = tk.Frame(contenido, bg=PALETA["superficie"])
    textos.pack(side="left", fill="both", expand=True)

    if titulo:
        tk.Label(
            textos,
            text=titulo,
            font=FUENTES["cuerpo_negrita"],
            fg=PALETA["texto"],
            bg=PALETA["superficie"],
            anchor="w",
        ).pack(fill="x")

    tk.Label(
        textos,
        text=mensaje,
        font=FUENTES["cuerpo"],
        fg=PALETA["texto_secundario"],
        bg=PALETA["superficie"],
        anchor="w",
        justify="left",
        wraplength=320,
    ).pack(fill="x")

    def _cerrar() -> None:
        actual = _TOAST_ACTIVO.get(clave_padre)
        if actual is not None and actual[0] is toast:
            _TOAST_ACTIVO.pop(clave_padre, None)
            if actual[1] is not None:
                try:
                    padre.after_cancel(actual[1])
                except tk.TclError:
                    pass
        if toast.winfo_exists():
            toast.destroy()

    btn_cerrar = tk.Label(
        contenido,
        text="✕",
        font=("Segoe UI", 9, "bold"),
        fg=PALETA["texto_secundario"],
        bg=PALETA["superficie"],
        cursor="hand2",
        padx=6,
    )
    btn_cerrar.pack(side="right", anchor="n")
    btn_cerrar.bind("<Button-1>", lambda _e: _cerrar())

    toast.place(relx=1.0, rely=1.0, x=-20, y=-44, anchor="se")
    toast.lift()

    after_id = padre.after(duracion_ms, _cerrar)
    _TOAST_ACTIVO[clave_padre] = (toast, after_id)


def mostrar_exito(
    parent: tk.Misc | None,
    mensaje: str,
    titulo: str = "Operación exitosa",
) -> None:
    """Notificación moderna tipo toast para acciones exitosas."""
    mostrar_toast(parent, mensaje, tipo="exito", titulo=titulo)


def mostrar_info(
    parent: tk.Misc | None,
    mensaje: str,
    titulo: str = "Información",
) -> None:
    """Notificación moderna tipo toast para avisos informativos."""
    mostrar_toast(parent, mensaje, tipo="info", titulo=titulo)


def mostrar_advertencia(
    parent: tk.Misc | None,
    mensaje: str,
    titulo: str = "Atención",
) -> None:
    """Alerta modal moderna y silenciosa para validaciones o advertencias."""
    _mostrar_modal_app(
        parent,
        tipo="advertencia",
        titulo=titulo,
        mensaje=mensaje,
        texto_aceptar="Entendido",
    )


def mostrar_error(
    parent: tk.Misc | None,
    mensaje: str,
    titulo: str = "Error",
) -> None:
    """Alerta modal moderna y silenciosa para errores."""
    _mostrar_modal_app(
        parent,
        tipo="error",
        titulo=titulo,
        mensaje=mensaje,
        texto_aceptar="Entendido",
    )


def confirmar_accion(
    parent: tk.Misc | None,
    mensaje: str,
    titulo: str = "Confirmar acción",
) -> bool:
    """Solicita confirmación explícita mediante un diálogo moderno de la app."""
    return _mostrar_modal_app(
        parent,
        tipo="confirmar",
        titulo=titulo,
        mensaje=mensaje,
        texto_aceptar="Confirmar",
        texto_cancelar="Cancelar",
    )


def manejar_error_ui(parent: tk.Misc | None, exc: Exception) -> None:
    """Presenta errores de dominio o inesperados con alertas modernas propias de la app."""
    if isinstance(exc, ErrorAutenticacion):
        mostrar_advertencia(parent, str(exc), titulo="Autenticación requerida")
        return
    if isinstance(exc, ErrorAutorizacion):
        mostrar_advertencia(parent, str(exc), titulo="Acceso denegado")
        return
    if isinstance(exc, ErrorConcurrencia):
        mostrar_advertencia(
            parent,
            f"{exc}\n\nLa pantalla se actualizará con el estado más reciente.",
            titulo="Conflicto de concurrencia",
        )
        return
    if isinstance(exc, (ErrorValidacion, ErrorTransicionEstado, ErrorRecursoNoEncontrado)):
        mostrar_advertencia(parent, str(exc), titulo="Validación")
        return
    if isinstance(exc, ErrorIntegridadDatos):
        mostrar_error(parent, str(exc), titulo="Integridad de datos")
        return
    if isinstance(exc, ErrorPersistencia):
        mostrar_error(parent, str(exc), titulo="Error de base de datos")
        return
    if isinstance(exc, ErrorAplicacion):
        mostrar_error(parent, str(exc), titulo="Error de aplicación")
        return

    logger.exception("Error inesperado en la interfaz gráfica.")
    mostrar_error(
        parent,
        "Ocurrió un error inesperado al procesar la operación. Revise el registro del sistema.",
        titulo="Error inesperado",
    )


def solicitar_motivo(
    parent: tk.Misc,
    *,
    titulo: str = "Motivo requerido",
    etiqueta: str = "Ingrese el motivo de la operación:",
) -> str | None:
    """Muestra un diálogo modal moderno y silencioso para capturar un motivo obligatorio."""
    padre = _obtener_toplevel(parent)
    resultado: dict[str, str | None] = {"valor": None}

    ventana = tk.Toplevel(padre)
    ventana.title(titulo)
    ventana.configure(bg=PALETA["superficie"])
    ventana.resizable(False, False)
    if padre is not None:
        ventana.transient(padre)
    ventana.grab_set()

    tk.Frame(ventana, bg=PALETA["peligro"], height=4).pack(fill="x")

    contenedor = ttk.Frame(ventana, style="Card.TFrame", padding=ESPACIADO["lg"])
    contenedor.pack(fill="both", expand=True)

    ttk.Label(contenedor, text=titulo, style="CardSubtitulo.TLabel").pack(
        anchor="w", pady=(0, ESPACIADO["xs"])
    )
    ttk.Label(contenedor, text=etiqueta, style="CardSecundario.TLabel").pack(
        anchor="w", pady=(0, ESPACIADO["sm"])
    )

    entrada_var = tk.StringVar()
    entrada = ttk.Entry(contenedor, textvariable=entrada_var, width=48)
    entrada.pack(fill="x", pady=(0, ESPACIADO["xs"]))
    entrada.focus_set()

    error_lbl = ttk.Label(
        contenedor,
        text="",
        style="CardSecundario.TLabel",
        foreground=PALETA["peligro"],
    )
    error_lbl.pack(anchor="w", pady=(0, ESPACIADO["md"]))

    def _aceptar(_event: tk.Event | None = None) -> None:
        texto = entrada_var.get().strip()
        if not texto:
            error_lbl.configure(text="Debe escribir un motivo antes de continuar.")
            entrada.focus_set()
            return
        resultado["valor"] = texto
        ventana.destroy()

    def _cancelar(_event: tk.Event | None = None) -> None:
        resultado["valor"] = None
        ventana.destroy()

    botones = ttk.Frame(contenedor, style="Card.TFrame")
    botones.pack(fill="x")
    ttk.Button(
        botones, text="Confirmar", style="Danger.TButton", command=_aceptar
    ).pack(side="right")
    ttk.Button(
        botones, text="Cancelar", style="Secondary.TButton", command=_cancelar
    ).pack(side="right", padx=(0, ESPACIADO["sm"]))

    ventana.bind("<Return>", _aceptar)
    ventana.bind("<Escape>", _cancelar)
    ventana.protocol("WM_DELETE_WINDOW", _cancelar)

    _centrar_sobre_padre(ventana, padre)

    if padre is not None:
        padre.wait_window(ventana)
    else:
        ventana.wait_window()
    return resultado["valor"]
