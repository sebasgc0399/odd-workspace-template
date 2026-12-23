import re
import subprocess
import sys

ROADMAP = "odd/roadmap.md"
MOTIVO_RE = re.compile(r"\b(pedida|vivida|irreversible)\b", re.IGNORECASE)
ABIERTA_RE = re.compile(r"(nueva|en la cola|estudiando)\b", re.IGNORECASE)
CELDA_RE = re.compile(r"(?<!\\)\|")
FILA_RE = re.compile(r"\| I\d+ \|")
USO = "uso: filtro_de_ideas.py [--archivo <roadmap.md>]  (sin --archivo, lee el odd/roadmap.md stageado)"


class RoadmapRoto(Exception):
    pass


def filas_de_ideas(texto):
    partes = texto.split("\n## Ideas\n", 1)
    if len(partes) != 2:
        raise RoadmapRoto("el roadmap no tiene la sección «## Ideas»")
    filas = []
    for linea in partes[1].split("\n## ", 1)[0].split("\n"):
        if not FILA_RE.match(linea):
            continue
        celdas = [celda.strip() for celda in CELDA_RE.split(linea.strip())[1:-1]]
        if len(celdas) != 6:
            raise RoadmapRoto("la fila %s no tiene las 6 columnas de «Ideas» (un | sin escapar la parte): %s"
                              % (linea.split("|")[1].strip(), linea[:120]))
        filas.append(celdas)
    return filas


def sin_motivo(texto):
    abiertas = [fila for fila in filas_de_ideas(texto) if ABIERTA_RE.match(fila[5])]
    return [fila[0] for fila in abiertas if not MOTIVO_RE.search(fila[5])], len(abiertas)


def _stageado():
    r = subprocess.run(["git", "show", ":" + ROADMAP], capture_output=True)
    if r.returncode != 0:
        detalle = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RoadmapRoto("git show :%s: %s" % (ROADMAP, detalle[0] if detalle else "salió con %d" % r.returncode))
    return r.stdout.decode("utf-8").replace("\r\n", "\n")


def main(argv):
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    if argv and not (len(argv) == 2 and argv[0] == "--archivo"):
        print(USO, file=sys.stderr)
        return 2
    try:
        if argv:
            with open(argv[1], encoding="utf-8") as archivo:
                texto = archivo.read()
        else:
            texto = _stageado()
        faltan, abiertas = sin_motivo(texto)
    except (OSError, UnicodeDecodeError, RoadmapRoto) as error:
        print("filtro de ideas: no pude leer el roadmap: %s" % error, file=sys.stderr)
        return 1
    if faltan:
        print("filtro de ideas: estas filas abiertas de «Ideas» no dicen en su Estado por qué entran: pedida (por quién), vivida (dónde) o "
              "irreversible (qué se pierde). Sin uno de los tres, ciérrala con su porqué: %s" % ", ".join(faltan), file=sys.stderr)
        return 1
    print("filtro de ideas: %d idea(s) abiertas, todas con su motivo" % abiertas)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
