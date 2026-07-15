"""Smoke test con LLM real (Paso 10 DoD).

Marcado @pytest.mark.integration: NO corre en CI normal.
Ejecutar manualmente con:
    pytest tests/integration -q --run-integration
Requiere ANTHROPIC_API_KEY y/u OPENAI_API_KEY en el entorno.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

from mini_magi.agentes.mente_empatica import AgenteMenteEmpatica
from mini_magi.agentes.mente_razonable import AgenteMenteRazonable
from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.agentes.seguridad import ModuloSeguridad
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import crear_cliente
from mini_magi.orquestador import Orquestador

pytestmark = pytest.mark.integration


@pytest.fixture
def require_anthropic():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        pytest.skip("ANTHROPIC_API_KEY no configurada")


@pytest.fixture
def require_openai():
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY no configurada")


def test_smoke_claude_real(require_anthropic):
    """Una llamada real a Claude para verificar cableado basico."""
    cli = crear_cliente("claude")
    r = cli.generar(
        [
            MagicMock(rol="sistema", contenido="Responde solo con la palabra 'ok'."),
            MagicMock(rol="usuario", contenido="hola"),
        ],
        temperatura=0.0,
        max_tokens=10,
    )
    assert r.texto.strip()
    assert r.modelo


def test_smoke_entrevista_completa_con_claude(require_anthropic):
    """Ejecuta una mini-entrevista de 2 turnos con Claude real."""
    grafo = GrafoConocimiento.desde_modulo("depresion")
    cli = crear_cliente("claude")
    nav = AgenteNavegador(grafo)
    ra = AgenteMenteRazonable(cli)
    ea = AgenteMenteEmpatica(cli)
    seg = ModuloSeguridad(cliente=cli)
    o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
    # 2 turnos y verificamos que no explota.
    r1 = o.ejecutar_turno("si, me he sentido muy triste casi todos los dias")
    assert r1
    assert o.memoria.evidencia
    r2 = o.ejecutar_turno("si, perdi interes en mis hobbies")
    assert r2


def test_smoke_openai_si_disponible(require_openai):
    """Mismo smoke test pero con OpenAI."""
    cli = crear_cliente("openai")
    r = cli.generar(
        [
            MagicMock(rol="sistema", contenido="Respond only with the word 'ok'."),
            MagicMock(rol="usuario", contenido="hi"),
        ],
        temperatura=0.0,
        max_tokens=10,
    )
    assert r.texto.strip()
