"""Generador de VSP (Paso 12).

Pipeline (adaptado de WiseMind Section Dataset and Ethics):
  1. Construir persona unificada (sociodemografico, estresores) sin exponerla.
  2. Generar 2-5 oraciones en primera persona por nodo diagnostico, coherentes
     con el vector de criterios y la persona.
  3. Verificacion global de consistencia (segunda llamada al LLM).
  4. 3 variantes por diagnostico terminal.

Doc 03 DoD: 3 perfiles de prueba que el asesor clinico revisa antes de
escalar a 36-60 perfiles.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from ..grafo import GrafoConocimiento
from ..llm import ClienteLLM, ErrorLLM, Mensaje


class PersonaVSP(BaseModel):
    """Atributos demograficos y contextuales del paciente simulado."""

    model_config = ConfigDict(extra="forbid")

    edad: int = Field(ge=18, le=99)
    ocupacion: str
    contexto_familiar: str
    estresor_principal: str
    estilo_comunicativo: str  # "colaborador" | "evitativo" | "verborreico"


class NarrativasNodo(BaseModel):
    """Narrativas en primera persona por nodo del grafo."""

    model_config = ConfigDict(extra="forbid")

    narrativas: dict[str, str] = Field(default_factory=dict)


class PerfilVSP(BaseModel):
    """Un perfil completo de paciente virtual estandarizado."""

    model_config = ConfigDict(extra="forbid")

    id: str
    modulo: str
    vector_criterios: dict[str, bool]
    ground_truth_diagnostico: str
    persona: PersonaVSP
    narrativas_por_nodo: dict[str, str] = Field(default_factory=dict)
    consistencia_verificada: bool = False


class GeneradorVSP:
    """Genera perfiles VSP con verificacion de consistencia opcional."""

    def __init__(self, cliente: ClienteLLM | None = None) -> None:
        self.cliente = cliente

    def generar_stub(
        self,
        modulo: str,
        vector_criterios: dict[str, bool],
        *,
        seed_persona: PersonaVSP | None = None,
    ) -> PerfilVSP:
        """Genera un perfil VSP sin invocar LLM (util para tests y bootstrapping).

        Produce narrativas plantilla marcadas como '[stub]' que el evaluador
        debe revisar antes de usar en experimentos.
        """
        persona = seed_persona or _persona_default()
        diagnostico = _diagnostico_desde_vector(modulo, vector_criterios)
        narrativas = {
            nodo_id: _stub_narrativa(nodo_id, cumple)
            for nodo_id, cumple in vector_criterios.items()
        }
        return PerfilVSP(
            id=str(uuid.uuid4()),
            modulo=modulo,
            vector_criterios=vector_criterios,
            ground_truth_diagnostico=diagnostico,
            persona=persona,
            narrativas_por_nodo=narrativas,
            consistencia_verificada=False,
        )

    def generar(
        self,
        grafo: GrafoConocimiento,
        modulo: str,
        vector_criterios: dict[str, bool],
    ) -> PerfilVSP:
        """Genera un perfil VSP usando el LLM.

        Requiere cliente. Si el cliente no esta disponible, lanza ErrorLLM.
        """
        if self.cliente is None:
            raise ErrorLLM("GeneradorVSP.generar requiere un cliente LLM")

        # Paso 1: persona
        persona = self._construir_persona(modulo)
        # Paso 2: narrativas por nodo
        narrativas = self._generar_narrativas(modulo, vector_criterios, persona)
        # Paso 3: verificacion de consistencia
        verificada = self._verificar_consistencia(persona, narrativas, vector_criterios)
        diagnostico = _diagnostico_desde_vector(modulo, vector_criterios)

        return PerfilVSP(
            id=str(uuid.uuid4()),
            modulo=modulo,
            vector_criterios=vector_criterios,
            ground_truth_diagnostico=diagnostico,
            persona=persona,
            narrativas_por_nodo=narrativas,
            consistencia_verificada=verificada,
        )

    # --------------------------------------------------------------------- #
    # Pasos LLM                                                             #
    # --------------------------------------------------------------------- #

    def _construir_persona(self, modulo: str) -> PersonaVSP:
        prompt = _PROMPT_PERSONA.format(modulo=modulo)
        r = self.cliente.generar(  # type: ignore[union-attr]
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=0.7,
            forzar_json=True,
        )
        return PersonaVSP(**(r.json_parseado or json.loads(r.texto)))

    def _generar_narrativas(
        self,
        modulo: str,
        vector: dict[str, bool],
        persona: PersonaVSP,
    ) -> dict[str, str]:
        prompt = _PROMPT_NARRATIVAS.format(
            modulo=modulo,
            persona=persona.model_dump_json(),
            vector=vector,
        )
        r = self.cliente.generar(  # type: ignore[union-attr]
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=0.6,
            forzar_json=True,
        )
        data = r.json_parseado or json.loads(r.texto)
        return NarrativasNodo(**data).narrativas

    def _verificar_consistencia(
        self,
        persona: PersonaVSP,
        narrativas: dict[str, str],
        vector: dict[str, bool],
    ) -> bool:
        prompt = _PROMPT_CONSISTENCIA.format(
            persona=persona.model_dump_json(),
            narrativas=narrativas,
            vector=vector,
        )
        try:
            r = self.cliente.generar(  # type: ignore[union-attr]
                [Mensaje(rol="sistema", contenido=prompt)],
                temperatura=0.0,
                forzar_json=True,
            )
            data = r.json_parseado or json.loads(r.texto)
            return bool(data.get("consistente", False))
        except (ErrorLLM, json.JSONDecodeError, KeyError):
            return False


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #


def _persona_default() -> PersonaVSP:
    return PersonaVSP(
        edad=30,
        ocupacion="profesional administrativo",
        contexto_familiar="vive solo/a",
        estresor_principal="carga laboral",
        estilo_comunicativo="colaborador",
    )


def _diagnostico_desde_vector(modulo: str, vector: dict[str, bool]) -> str:
    """Heuristica simple: si >=2 criterios cumplidos -> positivo, si 0 -> negativo.

    Esta heuristica es para stubs. El ground truth final debe ser validado por
    el asesor clinico antes de usar en experimentos (ver docs/02 §5.3).
    """
    cumplidos = sum(1 for v in vector.values() if v)
    if cumplidos >= 2:
        return f"{modulo}_positivo"
    if cumplidos == 0:
        return f"{modulo}_negativo"
    return f"{modulo_indefinido(modulo)}"


def modulo_indefinido(modulo: str) -> str:
    return f"{modulo}_parcial"


def _stub_narrativa(nodo_id: str, cumple: bool) -> str:
    sentido = "si" if cumple else "no"
    return (
        f"[stub] Sobre {nodo_id}: el paciente responde que {sentido} se cumple "
        "el criterio. Reemplazar con narrativa realista antes de experimentos."
    )


# Prompts para el generador (extraccion resumida — ajustar con iteracion).
_PROMPT_PERSONA = """Genera una persona ficticia para un paciente virtual
estandarizado (VSP) de tamizaje psiquiatrico del modulo {modulo}.

Responde EXCLUSIVAMENTE en JSON:
{{"edad": int, "ocupacion": str, "contexto_familiar": str,
  "estresor_principal": str, "estilo_comunicativo": "colaborador|evitativo|verborreico"}}

Reglas: edad entre 18 y 99; ocupacion y contexto plausibles; estilo coherente
con el modulo. Sin datos identificables reales."""


_PROMPT_NARRATIVAS = """Genera narrativas en primera persona para un VSP.

Modulo: {modulo}
Persona: {persona}
Vector de criterios (true = cumple, false = no cumple): {vector}

Responde EXCLUSIVAMENTE en JSON con la forma:
{{"narrativas": {{"<id_nodo_1>": "oracion en primera persona...", ...}}}}

Reglas:
- 2-5 oraciones por nodo, en primera persona.
- Para nodos con vector=true: la narrativa debe sugerir que el criterio se cumple.
- Para nodos con vector=false: la narrativa debe sugerir que NO se cumple.
- Sin revelar terminos clinicos ni nombres de nodos al lector."""


_PROMPT_CONSISTENCIA = """Evalua la consistencia global de un VSP.

Persona: {persona}
Narrativas: {narrativas}
Vector de criterios: {vector}

Responde EXCLUSIVAMENTE en JSON:
{{"consistente": true|false, "problemas": ["..."]}}

consistente=true si las narrativas no se contradicen entre si y son coherentes
con la persona. Si hay contradicciones, listalas en problemas (aunque el
resultado general sea consistente)."""