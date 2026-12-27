import codecs
import json
import os
import posixpath
import re
import subprocess
import sys
import time
from collections import namedtuple
from pathlib import Path

import bootstrap
import config_loader
import verificar_capa
from odd_ws import abridor, capas, enlaces, entregas, sesiones
from odd_ws.archivos import escribir, reemplazar
from odd_ws.comun import decodificar, entorno_git, id_valido, motivo_sin_instancia, raiz_de_instancia

USO = ("uso: ticket.py <id> <slug> [--raiz <carpeta>] [--ensayo] [--backlog]\n"
       "     ticket.py --renombrar <id> <slug> [--raiz <carpeta>] [--ensayo]\n"
       "     ticket.py --partir <id> <id-nuevo> <slug> [--raiz <carpeta>] [--ensayo]\n"
       "     ticket.py --siguiente [<prefijo>] [--raiz <carpeta>]\n"
       "     ticket.py --activar <id> [--raiz <carpeta>]\n"
       "     ticket.py --desactivar <id> [--raiz <carpeta>]\n"
       "     ticket.py --activo [--raiz <carpeta>]\n"
       "     ticket.py --cobertura [--raiz <carpeta>]\n"
       "     ticket.py --enlaces <id> [--raiz <carpeta>] [--copiar | --abrir <n>]\n"
       "     ticket.py --enlaces <ruta a un .md> [--copiar | --abrir <n>]")
NUMERO_RE = re.compile(r"-?[0-9]+")
MODOS = {"--siguiente": "siguiente", "--activar": "activar", "--desactivar": "desactivar", "--activo": "activo", "--cobertura": "cobertura",
         "--enlaces": "enlaces", "--renombrar": "renombrar", "--partir": "partir"}
DOCUMENTO_DEL_TICKET = Path(capas.TICKET_PLANTILLA).name
COPIAR_CON_POWERSHELL = ("$m = New-Object System.IO.MemoryStream; [Console]::OpenStandardInput().CopyTo($m); "
                         "Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString($m.ToArray()))")
COBERTURA_COMPLETA = "todo lo versionado en los repos tiene capa o es doc"
SIN_PREFIJO = (f"la config no fija {config_loader.CLAVE_DE_TICKETS}.prefix: pasa el prefijo (ticket.py --siguiente <prefijo>) "
               f"o fíjalo en {config_loader.NOMBRE} como \"{config_loader.CLAVE_DE_TICKETS}\": {{\"prefix\": \"T\"}}")
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PLANTILLA_FALTANTE = "falta {}: corre /odd-ws:bootstrap para generarla"
AVISO_SIN_SETTINGS = (
    "ticket: aviso: la plantilla no tiene {}, así que una sesión abierta dentro del ticket no carga el plugin: "
    "completa la instancia con /odd-ws:bootstrap y vuelve a correr ticket.py"
)
BACKLOG = "backlog: no queda como ticket activo"
SIN_TICKET_ACTIVO = "sin ticket activo"
NO_SE_GUARDO_EN_LA_SESION = "ticket: aviso: no se pudo escribir {} ({}), así que el ticket de esta sesión no cambió"
MARCA_QUITADA = "marca de la instancia: quitada (era {})"
MARCA_QUE_SIGUE = "marca de la instancia: {} (no es el {})"
SIN_MARCA = "marca de la instancia: ninguna"
TICKET_QUITADO = "ticket de esta sesión: quitado (era {})"
TICKET_QUE_SIGUE = "ticket de esta sesión: {} (no es el {})"
TICKET_SIN_QUITAR = "ticket de esta sesión: sigue en {}"
SIN_TICKET_DE_LA_SESION = "ticket de esta sesión: ninguno"
ENSAYO_DEL_RENOMBRE = "ensayo: no se movió ni se escribió nada"
SIN_RAMA = ("rama: el ticket no nombra una rama que exista en los repos; si tiene una con «{}», renómbrala tú: "
            "git branch -m <rama> <rama-nueva>")
RAMA_A_RENOMBRAR = 'rama: renómbrala tú, ticket.py no corre git: git -C "{}" branch -m {} {}'
RAMA_SIN_EL_SLUG = "rama: {} no lleva «{}»: se queda como está"
NO_SE_MOVIO = ("no se pudo mover {} a {} ({}): si una sesión, un editor o una terminal tiene abierta la carpeta, ciérrala y "
               "vuelve a correrlo")
NO_SE_ANOTO = "no se pudo anotar el renombre en {} ({}): no se movió nada"
A_MEDIAS = ("el ticket ya está en {}, pero quedaron pasos sin hacer ({}): corrige la causa y vuelve a correr "
            "ticket.py --renombrar {} {}, que retoma lo que falta")
OTRO_A_MEDIAS = "quedó a medias el renombre de {} a {}: termínalo antes con ticket.py --renombrar {} {}"
SIN_BORRAR_LA_NOTA = "ticket: aviso: el renombre terminó, pero no se pudo borrar {} ({}); bórralo a mano"
ILEGIBLE = "ticket: aviso: {} no se pudo leer como UTF-8: revisa a mano sus enlaces a {}"
AVISO_ID_MAS_LARGO = "ticket: aviso: {} también se lee como la carpeta de un id más largo ({}): revisa que sea la del {}"
PENDIENTE = "pendiente: "
RENOMBRE_PENDIENTE = capas.ESTADO + "/renombre-pendiente.json"

Renombre = namedtuple("Renombre", "id slug vieja nueva retomado pasos avisos ramas")
Paso = namedtuple("Paso", "hecho ensayo accion")


class Rechazo(Exception):
    pass


class ErrorDeEntorno(Exception):
    pass


def carpeta_del_ticket(id, slug):
    return f"{capas.TICKETS}/{id}-{slug}"


def _validar_id(id):
    if not id_valido(id):
        raise Rechazo(f"el id {id!r} no es válido: usa letras, números, guion y guion bajo (hasta 128 caracteres)")


def _validar(id, slug):
    _validar_id(id)
    if SLUG_RE.fullmatch(slug) is None:
        raise Rechazo(f"el slug {slug!r} no es válido: usa minúsculas y números, con guiones entre ellos (por ejemplo, lector-de-codigo)")


def _recorrer(carpeta):
    for actual, carpetas, archivos in os.walk(carpeta):
        carpetas.sort()
        yield Path(actual), carpetas, sorted(archivos)


def _es_el_destino(raiz, relativa, destino):
    if relativa == destino:
        return True
    try:
        return os.path.samefile(Path(raiz) / relativa, Path(raiz) / destino)
    except OSError:
        return False


def carpetas_del_id(raiz, id):
    base = Path(raiz) / capas.TICKETS
    plantilla = Path(raiz) / capas.TICKET_PLANTILLA_DIR
    prefijo = f"{id}-".casefold()
    hallados = []
    for actual, carpetas, _ in _recorrer(base):
        if actual == plantilla.parent and plantilla.name in carpetas:
            carpetas.remove(plantilla.name)
        for nombre in carpetas:
            if nombre.casefold().startswith(prefijo):
                hallados.append((actual / nombre).relative_to(raiz).as_posix())
    return sorted(hallados)


def conflictos(raiz, id, slug):
    destino = carpeta_del_ticket(id, slug)
    return [relativa for relativa in carpetas_del_id(raiz, id) if not _es_el_destino(raiz, relativa, destino)]


def carpeta_unica(raiz, id):
    carpetas = carpetas_del_id(raiz, id)
    if not carpetas:
        raise Rechazo(f"el id {id} no tiene carpeta en {capas.TICKETS}/")
    if len(carpetas) > 1:
        raise Rechazo(f"el id {id} tiene varias carpetas: {', '.join(carpetas)}; deja una sola antes de seguir")
    return carpetas[0]


def aviso_de_id_mas_largo(carpeta, id):
    primero = posixpath.basename(carpeta)[len(id) + 1:].split("-", 1)[0]
    if not primero.isdigit():
        return None
    return AVISO_ID_MAS_LARGO.format(carpeta, f"{posixpath.basename(carpeta)[:len(id)]}-{primero}", id)


def ticket_activo(raiz):
    return sesiones.marca_de_la_instancia(raiz)


def marcar_activo(raiz, relativa):
    ruta = Path(raiz) / capas.TICKET_ACTIVO
    ruta.parent.mkdir(parents=True, exist_ok=True)
    escribir(ruta, (relativa + "\n").encode("utf-8"))


def sesion_del_host():
    sesion = verificar_capa.sesion_del_host()
    return sesion if id_valido(sesion) else None


def _guardar_en_la_sesion(raiz, sesion, relativa):
    try:
        if sesiones.guardar_ticket(raiz, sesion, relativa):
            verificar_capa._podar(os.path.join(str(raiz), capas.ESTADO_SESIONES), sesion)
    except OSError as error:
        print(NO_SE_GUARDO_EN_LA_SESION.format(capas.ticket_de_la_sesion(sesion), error.strerror or type(error).__name__), file=sys.stderr)
        return False
    return True


def activar(raiz, relativa):
    marcar_activo(raiz, relativa)
    sesion = sesion_del_host()
    if sesion is not None:
        _guardar_en_la_sesion(raiz, sesion, relativa)


def _es_del_id(relativa, id):
    return Path(relativa).name.casefold().startswith(f"{id}-".casefold())


def _seguir_en_la_sesion(raiz, sesion, vieja, nueva):
    guardado = sesiones.ticket_guardado(raiz, sesion)
    if guardado is not None and _misma_relativa(guardado, vieja):
        sesiones.guardar_ticket(raiz, sesion, nueva)


def siguiente(raiz, prefijo):
    if config_loader.PREFIJO_DE_TICKETS_RE.fullmatch(prefijo) is None:
        raise Rechazo(f"el prefijo {prefijo!r} no es válido: empieza por una letra y sigue con letras, números o guion bajo (hasta 32)")
    numerado = re.compile(re.escape(prefijo.casefold()) + r"-([0-9]+)-")
    base = Path(raiz) / capas.TICKETS
    plantilla = Path(raiz) / capas.TICKET_PLANTILLA_DIR
    mayor = 0
    for actual, carpetas, _ in _recorrer(base):
        if actual == plantilla.parent and plantilla.name in carpetas:
            carpetas.remove(plantilla.name)
        for nombre in carpetas:
            encontrado = numerado.match(nombre.casefold())
            if encontrado:
                mayor = max(mayor, int(encontrado.group(1)))
    return f"{prefijo}-{mayor + 1}"


def archivos_de_la_plantilla(raiz):
    carpeta = Path(raiz) / capas.TICKET_PLANTILLA_DIR
    real = os.path.realpath(carpeta)
    hallados = []
    for actual, carpetas, archivos in _recorrer(carpeta):
        for nombre in (*carpetas, *archivos):
            ruta = actual / nombre
            if not bootstrap._dentro(os.path.realpath(ruta), real):
                raise Rechazo(f"{ruta.relative_to(raiz).as_posix()} sale de la plantilla: no se copia nada")
        for nombre in archivos:
            ruta = actual / nombre
            hallados.append((ruta.relative_to(carpeta).as_posix(), ruta.read_bytes()))
    return sorted(hallados)


def planificar(raiz, id, slug):
    _validar(id, slug)
    raiz = Path(raiz)
    bootstrap._revisar_destino(raiz, capas.TICKET_PLANTILLA)
    if not (raiz / capas.TICKET_PLANTILLA).is_file():
        raise Rechazo(PLANTILLA_FALTANTE.format(capas.TICKET_PLANTILLA))
    otros = conflictos(raiz, id, slug)
    if otros:
        raise Rechazo(f"el id {id} ya tiene carpeta en {', '.join(otros)}: un id es una sola carpeta (la pedida era {carpeta_del_ticket(id, slug)})")
    destino = carpeta_del_ticket(id, slug)
    return bootstrap.planificar_archivos(raiz, [(f"{destino}/{ruta}", datos) for ruta, datos in archivos_de_la_plantilla(raiz)], "ticket")


def _misma_relativa(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _tras_mover(carpeta, movida, destino):
    try:
        return destino / carpeta.relative_to(movida)
    except ValueError:
        return carpeta


def _documentos_que_enlazan(raiz, vieja, nueva):
    plantilla = raiz / capas.TICKET_PLANTILLA_DIR
    movida, destino = raiz / vieja, raiz / nueva
    cambios, ilegibles = [], []
    for actual, carpetas, archivos in _recorrer(raiz / capas.TICKETS):
        if actual == plantilla.parent and plantilla.name in carpetas:
            carpetas.remove(plantilla.name)
        if capas.INDICE not in archivos:
            continue
        ubicacion = _tras_mover(actual, movida, destino)
        relativa = (ubicacion / capas.INDICE).relative_to(raiz).as_posix()
        try:
            crudo = (actual / capas.INDICE).read_bytes()
            bom = codecs.BOM_UTF8 if crudo.startswith(codecs.BOM_UTF8) else b""
            texto = crudo[len(bom):].decode("utf-8")
        except (OSError, UnicodeDecodeError):
            ilegibles.append(relativa)
            continue
        nuevo, cuantos = enlaces.reescribir(texto, ubicacion, movida, destino.name)
        if cuantos:
            cambios.append((relativa, ubicacion / capas.INDICE, bom + nuevo.encode("utf-8"), cuantos))
    return cambios, ilegibles


def _rama_nueva(rama, viejo, nuevo):
    patron = re.compile(r"(?<![A-Za-z0-9])" + re.escape(viejo) + r"(?![A-Za-z0-9])", re.IGNORECASE)
    return patron.sub(nuevo, rama) if patron.search(rama) else None


def _ramas(config, vieja, viejo, nuevo):
    relativa = vieja[len(capas.TICKETS) + 1:]
    try:
        [(_, halladas)] = entregas.entregas_de(config, [relativa], time.monotonic() + entregas.PLAZO_DEL_CLI)
    except (OSError, subprocess.TimeoutExpired):
        halladas = []
    lineas = []
    for entrega in halladas:
        rama = _rama_nueva(entrega.rama, viejo, nuevo)
        if rama is None:
            lineas.append(RAMA_SIN_EL_SLUG.format(entrega.rama, viejo))
        else:
            lineas.append(RAMA_A_RENOMBRAR.format(config["repos"][entrega.repo]["path"], entrega.rama, rama))
    return lineas or [SIN_RAMA.format(viejo)]


def renombre_pendiente(raiz):
    try:
        datos = json.loads((Path(raiz) / RENOMBRE_PENDIENTE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or not all(isinstance(datos.get(clave), str) for clave in ("id", "slug", "vieja", "nueva")):
        return None
    for clave in ("vieja", "nueva"):
        partes = datos[clave].split("/")
        if len(partes) < 2 or partes[0] != capas.TICKETS or any(parte in ("", ".", "..") for parte in partes):
            return None
    if not (Path(raiz) / datos["nueva"]).is_dir():
        return None
    if os.path.lexists(Path(raiz) / datos["vieja"]) and not _es_el_destino(raiz, datos["vieja"], datos["nueva"]):
        return None
    return datos


def planificar_renombre(raiz, config, id, slug):
    _validar(id, slug)
    raiz = Path(raiz)
    actual = carpeta_unica(raiz, id)
    padre, nombre = posixpath.split(actual)
    nueva = posixpath.join(padre, f"{nombre[:len(id)]}-{slug}")
    pendiente = renombre_pendiente(raiz)
    if pendiente is not None:
        if not (_misma_relativa(pendiente["nueva"], actual) and _misma_relativa(actual, nueva)):
            raise Rechazo(OTRO_A_MEDIAS.format(pendiente["vieja"], pendiente["nueva"], pendiente["id"], pendiente["slug"]))
        vieja, nueva = pendiente["vieja"], actual
    else:
        if nueva == actual:
            raise Rechazo(f"{actual} ya se llama así: no hay nada que renombrar")
        if os.path.lexists(raiz / nueva) and not _es_el_destino(raiz, actual, nueva):
            raise Rechazo(f"ya existe {nueva}: elige otro slug o mueve eso antes")
        vieja = actual
    avisos = [] if pendiente is not None else list(filter(None, [aviso_de_id_mas_largo(actual, id)]))
    nombre_viejo, nombre_nuevo = posixpath.basename(vieja), posixpath.basename(nueva)
    pasos = []
    activo = ticket_activo(raiz)
    if activo is not None and activo != nueva and _misma_relativa(activo, vieja):
        pasos.append(Paso(f"actualizado {capas.TICKET_ACTIVO}: {nueva}", f"actualizaría {capas.TICKET_ACTIVO}: {nueva}",
                          lambda: marcar_activo(raiz, nueva)))
    for sesion, guardado in sesiones.guardados(raiz):
        if guardado != nueva and _misma_relativa(guardado, vieja):
            ruta = capas.ticket_de_la_sesion(sesion)
            pasos.append(Paso(f"actualizado {ruta}: {nueva}", f"actualizaría {ruta}: {nueva}",
                              lambda sesion=sesion: _seguir_en_la_sesion(raiz, sesion, vieja, nueva)))
    if entregas.renombrar(raiz, nombre_viejo, nombre_nuevo, ensayo=True):
        texto = f"{capas.ENTREGAS}: {nombre_viejo} -> {nombre_nuevo}"
        pasos.append(Paso(f"actualizado {texto}", f"actualizaría {texto}", lambda: entregas.renombrar(raiz, nombre_viejo, nombre_nuevo)))
    cambios, ilegibles = _documentos_que_enlazan(raiz, vieja, nueva)
    for relativa, ruta, datos, cuantos in cambios:
        texto = f"{relativa}: {cuantos} {'enlace' if cuantos == 1 else 'enlaces'}"
        pasos.append(Paso(f"reescrito {texto}", f"reescribiría {texto}", lambda ruta=ruta, datos=datos: reemplazar(ruta, datos)))
    avisos += [ILEGIBLE.format(relativa, vieja) for relativa in ilegibles]
    ramas = _ramas(config, actual, nombre_viejo[len(id) + 1:], slug)
    return Renombre(id, slug, vieja, nueva, pendiente is not None, pasos, avisos, ramas)


def _enlace(raiz, desde, hasta):
    destino = Path(os.path.relpath(raiz / hasta / DOCUMENTO_DEL_TICKET, raiz / desde)).as_posix()
    return f"[{posixpath.basename(hasta)}]({f'<{destino}>' if ' ' in destino else destino})"


def enlaces_reciprocos(raiz, origen, nueva):
    return [f"enlace para {origen}/{DOCUMENTO_DEL_TICKET}: {_enlace(raiz, origen, nueva)}",
            f"enlace para {nueva}/{DOCUMENTO_DEL_TICKET}: {_enlace(raiz, nueva, origen)}"]


def _argumentos(argv):
    posicionales = []
    raiz = None
    ensayo = False
    backlog = False
    copiar = False
    numero = None
    modo = None
    i = 0
    while i < len(argv):
        argumento = argv[i]
        if argumento == "--ensayo" and not ensayo:
            ensayo = True
            i += 1
        elif argumento == "--backlog" and not backlog:
            backlog = True
            i += 1
        elif argumento == "--copiar" and not copiar:
            copiar = True
            i += 1
        elif argumento == "--abrir" and numero is None and i + 1 < len(argv) and NUMERO_RE.fullmatch(argv[i + 1]):
            try:
                numero = int(argv[i + 1])
            except ValueError:
                return None
            i += 2
        elif argumento in MODOS and modo is None:
            modo = MODOS[argumento]
            i += 1
        elif argumento == "--raiz" and raiz is None and i + 1 < len(argv) and argv[i + 1] and not argv[i + 1].startswith("--"):
            raiz = argv[i + 1]
            i += 2
        elif argumento.startswith("--"):
            return None
        else:
            posicionales.append(argumento)
            i += 1
    if (copiar or numero is not None) and modo != "enlaces":
        return None
    if backlog and modo is not None:
        return None
    if modo == "renombrar":
        if len(posicionales) != 2:
            return None
        return "renombrar", posicionales[0], posicionales[1], raiz, ensayo
    if modo == "partir":
        if len(posicionales) != 3:
            return None
        return "partir", posicionales[0], posicionales[1], posicionales[2], raiz, ensayo
    if modo == "enlaces":
        if ensayo or len(posicionales) != 1 or (copiar and numero is not None):
            return None
        return "enlaces", posicionales[0], raiz, copiar, numero
    if modo == "siguiente":
        if ensayo or len(posicionales) > 1:
            return None
        return "siguiente", (posicionales[0] if posicionales else None), raiz
    if modo in ("cobertura", "activo"):
        if ensayo or posicionales:
            return None
        return modo, raiz
    if modo is not None:
        if ensayo or len(posicionales) != 1:
            return None
        return modo, posicionales[0], raiz
    if len(posicionales) != 2:
        return None
    return "crear", posicionales[0], posicionales[1], raiz, ensayo, backlog


def _raiz(texto):
    if texto is None:
        raiz = raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise ErrorDeEntorno(motivo_sin_instancia(os.environ, os.getcwd(),
                                                      f"no hay {config_loader.NOMBRE} en la carpeta de la sesión ni en sus padres (pasa --raiz)"))
        if config_loader.worktree_de(raiz, os.getcwd()) is not None:
            raise ErrorDeEntorno(f"estás en un worktree de la instancia, y esto va en la carpeta principal: córrelo en {raiz}")
    else:
        raiz = Path(texto)
        if not (raiz / config_loader.NOMBRE).is_file():
            raise ErrorDeEntorno(f"no hay {config_loader.NOMBRE} en {raiz}")
    try:
        config_loader.cargar(raiz)
    except config_loader.ConfigRota as error:
        raise ErrorDeEntorno(f"la config de {raiz} está rota ({error})")
    return Path(raiz)


def _error(mensaje, codigo):
    print("ticket: " + mensaje, file=sys.stderr)
    return codigo


def _siguiente(prefijo, texto_de_raiz):
    try:
        raiz = _raiz(texto_de_raiz)
        if prefijo is None:
            try:
                prefijo = config_loader.prefijo_de_tickets(raiz)
            except config_loader.ConfigRota as error:
                raise ErrorDeEntorno(f"la config de {raiz} está rota ({error})")
            if prefijo is None:
                raise Rechazo(SIN_PREFIJO)
        print(f"siguiente: {siguiente(raiz, prefijo)}")
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Rechazo as error:
        return _error(str(error), 1)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    return 0


def _marcar(modo, id, texto_de_raiz):
    try:
        raiz = _raiz(texto_de_raiz)
        if not id_valido(id):
            raise Rechazo(f"el id {id!r} no es válido: usa letras, números, guion y guion bajo (hasta 128 caracteres)")
        if modo == "activar":
            carpetas = carpetas_del_id(raiz, id)
            if not carpetas:
                raise Rechazo(f"el id {id} no tiene carpeta en {capas.TICKETS}/")
            if len(carpetas) > 1:
                raise Rechazo(f"el id {id} tiene varias carpetas: {', '.join(carpetas)}; activa la que corresponde a mano o renombra las otras")
            activar(raiz, carpetas[0])
            print(f"ticket activo: {carpetas[0]}")
            return 0
        sesion = sesion_del_host()
        marca = ticket_activo(raiz)
        efectivo = None if sesion is None else sesiones.ticket_activo(raiz, sesion)
        quitado = False
        if efectivo is not None and _es_del_id(efectivo, id):
            quitado = _guardar_en_la_sesion(raiz, sesion, sesiones.NINGUNO)
        queda = marca
        if marca is None or _es_del_id(marca, id):
            try:
                (raiz / capas.TICKET_ACTIVO).unlink()
            except FileNotFoundError:
                pass
            queda = None
        if sesion is None:
            print(SIN_TICKET_ACTIVO if queda is None else f"ticket activo: {queda} (no es el {id})")
            return 0
        lineas = [SIN_MARCA if marca is None else MARCA_QUITADA.format(marca) if queda is None else MARCA_QUE_SIGUE.format(marca, id)]
        if quitado:
            lineas.append(TICKET_QUITADO.format(efectivo))
        else:
            despues = sesiones.ticket_vigente(raiz, sesion)
            lineas.append(SIN_TICKET_DE_LA_SESION if despues is None else TICKET_SIN_QUITAR.format(despues) if _es_del_id(despues, id)
                          else TICKET_QUE_SIGUE.format(despues, id))
        print("\n".join(lineas))
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Rechazo as error:
        return _error(str(error), 1)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    return 0


def _activo(texto_de_raiz):
    try:
        raiz = _raiz(texto_de_raiz)
        actual = sesiones.ticket_vigente(raiz, sesion_del_host())
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    print(SIN_TICKET_ACTIVO if actual is None else f"ticket activo: {actual}")
    return 0


def versionados(ruta):
    try:
        resultado = subprocess.run(["git", "-C", ruta, "ls-files", "-z"], capture_output=True, timeout=120, env=entorno_git())
    except (OSError, subprocess.TimeoutExpired):
        return None
    if resultado.returncode != 0:
        return None
    return list(filter(None, resultado.stdout.decode("utf-8", "replace").split("\0")))


def _cobertura(texto_de_raiz):
    try:
        raiz = _raiz(texto_de_raiz)
        config = config_loader.cargar(raiz)
        try:
            sin_capa = config_loader.sin_capa(raiz)
        except config_loader.ConfigRota as error:
            raise ErrorDeEntorno(f"la config de {raiz} está rota ({error})")
        controles = config_loader.es_controles(raiz)
        cobertura = config_loader.cobertura_de_los_repos(config, versionados, controles, sin_capa)
        hooks = config_loader.hooks_de_los_repos(config) if config_loader.declara_claude_code(raiz) else None
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    if cobertura is None:
        print(f"{config_loader.ID_COBERTURA}: {COBERTURA_COMPLETA}")
    elif not cobertura.aviso:
        print(f"{config_loader.ID_COBERTURA}: {cobertura.detalle}")
    elif not verificar_capa.primera_vez_en_la_sesion(raiz, config_loader.ID_COBERTURA):
        print(f"{config_loader.ID_COBERTURA}: {cobertura.detalle}; {config_loader.YA_AVISADO}")
    else:
        print(f"aviso {config_loader.ID_COBERTURA}: {cobertura.detalle}")
        print(f"  cómo: {cobertura.ayuda}")
    if hooks is not None:
        print(f"aviso {config_loader.ID_HOOKS_DE_REPOS}: {hooks}")
        print(f"  cómo: {config_loader.AYUDA_HOOKS_DE_REPOS}")
    return 0


def documento_de(objetivo, texto_de_raiz):
    if id_valido(objetivo):
        raiz = _raiz(texto_de_raiz)
        carpetas = carpetas_del_id(raiz, objetivo)
        if not carpetas:
            raise Rechazo(f"el id {objetivo} no tiene carpeta en {capas.TICKETS}/")
        if len(carpetas) > 1:
            raise Rechazo(f"el id {objetivo} tiene varias carpetas: {', '.join(carpetas)}; pasa la ruta del {DOCUMENTO_DEL_TICKET} que quieres revisar")
        documento = raiz / carpetas[0] / DOCUMENTO_DEL_TICKET
        if not documento.is_file():
            raise Rechazo(f"{carpetas[0]} no tiene {DOCUMENTO_DEL_TICKET}")
        return documento
    if texto_de_raiz is not None:
        raise Rechazo("--raiz va con un id: una ruta ya dice dónde está el documento")
    documento = Path(objetivo)
    if documento.suffix.lower() != ".md" or not documento.is_file():
        raise Rechazo(f"{objetivo} no es un .md que exista: pasa el id de un ticket o la ruta a un .md")
    return documento


def numerados(hallados):
    return [e for e in hallados if e.tipo is not None]


def _de_la_maquina(enlace):
    return f"  ({enlaces.DE_LA_MAQUINA})" if enlaces.es_ruta_de_la_maquina(enlace.destino) else ""


def listado(documento, hallados):
    sanos = numerados(hallados)
    rotos = [e for e in hallados if e.ruta is not None and e.tipo is None]
    con_esquema = [e for e in hallados if e.ruta is None]
    lineas = [f"enlaces de {Path(os.path.abspath(documento)).as_posix()}: {len(hallados)}"]
    lineas += [f"  {n}  {e.tipo}  {e.texto} -> {e.ruta}{_de_la_maquina(e)}" for n, e in enumerate(sanos, 1)]
    if rotos:
        lineas.append(f"rotos: {len(rotos)}")
        lineas += [f"  {enlaces.NO_EXISTE}  {e.texto} -> {e.ruta}{_de_la_maquina(e)}" for e in rotos]
    if con_esquema:
        lineas.append(f"con esquema, sin verificar: {len(con_esquema)}")
        lineas += [f"  {e.texto} -> {e.destino}" for e in con_esquema]
    return lineas, [e.ruta for e in sanos + rotos]


def herramientas_de_portapapeles():
    if os.name == "nt":
        return [[nombre, "-NoProfile", "-NonInteractive", "-Command", COPIAR_CON_POWERSHELL] for nombre in ("powershell", "pwsh")]
    if sys.platform == "darwin":
        return [["pbcopy"]]
    return [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]


def copiar_al_portapapeles(texto):
    herramientas = herramientas_de_portapapeles()
    fallidas = []
    for argv in herramientas:
        programa = abridor.buscar(argv[0], os.environ)
        if programa is None:
            continue
        try:
            resultado = subprocess.run([programa, *argv[1:]], input=texto.encode("utf-8"), stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=30)
            if resultado.returncode == 0:
                return None
        except (OSError, subprocess.TimeoutExpired):
            pass
        fallidas.append(argv[0])
    if fallidas:
        return f"el portapapeles no aceptó la lista ({', '.join(fallidas)} falló)"
    return f"no hay herramienta de portapapeles (busqué {', '.join(argv[0] for argv in herramientas)})"


def elegido(hallados, numero):
    abribles = numerados(hallados)
    if not abribles:
        raise Rechazo("no hay enlaces para abrir: la lista no tiene ninguno que exista")
    if not 1 <= numero <= len(abribles):
        rango = "1 enlace para abrir, el 1" if len(abribles) == 1 else f"{len(abribles)} enlaces para abrir, del 1 al {len(abribles)}"
        raise Rechazo(f"el {numero} no está en la lista: tiene {rango}")
    return abribles[numero - 1]


def _abrir(enlace):
    try:
        abierto, mensaje = abridor.abrir(enlace.ruta, os.environ, sys.platform)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    if not abierto:
        return _error(mensaje, 1)
    print(mensaje)
    return 0


def _enlaces(objetivo, texto_de_raiz, copiar, numero):
    try:
        documento = documento_de(objetivo, texto_de_raiz)
        hallados = list(enlaces.enlaces(decodificar(documento.read_bytes()), documento.parent))
        lineas, rutas = listado(documento, hallados)
        enlace = None if numero is None else elegido(hallados, numero)
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Rechazo as error:
        return _error(str(error), 1)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    print("\n".join(lineas))
    if enlace is not None:
        sys.stdout.flush()
        return _abrir(enlace)
    if not copiar:
        return 0
    if not rutas:
        print("portapapeles: no hay rutas que copiar")
        return 0
    problema = copiar_al_portapapeles(os.linesep.join(rutas))
    if problema is not None:
        print(f"ticket: aviso: {problema}: la lista sale solo por pantalla", file=sys.stderr)
    else:
        print("portapapeles: 1 ruta copiada" if len(rutas) == 1 else f"portapapeles: {len(rutas)} rutas copiadas")
    return 0


def principal(argv):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    argumentos = _argumentos(argv)
    if argumentos is None:
        print(USO, file=sys.stderr)
        return 2
    if argumentos[0] == "enlaces":
        return _enlaces(*argumentos[1:])
    if argumentos[0] == "siguiente":
        return _siguiente(*argumentos[1:])
    if argumentos[0] == "cobertura":
        return _cobertura(argumentos[1])
    if argumentos[0] == "activo":
        return _activo(argumentos[1])
    if argumentos[0] in ("activar", "desactivar"):
        return _marcar(*argumentos)
    if argumentos[0] == "renombrar":
        return _renombrar(*argumentos[1:])
    if argumentos[0] == "partir":
        _, origen, id, slug, texto_de_raiz, ensayo = argumentos
        return _crear(id, slug, texto_de_raiz, ensayo, True, origen)
    return _crear(*argumentos[1:])


def _carpetas_que_faltan(carpeta, raiz):
    faltan = []
    while carpeta != raiz and not os.path.lexists(carpeta):
        faltan.append(carpeta)
        carpeta = carpeta.parent
    return faltan


def _deshacer_la_nota(nota, creadas):
    try:
        nota.unlink()
    except OSError:
        pass
    for carpeta in creadas:
        try:
            carpeta.rmdir()
        except OSError:
            return


def _renombrar(id, slug, texto_de_raiz, ensayo):
    try:
        raiz = _raiz(texto_de_raiz)
        plan = planificar_renombre(raiz, config_loader.cargar(raiz), id, slug)
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except Rechazo as error:
        return _error(str(error), 1)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    for aviso in plan.avisos:
        print(aviso, file=sys.stderr)
    ticket = f"ticket: {Path(os.path.abspath(raiz / plan.nueva)).as_posix()}"
    if plan.retomado:
        primera = (f"retomaría {plan.vieja} -> {plan.nueva}: la carpeta ya está movida" if ensayo
                   else f"retomado {plan.vieja} -> {plan.nueva}: la carpeta ya estaba movida")
    else:
        primera = f"{'movería' if ensayo else 'movido'} {plan.vieja} -> {plan.nueva}"
    if ensayo:
        print("\n".join([primera, *(paso.ensayo for paso in plan.pasos), *plan.ramas, ENSAYO_DEL_RENOMBRE, ticket]))
        return 0
    nota = raiz / RENOMBRE_PENDIENTE
    if not plan.retomado:
        creadas = _carpetas_que_faltan(nota.parent, raiz)
        try:
            nota.parent.mkdir(parents=True, exist_ok=True)
            datos = {"id": plan.id, "slug": plan.slug, "vieja": plan.vieja, "nueva": plan.nueva}
            reemplazar(nota, (json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        except OSError as error:
            _deshacer_la_nota(nota, creadas)
            return _error(NO_SE_ANOTO.format(RENOMBRE_PENDIENTE, error), 2)
        try:
            os.rename(raiz / plan.vieja, raiz / plan.nueva)
        except OSError as error:
            _deshacer_la_nota(nota, creadas)
            return _error(NO_SE_MOVIO.format(plan.vieja, plan.nueva, error.strerror or error), 2)
    lineas = [primera]
    for i, paso in enumerate(plan.pasos):
        try:
            paso.accion()
        except Exception as error:
            print("\n".join([*lineas, *(PENDIENTE + resto.ensayo for resto in plan.pasos[i:]), *plan.ramas, ticket]))
            return _error(A_MEDIAS.format(plan.nueva, error, plan.id, plan.slug), 2)
        lineas.append(paso.hecho)
    try:
        nota.unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        print(SIN_BORRAR_LA_NOTA.format(RENOMBRE_PENDIENTE, error), file=sys.stderr)
    lineas += [*plan.ramas, ticket]
    print("\n".join(lineas))
    return 0


def _crear(id, slug, texto_de_raiz, ensayo, backlog, origen=None):
    plan = []
    raiz = None
    reciprocos = []
    try:
        raiz = _raiz(texto_de_raiz)
        if origen is not None:
            _validar(id, slug)
            _validar_id(origen)
            if id.casefold() == origen.casefold():
                raise Rechazo(f"el id nuevo tiene que ser otro que el {origen}: partir crea un ticket aparte")
            carpeta_de_origen = carpeta_unica(raiz, origen)
            reciprocos = enlaces_reciprocos(raiz, carpeta_de_origen, carpeta_del_ticket(id, slug))
            aviso = aviso_de_id_mas_largo(carpeta_de_origen, origen)
            if aviso:
                print(aviso, file=sys.stderr)
        plan = planificar(raiz, id, slug)
        if not (raiz / capas.TICKET_SETTINGS).is_file():
            print(AVISO_SIN_SETTINGS.format(capas.TICKET_SETTINGS), file=sys.stderr)
        if ensayo:
            lineas = bootstrap.informe(plan, None, raiz, True)
        else:
            lineas = bootstrap.informe(plan, bootstrap.aplicar(plan, raiz), raiz, False)
            if not backlog:
                activar(raiz, carpeta_del_ticket(id, slug))
    except ErrorDeEntorno as error:
        return _error(str(error), 2)
    except (Rechazo, bootstrap.ErrorDePlan) as error:
        return _error(str(error), 1)
    except bootstrap.ErrorDeAplicacion as error:
        if error.resultados:
            print("\n".join(bootstrap.informe(plan, error.resultados, raiz, False, con_resumen=False)))
        return _error(str(error), 2)
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}", 2)
    if backlog:
        lineas.append(BACKLOG)
    lineas += reciprocos
    lineas.append(f"ticket: {Path(os.path.abspath(raiz / carpeta_del_ticket(id, slug))).as_posix()}")
    print("\n".join(lineas))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
