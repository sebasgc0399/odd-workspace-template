import sys

sys.dont_write_bytecode = True

import os
import subprocess
import time

from odd_ws import desviaciones, rutas
from odd_ws.comun import correr_con_plazo, decodificar, entorno_git, lineas

PLAZO = 1.5
TOPE_BYTES = 2000000
PAUSA = ("porqué antes de editar: esta edición de %s toca una desviación conocida, código que parece un error y es a propósito "
         "(%s):")
DESVIACION = "- %s, anotada el %s, hoy en las líneas %d-%d (%s): %s. Porqué: %s"
SIN_COMPROBAR = ("porqué antes de editar: no se pudo comprobar si esta edición de %s toca una desviación conocida, código que parece un "
                 "error y es a propósito (%s), porque git no terminó a tiempo:")
DESVIACION_SIN_COMPROBAR = "- %s, anotada el %s (%s): %s. Porqué: %s"
CIERRE_DE_LA_PAUSA = "Confirma la edición solo si cambiar esas líneas es a propósito; si no, deja la desviación como está."


def hasta(segundos):
    return time.monotonic() + segundos


def _git(arbol, limite, *args):
    restante = limite - time.monotonic()
    if restante <= 0:
        raise subprocess.TimeoutExpired(["git", *args], 0)
    return correr_con_plazo(["git", "-C", str(arbol), *args], restante, capture_output=True, env=entorno_git())


def relativa(ruta, arbol):
    try:
        rel = rutas.relativa(ruta, arbol)
    except ValueError:
        return None
    return None if rel in (".", "..") or rel.startswith("../") else rel


def _normal(texto):
    return texto.replace("\r\n", "\n")


def _leer(ruta):
    if os.path.getsize(ruta) > TOPE_BYTES:
        return None
    with open(ruta, "rb") as archivo:
        return decodificar(archivo.read())


def rangos_del_texto(texto, fragmento):
    texto = _normal(texto)
    if fragmento is None:
        total = len(lineas(texto))
        return [(1, total)] if total else []
    fragmento = _normal(fragmento)
    if not fragmento.strip():
        return []
    rangos, desde = [], 0
    while True:
        inicio = texto.find(fragmento, desde)
        if inicio < 0:
            return rangos
        fin = inicio + len(fragmento) - 1
        rangos.append((texto.count("\n", 0, inicio) + 1, texto.count("\n", 0, fin) + 1))
        desde = inicio + len(fragmento)


def rangos_de_las_lineas(texto, buscadas):
    buscadas = [linea.strip() for linea in buscadas]
    while buscadas and not buscadas[0]:
        buscadas.pop(0)
    while buscadas and not buscadas[-1]:
        buscadas.pop()
    if not buscadas:
        return []
    actuales = [linea.strip() for _, linea in lineas(_normal(texto))]
    largo = len(buscadas)
    return [(i + 1, i + largo) for i in range(len(actuales) - largo + 1)
            if actuales[i] == buscadas[0] and actuales[i:i + largo] == buscadas]


def rango_de_la_desviacion(texto, buscadas, ini):
    rangos = rangos_de_las_lineas(texto, buscadas)
    if not rangos:
        return None
    original = ini + next(n for n, linea in enumerate(buscadas) if linea.strip())
    return min(rangos, key=lambda rango: (abs(rango[0] - original), rango[0]))


def se_tocan(uno, otro):
    return uno[0] <= otro[1] and otro[0] <= uno[1]


def _una_linea(texto):
    return " ".join(texto.split())


def desviaciones_del_archivo(raiz, repo, rel):
    clave = os.path.normcase(rel)
    return [fila for fila in desviaciones.cargar(raiz)[0] if fila["repo"] == repo and os.path.normcase(fila["ruta"]) == clave]


def lineas_de_la_desviacion(arbol, fila, limite, vistas):
    try:
        return _lineas_o_vencido(arbol, fila, limite, vistas)
    except subprocess.TimeoutExpired:
        vistas[(fila["hash"], fila["ruta"])] = None
        return None


def _lineas_o_vencido(arbol, fila, limite, vistas):
    clave = (fila["hash"], fila["ruta"])
    if clave not in vistas:
        try:
            r = _git(arbol, limite, "cat-file", "blob", "%s:%s" % clave)
        except subprocess.TimeoutExpired:
            raise
        except (OSError, subprocess.SubprocessError):
            r = None
        vistas[clave] = lineas(decodificar(r.stdout)) if r is not None and r.returncode == 0 else None
    numeradas = vistas[clave]
    return None if numeradas is None else [texto for n, texto in numeradas if fila["ini"] <= n <= fila["fin"]]


def texto_de_la_pausa(rel, halladas, sin_comprobar):
    partes = [PAUSA % (rel, desviaciones.ARCHIVO)] if halladas else []
    for fila, (ini, fin) in halladas:
        partes.append(DESVIACION % (fila["id"], fila["fecha"], ini, fin, fila["ubicacion"], _una_linea(fila["resumen"]).rstrip("."),
                                    _una_linea(fila["porque"])))
    if sin_comprobar:
        partes.append(SIN_COMPROBAR % (rel, desviaciones.ARCHIVO))
    for fila in sin_comprobar:
        partes.append(DESVIACION_SIN_COMPROBAR % (fila["id"], fila["fecha"], fila["ubicacion"], _una_linea(fila["resumen"]).rstrip("."),
                                                  _una_linea(fila["porque"])))
    partes.append(CIERRE_DE_LA_PAUSA)
    return "\n".join(partes)


def pausa(raiz, repo, arbol, ruta, fragmentos, limite):
    rel = relativa(ruta, arbol)
    if rel is None:
        return None
    filas = desviaciones_del_archivo(raiz, repo, rel)
    if not filas or not os.path.isfile(ruta):
        return None
    texto = _leer(ruta)
    tocados = [rango for fragmento in fragmentos for rango in rangos_del_texto(texto, fragmento)] if texto is not None else []
    if not tocados:
        return None
    halladas, sin_comprobar, vistas = [], [], {}
    for fila in filas:
        try:
            leidas = _lineas_o_vencido(arbol, fila, limite, vistas)
        except subprocess.TimeoutExpired:
            sin_comprobar.append(fila)
            continue
        rango = rango_de_la_desviacion(texto, leidas or [], fila["ini"])
        if rango is not None and any(se_tocan(rango, tocado) for tocado in tocados):
            halladas.append((fila, rango))
    return texto_de_la_pausa(rel, halladas, sin_comprobar) if halladas or sin_comprobar else None
