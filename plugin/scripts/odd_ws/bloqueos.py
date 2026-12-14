import collections
import json
import os

from odd_ws import capas as convencion


def _ruta(raiz, relativa):
    return os.path.join(str(raiz), *relativa.split("/"))


def _leer(ruta, desde=0):
    try:
        with open(ruta, "rb") as entrada:
            if os.fstat(entrada.fileno()).st_size >= desde:
                entrada.seek(desde)
            crudo = entrada.read()
    except FileNotFoundError:
        return []
    lineas = []
    for texto in crudo.splitlines():
        try:
            linea = json.loads(texto)
        except ValueError:
            continue
        if isinstance(linea, dict) and isinstance(linea.get("clave"), str) and linea["clave"]:
            lineas.append(linea)
    return lineas


def del_turno(raiz, desde):
    desde = desde if isinstance(desde, int) and not isinstance(desde, bool) and desde > 0 else 0
    return _leer(_ruta(raiz, convencion.BLOQUEOS), desde)


def leer(raiz):
    return _leer(_ruta(raiz, convencion.BLOQUEOS_ANTERIORES)) + _leer(_ruta(raiz, convencion.BLOQUEOS))


def es_bloqueo(linea):
    return linea.get("accion", convencion.BLOQUEO) == convencion.BLOQUEO


def _valida(linea):
    return (linea.get("accion", convencion.BLOQUEO) in (convencion.BLOQUEO, convencion.PREGUNTA)
            and all(isinstance(linea.get(clave), str) and linea[clave] for clave in ("host", "momento")))


def resumen(raiz):
    cuenta = collections.defaultdict(lambda: {convencion.BLOQUEO: 0, convencion.PREGUNTA: 0})
    desde = None
    for linea in leer(raiz):
        if not _valida(linea):
            continue
        cuenta[(linea["clave"], linea["host"])][linea.get("accion", convencion.BLOQUEO)] += 1
        desde = linea["momento"] if desde is None else min(desde, linea["momento"])
    if not cuenta:
        return ["sin bloqueos ni preguntas anotados en %s" % convencion.BLOQUEOS]
    salida = ["bloqueos y preguntas de guard_comandos desde %s (%s):" % (desde, convencion.BLOQUEOS)]
    for (clave, host), veces in sorted(cuenta.items()):
        salida.append("%s %s bloqueos=%d preguntas=%d" % (clave, host, veces[convencion.BLOQUEO], veces[convencion.PREGUNTA]))
    return salida
