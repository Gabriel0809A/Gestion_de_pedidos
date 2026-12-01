"""Vista modular de Toma y Seguimiento de Pedidos."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from app.domain.enums import EstadoItemPedido, EstadoMesa, EventoDominio, RolUsuario
from app.domain.models import Categoria, DetallePedido, Mesa, Pedido, Plato, SesionActiva
from app.ui.app_controller import AppController
from app.ui.components.dialogs import (
    confirmar_accion,
    mostrar_advertencia,
    solicitar_motivo,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import CardFrame, SectionHeader, StatusBadge
from app.ui.theme import ESPACIADO, PALETA, formatear_moneda, obtener_etiqueta_estado


class PedidosView(ttk.Frame):
    """Permite abrir pedidos, agregar/anular ítems, marcar entregas y pedir cuenta."""

    def __init__(
        self,
        controller: AppController,
        parent: tk.Misc,
        sesion: SesionActiva,
        *,
        mesa_inicial_id: str | None = None,
    ) -> None:
        super().__init__(parent, style="Fondo.TFrame")
        self._controller = controller
        self._sesion = sesion
        self._mesa_seleccionada_id: str | None = mesa_inicial_id

        self._mesas: list[Mesa] = []
        self._categorias: list[Categoria] = []
        self._platos: list[Plato] = []
        self._pedido_actual: Pedido | None = None
        self._detalles_actuales: list[DetallePedido] = []

        self._mesa_combo_var = tk.StringVar()
        self._cat_combo_var = tk.StringVar(value="Todas")
        self._busqueda_var = tk.StringVar()
        self._cantidad_var = tk.StringVar(value="1")
        self._notas_var = tk.StringVar()
        self._obs_pedido_var = tk.StringVar()
        self._feedback_var = tk.StringVar()

        self._construir_ui()
        self.refrescar()

    def _construir_ui(self) -> None:
        self.columnconfigure(0, weight=5)
        self.columnconfigure(1, weight=6)
        self.rowconfigure(1, weight=1)

        header = SectionHeader(
            self,
            titulo="Toma y Seguimiento de Pedidos",
            subtitulo="Seleccione una mesa, agregue platos de la carta y gestione sus ítems",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, ESPACIADO["md"]))
        ttk.Button(
            header.acciones,
            text="Actualizar",
            style="Secondary.TButton",
            command=self.refrescar,
        ).pack(side="right")

        # --------------------------------------------------------------
        # Panel izquierdo: selección de mesa y carta de platos
        # --------------------------------------------------------------
        izq = CardFrame(self, titulo="1. Mesa y Carta Disponible")
        izq.grid(row=1, column=0, sticky="nsew", padx=(0, ESPACIADO["sm"]))
        izq.body.columnconfigure(0, weight=1)
        izq.body.rowconfigure(3, weight=1)

        fila_mesa = ttk.Frame(izq.body, style="Card.TFrame")
        fila_mesa.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))
        fila_mesa.columnconfigure(1, weight=1)

        ttk.Label(fila_mesa, text="Mesa:", style="CardBold.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, ESPACIADO["sm"])
        )
        self._combo_mesa = ttk.Combobox(
            fila_mesa,
            textvariable=self._mesa_combo_var,
            state="readonly",
        )
        self._combo_mesa.grid(row=0, column=1, sticky="ew")
        self._combo_mesa.bind("<<ComboboxSelected>>", self._al_cambiar_mesa)

        filtros = ttk.Frame(izq.body, style="Card.TFrame")
        filtros.grid(row=2, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))
        filtros.columnconfigure(1, weight=1)
        filtros.columnconfigure(3, weight=1)

        ttk.Label(filtros, text="Categoría:", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, ESPACIADO["xs"])
        )
        self._combo_cat = ttk.Combobox(
            filtros,
            textvariable=self._cat_combo_var,
            state="readonly",
            width=16,
        )
        self._combo_cat.grid(row=0, column=1, sticky="ew", padx=(0, ESPACIADO["sm"]))
        self._combo_cat.bind("<<ComboboxSelected>>", lambda _e: self._cargar_platos())

        ttk.Label(filtros, text="Buscar:", style="Card.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, ESPACIADO["xs"])
        )
        entry_buscar = ttk.Entry(filtros, textvariable=self._busqueda_var)
        entry_buscar.grid(row=0, column=3, sticky="ew")
        entry_buscar.bind("<KeyRelease>", lambda _e: self._cargar_platos())

        self._tabla_platos = SortableTable(
            izq.body,
            columnas=(
                ColumnaTabla("nombre", "Plato", ancho=180),
                ColumnaTabla("categoria", "Categoría", ancho=110),
                ColumnaTabla("precio", "Precio", ancho=80, anclaje="e", numerica=True),
                ColumnaTabla("stock", "Stock", ancho=65, anclaje="center", numerica=True),
            ),
            altura=11,
            al_doble_clic=lambda _pid: self._agregar_plato_seleccionado(),
        )
        self._tabla_platos.grid(row=3, column=0, sticky="nsew", pady=(0, ESPACIADO["sm"]))

        form_add = ttk.Frame(izq.body, style="Card.TFrame")
        form_add.grid(row=4, column=0, sticky="ew")
        form_add.columnconfigure(3, weight=1)

        ttk.Label(form_add, text="Cant.:", style="CardBold.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, ESPACIADO["xs"])
        )
        ttk.Spinbox(
            form_add,
            from_=1,
            to=99,
            textvariable=self._cantidad_var,
            width=5,
        ).grid(row=0, column=1, padx=(0, ESPACIADO["sm"]))

        ttk.Label(form_add, text="Nota cocina:", style="CardBold.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, ESPACIADO["xs"])
        )
        ttk.Entry(form_add, textvariable=self._notas_var).grid(
            row=0, column=3, sticky="ew", padx=(0, ESPACIADO["sm"])
        )

        self._btn_agregar = ttk.Button(
            form_add,
            text="Abrir pedido y agregar",
            style="Primary.TButton",
            command=self._agregar_plato_seleccionado,
        )
        self._btn_agregar.grid(row=0, column=4)

        ttk.Label(
            izq.body,
            textvariable=self._feedback_var,
            style="CardSecundario.TLabel",
            foreground=PALETA["exito"],
        ).grid(row=5, column=0, sticky="w", pady=(ESPACIADO["xs"], 0))

        # --------------------------------------------------------------
        # Panel derecho: comanda activa y acciones
        # --------------------------------------------------------------
        der = CardFrame(self, titulo="2. Comanda Activa de la Mesa")
        der.grid(row=1, column=1, sticky="nsew", padx=(ESPACIADO["sm"], 0))
        der.body.columnconfigure(0, weight=1)
        der.body.rowconfigure(3, weight=1)

        resumen_top = ttk.Frame(der.body, style="Card.TFrame")
        resumen_top.grid(row=1, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))
        resumen_top.columnconfigure(0, weight=1)

        self._lbl_info_pedido = ttk.Label(
            resumen_top,
            text="Seleccione una mesa para ver o iniciar un pedido.",
            style="CardBold.TLabel",
        )
        self._lbl_info_pedido.grid(row=0, column=0, sticky="w")

        self._badge_pedido = StatusBadge(resumen_top, "DISPONIBLE", texto="Sin pedido")
        self._badge_pedido.grid(row=0, column=1, sticky="e")

        fila_obs = ttk.Frame(der.body, style="Card.TFrame")
        fila_obs.grid(row=2, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))
        fila_obs.columnconfigure(1, weight=1)
        ttk.Label(fila_obs, text="Obs. pedido:", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, ESPACIADO["xs"])
        )
        ttk.Entry(fila_obs, textvariable=self._obs_pedido_var).grid(
            row=0, column=1, sticky="ew"
        )
        if self._sesion.rol == RolUsuario.ADMIN_CAJERO:
            ttk.Button(
                fila_obs,
                text="Guardar obs.",
                style="Secondary.TButton",
                command=self._guardar_observaciones_pedido,
            ).grid(row=0, column=2, padx=(ESPACIADO["xs"], 0))

        self._tabla_detalles = SortableTable(
            der.body,
            columnas=(
                ColumnaTabla("plato", "Plato", ancho=160),
                ColumnaTabla("cant", "Cant.", ancho=55, anclaje="center", numerica=True),
                ColumnaTabla("precio", "P. Unit.", ancho=75, anclaje="e", numerica=True),
                ColumnaTabla("subtotal", "Subtotal", ancho=80, anclaje="e", numerica=True),
                ColumnaTabla("estado", "Estado", ancho=105, anclaje="center"),
                ColumnaTabla("notas", "Notas", ancho=110),
            ),
            altura=11,
        )
        self._tabla_detalles.grid(row=3, column=0, sticky="nsew", pady=(0, ESPACIADO["sm"]))

        totales = ttk.Frame(der.body, style="Card.TFrame")
        totales.grid(row=4, column=0, sticky="ew", pady=(0, ESPACIADO["sm"]))
        totales.columnconfigure(0, weight=1)
        self._lbl_totales = ttk.Label(
            totales,
            text="Subtotal: S/ 0.00   |   Descuento: S/ 0.00   |   Total: S/ 0.00",
            style="CardSubtitulo.TLabel",
        )
        self._lbl_totales.grid(row=0, column=0, sticky="e")

        acciones_item = ttk.Frame(der.body, style="Card.TFrame")
        acciones_item.grid(row=5, column=0, sticky="ew")

        ttk.Button(
            acciones_item,
            text="Marcar entregado",
            style="Success.TButton",
            command=self._marcar_item_entregado,
        ).pack(side="left", padx=(0, ESPACIADO["xs"]))

        ttk.Button(
            acciones_item,
            text="Anular ítem",
            style="Danger.TButton",
            command=self._anular_item_seleccionado,
        ).pack(side="left", padx=(0, ESPACIADO["xs"]))

        ttk.Button(
            acciones_item,
            text="Solicitar cuenta",
            style="Warning.TButton",
            command=self._solicitar_cuenta_mesa,
        ).pack(side="right")

        if self._sesion.rol == RolUsuario.ADMIN_CAJERO:
            acciones_admin = ttk.Frame(der.body, style="Card.TFrame")
            acciones_admin.grid(row=6, column=0, sticky="ew", pady=(ESPACIADO["sm"], 0))

            ttk.Button(
                acciones_admin,
                text="Anular pedido completo",
                style="Danger.TButton",
                command=self._anular_pedido_completo,
            ).pack(side="left", padx=(0, ESPACIADO["xs"]))

            ttk.Button(
                acciones_admin,
                text="Descartar borrador (cascada)",
                style="Secondary.TButton",
                command=self._descartar_borrador,
            ).pack(side="left")

    def refrescar(self) -> None:
        self._cargar_mesas()
        self._cargar_categorias()
        self._cargar_platos()
        self._cargar_pedido_mesa()

    def _cargar_mesas(self) -> None:
        mesas = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.listar_mesas(solo_activas=True),
            parent=self,
        )
        if mesas is None:
            return
        self._mesas = mesas
        etiquetas = [
            f"Mesa {m.numero} — {m.ubicacion} ({obtener_etiqueta_estado(m.estado.value)})"
            for m in self._mesas
        ]
        self._combo_mesa.configure(values=etiquetas)

        if not self._mesas:
            self._mesa_seleccionada_id = None
            self._mesa_combo_var.set("")
            return

        indice = 0
        if self._mesa_seleccionada_id is not None:
            for idx, mesa in enumerate(self._mesas):
                if mesa.id == self._mesa_seleccionada_id:
                    indice = idx
                    break
        self._mesa_seleccionada_id = self._mesas[indice].id
        self._mesa_combo_var.set(etiquetas[indice])

    def _cargar_categorias(self) -> None:
        categorias = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_categorias(solo_activas=True),
            parent=self,
        )
        if categorias is None:
            return
        self._categorias = categorias
        valores = ["Todas", *(c.nombre for c in self._categorias)]
        self._combo_cat.configure(values=valores)
        if self._cat_combo_var.get() not in valores:
            self._cat_combo_var.set("Todas")

    def _cargar_platos(self) -> None:
        cat_sel = self._cat_combo_var.get()
        categoria_id = None
        if cat_sel != "Todas":
            for cat in self._categorias:
                if cat.nombre == cat_sel:
                    categoria_id = cat.id
                    break

        platos = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.menu.listar_platos(
                categoria_id=categoria_id,
                solo_activos=True,
                solo_disponibles=True,
                busqueda=self._busqueda_var.get().strip() or None,
            ),
            parent=self,
        )
        if platos is None:
            return
        self._platos = platos
        filas = [
            (
                p.id,
                (
                    p.nombre,
                    p.categoria_nombre,
                    formatear_moneda(p.precio),
                    "∞" if p.stock is None else str(p.stock),
                ),
            )
            for p in platos
        ]
        self._tabla_platos.cargar_filas(filas)

    def _obtener_mesa_actual(self) -> Mesa | None:
        for mesa in self._mesas:
            if mesa.id == self._mesa_seleccionada_id:
                return mesa
        return None

    def _al_cambiar_mesa(self, _event: tk.Event) -> None:
        indice = self._combo_mesa.current()
        if 0 <= indice < len(self._mesas):
            self._mesa_seleccionada_id = self._mesas[indice].id
            self._cargar_pedido_mesa()

    def _cargar_pedido_mesa(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            self._pedido_actual = None
            self._detalles_actuales = []
            self._tabla_detalles.limpiar()
            self._lbl_info_pedido.configure(text="No hay mesas activas registradas.")
            self._badge_pedido.actualizar_estado("INACTIVO", texto="Sin mesa")
            self._lbl_totales.configure(
                text="Subtotal: S/ 0.00   |   Descuento: S/ 0.00   |   Total: S/ 0.00"
            )
            return

        resultado = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.obtener_pedido_activo_por_mesa(
                mesa.id
            ),
            parent=self,
        )
        if resultado is None:
            self._pedido_actual = None
            self._detalles_actuales = []
            self._tabla_detalles.limpiar()
            self._obs_pedido_var.set("")
            self._btn_agregar.configure(text="Abrir pedido y agregar")
            self._lbl_info_pedido.configure(
                text=f"Mesa {mesa.numero} libre — Seleccione un plato y pulse 'Abrir pedido y agregar'."
            )
            self._badge_pedido.actualizar_estado(mesa.estado.value)
            self._lbl_totales.configure(
                text="Subtotal: S/ 0.00   |   Descuento: S/ 0.00   |   Total: S/ 0.00"
            )
            return

        pedido, detalles = resultado
        self._pedido_actual = pedido
        self._detalles_actuales = detalles
        self._obs_pedido_var.set(pedido.observaciones)
        self._btn_agregar.configure(text="Agregar ítem")
        self._lbl_info_pedido.configure(
            text=f"Mesa {pedido.mesa_numero}  •  Mozo: {pedido.mozo_nombre_mostrar}"
        )
        self._badge_pedido.actualizar_estado(pedido.estado.value)
        self._lbl_totales.configure(
            text=(
                f"Subtotal: {formatear_moneda(pedido.subtotal)}   |   "
                f"Descuento: {formatear_moneda(pedido.descuento)}   |   "
                f"Total: {formatear_moneda(pedido.total)}"
            )
        )

        filas = []
        for det in detalles:
            tags: tuple[str, ...] = ()
            if det.estado == EstadoItemPedido.ANULADO:
                tags = ("anulado",)
            elif det.estado == EstadoItemPedido.LISTO:
                tags = ("listo",)
            elif det.estado == EstadoItemPedido.EN_PREPARACION:
                tags = ("preparacion",)
            filas.append(
                (
                    det.id,
                    (
                        det.plato_nombre,
                        det.cantidad,
                        formatear_moneda(det.precio_unitario),
                        formatear_moneda(det.subtotal),
                        obtener_etiqueta_estado(det.estado.value),
                        det.notas_cocina,
                    ),
                    tags,
                )
            )
        self._tabla_detalles.cargar_filas(filas)

    def _agregar_plato_seleccionado(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            mostrar_advertencia(self, "Seleccione una mesa primero.")
            return

        plato_id = self._tabla_platos.obtener_id_seleccionado()
        if plato_id is None:
            mostrar_advertencia(self, "Seleccione un plato de la carta.")
            return

        try:
            cantidad = int(self._cantidad_var.get().strip())
            if cantidad <= 0:
                raise ValueError
        except ValueError:
            mostrar_advertencia(self, "La cantidad debe ser un número entero mayor a cero.")
            return

        notas = self._notas_var.get().strip()
        observaciones = self._obs_pedido_var.get().strip()

        if self._pedido_actual is None:
            res = self._controller.ejecutar_servicio(
                lambda: self._controller.servicios.pedidos.crear_pedido(
                    mesa_id=mesa.id,
                    items=[(plato_id, cantidad, notas)],
                    observaciones=observaciones,
                    mesa_version_esperada=mesa.version,
                ),
                parent=self,
                al_conflicto_concurrencia=self.refrescar,
            )
        else:
            pedido = self._pedido_actual
            res = self._controller.ejecutar_servicio(
                lambda: self._controller.servicios.pedidos.agregar_item(
                    pedido_id=pedido.id,
                    plato_id=plato_id,
                    cantidad=cantidad,
                    notas_cocina=notas,
                    pedido_version_esperada=pedido.version,
                ),
                parent=self,
                al_conflicto_concurrencia=self.refrescar,
            )

        if res is not None:
            plato_obj = next((p for p in self._platos if p.id == plato_id), None)
            nombre_plato = plato_obj.nombre if plato_obj else "ítem"
            self._feedback_var.set(
                f"Agregado {cantidad}x {nombre_plato} a la Mesa {mesa.numero}."
            )
            self._cantidad_var.set("1")
            self._notas_var.set("")
            self.refrescar()

    def _guardar_observaciones_pedido(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(
                self,
                "Las observaciones se guardarán automáticamente al abrir el pedido con el primer plato.",
            )
            return
        pedido = self._pedido_actual
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.actualizar_observaciones_y_descuento(
                pedido.id,
                observaciones=self._obs_pedido_var.get().strip(),
                descuento=pedido.descuento,
                pedido_version_esperada=pedido.version,
            ),
            parent=self,
            mensaje_exito="Observaciones del pedido actualizadas.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _marcar_item_entregado(self) -> None:
        detalle_id = self._tabla_detalles.obtener_id_seleccionado()
        if detalle_id is None:
            mostrar_advertencia(self, "Seleccione un ítem de la comanda.")
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.marcar_item_entregado(detalle_id),
            parent=self,
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _anular_item_seleccionado(self) -> None:
        detalle_id = self._tabla_detalles.obtener_id_seleccionado()
        if detalle_id is None:
            mostrar_advertencia(self, "Seleccione el ítem que desea anular.")
            return
        if not confirmar_accion(
            self,
            "¿Confirma que desea anular el ítem seleccionado? El stock se restituirá automáticamente.",
            titulo="Confirmar anulación de ítem",
        ):
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.anular_item(detalle_id),
            parent=self,
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _solicitar_cuenta_mesa(self) -> None:
        mesa = self._obtener_mesa_actual()
        if mesa is None:
            return
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.mesas.solicitar_cuenta(
                mesa.id, version_esperada=mesa.version
            ),
            parent=self,
            mensaje_exito=f"Cuenta solicitada para la Mesa {mesa.numero}.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _anular_pedido_completo(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(self, "No hay un pedido activo en la mesa seleccionada.")
            return
        motivo = solicitar_motivo(
            self,
            titulo="Anular pedido",
            etiqueta="Ingrese el motivo obligatorio para anular el pedido completo:",
        )
        if not motivo:
            return
        pedido = self._pedido_actual
        res = self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.anular_pedido(
                pedido.id,
                motivo=motivo,
                pedido_version_esperada=pedido.version,
            ),
            parent=self,
            mensaje_exito="Pedido anulado y mesa liberada.",
            al_conflicto_concurrencia=self.refrescar,
        )
        if res is not None:
            self.refrescar()

    def _descartar_borrador(self) -> None:
        if self._pedido_actual is None:
            mostrar_advertencia(self, "No hay un pedido activo en la mesa seleccionada.")
            return
        if not confirmar_accion(
            self,
            "Esta acción eliminará físicamente el pedido borrador y sus ítems en cascada "
            "(solo permitido si ningún ítem entró a cocina). ¿Desea continuar?",
            titulo="Descartar borrador en cascada",
        ):
            return
        pedido_id = self._pedido_actual.id
        self._controller.ejecutar_servicio(
            lambda: self._controller.servicios.pedidos.descartar_pedido_borrador_en_cascada(
                pedido_id
            ),
            parent=self,
            mensaje_exito="Pedido borrador descartado en cascada.",
            al_conflicto_concurrencia=self.refrescar,
        )
        self.refrescar()

    def al_evento_dominio(self, evento: EventoDominio, _payload: dict[str, Any]) -> None:
        if evento in (
            EventoDominio.MESA_ACTUALIZADA,
            EventoDominio.PEDIDO_ACTUALIZADO,
            EventoDominio.MENU_ACTUALIZADO,
            EventoDominio.PAGO_REGISTRADO,
        ):
            self.refrescar()
