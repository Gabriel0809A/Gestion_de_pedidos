"""Widgets reutilizables modernos: tarjetas redondeadas, badges pill, botones y filtros."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk
from typing import Any, Callable

from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
    render_rect_redondeado,
)
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    FUENTES,
    PALETA,
    obtener_colores_estado,
    obtener_etiqueta_estado,
)


_CACHE_MEDIDOR_FUENTE: dict[tuple[Any, ...], tkfont.Font] = {}


def _medir_texto(texto: str, fuente_spec: tuple[Any, ...]) -> int:
    """Mide el ancho en píxeles de un texto reutilizando la instancia tkfont.Font."""
    fuente = _CACHE_MEDIDOR_FUENTE.get(fuente_spec)
    if fuente is None:
        fuente = tkfont.Font(font=fuente_spec)
        _CACHE_MEDIDOR_FUENTE[fuente_spec] = fuente
    return int(fuente.measure(texto))


class StatusBadge(tk.Canvas):
    """Insignia visual tipo pill redondeado con contraste semántico para estados y roles."""

    def __init__(
        self,
        parent: tk.Misc,
        estado: str,
        *,
        texto: str | None = None,
        bg_padre: str | None = None,
    ) -> None:
        color_padre = bg_padre or self._detectar_bg_padre(parent)
        super().__init__(
            parent,
            height=24,
            width=80,
            bg=color_padre,
            highlightthickness=0,
            bd=0,
        )
        self._bg_padre = color_padre
        self._img_pill: Any = None
        self._bg_id: int | None = None
        self._txt_id: int | None = None
        self._estado = estado
        self._texto = texto
        self.actualizar_estado(estado, texto=texto)

    @staticmethod
    def _detectar_bg_padre(parent: tk.Misc) -> str:
        try:
            bg = str(parent.cget("bg"))
            if bg.startswith("#"):
                return bg
        except tk.TclError:
            pass
        return PALETA["superficie"]

    def actualizar_estado(self, estado: str, *, texto: str | None = None) -> None:
        self._estado = estado
        fg, bg = obtener_colores_estado(estado)
        etiqueta = texto if texto is not None else obtener_etiqueta_estado(estado)
        self._texto = etiqueta

        ancho_txt = _medir_texto(etiqueta, FUENTES["badge"])
        w = max(56, ancho_txt + 20)
        h = 24
        self.configure(width=w, height=h)
        self.delete("all")

        if TIENE_PIL:
            self._img_pill = render_rect_redondeado(
                w,
                h,
                radio=h // 2,
                fill=bg,
                bg=self._bg_padre,
                escala=3,
            )
            self._bg_id = self.create_image(0, 0, image=self._img_pill, anchor="nw")
        else:
            self._bg_id = self.create_rectangle(0, 0, w, h, fill=bg, outline="")

        self._txt_id = self.create_text(
            w // 2,
            h // 2,
            text=etiqueta,
            fill=fg,
            font=FUENTES["badge"],
        )


class RoundedCard(tk.Canvas):
    """Tarjeta moderna con esquinas redondeadas 4x AA, sombra sutil y acento superior opcional."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        padding: int = 16,
        radio: int = 14,
        bg_padre: str = PALETA["fondo"],
        bg_card: str = PALETA["superficie"],
        borde: str = PALETA["borde"],
        acento_superior: str | None = None,
        alto_acento: int = 4,
        sombra: bool = True,
        expandir_body: bool = False,
    ) -> None:
        kwargs_canvas: dict[str, Any] = {
            "bg": bg_padre,
            "highlightthickness": 0,
            "bd": 0,
        }
        if expandir_body:
            kwargs_canvas["height"] = 1
        super().__init__(parent, **kwargs_canvas)
        self._padding = padding
        self._radio = radio
        self._bg_padre = bg_padre
        self._bg_card = bg_card
        self._borde = borde
        self._grosor_borde = 1.0
        self._acento_superior = acento_superior
        self._alto_acento = alto_acento if acento_superior else 0
        self._sombra = sombra
        self._expandir_body = expandir_body
        self._margen = 6 if sombra else 0

        self._img_bg: Any = None
        self._bg_id: int | None = None
        self._ultimo_tamano: tuple[int, int] = (0, 0)
        self._ultima_altura_req: int = 0
        self._job_redibujo: str | None = None

        self.body = tk.Frame(self, bg=bg_card, bd=0, highlightthickness=0)
        self._win_id = self.create_window(
            self._margen + self._padding,
            self._margen + self._alto_acento + self._padding,
            window=self.body,
            anchor="nw",
        )

        if not expandir_body:
            self.body.bind("<Configure>", self._al_cambiar_contenido)
        self.bind("<Configure>", self._al_redimensionar)

    def _al_cambiar_contenido(self, _event: tk.Event | None = None) -> None:
        req_h = self.body.winfo_reqheight()
        alto_total = (
            req_h
            + self._padding * 2
            + self._alto_acento
            + self._margen * 2
        )
        if alto_total != self._ultima_altura_req and alto_total > 10:
            self._ultima_altura_req = alto_total
            self.configure(height=alto_total)

    def _al_redimensionar(self, event: tk.Event) -> None:
        w = event.width
        h = event.height
        if w < 20 or h < 20:
            return

        ancho_body = max(20, w - (self._margen + self._padding) * 2)
        if self._expandir_body:
            alto_body = max(
                20, h - (self._margen + self._padding) * 2 - self._alto_acento
            )
            self.itemconfigure(self._win_id, width=ancho_body, height=alto_body)
        else:
            self.itemconfigure(self._win_id, width=ancho_body)

        if (w, h) == self._ultimo_tamano:
            return

        if self._job_redibujo is not None:
            try:
                self.after_cancel(self._job_redibujo)
            except tk.TclError:
                pass
        self._job_redibujo = self.after_idle(self._dibujar_fondo)

    def establecer_borde(self, borde: str, grosor: float = 1.0) -> None:
        """Actualiza el color y grosor del borde redondeado (ej. estado de foco activo)."""
        if borde == self._borde and grosor == self._grosor_borde:
            return
        self._borde = borde
        self._grosor_borde = grosor
        self._ultimo_tamano = (0, 0)
        self._dibujar_fondo()

    def _dibujar_fondo(self) -> None:
        self._job_redibujo = None
        if not self.winfo_exists():
            return
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 20 or h < 20 or (w, h) == self._ultimo_tamano:
            return
        self._ultimo_tamano = (w, h)

        if TIENE_PIL:
            self._img_bg = render_rect_redondeado(
                w,
                h,
                radio=self._radio,
                fill=self._bg_card,
                outline=self._borde,
                outline_width=self._grosor_borde,
                bg=self._bg_padre,
                acento_superior=self._acento_superior,
                alto_acento=self._alto_acento,
                sombra=self._sombra,
                escala=2,
            )
            if self._bg_id is None:
                self._bg_id = self.create_image(0, 0, image=self._img_bg, anchor="nw")
            else:
                self.itemconfigure(self._bg_id, image=self._img_bg)
            self.tag_lower(self._bg_id)
        else:
            if self._bg_id is None:
                self._bg_id = self.create_rectangle(
                    1, 1, w - 1, h - 1, fill=self._bg_card, outline=self._borde
                )
            else:
                self.coords(self._bg_id, 1, 1, w - 1, h - 1)
            self.tag_lower(self._bg_id)

    def destroy(self) -> None:
        if self._job_redibujo is not None:
            try:
                self.after_cancel(self._job_redibujo)
            except tk.TclError:
                pass
            self._job_redibujo = None
        super().destroy()


class CardFrame(tk.Frame):
    """Panel visual con fondo blanco, borde sutil, franja de acento opcional y espaciado uniforme."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        titulo: str | None = None,
        padding: int = ESPACIADO["md"],
        acento_superior: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            bd=0,
        )
        if acento_superior:
            tk.Frame(self, bg=acento_superior, height=4).pack(fill="x")

        contenedor = ttk.Frame(self, style="Card.TFrame", padding=padding)
        contenedor.pack(fill="both", expand=True)

        if titulo:
            ttk.Label(
                contenedor,
                text=titulo,
                style="CardSubtitulo.TLabel",
            ).pack(anchor="w", pady=(0, ESPACIADO["sm"]))

        self.body = ttk.Frame(contenedor, style="Card.TFrame")
        self.body.pack(fill="both", expand=True)


class SectionHeader(ttk.Frame):
    """Encabezado uniforme de vista con título, subtítulo y zona de acciones."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        titulo: str,
        subtitulo: str = "",
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self.columnconfigure(0, weight=1)

        izquierda = tk.Frame(self, bg=PALETA["fondo"])
        izquierda.grid(row=0, column=0, sticky="w")

        tk.Label(
            izquierda,
            text=titulo,
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 17, "bold"),
            anchor="w",
        ).pack(anchor="w")
        if subtitulo:
            tk.Label(
                izquierda,
                text=subtitulo,
                bg=PALETA["fondo"],
                fg=PALETA["texto_secundario"],
                font=(FAMILIA_FUENTE, 9),
                anchor="w",
            ).pack(anchor="w", pady=(2, 0))

        self.acciones = tk.Frame(self, bg=PALETA["fondo"])
        self.acciones.grid(row=0, column=1, sticky="e")


class KPIStatCard(RoundedCard):
    """Tarjeta KPI elegante y minimalista con icono outline, número grande y sombra sutil."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        etiqueta: str,
        valor: str = "0",
        acento: str | None = None,
        fondo: str | None = None,
        borde: str | None = None,
        subtitulo: str | None = None,
        icono: str | None = None,
    ) -> None:
        color_acento = acento or PALETA["primario"]
        color_badge_bg = fondo or PALETA["primario_suave"]
        color_borde = PALETA["borde"]

        super().__init__(
            parent,
            padding=12,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=color_borde,
            acento_superior=None,
            sombra=True,
        )

        self._img_circulo: Any = None
        self._img_icono: Any = None

        fila_sup = tk.Frame(self.body, bg=PALETA["superficie"])
        fila_sup.pack(fill="x")

        izq = tk.Frame(fila_sup, bg=PALETA["superficie"])
        izq.pack(side="left", fill="x", expand=True)

        # Indicador de color + etiqueta
        cab = tk.Frame(izq, bg=PALETA["superficie"])
        cab.pack(anchor="w")

        punto = tk.Canvas(
            cab,
            width=8,
            height=8,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        punto.create_oval(1, 1, 7, 7, fill=color_acento, outline="")
        punto.pack(side="left", padx=(0, 7), pady=(2, 0))

        tk.Label(
            cab,
            text=etiqueta,
            font=(FAMILIA_FUENTE, 9, "bold"),
            fg=PALETA["texto_secundario"],
            bg=PALETA["superficie"],
            anchor="w",
        ).pack(side="left")

        self._valor_lbl = tk.Label(
            izq,
            text=valor,
            font=(FAMILIA_DISPLAY, 22, "bold"),
            fg=PALETA["texto"],
            bg=PALETA["superficie"],
            anchor="w",
        )
        self._valor_lbl.pack(anchor="w", pady=(3, 0))

        if subtitulo:
            tk.Label(
                izq,
                text=subtitulo,
                font=(FAMILIA_FUENTE, 8),
                fg=PALETA["texto_terciario"],
                bg=PALETA["superficie"],
                anchor="w",
            ).pack(anchor="w", pady=(2, 0))

        if icono:
            badge_canvas = tk.Canvas(
                fila_sup,
                width=40,
                height=40,
                bg=PALETA["superficie"],
                highlightthickness=0,
                bd=0,
            )
            badge_canvas.pack(side="right", anchor="n")
            if TIENE_PIL:
                self._img_circulo = render_circulo_badge(
                    40,
                    fill=color_badge_bg,
                    bg=PALETA["superficie"],
                )
                badge_canvas.create_image(0, 0, image=self._img_circulo, anchor="nw")
                self._img_icono = obtener_icono_outline(
                    icono, color=color_acento, tamano=19, grosor=1.75
                )
                if self._img_icono is not None:
                    badge_canvas.create_image(20, 20, image=self._img_icono, anchor="center")
            else:
                badge_canvas.create_oval(2, 2, 38, 38, fill=color_badge_bg, outline="")

    def actualizar_valor(self, valor: str) -> None:
        self._valor_lbl.configure(text=valor)


class PillButton(tk.Canvas):
    """Botón compacto y redondeado (4x AA) con icono outline opcional."""

    _ESTILOS: dict[str, tuple[str, str, str, str, str | None]] = {
        # variante: (bg, bg_hover, bg_pressed, fg, outline)
        "primary": (
            PALETA["primario"],
            PALETA["primario_hover"],
            PALETA["primario_pressed"],
            "#FFFFFF",
            None,
        ),
        "primary_soft": (
            PALETA["primario_suave"],
            "#FFE4CE",
            "#FED7B6",
            PALETA["primario"],
            None,
        ),
        "secondary": (
            PALETA["superficie"],
            PALETA["superficie_alt"],
            PALETA["neutro_suave"],
            PALETA["texto"],
            PALETA["borde"],
        ),
        "warning": (
            PALETA["advertencia_suave"],
            "#FDE68A",
            "#FCD34D",
            PALETA["advertencia"],
            None,
        ),
        "success": (
            PALETA["exito"],
            PALETA["exito_hover"],
            "#14532D",
            "#FFFFFF",
            None,
        ),
        "danger": (
            PALETA["peligro"],
            PALETA["peligro_hover"],
            "#7F1D1D",
            "#FFFFFF",
            None,
        ),
        "danger_soft": (
            PALETA["peligro_suave"],
            "#FECACA",
            "#FCA5A5",
            PALETA["peligro"],
            None,
        ),
        "ghost": (
            PALETA["superficie"],
            PALETA["superficie_alt"],
            PALETA["neutro_suave"],
            PALETA["texto_secundario"],
            None,
        ),
    }

    def __init__(
        self,
        parent: tk.Misc,
        *,
        texto: str,
        command: Callable[[], None],
        variante: str = "primary",
        icono: str | None = None,
        icono_derecha: bool = False,
        altura: int = 30,
        radio: int = 9,
        pad_x: int = 12,
        bg_padre: str = PALETA["superficie"],
    ) -> None:
        bg, bg_hover, bg_pressed, fg, outline = self._ESTILOS.get(
            variante, self._ESTILOS["primary"]
        )
        self._texto = texto
        self._command = command
        self._bg_normal = bg
        self._bg_hover = bg_hover
        self._bg_pressed = bg_pressed
        self._fg = fg
        self._outline = outline
        self._bg_padre = bg_padre
        self._altura = altura
        self._radio = radio
        self._pad_x = pad_x
        self._icono_nombre = icono
        self._icono_derecha = icono_derecha
        self._color_actual = bg
        self._img_bg: Any = None
        self._img_icono: Any = None

        ancho_txt = _medir_texto(texto, (FAMILIA_FUENTE, 9, "bold"))
        espacio_icono = 19 if icono else 0
        ancho = max(56, ancho_txt + pad_x * 2 + espacio_icono)

        super().__init__(
            parent,
            width=ancho,
            height=altura,
            bg=bg_padre,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )

        if icono:
            self._img_icono = obtener_icono_outline(
                icono, color=fg, tamano=13, grosor=1.8
            )

        self._redibujar()

        self.bind("<Configure>", lambda _e: self._redibujar())
        self.bind("<Enter>", self._al_entrar)
        self.bind("<Leave>", self._al_salir)
        self.bind("<Button-1>", self._al_presionar)
        self.bind("<ButtonRelease-1>", self._al_soltar)

    def _redibujar(self) -> None:
        req_w = int(self.cget("width"))
        real_w = self.winfo_width()
        w = real_w if real_w > 1 else req_w
        h = int(self.cget("height"))
        self.delete("all")

        if TIENE_PIL:
            self._img_bg = render_rect_redondeado(
                w,
                h,
                radio=self._radio,
                fill=self._color_actual,
                outline=self._outline,
                outline_width=1.0,
                bg=self._bg_padre,
            )
            self.create_image(0, 0, image=self._img_bg, anchor="nw")
        else:
            self.create_rectangle(
                1, 1, w - 1, h - 1, fill=self._color_actual, outline=self._outline or ""
            )

        fuente = (FAMILIA_FUENTE, 9, "bold")
        if self._img_icono is not None:
            tw = _medir_texto(self._texto, fuente)
            gap = 6
            total = tw + 13 + gap
            inicio_x = (w - total) / 2.0
            if self._icono_derecha:
                self.create_text(
                    inicio_x + tw / 2.0,
                    h / 2.0,
                    text=self._texto,
                    fill=self._fg,
                    font=fuente,
                )
                self.create_image(
                    inicio_x + tw + gap + 6.5,
                    h / 2.0,
                    image=self._img_icono,
                    anchor="center",
                )
            else:
                self.create_image(
                    inicio_x + 6.5,
                    h / 2.0,
                    image=self._img_icono,
                    anchor="center",
                )
                self.create_text(
                    inicio_x + 13 + gap + tw / 2.0,
                    h / 2.0,
                    text=self._texto,
                    fill=self._fg,
                    font=fuente,
                )
        else:
            self.create_text(
                w / 2.0,
                h / 2.0,
                text=self._texto,
                fill=self._fg,
                font=fuente,
            )

    def establecer_texto(self, nuevo_texto: str) -> None:
        if nuevo_texto == self._texto:
            return
        self._texto = nuevo_texto
        ancho_txt = _medir_texto(nuevo_texto, (FAMILIA_FUENTE, 9, "bold"))
        espacio_icono = 19 if self._icono_nombre else 0
        ancho = max(56, ancho_txt + self._pad_x * 2 + espacio_icono)
        self.configure(width=ancho)
        self._redibujar()

    def _al_entrar(self, _e: tk.Event) -> None:
        self._color_actual = self._bg_hover
        self._redibujar()

    def _al_salir(self, _e: tk.Event) -> None:
        self._color_actual = self._bg_normal
        self._redibujar()

    def _al_presionar(self, _e: tk.Event) -> None:
        self._color_actual = self._bg_pressed
        self._redibujar()

    def _al_soltar(self, event: tk.Event) -> None:
        dentro = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self._color_actual = self._bg_hover if dentro else self._bg_normal
        self._redibujar()
        if dentro:
            self._command()


class ModernDropdown(tk.Canvas):
    """Selector desplegable estilizado y redondeado para filtros y combos modernos."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        opciones: list[tuple[str, str]],
        valor_inicial: str,
        al_cambiar: Callable[[str], None],
        ancho: int = 196,
        altura: int = 36,
        bg_padre: str = PALETA["fondo"],
        icono_izq: str | None = "filter",
    ) -> None:
        super().__init__(
            parent,
            width=ancho,
            height=altura,
            bg=bg_padre,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._opciones = list(opciones)
        self._mapa_etiquetas = dict(opciones)
        self._valor = valor_inicial
        self._al_cambiar = al_cambiar
        self._ancho = ancho
        self._altura = altura
        self._bg_padre = bg_padre
        self._hover = False
        self._abierto = False
        self._popup: tk.Toplevel | None = None
        self._img_bg: Any = None
        self._img_izq = (
            obtener_icono_outline(
                icono_izq, color=PALETA["texto_secundario"], tamano=14, grosor=1.7
            )
            if icono_izq
            else None
        )
        self._img_chevron = obtener_icono_outline(
            "chevron_down", color=PALETA["texto_secundario"], tamano=14, grosor=1.8
        )

        self._redibujar()

        self.bind("<Configure>", lambda _e: self._redibujar())
        self.bind("<Enter>", self._al_entrar)
        self.bind("<Leave>", self._al_salir)
        self.bind("<Button-1>", self._alternar_menu)

    def obtener_valor(self) -> str:
        return self._valor

    def actualizar_opciones(
        self,
        opciones: list[tuple[str, str]],
        valor_actual: str | None = None,
    ) -> None:
        self._opciones = list(opciones)
        self._mapa_etiquetas = dict(opciones)
        if valor_actual is not None:
            self._valor = valor_actual
        elif self._valor not in self._mapa_etiquetas and self._opciones:
            self._valor = self._opciones[0][0]
        self._redibujar()

    def _ancho_actual(self) -> int:
        real = self.winfo_width()
        return real if real > 20 else self._ancho

    def _redibujar(self) -> None:
        w = self._ancho_actual()
        h = self._altura
        self.delete("all")
        borde = PALETA["primario"] if (self._abierto or self._hover) else PALETA["borde"]

        if TIENE_PIL:
            self._img_bg = render_rect_redondeado(
                w,
                h,
                radio=10,
                fill=PALETA["superficie"],
                outline=borde,
                outline_width=1.2 if self._abierto else 1.0,
                bg=self._bg_padre,
            )
            self.create_image(0, 0, image=self._img_bg, anchor="nw")
        else:
            self.create_rectangle(1, 1, w - 1, h - 1, fill=PALETA["superficie"], outline=borde)

        x_texto = 12
        if self._img_izq is not None:
            self.create_image(16, h // 2, image=self._img_izq, anchor="center")
            x_texto = 32

        etiqueta = self._mapa_etiquetas.get(self._valor, self._valor)
        self.create_text(
            x_texto,
            h // 2,
            text=etiqueta,
            fill=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9, "bold"),
            anchor="w",
        )

        if self._img_chevron is not None:
            self.create_image(w - 16, h // 2, image=self._img_chevron, anchor="center")

    def _al_entrar(self, _e: tk.Event) -> None:
        self._hover = True
        self._redibujar()

    def _al_salir(self, _e: tk.Event) -> None:
        self._hover = False
        self._redibujar()

    def _alternar_menu(self, _e: tk.Event | None = None) -> None:
        if self._popup is not None and self._popup.winfo_exists():
            self._cerrar_menu()
            return
        if not self._opciones:
            return
        self._abrir_menu()

    def _abrir_menu(self) -> None:
        self._abierto = True
        self._redibujar()

        w = self._ancho_actual()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self._altura + 4
        alto_popup = min(320, len(self._opciones) * 34 + 10)

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.configure(bg=PALETA["borde"])
        popup.geometry(f"{w}x{alto_popup}+{x}+{y}")
        popup.transient(self.winfo_toplevel())
        popup.attributes("-topmost", True)
        popup.lift()

        contenedor = tk.Frame(popup, bg=PALETA["superficie"], padx=4, pady=4)
        contenedor.pack(fill="both", expand=True, padx=1, pady=1)

        for clave, etiqueta in self._opciones:
            es_actual = clave == self._valor
            bg_item = PALETA["primario_suave"] if es_actual else PALETA["superficie"]
            fg_item = PALETA["primario"] if es_actual else PALETA["texto"]
            fuente_item = (FAMILIA_FUENTE, 9, "bold") if es_actual else (FAMILIA_FUENTE, 9)

            lbl = tk.Label(
                contenedor,
                text=f"  {etiqueta}",
                bg=bg_item,
                fg=fg_item,
                font=fuente_item,
                anchor="w",
                padx=8,
                pady=6,
                cursor="hand2",
            )
            lbl.pack(fill="x", pady=1)
            lbl.bind(
                "<Enter>",
                lambda _ev, w_lbl=lbl, act=es_actual: w_lbl.configure(
                    bg=PALETA["primario_suave"] if act else PALETA["superficie_alt"]
                ),
            )
            lbl.bind(
                "<Leave>",
                lambda _ev, w_lbl=lbl, act=es_actual: w_lbl.configure(
                    bg=PALETA["primario_suave"] if act else PALETA["superficie"]
                ),
            )
            lbl.bind("<Button-1>", lambda _ev, c=clave: self._seleccionar(c))

        def _clic_fuera(ev: tk.Event) -> None:
            if not popup.winfo_exists():
                return
            px, py = popup.winfo_rootx(), popup.winfo_rooty()
            pw, ph = popup.winfo_width(), popup.winfo_height()
            if not (px <= ev.x_root <= px + pw and py <= ev.y_root <= py + ph):
                self._cerrar_menu()

        popup.bind("<Button-1>", _clic_fuera)
        popup.bind("<Escape>", lambda _ev: self._cerrar_menu())
        popup.update_idletasks()
        popup.grab_set()
        popup.focus_set()
        self._popup = popup

    def _cerrar_menu(self) -> None:
        hubo_popup = self._popup is not None and self._popup.winfo_exists()
        if hubo_popup and self._popup is not None:
            try:
                self._popup.grab_release()
            except tk.TclError:
                pass
            self._popup.destroy()
        self._popup = None
        self._abierto = False
        self._redibujar()
        if hubo_popup:
            try:
                top = self.winfo_toplevel()
                if top.winfo_exists():
                    top.focus_force()
            except tk.TclError:
                pass

    def _seleccionar(self, clave: str) -> None:
        self._cerrar_menu()
        if clave != self._valor:
            self._valor = clave
            self._redibujar()
            self._al_cambiar(clave)


class ModernEntry(tk.Canvas):
    """Campo de texto moderno con borde redondeado, placeholder e icono opcional."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        placeholder: str = "",
        icono: str | None = None,
        es_clave: bool = False,
        altura: int = 34,
        radio: int = 9,
        bg_padre: str = PALETA["superficie"],
        al_escribir: Callable[[str], None] | None = None,
        al_enter: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            height=altura,
            bg=bg_padre,
            highlightthickness=0,
            bd=0,
            cursor="xterm",
        )
        self._placeholder = placeholder
        self._es_clave = es_clave
        self._altura = altura
        self._radio = radio
        self._bg_padre = bg_padre
        self._al_escribir = al_escribir
        self._enfocado = False
        self._placeholder_activo = False
        self._var = tk.StringVar()
        self._img_bg: Any = None
        self._bg_id: int | None = None
        self._img_ico = (
            obtener_icono_outline(
                icono, color=PALETA["texto_terciario"], tamano=14, grosor=1.7
            )
            if icono
            else None
        )
        self._ico_id: int | None = None

        self._entry = tk.Entry(
            self,
            textvariable=self._var,
            font=(FAMILIA_FUENTE, 9),
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            insertbackground=PALETA["primario"],
            relief="flat",
            bd=0,
        )
        self._entry_win = self.create_window(
            12,
            altura // 2,
            window=self._entry,
            anchor="w",
            height=max(20, altura - 6),
        )

        self._entry.bind("<FocusIn>", self._al_enfocar)
        self._entry.bind("<FocusOut>", self._al_desenfocar)
        self._entry.bind("<Button-1>", self._enfocar_seguro, add="+")
        if al_escribir is not None:
            self._entry.bind("<KeyRelease>", lambda _e: al_escribir(self.obtener_valor()))
        if al_enter is not None:
            self._entry.bind("<Return>", lambda _e: al_enter())

        self.bind("<Configure>", self._redibujar)
        self.bind("<Button-1>", self._enfocar_seguro)

        self._aplicar_placeholder()

    def _enfocar_seguro(self, _e: tk.Event | None = None) -> None:
        try:
            if self.focus_displayof() is None:
                self.winfo_toplevel().focus_force()
            self._entry.focus_set()
        except tk.TclError:
            pass

    def _redibujar(self, event: tk.Event | None = None) -> None:
        w = event.width if event is not None else self.winfo_width()
        h = self._altura
        if w < 20:
            return

        borde = PALETA["primario"] if self._enfocado else PALETA["borde"]
        grosor = 1.4 if self._enfocado else 1.0

        if TIENE_PIL:
            self._img_bg = render_rect_redondeado(
                w,
                h,
                radio=self._radio,
                fill=PALETA["superficie"],
                outline=borde,
                outline_width=grosor,
                bg=self._bg_padre,
            )
            if self._bg_id is None:
                self._bg_id = self.create_image(0, 0, image=self._img_bg, anchor="nw")
            else:
                self.itemconfigure(self._bg_id, image=self._img_bg)
        else:
            if self._bg_id is None:
                self._bg_id = self.create_rectangle(
                    1, 1, w - 1, h - 1, fill=PALETA["superficie"], outline=borde
                )
            else:
                self.coords(self._bg_id, 1, 1, w - 1, h - 1)
                self.itemconfigure(self._bg_id, outline=borde)
        self.tag_lower(self._bg_id)

        x_entry = 12
        if self._img_ico is not None:
            if self._ico_id is None:
                self._ico_id = self.create_image(16, h // 2, image=self._img_ico, anchor="center")
            else:
                self.coords(self._ico_id, 16, h // 2)
            x_entry = 32

        ancho_entry = max(40, w - x_entry - 12)
        self.coords(self._entry_win, x_entry, h // 2)
        self.itemconfigure(self._entry_win, width=ancho_entry)

    def _aplicar_placeholder(self) -> None:
        if self._placeholder and not self._var.get():
            self._placeholder_activo = True
            self._entry.configure(show="", fg=PALETA["texto_terciario"])
            self._var.set(self._placeholder)

    def _limpiar_placeholder(self) -> None:
        if self._placeholder_activo:
            self._placeholder_activo = False
            self._var.set("")
            self._entry.configure(
                fg=PALETA["texto"],
                show="•" if self._es_clave else "",
            )

    def _al_enfocar(self, _e: tk.Event) -> None:
        self._enfocado = True
        self._limpiar_placeholder()
        self._redibujar()

    def _al_desenfocar(self, _e: tk.Event) -> None:
        self._enfocado = False
        if not self._var.get():
            self._aplicar_placeholder()
        self._redibujar()

    def obtener_valor(self) -> str:
        if self._placeholder_activo:
            return ""
        return self._var.get()

    def establecer_valor(self, valor: str) -> None:
        self._placeholder_activo = False
        self._var.set(valor)
        if valor:
            self._entry.configure(fg=PALETA["texto"], show="•" if self._es_clave else "")
        elif not self._enfocado:
            self._aplicar_placeholder()
        else:
            self._entry.configure(fg=PALETA["texto"], show="•" if self._es_clave else "")


class AutoHideScrollbar(ttk.Scrollbar):
    """Barra deslizadora moderna que se oculta automáticamente si el contenido cabe."""

    def set(self, first: str | float, last: str | float) -> None:
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.grid_remove()
        else:
            self.grid()
        super().set(first, last)


class ScrollableFrame(ttk.Frame):
    """Contenedor desplazable verticalmente para grillas dinámicas (ej. salón de mesas)."""

    def __init__(self, parent: tk.Misc, *, bg: str = PALETA["fondo"]) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            self,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._scrollbar = AutoHideScrollbar(
            self,
            orient="vertical",
            command=self._canvas.yview,
        )
        self.interior = ttk.Frame(self._canvas, style="Fondo.TFrame")

        self._window_id = self._canvas.create_window(
            (0, 0), window=self.interior, anchor="nw"
        )
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        self._canvas.grid(row=0, column=0, sticky="nsew")
        self._scrollbar.grid(row=0, column=1, sticky="ns")

        self.interior.bind("<Configure>", self._ajustar_scrollregion)
        self._canvas.bind("<Configure>", self._ajustar_ancho)
        self._canvas.bind("<Enter>", self._vincular_rueda)
        self._canvas.bind("<Leave>", self._desvincular_rueda)

    def _ajustar_scrollregion(self, _event: tk.Event) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _ajustar_ancho(self, event: tk.Event) -> None:
        self._canvas.itemconfigure(self._window_id, width=event.width)

    def _al_mover_rueda(self, event: tk.Event) -> None:
        if self._canvas.winfo_exists() and event.delta:
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _vincular_rueda(self, _event: tk.Event) -> None:
        self._canvas.bind_all("<MouseWheel>", self._al_mover_rueda)

    def _desvincular_rueda(self, _event: tk.Event) -> None:
        self._canvas.unbind_all("<MouseWheel>")

    def destroy(self) -> None:
        try:
            self._canvas.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass
        super().destroy()
