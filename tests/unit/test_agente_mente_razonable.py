"""Tests para AgenteMenteRazonable (Paso 6)."""

from unittest.mock import MagicMock

import pytest

from mini_magi.agentes.mente_razonable import AgenteMenteRazonable, SalidaRA
from mini_magi.agentes.base import ErrorAgente
from mini_magi.esquemas import AccionRA, Evidencia, NodoConocimiento
from mini_magi.llm import ErrorLLM, Mensaje, RespuestaLLM
from mini_magi.grafo import GrafoConocimiento


def _cliente_mock(json_response: dict | None = None, texto: str = "{}") -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.return_value = RespuestaLLM(
        texto=texto,
        json_parseado=json_response,
        modelo="m",
        intentos=1,
    )
    return cli


@pytest.fixture
def grafo() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


@pytest.fixture
def nodo_a1(grafo) -> NodoConocimiento:
    return grafo.obtener("DEP_A1")


class TestDecidir:
    def test_accion_cumple_valida(self, nodo_a1):
        cli = _cliente_mock(
            json_response={
                "accion": "CUMPLE",
                "traza_psycot": "afecto vacio casi diario -> criterio A1",
                "cita_textual_paciente": "me he sentido vacio casi todos los dias",
            }
        )
        ra = AgenteMenteRazonable(cli)
        out = ra.decidir(nodo_a1, "me he sentido vacio casi todos los dias", [])
        assert isinstance(out, SalidaRA)
        assert out.accion == AccionRA.CUMPLE
        assert out.cita_textual_paciente.startswith("me he sentido")

    @pytest.mark.parametrize(
        "accion_esperada",
        [AccionRA.CUMPLE, AccionRA.NO_CUMPLE, AccionRA.MAS_DETALLE, AccionRA.CONTRADICCION],
    )
    def test_cada_accion_valida(self, nodo_a1, accion_esperada):
        cli = _cliente_mock(
            json_response={
                "accion": accion_esperada.value,
                "traza_psycot": "t",
                "cita_textual_paciente": "",
            }
        )
        ra = AgenteMenteRazonable(cli)
        out = ra.decidir(nodo_a1, "respuesta", [])
        assert out.accion == accion_esperada

    def test_json_fallback_si_parseado_es_none(self, nodo_a1):
        # Caso: el cliente devolvio texto valido pero json_parseado=None
        # (por ejemplo Claude que devuelve ```json ... ``` envuelto).
        cli = _cliente_mock(
            json_response=None,
            texto='{"accion": "NO_CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "nada"}',
        )
        ra = AgenteMenteRazonable(cli)
        out = ra.decidir(nodo_a1, "nada de nada", [])
        assert out.accion == AccionRA.NO_CUMPLE

    def test_error_llm_se_convierte_en_error_agente(self, nodo_a1):
        cli = MagicMock()
        cli.nombre = "mock"
        cli.generar.side_effect = ErrorLLM("API caida")
        ra = AgenteMenteRazonable(cli)
        with pytest.raises(ErrorAgente, match="API caida"):
            ra.decidir(nodo_a1, "x", [])

    def test_json_invalido_es_error_agente(self, nodo_a1):
        cli = _cliente_mock(json_response=None, texto="esto no es json")
        ra = AgenteMenteRazonable(cli)
        with pytest.raises(ErrorAgente):
            ra.decidir(nodo_a1, "x", [])

    def test_json_que_no_valida_esquema_es_error_agente(self, nodo_a1):
        cli = _cliente_mock(
            json_response={"accion": "NO_VALIDA", "traza_psycot": "x", "cita_textual_paciente": ""}
        )
        ra = AgenteMenteRazonable(cli)
        with pytest.raises(ErrorAgente):
            ra.decidir(nodo_a1, "x", [])

    def test_temperatura_pasada_al_cliente(self, nodo_a1):
        cli = _cliente_mock(
            json_response={
                "accion": "CUMPLE",
                "traza_psycot": "x",
                "cita_textual_paciente": "",
            }
        )
        ra = AgenteMenteRazonable(cli, temperatura=0.1)
        ra.decidir(nodo_a1, "x", [])
        assert cli.generar.call_args.kwargs["temperatura"] == 0.1

    def test_forzar_json_true_se_pasa(self, nodo_a1):
        cli = _cliente_mock(
            json_response={
                "accion": "CUMPLE",
                "traza_psycot": "x",
                "cita_textual_paciente": "",
            }
        )
        ra = AgenteMenteRazonable(cli)
        ra.decidir(nodo_a1, "x", [])
        assert cli.generar.call_args.kwargs["forzar_json"] is True


class TestFailSafe:
    def test_salida_failsafe_es_mas_detalle(self):
        s = AgenteMenteRazonable.salida_failsafe()
        assert s.accion == AccionRA.MAS_DETALLE
        assert s.traza_psycot
        assert s.cita_textual_paciente == ""

    def test_salida_failsafe_nunca_es_cumple(self):
        s = AgenteMenteRazonable.salida_failsafe()
        assert s.accion != AccionRA.CUMPLE
        assert s.accion != AccionRA.NO_CUMPLE


class TestPromptTemplate:
    def test_plantilla_se_carga_y_contiene_placeholder_clave(self):
        cli = _cliente_mock()
        ra = AgenteMenteRazonable(cli)
        assert "{criterio}" in ra.plantilla
        assert "{respuesta}" in ra.plantilla
        assert "{evidencia_previa}" in ra.plantilla

    def test_plantilla_personalizada(self):
        custom = "Plantilla custom {criterio} {respuesta}"
        ra = AgenteMenteRazonable(_cliente_mock(), plantilla_prompt=custom)
        assert ra.plantilla == custom