"""Cliente OpenAI (GPT) — implementa el Protocol ClienteLLM."""

from __future__ import annotations

import json
import os
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .base import ClienteLLM, ErrorLLM, Mensaje, RespuestaLLM


_RETRYABLE = (TimeoutError, ConnectionError, OSError)


class ClienteOpenAI:
    """Adaptador del SDK de OpenAI al contrato ClienteLLM."""

    nombre = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        modelo: str | None = None,
        cliente_sdk: Any = None,
    ) -> None:
        if cliente_sdk is not None:
            self._cliente = cliente_sdk
        else:
            from openai import OpenAI

            key = api_key or os.environ.get("OPENAI_API_KEY")
            if not key:
                msg = (
                    "ClienteOpenAI requiere OPENAI_API_KEY en el entorno "
                    "o el argumento api_key."
                )
                raise ErrorLLM(msg)
            self._cliente = OpenAI(api_key=key)
        self.modelo = modelo or os.environ.get("OPENAI_MODEL", "gpt-4o-2024-08-06")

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
            raise ErrorLLM("ClienteOpenAI.generar requiere al menos un mensaje")

        chat: list[dict[str, str]] = []
        for m in mensajes:
            if m.rol not in ("sistema", "usuario", "asistente"):
                raise ErrorLLM(f"Rol de mensaje no soportado: {m.rol!r}")
            chat.append({"role": m.rol, "content": m.contenido})

        kwargs: dict[str, Any] = {
            "model": self.modelo,
            "messages": chat,
            "temperature": max(0.0, min(1.0, temperatura)),
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if forzar_json:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = self._cliente.chat.completions.create(**kwargs)
        except Exception as exc:
            if isinstance(exc, _RETRYABLE):
                raise
            raise ErrorLLM(str(exc)) from exc

        if not response.choices:
            raise ErrorLLM("OpenAI devolvio respuesta sin choices")
        texto = response.choices[0].message.content or ""
        texto = texto.strip()
        if not texto:
            raise ErrorLLM("OpenAI devolvio contenido vacio")

        json_parseado: dict | None = None
        if forzar_json:
            try:
                json_parseado = json.loads(texto)
            except json.JSONDecodeError as exc:
                raise ErrorLLM(f"OpenAI no devolvio JSON valido: {exc}") from exc

        return RespuestaLLM(
            texto=texto,
            json_parseado=json_parseado,
            modelo=self.modelo,
            intentos=1,
        )