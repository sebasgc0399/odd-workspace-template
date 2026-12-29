import contextlib
import hashlib
import importlib
import json
import os
import shutil
import stat
import sys
import tempfile
import types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []

HUELLA = "sha256:" + "a" * 64
OTRA_HUELLA = "sha256:" + "b" * 64
CORPUS = {"repo": "db", "commit": "0" * 40, "ruta": "src/sp"}
REGLAS_PY = str(AQUI.parent / "reglas.py")
ACEPTA = "corre /odd-ws:doctor y acepta que la pruebe"
ACEPTA_OTRA_VEZ = ACEPTA + " otra vez"


def m():
    return importlib.import_module("odd_ws.calibracion")


def comando(carpeta, capa="sql"):
    return '%s "%s" --calibrar %s %s --guardar' % (m().interprete(), REGLAS_PY, capa, carpeta)


def comando_de(resultado):
    capa, carpeta = resultado[m().CLAVE]["probar"]
    return None if carpeta is None else m().comando(capa, carpeta)


def dice(resultado):
    return "\n".join(m().por_que_solo_avisan([resultado]))


def solo_avisa(porque, paso=None, id_="SQL-01", corrige=True):
    return "%s debería frenar y hoy solo avisa: %s.\nPara que frene, %s%s." % (id_, porque, "corrige lo de arriba y después " if corrige else "", paso)


def entre_comillas(*partes):
    return '"%s"' % os.path.join(*partes)


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="calibracion-test-"))
    try:
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def entrada(huella=HUELLA, atrapa=True, aciertos=0, en_bloqueo=0, archivos=3, corpus=CORPUS, fecha="2026-11-20"):
    return {"huella": huella, "atrapa_su_sembrado": atrapa, "aciertos": aciertos, "aciertos_en_bloqueo": en_bloqueo,
            "archivos_del_corpus": archivos, "corpus": dict(corpus), "fecha": fecha}


def hallazgo(id_="SQL-01", modo="bloqueo", **extra):
    h = {"id": id_, "modo": modo, "severidad": "", "linea": 3, "fragmento": None, "mensaje": "mal"}
    h.update(extra)
    return h


def fuente(huella=HUELLA, sembrados=None, capa="sql"):
    return m().Fuente(capa, huella, {"SQL-01": "SELECT MAL"} if sembrados is None else sembrados)


def efectivo(h, registro, f=None, repos=None, capas=None):
    return m().modo_efectivo(h, fuente() if f is None else f, registro, repos or {}, capas)


def registro_con(capas):
    return m().Registro(capas, None)


def test_un_bloqueo_con_un_id_que_no_es_texto_avisa_con_su_motivo_y_no_calla_el_hook():
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    sin_id = {k: v for k, v in hallazgo().items() if k != "id"}
    for nombre, h in (("id lista", hallazgo(id_=["SQL-01"])), ("id numero", hallazgo(id_=7)), ("id vacio", hallazgo(id_="")),
                      ("sin id", sin_id)):
        resultado = efectivo(h, registro)
        assert resultado["modo"] == "aviso" and resultado[m().CLAVE]["motivo"] == m().ID_INVALIDO, (nombre, resultado)


def registro_valido(regla):
    return {"version": 1, "capas": {"sql": {"SQL-01": regla}}}


def test_el_registro_acepta_el_ayudante_que_declara_una_regla_y_sin_el_sigue_igual():
    assert m().validar(registro_valido(entrada())).capas["sql"]["SQL-01"] == entrada()
    con = dict(entrada(), requiere=["scriptdom"])
    assert m().validar(registro_valido(con)).capas["sql"]["SQL-01"]["requiere"] == ["scriptdom"]


def test_el_registro_rechaza_un_ayudante_que_no_conoce_o_mal_escrito():
    for valor in ("scriptdom", [], ["otro"], ["scriptdom", "scriptdom"], [1], None):
        try:
            m().validar(registro_valido(dict(entrada(), requiere=valor)))
        except m().RegistroRoto as error:
            assert "capas.sql.SQL-01.requiere" in str(error), (valor, error)
        else:
            raise AssertionError("aceptó requiere=%r" % (valor,))


def test_requeridos_lee_el_ayudante_de_cada_regla_y_rechaza_uno_mal_escrito():
    modulo = types.SimpleNamespace(REGLAS=(types.SimpleNamespace(id="SQL-01", requiere=("scriptdom",)),
                                           types.SimpleNamespace(id="SQL-02", requiere=()),
                                           types.SimpleNamespace(id="SQL-03")))
    assert m().requeridos(modulo) == {"SQL-01": ("scriptdom",)}
    for valor in ("scriptdom", ("otro",), ("scriptdom", "scriptdom"), [None]):
        malo = types.SimpleNamespace(REGLAS=(types.SimpleNamespace(id="SQL-01", requiere=valor),))
        try:
            m().requeridos(malo)
        except ValueError as error:
            assert "SQL-01" in str(error) and "requiere" in str(error), (valor, error)
        else:
            raise AssertionError("aceptó requiere=%r" % (valor,))


def test_que_requieren_junta_las_reglas_de_las_capas_y_de_los_paquetes():
    con = dict(entrada(), requiere=["scriptdom"])
    calibradas = m().Calibradas({"sql": {"SQL-02": con, "SQL-01": entrada()}, "web": {"WEB-01": con}},
                                {"sql": {"alfa": {"ALF-01": con, "ALF-02": entrada()}}})
    assert m().que_requieren(calibradas, "scriptdom") == ["ALF-01", "SQL-02", "WEB-01"]
    assert m().que_requieren(m().Calibradas({}, {}), "scriptdom") == []


def test_la_ruta_del_registro_es_relativa_y_versionable():
    assert m().RUTA == ".claude/registro/calibracion.json"
    assert not m().RUTA.startswith("/") and "\\" not in m().RUTA and ":" not in m().RUTA


def test_la_huella_es_el_sha256_del_modulo_con_crlf_pasado_a_lf():
    lf, crlf = b"REGLAS = ()\ndef verificar(ctx):\n    return []\n", b"REGLAS = ()\r\ndef verificar(ctx):\r\n    return []\r\n"
    assert m().huella(lf) == "sha256:" + hashlib.sha256(lf).hexdigest()
    assert m().huella(crlf) == m().huella(lf), "el fin de línea no invalida la calibración"
    assert m().huella(lf + b" ") != m().huella(lf), "cualquier otro cambio sí"
    with temporal() as raiz:
        (raiz / "verificar_sql.py").write_bytes(crlf)
        assert m().huella_del_archivo(raiz / "verificar_sql.py") == m().huella(lf)


def test_un_bloqueo_calibrado_bloquea_tal_cual():
    h = hallazgo()
    resultado = efectivo(h, registro_con({"sql": {"SQL-01": entrada()}}))
    assert resultado == h and resultado["modo"] == "bloqueo" and dice(resultado) == "", resultado


def test_sin_registro_un_bloqueo_llega_como_aviso_y_dice_que_falta_probarla():
    for registro in (registro_con({}), registro_con({"sql": {}}), registro_con({"web": {"SQL-01": entrada()}})):
        resultado = efectivo(hallazgo(), registro)
        assert resultado["modo"] == "aviso" and resultado[m().CLAVE]["motivo"] == "sin calibrar", resultado
        assert dice(resultado) == solo_avisa("falta probarla contra el proyecto", ACEPTA), dice(resultado)


def test_el_comando_corre_el_reglas_py_del_plugin_con_su_ruta_absoluta_entre_comillas():
    assert m().REGLAS_PY == REGLAS_PY, (m().REGLAS_PY, REGLAS_PY)
    assert os.path.isabs(REGLAS_PY) and os.path.isfile(REGLAS_PY), REGLAS_PY
    assert m().comando("sql", "x") == '%s "%s" --calibrar sql "x" --guardar' % (m().interprete(), REGLAS_PY)


@contextlib.contextmanager
def solo_en_el_path(*nombres, ejecutable=None):
    with temporal() as carpeta:
        for nombre in nombres:
            ruta = carpeta / (nombre + (".exe" if os.name == "nt" else ""))
            ruta.write_bytes(b"")
            os.chmod(ruta, 0o755)
        path, actual = os.environ.get("PATH"), sys.executable
        os.environ["PATH"] = str(carpeta)
        if ejecutable is not None:
            sys.executable = ejecutable
        try:
            yield
        finally:
            sys.executable = actual
            if path is None:
                os.environ.pop("PATH", None)
            else:
                os.environ["PATH"] = path


def interprete_del_aviso():
    dicho, fin = m().comando("sql", "x"), ' "%s" --calibrar sql "x" --guardar' % REGLAS_PY
    assert dicho.endswith(fin), dicho
    return dicho[:-len(fin)]


def test_el_comando_llama_por_su_nombre_al_python_del_path_para_correr_en_cualquier_terminal():
    if os.name == "nt":
        casos = ((("python",), "python"), (("python", "python3"), "python"), (("python3",), "python3"))
    else:
        casos = ((("python3",), "python3"), (("python", "python3"), "python3"))
    for nombres, esperado in casos:
        with solo_en_el_path(*nombres):
            assert interprete_del_aviso() == esperado, (nombres, interprete_del_aviso())


def test_sin_python_en_el_path_el_comando_usa_el_interprete_actual_entre_comillas_o_python3():
    con_espacios = os.path.join(os.sep, "mis pythons", "python.exe")
    for ejecutable, esperado in ((con_espacios, '"%s"' % con_espacios), ("", "python3")):
        with solo_en_el_path(ejecutable=ejecutable):
            assert interprete_del_aviso() == esperado, (ejecutable, interprete_del_aviso())
    if os.name != "nt":
        with solo_en_el_path("python"):
            assert interprete_del_aviso() == '"%s"' % sys.executable, "en Linux y macOS, python puede ser Python 2"


PALABRAS_PROPIAS = ("calibra", "módulo", "línea base", "corpus", "sembrado", "disputa", "hallazgo", "acierto")


def test_cada_motivo_se_dice_en_palabras_comunes_con_un_solo_paso_y_nunca_con_el_comando():
    con_aciertos, calibrada = entrada(aciertos=3, en_bloqueo=3), registro_con({"sql": {"SQL-01": entrada()}})
    casos = (
        ("falta probarla contra el proyecto", ACEPTA, True, efectivo(hallazgo(), registro_con({}))),
        ("cambió su código y falta probarla otra vez", ACEPTA_OTRA_VEZ, True, efectivo(hallazgo(), calibrada, fuente(huella=OTRA_HUELLA))),
        ("no trae un error de ejemplo con qué probarla", "corrígela con /odd-ws:graduar", False, efectivo(hallazgo(), calibrada, fuente(sembrados={}))),
        ("en la prueba no atrapó su error de ejemplo", "corrígela con /odd-ws:graduar", False,
         efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada(atrapa=False)}}))),
        ("salta en 3 lugares con código que nadie corrigió ni aceptó", "corre /odd-ws:doctor: ahí decides si ese código se corrige o se acepta", True,
         efectivo(hallazgo(), registro_con({"sql": {"SQL-01": con_aciertos}}))),
        ("el código viejo que se aceptó es de otra prueba y falta probarla otra vez", ACEPTA_OTRA_VEZ, True,
         efectivo(hallazgo(), m().Registro({"sql": {"SQL-01": con_aciertos}}, None, linea_base=linea_base_de(entrada(), ("a.sql", "SELECT MAL", 3))))),
        ("no se puede leer .claude/registro/calibracion.json", "corre /odd-ws:doctor", False, efectivo(hallazgo(), m().Registro({}, "roto"))),
        (".claude/registro/calibracion.json puede ser de un odd-ws más nuevo que el tuyo", "corre /odd-ws:doctor", False,
         efectivo(hallazgo(), m().Registro({}, m().CLAVE_NUEVA % ("x", "y")))),
        ("no se puede leer .claude/registro/disputas", "corre /odd-ws:doctor", False, efectivo(hallazgo(), m().Registro({}, None, disputas_ilegibles=True))),
        ("alguien anotó que se equivoca, en .claude/registro/disputas/SQL-01.md", "corre /odd-ws:doctor", False,
         efectivo(hallazgo(), m().Registro({}, None, disputas=frozenset({"SQL-01"})))),
    )
    for porque, paso, corrige, resultado in casos:
        assert dice(resultado) == solo_avisa(porque, paso, corrige=corrige), dice(resultado)
        assert bool(resultado[m().CLAVE]["probar"]) == corrige, resultado
        sin_rutas = dice(resultado).replace(".claude/registro/calibracion.json", "").replace(".claude/registro/disputas", "")
        assert not [palabra for palabra in PALABRAS_PROPIAS if palabra in sin_rutas.lower()], dice(resultado)
        assert "reglas.py" not in dice(resultado) and "--guardar" not in dice(resultado), "el comando lo tiene el doctor"


def test_varias_reglas_dicen_su_motivo_una_vez_y_el_paso_una_sola_vez_por_clase_de_paso():
    vieja = [efectivo(hallazgo(id_=id_), registro_con({"sql": {id_: entrada()}}), fuente(OTRA_HUELLA, {id_: "x"})) for id_ in ("SQL-01", "SQL-02", "SQL-01")]
    assert m().por_que_solo_avisan(vieja) == [
        "SQL-01 debería frenar y hoy solo avisa: cambió su código y falta probarla otra vez.",
        "SQL-02 debería frenar y hoy solo avisa: cambió su código y falta probarla otra vez.",
        "Para que frenen, corrige lo de arriba y después corre /odd-ws:doctor y acepta que las pruebe otra vez."], m().por_que_solo_avisan(vieja)
    disputada = efectivo(hallazgo(id_="SQL-03"), m().Registro({}, None, disputas=frozenset({"SQL-03"})))
    assert m().por_que_solo_avisan([*vieja, disputada])[3:] == [
        "Para que SQL-01, SQL-02 frenen, corrige lo de arriba y después corre /odd-ws:doctor y acepta que las pruebe otra vez.",
        "Para que SQL-03 frene, corre /odd-ws:doctor."], m().por_que_solo_avisan([*vieja, disputada])
    assert m().por_que_solo_avisan([hallazgo(modo="aviso"), hallazgo()]) == [], "la que pide aviso y la que frena no dicen nada"
    assert [(" pregúntale si la apagas para todo el equipo mientras tanto (`" in dicho, dicho.endswith(" --corrige %s` muestra cómo corregirla y cómo apagarla)." % cual))
            for ids, cual in ((("SQL-01", "SQL-01"), "SQL-01"), (("SQL-01", "SQL-02"), "<ID>"))
            for dicho in [m().si_se_equivoca([{"id": id_} for id_ in ids])]] == [(True, True)] * 2, "con varias reglas no elige una"


def test_un_modulo_que_cambio_da_calibracion_vieja_con_la_carpeta_del_corpus():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}}
    resultado = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada()}}), fuente(huella=OTRA_HUELLA), repos)
    assert resultado["modo"] == "aviso"
    assert resultado[m().CLAVE]["motivo"] == "calibración vieja" and comando_de(resultado) == comando(entre_comillas(repos["db"]["path"], "src", "sp")), resultado


def test_las_rutas_del_comando_van_entre_comillas_aunque_tengan_espacios():
    repos = {"db": {"path": os.path.join(os.sep, "mis repos", "db")}}
    vieja = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada()}}), fuente(huella=OTRA_HUELLA), repos)
    assert comando_de(vieja) == comando(entre_comillas(repos["db"]["path"], "src", "sp")), dice(vieja)
    del_config = efectivo(hallazgo(), registro_con({}), repos=repos, capas={"sql": {"extensions": [".sql"], "repos": ["db"]}})
    assert comando_de(del_config) == comando(entre_comillas(repos["db"]["path"])), dice(del_config)


def test_una_carpeta_que_termina_en_barra_invertida_la_dobla_para_no_escapar_la_comilla():
    capas = {"sql": {"extensions": [".sql"], "repos": ["db"]}}
    resultado = efectivo(hallazgo(), registro_con({}), repos={"db": {"path": "D:\\"}}, capas=capas)
    assert comando_de(resultado) == comando('"D:\\\\"'), dice(resultado)


def test_sin_regla_calibrada_la_carpeta_sale_del_primer_repo_de_la_capa():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}, "app": {"path": os.path.join(os.sep, "equipo", "app")}}
    capas = {"sql": {"extensions": [".sql"], "repos": ["app", "db"]}, "web": {"extensions": [".cs"], "repos": ["db"]}}
    sin_registro = efectivo(hallazgo(), registro_con({}), repos=repos, capas=capas)
    assert comando_de(sin_registro) == comando(entre_comillas(repos["app"]["path"])), sin_registro
    suelta = entrada(corpus={"repo": None, "commit": None, "ruta": "corpus"})
    sin_repo = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": suelta}}), fuente(huella=OTRA_HUELLA), repos, capas)
    assert comando_de(sin_repo) == comando(entre_comillas(repos["app"]["path"])), dice(sin_repo)
    calibrada = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada()}}), fuente(huella=OTRA_HUELLA), repos, capas)
    assert (comando_de(calibrada) == comando(entre_comillas(repos["db"]["path"], "src", "sp"))), \
        "una regla calibrada de la capa gana sobre la config: %s" % dice(calibrada)


def test_sin_regla_calibrada_ni_repo_de_la_capa_queda_carpeta():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}}
    suelta = entrada(corpus={"repo": None, "commit": None, "ruta": "corpus"})
    for capas in ({}, {"sql": {"extensions": [".sql"]}}, {"sql": {"extensions": [".sql"], "repos": []}},
                  {"web": {"extensions": [".cs"], "repos": ["db"]}}):
        for registro in (registro_con({}), registro_con({"sql": {"SQL-01": suelta}})):
            resultado = efectivo(hallazgo(), registro, fuente(huella=OTRA_HUELLA), repos, capas)
            assert resultado[m().CLAVE]["probar"] == ("sql", None), (capas, resultado)


def test_una_regla_sin_sembrado_o_un_modulo_sin_reglas_no_bloquea():
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    for sembrados in ({}, {"SQL-01": None}, {"SQL-02": "SELECT MAL"}):
        resultado = efectivo(hallazgo(), registro, fuente(sembrados=sembrados))
        assert resultado["modo"] == "aviso", (sembrados, resultado)
        assert dice(resultado) == solo_avisa("no trae un error de ejemplo con qué probarla", "corrígela con /odd-ws:graduar", corrige=False), dice(resultado)


def test_los_sembrados_salen_de_REGLAS_y_sin_REGLAS_no_hay_ninguno():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    modulo = types.SimpleNamespace(REGLAS=(Regla(id="A-01", sembrado="x"), Regla(id="A-02"), Regla(id="A-03", sembrado="  "),
                                           Regla(id="A-04", sembrado=3), Regla(sembrado="sin id")))
    assert m().sembrados(modulo) == {"A-01": "x", "A-02": None, "A-03": None, "A-04": None}
    assert m().sembrados(types.SimpleNamespace()) == {}
    assert m().sembrados(types.SimpleNamespace(REGLAS=42)) == {}
    assert m().sembrados(types.SimpleNamespace(REGLAS=None)) == {}


def test_un_sembrado_puede_ser_una_ruta_relativa_con_su_texto():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    declarado = {"ruta": "Migrations/0001_alta.sql", "texto": "DROP TABLE t;"}
    modulo = types.SimpleNamespace(REGLAS=(Regla(id="A-01", sembrado="x"), Regla(id="A-02", sembrado=declarado),
                                           Regla(id="A-03", sembrado={"ruta": "vista.cshtml", "texto": "MALO"})))
    encontrados = m().sembrados(modulo)
    assert encontrados == {"A-01": "x", "A-02": declarado, "A-03": {"ruta": "vista.cshtml", "texto": "MALO"}}, encontrados
    assert encontrados["A-02"] is not declarado, "una copia: el módulo no la cambia después"
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    resultado = efectivo(hallazgo(), registro, fuente(sembrados={"SQL-01": declarado}))
    assert resultado["modo"] == "bloqueo" and dice(resultado) == "", resultado


SEMBRADOS_INVALIDOS = {
    "sin ruta": {"texto": "x"},
    "sin texto": {"ruta": "a.sql"},
    "vacío": {},
    "ruta vacía": {"ruta": "", "texto": "x"},
    "ruta en blanco": {"ruta": "  ", "texto": "x"},
    "texto vacío": {"ruta": "a.sql", "texto": ""},
    "texto en blanco": {"ruta": "a.sql", "texto": " \n"},
    "ruta absoluta": {"ruta": "/Migrations/a.sql", "texto": "x"},
    "ruta con unidad": {"ruta": "C:/Migrations/a.sql", "texto": "x"},
    "ruta con barra invertida": {"ruta": "Migrations\\a.sql", "texto": "x"},
    "ruta que sube": {"ruta": "../a.sql", "texto": "x"},
    "ruta que sube adentro": {"ruta": "Migrations/../a.sql", "texto": "x"},
    "ruta con punto": {"ruta": "./a.sql", "texto": "x"},
    "ruta que termina en barra": {"ruta": "Migrations/", "texto": "x"},
    "ruta con barras dobles": {"ruta": "Migrations//a.sql", "texto": "x"},
    "ruta que no es texto": {"ruta": ["Migrations", "a.sql"], "texto": "x"},
    "texto que no es texto": {"ruta": "a.sql", "texto": b"x"},
    "clave de más": {"ruta": "a.sql", "texto": "x", "extension": ".sql"},
}


def test_un_sembrado_con_ruta_invalido_es_lo_mismo_que_no_tenerlo():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    sin_sembrado = efectivo(hallazgo(), registro, fuente(sembrados={"SQL-01": None}))
    for que, sembrado in SEMBRADOS_INVALIDOS.items():
        modulo = types.SimpleNamespace(REGLAS=(Regla(id="SQL-01", sembrado=sembrado), Regla(id="SQL-02", sembrado="y")))
        encontrados = m().sembrados(modulo)
        assert encontrados == {"SQL-01": None, "SQL-02": "y"}, (que, encontrados)
        resultado = efectivo(hallazgo(), registro, m().Fuente("sql", HUELLA, encontrados))
        assert resultado == sin_sembrado and resultado["modo"] == "aviso", (que, resultado)


UBICACION = "db:src/sp/pedidos.sql@abc1234:3-5"


@contextlib.contextmanager
def sin_procesos():
    import subprocess
    lanzados, previo = [], subprocess.Popen

    def anotar(*args, **kwargs):
        lanzados.append(args)
        raise OSError("el hook no lanza procesos para leer un sembrado")

    subprocess.Popen = anotar
    try:
        yield lanzados
    finally:
        subprocess.Popen = previo


def test_un_sembrado_puede_ser_la_ubicacion_del_incidente_y_en_el_hook_se_valida_solo_su_forma_sin_git():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    declarado = {"ubicacion": UBICACION}
    de_otro_repo = {"ubicacion": "otro:src/a.sql@%s:1-1" % ("f" * 40)}
    modulo = types.SimpleNamespace(REGLAS=(Regla(id="SQL-01", sembrado=declarado), Regla(id="SQL-02", sembrado=de_otro_repo)))
    registro = registro_con({"sql": {"SQL-01": entrada(), "SQL-02": entrada()}})
    with temporal() as raiz, sin_procesos() as lanzados:
        ruta = Path(raiz) / "verificar_sql.py"
        ruta.write_text("x", encoding="utf-8")
        f = m().fuente_del_modulo("sql", modulo, str(ruta))
        resultados = [efectivo(hallazgo(id_=id_), registro, m().Fuente("sql", HUELLA, f.sembrados)) for id_ in ("SQL-01", "SQL-02")]
    assert lanzados == [], lanzados
    assert f.sembrados == {"SQL-01": declarado, "SQL-02": de_otro_repo}, f.sembrados
    assert f.sembrados["SQL-01"] is not declarado, "una copia: el módulo no la cambia después"
    for resultado in resultados:
        assert resultado["modo"] == "bloqueo" and dice(resultado) == "", resultado


UBICACIONES_MAL_FORMADAS = {
    "sin @hash": {"ubicacion": "db:src/sp/pedidos.sql:3-5"},
    "sin repo": {"ubicacion": ":src/sp/pedidos.sql@abc1234:3-5"},
    "sin rango": {"ubicacion": "db:src/sp/pedidos.sql@abc1234"},
    "rango al revés": {"ubicacion": "db:src/sp/pedidos.sql@abc1234:5-3"},
    "desde la línea 0": {"ubicacion": "db:src/sp/pedidos.sql@abc1234:0-3"},
    "ruta absoluta": {"ubicacion": "db:/src/sp/pedidos.sql@abc1234:3-5"},
    "ruta que sube": {"ubicacion": "db:../pedidos.sql@abc1234:3-5"},
    "ruta con punto": {"ubicacion": "db:./pedidos.sql@abc1234:3-5"},
    "ruta con barras dobles": {"ubicacion": "db:src//pedidos.sql@abc1234:3-5"},
    "hash corto": {"ubicacion": "db:src/sp/pedidos.sql@abc12:3-5"},
    "hash en mayúsculas": {"ubicacion": "db:src/sp/pedidos.sql@ABC1234:3-5"},
    "un archivo de la instancia": {"ubicacion": "docs/pedidos.md"},
    "una memoria": {"ubicacion": "db:memoria:pedidos"},
    "vacía": {"ubicacion": ""},
    "que no es texto": {"ubicacion": 3},
    "con ruta y texto": {"ubicacion": UBICACION, "ruta": "a.sql", "texto": "x"},
    "clave de más": {"ubicacion": UBICACION, "extension": ".sql"},
}


def test_una_ubicacion_mal_formada_es_lo_mismo_que_no_tener_sembrado():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    sin_sembrado = efectivo(hallazgo(), registro, fuente(sembrados={"SQL-01": None}))
    for que, sembrado in UBICACIONES_MAL_FORMADAS.items():
        modulo = types.SimpleNamespace(REGLAS=(Regla(id="SQL-01", sembrado=sembrado), Regla(id="SQL-02", sembrado="y")))
        with sin_procesos() as lanzados:
            encontrados = m().sembrados(modulo)
        assert lanzados == [] and encontrados == {"SQL-01": None, "SQL-02": "y"}, (que, encontrados)
        resultado = efectivo(hallazgo(), registro, m().Fuente("sql", HUELLA, encontrados))
        assert resultado == sin_sembrado and resultado["modo"] == "aviso", (que, resultado)


def test_un_sembrado_puede_ser_una_lista_de_sembrados_de_las_tres_formas():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    varios = ["SELECT MAL", {"ruta": "Migrations/0001_alta.sql", "texto": "DROP TABLE t;"}, {"ubicacion": UBICACION}]
    modulo = types.SimpleNamespace(REGLAS=(Regla(id="SQL-01", sembrado=varios), Regla(id="SQL-02", sembrado=tuple(varios)),
                                           Regla(id="SQL-03", sembrado=[{"ubicacion": UBICACION}])))
    encontrados = m().sembrados(modulo)
    assert encontrados == {"SQL-01": varios, "SQL-02": varios, "SQL-03": [{"ubicacion": UBICACION}]}, encontrados
    assert encontrados["SQL-01"] is not varios and encontrados["SQL-01"][1] is not varios[1], "una copia: el módulo no la cambia después"
    resultado = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada()}}), fuente(sembrados=encontrados))
    assert resultado["modo"] == "bloqueo" and dice(resultado) == "", resultado


def test_una_lista_vacia_o_con_un_sembrado_invalido_es_lo_mismo_que_no_tener_sembrado():
    Regla = lambda **kw: types.SimpleNamespace(**kw)
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    sin_sembrado = efectivo(hallazgo(), registro, fuente(sembrados={"SQL-01": None}))
    invalidas = {"vacía": [], "con un texto vacío": ["SELECT MAL", " "], "con una ruta inválida": ["x", SEMBRADOS_INVALIDOS["ruta que sube"]],
                 "con una ubicación mal formada": ["x", UBICACIONES_MAL_FORMADAS["sin @hash"]], "anidada": [["x"]], "con un None": ["x", None]}
    for que, sembrado in invalidas.items():
        modulo = types.SimpleNamespace(REGLAS=(Regla(id="SQL-01", sembrado=sembrado), Regla(id="SQL-02", sembrado="y")))
        encontrados = m().sembrados(modulo)
        assert encontrados == {"SQL-01": None, "SQL-02": "y"}, (que, encontrados)
        resultado = efectivo(hallazgo(), registro, m().Fuente("sql", HUELLA, encontrados))
        assert resultado == sin_sembrado, (que, resultado)


def test_un_REGLAS_que_sale_con_SystemExit_al_leerse_deja_sin_sembrados_y_no_corta_al_que_llama():
    class SaleAlRecorrer:
        def __iter__(self):
            raise SystemExit(3)

    class SaleAlLeerElSembrado:
        id = "A-01"

        @property
        def sembrado(self):
            raise SystemExit("chau")

    for reglas in (SaleAlRecorrer(), (SaleAlLeerElSembrado(),)):
        assert m().sembrados(types.SimpleNamespace(REGLAS=reglas)) == {}, reglas
    f = m().fuente_del_paquete(Paquete(), types.SimpleNamespace(REGLAS=SaleAlRecorrer()))
    assert f == m().Fuente("sql", HUELLA, {}, "alfa"), f
    resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), f, m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}}), {})
    assert resultado["modo"] == "aviso" and resultado[m().CLAVE]["motivo"] == "sin calibrar", resultado


def test_una_calibracion_que_no_atrapa_su_sembrado_o_con_aciertos_en_bloqueo_no_bloquea():
    for datos, porque in ((entrada(atrapa=False), "en la prueba no atrapó su error de ejemplo"),
                          (entrada(aciertos=4, en_bloqueo=2), "salta en 2 lugares con código que nadie corrigió ni aceptó")):
        resultado = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": datos}}))
        assert resultado["modo"] == "aviso", resultado
        assert resultado[m().CLAVE]["motivo"] == "no pasó la calibración" and ": %s.\n" % porque in dice(resultado), dice(resultado)
    con_avisos = efectivo(hallazgo(), registro_con({"sql": {"SQL-01": entrada(aciertos=5, en_bloqueo=0)}}))
    assert con_avisos["modo"] == "bloqueo", "los aciertos en aviso no le quitan el bloqueo"


def linea_base_de(calibrada, *entradas, corpus=CORPUS, id_="SQL-01"):
    return {"sql": {id_: {"calibracion": m().huella_de_la_regla(calibrada), "corpus": dict(corpus), "ignora_mayusculas": False,
                          "entradas": [{"ruta": ruta, "fragmento": fragmento, "conteo": n} for ruta, fragmento, n in entradas]}}}


DECIDIRLO = "corre /odd-ws:doctor: ahí decides si ese código se corrige o se acepta"


def sin_aceptar(lugares, id_="SQL-01"):
    return solo_avisa("salta en %s con código que nadie corrigió ni aceptó" % lugares, DECIDIRLO, id_)


def test_lo_ilegible_que_le_quita_el_freno_a_una_regla_se_distingue_de_una_regla_sin_probar():
    capas = {"sql": {"SQL-01": entrada()}}
    ilegibles = {"no se puede leer .claude/registro/calibracion.json": (m().Registro({}, "no es JSON"), fuente()),
                 "no se puede leer .claude/registro/disputas": (m().Registro(capas, None, disputas_ilegibles=True), fuente()),
                 "no se puede leer .claude/reglas/verificar_sql.py": (m().Registro(capas, None), fuente()._replace(huella=None))}
    for porque, (registro, una) in ilegibles.items():
        resultado = efectivo(hallazgo(), registro, una)
        assert resultado["modo"] == "aviso" and dice(resultado) == solo_avisa(porque, "corre /odd-ws:doctor", corrige=False), dice(resultado)
        assert m().sin_freno([hallazgo(), resultado, resultado]) == [porque], resultado
    for registro in (m().Registro({}, None), registro_con({"sql": {"SQL-01": entrada(atrapa=False)}}), registro_con(capas)):
        assert m().sin_freno([efectivo(hallazgo(), registro)]) == [], registro


def test_con_todos_sus_aciertos_en_bloqueo_confirmados_en_su_linea_base_la_regla_pasa_y_con_uno_sin_confirmar_no():
    calibrada = entrada(aciertos=5, en_bloqueo=3)
    capas = {"sql": {"SQL-01": calibrada}}
    todos = linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/b.sql", "SELECT MAL", 1))
    resultado = efectivo(hallazgo(), m().Registro(capas, None, linea_base=todos))
    assert resultado["modo"] == "bloqueo" and dice(resultado) == "", resultado
    falta_uno = linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 2))
    resultado = efectivo(hallazgo(), m().Registro(capas, None, linea_base=falta_uno))
    assert resultado["modo"] == "aviso" and dice(resultado) == sin_aceptar("1 lugar"), dice(resultado)
    assert dice(efectivo(hallazgo(), registro_con(capas))) == sin_aceptar("3 lugares"), "sin línea base, como antes"


def test_una_linea_base_de_otra_calibracion_o_que_confirma_de_mas_no_vale_y_un_paquete_no_la_usa():
    calibrada = entrada(aciertos=3, en_bloqueo=3)
    capas = {"sql": {"SQL-01": calibrada}}
    otras = {"otra calibración": linea_base_de(entrada(aciertos=3, en_bloqueo=3, fecha="2026-11-21"), ("src/sp/a.sql", "SELECT MAL", 3)),
             "otro commit del corpus": linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 3), corpus=dict(CORPUS, commit="1" * 40)),
             "otro repo del corpus": linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 3), corpus=dict(CORPUS, repo="web")),
             "confirma más de los que hay": linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 4)),
             "de otra regla": linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 3), id_="SQL-02")}
    for que, lineas in otras.items():
        resultado = efectivo(hallazgo(), m().Registro(capas, None, linea_base=lineas))
        esperado = sin_aceptar("3 lugares") if que == "de otra regla" else solo_avisa(
            "el código viejo que se aceptó es de otra prueba y falta probarla otra vez", ACEPTA_OTRA_VEZ)
        assert resultado["modo"] == "aviso" and dice(resultado) == esperado, (que, dice(resultado))
    del_paquete = m().Registro(capas, None, {"sql": {"alfa": {"ALF-01": calibrada}}},
                               linea_base=linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 3), id_="ALF-01"))
    resultado = efectivo(hallazgo(id_="ALF-01"), del_paquete, fuente_de_paquete())
    assert resultado["modo"] == "aviso" and dice(resultado) == sin_aceptar("3 lugares", "ALF-01"), "los paquetes no tienen línea base"


def test_el_registro_lee_la_linea_base_de_la_raiz_y_con_una_ilegible_el_motivo_es_ese_archivo():
    from odd_ws import linea_base
    calibrada = entrada(aciertos=1, en_bloqueo=1)
    with temporal() as raiz:
        m().escribir(raiz, {"sql": {"SQL-01": calibrada}})
        assert m().registro(raiz).linea_base == {}
        lineas = linea_base_de(calibrada, ("src/sp/a.sql", "SELECT MAL", 1))
        linea_base.escribir(raiz, lineas)
        actual = m().registro(raiz)
        assert actual.linea_base == lineas and efectivo(hallazgo(), actual)["modo"] == "bloqueo", actual
        (raiz / linea_base.RUTA).write_text("{roto", encoding="utf-8")
        actual = m().registro(raiz)
        assert actual.linea_base == {} and actual.roto is None and efectivo(hallazgo(), actual)["modo"] == "aviso", actual
        assert dice(efectivo(hallazgo(), actual)) == ("SQL-01 debería frenar y hoy solo avisa: el código viejo que se aceptó está en "
                                                     ".claude/registro/linea-base.json, que no se puede leer.\nPara que frene, corre /odd-ws:doctor."), actual
        (raiz / linea_base.RUTA).write_text(json.dumps({"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {}, "nueva": 1}), encoding="utf-8")
        assert "linea-base.json, que puede ser de un odd-ws más nuevo que el tuyo.\nPara que frene" in dice(efectivo(hallazgo(), m().registro(raiz)))
        limpia = entrada(aciertos=0, en_bloqueo=0)
        m().escribir(raiz, {"sql": {"SQL-01": limpia}})
        assert efectivo(hallazgo(), m().registro(raiz))["modo"] == "bloqueo", "a la que no tiene código viejo no le importa ese archivo"


def test_un_aviso_pedido_queda_igual_sin_mirar_el_registro():
    h = hallazgo(modo="aviso")
    for registro in (registro_con({}), m().Registro({}, "no se puede leer")):
        resultado = efectivo(h, registro)
        assert resultado is h and dice(resultado) == "", resultado


def test_un_hallazgo_sin_modo_o_con_otro_llega_como_aviso_con_el_motivo():
    registro = registro_con({"sql": {"SQL-01": entrada()}})
    for h in ({"id": "SQL-01", "mensaje": "mal"}, hallazgo(modo="Bloqueo"), hallazgo(modo=None), hallazgo(modo=["bloqueo"])):
        resultado = efectivo(h, registro)
        assert resultado["modo"] == "aviso", resultado
        assert dice(resultado) == solo_avisa("su código no dice si frena o avisa (`modo`)", "corrígela con /odd-ws:graduar", corrige=False), resultado
        sin_fuente = m().modo_efectivo(h, None, registro, {})
        assert sin_fuente["modo"] == "aviso" and dice(sin_fuente) == dice(resultado), sin_fuente


def test_sin_fuente_un_bloqueo_no_bloquea():
    for registro in (registro_con({"sql": {"SQL-01": entrada()}}), m().Registro({}, "roto")):
        resultado = m().modo_efectivo(hallazgo(), None, registro, {})
        assert resultado["modo"] == "aviso", resultado
        assert dice(resultado) == solo_avisa("no es de una capa ni de un paquete", "corrígela con /odd-ws:graduar", corrige=False), resultado
    h = hallazgo(modo="aviso")
    assert m().modo_efectivo(h, None, registro_con({}), {}) is h


def disputada_(id_):
    return solo_avisa("alguien anotó que se equivoca, en .claude/registro/disputas/%s.md" % id_, "corre /odd-ws:doctor", id_, corrige=False)


def test_una_disputa_abierta_vuelve_a_aviso_una_regla_calibrada_y_dice_como_cerrarla():
    calibrada = registro_con({"sql": {"SQL-01": entrada()}})
    disputada = m().Registro(calibrada.capas, None, disputas=frozenset({"SQL-01"}))
    resultado = efectivo(hallazgo(), disputada)
    assert resultado["modo"] == "aviso" and dice(resultado) == disputada_("SQL-01"), dice(resultado)
    otra = efectivo(hallazgo(), m().Registro(calibrada.capas, None, disputas=frozenset({"SQL-02"})))
    assert otra["modo"] == "bloqueo" and dice(otra) == "", "la disputa es de su ID y de ningún otro"
    sin_calibrar = efectivo(hallazgo(), m().Registro({}, None, disputas=frozenset({"SQL-01"})))
    assert dice(sin_calibrar) == disputada_("SQL-01"), "la disputa es lo primero que se dice: es la decisión del usuario"


def test_un_id_que_no_es_texto_no_rompe_el_chequeo_de_disputas():
    for id_ in (5, ("SQL", 1)):
        resultado = efectivo(hallazgo(id_=id_), m().Registro({"sql": {}}, None, disputas=frozenset({"5"})))
        assert resultado["modo"] == "aviso", resultado


def test_las_disputas_se_leen_de_la_carpeta_y_borrar_el_archivo_la_cierra():
    with temporal() as raiz:
        m().escribir(raiz, {"sql": {"SQL-01": entrada()}})
        carpeta = raiz / ".claude" / "registro" / "disputas"
        carpeta.mkdir()
        (carpeta / "SQL-01.md").write_text("Abre: Ana\nBloqueo: SQL-01 en a.sql\nPor qué: falso positivo\n", encoding="utf-8")
        (carpeta / "sql-02.md").write_text("", encoding="utf-8")
        (carpeta / "SQL-03.txt").write_text("", encoding="utf-8")
        (carpeta / ".gitkeep").write_text("", encoding="utf-8")
        assert m().DISPUTAS == ".claude/registro/disputas"
        assert m().disputas(raiz) == frozenset({"SQL-01", "SQL-02"}), m().disputas(raiz)
        f = fuente(sembrados={"SQL-01": "x", "SQL-02": "y", "SQL-03": "z"})
        resultado = m().aplicar([(f, [hallazgo(), hallazgo(id_="SQL-02"), hallazgo(id_="SQL-03")])], str(raiz), {})
        assert [h["modo"] for h in resultado] == ["aviso", "aviso", "aviso"], resultado
        assert dice(resultado[0]) == disputada_("SQL-01") and dice(resultado[1]) == disputada_("SQL-02"), resultado
        assert "falta probarla" in dice(resultado[2]), "un archivo que no es .md no es una disputa"
        (carpeta / "SQL-01.md").unlink()
        resultado = m().aplicar([(f, [hallazgo()])], str(raiz), {})
        assert resultado[0]["modo"] == "bloqueo" and dice(resultado[0]) == "", resultado
        assert sorted(os.listdir(carpeta)) == [".gitkeep", "SQL-03.txt", "sql-02.md"], "ningún script escribe ni borra una disputa"


def test_una_carpeta_de_disputas_ilegible_deja_todo_en_aviso_y_lo_dice():
    with temporal() as raiz:
        m().escribir(raiz, {"sql": {"SQL-01": entrada()}})
        (raiz / ".claude" / "registro" / "disputas").write_text("no soy una carpeta", encoding="utf-8")
        registro = m().registro(raiz)
        assert registro.disputas_ilegibles and registro.capas, registro
        resultado = m().aplicar([(fuente(), [hallazgo()])], str(raiz), {})
        assert resultado[0]["modo"] == "aviso", resultado
        assert dice(resultado[0]) == solo_avisa("no se puede leer .claude/registro/disputas", "corre /odd-ws:doctor", corrige=False), dice(resultado[0])
    with temporal() as raiz:
        assert m().disputas(raiz) == frozenset() and m().registro(raiz) == m().Registro({}, None), "sin carpeta no hay disputas"


class Paquete:
    def __init__(self, nombre="alfa", capa="sql", huella=HUELLA):
        self.nombre, self.capa, self.huella = nombre, capa, huella


def fuente_de_paquete(huella=HUELLA, sembrados=None, nombre="alfa"):
    modulo = types.SimpleNamespace(REGLAS=[types.SimpleNamespace(id=id_, sembrado=s)
                                           for id_, s in ({"ALF-01": "MALO"} if sembrados is None else sembrados).items()])
    return m().fuente_del_paquete(Paquete(nombre, "sql", huella), modulo)


def test_la_fuente_de_un_paquete_lleva_la_huella_de_su_lock_y_su_nombre():
    f = fuente_de_paquete()
    assert f == m().Fuente("sql", HUELLA, {"ALF-01": "MALO"}, "alfa"), f
    assert m().fuente_del_paquete(Paquete(), None) == m().Fuente("sql", HUELLA, {}, "alfa")
    assert m().Fuente("sql", HUELLA, {}).paquete is None, "la fuente de una capa no tiene paquete"


def test_una_regla_de_paquete_sin_calibrar_solo_avisa_y_calibrada_bloquea():
    del_paquete = hallazgo(id_="ALF-01")
    capa_calibrada = m().Registro({"sql": {"ALF-01": entrada()}}, None)
    resultado = m().modo_efectivo(del_paquete, fuente_de_paquete(), capa_calibrada, {})
    assert resultado["modo"] == "aviso", "la entrada de una capa no vale para un paquete: %r" % resultado
    assert dice(resultado) == solo_avisa("falta probarla contra el proyecto", ACEPTA, "ALF-01"), resultado
    calibrado = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}})
    resultado = m().modo_efectivo(del_paquete, fuente_de_paquete(), calibrado, {})
    assert resultado is del_paquete and resultado["modo"] == "bloqueo", resultado
    otro_paquete = m().modo_efectivo(del_paquete, fuente_de_paquete(nombre="beta"), calibrado, {})
    assert otro_paquete["modo"] == "aviso", "la entrada de un paquete no vale para otro"
    en_otra_capa = m().Registro({}, None, {"web": {"alfa": {"ALF-01": entrada()}}})
    assert m().modo_efectivo(del_paquete, fuente_de_paquete(), en_otra_capa, {})["modo"] == "aviso", "ni en otra capa"


def test_un_lock_con_otra_huella_deja_vieja_la_calibracion_del_paquete():
    calibrado = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}})
    resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(huella=OTRA_HUELLA), calibrado, {})
    assert resultado["modo"] == "aviso", resultado
    assert dice(resultado) == solo_avisa("cambió su código y falta probarla otra vez", ACEPTA_OTRA_VEZ, "ALF-01"), dice(resultado)


EN_SU_REPO = "corrígela en el repo del paquete alfa, con una etiqueta nueva"


def test_un_paquete_sin_sembrado_o_que_no_pasa_lo_arregla_su_repo():
    calibrado = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}})
    resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(sembrados={"ALF-01": None}), calibrado, {})
    assert dice(resultado) == solo_avisa("no trae un error de ejemplo con qué probarla", EN_SU_REPO, "ALF-01", corrige=False), resultado
    no_paso = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada(atrapa=False)}}})
    resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(), no_paso, {})
    assert dice(resultado) == solo_avisa("en la prueba no atrapó su error de ejemplo", EN_SU_REPO, "ALF-01", corrige=False), resultado


def test_la_carpeta_del_comando_de_un_paquete_sale_de_su_corpus_o_del_de_su_capa():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}}
    carpeta = comando(entre_comillas(repos["db"]["path"], "src", "sp"))
    del_paquete = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}})
    vieja = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(huella=OTRA_HUELLA), del_paquete, repos)
    assert comando_de(vieja) == carpeta, dice(vieja)
    solo_la_capa = m().Registro({"sql": {"SQL-01": entrada()}}, None)
    sin_calibrar = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(), solo_la_capa, repos)
    assert comando_de(sin_calibrar) == carpeta, dice(sin_calibrar)


def test_la_carpeta_de_un_paquete_sin_corpus_sale_del_primer_repo_de_su_capa():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}}
    capas = {"sql": {"extensions": [".sql"], "repos": ["db"]}}
    for registro in (m().Registro({}, None), m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada(corpus=dict(CORPUS, repo=None))}}})):
        resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(huella=OTRA_HUELLA), registro, repos, capas)
        assert resultado["modo"] == "aviso" and (comando_de(resultado) == comando(entre_comillas(repos["db"]["path"]))), \
            (registro, dice(resultado))


def test_una_disputa_vale_tambien_para_una_regla_de_paquete():
    calibrado = m().Registro({}, None, {"sql": {"alfa": {"ALF-01": entrada()}}}, frozenset({"ALF-01"}))
    resultado = m().modo_efectivo(hallazgo(id_="ALF-01"), fuente_de_paquete(), calibrado, {})
    assert resultado["modo"] == "aviso" and dice(resultado) == disputada_("ALF-01"), dice(resultado)


def test_un_modulo_no_puede_fingir_el_motivo():
    falso = {"motivo": "inventado", "porque": "x", "paso": "nada", "probar": None}
    h = hallazgo(modo="aviso", **{m().CLAVE: falso})
    assert dice(m().modo_efectivo(h, fuente(), registro_con({}), {})) == ""
    calibrado = m().modo_efectivo(hallazgo(**{m().CLAVE: falso}), fuente(), registro_con({"sql": {"SQL-01": entrada()}}), {})
    assert calibrado["modo"] == "bloqueo" and dice(calibrado) == "", calibrado


def test_el_registro_ausente_es_vacio_y_no_esta_roto():
    with temporal() as raiz:
        assert m().cargar(raiz) == m().Calibradas({}, {})
        assert m().registro(raiz) == m().Registro({}, None)


def test_escribir_y_leer_ida_y_vuelta_ordenado_en_lf_sin_bom():
    with temporal() as raiz:
        capas = {"web": {"WEB-02": entrada(), "WEB-01": entrada(atrapa=False)}, "sql": {"SQL-01": entrada(archivos=0)}}
        m().escribir(raiz, capas)
        crudo = (raiz / m().RUTA).read_bytes()
        assert not crudo.startswith(b"\xef\xbb\xbf") and b"\r\n" not in crudo and crudo.endswith(b"}\n"), crudo[:40]
        datos = json.loads(crudo.decode("utf-8"))
        assert datos["version"] == m().VERSION == 1
        assert list(datos) == ["version", "capas"], "sin paquetes calibrados, el registro no nombra los paquetes"
        assert list(datos["capas"]) == ["sql", "web"] and list(datos["capas"]["web"]) == ["WEB-01", "WEB-02"], datos
        assert m().cargar(raiz) == m().Calibradas(capas, {})
        assert sorted(os.listdir(raiz / ".claude" / "registro")) == ["calibracion.json"], "no deja el temporal"


def test_preparar_deja_lo_nuevo_aparte_hasta_confirmarlo_y_descartar_lo_quita_sin_tocar_lo_que_habia():
    with temporal() as raiz:
        ruta = str(raiz / "registro" / "escapes.jsonl")
        m().escribir_bytes(ruta, b"antes\n")
        m().preparar_bytes(ruta, b"despues\n")
        assert Path(ruta).read_bytes() == b"antes\n", "preparar no toca el archivo"
        assert Path(ruta + ".nuevo").read_bytes() == b"despues\n"
        m().descartar_bytes(ruta)
        assert sorted(os.listdir(raiz / "registro")) == ["escapes.jsonl"] and Path(ruta).read_bytes() == b"antes\n"
        m().descartar_bytes(ruta)
        m().preparar_bytes(ruta, b"despues\n")
        m().confirmar_bytes(ruta)
        assert sorted(os.listdir(raiz / "registro")) == ["escapes.jsonl"] and Path(ruta).read_bytes() == b"despues\n"
        try:
            m().confirmar_bytes(ruta)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("confirmar sin preparar no falla")
        assert Path(ruta).read_bytes() == b"despues\n"
        os.mkdir(ruta + ".nuevo")
        m().descartar_bytes(ruta)
        assert os.path.isdir(ruta + ".nuevo"), "descartar no borra una carpeta"


def test_los_paquetes_van_aparte_de_las_capas_por_capa_y_por_nombre():
    with temporal() as raiz:
        capas = {"sql": {"SQL-01": entrada()}}
        de_paquetes = {"sql": {"zeta": {"ZET-01": entrada()}, "alfa": {"ALF-02": entrada(), "ALF-01": entrada(atrapa=False)}},
                       "web": {}}
        m().escribir(raiz, capas, de_paquetes)
        datos = json.loads((raiz / m().RUTA).read_text(encoding="utf-8"))
        assert list(datos) == ["version", "capas", "paquetes"], datos
        assert list(datos["paquetes"]) == ["sql"], "una capa sin paquetes calibrados no aparece"
        assert list(datos["paquetes"]["sql"]) == ["alfa", "zeta"] and list(datos["paquetes"]["sql"]["alfa"]) == ["ALF-01", "ALF-02"], datos
        assert m().cargar(raiz) == m().Calibradas(capas, {"sql": de_paquetes["sql"]})
        assert m().registro(raiz).paquetes == {"sql": de_paquetes["sql"]}
        m().escribir(raiz, capas, {"sql": {}})
        assert "paquetes" not in json.loads((raiz / m().RUTA).read_text(encoding="utf-8"))


def test_el_registro_roto_o_con_otra_forma_no_deja_bloquear_y_lo_dice():
    buena = entrada()
    rotos = {
        "no es json": "{roto",
        "no es un objeto": "[]",
        "otra version": json.dumps({"version": 2, "capas": {}}),
        "version booleana": json.dumps({"version": True, "capas": {}}),
        "clave desconocida": json.dumps({"version": 1, "capas": {}, "otra": 1}),
        "capas no es objeto": json.dumps({"version": 1, "capas": []}),
        "regla no es objeto": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": 3}}}),
        "falta una clave": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": {k: v for k, v in buena.items() if k != "huella"}}}}),
        "clave de mas": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, extra=1)}}}),
        "huella mal formada": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, huella="sha1:x")}}}),
        "atrapa no booleano": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, atrapa_su_sembrado="si")}}}),
        "aciertos negativos": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, aciertos=-1)}}}),
        "archivos booleanos": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, archivos_del_corpus=True)}}}),
        "ruta absoluta": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, corpus=dict(CORPUS, ruta="/abs"))}}}),
        "ruta de windows": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, corpus=dict(CORPUS, ruta="C:\\db"))}}}),
        "corpus sin commit": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, corpus={"repo": "db", "ruta": "x"})}}}),
        "fecha mal formada": json.dumps({"version": 1, "capas": {"sql": {"SQL-01": dict(buena, fecha="ayer")}}}),
        "paquetes no es objeto": json.dumps({"version": 1, "capas": {}, "paquetes": []}),
        "capa de paquetes no es objeto": json.dumps({"version": 1, "capas": {}, "paquetes": {"sql": []}}),
        "nombre de paquete invalido": json.dumps({"version": 1, "capas": {}, "paquetes": {"sql": {"Alfa": {}}}}),
        "paquete no es objeto": json.dumps({"version": 1, "capas": {}, "paquetes": {"sql": {"alfa": 3}}}),
        "regla de paquete mal formada": json.dumps({"version": 1, "capas": {}, "paquetes": {"sql": {"alfa": {"ALF-01": dict(buena, huella="x")}}}}),
        "anidado sin fondo": '{"version": 1, "capas": %s}' % ("[" * 100000 + "]" * 100000),
    }
    for que, texto in rotos.items():
        with temporal() as raiz:
            (raiz / ".claude" / "registro").mkdir(parents=True)
            (raiz / m().RUTA).write_text(texto, encoding="utf-8")
            try:
                m().cargar(raiz)
            except m().RegistroRoto:
                pass
            else:
                raise AssertionError("cargar acepta un registro con %s" % que)
            registro = m().registro(raiz)
            assert registro.capas == {} and registro.paquetes == {} and registro.roto, (que, registro)
            resultado = efectivo(hallazgo(), registro)
            assert resultado["modo"] == "aviso", (que, resultado)
            porque, mas_nuevo = "no se puede leer .claude/registro/calibracion.json", "de un odd-ws más nuevo que el tuyo"
            if que.startswith("clave de"):
                porque = ".claude/registro/calibracion.json puede ser " + mas_nuevo
            assert (mas_nuevo in registro.roto) == que.startswith("clave de"), (que, registro.roto)
            assert dice(resultado) == solo_avisa(porque, "corre /odd-ws:doctor", corrige=False), (que, dice(resultado))


def test_un_registro_con_bom_se_lee():
    with temporal() as raiz:
        (raiz / ".claude" / "registro").mkdir(parents=True)
        datos = {"version": 1, "capas": {"sql": {"SQL-01": entrada()}}}
        (raiz / m().RUTA).write_bytes(b"\xef\xbb\xbf" + json.dumps(datos).encode("utf-8"))
        assert m().cargar(raiz) == m().Calibradas(datos["capas"], {})


def test_aplicar_calcula_cada_grupo_con_su_fuente_y_lee_el_registro_de_la_raiz():
    with temporal() as raiz:
        m().escribir(raiz, {"sql": {"SQL-01": entrada()}}, {"sql": {"alfa": {"ALF-01": entrada()}}})
        calibrado, otro, del_paquete, sin_calibrar = hallazgo(), hallazgo(id_="SQL-02"), hallazgo(id_="ALF-01"), hallazgo(id_="BET-01")
        resultado = m().aplicar([(fuente(sembrados={"SQL-01": "x", "SQL-02": "y"}), [calibrado, otro]),
                                 (fuente_de_paquete(), [del_paquete]),
                                 (fuente_de_paquete(nombre="beta", sembrados={"BET-01": "x"}), [sin_calibrar])], str(raiz), {})
        assert [(h["id"], h["modo"]) for h in resultado] == [("SQL-01", "bloqueo"), ("SQL-02", "aviso"), ("ALF-01", "bloqueo"),
                                                             ("BET-01", "aviso")], resultado
        assert "falta probarla" in dice(resultado[1]) and "falta probarla" in dice(resultado[3]), resultado


def test_aplicar_lleva_las_capas_de_la_config_hasta_el_comando():
    repos = {"db": {"path": os.path.join(os.sep, "equipo", "db")}}
    with temporal() as raiz:
        resultado = m().aplicar([(fuente(), [hallazgo()]), (fuente_de_paquete(), [hallazgo(id_="ALF-01")])], str(raiz), repos,
                                {"sql": {"extensions": [".sql"], "repos": ["db"]}})
    assert [h["modo"] for h in resultado] == ["aviso", "aviso"], resultado
    for h in resultado:
        assert comando_de(h) == comando(entre_comillas(repos["db"]["path"])), dice(h)


def test_la_forma_por_regla_vale_solo_si_cada_regla_trae_su_funcion_y_ningun_id_se_repite():
    def regla(id_, verificar=None):
        return types.SimpleNamespace(id=id_, verificar=verificar) if verificar is not None else types.SimpleNamespace(id=id_)

    def una(ctx):
        return []

    def otra(ctx):
        return []

    assert m().funciones_por_regla(types.SimpleNamespace(REGLAS=(regla("A-01", una), regla("A-02", otra)))) == [("A-01", una), ("A-02", otra)]
    vieja = {
        "sin REGLAS": types.SimpleNamespace(),
        "REGLAS vacío": types.SimpleNamespace(REGLAS=()),
        "una regla sin función": types.SimpleNamespace(REGLAS=(regla("A-01", una), regla("A-02"))),
        "una función que no se llama": types.SimpleNamespace(REGLAS=(regla("A-01", una), regla("A-02", "otra"))),
        "un id repetido": types.SimpleNamespace(REGLAS=(regla("A-01", una), regla("A-01", otra))),
        "un id que no es texto": types.SimpleNamespace(REGLAS=(regla(1, una),)),
        "un REGLAS que no se recorre": types.SimpleNamespace(REGLAS=5),
    }
    for que, modulo in vieja.items():
        assert m().funciones_por_regla(modulo) is None, que


def test_cada_regla_corre_con_su_propia_copia_del_ctx_y_devuelve_una_lista_o_una_tupla():
    ctx = {"agregadas": [(1, "a DOS")], "hunks": [{"agregadas": [(1, "a DOS")], "quitadas": []}], "texto": "a DOS\n"}
    intacto = json.loads(json.dumps(ctx))

    def vacia(copia):
        copia["agregadas"].clear()
        copia["hunks"][0]["agregadas"] = []
        return []

    assert m().correr_regla(vacia, ctx) == [] and json.loads(json.dumps(ctx)) == intacto, ctx
    assert m().correr_regla(lambda copia: ({"id": "X"},), ctx) == [{"id": "X"}], "una tupla vale"
    for que, salida in (("un generador", (h for h in [])), ("un texto vacío", ""), ("None", None), ("un dict", {})):
        try:
            m().correr_regla(lambda copia: salida, ctx)
        except TypeError as error:
            assert str(error) == "devolvió %s y no una lista ni una tupla" % type(salida).__name__, (que, error)
        else:
            raise AssertionError("correr_regla acepta %s" % que)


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
