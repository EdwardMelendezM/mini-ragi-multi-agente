"""Tests para GeneradorVSP (Paso 12)."""

from unittest.mock import MagicMock

import pytest

from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import ErrorLLM, RespuestaLLM
from mini_magi.vsp import GeneradorVSP, PerfilVSP, PersonaVSP


class TestGeneradorStub:
    def test_genera_perfil_basico(self):
        gen = GeneradorVSP()
        vsp = gen.generar_stub(
            modulo="Episodio_Depresivo_Mayor",
            vector_criterios={"DEP_A1": True, "DEP_A2": False, "DEP_A3": True},
        )
        assert isinstance(vsp, PerfilVSP)
        assert vsp.modulo == "Episodio_Depresivo_Mayor"
        assert len(vsp.narrativas_por_nodo) == 3
        assert all("[stub]" in v for v in vsp.narrativas_por_nodo.values())
        assert vsp.ground_truth_diagnostico == "Episodio_Depresivo_Mayor_positivo"
        assert vsp.consistencia_verificada is False

    def test_vector_vacio_es_negativo(self):
        vsp = GeneradorVSP().generar_stub("MOD", {})
        assert "negativo" in vsp.ground_truth_diagnostico

    def test_un_criterio_es_parcial(self):
        vsp = GeneradorVSP().generar_stub("MOD", {"A": True})
        assert "parcial" in vsp.ground_truth_diagnostico

    def test_persona_personalizada(self):
        gen = GeneradorVSP()
        persona = PersonaVSP(
            edad=42,
            ocupacion="docente",
            contexto_familiar="casado/a con dos hijos",
            estresor_principal="burnout laboral",
            estilo_comunicativo="evitativo",
        )
        vsp = gen.generar_stub("MOD", {"A": True}, seed_persona=persona)
        assert vsp.persona.edad == 42
        assert vsp.persona.estilo_comunicativo == "evitativo"


class TestGeneradorLLM:
    def test_generar_sin_cliente_falla(self):
        gen = GeneradorVSP()
        grafo = GrafoConocimiento.desde_modulo("depresion")
        with pytest.raises(ErrorLLM):
            gen.generar(grafo, "depresion", {"DEP_A1": True})

    def test_generar_con_mock(self):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = [
            # persona
            RespuestaLLM(
                texto="",
                json_parseado={
                    "edad": 35,
                    "ocupacion": "ingeniero",
                    "contexto_familiar": "vive con pareja",
                    "estresor_principal": "carga laboral",
                    "estilo_comunicativo": "colaborador",
                },
                modelo="m",
                intentos=1,
            ),
            # narrativas
            RespuestaLLM(
                texto="",
                json_parseado={
                    "narrativas": {
                        "DEP_A1": "me he sentido muy triste ultimamente",
                        "DEP_A2": "no perdi el interes del todo",
                    }
                },
                modelo="m",
                intentos=1,
            ),
            # consistencia
            RespuestaLLM(
                texto="",
                json_parseado={"consistente": True, "problemas": []},
                modelo="m",
                intentos=1,
            ),
        ]
        gen = GeneradorVSP(cliente=cli)
        grafo = GrafoConocimiento.desde_modulo("depresion")
        vsp = gen.generar(grafo, "depresion", {"DEP_A1": True, "DEP_A2": False})
        assert vsp.persona.edad == 35
        assert "DEP_A1" in vsp.narrativas_por_nodo
        assert vsp.consistencia_verificada is True

    def test_consistencia_inconsistente_devuelve_false(self):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = [
            RespuestaLLM(
                texto="",
                json_parseado={
                    "edad": 50,
                    "ocupacion": "x",
                    "contexto_familiar": "x",
                    "estresor_principal": "x",
                    "estilo_comunicativo": "colaborador",
                },
                modelo="m",
                intentos=1,
            ),
            RespuestaLLM(
                texto="",
                json_parseado={"narrativas": {"A": "narrativa"}},
                modelo="m",
                intentos=1,
            ),
            RespuestaLLM(
                texto="",
                json_parseado={"consistente": False, "problemas": ["contradiccion"]},
                modelo="m",
                intentos=1,
            ),
        ]
        gen = GeneradorVSP(cliente=cli)
        grafo = GrafoConocimiento.desde_modulo("depresion")
        vsp = gen.generar(grafo, "depresion", {"DEP_A1": True})
        assert vsp.consistencia_verificada is False

    def test_consistencia_llm_caido_devuelve_false_sin_explotar(self):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = [
            RespuestaLLM(
                texto="",
                json_parseado={
                    "edad": 30,
                    "ocupacion": "x",
                    "contexto_familiar": "x",
                    "estresor_principal": "x",
                    "estilo_comunicativo": "colaborador",
                },
                modelo="m",
                intentos=1,
            ),
            RespuestaLLM(
                texto="",
                json_parseado={"narrativas": {"A": "x"}},
                modelo="m",
                intentos=1,
            ),
            ErrorLLM("API caida en consistencia"),
        ]
        gen = GeneradorVSP(cliente=cli)
        grafo = GrafoConocimiento.desde_modulo("depresion")
        vsp = gen.generar(grafo, "depresion", {"DEP_A1": True})
        assert vsp.consistencia_verificada is False
