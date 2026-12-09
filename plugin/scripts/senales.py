import sys

sys.dont_write_bytecode = True

import argparse
import os
import re

import config_loader
import reglas
from odd_ws.comun import raiz_de_instancia

SIN_ALCANCE = "sin archivos en su alcance: el corpus no prueba nada, así que esta señal no basta para graduar la regla"
SIN_POSITIVO = ("sin caso positivo: «%s» no aparece en ningún archivo de la capa del corpus, así que este conteo no prueba nada: "
                "revisa el patrón")
UNIDAD_RE = re.compile(r"[A-Za-z]:")


def _patron(parser, opcion, texto):
    try:
        return re.compile(texto, re.MULTILINE)
    except re.error as exc:
        parser.error("%s no es una expresión regular válida: %s (%s)" % (opcion, texto, exc))


def _carpeta(parser, texto):
    limpia = texto.replace("\\", "/")
    while limpia.startswith("./"):
        limpia = limpia[2:]
    limpia = limpia.rstrip("/")
    if not limpia or texto.startswith(("/", "\\")) or UNIDAD_RE.match(texto) or any(p in ("", ".", "..") for p in limpia.split("/")):
        parser.error("--carpeta espera una ruta relativa al corpus, con / y sin . ni .. (por ejemplo, vistas o db/vistas); vino %r" % texto)
    return limpia


def _alcance(parser, args):
    if args.carpeta is not None:
        buscada = "/%s/" % _carpeta(parser, args.carpeta)
        return (lambda ctx: buscada in "/" + ctx["relativa"]), "carpeta %s" % buscada[1:]
    if args.prefijo is not None:
        if not args.prefijo or "/" in args.prefijo or "\\" in args.prefijo:
            parser.error("--prefijo espera el comienzo del nombre de un archivo, sin carpetas (por ejemplo, v_); vino %r" % args.prefijo)
        return (lambda ctx: ctx["relativa"].rsplit("/", 1)[-1].startswith(args.prefijo)), "prefijo %s" % args.prefijo
    patron = _patron(parser, "--patron", args.patron)
    return (lambda ctx: patron.search(ctx["texto"]) is not None), "patrón «%s»" % args.patron


def contar(capa, corpus, extensiones, alcance, etiqueta, premisa, texto_de_la_premisa, prohibe):
    _, recorrido = reglas._el_corpus(corpus, extensiones, None)
    en_su_alcance, positivo, positivo_fuera = [], None, None
    for ruta in recorrido.archivos:
        ctx = reglas.ctx_de(corpus, ruta, capa)
        aparece = premisa.search(ctx["texto"]) is not None
        if alcance(ctx):
            en_su_alcance.append((ctx["relativa"], aparece != prohibe))
            positivo = positivo or (ctx["relativa"] if aparece else None)
        elif aparece and positivo_fuera is None:
            positivo_fuera = ctx["relativa"]
    print("señal %s: %d de %d archivos de la capa %s" % (etiqueta, len(en_su_alcance), len(recorrido.archivos), capa))
    if not en_su_alcance:
        print(SIN_ALCANCE)
        return 1
    no_cumplen = [relativa for relativa, cumple in en_su_alcance if not cumple]
    print("premisa %s «%s»: cumplen %d, no cumplen %d%s" % ("prohíbe" if prohibe else "exige", texto_de_la_premisa,
                                                           len(en_su_alcance) - len(no_cumplen), len(no_cumplen),
                                                           " (por ejemplo, %s)" % no_cumplen[0] if no_cumplen else ""))
    if positivo is not None:
        print("caso positivo: %s" % positivo)
    elif positivo_fuera is not None:
        print("caso positivo, fuera de su alcance: %s" % positivo_fuera)
    else:
        print(SIN_POSITIVO % texto_de_la_premisa)
        return 1
    return 0


def construir_parser():
    p = argparse.ArgumentParser(
        prog="senales.py", allow_abbrev=False,
        description="Cuenta, sin escribir nada, cuántos archivos de la capa CAPA bajo CORPUS caen en el alcance de una señal (una "
                    "carpeta, un prefijo del nombre o un patrón del contenido) y cuántos de ellos cumplen la premisa que la regla "
                    "comprobaría, con un caso positivo: el primer archivo donde aparece el patrón de la premisa, en su alcance o, "
                    "si ahí no hay, fuera. El corpus es el de reglas.py --calibrar con la misma CAPA y CORPUS: sin .git, "
                    "node_modules, los enlaces ni lo que ignora un .gitignore del repo, y cada ruta es relativa a CORPUS, como la ve "
                    "la regla al calibrarse. Cada REGEX es de Python y se busca en el texto entero del archivo con re.MULTILINE "
                    "(^ y $ son de cada línea); distingue mayúsculas, salvo con (?i) al comienzo. Sale con 0 si contó archivos en "
                    "el alcance con un caso positivo, con 1 si el conteo no prueba nada (0 archivos en el alcance, o una premisa "
                    "que no aparece en ningún archivo de la capa del corpus) y con 2 por un error de uso o de entorno.")
    p.add_argument("capa", metavar="CAPA", help="la capa de workspace.config.json cuyas extensiones arman el corpus")
    p.add_argument("corpus", metavar="CORPUS", help="la carpeta que calibras con reglas.py --calibrar CAPA CORPUS")
    senal = p.add_mutually_exclusive_group(required=True)
    senal.add_argument("--carpeta", metavar="RUTA",
                       help="la señal es una carpeta: entran los archivos bajo RUTA en cualquier nivel del corpus, como los mira "
                            "una regla con (^|/)RUTA/ (por ejemplo, vistas o db/vistas)")
    senal.add_argument("--prefijo", metavar="PREFIJO",
                       help="la señal es el comienzo del nombre del archivo, en cualquier carpeta (por ejemplo, v_)")
    senal.add_argument("--patron", metavar="REGEX",
                       help="la señal es un patrón del contenido: entran los archivos donde aparece (por ejemplo, ^CREATE\\s+VIEW)")
    premisa = p.add_mutually_exclusive_group(required=True)
    premisa.add_argument("--exige", metavar="REGEX",
                         help="la premisa: cumple el archivo donde aparece (por ejemplo, activo\\s*=\\s*1)")
    premisa.add_argument("--prohibe", metavar="REGEX",
                         help="la premisa de una regla que prohíbe algo: cumple el archivo donde no aparece")
    p.add_argument("--raiz", help="raíz de la instancia (por defecto, la de la sesión)")
    return p


def main(argv=None):
    parser = construir_parser()
    try:
        args = parser.parse_args(argv)
        alcance, etiqueta = _alcance(parser, args)
        prohibe = args.prohibe is not None
        texto_de_la_premisa = args.prohibe if prohibe else args.exige
        premisa = _patron(parser, "--prohibe" if prohibe else "--exige", texto_de_la_premisa)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        raiz = args.raiz or raiz_de_instancia(os.environ, os.getcwd())
        if raiz is None:
            raise reglas.ErrorEntorno("no hay %s en la carpeta de la sesion ni en sus padres (pasa --raiz)" % config_loader.NOMBRE)
        datos = reglas._capa(raiz, args.capa)
        if not os.path.isdir(args.corpus):
            raise reglas.ErrorEntorno("%s no es una carpeta" % args.corpus)
    except reglas.ErrorEntorno as exc:
        print("senales: %s" % exc, file=sys.stderr)
        return 2
    return contar(args.capa, args.corpus, {e.lower() for e in datos["extensions"]}, alcance, etiqueta, premisa,
                  texto_de_la_premisa, prohibe)


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print("senales: error interno (%s)" % exc, file=sys.stderr)
        sys.exit(2)
