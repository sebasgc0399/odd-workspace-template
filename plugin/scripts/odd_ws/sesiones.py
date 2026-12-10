import os
import time

from odd_ws import capas
from odd_ws.archivos import reemplazar
from odd_ws.comun import id_valido

ESPERA = 1.0
PAUSA = 0.01
NINGUNO = ""
VIDA = 4 * 3600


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
        return _con_paciencia(leer).strip()
    except (OSError, UnicodeDecodeError):
        return None


def ticket_propio(raiz, sesion):
    if not id_valido(sesion):
        return None
    return _leer(_ruta(raiz, sesion))


def ticket_guardado(raiz, sesion):
    return ticket_propio(raiz, sesion) or None


def marca_de_la_instancia(raiz):
    return _leer(os.path.join(str(raiz), capas.TICKET_ACTIVO)) or None


def ticket_activo(raiz, sesion):
    propio = ticket_propio(raiz, sesion)
    return marca_de_la_instancia(raiz) if propio is None else propio or None


def documento_del_ticket(raiz, relativa):
    partes = relativa.split("/")
    if len(partes) < 2 or partes[0] != capas.TICKETS or any(p in ("", ".", "..") for p in partes) or "\\" in relativa or ":" in relativa:
        return None
    ruta = os.path.join(str(raiz), *partes, "CLAUDE.md")
    tickets = os.path.realpath(os.path.join(str(raiz), capas.TICKETS))
    if not os.path.isfile(ruta) or not os.path.realpath(ruta).startswith(tickets + os.sep):
        return None
    return ruta


def ticket_de_la_carpeta(raiz, cwd):
    if not cwd:
        return None
    try:
        relativa = os.path.relpath(os.path.realpath(cwd), os.path.realpath(os.path.join(str(raiz), capas.TICKETS)))
    except ValueError:
        return None
    nombre = relativa.split(os.sep)[0]
    if nombre in (os.curdir, os.pardir, os.path.basename(capas.TICKET_PLANTILLA_DIR)):
        return None
    candidata = capas.TICKETS + "/" + nombre
    return candidata if documento_del_ticket(raiz, candidata) else None


def ticket_vigente(raiz, sesion):
    relativa = ticket_activo(raiz, sesion)
    return relativa if relativa is not None and documento_del_ticket(raiz, relativa) else None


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


def tocar(raiz, sesion):
    if not id_valido(sesion):
        return
    try:
        os.utime(carpeta(raiz, sesion))
    except OSError:
        pass


def _viva(raiz, sesion, limite):
    try:
        return os.path.getmtime(carpeta(raiz, sesion)) >= limite
    except OSError:
        return False


def vivas(raiz):
    limite = time.time() - VIDA
    return [(sesion, ticket) for sesion, ticket in guardados(raiz) if _viva(raiz, sesion, limite)]
