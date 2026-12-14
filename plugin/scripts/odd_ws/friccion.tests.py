import sys

sys.dont_write_bytecode = True

import contextlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []
CONFIG = {"schema_version": 1, "repos": {}, "layers": {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}}}
MATRIZ = "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n" + "".join(
    "%s,a.md@abc1234:1-2,CE,criterios,,,regla %s,porque\n" % (id_, id_) for id_ in ("SQL-01", "SQL-02", "SQL-03"))
TICKET = "tickets/T1-a"
SIN_COSTO = "sin costo medido en sus rondas"


def m():
    return importlib.import_module("odd_ws.friccion")


def _cargar_reglas():
    spec = importlib.util.spec_from_file_location("reglas_de_la_friccion", AQUI.parent / "reglas.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


REGLAS = _cargar_reglas()


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="friccion-test-"))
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
    for ruta, texto in archivos.items():
        p = Path(raiz) / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(texto.encode("utf-8"))


def instancia(raiz):
    escribir(raiz, {"workspace.config.json": json.dumps(CONFIG), ".claude/reglas/matriz.csv": MATRIZ,
                    TICKET + "/CLAUDE.md": "# ticket\n"})


def ronda(raiz, carpeta, previo=None, reportes=None, recibo=None):
    datos = {"version": 1, "fecha": carpeta[:10], "ticket": "T1-a", "repos": []}
    if previo is not None:
        datos["previo"] = "revision/" + previo
    base = "%s/revision/%s/" % (TICKET, carpeta)
    archivos = {base + "recibo.json": recibo if recibo is not None else json.dumps(datos, indent=1) + "\n"}
    for nombre, renglones in (reportes or {}).items():
        archivos[base + "corridas/%s.md" % nombre] = "# Reporte\n\n%s\n\nVEREDICTO: 0 CRITICAL\n" % "\n".join(renglones)
    escribir(raiz, archivos)


def instantanea(carpeta):
    return sorted((str(p.relative_to(carpeta)), p.read_bytes()) for p in Path(carpeta).rglob("*") if p.is_file())


def friccion(raiz):
    antes = instantanea(raiz)
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = REGLAS.main(["--friccion", "--raiz", str(raiz)])
    assert instantanea(raiz) == antes, "--friccion no escribe nada"
    return codigo, salida.getvalue().splitlines(), error.getvalue().splitlines()


def comprobar(raiz, esperado):
    obtenido = friccion(raiz)
    assert obtenido == esperado, obtenido


def test_lee_el_id_de_cada_linea_de_hallazgo_del_contrato():
    texto = "\n".join([
        "# Reporte",
        "[WARNING] SQL-01 db/a.sql:3 — qué viola — cómo debe quedar",
        "[CRITICAL] SQL-02 db/a.sql:4 — x — y",
        "VEREDICTO: 1 CRITICAL, 1 WARNING, 0 SUGGESTION",
    ])
    assert m().hallazgos(texto) == [("SQL-01", "db/a.sql:3"), ("SQL-02", "db/a.sql:4")], m().hallazgos(texto)


def test_acepta_la_lista_el_negrita_y_las_comillas_de_markdown_en_la_linea():
    texto = "\r\n".join([
        "- [CRITICAL] `SQL-02` db/a.sql:4 — x — y",
        "**[SUGGESTION]** **SQL-03** db/a.sql:5 — x — y",
        "1. [warning] sql-04: db/a.sql:6 — x — y",
        "  * [WARNING] SQL-05 db/a.sql:7 — x — y",
    ])
    assert m().hallazgos(texto) == [("SQL-02", "db/a.sql:4"), ("SQL-03", "db/a.sql:5"), ("SQL-04", "db/a.sql:6"),
                                    ("SQL-05", "db/a.sql:7")], m().hallazgos(texto)


def test_sin_id_y_la_linea_que_no_cita_ningun_id_van_como_none():
    texto = "\n".join([
        "[WARNING] sin ID db/a.sql:7 — x — y",
        "[WARNING] `sin ID` db/a.sql:8 — x — y",
        "[SUGGESTION] Sin id db/a.sql:9 — x — y",
        "[SUGGESTION] d:\\x\\CLAUDE.md:9 — un reporte de antes del ID de la regla",
        "[WARNING] PKG-1 db/a.sql:10 — no tiene la forma de un ID",
    ])
    assert m().hallazgos(texto) == [(None, "db/a.sql:7"), (None, "db/a.sql:8"), (None, "db/a.sql:9"),
                                    (None, "d:\\x\\CLAUDE.md:9"), (None, "PKG-1 db/a.sql:10")], m().hallazgos(texto)


def test_no_cuenta_lo_citado_en_un_bloque_de_codigo_ni_lo_que_no_empieza_la_linea():
    texto = "\n".join([
        "```text",
        "[CRITICAL] SQL-09 db/a.sql:1 — citado en un bloque de código",
        "```",
        "~~~",
        "[CRITICAL] SQL-09 db/a.sql:1 — otro cerco",
        "~~~",
        "El hallazgo [CRITICAL] SQL-08 db/a.sql:2 va en medio de la prosa",
        "[CRITICAL]SQL-07 sin espacio",
        "[CRITICAL] SQL-06 db/a.sql:3 — este sí",
    ])
    assert m().hallazgos(texto) == [("SQL-06", "db/a.sql:3")], m().hallazgos(texto)


def test_el_revisor_de_una_corrida_es_su_agentType_o_su_nombre_sin_la_vuelta():
    revisor = m().revisor
    assert revisor({"corrida": "revisor-sql-r1", "agente": "a1", "agentType": "revisor-sql"}) == "revisor-sql"
    assert revisor({"corrida": "revisor-diseno-r3", "agente": "a3", "agentType": None}) == "revisor-diseno"
    assert revisor({"corrida": "revisor-diseno-r12", "agente": "a3", "agentType": ""}) == "revisor-diseno"
    assert revisor({"corrida": "suelta", "agente": "a4"}) == "suelta"
    assert revisor({"agente": "a5"}) == "a5"


def test_con_empate_en_rechequeos_y_hallazgos_ordena_por_id():
    with temporal() as raiz:
        instancia(raiz)
        ronda(raiz, "2026-11-18-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:2 — x — y",
                                                                       "[WARNING] SQL-01 db/a.sql:1 — x — y"]})
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
                                      "SQL-01 rechequeos=0 hallazgos=1",
                                      "SQL-02 rechequeos=0 hallazgos=1",
                                      "recaídas: 2 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-01 1, SQL-02 1",
                                      SIN_COSTO], []))


def test_un_ciclo_de_previo_un_previo_a_una_carpeta_sombra_y_un_recibo_que_no_es_objeto_descartan_su_ronda():
    with temporal() as raiz:
        instancia(raiz)
        descartada = {"revisor-sql-r1": ["[CRITICAL] SQL-01 db/a.sql:1 — x — y"]}
        ronda(raiz, "2026-11-18-completo", previo="2026-11-18-completo-2", reportes=descartada)
        ronda(raiz, "2026-11-18-completo-2", previo="2026-11-18-completo", reportes=descartada)
        ronda(raiz, "2026-11-19-completo", previo="2026-11-20-sombra", reportes=descartada)
        escribir(raiz, {TICKET + "/revision/2026-11-20-sombra/corridas/revisor-sql-r1.md": "[CRITICAL] SQL-01 db/a.sql:1 — x — y\n"})
        ronda(raiz, "2026-11-21-rapido", recibo="[]\n", reportes=descartada)
        ronda(raiz, "2026-11-22-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:2 — x — y"]})
        comprobar(raiz, (1, [
            "fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
            "SQL-02 rechequeos=0 hallazgos=1",
            "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-02 1",
            SIN_COSTO], [
            "reglas: tickets/T1-a/revision/2026-11-18-completo no se cuenta: la cadena previo vuelve a revision/2026-11-18-completo",
            "reglas: tickets/T1-a/revision/2026-11-18-completo-2 no se cuenta: la cadena previo vuelve a revision/2026-11-18-completo-2",
            "reglas: tickets/T1-a/revision/2026-11-19-completo no se cuenta: el recibo de revision/2026-11-19-completo trae un previo "
            "que no es una ronda de este ticket: 'revision/2026-11-20-sombra'",
            "reglas: tickets/T1-a/revision/2026-11-21-rapido no se cuenta: revision/2026-11-21-rapido/recibo.json no tiene la forma "
            "de un recibo"]))


def test_un_contador_solo_rotado_con_el_id_en_minusculas_muestra_sus_disparos():
    with temporal() as raiz:
        instancia(raiz)
        ronda(raiz, "2026-11-18-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]})
        base = {"momento": "2026-11-18T10:00:00", "clave": "s1/principal", "repo": "db", "ruta": "a.sql", "capa": "sql"}
        escribir(raiz, {".claude/medicion/disparos.1.jsonl": "".join(json.dumps(dict(base, **extra)) + "\n" for extra in (
            {"id": "sql-01", "evento": "bloqueo", "n": 2}, {"id": "sql-01", "evento": "corregido"}))})
        assert not (raiz / ".claude/medicion/disparos.jsonl").exists()
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
                                      "SQL-01 rechequeos=0 hallazgos=1 disparos: bloqueos=2 avisos=0 corregidos=1",
                                      "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 1",
                                      SIN_COSTO], []))


def test_una_linea_con_la_severidad_y_el_id_en_negrita_cuenta():
    with temporal() as raiz:
        instancia(raiz)
        ronda(raiz, "2026-11-18-rapido", reportes={"revisor-sql-r1": ["**[WARNING] SQL-01** db/a.sql:3 — x — y"]})
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
                                      "SQL-01 rechequeos=0 hallazgos=1",
                                      "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 1",
                                      SIN_COSTO], []))


def test_el_mismo_hallazgo_en_las_tres_corridas_de_un_revisor_cuenta_una_vez_y_los_rechequeos_no_cambian():
    with temporal() as raiz:
        instancia(raiz)
        mismo = ["[WARNING] SQL-01 db/a.sql:3 — usa SELECT * — lista las columnas"]
        ronda(raiz, "2026-11-18-completo", reportes={"revisor-diseno-r1": mismo, "revisor-diseno-r2": mismo, "revisor-diseno-r3": mismo})
        ronda(raiz, "2026-11-18-completo-2", previo="2026-11-18-completo", reportes={"revisor-diseno-r1": ["Sin hallazgos."]})
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 2 ronda(s), 1 rechequeo(s)",
                                      "SQL-01 rechequeos=1 hallazgos=1",
                                      "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 1",
                                      SIN_COSTO], []))


def test_un_hallazgo_es_su_regla_en_su_ruta_y_linea_por_revisor_dentro_de_la_ronda():
    with temporal() as raiz:
        instancia(raiz)
        ronda(raiz, "2026-11-18-completo", reportes={
            "revisor-diseno-r1": ["[WARNING] SQL-01 db/a.sql:3 — x — y", "[SUGGESTION] sin ID db/a.sql:9 — x — y"],
            "revisor-diseno-r2": ["[WARNING] SQL-01 db/a.sql:7 — otra violación — y", "[SUGGESTION] `sin ID` db/a.sql:9 — x — y"],
            "revisor-diseno-r3": ["- [CRITICAL] `SQL-01` `db/a.sql:3` — la misma con otro formato — y"],
            "revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:3 — x — y"]})
        ronda(raiz, "2026-11-19-rapido", reportes={"revisor-diseno-r1": ["[WARNING] SQL-01 db/a.sql:3 — x — y"]})
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 2 ronda(s), 0 rechequeo(s)",
                                      "SQL-01 rechequeos=0 hallazgos=4",
                                      "sin ID: rechequeos=0 hallazgos=1",
                                      "recaídas: 4 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 4",
                                      SIN_COSTO], []))


def test_sin_id_es_la_palabra_id_y_no_el_comienzo_de_otra():
    texto = "\n".join([
        "[WARNING] sin identificar la regla db/a.sql:7 — x — y",
        "[WARNING] sin id-de-regla db/a.sql:8 — x — y",
        "[WARNING] sin id_regla db/a.sql:9 — x — y",
    ])
    assert m().hallazgos(texto) == [(None, "sin identificar la regla db/a.sql:7"), (None, "sin id-de-regla db/a.sql:8"),
                                    (None, "sin id_regla db/a.sql:9")], m().hallazgos(texto)


def test_un_cerco_de_otro_tipo_no_cierra_el_bloque_de_codigo():
    texto = "\n".join([
        "```text",
        "~~~",
        "[CRITICAL] SQL-09 db/a.sql:1 — dentro del bloque de backticks",
        "```",
        "~~~markdown",
        "```",
        "[CRITICAL] SQL-08 db/a.sql:2 — dentro del bloque de virgulillas",
        "~~~",
        "[CRITICAL] SQL-06 db/a.sql:3 — este sí",
    ])
    assert m().hallazgos(texto) == [("SQL-06", "db/a.sql:3")], m().hallazgos(texto)


def test_un_recibo_roto_o_ausente_solo_descarta_su_ronda_y_no_las_que_la_rechequean():
    with temporal() as raiz:
        instancia(raiz)
        descartada = {"revisor-sql-r1": ["[CRITICAL] SQL-03 db/a.sql:1 — x — y"]}
        escribir(raiz, {TICKET + "/revision/2026-11-18-completo/corridas/revisor-sql-r1.md": "[CRITICAL] SQL-03 db/a.sql:1 — x — y\n"})
        ronda(raiz, "2026-11-18-completo-2", previo="2026-11-18-completo", reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]})
        ronda(raiz, "2026-11-19-completo", previo="2026-11-18-completo-2", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:2 — x — y"]})
        ronda(raiz, "2026-11-20-rapido", recibo="no es json\n", reportes=descartada)
        ronda(raiz, "2026-11-21-rapido", previo="2026-11-20-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:4 — x — y"]})
        codigo, salida, error = friccion(raiz)
        assert (codigo, salida) == (1, ["fricción de 1 ticket(s): 3 ronda(s), 3 rechequeo(s)",
                                        "SQL-01 rechequeos=1 hallazgos=1",
                                        "SQL-02 rechequeos=0 hallazgos=2",
                                        "recaídas: 3 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-02 2, SQL-01 1",
                                        SIN_COSTO]), (codigo, salida, error)
        assert len(error) == 2, error
        assert error[0].startswith("reglas: tickets/T1-a/revision/2026-11-18-completo no se cuenta: no se pudo leer "
                                   "revision/2026-11-18-completo/recibo.json: "), error
        assert error[1].startswith("reglas: tickets/T1-a/revision/2026-11-20-rapido no se cuenta: no se pudo leer "
                                   "revision/2026-11-20-rapido/recibo.json: "), error


def test_la_ronda_que_rechequea_un_ciclo_cuenta_y_la_que_nombra_un_previo_que_no_existe_no():
    with temporal() as raiz:
        instancia(raiz)
        descartada = {"revisor-sql-r1": ["[CRITICAL] SQL-03 db/a.sql:1 — x — y"]}
        ronda(raiz, "2026-11-18-rapido", previo="2026-11-18-rapido-2", reportes=descartada)
        ronda(raiz, "2026-11-18-rapido-2", previo="2026-11-18-rapido", reportes=descartada)
        ronda(raiz, "2026-11-19-rapido", previo="2026-11-18-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]})
        ronda(raiz, "2026-11-20-rapido", previo="2026-11-01-rapido", reportes=descartada)
        ronda(raiz, "2026-11-21-rapido", previo="2026-11-19-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:2 — x — y"]})
        codigo, salida, error = friccion(raiz)
        assert (codigo, salida) == (1, ["fricción de 1 ticket(s): 2 ronda(s), 2 rechequeo(s)",
                                        "SQL-01 rechequeos=1 hallazgos=1",
                                        "SQL-02 rechequeos=0 hallazgos=1",
                                        "recaídas: 2 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-01 1, SQL-02 1",
                                        SIN_COSTO]), (codigo, salida, error)
        assert error[:2] == [
            "reglas: tickets/T1-a/revision/2026-11-18-rapido no se cuenta: la cadena previo vuelve a revision/2026-11-18-rapido",
            "reglas: tickets/T1-a/revision/2026-11-18-rapido-2 no se cuenta: la cadena previo vuelve a revision/2026-11-18-rapido-2"], error
        assert len(error) == 3 and error[2].startswith("reglas: tickets/T1-a/revision/2026-11-20-rapido no se cuenta: no se pudo leer "
                                                       "revision/2026-11-01-rapido/recibo.json: "), error


LOCK = ".claude/reglas/paquetes.json"
POR_RECHEQUEOS = "señalada: pidió 2 rechequeos o más, así que su texto puede ser ambiguo o a su molde le falta un ejemplo"


def matriz_de_paquete(*ids):
    return MATRIZ.splitlines(True)[0] + "".join("%s,a.md@abc1234:1-2,CE,pasiva,,,regla %s,porque\n" % (id_, id_) for id_ in ids)


def paquete(raiz, nombre, capa, prefijo, matriz=None):
    lock = Path(raiz) / LOCK
    datos = json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else {"version": 1, "paquetes": {}}
    datos["paquetes"][nombre] = {"capa": capa, "prefijo": prefijo, "fuente": "https://example.com/%s.git" % nombre,
                                 "etiqueta": "v1.0.0", "commit": "b" * 40, "huella": "sha256:" + "0" * 64}
    archivos = {LOCK: json.dumps(datos)}
    if matriz is not None:
        archivos[".claude/reglas/paquetes/%s/matriz.csv" % nombre] = matriz
    escribir(raiz, archivos)


def test_el_id_de_una_regla_de_un_paquete_instalado_es_su_regla_y_no_va_fuera_de_la_matriz():
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "alfa", "sql", "ALF", matriz_de_paquete("ALF-01", "ALF-02"))
        paquete(raiz, "de-rust", "rust", "RUS", matriz_de_paquete("RUS-01"))
        ronda(raiz, "2026-11-18-completo", reportes={"revisor-sql-r1": [
            "[WARNING] ALF-01 db/a.sql:1 — x — y",
            "[WARNING] ALF-09 db/a.sql:2 — no está en la matriz del paquete — y",
            "[WARNING] RUS-01 db/a.sql:3 — de un paquete de una capa que la config no declara — y",
            "[WARNING] SQL-01 db/a.sql:4 — x — y"]})
        ronda(raiz, "2026-11-18-completo-2", previo="2026-11-18-completo",
              reportes={"revisor-sql-r1": ["[WARNING] ALF-01 db/a.sql:1 — sigue — y"]})
        ronda(raiz, "2026-11-19-completo", previo="2026-11-18-completo-2", reportes={"revisor-sql-r1": ["Sin hallazgos."]})
        comprobar(raiz, (0, ["fricción de 1 ticket(s): 3 ronda(s), 2 rechequeo(s)",
                             "ALF-01 (paquete alfa) rechequeos=2 hallazgos=2 (señalada)",
                             "SQL-01 rechequeos=1 hallazgos=1",
                             "fuera de la matriz: ALF-09 rechequeos=1 hallazgos=1",
                             "fuera de la matriz: RUS-01 rechequeos=1 hallazgos=1",
                             POR_RECHEQUEOS,
                             "recaídas: 3 hallazgo(s) citan 2 regla(s) que no están en descarte: ALF-01 2, SQL-01 1",
                             SIN_COSTO], []))


def test_un_paquete_con_su_matriz_ilegible_o_una_fila_mala_avisa_y_sus_ids_van_fuera_de_la_matriz():
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "alfa", "sql", "ALF", matriz_de_paquete("ALF-01") + "ALF-02,a.md@abc1234:1-2,CE,criterios,,,regla,porque\n")
        paquete(raiz, "beta", "sql", "BET")
        ronda(raiz, "2026-11-18-rapido", reportes={"revisor-sql-r1": [
            "[WARNING] ALF-01 db/a.sql:1 — x — y", "[WARNING] ALF-02 db/a.sql:2 — x — y", "[WARNING] BET-01 db/a.sql:3 — x — y"]})
        codigo, salida, error = friccion(raiz)
        assert (codigo, salida) == (0, ["fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
                                        "ALF-01 (paquete alfa) rechequeos=0 hallazgos=1",
                                        "fuera de la matriz: ALF-02 rechequeos=0 hallazgos=1",
                                        "fuera de la matriz: BET-01 rechequeos=0 hallazgos=1",
                                        "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: ALF-01 1",
                                        SIN_COSTO]), (codigo, salida, error)
        assert len(error) == 2, error
        assert error[0] == ("reglas: aviso, paquete alfa: matriz fila 3: destino 'criterios' no es chequeo|pasiva|evidencia|descarte "
                            "(no cuenta como regla)"), error
        assert error[1].startswith("reglas: aviso, paquete beta: no se puede leer la matriz .claude/reglas/paquetes/beta/matriz.csv (")
        assert error[1].endswith("): sus IDs van fuera de la matriz"), error


def test_un_lock_roto_avisa_que_no_se_leen_los_paquetes_y_sale_con_el_mismo_codigo_que_sin_lock():
    choque = {"version": 1, "paquetes": {"alfa": {"capa": "sql", "prefijo": "SQL", "fuente": "https://example.com/alfa.git",
                                                  "etiqueta": "v1.0.0", "commit": "b" * 40, "huella": "sha256:" + "0" * 64}}}
    with temporal() as raiz:
        instancia(raiz)
        ronda(raiz, "2026-11-18-rapido", reportes={"revisor-sql-r1": ["[WARNING] ALF-01 db/a.sql:1 — x — y",
                                                                       "[WARNING] SQL-01 db/a.sql:2 — x — y"]})
        for esperado in (0, 1):
            if esperado == 1:
                ronda(raiz, "2026-11-19-rapido", recibo="no es json\n", reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:3 — x — y"]})
            if (raiz / LOCK).exists():
                (raiz / LOCK).unlink()
            codigo, salida, error = friccion(raiz)
            assert codigo == esperado and "fuera de la matriz: ALF-01 rechequeos=0 hallazgos=1" in salida, (codigo, salida, error)
            for lock in ("{roto", json.dumps({"version": 9, "paquetes": {}}), json.dumps(choque)):
                escribir(raiz, {LOCK: lock})
                con_lock = friccion(raiz)
                assert con_lock[:2] == (codigo, salida), (lock, con_lock, codigo, salida)
                assert con_lock[2][1:] == error, (lock, con_lock[2], error)
                assert con_lock[2][0].startswith("reglas: aviso, %s roto: " % LOCK), con_lock[2]
                assert con_lock[2][0].endswith(": no se leen los paquetes, así que los IDs de sus reglas van fuera de la matriz"), con_lock[2]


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
