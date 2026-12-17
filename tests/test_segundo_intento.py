"""Un SQL rechazado no termina en «No pude procesar»: el modelo tiene otra oportunidad."""
import consultar_2004
import motor_historico
from comun import cache, llm, pipeline

M04 = [v for v in vars(consultar_2004).values() if isinstance(v, motor_historico.Motor)][0]
BUENO = ("SELECT COUNT(*) AS personas, COUNT(*) AS n_crudo FROM censo2004 WHERE per = 1 "
         "AND nom_dpto = 'FLORES'")


class _Resp:
    def __init__(self, texto):
        self.texto, self.uso = texto, None


def _motor_con(monkeypatch, sqls):
    """El motor de 2004 con un modelo de mentira que devuelve esos SQL en orden."""
    pedidos, cola = [], list(sqls)
    monkeypatch.setenv("CENSO_CACHE", "0")
    monkeypatch.setattr(M04, "generar_sql",
                        lambda texto, contexto=None: pedidos.append(contexto) or cola.pop(0))
    monkeypatch.setattr(llm, "completar", lambda **k: _Resp("Viven 25.104 personas."))
    monkeypatch.setattr(motor_historico.usage_log, "registrar", lambda *a, **k: None)
    return pedidos


def test_rechazo_del_motor_se_reintenta(monkeypatch):
    malo = BUENO.replace("nom_dpto", "columna_que_no_existe")
    pedidos = _motor_con(monkeypatch, [malo, BUENO])
    r = M04.preguntar("¿Cuántas personas viven en Flores? (prueba reintento motor)")
    assert r["ok"] and r["datos"] == [{"personas": 25104}] and r["sql"].startswith("SELECT COUNT")
    assert len(pedidos) == 2
    correccion = pedidos[1]["instruccion_correccion"]
    assert "RECHAZADA" in correccion and "columna_que_no_existe" in correccion


def test_rechazo_del_validador_se_reintenta(monkeypatch):
    dos = BUENO + "; SELECT 1"
    pedidos = _motor_con(monkeypatch, [dos, BUENO])
    r = M04.preguntar("¿Cuántas personas viven en Flores? (prueba reintento validador)")
    assert r["ok"] and r["datos"] == [{"personas": 25104}] and len(pedidos) == 2


def test_si_el_segundo_tampoco_sirve_se_responde_el_rechazo_original(monkeypatch):
    malo = BUENO.replace("nom_dpto", "columna_que_no_existe")
    pedidos = _motor_con(monkeypatch, [malo, malo])
    r = M04.preguntar("¿Cuántas personas viven en Flores? (prueba reintento doble)")
    assert not r["ok"] and r["veredicto"].startswith("RECHAZADO") and len(pedidos) == 2


def test_el_segundo_intento_no_relaja_el_validador(monkeypatch):
    # si el segundo SQL pide microdatos, el validador lo frena igual
    pedidos = _motor_con(monkeypatch, [BUENO + "; SELECT 1",
                                       "SELECT * FROM censo2004 WHERE per = 1"])
    r = M04.preguntar("Listame las personas de Flores (prueba reintento seguridad)")
    assert not r["ok"] and "rechazada" in r["respuesta"].lower() and len(pedidos) == 2


def test_una_consulta_buena_no_reintenta(monkeypatch):
    pedidos = _motor_con(monkeypatch, [BUENO])
    r = M04.preguntar("¿Cuántas personas viven en Flores? (prueba sin reintento)")
    assert r["ok"] and len(pedidos) == 1
    assert "instruccion_correccion" not in (pedidos[0] or {})


def test_la_correccion_viaja_en_el_mensaje_al_modelo():
    m = pipeline.mensaje_usuario("¿Cuántos?", {"instruccion_correccion": "CORRECCIÓN: x"})
    assert m.startswith("CORRECCIÓN: x") and m.endswith("¿Cuántos?")
    assert pipeline.mensaje_usuario("¿Cuántos?", {}) == "¿Cuántos?"
