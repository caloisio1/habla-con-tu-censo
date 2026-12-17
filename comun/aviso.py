"""comun/aviso.py — Aviso al responsable cuando la cuenta del proveedor queda sin crédito.

Es el único fallo que no se arregla solo y del que hay que enterarse enseguida:
mientras dura, NINGUNA pregunta se responde.

El aviso sale por WhatsApp a través de un servicio que se configura por entorno,
sin nada escrito en el repo:

    CENSO_AVISO_URL   dirección completa del servicio, con la marca {texto} donde
                      va el mensaje (el número y la clave del servicio van acá,
                      en el .env). Vacía = no se avisa, solo queda la marca en
                      el journal.
    CENSO_AVISO_CADA_H  horas mínimas entre dos avisos (por defecto 6).

Tres cuidados:
  · Nunca demora ni rompe la respuesta al usuario: se manda en un hilo aparte,
    con tiempo acotado, y cualquier error se traga (queda una línea en el journal).
  · No repite: un solo aviso cada CENSO_AVISO_CADA_H horas, con la marca de
    tiempo en un archivo para que sobreviva a un reinicio.
  · El mensaje es fijo: no lleva la pregunta del usuario ni ningún dato del servicio.
"""
import os
import threading
import time
import urllib.parse
import urllib.request

_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get("CENSO_AVISO_URL", "").strip()
CADA_S = float(os.environ.get("CENSO_AVISO_CADA_H", "6")) * 3600
MARCA = os.environ.get("CENSO_AVISO_MARCA", os.path.join(_AQUI, "logs", "aviso_sin_credito.ts"))
TEXTO = ("Habla con tu Censo: la cuenta de OpenAI quedó sin crédito. "
         "Las preguntas no se están respondiendo hasta que se recargue.")

_candado = threading.Lock()


def _ultimo() -> float:
    try:
        return float(open(MARCA).read().strip())
    except Exception:
        return 0.0


def _enviar(url: str) -> None:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            print("AVISO sin credito: enviado (HTTP %s)" % r.status, flush=True)
    except Exception as e:                       # noqa: BLE001 - nunca rompe nada
        print("AVISO sin credito: NO se pudo enviar (%s)" % type(e).__name__, flush=True)


def sin_credito(ahora=None) -> bool:
    """Deja la marca en el journal y, si hay servicio configurado, manda el aviso.

    Devuelve True si en esta llamada se disparó un aviso (para los tests).
    """
    ahora = time.time() if ahora is None else ahora
    with _candado:
        if ahora - _ultimo() < CADA_S:
            return False
        try:
            os.makedirs(os.path.dirname(MARCA), exist_ok=True)
            with open(MARCA, "w") as f:
                f.write(str(ahora))
        except Exception:
            pass
    print("SIN CREDITO: la cuenta del proveedor no tiene saldo", flush=True)
    if not URL:
        return False
    destino = URL.replace("{texto}", urllib.parse.quote(TEXTO))
    threading.Thread(target=_enviar, args=(destino,), daemon=True).start()
    return True
