"""Tests para los baselines (Paso 13)."""

from unittest.mock import MagicMock

import pytest

from mini_magi.baselines import (
    BaselineAgenteUnico,
    BaselineDirecto,
    BaselineRAGTextual,
    ResultadoEntrevista,
    SistemaComparable,
)
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import ErrorLLM, RespuestaLLM
from mini_magi.vsp import GeneradorVSP, PerfilVSP


def _cli_mock(textos: list[str]) -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.side_effect = [
        RespuestaLLM(texto=t, json_parseado=None, modelo="m", intentos=1) for t in textos
    ]
    return cli


@pytest.fixture
def vsp_simple() -> PerfilVSP:
    return GeneradorVSP().generar_stub(
        modulo="Episodio_Depresivo_Mayor",
        vector_criterios={"DEP_A1": True, "DEP_A2": False},
    )


@pytest.fixture
def grafo() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


class TestBaselineDirecto:
    def test_es_sistema_comparable(self, grafo):
        b = BaselineDirecto(grafo, _cli_mock(["CONCLUSION: positivo"]))
        assert isinstance(b, SistemaComparable)

    def test_ejecutar_devuelve_resultado(self, grafo, vsp_simple):
        cli = _cli_mock(["Hola, como se ha sentido?", "Bien, gracias.", "CONCLUSION: positivo"])
        b = BaselineDirecto(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert isinstance(r, ResultadoEntrevista)
        assert r.sistema == "directo"
        assert r.diagnostico_predicho == "positivo"
        assert r.vsp_ground_truth == vsp_simple.ground_truth_diagnostico
        assert r.finalizado is True

    def test_sin_cierre_es_indeterminado(self, grafo, vsp_simple):
        cli = _cli_mock(["ok"] * 15)
        b = BaselineDirecto(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert r.diagnostico_predicho == "indeterminado"

    def test_error_llm_no_explota(self, grafo, vsp_simple):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = ErrorLLM("boom")
        b = BaselineDirecto(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert r.finalizado is False
        assert "ERROR" in r.diagnostico_predicho


class TestBaselineRAG:
    def test_es_sistema_comparable(self, grafo):
        b = BaselineRAGTextual(grafo, _cli_mock(["CONCLUSION: negativo"]))
        assert isinstance(b, SistemaComparable)

    def test_fragmentos_por_defecto_desde_grafo(self, grafo):
        b = BaselineRAGTextual(grafo, _cli_mock(["ok"]))
        assert len(b.fragmentos) == len(grafo)
        assert all("Modulo" in f for f in b.fragmentos)

    def test_fragmentos_personalizados(self, grafo):
        b = BaselineRAGTextual(grafo, _cli_mock(["ok"]), embeddings=["texto1", "texto2"])
        assert b.fragmentos == ["texto1", "texto2"]

    def test_ejecutar_devuelve_resultado(self, grafo, vsp_simple):
        cli = _cli_mock(["Pregunta 1", "Respuesta", "CONCLUSION: parcial"])
        b = BaselineRAGTextual(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert r.sistema == "rag_textual"
        assert r.diagnostico_predicho == "parcial"


class TestBaselineAgenteUnico:
    def test_es_sistema_comparable(self, grafo):
        b = BaselineAgenteUnico(grafo, _cli_mock([]))
        assert isinstance(b, SistemaComparable)

    def test_ejecutar_recorre_nodos(self, grafo, vsp_simple):
        # Cada turno del agente unico consume 2 llamadas LLM (decidir + redactar).
        # 4 transiciones en el grafo de depresion = 8 llamadas.
        respuestas = []
        accions = ["CUMPLE", "NO_CUMPLE", "CUMPLE", "CUMPLE"]
        for a in accions:
            respuestas.append(
                RespuestaLLM(
                    texto="",
                    json_parseado={
                        "accion": a,
                        "traza_psycot": "x",
                        "cita_textual_paciente": "y",
                        "turno_espanol": "ok",
                    },
                    modelo="m",
                    intentos=1,
                )
            )
            respuestas.append(
                RespuestaLLM(
                    texto="",
                    json_parseado={"turno_espanol": "Como se ha sentido?"},
                    modelo="m",
                    intentos=1,
                )
            )
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = respuestas
        b = BaselineAgenteUnico(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert r.sistema == "agente_unico"
        assert r.finalizado is True
        assert len(r.nodos_visitados) >= 3
        assert "DEP_A1" in r.nodos_visitados

    def test_diagnostico_basado_en_evidencia(self, grafo, vsp_simple):
        respuestas = []
        for _ in range(4):
            respuestas.append(
                RespuestaLLM(
                    texto="",
                    json_parseado={
                        "accion": "CUMPLE",
                        "traza_psycot": "x",
                        "cita_textual_paciente": "y",
                        "turno_espanol": "ok",
                    },
                    modelo="m",
                    intentos=1,
                )
            )
            respuestas.append(
                RespuestaLLM(
                    texto="",
                    json_parseado={"turno_espanol": "ok"},
                    modelo="m",
                    intentos=1,
                )
            )
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = respuestas
        b = BaselineAgenteUnico(grafo, cli)
        r = b.ejecutar_entrevista_completa(vsp_simple)
        assert r.diagnostico_predicho == "positivo"
