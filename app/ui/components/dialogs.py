"""Alertas, toasts y diálogos modales propios estilo web (sin barra de título de Windows)."""

from __future__ import annotations

import logging
import tkinter as tk
from typing import Any, Callable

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
from app.ui.components.icons import (
    TIENE_PIL,
    render_circulo_badge,
    render_rect_redondeado,
)
from app.ui.components.widgets import ModernEntry, PillButton
from app.ui.theme import (
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    PALETA,
)


logger = logging.getLogger(__name__)


# Configuración visual por tipo: (símbolo, color_acento, fondo_suave, variante_boton)
_ESTILOS_ALERTA: dict[str, tuple[str, str, str, str]] = {
    "exito": ("✓", PALETA["exito_acento"], PALETA["exito_suave"], "success"),
    "confirmar": ("?", PALETA["exito_acento"], PALETA["exito_suave"], "success"),
    "info": ("i", PALETA["primario"], PALETA["primario_suave"], "primary"),
    "advertencia": ("!", PALETA["advertencia_acento"], PALETA["advertencia_suave"], "warning"),
    "error": ("✕", PALETA["peligro_acento"], PALETA["peligro_suave"], "danger"),
}

_TOAST_ACTIVO: dict[int, tuple[tk.Frame, str | None]] = {}
_CHROMA_MODAL = "#A6A29E"


def _obtener_toplevel(parent: tk.Misc | None) -> tk.Misc | None:
    if parent is None:
        return None
    try:
        if parent.winfo_exists():
            return parent.winfo_toplevel()
    except tk.TclError:
        return None
    return None


def _crear_insignia_circular(
    parent: tk.Misc,
    *,
    simbolo: str,
    color_acento: str,
    fondo_suave: str,
    diametro: int = 42,
    tamano_fuente: int = 14,
) -> tuple[tk.Canvas, Any]:
    canvas = tk.Canvas(
        parent,
        width=diametro,
        height=diametro,
        bg=PALETA["superficie"],
        highlightthickness=0,
        bd=0,
    )
    img: Any = None
    if TIENE_PIL:
        img = render_circulo_badge(
            diametro,
            fill=fondo_suave,
            bg=PALETA["superficie"],
        )
        canvas.create_image(0, 0, image=img, anchor="nw")
    else:
        canvas.create_oval(2, 2, diametro - 2, diametro - 2, fill=fondo_suave, outline="")

    canvas.create_text(
        diametro // 2,
        diametro // 2,
        text=simbolo,
        fill=color_acento,
        font=(FAMILIA_DISPLAY, tamano_fuente, "bold"),
    )
    return canvas, img


def _crear_overlay_y_modal(
    padre: tk.Misc | None,
    *,
    color_acento: str,
    ancho_contenido: int = 410,
) -> tuple[tk.Toplevel | None, tk.Toplevel, tk.Frame, Callable[[], None]]:
    """Crea un velo oscuro translúcido sobre la ventana padre y un modal sin bordes nativos."""
    overlay: tk.Toplevel | None = None
    if padre is not None and padre.winfo_exists():
        padre.update_idletasks()
        px = padre.winfo_rootx()
        py = padre.winfo_rooty()
        pw = max(padre.winfo_width(), 300)
        ph = max(padre.winfo_height(), 200)

        overlay = tk.Toplevel(padre)
        overlay.withdraw()
        overlay.wm_overrideredirect(True)
        overlay.configure(bg="#1C1917")
        overlay.geometry(f"{pw}x{ph}+{px}+{py}")
        try:
            overlay.attributes("-alpha", 0.36)
        except tk.TclError:
            pass
        overlay.deiconify()
        overlay.lift()

    modal = tk.Toplevel(padre)
    modal.withdraw()
    modal.wm_overrideredirect(True)

    usa_transparencia = False
    if TIENE_PIL:
        try:
            modal.configure(bg=_CHROMA_MODAL)
            modal.attributes("-transparentcolor", _CHROMA_MODAL)
            usa_transparencia = True
        except tk.TclError:
            modal.configure(bg=PALETA["borde"])
    else:
        modal.configure(bg=PALETA["borde"])

    # Lienzo de la tarjeta blanca redondeada con franja superior de acento integrada
    pad_x = 22
    pad_y = 20
    alto_acento = 5
    radio = 16

    if usa_transparencia:
        canvas_card = tk.Canvas(
            modal,
            bg=_CHROMA_MODAL,
            highlightthickness=0,
            bd=0,
        )
        canvas_card.pack(fill="both", expand=True)

        cuerpo = tk.Frame(
            canvas_card,
            bg=PALETA["superficie"],
            width=ancho_contenido,
            bd=0,
            highlightthickness=0,
        )
        win_id = canvas_card.create_window(
            pad_x,
            alto_acento + pad_y,
            window=cuerpo,
            anchor="nw",
            width=ancho_contenido,
        )
        estado_render: dict[str, Any] = {"img": None, "bg_id": None, "tam": (0, 0)}

        def _ajustar_modal() -> None:
            cuerpo.update_idletasks()
            req_h = max(80, cuerpo.winfo_reqheight())
            total_w = ancho_contenido + pad_x * 2
            total_h = req_h + pad_y * 2 + alto_acento
            if estado_render["tam"] != (total_w, total_h):
                estado_render["tam"] = (total_w, total_h)
                canvas_card.configure(width=total_w, height=total_h)
                canvas_card.itemconfigure(win_id, width=ancho_contenido, height=req_h)
                img = render_rect_redondeado(
                    total_w,
                    total_h,
                    radio=radio,
                    fill=PALETA["superficie"],
                    outline="#D6CFC7",
                    outline_width=1.2,
                    bg=_CHROMA_MODAL,
                    acento_superior=color_acento,
                    alto_acento=alto_acento,
                    sombra=False,
                    escala=2,
                )
                estado_render["img"] = img
                if estado_render["bg_id"] is None:
                    estado_render["bg_id"] = canvas_card.create_image(
                        0, 0, image=img, anchor="nw"
                    )
                else:
                    canvas_card.itemconfigure(estado_render["bg_id"], image=img)
                canvas_card.tag_lower(estado_render["bg_id"])
            _posicionar_modal(modal, padre, total_w, total_h)

        cuerpo._ajustar_modal = _ajustar_modal  # type: ignore[attr-defined]
    else:
        marco = tk.Frame(modal, bg=PALETA["superficie"], bd=0)
        marco.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Frame(marco, bg=color_acento, height=alto_acento).pack(fill="x")
        cuerpo = tk.Frame(marco, bg=PALETA["superficie"], padx=pad_x, pady=pad_y)
        cuerpo.pack(fill="both", expand=True)

        def _ajustar_modal() -> None:
            modal.update_idletasks()
            _posicionar_modal(
                modal,
                padre,
                max(ancho_contenido + pad_x * 2, modal.winfo_reqwidth()),
                modal.winfo_reqheight(),
            )

        cuerpo._ajustar_modal = _ajustar_modal  # type: ignore[attr-defined]

    def _cerrar_todo() -> None:
        try:
            modal.grab_release()
        except tk.TclError:
            pass
        if modal.winfo_exists():
            modal.destroy()
        if overlay is not None and overlay.winfo_exists():
            overlay.destroy()
        if padre is not None and padre.winfo_exists():
            try:
                padre.lift()
                padre.focus_force()
            except tk.TclError:
                pass

    return overlay, modal, cuerpo, _cerrar_todo


def _posicionar_modal(
    modal: tk.Toplevel,
    padre: tk.Misc | None,
    ancho: int,
    alto: int,
) -> None:
    if padre is not None and padre.winfo_exists():
        px = padre.winfo_rootx()
        py = padre.winfo_rooty()
        pw = padre.winfo_width()
        ph = padre.winfo_height()
        x = px + max((pw - ancho) // 2, 16)
        y = py + max((ph - alto) // 2, 16)
    else:
        sw = modal.winfo_screenwidth()
        sh = modal.winfo_screenheight()
        x = max((sw - ancho) // 2, 16)
        y = max((sh - alto) // 2, 16)
    modal.geometry(f"{ancho}x{alto}+{x}+{y}")


def _agregar_boton_cerrar(parent: tk.Misc, al_cerrar: Callable[[], None]) -> tk.Label:
    btn_x = tk.Label(
        parent,
        text="×",
        font=(FAMILIA_DISPLAY, 14, "bold"),
        fg=PALETA["texto_terciario"],
        bg=PALETA["superficie"],
        cursor="hand2",
        padx=4,
    )
    btn_x.bind("<Button-1>", lambda _e: al_cerrar())
    btn_x.bind("<Enter>", lambda _e: btn_x.configure(fg=PALETA["texto"]))
    btn_x.bind("<Leave>", lambda _e: btn_x.configure(fg=PALETA["texto_terciario"]))
    return btn_x


def _mostrar_modal_app(
    parent: tk.Misc | None,
    *,
    tipo: str,
    titulo: str,
    mensaje: str,
    texto_aceptar: str = "Entendido",
    texto_cancelar: str | None = None,
) -> bool:
    """Muestra un diálogo modal propio sin bordes nativos, con overlay atenuado y centrado."""
    padre = _obtener_toplevel(parent)
    icono, acento, fondo_suave, variante_btn = _ESTILOS_ALERTA.get(
        tipo, _ESTILOS_ALERTA["info"]
    )
    resultado = {"confirmado": False}

    overlay, modal, cuerpo, cerrar_todo = _crear_overlay_y_modal(
        padre,
        color_acento=acento,
        ancho_contenido=400,
    )

    def _aceptar(_event: tk.Event | None = None) -> None:
        resultado["confirmado"] = True
        cerrar_todo()

    def _cancelar(_event: tk.Event | None = None) -> None:
        resultado["confirmado"] = False
        cerrar_todo()

    accion_cierre = _cancelar if texto_cancelar is not None else _aceptar

    # Fila superior: ícono circular + título/mensaje + botón ×
    fila_superior = tk.Frame(cuerpo, bg=PALETA["superficie"])
    fila_superior.pack(fill="x", pady=(0, 18))

    badge, img_badge = _crear_insignia_circular(
        fila_superior,
        simbolo=icono,
        color_acento=acento,
        fondo_suave=fondo_suave,
        diametro=42,
        tamano_fuente=14,
    )
    badge._ref_img = img_badge  # type: ignore[attr-defined]
    badge.pack(side="left", anchor="n", padx=(0, 14))

    bloque_texto = tk.Frame(fila_superior, bg=PALETA["superficie"])
    bloque_texto.pack(side="left", fill="both", expand=True)

    cab_titulo = tk.Frame(bloque_texto, bg=PALETA["superficie"])
    cab_titulo.pack(fill="x", pady=(0, 4))

    tk.Label(
        cab_titulo,
        text=titulo,
        font=(FAMILIA_DISPLAY, 13, "bold"),
        fg=PALETA["texto"],
        bg=PALETA["superficie"],
        anchor="w",
        justify="left",
    ).pack(side="left", fill="x", expand=True)

    _agregar_boton_cerrar(cab_titulo, accion_cierre).pack(side="right", anchor="n")

    tk.Label(
        bloque_texto,
        text=mensaje,
        font=(FAMILIA_FUENTE, 10),
        fg=PALETA["texto_secundario"],
        bg=PALETA["superficie"],
        anchor="w",
        justify="left",
        wraplength=320,
    ).pack(fill="x")

    # Separador sutil antes de botones
    tk.Frame(cuerpo, bg=PALETA["borde_suave"], height=1).pack(fill="x", pady=(0, 14))

    # Pie de botones redondeados
    pie = tk.Frame(cuerpo, bg=PALETA["superficie"])
    pie.pack(fill="x")

    PillButton(
        pie,
        texto=texto_aceptar,
        variante=variante_btn,
        altura=34,
        radio=9,
        pad_x=18,
        bg_padre=PALETA["superficie"],
        command=_aceptar,
    ).pack(side="right")

    if texto_cancelar is not None:
        PillButton(
            pie,
            texto=texto_cancelar,
            variante="secondary",
            altura=34,
            radio=9,
            pad_x=16,
            bg_padre=PALETA["superficie"],
            command=_cancelar,
        ).pack(side="right", padx=(0, 10))

    modal.bind("<Return>", _aceptar)
    modal.bind("<Escape>", accion_cierre)
    modal.protocol("WM_DELETE_WINDOW", accion_cierre)

    cuerpo._ajustar_modal()  # type: ignore[attr-defined]
    if overlay is not None and overlay.winfo_exists():
        overlay.lift()
    modal.deiconify()
    modal.lift()
    modal.grab_set()
    modal.focus_force()

    if padre is not None:
        padre.wait_window(modal)
    else:
        modal.wait_window()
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
        highlightbackground=PALETA["borde"],
        highlightthickness=1,
        bd=0,
    )

    tk.Frame(toast, bg=acento, width=4).pack(side="left", fill="y")

    contenido = tk.Frame(toast, bg=PALETA["superficie"], padx=14, pady=11)
    contenido.pack(side="left", fill="both", expand=True)

    badge, img_badge = _crear_insignia_circular(
        contenido,
        simbolo=icono,
        color_acento=acento,
        fondo_suave=fondo_suave,
        diametro=30,
        tamano_fuente=11,
    )
    badge._ref_img = img_badge  # type: ignore[attr-defined]
    badge.pack(side="left", anchor="n", padx=(0, 10))

    textos = tk.Frame(contenido, bg=PALETA["superficie"])
    textos.pack(side="left", fill="both", expand=True)

    if titulo:
        tk.Label(
            textos,
            text=titulo,
            font=(FAMILIA_DISPLAY, 10, "bold"),
            fg=PALETA["texto"],
            bg=PALETA["superficie"],
            anchor="w",
        ).pack(fill="x")

    tk.Label(
        textos,
        text=mensaje,
        font=(FAMILIA_FUENTE, 9),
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
        text="×",
        font=(FAMILIA_DISPLAY, 12, "bold"),
        fg=PALETA["texto_terciario"],
        bg=PALETA["superficie"],
        cursor="hand2",
        padx=6,
    )
    btn_cerrar.pack(side="right", anchor="n")
    btn_cerrar.bind("<Button-1>", lambda _e: _cerrar())
    btn_cerrar.bind("<Enter>", lambda _e: btn_cerrar.configure(fg=PALETA["texto"]))
    btn_cerrar.bind("<Leave>", lambda _e: btn_cerrar.configure(fg=PALETA["texto_terciario"]))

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
    """Solicita confirmación explícita mediante un diálogo modal propio de la app."""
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
    """Muestra un diálogo modal propio sin bordes nativos para capturar un motivo obligatorio."""
    padre = _obtener_toplevel(parent)
    resultado: dict[str, str | None] = {"valor": None}

    overlay, modal, contenedor, cerrar_todo = _crear_overlay_y_modal(
        padre,
        color_acento=PALETA["peligro_acento"],
        ancho_contenido=420,
    )

    def _aceptar(_event: tk.Event | None = None) -> None:
        texto = entrada.obtener_valor().strip()
        if not texto:
            error_lbl.configure(text="Debe escribir un motivo antes de continuar.")
            contenedor._ajustar_modal()  # type: ignore[attr-defined]
            entrada._entry.focus_set()
            return
        resultado["valor"] = texto
        cerrar_todo()

    def _cancelar(_event: tk.Event | None = None) -> None:
        resultado["valor"] = None
        cerrar_todo()

    cab = tk.Frame(contenedor, bg=PALETA["superficie"])
    cab.pack(fill="x", pady=(0, 6))

    badge, img_badge = _crear_insignia_circular(
        cab,
        simbolo="!",
        color_acento=PALETA["peligro_acento"],
        fondo_suave=PALETA["peligro_suave"],
        diametro=38,
        tamano_fuente=13,
    )
    badge._ref_img = img_badge  # type: ignore[attr-defined]
    badge.pack(side="left", anchor="n", padx=(0, 12))

    tit_blk = tk.Frame(cab, bg=PALETA["superficie"])
    tit_blk.pack(side="left", fill="x", expand=True)

    tk.Label(
        tit_blk,
        text=titulo,
        bg=PALETA["superficie"],
        fg=PALETA["texto"],
        font=(FAMILIA_DISPLAY, 13, "bold"),
        anchor="w",
    ).pack(fill="x")

    tk.Label(
        tit_blk,
        text=etiqueta,
        bg=PALETA["superficie"],
        fg=PALETA["texto_secundario"],
        font=(FAMILIA_FUENTE, 9),
        anchor="w",
        wraplength=320,
        justify="left",
    ).pack(fill="x", pady=(2, 0))

    _agregar_boton_cerrar(cab, _cancelar).pack(side="right", anchor="n")

    entrada = ModernEntry(
        contenedor,
        placeholder="Escriba el motivo...",
        altura=36,
        radio=9,
        bg_padre=PALETA["superficie"],
        al_enter=_aceptar,
    )
    entrada.pack(fill="x", pady=(8, 6))

    error_lbl = tk.Label(
        contenedor,
        text="",
        bg=PALETA["superficie"],
        fg=PALETA["peligro"],
        font=(FAMILIA_FUENTE, 8, "bold"),
        anchor="w",
    )
    error_lbl.pack(fill="x", pady=(0, 10))

    tk.Frame(contenedor, bg=PALETA["borde_suave"], height=1).pack(fill="x", pady=(0, 14))

    botones = tk.Frame(contenedor, bg=PALETA["superficie"])
    botones.pack(fill="x")

    PillButton(
        botones,
        texto="Confirmar",
        variante="danger",
        altura=34,
        radio=9,
        pad_x=18,
        bg_padre=PALETA["superficie"],
        command=_aceptar,
    ).pack(side="right")

    PillButton(
        botones,
        texto="Cancelar",
        variante="secondary",
        altura=34,
        radio=9,
        pad_x=16,
        bg_padre=PALETA["superficie"],
        command=_cancelar,
    ).pack(side="right", padx=(0, 10))

    modal.bind("<Return>", _aceptar)
    modal.bind("<Escape>", _cancelar)
    modal.protocol("WM_DELETE_WINDOW", _cancelar)

    contenedor._ajustar_modal()  # type: ignore[attr-defined]
    if overlay is not None and overlay.winfo_exists():
        overlay.lift()
    modal.deiconify()
    modal.lift()
    modal.grab_set()
    entrada._entry.focus_set()

    if padre is not None:
        padre.wait_window(modal)
    else:
        modal.wait_window()
    return resultado["valor"]
