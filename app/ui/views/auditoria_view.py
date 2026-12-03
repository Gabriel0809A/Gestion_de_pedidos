"""Vista modular exclusiva de Auditoría Operativa (solo rol ADMIN) con enfoque de auditor."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EventoDominio
from app.domain.models import EventoAuditoria, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.icons import (
    TIENE_PIL,
    obtener_icono_outline,
    render_circulo_badge,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    KPIStatCard,
    ModernDropdown,
    ModernEntry,
    PillButton,
    RoundedCard,
    SectionHeader,
    StatusBadge,
)
from app.ui.theme import (
    ESPACIADO,
    FAMILIA_DISPLAY,
    FAMILIA_FUENTE,
    PALETA,
    obtener_etiqueta_estado,
)


_ENTIDADES_POR_AMBITO: dict[str, tuple[str, ...]] = {
    "OPERACION": (),  # Todos los eventos operativos (sin login/logout)
    "PEDIDOS": ("pedidos", "detalle_pedidos"),
    "CAJA": ("pagos",),
    "MESAS": ("mesas",),
    "CATALOGO": ("categorias", "platos"),
    "USUARIOS": ("usuarios",),
    "SEGURIDAD": ("seguridad",),
}

_ETIQUETAS_ENTIDAD: dict[str, str] = {
    "pedidos": "Pedidos",
    "detalle_pedidos": "Ítems de pedido",
    "pagos": "Caja y pagos",
    "mesas": "Salón y mesas",
    "categorias": "Categorías",
    "platos": "Carta / Platos",
    "usuarios": "Usuarios",
    "seguridad": "Seguridad",
}

_PALABRAS_CRITICAS = (
    "ANUL",
    "ELIMIN",
    "DESCART",
    "DENEG",
    "FALLID",
    "ERROR",
    "RECHAZ",
    "BLOQUE",
)


def _es_evento_critico(ev: EventoAuditoria) -> bool:
    accion_up = ev.accion.upper()
    return any(p in accion_up for p in _PALABRAS_CRITICAS)


def _clasificar_severidad(ev: EventoAuditoria) -> tuple[str, str, str]:
    """Retorna (clave_badge, etiqueta, tag_fila) para un evento de auditoría."""
    if _es_evento_critico(ev):
        return ("ANULADO", "Crítico", "anulado")
    if ev.entidad == "pagos" or "COBR" in ev.accion.upper() or "PAGO" in ev.accion.upper():
        return ("PAGADO", "Financiero", "listo")
    if ev.entidad == "seguridad":
        return ("OCUPADA", "Seguridad", "preparacion")
    if ev.estado_anterior or ev.estado_nuevo:
        return ("EN_PREPARACION", "Transición", "preparacion")
    return ("REGISTRADO", "Operativo", "")


class AuditoriaView(ttk.Frame):
    """Panel de auditoría con separación por ámbito, KPIs de control e inspector de eventos."""

    _AMBITOS: tuple[tuple[str, str], ...] = (
        ("OPERACION", "Operación"),
        ("PEDIDOS", "Pedidos y Cocina"),
        ("CAJA", "Caja y Cobros"),
        ("MESAS", "Mesas"),
        ("CATALOGO", "Menú"),
        ("USUARIOS", "Usuarios"),
        ("SEGURIDAD", "Seguridad"),
    )

    _OPCIONES_NIVEL: list[tuple[str, str]] = [
        ("TODOS", "Todos los niveles"),
        ("CRITICOS", "Solo críticos / anulaciones"),
        ("TRANSICIONES", "Cambios de estado"),
        ("FINANCIEROS", "Solo cobros y pagos"),
    ]

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion

        self._ambito_actual = "OPERACION"
        self._nivel_actual = "TODOS"
        self._eventos_cargados: list[EventoAuditoria] = []
        self._mapa_eventos: dict[str, EventoAuditoria] = {}
        self._refs_img: list[Any] = []

        self._conteo_lista_var = tk.StringVar(value="")

        self._construir_ui()
        self.refrescar()

    def _crear_icono_cabecera(
        self,
        parent: tk.Misc,
        nombre_icono: str,
        *,
        color: str = PALETA["primario"],
        fondo: str = PALETA["primario_suave"],
    ) -> tk.Canvas:
        c = tk.Canvas(
            parent,
            width=32,
            height=32,
            bg=PALETA["superficie"],
            highlightthickness=0,
            bd=0,
        )
        if TIENE_PIL:
            circ = render_circulo_badge(32, fill=fondo, bg=PALETA["superficie"])
            ico = obtener_icono_outline(nombre_icono, color=color, tamano=16, grosor=1.75)
            self._refs_img.append(circ)
            c.create_image(0, 0, image=circ, anchor="nw")
            if ico is not None:
                c.create_image(16, 16, image=ico, anchor="center")
        else:
            c.create_oval(2, 2, 30, 30, fill=fondo, outline="")
        return c

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=13)
        self.columnconfigure(1, weight=7)
        self.rowconfigure(3, weight=1)

        # Cabecera principal
        header = SectionHeader(
            self,
            titulo="Auditoría y Trazabilidad",
            subtitulo="Control cronológico separado por módulo, eventos críticos e inspector detallado",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        PillButton(
            header.acciones,
            texto="Recargar auditoría",
            icono="refresh",
            variante="secondary",
            altura=32,
            radio=9,
            pad_x=14,
            bg_padre=PALETA["fondo"],
            command=self.refrescar,
        ).pack(side="right")

        # 4 KPIs de control para el auditor
        kpis = tk.Frame(self, bg=PALETA["fondo"])
        kpis.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for idx in range(4):
            kpis.columnconfigure(idx, weight=1, uniform="kpi_aud")

        self._kpi_total = KPIStatCard(
            kpis,
            etiqueta="Eventos en vista",
            valor="0",
            subtitulo="Registros trazables",
            acento=PALETA["primario"],
            fondo=PALETA["primario_suave"],
            icono="auditoria",
        )
        self._kpi_total.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self._kpi_criticos = KPIStatCard(
            kpis,
            etiqueta="Críticos / Anulaciones",
            valor="0",
            subtitulo="Requieren revisión",
            acento=PALETA["peligro_acento"],
            fondo=PALETA["peligro_suave"],
            icono="trash",
        )
        self._kpi_criticos.grid(row=0, column=1, sticky="ew", padx=6)

        self._kpi_financieros = KPIStatCard(
            kpis,
            etiqueta="Cobros y pagos",
            valor="0",
            subtitulo="Movimientos de caja",
            acento=PALETA["exito_acento"],
            fondo=PALETA["exito_suave"],
            icono="caja",
        )
        self._kpi_financieros.grid(row=0, column=2, sticky="ew", padx=6)

        self._kpi_usuarios = KPIStatCard(
            kpis,
            etiqueta="Responsables",
            valor="0",
            subtitulo="Usuarios con actividad",
            acento=PALETA["advertencia_acento"],
            fondo=PALETA["advertencia_suave"],
            icono="users",
        )
        self._kpi_usuarios.grid(row=0, column=3, sticky="ew", padx=(6, 0))

        # Barra de ámbitos (pills de 1 clic) + búsqueda y filtro de nivel
        barra_filtros = tk.Frame(self, bg=PALETA["fondo"])
        barra_filtros.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        barra_filtros.columnconfigure(0, weight=1)

        self._barra_ambitos = tk.Frame(barra_filtros, bg=PALETA["fondo"])
        self._barra_ambitos.grid(row=0, column=0, sticky="w", pady=(0, 8))
        self._renderizar_pills_ambito()

        fila_busq = tk.Frame(barra_filtros, bg=PALETA["fondo"])
        fila_busq.grid(row=1, column=0, sticky="ew")
        fila_busq.columnconfigure(0, weight=1)

        self._entry_buscar = ModernEntry(
            fila_busq,
            placeholder="Buscar por usuario, acción, mesa, ID de pedido o detalle...",
            icono="search",
            altura=34,
            radio=9,
            bg_padre=PALETA["fondo"],
            al_escribir=lambda _t: self._aplicar_filtros_locales(),
        )
        self._entry_buscar.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self._dropdown_nivel = ModernDropdown(
            fila_busq,
            opciones=self._OPCIONES_NIVEL,
            valor_inicial=self._nivel_actual,
            al_cambiar=self._al_cambiar_nivel,
            ancho=210,
            altura=34,
            bg_padre=PALETA["fondo"],
            icono_izq="filter",
        )
        self._dropdown_nivel.grid(row=0, column=1, sticky="e", padx=(0, 8))

        PillButton(
            fila_busq,
            texto="Limpiar",
            variante="secondary",
            altura=34,
            radio=9,
            pad_x=12,
            bg_padre=PALETA["fondo"],
            command=self._limpiar_filtros,
        ).grid(row=0, column=2, sticky="e")

        # --------------------------------------------------------------
        # Columna izquierda: Registro cronológico limpio
        # --------------------------------------------------------------
        card_tabla = RoundedCard(
            self,
            padding=14,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_tabla.grid(row=3, column=0, sticky="nsew", padx=(0, 8))
        card_tabla.body.columnconfigure(0, weight=1)
        card_tabla.body.rowconfigure(1, weight=1)

        cab_tabla = tk.Frame(card_tabla.body, bg=PALETA["superficie"])
        cab_tabla.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self._crear_icono_cabecera(cab_tabla, "auditoria").pack(side="left", padx=(0, 10))
        tk.Label(
            cab_tabla,
            text="Registro Cronológico",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            cab_tabla,
            textvariable=self._conteo_lista_var,
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 9),
        ).pack(side="right")

        marco_tabla = RoundedCard(
            card_tabla.body,
            padding=6,
            radio=11,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        marco_tabla.grid(row=1, column=0, sticky="nsew")
        marco_tabla.body.columnconfigure(0, weight=1)
        marco_tabla.body.rowconfigure(0, weight=1)

        self._tabla_auditoria = SortableTable(
            marco_tabla.body,
            columnas=(
                ColumnaTabla("fecha", "Fecha / Hora", ancho=128),
                ColumnaTabla("modulo", "Módulo", ancho=95),
                ColumnaTabla("accion", "Acción", ancho=140),
                ColumnaTabla("usuario", "Responsable", ancho=130),
                ColumnaTabla("referencia", "Ref.", ancho=76, anclaje="center"),
                ColumnaTabla("transicion", "Cambio", ancho=115, anclaje="center"),
            ),
            altura=12,
            al_seleccionar=self._al_seleccionar_evento,
        )
        self._tabla_auditoria.grid(row=0, column=0, sticky="nsew")
        self._tabla_auditoria.tree.bind(
            "<FocusIn>",
            lambda _e: marco_tabla.establecer_borde(PALETA["texto"], 2.0),
            add="+",
        )
        self._tabla_auditoria.tree.bind(
            "<FocusOut>",
            lambda _e: marco_tabla.establecer_borde(PALETA["borde"], 1.0),
            add="+",
        )

        # --------------------------------------------------------------
        # Columna derecha: Inspector estructurado del evento seleccionado
        # --------------------------------------------------------------
        card_det = RoundedCard(
            self,
            padding=16,
            radio=14,
            bg_padre=PALETA["fondo"],
            bg_card=PALETA["superficie"],
            borde=PALETA["borde"],
            sombra=True,
            expandir_body=True,
        )
        card_det.grid(row=3, column=1, sticky="nsew", padx=(8, 0))
        card_det.body.columnconfigure(0, weight=1)
        card_det.body.rowconfigure(4, weight=1)

        cab_det = tk.Frame(card_det.body, bg=PALETA["superficie"])
        cab_det.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self._crear_icono_cabecera(
            cab_det,
            "pedidos",
            color=PALETA["texto"],
            fondo=PALETA["superficie_alt"],
        ).pack(side="left", padx=(0, 10))

        tk.Label(
            cab_det,
            text="Inspector de Evento",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
        ).pack(side="left")

        self._badge_severidad = StatusBadge(
            cab_det,
            "INACTIVO",
            texto="Sin selección",
            bg_padre=PALETA["superficie"],
        )
        self._badge_severidad.pack(side="right")

        tk.Frame(card_det.body, bg=PALETA["borde_suave"], height=1).grid(
            row=1, column=0, sticky="ew", pady=(0, 8)
        )

        # Título de acción y fecha exacta
        blk_acc = tk.Frame(card_det.body, bg=PALETA["superficie"])
        blk_acc.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        self._lbl_det_accion = tk.Label(
            blk_acc,
            text="Seleccione un registro",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=(FAMILIA_DISPLAY, 11, "bold"),
            anchor="w",
            justify="left",
            wraplength=290,
        )
        self._lbl_det_accion.pack(fill="x")

        self._lbl_det_fecha = tk.Label(
            blk_acc,
            text="Haga clic en una fila de la tabla para auditar el detalle completo.",
            bg=PALETA["superficie"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8),
            anchor="w",
            justify="left",
            wraplength=290,
        )
        self._lbl_det_fecha.pack(fill="x", pady=(1, 0))

        # Ficha compacta de metadatos ordenados (sin mezclar campos)
        ficha_card = RoundedCard(
            card_det.body,
            padding=9,
            radio=10,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["fondo"],
            borde=PALETA["borde"],
            sombra=False,
        )
        ficha_card.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ficha = ficha_card.body
        ficha.columnconfigure(1, weight=1)

        self._val_usuario = self._fila_metadato(ficha, 0, "Responsable")
        self._val_modulo = self._fila_metadato(ficha, 1, "Ámbito")
        self._lbl_det_transicion = self._fila_metadato(ficha, 2, "Transición")
        self._val_ref_id = self._fila_metadato(ficha, 3, "ID Ref.")

        # Caja de detalle completo (siempre visible y sin recortar texto)
        det_card = RoundedCard(
            card_det.body,
            padding=10,
            radio=10,
            bg_padre=PALETA["superficie"],
            bg_card=PALETA["fondo"],
            borde=PALETA["borde"],
            sombra=False,
            expandir_body=True,
        )
        det_card.grid(row=4, column=0, sticky="nsew")
        det_card.body.columnconfigure(0, weight=1)
        det_card.body.rowconfigure(1, weight=1)

        tk.Label(
            det_card.body,
            text="Detalle y observaciones",
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self._txt_detalle = tk.Text(
            det_card.body,
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9),
            wrap="word",
            relief="flat",
            bd=0,
            height=4,
            state="disabled",
            cursor="arrow",
        )
        self._txt_detalle.grid(row=1, column=0, sticky="nsew")

    @staticmethod
    def _fila_metadato(parent: tk.Misc, fila: int, etiqueta: str) -> tk.Label:
        tk.Label(
            parent,
            text=etiqueta,
            bg=PALETA["fondo"],
            fg=PALETA["texto_secundario"],
            font=(FAMILIA_FUENTE, 8, "bold"),
            anchor="w",
        ).grid(row=fila, column=0, sticky="w", padx=(0, 10), pady=2)
        val = tk.Label(
            parent,
            text="—",
            bg=PALETA["fondo"],
            fg=PALETA["texto"],
            font=(FAMILIA_FUENTE, 9),
            anchor="w",
            justify="left",
            wraplength=190,
        )
        val.grid(row=fila, column=1, sticky="ew", pady=2)
        return val

    # ------------------------------------------------------------------
    # Pills de ámbito, carga de datos y filtrado sin mezclar dominios
    # ------------------------------------------------------------------

    def _renderizar_pills_ambito(self) -> None:
        for hijo in self._barra_ambitos.winfo_children():
            hijo.destroy()

        for clave, etiqueta in self._AMBITOS:
            es_activo = clave == self._ambito_actual
            PillButton(
                self._barra_ambitos,
                texto=etiqueta,
                variante="primary_soft" if es_activo else "secondary",
                altura=29,
                radio=14,
                pad_x=12,
                bg_padre=PALETA["fondo"],
                command=lambda c=clave: self._seleccionar_ambito(c),
            ).pack(side="left", padx=(0, 6))

    def _seleccionar_ambito(self, clave: str) -> None:
        if clave == self._ambito_actual:
            return
        self._ambito_actual = clave
        self._renderizar_pills_ambito()
        self.refrescar()

    def _al_cambiar_nivel(self, nivel: str) -> None:
        self._nivel_actual = nivel
        self._aplicar_filtros_locales()

    def _limpiar_filtros(self) -> None:
        self._entry_buscar.establecer_valor("")
        self._nivel_actual = "TODOS"
        self._dropdown_nivel.actualizar_opciones(self._OPCIONES_NIVEL, "TODOS")
        self._aplicar_filtros_locales()

    def refrescar(self) -> None:
        es_seguridad = self._ambito_actual == "SEGURIDAD"
        entidades = _ENTIDADES_POR_AMBITO.get(self._ambito_actual, ())
        entidad_param = entidades[0] if len(entidades) == 1 else None

        eventos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.auditoria.listar_eventos(
                self._controller.servicios.auth,
                entidad=entidad_param,
                solo_operativa=not es_seguridad,
                limite=250,
            ),
            parent=self,
        )
        if eventos is None:
            return

        if len(entidades) > 1:
            permitidas = set(entidades)
            eventos = [ev for ev in eventos if ev.entidad in permitidas]

        self._eventos_cargados = eventos
        self._aplicar_filtros_locales()

    def _aplicar_filtros_locales(self) -> None:
        termino = self._entry_buscar.obtener_valor().strip().lower()
        filtrados: list[EventoAuditoria] = []

        for ev in self._eventos_cargados:
            if self._nivel_actual == "CRITICOS" and not _es_evento_critico(ev):
                continue
            if self._nivel_actual == "TRANSICIONES" and not (
                ev.estado_anterior or ev.estado_nuevo
            ):
                continue
            if self._nivel_actual == "FINANCIEROS" and not (
                ev.entidad == "pagos"
                or "COBR" in ev.accion.upper()
                or "PAGO" in ev.accion.upper()
            ):
                continue

            if termino:
                bloque_busq = " ".join(
                    [
                        ev.usuario_nombre_mostrar,
                        ev.entidad,
                        _ETIQUETAS_ENTIDAD.get(ev.entidad, ev.entidad),
                        ev.accion,
                        ev.detalle,
                        ev.estado_anterior or "",
                        ev.estado_nuevo or "",
                        f"mesa {ev.mesa_numero}" if ev.mesa_numero is not None else "",
                        ev.pedido_relacionado_id or "",
                        ev.entidad_id or "",
                    ]
                ).lower()
                if termino not in bloque_busq:
                    continue

            filtrados.append(ev)

        self._mapa_eventos = {ev.id: ev for ev in filtrados}

        # Actualizar KPIs de control sobre los eventos visibles
        total = len(filtrados)
        criticos = sum(1 for ev in filtrados if _es_evento_critico(ev))
        financieros = sum(
            1
            for ev in filtrados
            if ev.entidad == "pagos"
            or "COBR" in ev.accion.upper()
            or "PAGO" in ev.accion.upper()
        )
        usuarios_distintos = {
            ev.usuario_username or ev.usuario_nombre_mostrar
            for ev in filtrados
            if ev.usuario_username or ev.usuario_nombres
        }

        self._kpi_total.actualizar_valor(str(total))
        self._kpi_criticos.actualizar_valor(str(criticos))
        self._kpi_financieros.actualizar_valor(str(financieros))
        self._kpi_usuarios.actualizar_valor(str(len(usuarios_distintos)))
        self._conteo_lista_var.set("1 evento" if total == 1 else f"{total} eventos")

        filas = []
        for ev in filtrados:
            _clave_b, _etiq_b, tag_fila = _clasificar_severidad(ev)
            modulo_txt = _ETIQUETAS_ENTIDAD.get(
                ev.entidad, ev.entidad.replace("_", " ").title()
            )
            accion_txt = ev.accion.replace("_", " ").capitalize()

            if ev.mesa_numero is not None:
                ref_txt = f"Mesa {ev.mesa_numero}"
            elif ev.pedido_relacionado_id:
                ref_txt = f"#{ev.pedido_relacionado_id[:6]}"
            elif ev.entidad_id:
                ref_txt = f"#{ev.entidad_id[:6]}"
            else:
                ref_txt = "—"

            if ev.estado_anterior or ev.estado_nuevo:
                ant = obtener_etiqueta_estado(ev.estado_anterior) if ev.estado_anterior else "—"
                nue = obtener_etiqueta_estado(ev.estado_nuevo) if ev.estado_nuevo else "—"
                trans_txt = f"{ant} → {nue}"
            else:
                trans_txt = "—"

            resp_corto = (
                f"{ev.usuario_nombres or ''} {ev.usuario_apellidos or ''}".strip()
                or ev.usuario_username
                or "Sistema"
            )
            tags = (tag_fila,) if tag_fila else ()
            filas.append(
                (
                    ev.id,
                    (
                        ev.creado_en.replace("T", " ")[:19],
                        modulo_txt,
                        accion_txt,
                        resp_corto,
                        ref_txt,
                        trans_txt,
                    ),
                    tags,
                )
            )

        self._tabla_auditoria.cargar_filas(filas)

        seleccion = self._tabla_auditoria.obtener_id_seleccionado()
        if seleccion and seleccion in self._mapa_eventos:
            self._mostrar_en_inspector(self._mapa_eventos[seleccion])
        elif filtrados:
            primero = filtrados[0]
            self._tabla_auditoria.tree.selection_set(primero.id)
            self._mostrar_en_inspector(primero)
        else:
            self._limpiar_inspector()

    def _al_seleccionar_evento(self, evento_id: str | None) -> None:
        if evento_id is None or evento_id not in self._mapa_eventos:
            self._limpiar_inspector()
            return
        self._mostrar_en_inspector(self._mapa_eventos[evento_id])

    def _mostrar_en_inspector(self, ev: EventoAuditoria) -> None:
        clave_b, etiq_b, _ = _clasificar_severidad(ev)
        self._badge_severidad.actualizar_estado(clave_b, texto=etiq_b)
        self._lbl_det_accion.configure(text=ev.accion.replace("_", " ").capitalize())
        self._lbl_det_fecha.configure(
            text=f"Registrado el {ev.creado_en.replace('T', ' ')[:19]}"
        )

        rol_txt = (
            obtener_etiqueta_estado(ev.rol_usuario.value) if ev.rol_usuario else "Sistema"
        )
        resp = ev.usuario_nombre_mostrar or "Sistema"
        self._val_usuario.configure(text=f"{resp}  •  {rol_txt}")

        modulo_txt = _ETIQUETAS_ENTIDAD.get(
            ev.entidad, ev.entidad.replace("_", " ").title()
        )
        if ev.mesa_numero is not None:
            modulo_txt = f"{modulo_txt}  •  Mesa {ev.mesa_numero}"
        self._val_modulo.configure(text=modulo_txt)

        if ev.estado_anterior or ev.estado_nuevo:
            ant = obtener_etiqueta_estado(ev.estado_anterior) if ev.estado_anterior else "Inicio"
            nue = obtener_etiqueta_estado(ev.estado_nuevo) if ev.estado_nuevo else "Fin"
            self._lbl_det_transicion.configure(
                text=f"{ant}  →  {nue}", fg=PALETA["primario"]
            )
        else:
            self._lbl_det_transicion.configure(
                text="Sin cambio de estado", fg=PALETA["texto_secundario"]
            )

        ref_completa = ev.pedido_relacionado_id or ev.entidad_id or "—"
        self._val_ref_id.configure(text=ref_completa)

        self._establecer_texto_detalle(ev.detalle or "Sin observaciones adicionales registradas.")

    def _limpiar_inspector(self) -> None:
        self._badge_severidad.actualizar_estado("INACTIVO", texto="Sin selección")
        self._lbl_det_accion.configure(text="Sin eventos para mostrar")
        self._lbl_det_fecha.configure(
            text="Ajuste los filtros o seleccione otro ámbito para revisar el historial."
        )
        for lbl in (
            self._val_usuario,
            self._val_modulo,
            self._lbl_det_transicion,
            self._val_ref_id,
        ):
            lbl.configure(text="—")
        self._establecer_texto_detalle("")

    def _establecer_texto_detalle(self, texto: str) -> None:
        self._txt_detalle.configure(state="normal")
        self._txt_detalle.delete("1.0", "end")
        self._txt_detalle.insert("1.0", texto)
        self._txt_detalle.configure(state="disabled")

    def al_evento_dominio(self, _evento: EventoDominio, _payload: dict[str, Any]) -> None:
        self.refrescar()
