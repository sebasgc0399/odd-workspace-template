import json
import os
import re
import unicodedata
from collections import Counter, namedtuple

from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws.paquetes import HUELLA_RE

RUTA = convencion.REGISTRO + "/linea-base.json"
VERSION = 1
RUTAS_RELATIVAS_A = "git-toplevel"
CONTEO_ALTO = 10
LARGO_DEL_GRUPO = 12
GRUPO_RE = re.compile(r"[0-9a-f]{%d}" % LARGO_DEL_GRUPO)
CLAVES_DEL_REGISTRO = ("version", "rutas_relativas_a", "capas")
CLAVES_DE_UNA_REGLA = ("calibracion", "corpus", "ignora_mayusculas", "entradas")
CLAVES_DE_UNA_ENTRADA = ("ruta", "fragmento", "conteo")

Grupo = namedtuple("Grupo", ("id", "fragmento", "aciertos", "archivos", "confirmados", "alto"))


class Ilegible(Exception):
    pass


def normalizar(fragmento, ignora_mayusculas=False):
    if not isinstance(fragmento, str):
        return ""
    texto = " ".join(fragmento.split())
    return texto.lower() if ignora_mayusculas else texto


def _en_utf8(texto):
    try:
        texto.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def ruta_guardable(ruta):
    return calibracion._ruta_relativa(ruta) and _en_utf8(ruta) and not any(unicodedata.category(c) == "Cc" for c in ruta)


def grupo(fragmento):
    import hashlib

    return hashlib.sha256(fragmento.encode("utf-8")).hexdigest()[:LARGO_DEL_GRUPO]


def ignoran_mayusculas(modulo):
    try:
        return {regla.id: getattr(regla, "ignora_mayusculas", False) is True for regla in getattr(modulo, "REGLAS", None) or ()
                if isinstance(getattr(regla, "id", None), str)}
    except calibracion.FALLAS_DEL_MODULO:
        return {}


def contar(aciertos, ignora_mayusculas):
    conteo, sin_fragmento, sin_guardar = Counter(), 0, 0
    for ruta, fragmento, modo in aciertos:
        if modo != "bloqueo":
            continue
        clave = normalizar(fragmento, ignora_mayusculas)
        if not clave:
            sin_fragmento += 1
        elif not (ruta_guardable(ruta) and _en_utf8(clave)):
            sin_guardar += 1
        else:
            conteo[(ruta, clave)] += 1
    return conteo, sin_fragmento, sin_guardar


def _aceptadas(regla):
    return {(e["ruta"], e["fragmento"]): e["conteo"] for e in regla["entradas"]} if regla else {}


def cubiertos(conteo, regla):
    aceptadas = _aceptadas(regla)
    return sum(min(n, aceptadas.get(clave, 0)) for clave, n in conteo.items())


def por_grupo(conteo):
    suma = Counter()
    for (ruta, fragmento), n in conteo.items():
        suma[(ruta, grupo(fragmento))] += n
    return suma


def confirmados_por_grupo(regla):
    return por_grupo(_aceptadas(regla))


def _dentro(ruta, carpeta):
    return carpeta == "." or ruta.startswith(carpeta + "/")


def recalcular(previa, corpus, conteo, ignora_mayusculas, confirmados, de_la_calibracion, commiteado=None):
    if corpus is None:
        return None, len(previa["entradas"]) if previa else 0
    heredadas, salen = {}, 0
    if previa is not None and (previa["corpus"]["repo"] != corpus["repo"] or previa["ignora_mayusculas"] != ignora_mayusculas):
        salen = len(previa["entradas"])
    elif previa is not None:
        for clave, n in _aceptadas(previa).items():
            if _dentro(clave[0], corpus["ruta"]):
                heredadas[clave] = n
            else:
                salen += 1
    aceptadas = {clave: min(n, conteo.get(clave, 0)) for clave, n in heredadas.items() if conteo.get(clave, 0)}
    for clave, n in (conteo if commiteado is None else commiteado).items():
        if grupo(clave[1]) in confirmados:
            aceptadas[clave] = max(n, aceptadas.get(clave, 0))
    return (_regla_nueva(de_la_calibracion, corpus, ignora_mayusculas, aceptadas) if aceptadas else None), salen


def _regla_nueva(de_la_calibracion, corpus, ignora_mayusculas, aceptadas):
    return {"calibracion": de_la_calibracion, "corpus": {clave: corpus[clave] for clave in calibracion.CLAVES_DEL_CORPUS},
            "ignora_mayusculas": ignora_mayusculas,
            "entradas": [{"ruta": ruta, "fragmento": fragmento, "conteo": n} for (ruta, fragmento), n in sorted(aceptadas.items())]}


def grupos(conteo, regla):
    aceptadas, por_fragmento = _aceptadas(regla), {}
    for (ruta, fragmento), n in conteo.items():
        suma = por_fragmento.setdefault(fragmento, [0, 0, 0])
        suma[0], suma[1], suma[2] = suma[0] + n, suma[1] + 1, suma[2] + aceptadas.get((ruta, fragmento), 0)
    return [Grupo(grupo(fragmento), fragmento, n, archivos, confirmados, n >= CONTEO_ALTO)
            for fragmento, (n, archivos, confirmados) in sorted(por_fragmento.items(), key=lambda par: (-par[1][0], par[0]))]


def rutas(regla):
    return {entrada["ruta"] for entrada in regla["entradas"]}


def renombres(crudo):
    partes, nuevas, i = crudo.decode("utf-8", errors="surrogateescape").split("\0"), {}, 0
    while i < len(partes):
        estado = partes[i]
        if estado[:1] in ("R", "C") and i + 2 < len(partes):
            if estado[:1] == "R":
                nuevas[partes[i + 2]] = partes[i + 1]
            i += 3
        else:
            i += 2
    return nuevas


def _orden(hallazgo, modificada):
    linea = hallazgo.get("linea")
    return (not modificada(hallazgo), linea if isinstance(linea, int) else 0)


def _con_cupo(hallazgos, de_la_regla, ruta_en_el_corpus):
    por_fragmento = {}
    for i, h in enumerate(hallazgos):
        regla = de_la_regla(h) if h.get("modo") == "bloqueo" else None
        fragmento = normalizar(h.get("fragmento"), regla["ignora_mayusculas"]) if regla is not None else ""
        if fragmento:
            por_fragmento.setdefault((h["id"], fragmento), (regla, []))[1].append(i)
    for (id_, fragmento), (regla, indices) in por_fragmento.items():
        ruta = ruta_en_el_corpus(regla)
        cupo = _aceptadas(regla).get((ruta, fragmento), 0) if ruta is not None else 0
        if cupo:
            yield id_, fragmento, regla, cupo, indices


def _iguales(encontrados, fragmento, regla):
    return [h for h in encontrados if normalizar(h.get("fragmento"), regla["ignora_mayusculas"]) == fragmento]


def _hasta_head(cupo, id_, fragmento, regla, en_head):
    viejos = None if en_head is None else en_head(id_, regla)
    return cupo if viejos is None else min(cupo, len(_iguales(viejos, fragmento, regla)))


def descontar(hallazgos, de_la_regla, ruta_en_el_corpus, recontar, modificada, en_head=None):
    quitados = set()
    for id_, fragmento, regla, cupo, indices in _con_cupo(hallazgos, de_la_regla, ruta_en_el_corpus):
        crudos = None if recontar is None else recontar(id_)
        if recontar is not None and crudos is None:
            continue
        vistos = len(indices)
        sin_ver = 0 if crudos is None else max(0, len(_iguales(crudos, fragmento, regla)) - vistos)
        if cupo > sin_ver:
            cupo = _hasta_head(cupo, id_, fragmento, regla, en_head)
        gasta = min(vistos, max(0, cupo - sin_ver))
        quitados.update(sorted(indices, key=lambda n: _orden(hallazgos[n], modificada))[:gasta])
    return [h for i, h in enumerate(hallazgos) if i not in quitados]


def exceso_del_turno(hallazgos, de_la_regla, ruta_en_el_corpus, ahora, antes, del_turno, modificada, en_head=None):
    quitados, exceso = set(), []
    for id_, fragmento, regla, cupo, indices in _con_cupo(hallazgos, de_la_regla, ruta_en_el_corpus):
        crudos, previos = ahora(id_), antes(id_)
        if crudos is None or previos is None:
            continue
        iguales, estaban = _iguales(crudos, fragmento, regla), len(_iguales(previos, fragmento, regla))
        if min(cupo, len(iguales)) > estaban:
            cupo = _hasta_head(cupo, id_, fragmento, regla, en_head)
        sobran = len(iguales) - max(cupo, estaban)
        quitados.update(indices)
        if sobran > 0:
            exceso += sorted((h for h in iguales if del_turno(h)), key=lambda h: _orden(h, modificada))[-sobran:]
    return [h for i, h in enumerate(hallazgos) if i not in quitados], exceso


def _claves(datos, claves, donde):
    sobran = sorted(set(datos) - set(claves)) if isinstance(datos, dict) else ()
    if sobran:
        raise Ilegible(calibracion.CLAVE_NUEVA % ("%s.%s" % (donde, sobran[0]), ", ".join(claves)))
    if not isinstance(datos, dict) or set(datos) != set(claves):
        raise Ilegible("%s debe ser un objeto con %s" % (donde, ", ".join(claves)))


def _regla(regla, donde):
    _claves(regla, CLAVES_DE_UNA_REGLA, donde)
    if not isinstance(regla["calibracion"], str) or not HUELLA_RE.fullmatch(regla["calibracion"]):
        raise Ilegible("%s.calibracion debe ser la huella de su entrada en %s, sha256:<64 hexadecimales>" % (donde, calibracion.RUTA))
    try:
        calibracion._corpus(regla["corpus"], donde + ".corpus")
    except calibracion.RegistroRoto as error:
        raise Ilegible(str(error))
    if not isinstance(regla["corpus"]["repo"], str) or not ruta_guardable(regla["corpus"]["ruta"]):
        raise Ilegible("%s.corpus debe nombrar un repo de la config y una ruta que se pueda guardar" % donde)
    if not isinstance(regla["ignora_mayusculas"], bool):
        raise Ilegible("%s.ignora_mayusculas debe ser true o false" % donde)
    if not isinstance(regla["entradas"], list) or not regla["entradas"]:
        raise Ilegible("%s.entradas debe ser una lista no vacía" % donde)
    vistas = set()
    for n, entrada in enumerate(regla["entradas"]):
        aqui = "%s.entradas[%d]" % (donde, n)
        _claves(entrada, CLAVES_DE_UNA_ENTRADA, aqui)
        if not ruta_guardable(entrada["ruta"]):
            raise Ilegible("%s.ruta debe ser una ruta relativa a la raíz de git, con /, sin .., :, \\ ni caracteres de control" % aqui)
        fragmento = entrada["fragmento"]
        if (not isinstance(fragmento, str) or not fragmento or normalizar(fragmento, regla["ignora_mayusculas"]) != fragmento
                or not _en_utf8(fragmento)):
            raise Ilegible("%s.fragmento debe ser un texto normalizado, no vacío y en UTF-8" % aqui)
        if not calibracion._contador(entrada["conteo"]) or not entrada["conteo"]:
            raise Ilegible("%s.conteo debe ser un entero de 1 en adelante" % aqui)
        if (entrada["ruta"], fragmento) in vistas:
            raise Ilegible("%s repite su ruta y su fragmento" % aqui)
        vistas.add((entrada["ruta"], fragmento))


def validar(datos):
    if not isinstance(datos, dict):
        raise Ilegible("el registro debe ser un objeto")
    if isinstance(datos.get("version"), bool) or datos.get("version") != VERSION:
        raise Ilegible("version %r no es la que entiende este plugin (%d)" % (datos.get("version"), VERSION))
    _claves(datos, CLAVES_DEL_REGISTRO, "el registro")
    if datos["rutas_relativas_a"] != RUTAS_RELATIVAS_A:
        raise Ilegible("rutas_relativas_a debe ser %s" % RUTAS_RELATIVAS_A)
    if not isinstance(datos["capas"], dict):
        raise Ilegible("capas debe ser un objeto con una capa por clave")
    for capa, reglas in datos["capas"].items():
        if not isinstance(reglas, dict):
            raise Ilegible("capas.%s debe ser un objeto con una regla por clave" % capa)
        for id_, regla in reglas.items():
            _regla(regla, "capas.%s.%s" % (capa, id_))
    return datos["capas"]


def leer(raiz):
    ruta = os.path.join(str(raiz), RUTA)
    if not os.path.lexists(ruta):
        return {}
    try:
        with open(ruta, encoding="utf-8-sig") as f:
            datos = json.loads(f.read())
    except (OSError, ValueError, RecursionError) as error:
        raise Ilegible("no se puede leer como JSON: %s" % error)
    return validar(datos)


def cargar(raiz):
    try:
        return leer(raiz)
    except Ilegible:
        return {}


def serializar(capas):
    try:
        datos = {"version": VERSION, "rutas_relativas_a": RUTAS_RELATIVAS_A,
                 "capas": {capa: {id_: _regla_nueva(regla["calibracion"], regla["corpus"], regla["ignora_mayusculas"], _aceptadas(regla))
                                  for id_, regla in sorted(capas[capa].items())} for capa in sorted(capas) if capas[capa]}}
        validar(datos)
        return (json.dumps(datos, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    except (KeyError, TypeError, AttributeError, UnicodeEncodeError) as error:
        raise Ilegible("la línea base no se puede guardar: %s: %s" % (type(error).__name__, error))


def escribir(raiz, capas):
    calibracion.escribir_bytes(os.path.join(str(raiz), RUTA), serializar(capas))
