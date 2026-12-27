import sys

sys.dont_write_bytecode = True

import json
import os
import re
from collections import namedtuple
from pathlib import Path

import config_loader
from odd_ws import archivos
from odd_ws import capas as convencion
from odd_ws.calibracion import huella as _huella_sin_bom

ID = "plantillas"
MANIFIESTO = ".claude-plugin/plugin.json"
CARPETA = "plantillas"
TABLA = CARPETA + "/huellas.json"
HISTORIAL = CARPETA + "/historial"
INDICE, INDICE_DE_CONTROLES, TICKET, PRE_COMMIT, PRUEBA = ("CLAUDE.md", "CLAUDE.controles.md", "ticket.md", "pre-commit",
                                                           "reglas/verificar.tests.py")
PLANTILLAS = (INDICE, INDICE_DE_CONTROLES, TICKET, PRE_COMMIT, PRUEBA)
INDICES = (INDICE, INDICE_DE_CONTROLES)
DE_TEXTO = (*INDICES, TICKET)
CON_MARCADORES = re.compile(r"^<{7} .*?^>{7} ", re.MULTILINE | re.DOTALL)
PRE_COMMIT_DE_LA_INSTANCIA = ".githooks/pre-commit"
MARCA_NOMBRE, MARCA_TICKETS = "{{nombre}}", "{{tickets}}"
BOM = b"\xef\xbb\xbf"
PREFIJO_DE_LA_HUELLA = "sha256:"
HUELLA_RE = re.compile(r"sha256:[0-9a-f]{64}")
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)(.*)")
AL_DIA, SIN_TOCAR, EDITADA, FUSIONADA = "al día", "sin tocar", "editada", "fusionada"
DEJAR_EDITADAS = "--dejar-editadas"
QUE_HACER = {SIN_TOCAR: "sin tocar: se reemplaza",
             EDITADA: "editada: fusiónala con fusionar_plantillas.py --fusionar --escribir, o déjala como está con "
                      f"--arreglar {ID} {DEJAR_EDITADAS}"}
DONDE_LEER = "https://github.com/sebasgc0399/odd-workspace-template/blob/main/Doc/actualizar.md"
AYUDA_DEL_PLUGIN = "Reinstala el plugin: le falta o tiene roto un archivo que trae de fábrica. Después, otra vez el doctor."
TU_COPIA = "tu copia"

Copia = namedtuple("Copia", "ruta plantilla")
Revisada = namedtuple("Revisada", "ruta plantilla estado versiones nombre")
Revision = namedtuple("Revision", "rota error ayuda actual anotada inferida base cambiaron pendientes hasta revisadas",
                      defaults=(None, None, None, None, None, None, None, False, (), None, ()))
Fusion = namedtuple("Fusion", "ruta plantilla desde actual copia base nueva")


class NoSeFusiona(Exception):
    pass


def orden(version):
    partes = VERSION_RE.fullmatch(version or "")
    if partes is None:
        return (-1, -1, -1, 0, "")
    sufijo = partes.group(4)
    return (int(partes.group(1)), int(partes.group(2)), int(partes.group(3)), 0 if sufijo else 1, sufijo)


def mas_nueva(una, otra):
    una, otra = orden(una), orden(otra)
    return una[3] == otra[3] == 1 and una > otra


def huella(contenido):
    return _huella_sin_bom(contenido[len(BOM):] if contenido.startswith(BOM) else contenido)


def forma_de_la_plantilla(plantilla, contenido):
    if plantilla == INDICE:
        return contenido.replace(MARCA_TICKETS.encode("utf-8"), convencion.TICKETS.encode("utf-8"))
    return contenido


def huella_de_la_plantilla(plantilla, contenido):
    return huella(forma_de_la_plantilla(plantilla, contenido))


def texto_de_la_huella(plantilla, contenido):
    return _normal(forma_de_la_plantilla(plantilla, contenido))


def texto_del_historial(plugin, huella_buscada):
    try:
        contenido = (Path(plugin) / HISTORIAL / huella_buscada[len(PREFIJO_DE_LA_HUELLA):]).read_bytes()
        texto = _normal(contenido).decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return texto if huella(contenido) == huella_buscada else None


def leer_texto(ruta):
    return _normal(Path(ruta).read_bytes()).decode("utf-8")


def texto_de_la_version(plugin, plantilla, version, actual, tabla):
    if version == actual:
        try:
            return leer_texto(Path(plugin) / CARPETA / plantilla)
        except (OSError, UnicodeDecodeError):
            return None
    huella_de_la_version = tabla.get(plantilla, {}).get(version)
    return None if huella_de_la_version is None else texto_del_historial(plugin, huella_de_la_version)


def version_del_plugin(plugin):
    ruta = Path(plugin) / MANIFIESTO
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        return None, f"no se puede leer la versión del plugin en {ruta} ({error})"
    version = datos.get("version") if isinstance(datos, dict) else None
    if not isinstance(version, str) or config_loader.VERSION_DEL_PLUGIN_RE.fullmatch(version) is None:
        return None, f"{ruta} no trae una «version» X.Y.Z: {version!r}"
    return version, None


def leer_tabla(plugin):
    ruta = Path(plugin) / TABLA
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        return None, f"no se puede leer la tabla de huellas del plugin, {ruta} ({error})"
    if not isinstance(datos, dict) or not all(isinstance(versiones, dict) and all(map(_entrada_valida, versiones.items()))
                                              for versiones in datos.values()):
        return None, f"la tabla de huellas del plugin, {ruta}, no es un objeto plantilla → {{versión: huella}}"
    return datos, None


def _entrada_valida(entrada):
    version, huella_de_la_version = entrada
    return (isinstance(version, str) and config_loader.VERSION_DEL_PLUGIN_RE.fullmatch(version) is not None
            and isinstance(huella_de_la_version, str) and HUELLA_RE.fullmatch(huella_de_la_version) is not None)


def copias(raiz):
    capas = config_loader.capas(raiz)
    if config_loader.perfil(raiz) == config_loader.CONTROLES:
        lista = [Copia(convencion.INDICE, INDICE_DE_CONTROLES)]
    else:
        lista = [Copia(convencion.INDICE, INDICE), Copia(convencion.TICKET_PLANTILLA, TICKET)]
    lista.append(Copia(PRE_COMMIT_DE_LA_INSTANCIA, PRE_COMMIT))
    return lista + [Copia(convencion.prueba(capa), PRUEBA) for capa in capas]


def _normal(contenido):
    return (contenido[len(BOM):] if contenido.startswith(BOM) else contenido).replace(b"\r\n", b"\n")


def nombre_de(copia, plantilla):
    primera = plantilla.split("\n", 1)[0]
    if primera.count(MARCA_NOMBRE) != 1:
        return None
    antes, despues = primera.split(MARCA_NOMBRE)
    suya = copia.split("\n", 1)[0]
    if len(suya) <= len(antes) + len(despues) or not (suya.startswith(antes) and suya.endswith(despues)):
        return None
    nombre = suya[len(antes):len(suya) - len(despues)]
    return nombre if nombre == nombre.strip() and MARCA_NOMBRE not in nombre else None


def renderizar(plantilla, texto, nombre):
    if plantilla == INDICE:
        return texto.replace(MARCA_TICKETS, convencion.TICKETS).replace(MARCA_NOMBRE, nombre)
    if plantilla == INDICE_DE_CONTROLES:
        return texto.replace(MARCA_NOMBRE, nombre)
    return texto


def contenido_nuevo(plugin, plantilla, nombre):
    ruta = Path(plugin) / CARPETA / plantilla
    if plantilla == PRE_COMMIT:
        return ruta.read_bytes()
    return renderizar(plantilla, ruta.read_text(encoding="utf-8-sig"), nombre).encode("utf-8")


def _base(anotada, revisadas):
    if anotada is not None:
        return anotada, None, None
    conjuntos = [set(r.versiones) for r in revisadas if r.versiones]
    if not conjuntos:
        return None, None, None
    comunes = set.intersection(*conjuntos) or set.union(*conjuntos)
    inferida = min(comunes, key=orden)
    return inferida, inferida, max(comunes, key=orden)


def _coincidencias(plantilla, contenido, candidatas, viva):
    if plantilla not in INDICES:
        suya = huella(contenido)
        return {suya} if suya in candidatas else set(), None
    try:
        texto = _normal(contenido).decode("utf-8")
    except UnicodeDecodeError:
        return set(), None
    coinciden, nombre = set(), None
    for huella_candidata, forma in candidatas.items():
        suyo = nombre_de(texto, forma) if forma is not None else None
        if suyo is not None and renderizar(plantilla, forma, suyo) == texto:
            coinciden.add(huella_candidata)
            nombre = nombre or suyo
    return coinciden, nombre or nombre_de(texto, viva)


def etiqueta(version):
    return f"plantilla de la {version}"


def preparar_fusion(raiz, plugin, revisada, base, actual, tabla):
    ruta = revisada.ruta
    desde = max(revisada.versiones, key=orden) if revisada.versiones else base
    if desde is None:
        raise NoSeFusiona(f"no se sabe de qué versión del plugin es {ruta}: {config_loader.NOMBRE} no anota "
                          f"«{config_loader.CLAVE_PLANTILLAS}» y ninguna copia coincide con una versión publicada. Fusiónala a mano con "
                          f"{DONDE_LEER}")
    if desde != actual and tabla.get(revisada.plantilla, {}).get(desde) is None:
        raise NoSeFusiona(f"la plantilla {revisada.plantilla} no existía en la {desde}: no hay una base para fusionar. Fusiónala a mano "
                          f"con {DONDE_LEER}")
    de_la_base = texto_de_la_version(plugin, revisada.plantilla, desde, actual, tabla)
    de_la_actual = texto_de_la_version(plugin, revisada.plantilla, actual, actual, tabla)
    if de_la_base is None or de_la_actual is None:
        version = desde if de_la_base is None else actual
        raise NoSeFusiona(f"el plugin no trae el texto de la plantilla {revisada.plantilla} de la {version}. {AYUDA_DEL_PLUGIN}")
    try:
        copia = leer_texto(Path(raiz) / ruta)
    except (OSError, UnicodeDecodeError) as error:
        raise NoSeFusiona(f"no se puede leer {ruta} como texto UTF-8 ({error})")
    nombre = None
    if revisada.plantilla in INDICES:
        nombre = revisada.nombre or nombre_de(copia, de_la_base)
        if nombre is None:
            raise NoSeFusiona(f"la primera línea de {ruta} no es la de la plantilla («{de_la_base.split(chr(10), 1)[0]}», con el nombre de "
                              f"tu proyecto en lugar de {MARCA_NOMBRE}), así que no se sabe el nombre. Fusiónala a mano con {DONDE_LEER}")
    return Fusion(ruta, revisada.plantilla, desde, actual, copia, renderizar(revisada.plantilla, de_la_base, nombre),
                  renderizar(revisada.plantilla, de_la_actual, nombre))


def fusion_de_3_vias(fusion, *opciones):
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory(prefix="odd-ws-fusion-") as carpeta:
        rutas = []
        for nombre, texto in (("copia", fusion.copia), ("base", fusion.base), ("nueva", fusion.nueva)):
            rutas.append(os.path.join(carpeta, nombre))
            with open(rutas[-1], "wb") as archivo:
                archivo.write(texto.encode("utf-8"))
        try:
            return subprocess.run(["git", "merge-file", "-p", *opciones, "-L", TU_COPIA, "-L", etiqueta(fusion.desde),
                                   "-L", etiqueta(fusion.actual), *rutas], capture_output=True, stdin=subprocess.DEVNULL)
        except OSError as error:
            raise NoSeFusiona(f"no se pudo correr git merge-file ({error})")


def _lineas(texto):
    return {linea for linea in texto.split("\n") if linea.strip()}


def lo_que_falta(fusion, copia):
    suya, base, nueva = map(_lineas, (copia, fusion.base, fusion.nueva))
    return nueva - base - suya, [linea for linea in copia.split("\n") if linea in base - nueva]


def trae_lo_nuevo(fusion):
    return bool(_lineas(fusion.nueva) - _lineas(fusion.base)) and not any(lo_que_falta(fusion, fusion.copia))


def _ya_fusionada(raiz, plugin, revisada, base, actual, tabla):
    try:
        fusion = preparar_fusion(raiz, plugin, revisada, base, actual, tabla)
        if CON_MARCADORES.search(fusion.copia):
            return False
        if trae_lo_nuevo(fusion):
            return True
        resultado = fusion_de_3_vias(fusion)
        return resultado.returncode == 0 and resultado.stdout.decode("utf-8") == fusion.copia
    except (NoSeFusiona, OSError, UnicodeDecodeError):
        return False


def revisar(raiz, plugin):
    raiz, plugin = Path(raiz), Path(plugin)
    try:
        anotada = config_loader.plantillas(raiz)
        lista = copias(raiz)
    except config_loader.ConfigRota as error:
        return Revision(rota=str(error))
    actual, error = version_del_plugin(plugin)
    if error:
        return Revision(error=error, ayuda=AYUDA_DEL_PLUGIN)
    tabla, error = leer_tabla(plugin)
    if error:
        return Revision(error=error, ayuda=AYUDA_DEL_PLUGIN, actual=actual)
    vivas, textos = {}, {}
    for plantilla in dict.fromkeys(c.plantilla for c in lista):
        ruta = plugin / CARPETA / plantilla
        try:
            contenido = ruta.read_bytes()
            textos[plantilla] = _normal(contenido).decode("utf-8")
        except (OSError, UnicodeDecodeError) as error:
            return Revision(error=f"no se puede leer la plantilla {ruta} del plugin ({error})", ayuda=AYUDA_DEL_PLUGIN, actual=actual)
        vivas[plantilla] = huella_de_la_plantilla(plantilla, contenido)
    candidatas = {}
    for plantilla, viva in vivas.items():
        publicadas = dict.fromkeys(h for h in tabla.get(plantilla, {}).values() if h != viva)
        candidatas[plantilla] = {h: texto_del_historial(plugin, h) if plantilla in INDICES else None for h in publicadas}
        candidatas[plantilla][viva] = textos[plantilla]
    revisadas, enlaces = [], set()
    for copia in lista:
        ruta = raiz / copia.ruta
        if not os.path.lexists(ruta):
            continue
        try:
            contenido = ruta.read_bytes()
        except OSError as error:
            return Revision(error=f"no se puede leer {copia.ruta} de la instancia ({error.strerror or error})",
                            ayuda=f"Revisa que {copia.ruta} sea un archivo que se pueda leer y vuelve a correr el doctor.", actual=actual)
        if os.path.islink(ruta):
            enlaces.add(copia.ruta)
        coinciden, nombre = ((set(), None) if copia.ruta in enlaces
                             else _coincidencias(copia.plantilla, contenido, candidatas[copia.plantilla], textos[copia.plantilla]))
        versiones = [v for v, h in tabla.get(copia.plantilla, {}).items() if h in coinciden]
        if vivas[copia.plantilla] in coinciden:
            versiones.append(actual)
            estado = AL_DIA
        else:
            estado = SIN_TOCAR if versiones else EDITADA
        revisadas.append(Revisada(copia.ruta, copia.plantilla, estado, tuple(dict.fromkeys(versiones)), nombre))
    base, inferida, hasta = _base(anotada, revisadas)

    def en(plantilla, version):
        return vivas[plantilla] if version == actual else tabla.get(plantilla, {}).get(version)

    cambiaron = [p for p in vivas if base is None or en(p, base) != vivas[p]]
    revisadas = [r._replace(estado=FUSIONADA) if (r.estado == EDITADA and r.plantilla in cambiaron and r.ruta not in enlaces
                                                   and _ya_fusionada(raiz, plugin, r, base, actual, tabla)) else r
                 for r in revisadas]
    pendientes = tuple(r for r in revisadas if r.plantilla in cambiaron and r.estado not in (AL_DIA, FUSIONADA))
    return Revision(actual=actual, anotada=anotada, inferida=inferida, base=base, cambiaron=bool(cambiaron), pendientes=pendientes,
                    hasta=hasta, revisadas=tuple(revisadas))


def al_dia(revision):
    return revision.anotada is not None and (revision.anotada == revision.actual or not revision.cambiaron)


def _clave_con_la_version(texto, version):
    datos = json.loads(texto)
    esperado = {**datos, config_loader.CLAVE_PLANTILLAS: version}
    valor = json.dumps(version)

    def igual(candidato):
        try:
            return json.loads(candidato) == esperado
        except ValueError:
            return False

    clave = json.dumps(config_loader.CLAVE_PLANTILLAS)
    for hallada in re.finditer(re.escape(clave) + r'(\s*:\s*)"(?:[^"\\]|\\.)*"', texto):
        candidato = texto[:hallada.start()] + clave + hallada.group(1) + valor + texto[hallada.end():]
        if igual(candidato):
            return candidato
    fin = texto.rstrip().rfind("}")
    previo = texto[:fin].rstrip()
    sangria = re.search(r'\n([ \t]+)"', texto)
    salto = "\r\n" if "\r\n" in texto else "\n"
    coma = "" if previo.endswith("{") else ","
    candidato = f"{previo}{coma}{salto}{sangria.group(1) if sangria else '  '}{clave}: {valor}{salto}{texto[fin:]}"
    if igual(candidato):
        return candidato
    return json.dumps(esperado, indent=2, ensure_ascii=False) + "\n"


def anotar_version(raiz, version):
    ruta = Path(raiz) / config_loader.NOMBRE
    crudo = ruta.read_bytes()
    bom = crudo.startswith(BOM)
    texto = _clave_con_la_version(crudo[len(BOM):].decode("utf-8") if bom else crudo.decode("utf-8"), version)
    archivos.reemplazar(ruta, (BOM if bom else b"") + texto.encode("utf-8"))


def reemplazar(raiz, plugin, dejar_editadas=False):
    raiz, plugin = Path(raiz), Path(plugin)
    revision = revisar(raiz, plugin)
    if revision.rota or revision.error:
        return f"nada: {revision.rota or revision.error}"
    editadas = ", ".join(r.ruta for r in revision.pendientes if r.estado == EDITADA)
    por_fusionar = editadas and not dejar_editadas
    reemplazadas = []
    try:
        if por_fusionar and revision.inferida is not None:
            anotar_version(raiz, revision.inferida)
        for revisada in revision.pendientes:
            if revisada.estado == SIN_TOCAR:
                archivos.reemplazar(raiz / revisada.ruta, contenido_nuevo(plugin, revisada.plantilla, revisada.nombre))
                reemplazadas.append(revisada.ruta)
        if not por_fusionar:
            anotar_version(raiz, revision.actual)
    except (OSError, ValueError) as error:
        hechas = f" (alcanzó a reemplazar {', '.join(reemplazadas)})" if reemplazadas else ""
        return f"no se pudo terminar{hechas}: {error}"
    if por_fusionar:
        anotada = f'"{config_loader.CLAVE_PLANTILLAS}" queda en la {revision.base}, porque falta fusionar {editadas}'
    else:
        anotada = f'"{config_loader.CLAVE_PLANTILLAS}": "{revision.actual}" en {config_loader.NOMBRE}'
        if editadas:
            anotada += f"; las editadas quedan como están: {editadas}"
    if not reemplazadas:
        return anotada
    return f"{', '.join(reemplazadas)} con la plantilla de la {revision.actual}; {anotada}"


def aviso_de_inicio(raiz, plugin):
    revision = revisar(raiz, plugin)
    if mas_nueva(revision.anotada, revision.actual):
        return (f"Esta instancia ya usa las plantillas de la {revision.anotada}, y el odd-ws de esta máquina es la {revision.actual}. Díselo al "
                f"usuario: hay que actualizarlo: {DONDE_LEER}")
    if not revision.pendientes:
        return None
    nombres, n = ", ".join(r.ruta for r in revision.pendientes), "" if len(revision.pendientes) == 1 else "n"
    return (f"Cuéntaselo al usuario, porque falta un paso: en su carpeta de reglas ({raiz}), {nombres} sigue{n} en su versión vieja, que no se actualiza "
            f"sola. Corre /odd-ws:doctor: en «{ID}» lo arregla o dice qué hacer.")
