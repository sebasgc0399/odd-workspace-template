import sys

sys.dont_write_bytecode = True

import argparse
import contextlib
import csv
import datetime
import io
import itertools
import json
import os
import re
import shutil
import subprocess
import tempfile
import types
from collections import namedtuple
from pathlib import Path

import config_loader
import matriz
import reglas
from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import desviaciones, escapes, linea_base, paquetes
from odd_ws.archivos import con_paciencia, reemplazar
from odd_ws.comun import cargar_por_ruta, entorno_git, raiz_de_instancia

SIN_SU_TEXTO = ("skill", "reviewer-PR", "criterios")
SIN_PORQUE = ("chequeo", "guard", "descarte")
POSIBLES = (convencion.MATRIZ, convencion.EVIDENCIA, linea_base.RUTA, calibracion.RUTA, escapes.RUTA)
TOPE_DE_ERRORES = 3
RE_ID = re.compile(r"(?m)^([ \t]+id[ \t]*=[ \t]*)ID\b")
RE_ID_DE_LA_PASIVA = re.compile(r"\s*([-*+]?[ \t]*[*`]*)ID\b")
FORMA_DE_LA_REGLA = "la regla es una clase con la línea `id = ID`, una sola vez: el id lo pone el comando"
FORMA_DEL_SEMBRADO = ('el `sembrado` de la regla falta o está mal escrito. Es el error que tiene que atrapar: {"ruta": "db/pedidos.sql", "texto": …}, '
                      'con la ruta relativa al repo y con / en vez de \\, un texto, {"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"} o una '
                      'lista')
LOS_PORQUES = ("una regla que no es chequeo dice por qué al comienzo de --motivo: (a) ningún código lo puede comprobar; (b) haría falta "
               "un AST; (c) el código viejo no la deja calibrar; (d) podría ser chequeo y queda pendiente; (e) es conocimiento para escribir")
MODULO_VACIO = Path(__file__).resolve().parent.parent / "plantillas" / "reglas" / "verificar.py"
VACIO_DE_ANTES = "REGLAS = () def verificar(ctx): return []"
SUMA = "\n\nREGLAS += (%s(),)\n"
SU_VERIFICAR = """

def verificar(ctx, _antes=verificar, _reglas=REGLAS[:], _nueva=%s()):
    global REGLAS
    todas, REGLAS = REGLAS, _reglas
    try:
        return [*_antes(ctx), *_nueva.verificar(ctx)]
    finally:
        REGLAS = todas
"""

NO_ESCRIBIO = "No se escribió nada."
SE_DESHIZO = "Se deshizo todo: los archivos y el índice quedaron como estaban."

Cambio = namedtuple("Cambio", ("ruta", "antes", "nuevo"))
Pieza = namedtuple("Pieza", ("nuevo", "dice", "errores", "incidentes", "severidad"), defaults=((), (), (), None))
Ensayo = namedtuple("Ensayo", ("id", "cambios", "error", "dice", "lista"))


class NoSirve(Exception):
    def __init__(self, motivo, cola=NO_ESCRIBIO):
        super().__init__(motivo)
        self.cola = cola


def _texto_de(raiz, relativa):
    crudo = reglas._como_esta(raiz, relativa)
    return None if crudo is None else crudo.decode("utf-8")


def _poner(raiz, relativa, crudo):
    ruta = Path(raiz) / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con_paciencia(lambda: reemplazar(ruta, crudo))


def _al_final(texto, nuevo, en_blanco=0):
    fin = "\r\n" if "\r\n" in texto else "\n"
    base = texto + (fin if texto and not texto.endswith("\n") else "")
    return base + ("\n" * en_blanco + nuevo).replace("\n", fin)


def _una_linea(texto):
    return " ".join(texto.split())


def _copiar(raiz, copia, capa):
    de_las_reglas = [ruta.relative_to(raiz) for carpeta in (convencion.REGLAS, convencion.REGISTRO) for ruta in (raiz / carpeta).rglob("*")]
    for relativa in (config_loader.NOMBRE, config_loader.NOMBRE_LOCAL, *matriz.cargar_archivos(raiz, [capa]), *de_las_reglas):
        if (raiz / relativa).is_file():
            (copia / relativa).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(raiz / relativa, copia / relativa)
    return copia


def _correr(principal, *argv):
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        principal(list(argv))
    return salida.getvalue().splitlines(), [linea.removeprefix("reglas: ") for linea in error.getvalue().splitlines()]


def _siguiente(prefijo, texto_de_la_matriz, modulo):
    forma = re.escape(prefijo) + r"-([0-9]{2,})"
    ids = [fila[0] for fila in csv.reader(io.StringIO(texto_de_la_matriz, newline="")) if fila and re.fullmatch(forma, fila[0])]
    ids += [m.group(0) for m in re.finditer(r"\b%s\b" % forma, modulo or "")]
    return "%s-%02d" % (prefijo, max((int(id_.rpartition("-")[2]) for id_ in ids), default=0) + 1)


def _cargar(copia, relativa):
    try:
        return cargar_por_ruta(str(copia / relativa), "modulo_por_graduar")
    except calibracion.FALLAS_DEL_MODULO as exc:
        raise NoSirve("%s no carga: %s: %s" % (relativa, type(exc).__name__, exc)) from None


def _con_la_clase(copia, relativa, fragmento, id_):
    con_id, veces = RE_ID.subn(lambda m: '%s"%s"' % (m.group(1), id_), fragmento)
    if veces != 1:
        raise NoSirve(FORMA_DE_LA_REGLA)
    modulo = _cargar(copia, relativa)
    antes = {nombre: valor for nombre, valor in vars(modulo).items() if not nombre.startswith("__")}
    espacio = dict(vars(modulo))
    try:
        exec(compile(con_id, "la regla", "exec", dont_inherit=True), espacio)
    except calibracion.FALLAS_DEL_MODULO as exc:
        raise NoSirve("la regla no carga: %s: %s" % (type(exc).__name__, exc)) from None
    pisados = sorted(nombre for nombre, valor in antes.items() if espacio.get(nombre) is not valor)
    del_comando = [nombre for nombre in pisados if nombre in ("REGLAS", "verificar")]
    if del_comando:
        raise NoSirve("quita %s del archivo de la regla: va solo la clase, y el comando la suma a REGLAS" % " y ".join(del_comando))
    if pisados:
        raise NoSirve("la regla define %s, que ya está en %s: con el mismo nombre cambiaría lo que hacen las reglas de antes. Ponle otro"
                      % (", ".join(pisados), relativa))
    clase = next((nombre for nombre, valor in espacio.items() if isinstance(valor, type) and vars(valor).get("id") == id_), None)
    if clase is None:
        raise NoSirve(FORMA_DE_LA_REGLA)
    cada_una_con_su_funcion = all(callable(getattr(regla, "verificar", None)) for regla in antes.get("REGLAS", ()))
    nuevo = con_id.strip("\n") + "\n" + (SUMA if cada_una_con_su_funcion else SU_VERIFICAR + SUMA).replace("%s", clase)
    texto = _texto_de(copia, relativa)
    if " ".join(texto.split()) == VACIO_DE_ANTES:
        texto = MODULO_VACIO.read_text(encoding="utf-8")
    return _al_final(texto, nuevo, en_blanco=2), espacio[clase]


def _la_pasiva(copia, relativa, linea, id_, args):
    con_su_id, texto = RE_ID_DE_LA_PASIVA.match(linea), _texto_de(copia, relativa)
    if con_su_id is None:
        raise NoSirve("el texto de una pasiva empieza con `ID: `, donde el comando pone su id")
    linea = con_su_id.group(1) + id_ + linea[con_su_id.end():].rstrip()
    bloque = re.search(r"(?ms)^[ \t]*%s[ \t]*\r?\n(.*?)^[ \t]*%s" % (re.escape(convencion.MARCA_ABRE), re.escape(convencion.MARCA_CIERRA)), texto)
    if bloque is None:
        raise NoSirve("%s no tiene el bloque %s" % (relativa, convencion.MARCA_ABRE))
    vacio = convencion.sin_espacios(bloque.group(1)) == convencion.relleno_de_la_plantilla(args.capa)
    nuevo = _al_final(texto[:bloque.start(1) if vacio else bloque.end(1)], linea + "\n") + texto[bloque.end(1):]
    return Pieza(nuevo, ["  " + linea, "Se le recuerda al agente la primera vez que toca un archivo de la capa: no frena nada."])


def _guards(texto, motivo):
    try:
        return convencion.guards_de(json.loads(texto.lstrip("\ufeff")))
    except (ValueError, convencion.GuardsRotos) as exc:
        raise NoSirve("%s: %s" % (motivo, exc)) from None


def _el_guard(copia, relativa, crudo, id_, args):
    try:
        entrada = json.loads(crudo)
    except ValueError as exc:
        raise NoSirve("el guard no es JSON: %s" % exc) from None
    if not isinstance(entrada, dict) or "id" in entrada:
        raise NoSirve('un guard es un objeto JSON sin `id`, que lo pone el comando: {"nombre": …, "mensaje": …}')
    sembrado, entrada = entrada.pop("sembrado", None), {"id": id_, **entrada}
    texto = _texto_de(copia, relativa) or '{\n  "version": 1,\n  "guards": [\n  ]\n}\n'
    coma = "," if _guards(texto, "%s está roto" % relativa) else ""
    cierre = texto.rindex("]")
    nuevo = _al_final(texto[:cierre].rstrip() + coma, "    %s\n  " % json.dumps(entrada, ensure_ascii=False)) + texto[cierre:]
    guard, repos = _guards(nuevo, "el guard está mal")[-1], desviaciones.repos_de_la_config(copia)
    if not set(guard.repos or ()) <= repos:
        raise NoSirve("los repos de un guard son los de %s (%s); vino %s" % (config_loader.NOMBRE, ", ".join(sorted(repos)), ", ".join(guard.repos)))
    if sembrado is not None and not (isinstance(sembrado, dict) and set(sembrado) <= {"ruta", "texto"}
                                     and all(isinstance(valor, str) for valor in sembrado.values())):
        raise NoSirve('el `sembrado` de un guard es el archivo que no debía entrar, {"ruta": …}, con su "texto" si el guard mira el contenido')
    errores = [(sembrado.get("ruta", ""), sembrado.get("texto", ""))] if sembrado else []
    for ruta, contenido in errores:
        if (guard.nombre and not guard.nombre.search(ruta)) or (guard.contenido and not guard.contenido.search(contenido)):
            raise NoSirve("%s no atrapa el error: `nombre` se busca en la ruta (%s) y `contenido`, en su texto" % (id_, ruta))
    return Pieza(nuevo, ["  " + json.dumps(entrada, ensure_ascii=False), "Atrapa el error." if errores else
                         'No se probó contra el error: agrega "sembrado": {"ruta": "<el archivo que no debía entrar>"} y repite.',
                         "Antes de un `git add` o un `git commit` que lo meta en un repo de código, pregunta."], errores)


def _leer_incidente(copia, ubicacion):
    leido, motivo = reglas._incidente(copia, ubicacion, {})
    if motivo:
        raise NoSirve("no se pudo leer %s: %s" % (ubicacion, motivo))
    return leido


def _leer_sembrado(copia, capa, uno):
    if isinstance(uno, str):
        return None, uno
    leido, config = _leer_incidente(copia, uno["ubicacion"]) if "ubicacion" in uno else uno, config_loader.cargar(copia)
    carpetas = [copia, *(repo["path"] for repo in config["repos"].values())]
    if capa not in [(config_loader.clasificar(os.path.join(carpeta, leido["ruta"]), config) or (None,))[0] for carpeta in carpetas]:
        raise NoSirve("%s no es un archivo de la capa %s (%s), así que la regla no correría ahí: usa la --capa que lo cubre, o corrige la ruta"
                      % (leido["ruta"], capa, ", ".join(config["layers"][capa]["extensions"])))
    return uno.get("ubicacion", leido["ruta"]), leido["texto"]


def _el_chequeo(copia, relativa, fragmento, id_, args):
    nuevo, clase = _con_la_clase(copia, relativa, fragmento, id_)
    sembrados = calibracion.sembrados(types.SimpleNamespace(REGLAS=(clase,)))[id_]
    if sembrados is None:
        raise NoSirve(FORMA_DEL_SEMBRADO)
    sembrados = sembrados if isinstance(sembrados, list) else [sembrados]
    return Pieza(nuevo, (), [_leer_sembrado(copia, args.capa, uno) for uno in sembrados],
                 [uno["ubicacion"] for uno in sembrados if isinstance(uno, dict) and "ubicacion" in uno], getattr(clase, "severidad", None))


PIEZAS = {"chequeo": _el_chequeo, "pasiva": _la_pasiva, "guard": _el_guard}


def _a_la_vista(errores):
    dice = []
    for donde, texto in errores:
        dice += ["  " + donde] if donde else []
        dice += ["    " + linea.rstrip("\r") for linea in texto.rstrip("\n").split("\n")] if texto else []
    return dice


def _elegir_corpus(raiz, capa, pedido):
    config = config_loader.cargar(raiz)
    repos = config["repos"]
    if pedido is not None and pedido not in repos:
        raise reglas.ErrorEntorno("--repo es el nombre de un repo de %s (%s), no su ruta; vino %s" % (config_loader.NOMBRE, ", ".join(repos), pedido))
    previas = reglas._previas(raiz)
    calibradas = [regla for de_la_capa in (previas.capas.get(capa, {}), *previas.paquetes.get(capa, {}).values()) for regla in de_la_capa.values()]
    corpus = calibradas[0]["corpus"] if calibradas else None
    if corpus is not None and corpus["repo"] in repos:
        carpeta = os.path.normpath(os.path.join(repos[corpus["repo"]]["path"], *corpus["ruta"].split("/")))
        if os.path.isdir(carpeta):
            if pedido not in (None, corpus["repo"]):
                raise reglas.ErrorEntorno("la capa %s se calibró sobre «%s», y cambiarlo le cambiaría la medición a sus otras reglas: quita --repo"
                                          % (capa, corpus["repo"]))
            en = "" if corpus["ruta"] == "." else ", carpeta %s/" % corpus["ruta"]
            return carpeta, "«%s»%s, como en la última calibración de la capa" % (corpus["repo"], en)
    candidatos = [pedido] if pedido is not None else config["layers"][capa].get("repos") or []
    if len(candidatos) != 1:
        raise reglas.ErrorEntorno("di con --repo en qué repo se prueba la regla: la capa %s vale en %s" % (capa, ", ".join(candidatos) or "ninguno"))
    return repos[candidatos[0]]["path"], "«%s»" % candidatos[0]


def _bloquean(copia, capa):
    propio, actual = convencion.chequeo(capa), calibracion.registro(copia)
    fuentes = [calibracion.fuente_del_modulo(capa, _cargar(copia, propio), str(copia / propio))]
    fuentes += [calibracion.fuente_del_paquete(paquete, _cargar(copia, "%s/%s" % (paquetes.carpeta(paquete.nombre), paquetes.MODULO)))
                for paquete in reglas._activos(copia, capa)]
    return {id_ for fuente in fuentes for id_ in fuente.sembrados
            if calibracion.modo_efectivo({"id": id_, "modo": "bloqueo"}, fuente, actual, {})["modo"] == "bloqueo"}


def _pocas(lineas):
    sobran = len(lineas) - TOPE_DE_ERRORES
    return lineas[:TOPE_DE_ERRORES] + (["y %d más" % sobran] if sobran > 0 else [])


def _probar(copia, capa, id_, corpus, legado, bloqueaban):
    carpeta, donde = corpus
    salida, error = _correr(reglas.main, "--calibrar", capa, str(carpeta), "--guardar", "--raiz", str(copia),
                            *(("--legado", "%s=%s" % (id_, legado)) if legado else ()))
    lineas = {linea.partition(" ")[0]: n for n, linea in enumerate(salida)}
    guardada = calibracion.cargar(copia).capas.get(capa, {}).get(id_)
    if id_ not in lineas or guardada is None:
        raise NoSirve("%s no se pudo probar: %s" % (id_, "; ".join(_pocas(error))))
    veredicto, mirados = salida[lineas[id_]][len(id_) + 1:], salida[lineas[id_ + ":"]][len(id_) + 2:]
    if not guardada["atrapa_su_sembrado"]:
        raise NoSirve("%s %s: la regla no da ningún hallazgo sobre el error. Corrígela y repite" % (id_, veredicto.removeprefix("solo avisa: ")))
    dice = ["Atrapa el error. Se probó en %s: %s." % (donde, mirados)] + _lo_que_hace(veredicto, salida[lineas[id_] + 1:])
    ya_no_bloquean = [salida[lineas[otra]] for otra in sorted(bloqueaban - _bloquean(copia, capa))]
    ademas = [linea for linea in salida if linea.startswith("escapes de ")] + ya_no_bloquean + _pocas(error)
    return dice + (["Además, al recalibrar la capa:"] + ["  " + linea for linea in ademas] if ademas else [])


def _lo_que_hace(veredicto, debajo):
    if veredicto == "puede bloquear":
        return ["Con esto, bloquea ese error en lo que se escriba."]
    if veredicto.startswith("puede bloquear lo nuevo"):
        return ["Con esto, bloquea ese error en lo que se escriba; lo viejo que aceptaste no lo frena."]
    if veredicto == reglas.SI_UN_ACIERTO_PIDE:
        return ["Solo avisa, no bloquea: la regla pide `aviso`."]
    grupos = list(itertools.takewhile(lambda linea: linea.startswith("  "), debajo))
    ids = [linea.split()[1] for linea in grupos if linea.startswith("  grupo ")]
    aceptar = "; si es código viejo que no se va a tocar, acéptalo con --legado %s" % ",".join(ids) if ids else ""
    return ["Solo avisa, no bloquea, porque también salta en código que ya está:", *grupos,
            "Para que bloquee, corrige ese código o acota la regla, y repite el ensayo%s." % aceptar]


def _comprobar_la_matriz(copia, capa, id_, falta_su_texto):
    malas = []
    for eje in ("--destinos", "--severidad"):
        salida, error = _correr(matriz.main, eje, "--capa", capa, "--raiz", str(copia))
        malas += error + [linea for linea in salida if linea.startswith(("FALLA ", "ESQUEMA "))]
    malas = [linea for linea in dict.fromkeys(malas) if not (falta_su_texto and linea.startswith("FALLA %s:" % id_))]
    if malas:
        raise NoSirve("la matriz no cuadra: %s" % "; ".join(malas))


def _evidencia(args, incidentes):
    porque = matriz.RE_PORQUE.match(args.motivo)
    texto = _una_linea(args.evidencia or args.motivo[porque.end() if porque else 0:])
    texto += "" if texto[-1:] in ".!?" else "."
    return texto + (" Incidente: %s." % ", ".join("`%s`" % ubicacion for ubicacion in incidentes) if incidentes else "")


def ensayar(raiz, args, regla, base):
    prefijo = next(p for p, nombre in matriz._prefijos(raiz, args.capa).items() if nombre == args.capa)
    if args.destino not in SIN_PORQUE and matriz.porque_de(args.motivo) is None:
        raise NoSirve(LOS_PORQUES)
    copia = _copiar(raiz, base, args.capa)
    canon = matriz.archivos_destino(args.destino, args.capa, {})[1]
    rutas = [ruta for ruta in dict.fromkeys((canon, *POSIBLES)) if ruta is not None]
    antes = {ruta: reglas._como_esta(copia, ruta) for ruta in rutas}
    if args.destino in ("criterios", "reviewer-PR") and config_loader.es_controles(raiz):
        raise NoSirve("el perfil controles no tiene %s: usa --destino pasiva" % canon)
    for ruta in (convencion.MATRIZ, canon):
        if ruta not in (None, convencion.GUARDS, convencion.EVIDENCIA) and antes[ruta] is None:
            raise NoSirve("no existe %s: lo genera /odd-ws:bootstrap, sin pisar lo demás" % ruta)
    filas = _texto_de(copia, convencion.MATRIZ)
    id_ = _siguiente(prefijo, filas, _texto_de(copia, convencion.chequeo(args.capa)))
    if args.destino == "chequeo":
        corpus = _elegir_corpus(raiz, args.capa, args.repo)
        bloqueaban = _bloquean(copia, args.capa)
    if args.destino in PIEZAS:
        pieza = PIEZAS[args.destino](copia, canon, regla, id_, args)
    else:
        pieza = Pieza(None, ["Falta su texto: va en %s, con el id %s, y lo escribes tú después de aplicar; compruébalo con matriz.py --destinos y "
                             "--severidad." % (canon, id_)] if args.destino in SIN_SU_TEXTO else ())
    severidad, incidentes = args.severidad or pieza.severidad or "", pieza.incidentes or args.incidente
    if pieza.nuevo is not None:
        _poner(copia, canon, pieza.nuevo.encode("utf-8"))
    origen = args.origen or ";".join(ubicacion.partition(":")[2] for ubicacion in incidentes) or "sesion:%s" % datetime.date.today().isoformat()
    fila = io.StringIO()
    csv.writer(fila, lineterminator="\n").writerow([id_, origen, args.tipo, args.destino, severidad, args.numeros, _una_linea(args.resumen),
                                                    _una_linea(args.motivo)])
    agrega = {convencion.MATRIZ: fila.getvalue()}
    _poner(copia, convencion.MATRIZ, _al_final(filas, fila.getvalue()).encode("utf-8"))
    if args.destino != "descarte":
        agrega[convencion.EVIDENCIA] = "%s: %s\n" % (id_, _evidencia(args, incidentes))
        evidencia = _al_final(_texto_de(copia, convencion.EVIDENCIA) or "", agrega[convencion.EVIDENCIA], en_blanco=1)
        _poner(copia, convencion.EVIDENCIA, evidencia.encode("utf-8"))
    _comprobar_la_matriz(copia, args.capa, id_, args.destino in SIN_SU_TEXTO)
    dice = _probar(copia, args.capa, id_, corpus, args.legado, bloqueaban) if args.destino == "chequeo" else pieza.dice
    cambios = [Cambio(ruta, antes[ruta], reglas._como_esta(copia, ruta)) for ruta in rutas]
    cambios = [cambio for cambio in cambios if cambio.nuevo != cambio.antes]
    de_git = [(ubicacion, _leer_incidente(copia, ubicacion)["texto"]) for ubicacion in args.incidente if args.destino != "guard"]
    error = _a_la_vista([*pieza.errores, *de_git])
    return Ensayo(id_, cambios, ["El error, tal cual:", *error] if error else ["Por qué: " + _una_linea(args.motivo)],
                  ["La regla%s: %s" % (" (%s)" % severidad if severidad else "", _una_linea(args.resumen)), *dice],
                  ["  %s%s" % (ruta, ": " + agrega[ruta].rstrip("\n") if ruta in agrega else "") for ruta, _, _ in cambios])


def _git(raiz, *args):
    return subprocess.run(["git", *args], cwd=str(raiz), capture_output=True, stdin=subprocess.DEVNULL, env=entorno_git())


def _sin_commitear(raiz, rutas):
    r = _git(raiz, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--", *rutas)
    if r.returncode:
        raise reglas.ErrorEntorno("la instancia no se puede commitear (%s): si le falta su repo, créalo con git init y un primer commit"
                                  % reglas._error_de_git(r))
    return [linea[3:] for linea in r.stdout.decode("utf-8", "replace").split("\0") if linea]


def _hay_un_lock(raiz):
    ruta = _git(raiz, "rev-parse", "--git-path", "index.lock").stdout.decode("utf-8", "replace").strip()
    return bool(ruta) and (raiz / ruta).exists()


def _commitear(raiz, rutas, mensaje):
    for args in (("add", "--", *rutas), ("commit", "-q", "-m", mensaje, "--", *rutas)):
        r = _git(raiz, *args)
        if r.returncode:
            dijo = [linea for linea in (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace").splitlines() if linea.strip()]
            if any("index.lock" in linea for linea in dijo) and _hay_un_lock(raiz):
                raise NoSirve("otra sesión está usando git en la instancia (index.lock): espera a que termine, sin borrar el lock, y repite")
            raise NoSirve("git %s falló:\n  %s" % (args[0], "\n  ".join(linea for linea in dijo if not linea.startswith("ok "))))
    return _git(raiz, "rev-parse", "--short", "HEAD").stdout.decode("ascii", "replace").strip()


def _deshacer(raiz, puestos, stageadas):
    quedan = []
    for cambio in puestos:
        try:
            if cambio.antes is None:
                con_paciencia((raiz / cambio.ruta).unlink)
            else:
                _poner(raiz, cambio.ruta, cambio.antes)
        except OSError as exc:
            quedan.append("%s quedó cambiado (%s): devuélvelo a como estaba" % (cambio.ruta, exc))
    if stageadas:
        _git(raiz, "reset", "-q", "--", *stageadas)
        if _git(raiz, "diff", "--cached", "--quiet", "--", *stageadas).returncode:
            quedan.append("sus archivos siguen stageados: cuando git esté libre, corre git reset -q -- %s" % " ".join(stageadas))
    return quedan


def aplicar(raiz, cambios, mensaje=None):
    for cambio in cambios:
        if reglas._como_esta(raiz, cambio.ruta) != cambio.antes:
            raise NoSirve("otra sesión cambió %s mientras se probaba la regla: repite" % cambio.ruta)
    rutas, puestos = [cambio.ruta for cambio in cambios], []
    try:
        for cambio in cambios:
            _poner(raiz, cambio.ruta, cambio.nuevo)
            puestos.append(cambio)
        return _commitear(raiz, rutas, mensaje) if mensaje else None
    except BaseException as exc:
        raise NoSirve("no se pudo aplicar: %s" % (str(exc) or "se interrumpió"), "\n".join(_deshacer(raiz, puestos, rutas if mensaje else [])) or SE_DESHIZO) from None


def construir_parser():
    p = argparse.ArgumentParser(
        prog="graduar.py", allow_abbrev=False,
        description="Convierte una corrección en una regla de la capa: la fila de %s con el id siguiente, la regla en su destino, su "
        "evidencia y, si es un chequeo, su calibración. Sin --aplicar es un ensayo: lo arma en una carpeta temporal, prueba la regla "
        "contra su error y contra el código que ya está, y dice qué va a cambiar; no escribe nada en la instancia. Con --aplicar repite "
        "el ensayo, escribe y commitea solo esos archivos; si algo falla, el commit incluido, los devuelve a como estaban. Sale con 0 si "
        "la regla sirve, aunque solo avise (y lo dice), con 1 si no sirve o no se pudo aplicar, con el motivo, y con 2 por un error de uso "
        "o de entorno." % convencion.MATRIZ)
    p.add_argument("--capa", required=True, help="una capa de %s con rule_prefix" % config_loader.NOMBRE)
    p.add_argument("--destino", choices=matriz.DESTINOS, default="chequeo",
                   help="chequeo (por defecto), pasiva o guard, con su --regla; con skill, reviewer-PR o criterios, el texto lo escribes tú con el "
                   "id que da el comando; evidencia y descarte no llevan regla")
    p.add_argument("--regla", metavar="ARCHIVO",
                   help="el archivo con la regla, en UTF-8. chequeo: una clase con `id = ID`, `sembrado` y verificar(self, ctx), que va al final "
                   "del módulo de la capa. pasiva: una línea que empieza con `ID: `, que va al final de los no negociables. guard: un "
                   "objeto JSON sin id, que va al final de %s; con \"sembrado\": {\"ruta\": …, \"texto\": …}, que no se guarda, se prueba "
                   "contra ese archivo" % convencion.GUARDS)
    p.add_argument("--resumen", required=True, help="qué pide la regla, en una línea")
    p.add_argument("--motivo", required=True, help="qué pasó y qué se pidió. Si no es chequeo, guard ni descarte, empieza con (a) a (e)")
    p.add_argument("--severidad", choices=matriz.SEVERIDADES, help="por defecto, la que trae la clase del chequeo")
    p.add_argument("--tipo", choices=matriz.TIPOS, default="CE", help="por defecto, CE")
    p.add_argument("--numeros", default="", metavar="A;B", help="las cifras que la regla tiene que citar")
    origen = p.add_mutually_exclusive_group()
    origen.add_argument("--incidente", action="append", default=[], metavar="REPO:RUTA@HASH:INI-FIN",
                        help="el error en git, como lo da reglas.py --incidente; se repite. No va con un chequeo, que lo lleva en su sembrado")
    origen.add_argument("--origen", help="el origen de la fila; por defecto, el incidente o, sin él, sesion:<hoy>")
    p.add_argument("--evidencia", help="lo que se anota en %s; por defecto, el motivo" % convencion.EVIDENCIA)
    p.add_argument("--repo", help="en qué repo se prueba un chequeo, si la capa tiene varios y nunca se calibró; después se prueba siempre en "
                   "el de la última calibración")
    p.add_argument("--legado", metavar="GRUPO[,GRUPO...]", help="acepta como código viejo esos grupos, con el id que da el ensayo")
    p.add_argument("--aplicar", action="store_true", help="escribe y commitea, nunca con -A ni con push. Si uno de esos archivos ya tiene cambios "
                   "sin commitear, no empieza")
    p.add_argument("--sin-commit", action="store_true", help="con --aplicar: escribe y deja el commit a quien lo llama; no mira si los archivos ya "
                   "tenían cambios, porque el árbol es suyo")
    p.add_argument("--raiz", help="raíz de la instancia (por defecto, la de la sesión)")
    return p


def _validar(parser, args):
    def exigir(se_cumple, texto):
        if not se_cumple:
            parser.error(texto)

    exigir(bool(args.regla) == (args.destino in PIEZAS), "con --destino %s, --regla %s"
           % (args.destino, "es obligatoria" if args.destino in PIEZAS else "no va"))
    exigir(args.destino != "chequeo" or not args.incidente, 'con --destino chequeo no va --incidente: su ubicación es el `sembrado` de la regla, '
           '{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}')
    exigir(args.destino == "chequeo" or args.repo is None, "--repo solo va con --destino chequeo")
    exigir(args.destino == "chequeo" or args.legado is None, "--legado solo va con --destino chequeo")
    exigir(args.legado is None or all(linea_base.GRUPO_RE.fullmatch(grupo) for grupo in args.legado.split(",")),
           "--legado espera los ids de grupo que da el ensayo, separados por comas; vino %s" % args.legado)
    exigir(args.destino != "descarte" or args.evidencia is None, "un descarte no lleva --evidencia")
    exigir(args.aplicar or not args.sin_commit, "--sin-commit va con --aplicar")
    exigir(not args.aplicar or args.sin_commit or args.destino not in SIN_SU_TEXTO,
           "con --destino %s falta el texto que escribes tú: usa --aplicar --sin-commit y commitea después" % args.destino)


def _leer_regla(ruta):
    try:
        return None if ruta is None else Path(ruta).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise NoSirve("%s no está en UTF-8" % ruta) from None
    except OSError as exc:
        raise reglas.ErrorEntorno("no se puede leer --regla %s (%s)" % (ruta, exc.strerror or exc)) from None


def graduar(raiz, args):
    sucios = []
    if not args.sin_commit:
        canon = matriz.archivos_destino(args.destino, args.capa, {})[1]
        sucios = _sin_commitear(raiz, [ruta for ruta in (canon, *(POSIBLES if args.destino == "chequeo" else POSIBLES[:2])) if ruta])
        if args.aplicar and sucios:
            raise NoSirve("ya hay cambios sin commitear en %s: commitéalos o descártalos, y repite" % ", ".join(sucios))
    with tempfile.TemporaryDirectory(prefix="odd-ws-graduar-", ignore_cleanup_errors=True) as base, \
            contextlib.redirect_stdout(io.StringIO()):
        try:
            ensayo = ensayar(raiz, args, _leer_regla(args.regla), Path(base))
        except NoSirve as exc:
            raise NoSirve("%s. Mira antes lo que está sin commitear en %s: puede ser de una corrida que se cortó"
                          % (exc, ", ".join(sucios))) if sucios else exc
    if args.sin_commit:
        aplicar(raiz, ensayo.cambios)
        return ["%s quedó escrita, sin commitear:" % ensayo.id, *ensayo.lista, *ensayo.dice]
    mensaje = "chore(reglas): gradúa %s" % ensayo.id
    if args.aplicar:
        commit = aplicar(raiz, ensayo.cambios, mensaje)
        return ["%s quedó puesta, en el commit %s, «%s»:" % (ensayo.id, commit, mensaje), *ensayo.lista, *ensayo.dice]
    avisos = ["Aviso: antes hay que commitear o descartar lo que está sin commitear en %s." % ", ".join(sucios)] if sucios else []
    return ["Ensayo de %s: no se escribió nada." % ensayo.id, "", *ensayo.error, "", *ensayo.dice, "", "El commit, «%s»:" % mensaje, *ensayo.lista,
            *avisos, "Con el sí, el mismo comando con --aplicar%s." % (" --sin-commit" if args.destino in SIN_SU_TEXTO else "")]


def main(argv=None):
    parser = construir_parser()
    try:
        args = parser.parse_args(argv)
        _validar(parser, args)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        raiz = args.raiz or raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise reglas.ErrorEntorno("no hay %s en la carpeta de la sesión ni en sus padres (pasa --raiz)" % config_loader.NOMBRE)
        print("\n".join(graduar(Path(os.path.abspath(raiz)), args)))
    except (reglas.ErrorEntorno, matriz.ErrorEntorno, config_loader.ConfigRota, OSError) as exc:
        print("graduar: %s" % exc, file=sys.stderr)
        return 2
    except NoSirve as exc:
        print("graduar: %s\n%s" % (exc, exc.cola), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print("graduar: error interno (%s: %s)" % (type(exc).__name__, exc), file=sys.stderr)
        sys.exit(2)
