import sys

sys.dont_write_bytecode = True

import contextlib
import importlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []


def m():
    return importlib.import_module("odd_ws.porque")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def carpeta():
    ruta = Path(os.path.realpath(tempfile.mkdtemp(prefix="porque-test-")))
    try:
        yield ruta
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(ruta, onexc=_quitar)
        else:
            shutil.rmtree(ruta, onerror=_quitar)
        if ruta.exists():
            SOBRANTES.append(str(ruta))


@contextlib.contextmanager
def sin_subprocess():
    llamadas = []
    original = subprocess.run

    def prohibido(*args, **kwargs):
        llamadas.append(args)
        raise AssertionError("se lanzó un subprocess")

    subprocess.run = prohibido
    try:
        yield llamadas
    finally:
        subprocess.run = original


def test_el_fragmento_se_ubica_por_contenido_en_todas_sus_apariciones():
    texto = "uno\ndos\ntres\ndos\ncuatro\n"
    assert m().rangos_del_texto(texto, "dos") == [(2, 2), (4, 4)]
    assert m().rangos_del_texto(texto, "dos\ntres\n") == [(2, 3)], "el salto final no suma la línea siguiente"
    assert m().rangos_del_texto(texto.replace("\n", "\r\n"), "uno\r\ndos") == [(1, 2)], "CRLF en los dos lados"
    assert m().rangos_del_texto(texto.replace("\n", "\r\n"), "tres\ndos") == [(3, 4)], "CRLF en el archivo y LF en el fragmento"
    assert m().rangos_del_texto(texto, None) == [(1, 5)], "None es el archivo entero"
    assert m().rangos_del_texto("", None) == [] and m().rangos_del_texto(texto, " \n ") == [] and m().rangos_del_texto(texto, "cinco") == []


def test_las_lineas_de_una_desviacion_se_ubican_sin_mirar_la_sangria_ni_los_bordes_en_blanco():
    texto = "a\n    IF @x = 1\n        RETURN\nb\nIF @x = 1\nRETURN\n"
    assert m().rangos_de_las_lineas(texto, ["", "IF @x = 1", "  RETURN", ""]) == [(2, 3), (5, 6)]
    assert m().rangos_de_las_lineas(texto, ["IF @x = 2"]) == [] and m().rangos_de_las_lineas(texto, ["", " "]) == []


def test_las_lineas_de_una_desviacion_dan_none_si_git_no_termina_a_tiempo_y_no_lo_reintentan():
    fila = {"hash": "abc1234", "ruta": "src/a.sql", "ini": 1, "fin": 2}
    with carpeta() as base, sin_subprocess() as llamadas:
        vistas = {}
        assert m().lineas_de_la_desviacion(base, fila, m().hasta(-1), vistas) is None
        assert m().lineas_de_la_desviacion(base, fila, m().hasta(5), vistas) is None, "reglas pasa un plazo nuevo en cada llamada"
    assert llamadas == [], llamadas


def test_dos_rangos_se_tocan_si_comparten_una_linea():
    assert m().se_tocan((5, 6), (6, 9)) and m().se_tocan((5, 6), (1, 5)) and not m().se_tocan((5, 6), (7, 8))


def test_la_ruta_relativa_al_arbol_y_afuera_none():
    with carpeta() as base:
        (base / "repo" / "src").mkdir(parents=True)
        assert m().relativa(base / "repo" / "src" / "a.sql", base / "repo") == "src/a.sql"
        assert m().relativa(base / "otro" / "a.sql", base / "repo") is None
        assert m().relativa(base / "repo", base / "repo") is None
        if sys.platform != "darwin":
            print("      (sin otras mayúsculas fuera de macOS: esa parte se omite)")
            return
        (base / "repo" / "src" / "a.sql").write_bytes(b"")
        assert m().relativa(base / "REPO" / "SRC" / "A.sql", base / "repo") == "src/a.sql", "si no, no encuentra la desviación anotada"


def instancia_con_un_archivo(base):
    (base / "workspace.config.json").write_text('{"schema_version": 1, "repos": {"db": {}}, "layers": {}}', encoding="utf-8")
    archivo = base / "db" / "a.sql"
    archivo.parent.mkdir()
    archivo.write_text("uno\n", encoding="utf-8")
    return archivo


def test_la_pausa_sin_desviaciones_no_corre_git():
    with carpeta() as base:
        archivo = instancia_con_un_archivo(base)
        with sin_subprocess() as llamadas:
            assert m().pausa(base, "db", base / "db", archivo, ["uno"], m().hasta(5)) is None
        assert llamadas == []


SIESTA = 8
LANZADOR = """import subprocess
import sys
import time
subprocess.Popen([sys.executable, "-c", "import time; time.sleep(%d)"], cwd=%r)
time.sleep(%d)
"""


@contextlib.contextmanager
def git_con_un_hijo_que_retiene_la_salida(base):
    lanzador = base / "lanzador.py"
    lanzador.write_text(LANZADOR % (SIESTA, tempfile.gettempdir(), SIESTA), encoding="utf-8")
    real = subprocess.run

    def como_el_git_de_cmd(_args, *a, **k):
        return real([sys.executable, str(lanzador)], *a, **k)

    subprocess.run = como_el_git_de_cmd
    try:
        yield
    finally:
        subprocess.run = real


def test_un_git_que_deja_un_hijo_con_la_salida_abierta_no_estira_el_plazo_de_la_pausa():
    with carpeta() as base:
        archivo = instancia_con_un_archivo(base)
        desviaciones = base / ".claude" / "reglas" / "desviaciones.csv"
        desviaciones.parent.mkdir(parents=True)
        desviaciones.write_text("id,ubicacion,resumen,porque,fecha\nD-01,db:a.sql@abc1234:1-1,Uno,Va así,2026-02-15\n", encoding="utf-8")
        with git_con_un_hijo_que_retiene_la_salida(base):
            inicio = time.monotonic()
            texto = m().pausa(base, "db", base / "db", archivo, ["uno"], m().hasta(0.5))
            duracion = time.monotonic() - inicio
        assert texto is not None and texto.startswith(m().SIN_COMPROBAR % ("a.sql", ".claude/reglas/desviaciones.csv")), texto
        assert duracion < SIESTA / 2, "la pausa tenía 0,5 s y tardó %.1f s, lo que tarda el proceso que heredó la salida" % duracion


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
    if SOBRANTES:
        print("quedaron carpetas temporales: %s" % ", ".join(SOBRANTES))
        fallas += 1
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
