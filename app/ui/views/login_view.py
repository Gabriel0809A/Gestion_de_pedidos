"""Pantalla obligatoria de inicio de sesión con tarjeta redondeada y fondo difuminado."""

from __future__ import annotations

import math
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from app.ui.app_controller import AppController
from app.ui.theme import ESPACIADO, FAMILIA_FUENTE, FUENTES, PALETA

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk

    _TIENE_PIL = True
except ImportError:
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]
    _TIENE_PIL = False

try:
    import customtkinter as ctk

    _TIENE_CTK = True
except ImportError:
    ctk = None  # type: ignore[assignment]
    _TIENE_CTK = False


def _resolver_ruta_assets() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "app" / "ui" / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent / "assets"


_RUTA_ASSETS = _resolver_ruta_assets()
_IMG_ORIGINAL = _RUTA_ASSETS / "login_bg.jpg"
_IMG_DIFUMINADA = _RUTA_ASSETS / "login_bg_blur.png"

_USUARIOS_DEMO: tuple[tuple[str, str, str], ...] = (
    ("Admin", "admin_demo", "Admin123!"),
    ("Cajero", "cajero_demo", "Cajero123!"),
    ("Mozo", "mozo_demo", "Mozo123!"),
    ("Cocina", "cocina_demo", "Cocina123!"),
)


def _hex_a_rgba(color_hex: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Convierte un color hexadecimal #RRGGBB a tupla RGBA."""
    c = color_hex.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _render_rect_redondeado_aa(
    ancho: int,
    alto: int,
    radio: int,
    *,
    fill: str,
    outline: str | None = None,
    outline_width: float = 1.0,
    bg: str = PALETA["superficie"],
    escala: int = 4,
) -> Any:
    """Genera una imagen PhotoImage de rectángulo redondeado con antialiasing 4x."""
    w_s = max(1, ancho * escala)
    h_s = max(1, alto * escala)
    r_s = radio * escala
    img = Image.new("RGBA", (w_s, h_s), _hex_a_rgba(bg, 255))
    draw = ImageDraw.Draw(img)

    margen = max(1, int(round(outline_width * escala / 2)))
    draw.rounded_rectangle(
        [margen, margen, w_s - 1 - margen, h_s - 1 - margen],
        radius=r_s,
        fill=_hex_a_rgba(fill, 255),
        outline=_hex_a_rgba(outline, 255) if outline else None,
        width=max(1, int(round(outline_width * escala))) if outline else 0,
    )
    filtro = getattr(Image, "Resampling", Image).LANCZOS
    final = img.resize((ancho, alto), filtro).convert("RGB")
    return ImageTk.PhotoImage(final)


def _render_circulo_aa(
    diametro: int,
    *,
    fill: str,
    outline: str,
    outline_width: float = 2.5,
    bg: str = PALETA["superficie"],
    escala: int = 4,
) -> Any:
    """Genera un círculo perfecto con antialiasing 4x para el emblema del logo."""
    d_s = diametro * escala
    img = Image.new("RGBA", (d_s, d_s), _hex_a_rgba(bg, 255))
    draw = ImageDraw.Draw(img)
    pad = int(round(outline_width * escala))
    draw.ellipse(
        [pad, pad, d_s - 1 - pad, d_s - 1 - pad],
        fill=_hex_a_rgba(fill, 255),
        outline=_hex_a_rgba(outline, 255),
        width=max(1, int(round(outline_width * escala))),
    )
    filtro = getattr(Image, "Resampling", Image).LANCZOS
    final = img.resize((diametro, diametro), filtro).convert("RGB")
    return ImageTk.PhotoImage(final)


def _puntos_rectangulo_redondeado(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radio: float,
    pasos: int = 12,
) -> list[float]:
    """Respaldo vectorial si Pillow no está disponible."""
    r = max(0.0, min(radio, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    esquinas = (
        (x2 - r, y1 + r, -math.pi / 2, 0.0),
        (x2 - r, y2 - r, 0.0, math.pi / 2),
        (x1 + r, y2 - r, math.pi / 2, math.pi),
        (x1 + r, y1 + r, math.pi, 3 * math.pi / 2),
    )
    puntos: list[float] = []
    for cx, cy, inicio, fin in esquinas:
        for i in range(pasos + 1):
            ang = inicio + (fin - inicio) * (i / pasos)
            puntos.append(cx + r * math.cos(ang))
            puntos.append(cy + r * math.sin(ang))
    return puntos


class _CampoRedondeado(tk.Canvas):
    """Campo de entrada moderno con borde redondeado suavizado (antialiasing 4x)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        placeholder: str = "",
        es_clave: bool = False,
        altura: int = 42,
        radio: int = 10,
        al_enter: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            height=altura,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        self._placeholder = placeholder
        self._es_clave = es_clave
        self._mostrar_clave = False
        self._radio = radio
        self._enfocado = False
        self._placeholder_activo = False
        self._borde_id: int | None = None
        self._img_borde: Any = None
        self._var = tk.StringVar()

        self._entry = tk.Entry(
            self,
            textvariable=self._var,
            font=(FAMILIA_FUENTE, 10),
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            insertbackground=PALETA["primario"],
            relief="flat",
            bd=0,
        )
        self._entry_win = self.create_window(12, altura // 2, window=self._entry, anchor="w")

        self._btn_ojo: tk.Label | None = None
        self._ojo_win: int | None = None
        if es_clave:
            self._btn_ojo = tk.Label(
                self,
                text="👁",
                bg=PALETA["superficie"],
                fg=PALETA["texto_secundario"],
                font=(FAMILIA_FUENTE, 11),
                cursor="hand2",
                padx=4,
            )
            self._btn_ojo.bind("<Button-1>", self._alternar_visibilidad)
            self._btn_ojo.bind(
                "<Enter>",
                lambda _e: self._btn_ojo.configure(fg=PALETA["primario"])
                if self._btn_ojo
                else None,
            )
            self._btn_ojo.bind(
                "<Leave>",
                lambda _e: self._btn_ojo.configure(fg=PALETA["texto_secundario"])
                if self._btn_ojo
                else None,
            )
            self._ojo_win = self.create_window(0, altura // 2, window=self._btn_ojo, anchor="e")

        self._entry.bind("<FocusIn>", self._al_enfocar)
        self._entry.bind("<FocusOut>", self._al_desenfocar)
        if al_enter is not None:
            self._entry.bind("<Return>", lambda _e: al_enter())

        self.bind("<Configure>", self._redibujar)
        self.bind("<Button-1>", lambda _e: self._entry.focus_set())

        self._aplicar_placeholder()

    def _redibujar(self, event: tk.Event | None = None) -> None:
        w = event.width if event is not None else self.winfo_width()
        h = event.height if event is not None else self.winfo_height()
        if w < 10 or h < 10:
            return

        color_borde = PALETA["primario"] if self._enfocado else PALETA["borde"]
        grosor = 1.8 if self._enfocado else 1.2

        if _TIENE_PIL:
            self._img_borde = _render_rect_redondeado_aa(
                w,
                h,
                self._radio,
                fill=PALETA["superficie"],
                outline=color_borde,
                outline_width=grosor,
                bg=PALETA["superficie"],
            )
            if self._borde_id is None:
                self._borde_id = self.create_image(0, 0, image=self._img_borde, anchor="nw")
            else:
                self.itemconfigure(self._borde_id, image=self._img_borde)
        else:
            pts = _puntos_rectangulo_redondeado(1.5, 1.5, w - 1.5, h - 1.5, self._radio)
            if self._borde_id is None:
                self._borde_id = self.create_polygon(
                    pts,
                    fill=PALETA["superficie"],
                    outline=color_borde,
                    width=grosor,
                )
            else:
                self.coords(self._borde_id, *pts)
                self.itemconfigure(self._borde_id, outline=color_borde, width=grosor)

        self.tag_lower(self._borde_id)

        espacio_der = 40 if self._es_clave else 14
        ancho_entry = max(60, w - 14 - espacio_der)
        self.coords(self._entry_win, 14, h // 2)
        self.itemconfigure(self._entry_win, width=ancho_entry)

        if self._ojo_win is not None:
            self.coords(self._ojo_win, w - 10, h // 2)

    def _aplicar_placeholder(self) -> None:
        if self._placeholder and not self._var.get():
            self._placeholder_activo = True
            self._entry.configure(show="", fg="#A8A29E")
            self._var.set(self._placeholder)

    def _limpiar_placeholder(self) -> None:
        if self._placeholder_activo:
            self._placeholder_activo = False
            self._var.set("")
            self._entry.configure(
                fg=PALETA["texto"],
                show="" if (not self._es_clave or self._mostrar_clave) else "•",
            )

    def _al_enfocar(self, _event: tk.Event) -> None:
        self._enfocado = True
        self._limpiar_placeholder()
        self._redibujar()

    def _al_desenfocar(self, _event: tk.Event) -> None:
        self._enfocado = False
        if not self._var.get():
            self._aplicar_placeholder()
        self._redibujar()

    def _alternar_visibilidad(self, _event: tk.Event) -> None:
        self._mostrar_clave = not self._mostrar_clave
        if not self._placeholder_activo:
            self._entry.configure(show="" if self._mostrar_clave else "•")
        if self._btn_ojo is not None:
            self._btn_ojo.configure(
                fg=PALETA["primario"] if self._mostrar_clave else PALETA["texto_secundario"]
            )

    def obtener_valor(self) -> str:
        if self._placeholder_activo:
            return ""
        return self._var.get()

    def establecer_valor(self, valor: str) -> None:
        self._placeholder_activo = False
        self._var.set(valor)
        if valor:
            self._entry.configure(
                fg=PALETA["texto"],
                show="" if (not self._es_clave or self._mostrar_clave) else "•",
            )
        else:
            if not self._enfocado:
                self._aplicar_placeholder()
            else:
                self._entry.configure(
                    fg=PALETA["texto"],
                    show="" if (not self._es_clave or self._mostrar_clave) else "•",
                )

    def enfocar(self) -> None:
        self._entry.focus_set()


class _BotonRedondeado(tk.Canvas):
    """Botón principal con esquinas redondeadas suavizadas (antialiasing 4x)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        texto: str,
        command: Callable[[], None],
        bg_normal: str = PALETA["primario"],
        bg_hover: str = PALETA["primario_hover"],
        fg: str = "#FFFFFF",
        altura: int = 44,
        radio: int = 10,
    ) -> None:
        super().__init__(
            parent,
            height=altura,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._texto = texto
        self._command = command
        self._bg_normal = bg_normal
        self._bg_hover = bg_hover
        self._fg = fg
        self._radio = radio
        self._color_actual = bg_normal
        self._rect_id: int | None = None
        self._texto_id: int | None = None
        self._img_btn: Any = None

        self.bind("<Configure>", self._redibujar)
        self.bind("<Enter>", self._al_entrar)
        self.bind("<Leave>", self._al_salir)
        self.bind("<Button-1>", self._al_presionar)
        self.bind("<ButtonRelease-1>", self._al_soltar)

    def _redibujar(self, event: tk.Event | None = None) -> None:
        w = event.width if event is not None else self.winfo_width()
        h = event.height if event is not None else self.winfo_height()
        if w < 10 or h < 10:
            return

        if _TIENE_PIL:
            self._img_btn = _render_rect_redondeado_aa(
                w,
                h,
                self._radio,
                fill=self._color_actual,
                outline=None,
                bg=PALETA["superficie"],
            )
            if self._rect_id is None:
                self._rect_id = self.create_image(0, 0, image=self._img_btn, anchor="nw")
                self._texto_id = self.create_text(
                    w // 2,
                    h // 2,
                    text=self._texto,
                    fill=self._fg,
                    font=(FAMILIA_FUENTE, 10, "bold"),
                )
            else:
                self.itemconfigure(self._rect_id, image=self._img_btn)
                if self._texto_id is not None:
                    self.coords(self._texto_id, w // 2, h // 2)
        else:
            pts = _puntos_rectangulo_redondeado(1, 1, w - 1, h - 1, self._radio)
            if self._rect_id is None:
                self._rect_id = self.create_polygon(
                    pts,
                    fill=self._color_actual,
                    outline="",
                )
                self._texto_id = self.create_text(
                    w // 2,
                    h // 2,
                    text=self._texto,
                    fill=self._fg,
                    font=(FAMILIA_FUENTE, 10, "bold"),
                )
            else:
                self.coords(self._rect_id, *pts)
                self.itemconfigure(self._rect_id, fill=self._color_actual)
                if self._texto_id is not None:
                    self.coords(self._texto_id, w // 2, h // 2)

    def _al_entrar(self, _event: tk.Event) -> None:
        self._color_actual = self._bg_hover
        self._redibujar()

    def _al_salir(self, _event: tk.Event) -> None:
        self._color_actual = self._bg_normal
        self._redibujar()

    def _al_presionar(self, _event: tk.Event) -> None:
        self._color_actual = "#7C2D12"
        self._redibujar()

    def _al_soltar(self, event: tk.Event) -> None:
        dentro = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self._color_actual = self._bg_hover if dentro else self._bg_normal
        self._redibujar()
        if dentro:
            self._command()


class LoginView(ttk.Frame):
    """Formulario de acceso inicial con tarjeta redondeada suavizada sobre foto difuminada."""

    _CARD_INNER_W = 336
    _CARD_PAD_X = 32
    _CARD_PAD_Y = 28
    _CARD_RADIO = 18

    def __init__(self, controller: AppController, parent: tk.Misc) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._error_var = tk.StringVar()
        self._demo_visible = False

        # Estado de imagen de fondo y tarjeta compuesta
        self._pil_base: Any = None
        self._pil_bg_escalado: Any = None
        self._bg_photo: Any = None
        self._logo_photo: Any = None
        self._bg_item_id: int | None = None
        self._card_bg_id: int | None = None
        self._card_window_id: int | None = None
        self._ultimo_tamano: tuple[int, int] = (0, 0)
        self._ultima_escena: tuple[int, int, int] = (0, 0, 0)

        self._cargar_imagen_base()
        self._construir_ui()

    # ------------------------------------------------------------------
    # Carga y renderizado suavizado (antialiasing 4x + sombra real)
    # ------------------------------------------------------------------

    def _cargar_imagen_base(self) -> None:
        if _TIENE_PIL and _IMG_ORIGINAL.exists():
            try:
                original = Image.open(_IMG_ORIGINAL).convert("RGB")
                difuminada = original.filter(ImageFilter.GaussianBlur(radius=6))
                velo = Image.new("RGBA", difuminada.size, (28, 25, 23, 90))
                self._pil_base = Image.alpha_composite(
                    difuminada.convert("RGBA"), velo
                ).convert("RGBA")
                return
            except Exception:
                self._pil_base = None

        if _IMG_DIFUMINADA.exists():
            try:
                self._bg_photo = tk.PhotoImage(file=str(_IMG_DIFUMINADA))
            except tk.TclError:
                self._bg_photo = None

    def _crear_parche_tarjeta_aa(self, card_w: int, card_h: int) -> Any:
        """Dibuja la tarjeta blanca redondeada (4x AA) con sombra difusa suave."""
        margen_sombra = 30
        desplazamiento_y = 8
        pw = card_w + margen_sombra * 2
        ph = card_h + margen_sombra * 2

        # Capa de sombra difusa real
        sombra = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        draw_sombra = ImageDraw.Draw(sombra)
        draw_sombra.rounded_rectangle(
            [
                margen_sombra,
                margen_sombra + desplazamiento_y,
                margen_sombra + card_w - 1,
                margen_sombra + card_h - 1 + desplazamiento_y,
            ],
            radius=self._CARD_RADIO,
            fill=(0, 0, 0, 95),
        )
        sombra = sombra.filter(ImageFilter.GaussianBlur(radius=14))

        # Tarjeta blanca 4x supersampled para bordes perfectamente lisos
        escala = 4
        tarjeta_hd = Image.new("RGBA", (card_w * escala, card_h * escala), (0, 0, 0, 0))
        draw_card = ImageDraw.Draw(tarjeta_hd)
        draw_card.rounded_rectangle(
            [0, 0, card_w * escala - 1, card_h * escala - 1],
            radius=self._CARD_RADIO * escala,
            fill=_hex_a_rgba(PALETA["superficie"], 255),
        )
        filtro = getattr(Image, "Resampling", Image).LANCZOS
        tarjeta = tarjeta_hd.resize((card_w, card_h), filtro)

        sombra.alpha_composite(tarjeta, (margen_sombra, margen_sombra))
        return sombra, margen_sombra

    def _renderizar_escena(
        self,
        ancho: int | None = None,
        alto: int | None = None,
    ) -> None:
        w = ancho if ancho is not None else self._canvas.winfo_width()
        h = alto if alto is not None else self._canvas.winfo_height()
        if w < 20 or h < 20:
            return

        cx = w // 2
        cy = h // 2
        ch_body = max(260, self._card_body.winfo_reqheight())

        if self._pil_base is not None and _TIENE_PIL:
            if (w, h) != self._ultimo_tamano:
                self._ultimo_tamano = (w, h)
                filtro_escala = getattr(Image, "Resampling", Image).BILINEAR
                self._pil_bg_escalado = ImageOps.fit(
                    self._pil_base,
                    (w, h),
                    method=filtro_escala,
                    centering=(0.5, 0.5),
                )

            clave_escena = (w, h, ch_body)
            if clave_escena != self._ultima_escena and self._pil_bg_escalado is not None:
                self._ultima_escena = clave_escena
                card_w = self._CARD_INNER_W + self._CARD_PAD_X * 2
                card_h = ch_body + self._CARD_PAD_Y * 2
                parche, margen = self._crear_parche_tarjeta_aa(card_w, card_h)

                escena = self._pil_bg_escalado.copy()
                px = cx - card_w // 2 - margen
                py = cy - card_h // 2 - margen

                # Recortar parche si la ventana es más pequeña que el parche con sombra
                src_x = max(0, -px)
                src_y = max(0, -py)
                dst_x = max(0, px)
                dst_y = max(0, py)
                rec_w = min(parche.width - src_x, w - dst_x)
                rec_h = min(parche.height - src_y, h - dst_y)
                if rec_w > 0 and rec_h > 0:
                    parche_visible = parche.crop(
                        (src_x, src_y, src_x + rec_w, src_y + rec_h)
                    )
                    escena.alpha_composite(parche_visible, (dst_x, dst_y))

                self._bg_photo = ImageTk.PhotoImage(escena.convert("RGB"))
                if self._bg_item_id is None:
                    self._bg_item_id = self._canvas.create_image(
                        0, 0, image=self._bg_photo, anchor="nw"
                    )
                else:
                    self._canvas.itemconfigure(self._bg_item_id, image=self._bg_photo)
                    self._canvas.coords(self._bg_item_id, 0, 0)
                self._canvas.tag_lower(self._bg_item_id)

            if self._card_window_id is not None:
                self._canvas.coords(self._card_window_id, cx, cy)
                self._canvas.tag_raise(self._card_window_id)
            return

        # Respaldo si Pillow no estuviera disponible
        if self._bg_photo is not None:
            if self._bg_item_id is None:
                self._bg_item_id = self._canvas.create_image(
                    cx, cy, image=self._bg_photo, anchor="center"
                )
            else:
                self._canvas.coords(self._bg_item_id, cx, cy)
            self._canvas.tag_lower(self._bg_item_id)

        x1 = cx - (self._CARD_INNER_W / 2.0) - self._CARD_PAD_X
        y1 = cy - (ch_body / 2.0) - self._CARD_PAD_Y
        x2 = cx + (self._CARD_INNER_W / 2.0) + self._CARD_PAD_X
        y2 = cy + (ch_body / 2.0) + self._CARD_PAD_Y
        pts = _puntos_rectangulo_redondeado(x1, y1, x2, y2, self._CARD_RADIO)
        if self._card_bg_id is None:
            self._card_bg_id = self._canvas.create_polygon(
                pts, fill=PALETA["superficie"], outline=""
            )
        else:
            self._canvas.coords(self._card_bg_id, *pts)

        if self._card_window_id is not None:
            self._canvas.coords(self._card_window_id, cx, cy)
            self._canvas.tag_raise(self._card_bg_id)
            self._canvas.tag_raise(self._card_window_id)

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            self,
            bg=PALETA["header_bg"],
            highlightthickness=0,
            bd=0,
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")

        self._card_body = tk.Frame(
            self._canvas,
            bg=PALETA["superficie"],
            bd=0,
            highlightthickness=0,
            width=self._CARD_INNER_W,
        )

        # Cabecera horizontal: logo circular suavizado a la izquierda + título
        cabecera = tk.Frame(self._card_body, bg=PALETA["superficie"])
        cabecera.pack(fill="x", pady=(0, 22))

        logo = tk.Canvas(
            cabecera,
            width=48,
            height=48,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        logo.pack(side="left", padx=(0, 12))
        if _TIENE_PIL:
            self._logo_photo = _render_circulo_aa(
                48,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
                outline_width=2.5,
                bg=PALETA["superficie"],
            )
            logo.create_image(0, 0, image=self._logo_photo, anchor="nw")
        else:
            logo.create_oval(
                3,
                3,
                45,
                45,
                fill=PALETA["primario_suave"],
                outline=PALETA["primario"],
                width=2.5,
            )
        logo.create_text(
            24,
            24,
            text="GP",
            fill=PALETA["primario"],
            font=(FAMILIA_FUENTE, 13, "bold"),
        )

        titulos = tk.Frame(cabecera, bg=PALETA["superficie"])
        titulos.pack(side="left", fill="x", expand=True)

        tk.Label(
            titulos,
            text="Gestión de Pedidos",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 16, "bold"),
            anchor="w",
        ).pack(anchor="w")

        tk.Label(
            titulos,
            text="Panel de administración",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
            anchor="w",
        ).pack(anchor="w", pady=(1, 0))

        # Separador suave
        tk.Frame(self._card_body, bg=PALETA["superficie_alt"], height=1).pack(
            fill="x", pady=(0, 18)
        )

        # Campo Usuario
        tk.Label(
            self._card_body,
            text="Usuario",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self._campo_user = _CampoRedondeado(
            self._card_body,
            placeholder="ej. admin_demo",
            es_clave=False,
            al_enter=lambda: self._campo_pass.enfocar(),
        )
        self._campo_user.pack(fill="x", pady=(0, 14))

        # Campo Contraseña
        tk.Label(
            self._card_body,
            text="Contraseña",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self._campo_pass = _CampoRedondeado(
            self._card_body,
            placeholder="••••••••",
            es_clave=True,
            al_enter=self._intentar_login,
        )
        self._campo_pass.pack(fill="x", pady=(0, 16))

        # Banner de error inline (oculto por defecto)
        self._marco_error = tk.Frame(
            self._card_body,
            bg=PALETA["peligro_suave"],
            highlightbackground="#FCA5A5",
            highlightthickness=1,
            padx=10,
            pady=7,
        )
        self._lbl_error = tk.Label(
            self._marco_error,
            textvariable=self._error_var,
            bg=PALETA["peligro_suave"],
            fg=PALETA["peligro"],
            font=FUENTES["secundario"],
            wraplength=310,
            justify="left",
            anchor="w",
        )
        self._lbl_error.pack(fill="x")

        # Botón principal redondeado
        self._btn_ingresar = _BotonRedondeado(
            self._card_body,
            texto="→   Iniciar sesión",
            command=self._intentar_login,
        )
        self._btn_ingresar.pack(fill="x", pady=(2, 14))

        # Sección colapsable de acceso rápido para pruebas
        self._btn_toggle_demo = tk.Button(
            self._card_body,
            text="▸ Usuarios de prueba (demo)",
            command=self._alternar_panel_demo,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            activebackground=PALETA["superficie"],
            activeforeground=PALETA["primario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            anchor="center",
        )
        self._btn_toggle_demo.pack(fill="x")

        if _TIENE_CTK and ctk is not None:
            self._panel_demo: Any = ctk.CTkFrame(
                self._card_body,
                fg_color=PALETA["fondo"],
                bg_color=PALETA["superficie"],
                border_width=1,
                border_color=PALETA["borde"],
                corner_radius=12,
            )
            interno_demo = tk.Frame(self._panel_demo, bg=PALETA["fondo"])
            interno_demo.pack(fill="x", padx=12, pady=10)
        else:
            self._panel_demo = tk.Frame(
                self._card_body,
                bg=PALETA["fondo"],
                highlightbackground=PALETA["borde"],
                highlightthickness=1,
                padx=12,
                pady=10,
            )
            interno_demo = self._panel_demo

        tk.Label(
            interno_demo,
            text="Haz clic en un rol para autocompletar:",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
        ).pack(anchor="center", pady=(0, 8))

        fila_botones = tk.Frame(interno_demo, bg=PALETA["fondo"])
        fila_botones.pack(anchor="center")
        for idx, (rol, user, pwd) in enumerate(_USUARIOS_DEMO):
            pad_izq = 0 if idx == 0 else 6
            if _TIENE_CTK and ctk is not None:
                btn_ctk = ctk.CTkButton(
                    fila_botones,
                    text=rol,
                    command=lambda u=user, p=pwd: self._autocompletar_demo(u, p),
                    fg_color=PALETA["superficie"],
                    hover_color=PALETA["primario_suave"],
                    border_width=1,
                    border_color=PALETA["borde"],
                    text_color=PALETA["texto"],
                    bg_color=PALETA["fondo"],
                    corner_radius=8,
                    width=70,
                    height=28,
                    font=(FAMILIA_FUENTE, 11, "bold"),
                    cursor="hand2",
                )
                btn_ctk.bind(
                    "<Enter>",
                    lambda _e, b=btn_ctk: b.configure(
                        text_color=PALETA["primario"],
                        border_color="#FDBA74",
                    ),
                )
                btn_ctk.bind(
                    "<Leave>",
                    lambda _e, b=btn_ctk: b.configure(
                        text_color=PALETA["texto"],
                        border_color=PALETA["borde"],
                    ),
                )
                btn_ctk.grid(row=0, column=idx, padx=(pad_izq, 0))
            else:
                btn_fallback = _BotonRedondeado(
                    fila_botones,
                    texto=rol,
                    command=lambda u=user, p=pwd: self._autocompletar_demo(u, p),
                    bg_normal=PALETA["superficie"],
                    bg_hover=PALETA["primario_suave"],
                    fg=PALETA["texto"],
                    altura=28,
                    radio=8,
                )
                btn_fallback.configure(width=70, bg=PALETA["fondo"])
                btn_fallback.grid(row=0, column=idx, padx=(pad_izq, 0))

        self._card_window_id = self._canvas.create_window(
            0, 0, window=self._card_body, anchor="center", width=self._CARD_INNER_W
        )

        self._canvas.bind("<Configure>", self._al_redimensionar_canvas)
        self._card_body.bind("<Configure>", lambda _e: self._renderizar_escena())
        self.after(20, self._campo_user.enfocar)

    # ------------------------------------------------------------------
    # Eventos y auxiliares
    # ------------------------------------------------------------------

    def _al_redimensionar_canvas(self, event: tk.Event) -> None:
        self._renderizar_escena(event.width, event.height)

    def _alternar_panel_demo(self) -> None:
        self._demo_visible = not self._demo_visible
        if self._demo_visible:
            self._btn_toggle_demo.configure(text="▾ Ocultar usuarios de prueba")
            self._panel_demo.pack(fill="x", pady=(6, 0))
        else:
            self._btn_toggle_demo.configure(text="▸ Usuarios de prueba (demo)")
            self._panel_demo.pack_forget()
        self.after_idle(self._renderizar_escena)

    def _autocompletar_demo(self, usuario: str, clave: str) -> None:
        self._campo_user.establecer_valor(usuario)
        self._campo_pass.establecer_valor(clave)
        self._mostrar_error("")
        self._campo_pass.enfocar()

    def _mostrar_error(self, mensaje: str) -> None:
        self._error_var.set(mensaje)
        if mensaje:
            if not self._marco_error.winfo_ismapped():
                self._marco_error.pack(
                    fill="x",
                    before=self._btn_ingresar,
                    pady=(0, ESPACIADO["md"]),
                )
        else:
            if self._marco_error.winfo_ismapped():
                self._marco_error.pack_forget()
        self.after_idle(self._renderizar_escena)

    # ------------------------------------------------------------------
    # Flujo de autenticación
    # ------------------------------------------------------------------

    def _intentar_login(self) -> None:
        usuario = self._campo_user.obtener_valor().strip()
        clave = self._campo_pass.obtener_valor()

        if not usuario or not clave:
            self._mostrar_error("Ingrese su usuario y contraseña para continuar.")
            if not usuario:
                self._campo_user.enfocar()
            else:
                self._campo_pass.enfocar()
            return

        self._mostrar_error("")
        sesion = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auth.login(usuario, clave),
            parent=self,
        )
        if sesion is not None:
            self._campo_pass.establecer_valor("")
            self._controller.al_autenticar(sesion)
        else:
            self._campo_pass.establecer_valor("")
            self._campo_pass.enfocar()
