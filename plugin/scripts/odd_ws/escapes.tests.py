import contextlib
import importlib
import os
import shutil
import stat
import sys
import tempfile
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []

CORPUS = {"repo": "db", "commit": "a" * 40, "ruta": "src/sp"}
HOY = {"repo": "db", "commit": "b" * 40, "ruta": "src/sp"}
RUTA = ".claude/registro/escapes.jsonl"


def m():
    return importlib.import_module("odd_ws.escapes")


def calibracion():
    return importlib.import_module("odd_ws.calibracion")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="escapes-test-"))
    try:
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def calibrada(aciertos_en_bloqueo, corpus=CORPUS, fecha="2026-12-01"):
    return {"huella": "sha256:" + "c" * 64, "atrapa_su_sembrado": True, "aciertos": aciertos_en_bloqueo,
            "aciertos_en_bloqueo": aciertos_en_bloqueo, "archivos_del_corpus": 2, "corpus": dict(corpus), "fecha": fecha}


def atada(anterior, *entradas, ignora=False):
    return {"calibracion": calibracion().huella_de_la_regla(anterior), "corpus": dict(anterior["corpus"]), "ignora_mayusculas": ignora,
            "entradas": [{"ruta": ruta, "fragmento": fragmento, "conteo": conteo} for ruta, fragmento, conteo in entradas]}


def contado(conteo, sin_fragmento=0, sin_guardar=0, ignora=False):
    return Counter(conteo), sin_fragmento, sin_guardar, ignora


def test_un_escape_es_un_acierto_en_bloqueo_de_hoy_que_no_estaba_en_la_linea_base_de_la_calibracion_anterior():
    anterior = calibrada(3)
    linea = atada(anterior, ("src/sp/a.sql", "X", 2), ("src/sp/b.sql", "X", 1))
    assert m().contar(anterior, linea, HOY, contado({("src/sp/a.sql", "X"): 2, ("src/sp/b.sql", "X"): 1})) == 0, "lo confirmado no escapa"
    hoy = {("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "X"): 1, ("src/sp/c.sql", "X"): 1}
    assert m().contar(anterior, linea, HOY, contado(hoy)) == 2, "uno más en a.sql y uno en c.sql"
    assert m().contar(anterior, linea, HOY, contado({("src/sp/a.sql", "X"): 1, ("src/sp/c.sql", "Y"): 1})) == 1, \
        "corregir legado no tapa lo nuevo"
    sin_clave = contado({("src/sp/a.sql", "X"): 2, ("src/sp/b.sql", "X"): 1}, sin_fragmento=1, sin_guardar=1)
    assert m().contar(anterior, linea, HOY, sin_clave) == 2, "un acierto sin fragmento o sin guardar nunca está en la línea base"


def test_lo_que_ya_estaba_sin_confirmar_en_la_calibracion_anterior_no_es_un_escape():
    anterior = calibrada(3)
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "X"): 3})) == 0, "los 3 ya estaban en el corpus"
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "X"): 4})) == 1
    con_parte = atada(anterior, ("src/sp/a.sql", "X", 1))
    assert m().contar(anterior, con_parte, HOY, contado({("src/sp/a.sql", "X"): 3})) == 0
    assert m().contar(anterior, con_parte, HOY, contado({("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "Y"): 1})) == 1


def test_solo_cubre_la_linea_base_atada_a_la_calibracion_anterior():
    anterior = calibrada(2)
    hoy = contado({("src/sp/c.sql", "X"): 2})
    assert m().contar(anterior, atada(anterior, ("src/sp/a.sql", "X", 2)), HOY, hoy) == 2, \
        "con su línea base, lo de c.sql es nuevo aunque a.sql se haya corregido"
    otra = atada(calibrada(2, fecha="2026-11-30"), ("src/sp/a.sql", "X", 2))
    assert m().contar(anterior, otra, HOY, hoy) == 0, "una línea base de otra calibración no valía: la regla tenía 2 sin confirmar"


def test_sin_la_misma_carpeta_del_mismo_repo_o_con_otra_normalizacion_no_hay_escapes():
    anterior = calibrada(1)
    linea = atada(anterior, ("src/sp/a.sql", "X", 1))
    nuevo = contado({("src/sp/a.sql", "X"): 1, ("src/sp/b.sql", "X"): 5})
    assert m().contar(anterior, linea, HOY, nuevo) == 5, "control: en el mismo corpus, son escapes"
    for cambio in ({"repo": "web"}, {"ruta": "src"}, {"ruta": "src/sp/sub"}, {"repo": None}):
        assert m().contar(anterior, linea, dict(HOY, **cambio), nuevo) == 0, cambio
    con_otra = contado({("src/sp/a.sql", "x"): 1, ("src/sp/b.sql", "x"): 5}, ignora=True)
    assert m().contar(anterior, linea, HOY, con_otra) == 0, "con otra normalización, las claves de la línea base no se comparan"
    assert m().contar(anterior, None, HOY, con_otra) == 5, "sin línea base no hay claves que comparar"


def test_cada_linea_lleva_la_fecha_la_capa_la_regla_los_escapes_la_calibracion_anterior_y_el_corpus_en_ese_orden():
    una = m().linea("2026-12-14", "sql", "SQL-01", 2, "2026-12-01", {"repo": "db", "commit": "b" * 40, "ruta": "src/sp"})
    assert list(una) == ["fecha", "capa", "id", "escapes", "desde", "repo", "commit"], list(una)
    otra = m().linea("2026-12-14", "sql", "SQL-02", 1, "2026-11-30", {"repo": "año", "commit": None, "ruta": "db"})
    crudo = m().serializar([una, otra])
    assert crudo == ('{"fecha": "2026-12-14", "capa": "sql", "id": "SQL-01", "escapes": 2, "desde": "2026-12-01", "repo": "db", '
                     '"commit": "%s"}\n'
                     '{"fecha": "2026-12-14", "capa": "sql", "id": "SQL-02", "escapes": 1, "desde": "2026-11-30", "repo": "año", '
                     '"commit": null}\n' % ("b" * 40)).encode("utf-8"), crudo
    assert m().serializar([]) == b""


def test_anotar_suma_al_final_sin_tocar_lo_anterior_y_crea_la_carpeta():
    assert m().RUTA == importlib.import_module("odd_ws.capas").REGISTRO + "/escapes.jsonl" == RUTA
    with temporal() as raiz:
        ruta = raiz / RUTA
        m().anotar(raiz, b'{"a": 1}\n')
        assert ruta.read_bytes() == b'{"a": 1}\n'
        m().anotar(raiz, b'{"b": 2}\n{"c": 3}\n')
        assert ruta.read_bytes() == b'{"a": 1}\n{"b": 2}\n{"c": 3}\n'
        ruta.write_bytes(b'{"a": 1}\r\n{"c": 3}')
        m().anotar(raiz, b'{"d": 4}\n')
        assert ruta.read_bytes() == b'{"a": 1}\r\n{"c": 3}\n{"d": 4}\n', "una última línea sin fin se cierra y lo de antes queda igual"
        assert sorted(p.name for p in ruta.parent.iterdir()) == ["escapes.jsonl"], "no deja temporales"


def escapes(fecha, capa, id_, n):
    return {"fecha": fecha, "capa": capa, "id": id_, "escapes": n, "desde": "2026-11-20", "repo": "db", "commit": "a" * 40}


def test_resumen_suma_los_escapes_de_cada_regla_desde_la_primera_fecha_y_salta_las_lineas_que_no_valen():
    validas = [escapes("2026-12-05", "sql", "SQL-01", 2), escapes("2026-12-03", "sql", "SQL-01", 1),
               escapes("2026-12-04", "docs", "DOC-01", 0), escapes("2026-12-06", "sql", "SQL-02", 4)]
    rotas = [escapes("2026-11-01", "sql", "SQL-09", n) for n in (True, False, -1, "3", 1.5, None)]
    rotas += [escapes("2026-11-01", "", "SQL-09", 1), escapes("2026-11-01", "sql", "", 1), escapes("", "sql", "SQL-09", 1),
              escapes(None, "sql", "SQL-09", 1), escapes("2026-11-01", 7, "SQL-09", 1)]
    rotas += [{clave: valor for clave, valor in escapes("2026-11-01", "sql", "SQL-09", 1).items() if clave != falta}
              for falta in ("fecha", "capa", "id", "escapes")]
    crudo = b"\xef\xbb\xbf" + m().serializar(validas[:1]) + b"no es json\r\n[1]\n\n" + m().serializar(validas[1:] + rotas)
    with temporal() as raiz:
        (raiz / ".claude" / "registro").mkdir(parents=True)
        (raiz / RUTA).write_bytes(crudo)
        assert m().resumen(raiz) == ["escapes de cada regla desde 2026-12-03 (%s):" % RUTA, "docs DOC-01 escapes=0",
                                     "sql SQL-01 escapes=3", "sql SQL-02 escapes=4"], m().resumen(raiz)
        assert (raiz / RUTA).read_bytes() == crudo, "resumen no escribe nada"


def test_resumen_sin_archivo_o_sin_lineas_validas_lo_dice_en_una_linea():
    with temporal() as raiz:
        assert m().resumen(raiz) == ["sin escapes anotados en %s" % RUTA]
        (raiz / ".claude" / "registro").mkdir(parents=True)
        for crudo in (b"", b"no es json\n", m().serializar([escapes("2026-12-01", "sql", "SQL-01", True)])):
            (raiz / RUTA).write_bytes(crudo)
            assert m().resumen(raiz) == ["sin escapes anotados en %s" % RUTA], crudo


def test_resumen_lee_las_lineas_que_anota_la_recalibracion():
    corpus = {"repo": "db", "commit": "b" * 40, "ruta": "src/sp"}
    with temporal() as raiz:
        m().anotar(raiz, m().serializar([m().linea("2026-12-14", "sql", "SQL-01", 2, "2026-12-01", corpus)]))
        m().anotar(raiz, m().serializar([m().linea("2026-12-15", "sql", "SQL-01", 1, "2026-12-14", corpus),
                                         m().linea("2026-12-15", "sql", "SQL-02", 1, "2026-12-14", corpus)]))
        assert m().resumen(raiz) == ["escapes de cada regla desde 2026-12-14 (%s):" % RUTA, "sql SQL-01 escapes=3",
                                     "sql SQL-02 escapes=1"], m().resumen(raiz)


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
