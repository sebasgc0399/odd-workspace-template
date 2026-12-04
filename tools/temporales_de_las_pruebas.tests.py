import ast
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin" / "scripts"))

from odd_ws.comun import entorno_git


def suites(raiz):
    r = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "--", "*.tests.py"], cwd=str(raiz),
                       capture_output=True, text=True, encoding="utf-8", env=entorno_git())
    if r.returncode != 0:
        error = [linea.strip() for linea in r.stderr.splitlines() if linea.strip()]
        raise AssertionError("esta prueba necesita un checkout de git: git ls-files falló en %s (código %d%s)"
                             % (raiz, r.returncode, ": " + error[-1] if error else ""))
    return [raiz / linea for linea in r.stdout.splitlines() if linea]


def _llamadas(fuente, nombre):
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Call):
            funcion = nodo.func
            if (funcion.id if isinstance(funcion, ast.Name) else getattr(funcion, "attr", None)) == nombre:
                yield nodo


def _argumento(llamada, nombre, posicion=None):
    for palabra in llamada.keywords:
        if palabra.arg == nombre:
            return palabra.value
    return llamada.args[posicion] if posicion is not None and posicion < len(llamada.args) else None


def _puede_ser_verdadero(valor):
    return valor is not None and not (isinstance(valor, ast.Constant) and not valor.value)


def lineas_que_callan(fuente):
    callan = [llamada.lineno for llamada in _llamadas(fuente, "rmtree")
              if _puede_ser_verdadero(_argumento(llamada, "ignore_errors", 1))]
    callan += [llamada.lineno for llamada in _llamadas(fuente, "TemporaryDirectory")
               if _puede_ser_verdadero(_argumento(llamada, "ignore_cleanup_errors"))]
    return sorted(set(callan))


def borra_con_onexc(fuente):
    return any(_argumento(llamada, "onexc") is not None for llamada in _llamadas(fuente, "rmtree"))


def test_ninguna_suite_borra_sus_temporales_callando_el_error():
    halladas = suites(RAIZ)
    assert any(ruta.name == "writer_guard.tests.py" and borra_con_onexc(ruta.read_text(encoding="utf-8")) for ruta in halladas), \
        "control positivo: la lista de suites trae writer_guard.tests.py y su _borrar"
    callan = ["%s:%d" % (ruta.relative_to(RAIZ).as_posix(), numero)
              for ruta in halladas
              for numero in lineas_que_callan(ruta.read_text(encoding="utf-8"))]
    assert not callan, ("borran con ignore_errors o ignore_cleanup_errors, y en Windows el borrado falla callado: %s"
                        % ", ".join(callan))


def test_ve_el_borrado_que_calla_partido_en_lineas_posicional_y_en_un_temporal():
    callan = (("en una línea", "shutil.rmtree(base, ignore_errors=True)\n", [1]),
              ("partido en varias líneas", "x = 1\nshutil.rmtree(\n    base,\n    ignore_errors=True,\n)\n", [2]),
              ("posicional", "from shutil import rmtree\nrmtree(base, True)\n", [2]),
              ("con un valor que no se puede leer", "shutil.rmtree(base, ignore_errors=callar)\n", [1]),
              ("un temporal", "with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:\n    pass\n", [1]))
    for forma, fuente, lineas in callan:
        assert lineas_que_callan(fuente) == lineas, (forma, lineas_que_callan(fuente))
    limpias = (("con onexc", "shutil.rmtree(base, onexc=_quitar)\n"),
               ("ignore_errors en falso", "shutil.rmtree(base, ignore_errors=False)\n"),
               ("posicional en falso", "rmtree(base, False)\n"),
               ("un temporal sin la opción", "tempfile.TemporaryDirectory()\n"),
               ("un temporal en falso", "tempfile.TemporaryDirectory(ignore_cleanup_errors=False)\n"),
               ("el texto de un mensaje", 'print("rmtree(base, ignore_errors=True)")\n'))
    for forma, fuente in limpias:
        assert lineas_que_callan(fuente) == [], (forma, lineas_que_callan(fuente))
    assert borra_con_onexc("shutil.rmtree(\n    base,\n    onexc=_quitar,\n)\n"), "partido en varias líneas"
    assert not borra_con_onexc('print("rmtree(base, onexc=x)")\n'), "el texto de un mensaje"


@contextlib.contextmanager
def git_aislado(base, heredadas=None):
    (base / "global").write_text("", encoding="utf-8")
    (base / "sistema").write_text("", encoding="utf-8")
    nuevas = {"GIT_CONFIG_GLOBAL": str(base / "global"), "GIT_CONFIG_SYSTEM": str(base / "sistema"), "GIT_CONFIG_NOSYSTEM": "1",
              "GIT_CEILING_DIRECTORIES": str(base), **(heredadas or {})}
    previas = {clave: os.environ.get(clave) for clave in nuevas}
    os.environ.update(nuevas)
    try:
        yield
    finally:
        for clave, valor in previas.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def test_fuera_de_un_checkout_de_git_falla_con_una_linea_que_lo_dice():
    repo = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=str(RAIZ), capture_output=True, text=True,
                          encoding="utf-8", env=entorno_git()).stdout.strip()
    for heredadas in ({}, {"GIT_DIR": repo, "GIT_INDEX_FILE": str(Path(repo) / "index")}):
        with tempfile.TemporaryDirectory(prefix="temporales-test-") as carpeta:
            copia = Path(carpeta) / "copia"
            copia.mkdir()
            with git_aislado(Path(carpeta), heredadas):
                try:
                    suites(copia)
                except AssertionError as error:
                    mensaje = str(error)
                else:
                    raise AssertionError("fuera de un checkout de git, la lista de suites no puede salir vacía y en verde "
                                         "(variables heredadas: %s)" % sorted(heredadas))
        esperado = "esta prueba necesita un checkout de git: git ls-files falló en %s (código 128" % copia
        assert mensaje.startswith(esperado) and "\n" not in mensaje, mensaje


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
