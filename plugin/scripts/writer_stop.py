import sys

sys.dont_write_bytecode = True

import datetime
import json
import os
import re
import subprocess
import time
import unicodedata
from collections import namedtuple

import config_loader
from odd_ws import capas as convencion
from odd_ws import fallas
from odd_ws import hosts
from odd_ws import rutas
from odd_ws.capacidades import FIN_SUBAGENTE
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, correr_hook, entorno_git, host_de, id_valido, motivo_sin_instancia, plazo_de,
                          raiz_de_instancia)
from odd_ws.eventos import FinSubagente, Permitir, Seguir

EMITE = {FIN_SUBAGENTE: (Seguir,)}
MOMENTO = "%Y-%m-%dT%H:%M:%S"
ESTADOS = ("ok", "partial", "blocked")
CAMPOS = ("estado", "regla", "intento", "presupuesto", "reales", "arbol", "verificacion", "limites")
LISTAS = ("verificacion", "limites")
SIN_PLACEHOLDER = ("regla", "intento", "presupuesto", "arbol")
LIMITE_PLACEHOLDER = "<qué no demuestra la verificación>"

PLANTILLA = """## Resultado
estado: ok | partial | blocked
regla: <regla o chequeo que te frenó (ej. el ID de la regla de capa o el bloqueo del hook); «ninguna» si estado es ok>
intento: <qué intentaste en tu única corrección; «ninguno» si no hubo>
presupuesto: <archivos y techo de líneas declarados, ej. B.cs y C.cs, techo 40 líneas>
reales: <lo completa la compuerta; déjalo así>
arbol: sucio (<archivos y hunks>) | sin cambios
verificacion:
- <comando>: <resultado observado>
limites:
- %s""" % LIMITE_PLACEHOLDER

ENCABEZADO_RE = re.compile(r"^#{1,6}\s")
RESULTADO_RE = re.compile(r"^##\s+Resultado\s*$")
CAMPO_RE = re.compile(r"^\s*([-*]\s+)?([^\W\d_]+)\s*:\s*(.*?)\s*$")
ENTRADA_RE = re.compile(r"^\s*[-*]\s+(\S.*?)\s*$")
CON_RESULTADO_RE = re.compile(r"\S:\s+\S")
PLACEHOLDER_RE = re.compile(r"<[^<>\n]+>")
ARBOL_RE = re.compile(r"^(sin cambios|sucio\s*\(.+\))\.?$", re.IGNORECASE)
NINGUNO_RE = re.compile(r"^[`*_\s\"'«“(\[]*(?:ning[uú]n[oa]?(?:\s+l[ií]mites?)?|nada|n/?a|none|no\s+aplica|sin\s+l[ií]mites?)"
                        r"[`*_\s.\"'»”)\]]*$", re.IGNORECASE)

_VERIFICAR = []
_GUARDIA = []


def _verificar_capa():
    if not _VERIFICAR:
        import verificar_capa
        _VERIFICAR.append(verificar_capa)
    return _VERIFICAR[0]


def _guardia():
    if not _GUARDIA:
        import writer_guard
        _GUARDIA.append(writer_guard)
    return _GUARDIA[0]


def archivos_tocados(evento, fotos, anfitrion):
    return anfitrion.archivos_del_writer(evento, fotos)


def escritos_por_bash(evento, fotos, anfitrion):
    comandos = anfitrion.comandos_del_writer(evento, fotos)
    if comandos is None:
        return []
    destinos, escritos = _guardia().destinos, []
    for dialecto, comando in comandos:
        escritos.extend(d for d in destinos(comando, herramienta=dialecto) if d not in escritos)
    return escritos


def _nombre_de_campo(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)).lower()
    return sin_tildes if sin_tildes in CAMPOS else None


def parsear_resultado(mensaje):
    lineas = unicodedata.normalize("NFC", mensaje).splitlines() if isinstance(mensaje, str) else []
    inicios = [i for i, l in enumerate(lineas) if RESULTADO_RE.match(l.strip())]
    if not inicios:
        return {}, ["falta el bloque `## Resultado` en tu último mensaje"]
    bloque = []
    for l in lineas[inicios[-1] + 1:]:
        if ENCABEZADO_RE.match(l.strip()):
            break
        bloque.append(l)
    campos, listas, lista, vistos = {}, {nombre: [] for nombre in LISTAS}, None, set()
    for l in bloque:
        m = CAMPO_RE.match(l)
        nombre = _nombre_de_campo(m.group(2)) if m else None
        if nombre and lista and m.group(1) and nombre in vistos:
            nombre = None
        if nombre:
            valor = m.group(3)
            vistos.add(nombre)
            lista = nombre if nombre in LISTAS else None
            if lista:
                if valor:
                    listas[lista].append(re.sub(r"^[-*]\s+", "", valor))
            else:
                campos[nombre] = valor
            continue
        e = ENTRADA_RE.match(l)
        if lista and e:
            listas[lista].append(e.group(1))
    errores = []
    estado = campos.get("estado", "").strip("`").lower()
    if "estado" not in campos:
        errores.append("falta `estado:` (ok, partial o blocked)")
    elif estado not in ESTADOS:
        errores.append("`estado:` tiene que ser ok, partial o blocked, no %r" % campos["estado"])
    else:
        campos["estado"] = estado
    for nombre in ("regla", "intento", "presupuesto", "reales"):
        if not campos.get(nombre):
            errores.append("falta `%s:` (o está vacío)" % nombre)
    for nombre in SIN_PLACEHOLDER:
        if campos.get(nombre) and PLACEHOLDER_RE.search(campos[nombre]):
            errores.append("`%s:` conserva un <placeholder> de la plantilla; complétalo" % nombre)
    if not campos.get("arbol"):
        errores.append("falta `arbol:` («sucio (archivos y hunks)» o «sin cambios»)")
    elif not ARBOL_RE.match(campos["arbol"]):
        errores.append("`arbol:` tiene que ser «sucio (archivos y hunks)» o «sin cambios», no %r" % campos["arbol"])
    validas = [e for e in listas["verificacion"] if CON_RESULTADO_RE.search(e) and "<comando>" not in e]
    if not validas:
        errores.append("falta `verificacion:` con al menos una línea `- <comando>: <resultado observado>`")
    if not [e for e in listas["limites"] if LIMITE_PLACEHOLDER not in e and not NINGUNO_RE.match(e)]:
        errores.append("falta `limites:` con al menos una línea `- %s`; «ninguno», «n/a» o «nada» no valen: una suite verde demuestra "
                       "los casos que ejecuta, nada más" % LIMITE_PLACEHOLDER)
    campos.update(listas)
    return campos, errores


def _git(cwd, *args, limite=None):
    timeout = _verificar_capa().TIMEOUT_GIT
    if limite is not None:
        timeout = min(timeout, limite - time.monotonic())
        if timeout <= 0:
            raise subprocess.TimeoutExpired(["git", *args], 0)
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, timeout=timeout, env=entorno_git())


def _numstat(salida):
    for linea in salida.decode("utf-8", errors="replace").splitlines():
        partes = linea.split("\t")
        if len(partes) >= 3:
            return tuple(int(x) if x.isdigit() else 0 for x in partes[:2])
    return 0, 0


def _base_del_archivo(carpeta_fotos, ruta):
    if carpeta_fotos:
        try:
            clave = _guardia().clave_foto(ruta)
            foto = os.path.join(carpeta_fotos, clave + ".foto")
            if os.path.isfile(foto):
                return "foto", foto
            if os.path.isfile(os.path.join(carpeta_fotos, clave + ".nuevo")):
                return "nuevo", None
        except (Exception, SystemExit):
            pass
    return "HEAD", None


def lineas_reales(archivos, carpeta_fotos=None, limite=None):
    datos = []
    for ruta in archivos:
        try:
            ruta = os.path.abspath(ruta)
            if not os.path.isfile(ruta):
                continue
            r = _git(os.path.dirname(ruta), "rev-parse", "--show-toplevel", limite=limite)
            if r.returncode != 0:
                continue
            raiz = r.stdout.decode("utf-8", errors="replace").strip()
            relativa = rutas.relativa(ruta, raiz)
            if relativa.startswith(".."):
                continue
            base, foto = _base_del_archivo(carpeta_fotos, ruta)
            if base == "foto":
                d = _git(raiz, "diff", "--no-index", "--numstat", "--ignore-cr-at-eol", "--", foto, ruta, limite=limite)
            elif base == "nuevo":
                d = _git(raiz, "diff", "--no-index", "--numstat", "--", "/dev/null", ruta, limite=limite)
            else:
                trackeado = _git(raiz, "ls-files", "--error-unmatch", "--", relativa, limite=limite).returncode == 0
                d = _git(raiz, "diff", "--numstat", "HEAD", "--", relativa, limite=limite) if trackeado else None
                if d is None or d.returncode != 0:
                    d = _git(raiz, "diff", "--no-index", "--numstat", "--", "/dev/null", ruta, limite=limite)
            if d.returncode not in (0, 1):
                continue
            agregadas, quitadas = _numstat(d.stdout)
            datos.append({"ruta": ruta, "relativa": relativa, "agregadas": agregadas, "quitadas": quitadas, "base": base})
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
    return datos


def _chequear(archivos, config, limite):
    verificar = _verificar_capa()
    bloqueos, avisos, internos, por_archivo, sin_freno = [], [], [], [], []
    for ruta in archivos:
        errores = []
        try:
            relativa, hallazgos = verificar.verificar_archivo(ruta, config, limite, errores=errores, desde=verificar.CUALQUIER_COMMIT) or (ruta, [])
            if (hallazgos or errores) and verificar.lo_ignora_git(ruta):
                continue
        except (Exception, SystemExit) as falla:
            hallazgos = []
            errores.append(verificar.motivo_de(falla))
        if errores:
            internos.extend("%s: %s" % (ruta, error) for error in errores)
            por_archivo.append((verificar._nombre_sin_git(ruta, config), errores))
        sin_freno += verificar.calibracion.sin_freno(hallazgos)
        for h in hallazgos:
            registro = {"ruta": ruta, "relativa": relativa, "id": h["id"], "severidad": h.get("severidad") or "",
                        "linea": h.get("linea"), "mensaje": h["mensaje"], "texto": verificar.en_una_linea(h, relativa)}
            (bloqueos if h.get("modo") == "bloqueo" else avisos).append(registro)
    return bloqueos, avisos, internos, verificar.reglas_sin_correr(por_archivo), sin_freno


def _texto_reales(numstat):
    marca = {"HEAD": " (contra HEAD: sin foto)", "nuevo": " (nuevo)"}
    partes = ["%s +%d -%d%s" % (n["relativa"], n["agregadas"], n["quitadas"], marca.get(n.get("base"), "")) for n in numstat]
    return "; ".join(partes) + " (total +%d -%d)" % (sum(n["agregadas"] for n in numstat), sum(n["quitadas"] for n in numstat))


def _su_texto(hallazgo):
    return hallazgo["texto"]


def _razon(bloqueos, sin_correr, errores, numstat):
    partes = ["writer-stop: todavía no puedes cerrar. Esto es todo lo que falta, junto; es tu único aviso."]
    if bloqueos:
        partes.append("Chequeos de capa en bloqueo (corrígelos con Edit o Write; es tu única corrección):")
        partes += _verificar_capa().con_tope(bloqueos, _su_texto)
        partes.append(_verificar_capa().RENOMBRE_DEL_WRITER)
    if sin_correr:
        partes.append("Reglas de capa que no corrieron (no las arregles: dilo en `limites:`):")
        partes += _verificar_capa().lista_sin_correr(sin_correr)
    if errores:
        partes.append("Formato del cierre:")
        partes += ["- " + e for e in errores]
    if numstat:
        partes.append("Líneas reales, medidas con git (quedan en el sidecar; `reales:` puede quedar como está): " + _texto_reales(numstat))
    partes.append("Cierra con este bloque, completo:")
    partes.append(PLANTILLA)
    return "\n".join(partes)


def _carpeta(raiz, sesion):
    return os.path.join(raiz, convencion.ESTADO_WRITERS, sesion)


def _escribir_estado(raiz, sesion, agente, datos):
    try:
        carpeta = _carpeta(raiz, sesion)
        os.makedirs(carpeta, exist_ok=True)
        destino = os.path.join(carpeta, agente + ".json")
        tmp = destino + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
        os.replace(tmp, destino)
    except OSError:
        pass


def _borrar_fotos(raiz, sesion, agente):
    import shutil

    try:
        shutil.rmtree(os.path.join(_carpeta(raiz, sesion), agente + ".fotos"), ignore_errors=True)
    except (Exception, SystemExit):
        pass


def _estado_parcial(evento, sesion, agente, archivos, activo, internos):
    return {
        "session_id": sesion, "agent_id": agente, "agent_type": evento.agente,
        "stop_hook_active": activo, "archivos": archivos, "escritos_por_bash": [], "numstat": [], "bloqueos": [], "avisos": [],
        "formato_ok": None, "formato_errores": [], "resultado": {}, "errores_internos": internos,
        "momento": time.strftime(MOMENTO),
    }


def _etapa(internos, nombre, funcion, defecto):
    try:
        return funcion()
    except (Exception, SystemExit) as exc:
        internos.append("%s: %r" % (nombre, exc))
        return defecto


def _anotar(raiz, sesion, motivos):
    for motivo in motivos:
        fallas.anotar_una_vez("writer_stop", {"hook_event_name": "SubagentStop", "session_id": sesion}, RuntimeError(motivo), str(raiz))


def decidir(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    if not isinstance(evento, FinSubagente) or not convencion.es_writer(evento.agente):
        return Permitir()
    sesion, agente = evento.sesion, evento.id_agente
    if not (id_valido(sesion) and id_valido(agente)):
        return Permitir()
    limite = time.monotonic() + plazo
    if raiz is None:
        raiz = raiz_de_instancia(os.environ, evento.cwd or os.getcwd())
    if raiz is None:
        return Permitir()
    estado = config_loader.estado(raiz)
    if estado.tipo == "rota":
        _anotar(estado.raiz, sesion, [estado.razon])
    if estado.tipo != "ok" or config_loader.hook_apagado(estado.raiz, "writer_stop"):
        return Permitir()
    config, raiz = estado.config, estado.config["raiz"]
    activo = evento.ya_reintentado
    internos = []
    anfitrion = hosts.adaptador(host)
    fotos = os.path.join(_carpeta(raiz, sesion), agente + ".fotos")
    archivos, faltas = _etapa(internos, "archivos_tocados", lambda: archivos_tocados(evento, fotos, anfitrion), ([], []))
    internos.extend("archivos_tocados: " + falta for falta in faltas)
    datos = _estado_parcial(evento, sesion, agente, archivos, activo, internos)
    _escribir_estado(raiz, sesion, agente, datos)
    numstat = _etapa(internos, "lineas reales", lambda: lineas_reales(archivos, fotos, limite), [])
    bloqueos, avisos, por_archivo, sin_correr, sin_freno = _etapa(
        internos, "chequeos de capa", lambda: _chequear(archivos, config, limite), ([], [], [], {}, []))
    campos, errores = _etapa(internos, "formato del cierre", lambda: parsear_resultado(evento.ultimo_mensaje), ({}, []))
    etapa_rota = len(internos) > len(faltas)
    escritos = _etapa(internos, "escritos por bash", lambda: escritos_por_bash(evento, fotos, anfitrion), [])
    _anotar(raiz, sesion, [*internos, *(_verificar_capa().por_anotar(sin_correr) if sin_correr else ()), *sin_freno])
    internos.extend(por_archivo)
    total = sum(n["agregadas"] + n["quitadas"] for n in numstat)
    if campos.get("arbol", "").lower().startswith("sin cambios") and total:
        errores.append("`arbol:` dice «sin cambios» pero git mide %s; di «sucio (archivos y hunks)» "
                       "(nunca revertir)" % _texto_reales(numstat))
    datos.update({
        "numstat": numstat, "escritos_por_bash": escritos,
        "bloqueos": [{k: v for k, v in b.items() if k != "texto"} for b in bloqueos],
        "avisos": [{k: v for k, v in a.items() if k != "texto"} for a in avisos],
        "formato_ok": not errores, "formato_errores": errores, "resultado": campos,
        "momento": time.strftime(MOMENTO),
    })
    _escribir_estado(raiz, sesion, agente, datos)
    sin_tiempo = any(motivo.startswith(_verificar_capa().SIN_TIEMPO) for motivo in sin_correr)
    if activo or etapa_rota or not (bloqueos or sin_tiempo or errores):
        _borrar_fotos(raiz, sesion, agente)
        return Permitir()
    return Seguir(_razon(bloqueos, sin_correr, errores, numstat))


def correr(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    try:
        return hosts.atender(host, evento, lambda leido: decidir(leido, raiz, plazo, host))
    except (Exception, SystemExit) as error:
        fallas.anotar("writer_stop", evento, error, raiz)
        return SILENCIO


SOLAPES = "--solapes"
SIN_ESTADO = "sin archivo de estado"
ESTADO_ILEGIBLE = "archivo de estado ilegible"
DESCRIPCION_SOLAPES = ("Con --solapes, después de un lote de writers en paralelo, lista los archivos que tocó más de uno. Lee sin cambiarlos "
                       "los archivos de estado %s/<sesión>/<agente>.json de todas las sesiones (o solo de --sesion) y compara sus "
                       "«archivos» y «escritos_por_bash» por su ruta real. Solo cuentan los que están en un repo de la config, en "
                       "uno de sus worktrees o en la raíz de la instancia: un auxiliar en un scratchpad no es un solape. Con la config "
                       "rota no se saben los repos, y cuentan todos. Un "
                       "writer que dejó su carpeta de fotos sin archivo de estado "
                       "sale como «sin datos». Sin --sesion y con la sesión que corre el comando (CLAUDE_CODE_SESSION_ID, CODEX_THREAD_ID o "
                       "PI_SESSION_ID), lo de "
                       "otra sesión sale marcado y sus «sin datos», agrupados por sesión. Sin --solapes, writer_stop.py es el hook "
                       "de cierre de los writers y lee el evento de stdin." % convencion.ESTADO_WRITERS)
CODIGOS_SOLAPES = ("Sale con 0 si ningún archivo lo tocó más de un writer y ninguno sale «sin datos», con 1 si hay solapes o algún "
                   "«sin datos», y con 2 por un error de uso o de entorno. Con la sesión que corre el comando, el 1 es solo por "
                   "un solape con algún writer de ella o por uno de sus «sin datos»: lo que es solo de otras sesiones no lo cambia.")
SESION_SIN_CARPETA = ("writer_stop --solapes: aviso: no hay carpeta %s/%s: el id no es el de una sesión de esta instancia, o esa "
                      "sesión no tuvo writers.")
SIN_DATOS = "Sin datos (se cortaron o siguen trabajando; revisa a mano lo que tocaron):"
SIN_DATOS_DE_OTRA = "Sin datos de otra sesión, %s (siguen trabajando allá o se cortaron; no cambian el código de salida):"
SOLO_DE_OTRAS = " (solo writers de otras sesiones; no cambia el código de salida)"
DE_OTRA = " (de otra sesión)"

Leido = namedtuple("Leido", "sesion agente tipo momento cuando rutas")


class ErrorDeEntorno(Exception):
    pass


def _desde(texto):
    import argparse

    valor = texto.strip()
    if valor[-1:] in ("Z", "z"):
        valor = valor[:-1] + "+00:00"
    try:
        cuando = datetime.datetime.fromisoformat(valor)
    except ValueError:
        raise argparse.ArgumentTypeError("no es una fecha ISO 8601 (por ejemplo, 2026-11-28T14:30): %r" % texto)
    local = cuando.astimezone().replace(tzinfo=None) if cuando.tzinfo else cuando
    return local.replace(microsecond=0)


def _sesion(texto):
    import argparse

    if not id_valido(texto):
        raise argparse.ArgumentTypeError("no es el id de una sesión (letras, números, _ y -): %r" % texto)
    return texto


def _momento(valor):
    try:
        return datetime.datetime.strptime(valor, MOMENTO) if isinstance(valor, str) else None
    except ValueError:
        return None


def _hora_de(ruta):
    try:
        horas = [os.stat(ruta).st_mtime]
        if os.path.isdir(ruta):
            with os.scandir(ruta) as entradas:
                horas.extend(entrada.stat().st_mtime for entrada in entradas)
        return datetime.datetime.fromtimestamp(max(horas)).replace(microsecond=0)
    except (OSError, ValueError, OverflowError):
        return None


def _en_la_ventana(cuando, desde):
    return desde is None or cuando is None or cuando >= desde


def _leer_estado(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def _rutas(datos):
    rutas = []
    for clave in ("archivos", "escritos_por_bash"):
        valor = datos.get(clave)
        for ruta in valor if isinstance(valor, list) else ():
            if isinstance(ruta, str) and ruta and ruta not in rutas:
                rutas.append(ruta)
    return rutas


def _listar(carpeta):
    try:
        return os.listdir(carpeta)
    except FileNotFoundError:
        return []
    except OSError as error:
        raise ErrorDeEntorno("no se puede leer %s (%s)" % (carpeta, error.strerror or error))


def leer_lote(raiz, desde, sesion):
    base = os.path.join(raiz, convencion.ESTADO_WRITERS)
    sesiones = [sesion] if sesion is not None else sorted(n for n in _listar(base) if id_valido(n))
    leidos, sin_datos = [], []
    for s in sesiones:
        carpeta = _carpeta(raiz, s)
        nombres = _listar(carpeta)
        estados = {n[:-len(".json")] for n in nombres if n.endswith(".json") and id_valido(n[:-len(".json")])}
        fotos = {n[:-len(".fotos")] for n in nombres if n.endswith(".fotos") and id_valido(n[:-len(".fotos")])}
        for agente in sorted(estados):
            ruta = os.path.join(carpeta, agente + ".json")
            datos = _leer_estado(ruta)
            cuando = _momento(datos.get("momento")) if datos else None
            if cuando is None or not convencion.es_writer(datos.get("agent_type")):
                if _en_la_ventana(_hora_de(ruta), desde):
                    sin_datos.append((s, agente, ESTADO_ILEGIBLE))
            elif _en_la_ventana(cuando, desde):
                leidos.append(Leido(s, agente, datos["agent_type"], datos["momento"], cuando, _rutas(datos)))
        for agente in sorted(fotos - estados):
            if _en_la_ventana(_hora_de(os.path.join(carpeta, agente + ".fotos")), desde):
                sin_datos.append((s, agente, SIN_ESTADO))
    return leidos, sin_datos


def _de_la_instancia(ruta, clave, config):
    if config_loader.repo_de(ruta, config) is not None:
        return True
    raiz = config_loader.canonica(config["raiz"])
    try:
        return os.path.commonpath([clave, raiz]) == raiz
    except ValueError:
        return False


def solapes_del_lote(leidos, config):
    por_archivo, sin_comparar = {}, []
    for leido in leidos:
        for ruta in leido.rutas:
            try:
                clave = config_loader.canonica(ruta) if os.path.isabs(ruta) else None
            except (OSError, ValueError):
                clave = None
            if clave is None:
                sin_comparar.append((leido, ruta))
                continue
            if config is not None and not _de_la_instancia(ruta, clave, config):
                continue
            real, quienes = por_archivo.setdefault(clave, (os.path.realpath(ruta), {}))
            quienes.setdefault((leido.sesion, leido.agente), leido)
    solapes = [(real, sorted(quienes.values(), key=lambda l: (l.cuando, l.sesion, l.agente)))
               for real, quienes in por_archivo.values() if len(quienes) > 1]
    return sorted(solapes, key=lambda solape: solape[0]), sin_comparar


def _ids_repetidos(leidos, sin_datos):
    sesiones = {}
    for sesion, agente in [(l.sesion, l.agente) for l in leidos] + [(s, a) for s, a, _ in sin_datos]:
        sesiones.setdefault(agente, set()).add(sesion)
    return {agente for agente, vistas in sesiones.items() if len(vistas) > 1}


def _de_otra(sesion, propia):
    return propia is not None and sesion != propia


def _quien(leido, repetidos, propia):
    otra = _de_otra(leido.sesion, propia)
    agente = "%s/%s" % (leido.sesion, leido.agente) if otra or leido.agente in repetidos else leido.agente
    return "%s %s, %s%s" % (leido.tipo, agente, leido.momento, DE_OTRA if otra else "")


def _es_de_otras(quienes, propia):
    return all(_de_otra(leido.sesion, propia) for leido in quienes)


def _sin_datos_por_sesion(sin_datos, propia):
    grupos = {}
    for dato in sin_datos:
        grupos.setdefault(dato[0] if _de_otra(dato[0], propia) else None, []).append(dato)
    lineas = []
    for sesion, datos in sorted(grupos.items(), key=lambda grupo: (grupo[0] is not None, grupo[0] or "")):
        lineas.append(SIN_DATOS if sesion is None else SIN_DATOS_DE_OTRA % sesion)
        lineas.extend("- %s/%s (%s)" % dato for dato in datos)
    return lineas


def informe(leidos, sin_datos, solapes, sin_comparar, desde, propia=None):
    contados = "%d %s%s" % (len(leidos), "writer leído" if len(leidos) == 1 else "writers leídos",
                            " desde " + desde.strftime(MOMENTO) if desde is not None else "")
    repetidos = _ids_repetidos(leidos, sin_datos)
    if solapes:
        cuantos = "1 archivo lo tocó" if len(solapes) == 1 else "%d archivos los tocó" % len(solapes)
        lineas = ["writer_stop --solapes: %s más de un writer (%s):" % (cuantos, contados)]
        for real, quienes in solapes:
            lineas.append("- " + real + (SOLO_DE_OTRAS if _es_de_otras(quienes, propia) else ""))
            lineas.extend("  - " + _quien(leido, repetidos, propia) for leido in quienes)
    else:
        lineas = ["writer_stop --solapes: ningún archivo lo tocó más de un writer (%s)." % contados]
    if sin_comparar:
        lineas.append("Sin comparar (ruta relativa de un comando de shell, sin la carpeta donde corrió):")
        lineas.extend("- %s: %s" % (_quien(leido, repetidos, propia), ruta) for leido, ruta in sin_comparar)
    lineas.extend(_sin_datos_por_sesion(sin_datos, propia))
    return "\n".join(lineas)


def sale_con_1(solapes, sin_datos, propia):
    return (any(not _es_de_otras(quienes, propia) for _, quienes in solapes)
            or any(not _de_otra(dato[0], propia) for dato in sin_datos))


def _raiz(argumento):
    if argumento:
        if not os.path.isfile(os.path.join(argumento, config_loader.NOMBRE)):
            raise ErrorDeEntorno("%s no es la raíz de una instancia: no tiene %s" % (argumento, config_loader.NOMBRE))
        return argumento
    raiz = raiz_de_instancia(os.environ, os.getcwd())
    if raiz is None:
        raise ErrorDeEntorno(motivo_sin_instancia(os.environ, os.getcwd(),
                                                  "no hay %s en esta carpeta ni en sus padres (pasa --raiz)" % config_loader.NOMBRE))
    return str(raiz)


def _config(raiz):
    try:
        return config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        return None


def _sesion_propia():
    try:
        sesion = _verificar_capa().sesion_del_host()
    except (Exception, SystemExit):
        return None
    return sesion if id_valido(sesion) else None


def main_solapes(argv):
    import argparse

    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    p = argparse.ArgumentParser(prog="writer_stop.py", allow_abbrev=False, description=DESCRIPCION_SOLAPES, epilog=CODIGOS_SOLAPES)
    p.add_argument(SOLAPES, action="store_true", help="lista los archivos que tocó más de un writer")
    p.add_argument("--desde", type=_desde, metavar="ISO", help="solo los writers que cerraron desde esa hora local, la misma de «momento», "
                                                               "al segundo (por ejemplo, 2026-11-28T14:30)")
    p.add_argument("--sesion", type=_sesion, metavar="S", help="solo la carpeta de esa sesión")
    p.add_argument("--raiz", help="raíz de la instancia (por defecto, la de la sesión)")
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        raiz = _raiz(args.raiz)
        config = _config(raiz)
        propia = _sesion_propia() if args.sesion is None else None
        leidos, sin_datos = leer_lote(raiz, args.desde, args.sesion)
        solapes, sin_comparar = solapes_del_lote(leidos, config)
        print(informe(leidos, sin_datos, solapes, sin_comparar, args.desde, propia))
        if args.sesion is not None and not os.path.isdir(_carpeta(raiz, args.sesion)):
            print(SESION_SIN_CARPETA % (convencion.ESTADO_WRITERS, args.sesion), file=sys.stderr)
    except ErrorDeEntorno as exc:
        print("writer_stop --solapes: %s" % exc, file=sys.stderr)
        return 2
    except Exception as exc:
        print("writer_stop --solapes: error interno (%r)" % exc, file=sys.stderr)
        return 2
    return 1 if sale_con_1(solapes, sin_datos, propia) else 0


def main():
    if SOLAPES in sys.argv[1:]:
        return main_solapes(sys.argv[1:])
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(crudo, plazo=plazo, host=host), hook="writer_stop")


if __name__ == "__main__":
    sys.exit(main())
