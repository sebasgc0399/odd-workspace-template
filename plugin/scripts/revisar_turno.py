import sys

sys.dont_write_bytecode = True

import collections
import functools
import json
import os
import re
import subprocess
import time
import uuid

import config_loader
from odd_ws import capas as convencion
from odd_ws import entregas
from odd_ws import fallas
from odd_ws import hosts
from odd_ws import raiz_del_plugin
from odd_ws import sesiones
from odd_ws import sin_python
from odd_ws.capacidades import FIN_TURNO
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, buscar_instancia, cargar_por_ruta, clave_foto, correr_hook, host_de,
                          id_valido, plazo_de)
from odd_ws.eventos import FinTurno, InicioTurno, Permitir, Seguir

EMITE = {FIN_TURNO: (Seguir,)}
TURNOS = convencion.ESTADO + "/turnos"
POCAS_CARPETAS = 3
HILOS = 8
MUCHOS = 200
PARA_EL_AVISO = 5
MANIFIESTO = "manifiesto.json"
RENOMBRE = b"2"
SIN_TRACKEAR = b"?"
CAMPOS_ANTES_DE_LA_RUTA = {b"1": 8, RENOMBRE: 9, b"u": 10, SIN_TRACKEAR: 1}
CABEZA = b"# branch.oid "
MARCAS_DEL_WRITER = (".foto", ".nuevo")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
LO_RESUELVE_EL_AGENTE = "corrige él ahora; si necesita algo de ti, te lo pregunta."
CON_UNA_REGLA_SIN_CUMPLIR = "odd-ws: el agente quiso cerrar el turno con una regla sin cumplir. La " + LO_RESUELVE_EL_AGENTE
ES_TU_UNICA_VUELTA = "Agente: corrígelo con %s, es tu única vuelta. Si ese cambio no es tuyo, no lo toques y avísale al usuario."
SIN_REPETIR = "Si ya se lo dijiste, no lo repitas: cierra con una línea que diga qué regla sigue saltando y en qué archivo."
EDICION = "{{host:edicion}}"
EDICION_POR_DEFECTO = "la herramienta de edición"
INICIO_EN_CURSO = ".inicio"
YA_ANOTADA = "anotada"
ROTA_A_MITAD = "config-rota"
SIN_FOTO = ("revisar-turno: este turno no tiene la foto de su inicio (el hook del inicio no la terminó), así que sus cambios en "
            "archivos de capa quedaron sin revisar; el detalle sale en /odd-ws:doctor, en el ítem hooks-fallas. Díselo al usuario en "
            "una línea y termina el turno.")
POR_QUE = " Por qué: %s."
LA_MAS_LLENA = "la carpeta con más archivos es %s (%d): si no es código tuyo, como node_modules, agrégala al .gitignore"
SIN_PLAZO = "%s: hay %d archivos con cambios o sin agregar a git, y " + LA_MAS_LLENA
CORTADA = "la foto del inicio del turno no terminó: el hook se cortó antes de completarla"
SIN_REVISAR = ("revisar-turno: hay cambios de este turno que quedaron sin revisar con las reglas de su capa. Díselo al usuario en una línea "
               "antes de terminar el turno:")
SIN_MIRAR = "git falló en %s y lo que cambió ahí quedó sin revisar: %s"
FOTO_ILEGIBLE = "no se pudo leer la foto de %s: lo que cambió ahí quedó sin revisar"
REGLAS_ROTAS = ("odd-ws: el agente quiso cerrar el turno, pero en él cambió el código de unas reglas y hay algunas que ya no corren. Lo "
                + LO_RESUELVE_EL_AGENTE + "\n" + ES_TU_UNICA_VUELTA)

Cambio = collections.namedtuple("Cambio", "ruta arriba viejo sin_trackear")

_CIERRE = []


class SinPlazo(subprocess.TimeoutExpired):
    def __str__(self):
        return self.cmd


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


def _marcar_anotada(marca, motivo):
    try:
        with open(os.path.join(marca, YA_ANOTADA), "w", encoding="utf-8") as f:
            f.write(motivo)
    except OSError:
        pass


def _al_fallar(evento, config):
    payload = _payload(evento, type(evento).__name__)
    return lambda motivo: fallas.anotar_una_vez("revisar_turno", payload, RuntimeError(motivo), config["raiz"])


def _sin_mirar(carpeta, r):
    return SIN_MIRAR % (carpeta, os.fsdecode(r.stderr).strip())


def _arriba(carpeta, limite, al_fallar):
    if os.path.exists(os.path.join(carpeta, ".git")):
        return carpeta
    r = _cierre()._git(carpeta, "rev-parse", "--show-toplevel", limite=limite)
    if r.returncode != 0 and config_loader.raiz_principal(carpeta) is not None:
        al_fallar(_sin_mirar(carpeta, r))
    arriba = os.fsdecode(r.stdout).strip() if r.returncode == 0 else ""
    return arriba or None


def _absoluta(arriba, relativa):
    try:
        return os.path.normpath(os.path.join(arriba, os.fsdecode(relativa)))
    except ValueError:
        return None


def _estado(carpeta, arriba, limite, al_fallar):
    r = _cierre()._git(carpeta, "--no-optional-locks", "status", "--porcelain=v2", "--branch", "--no-ahead-behind", "-z", "-uall",
                       "--", ".", limite=limite)
    if r.returncode != 0:
        al_fallar(_sin_mirar(carpeta, r))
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
            rutas.append((ruta, registro[:1] == SIN_TRACKEAR))
    return rutas, cabeza


def _avanzo(carpeta, viejo, nuevo, limite, al_fallar):
    if not (isinstance(viejo, str) and COMMIT_RE.fullmatch(viejo)) or nuevo is None or nuevo == viejo:
        return False
    r = _cierre()._git(carpeta, "merge-base", "--is-ancestor", viejo, nuevo, limite=limite)
    if r.returncode not in (0, 1):
        al_fallar(_sin_mirar(carpeta, r))
    return r.returncode == 0


def _commiteados(carpeta, arriba, viejo, nuevo, limite, al_fallar):
    r = _cierre()._git(carpeta, "--no-optional-locks", "diff", "--name-only", "--no-relative", "-z", viejo, nuevo, "--", ".",
                       limite=limite)
    if r.returncode != 0:
        al_fallar(_sin_mirar(carpeta, r))
        return []
    return [(ruta, False) for ruta in (_absoluta(arriba, relativa) for relativa in r.stdout.split(b"\0") if relativa) if ruta is not None]


def _arboles(repo):
    return [repo["path"], *repo.get("worktrees", [])]


def _con_reglas(config, capa):
    errores = []
    if _verificar_capa()._paquetes_de(config, capa, errores) or errores:
        return True
    archivo = _archivo_de_chequeos(config, capa)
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


def _mirar(carpeta, cabezas, limite, al_fallar):
    arriba = _arriba(carpeta, limite, al_fallar) if os.path.isdir(carpeta) else None
    if arriba is None:
        return None
    rutas, nuevo = _estado(carpeta, arriba, limite, al_fallar)
    id_carpeta = config_loader.canonica(carpeta)
    viejo = cabezas.get(id_carpeta)
    if _avanzo(carpeta, viejo, nuevo, limite, al_fallar):
        rutas = rutas + _commiteados(carpeta, arriba, viejo, nuevo, limite, al_fallar)
    else:
        viejo = None
    return id_carpeta, nuevo, [Cambio(ruta, arriba, viejo, sin_trackear) for ruta, sin_trackear in rutas]


def _miradas(raices, cabezas, limite, al_fallar):
    if len(raices) <= POCAS_CARPETAS:
        return [_mirar(carpeta, cabezas, limite, al_fallar) for carpeta in raices]
    from concurrent.futures import ThreadPoolExecutor

    _cierre()
    with ThreadPoolExecutor(max_workers=HILOS) as pool:
        return list(pool.map(lambda carpeta: _mirar(carpeta, cabezas, limite, al_fallar), raices))


def _la_mas_llena(cambios):
    cuantos = collections.Counter()
    for cambio in cambios:
        carpeta, arriba = os.path.dirname(cambio.ruta), len(os.path.normpath(cambio.arriba))
        while len(carpeta) > arriba:
            cuantos[carpeta] += 1
            carpeta = os.path.dirname(carpeta)
    llenas = [carpeta for carpeta, n in cuantos.items() if n * 2 > len(cambios)] or [max(cuantos, key=cuantos.get, default=cambios[0].arriba)]
    carpeta = max(llenas, key=len)
    return carpeta, cuantos.get(carpeta, len(cambios))


def _a_tiempo(limite, cambios):
    if time.monotonic() > limite:
        raise SinPlazo(SIN_PLAZO % (_verificar_capa().SIN_TIEMPO, len(cambios), *_la_mas_llena(cambios)), 0)


def _candidatos(config, raices, cabezas, limite, al_fallar):
    vistos, candidatos, actuales = set(), [], {}
    miradas = _miradas(raices, cabezas, limite, al_fallar)
    todos = [cambio for mirada in miradas if mirada is not None for cambio in mirada[2]]
    for mirada in miradas:
        if mirada is None:
            continue
        id_carpeta, nuevo, cambios = mirada
        actuales[id_carpeta] = nuevo
        for cambio in cambios:
            _a_tiempo(limite, todos)
            clave = config_loader.canonica(cambio.ruta)
            if clave in vistos or not os.path.isfile(cambio.ruta):
                continue
            vistos.add(clave)
            if config_loader.clasificar(cambio.ruta, config) is not None:
                candidatos.append(cambio)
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


def _archivo_de_chequeos(config, capa):
    return os.path.normpath(os.path.join(config["raiz"], convencion.chequeo(capa)))


def _huellas(config):
    contenidos = {capa: _leer(_archivo_de_chequeos(config, capa)) for capa in config["layers"]}
    return {capa: None if crudo is None else _verificar_capa().calibracion.huella(crudo) for capa, crudo in contenidos.items()}


def _sacar_foto(raiz, sesion, turno, candidatos, cabezas, raices, ticket, chequeos, limite):
    carpeta = carpeta_del_turno(raiz, sesion)
    padre = os.path.dirname(carpeta)
    os.makedirs(padre, exist_ok=True)
    temporal = os.path.join(padre, "%s.%s.tmp" % (sesion, uuid.uuid4().hex))
    os.mkdir(temporal)
    try:
        tope = _verificar_capa().TOPE_BYTES
        entradas = []
        for cambio in candidatos:
            _a_tiempo(limite, candidatos)
            entradas.append(_entrada(cambio.ruta, temporal, tope))
        datos = {"sesion": sesion, "turno": turno if isinstance(turno, str) else None,
                 "momento": time.strftime("%Y-%m-%dT%H:%M:%S"), "empezo": int(time.time()), "cabezas": cabezas,
                 "archivos": [entrada for entrada in entradas if entrada is not None],
                 "raices": [config_loader.canonica(carpeta) for carpeta in raices], "ticket": ticket, "chequeos": chequeos}
        with open(os.path.join(temporal, MANIFIESTO), "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=2)
        os.rename(temporal, carpeta)
    except BaseException:
        _borrar(temporal)
        raise
    _verificar_capa()._podar(padre, sesion)


def _instancia(raiz, cwd):
    if raiz is not None:
        return raiz, None
    busqueda = buscar_instancia(os.environ, cwd or os.getcwd())
    rota = config_loader.con_la_config_rota(busqueda)
    return busqueda.raiz or rota, None if rota is None else busqueda.motivo.removeprefix(config_loader.CONFIG_ROTA % "")


def _es_de_antes_del_cierre(evento, raiz):
    return isinstance(evento, FinTurno) and (evento.continuado or not os.path.isdir(carpeta_del_turno(raiz, evento.sesion)))


def _config(evento, raiz):
    if not id_valido(evento.sesion):
        return None
    raiz, rota = _instancia(raiz, evento.cwd)
    if raiz is None:
        return None
    estado = config_loader.estado(raiz)
    rota = estado.razon if estado.tipo == "rota" else rota
    if rota is not None and not _es_de_antes_del_cierre(evento, raiz):
        fallas.anotar_una_vez("revisar_turno", _payload(evento, type(evento).__name__), ValueError(rota), raiz)
    if rota is not None or estado.tipo != "ok" or config_loader.hook_apagado(estado.raiz, "revisar_turno"):
        return None
    return estado.config


def _inicio(evento, raiz, limite, host):
    if evento.agente or evento.id_agente:
        return
    config = _config(evento, raiz)
    if config is None:
        return
    if host == "codex":
        hosts.adaptador(host).anotar_corrida(config["raiz"], raiz_del_plugin.vigente())
    sesiones.tocar(config["raiz"], evento.sesion)
    _foto_del_inicio(config, evento, limite)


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
        candidatos, cabezas = _candidatos(config, raices, {}, limite, _al_fallar(evento, config))
        _sacar_foto(config["raiz"], evento.sesion, evento.turno, candidatos, cabezas, raices, ticket, _huellas(config), limite)
    except (Exception, SystemExit) as falla:
        _marcar_anotada(marca, POR_QUE % falla if isinstance(falla, SinPlazo) else "")
        raise
    _borrar(marca)


def _agregados(arriba, revision, limite):
    try:
        r = _cierre()._git(arriba, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", revision, limite=limite)
    except (OSError, subprocess.TimeoutExpired):
        return frozenset()
    return frozenset(os.fsdecode(relativa) for relativa in r.stdout.split(b"\0"))


def _previos(limite):
    verificar = _verificar_capa()

    @functools.lru_cache(maxsize=None)
    def modificados(arriba, revision):
        plazo = verificar.TIMEOUT_GIT if limite is None else min(verificar.TIMEOUT_GIT, limite - time.monotonic())
        return verificar.diffs_por_archivo(arriba, revision, plazo) or {}

    agregados = functools.lru_cache(maxsize=None)(lambda arriba, revision: _agregados(arriba, revision, limite))

    def previo(cambio):
        relativa, revision = os.path.relpath(cambio.ruta, cambio.arriba).replace(os.sep, "/"), cambio.viejo or "HEAD"
        diff = None if cambio.sin_trackear else modificados(cambio.arriba, revision).get(relativa)
        if diff is None and not cambio.sin_trackear and relativa not in agregados(cambio.arriba, revision):
            return None
        return {"raiz": cambio.arriba, "rel_git": relativa, "es_nuevo": diff is None, "texto_diff": diff}

    return previo


def _chequear(cambiados, config, limite, desde=None):
    verificar, previo = _verificar_capa(), _previos(limite)
    un_solo_arbol = sum(1 + len(repo.get("worktrees") or []) for repo in config["repos"].values()) == 1
    bloqueos, avisos, por_archivo = [], [], []
    for n, (cambio, anterior) in enumerate(cambiados):
        if limite is not None and time.monotonic() > limite:
            por_archivo += [(pendiente.ruta, [verificar.SIN_TIEMPO]) for pendiente, _ in cambiados[n:]]
            break
        errores = []
        por_archivo.append((cambio.ruta, errores))
        try:
            resultado = verificar.verificar_archivo(cambio.ruta, config, limite, contra=cambio.viejo, errores=errores, previo=previo(cambio),
                                                    antes=anterior, desde=desde)
        except (Exception, SystemExit) as falla:
            errores.append(verificar.motivo_de(falla))
            continue
        nombre = verificar._nombre_sin_git(cambio.ruta, config) if un_solo_arbol and config_loader.repo_de(cambio.ruta, config) else cambio.ruta
        for h in resultado[1] if resultado is not None else ():
            (bloqueos if h.get("modo") == "bloqueo" else avisos).append(dict(h, texto=verificar.en_una_linea(h, nombre)))
    return bloqueos, avisos, por_archivo


def _sin_correr(por_archivo, config, antes):
    verificar = _verificar_capa()
    cambiadas = [capa for capa, huella in _huellas(config).items() if huella is not None and antes.get(capa, huella) != huella]
    rotos = ((_archivo_de_chequeos(config, capa), verificar.modulo_roto(capa, config)) for capa in cambiadas)
    sin_tiempo, del_turno, de_antes = [], [(archivo, [motivo]) for archivo, motivo in rotos if motivo is not None], []
    for ruta, errores in por_archivo:
        for error in errores:
            if error.startswith((verificar.SIN_TIEMPO, verificar.SIN_COMPARAR)):
                grupo = sin_tiempo
            elif error.startswith(verificar.SIN_DIFF):
                grupo = de_antes
            else:
                grupo = del_turno if config_loader.clasificar(ruta, config)[0] in cambiadas else de_antes
            grupo.append((ruta, [error]))
    return [verificar.reglas_sin_correr(grupo) for grupo in (sin_tiempo, del_turno, de_antes)]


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


def _cambiados(config, carpeta, limite, segundo_plano, al_fallar):
    with open(os.path.join(carpeta, MANIFIESTO), encoding="utf-8") as f:
        manifiesto = json.load(f)
    sin_foto = {clave_foto(entrada["ruta"]) for entrada in manifiesto["archivos"] if not entrada.get("foto")}
    cabezas, del_inicio = manifiesto.get("cabezas"), manifiesto.get("raices")
    sumadas = _sumadas(config, os.path.basename(carpeta), manifiesto)
    raices = [carpeta for carpeta in _raices(config) if not isinstance(del_inicio, list)
              or config_loader.canonica(carpeta) in del_inicio or config_loader.canonica(carpeta) in sumadas]
    candidatos, _ = _candidatos(config, raices, cabezas if isinstance(cabezas, dict) else {}, limite, al_fallar)
    ocupados = _en_manos_de_un_writer(config["raiz"], os.path.basename(carpeta)) if segundo_plano else set()
    cambiados = []
    for cambio in candidatos:
        _a_tiempo(limite, candidatos)
        ruta = cambio.ruta
        if ocupados and {clave_foto(ruta), clave_foto(os.path.realpath(ruta))} & ocupados:
            continue
        base, foto = _cierre()._base_del_archivo(carpeta, ruta)
        if base == "foto":
            anterior = _leer(foto)
            if anterior is None:
                al_fallar(FOTO_ILEGIBLE % ruta)
            elif anterior != _leer(ruta):
                cambiados.append((cambio, anterior))
        elif clave_foto(ruta) not in sin_foto:
            cambiados.append((cambio, None))
    return cambiados, manifiesto


def _razon(bloqueos, avisos, edicion):
    verificar, su_texto = _verificar_capa(), _cierre()._su_texto
    partes = [CON_UNA_REGLA_SIN_CUMPLIR, *verificar.con_tope(bloqueos, su_texto),
              ES_TU_UNICA_VUELTA % edicion + " " + verificar.calibracion.si_se_equivoca(bloqueos), SIN_REPETIR]
    if avisos:
        partes += ["Estos solo avisan; corrígelos si son tuyos:", *verificar.con_tope(avisos, su_texto), *verificar.calibracion.por_que_solo_avisan(avisos)]
    return "\n".join(partes)


def _revisar(evento, config, carpeta, limite, host):
    verificar, raiz, al_fallar = _verificar_capa(), config["raiz"], _al_fallar(evento, config)
    try:
        cambiados, manifiesto = _cambiados(config, carpeta, limite, evento.segundo_plano is True, al_fallar)
    except subprocess.TimeoutExpired as falla:
        fallas.anotar("revisar_turno", _payload(evento, FinTurno.__name__), falla, raiz)
        return Seguir("%s\n- %s" % (SIN_REVISAR, falla if isinstance(falla, SinPlazo) else verificar.SIN_TIEMPO))
    bloqueos, avisos, por_archivo = _chequear(cambiados, config, limite, manifiesto.get("empezo"))
    sin_tiempo, del_turno, de_antes = _sin_correr(por_archivo, config, manifiesto.get("chequeos") or {})
    sin_revisar = {motivo: [verificar._nombre_sin_git(ruta, config) for ruta in rutas] for motivo, rutas in {**sin_tiempo, **de_antes}.items()}
    for motivo in verificar.por_anotar(sin_revisar) + verificar.calibracion.sin_freno(avisos):
        al_fallar(motivo)
    edicion = getattr(hosts.adaptador(host), "TEXTOS", {}).get(EDICION, EDICION_POR_DEFECTO)
    partes = [_razon(bloqueos, avisos, edicion)] if bloqueos else []
    partes += ["\n".join([encabezado] + verificar.lista_sin_correr(cuales)) for encabezado, cuales in
               ((REGLAS_ROTAS % edicion, del_turno), (SIN_REVISAR, sin_tiempo)) if cuales]
    if len(cambiados) > MUCHOS and any(verificar.SIN_TIEMPO in motivo for motivo in sin_tiempo):
        partes[-1] += "\n- " + LA_MAS_LLENA % _la_mas_llena([cambio for cambio, _ in cambiados])
    return Seguir("\n\n".join(partes)) if partes else Permitir()


def _payload(evento, nombre):
    payload = {"hook_event_name": nombre, "cwd": getattr(evento, "cwd", None)}
    if id_valido(getattr(evento, "sesion", None)):
        payload["session_id"] = evento.sesion
    return payload


def _sin_foto(evento, raiz):
    marca = _en_curso(raiz, evento.sesion)
    if not os.path.isdir(marca):
        return Permitir()
    anotada = _leer(os.path.join(marca, YA_ANOTADA))
    _borrar(marca)
    if anotada is None:
        fallas.anotar("revisar_turno", _payload(evento, InicioTurno.__name__), RuntimeError(CORTADA), raiz)
    return Permitir() if evento.continuado else Seguir(SIN_FOTO + (anotada or b"").decode("utf-8", "replace"))


def _con_la_config_rota(evento, raiz):
    if not id_valido(evento.sesion):
        return Permitir()
    raiz, _ = _instancia(raiz, evento.cwd)
    estado = config_loader.estado(raiz) if raiz is not None else None
    if estado is None or estado.tipo != "rota":
        return Permitir()
    carpeta, verificar_capa = carpeta_del_turno(estado.raiz, evento.sesion), _verificar_capa()
    if not os.path.isdir(carpeta):
        return Permitir()
    if evento.continuado or not verificar_capa.primera_vez_en_la_sesion(estado.raiz, ROTA_A_MITAD, evento.sesion, "principal"):
        _borrar(carpeta)
        return Permitir()
    os.makedirs(os.path.join(carpeta, ROTA_A_MITAD), exist_ok=True)
    return Seguir(verificar_capa.CONFIG_ROTA_A_MITAD % (estado.raiz, verificar_capa._motivo_corto(estado.razon)))


def _recien_arreglada(carpeta):
    try:
        os.rmdir(os.path.join(carpeta, ROTA_A_MITAD))
        return True
    except OSError:
        return False


def _fin(evento, raiz, limite, host):
    config = _config(evento, raiz)
    if config is None:
        return _con_la_config_rota(evento, raiz)
    carpeta = carpeta_del_turno(config["raiz"], evento.sesion)
    if not os.path.isdir(carpeta):
        return _sin_foto(evento, config["raiz"])
    _borrar(_en_curso(config["raiz"], evento.sesion))
    decision = Permitir()
    try:
        if _recien_arreglada(carpeta) or not evento.continuado:
            decision = _revisar(evento, config, carpeta, limite, host)
    finally:
        if not isinstance(decision, Seguir):
            _borrar(carpeta)
    return decision


def decidir(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    limite = time.monotonic() + plazo
    try:
        if isinstance(evento, InicioTurno):
            _inicio(evento, raiz, limite, host)
        elif isinstance(evento, FinTurno):
            return _fin(evento, raiz, limite, host)
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", _payload(evento, type(evento).__name__), error, raiz)
    return Permitir()


def _de_sin_python(raiz, marcar, limite, payload):
    try:
        estado = config_loader.estado(raiz)
        if estado.tipo == "ok":
            return sin_python.aviso(estado.config, os.environ, max(limite, time.monotonic() + PARA_EL_AVISO), marcar)
    except (Exception, SystemExit) as error:
        fallas.anotar_una_vez("revisar_turno", payload, error, raiz)


def _avisos(raiz, marcar, limite, payload):
    return [_de_sin_python(raiz, marcar, limite, payload), fallas.para_la_persona(raiz, marcar)]


def _con_avisos(salida, evento, raiz, host, limite):
    adaptador, payload = hosts.adaptador(host), fallas._payload(evento)
    if not hasattr(adaptador, "con_aviso") or payload.get("agent_id"):
        return salida
    raiz, _ = _instancia(raiz, fallas._cwd(payload))
    avisos = [aviso for aviso in _avisos(raiz, adaptador.hay_alguien(os.environ), limite, payload) if aviso] if raiz is not None else []
    return adaptador.con_aviso(salida, "\n\n".join(avisos)) if avisos else salida


def correr(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    salida, limite = SILENCIO, time.monotonic() + plazo
    try:
        salida = hosts.atender(host, evento, lambda leido: decidir(leido, raiz, plazo, host))
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", evento, error, raiz)
    try:
        return _con_avisos(salida, evento, raiz, host, limite)
    except (Exception, SystemExit) as error:
        fallas.anotar("revisar_turno", evento, error, raiz)
        return salida


def main():
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(crudo, plazo=plazo, host=host), hook="revisar_turno")


if __name__ == "__main__":
    sys.exit(main())
