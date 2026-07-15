"""Configuracion central via pydantic-settings + .env."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    """Configuracion del sistema. Carga desde .env si existe."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MINI_MAGI_",
        extra="ignore",
    )

    ra_provider: str = Field(default="claude")
    ea_provider: str = Field(default="claude")
    ra_temperatura: float = Field(default=0.2)
    ea_temperatura: float = Field(default=0.6)
    navegador_temperatura: float = Field(default=0.0)
    seguridad_temperatura: float = Field(default=0.0)

    directorio_grafos: Path = Field(default=Path("src/mini_magi/grafo/datos"))
    directorio_salidas: Path = Field(default=Path("sesiones"))


def cargar_configuracion() -> Configuracion:
    """Lee configuracion del entorno (.env + variables de shell)."""
    return Configuracion()
