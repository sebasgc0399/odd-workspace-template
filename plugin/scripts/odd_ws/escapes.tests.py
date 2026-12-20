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


def test_con_la_vuelta_suma_los_escapes_al_final_sin_tocar_lo_anterior():
    assert m().RUTA == importlib.import_module("odd_ws.capas").REGISTRO + "/escapes.jsonl" == RUTA
    una, otra = {"a": 1}, {"b": 2}
    assert m().con_la_vuelta(b"", "sql", [una], []) == b'{"a": 1}\n'
    assert m().con_la_vuelta(b'{"a": 1}\n', "sql", [otra, {"c": 3}], []) == b'{"a": 1}\n{"b": 2}\n{"c": 3}\n'
    assert m().con_la_vuelta(b'{"a": 1}\r\n{"c": 3}', "sql", [{"d": 4}], []) == b'{"a": 1}\r\n{"c": 3}\n{"d": 4}\n', \
        "una última línea sin fin se cierra y lo de antes queda igual"
    assert m().con_la_vuelta(b'{"a": 1}', "sql", [], []) is None, "sin nada que sumar no hay qué escribir, ni el fin de la última línea"
    assert m().con_la_vuelta(b"", "sql", [], []) is None


def grupo(fragmento):
    return importlib.import_module("odd_ws.linea_base").grupo(fragmento)


def vuelta(anterior, *aciertos, capa="sql", id_="SQL-01", ignora=False):
    return {"capa": capa, "id": id_, "calibracion": calibracion().huella_de_la_regla(anterior), "ignora_mayusculas": ignora,
            "aciertos": [{"ruta": ruta, "grupo": grupo(fragmento), "conteo": n} for ruta, fragmento, n in aciertos]}


def test_la_vuelta_guarda_los_aciertos_en_bloqueo_de_la_regla_por_ruta_y_grupo_atados_a_su_calibracion():
    conteo = Counter({("src/sp/b.sql", "SELECT MAL"): 1, ("src/sp/a.sql", "x ojo"): 1, ("src/sp/a.sql", "SELECT MAL"): 2})
    una = m().vuelta("sql", "SQL-01", "sha256:" + "d" * 64, True, conteo)
    assert list(una) == ["capa", "id", "calibracion", "ignora_mayusculas", "aciertos"], list(una)
    esperados = sorted([("src/sp/a.sql", grupo("SELECT MAL"), 2), ("src/sp/a.sql", grupo("x ojo"), 1), ("src/sp/b.sql", grupo("SELECT MAL"), 1)])
    assert una["aciertos"] == [{"ruta": r, "grupo": g, "conteo": n} for r, g, n in esperados], una
    assert [list(a) for a in una["aciertos"]] == [["ruta", "grupo", "conteo"]] * 3
    assert (una["capa"], una["id"], una["calibracion"], una["ignora_mayusculas"]) == ("sql", "SQL-01", "sha256:" + "d" * 64, True)
    assert b"SELECT MAL" not in m().serializar([una]), "guarda el grupo, no el fragmento"
    assert m().vueltas(b"\xef\xbb\xbf" + m().serializar([una])) == {("sql", "SQL-01"): [una]}


def test_vueltas_lee_una_ruta_con_un_separador_de_linea_de_unicode():
    conteo = Counter({("src/sp/a\u2028b.sql", "SELECT MAL"): 1, ("src/sp/c\u2029d.sql", "SELECT MAL"): 2})
    una = m().vuelta("sql", "SQL-01", "sha256:" + "d" * 64, False, conteo)
    assert m().vueltas(m().serializar([una])) == {("sql", "SQL-01"): [una]}, m().vueltas(m().serializar([una]))


def test_vueltas_lee_solo_las_que_valen_en_el_orden_del_archivo_y_salta_los_escapes():
    anterior = calibrada(2)
    buena = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 2))
    otra = vuelta(calibrada(2, fecha="2026-11-30"), ("src/sp/a.sql", "SELECT MAL", 1))
    sin_aciertos = vuelta(anterior)
    rotas = [dict(buena, calibracion="sha256:corta"), dict(buena, ignora_mayusculas=1), dict(buena, aciertos={}), dict(buena, capa=""),
             dict(buena, id=7), {k: v for k, v in buena.items() if k != "calibracion"}, dict(buena, escapes=1)]
    for acierto in ({"ruta": "a.sql", "grupo": "x" * 12, "conteo": 1}, {"ruta": "a.sql", "grupo": grupo("y"), "conteo": 0},
                    {"ruta": "a.sql", "grupo": grupo("y"), "conteo": True}, {"ruta": "", "grupo": grupo("y"), "conteo": 1}, ["a.sql", "g", 1]):
        rotas.append(dict(buena, aciertos=[acierto]))
    rotas.append(dict(buena, aciertos=buena["aciertos"] * 2))
    crudo = m().serializar([buena, escapes("2026-12-05", "sql", "SQL-01", 2)] + rotas + [otra, sin_aciertos]) + b"no es json\n[1]\n"
    assert m().vueltas(crudo) == {("sql", "SQL-01"): [buena, otra, sin_aciertos]}, m().vueltas(crudo)
    assert m().vueltas(b"") == {}


def test_con_la_vuelta_reemplaza_en_su_lugar_las_de_la_capa_quita_las_que_sobran_y_suma_las_nuevas_al_final():
    anterior, nueva_cal = calibrada(2), calibrada(3, fecha="2026-12-14")
    vieja_01, vieja_02 = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 2)), vuelta(anterior, ("src/sp/a.sql", "x ojo", 1), id_="SQL-02")
    de_otra_capa = vuelta(anterior, ("doc/a.md", "MAL", 1), capa="docs", id_="DOC-01")
    escape_viejo = escapes("2026-12-05", "sql", "SQL-01", 2)
    nueva_01, nueva_03 = vuelta(nueva_cal, ("src/sp/a.sql", "SELECT MAL", 3)), vuelta(nueva_cal, ("src/sp/b.sql", "x", 1), id_="SQL-03")
    s = m().serializar
    previo = (s([escape_viejo]) + s([vieja_01]).replace(b"\n", b"\r\n") + b"no es json\r\n" + s([de_otra_capa, vieja_02, vieja_01]))
    escape_nuevo = escapes("2026-12-14", "sql", "SQL-01", 1)
    nuevo = m().con_la_vuelta(previo, "sql", [escape_nuevo], [nueva_01, nueva_03])
    assert nuevo == (s([escape_viejo]) + s([nueva_01]).replace(b"\n", b"\r\n") + b"no es json\r\n" + s([de_otra_capa])
                     + s([escape_nuevo, nueva_03])), nuevo
    assert m().con_la_vuelta(nuevo, "sql", [], [nueva_01, nueva_03]) is None, "con las mismas vueltas y sin escapes, nada que escribir"
    assert m().con_la_vuelta(nuevo, "docs", [], [de_otra_capa]) is None
    sin_las_de_la_capa = m().con_la_vuelta(nuevo, "sql", [], [])
    assert sin_las_de_la_capa == s([escape_viejo]) + b"no es json\r\n" + s([de_otra_capa, escape_nuevo]), sin_las_de_la_capa
    assert m().con_la_vuelta(s([escape_viejo]) + json_sin_fin(vieja_01), "sql", [escape_nuevo], [nueva_01]) == \
        s([escape_viejo, nueva_01, escape_nuevo]), "la que se reemplaza al final, sin fin de línea, lo gana"


def json_sin_fin(una):
    return m().serializar([una])[:-1]


def test_un_escape_se_cuenta_por_acierto_contra_los_de_la_vuelta_anterior():
    anterior = calibrada(2)
    antes = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 1), ("src/sp/a.sql", "SELECT PEOR MAL", 1))
    corregido_y_nuevo = contado({("src/sp/a.sql", "SELECT MAL"): 1, ("src/sp/a.sql", "SELECT OTRO MAL"): 1})
    assert m().contar(anterior, None, HOY, corregido_y_nuevo) == 0, "sin la vuelta anterior, la cuenta neta: el corregido tapa al nuevo"
    assert m().contar(anterior, None, HOY, corregido_y_nuevo, [antes]) == 1, "uno corregido y uno nuevo: un escape"
    igual = contado({("src/sp/a.sql", "SELECT MAL"): 1, ("src/sp/a.sql", "SELECT PEOR MAL"): 1})
    assert m().contar(anterior, None, HOY, igual, [antes]) == 0
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "SELECT MAL"): 3}), [antes]) == 2
    assert m().contar(anterior, None, HOY, contado({("src/sp/b.sql", "SELECT PEOR MAL"): 1}), [antes]) == 1, \
        "el mismo fragmento en otro archivo es otro acierto"
    assert m().contar(anterior, None, HOY, contado({}), [antes]) == 0


def test_por_acierto_lo_confirmado_en_la_linea_base_tampoco_escapa():
    anterior = calibrada(3)
    linea = atada(anterior, ("src/sp/a.sql", "SELECT MAL", 2))
    antes = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/a.sql", "SELECT PEOR MAL", 1))
    hoy = contado({("src/sp/a.sql", "SELECT MAL"): 2, ("src/sp/a.sql", "SELECT OTRO MAL"): 1})
    assert m().contar(anterior, linea, HOY, hoy) == 0, "la cuenta neta: el corregido tapa al nuevo"
    assert m().contar(anterior, linea, HOY, hoy, [antes]) == 1
    sin_lo_confirmado = vuelta(anterior, ("src/sp/a.sql", "SELECT PEOR MAL", 1))
    assert m().contar(anterior, linea, HOY, hoy, [sin_lo_confirmado]) == 1, "la línea base cubre lo confirmado aunque la vuelta no lo traiga"
    assert m().contar(anterior, None, HOY, hoy, [antes]) == 1, "sin la línea base, la vuelta ya traía lo confirmado"


def test_una_vuelta_de_otra_calibracion_o_con_otra_normalizacion_no_vale_y_queda_la_cuenta_neta():
    anterior = calibrada(2)
    aciertos = (("src/sp/a.sql", "SELECT MAL", 1), ("src/sp/a.sql", "SELECT PEOR MAL", 1))
    hoy = contado({("src/sp/a.sql", "SELECT MAL"): 1, ("src/sp/a.sql", "SELECT OTRO MAL"): 1})
    buena, de_otra = vuelta(anterior, *aciertos), vuelta(calibrada(2, fecha="2026-11-30"), *aciertos)
    assert m().contar(anterior, None, HOY, hoy, [de_otra]) == 0
    assert m().contar(anterior, None, HOY, hoy, [vuelta(anterior, *aciertos, ignora=True)]) == 0
    assert m().contar(anterior, None, HOY, hoy, [buena, de_otra]) == m().contar(anterior, None, HOY, hoy, [de_otra, buena]) == 1
    nueva = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 1), ("src/sp/a.sql", "SELECT OTRO MAL", 1))
    assert m().contar(anterior, None, HOY, hoy, [buena, nueva]) == 0, "de dos atadas a la misma calibración, vale la última"
    de_mas = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/a.sql", "SELECT PEOR MAL", 1))
    assert m().contar(anterior, None, HOY, hoy, [de_mas]) == 0, "una vuelta con más aciertos que su calibración no vale"
    for cambio in ({"repo": "web"}, {"ruta": "src"}):
        assert m().contar(anterior, None, dict(HOY, **cambio), hoy, [buena]) == 0, cambio
    con_otra = contado({("src/sp/a.sql", "select mal"): 1, ("src/sp/a.sql", "select otro mal"): 1}, ignora=True)
    assert m().contar(anterior, atada(anterior, ("src/sp/a.sql", "SELECT MAL", 1)), HOY, con_otra, [buena]) == 0


def test_por_acierto_los_que_no_tienen_clave_se_cuentan_por_numero_contra_los_que_la_vuelta_no_guardo():
    anterior = calibrada(3)
    antes = vuelta(anterior, ("src/sp/a.sql", "SELECT MAL", 2))
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "SELECT MAL"): 2}, sin_fragmento=1), [antes]) == 0
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "SELECT MAL"): 2}, sin_fragmento=1, sin_guardar=1), [antes]) == 1
    assert m().contar(anterior, None, HOY, contado({("src/sp/a.sql", "SELECT MAL"): 1, ("src/sp/a.sql", "SELECT OTRO"): 1}), [antes]) == 1, \
        "uno sin clave corregido no tapa uno nuevo con clave"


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


def test_resumen_lee_las_lineas_que_anota_la_recalibracion_y_no_cuenta_las_vueltas():
    corpus = {"repo": "db", "commit": "b" * 40, "ruta": "src/sp"}
    una_vuelta = m().vuelta("sql", "SQL-01", "sha256:" + "d" * 64, False, Counter({("src/sp/a.sql", "SELECT MAL"): 3}))
    with temporal() as raiz:
        (raiz / ".claude" / "registro").mkdir(parents=True)
        crudo = m().con_la_vuelta(b"", "sql", [m().linea("2026-12-14", "sql", "SQL-01", 2, "2026-12-01", corpus)], [una_vuelta])
        (raiz / RUTA).write_bytes(crudo)
        assert m().resumen(raiz) == ["escapes de cada regla desde 2026-12-14 (%s):" % RUTA, "sql SQL-01 escapes=2"], m().resumen(raiz)
        crudo = m().con_la_vuelta(crudo, "sql", [m().linea("2026-12-15", "sql", "SQL-01", 1, "2026-12-14", corpus),
                                                 m().linea("2026-12-15", "sql", "SQL-02", 1, "2026-12-14", corpus)], [una_vuelta])
        (raiz / RUTA).write_bytes(crudo)
        assert m().resumen(raiz) == ["escapes de cada regla desde 2026-12-14 (%s):" % RUTA, "sql SQL-01 escapes=3",
                                     "sql SQL-02 escapes=1"], m().resumen(raiz)
        (raiz / RUTA).write_bytes(m().serializar([una_vuelta]))
        assert m().resumen(raiz) == ["sin escapes anotados en %s" % RUTA], "una vuelta no es un escape, tampoco para un plugin anterior"


def test_leer_da_lo_que_hay_y_nada_sin_el_archivo():
    with temporal() as raiz:
        assert m().leer(raiz) == b"" and m().ruta(raiz) == os.path.join(str(raiz), ".claude", "registro", "escapes.jsonl")
        (raiz / ".claude" / "registro").mkdir(parents=True)
        (raiz / RUTA).write_bytes(b'{"a": 1}\r\n')
        assert m().leer(raiz) == b'{"a": 1}\r\n'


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
