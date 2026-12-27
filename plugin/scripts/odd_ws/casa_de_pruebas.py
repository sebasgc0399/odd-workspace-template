import atexit
import builtins
import contextlib
import errno
import os
import shutil
import tempfile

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


casa()
