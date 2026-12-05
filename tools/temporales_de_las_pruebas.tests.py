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


FIRMAS = {"rmtree": (("path", "ignore_errors", "onerror"), ("onexc", "dir_fd"), "ignore_errors"),
          "TemporaryDirectory": (("suffix", "prefix", "dir", "ignore_cleanup_errors"), ("delete",), "ignore_cleanup_errors")}


def _llamadas(fuente, nombre):
    arbol = ast.parse(fuente)
    nombres = {nombre} | {alias.asname for nodo in ast.walk(arbol) if isinstance(nodo, ast.ImportFrom)
                          for alias in nodo.names if alias.name == nombre and alias.asname}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            funcion = nodo.func
            if (isinstance(funcion, ast.Name) and funcion.id in nombres) or (isinstance(funcion, ast.Attribute) and funcion.attr == nombre):
                yield nodo


def _puede_ser_verdadero(valor):
    return not (isinstance(valor, ast.Constant) and not valor.value)


def _puede_callar(llamada, firma):
    posicionales, por_nombre, opcion = firma
    nombres = [palabra.arg for palabra in llamada.keywords]
    sueltos = [argumento for argumento in llamada.args if not isinstance(argumento, ast.Starred)]
    if len(sueltos) > len(posicionales) or any(n is not None and n not in posicionales + por_nombre for n in nombres):
        return True
    if opcion in nombres:
        return _puede_ser_verdadero(llamada.keywords[nombres.index(opcion)].value)
    posicion = posicionales.index(opcion)
    if any(isinstance(argumento, ast.Starred) for argumento in llamada.args[:posicion + 1]):
        return True
    if posicion < len(llamada.args):
        return _puede_ser_verdadero(llamada.args[posicion])
    return None in nombres


def lineas_que_callan(fuente):
    return sorted({llamada.lineno for nombre, firma in FIRMAS.items()
                   for llamada in _llamadas(fuente, nombre) if _puede_callar(llamada, firma)})


def borra_con_onexc(fuente):
    return any(palabra.arg == "onexc" for llamada in _llamadas(fuente, "rmtree") for palabra in llamada.keywords)


def test_ninguna_suite_borra_sus_temporales_callando_el_error():
    halladas = suites(RAIZ)
    assert any(ruta.name == "writer_guard.tests.py" and borra_con_onexc(ruta.read_text(encoding="utf-8")) for ruta in halladas), \
        "control positivo: la lista de suites trae writer_guard.tests.py y su _borrar"
    callan = ["%s:%d" % (ruta.relative_to(RAIZ).as_posix(), numero)
              for ruta in halladas
              for numero in lineas_que_callan(ruta.read_text(encoding="utf-8"))]
    assert not callan, ("borran con ignore_errors o ignore_cleanup_errors, que en Windows hacen fallar callado el borrado, "
                        "o con argumentos que esta prueba no puede leer: %s" % ", ".join(callan))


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


def _revisar(callan, limpias):
    errores = ["%s: marca %r y debía marcar %r" % (forma, lineas_que_callan(fuente), lineas)
               for forma, fuente, lineas in callan if lineas_que_callan(fuente) != lineas]
    errores += ["%s: marca %r y no debía marcar nada" % (forma, lineas_que_callan(fuente))
                for forma, fuente in limpias if lineas_que_callan(fuente)]
    assert not errores, "; ".join(errores)


def test_el_cuarto_posicional_de_rmtree_no_es_onexc_y_el_de_un_temporal_es_ignore_cleanup_errors():
    _revisar((("un manejador en la cuarta posición de rmtree", "shutil.rmtree(ruta, False, None, _quitar)\n", [1]),
              ("un argumento que rmtree no tiene", "shutil.rmtree(ruta, callar=True)\n", [1]),
              ("ignore_cleanup_errors en la cuarta posición", 'tempfile.TemporaryDirectory(None, "x-", None, True)\n', [1]),
              ("la cuarta posición de un temporal sin poder leerla", 'tempfile.TemporaryDirectory(None, "x-", None, callar)\n', [1]),
              ("un quinto posicional en un temporal", 'tempfile.TemporaryDirectory(None, "x-", None, False, True)\n', [1])),
             (("el manejador en la tercera posición, la de onerror", "shutil.rmtree(ruta, False, _quitar)\n"),
              ("la cuarta posición de un temporal en falso", 'tempfile.TemporaryDirectory(None, "x-", None, False)\n'),
              ("un temporal con delete por nombre", 'tempfile.TemporaryDirectory(prefix="x-", delete=False)\n')))
    assert not borra_con_onexc("shutil.rmtree(ruta, False, None, _quitar)\n"), "onexc solo entra por nombre"


def test_lo_que_entra_por_kwargs_o_args_se_marca_si_puede_callar():
    _revisar((("rmtree con **kwargs", "shutil.rmtree(ruta, **opciones)\n", [1]),
              ("rmtree con onexc y **kwargs", "shutil.rmtree(ruta, onexc=_quitar, **opciones)\n", [1]),
              ("rmtree con *args", "shutil.rmtree(*argumentos)\n", [1]),
              ("rmtree con *args antes de ignore_errors", "shutil.rmtree(ruta, *resto)\n", [1]),
              ("un temporal con **kwargs", "tempfile.TemporaryDirectory(**opciones)\n", [1]),
              ("un temporal con *args", "tempfile.TemporaryDirectory(*argumentos)\n", [1])),
             (("**kwargs con ignore_errors en falso por nombre", "shutil.rmtree(ruta, ignore_errors=False, **opciones)\n"),
              ("**kwargs con ignore_errors en falso en su posición", "shutil.rmtree(ruta, False, **opciones)\n"),
              ("*args después de ignore_errors en falso", "shutil.rmtree(ruta, False, *resto)\n"),
              ("un temporal con **kwargs e ignore_cleanup_errors en falso",
               'tempfile.TemporaryDirectory(prefix="x-", ignore_cleanup_errors=False, **opciones)\n')))


def test_ve_un_rmtree_o_un_temporal_importados_con_otro_nombre():
    _revisar((("rmtree importado con otro nombre", "from shutil import rmtree as borrar_arbol\nborrar_arbol(ruta, True)\n", [2]),
              ("partido en varias líneas", "from shutil import rmtree as borrar_arbol\nborrar_arbol(\n    ruta,\n    ignore_errors=True,\n)\n", [2]),
              ("importado dentro de una función",
               "def limpiar(ruta):\n    from shutil import rmtree as borrar_arbol\n    borrar_arbol(ruta, True)\n", [3]),
              ("un temporal importado con otro nombre",
               "from tempfile import TemporaryDirectory as Temporal\nwith Temporal(ignore_cleanup_errors=True) as t:\n    pass\n", [2])),
             (("importado con otro nombre y onexc", "from shutil import rmtree as borrar_arbol\nborrar_arbol(ruta, onexc=_quitar)\n"),
              ("importado con otro nombre en falso", "from shutil import rmtree as borrar_arbol\nborrar_arbol(ruta, False)\n")))
    assert borra_con_onexc("from shutil import rmtree as borrar_arbol\nborrar_arbol(ruta, onexc=_quitar)\n"), \
        "el control positivo ve el onexc de un rmtree importado con otro nombre"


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
