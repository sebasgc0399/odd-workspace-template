import sys

sys.dont_write_bytecode = True

import contextlib
import importlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []

from odd_ws import capas as convencion  # noqa: E402


def m():
    return importlib.import_module("odd_ws.bloqueos")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="bloqueos-test-"))
    try:
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def escribir(raiz, relativa, *lineas):
    ruta = Path(raiz, *relativa.split("/"))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"".join((linea if isinstance(linea, bytes) else json.dumps(linea).encode("ascii")) + b"\n" for linea in lineas))
    return ruta


def linea(momento, clave, host, accion=None, sesion="s1"):
    datos = {"momento": momento, "clave": clave, "host": host, "sesion": sesion}
    if accion is not None:
        datos["accion"] = accion
    return datos


def test_el_resumen_cuenta_bloqueos_y_preguntas_aparte_por_clave_y_host_desde_el_primer_momento_de_los_dos_archivos():
    with temporal() as raiz:
        escribir(raiz, convencion.BLOQUEOS_ANTERIORES,
                 linea("2026-12-01T09:00:00", "reset-hard", "claude-code"),
                 linea("2026-12-02T10:00:00", "repo-de-solo-lectura", "codex", "bloqueo"))
        escribir(raiz, convencion.BLOQUEOS,
                 linea("2026-12-03T11:00:00", "reset-hard", "claude-code", "bloqueo", sesion="s2"),
                 linea("2026-12-03T11:05:00", "repo-de-solo-lectura", "claude-code", "pregunta"),
                 linea("2026-12-03T11:06:00", "guard-DOC-01", "pi", "pregunta"),
                 linea("2026-12-03T11:07:00", "guard-DOC-01", "pi", "bloqueo"))
        assert m().resumen(str(raiz)) == [
            "bloqueos y preguntas de guard_comandos desde 2026-12-01T09:00:00 (.claude/medicion/bloqueos.jsonl):",
            "guard-DOC-01 pi bloqueos=1 preguntas=1",
            "repo-de-solo-lectura claude-code bloqueos=0 preguntas=1",
            "repo-de-solo-lectura codex bloqueos=1 preguntas=0",
            "reset-hard claude-code bloqueos=2 preguntas=0",
        ], m().resumen(str(raiz))


def test_una_linea_sin_accion_cuenta_como_bloqueo_y_una_rota_o_con_otra_accion_no_cuenta():
    with temporal() as raiz:
        escribir(raiz, convencion.BLOQUEOS,
                 b"no es json", b"[]", b"",
                 linea("2026-11-01T00:00:00", "otra-accion", "claude-code", "permitir"),
                 {"momento": "2026-11-02T00:00:00", "clave": "", "host": "claude-code"},
                 {"momento": "2026-11-03T00:00:00", "clave": "sin-host"},
                 {"clave": "sin-momento", "host": "codex"},
                 linea("2026-12-05T08:00:00", "push-forzado", "codex"))
        assert m().resumen(str(raiz)) == [
            "bloqueos y preguntas de guard_comandos desde 2026-12-05T08:00:00 (.claude/medicion/bloqueos.jsonl):",
            "push-forzado codex bloqueos=1 preguntas=0",
        ], m().resumen(str(raiz))
        assert [m().es_bloqueo(x) for x in ({}, {"accion": "bloqueo"}, {"accion": "pregunta"}, {"accion": None})] == [
            True, True, False, False]


def test_sin_registro_el_resumen_lo_dice_en_una_linea():
    with temporal() as raiz:
        assert m().resumen(str(raiz)) == ["sin bloqueos ni preguntas anotados en .claude/medicion/bloqueos.jsonl"]
        escribir(raiz, convencion.BLOQUEOS, b"no es json")
        assert m().resumen(str(raiz)) == ["sin bloqueos ni preguntas anotados en .claude/medicion/bloqueos.jsonl"]


def test_el_turno_lee_solo_el_archivo_vigente_desde_su_inicio_y_entero_si_roto():
    with temporal() as raiz:
        ruta = escribir(raiz, convencion.BLOQUEOS, linea("2026-12-01T09:00:00", "reset-hard", "claude-code"))
        inicio = os.path.getsize(ruta)
        escribir(raiz, convencion.BLOQUEOS_ANTERIORES, linea("2026-11-01T09:00:00", "clean-f", "claude-code"))
        with open(ruta, "ab") as archivo:
            archivo.write(json.dumps(linea("2026-12-01T09:01:00", "clean-f", "codex", "pregunta")).encode("ascii") + b"\n")
        assert [x["clave"] for x in m().del_turno(str(raiz), inicio)] == ["clean-f"]
        for sin_inicio in (None, 0, -5, True, "12"):
            assert [x["clave"] for x in m().del_turno(str(raiz), sin_inicio)] == ["reset-hard", "clean-f"], sin_inicio
        assert [x["clave"] for x in m().del_turno(str(raiz), inicio * 10)] == ["reset-hard", "clean-f"], "tras rotar, lee todo"
        os.remove(ruta)
        assert m().del_turno(str(raiz), inicio) == []
        assert [x["clave"] for x in m().leer(str(raiz))] == ["clean-f"]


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
    if SOBRANTES:
        fallas += 1
        print("TEMPORALES SIN BORRAR: %s" % ", ".join(SOBRANTES))
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
