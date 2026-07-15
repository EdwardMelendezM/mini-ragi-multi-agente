"""Agente Mente Empatica (Paso 7): redacta turnos en espanol natural."""

from __future__ import annotations

from pathlib import Path

from ..esquemas import AccionRA, NodoConocimiento, TurnoDialogo
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from .base import AgenteBase, ErrorAgente


PLANTILLA_EA_PATH = Path(__file__).parent.parent / "prompts" / "mente_empatica.txt"
EA_TEMPERATURA = 0.6
VENTANA_HISTORIAL = 3

# Terminos clinicos que NUNCA deben aparecer en el turno visible al participante.
# (Doc 03 DoD: golden test verifica que no se filtren.)
TERMINOS_PROHIBIDOS = (
    "criterio a",
    "dsm",
    "mini",
    "calificador temporal",
    "sintoma",
    "diagnostico",
    "el algoritmo",
    "segun el sistema",
    "como ia",
    "soy una ia",
    "inteligencia artificial",
)


class AgenteMenteEmpatica(AgenteBase):
    """Redacta la respuesta al participante en espanol natural."""

    nombre = "mente_empatica"

    def __init__(
        self,
        cliente: ClienteLLM,
        plantilla_prompt: str | None = None,
        temperatura: float = EA_TEMPERATURA,
        ventana_historial: int = VENTANA_HISTORIAL,
    ) -> None:
        self.cliente = cliente
        self.plantilla = plantilla_prompt or PLANTILLA_EA_PATH.read_text(encoding="utf-8")
        self.temperatura = temperatura
        self.ventana_historial = ventana_historial

    def redactar_turno(
        self,
        nodo: NodoConocimiento,
        accion: AccionRA,
        historial_reciente: list[TurnoDialogo],
    ) -> str:
        """Devuelve el texto a mostrar al participante (sin comillas)."""
        prompt = self._renderizar_prompt(nodo, accion, historial_reciente)
        try:
            r = self.cliente.generar(
                [Mensaje(rol="sistema", contenido=prompt)],
                temperatura=self.temperatura,
                forzar_json=False,
            )
        except ErrorLLM as exc:
            raise ErrorAgente(f"EA fallo al invocar LLM: {exc}") from exc

        texto = r.texto.strip().strip('"').strip()
        if self._contiene_termino_prohibido(texto):
            msg = f"EA genero texto con termino clinico prohibido: {texto!r}"
            raise ErrorAgente(msg)
        if not texto:
            raise ErrorAgente("EA devolvio texto vacio")
        return texto

    # --------------------------------------------------------------------- #
    # Helpers                                                               #
    # --------------------------------------------------------------------- #

    def _renderizar_prompt(
        self,
        nodo: NodoConocimiento,
        accion: AccionRA,
        historial: list[TurnoDialogo],
    ) -> str:
        recientes = historial[-self.ventana_historial :]
        historial_str = "\n".join(f"{t.hablante}: {t.texto}" for t in recientes) or "(vacio)"
        return self.plantilla.format(
            accion=accion.value,
            pregunta_base=nodo.pregunta_base_es,
            pregunta_aclaratoria=nodo.pregunta_aclaratoria_es,
            historial=historial_str,
        )

    @staticmethod
    def _contiene_termino_prohibido(texto: str) -> bool:
        lower = texto.lower()
        return any(term in lower for term in TERMINOS_PROHIBIDOS)

    def __repr__(self) -> str:
        return f"<AgenteMenteEmpatica cliente={self.cliente.nombre} t={self.temperatura}>"