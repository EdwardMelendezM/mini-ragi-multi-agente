"""Registro de sesiones en JSONL append-only (Paso 11).

Doc 03 DoD: dado un sesion_id, se debe poder reconstruir el 100% del dialogo,
la evidencia y el diagnostico final leyendo unicamente el archivo JSONL.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

from ..esquemas import EstadoMemoria, Evidencia, TurnoDialogo

TIPO_TURNO = "turno"
TIPO_RIESGO = "escalamiento_riesgo"
TIPO_CIERRE = "cierre"


class RegistroSesion:
    """Append-only JSONL writer con capacidad de relectura."""

    def __init__(self, ruta_salida: Path, sesion_id: str) -> None:
        self.ruta = Path(ruta_salida)
        self.sesion_id = sesion_id
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        # Header minimo para identificar la sesion.
        if not self.ruta.exists():
            self._escribir({"tipo": "header", "sesion_id": sesion_id})

    # --------------------------------------------------------------------- #
    # Escritura                                                             #
    # --------------------------------------------------------------------- #

    def guardar_turno(self, turno: TurnoDialogo) -> None:
        self._escribir(
            {
                "tipo": TIPO_TURNO,
                "sesion_id": self.sesion_id,
                "turno": turno.model_dump(mode="json"),
            }
        )

    def guardar_escalamiento(self, nivel: str, texto: str) -> None:
        self._escribir(
            {
                "tipo": TIPO_RIESGO,
                "sesion_id": self.sesion_id,
                "nivel": nivel,
                "texto": texto,
            }
        )

    def guardar_evidencia(self, evidencia: Evidencia) -> None:
        self._escribir(
            {
                "tipo": "evidencia",
                "sesion_id": self.sesion_id,
                "evidencia": evidencia.model_dump(mode="json"),
            }
        )

    def guardar_cierre(self, memoria: EstadoMemoria) -> None:
        self._escribir(
            {
                "tipo": TIPO_CIERRE,
                "sesion_id": self.sesion_id,
                "estado": memoria.model_dump(mode="json"),
            }
        )

    def _escribir(self, registro: dict) -> None:
        with self.ruta.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")

    # --------------------------------------------------------------------- #
    # Lectura                                                               #
    # --------------------------------------------------------------------- #

    @staticmethod
    def cargar(ruta: Path) -> Iterator[dict]:
        """Lee todos los registros de un archivo JSONL."""
        ruta = Path(ruta)
        if not ruta.exists():
            return iter([])
        with ruta.open("r", encoding="utf-8") as fh:
            for linea in fh:
                linea = linea.strip()
                if not linea:
                    continue
                yield json.loads(linea)

    @classmethod
    def reconstruir_memoria(cls, ruta: Path) -> EstadoMemoria | None:
        """Reconstruye un EstadoMemoria a partir del archivo JSONL.

        Returns None si no se encuentra un registro de cierre (sesion no finalizada).
        """
        ultimo_cierre: EstadoMemoria | None = None
        for registro in cls.cargar(ruta):
            if registro.get("tipo") == TIPO_CIERRE:
                data = registro["estado"]
                # Pydantic acepta dict con strings para datetime si le pasamos model_validate.
                ultimo_cierre = EstadoMemoria.model_validate(data)
        return ultimo_cierre

    @classmethod
    def reconstruir_historial(cls, ruta: Path) -> list[TurnoDialogo]:
        """Reconstruye solo el historial de turnos (util para eval)."""
        resultado: list[TurnoDialogo] = []
        for registro in cls.cargar(ruta):
            if registro.get("tipo") == TIPO_TURNO:
                resultado.append(TurnoDialogo.model_validate(registro["turno"]))
        return resultado

    @classmethod
    def reconstruir_evidencia(cls, ruta: Path) -> list[Evidencia]:
        resultado: list[Evidencia] = []
        for registro in cls.cargar(ruta):
            if registro.get("tipo") == "evidencia":
                resultado.append(Evidencia.model_validate(registro["evidencia"]))
        return resultado
