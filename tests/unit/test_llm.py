"""Tests para clientes LLM — sin llamadas reales a API."""

from unittest.mock import MagicMock

import pytest

from mini_magi.llm import (
    ClienteLLM,
    ErrorLLM,
    Mensaje,
    RespuestaLLM,
    crear_cliente,
    proveedores_disponibles,
)
from mini_magi.llm.cliente_claude import ClienteClaude
from mini_magi.llm.cliente_openai import ClienteOpenAI


# --------------------------------------------------------------------------- #
# Fabrica                                                                     #
# --------------------------------------------------------------------------- #


class TestFabrica:
    def test_proveedores_disponibles(self):
        assert "claude" in proveedores_disponibles()
        assert "openai" in proveedores_disponibles()

    def test_crear_claude_con_sdk_mockeado(self):
        sdk = MagicMock()
        c = crear_cliente("claude", cliente_sdk=sdk, modelo="test-model")
        assert isinstance(c, ClienteClaude)
        assert c.modelo == "test-model"
        assert c._cliente is sdk

    def test_crear_openai_con_sdk_mockeado(self):
        sdk = MagicMock()
        c = crear_cliente("openai", cliente_sdk=sdk, modelo="gpt-test")
        assert isinstance(c, ClienteOpenAI)
        assert c.modelo == "gpt-test"

    def test_crear_proveedor_desconocido_falla(self):
        with pytest.raises(ValueError):
            crear_cliente("gemini")

    def test_fabrica_retorna_protocol_compatible(self):
        sdk = MagicMock()
        c = crear_cliente("claude", cliente_sdk=sdk)
        assert isinstance(c, ClienteLLM)


# --------------------------------------------------------------------------- #
# ClienteClaude (mockeado)                                                    #
# --------------------------------------------------------------------------- #


def _fake_anthropic_response(text: str) -> MagicMock:
    """Construye un mock que imita la estructura de anthropic.messages.create."""
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.content = [block]
    return response


class TestClienteClaude:
    def test_generar_texto_libre(self):
        sdk = MagicMock()
        sdk.messages.create.return_value = _fake_anthropic_response("Hola, participante.")
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        r = c.generar([Mensaje(rol="usuario", contenido="hola")])
        assert isinstance(r, RespuestaLLM)
        assert r.texto == "Hola, participante."
        assert r.json_parseado is None
        assert r.modelo == "m"
        assert sdk.messages.create.call_count == 1

    def test_generar_forzar_json_parsea(self):
        sdk = MagicMock()
        sdk.messages.create.return_value = _fake_anthropic_response(
            '{"accion": "CUMPLE", "traza": "ok"}'
        )
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        r = c.generar([Mensaje(rol="usuario", contenido="x")], forzar_json=True)
        assert r.json_parseado == {"accion": "CUMPLE", "traza": "ok"}

    def test_generar_sin_mensajes_falla(self):
        sdk = MagicMock()
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM):
            c.generar([])

    def test_generar_sin_usuario_falla(self):
        sdk = MagicMock()
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM):
            c.generar([Mensaje(rol="sistema", contenido="solo system")])

    def test_falla_api_no_retryable_se_convierte_en_error_llm(self):
        sdk = MagicMock()
        sdk.messages.create.side_effect = RuntimeError("boom")
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM, match="boom"):
            c.generar([Mensaje(rol="usuario", contenido="x")])

    def test_system_prompt_se_anade(self):
        sdk = MagicMock()
        sdk.messages.create.return_value = _fake_anthropic_response("ok")
        c = ClienteClaude(cliente_sdk=sdk, modelo="m")
        c.generar(
            [
                Mensaje(rol="sistema", contenido="Eres X."),
                Mensaje(rol="usuario", contenido="hola"),
            ]
        )
        kwargs = sdk.messages.create.call_args.kwargs
        assert "system" in kwargs
        assert "Eres X." in kwargs["system"]
        # Solo el mensaje de usuario debe llegar en `messages`
        assert kwargs["messages"] == [{"role": "usuario", "content": "hola"}]


# --------------------------------------------------------------------------- #
# ClienteOpenAI (mockeado)                                                    #
# --------------------------------------------------------------------------- #


def _fake_openai_response(text: str) -> MagicMock:
    msg = MagicMock()
    msg.content = text
    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


class TestClienteOpenAI:
    def test_generar_texto_libre(self):
        sdk = MagicMock()
        sdk.chat.completions.create.return_value = _fake_openai_response("ok")
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        r = c.generar([Mensaje(rol="usuario", contenido="hola")])
        assert r.texto == "ok"
        assert sdk.chat.completions.create.call_count == 1

    def test_generar_forzar_json(self):
        sdk = MagicMock()
        sdk.chat.completions.create.return_value = _fake_openai_response('{"a": 1}')
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        r = c.generar([Mensaje(rol="usuario", contenido="x")], forzar_json=True)
        assert r.json_parseado == {"a": 1}
        kwargs = sdk.chat.completions.create.call_args.kwargs
        assert kwargs["response_format"] == {"type": "json_object"}

    def test_json_invalido_falla(self):
        sdk = MagicMock()
        sdk.chat.completions.create.return_value = _fake_openai_response("no es json")
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM, match="JSON"):
            c.generar([Mensaje(rol="usuario", contenido="x")], forzar_json=True)

    def test_respuesta_vacia_falla(self):
        sdk = MagicMock()
        sdk.chat.completions.create.return_value = _fake_openai_response("")
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM):
            c.generar([Mensaje(rol="usuario", contenido="x")])

    def test_sin_mensajes_falla(self):
        sdk = MagicMock()
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        with pytest.raises(ErrorLLM):
            c.generar([])

    def test_temperature_fuera_de_rango_se_clipa(self):
        sdk = MagicMock()
        sdk.chat.completions.create.return_value = _fake_openai_response("ok")
        c = ClienteOpenAI(cliente_sdk=sdk, modelo="m")
        c.generar([Mensaje(rol="usuario", contenido="x")], temperatura=2.5)
        kwargs = sdk.chat.completions.create.call_args.kwargs
        assert kwargs["temperature"] == 1.0


# --------------------------------------------------------------------------- #
# Sin API key en entorno                                                      #
# --------------------------------------------------------------------------- #


class TestSinApiKey:
    def test_claude_sin_key_falla(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(ErrorLLM):
            ClienteClaude()

    def test_openai_sin_key_falla(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(ErrorLLM):
            ClienteOpenAI()