import collections
import json
import os

from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import linea_base
from odd_ws.comun import decodificar

RUTA = convencion.REGISTRO + "/escapes.jsonl"
CLAVES = ("fecha", "capa", "id", "escapes", "desde", "repo", "commit")
DEL_MISMO_CORPUS = ("repo", "ruta")


def contar(anterior, de_la_linea_base, corpus, contado):
    conteo, sin_fragmento, sin_guardar, ignora_mayusculas = contado
    if any(anterior["corpus"][clave] != corpus[clave] for clave in DEL_MISMO_CORPUS):
        return 0
    vigente = calibracion.linea_vigente(de_la_linea_base, anterior)
    if vigente is not None and vigente["ignora_mayusculas"] != ignora_mayusculas:
        return 0
    fuera = sum(conteo.values()) + sin_fragmento + sin_guardar - linea_base.cubiertos(conteo, vigente)
    return max(0, fuera - (anterior["aciertos_en_bloqueo"] - calibracion.confirmados(vigente)))


def linea(fecha, capa, id_, cuantos, desde, corpus):
    return dict(zip(CLAVES, (fecha, capa, id_, cuantos, desde, corpus["repo"], corpus["commit"])))


def serializar(lineas):
    return b"".join((json.dumps(una, ensure_ascii=False) + "\n").encode("utf-8") for una in lineas)


def _ruta(raiz):
    return os.path.join(str(raiz), *RUTA.split("/"))


def _leer(raiz):
    try:
        with open(_ruta(raiz), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return b""


def anotar(raiz, crudo):
    previo = _leer(raiz)
    cierre = b"\n" if previo and not previo.endswith(b"\n") else b""
    calibracion.escribir_bytes(_ruta(raiz), previo + cierre + crudo)


def _valida(linea):
    escapes = linea.get("escapes") if isinstance(linea, dict) else None
    return (isinstance(escapes, int) and not isinstance(escapes, bool) and escapes >= 0
            and all(isinstance(linea.get(clave), str) and linea[clave] for clave in ("capa", "id", "fecha")))


def _lineas(raiz):
    for texto in decodificar(_leer(raiz)).splitlines():
        try:
            linea = json.loads(texto)
        except ValueError:
            continue
        if _valida(linea):
            yield linea


def resumen(raiz):
    por_regla, desde = collections.Counter(), None
    for linea in _lineas(raiz):
        por_regla[(linea["capa"], linea["id"])] += linea["escapes"]
        desde = linea["fecha"] if desde is None else min(desde, linea["fecha"])
    if desde is None:
        return ["sin escapes anotados en %s" % RUTA]
    salida = ["escapes de cada regla desde %s (%s):" % (desde, RUTA)]
    return salida + ["%s %s escapes=%d" % (capa, id_, n) for (capa, id_), n in sorted(por_regla.items())]
