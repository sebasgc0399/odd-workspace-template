import atexit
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


casa()
