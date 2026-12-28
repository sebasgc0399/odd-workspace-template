import contextlib
import importlib
import os
import sys
import tempfile
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
NT = os.name == "nt"
MACOS = sys.platform == "darwin"
SOLO_EN_MACOS = "      (macOS es el único que guarda una ruta y acepta otras: prueba omitida)"


def m():
    return importlib.import_module("odd_ws.rutas")


def entorno(**valores):
    return lambda nombre: valores.get(nombre)


def test_un_programa_sale_del_path_y_nunca_de_la_carpeta_actual():
    propio, ajeno = (".exe", ".cmd") if NT else ("", "")
    with tempfile.TemporaryDirectory() as base:
        path, repo = Path(base, "bin"), Path(base, "repo")
        for carpeta, sufijo in ((path, propio), (repo, ajeno), (repo, propio)):
            carpeta.mkdir(exist_ok=True)
            (carpeta / ("mi-programa" + sufijo)).write_bytes(b"")
            (carpeta / ("mi-programa" + sufijo)).chmod(0o755)
        (repo / ("solo-aqui" + propio)).write_bytes(b"")
        previo, donde = os.environ["PATH"], os.getcwd()
        os.environ["PATH"] = os.pathsep.join([".", "", '"%s"' % path if NT else str(path)]) if NT else str(path)
        os.chdir(repo)
        try:
            hallado = m().programa("mi-programa")
            assert hallado is not None and os.path.samefile(os.path.dirname(hallado), path), hallado
            assert m().programa("mi-programa" + propio) is not None and m().programa("solo-aqui") is None
        finally:
            os.chdir(donde)
            os.environ["PATH"] = previo


def test_una_relativa_necesita_un_cwd_y_nunca_cae_en_el_del_proceso():
    assert m().ubicar("x/y.sql", None) is None
    assert m().ubicar("x/../y.sql", "C:/base") == m().caso("C:/base/y.sql")
    assert m().ubicar("x", "relativa") is None


def test_las_formas_relativas_a_la_unidad_no_se_resuelven():
    for ruta in ("C:", "C:x.sql", "C:/../x.sql"):
        assert m().ubicar(ruta, "D:/base") is None, ruta
    assert m().ubicar("C:/", None) == m().caso("C:/")


def test_git_bash_y_la_barra_sola_toman_la_unidad():
    plataforma = m().PLATAFORMA
    try:
        for sistema, esperada in (("win32", "u:/ana/app"), ("linux", "/u/ana/app"), ("darwin", "/u/ana/app")):
            m().PLATAFORMA = sistema
            assert m().normalizar("/u/ana/app") == esperada, "fuera de Windows, /u es una carpeta"
    finally:
        m().PLATAFORMA = plataforma
    if NT:
        assert m().ubicar("/c/repos/db", None) == "c:/repos/db"
        assert m().ubicar("/repos/db", "D:/x") == "d:/repos/db"
        assert m().ubicar("\\repos\\db", None) is None
        assert m().ubicar("//servidor/recurso", None) == "//servidor/recurso"


def test_una_red_es_propia_si_ya_se_trabaja_en_ese_servidor():
    if not NT:
        assert not m().en_la_red("//srv/c/x") and not m().en_una_red_ajena("//srv/c/x"), "fuera de Windows, // es una carpeta"
        return
    for ruta in ("//Srv/c/x", "\\\\?\\UNC\\srv\\c", "\\??\\UNC\\srv\\c", "\\\\.\\GLOBALROOT\\Device\\Mup\\srv\\c"):
        m().son_propias("C:/x", None)
        assert m().en_una_red_ajena(ruta), ruta
        m().son_propias("C:/x", "\\\\SRV\\otra", None)
        assert m().en_la_red(ruta) and not m().en_una_red_ajena(ruta), ruta
        assert m().en_una_red_ajena("//srv2/c")
    m().son_propias()
    for ruta in ("C:/x", "\\\\?\\C:\\x", "//./c:/x", "\\??\\C:\\x", "/x", "x//y"):
        assert not m().en_la_red(ruta), ruta


def test_el_prefijo_de_ruta_larga_se_quita_solo_delante_de_una_unidad():
    if not NT:
        assert m().sin_prefijo_largo("//?/c:/x") == "//?/c:/x", "fuera de Windows, //? es una carpeta"
        return
    for ruta, esperada in (("\\\\?\\C:\\x\\y.ts", "C:\\x\\y.ts"), ("//?/c:/x", "c:/x"), ("\\\\.\\D:\\", "D:\\"), ("\\??\\C:\\x", "C:\\x"), ("//c:/x", "c:/x"),
                           ("C:/x", "C:/x"), ("\\\\?\\UNC\\srv\\c", "\\\\?\\UNC\\srv\\c"), ("//srv/c:/x", "//srv/c:/x"), ("a//?/c:/x", "a//?/c:/x")):
        assert m().sin_prefijo_largo(ruta) == esperada, ruta


def test_expande_variables_del_entorno_y_pwd_del_cwd():
    variable = entorno(BASE="C:/repos", PWD="C:/del/entorno")
    assert m().expandir("$BASE/db", "C:/cwd", variable) == ("C:/repos/db", None)
    assert m().expandir("${BASE}/db", None, variable) == ("C:/repos/db", None)
    assert m().expandir("%BASE%/db", None, variable) == ("C:/repos/db", None)
    assert m().expandir("$PWD/x", "C:/cwd", variable) == ("C:/cwd/x", None)
    assert m().expandir("$env:PWD/x", "C:/cwd", variable) == ("C:/del/entorno/x", None)


def test_una_variable_desconocida_corta_en_la_ultima_carpeta_conocida():
    variable = entorno(BASE="C:/repos")
    assert m().expandir("$BASE/sub/$NO/x", None, variable) == (None, "C:/repos/sub/")
    assert m().expandir("$NO/x", None, variable) == (None, None)


def test_la_tilde_usa_home_o_userprofile():
    assert m().expandir("~/x", None, entorno(HOME="C:/Users/ana")) == ("C:/Users/ana/x", None)
    assert m().expandir("~/x", None, entorno(USERPROFILE="C:/Users/ana")) == ("C:/Users/ana/x", None)
    assert m().expandir("~beto/x", None, entorno(HOME="C:/Users/ana")) == (None, None)
    assert m().expandir("~/x", None, entorno()) == (None, None)


def test_resolver_expande_y_ubica():
    assert m().resolver(" $BASE/db/../web ", "C:/x", entorno(BASE="C:/repos")) == m().caso("C:/repos/web")
    assert m().resolver("$NO/db", "C:/x", entorno()) is None


def test_el_corte_por_comodin_deja_la_carpeta_anterior():
    assert m().antes_del_comodin("C:/repos/d*/x") == "C:/repos/"
    assert m().antes_del_comodin("C:/repos/{db,web}") == "C:/repos/"
    assert m().antes_del_comodin("*.sql") == ""
    assert m().antes_del_comodin("C:/repos/c++/x") is None
    assert m().antes_del_comodin("C:/repos/c++") == "C:/repos/"
    assert m().antes_del_comodin("C:/repos/db") is None


@contextlib.contextmanager
def plataforma(nombre):
    previa = m().PLATAFORMA
    m().PLATAFORMA = nombre
    try:
        yield
    finally:
        m().PLATAFORMA = previa


def test_en_macos_plegar_ignora_las_mayusculas_y_la_forma_unicode_como_apfs():
    nfd = "/Users/Ana/A\u0303n\u0303o"
    with plataforma("darwin"):
        assert m().plegar("/USERS/ana/ÃÑO") == m().plegar(nfd) == "/users/ana/ãño", m().plegar(nfd)


def test_en_windows_y_en_linux_plegar_deja_la_ruta_como_esta():
    for nombre in ("win32", "linux"):
        with plataforma(nombre):
            assert m().plegar("/Users/Ana/A\u0303n\u0303o") == "/Users/Ana/A\u0303n\u0303o", nombre


def test_en_posix_ubicar_deja_los_dos_puntos_para_que_los_resuelva_realpath():
    for nombre in ("linux", "darwin"):
        with plataforma(nombre):
            assert m().ubicar("l/../x", "/home/u/mi_repo") == m().caso("/home/u/mi_repo/l/../x"), nombre
            assert m().ubicar("./l//..", "/home/u/mi_repo") == m().caso("/home/u/mi_repo/./l//.."), nombre
            assert m().resolver(" $SUB/../x ", "/home/u/mi_repo", entorno(SUB="l")) == m().caso("/home/u/mi_repo/l/../x"), nombre
            if not NT:
                assert m().ubicar("/tmp/l/..", None) == "/tmp/l/..", nombre
                assert m().ubicar("/../x", None) == "/../x", nombre


def test_en_posix_una_ruta_sin_dos_puntos_se_normaliza_como_antes():
    for nombre in ("linux", "darwin"):
        with plataforma(nombre):
            assert m().ubicar("a//./b/", "/home/u/mi_repo") == m().caso("/home/u/mi_repo/a/b"), nombre
            assert m().ubicar("a..b/./x", "/home/u/mi_repo") == m().caso("/home/u/mi_repo/a..b/x"), nombre
            assert m().ubicar("x/../y.sql", "C:/Proyecto") == m().caso("C:/Proyecto/y.sql"), nombre
            assert m().ubicar("C:/../x.sql", "D:/base") is None, nombre


def test_la_lectura_logica_de_un_cd_quita_los_dos_puntos_como_texto_en_todas_las_plataformas():
    for nombre in ("linux", "darwin", "win32"):
        with plataforma(nombre):
            assert m().ubicar("l/..", "/home/u/ws", logica=True) == m().caso("/home/u/ws"), nombre
            assert m().ubicar("./l//../x", "/home/u/ws", logica=True) == m().caso("/home/u/ws/x"), nombre
            assert m().resolver(" $SUB/.. ", "/home/u/ws", entorno(SUB="lnk"), logica=True) == m().caso("/home/u/ws"), nombre
            assert m().ubicar("x/../y", "C:/Proyecto", logica=True) == m().caso("C:/Proyecto/y"), nombre
            assert m().ubicar("C:/../x", "D:/base", logica=True) is None, nombre
            assert m().ubicar("l/..", None, logica=True) is None, nombre


def test_en_windows_los_dos_puntos_se_colapsan_como_texto():
    with plataforma("win32"):
        assert m().ubicar("l/../x", "C:/Proyecto") == m().caso("C:/Proyecto/x")
        assert m().ubicar("l/..", "C:/Proyecto") == m().caso("C:/Proyecto")
        assert m().ubicar("l/../x", "/home/u/mi_repo") == m().caso("/home/u/mi_repo/x")


def test_la_plataforma_por_defecto_es_la_del_proceso():
    assert m().PLATAFORMA == sys.platform


@contextlib.contextmanager
def repo_en_macos():
    with tempfile.TemporaryDirectory(prefix="odd-ws-rutas-", dir="/tmp") as base:
        repo = os.path.join("/private" + base, unicodedata.normalize("NFD", "Códigos"), "tienda")
        os.makedirs(os.path.join(repo, "src"))
        archivo = os.path.join(repo, "src", "x.py")
        Path(archivo).write_bytes(b"")
        yield repo, archivo


def test_en_macos_la_ruta_real_es_la_que_guarda_el_disco():
    if not MACOS:
        print(SOLO_EN_MACOS)
        return
    with repo_en_macos() as (repo, archivo):
        en_mayusculas = os.path.join(os.path.dirname(repo), "TIENDA")
        formas = {"igual": archivo, "otro archivo": repo + "/src/X.PY", "otra subcarpeta": repo + "/SRC/x.py", "otro repo": en_mayusculas + "/src/x.py",
                  "tildes juntas": unicodedata.normalize("NFC", archivo), "por /tmp": archivo[len("/private"):]}
        for nombre, forma in formas.items():
            assert nombre == "igual" or forma != archivo, nombre
            assert m().real(forma) == archivo, (nombre, ascii(m().real(forma)))
            for carpeta in (repo, en_mayusculas, unicodedata.normalize("NFC", repo), repo[len("/private"):]):
                assert m().relativa(forma, carpeta) == "src/x.py", (nombre, ascii(carpeta))
        assert m().real(en_mayusculas + "/SRC/nuevo.py") == repo + "/src/nuevo.py", "de lo que no existe, corrige la carpeta"


def test_en_macos_un_enlace_se_sigue_y_lo_que_no_es_archivo_ni_carpeta_no_se_abre():
    if not MACOS:
        print(SOLO_EN_MACOS)
        return
    with repo_en_macos() as (repo, archivo):
        blando, duro, tubo = (os.path.join(repo, nombre) for nombre in ("blando.py", "duro.py", "tubo"))
        os.symlink(archivo, blando)
        assert m().real(blando) == archivo
        os.link(archivo, duro)
        assert (m().real(duro), m().real(archivo)) == (duro, archivo), "con dos nombres, vale el que se pidió"
        os.mkfifo(tubo)
        assert m().en_el_disco(tubo) is None and m().real(tubo) == tubo


def test_en_macos_la_relativa_va_con_las_tildes_juntas_como_la_da_git():
    with plataforma("darwin"):
        assert m().como_git(unicodedata.normalize("NFD", "src/José.py")) == "src/José.py"
    for nombre in ("win32", "linux"):
        with plataforma(nombre):
            partida = unicodedata.normalize("NFD", "src/José.py")
            assert m().como_git(partida.replace("/", "\\")) == partida, nombre


def test_fuera_de_macos_o_si_el_sistema_no_contesta_la_ruta_real_es_la_de_realpath():
    ruta = os.path.join(os.path.dirname(__file__), "..", "odd_ws", "rutas.py")
    for nombre in ("win32", "linux") if MACOS else ("win32", "linux", "darwin"):
        with plataforma(nombre):
            assert m().en_el_disco(ruta) is None, nombre
            for pedida in (ruta, ruta + ".no-existe"):
                assert m().real(pedida) == os.path.realpath(pedida), (nombre, pedida)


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
