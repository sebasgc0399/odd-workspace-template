import os
import time

from odd_ws import capas
from odd_ws.archivos import reemplazar
from odd_ws.comun import id_valido

ESPERA = 1.0
PAUSA = 0.01


def carpeta(raiz, sesion):
    return os.path.join(str(raiz), capas.ESTADO_SESIONES, sesion)


def _ruta(raiz, sesion):
    return os.path.join(str(raiz), capas.ticket_de_la_sesion(sesion))


def _con_paciencia(accion):
    limite = time.monotonic() + ESPERA
    while True:
        try:
            return accion()
        except PermissionError:
            if time.monotonic() >= limite:
                raise
            time.sleep(PAUSA)


def _leer(ruta):
    def leer():
        with open(ruta, encoding="utf-8") as archivo:
            return archivo.read()

    try:
        return _con_paciencia(leer).strip() or None
    except (OSError, UnicodeDecodeError):
        return None


def ticket_guardado(raiz, sesion):
    if not id_valido(sesion):
        return None
    return _leer(_ruta(raiz, sesion))


def marca_de_la_instancia(raiz):
    return _leer(os.path.join(str(raiz), capas.TICKET_ACTIVO))


def ticket_activo(raiz, sesion):
    propio = ticket_guardado(raiz, sesion)
    return marca_de_la_instancia(raiz) if propio is None else propio


def guardar_ticket(raiz, sesion, relativa):
    if not id_valido(sesion):
        raise ValueError("el id de sesión %r no es válido" % (sesion,))
    destino = carpeta(raiz, sesion)
    nueva = not os.path.isdir(destino)
    os.makedirs(destino, exist_ok=True)
    _con_paciencia(lambda: reemplazar(_ruta(raiz, sesion), (relativa + "\n").encode("utf-8")))
    return nueva


def olvidar_ticket(raiz, sesion):
    if not id_valido(sesion):
        return
    try:
        _con_paciencia(lambda: os.remove(_ruta(raiz, sesion)))
    except FileNotFoundError:
        pass


def guardados(raiz):
    try:
        nombres = sorted(os.listdir(os.path.join(str(raiz), capas.ESTADO_SESIONES)))
    except OSError:
        return []
    return [(nombre, ticket) for nombre, ticket in ((nombre, ticket_guardado(raiz, nombre)) for nombre in nombres) if ticket is not None]
