import sys

sys.dont_write_bytecode = True

import argparse
import contextlib
import datetime
import functools
import io
import os
import re
import runpy
import subprocess
import traceback
import unicodedata
from collections import Counter, namedtuple
from pathlib import Path
from types import SimpleNamespace

import config_loader
import matriz
from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import desviaciones
from odd_ws import disparos
from odd_ws import escapes
from odd_ws import linea_base
from odd_ws import paquetes
from odd_ws import porque
from odd_ws import rutas
from odd_ws.comun import cargar_por_ruta, correr_cli, decodificar, entorno_git, lineas, motivo_sin_instancia, raiz_de_instancia
from verificar_capa import LARGO_DE_LA_CITA, SinComparar, _paquetes_de, _recontar, es_hallazgo, guardado_en_git

IGNORADAS = (".git", "node_modules")
TOPE_DETALLE = 20
TODAS = object()
TOPE_DE_UNA_SUITE_DE_PAQUETE = 300
TOPE_DE_GIT = 10
SENALAR_DESDE = 2
RUTAS_NOMBRADAS = 5
SEMBRADO = "sembrado"
FALLAS_DE_UN_PAQUETE = (Exception, SystemExit)
Guardado = namedtuple("Guardado", ("raiz", "extension", "extensiones", "paquetes", "legado"))
Leida = namedtuple("Leida", ("capas", "existe", "motivo"))
Anclaje = namedtuple("Anclaje", ("prefijo", "sin_commitear", "ignorados", "ruta_en_git"))
GitSinLeer = namedtuple("GitSinLeer", ("motivo",))
Recorrido = namedtuple("Recorrido", ("archivos", "ignorados", "enlaces"))
Nueva = namedtuple("Nueva", ("capas", "capa", "salen", "aviso"))
Registrados = namedtuple("Registrados", ("crudo", "motivo"))
Lugar = namedtuple("Lugar", ("ruta", "en_el_repo", "linea", "texto", "renglon"))
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
ARRANQUE_DE_UNA_SUITE = ("import runpy, sys\n"
                         "sys.dont_write_bytecode = True\n"
                         "for flujo in (sys.stdout, sys.stderr):\n"
                         "    flujo.reconfigure(encoding='utf-8', errors='replace', newline='\\n')\n"
                         "sys.path.insert(0, sys.argv[1])\n"
                         "sys.argv = sys.argv[2:]\n"
                         "runpy.run_path(sys.argv[0], run_name='__main__')\n")
BLOQUE_DEL_DIFF = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
CON_EL_TEXTO = 'su sembrado es el texto del error, tal como se escribió, {"ruta": …, "texto": …}'
NUNCA_LLEGO = "el incidente nunca llegó a un commit, así que no hay líneas reales que atar: " + CON_EL_TEXTO
FALLO_AL_CALIBRAR = "solo avisa: falló al calibrar y no se guardó"
CONSERVA_LA_DE_ANTES = ("conserva su calibración del %s: no se volvió a probar, porque este clon no tiene el commit de su error. Tráelo con git fetch y vuelve "
                        "a calibrar")
SE_PERDERIA = ("reglas: no se guarda nada: con esta carpeta se perdería código viejo que el equipo aceptó y que sigue ahí (%s). La capa se calibra con %s: "
               "corre lo mismo con esa carpeta. Si quieres cambiarla a propósito, borra «%s» de `capas` en %s y repite")
SI_UN_ACIERTO_PIDE = "puede bloquear si un acierto pide bloqueo; su sembrado no pide bloqueo"
ESCAPES = "escapes de %s: %d aciertos en bloqueo nuevos desde la calibración del %s, fuera de su línea base"
SIN_ESCAPES_NO_SE_GUARDA = "reglas: no se guarda nada, para no perder los escapes de esta recalibración: arréglalo y vuelve a correr"
SE_DESHIZO = "reglas: se deshizo lo guardado (%s), así que los escapes de esta recalibración no se pierden: arréglalo y vuelve a correr"
SIN_DESHACER = "reglas: no se pudo devolver %s a como estaba: %s; quedó guardado sin los escapes de esta recalibración"
AVISO_SIN_LA_VUELTA = ("reglas: aviso, no se guardaron en %s los aciertos de esta calibración (%s): la próxima recalibración cuenta "
                       "los escapes por número")
SIN_LOS_RENOMBRES = ("reglas: aviso, git no pudo decir qué archivos se renombraron desde la última calibración (%s): si uno se renombró, su código "
                     "viejo cuenta como nuevo")
CORPUS_VACIO = ("reglas: el corpus quedó vacío: sus %d archivos de la capa quedan fuera (los ignora un .gitignore o son un enlace), "
                "así que ninguna regla se calibró contra código y no se guarda la calibración; calibra la carpeta donde está el código "
                "de la capa, o una carpeta vacía si el proyecto todavía no tiene código")


YA_NO_CORRE = calibracion._aviso("ya no corre", "su código ya no está o no carga", "devuélvele su fila, su código y su evidencia, si el equipo no la retiró")


class ErrorEntorno(Exception):
    pass


class SinEseCommit(str):
    pass


def _declaradas(raiz):
    if not (Path(raiz) / config_loader.NOMBRE).is_file():
        raise ErrorEntorno("no hay %s en %s" % (config_loader.NOMBRE, raiz))
    try:
        return config_loader.capas(raiz)
    except config_loader.ConfigRota as exc:
        raise ErrorEntorno("%s roto: %s" % (config_loader.NOMBRE, exc))


def _capa(raiz, capa):
    declaradas = _declaradas(raiz)
    if capa not in declaradas:
        raise ErrorEntorno("la capa %s no esta declarada en %s (capas: %s)"
                           % (capa, config_loader.NOMBRE, ", ".join(declaradas)))
    return declaradas[capa]


def _lock(raiz, capas):
    try:
        return paquetes.leer_lock_contra(raiz, capas) or {}
    except paquetes.LockRoto as exc:
        raise ErrorEntorno("%s roto: %s" % (paquetes.LOCK, exc))


def _existente(raiz, relativa, que, capa):
    ruta = Path(raiz) / relativa
    if not ruta.is_file():
        raise ErrorEntorno("la capa %s no tiene %s: no existe %s" % (capa, que, relativa))
    return ruta


def archivos_de(carpeta, extensiones, anclaje=None):
    real = os.path.realpath(carpeta)
    res, ignorados, enlaces = [], 0, 0
    for actual, subcarpetas, archivos in os.walk(carpeta):
        subcarpetas[:] = sorted(d for d in subcarpetas if d not in IGNORADAS)
        relativa = os.path.relpath(actual, carpeta)
        partes = [] if relativa == os.curdir else relativa.split(os.sep)
        en_su_lugar = os.path.realpath(actual) == os.path.join(real, *partes)
        for a in sorted(archivos):
            if os.path.splitext(a)[1].lower() not in extensiones:
                continue
            ruta = os.path.join(actual, a)
            if anclaje is not None and _ignorada(_en_git(anclaje.ruta_en_git, "/".join(partes + [a])), anclaje.ignorados):
                ignorados += 1
            elif not en_su_lugar or os.path.islink(ruta):
                enlaces += 1
            else:
                res.append(ruta)
    return Recorrido(res, ignorados, enlaces)


def _ctx(ruta, relativa, crudo, capa):
    texto = decodificar(crudo)
    agregadas = lineas(texto)
    return {
        "ruta": ruta, "relativa": relativa, "relativa_repo": relativa,
        "origen": "repo", "capa": capa, "bytes": crudo, "texto": texto, "es_nuevo": True,
        "agregadas": agregadas, "hunks": [{"agregadas": agregadas, "quitadas": []}] if agregadas else [],
        "limite": None,
    }


def ctx_de(carpeta, ruta, capa):
    crudo = Path(ruta).read_bytes()
    return _ctx(os.path.abspath(ruta), Path(ruta).relative_to(carpeta).as_posix(), crudo, capa)


def _ids(modulo, errores):
    reglas = getattr(modulo, "REGLAS", None)
    if reglas is None:
        return None
    try:
        return [regla.id for regla in reglas]
    except (TypeError, AttributeError):
        errores.append("REGLAS del modulo no es una secuencia de objetos con id")
        return []


def _commit(carpeta):
    try:
        r = subprocess.run(["git", "-C", carpeta, "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True,
                           timeout=TOPE_DE_GIT, env=entorno_git())
    except (OSError, subprocess.SubprocessError):
        return None
    commit = r.stdout.decode("ascii", errors="replace").strip()
    return commit if r.returncode == 0 and calibracion.COMMIT_RE.fullmatch(commit) else None


def _corpus(raiz, carpeta, avisar=True):
    real = os.path.realpath(carpeta)
    nombre = {"repo": None, "commit": None, "ruta": os.path.basename(real) or "raiz"}
    try:
        repos = config_loader.cargar(raiz)["repos"]
    except config_loader.ConfigRota as exc:
        if avisar:
            print("reglas: aviso, no se pudieron leer los repos declarados (%s): el corpus queda registrado solo por su nombre (%s)"
                  % (exc, nombre["ruta"]), file=sys.stderr)
        return nombre
    canonica = config_loader.canonica(real)
    arboles = [(len(config_loader.canonica(arbol)), clave, arbol) for clave, repo in repos.items()
               for arbol in [repo["path"], *repo.get("worktrees", [])]
               if config_loader._dentro(canonica, config_loader.canonica(arbol))]
    if not arboles:
        if avisar:
            print("reglas: aviso, %s no esta en ningun repo declarado: el corpus queda registrado solo por su nombre (%s)"
                  % (carpeta, nombre["ruta"]), file=sys.stderr)
        return nombre
    _, clave, arbol = max(arboles)
    return {"repo": clave, "commit": _commit(real), "ruta": rutas.relativa(real, arbol)}


def _de_la_regla(id_):
    return lambda h: es_hallazgo(h) and h["id"] == id_


def _atrapa(verificar, id_, sembrado, capa, carpeta, extension, errores, fallas, valido, piden):
    relativa, texto = (SEMBRADO + extension, sembrado) if isinstance(sembrado, str) else (sembrado["ruta"], sembrado["texto"])
    ctx = _ctx(os.path.join(os.path.abspath(carpeta), *relativa.split("/")), relativa, texto.encode("utf-8"), capa)
    try:
        hallazgos = list(verificar(ctx))
    except fallas as exc:
        errores.append("sembrado de %s: %s: %s" % (id_, type(exc).__name__, exc))
        return False
    invalidos = [h for h in hallazgos if not valido(h)]
    for h in invalidos:
        errores.append("sembrado de %s: hallazgo invalido %r" % (id_, h))
    if invalidos:
        return False
    propios = [h for h in hallazgos if h["id"] == id_]
    if piden is not None:
        piden.extend(h.get("modo") == "bloqueo" for h in propios)
    return bool(propios)


def _incidente(raiz, ubicacion, vistas):
    try:
        repos = config_loader.cargar(raiz)["repos"]
    except config_loader.ConfigRota as exc:
        return None, "%s roto: %s" % (config_loader.NOMBRE, exc)
    partes, defecto = desviaciones.ubicacion(ubicacion, repos)
    if defecto:
        return None, defecto
    leidas = porque.lineas_de_la_desviacion(repos[partes["repo"]]["path"], partes, porque.hasta(TOPE_DE_GIT),
                                            vistas.setdefault(partes["repo"], {}))
    if leidas is None:
        return None, SinEseCommit("git no pudo leer %s en %s en el repo %s" % (partes["ruta"], partes["hash"], partes["repo"]))
    if len(leidas) < partes["fin"] - partes["ini"] + 1:
        return None, "%s no llega a la línea %d en %s" % (partes["ruta"], partes["fin"], partes["hash"])
    return {"ruta": partes["ruta"], "texto": "".join(linea + "\n" for linea in leidas)}, None


def _nombre_del_sembrado(n, sembrado):
    if isinstance(sembrado, str):
        return "el %d (texto)" % n
    return "el %d (%s)" % (n, sembrado["ubicacion"] if "ubicacion" in sembrado else sembrado["ruta"])


def _sin_atrapar(raiz, verificar, id_, sembrado, capa, carpeta, extension, errores, fallas=Exception, valido=es_hallazgo, piden=None):
    faltan, vistas = [], {}
    for n, uno in enumerate(sembrado if isinstance(sembrado, list) else [sembrado], 1):
        resuelto = uno
        if isinstance(uno, dict) and "ubicacion" in uno:
            resuelto, motivo = _incidente(raiz, uno["ubicacion"], vistas)
            if motivo:
                errores.append(type(motivo)("sembrado de %s: ubicacion '%s': %s" % (id_, uno["ubicacion"], motivo)))
        if resuelto is None or not _atrapa(verificar, id_, resuelto, capa, carpeta, extension, errores, fallas, valido, piden):
            faltan.append(_nombre_del_sembrado(n, uno))
    return faltan


def _disputas(raiz):
    try:
        return calibracion.disputas(raiz)
    except OSError:
        return None


def _veredicto(id_, calibrada, sembrado, abiertas, faltan, pide_bloqueo, de_la_linea_base):
    if sembrado is None:
        return "solo avisa: sin sembrado"
    if not calibrada["atrapa_su_sembrado"]:
        if isinstance(sembrado, list) and len(sembrado) > 1:
            return "solo avisa: no atrapa %d de sus %d sembrados: %s" % (len(faltan), len(sembrado), ", ".join(faltan))
        return "solo avisa: no atrapa su sembrado"
    legado = calibracion.confirmados(calibracion.linea_vigente(de_la_linea_base, calibrada))
    if calibrada["aciertos_en_bloqueo"] > legado:
        if legado:
            return ("solo avisa: %d aciertos en bloqueo sin confirmar en el corpus (%d confirmados en la línea base)"
                    % (calibrada["aciertos_en_bloqueo"] - legado, legado))
        return "solo avisa: %d aciertos en bloqueo en el corpus" % calibrada["aciertos_en_bloqueo"]
    if abiertas is None:
        return "solo avisa: %s no se puede leer" % calibracion.DISPUTAS
    if str(id_).upper() in abiertas:
        return "solo avisa: disputada (%s/%s.md)" % (calibracion.DISPUTAS, id_)
    if legado:
        return "puede bloquear lo nuevo (%d aciertos en bloqueo confirmados en la línea base)" % legado
    return "puede bloquear" if pide_bloqueo else SI_UN_ACIERTO_PIDE


def _no_se_guarda(errores):
    for error in errores:
        print("reglas: %s" % error, file=sys.stderr)
    print("reglas: hubo errores, asi que no se guarda la calibracion", file=sys.stderr)
    return 1


def _por_cada_regla(funciones, ctx, por_regla, caidas):
    for id_, verificar in funciones:
        try:
            hallazgos = calibracion.correr_regla(verificar, ctx)
        except calibracion.FALLAS_DEL_MODULO as exc:
            caidas.setdefault(id_, []).append("%s: %s: %s" % (ctx["relativa"], type(exc).__name__, exc))
            continue
        for h in hallazgos:
            if _de_la_regla(id_)(h):
                por_regla.setdefault(id_, []).append((ctx["relativa"], h.get("linea"), h.get("fragmento"), h.get("modo")))
            else:
                caidas.setdefault(id_, []).append("%s: hallazgo invalido %r" % (ctx["relativa"], h))


def _cuantos(n, que):
    return "%d %s%s" % (n, que, "" if n == 1 else "s")


def _mostrar(por_regla, detalle, mirados):
    for id_, aciertos in por_regla.items():
        print("%s: %s %s" % (id_, "%s en %d de" % (_cuantos(len(aciertos), "acierto"), len({a[0] for a in aciertos})) if aciertos else
                             "sin aciertos en", _cuantos(mirados, "archivo")))
        if detalle:
            for relativa, linea, fragmento, _ in aciertos[:TOPE_DETALLE]:
                print("  %s:%d%s" % (relativa, linea or 0, " " + fragmento if fragmento else ""))


def _calibrar_paquete(raiz, paquete, capa, carpeta, archivos, detalle, extension):
    relativa = "%s/%s" % (paquetes.carpeta(paquete.nombre), paquetes.MODULO)
    print("== %s/%s: %s" % (capa, paquete.nombre, relativa))
    if paquetes.huella(os.path.join(raiz, paquetes.carpeta(paquete.nombre))) != paquete.huella:
        return None, ["no coincide con la huella de su lock: lo copiado cambio desde que se importo (reimporta el paquete antes de calibrar)"]
    sufijo = paquete.nombre.replace("-", "_")
    try:
        modulo = cargar_por_ruta(os.path.join(raiz, relativa), "reglas_paquete_%s" % sufijo)
    except FALLAS_DE_UN_PAQUETE as exc:
        return None, ["no se pudo cargar %s: %s: %s" % (relativa, type(exc).__name__, exc)]
    errores = []
    ctxs = [ctx_de(carpeta, ruta, capa) for ruta in archivos]
    precalcular = getattr(modulo, "precalcular", None)
    if callable(precalcular):
        try:
            precalcular(ctxs)
        except FALLAS_DE_UN_PAQUETE as exc:
            errores.append("precalcular: %s: %s" % (type(exc).__name__, exc))
    try:
        ids = _ids(modulo, errores)
    except FALLAS_DE_UN_PAQUETE as exc:
        ids = []
        errores.append("REGLAS: %s: %s" % (type(exc).__name__, exc))
    por_regla = {id_: [] for id_ in ids or []}
    for ctx in ctxs:
        try:
            hallazgos = list(modulo.verificar(ctx))
        except FALLAS_DE_UN_PAQUETE as exc:
            errores.append("%s: %s: %s" % (ctx["relativa"], type(exc).__name__, exc))
            continue
        for h in hallazgos:
            if not (es_hallazgo(h) and paquetes.id_del_paquete(paquete.prefijo, h["id"])):
                errores.append("%s: hallazgo invalido %r" % (ctx["relativa"], h))
                continue
            por_regla.setdefault(h["id"], []).append((ctx["relativa"], h.get("linea"), h.get("fragmento"), h.get("modo")))
    _mostrar(por_regla, detalle, len(archivos))
    if errores:
        return None, errores
    if ids is None:
        print("reglas: el paquete %s no declara REGLAS: no se calibra, y sus reglas solo avisan" % paquete.nombre, file=sys.stderr)
        return None, []
    try:
        fresco = cargar_por_ruta(os.path.join(raiz, relativa), "reglas_sembrado_paquete_%s" % sufijo)
    except FALLAS_DE_UN_PAQUETE as exc:
        return None, ["no se pudo cargar %s: %s: %s" % (relativa, type(exc).__name__, exc)]
    sembrados = calibracion.sembrados(fresco)
    try:
        requeridos = calibracion.requeridos(fresco)
    except FALLAS_DE_UN_PAQUETE as exc:
        return None, ["REGLAS: %s" % exc]
    piden = {id_: [] for id_ in ids if sembrados.get(id_) is not None}
    faltan = {id_: _sin_atrapar(raiz, lambda ctx: fresco.verificar(ctx), id_, sembrados[id_], capa, carpeta, extension, errores,
                                FALLAS_DE_UN_PAQUETE, piden=piden[id_])
              for id_ in piden}
    return (paquete.nombre, paquete.huella, ids, sembrados, faltan, por_regla, requeridos, piden), errores


def _anotar_caidas(id_, errores):
    for error in errores:
        print("reglas: %s: %s" % (id_, error), file=sys.stderr)


def _lo_que_piden(raiz, capa, extension, modulo, ids, sembrados):
    with contextlib.redirect_stderr(io.StringIO()):
        return _sembrados_de_la_capa(SimpleNamespace(raiz=str(raiz), extension=extension), modulo, ids, sembrados, capa, str(raiz), [], {})[1]


def _si_carga(ruta, nombre):
    try:
        return cargar_por_ruta(ruta, nombre)
    except calibracion.FALLAS_DEL_MODULO:
        return None


def _fuentes_de(raiz, config, capa):
    ruta = os.path.join(str(raiz), convencion.chequeo(capa))
    modulo = _si_carga(ruta, "modulo_por_revisar") if os.path.isfile(ruta) else None
    fuentes = [] if modulo is None else [(modulo, calibracion.fuente_del_modulo(capa, modulo, ruta))]
    for paquete in _paquetes_de(config, capa):
        modulo = _si_carga(os.path.join(str(raiz), paquetes.carpeta(paquete.nombre), paquetes.MODULO), "paquete_por_revisar")
        fuentes += [] if modulo is None else [(modulo, calibracion.fuente_del_paquete(paquete, modulo))]
    return fuentes


def solo_avisan(raiz, config, registro, capas=None):
    for capa in config["layers"] if capas is None else capas:
        for modulo, fuente in _fuentes_de(raiz, config, capa):
            avisos = {id_: calibracion.modo_efectivo({"id": id_, "modo": "bloqueo"}, fuente, registro, config["repos"], config["layers"]).get(calibracion.CLAVE)
                      for id_ in fuente.sembrados}
            apagadas = [id_ for id_ in sorted(avisos) if avisos[id_] is not None]
            por_probar = [id_ for id_ in apagadas if avisos[id_]["paso"] != calibracion.VER_DONDE_SALTA]
            piden = _lo_que_piden(raiz, capa, config["layers"][capa]["extensions"][0], modulo, por_probar, fuente.sembrados) if por_probar else {}
            yield from ((capa, id_, avisos[id_]) for id_ in apagadas if id_ not in por_probar or any(piden.get(id_, ())))


def dejaron_de_frenar(raiz, config, capa):
    registro = calibracion.registro(raiz)
    guardadas = registro.capas.get(capa) or {}

    def frenaba(id_):
        fuente = calibracion.Fuente(capa, guardadas[id_]["huella"], {id_: id_})
        return calibracion.modo_efectivo({"id": id_, "modo": "bloqueo"}, fuente, registro, {})["modo"] == "bloqueo"

    return {id_: aviso for _, id_, aviso in solo_avisan(raiz, config, registro, [capa])
            if id_ in guardadas and frenaba(id_)}


def _las_que_bloquean(copia):
    actual, capas = calibracion.registro(copia), config_loader.capas(copia)
    fuentes = [calibracion.Fuente(capa, calibracion.huella_del_archivo(ruta), actual.capas.get(capa) or {})
               for capa in capas for ruta in [os.path.join(copia, convencion.chequeo(capa))] if os.path.isfile(ruta)]
    try:
        fuentes += [calibracion.Fuente(paquete.capa, paquete.huella, (actual.paquetes.get(paquete.capa) or {}).get(nombre) or {}, nombre)
                    for nombre, paquete in (paquetes.leer_lock(copia) or {}).items()]
    except paquetes.LockRoto:
        pass
    return actual, fuentes, {id_: fuente for fuente in fuentes for id_ in fuente.sembrados
                             if calibracion.modo_efectivo({"id": id_, "modo": "bloqueo"}, fuente, actual, {})["modo"] == "bloqueo"}


def dejan_de_bloquear(raiz, ahora, antes):
    @functools.lru_cache(maxsize=None)
    def cargar(copia, capa):
        return _si_carga(os.path.join(copia, convencion.chequeo(capa)), "modulo_del_commit")

    def solo_avisaba(copia, id_, fuente):
        modulo = cargar(copia, fuente.capa) if fuente.paquete is None else None
        piden = _lo_que_piden(raiz, fuente.capa, config_loader.capas(copia)[fuente.capa]["extensions"][0], modulo, [id_],
                              calibracion.sembrados(modulo)).get(id_) if modulo is not None else None
        return bool(piden) and not any(piden)

    escritas, (actual, fuentes, bloquean) = matriz.lo_escrito(ahora), _las_que_bloquean(ahora)
    config, apagadas, ya_apagadas = None, {}, set()
    for copia in antes:
        try:
            previo, _, bloqueaban = _las_que_bloquean(copia)
        except config_loader.ConfigRota:
            continue
        de_antes = matriz.lo_escrito(copia)
        for id_, fuente in sorted(bloqueaban.items()):
            regla = de_antes.reglas.get(id_) if de_antes is not None and escritas is not None else None
            hoy = matriz.donde_quedo(id_, regla, escritas)
            destino = escritas.reglas[hoy].destino if regla is not None and hoy is not None else "chequeo"
            if hoy in bloquean or hoy in apagadas or id_ in ya_apagadas or destino != "chequeo":
                continue
            suya = next((una for una in fuentes if hoy in (una.sembrados if una.paquete else calibracion.sembrados(cargar(ahora, una.capa)))), None)
            if suya is None and regla is None or solo_avisaba(copia, id_, fuente):
                continue
            config = config or config_loader.lo_que_hay(raiz)[0]
            aviso = suya and calibracion.modo_efectivo({"id": hoy, "modo": "bloqueo"}, suya._replace(sembrados={hoy: True}), actual, config["repos"],
                                                       config["layers"])[calibracion.CLAVE]
            apagadas[hoy or id_] = aviso or YA_NO_CORRE
        ya_apagadas = {id_ for calibradas in previo.capas.values() for id_ in calibradas} - set(bloqueaban)
    return apagadas


def _sembrados_de_la_capa(guardado, modulo, ids, sembrados, capa, carpeta, errores, caidas):
    funciones = dict(calibracion.funciones_por_regla(modulo) or ())
    faltan, piden = {}, {}
    for id_ in ids:
        if sembrados.get(id_) is None or id_ in caidas:
            continue
        piden[id_] = []
        if id_ not in funciones:
            faltan[id_] = _sin_atrapar(guardado.raiz, lambda ctx: modulo.verificar(ctx), id_, sembrados[id_], capa, carpeta,
                                       guardado.extension, errores, piden=piden[id_])
            continue
        propios = []
        faltan[id_] = _sin_atrapar(guardado.raiz, lambda ctx, funcion=funciones[id_]: calibracion.correr_regla(funcion, ctx), id_,
                                   sembrados[id_], capa, carpeta, guardado.extension, propios, calibracion.FALLAS_DEL_MODULO, _de_la_regla(id_),
                                   piden[id_])
        if propios:
            caidas[id_] = propios
            _anotar_caidas(id_, propios)
    return faltan, piden


def _leer_linea_base(raiz):
    try:
        return Leida(linea_base.leer(raiz), os.path.lexists(os.path.join(raiz, linea_base.RUTA)), None)
    except linea_base.Ilegible as exc:
        return Leida({}, True, str(exc))


def _git_del_corpus(real, *args):
    return subprocess.run(["git", "-C", real, *args], capture_output=True, timeout=TOPE_DE_GIT, env=entorno_git())


def _sin_leer(respuesta, comando):
    escritas = [linea.strip() for linea in respuesta.stderr.decode("utf-8", errors="replace").splitlines() if linea.strip()]
    if not escritas:
        return GitSinLeer("git %s salió con %d" % (comando, respuesta.returncode))
    return GitSinLeer(next((linea for linea in escritas if linea.startswith(("fatal:", "error:"))), escritas[-1]))


def _rutas_de_git(crudo):
    return [ruta.decode("utf-8", errors="surrogateescape") for ruta in crudo.split(b"\0") if ruta]


def _prefijo(real, raiz_git):
    try:
        prefijo = rutas.relativa(real, raiz_git)
    except ValueError:
        return None
    return None if prefijo == ".." or prefijo.startswith("../") or not linea_base.ruta_guardable(prefijo) else prefijo


def _anclaje(carpeta, extensiones, con_sucios):
    real = os.path.realpath(carpeta)
    if _raiz_de_git(real) is None:
        return None
    try:
        r = _git_del_corpus(real, "rev-parse", "--show-toplevel", "--show-prefix")
        if r.returncode != 0:
            return _sin_leer(r, "rev-parse")
        raiz_git, ruta_en_git = (r.stdout.decode("utf-8", errors="surrogateescape").split("\n") + [""])[:2]
        respuestas = [("ls-files", _git_del_corpus(raiz_git, "ls-files", "-z", "--others", "--ignored", "--exclude-per-directory=.gitignore",
                                                   "--directory"))]
        if con_sucios:
            respuestas += [("status", _git_del_corpus(real, "status", "--porcelain", "-z", "--untracked-files=no", "--no-renames", "--", ".")),
                           ("ls-files", _git_del_corpus(real, "ls-files", "-z", "--full-name", "--others", "--exclude-per-directory=.gitignore",
                                                        "--", "."))]
    except subprocess.TimeoutExpired:
        return GitSinLeer("no terminó en %d s" % TOPE_DE_GIT)
    except (OSError, subprocess.SubprocessError) as exc:
        return GitSinLeer("%s: %s" % (type(exc).__name__, exc))
    for comando, respuesta in respuestas:
        if respuesta.returncode != 0:
            return _sin_leer(respuesta, comando)
    sin_commitear = []
    if con_sucios:
        sin_commitear = [ruta[3:] for ruta in _rutas_de_git(respuestas[1][1].stdout)] + _rutas_de_git(respuestas[2][1].stdout)
    return Anclaje(_prefijo(real, raiz_git), sin_commitear, frozenset(_rutas_de_git(respuestas[0][1].stdout)), ruta_en_git.rstrip("/") or ".")


def _clave_de_ruta(ruta):
    return unicodedata.normalize("NFC", ruta).casefold()


def _elegidos(elige, aciertos, contado, commiteado, anclaje, carpeta, ruta_en_el_repo):
    conteo, _, _, ignora = contado
    prefijo, renglones, lugares = "." if anclaje is None else anclaje.prefijo, {}, []
    for relativa, linea, fragmento, modo in aciertos:
        if modo != "bloqueo":
            continue
        if relativa not in renglones:
            renglones[relativa] = dict(lineas(decodificar(Path(carpeta, relativa).read_bytes())))
        lugares.append(Lugar(_en_git(prefijo, relativa), _en_git(ruta_en_el_repo, relativa), linea,
                             linea_base.normalizar(fragmento, ignora), renglones[relativa].get(linea, "")))
    return elige(lugares, conteo, commiteado)


def _del_commit(carpeta, commit, ruta):
    if commit is None:
        return None
    try:
        return guardado_en_git(carpeta, commit, ruta, TOPE_DE_GIT)
    except (OSError, subprocess.SubprocessError, SinComparar):
        return None


def _commiteados(id_, aciertos, contado, modulo, capa, carpeta, commit, anclaje):
    if anclaje is None:
        return Counter()
    conteo, _, _, ignora = contado
    cambiadas = {_clave_de_ruta(ruta): ruta for ruta in anclaje.sin_commitear}
    cambiadas.update({ruta: ruta for ruta in anclaje.sin_commitear})
    estaban = Counter()
    for relativa in dict.fromkeys(relativa for relativa, _, _, modo in aciertos if modo == "bloqueo"):
        ruta = _en_git(anclaje.prefijo, relativa)
        en_git = cambiadas.get(ruta) or cambiadas.get(_clave_de_ruta(ruta))
        if en_git is None:
            estaban.update({clave: n for clave, n in conteo.items() if clave[0] == ruta})
            continue
        crudo = _del_commit(carpeta, commit, en_git)
        if crudo is not None:
            de_antes = _recontar(_ctx(os.path.join(os.path.abspath(carpeta), relativa), relativa, crudo, capa), modulo)(id_) or ()
            estaban.update(linea_base.contar([(ruta, h.get("fragmento"), h["modo"]) for h in de_antes], ignora)[0])
    return conteo & estaban


def _en_git(prefijo, relativa):
    return relativa if prefijo == "." else "%s/%s" % (prefijo, relativa)


def _ignorada(ruta, ignorados):
    partes = ruta.split("/")
    return ruta in ignorados or any("/".join(partes[:n]) + "/" in ignorados for n in range(1, len(partes)))


def _conteos(ids, por_regla, anclaje, ignoran):
    prefijo = "." if anclaje is None else anclaje.prefijo
    return {id_: linea_base.contar([(_en_git(prefijo, relativa), fragmento, modo) for relativa, _, fragmento, modo in por_regla.get(id_, [])],
                                   ignoran.get(id_, False)) + (ignoran.get(id_, False),) for id_ in ids}


def _anclado(anclaje, corpus):
    return anclaje if corpus["repo"] is not None and isinstance(anclaje, Anclaje) and anclaje.prefijo is not None else None


def _comparables(corpus, anclado):
    return corpus["repo"] is None or anclado is not None


def _leer_escapes(raiz):
    try:
        return Registrados(escapes.leer(raiz), None)
    except OSError as exc:
        return Registrados(None, str(exc))


def _vueltas_anteriores(registrados, corpus, anclado):
    return escapes.vueltas(registrados.crudo) if registrados.crudo is not None and _comparables(corpus, anclado) else {}


def _renombrados(carpeta, commit):
    try:
        r = _git_del_corpus(carpeta, "-c", "diff.relative=false", "diff", "-M", "--name-status", "-z", "--no-color", "--diff-filter=R", commit, "--")
    except subprocess.TimeoutExpired:
        falla = GitSinLeer("no terminó en %d s" % TOPE_DE_GIT)
    except (OSError, subprocess.SubprocessError) as exc:
        falla = GitSinLeer("%s: %s" % (type(exc).__name__, exc))
    else:
        if r.returncode == 0:
            return {vieja: nueva for nueva, vieja in linea_base.renombres(r.stdout).items()}
        falla = _sin_leer(r, "diff")
    print(SIN_LOS_RENOMBRES % falla.motivo, file=sys.stderr)
    return {}


def _tras_los_renombres(carpeta, archivos, capa, corpus, anclaje, leida, vueltas, anteriores):
    if anclaje is None:
        return leida, vueltas
    estan, por_commit = {_en_git(anclaje.prefijo, Path(ruta).relative_to(carpeta).as_posix()) for ruta in archivos}, {}

    def al_dia(desde, aciertos):
        commit = desde["commit"]
        if desde["repo"] != corpus["repo"] or commit is None or all(uno["ruta"] in estan for uno in aciertos):
            return aciertos
        if commit not in por_commit:
            por_commit[commit] = {vieja: nueva for vieja, nueva in _renombrados(carpeta, commit).items() if nueva in estan}
        return [dict(uno, ruta=por_commit[commit].get(uno["ruta"], uno["ruta"])) for uno in aciertos]

    de_la_capa = {id_: dict(regla, entradas=al_dia(regla["corpus"], regla["entradas"])) for id_, regla in leida.capas.get(capa, {}).items()}
    if de_la_capa:
        leida = leida._replace(capas=dict(leida.capas, **{capa: de_la_capa}))
    return leida, {(una, id_): [dict(vuelta, aciertos=al_dia(anteriores[id_]["corpus"], vuelta["aciertos"])) for vuelta in suyas]
                   for (una, id_), suyas in vueltas.items() if una == capa and id_ in anteriores}


def _escapes(capa, ids, caidas, corpus, conteos, anteriores, leida, vueltas):
    hallados = []
    for id_ in dict.fromkeys(ids):
        if id_ in caidas or id_ not in anteriores:
            continue
        n = escapes.contar(anteriores[id_], leida.capas.get(capa, {}).get(id_), corpus, conteos[id_], vueltas.get((capa, id_), ()))
        if n:
            hallados.append((id_, n, anteriores[id_]["fecha"]))
    return hallados


def _vueltas_nuevas(capa, ids, calibradas, de_la_linea_base, conteos):
    nuevas = []
    for id_ in dict.fromkeys(ids):
        calibrada = calibradas.get(id_)
        if calibrada is None or calibrada["aciertos_en_bloqueo"] <= calibracion.confirmados(de_la_linea_base.get(id_)):
            continue
        conteo, _, _, ignora = conteos[id_]
        nuevas.append(escapes.vuelta(capa, id_, calibracion.huella_de_la_regla(calibrada), ignora, conteo))
    return nuevas


def _escapes_sin_guardar(raiz, modulo, capa, carpeta, ids, caidas, por_regla, anclaje, archivos):
    try:
        anteriores = calibracion.cargar(raiz).capas.get(capa)
    except calibracion.RegistroRoto:
        return []
    if not anteriores:
        return []
    corpus, leida = _corpus(raiz, carpeta, avisar=False), _leer_linea_base(raiz)
    if isinstance(anclaje, GitSinLeer) and corpus["repo"] is not None and leida.capas.get(capa):
        return []
    anclado = _anclado(anclaje, corpus)
    conteos = _conteos(ids, por_regla, anclado, linea_base.ignoran_mayusculas(modulo))
    vueltas = _vueltas_anteriores(_leer_escapes(raiz), corpus, anclado)
    leida, vueltas = _tras_los_renombres(carpeta, archivos, capa, corpus, anclado, leida, vueltas, anteriores)
    return _escapes(capa, ids, caidas, corpus, conteos, anteriores, leida, vueltas)


def _mostrar_escapes(hallados):
    for id_, n, desde in hallados:
        print(ESCAPES % (id_, n, desde))


def _con_su_arreglo(motivo, arreglo):
    return motivo if calibracion.MAS_NUEVO in motivo else "%s (%s)" % (motivo, arreglo)


def _sin_leer_la_linea_base(motivo):
    return "%s no se puede leer: %s" % (linea_base.RUTA, _con_su_arreglo(motivo, "arregla o borra el archivo antes de confirmar el legado"))


def _legado_invalido(legado, capa, ids, caidas, corpus, anclaje, leida, conteos, de_paquetes):
    if not legado:
        return None
    if corpus["repo"] is None:
        return ("la línea base guarda rutas relativas al repo: el legado se confirma con un corpus dentro de un repo declarado en %s"
                % config_loader.NOMBRE)
    if anclaje is None:
        return ("el corpus no está en un repo de git o su ruta no se puede guardar: la línea base guarda las rutas desde la raíz de git "
                "(git rev-parse --show-toplevel), como el hook")
    if leida.motivo is not None:
        return _sin_leer_la_linea_base(leida.motivo)
    for id_ in sorted(legado):
        if id_ in de_paquetes:
            return "%s es de un paquete: los paquetes no tienen línea base" % id_
        if id_ not in ids:
            return "%s no es una regla de REGLAS de la capa %s" % (id_, capa)
        if id_ in caidas:
            return "%s falló al calibrar: su legado no se puede confirmar" % id_
        faltan = sorted(legado[id_] - {linea_base.grupo(fragmento) for _, fragmento in conteos[id_][0]})
        if faltan:
            return "%s no tiene el grupo %s en este corpus: los grupos los da --guardar, debajo de la línea de su regla" % (id_, faltan[0])
    return None


def _raiz_de_git(carpeta):
    real = Path(os.path.realpath(carpeta))
    return next((str(p) for p in (real, *real.parents) if os.path.lexists(p / ".git")), None)


def _lo_que_se_perderia(raiz, capa, carpeta, ids, corpus, anclaje, leida):
    try:
        config, ausentes = config_loader.lo_que_hay(raiz)
    except config_loader.ConfigRota:
        config, ausentes = {"repos": {}}, None
    perdidas, con_que = [], None
    for id_, regla in leida.capas.get(capa, {}).items():
        repo, ruta = regla["corpus"]["repo"], regla["corpus"]["ruta"]
        if id_ not in ids or ausentes is not None and repo not in config["repos"] and repo not in ausentes:
            continue
        el_mismo = repo == corpus["repo"]
        donde = carpeta if el_mismo else config["repos"].get(repo, {}).get("path", "")
        raiz_git = _raiz_de_git(donde) if os.path.isdir(donde) else ""
        fuera = [entrada["ruta"] for entrada in regla["entradas"]
                 if not (el_mismo and anclaje is not None and linea_base._dentro(entrada["ruta"], anclaje.prefijo))
                 and raiz_git is not None and (raiz_git == "" or os.path.lexists(os.path.join(raiz_git, *entrada["ruta"].split("/"))))]
        if fuera and con_que is None:
            con_que = "«%s»" % (os.path.normpath(os.path.join(raiz_git, *ruta.split("/"))) if raiz_git else repo)
        perdidas += ["%s en %s" % (id_, una) for una in dict.fromkeys(fuera)]
    if not perdidas:
        return None
    vistas = ", ".join(perdidas[:RUTAS_NOMBRADAS]) + (" y %d más" % (len(perdidas) - RUTAS_NOMBRADAS) if len(perdidas) > RUTAS_NOMBRADAS else "")
    return SE_PERDERIA % (vistas, con_que, capa, linea_base.RUTA)


def _linea_base_nueva(legado, commiteados, capa, ids, caidas, corpus, anclaje, conteos, leida, calibradas):
    if leida.motivo is not None:
        return Nueva(None, {}, 0, "reglas: aviso, %s no se puede leer (%s): no se toca, y no hay línea base hasta arreglarlo o borrarlo"
                     % (linea_base.RUTA, leida.motivo))
    del_corpus = dict(corpus, ruta=anclaje.prefijo) if anclaje is not None and corpus["repo"] is not None else None
    de_la_capa, nueva, salen = leida.capas.get(capa, {}), {}, 0
    for id_ in ids:
        if id_ in caidas:
            if id_ in de_la_capa:
                nueva[id_] = de_la_capa[id_]
            continue
        conteo, _, _, ignora = conteos[id_]
        regla, fuera = linea_base.recalcular(de_la_capa.get(id_), del_corpus, conteo, ignora, legado.get(id_, set()),
                                             calibracion.huella_de_la_regla(calibradas[id_]), commiteados.get(id_, {}))
        salen += fuera
        if regla is not None:
            nueva[id_] = regla
    if not (nueva or leida.existe):
        return Nueva(None, {}, 0, None)
    return Nueva(dict(leida.capas, **{capa: nueva}), nueva, salen, None)


def _cita(fragmento):
    return fragmento if len(fragmento) <= LARGO_DE_LA_CITA else fragmento[:LARGO_DE_LA_CITA - 1] + "…"


def _mostrar_grupos(contado, regla, commiteado):
    conteo, sin_fragmento, sin_guardar, _ = contado
    for g in linea_base.grupos(conteo, regla):
        alto = " conteo alto (%d o más: antes de confirmarlo, propón acotar la regla)" % linea_base.CONTEO_ALTO if g.alto else ""
        print("  grupo %s aciertos=%d archivos=%d confirmados=%d%s: «%s»"
              % (g.id, g.aciertos, g.archivos, g.confirmados, alto, _cita(g.fragmento)))
    if sin_fragmento:
        print("  sin fragmento aciertos=%d: no entran en la línea base" % sin_fragmento)
    if sin_guardar:
        print("  sin guardar aciertos=%d: su ruta o su fragmento no se pueden guardar en la línea base" % sin_guardar)
    nuevos = Counter() if commiteado is None else conteo - commiteado
    if nuevos:
        rutas = sorted({ruta for ruta, _ in nuevos})
        print("  sin commitear aciertos=%d: cuentan como nuevos, corrígelos (%s%s)"
              % (sum(nuevos.values()), ", ".join(rutas[:3]), " y %d más" % (len(rutas) - 3) if len(rutas) > 3 else ""))


def _como_esta(raiz, relativa):
    try:
        with open(os.path.join(str(raiz), relativa), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def _antes_de_escribir(raiz, crudos, nuevo):
    if nuevo is None:
        return []
    antes = []
    for relativa, _ in crudos:
        try:
            antes.append((relativa, _como_esta(raiz, relativa)))
        except OSError as exc:
            print("reglas: no se pudo leer %s: %s" % (relativa, exc), file=sys.stderr)
            print(SIN_ESCAPES_NO_SE_GUARDA, file=sys.stderr)
            return None
    try:
        calibracion.preparar_bytes(escapes.ruta(raiz), nuevo)
    except OSError as exc:
        print("reglas: no se pudo escribir %s: %s" % (escapes.RUTA, exc), file=sys.stderr)
        print(SIN_ESCAPES_NO_SE_GUARDA, file=sys.stderr)
        return None
    return antes


def _avisar_sin_la_vuelta(motivo):
    print(AVISO_SIN_LA_VUELTA % (escapes.RUTA, motivo), file=sys.stderr)


def _preparar_la_vuelta(raiz, nuevo):
    if nuevo is None:
        return None
    try:
        calibracion.preparar_bytes(escapes.ruta(raiz), nuevo)
    except OSError as exc:
        _avisar_sin_la_vuelta(exc)
        return None
    return nuevo


def _descartar_escapes(raiz, nuevo):
    if nuevo is None:
        return
    try:
        calibracion.descartar_bytes(escapes.ruta(raiz))
    except OSError as exc:
        print("reglas: aviso, no se pudo borrar %s.nuevo: %s" % (escapes.RUTA, exc), file=sys.stderr)


def _deshacer(raiz, antes):
    for relativa, previo in reversed(antes):
        ruta = os.path.join(str(raiz), relativa)
        try:
            if previo is not None:
                calibracion.escribir_bytes(ruta, previo)
            elif os.path.lexists(ruta):
                os.remove(ruta)
        except OSError as exc:
            print(SIN_DESHACER % (relativa, exc), file=sys.stderr)
            return 1
    print(SE_DESHIZO % ", ".join(relativa for relativa, _ in antes), file=sys.stderr)
    return 1


def _avisar_que_git_no_leyo(anclaje):
    print("reglas: aviso, git no pudo leer el corpus (%s): los archivos que un .gitignore ignora quedan dentro del corpus" % anclaje.motivo,
          file=sys.stderr)


def guardar(ruta_modulo, capa, carpeta, ids, por_regla, archivos, errores, guardado, detalle, anclaje, caidas=None, elegir=None):
    caidas, modulo = {} if caidas is None else caidas, None
    if errores:
        return _no_se_guarda([])
    calibradas, ignoran = [], {}
    if ruta_modulo is not None:
        if ids is None:
            print("reglas: el modulo de la capa %s no declara REGLAS: no se guarda la calibracion" % capa, file=sys.stderr)
            return 2
        try:
            modulo = cargar_por_ruta(ruta_modulo, "reglas_sembrado_%s" % capa)
        except Exception as exc:
            return _no_se_guarda(["no se pudo cargar %s: %s: %s" % (ruta_modulo, type(exc).__name__, exc)])
        sembrados = calibracion.sembrados(modulo)
        try:
            requeridos = calibracion.requeridos(modulo)
        except Exception as exc:
            return _no_se_guarda(["REGLAS: %s" % exc])
        faltan, piden = _sembrados_de_la_capa(guardado, modulo, ids, sembrados, capa, carpeta, errores, caidas)
        if errores:
            return _no_se_guarda(errores)
        ignoran = linea_base.ignoran_mayusculas(modulo)
        calibradas.append((None, calibracion.huella_del_archivo(ruta_modulo), ids, sembrados, faltan, por_regla, requeridos, piden))
    for paquete in guardado.paquetes:
        calibrada, propios = _calibrar_paquete(guardado.raiz, paquete, capa, carpeta, archivos, detalle, guardado.extension)
        errores += ["paquete %s: %s" % (paquete.nombre, error) for error in propios]
        if calibrada is not None:
            calibradas.append(calibrada)
    if errores:
        return _no_se_guarda(errores)
    comun = {"archivos_del_corpus": len(archivos), "corpus": _corpus(guardado.raiz, carpeta), "fecha": datetime.date.today().isoformat()}
    corpus, del_modulo = comun["corpus"], ids if ruta_modulo is not None else []
    leida = _leer_linea_base(guardado.raiz)
    if isinstance(anclaje, GitSinLeer):
        if corpus["repo"] is not None and (guardado.legado or leida.capas.get(capa)):
            print("reglas: git no pudo leer el estado del corpus (%s): la línea base de la capa %s depende de él, así que no se "
                  "guarda nada; vuelve a correr cuando git funcione en %s" % (anclaje.motivo, capa, carpeta), file=sys.stderr)
            return 1
        _avisar_que_git_no_leyo(anclaje)
    anclaje = _anclado(anclaje, corpus)
    conteos = _conteos(del_modulo, por_regla, anclaje, ignoran)
    invalido = _legado_invalido(guardado.legado, capa, del_modulo, caidas, corpus, anclaje, leida, conteos,
                                {id_ for calibrada in calibradas if calibrada[0] is not None for id_ in calibrada[2]})
    if invalido:
        print("reglas: --legado: %s" % invalido, file=sys.stderr)
        print("reglas: el legado no se puede confirmar, asi que no se guarda la calibracion", file=sys.stderr)
        return 2
    elegir = {id_: elige for id_, elige in (elegir or {}).items() if id_ not in caidas}
    commiteados = {id_: _commiteados(id_, por_regla[id_], conteos[id_], modulo, capa, carpeta, corpus["commit"], anclaje)
                   for id_ in {**guardado.legado, **elegir}}
    legado = dict(guardado.legado, **{id_: _elegidos(elige, por_regla[id_], conteos[id_], commiteados[id_], anclaje, carpeta, corpus["ruta"])
                                      for id_, elige in elegir.items()})
    try:
        previas = _previas(guardado.raiz)
    except ErrorEntorno as exc:
        print("reglas: %s" % exc, file=sys.stderr)
        return 2
    registrados, anteriores = _leer_escapes(guardado.raiz), previas.capas.get(capa, {})
    sin_tocar = {id_: regla for id_, regla in leida.capas.get(capa, {}).items() if id_ in caidas}
    de_antes = _vueltas_anteriores(registrados, corpus, anclaje)
    leida, vueltas = _tras_los_renombres(carpeta, archivos, capa, corpus, anclaje, leida, de_antes, anteriores)
    se_perderia = _lo_que_se_perderia(guardado.raiz, capa, carpeta, set(del_modulo) - set(caidas), corpus, anclaje, leida)
    if se_perderia:
        print(se_perderia, file=sys.stderr)
        return 1
    leida = leida._replace(capas=dict(leida.capas, **{capa: {**leida.capas.get(capa, {}), **sin_tocar}}))
    hallados = _escapes(capa, del_modulo, caidas, corpus, conteos, anteriores, leida, vueltas)
    capas, de_paquetes = dict(previas.capas), dict(previas.paquetes)
    capas.pop(capa, None)
    de_paquetes[capa] = {}
    veredictos, conservadas = [], {}
    for nombre, huella, ids_, sembrados, faltan, por_regla_, requeridos, piden in calibradas:
        fallidas = caidas if nombre is None else {}
        reglas = {id_: dict(comun, huella=huella, atrapa_su_sembrado=id_ in faltan and not faltan[id_], aciertos=len(por_regla_[id_]),
                            aciertos_en_bloqueo=sum(1 for acierto in por_regla_[id_] if acierto[3] == "bloqueo"),
                            **({"requiere": list(requeridos[id_])} if id_ in requeridos else {})) for id_ in ids_ if id_ not in fallidas}
        if nombre is None:
            conservadas = {id_: anteriores[id_] for id_, fallas in caidas.items()
                           if anteriores.get(id_, {}).get("huella") == huella and all(isinstance(falla, SinEseCommit) for falla in fallas)}
            capas[capa] = {**reglas, **conservadas}
        else:
            de_paquetes[capa][nombre] = reglas
        veredictos += [(id_, reglas.get(id_), sembrados.get(id_), faltan.get(id_), nombre, any(piden.get(id_, ()))) for id_ in ids_]
    base = _linea_base_nueva(legado, commiteados, capa, del_modulo, caidas, corpus, anclaje, conteos, leida, capas.get(capa, {}))
    try:
        crudos = [] if base.capas is None else [(linea_base.RUTA, linea_base.serializar(base.capas))]
        crudos.append((calibracion.RUTA, calibracion.serializar(capas, de_paquetes)))
        anotados = [escapes.linea(comun["fecha"], capa, id_, n, desde, corpus) for id_, n, desde in hallados]
        nuevas = _vueltas_nuevas(capa, del_modulo, capas.get(capa, {}), base.capa, conteos) if _comparables(corpus, anclaje) else []
        nuevas += [de_antes[(capa, id_)][-1] for id_ in conservadas if (capa, id_) in de_antes]
        nuevo = None if registrados.crudo is None else escapes.con_la_vuelta(registrados.crudo, capa, anotados, nuevas)
    except (linea_base.Ilegible, calibracion.RegistroRoto, ValueError) as exc:
        return _no_se_guarda(["no se puede preparar el registro: %s" % exc])
    if registrados.crudo is None and anotados:
        print("reglas: no se pudo leer %s: %s" % (escapes.RUTA, registrados.motivo), file=sys.stderr)
        print(SIN_ESCAPES_NO_SE_GUARDA, file=sys.stderr)
        return 1
    if registrados.crudo is None and nuevas:
        _avisar_sin_la_vuelta(registrados.motivo)
    if anotados:
        antes = _antes_de_escribir(guardado.raiz, crudos, nuevo)
        if antes is None:
            return 1
    else:
        nuevo = _preparar_la_vuelta(guardado.raiz, nuevo)
    for relativa, crudo in crudos:
        try:
            calibracion.escribir_bytes(os.path.join(str(guardado.raiz), relativa), crudo)
        except OSError as exc:
            print("reglas: no se pudo escribir %s: %s" % (relativa, exc), file=sys.stderr)
            _descartar_escapes(guardado.raiz, nuevo)
            return 1
    if nuevo is not None:
        try:
            calibracion.confirmar_bytes(escapes.ruta(guardado.raiz))
        except OSError as exc:
            if not anotados:
                _avisar_sin_la_vuelta(exc)
            else:
                print("reglas: no se pudo escribir %s: %s" % (escapes.RUTA, exc), file=sys.stderr)
                return _deshacer(guardado.raiz, antes)
    print("calibracion guardada en %s" % calibracion.RUTA)
    if base.capas is not None:
        print("línea base guardada en %s" % linea_base.RUTA)
        if base.salen:
            print("%d entradas salen porque el corpus cambió" % base.salen)
    if anotados:
        print("escapes anotados en %s" % escapes.RUTA)
        _mostrar_escapes(hallados)
    if base.aviso is not None:
        print(base.aviso, file=sys.stderr)
    abiertas = _disputas(guardado.raiz)
    for id_, calibrada, sembrado, faltan, nombre, pide_bloqueo in veredictos:
        de_la_linea_base = base.capa.get(id_) if nombre is None else None
        print("%s %s" % (id_, CONSERVA_LA_DE_ANTES % conservadas[id_]["fecha"] if id_ in conservadas else FALLO_AL_CALIBRAR if calibrada is None else
                         _veredicto(id_, calibrada, sembrado, abiertas, faltan, pide_bloqueo, de_la_linea_base)))
        if nombre is None and calibrada is not None:
            _mostrar_grupos(conteos[id_], base.capa.get(id_), commiteados.get(id_))
    return 1 if caidas else 0


def _el_corpus(carpeta, extensiones, guardado):
    anclaje = _anclaje(carpeta, extensiones, guardado is not None)
    if guardado is None and isinstance(anclaje, GitSinLeer):
        _avisar_que_git_no_leyo(anclaje)
    recorrido = archivos_de(carpeta, extensiones, anclaje if isinstance(anclaje, Anclaje) else None)
    for fuera, motivo in ((recorrido.ignorados, "un .gitignore los ignora"), (recorrido.enlaces, "son un enlace o están dentro de uno")):
        if fuera:
            print("%d archivos quedan fuera del corpus porque %s" % (fuera, motivo))
    return anclaje, recorrido


def _vacio_por_lo_que_quedo_fuera(recorrido, guardado):
    fuera = recorrido.ignorados + recorrido.enlaces
    if guardado is None or recorrido.archivos or not fuera:
        return False
    print(CORPUS_VACIO % fuera, file=sys.stderr)
    return True


def calibrar(ruta_modulo, capa, carpeta, extensiones, detalle, guardado=None, raiz=None, elegir=None):
    if ruta_modulo is None:
        anclaje, recorrido = _el_corpus(carpeta, extensiones, guardado)
        if _vacio_por_lo_que_quedo_fuera(recorrido, guardado):
            return 2
        return guardar(None, capa, carpeta, None, {}, recorrido.archivos, [], guardado, detalle, anclaje)
    try:
        modulo = cargar_por_ruta(ruta_modulo, "reglas_modulo_%s" % capa)
    except Exception as exc:
        print("reglas: no se pudo cargar %s: %s: %s" % (ruta_modulo, type(exc).__name__, exc), file=sys.stderr)
        return 1
    errores = []
    anclaje, recorrido = _el_corpus(carpeta, extensiones, guardado)
    if _vacio_por_lo_que_quedo_fuera(recorrido, guardado):
        return 2
    archivos = recorrido.archivos
    ctxs = [ctx_de(carpeta, ruta, capa) for ruta in archivos]
    precalcular = getattr(modulo, "precalcular", None)
    if callable(precalcular):
        try:
            precalcular(ctxs)
        except Exception as exc:
            errores.append("precalcular: %s: %s" % (type(exc).__name__, exc))
    ids = _ids(modulo, errores)
    funciones = calibracion.funciones_por_regla(modulo)
    por_regla, caidas = {id_: [] for id_ in ids or []}, {}
    for ctx in ctxs:
        if funciones is not None:
            _por_cada_regla(funciones, ctx, por_regla, caidas)
            continue
        try:
            hallazgos = modulo.verificar(ctx)
        except Exception as exc:
            errores.append("%s: %s: %s" % (ctx["relativa"], type(exc).__name__, exc))
            continue
        for h in hallazgos:
            if not es_hallazgo(h):
                errores.append("%s: hallazgo invalido %r" % (ctx["relativa"], h))
                continue
            por_regla.setdefault(h["id"], []).append((ctx["relativa"], h.get("linea"), h.get("fragmento"), h.get("modo")))
    _mostrar(por_regla, detalle, len(archivos))
    if ids is None:
        print("reglas: el modulo de la capa %s no declara REGLAS: las reglas con 0 aciertos no aparecen" % capa,
              file=sys.stderr)
    for error in errores:
        print("reglas: %s" % error, file=sys.stderr)
    for id_, propios in caidas.items():
        _anotar_caidas(id_, propios)
    if guardado is None:
        if raiz is not None and ids is not None and not errores:
            _mostrar_escapes(_escapes_sin_guardar(raiz, modulo, capa, carpeta, ids, caidas, por_regla, anclaje, archivos))
        return 1 if errores or caidas else 0
    return guardar(ruta_modulo, capa, carpeta, ids, por_regla, archivos, errores, guardado, detalle, anclaje, caidas, elegir)


def correr_suite(suite):
    previo = sys.argv
    sys.argv = [str(suite)]
    try:
        runpy.run_path(str(suite), run_name="__main__")
    except SystemExit as exc:
        if exc.code is None or isinstance(exc.code, int):
            return exc.code or 0
        print(exc.code, file=sys.stderr)
        return 1
    except Exception:
        traceback.print_exc()
        return 1
    finally:
        sys.argv = previo
    return 0


def _volcar(salida, error):
    for crudo, flujo in ((salida, sys.stdout), (error, sys.stderr)):
        if crudo:
            flujo.write(crudo.decode("utf-8", errors="replace").replace("\r\n", "\n"))
            flujo.flush()


def correr_suite_de_paquete(raiz, paquete, relativa):
    malos = paquetes.enlaces(raiz, paquete.nombre)
    if malos:
        print("reglas: %s: enlace o fuera de su carpeta, no se corre" % ", ".join(malos), file=sys.stderr)
        return 1
    sys.stdout.flush()
    try:
        r = subprocess.run([sys.executable, "-I", "-c", ARRANQUE_DE_UNA_SUITE, SCRIPTS, str(Path(raiz) / relativa)],
                           capture_output=True, timeout=TOPE_DE_UNA_SUITE_DE_PAQUETE)
    except subprocess.TimeoutExpired as exc:
        _volcar(exc.stdout, exc.stderr)
        print("reglas: la suite %s no termino en %s s" % (relativa, TOPE_DE_UNA_SUITE_DE_PAQUETE), file=sys.stderr)
        return 1
    except OSError as exc:
        print("reglas: no se pudo correr la suite %s: %s" % (relativa, exc), file=sys.stderr)
        return 1
    _volcar(r.stdout, r.stderr)
    return r.returncode


def suites_de(capas, lock):
    suites = []
    for capa in capas:
        suites.append((capa, convencion.prueba(capa), None))
        suites += [("%s/%s" % (capa, paquete.nombre), "%s/%s" % (paquetes.carpeta(paquete.nombre), paquetes.SUITE), paquete)
                   for paquete in paquetes.de_la_capa(lock, capa)]
    return suites


def correr_todas(raiz, capas, lock):
    suites = suites_de(capas, lock or {})
    con = [suite for suite in suites if (Path(raiz) / suite[1]).is_file()]
    sin = [suite[0] for suite in suites if suite not in con]
    if sin:
        print("sin suite: %s" % ", ".join(sin))
    if not con:
        print("ninguna capa tiene suite")
        return 0
    rojas = []
    for nombre, relativa, paquete in con:
        print("== %s: %s" % (nombre, relativa))
        codigo = correr_suite(Path(raiz) / relativa) if paquete is None else correr_suite_de_paquete(raiz, paquete, relativa)
        if codigo != 0:
            rojas.append(nombre)
    probadas = dict.fromkeys(nombre.partition("/")[0] for nombre, _, _ in con)
    print("suites en rojo: %s" % ", ".join(rojas) if rojas else "odd-ws: las reglas pasaron sus pruebas (%s)" % ", ".join(probadas))
    return 1 if rojas else 0


class SinIncidente(Exception):
    pass


def _git_del_repo(arbol, repo, *args):
    try:
        return subprocess.run(["git", "-C", arbol, *args], capture_output=True, timeout=TOPE_DE_GIT, env=entorno_git())
    except (OSError, subprocess.SubprocessError) as exc:
        raise ErrorEntorno("git no pudo leer el repo %s: %s" % (repo, exc))


def _error_de_git(r):
    return r.stderr.decode("utf-8", errors="replace").strip() or "git salio con %d" % r.returncode


def _commit_del_repo(arbol, repo, referencia):
    if referencia.startswith("-"):
        return None
    r = _git_del_repo(arbol, repo, "rev-parse", "--verify", "--quiet", referencia + "^{commit}")
    if r.returncode == 0:
        return r.stdout.decode("ascii", errors="replace").strip()
    if r.returncode != 1:
        raise ErrorEntorno("git no pudo leer el repo %s: %s" % (repo, _error_de_git(r)))
    return None


def _revisiones(arbol, repo, commit):
    if commit is None:
        cabeza = _commit_del_repo(arbol, repo, "HEAD")
        if cabeza is None:
            raise SinIncidente("el repo %s no tiene commits: %s" % (repo, NUNCA_LLEGO))
        return [cabeza]
    corregido = _commit_del_repo(arbol, repo, commit)
    if corregido is None:
        raise ErrorEntorno("el commit %s no existe en el repo %s" % (commit, repo))
    padre = _commit_del_repo(arbol, repo, corregido + "^")
    if padre is None:
        raise SinIncidente("el commit %s no tiene padre: %s" % (corregido, NUNCA_LLEGO))
    return [padre, corregido]


def _ruta_vieja(encabezado):
    ruta = encabezado.rstrip("\t")
    if ruta == "/dev/null":
        return None
    return ruta[2:] if ruta.startswith("a/") else ruta


def _secciones(diff):
    renglones, secciones, i = diff.split("\n"), [], 0
    while i < len(renglones):
        renglon = renglones[i]
        i += 1
        if renglon.startswith("diff --git "):
            secciones.append({"ruta": None, "nuevo": False, "bloques": []})
            continue
        if not secciones:
            continue
        if renglon.startswith("--- "):
            secciones[-1]["ruta"] = _ruta_vieja(renglon[4:])
            secciones[-1]["nuevo"] = secciones[-1]["ruta"] is None
            continue
        encontrado = BLOQUE_DEL_DIFF.match(renglon)
        if encontrado is None:
            continue
        ini = int(encontrado.group(1))
        viejas = int(encontrado.group(2)) if encontrado.group(2) is not None else 1
        nuevas = int(encontrado.group(4)) if encontrado.group(4) is not None else 1
        n, faltan_viejas, faltan_nuevas, quitadas = ini, viejas, nuevas, set()
        while (faltan_viejas > 0 or faltan_nuevas > 0) and i < len(renglones):
            marca = renglones[i][:1]
            i += 1
            if marca == "-":
                quitadas.add(n)
                n, faltan_viejas = n + 1, faltan_viejas - 1
            elif marca == "+":
                faltan_nuevas -= 1
            elif marca != "\\":
                n, faltan_viejas, faltan_nuevas = n + 1, faltan_viejas - 1, faltan_nuevas - 1
        if secciones[-1]["ruta"] is not None and viejas > 0:
            secciones[-1]["bloques"].append((ini, ini + viejas - 1, quitadas))
    return secciones


def incidente(raiz, repo, commit):
    try:
        repos = config_loader.cargar(raiz)["repos"]
    except config_loader.ConfigRota as exc:
        raise ErrorEntorno("%s roto: %s" % (config_loader.NOMBRE, exc))
    if repo not in repos:
        raise ErrorEntorno("el repo %s no esta declarado en %s (repos: %s)" % (repo, config_loader.NOMBRE, ", ".join(repos) or "ninguno"))
    arbol = repos[repo]["path"]
    try:
        revisiones = _revisiones(arbol, repo, commit)
    except SinIncidente as exc:
        print("reglas: %s" % exc, file=sys.stderr)
        return 1
    r = _git_del_repo(arbol, repo, "-c", "core.quotePath=false", "-c", "diff.renames=true", "diff", "--no-color", "--no-ext-diff",
                      "--no-textconv", "--ignore-submodules", "-U3", "--inter-hunk-context=0", "--src-prefix=a/",
                      "--dst-prefix=b/", *revisiones, "--")
    if r.returncode != 0:
        raise ErrorEntorno("git no pudo leer el repo %s: %s" % (repo, _error_de_git(r)))
    secciones = _secciones(r.stdout.decode("utf-8", errors="replace"))
    if not secciones:
        print("reglas: %s" % ("no hay cambios contra HEAD en el repo %s: si la corrección ya está commiteada, pasa --commit <commit>; "
                              "si el error nunca llegó a un commit, %s" % (repo, CON_EL_TEXTO) if commit is None else
                              "el commit %s no cambia nada en el repo %s" % (revisiones[-1], repo)),
              file=sys.stderr)
        return 1
    if not any(seccion["bloques"] for seccion in secciones):
        print("reglas: %s" % ("la corrección solo crea archivos: %s" % NUNCA_LLEGO if all(s["nuevo"] for s in secciones) else
                              "el diff de la corrección no tiene líneas viejas de texto (un archivo vacío, un binario o solo "
                              "permisos): no hay líneas reales que atar"), file=sys.stderr)
        return 1
    base, vistas, limite, salida = revisiones[0], {}, porque.hasta(TOPE_DE_GIT), []
    for seccion in secciones:
        for ini, fin, quitadas in seccion["bloques"]:
            ubicacion = "%s:%s@%s:%d-%d" % (repo, seccion["ruta"], base, ini, fin)
            partes, defecto = desviaciones.ubicacion(ubicacion, repos)
            leidas = None if defecto else porque.lineas_de_la_desviacion(arbol, partes, limite, vistas)
            if not defecto and (leidas is None or len(leidas) < fin - ini + 1):
                defecto = "git no pudo leer %s en %s" % (seccion["ruta"], base)
            if defecto:
                print("reglas: aviso, se omite un bloque de %s: %s" % (seccion["ruta"], defecto), file=sys.stderr)
                continue
            salida.append(ubicacion)
            salida += ["  %*d %s %s" % (len(str(fin)), n, "-" if n in quitadas else " ", texto) for n, texto in enumerate(leidas, ini)]
    if not salida:
        print("reglas: ningún bloque del diff da una ubicación que la calibración pueda leer", file=sys.stderr)
        return 1
    print("\n".join(salida))
    return 0


def _lock_de_la_friccion(raiz, declaradas):
    try:
        return _lock(raiz, declaradas), []
    except ErrorEntorno as exc:
        return {}, ["%s: no se leen los paquetes, así que los IDs de sus reglas van fuera de la matriz" % exc]


def contar_friccion(raiz, tickets):
    from odd_ws import friccion

    declaradas = _declaradas(raiz)
    for ticket in tickets:
        if not os.path.isdir(ticket):
            raise ErrorEntorno("no existe la carpeta del ticket %s" % ticket)
    try:
        elegidos = friccion.tickets_dados(raiz, tickets) if tickets else friccion.tickets_de_la_instancia(raiz)
        lock, sin_paquetes = _lock_de_la_friccion(raiz, declaradas)
        ids, avisos, vivas = friccion.ids_de_la_matriz(raiz, declaradas, lock)
        avisos = sin_paquetes + avisos
    except friccion.ErrorDeEntorno as exc:
        raise ErrorEntorno(str(exc))
    contada = friccion.contar(elegidos)
    for aviso in avisos:
        print("reglas: aviso, %s" % aviso, file=sys.stderr)
    print("\n".join(friccion.lineas(contada, ids, friccion.disparos_por_id(raiz), SENALAR_DESDE, vivas)))
    for falla in contada.fallas:
        print("reglas: %s" % falla, file=sys.stderr)
    return 1 if contada.fallas else 0


def medir(raiz):
    from odd_ws import bloqueos, proporcion

    _declaradas(raiz)
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota as exc:
        raise ErrorEntorno("%s roto: %s" % (config_loader.NOMBRE, exc))
    try:
        de_la_matriz, avisos = proporcion.resumen(raiz, config["layers"], config["repos"])
    except proporcion.ErrorDeEntorno as exc:
        raise ErrorEntorno(str(exc))
    salida = [*disparos.en_corto(raiz), proporcion.en_corto(raiz, config["layers"]), bloqueos.en_corto(raiz), "== el hook", *disparos.resumen(raiz), "== el guard", *bloqueos.resumen(raiz),
              "== los escapes", *escapes.resumen(raiz), "== la matriz", *de_la_matriz]
    for aviso in avisos:
        print("reglas: aviso, %s" % aviso, file=sys.stderr)
    print("\n".join(salida))
    return 0


def construir_parser():
    p = argparse.ArgumentParser(prog="reglas.py", allow_abbrev=False,
                                description="Corridas sueltas del modulo de una capa de la instancia: su suite, su calibracion y sus "
                                            "disparos, y la friccion de cada regla en las revisiones de los tickets.")
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--test", nargs="?", const=TODAS, metavar="CAPA",
                      help="corre %s como __main__ y sale con su codigo; sin CAPA, la suite de cada capa que tenga una. "
                      "Con paquetes en %s, corre tambien %s de cada paquete de la capa, tras la suya y en su propio "
                      "proceso (tope de %d s), y sale con 1 si alguna queda en rojo"
                      % (convencion.prueba("<capa>"), paquetes.LOCK, "%s/%s" % (paquetes.carpeta("<paquete>"), paquetes.SUITE),
                         TOPE_DE_UNA_SUITE_DE_PAQUETE))
    modo.add_argument("--calibrar", nargs=2, metavar=("CAPA", "CARPETA"),
                      help="pasa los archivos de la capa bajo CARPETA por %s como nuevos y cuenta los aciertos por regla. "
                      "Deja fuera .git, node_modules, los enlaces (y lo que esta dentro de uno) y, si CARPETA esta en un repo de "
                      "git, lo que ignora un .gitignore del repo (no .git/info/exclude ni el core.excludesFile del usuario: el "
                      "mismo commit calibra igual en otra maquina); un archivo trackeado dentro de una carpeta ignorada sigue "
                      "adentro. Dice en una linea cuantos archivos quedaron fuera por cada motivo. Si git no puede leer el "
                      "corpus, lo ignorado queda adentro y lo avisa por stderr"
                      % convencion.chequeo("<capa>"))
    modo.add_argument("--disparos", action="store_true",
                      help="resume %s: por cada regla, cuantas veces bloqueo, aviso (con el motivo) y quedo corregida en la "
                      "edicion siguiente del mismo archivo, y cuantas disputas se abrieron en la historia de git de %s; y por "
                      "capa, cuantas ediciones verifico el hook y cuantas quedaron limpias (desde la %s)"
                      % (convencion.DISPAROS, calibracion.DISPUTAS, disparos.DESDE_LA_VERSION))
    modo.add_argument("--incidente", metavar="REPO",
                      help="por cada bloque del diff de una correccion en REPO, un repo de %s, imprime la ubicacion de su lado "
                      "viejo, <repo>:<ruta>@<hash>:<ini>-<fin> con 3 lineas de contexto, y debajo esas lineas, con - las que la "
                      "correccion quito. Sin --commit, el diff es lo sin commitear contra HEAD, y el hash, el de HEAD. Sale con 1 "
                      "si no hay lineas viejas que atar: sin cambios, solo archivos nuevos o un incidente que nunca llego a un commit"
                      % config_loader.NOMBRE)
    modo.add_argument("--friccion", nargs="*", metavar="TICKET",
                      help="cuenta, sin escribir nada, los hallazgos de cada regla de %s en los reportes que rescato /odd-ws:revisar "
                      "(revision/<ronda>/corridas/<nombre>.md, cada linea [SEVERIDAD] <ID | sin ID> ruta:linea) y los rechequeos "
                      "que causo: uno por cada ronda con un hallazgo suyo que otra ronda nombra como previo en su recibo.json. "
                      "Una ronda -sombra no cuenta. La regla de un paquete de %s, de una capa declarada, sale con (paquete "
                      "<nombre>): su ID esta en la matriz.csv del paquete. Un ID que no esta en ninguna matriz va aparte, como "
                      "fuera de la matriz, y sin ID tambien. Los hallazgos que citan una regla que no esta en descarte son "
                      "recaidas: la regla ya existia y el problema volvio; los cuenta y los nombra por regla en una linea, "
                      "si hay alguno. Marca las reglas con %d rechequeos o mas, ordenadas por rechequeos y hallazgos; con %s, suma los "
                      "disparos de cada una. Por revisor, suma los tokens de corridas/costo.json de la primera revision y de los "
                      "rechequeos, y lo marca si los rechequeos cuestan mas. Cada TICKET es la carpeta de un ticket de la "
                      "instancia, relativa a la carpeta actual y no a --raiz; uno repetido cuenta una vez. Sin TICKET, lee los "
                      "tickets de la instancia, archivados incluidos. Sale con 0 aunque no haya revisiones, con 1 si alguna ronda "
                      "no se pudo leer (las demas se cuentan, tambien las que la rechequean, y lo que fallo va a stderr) y con 2 "
                      "por un error de uso o de entorno, como una carpeta que no es un ticket"
                      % (convencion.MATRIZ, paquetes.LOCK, SENALAR_DESDE, convencion.DISPAROS))
    modo.add_argument("--medir", action="store_true",
                      help="junta en una salida, sin escribir nada, lo que dice si las reglas funcionan: una frase, si hay "
                      "ediciones anotadas, y despues cada parte tras su encabezado: == el hook, las lineas de --disparos; == el guard, los bloqueos y las preguntas de "
                      "guard_comandos en %s, por clave y host; == los escapes, los de cada regla que anoto la recalibracion en "
                      "%s, sumados desde la primera fecha; y == la matriz, las filas vivas de %s (las que no estan en descarte) "
                      "por destino, cuantas son de chequeo y en que proporcion, cuantas de ellas pueden bloquear y cuantas solo "
                      "avisan, como lo decidiria el hook con su calibracion, cuales nunca saltaron, y cuantas son sembradas (con una linea <ID>: "
                      "sembrada de ... en %s, la marca que cerrar anota desde la 0.40.0) y cuantas no tienen esa marca: las de una correccion, y las sembradas antes de la 0.40.0. Las matrices de los paquetes no cuentan. Una capa con "
                      "filas de chequeo y sin modulo, o con un modulo que no carga, lo avisa por stderr y sus filas solo avisan. "
                      "Sale con 0, y con 2 por un error de uso o de entorno, como una matriz ilegible"
                      % (convencion.BLOQUEOS, escapes.RUTA, convencion.MATRIZ, convencion.EVIDENCIA))
    p.add_argument("--commit", metavar="COMMIT",
                   help="con --incidente: la correccion es ese commit, que se compara con su padre, y el hash es el del padre")
    p.add_argument("--detalle", action="store_true",
                   help="con --calibrar: <relativa>:<linea> <fragmento> por acierto (hasta %d por regla)" % TOPE_DETALLE)
    p.add_argument("--guardar", action="store_true",
                   help="con --calibrar: guarda en %s, por cada regla de REGLAS, la huella del modulo, si atrapa su sembrado, "
                   "los aciertos y el corpus. Calibra tambien cada paquete de la capa en %s, aparte y con la huella de su lock; "
                   "una capa sin modulo propio calibra solo sus paquetes. Una regla bloquea solo con esa calibracion al dia y sin "
                   "disputa abierta en %s. El modo lo elige el modulo en cada hallazgo y el hook bloquea solo los que piden "
                   "bloqueo: si ningun hallazgo del sembrado lo pide, la linea de la regla dice que puede bloquear si un acierto "
                   "pide bloqueo. No guarda si hubo errores (sale con 1), si el modulo no declara REGLAS ni si todos "
                   "los archivos de la capa bajo CARPETA quedan fuera porque un .gitignore los ignora o son un enlace (sale con 2: "
                   "ninguna regla se calibraria contra codigo). "
                   "Si cada regla de REGLAS trae su funcion en verificar, la que revienta o da un hallazgo invalido no frena a las "
                   "demas: se guardan las otras y sale con 1. Una que solo falla porque este clon no tiene el commit de su error conserva "
                   "la calibracion que tenia, si el modulo no cambio. Debajo de la linea de cada regla del modulo, sus grupos: uno por "
                   "fragmento distinto de sus aciertos en bloqueo, con los espacios y los fines de linea normalizados (y las "
                   "mayusculas, si la regla trae ignora_mayusculas=True), con su id, sus aciertos, sus archivos, cuantos ya "
                   "confirmo --legado y, con %d o mas, la marca de conteo alto; aparte, los aciertos sin fragmento y los de una "
                   "ruta o un fragmento que no se pueden guardar. "
                   "Si %s existe, lo recalcula aunque no se pase --legado: solo "
                   "baja, y sigue al corpus de esta calibracion y a un archivo renombrado en git. Si con esta carpeta se perderia codigo "
                   "aceptado que sigue ahi (otro repo de la capa, o una carpeta mas angosta), no guarda nada y sale con 1; si git no puede leer el estado del corpus y la capa tiene linea "
                   "base o se pasa --legado, no escribe nada y sale con 1. "
                   "Al recalibrar la misma carpeta, dice por regla del modulo ya calibrada sus escapes, con la fecha de la "
                   "calibracion anterior: los aciertos en bloqueo de hoy que no estaban en su linea base ni en esa calibracion, "
                   "uno por uno, por su ruta y su fragmento normalizado (si esa calibracion no guardo sus aciertos, por numero: "
                   "los de hoy fuera de la linea base, menos los que ya tenia sin confirmar); y los suma al final de %s, una "
                   "linea por regla, que se commitea con la calibracion. En el mismo archivo guarda, por cada regla del modulo con "
                   "aciertos en bloqueo sin confirmar, los de esta calibracion, para compararlos en la siguiente. Si ese archivo no "
                   "se puede escribir y hay escapes, no guarda nada y sale con 1; sin escapes, guarda la calibracion y lo avisa. Sin --guardar, dice los mismos escapes sin escribir nada"
                   % (calibracion.RUTA, paquetes.LOCK, calibracion.DISPUTAS, linea_base.CONTEO_ALTO, linea_base.RUTA, escapes.RUTA))
    p.add_argument("--legado", action="append", metavar="ID=GRUPO[,GRUPO...]",
                   help="con --guardar: confirma como legado esos grupos de la regla ID del modulo de la capa, con el id que da "
                   "--guardar a cada grupo, y guarda en %s cada ruta desde la raiz de git (git rev-parse --show-toplevel) con su "
                   "fragmento normalizado y cuantas veces aparece, atada a la calibracion de la regla. Se repite para cada regla. "
                   "Solo baja: al recalibrar, cada conteo baja a lo que queda en el corpus y una entrada que deja de aparecer se "
                   "borra, y no vuelve sin confirmarse otra vez; lo que ya no existe sale y se cuenta. Un grupo con %d "
                   "aciertos o mas sugiere una regla demasiado amplia: antes de confirmarlo, se propone acotarla. De cada archivo confirma "
                   "solo lo que ya esta en el commit de HEAD y sigue en el disco: lo que esta solo en el disco o en el indice cuenta "
                   "como nuevo, y una linea sin commitear dice cuanto y donde. Necesita un corpus "
                   "dentro de un repo declarado y de git, y las reglas de un paquete no tienen linea base. "
                   "Una regla o un grupo que no estan en este corpus, una "
                   "regla que fallo o un %s ilegible "
                   "salen con 2 sin escribir nada, y un git que no puede leer el estado del corpus (un indice roto, un plazo "
                   "vencido, git que falta), con 1. Una regla con todos sus aciertos en bloqueo del corpus confirmados puede bloquear "
                   "lo nuevo: el hook, el fin del turno, el triaje y la compuerta del writer no informan un acierto confirmado (la "
                   "misma regla, la misma ruta, o la que "
                   "le dio git mv desde el commit del corpus, y el mismo fragmento normalizado) hasta su conteo en el archivo entero, "
                   "y bloquean uno mas. Si la entrada de la regla en %s cambia sin pasar por este --guardar (otro plugin, otra "
                   "mano), su linea base no vale y la regla vuelve a solo avisar"
                   % (linea_base.RUTA, linea_base.CONTEO_ALTO, linea_base.RUTA, calibracion.RUTA))
    p.add_argument("--raiz", help="raiz de la instancia (por defecto, la de la sesion)")
    return p


def _previas(raiz):
    try:
        return calibracion.cargar(raiz)
    except calibracion.RegistroRoto as exc:
        raise ErrorEntorno("%s roto: %s" % (calibracion.RUTA, _con_su_arreglo(str(exc), "arregla o borra el archivo y calibra de nuevo")))


def _legado(parser, valores):
    pedidos = {}
    for valor in valores or ():
        id_, igual, grupos = valor.partition("=")
        partes = grupos.split(",")
        if not igual or not id_ or id_ != id_.strip() or not all(linea_base.GRUPO_RE.fullmatch(parte) for parte in partes):
            parser.error("--legado espera ID=GRUPO[,GRUPO...], con cada GRUPO de %d hexadecimales como los da --guardar; vino %r"
                         % (linea_base.LARGO_DEL_GRUPO, valor))
        pedidos.setdefault(id_, set()).update(partes)
    return pedidos


def _comprobar_linea_base(raiz, legado):
    motivo = _leer_linea_base(raiz).motivo if legado else None
    if motivo is not None:
        raise ErrorEntorno(_sin_leer_la_linea_base(motivo))


def _activos(raiz, capa):
    declaradas = _declaradas(raiz)
    _lock(raiz, declaradas)
    return paquetes.activos(raiz, capa, declaradas)


def main(argv=None, elegir=None):
    parser = construir_parser()
    try:
        args = parser.parse_args(argv)
        if args.detalle and not args.calibrar:
            parser.error("--detalle solo va con --calibrar")
        if args.guardar and not args.calibrar:
            parser.error("--guardar solo va con --calibrar")
        if args.legado and not args.guardar:
            parser.error("--legado solo va con --guardar")
        legado = _legado(parser, args.legado)
        if args.commit is not None and args.incidente is None:
            parser.error("--commit solo va con --incidente")
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    capa = args.calibrar[0] if args.calibrar else args.test
    try:
        raiz = args.raiz or raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise ErrorEntorno(motivo_sin_instancia(os.environ, os.getcwd(),
                                                    "no hay %s en la carpeta de la sesion ni en sus padres (pasa --raiz)" % config_loader.NOMBRE))
        if args.disparos:
            print("\n".join(disparos.resumen(raiz)))
            return 0
        if args.incidente is not None:
            return incidente(raiz, args.incidente, args.commit)
        if args.friccion is not None:
            return contar_friccion(raiz, args.friccion)
        if args.medir:
            return medir(raiz)
        if capa is TODAS:
            declaradas = _declaradas(raiz)
            capas = list(declaradas)
            lock = _lock(raiz, declaradas)
        else:
            datos = _capa(raiz, capa)
            if args.test:
                lock = _lock(raiz, _declaradas(raiz))
                if not paquetes.de_la_capa(lock, capa):
                    suite = _existente(raiz, convencion.prueba(capa), "suite", capa)
            else:
                carpeta = args.calibrar[1]
                if not os.path.isdir(carpeta):
                    raise ErrorEntorno("%s no es una carpeta" % carpeta)
                activos = _activos(raiz, capa) if args.guardar else []
                sin_modulo = bool(activos) and not (Path(raiz) / convencion.chequeo(capa)).is_file()
                modulo = None if sin_modulo else _existente(raiz, convencion.chequeo(capa), "modulo", capa)
                guardado = None
                if args.guardar:
                    _previas(raiz)
                    guardado = Guardado(raiz, datos["extensions"][0].lower(), {e.lower() for e in datos["extensions"]}, activos, legado)
                    _comprobar_linea_base(raiz, legado)
    except ErrorEntorno as exc:
        print("reglas: %s" % exc, file=sys.stderr)
        return 2
    if capa is TODAS:
        return correr_todas(raiz, capas, lock)
    if args.test:
        return correr_todas(raiz, [capa], lock) if paquetes.de_la_capa(lock, capa) else correr_suite(suite)
    return calibrar(modulo, capa, carpeta, {e.lower() for e in datos["extensions"]}, args.detalle, guardado, raiz, elegir)


if __name__ == "__main__":
    correr_cli(main, "reglas")
