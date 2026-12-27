import collections
import json
import os

from odd_ws import capas as convencion


def _ruta(raiz, relativa):
    return os.path.join(str(raiz), *relativa.split("/"))


def _leer(ruta):
    try:
        with open(ruta, "rb") as entrada:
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


def leer(raiz):
    return _leer(_ruta(raiz, convencion.BLOQUEOS_ANTERIORES)) + _leer(_ruta(raiz, convencion.BLOQUEOS))


def _valida(linea):
    return (linea.get("accion", convencion.BLOQUEO) in (convencion.BLOQUEO, convencion.PREGUNTA)
            and all(isinstance(linea.get(clave), str) and linea[clave] for clave in ("host", "momento")))


def en_corto(raiz):
    frenados = collections.Counter(linea["clave"] for linea in leer(raiz) if _valida(linea) and linea.get("accion", convencion.BLOQUEO) == convencion.BLOQUEO)
    if not frenados:
        return "El guard de comandos no frenó nada."
    return "El guard de comandos frenó %d: %s." % (sum(frenados.values()), ", ".join("%s %d" % par for par in sorted(frenados.items())))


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
