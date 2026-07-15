"""Tests para los esquemas Pydantic v2 (Paso 1)."""

from datetime import datetime

import pytest
from pydantic import ValidationError

from mini_magi.esquemas import (
    AccionRA,
    CalificadorTemporal,
    EstadoMemoria,
    Evidencia,
    NivelRiesgo,
    NodoConocimiento,
    Transiciones,
    TurnoDialogo,
)

# --------------------------------------------------------------------------- #
# Fixtures                                                                    #
# --------------------------------------------------------------------------- #

NODO_DEP_A1_VALIDO = {
    "id": "DEP_A1",
    "modulo": "Episodio_Depresivo_Mayor",
    "criterio_dsm5": "A1",
    "descripcion_clinica": "Estado de animo depresivo la mayor parte del dia, casi todos los dias.",
    "pregunta_base_es": (
        "En las ultimas dos semanas, se ha sentido triste, vacio o sin esperanza "
        "la mayoria de los dias?"
    ),
    "pregunta_aclaratoria_es": (
        "Con que frecuencia dirias que sientes esto: todos los dias, casi todos, "
        "o solo algunos dias?"
    ),
    "calificador_temporal": {"duracion_minima_dias": 14, "frecuencia_requerida": "casi_diaria"},
    "criterios_exclusion": ["uso_de_sustancias", "condicion_medica_general"],
    "transiciones": {
        "CUMPLE": "DEP_A2",
        "NO_CUMPLE": "DEP_A2",
        "MAS_DETALLE": "DEP_A1_ACLARACION",
        "CONTRADICCION": "DEP_A1_RECONCILIACION",
    },
}


# --------------------------------------------------------------------------- #
# acciones.py                                                                 #
# --------------------------------------------------------------------------- #


class TestAccionRA:
    def test_valores(self):
        assert AccionRA.CUMPLE == "CUMPLE"
        assert AccionRA.NO_CUMPLE == "NO_CUMPLE"
        assert AccionRA.MAS_DETALLE == "MAS_DETALLE"
        assert AccionRA.CONTRADICCION == "CONTRADICCION"

    def test_es_str_enum(self):
        # StrEnum permite comparar con strings directamente
        assert AccionRA.CUMPLE == "CUMPLE"


class TestNivelRiesgo:
    def test_valores(self):
        assert {n.value for n in NivelRiesgo} == {"ninguno", "medio", "alto"}


# --------------------------------------------------------------------------- #
# grafo.py                                                                    #
# --------------------------------------------------------------------------- #


class TestNodoConocimiento:
    def test_nodo_valido(self):
        nodo = NodoConocimiento(**NODO_DEP_A1_VALIDO)
        assert nodo.id == "DEP_A1"
        assert nodo.criterio_dsm5 == "A1"
        assert nodo.calificador_temporal.duracion_minima_dias == 14
        assert "uso_de_sustancias" in nodo.criterios_exclusion

    def test_nodo_rechaza_transiciones_incompletas(self):
        malas = {**NODO_DEP_A1_VALIDO, "transiciones": {"CUMPLE": "DEP_A2"}}
        with pytest.raises(ValidationError):
            NodoConocimiento(**malas)

    def test_nodo_rechaza_calificador_negativo(self):
        malas = {
            **NODO_DEP_A1_VALIDO,
            "calificador_temporal": {
                "duracion_minima_dias": -1,
                "frecuencia_requerida": "casi_diaria",
            },
        }
        with pytest.raises(ValidationError):
            NodoConocimiento(**malas)

    def test_nodo_rechaza_campos_extra(self):
        malas = {**NODO_DEP_A1_VALIDO, "campo_raro": 123}
        with pytest.raises(ValidationError):
            NodoConocimiento(**malas)


class TestTransiciones:
    def test_model_dump_coincide_con_acciones(self):
        t = Transiciones(CUMPLE="a", NO_CUMPLE="b", MAS_DETALLE="c", CONTRADICCION="d")
        dump = t.model_dump()
        assert set(dump.keys()) == {a.value for a in AccionRA}


class TestCalificadorTemporal:
    def test_requiere_duracion_no_negativa(self):
        with pytest.raises(ValidationError):
            CalificadorTemporal(duracion_minima_dias=-5, frecuencia_requerida="diaria")


# --------------------------------------------------------------------------- #
# memoria.py                                                                  #
# --------------------------------------------------------------------------- #


class TestEvidencia:
    def test_crea_con_defaults(self):
        ev = Evidencia(
            nodo="DEP_A1",
            criterio="A1",
            cita_textual_paciente="me siento vacio",
            accion=AccionRA.CUMPLE,
            traza_psycot="afecto vacio casi diario -> criterio A1",
        )
        assert isinstance(ev.timestamp, datetime)

    def test_accion_invalida_rechazada(self):
        with pytest.raises(ValidationError):
            Evidencia(
                nodo="DEP_A1",
                criterio="A1",
                cita_textual_paciente="x",
                accion="NO_VALIDA",  # type: ignore[arg-type]
                traza_psycot="x",
            )


class TestTurnoDialogo:
    def test_basico(self):
        t = TurnoDialogo(hablante="participante", texto="hola")
        assert t.hablante == "participante"


class TestEstadoMemoria:
    def test_defaults(self):
        m = EstadoMemoria(sesion_id="abc", modulo_activo="DEP", nodo_actual="DEP_A1")
        assert m.evidencia == []
        assert m.nivel_riesgo_actual == NivelRiesgo.NINGUNO
        assert m.historial_turnos == []
        assert m.diagnostico_preliminar is None

    def test_serializa_a_json(self):
        m = EstadoMemoria(sesion_id="s1", modulo_activo="DEP", nodo_actual="DEP_A1")
        m.evidencia.append(
            Evidencia(
                nodo="DEP_A1",
                criterio="A1",
                cita_textual_paciente="x",
                accion=AccionRA.CUMPLE,
                traza_psycot="x",
            )
        )
        data = m.model_dump_json()
        assert "DEP_A1" in data
        assert "CUMPLE" in data
