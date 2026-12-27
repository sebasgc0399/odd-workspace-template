import sys

sys.dont_write_bytecode = True

import json
import os
import re

CLAVE_PRIVADA = "PRIVATE_KEY"
SIN_REVISAR = "<odd-ws no pudo revisar si este texto trae claves, y no lo guarda>"
CUENTA_DE_SERVICIO = "service_account"
INICIO_DE_CLAVE_RE = re.compile(r"-----BEGIN[A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----")
FIN_DE_CLAVE_RE = re.compile(r"(?=(-----END[A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----))")
LARGO_DE_UNA_CLAVE = 64000
LO_QUE_SE_MIRA = 20 * 1000 * 1000
CUERPO_DE_CLAVE_RE = re.compile(r"[A-Za-z0-9+/=]+")
CLAVE_EN_BASE64_RE = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")
ESPACIOS_RE = re.compile(r"\s+")
ENCABEZADO_DE_CLAVE_RE = re.compile(r"(?:Proc-Type|DEK-Info|Version|Comment|Hash):")
ESCAPES_RE = re.compile(r"\\+[nr]")
RUTA_PERSONAL_RE = re.compile(r"(?<![\w.-])/(?:home|[Uu]sers)/([^\W_][\w.-]*)/"
                              r"|(?<![A-Za-z0-9])[A-Za-z]:[\\/]+(?i:users)[\\/]+([^\W_][\w.-]*)[\\/]+")
CARPETAS_COMUNES = frozenset({"shared", "public", "default"})
MARCAS_DE_DIFF = "+- "
SEPARADORES_DE_DIFF = ("@@", "\\ ")
ANTES = r"(?:(?<![A-Za-z0-9])|(?<=\\[nrt])|(?<=[0-9\[]m))"
PATRONES = tuple((nombre, re.compile(patron)) for nombre, patron in (
    ("ANTHROPIC_API_KEY", ANTES + r"sk-ant-[A-Za-z0-9_-]{32,}"),
    ("OPENAI_API_KEY", ANTES + r"sk-(?:(?:proj|svcacct|admin)-[A-Za-z0-9_-]{32,}|[A-Za-z0-9]{40,})"),
    ("GITHUB_TOKEN", ANTES + r"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{36,})"),
    ("SLACK_TOKEN", ANTES + r"xox[baprs]-[0-9]+-[A-Za-z0-9-]{10,}"),
    ("GOOGLE_API_KEY", r"(?:(?<![A-Za-z0-9_-])|(?<=\\[nrt])|(?<=[0-9\[]m))AIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])"),
    ("AWS_ACCESS_KEY_ID", ANTES + r"AKIA[0-9A-Z]{16}(?![A-Za-z0-9])"),
    ("STRIPE_KEY", ANTES + r"[sr]k_live_[A-Za-z0-9]{20,}"),
))


def marcador(nombre):
    return "<%s>" % nombre


def _sin_fin(linea):
    return (linea[:-1], "\r") if linea.endswith("\r") else (linea, "")


def _prefijo_de(contenido, prefijo):
    prefijo = prefijo[:len(contenido)]
    if prefijo and prefijo[0] in MARCAS_DE_DIFF and contenido[0] in MARCAS_DE_DIFF:
        return contenido[0] + os.path.commonprefix([contenido[1:], prefijo[1:]])
    return os.path.commonprefix([contenido, prefijo])


def _es_de_clave(resto):
    limpio = resto.strip()
    return not limpio or bool(CUERPO_DE_CLAVE_RE.fullmatch(limpio) or ENCABEZADO_DE_CLAVE_RE.match(limpio))


def _linea_tapada(contenido, fin, conservado):
    resto = contenido[len(conservado):]
    if not resto.strip():
        return contenido + fin
    return conservado + resto[:len(resto) - len(resto.lstrip())] + marcador(CLAVE_PRIVADA) + fin


def _cuerpo_tapado(texto, inicio, ini, fin):
    lineas = texto[ini:fin].split("\n")
    if len(lineas) == 1:
        trozos = [trozo for trozo in ESCAPES_RE.split(lineas[0]) if trozo.strip()]
        return marcador(CLAVE_PRIVADA) if trozos and all(map(_es_de_clave, trozos)) else None
    if lineas[0].strip():
        return None
    prefijo = texto[texto.rfind("\n", 0, inicio) + 1:inicio]
    salida = [lineas[0]]
    for linea in lineas[1:-1]:
        contenido, fin = _sin_fin(linea)
        if contenido.startswith(SEPARADORES_DE_DIFF):
            salida.append(linea)
            continue
        conservado = _prefijo_de(contenido, prefijo)
        if not _es_de_clave(contenido[len(conservado):]):
            return None
        salida.append(_linea_tapada(contenido, fin, conservado))
    final = lineas[-1]
    if final[len(_prefijo_de(final, prefijo)):].strip():
        return None
    return "\n".join(salida + [final])


def _tapar_bloques(texto):
    cuantos, partes, hecho, desde, mirado, cual = 0, [], 0, 0, 0, 0
    finales = [m.span(1) for m in FIN_DE_CLAVE_RE.finditer(texto)]
    while True:
        m = INICIO_DE_CLAVE_RE.search(texto, desde)
        while m and cual < len(finales) and finales[cual][0] <= m.end():
            cual += 1
        if not m or cual == len(finales):
            break
        fin, despues = finales[cual]
        cuerpo = None
        if fin - m.end() <= LARGO_DE_UNA_CLAVE:
            mirado += fin - m.end()
            cuerpo = _cuerpo_tapado(texto, m.start(), m.end(), fin) if mirado <= LO_QUE_SE_MIRA else marcador(CLAVE_PRIVADA)
        if cuerpo is None:
            desde = m.start() + 1
            continue
        if cuerpo != texto[m.end():fin]:
            partes += [texto[hecho:m.end()], cuerpo, texto[fin:despues]]
            hecho = despues
            cuantos += 1
        desde = despues
    if not cuantos:
        return texto, 0
    return "".join(partes + [texto[hecho:]]), cuantos


def claves_privadas(texto):
    return _tapar_bloques(texto)[1] if isinstance(texto, str) else 0


def rutas_personales(texto):
    if not isinstance(texto, str):
        return []
    hallazgos, linea, desde = [], 1, 0
    for m in RUTA_PERSONAL_RE.finditer(texto):
        if (m.group(1) or m.group(2)).lower() in CARPETAS_COMUNES:
            continue
        linea += texto.count("\n", desde, m.start())
        desde = m.start()
        hallazgos.append((linea, m.group(0)))
    return hallazgos


def cuenta_de_servicio(texto):
    if not isinstance(texto, str) or CUENTA_DE_SERVICIO not in texto:
        return False
    try:
        datos = json.loads(texto.lstrip("\ufeff"))
    except (ValueError, RecursionError):
        return False
    clave = datos.get("private_key") if isinstance(datos, dict) and datos.get("type") == CUENTA_DE_SERVICIO else None
    if not isinstance(clave, str):
        return False
    return bool(claves_privadas(clave) or CLAVE_EN_BASE64_RE.fullmatch(ESPACIOS_RE.sub("", ESCAPES_RE.sub("", clave))))


def intentar_tapar(texto):
    if not isinstance(texto, str):
        return texto, 0, None
    try:
        tapado, cuantos = _tapar_bloques(texto)
        for nombre, patron in PATRONES:
            tapado, n = patron.subn(marcador(nombre), tapado)
            cuantos += n
    except Exception as exc:
        return texto, 0, exc
    return (tapado, cuantos, None) if cuantos else (texto, 0, None)


def tapar(texto):
    tapado, cuantos, error = intentar_tapar(texto)
    return (tapado, cuantos) if error is None else (SIN_REVISAR, 1)


def tapar_valores(dato):
    try:
        if isinstance(dato, str):
            return tapar(dato)
        if isinstance(dato, dict):
            pares = {clave: tapar_valores(valor) for clave, valor in dato.items()}
            return {clave: valor for clave, (valor, _) in pares.items()}, sum(n for _, n in pares.values())
        if isinstance(dato, (list, tuple)):
            pares = [tapar_valores(valor) for valor in dato]
            return type(dato)(valor for valor, _ in pares), sum(n for _, n in pares)
        return dato, 0
    except Exception:
        return SIN_REVISAR, 1
