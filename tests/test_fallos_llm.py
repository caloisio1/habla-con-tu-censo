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


# ── timeout del SQL y cuenta sin crédito (17-dic-2026) ─────────────────────
APITimeoutError = type("APITimeoutError", (Exception,), {})


def _simular_con_fallos(monkeypatch, pasos):
    """Cada paso es una Respuesta o una excepción a levantar."""
    llamadas = []

    def falso(**kw):
        llamadas.append(kw)
        paso = pasos[len(llamadas) - 1]
        if isinstance(paso, Exception):
            raise paso
        return paso

    monkeypatch.setattr(llm, "completar", falso)
    return llamadas


def test_timeout_del_sql_reintenta_una_vez_con_menos_esfuerzo(monkeypatch):
    llamadas = _simular_con_fallos(monkeypatch, [APITimeoutError("x"), _resp("SELECT 3", "stop")])
    etapas = []
    r = llm.completar_sql(lambda e, u, f: etapas.append((e, f)),
                          modelo="m", esfuerzo="high", tope=4000, sistema="s", usuario="u")
    assert r.texto == "SELECT 3"
    assert [k["esfuerzo"] for k in llamadas] == ["high", llm.ESFUERZO_SQL_REINTENTO]
    assert etapas == [("sql_reintento", llm.ESFUERZO_SQL_REINTENTO)]


def test_timeout_dos_veces_sube_el_timeout(monkeypatch):
    llamadas = _simular_con_fallos(monkeypatch, [APITimeoutError("x"), APITimeoutError("y")])
    with pytest.raises(APITimeoutError):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 2          # nunca un tercer intento


def test_timeout_y_despues_agotada_sugiere_dividir(monkeypatch):
    _simular_con_fallos(monkeypatch, [APITimeoutError("x"), _resp("", "length")])
    with pytest.raises(llm.SalidaAgotada):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")


def test_otro_error_del_sql_no_se_reintenta_aca(monkeypatch):
    llamadas = _simular_con_fallos(monkeypatch, [ValueError("x")])
    with pytest.raises(ValueError):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 1


class _ClienteQueFalla:
    def __init__(self, exc):
        self.n = 0
        self.exc = exc
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._crear))

    def _crear(self, **kw):
        self.n += 1
        raise self.exc


@pytest.fixture
def sin_esperas(monkeypatch):
    from comun import presupuesto
    monkeypatch.setattr(presupuesto, "verificar", lambda: None)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    avisos = []
    monkeypatch.setattr(llm.aviso, "sin_credito", lambda: avisos.append(1))
    return avisos


SIN_CREDITO = type("RateLimitError", (Exception,), {})(
    "Error code: 429 - {'error': {'message': 'You have no credits remaining.', "
    "'type': 'insufficient_quota'}}")


@pytest.mark.parametrize("funcion", ["completar", "completar_stream"])
def test_sin_credito_no_se_reintenta_y_avisa(monkeypatch, sin_esperas, funcion):
    c = _ClienteQueFalla(SIN_CREDITO)
    monkeypatch.setattr(llm, "cliente", lambda: c)
    kw = dict(modelo="m", esfuerzo="low", tope=10, sistema="s", usuario="u")
    if funcion == "completar_stream":
        kw["emitir"] = lambda f: None
    with pytest.raises(Exception):
        getattr(llm, funcion)(**kw)
    assert c.n == 1 and sin_esperas == [1]


def test_limite_de_tasa_real_si_se_reintenta_y_no_avisa(monkeypatch, sin_esperas):
    c = _ClienteQueFalla(type("RateLimitError", (Exception,), {})("Error code: 429 - rate limit reached"))
    monkeypatch.setattr(llm, "cliente", lambda: c)
    with pytest.raises(Exception):
        llm.completar(modelo="m", esfuerzo="low", tope=10, sistema="s", usuario="u")
    assert c.n == llm.REINTENTOS + 1 and sin_esperas == []


def test_sin_credito_se_registra_con_nombre_propio(main, monkeypatch, capsys):
    vistos = []
    monkeypatch.setattr(main.registro, "rechazo", lambda c, t, m, s: vistos.append(m))
    j = main._error_publico(main.Pregunta(texto="x", censo="2023"), SIN_CREDITO, "/preguntar")
    assert vistos == ["excepcion:SinCredito"]
    assert j["motivo"] == "RateLimitError"          # el cuerpo público no cambia
    assert j["respuesta"].startswith("El servicio de IA que usa esta herramienta")
    assert "SinCredito" in capsys.readouterr().out


def test_aviso_uno_solo_por_ventana_y_mensaje_fijo(monkeypatch, tmp_path):
    from comun import aviso
    enviados = []
    monkeypatch.setattr(aviso, "MARCA", str(tmp_path / "marca.ts"))
    monkeypatch.setattr(aviso, "URL", "https://ejemplo.invalid/enviar?text={texto}&k=1")
    monkeypatch.setattr(aviso, "_enviar", lambda url: enviados.append(url))
    assert aviso.sin_credito(ahora=1.7e9) is True
    assert aviso.sin_credito(ahora=1.7e9 + 60) is False            # no repite
    assert aviso.sin_credito(ahora=1.7e9 + aviso.CADA_S + 1) is True
    import time as _t
    _t.sleep(0.2)
    assert len(enviados) == 2 and "{texto}" not in enviados[0]
    assert "sin%20cr%C3%A9dito" in enviados[0]


def test_aviso_sin_servicio_configurado_no_manda_nada(monkeypatch, tmp_path):
    from comun import aviso
    monkeypatch.setattr(aviso, "MARCA", str(tmp_path / "marca.ts"))
    monkeypatch.setattr(aviso, "URL", "")
    monkeypatch.setattr(aviso, "_enviar", lambda url: (_ for _ in ()).throw(AssertionError))
    assert aviso.sin_credito(ahora=1.7e9) is False


# ── límite de tiempo para encadenar intentos ───────────────────────────────
def test_sin_tiempo_el_timeout_no_se_reintenta(monkeypatch):
    monkeypatch.setattr(llm, "queda_tiempo", lambda: False)
    llamadas = _simular_con_fallos(monkeypatch, [APITimeoutError("x")])
    with pytest.raises(APITimeoutError):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 1


def test_sin_tiempo_la_salida_agotada_no_se_reintenta(monkeypatch):
    monkeypatch.setattr(llm, "queda_tiempo", lambda: False)
    llamadas = _simular_con_fallos(monkeypatch, [_resp("", "length")])
    with pytest.raises(llm.SalidaAgotada):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 1


def test_sin_tiempo_no_hay_segundo_intento(monkeypatch):
    from comun import pipeline
    monkeypatch.setattr(llm, "queda_tiempo", lambda: False)
    def generar(*a):
        raise AssertionError("no debía llamarse al modelo")
    assert pipeline.segundo_intento("p", "2023", None, "SELECT 1", "motivo",
                                    generar, None, None) is None


def test_queda_tiempo_mide_la_consulta_en_curso(monkeypatch):
    import usage_log
    monkeypatch.setattr(usage_log, "segundos", lambda: llm.SEG_MAX_OTRO_INTENTO - 1)
    assert llm.queda_tiempo() is True
    monkeypatch.setattr(usage_log, "segundos", lambda: llm.SEG_MAX_OTRO_INTENTO + 1)
    assert llm.queda_tiempo() is False


def test_interruptor_apaga_el_reintento_por_timeout(monkeypatch):
    monkeypatch.setattr(llm, "REINTENTO_TIMEOUT", False)
    llamadas = _simular_con_fallos(monkeypatch, [APITimeoutError("x")])
    with pytest.raises(APITimeoutError):
        llm.completar_sql(lambda *a: None, modelo="m", esfuerzo="high", tope=4000,
                          sistema="s", usuario="u")
    assert len(llamadas) == 1
