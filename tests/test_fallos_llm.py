"""Fallos del modelo que no dependen de la pregunta, y el SQL vacío por tope.

Ninguno de estos tests llama al proveedor: `llm.completar` se reemplaza por
respuestas simuladas.
"""
import types

import pytest

from comun import llm


def _resp(texto, corte):
    return llm.Respuesta(texto=texto, uso=types.SimpleNamespace(), motivo_corte=corte)


def _simular(monkeypatch, respuestas):
    llamadas = []

    def falso(**kw):
        llamadas.append(kw)
        return respuestas[len(llamadas) - 1]

    monkeypatch.setattr(llm, "completar", falso)
    return llamadas


def test_respuesta_normal_no_reintenta(monkeypatch):
    llamadas = _simular(monkeypatch, [_resp("SELECT 1", "stop")])
    etapas = []
    r = llm.completar_sql(lambda e, u, f: etapas.append((e, f)),
                          modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert r.texto == "SELECT 1"
    assert len(llamadas) == 1 and etapas == [("sql", "high")]


def test_corte_con_texto_no_es_agotada(monkeypatch):
    """Cortado pero con texto: no es el caso; lo juzga el guard como siempre."""
    llamadas = _simular(monkeypatch, [_resp("SELECT 1 FROM", "length")])
    r = llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert r.texto and len(llamadas) == 1


def test_salida_agotada_reintenta_una_vez_con_menos_esfuerzo(monkeypatch):
    llamadas = _simular(monkeypatch, [_resp("", "length"), _resp("SELECT 2", "stop")])
    etapas = []
    r = llm.completar_sql(lambda e, u, f: etapas.append((e, f)),
                          modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u", cache_key="k")
    assert r.texto == "SELECT 2"
    assert [k["esfuerzo"] for k in llamadas] == ["high", llm.ESFUERZO_SQL_REINTENTO]
    assert llamadas[1]["tope"] == 4000 and llamadas[1]["cache_key"] == "k"
    assert etapas == [("sql", "high"), ("sql_reintento", llm.ESFUERZO_SQL_REINTENTO)]


def test_agotada_dos_veces_sube_salida_agotada(monkeypatch):
    llamadas = _simular(monkeypatch, [_resp("", "length"), _resp("", "length")])
    with pytest.raises(llm.SalidaAgotada):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 2          # nunca un tercer intento


# ── la frontera pública ────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def main():
    from app import main as m
    return m


def _publico(main, monkeypatch, exc):
    monkeypatch.setattr(main.registro, "rechazo", lambda *a, **k: None)
    return main._error_publico(main.Pregunta(texto="x", censo="2023"), exc, "/preguntar")


def test_proveedor_sin_credito_no_invita_a_reintentar(main, monkeypatch, capsys):
    RateLimitError = type("RateLimitError", (Exception,), {})
    j = _publico(main, monkeypatch, RateLimitError("Error code: 429 - no credits remaining"))
    assert j["ok"] is False and j["motivo"] == "RateLimitError"
    assert j["respuesta"] == ("El servicio de IA que usa esta herramienta no está "
                              "respondiendo. No es un problema de tu pregunta.")
    bajo = j["respuesta"].lower()
    assert "reformul" not in bajo and "de nuevo" not in bajo and "credit" not in bajo
    assert "no credits remaining" in capsys.readouterr().out   # el detalle, solo al log


@pytest.mark.parametrize("nombre", ["APIConnectionError", "InternalServerError",
                                    "AuthenticationError"])
def test_proveedor_caido_mismo_mensaje(main, monkeypatch, nombre):
    j = _publico(main, monkeypatch, type(nombre, (Exception,), {})("x"))
    assert j["respuesta"].startswith("El servicio de IA que usa esta herramienta")


def test_salida_agotada_sugiere_dividir(main, monkeypatch):
    j = _publico(main, monkeypatch, llm.SalidaAgotada("x"))
    assert "dividirla en partes" in j["respuesta"]
    assert "sentencia SQL" not in j["respuesta"]


def test_timeout_y_error_generico_no_cambian(main, monkeypatch):
    j = _publico(main, monkeypatch, type("APITimeoutError", (Exception,), {})("x"))
    assert "tardó demasiado" in j["respuesta"]
    j = _publico(main, monkeypatch, ValueError("x"))
    assert j["respuesta"].startswith("No se pudo completar la consulta")
