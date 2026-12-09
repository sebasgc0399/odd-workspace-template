import re
import subprocess
import sys

ROADMAP = "odd/roadmap.md"
CRITERIOS = ("uso real", "barato", "irreversible", "queda abierta")
GUARD_RE = re.compile(r"\bguards?\b|\bguard_comandos\b|\bwriter_guard\b", re.IGNORECASE)
NEGRITA_RE = re.compile(r"\*\*(.+?)\*\*")
SCRIPT_RE = re.compile(r"`(?:guard_comandos|writer_guard)(?:\.py)?`")
CERRADA_RE = re.compile(r"(hecha|descartada)\b", re.IGNORECASE)
CELDA_RE = re.compile(r"(?<!\\)\|")
FILA_RE = re.compile(r"\| I\d+ \|")
USO = "uso: filtro_de_guards.py [--archivo <roadmap.md>]  (sin --archivo, lee el odd/roadmap.md stageado)"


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


def es_de_guard(idea):
    titulo = NEGRITA_RE.match(idea)
    return bool((titulo and GUARD_RE.search(titulo.group(1))) or SCRIPT_RE.search(idea))


def sin_criterio(texto):
    faltan, abiertas = [], 0
    for numero, _fecha, _fuente, idea, recicla, estado in filas_de_ideas(texto):
        if not es_de_guard(idea) or CERRADA_RE.match(estado):
            continue
        abiertas += 1
        if not any(criterio in " ".join((idea, recicla, estado)).lower() for criterio in CRITERIOS):
            faltan.append(numero)
    return faltan, abiertas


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
        faltan, abiertas = sin_criterio(texto)
    except (OSError, UnicodeDecodeError, RoadmapRoto) as error:
        print("filtro de guards: no pude leer el roadmap: %s" % error, file=sys.stderr)
        return 1
    if faltan:
        print("filtro de guards: estas filas de guard de «Ideas» no nombran su criterio de I111 (uso real, barato o irreversible) "
              "ni la razón por la que quedan abiertas («queda abierta: …»): %s" % ", ".join(faltan), file=sys.stderr)
        return 1
    print("filtro de guards: %d fila(s) de guard abiertas en «Ideas», todas con su criterio" % abiertas)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
