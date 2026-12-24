import sys

sys.dont_write_bytecode = True

import collections
import json
import os
import re
import time
import uuid

import config_loader
from odd_ws import bloqueos as registro_de_bloqueos
from odd_ws import capas as convencion
from odd_ws import entregas
from odd_ws import fallas
from odd_ws import hosts
from odd_ws import sesiones
from odd_ws.archivos import reemplazar
from odd_ws.capacidades import FIN_TURNO
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, cargar_por_ruta, clave_foto, correr_hook, host_de, id_valido,
                          plazo_de, raiz_de_instancia)
from odd_ws.eventos import FinTurno, InicioTurno, Permitir, Seguir

EMITE = {FIN_TURNO: (Seguir,)}
TURNOS = convencion.ESTADO + "/turnos"
MANIFIESTO = "manifiesto.json"
RENOMBRE = b"2"
CAMPOS_ANTES_DE_LA_RUTA = {b"1": 8, RENOMBRE: 9, b"u": 10, b"?": 1}
CABEZA = b"# branch.oid "
MARCAS_DEL_WRITER = (".foto", ".nuevo")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
NO_ES_TUYO = "si este cambio no es tuyo, avísale al usuario y no lo toques"
EDICION = "{{host:edicion}}"
EDICION_POR_DEFECTO = "la herramienta de edición"
INICIO_EN_CURSO = ".inicio"
YA_ANOTADA = "anotada"
SIN_FOTO = ("revisar-turno: este turno no tiene la foto de su inicio (el hook del inicio no la terminó), así que sus cambios en "
            "archivos de capa quedaron sin revisar; el detalle sale en /odd-ws:doctor, en el ítem hooks-fallas. Díselo al usuario en "
            "una línea y termina el turno.")
CORTADA = "la foto del inicio del turno no terminó: el hook se cortó antes de completarla"
GRADUAR = ".graduar"
INICIO_DEL_TURNO = "inicio.json"
CORRECCION = "fix("
REPETIDO = 2
PROPUESTA_DE_CORRECCION = ("revisar-turno: en este turno entró una corrección que se puede graduar a regla con /odd-ws:graduar, para "
                           "que el error no se repita: %s.")
PROPUESTA_DE_BLOQUEO = ("revisar-turno: en este turno guard-comandos bloqueó lo mismo más de una vez: %s. Si no debe repetirse, que "
                        "quede como memoria del proyecto, y /odd-ws:cerrar memorias la gradúa a regla; no con /odd-ws:graduar, que "
                        "es para un error en el código.")
CIERRE_DE_LA_PROPUESTA = ("Propónselo al usuario en una línea al final de tu respuesta y no corras ninguna skill: solo las invoca el "
                          "usuario.")

_CIERRE = []
_CABEZAS = {}


def _cierre():
    if not _CIERRE:
        import writer_stop
        _CIERRE.append(writer_stop)
    return _CIERRE[0]


def _verificar_capa():
    return _cierre()._verificar_capa()


def carpeta_del_turno(raiz, sesion):
    return os.path.join(raiz, TURNOS, sesion)


def _en_curso(raiz, sesion):
    return carpeta_del_turno(raiz, sesion) + INICIO_EN_CURSO


def _borrar(carpeta):
    try:
        os.rmdir(carpeta)
    except FileNotFoundError:
        pass
    except OSError:
        import shutil

        shutil.rmtree(carpeta, ignore_errors=True)


def _marcar_anotada(marca):
    try:
        with open(os.path.join(marca, YA_ANOTADA), "wb"):
            pass
    except OSError:
        pass


def _arriba(carpeta, limite):
    if os.path.exists(os.path.join(carpeta, ".git")):
        return carpeta
    r = _cierre()._git(carpeta, "rev-parse", "--show-toplevel", limite=limite)
    arriba = os.fsdecode(r.stdout).strip() if r.returncode == 0 else ""
    return arriba or None


def _absoluta(arriba, relativa):
    try:
        return os.path.normpath(os.path.join(arriba, os.fsdecode(relativa)))
    except (UnicodeDecodeError, ValueError):
        return None


def _estado(carpeta, arriba, limite):
    r = _cierre()._git(carpeta, "--no-optional-locks", "status", "--porcelain=v2", "--branch", "--no-ahead-behind", "-z", "-uall",
                       "--", ".", limite=limite)
    if r.returncode != 0:
        return [], None
    rutas, cabeza, campos, i = [], None, r.stdout.split(b"\0"), 0
    while i < len(campos):
        registro = campos[i]
        i += 1
        if registro.startswith(CABEZA):
            oid = registro[len(CABEZA):].decode("ascii", "replace")
            cabeza = oid if COMMIT_RE.fullmatch(oid) else None
            continue
        antes = CAMPOS_ANTES_DE_LA_RUTA.get(registro[:1])
        if antes is None:
            continue
        if registro[:1] == RENOMBRE:
            i += 1
        trozos = registro.split(b" ", antes)
        if len(trozos) <= antes or not trozos[antes] or trozos[antes].endswith(b"/"):
            continue
        ruta = _absoluta(arriba, trozos[antes])
        if ruta is not None:
            rutas.append(ruta)
    return rutas, cabeza


def _avanzo(carpeta, viejo, nuevo, limite):
    if not (isinstance(viejo, str) and COMMIT_RE.fullmatch(viejo)) or nuevo is None or nuevo == viejo:
        return False
    return _cierre()._git(carpeta, "merge-base", "--is-ancestor", viejo, nuevo, limite=limite).returncode == 0


def _commiteados(carpeta, arriba, viejo, nuevo, limite):
    r = _cierre()._git(carpeta, "--no-optional-locks", "diff", "--name-only", "--no-relative", "-z", viejo, nuevo, "--", ".",
                       limite=limite)
    if r.returncode != 0:
        return []
    return [ruta for ruta in (_absoluta(arriba, relativa) for relativa in r.stdout.split(b"\0") if relativa) if ruta is not None]


def _arboles(repo):
    return [repo["path"], *repo.get("worktrees", [])]


def _con_reglas(config, capa):
    if _verificar_capa()._paquetes_de(config, capa):
        return True
    archivo = os.path.join(config["raiz"], convencion.chequeo(capa))
    if not os.path.isfile(archivo):
        return False
    try:
        reglas = getattr(cargar_por_ruta(archivo, "revisar_turno_modulo_%s" % capa), "REGLAS", None)
    except (Exception, SystemExit):
        return True
    return not isinstance(reglas, (tuple, list)) or bool(reglas)


def _se_tocan(una, otra):
    return config_loader._dentro(una, otra) or config_loader._dentro(otra, una)


def _raices(config):
    capas = [nombre for nombre in config["layers"] if _con_reglas(config, nombre)]
    claves = {clave for nombre in capas for clave in config["layers"][nombre].get("repos") or []}
    vigiladas = [config_loader.canonica(arbol) for clave in claves for arbol in _arboles(config["repos"][clave])]
    if any(config["layers"][nombre].get("workshop") for nombre in capas):
        vigiladas.append(config_loader.canonica(config["raiz"]))
    todas = [arbol for repo in config["repos"].values() for arbol in _arboles(repo)] + [config["raiz"]]
    return [carpeta for carpeta in todas if any(_se_tocan(config_loader.canonica(carpeta), otra) for otra in vigiladas)]


def _arboles_del_ticket(config, sesion):
    relativa = sesiones.ticket_guardado(config["raiz"], sesion)
    partes = relativa.split("/") if relativa is not None else []
    if len(partes) != 2 or partes[0] != convencion.TICKETS or partes[1] not in entregas.activos(config["raiz"]):
        return None
    texto = entregas._texto_del_ticket(config["raiz"], partes[1])
    carpetas = (entregas._carpeta(fragmento) for fragmento in entregas.fragmentos(texto))
    duenos = (config_loader.repo_de(carpeta, config) for carpeta in carpetas if carpeta)
    arboles = {config_loader.canonica(dueno.arbol) for dueno in duenos if dueno is not None}
    return arboles | {config_loader.canonica(config["raiz"])} if arboles else None


def _candidatos(config, raices, cabezas, limite):
    vistos, candidatos, actuales = set(), [], {}
    for carpeta in raices:
        arriba = _arriba(carpeta, limite) if os.path.isdir(carpeta) else None
        if arriba is None:
            continue
        rutas, nuevo = _estado(carpeta, arriba, limite)
        id_carpeta = config_loader.canonica(carpeta)
        actuales[id_carpeta] = _CABEZAS[id_carpeta] = nuevo
        viejo = cabezas.get(id_carpeta)
        if _avanzo(carpeta, viejo, nuevo, limite):
            rutas += _commiteados(carpeta, arriba, viejo, nuevo, limite)
        else:
            viejo = None
        for ruta in rutas:
            clave = config_loader.canonica(ruta)
            if clave in vistos or not os.path.isfile(ruta):
                continue
            vistos.add(clave)
            if config_loader.clasificar(ruta, config) is not None:
                candidatos.append((ruta, viejo))
    return candidatos, actuales


def _leer(ruta):
    try:
        with open(ruta, "rb") as f:
            return f.read()
    except OSError:
        return None


def _entrada(ruta, destino, tope):
    try:
        grande = os.path.getsize(ruta) > tope
    except OSError:
        return None
    if grande:
        return {"ruta": ruta, "foto": None}
    contenido = _leer(ruta)
    if contenido is None:
        return None
    nombre = clave_foto(ruta) + ".foto"
    with open(os.path.join(destino, nombre), "xb") as f:
        f.write(contenido)
    return {"ruta": ruta, "foto": nombre}


def _sacar_foto(raiz, sesion, turno, archivos, cabezas, raices, ticket):
    carpeta = carpeta_del_turno(raiz, sesion)
    padre = os.path.dirname(carpeta)
    os.makedirs(padre, exist_ok=True)
    temporal = os.path.join(padre, "%s.%s.tmp" % (sesion, uuid.uuid4().hex))
    os.mkdir(temporal)
    try:
        tope = _verificar_capa().TOPE_BYTES
        entradas = [entrada for entrada in (_entrada(ruta, temporal, tope) for ruta in archivos) if entrada is not None]
        datos = {"sesion": sesion, "turno": turno if isinstance(turno, str) else None,
                 "momento": time.strftime("%Y-%m-%dT%H:%M:%S"), "cabezas": cabezas, "archivos": entradas,
                 "raices": [config_loader.canonica(carpeta) for carpeta in raices], "ticket": ticket}
        with open(os.path.join(temporal, MANIFIESTO), "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
        os.rename(temporal, carpeta)
    except BaseException:
        _borrar(temporal)
        raise
    _verificar_capa()._podar(padre, sesion)


def _config(evento, raiz):
    if not id_valido(evento.sesion):
        return None
    if raiz is None:
        raiz = raiz_de_instancia(os.environ, evento.cwd or os.getcwd())
    if raiz is None:
        return None
    estado = config_loader.estado(raiz)
    if estado.tipo != "ok" or config_loader.hook_apagado(estado.raiz, "revisar_turno"):
        return None
    return estado.config


def _inicio(evento, raiz, limite):
    if evento.agente or evento.id_agente:
        return
    config = _config(evento, raiz)
    if config is None:
        return
    sesiones.tocar(config["raiz"], evento.sesion)
    _foto_del_inicio(config, evento, limite)
    _anotar_el_inicio(config, evento.sesion, limite)


def _foto_del_inicio(config, evento, limite):
    if os.path.isdir(carpeta_del_turno(config["raiz"], evento.sesion)):
        return
    ticket = sesiones.ticket_guardado(config["raiz"], evento.sesion)
    arboles = _arboles_del_ticket(config, evento.sesion)
    raices = [carpeta for carpeta in _raices(config) if arboles is None or config_loader.canonica(carpeta) in arboles]
    marca = _en_curso(config["raiz"], evento.sesion)
    _borrar(marca)
    if not raices:
        _verificar_capa()._podar(os.path.join(config["raiz"], TURNOS), evento.sesion)
        return
    os.makedirs(marca)
    try:
        candidatos, cabezas = _candidatos(config, raices, {}, limite)
        _sacar_foto(config["raiz"], evento.sesion, evento.turno, [ruta for ruta, _ in candidatos], cabezas, raices, ticket)
    except (Exception, SystemExit):
        _marcar_anotada(marca)
        raise
    _borrar(marca)


def _registro_del_inicio(raiz, sesion):
    return os.path.join(raiz, TURNOS, sesion + GRADUAR)


def _bloqueos(raiz):
    return os.path.join(raiz, *convencion.BLOQUEOS.split("/"))


def _cabeza(carpeta, limite):
    if not os.path.isdir(carpeta):
        return None
    vista = _CABEZAS.get(config_loader.canonica(carpeta))
    if vista is not None:
        return vista
    r = _cierre()._git(carpeta, "rev-parse", "--verify", "--quiet", "HEAD^{commit}", limite=limite)
    oid = r.stdout.decode("ascii", "replace").strip()
    return oid if r.returncode == 0 and COMMIT_RE.fullmatch(oid) else None


def _anotar_el_inicio(config, sesion, limite):
    if not config_loader.es_controles(config["raiz"]):
        return
    archivo = os.path.join(_registro_del_inicio(config["raiz"], sesion), INICIO_DEL_TURNO)
    if os.path.isfile(archivo):
        return
    arboles = []
    for clave, repo in config["repos"].items():
        for arbol in _arboles(repo):
            cabeza = _cabeza(arbol, limite)
            if cabeza:
                arboles.append({"repo": clave, "ruta": arbol, "cabeza": cabeza})
    try:
        tamano = os.path.getsize(_bloqueos(config["raiz"]))
    except OSError:
        tamano = 0
    datos = {"momento": time.time(), "arboles": arboles, "bloqueos": tamano}
    os.makedirs(os.path.dirname(archivo), exist_ok=True)
    reemplazar(archivo, json.dumps(datos, ensure_ascii=True).encode("ascii"))


def _tomar_el_inicio(raiz, sesion):
    carpeta = _registro_del_inicio(raiz, sesion)
    if not os.path.isdir(carpeta):
        return None
    try:
        with open(os.path.join(carpeta, INICIO_DEL_TURNO), "rb") as f:
            datos = json.loads(f.read())
    except (OSError, ValueError):
        datos = None
    _borrar(carpeta)
    return datos if isinstance(datos, dict) else None


def _toca_codigo(carpeta, commit, limite):
    r = _cierre()._git(carpeta, "diff-tree", "--no-commit-id", "--name-only", "-r", "-z", "--root", commit, limite=limite)
    rutas = [os.fsdecode(ruta) for ruta in r.stdout.split(b"\0") if ruta] if r.returncode == 0 else []
    return any(os.path.splitext(ruta)[1].lower() not in config_loader.EXTENSIONES_DE_DOCS for ruta in rutas)


def _correcciones(inicio, limite):
    momento = inicio.get("momento")
    if not isinstance(momento, (int, float)) or isinstance(momento, bool):
        return []
    vistos, salida = set(), []
    for arbol in inicio.get("arboles") or []:
        if not isinstance(arbol, dict) or not isinstance(arbol.get("ruta"), str):
            continue
        ruta, viejo = arbol["ruta"], arbol.get("cabeza")
        nuevo = _cabeza(ruta, limite)
        if not _avanzo(ruta, viejo, nuevo, limite):
            continue
        r = _cierre()._git(ruta, "log", "--no-merges", "--reverse", "--format=%H%x00%ct%x00%s", "%s..%s" % (viejo, nuevo),
                           limite=limite)
        for registro in r.stdout.decode("utf-8", "replace").splitlines() if r.returncode == 0 else []:
            partes = registro.split("\0")
            if len(partes) != 3 or partes[0] in vistos:
                continue
            commit, cuando, asunto = partes
            vistos.add(commit)
            if asunto.startswith(CORRECCION) and cuando.isdigit() and int(cuando) >= int(momento) and _toca_codigo(ruta, commit, limite):
                salida.append("%s en %s: «%s»" % (commit[:7], arbol.get("repo"), asunto))
    return salida


def _bloqueos_repetidos(raiz, sesion, desde):
    cuenta = collections.Counter(linea["clave"] for linea in registro_de_bloqueos.del_turno(raiz, desde)
                                 if linea.get("sesion") == sesion and registro_de_bloqueos.es_bloqueo(linea))
    return sorted((clave, n) for clave, n in cuenta.items() if n >= REPETIDO)


def _propuestas(config, sesion, inicio, limite):
    lineas = []
    correcciones = _correcciones(inicio, limite)
    if correcciones:
        lineas.append(PROPUESTA_DE_CORRECCION % "; ".join(correcciones))
    repetidos = _bloqueos_repetidos(config["raiz"], sesion, inicio.get("bloqueos"))
    if repetidos:
        lineas.append(PROPUESTA_DE_BLOQUEO % ", ".join("%s %d veces" % par for par in repetidos))
    return lineas + [CIERRE_DE_LA_PROPUESTA] if lineas else []


def _con_la_propuesta(decision, config, evento, inicio, limite):
    if inicio is None or evento.continuado or not config_loader.es_controles(config["raiz"]):
        return decision
    try:
        lineas = _propuestas(config, evento.sesion, inicio, limite)
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", _payload(evento, FinTurno.__name__), error, config["raiz"])
        return decision
    if not lineas:
        return decision
    texto = "\n".join(lineas)
    return Seguir(decision.motivo + "\n" + texto) if isinstance(decision, Seguir) else Seguir(texto)


def _chequear(archivos, config, limite):
    verificar, describir = _verificar_capa(), _cierre()._describir
    bloqueos, avisos = [], []
    for ruta, anterior, viejo in archivos:
        try:
            resultado = verificar.verificar_archivo(ruta, config, limite, aislar_la_capa=True, contra=viejo, antes=anterior)
            if resultado is None:
                continue
            hallazgos = resultado[1]
        except (Exception, SystemExit):
            continue
        for h in hallazgos:
            (bloqueos if h.get("modo") == "bloqueo" else avisos).append(dict(h, texto=describir(h, ruta), ruta=ruta))
    return bloqueos, avisos


def _en_manos_de_un_writer(raiz, sesion):
    carpeta = os.path.join(raiz, convencion.ESTADO_WRITERS, sesion)
    claves = set()
    try:
        for nombre in os.listdir(carpeta):
            if nombre.endswith(".fotos"):
                marcas = os.listdir(os.path.join(carpeta, nombre))
                claves.update(os.path.splitext(f)[0] for f in marcas if f.endswith(MARCAS_DEL_WRITER))
    except OSError:
        pass
    return claves


def _sumadas(config, sesion, manifiesto):
    if "ticket" not in manifiesto or sesiones.ticket_guardado(config["raiz"], sesion) == manifiesto["ticket"]:
        return set()
    arboles = _arboles_del_ticket(config, sesion)
    return {config_loader.canonica(carpeta) for carpeta in _raices(config)} if arboles is None else arboles


def _cambiados(config, carpeta, limite, segundo_plano):
    with open(os.path.join(carpeta, MANIFIESTO), encoding="utf-8") as f:
        manifiesto = json.load(f)
    sin_foto = {clave_foto(entrada["ruta"]) for entrada in manifiesto["archivos"] if not entrada.get("foto")}
    cabezas, del_inicio = manifiesto.get("cabezas"), manifiesto.get("raices")
    sumadas = _sumadas(config, os.path.basename(carpeta), manifiesto)
    raices = [carpeta for carpeta in _raices(config) if not isinstance(del_inicio, list)
              or config_loader.canonica(carpeta) in del_inicio or config_loader.canonica(carpeta) in sumadas]
    candidatos, _ = _candidatos(config, raices, cabezas if isinstance(cabezas, dict) else {}, limite)
    ocupados = _en_manos_de_un_writer(config["raiz"], os.path.basename(carpeta)) if segundo_plano else set()
    cambiados = []
    for ruta, viejo in candidatos:
        if ocupados and {clave_foto(ruta), clave_foto(os.path.realpath(ruta))} & ocupados:
            continue
        base, foto = _cierre()._base_del_archivo(carpeta, ruta)
        if base == "foto":
            anterior = _leer(foto)
            if anterior is not None and anterior != _leer(ruta):
                cambiados.append((ruta, anterior, viejo))
        elif clave_foto(ruta) not in sin_foto:
            cambiados.append((ruta, None, viejo))
    return cambiados


def _razon(bloqueos, avisos, host, raiz):
    textos = getattr(hosts.adaptador(host), "TEXTOS", {})
    partes = ["revisar-turno: todavía no cierres el turno. Estos archivos de capa cambiaron en este turno, sin importar cómo se "
              "escribieron, y tienen chequeos de capa en bloqueo; corrígelos con %s (es tu única vuelta):"
              % textos.get(EDICION, EDICION_POR_DEFECTO)]
    partes += ["- " + h["texto"] for h in bloqueos] + [_verificar_capa().calibracion.si_se_equivoca(bloqueos, raiz)]
    if avisos:
        partes.append("Avisos (no bloquean; corrígelos si son tuyos):")
        partes += ["- " + h["texto"] for h in avisos]
    partes.append("El chequeo no distingue quién escribió cada cambio: %s." % NO_ES_TUYO)
    return "\n".join(partes)


def _ya_lo_dijo(hallazgo, evento, raiz):
    if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(hallazgo["id"]), evento.ultimo_mensaje or "", re.IGNORECASE):
        return False
    disparos = _verificar_capa().disparos
    return hallazgo["id"] in disparos.leer_ultimos(disparos.archivo_de_ultimos(raiz, evento.sesion, "principal", hallazgo["ruta"]))[1]


def _revisar(config, carpeta, limite, host, evento):
    bloqueos, avisos = _chequear(_cambiados(config, carpeta, limite, evento.segundo_plano is True), config, limite)
    bloqueos = [h for h in bloqueos if not _ya_lo_dijo(h, evento, config["raiz"])]
    return Seguir(_razon(bloqueos, avisos, host, config["raiz"])) if bloqueos else Permitir()


def _payload(evento, nombre):
    payload = {"hook_event_name": nombre, "cwd": getattr(evento, "cwd", None)}
    if id_valido(getattr(evento, "sesion", None)):
        payload["session_id"] = evento.sesion
    return payload


def _sin_foto(evento, raiz):
    marca = _en_curso(raiz, evento.sesion)
    if not os.path.isdir(marca):
        return Permitir()
    anotada = os.path.exists(os.path.join(marca, YA_ANOTADA))
    _borrar(marca)
    if not anotada:
        fallas.anotar("revisar_turno", _payload(evento, InicioTurno.__name__), RuntimeError(CORTADA), raiz)
    return Permitir() if evento.continuado else Seguir(SIN_FOTO)


def _fin(evento, raiz, limite, host):
    config = _config(evento, raiz)
    if config is None:
        return Permitir()
    inicio = _tomar_el_inicio(config["raiz"], evento.sesion)
    return _con_la_propuesta(_revision_del_fin(config, evento, limite, host), config, evento, inicio, limite)


def _revision_del_fin(config, evento, limite, host):
    carpeta = carpeta_del_turno(config["raiz"], evento.sesion)
    if not os.path.isdir(carpeta):
        return _sin_foto(evento, config["raiz"])
    _borrar(_en_curso(config["raiz"], evento.sesion))
    decision = Permitir()
    try:
        if not evento.continuado:
            decision = _revisar(config, carpeta, limite, host, evento)
    finally:
        if not isinstance(decision, Seguir):
            _borrar(carpeta)
    return decision


def decidir(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    limite = time.monotonic() + plazo
    _CABEZAS.clear()
    try:
        if isinstance(evento, InicioTurno):
            _inicio(evento, raiz, limite)
        elif isinstance(evento, FinTurno):
            return _fin(evento, raiz, limite, host)
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", _payload(evento, type(evento).__name__), error, raiz)
    return Permitir()


def correr(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    try:
        return hosts.atender(host, evento, lambda leido: decidir(leido, raiz, plazo, host))
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", evento, error, raiz)
        return SILENCIO


def main():
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(crudo, plazo=plazo, host=host), hook="revisar_turno")


if __name__ == "__main__":
    sys.exit(main())
