import contextlib
import json
import os
import re
import time

from odd_ws import archivos, capas

if os.name == "nt":
    import msvcrt

    def _bloquear(archivo):
        archivo.seek(0)
        msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)

    def _desbloquear(archivo):
        archivo.seek(0)
        msvcrt.locking(archivo.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _bloquear(archivo):
        fcntl.flock(archivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _desbloquear(archivo):
        fcntl.flock(archivo.fileno(), fcntl.LOCK_UN)

TOPE = 20
TOPE_DEL_MENSAJE = 200
LINEAS_DEL_AVISO = 5
EVENTO_RE = re.compile(r"[A-Za-z_]{1,64}")
ID_RE = re.compile(r"[0-9a-f]{12}")
MARCA_RE = re.compile(r"([0-9a-f]{12})\.json")
MOMENTO_RE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
TEXTOS = ("momento", "hook", "tipo", "mensaje")
HORA = "%Y-%m-%dT%H:%M:%SZ"
CORRIDAS = capas.ESTADO + "/hooks-en-curso"
CANDADO = CORRIDAS + "/candado"
VIDA_DE_UNA_CORRIDA = 120
ESPERA_DEL_CANDADO = 2.0
PAUSA_DEL_CANDADO = 0.01
CORTE = "Corte"
SIN_NOMBRE = "hook sin nombre"
SIN_TERMINAR = ("no terminó: el CLI lo cortó al vencer su timeout o el proceso se cayó antes de anotar nada; si el hook frena al "
                "fallar, la herramienta quedó bloqueada")
AVISO = ("odd-ws: desde el último aviso hubo %d %s de los hooks. Un hook que falla deja pasar lo que le tocaba revisar, así que "
         "eso quedó sin chequeo:")
CIERRE = "Cuéntaselo al usuario en el mensaje final de este turno: el detalle sale en /odd-ws:doctor, en el ítem hooks-fallas."
A_LA_PERSONA = ("odd-ws, que revisa lo que hace el agente, tuvo %s: puede que algo quedara sin revisar, así que mira tú los últimos "
                "cambios. El detalle sale en /odd-ws:doctor, en el ítem hooks-fallas.")


def _ruta(raiz, relativa):
    return os.path.join(str(raiz), *relativa.split("/"))


def _payload(crudo):
    if isinstance(crudo, (str, bytes, bytearray)):
        try:
            crudo = json.loads(crudo)
        except ValueError:
            return {}
    return crudo if isinstance(crudo, dict) else {}


def _evento(payload):
    nombre = payload.get("hook_event_name", payload.get("type"))
    return nombre if isinstance(nombre, str) and EVENTO_RE.fullmatch(nombre) else None


def _cwd(payload):
    contexto = payload.get("ctx")
    cwd = payload.get("cwd", contexto.get("cwd") if isinstance(contexto, dict) else None)
    return cwd if isinstance(cwd, str) and cwd else None


def _sesion_valida(valor):
    from odd_ws.comun import id_valido

    return valor if id_valido(valor) else None


def _sesion(payload):
    contexto = payload.get("ctx")
    return _sesion_valida(payload.get("session_id", contexto.get("sessionId") if isinstance(contexto, dict) else None))


def _con_sesion(entrada, sesion):
    if sesion is not None:
        entrada["sesion"] = sesion
    return entrada


def _raiz(inicio, entorno, payload):
    import config_loader
    from odd_ws.comun import raiz_de_instancia

    if inicio is not None:
        return config_loader.encontrar_raiz(inicio)
    return raiz_de_instancia(os.environ if entorno is None else entorno, _cwd(payload) or os.getcwd())


def _mensaje(error):
    texto = " ".join(str(error).split())
    return texto if len(texto) <= TOPE_DEL_MENSAJE else texto[:TOPE_DEL_MENSAJE] + "..."


def _hora(segundos=None):
    return time.strftime(HORA, time.gmtime(segundos))


def _candado(raiz):
    return candado(_ruta(raiz, CANDADO))


@contextlib.contextmanager
def candado(ruta):
    archivo = None
    try:
        archivo = open(ruta, "a+b")
        limite = time.monotonic() + ESPERA_DEL_CANDADO
        while True:
            try:
                _bloquear(archivo)
                break
            except OSError:
                if time.monotonic() >= limite:
                    raise
                time.sleep(PAUSA_DEL_CANDADO)
    except OSError:
        if archivo is not None:
            archivo.close()
        archivo = None
    try:
        yield archivo is not None
    finally:
        if archivo is not None:
            try:
                _desbloquear(archivo)
            except OSError:
                pass
            archivo.close()


def _anexar(ruta, entrada):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    descriptor = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        os.write(descriptor, (json.dumps(entrada, ensure_ascii=True) + "\n").encode("ascii"))
    finally:
        os.close(descriptor)


def _recortar(ruta):
    try:
        with open(ruta, "rb") as archivo:
            lineas = archivo.read().splitlines(keepends=True)
        if len(lineas) > TOPE:
            archivos.reemplazar(ruta, b"".join(lineas[-TOPE:]))
    except OSError:
        pass


def _agregar(raiz, entrada):
    ruta = _ruta(raiz, capas.FALLAS_DE_HOOKS)
    with _candado(raiz):
        _anexar(ruta, entrada)
        _recortar(ruta)


def anotar(hook, crudo, error, inicio=None, entorno=None):
    try:
        payload = _payload(crudo)
        raiz = _raiz(inicio, entorno, payload)
        if raiz is not None:
            _agregar(raiz, _con_sesion({"id": os.urandom(6).hex(), "momento": _hora(), "hook": hook, "evento": _evento(payload),
                                        "tipo": type(error).__name__, "mensaje": _mensaje(error)}, _sesion(payload)))
    except (Exception, SystemExit):
        pass


def anotar_una_vez(hook, crudo, error, raiz):
    mensaje, sesion = _mensaje(error), _sesion(_payload(crudo))
    if not any((entrada["mensaje"], entrada.get("sesion")) == (mensaje, sesion) for entrada in _sin_ver(raiz, None)[2]):
        anotar(hook, crudo, error, raiz)


def abrir_corrida(hook, crudo, entorno=None):
    try:
        payload = _payload(crudo)
        raiz = _raiz(None, entorno, payload)
        if raiz is None:
            return None
        recoger_cortes(raiz)
        carpeta = _ruta(raiz, CORRIDAS)
        os.makedirs(carpeta, exist_ok=True)
        identidad = os.urandom(6).hex()
        marca = os.path.join(carpeta, identidad + ".json")
        contenido = _con_sesion({"id": identidad, "momento": _hora(), "hook": hook, "evento": _evento(payload)}, _sesion(payload))
        descriptor = os.open(marca, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
        try:
            os.write(descriptor, json.dumps(contenido, ensure_ascii=True).encode("ascii"))
        except BaseException:
            os.close(descriptor)
            cerrar_corrida(marca)
            raise
        os.close(descriptor)
        return marca
    except (Exception, SystemExit):
        return None


def cerrar_corrida(marca):
    if marca is None:
        return
    try:
        os.remove(marca)
    except OSError:
        pass


def _corte(identidad, crudo, desde):
    try:
        datos = json.loads(crudo.decode("ascii"))
    except ValueError:
        datos = None
    datos = datos if isinstance(datos, dict) else {}
    momento, hook, evento = datos.get("momento"), datos.get("hook"), datos.get("evento")
    return _con_sesion({"id": identidad, "momento": momento if isinstance(momento, str) and MOMENTO_RE.fullmatch(momento) else _hora(desde),
                        "hook": hook if isinstance(hook, str) and EVENTO_RE.fullmatch(hook) else SIN_NOMBRE,
                        "evento": evento if isinstance(evento, str) and EVENTO_RE.fullmatch(evento) else None,
                        "tipo": CORTE, "mensaje": SIN_TERMINAR}, _sesion_valida(datos.get("sesion")))


def _reclamar(marca, limite):
    desde = os.path.getmtime(marca)
    if desde > limite:
        return None
    with open(marca, "rb") as archivo:
        return archivo.read(), desde


def _hay_viejas(carpeta, limite):
    for nombre in os.listdir(carpeta):
        if MARCA_RE.fullmatch(nombre):
            try:
                if os.path.getmtime(os.path.join(carpeta, nombre)) <= limite:
                    return True
            except OSError:
                pass
    return False


def _pendientes(carpeta, limite):
    pendientes = []
    for nombre in sorted(os.listdir(carpeta)):
        encontrada = MARCA_RE.fullmatch(nombre)
        if encontrada is None:
            continue
        marca = os.path.join(carpeta, nombre)
        try:
            reclamada = _reclamar(marca, limite)
        except OSError:
            continue
        if reclamada is not None:
            pendientes.append((marca, _corte(encontrada.group(1), *reclamada)))
    return sorted(pendientes, key=lambda par: par[1]["momento"])


def recoger_cortes(raiz):
    anotados = 0
    try:
        carpeta = _ruta(raiz, CORRIDAS)
        limite = time.time() - VIDA_DE_UNA_CORRIDA
        if not _hay_viejas(carpeta, limite):
            return 0
        with _candado(raiz) as tomado:
            if not tomado:
                return 0
            ruta = _ruta(raiz, capas.FALLAS_DE_HOOKS)
            ya_anotados = {entrada["id"] for entrada in leer(raiz) or []}
            for marca, entrada in _pendientes(carpeta, limite):
                if entrada["id"] not in ya_anotados:
                    try:
                        _anexar(ruta, entrada)
                    except OSError:
                        continue
                    anotados += 1
                cerrar_corrida(marca)
            _recortar(ruta)
    except Exception:
        pass
    return anotados


def _valida(entrada):
    if not isinstance(entrada, dict) or not all(isinstance(entrada.get(campo), str) for campo in TEXTOS):
        return False
    identidad, evento, sesion = entrada.get("id"), entrada.get("evento"), entrada.get("sesion")
    return (isinstance(identidad, str) and ID_RE.fullmatch(identidad) is not None and (evento is None or isinstance(evento, str))
            and (sesion is None or _sesion_valida(sesion) is not None))


def leer(raiz):
    try:
        with open(_ruta(raiz, capas.FALLAS_DE_HOOKS), "rb") as archivo:
            crudo = archivo.read()
    except FileNotFoundError:
        return []
    except OSError:
        return None
    entradas = []
    for linea_cruda in crudo.splitlines():
        try:
            entrada = json.loads(linea_cruda.decode("utf-8"))
        except ValueError:
            continue
        if _valida(entrada):
            entradas.append(entrada)
    return entradas


def linea(entrada):
    error = entrada["tipo"] + (": " + entrada["mensaje"] if entrada["mensaje"] else "")
    return "%s %s (%s): %s" % (entrada["momento"], entrada["hook"], entrada.get("evento") or "sin evento", error)


def _vista(raiz):
    try:
        with open(_ruta(raiz, capas.FALLAS_VISTAS), "rb") as archivo:
            ultima, *sueltas = archivo.read().decode("ascii").split("\n")
    except (OSError, ValueError):
        return None, set()
    return ultima.strip(), {identidad.strip() for identidad in sueltas}


def _vistas(ids, ultima, sueltas):
    return set(ids[:ids.index(ultima) + 1] if ultima in ids else ()) | sueltas


def _marca(ids, vistas):
    hasta = 0
    while hasta < len(ids) and ids[hasta] in vistas:
        hasta += 1
    return "\n".join([ids[hasta - 1] if hasta else ""] + [identidad for identidad in ids[hasta:] if identidad in vistas])


def _le_toca(entrada, sesion):
    return sesion is None or entrada.get("sesion") in (None, sesion)


def _texto(nuevas):
    mostradas = nuevas[-LINEAS_DEL_AVISO:]
    partes = [AVISO % (len(nuevas), "falla" if len(nuevas) == 1 else "fallas")]
    partes += ["- " + linea(entrada) for entrada in mostradas]
    if len(nuevas) > len(mostradas):
        partes.append("- y %d más antiguas" % (len(nuevas) - len(mostradas)))
    partes.append(CIERRE)
    return "\n".join(partes)


def _a_la_persona(nuevas):
    return A_LA_PERSONA % ("una falla" if len(nuevas) == 1 else "%d fallas" % len(nuevas))


def _sin_ver(raiz, sesion):
    entradas = leer(raiz) or []
    ids = [entrada["id"] for entrada in entradas]
    vistas = _vistas(ids, *_vista(raiz))
    return ids, vistas, [entrada for entrada in entradas if entrada["id"] not in vistas and _le_toca(entrada, sesion)]


def _aviso(raiz, marcar, sesion, decir=_texto):
    try:
        sesion = _sesion_valida(sesion)
        ids, vistas, nuevas = _sin_ver(raiz, sesion)
        if nuevas and marcar:
            with _candado(raiz):
                ids, vistas, nuevas = _sin_ver(raiz, sesion)
                if nuevas:
                    try:
                        marca = _marca(ids, vistas | {entrada["id"] for entrada in nuevas}).encode("ascii")
                        archivos.con_paciencia(lambda: archivos.reemplazar(_ruta(raiz, capas.FALLAS_VISTAS), marca))
                    except OSError:
                        pass
        return decir(nuevas) if nuevas else None
    except Exception:
        return None


def aviso_de_inicio(raiz, sesion=None):
    return _aviso(raiz, True, sesion)


def aviso_sin_marcar(raiz, sesion=None):
    return _aviso(raiz, False, sesion)


def para_la_persona(raiz, marcar):
    return _aviso(raiz, marcar, None, _a_la_persona)


def vaciar(raiz):
    for relativa in (capas.FALLAS_DE_HOOKS, capas.FALLAS_VISTAS):
        try:
            os.remove(_ruta(raiz, relativa))
        except FileNotFoundError:
            pass
    return "%s, vacío" % capas.FALLAS_DE_HOOKS
