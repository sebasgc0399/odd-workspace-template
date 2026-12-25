import ast
import os
import re
from pathlib import Path

import config_loader
import matriz
from odd_ws import capas as convencion

CAPA_VACIA = "la capa %s ya no cubre ningún archivo versionado de %s: sus reglas no corren"
LUGAR_VACIO = "%s solo mira %s, donde ya no hay ningún archivo de la capa %s: no corre"


def cae_en(parte, ruta):
    return re.search("(^|/)%s(/|$)" % re.escape(parte).replace(r"\*", "[^/]*"), ruta)


def _pathspecs_de_la_capa(capa):
    return [":(glob,icase)" + patron for patron in capa.get("match") or ["**/*" + extension for extension in capa["extensions"]]]


def _pathspecs_del_lugar(partes):
    limpias = [re.sub(r"([\\?\[\]])", r"\\\1", parte) for parte in partes]
    return [":(glob)**/" + parte + cola for parte in limpias for cola in ("", "/**")]


def lugares_de(texto):
    try:
        clases = [nodo for nodo in ast.parse(texto).body if isinstance(nodo, ast.ClassDef)]
    except (SyntaxError, ValueError):
        return []
    lugares = []
    for clase in clases:
        valores = {}
        for nodo in clase.body:
            if isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Name) and nodo.targets[0].id in ("id", "en"):
                try:
                    valores[nodo.targets[0].id] = ast.literal_eval(nodo.value)
                except ValueError:
                    pass
        if isinstance(valores.get("id"), str) and isinstance(valores.get("en"), tuple):
            lugares.append((valores["id"], valores["en"]))
    return lugares


def _texto(raiz, relativa):
    try:
        return (Path(raiz) / relativa).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _vivas(raiz, config):
    prefijos = {capa["rule_prefix"]: nombre for nombre, capa in config["layers"].items() if "rule_prefix" in capa}
    vivas = {}
    for fila in matriz.cargar_matriz(_texto(raiz, convencion.MATRIZ), prefijos)[0]:
        if fila["destino"] != "descarte":
            vivas.setdefault(fila["capa"], set()).add(fila["id"])
    return vivas


def lo_que_ya_no_mira_nada(raiz, config, versionados, existio):
    vivas = _vivas(raiz, config)
    if not vivas:
        return []
    por_capa, ilegibles = {}, set()
    for clave, repo in config["repos"].items():
        relativas = versionados(repo["path"])
        if relativas is None:
            ilegibles.add(clave)
        for relativa in relativas or ():
            suya = config_loader.clasificar(os.path.join(repo["path"], relativa), config)
            if suya is not None:
                por_capa.setdefault(suya[0], []).append(relativa)
    dichos = []
    for nombre, capa in config["layers"].items():
        repos = capa.get("repos") or []
        if not repos or nombre not in vivas or ilegibles.intersection(repos):
            continue
        carpetas = [config["repos"][clave]["path"] for clave in repos]
        if nombre not in por_capa:
            if existio(carpetas, _pathspecs_de_la_capa(capa)):
                dichos.append(CAPA_VACIA % (nombre, ", ".join(repos)))
            continue
        for id_, partes in lugares_de(_texto(raiz, convencion.chequeo(nombre))):
            if (id_ in vivas[nombre] and not any(cae_en(parte, relativa) for parte in partes for relativa in por_capa[nombre])
                    and existio(carpetas, _pathspecs_del_lugar(partes))):
                dichos.append(LUGAR_VACIO % (id_, " ni ".join(partes), nombre))
    return dichos
