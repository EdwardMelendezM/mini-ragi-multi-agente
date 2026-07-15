"""Tests para AgenteMenteEmpatica (Paso 7) — incluye golden anti-filtracion."""

from unittest.mock import MagicMock

import pytest

from mini_magi.agentes.mente_empatica import (
    TERMINOS_PROHIBIDOS,
    AgenteMenteEmpatica,
)
from mini_magi.agentes.base import ErrorAgente
from mini_magi.esquemas import AccionRA, TurnoDialogo
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import ErrorLLM, Mensaje, RespuestaLLM


def _cliente_mock(texto: str) -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.return_value = RespuestaLLM(
        texto=texto, json_parseado=None, modelo="m", intentos=1
    )
    return cli


@pytest.fixture
def grafo() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


@pytest.fixture
def nodo_a1(grafo):
    return grafo.obtener("DEP_A1")


def _hist(texto: str = "anterior") -> list[TurnoDialogo]:
    return [TurnoDialogo(hablante="participante", texto=texto)]


class TestRedactarTurno:
    def test_turno_basico(self, nodo_a1):
        cli = _cliente_mock("Entiendo, gracias por compartirlo. Podria contarme con que frecuencia?")
        ea = AgenteMenteEmpatica(cli)
        texto = ea.redactar_turno(nodo_a1, AccionRA.MAS_DETALLE, _hist())
        assert "frecuencia" in texto.lower()
        assert not AgenteMenteEmpatica._contiene_termino_prohibido(texto)

    def test_limpia_comillas_alrededor(self, nodo_a1):
        cli = _cliente_mock('"Hola, como se ha sentido?"')
        ea = AgenteMenteEmpatica(cli)
        texto = ea.redactar_turno(nodo_a1, AccionRA.CUMPLE, _hist())
        assert not texto.startswith('"')
        assert not texto.endswith('"')

    def test_error_llm_es_error_agente(self, nodo_a1):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = ErrorLLM("API down")
        ea = AgenteMenteEmpatica(cli)
        with pytest.raises(ErrorAgente):
            ea.redactar_turno(nodo_a1, AccionRA.CUMPLE, _hist())

    def test_texto_vacio_es_error(self, nodo_a1):
        cli = _cliente_mock("   ")
        ea = AgenteMenteEmpatica(cli)
        with pytest.raises(ErrorAgente, match="vacio"):
            ea.redactar_turno(nodo_a1, AccionRA.CUMPLE, _hist())


class TestAntiFiltracionClinica:
    """Doc 03 §3.7 DoD: golden test que verifica que no se filtran terminos clinicos."""

    @pytest.mark.parametrize(
        "forbidden",
        [
            "El criterio A1 no se cumple.",
            "Segun el DSM-5 esto seria importante.",
            "Voy a aplicar el MINI ahora.",
            "Esto es un sintoma de depresion.",
            "El algoritmo detecto algo.",
            "Soy una IA, no puedo diagnosticar.",
        ],
    )
    def test_detecta_cada_termino_prohibido(self, forbidden):
        assert AgenteMenteEmpatica._contiene_termino_prohibido(forbidden)

    def test_texto_natural_no_es_prohibido(self):
        assert not AgenteMenteEmpatica._contiene_termino_prohibido(
            "Entiendo, gracias por contarme. Como se ha sentido esta semana?"
        )

    @pytest.mark.parametrize(
        "forbidden",
        [
            "El criterio A1 no se cumple.",
            "Segun el DSM-5 esto seria importante.",
        ],
    )
    def test_ea_rechaza_texto_con_termino(self, nodo_a1, forbidden):
        cli = _cliente_mock(forbidden)
        ea = AgenteMenteEmpatica(cli)
        with pytest.raises(ErrorAgente, match="termino clinico"):
            ea.redactar_turno(nodo_a1, AccionRA.CUMPLE, _hist())


class TestPromptTemplate:
    def test_plantilla_se_carga_con_placeholders(self):
        ea = AgenteMenteEmpatica(_cliente_mock("ok"))
        assert "{accion}" in ea.plantilla
        assert "{pregunta_base}" in ea.plantilla
        assert "{historial}" in ea.plantilla

    def test_plantilla_personalizada(self):
        ea = AgenteMenteEmpatica(_cliente_mock("ok"), plantilla_prompt="custom {accion}")
        assert ea.plantilla == "custom {accion}"


class TestTerminosProhibidosSet:
    def test_lista_no_vacia(self):
        assert len(TERMINOS_PROHIBIDOS) >= 5