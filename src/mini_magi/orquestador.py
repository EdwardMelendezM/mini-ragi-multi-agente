"""Orquestador del dialogo.

Paso 4: walking skeleton. Avanza el nodo actual siguiendo la transicion CUMPLE
como politica por defecto. Sin LLM todavia — solo valida el cableado completo
(orquestador -> memoria -> CLI) antes de agregar inteligencia.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .esquemas import AccionRA, EstadoMemoria, NivelRiesgo, TurnoDialogo
from .grafo import GrafoConocimiento, SENTINEL_FIN

AccionPorDefecto = AccionRA.CUMPLE  # politica temporal del walking skeleton


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _estado_inicial(grafo: GrafoConocimiento, modulo: str, sesion_id: str | None = None) -> EstadoMemoria:
    """Construye el estado inicial de la sesion apuntando al primer nodo del modulo.

    Acepta alias CLI ("depresion") o el nombre interno del modulo
    ("Episodio_Depresivo_Mayor"); la resolucion vive en GrafoConocimiento.
    """
    primer_nodo = grafo.primer_nodo_de_modulo(modulo)
    return EstadoMemoria(
        sesion_id=sesion_id or str(uuid.uuid4()),
        modulo_activo=primer_nodo.modulo,
        nodo_actual=primer_nodo.id,
    )


class Orquestador:
    """Esqueleto del orquestador. Sin agentes reales todavia (Paso 4)."""

    def __init__(self, grafo: GrafoConocimiento, modulo: str, sesion_id: str | None = None) -> None:
        self.grafo = grafo
        self.modulo = modulo
        self.memoria = _estado_inicial(grafo, modulo, sesion_id=sesion_id)

    def turno_inicial(self) -> str:
        """Devuelve la pregunta del primer nodo sin consumir input."""
        nodo = self.grafo.obtener(self.memoria.nodo_actual)
        return nodo.pregunta_base_es

    def ejecutar_turno(self, entrada_usuario: str) -> str:
        """Politica temporal: registra turno, avanza segun CUMPLE por defecto.

        Devuelve la pregunta del siguiente nodo (o sentinel FIN).
        """
        self.memoria.historial_turnos.append(
            TurnoDialogo(hablante="participante", texto=entrada_usuario, timestamp=_utcnow())
        )
        nodo = self.grafo.obtener(self.memoria.nodo_actual)
        siguiente = getattr(nodo.transiciones, AccionPorDefecto.value)
        self.memoria.nodo_actual = siguiente
        if siguiente == SENTINEL_FIN:
            self.memoria.diagnostico_preliminar = (
                f"[Walking skeleton] entrevista finalizada en modulo {self.modulo}"
            )
            return f"Fin del modulo {self.modulo}."
        siguiente_nodo = self.grafo.obtener(siguiente)
        return siguiente_nodo.pregunta_base_es

    def finalizado(self) -> bool:
        return self.memoria.nodo_actual == SENTINEL_FIN