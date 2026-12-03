"""Renderizador de iconos vectoriales estilo outline (línea fina) y formas 4x AA con Pillow."""

from __future__ import annotations

import math
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageTk

    TIENE_PIL = True
except ImportError:
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]
    TIENE_PIL = False


_CACHE_ICONOS: dict[tuple[str, str, int, float], Any] = {}
_CACHE_RECTS: dict[tuple[Any, ...], Any] = {}
_CACHE_CIRCULOS: dict[tuple[Any, ...], Any] = {}
_MAX_CACHE_FORMAS = 128


def _guardar_en_cache(cache: dict[tuple[Any, ...], Any], clave: tuple[Any, ...], valor: Any) -> Any:
    if len(cache) >= _MAX_CACHE_FORMAS:
        # Eliminar la entrada más antigua (FIFO) para acotar memoria al redimensionar
        cache.pop(next(iter(cache)))
    cache[clave] = valor
    return valor


def hex_a_rgba(color_hex: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Convierte un color hexadecimal #RRGGBB a tupla RGBA."""
    c = color_hex.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def render_rect_redondeado(
    ancho: int,
    alto: int,
    radio: int,
    *,
    fill: str,
    outline: str | None = None,
    outline_width: float = 1.0,
    bg: str | None = None,
    acento_superior: str | None = None,
    alto_acento: int = 4,
    sombra: bool = False,
    escala: int = 2,
) -> Any:
    """Genera un PhotoImage cacheado de rectángulo redondeado con AA y sombra opcional."""
    if not TIENE_PIL:
        return None

    w = max(4, ancho)
    h = max(4, alto)
    r = max(0, min(radio, w // 2, h // 2))
    clave = (w, h, r, fill, outline, outline_width, bg, acento_superior, alto_acento, sombra, escala)
    existente = _CACHE_RECTS.get(clave)
    if existente is not None:
        return existente

    filtro = getattr(Image, "Resampling", Image).LANCZOS

    margen_sombra = 6 if sombra else 0
    desp_y = 2 if sombra else 0
    cw = max(4, w - margen_sombra * 2)
    ch = max(4, h - margen_sombra * 2)

    if bg is not None:
        base = Image.new("RGBA", (w, h), hex_a_rgba(bg, 255))
    else:
        base = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    if sombra:
        capa_sombra = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ds = ImageDraw.Draw(capa_sombra)
        ds.rounded_rectangle(
            [
                margen_sombra,
                margen_sombra + desp_y,
                margen_sombra + cw - 1,
                margen_sombra + ch - 1 + desp_y,
            ],
            radius=r,
            fill=(28, 25, 23, 24),
        )
        capa_sombra = capa_sombra.filter(ImageFilter.GaussianBlur(radius=4))
        base.alpha_composite(capa_sombra)

    # Dibujar tarjeta en supersampling para esquinas suaves
    w_s = cw * escala
    h_s = ch * escala
    r_s = r * escala
    card_hd = Image.new("RGBA", (w_s, h_s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card_hd)

    inset = max(1, int(round(outline_width * escala / 2))) if outline else 0
    draw.rounded_rectangle(
        [inset, inset, w_s - 1 - inset, h_s - 1 - inset],
        radius=r_s,
        fill=hex_a_rgba(fill, 255),
    )

    if acento_superior:
        # Recortar la franja superior respetando exactamente las esquinas redondeadas
        mascara = Image.new("L", (w_s, h_s), 0)
        dm = ImageDraw.Draw(mascara)
        dm.rounded_rectangle(
            [inset, inset, w_s - 1 - inset, h_s - 1 - inset],
            radius=r_s,
            fill=255,
        )
        franja = Image.new("RGBA", (w_s, h_s), (0, 0, 0, 0))
        df = ImageDraw.Draw(franja)
        df.rectangle(
            [0, 0, w_s - 1, alto_acento * escala],
            fill=hex_a_rgba(acento_superior, 255),
        )
        card_hd = Image.composite(
            franja,
            card_hd,
            Image.composite(mascara, Image.new("L", (w_s, h_s), 0), franja.split()[3]),
        )
        draw = ImageDraw.Draw(card_hd)

    if outline:
        draw.rounded_rectangle(
            [inset, inset, w_s - 1 - inset, h_s - 1 - inset],
            radius=r_s,
            outline=hex_a_rgba(outline, 255),
            width=max(1, int(round(outline_width * escala))),
        )

    card = card_hd.resize((cw, ch), filtro)
    base.alpha_composite(card, (margen_sombra, margen_sombra))
    photo = ImageTk.PhotoImage(base.convert("RGB") if bg is not None else base)
    return _guardar_en_cache(_CACHE_RECTS, clave, photo)


def render_circulo_badge(
    diametro: int,
    *,
    fill: str,
    outline: str | None = None,
    outline_width: float = 1.5,
    bg: str | None = None,
    escala: int = 4,
) -> Any:
    """Genera un círculo perfecto cacheado 4x AA para avatares o contenedores de iconos."""
    if not TIENE_PIL:
        return None
    clave = (diametro, fill, outline, outline_width, bg, escala)
    existente = _CACHE_CIRCULOS.get(clave)
    if existente is not None:
        return existente

    d_s = diametro * escala
    img = Image.new(
        "RGBA",
        (d_s, d_s),
        hex_a_rgba(bg, 255) if bg else (0, 0, 0, 0),
    )
    draw = ImageDraw.Draw(img)
    pad = max(1, int(round(outline_width * escala))) if outline else 1
    draw.ellipse(
        [pad, pad, d_s - 1 - pad, d_s - 1 - pad],
        fill=hex_a_rgba(fill, 255),
        outline=hex_a_rgba(outline, 255) if outline else None,
        width=max(1, int(round(outline_width * escala))) if outline else 0,
    )
    filtro = getattr(Image, "Resampling", Image).LANCZOS
    final = img.resize((diametro, diametro), filtro)
    photo = ImageTk.PhotoImage(final.convert("RGB") if bg else final)
    return _guardar_en_cache(_CACHE_CIRCULOS, clave, photo)


def _p(val: float, s: float) -> float:
    return val * s


def obtener_icono_outline(
    nombre: str,
    *,
    color: str = "#57534E",
    tamano: int = 18,
    grosor: float = 1.65,
) -> Any:
    """Retorna un PhotoImage cacheado de un icono outline dibujado en cuadrícula 24x24 (4x AA)."""
    if not TIENE_PIL:
        return None

    clave = (nombre, color, tamano, grosor)
    if clave in _CACHE_ICONOS:
        return _CACHE_ICONOS[clave]

    escala = 4
    px = tamano * escala
    s = px / 24.0  # Factor de escala desde espacio de diseño 24x24
    w = max(2, int(round(grosor * s)))
    rgba = hex_a_rgba(color, 255)

    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def line(x1: float, y1: float, x2: float, y2: float) -> None:
        d.line([_p(x1, s), _p(y1, s), _p(x2, s), _p(y2, s)], fill=rgba, width=w)
        r = w / 2.0
        for cx, cy in ((_p(x1, s), _p(y1, s)), (_p(x2, s), _p(y2, s))):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba)

    def rrect(x1: float, y1: float, x2: float, y2: float, rad: float) -> None:
        d.rounded_rectangle(
            [_p(x1, s), _p(y1, s), _p(x2, s), _p(y2, s)],
            radius=int(round(_p(rad, s))),
            outline=rgba,
            width=w,
        )

    def ellipse(x1: float, y1: float, x2: float, y2: float) -> None:
        d.ellipse([_p(x1, s), _p(y1, s), _p(x2, s), _p(y2, s)], outline=rgba, width=w)

    def arc(x1: float, y1: float, x2: float, y2: float, start: float, end: float) -> None:
        d.arc(
            [_p(x1, s), _p(y1, s), _p(x2, s), _p(y2, s)],
            start=start,
            end=end,
            fill=rgba,
            width=w,
        )

    if nombre == "salon":
        # 2x2 grid moderno de mesas/salón
        rrect(3.5, 3.5, 10.5, 10.5, 2.2)
        rrect(13.5, 3.5, 20.5, 10.5, 2.2)
        rrect(3.5, 13.5, 10.5, 20.5, 2.2)
        rrect(13.5, 13.5, 20.5, 20.5, 2.2)

    elif nombre == "pedidos":
        # Portapapeles / comanda con líneas
        rrect(5.0, 4.5, 19.0, 20.5, 2.5)
        rrect(9.0, 2.5, 15.0, 6.0, 1.3)
        line(8.5, 10.5, 15.5, 10.5)
        line(8.5, 14.0, 15.5, 14.0)
        line(8.5, 17.2, 12.8, 17.2)

    elif nombre == "cocina":
        # Campana de cocina (cloche) minimalista
        arc(4.0, 7.5, 20.0, 23.5, 180, 360)
        line(3.0, 16.5, 21.0, 16.5)
        line(5.0, 19.5, 19.0, 19.5)
        ellipse(10.7, 4.5, 13.3, 7.1)

    elif nombre == "caja":
        # Tarjeta / caja de cobros
        rrect(3.0, 5.5, 21.0, 18.5, 2.5)
        line(3.5, 10.0, 20.5, 10.0)
        line(7.0, 14.5, 11.5, 14.5)

    elif nombre == "menu":
        # Libro abierto / carta de menú
        rrect(3.5, 4.5, 12.0, 19.5, 2.0)
        rrect(12.0, 4.5, 20.5, 19.5, 2.0)
        line(6.2, 9.0, 9.5, 9.0)
        line(6.2, 12.5, 9.5, 12.5)
        line(14.5, 9.0, 17.8, 9.0)
        line(14.5, 12.5, 17.8, 12.5)

    elif nombre == "admin":
        # Usuarios / administración
        ellipse(6.5, 4.5, 12.5, 10.5)
        arc(3.5, 13.0, 15.5, 24.0, 185, 355)
        ellipse(14.0, 6.0, 18.5, 10.5)
        arc(13.5, 13.5, 21.0, 22.5, 210, 350)

    elif nombre == "auditoria":
        # Escudo con check
        pts = [
            (_p(12.0, s), _p(3.0, s)),
            (_p(19.0, s), _p(6.0, s)),
            (_p(19.0, s), _p(12.2, s)),
            (_p(16.8, s), _p(17.5, s)),
            (_p(12.0, s), _p(21.0, s)),
            (_p(7.2, s), _p(17.5, s)),
            (_p(5.0, s), _p(12.2, s)),
            (_p(5.0, s), _p(6.0, s)),
            (_p(12.0, s), _p(3.0, s)),
        ]
        d.line(pts, fill=rgba, width=w, joint="curve")
        line(9.2, 12.2, 11.2, 14.2)
        line(11.2, 14.2, 15.2, 10.0)

    elif nombre == "refresh":
        arc(4.5, 4.5, 19.5, 19.5, 40, 325)
        line(16.5, 4.8, 19.5, 7.8)
        line(19.5, 7.8, 16.0, 8.8)

    elif nombre == "filter":
        line(4.0, 6.5, 20.0, 6.5)
        line(6.8, 12.0, 17.2, 12.0)
        line(10.0, 17.5, 14.0, 17.5)

    elif nombre == "chevron_down":
        line(6.5, 9.5, 12.0, 15.0)
        line(12.0, 15.0, 17.5, 9.5)

    elif nombre == "map_pin":
        ellipse(7.0, 4.0, 17.0, 14.0)
        ellipse(10.2, 7.2, 13.8, 10.8)
        line(8.2, 12.5, 12.0, 20.0)
        line(15.8, 12.5, 12.0, 20.0)

    elif nombre == "users":
        ellipse(7.0, 5.0, 13.0, 11.0)
        arc(4.0, 13.5, 16.0, 24.5, 190, 350)
        ellipse(14.0, 6.5, 18.2, 10.7)
        arc(14.0, 14.0, 20.8, 22.0, 220, 350)

    elif nombre == "plus":
        line(12.0, 5.5, 12.0, 18.5)
        line(5.5, 12.0, 18.5, 12.0)

    elif nombre == "arrow_right":
        line(5.0, 12.0, 18.5, 12.0)
        line(13.5, 7.0, 18.5, 12.0)
        line(13.5, 17.0, 18.5, 12.0)

    elif nombre == "logout":
        rrect(4.0, 4.0, 13.0, 20.0, 2.0)
        line(10.5, 12.0, 20.0, 12.0)
        line(16.5, 8.5, 20.0, 12.0)
        line(16.5, 15.5, 20.0, 12.0)

    elif nombre == "check_circle":
        ellipse(3.5, 3.5, 20.5, 20.5)
        line(8.2, 12.2, 10.8, 14.8)
        line(10.8, 14.8, 16.0, 9.4)

    elif nombre == "clock":
        ellipse(3.5, 3.5, 20.5, 20.5)
        line(12.0, 7.5, 12.0, 12.2)
        line(12.0, 12.2, 15.5, 14.2)

    elif nombre == "receipt":
        rrect(5.5, 3.5, 18.5, 20.5, 2.0)
        line(8.8, 8.5, 15.2, 8.5)
        line(8.8, 12.0, 15.2, 12.0)
        line(8.8, 15.5, 12.5, 15.5)

    elif nombre == "reopen":
        arc(5.0, 5.0, 19.0, 19.0, 320, 230)
        line(5.5, 5.5, 5.5, 10.0)
        line(5.5, 10.0, 10.0, 10.0)

    elif nombre == "search":
        ellipse(4.5, 4.5, 16.5, 16.5)
        line(15.2, 15.2, 20.0, 20.0)

    elif nombre == "trash":
        line(4.5, 6.5, 19.5, 6.5)
        rrect(9.0, 3.5, 15.0, 6.5, 1.0)
        rrect(6.5, 6.5, 17.5, 20.0, 1.8)
        line(10.0, 10.5, 10.0, 16.5)
        line(14.0, 10.5, 14.0, 16.5)

    elif nombre == "minus":
        line(5.5, 12.0, 18.5, 12.0)

    else:
        # Respaldo: círculo simple
        ellipse(5.0, 5.0, 19.0, 19.0)

    filtro = getattr(Image, "Resampling", Image).LANCZOS
    final = img.resize((tamano, tamano), filtro)
    photo = ImageTk.PhotoImage(final)
    _CACHE_ICONOS[clave] = photo
    return photo
