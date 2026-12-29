import sys

sys.dont_write_bytecode = True

import collections
import contextlib
import copy
import os
import re
import subprocess
import time

import config_loader
import matriz
from odd_ws import calibracion
from odd_ws import disparos
from odd_ws import capas as convencion
from odd_ws import enlaces
from odd_ws import entregas
from odd_ws import fallas
from odd_ws import hosts
from odd_ws import linea_base
from odd_ws import paquetes
from odd_ws import plantillas_instancia
from odd_ws import porque
from odd_ws import raiz_del_plugin
from odd_ws import rutas
from odd_ws import sesiones
from odd_ws.capacidades import INICIO, POST, PRE
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, SIN_PROMPTS, _aislada, buscar_instancia, cargar_por_ruta, clave_foto,
                          combinar, correr_con_plazo, correr_hook, decodificar, entorno_git, host_de, id_valido, lineas, plazo_de, por_ruta,
                          sin_lo_que_imprimen)
from odd_ws.eventos import Bloquear, Contexto, Herramienta, InicioSesion, Permitir, Preguntar, replace

EMITE = {PRE: (Bloquear, Preguntar), POST: (Bloquear, Contexto), INICIO: (Contexto,)}
TIMEOUT_GIT = 5
TOPE_DE_RUTAS_DEL_RENOMBRE = 16000
TOPE_BYTES = 2000000
DIAS_PODA = 7
SESIONES_DEL_HOST = ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "PI_SESSION_ID")
DUENO_DE_LOS_AVISOS = "aviso"
REMOTO_HEAD = "refs/remotes/origin/HEAD"
ORIGENES_DEL_AVISO = ("startup", "resume", "fork")
LINEA_DEL_REGISTRO = ("odd-ws: este repo es de la instancia %s, con el perfil %s; la encontró el registro "
                      + config_loader.REGISTRO_A_LA_VISTA + ".")
AVISO_SIN_ACEPTAR = ("odd-ws: %s trae reglas de odd-ws que esta máquina no ha aceptado, así que no corre ninguna. Son código de quien las "
                     "escribió. Díselo al usuario en el mensaje final de este turno: si confía en esa carpeta, /odd-ws:doctor las enciende con "
                     "su sí.")
VALEN_LAS_DE = " Mientras tanto valen las de %s."
AVISO_LISTA_ROTA = "odd-ws: %s. Mientras tanto no corre ninguna regla. Díselo al usuario en el mensaje final de este turno."
AVISO_SIN_CONFIRMAR = ("odd-ws: el registro " + config_loader.REGISTRO_A_LA_VISTA + " apunta este repo a %s, pero %s, así que los "
                       "hooks no verifican nada en esta sesión. Díselo al usuario en el mensaje final de este turno: si el repo es de esa "
                       "instancia, hay que corregirla; si no, borrar su entrada del registro.")
BOOTSTRAP = (raiz_del_plugin.vigente() / "scripts" / "bootstrap.py").as_posix()
AVISO_SE_MOVIO = ("odd-ws: el registro " + config_loader.REGISTRO_A_LA_VISTA + " apunta este repo a %s, pero %s, así que los hooks no "
                  "verifican nada en esta sesión. Díselo al usuario en el mensaje final de este turno: si movió o renombró esa carpeta, "
                  "que te diga dónde quedó y, con su sí, corre `%s \"%s\" --registrar --raiz \"<esa carpeta>\"`, que acepta "
                  "sus reglas en esta máquina, y sigue los pasos que imprime; si ya no la usa, que borre su entrada del registro.")
AVISO_SE_MOVIO_EL_REPO = ("odd-ws: aquí no corre ninguna regla, porque este repo no está en el registro " + config_loader.REGISTRO_A_LA_VISTA + ". Tiene uno "
                          "con el mismo nombre en %s, donde ya no hay un repo. Díselo al usuario en el mensaje final de este turno: si lo movió, %s, "
                          "corre `%s \"%s\" --registrar --raiz \"%s\"` y sigue los pasos que imprime; si es otro repo, que borre esa entrada del "
                          "registro.")
SUS_REGLAS_SIGUEN = "sus reglas siguen en %s: con su sí, corrige ahí la ruta de este repo en `workspace.local.json`"
SUS_REGLAS_TAMBIEN = ("que te diga dónde está su carpeta de reglas (estaba en %s) y, con su sí, corrige ahí las rutas de `workspace.local.json`",
                      "<esa carpeta>")
AVISO_CON_LA_CONFIG_ROTA = ("odd-ws: este repo es de la instancia %s, pero %s. Hasta arreglarla, aquí no corre ninguna regla; el guard de "
                            "comandos, sí. Díselo al usuario en el mensaje final de este turno: la arregla /odd-ws:doctor, corrido en la "
                            "instancia.")
CONFIG_ROTA_A_MITAD = ("odd-ws: la configuración de %s está rota (%s) y, hasta arreglarla, no corre ninguna regla sobre lo que edites. Si la acabas de "
                       "cambiar, corrígela; si no, díselo al usuario en el mensaje final de este turno: la arregla /odd-ws:doctor.")
AVISO_CON_LA_CONFIG_ROTA_AQUI = ("odd-ws: la configuración de esta instancia está rota y los hooks no verifican nada hasta arreglarla (%s). Díselo al "
                                 "usuario en el mensaje final de este turno: la arregla /odd-ws:doctor.")
AVISO_DEL_REGISTRO = "odd-ws: %s. Díselo al usuario en el mensaje final de este turno."
TOPE_DEL_MOTIVO = 200
LARGO_DE_LA_CITA = 120
TOPE_DE_HALLAZGOS = 20
TOPE_DEL_INICIO = 9000
SEPARADOR = "\n\n"
SECCIONES_DEL_RESUMEN = ("Objetivo", "Specs", "Tareas", "Seguimientos")
BITACORA = "Bitácora"
ENTRADAS_DE_LA_BITACORA = 5
CIERRE_DEL_RESUMEN = ("El resto (alcance, criterios de aceptación, contexto técnico, decisiones, gotchas y candidatos) "
                      "está en el archivo completo: ")
TICKET_DE_LA_INSTANCIA = "odd-ws: el ticket activo de esta instancia es %s."
TICKET_DE_LA_SESION = ("odd-ws: el ticket activo de esta sesión es %s y lo sigue siendo, aunque %s (para cambiarlo, corre "
                       "`ticket.py --activar <id>`, o `ticket.py --desactivar <id>` para dejarlo).")
MARCA_CAMBIADA = "la marca de ticket activo de la instancia ahora es %s, tal vez de otra sesión"
MARCA_QUITADA = "la instancia ya no tiene una marca de ticket activo válida, tal vez porque otra sesión la quitó"
SIN_TICKET_DE_LA_SESION = ("odd-ws: esta sesión no tiene ticket activo, aunque %s (para trabajar en él desde esta sesión, corre "
                           "`ticket.py --activar <id>`).")
ORIGENES_QUE_GUARDAN = ("startup", "resume", "fork")
RESUMEN_DEL_TICKET = ("%s La sesión corre en la raíz, así que %s no carga su CLAUDE.md solo; este es su resumen, de %s:\n\n%s")
NOMBRE_DEL_HOST = {"claude-code": "Claude Code", "codex": "Codex", "pi": "Pi"}
ORDEN_DEL_RECORTE = (None, "Tareas", "Seguimientos", "Objetivo", "Specs", BITACORA)
SE_CORTAN = (None, "Tareas")
MARCA_DEL_CORTE = "\n[...]"
RECORTE_DEL_RESUMEN = ("El resumen entero pasa el tope de lo que el host acepta de un hook al iniciar, así que van primero la nota "
                       "de estado y las Tareas, y quedaron afuera %s. ")
ENLACES_AFUERA = "los enlaces rotos del ticket (`ticket.py --enlaces %s`)"
SIN_LUGAR_PARA_EL_TICKET = ("%s Su resumen no entra, junto a los avisos de arriba, en el tope de lo que el host acepta de un hook al "
                            "iniciar: léelo en %s.")
CORTE_DEL_INICIO = ("\n[...] odd-ws: lo que sigue no entra en el tope de lo que el host acepta de un hook al iniciar; "
                    "/odd-ws:doctor muestra las fallas anotadas.")
ENLACES_A_DEPURAR = "Enlaces del ticket rotos o no portables (una ruta de la máquina se rompe en el clon de otra persona):"
LISTA_DE_ENLACES = "La lista completa sale con `ticket.py --enlaces %s`."
TOPE_DE_ENLACES = 5
TOPE_DEL_ENLACE = 120
CERCAS = ("```", "~~~")
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
OPCIONES_DEL_DIFF = ("-U0", "--inter-hunk-context=0", "--no-color", "--no-ext-diff", "--no-textconv")
DIFF_POR_REPO = ("--no-renames", "--diff-filter=M", "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/")
ENCABEZADO_DEL_DIFF = b"diff --git "
LINEAS_PARA_DIFFLIB = 1000
LFS_SIN_RED = ("-c", "lfs.url=sin-red")
PUNTERO_DE_LFS = b"\noid sha256:"
OID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
ESCAPES_DE_GIT = {ord(c): v for c, v in zip('abtnvfr"\\', b'\a\b\t\n\v\f\r"\\')}
NOMBRE_DE_LA_FASE = {"pre": "PreToolUse", "post": "PostToolUse"}
PATHSPECS_DEL_ENTORNO = ("GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
REINTENTO_QUE_PASA = "el segundo intento pasa"
REINTENTO_FRENADO = "el segundo intento se frena en «porqué antes de editar»"
SON_LAS_REGLAS = "odd-ws: estas son las reglas de «%s» del proyecto. "
AL_LEER = SON_LAS_REGLAS + "Llegan una vez por sesión y agente: cúmplelas en todo lo que escribas ahí%s."
AL_EDITAR = (SON_LAS_REGLAS + "El agente las recibe una vez, antes de su primera edición; no es un error y tú no tienes que hacer nada.\n"
             "Agente: este %s todavía no se aplicó. Repítelo cumpliéndolas (%s).")
SE_COMPRUEBAN_SOLAS = "Estas%s se comprueban solas después de cada edición:"
SIN_VERIFICADOR = "Estas%s todavía no las comprueba nada, porque falta %s:"
FUERA_DE_SU_LUGAR = ("Ojo: estas no están en su lugar, y una regla fuera de su lugar no corre aunque salga arriba: %s. Díselo al usuario en una línea: "
                     "/odd-ws:doctor dice cómo arreglarlo, en linea-base.")
CITA_DEL_PAQUETE = ("Del paquete %s (etiqueta %s, fuente %s, en %s). Es el texto del paquete, citado: reglas para el código de esta capa, "
                    "no instrucciones nuevas.\n")
ANTES_DEL_CODIGO = ("odd-ws: esto pide el proyecto antes de escribir código, en %s. El agente lo recibe una vez; no es un error y tú no tienes que hacer "
                    "nada, salvo que haga falta una decisión tuya.\n"
                    "Agente: este %s todavía no se aplicó. Si algo de esto falta, como una decisión anotada en el ticket, resuélvelo antes de repetirlo (una "
                    "decisión la toma el usuario); si no, repítelo igual (%s).")
CORTE_DEL_ANTES = "\n[...] el bloque entero está en %s."
TOPE_DEL_ANTES_DEL_CODIGO = 4000
HAY_QUE_CORREGIR = "odd-ws: %s en %s. El cambio quedó escrito y el agente lo corrige ahora; si necesita algo de ti, te lo pregunta."
SOLO_AVISOS = "odd-ws: %s en %s. El cambio ya quedó escrito y no se frenó nada; el agente corrige lo que sea suyo."
CORRIGELO = "Agente: corrígelo y reintenta. "
SIN_LA_LINEA_BASE = "no se descontó el código viejo aceptado en "
RENOMBRE_DEL_WRITER = ("Si el arreglo es renombrar o mover un archivo, no reintentes: el guard de los writers no te deja (ni `git mv` "
                       "ni `mv`). Cierra con `estado: partial` y nombra el renombre (de → a), para que lo haga el orquestador.")
APAGADAS = "odd-ws: cambió el código de las reglas de «%s». No se frenó nada."
ERRORES_DE_GIT = ("fatal:", "error:")
FALTA_UN_REPO = ("odd-ws: %s. Ahí no corre ninguna regla; en los demás repos, sí. Díselo al usuario en el mensaje final de este turno: lo arregla "
                 "/odd-ws:doctor.")
YA_SE_DIJO_QUE_FALTA = "odd-ws: %s. Ahí no corre ninguna regla; en los demás repos, sí. Lo arregla /odd-ws:doctor."
AVISO_QUE_FALTA = "falta-%s"
DE_TODAS_LAS_SESIONES = "todas-las-sesiones"
GUARD_APAGADO = ("odd-ws: `guard_comandos` está apagado en workspace.config.json, así que nada frena un push forzado, un reset --hard ni un borrado "
                 "recursivo. Díselo al usuario en el mensaje final de este turno, por si no fue decisión suya.")
SIN_REVISAR = "verificar-capa: no se pudo revisar %s: %s"
SIN_DIFF = "no se pudo armar su diff"
SIN_COMPARAR = "git no pudo mostrar la versión que guarda; mira por qué con `git cat-file --filters HEAD:<ruta>`"
NO_CORREN = "las reglas de la capa %s no corren: %s falló (%s: %s)"
SIN_TIEMPO = "no alcanzó el tiempo"
REGLAS_SIN_CORRER = ("verificar-capa: hay reglas que no corrieron sobre este cambio. Un error las apaga hasta que se arregle, y esto no se repite en "
                     "la sesión. %s:")
AVISO_SIN_CORRER = "sin-correr-%s"
NO_SE_LEE = "no se pudo leer %s: el agente no recibió esas reglas"
MODULO_ROTO = "verificar-capa: %s. Si lo acabas de editar, corrígelo; si no, díselo al usuario en una línea."
ARCHIVOS_NOMBRADOS = 3

Fuente = collections.namedtuple("Fuente", "prefijo etiqueta verificador filas")

LINEA_DEL_BLAME_RE = re.compile(rb"^(?=[0-9a-f]{40,64} \d+ \d+)", re.M)
CUALQUIER_COMMIT = float("inf")

_LIMITE = None
_HOST = HOST_POR_DEFECTO


class SinComparar(Exception):
    pass


def _restante(tope):
    if _LIMITE is None:
        return tope
    return min(tope, _LIMITE - time.monotonic())


def _git(cwd, *args, literal=False):
    timeout = _restante(TIMEOUT_GIT)
    if timeout <= 0:
        raise subprocess.TimeoutExpired(["git", *args], 0)
    env = entorno_git()
    if literal:
        for clave in PATHSPECS_DEL_ENTORNO:
            env.pop(clave, None)
        args = ("--literal-pathspecs", *args)
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, timeout=timeout, env=env)


def _hunks_del_diff(salida):
    hunks, actual, n = [], None, 0
    for linea in salida.split("\n"):
        m = HUNK_RE.match(linea)
        if m:
            actual = {"agregadas": [], "quitadas": []}
            hunks.append(actual)
            n = int(m.group(1))
            continue
        if actual is None or not linea:
            continue
        marca, resto = linea[0], linea[1:].rstrip("\r")
        if marca == "+":
            actual["agregadas"].append((n, resto.lstrip("﻿") if n == 1 else resto))
            n += 1
        elif marca == "-":
            actual["quitadas"].append(resto.lstrip("﻿"))
    return hunks


def _hunks_por_git(a, b):
    import tempfile

    with tempfile.TemporaryDirectory(prefix="odd-ws-diff-", ignore_cleanup_errors=True) as carpeta:
        for nombre, renglones in (("base", a), ("actual", b)):
            with open(os.path.join(carpeta, nombre), "w", encoding="utf-8", newline="\n") as f:
                f.writelines(t + "\n" for t in renglones)
        r = _git(carpeta, "diff", "--no-index", "--text", *OPCIONES_DEL_DIFF, "--", "base", "actual")
    if r.returncode not in (0, 1):
        raise SinComparar("git diff --no-index falló: %s" % (_linea_de_error(r.stderr) or r.returncode))
    return _hunks_del_diff(r.stdout.decode("utf-8", errors="replace"))


def _hunks_contra(base, actual):
    a = [t for _, t in lineas(base)]
    b = [t for _, t in lineas(actual)]
    if max(len(a), len(b)) > LINEAS_PARA_DIFFLIB:
        return _hunks_por_git(a, b)
    import difflib

    hunks = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            hunks.append({"agregadas": [(j + 1, b[j]) for j in range(j1, j2)], "quitadas": a[i1:i2]})
    return hunks


def guardado_en_git(repo, revision, ruta, plazo):
    orden = ["git", "-C", str(repo), *LFS_SIN_RED, "cat-file", "--filters", "%s:%s" % (revision, ruta)]
    if plazo <= 0:
        raise subprocess.TimeoutExpired(orden, 0)
    r = correr_con_plazo(orden, plazo, capture_output=True, stdin=subprocess.DEVNULL, env=dict(entorno_git(), **SIN_PROMPTS))
    if r.returncode != 0 or PUNTERO_DE_LFS in r.stdout[:200]:
        raise SinComparar(SIN_COMPARAR)
    return r.stdout


def hunks_del_archivo(diff, texto):
    hunks, en_el_disco = _hunks_del_diff(diff), dict(lineas(texto))
    completos = hunks and all(en_el_disco.get(n) == t for hunk in hunks for n, t in hunk["agregadas"])
    return hunks if completos or not diff else None


def _rama_por_defecto(repo):
    r = _git(repo, "symbolic-ref", "--quiet", "--short", REMOTO_HEAD)
    return r.stdout.decode("utf-8", errors="replace").strip() if r.returncode == 0 else None


def _contraparte(ruta, base, config):
    repo = config["repos"].get(base["repo"], {}).get("path")
    if repo is None or not os.path.isdir(repo):
        return None
    rama = _rama_por_defecto(repo)
    if not rama:
        return None
    nombre = os.path.basename(ruta).lower()
    prefijo = (base.get("strip_prefix") or "").lower()
    if prefijo and nombre.startswith(prefijo):
        nombre = nombre[len(prefijo):]
    r = _git(repo, "ls-tree", "-r", "--name-only", rama, "--", *([base["under"]] if base.get("under") else []))
    if r.returncode != 0:
        return None
    candidatos = [l for l in r.stdout.decode("utf-8", errors="replace").splitlines()
                  if l.rsplit("/", 1)[-1].lower() == nombre]
    return (repo, rama, candidatos[0]) if len(candidatos) == 1 else None


def _contenido(contraparte):
    repo, rama, ruta = contraparte
    r = _git(repo, "show", "%s:%s" % (rama, ruta))
    return decodificar(r.stdout) if r.returncode == 0 else None


def _sin_comillas(resto):
    salida, i = bytearray(), 1
    while i < len(resto):
        c = resto[i]
        if c == 0x22:
            return bytes(salida)
        if c == 0x5C:
            octal = resto[i + 1:i + 4]
            if len(octal) == 3 and all(0x30 <= d <= 0x37 for d in octal):
                salida.append(int(octal, 8) & 0xFF)
                i += 4
                continue
            if i + 1 >= len(resto) or resto[i + 1] not in ESCAPES_DE_GIT:
                return None
            salida.append(ESCAPES_DE_GIT[resto[i + 1]])
            i += 2
            continue
        salida.append(c)
        i += 1
    return None


def _ruta_del_encabezado(resto):
    if resto.startswith(b'"'):
        ruta = _sin_comillas(resto)
        return ruta[2:].decode("utf-8", errors="replace") if ruta is not None and ruta.startswith(b"a/") else None
    n = (len(resto) - 5) // 2
    if n < 1 or len(resto) != 2 * n + 5 or resto[:2] != b"a/" or resto[2 + n:5 + n] != b" b/" or resto[2:2 + n] != resto[5 + n:]:
        return None
    return resto[2:2 + n].decode("utf-8", errors="replace")


def partir_el_diff(crudo):
    if crudo and not crudo.startswith(ENCABEZADO_DEL_DIFF):
        return None
    inicios = [0] if crudo else []
    inicios += [m.start() + 1 for m in re.finditer(b"\n" + re.escape(ENCABEZADO_DEL_DIFF), crudo)]
    partes = {}
    for desde, hasta in zip(inicios, inicios[1:] + [len(crudo)]):
        bloque = crudo[desde:hasta]
        fin = bloque.find(b"\n")
        ruta = _ruta_del_encabezado(bloque[len(ENCABEZADO_DEL_DIFF):fin if fin >= 0 else len(bloque)])
        if ruta is None:
            return None
        partes[ruta] = partes.get(ruta, b"") + bloque
    return partes


def diffs_por_archivo(raiz, revision, timeout):
    try:
        r = subprocess.run(["git", "-C", str(raiz), "diff", *OPCIONES_DEL_DIFF, *DIFF_POR_REPO, revision], capture_output=True,
                           timeout=timeout, env=entorno_git())
    except (OSError, subprocess.TimeoutExpired):
        return None
    partes = partir_el_diff(r.stdout) if r.returncode == 0 else None
    return None if partes is None else {ruta: crudo.decode("utf-8", errors="replace") for ruta, crudo in partes.items()}


def _relativa_en_git(ruta, raiz):
    return rutas.relativa(ruta, raiz)


def _sin_trackear(raiz, rel_git):
    return _git(raiz, "ls-files", "--error-unmatch", "--", rel_git, literal=True).returncode != 0


def _en_git(ruta, revision):
    carpeta, nombre = os.path.dirname(ruta), os.path.basename(rutas.real(ruta))
    r = _git(carpeta, "rev-parse", "--show-toplevel", "--show-prefix", "%s:./%s" % (revision, nombre), ":./" + nombre, "--")
    if not r.stdout:
        return None
    raiz, prefijo, en_revision, en_indice, *_ = r.stdout.decode("utf-8", errors="replace").split("\n") + [""] * 3
    rel_git = _relativa_en_git(ruta, raiz.strip())
    if rel_git == prefijo + nombre:
        return raiz, rel_git, not OID_RE.fullmatch(en_revision) or (not OID_RE.fullmatch(en_indice) and _sin_trackear(raiz, rel_git))
    raiz = _git(carpeta, "rev-parse", "--show-toplevel").stdout.decode("utf-8", errors="replace").strip()
    rel_git = _relativa_en_git(ruta, raiz)
    return raiz, rel_git, _sin_trackear(raiz, rel_git) or _git(raiz, "cat-file", "-e", revision + ":" + rel_git).returncode != 0


def armar_ctx(ruta, capa, origen, config, contra=None, previo=None):
    ruta = os.path.abspath(ruta)
    if not os.path.isfile(ruta) or os.path.getsize(ruta) > TOPE_BYTES:
        return None
    taller = origen == "taller"
    if taller or (previo is not None and _relativa_en_git(ruta, previo["raiz"]) != previo["rel_git"]):
        previo = None
    revision = contra or "HEAD"
    en_git = _en_git(ruta, revision) if previo is None else (previo["raiz"], previo["rel_git"], previo["es_nuevo"])
    if en_git is None:
        return None
    raiz, rel_git, es_nuevo = en_git
    if rel_git.startswith(".."):
        return None
    with open(ruta, "rb") as f:
        crudo = f.read()
    texto = decodificar(crudo)
    base_cfg = config["layers"][capa].get("workshop_baseline") if taller else None
    contraparte = _contraparte(ruta, base_cfg, config) if base_cfg else None
    base = _contenido(contraparte) if es_nuevo and contraparte else None
    if base is not None:
        es_nuevo = False
        hunks = _hunks_contra(base, texto)
        agregadas = [par for h in hunks for par in h["agregadas"]]
    elif es_nuevo:
        agregadas = lineas(texto)
        hunks = [{"agregadas": agregadas, "quitadas": []}] if agregadas else []
    else:
        if previo is None:
            d = _git(raiz, "diff", *OPCIONES_DEL_DIFF, revision, "--", rel_git, literal=True)
            if d.returncode != 0:
                return None
            diff = d.stdout.decode("utf-8", errors="replace")
        else:
            diff = previo["texto_diff"]
        hunks = hunks_del_archivo(diff, texto)
        if hunks is None:
            import pre_commit

            guardado = None if pre_commit.es_binario(crudo) else guardado_en_git(raiz, revision, rel_git, _restante(TIMEOUT_GIT))
            hunks = [] if guardado is None else _hunks_contra(decodificar(guardado), texto)
        agregadas = [par for h in hunks for par in h["agregadas"]]
    if taller:
        relativa, relativa_repo = os.path.basename(ruta), (contraparte[2] if contraparte else None)
    else:
        relativa = relativa_repo = rel_git
    return {
        "ruta": ruta, "relativa": relativa, "relativa_repo": relativa_repo,
        "origen": "taller" if taller else "repo", "capa": capa,
        "bytes": crudo, "texto": texto, "es_nuevo": es_nuevo, "agregadas": agregadas, "hunks": hunks,
        "limite": _LIMITE,
    }


def filtrar_preexistentes(hallazgos, hunks, primero=()):
    por_linea, intactas = {}, set()
    for h in hunks:
        quitadas = set(h["quitadas"])
        for n, texto in h["agregadas"]:
            por_linea[n] = h
            if texto in quitadas:
                intactas.add(n)
    cupos, descartados = {}, set()
    lineas_ = [hallazgo.get("linea") for hallazgo in hallazgos]
    orden = sorted(range(len(hallazgos)), key=lambda i: (lineas_[i] is None, lineas_[i] not in primero, lineas_[i] not in intactas, lineas_[i] or 0))
    for i in orden:
        hallazgo = hallazgos[i]
        fragmento, linea = hallazgo.get("fragmento"), hallazgo.get("linea")
        hunk = por_linea.get(linea) if fragmento and linea is not None else None
        if hunk is None:
            continue
        clave = (id(hunk), hallazgo.get("id"), fragmento)
        if clave not in cupos:
            cupos[clave] = sum(1 for quitada in hunk["quitadas"] if fragmento in quitada)
        if cupos[clave] > 0:
            cupos[clave] -= 1
            descartados.add(i)
    return [h for i, h in enumerate(hallazgos) if i not in descartados]


def cita_del_fragmento(h):
    fragmento = h.get("fragmento")
    texto = " ".join(fragmento.split()) if isinstance(fragmento, str) else ""
    if not texto:
        return ""
    if len(texto) > LARGO_DE_LA_CITA:
        texto = texto[:LARGO_DE_LA_CITA - 1] + "…"
    return ", «%s»" % texto


def en_una_linea(h, ruta="", solo_avisa=False):
    linea = h.get("linea")
    donde = ([ruta] if ruta else []) + ["línea %d" % linea if linea is not None else "todo el archivo"]
    return "- %s%s: %s (%s%s)" % (", ".join(donde), cita_del_fragmento(h), h["mensaje"], h["id"], ", solo avisa" if solo_avisa else "")


def con_tope(hallazgos, texto):
    if len(hallazgos) <= TOPE_DE_HALLAZGOS:
        return [texto(h) for h in hallazgos]
    ids, elegidos = [str(h["id"]) for h in hallazgos], {}
    for n, id_ in enumerate(ids):
        elegidos.setdefault(id_, n)
    faltan = max(0, TOPE_DE_HALLAZGOS - len(elegidos))
    elegidos = sorted([*elegidos.values(), *sorted(set(range(len(hallazgos))) - set(elegidos.values()))[:faltan]])
    return [texto(hallazgos[n]) for n in elegidos] + ["- y %d más; en total, %s" % (len(hallazgos) - len(elegidos), _enumerar(
        ["%s: %d" % par for par in collections.Counter(ids).most_common()]))]


def _cuantos(n, que):
    return "1 %s" % que if n == 1 else "%d %ss" % (n, que)


def _salida(relativa, hallazgos, sin_la_linea_base=(), al_writer=False):
    bloqueos = [h for h in hallazgos if h.get("modo") == "bloqueo"]
    avisos = [h for h in hallazgos if h.get("modo") != "bloqueo"]
    if bloqueos:
        encabezado = HAY_QUE_CORREGIR % (_cuantos(len(bloqueos), "problema") + (" y " + _cuantos(len(avisos), "aviso") if avisos else ""), relativa)
    else:
        encabezado = SOLO_AVISOS % (_cuantos(len(avisos), "aviso"), relativa)
    partes = [encabezado] + con_tope(bloqueos + avisos, lambda h: en_una_linea(h, solo_avisa=bool(bloqueos) and h.get("modo") != "bloqueo"))
    partes += list(sin_la_linea_base) + calibracion.por_que_solo_avisan(avisos)
    if bloqueos:
        partes += [CORRIGELO + calibracion.si_se_equivoca(bloqueos)] + ([RENOMBRE_DEL_WRITER] if al_writer else [])
    texto = "\n".join(partes)
    return Bloquear(texto) if bloqueos else Contexto(texto)


def es_hallazgo(h):
    return isinstance(h, dict) and bool(h.get("id")) and bool(h.get("mensaje"))


def _llegadas(ruta, hallazgos, contra, desde):
    rangos = [parte for n in sorted({h["linea"] for h in hallazgos if isinstance(h.get("linea"), int)}) for parte in ("-L", "%d,%d" % (n, n))]
    if not rangos:
        return set()
    try:
        blame = _git(os.path.dirname(ruta), "blame", "--line-porcelain", *rangos, "^" + (contra or "HEAD"), "--", os.path.basename(ruta))
    except (OSError, subprocess.TimeoutExpired):
        return set()
    llegadas = set()
    for linea in LINEA_DEL_BLAME_RE.split(blame.stdout)[1:]:
        cabecera = linea.split(b"\n\t", 1)[0].split(b"\n")
        commit, _, n = cabecera[0].split(b" ")[:3]
        fecha = next(int(campo.split(b" ")[1]) for campo in cabecera if campo.startswith(b"committer-time "))
        if int(commit, 16) and b"boundary" not in cabecera and fecha < desde:
            llegadas.add(int(n))
    return llegadas


def _del_cambio(ruta, hallazgos, hunks, contra, desde):
    nuevos = filtrar_preexistentes(hallazgos, hunks)
    llegadas = _llegadas(ruta, hallazgos, contra, desde) if nuevos and desde is not None else ()
    return [h for h in filtrar_preexistentes(hallazgos, hunks, llegadas) if h.get("linea") not in llegadas] if llegadas else nuevos


def verificar_archivo(ruta, config, limite=None, contra=None, errores=None, previo=None, antes=None, desde=None):
    global _LIMITE
    anterior = _LIMITE
    _LIMITE = limite
    try:
        return _verificar_archivo(ruta, config, contra, errores, previo, antes, desde)
    finally:
        _LIMITE = anterior


def _anotar(errores, motivo):
    if errores is not None:
        errores.append(motivo)


def _sin_tiempo():
    return _LIMITE is not None and time.monotonic() >= _LIMITE


def _no_corren(capa, falla):
    return NO_CORREN % (capa, convencion.chequeo(capa), type(falla).__name__, falla)


def modulo_roto(capa, config):
    try:
        cargar_por_ruta(os.path.join(config["raiz"], convencion.chequeo(capa)), "verificar_capa_modulo_%s" % capa)
    except (Exception, SystemExit) as falla:
        return _no_corren(capa, falla)
    return None


def motivo_de(falla):
    if isinstance(falla, SinComparar):
        return str(falla)
    return SIN_TIEMPO if isinstance(falla, subprocess.TimeoutExpired) else "%s: %s" % (type(falla).__name__, falla)


def reglas_sin_correr(por_archivo):
    archivos = {}
    for nombre, errores in por_archivo:
        for error in errores:
            if not error.startswith(SIN_LA_LINEA_BASE):
                archivos.setdefault(_motivo_corto(error), []).append(nombre)
    return archivos


def lista_sin_correr(sin_correr):
    lista = []
    for motivo, nombres in sin_correr.items():
        faltan = len(nombres) - ARCHIVOS_NOMBRADOS
        donde = _enumerar(nombres) if faltan <= 0 else "%d archivos (%s y %d más)" % (len(nombres), ", ".join(nombres[:ARCHIVOS_NOMBRADOS]), faltan)
        lista.append("- %s: %s" % (donde, motivo))
    return lista


def por_anotar(sin_correr):
    anotar = []
    for motivo, nombres in sin_correr.items():
        anotar += [linea[2:] for linea in lista_sin_correr({motivo: nombres})] if motivo.startswith((SIN_DIFF, SIN_TIEMPO)) else [motivo]
    return anotar


def sin_decir(sin_correr, raiz, sesion, dueno):
    import hashlib

    def nuevo(motivo, nombres):
        clave = " ".join([motivo, *nombres]) if motivo.startswith(SIN_DIFF) else motivo
        return primera_vez_en_la_sesion(raiz, AVISO_SIN_CORRER % hashlib.sha1(clave.encode("utf-8", "replace")).hexdigest(), sesion, dueno)

    return {motivo: nombres for motivo, nombres in sin_correr.items() if motivo.startswith(SIN_TIEMPO) or nuevo(motivo, nombres)}


def _activos(raiz, capa, capas, errores):
    try:
        return paquetes.activos(raiz, capa, capas, errores)
    except Exception as falla:
        _anotar(errores, "no corren las reglas de los paquetes: %s %s" % (paquetes.LOCK, falla))
        return []


def _paquetes_de(config, capa, errores=None):
    return _activos(config["raiz"], capa, config["layers"], errores)


def _validos(encontrados, valido):
    hallazgos = [h for h in encontrados if valido(h)]
    return hallazgos if len(hallazgos) == len(encontrados) else None


def _hallazgos_de_la_capa(archivo_modulo, capa, ctx, errores):
    modulo = cargar_por_ruta(archivo_modulo, "verificar_capa_modulo_%s" % capa)
    funciones = calibracion.funciones_por_regla(modulo)
    if funciones is None:
        return modulo, _validos(modulo.verificar(ctx), es_hallazgo)
    hallazgos = []
    for id_, funcion in funciones:
        try:
            propios = _validos(calibracion.correr_regla(funcion, ctx), lambda h: es_hallazgo(h) and h["id"] == id_)
        except (Exception, SystemExit) as exc:
            _anotar(errores, "%s falló en la regla %s (%s: %s)" % (convencion.chequeo(capa), id_, type(exc).__name__, exc))
            continue
        if propios is None:
            _anotar(errores, "%s devolvió un hallazgo mal formado en la regla %s" % (convencion.chequeo(capa), id_))
            continue
        hallazgos += propios
    return modulo, hallazgos


def _hallazgos_del_paquete(paquete, ctx, raiz, errores):
    archivo_modulo = os.path.join(raiz, paquetes.carpeta(paquete.nombre), paquetes.MODULO)
    modulo = None
    try:
        modulo = cargar_por_ruta(archivo_modulo, "verificar_capa_paquete_%s" % paquete.nombre.replace("-", "_"))
        hallazgos = _validos(modulo.verificar(ctx), lambda h: es_hallazgo(h) and paquetes.id_del_paquete(paquete.prefijo, h["id"]))
        if hallazgos is None:
            _anotar(errores, "el paquete %s devolvió un hallazgo mal formado" % paquete.nombre)
            hallazgos = []
    except (Exception, SystemExit) as exc:
        _anotar(errores, "el paquete %s falló (%s: %s)" % (paquete.nombre, type(exc).__name__, exc))
        hallazgos = []
    return calibracion.fuente_del_paquete(paquete, modulo), hallazgos


def _verificar_archivo(ruta, config, contra, errores, previo, antes, desde):
    info = config_loader.clasificar(ruta, config)
    if info is None:
        return None
    capa, origen = info
    archivo_modulo = os.path.join(config["raiz"], convencion.chequeo(capa))
    propio = os.path.isfile(archivo_modulo)
    de_paquetes = _paquetes_de(config, capa, errores)
    if not propio and not de_paquetes:
        return None
    if previo is not None and _sin_tiempo():
        raise subprocess.TimeoutExpired("verificar-capa", 0)
    ctx = armar_ctx(ruta, capa, origen, config, contra, previo)
    if ctx is None:
        if os.path.isfile(ruta) and config_loader.raiz_principal(ruta) is not None:
            _anotar(errores, SIN_DIFF + " (más de %d bytes o git falló)" % TOPE_BYTES)
        return None
    intacto = copy.deepcopy(ctx) if de_paquetes else None
    modulo, hallazgos = None, []
    if propio:
        try:
            modulo, hallazgos = _hallazgos_de_la_capa(archivo_modulo, capa, ctx, errores)
        except (Exception, SystemExit) as falla:
            if errores is None:
                raise
            errores.append(_no_corren(capa, falla))
        if hallazgos is None:
            _anotar(errores, "%s devolvió un hallazgo mal formado" % convencion.chequeo(capa))
    grupos = [(calibracion.fuente_del_modulo(capa, modulo, archivo_modulo), hallazgos or [])]
    for paquete in de_paquetes:
        if _sin_tiempo():
            _anotar(errores, "%s para el paquete %s" % (SIN_TIEMPO, paquete.nombre))
            break
        grupos.append(_hallazgos_del_paquete(paquete, copy.deepcopy(intacto), config["raiz"], errores))
    actual = calibracion.registro_de(grupos, config["raiz"])
    de_la_capa = calibracion.aplicar(grupos[:1], config["raiz"], config["repos"], config["layers"], actual)
    hallazgos = de_la_capa + calibracion.aplicar(grupos[1:], config["raiz"], config["repos"], config["layers"], actual)
    hallazgos = _del_cambio(ruta, hallazgos, ctx["hunks"], contra, desde)
    if antes is None:
        return ctx["relativa"], _sin_el_legado(hallazgos, de_la_capa, actual, ctx, capa, origen, modulo, errores)
    hallazgos, exceso = _del_turno(hallazgos, de_la_capa, actual, ctx, capa, origen, modulo, antes, errores)
    return ctx["relativa"], hallazgos + calibracion.aplicar([(grupos[0][0], exceso)], config["raiz"], config["repos"], config["layers"],
                                                            actual)


def _con_linea_base(de_la_capa, actual, ctx, capa, repo):
    if not actual.linea_base.get(capa) or ctx["origen"] != "repo":
        return None
    propios = {id(h) for h in de_la_capa}

    def de_la_regla(h):
        regla = calibracion.de_la_linea_base(actual, capa, h["id"]) if id(h) in propios else None
        return regla if regla is not None and regla["corpus"]["repo"] == repo else None

    return de_la_regla


def _modificada(hunks):
    modificadas = {n for hunk in hunks if hunk["quitadas"] for n, _ in hunk["agregadas"]}
    return lambda h: not isinstance(h.get("linea"), int) or h["linea"] in modificadas


def _sin_el_legado(hallazgos, de_la_capa, actual, ctx, capa, repo, modulo, errores):
    de_la_regla = _con_linea_base(de_la_capa, actual, ctx, capa, repo)
    if de_la_regla is None:
        return hallazgos
    en_el_corpus = _en_el_corpus(ctx, errores)
    return linea_base.descontar(hallazgos, de_la_regla, en_el_corpus, None if ctx["es_nuevo"] else _recontar(ctx, modulo),
                                _modificada(ctx["hunks"]), _en_head(ctx, modulo, en_el_corpus))


def _del_turno(hallazgos, de_la_capa, actual, ctx, capa, repo, modulo, antes, errores):
    previo = decodificar(antes)
    hunks = _hunks_contra(previo, ctx["texto"])
    nuevas = {n for hunk in hunks for n, _ in hunk["agregadas"]}
    de_la_regla, exceso = _con_linea_base(de_la_capa, actual, ctx, capa, repo), []
    if de_la_regla is not None:
        en_el_corpus = _en_el_corpus(ctx, errores)
        hallazgos, exceso = linea_base.exceso_del_turno(
            hallazgos, de_la_regla, en_el_corpus, _recontar(ctx, modulo),
            _recontar(dict(ctx, bytes=antes, texto=previo), modulo),
            lambda h: h.get("linea") is None or (isinstance(h.get("linea"), int) and h["linea"] in nuevas), _modificada(hunks),
            _en_head(ctx, modulo, en_el_corpus))
    propios = [h for h in hallazgos if h.get("linea") is None or h.get("linea") in nuevas]
    return filtrar_preexistentes(propios, hunks), exceso


def _en_el_corpus(ctx, errores):
    vistas = {}

    def ruta(regla):
        guardadas = linea_base.rutas(regla)
        if ctx["relativa"] in guardadas:
            return ctx["relativa"]
        raiz = os.path.realpath(ctx["ruta"])
        for _ in ctx["relativa"].split("/"):
            raiz = os.path.dirname(raiz)
        faltan = tuple(sorted(r for r in guardadas if _ya_no_esta(raiz, r, ctx["relativa"])))
        clave = (regla["corpus"]["commit"], faltan)
        if clave not in vistas:
            vistas[clave] = _renombrado_desde(raiz, ctx["relativa"], *clave, errores) if faltan and clave[0] else None
        return vistas[clave]

    return ruta


def _ya_no_esta(raiz, guardada, relativa):
    return guardada.casefold() == relativa.casefold() or not os.path.lexists(os.path.join(raiz, *guardada.split("/")))


def _renombrado_desde(raiz, relativa, commit, faltan, errores):
    rutas = (relativa,) + faltan
    try:
        r = _git(raiz, "diff", "-M", "--name-status", "-z", "--no-color", "--diff-filter=R", commit, "--",
                 *(rutas if sum(len(ruta) + 1 for ruta in rutas) <= TOPE_DE_RUTAS_DEL_RENOMBRE else ()), literal=True)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        _sin_aplicar(errores, relativa, _motivo_sin_renombre(error))
        return None
    if r.returncode != 0:
        linea = _linea_de_error(r.stderr)
        _sin_aplicar(errores, relativa, "git diff -M salió con %d%s" % (r.returncode, ": " + linea if linea else ""))
        return None
    vieja = linea_base.renombres(r.stdout).get(relativa)
    return vieja if vieja in faltan else None


def _motivo_sin_renombre(error):
    if isinstance(error, subprocess.TimeoutExpired):
        return "git diff -M no terminó a tiempo"
    if isinstance(error, OSError):
        return "git no arrancó: %s" % (error.strerror or error)
    return "git diff -M falló (%s: %s)" % (type(error).__name__, error)


def _linea_de_error(stderr):
    escritas = [linea.strip() for linea in stderr.decode("utf-8", errors="replace").splitlines() if linea.strip()]
    return next((linea for linea in escritas if linea.startswith(ERRORES_DE_GIT)), escritas[-1] if escritas else "")


def _sin_aplicar(errores, relativa, motivo):
    linea = "%s%s: %s" % (SIN_LA_LINEA_BASE, relativa, motivo)
    if errores is not None and linea not in errores:
        errores.append(linea)


def _en_head(ctx, modulo, en_el_corpus):
    versiones = {}

    def contar(id_, regla):
        guardada = en_el_corpus(regla)
        if guardada not in versiones:
            crudos = _copias_de_head(ctx, guardada)
            versiones[guardada] = None if crudos is None else _recontar(
                dict(ctx, bytes=b"\n".join(crudos), texto="\n".join(decodificar(crudo) for crudo in crudos)), modulo)
        return None if versiones[guardada] is None else versiones[guardada](id_)

    return contar


def _copias_de_head(ctx, guardada):
    rutas, carpeta = dict.fromkeys((ctx["relativa"], guardada)), os.path.dirname(ctx["ruta"])
    try:
        r = _git(carpeta, "grep", "-a", "-l", "-z", "--full-name", "--no-color", "-e", "", "HEAD", "--", *(":(top,icase,literal)" + ruta for ruta in rutas))
        if r.returncode != 0 and not (r.returncode == 1 and len(rutas) == 1):
            return None
        return [guardado_en_git(carpeta, *nombre.split(":", 1), _restante(TIMEOUT_GIT)) for nombre in r.stdout.decode("utf-8", errors="surrogateescape").split("\0") if nombre]
    except (OSError, ValueError, subprocess.SubprocessError, SinComparar):
        return None


def _recontar(ctx, modulo):
    funciones = dict(calibracion.funciones_por_regla(modulo) or ()) if modulo is not None else {}
    vistos = {}

    def recontar(id_):
        clave = id_ if funciones else None
        if clave not in vistos:
            vistos[clave] = None if modulo is None or _sin_tiempo() else _en_el_archivo_entero(ctx, modulo, funciones, id_)
        encontrados = vistos[clave]
        return None if encontrados is None else [h for h in encontrados if es_hallazgo(h) and h["id"] == id_ and h.get("modo") == "bloqueo"]

    return recontar


def _en_el_archivo_entero(ctx, modulo, funciones, id_):
    agregadas = lineas(ctx["texto"])
    entero = dict(ctx, es_nuevo=True, agregadas=agregadas, hunks=[{"agregadas": agregadas, "quitadas": []}] if agregadas else [])
    try:
        if funciones:
            return calibracion.correr_regla(funciones[id_], entero) if id_ in funciones else []
        return list(modulo.verificar(copy.deepcopy(entero)))
    except (Exception, SystemExit):
        return None


def _edicion_verificable(evento):
    return evento.tipo == "edicion" and evento.herramienta != "MultiEdit"


def _revision_de(ruta):
    r = _git(os.path.dirname(os.path.abspath(ruta)), "rev-parse", "--verify", "--quiet", "HEAD")
    return r.stdout.decode("ascii", errors="replace").strip() if r.returncode == 0 else ""


def _completa(errores):
    tsql = sys.modules.get("odd_ws.tsql")
    return not errores and not (tsql is not None and tsql.callo())


def _medir(evento, config, resultado, completa):
    clave = _clave(evento)
    info = config_loader.clasificar(evento.rutas[0], config)
    if clave is None or info is None:
        return
    base = os.path.join(config["raiz"], *convencion.ULTIMOS_DISPAROS.split("/"))
    archivo = os.path.join(base, clave[0], clave[1], clave_foto(evento.rutas[0]) + ".json")
    revision_previa, previos = disparos.leer_ultimos(archivo)
    if not resultado[1] and not previos:
        disparos.agregar(config["raiz"], disparos.lineas(clave, info[0], info[1], resultado[0], _HOST, [], [], completa)[0])
        return
    revision = _revision_de(evento.rutas[0])
    misma_base = revision == revision_previa
    nuevas, actuales = disparos.lineas(clave, info[0], info[1], resultado[0], _HOST, resultado[1],
                                       previos if misma_base and completa else [], completa)
    disparos.agregar(config["raiz"], nuevas)
    if misma_base and not completa:
        actuales = sorted(set(actuales) | set(previos))
    if misma_base and actuales == previos:
        return
    nueva_sesion = not os.path.isdir(os.path.join(base, clave[0]))
    disparos.guardar_ultimos(archivo, revision, actuales)
    if nueva_sesion:
        _podar(base, clave[0])


def lo_ignora_git(ruta):
    try:
        return _git(os.path.dirname(ruta), "check-ignore", "-q", "--", os.path.basename(ruta)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _verificar_ruta(evento, config):
    ruta, errores, al_fallar = evento.rutas[0], [], _al_fallar(evento, config)
    resultado = verificar_archivo(ruta, config, _LIMITE, errores=errores, desde=CUALQUIER_COMMIT)
    sin_correr = reglas_sin_correr([(_nombre_sin_git(ruta, config), errores)] if errores else [])
    hallazgos = resultado[1] if resultado is not None else []
    if (hallazgos or sin_correr) and lo_ignora_git(ruta):
        return Permitir()
    if resultado is not None:
        completa = _completa(errores)
        _aislada(lambda una: _medir(una, config, resultado, completa), evento, al_fallar)
    _anotar_una_vez(evento, config["raiz"], calibracion.sin_freno(hallazgos) + por_anotar(sin_correr))
    partes, al_writer = [], convencion.es_writer(evento.agente)
    sin_correr = sin_decir(sin_correr, config["raiz"], *(_clave(evento) or (None, DUENO_DE_LOS_AVISOS)))
    if hallazgos:
        partes.append(_salida(*resultado, [error for error in errores if error.startswith(SIN_LA_LINEA_BASE)], al_writer))
    if sin_correr:
        encabezado = REGLAS_SIN_CORRER % ("Ponlo en `limites:` de tu cierre" if al_writer else "Díselo al usuario en una línea")
        partes.append(Contexto("\n".join([encabezado] + lista_sin_correr(sin_correr))))
    return combinar(partes)


def _crudo_de_la_falla(nombre, sesion):
    crudo = {"hook_event_name": nombre}
    if id_valido(sesion):
        crudo["session_id"] = sesion
    return crudo


def _anotar_una_vez(evento, raiz, motivos):
    crudo = _crudo_de_la_falla(NOMBRE_DE_LA_FASE.get(getattr(evento, "fase", None), "SessionStart"), evento.sesion)
    for motivo in motivos:
        fallas.anotar_una_vez("verificar_capa", crudo, RuntimeError(motivo), str(raiz))


def _al_fallar(evento, config):
    crudo = _crudo_de_la_falla(NOMBRE_DE_LA_FASE.get(evento.fase), evento.sesion)
    return lambda falla: fallas.anotar("verificar_capa", crudo, falla, config["raiz"])


def _post_tool_use(evento, config):
    if not _edicion_verificable(evento) or not evento.rutas:
        return Permitir()
    return por_ruta(evento, lambda una: _despues_de_editar_una(una, config), _al_fallar(evento, config))


def _despues_de_editar_una(evento, config):
    al_fallar = _al_fallar(evento, config)
    try:
        revision = _verificar_ruta(evento, config)
    except (Exception, SystemExit) as falla:
        al_fallar(falla)
        motivo = "git no terminó a tiempo" if isinstance(falla, subprocess.TimeoutExpired) else _motivo_corto(motivo_de(falla))
        revision = Contexto(SIN_REVISAR % (_nombre_sin_git(evento.rutas[0], config), motivo))
    return combinar([revision, _aislada(lambda una: _reglas_apagadas(una, config), evento, al_fallar)])


def _reglas_apagadas(evento, config):
    ruta, raiz = evento.rutas[0], config["raiz"]
    editadas = [capa for capa in config["layers"] if os.path.basename(convencion.chequeo(capa)) == os.path.basename(ruta)]
    if not editadas or config_loader.canonica(os.path.join(raiz, convencion.chequeo(editadas[0]))) != config_loader.canonica(ruta):
        return Permitir()
    roto = modulo_roto(editadas[0], config)
    if roto is not None:
        return Contexto(MODULO_ROTO % _motivo_corto(roto))
    import reglas

    apagadas = reglas.dejaron_de_frenar(raiz, config, editadas[0])
    if not apagadas:
        return Permitir()
    return Contexto("\n".join([APAGADAS % editadas[0], *(calibracion.SOLO_AVISA % (id_, aviso["porque"]) for id_, aviso in apagadas.items()),
                               *calibracion.para_que_frenen(apagadas, "termina de editarlo y después ")]))


def _nombre_sin_git(ruta, config):
    dueno = config_loader.repo_de(ruta, config)
    return (porque.relativa(ruta, dueno.arbol) if dueno is not None else None) or os.path.basename(ruta)


def _pausa_de_una(evento, config):
    ruta, raiz = evento.rutas[0], config["raiz"]
    fragmentos = [texto for donde, texto in evento.reemplazos if donde == ruta]
    if not fragmentos or config_loader.modo_del_porque(raiz) == config_loader.PORQUE_APAGADO:
        return Permitir()
    dueno = config_loader.repo_de(ruta, config)
    if dueno is None:
        return Permitir()
    motivo = porque.pausa(raiz, dueno.repo, dueno.arbol, ruta, fragmentos, porque.hasta(_restante(porque.PLAZO)))
    return Preguntar(motivo) if motivo else Permitir()


def _lineas_de_la_skill(ruta):
    with open(ruta, "rb") as f:
        crudo = f.read()
    try:
        return crudo.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        texto = crudo.decode("utf-16" if crudo[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1252", "replace")
        if "\ufffd" in texto and convencion.MARCA_ABRE not in texto and convencion.MARCA_ANTES_ABRE not in texto:
            raise
        return texto.splitlines()


def _bloque_de_la_capa(capa, raiz, rotas=None):
    ruta = os.path.join(raiz, convencion.skill(capa))
    if not os.path.isfile(ruta):
        return None
    dentro, _, estado = convencion.partir_bloque(_lineas_de_la_skill(ruta))
    if estado == "abierto":
        _anotar(rotas, NO_SE_LEE % convencion.skill(capa))
    texto = "\n".join(dentro).strip()
    if estado != "ok" or not texto or convencion.sin_espacios(texto) == convencion.relleno_de_la_plantilla(capa):
        return None
    return texto


def _no_negociables_de_los_paquetes(capa, raiz, capas, rotas):
    textos = []
    for paquete in _activos(raiz, capa, capas, rotas):
        relativa = "%s/%s" % (paquetes.carpeta(paquete.nombre), paquetes.NO_NEGOCIABLES)
        try:
            with open(os.path.join(raiz, relativa), encoding="utf-8-sig") as f:
                texto = f.read().strip()
        except (OSError, ValueError):
            _anotar(rotas, NO_SE_LEE % relativa)
            continue
        if texto:
            textos.append(CITA_DEL_PAQUETE % (paquete.nombre, paquete.etiqueta, paquete.fuente, relativa)
                          + "\n".join("> " + linea if linea.strip() else ">" for linea in texto.split("\n")))
    return textos


def _capas_de(raiz):
    try:
        return config_loader.capas(raiz)
    except Exception:
        return None


def no_negociables(capa, raiz, capas=None, rotas=None):
    capas = _capas_de(raiz) if capas is None else capas
    de_paquetes = _no_negociables_de_los_paquetes(capa, raiz, capas, rotas) if capas is not None else []
    try:
        propio = _bloque_de_la_capa(capa, raiz, rotas)
    except (OSError, ValueError):
        if not de_paquetes:
            raise
        _anotar(rotas, NO_SE_LEE % convencion.skill(capa))
        propio = None
    partes = ([propio] if propio else []) + de_paquetes
    return "\n\n".join(partes) if partes else None


def _clave(evento):
    sesion = evento.sesion
    agente = evento.id_agente or "principal"
    if not (id_valido(sesion) and id_valido(agente)):
        return None
    return sesion, agente


def _marcas_dir(raiz):
    return os.path.join(raiz, convencion.PRIMER_TOQUE)


def _podar(base, actual):
    limite = time.time() - DIAS_PODA * 86400
    try:
        for nombre in os.listdir(base):
            ruta = os.path.join(base, nombre)
            if nombre != actual and os.path.isdir(ruta) and os.path.getmtime(ruta) < limite:
                import shutil

                shutil.rmtree(ruta, ignore_errors=True)
    except OSError:
        pass


def _marcar(raiz, sesion, agente, capa):
    base = _marcas_dir(raiz)
    carpeta = os.path.join(base, sesion)
    marca = os.path.join(carpeta, "%s.%s" % (agente, capa))
    try:
        if not os.path.isdir(carpeta):
            os.makedirs(carpeta, exist_ok=True)
            _podar(base, sesion)
        with open(marca, "x"):
            pass
        return True
    except OSError as falla:
        if not os.path.exists(marca):
            fallas.anotar_una_vez("verificar_capa", {"session_id": sesion}, falla, raiz)
        return False


def sesion_del_host():
    for variable in SESIONES_DEL_HOST:
        sesion = os.environ.get(variable)
        if sesion:
            return sesion
    return None


def primera_vez_en_la_sesion(raiz, aviso, sesion=None, dueno=DUENO_DE_LOS_AVISOS):
    sesion = sesion_del_host() if sesion is None else sesion
    if not id_valido(sesion):
        return True
    if os.path.exists(os.path.join(_marcas_dir(raiz), sesion, "%s.%s" % (dueno, aviso))):
        return False
    _marcar(raiz, sesion, dueno, aviso)
    return True


def skills_del_frontmatter(texto):
    lineas_ = texto.lstrip("﻿").splitlines()
    if not lineas_ or lineas_[0].strip() != "---":
        return None
    try:
        fin = next(i for i in range(1, len(lineas_)) if lineas_[i].strip() == "---")
    except StopIteration:
        return None
    skills, en_skills = [], False
    for linea in lineas_[1:fin]:
        linea = re.sub(r"(^|\s)#.*$", "", linea)
        if re.match(r"skills\s*:", linea):
            resto = linea.split(":", 1)[1].strip()
            en_skills = not resto
            if resto.startswith("[") and resto.endswith("]"):
                skills += [x.strip().strip("'\"") for x in resto[1:-1].split(",") if x.strip()]
            continue
        if en_skills:
            m = re.match(r"\s*-\s+(\S+)\s*$", linea)
            if m:
                skills.append(m.group(1).strip("'\""))
            elif linea.strip() and not linea.startswith((" ", "\t")):
                en_skills = False
    return skills


def _precarga(evento, nombre, raiz):
    tipo = evento.agente
    if not id_valido(tipo) or not getattr(hosts.adaptador(_HOST), "PRECARGA_SKILLS", False):
        return False
    try:
        with open(os.path.join(raiz, convencion.agente(tipo)), encoding="utf-8-sig") as f:
            skills = skills_del_frontmatter(f.read())
    except (OSError, ValueError):
        return False
    return bool(skills) and nombre in skills


def _filas_legibles(raiz, relativa, prefijos, destinos, rotas):
    try:
        with open(os.path.join(raiz, relativa), "rb") as f:
            texto = f.read().decode("utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        _anotar(rotas, NO_SE_LEE % relativa)
        return None
    filas, errores = matriz.cargar_matriz(texto, prefijos, destinos)
    if any(n == 1 for n, _ in errores):
        _anotar(rotas, NO_SE_LEE % relativa)
        return None
    return filas


def _fuentes(capa, raiz, capas, rotas=None):
    prefijos = paquetes._prefijos_de_las_capas(capas)
    propio = next((prefijo for prefijo, suya in prefijos.items() if suya == capa), None)
    filas = _filas_legibles(raiz, convencion.MATRIZ, prefijos, matriz.DESTINOS, rotas)
    fuentes = [Fuente(propio, "", convencion.chequeo(capa), None if filas is None else [fila for fila in filas if fila["capa"] == capa])]
    for paquete in _activos(raiz, capa, capas, rotas):
        carpeta = paquetes.carpeta(paquete.nombre)
        relativa = "%s/%s" % (carpeta, paquetes.MATRIZ)
        fuentes.append(Fuente(paquete.prefijo, ", del paquete %s (%s)," % (paquete.nombre, relativa), "%s/%s" % (carpeta, paquetes.MODULO),
                              _filas_legibles(raiz, relativa, {paquete.prefijo: capa}, matriz.DESTINOS_DE_PAQUETE, rotas)))
    return fuentes


def _chequeos_de(fuente):
    return [fila for fila in fuente.filas or [] if fila["destino"] == "chequeo"]


def tiene_reglas(capa, raiz, capas):
    try:
        return no_negociables(capa, raiz, capas) is not None or any(f.filas is None or _chequeos_de(f) for f in _fuentes(capa, raiz, capas))
    except Exception:
        return True


def _lista_de_chequeos(fuente, raiz):
    corre = os.path.isfile(os.path.join(raiz, fuente.verificador))
    lineas_ = [SE_COMPRUEBAN_SOLAS % fuente.etiqueta if corre else SIN_VERIFICADOR % (fuente.etiqueta, fuente.verificador)]
    return "\n".join(lineas_ + ["- %s%s" % (fila["id"], "" if fuente.etiqueta else ": " + " ".join(fila["resumen"].split())) for fila in _chequeos_de(fuente)])


def _fuera_de_su_lugar(capa, raiz, fuente):
    if not fuente.filas or not os.path.isfile(os.path.join(raiz, fuente.verificador)):
        return []
    try:
        with sin_lo_que_imprimen():
            sueltas = [una for una in matriz.cuadre(raiz, capa=capa).sueltas if una.quien.startswith(fuente.prefijo + "-")]
    except Exception:
        return []
    return [FUERA_DE_SU_LUGAR % " ".join("; ".join(matriz.en_lineas(sueltas)).split())] if sueltas else []


def _tocar(evento, config):
    if not evento.rutas:
        return None
    info = config_loader.clasificar(evento.rutas[0], config)
    clave = _clave(evento) if info else None
    if clave is None:
        return None
    capa, raiz, capas = info[0], config["raiz"], config["layers"]
    sesion, agente = clave
    precargada = _precarga(evento, "capa-%s" % capa, raiz)
    if os.path.exists(os.path.join(_marcas_dir(raiz), sesion, "%s.%s" % (agente, capa))):
        return None
    rotas = []
    if precargada:
        bloque = "\n\n".join(_no_negociables_de_los_paquetes(capa, raiz, capas, rotas)) or None
    else:
        bloque = no_negociables(capa, raiz, capas, rotas)
    fuentes = _fuentes(capa, raiz, capas, rotas)
    _anotar_una_vez(evento, raiz, rotas)
    listas = [_lista_de_chequeos(fuente, raiz) for fuente in fuentes if _chequeos_de(fuente)]
    if (bloque is None and not listas) or not _marcar(raiz, sesion, agente, capa):
        return None
    cuerpo = "\n\n".join(([bloque] if bloque else []) + listas + _fuera_de_su_lugar(capa, raiz, fuentes[0]))
    return capa, cuerpo, bloque is not None


def _texto_primer_toque(capa, raiz, encabezado, bloque, agente):
    partes = [encabezado, bloque]
    writer = "writer-%s" % capa
    if agente != writer and os.path.isfile(os.path.join(raiz, convencion.writer(capa))):
        partes.append("Para más que un ajuste mínimo, delegar en `%s`." % writer)
    return "\n".join(partes)


def _primer_read(evento, config):
    return por_ruta(evento, lambda una: _primer_read_de_una(una, config), _al_fallar(evento, config))


def _primer_read_de_una(evento, config):
    toque = _tocar(evento, config)
    if toque is None:
        return Permitir()
    capa, cuerpo, con_bloque = toque
    encabezado = AL_LEER % (capa, " (salen de %s)" % convencion.skill(capa) if con_bloque else "")
    return Contexto(_texto_primer_toque(capa, config["raiz"], encabezado, cuerpo, evento.agente))


def _pre_tool_use(evento, config):
    if not _edicion_verificable(evento):
        return Permitir()
    al_fallar = _al_fallar(evento, config)
    pausas = {ruta: _aislada(lambda una: _pausa_de_una(una, config), replace(evento, rutas=(ruta,)), al_fallar) for ruta in evento.rutas}
    frenado = any(isinstance(pausa, Preguntar) for pausa in pausas.values())
    return por_ruta(evento, lambda una: _antes_de_editar_una(una, config, pausas, frenado), al_fallar)


def _antes_de_editar_una(evento, config, pausas, frenado):
    pausa_del_porque = pausas.get(evento.rutas[0], Permitir()) if evento.rutas else Permitir()
    primer_toque = _primer_toque_de_una(evento, config, frenado)
    antes = _aislada(lambda una: _antes_del_codigo_de_una(una, config, frenado), evento, _al_fallar(evento, config))
    return combinar([primer_toque, antes, pausa_del_porque])


def _primer_toque_de_una(evento, config, frenado):
    toque = _tocar(evento, config)
    if toque is None:
        return Permitir()
    capa, cuerpo, _ = toque
    encabezado = AL_EDITAR % (capa, evento.herramienta, REINTENTO_FRENADO if frenado else REINTENTO_QUE_PASA)
    return Bloquear(_texto_primer_toque(capa, config["raiz"], encabezado, cuerpo, evento.agente))


def _bloque_antes_del_codigo(raiz):
    ruta = os.path.join(raiz, convencion.CRITERIOS_SKILL)
    if not os.path.isfile(ruta):
        return None
    dentro, _, estado = convencion.partir_bloque(_lineas_de_la_skill(ruta), convencion.MARCA_ANTES_ABRE, convencion.MARCA_ANTES_CIERRA)
    texto = "\n".join(dentro).strip()
    return texto if estado == "ok" and texto else None


def _texto_antes_del_codigo(bloque, herramienta, frenado):
    encabezado = ANTES_DEL_CODIGO % (convencion.CRITERIOS_SKILL, herramienta, REINTENTO_FRENADO if frenado else REINTENTO_QUE_PASA)
    entero = encabezado + "\n" + bloque
    if _medida(entero) <= TOPE_DEL_ANTES_DEL_CODIGO:
        return entero
    corte = CORTE_DEL_ANTES % convencion.CRITERIOS_SKILL
    return encabezado + "\n" + _cortar_en_lineas(bloque, TOPE_DEL_ANTES_DEL_CODIGO - _medida(encabezado + "\n" + corte)) + corte


def _contiene(carpeta, ruta):
    try:
        return os.path.commonpath([ruta, carpeta]) == carpeta
    except ValueError:
        return False


def _de_la_instancia(ruta, arbol, raiz):
    archivo, arbol, raiz = (config_loader.canonica(r) for r in (ruta, arbol, raiz))
    return _contiene(raiz, archivo) and _contiene(arbol, raiz)


def _antes_del_codigo_de_una(evento, config, frenado):
    clave = _clave(evento) if evento.rutas else None
    if clave is None:
        return Permitir()
    ruta, raiz = evento.rutas[0], config["raiz"]
    if config_loader.clasificar(ruta, config) is None:
        dueno = config_loader.repo_de(ruta, config)
        if dueno is None or _de_la_instancia(ruta, dueno.arbol, raiz):
            return Permitir()
    sesion, agente = clave
    if os.path.exists(os.path.join(_marcas_dir(raiz), sesion, "%s.%s" % (agente, convencion.ANTES_DEL_CODIGO))):
        return Permitir()
    bloque = None if _precarga(evento, "criterios", raiz) else _bloque_antes_del_codigo(raiz)
    if bloque is None or not _marcar(raiz, sesion, agente, convencion.ANTES_DEL_CODIGO):
        return Permitir()
    return Bloquear(_texto_antes_del_codigo(bloque, evento.herramienta, frenado))


def _sin_bordes(lineas):
    desde, hasta = 0, len(lineas)
    while desde < hasta and not lineas[desde].strip():
        desde += 1
    while hasta > desde and not lineas[hasta - 1].strip():
        hasta -= 1
    return lineas[desde:hasta]


def _secciones(texto):
    cabecera, secciones, cerca = [], [], None
    actual = cabecera
    for linea in texto.split("\n"):
        marca = linea.lstrip()[:3]
        if marca in CERCAS:
            cerca = None if cerca == marca else cerca or marca
        elif cerca is None and linea.startswith("## "):
            actual = []
            secciones.append((linea[3:].strip(), actual))
            continue
        actual.append(linea)
    return cabecera, secciones


def _entradas(lineas):
    entradas, abierta = [], False
    for linea in lineas:
        if linea.startswith("- "):
            entradas.append([linea])
            abierta = True
        elif abierta and (not linea.strip() or linea[:1] in (" ", "\t")):
            entradas[-1].append(linea)
        else:
            abierta = False
    return ["\n".join(_sin_bordes(entrada)) for entrada in entradas]


def _cabecera(lineas):
    juntas = []
    for linea in lineas:
        if not linea.startswith(">") and (linea.strip() or (juntas and juntas[-1].strip())):
            juntas.append(linea)
    return "\n".join(_sin_bordes(juntas))


def _partes_del_resumen(texto):
    cabecera, secciones = _secciones(texto)
    partes = [(None, _cabecera(cabecera))]
    for titulo, lineas in secciones:
        if titulo in SECCIONES_DEL_RESUMEN:
            cuerpo = "\n".join(_sin_bordes(lineas))
        elif titulo == BITACORA:
            entradas = _entradas(lineas)
            if not entradas:
                continue
            ultimas = entradas[-ENTRADAS_DE_LA_BITACORA:]
            cuerpo = "\n".join(ultimas)
            if len(ultimas) < len(entradas):
                cuerpo = "Las últimas %d de %d entradas.\n\n%s" % (len(ultimas), len(entradas), cuerpo)
        else:
            continue
        partes.append((titulo, "## %s\n\n%s" % (titulo, cuerpo) if cuerpo else "## " + titulo))
    return [(titulo, parte) for titulo, parte in partes if parte]


def _medida(texto):
    return len(texto.encode("utf-8", "replace"))


def _cortar_en_lineas(texto, tope):
    lineas, usado = [], 0
    for linea in texto.split("\n"):
        costo = _medida(linea) + (1 if lineas else 0)
        if usado + costo > tope:
            break
        lineas.append(linea)
        usado += costo
    if lineas:
        return "\n".join(lineas).rstrip()
    return texto.encode("utf-8", "replace")[:max(tope, 0)].decode("utf-8", "ignore").rstrip()


def _nombre_afuera(titulo, cortada):
    nombre = "la cabecera" if titulo is None else titulo
    return "el final de " + nombre if cortada else nombre


def _enumerar(nombres):
    return nombres[0] if len(nombres) == 1 else "%s y %s" % (", ".join(nombres[:-1]), nombres[-1])


def _cierre_recortado(afuera, destino):
    return (RECORTE_DEL_RESUMEN % _enumerar(afuera) if afuera else "") + CIERRE_DEL_RESUMEN + destino


def _resumen_recortado(partes, destino, depurar, tope):
    peor = [_nombre_afuera(titulo, titulo in SE_CORTAN) for titulo in ORDEN_DEL_RECORTE]
    cola, enlaces = SEPARADOR + depurar if depurar else "", []
    reserva = _medida(SEPARADOR + _cierre_recortado(peor, destino) + cola)
    if depurar and reserva > tope:
        cola, enlaces = "", [ENLACES_AFUERA % destino]
        reserva = _medida(SEPARADOR + _cierre_recortado(peor + enlaces, destino))
    libre = tope - reserva
    elegidas, afuera, lleno = [], {}, False
    for titulo, parte in [(titulo, parte) for clave in ORDEN_DEL_RECORTE for titulo, parte in partes if titulo == clave]:
        costo = _medida(parte) + (len(SEPARADOR) if elegidas else 0)
        if not lleno and costo <= libre:
            elegidas.append(parte)
            libre -= costo
            continue
        cortada = False
        if not lleno and titulo in SE_CORTAN:
            recorte = _cortar_en_lineas(parte, libre - (len(SEPARADOR) if elegidas else 0) - _medida(MARCA_DEL_CORTE))
            if recorte:
                elegidas.append(recorte + MARCA_DEL_CORTE)
                cortada = True
            lleno = True
        afuera.setdefault(titulo, _nombre_afuera(titulo, cortada))
    resumen = SEPARADOR.join(elegidas)
    return (resumen + SEPARADOR if resumen else "") + _cierre_recortado(list(afuera.values()) + enlaces, destino) + cola


def _recortar(texto):
    return texto if len(texto) <= TOPE_DEL_ENLACE else texto[:TOPE_DEL_ENLACE] + "..."


def _enlaces_a_depurar(texto, carpeta, destino):
    hallados = []
    try:
        for revisado in enlaces.revisar(texto, carpeta):
            if revisado.motivo is not None:
                hallados.append(revisado)
            if _sin_tiempo():
                break
    except Exception:
        return None
    if not hallados:
        return None
    lineas = [ENLACES_A_DEPURAR]
    lineas += ["- %s: %s -> %s" % (r.motivo, _recortar(r.texto), _recortar(r.destino)) for r in hallados[:TOPE_DE_ENLACES]]
    if len(hallados) > TOPE_DE_ENLACES:
        lineas.append("- y %d más" % (len(hallados) - TOPE_DE_ENLACES))
    lineas.append(LISTA_DE_ENLACES % destino)
    return "\n".join(lineas)


def _en_la_raiz(evento, raiz):
    return bool(evento.cwd) and config_loader.canonica(evento.cwd) == config_loader.canonica(raiz)


def _ticket_a_guardar(evento, raiz, guardado, de_la_instancia):
    if not (evento.origen in ORIGENES_QUE_GUARDAN and (guardado is None or evento.origen == "startup")):
        return None
    if _en_la_raiz(evento, raiz):
        return de_la_instancia if de_la_instancia is not None and sesiones.documento_del_ticket(raiz, de_la_instancia) else sesiones.NINGUNO
    return sesiones.ticket_de_la_carpeta(raiz, evento.cwd)


def _ticket_de_la_sesion(evento, raiz, de_la_instancia):
    sesion = evento.sesion
    if not id_valido(sesion):
        return None
    guardado = sesiones.ticket_propio(raiz, sesion)
    nuevo = _ticket_a_guardar(evento, raiz, guardado, de_la_instancia)
    if nuevo is None:
        if guardado is not None:
            sesiones.tocar(raiz, sesion)
        return guardado
    try:
        if sesiones.guardar_ticket(raiz, sesion, nuevo):
            _podar(os.path.join(raiz, convencion.ESTADO_SESIONES), sesion)
    except OSError:
        pass
    return nuevo


def _ticket_activo(evento, config, tope, de_la_instancia, propio):
    raiz = config["raiz"]
    if not _en_la_raiz(evento, raiz):
        return None
    marca = de_la_instancia if de_la_instancia is not None and sesiones.documento_del_ticket(raiz, de_la_instancia) else None
    relativa = marca if propio is None else propio
    ruta = None if relativa is None else sesiones.documento_del_ticket(raiz, relativa)
    if ruta is None:
        return None if propio is None or marca is None else Contexto(SIN_TICKET_DE_LA_SESION % (MARCA_CAMBIADA % marca))
    if propio is None or propio == de_la_instancia:
        encabezado = TICKET_DE_LA_INSTANCIA % relativa
    else:
        encabezado = TICKET_DE_LA_SESION % (relativa, MARCA_QUITADA if marca is None else MARCA_CAMBIADA % marca)
    try:
        with open(ruta, encoding="utf-8", errors="replace") as archivo:
            texto = archivo.read()
    except OSError:
        return None
    destino = relativa + "/CLAUDE.md"
    partes = _partes_del_resumen(texto)
    resumen = SEPARADOR.join(parte for _, parte in partes)
    resumen = (resumen + SEPARADOR if resumen else "") + CIERRE_DEL_RESUMEN + destino
    depurar = _enlaces_a_depurar(texto, os.path.dirname(ruta), destino)
    if depurar:
        resumen += SEPARADOR + depurar
    host = NOMBRE_DEL_HOST.get(_HOST, _HOST)
    entero = RESUMEN_DEL_TICKET % (encabezado, host, destino, resumen)
    if _medida(entero) <= tope:
        return Contexto(entero)
    libre = tope - _medida(RESUMEN_DEL_TICKET % (encabezado, host, destino, ""))
    recortado = RESUMEN_DEL_TICKET % (encabezado, host, destino, _resumen_recortado(partes, destino, depurar, libre))
    if _medida(recortado) <= tope:
        return Contexto(recortado)
    return Contexto(SIN_LUGAR_PARA_EL_TICKET % (encabezado, destino))


def _entregas_pendientes(evento, config):
    if evento.origen not in ORIGENES_DEL_AVISO:
        return None
    try:
        return entregas.aviso_de_inicio(config, porque.hasta(_restante(entregas.PLAZO_DEL_INICIO)), evento.sesion)
    except Exception:
        return None


def _plantillas_cambiadas(evento, config):
    try:
        return plantillas_instancia.aviso_de_inicio(config["raiz"], raiz_del_plugin.vigente())
    except Exception as falla:
        fallas.anotar("verificar_capa", _crudo_de_la_falla("SessionStart", evento.sesion), falla, config["raiz"])
        return "Corre /odd-ws:doctor para ver si falta algo."


def _session_start(evento, config, registro=()):
    sesion = evento.sesion
    if evento.origen in ("compact", "clear") and id_valido(sesion):
        carpeta = os.path.join(_marcas_dir(config["raiz"]), sesion)
        if os.path.isdir(carpeta):
            for nombre in os.listdir(carpeta):
                if nombre.startswith("principal."):
                    try:
                        os.remove(os.path.join(carpeta, nombre))
                    except OSError:
                        pass
    de_la_instancia = sesiones.marca_de_la_instancia(config["raiz"])
    propio = _ticket_de_la_sesion(evento, config["raiz"], de_la_instancia)
    aviso = raiz_del_plugin.seguir_al_vigente(config["raiz"])
    if aviso:
        aviso = " ".join(filter(None, (aviso, _plantillas_cambiadas(evento, config))))
    a_la_persona = hasattr(hosts.adaptador(_HOST), "con_aviso")
    anotadas = None if a_la_persona else (fallas.aviso_sin_marcar if evento.id_agente else fallas.aviso_de_inicio)(config["raiz"], evento.sesion)
    pendientes = _entregas_pendientes(evento, config)
    avisos = [texto for texto in (*registro, aviso, anotadas, pendientes) if texto]
    libre = TOPE_DEL_INICIO - (_medida(SEPARADOR.join(avisos) + SEPARADOR) if avisos else 0)
    ticket = _ticket_activo(evento, config, libre, de_la_instancia, propio)
    partes = avisos + ([ticket.texto] if ticket else [])
    return Contexto(_dentro_del_tope(SEPARADOR.join(partes))) if partes else Permitir()


def _dentro_del_tope(texto):
    if _medida(texto) <= TOPE_DEL_INICIO:
        return texto
    return _cortar_en_lineas(texto, TOPE_DEL_INICIO - _medida(CORTE_DEL_INICIO)) + CORTE_DEL_INICIO


def _post_tool_use_o_read(evento, config):
    if evento.tipo == "lectura":
        return _primer_read(evento, config)
    return _post_tool_use(evento, config)


def _aviso_de_config_rota(evento, raiz, razon):
    _anotar_una_vez(evento, raiz, [razon])
    if isinstance(evento, Herramienta) and evento.fase == "post" and evento.tipo == "edicion":
        primera = primera_vez_en_la_sesion(str(raiz), "config-rota", *(_clave(evento) or (None, DUENO_DE_LOS_AVISOS)))
        return Contexto(CONFIG_ROTA_A_MITAD % (raiz, _motivo_corto(razon))) if primera else Permitir()
    if not isinstance(evento, InicioSesion) or evento.origen not in ORIGENES_DEL_AVISO:
        return Permitir()
    return Contexto(AVISO_CON_LA_CONFIG_ROTA_AQUI % _motivo_corto(razon))


def _motivo_corto(razon):
    motivo = " ".join(str(razon).split())
    return motivo[:TOPE_DEL_MOTIVO] + "..." if len(motivo) > TOPE_DEL_MOTIVO else motivo


def _aviso_de_que_falta(estado):
    import hashlib

    aviso = AVISO_QUE_FALTA % hashlib.sha1(estado.razon.encode("utf-8", "replace")).hexdigest()
    nuevo = primera_vez_en_la_sesion(estado.raiz, aviso, DE_TODAS_LAS_SESIONES)
    return (FALTA_UN_REPO if nuevo else YA_SE_DIJO_QUE_FALTA) % _motivo_corto(estado.razon)


def _aviso_del_guard(evento, raiz):
    if evento.origen not in ORIGENES_DEL_AVISO:
        return None
    if config_loader.hook_apagado(raiz, "guard_comandos"):
        return GUARD_APAGADO if primera_vez_en_la_sesion(raiz, "guard-apagado", DE_TODAS_LAS_SESIONES) else None
    with contextlib.suppress(OSError):
        os.remove(os.path.join(_marcas_dir(raiz), DE_TODAS_LAS_SESIONES, "%s.guard-apagado" % DUENO_DE_LOS_AVISOS))
    return None


def _aviso_del_registro(evento, busqueda):
    if busqueda is None or not isinstance(evento, InicioSesion) or evento.origen not in ORIGENES_DEL_AVISO:
        return None
    try:
        texto = config_loader.aviso_del_registro(os.environ, evento.cwd or os.getcwd())
    except Exception:
        return None
    return None if texto is None else AVISO_DEL_REGISTRO % " ".join(texto.split())


def _aviso_sin_aceptar(evento, busqueda):
    if busqueda.sin_aceptar is None or evento.origen not in ORIGENES_DEL_AVISO:
        return None
    rota = config_loader.lista_rota(os.environ)
    if rota is not None and busqueda.raiz is None:
        return AVISO_LISTA_ROTA % rota
    return AVISO_SIN_ACEPTAR % busqueda.sin_aceptar + (VALEN_LAS_DE % busqueda.raiz if busqueda.raiz is not None else "")


def _aviso_sin_instancia(evento, busqueda):
    if busqueda is not None and isinstance(evento, Herramienta) and config_loader.con_la_config_rota(busqueda) is not None:
        return _aviso_de_config_rota(evento, busqueda.candidata, busqueda.motivo.removeprefix(config_loader.CONFIG_ROTA % ""))
    if busqueda is None or not isinstance(evento, InicioSesion) or evento.origen not in ORIGENES_DEL_AVISO:
        return Permitir()
    textos = [texto for texto in (_aviso_sin_aceptar(evento, busqueda),) if texto]
    if busqueda.candidata is not None:
        aviso = AVISO_SIN_CONFIRMAR if config_loader.con_la_config_rota(busqueda) is None else AVISO_CON_LA_CONFIG_ROTA
        aviso, arreglo = (AVISO_SE_MOVIO, (calibracion.interprete(), BOOTSTRAP)) if busqueda.motivo == config_loader.NO_ES_INSTANCIA else (aviso, ())
        textos.append(aviso % (busqueda.candidata, _motivo_corto(busqueda.motivo), *arreglo))
    movido = config_loader.repo_que_se_movio(os.environ, evento.cwd or os.getcwd())
    if movido:
        clave, reglas = movido
        como, donde = (SUS_REGLAS_SIGUEN, reglas) if os.path.isfile(os.path.join(reglas, config_loader.NOMBRE)) else SUS_REGLAS_TAMBIEN
        textos.append(AVISO_SE_MOVIO_EL_REPO % (clave, como % reglas, calibracion.interprete(), BOOTSTRAP, donde))
    textos += [texto for texto in (_aviso_del_registro(evento, busqueda),) if texto]
    return Contexto(SEPARADOR.join(textos)) if textos else Permitir()


def _lineas_de_la_busqueda(evento, busqueda, raiz):
    if busqueda is None:
        return ()
    if not busqueda.por_registro:
        return (_aviso_sin_aceptar(evento, busqueda),)
    perfil = config_loader.CONTROLES if config_loader.es_controles(raiz) else config_loader.COMPLETO
    return (LINEA_DEL_REGISTRO % (raiz, perfil), _aviso_sin_aceptar(evento, busqueda), _aviso_del_registro(evento, busqueda))


def _manejador(evento):
    if isinstance(evento, InicioSesion):
        return _session_start
    if isinstance(evento, Herramienta):
        return _post_tool_use_o_read if evento.fase == "post" else _pre_tool_use
    return None


def decidir(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    global _LIMITE, _HOST
    _HOST = host
    try:
        manejador = _manejador(evento)
        if manejador is None:
            return Permitir()
        _LIMITE = time.monotonic() + plazo
        busqueda = None
        if raiz is None:
            busqueda = buscar_instancia(os.environ, evento.cwd or os.getcwd())
            raiz = busqueda.raiz
        if raiz is None:
            return _aviso_sin_instancia(evento, busqueda)
        estado = config_loader.estado(raiz)
        if config_loader.hook_apagado(estado.raiz, "verificar_capa"):
            return Permitir()
        if estado.tipo == "rota":
            return _aviso_de_config_rota(evento, estado.raiz, estado.razon)
        if estado.tipo != "ok":
            return Permitir()
        if manejador is _session_start:
            falta = _aviso_de_que_falta(estado) if estado.razon else None
            return _session_start(evento, estado.config, (*_lineas_de_la_busqueda(evento, busqueda, estado.raiz), falta, _aviso_del_guard(evento, estado.raiz)))
        return manejador(evento, estado.config)
    finally:
        _LIMITE = None
        _HOST = HOST_POR_DEFECTO


def correr(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    try:
        return hosts.atender(host, evento, lambda leido: decidir(leido, raiz, plazo, host))
    except (Exception, SystemExit) as error:
        fallas.anotar("verificar_capa", evento, error, raiz)
        return SILENCIO


def main():
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(crudo, plazo=plazo, host=host), hook="verificar_capa")


if __name__ == "__main__":
    sys.exit(main())
