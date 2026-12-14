import json
import os

from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import linea_base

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


def anotar(raiz, crudo):
    ruta = os.path.join(str(raiz), *RUTA.split("/"))
    try:
        with open(ruta, "rb") as f:
            previo = f.read()
    except FileNotFoundError:
        previo = b""
    cierre = b"\n" if previo and not previo.endswith(b"\n") else b""
    calibracion.escribir_bytes(ruta, previo + cierre + crudo)
