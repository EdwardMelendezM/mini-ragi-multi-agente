"""Cliente Anthropic (Claude) — implementa el Protocol ClienteLLM."""

from __future__ import annotations

import json
import os
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .base import ClienteLLM, ErrorLLM, Mensaje, RespuestaLLM


_RETRYABLE = (TimeoutError, ConnectionError, OSError)


class ClienteClaude:
    """Adaptador del SDK de Anthropic al contrato ClienteLLM.

    Carga la API key de la variable de entorno ANTHROPIC_API_KEY si no se
    pasa explicitamente. Usa la Responses API con reintentos exponenciales.
    """

    nombre = "claude"

    def __init__(
        self,
        api_key: str | None = None,
        modelo: str | None = None,
        cliente_sdk: Any = None,
    ) -> None:
        if cliente_sdk is not None:
            self._cliente = cliente_sdk
        else:
            from anthropic import Anthropic

            key = api_key or os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                msg = (
                    "ClienteClaude requiere ANTHROPIC_API_KEY en el entorno "
                    "o el argumento api_key."
                )
                raise ErrorLLM(msg)
            self._cliente = Anthropic(api_key=key)
        self.modelo = modelo or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    @retry(
        retry=retry_if_exception_type(_RETRYABLE),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        reraise=True,
    )
    def generar(
        self,
        mensajes: list[Mensaje],
        *,
        temperatura: float = 0.3,
        forzar_json: bool = False,
        max_tokens: int | None = None,
    ) -> RespuestaLLM:
        if not mensajes:
            raise ErrorLLM("ClienteClaude.generar requiere al menos un mensaje")

        # Anthropic separa el system prompt del flujo de mensajes.
        system_parts: list[str] = []
        chat: list[dict[str, str]] = []
        for m in mensajes:
            if m.rol == "sistema":
                system_parts.append(m.contenido)
            elif m.rol in ("usuario", "asistente"):
                chat.append({"role": m.rol, "content": m.contenido})
            else:
                raise ErrorLLM(f"Rol de mensaje no soportado: {m.rol!r}")

        if not chat:
            raise ErrorLLM("ClienteClaude requiere al menos un mensaje de usuario/asistente")

        kwargs: dict[str, Any] = {
            "model": self.modelo,
            "max_tokens": max_tokens or 1024,
            "temperature": max(0.0, min(1.0, temperatura)),
            "messages": chat,
        }
        if system_parts:
            kwargs["system"] = "\n\n".join(system_parts)
        if forzar_json:
            # Anthropic no tiene un modo JSON forzado nativo en todas las versiones;
            # pedimos JSON en el system prompt y luego intentamos parsear.
            kwargs["system"] = (
                (kwargs.get("system", "") + "\n\n" if kwargs.get("system") else "")
                + "Responde EXCLUSIVAMENTE en JSON valido. Sin texto fuera del JSON."
            )

        try:
            response = self._cliente.messages.create(**kwargs)
        except Exception as exc:
            if isinstance(exc, _RETRYABLE):
                raise
            raise ErrorLLM(str(exc)) from exc

        texto = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        ).strip()
        if not texto:
            raise ErrorLLM("ClienteClaude recibio respuesta sin bloques de texto")

        json_parseado: dict | None = None
        if forzar_json:
            try:
                json_parseado = json.loads(texto)
            except json.JSONDecodeError:
                # Extraccion tolerante: a veces el modelo envuelve en ```json ... ```
                cleaned = texto.strip().strip("`").removeprefix("json").strip()
                json_parseado = json.loads(cleaned)

        return RespuestaLLM(
            texto=texto,
            json_parseado=json_parseado,
            modelo=self.modelo,
            intentos=1,
        )