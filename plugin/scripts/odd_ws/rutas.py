import os
import posixpath
import re
import stat
import sys
import unicodedata

PLATAFORMA = sys.platform
DRIVE = re.compile(r"^[a-z]:")
UNIDAD_ABSOLUTA = re.compile(r"^[a-z]:/")
UNIDAD_SOLA = re.compile(r"[A-Za-z]:")
GIT_BASH_DRIVE = re.compile(r"^/([a-z])/")
COMODIN = re.compile(r"[*?\[{]|[@+!]$")
TOPE_DE_RUTA = 1024
EN_LA_RED = re.compile(r"(?i)[\\/]{2}(?![?.][\\/]+[a-z]:)|[\\/]\?\?[\\/]+(?![a-z]:)")
PREFIJO_DE_RED = re.compile(r"(?i)(?:[\\/]{2}[?.]|[\\/]\?\?)[\\/]+(?:unc|globalroot[\\/]+device[\\/]+mup)[\\/]+|[\\/]{2,}")
PREFIJO_LARGO = re.compile(r"(?i)^(?:[\\/]{2}(?:[?.][\\/]+)?|[\\/]\?\?[\\/]+)(?=[a-z]:)")
SERVIDORES_PROPIOS = set()
VARIABLE_RE = re.compile(r"\$\{(\w+)\}|\$env:(\w+)|\$(\w+)|%(\w+)%", re.IGNORECASE)


def programa(nombre):
    if os.name != "nt" or os.path.dirname(nombre):
        import shutil

        return shutil.which(nombre)
    sufijos = [sufijo for sufijo in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";") if sufijo]
    nombres = [nombre] if nombre.lower().endswith(tuple(sufijo.lower() for sufijo in sufijos)) else [nombre + sufijo for sufijo in sufijos]
    for carpeta in os.environ.get("PATH", "").split(os.pathsep):
        carpeta = carpeta.strip('"')
        for candidato in nombres if os.path.isabs(carpeta) else ():
            if os.path.isfile(os.path.join(carpeta, candidato)):
                return os.path.join(carpeta, candidato)
    return None


def normalizar(ruta):
    r = sin_prefijo_largo(ruta.strip().replace("\\", "/"))
    m = GIT_BASH_DRIVE.match(r.lower()) if PLATAFORMA == "win32" else None
    if m and len(r) > 2:
        r = m.group(1) + ":" + r[2:]
    return r


def es_relativa(r):
    low = r.lower()
    return not (low.startswith(("/", "~", "$", "%")) or DRIVE.match(low))


def caso(r):
    return r.lower() if os.name == "nt" else r


def plegar(r):
    return unicodedata.normalize("NFC", r).lower() if PLATAFORMA == "darwin" else r


def sin_prefijo_largo(ruta):
    return PREFIJO_LARGO.sub("", ruta) if PLATAFORMA == "win32" else ruta


def en_la_red(ruta):
    return PLATAFORMA == "win32" and EN_LA_RED.match(os.fspath(ruta)) is not None


def como_unc(ruta):
    return os.path.normpath(PREFIJO_DE_RED.sub(lambda _: "\\\\", os.fspath(ruta), count=1))


def _servidor(ruta):
    return como_unc(ruta)[2:].split("\\", 1)[0].lower()


def son_propias(*carpetas):
    SERVIDORES_PROPIOS.clear()
    SERVIDORES_PROPIOS.update(_servidor(carpeta) for carpeta in carpetas if carpeta and en_la_red(carpeta))


def en_una_red_ajena(ruta):
    return en_la_red(ruta) and _servidor(ruta) not in SERVIDORES_PROPIOS


def en_el_disco(ruta):
    if PLATAFORMA != "darwin":
        return None
    try:
        import fcntl

        estado = os.stat(ruta)
        if not stat.S_ISDIR(estado.st_mode) and not (stat.S_ISREG(estado.st_mode) and estado.st_nlink == 1):
            return None
        descriptor = os.open(ruta, os.O_RDONLY)
        try:
            return os.fsdecode(fcntl.fcntl(descriptor, fcntl.F_GETPATH, bytes(TOPE_DE_RUTA)).split(b"\0")[0]) or None
        finally:
            os.close(descriptor)
    except (ImportError, AttributeError, OSError, ValueError):
        return None


def real(ruta):
    resuelta = os.path.realpath(ruta)
    if PLATAFORMA != "darwin":
        return resuelta
    carpeta, faltan = resuelta, []
    while True:
        encontrada = en_el_disco(carpeta)
        if encontrada is not None:
            return os.path.join(encontrada, *faltan)
        padre, nombre = os.path.split(carpeta)
        if padre == carpeta:
            return resuelta
        carpeta, faltan = padre, [nombre, *faltan]


def como_git(ruta):
    r = ruta.replace("\\", "/")
    return unicodedata.normalize("NFC", r) if PLATAFORMA == "darwin" else r


def relativa(ruta, carpeta):
    return como_git(os.path.relpath(real(ruta), real(carpeta)))


def _valor(nombre, cwd, de_entorno, variable):
    if not de_entorno and nombre.upper() == "PWD":
        return cwd or None
    return variable(nombre)


def expandir(ruta, cwd, variable):
    if ruta.startswith("~"):
        if ruta[1:2] not in ("", "/", "\\"):
            return None, None
        casa = _valor("HOME", cwd, True, variable) or _valor("USERPROFILE", cwd, True, variable)
        if not casa:
            return None, None
        ruta = casa + ruta[1:]
    salida, i = [], 0
    for m in VARIABLE_RE.finditer(ruta):
        nombre = next(g for g in m.groups() if g)
        valor = _valor(nombre, cwd, m.group(0).lower().startswith("$env:"), variable)
        if valor is None:
            previo = "".join(salida) + ruta[i:m.start()]
            corte = max(previo.rfind("/"), previo.rfind("\\"))
            return None, (previo[:corte + 1] if corte >= 0 else None)
        salida.append(ruta[i:m.start()] + valor)
        i = m.end()
    salida.append(ruta[i:])
    return "".join(salida), None


def unidad(cwd):
    c = normalizar(cwd) if cwd else ""
    return c[:2] if UNIDAD_ABSOLUTA.match(c.lower()) else None


def ubicar(ruta, cwd, logica=False):
    r = normalizar(ruta)
    if es_relativa(r):
        if not cwd:
            return None
        r = normalizar(cwd) + "/" + r
    elif os.name == "nt" and r.startswith("/") and not r.startswith("//"):
        letra = unidad(cwd)
        if letra is None:
            return None
        r = letra + r
    if not absoluta(r):
        return None
    if logica or PLATAFORMA == "win32" or not r.startswith("/") or ".." not in r.split("/"):
        r = posixpath.normpath(r)
    if UNIDAD_SOLA.fullmatch(r):
        r += "/"
    return caso(r) if absoluta(r) else None


def absoluta(r):
    return r.startswith("/") or UNIDAD_ABSOLUTA.match(r.lower()) is not None


def resolver(ruta, cwd, variable, logica=False):
    expandida, _ = expandir(ruta.strip(), cwd, variable)
    return None if expandida is None else ubicar(expandida, cwd, logica)


def antes_del_comodin(ruta):
    m = COMODIN.search(ruta)
    if m is None:
        return None
    previo = ruta[:m.start()]
    corte = max(previo.rfind("/"), previo.rfind("\\"))
    return previo[:corte + 1]
