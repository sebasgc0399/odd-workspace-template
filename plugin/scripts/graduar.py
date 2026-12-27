import sys

sys.dont_write_bytecode = True

import argparse
import ast
import contextlib
import csv
import datetime
import functools
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import types
import warnings
from collections import namedtuple
from pathlib import Path

import config_loader
import matriz
import reglas
from odd_ws import calibracion, procesos
from odd_ws import capas as convencion
from odd_ws import desviaciones, escapes, fallas, linea_base, paquetes
from odd_ws.alcance import cae_en
from odd_ws.archivos import con_paciencia, reemplazar
from odd_ws.comun import cargar_por_ruta, entorno_git, motivo_sin_instancia, raiz_de_instancia, sin_lo_que_imprimen

SIN_SU_TEXTO = ("skill", "criterios")
DEL_REVISOR = "reviewer-PR"
SOLO_DEL_REVISOR = ("las reglas de %s solo las lee el revisor, y quien escribe las incumple sin saberlo: usa --destino skill, que la leen los dos" % DEL_REVISOR)
SIN_PORQUE = ("chequeo", "guard", "descarte")
POSIBLES = (convencion.MATRIZ, convencion.EVIDENCIA, linea_base.RUTA, calibracion.RUTA, escapes.RUTA)
TOPE_DE_ERRORES = 3
TOPE_DE_LUGARES = 5
LARGO_DE_LA_CLAVE = 6
RE_ID = re.compile(r"(?m)^([ \t]+id[ \t]*=[ \t]*)ID\b")
RE_ID_DE_LA_PASIVA = re.compile(r"\s*([-*+]?[ \t]*[*`]*)ID\b")
RE_EMPIEZA_CON_SU_ID = re.compile(r"[-*+]?[ \t]*[*`]*%s(?![0-9])" % matriz.RE_FORMA_ID.pattern)
OTRA_EVIDENCIA = re.compile(r"#|[A-Z][A-Z0-9]*-\d+:")
ESCAPADOS = re.compile(r"\\x(22|24|27)")
DE_TEXTO = ("--busca", "--mensaje", "--ruta", "--error", "--salvo", "--en", "--fuera-de", "--nombre", "--resumen", "--motivo")
DEL_DISCO = ("regla", "raiz", "ruta")
CLASE_SIMPLE = "Regla_ID"
DE_CUALQUIERA = ("x", "}", "1")
CAE_EN_UN_NOMBRE = r"""re.search("(^|/)%s(/|$)" % re.escape(parte).replace(r"\*", "[^/]*"), ctx["relativa"])"""
UN_NOMBRE = "un nombre con *, como *_test.go"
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

SIN_FRAGMENTO, POR_CORREGIR, SIN_PEDIR, ACEPTADO = "sin fragmento", "por corregir", "sin pedir", "aceptado"
POR_QUE_SOLO_AVISA = (
    (SIN_FRAGMENTO, "también salta en código que ya está, y solo se puede aceptar si la regla da el `fragmento` que encontró:",
     "Agrégaselo y repite el ensayo."),
    (POR_CORREGIR, "falta corregir el error aquí:", "Corrígelo y repite el ensayo."),
    (SIN_PEDIR, "también salta en código que ya está y que no aceptaste:", "Corrígelo, o quita --legado para aceptarlo, y repite el ensayo."),
)
EN_CLARO = ((re.compile(r"escapes de (\S+): (\d+) .*"), r"\1 salta en código que su última prueba no tenía (\2): es nuevo, o el de antes "
             "cambió de forma, como con un formateador"),
            (re.compile(r"(\d+) aciertos en bloqueo .*"), r"salta en código que ya está (\1)"))
YA_LO_ATRAPA = ("%s ya atrapa este error («%s»): con las dos, sale dos veces. Si la nueva la reemplaza, después de aplicar retira la vieja: --retira %s "
                "--motivo 'reemplazada por %s'.")
SALTA_CON_EL_MENSAJE = ("%s salta con lo que pide tu mensaje (dice «%s»). Si las dos se contradicen, el agente queda frenado haga lo que haga: después de "
                        "aplicar, retira la vieja con --retira %s --motivo 'reemplazada por %s'.")
RESUMEN_DE_ANTES = "En la matriz, su resumen sigue diciendo «%s», y es lo que el agente lee al empezar. Si ya no vale, cámbialo en su fila."
A_MANO = ("%s no se puede retirar con el comando: %s. A mano, en la instancia: quita su texto de %s y su línea de %s; en su fila, el destino pasa a "
          "`descarte` y el motivo, a `%s`. Compruébalo con matriz.py --destinos y commitea")
PARA_ACEPTARLO = ("Corrige ese código o, si puede quedar como está, acéptalo con esto después de aplicar, y commitea %s/:"
                  % convencion.REGISTRO)
SIN_LA_CLAVE = ("a --aplicar le falta la clave que da el ensayo: corre el mismo comando sin --aplicar, muéstraselo al usuario y, con su sí, usa el "
                "--aplicar que da")
OTRO_ENSAYO = ("la regla, o el código viejo que se aceptaría, no es lo que mostró un ensayo: corre el mismo comando sin --aplicar, muéstraselo "
               "al usuario y, con su sí, usa el --aplicar que da")
CUENTALO = ("Agente: esto todavía no lo vio nadie. Cuéntaselo, di si bloquea o solo avisa, junto con los otros ensayos si son varios, y termina el turno, aunque ya te haya dicho "
            "que sí a otro o que la corrijas. ")
POR_LA_ENTRADA = "-"
CANDADO = convencion.ESTADO + "/graduar.candado"
LOCK_VIVO = 600
LOCK_DE_OTRA = "otra sesión está usando git en la instancia (index.lock): espera a que termine, sin borrar el lock, y repite"
LOCK_VIEJO = ("git no deja commitear por el archivo %s, del %s: casi siempre queda de un commit que se cortó. Si nadie más está commiteando ahí, que el usuario "
              "lo borre, y repite")
OTRA_GUARDANDO = "otra sesión está guardando una regla en esta instancia, o no se puede escribir en .claude/estado: espera unos segundos y repite el mismo comando"
FORMATEADO = ("Un formateador de tus hooks cambió %s al commitear. Saca .claude/ de su configuración: con prettier, una línea `.claude/` en "
              ".prettierignore; con pre-commit, `exclude: ^\\.claude/`.")
YA_NO_ES_LA_PROBADA = ("Su código ya no es el que se probó: hasta probarlo otra vez, las reglas de «%s» solo avisan, no frenan. Con .claude/ "
                       "afuera del formateador, corre `%s` y commitea la instancia.")
SI_NO_SE_CORRIGE = ("Solo si el usuario no quiere corregirla ahora, crea `%s` con lo que frenó y por qué está bien: la apaga para todo el equipo, también para los "
                    "errores de verdad.")
SIN_CAPA = "ninguna capa cubre %s, así que ahí no corre ningún chequeo: "
CON_OTRA_RUTA = "corrige la ruta o, si es esa, el match o los repos de la capa de los %%s en %s" % config_loader.NOMBRE
CON_SU_CAPA = "dale una capa a los %%s en %s y vuelve a correr /odd-ws:bootstrap, o " % config_loader.NOMBRE
SIN_SU_EXTENSION = "no tiene extensión, y una capa va por extensiones; "
CON_UN_GUARD = "usa --destino guard con --nombre y --busca, que pregunta antes del commit"
CON_SU_ID = ", y --capa (%s), que le da su ID"
NO_ESCRIBIO = "No se escribió nada."
SE_DESHIZO = "Se deshizo todo: los archivos y el índice quedaron como estaban."

Cambio = namedtuple("Cambio", ("ruta", "antes", "nuevo"))
Simple = namedtuple("Simple", ("severidad", "sembrado", "mensaje", "busca", "salvo", "en", "fuera_de"))
Suya = namedtuple("Suya", ("ini", "fin", "nombre", "codigo"))
Pieza = namedtuple("Pieza", ("nuevo", "dice", "errores", "incidentes", "severidad", "regla"), defaults=((), (), (), None, ""))
Ensayo = namedtuple("Ensayo", ("id", "cambios", "error", "dice", "queda", "clave", "acepta"))


class NoSirve(Exception):
    def __init__(self, motivo, cola=NO_ESCRIBIO, por=()):
        super().__init__(motivo)
        self.cola, self.por = cola, por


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


def _lineas(texto):
    return io.StringIO(texto, newline="").readlines()


def _quitar(lineas, ini, fin):
    while ini and not lineas[ini - 1].strip():
        ini -= 1
    del lineas[ini:fin]


def _nombra(arbol, nombre):
    return sum(isinstance(nodo, ast.Name) and nodo.id == nombre for nodo in ast.walk(arbol))


def _una_linea(texto):
    return " ".join(texto.split())


def _copiar(raiz, copia, capa):
    de_las_reglas = [ruta.relative_to(raiz) for carpeta in (convencion.REGLAS, convencion.REGISTRO) for ruta in (raiz / carpeta).rglob("*")]
    for relativa in (config_loader.NOMBRE, config_loader.NOMBRE_LOCAL, *matriz.cargar_archivos(raiz, [capa]), *de_las_reglas):
        if (raiz / relativa).is_file():
            (copia / relativa).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(raiz / relativa, copia / relativa)
    return copia


def _correr(principal, *argv, **opciones):
    with tempfile.TemporaryDirectory(prefix="odd-ws-graduar-", ignore_cleanup_errors=True) as carpeta:
        rutas = [Path(carpeta) / nombre for nombre in ("salida", "error")]
        flujos = [open(ruta, "w", encoding="utf-8", errors="replace") for ruta in rutas]
        try:
            with contextlib.redirect_stdout(flujos[0]), contextlib.redirect_stderr(flujos[1]):
                principal(list(argv), **opciones)
        finally:
            for flujo in flujos:
                with contextlib.suppress(Exception):
                    flujo.close()
        salida, error = (ruta.read_text(encoding="utf-8", errors="replace").splitlines() for ruta in rutas)
    return salida, [linea.removeprefix("reglas: ") for linea in error]


def _siguiente(prefijo, texto_de_la_matriz, modulo):
    forma = re.escape(prefijo) + r"-([0-9]{2,})"
    ids = [fila[0] for fila in csv.reader(io.StringIO(texto_de_la_matriz, newline="")) if fila and re.fullmatch(forma, fila[0])]
    ids += [m.group(0) for m in re.finditer(r"\b%s\b" % forma, modulo or "")]
    return "%s-%02d" % (prefijo, max((int(id_.rpartition("-")[2]) for id_ in ids), default=0) + 1)


def _cargar(copia, relativa):
    try:
        return cargar_por_ruta(str(copia / relativa), "modulo_por_graduar")
    except calibracion.FALLAS_DEL_MODULO as exc:
        raise NoSirve("%s no carga: %s: %s" % (relativa, type(exc).__name__, exc), por=(relativa,)) from None


def _sin_escapes(texto):
    return texto and ESCAPADOS.sub(lambda m: chr(int(m.group(1), 16)), texto)


def _literal(valor):
    return json.dumps(valor, ensure_ascii=False)


def _crudo(patron):
    for comilla in "\"'":
        if comilla not in patron and "\n" not in patron and not patron.endswith("\\"):
            return "r%s%s%s" % (comilla, patron, comilla)
    return repr(patron)


def _tupla(valores):
    return "(%s)" % (valores[0] + "," if len(valores) == 1 else ", ".join(valores))


def _escribir(simple):
    lineas = ["class %s:" % CLASE_SIMPLE, "    id = ID", "    severidad = " + _literal(simple.severidad), "    sembrado = " + _literal(simple.sembrado),
              "    mensaje = " + _literal(simple.mensaje), "    busca = re.compile(%s)" % _crudo(simple.busca)]
    donde, y_no = [], ""
    if simple.salvo:
        lineas.append("    salvo = " + _tupla(["re.compile(%s)" % _crudo(patron) for patron in simple.salvo]))
        y_no = " and not any(patron.search(linea) for patron in self.salvo)"
    for nombre, partes, no in (("en", simple.en, "not "), ("fuera_de", simple.fuera_de, "")):
        if partes:
            lineas.append("    %s = %s" % (nombre, _tupla([_literal(parte) for parte in partes])))
            cae = CAE_EN_UN_NOMBRE if any("*" in parte for parte in partes) else '"/%s/" % parte in "/%s/" % ctx["relativa"]'
            donde.append("%sany(%s for parte in self.%s)" % (no, cae, nombre))
    lineas += ["", "    def verificar(self, ctx):"]
    lineas += [linea for condicion in donde for linea in ("        if %s:" % condicion, "            return []")]
    lineas += ['        return [{"id": self.id, "severidad": self.severidad, "modo": "%s", "linea": n, "fragmento": linea.strip(),'
               % ("aviso" if simple.severidad == "SUGGESTION" else "bloqueo"),
               '                 "mensaje": self.mensaje}',
               '                for n, linea in ctx["agregadas"] if self.busca.search(linea)%s]' % y_no, ""]
    return "import re\n\n\n" + "\n".join(lineas)


def _lista(partes, y="y"):
    return " ".join([", ".join(partes[:-1]), y, partes[-1]]) if len(partes) > 1 else partes[0]


def _en_palabras(simple):
    texto = "busca `%s` en cada línea nueva" % simple.busca
    texto += ", salvo si tiene %s" % _lista(["`%s`" % patron for patron in simple.salvo], "o") if simple.salvo else ""
    texto += ", solo en %s" % _lista(simple.en) if simple.en else ""
    return texto + (", menos en %s." % _lista(simple.fuera_de) if simple.fuera_de else ".")


def _patron(opcion, texto):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            warnings.simplefilter("error", DeprecationWarning)
            return re.compile(texto)
    except (re.error, DeprecationWarning, RecursionError, OverflowError) as exc:
        raise NoSirve("%s no es una expresión regular válida: `%s` (%s)" % (opcion, texto, exc)) from None


def _parte_de_la_ruta(opcion, texto):
    parte = re.sub(r"^(\./|(\*\*/)+)|/\*+$", "", texto.strip().replace("\\", "/")).strip("/")
    if "**" in parte or ":" in parte:
        raise NoSirve("%s es una carpeta o un archivo del repo, con su ruta relativa, o %s: vino %s" % (opcion, UN_NOMBRE, texto))
    return parte


def _comprobar_donde(raiz, args):
    if not args.en and not args.fuera_de:
        return
    capa, repos = reglas._capa(raiz, args.capa), config_loader.cargar(raiz)["repos"]
    extensiones = {extension.lower() for extension in capa["extensions"]}
    rutas = [_ruta_del_error(uno.get("ubicacion") or uno["ruta"]) for uno in _sembrados_de(args)]
    for carpeta in [repos[repo]["path"] for repo in capa.get("repos") or []]:
        rutas += [Path(ruta).relative_to(carpeta).as_posix() for ruta in reglas.archivos_de(carpeta, extensiones).archivos]
    for opcion, partes in (("--en", args.en), ("--fuera-de", args.fuera_de)):
        partes[:] = [_parte_de_la_ruta(opcion, parte) for parte in partes]
        for parte in partes:
            if parte and not any(cae_en(parte, ruta) for ruta in rutas):
                raise NoSirve("%s %s no coincide con ningún archivo de la capa %s: va una carpeta, un archivo o %s" % (opcion, parte, args.capa, UN_NOMBRE))


def _ruta_del_error(donde):
    partes, _ = desviaciones.ubicacion_en_un_repo(donde) if donde else (None, None)
    return partes["ruta"] if partes else donde


def _revisar(simple, errores):
    busca, salvo = _patron("--busca", simple.busca), [_patron("--salvo", patron) for patron in simple.salvo]
    if busca.search("") or all(busca.search(texto) for texto in DE_CUALQUIERA):
        raise NoSirve("--busca encuentra cualquier línea: `%s`. Que diga qué tiene la línea que está mal" % simple.busca)
    for donde, texto in errores:
        cita, encontradas = reglas._cita(_una_linea(texto)), [linea for linea in texto.splitlines() if busca.search(linea)]
        if not encontradas:
            raise NoSirve("lo que buscas no está en el error: `%s` no aparece en «%s»" % (simple.busca, cita))
        if all(any(patron.search(linea) for patron in salvo) for linea in encontradas):
            raise NoSirve("--salvo deja pasar el error: también está en «%s»" % cita)
        ruta = _ruta_del_error(donde) or ""
        for opcion, fuera in (("--en", simple.en and not any(cae_en(parte, ruta) for parte in simple.en)),
                              ("--fuera-de", any(cae_en(parte, ruta) for parte in simple.fuera_de))):
            if donde and fuera:
                raise NoSirve("%s deja fuera el error, que está en %s" % (opcion, ruta))


def _sumar(previas, nuevas):
    return tuple(dict.fromkeys([*(() if "" in nuevas else previas), *(nueva for nueva in nuevas if nueva)]))


def _sembrados_de(args):
    if args.incidente:
        return [{"ubicacion": ubicacion} for ubicacion in args.incidente]
    if args.error is None:
        return []
    ruta = args.ruta.replace("\\", "/")
    ruta = ruta[2:] if ruta.startswith("./") else ruta
    if not calibracion._ruta_del_sembrado(ruta):
        raise NoSirve("--ruta es el archivo del error, con su ruta relativa al repo: vino %s" % args.ruta)
    return [{"ruta": ruta, "texto": args.error}]


def _la_simple(args, vieja=Simple("CRITICAL", [], None, None, (), (), ())):
    sembrado = [*vieja.sembrado, *_sembrados_de(args)]
    return Simple(args.severidad or vieja.severidad, sembrado[0] if len(sembrado) == 1 else sembrado, _una_linea(args.mensaje or vieja.mensaje),
                  args.busca or vieja.busca, _sumar(vieja.salvo, args.salvo), _sumar(vieja.en, args.en), _sumar(vieja.fuera_de, args.fuera_de))


def _con_su_id(fragmento, id_):
    con_id, veces = RE_ID.subn(lambda m: '%s"%s"' % (m.group(1), id_), fragmento)
    if veces != 1:
        raise NoSirve(FORMA_DE_LA_REGLA)
    return re.sub(r"(?m)^class %s:" % CLASE_SIMPLE, "class Regla_%s:" % id_.replace("-", "_"), con_id, count=1)


def _cargar_la_clase(modulo, relativa, con_id, id_, suya=None):
    antes = {nombre: valor for nombre, valor in vars(modulo).items() if not nombre.startswith("__")}
    espacio = dict(vars(modulo))
    try:
        exec(compile(con_id, "la regla", "exec", dont_inherit=True), espacio)
    except calibracion.FALLAS_DEL_MODULO as exc:
        raise NoSirve("la regla no carga: %s: %s" % (type(exc).__name__, exc)) from None
    pisados = sorted(nombre for nombre, valor in antes.items() if espacio.get(nombre) is not valor and nombre != suya)
    del_comando = [nombre for nombre in pisados if nombre in ("REGLAS", "verificar")]
    if del_comando:
        raise NoSirve("quita %s del archivo de la regla: va solo la clase, y el comando la suma a REGLAS" % " y ".join(del_comando))
    if pisados:
        raise NoSirve("la regla define %s, que ya está en %s: con el mismo nombre cambiaría lo que hacen las reglas de antes. Ponle otro"
                      % (", ".join(pisados), relativa), por=(relativa,))
    clase = next((nombre for nombre, valor in espacio.items()
                  if isinstance(valor, type) and vars(valor).get("id") == id_ and antes.get(nombre) is not valor), None)
    if clase is None:
        raise NoSirve(FORMA_DE_LA_REGLA)
    return clase, espacio[clase], antes


def _con_la_clase(copia, relativa, fragmento, id_):
    con_id = _con_su_id(fragmento, id_)
    nombre, clase, antes = _cargar_la_clase(_cargar(copia, relativa), relativa, con_id, id_)
    cada_una_con_su_funcion = all(callable(getattr(regla, "verificar", None)) for regla in antes.get("REGLAS", ()))
    nuevo = con_id.strip("\n") + "\n" + (SUMA if cada_una_con_su_funcion else SU_VERIFICAR + SUMA).replace("%s", nombre)
    texto = _texto_de(copia, relativa)
    if " ".join(texto.split()) == VACIO_DE_ANTES:
        texto = MODULO_VACIO.read_text(encoding="utf-8")
    return _al_final(texto, nuevo, en_blanco=2), clase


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
    suyas = {(config_loader.clasificar(os.path.join(carpeta, leido["ruta"]), config) or (None,))[0] for carpeta in carpetas}
    if suyas == {None}:
        raise NoSirve(_sin_capa(leido["ruta"], config))
    if capa not in suyas:
        raise NoSirve("%s no es un archivo de la capa %s (%s), así que la regla no correría ahí: usa la --capa que lo cubre, o corrige la ruta"
                      % (leido["ruta"], capa, ", ".join(config["layers"][capa]["extensions"])))
    return uno.get("ubicacion", leido["ruta"]), leido["texto"]


def _sin_capa(ruta, config, sin_decirla=False):
    extension = os.path.splitext(ruta)[1].lower()
    if any(extension == suya.lower() for capa in config["layers"].values() for suya in capa["extensions"]):
        return SIN_CAPA % ruta + CON_OTRA_RUTA % extension
    su_id = CON_SU_ID % ", ".join(sorted(config["layers"])) if sin_decirla and len(config["layers"]) > 1 else ""
    return SIN_CAPA % ruta + (CON_SU_CAPA % extension if extension else SIN_SU_EXTENSION) + CON_UN_GUARD + su_id


def _sembrados_de_la_clase(clase, id_):
    sembrados = calibracion.sembrados(types.SimpleNamespace(REGLAS=(clase,)))[id_]
    if sembrados is None:
        raise NoSirve(FORMA_DEL_SEMBRADO)
    return sembrados if isinstance(sembrados, list) else [sembrados]


def _el_chequeo(copia, relativa, fragmento, id_, args):
    dice = ()
    if args.busca:
        simple = _la_simple(args)
        _revisar(simple, [_leer_sembrado(copia, args.capa, uno) for uno in _sembrados_de(args)])
        fragmento, dice = _escribir(simple), ["Busca" + _en_palabras(simple)[len("busca"):]]
    nuevo, clase = _con_la_clase(copia, relativa, fragmento, id_)
    sembrados = _sembrados_de_la_clase(clase, id_)
    return Pieza(nuevo, dice, [_leer_sembrado(copia, args.capa, uno) for uno in sembrados],
                 [uno["ubicacion"] for uno in sembrados if isinstance(uno, dict) and "ubicacion" in uno], getattr(clase, "severidad", None), fragmento)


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
            return carpeta, "«%s»%s, como en la última prueba de la capa" % (corpus["repo"], en)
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


def _corregidos(errores):
    return {(_ruta_del_error(donde), _una_linea(renglon)) for donde, texto in errores if donde for renglon in texto.splitlines() if renglon.strip()}


def _pocas(lineas):
    sobran = len(lineas) - TOPE_DE_ERRORES
    return lineas[:TOPE_DE_ERRORES] + (["y %d más" % sobran] if sobran > 0 else [])


def _separar(pedidos, corregidos, lugares, encontrados, conteo, commiteado):
    for lugar in encontrados:
        cita = "%s%s: %s" % (lugar.ruta, ":%d" % lugar.linea if isinstance(lugar.linea, int) else "", reglas._cita(lugar.texto))
        n, viejos = conteo[(lugar.ruta, lugar.texto)], commiteado[(lugar.ruta, lugar.texto)]
        clase = ACEPTADO if not pedidos or linea_base.grupo(lugar.texto) in pedidos else SIN_PEDIR
        if not n:
            clase = SIN_FRAGMENTO
        elif not pedidos and {(lugar.ruta, _una_linea(lugar.renglon)), (lugar.en_el_repo, _una_linea(lugar.renglon))} & corregidos:
            clase, cita = POR_CORREGIR, cita + " (es el error que corregiste)"
        elif viejos < n:
            clase, cita = POR_CORREGIR, cita + (" (sin commitear: %d de sus %d copias)" % (n - viejos, n) if viejos else " (sin commitear)")
        lugares.setdefault(clase, []).append(cita)
    return pedidos or (set() if set(lugares) - {ACEPTADO} else {linea_base.grupo(lugar.texto) for lugar in encontrados})


def _ya_estaba(raiz, args):
    if args.destino != "chequeo" or args.corrige or not args.error:
        return ""
    config, vista, ruta = config_loader.cargar(raiz), re.compile(args.busca), _sembrados_de(args)[0]["ruta"]
    linea = next(linea.strip() for linea in args.error.splitlines() if vista.search(linea))

    for repo in config["layers"][args.capa].get("repos") or []:
        def git(*orden, repo=config["repos"][repo]["path"]):
            return _git(repo, "--literal-pathspecs", *orden, "--", ruta).stdout.decode("utf-8", "replace")

        buscar = ("grep", "--no-color", "-h", "-n", "-I", "-F", "-e", linea)
        en_head = git(*buscar, "HEAD")
        if en_head and not git(*buscar):
            suma, resta = (*git("diff", "--no-ext-diff", "--numstat", "HEAD").split("\t"), "", "")[:2]
            return "%s:%s" % (ruta, en_head.partition(":")[0]) if suma.isdigit() and int(suma) > int(resta) else ""
    return ""


def _sin_aceptar(copia, capa, id_):
    confirmados = linea_base.confirmados_por_grupo(linea_base.cargar(copia).get(capa, {}).get(id_))
    return sorted({uno["grupo"] for vuelta in escapes.vueltas(escapes.leer(copia)).get((capa, id_), ()) for uno in vuelta["aciertos"]
                   if uno["conteo"] > confirmados.get((uno["ruta"], uno["grupo"]), 0)})


def _al_recalibrar(copia, capa, salida, error, bloqueaban, corpus):
    lineas, apagadas = {linea.partition(" ")[0]: linea for linea in salida}, sorted(bloqueaban - _bloquean(copia, capa))
    ademas = [linea for linea in salida if linea.startswith("escapes de ")] + [lineas[otra] for otra in apagadas]
    legado = ["--legado %s=%s" % (otra, ",".join(grupos)) for otra in apagadas for grupos in [_sin_aceptar(copia, capa, otra)] if grupos]
    ademas += [PARA_ACEPTARLO, "  `%s %s`" % (_para_calibrar(capa, corpus), " ".join(legado))] if legado else []
    ademas += _pocas(error)
    return ["Además, al probar otra vez la capa:", *("  " + _en_claro(linea) for linea in ademas)] if ademas else []


def _probar(copia, args, id_, corpus, errores, bloqueaban):
    capa, (carpeta, donde), lugares = args.capa, corpus, {}
    separar = functools.partial(_separar, set((args.legado or "").split(",")) - {""}, _corregidos(errores), lugares)
    salida, error = _correr(reglas.main, "--calibrar", capa, str(carpeta), "--guardar", "--raiz", str(copia),
                            *(("--legado", "%s=%s" % (id_, args.legado)) if args.legado else ()), elegir={id_: separar})
    lineas = {linea.partition(" ")[0]: n for n, linea in enumerate(salida)}
    guardada = calibracion.cargar(copia).capas.get(capa, {}).get(id_)
    if id_ not in lineas or guardada is None:
        raise NoSirve("%s no se pudo probar: %s" % (id_, "; ".join(_pocas(error))))
    veredicto = salida[lineas[id_]][len(id_) + 1:]
    if not guardada["atrapa_su_sembrado"]:
        raise NoSirve("%s %s: la regla no da ningún hallazgo sobre el error. Corrígela y repite" % (id_, veredicto.removeprefix("solo avisa: ")))
    veces = {0: "no salta", 1: "salta 1 vez"}.get(guardada["aciertos"], "salta %d veces" % guardada["aciertos"])
    suya = config_loader.cargar(copia)["layers"][capa]
    atrapa = "%s el error. Corre en los %s%s. Se probó en %s: en %s %s." % (
        "Sigue atrapando" if args.corrige else "Atrapa", _lista(suya["extensions"]), " de %s" % _lista(suya["match"]) if suya.get("match") else "", donde,
        reglas._cuantos(guardada["archivos_del_corpus"], "archivo"), veces)
    hace, ademas = _lo_que_hace(veredicto, lugares, args.aplicar is None and not args.legado), _al_recalibrar(copia, capa, salida, error, bloqueaban, corpus)
    queda = (hace if hace[0].startswith("Solo avisa") else [re.sub(":$", ".", hace[0])]) + ademas
    aceptadas = linea_base.cargar(copia).get(capa, {}).get(id_)
    return [atrapa, *hace, *ademas], queda, aceptadas["entradas"] if aceptadas else [], sorted(set(lugares) - {ACEPTADO})


def _en_claro(linea):
    for patron, forma in EN_CLARO:
        linea = patron.sub(forma, linea)
    return linea


def _lo_que_hace(veredicto, lugares, es_ensayo):
    if veredicto == reglas.SI_UN_ACIERTO_PIDE:
        return ["Solo avisa, no bloquea: la regla pide `aviso`."]
    if veredicto == "puede bloquear":
        return ["Desde ahora bloquea ese error en lo que se escriba."]
    if veredicto.startswith("puede bloquear"):
        n, vistos = len(lugares[ACEPTADO]), _mostrar(lugares[ACEPTADO])
        cuantos = "1 lugar" if n == 1 else "%d lugares" % n
        bloquea = "bloquea lo nuevo; lo que ya estaba (%s) no se frena:" % cuantos
        if es_ensayo and n >= linea_base.CONTEO_ALTO:
            return ["Salta en %s que ya estaban. Son muchos. Elige:" % cuantos,
                    "- Si marca código que está bien, la regla es demasiado amplia: se acota y se repite el ensayo.",
                    "- Si son errores viejos, se aceptan como están: desde ahora " + bloquea, *vistos]
        return ["Desde ahora " + bloquea, *vistos, *(["Si prefieres corregir lo que ya estaba, hazlo y repite el ensayo."] if es_ensayo else [])]
    for clase, porque, arreglo in POR_QUE_SOLO_AVISA:
        if clase in lugares:
            return ["Solo avisa, no bloquea: " + porque, *_mostrar(lugares[clase]), arreglo]
    return ["Solo avisa, no bloquea: %s." % _en_claro(veredicto.removeprefix("solo avisa: "))]


def _mostrar(lugares):
    sobran = len(lugares) - TOPE_DE_LUGARES
    if sobran > 0:
        lugares = [lugares[n * (len(lugares) - 1) // (TOPE_DE_LUGARES - 1)] for n in range(TOPE_DE_LUGARES)] + ["y %d más, repartidos entre estos" % sobran]
    return ["  " + lugar for lugar in lugares]


def _comprobar_la_matriz(copia, capa, id_, falta_su_texto):
    malas = []
    for eje in ("--destinos", "--severidad"):
        salida, error = _correr(matriz.main, eje, "--capa", capa, "--raiz", str(copia))
        malas += error + [linea for linea in salida if linea.startswith(("FALLA ", "ESQUEMA "))]
    malas = [linea for linea in dict.fromkeys(malas) if not (falta_su_texto and linea.startswith("FALLA %s:" % id_))]
    if malas:
        de_antes = any(not linea.startswith("FALLA %s:" % id_) for linea in malas)
        raise NoSirve("la matriz no cuadra: %s" % "; ".join(malas), por=(convencion.MATRIZ,) if de_antes else ())


def _evidencia(args, incidentes):
    porque = matriz.RE_PORQUE.match(args.motivo)
    texto = _una_linea(args.evidencia or args.motivo[porque.end() if porque else 0:])
    texto += "" if texto[-1:] in ".!?" else "."
    return texto + (" Incidente: %s." % ", ".join("`%s`" % ubicacion for ubicacion in incidentes) if incidentes else "")


def _las_que_ya_hablan_de_esto(modulo, capa, errores, mensaje, nueva):
    donde, texto = errores[0]
    ruta, dice = _ruta_del_error(donde) or "x", {}
    for lo_dicho, forma in ((texto, YA_LO_ATRAPA), (mensaje or "", SALTA_CON_EL_MENSAJE)):
        ctx = reglas._ctx(ruta, ruta, lo_dicho.encode("utf-8"), capa)
        for _, funcion in calibracion.funciones_por_regla(modulo) or [(None, getattr(modulo, "verificar", None))]:
            try:
                hallazgos = [h for h in calibracion.correr_regla(funcion, ctx) if reglas.es_hallazgo(h)]
            except calibracion.FALLAS_DEL_MODULO:
                continue
            for h in hallazgos:
                dice.setdefault(h["id"], forma % (h["id"], _una_linea(h["mensaje"]), h["id"], nueva))
    return list(dice.values())


def ensayar(raiz, args, regla, base):
    prefijo = next(p for p, nombre in matriz._prefijos(raiz, args.capa).items() if nombre == args.capa)
    if args.destino not in SIN_PORQUE and matriz.porque_de(args.motivo) is None:
        raise NoSirve(LOS_PORQUES)
    if args.destino == DEL_REVISOR:
        raise NoSirve(SOLO_DEL_REVISOR)
    copia = _copiar(raiz, base, args.capa)
    canon = matriz.archivos_destino(args.destino, args.capa, {})[1]
    rutas = [ruta for ruta in dict.fromkeys((canon, *POSIBLES)) if ruta is not None]
    antes = {ruta: reglas._como_esta(copia, ruta) for ruta in rutas}
    if args.destino == "criterios" and config_loader.es_controles(raiz):
        raise NoSirve("el perfil controles no tiene %s: usa --destino pasiva" % canon)
    for ruta in (convencion.MATRIZ, canon):
        if ruta not in (None, convencion.GUARDS, convencion.EVIDENCIA) and antes[ruta] is None:
            raise NoSirve("no existe %s: lo genera /odd-ws:bootstrap, sin pisar lo demás" % ruta)
    filas = _texto_de(copia, convencion.MATRIZ)
    id_ = _siguiente(prefijo, filas, _texto_de(copia, convencion.chequeo(args.capa)))
    if args.destino == "chequeo":
        corpus = _elegir_corpus(raiz, args.capa, args.repo)
        bloqueaban, las_de_antes = _bloquean(copia, args.capa), _cargar(copia, canon)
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
    _poner(copia, convencion.MATRIZ, _al_final(filas, fila.getvalue()).encode("utf-8"))
    if args.destino != "descarte":
        evidencia = _al_final(_texto_de(copia, convencion.EVIDENCIA) or "", "%s: %s\n" % (id_, _evidencia(args, incidentes)), en_blanco=1)
        _poner(copia, convencion.EVIDENCIA, evidencia.encode("utf-8"))
    _comprobar_la_matriz(copia, args.capa, id_, args.destino in SIN_SU_TEXTO)
    dice, queda, entradas, faltan = pieza.dice, pieza.dice[-1:], [], []
    if args.destino == "chequeo":
        probada, queda, entradas, faltan = _probar(copia, args, id_, corpus, pieza.errores, bloqueaban)
        dice = [*pieza.dice, *_las_que_ya_hablan_de_esto(las_de_antes, args.capa, pieza.errores, args.mensaje or args.resumen, id_), *probada]
    cambios = [Cambio(ruta, antes[ruta], reglas._como_esta(copia, ruta)) for ruta in rutas]
    cambios = [cambio for cambio in cambios if cambio.nuevo != cambio.antes]
    de_git = [(ubicacion, _leer_incidente(copia, ubicacion)["texto"]) for ubicacion in args.incidente if args.destino != "guard"]
    error = _a_la_vista([*pieza.errores, *de_git])
    return Ensayo(id_, cambios, ["El error, tal cual:", *error] if error else ["Por qué: " + _una_linea(args.motivo)],
                  ["La regla: " + _una_linea(args.resumen), *dice],
                  queda, _clave(pieza.regla or regla, entradas, faltan), 0 if args.legado else sum(entrada["conteo"] for entrada in entradas))


def _clave(regla, entradas, faltan):
    return regla and linea_base.grupo(json.dumps([regla, entradas, faltan]))[:LARGO_DE_LA_CLAVE]


def _su_clase(texto, id_):
    try:
        clases = [nodo for nodo in ast.parse(texto.lstrip("\ufeff")).body if isinstance(nodo, ast.ClassDef) and any(
            isinstance(linea, ast.Assign) and [getattr(blanco, "id", None) for blanco in linea.targets] == ["id"]
            and isinstance(linea.value, ast.Constant) and linea.value.value == id_ for linea in nodo.body)]
    except (SyntaxError, ValueError):
        return None
    if len(clases) != 1:
        return None
    nodo = clases[0]
    ini = min([nodo.lineno, *(decorador.lineno for decorador in nodo.decorator_list)]) - 1
    return Suya(ini, nodo.end_lineno, nodo.name, "".join(_lineas(texto)[ini:nodo.end_lineno]).replace("\r\n", "\n").rstrip("\n"))


def _como_simple(clase, suya, id_):
    try:
        sembrados = clase.sembrado if isinstance(clase.sembrado, list) else [clase.sembrado]
        simple = Simple(clase.severidad, clase.sembrado, clase.mensaje, clase.busca.pattern, tuple(patron.pattern for patron in getattr(clase, "salvo", ())),
                        getattr(clase, "en", ()), getattr(clase, "fuera_de", ()))
        igual = _con_su_id(_escribir(simple), id_).partition("\n\n\n")[2].rstrip("\n")
    except (AttributeError, TypeError, ValueError, NoSirve):
        return None
    igual = igual.replace("class Regla_%s:" % id_.replace("-", "_"), "class %s:" % suya.nombre, 1)
    return simple._replace(sembrado=sembrados) if igual == suya.codigo else None


def _para_calibrar(capa, corpus):
    return calibracion.comando(capa, os.path.normpath(str(corpus[0])))


def _destinos(copia):
    filas = [fila for fila in csv.reader(io.StringIO(_texto_de(copia, convencion.MATRIZ) or "", newline="")) if len(fila) > 3]
    return {fila[0]: fila[3] for fila in filas[1:]}


def _que_corrige(raiz, copia, args, corpus, id_, canon):
    paquete = next((paquete for paquete in paquetes.de_la_capa(reglas._lock(copia, config_loader.capas(copia)), args.capa)
                    if paquetes.id_del_paquete(paquete.prefijo, id_)), None)
    if paquete is not None:
        raise NoSirve("%s es del paquete %s: se corrige en su repo (%s), con una etiqueta nueva, y se trae con /odd-ws:paquetes. %s"
                      % (id_, paquete.nombre, paquete.fuente, SI_NO_SE_CORRIGE % calibracion.ruta_de_la_disputa(raiz, id_)))
    destinos = _destinos(copia)
    destino = destinos.get(id_)
    if destino is None:
        raise NoSirve("%s no está en %s: las reglas con código de la capa %s son %s"
                      % (id_, convencion.MATRIZ, args.capa, ", ".join(sorted(otra for otra, suyo in destinos.items() if suyo == "chequeo")) or "ninguna"))
    if destino == "descarte":
        raise NoSirve("%s está retirada: el motivo de su fila dice por cuál se reemplazó" % id_)
    if destino != "chequeo":
        raise NoSirve("%s es de destino %s y no tiene código: su texto se cambia a mano, en %s" % (id_, destino, matriz.archivos_destino(destino, args.capa, {})[1]))
    suya = _su_clase(_texto_de(copia, canon), id_)
    if suya is None:
        raise NoSirve('no se sabe con certeza qué código de %s es %s: hace falta una sola clase con `id = "%s"`. Corrígela a mano, y después '
                      "corre `%s` y commitea la instancia. %s"
                      % (canon, id_, id_, _para_calibrar(args.capa, corpus), SI_NO_SE_CORRIGE % calibracion.ruta_de_la_disputa(raiz, id_)))
    return suya


def _la_corregida(raiz, copia, args, regla, id_, suya, clase):
    if regla:
        return regla, None, []
    vieja, apagarla = _como_simple(clase, suya, id_), SI_NO_SE_CORRIGE % calibracion.ruta_de_la_disputa(raiz, id_)
    piezas = (args.busca, args.mensaje, args.severidad, args.error, args.salvo, args.en, args.fuera_de, args.incidente)
    if vieja is None and not (args.busca and args.mensaje):
        raise NoSirve("%s está escrita a mano: pásala entera, con --busca y --mensaje o con --regla, y --motivo '<qué pasó>'. %s\nHoy es:\n%s"
                      % (id_, apagarla, re.sub(r"(?m)^([ \t]+id[ \t]*=[ \t]*)([\"'])%s\2" % id_, r"\1ID", suya.codigo, count=1)))
    if not any(piezas):
        raise NoSirve("di qué cambia en %s. Hoy %s Y dice «%s». --salvo '<lo que está bien>' o --fuera-de <carpeta o archivo> la acotan; --busca y "
                      "--mensaje la cambian; y siempre va --motivo '<qué pasó>'. Lo que se repite se suma, y con '' se borra lo de antes. %s"
                      % (id_, _en_palabras(vieja), vieja.mensaje, apagarla))
    antes = vieja or Simple(getattr(clase, "severidad", None) or "CRITICAL", _sembrados_de_la_clase(clase, id_), None, None, (), (), ())
    simple = _la_simple(args, antes)
    sembrados = simple.sembrado if isinstance(simple.sembrado, list) else [simple.sembrado]
    _revisar(simple, [_leer_sembrado(copia, args.capa, uno) for uno in sembrados])
    return _escribir(simple), vieja, ["Ahora: " + _en_palabras(simple)]


def _reemplazar(texto, suya, clase, codigo):
    if clase != suya.nombre:
        arbol, del_codigo = ast.parse(codigo), _lineas(codigo)
        n = next((nodo.lineno - 1 for nodo in arbol.body if isinstance(nodo, ast.ClassDef) and nodo.name == clase), None)
        if n is None or _nombra(arbol, clase):
            raise NoSirve("la regla usa su propio nombre, %s, dentro del código: usa `self` ahí, o ponle a la clase el que ya tiene, %s" % (clase, suya.nombre))
        del_codigo[n] = re.sub(r"(class\s+)" + clase, lambda m: m.group(1) + suya.nombre, del_codigo[n], count=1)
        codigo = "".join(del_codigo)
    codigo, lineas = codigo.strip("\n") + "\n", _lineas(texto)
    return "".join([*lineas[:suya.ini], codigo.replace("\n", "\r\n" if "\r\n" in texto else "\n"), *lineas[suya.fin:]])


def _con_la_fila(filas, id_, cambiar):
    lineas, ini, partes = _lineas(filas), 0, []
    lector = csv.reader(lineas)
    for fila in lector:
        parte, ini = "".join(lineas[ini:lector.line_num]), lector.line_num
        if len(fila) > 7 and fila[0] == id_ and cambiar(fila) != fila:
            nueva = io.StringIO()
            csv.writer(nueva, lineterminator=parte[len(parte.rstrip("\r\n")):]).writerow(cambiar(fila))
            parte = nueva.getvalue()
        partes.append(parte)
    return "".join(partes)


def _su_disputa(raiz, id_):
    carpeta = Path(raiz) / calibracion.DISPUTAS
    return ["%s/%s" % (calibracion.DISPUTAS, ruta.name) for ruta in (carpeta.iterdir() if carpeta.is_dir() else ())
            if ruta.suffix.lower() == ".md" and ruta.stem.upper() == id_.upper()]


def _corregir(raiz, copia, args, regla, id_, suya, corpus, bloqueaban):
    canon = convencion.chequeo(args.capa)
    modulo, texto = _cargar(copia, canon), _texto_de(copia, canon)
    regla, vieja, dice = _la_corregida(raiz, copia, args, regla, id_, suya, getattr(modulo, suya.nombre))
    con_id = _con_su_id(regla, id_)
    if isinstance(getattr(modulo, "re", None), types.ModuleType):
        con_id = re.sub(r"\A\s*import re\n+", "", con_id)
    nombre, clase, _ = _cargar_la_clase(modulo, canon, con_id, id_, suya.nombre)
    _poner(copia, canon, _reemplazar(texto, suya, nombre, con_id).encode("utf-8"))
    severidad = getattr(clase, "severidad", "")
    antes, ahora = (_una_linea(str(getattr(una, "mensaje", ""))) for una in (getattr(modulo, suya.nombre), clase))
    resumen = next(fila[6] for fila in csv.reader(io.StringIO(_texto_de(copia, convencion.MATRIZ), newline="")) if len(fila) > 7 and fila[0] == id_)
    nuevo = ahora if ahora and _una_linea(resumen) == antes else resumen
    filas = _con_la_fila(_texto_de(copia, convencion.MATRIZ), id_, lambda fila: [*fila[:4], fila[4] and severidad, fila[5], nuevo, *fila[7:]])
    _poner(copia, convencion.MATRIZ, filas.encode("utf-8"))
    dice += [RESUMEN_DE_ANTES % resumen] if ahora not in (antes, _una_linea(nuevo)) else []
    errores = [_leer_sembrado(copia, args.capa, uno) for uno in _sembrados_de_la_clase(clase, id_)]
    probada, queda, entradas, faltan = _probar(copia, args, id_, corpus, errores, bloqueaban)
    return (["El error que tiene que seguir atrapando:", *_a_la_vista(errores)], [*(["Antes: " + _en_palabras(vieja)] if vieja else []), *dice, *probada],
            queda, regla, entradas, faltan)


def _sin_su_evidencia(texto, id_):
    lineas = _lineas(texto)
    ini = next((n for n, linea in enumerate(lineas) if linea.startswith(id_ + ":")), None)
    if ini is not None:
        fin = next((n for n in range(ini + 1, len(lineas)) if OTRA_EVIDENCIA.match(lineas[n]) or not lineas[n].strip()
                    and not re.match(r"[ \t]+\S", "".join(lineas[n + 1:n + 2]))), len(lineas))
        _quitar(lineas, ini, fin)
    return "".join(lineas)


def _motivo_del_retiro(raiz, copia, args, id_):
    filas = _texto_de(copia, convencion.MATRIZ)
    viva = _git(raiz, "rev-parse", "--short", "HEAD").stdout.decode("ascii", "replace").strip()
    motivo = _una_linea(args.motivo).rstrip(".") + (", viva en " + viva if viva else "")
    apunta = next((fila[0] for fila in csv.reader(io.StringIO(filas, newline="")) if len(fila) > 7 and matriz.reemplazo_de(fila[7]) == id_), None)
    if apunta and matriz.reemplazo_de(motivo) is None:
        raise NoSirve("la fila de %s dice «reemplazada por %s», y no puede apuntar a una regla retirada sin reemplazo. Si otra ocupa su lugar, gradúala y "
                      "repite con --motivo 'reemplazada por <ID>'. Si no hace falta ninguna, cambia antes en %s ese comienzo del motivo de %s (por "
                      "ejemplo, a «retirada: …») y commitéalo" % (apunta, id_, convencion.MATRIZ, apunta))
    return motivo


def _retirar_su_fila(copia, id_, motivo):
    _poner(copia, convencion.EVIDENCIA, _sin_su_evidencia(_texto_de(copia, convencion.EVIDENCIA) or "", id_).encode("utf-8"))
    filas = _con_la_fila(_texto_de(copia, convencion.MATRIZ), id_, lambda fila: [*fila[:3], "descarte", *fila[4:7], motivo, *fila[8:]])
    _poner(copia, convencion.MATRIZ, filas.encode("utf-8"))


def _su_linea(raiz, copia, args, id_, canon):
    lineas = _lineas(_texto_de(copia, canon) or "")
    suyas = [n for n, linea in enumerate(lineas) if matriz.contar_id(id_, linea)]
    porque = "aparece %d veces" % len(suyas)
    if len(suyas) == 1:
        despues = next((linea for linea in lineas[suyas[0] + 1:] if linea.strip()), "")
        sola = RE_EMPIEZA_CON_SU_ID.match(lineas[suyas[0]]) and (RE_EMPIEZA_CON_SU_ID.match(despues) or despues.strip() == convencion.MARCA_CIERRA)
        porque = None if sola else "no ocupa una línea sola que empiece con su ID"
    if porque:
        raise NoSirve(A_MANO % (id_, porque, canon, convencion.EVIDENCIA, _motivo_del_retiro(raiz, copia, args, id_)))
    return Suya(suyas[0], suyas[0] + 1, None, lineas[suyas[0]].strip())


def _retirar_la_pasiva(raiz, copia, args, _, id_, suya, *__):
    canon, motivo = convencion.skill(args.capa), _motivo_del_retiro(raiz, copia, args, id_)
    lineas = _lineas(_texto_de(copia, canon))
    del lineas[suya.ini:suya.fin]
    _poner(copia, canon, "".join(lineas).encode("utf-8"))
    _retirar_su_fila(copia, id_, motivo)
    dice = ["Ya no se le recuerda al agente. Su fila queda, como retirada."]
    return ["Por qué: " + _una_linea(args.motivo)], dice, dice, suya.codigo + motivo, [], []


def _retirar(raiz, copia, args, _, id_, suya, corpus, bloqueaban):
    canon, motivo = convencion.chequeo(args.capa), _motivo_del_retiro(raiz, copia, args, id_)
    texto = _texto_de(copia, canon)
    arbol, lineas = ast.parse(texto.lstrip("\ufeff")), _lineas(texto)
    sumas = [nodo for nodo in arbol.body if isinstance(nodo, ast.AugAssign) and ast.unparse(nodo) == SUMA.strip() % suya.nombre]
    if len(sumas) != 1 or _nombra(arbol, suya.nombre) != 1:
        raise NoSirve("%s está escrita a mano: quita de %s su clase, %s, y su lugar en REGLAS, y su línea de %s; en su fila, el destino pasa a "
                      "`descarte` y el motivo, a `%s`. Después corre `%s` y commitea la instancia"
                      % (id_, canon, suya.nombre, convencion.EVIDENCIA, motivo, _para_calibrar(args.capa, corpus)))
    for ini, fin in sorted([(suya.ini, suya.fin), (sumas[0].lineno - 1, sumas[0].end_lineno)], reverse=True):
        _quitar(lineas, ini, fin)
    _poner(copia, canon, "".join(lineas).encode("utf-8"))
    _retirar_su_fila(copia, id_, motivo)
    salida, error = _correr(reglas.main, "--calibrar", args.capa, str(corpus[0]), "--guardar", "--raiz", str(copia))
    dice = ["Deja de vigilar: lo que frenaba pasa desde ahora. Su fila queda, como retirada.",
            *_al_recalibrar(copia, args.capa, salida, error, bloqueaban, corpus)]
    return ["Por qué: " + _una_linea(args.motivo)], dice, dice, suya.codigo + motivo, [], []


def ensayar_el_cambio(raiz, args, regla, base):
    id_, copia = args.corrige or args.retira, _copiar(raiz, base, args.capa)
    pasiva = args.retira and _destinos(copia).get(id_) == "pasiva"
    canon = (convencion.skill if pasiva else convencion.chequeo)(args.capa)
    corpus = None if pasiva else _elegir_corpus(raiz, args.capa, args.repo)
    suya = _su_linea(raiz, copia, args, id_, canon) if pasiva else _que_corrige(raiz, copia, args, corpus, id_, canon)
    disputa = _su_disputa(raiz, id_)
    rutas = [canon, *POSIBLES, *disputa]
    antes = {ruta: reglas._como_esta(copia, ruta) for ruta in rutas}
    bloqueaban = _bloquean(copia, args.capa) - {id_}
    for ruta in disputa:
        (copia / ruta).unlink()
    guardadas = calibracion.cargar(copia)
    if guardadas.capas.get(args.capa, {}).pop(id_, None):
        calibracion.escribir(copia, guardadas.capas, guardadas.paquetes)
    cambiar = _retirar_la_pasiva if pasiva else _retirar if args.retira else _corregir
    error, dice, queda, regla, entradas, faltan = cambiar(raiz, copia, args, regla, id_, suya, corpus, bloqueaban)
    _comprobar_la_matriz(copia, args.capa, id_, False)
    cambios = [Cambio(ruta, antes[ruta], reglas._como_esta(copia, ruta)) for ruta in rutas]
    if all(cambio.nuevo == cambio.antes for cambio in cambios):
        raise NoSirve("%s ya es así: no hay nada que cambiar" % id_)
    fila = next(fila for fila in csv.reader(io.StringIO(_texto_de(copia, convencion.MATRIZ), newline="")) if fila and fila[0] == id_)
    return Ensayo(id_, [cambio for cambio in cambios if cambio.nuevo != cambio.antes], error,
                  ["La regla: " + fila[6], *dice,
                   *("Borra la nota que dice que se equivoca (%s)." % ruta for ruta in disputa)],
                  queda, _clave(regla, entradas, faltan), 0 if args.legado else sum(entrada["conteo"] for entrada in entradas))


def _git(raiz, *args):
    return subprocess.run(["git", *args], cwd=str(raiz), capture_output=True, stdin=subprocess.DEVNULL, env=entorno_git())


def _sin_commitear(raiz, rutas):
    r = _git(raiz, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--", *rutas)
    if r.returncode:
        raise reglas.ErrorEntorno("la instancia no se puede commitear (%s): si le falta su repo, créalo con git init y un primer commit"
                                  % reglas._error_de_git(r))
    return [linea[3:] for linea in r.stdout.decode("utf-8", "replace").split("\0") if linea]


def _por_el_lock(raiz):
    lock = raiz / (_git(raiz, "rev-parse", "--git-path", "index.lock").stdout.decode("utf-8", "replace").strip() or "index.lock")
    try:
        cuando = lock.stat().st_mtime
    except OSError:
        return None
    if time.time() - cuando < LOCK_VIVO:
        return LOCK_DE_OTRA
    return LOCK_VIEJO % (lock, time.strftime("%Y-%m-%d a las %H:%M", time.localtime(cuando)))


def _commitear(raiz, rutas, mensaje):
    for args in (("add", "--", *rutas), ("commit", "-q", *(x for parte in mensaje for x in ("-m", parte)), "--", *rutas)):
        r = _git(raiz, *args)
        if r.returncode:
            dijo = [linea for linea in (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace").splitlines() if linea.strip()]
            por_el_lock = _por_el_lock(raiz) if any("index.lock" in linea for linea in dijo) else None
            raise NoSirve(por_el_lock or "git %s falló:\n  %s" % (args[0], "\n  ".join(linea for linea in dijo if not linea.startswith("ok "))))
    return _git(raiz, "rev-parse", "--short", "HEAD").stdout.decode("ascii", "replace").strip()


def _formateados(raiz, cambios, exacto=False):
    distintos, igualar = [], (lambda crudo: crudo) if exacto else lambda crudo: crudo.replace(b"\r\n", b"\n")
    for cambio in cambios:
        try:
            quedo = reglas._como_esta(raiz, cambio.ruta)
        except OSError:
            continue
        if None not in (quedo, cambio.nuevo) and igualar(quedo) != igualar(cambio.nuevo):
            distintos.append(cambio.ruta)
    return distintos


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
    candado = raiz / CANDADO
    candado.parent.mkdir(parents=True, exist_ok=True)
    with fallas.candado(candado) as tomado:
        if not tomado:
            raise NoSirve(OTRA_GUARDANDO)
        return _aplicar(raiz, cambios, mensaje)


def _aplicar(raiz, cambios, mensaje):
    for cambio in cambios:
        if reglas._como_esta(raiz, cambio.ruta) != cambio.antes:
            raise NoSirve("otra sesión cambió %s mientras se probaba la regla: repite" % cambio.ruta)
    rutas = [ruta for ruta, _, nuevo in cambios if nuevo is not None or _git(raiz, "ls-files", "--", ruta).stdout]
    puestos = []
    try:
        for cambio in cambios:
            if cambio.nuevo is None:
                con_paciencia((raiz / cambio.ruta).unlink)
            else:
                _poner(raiz, cambio.ruta, cambio.nuevo)
            puestos.append(cambio)
        return _commitear(raiz, rutas, mensaje) if mensaje else None
    except BaseException as exc:
        formateados = _formateados(raiz, puestos, exacto=True)
        por_el_formateador = "\n%s Después repite el mismo comando." % (FORMATEADO % ", ".join(formateados)) if formateados else ""
        raise NoSirve("no se pudo aplicar: %s%s" % (str(exc) or "se interrumpió", por_el_formateador), "\n".join(_deshacer(raiz, puestos, rutas if mensaje else [])) or SE_DESHIZO) from None


def construir_parser():
    p = argparse.ArgumentParser(
        prog="graduar.py", allow_abbrev=False,
        description="Convierte una corrección en una regla de la capa: la fila de %s con el id siguiente, la regla en su destino, su "
        "evidencia y, si es un chequeo, su calibración. Sin --aplicar es un ensayo: lo arma en una carpeta temporal, prueba la regla "
        "contra su error y contra el código que ya está, y dice qué va a cambiar; no escribe nada en la instancia. Con --aplicar repite "
        "el ensayo, escribe y commitea solo esos archivos; si algo falla, el commit incluido, los devuelve a como estaban. Sale con 0 si "
        "la regla sirve, aunque solo avise (y lo dice), con 1 si no sirve o no se pudo aplicar, con el motivo, y con 2 por un error de uso "
        "o de entorno." % convencion.MATRIZ)
    p.add_argument("--corrige", metavar="ID", help="en vez de una regla nueva, corrige esa: cambia su código por el de --regla o por lo que digan --busca, "
                   "--salvo y las demás (en una hecha así, solo lo que cambia: lo que se repite se suma, y con '' se borra lo de antes). Su id, su fila y su "
                   "evidencia quedan; recalibra la capa, cierra su disputa y commitea. Sin decir qué cambia, muestra cómo es hoy")
    p.add_argument("--retira", metavar="ID", help="en vez de una regla nueva, retira esa, con --motivo: su código y su evidencia salen, su fila queda "
                   "como `descarte` con el motivo, recalibra la capa, cierra su disputa y commitea. Si otra la reemplaza, gradúa esa antes y empieza el "
                   "motivo con `reemplazada por <ID>`")
    p.add_argument("--busca", metavar="REGEX", help="la regla sin escribir código: lo que tiene la línea que está mal, como expresión regular de Python "
                   "que se busca en cada línea nueva. Entre comillas simples, escribe ' como \\x27, \" como \\x22 y $${ como \\x24${, también en los demás "
                   "textos: así el comando es igual en Bash y en PowerShell, y no pide permiso. Con --destino guard, se busca en el texto del archivo")
    p.add_argument("--mensaje", help="con --busca: cómo se corrige")
    p.add_argument("--ruta", help="con --busca: el archivo del error, relativo al repo")
    p.add_argument("--error", metavar="TEXTO", help="con --busca: la línea que estaba mal, tal cual. Si llegó a un commit, en vez de --ruta y --error va "
                   "--incidente")
    p.add_argument("--salvo", action="append", default=[], metavar="REGEX", help="con --busca: no salta en una línea que también tenga esto; se repite")
    p.add_argument("--en", action="append", default=[], metavar="RUTA", help="con --busca: solo en esa carpeta, ese archivo o %s, también dentro de otra; "
                   "se repite" % UN_NOMBRE)
    p.add_argument("--fuera-de", action="append", default=[], metavar="RUTA", help="con --busca: nunca en esa carpeta, ese archivo o %s; se repite" % UN_NOMBRE)
    p.add_argument("--nombre", metavar="REGEX", help="con --destino guard: lo que tiene la ruta del archivo que no debe entrar")
    p.add_argument("--capa", help="una capa de %s con rule_prefix; por defecto, la que cubre el archivo del error o la de --corrige" % config_loader.NOMBRE)
    p.add_argument("--destino", choices=matriz.DESTINOS, default="chequeo",
                   help="chequeo (por defecto), pasiva o guard, con su regla; con skill o criterios, el texto lo escribes tú con el "
                   "id que da el comando; evidencia y descarte no llevan regla")
    p.add_argument("--regla", metavar="ARCHIVO",
                   help="para lo que --busca no alcanza: el archivo con la regla, en UTF-8, o - para leerla de la entrada, como un heredoc. chequeo: una "
                   "clase con `id = ID`, `sembrado` y verificar(self, ctx), que va al final del módulo de la capa. pasiva: una línea que empieza con "
                   "`ID: `, que va al final de los no negociables (sin --regla, es el --resumen). guard: un objeto JSON sin id, que va al final de %s; con "
                   "\"sembrado\": {\"ruta\": …, \"texto\": …}, que no se guarda, se prueba contra ese archivo" % convencion.GUARDS)
    p.add_argument("--resumen", help="qué pide la regla, en una línea; por defecto, el --mensaje")
    p.add_argument("--motivo", help="qué pasó y qué se pidió. Si no es chequeo, guard ni descarte, empieza con (a) a (e)")
    p.add_argument("--severidad", choices=matriz.SEVERIDADES, help="por defecto, la de la clase, o CRITICAL con --busca. Con --busca, SUGGESTION solo "
                   "avisa y las demás bloquean")
    p.add_argument("--tipo", choices=matriz.TIPOS, default="CE", help="por defecto, CE")
    p.add_argument("--numeros", default="", metavar="A;B", help="las cifras que la regla tiene que citar")
    p.add_argument("--incidente", action="append", default=[], metavar="REPO:RUTA@HASH:INI-FIN",
                   help="el error en git, como lo da reglas.py --incidente; se repite. Con un chequeo, va con --busca: una clase lo lleva en su "
                   "sembrado")
    p.add_argument("--origen", help="el origen de la fila; por defecto, el incidente o, sin él, sesion:<hoy>")
    p.add_argument("--evidencia", help="lo que se anota en %s; por defecto, el motivo" % convencion.EVIDENCIA)
    p.add_argument("--repo", help="en qué repo se prueba un chequeo, si la capa tiene varios y nunca se calibró; después se prueba siempre en "
                   "el de la última calibración")
    p.add_argument("--legado", metavar="GRUPO[,GRUPO...]", help="acepta como código viejo solo esos grupos, con el id que da "
                   "reglas.py --calibrar --guardar. Sin ella, el ensayo propone aceptar todo lo que ya está commiteado")
    p.add_argument("--aplicar", nargs="?", const="", metavar="CLAVE", help="escribe y commitea, nunca con -A ni con push. Va con la clave de la "
                   "última línea del ensayo: si la regla o el código viejo que se acepta cambiaron desde entonces, no escribe nada. La clave solo se "
                   "puede omitir con la regla en un archivo y sin código viejo que aceptar. Si uno de los archivos ya tiene cambios sin "
                   "commitear, no empieza")
    p.add_argument("--sin-commit", action="store_true", help="con --aplicar: escribe y deja el commit a quien lo llama; no mira si los archivos ya "
                   "tenían cambios, porque el árbol es suyo")
    p.add_argument("--raiz", help="raíz de la instancia (por defecto, la de la sesión)")
    return p


def _validar(parser, args):
    def exigir(se_cumple, texto):
        if not se_cumple:
            parser.error(texto)

    simple = [opcion for opcion, valor in (("--busca", args.busca), ("--mensaje", args.mensaje), ("--ruta", args.ruta), ("--error", args.error),
                                           ("--salvo", args.salvo), ("--en", args.en), ("--fuera-de", args.fuera_de), ("--nombre", args.nombre)) if valor]
    con_codigo = args.destino == "chequeo"
    exigir(not args.regla or not simple, "--regla trae la regla entera: no va con %s" % ", ".join(simple))
    exigir(not simple or args.destino in ("chequeo", "guard"), "%s no va con --destino %s" % (", ".join(simple), args.destino))
    exigir(not args.nombre or args.destino == "guard", "--nombre solo va con --destino guard")
    exigir(con_codigo or not (args.salvo or args.en or args.fuera_de), "--salvo, --en y --fuera-de solo van con --destino chequeo")
    exigir(not args.retira or con_codigo and not (simple or args.regla or args.corrige or args.severidad or args.incidente or args.resumen or args.numeros
                                                  or args.evidencia or args.origen or args.legado or args.repo), "--retira va solo con --motivo")
    if args.corrige:
        exigir(con_codigo and not (args.resumen or args.evidencia or args.origen or args.numeros), "una corrección no cambia lo que la regla pide, y su "
               "fila y su evidencia quedan: si cambió la convención, gradúa otra regla y retira esta")
    elif con_codigo and not args.retira:
        exigir(args.regla or args.busca, "con --destino chequeo va --busca, con --mensaje y su error, o --regla con la clase")
        exigir(args.regla or args.mensaje, "--busca va con --mensaje: cómo se corrige")
        exigir(args.regla or args.incidente or (args.ruta and args.error), "--busca va con el error: --ruta y --error o, si llegó a un commit, --incidente")
    elif args.destino in PIEZAS:
        exigir(args.regla or args.resumen or args.destino != "pasiva", "con --destino pasiva va --resumen, que es su texto, o --regla")
        exigir(args.regla or args.mensaje and (args.nombre or args.busca) or args.destino != "guard",
               "con --destino guard van --nombre, --busca o los dos, y --mensaje, o --regla")
    exigir(bool(args.ruta) == bool(args.error) or args.destino == "guard", "--ruta y --error van juntas: el archivo del error y su línea")
    exigir(not (args.incidente and args.error), "el error va con --incidente o con --ruta y --error, no con los dos")
    exigir(not args.regla or args.destino in PIEZAS, "con --destino %s, --regla no va" % args.destino)
    exigir(args.motivo or args.corrige and not (simple or args.regla or args.severidad or args.incidente), "falta --motivo: qué pasó y qué se pidió")
    exigir(args.corrige or args.retira or args.resumen or args.mensaje, "falta --resumen: qué pide la regla, en una línea")
    exigir(not (con_codigo and args.regla and args.incidente), 'con --regla no va --incidente: su ubicación es el `sembrado` de la clase, '
           '{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}')
    exigir(args.destino == "chequeo" or args.repo is None, "--repo solo va con --destino chequeo")
    exigir(args.destino == "chequeo" or args.legado is None, "--legado solo va con --destino chequeo")
    exigir(args.legado is None or all(linea_base.GRUPO_RE.fullmatch(grupo) for grupo in args.legado.split(",")),
           "--legado espera los ids de grupo que da reglas.py --calibrar --guardar, separados por comas; vino %s" % args.legado)
    exigir(args.destino != "descarte" or args.evidencia is None, "un descarte no lleva --evidencia")
    exigir(args.aplicar is not None or not args.sin_commit, "--sin-commit va con --aplicar")
    exigir(args.aplicar is None or args.sin_commit or args.destino not in SIN_SU_TEXTO,
           "con --destino %s falta el texto que escribes tú: usa --aplicar --sin-commit y commitea después" % args.destino)


def _capa(raiz, args, regla):
    if args.capa:
        return args.capa
    config, cual = config_loader.cargar(raiz), args.corrige or args.retira
    if cual:
        prefijo, lock = cual.rpartition("-")[0], reglas._lock(raiz, config_loader.capas(raiz))
        capas = {nombre for nombre, capa in config["layers"].items() if capa.get("rule_prefix") == prefijo}
        capas |= {paquete.capa for paquete in lock.values() if paquete.prefijo == prefijo}
        que = "%s no es de ninguna regla: su prefijo no es el de una capa" % cual
    else:
        con_clase = args.regla and args.destino == "chequeo"
        rutas = [_ruta_del_error(uno.get("ubicacion") or uno["ruta"]) for uno in _sembrados_de(args)] or ([args.ruta] if args.ruta else [])
        rutas = rutas or [_ruta_del_error(ruta) for ruta in _rutas_del_sembrado(regla) if con_clase]
        capas = {suya[0] for ruta in rutas for repo in config["repos"].values() for suya in [config_loader.clasificar(os.path.join(repo["path"], ruta), config)]
                 if suya} or (set() if args.destino == "chequeo" else set(config["layers"]))
        if rutas and not capas:
            raise reglas.ErrorEntorno(_sin_capa(rutas[0], config, sin_decirla=True))
        que = "di con --capa de qué capa es la regla"
    if len(capas) != 1:
        raise reglas.ErrorEntorno("%s (%s)" % (que, ", ".join(sorted(capas or config["layers"]))))
    return capas.pop()


def _rutas_del_sembrado(regla):
    try:
        dicts = [nodo for nodo in ast.walk(ast.parse(regla)) if isinstance(nodo, ast.Dict)]
    except (SyntaxError, ValueError):
        return []
    return [valor.value for nodo in dicts for clave, valor in zip(nodo.keys, nodo.values)
            if isinstance(clave, ast.Constant) and clave.value in ("ruta", "ubicacion")
            and isinstance(getattr(valor, "value", None), str)]


def _la_regla(args):
    if args.regla is not None:
        return _leer_regla(args.regla)
    if args.destino == "pasiva":
        return "ID: " + _una_linea(args.resumen)
    if args.destino == "guard":
        sembrado = {clave: valor for clave, valor in (("ruta", args.ruta), ("texto", args.error)) if valor}
        entrada = {"nombre": args.nombre, "contenido": args.busca, "mensaje": args.mensaje, "sembrado": sembrado}
        return json.dumps({clave: valor for clave, valor in entrada.items() if valor}, ensure_ascii=False)
    return ""


def _leer_regla(ruta):
    por_la_entrada = ruta == POR_LA_ENTRADA
    try:
        crudo = sys.stdin.buffer.read() if por_la_entrada else Path(ruta).read_bytes()
        texto = io.StringIO(crudo.decode("utf-8-sig"), newline=None).read()
    except UnicodeDecodeError:
        raise NoSirve("%s no está en UTF-8" % ("la regla" if por_la_entrada else ruta)) from None
    except OSError as exc:
        raise reglas.ErrorEntorno("no se puede leer --regla %s (%s)" % (ruta, exc.strerror or exc)) from None
    if por_la_entrada and not texto.strip():
        raise NoSirve("por la entrada no llegó ninguna regla: va en el mismo comando, con un heredoc")
    return texto


def graduar(raiz, args, regla):
    sucios = []
    if not args.sin_commit:
        canon = matriz.archivos_destino(args.destino, args.capa, {})[1]
        sucios = _sin_commitear(raiz, [ruta for ruta in (canon, *(POSIBLES if args.destino == "chequeo" else POSIBLES[:2])) if ruta])
        if args.aplicar is not None and sucios:
            raise NoSirve(_por_el_lock(raiz) or "ya hay cambios sin commitear en %s: commitéalos o descártalos, y repite" % ", ".join(sucios))
    with tempfile.TemporaryDirectory(prefix="odd-ws-graduar-", ignore_cleanup_errors=True) as base, sin_lo_que_imprimen():
        try:
            ensayo = (ensayar_el_cambio if args.corrige or args.retira else ensayar)(raiz, args, regla, Path(base))
        except NoSirve as exc:
            por = [ruta for ruta in sucios if ruta in exc.por]
            raise NoSirve("%s. Mira antes lo que está sin commitear en %s: puede ser de una corrida que se cortó"
                          % (exc, ", ".join(por))) if por else exc
    if args.aplicar is not None and args.aplicar != ensayo.clave and (args.aplicar or ensayo.acepta or args.regla in (None, POR_LA_ENTRADA)):
        raise NoSirve(OTRO_ENSAYO if args.aplicar else SIN_LA_CLAVE)
    de_quien, quedo, mensaje = "Ensayo de %s", "guardada", ["chore(reglas): gradúa %s" % ensayo.id]
    if args.corrige:
        de_quien, quedo, mensaje = "Ensayo de la corrección de %s", "corregida", ["fix(reglas): corrige %s" % ensayo.id, _una_linea(args.motivo)]
    if args.retira:
        de_quien, quedo, mensaje = "Ensayo del retiro de %s", "retirada", ["chore(reglas): retira %s" % ensayo.id, _una_linea(args.motivo)]
    if args.sin_commit:
        aplicar(raiz, ensayo.cambios)
        return ["%s quedó escrita. Falta commitear:" % ensayo.id, *("  " + cambio.ruta for cambio in ensayo.cambios), *ensayo.queda]
    if args.aplicar is not None:
        commit = aplicar(raiz, ensayo.cambios, mensaje)
        formateados, queda = _formateados(raiz, ensayo.cambios), ensayo.queda
        if convencion.chequeo(args.capa) in formateados:
            queda = [YA_NO_ES_LA_PROBADA % (args.capa, _para_calibrar(args.capa, _elegir_corpus(raiz, args.capa, args.repo)))]
        return ["%s quedó %s, en el commit %s." % (ensayo.id, quedo, commit), *([FORMATEADO % ", ".join(formateados)] if formateados else []), *queda]
    avisos = ["Aviso: antes hay que commitear o descartar lo que está sin commitear en %s." % ", ".join(sucios)] if sucios else []
    con_el_si, vieja = "Si elige aceptarlos" if ensayo.acepta >= linea_base.CONTEO_ALTO else "Con su sí a este ensayo", _ya_estaba(raiz, args)
    ya_estaba = ["Esa línea ya estaba en el último commit, en %s." % vieja] if vieja else []
    if vieja:
        con_el_si = "Falta la línea nueva que se corrigió: repite el ensayo con ella en --error. Solo si es esta misma, " + con_el_si.lower()
    else:
        con_el_si = CUENTALO + con_el_si
    config = config_loader.estado(raiz).config
    donde = "en la rama actual de tu repo" if config is not None and config_loader.repo_de(raiz, config) is not None else "de tu carpeta de reglas"
    return ["%s: no se escribió nada." % (de_quien % ensayo.id), "", *ensayo.error, *ya_estaba, "", *ensayo.dice, "",
            "Con tu sí, queda en un commit %s, «%s»: tu código no cambia." % (donde, mensaje[0]), *avisos, "%s, el mismo comando con --aplicar%s%s."
            % (con_el_si, ensayo.clave and " " + ensayo.clave, " --sin-commit" if args.destino in SIN_SU_TEXTO else "")]


def _comprobar_git_bash(args):
    carpeta = procesos.carpeta_de_filtros()
    if carpeta is None or os.environ.get("MSYS_NO_PATHCONV"):
        return
    textos = [("--" + nombre.replace("_", "-"), texto.replace("\\", "/")) for nombre, valor in vars(args).items() if nombre not in DEL_DISCO
              for texto in (valor if isinstance(valor, list) else [valor]) if isinstance(texto, str)]
    for raiz in (Path(carpeta).parents[1].as_posix(), Path(tempfile.gettempdir()).as_posix()):
        for opcion, texto in textos:
            if raiz[1:2] == ":" and re.match(r"\S*?%s(?!\w)" % re.escape(raiz), texto, re.I):
                raise NoSirve("Git Bash cambió una ruta de %s antes de que llegara: ahora dice %s/. Repite el mismo comando con MSYS_NO_PATHCONV=1 "
                              "delante" % (opcion, raiz))


def _con_su_valor(argv):
    partes, pegadas = iter(argv), []
    for parte in partes:
        valor = next(partes, None) if parte in DE_TEXTO else None
        pegadas.append(parte if valor is None else "%s=%s" % (parte, valor))
    return pegadas


def main(argv=None):
    parser = construir_parser()
    try:
        args = parser.parse_args(_con_su_valor(sys.argv[1:] if argv is None else argv))
        args.error, args.mensaje, args.resumen, args.motivo = map(_sin_escapes, (args.error, args.mensaje, args.resumen, args.motivo))
        _validar(parser, args)
        args.resumen = args.resumen or args.mensaje
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        _comprobar_git_bash(args)
        raiz = args.raiz or raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise reglas.ErrorEntorno(motivo_sin_instancia(os.environ, os.getcwd(),
                                                           "no hay %s en la carpeta de la sesión ni en sus padres (pasa --raiz)" % config_loader.NOMBRE))
        raiz = Path(os.path.abspath(raiz))
        regla = _la_regla(args)
        args.capa = _capa(raiz, args, regla)
        _comprobar_donde(raiz, args)
        print("\n".join(graduar(raiz, args, regla)))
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
