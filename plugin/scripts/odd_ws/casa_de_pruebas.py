import atexit
import builtins
import contextlib
import errno
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

_CASA = None


def casa():
    global _CASA
    if _CASA is None:
        _CASA = tempfile.mkdtemp(prefix="odd-ws-casa-")
        atexit.register(shutil.rmtree, _CASA, True)
    os.environ["HOME"] = os.environ["USERPROFILE"] = _CASA
    return _CASA


def aceptar(raiz, entorno=None):
    import config_loader

    if entorno is None:
        casa()
        entorno = os.environ
    config_loader.aceptar(entorno, raiz)
    return raiz


@contextlib.contextmanager
def con_el_disco_lleno_en(nombre):
    abrir = builtins.open

    def a_medias(ruta, modo="r", *args, **opciones):
        archivo = abrir(ruta, modo, *args, **opciones)
        if "w" in modo and nombre in str(ruta):
            escribir_ = archivo.write

            class Corta:
                def write(self, contenido):
                    escribir_(contenido[:len(contenido) // 2])
                    raise OSError(errno.ENOSPC, "No space left on device")

                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    archivo.close()

            return Corta()
        return archivo

    builtins.open = a_medias
    try:
        yield
    finally:
        builtins.open = abrir


FORMAS_DE_RED = ("\\\\%s\\c\\x.%s", "//%s/c/x.%s", "\\\\?\\UNC\\%s\\c\\x.%s", "//./unc/%s/c/x.%s", "\\??\\UNC\\%s\\c\\x.%s", "\\\\?\\\\UNC\\%s\\c\\x.%s",
                 "\\\\.\\GLOBALROOT\\Device\\Mup\\%s\\c\\x.%s", "\\\\?\\GLOBALROOT\\Device\\Mup\\%s\\c\\x.%s")
FORMAS_LARGAS = ("\\\\?\\%s", "//?/%s", "\\\\.\\%s", "\\??\\%s")


@contextlib.contextmanager
def sin_tocar(marca):
    tocados = []
    objetivos = [(os, "stat"), (os, "lstat"), (os, "scandir"), (os, "listdir"), (os.path, "exists"), (os.path, "lexists"),
                 (os.path, "isdir"), (os.path, "isfile"), (os.path, "realpath"), (os.path, "islink"), (os, "open"), (os, "access"), (os, "readlink"),
                 (builtins, "open"), (subprocess, "run"), (subprocess, "Popen"), (Path, "exists"), (Path, "is_dir"),
                 (Path, "is_file"), (Path, "resolve"), (Path, "stat")]
    originales = [(dueno, nombre, getattr(dueno, nombre)) for dueno, nombre in objetivos]

    def envolver(nombre, original):
        def envuelta(*args, **kwargs):
            if any(marca in str(arg) and str(arg)[1:2] != ":" for arg in args):
                tocados.append((nombre, str(args[0])))
                raise OSError("tocó " + marca)
            return original(*args, **kwargs)
        return envuelta

    for dueno, nombre, original in originales:
        setattr(dueno, nombre, envolver(nombre, original))
    try:
        yield tocados
    finally:
        for dueno, nombre, original in originales:
            setattr(dueno, nombre, original)


casa()
