"""Tests para RegistroSesion (Paso 11)."""

from pathlib import Path

import pytest

from mini_magi.esquemas import (
    AccionRA,
    EstadoMemoria,
    Evidencia,
    NivelRiesgo,
    TurnoDialogo,
)
from mini_magi.persistencia import RegistroSesion


@pytest.fixture
def tmp_jsonl(tmp_path: Path) -> Path:
    return tmp_path / "sesiones" / "ses_001.jsonl"


class TestEscritura:
    def test_header_se_crea_al_iniciar(self, tmp_jsonl):
        RegistroSesion(tmp_jsonl, sesion_id="SES-1")
        contenido = tmp_jsonl.read_text(encoding="utf-8").strip()
        assert '"tipo": "header"' in contenido
        assert '"sesion_id": "SES-1"' in contenido

    def test_turno_evidencia_cierre_se_escriben(self, tmp_jsonl):
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-2")
        r.guardar_turno(TurnoDialogo(hablante="participante", texto="hola"))
        r.guardar_turno(TurnoDialogo(hablante="sistema", texto="como estas"))
        r.guardar_evidencia(
            Evidencia(
                nodo="DEP_A1",
                criterio="A1",
                cita_textual_paciente="x",
                accion=AccionRA.CUMPLE,
                traza_psycot="t",
            )
        )
        r.guardar_escalamiento(NivelRiesgo.ALTO.value, "me quiero morir")
        m = EstadoMemoria(
            sesion_id="SES-2",
            modulo_activo="DEP",
            nodo_actual="FIN",
            diagnostico_preliminar="ok",
        )
        r.guardar_cierre(m)

        contenido = tmp_jsonl.read_text(encoding="utf-8")
        assert contenido.count('"tipo": "turno"') == 2
        assert '"evidencia"' in contenido
        assert '"escalamiento_riesgo"' in contenido
        assert '"cierre"' in contenido


class TestLectura:
    def test_reconstruir_historial(self, tmp_jsonl):
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-3")
        r.guardar_turno(TurnoDialogo(hablante="participante", texto="hola"))
        r.guardar_turno(TurnoDialogo(hablante="sistema", texto="como estas"))
        r.guardar_turno(TurnoDialogo(hablante="participante", texto="bien"))
        hist = RegistroSesion.reconstruir_historial(tmp_jsonl)
        assert len(hist) == 3
        assert [t.hablante for t in hist] == ["participante", "sistema", "participante"]

    def test_reconstruir_evidencia(self, tmp_jsonl):
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-4")
        r.guardar_evidencia(
            Evidencia(
                nodo="DEP_A1",
                criterio="A1",
                cita_textual_paciente="x",
                accion=AccionRA.CUMPLE,
                traza_psycot="t",
            )
        )
        evs = RegistroSesion.reconstruir_evidencia(tmp_jsonl)
        assert len(evs) == 1
        assert evs[0].nodo == "DEP_A1"

    def test_reconstruir_memoria(self, tmp_jsonl):
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-5")
        m = EstadoMemoria(
            sesion_id="SES-5",
            modulo_activo="Episodio_Depresivo_Mayor",
            nodo_actual="FIN",
            nivel_riesgo_actual=NivelRiesgo.MEDIO,
            diagnostico_preliminar="sintesis",
        )
        r.guardar_cierre(m)
        rebuilt = RegistroSesion.reconstruir_memoria(tmp_jsonl)
        assert rebuilt is not None
        assert rebuilt.sesion_id == "SES-5"
        assert rebuilt.modulo_activo == "Episodio_Depresivo_Mayor"
        assert rebuilt.nivel_riesgo_actual == NivelRiesgo.MEDIO
        assert rebuilt.diagnostico_preliminar == "sintesis"

    def test_sin_cierre_devuelve_none(self, tmp_jsonl):
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-6")
        r.guardar_turno(TurnoDialogo(hablante="participante", texto="hola"))
        assert RegistroSesion.reconstruir_memoria(tmp_jsonl) is None

    def test_archivo_inexistente(self, tmp_path):
        assert list(RegistroSesion.cargar(tmp_path / "no.jsonl")) == []

    def test_lectura_full_dado_solo_archivo(self, tmp_jsonl):
        """Doc 03 DoD: dado un sesion_id, reconstruible desde archivo."""
        r = RegistroSesion(tmp_jsonl, sesion_id="SES-FULL")
        r.guardar_turno(TurnoDialogo(hablante="participante", texto="hola"))
        r.guardar_turno(TurnoDialogo(hablante="sistema", texto="bienvenido"))
        r.guardar_evidencia(
            Evidencia(
                nodo="X",
                criterio="X",
                cita_textual_paciente="",
                accion=AccionRA.CUMPLE,
                traza_psycot="t",
            )
        )
        m = EstadoMemoria(sesion_id="SES-FULL", modulo_activo="M", nodo_actual="FIN")
        r.guardar_cierre(m)

        # Lectura
        registros = list(RegistroSesion.cargar(tmp_jsonl))
        tipos = [reg["tipo"] for reg in registros]
        assert tipos == ["header", "turno", "turno", "evidencia", "cierre"]

        # Reconstruccion por separado
        hist = RegistroSesion.reconstruir_historial(tmp_jsonl)
        evs = RegistroSesion.reconstruir_evidencia(tmp_jsonl)
        mem = RegistroSesion.reconstruir_memoria(tmp_jsonl)
        assert len(hist) == 2
        assert len(evs) == 1
        assert mem is not None
        assert mem.sesion_id == "SES-FULL"
