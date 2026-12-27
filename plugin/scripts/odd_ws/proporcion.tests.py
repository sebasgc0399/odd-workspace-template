import sys

sys.dont_write_bytecode = True

import contextlib
import importlib
import os
import shutil
import stat
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []

MATRIZ = ".claude/reglas/matriz.csv"
EVIDENCIA = ".claude/reglas/evidencia.md"
ENCABEZADO = "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n"
CAPAS = {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}}
SIN_FILAS_VIVAS = (["sin filas vivas en %s" % MATRIZ], [])


def m():
    return importlib.import_module("odd_ws.proporcion")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="proporcion-test-"))
    try:
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def escribir(raiz, archivos):
    for relativa, texto in archivos.items():
        ruta = Path(raiz) / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="")


def matriz(*filas):
    return ENCABEZADO + "".join("%s,a.md@abc1234:1-2,CE,%s,,,regla %s,porque\n" % (id_, destino, id_) for id_, destino in filas)


def test_el_porcentaje_de_chequeo_es_el_round_de_python_sobre_las_filas_vivas():
    casos = ((1, 7, "chequeo: 1 de 8 filas vivas (12 %), 0 pueden bloquear y 1 solo avisan"),
             (3, 5, "chequeo: 3 de 8 filas vivas (38 %), 0 pueden bloquear y 3 solo avisan"),
             (2, 1, "chequeo: 2 de 3 filas vivas (67 %), 0 pueden bloquear y 2 solo avisan"),
             (0, 2, "chequeo: 0 de 2 filas vivas (0 %), 0 pueden bloquear y 0 solo avisan"))
    for chequeo, pasiva, linea in casos:
        filas = [("SQL-%02d" % n, "chequeo") for n in range(1, chequeo + 1)]
        filas += [("SQL-%02d" % n, "pasiva") for n in range(50, 50 + pasiva)]
        with temporal() as raiz:
            escribir(raiz, {MATRIZ: matriz(*filas)})
            lineas, _ = m().resumen(raiz, CAPAS, {})
            assert lineas[1] == linea, (chequeo, pasiva, lineas)


def test_en_corto_nombra_hasta_cinco_reglas_y_dice_cuantas_mas_solo_si_las_hay():
    for n, dice in ((0, "Reglas guardadas: ninguna todavía."), (1, "Reglas guardadas: 1 (SQL-01, «regla SQL-01»)."), (5, "Reglas guardadas: 5 ("),
                    (6, "Reglas guardadas: 6 (")):
        with temporal() as raiz:
            escribir(raiz, {MATRIZ: matriz(*[("SQL-%02d" % i, "pasiva") for i in range(1, n + 1)])})
            corto = m().en_corto(raiz, CAPAS)
            assert corto.startswith(dice) and corto.count("«") == min(n, 5) and corto.endswith("; y 1 más).") == (n == 6) and " 0 más" not in corto, corto


def test_una_fila_viva_es_sembrada_solo_si_evidencia_tiene_su_linea_sembrada_de():
    filas = [("SQL-%02d" % n, "pasiva") for n in range(1, 7)] + [("SQL-08", "descarte")]
    evidencia = ("# Evidencia\n\n"
                 "SQL-01: sembrada de `db:src/a.sql@abc1234:1-2`\r\n"
                 "  - SQL-02: sembrada de `db:src/a.sql@abc1234:3-3`\n"
                 "* SQL-03: sembrada de `db:src/b.sql@abc1234:1-1`\n"
                 "SQL-04 sembrada de `db:src/b.sql@abc1234:2-2`\n"
                 "Ver SQL-05: sembrada de `db:src/b.sql@abc1234:3-3`\n"
                 "SQL-06: Sembrada de `db:src/b.sql@abc1234:4-4`\n"
                 "SQL-08: sembrada de `db:src/c.sql@abc1234:1-1`\n"
                 "SQL-99: sembrada de `db:src/c.sql@abc1234:2-2`\n")
    with temporal() as raiz:
        escribir(raiz, {MATRIZ: matriz(*filas)})
        assert m().resumen(raiz, CAPAS, {})[0][2] == "sembradas=0 y sin la marca de sembrada=6", "sin evidencia.md, ninguna es sembrada"
        escribir(raiz, {EVIDENCIA: evidencia})
        assert m().resumen(raiz, CAPAS, {}) == (["filas vivas=6: pasiva=6", "chequeo: 0 de 6 filas vivas (0 %), 0 pueden bloquear y 0 solo avisan",
                                                 "sembradas=3 y sin la marca de sembrada=3"], []), m().resumen(raiz, CAPAS, {})


def test_sin_matriz_o_sin_filas_vivas_da_una_sola_linea_y_no_lee_la_evidencia():
    with temporal() as raiz:
        (raiz / EVIDENCIA).mkdir(parents=True)
        assert m().resumen(raiz, CAPAS, {}) == SIN_FILAS_VIVAS
        for texto in (ENCABEZADO, matriz(("SQL-01", "descarte"), ("SQL-02", "descarte"))):
            escribir(raiz, {MATRIZ: texto})
            assert m().resumen(raiz, CAPAS, {}) == SIN_FILAS_VIVAS, texto
        escribir(raiz, {MATRIZ: matriz(("SQL-01", "pasiva"))})
        try:
            m().resumen(raiz, CAPAS, {})
        except m().ErrorDeEntorno as exc:
            assert str(exc).startswith("no se puede leer %s (" % EVIDENCIA), exc
        else:
            raise AssertionError("con una fila viva, una evidencia.md que no se puede leer es un error de entorno")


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
