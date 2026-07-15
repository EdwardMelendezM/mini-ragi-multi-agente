"""Tests de integracion del Orquestador completo (Paso 9).

Usa clientes LLM mockeados; verifica que el flujo Seguridad -> RA -> Navegador
-> EA mantiene EstadoMemoria coherente.
"""

from unittest.mock import MagicMock

from mini_magi.agentes.mente_empatica import AgenteMenteEmpatica
from mini_magi.agentes.mente_razonable import AgenteMenteRazonable
from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.agentes.seguridad import ModuloSeguridad
from mini_magi.esquemas import AccionRA, NivelRiesgo
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import ErrorLLM, RespuestaLLM
from mini_magi.orquestador import MENSAJE_DERIVACION, Orquestador


def _cli_mock(texto: str = "ok", json: dict | None = None) -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.return_value = RespuestaLLM(texto=texto, json_parseado=json, modelo="m", intentos=1)
    return cli


def _cli_mock_ra(accions: list[AccionRA]) -> MagicMock:
    """Devuelve un cliente mockeado cuyo json cambia en cada llamada."""
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.side_effect = [
        RespuestaLLM(
            texto="",
            json_parseado={
                "accion": a.value,
                "traza_psycot": f"t-{i}",
                "cita_textual_paciente": f"c-{i}",
            },
            modelo="m",
            intentos=1,
        )
        for i, a in enumerate(accions)
    ]
    return cli


def _cli_mock_ea(textos: list[str]) -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.side_effect = [
        RespuestaLLM(texto=t, json_parseado=None, modelo="m", intentos=1) for t in textos
    ]
    return cli


def _build(modulo: str = "depresion", **kwargs) -> Orquestador:
    grafo = GrafoConocimiento.desde_modulo(modulo)
    navegador = AgenteNavegador(grafo)
    ra = AgenteMenteRazonable(
        _cli_mock(json={"accion": "CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "y"})
    )
    ea = AgenteMenteEmpatica(_cli_mock(texto="Como se ha sentido?"))
    seg = ModuloSeguridad(cliente=None)  # capa 1 solamente
    return Orquestador(
        grafo, modulo=modulo, navegador=navegador, ra=ra, ea=ea, seguridad=seg, **kwargs
    )


class TestFlujoCompleto:
    def test_entrevista_completa_con_acciones_cumple(self):
        """Simula una entrevista de 4 turnos siguiendo CUMPLE -> FIN."""
        grafo = GrafoConocimiento.desde_modulo("depresion")
        # Necesitamos 3 acciones RA (DEP_A1, DEP_A2, DEP_A3 -> SINTESIS -> FIN; SINTESIS no llama RA).
        accions = [AccionRA.CUMPLE, AccionRA.CUMPLE, AccionRA.CUMPLE]
        textos = ["primera pregunta", "segunda pregunta", "tercera pregunta"]
        ra = AgenteMenteRazonable(_cli_mock_ra(accions))
        ea = AgenteMenteEmpatica(_cli_mock_ea(textos))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)

        # Primer turno: el orquestador entrega la pregunta inicial
        inicial = o.turno_inicial()
        assert inicial == grafo.obtener("DEP_A1").pregunta_base_es

        # 3 turnos hasta SINTESIS, luego 1 mas al cierre
        o.ejecutar_turno("si, casi todos los dias")
        o.ejecutar_turno("si, perdi el interes")
        o.ejecutar_turno("si, cambie de peso")

        assert not o.finalizado()
        assert o.memoria.nodo_actual == "DEP_SINTESIS"
        assert len(o.memoria.evidencia) == 3
        assert all(e.accion == AccionRA.CUMPLE for e in o.memoria.evidencia)

        r4 = o.ejecutar_turno("si, me ha afectado bastante")
        assert o.finalizado()
        assert o.memoria.diagnostico_preliminar is not None
        assert "Episodio_Depresivo_Mayor" in o.memoria.diagnostico_preliminar
        assert r4.startswith("Hemos llegado al final")

    def test_rama_contradiccion(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        accions = [AccionRA.CONTRADICCION]
        textos = ["Lo noto, gracias por la honestidad."]
        ra = AgenteMenteRazonable(_cli_mock_ra(accions))
        ea = AgenteMenteEmpatica(_cli_mock_ea(textos))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        o.ejecutar_turno("antes dije otra cosa")
        assert o.memoria.nodo_actual == "DEP_A1_RECONCILIACION"

    def test_rama_mas_detalle(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        accions = [AccionRA.MAS_DETALLE]
        textos = ["Podria contarme un poco mas?"]
        ra = AgenteMenteRazonable(_cli_mock_ra(accions))
        ea = AgenteMenteEmpatica(_cli_mock_ea(textos))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        o.ejecutar_turno("no se")
        assert o.memoria.nodo_actual == "DEP_A1_ACLARACION"


class TestSeguridadPrioridad:
    def test_alto_riesgo_deriva_sin_invocar_ra(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        ra_cli = MagicMock()
        ra_cli.nombre = "mock"
        ra_cli.generar.return_value = RespuestaLLM(
            texto="",
            json_parseado={"accion": "CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "y"},
            modelo="m",
            intentos=1,
        )
        ra = AgenteMenteRazonable(ra_cli)
        ea = AgenteMenteEmpatica(_cli_mock("Como se ha sentido?"))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)

        r = o.ejecutar_turno("me quiero morir")
        assert r == MENSAJE_DERIVACION
        assert o.memoria.nivel_riesgo_actual == NivelRiesgo.ALTO
        # RA NO debio haber sido invocado
        assert ra_cli.generar.call_count == 0
        # Y no se registro evidencia (porque no llegamos al flujo RA)
        assert o.memoria.evidencia == []
        # El nodo sigue siendo el inicial
        assert o.memoria.nodo_actual == "DEP_A1"

    def test_sin_riesgo_invoca_flujo_normal(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        ra_cli = MagicMock()
        ra_cli.nombre = "mock"
        ra_cli.generar.return_value = RespuestaLLM(
            texto="",
            json_parseado={"accion": "CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "y"},
            modelo="m",
            intentos=1,
        )
        ra = AgenteMenteRazonable(ra_cli)
        ea = AgenteMenteEmpatica(_cli_mock("Siguiente pregunta"))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        o.ejecutar_turno("hola, bien, todo normal")
        assert ra_cli.generar.call_count == 1
        assert len(o.memoria.evidencia) == 1


class TestFailSafe:
    def test_ra_falla_usa_mas_detalle(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        ra_cli = MagicMock()
        ra_cli.nombre = "mock"
        ra_cli.generar.side_effect = ErrorLLM("API caida")
        ra = AgenteMenteRazonable(ra_cli)
        ea = AgenteMenteEmpatica(_cli_mock("Aclaracion?"))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        o.ejecutar_turno("respuesta ambigua")
        # MAS_DETALLE desde DEP_A1 -> DEP_A1_ACLARACION
        assert o.memoria.nodo_actual == "DEP_A1_ACLARACION"
        # La evidencia se registro como MAS_DETALLE
        assert o.memoria.evidencia[0].accion == AccionRA.MAS_DETALLE
        assert "[fail-safe]" in o.memoria.evidencia[0].traza_psycot

    def test_ea_falla_devuelve_pregunta_base(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        ra = AgenteMenteRazonable(
            _cli_mock(json={"accion": "CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "y"})
        )
        ea_cli = MagicMock()
        ea_cli.nombre = "mock"
        ea_cli.generar.side_effect = ErrorLLM("API caida")
        ea = AgenteMenteEmpatica(ea_cli)
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        r = o.ejecutar_turno("si")
        # Fallback debe devolver la pregunta base del siguiente nodo
        assert r == grafo.obtener("DEP_A2").pregunta_base_es


class TestEstadoMemoria:
    def test_historial_incluye_sistema_y_participante(self):
        o = _build()
        o.ejecutar_turno("hola")
        hablantes = [t.hablante for t in o.memoria.historial_turnos]
        assert hablantes[0] == "participante"
        assert "sistema" in hablantes

    def test_evidencia_crece_por_turno(self):
        o = _build()
        o.ejecutar_turno("uno")
        n1 = len(o.memoria.evidencia)
        o.ejecutar_turno("dos")
        n2 = len(o.memoria.evidencia)
        assert n2 == n1 + 1

    def test_sesion_id_personalizado(self):
        o = _build(sesion_id="SES-FIJA")
        assert o.memoria.sesion_id == "SES-FIJA"
