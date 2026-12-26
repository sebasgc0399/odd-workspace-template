import contextlib
import importlib
import json
import os
import shutil
import stat
import sys
import tempfile
import types
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []

CORPUS = {"repo": "db", "commit": "0" * 40, "ruta": "src/sp"}
CALIBRADA = "sha256:" + "c" * 64
RUTA = ".claude/registro/linea-base.json"


def m():
    return importlib.import_module("odd_ws.linea_base")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(tempfile.mkdtemp(prefix="linea-base-test-"))
    try:
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def regla(*entradas, corpus=CORPUS, ignora=False, calibrada=CALIBRADA):
    return {"calibracion": calibrada, "corpus": dict(corpus), "ignora_mayusculas": ignora,
            "entradas": [{"ruta": ruta, "fragmento": fragmento, "conteo": conteo} for ruta, fragmento, conteo in entradas]}


def poner(raiz, contenido):
    ruta = Path(raiz) / RUTA
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))


def test_la_clave_es_regla_ruta_y_fragmento_normalizado_con_un_conteo():
    conteo, sin_fragmento, sin_guardar = m().contar([("src/a.sql", "SELECT *", "bloqueo"), ("src/a.sql", "SELECT  *", "bloqueo"),
                                        ("src/b.sql", "SELECT *", "bloqueo"), ("src/a.sql", "SELECT *", "aviso"),
                                        ("src/a.sql", None, "bloqueo"), ("src/a.sql", " \t", "bloqueo"),
                                        ("src/a.sql", 7, "bloqueo")], False)
    assert conteo == Counter({("src/a.sql", "SELECT *"): 2, ("src/b.sql", "SELECT *"): 1}), conteo
    assert (sin_fragmento, sin_guardar) == (3, 0), "un acierto en bloqueo sin fragmento no tiene clave: %d" % sin_fragmento
    nueva, _ = m().recalcular(None, CORPUS, conteo, False, {m().grupo("SELECT *")}, CALIBRADA)
    assert nueva == regla(("src/a.sql", "SELECT *", 2), ("src/b.sql", "SELECT *", 1)), nueva
    with temporal() as raiz:
        m().escribir(raiz, {"sql": {"SQL-01": nueva}})
        assert m().leer(raiz) == {"sql": {"SQL-01": nueva}}, "la regla es la clave de su entrada, y la ruta y el fragmento, de cada conteo"


def test_normaliza_espacios_y_fines_de_linea_y_las_mayusculas_solo_si_la_regla_lo_pide():
    assert m().normalizar("  SELECT \t*\r\nFROM\r t\n") == "SELECT * FROM t"
    assert m().normalizar("SELECT *\r\nFROM T", True) == "select * from t"
    assert m().normalizar("Select *") != m().normalizar("SELECT *"), "sin pedirlo, las mayúsculas cuentan"
    assert m().normalizar(None) == "" and m().normalizar(3) == ""
    modulo = types.SimpleNamespace(REGLAS=(types.SimpleNamespace(id="A", ignora_mayusculas=True), types.SimpleNamespace(id="B"),
                                           types.SimpleNamespace(id="C", ignora_mayusculas="si"), types.SimpleNamespace(id=None)))
    assert m().ignoran_mayusculas(modulo) == {"A": True, "B": False, "C": False}, m().ignoran_mayusculas(modulo)
    assert m().ignoran_mayusculas(types.SimpleNamespace()) == {} and m().ignoran_mayusculas(types.SimpleNamespace(REGLAS=5)) == {}
    aciertos = [("a.sql", "MAL", "bloqueo"), ("a.sql", "mal", "bloqueo"), ("a.sql", "Mal\r\n", "bloqueo")]
    assert m().contar(aciertos, True)[0] == Counter({("a.sql", "mal"): 3})
    assert m().contar(aciertos, False)[0] == Counter({("a.sql", "MAL"): 1, ("a.sql", "mal"): 1, ("a.sql", "Mal"): 1})


def test_un_conteo_y_no_un_conjunto_una_cuarta_aparicion_igual_es_nueva():
    previa = regla(("src/sp/a.sql", "X", 3))
    conteo = Counter({("src/sp/a.sql", "X"): 4})
    nueva, _ = m().recalcular(previa, CORPUS, conteo, False, set(), CALIBRADA)
    assert nueva == regla(("src/sp/a.sql", "X", 3)), "la cuarta no entra sola: %r" % (nueva,)
    [grupo] = m().grupos(conteo, nueva)
    assert (grupo.fragmento, grupo.aciertos, grupo.archivos, grupo.confirmados) == ("X", 4, 1, 3), grupo


def test_cubiertos_son_los_aciertos_de_hoy_que_caben_en_las_entradas_de_la_regla_por_ruta_y_fragmento():
    previa = regla(("src/sp/a.sql", "X", 2), ("src/sp/b.sql", "X", 1))
    conteo = Counter({("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "Y"): 1, ("src/sp/c.sql", "X"): 1})
    assert m().cubiertos(conteo, previa) == 2, "la tercera X de a.sql, la Y de b.sql y la X de c.sql no caben"
    assert m().cubiertos(Counter({("src/sp/a.sql", "X"): 1, ("src/sp/b.sql", "X"): 1}), previa) == 2, "cada clave, hasta lo que hay hoy"
    assert m().cubiertos(conteo, None) == 0 and m().cubiertos(Counter(), previa) == 0, "sin línea base o sin aciertos, nada"


def test_por_grupo_suma_los_aciertos_por_ruta_y_grupo_del_fragmento_y_tambien_los_confirmados():
    conteo = Counter({("src/sp/a.sql", "X"): 2, ("src/sp/a.sql", "Y"): 1, ("src/sp/b.sql", "X"): 1})
    assert m().por_grupo(conteo) == Counter({("src/sp/a.sql", m().grupo("X")): 2, ("src/sp/a.sql", m().grupo("Y")): 1,
                                             ("src/sp/b.sql", m().grupo("X")): 1})
    assert m().por_grupo(Counter()) == Counter()
    previa = regla(("src/sp/a.sql", "X", 2), ("src/sp/b.sql", "Y", 3))
    assert m().confirmados_por_grupo(previa) == Counter({("src/sp/a.sql", m().grupo("X")): 2, ("src/sp/b.sql", m().grupo("Y")): 3})
    assert m().confirmados_por_grupo(None) == Counter(), "sin línea base, nada confirmado"


def test_solo_baja_una_entrada_que_deja_de_aparecer_se_borra_y_no_vuelve_sin_confirmarse():
    previa = regla(("src/sp/a.sql", "X", 3), ("src/sp/b.sql", "X", 2))
    bajada, salen = m().recalcular(previa, CORPUS, Counter({("src/sp/a.sql", "X"): 1}), False, set(), CALIBRADA)
    assert (bajada, salen) == (regla(("src/sp/a.sql", "X", 1)), 0), "dejar de aparecer no es un cambio de corpus: %r" % (bajada,)
    vuelta, _ = m().recalcular(bajada, CORPUS, Counter({("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "X"): 2}), False, set(), CALIBRADA)
    assert vuelta == regla(("src/sp/a.sql", "X", 1)), "lo borrado no vuelve sin confirmarse: %r" % (vuelta,)
    assert m().recalcular(vuelta, CORPUS, Counter(), False, set(), CALIBRADA)[0] is None, "sin aciertos, la regla sale de la línea base"
    otra, _ = m().recalcular(previa, CORPUS, Counter({("src/sp/c.sql", "X"): 1}), False, set(), CALIBRADA)
    assert otra is None, "un archivo nuevo con el mismo fragmento no hereda el cupo de otro"
    confirmada, _ = m().recalcular(vuelta, CORPUS, Counter({("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "X"): 2}), False, {m().grupo("X")},
                                   CALIBRADA)
    assert confirmada == regla(("src/sp/a.sql", "X", 3), ("src/sp/b.sql", "X", 2)), "confirmado otra vez, vuelve entero"


def test_de_un_grupo_confirmado_entra_solo_lo_commiteado_y_nunca_baja_lo_que_ya_estaba():
    hoy = Counter({("src/sp/a.sql", "X"): 3, ("src/sp/b.sql", "X"): 1, ("src/sp/c.sql", "Y"): 1})
    commiteado = Counter({("src/sp/a.sql", "X"): 2, ("src/sp/c.sql", "Y"): 1})
    x = {m().grupo("X")}
    assert m().recalcular(None, CORPUS, hoy, False, x, CALIBRADA, commiteado)[0] == regla(("src/sp/a.sql", "X", 2))
    assert m().recalcular(None, CORPUS, hoy, False, x, CALIBRADA, Counter())[0] is None, "sin nada commiteado, nada entra"
    previa = regla(("src/sp/a.sql", "X", 3), ("src/sp/b.sql", "X", 1))
    assert m().recalcular(previa, CORPUS, hoy, False, x, CALIBRADA, commiteado)[0] == previa, "lo aceptado antes no baja por confirmar otra vez"


def test_la_linea_base_sigue_al_ultimo_corpus_y_cuenta_lo_que_sale_porque_cambio():
    previa = regla(("src/sp/a.sql", "X", 3), ("src/otra/b.sql", "X", 1))
    conteo = Counter({("src/sp/a.sql", "X"): 3, ("src/otra/b.sql", "X"): 1})
    assert m().recalcular(previa, dict(CORPUS, repo="web"), conteo, False, set(), CALIBRADA) == (None, 2), "otro repo"
    assert m().recalcular(previa, CORPUS, conteo, True, set(), CALIBRADA) == (None, 2), "las claves se normalizaron de otra forma"
    assert m().recalcular(previa, None, conteo, False, set(), CALIBRADA) == (None, 2), "un corpus que no se puede anclar a git"
    assert m().recalcular(previa, CORPUS, conteo, False, set(), CALIBRADA) == (regla(("src/sp/a.sql", "X", 3)), 1), \
        "una carpeta más angosta deja fuera lo que no cubre"
    raiz_del_repo = dict(CORPUS, commit="1" * 40, ruta=".")
    assert m().recalcular(previa, raiz_del_repo, conteo, False, set(), "sha256:" + "d" * 64) == \
        (regla(("src/otra/b.sql", "X", 1), ("src/sp/a.sql", "X", 3), corpus=raiz_del_repo, calibrada="sha256:" + "d" * 64), 0), \
        "en el mismo repo, una carpeta que la cubre la conserva, con el corpus y la calibración de esta corrida"


def test_una_ruta_o_un_fragmento_que_no_se_pueden_guardar_quedan_fuera_y_se_cuentan():
    aciertos = [("src/x:y.sql", "MAL", "bloqueo"), ("src/a" + chr(92) + "b.sql", "MAL", "bloqueo"), ("src/caf" + chr(0xdce9) + ".sql", "MAL", "bloqueo"),
                ("src/a.sql", "ok " + chr(0xdcff), "bloqueo"), ("src/a.sql", "MAL", "bloqueo")]
    assert m().contar(aciertos, False) == (Counter({("src/a.sql", "MAL"): 1}), 0, 4)
    with temporal() as raiz:
        for mala in (regla(("src/a.sql", "ok " + chr(0xdcff), 1)), regla(("src/caf" + chr(0xdce9) + ".sql", "MAL", 1)),
                     regla(("src/x:y.sql", "MAL", 1))):
            try:
                m().serializar({"sql": {"SQL-01": mala}})
            except m().Ilegible:
                pass
            else:
                raise AssertionError("serializar acepta %r" % (mala,))
        assert not (Path(raiz) / RUTA).exists()


def test_una_ruta_con_un_caracter_de_control_no_se_guarda_y_un_archivo_que_la_trae_no_se_lee():
    controles = ("src/a" + chr(0) + ".sql", "src/a" + chr(9) + "b.sql", "src/a" + chr(10) + ".sql", "src/a" + chr(0x7f) + ".sql",
                 "src/a" + chr(0x85) + ".sql")
    assert m().contar([(ruta, "MAL", "bloqueo") for ruta in controles + ("src/a.sql",)], False) == \
        (Counter({("src/a.sql", "MAL"): 1}), 0, len(controles))
    buena = {"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {"sql": {"SQL-01": regla(("src/a.sql", "X", 1))}}}
    with temporal() as raiz:
        for ruta in controles:
            for donde, cambio in (("entrada", lambda d: d["entradas"][0].update(ruta=ruta)), ("corpus", lambda d: d["corpus"].update(ruta=ruta))):
                datos = json.loads(json.dumps(buena))
                cambio(datos["capas"]["sql"]["SQL-01"])
                poner(raiz, json.dumps(datos))
                assert m().cargar(raiz) == {}, (donde, ruta)
                try:
                    m().serializar(datos["capas"])
                except m().Ilegible:
                    pass
                else:
                    raise AssertionError("serializar acepta la ruta %r en %s" % (ruta, donde))


def test_se_confirma_por_grupo_cada_fragmento_distinto_en_todos_sus_archivos():
    conteo = Counter({("src/sp/a.sql", "X"): 2, ("src/sp/b.sql", "X"): 1, ("src/sp/a.sql", "Y"): 1})
    assert m().grupo("X") != m().grupo("Y") and len(m().grupo("X")) == 12 and m().GRUPO_RE.fullmatch(m().grupo("X"))
    nueva, _ = m().recalcular(None, CORPUS, conteo, False, {m().grupo("X")}, CALIBRADA)
    assert nueva == regla(("src/sp/a.sql", "X", 2), ("src/sp/b.sql", "X", 1)), nueva
    grupos = m().grupos(conteo, nueva)
    assert [(g.id, g.fragmento, g.aciertos, g.archivos, g.confirmados) for g in grupos] == \
        [(m().grupo("X"), "X", 3, 2, 3), (m().grupo("Y"), "Y", 1, 1, 0)], grupos
    assert m().recalcular(None, CORPUS, conteo, False, set(), CALIBRADA)[0] is None, "sin confirmar, nada entra"


def test_un_grupo_con_conteo_alto_se_marca_como_candidato_a_acotar_la_regla():
    alto = m().CONTEO_ALTO
    assert isinstance(alto, int) and alto > 1
    conteo = Counter({("a.sql", "X"): alto - 1, ("b.sql", "Y"): alto - 2, ("c.sql", "Y"): 2})
    grupos = {g.fragmento: g for g in m().grupos(conteo, None)}
    assert (grupos["Y"].aciertos, grupos["Y"].alto) == (alto, True), grupos
    assert (grupos["X"].aciertos, grupos["X"].alto) == (alto - 1, False), grupos


def test_una_clave_que_no_se_conoce_puede_ser_de_un_odd_ws_mas_nuevo_y_una_que_falta_no():
    vacio = {"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {}}
    for datos, dice, es_nueva in ((dict(vacio, otra=1), "el registro.otra no es una clave conocida (version, rutas_relativas_a, capas)", True),
                                  (dict(vacio, capas={"sql": {"SQL-01": {"nueva": 1}}}), "capas.sql.SQL-01.nueva no es una clave conocida", True),
                                  ({"version": 1, "capas": {}}, "el registro debe ser un objeto con version, rutas_relativas_a, capas", False)):
        try:
            m().validar(datos)
        except m().Ilegible as error:
            assert str(error).startswith(dice) and ("puede ser de un odd-ws más nuevo que el tuyo: actualízalo antes de tocar el archivo" in str(error)) == es_nueva, error
        else:
            raise AssertionError("acepta %r" % datos)


def test_se_lee_tolerante_ausente_roto_o_de_otra_version_es_sin_linea_base():
    buena = {"version": 1, "rutas_relativas_a": "git-toplevel", "capas": {"sql": {"SQL-01": regla(("src/a.sql", "X", 1))}}}

    def con(cambio):
        datos = json.loads(json.dumps(buena))
        cambio(datos)
        return json.dumps(datos)

    def entrada_de(datos):
        return datos["capas"]["sql"]["SQL-01"]["entradas"][0]

    with temporal() as raiz:
        assert m().leer(raiz) == {} and m().cargar(raiz) == {}, "sin el archivo, sin línea base"
        poner(raiz, json.dumps(buena))
        assert m().cargar(raiz) == buena["capas"], "control: la buena se lee"
        malas = {
            "JSON roto": "{roto",
            "no es UTF-8": b"\xff\xfe\x00{",
            "una lista": "[]",
            "otra version": con(lambda d: d.update(version=2)),
            "version true": con(lambda d: d.update(version=True)),
            "sin version": con(lambda d: d.pop("version")),
            "otro anclaje de las rutas": con(lambda d: d.update(rutas_relativas_a="repo")),
            "sin anclaje de las rutas": con(lambda d: d.pop("rutas_relativas_a")),
            "sin su calibración": con(lambda d: d["capas"]["sql"]["SQL-01"].pop("calibracion")),
            "una calibración que no es una huella": con(lambda d: d["capas"]["sql"]["SQL-01"].update(calibracion="2026-12-05")),
            "un fragmento con un sustituto suelto": con(lambda d: entrada_de(d).update(fragmento="X " + chr(0xdcff))),
            "una ruta con dos puntos": con(lambda d: entrada_de(d).update(ruta="src/x:y.sql")),
            "una clave de más": con(lambda d: d.update(extra=1)),
            "capas no es un objeto": con(lambda d: d.update(capas=[])),
            "una regla no es un objeto": con(lambda d: d["capas"]["sql"].update({"SQL-01": []})),
            "una regla sin entradas": con(lambda d: d["capas"]["sql"]["SQL-01"].pop("entradas")),
            "entradas vacías": con(lambda d: d["capas"]["sql"]["SQL-01"].update(entradas=[])),
            "ignora_mayusculas no es booleano": con(lambda d: d["capas"]["sql"]["SQL-01"].update(ignora_mayusculas="no")),
            "un corpus sin repo": con(lambda d: d["capas"]["sql"]["SQL-01"]["corpus"].update(repo=None)),
            "un commit que no es un hash": con(lambda d: d["capas"]["sql"]["SQL-01"]["corpus"].update(commit="HEAD")),
            "un conteo en 0": con(lambda d: entrada_de(d).update(conteo=0)),
            "un conteo booleano": con(lambda d: entrada_de(d).update(conteo=True)),
            "una ruta absoluta": con(lambda d: entrada_de(d).update(ruta="/src/a.sql")),
            "una ruta con unidad": con(lambda d: entrada_de(d).update(ruta="C:/src/a.sql")),
            "una ruta con ..": con(lambda d: entrada_de(d).update(ruta="src/../a.sql")),
            "un fragmento vacío": con(lambda d: entrada_de(d).update(fragmento="")),
            "un fragmento sin normalizar": con(lambda d: entrada_de(d).update(fragmento="X  Y")),
            "una entrada repetida": con(lambda d: d["capas"]["sql"]["SQL-01"]["entradas"].append(dict(entrada_de(d)))),
            "una entrada con otra clave": con(lambda d: entrada_de(d).update(linea=3)),
        }
        for que, contenido in malas.items():
            poner(raiz, contenido)
            assert m().cargar(raiz) == {}, que
            try:
                m().leer(raiz)
            except m().Ilegible:
                pass
            else:
                raise AssertionError("leer acepta %s" % que)
        os.remove(Path(raiz) / RUTA)
        (Path(raiz) / RUTA).mkdir()
        assert m().cargar(raiz) == {}, "una carpeta en su lugar"


def test_escribir_es_atomico_ordenado_y_lo_escrito_se_vuelve_a_leer():
    with temporal() as raiz:
        capas = {"sql": {"SQL-02": regla(("src/b.sql", "Y", 1)), "SQL-01": regla(("src/a.sql", "X", 2))}, "docs": {}}
        m().escribir(raiz, capas)
        crudo = (Path(raiz) / RUTA).read_bytes()
        assert not crudo.startswith(b"\xef\xbb\xbf") and b"\r\n" not in crudo and crudo.endswith(b"}\n"), crudo[:40]
        datos = json.loads(crudo.decode("utf-8"))
        assert list(datos) == ["version", "rutas_relativas_a", "capas"] and datos["version"] == 1, datos
        assert datos["rutas_relativas_a"] == "git-toplevel", "las rutas son las de git rev-parse --show-toplevel, como en el hook"
        assert list(datos["capas"]) == ["sql"] and list(datos["capas"]["sql"]) == ["SQL-01", "SQL-02"], "capas vacías fuera, ids en orden"
        assert list(datos["capas"]["sql"]["SQL-01"]) == ["calibracion", "corpus", "ignora_mayusculas", "entradas"], datos
        assert m().leer(raiz) == {"sql": {"SQL-01": capas["sql"]["SQL-01"], "SQL-02": capas["sql"]["SQL-02"]}}
        assert sorted(os.listdir(Path(raiz) / ".claude" / "registro")) == ["linea-base.json"], "sin temporales"
        try:
            m().escribir(raiz, {"sql": {"SQL-01": regla(("/abs.sql", "X", 1))}})
        except m().Ilegible:
            pass
        else:
            raise AssertionError("escribir valida lo que escribe")
        assert json.loads((Path(raiz) / RUTA).read_text(encoding="utf-8")) == datos, "lo inválido no pisa el archivo"


def acierto(linea, fragmento, id_="SQL-01", modo="bloqueo"):
    return {"id": id_, "modo": modo, "severidad": "", "linea": linea, "fragmento": fragmento, "mensaje": "m"}


def test_descontar_quita_los_confirmados_hasta_su_conteo_en_el_archivo_entero_y_uno_mas_queda():
    base = regla(("src/sp/a.sql", "SELECT MAL", 2), ("src/sp/b.sql", "SELECT MAL", 5))
    de_la_regla, en_a, ninguna = (lambda h: base if h["id"] == "SQL-01" else None), (lambda r: "src/sp/a.sql"), (lambda h: False)
    vistos = [acierto(1, "SELECT MAL"), acierto(2, "SELECT  MAL"), acierto(3, "SELECT MAL")]
    assert m().descontar(vistos, de_la_regla, en_a, None, ninguna) == [vistos[2]], "el archivo entero a la vista: dos de tres son legado"
    tres = lambda id_: [acierto(1, "SELECT MAL"), acierto(2, "SELECT\tMAL"), acierto(3, "SELECT MAL")]
    assert m().descontar([vistos[2]], de_la_regla, en_a, tres, ninguna) == [vistos[2]], "uno más de los confirmados, aunque el legado no se vea"
    dos = lambda id_: [acierto(1, "SELECT MAL"), acierto(2, "SELECT  MAL")]
    assert m().descontar([vistos[1]], de_la_regla, en_a, dos, ninguna) == [], "solo cambió el espacio"
    otros = [acierto(4, "SELECT PEOR"), acierto(5, "SELECT MAL", modo="aviso"), acierto(6, "SELECT MAL", id_="SQL-09"),
             acierto(7, None), acierto(8, " ")]
    assert m().descontar(otros, de_la_regla, en_a, lambda id_: [acierto(1, "SELECT MAL")], ninguna) == otros
    assert m().descontar([vistos[1]], de_la_regla, en_a, lambda id_: None, ninguna) == [vistos[1]], "sin poder contar, no hay cupo"
    assert m().descontar([vistos[1]], de_la_regla, lambda r: None, None, ninguna) == [vistos[1]], "sin su ruta en el corpus, no hay cupo"
    nuevo, editado = acierto(1, "SELECT MAL"), acierto(9, "SELECT  MAL")
    assert m().descontar([nuevo, editado], de_la_regla, en_a, tres, lambda h: h is editado) == [nuevo], \
        "el cupo lo gasta primero el acierto de una línea modificada"


def test_el_cupo_no_pasa_de_lo_que_hay_en_head_y_solo_se_pregunta_si_se_va_a_descontar_algo():
    base = regla(("src/sp/a.sql", "SELECT MAL", 2))
    de_la_regla, en_a, no = (lambda h: base), (lambda r: "src/sp/a.sql"), (lambda h: False)
    preguntas = []

    def en_head(cuantos):
        def contar(id_, regla_):
            preguntas.append((id_, regla_ is base))
            return None if cuantos is None else [acierto(n, "SELECT  MAL") for n in range(cuantos)] + [acierto(9, "SELECT PEOR")]
        return contar

    vistos = [acierto(1, "SELECT MAL"), acierto(2, "SELECT MAL")]
    for cuantos, quedan in ((0, vistos), (1, vistos[1:]), (2, []), (7, []), (None, [])):
        assert m().descontar(vistos, de_la_regla, en_a, None, no, en_head(cuantos)) == quedan, cuantos
    assert preguntas == [("SQL-01", True)] * 5, preguntas
    tres = lambda id_: [acierto(n, "SELECT MAL") for n in (1, 2, 3)]
    assert m().descontar([acierto(3, "SELECT MAL")], de_la_regla, en_a, tres, no, en_head(2)) == [acierto(3, "SELECT MAL")]
    assert len(preguntas) == 5, "ya no quedaba cupo: no pregunta"

    def con_uno_a_la_vista(hoy, foto, cuantos):
        return m().exceso_del_turno(vistos[:1], de_la_regla, en_a, lambda id_: vistos[:hoy], lambda id_: vistos[:foto], lambda h: True, no,
                                    en_head(cuantos))

    assert con_uno_a_la_vista(1, 0, 0) == ([], vistos[:1]), "el turno lo volvió a poner y HEAD ya no lo tiene"
    assert con_uno_a_la_vista(1, 0, 1) == ([], []) and con_uno_a_la_vista(1, 0, None) == ([], [])
    antes = len(preguntas)
    assert con_uno_a_la_vista(1, 1, 0) == ([], []) and len(preguntas) == antes, "la foto ya lo tenía: no pregunta"


def test_descontar_pliega_las_mayusculas_solo_si_la_linea_base_de_la_regla_lo_pide():
    def quedan(base, fragmento):
        return m().descontar([acierto(1, fragmento)], lambda h: base, lambda r: "src/sp/a.sql", None, lambda h: False)
    assert quedan(regla(("src/sp/a.sql", "x ojo", 1), ignora=True), "X  Ojo") == [], "la regla pide ignorar las mayúsculas"
    assert quedan(regla(("src/sp/a.sql", "x OJO", 1)), "x  OJO") == [], "los espacios se normalizan siempre"
    assert quedan(regla(("src/sp/a.sql", "x OJO", 1)), "x ojo") == [acierto(1, "x ojo")], "sin pedirlo, otra mayúscula es otro fragmento"


def test_exceso_del_turno_compara_el_conteo_de_hoy_con_el_de_la_foto_y_nombra_las_copias_del_turno():
    base = regla(("src/sp/a.sql", "SELECT MAL", 2))
    de_la_regla, en_a, ninguna = (lambda h: base if h["id"] == "SQL-01" else None), (lambda r: "src/sp/a.sql"), (lambda h: False)
    hoy = [acierto(1, "SELECT MAL"), acierto(4, "SELECT  MAL"), acierto(8, "SELECT MAL")]
    visto, otro = acierto(8, "SELECT MAL"), acierto(9, "SELECT PEOR")

    def exceso(previos, ahora=hoy, ruta=en_a):
        return m().exceso_del_turno([visto, otro], de_la_regla, ruta, lambda id_: ahora, lambda id_: previos, lambda h: h["linea"] == 4,
                                    ninguna)

    assert exceso(hoy[:2]) == ([otro], [hoy[1]]), "de 2 a 3 con cupo 2: sobra la copia del turno, aunque la vista contra HEAD sea otra"
    assert exceso(hoy[:1]) == ([otro], [hoy[1]]), "de 1 a 3 con cupo 2: sobra una"
    assert exceso(hoy) == ([otro], []), "la foto ya tenía 3: el turno no subió el conteo"
    assert exceso(hoy[:1], ahora=hoy[:2]) == ([otro], []), "el turno lo subió, pero dentro del cupo"
    assert exceso(None) == ([visto, otro], []) and exceso(hoy[:2], ahora=None) == ([visto, otro], []), "sin poder contar, no hay cupo"
    assert exceso(hoy[:2], ruta=lambda r: None) == ([visto, otro], []), "sin su ruta en el corpus, no hay cupo"
    agregadas = [acierto(1, "SELECT MAL"), acierto(3, "SELECT MAL"), acierto(5, "SELECT MAL"), acierto(7, "SELECT MAL")]
    resto, sobran = m().exceso_del_turno([visto], de_la_regla, en_a, lambda id_: agregadas, lambda id_: agregadas[:2],
                                         lambda h: h["linea"] in (3, 5, 7), lambda h: h["linea"] == 7)
    assert (resto, sobran) == ([], agregadas[1:3]), "sobran dos: primero las agregadas, después la de una línea modificada"


def test_renombres_lee_la_salida_de_git_diff_con_z():
    crudo = b"R100\0src/sp/a.sql\0src/sp/b.sql\0R087\0src/x.sql\0src/y \xc3\xb1.sql\0"
    assert m().renombres(crudo) == {"src/sp/b.sql": "src/sp/a.sql", "src/y ñ.sql": "src/x.sql"}, m().renombres(crudo)
    assert m().renombres(b"") == {} and m().renombres(b"M\0src/a.sql\0D\0src/b.sql\0") == {}
    assert m().renombres(b"C100\0src/a.sql\0src/c.sql\0R100\0src/b.sql\0src/d.sql\0") == {"src/d.sql": "src/b.sql"}, "una copia no es un renombre"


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
