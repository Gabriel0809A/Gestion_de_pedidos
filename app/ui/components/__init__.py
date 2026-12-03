"""Componentes visuales reutilizables para la interfaz Tkinter."""

from app.ui.components.dialogs import (
    confirmar_accion,
    manejar_error_ui,
    mostrar_advertencia,
    mostrar_error,
    mostrar_exito,
    mostrar_info,
    mostrar_toast,
    solicitar_motivo,
)
from app.ui.components.sortable_table import ColumnaTabla, SortableTable
from app.ui.components.widgets import (
    AutoHideScrollbar,
    CardFrame,
    KPIStatCard,
    ModernDropdown,
    ModernEntry,
    PillButton,
    RoundedCard,
    ScrollableFrame,
    SectionHeader,
    StatusBadge,
)

__all__ = [
    "AutoHideScrollbar",
    "CardFrame",
    "ColumnaTabla",
    "KPIStatCard",
    "ModernDropdown",
    "ModernEntry",
    "PillButton",
    "RoundedCard",
    "ScrollableFrame",
    "SectionHeader",
    "SortableTable",
    "StatusBadge",
    "confirmar_accion",
    "manejar_error_ui",
    "mostrar_advertencia",
    "mostrar_error",
    "mostrar_exito",
    "mostrar_info",
    "mostrar_toast",
    "solicitar_motivo",
]
