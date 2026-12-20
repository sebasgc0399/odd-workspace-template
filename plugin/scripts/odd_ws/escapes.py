import collections
import json
import os

from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import linea_base
from odd_ws.comun import decodificar
from odd_ws.paquetes import HUELLA_RE

RUTA = convencion.REGISTRO + "/escapes.jsonl"
CLAVES = ("fecha", "capa", "id", "escapes", "desde", "repo", "commit")
CLAVES_DE_LA_VUELTA = ("capa", "id", "calibracion", "ignora_mayusculas", "aciertos")
CLAVES_DE_UN_ACIERTO = ("ruta", "grupo", "conteo")
DEL_MISMO_CORPUS = ("repo", "ruta")


def contar(anterior, de_la_linea_base, corpus, contado, vueltas=()):
    conteo, sin_fragmento, sin_guardar, ignora_mayusculas = contado
    if any(anterior["corpus"][clave] != corpus[clave] for clave in DEL_MISMO_CORPUS):
        return 0
    vigente = calibracion.linea_vigente(de_la_linea_base, anterior)
    if vigente is not None and vigente["ignora_mayusculas"] != ignora_mayusculas:
        return 0
    uno_por_uno = _uno_por_uno(anterior, _de_la_anterior(vueltas, anterior, ignora_mayusculas), conteo, sin_fragmento + sin_guardar,
                               vigente)
    if uno_por_uno is not None:
        return uno_por_uno
    fuera = sum(conteo.values()) + sin_fragmento + sin_guardar - linea_base.cubiertos(conteo, vigente)
    return max(0, fuera - (anterior["aciertos_en_bloqueo"] - calibracion.confirmados(vigente)))


def _de_la_anterior(vueltas, anterior, ignora_mayusculas):
    huella = calibracion.huella_de_la_regla(anterior)
    atadas = [vuelta for vuelta in vueltas if vuelta["calibracion"] == huella and vuelta["ignora_mayusculas"] == ignora_mayusculas]
    return atadas[-1] if atadas else None


def _uno_por_uno(anterior, vuelta, conteo, sin_clave, vigente):
    if vuelta is None:
        return None
    antes = {(acierto["ruta"], acierto["grupo"]): acierto["conteo"] for acierto in vuelta["aciertos"]}
    sin_clave_antes = anterior["aciertos_en_bloqueo"] - sum(antes.values())
    if sin_clave_antes < 0:
        return None
    confirmados = linea_base.confirmados_por_grupo(vigente)
    nuevos = sum(max(0, n - max(antes.get(clave, 0), confirmados.get(clave, 0))) for clave, n in linea_base.por_grupo(conteo).items())
    return nuevos + max(0, sin_clave - sin_clave_antes)


def linea(fecha, capa, id_, cuantos, desde, corpus):
    return dict(zip(CLAVES, (fecha, capa, id_, cuantos, desde, corpus["repo"], corpus["commit"])))


def vuelta(capa, id_, de_la_calibracion, ignora_mayusculas, conteo):
    aciertos = [dict(zip(CLAVES_DE_UN_ACIERTO, (ruta, grupo, n))) for (ruta, grupo), n in sorted(linea_base.por_grupo(conteo).items())]
    return dict(zip(CLAVES_DE_LA_VUELTA, (capa, id_, de_la_calibracion, ignora_mayusculas, aciertos)))


def serializar(lineas):
    return b"".join((json.dumps(una, ensure_ascii=False) + "\n").encode("utf-8") for una in lineas)


def ruta(raiz):
    return os.path.join(str(raiz), *RUTA.split("/"))


def leer(raiz):
    try:
        with open(ruta(raiz), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return b""


def _vuelta_de_la_capa(renglon, capa):
    try:
        datos = json.loads(renglon)
    except (ValueError, RecursionError):
        return False, None
    if isinstance(datos, dict) and "aciertos" in datos and "escapes" not in datos and datos.get("capa") == capa:
        return True, datos.get("id") if isinstance(datos.get("id"), str) else None
    return False, None


def con_la_vuelta(previo, capa, lineas, vueltas):
    nuevas = {una["id"]: serializar([una]) for una in vueltas}
    quedan, puestas = [], set()
    for renglon in previo.splitlines(keepends=True):
        de_la_capa, id_ = _vuelta_de_la_capa(renglon, capa)
        if not de_la_capa:
            quedan.append(renglon)
        elif id_ in nuevas and id_ not in puestas:
            quedan.append(nuevas[id_][:-1] + (renglon[len(renglon.rstrip(b"\r\n")):] or b"\n"))
            puestas.add(id_)
    cuerpo = b"".join(quedan)
    suma = serializar(lineas) + b"".join(crudo for id_, crudo in nuevas.items() if id_ not in puestas)
    if suma and cuerpo and not cuerpo.endswith(b"\n"):
        cuerpo += b"\n"
    nuevo = cuerpo + suma
    return None if nuevo == previo else nuevo


def _acierto_valido(acierto):
    return (isinstance(acierto, dict) and isinstance(acierto.get("ruta"), str) and acierto["ruta"]
            and isinstance(acierto.get("grupo"), str) and linea_base.GRUPO_RE.fullmatch(acierto["grupo"]) is not None
            and isinstance(acierto.get("conteo"), int) and not isinstance(acierto["conteo"], bool) and acierto["conteo"] > 0)


def _vuelta_valida(datos):
    if not isinstance(datos, dict) or "escapes" in datos:
        return False
    if not all(isinstance(datos.get(clave), str) and datos[clave] for clave in ("capa", "id")):
        return False
    if not (isinstance(datos.get("calibracion"), str) and HUELLA_RE.fullmatch(datos["calibracion"])):
        return False
    aciertos = datos.get("aciertos")
    if not isinstance(datos.get("ignora_mayusculas"), bool) or not isinstance(aciertos, list):
        return False
    if not all(_acierto_valido(acierto) for acierto in aciertos):
        return False
    return len({(acierto["ruta"], acierto["grupo"]) for acierto in aciertos}) == len(aciertos)


def vueltas(crudo):
    por_regla = {}
    for texto in decodificar(crudo).split("\n"):
        try:
            datos = json.loads(texto)
        except (ValueError, RecursionError):
            continue
        if _vuelta_valida(datos):
            por_regla.setdefault((datos["capa"], datos["id"]), []).append(datos)
    return por_regla


def _valida(linea):
    escapes = linea.get("escapes") if isinstance(linea, dict) else None
    return (isinstance(escapes, int) and not isinstance(escapes, bool) and escapes >= 0
            and all(isinstance(linea.get(clave), str) and linea[clave] for clave in ("capa", "id", "fecha")))


def _lineas(raiz):
    for texto in decodificar(leer(raiz)).splitlines():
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
