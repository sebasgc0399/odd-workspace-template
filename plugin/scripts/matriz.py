import sys

sys.dont_write_bytecode = True

import argparse
import csv
import datetime
import io
import json
import os
import re
from collections import Counter, namedtuple
from pathlib import Path

import config_loader
from odd_ws import capas as convencion
from odd_ws import paquetes
from odd_ws.capas import partir_bloque
from odd_ws.comun import cargar_por_ruta, correr_cli, motivo_sin_instancia, raiz_de_instancia

ENCABEZADO = ["id", "origen", "tipo", "destino", "severidad", "numeros", "resumen", "motivo"]
TIPOS = ("CE", "CC", "PR", "CR", "MT", "META")
DESTINOS = ("chequeo", "pasiva", "skill", "reviewer-PR", "criterios", "evidencia", "descarte", "guard")
LOS_QUE_CORREN = ("chequeo", "pasiva", "guard")
DESTINOS_DE_PAQUETE = ("chequeo", "pasiva", "evidencia", "descarte")
ARCHIVO_DE_PAQUETE = {"chequeo": paquetes.MODULO, "pasiva": paquetes.NO_NEGOCIABLES, "evidencia": paquetes.EVIDENCIA}
SEVERIDADES = ("CRITICAL", "WARNING", "SUGGESTION")

RE_MEMORIA = re.compile(r"memoria:([\w.\-]+)")
RE_SESION = re.compile(r"sesion:([0-9]{4}-[0-9]{2}-[0-9]{2})")
RE_RANGO = re.compile(r"([^@:\\\s]+)(?:@([0-9a-f]{7,40}))?:([0-9]+)-([0-9]+)")
RE_REEMPLAZO = re.compile(r"\s*reemplazada\s+por\b\s*([^\s,;.:()]*)", re.IGNORECASE)
RE_PORQUE = re.compile(r"\s*\(([a-e])\)(?![^\s,;.:])", re.IGNORECASE)
RE_FORMA_ID = re.compile(r"[A-Z][A-Z0-9]*-[0-9]{2,}")
RE_EVIDENCIA = re.compile(r"\W*(%s)\b\W*(.*)" % RE_FORMA_ID.pattern)
VERIFICAR_DE_LA_PLANTILLA = "def verificar(ctx): return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]"
Declaradas = namedtuple("Declaradas", ("ids", "motivo", "solo_ellas"))
Suelta = namedtuple("Suelta", ("clave", "quien", "motivo", "fila"))
Cuadre = namedtuple("Cuadre", ("legible", "filas", "sueltas"))
Escrita = namedtuple("Escrita", ("destino", "resumen", "valores", "propios"))
Escritas = namedtuple("Escritas", ("reglas", "valores"))
NADA_ESCRITO = Escritas({}, frozenset())
COMO_CUADRARLA = ("Una regla que no está en su lugar no corre, aunque la matriz la liste. Arregla el módulo que no carga, o devuelve la regla a su lugar: "
                  "git dice qué commit la quitó. Si la capa cambió de nombre, mueve sus archivos al nuevo. Si una regla ya no va, pon `descarte` en su "
                  "fila y borra su línea de %s." % convencion.EVIDENCIA)


class ErrorEntorno(Exception):
    pass


def lineas_de(texto):
    ls = texto.split("\n")
    if ls and ls[-1] == "":
        ls.pop()
    return [l.rstrip("\r") for l in ls]


def contar_id(id_, texto):
    patron = r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(id_)
    return len(re.findall(patron, texto))


def numero_en_texto(numero, texto):
    patron = r"(?<![0-9])(?<![0-9]\.)%s(?![0-9])(?!\.[0-9])" % re.escape(numero)
    return re.search(patron, texto) is not None


def severidad_en_texto(severidad, texto):
    return re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(severidad), texto) is not None


def segmentos(id_, lineas, ids):
    otros = sorted((i for i in ids if i != id_), key=len, reverse=True)
    re_otros = re.compile(
        r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % "|".join(re.escape(i) for i in otros)) if otros else None
    res = []
    for i, l in enumerate(lineas):
        if contar_id(id_, l) == 0:
            continue
        j = i + 1
        while j < len(lineas) and lineas[j].strip() and not (re_otros and re_otros.search(lineas[j])):
            j += 1
        res.append("\n".join(lineas[i:j]))
    return res


def parsear_origen(ref):
    m = RE_MEMORIA.fullmatch(ref)
    if m:
        return {"tipo": "memoria", "slug": m.group(1), "crudo": ref}
    m = RE_SESION.fullmatch(ref)
    if m:
        try:
            datetime.date.fromisoformat(m.group(1))
        except ValueError:
            raise ValueError("'%s': la fecha no existe" % ref) from None
        return {"tipo": "sesion", "fecha": m.group(1), "crudo": ref}
    m = RE_RANGO.fullmatch(ref)
    if not m:
        raise ValueError("'%s' no es <ruta>:<ini>-<fin>, <ruta>@<hash>:<ini>-<fin>, memoria:<slug> ni sesion:<AAAA-MM-DD>" % ref)
    ruta, hash_, ini, fin = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
    if ruta.startswith("/") or ".." in ruta.split("/"):
        raise ValueError("'%s': la ruta debe ser relativa a la raiz" % ref)
    if ini < 1 or ini > fin:
        raise ValueError("'%s': el rango es 1-based con ini <= fin" % ref)
    return {"tipo": "rango", "ruta": ruta, "hash": hash_, "ini": ini, "fin": fin, "crudo": ref}


def _re_id(prefijos):
    if not prefijos:
        return None, "ninguna capa declara rule_prefix"
    alternativas = "|".join(re.escape(p) for p in prefijos)
    return re.compile(r"(%s)-[0-9]{2,}" % alternativas), "^(%s)-[0-9]{2,}$" % alternativas


def _errores_fila(reg, vistos, n, prefijos, re_id, forma, destinos=DESTINOS):
    errores = []
    d = dict(zip(ENCABEZADO, reg))
    capa, origenes, numeros = None, [], []

    if re_id is not None and re_id.fullmatch(d["id"]):
        capa = prefijos[d["id"].split("-")[0]]
        if d["id"] in vistos:
            errores.append("id duplicado '%s' (ya en fila %d)" % (d["id"], vistos[d["id"]]))
        else:
            vistos[d["id"]] = n
    else:
        errores.append("id '%s' no cumple %s" % (d["id"], forma))

    if not d["origen"]:
        errores.append("origen vacio")
    else:
        for pieza in d["origen"].split(";"):
            try:
                o = parsear_origen(pieza)
            except ValueError as exc:
                errores.append("origen: %s" % exc)
                continue
            if o["tipo"] == "rango" and o["hash"] is None:
                errores.append("origen: '%s' sin @hash: todo rango se fija a un commit "
                               "(<ruta>@<hash>:<ini>-<fin>); solo memoria: y sesion: van sin hash" % pieza)
            origenes.append(o)
    if d["tipo"] not in TIPOS:
        errores.append("tipo '%s' no es %s" % (d["tipo"], "|".join(TIPOS)))
    if d["destino"] not in destinos:
        errores.append("destino '%s' no es %s" % (d["destino"], "|".join(destinos)))
    if d["severidad"] and d["severidad"] not in SEVERIDADES:
        errores.append("severidad '%s' no es %s (o vacia)" % (d["severidad"], "|".join(SEVERIDADES)))
    if d["numeros"]:
        numeros = d["numeros"].split(";")
        if any(not p.strip() for p in numeros):
            errores.append("numeros '%s' tiene una pieza vacia" % d["numeros"])
    if not d["resumen"].strip():
        errores.append("resumen vacio")
    if not d["motivo"].strip():
        errores.append("motivo vacio")

    if errores:
        return None, errores
    d.update({"n": n, "capa": capa, "origenes": origenes, "numeros": numeros})
    return d, []


def _registros(texto):
    lector = csv.reader(io.StringIO(texto, newline=""))
    registros, previa = [], 0
    for reg in lector:
        registros.append((previa + 1, reg))
        previa = lector.line_num
    return [(n, reg) for n, reg in registros if reg]


def cargar_matriz(texto, prefijos, destinos=DESTINOS):
    try:
        registros = _registros(texto)
    except csv.Error as exc:
        return [], [(1, "csv ilegible: %s" % exc)]
    if not registros:
        return [], [(1, "archivo vacio: falta el encabezado %s" % ",".join(ENCABEZADO))]
    n0, cabecera = registros[0]
    if cabecera != ENCABEZADO:
        bom = " (empieza con BOM: tiene que ser UTF-8 sin BOM)" if cabecera and cabecera[0].startswith("﻿") else ""
        return [], [(n0, "encabezado distinto de %s%s" % (",".join(ENCABEZADO), bom))]
    re_id, forma = _re_id(prefijos)
    filas, errores, vistos = [], [], {}
    for n, reg in registros[1:]:
        if len(reg) != len(ENCABEZADO):
            errores.append((n, "%d columnas en vez de %d" % (len(reg), len(ENCABEZADO))))
            continue
        fila, errs = _errores_fila(reg, vistos, n, prefijos, re_id, forma, destinos)
        errores += [(n, e) for e in errs]
        if fila:
            filas.append(fila)
    return filas, errores


def archivos_destino(destino, capa, archivos, paquete=None):
    if paquete is not None:
        if destino not in ARCHIVO_DE_PAQUETE:
            return [], None
        canon = "%s/%s" % (paquete, ARCHIVO_DE_PAQUETE[destino])
        return [r for r in [canon] if r in archivos], canon
    if destino == "chequeo":
        canon = convencion.chequeo(capa)
        cand = [canon]
    elif destino in ("pasiva", "skill"):
        canon = convencion.skill(capa)
        cand = [canon]
    elif destino == "reviewer-PR":
        canon = convencion.revisor(capa)
        cand = [canon]
    elif destino == "evidencia":
        canon = convencion.EVIDENCIA
        cand = [canon]
    elif destino == "guard":
        canon = convencion.GUARDS
        cand = [canon]
    elif destino == "criterios":
        canon = convencion.CRITERIOS_SKILL
        refs = convencion.CRITERIOS_REFS
        cand = [canon] + sorted(r for r in archivos
                                if r.startswith(refs) and r.endswith(".md") and "/" not in r[len(refs):])
    else:
        return [], None
    return [r for r in cand if r in archivos], canon


def todos_los_destinos(capa, archivos, paquete=None):
    res = []
    for d in ("chequeo", "pasiva", "skill", "reviewer-PR", "criterios", "evidencia", "guard"):
        for r in archivos_destino(d, capa, archivos, paquete)[0]:
            if r not in res:
                res.append(r)
    return res


def _guards_rotos(texto):
    try:
        convencion.guards_de(json.loads(texto.lstrip("﻿")))
    except ValueError as exc:
        return "no se puede leer como JSON: %s" % exc
    except convencion.GuardsRotos as exc:
        return str(exc)
    return None


def _alcance(destino, ruta, archivos, paquete=None):
    ls = lineas_de(archivos[ruta])
    roto = _guards_rotos(archivos[ruta]) if destino == "guard" and paquete is None else None
    if roto:
        return [], "%s esta roto: %s" % (ruta, roto)
    if destino not in ("pasiva", "skill") or paquete is not None:
        return ls, None
    dentro, fuera, estado = partir_bloque(ls)
    if destino == "pasiva":
        if estado == "ausente":
            return [], "%s no tiene el bloque %s" % (ruta, convencion.MARCA_ABRE)
        if estado == "abierto":
            return [], "en %s el bloque %s no se cierra con %s" % (ruta, convencion.MARCA_ABRE, convencion.MARCA_CIERRA)
        return dentro, None
    return fuera, None


_ZONA = {"pasiva": " (dentro del bloque no-negociables)", "skill": " (fuera del bloque no-negociables)"}


def _zona(destino, paquete):
    return "" if paquete is not None else _ZONA.get(destino, "")


def _declaradas(raiz, filas, capa, archivos):
    from odd_ws import calibracion

    relativa = convencion.chequeo(capa)
    if relativa not in archivos or not any(f["capa"] == capa and f["destino"] == "chequeo" for f in filas):
        return None
    try:
        modulo = cargar_por_ruta(str(Path(raiz) / relativa), "modulo_de_la_matriz_%s" % capa)
        ids = [regla.id for regla in getattr(modulo, "REGLAS", None) or ()]
    except (Exception, SystemExit) as exc:
        return Declaradas([], "%s no carga: %s: %s" % (relativa, type(exc).__name__, exc), True)
    texto = " ".join(archivos[relativa].split())
    return Declaradas(ids, None, calibracion.funciones_por_regla(modulo) is not None
                      or VERIFICAR_DE_LA_PLANTILLA in texto and texto.count("def verificar(ctx") == 1)


def verificar_destinos(filas, capa, archivos, paquete=None, declaradas=None):
    fallas, pendientes = [], []
    for f in filas:
        if f["capa"] != capa:
            continue
        id_, destino = f["id"], f["destino"]
        if destino == "descarte":
            for ruta in todos_los_destinos(capa, archivos, paquete):
                if contar_id(id_, archivos[ruta]):
                    fallas.append("FALLA %s: descarte aparece en %s" % (id_, ruta))
            continue
        existentes, canon = archivos_destino(destino, capa, archivos, paquete)
        if not existentes:
            if paquete is None and destino in LOS_QUE_CORREN:
                fallas.append("FALLA %s: %s no existe" % (id_, canon))
            else:
                pendientes.append("PENDIENTE %s: %s no existe todavia" % (id_, canon))
            continue
        total, problema, donde = 0, None, ", ".join(existentes) + _zona(destino, paquete)
        if destino == "chequeo" and declaradas is not None and (declaradas.solo_ellas or id_ in declaradas.ids):
            total, problema, donde = declaradas.ids.count(id_), declaradas.motivo, "REGLAS de " + canon
        else:
            for ruta in existentes:
                ls, problema = _alcance(destino, ruta, archivos, paquete)
                if problema:
                    break
                total += contar_id(id_, "\n".join(ls))
        if problema:
            fallas.append("FALLA %s: %s" % (id_, problema))
        elif total == 0:
            fallas.append("FALLA %s: no aparece en %s" % (id_, donde))
        elif total > 1:
            fallas.append("FALLA %s: aparece %d veces en %s (debe ser exactamente 1)" % (id_, total, donde))
    return fallas, pendientes


def verificar_severidad(filas, capa, archivos, paquete=None):
    fallas, pendientes = [], []
    ids = {f["id"] for f in filas}
    for f in filas:
        if f["capa"] != capa or f["destino"] == "descarte" or not (f["severidad"] or f["numeros"]):
            continue
        id_ = f["id"]
        existentes, canon = archivos_destino(f["destino"], capa, archivos, paquete)
        if not existentes:
            pendientes.append("PENDIENTE %s: %s no existe todavia" % (id_, canon))
            continue
        candidatos, problema = [], None
        for ruta in existentes:
            ls, problema = _alcance(f["destino"], ruta, archivos, paquete)
            if problema:
                break
            candidatos += [(ruta, s) for s in segmentos(id_, ls, ids)]
        if problema:
            fallas.append("FALLA %s: %s" % (id_, problema))
            continue
        if not candidatos:
            fallas.append("FALLA %s: no aparece en %s%s"
                          % (id_, ", ".join(existentes), _zona(f["destino"], paquete)))
            continue
        mejor = None
        for ruta, seg in candidatos:
            faltan = []
            if f["severidad"] and not severidad_en_texto(f["severidad"], seg):
                faltan.append("severidad %s" % f["severidad"])
            faltan += ["numero %s" % n for n in f["numeros"] if not numero_en_texto(n, seg)]
            if mejor is None or len(faltan) < len(mejor[1]):
                mejor = (ruta, faltan)
            if not faltan:
                break
        if mejor[1]:
            fallas.append("FALLA %s: el segmento en %s no contiene %s" % (id_, mejor[0], ", ".join(mejor[1])))
    return fallas, pendientes


def reemplazo_de(motivo):
    m = RE_REEMPLAZO.match(motivo)
    return None if m is None else m.group(1)


def porque_de(motivo):
    m = RE_PORQUE.match(motivo)
    return None if m is None else m.group(1).lower()


def verificar_porques(filas, capa):
    return ["FALLA %s: el motivo empieza con '(%s)', el porque de una fila que no es chequeo, pero su destino es chequeo"
            % (f["id"], porque_de(f["motivo"])) for f in filas
            if f["capa"] == capa and f["destino"] == "chequeo" and porque_de(f["motivo"]) is not None]


def verificar_reemplazos(filas, capa):
    por_id = {f["id"]: f for f in filas}
    fallas = []
    for f in filas:
        objetivo = reemplazo_de(f["motivo"]) if f["capa"] == capa else None
        if objetivo is None:
            continue
        id_ = f["id"]
        if f["destino"] != "descarte":
            fallas.append("FALLA %s: el motivo empieza con 'reemplazada por', la marca de una regla retirada, "
                          "pero su destino es %s y no descarte" % (id_, f["destino"]))
            continue
        if not RE_FORMA_ID.fullmatch(objetivo):
            fallas.append("FALLA %s: el motivo empieza con 'reemplazada por' y no sigue un ID: "
                          "la forma es 'reemplazada por <ID>'" % id_)
            continue
        siguiente = por_id.get(objetivo)
        if siguiente is None:
            fallas.append("FALLA %s: reemplazada por %s, que no esta en la matriz" % (id_, objetivo))
            continue
        if siguiente["capa"] != capa:
            fallas.append("FALLA %s: reemplazada por %s, que es de la capa %s y no de %s"
                          % (id_, objetivo, siguiente["capa"], capa))
            continue
        if siguiente["destino"] == "descarte" and reemplazo_de(siguiente["motivo"]) is None:
            fallas.append("FALLA %s: reemplazada por %s, que es un descarte sin reemplazo" % (id_, objetivo))
            continue
        cadena = [id_]
        while siguiente is not None and siguiente["capa"] == capa and siguiente["destino"] == "descarte":
            if siguiente["id"] in cadena:
                fallas.append("FALLA %s: la cadena de reemplazos %s vuelve a %s sin llegar a una regla viva"
                              % (id_, ", ".join(cadena), siguiente["id"]))
                break
            cadena.append(siguiente["id"])
            siguiente = por_id.get(reemplazo_de(siguiente["motivo"]) or "")
    return fallas


def leer_texto(ruta):
    return Path(ruta).read_bytes().decode("utf-8", errors="replace")


def cargar_archivos(raiz, nombres_de_capas):
    raiz = Path(raiz)
    rutas = [convencion.EVIDENCIA, convencion.CRITERIOS_SKILL, convencion.GUARDS]
    for capa in nombres_de_capas:
        rutas += [convencion.chequeo(capa), convencion.skill(capa), convencion.revisor(capa)]
    carpeta = raiz / convencion.CRITERIOS_REFS
    if carpeta.is_dir():
        rutas += sorted("%s%s" % (convencion.CRITERIOS_REFS, p.name) for p in carpeta.glob("*.md") if p.is_file())
    return {r: leer_texto(raiz / r) for r in rutas if (raiz / r).is_file()}


def cargar_archivos_del_paquete(raiz, carpeta):
    rutas = ["%s/%s" % (carpeta, nombre) for nombre in ARCHIVO_DE_PAQUETE.values()]
    return {r: leer_texto(Path(raiz) / r) for r in rutas if (Path(raiz) / r).is_file()}


def _decodificada(crudo, prefijos, destinos):
    try:
        return cargar_matriz(crudo.decode("utf-8"), prefijos, destinos)
    except UnicodeDecodeError:
        return [], [(1, "no es UTF-8 valido")]


def _los_destinos(raiz, filas, capa, archivos, paquete=None):
    fallas, pendientes = verificar_destinos(filas, capa, archivos, paquete, None if paquete else _declaradas(raiz, filas, capa, archivos))
    return fallas + verificar_reemplazos(filas, capa) + verificar_porques(filas, capa), pendientes


def _sin_saber(filas, capa, declaradas, lo_que_no_carga):
    if declaradas is None or declaradas.solo_ellas and (lo_que_no_carga or declaradas.motivo is None):
        return set()
    return {f["id"] for f in filas if f["capa"] == capa and f["destino"] == "chequeo" and f["id"] not in declaradas.ids}


def cuadre(raiz, lo_que_no_carga=True, capa=None):
    ruta = Path(raiz) / convencion.MATRIZ
    if not ruta.is_file():
        return Cuadre(True, frozenset(), [])
    prefijos = {datos["rule_prefix"]: nombre for nombre, datos in config_loader.capas(raiz).items() if "rule_prefix" in datos}
    crudo = ruta.read_bytes()
    filas, errores = _decodificada(crudo, prefijos, DESTINOS)
    if any(n == 1 for n, _ in errores):
        return Cuadre(False, frozenset(), [Suelta("", "fila %d" % n, motivo, ()) for n, motivo in errores])
    crudas = {n: tuple(reg) for n, reg in _registros(crudo.decode("utf-8"))}
    sueltas = [Suelta(crudas[n], "fila %d" % n, motivo, crudas[n]) for n, motivo in errores]
    las_capas = list(prefijos.values()) if capa is None else [capa]
    archivos, por_id = cargar_archivos(raiz, sorted(las_capas)), {f["id"]: crudas[f["n"]] for f in filas}
    for capa in las_capas:
        declaradas = _declaradas(raiz, filas, capa, archivos)
        sin_saber = _sin_saber(filas, capa, declaradas, lo_que_no_carga)
        fallas = verificar_destinos([f for f in filas if f["id"] not in sin_saber], capa, archivos, None, declaradas)[0]
        for falla in fallas + verificar_reemplazos(filas, capa) + verificar_porques(filas, capa):
            quien, _, motivo = falla.removeprefix("FALLA ").partition(": ")
            sueltas.append(Suelta(quien, quien, motivo, por_id[quien]))
    return Cuadre(True, frozenset(crudas.values()), sueltas)


def lo_que_descuadra(ahora, antes):
    if not antes or not all(uno.legible for uno in antes):
        return []
    viejas, estaban = {una.clave for uno in antes for una in uno.sueltas}, {fila for uno in antes for fila in uno.filas}
    return [una for una in ahora.sueltas if una.clave not in viejas and (una.fila not in estaban or una.fila[3:4] != ("descarte",))]


def lo_escrito(raiz):
    ruta, notas = Path(raiz) / convencion.MATRIZ, {}
    if not ruta.is_file():
        return None
    try:
        filas = [fila for _, fila in _registros(leer_texto(ruta)) if len(fila) == len(ENCABEZADO) and RE_FORMA_ID.fullmatch(fila[0])]
    except csv.Error:
        return None
    evidencia = Path(raiz) / convencion.EVIDENCIA
    for nota in filter(None, map(RE_EVIDENCIA.match, lineas_de(leer_texto(evidencia)) if evidencia.is_file() else ())):
        notas.setdefault(nota.group(1), []).append(nota.group(2))

    def valores(**campos):
        return {(que, " ".join(texto.split())) for que, texto in campos.items() if texto.strip()}

    veces = Counter(fila[0] for fila in filas)
    suyos = [valores(resumen=fila[6], motivo=fila[7], evidencia=" ".join(sorted(notas.get(fila[0], ())))) for fila in filas]
    repetidos = {valor for valor, n in Counter(valor for de_la_fila in suyos for valor in de_la_fila).items() if n > 1}
    return Escritas({fila[0]: Escrita(fila[3], fila[6], de_la_fila, de_la_fila - repetidos or de_la_fila)
                     for fila, de_la_fila in zip(filas, suyos) if veces[fila[0]] == 1}, set().union(*suyos))


def donde_quedo(id_, regla, hoy):
    suya = hoy.reglas.get(id_) if hoy is not None else None
    if regla is None or suya is not None and (suya.destino == "descarte" or suya.valores & regla.valores):
        return id_
    return next((otra for otra, suya in hoy.reglas.items() if suya.valores & regla.propios), None)


def las_que_se_pierden(hoy, lados, comun):
    lados, comun, perdidas = [lado or NADA_ESCRITO for lado in lados], comun or NADA_ESCRITO, {}
    for n, lado in enumerate(lados):
        for id_, regla in lado.reglas.items():
            suya, de_su_id = hoy.reglas.get(id_), regla.valores if len(lados) == 1 or id_ in comun.reglas else regla.propios
            sigue = regla.destino == "descarte" or suya is not None and (suya.destino == "descarte" or suya.valores & de_su_id) or regla.propios & hoy.valores
            ya_no_estaba = regla.propios & comun.valores and not all(regla.propios & uno.valores for uno in lados)
            if not (sigue or ya_no_estaba):
                perdidas.setdefault((id_, regla.resumen), n)
    return [(id_, resumen, n) for (id_, resumen), n in perdidas.items()]


def en_lineas(sueltas):
    por_motivo = {}
    for una in sueltas:
        por_motivo.setdefault(una.motivo, []).append(una.quien)
    return ["%s: %s" % (", ".join(quienes), motivo) for motivo, quienes in por_motivo.items()]


def _reportar(raiz, filas, errores, archivos, capa, modo, paquete=None, prefijo=""):
    fallas, pendientes = [], []
    if not any(n == 1 for n, _ in errores):
        fallas, pendientes = (_los_destinos(raiz, filas, capa, archivos(), paquete) if modo == "destinos"
                              else verificar_severidad(filas, capa, archivos(), paquete))
    filas = [f for f in filas if f["capa"] == capa]
    for n, msg in errores:
        print("%sESQUEMA fila %d: %s" % (prefijo, n, msg))
    for linea in fallas + pendientes:
        print(prefijo + linea)
    print("%sRESUMEN %s: filas=%d esquema=%d fallas=%d pendientes=%d"
          % (prefijo, modo, len(filas), len(errores), len(fallas), len(pendientes)))
    return bool(errores or fallas)


def validar_paquete(raiz, paquete, capa, modo):
    carpeta = paquetes.carpeta(paquete.nombre)
    relativa = "%s/%s" % (carpeta, paquetes.MATRIZ)
    try:
        crudo = (Path(raiz) / relativa).read_bytes()
    except OSError as exc:
        filas, errores = [], [(1, "no se puede leer %s (%s)" % (relativa, exc.strerror or exc))]
    else:
        filas, errores = _decodificada(crudo, {paquete.prefijo: capa}, DESTINOS_DE_PAQUETE)
    return _reportar(raiz, filas, errores, lambda: cargar_archivos_del_paquete(raiz, carpeta), capa, modo, carpeta,
                     "paquete %s: " % paquete.nombre)


def _paquetes_de(raiz, capa):
    try:
        return paquetes.de_la_capa(paquetes.leer_lock_contra(raiz, config_loader.capas(raiz)) or {}, capa)
    except paquetes.LockRoto as exc:
        raise ErrorEntorno("%s roto: %s" % (paquetes.LOCK, exc))


def _prefijos(raiz, capa):
    if not (Path(raiz) / config_loader.NOMBRE).is_file():
        raise ErrorEntorno("no hay %s en %s" % (config_loader.NOMBRE, raiz))
    try:
        declaradas = config_loader.capas(raiz)
    except config_loader.ConfigRota as exc:
        raise ErrorEntorno("%s roto: %s" % (config_loader.NOMBRE, exc))
    if capa not in declaradas:
        raise ErrorEntorno("la capa %s no esta declarada en %s (capas: %s)"
                           % (capa, config_loader.NOMBRE, ", ".join(declaradas)))
    if "rule_prefix" not in declaradas[capa]:
        raise ErrorEntorno("la capa %s no tiene rule_prefix en %s: sin prefijo no tiene matriz"
                           % (capa, config_loader.NOMBRE))
    return {datos["rule_prefix"]: nombre for nombre, datos in declaradas.items() if "rule_prefix" in datos}


def construir_parser():
    p = argparse.ArgumentParser(prog="matriz.py", allow_abbrev=False,
                                description="Valida la matriz de reglas de la instancia contra sus destinos y, con paquetes "
                                            "de la capa en %s, la de cada paquete contra sus propios archivos (destinos "
                                            "%s; sus lineas empiezan con 'paquete <nombre>:'). Solo lectura."
                                            % (paquetes.LOCK, "|".join(DESTINOS_DE_PAQUETE)))
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--destinos", dest="modo", action="store_const", const="destinos",
                      help="cada regla de la capa aparece una vez en su destino. Un chequeo se busca en las REGLAS que carga su modulo, y no en "
                      "su texto (sin REGLAS, por su texto); si falta el archivo de un chequeo, una pasiva o un guard, es una FALLA, porque esa "
                      "regla no corre, y el de otro destino queda PENDIENTE")
    modo.add_argument("--severidad", dest="modo", action="store_const", const="severidad",
                      help="severidad y numeros presentes en el segmento del ID")
    p.add_argument("--capa", required=True, help="capa declarada en workspace.config.json, con rule_prefix")
    p.add_argument("--raiz", help="raiz de la instancia (por defecto, la de la sesion)")
    p.add_argument("--matriz", help="CSV de la matriz (por defecto <raiz>/%s)" % convencion.MATRIZ)
    return p


def main(argv=None):
    try:
        args = construir_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        raiz = args.raiz or raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise ErrorEntorno(motivo_sin_instancia(os.environ, os.getcwd(),
                                                    "no hay %s en la carpeta de la sesion ni en sus padres (pasa --raiz)" % config_loader.NOMBRE))
        prefijos = _prefijos(raiz, args.capa)
        de_paquetes = _paquetes_de(raiz, args.capa)
        matriz = Path(args.matriz) if args.matriz else Path(raiz) / convencion.MATRIZ
        try:
            crudo = matriz.read_bytes()
        except OSError as exc:
            raise ErrorEntorno("no se puede leer la matriz %s (%s)" % (matriz, exc.strerror or exc))
    except ErrorEntorno as exc:
        print("matriz: %s" % exc, file=sys.stderr)
        return 2
    filas, errores = _decodificada(crudo, prefijos, DESTINOS)
    malo = _reportar(raiz, filas, errores, lambda: cargar_archivos(raiz, sorted(set(prefijos.values()))), args.capa, args.modo)
    for paquete in de_paquetes:
        malo = validar_paquete(raiz, paquete, args.capa, args.modo) or malo
    return 1 if malo else 0


if __name__ == "__main__":
    correr_cli(main, "matriz")
