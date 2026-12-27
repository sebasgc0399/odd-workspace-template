import os
import stat
import time

ESPERA = 1.0
PAUSA = 0.01


def _borrar(ruta):
    try:
        os.remove(ruta)
    except FileNotFoundError:
        pass
    except OSError:
        try:
            os.chmod(ruta, stat.S_IREAD | stat.S_IWRITE)
            os.remove(ruta)
        except OSError:
            pass


def con_paciencia(accion):
    limite = time.monotonic() + ESPERA
    while True:
        try:
            return accion()
        except PermissionError:
            if time.monotonic() >= limite:
                raise
            time.sleep(PAUSA)


def escribir(ruta, contenido):
    try:
        en_su_lugar = os.stat(ruta).st_nlink > 1 or not os.access(ruta, os.W_OK)
    except OSError:
        en_su_lugar = False
    if not en_su_lugar:
        try:
            return con_paciencia(lambda: reemplazar(ruta, contenido))
        except PermissionError:
            pass
    with open(ruta, "wb") as archivo:
        archivo.write(contenido)


def reemplazar(ruta, contenido):
    destino = os.path.realpath(os.fspath(ruta))
    temporal = "%s.%d.tmp" % (destino, os.getpid())
    try:
        with open(temporal, "wb") as archivo:
            archivo.write(contenido)
        try:
            os.chmod(temporal, stat.S_IMODE(os.stat(destino).st_mode))
        except FileNotFoundError:
            pass
        os.replace(temporal, destino)
    except BaseException:
        _borrar(temporal)
        raise
