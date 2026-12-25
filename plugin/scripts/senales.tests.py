import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
_RUTA = AQUI / "senales.py"
_REGLAS = AQUI / "reglas.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
MATRIZ_MD = AQUI.parent / "skills" / "cerrar" / "references" / "matriz.md"
MARCADOR_RE = re.compile(r"<[^<>]+>")
OPCION_RE = re.compile(r"--[a-z][a-z-]*")

from odd_ws import casa_de_pruebas  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("senales", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


M = _cargar() if _RUTA.exists() else None

CAPAS = {"sql": {"extensions": [".sql"]}, "docs": {"extensions": [".md"]}}
FILTRO = r"activo\s*=\s*1"
CORPUS = {
    ".gitignore": "db/vistas/gen/\n",
    "db/reportes/r_mensual.sql": "CREATE VIEW r_mensual AS\nSELECT * FROM ventas WHERE activo = 1\n",
    "db/sp/listar.sql": "CREATE PROCEDURE listar AS\nSELECT * FROM clientes\n",
    "db/sp/v_resumen.sql": "CREATE PROCEDURE v_resumen AS\nSELECT * FROM ventas WHERE activo = 1\n",
    "db/vistas/v_auditoria.sql": "CREATE VIEW v_auditoria AS\nSELECT * FROM log\n",
    "db/vistas/v_clientes.sql": "﻿CREATE VIEW v_clientes AS\r\nSELECT * FROM clientes WHERE activo = 1\r\n",
    "db/vistas/v_ventas.sql": "CREATE VIEW v_ventas AS\nSELECT * FROM ventas WHERE activo=1\n",
    "db/vistas/notas.md": "Toda vista filtra con WHERE activo = 1\n",
}
IGNORADO = {"db/vistas/gen/v_generada.sql": "CREATE VIEW v_generada AS\nSELECT * FROM t\n"}
FUERA_POR_GIT = "1 archivos quedan fuera del corpus porque un .gitignore los ignora"
FUERA_POR_ENLACE = "1 archivos quedan fuera del corpus porque son un enlace o están dentro de uno"
SIN_ALCANCE = "sin archivos en su alcance: el corpus no prueba nada, así que esta señal no basta para graduar la regla"
MODULO_QUE_MARCA_TODO = '''import collections

Regla = collections.namedtuple("Regla", "id")
REGLAS = [Regla("SQL-01")]


def verificar(ctx):
    return [{"id": "SQL-01", "modo": "aviso", "severidad": "", "linea": 1, "fragmento": None, "mensaje": "m"}]
'''


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(os.path.realpath(tempfile.mkdtemp(prefix="senales-test-")))
    try:
        (raiz / "gitconfig-global").write_bytes(b"")
        (raiz / "gitconfig-system").write_bytes(b"")
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def _config_aislada(raiz):
    return {"GIT_CONFIG_GLOBAL": str(raiz / "gitconfig-global"), "GIT_CONFIG_SYSTEM": str(raiz / "gitconfig-system"),
            "GIT_CONFIG_NOSYSTEM": "1"}


def git(raiz, cwd, *args):
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    entorno.update(_config_aislada(raiz))
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=entorno)
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


def escribir(carpeta, archivos):
    for rel, texto in archivos.items():
        p = Path(carpeta) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(texto.encode("utf-8") if isinstance(texto, str) else texto)


def instancia(raiz, capas=None, modulo=None):
    archivos = {"workspace.config.json": json.dumps({"schema_version": 1, "repos": {}, "layers": capas or CAPAS})}
    if modulo is not None:
        archivos[".claude/reglas/verificar_sql.py"] = modulo
    escribir(raiz, archivos)
    casa_de_pruebas.aceptar(raiz)


def enlazar(raiz, repo):
    try:
        os.symlink("v_auditoria.sql", str(repo / "db" / "vistas" / "enlace.sql"))
        return
    except (OSError, NotImplementedError):
        pass
    assert os.name == "nt", "en este sistema no se puede crear ningún enlace: la prueba no mide nada"
    escribir(raiz, {"afuera/e.sql": "CREATE VIEW e AS\nSELECT * FROM t WHERE activo = 1\n"})
    subprocess.run(["cmd", "/c", "mklink", "/J", str(repo / "db" / "vistas" / "junta"), str(raiz / "afuera")],
                   capture_output=True, check=True)


@contextlib.contextmanager
def repo_de_vistas(modulo=None):
    with temporal() as raiz:
        instancia(raiz, modulo=modulo)
        repo = raiz / "app"
        repo.mkdir()
        git(raiz, repo, "init", "-q")
        escribir(repo, CORPUS)
        git(raiz, repo, "add", "-A")
        git(raiz, repo, "commit", "-q", "-m", "base")
        escribir(repo, IGNORADO)
        enlazar(raiz, repo)
        yield raiz, repo


def correr(raiz, *argv, entorno=None, cwd=None, ruta=_RUTA):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONPATH", "CLAUDE_PROJECT_DIR")}
    env.update(_config_aislada(raiz))
    env["PYTHONIOENCODING"] = "cp1252"
    env.update(entorno or {})
    r = subprocess.run([sys.executable, str(ruta), *argv], capture_output=True, env=env, cwd=str(cwd or raiz))
    return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")


def contar(raiz, repo, *senal):
    return correr(raiz, "sql", str(repo / "db"), "--raiz", str(raiz), *senal)


# ---------------------------------------------------------------- las tres señales

def test_una_carpeta_cuenta_los_archivos_de_su_alcance_los_que_cumplen_y_los_que_no_con_un_caso_positivo():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--carpeta", "vistas", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == [FUERA_POR_GIT, FUERA_POR_ENLACE,
                                    "señal carpeta vistas/: 3 de 6 archivos de la capa sql",
                                    "premisa exige «%s»: cumplen 2, no cumplen 1 (por ejemplo, vistas/v_auditoria.sql)" % FILTRO,
                                    "caso positivo: vistas/v_clientes.sql"], out


def test_una_carpeta_vale_en_cualquier_nivel_y_con_la_barra_final_o_la_ruta_de_varias_carpetas():
    with repo_de_vistas() as (raiz, repo):
        for carpeta, esperada in (("vistas/", "vistas/"), ("./vistas", "vistas/"), ("db/vistas", "db/vistas/")):
            codigo, out, err = correr(raiz, "sql", str(repo), "--raiz", str(raiz), "--carpeta", carpeta, "--exige", FILTRO)
            assert (codigo, err) == (0, ""), (carpeta, codigo, out, err)
            assert out.splitlines()[2:] == ["señal carpeta %s: 3 de 6 archivos de la capa sql" % esperada,
                                            "premisa exige «%s»: cumplen 2, no cumplen 1 (por ejemplo, db/vistas/v_auditoria.sql)" % FILTRO,
                                            "caso positivo: db/vistas/v_clientes.sql"], (carpeta, out)
        codigo, out, _ = correr(raiz, "sql", str(repo), "--raiz", str(raiz), "--carpeta", "istas", "--exige", FILTRO)
        assert codigo == 1 and "señal carpeta istas/: 0 de 6 archivos de la capa sql" in out.splitlines(), \
            "una carpeta es un nombre entero, no un pedazo: %r" % out


def test_un_prefijo_del_nombre_cuenta_los_archivos_que_empiezan_con_el_en_cualquier_carpeta():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--prefijo", "v_", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[2:] == ["señal prefijo v_: 4 de 6 archivos de la capa sql",
                                        "premisa exige «%s»: cumplen 3, no cumplen 1 (por ejemplo, vistas/v_auditoria.sql)" % FILTRO,
                                        "caso positivo: sp/v_resumen.sql"], out


def test_un_patron_del_contenido_cuenta_los_archivos_donde_aparece_y_vale_por_linea():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--patron", r"^CREATE\s+VIEW", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[2:] == [r"señal patrón «^CREATE\s+VIEW»: 4 de 6 archivos de la capa sql",
                                        "premisa exige «%s»: cumplen 3, no cumplen 1 (por ejemplo, vistas/v_auditoria.sql)" % FILTRO,
                                        "caso positivo: reportes/r_mensual.sql"], out


def test_prohibe_cumple_quien_no_tiene_el_patron_y_su_caso_positivo_puede_estar_fuera_del_alcance():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--carpeta", "vistas", "--prohibe", "PROCEDURE")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[2:] == ["señal carpeta vistas/: 3 de 6 archivos de la capa sql",
                                        "premisa prohíbe «PROCEDURE»: cumplen 3, no cumplen 0",
                                        "caso positivo, fuera de su alcance: sp/listar.sql"], out
        codigo, out, err = contar(raiz, repo, "--carpeta", "vistas", "--prohibe", "FROM log")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[3:] == ["premisa prohíbe «FROM log»: cumplen 2, no cumplen 1 (por ejemplo, vistas/v_auditoria.sql)",
                                        "caso positivo: vistas/v_auditoria.sql"], out


# ---------------------------------------------------------------- cuándo el conteo no prueba nada

def test_una_senal_sin_archivos_en_su_alcance_sale_con_1_y_dice_que_el_corpus_no_prueba_nada():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--carpeta", "informes", "--exige", FILTRO)
        assert (codigo, err) == (1, ""), (codigo, out, err)
        assert out.splitlines()[2:] == ["señal carpeta informes/: 0 de 6 archivos de la capa sql", SIN_ALCANCE], out


def test_una_carpeta_que_solo_tiene_lo_ignorado_o_un_enlace_tampoco_tiene_archivos_en_su_alcance():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--carpeta", "gen", "--exige", FILTRO)
        assert (codigo, err) == (1, ""), (codigo, out, err)
        assert out.splitlines()[2:] == ["señal carpeta gen/: 0 de 6 archivos de la capa sql", SIN_ALCANCE], out
        codigo, out, err = contar(raiz, repo, "--prefijo", "enlace", "--exige", FILTRO)
        assert (codigo, err) == (1, "") and out.splitlines()[2:] == ["señal prefijo enlace: 0 de 6 archivos de la capa sql",
                                                                      SIN_ALCANCE], (codigo, out, err)


def test_una_premisa_que_no_aparece_en_ningun_archivo_sale_con_1_sin_caso_positivo():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = contar(raiz, repo, "--carpeta", "vistas", "--exige", r"activo\s*=\s*0")
        assert (codigo, err) == (1, ""), (codigo, out, err)
        assert out.splitlines()[2:] == [
            "señal carpeta vistas/: 3 de 6 archivos de la capa sql",
            r"premisa exige «activo\s*=\s*0»: cumplen 0, no cumplen 3 (por ejemplo, vistas/v_auditoria.sql)",
            r"sin caso positivo: «activo\s*=\s*0» no aparece en ningún archivo de la capa del corpus, así que este conteo no "
            "prueba nada: revisa el patrón"], out


def test_lo_que_no_es_de_la_capa_no_cuenta_aunque_cumpla():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = correr(raiz, "docs", str(repo / "db"), "--raiz", str(raiz), "--carpeta", "vistas", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == ["señal carpeta vistas/: 1 de 1 archivos de la capa docs",
                                    "premisa exige «%s»: cumplen 1, no cumplen 0" % FILTRO,
                                    "caso positivo: vistas/notas.md"], out


# ---------------------------------------------------------------- el mismo corpus que la calibración

def test_el_corpus_y_la_ruta_del_caso_positivo_son_los_que_ve_la_calibracion():
    with repo_de_vistas(modulo=MODULO_QUE_MARCA_TODO) as (raiz, repo):
        codigo, calibrada, err = correr(raiz, "--calibrar", "sql", str(repo / "db"), "--raiz", str(raiz), "--detalle", ruta=_REGLAS)
        assert (codigo, err) == (0, ""), (codigo, calibrada, err)
        lineas = calibrada.splitlines()
        assert lineas[:3] == [FUERA_POR_GIT, FUERA_POR_ENLACE, "SQL-01: 6 aciertos en 6 de 6 archivos"], calibrada
        vistas = sorted(l.strip() for l in lineas[3:])
        codigo, out, err = contar(raiz, repo, "--carpeta", "vistas", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines()[:2] == lineas[:2], "los mismos archivos quedan fuera: %r" % out
        assert "señal carpeta vistas/: 3 de 6 archivos de la capa sql" in out.splitlines(), out
        positivo = out.splitlines()[-1].split(": ", 1)[1]
        assert positivo + ":1" in vistas, "la ruta del caso positivo es la relativa que la regla ve: %r en %r" % (positivo, vistas)


def test_fuera_de_git_cuenta_todo_y_lo_ignorado_queda_adentro_como_en_la_calibracion():
    with temporal() as raiz:
        instancia(raiz)
        escribir(raiz, {"db/.gitignore": "gen/\n", "db/vistas/a.sql": "WHERE activo = 1\n", "db/vistas/gen/b.sql": "SELECT 1\n"})
        codigo, out, err = correr(raiz, "sql", str(raiz / "db"), "--raiz", str(raiz), "--carpeta", "vistas", "--exige", FILTRO)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.splitlines() == ["señal carpeta vistas/: 2 de 2 archivos de la capa sql",
                                    "premisa exige «%s»: cumplen 1, no cumplen 1 (por ejemplo, vistas/gen/b.sql)" % FILTRO,
                                    "caso positivo: vistas/a.sql"], out


def test_no_escribe_nada_en_el_repo_ni_en_la_instancia():
    with repo_de_vistas() as (raiz, repo):
        antes = git(raiz, repo, "status", "--porcelain", "--ignored")
        instancia_antes = sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if "app" not in p.relative_to(raiz).parts)
        assert contar(raiz, repo, "--carpeta", "vistas", "--exige", FILTRO)[0] == 0
        assert git(raiz, repo, "status", "--porcelain", "--ignored") == antes
        assert sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if "app" not in p.relative_to(raiz).parts) == instancia_antes


# ---------------------------------------------------------------- errores de uso y de entorno

def test_errores_de_uso_y_de_entorno_salen_con_2_sin_nada_en_stdout():
    with repo_de_vistas() as (raiz, repo):
        corpus = str(repo / "db")
        casos = [
            (("sql", corpus, "--exige", FILTRO), "--carpeta"),
            (("sql", corpus, "--carpeta", "vistas", "--prefijo", "v_", "--exige", FILTRO), "not allowed"),
            (("sql", corpus, "--carpeta", "vistas"), "--exige"),
            (("sql", corpus, "--carpeta", "vistas", "--exige", "a", "--prohibe", "b"), "not allowed"),
            (("sql", corpus, "--carpeta", "vistas", "--exige", "("), "--exige no es una expresión regular válida"),
            (("sql", corpus, "--patron", "[", "--exige", FILTRO), "--patron no es una expresión regular válida"),
            (("sql", corpus, "--carpeta", "../vistas", "--exige", FILTRO), "--carpeta"),
            (("sql", corpus, "--carpeta", str(repo / "db" / "vistas"), "--exige", FILTRO), "--carpeta"),
            (("sql", corpus, "--carpeta", "/", "--exige", FILTRO), "--carpeta"),
            (("sql", corpus, "--prefijo", "vistas/v_", "--exige", FILTRO), "--prefijo"),
            (("sql", corpus, "--prefijo", "", "--exige", FILTRO), "--prefijo"),
            (("ts", corpus, "--carpeta", "vistas", "--exige", FILTRO), "la capa ts no esta declarada"),
            (("sql", str(repo / "db" / "no-existe"), "--carpeta", "vistas", "--exige", FILTRO), "no es una carpeta"),
        ]
        for argv, motivo in casos:
            codigo, out, err = correr(raiz, *argv, "--raiz", str(raiz))
            assert (codigo, out) == (2, "") and motivo in err and "Traceback" not in err, (argv, codigo, out, err)
        with temporal() as vacia:
            codigo, out, err = correr(raiz, "sql", corpus, "--carpeta", "vistas", "--exige", FILTRO, "--raiz", str(vacia))
            assert (codigo, out) == (2, "") and "no hay workspace.config.json en" in err, (codigo, out, err)
            codigo, out, err = correr(raiz, "sql", corpus, "--carpeta", "vistas", "--exige", FILTRO, cwd=vacia)
            assert (codigo, out) == (2, "") and "(pasa --raiz)" in err, (codigo, out, err)


def test_sin_raiz_usa_la_instancia_de_la_sesion():
    with repo_de_vistas() as (raiz, repo):
        codigo, out, err = correr(raiz, "sql", str(repo / "db"), "--carpeta", "vistas", "--exige", FILTRO,
                                  entorno={"CLAUDE_PROJECT_DIR": str(repo / "db")}, cwd=repo)
        assert (codigo, err) == (0, "") and "señal carpeta vistas/: 3 de 6 archivos de la capa sql" in out.splitlines(), (codigo, out, err)


def test_la_ayuda_documenta_las_tres_senales_las_dos_premisas_y_los_codigos_de_salida():
    codigo, out, err = correr(Path(tempfile.gettempdir()), "--help")
    plana = " ".join(out.split())
    assert codigo == 0 and err == "", (codigo, err)
    for parte in ("--carpeta", "--prefijo", "--patron", "--exige", "--prohibe", "--raiz", "reglas.py --calibrar",
                  "Sale con 0", "con 1", "con 2"):
        assert parte in plana, (parte, out)


# ---------------------------------------------------------------- el texto de cerrar lo corre bien

def comandos_de_senales(texto):
    comandos = []
    for linea in texto.split("\n"):
        for m in re.finditer(r'senales\.py"((?:[ \t]+[^\s`]+)*)', linea):
            comandos.append(shlex.split(MARCADOR_RE.sub("x", m.group(1))))
    return comandos


def problemas_de_los_comandos(texto):
    parser = M.construir_parser()
    opciones = {opcion for accion in parser._actions for opcion in accion.option_strings}
    comandos = comandos_de_senales(texto)
    problemas = [] if comandos else ["no hay ningún comando de senales.py"]
    for argv in comandos:
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                parser.parse_args(argv)
        except SystemExit:
            problemas.append("el parser de senales.py rechaza %s" % argv)
    for argv in comandos:
        problemas += ["%s nombra %s, que senales.py no tiene" % (argv, t) for t in argv if OPCION_RE.fullmatch(t) and t not in opciones]
    seccion = texto[texto.find("senales.py"):] if "senales.py" in texto else ""
    parrafo = re.sub(r"`[^`]*\.py[^`]*`", lambda m: m.group(0) if "senales.py" in m.group(0) else "", seccion.split("\n\n", 1)[0])
    problemas += ["matriz.md nombra %s junto a senales.py, que no tiene" % t for t in sorted(set(OPCION_RE.findall(parrafo)) - opciones)]
    return problemas


def test_matriz_md_corre_senales_con_opciones_que_el_parser_acepta():
    texto = MATRIZ_MD.read_text(encoding="utf-8")
    assert problemas_de_los_comandos(texto) == [], problemas_de_los_comandos(texto)
    mutado = texto.replace('senales.py" <capa>', 'senales.py" <capa> --carpetas', 1)
    assert mutado != texto and problemas_de_los_comandos(mutado), "control positivo: una opción que no existe se detecta"
    en_la_prosa = texto.replace("`--prohibe", "`--prohibir", 1)
    assert en_la_prosa != texto and problemas_de_los_comandos(en_la_prosa), "control positivo: también en la prosa junto al comando"


def test_matriz_md_pide_la_senal_antes_de_la_a_con_una_pregunta_numerada_y_sus_resguardos():
    texto = MATRIZ_MD.read_text(encoding="utf-8")
    por_que = texto.find("**Por qué no es chequeo.**")
    senal = texto.find("senales.py")
    assert por_que >= 0 and senal > por_que, "la búsqueda de una señal va junto a las cinco razones"
    zona = texto[por_que:texto.find("\n## ", por_que)]
    for parte in ('números, o "ninguno"', "caso positivo", "sembrado", "evade", "0 archivos", "pasiva", "señal buscada"):
        assert parte in zona, (parte, zona)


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
