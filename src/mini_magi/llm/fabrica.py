"""Fabrica de clientes LLM segun nombre de proveedor."""

from __future__ import annotations

from .base import ClienteLLM


PROVEEDORES_SOPORTADOS = ("claude", "openai")


def proveedores_disponibles() -> tuple[str, ...]:
    """Lista inmutable de proveedores conocidos por la fabrica."""
    return PROVEEDORES_SOPORTADOS


def crear_cliente(nombre_proveedor: str, **kwargs: object) -> ClienteLLM:
    """Crea un cliente concreto segun el nombre del proveedor.

    Args:
        nombre_proveedor: "claude" o "openai".
        **kwargs: argumentos adicionales para el cliente (p.ej. api_key, model).

    Raises:
        ValueError: si el proveedor no esta soportado.
    """
    nombre = nombre_proveedor.lower().strip()
    if nombre == "claude":
        from .cliente_claude import ClienteClaude

        return ClienteClaude(**kwargs)  # type: ignore[arg-type]
    if nombre == "openai":
        from .cliente_openai import ClienteOpenAI

        return ClienteOpenAI(**kwargs)  # type: ignore[arg-type]
    msg = f"Proveedor no soportado: {nombre_proveedor!r}. Soportados: {PROVEEDORES_SOPORTADOS}"
    raise ValueError(msg)