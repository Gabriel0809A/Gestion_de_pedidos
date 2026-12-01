"""Bus ligero de eventos en memoria (Observer) seguro para concurrencia."""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from app.domain.enums import EventoDominio


logger = logging.getLogger(__name__)
CallbackEvento = Callable[[EventoDominio, dict[str, Any]], None]


class EventBus:
    """Desacopla los servicios de las vistas para notificar cambios de estado."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._suscriptores: dict[EventoDominio, list[CallbackEvento]] = {}

    def suscribir(self, evento: EventoDominio, callback: CallbackEvento) -> None:
        """Registra un listener para un tipo de evento de dominio."""
        with self._lock:
            lista = self._suscriptores.setdefault(evento, [])
            if callback not in lista:
                lista.append(callback)

    def desuscribir(self, evento: EventoDominio, callback: CallbackEvento) -> None:
        """Elimina un listener previamente registrado."""
        with self._lock:
            lista = self._suscriptores.get(evento)
            if lista and callback in lista:
                lista.remove(callback)

    def publicar(
        self,
        evento: EventoDominio,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Notifica a los suscriptores sin interrumpir el flujo si un listener falla."""
        datos = dict(payload) if payload is not None else {}
        with self._lock:
            callbacks = list(self._suscriptores.get(evento, ()))
        for callback in callbacks:
            try:
                callback(evento, datos)
            except Exception:  # pragma: no cover - protección defensiva de listeners
                logger.exception(
                    "Error al ejecutar callback suscrito al evento '%s'.",
                    evento.value,
                )
