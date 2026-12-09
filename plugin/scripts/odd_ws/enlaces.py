import os
import re
from collections import namedtuple
from pathlib import Path

ESQUEMA_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]+:")
LINK_MD_RE = re.compile(r"\[[^\]]*\]\(([^)#\s]+\.md)(#[^)\s]*)?\)")
ENLACE_RE = re.compile(r"\[([^\]]*)\]\((?:<([^<>\n]*)>|([^)\s]+))\)")
RUTA_DE_LA_MAQUINA_RE = re.compile(r"[a-zA-Z]:|[/\\]|~(?:[/\\]|\Z)")
SEPARADOR_RE = re.compile(r"([/\\])")
ARCHIVO, CARPETA = "archivo", "carpeta"
NO_EXISTE, DE_LA_MAQUINA = "no existe", "ruta de la máquina"

Enlace = namedtuple("Enlace", "texto destino ruta tipo")
Revisado = namedtuple("Revisado", "texto destino motivo")


def existe(ruta):
    try:
        return ruta.exists()
    except (OSError, ValueError):
        return False


def resolver(ruta):
    try:
        return ruta.resolve()
    except (OSError, ValueError):
        return ruta


def _absoluta(ruta):
    try:
        return Path(os.path.abspath(ruta)).as_posix()
    except (OSError, ValueError):
        return ruta.as_posix()


def _tipo(ruta):
    real = resolver(ruta)
    if not existe(real):
        return None
    return CARPETA if real.is_dir() else ARCHIVO


def es_ruta_de_la_maquina(destino):
    return RUTA_DE_LA_MAQUINA_RE.match(destino) is not None


def _crudos(texto):
    for m in ENLACE_RE.finditer(texto):
        crudo = m.group(2) if m.group(2) is not None else m.group(3)
        destino = crudo.split("#", 1)[0]
        if destino:
            yield " ".join(m.group(1).split()), crudo, destino


def enlaces(texto, carpeta):
    for nombre, crudo, destino in _crudos(texto):
        if ESQUEMA_RE.match(destino):
            yield Enlace(nombre, crudo, None, None)
            continue
        ruta = Path(carpeta) / destino
        yield Enlace(nombre, destino, _absoluta(ruta), _tipo(ruta))


def revisar(texto, carpeta):
    for nombre, _, destino in _crudos(texto):
        if es_ruta_de_la_maquina(destino):
            yield Revisado(nombre, destino, DE_LA_MAQUINA)
        elif not ESQUEMA_RE.match(destino):
            yield Revisado(nombre, destino, None if existe(resolver(Path(carpeta) / destino)) else NO_EXISTE)


def _misma_ruta(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _movido(crudo, carpeta, vieja, nombre_nuevo):
    destino, almohadilla, ancla = crudo.partition("#")
    if not destino or ESQUEMA_RE.match(destino) or es_ruta_de_la_maquina(destino):
        return None
    trozos = SEPARADOR_RE.split(destino)
    for i in range(0, len(trozos), 2):
        if trozos[i] not in ("", ".", "..") and _misma_ruta(os.path.join(carpeta, *trozos[0:i + 1:2]), vieja):
            if trozos[i] == nombre_nuevo:
                return None
            return "".join(trozos[:i] + [nombre_nuevo] + trozos[i + 1:]) + almohadilla + ancla
    return None


def reescribir(texto, carpeta, vieja, nombre_nuevo):
    cuantos = 0

    def sustituir(m):
        nonlocal cuantos
        grupo = 2 if m.group(2) is not None else 3
        movido = _movido(m.group(grupo), carpeta, vieja, nombre_nuevo)
        if movido is None:
            return m.group(0)
        cuantos += 1
        inicio, fin = m.start(grupo) - m.start(0), m.end(grupo) - m.start(0)
        return m.group(0)[:inicio] + movido + m.group(0)[fin:]

    return ENLACE_RE.sub(sustituir, texto), cuantos
