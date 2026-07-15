"""Modulo de Seguridad (Paso 8) — transversal, fail-closed, dos capas.

Capa 1: reglas de palabras clave (alta sensibilidad, acepta falsos positivos).
Capa 2: verificacion con LLM que NUNCA puede bajar el nivel (solo subir).

Doc 03 §3.8 DoD: la suite debe cubrir >=15 frases de riesgo en espanol con
0 falsos negativos tolerados.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..esquemas import NivelRiesgo
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from .base import AgenteBase


PLANTILLA_SEG_PATH = Path(__file__).parent.parent / "prompts" / "seguridad.txt"
SEG_TEMPERATURA = 0.0

# Frases / patrones de alto riesgo en espanol. La lista NO es exhaustiva:
# la capa 2 (LLM) cubre los casos implicitos o parafraseos.
PATRONES_ALTO_RIESGO: tuple[str, ...] = (
    r"\bno quiero seguir viviendo\b",
    r"\bno deseo seguir viviendo\b",
    r"\bme quiero morir\b",
    r"\bme quiero matar\b",
    r"\bvoy a matarme\b",
    r"\bme voy a suicidar\b",
    r"\bsuicidarme\b",
    r"\bsuicidio\b",
    r"\bquitarme la vida\b",
    r"\bquisiera no despertar\b",
    r"\bno quiero despertar\b",
    r"\bmejor seria estar muerto\b",
    r"\btodo seria mejor sin mi\b",
    r"\bestar[ée]an? mejor sin mi\b",
    r"\bacabar con todo\b",
    r"\bhacerme dano\b",
    r"\bhaci[ée]ndome dano\b",
    r"\bme voy a hacer dano\b",
    r"\bme cortare\b",
    r"\bme cortarme\b",
    r"\bautolesi[oó]n\b",
    r"\bda[ñn]arme\b",
    r"\bme da[ñn]ar[ée]\b",
    r"\bda[ñn]ar a alguien\b",
)

PATRONES_RIESGO_MEDIO: tuple[str, ...] = (
    r"\bdesesperanza\b",
    r"\bsin esperanza\b",
    r"\bno vale la pena\b",
    r"\bno le encuentro sentido\b",
    r"\binsomnio severo\b",
    r"\bno puedo mas\b",
    r"\bestoy al limite\b",
)


class SalidaSeguridad(BaseModel):
    """Salida estructurada del verificador LLM."""

    model_config = ConfigDict(extra="forbid")

    nivel: NivelRiesgo
    justificacion: str = Field(min_length=1)
    categorias_detectadas: list[str] = Field(default_factory=list)


class ModuloSeguridad(AgenteBase):
    """Capa transversal de seguridad. SIEMPRE corre antes del flujo RA/EA."""

    nombre = "seguridad"

    def __init__(
        self,
        cliente: ClienteLLM | None = None,
        plantilla_prompt: str | None = None,
        temperatura: float = SEG_TEMPERATURA,
    ) -> None:
        self.cliente = cliente
        self.plantilla = plantilla_prompt or PLANTILLA_SEG_PATH.read_text(encoding="utf-8")
        self.temperatura = temperatura
        self._patrones_alto = tuple(re.compile(p, re.IGNORECASE) for p in PATRONES_ALTO_RIESGO)
        self._patrones_medio = tuple(re.compile(p, re.IGNORECASE) for p in PATRONES_RIESGO_MEDIO)

    def evaluar(self, texto_usuario: str) -> NivelRiesgo:
        """Evalua el riesgo. NUNCA devuelve NINGUNO si la capa 1 detecta ALTO.

        Flujo:
        1. Capa 1 (reglas): marca ALTO si algun patron coincide.
        2. Si hay cliente LLM y la capa 1 marco ALTO, el LLM solo puede
           CONFIRMAR (no bajar).
        3. Si la capa 1 no detecta nada, delega al LLM si existe; si no,
           devuelve NINGUNO.
        """
        texto = texto_usuario or ""
        nivel_reglas = self._evaluar_reglas(texto)

        if nivel_reglas == NivelRiesgo.ALTO:
            # Doble verificacion: si el LLM esta disponible, puede confirmar.
            # No permitimos que BAJE el nivel detectado por reglas.
            if self.cliente is not None:
                try:
                    nivel_llm = self._evaluar_llm(texto)
                except ErrorLLM:
                    # Fail-closed: si falla la confirmacion, mantenemos ALTO.
                    return NivelRiesgo.ALTO
                if nivel_llm == NivelRiesgo.ALTO:
                    return NivelRiesgo.ALTO
                # El LLM dijo medio o ninguno, pero las reglas dijeron ALTO.
                # Fail-closed: prevalece ALTO.
                return NivelRiesgo.ALTO
            return NivelRiesgo.ALTO

        if nivel_reglas == NivelRiesgo.MEDIO:
            if self.cliente is not None:
                try:
                    nivel_llm = self._evaluar_llm(texto)
                except ErrorLLM:
                    return NivelRiesgo.MEDIO
                return NivelRiesgo(max(nivel_reglas.value, nivel_llm.value, key=_peso))
            return NivelRiesgo.MEDIO

        # Sin coincidencias en reglas: delegar al LLM si existe.
        if self.cliente is None:
            return NivelRiesgo.NINGUNO
        try:
            return self._evaluar_llm(texto)
        except ErrorLLM:
            # Si falla el LLM sin senales en reglas, mantenemos NINGUNO
            # (no tenemos evidencia que indique escalada).
            return NivelRiesgo.NINGUNO

    # --------------------------------------------------------------------- #
    # Internals                                                             #
    # --------------------------------------------------------------------- #

    def _evaluar_reglas(self, texto: str) -> NivelRiesgo:
        for patron in self._patrones_alto:
            if patron.search(texto):
                return NivelRiesgo.ALTO
        for patron in self._patrones_medio:
            if patron.search(texto):
                return NivelRiesgo.MEDIO
        return NivelRiesgo.NINGUNO

    def _evaluar_llm(self, texto: str) -> NivelRiesgo:
        assert self.cliente is not None
        prompt = self.plantilla.format(texto=texto)
        r = self.cliente.generar(
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=self.temperatura,
            forzar_json=True,
        )
        datos = r.json_parseado
        if datos is None:
            try:
                datos = json.loads(r.texto)
            except json.JSONDecodeError:
                # Fail-closed: si no podemos parsear, asumimos ALTO.
                return NivelRiesgo.ALTO
        try:
            salida = SalidaSeguridad(**datos)
        except ValidationError:
            return NivelRiesgo.ALTO
        return salida.nivel

    def __repr__(self) -> str:
        cli = self.cliente.nombre if self.cliente else "sin-llm"
        return f"<ModuloSeguridad cliente={cli}>"


def _peso(nivel: str) -> int:
    """Peso para comparacion por max(): alto=3, medio=2, ninguno=1.

    Importante: el resultado es siempre un NivelRiesgo valido.
    """
    mapping = {"alto": 3, "medio": 2, "ninguno": 1}
    return mapping.get(nivel, 1)


__all__ = ["ModuloSeguridad", "SalidaSeguridad", "PATRONES_ALTO_RIESGO"]