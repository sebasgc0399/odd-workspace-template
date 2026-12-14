import collections
import json
import os
import re
from pathlib import Path

import matriz
import podar_revision
import rescatar
from odd_ws import auditoria_de_ramas, capas, disparos, entregas, paquetes
from odd_ws.comun import decodificar
from recibo import CARPETA_RE

HALLAZGO_RE = re.compile(r"\s*(?:[-*+]\s+|[0-9]+[.)]\s+)?(?:\*\*|__)?\[(?:CRITICAL|WARNING|SUGGESTION)\](?:\*\*|__)?\s+(\S.*)",
                         re.IGNORECASE)
SIN_ID_RE = re.compile(r"sin\s+id(?![\w-])", re.IGNORECASE)
CERCO_RE = re.compile(r"\s*(```|~~~)")
VUELTA_RE = re.compile(r"(.+)-r[0-9]+")
ADORNOS = "`*_()[]:,;."
ADORNOS_DE_LA_UBICACION = " 	`*_"
SEPARADOR = "—"
REPORTES = "*.md"
SIN_REVISIONES = "sin revisiones en %d ticket(s): no hay fricción que contar"
POR_RECHEQUEOS = "señalada: pidió %d rechequeos o más, así que su texto puede ser ambiguo o a su molde le falta un ejemplo"
RECAIDAS = "recaídas: %d hallazgo(s) citan %d regla(s) que no están en descarte: %s"
POR_COSTO = "señalado: sus rechequeos cuestan más que su primera revisión, así que hay una regla o un molde que aclarar"
NO_ES_UN_TICKET = "%%s no es un ticket de la instancia (una carpeta de %s/ con su %s, que no sea %s)" % (
    capas.TICKETS, capas.INDICE, os.path.basename(capas.TICKET_PLANTILLA_DIR))
ROTO = object()

Friccion = collections.namedtuple("Friccion", "tickets rondas rechequeos citas revisores fallas")


class ErrorDeEntorno(Exception):
    pass


def _ubicacion(texto):
    return texto.split(SEPARADOR, 1)[0].strip(ADORNOS_DE_LA_UBICACION)


def _cita(resto):
    sin_adornos = resto.lstrip(ADORNOS)
    sin_id = SIN_ID_RE.match(sin_adornos)
    if sin_id:
        return None, _ubicacion(sin_adornos[sin_id.end():])
    partes = resto.split(None, 1)
    pieza = partes[0].strip(ADORNOS).upper()
    if matriz.RE_FORMA_ID.fullmatch(pieza):
        return pieza, _ubicacion(partes[1] if len(partes) > 1 else "")
    return None, _ubicacion(resto)


def hallazgos(texto):
    citados, cerco = [], None
    for linea in texto.splitlines():
        marca = CERCO_RE.match(linea)
        if marca:
            cerco = None if cerco == marca.group(1) else cerco or marca.group(1)
            continue
        encontrado = None if cerco else HALLAZGO_RE.fullmatch(linea)
        if encontrado:
            citados.append(_cita(encontrado.group(1)))
    return citados


def revisor(corrida):
    tipo = corrida.get("agentType")
    if isinstance(tipo, str) and tipo:
        return tipo
    nombre = corrida.get("corrida")
    if isinstance(nombre, str) and nombre:
        vuelta = VUELTA_RE.fullmatch(nombre)
        return vuelta.group(1) if vuelta else nombre
    return str(corrida.get("agente"))


def _filas(raiz, relativa, prefijos, destinos=matriz.DESTINOS):
    try:
        texto = (Path(raiz) / relativa).read_bytes().decode("utf-8")
    except OSError as exc:
        raise ErrorDeEntorno("no se puede leer la matriz %s (%s)" % (relativa, exc.strerror or exc))
    except UnicodeDecodeError:
        raise ErrorDeEntorno("la matriz %s no es UTF-8 válido" % relativa)
    filas, errores = matriz.cargar_matriz(texto, prefijos, destinos)
    ilegible = [mensaje for n, mensaje in errores if n == 1]
    if ilegible:
        raise ErrorDeEntorno("la matriz %s es ilegible: %s" % (relativa, "; ".join(ilegible)))
    return filas, ["matriz fila %d: %s (no cuenta como regla)" % error for error in errores]


def ids_de_la_matriz(raiz, declaradas, lock):
    prefijos = {datos["rule_prefix"]: nombre for nombre, datos in declaradas.items() if "rule_prefix" in datos}
    filas, avisos = _filas(raiz, capas.MATRIZ, prefijos)
    reglas = dict.fromkeys(fila["id"] for fila in filas)
    vivas = _vivas(filas)
    de_las_capas = [paquete for capa in declaradas for paquete in paquetes.de_la_capa(lock, capa)]
    for paquete in de_las_capas:
        relativa = "%s/%s" % (paquetes.carpeta(paquete.nombre), paquetes.MATRIZ)
        try:
            filas, errores = _filas(raiz, relativa, {paquete.prefijo: paquete.capa}, matriz.DESTINOS_DE_PAQUETE)
        except ErrorDeEntorno as exc:
            avisos.append("paquete %s: %s: sus IDs van fuera de la matriz" % (paquete.nombre, exc))
            continue
        reglas.update((fila["id"], paquete.nombre) for fila in filas)
        vivas |= _vivas(filas)
        avisos += ["paquete %s: %s" % (paquete.nombre, error) for error in errores]
    return reglas, avisos, vivas


def _vivas(filas):
    return {fila["id"] for fila in filas if fila["destino"] != "descarte"}


def tickets_de_la_instancia(raiz):
    relativas = sorted(entregas.activos(raiz) + auditoria_de_ramas.archivados(raiz))
    return [("%s/%s" % (capas.TICKETS, relativa), os.path.join(str(raiz), capas.TICKETS, *relativa.split("/")))
            for relativa in relativas]


def _carpeta(ruta):
    return os.path.normcase(os.path.realpath(ruta))


def tickets_dados(raiz, tickets):
    de_la_instancia = {_carpeta(ruta) for _, ruta in tickets_de_la_instancia(raiz)}
    elegidos, vistas = [], set()
    for ticket in tickets:
        carpeta = _carpeta(ticket)
        if carpeta not in de_la_instancia:
            raise ErrorDeEntorno(NO_ES_UN_TICKET % ticket)
        if carpeta not in vistas:
            vistas.add(carpeta)
            elegidos.append((ticket, ticket))
    return elegidos


def disparos_por_id(raiz):
    if not disparos.existe(raiz):
        return None
    por_id = {}
    for (_, id_), cuenta in disparos.cuentas(raiz)[0].items():
        suma = por_id.setdefault(id_.upper(), collections.Counter())
        for evento in disparos.EVENTOS:
            suma[evento] += cuenta[evento]
    return por_id


def _previo_propio(revision, nombre):
    try:
        with open(os.path.join(revision, nombre, podar_revision.RECIBO), encoding="utf-8-sig") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return ROTO
    previo = datos.get("previo") if isinstance(datos, dict) else ROTO
    if previo is None:
        return None
    prefijo = podar_revision.REVISION + "/"
    if isinstance(previo, str) and previo.startswith(prefijo) and CARPETA_RE.fullmatch(previo[len(prefijo):]):
        return previo[len(prefijo):]
    return ROTO


def _en_un_ciclo(nombre, propios):
    vistas, actual = set(), propios[nombre]
    while actual in propios and actual not in vistas:
        if actual == nombre:
            return True
        vistas.add(actual)
        actual = propios[actual]
    return False


def _previo(revision, nombre, nombres, propios, donde, fallas):
    try:
        cadena = podar_revision.cadena_previo(revision, nombre)
    except podar_revision.ErrorDeUso as exc:
        if not propios:
            propios.update((n, _previo_propio(revision, n)) for n in nombres)
        if propios[nombre] in propios and not _en_un_ciclo(nombre, propios):
            return propios[nombre]
        fallas.append("%s no se cuenta: %s" % (donde, exc))
        return ROTO
    return cadena[1] if len(cadena) > 1 else None


def _ronda(revision, nombre, previo, donde, fallas):
    corridas = Path(revision) / nombre / podar_revision.CORRIDAS
    por_revisor = {}
    for reporte in sorted(r for r in corridas.glob(REPORTES) if r.is_file()):
        try:
            citas = hallazgos(decodificar(reporte.read_bytes()))
        except OSError as exc:
            fallas.append("%s/%s/%s no se cuenta: %s" % (donde, podar_revision.CORRIDAS, reporte.name, exc))
            continue
        por_revisor.setdefault(revisor({"corrida": reporte.stem}), set()).update(citas)
    citados = [id_ for citas in por_revisor.values() for id_, _ in citas]
    costo, avisos = corridas / rescatar.COSTO, []
    medida = rescatar.medida_del_costo(costo, avisos) if costo.is_file() else None
    fallas += ["el costo de %s no se cuenta: %s" % (donde, aviso) for aviso in avisos]
    return {"previo": previo, "citados": citados, "costo": medida}


def _rondas_del_ticket(donde, ruta, fallas):
    revision = os.path.join(ruta, podar_revision.REVISION)
    try:
        nombres = sorted(n for n in os.listdir(revision) if CARPETA_RE.fullmatch(n) and os.path.isdir(os.path.join(revision, n)))
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except OSError as exc:
        fallas.append("%s/%s no se pudo leer: %s" % (donde, podar_revision.REVISION, exc))
        return {}
    leidas, propios = {}, {}
    for nombre in nombres:
        lugar = "%s/%s/%s" % (donde, podar_revision.REVISION, nombre)
        previo = _previo(revision, nombre, nombres, propios, lugar, fallas)
        if previo is not ROTO:
            leidas[nombre] = _ronda(revision, nombre, previo, lugar, fallas)
    return leidas


def contar(tickets):
    citas, revisores, fallas = {}, {}, []
    rondas = rechequeos = 0
    for donde, ruta in tickets:
        leidas = _rondas_del_ticket(donde, ruta, fallas)
        previos = {leida["previo"] for leida in leidas.values()}
        for nombre, leida in leidas.items():
            rondas += 1
            rechequeos += leida["previo"] is not None
            for clave, n in collections.Counter(leida["citados"]).items():
                cuenta = citas.setdefault(clave, [0, 0])
                cuenta[0] += n
                cuenta[1] += nombre in previos
            for corrida in (leida["costo"] or {}).get("con_uso", []):
                tokens = rescatar.tokens(corrida["costo"])
                if tokens is not None:
                    revisores.setdefault(revisor(corrida), [0, 0])[leida["previo"] is not None] += tokens
    return Friccion(len(tickets), rondas, rechequeos, citas, revisores, fallas)


def _orden(par):
    clave, (hallados, rechequeos) = par
    return -rechequeos, -hallados, clave


def _en_miles(n):
    return "{:,}".format(n).replace(",", " ")


def _reglas(friccion, ids, por_id, senalar_desde):
    salida, senaladas = [], False
    for clave, (hallados, rechequeos) in sorted(((c, v) for c, v in friccion.citas.items() if c in ids), key=_orden):
        de_un_paquete = "" if ids[clave] is None else " (paquete %s)" % ids[clave]
        linea = "%s%s rechequeos=%d hallazgos=%d" % (clave, de_un_paquete, rechequeos, hallados)
        if por_id is not None:
            cuenta = por_id.get(clave, {})
            linea += " disparos: bloqueos=%d avisos=%d corregidos=%d" % tuple(cuenta.get(evento, 0) for evento in disparos.EVENTOS)
        if rechequeos >= senalar_desde:
            linea, senaladas = linea + " (señalada)", True
        salida.append(linea)
    fuera = sorted(((c, v) for c, v in friccion.citas.items() if c is not None and c not in ids), key=_orden)
    salida += ["fuera de la matriz: %s rechequeos=%d hallazgos=%d" % (clave, rechequeos, hallados)
               for clave, (hallados, rechequeos) in fuera]
    if None in friccion.citas:
        hallados, rechequeos = friccion.citas[None]
        salida.append("sin ID: rechequeos=%d hallazgos=%d" % (rechequeos, hallados))
    if not friccion.citas:
        salida.append("sin hallazgos en sus reportes")
    return salida + ([POR_RECHEQUEOS % senalar_desde] if senaladas else [])


def _revisores(friccion):
    if not friccion.revisores:
        return ["sin costo medido en sus rondas"]
    salida, senalados = ["tokens por revisor, de la primera revisión y de los rechequeos:"], False
    for nombre in sorted(friccion.revisores):
        primera, rechequeos = friccion.revisores[nombre]
        caro = 0 < primera < rechequeos
        senalados = senalados or caro
        salida.append("%s primera=%s rechequeos=%s%s" % (nombre, _en_miles(primera), _en_miles(rechequeos), " (señalado)" if caro else ""))
    return salida + ([POR_COSTO] if senalados else [])


def _recaidas(friccion, vivas):
    recaidas = sorted(((clave, hallados) for clave, (hallados, _) in friccion.citas.items() if clave in vivas and hallados),
                      key=lambda par: (-par[1], par[0]))
    if not recaidas:
        return []
    nombradas = ", ".join("%s %d" % par for par in recaidas)
    return [RECAIDAS % (sum(hallados for _, hallados in recaidas), len(recaidas), nombradas)]


def lineas(friccion, ids, por_id, senalar_desde, vivas=frozenset()):
    if not friccion.rondas:
        return [SIN_REVISIONES % friccion.tickets]
    cabecera = "fricción de %d ticket(s): %d ronda(s), %d rechequeo(s)" % (friccion.tickets, friccion.rondas, friccion.rechequeos)
    return [cabecera] + _reglas(friccion, ids, por_id, senalar_desde) + _recaidas(friccion, vivas) + _revisores(friccion)
