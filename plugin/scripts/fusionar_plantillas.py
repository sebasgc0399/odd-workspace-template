import sys

sys.dont_write_bytecode = True

import argparse
import difflib
import os
from pathlib import Path

import config_loader
from odd_ws import plantillas_instancia as plantillas
from odd_ws.archivos import reemplazar
from odd_ws.comun import motivo_sin_instancia, raiz_de_instancia

DESCRIPCION = ("Ayuda a fusionar una copia editada de una plantilla del plugin (el CLAUDE.md raíz, la plantilla de los tickets, el "
               ".githooks/pre-commit o la prueba de las reglas de una capa). --diff muestra qué cambió la plantilla entre la versión "
               "de tu copia y la del plugin, con el nombre de tu proyecto; no escribe. --fusionar propone la fusión de 3 vías "
               "(git merge-file) y, con --escribir, reemplaza la copia por ella. Si la fusión choca, muestra solo los bloques en "
               "conflicto: con --escribir, en cada uno queda tu versión. Si la copia es código, con un conflicto no escribe nada.")
CODIGOS = "Sale con 0; con --fusionar, con la cantidad de conflictos; con 255 por un error de uso o de entorno."
ERROR = 255
MAXIMO_DE_CONFLICTOS = 254
INICIO, FIN = "<<<<<<< ", ">>>>>>> "


class NoSePuede(Exception):
    pass


def _raiz(argumento):
    if argumento:
        if not (Path(argumento) / config_loader.NOMBRE).is_file():
            raise NoSePuede(f"{argumento} no es la raíz de una instancia: no tiene {config_loader.NOMBRE}")
        return Path(argumento)
    raiz = raiz_de_instancia(os.environ, os.getcwd())
    if raiz is None:
        raise NoSePuede(motivo_sin_instancia(os.environ, os.getcwd(),
                                             f"no hay {config_loader.NOMBRE} en la carpeta de la sesión ni en sus padres (pasa --raiz)"))
    return Path(raiz)


def _relativa(raiz, ruta):
    camino = Path(ruta)
    if camino.is_absolute():
        try:
            camino = Path(os.path.abspath(camino)).relative_to(os.path.abspath(raiz))
        except ValueError:
            raise NoSePuede(f"{ruta} está fuera de la instancia {raiz}")
    return camino.as_posix()


def preparar(raiz, plugin, ruta):
    revision = plantillas.revisar(raiz, plugin)
    if revision.rota:
        raise NoSePuede(f"la config está rota ({revision.rota}): lo dice el ítem config de /odd-ws:doctor")
    if revision.error:
        raise NoSePuede(f"{revision.error}. {revision.ayuda}")
    revisada = next((r for r in revision.revisadas if r.ruta == ruta), None)
    if revisada is None:
        rutas = [copia.ruta for copia in plantillas.copias(raiz)]
        if ruta in rutas:
            raise NoSePuede(f"{ruta} no existe en la instancia: no hay nada que fusionar")
        raise NoSePuede(f"{ruta} no es una copia de una plantilla del plugin; las de esta instancia son {', '.join(rutas)}")
    tabla, _ = plantillas.leer_tabla(plugin)
    try:
        return plantillas.preparar_fusion(raiz, plugin, revisada, revision.base, revision.actual, tabla)
    except plantillas.NoSeFusiona as error:
        raise NoSePuede(str(error))


def _unificado(antes, despues, de, a):
    lineas = difflib.unified_diff(antes.splitlines(keepends=True), despues.splitlines(keepends=True), fromfile=de, tofile=a)
    return "".join(linea if linea.endswith("\n") else linea + "\n" for linea in lineas)


def diff(fusion):
    return _unificado(fusion.base, fusion.nueva, f"{fusion.ruta} en la {fusion.desde}", f"{fusion.ruta} en la {fusion.actual}")


def _merge_file(fusion, *opciones):
    try:
        resultado = plantillas.fusion_de_3_vias(fusion, *opciones)
    except plantillas.NoSeFusiona as error:
        raise NoSePuede(str(error))
    if not 0 <= resultado.returncode <= 127:
        raise NoSePuede("git merge-file falló: " + (resultado.stderr.decode("utf-8", "replace").strip() or f"salió con {resultado.returncode}"))
    return resultado.returncode, resultado.stdout.decode("utf-8")


def fusionar(fusion):
    if plantillas.CON_MARCADORES.search(fusion.copia):
        raise NoSePuede(f"{fusion.ruta} tiene marcadores de conflicto (<<<<<<<): resuélvelos y vuelve a fusionar")
    if plantillas.trae_lo_nuevo(fusion):
        return fusion.copia, []
    conflictos, texto = _merge_file(fusion)
    bloques = []
    if conflictos:
        bloques = _bloques(texto, plantillas.etiqueta(fusion.actual))
        if not bloques:
            raise NoSePuede(f"git merge-file dice que hay {conflictos} conflictos y no se encuentran sus marcadores")
        quedan, texto = _merge_file(fusion, "--ours")
        if quedan:
            raise NoSePuede(f"git merge-file --ours dejó {quedan} conflictos sin resolver")
    falta = plantillas.lo_que_falta(fusion, fusion.copia)
    if any(falta) and plantillas.lo_que_falta(fusion, texto) == falta:
        texto = fusion.copia
    return texto, bloques


def _bloques(texto, final):
    bloques, actual = [], None
    for linea in texto.splitlines(keepends=True):
        limpia = linea.rstrip("\r\n")
        if actual is None and limpia == INICIO + plantillas.TU_COPIA:
            actual = [linea]
        elif actual is not None:
            actual.append(linea)
            if limpia == FIN + final:
                bloques.append("".join(actual))
                actual = None
    return bloques


def _conflictos(fusion, bloques, escrita, plugin):
    cuantos = "1 conflicto" if len(bloques) == 1 else f"{len(bloques)} conflictos"
    sin_escribir = (f"{fusion.ruta}: {cuantos} entre tu copia y la plantilla de la {fusion.actual}, desde la de la {fusion.desde}. "
                    "No se escribió nada")
    lo_suyo = _unificado(fusion.base, fusion.copia, plantillas.etiqueta(fusion.desde), plantillas.TU_COPIA)
    if fusion.plantilla not in plantillas.DE_TEXTO:
        nueva = os.path.abspath(plugin / plantillas.CARPETA / fusion.plantilla).replace(os.sep, "/")
        return (f"{sin_escribir}: es código, y una fusión a medias puede romperlo. Copia encima la plantilla nueva ({nueva}), vuelve a poner "
                "a mano tus cambios, que son los de abajo, y commitéala. Cuando no te falte ninguna editada, corre /odd-ws:doctor "
                f"--arreglar {plantillas.ID} {plantillas.DEJAR_EDITADAS}.\n\n" + lo_suyo)
    if escrita:
        cabecera = (f"{fusion.ruta}: fusionada con la plantilla de la {fusion.actual}. Donde chocan ({cuantos}) quedó tu versión, y lo de la "
                    "plantilla quedó fuera: es lo que va después de ======= en cada bloque. Pasa a la copia lo que quieras de ahí, revisa "
                    "el cambio con git diff y commitéala. Cuando no te falte ninguna editada, corre /odd-ws:doctor --arreglar "
                    f"{plantillas.ID} {plantillas.DEJAR_EDITADAS}.\n")
    else:
        cabecera = f"{sin_escribir}. Con --escribir se escribe la fusión y, donde chocan, queda tu versión.\n"
    return (cabecera + "".join("\n" + (bloque if bloque.endswith("\n") else bloque + "\n") for bloque in bloques)
            + f"\nTus cambios sobre la {plantillas.etiqueta(fusion.desde)}; lo demás de cada bloque es texto viejo de la plantilla:\n\n{lo_suyo}")


def correr(args):
    raiz = _raiz(args.raiz)
    plugin = Path(args.plugin) if args.plugin else Path(__file__).resolve().parent.parent
    ruta = _relativa(raiz, args.diff or args.fusionar)
    fusion = preparar(raiz, plugin, ruta)
    if fusion.desde == fusion.actual:
        como = ("ya está al día con la plantilla de" if fusion.copia == fusion.nueva
                else f"está editada, y {config_loader.NOMBRE} ya anota")
        print(f"{ruta} {como} la {fusion.actual}, la del plugin: no hay nada que fusionar")
        return 0
    if fusion.base == fusion.nueva:
        print(f"{ruta}: la plantilla no cambió de la {fusion.desde} a la {fusion.actual}: no hay nada que fusionar")
        return 0
    if args.diff:
        sys.stdout.write(diff(fusion))
        return 0
    fusionada, bloques = fusionar(fusion)
    codigo = min(len(bloques), MAXIMO_DE_CONFLICTOS)
    if fusionada == fusion.copia and not bloques:
        print(f"{ruta} ya tiene los cambios de la plantilla de la {fusion.actual}: no hay nada que escribir")
        return 0
    if not args.escribir or (bloques and fusion.plantilla not in plantillas.DE_TEXTO):
        sys.stdout.write(_conflictos(fusion, bloques, False, plugin) if bloques else fusionada)
        return codigo
    if os.path.islink(raiz / ruta):
        raise NoSePuede(f"{ruta} es un enlace: escribe la fusión a mano en el archivo al que apunta")
    try:
        reemplazar(raiz / ruta, fusionada.encode("utf-8"))
    except OSError as error:
        raise NoSePuede(f"no se pudo escribir {ruta} ({error})")
    if bloques:
        sys.stdout.write(_conflictos(fusion, bloques, True, plugin))
    else:
        print(f"{ruta}: fusionada con la plantilla de la {fusion.actual}. Revisa el cambio con git diff, commitéala y corre "
              f"/odd-ws:doctor --arreglar {plantillas.ID}.")
    return codigo


def main(argv=None):
    p = argparse.ArgumentParser(prog="fusionar_plantillas.py", allow_abbrev=False, description=DESCRIPCION, epilog=CODIGOS)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--diff", metavar="COPIA", help="muestra qué cambió la plantilla de esa copia desde su versión; no escribe")
    modo.add_argument("--fusionar", metavar="COPIA", help="propone la fusión de 3 vías de esa copia con la plantilla del plugin")
    p.add_argument("--escribir", action="store_true", help="con --fusionar: reemplaza la copia por la fusión; donde chocan, queda tu versión (si es código, no escribe)")
    p.add_argument("--raiz", help="raíz de la instancia (por defecto, la de la sesión)")
    p.add_argument("--plugin", help="raíz del plugin (por defecto, la de este script)")
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return ERROR if exc.code else 0
    if args.escribir and args.fusionar is None:
        print("fusionar_plantillas: --escribir va con --fusionar", file=sys.stderr)
        return ERROR
    try:
        return correr(args)
    except NoSePuede as exc:
        print(f"fusionar_plantillas: {exc}", file=sys.stderr)
        return ERROR


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"fusionar_plantillas: error interno ({exc})", file=sys.stderr)
        sys.exit(ERROR)
