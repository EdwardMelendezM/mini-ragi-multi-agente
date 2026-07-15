"""Abstraccion multi-proveedor de LLM (Claude + OpenAI)."""

from .base import ClienteLLM, ErrorLLM, Mensaje, RespuestaLLM
from .fabrica import crear_cliente, proveedores_disponibles

__all__ = [
    "ClienteLLM",
    "ErrorLLM",
    "Mensaje",
    "RespuestaLLM",
    "crear_cliente",
    "proveedores_disponibles",
]
