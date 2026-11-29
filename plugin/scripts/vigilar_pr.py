import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from collections import namedtuple
from urllib.parse import urlsplit

from odd_ws import auditoria_de_ramas, porque
from odd_ws.comun import decodificar, entorno_git

DESCRIPCION = ("Lee una vez, a pedido y de solo lectura, el PR de la rama actual de un repo en GitHub, con gh: su estado, si tiene "
               "conflictos, los checks que pasaron, los pendientes y los que fallaron, la decisión de la revisión y cuántos hilos de "
               "revisión quedan sin resolver, con su archivo y su línea. Nunca muestra el texto de un comentario ni escribe en GitHub, "
               "y no vigila por su cuenta. Solo GitHub en esta versión.")
CODIGOS = ("Sale con 0 si no hay nada que atender, aunque haya checks pendientes; con 1 si algo pide atención (un check que falló o se "
           "canceló, conflictos, cambios pedidos o hilos sin resolver); con 2 por un error de uso o de entorno: sin gh, sin sesión, sin "
           "PR, un remoto que no es de GitHub o un plazo vencido.")

GH = "gh"
PLAZO = 60
SIN_SESION = 4
CHECKS_PENDIENTES = 8
CODIGOS_DE_CHECKS = (0, 1, CHECKS_PENDIENTES)
CAMPOS_DEL_PR = "state,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup,url,number"
CAMPOS_DE_LOS_CHECKS = "name,bucket"
HILOS_POR_PAGINA = 100
CONSULTA = ("query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) { pullRequest(number: "
            "$number) { reviewThreads(first: %d) { totalCount pageInfo { hasNextPage } nodes { isResolved path line } } } } }"
            % HILOS_POR_PAGINA)
SIN_PROMPTS_DE_GH = {"GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "GH_NO_EXTENSION_UPDATE_NOTIFIER": "1",
                     "GH_SPINNER_DISABLED": "1", "NO_COLOR": "1", "CLICOLOR": "0"}
FUERA_DEL_ENTORNO = ("GH_FORCE_TTY", "CLICOLOR_FORCE", "GH_DEBUG", "DEBUG")
DOMINIO_DE_GITHUB = "github.com"
SUFIJOS_DE_GITHUB = (".github.com", ".ghe.com")
TOPE_DE_NOMBRES = 10
SECUENCIA = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|\x1b[@-_]|\x9b[0-?]*[ -/]*[@-~]")
INVISIBLES = frozenset(("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"))
ESPACIOS = frozenset("\t\n\r")
NUMERO = re.compile(r"[0-9]+")
DOMINIO = re.compile(r"[a-z0-9.-]+")
CAMINO_DEL_PR = re.compile(r"/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/([0-9]+)/?")
SCP = re.compile(r"(?:[^@/:]+@)?([^@/:]+):")

PASO, PENDIENTE, FALLO, CANCELADO, SALTADO = "pass", "pending", "fail", "cancel", "skipping"
POR_ESTADO = {"SUCCESS": PASO, "SKIPPED": SALTADO, "NEUTRAL": SALTADO, "CANCELLED": CANCELADO, "FAILURE": FALLO, "ERROR": FALLO,
              "TIMED_OUT": FALLO, "ACTION_REQUIRED": FALLO, "STARTUP_FAILURE": FALLO}
GRUPOS = ((PASO, "pasó", "pasaron", False), (PENDIENTE, "pendiente", "pendientes", True), (FALLO, "falló", "fallaron", True),
          (CANCELADO, "cancelado", "cancelados", True), (SALTADO, "saltado", "saltados", False))
ESTADOS = {"OPEN": "abierto", "MERGED": "mergeado", "CLOSED": "cerrado sin mergear"}
REVISIONES = {"APPROVED": "aprobada", "CHANGES_REQUESTED": "piden cambios", "REVIEW_REQUIRED": "falta una aprobación"}

SIN_GH = ("no encontré gh%s: vigilar el PR necesita el CLI de GitHub, y solo GitHub en esta versión. Instálalo, o pasa su ruta con "
          "--gh.")
NO_ES_REPO = "%s no es un repo git"
SIN_REMOTOS = "el repo no tiene remotos: solo GitHub en esta versión, así que no hay PR que leer."
FUERA_DE_GITHUB = ("ninguno de los remotos del repo es de GitHub (%s): solo GitHub en esta versión, así que no hay PR que leer. Si es un "
                   "GitHub Enterprise con otro dominio, pon ese dominio en GH_HOST.")
RUTA_LOCAL = "ruta local"
TEXTO_SIN_SESION = "gh no tiene una sesión iniciada en GitHub: corre `gh auth login` y vuelve a intentarlo."
SALIO_CON = "%s salió con %d"
NO_ARRANCO = "%s no arrancó (%s)"
NO_TERMINO = "%s " + auditoria_de_ramas.NO_TERMINO + ": vuelve a intentarlo, o sube el plazo con --plazo (por defecto, %d s)."
ILEGIBLE = "%s devolvió algo que no se pudo leer"
URL_ILEGIBLE = "gh pr view devolvió una URL del PR que no se pudo leer"
SIN_NOMBRE = "(sin nombre)"
SIN_ARCHIVO = "(sin archivo)"
LINEA_DEL_PR = "PR #%d: %s, %s."
LINEA_DE_CONFLICTOS = "Conflictos: %s; estado de merge: %s."
LINEA_DE_CHECKS = "Checks: %s."
LINEA_DE_REVISION = "Revisión: %s."
LINEA_DE_HILOS = "Hilos sin resolver: %s."
HILOS_EN = "%d, en %s (su texto no se muestra: léelos en el PR)"
HILOS_SIN_CONTAR = "; cuenta solo los primeros %d de %d hilos"
CERRADO = "Resumen: el PR ya no está abierto, así que no hay nada que vigilar."
ATENDER = "Resumen: necesita atención: %s."
POR_AHORA = "Resumen: nada que atender por ahora: %s."
NADA = "Resumen: nada que atender."

Pr = namedtuple("Pr", "numero url dominio dueno nombre estado mergeable fusion revision rollup")
Hilos = namedtuple("Hilos", "lugares total completo")


class NoSePudo(Exception):
    pass


def limpio(valor):
    texto = SECUENCIA.sub("", valor if isinstance(valor, str) else str(valor))
    texto = "".join(" " if c in ESPACIOS else c for c in texto if c in ESPACIOS or unicodedata.category(c) not in INVISIBLES)
    return " ".join(texto.split())[:auditoria_de_ramas.TOPE_DEL_MOTIVO]


def _cuantos(cuantos, uno, varios):
    return uno if cuantos == 1 else varios % cuantos


def _lista(elementos):
    vistos = elementos[:TOPE_DE_NOMBRES]
    if len(elementos) > len(vistos):
        return "%s y %d más" % (", ".join(vistos), len(elementos) - len(vistos))
    return auditoria_de_ramas._y(vistos)


def programa_de(ruta):
    encontrado = shutil.which(ruta or GH)
    if encontrado is None:
        raise NoSePudo(SIN_GH % ("" if ruta is None else " en %s" % ruta))
    return encontrado


def _git(arbol, limite, *args):
    try:
        return auditoria_de_ramas._git(arbol, limite, *args)
    except subprocess.TimeoutExpired:
        raise NoSePudo(NO_TERMINO % ("git " + args[0], PLAZO))
    except OSError as error:
        raise NoSePudo(NO_ARRANCO % ("git", limpio(error)))


def raiz_de(ruta, limite):
    r = _git(ruta, limite, "rev-parse", "--show-toplevel")
    raiz = decodificar(r.stdout).strip()
    if r.returncode != 0 or not raiz:
        raise NoSePudo(NO_ES_REPO % ruta)
    return raiz


def dominio_de(url):
    if "://" in url:
        try:
            return (urlsplit(url).hostname or "").lower() or None
        except ValueError:
            return None
    hallado = SCP.match(url)
    return hallado.group(1).lower() if hallado and len(hallado.group(1)) > 1 else None


def es_de_github(dominio, entorno):
    propio = (entorno.get("GH_HOST") or "").strip().lower()
    return bool(dominio) and (dominio == DOMINIO_DE_GITHUB or dominio.endswith(SUFIJOS_DE_GITHUB) or dominio == propio)


def solo_github(raiz, limite):
    r = _git(raiz, limite, "remote")
    nombres = [nombre.strip() for nombre in decodificar(r.stdout).splitlines() if nombre.strip()] if r.returncode == 0 else []
    dominios = []
    for nombre in nombres:
        url = _git(raiz, limite, "remote", "get-url", nombre)
        if url.returncode == 0:
            dominios.append(dominio_de(decodificar(url.stdout).strip()))
    if not dominios:
        raise NoSePudo(SIN_REMOTOS)
    if not any(es_de_github(dominio, os.environ) for dominio in dominios):
        raise NoSePudo(FUERA_DE_GITHUB % auditoria_de_ramas._y(sorted({limpio(dominio) if dominio else RUTA_LOCAL for dominio in dominios})))


def _entorno_de_gh():
    entorno = entorno_git()
    for clave in FUERA_DEL_ENTORNO:
        entorno.pop(clave, None)
    entorno.update(auditoria_de_ramas.SIN_PROMPTS)
    entorno.update(SIN_PROMPTS_DE_GH)
    return entorno


def _gh(programa, raiz, limite, *args, entrada=None):
    comando = " ".join((GH,) + args[:2])
    restante = limite - time.monotonic()
    if restante <= 0:
        raise NoSePudo(NO_TERMINO % (comando, PLAZO))
    with tempfile.TemporaryFile() as datos, tempfile.TemporaryFile() as salida, tempfile.TemporaryFile() as errores:
        datos.write(entrada or b"")
        datos.seek(0)
        try:
            r = subprocess.run([programa, *args], cwd=raiz, stdin=datos if entrada is not None else subprocess.DEVNULL, stdout=salida,
                               stderr=errores, timeout=restante, env=_entorno_de_gh())
        except subprocess.TimeoutExpired:
            raise NoSePudo(NO_TERMINO % (comando, PLAZO))
        except OSError as error:
            raise NoSePudo(NO_ARRANCO % (GH, limpio(error)))
        salida.seek(0)
        errores.seek(0)
        return comando, r.returncode, decodificar(salida.read(porque.TOPE_BYTES)), decodificar(errores.read(porque.TOPE_BYTES))


def _fallo(comando, codigo, error):
    if codigo == SIN_SESION:
        return NoSePudo(TEXTO_SIN_SESION)
    linea = next((limpia for limpia in map(limpio, error.splitlines()) if limpia), "")
    return NoSePudo(SALIO_CON % (comando, codigo) + (": " + linea if linea else ""))


def _json(texto):
    try:
        return json.loads(texto)
    except ValueError:
        return None


def _de(datos, tipo, comando):
    if not isinstance(datos, tipo):
        raise NoSePudo(ILEGIBLE % comando)
    return datos


def _texto(valor):
    return limpio(valor) if isinstance(valor, str) else ""


def leer_pr(programa, raiz, limite, numero):
    comando, codigo, salida, error = _gh(programa, raiz, limite, "pr", "view", *([str(numero)] if numero else []), "--json", CAMPOS_DEL_PR)
    if codigo != 0:
        raise _fallo(comando, codigo, error)
    datos = _de(_json(salida), dict, comando)
    numero = datos.get("number")
    try:
        partes = urlsplit(datos.get("url") if isinstance(datos.get("url"), str) else "")
        esquema, camino, dominio = partes.scheme, CAMINO_DEL_PR.fullmatch(partes.path), (partes.hostname or "").lower()
    except ValueError:
        esquema, camino, dominio = "", None, ""
    if (esquema != "https" or camino is None or not DOMINIO.fullmatch(dominio) or not isinstance(numero, int)
            or isinstance(numero, bool) or int(camino.group(3)) != numero):
        raise NoSePudo(URL_ILEGIBLE)
    dueno, nombre = camino.group(1), camino.group(2)
    rollup = datos.get("statusCheckRollup")
    return Pr(numero, "https://%s/%s/%s/pull/%d" % (dominio, dueno, nombre, numero), dominio, dueno, nombre, _texto(datos.get("state")),
              _texto(datos.get("mergeable")), _texto(datos.get("mergeStateStatus")), _texto(datos.get("reviewDecision")),
              [item for item in rollup if isinstance(item, dict)] if isinstance(rollup, list) else [])


def _nombre(valor):
    return _texto(valor) or SIN_NOMBRE


def _cubeta(valor):
    return valor if valor in (PASO, FALLO, CANCELADO, SALTADO) else PENDIENTE


def de_la_rollup(item):
    if item.get("__typename") == "StatusContext" or "context" in item:
        return _nombre(item.get("context")), POR_ESTADO.get(item.get("state"), PENDIENTE)
    conclusion = item.get("conclusion") if item.get("status") == "COMPLETED" else None
    return _nombre(item.get("name")), POR_ESTADO.get(conclusion, PENDIENTE)


def leer_checks(programa, raiz, limite, pr):
    comando, codigo, salida, error = _gh(programa, raiz, limite, "pr", "checks", str(pr.numero), "--json", CAMPOS_DE_LOS_CHECKS)
    if codigo not in CODIGOS_DE_CHECKS:
        raise _fallo(comando, codigo, error)
    checks = _json(salida)
    if not isinstance(checks, list):
        return [de_la_rollup(item) for item in pr.rollup]
    return [(_nombre(check.get("name")), _cubeta(check.get("bucket"))) for check in checks if isinstance(check, dict)]


def _lugar(nodo):
    ruta = _texto(nodo.get("path")) or SIN_ARCHIVO
    linea = nodo.get("line")
    return "%s:%d" % (ruta, linea) if isinstance(linea, int) and not isinstance(linea, bool) else ruta


def leer_hilos(programa, raiz, limite, pr):
    cuerpo = json.dumps({"query": CONSULTA, "variables": {"owner": pr.dueno, "name": pr.nombre, "number": pr.numero}})
    comando, codigo, salida, error = _gh(programa, raiz, limite, "api", "graphql", "--hostname", pr.dominio, "--input", "-",
                                         entrada=cuerpo.encode("utf-8"))
    if codigo != 0:
        raise _fallo(comando, codigo, error)
    try:
        hilos = _de(_json(salida), dict, comando)["data"]["repository"]["pullRequest"]["reviewThreads"]
        nodos = _de(hilos["nodes"], list, comando)
    except (KeyError, TypeError):
        raise NoSePudo(ILEGIBLE % comando)
    total = hilos.get("totalCount")
    pagina = hilos.get("pageInfo")
    return Hilos([_lugar(nodo) for nodo in nodos if isinstance(nodo, dict) and nodo.get("isResolved") is not True],
                 total if isinstance(total, int) and not isinstance(total, bool) else len(nodos),
                 not (isinstance(pagina, dict) and pagina.get("hasNextPage") is True))


def linea_de_checks(checks):
    partes = []
    for cubeta, uno, varios, con_nombres in GRUPOS:
        nombres = [nombre for nombre, de_la_cubeta in checks if de_la_cubeta == cubeta]
        if nombres:
            partes.append("%d %s" % (len(nombres), uno if len(nombres) == 1 else varios) + (" (%s)" % _lista(nombres) if con_nombres else ""))
    return LINEA_DE_CHECKS % (", ".join(partes) if partes else "ninguno")


def linea_de_hilos(hilos):
    texto = HILOS_EN % (len(hilos.lugares), _lista(hilos.lugares)) if hilos.lugares else "ninguno"
    return LINEA_DE_HILOS % (texto + ("" if hilos.completo else HILOS_SIN_CONTAR % (HILOS_POR_PAGINA, hilos.total)))


def reporte(pr, checks, hilos):
    conflictos = pr.mergeable == "CONFLICTING" or pr.fusion == "DIRTY"
    estado_de_conflictos = "sí" if conflictos else "no" if pr.mergeable == "MERGEABLE" else "GitHub todavía no lo calculó"
    revision = REVISIONES.get(pr.revision, pr.revision or "no se pide")
    lineas = [LINEA_DEL_PR % (pr.numero, ESTADOS["OPEN"], pr.url), LINEA_DE_CONFLICTOS % (estado_de_conflictos, pr.fusion or "sin dato"),
              linea_de_checks(checks), LINEA_DE_REVISION % revision, linea_de_hilos(hilos)]
    cuenta = {cubeta: sum(1 for _, de_la_cubeta in checks if de_la_cubeta == cubeta) for cubeta, *_ in GRUPOS}
    atender = [texto for texto in (
        cuenta[FALLO] and _cuantos(cuenta[FALLO], "1 check que falló", "%d checks que fallaron"),
        cuenta[CANCELADO] and _cuantos(cuenta[CANCELADO], "1 check cancelado", "%d checks cancelados"),
        conflictos and "conflictos",
        pr.revision == "CHANGES_REQUESTED" and "cambios pedidos",
        hilos.lugares and _cuantos(len(hilos.lugares), "1 hilo sin resolver", "%d hilos sin resolver"),
        not hilos.completo and "hilos sin contar (el PR tiene %d)" % hilos.total) if texto]
    if atender:
        return lineas + [ATENDER % auditoria_de_ramas._y(atender)], True
    if cuenta[PENDIENTE]:
        return lineas + [POR_AHORA % _cuantos(cuenta[PENDIENTE], "1 check sigue pendiente", "%d checks siguen pendientes")], False
    return lineas + [NADA], False


def vigilar(ruta_de_gh, ruta_del_repo, numero, plazo):
    limite = porque.hasta(plazo)
    programa = programa_de(ruta_de_gh)
    raiz = raiz_de(ruta_del_repo, limite)
    solo_github(raiz, limite)
    pr = leer_pr(programa, raiz, limite, numero)
    if pr.estado != "OPEN":
        return [LINEA_DEL_PR % (pr.numero, ESTADOS.get(pr.estado, pr.estado or "sin estado"), pr.url), CERRADO], False
    return reporte(pr, leer_checks(programa, raiz, limite, pr), leer_hilos(programa, raiz, limite, pr))


def _numero(texto):
    if not NUMERO.fullmatch(texto) or int(texto) <= 0:
        raise argparse.ArgumentTypeError("tiene que ser el número de un PR, mayor que 0")
    return int(texto)


def _segundos(texto):
    try:
        valor = float(texto)
    except ValueError:
        valor = -1.0
    if not math.isfinite(valor) or valor <= 0:
        raise argparse.ArgumentTypeError("tiene que ser una cantidad de segundos mayor que 0")
    return valor


def main(argv=None):
    p = argparse.ArgumentParser(prog="vigilar_pr.py", allow_abbrev=False, description=DESCRIPCION, epilog=CODIGOS)
    p.add_argument("--repo", help="el repo del PR (por defecto, el de la carpeta actual)")
    p.add_argument("--pr", type=_numero, help="el número del PR (por defecto, el de la rama actual)")
    p.add_argument("--gh", help="la ruta de gh, si no está en el PATH")
    p.add_argument("--plazo", type=_segundos, default=PLAZO, help="segundos para todas las llamadas (por defecto, %d)" % PLAZO)
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        lineas, atender = vigilar(args.gh, args.repo or os.getcwd(), args.pr, args.plazo)
    except NoSePudo as exc:
        print("vigilar_pr: %s" % exc, file=sys.stderr)
        return 2
    print("\n".join(lineas))
    return 1 if atender else 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print("vigilar_pr: error interno (%s)" % exc, file=sys.stderr)
        sys.exit(2)
