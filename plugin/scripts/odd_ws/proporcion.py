import collections
import os
import re

import matriz
from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import disparos
from odd_ws import friccion
from odd_ws.comun import cargar_por_ruta, decodificar

ErrorDeEntorno = friccion.ErrorDeEntorno
CHEQUEO = "chequeo"
DESCARTE = "descarte"
A_LA_VISTA = 5
SEMBRADA_RE = re.compile(r"\s*(?:[-*+]\s+)?(\S+): sembrada de ")
SIN_MODULO = "la capa %s no tiene %s: sus %d fila(s) de chequeo solo avisan"
NO_CARGA = "la capa %s no carga %s (%s: %s): sus %d fila(s) de chequeo solo avisan"


def _ruta(raiz, relativa):
    return os.path.join(str(raiz), *relativa.split("/"))


def _vivas(raiz, capas):
    if not os.path.lexists(_ruta(raiz, convencion.MATRIZ)):
        return [], []
    prefijos = {datos["rule_prefix"]: nombre for nombre, datos in capas.items() if "rule_prefix" in datos}
    filas, avisos = friccion._filas(raiz, convencion.MATRIZ, prefijos)
    return [fila for fila in filas if fila["destino"] != DESCARTE], avisos


def en_corto(raiz, capas):
    vivas = _vivas(raiz, capas)[0]
    if not vivas:
        return "Reglas guardadas: ninguna todavía."
    nombradas = "; ".join("%s, «%s»" % (fila["id"], fila["resumen"]) for fila in vivas[:A_LA_VISTA])
    return "Reglas guardadas: %d (%s%s)." % (len(vivas), nombradas, "; y %d más" % (len(vivas) - A_LA_VISTA) if len(vivas) > A_LA_VISTA else "")


def _sembradas(raiz):
    try:
        with open(_ruta(raiz, convencion.EVIDENCIA), "rb") as entrada:
            texto = decodificar(entrada.read())
    except FileNotFoundError:
        return set()
    except OSError as exc:
        raise ErrorDeEntorno("no se puede leer %s (%s)" % (convencion.EVIDENCIA, exc.strerror or exc))
    return {marca.group(1) for marca in map(SEMBRADA_RE.match, texto.splitlines()) if marca}


def _fuente(raiz, capa, filas, avisos):
    relativa = convencion.chequeo(capa)
    ruta = _ruta(raiz, relativa)
    if not os.path.isfile(ruta):
        avisos.append(SIN_MODULO % (capa, relativa, filas))
        return None
    try:
        modulo = cargar_por_ruta(ruta, "verificar_capa_modulo_%s" % capa)
    except calibracion.FALLAS_DEL_MODULO as exc:
        avisos.append(NO_CARGA % (capa, relativa, type(exc).__name__, exc, filas))
        return None
    return calibracion.fuente_del_modulo(capa, modulo, ruta)


def _pueden_bloquear(raiz, chequeo, repos, capas, avisos):
    if not chequeo:
        return 0
    por_capa = collections.Counter(fila["capa"] for fila in chequeo)
    fuentes = {capa: _fuente(raiz, capa, filas, avisos) for capa, filas in sorted(por_capa.items())}
    actual = calibracion.registro(raiz)
    pueden = 0
    for fila in chequeo:
        pide_bloqueo = {"id": fila["id"], "modo": "bloqueo", "mensaje": fila["resumen"]}
        if calibracion.modo_efectivo(pide_bloqueo, fuentes[fila["capa"]], actual, repos, capas)["modo"] == "bloqueo":
            pueden += 1
    return pueden


def _las_que_callan(raiz, chequeo):
    saltaron, capas, ediciones = disparos.cuentas(raiz)[0], calibracion.registro(raiz).capas, list(disparos.leer_ediciones(raiz))
    callan = []
    for capa, id_ in sorted((fila["capa"], fila["id"]) for fila in chequeo):
        desde = capas.get(capa, {}).get(id_, {}).get("fecha")
        n = sum(e["capa"] == capa and e["momento"][:10] >= desde for e in ediciones) if desde and (capa, id_) not in saltaron else 0
        callan += ["%s %s en %d %s" % (capa, id_, n, "edición" if n == 1 else "ediciones")] if n else []
    if not callan:
        return []
    return ["nunca saltaron: %s desde que se calibró (o el agente la cumple, o ya no cuida nada: mira si ese código sigue ahí)"
            % ", ".join(callan)]


def resumen(raiz, capas, repos):
    vivas, avisos = _vivas(raiz, capas)
    if not vivas:
        return ["sin filas vivas en %s" % convencion.MATRIZ], avisos
    total = len(vivas)
    por_destino = collections.Counter(fila["destino"] for fila in vivas)
    marcadas = _sembradas(raiz)
    sembradas = sum(1 for fila in vivas if fila["id"] in marcadas)
    chequeo = [fila for fila in vivas if fila["destino"] == CHEQUEO]
    pueden = _pueden_bloquear(raiz, chequeo, repos, capas, avisos)
    destinos = " ".join("%s=%d" % (destino, por_destino[destino]) for destino in matriz.DESTINOS if por_destino[destino])
    return ["filas vivas=%d: %s" % (total, destinos),
            "chequeo: %d de %d filas vivas (%d %%), %d pueden bloquear y %d solo avisan"
            % (len(chequeo), total, round(100 * len(chequeo) / total), pueden, len(chequeo) - pueden),
            *_las_que_callan(raiz, chequeo),
            "sembradas=%d y sin la marca de sembrada=%d" % (sembradas, total - sembradas)], avisos
