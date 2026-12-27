import contextlib
import errno
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_RUTA = AQUI / "reglas.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []

from odd_ws import casa_de_pruebas  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("reglas", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


M = _cargar() if _RUTA.exists() else None

CAPAS_CONFIG = {"sql": {"extensions": [".sql"]}, "docs": {"extensions": [".md"]}}
MODULO_RUTA = ".claude/reglas/verificar_sql.py"
SUITE_RUTA = ".claude/reglas/verificar_sql.tests.py"
TRAZA = ".claude/reglas/traza.jsonl"

MODULO = r'''import collections
import json
from pathlib import Path

from odd_ws import tsql

Regla = collections.namedtuple("Regla", "id funcion")
TRAZA = Path(__file__).with_name("traza.jsonl")


def _anotar(evento):
    with open(TRAZA, "a", encoding="utf-8") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")


def _mal(ctx):
    limpias = tsql.depurar(ctx["texto"]).split("\n")
    return [(n, t.strip()) for n, t in ctx["agregadas"] if "MAL" in limpias[n - 1]]


def _vacio(ctx):
    return [] if ctx["texto"].strip() else [(None, None)]


REGLAS = [Regla("SQL-01", _mal), Regla("SQL-02", _vacio), Regla("SQL-03", lambda ctx: [])]


def precalcular(ctxs):
    _anotar({"evento": "precalcular", "relativas": [c["relativa"] for c in ctxs]})
    if any("PRECALC" in c["texto"] for c in ctxs):
        raise ValueError("precalcular explota")


def verificar(ctx):
    _anotar({"evento": "verificar", "ctx": {k: (v.hex() if isinstance(v, bytes) else v) for k, v in ctx.items()}})
    if "BOOM" in ctx["texto"]:
        raise ValueError("explota")
    if "BASURA" in ctx["texto"]:
        return ["no soy un hallazgo"]
    if "SINMENSAJE" in ctx["texto"]:
        return [{"id": "SQL-01", "modo": "aviso"}]
    res = []
    for regla in REGLAS:
        for linea, fragmento in regla.funcion(ctx):
            res.append({"id": regla.id, "modo": "aviso", "severidad": "", "linea": linea, "fragmento": fragmento, "mensaje": "m"})
    if "LENTO" in ctx["texto"]:
        res.append({"id": "SQL-AST", "modo": "aviso", "severidad": "", "linea": None, "fragmento": None, "mensaje": "sin tiempo"})
    return res
'''

SUITE = r'''import importlib.util
import sys
from pathlib import Path

from odd_ws import tsql

spec = importlib.util.spec_from_file_location("verificar_sql", Path(__file__).with_name("verificar_sql.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

if __name__ == "__main__":
    print("suite %s argv=%d %s %s mañana" % (__name__, len(sys.argv), tsql.depurar("a -- b").strip(), M.REGLAS[0].id))
    sys.exit(CODIGO)
'''


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="reglas-test-"))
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
        p.write_bytes(texto.encode("utf-8") if isinstance(texto, str) else texto)


def instancia(raiz, modulo=MODULO, suite=None, capas=None):
    archivos = {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {}, "layers": capas or CAPAS_CONFIG})}
    if modulo is not None:
        archivos[MODULO_RUTA] = modulo
    if suite is not None:
        archivos[SUITE_RUTA] = suite
    escribir(raiz, archivos)
    casa_de_pruebas.aceptar(raiz)


def correr(argv):
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = M.main(argv)
    return codigo, salida.getvalue(), error.getvalue()


def calibrar(raiz, *extra):
    return correr(["--calibrar", "sql", str(Path(raiz) / "db"), "--raiz", str(raiz), *extra])


def traza(raiz):
    ruta = Path(raiz) / TRAZA
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()] if ruta.exists() else []


def instantanea(carpeta):
    return sorted((str(p.relative_to(carpeta)), p.read_bytes()) for p in Path(carpeta).rglob("*") if p.is_file())


def test_calibrar_una_linea_por_regla_en_el_orden_de_REGLAS_con_el_formato_del_origen():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {
            "db/a.sql": "SELECT 1\r\nSELECT MAL\r\n-- MAL en un comentario\r\n",
            "db/sub/b.SQL": "SELECT MAL\n",
            "db/notas.md": "MAL\n",
            "db/.git/c.sql": "SELECT MAL\n",
            "db/node_modules/d.sql": "SELECT MAL\n",
        })
        antes = instantanea(Path(raiz) / "db")
        codigo, out, err = calibrar(raiz)
        assert codigo == 0 and len(err.splitlines()) == 1 and err.startswith("reglas: aviso, git no pudo leer el corpus ("), \
            "un .git que no es un repo cuenta como git que no puede leer el corpus: %r" % ((codigo, err),)
        assert out.splitlines() == ["SQL-01: 2 aciertos en 2 de 2 archivos", "SQL-02: sin aciertos en 2 archivos",
                                    "SQL-03: sin aciertos en 2 archivos"], out
        assert instantanea(Path(raiz) / "db") == antes


def test_calibrar_recorre_en_orden_aunque_el_sistema_de_archivos_no_lo_de():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/%s.sql" % n: "SELECT MAL\n" for n in ("a", "b", "c", "s1/x", "s2/y")})
        real = os.walk

        def al_reves(carpeta, *args, **kwargs):
            for actual, subcarpetas, archivos in real(carpeta, *args, **kwargs):
                subcarpetas.reverse()
                archivos.reverse()
                yield actual, subcarpetas, archivos

        M.os.walk = al_reves
        try:
            codigo, out, err = calibrar(raiz, "--detalle")
        finally:
            M.os.walk = real
        assert codigo == 0, (codigo, err)
        detalle = [l for l in out.splitlines() if l.startswith("  ")]
        assert detalle == ["  %s.sql:1 SELECT MAL" % n for n in ("a", "b", "c", "s1/x", "s2/y")], detalle


def test_calibrar_detalle_maximo_20_por_regla_justo_debajo_de_su_linea():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/f%02d.sql" % i: "SELECT 1\r\nSELECT MAL  \r\n" for i in range(25)})
        codigo, out, err = calibrar(raiz, "--detalle")
        ls = out.splitlines()
        assert codigo == 0, (codigo, err)
        i = ls.index("SQL-01: 25 aciertos en 25 de 25 archivos")
        assert ls[i + 1:i + 21] == ["  f%02d.sql:2 SELECT MAL" % n for n in range(20)], ls[i + 1:i + 21]
        assert ls[i + 21] == "SQL-02: sin aciertos en 25 archivos", ls[i + 21]
        assert ls[-1] == "SQL-03: sin aciertos en 25 archivos", ls


def test_calibrar_detalle_de_un_hallazgo_sin_linea_ni_fragmento():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/vacio.sql": b"", "db/a.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz, "--detalle")
        assert codigo == 0, (codigo, err)
        ls = out.splitlines()
        assert ls == ["SQL-01: sin aciertos en 2 archivos", "SQL-02: 1 acierto en 1 de 2 archivos", "  vacio.sql:0",
                      "SQL-03: sin aciertos en 2 archivos"], ls


def test_calibrar_llama_a_precalcular_una_vez_con_todos_los_ctx_antes_de_verificar():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/b.sql": "SELECT 2\n", "db/a.sql": "SELECT 1\n", "db/sub/c.sql": "SELECT 3\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0, (codigo, err)
        eventos = traza(raiz)
        assert [e["evento"] for e in eventos] == ["precalcular", "verificar", "verificar", "verificar"], eventos
        assert eventos[0]["relativas"] == ["a.sql", "b.sql", "sub/c.sql"], eventos[0]
        assert [e["ctx"]["relativa"] for e in eventos[1:]] == ["a.sql", "b.sql", "sub/c.sql"]


def test_calibrar_sin_precalcular_igual_verifica_cada_archivo():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO.replace("def precalcular(", "def _precalcular("))
        escribir(raiz, {"db/a.sql": "SELECT MAL\n", "db/b.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0 and err == "", (codigo, err)
        assert [e["evento"] for e in traza(raiz)] == ["verificar", "verificar"]
        assert out.splitlines()[0] == "SQL-01: 1 acierto en 1 de 2 archivos", out


def test_calibrar_el_ctx_cumple_el_contrato_de_los_modulos():
    with temporal() as raiz:
        instancia(raiz)
        crudo = b"\xef\xbb\xbfSELECT 1\r\nSELECT 2\r\n"
        escribir(raiz, {"db/x/a.sql": crudo, "db/vacio.sql": b""})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0, (codigo, err)
        ctxs = {e["ctx"]["relativa"]: e["ctx"] for e in traza(raiz) if e["evento"] == "verificar"}
        assert set(ctxs) == {"x/a.sql", "vacio.sql"}, set(ctxs)
        ctx = ctxs["x/a.sql"]
        claves = {"ruta", "relativa", "relativa_repo", "origen", "capa", "bytes", "texto", "es_nuevo", "agregadas", "hunks", "limite"}
        assert set(ctx) == claves, set(ctx) ^ claves
        assert os.path.isabs(ctx["ruta"]) and os.path.samefile(ctx["ruta"], Path(raiz) / "db" / "x" / "a.sql"), ctx["ruta"]
        assert ctx["relativa_repo"] == "x/a.sql" and ctx["origen"] == "repo" and ctx["capa"] == "sql"
        assert bytes.fromhex(ctx["bytes"]) == crudo
        assert ctx["texto"] == "SELECT 1\r\nSELECT 2\r\n", repr(ctx["texto"])
        assert ctx["es_nuevo"] is True and ctx["limite"] is None
        assert ctx["agregadas"] == [[1, "SELECT 1"], [2, "SELECT 2"]], ctx["agregadas"]
        assert ctx["hunks"] == [{"agregadas": [[1, "SELECT 1"], [2, "SELECT 2"]], "quitadas": []}], ctx["hunks"]
        assert ctxs["vacio.sql"]["agregadas"] == [] and ctxs["vacio.sql"]["hunks"] == []


def test_calibrar_sin_REGLAS_lista_solo_los_vistos_y_avisa_que_los_ceros_no_aparecen():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO.replace("REGLAS", "_TODAS"))
        escribir(raiz, {"db/a.sql": "SELECT MAL\n", "db/b.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0, (codigo, err)
        assert out.splitlines() == ["SQL-01: 1 acierto en 1 de 2 archivos"], out
        assert "REGLAS" in err and "0 aciertos" in err, err


def test_calibrar_un_id_que_no_esta_en_REGLAS_va_despues_de_ellas():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/a.sql": "SELECT LENTO\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0 and err == "", (codigo, err)
        assert out.splitlines() == ["SQL-01: sin aciertos en 1 archivo", "SQL-02: sin aciertos en 1 archivo",
                                    "SQL-03: sin aciertos en 1 archivo", "SQL-AST: 1 acierto en 1 de 1 archivo"], out


def test_calibrar_un_modulo_que_revienta_o_devuelve_basura_sale_1_y_cuenta_el_resto():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/a.sql": "SELECT MAL\n", "db/b.sql": "BOOM\n", "db/c.sql": "BASURA\n", "db/d.sql": "SINMENSAJE\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1, (codigo, err)
        assert out.splitlines()[0] == "SQL-01: 1 acierto en 1 de 4 archivos", out
        errores = err.splitlines()
        for nombre, motivo in (("b.sql", "explota"), ("c.sql", "no soy un hallazgo"), ("d.sql", "SQL-01")):
            assert any(nombre in l and motivo in l for l in errores), (nombre, errores)


def test_calibrar_un_precalcular_que_revienta_se_reporta_y_igual_verifica():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/a.sql": "SELECT MAL PRECALC\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1, (codigo, err)
        assert "precalcular" in err and "precalcular explota" in err, err
        assert out.splitlines()[0] == "SQL-01: 1 acierto en 1 de 1 archivo", out


def test_calibrar_un_modulo_que_no_carga_o_con_REGLAS_mal_formadas_sale_1():
    with temporal() as raiz:
        instancia(raiz, modulo="def roto(:\n")
        escribir(raiz, {"db/a.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1 and out == "" and "verificar_sql.py" in err, (codigo, out, err)
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO.replace("REGLAS", "_TODAS") + "\nREGLAS = ['x']\n")
        escribir(raiz, {"db/a.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1 and "REGLAS" in err, (codigo, err)
        assert out.splitlines() == ["SQL-01: 1 acierto en 1 de 1 archivo"], out


def test_errores_de_uso_dan_exit_2_sin_nada_en_stdout():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        carpeta = Path(raiz) / "db"
        carpeta.mkdir()
        r = str(raiz)
        casos = [
            ([], "sin argumentos"),
            (["--calibrar", "sql"], "--calibrar sin carpeta"),
            (["--calibrar", "sql", str(Path(raiz) / "no-existe"), "--raiz", r], "carpeta inexistente"),
            (["--detalle"], "--detalle solo"),
            (["--test", "sql", "--detalle", "--raiz", r], "--detalle con --test"),
            (["--test", "sql", "--calibrar", "sql", str(carpeta)], "los dos modos"),
            (["--otra"], "opcion desconocida"),
            (["--test", "nada", "--raiz", r], "capa no declarada"),
            (["--calibrar", "docs", str(carpeta), "--raiz", r], "capa sin modulo"),
            (["--test", "docs", "--raiz", r], "capa sin suite"),
        ]
        for argv, que in casos:
            codigo, out, err = correr(argv)
            assert codigo == 2 and out == "" and err, (que, codigo, out, err)
    with temporal() as raiz:
        codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
        assert codigo == 2 and out == "" and "workspace.config.json" in err, ("sin instancia", codigo, err)
        escribir(raiz, {"workspace.config.json": "{no es json"})
        codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
        assert codigo == 2 and out == "" and "workspace.config.json" in err, ("config rota", codigo, err)


def test_test_corre_la_suite_de_la_instancia_como_main_y_devuelve_su_codigo():
    for esperado in (0, 3):
        with temporal() as raiz:
            instancia(raiz, suite=SUITE.replace("CODIGO", str(esperado)))
            previo = list(sys.argv)
            codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
            assert codigo == esperado, (esperado, codigo, err)
            assert "suite __main__ argv=1 a SQL-01 mañana" in out, out
            assert sys.argv == previo, sys.argv


def test_test_sin_capa_corre_la_suite_de_cada_capa_que_tiene_una():
    capas = {"sql": {"extensions": [".sql"]}, "docs": {"extensions": [".md"]}, "web": {"extensions": [".cs"]}}
    for codigo_web, esperado in ((0, 0), (3, 1)):
        with temporal() as raiz:
            instancia(raiz, suite=SUITE.replace("CODIGO", "0"), capas=capas)
            escribir(raiz, {".claude/reglas/verificar_web.tests.py": "import sys\nprint('suite web')\nsys.exit(%d)\n" % codigo_web})
            codigo, out, err = correr(["--test", "--raiz", str(raiz)])
            assert codigo == esperado, (codigo_web, codigo, out, err)
            ls = out.splitlines()
            assert ls.index("== sql: .claude/reglas/verificar_sql.tests.py") < ls.index("== web: .claude/reglas/verificar_web.tests.py"), ls
            assert ls.index("suite web") > ls.index("== web: .claude/reglas/verificar_web.tests.py"), ls
            assert "sin suite: docs" in ls, ls
            assert ls[-1] == ("suites en rojo: web" if codigo_web else "odd-ws: las reglas pasaron sus pruebas (sql, web)"), ls[-1]


def test_test_sin_capa_y_sin_ninguna_suite_sale_0_y_lo_dice():
    with temporal() as raiz:
        instancia(raiz)
        codigo, out, err = correr(["--test", "--raiz", str(raiz)])
        assert codigo == 0 and out.splitlines() == ["sin suite: sql, docs", "ninguna capa tiene suite"], (codigo, out, err)


def test_test_una_suite_que_revienta_o_sale_con_un_mensaje_sale_1():
    for suite, rastro in (("raise RuntimeError('suite rota')\n", "suite rota"),
                          ("import sys\nsys.exit('mensaje de falla')\n", "mensaje de falla")):
        with temporal() as raiz:
            instancia(raiz, suite=suite)
            codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
            assert codigo == 1 and rastro in err, (suite, codigo, err)


def test_la_raiz_por_defecto_es_la_de_la_sesion():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        ticket = Path(raiz) / "tickets" / "T-1"
        ticket.mkdir(parents=True)
        previo = os.environ.get("CLAUDE_PROJECT_DIR")
        os.environ["CLAUDE_PROJECT_DIR"] = str(ticket)
        try:
            codigo, out, err = correr(["--test", "sql"])
        finally:
            if previo is None:
                del os.environ["CLAUDE_PROJECT_DIR"]
            else:
                os.environ["CLAUDE_PROJECT_DIR"] = previo
        assert codigo == 0 and "suite __main__" in out, (codigo, out, err)


def test_como_proceso_la_instancia_importa_odd_ws_sin_pythonpath_y_sale_en_utf8_con_consola_cp1252():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        escribir(raiz, {"db/a.sql": "SELECT MAL ñ\r\n"})
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONPATH")}
        env["PYTHONIOENCODING"] = "cp1252"
        prueba = subprocess.run([sys.executable, str(_RUTA), "--test", "sql", "--raiz", str(raiz)],
                                capture_output=True, env=env, cwd=str(raiz))
        assert prueba.returncode == 0 and b"Traceback" not in prueba.stderr, prueba.stderr
        assert "suite __main__ argv=1 a SQL-01 mañana" in prueba.stdout.decode("utf-8"), prueba.stdout
        cal = subprocess.run([sys.executable, str(_RUTA), "--calibrar", "sql", str(Path(raiz) / "db"), "--detalle",
                              "--raiz", str(raiz)], capture_output=True, env=env, cwd=str(raiz))
        assert cal.returncode == 0 and b"Traceback" not in cal.stderr, cal.stderr
        assert "  a.sql:1 SELECT MAL ñ" in cal.stdout.decode("utf-8").splitlines(), cal.stdout


def test_la_ayuda_documenta_los_dos_modos():
    codigo, out, err = correr(["--help"])
    assert codigo == 0, (codigo, err)
    for opcion in ("--test", "--calibrar", "--detalle", "--raiz"):
        assert opcion in out, opcion


SUITE_DE_PAQUETE = r'''import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("verificar_del_paquete", Path(__file__).with_name("verificar.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

if __name__ == "__main__":
    print("suite del paquete %s argv=%d" % (M.NOMBRE, len(sys.argv)))
    sys.exit(CODIGO)
'''


def paquete(raiz, nombre, capa, prefijo, codigo=0, con_suite=True):
    carpeta = ".claude/reglas/paquetes/%s/" % nombre
    archivos = {carpeta + "verificar.py": "NOMBRE = %r\ndef verificar(ctx):\n    return []\n" % nombre}
    if con_suite:
        archivos[carpeta + "verificar.tests.py"] = SUITE_DE_PAQUETE.replace("CODIGO", str(codigo))
    escribir(raiz, archivos)
    lock = Path(raiz) / ".claude" / "reglas" / "paquetes.json"
    datos = json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else {"version": 1, "paquetes": {}}
    datos["paquetes"][nombre] = {"capa": capa, "prefijo": prefijo, "fuente": "https://example.com/%s.git" % nombre,
                                 "etiqueta": "v1.0.0", "commit": "b" * 40, "huella": "sha256:" + "0" * 64}
    escribir(raiz, {".claude/reglas/paquetes.json": json.dumps(datos)})


def test_test_sin_capa_corre_tambien_la_suite_de_cada_paquete_tras_la_de_su_capa():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        paquete(raiz, "zeta", "sql", "ZET")
        paquete(raiz, "alfa", "sql", "ALF", codigo=3)
        paquete(raiz, "de-docs", "docs", "DOC")
        paquete(raiz, "sin-suite", "sql", "SIN", con_suite=False)
        paquete(raiz, "de-otra-capa", "rust", "RUS")
        codigo, out, err = correr(["--test", "--raiz", str(raiz)])
        ls = out.splitlines()
        assert codigo == 1, (codigo, out, err)
        assert ls[0] == "sin suite: sql/sin-suite, docs", ls
        cabeceras = [l for l in ls if l.startswith("== ")]
        assert cabeceras == ["== sql: .claude/reglas/verificar_sql.tests.py",
                             "== sql/alfa: .claude/reglas/paquetes/alfa/verificar.tests.py",
                             "== sql/zeta: .claude/reglas/paquetes/zeta/verificar.tests.py",
                             "== docs/de-docs: .claude/reglas/paquetes/de-docs/verificar.tests.py"], cabeceras
        assert ls.index("suite del paquete alfa argv=1") == ls.index(cabeceras[1]) + 1, ls
        assert "suite del paquete zeta argv=1" in ls and "suite del paquete de-docs argv=1" in ls, ls
        assert not any("de-otra-capa" in l for l in ls), "un paquete de una capa no declarada no corre"
        assert ls[-1] == "suites en rojo: sql/alfa", ls[-1]


def test_test_sin_capa_con_los_paquetes_en_verde_los_cuenta():
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "alfa", "sql", "ALF")
        codigo, out, err = correr(["--test", "--raiz", str(raiz)])
        ls = out.splitlines()
        assert codigo == 0 and ls[0] == "sin suite: sql, docs" and ls[-1] == "odd-ws: las reglas pasaron sus pruebas (sql)", (codigo, ls, err)


def test_test_de_una_capa_con_paquetes_corre_la_suya_y_las_de_sus_paquetes():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        paquete(raiz, "alfa", "sql", "ALF")
        paquete(raiz, "de-docs", "docs", "DOC", codigo=3)
        codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
        ls = out.splitlines()
        assert codigo == 0, (codigo, out, err)
        assert [l for l in ls if l.startswith("== ")] == ["== sql: .claude/reglas/verificar_sql.tests.py",
                                                         "== sql/alfa: .claude/reglas/paquetes/alfa/verificar.tests.py"], ls
        assert ls[-1] == "odd-ws: las reglas pasaron sus pruebas (sql)", ("un paquete no es otra capa", ls)
        paquete(raiz, "alfa", "sql", "ALF", codigo=5)
        codigo, out, _ = correr(["--test", "sql", "--raiz", str(raiz)])
        assert codigo == 1 and out.splitlines()[-1] == "suites en rojo: sql/alfa", (codigo, out)
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "alfa", "sql", "ALF")
        codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
        ls = out.splitlines()
        assert codigo == 0 and ls[0] == "sin suite: sql" and ls[-1] == "odd-ws: las reglas pasaron sus pruebas (sql)", (codigo, ls, err)


def test_test_con_el_lock_roto_es_error_de_entorno():
    for lock in ("{roto", json.dumps({"version": 9, "paquetes": {}})):
        with temporal() as raiz:
            instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
            escribir(raiz, {".claude/reglas/paquetes.json": lock})
            for argv in (["--test", "--raiz", str(raiz)], ["--test", "sql", "--raiz", str(raiz)]):
                codigo, out, err = correr(argv)
                assert codigo == 2 and out == "" and err.startswith("reglas: .claude/reglas/paquetes.json roto: "), (argv, codigo, out, err)


def test_test_sin_paquetes_de_la_capa_sale_con_el_codigo_de_su_suite_como_siempre():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "3"))
        paquete(raiz, "de-docs", "docs", "DOC")
        codigo, out, err = correr(["--test", "sql", "--raiz", str(raiz)])
        assert codigo == 3 and out.splitlines() == ["suite __main__ argv=1 a SQL-01 mañana"], (codigo, out, err)
        codigo, out, err = correr(["--test", "docs", "--raiz", str(raiz)])
        assert codigo == 0 and out.splitlines()[-1] == "odd-ws: las reglas pasaron sus pruebas (docs)", (codigo, out, err)


def test_test_con_un_paquete_que_usa_el_prefijo_de_una_capa_es_error_de_entorno():
    capas = {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}, "docs": {"extensions": [".md"]}}
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"), capas=capas)
        paquete(raiz, "alfa", "docs", "SQL")
        for argv in (["--test"], ["--test", "sql"], ["--test", "docs"]):
            codigo, out, err = correr(argv + ["--raiz", str(raiz)])
            assert (codigo, out, err) == (2, "", "reglas: .claude/reglas/paquetes.json roto: alfa: el prefijo SQL ya lo usa "
                                                 "layers.sql.rule_prefix\n"), (argv, codigo, out, err)


def test_test_cada_suite_de_paquete_corre_aparte_y_un_os_exit_no_corta_las_demas():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        paquete(raiz, "a-sale", "sql", "ASA")
        escribir(raiz, {".claude/reglas/paquetes/a-sale/verificar.tests.py": "import os\nprint('se va', flush=True)\nos._exit(0)\n"})
        paquete(raiz, "b-roja", "sql", "BRO", codigo=3)
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONUTF8")}
        r = subprocess.run([sys.executable, str(_RUTA), "--test", "--raiz", str(raiz)], capture_output=True, env=env, cwd=str(raiz),
                           timeout=120)
        ls = r.stdout.decode("utf-8").splitlines()
        assert r.returncode == 1, (r.returncode, ls, r.stderr)
        assert ls.index("se va") == ls.index("== sql/a-sale: .claude/reglas/paquetes/a-sale/verificar.tests.py") + 1, ls
        assert ls.index("suite del paquete b-roja argv=1") == ls.index("== sql/b-roja: .claude/reglas/paquetes/b-roja/verificar.tests.py") + 1, ls
        assert ls[-1] == "suites en rojo: sql/b-roja", ls


def test_test_una_suite_de_paquete_que_se_cuelga_o_revienta_queda_en_rojo_y_las_otras_corren():
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "colgada", "sql", "COL")
        paquete(raiz, "rota", "sql", "ROT")
        paquete(raiz, "verde", "sql", "VER")
        escribir(raiz, {".claude/reglas/paquetes/colgada/verificar.tests.py": "import time\ntime.sleep(60)\n",
                        ".claude/reglas/paquetes/rota/verificar.tests.py": "raise RuntimeError('suite rota')\n"})
        previo, topes = getattr(M, "TOPE_DE_UNA_SUITE_DE_PAQUETE", None), {}

        class SoloLaColgadaVenceSuTope:
            def __getattr__(self, nombre):
                return getattr(subprocess, nombre)

            @staticmethod
            def run(argv, *args, timeout=None, **kwargs):
                paquete = Path(argv[-1]).parent.name
                topes[paquete] = timeout
                return subprocess.run(argv, *args, timeout=timeout if paquete == "colgada" else 120, **kwargs)

        M.TOPE_DE_UNA_SUITE_DE_PAQUETE, M.subprocess = 2, SoloLaColgadaVenceSuTope()
        try:
            codigo, out, err = correr(["--test", "--raiz", str(raiz)])
        finally:
            M.TOPE_DE_UNA_SUITE_DE_PAQUETE, M.subprocess = previo, subprocess
        assert topes == {"colgada": 2, "rota": 2, "verde": 2}, "cada suite de paquete corre con el tope: %r" % topes
        ls = out.splitlines()
        assert codigo == 1 and ls[-1] == "suites en rojo: sql/colgada, sql/rota", (codigo, out, err)
        assert "suite del paquete verde argv=1" in ls, ls
        assert "RuntimeError: suite rota" in err, err
        assert "reglas: la suite .claude/reglas/paquetes/colgada/verificar.tests.py no termino en 2 s" in err.splitlines(), err


def test_test_no_corre_la_suite_de_un_paquete_enlazado_fuera_de_su_carpeta():
    with temporal() as raiz:
        instancia(raiz)
        paquete(raiz, "alfa", "sql", "ALF")
        carpeta = Path(raiz) / ".claude" / "reglas" / "paquetes" / "alfa"
        real = Path(raiz) / "alfa-real"
        shutil.move(str(carpeta), str(real))
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(real), str(carpeta))
        else:
            os.symlink(str(real), str(carpeta), target_is_directory=True)
        codigo, out, err = correr(["--test", "--raiz", str(raiz)])
        assert codigo == 1 and out.splitlines()[-1] == "suites en rojo: sql/alfa", (codigo, out, err)
        assert "suite del paquete alfa argv=1" not in out, out
        assert "reglas: .claude/reglas/paquetes/alfa: enlace o fuera de su carpeta, no se corre" in err.splitlines(), err


def test_calibrar_no_mira_el_lock():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/a.sql": "SELECT 1\n", ".claude/reglas/paquetes.json": "{roto"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 0 and "SQL-01: sin aciertos en 1 archivo" in out.splitlines(), (codigo, out, err)


REGISTRO = ".claude/registro/calibracion.json"
MODULO_CON_SEMBRADO = ('import collections\r\n'
                       '\r\n'
                       'Regla = collections.namedtuple("Regla", "id sembrado")\r\n'
                       'REGLAS = [Regla("SQL-01", "SELECT MAL;"), Regla("SQL-02", "SELECT NADIE_LO_VE;"), Regla("SQL-03", None)]\r\n'
                       '\r\n'
                       '\r\n'
                       'def verificar(ctx):\r\n'
                       '    if "BOOM" in ctx["texto"]:\r\n'
                       '        raise ValueError("explota")\r\n'
                       '    res = []\r\n'
                       '    for n, t in ctx["agregadas"]:\r\n'
                       '        if "MAL" in t:\r\n'
                       '            res.append({"id": "SQL-01", "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": "MAL", "mensaje": "m"})\r\n'
                       '        if "OJO" in t:\r\n'
                       '            res.append({"id": "SQL-03", "modo": "aviso", "severidad": "", "linea": n, "fragmento": None, "mensaje": "m"})\r\n'
                       '    return res\r\n')


def huella_de(texto):
    import hashlib
    return "sha256:" + hashlib.sha256(texto.encode("utf-8").replace(b"\r\n", b"\n")).hexdigest()


def registro(raiz):
    return json.loads((Path(raiz) / REGISTRO).read_text(encoding="utf-8"))


@contextlib.contextmanager
def git_aislado(base):
    vacio = Path(base) / "gitconfig-vacio"
    vacio.write_text("", encoding="utf-8")
    aislado = {"GIT_CONFIG_GLOBAL": str(vacio), "GIT_CONFIG_SYSTEM": str(vacio), "GIT_CONFIG_NOSYSTEM": "1"}
    previo = {clave: os.environ.get(clave) for clave in aislado}
    os.environ.update(aislado)
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def git_de_prueba(repo, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=str(repo),
                       capture_output=True, text=True, encoding="utf-8", env=M.entorno_git())
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def test_git_de_prueba_no_escribe_en_el_repo_del_hook_que_corre_la_suite():
    with temporal() as raiz, git_aislado(raiz):
        afuera, prueba = raiz / "afuera", raiz / "prueba"
        for repo in (afuera, prueba):
            repo.mkdir()
        git_de_prueba(afuera, "init", "-q")
        escribir(afuera, {"x.txt": "x\n"})
        git_de_prueba(afuera, "add", "-A")
        git_de_prueba(afuera, "commit", "-q", "-m", "afuera")
        del_hook = {"GIT_DIR": str(afuera / ".git"), "GIT_INDEX_FILE": str(afuera / ".git" / "index"), "GIT_WORK_TREE": str(afuera)}
        previo = {clave: os.environ.get(clave) for clave in del_hook}
        os.environ.update(del_hook)
        try:
            git_de_prueba(prueba, "init", "-q")
            escribir(prueba, {"y.txt": "y\n"})
            git_de_prueba(prueba, "add", "-A")
            git_de_prueba(prueba, "commit", "-q", "-m", "base")
        finally:
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor
        assert git_de_prueba(afuera, "log", "--format=%s") == "afuera", "un commit de fixture cayó en el repo del hook"
        assert git_de_prueba(prueba, "log", "--format=%s") == "base"


def test_guardar_escribe_la_calibracion_de_cada_regla_con_su_forma():
    import datetime
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT 1\n", "db/sub/b.sql": "SELECT MAL\nSELECT MAL\n", "db/c.sql": "-- OJO\n"})
        antes = datetime.date.today().isoformat()
        codigo, out, err = calibrar(raiz, "--guardar")
        despues = datetime.date.today().isoformat()
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines() == ["SQL-01: 2 aciertos en 1 de 3 archivos", "SQL-02: sin aciertos en 3 archivos", "SQL-03: 1 acierto en 1 de 3 archivos",
                                    "calibracion guardada en %s" % REGISTRO,
                                    "SQL-01 solo avisa: 2 aciertos en bloqueo en el corpus",
                                    "  grupo %s aciertos=2 archivos=1 confirmados=0: «MAL»" % grupo("MAL"),
                                    "SQL-02 solo avisa: no atrapa su sembrado",
                                    "SQL-03 solo avisa: sin sembrado"], out
        assert err.splitlines() == ["reglas: aviso, %s no esta en ningun repo declarado: el corpus queda registrado solo por "
                                    "su nombre (db)" % (Path(raiz) / "db")], err
        datos = registro(raiz)
        assert datos["version"] == 1 and list(datos["capas"]) == ["sql"], datos
        reglas = datos["capas"]["sql"]
        assert list(reglas) == ["SQL-01", "SQL-02", "SQL-03"], reglas
        comun = {"huella": huella_de(MODULO_CON_SEMBRADO), "archivos_del_corpus": 3, "corpus": {"repo": None, "commit": None, "ruta": "db"}}
        esperado = {"SQL-01": dict(comun, atrapa_su_sembrado=True, aciertos=2, aciertos_en_bloqueo=2),
                    "SQL-02": dict(comun, atrapa_su_sembrado=False, aciertos=0, aciertos_en_bloqueo=0),
                    "SQL-03": dict(comun, atrapa_su_sembrado=False, aciertos=1, aciertos_en_bloqueo=0)}
        for id_, datos_de_la_regla in esperado.items():
            assert {k: v for k, v in reglas[id_].items() if k != "fecha"} == datos_de_la_regla, (id_, reglas[id_])
            assert reglas[id_]["fecha"] in (antes, despues), reglas[id_]
        assert str(raiz) not in (Path(raiz) / REGISTRO).read_text(encoding="utf-8"), "nunca una ruta absoluta"


def modulo_con_ayudante(requiere):
    return MODULO_CON_SEMBRADO.replace(
        'Regla = collections.namedtuple("Regla", "id sembrado")\r\n'
        'REGLAS = [Regla("SQL-01", "SELECT MAL;"), Regla("SQL-02", "SELECT NADIE_LO_VE;"), Regla("SQL-03", None)]\r\n',
        'import types\r\n'
        'REGLAS = [types.SimpleNamespace(id="SQL-01", sembrado="SELECT MAL;", requiere=%s),\r\n'
        '          types.SimpleNamespace(id="SQL-02", sembrado="SELECT NADIE_LO_VE;", requiere=()),\r\n'
        '          types.SimpleNamespace(id="SQL-03", sembrado=None)]\r\n' % requiere)


def test_guardar_guarda_el_ayudante_que_declara_cada_regla_y_solo_ese():
    with temporal() as raiz:
        instancia(raiz, modulo=modulo_con_ayudante('("scriptdom",)'))
        (Path(raiz) / "db").mkdir()
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        reglas = registro(raiz)["capas"]["sql"]
        assert reglas["SQL-01"]["requiere"] == ["scriptdom"], reglas
        assert "requiere" not in reglas["SQL-02"] and "requiere" not in reglas["SQL-03"], reglas
        assert M.calibracion.que_requieren(M.calibracion.cargar(raiz), "scriptdom") == ["SQL-01"]


def test_guardar_no_escribe_con_un_ayudante_mal_escrito_y_sale_1():
    for requiere in ('"scriptdom"', '("otro",)', '("scriptdom", "scriptdom")'):
        with temporal() as raiz:
            instancia(raiz, modulo=modulo_con_ayudante(requiere))
            (Path(raiz) / "db").mkdir()
            codigo, out, err = calibrar(raiz, "--guardar")
            assert codigo == 1 and not (Path(raiz) / ".claude" / "registro").exists(), (requiere, codigo, out, err)
            assert "SQL-01" in err and "requiere" in err and "no se guarda la calibracion" in err, (requiere, err)


def test_guardar_con_corpus_limpio_o_vacio_deja_bloquear_a_la_regla_que_atrapa_su_sembrado():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        assert "SQL-01 puede bloquear" in out.splitlines(), out
        regla = registro(raiz)["capas"]["sql"]["SQL-01"]
        assert regla["archivos_del_corpus"] == 0 and regla["atrapa_su_sembrado"] is True and regla["aciertos_en_bloqueo"] == 0, regla


def test_guardar_con_un_repo_declarado_guarda_repo_commit_y_ruta_relativa():
    with temporal() as raiz, git_aislado(raiz):
        repo = Path(raiz) / "equipo" / "db"
        escribir(repo, {"src/sp/a.sql": "SELECT 1\n", "README.md": "x\n"})
        git_de_prueba(repo, "init", "-q")
        git_de_prueba(repo, "add", "-A")
        git_de_prueba(repo, "commit", "-q", "-m", "base")
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}},
                                                             "layers": {"sql": {"extensions": [".sql"], "repos": ["db"]}}}),
                        "workspace.local.json": json.dumps({"repos": {"db": {"path": str(repo)}}}), MODULO_RUTA: MODULO_CON_SEMBRADO})
        for carpeta, ruta in ((repo / "src" / "sp", "src/sp"), (repo, ".")):
            codigo, out, err = correr(["--calibrar", "sql", str(carpeta), "--raiz", str(raiz), "--guardar"])
            assert codigo == 0 and err == "", (carpeta, codigo, out, err)
            assert registro(raiz)["capas"]["sql"]["SQL-01"]["corpus"] == {"repo": "db", "commit": cabeza, "ruta": ruta}, registro(raiz)


def test_guardar_no_escribe_si_hubo_errores_y_sale_1():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT 1\n", "db/b.sql": "BOOM\n"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 1 and not (Path(raiz) / ".claude" / "registro").exists(), (codigo, out, err)
        assert "explota" in err and "no se guarda la calibracion" in err, err
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO.replace('"SELECT MAL;"', '"BOOM"'))
        escribir(raiz, {"db/a.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 1 and not (Path(raiz) / ".claude" / "registro").exists(), (codigo, out, err)
        assert "sembrado de SQL-01" in err and "explota" in err, err


def test_guardar_no_escribe_sin_REGLAS_y_sale_2():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO.replace("REGLAS = ", "_TODAS = "))
        escribir(raiz, {"db/a.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 2 and not (Path(raiz) / ".claude" / "registro").exists(), (codigo, out, err)
        assert out.splitlines() == ["SQL-01: 1 acierto en 1 de 1 archivo"], out
        assert "no declara REGLAS: no se guarda la calibracion" in err, err


def test_guardar_conserva_las_otras_capas_y_reemplaza_entera_la_suya():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        vieja = {"huella": "sha256:" + "c" * 64, "atrapa_su_sembrado": True, "aciertos": 0, "aciertos_en_bloqueo": 0,
                 "archivos_del_corpus": 9, "corpus": {"repo": None, "commit": None, "ruta": "docs"}, "fecha": "2026-01-02"}
        escribir(raiz, {REGISTRO: json.dumps({"version": 1, "capas": {"docs": {"DOC-01": vieja}, "sql": {"SQL-99": vieja}}})})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        capas = registro(raiz)["capas"]
        assert capas["docs"] == {"DOC-01": vieja} and sorted(capas["sql"]) == ["SQL-01", "SQL-02", "SQL-03"], capas


def test_guardar_con_el_registro_roto_no_escribe_y_sale_2():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        escribir(raiz, {REGISTRO: "{roto"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 2 and out == "" and REGISTRO in err, (codigo, out, err)
        assert (Path(raiz) / REGISTRO).read_text(encoding="utf-8") == "{roto"


def test_guardar_sin_calibrar_es_un_error_de_uso():
    with temporal() as raiz:
        instancia(raiz, suite=SUITE.replace("CODIGO", "0"))
        for argv in (["--guardar"], ["--test", "sql", "--guardar", "--raiz", str(raiz)]):
            codigo, out, err = correr(argv)
            assert codigo == 2 and out == "" and "--guardar" in err, (argv, codigo, out, err)


def test_sin_guardar_la_calibracion_no_cambia_ni_escribe_nada():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT MAL\n", "db/b.sql": "-- OJO\n"})
        codigo, out, err = calibrar(raiz, "--detalle")
        assert (codigo, out, err) == (0, "SQL-01: 1 acierto en 1 de 2 archivos\n  a.sql:1 MAL\nSQL-02: sin aciertos en 2 archivos\n"
                                         "SQL-03: 1 acierto en 1 de 2 archivos\n  b.sql:1\n", ""), (codigo, out, err)
        assert not (Path(raiz) / ".claude" / "registro").exists()


def test_la_ayuda_documenta_guardar():
    codigo, out, err = correr(["--help"])
    assert codigo == 0 and "--guardar" in out and "calibracion.json" in out, (codigo, out)


POR_REGLA = r'''import types


def _con(ctx, marca, id_):
    if "BOOM" + id_ in ctx["texto"]:
        raise ValueError("explota " + id_)
    return [{"id": id_, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": marca, "mensaje": "m"}
            for n, t in ctx["agregadas"] if marca in t]


def sql_01(ctx):
    return _con(ctx, "UNO", "SQL-01")


def sql_02(ctx):
    return _con(ctx, "DOS", "SQL-02")


REGLAS = (
    types.SimpleNamespace(id="SQL-01", sembrado="UNO", verificar=sql_01),
    types.SimpleNamespace(id="SQL-02", sembrado="DOS", verificar=sql_02),
)


def verificar(ctx):
    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]
'''
SIN_REPO = "reglas: aviso, %s no esta en ningun repo declarado: el corpus queda registrado solo por su nombre (db)"


def test_guardar_en_la_forma_por_regla_escribe_el_registro_de_siempre_con_la_huella_del_modulo_y_nada_mas():
    with temporal() as raiz:
        instancia(raiz, modulo=POR_REGLA)
        escribir(raiz, {"db/a.sql": "SELECT 1\n"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and err.splitlines() == [SIN_REPO % (Path(raiz) / "db")], (codigo, out, err)
        assert out.splitlines() == ["SQL-01: sin aciertos en 1 archivo", "SQL-02: sin aciertos en 1 archivo", "calibracion guardada en %s" % REGISTRO,
                                    "SQL-01 puede bloquear", "SQL-02 puede bloquear"], out
        datos = registro(raiz)
        assert M.calibracion.validar(datos) and list(datos) == ["version", "capas"] and datos["version"] == 1, datos
        assert all(list(regla) == list(M.calibracion.CLAVES_DE_UNA_REGLA) and regla["huella"] == huella_de(POR_REGLA)
                   for regla in datos["capas"]["sql"].values()), datos
        assert sorted(os.listdir(Path(raiz) / ".claude" / "registro")) == ["calibracion.json"], "el registro no suma archivos"


def test_calibrar_en_la_forma_por_regla_cada_regla_ve_su_ctx_y_un_generador_falla_como_en_el_hook():
    with temporal() as raiz:
        instancia(raiz, modulo=POR_REGLA.replace("def sql_01(ctx):\n", 'def sql_01(ctx):\n    ctx["agregadas"] = []\n'))
        escribir(raiz, {"db/a.sql": "x DOS\n"})
        assert calibrar(raiz) == (0, "SQL-01: sin aciertos en 1 archivo\nSQL-02: 1 acierto en 1 de 1 archivo\n", ""), \
            "lo que sql_01 le hace a su ctx no lo ve sql_02"
    with temporal() as raiz:
        instancia(raiz, modulo=POR_REGLA.replace('return _con(ctx, "DOS", "SQL-02")', 'return (h for h in _con(ctx, "DOS", "SQL-02"))'))
        escribir(raiz, {"db/a.sql": "x DOS\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1 and err.splitlines() == ["reglas: SQL-02: a.sql: TypeError: devolvió generator y no una lista ni una tupla"], \
            (codigo, out, err)
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 1 and out.splitlines()[-1] == "SQL-02 solo avisa: falló al calibrar y no se guardó", (codigo, out, err)


def test_una_regla_que_revienta_al_calibrar_no_frena_a_las_demas_se_guardan_ellas_y_se_nombra_la_que_fallo():
    casos = (("en el corpus", POR_REGLA, "reglas: SQL-02: b.sql: ValueError: explota SQL-02"),
             ("en su sembrado", POR_REGLA.replace('sembrado="DOS"', 'sembrado="BOOMSQL-02"'),
              "reglas: SQL-02: sembrado de SQL-02: ValueError: explota SQL-02"))
    for que, modulo, error in casos:
        with temporal() as raiz:
            instancia(raiz, modulo=modulo)
            escribir(raiz, {"db/a.sql": "SELECT 1\n", "db/b.sql": "BOOMSQL-02\n" if que == "en el corpus" else "SELECT 2\n"})
            codigo, out, err = calibrar(raiz, "--guardar")
            assert codigo == 1, (que, codigo, out, err)
            assert error in err.splitlines() and "no se guarda la calibracion" not in err, (que, err)
            assert out.splitlines()[-3:] == ["calibracion guardada en %s" % REGISTRO, "SQL-01 puede bloquear",
                                             "SQL-02 solo avisa: falló al calibrar y no se guardó"], (que, out)
            assert list(registro(raiz)["capas"]["sql"]) == ["SQL-01"], (que, registro(raiz))
    with temporal() as raiz:
        instancia(raiz, modulo=POR_REGLA)
        escribir(raiz, {"db/b.sql": "BOOMSQL-02\n"})
        codigo, out, err = calibrar(raiz)
        assert codigo == 1 and out.splitlines() == ["SQL-01: sin aciertos en 1 archivo", "SQL-02: sin aciertos en 1 archivo"], (codigo, out, err)
        assert err.splitlines() == ["reglas: SQL-02: b.sql: ValueError: explota SQL-02"], err
        assert not (Path(raiz) / ".claude" / "registro").exists()


MODULO_DE_PAQUETE = ('import types\n'
                     '\n'
                     'REGLA = types.SimpleNamespace(id="%(id)s", sembrado=%(sembrado)r)\n'
                     'REGLAS = (REGLA,)\n'
                     '\n'
                     '\n'
                     'def verificar(ctx):\n'
                     '    return [{"id": REGLA.id, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": "MALO", "mensaje": "m"}\n'
                     '            for n, t in ctx["agregadas"] if "MALO" in t]\n')


def paquete_con_reglas(raiz, nombre, capa, prefijo, modulo=None, sembrado="SELECT MALO;"):
    carpeta = ".claude/reglas/paquetes/%s/" % nombre
    escribir(raiz, {carpeta + "verificar.py": modulo or MODULO_DE_PAQUETE % {"id": prefijo + "-01", "sembrado": sembrado},
                    carpeta + "odd-ws-paquete.json": json.dumps({"formato": 1, "nombre": nombre, "prefijo": prefijo, "odd_ws_api": 1,
                                                                 "descripcion": ""})})
    lock = Path(raiz) / ".claude" / "reglas" / "paquetes.json"
    datos = json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else {"version": 1, "paquetes": {}}
    huella = M.paquetes.huella(str(Path(raiz) / carpeta))
    datos["paquetes"][nombre] = {"capa": capa, "prefijo": prefijo, "fuente": "https://example.com/%s.git" % nombre,
                                 "etiqueta": "v1.0.0", "commit": "b" * 40, "huella": huella}
    escribir(raiz, {".claude/reglas/paquetes.json": json.dumps(datos)})
    return huella


def test_guardar_calibra_tambien_los_paquetes_de_la_capa_aparte_de_la_capa():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT 1\n", "db/b.sql": "SELECT MAL\nSELECT MALO\n"})
        huella = paquete_con_reglas(raiz, "zeta", "sql", "ZET", sembrado="SELECT NADA;")
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        paquete_con_reglas(raiz, "de-docs", "docs", "DOC")
        codigo, out, err = calibrar(raiz, "--guardar", "--detalle")
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines() == ["SQL-01: 2 aciertos en 1 de 2 archivos", "  b.sql:1 MAL", "  b.sql:2 MAL", "SQL-02: sin aciertos en 2 archivos",
                                    "SQL-03: sin aciertos en 2 archivos",
                                    "== sql/alfa: .claude/reglas/paquetes/alfa/verificar.py", "ALF-01: 1 acierto en 1 de 2 archivos", "  b.sql:2 MALO",
                                    "== sql/zeta: .claude/reglas/paquetes/zeta/verificar.py", "ZET-01: 1 acierto en 1 de 2 archivos", "  b.sql:2 MALO",
                                    "calibracion guardada en %s" % REGISTRO,
                                    "SQL-01 solo avisa: 2 aciertos en bloqueo en el corpus",
                                    "  grupo %s aciertos=2 archivos=1 confirmados=0: «MAL»" % grupo("MAL"),
                                    "SQL-02 solo avisa: no atrapa su sembrado",
                                    "SQL-03 solo avisa: sin sembrado",
                                    "ALF-01 solo avisa: 1 aciertos en bloqueo en el corpus",
                                    "ZET-01 solo avisa: no atrapa su sembrado"], out
        datos = registro(raiz)
        assert list(datos) == ["version", "capas", "paquetes"] and list(datos["capas"]) == ["sql"], datos
        assert list(datos["paquetes"]) == ["sql"] and list(datos["paquetes"]["sql"]) == ["alfa", "zeta"], "solo los de la capa"
        zeta = datos["paquetes"]["sql"]["zeta"]["ZET-01"]
        capa = datos["capas"]["sql"]["SQL-01"]
        assert zeta["huella"] == huella != capa["huella"], "la huella de un paquete es la de su lock"
        assert (zeta["corpus"], zeta["archivos_del_corpus"], zeta["fecha"]) == (capa["corpus"], 2, capa["fecha"]), zeta
        assert (zeta["atrapa_su_sembrado"], zeta["aciertos"], zeta["aciertos_en_bloqueo"]) == (False, 1, 1), zeta
        assert datos["paquetes"]["sql"]["alfa"]["ALF-01"]["atrapa_su_sembrado"] is True


def test_guardar_con_un_corpus_limpio_deja_bloquear_al_paquete_que_atrapa_su_sembrado():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and out.splitlines()[-1] == "ALF-01 puede bloquear", (codigo, out, err)


SI_UN_ACIERTO_PIDE = "puede bloquear si un acierto pide bloqueo; su sembrado no pide bloqueo"


def test_guardar_dice_que_una_regla_cuyo_sembrado_no_pide_bloqueo_bloquea_solo_si_un_acierto_lo_pide():
    modulo = MODULO_CON_SEMBRADO.replace('Regla("SQL-03", None)', 'Regla("SQL-03", "-- OJO")')
    with temporal() as raiz:
        instancia(raiz, modulo=modulo)
        escribir(raiz, {"db/a.sql": "SELECT 1\n", "db/c.sql": "-- OJO\n"})
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        for nombre, prefijo, modo in (("beta", "BET", "aviso"), ("gamma", "GAM", "bloquear")):
            paquete_con_reglas(raiz, nombre, "sql", prefijo, modulo=(MODULO_DE_PAQUETE % {"id": prefijo + "-01", "sembrado": "SELECT MALO;"})
                               .replace('"modo": "bloqueo"', '"modo": "%s"' % modo))
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and err.splitlines() == [SIN_REPO % (Path(raiz) / "db")], (codigo, out, err)
        assert out.splitlines()[-7:] == ["calibracion guardada en %s" % REGISTRO, "SQL-01 puede bloquear",
                                         "SQL-02 solo avisa: no atrapa su sembrado", "SQL-03 " + SI_UN_ACIERTO_PIDE,
                                         "ALF-01 puede bloquear", "BET-01 " + SI_UN_ACIERTO_PIDE, "GAM-01 " + SI_UN_ACIERTO_PIDE], out
        datos = registro(raiz)
        sql_03, bet_01 = datos["capas"]["sql"]["SQL-03"], datos["paquetes"]["sql"]["beta"]["BET-01"]
        assert (sql_03["atrapa_su_sembrado"], sql_03["aciertos"], sql_03["aciertos_en_bloqueo"]) == (True, 1, 0), sql_03
        assert (bet_01["atrapa_su_sembrado"], bet_01["aciertos"], bet_01["aciertos_en_bloqueo"]) == (True, 0, 0), bet_01
        ruta = str(Path(raiz) / MODULO_RUTA)
        fuente = M.calibracion.fuente_del_modulo("sql", M.cargar_por_ruta(ruta, "reglas_pide_aviso"), ruta)
        aviso = {"id": "SQL-03", "modo": "aviso", "severidad": "", "linea": 1, "fragmento": None, "mensaje": "m"}
        bloqueo = {"id": "SQL-01", "modo": "bloqueo", "severidad": "", "linea": 1, "fragmento": "MAL", "mensaje": "m"}
        assert M.calibracion.aplicar([(fuente, [aviso, bloqueo])], raiz, {}) == [aviso, bloqueo], \
            "SQL-01 bloquea, como dice su línea, y un acierto de SQL-03 que pide aviso avisa"
        assert M.calibracion.aplicar([(fuente, [dict(aviso, modo="bloqueo")])], raiz, {}) == [dict(aviso, modo="bloqueo")], \
            "un acierto de SQL-03 que pide bloqueo bloquea: el modo lo elige el módulo en cada hallazgo"
        invalido = M.calibracion.aplicar([(fuente, [dict(bloqueo, modo="bloquear")])], raiz, {})
        assert invalido[0]["modo"] == "aviso" and invalido[0]["aviso_por"]["motivo"] == "modo inválido", invalido


POR_ACIERTO = r'''import types


def _con(ctx, id_, marca, modo):
    return [{"id": id_, "modo": modo(t), "severidad": "CRITICAL", "linea": n, "fragmento": marca, "mensaje": "es " + marca}
            for n, t in ctx["agregadas"] if marca in t]


def sql_01(ctx):
    return _con(ctx, "SQL-01", "MALO", lambda t: "bloqueo" if "BLOQ" in t else "aviso")


def sql_02(ctx):
    return _con(ctx, "SQL-02", "RARO", lambda t: "bloqueo" if "BLOQ" in t else "bloquear")


def sql_03(ctx):
    return _con(ctx, "SQL-03", "OJO", lambda t: "aviso")


REGLAS = (types.SimpleNamespace(id="SQL-01", sembrado="x = MALO;", verificar=sql_01),
          types.SimpleNamespace(id="SQL-02", sembrado="x = RARO;", verificar=sql_02),
          types.SimpleNamespace(id="SQL-03", sembrado="x = OJO;", verificar=sql_03))


def verificar(ctx):
    return [h for regla in REGLAS for h in regla.verificar(ctx)]
'''


def correr_el_hook(raiz, ruta):
    import verificar_capa as V
    plazos = [(modulo, nombre) for modulo, nombre in ((V, "TIMEOUT_GIT"), (V.porque, "PLAZO"), (V.entregas, "PLAZO_DEL_INICIO"),
                                                       (V.disparos, "TIMEOUT_GIT")) if hasattr(modulo, nombre)]
    previos = [getattr(modulo, nombre) for modulo, nombre in plazos]
    for modulo, nombre in plazos:
        setattr(modulo, nombre, 120)
    try:
        evento = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "session_id": "s1", "tool_input": {"file_path": str(ruta)}}
        codigo, out, err = V.correr(evento, raiz=str(raiz), plazo=240)
    finally:
        for (modulo, nombre), valor in zip(plazos, previos):
            setattr(modulo, nombre, valor)
    return codigo, out if isinstance(out, str) else out.decode("utf-8"), err if isinstance(err, str) else err.decode("utf-8")


def test_la_linea_de_una_regla_que_elige_el_modo_por_acierto_dice_lo_mismo_que_hace_el_hook():
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\n"}) as (raiz, repo, _):
        instancia_con_el_repo(raiz, repo, POR_ACIERTO)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[-3:] == ["SQL-01 " + SI_UN_ACIERTO_PIDE, "SQL-02 " + SI_UN_ACIERTO_PIDE, "SQL-03 " + SI_UN_ACIERTO_PIDE], out
        assert {id_: (r["atrapa_su_sembrado"], r["aciertos_en_bloqueo"]) for id_, r in registro(raiz)["capas"]["sql"].items()} == \
            {"SQL-01": (True, 0), "SQL-02": (True, 0), "SQL-03": (True, 0)}, registro(raiz)
        for nombre, texto, id_ in (("n.sql", "SELECT MALO BLOQ\n", "SQL-01"), ("r.sql", "SELECT RARO BLOQ\n", "SQL-02")):
            escribir(repo, {"src/sp/" + nombre: texto})
            codigo, out, err = correr_el_hook(raiz, repo / "src" / "sp" / nombre)
            assert codigo == 2 and "- línea 1, «" in err and "(%s)" % id_ in err, (nombre, codigo, out, err)
        escribir(repo, {"src/sp/o.sql": "SELECT MALO\nSELECT RARO\nSELECT OJO BLOQ\n"})
        codigo, out, err = correr_el_hook(raiz, repo / "src" / "sp" / "o.sql")
        contexto = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert codigo == 0 and all("(SQL-0%d)" % n in contexto for n in (1, 2, 3)), (codigo, out, err)


def test_guardar_de_una_capa_sin_modulo_propio_calibra_solo_sus_paquetes():
    with temporal() as raiz:
        instancia(raiz, modulo=None)
        (Path(raiz) / "db").mkdir()
        vieja = {"huella": "sha256:" + "c" * 64, "atrapa_su_sembrado": True, "aciertos": 0, "aciertos_en_bloqueo": 0,
                 "archivos_del_corpus": 9, "corpus": {"repo": None, "commit": None, "ruta": "db"}, "fecha": "2026-01-02"}
        escribir(raiz, {REGISTRO: json.dumps({"version": 1, "capas": {"sql": {"SQL-01": vieja}, "docs": {"DOC-01": vieja}}})})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert (codigo, out) == (2, ""), "sin módulo ni paquetes sigue siendo un error de entorno: %r" % ((codigo, out, err),)
        assert err == "reglas: la capa sql no tiene modulo: no existe .claude/reglas/verificar_sql.py\n", err
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines() == ["== sql/alfa: .claude/reglas/paquetes/alfa/verificar.py", "ALF-01: sin aciertos en 0 archivos",
                                    "calibracion guardada en %s" % REGISTRO, "ALF-01 puede bloquear"], out
        datos = registro(raiz)
        assert datos["capas"] == {"docs": {"DOC-01": vieja}}, "la capa sin módulo no deja reglas propias calibradas"
        assert list(datos["paquetes"]["sql"]) == ["alfa"], datos
        codigo, out, err = calibrar(raiz)
        assert (codigo, out) == (2, "") and "no tiene modulo" in err, "sin --guardar, --calibrar no cambia"


def test_guardar_no_escribe_si_un_paquete_no_coincide_con_su_lock_o_revienta():
    rotos = {
        "editado": None,
        "revienta": "REGLAS = ()\ndef verificar(ctx):\n    raise ValueError('explota el paquete')\n",
        "sale": "import sys\nREGLAS = ()\ndef verificar(ctx):\n    sys.exit(3)\n",
        "no-carga": "def verificar(ctx) roto\n",
        "ajeno": "REGLAS = ()\ndef verificar(ctx):\n    return [{'id': 'SQL-01', 'modo': 'bloqueo', 'mensaje': 'm'}]\n",
    }
    for nombre, modulo in rotos.items():
        with temporal() as raiz:
            instancia(raiz, modulo=MODULO_CON_SEMBRADO)
            escribir(raiz, {"db/a.sql": "SELECT 1\n"})
            paquete_con_reglas(raiz, nombre, "sql", "ROT", modulo=modulo)
            if modulo is None:
                escribir(raiz, {".claude/reglas/paquetes/editado/verificar.py": MODULO_DE_PAQUETE % {"id": "ROT-01", "sembrado": "x"}})
            codigo, out, err = calibrar(raiz, "--guardar")
            assert codigo == 1 and not (Path(raiz) / ".claude" / "registro").exists(), (nombre, codigo, out, err)
            assert "paquete %s" % nombre in err and "no se guarda la calibracion" in err, (nombre, err)
            assert modulo is not None or "reglas: paquete editado: no coincide con la huella de su lock" in err, err


def test_guardar_con_el_lock_roto_es_error_de_entorno_y_sin_guardar_lo_ignora():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        escribir(raiz, {".claude/reglas/paquetes.json": "{roto"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 2 and out == "" and err.startswith("reglas: .claude/reglas/paquetes.json roto: "), (codigo, out, err)
        assert not (Path(raiz) / ".claude" / "registro").exists()
        assert calibrar(raiz)[0] == 0


def test_calibrar_sin_guardar_no_corre_los_paquetes():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT MALO\n"})
        sin_paquetes = calibrar(raiz, "--detalle")
        paquete_con_reglas(raiz, "alfa", "sql", "ALF", modulo="raise SystemExit(9)\n")
        assert calibrar(raiz, "--detalle") == sin_paquetes == (0, "SQL-01: 1 acierto en 1 de 1 archivo\n  a.sql:1 MAL\nSQL-02: sin aciertos en 1 archivo\n"
                                                               "SQL-03: sin aciertos en 1 archivo\n", ""), sin_paquetes
        assert not (Path(raiz) / ".claude" / "registro").exists()


def test_guardar_un_paquete_sin_REGLAS_no_se_calibra_y_lo_dice():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        escribir(raiz, {"db/a.sql": "SELECT MALO\n"})
        paquete_con_reglas(raiz, "alfa", "sql", "ALF", modulo=(MODULO_DE_PAQUETE % {"id": "ALF-01", "sembrado": "x"}).replace("REGLAS = (REGLA,)", "_TODAS = (REGLA,)"))
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        assert "ALF-01: 1 acierto en 1 de 1 archivo" in out.splitlines() and not any(l.startswith("ALF-01 ") and "avisa" in l for l in out.splitlines()), out
        assert "reglas: el paquete alfa no declara REGLAS: no se calibra, y sus reglas solo avisan" in err.splitlines(), err
        assert "paquetes" not in registro(raiz), registro(raiz)


def test_guardar_dice_que_una_regla_disputada_solo_avisa_y_no_toca_la_disputa():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        disputa = "Abre: Ana\nBloqueo: ALF-01 en a.sql\nPor qué: falso positivo\n"
        escribir(raiz, {".claude/registro/disputas/ALF-01.md": disputa, ".claude/registro/disputas/SQL-01.md": disputa})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0, (codigo, out, err)
        ls = out.splitlines()
        assert "SQL-01 solo avisa: disputada (.claude/registro/disputas/SQL-01.md)" in ls, ls
        assert ls[-1] == "ALF-01 solo avisa: disputada (.claude/registro/disputas/ALF-01.md)", ls
        assert sorted(os.listdir(Path(raiz) / ".claude" / "registro" / "disputas")) == ["ALF-01.md", "SQL-01.md"]
        assert registro(raiz)["paquetes"]["sql"]["alfa"]["ALF-01"]["atrapa_su_sembrado"] is True, "la calibración se guarda igual"
        shutil.rmtree(Path(raiz) / ".claude" / "registro" / "disputas")
        escribir(raiz, {".claude/registro/disputas": "no soy una carpeta"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and out.splitlines()[-1] == "ALF-01 solo avisa: .claude/registro/disputas no se puede leer", (codigo, out, err)


MODULO_CON_RUTAS = ('import types\n'
                    '\n'
                    'MIGRACION = types.SimpleNamespace(id="SQL-01", sembrado=%(migracion)r)\n'
                    'VISTA = types.SimpleNamespace(id="SQL-02", sembrado=%(vista)r)\n'
                    'REGLAS = (MIGRACION, VISTA)\n'
                    '\n'
                    '\n'
                    'def verificar(ctx):\n'
                    '    res = []\n'
                    '    for n, t in ctx["agregadas"]:\n'
                    '        if "DROP" in t and ctx["relativa"].startswith("Migrations/") and ctx["relativa"].endswith(".sql"):\n'
                    '            res.append({"id": MIGRACION.id, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": None, "mensaje": "m"})\n'
                    '        if "MALO" in t and ctx["relativa"].endswith(".vista"):\n'
                    '            res.append({"id": VISTA.id, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": None, "mensaje": "m"})\n'
                    '    return res\n')
CAPAS_CON_DOS_EXTENSIONES = {"sql": {"extensions": [".sql", ".vista"]}}
SEMBRADOS_CON_RUTA = {"migracion": {"ruta": "Migrations/0001_alta.sql", "texto": "DROP TABLE t;\n"},
                      "vista": {"ruta": "Views/lista.vista", "texto": "<p>MALO</p>\n"}}


def test_guardar_una_regla_con_alcance_por_ruta_o_por_extension_atrapa_su_sembrado_con_ruta():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_RUTAS % {"migracion": "DROP TABLE t;", "vista": "<p>MALO</p>"}, capas=CAPAS_CON_DOS_EXTENSIONES)
        (Path(raiz) / "db").mkdir()
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and out.splitlines()[-2:] == ["SQL-01 solo avisa: no atrapa su sembrado",
                                                         "SQL-02 solo avisa: no atrapa su sembrado"], (codigo, out, err)
        instancia(raiz, modulo=MODULO_CON_RUTAS % SEMBRADOS_CON_RUTA, capas=CAPAS_CON_DOS_EXTENSIONES)
        escribir(raiz, {"db/Migrations/0002.sql": "SELECT 1;\n", "db/Views/b.vista": "<p>bien</p>\n", "db/a.sql": "DROP TABLE x;\n"})
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and out.splitlines() == ["SQL-01: sin aciertos en 3 archivos", "SQL-02: sin aciertos en 3 archivos",
                                                    "calibracion guardada en %s" % REGISTRO,
                                                    "SQL-01 puede bloquear", "SQL-02 puede bloquear"], (codigo, out, err)
        reglas = registro(raiz)["capas"]["sql"]
        assert reglas["SQL-01"]["atrapa_su_sembrado"] is True and reglas["SQL-02"]["atrapa_su_sembrado"] is True, reglas
        assert reglas["SQL-01"]["archivos_del_corpus"] == 3, reglas


def test_guardar_el_sembrado_con_ruta_le_llega_al_modulo_como_un_archivo_nuevo_del_repo_con_esa_ruta():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO.replace('REGLAS = [Regla("SQL-01", _mal)',
                                              'REGLAS = [Regla("SQL-01", _mal, {"ruta": "Migrations/0001.sql", "texto": "SELECT MAL\\n"})'
                                              ).replace('"id funcion"', '"id funcion sembrado", defaults=(None,)'))
        (Path(raiz) / "db").mkdir()
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and "SQL-01 " + SI_UN_ACIERTO_PIDE in out.splitlines(), (codigo, out, err)
        ctx = [e["ctx"] for e in traza(raiz) if e["evento"] == "verificar"][-1]
        assert ctx["ruta"] == os.path.join(os.path.abspath(Path(raiz) / "db"), "Migrations", "0001.sql"), ctx["ruta"]
        assert {k: ctx[k] for k in ("relativa", "relativa_repo", "origen", "capa", "texto", "es_nuevo", "agregadas", "limite")} == {
            "relativa": "Migrations/0001.sql", "relativa_repo": "Migrations/0001.sql", "origen": "repo", "capa": "sql",
            "texto": "SELECT MAL\n", "es_nuevo": True, "agregadas": [[1, "SELECT MAL"]], "limite": None}, ctx


def test_guardar_un_sembrado_de_texto_llega_igual_que_antes():
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO.replace('REGLAS = [Regla("SQL-01", _mal)', 'REGLAS = [Regla("SQL-01", _mal, "SELECT MAL")'
                                              ).replace('"id funcion"', '"id funcion sembrado", defaults=(None,)'))
        (Path(raiz) / "db").mkdir()
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 0 and "SQL-01 " + SI_UN_ACIERTO_PIDE in out.splitlines(), (codigo, out, err)
        ctx = [e["ctx"] for e in traza(raiz) if e["evento"] == "verificar"][-1]
        assert ctx["ruta"] == os.path.join(os.path.abspath(Path(raiz) / "db"), "sembrado.sql"), ctx["ruta"]
        assert (ctx["relativa"], ctx["relativa_repo"], ctx["origen"], ctx["bytes"]) == ("sembrado.sql", "sembrado.sql", "repo",
                                                                                         b"SELECT MAL".hex()), ctx


def test_guardar_un_sembrado_con_ruta_invalido_es_lo_mismo_que_no_tenerlo():
    invalidos = ({"ruta": "/Migrations/a.sql", "texto": "DROP TABLE t;"}, {"ruta": "../a.sql", "texto": "DROP TABLE t;"},
                 {"ruta": "Migrations/a.sql", "texto": ""}, {"ruta": "", "texto": "DROP TABLE t;"}, {"texto": "DROP TABLE t;"},
                 {"ruta": "Migrations/a.sql", "texto": 3})
    for sembrado in invalidos:
        with temporal() as raiz:
            instancia(raiz, modulo=MODULO_CON_RUTAS % dict(SEMBRADOS_CON_RUTA, migracion=sembrado), capas=CAPAS_CON_DOS_EXTENSIONES)
            (Path(raiz) / "db").mkdir()
            codigo, out, err = calibrar(raiz, "--guardar")
            assert codigo == 0 and out.splitlines()[-2:] == ["SQL-01 solo avisa: sin sembrado", "SQL-02 puede bloquear"], (sembrado, codigo, out, err)
            assert registro(raiz)["capas"]["sql"]["SQL-01"]["atrapa_su_sembrado"] is False, sembrado


INCIDENTE = "SELECT 1\nSELECT MAL\nSELECT 2\n"


@contextlib.contextmanager
def repo_con_incidente():
    with temporal() as raiz, git_aislado(raiz):
        repo = Path(raiz) / "equipo" / "db"
        escribir(repo, {"src/sp/pedidos.sql": INCIDENTE})
        git_de_prueba(repo, "init", "-q")
        git_de_prueba(repo, "add", "-A")
        git_de_prueba(repo, "commit", "-q", "-m", "el incidente")
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": "SELECT 1\nSELECT 2\n"})
        yield raiz, repo, cabeza


def instancia_con_el_repo(raiz, repo, modulo):
    escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}},
                                                         "layers": {"sql": {"extensions": [".sql"], "repos": ["db"]}}}),
                    "workspace.local.json": json.dumps({"repos": {"db": {"path": str(repo)}}}), MODULO_RUTA: modulo})


def con_sembrado(sembrado):
    return MODULO_CON_SEMBRADO.replace('Regla("SQL-01", "SELECT MAL;")', 'Regla("SQL-01", %r)' % (sembrado,))


def calibrar_el_repo(raiz, repo):
    return correr(["--calibrar", "sql", str(repo / "src" / "sp"), "--raiz", str(raiz), "--guardar"])


def test_guardar_un_sembrado_con_la_ubicacion_del_incidente_le_pasa_a_la_regla_esas_lineas_leidas_de_git():
    with repo_con_incidente() as (raiz, repo, cabeza):
        ubicacion = "db:src/sp/pedidos.sql@%s:2-3" % cabeza[:7]
        instancia_con_el_repo(raiz, repo, MODULO.replace('REGLAS = [Regla("SQL-01", _mal)', 'REGLAS = [Regla("SQL-01", _mal, %r)'
                                                         % {"ubicacion": ubicacion}).replace('"id funcion"', '"id funcion sembrado", defaults=(None,)'))
        codigo, out, err = calibrar_el_repo(raiz, repo)
        assert codigo == 0 and err == "" and "SQL-01 " + SI_UN_ACIERTO_PIDE in out.splitlines(), (codigo, out, err)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["atrapa_su_sembrado"] is True, registro(raiz)
        ctx = [e["ctx"] for e in traza(raiz) if e["evento"] == "verificar"][-1]
        assert ctx["ruta"] == os.path.join(os.path.abspath(repo / "src" / "sp"), "src", "sp", "pedidos.sql"), ctx["ruta"]
        assert {k: ctx[k] for k in ("relativa", "relativa_repo", "origen", "capa", "texto", "es_nuevo", "agregadas", "limite")} == {
            "relativa": "src/sp/pedidos.sql", "relativa_repo": "src/sp/pedidos.sql", "origen": "repo", "capa": "sql",
            "texto": "SELECT MAL\nSELECT 2\n", "es_nuevo": True, "agregadas": [[1, "SELECT MAL"], [2, "SELECT 2"]], "limite": None}, ctx


def test_guardar_un_sembrado_con_una_ubicacion_que_la_regla_no_atrapa_no_la_deja_bloquear():
    with repo_con_incidente() as (raiz, repo, cabeza):
        instancia_con_el_repo(raiz, repo, con_sembrado({"ubicacion": "db:src/sp/pedidos.sql@%s:3-3" % cabeza}))
        codigo, out, err = calibrar_el_repo(raiz, repo)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines()[-3:] == ["SQL-01 solo avisa: no atrapa su sembrado", "SQL-02 solo avisa: no atrapa su sembrado",
                                         "SQL-03 solo avisa: sin sembrado"], out
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["atrapa_su_sembrado"] is False, registro(raiz)


def test_guardar_una_lista_de_sembrados_atrapa_solo_si_la_regla_los_atrapa_todos_y_nombra_los_que_no():
    with repo_con_incidente() as (raiz, repo, cabeza):
        incidente, al_lado = ("db:src/sp/pedidos.sql@%s:%s" % (cabeza, rango) for rango in ("2-2", "3-3"))
        casos = (
            (["SELECT MAL;", {"ruta": "Migrations/0001.sql", "texto": "SELECT MAL;"}, {"ubicacion": incidente}], True, "SQL-01 puede bloquear"),
            (["SELECT MAL;", {"ubicacion": incidente}, {"ubicacion": al_lado}], False,
             "SQL-01 solo avisa: no atrapa 1 de sus 3 sembrados: el 3 (%s)" % al_lado),
            (["SELECT 1;", {"ruta": "Migrations/0001.sql", "texto": "SELECT 1;"}, {"ubicacion": incidente}], False,
             "SQL-01 solo avisa: no atrapa 2 de sus 3 sembrados: el 1 (texto), el 2 (Migrations/0001.sql)"),
            ([{"ubicacion": al_lado}], False, "SQL-01 solo avisa: no atrapa su sembrado"),
        )
        for sembrado, atrapa, veredicto in casos:
            instancia_con_el_repo(raiz, repo, con_sembrado(sembrado))
            codigo, out, err = calibrar_el_repo(raiz, repo)
            assert codigo == 0 and err == "", (sembrado, codigo, out, err)
            assert veredicto in out.splitlines(), (sembrado, out)
            assert registro(raiz)["capas"]["sql"]["SQL-01"]["atrapa_su_sembrado"] is atrapa, (sembrado, registro(raiz))


def test_guardar_con_la_ubicacion_en_un_repo_no_declarado_o_un_blob_ilegible_da_error_y_no_escribe():
    with repo_con_incidente() as (raiz, repo, cabeza):
        instancia_con_el_repo(raiz, repo, MODULO_CON_SEMBRADO)
        codigo, out, err = calibrar_el_repo(raiz, repo)
        assert codigo == 0, (codigo, out, err)
        previo = (Path(raiz) / REGISTRO).read_bytes()
        casos = {
            "otro:src/sp/pedidos.sql@%s:2-2" % cabeza: "el repo 'otro' no está en workspace.config.json (repos: db)",
            "db:src/sp/pedidos.sql@1234567:2-2": "git no pudo leer src/sp/pedidos.sql en 1234567 en el repo db",
            "db:src/sp/otro.sql@%s:2-2" % cabeza: "git no pudo leer src/sp/otro.sql en %s en el repo db" % cabeza,
            "db:src/sp/pedidos.sql@%s:3-9" % cabeza: "src/sp/pedidos.sql no llega a la línea 9 en %s" % cabeza,
        }
        for ubicacion, motivo in casos.items():
            instancia_con_el_repo(raiz, repo, con_sembrado({"ubicacion": ubicacion}))
            codigo, out, err = calibrar_el_repo(raiz, repo)
            assert codigo == 1 and (Path(raiz) / REGISTRO).read_bytes() == previo, (ubicacion, codigo, out, err)
            assert "reglas: sembrado de SQL-01: ubicacion '%s': %s" % (ubicacion, motivo) in err.splitlines(), (ubicacion, err)
            assert err.splitlines()[-1] == "reglas: hubo errores, asi que no se guarda la calibracion", (ubicacion, err)
        instancia_con_el_repo(raiz, repo, MODULO_CON_SEMBRADO)
        ajena = "otro:src/a.sql@%s:1-1" % cabeza
        paquete_con_reglas(raiz, "alfa", "sql", "ALF", sembrado={"ubicacion": ajena})
        codigo, out, err = calibrar_el_repo(raiz, repo)
        assert codigo == 1 and (Path(raiz) / REGISTRO).read_bytes() == previo, (codigo, out, err)
        assert ("reglas: paquete alfa: sembrado de ALF-01: ubicacion '%s': el repo 'otro' no está en workspace.config.json (repos: db)"
                % ajena) in err.splitlines(), err


PLANTILLA_DE_LA_SUITE = AQUI.parent / "plantillas" / "reglas" / "verificar.tests.py"


def test_la_suite_de_la_plantilla_acepta_las_tres_formas_y_la_lista_y_comprueba_que_la_regla_atrapa_sus_textos():
    casos = {
        "los dos atrapan": ({"migracion": "DROP en Migrations", "vista": SEMBRADOS_CON_RUTA["vista"]}, 0, None),
        "solo rutas": (SEMBRADOS_CON_RUTA, 0, None),
        "texto que no atrapa": ({"migracion": "DROP TABLE t;", "vista": SEMBRADOS_CON_RUTA["vista"]}, 1, "SQL-01 no atrapa su sembrado"),
        "ruta que no atrapa": ({"migracion": {"ruta": "Otros/0001.sql", "texto": "DROP TABLE t;"}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                               "SQL-01 no atrapa su sembrado"),
        "ruta absoluta": ({"migracion": {"ruta": "/Migrations/0001.sql", "texto": "DROP TABLE t;"}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                          "la ruta del sembrado de SQL-01"),
        "texto vacio": ({"migracion": {"ruta": "Migrations/0001.sql", "texto": " "}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                        "el texto del sembrado de SQL-01"),
        "clave de mas": ({"migracion": dict(SEMBRADOS_CON_RUTA["migracion"], otra=1), "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                         "el sembrado de SQL-01 lleva solo ruta y texto"),
        "ubicacion": ({"migracion": {"ubicacion": "db:Migrations/0001.sql@abc1234:1-2"}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 0, None),
        "ubicacion vacia": ({"migracion": {"ubicacion": " "}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1, "la ubicacion del sembrado de SQL-01"),
        "ubicacion con texto": ({"migracion": {"ubicacion": "db:a.sql@abc1234:1-2", "texto": "x"}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                                "el sembrado de SQL-01 lleva solo ruta y texto, o solo ubicacion"),
        "lista": ({"migracion": ["DROP en Migrations", SEMBRADOS_CON_RUTA["migracion"], {"ubicacion": "db:Migrations/0001.sql@abc1234:1-2"}],
                   "vista": (SEMBRADOS_CON_RUTA["vista"],)}, 0, None),
        "lista con uno que no atrapa": ({"migracion": ["DROP en Migrations", "DROP TABLE t;"], "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                                        "SQL-01 no atrapa su sembrado 'DROP TABLE t;'"),
        "lista vacia": ({"migracion": [], "vista": SEMBRADOS_CON_RUTA["vista"]}, 1, "la lista de sembrados de SQL-01 está vacía"),
        "ubicacion sin hash": ({"migracion": {"ubicacion": "db:Migrations/0001.sql:1-2"}, "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                               "la ubicacion del sembrado de SQL-01 debe ser <repo>:<ruta>@<hash>:<ini>-<fin>"),
        "ubicacion mal formada en una lista": ({"migracion": ["DROP en Migrations", {"ubicacion": "no es una ubicacion"}],
                                                "vista": SEMBRADOS_CON_RUTA["vista"]}, 1,
                                               "la ubicacion del sembrado de SQL-01 debe ser <repo>:<ruta>@<hash>:<ini>-<fin>"),
    }
    suite = PLANTILLA_DE_LA_SUITE.read_text(encoding="utf-8")
    for que, (sembrados, esperado, motivo) in casos.items():
        with temporal() as raiz:
            alcance = 'ctx["relativa"].startswith("Migrations/") and ctx["relativa"].endswith(".sql")'
            modulo = MODULO_CON_RUTAS.replace(alcance, '(%s or "Migrations" in t)' % alcance) % sembrados
            instancia(raiz, modulo=modulo, suite=suite, capas=CAPAS_CON_DOS_EXTENSIONES)
            prueba = subprocess.run([sys.executable, str(_RUTA), "--test", "sql", "--raiz", str(raiz)], capture_output=True, cwd=str(raiz))
            codigo, out, err = prueba.returncode, prueba.stdout.decode("utf-8"), prueba.stderr.decode("utf-8")
            assert codigo == esperado and "Traceback" not in err, (que, codigo, out, err)
            fallas = [l for l in out.splitlines() if l.startswith(("FALLA", "ERROR"))]
            if motivo is None:
                assert not fallas and out.splitlines()[-1].endswith("pruebas en verde"), (que, out)
            else:
                assert len(fallas) == 1 and fallas[0].startswith("FALLA test_cada_sembrado_") and motivo in fallas[0], (que, out)


UBICACIONES_DE_PARIDAD = {
    "válida": "db:src/sp/pedidos.sql@abc1234:3-5",
    "válida con hash de 40": "db:src/sp/pedidos.sql@%s:1-1" % ("a" * 40),
    "válida con un repo con espacio": "otro repo:src/a.sql@abc1234:1-1",
    "sin hash": "db:src/a.sql:3-5",
    "hash de 6": "db:src/a.sql@abc123:1-2",
    "hash de 41": "db:src/a.sql@%s:1-2" % ("a" * 41),
    "hash en mayúsculas": "db:src/a.sql@ABC1234:1-2",
    "ini 0": "db:src/a.sql@abc1234:0-2",
    "ini mayor que fin": "db:src/a.sql@abc1234:5-3",
    "ruta absoluta": "db:/src/a.sql@abc1234:1-2",
    ".. en la ruta": "db:src/../a.sql@abc1234:1-2",
    ". en la ruta": "db:./a.sql@abc1234:1-2",
    "barras dobles": "db:src//a.sql@abc1234:1-2",
    "dos puntos de más en la ruta": "db:src/a:b.sql@abc1234:1-2",
    "repo vacío": ":src/a.sql@abc1234:1-2",
    "sin rango": "db:src/a.sql@abc1234",
    "un archivo de la instancia": "docs/a.md",
    "una memoria": "db:memoria:pedidos",
    "texto cualquiera": "no es una ubicacion",
    "vacía": "",
    "salto de línea al final": "db:src/a.sql@abc1234:1-2\n",
    "espacio en la ruta": "db:src/a b.sql@abc1234:1-2",
}


def test_la_suite_de_la_plantilla_acepta_las_mismas_ubicaciones_que_el_hook():
    import types
    spec = importlib.util.spec_from_file_location("plantilla_de_la_suite", PLANTILLA_DE_LA_SUITE)
    plantilla = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plantilla)
    aceptadas = []
    for que, ubicacion in UBICACIONES_DE_PARIDAD.items():
        modulo = types.SimpleNamespace(REGLAS=[types.SimpleNamespace(id="X-01", sembrado={"ubicacion": ubicacion})])
        del_hook = M.calibracion.sembrados(modulo)["X-01"] is not None
        assert plantilla.ubicacion_valida(ubicacion) is del_hook, (que, ubicacion, del_hook)
        if del_hook:
            aceptadas.append(que)
    assert aceptadas == ["válida", "válida con hash de 40", "válida con un repo con espacio"], aceptadas


def test_correr_a_mano_la_suite_copiada_de_la_plantilla_no_deja_pycache():
    entorno = {clave: valor for clave, valor in os.environ.items() if clave != "PYTHONDONTWRITEBYTECODE"}
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_RUTAS % SEMBRADOS_CON_RUTA, suite=PLANTILLA_DE_LA_SUITE.read_text(encoding="utf-8"),
                  capas=CAPAS_CON_DOS_EXTENSIONES)
        prueba = subprocess.run([sys.executable, SUITE_RUTA], capture_output=True, cwd=str(raiz), env=entorno)
        assert prueba.returncode == 0, (prueba.stdout.decode("utf-8"), prueba.stderr.decode("utf-8"))
        cache = Path(raiz) / ".claude" / "reglas" / "__pycache__"
        assert not cache.exists(), sorted(p.name for p in cache.iterdir())


def test_guardar_un_paquete_cuyo_REGLAS_sale_con_SystemExit_es_un_error_y_no_corta_el_script():
    modulo = ('import sys\n'
              'class _Reglas:\n'
              '    def __iter__(self):\n'
              '        sys.exit(3)\n'
              'REGLAS = _Reglas()\n'
              'def verificar(ctx):\n'
              '    return []\n')
    with temporal() as raiz:
        instancia(raiz, modulo=MODULO_CON_SEMBRADO)
        (Path(raiz) / "db").mkdir()
        paquete_con_reglas(raiz, "alfa", "sql", "ALF", modulo=modulo)
        codigo, out, err = calibrar(raiz, "--guardar")
        assert codigo == 1 and not (Path(raiz) / ".claude" / "registro").exists(), (codigo, out, err)
        assert "reglas: paquete alfa: REGLAS: SystemExit: 3" in err.splitlines() and "no se guarda la calibracion" in err, err


def texto_de(renglones):
    return "".join(renglon + "\n" for renglon in renglones)


@contextlib.contextmanager
def repo_declarado(archivos=None):
    with temporal() as raiz, git_aislado(raiz):
        repo = Path(raiz) / "equipo" / "db"
        repo.mkdir(parents=True)
        git_de_prueba(repo, "init", "-q")
        if archivos:
            escribir(repo, archivos)
            git_de_prueba(repo, "add", "-A")
            git_de_prueba(repo, "commit", "-q", "-m", "el incidente")
        instancia_con_el_repo(raiz, repo, MODULO)
        yield raiz, repo


def incidente(raiz, *extra):
    return correr(["--incidente", "db", "--raiz", str(raiz), *extra])


def bloque(ubicacion, numeradas, quitadas=()):
    ancho = len(str(max(n for n, _ in numeradas)))
    return [ubicacion] + ["  %*d %s %s" % (ancho, n, "-" if n in quitadas else " ", texto) for n, texto in numeradas]


def test_incidente_sin_commitear_da_el_lado_viejo_de_cada_bloque_contra_HEAD_y_las_lineas_que_lee_la_calibracion():
    viejas = ["SELECT %d" % n for n in range(1, 13)]
    viejas[1], viejas[10] = "SELECT MAL", "SELECT OTRO_MAL"
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas), "src/sp/viejo.sql": "SELECT VIEJO\n"}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        nuevas = list(viejas)
        nuevas[1], nuevas[10] = "SELECT 2", "SELECT 11"
        escribir(repo, {"src/sp/pedidos.sql": texto_de(nuevas), "src/sp/clientes.sql": "SELECT NUEVO\n"})
        (repo / "src" / "sp" / "viejo.sql").unlink()
        git_de_prueba(repo, "add", "src/sp/clientes.sql")
        estado, antes = git_de_prueba(repo, "status", "--porcelain"), instantanea(raiz)
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        numeradas = list(enumerate(viejas, 1))
        assert out.splitlines() == (bloque("db:src/sp/pedidos.sql@%s:1-5" % cabeza, numeradas[0:5], (2,))
                                    + bloque("db:src/sp/pedidos.sql@%s:8-12" % cabeza, numeradas[7:12], (11,))
                                    + bloque("db:src/sp/viejo.sql@%s:1-1" % cabeza, [(1, "SELECT VIEJO")], (1,))), out
        assert git_de_prueba(repo, "status", "--porcelain") == estado and instantanea(raiz) == antes
        arbol = M.config_loader.cargar(raiz)["repos"]["db"]["path"]
        for ubicacion in [linea for linea in out.splitlines() if not linea.startswith(" ")]:
            partes, defecto = M.desviaciones.ubicacion_en_un_repo(ubicacion)
            assert defecto is None and len(partes["hash"]) == 40, (ubicacion, defecto)
            leidas = M.porque.lineas_de_la_desviacion(arbol, partes, M.porque.hasta(10), {})
            esperadas = (viejas if partes["ruta"] == "src/sp/pedidos.sql" else ["SELECT VIEJO"])[partes["ini"] - 1:partes["fin"]]
            assert leidas == esperadas, (ubicacion, leidas)


def test_incidente_la_ubicacion_que_imprime_sirve_tal_cual_de_sembrado_y_la_regla_calibra_contra_el_incidente_real():
    with repo_declarado({"src/sp/pedidos.sql": "SELECT 1\nSELECT MAL\nSELECT 2\n"}) as (raiz, repo):
        escribir(repo, {"src/sp/pedidos.sql": "SELECT 1\nSELECT BIEN\nSELECT 2\n"})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        ubicacion = out.splitlines()[0]
        instancia_con_el_repo(raiz, repo, con_sembrado({"ubicacion": ubicacion}))
        codigo, out, err = calibrar_el_repo(raiz, repo)
        assert codigo == 0 and err == "" and "SQL-01 puede bloquear" in out.splitlines(), (codigo, out, err)


def test_incidente_con_commit_compara_con_su_padre_y_fija_el_hash_del_padre():
    viejas = ["SELECT %d" % n for n in range(1, 13)]
    viejas[1] = "SELECT MAL"
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        padre = git_de_prueba(repo, "rev-parse", "HEAD")
        nuevas = list(viejas)
        nuevas[1] = "SELECT 2"
        escribir(repo, {"src/sp/pedidos.sql": texto_de(nuevas)})
        git_de_prueba(repo, "commit", "-q", "-am", "la correccion")
        correccion = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(nuevas[:11] + ["SELECT AJENO"]), "src/sp/clientes.sql": "SELECT 1\n"})
        esperado = bloque("db:src/sp/pedidos.sql@%s:1-5" % padre, list(enumerate(viejas, 1))[0:5], (2,))
        for commit in (correccion, correccion[:7]):
            codigo, out, err = incidente(raiz, "--commit", commit)
            assert codigo == 0 and err == "" and out.splitlines() == esperado, (commit, codigo, out, err)


def test_incidente_un_bloque_que_solo_agrega_lineas_igual_da_las_viejas_de_su_contexto():
    viejas = ["SELECT %d" % n for n in range(1, 7)]
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(viejas[:3] + ["WHERE activo = 1"] + viejas[3:])})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines() == bloque("db:src/sp/pedidos.sql@%s:1-6" % cabeza, list(enumerate(viejas, 1))), out


def test_incidente_una_linea_quitada_que_parece_un_encabezado_del_diff_no_corta_el_bloque():
    viejas = ["SELECT 1", "-- a/otro.sql", "SELECT 3", "SELECT 4"]
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(["SELECT 1", "SELECT 3", "SELECT 4"])})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines() == bloque("db:src/sp/pedidos.sql@%s:1-4" % cabeza, list(enumerate(viejas, 1)), (2,)), out


def test_incidente_sin_lado_viejo_en_un_commit_sale_con_1_y_dice_por_que():
    nunca = ("el incidente nunca llegó a un commit, así que no hay líneas reales que atar: su sembrado es el texto del error, tal como se "
             'escribió, {"ruta": …, "texto": …}')
    with repo_declarado({"src/sp/pedidos.sql": "SELECT 1\n"}) as (raiz, repo):
        primero = git_de_prueba(repo, "rev-parse", "HEAD")
        codigo, out, err = incidente(raiz)
        assert (codigo, out) == (1, "") and err == ("reglas: no hay cambios contra HEAD en el repo db: si la corrección ya está "
                                                     "commiteada, pasa --commit <commit>; si el error nunca llegó a un commit, su sembrado "
                                                     'es el texto del error, tal como se escribió, {"ruta": …, "texto": …}\n'), (codigo, out, err)
        escribir(repo, {"src/sp/clientes.sql": "SELECT 1\n"})
        git_de_prueba(repo, "add", "src/sp/clientes.sql")
        codigo, out, err = incidente(raiz)
        assert (codigo, out) == (1, "") and err == "reglas: la corrección solo crea archivos: %s\n" % nunca, (codigo, out, err)
        git_de_prueba(repo, "commit", "-q", "-m", "solo un archivo nuevo")
        codigo, out, err = incidente(raiz, "--commit", "HEAD")
        assert (codigo, out) == (1, "") and err == "reglas: la corrección solo crea archivos: %s\n" % nunca, (codigo, out, err)
        codigo, out, err = incidente(raiz, "--commit", primero[:7])
        assert (codigo, out) == (1, "") and err == "reglas: el commit %s no tiene padre: %s\n" % (primero, nunca), (codigo, out, err)
        git_de_prueba(repo, "commit", "-q", "--allow-empty", "-m", "vacio")
        vacio = git_de_prueba(repo, "rev-parse", "HEAD")
        codigo, out, err = incidente(raiz, "--commit", "HEAD")
        assert (codigo, out) == (1, "") and err == "reglas: el commit %s no cambia nada en el repo db\n" % vacio, (codigo, out, err)
    with repo_declarado({"src/sp/pedidos.sql": ""}) as (raiz, repo):
        escribir(repo, {"src/sp/pedidos.sql": "SELECT 1\n"})
        codigo, out, err = incidente(raiz)
        assert (codigo, out) == (1, "") and err == ("reglas: el diff de la corrección no tiene líneas viejas de texto (un archivo "
                                                     "vacío, un binario o solo permisos): no hay líneas reales que atar\n"), (codigo, err)
    with repo_declarado() as (raiz, repo):
        escribir(repo, {"src/sp/pedidos.sql": "SELECT 1\n"})
        codigo, out, err = incidente(raiz)
        assert (codigo, out) == (1, "") and err == "reglas: el repo db no tiene commits: %s\n" % nunca, (codigo, out, err)


def test_incidente_cada_ubicacion_la_valida_el_parser_de_desviaciones_y_la_que_no_cabe_se_omite():
    with repo_declarado({"src/sp/con espacio.sql": "SELECT MAL\n", "src/sp/pedidos.sql": "SELECT MAL\n"}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/con espacio.sql": "SELECT 1\n"})
        rechazo = M.desviaciones.ubicacion("db:src/sp/con espacio.sql@%s:1-1" % cabeza, {"db": {}})[1]
        assert rechazo, "control positivo: el parser rechaza una ruta con espacio"
        omitido = "reglas: aviso, se omite un bloque de src/sp/con espacio.sql: %s" % rechazo
        codigo, out, err = incidente(raiz)
        assert (codigo, out) == (1, "") and err.splitlines() == [
            omitido, "reglas: ningún bloque del diff da una ubicación que la calibración pueda leer"], (codigo, out, err)
        escribir(repo, {"src/sp/pedidos.sql": "SELECT 1\n"})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err.splitlines() == [omitido], (codigo, out, err)
        assert out.splitlines() == bloque("db:src/sp/pedidos.sql@%s:1-1" % cabeza, [(1, "SELECT MAL")], (1,)), out


def test_incidente_con_diff_renames_false_un_rename_con_edicion_da_el_bloque_de_la_edicion_y_no_el_archivo_entero():
    viejas = ["SELECT %d" % n for n in range(1, 11)]
    viejas[4] = "SELECT MAL"
    with repo_declarado({"src/sp/viejo.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        git_de_prueba(repo, "config", "diff.renames", "false")
        git_de_prueba(repo, "mv", "src/sp/viejo.sql", "src/sp/nuevo.sql")
        escribir(repo, {"src/sp/nuevo.sql": texto_de(viejas[:4] + ["SELECT 5"] + viejas[5:])})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines() == bloque("db:src/sp/viejo.sql@%s:2-8" % cabeza, list(enumerate(viejas, 1))[1:8], (5,)), out


def test_incidente_con_diff_renames_copies_una_copia_nueva_no_agrega_un_bloque_falso_sobre_su_origen():
    viejas = ["SELECT %d" % n for n in range(1, 11)]
    viejas[1] = "SELECT MAL"
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        git_de_prueba(repo, "config", "diff.renames", "copies")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(viejas[:1] + ["SELECT 2"] + viejas[2:]),
                        "src/sp/copia.sql": texto_de(viejas[:8] + ["SELECT NUEVE"] + viejas[9:])})
        git_de_prueba(repo, "add", "src/sp/copia.sql")
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines() == bloque("db:src/sp/pedidos.sql@%s:1-5" % cabeza, list(enumerate(viejas, 1))[0:5], (2,)), out


def test_incidente_con_diff_interHunkContext_dos_cambios_lejanos_siguen_en_dos_bloques():
    viejas = ["SELECT %d" % n for n in range(1, 11)]
    viejas[0], viejas[9] = "SELECT MAL", "SELECT OTRO_MAL"
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        git_de_prueba(repo, "config", "diff.interHunkContext", "20")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(["SELECT 1"] + viejas[1:9] + ["SELECT 10"])})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        numeradas = list(enumerate(viejas, 1))
        assert out.splitlines() == (bloque("db:src/sp/pedidos.sql@%s:1-4" % cabeza, numeradas[0:4], (1,))
                                    + bloque("db:src/sp/pedidos.sql@%s:7-10" % cabeza, numeradas[6:10], (10,))), out


def test_incidente_una_ruta_con_enie_o_tilde_da_su_ubicacion_y_no_se_omite():
    viejas = ["SELECT 1", "SELECT MAL", "SELECT 2"]
    with repo_declarado({"src/año.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/año.sql": texto_de(["SELECT 1", "SELECT BIEN", "SELECT 2"])})
        codigo, out, err = incidente(raiz)
        assert codigo == 0 and err == "", (codigo, out, err)
        assert out.splitlines() == bloque("db:src/año.sql@%s:1-3" % cabeza, list(enumerate(viejas, 1)), (2,)), out


def test_incidente_con_prefijos_o_un_diff_externo_en_la_config_da_la_salida_de_siempre():
    viejas = ["SELECT 1", "SELECT MAL", "SELECT 2"]
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(["SELECT 1", "SELECT BIEN", "SELECT 2"])})
        esperado = bloque("db:src/sp/pedidos.sql@%s:1-3" % cabeza, list(enumerate(viejas, 1)), (2,))
        for hostil in ({"diff.noprefix": "true", "diff.mnemonicPrefix": "true", "diff.external": "echo basura"},
                       {"diff.mnemonicPrefix": "true", "diff.external": "echo basura"}):
            for clave, valor in hostil.items():
                git_de_prueba(repo, "config", clave, valor)
            codigo, out, err = incidente(raiz)
            assert codigo == 0 and err == "" and out.splitlines() == esperado, (hostil, codigo, out, err)
            for clave in hostil:
                git_de_prueba(repo, "config", "--unset", clave)


def test_incidente_con_un_textconv_en_los_atributos_da_la_salida_de_siempre():
    viejas = ["SELECT 1", "SELECT MAL", "SELECT 2"]
    with repo_declarado({"src/sp/pedidos.sql": texto_de(viejas)}) as (raiz, repo):
        cabeza = git_de_prueba(repo, "rev-parse", "HEAD")
        escribir(repo, {"src/sp/pedidos.sql": texto_de(["SELECT 1", "SELECT BIEN", "SELECT 2"])})
        Path(repo, ".git", "info").mkdir(parents=True, exist_ok=True)
        Path(repo, ".git", "info", "attributes").write_text("*.sql diff=basura\n", encoding="utf-8")
        git_de_prueba(repo, "config", "diff.basura.textconv", "echo basura")
        codigo, out, err = incidente(raiz)
        esperado = bloque("db:src/sp/pedidos.sql@%s:1-3" % cabeza, list(enumerate(viejas, 1)), (2,))
        assert codigo == 0 and err == "" and out.splitlines() == esperado, (codigo, out, err)


def test_incidente_errores_de_uso_y_de_entorno_salen_con_2_sin_nada_en_stdout():
    with repo_declarado({"src/sp/pedidos.sql": "SELECT 1\n"}) as (raiz, repo):
        r = str(raiz)
        casos = [
            (["--incidente", "otro", "--raiz", r], "reglas: el repo otro no esta declarado en workspace.config.json (repos: db)"),
            (["--incidente", "db", "--commit", "no-existe", "--raiz", r], "reglas: el commit no-existe no existe en el repo db"),
            (["--calibrar", "sql", str(repo), "--commit", "HEAD", "--raiz", r], "--commit solo va con --incidente"),
            (["--incidente", "db", "--detalle", "--raiz", r], "--detalle solo va con --calibrar"),
            (["--incidente", "db", "--guardar", "--raiz", r], "--guardar solo va con --calibrar"),
            (["--incidente", "db", "--test", "sql", "--raiz", r], "not allowed with argument"),
            (["--incidente"], "expected one argument"),
        ]
        for argv, mensaje in casos:
            codigo, out, err = correr(argv)
            assert codigo == 2 and out == "" and mensaje in err, (argv, codigo, out, err)
    with temporal() as raiz:
        codigo, out, err = correr(["--incidente", "db", "--raiz", str(raiz)])
        assert codigo == 2 and out == "" and "workspace.config.json" in err, ("sin instancia", codigo, err)
        carpeta = Path(raiz) / "equipo" / "db"
        carpeta.mkdir(parents=True)
        instancia_con_el_repo(raiz, carpeta, MODULO)
        with git_aislado(raiz):
            codigo, out, err = correr(["--incidente", "db", "--raiz", str(raiz)])
        assert codigo == 2 and out == "" and err.startswith("reglas: git no pudo leer el repo db"), ("sin git", codigo, err)


def test_la_linea_de_cada_regla_dice_cuantos_archivos_miro_tambien_sin_aciertos():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"src/a.sql": "SELECT MAL\nSELECT MAL\n", "src/b.sql": "SELECT MAL\nSELECT MAL\n", "src/c.sql": "SELECT 1\n",
                        "uno/a.sql": "SELECT MAL\n", "nada/a.md": "x\n"})
        for carpeta, lineas in (("src", ["SQL-01: 4 aciertos en 2 de 3 archivos", "SQL-02: sin aciertos en 3 archivos"]),
                                ("uno", ["SQL-01: 1 acierto en 1 de 1 archivo", "SQL-02: sin aciertos en 1 archivo"]),
                                ("nada", ["SQL-01: sin aciertos en 0 archivos", "SQL-02: sin aciertos en 0 archivos"])):
            codigo, out, err = correr(["--calibrar", "sql", str(raiz / carpeta), "--raiz", str(raiz)])
            assert (codigo, err) == (0, "") and out.splitlines()[:2] == lineas, (carpeta, codigo, out, err)


def test_la_ayuda_documenta_el_incidente():
    codigo, out, err = correr(["--help"])
    assert codigo == 0, (codigo, err)
    for pedazo in ("--incidente", "--commit", "HEAD", "padre"):
        assert pedazo in out, pedazo


SKILL_GRADUAR = AQUI.parent / "skills" / "graduar" / "SKILL.md"


def test_los_comandos_de_reglas_py_que_dan_graduar_y_la_receta_de_la_matriz_los_acepta_su_parser():
    texto = SKILL_GRADUAR.read_text(encoding="utf-8") + (SKILL_GRADUAR.parents[1] / "cerrar" / "references" / "matriz.md").read_text(encoding="utf-8")
    texto = texto.replace("<commit de la corrección, si lo hay>", "<commit>")
    comandos = [linea.split('reglas.py"', 1)[1].split("`")[0].split() for linea in texto.split("\n") if 'reglas.py"' in linea]
    assert all(any(opcion in comando for comando in comandos) for opcion in ("--incidente", "--legado")), comandos
    sustitutos = {"<repo>": "db", "<commit>": "abc1234", "<capa>": "sql", "<carpeta>": "src", "<ID>=<grupo>": "SQL-01=3f2a9c1b0d4e"}
    for comando in comandos:
        argv = [sustitutos.get(pieza, pieza) for pieza in comando if pieza not in ("[", "]")]
        assert all(not pieza.startswith("<") for pieza in argv), comando
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                M.construir_parser().parse_args(argv)
            except SystemExit as exc:
                raise AssertionError("el parser rechaza %r (%s)" % (comando, exc.code))


CAPAS_CON_PREFIJO = {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}, "docs": {"extensions": [".md"]}}
MATRIZ_RUTA = ".claude/reglas/matriz.csv"
ENCABEZADO_DE_LA_MATRIZ = "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n"
DISPAROS_RUTA = ".claude/medicion/disparos.jsonl"
POR_RECHEQUEOS = "señalada: pidió 2 rechequeos o más, así que su texto puede ser ambiguo o a su molde le falta un ejemplo"
POR_COSTO = "señalado: sus rechequeos cuestan más que su primera revisión, así que hay una regla o un molde que aclarar"
REFERENCIA_DE_LA_PODA = AQUI.parent / "skills" / "cerrar" / "references" / "poda.md"


def matriz_con(*ids):
    return ENCABEZADO_DE_LA_MATRIZ + "".join("%s,a.md@abc1234:1-2,CE,criterios,,,regla %s,porque\n" % (id_, id_) for id_ in ids)


def instancia_de_friccion(raiz, matriz=None):
    instancia(raiz, modulo=None, capas=CAPAS_CON_PREFIJO)
    escribir(raiz, {MATRIZ_RUTA: matriz if matriz is not None else matriz_con("SQL-01", "SQL-02", "SQL-03", "SQL-04")})


def ticket(raiz, relativa):
    escribir(raiz, {"%s/CLAUDE.md" % relativa: "# ticket\n"})
    return relativa


def medido(salida, escrita, leida):
    return {"turnos": 2, "contexto_inicial": 40003, "contexto_final": 45002, "salida": salida, "cache_escrita": escrita,
            "cache_leida": leida, "inicio": "2026-11-18T08:00:00.000Z", "fin": "2026-11-18T08:10:00.000Z", "pausa_mayor": 1.0}


def ronda(raiz, ticket_, carpeta, previo=None, reportes=None, costo=None, recibo=None):
    datos = {"version": 1, "fecha": carpeta[:10], "ticket": ticket_.rsplit("/", 1)[-1], "repos": []}
    if previo is not None:
        datos["previo"] = "revision/" + previo
    base = "%s/revision/%s/" % (ticket_, carpeta)
    archivos = {base + "recibo.json": recibo if recibo is not None else json.dumps(datos, indent=1) + "\n",
                base + "consolidado.md": "# Consolidado\n\n[CRITICAL] SQL-03 db/a.sql:1 — el consolidado no cuenta\n",
                base + "entrada/triaje.json": "{}\n"}
    for nombre, renglones in (reportes or {}).items():
        archivos[base + "corridas/%s.md" % nombre] = "# Reporte\n\n%s\n\nVEREDICTO: 0 CRITICAL, 0 WARNING, 0 SUGGESTION\n" % "\n".join(renglones)
        archivos[base + "corridas/%s.prompt.txt" % nombre] = "[CRITICAL] SQL-03 db/a.sql:1 — el prompt no cuenta\n"
    if costo is not None:
        archivos[base + "corridas/costo.json"] = costo if isinstance(costo, str) else json.dumps({
            "modo": carpeta.split("-")[3], "motivos": [], "lineas_diff": 40, "orquestador": None, "en_serie": False,
            "corridas": [{"corrida": nombre, "agente": "a%d" % n, "estado": "ok", "agentType": tipo, "model": "opus", "costo": medida}
                         for n, (nombre, tipo, medida) in enumerate(costo)]}, indent=1)
    escribir(raiz, archivos)


def caso_de_friccion(raiz):
    instancia_de_friccion(raiz)
    t1 = ticket(raiz, "tickets/T1-a")
    ronda(raiz, t1, "2026-11-18-completo",
          reportes={"revisor-diseno-r1": ["[WARNING] SQL-01 db/a.sql:3 — usa SELECT * — lista las columnas",
                                          "[SUGGESTION] sin ID db/a.sql:9 — el nombre no dice su propósito — renómbralo"],
                    "revisor-sql-r1": ["[CRITICAL] SQL-01 db/a.sql:5 — x — y", "[WARNING] SQL-02 db/a.sql:7 — x — y",
                                       "[WARNING] SQL-99 db/a.sql:8 — una regla que no está en la matriz — y"]},
          costo=[("revisor-diseno-r1", "revisor-diseno", {"turnos": 3, "tokens_total": 100000, "costo_usd": 0.5}),
                 ("revisor-sql-r1", "revisor-sql", medido(400, 5000, 4600))])
    ronda(raiz, t1, "2026-11-18-completo-2", previo="2026-11-18-completo",
          reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:5 — sigue igual — y"]},
          costo=[("revisor-sql-r1", "revisor-sql", medido(500, 6000, 5500))])
    ronda(raiz, t1, "2026-11-19-completo", previo="2026-11-18-completo-2",
          reportes={"revisor-sql-r1": ["[SUGGESTION] SQL-02 db/a.sql:11 — x — y"]},
          costo=[("revisor-sql-r1", "revisor-sql", medido(100, 0, 900))])
    escribir(raiz, {
        "tickets/T1-a/revision/2026-11-20-sombra/recibo.json": json.dumps({"previo": "revision/2026-11-19-completo"}) + "\n",
        "tickets/T1-a/revision/2026-11-20-sombra/corridas/revisor-sql-r1.md": "[CRITICAL] SQL-02 db/a.sql:1 — x — y\n" * 3,
        "tickets/T1-a/revision/notas/corridas/revisor-sql-r1.md": "[CRITICAL] SQL-02 db/a.sql:1 — x — y\n"})
    t2 = ticket(raiz, "tickets/T2-b")
    ronda(raiz, t2, "2026-11-21-rapido", reportes={"revisor-sql-r1": ["[WARNING] SQL-04 db/b.sql:%d — x — y" % n for n in range(5)]})
    t0 = ticket(raiz, "tickets/archivo/2025/T0-z")
    ronda(raiz, t0, "2026-11-10-rapido",
          reportes={"revisor-diseno-r1": ["[WARNING] SQL-02 db/c.sql:1 — x — y", "- [WARNING] `SQL-02` db/c.sql:2 — x — y"]})
    ronda(raiz, t0, "2026-11-11-rapido", previo="2026-11-10-rapido", reportes={"revisor-diseno-r1": ["Sin hallazgos."]})
    escribir(raiz, {"tickets/_plantilla/CLAUDE.md": "# plantilla\n",
                    "tickets/_plantilla/revision/2026-11-01-rapido/recibo.json": "{}\n",
                    "tickets/_plantilla/revision/2026-11-01-rapido/corridas/r.md": "[CRITICAL] SQL-03 db/a.sql:1 — x — y\n"})


def friccion(raiz, *tickets):
    return correr(["--friccion", *map(str, tickets), "--raiz", str(raiz)])


def con_disparos(raiz):
    base = {"momento": "2026-11-18T10:00:00", "clave": "s1/principal", "repo": "db", "ruta": "a.sql"}
    lineas_ = [dict(base, capa="sql", id="SQL-01", evento="bloqueo", n=2), dict(base, capa="sql", id="SQL-01", evento="corregido"),
               dict(base, capa="docs", id="SQL-01", evento="aviso", n=1),
               dict(base, capa="sql", id="SQL-02", evento="aviso", n=1, motivo="sin calibrar")]
    escribir(raiz, {DISPAROS_RUTA: "".join(json.dumps(l) + "\n" for l in lineas_) + "no es json\n"})


def test_friccion_sin_tickets_recorre_los_de_la_instancia_con_los_archivados_y_no_escribe_nada():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        antes = instantanea(raiz)
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "fricción de 3 ticket(s): 6 ronda(s), 3 rechequeo(s)",
            "SQL-02 rechequeos=2 hallazgos=4 (señalada)",
            "SQL-01 rechequeos=2 hallazgos=3 (señalada)",
            "SQL-04 rechequeos=0 hallazgos=5",
            "fuera de la matriz: SQL-99 rechequeos=1 hallazgos=1",
            "sin ID: rechequeos=1 hallazgos=1",
            POR_RECHEQUEOS,
            "recaídas: 12 hallazgo(s) citan 3 regla(s) que no están en descarte: SQL-04 5, SQL-02 4, SQL-01 3",
            "tokens por revisor, de la primera revisión y de los rechequeos:",
            "revisor-diseno primera=100 000 rechequeos=0",
            "revisor-sql primera=10 000 rechequeos=13 000 (señalado)",
            POR_COSTO], out
        assert instantanea(raiz) == antes, "--friccion no escribe nada"


def test_friccion_muestra_los_disparos_de_cada_regla_solo_si_existe_el_contador():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        con_disparos(raiz)
        antes = instantanea(raiz)
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[1:6] == [
            "SQL-02 rechequeos=2 hallazgos=4 disparos: bloqueos=0 avisos=1 corregidos=0 (señalada)",
            "SQL-01 rechequeos=2 hallazgos=3 disparos: bloqueos=2 avisos=1 corregidos=1 (señalada)",
            "SQL-04 rechequeos=0 hallazgos=5 disparos: bloqueos=0 avisos=0 corregidos=0",
            "fuera de la matriz: SQL-99 rechequeos=1 hallazgos=1",
            "sin ID: rechequeos=1 hallazgos=1"], out
        assert instantanea(raiz) == antes, "--friccion no escribe en el contador"
        (Path(raiz) / DISPAROS_RUTA).unlink()
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, "") and "disparos" not in out, (codigo, out, err)


LINEAS_DE_CADA_REGLA = ["disparos de cada regla desde 2026-11-18T10:00:00 (%s):" % DISPAROS_RUTA,
                        "docs SQL-01 bloqueos=0 avisos=1 corregidos=0 disputas=0",
                        "sql SQL-01 bloqueos=2 avisos=0 corregidos=1 disputas=0",
                        "sql SQL-02 bloqueos=0 avisos=1 (sin calibrar 1) corregidos=0 disputas=0"]
EDICION = {"clave": "s1/principal", "repo": "db", "ruta": "a.sql", "host": "codex", "evento": "edicion"}


def con_ediciones(raiz):
    validas = [dict(EDICION, momento="2026-11-19T10:00:00", capa="sql", n=0), dict(EDICION, momento="2026-11-19T11:00:00", capa="sql", n=2),
               dict(EDICION, momento="2026-11-19T12:00:00", capa="docs", n=1)]
    rotas = [dict(EDICION, momento="2026-11-16T00:00:00", capa="sql", n=n) for n in (-1, True, "0", None, 1.0)]
    rotas += [dict(EDICION, momento="2026-11-16T00:00:00", n=0), dict(EDICION, momento="", capa="sql", n=0),
              dict(EDICION, momento="2026-11-16T00:00:00", capa="sql", n=0, evento="ediciones")]
    with open(Path(raiz) / DISPAROS_RUTA, "a", encoding="utf-8") as salida:
        salida.write("".join(json.dumps(l) + "\n" for l in validas + rotas) + "[]\n")
    escribir(raiz, {".claude/medicion/disparos.1.jsonl": json.dumps(dict(EDICION, momento="2026-11-17T09:00:00", capa="sql", n=0)) + "\n"})


def instancia_con_historia(raiz):
    git_de_prueba(raiz, "init", "-q")
    escribir(raiz, {"README.md": "x\n"})
    git_de_prueba(raiz, "add", "-A")
    git_de_prueba(raiz, "commit", "-q", "-m", "base")
    instancia_de_friccion(raiz)


def test_disparos_de_un_registro_sin_lineas_edicion_lo_dice_en_vez_de_dar_un_cero():
    with temporal() as raiz, git_aislado(raiz):
        instancia_con_historia(raiz)
        con_disparos(raiz)
        codigo, out, err = correr(["--disparos", "--raiz", str(raiz)])
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == LINEAS_DE_CADA_REGLA + [
            "sin ediciones verificadas anotadas en %s: se anotan desde la 0.49.0" % DISPAROS_RUTA], out
        (Path(raiz) / DISPAROS_RUTA).unlink()
        assert correr(["--disparos", "--raiz", str(raiz)]) == (0, "sin disparos anotados en %s\n" % DISPAROS_RUTA, ""), "sin registro, como antes"


def test_disparos_suma_por_capa_las_ediciones_verificadas_y_las_limpias_sin_cambiar_las_lineas_de_cada_regla():
    with temporal() as raiz, git_aislado(raiz):
        instancia_con_historia(raiz)
        con_disparos(raiz)
        con_ediciones(raiz)
        antes = instantanea(raiz)
        codigo, out, err = correr(["--disparos", "--raiz", str(raiz)])
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == LINEAS_DE_CADA_REGLA + [
            "ediciones verificadas de cada capa desde 2026-11-17T09:00:00 (%s):" % DISPAROS_RUTA,
            "docs verificadas=1 limpias=0",
            "sql verificadas=3 limpias=2"], out
        assert instantanea(raiz) == antes, "--disparos no escribe nada"


def test_friccion_cuenta_los_mismos_disparos_con_las_lineas_edicion():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        con_disparos(raiz)
        antes = friccion(raiz)
        assert antes[0] == 0 and "SQL-01 rechequeos=2 hallazgos=3 disparos: bloqueos=2 avisos=1 corregidos=1" in antes[1], antes
        con_ediciones(raiz)
        assert friccion(raiz) == antes


def test_friccion_con_tickets_lee_solo_esos_y_suma_sus_rechequeos():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        codigo, out, err = friccion(raiz, Path(raiz) / "tickets" / "T1-a")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "fricción de 1 ticket(s): 3 ronda(s), 2 rechequeo(s)",
            "SQL-01 rechequeos=2 hallazgos=3 (señalada)",
            "SQL-02 rechequeos=1 hallazgos=2",
            "fuera de la matriz: SQL-99 rechequeos=1 hallazgos=1",
            "sin ID: rechequeos=1 hallazgos=1",
            POR_RECHEQUEOS,
            "recaídas: 5 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-01 3, SQL-02 2",
            "tokens por revisor, de la primera revisión y de los rechequeos:",
            "revisor-diseno primera=100 000 rechequeos=0",
            "revisor-sql primera=10 000 rechequeos=13 000 (señalado)",
            POR_COSTO], out
        codigo, out, err = friccion(raiz, Path(raiz) / "tickets" / "T2-b", Path(raiz) / "tickets" / "archivo" / "2025" / "T0-z")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "fricción de 2 ticket(s): 3 ronda(s), 1 rechequeo(s)",
            "SQL-02 rechequeos=1 hallazgos=2",
            "SQL-04 rechequeos=0 hallazgos=5",
            "recaídas: 7 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-04 5, SQL-02 2",
            "sin costo medido en sus rondas"], out


def test_friccion_sin_revisiones_sale_con_0_y_lo_dice_en_una_linea():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        assert friccion(raiz) == (0, "sin revisiones en 0 ticket(s): no hay fricción que contar\n", "")
        ticket(raiz, "tickets/T1-a")
        escribir(raiz, {"tickets/T1-a/revision/2026-11-20-sombra/corridas/r.md": "[CRITICAL] SQL-01 db/a.sql:1 — x — y\n"})
        assert friccion(raiz) == (0, "sin revisiones en 1 ticket(s): no hay fricción que contar\n", "")
        assert friccion(raiz, Path(raiz) / "tickets" / "T1-a") == (0, "sin revisiones en 1 ticket(s): no hay fricción que contar\n", "")
        ronda(raiz, "tickets/T1-a", "2026-11-21-rapido", reportes={"revisor-sql-r1": ["Sin hallazgos."]})
        assert friccion(raiz) == (0, "fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)\nsin hallazgos en sus reportes\n"
                                     "sin costo medido en sus rondas\n", "")


def test_friccion_cuenta_lo_que_pudo_leer_y_sale_con_1_si_alguna_ronda_no_se_pudo_leer():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        t1 = ticket(raiz, "tickets/T1-a")
        ronda(raiz, t1, "2026-11-18-completo", reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]}, costo="{roto")
        ronda(raiz, t1, "2026-11-18-completo-2", previo="2026-11-18-completo",
              reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]})
        ronda(raiz, t1, "2026-11-19-completo", recibo="no es json\n", reportes={"revisor-sql-r1": ["[CRITICAL] SQL-02 db/a.sql:1 — x — y"]})
        ronda(raiz, t1, "2026-11-20-completo", previo="2026-11-19-completo",
              reportes={"revisor-sql-r1": ["[CRITICAL] SQL-02 db/a.sql:1 — x — y"]})
        antes = instantanea(raiz)
        codigo, out, err = friccion(raiz)
        assert codigo == 1, (codigo, out, err)
        assert out.splitlines() == ["fricción de 1 ticket(s): 3 ronda(s), 2 rechequeo(s)", "SQL-01 rechequeos=1 hallazgos=2",
                                    "SQL-02 rechequeos=0 hallazgos=1",
                                    "recaídas: 3 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-01 2, SQL-02 1",
                                    "sin costo medido en sus rondas"], out
        errores = err.splitlines()
        costo = Path(raiz) / "tickets" / "T1-a" / "revision" / "2026-11-18-completo" / "corridas" / "costo.json"
        assert errores[0] == ("reglas: el costo de tickets/T1-a/revision/2026-11-18-completo no se cuenta: se ignora %s "
                              "(no es un costo.json legible)" % costo), errores
        assert errores[1].startswith("reglas: tickets/T1-a/revision/2026-11-19-completo no se cuenta: no se pudo leer "
                                     "revision/2026-11-19-completo/recibo.json: "), errores
        assert len(errores) == 2, errores
        assert instantanea(raiz) == antes


def test_friccion_avisa_de_una_fila_mala_de_la_matriz_y_su_id_va_fuera_de_la_matriz():
    with temporal() as raiz:
        instancia_de_friccion(raiz, matriz_con("SQL-01") + "SQL-05,a.md@abc1234:1-2,XX,criterios,,,regla,porque\n")
        ronda(raiz, ticket(raiz, "tickets/T1-a"), "2026-11-18-rapido",
              reportes={"revisor-sql-r1": ["[WARNING] SQL-05 db/a.sql:1 — x — y", "[WARNING] SQL-01 db/a.sql:2 — x — y"]})
        codigo, out, err = friccion(raiz)
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines() == ["fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)", "SQL-01 rechequeos=0 hallazgos=1",
                                    "fuera de la matriz: SQL-05 rechequeos=0 hallazgos=1",
                                    "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 1",
                                    "sin costo medido en sus rondas"], out
        assert err == "reglas: aviso, matriz fila 3: tipo 'XX' no es CE|CC|PR|CR|MT|META (no cuenta como regla)\n", err


def matriz_con_destinos(*filas):
    return ENCABEZADO_DE_LA_MATRIZ + "".join("%s,a.md@abc1234:1-2,CE,%s,,,regla %s,porque\n" % (id_, destino, id_) for id_, destino in filas)


def test_friccion_cuenta_y_nombra_las_recaidas_de_las_reglas_vivas_y_no_las_de_un_descarte():
    with temporal() as raiz:
        instancia_de_friccion(raiz, matriz_con_destinos(("SQL-01", "chequeo"), ("SQL-02", "pasiva"), ("SQL-03", "descarte")))
        t1 = ticket(raiz, "tickets/T1-a")
        ronda(raiz, t1, "2026-11-18-rapido",
              reportes={"revisor-sql-r1": ["[WARNING] SQL-02 db/a.sql:1 — x — y", "[WARNING] SQL-01 db/a.sql:2 — x — y",
                                           "[CRITICAL] SQL-01 db/a.sql:3 — x — y", "[WARNING] SQL-03 db/a.sql:4 — x — y",
                                           "[WARNING] SQL-99 db/a.sql:5 — x — y", "[SUGGESTION] sin ID db/a.sql:6 — x — y"]})
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
            "SQL-01 rechequeos=0 hallazgos=2",
            "SQL-02 rechequeos=0 hallazgos=1",
            "SQL-03 rechequeos=0 hallazgos=1",
            "fuera de la matriz: SQL-99 rechequeos=0 hallazgos=1",
            "sin ID: rechequeos=0 hallazgos=1",
            "recaídas: 3 hallazgo(s) citan 2 regla(s) que no están en descarte: SQL-01 2, SQL-02 1",
            "sin costo medido en sus rondas"], out


def test_friccion_sin_hallazgos_de_una_regla_viva_no_suma_la_linea_de_recaidas():
    with temporal() as raiz:
        instancia_de_friccion(raiz, matriz_con_destinos(("SQL-01", "chequeo"), ("SQL-03", "descarte")))
        t1 = ticket(raiz, "tickets/T1-a")
        ronda(raiz, t1, "2026-11-18-rapido",
              reportes={"revisor-sql-r1": ["[WARNING] SQL-03 db/a.sql:4 — x — y", "[WARNING] SQL-99 db/a.sql:5 — x — y"]})
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)",
            "SQL-03 rechequeos=0 hallazgos=1",
            "fuera de la matriz: SQL-99 rechequeos=0 hallazgos=1",
            "sin costo medido en sus rondas"], out


def test_friccion_sale_con_2_ante_un_error_de_uso_o_de_entorno():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        nada = Path(raiz) / "tickets" / "nada"
        assert friccion(raiz, nada) == (2, "", "reglas: no existe la carpeta del ticket %s\n" % nada)
        for extra in (["--disparos"], ["--detalle"], ["--test"], ["--incidente", "db"]):
            codigo, out, err = correr(["--friccion", *extra, "--raiz", str(raiz)])
            assert codigo == 2 and out == "" and err, (extra, codigo, out, err)
        escribir(raiz, {MATRIZ_RUTA: "id,otra\n"})
        assert friccion(raiz) == (2, "", "reglas: la matriz %s es ilegible: encabezado distinto de %s\n"
                                  % (MATRIZ_RUTA, ENCABEZADO_DE_LA_MATRIZ.strip())), friccion(raiz)
        (Path(raiz) / MATRIZ_RUTA).unlink()
        codigo, out, err = friccion(raiz)
        assert codigo == 2 and out == "" and err.startswith("reglas: no se puede leer la matriz %s (" % MATRIZ_RUTA), (codigo, out, err)
        sin_config = Path(raiz) / "sin-config"
        sin_config.mkdir()
        assert friccion(sin_config) == (2, "", "reglas: no hay workspace.config.json en %s\n" % sin_config)


NO_ES_UN_TICKET = "no es un ticket de la instancia (una carpeta de tickets/ con su CLAUDE.md, que no sea _plantilla)"


def friccion_desde(carpeta, *argv):
    entorno = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "PYTHONUTF8")}
    entorno["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, str(_RUTA), "--friccion", *map(str, argv)], cwd=str(carpeta), capture_output=True, env=entorno)
    return r.returncode, r.stdout.decode("utf-8").replace("\r\n", "\n"), r.stderr.decode("utf-8").replace("\r\n", "\n")


def test_friccion_un_ticket_relativo_se_resuelve_desde_la_carpeta_actual_y_no_desde_raiz():
    with temporal() as raiz, temporal() as otra:
        caso_de_friccion(raiz)
        esperado = friccion(raiz, Path(raiz) / "tickets" / "T2-b")
        assert esperado[0] == 0 and esperado[1].startswith("fricción de 1 ticket(s): 1 ronda(s)"), esperado
        assert friccion_desde(raiz, "tickets/T2-b", "--raiz", raiz) == esperado
        assert friccion_desde(otra, Path(raiz) / "tickets" / "T2-b", "--raiz", raiz) == esperado
        assert friccion_desde(otra, "tickets/T2-b", "--raiz", raiz) == (2, "", "reglas: no existe la carpeta del ticket tickets/T2-b\n")


def test_friccion_con_una_carpeta_que_no_es_un_ticket_sale_con_2_y_con_un_ticket_sin_revisiones_con_0():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        ticket(raiz, "tickets/T1-a")
        escribir(raiz, {"tickets/_plantilla/CLAUDE.md": "# plantilla\n", "tickets/T1-a/notas/CLAUDE.md": "# notas\n"})
        for carpeta in (Path(raiz), Path(raiz) / "tickets", Path(raiz) / "tickets" / "_plantilla", Path(raiz) / "tickets" / "T1-a" / "notas",
                        Path(raiz) / ".claude"):
            assert friccion(raiz, carpeta) == (2, "", "reglas: %s %s\n" % (carpeta, NO_ES_UN_TICKET)), carpeta
        assert friccion(raiz, Path(raiz) / "tickets" / "T1-a", Path(raiz)) == (2, "", "reglas: %s %s\n" % (raiz, NO_ES_UN_TICKET))
        assert friccion_desde(raiz, ".", "--raiz", raiz) == (2, "", "reglas: . %s\n" % NO_ES_UN_TICKET)
        sin_revisiones = (0, "sin revisiones en 1 ticket(s): no hay fricción que contar\n", "")
        assert friccion(raiz, Path(raiz) / "tickets" / "T1-a") == sin_revisiones
        assert friccion_desde(Path(raiz) / "tickets" / "T1-a", ".", "--raiz", raiz) == sin_revisiones


def test_friccion_un_ticket_repetido_cuenta_una_vez_aunque_se_escriba_distinto():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        t1, t2, t0 = (Path(raiz) / "tickets" / relativa for relativa in ("T1-a", "T2-b", "archivo/2025/T0-z"))
        esperado = friccion(raiz, t1)
        assert esperado[0] == 0 and esperado[1].startswith("fricción de 1 ticket(s): 3 ronda(s), 2 rechequeo(s)"), esperado
        assert friccion(raiz, t1, t1) == esperado
        assert friccion(raiz, t1, Path(raiz) / "tickets" / ".." / "tickets" / "T1-a") == esperado
        assert friccion_desde(raiz, "tickets/T1-a", t1, "tickets/T1-a/", "--raiz", raiz) == esperado
        assert friccion(raiz, t2, t0, t2) == friccion(raiz, t2, t0)


def test_friccion_un_ticket_con_otras_mayusculas_cuenta_una_vez_tambien_con_el_realpath_de_python_3_7():
    with temporal() as raiz:
        caso_de_friccion(raiz)
        t1, variante = Path(raiz) / "tickets" / "T1-a", Path(raiz) / "TICKETS" / "t1-A"
        if not variante.is_dir():
            print("      (el sistema de archivos distingue mayúsculas: prueba omitida)")
            return
        if os.name != "nt":
            print("      (fuera de Windows normcase no pliega mayúsculas; en macOS la variante sale con 2, «no es un ticket de la "
                  "instancia»: prueba omitida)")
            return
        esperado = friccion(raiz, t1)
        assert esperado[0] == 0 and esperado[1].startswith("fricción de 1 ticket(s): 3 ronda(s), 2 rechequeo(s)"), esperado
        realpath = os.path.realpath
        for cual, resolver in (("el de este python", realpath), ("el de python 3.7 en Windows, que es abspath", os.path.abspath)):
            os.path.realpath = resolver
            try:
                assert friccion(raiz, variante) == esperado, (cual, friccion(raiz, variante))
                assert friccion(raiz, t1, variante) == esperado, (cual, friccion(raiz, t1, variante))
            finally:
                os.path.realpath = realpath


def test_friccion_sin_primera_revision_medida_o_con_rechequeos_que_cuestan_lo_mismo_el_revisor_no_se_senala():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        t1 = ticket(raiz, "tickets/T1-a")
        ronda(raiz, t1, "2026-11-18-completo", reportes={"revisor-sql-r1": ["[WARNING] SQL-01 db/a.sql:1 — x — y"]},
              costo=[("revisor-sql-r1", "revisor-sql", medido(500, 300, 200))])
        ronda(raiz, t1, "2026-11-18-completo-2", previo="2026-11-18-completo",
              reportes={"revisor-sql-r1": ["Sin hallazgos."], "revisor-diseno-r1": ["Sin hallazgos."]},
              costo=[("revisor-sql-r1", "revisor-sql", medido(600, 200, 200)), ("revisor-diseno-r1", "revisor-diseno", medido(100, 100, 100))])
        codigo, out, err = friccion(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == ["fricción de 1 ticket(s): 2 ronda(s), 1 rechequeo(s)", "SQL-01 rechequeos=1 hallazgos=1",
                                    "recaídas: 1 hallazgo(s) citan 1 regla(s) que no están en descarte: SQL-01 1",
                                    "tokens por revisor, de la primera revisión y de los rechequeos:",
                                    "revisor-diseno primera=0 rechequeos=300",
                                    "revisor-sql primera=1 000 rechequeos=1 000"], out


def test_friccion_una_corrida_sin_datos_de_uso_en_costo_json_no_suma_ni_corta_el_conteo():
    with temporal() as raiz:
        instancia_de_friccion(raiz)
        ronda(raiz, ticket(raiz, "tickets/T1-a"), "2026-11-18-rapido", reportes={"revisor-sql-r1": ["Sin hallazgos."]},
              costo=[("revisor-sql-r1", "revisor-sql", medido(500, 300, 200)), ("revisor-pi-r1", "revisor-pi", None)])
        assert friccion(raiz) == (0, "fricción de 1 ticket(s): 1 ronda(s), 0 rechequeo(s)\nsin hallazgos en sus reportes\n"
                                     "tokens por revisor, de la primera revisión y de los rechequeos:\n"
                                     "revisor-sql primera=1 000 rechequeos=0\n", ""), friccion(raiz)


def test_la_ayuda_documenta_la_friccion():
    codigo, out, err = correr(["--help"])
    assert codigo == 0, (codigo, err)
    for pedazo in ("--friccion", "TICKET", "rechequeo", "costo.json", "disparos", "sin ID", "fuera de la matriz",
                   "con %d rechequeos o mas" % M.SENALAR_DESDE, "relativa a la carpeta actual y no a --raiz",
                   "uno repetido cuenta una vez", "una carpeta que no es un ticket",
                   "La regla de un paquete de %s, de una capa declarada, sale con (paquete <nombre>)" % M.paquetes.LOCK):
        assert pedazo in " ".join(out.split()), pedazo


def test_la_poda_de_cerrar_corre_la_friccion_antes_de_podar_y_su_parser_la_acepta():
    texto = REFERENCIA_DE_LA_PODA.read_text(encoding="utf-8")
    comandos = [linea.split('reglas.py"', 1)[1].split("`")[0].split() for linea in texto.split("\n") if 'reglas.py"' in linea]
    assert comandos == [["--friccion", '"<ticket>"']], comandos
    assert "${CLAUDE_PLUGIN_ROOT}" not in texto and 'python3 "<S>/reglas.py" --friccion "<ticket>"' in texto
    assert texto.index("reglas.py") < texto.index('podar_revision.py" "<ticket>" --aplicar'), "la fricción va antes de podar"
    with contextlib.redirect_stderr(io.StringIO()):
        args = M.construir_parser().parse_args(["--friccion", "tickets/T1-a"])
    assert args.friccion == ["tickets/T1-a"]


LINEA_BASE = ".claude/registro/linea-base.json"
LEGADO = r'''import types


def _con(ctx, id_, marca):
    if "BOOM" + id_ in ctx["texto"]:
        raise ValueError("explota " + id_)
    return [{"id": id_, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": t.strip(), "mensaje": "m"}
            for n, t in ctx["agregadas"] if marca in t.upper()]


def sql_01(ctx):
    return _con(ctx, "SQL-01", "MAL")


def sql_02(ctx):
    return _con(ctx, "SQL-02", "OJO")


REGLAS = (
    types.SimpleNamespace(id="SQL-01", sembrado="SELECT MAL", verificar=sql_01),
    types.SimpleNamespace(id="SQL-02", sembrado="x OJO", verificar=sql_02, ignora_mayusculas=True),
)


def verificar(ctx):
    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]
'''


def grupo(fragmento):
    from odd_ws import linea_base
    return linea_base.grupo(fragmento)


@contextlib.contextmanager
def repo_con_legado(archivos):
    with temporal() as raiz, git_aislado(raiz):
        repo = Path(raiz) / "equipo" / "db"
        escribir(repo, archivos)
        git_de_prueba(repo, "init", "-q")
        git_de_prueba(repo, "add", "-A")
        git_de_prueba(repo, "commit", "-q", "-m", "legado")
        instancia_con_el_repo(raiz, repo, LEGADO)
        yield raiz, repo, git_de_prueba(repo, "rev-parse", "HEAD")


def calibrar_legado(raiz, repo, *extra):
    return correr(["--calibrar", "sql", str(repo / "src" / "sp"), "--raiz", str(raiz), "--guardar", *extra])


def linea_base(raiz):
    return json.loads((Path(raiz) / LINEA_BASE).read_text(encoding="utf-8"))


def entradas(raiz, id_):
    return [(e["ruta"], e["fragmento"], e["conteo"]) for e in linea_base(raiz)["capas"]["sql"][id_]["entradas"]]


def sin_fecha(datos):
    return {id_: {k: v for k, v in regla.items() if k != "fecha"} for id_, regla in datos["capas"]["sql"].items()}


def test_guardar_muestra_los_grupos_y_con_legado_guarda_la_linea_base_con_la_ruta_del_repo_y_el_commit_del_corpus():
    archivos = {"src/sp/a.sql": "SELECT MAL\nSELECT  MAL\nSELECT PEOR MAL\nx ojo\n", "src/sp/b.sql": "SELECT MAL\r\nx OJO\r\n",
                "src/c.sql": "SELECT MAL\n"}
    with repo_con_legado(archivos) as (raiz, repo, cabeza):
        g_mal, g_peor, g_ojo = grupo("SELECT MAL"), grupo("SELECT PEOR MAL"), grupo("x ojo")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == ["SQL-01: 4 aciertos en 2 de 2 archivos", "SQL-02: 2 aciertos en 2 de 2 archivos", "calibracion guardada en %s" % REGISTRO,
                                    "SQL-01 solo avisa: 4 aciertos en bloqueo en el corpus",
                                    "  grupo %s aciertos=3 archivos=2 confirmados=0: «SELECT MAL»" % g_mal,
                                    "  grupo %s aciertos=1 archivos=1 confirmados=0: «SELECT PEOR MAL»" % g_peor,
                                    "SQL-02 solo avisa: 2 aciertos en bloqueo en el corpus",
                                    "  grupo %s aciertos=2 archivos=2 confirmados=0: «x ojo»" % g_ojo], out
        assert not (Path(raiz) / LINEA_BASE).exists(), "sin --legado ni línea base previa, no se crea"
        calibrada = registro(raiz)
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g_mal, "--legado", "SQL-02=" + g_ojo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[2:] == ["calibracion guardada en %s" % REGISTRO, "línea base guardada en %s" % LINEA_BASE,
                                        "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (3 confirmados en la "
                                        "línea base)",
                                        "  grupo %s aciertos=3 archivos=2 confirmados=3: «SELECT MAL»" % g_mal,
                                        "  grupo %s aciertos=1 archivos=1 confirmados=0: «SELECT PEOR MAL»" % g_peor,
                                        "SQL-02 puede bloquear lo nuevo (2 aciertos en bloqueo confirmados en la línea base)",
                                        "  grupo %s aciertos=2 archivos=2 confirmados=2: «x ojo»" % g_ojo], out
        corpus = {"repo": "db", "commit": cabeza, "ruta": "src/sp"}
        atada = {id_: M.calibracion.huella_de_la_regla(regla) for id_, regla in registro(raiz)["capas"]["sql"].items()}
        assert linea_base(raiz) == {"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {"sql": {
            "SQL-01": {"calibracion": atada["SQL-01"], "corpus": corpus, "ignora_mayusculas": False,
                       "entradas": [{"ruta": "src/sp/a.sql", "fragmento": "SELECT MAL", "conteo": 2},
                                    {"ruta": "src/sp/b.sql", "fragmento": "SELECT MAL", "conteo": 1}]},
            "SQL-02": {"calibracion": atada["SQL-02"], "corpus": corpus, "ignora_mayusculas": True,
                       "entradas": [{"ruta": "src/sp/a.sql", "fragmento": "x ojo", "conteo": 1},
                                    {"ruta": "src/sp/b.sql", "fragmento": "x ojo", "conteo": 1}]}}}}, linea_base(raiz)
        assert sin_fecha(registro(raiz)) == sin_fecha(calibrada), "calibracion.json guarda los aciertos en bloqueo crudos, como antes"


@contextlib.contextmanager
def fechas_fijas():
    fijas = {"GIT_AUTHOR_DATE": "2026-12-01T10:00:00+00:00", "GIT_COMMITTER_DATE": "2026-12-01T10:00:00+00:00"}
    previo = {clave: os.environ.get(clave) for clave in fijas}
    os.environ.update(fijas)
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def test_con_todo_su_legado_confirmado_la_regla_puede_bloquear_lo_nuevo_y_con_parte_dice_cuantos_faltan():
    with fechas_fijas(), repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\nSELECT PEOR MAL\nx ojo\n"}) as (raiz, repo, _):
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"), "--legado", "SQL-02=" + grupo("x ojo"))
        assert (codigo, err) == (0, ""), (codigo, out, err)
        parte = "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (2 confirmados en la línea base)"
        todo = "SQL-02 puede bloquear lo nuevo (1 aciertos en bloqueo confirmados en la línea base)"
        assert parte in out.splitlines() and todo in out.splitlines(), out
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT PEOR MAL"))
        assert codigo == 0 and "SQL-01 puede bloquear lo nuevo (3 aciertos en bloqueo confirmados en la línea base)" in out.splitlines(), out
        assert todo in out.splitlines(), "recalibrar sin volver a confirmar conserva lo confirmado: %s" % out
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT MAL\nSELECT PEOR MAL\nx ojo\nSELECT MAL\n"})
        git_de_prueba(repo, "commit", "-q", "-am", "uno más")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (3 confirmados en la línea base)" \
            in out.splitlines(), "uno más de los confirmados no entra solo: %s" % out


def test_recalibrar_solo_baja_y_lo_que_deja_de_aparecer_no_vuelve_sin_confirmarse():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n", "src/sp/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        g = grupo("SELECT MAL")
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)[0] == 0
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/b.sql", "SELECT MAL", 1)]
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
        os.remove(repo / "src" / "sp" / "b.sql")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "línea base guardada en %s" % LINEA_BASE in out.splitlines(), (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n", "src/sp/b.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], "lo borrado no vuelve sin confirmarse"
        assert "  grupo %s aciertos=3 archivos=2 confirmados=1: «SELECT MAL»" % g in out.splitlines(), out
        escribir(repo, {"src/sp/a.sql": "SELECT 1\n", "src/sp/b.sql": "SELECT 2\n"})
        assert calibrar_legado(raiz, repo)[0] == 0
        assert linea_base(raiz) == {"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {}}, linea_base(raiz)


def test_un_grupo_con_conteo_alto_se_marca_para_proponer_acotar_la_regla_antes_de_confirmarlo():
    from odd_ws import linea_base as lb
    alto = lb.CONTEO_ALTO
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n" * alto, "src/sp/b.sql": "SELECT PEOR MAL\n" * (alto - 1)}) as (raiz, repo, _):
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines()[4:6] == [
            "  grupo %s aciertos=%d archivos=1 confirmados=0 conteo alto (%d o más: antes de confirmarlo, propón acotar la regla): "
            "«SELECT MAL»" % (grupo("SELECT MAL"), alto, alto),
            "  grupo %s aciertos=%d archivos=1 confirmados=0: «SELECT PEOR MAL»" % (grupo("SELECT PEOR MAL"), alto - 1)], out


def test_un_acierto_sin_fragmento_no_tiene_grupo_y_una_regla_que_falla_al_calibrar_conserva_su_linea_base():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx OJO\nx ojo\n"}) as (raiz, repo, _):
        escribir(raiz, {MODULO_RUTA: LEGADO.replace('"fragmento": t.strip()', '"fragmento": None if id_ == "SQL-02" else t.strip()')})
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines()[-2:] == ["SQL-02 solo avisa: 2 aciertos en bloqueo en el corpus",
                                         "  sin fragmento aciertos=2: no entran en la línea base"], out
        antes = linea_base(raiz)
        escribir(repo, {"src/sp/b.sql": "BOOMSQL-01\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "SQL-01 solo avisa: falló al calibrar y no se guardó" in out.splitlines(), (codigo, out, err)
        assert linea_base(raiz) == antes, "la regla que falla al calibrar conserva su línea base sin tocar"


def test_una_ruta_o_un_fragmento_que_la_linea_base_no_puede_guardar_quedan_fuera_y_nada_revienta():
    with repo_con_legado({"src/sp/ok.sql": "SELECT MAL\nSELECT MAL\n"}) as (raiz, repo, _):
        carpeta, g = repo / "src" / "sp", grupo("SELECT MAL")
        assert calibrar_legado(raiz, repo)[0] == 0
        antes = registro(raiz)
        por_regla = {"SQL-01": [("ok.sql", 1, "SELECT MAL", "bloqueo"), ("ok.sql", 2, "SELECT MAL", "bloqueo"),
                                ("x:y.sql", 1, "SELECT MAL", "bloqueo"), ("a" + chr(92) + "b.sql", 1, "SELECT MAL", "bloqueo"),
                                ("caf" + chr(0xdce9) + ".sql", 1, "SELECT MAL", "bloqueo"), ("ok.sql", 3, "MAL " + chr(0xdcff), "bloqueo")],
                     "SQL-02": []}
        guardado = M.Guardado(str(raiz), ".sql", {".sql"}, [], {"SQL-01": {g}})
        salida, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            codigo = M.guardar(str(Path(raiz) / MODULO_RUTA), "sql", str(carpeta), ["SQL-01", "SQL-02"], por_regla,
                               [str(carpeta / "ok.sql")], [], guardado, False, M._anclaje(str(carpeta), {".sql"}, True))
        out, err = salida.getvalue(), error.getvalue()
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[-3:] == ["  grupo %s aciertos=2 archivos=1 confirmados=2: «SELECT MAL»" % g,
                                         "  sin guardar aciertos=4: su ruta o su fragmento no se pueden guardar en la línea base",
                                         "SQL-02 puede bloquear"], out
        assert entradas(raiz, "SQL-01") == [("src/sp/ok.sql", "SELECT MAL", 2)], linea_base(raiz)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["aciertos_en_bloqueo"] == 6 != antes["capas"]["sql"]["SQL-01"]["aciertos_en_bloqueo"]


def test_en_posix_un_nombre_con_dos_puntos_barra_invertida_o_bytes_que_no_son_utf8_no_revienta_el_legado():
    if os.name == "nt":
        return
    with repo_con_legado({"src/sp/ok.sql": "SELECT MAL\n", "src/sp/x:y.sql": "SELECT MAL\n", "src/sp/a" + chr(92) + "b.sql": "SELECT MAL\n"}) \
            as (raiz, repo, _):
        raros = 3
        try:
            with open(os.path.join(os.fsencode(str(repo / "src" / "sp")), b"caf\xe9.sql"), "wb") as f:
                f.write(b"SELECT MAL\n")
        except OSError as exc:
            if exc.errno != errno.EILSEQ:
                raise
            raros = 2
        if raros == 3:
            git_de_prueba(repo, "add", "-A")
            git_de_prueba(repo, "commit", "-q", "-m", "nombres raros")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "  sin guardar aciertos=%d: su ruta o su fragmento no se pueden guardar en la línea base" % raros \
            in out.splitlines(), (codigo, out, err)
        escribir(repo, {"src/sp/ok.sql": "SELECT MAL\nSELECT MAL\n"})
        git_de_prueba(repo, "commit", "-qam", "otra")
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 0 and "error interno" not in err, (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/ok.sql", "SELECT MAL", 2)], linea_base(raiz)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["aciertos_en_bloqueo"] == raros + 2, registro(raiz)


def test_en_un_monorepo_la_ruta_se_guarda_desde_la_raiz_de_git_como_la_ve_el_hook():
    import verificar_capa
    with temporal() as raiz, git_aislado(raiz):
        mono = Path(raiz) / "equipo" / "mono"
        repo = mono / "db"
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
        git_de_prueba(mono, "init", "-q")
        git_de_prueba(mono, "add", "-A")
        git_de_prueba(mono, "commit", "-q", "-m", "mono")
        instancia_con_el_repo(raiz, repo, LEGADO)
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 0, (codigo, out, err)
        regla = linea_base(raiz)["capas"]["sql"]["SQL-01"]
        assert regla["corpus"]["ruta"] == "db/src/sp" and entradas(raiz, "SQL-01") == [("db/src/sp/a.sql", "SELECT MAL", 1)], regla
        assert verificar_capa._relativa_en_git(str(repo / "src" / "sp" / "a.sql"), str(mono)) == "db/src/sp/a.sql"
        git_de_prueba(mono, "cat-file", "-e", "%s:db/src/sp/a.sql" % regla["corpus"]["commit"])
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["corpus"]["ruta"] == "src/sp", "calibracion.json no cambia de anclaje"


def test_en_macos_la_linea_base_vale_aunque_la_carpeta_vaya_con_otras_mayusculas():
    if sys.platform != "darwin":
        print("      (sin otras mayúsculas fuera de macOS: prueba omitida)")
        return
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        en_mayusculas = Path(repo).parent / Path(repo).name.upper()
        codigo, out, err = calibrar_legado(raiz, en_mayusculas, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 0, (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)


def test_la_linea_base_queda_atada_a_su_calibracion_y_se_escribe_antes_que_ella():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        huella = M.calibracion.huella_de_la_regla
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["calibracion"] == huella(registro(raiz)["capas"]["sql"]["SQL-01"])
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
        calibracion_antes = (Path(raiz) / REGISTRO).read_bytes()
        (Path(raiz) / (REGISTRO + ".nuevo")).mkdir()
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "no se pudo escribir" in err and (Path(raiz) / REGISTRO).read_bytes() == calibracion_antes, (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], "la línea base va primero"
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["calibracion"] != huella(registro(raiz)["capas"]["sql"]["SQL-01"]), \
            "queda atada a una calibración que no existe, así que no vale"
        (Path(raiz) / (REGISTRO + ".nuevo")).rmdir()
        (Path(raiz) / (LINEA_BASE + ".nuevo")).mkdir()
        base_antes = (Path(raiz) / LINEA_BASE).read_bytes()
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and (Path(raiz) / REGISTRO).read_bytes() == calibracion_antes, (codigo, out, err)
        assert (Path(raiz) / LINEA_BASE).read_bytes() == base_antes, "si falla la línea base, no se escribe nada"
        (Path(raiz) / (LINEA_BASE + ".nuevo")).rmdir()
        assert calibrar_legado(raiz, repo)[0] == 0
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["calibracion"] == huella(registro(raiz)["capas"]["sql"]["SQL-01"])


PISA_LA_OTRA_CAPA = r"""


def precalcular(ctxs):
    import json
    from pathlib import Path
    ruta = Path(__file__).resolve().parent.parent / "registro" / "linea-base.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["capas"].pop("docs")
    ruta.write_text(json.dumps(datos), encoding="utf-8")
"""


def test_se_lee_tarde_y_solo_se_toca_la_propia_capa():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "doc/a.md": "SELECT MAL\nSELECT MAL\n"}) as (raiz, repo, _):
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {
            "sql": {"extensions": [".sql"], "repos": ["db"]}, "docs": {"extensions": [".md"], "repos": ["db"]}}}),
            ".claude/reglas/verificar_docs.py": LEGADO})
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        assert correr(["--calibrar", "docs", str(repo / "doc"), "--raiz", str(raiz), "--guardar", *legado])[0] == 0
        assert sorted(linea_base(raiz)["capas"]) == ["docs", "sql"]
        escribir(raiz, {MODULO_RUTA: LEGADO + PISA_LA_OTRA_CAPA})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0, (codigo, out, err)
        assert sorted(linea_base(raiz)["capas"]) == ["sql"], "lo que otro --guardar quitó durante esta corrida no vuelve"


def test_un_fragmento_con_un_sustituto_suelto_no_revienta_guardar():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx OJO\n"}) as (raiz, repo, _):
        escribir(raiz, {MODULO_RUTA: LEGADO.replace('"fragmento": t.strip()',
                                                    '"fragmento": t.strip() + (chr(0xdcff) if id_ == "SQL-02" else "")')})
        for extra in ((), ("--legado", "SQL-01=" + grupo("SELECT MAL"))):
            codigo, out, err = calibrar_legado(raiz, repo, *extra)
            assert codigo == 0 and err == "", (extra, codigo, out, err)
            assert out.splitlines()[-2:] == ["SQL-02 solo avisa: 1 aciertos en bloqueo en el corpus",
                                             "  sin guardar aciertos=1: su ruta o su fragmento no se pueden guardar en la línea base"], out
        assert sorted(linea_base(raiz)["capas"]["sql"]) == ["SQL-01"], linea_base(raiz)


def test_lo_que_sale_porque_el_corpus_cambio_se_cuenta_en_una_linea():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/sub/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        sub = ["--calibrar", "sql", str(repo / "src" / "sp" / "sub"), "--raiz", str(raiz), "--guardar"]
        os.remove(repo / "src" / "sp" / "a.sql")
        codigo, out, err = correr(sub)
        assert codigo == 0 and "1 entradas salen porque el corpus cambió" in out.splitlines(), ("su archivo ya no existe", codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/sub/b.sql", "SELECT MAL", 1)], linea_base(raiz)
        codigo, out, err = correr(sub)
        assert codigo == 0 and "salen porque" not in out, "con el mismo corpus, nada sale por eso"
        escribir(raiz, {MODULO_RUTA: LEGADO.replace('verificar=sql_01)', 'verificar=sql_01, ignora_mayusculas=True)')})
        codigo, out, err = correr(sub)
        assert codigo == 0 and "1 entradas salen porque el corpus cambió" in out.splitlines() and linea_base(raiz)["capas"] == {}, \
            (codigo, out, linea_base(raiz))


def con_otro_repo_en_la_capa(raiz, repo, archivos, nombre="db"):
    web = Path(raiz) / "equipo" / "web"
    git_de_prueba(web.parent, "init", "-q", str(web))
    commitear(web, archivos, "el otro repo")
    escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {nombre: {}, "web": {}},
                                                         "layers": {"sql": {"extensions": [".sql"], "repos": [nombre, "web"]}}}),
                    "workspace.local.json": json.dumps({"repos": {nombre: {"path": str(repo)}, "web": {"path": str(web)}}})})
    return ["--calibrar", "sql", str(web), "--raiz", str(raiz), "--guardar"]


def no_guarda_nada(raiz, argumentos, *dice):
    archivos = (REGISTRO, LINEA_BASE, ESCAPES)
    antes = guardados(raiz, *archivos)
    codigo, out, err = correr(argumentos)
    assert codigo == 1 and guardados(raiz, *archivos) == antes and "guardada" not in out, (codigo, out, err)
    ultima = err.splitlines()[-1]
    assert ultima.startswith("reglas: no se guarda nada: ") and "«sql»" in ultima and LINEA_BASE in ultima, err
    assert all(texto in ultima for texto in dice), (dice, ultima)


def test_recalibrar_con_otro_repo_de_la_capa_no_borra_lo_aceptado_y_dice_como_cambiar_a_proposito():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx OJO\n", "src/sp/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        en_web = con_otro_repo_en_la_capa(raiz, repo, {"c.sql": "SELECT 1\n"})
        assert correr(en_web)[0] == 0, "sin código aceptado, calibrar con otro repo sigue igual"
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"), "--legado", "SQL-02=" + grupo("x ojo"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        no_guarda_nada(raiz, en_web, "SQL-01 en src/sp/a.sql", "SQL-01 en src/sp/b.sql", "SQL-02 en src/sp/a.sql", os.path.realpath(repo / "src" / "sp"))
        assert calibrar_legado(raiz, repo)[0] == 0, "con el de siempre, sigue"
        base = linea_base(raiz)
        for archivo in ("a.sql", "b.sql"):
            (repo / "src" / "sp" / archivo).rename(Path(raiz) / archivo)
        assert correr(en_web)[0] == 0 and linea_base(raiz)["capas"] == {}, "sus archivos ya no existen"
        for archivo in ("a.sql", "b.sql"):
            (Path(raiz) / archivo).rename(repo / "src" / "sp" / archivo)
        escribir(raiz, {LINEA_BASE: json.dumps(base)})
        del base["capas"]["sql"]
        repo.rename(repo.with_name("db-en-otra-maquina"))
        no_guarda_nada(raiz, en_web, "SQL-01 en src/sp/a.sql")
        repo.with_name("db-en-otra-maquina").rename(repo)
        escribir(raiz, {LINEA_BASE: json.dumps(base)})
        codigo, out, err = correr(en_web)
        assert codigo == 0 and registro(raiz)["capas"]["sql"]["SQL-01"]["corpus"]["repo"] == "web", ("borrada la capa, cambia", codigo, out, err)


def test_si_el_repo_de_lo_aceptado_ya_no_esta_en_la_config_calibra_como_antes():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        con_otro_repo_en_la_capa(raiz, repo, {"c.sql": "SELECT 1\n"})
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        con_otro_repo_en_la_capa(raiz, repo, {"d.sql": "SELECT 1\n"}, nombre="base")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "1 entradas salen porque el corpus cambió" in out.splitlines(), (codigo, out, err)


def test_una_carpeta_mas_angosta_o_fuera_de_los_repos_tampoco_borra_lo_aceptado():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/sub/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        sub = ["--calibrar", "sql", str(repo / "src" / "sp" / "sub"), "--raiz", str(raiz), "--guardar"]
        no_guarda_nada(raiz, sub, "SQL-01 en src/sp/a.sql", os.path.realpath(repo / "src" / "sp"))
        (Path(raiz) / "suelta").mkdir()
        no_guarda_nada(raiz, ["--calibrar", "sql", str(Path(raiz) / "suelta"), "--raiz", str(raiz), "--guardar"], "SQL-01 en src/sp/a.sql")
        assert correr(["--calibrar", "sql", str(repo), "--raiz", str(raiz), "--guardar"])[0] == 0, "una más ancha no pierde nada"
        assert [ruta for ruta, _, _ in entradas(raiz, "SQL-01")] == ["src/sp/a.sql", "src/sp/sub/b.sql"], linea_base(raiz)
        commitear(repo, {"src/sp/a.sql": "SELECT 1\n"}, "lo corrige")
        assert calibrar_legado(raiz, repo)[0] == 0
        codigo, out, err = correr(sub)
        assert codigo == 0 and [ruta for ruta, _, _ in entradas(raiz, "SQL-01")] == ["src/sp/sub/b.sql"], ("todo lo aceptado está adentro", codigo, out, err)


def test_un_clon_sin_el_commit_del_incidente_no_borra_la_calibracion_de_la_regla_ni_su_codigo_aceptado():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT 1\nSELECT 2\nSELECT 3\n", "src/sp/b.sql": "x OJO\n"}) as (raiz, repo, _):
        con_otro_repo_en_la_capa(raiz, repo, {"c.sql": "SELECT MAL\n"})
        web = Path(raiz) / "equipo" / "web"
        ubicacion = "web:c.sql@%s:1-1" % git_de_prueba(web, "rev-parse", "HEAD")
        modulo = LEGADO.replace('sembrado="SELECT MAL"', "sembrado=%r" % {"ubicacion": ubicacion})
        escribir(raiz, {MODULO_RUTA: modulo})
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        de_antes, base = registro(raiz)["capas"]["sql"], linea_base(raiz)["capas"]["sql"]["SQL-01"]
        web.rename(web.with_name("web-al-dia"))
        git_de_prueba(web.parent, "init", "-q", str(web))
        commitear(web, {"c.sql": "SELECT 1\n"}, "un clon atrasado")
        commitear(repo, {"src/sp/sub/c.sql": "SELECT 1\n"}, "una subcarpeta")
        codigo, out, err = correr(["--calibrar", "sql", str(repo / "src" / "sp" / "sub"), "--raiz", str(raiz), "--guardar"])
        assert codigo == 1 and "SQL-01 conserva su calibración" in out and "no se guarda nada" not in err, ("lo aceptado es de la que no se probó", codigo, out, err)
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"] == base
        renombrar(repo, "src/sp/a.sql", "src/sp/pedidos.sql", "renombra")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "git no pudo leer c.sql" in err, (codigo, out, err)
        assert [linea for linea in out.splitlines() if linea.startswith("SQL-01 ")] == [
            "SQL-01 conserva su calibración del %s: no se volvió a probar, porque este clon no tiene el commit de su error. Tráelo con git fetch y vuelve a calibrar"
            % de_antes["SQL-01"]["fecha"]], out
        ahora = registro(raiz)["capas"]["sql"]
        assert ahora["SQL-01"] == de_antes["SQL-01"] and ahora["SQL-02"]["corpus"]["commit"] != de_antes["SQL-02"]["corpus"]["commit"], ahora
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"] == base, "su código aceptado, con la ruta del commit de su calibración"
        assert M.calibracion.confirmados(M.calibracion.de_la_linea_base(M.calibracion.registro(raiz), "sql", "SQL-01")) == 1, "y sigue valiendo"
        escribir(raiz, {MODULO_RUTA: modulo + "# cambió\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "SQL-01 solo avisa: falló al calibrar y no se guardó" in out.splitlines(), ("si el módulo cambió, como antes", codigo, out, err)
        assert sorted(registro(raiz)["capas"]["sql"]) == ["SQL-02"], registro(raiz)


def test_lo_que_entra_mientras_un_clon_atrasado_calibra_se_cuenta_como_escape_cuando_calibra_uno_al_dia():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        con_otro_repo_en_la_capa(raiz, repo, {"c.sql": "SELECT MAL\n"})
        web = Path(raiz) / "equipo" / "web"
        ubicacion = "web:c.sql@%s:1-1" % git_de_prueba(web, "rev-parse", "HEAD")
        escribir(raiz, {MODULO_RUTA: LEGADO.replace('sembrado="SELECT MAL"', "sembrado=%r" % {"ubicacion": ubicacion})})
        with fecha_fija((2026, 12, 14)):
            assert calibrar_legado(raiz, repo)[0] == 0
        commitear(repo, {"src/sp/a.sql": "SELECT 1\n", "src/sp/b.sql": "SELECT MAL\n"}, "corrige uno y entra otro")
        web.rename(web.with_name("web-al-dia"))
        git_de_prueba(web.parent, "init", "-q", str(web))
        commitear(web, {"c.sql": "SELECT 1\n"}, "un clon atrasado")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "SQL-01 conserva su calibración del 2026-12-14" in out and "escapes de " not in out, (codigo, out, err)
        web.rename(web.with_name("web-atrasado"))
        web.with_name("web-al-dia").rename(web)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and escapes_de("SQL-01", 1, "2026-12-14") in out.splitlines(), (codigo, out, err)


def test_una_regla_que_revienta_no_conserva_su_calibracion_aunque_el_modulo_no_cambie():
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo)[0] == 0 and sorted(registro(raiz)["capas"]["sql"]) == ["SQL-01", "SQL-02"]
        escribir(repo, {"src/sp/b.sql": "BOOMSQL-01\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "SQL-01 solo avisa: falló al calibrar y no se guardó" in out.splitlines(), (codigo, out, err)
        assert sorted(registro(raiz)["capas"]["sql"]) == ["SQL-02"], registro(raiz)


def test_un_registro_con_una_clave_nueva_no_manda_a_borrarlo_sino_a_actualizar():
    mas_nuevo = "puede ser de un odd-ws más nuevo que el tuyo: actualízalo antes de tocar el archivo"
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        for relativa, args in ((REGISTRO, ()), (LINEA_BASE, legado)):
            sano = (Path(raiz) / relativa).read_text(encoding="utf-8")
            escribir(raiz, {relativa: json.dumps(dict(json.loads(sano), nueva=1))})
            codigo, out, err = calibrar_legado(raiz, repo, *args)
            assert codigo == 2 and out == "" and "nueva no es una clave conocida" in err and mas_nuevo in err and "borra" not in err, (relativa, codigo, out, err)
            escribir(raiz, {relativa: sano})


def test_si_git_no_puede_leer_el_corpus_guardar_no_toca_la_linea_base_ni_la_calibracion():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        registro = Path(raiz) / ".claude" / "registro"
        antes = {p.name: p.read_bytes() for p in registro.iterdir()}
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        for extra in ((), legado):
            codigo, out, err = calibrar_legado(raiz, repo, *extra)
            assert codigo == 1 and "salen porque" not in out, (extra, codigo, out, err)
            assert "git no pudo leer el estado del corpus" in err, (extra, err)
            assert {p.name: p.read_bytes() for p in registro.iterdir()} == antes, extra


def test_un_git_que_no_termina_que_falta_o_con_el_repo_roto_tampoco_borra_la_linea_base():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        registro = Path(raiz) / ".claude" / "registro"
        antes = {p.name: p.read_bytes() for p in registro.iterdir()}
        original = M._git_del_corpus

        def sin_terminar(real, *args):
            if args[0] == "status":
                raise subprocess.TimeoutExpired(["git"], M.TOPE_DE_GIT)
            return original(real, *args)

        def sin_git(real, *args):
            raise FileNotFoundError(2, "no se encuentra git")

        for falsa, motivo in ((sin_terminar, "(no terminó en %d s)" % M.TOPE_DE_GIT), (sin_git, "(FileNotFoundError: ")):
            M._git_del_corpus = falsa
            try:
                codigo, out, err = calibrar_legado(raiz, repo)
            finally:
                M._git_del_corpus = original
            assert codigo == 1 and "git no pudo leer el estado del corpus " + motivo in err, (motivo, codigo, out, err)
            assert {p.name: p.read_bytes() for p in registro.iterdir()} == antes, motivo
        (repo / ".git" / "HEAD").write_bytes(b"no es una referencia\n")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "git no pudo leer el estado del corpus (" in err, (codigo, out, err)
        assert {p.name: p.read_bytes() for p in registro.iterdir()} == antes


def test_una_falla_de_git_no_frena_guardar_en_una_capa_sin_linea_base_ni_toca_la_de_otra():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "doc/a.md": "SELECT MAL\n"}) as (raiz, repo, _):
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {
            "sql": {"extensions": [".sql"], "repos": ["db"]}, "docs": {"extensions": [".md"], "repos": ["db"]}}}),
            ".claude/reglas/verificar_docs.py": LEGADO})
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        antes = linea_base(raiz)
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        codigo, out, err = correr(["--calibrar", "docs", str(repo / "doc"), "--raiz", str(raiz), "--guardar"])
        assert codigo == 0 and "calibracion guardada en" in out, (codigo, out, err)
        assert linea_base(raiz) == antes


def test_un_corpus_de_un_repo_declarado_sin_git_sigue_fuera_de_git():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        (repo / ".git").rename(repo / "no-es-git")
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 2 and "el corpus no está en un repo de git" in err, (codigo, out, err)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "1 entradas salen porque el corpus cambió" in out.splitlines(), (codigo, out, err)


def test_con_el_git_roto_en_la_carpeta_del_corpus_o_como_archivo_tampoco_borra_la_linea_base():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        en_la_raiz = ["--calibrar", "sql", str(repo), "--raiz", str(raiz), "--guardar"]
        assert correr(en_la_raiz + ["--legado", "SQL-01=" + grupo("SELECT MAL")])[0] == 0
        registro = Path(raiz) / ".claude" / "registro"
        antes = {p.name: p.read_bytes() for p in registro.iterdir()}
        (repo / ".git" / "HEAD").write_bytes(b"no es una referencia\n")
        codigo, out, err = correr(en_la_raiz)
        assert codigo == 1 and "git no pudo leer el estado del corpus (" in err, (codigo, out, err)
        assert {p.name: p.read_bytes() for p in registro.iterdir()} == antes
        (repo / ".git").rename(repo / "git-movido")
        (repo / ".git").write_text("gitdir: " + str(repo / "no-existe") + "\n", encoding="utf-8")
        codigo, out, err = correr(en_la_raiz)
        assert codigo == 1 and "git no pudo leer el estado del corpus (" in err, (codigo, out, err)
        assert {p.name: p.read_bytes() for p in registro.iterdir()} == antes


def test_legado_sin_linea_base_con_git_roto_sale_con_1_sin_escribir():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        registro = Path(raiz) / ".claude" / "registro"
        antes = {p.name: p.read_bytes() for p in registro.iterdir()} if registro.is_dir() else {}
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 1 and "git no pudo leer el estado del corpus (" in err, (codigo, out, err)
        assert ({p.name: p.read_bytes() for p in registro.iterdir()} if registro.is_dir() else {}) == antes


def test_sin_linea_base_una_falla_de_git_en_el_corpus_no_frena_guardar():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "calibracion guardada en" in out, (codigo, out, err)
        assert not (Path(raiz) / LINEA_BASE).exists()


def test_la_cita_del_grupo_se_corta_y_guardado_no_trae_valores_por_defecto():
    from verificar_capa import LARGO_DE_LA_CITA
    largo = "SELECT MAL " + "x" * 2 * LARGO_DE_LA_CITA
    with repo_con_legado({"src/sp/a.sql": largo + "\n"}) as (raiz, repo, _):
        codigo, out, err = calibrar_legado(raiz, repo)
        linea = [l for l in out.splitlines() if l.startswith("  grupo ")][0]
        cita = linea.split(": «", 1)[1]
        assert cita == largo[:LARGO_DE_LA_CITA - 1] + "…»" and grupo(largo) in linea, linea
    assert M.Guardado._field_defaults == {}, "sin valores por defecto, quien construya un Guardado decide cada campo"


def sin_commitear(n, *rutas):
    return "  sin commitear aciertos=%d: cuentan como nuevos, corrígelos (%s)" % (n, ", ".join(rutas))


def test_se_acepta_por_archivo_y_fragmento_lo_que_esta_en_head_y_sigue_en_el_disco_y_lo_demas_cuenta_como_nuevo():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b.sql": "SELECT MAL\nSELECT MAL\nSELECT PEOR MAL\n",
                          "src/sp/c.sql": "SELECT MAL\n"}) as (raiz, repo, cabeza):
        legado = ("--legado", "SQL-01=%s,%s" % (grupo("SELECT MAL"), grupo("SELECT PEOR MAL")))
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n", "src/sp/nuevo.sql": "SELECT MAL\n", "src/sp/notas.txt": "x\n",
                        "src/sp/b.sql": "SELECT 1\nSELECT  MAL\nSELECT PEOR MAL\n"})
        codigo, out, err = calibrar_legado(raiz, repo, *legado)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1), ("src/sp/b.sql", "SELECT MAL", 1),
                                            ("src/sp/b.sql", "SELECT PEOR MAL", 1), ("src/sp/c.sql", "SELECT MAL", 1)], linea_base(raiz)
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["corpus"]["commit"] == cabeza, linea_base(raiz)
        assert "SQL-01 solo avisa: 2 aciertos en bloqueo sin confirmar en el corpus (4 confirmados en la línea base)" in out.splitlines(), out
        assert sin_commitear(2, "src/sp/a.sql", "src/sp/nuevo.sql") in out.splitlines(), out
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n", "src/sp/nuevo.sql": "SELECT 1\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "SQL-01 puede bloquear lo nuevo (4 aciertos en bloqueo confirmados en la línea base)" in out.splitlines(), out


def test_el_codigo_viejo_en_utf16_o_que_git_guarda_filtrado_se_cuenta_y_se_acepta():
    filtro = ('import sys\nc = sys.stdin.buffer.read()\nsys.stdout.buffer.write(c.hex().encode("ascii") + b"\\n" if sys.argv[1] == "clean" '
              'else bytes.fromhex(c.decode("ascii")))\n')
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\n"}) as (raiz, repo, _):
        escribir(raiz, {"filtro.py": filtro})
        for sentido in ("clean", "smudge"):
            git_de_prueba(repo, "config", "filter.guarda." + sentido,
                          '"%s" "%s" %s' % (Path(sys.executable).as_posix(), (Path(raiz) / "filtro.py").as_posix(), sentido))
        escribir(repo, {".gitattributes": "src/sp/filtro.sql filter=guarda\n", "src/sp/filtro.sql": "SELECT MAL\nSELECT 2\n"})
        for nombre, codificacion in (("le", "utf-16-le"), ("be", "utf-16-be")):
            (repo / "src" / "sp" / (nombre + ".sql")).write_bytes(("\ufeffSELECT MAL\r\nSELECT 2\r\n").encode(codificacion))
        git_de_prueba(repo, "add", "-A")
        git_de_prueba(repo, "commit", "-q", "-m", "tres formas")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "SQL-01: 3 aciertos en 3 de 4 archivos" in out.splitlines(), (codigo, out, err)
        for nombre, codificacion in (("filtro", "utf-8"), ("le", "utf-16-le"), ("be", "utf-16-be")):
            (repo / "src" / "sp" / (nombre + ".sql")).write_bytes(
                (("" if codificacion == "utf-8" else "\ufeff") + "SELECT 0\r\nSELECT MAL\r\nSELECT 2\r\n").encode(codificacion))
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert (codigo, err) == (0, "") and "sin commitear" not in out, "sus copias ya estaban en HEAD: %r" % ((codigo, out, err),)
        assert entradas(raiz, "SQL-01") == [("src/sp/%s.sql" % nombre, "SELECT MAL", 1) for nombre in ("be", "filtro", "le")], linea_base(raiz)
        git_de_prueba(repo, "config", "filter.guarda.smudge", "false")
        git_de_prueba(repo, "config", "filter.guarda.required", "true")
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 0 and sin_commitear(1, "src/sp/filtro.sql") in out.splitlines(), "si git no lo muestra, no se da por viejo: %r" % ((codigo, out, err),)


def test_lo_que_estaba_en_head_se_cuenta_con_los_mismos_fines_de_linea_ruta_y_mayusculas_que_en_el_disco():
    solo_en_la_carpeta = LEGADO.replace('def _con(ctx, id_, marca):\n', 'def _con(ctx, id_, marca):\n    if ctx["relativa"] != "a.sql":\n        return []\n')
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\n"}) as (raiz, repo, _):
        instancia_con_el_repo(raiz, repo, solo_en_la_carpeta)
        escribir(repo, {"src/sp/a.sql": "SELECT 1\r\nSELECT MAL\r\nx OJO\r\n"})
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"), "--legado", "SQL-02=" + grupo("x ojo"))
        assert (codigo, err) == (0, "") and "sin commitear" not in out, (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)] and entradas(raiz, "SQL-02") == [("src/sp/a.sql", "x ojo", 1)]


def test_una_carpeta_que_git_conoce_con_otras_mayusculas_sigue_siendo_lo_commiteado():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        if not (repo / "SRC").exists():
            print("      (este sistema distingue mayúsculas: prueba omitida)")
            return
        (repo / "src" / "sp").rename(repo / "src" / "otro")
        (repo / "src" / "otro").rename(repo / "src" / "SP")
        escribir(repo, {"src/SP/a.sql": "SELECT MAL\nSELECT 1\nSELECT MAL\n"})
        codigo, out, err = correr(["--calibrar", "sql", str(repo), "--raiz", str(raiz), "--guardar", "--legado", "SQL-01=" + grupo("SELECT MAL")])
        assert (codigo, err) == (0, "") and sin_commitear(1, "src/SP/a.sql") in out.splitlines(), (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/SP/a.sql", "SELECT MAL", 1)], linea_base(raiz)


def test_sin_commits_o_si_nada_de_lo_pedido_esta_commiteado_no_se_acepta_nada_ni_se_crea_la_linea_base():
    with temporal() as raiz, git_aislado(raiz):
        repo = Path(raiz) / "equipo" / "db"
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
        git_de_prueba(repo, "init", "-q")
        instancia_con_el_repo(raiz, repo, LEGADO)
        for stagear in (False, True):
            if stagear:
                git_de_prueba(repo, "add", "-A")
            codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
            assert (codigo, err) == (0, "") and "SQL-01 solo avisa: 1 aciertos en bloqueo en el corpus" in out.splitlines(), (codigo, out, err)
            assert sin_commitear(1, "src/sp/a.sql") in out.splitlines() and not (Path(raiz) / LINEA_BASE).exists(), (stagear, out)


def test_aceptar_otra_vez_no_le_quita_a_lo_que_ya_estaba_aceptado():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n"}) as (raiz, repo, _):
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
        git_de_prueba(repo, "commit", "-q", "-am", "corrige uno")
        escribir(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n"})
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 2)], linea_base(raiz)


def test_legado_mal_pedido_sale_con_2_sin_escribir_nada():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nBOOMSQL-02\n"}) as (raiz, repo, _):
        g = grupo("SELECT MAL")
        base = ["--calibrar", "sql", str(repo / "src" / "sp"), "--raiz", str(raiz)]
        de_uso = ((["--legado", "SQL-01=" + g], "--legado solo va con --guardar"),
                  (["--guardar", "--legado", "SQL-01"], "--legado"),
                  (["--guardar", "--legado", "SQL-01=xyz"], "--legado"),
                  (["--guardar", "--legado", "=" + g], "--legado"),
                  (["--guardar", "--legado", "SQL-01=%s," % g], "--legado"))
        for extra, mensaje in de_uso:
            codigo, out, err = correr(base + extra)
            assert codigo == 2 and out == "" and mensaje in err, (extra, codigo, out, err)
        malos = (("SQL-09=" + g, "SQL-09 no es una regla de REGLAS de la capa sql"),
                 ("SQL-01=" + "0" * 12, "SQL-01 no tiene el grupo 000000000000 en este corpus"),
                 ("SQL-02=" + g, "SQL-02 falló al calibrar"))
        for legado, mensaje in malos:
            codigo, out, err = calibrar_legado(raiz, repo, "--legado", legado)
            assert codigo == 2 and mensaje in err and "no se guarda" in err, (legado, codigo, out, err)
            assert not (Path(raiz) / ".claude" / "registro").exists(), legado
    with temporal() as raiz:
        instancia(raiz, modulo=LEGADO)
        escribir(raiz, {"db/a.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar(raiz, "--guardar", "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 2 and "la línea base guarda rutas relativas al repo" in err and not (Path(raiz) / ".claude" / "registro").exists(), (codigo, out, err)


def test_una_linea_base_ilegible_no_se_toca_y_confirmar_sobre_ella_es_un_error_de_entorno():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        escribir(raiz, {LINEA_BASE: '{"version": 2, "capas": {}}'})
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert codigo == 2 and out == "" and LINEA_BASE in err and not (Path(raiz) / REGISTRO).exists(), (codigo, out, err)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and (Path(raiz) / REGISTRO).exists() and "línea base guardada" not in out, (codigo, out, err)
        assert err.splitlines() == ["reglas: aviso, %s no se puede leer (version 2 no es la que entiende este plugin (1)): no se toca, "
                                    "y no hay línea base hasta arreglarlo o borrarlo" % LINEA_BASE], err
        assert (Path(raiz) / LINEA_BASE).read_text(encoding="utf-8") == '{"version": 2, "capas": {}}'


def test_las_reglas_de_un_paquete_no_tienen_linea_base():
    with repo_con_legado({"src/sp/a.sql": "SELECT MALO\n"}) as (raiz, repo, _):
        paquete_con_reglas(raiz, "alfa", "sql", "ALF")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and out.splitlines()[-1] == "ALF-01 solo avisa: 1 aciertos en bloqueo en el corpus", (codigo, out, err)
        assert "«MALO»" not in out, out
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "ALF-01=" + grupo("MALO"))
        assert codigo == 2 and "ALF-01 es de un paquete" in err and not (Path(raiz) / LINEA_BASE).exists(), (codigo, out, err)


def test_con_su_legado_confirmado_la_regla_pasa_la_calibracion_y_sin_la_linea_base_vuelve_a_no_pasar():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        ruta = str(Path(raiz) / MODULO_RUTA)
        fuente = M.calibracion.fuente_del_modulo("sql", M.cargar_por_ruta(ruta, "reglas_linea_base_prueba"), ruta)
        hallazgo = {"id": "SQL-01", "modo": "bloqueo", "severidad": "", "linea": 1, "fragmento": "SELECT MAL", "mensaje": "m"}
        assert M.calibracion.aplicar([(fuente, [hallazgo])], raiz, {}) == [hallazgo], "todo su legado está confirmado: la regla pasa"
        os.remove(Path(raiz) / LINEA_BASE)
        sin = M.calibracion.aplicar([(fuente, [hallazgo])], raiz, {})
        assert sin[0]["modo"] == "aviso" and sin[0]["aviso_por"]["motivo"] == "no pasó la calibración", sin


def test_la_ayuda_documenta_legado():
    from odd_ws import linea_base as lb
    [accion] = [a for a in M.construir_parser()._actions if "--legado" in a.option_strings]
    assert lb.RUTA in accion.help and "solo baja" in accion.help.lower() and str(lb.CONTEO_ALTO) in accion.help, accion.help
    assert "Por ahora" not in accion.help and "bloquean uno mas" in accion.help and "git mv" in accion.help, accion.help
    [guardar] = [a for a in M.construir_parser()._actions if "--guardar" in a.option_strings]
    assert "grupo" in guardar.help and lb.RUTA in guardar.help, guardar.help


ESCAPES = ".claude/registro/escapes.jsonl"


def escapes_de(id_, n, desde):
    return "escapes de %s: %d aciertos en bloqueo nuevos desde la calibración del %s, fuera de su línea base" % (id_, n, desde)


def commitear(repo, archivos, mensaje):
    escribir(repo, archivos)
    git_de_prueba(repo, "add", "-A")
    git_de_prueba(repo, "commit", "-q", "-m", mensaje)
    return git_de_prueba(repo, "rev-parse", "HEAD")


def del_registro(raiz):
    carpeta = Path(raiz) / ".claude" / "registro"
    return {p.name: p.read_bytes() for p in carpeta.iterdir()} if carpeta.exists() else {}


def linea_de_escapes(fecha, id_, n, desde, commit):
    return ('{"fecha": "%s", "capa": "sql", "id": "%s", "escapes": %d, "desde": "%s", "repo": "db", "commit": "%s"}\n'
            % (fecha, id_, n, desde, commit))


def linea_de_vuelta(id_, de_la_calibracion, ignora, *aciertos):
    ordenados = sorted((ruta, grupo(fragmento), n) for ruta, fragmento, n in aciertos)
    return ('{"capa": "sql", "id": "%s", "calibracion": "%s", "ignora_mayusculas": %s, "aciertos": [%s]}\n'
            % (id_, de_la_calibracion, "true" if ignora else "false",
               ", ".join('{"ruta": "%s", "grupo": "%s", "conteo": %d}' % acierto for acierto in ordenados)))


def renglones_de_escapes(raiz):
    ruta = Path(raiz) / ESCAPES
    return ruta.read_bytes().splitlines(keepends=True) if ruta.exists() else []


def escapes_anotados(raiz):
    return [json.loads(r) for r in renglones_de_escapes(raiz) if "escapes" in json.loads(r)]


def vueltas_anotadas(raiz):
    return [json.loads(r) for r in renglones_de_escapes(raiz) if "aciertos" in json.loads(r)]


def calibrada_de_legado(aciertos, archivos, commit, fecha):
    return {"huella": huella_de(LEGADO), "atrapa_su_sembrado": True, "aciertos": aciertos, "aciertos_en_bloqueo": aciertos,
            "archivos_del_corpus": archivos, "corpus": {"repo": "db", "commit": commit, "ruta": "src/sp"}, "fecha": fecha}


def test_recalibrar_dice_por_regla_los_escapes_desde_la_calibracion_anterior_y_los_anota_en_escapes_jsonl():
    g_mal, g_peor, g_ojo = grupo("SELECT MAL"), grupo("SELECT PEOR MAL"), grupo("x ojo")
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g_mal, "--legado", "SQL-02=" + g_ojo)
        assert (codigo, err) == (0, "") and "escapes" not in out and not (Path(raiz) / ESCAPES).exists(), (codigo, out, err)
        cabeza = commitear(repo, {"src/sp/a.sql": "SELECT MAL\nx ojo\nSELECT MAL\n", "src/sp/b.sql": "x OJO\nSELECT PEOR MAL\n"}, "lo nuevo")
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "SQL-01: 3 aciertos en 2 de 2 archivos", "SQL-02: 2 aciertos en 2 de 2 archivos", "calibracion guardada en %s" % REGISTRO,
            "línea base guardada en %s" % LINEA_BASE, "escapes anotados en %s" % ESCAPES,
            escapes_de("SQL-01", 2, "2026-12-01"), escapes_de("SQL-02", 1, "2026-12-01"),
            "SQL-01 solo avisa: 2 aciertos en bloqueo sin confirmar en el corpus (1 confirmados en la línea base)",
            "  grupo %s aciertos=2 archivos=1 confirmados=1: «SELECT MAL»" % g_mal,
            "  grupo %s aciertos=1 archivos=1 confirmados=0: «SELECT PEOR MAL»" % g_peor,
            "SQL-02 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (1 confirmados en la línea base)",
            "  grupo %s aciertos=2 archivos=2 confirmados=1: «x ojo»" % g_ojo], out
        calibradas = {"SQL-01": calibrada_de_legado(3, 2, cabeza, "2026-12-14"), "SQL-02": calibrada_de_legado(2, 2, cabeza, "2026-12-14")}
        atada = {id_: M.calibracion.huella_de_la_regla(regla) for id_, regla in calibradas.items()}
        assert (Path(raiz) / ESCAPES).read_bytes() == (
            linea_de_escapes("2026-12-14", "SQL-01", 2, "2026-12-01", cabeza) + linea_de_escapes("2026-12-14", "SQL-02", 1, "2026-12-01", cabeza)
            + linea_de_vuelta("SQL-01", atada["SQL-01"], False, ("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/b.sql", "SELECT PEOR MAL", 1))
            + linea_de_vuelta("SQL-02", atada["SQL-02"], True, ("src/sp/a.sql", "x ojo", 1), ("src/sp/b.sql", "x ojo", 1))).encode("utf-8"), \
            (Path(raiz) / ESCAPES).read_bytes()
        assert (Path(raiz) / REGISTRO).read_bytes() == M.calibracion.serializar({"sql": calibradas}), registro(raiz)
        corpus = {"repo": "db", "commit": cabeza, "ruta": "src/sp"}
        assert (Path(raiz) / LINEA_BASE).read_bytes() == M.linea_base.serializar({"sql": {
            "SQL-01": {"calibracion": atada["SQL-01"], "corpus": corpus, "ignora_mayusculas": False,
                       "entradas": [{"ruta": "src/sp/a.sql", "fragmento": "SELECT MAL", "conteo": 1}]},
            "SQL-02": {"calibracion": atada["SQL-02"], "corpus": corpus, "ignora_mayusculas": True,
                       "entradas": [{"ruta": "src/sp/a.sql", "fragmento": "x ojo", "conteo": 1}]}}}), linea_base(raiz)


def test_sin_guardar_dice_los_mismos_escapes_y_no_escribe_nada():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        commitear(repo, {"src/sp/b.sql": "SELECT MAL\nx OJO\n"}, "lo nuevo")
        antes = del_registro(raiz)
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        lineas = [escapes_de("SQL-01", 1, "2026-12-01"), escapes_de("SQL-02", 1, "2026-12-01")]
        assert (codigo, err) == (0, "") and out.splitlines() == ["SQL-01: 2 aciertos en 2 de 2 archivos", "SQL-02: 2 aciertos en 2 de 2 archivos"] + lineas, \
            (codigo, out, err)
        assert del_registro(raiz) == antes, "sin --guardar no escribe nada"
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and [l for l in out.splitlines() if l.startswith("escapes de ")] == lineas, (codigo, out, err)


def test_la_primera_calibracion_y_una_regla_sin_calibracion_previa_no_tienen_escapes():
    con_otra_regla = LEGADO.replace("REGLAS = (\n", 'def sql_03(ctx):\n    return _con(ctx, "SQL-03", "PEOR")\n\n\nREGLAS = (\n'
                                    '    types.SimpleNamespace(id="SQL-03", sembrado="SELECT PEOR", verificar=sql_03),\n')
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\n"}) as (raiz, repo, _):
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert (codigo, out, err) == (0, "SQL-01: 1 acierto en 1 de 1 archivo\nSQL-02: 1 acierto en 1 de 1 archivo\n", ""), (codigo, out, err)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "escapes" not in out and escapes_anotados(raiz) == [], (codigo, out, err)
        escribir(raiz, {MODULO_RUTA: con_otra_regla})
        commitear(repo, {"src/sp/b.sql": "SELECT PEOR\n"}, "una regla nueva y su acierto")
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert (codigo, err) == (0, "") and out.splitlines() == ["SQL-03: 1 acierto en 1 de 2 archivos", "SQL-01: 1 acierto en 1 de 2 archivos",
                                                                  "SQL-02: 1 acierto en 1 de 2 archivos"], (codigo, out, err)
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "SQL-03 solo avisa: 1 aciertos en bloqueo en el corpus" in out.splitlines(), (codigo, out, err)
        assert "escapes" not in out and escapes_anotados(raiz) == [], "SQL-03 no estaba calibrada: su acierto no es un escape"


def test_lo_que_ya_estaba_en_el_corpus_o_venia_de_otra_carpeta_no_son_escapes_y_los_nuevos_se_suman_al_final():
    with fecha_fija((2026, 12, 14)), repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n",
                                                      "src/sp/sub/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        sub = ["--calibrar", "sql", str(repo / "src" / "sp" / "sub"), "--raiz", str(raiz), "--guardar"]
        assert correr(sub)[0] == 0
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "SQL-01 solo avisa: 3 aciertos en bloqueo en el corpus" in out.splitlines(), (codigo, out, err)
        assert "escapes" not in out, "la calibración anterior era de otra carpeta: lo de a.sql no entró, el corpus creció"
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "escapes" not in out, "los 3 sin confirmar ya estaban en la calibración anterior"
        cabeza = commitear(repo, {"src/sp/c.sql": "SELECT MAL\n"}, "uno nuevo")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and escapes_de("SQL-01", 1, "2026-12-14") in out.splitlines(), (codigo, out, err)
        primera = linea_de_escapes("2026-12-14", "SQL-01", 1, "2026-12-14", cabeza).encode("utf-8")
        de_los_escapes = lambda: b"".join(r for r in renglones_de_escapes(raiz) if "escapes" in json.loads(r))
        assert de_los_escapes() == primera
        otra = commitear(repo, {"src/sp/d.sql": "SELECT MAL\nSELECT MAL\n"}, "dos más")
        assert calibrar_legado(raiz, repo)[0] == 0
        assert de_los_escapes() == primera + linea_de_escapes("2026-12-14", "SQL-01", 2, "2026-12-14", otra).encode("utf-8")
        assert [(v["id"], v["calibracion"]) for v in vueltas_anotadas(raiz)] == \
            [("SQL-01", M.calibracion.huella_de_la_regla(registro(raiz)["capas"]["sql"]["SQL-01"]))], "una sola vuelta por regla, la última"


def test_con_otra_normalizacion_la_linea_base_anterior_no_se_compara_y_no_hay_escapes():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        escribir(raiz, {MODULO_RUTA: LEGADO.replace('verificar=sql_01)', 'verificar=sql_01, ignora_mayusculas=True)')})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "1 entradas salen porque el corpus cambió" in out.splitlines(), (codigo, out, err)
        assert "escapes" not in out and escapes_anotados(raiz) == [], "los 2 confirmados no entraron: cambió la regla"


def test_sin_escapes_la_salida_y_lo_guardado_son_los_de_siempre():
    with fecha_fija((2026, 12, 1)), repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT PEOR MAL\nx ojo\n"}) as (raiz, repo, _):
        primera_sin_guardar = calibrar_sin_guardar(raiz, repo)
        assert primera_sin_guardar == (0, "SQL-01: 2 aciertos en 1 de 1 archivo\nSQL-02: 1 acierto en 1 de 1 archivo\n", ""), primera_sin_guardar
        primera = calibrar_legado(raiz, repo)
        assert primera[0] == 0 and primera[2] == "", primera
        guardado = del_registro(raiz)
        assert sorted(guardado) == ["calibracion.json", "escapes.jsonl"] and escapes_anotados(raiz) == [], sorted(guardado)
        assert [v["id"] for v in vueltas_anotadas(raiz)] == ["SQL-01", "SQL-02"], "las reglas con aciertos sin confirmar guardan su vuelta"
        assert calibrar_legado(raiz, repo) == primera and del_registro(raiz) == guardado, "recalibrar sin nada nuevo da lo mismo"
        assert calibrar_sin_guardar(raiz, repo) == primera_sin_guardar, "sin --guardar, con calibración previa, la salida de siempre"
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[2:5] == ["calibracion guardada en %s" % REGISTRO, "línea base guardada en %s" % LINEA_BASE,
                                         "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (1 confirmados en la "
                                         "línea base)"], out
        assert "escapes" not in out and sorted(del_registro(raiz)) == ["calibracion.json", "escapes.jsonl", "linea-base.json"], out
        assert escapes_anotados(raiz) == [] and del_registro(raiz)["calibracion.json"] == guardado["calibracion.json"], out
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)


def test_si_git_no_puede_leer_el_corpus_sin_guardar_no_dice_escapes():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        commitear(repo, {"src/sp/b.sql": "SELECT MAL\n"}, "uno nuevo")
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert codigo == 0 and escapes_de("SQL-01", 1, registro(raiz)["capas"]["sql"]["SQL-01"]["fecha"]) in out.splitlines(), (out, err)
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert codigo == 0 and out.splitlines() == ["SQL-01: 2 aciertos en 2 de 2 archivos", "SQL-02: sin aciertos en 2 archivos"], (codigo, out, err)
        assert "git no pudo leer el corpus" in err, "sin las rutas desde la raíz de git, la línea base no se compara: %s" % err


def test_una_regla_que_falla_al_calibrar_no_anota_escapes_y_las_demas_si():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo)[0] == 0
        desde = registro(raiz)["capas"]["sql"]["SQL-02"]["fecha"]
        commitear(repo, {"src/sp/b.sql": "SELECT MAL\nx OJO\n", "src/sp/c.sql": "BOOMSQL-01\n"}, "lo nuevo y una que revienta")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "SQL-01 solo avisa: falló al calibrar y no se guardó" in out.splitlines(), (codigo, out, err)
        assert [l for l in out.splitlines() if l.startswith("escapes de ")] == [escapes_de("SQL-02", 1, desde)], out
        anotadas = escapes_anotados(raiz)
        assert [(l["id"], l["escapes"]) for l in anotadas] == [("SQL-02", 1)], anotadas
        assert [v["id"] for v in vueltas_anotadas(raiz)] == ["SQL-02"], "la que falló no tiene entrada, así que tampoco vuelta"


NO_SE_GUARDA_NADA = "reglas: no se guarda nada, para no perder los escapes de esta recalibración: arréglalo y vuelve a correr"


def guardados(raiz, *relativas):
    return {relativa: (Path(raiz) / relativa).read_bytes() if (Path(raiz) / relativa).exists() else None for relativa in relativas}


def test_si_escapes_jsonl_no_se_puede_escribir_la_recalibracion_no_guarda_nada_lo_dice_y_no_pierde_los_escapes():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        cabeza = commitear(repo, {"src/sp/b.sql": "SELECT MAL\n"}, "uno nuevo")
        antes = guardados(raiz, REGISTRO, LINEA_BASE, ESCAPES)
        assert antes[ESCAPES] is None, "con todo confirmado, la primera no guarda vuelta"
        (Path(raiz) / (ESCAPES + ".nuevo")).mkdir()
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and len(err.splitlines()) == 2 and err.splitlines()[0].startswith("reglas: no se pudo escribir %s: " % ESCAPES), \
            (codigo, out, err)
        assert err.splitlines()[1] == NO_SE_GUARDA_NADA and "guardada" not in out, (out, err)
        assert guardados(raiz, REGISTRO, LINEA_BASE, ESCAPES) == antes, "no guarda nada: ni la calibración ni la línea base"
        (Path(raiz) / (ESCAPES + ".nuevo")).rmdir()
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and escapes_de("SQL-01", 1, "2026-12-01") in out.splitlines(), "no se perdieron: %s" % out
        assert escapes_anotados(raiz) == [json.loads(linea_de_escapes("2026-12-14", "SQL-01", 1, "2026-12-01", cabeza))]


@contextlib.contextmanager
def falla_al_reemplazar(nombre):
    real = os.replace

    def reemplazar(origen, destino, *args, **kwargs):
        if os.path.basename(str(destino)) == nombre:
            raise PermissionError(errno.EACCES, "otro proceso lo tiene abierto", str(destino))
        return real(origen, destino, *args, **kwargs)

    os.replace = reemplazar
    try:
        yield
    finally:
        os.replace = real


def test_si_escapes_jsonl_falla_despues_de_guardar_la_calibracion_se_deshace_y_los_escapes_no_se_pierden_ni_se_duplican():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        de_antes = linea_de_escapes("2026-11-20", "SQL-02", 1, "2026-11-01", "a" * 40)
        escribir(raiz, {ESCAPES: de_antes})
        cabeza = commitear(repo, {"src/sp/b.sql": "SELECT MAL\n"}, "uno nuevo")
        antes = guardados(raiz, REGISTRO, LINEA_BASE, ESCAPES)
        with fecha_fija((2026, 12, 14)), falla_al_reemplazar("escapes.jsonl"):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and "guardada" not in out and len(err.splitlines()) == 2, (codigo, out, err)
        assert err.splitlines()[0].startswith("reglas: no se pudo escribir %s: [Errno %d] otro proceso lo tiene abierto" % (ESCAPES, errno.EACCES))
        assert err.splitlines()[1] == ("reglas: se deshizo lo guardado (%s, %s), así que los escapes de esta recalibración no se pierden: "
                                       "arréglalo y vuelve a correr" % (LINEA_BASE, REGISTRO)), err
        assert guardados(raiz, REGISTRO, LINEA_BASE, ESCAPES) == antes, "la calibración y la línea base vuelven a como estaban"
        assert sorted(p.name for p in (Path(raiz) / ".claude" / "registro").iterdir()) == ["calibracion.json", "escapes.jsonl", "linea-base.json"]
        for _ in range(2):
            with fecha_fija((2026, 12, 14)):
                codigo, out, err = calibrar_legado(raiz, repo)
            assert (codigo, err) == (0, ""), (codigo, out, err)
        assert escapes_anotados(raiz) == [json.loads(de_antes), json.loads(linea_de_escapes("2026-12-14", "SQL-01", 1, "2026-12-01", cabeza))], \
            "se anotan una vez, con la fecha de la calibración anterior"


def test_si_la_calibracion_no_se_puede_escribir_no_anota_los_escapes_y_despues_no_se_duplican():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        cabeza = commitear(repo, {"src/sp/b.sql": "SELECT MAL\n"}, "uno nuevo")
        calibracion_antes = (Path(raiz) / REGISTRO).read_bytes()
        (Path(raiz) / (REGISTRO + ".nuevo")).mkdir()
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and len(err.splitlines()) == 1 and err.startswith("reglas: no se pudo escribir %s: " % REGISTRO), (codigo, out, err)
        assert (Path(raiz) / REGISTRO).read_bytes() == calibracion_antes and not (Path(raiz) / ESCAPES).exists(), "sin calibración, sin escapes"
        assert sorted(p.name for p in (Path(raiz) / ".claude" / "registro").iterdir()) == ["calibracion.json", "calibracion.json.nuevo",
                                                                                         "linea-base.json"], "no deja el temporal de escapes"
        (Path(raiz) / (REGISTRO + ".nuevo")).rmdir()
        for _ in range(2):
            with fecha_fija((2026, 12, 14)):
                codigo, out, err = calibrar_legado(raiz, repo)
            assert (codigo, err) == (0, ""), (codigo, out, err)
        assert escapes_anotados(raiz) == [json.loads(linea_de_escapes("2026-12-14", "SQL-01", 1, "2026-12-01", cabeza))], escapes_anotados(raiz)


AVISO_SIN_LA_VUELTA = ("reglas: aviso, no se guardaron en %s los aciertos de esta calibración (%s): la próxima recalibración cuenta "
                       "los escapes por número")


def test_sin_escapes_si_escapes_jsonl_no_se_puede_escribir_guarda_la_calibracion_y_avisa():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        (Path(raiz) / (ESCAPES + ".nuevo")).mkdir(parents=True)
        with fecha_fija((2026, 12, 1)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "calibracion guardada en %s" % REGISTRO in out.splitlines(), (codigo, out, err)
        assert len(err.splitlines()) == 1 and err.startswith("reglas: aviso, no se guardaron en %s los aciertos de esta calibración (" % ESCAPES), err
        assert err.rstrip("\n").endswith("): la próxima recalibración cuenta los escapes por número"), err
        assert (Path(raiz) / REGISTRO).exists() and not (Path(raiz) / ESCAPES).exists(), "la primera calibración se guarda igual"
        (Path(raiz) / (ESCAPES + ".nuevo")).rmdir()
        with fecha_fija((2026, 12, 2)):
            assert calibrar_legado(raiz, repo)[0] == 0 and [v["id"] for v in vueltas_anotadas(raiz)] == ["SQL-01"]
        antes = guardados(raiz, ESCAPES)
        with fecha_fija((2026, 12, 3)), falla_al_reemplazar("escapes.jsonl"):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and "calibracion guardada en %s" % REGISTRO in out.splitlines(), (codigo, out, err)
        assert len(err.splitlines()) == 1 and err.startswith(AVISO_SIN_LA_VUELTA.split("(")[0] % ESCAPES + "([Errno %d] otro proceso lo tiene abierto: "
                                                             % errno.EACCES), err
        assert err.rstrip("\n").endswith("): la próxima recalibración cuenta los escapes por número"), err
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["fecha"] == "2026-12-03" and guardados(raiz, ESCAPES) == antes, \
            "guarda la calibración y deja escapes.jsonl como estaba"
        assert not (Path(raiz) / (ESCAPES + ".nuevo")).exists(), "no deja el temporal"
        (Path(raiz) / ESCAPES).unlink()
        (Path(raiz) / ESCAPES).mkdir()
        with fecha_fija((2026, 12, 4)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 0 and len(err.splitlines()) == 1 and err.startswith(AVISO_SIN_LA_VUELTA.split("(")[0] % ESCAPES + "("), (codigo, out, err)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["fecha"] == "2026-12-04", "sin poder leerlo, tampoco frena una calibración sin escapes"


@contextlib.contextmanager
def falla_al_reemplazar_desde(nombre, vez):
    real, veces = os.replace, {}

    def reemplazar(origen, destino, *args, **kwargs):
        base = os.path.basename(str(destino))
        veces[base] = veces.get(base, 0) + 1
        if base == "escapes.jsonl" or (base == nombre and veces[base] >= vez):
            raise PermissionError(errno.EACCES, "otro proceso lo tiene abierto", str(destino))
        return real(origen, destino, *args, **kwargs)

    os.replace = reemplazar
    try:
        yield
    finally:
        os.replace = real


def test_si_no_se_puede_deshacer_la_calibracion_la_linea_base_queda_atada_a_ella():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        commitear(repo, {"src/sp/b.sql": "SELECT MAL\n"}, "uno nuevo")
        antes = guardados(raiz, REGISTRO, LINEA_BASE)
        with fecha_fija((2026, 12, 14)), falla_al_reemplazar_desde("calibracion.json", 2):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert codigo == 1 and len(err.splitlines()) == 2, (codigo, out, err)
        assert err.splitlines()[1].startswith("reglas: no se pudo devolver %s a como estaba: " % REGISTRO), err
        assert err.splitlines()[1].endswith("; quedó guardado sin los escapes de esta recalibración"), err
        ahora = guardados(raiz, REGISTRO, LINEA_BASE)
        assert ahora[REGISTRO] != antes[REGISTRO] and ahora[LINEA_BASE] != antes[LINEA_BASE], "quedan las dos nuevas, juntas"
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert codigo == 0 and "SQL-01: 2 aciertos en 2 de 2 archivos" in out.splitlines(), (codigo, out, err)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["aciertos_en_bloqueo"] == 2 and entradas(raiz, "SQL-01") == [
            ("src/sp/a.sql", "SELECT MAL", 1)], "la línea base sigue atada a la calibración nueva"


SELECT_PEOR = "SELECT MAL\nSELECT PEOR MAL\nx ojo\n"
CORREGIDO_Y_NUEVO = "SELECT MAL\nSELECT OTRO MAL\nx ojo\n"


def test_un_escape_se_cuenta_por_acierto_y_uno_viejo_corregido_no_tapa_uno_nuevo():
    with repo_con_legado({"src/sp/a.sql": SELECT_PEOR}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        sin_confirmar = "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (1 confirmados en la línea base)"
        assert (codigo, err) == (0, "") and sin_confirmar in out.splitlines(), (codigo, out, err)
        cabeza = commitear(repo, {"src/sp/a.sql": CORREGIDO_Y_NUEVO}, "uno viejo corregido y uno nuevo")
        lineas = [escapes_de("SQL-01", 1, "2026-12-01")]
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert (codigo, err) == (0, "") and [l for l in out.splitlines() if l.startswith("escapes ")] == lineas, (codigo, out, err)
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and [l for l in out.splitlines() if l.startswith("escapes ")] == \
            ["escapes anotados en %s" % ESCAPES] + lineas, (codigo, out, err)
        assert sin_confirmar in out.splitlines(), "la regla sigue con uno sin confirmar: el nuevo"
        assert escapes_anotados(raiz) == [json.loads(linea_de_escapes("2026-12-14", "SQL-01", 1, "2026-12-01", cabeza))], escapes_anotados(raiz)
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "escapes" not in out and len(escapes_anotados(raiz)) == 1, "sin nada nuevo, ningún escape"


def test_con_un_escapes_jsonl_de_antes_sin_los_aciertos_de_la_vuelta_la_cuenta_sigue_siendo_la_neta():
    de_antes = linea_de_escapes("2026-11-20", "SQL-01", 1, "2026-11-01", "a" * 40).encode("utf-8")
    with repo_con_legado({"src/sp/a.sql": SELECT_PEOR}) as (raiz, repo, _):
        with fecha_fija((2026, 12, 1)):
            assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        (Path(raiz) / ESCAPES).write_bytes(de_antes)
        commitear(repo, {"src/sp/a.sql": CORREGIDO_Y_NUEVO}, "uno viejo corregido y uno nuevo")
        codigo, out, err = calibrar_sin_guardar(raiz, repo)
        assert (codigo, err) == (0, "") and "escapes" not in out, (codigo, out, err)
        with fecha_fija((2026, 12, 14)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "escapes" not in out, "sin la vuelta, la cuenta neta de antes: %s" % out
        assert renglones_de_escapes(raiz)[0] == de_antes and escapes_anotados(raiz) == [json.loads(de_antes)], renglones_de_escapes(raiz)
        assert [v["id"] for v in vueltas_anotadas(raiz)] == ["SQL-01", "SQL-02"], "desde esta vuelta guarda los aciertos para la siguiente"
        commitear(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT TERCER MAL\nx ojo\n"}, "otro corregido y otro nuevo")
        with fecha_fija((2026, 12, 15)):
            codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and escapes_de("SQL-01", 1, "2026-12-14") in out.splitlines(), "la siguiente ya cuenta por acierto"


def renombrar(repo, vieja, nueva, mensaje=None):
    (repo / nueva).parent.mkdir(parents=True, exist_ok=True)
    git_de_prueba(repo, "mv", vieja, nueva)
    if mensaje:
        git_de_prueba(repo, "commit", "-q", "-m", mensaje)


def test_un_archivo_renombrado_conserva_su_legado_al_recalibrar_y_no_deja_escapes():
    for commiteado in (True, False):
        with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nx ojo\nSELECT 1\n", "src/sp/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
            legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"), "--legado", "SQL-02=" + grupo("x ojo"))
            assert calibrar_legado(raiz, repo, *legado)[0] == 0
            renombrar(repo, "src/sp/a.sql", "src/sp/ventas/pedidos.sql", "mueve a" if commiteado else None)
            assert "escapes" not in calibrar_sin_guardar(raiz, repo)[1], "sin --guardar tampoco los dice"
            codigo, out, err = calibrar_legado(raiz, repo)
            assert (codigo, err) == (0, "") and "escapes" not in out and "salen porque" not in out, (commiteado, codigo, out, err)
            assert "SQL-01 puede bloquear lo nuevo (2 aciertos en bloqueo confirmados en la línea base)" in out.splitlines(), out
            assert "SQL-02 puede bloquear lo nuevo (1 aciertos en bloqueo confirmados en la línea base)" in out.splitlines(), out
            assert entradas(raiz, "SQL-01") == [("src/sp/b.sql", "SELECT MAL", 1), ("src/sp/ventas/pedidos.sql", "SELECT MAL", 1)], linea_base(raiz)
            assert entradas(raiz, "SQL-02") == [("src/sp/ventas/pedidos.sql", "x ojo", 1)], linea_base(raiz)
            assert renglones_de_escapes(raiz) == [], renglones_de_escapes(raiz)
            escribir(repo, {"src/sp/ventas/pedidos.sql": "SELECT MAL\nx ojo\nSELECT 1\nSELECT MAL\n"})
            codigo, out, err = calibrar_legado(raiz, repo)
            assert codigo == 0 and [e["escapes"] for e in escapes_anotados(raiz)] == [1], "control: lo que sí es nuevo se sigue contando"


def test_lo_que_no_se_acepto_en_un_archivo_renombrado_tampoco_es_un_escape():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\nSELECT PEOR MAL\nSELECT 1\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        renombrar(repo, "src/sp/a.sql", "src/sp/pedidos.sql", "renombra")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "escapes" not in out and escapes_anotados(raiz) == [], (codigo, out, err)
        assert "SQL-01 solo avisa: 1 aciertos en bloqueo sin confirmar en el corpus (1 confirmados en la línea base)" in out.splitlines(), out
        assert [[a["ruta"] for a in v["aciertos"]] for v in vueltas_anotadas(raiz)] == [["src/sp/pedidos.sql"] * 2], vueltas_anotadas(raiz)


def test_un_archivo_que_salio_de_la_carpeta_del_corpus_no_arrastra_su_legado():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b.sql": "SELECT 1\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        renombrar(repo, "src/sp/a.sql", "otra/a.sql", "la saca")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and "salen porque" not in out and linea_base(raiz)["capas"] == {}, (codigo, out, err, linea_base(raiz))


def test_los_renombres_de_este_repo_no_tocan_la_linea_base_de_otro():
    original = M._renombrados
    M._renombrados = lambda carpeta, commit: {"viejo.sql": "nuevo.sql"}
    try:
        for repo, ruta in (("db", "nuevo.sql"), ("otro", "viejo.sql")):
            de_antes = {"corpus": {"repo": repo, "commit": "a" * 40}, "entradas": [{"ruta": "viejo.sql", "grupo": "g", "conteo": 1}]}
            leida, vueltas = M._tras_los_renombres(Path("corpus"), [Path("corpus") / "nuevo.sql"], "sql", {"repo": "db", "commit": "b" * 40},
                                                   M.Anclaje(".", (), (), None), M.Leida({"sql": {"SQL-01": de_antes}}, True, None),
                                                   {("sql", "SQL-01"): [{"aciertos": de_antes["entradas"]}]}, {"SQL-01": de_antes})
            assert [e["ruta"] for e in leida.capas["sql"]["SQL-01"]["entradas"]] == [ruta], (repo, leida)
            assert [a["ruta"] for v in vueltas[("sql", "SQL-01")] for a in v["aciertos"]] == [ruta], (repo, vueltas)
    finally:
        M._renombrados = original


def test_git_busca_renombres_solo_si_falta_un_archivo_y_si_no_puede_lo_avisa():
    pedidos, original = [], M._git_del_corpus
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        M._git_del_corpus = lambda real, *args: pedidos.append(args) or original(real, *args)
        try:
            escribir(repo, {"src/sp/a.sql": "SELECT 1\n"})
            assert calibrar_legado(raiz, repo)[0] == 0 and not [args for args in pedidos if "diff" in args], "corregir un archivo no lo busca"
            shutil.rmtree(repo / ".git", onerror=_quitar)
            (repo / "src/sp/b.sql").rename(repo / "src/sp/c.sql")
            git_de_prueba(repo, "init", "-q")
            commitear(repo, {}, "un clon sin la historia")
            codigo, out, err = calibrar_legado(raiz, repo)
        finally:
            M._git_del_corpus = original
        assert codigo == 0 and len([args for args in pedidos if "diff" in args]) == 1, (codigo, out, err, pedidos)
        assert err.startswith("reglas: aviso, git no pudo decir qué archivos se renombraron desde la última calibración (fatal: bad object ") and \
            err.endswith("): si uno se renombró, su código viejo cuenta como nuevo\n"), err


def test_la_ayuda_documenta_los_escapes():
    [guardar] = [a for a in M.construir_parser()._actions if "--guardar" in a.option_strings]
    assert ESCAPES in guardar.help and "escape" in guardar.help and "sin --guardar" in guardar.help.lower(), guardar.help


FUERA_POR_GIT ="%d archivos quedan fuera del corpus porque un .gitignore los ignora"
FUERA_POR_ENLACE = "%d archivos quedan fuera del corpus porque son un enlace o están dentro de uno"
AVISO_SIN_GIT = "reglas: aviso, git no pudo leer el corpus (%s): los archivos que un .gitignore ignora quedan dentro del corpus"


def calibrar_sin_guardar(raiz, repo):
    return correr(["--calibrar", "sql", str(repo / "src" / "sp"), "--raiz", str(raiz)])


def test_un_archivo_que_un_gitignore_ignora_queda_fuera_del_corpus_y_uno_trackeado_en_su_carpeta_entra():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/gen/forzado.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        escribir(repo, {".gitignore": "gen/\nobj/\nignorado.sql\n", "src/sp/gen/b.sql": "SELECT MAL\n",
                        "src/sp/obj/hondo/c.sql": "SELECT MAL\n", "src/sp/ignorado.sql": "SELECT MAL\n"})
        git_de_prueba(repo, "add", ".gitignore")
        git_de_prueba(repo, "commit", "-q", "-m", "ignorados")
        g = grupo("SELECT MAL")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[:6] == [FUERA_POR_GIT % 3, "SQL-01: 2 aciertos en 2 de 2 archivos", "SQL-02: sin aciertos en 2 archivos",
                                        "calibracion guardada en %s" % REGISTRO, "SQL-01 solo avisa: 2 aciertos en bloqueo en el corpus",
                                        "  grupo %s aciertos=2 archivos=2 confirmados=0: «SELECT MAL»" % g], out
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[5:7] == ["SQL-01 puede bloquear lo nuevo (2 aciertos en bloqueo confirmados en la línea base)",
                                         "  grupo %s aciertos=2 archivos=2 confirmados=2: «SELECT MAL»" % g], out
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1), ("src/sp/gen/forzado.sql", "SELECT MAL", 1)], \
            "un archivo trackeado en una carpeta ignorada sí entra: %r" % linea_base(raiz)
        calibrada = registro(raiz)["capas"]["sql"]["SQL-01"]
        assert (calibrada["aciertos_en_bloqueo"], calibrada["archivos_del_corpus"]) == (2, 2), "calibracion.json no cuenta lo ignorado"


def test_sin_guardar_lo_que_un_gitignore_ignora_tambien_queda_fuera_y_un_archivo_sin_trackear_que_no_se_ignora_sigue():
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\n", "src/sp/gen/forzado.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        escribir(repo, {".gitignore": "gen/\nobj/\n", "src/sp/gen/b.sql": "SELECT MAL\n", "src/sp/obj/hondo/c.sql": "SELECT MAL\n",
                        "src/sp/obj/d.sql": "SELECT MAL\n", "src/sp/nuevo.sql": "SELECT MAL\n"})
        assert calibrar_sin_guardar(raiz, repo) == (0, "%s\nSQL-01: 2 aciertos en 2 de 3 archivos\nSQL-02: sin aciertos en 3 archivos\n" % (FUERA_POR_GIT % 3),
                                                    ""), calibrar_sin_guardar(raiz, repo)
        assert not (Path(raiz) / ".claude" / "registro").exists()


def test_una_carpeta_generada_que_se_ignora_no_deja_a_la_regla_en_solo_avisa():
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\n", ".gitignore": "obj/\n"}) as (raiz, repo, _):
        escribir(repo, {"src/sp/obj/gen.sql": "SELECT MAL\nSELECT MAL\n", "src/sp/obj/hondo/otro.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and out.splitlines()[0] == FUERA_POR_GIT % 2, (codigo, out, err)
        assert "SQL-01 puede bloquear" in out.splitlines(), out
        calibrada = registro(raiz)["capas"]["sql"]["SQL-01"]
        assert (calibrada["aciertos"], calibrada["aciertos_en_bloqueo"], calibrada["archivos_del_corpus"]) == (0, 0, 1), calibrada


CORPUS_VACIO = ("reglas: el corpus quedó vacío: sus %d archivos de la capa quedan fuera (los ignora un .gitignore o son un enlace), así "
                "que ninguna regla se calibró contra código y no se guarda la calibración; calibra la carpeta donde está el código de la "
                "capa, o una carpeta vacía si el proyecto todavía no tiene código")


def test_guardar_con_el_corpus_entero_bajo_una_ruta_ignorada_no_dice_puede_bloquear_y_no_escribe():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b/c.sql": "SELECT 1\n", ".gitignore": "src/sp/\n"}) as (raiz, repo, _):
        assert git_de_prueba(repo, "ls-files") == ".gitignore", "src/sp entera queda sin trackear e ignorada"
        assert calibrar_sin_guardar(raiz, repo) == (0, "%s\nSQL-01: sin aciertos en 0 archivos\nSQL-02: sin aciertos en 0 archivos\n" % (FUERA_POR_GIT % 2),
                                                    ""), "sin --guardar, la salida no cambia"
        for extra in ((), ("--legado", "SQL-01=" + grupo("SELECT MAL"))):
            codigo, out, err = calibrar_legado(raiz, repo, *extra)
            assert (codigo, out, err) == (2, FUERA_POR_GIT % 2 + "\n", CORPUS_VACIO % 2 + "\n"), (extra, codigo, out, err)
            assert not (Path(raiz) / ".claude" / "registro").exists(), extra
        (repo / "src" / "vacia").mkdir()
        codigo, out, err = correr(["--calibrar", "sql", str(repo / "src" / "vacia"), "--raiz", str(raiz), "--guardar"])
        assert codigo == 0 and err == "" and out.splitlines()[-2:] == ["SQL-01 puede bloquear", "SQL-02 puede bloquear"], \
            "una carpeta vacía de verdad sigue valiendo: %r" % ((codigo, out, err),)
        previa = (Path(raiz) / REGISTRO).read_bytes()
        assert calibrar_legado(raiz, repo)[0] == 2 and (Path(raiz) / REGISTRO).read_bytes() == previa, "no toca la calibración de antes"


def test_el_corpus_vacio_se_niega_sin_tocar_lo_guardado_tambien_con_solo_enlaces_y_no_por_ignorados_de_otra_extension():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", ".gitignore": "src/gen/\n*.txt\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        guardados = ((Path(raiz) / REGISTRO).read_bytes(), (Path(raiz) / LINEA_BASE).read_bytes())
        escribir(repo, {"src/gen/g.sql": "SELECT MAL\n", "src/docs/notas.txt": "SELECT MAL\n"})
        enlaces = 0
        try:
            os.makedirs(repo / "src" / "enlaces")
            os.symlink(str(repo / "src" / "sp" / "a.sql"), str(repo / "src" / "enlaces" / "e.sql"))
            enlaces = 1
        except (OSError, NotImplementedError):
            pass
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(repo / "src" / "enlaces" / "junta"), str(repo / "src" / "sp")],
                           capture_output=True, check=True)
            enlaces += 1
        assert enlaces, "en este sistema no se puede crear ningún enlace: la prueba no mide nada"
        for carpeta, fuera, linea in (("gen", 1, FUERA_POR_GIT % 1), ("enlaces", enlaces, FUERA_POR_ENLACE % enlaces)):
            codigo, out, err = correr(["--calibrar", "sql", str(repo / "src" / carpeta), "--raiz", str(raiz), "--guardar"])
            assert (codigo, out, err) == (2, linea + "\n", CORPUS_VACIO % fuera + "\n"), (carpeta, codigo, out, err)
            assert ((Path(raiz) / REGISTRO).read_bytes(), (Path(raiz) / LINEA_BASE).read_bytes()) == guardados, carpeta
        (Path(raiz) / LINEA_BASE).unlink()
        codigo, out, err = correr(["--calibrar", "sql", str(repo / "src" / "docs"), "--raiz", str(raiz), "--guardar"])
        assert codigo == 0 and err == "" and out.splitlines()[0] == "SQL-01: sin aciertos en 0 archivos", (codigo, out, err)
        assert "SQL-01 puede bloquear" in out.splitlines(), "un ignorado de otra extensión no vacía el corpus: %r" % out


@contextlib.contextmanager
def fecha_fija(dia):
    import datetime
    import types
    previo = M.datetime
    M.datetime = types.SimpleNamespace(date=types.SimpleNamespace(today=lambda: datetime.date(*dia)))
    try:
        yield
    finally:
        M.datetime = previo


def test_el_mismo_commit_calibra_byte_a_byte_igual_con_y_sin_la_carpeta_generada():
    with fecha_fija((2026, 12, 1)), repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b.sql": "SELECT 1\n",
                                                     ".gitignore": "build/\n*.generado.sql\n"}) as (raiz, repo, _):
        escribir(repo, {"src/sp/build/x.sql": "SELECT MAL\n", "src/sp/build/y/z.sql": "SELECT MAL\nx OJO\n",
                        "src/sp/c.generado.sql": "x OJO\n"})
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and out.splitlines()[0] == FUERA_POR_GIT % 3, (codigo, out, err)
        con_lo_generado = (Path(raiz) / REGISTRO).read_bytes()
        shutil.rmtree(str(repo / "src" / "sp" / "build"))
        os.remove(str(repo / "src" / "sp" / "c.generado.sql"))
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, "") and FUERA_POR_GIT % 3 not in out, (codigo, out, err)
        assert (Path(raiz) / REGISTRO).read_bytes() == con_lo_generado, "otra máquina, sin lo generado, calibra lo mismo"


def test_lo_que_ignoran_info_exclude_o_el_excludesfile_del_usuario_sigue_en_el_corpus_y_cuenta_como_sin_commitear():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        globales = Path(raiz) / "ignorados-globales"
        globales.write_text("global.sql\n", encoding="utf-8")
        (Path(raiz) / "gitconfig-vacio").write_text("[core]\n\texcludesFile = %s\n" % globales.as_posix(), encoding="utf-8")
        (repo / ".git" / "info").mkdir(exist_ok=True)
        (repo / ".git" / "info" / "exclude").write_text("excluido.sql\n", encoding="utf-8")
        escribir(repo, {"src/sp/excluido.sql": "SELECT MAL\n", "src/sp/global.sql": "SELECT MAL\n"})
        for ruta in ("src/sp/excluido.sql", "src/sp/global.sql"):
            git_de_prueba(repo, "check-ignore", "-q", ruta)
        assert calibrar_sin_guardar(raiz, repo) == (0, "SQL-01: 3 aciertos en 3 de 3 archivos\nSQL-02: sin aciertos en 3 archivos\n", ""), \
            "solo los .gitignore del repo sacan un archivo del corpus: %r" % (calibrar_sin_guardar(raiz, repo),)
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert (codigo, err) == (0, "") and sin_commitear(2, "src/sp/excluido.sql", "src/sp/global.sql") in out.splitlines(), (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)


def test_lo_que_esta_solo_en_el_indice_no_esta_commiteado_y_cuenta_como_nuevo():
    for restaurar in (False, True):
        with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
            escribir(repo, {"src/sp/a.sql": "SELECT MAL\nSELECT MAL\n"})
            git_de_prueba(repo, "add", "src/sp/a.sql")
            if restaurar:
                escribir(repo, {"src/sp/a.sql": "SELECT MAL\n"})
            codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
            assert (codigo, err) == (0, "") and entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], (restaurar, codigo, out, err)
            assert (sin_commitear(1, "src/sp/a.sql") in out.splitlines()) is not restaurar, (restaurar, out)


LEGADO_CON_ALCANCE = LEGADO.replace('def _con(ctx, id_, marca):\n',
                                    'def _con(ctx, id_, marca):\n    if ctx["relativa"].startswith("prototipos/"):\n        return []\n')


def test_un_archivo_sin_trackear_que_ninguna_regla_mira_no_se_nombra_y_uno_con_aciertos_cuenta_como_nuevo():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, cabeza):
        instancia_con_el_repo(raiz, repo, LEGADO_CON_ALCANCE)
        g = grupo("SELECT MAL")
        escribir(repo, dict({"src/sp/prototipos/p%d.sql" % n: "SELECT MAL\n" for n in range(9)}, **{"src/sp/limpio.sql": "SELECT 1\n"}))
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[:6] == ["SQL-01: 1 acierto en 1 de 11 archivos", "SQL-02: sin aciertos en 11 archivos", "calibracion guardada en %s" % REGISTRO,
                                        "línea base guardada en %s" % LINEA_BASE,
                                        "SQL-01 puede bloquear lo nuevo (1 aciertos en bloqueo confirmados en la línea base)",
                                        "  grupo %s aciertos=1 archivos=1 confirmados=1: «SELECT MAL»" % g], out
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["corpus"] == {"repo": "db", "commit": cabeza, "ruta": "src/sp"}, linea_base(raiz)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["archivos_del_corpus"] == 11, "los sin trackear siguen en el corpus"
        escribir(repo, {"src/sp/nuevo.sql": "SELECT MAL\n"})
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)
        assert (codigo, err) == (0, "") and sin_commitear(1, "src/sp/nuevo.sql") in out.splitlines(), (codigo, out, err)
        assert "prototipos" not in out and "limpio" not in out and entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], out


def test_legado_no_se_niega_por_un_enlace_o_una_junction_dentro_del_corpus():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        g, enlaces = grupo("SELECT MAL"), 0
        escribir(raiz, {"afuera/e.sql": "SELECT MAL\n"})
        try:
            os.symlink(str(Path(raiz) / "afuera" / "e.sql"), str(repo / "src" / "sp" / "enlace.sql"))
            enlaces = 1
        except (OSError, NotImplementedError):
            pass
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(repo / "src" / "sp" / "junta"), str(Path(raiz) / "afuera")],
                           capture_output=True, check=True)
            enlaces += 1
        assert enlaces, "en este sistema no se puede crear ningún enlace: la prueba no mide nada"
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[:2] == [FUERA_POR_ENLACE % enlaces, "SQL-01: 1 acierto en 1 de 1 archivo"], out
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)


LEGADO_CON_MODOS = LEGADO.replace("REGLAS = (\n", '''def sql_03(ctx):
    return [dict(h, modo="aviso") for h in _con(ctx, "SQL-03", "AVISA")]


def sql_04(ctx):
    return [dict(h, modo="bloquear") for h in _con(ctx, "SQL-04", "RARO")]


REGLAS = (
    types.SimpleNamespace(id="SQL-03", sembrado="x AVISA", verificar=sql_03),
    types.SimpleNamespace(id="SQL-04", sembrado="x RARO", verificar=sql_04),
''')


def test_lo_sin_commitear_que_solo_avisa_o_que_no_toca_los_aciertos_de_la_regla_no_cambia_lo_que_se_acepta():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/sp/b.sql": "SELECT 1\n"}) as (raiz, repo, cabeza):
        instancia_con_el_repo(raiz, repo, LEGADO_CON_MODOS)
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        escribir(repo, {"src/sp/avisa.sql": "x avisa\n", "src/sp/raro.sql": "x raro\n"})
        codigo, out, err = calibrar_legado(raiz, repo, *legado)
        assert (codigo, err) == (0, ""), "un sin trackear con aciertos que solo avisan no alimenta la línea base: %r" % ((codigo, out, err),)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)
        assert linea_base(raiz)["capas"]["sql"]["SQL-01"]["corpus"]["commit"] == cabeza, linea_base(raiz)
        escribir(repo, {"src/sp/ojo.sql": "x ojo\n", "src/sp/b.sql": "SELECT 2\n", "src/sp/a.sql": "SELECT 3\nSELECT MAL\n"})
        codigo, out, err = calibrar_legado(raiz, repo, *legado)
        assert (codigo, err) == (0, "") and "sin commitear" not in out, "ojo.sql es de otra regla, que no pidió legado: %r" % ((codigo, out, err),)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)] and "SQL-02" not in linea_base(raiz)["capas"]["sql"], linea_base(raiz)


def test_legado_no_se_niega_por_una_junction_que_apunta_dentro_del_mismo_repo():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "src/otro/b.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        destino, enlace = repo / "src" / "otro", repo / "src" / "sp" / "junta"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(destino)], capture_output=True, check=True)
        else:
            os.symlink(str(destino), str(enlace), target_is_directory=True)
        codigo, out, err = calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)
        if os.name == "nt":
            assert out.splitlines()[0] == FUERA_POR_ENLACE % 1, out


def test_una_carpeta_ignorada_grande_sale_de_git_en_una_entrada_y_no_vence_su_plazo():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", ".gitignore": "obj/\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        escribir(repo, {"src/sp/obj/hondo/g%03d.sql" % n: "SELECT MAL\n" for n in range(300)})
        original, listados = M._git_del_corpus, []

        def lento_si_lista_mucho(real, *args):
            r = original(real, *args)
            if args[0] == "ls-files":
                listados.append(r.stdout.count(b"\0"))
                if listados[-1] > 50:
                    raise subprocess.TimeoutExpired(["git", *args], M.TOPE_DE_GIT)
            return r

        M._git_del_corpus = lento_si_lista_mucho
        try:
            codigo, out, err = calibrar_legado(raiz, repo)
        finally:
            M._git_del_corpus = original
        assert (codigo, err) == (0, "") and listados, (codigo, out, err, listados)
        assert out.splitlines()[0] == FUERA_POR_GIT % 300, out
        assert "SQL-01 puede bloquear lo nuevo (1 aciertos en bloqueo confirmados en la línea base)" in out.splitlines(), out


def test_si_git_no_puede_leer_el_corpus_sin_guardar_o_sin_linea_base_calibra_con_todo_y_lo_dice_en_una_linea():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", ".gitignore": "obj/\n"}) as (raiz, repo, _):
        escribir(repo, {"src/sp/obj/gen.sql": "SELECT MAL\n"})
        original = M._git_del_corpus
        registro_ = Path(raiz) / ".claude" / "registro"

        def lento(real, *args):
            if args[0] == "ls-files":
                raise subprocess.TimeoutExpired(["git", *args], M.TOPE_DE_GIT)
            return original(real, *args)

        def sin_git(real, *args):
            raise FileNotFoundError(2, "no se encuentra git")

        indice = (repo / ".git" / "index").read_bytes()

        def roto(real, *args):
            (repo / ".git" / "index").write_bytes(b"no es un indice")
            try:
                return original(real, *args)
            finally:
                (repo / ".git" / "index").write_bytes(indice)

        casos = ((lento, "no terminó en %d s" % M.TOPE_DE_GIT), (sin_git, "FileNotFoundError: [Errno 2] no se encuentra git"), (roto, None))
        todo = "SQL-01: 2 aciertos en 2 de 2 archivos\nSQL-02: sin aciertos en 2 archivos\n"
        for con_linea_base in (False, True):
            if con_linea_base:
                assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
            for falsa, motivo in casos:
                antes = instantanea(registro_) if registro_.is_dir() else []
                M._git_del_corpus = falsa
                try:
                    sin = calibrar_sin_guardar(raiz, repo)
                    con = calibrar_legado(raiz, repo)
                finally:
                    M._git_del_corpus = original
                for codigo, out, err in (sin, con):
                    lineas = err.splitlines()
                    aviso = [l for l in lineas if l.startswith("reglas: aviso, git no pudo leer el corpus (")]
                    if motivo is not None:
                        assert all(l == AVISO_SIN_GIT % motivo for l in aviso), (motivo, err)
                    assert all(l.endswith("): los archivos que un .gitignore ignora quedan dentro del corpus") for l in aviso), err
                codigo, out, err = sin
                assert (codigo, out) == (0, todo) and len(err.splitlines()) == 1 and err.startswith("reglas: aviso, git no pudo "), \
                    (con_linea_base, motivo, sin)
                codigo, out, err = con
                if con_linea_base:
                    assert codigo == 1 and "aviso, git no pudo leer el corpus" not in err and "git no pudo leer el estado del corpus (" in err, \
                        (motivo, con)
                    assert instantanea(registro_) == antes, motivo
                else:
                    assert codigo == 0 and out.startswith(todo) and err.startswith("reglas: aviso, git no pudo leer el corpus ("), (motivo, con)
                    assert registro(raiz)["capas"]["sql"]["SQL-01"]["archivos_del_corpus"] == 2, registro(raiz)
                    shutil.rmtree(str(registro_))


def test_fuera_de_git_el_corpus_es_el_de_antes_y_no_se_llama_a_git():
    with temporal() as raiz:
        instancia(raiz, modulo=LEGADO)
        escribir(raiz, {"db/.gitignore": "obj/\n", "db/a.sql": "SELECT MAL\n", "db/obj/b.sql": "SELECT MAL\n"})
        original, llamadas = M._git_del_corpus, []

        def anotada(real, *args):
            llamadas.append(args)
            raise FileNotFoundError(2, "no se encuentra git")

        M._git_del_corpus = anotada
        try:
            sin = calibrar(raiz)
            con = calibrar(raiz, "--guardar")
        finally:
            M._git_del_corpus = original
        assert sin == (0, "SQL-01: 2 aciertos en 2 de 2 archivos\nSQL-02: sin aciertos en 2 archivos\n", "") and not llamadas, (sin, llamadas)
        assert con[0] == 0 and con[1].startswith(sin[1]) and "aviso, git" not in con[2] and not llamadas, (con, llamadas)
        assert registro(raiz)["capas"]["sql"]["SQL-01"]["archivos_del_corpus"] == 2


def test_otro_guardar_que_termina_mientras_git_lee_el_corpus_conserva_su_calibracion_y_su_linea_base():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "doc/a.md": "SELECT MAL\nSELECT MALO\n"}) as (raiz, repo, _):
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {
            "sql": {"extensions": [".sql"], "repos": ["db"]}, "docs": {"extensions": [".md"], "repos": ["db"]}}}),
            ".claude/reglas/verificar_docs.py": LEGADO})
        paquete_con_reglas(raiz, "de-docs", "docs", "DOC")
        legado = ("--legado", "SQL-01=" + grupo("SELECT MAL"))
        assert calibrar_legado(raiz, repo, *legado)[0] == 0
        de_docs = [sys.executable, str(_RUTA), "--calibrar", "docs", str(repo / "doc"), "--raiz", str(raiz), "--guardar", *legado]
        original, corridas = M._git_del_corpus, []

        def con_otro_guardar(real, *args):
            if args[0] == "status" and not corridas:
                corridas.append(subprocess.run(de_docs, capture_output=True, cwd=str(raiz)))
            return original(real, *args)

        M._git_del_corpus = con_otro_guardar
        try:
            codigo, out, err = calibrar_legado(raiz, repo)
        finally:
            M._git_del_corpus = original
        assert codigo == 0 and corridas and corridas[0].returncode == 0, (codigo, out, err, corridas)
        calibrada, base = registro(raiz), linea_base(raiz)
        assert sorted(calibrada["capas"]) == ["docs", "sql"] and list(calibrada.get("paquetes", {})) == ["docs"], calibrada
        assert sorted(base["capas"]) == ["docs", "sql"], base
        for capa in ("docs", "sql"):
            assert M.calibracion.linea_vigente(base["capas"][capa]["SQL-01"], calibrada["capas"][capa]["SQL-01"]) is not None, capa


def test_sin_linea_base_guardar_no_cambia_con_git_roto_y_conserva_las_otras_capas_con_sus_paquetes():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n", "doc/a.md": "SELECT MALO\n"}) as (raiz, repo, _):
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {
            "sql": {"extensions": [".sql"], "repos": ["db"]}, "docs": {"extensions": [".md"], "repos": ["db"]}}}),
            ".claude/reglas/verificar_docs.py": LEGADO})
        paquete_con_reglas(raiz, "de-docs", "docs", "DOC")
        assert correr(["--calibrar", "docs", str(repo / "doc"), "--raiz", str(raiz), "--guardar"])[0] == 0
        de_docs = registro(raiz)
        sano = calibrar_legado(raiz, repo)
        calibrada = (Path(raiz) / REGISTRO).read_bytes()
        (repo / ".git" / "index").write_bytes(b"no es un indice")
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, out) == sano[:2] and sano[0] == 0 and sano[2] == "", (sano, codigo, out, err)
        assert len(err.splitlines()) == 1 and err.startswith("reglas: aviso, git no pudo leer el corpus ("), err
        assert (Path(raiz) / REGISTRO).read_bytes() == calibrada and not (Path(raiz) / LINEA_BASE).exists()
        assert (registro(raiz)["capas"]["docs"], registro(raiz)["paquetes"]) == (de_docs["capas"]["docs"], de_docs["paquetes"]), \
            registro(raiz)


def test_si_calibracion_json_se_rompe_mientras_git_lee_el_corpus_sale_con_2_sin_escribir():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        base = (Path(raiz) / LINEA_BASE).read_bytes()
        original = M._git_del_corpus

        def rompe(real, *args):
            if args[0] == "status":
                (Path(raiz) / REGISTRO).write_text("{roto", encoding="utf-8")
            return original(real, *args)

        M._git_del_corpus = rompe
        try:
            codigo, out, err = calibrar_legado(raiz, repo)
        finally:
            M._git_del_corpus = original
        assert codigo == 2 and "%s roto" % REGISTRO in err, (codigo, out, err)
        assert (Path(raiz) / REGISTRO).read_text(encoding="utf-8") == "{roto" and (Path(raiz) / LINEA_BASE).read_bytes() == base


def test_un_enlace_queda_fuera_del_corpus_y_su_archivo_real_cuenta_una_vez():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        g, enlaces = grupo("SELECT MAL"), 0
        try:
            os.symlink("a.sql", str(repo / "src" / "sp" / "enlace.sql"))
            enlaces = 1
        except (OSError, NotImplementedError):
            pass
        if enlaces:
            git_de_prueba(repo, "add", "-A")
            git_de_prueba(repo, "commit", "-q", "-m", "enlace")
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + g)[0] == 0
        if os.name == "nt":
            escribir(raiz, {"afuera/e.sql": "SELECT MAL\n"})
            subprocess.run(["cmd", "/c", "mklink", "/J", str(repo / "src" / "sp" / "junta"), str(Path(raiz) / "afuera")],
                           capture_output=True, check=True)
            enlaces += 1
        assert enlaces, "en este sistema no se puede crear ningún enlace: la prueba no mide nada"
        codigo, out, err = calibrar_legado(raiz, repo)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [FUERA_POR_ENLACE % enlaces, "SQL-01: 1 acierto en 1 de 1 archivo", "SQL-02: sin aciertos en 1 archivo",
                                    "calibracion guardada en %s" % REGISTRO, "línea base guardada en %s" % LINEA_BASE,
                                    "SQL-01 puede bloquear lo nuevo (1 aciertos en bloqueo confirmados en la línea base)",
                                    "  grupo %s aciertos=1 archivos=1 confirmados=1: «SELECT MAL»" % g, "SQL-02 puede bloquear"], out
        assert entradas(raiz, "SQL-01") == [("src/sp/a.sql", "SELECT MAL", 1)], linea_base(raiz)
        calibrada = registro(raiz)["capas"]["sql"]["SQL-01"]
        assert (calibrada["aciertos_en_bloqueo"], calibrada["archivos_del_corpus"]) == (1, 1), calibrada


def test_el_motivo_de_git_es_su_primera_linea_fatal_o_error_y_si_no_hay_ninguna_la_ultima():
    with repo_con_legado({"src/sp/a.sql": "SELECT MAL\n"}) as (raiz, repo, _):
        assert calibrar_legado(raiz, repo, "--legado", "SQL-01=" + grupo("SELECT MAL"))[0] == 0
        original = M._git_del_corpus
        casos = ((b"fatal: detected dubious ownership in repository at '/r'\nTo add an exception for this directory, call:\n\n"
                  b"\tgit config --global --add safe.directory /r\n", "fatal: detected dubious ownership in repository at '/r'"),
                 (b"warning: a\nerror: index file smaller than expected\nfatal: index file corrupt\n", "error: index file smaller than expected"),
                 (b"aviso: algo\nfallo: el \xc3\xadndice est\xc3\xa1 roto\n", "fallo: el índice está roto"),
                 (b"", "git status salió con 128"))
        for stderr, motivo in casos:
            def falla(real, *args, stderr=stderr):
                if args[0] == "status":
                    return subprocess.CompletedProcess(["git", *args], 128, b"", stderr)
                return original(real, *args)

            M._git_del_corpus = falla
            try:
                codigo, out, err = calibrar_legado(raiz, repo)
            finally:
                M._git_del_corpus = original
            assert codigo == 1 and "git no pudo leer el estado del corpus (%s): la línea base" % motivo in err, (motivo, codigo, err)


CAPAS_DE_MEDIR = {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}, "docs": {"extensions": [".md"], "rule_prefix": "DOC"}}
BLOQUEOS_RUTA = ".claude/medicion/bloqueos.jsonl"
EVIDENCIA_RUTA = ".claude/reglas/evidencia.md"
SIN_NADA_QUE_MEDIR = ["Reglas guardadas: ninguna todavía.", "El guard de comandos no frenó nada.", "== el hook", "sin disparos anotados en %s" % DISPAROS_RUTA, "== el guard",
                      "sin bloqueos ni preguntas anotados en %s" % BLOQUEOS_RUTA, "== los escapes", "sin escapes anotados en %s" % ESCAPES,
                      "== la matriz", "sin filas vivas en %s" % MATRIZ_RUTA]
MATRIZ_DE_MEDIR = matriz_con_destinos(("SQL-05", "pasiva"), ("SQL-01", "chequeo"), ("DOC-01", "criterios"), ("SQL-02", "chequeo"),
                                      ("SQL-03", "descarte"), ("DOC-02", "pasiva"), ("SQL-04", "chequeo"), ("DOC-03", "guard"),
                                      ("SQL-06", "evidencia"))
EVIDENCIA_DE_MEDIR = ("# Evidencia\n\nSQL-01: sembrada de `db:src/sp/a.sql@abc1234:1-3`\n- DOC-02: sembrada de `docs:guia.md@abc1234:4-4`\n"
                      "SQL-03: sembrada de `db:src/sp/b.sql@abc1234:1-1`\n\n## SQL-05\n\nLa medición de SQL-05: sembrada de otra forma.\n")
LINEAS_DE_LAS_EDICIONES = ["ediciones verificadas de cada capa desde 2026-11-17T09:00:00 (%s):" % DISPAROS_RUTA,
                           "docs verificadas=1 limpias=0", "sql verificadas=3 limpias=2"]


def medir(raiz):
    return correr(["--medir", "--raiz", str(raiz)])


def instancia_de_medir(raiz, modulo=MODULO_CON_SEMBRADO, matriz=MATRIZ_DE_MEDIR):
    instancia(raiz, modulo=modulo, capas=CAPAS_DE_MEDIR)
    escribir(raiz, {MATRIZ_RUTA: matriz})


def con_bloqueos(raiz):
    lineas_ = [{"momento": "2026-12-02T09:00:00", "clave": "repo-de-solo-lectura", "host": "codex", "accion": "bloqueo", "sesion": "s1"},
               {"momento": "2026-12-01T09:00:00", "clave": "repo-de-solo-lectura", "host": "claude-code", "accion": "pregunta"},
               {"momento": "2026-11-30T09:00:00", "clave": "force-push", "host": "claude-code"}]
    escribir(raiz, {BLOQUEOS_RUTA: "".join(json.dumps(l) + "\n" for l in lineas_) + "no es json\n"})


def con_escapes(raiz):
    validas = [("2026-12-05", "sql", "SQL-01", 2), ("2026-12-03", "sql", "SQL-01", 1), ("2026-12-04", "docs", "DOC-01", 0)]
    rotas = [("2026-11-01", "sql", "SQL-09", n) for n in (True, -1, "3", 1.5, None)] + [("2026-11-01", "", "SQL-09", 1), ("", "sql", "SQL-09", 1)]
    lineas_ = [dict(zip(("fecha", "capa", "id", "escapes"), l), desde="2026-11-20", repo="db", commit="a" * 40) for l in validas + rotas]
    escribir(raiz, {ESCAPES: "".join(json.dumps(l) + "\n" for l in lineas_) + '[1]\nno es json\n{"fecha": "2026-11-01", "capa": "sql"}\n'})


def caso_de_medir(raiz):
    git_de_prueba(raiz, "init", "-q")
    escribir(raiz, {"README.md": "x\n"})
    git_de_prueba(raiz, "add", "-A")
    git_de_prueba(raiz, "commit", "-q", "-m", "base")
    instancia_de_medir(raiz)
    (Path(raiz) / "db").mkdir()
    codigo, out, err = calibrar(raiz, "--guardar")
    assert codigo == 0 and "SQL-01 puede bloquear" in out.splitlines(), (codigo, out, err)
    con_disparos(raiz)
    con_ediciones(raiz)
    con_bloqueos(raiz)
    con_escapes(raiz)
    escribir(raiz, {EVIDENCIA_RUTA: EVIDENCIA_DE_MEDIR})


def test_medir_junta_el_hook_el_guard_los_escapes_y_la_matriz_sin_escribir_nada():
    with temporal() as raiz, git_aislado(raiz):
        caso_de_medir(raiz)
        antes = instantanea(raiz)
        codigo, out, err = medir(raiz)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [
            "En corto: desde el 2026-11-17 los chequeos miraron 4 ediciones y 2 incumplieron una regla (SQL-01, SQL-02). El agente lo supo en el momento.",
            "Reglas guardadas: 8 (%s; y 3 más)." % "; ".join("%s, «regla %s»" % (id_, id_) for id_ in ("SQL-05", "SQL-01", "DOC-01", "SQL-02", "DOC-02")),
            "El guard de comandos frenó 2: force-push 1, repo-de-solo-lectura 1.",
            "== el hook", *LINEAS_DE_CADA_REGLA, *LINEAS_DE_LAS_EDICIONES,
            "== el guard", "bloqueos y preguntas de guard_comandos desde 2026-11-30T09:00:00 (%s):" % BLOQUEOS_RUTA,
            "force-push claude-code bloqueos=1 preguntas=0", "repo-de-solo-lectura claude-code bloqueos=0 preguntas=1",
            "repo-de-solo-lectura codex bloqueos=1 preguntas=0",
            "== los escapes", "escapes de cada regla desde 2026-12-03 (%s):" % ESCAPES, "docs DOC-01 escapes=0", "sql SQL-01 escapes=3",
            "== la matriz", "filas vivas=8: chequeo=3 pasiva=2 criterios=1 evidencia=1 guard=1",
            "chequeo: 3 de 8 filas vivas (38 %), 1 pueden bloquear y 2 solo avisan",
            "sembradas=2 y sin la marca de sembrada=6"], out
        assert instantanea(raiz) == antes, "--medir no escribe nada"


def test_medir_nombra_la_regla_que_nunca_salto_con_las_ediciones_desde_que_se_calibro():
    with temporal() as raiz, git_aislado(raiz):
        caso_de_medir(raiz)
        assert "nunca saltaron" not in medir(raiz)[1], "SQL-04 no se calibró, y SQL-01 y SQL-02 ya saltaron"
        ruta = Path(raiz) / ".claude" / "registro" / "calibracion.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        datos["capas"]["sql"]["SQL-01"]["fecha"] = "2026-11-01"
        for fecha, linea in (("2026-11-19", "nunca saltaron: sql SQL-04 en 2 ediciones desde que se calibró"), ("2026-11-17", "SQL-04 en 3 ediciones"),
                             ("2026-11-20", None)):
            datos["capas"]["sql"]["SQL-04"] = dict(datos["capas"]["sql"]["SQL-01"], fecha=fecha)
            ruta.write_text(json.dumps(datos), encoding="utf-8")
            out = medir(raiz)[1]
            assert (linea in out if linea else "nunca saltaron" not in out) and "sql SQL-01 en" not in out, (fecha, out)


def test_medir_en_corto_no_nombra_las_reglas_que_saltaron_antes_de_la_primera_edicion_anotada():
    with temporal() as raiz:
        instancia(raiz, modulo=None, capas=CAPAS_DE_MEDIR)
        base = {"clave": "s/principal", "capa": "sql", "repo": "db", "ruta": "a.sql", "host": "claude-code"}
        lineas_ = [dict(base, momento="2026-11-01T09:00:00", id="SQL-09", evento="bloqueo", n=1), dict(base, momento="2026-12-01T09:00:00", id="SQL-01", evento="bloqueo", n=1),
                   dict(base, momento="2026-12-01T09:00:00", evento="edicion", n=1), dict(base, momento="2026-12-02T09:00:00", id="SQL-08", evento="corregido")]
        escribir(raiz, {DISPAROS_RUTA: "".join(json.dumps(l) + "\n" for l in lineas_)})
        assert medir(raiz)[1].splitlines()[0] == "En corto: desde el 2026-12-01 los chequeos miraron 1 edición y 1 incumplió una regla (SQL-01). El agente lo supo en el momento."


def test_medir_con_todas_las_ediciones_limpias_lo_dice_y_no_promete_lo_que_no_puede_contar():
    with temporal() as raiz:
        instancia(raiz, modulo=None, capas=CAPAS_DE_MEDIR)
        limpia = {"momento": "2026-12-01T09:00:00", "clave": "s/principal", "capa": "sql", "repo": "db", "ruta": "a.sql", "host": "claude-code", "evento": "edicion", "n": 0}
        escribir(raiz, {DISPAROS_RUTA: json.dumps(limpia) + "\n"})
        assert medir(raiz)[1].splitlines()[0] == ("En corto: desde el 2026-12-01 los chequeos miraron 1 edición y ninguna incumplió una regla. "
                                                  "Cuántos errores evitó el agente por leerlas antes no se puede contar.")


def test_medir_sin_nada_anotado_ni_filas_vivas_da_una_linea_por_seccion():
    with temporal() as raiz:
        instancia(raiz, modulo=None, capas=CAPAS_DE_MEDIR)
        vacio = (0, "\n".join(SIN_NADA_QUE_MEDIR) + "\n", "")
        assert medir(raiz) == vacio, "sin matriz"
        escribir(raiz, {MATRIZ_RUTA: ENCABEZADO_DE_LA_MATRIZ, ESCAPES: 'no es json\n{"capa": "sql", "id": "SQL-01"}\n'})
        assert medir(raiz) == vacio, "una matriz sin filas y un escapes.jsonl sin líneas válidas"
        escribir(raiz, {MATRIZ_RUTA: matriz_con_destinos(("SQL-01", "descarte"), ("DOC-01", "descarte"))})
        antes = instantanea(raiz)
        assert medir(raiz) == vacio, "un descarte no es una fila viva"
        assert instantanea(raiz) == antes


def test_medir_una_fila_de_chequeo_puede_bloquear_solo_si_el_hook_la_dejaria_bloquear():
    with repo_con_legado({"src/sp/a.sql": "SELECT 1\nx ojo\n"}) as (raiz, repo, _):
        escribir(raiz, {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {
                            "sql": {"extensions": [".sql"], "repos": ["db"], "rule_prefix": "SQL"}}}),
                        MATRIZ_RUTA: matriz_con_destinos(("SQL-01", "chequeo"), ("SQL-02", "chequeo"), ("SQL-03", "chequeo"),
                                                         ("SQL-04", "pasiva"))})

        def la_matriz():
            codigo, out, err = medir(raiz)
            assert (codigo, err) == (0, ""), (codigo, out, err)
            return out.splitlines()[out.splitlines().index("== la matriz") + 1:]

        assert la_matriz() == ["filas vivas=4: chequeo=3 pasiva=1", "chequeo: 3 de 4 filas vivas (75 %), 0 pueden bloquear y 3 solo avisan",
                               "sembradas=0 y sin la marca de sembrada=4"], "sin calibrar, ninguna bloquea"
        assert calibrar_legado(raiz, repo)[0] == 0
        assert la_matriz()[1] == "chequeo: 3 de 4 filas vivas (75 %), 1 pueden bloquear y 2 solo avisan", \
            "SQL-01 atrapa su sembrado y el corpus no la dispara; SQL-02 tiene un acierto en bloqueo sin confirmar y SQL-03 no está en REGLAS"
        escribir(repo, {"src/sp/o.sql": "x OJO\n"})
        codigo, out, err = correr_el_hook(raiz, repo / "src" / "sp" / "o.sql")
        contexto = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert codigo == 0 and "SQL-02" in contexto and "salta en 1 lugar con código que nadie corrigió ni aceptó" in contexto, (codigo, out, err)
        os.remove(repo / "src" / "sp" / "o.sql")
        assert calibrar_legado(raiz, repo, "--legado", "SQL-02=" + grupo("x ojo"))[0] == 0
        assert la_matriz()[1] == "chequeo: 3 de 4 filas vivas (75 %), 2 pueden bloquear y 1 solo avisan", \
            "con su legado confirmado, SQL-02 puede bloquear lo nuevo"
        escribir(repo, {"src/sp/n.sql": "SELECT MAL\n", "src/sp/o.sql": "x OJO\n"})
        for nombre, id_ in (("n.sql", "SQL-01"), ("o.sql", "SQL-02")):
            codigo, out, err = correr_el_hook(raiz, repo / "src" / "sp" / nombre)
            assert codigo == 2 and "- línea 1, «" in err and "(%s)" % id_ in err, (nombre, codigo, out, err)


def test_medir_una_capa_sin_modulo_o_con_un_modulo_que_no_carga_solo_avisa_y_lo_dice_por_stderr():
    matriz = matriz_con_destinos(("SQL-01", "chequeo"), ("SQL-02", "chequeo"), ("DOC-01", "chequeo"), ("DOC-02", "pasiva"))
    for modulo, falla in (('raise ValueError("no carga")\n', "ValueError: no carga"), ('raise SystemExit("sale")\n', "SystemExit: sale")):
        with temporal() as raiz:
            instancia_de_medir(raiz, modulo=modulo, matriz=matriz)
            antes = instantanea(raiz)
            codigo, out, err = medir(raiz)
            assert codigo == 0, (codigo, out, err)
            assert out.splitlines()[-3:] == ["filas vivas=4: chequeo=3 pasiva=1",
                                             "chequeo: 3 de 4 filas vivas (75 %), 0 pueden bloquear y 3 solo avisan",
                                             "sembradas=0 y sin la marca de sembrada=4"], out
            assert err.splitlines() == [
                "reglas: aviso, la capa docs no tiene .claude/reglas/verificar_docs.py: sus 1 fila(s) de chequeo solo avisan",
                "reglas: aviso, la capa sql no carga .claude/reglas/verificar_sql.py (%s): sus 2 fila(s) de chequeo solo avisan" % falla], err
            assert instantanea(raiz) == antes
            escribir(raiz, {MATRIZ_RUTA: matriz_con_destinos(("SQL-01", "pasiva"), ("DOC-01", "pasiva"))})
            codigo, out, err = medir(raiz)
            assert (codigo, err) == (0, ""), ("una capa sin filas de chequeo no carga su módulo", codigo, out, err)


def test_medir_avisa_de_una_fila_mala_de_la_matriz_y_no_la_cuenta():
    with temporal() as raiz:
        instancia_de_medir(raiz, modulo=None, matriz=matriz_con_destinos(("DOC-01", "pasiva"))
                           + "DOC-02,a.md@abc1234:1-2,XX,pasiva,,,regla,porque\n")
        codigo, out, err = medir(raiz)
        assert codigo == 0, (codigo, out, err)
        assert out.splitlines()[-3:] == ["filas vivas=1: pasiva=1", "chequeo: 0 de 1 filas vivas (0 %), 0 pueden bloquear y 0 solo avisan",
                                         "sembradas=0 y sin la marca de sembrada=1"], out
        assert err == "reglas: aviso, matriz fila 3: tipo 'XX' no es CE|CC|PR|CR|MT|META (no cuenta como regla)\n", err


def test_medir_sale_con_2_ante_un_error_de_uso_o_de_entorno():
    with temporal() as raiz:
        instancia_de_medir(raiz, modulo=None)
        for extra in (["--disparos"], ["--friccion"], ["--test"], ["--detalle"], ["--guardar"], ["--commit", "abc1234"], ["sobra"]):
            codigo, out, err = correr(["--medir", *extra, "--raiz", str(raiz)])
            assert codigo == 2 and out == "" and err, (extra, codigo, out, err)
        (Path(raiz) / EVIDENCIA_RUTA).mkdir()
        codigo, out, err = medir(raiz)
        assert codigo == 2 and out == "" and err.startswith("reglas: no se puede leer %s (" % EVIDENCIA_RUTA), (codigo, out, err)
        (Path(raiz) / EVIDENCIA_RUTA).rmdir()
        escribir(raiz, {MATRIZ_RUTA: "id,otra\n"})
        assert medir(raiz) == (2, "", "reglas: la matriz %s es ilegible: encabezado distinto de %s\n"
                               % (MATRIZ_RUTA, ENCABEZADO_DE_LA_MATRIZ.strip())), medir(raiz)
        (Path(raiz) / MATRIZ_RUTA).unlink()
        (Path(raiz) / MATRIZ_RUTA).mkdir()
        codigo, out, err = medir(raiz)
        assert codigo == 2 and out == "" and err.startswith("reglas: no se puede leer la matriz %s (" % MATRIZ_RUTA), (codigo, out, err)
        escribir(raiz, {"workspace.local.json": "{roto"})
        codigo, out, err = medir(raiz)
        assert codigo == 2 and out == "" and err.startswith("reglas: workspace.config.json roto: workspace.local.json no se puede leer"), \
            (codigo, out, err)
        sin_config = Path(raiz) / "sin-config"
        sin_config.mkdir()
        assert medir(sin_config) == (2, "", "reglas: no hay workspace.config.json en %s\n" % sin_config)


def test_la_ayuda_documenta_medir_y_las_ediciones_de_disparos():
    ayudas = {accion.option_strings[0]: accion.help for accion in M.construir_parser()._actions if accion.option_strings}
    assert "y por capa, cuantas ediciones verifico el hook y cuantas quedaron limpias (desde la 0.49.0)" in ayudas["--disparos"], \
        ayudas["--disparos"]
    medir_ = " ".join(ayudas["--medir"].split())
    for pedazo in ("sin escribir nada", "== el hook", "--disparos", "== el guard", BLOQUEOS_RUTA, "== los escapes", ESCAPES, "== la matriz",
                   MATRIZ_RUTA, "descarte", "pueden bloquear", "solo avisan", "<ID>: sembrada de", EVIDENCIA_RUTA, "una correccion",
                   "paquetes no cuentan", "stderr", "con 2"):
        assert pedazo in medir_, pedazo
    assert ayudas["--medir"].isascii() and ayudas["--disparos"].isascii()
    codigo, out, err = correr(["--help"])
    assert codigo == 0 and "--medir" in out, (codigo, err)


def test_medir_no_cambia_lo_que_dicen_disparos_friccion_y_calibrar():
    with temporal() as raiz, git_aislado(raiz):
        caso_de_medir(raiz)
        assert correr(["--disparos", "--raiz", str(raiz)]) == (0, "\n".join(LINEAS_DE_CADA_REGLA + LINEAS_DE_LAS_EDICIONES) + "\n", "")
        assert correr(["--friccion", "--raiz", str(raiz)]) == (0, "sin revisiones en 0 ticket(s): no hay fricción que contar\n", "")
        codigo, out, err = calibrar(raiz)
        assert (codigo, out) == (0, "SQL-01: sin aciertos en 0 archivos\nSQL-02: sin aciertos en 0 archivos\nSQL-03: sin aciertos en 0 archivos\n"), \
            (codigo, out, err)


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
