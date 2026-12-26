import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from odd_ws.comun import entorno_git, lineas
from odd_ws.rutas import programa

RUTA_HELPER = Path(__file__).resolve().with_name("scriptdom.ps1")
TOPE_HELPER = 20
MIN_HELPER = 1.0

SIN_TIEMPO = "sin_tiempo"
SIN_HELPER = "sin_helper"
_VENCIDO = "vencido"

RE_FIN_SENTENCIA = re.compile(
    r"\n[ \t\r]*(?:END|SET|IF|DECLARE|RAISERROR|THROW|SELECT|INSERT|UPDATE|EXEC|EXECUTE|RETURN|WHILE|BEGIN)\b", re.I)

BOM = b"\xef\xbb\xbf"
FINES = ("crlf", "lf")

TIPOS_DINERO = re.compile(r"\b(?:DECIMAL|NUMERIC|MONEY|SMALLMONEY)\b", re.I)
_DDL = re.compile(
    r"\b(?:ALTER|CREATE|DROP)\s+TABLE\s+(?![#@])|\b(?:ADD|DROP)\s+COLUMN\b|\bsp_rename\b|"
    r"\bCREATE\s+(?:UNIQUE\s+)?(?:NONCLUSTERED\s+|CLUSTERED\s+)?INDEX\b", re.I)
_DML = re.compile(r"\b(?:INSERT\s+INTO|UPDATE\s+\S+\s+SET|DELETE\s+FROM|MERGE\s+)", re.I)
_OBJETO = re.compile(
    r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?(?:PROC(?:EDURE)?|FUNCTION|VIEW|TRIGGER)\s+"
    r"(?:\[?\w+\]?\s*\.\s*)?\[?(\w+)\]?", re.I)
_PROC = re.compile(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\s+(?:\[?\w+\]?\s*\.\s*)?\[?(\w+)\]?", re.I)
_RESERVADAS_JSON = frozenset(("begin", "set", "declare", "select", "with", "return", "if", "exec", "execute", "insert",
                              "update", "delete"))
_ERE_DEF = ("(CREATE|ALTER)[[:space:]]+(OR[[:space:]]+ALTER[[:space:]]+)?(PROC|PROCEDURE|FUNCTION|VIEW|TRIGGER)"
            "[[:space:]]+(\\[?[A-Za-z0-9_]+\\]?[[:space:]]*\\.[[:space:]]*)?\\[?%s\\]?([^A-Za-z0-9_]|$)")
_OBJETO_DE_OTROS = re.compile(
    r"\b(?:CREATE|ALTER)\s+(?:[\w=`\"@%.]+\s+){0,12}?(?:PROC(?:EDURE)?|FUNCTION|VIEW|TRIGGER)\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?:[\[`\"]?\w+[\]`\"]?\s*\.\s*)?[\[`\"]?(\w+)[\]`\"]?", re.I)
_ERE_DEF_DE_OTROS = ("(CREATE|ALTER)[[:space:]]+((OR|ALTER|REPLACE|MATERIALIZED|TEMP|TEMPORARY|RECURSIVE|CONSTRAINT|EDITIONABLE|NONEDITIONABLE|SQL|SECURITY|"
                     "DEFINER|INVOKER|[A-Za-z]+[[:space:]]*=[[:space:]]*[^[:space:]]+)[[:space:]]+)*(PROC|PROCEDURE|FUNCTION|VIEW|TRIGGER)[[:space:]]+"
                     "(IF[[:space:]]+NOT[[:space:]]+EXISTS[[:space:]]+)?([[`\"]?[A-Za-z0-9_]+[]`\"]?[[:space:]]*\\.[[:space:]]*)?"
                     "[[`\"]?%s[]`\"]?([^A-Za-z0-9_]|$)")

_CACHE = {}
_CALLADOS = set()
_ESTADO = {"roto": False}


def depurar(texto, literales=False):
    salida = list(texto)
    n, i, profundidad = len(texto), 0, 0
    while i < n:
        c = texto[i]
        if profundidad:
            if texto.startswith("*/", i):
                profundidad -= 1
                salida[i] = salida[i + 1] = " "
                i += 2
                continue
            if texto.startswith("/*", i):
                profundidad += 1
                salida[i] = salida[i + 1] = " "
                i += 2
                continue
            if c not in "\r\n":
                salida[i] = " "
            i += 1
        elif texto.startswith("--", i):
            while i < n and texto[i] not in "\r\n":
                salida[i] = " "
                i += 1
        elif texto.startswith("/*", i):
            profundidad = 1
            salida[i] = salida[i + 1] = " "
            i += 2
        elif c == "'":
            i += 1
            while i < n:
                if texto[i] == "'":
                    if i + 1 < n and texto[i + 1] == "'":
                        if literales:
                            salida[i] = salida[i + 1] = " "
                        i += 2
                        continue
                    break
                if literales and texto[i] not in "\r\n":
                    salida[i] = " "
                i += 1
            i += 1
        else:
            i += 1
    return "".join(salida)


def linea_de(texto, pos):
    return texto.count("\n", 0, pos) + 1


def bloques_catch(depurado):
    bloques, pila = [], []
    for m in re.finditer(r"\b(BEGIN\s+CATCH|END\s+CATCH)\b", depurado, re.I):
        if m.group(1).split()[0].upper() == "BEGIN":
            pila.append(m.start())
        elif pila:
            ini = pila.pop()
            bloques.append((ini, m.end(), linea_de(depurado, ini), linea_de(depurado, m.end())))
    for ini in pila:
        bloques.append((ini, len(depurado), linea_de(depurado, ini), linea_de(depurado, len(depurado))))
    return sorted(bloques)


def argumentos(texto, inicio):
    fin, profundidad, i, n = len(texto), 0, inicio, len(texto)
    while i < n:
        c = texto[i]
        if c == "(":
            profundidad += 1
        elif c == ")":
            profundidad -= 1
        elif c == ";" and profundidad <= 0:
            fin = i
            break
        elif c == "\n" and profundidad <= 0:
            if RE_FIN_SENTENCIA.match(texto, i):
                fin = i
                break
        i += 1
    args, actual, profundidad = [], [], 0
    for c in texto[inicio:fin]:
        if c == "(":
            profundidad += 1
        elif c == ")":
            profundidad -= 1
        if c == "," and profundidad == 0:
            args.append("".join(actual).strip())
            actual = []
        else:
            actual.append(c)
    resto = "".join(actual).strip()
    if resto or args:
        args.append(resto)
    return args


def limpiar_cache():
    _CACHE.clear()
    _CALLADOS.clear()
    _ESTADO["roto"] = False


def _huella(ctx):
    return (ctx["ruta"], hashlib.sha1(ctx["bytes"]).hexdigest())


def _entrada_valida(entrada):
    return entrada if isinstance(entrada, dict) and "error" not in entrada else None


def _comando(ps, lista, salida):
    return [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(RUTA_HELPER), "-Lista", lista, "-Salida", salida]


def estado_del_helper(timeout=TOPE_HELPER):
    if not RUTA_HELPER.exists():
        return "falta %s junto a tsql.py" % RUTA_HELPER.name
    ps = programa("powershell.exe")
    if not ps:
        return "no hay Windows PowerShell (powershell.exe), y ScriptDom corre con él"
    tmp = None
    try:
        tmp = tempfile.mkdtemp(prefix="tsql-scriptdom-")
        sql, lista, salida = (os.path.join(tmp, nombre) for nombre in ("sonda.sql", "lista.txt", "salida.json"))
        with open(sql, "wb") as f:
            f.write(b"SELECT 1;\n")
        with open(lista, "wb") as f:
            f.write(sql.encode("utf-8"))
        r = subprocess.run(_comando(ps, lista, salida), capture_output=True, timeout=timeout, env=entorno_git())
        if not os.path.exists(salida):
            return "el helper salió con %d y sin resultado" % r.returncode
        with open(salida, "rb") as f:
            datos = json.loads(f.read().decode("utf-8"))
        if r.returncode == 0 and datos.get("ok"):
            return None
        return "%s: %s" % (datos.get("error") or "el helper falló", datos.get("detalle") or "sin detalle")
    except subprocess.TimeoutExpired:
        return "el helper no respondió en %d s" % timeout
    except OSError as exc:
        return "el helper no arrancó: %s" % exc
    except (subprocess.SubprocessError, ValueError, AttributeError) as exc:
        return "el helper devolvió algo que no se lee: %s" % exc
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def _correr_helper(rutas, timeout):
    if _ESTADO["roto"] or not RUTA_HELPER.exists() or not rutas:
        return None, SIN_HELPER
    if timeout < MIN_HELPER:
        return None, SIN_TIEMPO
    ps = programa("powershell.exe")
    if not ps:
        return None, SIN_HELPER
    tmp = tempfile.mkdtemp(prefix="tsql-scriptdom-")
    try:
        lista, salida = os.path.join(tmp, "lista.txt"), os.path.join(tmp, "salida.json")
        with open(lista, "wb") as f:
            f.write("\n".join(rutas).encode("utf-8"))
        r = subprocess.run(_comando(ps, lista, salida), capture_output=True, timeout=timeout, env=entorno_git())
        if r.returncode != 0 or not os.path.exists(salida):
            _ESTADO["roto"] = True
            return None, SIN_HELPER
        with open(salida, "rb") as f:
            datos = json.loads(f.read().decode("utf-8"))
        if not datos.get("ok"):
            _ESTADO["roto"] = True
            return None, SIN_HELPER
        return {a["ruta"]: a for a in datos["archivos"]}, None
    except subprocess.TimeoutExpired:
        return None, _VENCIDO
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, AttributeError, TypeError):
        _ESTADO["roto"] = True
        return None, SIN_HELPER
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _resultado(entrada):
    analisis = _entrada_valida(entrada)
    return (analisis, None) if analisis is not None else (None, SIN_HELPER)


def analizar(ctx):
    analisis, motivo = _analizar(ctx)
    if motivo is not None:
        _CALLADOS.add(motivo)
    return analisis, motivo


def callo():
    return bool(_CALLADOS)


def _analizar(ctx):
    clave = _huella(ctx)
    if clave in _CACHE:
        return _CACHE[clave]
    timeout = TOPE_HELPER
    if ctx.get("limite") is not None:
        timeout = min(TOPE_HELPER, ctx["limite"] - time.monotonic())
    res, motivo = _correr_helper([ctx["ruta"]], timeout)
    if motivo == _VENCIDO:
        _CACHE[clave] = (None, SIN_TIEMPO)
        return _CACHE[clave]
    if motivo is not None:
        return None, motivo
    _CACHE[clave] = _resultado(res.get(ctx["ruta"]))
    return _CACHE[clave]


def precalcular(ctxs):
    pendientes = {}
    for ctx in ctxs:
        clave = _huella(ctx)
        if clave not in _CACHE:
            pendientes.setdefault(clave, ctx)
    if not pendientes:
        return
    res, motivo = _correr_helper([c["ruta"] for c in pendientes.values()], min(900, 30 + 2 * len(pendientes)))
    if motivo == _VENCIDO:
        for clave in pendientes:
            _CACHE[clave] = (None, SIN_TIEMPO)
        return
    if motivo is not None:
        return
    for clave, ctx in pendientes.items():
        _CACHE[clave] = _resultado(res.get(ctx["ruta"]))


def _agregadas(ctx):
    return {n for n, _ in ctx["agregadas"]}


def sql_dinamico(ctx):
    analisis, _ = analizar(ctx)
    if not analisis:
        return []
    agregadas, texto_por_linea = _agregadas(ctx), dict(lineas(ctx["texto"]))
    res = []
    for d in analisis.get("dinamico", []):
        n = d.get("linea")
        if n in agregadas and n in texto_por_linea:
            res.append((n, texto_por_linea[n].strip()))
    return res


def comentarios_agregados(ctx):
    analisis, _ = analizar(ctx)
    if not analisis:
        return []
    agregadas, texto_por_linea = _agregadas(ctx), dict(lineas(ctx["texto"]))
    res = []
    for c in analisis.get("comentarios", []):
        ini, fin = c.get("linea"), c.get("linea_fin", c.get("linea"))
        dentro = [n for n in range(ini, fin + 1) if n in agregadas]
        if not dentro:
            continue
        n = dentro[0]
        if ini == fin:
            fragmento = c["texto"].strip()
        elif n in texto_por_linea:
            fragmento = texto_por_linea[n].strip()
        else:
            fragmento = c["texto"].strip().split("\n")[0].strip()
        res.append((n, fragmento))
    return res


def problemas_de_bytes(datos, bom=False, fin="crlf"):
    if fin not in FINES:
        raise ValueError("fin debe ser uno de %s, no %r" % (", ".join(FINES), fin))
    problemas = []
    tiene_bom = datos.startswith(BOM)
    if tiene_bom and not bom:
        problemas.append("tiene BOM")
    if bom and not tiene_bom:
        problemas.append("no tiene BOM")
    if fin == "crlf":
        resto = datos.replace(b"\r\n", b"")
        fin_incorrecto = b"\n" in resto or b"\r" in resto
    else:
        fin_incorrecto = b"\r" in datos
    if fin_incorrecto:
        problemas.append("tiene finales de línea que no son %s" % fin.upper())
    try:
        datos.decode("utf-8")
    except UnicodeDecodeError:
        problemas.append("no es UTF-8 válido")
    return problemas


def es_migracion(agregadas, actual):
    if _DDL.search(agregadas or ""):
        return True
    return bool(_DML.search(agregadas or "")) and not _OBJETO.search(actual or agregadas or "")


def _partir_comas(texto):
    piezas, actual, nivel, comilla = [], [], 0, False
    for c in texto:
        if c == "'":
            comilla = not comilla
        elif not comilla and c == "(":
            nivel += 1
        elif not comilla and c == ")":
            nivel -= 1
        if c == "," and nivel == 0 and not comilla:
            piezas.append("".join(actual))
            actual = []
        else:
            actual.append(c)
    piezas.append("".join(actual))
    return piezas


def _normalizar_tipo(resto):
    resto = re.sub(r"\s+", " ", resto.strip().lower())
    resto = re.sub(r"\s*([=(),])\s*", r"\1", resto)
    return re.sub(r"\boutput\b", "out", resto)


def parametros_de_sp(texto):
    limpio = depurar(texto)
    resultado = {}
    for encontrado in _PROC.finditer(limpio):
        resto = limpio[encontrado.end():]
        fin = re.search(r"(?im)^[ \t]*AS\b", resto)
        if fin is None:
            fin = next((x for x in re.finditer(r"(?i)\bAS\b", resto)
                        if not resto[:x.start()].rstrip().lower().endswith("execute")), None)
        cabecera = resto[:fin.start()] if fin else resto[:400]
        cabecera = re.sub(r"(?is)\bWITH\b.*$", "", cabecera).strip()
        if cabecera.startswith("(") and cabecera.endswith(")"):
            cabecera = cabecera[1:-1]
        parametros = {}
        for pieza in _partir_comas(cabecera):
            p = re.match(r"\s*@(\w+)\s+(.*?)\s*$", pieza, re.S)
            if p:
                parametros["@" + p.group(1).lower()] = ("@" + p.group(1), _normalizar_tipo(p.group(2)))
        resultado[encontrado.group(1).lower()] = (encontrado.group(1), parametros)
    return resultado


def json_de_sp(texto):
    limpio = depurar(texto)
    if not re.search(r"FOR\s+JSON|OPENJSON", limpio, re.I):
        return set()
    salida = {"path:" + p for p in re.findall(r"'(\$[^']*)'", limpio)}
    if re.search(r"FOR\s+JSON", limpio, re.I):
        for alias in re.findall(r"\bAS\s+(\[[^\]]+\]|[A-Za-z_]\w*)", limpio, re.I):
            alias = alias.strip("[]")
            if alias.lower() not in _RESERVADAS_JSON:
                salida.add("alias:" + alias)
    return salida


def _diferencia(nombre, antes, despues):
    partes = ["+%s" % x for x in sorted(despues - antes)] + ["-%s" % x for x in sorted(antes - despues)]
    return "%s: %s" % (nombre, "; ".join(partes)) if partes else None


def cambios_de_contrato(base, actual):
    if base is None:
        return []
    antes = parametros_de_sp(base)
    if actual is None:
        return ["eliminado el SP %s: su contrato desaparece" % antes[clave][0] for clave in sorted(antes)]
    despues = parametros_de_sp(actual)
    hallazgos = []
    for clave in sorted(set(antes) & set(despues)):
        (nombre, a), (_, d) = antes[clave], despues[clave]
        partes = ["+%s %s" % (d[p][0], d[p][1]) for p in sorted(set(d) - set(a))]
        partes += ["-%s %s" % (a[p][0], a[p][1]) for p in sorted(set(a) - set(d))]
        partes += ["~%s: %s -> %s" % (d[p][0], a[p][1], d[p][1]) for p in sorted(set(a) & set(d)) if a[p][1] != d[p][1]]
        if partes:
            hallazgos.append("firma %s: %s" % (nombre, "; ".join(partes)))
    for clave in sorted(set(antes) - set(despues)):
        hallazgos.append("eliminado el SP %s: su contrato desaparece" % antes[clave][0])
    dif = _diferencia("JSON del SP", json_de_sp(base), json_de_sp(actual))
    if dif:
        hallazgos.append(dif)
    return hallazgos


def objetos(actual, base):
    texto, previo = (depurar(uno or "") for uno in (base if actual is None else actual, base))
    en_tsql = {e.group(1).lower() for e in _OBJETO.finditer(texto if base is None else previo)}
    nombres, previos = ({e.group(1) for patron in (_OBJETO, _OBJETO_DE_OTROS) for e in patron.finditer(uno)} for uno in (texto, previo))
    minusculas = {n.lower() for n in previos}
    return [{"nombre": n, "ere_def": (_ERE_DEF if n.lower() in en_tsql else _ERE_DEF_DE_OTROS) % n, "ref": n, "fijo": True, "ci": True,
             "nuevo": n.lower() not in minusculas} for n in sorted(nombres | previos)]
