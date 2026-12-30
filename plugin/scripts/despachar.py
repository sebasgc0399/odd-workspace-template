import sys

sys.dont_write_bytecode = True

import importlib
import os

PREFILTROS = {"writer_guard": b"writer-"}
PRE_POR_DEFECTO = {"verificar_capa": False, "writer_guard": True, "guard_comandos": True}
CON_VALOR = ("--plazo", "--host")
ARRANQUE = "--arranque"
PROPIOS = ("odd_ws.fallas", "odd_ws.hosts", "odd_ws.hosts.base", "odd_ws.comun", "odd_ws.eventos")
TOPE_DEL_MOTIVO = 200
NO_PUDO_CORRER = ("odd-ws frenó la herramienta: su chequeo %s no pudo correr (%s). No es por lo que ibas a hacer, y hasta arreglarlo frena todo igual.\n"
                  "Actualiza o reinstala odd-ws desde tu terminal (los comandos: https://github.com/sebasgc0399/odd-ws/blob/main/Doc/actualizar.md) y abre una sesión nueva.\n"
                  "Agente: díselo al usuario; no lo intentes por otro camino.")
NO_CARGA = "odd-ws: el chequeo %s no carga (%s)\n"
AJENO = "%s no es un chequeo del despachador, que corre %s"


def _verificar_capa(modulo, evento, crudo, plazo, host, anotaciones):
    return modulo.decidir(evento, None, plazo, host)


def _writer_guard(modulo, evento, crudo, plazo, host, anotaciones):
    from odd_ws import hosts

    return modulo.decidir(evento, None, plazo, hosts.necesita_bitacora(host))


def _guard_comandos(modulo, evento, crudo, plazo, host, anotaciones):
    return modulo.decidir(evento, None, plazo, host, crudo=crudo, anotaciones=anotaciones)


LLAMADAS = {"verificar_capa": _verificar_capa, "writer_guard": _writer_guard, "guard_comandos": _guard_comandos}


def chequeos_de(argv):
    nombres, es_valor = [], False
    for argumento in argv:
        if es_valor:
            es_valor = False
        elif argumento in CON_VALOR:
            es_valor = True
        elif not argumento.startswith("--"):
            nombres.append(argumento)
    return nombres


def activos(nombres, entrada):
    return [nombre for nombre in nombres if nombre not in PREFILTROS or (entrada is not None and PREFILTROS[nombre] in entrada)]


def importar(nombre):
    if nombre not in LLAMADAS:
        raise ImportError(AJENO % (nombre, ", ".join(LLAMADAS)))
    return importlib.import_module(nombre)


def _motivo(error):
    texto = " ".join(("%s: %s" % (type(error).__name__, error)).split())
    return texto if len(texto) <= TOPE_DEL_MOTIVO else texto[:TOPE_DEL_MOTIVO] + "..."


def _todos_cargan(nombres):
    from odd_ws import fallas, hosts
    from odd_ws.comun import HOST_POR_DEFECTO

    crudo = {"hook_event_name": "PreToolUse"}
    for nombre in nombres:
        marca = fallas.abrir_corrida(nombre, crudo)
        try:
            importar(nombre)
            hosts.adaptador(HOST_POR_DEFECTO)
        except (Exception, SystemExit) as error:
            sys.stderr.buffer.write((NO_CARGA % (nombre, _motivo(error))).encode("utf-8", "replace"))
            fallas.anotar(nombre, crudo, error)
            return False
        finally:
            fallas.cerrar_corrida(marca)
    return True


def _no_pudo_correr(nombre, evento, entrada, host, error):
    from odd_ws import fallas
    from odd_ws.capas import es_writer
    from odd_ws.comun import HOST_POR_DEFECTO
    from odd_ws.eventos import Bloquear, Herramienta, Permitir

    en_claude = host == HOST_POR_DEFECTO
    if en_claude:
        fallas.anotar(nombre, entrada, error)
    if isinstance(evento, Herramienta) and evento.fase == "pre" and (es_writer(evento.agente) or not en_claude):
        return Bloquear(NO_PUDO_CORRER % (nombre, _motivo(error)))
    return Permitir()


def _uno(nombre, evento, entrada, plazo, host, nombrado, anotaciones):
    from odd_ws import fallas
    from odd_ws.eventos import Permitir

    if not (nombrado or PRE_POR_DEFECTO.get(nombre, True)):
        return Permitir()
    marca = fallas.abrir_corrida(nombre, entrada)
    try:
        try:
            modulo = importar(nombre)
        except BaseException as error:
            return _no_pudo_correr(nombre, evento, entrada, host, error)
        try:
            return LLAMADAS[nombre](modulo, evento, entrada, plazo, host, anotaciones)
        except BaseException as error:
            fallas.anotar(nombre, entrada, error)
            return Permitir()
    finally:
        fallas.cerrar_corrida(marca)


def combinar_para(host, entrada, evento, decisiones):
    from odd_ws import hosts
    from odd_ws.comun import combinar
    from odd_ws.hosts.base import cargar

    propia = getattr(hosts.adaptador(host), "combinar_decisiones", None)
    if propia is not None:
        return propia(cargar(entrada), evento, decisiones)
    ganadora = combinar(decisiones)
    return combinar([decision for decision in decisiones if type(decision) is type(ganadora)])


def _anotar_con_la_pila(anotaciones, entrada, decision):
    from odd_ws import fallas
    from odd_ws.eventos import Bloquear

    for nombre, pendientes in anotaciones.items():
        for anotar in pendientes:
            try:
                anotar(isinstance(decision, Bloquear))
            except BaseException as error:
                fallas.anotar(nombre, entrada, error)


def correr(entrada, nombres, plazo, host):
    from odd_ws import fallas, hosts
    from odd_ws.comun import SILENCIO
    from odd_ws.hosts.base import cargar

    def decidir(evento):
        nombrado = hosts.adaptador(host).leer(cargar(entrada), False) is not None
        anotaciones, decision = {}, None
        try:
            decisiones = [_uno(nombre, evento, entrada, plazo, host, nombrado, anotaciones.setdefault(nombre, [])) for nombre in nombres]
            decision = combinar_para(host, entrada, evento, decisiones)
            return decision
        finally:
            _anotar_con_la_pila(anotaciones, entrada, decision)

    try:
        return hosts.atender(host, entrada, decidir, pre_por_defecto=True)
    except BaseException as error:
        for nombre in nombres:
            fallas.anotar(nombre, entrada, error)
        return SILENCIO


def arrancar(nombres):
    for modulo in PROPIOS:
        importlib.import_module(modulo)
    for nombre in nombres:
        importar(nombre)
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    nombres = chequeos_de(argv)
    if ARRANQUE in argv:
        return arrancar(nombres)
    from odd_ws.comun import con_una_busqueda

    return con_una_busqueda(_con_la_entrada, argv, nombres)


def _con_la_entrada(argv, nombres):
    from odd_ws.comun import HOST_POR_DEFECTO, callar_la_salida, guardar_bytecode, host_de, plazo_de, sin_lo_que_imprimen

    sin_prefiltro = [nombre for nombre in nombres if nombre not in PREFILTROS]
    if host_de(argv) == HOST_POR_DEFECTO and not _todos_cargan(sin_prefiltro):
        return 1
    try:
        entrada = sys.stdin.buffer.read()
    except Exception as error:
        if sin_prefiltro:
            from odd_ws import fallas

            for nombre in sin_prefiltro:
                fallas.anotar(nombre, None, error)
        return 0
    corren = activos(nombres, entrada)
    if not corren:
        return 0
    with sin_lo_que_imprimen():
        codigo, texto, crudo = correr(entrada, corren, plazo_de(argv), host_de(argv))
    if texto:
        sys.stdout.write(texto)
        sys.stdout.flush()
    callar_la_salida()
    if crudo:
        sys.stderr.buffer.write(crudo)
        sys.stderr.buffer.flush()
    guardar_bytecode()
    return codigo


def lanzar(argv):
    if not (argv and argv[0].endswith(".py")):
        return main(argv)
    sys.argv = [os.path.join(os.path.dirname(sys.argv[0]), argv[0]), *argv[1:]]
    nombre = argv[0][:-len(".py")]
    if nombre == "despachar":
        return main()
    if "--plazo" not in argv:
        import runpy

        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    modulo = importlib.import_module(nombre)
    from odd_ws import comun, hosts

    hosts.adaptador(comun.host_de(argv))
    return modulo.main()


if __name__ == "__main__":
    sys.exit(lanzar(sys.argv[1:]))
