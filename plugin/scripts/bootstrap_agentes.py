import datetime
import re
from pathlib import Path

import config_loader
import plantilla_writer
from odd_ws import capas, hosts

CLAVES = ()
PLANTILLAS = Path(__file__).resolve().parents[1] / "plantillas"
PLANTILLA_REVISOR = PLANTILLAS / "revisor.md"
PLANTILLA_REVISOR_DISENO = PLANTILLAS / "revisor-diseno.md"
PLANTILLA_CAPA = PLANTILLAS / "capa.md"
PLANTILLA_CRITERIOS = PLANTILLAS / "criterios.md"
DESCRIPCION_DE_CAPA_EN_CONTROLES = ('description: "Reglas y convenciones escritas de la capa {{capa}} de esta instancia. Las reglas '
                                    'llegan solas al leer o editar un archivo de la capa: no hace falta abrirla antes; la edita el usuario."')


def _fecha(hoy):
    if hoy is None:
        return datetime.date.today().isoformat()
    if isinstance(hoy, datetime.datetime):
        return hoy.date().isoformat()
    if isinstance(hoy, datetime.date):
        return hoy.isoformat()
    if isinstance(hoy, str):
        try:
            return datetime.date.fromisoformat(hoy).isoformat()
        except ValueError:
            pass
    raise ValueError("hoy debe ser una fecha o un texto AAAA-MM-DD, no %r" % (hoy,))


def _de_capa(capa):
    return isinstance(capa, str) and capas.es_writer("writer-%s" % capa) and capa != capas.CAPA_SIN_CAPA


def _capas_de(spec):
    config = spec.get("config") if isinstance(spec, dict) else None
    declaradas = config.get("layers") if isinstance(config, dict) else None
    if not isinstance(declaradas, dict):
        return []
    return [capa for capa in declaradas if _de_capa(capa)]


def _hosts_de(spec):
    config = spec.get("config") if isinstance(spec, dict) else None
    return config_loader.hosts_de(config if isinstance(config, dict) else {})


def _completo(spec):
    config = spec.get("config") if isinstance(spec, dict) else None
    return config_loader.perfil_de(config if isinstance(config, dict) else {}) == config_loader.COMPLETO


def _sustituir(ruta, capa, fecha):
    texto = plantilla_writer.leer_plantilla(ruta)
    return texto.replace("{{capa}}", capa).replace("{{fecha}}", fecha)


def _skill_de_capa(capa, fecha, completo):
    texto = _sustituir(PLANTILLA_CAPA, capa, fecha)
    if completo:
        return texto
    descripcion = DESCRIPCION_DE_CAPA_EN_CONTROLES.replace("{{capa}}", capa)
    return re.sub(r"(?m)^description: .*$", lambda _coincidencia: descripcion, texto, count=1)


def generar_revisor(capa, actual=None, host=hosts.FUENTE):
    return plantilla_writer.armar(capa, plantilla_writer.leer_plantilla(PLANTILLA_REVISOR), actual, plantilla_writer.textos(host))


def generar_revisor_diseno(actual=None, host=hosts.FUENTE):
    return plantilla_writer.armar("diseno", plantilla_writer.leer_plantilla(PLANTILLA_REVISOR_DISENO), actual,
                                  plantilla_writer.textos(host))


def nombres_de_agentes(declaradas):
    por_capa = [capa for capa in declaradas if _de_capa(capa)]
    nombres = [nombre for capa in por_capa for nombre in ("writer-%s" % capa, "revisor-%s" % capa)]
    return nombres + ["writer-%s" % capas.CAPA_SIN_CAPA, "revisor-diseno"] if por_capa else nombres


def armar(nombre, actual=None, host=hosts.FUENTE):
    tipo, _, capa = nombre.partition("-") if isinstance(nombre, str) else ("", "", "")
    if nombre == "revisor-diseno":
        return generar_revisor_diseno(actual, host)
    if tipo == "writer":
        return plantilla_writer.generar(capa, actual, host=host)
    if tipo == "revisor":
        return generar_revisor(capa, actual, host)
    raise ValueError("%r no es un agente de la plantilla (writer-<capa>, revisor-<capa> o revisor-diseno)" % (nombre,))


def _accion(archivo):
    if archivo.fuente is None:
        return archivo.ruta, archivo.contenido
    from bootstrap import AccionDerivada

    return AccionDerivada(archivo.ruta, archivo.contenido, archivo.fuente, archivo.arreglo)


def _armados(por_capa, host):
    return [armar(nombre, host=host) for nombre in nombres_de_agentes(por_capa)]


def generar(spec, hoy=None):
    fecha = _fecha(hoy)
    acciones = []
    por_capa = _capas_de(spec)
    completo = _completo(spec)
    for capa in por_capa:
        if completo:
            acciones.append((capas.writer(capa), plantilla_writer.generar(capa)))
            acciones.append((capas.revisor(capa), generar_revisor(capa)))
        acciones.append((capas.skill(capa), _skill_de_capa(capa, fecha, completo)))
    if completo and por_capa:
        acciones.append((capas.WRITER_SIN_CAPA, plantilla_writer.generar(capas.CAPA_SIN_CAPA)))
        acciones.append((capas.REVISOR_DISENO, generar_revisor_diseno()))
    if completo:
        acciones.append((capas.CRITERIOS_SKILL, _sustituir(PLANTILLA_CRITERIOS, "", fecha)))
    for host in _hosts_de(spec):
        agentes = [plantilla_writer.agente(texto) for texto in _armados(por_capa if completo else [], host)]
        acciones.extend(_accion(archivo) for archivo in hosts.adaptador(host).archivos(agentes))
    return acciones
