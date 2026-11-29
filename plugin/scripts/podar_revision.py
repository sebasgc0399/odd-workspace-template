import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import stat
import subprocess
from collections import namedtuple

from odd_ws.comun import entorno_git
from recibo import CARPETA_RE

REVISION = "revision"
ENTRADA = "entrada"
CORRIDAS = "corridas"
DIFF = ".diff"
DE_CADA_REVISOR = (".prompt.txt", ".lecturas.json", ".comandos.json")
SOMBRA = "-sombra"
TANDA = 100
TOPE_DE_LA_TANDA = 8000
PUNTO_DE_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
ETIQUETAS_DE_ENLACE = (getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003), getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C))
SUSTITUTO_DE_NOMBRE = 0x20000000
RECIBO = "recibo.json"
NADA = "no hay material de medición que podar: no se borró nada"
DESCRIPCION = ("Poda el material de medición de las rondas de <ticket>/revision/ (las carpetas <fecha>-<modo>[-<n>]): los diffs "
               "de entrada/ y el prompt, las lecturas y los comandos de cada revisor en corridas/. Quedan consolidado.md, los "
               "reportes, recibo.json, corridas/costo.json, entrada/triaje.json y todo lo demás; una carpeta -sombra, o una "
               "que no tiene la forma de una ronda, queda entera. Sin --aplicar solo lista, por carpeta, cuántos archivos se "
               "van y cuántos quedan. Con --quedan <ronda> lista, una ruta por línea y desde la raíz de la instancia, lo que "
               "la poda deja de esa ronda y de cada ronda de su cadena previo: lo que se commitea al sellar.")
CODIGOS = ("Con --aplicar, lo commiteado sale con git rm (queda en el historial y el borrado entra en el próximo commit) y lo "
           "sin commitear se borra del disco, sin historial. Sale con 0 si listó o podó; con 1 si falló un borrado; con 2 "
           "por un error de uso o de entorno.")


SeVa = namedtuple("SeVa", "ruta rastreado limpio sin_historial")


class ErrorDeUso(Exception):
    pass


class FallaAlBorrar(Exception):
    pass


def se_va(relativa):
    partes = relativa.split("/")
    if partes[0] == ENTRADA:
        return len(partes) > 1 and partes[-1].endswith(DIFF)
    return partes[0] == CORRIDAS and len(partes) == 2 and partes[1].endswith(DE_CADA_REVISOR)


def _se_poda(carpeta, relativa):
    return bool(CARPETA_RE.fullmatch(carpeta)) and se_va(relativa)


def _es_punto_de_reparse(ruta):
    try:
        info = os.lstat(ruta)
    except OSError:
        return False
    if not getattr(info, "st_file_attributes", 0) & PUNTO_DE_REPARSE:
        return False
    etiqueta = getattr(info, "st_reparse_tag", None)
    return etiqueta is None or etiqueta in ETIQUETAS_DE_ENLACE or bool(etiqueta & SUSTITUTO_DE_NOMBRE)


def _es_enlace(entrada):
    return entrada.is_symlink() or _es_punto_de_reparse(entrada.path)


def _ruta_enlazada(ruta):
    return os.path.islink(ruta) or _es_punto_de_reparse(ruta)


def _dentro(ruta, raiz):
    real, base = os.path.realpath(ruta), os.path.realpath(raiz)
    try:
        return os.path.commonpath([os.path.normcase(real), os.path.normcase(base)]) == os.path.normcase(base)
    except ValueError:
        return False


def _archivos(carpeta, prefijo=""):
    salida = []
    with os.scandir(carpeta) as entradas:
        for entrada in entradas:
            relativa = prefijo + entrada.name
            if entrada.is_dir(follow_symlinks=False) and not _es_enlace(entrada):
                salida += _archivos(entrada.path, relativa + "/")
            elif not entrada.is_dir(follow_symlinks=False):
                salida.append(relativa)
    return salida


def _git(ticket, *args):
    try:
        r = subprocess.run(["git", "--literal-pathspecs", "-C", ticket, *args], capture_output=True, env=entorno_git(),
                           stdin=subprocess.DEVNULL)
    except OSError as error:
        raise ErrorDeUso("no se pudo correr git: %s" % error)
    return r


def _error_de(r):
    return r.stderr.decode("utf-8", "replace").strip() or "salió con %d" % r.returncode


def _lista(ticket, *args):
    r = _git(ticket, *args)
    if r.returncode != 0:
        raise ErrorDeUso("git %s falló en %s: %s" % (args[0], ticket, _error_de(r)))
    return [os.fsdecode(parte) for parte in r.stdout.split(b"\0") if parte]


def _objetos(lineas):
    objetos = {}
    for linea in lineas:
        cabeza, _, ruta = linea.partition("\t")
        objetos[ruta] = cabeza
    return objetos


def _comprobar_repo(ticket):
    r = _git(ticket, "rev-parse", "--is-inside-work-tree")
    if r.returncode != 0 or r.stdout.strip() != b"true":
        raise ErrorDeUso("%s no está en un repo git: %s" % (ticket, _error_de(r) if r.returncode else "no tiene árbol de trabajo"))


def _estado_de_git(ticket):
    _comprobar_repo(ticket)
    con_head = _git(ticket, "rev-parse", "-q", "--verify", "HEAD^{commit}").returncode == 0
    en_head = {}
    if con_head:
        for ruta, cabeza in _objetos(_lista(ticket, "ls-tree", "-r", "-z", "HEAD", "--", REVISION)).items():
            modo, tipo, objeto = cabeza.split(" ")
            if tipo == "blob":
                en_head[ruta] = (modo, objeto)
    en_el_indice = {}
    for ruta, cabeza in _objetos(_lista(ticket, "ls-files", "-s", "-z", "--", REVISION)).items():
        modo, objeto, etapa = cabeza.split(" ")
        en_el_indice[ruta] = (modo, objeto) if etapa == "0" else None
    cambiados = set(_lista(ticket, "ls-files", "-m", "-z", "--", REVISION))
    return en_head, en_el_indice, cambiados


def planear(ticket):
    if not os.path.isdir(ticket):
        raise ErrorDeUso("no existe la carpeta del ticket %s" % ticket)
    revision = os.path.join(ticket, REVISION)
    if not os.path.isdir(revision):
        raise ErrorDeUso("%s no tiene revision/, así que no hay nada que podar" % ticket)
    en_head, en_el_indice, cambiados = _estado_de_git(ticket)
    try:
        en_disco = {"%s/%s" % (REVISION, r) for r in _archivos(revision)}
    except OSError as error:
        raise ErrorDeUso("no se pudo leer %s: %s" % (revision, error))
    carpetas, sueltos = {}, 0
    for ruta in sorted(en_disco | set(en_el_indice)):
        partes = ruta.split("/", 2)
        if len(partes) < 3:
            sueltos += 1
            continue
        carpeta = carpetas.setdefault(partes[1], {"van": [], "quedan": 0})
        if _se_poda(partes[1], partes[2]):
            commiteado = ruta in en_head and en_el_indice.get(ruta) == en_head[ruta]
            limpio = commiteado and (ruta not in cambiados or ruta not in en_disco)
            carpeta["van"].append(SeVa(ruta, ruta in en_el_indice, limpio, not limpio))
        else:
            carpeta["quedan"] += 1
    return carpetas, sueltos


def _cadena_previo(revision, ronda):
    if not CARPETA_RE.fullmatch(ronda):
        raise ErrorDeUso("--quedan toma el nombre de una ronda de %s/ (<fecha>-<modo>[-<n>]), no %s" % (REVISION, ronda))
    cadena, nombre = [], ronda
    while nombre is not None:
        if nombre in cadena:
            raise ErrorDeUso("la cadena previo vuelve a %s/%s" % (REVISION, nombre))
        try:
            with open(os.path.join(revision, nombre, RECIBO), encoding="utf-8-sig") as f:
                datos = json.load(f)
        except (OSError, ValueError) as error:
            raise ErrorDeUso("no se pudo leer %s/%s/%s: %s" % (REVISION, nombre, RECIBO, error))
        if not isinstance(datos, dict):
            raise ErrorDeUso("%s/%s/%s no tiene la forma de un recibo" % (REVISION, nombre, RECIBO))
        cadena.append(nombre)
        previo = datos.get("previo")
        if previo is None:
            nombre = None
        elif isinstance(previo, str) and previo.startswith(REVISION + "/") and CARPETA_RE.fullmatch(previo[len(REVISION) + 1:]):
            nombre = previo[len(REVISION) + 1:]
        else:
            raise ErrorDeUso("el recibo de %s/%s trae un previo que no es una ronda de este ticket: %r" % (REVISION, nombre, previo))
    return cadena


def quedan(ticket, ronda):
    if not os.path.isdir(ticket):
        raise ErrorDeUso("no existe la carpeta del ticket %s" % ticket)
    revision = os.path.join(ticket, REVISION)
    if not os.path.isdir(revision):
        raise ErrorDeUso("%s no tiene revision/, así que no hay nada que commitear" % ticket)
    _comprobar_repo(ticket)
    r = _git(ticket, "rev-parse", "--show-prefix")
    if r.returncode != 0:
        raise ErrorDeUso("git rev-parse falló en %s: %s" % (ticket, _error_de(r)))
    prefijo = os.fsdecode(r.stdout).rstrip("\n")
    cadena = set(_cadena_previo(revision, ronda))
    try:
        archivos = _archivos(revision)
    except OSError as error:
        raise ErrorDeUso("no se pudo leer %s: %s" % (revision, error))
    salida = []
    for relativa in archivos:
        partes = relativa.split("/", 1)
        if len(partes) == 2 and partes[0] in cadena and not _se_poda(*partes):
            salida.append("%s%s/%s" % (prefijo, REVISION, relativa))
    return sorted(salida)


def _plural(n):
    return "%d archivo" % n if n == 1 else "%d archivos" % n


def lineas_del_plan(carpetas, sueltos):
    lineas, van, quedan, sin_historial = [], 0, sueltos, 0
    for nombre in sorted(carpetas):
        carpeta = carpetas[nombre]
        n, m = len(carpeta["van"]), carpeta["quedan"]
        k = sum(1 for v in carpeta["van"] if v.sin_historial)
        if CARPETA_RE.fullmatch(nombre):
            lineas.append("%s: se van %d%s, quedan %d" % (nombre, n, " (%d sin commitear)" % k if k else "", m))
        elif nombre.endswith(SOMBRA):
            lineas.append("%s: queda entera, es un caso del modo sombra (%s)" % (nombre, _plural(m)))
        else:
            lineas.append("%s: queda entera, no tiene la forma de una ronda (%s)" % (nombre, _plural(m)))
        van, quedan, sin_historial = van + n, quedan + m, sin_historial + k
    if sueltos:
        lineas.append("sueltos en %s/: quedan %d" % (REVISION, sueltos))
    lineas.append("total: se van %d de %s, quedan %d" % (van, _plural(van + quedan), quedan))
    partes = []
    if van - sin_historial:
        partes.append("lo commiteado (%d) sale con git rm y queda en el historial" % (van - sin_historial))
    if sin_historial:
        partes.append("lo sin commitear (%d) se borra del disco, sin historial" % sin_historial)
    lineas.append("; ".join(partes) if partes else NADA)
    return lineas, van


def _tandas(rutas):
    tanda, largo = [], 0
    for ruta in rutas:
        if tanda and (len(tanda) == TANDA or largo + len(ruta) > TOPE_DE_LA_TANDA):
            yield tanda
            tanda, largo = [], 0
        tanda.append(ruta)
        largo += len(ruta) + 1
    if tanda:
        yield tanda


def _quitar_vacias(carpeta, raiz):
    if not _dentro(carpeta, raiz):
        return 0
    quitadas = 0
    with os.scandir(carpeta) as entradas:
        hijas = [e.path for e in entradas if e.is_dir(follow_symlinks=False) and not _es_enlace(e)]
    for hija in hijas:
        quitadas += _quitar_vacias(hija, raiz)
    try:
        os.rmdir(carpeta)
    except OSError:
        return quitadas
    return quitadas + 1


def _borrar(ticket, van):
    revision = os.path.join(ticket, REVISION)
    fuera = [v.ruta for v in van if not _dentro(os.path.join(ticket, *v.ruta.split("/")), revision)]
    if fuera:
        raise FallaAlBorrar("%d ruta(s) del plan caen fuera de revision/ por un enlace, y no se borró nada: %s"
                            % (len(fuera), ", ".join(fuera[:3])))
    hechos = 0
    limpios = [v.ruta for v in van if v.rastreado and v.limpio]
    forzados = [v.ruta for v in van if v.rastreado and not v.limpio]
    for opciones, rutas in ((("rm", "-q"), limpios), (("rm", "-q", "-f"), forzados)):
        for tanda in _tandas(rutas):
            try:
                r = _git(ticket, *opciones, "--", *tanda)
            except ErrorDeUso as error:
                raise FallaAlBorrar("git rm falló después de podar %d de %d: %s" % (hechos, len(van), error))
            if r.returncode != 0:
                raise FallaAlBorrar("git rm falló después de podar %d de %d: %s" % (hechos, len(van), _error_de(r)))
            hechos += len(tanda)
    for v in van:
        if v.rastreado:
            continue
        try:
            os.remove(os.path.join(ticket, *v.ruta.split("/")))
        except FileNotFoundError:
            pass
        except OSError as error:
            raise FallaAlBorrar("no se pudo borrar %s después de podar %d de %d: %s" % (v.ruta, hechos, len(van), error))
        hechos += 1


def aplicar(ticket, carpetas):
    van = [v for nombre in sorted(carpetas) for v in carpetas[nombre]["van"]]
    _borrar(ticket, van)
    vacias = 0
    for nombre in sorted(carpetas):
        ronda = os.path.join(ticket, REVISION, nombre)
        if carpetas[nombre]["van"] and os.path.isdir(ronda) and not _ruta_enlazada(ronda):
            vacias += _quitar_vacias(ronda, os.path.join(ticket, REVISION))
    sin_historial = sum(1 for v in van if v.sin_historial)
    partes = []
    if len(van) - sin_historial:
        partes.append("%d con git rm, que quedan en el historial y entran en el commit de cierre" % (len(van) - sin_historial))
    if sin_historial:
        partes.append("%d borrados del disco, sin historial" % sin_historial)
    texto = "podados %d: %s" % (len(van), ", y ".join(partes))
    if vacias:
        texto += "; %d carpeta%s vacía%s quitada%s" % ((vacias,) + (("", "", "") if vacias == 1 else ("s", "s", "s")))
    return texto


def construir_parser():
    p = argparse.ArgumentParser(prog="podar_revision.py", allow_abbrev=False, description=DESCRIPCION, epilog=CODIGOS)
    p.add_argument("ticket", help="la carpeta del ticket, la que tiene revision/")
    p.add_argument("--aplicar", action="store_true", help="borra lo listado; sin la opción, solo lista")
    p.add_argument("--quedan", metavar="RONDA",
                   help="el nombre de la ronda sellada en revision/ (<fecha>-<modo>[-<n>]): lista lo que la poda deja de ella y "
                        "de cada ronda de su cadena previo, que es lo que se commitea al sellar; no borra nada")
    return p


def main(argv=None):
    try:
        args = construir_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        if args.quedan is not None:
            if args.aplicar:
                raise ErrorDeUso("--quedan solo lista lo que se commitea al sellar: no va con --aplicar")
            for ruta in quedan(args.ticket, args.quedan):
                print(ruta)
            return 0
        carpetas, sueltos = planear(args.ticket)
    except ErrorDeUso as exc:
        print("podar_revision: %s" % exc, file=sys.stderr)
        return 2
    lineas, van = lineas_del_plan(carpetas, sueltos)
    for linea in lineas:
        print(linea)
    if not van:
        return 0
    if not args.aplicar:
        print("sin --aplicar no se borró nada")
        return 0
    sys.stdout.flush()
    try:
        print(aplicar(args.ticket, carpetas))
    except FallaAlBorrar as exc:
        print("podar_revision: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
