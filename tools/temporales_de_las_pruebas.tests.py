import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CALLA = re.compile(r"rmtree\([^)]*ignore_errors\s*=\s*True")
FUERZA = re.compile(r"rmtree\([^)]*onexc\s*=")


def suites(raiz):
    listado = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "--", "*.tests.py"], cwd=str(raiz),
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [raiz / linea for linea in listado.splitlines() if linea]


def test_ninguna_suite_borra_sus_temporales_callando_el_error():
    halladas = suites(RAIZ)
    assert any(ruta.name == "writer_guard.tests.py" and FUERZA.search(ruta.read_text(encoding="utf-8")) for ruta in halladas), \
        "control positivo: la lista de suites trae writer_guard.tests.py y su _borrar"
    callan = ["%s:%d" % (ruta.relative_to(RAIZ).as_posix(), numero)
              for ruta in halladas
              for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1) if CALLA.search(linea)]
    assert not callan, "borran con ignore_errors=True, y en Windows el borrado falla callado: %s" % ", ".join(callan)


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
    fallas = 0
    for nombre, prueba in pruebas:
        try:
            prueba()
            print(f"ok    {nombre}")
        except AssertionError as error:
            fallas += 1
            print(f"FALLA {nombre}: {error}")
        except Exception as error:
            fallas += 1
            print(f"ERROR {nombre}: {type(error).__name__}: {error}")
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
