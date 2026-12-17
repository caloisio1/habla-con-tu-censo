"""comun/llm.py — Acceso único al LLM para los cuatro censos.

Los cuatro motores (1996, 2004, 2011, 2023) hacen exactamente la misma llamada en
dos etapas: el SQL RAZONA (esfuerzo alto, porque traducir la pregunta al esquema
es el paso difícil) y el redactor solo NARRA los resultados ya calculados
(esfuerzo bajo). Este módulo concentra esa llamada para que no esté repetida en
seis lugares.

Proveedor: OpenAI directo, modelo gpt-5.5. El esfuerzo de cada etapa se fija por
entorno (CENSO_ESFUERZO_SQL, CENSO_ESFUERZO_REDACTOR) con el vocabulario propio
de gpt-5.5: none|low|medium|high.

EL TOPE DE SALIDA INCLUYE EL RAZONAMIENTO. `max_completion_tokens` topea tokens
de razonamiento MÁS texto en el mismo presupuesto: si el modelo gasta el cupo
pensando, devuelve finish_reason='length' y texto VACÍO (incidente 2026-07-06).
Por eso los topes de los motores son holgados —4000 el SQL, 1600 el redactor— y
no hay que bajarlos sin volver a medir. El tope es un techo, no un gasto: solo se
factura lo realmente generado.

La clave sale del entorno (OPENAI_API_KEY); nunca se escribe en ningún archivo
del repo.
"""
import os
import time
from dataclasses import dataclass

from comun import aviso, presupuesto

# Timeout ACOTADO: sin él una respuesta colgada (CLOSE-WAIT) deja el hilo worker
# clavado y wedge toda la app (incidente 2026-07-06).
TIMEOUT = float(os.environ.get("CENSO_LLM_TIMEOUT", "60"))
REINTENTOS = int(os.environ.get("CENSO_LLM_REINTENTOS", "2"))

MODELO_POR_DEFECTO = os.environ.get("CENSO_MODELO_BASE", "gpt-5.5")

_cliente = None


def es_timeout(e: Exception) -> bool:
    return "Timeout" in type(e).__name__


def sin_credito(e: Exception) -> bool:
    """True si el proveedor rechazó la llamada porque la cuenta no tiene crédito.

    Llega como RateLimitError (429) pero NO es un límite de tasa: el cuerpo trae
    `insufficient_quota`. No es transitorio —no se arregla hasta que alguien
    recarga la cuenta—, así que no se reintenta, y es el único fallo del que hay
    que enterarse enseguida: el 14-dic-2026 duró al menos 51 minutos sin que
    nadie lo supiera.
    """
    return (getattr(e, "code", None) == "insufficient_quota"
            or "insufficient_quota" in str(e))


def _no_reintentar(e: Exception) -> bool:
    if sin_credito(e):
        aviso.sin_credito()
        return True
    return es_timeout(e)


@dataclass
class Respuesta:
    texto: str
    uso: object = None          # el objeto usage de la API, tal cual
    motivo_corte: str | None = None


def cliente():
    """Cliente de OpenAI, instanciado una sola vez."""
    global _cliente
    if _cliente is None:
        from openai import OpenAI
        # max_retries=0 A PROPÓSITO: los reintentos los hace completar(), que
        # distingue el tipo de error. El SDK reintenta TODO, incluido el timeout,
        # y eso multiplica la espera por 3 (ver completar()).
        _cliente = OpenAI(timeout=TIMEOUT, max_retries=0)
    return _cliente


def completar(modelo: str, esfuerzo: str, tope: int, sistema: str, usuario: str,
              cache_key: str = None) -> Respuesta:
    """Una llamada de una etapa (SQL o redactor). Devuelve texto + métricas.

    UN TIMEOUT NO SE REINTENTA. Si la llamada se pasó de TIMEOUT segundos es
    porque esa pregunta hace razonar mucho al modelo, y el reintento va a tardar
    exactamente lo mismo: reintentar solo multiplica la espera. Con los
    reintentos del SDK, "Cuántas personas hay en Montevideo por segmento censal"
    tardaba 183 s (3 x 60) en los cuatro censos, muy por encima del tope de 90 s
    del navegador, así que el usuario nunca llegaba a ver el motivo y le quedaba
    el aviso genérico de "problema de conexión". Fallando en el primer timeout
    la respuesta llega en ~60 s y el frontend puede mostrar qué pasó.

    Lo que SÍ se reintenta es el error transitorio: conexión cortada, 429, 5xx.
    La cuenta sin crédito llega como 429 pero no es transitoria: ver sin_credito().

    `cache_key` (prompt_cache_key) es un valor FIJO por etapa y censo. No cambia
    lo que se cobra ni lo que se cachea: mejora el enrutamiento al servidor que ya
    tiene el prefijo de esa etapa, que es de donde sale el 90 % de caché del SQL.
    """
    presupuesto.verificar()          # fail-closed: si el período se agotó, no se llama
    ultimo = None
    for intento in range(REINTENTOS + 1):
        try:
            r = cliente().chat.completions.create(
                model=modelo,
                reasoning_effort=esfuerzo,
                max_completion_tokens=tope,
                messages=[{"role": "system", "content": sistema},
                          {"role": "user", "content": usuario}],
                **({"prompt_cache_key": cache_key} if cache_key else {}),
            )
            presupuesto.sumar(modelo, getattr(r, "usage", None))
            return Respuesta(
                texto=(r.choices[0].message.content or "").strip(),
                uso=getattr(r, "usage", None),
                motivo_corte=getattr(r.choices[0], "finish_reason", None),
            )
        except Exception as e:
            if _no_reintentar(e) or intento == REINTENTOS:
                raise
            ultimo = e
            time.sleep(0.5 * (2 ** intento))
    raise ultimo


class SalidaAgotada(Exception):
    """El modelo gastó todo el tope de salida razonando y no devolvió texto."""


# Esfuerzo del ÚNICO reintento cuando el SQL vuelve vacío por tope de salida.
# No se sube el tope: los casos medidos (12 y 14-dic-2026) tardaron 44 y 56 s
# con esfuerzo alto, y con más margen el corte pasaría a ser el timeout.
ESFUERZO_SQL_REINTENTO = os.environ.get("CENSO_ESFUERZO_SQL_REINTENTO", "medium")


# A partir de cuántos segundos de consulta ya no se abre OTRO intento. Hay dos
# reintentos encadenables —el de acá (salida agotada o timeout) y el segundo
# intento ante un SQL rechazado (pipeline.segundo_intento)— y sumados llegaron a
# 148 s en una pregunta real (17-dic-2026), pegado al tope de 150 s del navegador.
# Con este límite el peor caso queda en dos llamadas largas (~120 s): el usuario
# recibe el motivo en vez de un corte.
SEG_MAX_OTRO_INTENTO = float(os.environ.get("CENSO_SEG_MAX_OTRO_INTENTO", "75"))


def queda_tiempo() -> bool:
    """True si la consulta en curso todavía puede permitirse otro intento."""
    try:
        import usage_log
        return usage_log.segundos() < SEG_MAX_OTRO_INTENTO
    except Exception:                      # noqa: BLE001 - sin reloj, no se limita
        return True


# Interruptor del reintento por timeout: con CENSO_REINTENTO_TIMEOUT=0 en el .env
# (y un reinicio) el SQL vuelve a fallar en el primer timeout, como antes del
# 17-dic-2026, sin tocar el código.
REINTENTO_TIMEOUT = os.environ.get("CENSO_REINTENTO_TIMEOUT", "1") != "0"


def agotada(r: Respuesta) -> bool:
    """True si la respuesta vino VACÍA porque el razonamiento se comió el tope."""
    return r.motivo_corte == "length" and not r.texto


def completar_sql(registrar, **kw) -> Respuesta:
    """completar() para la etapa SQL, con un reintento si la salida se agotó
    o si la llamada se pasó de tiempo.

    Una pregunta con muchas variables a la vez puede hacer que el modelo gaste
    los 4000 tokens pensando y devuelva el SQL vacío. Antes eso llegaba al guard
    como cero sentencias y el usuario leía "Debe ser una sola sentencia SQL"
    después de esperar casi un minuto. Ahora se reintenta UNA vez con menos
    razonamiento; si vuelve a agotarse, sube SalidaAgotada y la frontera pública
    sugiere dividir la pregunta.

    `registrar(etapa, uso, esfuerzo)` asienta cada llamada en el log de uso: el
    reintento queda como etapa "sql_reintento" para poder contarlo.
    """
    try:
        r = completar(**kw)
    except Exception as e:
        if not (REINTENTO_TIMEOUT and es_timeout(e) and queda_tiempo()):
            raise
        # El SQL con esfuerzo alto no volvió en TIMEOUT segundos. Es el mismo
        # problema que la salida agotada visto desde el otro tope: las llamadas
        # que gastan los 4000 tokens tardan entre 47 y 58 s (medido 17-dic-2026),
        # así que cuál de los dos salta primero es casi azar. Repetir IGUAL no
        # sirve (tarda lo mismo); con menos razonamiento, sí. Si el reintento
        # también se pasa, el timeout sube y el usuario lee el mensaje de siempre.
        print("REINTENTO_TIMEOUT sql esfuerzo=%s -> %s" % (
            kw.get("esfuerzo"), ESFUERZO_SQL_REINTENTO), flush=True)
        r = None
    else:
        registrar("sql", r.uso, kw.get("esfuerzo"))
        if not agotada(r):
            return r
        if not queda_tiempo():
            raise SalidaAgotada("el SQL volvió vacío y ya no queda tiempo para reintentar")
    r = completar(**{**kw, "esfuerzo": ESFUERZO_SQL_REINTENTO})
    registrar("sql_reintento", r.uso, ESFUERZO_SQL_REINTENTO)
    if agotada(r):
        raise SalidaAgotada("el SQL volvió vacío dos veces por tope de salida")
    return r


def completar_stream(modelo: str, esfuerzo: str, tope: int, sistema: str,
                     usuario: str, emitir, cache_key: str = None) -> Respuesta:
    """Igual que completar(), pero llama a emitir(fragmento) a medida que llega.

    Devuelve la misma Respuesta que completar() —texto completo, uso y motivo de
    corte— para que quien la use no tenga que cambiar nada más: el streaming es
    un efecto lateral, no otro contrato. El uso viene en el último chunk y hay
    que pedirlo con stream_options; sin eso el registro de tokens queda en cero.

    UN REINTENTO SOLO SI NO SE EMITIÓ NADA. Con la llamada de una sola vez,
    reintentar es transparente. Acá no: si el corte llega después de haber
    emitido texto, el reintento vuelve a empezar desde el principio y el usuario
    ve la respuesta duplicada. Por eso, una vez que salió el primer fragmento, el
    error se propaga en vez de reintentarse.
    """
    presupuesto.verificar()          # fail-closed: si el período se agotó, no se llama
    ultimo = None
    for intento in range(REINTENTOS + 1):
        partes, uso, corte, emitido = [], None, None, False
        try:
            flujo = cliente().chat.completions.create(
                model=modelo,
                reasoning_effort=esfuerzo,
                max_completion_tokens=tope,
                messages=[{"role": "system", "content": sistema},
                          {"role": "user", "content": usuario}],
                stream=True,
                stream_options={"include_usage": True},
                **({"prompt_cache_key": cache_key} if cache_key else {}),
            )
            for chunk in flujo:
                if getattr(chunk, "usage", None):
                    uso = chunk.usage
                if not chunk.choices:
                    continue
                opcion = chunk.choices[0]
                fragmento = getattr(opcion.delta, "content", None)
                if fragmento:
                    partes.append(fragmento)
                    emitido = True
                    emitir(fragmento)
                if getattr(opcion, "finish_reason", None):
                    corte = opcion.finish_reason
            presupuesto.sumar(modelo, uso)
            return Respuesta(texto="".join(partes).strip(), uso=uso, motivo_corte=corte)
        except Exception as e:
            if emitido or _no_reintentar(e) or intento == REINTENTOS:
                raise
            ultimo = e
            time.sleep(0.5 * (2 ** intento))
    raise ultimo
