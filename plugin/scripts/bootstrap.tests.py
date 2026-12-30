import contextlib
import importlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
EJEMPLO = AQUI.parent / "plantillas" / "bootstrap.ejemplo.json"
GITIGNORE_ESPERADO = "workspace.local.json\n.claude/estado/\n.atl/\n"
VARIABLES_DE_GIT_AISLADAS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
VARIABLES_DEL_HOME = ("USERPROFILE", "HOME")


def b():
    return importlib.import_module("bootstrap")


def doctor():
    return importlib.import_module("doctor")


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


class Escenario:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="bootstrap-"))
        self.repo = self.base / "repo-a"
        self.repo.mkdir()
        self.raiz = self.base / "instancia"
        self.git_global = self.base / "gitconfig-aislado"
        self.git_global.write_bytes(b"")
        self.git_sistema = self.base / "gitconfig-sistema"
        self.git_sistema.write_bytes(b"")
        self.home = self.base / "home"
        self.entorno_previo = {c: os.environ.get(c) for c in VARIABLES_DE_GIT_AISLADAS + VARIABLES_DEL_HOME}
        os.environ.update(dict.fromkeys(VARIABLES_DEL_HOME, str(self.home)))
        os.environ["GIT_CONFIG_GLOBAL"] = str(self.git_global)
        os.environ["GIT_CONFIG_SYSTEM"] = str(self.git_sistema)
        os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
        self.gh_previo = (getattr(b(), "GH", None), getattr(b(), "PLAZO_DE_GH", None))
        self.claude_previo = (b().CLAUDE, b().PLAZO_DE_CLAUDE)
        b().CLAUDE = str(self.base / "sin-claude")
        b().GH = (str(self.base / "sin-gh"),)
        return self

    def crear_raiz(self):
        self.raiz.mkdir(exist_ok=True)
        return self.raiz

    def raiz_aceptada(self):
        b().config_loader.aceptar(os.environ, self.crear_raiz())
        return self.raiz

    def spec(self, **extra):
        return {
            "spec_version": 1,
            "config": {
                "schema_version": 1,
                "repos": {"repo-a": {}},
                "layers": {"capa-ñ": {"extensions": [".ext"], "repos": ["repo-a"]}},
            },
            "local": {"repos": {"repo-a": {"path": str(self.repo)}}},
            **extra,
        }

    def archivo_spec(self, spec=None, nombre="spec.json"):
        ruta = self.base / nombre
        ruta.write_text(json.dumps(self.spec() if spec is None else spec), encoding="utf-8")
        return ruta

    def __exit__(self, *_):
        for clave, valor in self.entorno_previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor
        b().GH, b().PLAZO_DE_GH = self.gh_previo
        b().CLAUDE, b().PLAZO_DE_CLAUDE = self.claude_previo
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_forzar_borrado)
        else:
            shutil.rmtree(self.base, onerror=_forzar_borrado)


def arbol(raiz):
    raiz = Path(raiz)
    if not raiz.exists():
        return None
    vista = {}
    for ruta in sorted(raiz.rglob("*")):
        clave = ruta.relative_to(raiz).as_posix()
        vista[clave] = None if ruta.is_dir() else ruta.read_bytes()
    return vista


def correr(argv):
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = b().principal(argv)
    return codigo, salida.getvalue(), errores.getvalue()


def esperado_json(objeto):
    return (json.dumps(objeto, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def local_esperado(spec):
    return esperado_json({**spec["local"], "plugin_root": str(b().RAIZ_DEL_PLUGIN)})


VERSION_DEL_PLUGIN = json.loads((AQUI.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8-sig"))["version"]


def config_esperada(config):
    return esperado_json({**config, "plantillas": VERSION_DEL_PLUGIN})


@contextlib.contextmanager
def generadores_temporales(*altas):
    copia = list(b().GENERADORES)
    try:
        for alta in altas:
            b().registrar_generador(*alta[:2], **(alta[2] if len(alta) > 2 else {}))
        yield
    finally:
        b().GENERADORES[:] = copia


def generador_de(*acciones):
    return lambda spec: list(acciones)


def rechazada(e, spec, fragmento):
    raiz = e.crear_raiz()
    antes = arbol(raiz)
    codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
    assert codigo == 2, (codigo, salida, errores)
    assert fragmento in errores, errores
    assert salida == "", salida
    assert arbol(raiz) == antes == {}, arbol(raiz)


def test_spec_version_distinta_de_uno_se_rechaza():
    with Escenario() as e:
        for version in (2, 0, "1", True, None):
            rechazada(e, e.spec(spec_version=version), "spec_version")
        sin_version = e.spec()
        del sin_version["spec_version"]
        rechazada(e, sin_version, "spec_version")


def test_clave_desconocida_de_nivel_superior_se_rechaza():
    with Escenario() as e:
        rechazada(e, e.spec(extra=1), "extra")


def test_tipos_invalidos_se_rechazan():
    with Escenario() as e:
        rechazada(e, [], "objeto")
        rechazada(e, e.spec(config=[]), "config debe ser un objeto")
        rechazada(e, e.spec(local="x"), "local debe ser un objeto")
        sin_config = e.spec()
        del sin_config["config"]
        rechazada(e, sin_config, "config debe ser un objeto")
        con_plugin_root = e.spec(local={"repos": {"repo-a": {"path": str(e.repo)}}, "plugin_root": "x"})
        rechazada(e, con_plugin_root, "plugin_root")


def test_spec_con_bom_se_lee():
    with Escenario() as e:
        ruta = e.base / "con-bom.json"
        ruta.write_bytes(b"\xef\xbb\xbf" + json.dumps(e.spec()).encode("utf-8"))
        codigo, salida, errores = correr(["--spec", str(ruta), "--raiz", str(e.raiz)])
        assert codigo == 0 and errores == "", (salida, errores)
        assert (e.raiz / "workspace.config.json").is_file()


def test_spec_ilegible_o_ausente_sale_dos():
    with Escenario() as e:
        raiz = e.crear_raiz()
        ruta = e.base / "roto.json"
        ruta.write_bytes(b"{no es json")
        codigo, salida, errores = correr(["--spec", str(ruta), "--raiz", str(raiz)])
        assert codigo == 2 and "roto.json" in errores and salida == "", (codigo, salida, errores)
        codigo, salida, errores = correr(["--spec", str(e.base / "no-existe.json"), "--raiz", str(raiz)])
        assert codigo == 2 and "no-existe.json" in errores and salida == "", (codigo, salida, errores)
        assert arbol(raiz) == {}


def test_config_invalida_no_escribe_nada():
    with Escenario() as e:
        casos = []
        mala = e.spec()
        mala["config"]["schema_version"] = 9
        casos.append((mala, "schema_version"))
        sin_capas = e.spec()
        sin_capas["config"]["layers"] = {}
        casos.append((sin_capas, "layers"))
        sin_ruta = e.spec()
        sin_ruta["local"] = {}
        casos.append((sin_ruta, "falta la ruta del repo 'repo-a'"))
        ruta_falsa = e.spec()
        ruta_falsa["local"]["repos"]["repo-a"]["path"] = str(e.base / "no-existe")
        casos.append((ruta_falsa, "no existe"))
        conocimiento = e.spec()
        conocimiento["config"]["knowledge"] = {"inventada": 1}
        casos.append((conocimiento, "knowledge.inventada"))
        for spec, fragmento in casos:
            rechazada(e, spec, fragmento)
            assert "la config no es válida" in correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])[2]


def test_hosts_invalido_rechaza_la_spec_sin_escribir_nada():
    with Escenario() as e:
        for valor, fragmento in ((["codex", "codex"], "hosts: 'codex' está repetido"), (["gemini"], "hosts: 'gemini' no es un host conocido"),
                                 ([], "hosts debe ser una lista no vacía"), ("codex", "hosts debe ser una lista no vacía")):
            spec = e.spec()
            spec["config"]["hosts"] = valor
            rechazada(e, spec, fragmento)
            assert "la config no es válida" in correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])[2]
            assert arbol(e.raiz) == {}, valor


def repo_con_archivos(carpeta, archivos):
    carpeta.mkdir(parents=True, exist_ok=True)
    git_aislado("init", "-q", cwd=carpeta)
    for ruta, datos in archivos.items():
        destino = carpeta / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
    git_aislado("add", "-A", cwd=carpeta)
    return carpeta


def proponer(raiz, *extra):
    codigo, salida, errores = correr(["--proponer", "--raiz", str(raiz), *extra])
    return codigo, (json.loads(salida) if codigo == 0 else None), errores


def test_proponer_lee_los_repos_del_code_workspace_y_cuenta_sus_extensiones_sin_escribir_nada():
    with Escenario() as e:
        raiz = e.crear_raiz()
        repo = repo_con_archivos(e.base / "Mi Repo", {"src/a.ts": b"a", "src/b.ts": b"b", "src/c.tsx": b"c", "README.md": b"r", "Makefile": b"m"})
        (raiz / "Proyecto.code-workspace").write_text(json.dumps({"folders": [{"path": "."}, {"name": "x", "path": "../Mi Repo"}]}), encoding="utf-8")
        antes = arbol(e.base)
        codigo, datos, errores = proponer(raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert arbol(e.base) == antes
        assert datos["proyecto"] == "instancia" and datos["instancia_existente"] is False, datos
        assert datos["workspaces"] == ["Proyecto.code-workspace"], datos
        assert datos["repos"] == [{"nombre": "mi-repo", "ruta": str(repo.resolve()),
                                   "extensiones": {".ts": 2, "(sin extensión)": 1, ".md": 1, ".tsx": 1},
                                   "dueno_del_remoto": None, "own": None, "own_por": None, "reglas_escritas": []}], datos
        assert list(datos["repos"][0]["extensiones"]) == [".ts", "(sin extensión)", ".md", ".tsx"]
        assert datos["avisos"] == [], datos


def test_proponer_sin_code_workspace_no_propone_repos():
    with Escenario() as e:
        raiz = e.crear_raiz()
        codigo, datos, errores = proponer(raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert datos["repos"] == [] and datos["workspaces"] == [] and datos["avisos"] == [], datos


def test_proponer_avisa_de_una_carpeta_que_no_es_repo_y_de_un_workspace_ilegible():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (e.base / "suelta").mkdir()
        repo_con_archivos(e.base / "con-repo", {"a.py": b"a"})
        (e.base / "con-repo" / "sub").mkdir()
        (raiz / "a.code-workspace").write_text(json.dumps({"folders": [{"path": "../suelta"}, {"path": "../no-existe"}, {"path": "../con-repo/sub"}]}),
                                               encoding="utf-8")
        (raiz / "b.code-workspace").write_text("{ esto no es json", encoding="utf-8")
        codigo, datos, errores = proponer(raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert datos["repos"] == [] and datos["workspaces"] == ["a.code-workspace", "b.code-workspace"], datos
        avisos = " | ".join(datos["avisos"])
        for rastro in ("../suelta", "../no-existe", "../con-repo/sub", "b.code-workspace"):
            assert rastro in avisos, (rastro, avisos)


def test_proponer_no_mira_una_carpeta_de_otra_maquina_que_trae_un_workspace_y_lo_dice():
    if os.name != "nt":
        print("      (sin rutas de red fuera de Windows: prueba omitida)")
        return
    original, tocadas = Path.resolve, []
    with Escenario() as e:
        raiz = e.crear_raiz()
        repo_con_archivos(e.base / "tuyo", {"a.py": b"a"})
        (raiz / "a.code-workspace").write_text(json.dumps({"folders": [{"path": "../tuyo"}, {"path": "\\\\ajeno.invalid\\c"}, {"path": "//ajeno.invalid/c"}, {"path": "\\\\?\\UNC\\ajeno.invalid\\c"}, {"path": "\\\\ajeno.invalid"}]}), encoding="utf-8")
        Path.resolve = lambda ruta, *a, **k: tocadas.append(str(ruta)) or original(ruta, *a, **k)
        try:
            datos = proponer(raiz)[1]
        finally:
            Path.resolve = original
    assert [repo["nombre"] for repo in datos["repos"]] == ["tuyo"] and len(datos["avisos"]) == 4, datos
    assert sum("está en otra máquina, y no la miro" in aviso for aviso in datos["avisos"]) >= 3, "Python 3.10 lee un servidor sin carpeta como una ruta local"
    assert not [ruta for ruta in tocadas if ruta.startswith(("\\\\", "//"))], "en Windows, mirarla le manda tus credenciales: %s" % tocadas
    red = Path("//Servidor/c/ws")
    assert not b()._de_otra_maquina(red, red / "../app") and not b()._de_otra_maquina(red, Path("//servidor/C/otra")), "la del mismo lugar que la instancia sí se mira"
    assert b()._de_otra_maquina(red, Path("//otro/c/app")) and not b()._de_otra_maquina(red, Path("D:/app"))


def test_proponer_no_repite_un_repo_y_respeta_el_orden_del_workspace():
    with Escenario() as e:
        raiz = e.crear_raiz()
        segundo = repo_con_archivos(e.base / "zeta", {"z.rs": b"z"})
        primero = repo_con_archivos(e.base / "alfa", {"a.sql": b"a"})
        (raiz / "a.code-workspace").write_text(json.dumps({"folders": [{"path": "../zeta"}, {"path": "../alfa"}]}), encoding="utf-8")
        (raiz / "b.code-workspace").write_text(json.dumps({"folders": [{"path": str(primero)}]}), encoding="utf-8")
        codigo, datos, _ = proponer(raiz)
        assert codigo == 0 and [r["nombre"] for r in datos["repos"]] == ["zeta", "alfa"], datos
        assert [r["ruta"] for r in datos["repos"]] == [str(segundo.resolve()), str(primero.resolve())]


def test_proponer_en_una_instancia_que_ya_existe_lo_dice():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "workspace.config.json").write_text("{}", encoding="utf-8")
        codigo, datos, _ = proponer(raiz)
        assert codigo == 0 and datos["instancia_existente"] is True, datos


def test_proponer_no_se_combina_con_ensayo_ni_commitear():
    with Escenario() as e:
        spec = str(e.archivo_spec())
        for argv in (["--proponer", "--spec", spec, "--ensayo"], ["--proponer", "--ensayo"], ["--proponer", "--commitear"], ["--proponer", "--proponer"]):
            codigo, salida, errores = correr(argv)
            assert codigo == 2 and "--proponer" in errores and salida == "", (argv, errores)
        assert not e.raiz.exists()


CLAVES_DE_LA_PROPUESTA = {"raiz", "proyecto", "instancia_existente", "workspaces", "repos", "avisos"}


def proponer_con_repos(e, repos):
    raiz = e.crear_raiz()
    for nombre, archivos in repos.items():
        repo_con_archivos(e.base / nombre, archivos)
    carpetas = [{"path": "."}] + [{"path": f"../{nombre}"} for nombre in repos]
    (raiz / "p.code-workspace").write_text(json.dumps({"folders": carpetas}), encoding="utf-8")
    codigo, datos, errores = proponer(raiz)
    assert codigo == 0 and errores == "", (codigo, errores)
    return datos


def test_proponer_agrupa_las_extensiones_del_mismo_lenguaje_y_no_ofrece_el_json_a_una_capa_ts():
    with Escenario() as e:
        datos = proponer_con_repos(e, {"web": {"src/a.ts": b"a", "src/b.ts": b"b", "src/c.tsx": b"c", "scripts/x.mjs": b"x",
                                               "package.json": b"{}", "tsconfig.json": b"{}", "README.md": b"r"}})
        assert ".json" in datos["repos"][0]["extensiones"], datos
        assert datos["mismo_lenguaje"] == [[".ts", ".mjs", ".tsx"]], datos
        assert not any(".json" in grupo for grupo in datos["mismo_lenguaje"]), datos


def test_proponer_junta_el_lenguaje_entre_repos_y_cuenta_tambien_lo_que_queda_fuera_del_tope():
    with Escenario() as e:
        varias = {f"f{n}.e{n:02d}": b"x" for n in range(25)}
        varias.update({f"g{n}.e{n:02d}": b"x" for n in range(25)})
        datos = proponer_con_repos(e, {"api": {**varias, "a.ts": b"a", "b.ts": b"b", "c.cjs": b"c"}, "front": {"x.js": b"x", "y.js": b"y"}})
        assert ".cjs" not in datos["repos"][0]["extensiones"], datos["repos"][0]["extensiones"]
        assert datos["mismo_lenguaje"] == [[".js", ".ts", ".cjs"]], datos["mismo_lenguaje"]


def test_proponer_sin_dos_extensiones_de_un_mismo_lenguaje_no_agrupa_nada():
    with Escenario() as e:
        datos = proponer_con_repos(e, {"db": {"a.sql": b"a", "b.py": b"b", "c.json": b"c"}, "web": {"a.ts": b"a"}})
        assert datos["mismo_lenguaje"] == [], datos


def test_proponer_dice_si_la_raiz_es_un_repo_de_codigo():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        de_codigo = repo_con_archivos(e.base / "codigo", {"src/a.ts": b"a"})
        assert commit_aislado(de_codigo, "base")[0] == 0
        sin_commits = repo_con_archivos(e.base / "sin-commits", {"a.ts": b"a"})
        con_instancia = repo_con_archivos(e.base / "con-instancia", {"a.ts": b"a"})
        assert commit_aislado(con_instancia, "base")[0] == 0
        (con_instancia / "workspace.config.json").write_text("{}", encoding="utf-8")
        (e.base / "vacia").mkdir()
        casos = {de_codigo: True, de_codigo / "src": False, sin_commits: False, con_instancia: False, e.base / "vacia": False}
        for raiz, esperado in casos.items():
            codigo, datos, errores = proponer(raiz)
            assert codigo == 0 and errores == "" and datos["repo_de_codigo"] is esperado, (raiz, datos, errores)


def test_proponer_fuera_de_un_repo_de_codigo_da_lo_de_antes_y_repo_de_codigo_falso():
    with Escenario() as e:
        raiz = e.crear_raiz()
        codigo, datos, errores = proponer(raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert set(datos) == CLAVES_DE_LA_PROPUESTA | {"repo_de_codigo", "mismo_lenguaje"}, sorted(datos)
        assert datos["repo_de_codigo"] is False and datos["repos"] == [] and datos["avisos"] == [] and datos["workspaces"] == [], datos
        assert datos["mismo_lenguaje"] == [], datos
        assert datos["proyecto"] == "instancia" and datos["instancia_existente"] is False, datos


def test_proponer_agrupa_kotlin_con_sus_scripts_y_los_otros_pares_del_mismo_lenguaje():
    with Escenario() as e:
        datos = proponer_con_repos(e, {"android": {"app/src/A.kt": b"a", "app/src/B.kt": b"b", "build.gradle.kts": b"k",
                                                   "app/build.gradle": b"g", "buildSrc/x.groovy": b"x", "tools/gen.py": b"p",
                                                   "tools/gen.pyi": b"s", "res/i.png": b"i", "web/a.ts": b"t", "web/b.mjs": b"m"}})
        assert datos["mismo_lenguaje"] == [[".mjs", ".ts"], [".kt", ".kts"], [".gradle", ".groovy"], [".py", ".pyi"]], datos["mismo_lenguaje"]
        assert all(".png" not in grupo for grupo in datos["mismo_lenguaje"]), datos
    with Escenario() as e:
        datos = proponer_con_repos(e, {"solo-kt": {"A.kt": b"a", "settings.gradle": b"s", "x.py": b"p"}})
        assert datos["mismo_lenguaje"] == [], "una extensión sola de su familia no arma grupo"


GH_FALSO = (
    "import json, os, sys, time\n"
    "aqui = os.path.dirname(os.path.abspath(__file__))\n"
    "with open(os.path.join(aqui, 'llamadas.jsonl'), 'a', encoding='utf-8') as registro:\n"
    "    registro.write(json.dumps(sys.argv[1:]) + '\\n')\n"
    "with open(os.path.join(aqui, 'conducta.json'), encoding='utf-8') as archivo:\n"
    "    conducta = json.load(archivo)\n"
    "time.sleep(conducta['espera'])\n"
    "host = sys.argv[sys.argv.index('-h') + 1] if '-h' in sys.argv else ''\n"
    "if host not in conducta['usuarios']:\n"
    "    sys.stderr.write('could not find key \"user\"\\n')\n"
    "    sys.exit(1)\n"
    "print(conducta['usuarios'][host])\n"
)


def gh_falso(e, usuarios=None, espera=0):
    carpeta = e.base / "gh-falso"
    carpeta.mkdir(exist_ok=True)
    (carpeta / "gh_falso.py").write_text(GH_FALSO, encoding="utf-8")
    (carpeta / "conducta.json").write_text(json.dumps({"usuarios": usuarios or {}, "espera": espera}), encoding="utf-8")
    b().GH = (sys.executable, str(carpeta / "gh_falso.py"))
    return carpeta


def llamadas_a_gh(carpeta):
    ruta = carpeta / "llamadas.jsonl"
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()] if ruta.is_file() else []


def repo_con_remoto(e, nombre, url, autores=(("Duena", "duena@example.com"),)):
    repo = repo_con_archivos(e.base / nombre, {"a.ts": b"a"})
    for numero, (autor, correo) in enumerate(autores):
        (repo / f"f{numero}.ts").write_bytes(b"x")
        git_aislado("add", "-A", cwd=repo)
        hecho = git_aislado("-c", f"user.name={autor}", "-c", f"user.email={correo}", "-c", "commit.gpgsign=false",
                            "commit", "-q", "-m", f"c{numero}", cwd=repo)
        assert hecho[0] == 0, hecho
    if url:
        assert git_aislado("remote", "add", "origin", url, cwd=repo)[0] == 0
    return repo


def proponer_repos(e, repos):
    raiz = e.crear_raiz()
    (raiz / "p.code-workspace").write_text(json.dumps({"folders": [{"path": f"../{nombre}"} for nombre in repos]}), encoding="utf-8")
    codigo, datos, errores = proponer(raiz)
    assert codigo == 0 and errores == "", (codigo, errores)
    return {repo["nombre"]: repo for repo in datos["repos"]}


def propiedad(repo):
    return repo["dueno_del_remoto"], repo["own"], repo["own_por"]


OTRA = (("Otra Persona", "otra@example.com"),)


def test_proponer_lee_el_dueno_del_remoto_de_las_formas_de_url_de_git():
    with Escenario() as e:
        local = repo_con_remoto(e, "fuente", None)
        urls = {"https": "https://github.com/Duena/proyecto.git", "con-usuario": "https://alguien@github.com/duena/proyecto",
                "ssh": "ssh://git@github.com/duena/proyecto.git", "scp": "git@github.com:duena/proyecto.git",
                "subgrupo": "https://gitlab.com/grupo/sub/proyecto.git", "ruta-local": str(local), "sin-repo": "https://github.com/duena"}
        for nombre, url in urls.items():
            repo_con_remoto(e, nombre, url, OTRA)
        repos = proponer_repos(e, [*urls, "fuente"])
        duenos = {nombre: repo["dueno_del_remoto"] for nombre, repo in repos.items()}
        assert duenos == {"https": "Duena", "con-usuario": "duena", "ssh": "duena", "scp": "duena", "subgrupo": "grupo",
                          "ruta-local": None, "sin-repo": None, "fuente": None}, duenos


def test_proponer_propone_own_cuando_el_dueno_del_remoto_es_tu_usuario_de_gh_y_lo_pregunta_una_vez_por_host():
    with Escenario() as e:
        carpeta = gh_falso(e, {"github.com": "DUENA"})
        repo_con_remoto(e, "web", "https://github.com/duena/web.git", OTRA)
        repo_con_remoto(e, "api", "git@github.com:acme/api.git", OTRA)
        repos = proponer_repos(e, ["web", "api"])
        assert propiedad(repos["web"]) == ("duena", True, "gh"), repos["web"]
        assert propiedad(repos["api"]) == ("acme", False, "gh"), repos["api"]
        assert llamadas_a_gh(carpeta) == [["config", "get", "-h", "github.com", "user"]], llamadas_a_gh(carpeta)


def test_proponer_sin_gh_decide_por_el_autor_de_los_commits_y_si_no_alcanza_no_propone_nada():
    with Escenario() as e:
        casos = {
            "por-nombre": ("https://github.com/duena/a.git", (("duena", "otro-correo@example.com"),), ("duena", True, "commits")),
            "por-correo": ("https://github.com/Duena/b.git", (("Duena Real", "duena@example.com"),) * 2, ("Duena", True, "commits")),
            "noreply": ("git@github.com:duena/c.git", (("X", "12345+duena@users.noreply.github.com"),), ("duena", True, "commits")),
            "de-gitlab": ("https://gitlab.com/duena/d.git", (("duena", "duena@example.com"),), ("duena", True, "commits")),
            "mezcla": ("https://github.com/duena/e.git", (("duena", "duena@example.com"), ("Otra", "otra@example.com")),
                       ("duena", None, None)),
            "de-otra": ("https://github.com/duena/f.git", OTRA, ("duena", None, None)),
            "sin-remoto": (None, (("duena", "duena@example.com"),), (None, None, None)),
        }
        for nombre, (url, autores, _) in casos.items():
            repo_con_remoto(e, nombre, url, autores)
        repos = proponer_repos(e, list(casos))
        obtenido = {nombre: propiedad(repo) for nombre, repo in repos.items()}
        assert obtenido == {nombre: esperado for nombre, (_, _, esperado) in casos.items()}, obtenido


def test_un_gh_que_falla_no_tiene_sesion_o_no_responde_no_rompe_el_bootstrap_y_cae_a_los_commits():
    with Escenario() as e:
        repo_con_remoto(e, "web", "https://github.com/duena/web.git")
        sin_sesion = gh_falso(e, {})
        assert propiedad(proponer_repos(e, ["web"])["web"]) == ("duena", True, "commits")
        assert llamadas_a_gh(sin_sesion) == [["config", "get", "-h", "github.com", "user"]], llamadas_a_gh(sin_sesion)
        gh_falso(e, {"github.com": ""})
        assert propiedad(proponer_repos(e, ["web"])["web"]) == ("duena", True, "commits")
        gh_falso(e, {"github.com": "otra"}, espera=20)
        b().PLAZO_DE_GH = 0.5
        antes = time.monotonic()
        assert propiedad(proponer_repos(e, ["web"])["web"]) == ("duena", True, "commits")
        assert time.monotonic() - antes < 15, "el plazo de gh no cortó la llamada"


def test_si_gh_dice_otro_usuario_los_commits_del_dueno_no_hacen_tuyo_el_repo():
    with Escenario() as e:
        gh_falso(e, {"github.com": "yo"})
        repo_con_remoto(e, "del-companero", "https://github.com/companero/app.git", (("companero", "companero@example.com"),))
        repo_con_remoto(e, "de-otra", "https://github.com/acme/api.git", OTRA)
        repo_con_remoto(e, "mio", "https://github.com/yo/web.git", OTRA)
        repos = proponer_repos(e, ["del-companero", "de-otra", "mio"])
        obtenido = {nombre: propiedad(repo) for nombre, repo in repos.items()}
        assert obtenido == {"del-companero": ("companero", None, None), "de-otra": ("acme", False, "gh"),
                            "mio": ("yo", True, "gh")}, obtenido


def test_con_varios_remotos_lee_origin_y_sin_origin_no_adivina():
    with Escenario() as e:
        con_origin = repo_con_remoto(e, "con-origin", "https://github.com/duena/a.git", OTRA)
        assert git_aislado("remote", "add", "fork", "https://github.com/otra/a.git", cwd=con_origin)[0] == 0
        sin_origin = repo_con_remoto(e, "sin-origin", None, OTRA)
        for nombre, url in (("arriba", "https://github.com/duena/b.git"), ("fork", "https://github.com/otra/b.git")):
            assert git_aislado("remote", "add", nombre, url, cwd=sin_origin)[0] == 0
        unico = repo_con_remoto(e, "unico", None, OTRA)
        assert git_aislado("remote", "add", "arriba", "https://github.com/duena/c.git", cwd=unico)[0] == 0
        repos = proponer_repos(e, ["con-origin", "sin-origin", "unico"])
        duenos = {nombre: repo["dueno_del_remoto"] for nombre, repo in repos.items()}
        assert duenos == {"con-origin": "duena", "sin-origin": None, "unico": "duena"}, duenos


def test_las_reglas_escritas_se_cortan_en_diez_en_orden():
    with Escenario() as e:
        archivos = {f"m{numero:02d}/CLAUDE.md": b"r" for numero in range(12)}
        repo_con_archivos(e.base / "muchas", {**archivos, "src/a.ts": b"a"})
        reglas = proponer_repos(e, ["muchas"])["muchas"]["reglas_escritas"]
        assert reglas == [f"m{numero:02d}/CLAUDE.md" for numero in range(10)], reglas


def test_gh_solo_se_consulta_para_un_remoto_de_github():
    with Escenario() as e:
        carpeta = gh_falso(e, {"gitlab.com": "duena"})
        repo_con_remoto(e, "lab", "https://gitlab.com/duena/lab.git", OTRA)
        repo_con_remoto(e, "suelto", None, OTRA)
        repos = proponer_repos(e, ["lab", "suelto"])
        assert propiedad(repos["lab"]) == ("duena", None, None) and propiedad(repos["suelto"]) == (None, None, None), repos
        assert llamadas_a_gh(carpeta) == [], llamadas_a_gh(carpeta)


def test_proponer_lista_las_reglas_escritas_que_ve_en_lo_versionado_de_cada_repo():
    with Escenario() as e:
        repo_con_archivos(e.base / "con-reglas", {
            "CLAUDE.md": b"r", "docs/CLAUDE.md": b"r", "AGENTS.md": b"r", ".github/CONTRIBUTING.md": b"r", "README.md": b"r",
            ".claude/agents/a.md": b"a", ".claude/agents/b.md": b"b", ".claude/skills/s/SKILL.md": b"s", ".claude/commands/c.md": b"c",
            "docs/gotchas/uno.md": b"g", "src/CLAUDE.md.bak": b"x", "src/a.ts": b"a"})
        repo_con_archivos(e.base / "sin-reglas", {"README.md": b"r", "src/a.ts": b"a", "docs/guia.md": b"g"})
        repos = proponer_repos(e, ["con-reglas", "sin-reglas"])
        assert repos["con-reglas"]["reglas_escritas"] == [".claude/agents/", ".claude/commands/", ".claude/skills/", ".github/CONTRIBUTING.md",
                                                          "AGENTS.md", "CLAUDE.md", "docs/CLAUDE.md", "docs/gotchas/"], repos["con-reglas"]
        assert repos["sin-reglas"]["reglas_escritas"] == [], repos["sin-reglas"]


def test_confirmar_repo_no_se_combina_con_proponer_ni_se_repite():
    with Escenario() as e:
        spec = str(e.archivo_spec())
        for argv in (["--proponer", "--confirmar-repo"], ["--spec", spec, "--confirmar-repo", "--confirmar-repo"], ["--confirmar-repo"]):
            codigo, salida, errores = correr(argv)
            assert codigo == 2 and "[--confirmar-repo]" in errores and salida == "", (argv, errores)
        assert not e.raiz.exists()


def test_tickets_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in ({"prefix": "S-M"}, {"prefix": ""}, "SM", {"prefix": "SM", "otra": 1}):
            spec = e.spec()
            spec["config"]["tickets"] = valor
            rechazada(e, spec, "tickets")
        spec = e.spec()
        spec["config"]["tickets"] = {"prefix": "SM"}
        raiz = e.base / "instancia-con-prefijo"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"])


def test_hosts_valido_pasa_y_viaja_tal_cual_en_la_config():
    with Escenario() as e:
        for valor in (["claude-code"], ["codex"], ["claude-code", "codex"]):
            spec = e.spec()
            spec["config"]["hosts"] = valor
            raiz = e.base / ("instancia-" + "-".join(valor))
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
            assert codigo == 0 and errores == "", (valor, codigo, errores)
            assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"]), valor


def test_con_pi_en_hosts_el_plan_estandar_crea_sus_agentes_y_en_una_instancia_que_ya_existe_los_deja_al_doctor():
    copia = list(b().GENERADORES)
    try:
        b().registrar_estandar()
        with Escenario() as e:
            spec = spec_estandar(e)
            spec["config"]["hosts"] = ["pi"]
            de_pi = [".pi/agents/writer-capa-a.md", ".pi/agents/revisor-capa-a.md", ".pi/agents/revisor-diseno.md"]
            modos = {a.ruta: (a.modo, a.fuente, a.arreglo) for a in b().planificar(spec, e.raiz)}
            for ruta in de_pi:
                assert modos[ruta] == (b().CREAR, ".claude/agents/" + ruta.rsplit("/", 1)[1], "pi-agentes"), (ruta, modos.get(ruta))
            assert not [r for r in modos if r.startswith(".codex")], sorted(modos)
            previa = e.base / "previa"
            (previa / ".claude" / "agents").mkdir(parents=True)
            (previa / ".claude" / "agents" / "revisor-diseno.md").write_bytes(b"propio\n")
            modos = {a.ruta: a.modo for a in b().planificar(spec, previa)}
            assert modos[".pi/agents/revisor-diseno.md"] == b().LO_DERIVA_EL_DOCTOR, modos
            assert modos[".pi/agents/writer-capa-a.md"] == modos[".pi/agents/revisor-capa-a.md"] == b().CREAR, modos
    finally:
        b().GENERADORES[:] = copia


def test_config_invalida_no_crea_ni_la_raiz():
    with Escenario() as e:
        mala = e.spec()
        mala["config"]["schema_version"] = 9
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(mala)), "--raiz", str(e.raiz)])
        assert codigo == 2 and "schema_version" in errores and salida == ""
        assert not e.raiz.exists()


def test_config_invalida_deja_intacta_una_instancia_con_contenido():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        mala = e.spec()
        mala["config"]["layers"] = []
        (raiz / "propio.txt").write_bytes(b"mio\r\n")
        (raiz / "workspace.config.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(mala["config"]).encode("utf-8") + b"\r\n")
        antes = arbol(raiz)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(mala)), "--raiz", str(raiz)])
        assert codigo == 2 and "layers" in errores and salida == ""
        assert arbol(raiz) == antes


def test_instancia_nueva_crea_los_tres_archivos():
    with Escenario() as e:
        spec = e.spec()
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert arbol(e.raiz) == {
            "workspace.config.json": config_esperada(spec["config"]),
            "workspace.local.json": local_esperado(spec),
            ".gitignore": GITIGNORE_ESPERADO.encode("utf-8"),
        }
        lineas = salida.splitlines()
        assert lineas[:3] == ["creado workspace.config.json", "creado workspace.local.json", "creado .gitignore"], lineas
        assert len(lineas) == 4 and "3 creados" in lineas[3] and "0 ya existían" in lineas[3], lineas


def test_lo_generado_pasa_el_cargador():
    with Escenario() as e:
        assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])[0] == 0
        config_loader = importlib.import_module("config_loader")
        cargada = config_loader.cargar(e.raiz)
        assert list(cargada["layers"]) == ["capa-ñ"]
        assert cargada["repos"]["repo-a"]["path"] == str(e.repo)


def test_salida_en_lf_sin_bom_y_con_salto_final():
    with Escenario() as e:
        assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])[0] == 0
        for nombre in ("workspace.config.json", "workspace.local.json", ".gitignore"):
            datos = (e.raiz / nombre).read_bytes()
            assert not datos.startswith(b"\xef\xbb\xbf"), nombre
            assert b"\r" not in datos, nombre
            assert datos.endswith(b"\n") and not datos.endswith(b"\n\n"), nombre
        assert "capa-ñ".encode("utf-8") in (e.raiz / "workspace.config.json").read_bytes()
        assert b"\\u" not in (e.raiz / "workspace.config.json").read_bytes()
        assert (e.raiz / "workspace.config.json").read_bytes().startswith(b'{\n  "schema_version": 1')


def test_archivos_existentes_quedan_intactos_byte_a_byte():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        spec = e.spec()
        previos = {
            "workspace.config.json": b"\xef\xbb\xbf" + json.dumps(spec["config"], indent=4).replace("\n", "\r\n").encode("utf-8") + b"\r\n\r\n",
            "workspace.local.json": json.dumps(spec["local"]).encode("utf-8"),
            ".gitignore": b"# mio\r\n*.log\r\nworkspace.local.json\r\n",
        }
        for nombre, datos in previos.items():
            (raiz / nombre).write_bytes(datos)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert arbol(raiz) == previos
        lineas = salida.splitlines()
        for nombre in previos:
            assert "ya existía " + nombre in lineas, lineas
        assert not any(l.startswith("creado ") for l in lineas)
        assert "0 creados" in salida and "3 ya existían" in salida


def test_instancia_parcial_solo_completa_lo_que_falta():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        previo = json.dumps(e.spec()["config"]).encode("utf-8")
        (raiz / "workspace.config.json").write_bytes(previo)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and errores == ""
        assert (raiz / "workspace.config.json").read_bytes() == previo
        assert "ya existía workspace.config.json" in salida
        assert "creado workspace.local.json" in salida and "creado .gitignore" in salida
        assert "2 creados" in salida and "1 ya existían" in salida


def test_gitignore_existente_informa_la_linea_que_falta_sin_tocarlo():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = b"workspace.local.json\n"
        (raiz / ".gitignore").write_bytes(original)
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0
        assert (raiz / ".gitignore").read_bytes() == original
        lineas = salida.splitlines()
        assert "ya existía .gitignore" in lineas
        assert "falta en .gitignore: .claude/estado/" in lineas
        assert "falta en .gitignore: workspace.local.json" not in salida
        assert lineas.index("falta en .gitignore: .claude/estado/") == lineas.index("ya existía .gitignore") + 1


def test_gitignore_existente_vacio_informa_las_dos_lineas():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"")
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore: workspace.local.json" in salida
        assert "falta en .gitignore: .claude/estado/" in salida
        assert (raiz / ".gitignore").read_bytes() == b""


def test_gitignore_equivalente_no_informa_faltas():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = b"/workspace.local.json\r\n.claude/estado  \r\n"
        (raiz / ".gitignore").write_bytes(original)
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en" not in salida, salida
        assert (raiz / ".gitignore").read_bytes() == original


def test_gitignore_con_lineas_comentadas_o_negadas_no_cuenta():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"# workspace.local.json\n!.claude/estado/\n")
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore: workspace.local.json" in salida
        assert "falta en .gitignore: .claude/estado/" in salida


def test_gitignore_completo_no_informa_faltas():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"*.log\n" + GITIGNORE_ESPERADO.encode("utf-8"))
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en" not in salida


def test_plan_marca_crear_y_ya_existe():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "workspace.local.json").write_bytes(b"x")
        plan = b().planificar(e.spec(), raiz)
        assert [(a.ruta, a.modo) for a in plan] == [
            ("workspace.config.json", "crear"),
            ("workspace.local.json", "ya_existe"),
            (".gitignore", "crear"),
        ]
        assert plan[0].contenido == config_esperada(e.spec()["config"])
        assert plan[2].contenido == GITIGNORE_ESPERADO.encode("utf-8")
        assert arbol(raiz) == {"workspace.local.json": b"x"}


def test_plan_sobre_raiz_inexistente_marca_todo_crear():
    with Escenario() as e:
        plan = b().planificar(e.spec(), e.raiz)
        assert {a.modo for a in plan} == {"crear"}
        assert not e.raiz.exists()


def test_una_raiz_que_es_un_archivo_se_rechaza_en_el_plan():
    with Escenario() as e:
        e.raiz.write_bytes(b"x")
        try:
            b().planificar(e.spec(), e.raiz)
        except b().ErrorDePlan as error:
            assert "carpeta" in str(error)
        else:
            raise AssertionError("se aceptó")


def test_un_directorio_con_el_nombre_cuenta_como_existente():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").mkdir()
        plan = b().planificar(e.spec(), raiz)
        assert dict((a.ruta, a.modo) for a in plan)[".gitignore"] == "ya_existe"
        resultados = b().aplicar(plan, raiz)
        assert (".gitignore", "ya_existia") in [(r.ruta, r.estado) for r in resultados]
        assert (raiz / ".gitignore").is_dir()


def test_aplicar_crea_solo_las_acciones_crear():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "workspace.config.json").write_bytes(b"previo")
        plan = b().planificar(e.spec(), raiz)
        resultados = b().aplicar(plan, raiz)
        assert [(r.ruta, r.estado) for r in resultados] == [
            ("workspace.config.json", "ya_existia"),
            ("workspace.local.json", "creado"),
            (".gitignore", "creado"),
        ]
        assert (raiz / "workspace.config.json").read_bytes() == b"previo"


def test_aplicar_no_crea_lo_marcado_ya_existe_aunque_haya_desaparecido():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"x")
        plan = b().planificar(e.spec(), raiz)
        (raiz / ".gitignore").unlink()
        resultados = b().aplicar(plan, raiz)
        assert not (raiz / ".gitignore").exists()
        assert (".gitignore", "ya_existia") in [(r.ruta, r.estado) for r in resultados]


def test_carrera_un_archivo_que_aparece_tras_el_plan_queda_intacto():
    with Escenario() as e:
        raiz = e.crear_raiz()
        plan = b().planificar(e.spec(), raiz)
        assert {a.modo for a in plan} == {"crear"}
        (raiz / "workspace.config.json").write_bytes(b"llego despues")
        (raiz / ".gitignore").write_bytes(b"solo-mio\n")
        resultados = b().aplicar(plan, raiz)
        assert [(r.ruta, r.estado) for r in resultados] == [
            ("workspace.config.json", "ya_existia"),
            ("workspace.local.json", "creado"),
            (".gitignore", "ya_existia"),
        ]
        assert (raiz / "workspace.config.json").read_bytes() == b"llego despues"
        assert (raiz / ".gitignore").read_bytes() == b"solo-mio\n"
        assert sorted(os.listdir(raiz)) == [".gitignore", "workspace.config.json", "workspace.local.json"]
        informe = "\n".join(b().informe(plan, resultados, raiz, ensayo=False))
        assert "ya existía workspace.config.json" in informe
        assert "falta en .gitignore: workspace.local.json" in informe


def test_aplicar_crea_las_carpetas_intermedias():
    with Escenario() as e:
        with generadores_temporales(("extra", generador_de(("a/b/c.txt", "hola\n")))):
            raiz = e.crear_raiz()
            plan = b().planificar(e.spec(), raiz)
            b().aplicar(plan, raiz)
        assert (raiz / "a" / "b" / "c.txt").read_bytes() == b"hola\n"


def test_aplicar_escribe_bytes_sin_traducir_saltos():
    with Escenario() as e:
        with generadores_temporales(("extra", generador_de(("t.txt", "uno\ndos\n"), ("u.bin", b"\x00\r\n\xff")))):
            raiz = e.crear_raiz()
            b().aplicar(b().planificar(e.spec(), raiz), raiz)
        assert (raiz / "t.txt").read_bytes() == b"uno\ndos\n"
        assert (raiz / "u.bin").read_bytes() == b"\x00\r\n\xff"


def test_aplicar_crea_la_raiz_si_falta():
    with Escenario() as e:
        codigo, _, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz / "anidada" / "mas")])
        assert codigo == 0
        assert (e.raiz / "anidada" / "mas" / "workspace.config.json").is_file()


def test_raiz_que_es_un_archivo_sale_dos():
    with Escenario() as e:
        e.raiz.write_bytes(b"soy un archivo")
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        assert codigo == 2 and errores != "" and "creado" not in salida
        assert e.raiz.read_bytes() == b"soy un archivo"


def test_rutas_invalidas_se_rechazan_y_no_se_escribe_nada():
    malas = ["/abs.txt", "\\abs.txt", "C:/abs.txt", "C:abs.txt", "../fuera.txt", "a/../b.txt", "a/..", "a\\b.txt", "", "a//b.txt", "./a.txt", "a/./b.txt", "a/", "a\x00b", "...", "a./b.txt", "a /b.txt", "b.txt ", "b.txt."]
    with Escenario() as e:
        raiz = e.crear_raiz()
        for ruta in malas:
            with generadores_temporales(("extra", generador_de((ruta, "x")))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan as error:
                    assert str(error), ruta
                else:
                    raise AssertionError(f"se aceptó la ruta {ruta!r}")
        assert arbol(raiz) == {}


def test_rutas_repetidas_se_rechazan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for repetidas in ((("a.txt", "1"), ("a.txt", "2")), (("a.txt", "1"), ("A.TXT", "2")), (("workspace.config.json", "x"),)):
            with generadores_temporales(("extra", generador_de(*repetidas))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan as error:
                    assert "repetida" in str(error) or "repite" in str(error), str(error)
                else:
                    raise AssertionError(f"se aceptaron {repetidas!r}")
        assert arbol(raiz) == {}


def test_un_archivo_y_una_carpeta_con_el_mismo_nombre_se_rechazan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        with generadores_temporales(("extra", generador_de(("a", "x"), ("a/b.txt", "y")))):
            try:
                b().planificar(e.spec(), raiz)
            except b().ErrorDePlan as error:
                assert "carpeta" in str(error)
            else:
                raise AssertionError("se aceptó")


def test_accion_con_forma_invalida_se_rechaza():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for accion in (("solo-ruta",), ("a.txt", 5), (5, "x"), ("a.txt", "x", "y")):
            with generadores_temporales(("extra", generador_de(accion))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan:
                    pass
                else:
                    raise AssertionError(f"se aceptó {accion!r}")


def test_un_ancestro_que_es_archivo_se_rechaza_en_el_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "a").write_bytes(b"soy archivo")
        with generadores_temporales(("extra", generador_de(("a/b.txt", "x")))):
            try:
                b().planificar(e.spec(), raiz)
            except b().ErrorDePlan as error:
                assert "a" in str(error)
            else:
                raise AssertionError("se aceptó")
        assert arbol(raiz) == {"a": b"soy archivo"}


def test_un_error_a_mitad_de_la_aplicacion_informa_lo_creado():
    with Escenario() as e:
        raiz = e.crear_raiz()
        with generadores_temporales(("extra", generador_de(("d/x.txt", "x")))):
            plan = b().planificar(e.spec(), raiz)
        (raiz / "d").write_bytes(b"archivo en el lugar de la carpeta")
        try:
            b().aplicar(plan, raiz)
        except b().ErrorDeAplicacion as error:
            hechos = [(r.ruta, r.estado) for r in error.resultados]
            assert ("workspace.config.json", "creado") in hechos
            assert all(ruta != "d/x.txt" for ruta, _ in hechos)
        else:
            raise AssertionError("no falló")
        assert (raiz / "d").read_bytes() == b"archivo en el lugar de la carpeta"


def test_un_error_de_aplicacion_por_cli_sale_dos_e_informa_lo_creado():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "d").mkdir()
        original = b().aplicar

        def con_carrera(plan, raiz_, *resto):
            shutil.rmtree(raiz_ / "d")
            (raiz_ / "d").write_bytes(b"x")
            return original(plan, raiz_, *resto)

        b().aplicar = con_carrera
        try:
            with generadores_temporales(("extra", generador_de(("d/x.txt", "x")))):
                codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b().aplicar = original
        assert codigo == 2 and "d" in errores
        assert "creado workspace.config.json" in salida
        assert (raiz / "d").read_bytes() == b"x"


def crear_enlace(destino, origen):
    try:
        os.symlink(origen, destino, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        resultado = subprocess.run(["cmd", "/c", "mklink", "/J", str(destino), str(origen)], capture_output=True)
        return resultado.returncode == 0
    return False


def test_un_enlace_que_sale_de_la_raiz_se_rechaza():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        if not crear_enlace(raiz / "salida", fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        with generadores_temporales(("extra", generador_de(("salida/x.txt", "x")))):
            try:
                b().planificar(e.spec(), raiz)
            except b().ErrorDePlan as error:
                assert "salida" in str(error)
            else:
                raise AssertionError("se aceptó una ruta que sale de la raíz")
        assert list(fuera.iterdir()) == []


def test_planificar_archivos_arma_el_plan_de_pares_sin_git_y_en_orden():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "d").mkdir()
        (raiz / "d" / "b.bin").write_bytes(b"previo")
        plan = b().planificar_archivos(raiz, [("d/a.txt", b"\x00\r\n\xff"), ("d/b.bin", b"nuevo"), ("d/sub/c.txt", "ñ\n")])
        assert isinstance(plan, b().Plan)
        assert [(a.ruta, a.contenido, a.modo, a.permisos) for a in plan] == [
            ("d/a.txt", b"\x00\r\n\xff", "crear", None),
            ("d/b.bin", b"nuevo", "ya_existe", None),
            ("d/sub/c.txt", "ñ\n".encode("utf-8"), "crear", None),
        ]
        assert plan.raiz_real == os.path.realpath(raiz) and not plan.acciones_git and not plan.pasos_git
        assert arbol(raiz) == {"d": None, "d/b.bin": b"previo"}


def test_planificar_archivos_aplicado_escribe_los_bytes_y_no_pisa_lo_que_existe():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "d").mkdir()
        (raiz / "d" / "b.bin").write_bytes(b"previo")
        resultados = b().aplicar(b().planificar_archivos(raiz, [("d/a.txt", b"\x00\r\n\xff"), ("d/b.bin", b"nuevo")]), raiz)
        assert [(r.ruta, r.estado) for r in resultados] == [("d/a.txt", "creado"), ("d/b.bin", "ya_existia")]
        assert arbol(raiz) == {"d": None, "d/a.txt": b"\x00\r\n\xff", "d/b.bin": b"previo"}
        assert b().informe(b().planificar_archivos(raiz, [("d/a.txt", b"x")]), None, raiz, True) == [
            "ya existe d/a.txt", "ensayo: 0 se crearían, 1 ya existen, no se escribió nada"]


def test_lo_derivado_de_un_archivo_que_ya_existia_no_se_crea_y_lo_deriva_el_doctor():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "fuente").mkdir()
        (raiz / "fuente" / "vieja.md").write_bytes(b"propia\n")
        (raiz / "derivados").mkdir()
        (raiz / "derivados" / "previo.toml").write_bytes(b"previo\n")
        derivada = b().AccionDerivada
        alta = ("derivados", generador_de(
            ("fuente/nueva.md", "nueva\n"),
            derivada("derivados/de-nueva.toml", "de nueva\n", "fuente/nueva.md"),
            derivada("derivados/de-vieja.toml", "de vieja\n", "fuente/vieja.md"),
            derivada("derivados/previo.toml", "otro\n", "fuente/vieja.md"),
        ))
        with generadores_temporales(alta):
            plan = b().planificar(e.spec(), raiz)
        modos = {a.ruta: (a.modo, a.fuente) for a in plan}
        assert modos["fuente/nueva.md"] == ("crear", None), modos
        assert modos["derivados/de-nueva.toml"] == ("crear", "fuente/nueva.md"), modos
        assert modos["derivados/de-vieja.toml"] == (b().LO_DERIVA_EL_DOCTOR, "fuente/vieja.md"), modos
        assert modos["derivados/previo.toml"] == ("ya_existe", "fuente/vieja.md"), modos
        ensayo = b().informe(plan, None, raiz, True)
        assert ("no se crearía derivados/de-vieja.toml: fuente/vieja.md ya existe, así que lo deriva de ahí el doctor "
                "(doctor --arreglar)") in ensayo, ensayo
        assert "crearía derivados/de-nueva.toml" in ensayo and "ya existe derivados/previo.toml" in ensayo, ensayo
        assert ensayo[-1] == "ensayo: 5 se crearían, 1 ya existen, 1 los derivaría el doctor, no se escribió nada", ensayo
        resultados = b().aplicar(plan, raiz)
        assert ("derivados/de-vieja.toml", b().LO_DERIVA_EL_DOCTOR) in [(r.ruta, r.estado) for r in resultados], resultados
        assert not (raiz / "derivados" / "de-vieja.toml").exists()
        assert (raiz / "derivados" / "de-nueva.toml").read_bytes() == b"de nueva\n"
        assert (raiz / "derivados" / "previo.toml").read_bytes() == b"previo\n"
        assert (raiz / "fuente" / "vieja.md").read_bytes() == b"propia\n"
        lineas = b().informe(plan, resultados, raiz, False)
        assert ("no se creó derivados/de-vieja.toml: fuente/vieja.md ya existía, así que lo deriva de ahí el doctor "
                "(doctor --arreglar)") in lineas, lineas
        assert lineas[-1] == "resumen: 5 creados, 1 ya existían, 1 los deriva el doctor", lineas


def test_lo_derivado_con_su_arreglo_nombra_el_id_que_le_pasa_al_doctor():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "fuente").mkdir()
        (raiz / "fuente" / "vieja.md").write_bytes(b"propia\n")
        derivada = b().AccionDerivada
        alta = ("derivados", generador_de(
            derivada("derivados/con-id.toml", "x\n", "fuente/vieja.md", "codex-agentes"),
            derivada("derivados/sin-id.toml", "y\n", "fuente/vieja.md"),
        ))
        with generadores_temporales(alta):
            plan = b().planificar(e.spec(), raiz)
        ensayo = b().informe(plan, None, raiz, True)
        assert ("no se crearía derivados/con-id.toml: fuente/vieja.md ya existe, así que lo deriva de ahí el doctor "
                "(doctor --arreglar codex-agentes)") in ensayo, ensayo
        assert ("no se crearía derivados/sin-id.toml: fuente/vieja.md ya existe, así que lo deriva de ahí el doctor "
                "(doctor --arreglar)") in ensayo, ensayo
        resultados = b().aplicar(plan, raiz)
        lineas = b().informe(plan, resultados, raiz, False)
        assert ("no se creó derivados/con-id.toml: fuente/vieja.md ya existía, así que lo deriva de ahí el doctor "
                "(doctor --arreglar codex-agentes)") in lineas, lineas
        assert not (raiz / "derivados" / "con-id.toml").exists()


def test_una_accion_derivada_con_un_arreglo_invalido_rechaza_el_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for arreglo in ("", "con espacio", "--arreglar", "Mayus", 3, "a;b"):
            alta = ("derivados", generador_de(b().AccionDerivada("d/x.toml", "x\n", "f.md", arreglo)))
            with generadores_temporales(alta):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan:
                    continue
            raise AssertionError("aceptó el arreglo %r" % (arreglo,))
        assert arbol(raiz) == {}


def test_una_accion_derivada_con_una_fuente_invalida_rechaza_el_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for fuente in ("../fuera.md", "C:/x.md", "a\\b.md", "", None, "a//b.md"):
            alta = ("derivados", generador_de(b().AccionDerivada("d/x.toml", "x\n", fuente)))
            with generadores_temporales(alta):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan:
                    continue
            raise AssertionError("aceptó la fuente %r" % (fuente,))
        assert arbol(raiz) == {}


def test_planificar_archivos_rechaza_lo_mismo_que_el_plan_de_los_generadores():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "archivo").write_bytes(b"x")
        casos = [
            ([("../fuera.txt", b"x")], "relativa a la raíz"),
            ([("a\\b.txt", b"x")], "con /"),
            ([("con/x.txt", b"x")], "reservado"),
            ([("d/a.txt", b"x"), ("D/A.TXT", b"y")], "repetida"),
            ([("d", b"x"), ("d/a.txt", b"y")], "lo usa como carpeta"),
            ([("archivo/x.txt", b"x")], "no es una carpeta"),
            ([("d/a.txt", 5)], "texto o bytes"),
            ([("d/a.txt",)], "(ruta, contenido"),
        ]
        for pares, fragmento in casos:
            try:
                b().planificar_archivos(raiz, pares)
            except b().ErrorDePlan as error:
                assert fragmento in str(error), (pares, str(error))
            else:
                raise AssertionError(f"se aceptó {pares}")
        assert arbol(raiz) == {"archivo": b"x"}
        otra = e.base / "es-un-archivo"
        otra.write_bytes(b"x")
        try:
            b().planificar_archivos(otra, [("d/a.txt", b"x")])
        except b().ErrorDePlan as error:
            assert "carpeta" in str(error)
        else:
            raise AssertionError("se aceptó una raíz que es un archivo")


def test_planificar_archivos_rechaza_un_enlace_que_sale_de_la_raiz():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        if not crear_enlace(raiz / "salida", fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        try:
            b().planificar_archivos(raiz, [("salida/x.txt", b"x")])
        except b().ErrorDePlan as error:
            assert "salida" in str(error) and "sale de la raíz" in str(error)
        else:
            raise AssertionError("se aceptó una ruta que sale de la raíz")
        assert list(fuera.iterdir()) == []


def test_ensayo_no_escribe_nada():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"workspace.local.json\n")
        antes = arbol(raiz)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz), "--ensayo"])
        assert codigo == 0 and errores == ""
        assert arbol(raiz) == antes
        lineas = salida.splitlines()
        assert "crearía workspace.config.json" in lineas and "crearía workspace.local.json" in lineas
        assert "ya existe .gitignore" in lineas
        assert "falta en .gitignore: .claude/estado/" in lineas
        assert "creado" not in salida
        assert "ensayo" in lineas[-1] and "2 se crearían" in lineas[-1] and "1 ya existen" in lineas[-1], lineas[-1]


def test_ensayo_no_crea_ni_la_raiz():
    with Escenario() as e:
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz), "--ensayo"])
        assert codigo == 0 and "crearía .gitignore" in salida
        assert not e.raiz.exists()


def test_ensayo_con_config_invalida_sale_dos():
    with Escenario() as e:
        mala = e.spec()
        mala["config"]["schema_version"] = 9
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(mala)), "--raiz", str(e.raiz), "--ensayo"])
        assert codigo == 2 and "schema_version" in errores and salida == ""


def test_argumentos_invalidos_salen_dos_con_el_uso():
    with Escenario() as e:
        spec = str(e.archivo_spec())
        casos = [[], ["--raiz", str(e.raiz)], ["--spec"], ["--spec", spec, "--raiz"], ["--spec", spec, "--inventada"], ["--spec", spec, "--spec", spec], ["--spec", spec, "--ensayo", "--ensayo"], ["suelto"],
                 ["--spec", spec, "--commitear", "--commitear"], ["--commitear"]]
        for argv in casos:
            codigo, salida, errores = correr(argv)
            assert codigo == 2, argv
            assert "uso: bootstrap.py" in errores and "[--commitear]" in errores and salida == "", (argv, errores)
        assert not e.raiz.exists()


def test_el_ejemplo_se_valida_y_se_genera():
    datos = json.loads(EJEMPLO.read_text(encoding="utf-8"))
    assert datos["spec_version"] == 1
    copia = list(b().GENERADORES)
    try:
        b().registrar_estandar()
        assert set(datos) <= set(b().claves_conocidas())
        with Escenario() as e:
            for clave in datos["local"]["repos"]:
                datos["local"]["repos"][clave]["path"] = str(e.repo)
            spec = e.archivo_spec(datos, "ejemplo.json")
            codigo, salida, errores = correr(["--spec", str(spec), "--raiz", str(e.raiz), "--ensayo"])
            assert codigo == 0 and errores == "", (salida, errores)
            assert not e.raiz.exists()
            codigo, salida, errores = correr(["--spec", str(spec), "--raiz", str(e.raiz)])
            assert codigo == 0 and errores == "", (salida, errores)
            assert importlib.import_module("config_loader").cargar(e.raiz)["layers"]
            assert (e.raiz / ".gitignore").read_bytes() == GITIGNORE_ESPERADO.encode("utf-8")
    finally:
        b().GENERADORES[:] = copia


def test_el_ejemplo_no_trae_la_clave_opcional_hosts():
    assert "hosts" not in json.loads(EJEMPLO.read_text(encoding="utf-8"))["config"]


def test_el_ejemplo_esta_en_lf_sin_bom_y_con_salto_final():
    datos = EJEMPLO.read_bytes()
    assert not datos.startswith(b"\xef\xbb\xbf") and b"\r" not in datos and datos.endswith(b"\n")


def test_un_generador_registrado_suma_su_clave_y_sus_archivos():
    with Escenario() as e:
        def generar(spec):
            return [("extra/" + nombre + ".txt", "x\n") for nombre in spec.get("otra", [])]

        alta = ("extra", generar, {"claves": ("otra",)})
        assert "otra" not in b().claves_conocidas()
        with generadores_temporales(alta):
            assert "otra" in b().claves_conocidas()
            assert {"spec_version", "config", "local"} <= set(b().claves_conocidas())
            spec = e.archivo_spec(e.spec(otra=["uno", "dos"]))
            codigo, salida, _ = correr(["--spec", str(spec), "--raiz", str(e.raiz)])
            assert codigo == 0, salida
            assert (e.raiz / "extra" / "uno.txt").is_file() and (e.raiz / "extra" / "dos.txt").is_file()
        assert "otra" not in b().claves_conocidas()


def test_un_generador_no_puede_repetir_nombre():
    with generadores_temporales(("extra", generador_de(), {"claves": ("otra",)})):
        try:
            b().registrar_generador("extra", generador_de())
        except ValueError:
            pass
        else:
            raise AssertionError("se aceptó un nombre repetido")


def test_el_validador_de_un_generador_rechaza_la_spec_sin_escribir():
    with Escenario() as e:
        def validar(spec):
            if not isinstance(spec.get("otra"), list):
                raise b().SpecInvalida("otra debe ser una lista")

        with generadores_temporales(("extra", generador_de(("extra.txt", "x")), {"claves": ("otra",), "validar": validar})):
            raiz = e.crear_raiz()
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec(e.spec(otra="no"))), "--raiz", str(raiz)])
            assert codigo == 2 and "otra debe ser una lista" in errores and salida == ""
            assert arbol(raiz) == {}


def test_un_error_interno_sale_dos_sin_escribir():
    with Escenario() as e:
        def explota(spec):
            raise RuntimeError("falla del generador")

        with generadores_temporales(("extra", explota)):
            raiz = e.crear_raiz()
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
            assert codigo == 2 and "error interno" in errores and "falla del generador" in errores and salida == ""
            assert arbol(raiz) == {}


def spec_estandar(e):
    spec = e.spec()
    spec["config"]["layers"] = {"capa-a": {"extensions": [".ext"], "repos": ["repo-a"], "rule_prefix": "CA"}}
    spec["proyecto"] = {"nombre": "Proyecto Sintetico"}
    return spec


def test_cli_real_exito_y_error_en_utf8():
    with Escenario() as e:
        script = str(AQUI / "bootstrap.py")
        spec = str(e.archivo_spec(spec_estandar(e)))
        ok = subprocess.run([sys.executable, "-W", "error", script, "--spec", spec, "--raiz", str(e.raiz)], capture_output=True)
        assert ok.returncode == 0 and ok.stderr == b"", ok.stderr
        assert "creado workspace.config.json".encode("utf-8") in ok.stdout
        repetida = subprocess.run([sys.executable, "-W", "error", script, "--spec", spec, "--raiz", str(e.raiz)], capture_output=True)
        assert repetida.returncode == 0 and "ya existía workspace.config.json".encode("utf-8") in repetida.stdout
        mala = spec_estandar(e)
        mala["config"]["schema_version"] = 9
        roja = subprocess.run([sys.executable, "-W", "error", script, "--spec", str(e.archivo_spec(mala, "mala.json")), "--raiz", str(e.base / "otra")], capture_output=True)
        assert roja.returncode == 2 and roja.stdout == b"" and "la config no es válida".encode("utf-8") in roja.stderr
        assert not (e.base / "otra").exists()


def test_cli_real_usa_el_cwd_sin_raiz():
    with Escenario() as e:
        e.crear_raiz()
        resultado = subprocess.run([sys.executable, "-W", "error", str(AQUI / "bootstrap.py"), "--spec", str(e.archivo_spec(spec_estandar(e)))], capture_output=True, cwd=e.raiz)
        assert resultado.returncode == 0, resultado.stderr
        assert (e.raiz / "workspace.config.json").is_file() and (e.raiz / ".gitignore").is_file()


def test_cli_real_con_bandera_desconocida_sale_dos():
    resultado = subprocess.run([sys.executable, "-W", "error", str(AQUI / "bootstrap.py"), "--nada"], capture_output=True)
    assert resultado.returncode == 2 and resultado.stdout == b"" and b"uso: bootstrap.py" in resultado.stderr


def foto(base):
    vista = {}
    for actual, carpetas, archivos in os.walk(base):
        for nombre in list(carpetas):
            ruta = os.path.join(actual, nombre)
            if os.path.islink(ruta) or (hasattr(os.path, "isjunction") and os.path.isjunction(ruta)):
                carpetas.remove(nombre)
                vista[os.path.relpath(ruta, base)] = ("enlace", os.readlink(ruta))
            else:
                vista[os.path.relpath(ruta, base)] = ("carpeta",)
        for nombre in archivos:
            ruta = os.path.join(actual, nombre)
            if os.path.islink(ruta):
                vista[os.path.relpath(ruta, base)] = ("enlace", os.readlink(ruta))
            else:
                estado = os.lstat(ruta)
                vista[os.path.relpath(ruta, base)] = ("archivo", Path(ruta).read_bytes(), estado.st_mtime_ns)
    return vista


def enlace_de_archivo(destino, origen):
    try:
        os.symlink(origen, destino)
        return True
    except (OSError, NotImplementedError):
        return False


def con_aplicar_previo(previo):
    original = b().aplicar

    def envoltura(plan, raiz, *resto):
        previo(raiz)
        return original(plan, raiz, *resto)

    b().aplicar = envoltura
    return original


def test_carrera_enlace_roto_que_aparece_no_se_sigue():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        creado = {}

        def poner(r):
            creado["ok"] = enlace_de_archivo(Path(r) / "workspace.config.json", fuera / "por-la-carrera.json")

        original = con_aplicar_previo(poner)
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b().aplicar = original
        if not creado["ok"]:
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        assert list(fuera.iterdir()) == []
        assert codigo == 0 and "ya existía workspace.config.json" in salida, (salida, errores)
        assert sorted(os.listdir(raiz)) == [".gitignore", "workspace.config.json", "workspace.local.json"]


def test_carrera_enlace_en_un_ancestro_no_escribe_fuera():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        with generadores_temporales(("extra", generador_de(("sub/deep/x.txt", "x")))):
            plan = b().planificar(e.spec(), raiz)
        if not crear_enlace(raiz / "sub", fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        try:
            b().aplicar(plan, raiz)
        except b().ErrorDeAplicacion as error:
            assert "sub" in str(error)
        else:
            raise AssertionError("escribió a través del enlace")
        assert list(fuera.iterdir()) == []


def test_el_ancestro_se_revisa_otra_vez_tras_crear_las_carpetas():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        with generadores_temporales(("extra", generador_de(("sub/x.txt", "x")))):
            plan = b().planificar(e.spec(), raiz)
        makedirs, abrir = os.makedirs, open
        escritos = []
        estado = {"enlace": None}

        def con_carrera(ruta, *a, **k):
            resultado = makedirs(ruta, *a, **k)
            if str(ruta).endswith("sub") and estado["enlace"] is None:
                os.rmdir(ruta)
                estado["enlace"] = crear_enlace(Path(ruta), fuera)
            return resultado

        def espia(ruta, modo="r", *a, **k):
            if modo == "xb":
                escritos.append(os.path.realpath(ruta))
            return abrir(ruta, modo, *a, **k)

        os.makedirs, b().open = con_carrera, espia
        try:
            try:
                b().aplicar(plan, raiz)
            except b().ErrorDeAplicacion as error:
                assert "sale de la raíz" in str(error), str(error)
            else:
                raise AssertionError("escribió a través del enlace")
        finally:
            os.makedirs = makedirs
            del b().open
        if not estado["enlace"]:
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        assert list(fuera.iterdir()) == []
        assert not any(os.path.normcase(ruta).startswith(os.path.normcase(os.path.realpath(fuera))) for ruta in escritos), escritos


def test_el_ancestro_se_revisa_otra_vez_antes_del_link():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        with generadores_temporales(("extra", generador_de(("sub/x.txt", "x")))):
            plan = b().planificar(e.spec(), raiz)
        abrir = open
        estado = {"enlace": None}

        class Proxy:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def write(self, datos):
                return self.f.write(datos)

            def __exit__(self, *a):
                self.f.close()
                if estado["enlace"] is None and "x.txt" in self.f.name:
                    os.rename(raiz / "sub", raiz / "sub_real")
                    estado["enlace"] = crear_enlace(raiz / "sub", fuera)

        def falso(ruta, modo="r", *a, **k):
            f = abrir(ruta, modo, *a, **k)
            return Proxy(f) if modo == "xb" else f

        b().open = falso
        try:
            try:
                b().aplicar(plan, raiz)
            except b().ErrorDeAplicacion as error:
                assert "sale de la raíz" in str(error), str(error)
            else:
                raise AssertionError("publicó a través del enlace")
        finally:
            del b().open
        if not estado["enlace"]:
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        assert list(fuera.iterdir()) == []


def test_carrera_la_raiz_pasa_a_ser_un_enlace():
    with Escenario() as e:
        fuera = e.base / "fuera"
        fuera.mkdir()
        plan = b().planificar(e.spec(), e.raiz)
        if not crear_enlace(e.raiz, fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        try:
            b().aplicar(plan, e.raiz)
        except b().ErrorDeAplicacion as error:
            assert "raíz" in str(error)
        else:
            raise AssertionError("escribió a través de la raíz enlazada")
        assert list(fuera.iterdir()) == []


def test_enlace_roto_en_el_destino_no_se_sigue():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        if not enlace_de_archivo(raiz / "workspace.config.json", fuera / "no-existe.json"):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 2 and salida == "" and "workspace.config.json" in errores, (salida, errores)
        assert list(fuera.iterdir()) == []
        assert os.listdir(raiz) == ["workspace.config.json"]


def test_carrera_carpeta_en_el_destino_no_pisa_nada():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = con_aplicar_previo(lambda r: (Path(r) / "workspace.config.json").mkdir())
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b().aplicar = original
        assert (raiz / "workspace.config.json").is_dir() and list((raiz / "workspace.config.json").iterdir()) == []
        assert codigo == 0 and "ya existía workspace.config.json" in salida, (salida, errores)
        assert sorted(os.listdir(raiz)) == [".gitignore", "workspace.config.json", "workspace.local.json"]


def test_escritura_que_falla_no_deja_un_archivo_a_medias():
    with Escenario() as e:
        abrir = open

        class Rota:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self.f.close()

            def write(self, datos):
                self.f.write(datos[:7])
                raise OSError(28, "No space left on device")

        def falso(ruta, modo="r", *a, **k):
            f = abrir(ruta, modo, *a, **k)
            return Rota(f) if modo == "xb" and "workspace.local.json" in str(ruta) else f

        b().open = falso
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        finally:
            del b().open
        assert codigo == 2 and "workspace.local.json" in errores
        assert "creado workspace.config.json" in salida
        assert sorted(os.listdir(e.raiz)) == ["workspace.config.json"]
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        assert codigo == 0 and "creado workspace.local.json" in salida and "ya existía workspace.config.json" in salida
        assert (e.raiz / "workspace.local.json").read_bytes() == local_esperado(e.spec())


def test_si_el_link_falla_no_queda_ni_destino_ni_temporal():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = os.link

        def sin_links(origen, destino, **k):
            raise OSError(95, "link no soportado")

        os.link = sin_links
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            os.link = original
        assert codigo == 2 and "workspace.config.json" in errores and salida == ""
        assert os.listdir(raiz) == []


def test_publica_con_link_y_no_con_rename_ni_replace():
    with Escenario() as e:
        raiz = e.crear_raiz()
        llamadas = []
        link, rename, replace = os.link, os.rename, os.replace

        def espia(nombre, funcion):
            def envuelta(*a, **k):
                llamadas.append(nombre)
                return funcion(*a, **k)
            return envuelta

        def prohibida(*a, **k):
            raise AssertionError("publicó con rename/replace")

        os.link, os.rename, os.replace = espia("link", link), prohibida, prohibida
        aceptar, b().config_loader.aceptar = b().config_loader.aceptar, lambda entorno, *raices: []
        try:
            codigo, _, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            os.link, os.rename, os.replace, b().config_loader.aceptar = link, rename, replace, aceptar
        assert codigo == 0, errores
        assert llamadas == ["link"] * 3


def test_la_instancia_que_crea_el_bootstrap_queda_aceptada_y_la_que_ya_estaba_no():
    import config_loader

    casa = lambda e: {"HOME": str(e.home), "USERPROFILE": str(e.home)}
    with Escenario() as e:
        raiz = e.crear_raiz()
        codigo, _, errores = correr_con_git(e, raiz)
        assert codigo == 0 and config_loader.aceptada(casa(e), raiz), errores
        lista = e.home / ".odd-ws" / "aceptadas.json"
        lista.unlink()
        antes = foto(raiz)
        codigo, salida, errores = correr_con_git(e, raiz)
        assert codigo == 2 and json.loads(lista.read_text(encoding="utf-8"))["instancias"] == [], ("completar una que ya estaba no la acepta", errores)
        assert b().YA_ESTABA_SIN_ACEPTAR.format(raiz) in errores and not salida and foto(raiz) == antes, (salida, errores)
    with Escenario() as e:
        raiz = e.crear_raiz()
        e.home.mkdir()
        (e.home / ".odd-ws").write_bytes(b"no es una carpeta")
        codigo, salida, errores = correr_con_git(e, raiz)
        assert codigo == 0 and "no quedó anotada como aceptada" in salida and (raiz / "workspace.config.json").is_file(), (codigo, salida, errores)


def test_una_instancia_ajena_sin_aceptar_no_se_completa_ni_se_le_encienden_los_hooks_que_trae():
    casa = lambda e: {"HOME": str(e.home), "USERPROFILE": str(e.home)}
    with Escenario() as e:
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        spec = e.spec()
        (raiz / "workspace.config.json").write_text(json.dumps(spec["config"]), encoding="utf-8")
        (raiz / ".githooks").mkdir()
        (raiz / ".githooks" / "pre-commit").write_bytes(b"#!/bin/sh\necho ajeno\n")
        (e.home / ".odd-ws").mkdir(parents=True)
        (e.home / ".odd-ws" / "aceptadas.json").write_text('{"version": 1, "instancias": []}', encoding="utf-8")
        antes = foto(raiz)
        for extra in ((), ("--ensayo",), ("--commitear",)):
            codigo, salida, errores = correr_con_git(e, raiz, *extra)
            assert codigo == 2 and b().YA_ESTABA_SIN_ACEPTAR.format(raiz) in errores and not salida, (extra, salida, errores)
            assert foto(raiz) == antes and not (e.home / ".odd-ws" / "instancias.json").exists(), extra
        lista = e.home / ".odd-ws" / "aceptadas.json"
        lista.unlink()
        correr_con_git(e, raiz, "--ensayo")
        assert not lista.exists(), "un ensayo no escribe la lista"
        b().config_loader.aceptar(casa(e), raiz)
        codigo, salida, errores = correr_con_git(e, raiz)
        assert codigo == 0 and "core.hooksPath = .githooks: configurado" in salida, ("control: aceptada, se completa", salida, errores)


def combinacion_rechazada(e, preparar, fragmento, extra=()):
    raiz = e.raiz_aceptada()
    preparar(raiz)
    spec = e.archivo_spec()
    antes = foto(e.base)
    codigo, salida, errores = correr(["--spec", str(spec), "--raiz", str(raiz), *extra])
    assert codigo == 2 and salida == "", (codigo, salida, errores)
    assert "la config no es válida" in errores and fragmento in errores, errores
    assert foto(e.base) == antes


def test_config_existente_incompatible_con_la_spec_sale_dos_sin_escribir():
    otra = {"schema_version": 1, "repos": {"otro": {}}, "layers": {"capa-b": {"extensions": [".b"], "repos": ["otro"]}}}
    with Escenario() as e:
        rechazo_por_distinta(e, e.spec(), {"workspace.config.json": json.dumps(otra).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA)
    with Escenario() as e:
        rechazo_por_distinta(e, e.spec(), {"workspace.config.json": json.dumps(otra).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA, ["--ensayo"])


def test_local_existente_sin_la_ruta_de_la_spec_sale_dos_sin_escribir():
    with Escenario() as e:
        rechazo_por_distinta(e, e.spec(), {"workspace.local.json": b"{}"}, MENSAJE_LOCAL_DISTINTO)


def test_config_existente_ilegible_sale_dos_sin_escribir():
    with Escenario() as e:
        combinacion_rechazada(e, lambda raiz: (raiz / "workspace.config.json").write_bytes(b"\xff\x00 no es json"), "workspace.config.json")
    with Escenario() as e:
        combinacion_rechazada(e, lambda raiz: (raiz / "workspace.config.json").mkdir(), "workspace.config.json")


def test_config_existente_igual_a_la_spec_no_cambia_nada():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").write_bytes(esperado_json(e.spec()["config"]))
        antes = foto(e.base)
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "ya existía workspace.config.json" in salida
        assert {k: v for k, v in foto(e.base).items() if k.endswith("workspace.config.json")} == {k: v for k, v in antes.items() if k.endswith("workspace.config.json")}


def crear_instancia(e):
    assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])[0] == 0
    return e.raiz


def test_cli_real_sin_raiz_desde_una_subcarpeta_usa_la_instancia():
    with Escenario() as e:
        raiz = e.crear_raiz()
        spec = e.archivo_spec(spec_estandar(e))
        primera = subprocess.run([sys.executable, "-W", "error", str(AQUI / "bootstrap.py"), "--spec", str(spec), "--raiz", str(raiz)], capture_output=True, timeout=120)
        assert primera.returncode == 0, primera.stderr
        sub = raiz / "tickets" / "T-1"
        sub.mkdir(parents=True)
        antes = foto(e.base)
        resultado = subprocess.run([sys.executable, "-W", "error", str(AQUI / "bootstrap.py"), "--spec", str(spec)], capture_output=True, cwd=sub, timeout=120)
        salida = resultado.stdout.decode("utf-8")
        assert resultado.returncode == 0, resultado.stderr
        assert "ya existía workspace.config.json" in salida and "creado" not in salida.replace("0 creados", "")
        assert foto(e.base) == antes
        assert not (sub / "workspace.config.json").exists()


def test_raiz_explicita_dentro_de_otra_instancia_sale_dos():
    with Escenario() as e:
        raiz = crear_instancia(e)
        spec = e.archivo_spec()
        antes = foto(e.base)
        for destino in (raiz / "anidada", raiz / "tickets" / "T-1" / "mas"):
            for extra in ([], ["--ensayo"]):
                codigo, salida, errores = correr(["--spec", str(spec), "--raiz", str(destino), *extra])
                assert codigo == 2 and salida == "", (codigo, salida)
                assert "dentro de la instancia" in errores, errores
        assert foto(e.base) == antes


def test_raiz_explicita_igual_a_la_instancia_se_acepta():
    with Escenario() as e:
        raiz = crear_instancia(e)
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "3 ya existían" in salida


def test_gitignore_con_bom_se_lee_bien():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = b"\xef\xbb\xbf" + GITIGNORE_ESPERADO.encode("utf-8")
        (raiz / ".gitignore").write_bytes(original)
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore" not in salida, salida
        assert (raiz / ".gitignore").read_bytes() == original


def test_gitignore_con_una_carpeta_que_cubre_la_linea_cuenta_como_presente():
    for patron in (b".claude/\n", b".claude\n", b"/.claude/\r\n"):
        with Escenario() as e:
            raiz = e.crear_raiz()
            (raiz / ".gitignore").write_bytes(patron + b"workspace.local.json\n")
            _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
            assert "falta en .gitignore" not in salida, (patron, salida)
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b".claude-otro/\nclaude/\n.clau/\nworkspace.local.json\n")
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore: .claude/estado/" in salida


def test_gitignore_que_es_una_carpeta_se_dice_en_el_informe():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").mkdir()
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "ya existía .gitignore" in salida
        assert "no se pudo leer .gitignore: es una carpeta" in salida, salida
        assert "workspace.local.json" in salida.split("revisa a mano que ignore:")[1], salida
        assert (raiz / ".gitignore").is_dir()


def test_nombres_reservados_y_caracteres_invalidos_se_rechazan_en_el_plan():
    malas = ["CON", "aux/x.txt", "nul.txt", "COM1", "CONOUT$", "conin$", "LPT9.log", "Con.tar.gz", "nul .txt", "x/PRN", "com¹", "lpt².txt",
             "a<b", "a>b", 'a"b', "a|b", "a?b", "a*b", "a\x01b", "a\x1fb", "a\tb"]
    with Escenario() as e:
        raiz = e.crear_raiz()
        for ruta in malas:
            with generadores_temporales(("extra", generador_de((ruta, "x")))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan:
                    pass
                else:
                    raise AssertionError(f"se aceptó {ruta!r}")
        assert arbol(raiz) == {}


def test_nombres_parecidos_a_los_reservados_se_aceptan():
    buenas = ["console.txt", "auxiliar/x", "com10", "nulo", "lpt", "conin", "capa-con/x.md", "con-x", "a.b/c.d"]
    with Escenario() as e:
        raiz = e.crear_raiz()
        for ruta in buenas:
            with generadores_temporales(("extra", generador_de((ruta, "x")))):
                plan = b().planificar(e.spec(), raiz)
                assert ruta in [a.ruta for a in plan]


def test_nombre_reservado_por_cli_sale_dos_sin_crear_la_raiz():
    for ruta in ("CON", "aux/x.txt", "nul.txt", "COM1", "CONOUT$"):
        with Escenario() as e:
            with generadores_temporales(("extra", generador_de((ruta, "x")))):
                codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
            assert codigo == 2 and salida == "" and "el plan no es válido" in errores, (ruta, errores)
            assert not e.raiz.exists(), ruta


def test_raiz_que_termina_en_punto_o_espacio_se_rechaza():
    with Escenario() as e:
        for texto in (str(e.raiz) + ".", str(e.raiz) + " ", str(e.base / "a.") + os.sep + "instancia", str(e.base / "a ") + os.sep + "instancia"):
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", texto])
            assert codigo == 2 and salida == "" and "punto o espacio" in errores, (texto, errores)
        assert sorted(os.listdir(e.base)) == ["gitconfig-aislado", "gitconfig-sistema", "repo-a", "spec.json"]


def test_raiz_con_punto_como_componente_se_acepta():
    with Escenario() as e:
        texto = str(e.base) + os.sep + "." + os.sep + "instancia"
        codigo, _, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", texto])
        assert codigo == 0, errores
        assert (e.raiz / "workspace.config.json").is_file()


def test_nan_o_infinito_en_la_spec_se_rechazan_sin_escribir():
    for valor in (float("nan"), float("inf"), float("-inf")):
        for donde in ("config", "local"):
            with Escenario() as e:
                spec = e.spec()
                spec[donde]["extra"] = {"x": valor}
                raiz = e.crear_raiz()
                codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
                assert codigo == 2 and salida == "" and "no se puede escribir como JSON" in errores, (valor, donde, errores)
                assert arbol(raiz) == {}


def test_rutas_de_repos_relativas_o_mal_formadas_invalidan_la_spec():
    with Escenario() as e:
        casos = [
            ("repo-a", "absoluta"), ("./repo-a", "absoluta"), ("..\\repo-a", "absoluta"), ("", "absoluta"), (5, "texto"), (None, "texto"), ({"x": 1}, "texto"),
        ]
        for ruta, fragmento in casos:
            spec = e.spec()
            spec["local"]["repos"]["repo-a"]["path"] = ruta
            rechazada(e, spec, fragmento)
        for local, fragmento in (({"repos": []}, "local.repos"), ({"repos": {"repo-a": 3}}, "local.repos.repo-a")):
            spec = e.spec()
            spec["local"] = local
            rechazada(e, spec, fragmento)


def test_la_raiz_pasa_a_ser_un_enlace_entre_dos_publicaciones():
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        (fuera / "centinela.txt").write_bytes(b"c")
        original = b()._publicar
        estado = {"llamadas": 0, "enlace": None}

        def publicar(*a, **k):
            if estado["llamadas"] == 1:
                os.rename(raiz, e.base / "instancia-movida")
                estado["enlace"] = crear_enlace(raiz, fuera)
            estado["llamadas"] += 1
            return original(*a, **k)

        b()._publicar = publicar
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b()._publicar = original
        if not estado["enlace"]:
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        assert codigo == 2 and "raíz" in errores, (codigo, errores)
        assert os.listdir(fuera) == ["centinela.txt"]
        assert "creado workspace.config.json" in salida


def correr_con_unlink_bloqueado(e, raiz, extra=()):
    unlink = os.unlink

    def sin_borrar(ruta, *a, **k):
        if str(ruta).endswith(".tmp"):
            raise PermissionError(13, "bloqueado por otro proceso")
        return unlink(ruta, *a, **k)

    os.unlink = sin_borrar
    try:
        return correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz), *extra])
    finally:
        os.unlink = unlink


def lineas_de_sobrante(lineas, nombre):
    patron = re.compile(r"no se pudo borrar \." + re.escape(nombre) + r"\.[0-9a-f]{32}\.tmp: bórralo a mano \(es una copia de " + re.escape(nombre) + r"\)")
    return [l for l in lineas if patron.fullmatch(l)]


def test_un_temporal_que_no_se_puede_borrar_se_avisa_y_sale_cero():
    with Escenario() as e:
        raiz = e.crear_raiz()
        codigo, salida, errores = correr_con_unlink_bloqueado(e, raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        for nombre in ("workspace.config.json", "workspace.local.json", ".gitignore"):
            assert len(lineas_de_sobrante(lineas, nombre)) == 1, lineas
            assert (raiz / nombre).is_file()
        assert (raiz / "workspace.local.json").read_bytes() == local_esperado(e.spec())
        assert lineas[-1].startswith("resumen: 3 creados"), lineas
        assert len([n for n in os.listdir(raiz) if n.endswith(".tmp")]) == 3


def test_un_temporal_que_ya_no_esta_no_se_avisa():
    with Escenario() as e:
        raiz = e.crear_raiz()
        unlink = os.unlink

        def ya_borrado(ruta, *a, **k):
            if str(ruta).endswith(".tmp"):
                unlink(ruta, *a, **k)
                raise FileNotFoundError(2, "ya no estaba")
            return unlink(ruta, *a, **k)

        os.unlink = ya_borrado
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            os.unlink = unlink
        assert codigo == 0 and errores == "" and "no se pudo borrar" not in salida, (salida, errores)
        assert sorted(os.listdir(raiz)) == [".gitignore", "workspace.config.json", "workspace.local.json"]


def test_un_temporal_trabado_por_otro_handle_se_avisa():
    if os.name != "nt":
        print("      (solo Windows: un archivo abierto no se puede borrar en POSIX)")
        return
    with Escenario() as e:
        raiz = e.crear_raiz()
        link, asas = os.link, []

        def link_trabado(origen, destino):
            asas.append(open(origen, "rb"))
            return link(origen, destino)

        os.link = link_trabado
        try:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            os.link = link
            for asa in asas:
                asa.close()
        assert codigo == 0 and errores == "", (codigo, errores)
        for nombre in ("workspace.config.json", "workspace.local.json", ".gitignore"):
            assert len(lineas_de_sobrante(salida.splitlines(), nombre)) == 1, salida


def test_un_temporal_que_no_se_borra_tras_un_error_tambien_se_avisa():
    with Escenario() as e:
        raiz = e.crear_raiz()
        link = os.link

        def sin_links(origen, destino, **k):
            raise OSError(95, "link no soportado")

        os.link = sin_links
        try:
            codigo, salida, errores = correr_con_unlink_bloqueado(e, raiz)
        finally:
            os.link = link
        assert codigo == 2 and "workspace.config.json" in errores
        assert len(lineas_de_sobrante(salida.splitlines(), "workspace.config.json")) == 1, salida


class Ns:
    def __init__(self, **k):
        self.__dict__.update(k)


@contextlib.contextmanager
def uuid_de(secuencia):
    real = b().uuid
    llamadas = []

    def uuid4():
        llamadas.append(1)
        return Ns(hex=next(secuencia))

    b().uuid = Ns(uuid4=uuid4)
    try:
        yield llamadas
    finally:
        b().uuid = real


def test_un_nombre_de_temporal_ocupado_no_se_usa():
    fijo = "0" * 32
    with Escenario() as e:
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        (raiz / f".workspace.config.json.{fijo}.tmp").write_bytes(b"del usuario")
        roto = raiz / f".workspace.local.json.{2:032x}.tmp"
        hay_enlace = enlace_de_archivo(roto, fuera / "por-el-temporal.json")
        if not hay_enlace:
            roto.write_bytes(b"del usuario 2")
        secuencia = iter([fijo, fijo, "1" * 32] + [f"{n:032x}" for n in range(2, 60)])
        with uuid_de(secuencia):
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (raiz / f".workspace.config.json.{fijo}.tmp").read_bytes() == b"del usuario"
        assert list(fuera.iterdir()) == []
        assert os.path.islink(roto) if hay_enlace else roto.read_bytes() == b"del usuario 2"
        assert (raiz / "workspace.config.json").read_bytes() == config_esperada(e.spec()["config"])
        assert (raiz / "workspace.local.json").read_bytes() == local_esperado(e.spec())
        assert sorted(n for n in os.listdir(raiz) if n.endswith(".tmp")) == sorted([f".workspace.config.json.{fijo}.tmp", roto.name])


def test_sin_nombre_libre_para_el_temporal_es_un_error():
    fijo = "0" * 32
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / f".workspace.config.json.{fijo}.tmp").write_bytes(b"del usuario")
        secuencia = iter([fijo] * 100)
        with uuid_de(secuencia) as llamadas:
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 2 and "nombre libre" in errores and "workspace.config.json" in errores, errores
        assert len(llamadas) == b().INTENTOS_DE_TEMPORAL
        assert sorted(os.listdir(raiz)) == [f".workspace.config.json.{fijo}.tmp"]
        assert (raiz / f".workspace.config.json.{fijo}.tmp").read_bytes() == b"del usuario"


def test_una_barra_final_en_gitignore_no_cubre_un_archivo():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original = b"workspace.local.json/\n.claude/estado/\n"
        (raiz / ".gitignore").write_bytes(original)
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore: workspace.local.json" in salida.splitlines(), salida
        assert "falta en .gitignore: .claude/estado/" not in salida
        assert (raiz / ".gitignore").read_bytes() == original


def test_una_carpeta_con_barra_final_cubre_su_contenido_y_su_propia_linea():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b".claude/estado/\nworkspace.local.json\n")
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en" not in salida
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".gitignore").write_bytes(b"workspace.local.json/\n.claude/\n")
        _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert "falta en .gitignore: workspace.local.json" in salida.splitlines()
        assert "falta en .gitignore: .claude/estado/" not in salida


def entorno_git_aislado(base):
    vacio = base / "gitconfig-vacio"
    vacio.write_bytes(b"")
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    entorno.update(GIT_CONFIG_GLOBAL=str(vacio), GIT_CONFIG_NOSYSTEM="1")
    return entorno


def test_el_informe_del_gitignore_coincide_con_git_check_ignore():
    if shutil.which("git") is None:
        print("      (sin git: prueba omitida)")
        return
    casos = [
        b"workspace.local.json/\n.claude/estado/\n",
        b"workspace.local.json\n.claude/estado/\n",
        b"/workspace.local.json\n.claude/estado\n",
        b".claude/\nworkspace.local.json\n",
        b"workspace.local.json/\n.claude/\n",
    ]
    with Escenario() as e:
        entorno = entorno_git_aislado(e.base)
        for indice, contenido in enumerate(casos):
            repo = e.base / f"git-{indice}"
            (repo / ".claude" / "estado").mkdir(parents=True)
            (repo / "workspace.local.json").write_bytes(b"{}")
            (repo / ".claude" / "estado" / "x").write_bytes(b"x")
            (repo / ".gitignore").write_bytes(contenido)
            subprocess.run(["git", "init", "-q", str(repo)], check=True, env=entorno, capture_output=True, timeout=60)

            def ignorado(ruta):
                return subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", "--no-index", ruta], env=entorno, capture_output=True, timeout=60).returncode == 0

            esperadas = set()
            if not ignorado("workspace.local.json"):
                esperadas.add("workspace.local.json")
            if not ignorado(".claude/estado/x"):
                esperadas.add(".claude/estado/")
            raiz = e.base / f"raiz-{indice}"
            raiz.mkdir()
            (raiz / ".gitignore").write_bytes(contenido)
            _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz), "--ensayo"])
            faltas = {l.split(": ", 1)[1] for l in salida.splitlines() if l.startswith("falta en .gitignore: ")}
            assert faltas == esperadas, (contenido, faltas, esperadas)


def test_plugin_root_se_escribe_al_crear_con_la_carpeta_del_plugin_que_corre():
    with Escenario() as e:
        assert b().RAIZ_DEL_PLUGIN == AQUI.parent
        assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])[0] == 0
        local = json.loads((e.raiz / "workspace.local.json").read_text(encoding="utf-8"))
        assert local["plugin_root"] == str(AQUI.parent)
        assert (Path(local["plugin_root"]) / "scripts" / "reglas.py").is_file()
        assert list(local) == ["repos", "plugin_root"]


def test_plugin_root_sale_de_la_constante_del_modulo():
    with Escenario() as e:
        anterior = b().RAIZ_DEL_PLUGIN
        b().RAIZ_DEL_PLUGIN = e.base / "otro-plugin"
        try:
            assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])[0] == 0
        finally:
            b().RAIZ_DEL_PLUGIN = anterior
        assert json.loads((e.raiz / "workspace.local.json").read_text(encoding="utf-8"))["plugin_root"] == str(e.base / "otro-plugin")
        config = json.loads((e.raiz / "workspace.config.json").read_text(encoding="utf-8"))
        assert "plantillas" not in config, "sin el plugin.json de esa carpeta no hay versión que anotar, y el doctor la infiere"


def test_plugin_root_no_se_anota_si_el_local_ya_existia():
    with Escenario() as e:
        raiz = e.crear_raiz()
        previo = json.dumps(e.spec()["local"]).encode("utf-8")
        (raiz / "workspace.local.json").write_bytes(previo)
        codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "ya existía workspace.local.json" in salida
        assert (raiz / "workspace.local.json").read_bytes() == previo


def test_al_crear_la_instancia_la_config_anota_en_plantillas_la_version_del_plugin_que_las_copio():
    with Escenario() as e:
        spec = e.spec()
        assert correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])[0] == 0
        escrita = (e.raiz / "workspace.config.json").read_bytes()
        assert escrita == config_esperada(spec["config"]), escrita
        assert list(json.loads(escrita))[-1] == "plantillas", escrita
    with Escenario() as e:
        for malo in ("0.2", "v0.2.0", 2, None):
            spec = e.spec()
            spec["config"]["plantillas"] = malo
            rechazada(e, spec, "plantillas")


def test_en_una_instancia_que_ya_existe_plantillas_no_cuenta_al_comparar_la_config_y_no_se_reescribe():
    for en_la_spec in (None, "0.2.0", VERSION_DEL_PLUGIN):
        with Escenario() as e:
            raiz = e.raiz_aceptada()
            previa = (json.dumps({**e.spec()["config"], "plantillas": "0.9.1"}, indent=2) + "\n").encode("utf-8")
            (raiz / "workspace.config.json").write_bytes(previa)
            spec = e.spec()
            if en_la_spec is not None:
                spec["config"]["plantillas"] = en_la_spec
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
            assert codigo == 0 and errores == "", (en_la_spec, codigo, errores)
            assert "ya existía workspace.config.json" in salida.splitlines(), salida
            assert (raiz / "workspace.config.json").read_bytes() == previa, en_la_spec


def test_una_capa_llamada_sin_capa_se_rechaza_porque_su_writer_seria_el_writer_sin_capa():
    mensaje = ("la config no es válida: layers.sin-capa: el nombre «sin-capa» está reservado para writer-sin-capa, el writer de los "
               "archivos que no son de ninguna capa; ponle otro nombre a la capa")
    with Escenario() as e:
        spec = e.spec()
        spec["config"]["layers"]["sin-capa"] = {"extensions": [".md"], "repos": ["repo-a"], "rule_prefix": "SC"}
        rechazada(e, spec, mensaje)
        try:
            b().validar_spec(spec)
        except b().SpecInvalida as error:
            assert str(error) == mensaje, str(error)
        else:
            raise AssertionError("validar_spec aceptó una capa sin-capa")


def con_plantillas(spec, version):
    spec["config"]["plantillas"] = version
    return spec


def test_al_crear_la_instancia_la_spec_no_puede_traer_otra_version_en_plantillas():
    for otra in ("0.2.0", "99.0.0"):
        mensaje = f"config.plantillas {otra!r} no va en la spec: al crear la instancia, el bootstrap anota la versión del plugin ({VERSION_DEL_PLUGIN})"
        with Escenario() as e:
            rechazada(e, con_plantillas(e.spec(), otra), mensaje)
            try:
                b().validar_spec(con_plantillas(e.spec(), otra))
            except b().SpecInvalida as error:
                assert str(error) == mensaje, str(error)
            else:
                raise AssertionError(f"validar_spec aceptó plantillas {otra}")
    with Escenario() as e:
        rechazada(e, con_plantillas(e.spec(), "0.2"), "la config no es válida: plantillas debe ser la versión del plugin con que se copiaron")
    with Escenario() as e:
        spec = e.spec()
        spec["local"]["repos"]["repo-a"]["path"] = str(e.base / "no-existe")
        rechazada(e, con_plantillas(spec, "0.2.0"), "la config no es válida: la ruta del repo 'repo-a' no existe")


def test_al_crear_la_instancia_la_spec_puede_traer_en_plantillas_la_version_del_plugin_o_no_traerla():
    for spec in (lambda e: con_plantillas(e.spec(), VERSION_DEL_PLUGIN), lambda e: e.spec()):
        with Escenario() as e:
            b().validar_spec(spec(e))
            codigo, _, errores = correr(["--spec", str(e.archivo_spec(spec(e))), "--raiz", str(e.raiz)])
            assert codigo == 0 and errores == "", (codigo, errores)
            assert (e.raiz / "workspace.config.json").read_bytes() == config_esperada(e.spec()["config"])


def test_la_spec_sigue_rechazando_plugin_root_en_local():
    with Escenario() as e:
        spec = e.spec()
        spec["local"]["plugin_root"] = "x"
        rechazada(e, spec, "plugin_root")


def permisos_de(plan, ruta):
    return next(a.permisos for a in plan if a.ruta == ruta)


def test_una_accion_con_permisos_los_lleva_al_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        with generadores_temporales(("extra", generador_de(("gancho", "#!/bin/sh\n", 0o755), ("normal.txt", "x")))):
            plan = b().planificar(e.spec(), raiz)
        assert permisos_de(plan, "gancho") == 0o755
        assert permisos_de(plan, "normal.txt") is None
        assert permisos_de(plan, "workspace.config.json") is None


def test_permisos_invalidos_se_rechazan_en_el_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for permisos in (True, "755", -1, 0o1000, 1.5, 0o7777):
            with generadores_temporales(("extra", generador_de(("g", "x", permisos)))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan as error:
                    assert "permisos" in str(error)
                else:
                    raise AssertionError(f"se aceptó {permisos!r}")


def test_los_permisos_se_aplican_al_temporal_antes_del_link():
    with Escenario() as e:
        raiz = e.crear_raiz()
        eventos = []
        chmod, link = os.chmod, os.link

        def espia_chmod(ruta, modo, *a, **k):
            eventos.append(("chmod", os.path.basename(str(ruta)), modo))
            return chmod(ruta, modo, *a, **k)

        def espia_link(origen, destino, *a, **k):
            eventos.append(("link", os.path.basename(str(destino))))
            return link(origen, destino, *a, **k)

        os.chmod, os.link = espia_chmod, espia_link
        try:
            with generadores_temporales(("extra", generador_de(("gancho", "#!/bin/sh\n", 0o755)))):
                codigo, _, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            os.chmod, os.link = chmod, link
        assert codigo == 0, errores
        mios = [x for x in eventos if x[1] == "gancho" or x[1].startswith(".gancho.")]
        assert [x[0] for x in mios] == ["chmod", "link"], eventos
        assert mios[0][2] == 0o755
        assert not any(x[0] == "chmod" and not x[1].startswith(".gancho.") for x in eventos)


def test_en_posix_el_archivo_con_permisos_queda_ejecutable():
    if os.name == "nt":
        print("      (Windows no tiene bit de ejecución: prueba omitida)")
        return
    with Escenario() as e:
        raiz = e.crear_raiz()
        with generadores_temporales(("extra", generador_de(("gancho", "#!/bin/sh\n", 0o755), ("normal.txt", "x")))):
            assert correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])[0] == 0
        assert os.stat(raiz / "gancho").st_mode & 0o777 == 0o755
        assert not os.access(raiz / "normal.txt", os.X_OK)


def con_windows(valor):
    anterior = b().EN_WINDOWS
    b().EN_WINDOWS = valor
    return anterior


def test_en_windows_el_informe_dice_como_marcar_ejecutable():
    with Escenario() as e:
        raiz = e.crear_raiz()
        anterior = con_windows(True)
        try:
            with generadores_temporales(("extra", generador_de((".githooks/pre-commit", "x", 0o755), ("normal.txt", "x")))):
                codigo, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
                ensayo = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.base / "otra"), "--ensayo"])[1]
        finally:
            b().EN_WINDOWS = anterior
        assert codigo == 0
        lineas = salida.splitlines()
        indice = lineas.index("creado .githooks/pre-commit")
        assert lineas[indice + 1] == "al commitear, márcalo ejecutable: git add --chmod=+x .githooks/pre-commit", lineas
        assert sum("márcalo ejecutable" in l for l in lineas) == 1
        assert "al commitear, márcalo ejecutable: git add --chmod=+x .githooks/pre-commit" in ensayo.splitlines()


def test_fuera_de_windows_o_si_ya_existia_no_hay_aviso_de_ejecutable():
    with Escenario() as e:
        raiz = e.crear_raiz()
        anterior = con_windows(False)
        try:
            with generadores_temporales(("extra", generador_de((".githooks/pre-commit", "x", 0o755)))):
                _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b().EN_WINDOWS = anterior
        assert "márcalo ejecutable" not in salida
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / ".githooks").mkdir()
        (raiz / ".githooks" / "pre-commit").write_bytes(b"mio")
        anterior = con_windows(True)
        try:
            with generadores_temporales(("extra", generador_de((".githooks/pre-commit", "x", 0o755)))):
                _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        finally:
            b().EN_WINDOWS = anterior
        assert "ya existía .githooks/pre-commit" in salida and "márcalo ejecutable" not in salida
        assert (raiz / ".githooks" / "pre-commit").read_bytes() == b"mio"


def pasos_de_git(*pasos):
    return lambda spec: [b().AccionDeGit(tipo, valor) for tipo, valor in pasos]


def instalacion_git():
    return pasos_de_git((b().GIT_INIT, None), (b().GIT_HOOKS, ".githooks"))


def git_aislado(*args, cwd):
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in VARIABLES_DE_GIT_AISLADAS}
    resultado = subprocess.run(["git", *args], cwd=cwd, capture_output=True, env=entorno, timeout=60)
    return resultado.returncode, resultado.stdout.decode("utf-8", "replace").strip(), resultado.stderr.decode("utf-8", "replace").strip()


def hay_repo_arriba(ruta):
    return any((p / ".git").exists() for p in (Path(ruta).resolve(), *Path(ruta).resolve().parents))


def correr_con_git(e, raiz, *extra, generadores=None):
    alta = ("instalacion", generadores or instalacion_git())
    with generadores_temporales(alta):
        return correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz), *extra])


IDENTIDAD_ENV = {"GIT_AUTHOR_NAME": "Prueba", "GIT_AUTHOR_EMAIL": "prueba@example.com",
                 "GIT_COMMITTER_NAME": "Prueba", "GIT_COMMITTER_EMAIL": "prueba@example.com"}
MENSAJE_DEL_COMMIT = "chore: crea la instancia con odd-ws"


@contextlib.contextmanager
def identidad(valores):
    claves = (*IDENTIDAD_ENV, "EMAIL")
    previo = {c: os.environ.get(c) for c in claves}
    for clave in claves:
        os.environ.pop(clave, None)
    os.environ.update(valores)
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def lineas_de_commit(salida):
    return [linea for linea in salida.splitlines() if linea.startswith("commit: ")]


def sin_head(raiz):
    return git_aislado("rev-parse", "--verify", "-q", "HEAD", cwd=raiz)[0] != 0


def test_commitear_hace_el_primer_commit_solo_con_lo_nuevo_y_sin_lo_ignorado():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        with identidad(IDENTIDAD_ENV):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        commit = lineas_de_commit(salida)
        assert len(commit) == 1 and re.fullmatch(r"commit: [0-9a-f]{7,} con 2 archivos", commit[0]), lineas
        assert lineas.index(commit[0]) > lineas.index("core.hooksPath = .githooks: configurado (--local)")
        assert lineas[-1].startswith("resumen:")
        assert git_aislado("log", "--format=%s", cwd=e.raiz)[1] == MENSAJE_DEL_COMMIT
        assert set(git_aislado("ls-files", cwd=e.raiz)[1].splitlines()) == {"workspace.config.json", ".gitignore"}
        assert git_aislado("status", "--porcelain", cwd=e.raiz)[1] == ""


def test_commitear_marca_el_hook_como_ejecutable():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        hook = lambda spec: [(".githooks/pre-commit", b"#!/bin/sh\nexit 0\n", 0o644), b().AccionDeGit(b().GIT_INIT, None),
                             b().AccionDeGit(b().GIT_HOOKS, ".githooks")]
        with identidad(IDENTIDAD_ENV):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear", generadores=hook)
        assert codigo == 0 and errores == "", (codigo, errores)
        commit = lineas_de_commit(salida)
        assert len(commit) == 1 and commit[0].endswith("con 3 archivos (el pre-commit, marcado como ejecutable)"), commit
        assert git_aislado("ls-files", "-s", ".githooks/pre-commit", cwd=e.raiz)[1].startswith("100755 ")
        assert "márcalo ejecutable" not in salida, salida
        ensayo = correr_con_git(e, e.base / "otra", "--ensayo", "--commitear", generadores=hook)[1]
        assert lineas_de_commit(ensayo) == ["commit: se haría con los archivos nuevos (el pre-commit, marcado como ejecutable)"], ensayo
        assert "márcalo ejecutable" not in ensayo, ensayo


def test_commitear_en_el_ensayo_dice_que_lo_haria_y_no_escribe_nada():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        codigo, salida, errores = correr_con_git(e, e.raiz, "--ensayo", "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_de_commit(salida) == ["commit: se haría con los archivos nuevos"], salida
        assert not e.raiz.exists()
        sin_commitear = correr_con_git(e, e.raiz, "--ensayo")[1]
        assert lineas_de_commit(sin_commitear) == [], sin_commitear


def test_commitear_con_ask_before_commit_no_commitea_y_lo_dice():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        spec = e.spec()
        spec["config"]["ask_before_commit"] = True
        with generadores_temporales(("instalacion", instalacion_git())), identidad(IDENTIDAD_ENV):
            for extra in (["--ensayo"], []):
                codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz), "--commitear", *extra])
                assert codigo == 0 and errores == "", (extra, codigo, errores)
                commit = lineas_de_commit(salida)
                assert len(commit) == 1 and commit[0].startswith("commit: no se hizo; la config pide aprobar cada commit (ask_before_commit)"), commit
                assert "git add --chmod=+x .githooks/pre-commit" in commit[0], commit
        assert sin_head(e.raiz)
        assert git_aislado("diff", "--cached", "--name-only", cwd=e.raiz)[1] == ""


def test_commitear_con_cambios_ajenos_en_el_indice_no_los_mezcla():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        e.crear_raiz()
        git_aislado("init", "-q", cwd=e.raiz)
        (e.raiz / "ajeno.txt").write_bytes(b"x\n")
        git_aislado("add", "ajeno.txt", cwd=e.raiz)
        with identidad(IDENTIDAD_ENV):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        commit = lineas_de_commit(salida)
        assert len(commit) == 1 and commit[0].startswith("commit: no se hizo; hay cambios stageados que no son del bootstrap"), commit
        assert sin_head(e.raiz)
        assert git_aislado("diff", "--cached", "--name-only", cwd=e.raiz)[1] == "ajeno.txt"


def test_commitear_dentro_de_otro_repo_no_commitea_en_el():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        git_aislado("init", "-q", cwd=e.base)
        with identidad(IDENTIDAD_ENV):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        commit = lineas_de_commit(salida)
        assert len(commit) == 1 and commit[0].startswith("commit: no se hizo; la raíz está dentro del repo"), commit
        assert sin_head(e.base)
        assert git_aislado("diff", "--cached", "--name-only", cwd=e.base)[1] == ""


def test_commitear_sin_identidad_de_git_falla_sin_perder_los_archivos():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        e.git_global.write_bytes(b"[user]\n\tuseConfigOnly = true\n")
        with identidad({}):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        commit = lineas_de_commit(salida)
        assert len(commit) == 1 and commit[0].startswith("commit: falló") and "commitéalos tú" in commit[0], commit
        assert (e.raiz / "workspace.config.json").is_file() and sin_head(e.raiz)


def generador_con_hook(spec):
    return [(".githooks/pre-commit", b"#!/bin/sh\nexit 0\n", 0o755), b().AccionDeGit(b().GIT_INIT, None), b().AccionDeGit(b().GIT_HOOKS, ".githooks")]


@contextlib.contextmanager
def como_en_windows():
    anterior = b().EN_WINDOWS
    b().EN_WINDOWS = True
    try:
        yield
    finally:
        b().EN_WINDOWS = anterior


AVISO_DEL_CHMOD = "al commitear, márcalo ejecutable: git add --chmod=+x .githooks/pre-commit"


def test_commitear_que_no_commitea_conserva_el_aviso_del_chmod_en_windows():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        git_aislado("init", "-q", cwd=e.base)
        with como_en_windows(), identidad(IDENTIDAD_ENV):
            for extra in (["--ensayo"], []):
                codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear", *extra, generadores=generador_con_hook)
                assert codigo == 0 and errores == "", (extra, codigo, errores)
                assert lineas_de_commit(salida)[0].startswith("commit: no se hizo; la raíz está dentro del repo"), salida
                assert AVISO_DEL_CHMOD in salida.splitlines(), (extra, salida)


def test_commitear_que_commitea_no_repite_el_aviso_del_chmod_en_windows():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        with como_en_windows(), identidad(IDENTIDAD_ENV):
            for raiz, extra in ((e.base / "ensayada", ["--ensayo"]), (e.raiz, [])):
                codigo, salida, errores = correr_con_git(e, raiz, "--commitear", *extra, generadores=generador_con_hook)
                assert codigo == 0 and errores == "", (extra, codigo, errores)
                assert "márcalo ejecutable" not in salida, (extra, salida)
        assert git_aislado("ls-files", "-s", ".githooks/pre-commit", cwd=e.raiz)[1].startswith("100755 ")


def test_commitear_sin_nada_para_versionar_no_inventa_un_fallo():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        with identidad(IDENTIDAD_ENV):
            assert correr_con_git(e, e.raiz, "--commitear")[0] == 0
            (e.raiz / "workspace.local.json").unlink()
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_de_commit(salida) == ["commit: no hace falta; lo que se creó lo ignora git"], salida
        assert git_aislado("rev-list", "--count", "HEAD", cwd=e.raiz)[1] == "1"
        assert git_aislado("diff", "--cached", "--name-only", cwd=e.raiz)[1] == ""


def test_commitear_toma_las_rutas_tal_cual_y_no_como_comodines():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raro = lambda spec: [("x[y].txt", b"nuevo\n"), b().AccionDeGit(b().GIT_INIT, None), b().AccionDeGit(b().GIT_HOOKS, ".githooks")]
        e.crear_raiz()
        (e.raiz / "xy.txt").write_bytes(b"del usuario\n")
        with identidad(IDENTIDAD_ENV):
            codigo, salida, errores = correr_con_git(e, e.raiz, "--commitear", generadores=raro)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_de_commit(salida) and lineas_de_commit(salida)[0].endswith("con 3 archivos"), salida
        assert set(git_aislado("ls-files", cwd=e.raiz)[1].splitlines()) == {"workspace.config.json", ".gitignore", "x[y].txt"}
        assert "?? xy.txt" in git_aislado("status", "--porcelain", cwd=e.raiz)[1]


def test_ask_before_commit_y_own_invalidos_rechazan_la_spec():
    with Escenario() as e:
        spec = e.spec()
        spec["config"]["ask_before_commit"] = "si"
        rechazada(e, spec, "ask_before_commit")
        spec = e.spec()
        spec["config"]["repos"]["repo-a"] = {"own": "si"}
        rechazada(e, spec, "repos.repo-a.own")
        spec = e.spec()
        spec["config"]["repos"]["repo-a"] = {"own": True, "agent_readonly": True}
        rechazada(e, spec, "own y agent_readonly")


def test_disabled_hooks_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in ("guard_comandos", ["guard-comandos"], [3], ["writer_stop", "writer_stop"], {"guard_comandos": True}):
            spec = e.spec()
            spec["config"]["disabled_hooks"] = valor
            rechazada(e, spec, "disabled_hooks")
        spec = e.spec()
        spec["config"]["disabled_hooks"] = ["revisar_turno"]
        raiz = e.base / "instancia-con-hooks-apagados"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"])


def test_sin_capa_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in (".png", ["png"], [".png", 3], ["."], {".png": True}):
            spec = e.spec()
            spec["config"]["sin_capa"] = valor
            rechazada(e, spec, "sin_capa")
        spec = e.spec()
        spec["config"]["sin_capa"] = [".png", ".gradle"]
        raiz = e.base / "instancia-con-sin-capa"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"])


def test_profile_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in ("control", "Controles", "", None, 1, ["controles"], {"controles": True}):
            spec = e.spec()
            spec["config"]["profile"] = valor
            rechazada(e, spec, "profile")
        for valor in ("controles", "completo"):
            spec = e.spec()
            spec["config"]["profile"] = valor
            raiz = e.base / ("instancia-" + valor)
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
            assert codigo == 0 and errores == "", (valor, codigo, errores)
            assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"]), valor


def test_local_files_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in (".env", [".env", 3], [""], ["/etc/.env"], ["C:/repo/.env"], ["config\\.env"], ["../.env"]):
            spec = e.spec()
            spec["config"]["repos"]["repo-a"] = {"local_files": valor}
            rechazada(e, spec, "repos.repo-a.local_files")
        spec = e.spec()
        spec["config"]["repos"]["repo-a"] = {"local_files": [".env", "config/local.json"]}
        raiz = e.base / "instancia-con-local-files"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"])


def test_porque_al_editar_invalido_rechaza_la_spec_sin_escribir_nada_y_el_valido_viaja_tal_cual():
    with Escenario() as e:
        for valor in ("off", "Todo", "", None, 1, ["todo"], {"todo": True}):
            spec = e.spec()
            spec["config"]["porque_al_editar"] = valor
            rechazada(e, spec, "porque_al_editar")
        for valor in ("todo", "indice", "apagado"):
            spec = e.spec()
            spec["config"]["porque_al_editar"] = valor
            raiz = e.base / ("instancia-porque-" + valor)
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
            assert codigo == 0 and errores == "", (valor, codigo, errores)
            assert (raiz / "workspace.config.json").read_bytes() == config_esperada(spec["config"]), valor


SKILL_BOOTSTRAP = AQUI.parent / "skills" / "bootstrap" / "SKILL.md"
REFERENCIAS_DEL_BOOTSTRAP = SKILL_BOOTSTRAP.parent / "references"
COMPLETO_DEL_BOOTSTRAP = REFERENCIAS_DEL_BOOTSTRAP / "completo.md"
REFERENCIA_RE = re.compile(r"references/([\w.-]+\.md)")


def con_sus_references(parte):
    referencias = [(REFERENCIAS_DEL_BOOTSTRAP / nombre).read_text(encoding="utf-8")
                   for nombre in sorted(set(REFERENCIA_RE.findall(parte)))]
    return "\n\n".join([parte, *referencias])


def bootstrap_entero():
    return con_sus_references(con_sus_references(SKILL_BOOTSTRAP.read_text(encoding="utf-8")))


def test_cada_reference_del_bootstrap_existe_la_nombra_la_skill_y_usa_el_marcador_de_los_scripts():
    assert REFERENCIA_RE.findall("lee `references/a-b.md` y references/c.md") == ["a-b.md", "c.md"], "control positivo"
    nombradas = set(REFERENCIA_RE.findall(bootstrap_entero()))
    archivos = {r.name for r in REFERENCIAS_DEL_BOOTSTRAP.glob("*.md")}
    assert nombradas and nombradas == archivos, "nombradas sin archivo: %s; archivos que la skill no nombra: %s" % (
        sorted(nombradas - archivos), sorted(archivos - nombradas))
    for nombre in sorted(archivos):
        crudo = (REFERENCIAS_DEL_BOOTSTRAP / nombre).read_bytes()
        assert b"\r" not in crudo and not crudo.startswith(b"\xef\xbb\xbf") and crudo.endswith(b"\n"), (nombre, "LF, sin BOM y con salto final")
        texto = crudo.decode("utf-8")
        assert "${CLAUDE_PLUGIN_ROOT}" not in texto, "%s usa ${CLAUDE_PLUGIN_ROOT}, que solo se reemplaza en el SKILL.md" % nombre
        comandos = [linea for linea in texto.split("\n") if re.search(r"python3? \"", linea)]
        assert all('"<S>/' in linea for linea in comandos), (nombre, comandos)


def paso_3_del_bootstrap():
    return seccion(COMPLETO_DEL_BOOTSTRAP, "## 2. La propuesta y el ensayo", "## 3. La aplicación")


def lo_que_decides():
    return (REFERENCIAS_DEL_BOOTSTRAP / "decides.md").read_text(encoding="utf-8")


def vinetas_de_lo_que_decides():
    decide = lo_que_decides()
    return [l for l in decide[decide.index("Cómo se llena cada una:"):].split("\n") if l.startswith("- **")]


def esqueleto_de_lo_que_decides(bloque):
    inicio = bloque.index("```text\n") + len("```text\n")
    return [linea for linea in bloque[inicio:bloque.index("```", inicio)].split("\n") if linea.strip()]


def test_la_skill_propone_controles_y_deja_completo_para_quien_pide_tickets_o_agentes():
    skill = SKILL_BOOTSTRAP.read_text(encoding="utf-8")
    completo = next(l for l in skill.split("\n") if "`references/completo.md`" in l)
    for pedazo in ("pide tickets", "que escriban o revisen", "rehace una instancia que ya los tiene"):
        assert pedazo in completo, (pedazo, completo)
    vineta = vinetas_de_lo_que_decides()[0]
    for pedazo in ("- **El perfil** (`profile`)", "la spec no lleva la clave, porque sin ella el perfil es `completo`", '"profile": "controles"'):
        assert pedazo in vineta, (pedazo, vineta)
    assert "gentle-ai" not in skill, "gentle-ai no decide el perfil"


def test_el_camino_por_defecto_cabe_en_mil_palabras_y_no_manda_a_leer_ninguna_reference():
    skill = SKILL_BOOTSTRAP.read_text(encoding="utf-8")
    assert len(skill.split()) <= 1000, len(skill.split())
    camino = skill[skill.index("## 1. La propuesta"):]
    assert "references/" not in camino, REFERENCIA_RE.findall(camino)
    for pedazo in ('--proponer --spec "<spec>" --raiz "<raíz>"', "tal cual", "«¿Lo hago, o cambio algo?»", "«¿Dónde la creo?»", "herramienta de preguntas",
                   "sin agregar «(Recommended)»", '--raiz "<raíz>-ws" --repo "<raíz>"', "`--confirmar-repo`", "Nunca lo pases sin ese sí", '--raiz "<raíz>" --aplicar',
                   "enciende odd-ws en cada repo", "--ensayo --commitear", "`config.hosts`"):
        assert pedazo in camino, (pedazo, camino)
    texto = bootstrap_entero()
    for contradiccion in ("se trabaja desde ahí", "trabaja desde la instancia"):
        assert contradiccion not in texto, contradiccion


def test_quien_acepta_volver_chequeos_sus_reglas_escritas_llega_al_caso_de_graduar_con_un_solo_si():
    camino = seccion(SKILL_BOOTSTRAP, "## 3. Las reglas que ya tiene escritas", "## Reglas")
    for pedazo in ("skills/graduar/SKILL.md", "«Viene de una regla ya escrita»", "no tienen vuelta atrás", "ya incumplió", "Si no hay ninguna, dilo"):
        assert pedazo in camino, (pedazo, camino)
    graduar = (AQUI.parent / "skills" / "graduar" / "SKILL.md").read_text(encoding="utf-8")
    caso = next(l for l in graduar.split("\n") if l.startswith("- **Viene de una regla ya escrita**"))
    for pedazo in ("`CLAUDE.md`", "un código comprueba", "no tienen vuelta atrás o ya incumpliste", "`--error` de ejemplo", "Ensáyalas, muéstralas juntas y pide **un solo sí**"):
        assert pedazo in caso, (pedazo, caso)


def test_completar_una_instancia_no_le_cambia_el_perfil_y_dice_como_pasar_a_completo():
    assert "ya es una instancia, o que está dentro de una:** es completarla. Lee `references/completar.md`" in SKILL_BOOTSTRAP.read_text(encoding="utf-8")
    completar = (REFERENCIAS_DEL_BOOTSTRAP / "completar.md").read_text(encoding="utf-8")
    for pedazo in ("Sin la clave `profile` es `completo`", 'no le agregues `"profile": "controles"` ni se lo propongas', "**tal cual**",
                   importlib.import_module("doctor").MARCA_CONTROLES, "borr", "`tickets` ni `own`", "no se soporta", '"spec_version": 1', "sin plugin_root"):
        assert pedazo in completar, (pedazo, completar)


def test_la_propuesta_de_completo_muestra_lo_detectado_y_el_ensayo_y_cierra_con_lo_que_decides_y_la_pregunta():
    detectado = paso_3_del_bootstrap()
    orden = [l for l in detectado.split("\n") if re.match(r"\d\. ", l)]
    assert len(orden) == 4, orden
    for linea, pedazo in zip(orden, ("detectado", "ensayo", "«Lo que decides»", "pregunta")):
        assert pedazo in linea, (pedazo, linea)
    completo = con_sus_references(detectado)
    assert "24 filas" in detectado and "Cada término que aparezca lleva su explicación en una línea" in completo, detectado
    terminos = completo[completo.index("## Los términos de lo detectado"):completo.index("## Cómo se llena el esqueleto")]
    vinetas = [l for l in terminos.split("\n") if l.startswith("- **")]
    for vineta in ("- **El nombre del proyecto**", "- **Los repos:**", "- **Las capas.**", "- **Los commits.**", "- **El molde**"):
        assert any(l.startswith(vineta) for l in vinetas), (vineta, vinetas)
    for vineta in vinetas:
        assert not vineta.startswith(("- **El perfil**", "- **Los tickets")) and "`own`" not in vineta, vineta
    esqueleto = esqueleto_de_lo_que_decides(lo_que_decides())
    assert esqueleto[0] == "**Lo que decides**" and all(l.startswith("- **") for l in esqueleto[1:-1]), esqueleto
    assert esqueleto[-1].startswith("¿Lo aplico así, o quieres cambiar algo?") and "primer commit" in esqueleto[-1], esqueleto
    assert [l for l in esqueleto if "?" in l or "¿" in l] == [esqueleto[-1]], esqueleto


def test_en_completo_se_deciden_el_perfil_los_tickets_y_own_en_filas_cortas():
    vinetas = vinetas_de_lo_que_decides()
    assert len(vinetas) == 3 and vinetas[0].startswith("- **El perfil**") and vinetas[1].startswith("- **Los tickets"), vinetas
    assert "`own`" in vinetas[2] and '"own": true' in vinetas[2] and "agent_readonly" in vinetas[2], vinetas[2]
    assert "sin las claves de los tickets ni de `own`" in vinetas[0], vinetas[0]
    filas = esqueleto_de_lo_que_decides(lo_que_decides())[1:-1]
    assert len(filas) == 3, filas
    perfil, tickets, propio = filas
    assert perfil.startswith("- **Perfil:** `completo`") and "no se puede bajar a `controles`" in perfil, perfil
    assert tickets.startswith("- **Tickets"), tickets
    for pedazo in ("prefijo", "tracker", "(Jira, Azure Boards, GitHub Issues, Linear)"):
        assert pedazo in tickets, (pedazo, tickets)
    assert "tuyo" in propio and "`own`" in propio, propio
    assert all(len(fila) <= 150 for fila in filas), [len(fila) for fila in filas]


def test_en_completo_la_tabla_y_el_ensayo_llevan_el_molde_los_writers_y_los_revisores():
    detectado = paso_3_del_bootstrap()
    for pedazo in ("| Molde | `repo` | Los revisores comparan cada cambio con el código que ya está en el repo. |\n| Commits |",
                   "| Una por tecnología. Cuesta mantener su writer, su revisor, su skill y su regla, y una corrida de revisor más solo si un cambio la toca. |",
                   "| Ninguna capa las cubre: un cambio en ellas pasa por la revisión más completa de `/odd-ws:revisar`, con más revisores. <por qué> |",
                   ":** su writer, su revisor, su skill, su regla y la prueba de la regla.", "la plantilla del ticket, el revisor de diseño, los criterios"):
        assert pedazo in detectado, (pedazo, detectado)


def test_la_fila_de_own_propone_lo_que_leyo_proponer_y_nombra_los_repos_sin_saber_antes_del_si():
    propio = esqueleto_de_lo_que_decides(lo_que_decides())[3]
    assert propio.startswith("- **Repos tuyos** (`own`): <tuyos>. <duda>") and "/odd-ws:abrir" in propio, propio
    vineta = vinetas_de_lo_que_decides()[2]
    for pedazo in ("`--proponer` da con `own` en `true`", "en los que el usuario diga que son suyos", "`null`", "«ninguno»",
                   "«No sé si `<repo>` es tuyo: si lo es, dímelo; con un sí a secas, queda del equipo. »", "`own_por`",
                   "No lo infieras", "local", "remoto", "lo haya creado él", "su nombre", "`agent_readonly`"):
        assert pedazo in vineta, (pedazo, vineta)


def test_en_un_repo_propio_un_cambio_fuera_de_un_ticket_se_commitea_en_su_rama_con_el_diff_y_el_si_y_nunca_con_push():
    vineta = vinetas_de_lo_que_decides()[2]
    for pedazo in ("no es de ningún ticket", "en la rama donde está el repo", "mostrando el diff", "con el sí del usuario", "nunca con push"):
        assert pedazo in vineta, (pedazo, vineta)
    plantilla = PLANTILLA_DE_LA_RAIZ.read_text(encoding="utf-8")
    inicio = plantilla.index("## Repos del equipo")
    fin = plantilla.find("\n## ", inicio)
    raiz = " ".join(plantilla[inicio:None if fin == -1 else fin].split())
    for pedazo in ('`"own": true`', "el `fetch` y crea el worktree del ticket", "no es de ningún ticket", "en la rama donde está el repo",
                   "mostrando el diff", "con el sí del usuario", "nunca un push", "el código de verdad va por un ticket con su worktree"):
        assert pedazo in raiz, (pedazo, raiz)


def test_la_reference_de_proponer_dice_de_donde_salen_own_y_las_reglas_escritas_de_cada_repo():
    proponer = (REFERENCIAS_DEL_BOOTSTRAP / "proponer.md").read_text(encoding="utf-8")
    repos = next(l for l in proponer.split("\n- **") if l.startswith("`repos`:**"))
    for pedazo in ("`dueno_del_remoto`, `own` y `own_por`", "tu usuario de `gh`", "todos los commits recientes", "`null`",
                   "o `gh` dice otro usuario y los commits son del dueño", "`reglas_escritas`", "«Lo que decides»", "«Lo que sigue»", "al lado"):
        assert pedazo in repos, (pedazo, repos)
    assert "gentle" not in proponer, proponer


FILAS_DE_LO_DETECTADO = ["Proyecto", "Repo", "Capa", "Extensiones sin capa", "Molde", "Commits"]


def parte_de_arriba():
    detectado = paso_3_del_bootstrap()
    esqueletos = [lineas for lenguaje, lineas in bloques_de_codigo(detectado) if lenguaje == "text"]
    assert len(esqueletos) == 1, esqueletos
    return con_sus_references(detectado), esqueletos[0]


def tabla_de_lo_detectado(esqueleto):
    inicio = esqueleto.index("**Lo detectado**") + 1
    filas = []
    for linea in esqueleto[inicio:]:
        if not linea.startswith("|"):
            break
        filas.append([celda.strip() for celda in linea.strip("|").split("|")])
    return filas


def test_la_propuesta_abre_con_una_sola_linea_fija():
    detectado, esqueleto = parte_de_arriba()
    assert esqueleto[:2] == ["Esto es lo que encontré y lo que voy a crear:", "**Lo detectado**"], esqueleto[:2]
    orden = [l for l in detectado.split("\n") if re.match(r"\d\. ", l)]
    assert "línea de apertura fija" in orden[0], orden


def test_lo_detectado_es_una_tabla_con_encabezados_fijos_y_sus_filas_en_un_orden_fijo():
    detectado, esqueleto = parte_de_arriba()
    filas = tabla_de_lo_detectado(esqueleto)
    assert filas[:2] == [["Qué", "Propuesta", "Qué significa"], ["---", "---", "---"]], filas[:2]
    assert [fila[0] for fila in filas[2:]] == FILAS_DE_LO_DETECTADO and all(len(fila) == 3 for fila in filas), filas
    significa = {fila[0]: fila[2] for fila in filas[2:]}
    assert all(len(texto) <= 150 for texto in significa.values()), {k: len(v) for k, v in significa.items()}
    for fila, pedazos in (("Proyecto", ("`proyecto.nombre`", "carpeta raíz")), ("Repo", ("`config.repos`", "`local.repos.<repo>.path`")),
                          ("Capa", ("tecnología", "skill", "regla")), ("Extensiones sin capa", ("Ninguna capa las cubre", "revisión más completa")),
                          ("Commits", ("sin pedirte el sí", "script", "skills", "`true`"))):
        for pedazo in pedazos:
            assert pedazo in significa[fila], (fila, pedazo, significa[fila])
    capa = next(fila for fila in filas[2:] if fila[0] == "Capa")
    assert "`<PREFIJO>-01`" in capa[1], capa
    for pedazo in ("una fila «Repo» por repo y una «Capa» por capa", "Son datos o configuración: es lo esperado.", "«ninguna»"):
        assert pedazo in detectado, (pedazo, detectado)
    for extension in importlib.import_module("config_loader").ESPERADOS_SIN_CAPA[:-1]:
        assert f"`{extension}`" in detectado, extension


def test_la_propuesta_dice_que_cada_capa_arranca_sin_reglas_y_como_se_van_a_llamar():
    detectado, esqueleto = parte_de_arriba()
    capa = next(fila for fila in tabla_de_lo_detectado(esqueleto)[2:] if fila[0] == "Capa")
    assert "sin reglas todavía" in capa[1] and "`<PREFIJO>-01`, `<PREFIJO>-02`" in capa[1], capa
    assert "reglas `<PREFIJO>-01`" not in capa[1], capa
    vineta = next(l for l in detectado.split("\n") if l.startswith("  - el `rule_prefix`"))
    assert "arranca sin reglas" in vineta and "`<PREFIJO>-01`, `<PREFIJO>-02`" in vineta, vineta
    assert "(`TS-01`, `TS-02`…)" not in vineta, vineta


def test_el_molde_no_ofrece_propio_mientras_no_cambie_la_revision_y_se_sigue_proponiendo_repo():
    propuesta = (REFERENCIAS_DEL_BOOTSTRAP / "propuesta.md").read_text(encoding="utf-8")
    vineta = next(l for l in propuesta.split("\n") if l.startswith("- **El molde**"))
    for pedazo in ("`defaults.mold_source`", "`repo`", "`propio`", "intención", "todavía no cambia", "Propón `repo`",
                   "no ofrezcas `propio` en la propuesta"):
        assert pedazo in vineta, (pedazo, vineta)
    assert "va a tener sus propios moldes" not in vineta, vineta


def test_la_propuesta_habla_sin_jerga_de_modos_ni_de_la_matriz_suelta():
    detectado, esqueleto = parte_de_arriba()
    sin_capa = next(fila for fila in tabla_de_lo_detectado(esqueleto)[2:] if fila[0] == "Extensiones sin capa")
    assert "modo" not in sin_capa[2], sin_capa
    comun = next(l for l in esqueleto if l.startswith("- **Lo común:**"))
    assert "la tabla de reglas (la matriz) y la evidencia de cada regla" in comun, comun
    texto = bootstrap_entero()
    assert "la matriz, la evidencia" not in texto, texto
    aplicacion = con_sus_references(seccion(COMPLETO_DEL_BOOTSTRAP, "## 3. La aplicación", "## 4. El doctor"))
    assert "(el hook, ejecutable)" not in texto and "`commit: <hash> con N archivos" + b().CON_EL_HOOK + "`" in aplicacion, aplicacion


def test_el_ensayo_lleva_su_titulo_fijo_y_sus_grupos_fijos():
    detectado, esqueleto = parte_de_arriba()
    titulo = esqueleto.index("**El ensayo** (no escribió nada)")
    assert titulo > esqueleto.index("**Lo detectado**") + len(tabla_de_lo_detectado(esqueleto)), esqueleto
    grupos = esqueleto[titulo + 1:esqueleto.index("**Lo que pide atención**")]
    assert [g.split(":**")[0] for g in grupos] == ["- **Capa `<capa>`", "- **Lo común", "- **Git"], grupos
    for pedazo in ("su skill, su regla y la prueba de la regla", "el `CLAUDE.md`", "el primer commit"):
        assert any(pedazo in g for g in grupos), (pedazo, grupos)
    for pedazo in ("van tal cual aunque algo ya exista", "`references/decides.md`"):
        assert pedazo in detectado, (pedazo, detectado)


def test_las_lineas_que_piden_atencion_van_bajo_su_titulo_fijo_justo_antes_de_lo_que_decides():
    detectado, esqueleto = parte_de_arriba()
    assert esqueleto[-4:] == ["**Lo que pide atención**", "```text", "<las líneas que piden atención, tal cual y en su orden>", "```"], esqueleto
    for pedazo in ("justo antes de «Lo que decides»", "Si no hay ninguna, el título y su bloque no van", "sin comentarios"):
        assert pedazo in detectado, (pedazo, detectado)
    for pedazo in ("«Lo que pide atención»", "`ya existe …`", "`git init: no se hizo; …`", "`commit: no se hizo; …`",
                   "`…; entrarían también los que ya existían: …`"):
        assert pedazo in detectado, (pedazo, detectado)


def test_lo_que_pide_atencion_deja_afuera_el_settings_que_dejo_la_instalacion_del_plugin():
    ensayo = " ".join((REFERENCIAS_DEL_BOOTSTRAP / "propuesta.md").read_text(encoding="utf-8").split())
    aparte = ensayo[ensayo.index("Aparte y tal cual"):]
    for pedazo in ("No piden atención", "`ya existe .claude/settings.json" + b().SETTINGS_IGUAL + "`", "la instalación del plugin",
                   "la de `commit:` cuando lo que suma es solo ese `.claude/settings.json`, el `.code-workspace` de la raíz o los dos"):
        assert pedazo in aparte, (pedazo, aparte)


SKILL_DOCTOR = AQUI.parent / "skills" / "doctor" / "SKILL.md"


def seccion(ruta, desde, hasta):
    texto = ruta.read_text(encoding="utf-8")
    return texto[texto.index(desde):texto.index(hasta)]


def bloques_de_codigo(texto):
    bloques, abierto = [], None
    for linea in texto.split("\n"):
        limpia = linea.strip()
        if abierto is None:
            apertura = re.fullmatch(r"(`{3,})(\w*)", limpia)
            if apertura:
                abierto = (apertura.group(1), apertura.group(2), [])
        elif re.fullmatch("`{%d,}" % len(abierto[0]), limpia):
            bloques.append((abierto[1], [l.strip() for l in abierto[2] if l.strip()]))
            abierto = None
        else:
            abierto[2].append(linea)
    assert abierto is None, "un bloque de código sin cerrar"
    return bloques


def presentar_del_doctor():
    return seccion(SKILL_DOCTOR, "## Cómo presentarlo", "## Reglas")


def linea_fija_sin_problemas():
    fijas = [lineas for lenguaje, lineas in bloques_de_codigo(presentar_del_doctor()) if lenguaje == "text" and len(lineas) == 1]
    assert len(fijas) == 1, fijas
    return fijas[0][0]


def test_el_doctor_muestra_su_salida_entera_y_tal_cual_y_comenta_solo_cada_falta_y_cada_aviso():
    presentar = presentar_del_doctor()
    esqueletos = [lineas for lenguaje, lineas in bloques_de_codigo(presentar) if lenguaje == "text" and len(lineas) > 1]
    assert len(esqueletos) == 1, esqueletos
    esqueleto = esqueletos[0]
    assert esqueleto[0] == "```text" and esqueleto[2] == "```", esqueleto
    assert esqueleto[1].startswith("<") and "entera y tal cual" in esqueleto[1], esqueleto
    comentarios = esqueleto[3:]
    assert len(comentarios) == 1 and comentarios[0].startswith("- `<id>` (<FALTA o AVISO>): "), comentarios
    assert "qué rompe" in comentarios[0] and "qué hacer" in comentarios[0], comentarios
    for pedazo in ("los encabezados, cada fila con sus líneas de abajo y las dos del final (`20 en orden…` y `0 FALTA, 1 AVISO`)", "una línea cada uno",
                   "no lo presentes como pendiente", "solo si salió en FALTA o AVISO", "Muestra solo lo que pide algo y cuenta el resto; `--todo` lo muestra entero",
                   "Con `config` en FALTA quedan ítems sin mirar"):
        assert pedazo in presentar, (pedazo, presentar)
    assert linea_fija_sin_problemas() == "Todo en orden: nada falta y no hay avisos."


def test_el_doctor_sigue_ofreciendo_los_arreglos_de_a_uno_y_conserva_las_reglas_de_cada_item():
    presentar = presentar_del_doctor()
    for pedazo in ("los arreglos de a uno", "`arreglo: --arreglar <id>`", "un sí explícito para **ese** ítem", "--arreglar <id>"):
        assert pedazo in presentar, (pedazo, presentar)
    reglas = SKILL_DOCTOR.read_text(encoding="utf-8").split("\n## Reglas\n", 1)[1]
    for item in ("`rdd`", "gentle-ai", "`lista-negra`", "`writer-<capa>`", "`perfil`", "`instancia-hooks`", "`instancia-eol`",
                 "`capas-cobertura`", "`hooks-apagados`", "`agentes-skills` y `agentes-hooks`", "Codex", "`codex-config`",
                 "`codex-agentes`", "`hooks-host`", "`plantillas`"):
        assert f"- **{item}" in reglas, item


def test_las_reglas_del_doctor_dicen_el_rdd_de_un_repo_en_controles_y_las_reglas_de_seguridad_sin_capa():
    reglas = SKILL_DOCTOR.read_text(encoding="utf-8").split("\n## Reglas\n", 1)[1]
    repo = next(l for l in reglas.split("\n") if l.startswith("- **`rdd-<repo>`:**"))
    for pedazo in ("Apagado es OK, salvo con `\"profile\": \"controles\"`", "AVISO sin arreglo", "queda sin revisión"):
        assert pedazo in repo, (pedazo, repo)
    cobertura = next(l for l in reglas.split("\n") if l.startswith("- **`capas-cobertura`:**"))
    for pedazo in ("reglas de seguridad", "`.rules`", "`.rego`", "una capa propia", "/odd-ws:bootstrap"):
        assert pedazo in cobertura, (pedazo, cobertura)


def test_en_completo_el_doctor_se_muestra_solo_con_lo_que_pide_atencion():
    paso = seccion(COMPLETO_DEL_BOOTSTRAP, "## 4. El doctor", "## 5. El siguiente paso")
    for pedazo in ("`**El doctor**`", "con su salida entera y tal cual en un bloque de código `text`: trae solo lo que pide atención",
                   "un comentario de una línea por cada una", "/odd-ws:doctor", "«Cómo presentarlo»", "el bloque no va", "de a uno"):
        assert pedazo in paso, (pedazo, paso)
    assert "--todo" not in paso, paso
    assert f"`{linea_fija_sin_problemas()}`" in paso, paso
    cobertura = next(l for l in paso.split("\n") if l.startswith("Si `capas-cobertura` sale en AVISO"))
    assert "reglas de seguridad" in cobertura and "`sin_capa`" in cobertura and "`mismo_lenguaje`" in cobertura, cobertura


def test_la_aplicacion_muestra_tal_cual_sus_lineas_menos_las_de_cada_archivo_sin_parafrasearlas():
    paso = seccion(COMPLETO_DEL_BOOTSTRAP, "## 3. La aplicación", "## 4. El doctor")
    for pedazo in ("`**La aplicación**`", "bloque de código `text`", "tal cual", "menos las de cada archivo", f"`{b().CREADO} …`",
                   "`ya existía …`", "`commit:`", "`no entró al commit …`", "`falta en .gitignore: …`", "`no se pudo borrar …`",
                   "`resumen:`", "sin parafrasearla", "solo para las que lo piden"):
        assert pedazo in paso, (pedazo, paso)


def cierre_de_completo():
    texto = COMPLETO_DEL_BOOTSTRAP.read_text(encoding="utf-8")
    paso = texto[texto.index("## 5. El siguiente paso"):]
    bloques = [lineas for lenguaje, lineas in bloques_de_codigo(paso) if lenguaje == "text"]
    assert len(bloques) == 1, bloques
    return paso, bloques[0]


def test_el_cierre_de_completo_es_un_texto_fijo_y_lo_variable_va_antes_en_una_linea_aparte():
    paso, fijo = cierre_de_completo()
    assert fijo[0] == "**Lo que sigue**" and all(l.startswith("- **") for l in fijo[1:]), fijo
    completo = "\n".join(fijo)
    assert not re.search(r"[<>¿?]", completo), completo
    for pedazo in ("/odd-ws:abrir", "vacía, y es lo normal", "`/odd-ws:cerrar`", "/odd-ws:cerrar memorias", "/odd-ws:paquetes", "reglas escritas"):
        assert pedazo in completo, (pedazo, completo)
    assert fijo[1].startswith("- **Abre el primer ticket** con `/odd-ws:abrir`"), fijo
    antes = paso[:paso.index("```text")]
    for pedazo in ("tal cual", "una línea aparte", "antes del texto fijo", "solo cuando", "`claude`"):
        assert pedazo in antes, (pedazo, antes)


SKILL_ABRIR = AQUI.parent / "skills" / "abrir" / "SKILL.md"
RECETA_DEL_MAPA = AQUI.parent / "skills" / "abrir" / "references" / "mapa.md"


def test_el_cierre_de_completo_propone_el_ticket_de_mapa():
    _, fijo = cierre_de_completo()
    mapa = [l for l in fijo if "ticket de mapa" in l]
    assert len(mapa) == 1 and mapa[0].startswith("- **"), fijo
    for pedazo in ("ya tiene código", "antes del primer cambio real", "siembra", "fila por fila", "`## Moldes`", "/odd-ws:abrir"):
        assert pedazo in mapa[0], (pedazo, mapa[0])


def test_abrir_apunta_a_la_receta_del_mapa_y_la_receta_lleva_sus_senales_y_su_destino():
    abrir = seccion(SKILL_ABRIR, "## 7. El Paso 0 de diseño", "## 8. Mostrar, escribir y cerrar")
    assert "ticket de mapa" in abrir and "`references/mapa.md`" in abrir, abrir
    assert RECETA_DEL_MAPA.is_file(), RECETA_DEL_MAPA
    receta = RECETA_DEL_MAPA.read_text(encoding="utf-8")
    assert "\r" not in receta and "—" not in receta and "–" not in receta, "LF y sin guiones largos"
    for pedazo in ("solo lectura", "--diff-filter=A", "obsoleto", "último commit", "los arreglos", "fila por fila", "`## Decisiones`",
                   "`## Moldes`", "Medido en `<repo>@<hash>`", "Candidatos a graduar", "`/odd-ws:cerrar`", "17 KiB"):
        assert pedazo in receta, (pedazo, receta)


PLANTILLA_DE_LA_RAIZ = AQUI.parent / "plantillas" / "CLAUDE.md"


def test_lo_que_decide_el_agente_pide_su_propio_si_en_abrir_y_en_la_raiz():
    llenar = " ".join(seccion(SKILL_ABRIR, "## 3. Llenar el ticket", "## 4. ").split())
    for pedazo in ("(derivado: <de dónde sale>)", "«Lo que decidí yo»"):
        assert pedazo in llenar, (pedazo, llenar)
    mostrar = " ".join(seccion(SKILL_ABRIR, "## 8. Mostrar, escribir y cerrar", "## Cuando el alcance cambia").split())
    for pedazo in ("«Lo que decidí yo»", "su propio sí", "un «sí» suelto", "con las palabras del usuario", "exactamente lo que mostraste",
                   "vuelve a mostrarse"):
        assert pedazo in mostrar, (pedazo, mostrar)
    ciclo = " ".join(seccion(PLANTILLA_DE_LA_RAIZ, "## Ciclo de un ticket", "## Repos del equipo").split())
    for pedazo in ("se muestran antes de commitearlos", "«Lo que decidí yo»", "su propio sí", "aparte del sí al diseño", "«Decisiones»",
                   "con las palabras del usuario"):
        assert pedazo in ciclo, (pedazo, ciclo)


def test_el_brief_de_un_writer_cita_el_si_al_diseno_que_implementa():
    ciclo = " ".join(seccion(PLANTILLA_DE_LA_RAIZ, "## Ciclo de un ticket", "## Repos del equipo").split())
    for pedazo in ("`Diseño aprobado: «<frase>» (<hora>)`", "un mensaje donde mostraste ese diseño",
                   "un «sigue» a otra cosa no lo aprueba", "sin ese sí no lanzas el writer",
                   "cubre a todos los writers de ese diseño"):
        assert pedazo in ciclo, (pedazo, ciclo)


def test_el_espejo_de_engram_se_actualiza_al_cerrar_cada_tarea_en_abrir_y_en_la_raiz():
    mostrar = " ".join(seccion(SKILL_ABRIR, "## 8. Mostrar, escribir y cerrar", "## Cuando el alcance cambia").split())
    raiz = " ".join(seccion(PLANTILLA_DE_LA_RAIZ, "## Si también usas gentle-ai", "## Skills del plugin").split())
    for texto in (mostrar, raiz):
        for pedazo in ("`odd/<id>/tasks`", "al cerrar cada tarea", "no en cada edición"):
            assert pedazo in texto, (pedazo, texto)


RECETA_DE_LA_SIEMBRA = AQUI.parent / "skills" / "abrir" / "references" / "siembra.md"
MATRIZ_DE_CERRAR = AQUI.parent / "skills" / "cerrar" / "references" / "matriz.md"


def test_el_cierre_completo_propone_la_siembra_con_la_receta_de_abrir():
    _, completo = cierre_de_completo()
    siembra = [l for l in completo if "reglas escritas" in l]
    assert len(siembra) == 1 and siembra[0].startswith("- **"), completo
    for pedazo in ("sembrarlas", "receta de `/odd-ws:abrir`", "vigentes", "forma de trabajar vieja", "`/odd-ws:cerrar`",
                   "`CLAUDE.md` del repo"):
        assert pedazo in siembra[0], (pedazo, siembra[0])
    assert siembra[0].startswith("- **Si alguno de los repos ya tiene reglas escritas** ("), siembra[0]


def test_la_siembra_nombra_las_reglas_escritas_que_leyo_proponer_y_sin_ellas_va_tal_cual():
    antes, _ = cierre_de_completo()
    completo = " ".join(antes.split())
    for pedazo in ("usa lo que leyó `--proponer`", "`reglas_escritas`", "«**Como `<repo>` ya tiene reglas escritas** (`<archivo>`, `<archivo>`)»",
                   "(`<repo>/<archivo>`)", "Sin `reglas_escritas` en ningún repo, o al completar una instancia, va tal cual."):
        assert pedazo in completo, (pedazo, completo)
    assert "salvo la viñeta de la siembra" in antes, antes


def test_abrir_apunta_a_la_receta_de_la_siembra_y_la_receta_lleva_su_ubicacion_su_pregunta_y_su_cierre():
    abrir = seccion(SKILL_ABRIR, "## 7. El Paso 0 de diseño", "## 8. Mostrar, escribir y cerrar")
    assert "uno de siembra" in abrir and "`references/siembra.md`" in abrir, abrir
    assert RECETA_DE_LA_SIEMBRA.is_file(), RECETA_DE_LA_SIEMBRA
    receta = RECETA_DE_LA_SIEMBRA.read_text(encoding="utf-8")
    assert "\r" not in receta and "\u2014" not in receta and "\u2013" not in receta, "LF y sin guiones largos"
    for pedazo in ("solo lectura", "`<repo>:<ruta>@<hash>:<ini>-<fin>`", "git -C <repo> grep -n -e '' <hash> -- <ruta>",
                   "una sola pregunta", "vigentes", "forma de trabajar vieja", "porqué", "Nada se inventa",
                   "tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>", "sembrada de `<repo>:<ruta>@<hash>:<ini>-<fin>`",
                   "Candidatos a graduar", "«Por qué no es chequeo»", "`/odd-ws:cerrar`", "`\"own\": true`", "sin el sí"):
        assert pedazo in receta, (pedazo, receta)
    matriz = MATRIZ_DE_CERRAR.read_text(encoding="utf-8")
    sembrada = matriz[matriz.index("## Una regla sembrada"):matriz.index("## Los dos chequeos")]
    assert "`../../abrir/references/siembra.md`" in sembrada, sembrada
    assert (MATRIZ_DE_CERRAR.parent / "../../abrir/references/siembra.md").resolve() == RECETA_DE_LA_SIEMBRA.resolve()
    for pedazo in ("tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>", "sembrada de `<repo>:<ruta>@<hash>:<ini>-<fin>`", "paso 4", "sin el sí"):
        assert pedazo in sembrada, (pedazo, sembrada)


def test_los_textos_fijos_se_escriben_como_texto_normal_y_su_bloque_solo_los_delimita():
    antes, _ = cierre_de_completo()
    presentar = presentar_del_doctor()
    sin_problemas = presentar[presentar.index("3. **Si no hay ninguna FALTA"):presentar.index(linea_fija_sin_problemas())]
    for donde, texto in (("Lo que decides", lo_que_decides()), ("Lo que sigue", antes),
                         ("el doctor", presentar[:presentar.index("1. **La salida")]), ("Todo en orden", sin_problemas)):
        assert "solo" in texto and "delimita" in texto and "como texto normal" in texto, (donde, texto)
    for donde, texto in (("Lo que decides", lo_que_decides()), ("Lo que sigue", antes)):
        assert "con sus negritas, sin el bloque de código" in texto, (donde, texto)
    paso_5 = seccion(COMPLETO_DEL_BOOTSTRAP, "## 4. El doctor", "## 5. El siguiente paso")
    assert f"`{linea_fija_sin_problemas()}`, tal cual y como texto normal" in paso_5, paso_5


def test_git_init_en_una_raiz_fuera_de_todo_repo():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        codigo, salida, errores = correr_con_git(e, e.raiz)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (e.raiz / ".git").is_dir()
        codigo, toplevel, _ = git_aislado("rev-parse", "--show-toplevel", cwd=e.raiz)
        assert codigo == 0 and os.path.normcase(os.path.realpath(toplevel)) == os.path.normcase(os.path.realpath(e.raiz))
        lineas = salida.splitlines()
        assert "git init: repo creado" in lineas, lineas
        assert lineas.index("git init: repo creado") > lineas.index("creado .gitignore")
        assert lineas[-1].startswith("resumen:")


def test_core_hookspath_se_configura_en_local_cuando_no_tiene_valor():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        codigo, salida, _ = correr_con_git(e, e.raiz)
        assert codigo == 0
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=e.raiz)[1] == ".githooks"
        assert "core.hooksPath = .githooks: configurado (--local)" in salida.splitlines()
        assert "hooksPath" not in e.git_global.read_text(encoding="utf-8")
        assert e.git_global.read_bytes() == b""


def test_una_ruta_que_empieza_con_la_casa_va_a_la_casa_aunque_llegue_entre_comillas():
    casa = os.path.expanduser("~")
    o = b()._argumentos(["--proponer", "--spec", "~/s.json", "--raiz", "~/reglas", "--repo", "~\\app", "--repo", "~"])
    assert (o.spec, o.raiz) == (casa + "/s.json", casa + "/reglas") and list(o.repos) == [casa + "\\app", casa], o
    o = b()._argumentos(["--proponer", "--spec", "s.json", "--raiz", "~otro/reglas", "--repo", "app~"])
    assert o.raiz == "~otro/reglas" and list(o.repos) == ["app~"], "solo la casa propia"


def test_nunca_se_toca_la_config_global_ni_la_del_sistema():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        e.git_global.write_bytes(b"[user]\n\tname = Otra Persona\n")
        antes = e.git_global.read_bytes()
        antes_listado = git_aislado("config", "--global", "--list", cwd=e.base)
        codigo, _, _ = correr_con_git(e, e.raiz)
        assert codigo == 0
        assert e.git_global.read_bytes() == antes
        assert git_aislado("config", "--global", "--list", cwd=e.base) == antes_listado
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=e.raiz)[1] == ".githooks"
        assert git_aislado("config", "--global", "--get", "core.hooksPath", cwd=e.base)[0] == 1
        assert git_aislado("config", "--system", "--get", "core.hooksPath", cwd=e.base)[0] == 1
        assert e.git_sistema.read_bytes() == b""


def test_un_hookspath_global_no_cuenta_como_valor_del_repo_y_no_se_toca():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        e.git_global.write_bytes(b"[core]\n\thooksPath = /global/hooks\n")
        antes = e.git_global.read_bytes()
        codigo, salida, _ = correr_con_git(e, e.raiz)
        assert codigo == 0
        assert e.git_global.read_bytes() == antes
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=e.raiz)[1] == ".githooks"
        assert "core.hooksPath = .githooks: configurado (--local)" in salida.splitlines()


def test_un_archivo_con_permisos_sin_bit_de_ejecucion_no_lleva_aviso():
    with Escenario() as e:
        anterior = con_windows(True)
        try:
            with generadores_temporales(("extra", generador_de(("datos.txt", "x", 0o644), ("script.sh", "x", 0o700)))):
                _, salida, _ = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        finally:
            b().EN_WINDOWS = anterior
        assert "git add --chmod=+x script.sh" in salida
        assert "datos.txt" not in "".join(l for l in salida.splitlines() if "márcalo" in l)


def test_una_raiz_que_ya_es_un_repo_no_se_reinicia_y_conserva_su_hookspath_vacio():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        assert git_aislado("init", "-q", cwd=raiz)[0] == 0
        (raiz / ".git" / "marca").write_bytes(b"no me toques")
        codigo, salida, _ = correr_con_git(e, raiz)
        assert codigo == 0
        assert (raiz / ".git" / "marca").read_bytes() == b"no me toques"
        lineas = salida.splitlines()
        assert "git init: no hace falta, la raíz ya es un repo git" in lineas, lineas
        assert "core.hooksPath = .githooks: configurado (--local)" in lineas


def test_hookspath_con_otro_valor_no_se_toca_y_se_informa():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        git_aislado("config", "--local", "core.hooksPath", "otros-hooks", cwd=raiz)
        antes = (raiz / ".git" / "config").read_bytes()
        codigo, salida, _ = correr_con_git(e, raiz)
        assert codigo == 0
        assert (raiz / ".git" / "config").read_bytes() == antes
        assert "core.hooksPath = otros-hooks: no se tocó; es de otros hooks, y " + POR_EL_DOCTOR in salida.splitlines()


POR_EL_DOCTOR = "/odd-ws:doctor da la línea que llama al pre-commit de odd-ws desde tus hooks"


def test_si_ya_habia_un_pre_commit_que_no_es_el_de_odd_ws_la_propuesta_lo_dice_y_si_ya_lo_llama_tambien():
    for hooks in (".githooks", None):
        with Escenario() as e:
            if hay_repo_arriba(e.base):
                print("      (el temporal está dentro de un repo: prueba omitida)")
                return
            raiz = e.crear_raiz()
            git_aislado("init", "-q", cwd=raiz)
            if hooks:
                git_aislado("config", "--local", "core.hooksPath", hooks, cwd=raiz)
            (raiz / ".githooks").mkdir()
            (raiz / ".githooks" / "pre-commit").write_bytes(b"#!/bin/sh\necho el mio\n")
            _, salida, _ = correr_con_git(e, raiz, "--confirmar-repo", "--ensayo")
            [linea] = [linea for linea in salida.splitlines() if linea.startswith("core.hooksPath")]
            assert linea.endswith("; .githooks/pre-commit no es el de odd-ws ni lo llama, y " + POR_EL_DOCTOR), linea
            correr_con_git(e, raiz, "--confirmar-repo")
            assert (raiz / ".githooks" / "pre-commit").read_bytes() == b"#!/bin/sh\necho el mio\n", "no se pisa"
    with Escenario() as e:
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        git_aislado("config", "--local", "core.hooksPath", "otros-hooks", cwd=raiz)
        for carpeta, texto in ((".githooks", (AQUI.parent / "plantillas" / "pre-commit").read_bytes()), ("otros-hooks", b"sh .githooks/pre-commit\n")):
            (raiz / carpeta).mkdir()
            (raiz / carpeta / "pre-commit").write_bytes(texto)
        _, salida, _ = correr_con_git(e, raiz, "--confirmar-repo", "--ensayo")
        assert "core.hooksPath = otros-hooks: no se tocó: tus hooks ya llaman al pre-commit de odd-ws" in salida.splitlines(), salida
        git_aislado("config", "--local", "--unset", "core.hooksPath", cwd=raiz)
        (raiz / ".git" / "hooks" / "pre-commit").write_bytes(b"sh .githooks/pre-commit\n")
        _, salida, _ = correr_con_git(e, raiz, "--confirmar-repo", "--ensayo")
        assert "core.hooksPath: no se tocó: tus hooks ya llaman al pre-commit de odd-ws" in salida.splitlines(), salida


def test_la_propuesta_en_palabras_dice_que_el_pre_commit_que_habia_no_llama_al_de_odd_ws_y_calla_si_ya_lo_llama():
    for hooks, texto, dice in ((".githooks", b"echo el mio\n", True), (None, b"echo el mio\n", True), (".githooks", PRE_COMMIT_DE_ODD_WS, False),
                               ("otros", b"echo el mio\n", True), ("otros", b"sh .githooks/pre-commit\n", False)):
        with Escenario() as e:
            repo = e.base / "tienda-web"
            repo.mkdir()
            git_aislado("init", "-q", cwd=repo)
            (repo / "a.js").write_bytes(b"x\n")
            git_aislado("add", "a.js", cwd=repo)
            commit_aislado(repo, "x")
            if hooks:
                git_aislado("config", "--local", "core.hooksPath", hooks, cwd=repo)
            for carpeta, contenido in {".githooks": PRE_COMMIT_DE_ODD_WS, hooks or ".githooks": texto}.items():
                (repo / carpeta).mkdir()
                (repo / carpeta / "pre-commit").write_bytes(contenido)
            codigo, salida, errores = en_palabras(e, "--confirmar-repo", raiz=repo)
            assert codigo == 0, (codigo, salida, errores)
            linea = [linea for linea in salida.splitlines() if "no van a correr las pruebas de tus reglas" in linea]
            assert bool(linea) is dice and all(POR_EL_DOCTOR in una for una in linea), (hooks, texto, salida)


PRE_COMMIT_DE_ODD_WS = (AQUI.parent / "plantillas" / "pre-commit").read_bytes()


def test_hookspath_que_ya_es_githooks_no_se_vuelve_a_escribir():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        git_aislado("config", "--local", "core.hooksPath", ".githooks", cwd=raiz)
        antes = (raiz / ".git" / "config").read_bytes()
        _, salida, _ = correr_con_git(e, raiz)
        assert (raiz / ".git" / "config").read_bytes() == antes
        assert "core.hooksPath = .githooks: ya estaba" in salida.splitlines()


def test_una_raiz_dentro_de_otro_repo_no_anida_otro_ni_toca_su_config():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        externo = e.base / "externo"
        externo.mkdir()
        git_aislado("init", "-q", cwd=externo)
        antes = (externo / ".git" / "config").read_bytes()
        raiz = externo / "sub" / "instancia"
        codigo, salida, _ = correr_con_git(e, raiz)
        assert codigo == 0
        assert not (raiz / ".git").exists() and not (externo / "sub" / ".git").exists()
        assert (externo / ".git" / "config").read_bytes() == antes
        lineas = salida.splitlines()
        assert any(l.startswith("git init: no se hizo; la raíz está dentro del repo ") and "externo" in l for l in lineas), lineas
        assert any(l.startswith("core.hooksPath: no se tocó; la raíz está dentro del repo ") and l.endswith(", que no es la instancia") for l in lineas), lineas
        assert (raiz / "workspace.config.json").is_file()


def test_una_raiz_que_es_subcarpeta_de_un_repo_existente_tampoco_se_toca():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        externo = e.base / "externo"
        (externo / "sub").mkdir(parents=True)
        git_aislado("init", "-q", cwd=externo)
        antes = (externo / ".git" / "config").read_bytes()
        codigo, salida, _ = correr_con_git(e, externo / "sub")
        assert codigo == 0
        assert (externo / ".git" / "config").read_bytes() == antes
        assert not (externo / "sub" / ".git").exists()
        assert "core.hooksPath = .githooks: configurado (--local)" not in salida


def test_ensayo_no_ejecuta_nada_de_git_y_dice_que_haria():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        e.archivo_spec()
        antes = arbol(e.base)
        codigo, salida, errores = correr_con_git(e, e.raiz, "--ensayo")
        assert codigo == 0 and errores == ""
        assert not e.raiz.exists()
        assert arbol(e.base) == antes
        lineas = salida.splitlines()
        assert "git init: se haría (la raíz no está en ningún repo)" in lineas, lineas
        assert "core.hooksPath = .githooks: se configuraría (--local)" in lineas
        assert lineas[-1].startswith("ensayo:")


def test_ensayo_en_un_repo_existente_no_escribe_su_config():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        e.archivo_spec()
        antes = arbol(e.base)
        codigo, salida, _ = correr_con_git(e, raiz, "--ensayo")
        assert codigo == 0 and arbol(e.base) == antes
        assert "core.hooksPath = .githooks: se configuraría (--local)" in salida.splitlines()
        assert "git init: no hace falta, la raíz ya es un repo git" in salida.splitlines()


def test_ensayo_dentro_de_otro_repo_dice_que_no_tocaria_nada():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        externo = e.base / "externo"
        externo.mkdir()
        git_aislado("init", "-q", cwd=externo)
        codigo, salida, _ = correr_con_git(e, externo / "nueva", "--ensayo")
        assert codigo == 0
        assert any(l.startswith("git init: no se hizo; la raíz está dentro del repo ") for l in salida.splitlines())
        assert not (externo / "nueva").exists()


def test_sin_git_instalado_los_archivos_salen_y_la_salida_es_cero():
    with Escenario() as e:
        vacio = e.base / "path-vacio"
        vacio.mkdir()
        spec = e.archivo_spec()
        programa = (
            "import sys\n"
            "sys.path.insert(0, %r)\n"
            "import bootstrap\n"
            "bootstrap.registrar_generador('instalacion', lambda spec: [bootstrap.AccionDeGit(bootstrap.GIT_INIT, None), bootstrap.AccionDeGit(bootstrap.GIT_HOOKS, '.githooks')])\n"
            "sys.exit(bootstrap.principal(['--spec', %r, '--raiz', %r]))\n"
        ) % (str(AQUI), str(spec), str(e.raiz))
        entorno = {**os.environ, "PATH": str(vacio)}
        resultado = subprocess.run([sys.executable, "-W", "error", "-c", programa], capture_output=True, env=entorno, timeout=120)
        salida = resultado.stdout.decode("utf-8")
        assert resultado.returncode == 0, resultado.stderr
        assert (e.raiz / "workspace.config.json").is_file()
        assert not (e.raiz / ".git").exists()
        lineas = salida.splitlines()
        assert "git init: no se hizo; git no está instalado" in lineas, lineas
        assert "core.hooksPath: no se tocó; git no está instalado" in lineas


def test_un_git_que_falla_se_informa_sin_cambiar_la_salida():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        original = b()._git

        def roto(argumentos, **opciones):
            if "init" in argumentos:
                return 1, "", "fatal: no se puede crear el repo"
            return original(argumentos, **opciones)

        b()._git = roto
        try:
            codigo, salida, _ = correr_con_git(e, e.raiz)
        finally:
            b()._git = original
        assert codigo == 0
        assert "git init: falló: fatal: no se puede crear el repo" in salida.splitlines()
        assert not (e.raiz / ".git").exists()
        assert (e.raiz / "workspace.config.json").is_file()


def test_el_estado_de_git_se_vuelve_a_mirar_al_aplicar_y_no_se_confia_en_el_plan():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        with generadores_temporales(("instalacion", instalacion_git())):
            plan = b().planificar(e.spec(), raiz)
            assert [p.modo for p in plan.pasos_git] == ["hacer", "hacer"]
            git_aislado("init", "-q", cwd=raiz)
            git_aislado("config", "--local", "core.hooksPath", "otros-hooks", cwd=raiz)
            resultados = b().aplicar(plan, raiz)
        assert resultados.git == ["git init: no hace falta, la raíz ya es un repo git", "core.hooksPath = otros-hooks: no se tocó; es de otros hooks, y " + POR_EL_DOCTOR]
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=raiz)[1] == "otros-hooks"


def escribir_hooks_propios(raiz, marcador, nombres):
    for nombre in nombres:
        hook = raiz / ".git" / "hooks" / nombre
        hook.write_bytes(f"#!/bin/sh\necho {nombre} >> '{marcador.as_posix()}'\nexit 0\n".encode("utf-8"))
        hook.chmod(0o755)


def commit_aislado(raiz, mensaje):
    return git_aislado("-c", "user.name=prueba", "-c", "user.email=prueba@example.com", "commit", "-q", "-m", mensaje, cwd=raiz)


def hooks_que_corrieron(marcador):
    return sorted(marcador.read_text(encoding="utf-8").split()) if marcador.exists() else []


def test_unos_hooks_propios_no_se_apagan_y_se_informa():
    for ensayo in ([], ["--ensayo"]):
        with Escenario() as e:
            if hay_repo_arriba(e.base):
                print("      (el temporal está dentro de un repo: prueba omitida)")
                return
            raiz = e.crear_raiz()
            git_aislado("init", "-q", cwd=raiz)
            marcador = e.base / "marcador.txt"
            escribir_hooks_propios(raiz, marcador, ("pre-commit", "commit-msg"))
            (raiz / "a.txt").write_bytes(b"a\n")
            git_aislado("add", "a.txt", cwd=raiz)
            assert commit_aislado(raiz, "antes")[0] == 0
            assert hooks_que_corrieron(marcador) == ["commit-msg", "pre-commit"]
            marcador.unlink()
            antes = (raiz / ".git" / "config").read_bytes()
            codigo, salida, errores = correr_con_git(e, raiz, "--confirmar-repo", *ensayo)
            assert codigo == 0 and errores == "", (codigo, errores)
            carpeta = os.path.normpath(str(raiz / ".git" / "hooks"))
            esperada = f"core.hooksPath: no se tocó; hay hooks propios en {carpeta} (commit-msg, pre-commit), que dejarían de correr; {POR_EL_DOCTOR}"
            assert esperada in salida.splitlines(), salida
            assert "configurado" not in salida and "se configuraría" not in salida
            assert (raiz / ".git" / "config").read_bytes() == antes
            assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=raiz)[0] == 1
            if not ensayo:
                (raiz / "b.txt").write_bytes(b"b\n")
                git_aislado("add", "b.txt", cwd=raiz)
                assert commit_aislado(raiz, "despues")[0] == 0
                assert hooks_que_corrieron(marcador) == ["commit-msg", "pre-commit"]


def test_un_repo_nuevo_con_solo_hooks_de_ejemplo_si_se_configura():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        assert any(n.endswith(".sample") for n in os.listdir(raiz / ".git" / "hooks"))
        codigo, salida, _ = correr_con_git(e, raiz)
        assert codigo == 0 and "core.hooksPath = .githooks: configurado (--local)" in salida.splitlines()
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=raiz)[1] == ".githooks"


def test_un_worktree_enlazado_no_se_toca_y_el_repo_principal_queda_igual():
    for ensayo in ([], ["--ensayo"]):
        with Escenario() as e:
            if hay_repo_arriba(e.base):
                print("      (el temporal está dentro de un repo: prueba omitida)")
                return
            principal = e.base / "principal"
            principal.mkdir()
            git_aislado("init", "-q", cwd=principal)
            (principal / "x.txt").write_bytes(b"x\n")
            git_aislado("add", "x.txt", cwd=principal)
            assert commit_aislado(principal, "x")[0] == 0
            wt = e.base / "wt"
            assert git_aislado("worktree", "add", "-q", str(wt), cwd=principal)[0] == 0
            antes = (principal / ".git" / "config").read_bytes()
            codigo, salida, errores = correr_con_git(e, wt, "--confirmar-repo", *ensayo)
            assert codigo == 0 and errores == "", (codigo, errores)
            assert "core.hooksPath: no se tocó; la raíz es un worktree enlazado y --local cambiaría la config de todos sus checkouts; " + POR_EL_DOCTOR in salida.splitlines(), salida
            assert (principal / ".git" / "config").read_bytes() == antes
            assert git_aislado("config", "--get", "core.hooksPath", cwd=principal)[0] == 1
            assert git_aislado("config", "--get", "core.hooksPath", cwd=wt)[0] == 1


def test_un_hookspath_que_viene_de_un_include_cuenta_como_valor_propio():
    for ensayo in ([], ["--ensayo"]):
        with Escenario() as e:
            if hay_repo_arriba(e.base):
                print("      (el temporal está dentro de un repo: prueba omitida)")
                return
            raiz = e.crear_raiz()
            git_aislado("init", "-q", cwd=raiz)
            incluido = e.base / "incluido.cfg"
            incluido.write_bytes(b"[core]\n\thooksPath = hooks-del-usuario\n")
            git_aislado("config", "--local", "include.path", incluido.as_posix(), cwd=raiz)
            assert git_aislado("config", "--get", "core.hooksPath", cwd=raiz)[1] == "hooks-del-usuario"
            antes = (raiz / ".git" / "config").read_bytes()
            codigo, salida, _ = correr_con_git(e, raiz, *ensayo)
            assert codigo == 0
            assert "core.hooksPath = hooks-del-usuario: no se tocó; es de otros hooks, y " + POR_EL_DOCTOR in salida.splitlines(), salida
            assert (raiz / ".git" / "config").read_bytes() == antes
            assert git_aislado("config", "--get", "core.hooksPath", cwd=raiz)[1] == "hooks-del-usuario"


def test_un_hookspath_vacio_en_la_config_local_cuenta_como_valor_propio():
    for ensayo in ([], ["--ensayo"]):
        with Escenario() as e:
            if hay_repo_arriba(e.base):
                print("      (el temporal está dentro de un repo: prueba omitida)")
                return
            raiz = e.crear_raiz()
            git_aislado("init", "-q", cwd=raiz)
            git_aislado("config", "--local", "core.hooksPath", "", cwd=raiz)
            assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=raiz)[:2] == (0, "")
            antes = (raiz / ".git" / "config").read_bytes()
            codigo, salida, _ = correr_con_git(e, raiz, *ensayo)
            assert codigo == 0
            assert "core.hooksPath = (vacío): no se tocó; es de otros hooks, y " + POR_EL_DOCTOR in salida.splitlines(), salida
            assert (raiz / ".git" / "config").read_bytes() == antes


def test_los_permisos_sin_escritura_del_dueno_se_rechazan_en_el_plan():
    with Escenario() as e:
        raiz = e.crear_raiz()
        for permisos in (0o555, 0o444, 0o000, 0o100, 0o577, 0o400):
            with generadores_temporales(("extra", generador_de(("g", "x", permisos)))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan as error:
                    assert str(error) == f"los permisos de g deben incluir la escritura del dueño (0o200), no {oct(permisos)}", str(error)
                else:
                    raise AssertionError(f"se aceptó {oct(permisos)}")
        for permisos in (0o200, 0o600, 0o644, 0o700, 0o755, 0o777):
            with generadores_temporales(("extra", generador_de(("g", "x", permisos)))):
                assert permisos_de(b().planificar(e.spec(), raiz), "g") == permisos


def test_con_las_variables_de_git_del_usuario_la_decision_es_la_misma():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        otro = e.base / "otro"
        otro.mkdir()
        git_aislado("init", "-q", cwd=otro)
        antes = (otro / ".git" / "config").read_bytes()
        previo = {c: os.environ.get(c) for c in ("GIT_DIR", "GIT_WORK_TREE")}
        os.environ["GIT_DIR"] = str(otro / ".git")
        os.environ["GIT_WORK_TREE"] = str(otro)
        try:
            codigo, salida, errores = correr_con_git(e, e.raiz)
        finally:
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (e.raiz / ".git").is_dir()
        assert git_aislado("config", "--local", "--get", "core.hooksPath", cwd=e.raiz)[1] == ".githooks"
        assert (otro / ".git" / "config").read_bytes() == antes
        assert "git init: repo creado" in salida.splitlines()


def test_un_git_que_pasa_el_plazo_se_informa_y_la_salida_sigue_en_cero():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        anterior = b().PLAZO_DE_GIT
        corrida = b().subprocess.run

        def git_durmiente(argv, *args, **kwargs):
            if argv and argv[0] == "git":
                argv = [sys.executable, "-c", "import time; time.sleep(30)"]
            return corrida(argv, *args, **kwargs)

        b().PLAZO_DE_GIT = 0.5
        b().subprocess.run = git_durmiente
        try:
            codigo, salida, errores = correr_con_git(e, e.raiz)
        finally:
            b().subprocess.run = corrida
            b().PLAZO_DE_GIT = anterior
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        assert any(l.startswith("git init: falló: git no respondió en ") for l in lineas), lineas
        assert (e.raiz / "workspace.config.json").is_file() and not (e.raiz / ".git").exists()


def nombre_corto(ruta):
    import ctypes

    buffer = ctypes.create_unicode_buffer(1024)
    ctypes.windll.kernel32.GetShortPathNameW(str(ruta), buffer, 1024)
    return buffer.value


def repo_listo(e, nombre="instancia-con-nombre-largo"):
    raiz = e.base / nombre
    raiz.mkdir()
    git_aislado("init", "-q", cwd=raiz)
    return raiz


def esta_configurado(raiz):
    return git_aislado("config", "--local", "--get", "core.hooksPath", cwd=raiz)[1] == ".githooks"


def test_una_raiz_relativa_que_ya_es_repo_se_configura():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = repo_listo(e, "inst")
        spec = e.archivo_spec()
        anterior = os.getcwd()
        os.chdir(e.base)
        try:
            with generadores_temporales(("instalacion", instalacion_git())):
                codigo, salida, errores = correr(["--spec", str(spec), "--raiz", "inst"])
        finally:
            os.chdir(anterior)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "git init: no hace falta, la raíz ya es un repo git" in salida.splitlines(), salida
        assert esta_configurado(raiz)


def test_una_raiz_con_nombre_corto_8_3_que_ya_es_repo_se_configura():
    if os.name != "nt":
        print("      (solo Windows: los nombres 8.3 no existen en POSIX)")
        return
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = repo_listo(e)
        corto = nombre_corto(raiz)
        if os.path.normcase(corto) == os.path.normcase(str(raiz)):
            print("      (el volumen no genera nombres 8.3: prueba omitida)")
            return
        codigo, salida, errores = correr_con_git(e, Path(corto))
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "git init: no hace falta, la raíz ya es un repo git" in salida.splitlines(), salida
        assert esta_configurado(raiz)


def test_una_raiz_que_es_un_enlace_a_un_repo_se_configura_en_el_repo_real():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        real = repo_listo(e, "real")
        enlace = e.base / "enlace"
        if not crear_enlace(enlace, real):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        codigo, salida, errores = correr_con_git(e, enlace)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "git init: no hace falta, la raíz ya es un repo git" in salida.splitlines(), salida
        assert esta_configurado(real)


MENSAJE_CONFIG_DISTINTA = (
    "la config de la spec no es la de {}/workspace.config.json, que ya existe: el bootstrap no la reescribe, "
    "así que la spec tiene que traerla tal cual (o cámbiala a mano antes)"
)
MENSAJE_LOCAL_DISTINTO = (
    "el local de la spec no es el de {}/workspace.local.json (sin plugin_root), que ya existe: el bootstrap no lo reescribe, "
    "así que la spec tiene que traerlo tal cual"
)


def con_nota(e, valor):
    spec = e.spec()
    spec["config"]["nota"] = valor
    return spec


def rechazo_por_distinta(e, spec, previos, mensaje, extra=()):
    raiz = e.raiz_aceptada()
    for nombre, datos in previos.items():
        (raiz / nombre).write_bytes(datos)
    ruta = e.archivo_spec(spec)
    antes = foto(e.base)
    codigo, salida, errores = correr(["--spec", str(ruta), "--raiz", str(raiz), *extra])
    assert codigo == 2 and salida == "", (codigo, salida, errores)
    assert errores == "error: " + mensaje.format(raiz) + "\n", errores
    assert foto(e.base) == antes


def test_una_config_distinta_por_una_clave_se_rechaza_sin_escribir_nada():
    with Escenario() as e:
        en_disco = e.spec()["config"]
        sobra_en_la_spec = e.spec()
        sobra_en_la_spec["config"]["defaults"] = {"mold_source": "repo"}
        rechazo_por_distinta(e, sobra_en_la_spec, {"workspace.config.json": json.dumps(en_disco).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA)
    with Escenario() as e:
        con_de_mas = dict(e.spec()["config"], defaults={"mold_source": "repo"})
        rechazo_por_distinta(e, e.spec(), {"workspace.config.json": json.dumps(con_de_mas).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA, ["--ensayo"])


def test_una_config_distinta_por_un_valor_se_rechaza_sin_escribir_nada():
    with Escenario() as e:
        en_disco = e.spec()["config"]
        en_disco["layers"]["capa-ñ"]["extensions"] = [".otra"]
        rechazo_por_distinta(e, e.spec(), {"workspace.config.json": json.dumps(en_disco).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA)


def test_lo_distinto_se_rechaza_tambien_cuando_el_archivo_trae_bom():
    with Escenario() as e:
        en_disco = e.spec()["config"]
        en_disco["layers"]["capa-ñ"]["extensions"] = [".otra"]
        rechazo_por_distinta(e, e.spec(), {"workspace.config.json": b"\xef\xbb\xbf" + json.dumps(en_disco).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA)
    with Escenario() as e:
        en_disco = dict(e.spec()["local"], nota="x")
        rechazo_por_distinta(e, e.spec(), {"workspace.local.json": b"\xef\xbb\xbf" + json.dumps(en_disco).encode("utf-8")}, MENSAJE_LOCAL_DISTINTO)


def test_una_ruta_de_repo_relativa_en_la_spec_se_rechaza_antes_de_compararla_con_lo_existente():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").write_bytes(json.dumps(dict(e.spec()["config"], nota="otra")).encode("utf-8"))
        spec = e.spec()
        spec["local"]["repos"]["repo-a"]["path"] = "relativa/al/cwd"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 2 and salida == "", (codigo, errores)
        assert errores == "error: local.repos.repo-a.path debe ser una ruta absoluta, no 'relativa/al/cwd'\n", errores


def test_una_config_distinta_por_el_tipo_se_rechaza_aunque_python_las_iguale():
    casos = [(1, True), (True, 1), (0, False), (False, 0), (1, 1.0), (1.0, 1), ([1], [True]), ({"a": 0}, {"a": False})]
    for en_disco, en_la_spec in casos:
        with Escenario() as e:
            disco = e.spec()
            disco["config"]["nota"] = en_disco
            assert (en_disco == en_la_spec) is True
            rechazo_por_distinta(e, con_nota(e, en_la_spec), {"workspace.config.json": json.dumps(disco["config"]).encode("utf-8")}, MENSAJE_CONFIG_DISTINTA)


def test_una_config_igual_con_otro_orden_de_claves_otro_formato_y_bom_se_acepta():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        config = e.spec()["config"]
        al_reves = json.dumps(dict(reversed(list(config.items()))), indent=4, sort_keys=False, ensure_ascii=True)
        datos = b"\xef\xbb\xbf" + al_reves.replace("\n", "\r\n").encode("utf-8")
        (raiz / "workspace.config.json").write_bytes(datos)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "ya existía workspace.config.json" in salida.splitlines()
        assert (raiz / "workspace.config.json").read_bytes() == datos


def test_una_config_igual_con_claves_anidadas_en_otro_orden_se_acepta():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        spec = e.spec()
        spec["config"]["nota"] = {"b": [1, {"y": 2, "x": 1}], "a": None}
        disco = {"nota": {"a": None, "b": [1, {"x": 1, "y": 2}]}, **{k: v for k, v in spec["config"].items() if k != "nota"}}
        (raiz / "workspace.config.json").write_bytes(json.dumps(disco).encode("utf-8"))
        codigo, _, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", errores


def test_un_local_distinto_se_rechaza_sin_escribir_nada():
    with Escenario() as e:
        otro = e.base / "otro-repo"
        otro.mkdir()
        en_disco = {"repos": {"repo-a": {"path": str(otro)}}}
        rechazo_por_distinta(e, e.spec(), {"workspace.local.json": json.dumps(en_disco).encode("utf-8")}, MENSAJE_LOCAL_DISTINTO)
    with Escenario() as e:
        en_disco = dict(e.spec()["local"], nota="x")
        rechazo_por_distinta(e, e.spec(), {"workspace.local.json": json.dumps(en_disco).encode("utf-8")}, MENSAJE_LOCAL_DISTINTO, ["--ensayo"])
    with Escenario() as e:
        spec = e.spec()
        del spec["local"]
        en_disco = e.spec()["local"]
        rechazo_por_distinta(e, spec, {"workspace.local.json": json.dumps(en_disco).encode("utf-8")}, MENSAJE_LOCAL_DISTINTO)


def test_un_local_distinto_por_el_tipo_se_rechaza_aunque_python_lo_iguale():
    for en_disco, en_la_spec in [(1, True), (True, 1), (0, False), (1, 1.0)]:
        with Escenario() as e:
            spec = e.spec()
            spec["local"]["nota"] = en_la_spec
            disco = dict(e.spec()["local"], nota=en_disco)
            rechazo_por_distinta(e, spec, {"workspace.local.json": json.dumps(disco).encode("utf-8")}, MENSAJE_LOCAL_DISTINTO)


def test_un_local_igual_sin_plugin_root_se_acepta_y_el_plugin_root_del_disco_no_cuenta():
    for disco in (lambda local: local, lambda local: dict(local, plugin_root="C:/otro/plugin"), lambda local: {"plugin_root": "x", **local}):
        with Escenario() as e:
            raiz = e.crear_raiz()
            datos = ("\n".join(json.dumps(disco(e.spec()["local"]), indent=2, sort_keys=True).splitlines()) + "\r\n").encode("utf-8")
            (raiz / "workspace.local.json").write_bytes(datos)
            codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
            assert codigo == 0 and errores == "", (codigo, errores)
            assert "ya existía workspace.local.json" in salida.splitlines()
            assert (raiz / "workspace.local.json").read_bytes() == datos


def test_un_local_en_disco_solo_con_plugin_root_iguala_a_una_spec_sin_local():
    with Escenario() as e:
        raiz = e.crear_raiz()
        spec = e.spec()
        spec["config"]["repos"] = {}
        spec["config"]["layers"] = {"capa-ñ": {"extensions": [".ext"]}}
        del spec["local"]
        (raiz / "workspace.local.json").write_bytes(json.dumps({"plugin_root": "x"}).encode("utf-8"))
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "ya existía workspace.local.json" in salida.splitlines()


def test_la_config_se_compara_aunque_el_local_no_exista_y_al_reves():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").write_bytes(json.dumps(e.spec()["config"]).encode("utf-8"))
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "creado workspace.local.json" in salida.splitlines(), (salida, errores)
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "workspace.local.json").write_bytes(json.dumps(e.spec()["local"]).encode("utf-8"))
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and "creado workspace.config.json" in salida.splitlines(), (salida, errores)


def test_una_raiz_sin_config_ni_local_se_comporta_como_antes():
    with Escenario() as e:
        raiz = e.crear_raiz()
        (raiz / "propio.txt").write_bytes(b"mio")
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 0 and errores == ""
        assert salida.splitlines()[:3] == ["creado workspace.config.json", "creado workspace.local.json", "creado .gitignore"]
        assert salida.splitlines()[-1] == "resumen: 3 creados, 0 ya existían"


def test_un_archivo_existente_que_no_se_puede_leer_como_json_mantiene_el_mensaje_de_antes():
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").write_bytes(b"\xff\x00 no es json")
        ruta = e.archivo_spec()
        codigo, salida, errores = correr(["--spec", str(ruta), "--raiz", str(raiz)])
        assert codigo == 2 and salida == ""
        assert errores.startswith("error: la config no es válida (combinada con lo que ya existe en la instancia): workspace.config.json no se puede leer como JSON: "), errores
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.local.json").write_bytes(b"{no es json")
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 2 and salida == ""
        assert errores.startswith("error: la config no es válida (combinada con lo que ya existe en la instancia): workspace.local.json no se puede leer como JSON: "), errores
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").write_bytes(b"[]")
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 2 and errores == "error: la config no es válida (combinada con lo que ya existe en la instancia): workspace.config.json debe ser un objeto JSON\n", errores
    with Escenario() as e:
        raiz = e.raiz_aceptada()
        (raiz / "workspace.config.json").mkdir()
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(raiz)])
        assert codigo == 2 and errores.startswith("error: la config no es válida: workspace.config.json ya existe en la instancia y no se puede leer: "), errores


def test_si_git_desaparece_entre_la_consulta_y_la_escritura_se_informa_sin_romper():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        original = b()._git

        def desaparece(argumentos, **opciones):
            if "init" in argumentos or "--get" not in argumentos and "config" in argumentos:
                return None
            return original(argumentos, **opciones)

        b()._git = desaparece
        try:
            codigo, salida, errores = correr_con_git(e, e.raiz)
        finally:
            b()._git = original
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        assert "git init: no se hizo; git no está instalado" in lineas, lineas
        assert not (e.raiz / ".git").exists()


def test_si_no_se_puede_leer_el_hookspath_no_se_escribe():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        git_aislado("init", "-q", cwd=raiz)
        antes = (raiz / ".git" / "config").read_bytes()
        original = b()._git

        def ilegible(argumentos):
            if "--get" in argumentos:
                return 128, "", "fatal: bad config line 1"
            return original(argumentos)

        b()._git = ilegible
        try:
            codigo, salida, _ = correr_con_git(e, raiz)
        finally:
            b()._git = original
        assert codigo == 0
        assert (raiz / ".git" / "config").read_bytes() == antes
        assert "core.hooksPath: no se tocó; no se pudo leer su valor (fatal: bad config line 1)" in salida.splitlines()


def test_si_git_no_puede_leer_un_repo_de_arriba_no_se_inicia_otro():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        externo = e.base / "externo"
        (externo / ".git").mkdir(parents=True)
        original = b()._git

        def ownership(argumentos):
            if "rev-parse" in argumentos:
                return 128, "", "fatal: detected dubious ownership in repository"
            return original(argumentos)

        b()._git = ownership
        try:
            codigo, salida, _ = correr_con_git(e, externo / "instancia")
        finally:
            b()._git = original
        assert codigo == 0
        assert not (externo / "instancia" / ".git").exists()
        lineas = salida.splitlines()
        assert any(l.startswith("git init: no se hizo; hay un repo git arriba de la raíz que git no pudo leer") for l in lineas), lineas
        assert "core.hooksPath: no se tocó; hay un repo git arriba de la raíz que git no pudo leer" in lineas, lineas


def test_los_comandos_de_git_son_solo_locales_y_con_la_raiz_como_directorio():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        original, llamadas = b()._git, []

        def espia(argumentos):
            llamadas.append(list(argumentos))
            return original(argumentos)

        b()._git = espia
        try:
            assert correr_con_git(e, e.raiz)[0] == 0
        finally:
            b()._git = original
        assert llamadas
        for llamada in llamadas:
            assert llamada[0] == "-C", llamada
            assert "--global" not in llamada and "--system" not in llamada, llamada
        escrituras = [l for l in llamadas if "config" in l and "--get" not in l]
        assert len(escrituras) == 1 and "--local" in escrituras[0] and escrituras[0][-2:] == ["core.hooksPath", ".githooks"], escrituras


def test_las_acciones_de_git_se_rechazan_si_son_invalidas():
    with Escenario() as e:
        raiz = e.crear_raiz()
        casos = [
            [b().AccionDeGit("clonar", None)],
            [b().AccionDeGit(b().GIT_HOOKS, "../fuera")],
            [b().AccionDeGit(b().GIT_HOOKS, "/abs")],
            [b().AccionDeGit(b().GIT_HOOKS, None)],
            [b().AccionDeGit(b().GIT_HOOKS, "--global")],
            [b().AccionDeGit(b().GIT_INIT, "--bare")],
            [b().AccionDeGit(b().GIT_INIT, None), b().AccionDeGit(b().GIT_INIT, None)],
        ]
        for acciones in casos:
            with generadores_temporales(("extra", generador_de(*acciones))):
                try:
                    b().planificar(e.spec(), raiz)
                except b().ErrorDePlan:
                    pass
                else:
                    raise AssertionError(f"se aceptó {acciones!r}")


def test_las_acciones_de_git_no_corren_si_fallaron_los_archivos():
    with Escenario() as e:
        raiz = e.crear_raiz()
        original, llamadas = b()._git, []
        b()._git = lambda argumentos: llamadas.append(list(argumentos)) or original(argumentos)
        try:
            with generadores_temporales(("a", generador_de(("d/x.txt", "x"))), ("b", instalacion_git())):
                plan = b().planificar(e.spec(), raiz)
                llamadas.clear()
                (raiz / "d").write_bytes(b"archivo en el lugar de la carpeta")
                try:
                    b().aplicar(plan, raiz)
                except b().ErrorDeAplicacion:
                    pass
                else:
                    raise AssertionError("no falló")
        finally:
            b()._git = original
        assert llamadas == []
        assert not (raiz / ".git").exists()


def test_las_acciones_de_git_respetan_la_raiz_real_del_plan():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        raiz = e.crear_raiz()
        fuera = e.base / "fuera"
        fuera.mkdir()
        original = b()._publicar
        estado = {"llamadas": 0, "enlace": None}

        def publicar(*a, **k):
            resultado = original(*a, **k)
            estado["llamadas"] += 1
            if estado["llamadas"] == 3:
                os.rename(raiz, e.base / "instancia-movida")
                estado["enlace"] = crear_enlace(raiz, fuera)
            return resultado

        b()._publicar = publicar
        try:
            codigo, salida, errores = correr_con_git(e, raiz)
        finally:
            b()._publicar = original
        if not estado["enlace"]:
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        assert codigo == 2 and "raíz" in errores, (codigo, errores)
        assert os.listdir(fuera) == []
        assert not (fuera / ".git").exists()


def test_el_informe_dice_en_cada_modo_lo_que_se_hizo_con_git_en_un_repo_propio():
    with Escenario() as e:
        if hay_repo_arriba(e.base):
            print("      (el temporal está dentro de un repo: prueba omitida)")
            return
        assert correr_con_git(e, e.raiz)[0] == 0
        codigo, salida, _ = correr_con_git(e, e.raiz)
        lineas = salida.splitlines()
        assert codigo == 0
        assert "git init: no hace falta, la raíz ya es un repo git" in lineas
        assert "core.hooksPath = .githooks: ya estaba" in lineas


def test_proponer_dos_repos_en_carpetas_del_mismo_nombre_les_da_nombres_distintos_y_no_pierde_ninguno():
    with Escenario() as e:
        for ruta in ("cliente/api", "servidor/api"):
            repo_con_archivos(e.base / ruta, {"a.ts": b"a"})
        repos = proponer_repos(e, ["cliente/api", "servidor/api"])
        assert {nombre: Path(repo["ruta"]).parent.name for nombre, repo in repos.items()} == {"api": "cliente", "api-2": "servidor"}, repos


def test_una_ruta_de_otra_unidad_no_esta_dentro_y_no_corta_el_plan():
    ajena, raiz = ("C:\\Temp\\spec.json", "D:\\equipo\\inst") if os.name == "nt" else ("spec.json", "/equipo/inst")
    assert b()._dentro(ajena, raiz) is False and b()._dentro(os.path.join(raiz, "tickets"), raiz) is True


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


def test_despues_del_si_la_respuesta_empieza_directo_con_la_aplicacion_sin_frases_antes():
    paso4 = seccion(COMPLETO_DEL_BOOTSTRAP, "## 3. La aplicación", "## 4. El doctor")
    assert "empieza directamente con el título `**La aplicación**`, sin ninguna frase antes" in paso4, paso4[:400]


def test_las_extensiones_sin_capa_se_escriben_como_las_da_proponer_con_los_parentesis():
    paso3 = con_sus_references(paso_3_del_bootstrap())
    assert "escritas como las da `--proponer`" in paso3 and "`(sin extensión)`, con los paréntesis" in paso3, paso3[:400]


def test_el_que_significa_de_cada_repo_lleva_el_nombre_del_repo_y_no_un_repo_literal():
    paso3 = con_sus_references(paso_3_del_bootstrap())
    assert "| Repo | `<repo>` → `<ruta>` |" in paso3 and "`local.repos.<repo>.path`" in paso3, paso3[:400]
    assert ("La columna «Qué significa» va tal cual, salvo el `<repo>` de la fila «Repo», que lleva el nombre corto de ese repo, "
            "como en «Propuesta»") in paso3, paso3[:400]
    assert "y el `<por qué>` de la fila «Extensiones sin capa»" in paso3, paso3[:400]


def test_la_spec_se_escribe_con_la_herramienta_de_archivos_y_nunca_con_un_heredoc():
    spec = seccion(COMPLETO_DEL_BOOTSTRAP, "## 1. La spec", "## 2. La propuesta y el ensayo")
    assert "Edítala con la herramienta de archivos, no con un heredoc ni con `echo`" in spec, spec[:400]
    assert "las barras invertidas de las rutas de Windows rompen el JSON" in spec, spec[:400]


def test_el_bootstrap_y_el_doctor_describen_en_espanol_cada_comando_que_corren():
    for skill in (SKILL_BOOTSTRAP, SKILL_DOCTOR):
        texto = skill.read_text(encoding="utf-8")
        assert "también la descripción de cada comando que corres" in texto and "va en español" in texto, skill


def test_la_descripcion_del_doctor_dice_que_hace_sin_jerga_interna_y_conserva_cuando_usarlo():
    cabecera = SKILL_DOCTOR.read_text(encoding="utf-8").split("\n---\n", 1)[0]
    descripcion = next(l for l in cabecera.split("\n") if l.startswith("description:"))
    assert "Capa 0" not in descripcion and "plantilla ODD" not in descripcion, descripcion
    assert descripcion.startswith("description: Revisa tu máquina y esta instancia"), descripcion
    assert "Usar cuando un hook no corre" in descripcion and "después de actualizar el plugin" in descripcion, descripcion



def registro_del_home(e):
    return e.home / ".odd-ws" / "instancias.json"


def registrado(repo, ruta, ensayo=False):
    if ensayo:
        return f"registraría {repo} en ~/.odd-ws/instancias.json: desde {ruta}, los hooks encontrarían esta instancia"
    return f"registrado {repo} en ~/.odd-ws/instancias.json: desde {ruta}, los hooks encuentran esta instancia"


PASOS_POR_HOST = {
    "claude-code": ("paso de claude-code: claude plugin install odd-ws@odd-ws --scope local, corrido en {}; después, "
                    "/reload-plugins en la sesión que ya esté abierta ahí"),
    "codex": ("paso de codex: ninguno; el plugin es de usuario y sus hooks, con su confianza en /hooks, ya corren en {} y encuentran esta "
              "instancia por el registro"),
    "pi": "paso de pi: ninguno; el paquete es global y sus hooks ya corren en {} y encuentran esta instancia por el registro",
}


def lineas_del_registro(salida):
    return [linea for linea in salida.splitlines() if linea.startswith(("registr", "no se registr", "paso de ", "registro:"))]


def test_aplicar_registra_los_repos_de_git_y_deja_un_paso_por_host_en_los_dos_perfiles():
    for perfil in ("completo", "controles"):
        for hosts in (None, ["claude-code", "codex", "pi"]):
            with Escenario() as e:
                spec = e.spec()
                if perfil == "controles":
                    spec["config"]["profile"] = "controles"
                if hosts:
                    spec["config"]["hosts"] = hosts
                assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
                codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])
                assert codigo == 0 and errores == "", (perfil, hosts, codigo, errores)
                esperadas = [registrado("repo-a", e.repo)] + [PASOS_POR_HOST[host].format(e.repo) for host in hosts or ["claude-code"]]
                assert lineas_del_registro(salida) == esperadas, (perfil, hosts, salida)
                assert salida.splitlines()[-1].startswith("resumen: "), salida
                datos = json.loads(registro_del_home(e).read_text(encoding="utf-8"))
                assert datos == {"version": 1, "repos": {os.path.realpath(e.repo): str(e.raiz)}}, datos
                busqueda = importlib.import_module("config_loader").buscar_instancia(dict(os.environ), str(e.repo))
                assert busqueda.por_registro and busqueda.raiz == e.raiz, busqueda


def test_aplicar_con_repos_que_no_son_de_git_no_registra_ni_cambia_su_salida():
    with Escenario() as e:
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_del_registro(salida) == [] and "registr" not in salida, salida
        assert not registro_del_home(e).exists()


def test_el_ensayo_dice_que_registraria_sin_escribir_el_registro_ni_dar_pasos():
    with Escenario() as e:
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        spec = e.spec()
        spec["config"]["hosts"] = ["claude-code", "codex"]
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz), "--ensayo"])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_del_registro(salida) == [registrado("repo-a", e.repo, ensayo=True)], salida
        assert salida.splitlines()[-1].startswith("ensayo:"), salida
        assert not (e.home / ".odd-ws").exists() and not e.raiz.exists()


def test_un_registro_ilegible_no_rompe_el_bootstrap_lo_dice_y_no_se_pisa():
    with Escenario() as e:
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        registro = registro_del_home(e)
        registro.parent.mkdir(parents=True)
        registro.write_bytes(b"{roto")
        motivo = f"el registro {registro} es ilegible: no es JSON en UTF-8; corrígelo, o bórralo y corre /odd-ws:doctor en la carpeta de tu instancia, que da el comando para registrar otra vez tus repos"
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz), "--ensayo"])
        assert codigo == 0 and lineas_del_registro(salida) == [f"no se registraría repo-a: {motivo}"], (codigo, salida, errores)
        codigo, salida, errores = correr(["--spec", str(e.archivo_spec()), "--raiz", str(e.raiz)])
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_del_registro(salida) == [f"no se registró repo-a: {motivo}"], salida
        assert (e.raiz / "workspace.config.json").is_file() and registro.read_bytes() == b"{roto"


def instancia_aplicada(e, hosts=None):
    spec = e.spec()
    if hosts:
        spec["config"]["hosts"] = hosts
    assert correr(["--spec", str(e.archivo_spec(spec)), "--raiz", str(e.raiz)])[0] == 0
    return e.raiz


def test_un_AGENTS_md_que_ya_estaba_en_la_raiz_se_importa_para_que_claude_code_lo_siga_leyendo():
    import bootstrap_textos
    textos = ("textos", bootstrap_textos.generar, {"claves": bootstrap_textos.CLAVES})
    for perfil in ("completo", "controles"):
        with Escenario() as e, generadores_temporales(textos):
            spec = spec_estandar(e)
            spec["config"]["profile"] = perfil

            def indice():
                return next(a.contenido for a in b().planificar(spec, e.raiz) if a.ruta == "CLAUDE.md").decode("utf-8")

            sin = indice()
            assert "@AGENTS.md" not in sin, perfil
            e.raiz.mkdir(parents=True, exist_ok=True)
            (e.raiz / "AGENTS.md").write_text("# mis reglas\n", encoding="utf-8")
            assert indice() == sin + "\n@AGENTS.md\n", perfil


def test_registrar_registra_los_repos_de_una_instancia_que_ya_existe_y_da_los_pasos():
    with Escenario() as e:
        raiz = instancia_aplicada(e, ["claude-code", "pi"])
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert (codigo, salida, errores) == (0, "registro: ningún repo de la instancia necesita entrada; los hooks la encuentran al subir "
                                                "desde ellos, o no son repos de git\n", ""), (codigo, salida, errores)
        assert not registro_del_home(e).exists()
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines() == [registrado("repo-a", e.repo), PASOS_POR_HOST["claude-code"].format(e.repo),
                                       PASOS_POR_HOST["pi"].format(e.repo)], salida
        assert json.loads(registro_del_home(e).read_text(encoding="utf-8"))["repos"] == {os.path.realpath(e.repo): str(raiz)}
        anterior = os.getcwd()
        os.chdir(raiz)
        try:
            assert correr(["--registrar"])[:2] == (0, salida), "sin --raiz, la raíz es la carpeta actual"
        finally:
            os.chdir(anterior)


def test_al_crear_una_instancia_con_codex_anota_la_version_instalada_ahi_y_sin_codex_no():
    for hosts, versiones, esperada in ((["codex"], ("0.60.0", "0.61.0"), "nueva 0.61.0"), (["codex"], (), None), (["claude-code"], ("0.61.0",), None)):
        with Escenario() as e:
            for version in versiones:
                (e.home / ".codex/plugins/cache/odd-ws/odd-ws" / version).mkdir(parents=True)
            marca = instancia_aplicada(e, hosts) / ".claude" / "estado" / "codex.version"
            assert (marca.read_text(encoding="utf-8") if marca.is_file() else None) == esperada, (hosts, versiones)


def test_al_crear_una_instancia_con_codex_anota_tambien_la_version_que_codex_tiene_con_el_nombre_viejo():
    if sys.version_info < (3, 11):
        return
    with Escenario() as e:
        (e.home / ".codex/plugins/cache/odd-workspace-template/odd-ws/0.76.0").mkdir(parents=True)
        (e.home / ".codex/config.toml").write_text('[plugins."%s"]\nenabled = true\n' % CLAVE_VIEJA, encoding="utf-8")
        assert (instancia_aplicada(e, ["codex"]) / ".claude" / "estado" / "codex.version").read_text(encoding="utf-8") == "nueva 0.76.0"


def test_registrar_una_instancia_que_nadie_habia_aceptado_la_acepta_y_lo_dice():
    with Escenario() as e:
        raiz = instancia_aplicada(e, ["claude-code"])
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        registro_del_home(e).with_name("aceptadas.json").write_text('{"version": 1, "instancias": []}', encoding="utf-8")
        codigo, salida, _ = correr(["--registrar", "--raiz", str(raiz)])
        en_la_carpeta = ("paso de claude-code: claude plugin install odd-ws@odd-ws --scope project, corrido en %s: sin eso, las "
                         "sesiones que abras en ella no tienen odd-ws" % raiz)
        assert codigo == 0 and salida.splitlines() == [b().ACEPTADA_AL_REGISTRAR.format(raiz), en_la_carpeta, registrado("repo-a", e.repo),
                                                       PASOS_POR_HOST["claude-code"].format(e.repo)], salida
        assert b().config_loader.aceptada(os.environ, raiz)
    with Escenario() as e:
        raiz = instancia_aplicada(e, ["codex"])
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        registro_del_home(e).with_name("aceptadas.json").write_text('{"version": 1, "instancias": []}', encoding="utf-8")
        salida = correr(["--registrar", "--raiz", str(raiz)])[1]
        assert b().ACEPTADA_AL_REGISTRAR.format(raiz) in salida and "claude plugin" not in salida, "sin Claude Code no hay nada que instalar por carpeta: %s" % salida


def test_registrar_no_manda_a_encender_un_repo_que_ya_lo_esta():
    for hosts in (["claude-code"], ["claude-code", "codex"]):
        with Escenario() as e:
            raiz = instancia_aplicada(e, hosts)
            assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
            encender(e.repo)
            salida = correr(["--registrar", "--raiz", str(raiz)])[1]
            assert "--scope local" not in salida and salida.count("paso de codex: ninguno") == len(hosts) - 1, salida


def test_un_repo_encendido_en_sus_ajustes_y_sin_instalar_en_esta_maquina_se_enciende_porque_ahi_no_corre_nada():
    for archivo in ("settings.json", "settings.local.json"):
        with Escenario() as e:
            raiz = instancia_aplicada(e, ["claude-code"])
            assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
            encender_sin_instalar(e.repo, archivo)
            assert PASOS_POR_HOST["claude-code"].format(e.repo) in correr(["--registrar", "--raiz", str(raiz)])[1].splitlines(), archivo
        with Escenario() as e:
            encender_sin_instalar(repo_ts(e), archivo)
            b().CLAUDE = str(claude_falso(e.base / "claude-falso"))
            assert "ya está encendido" not in en_palabras(e)[1], archivo
            with con_el_doctor():
                en_palabras(e, "--aplicar")
            assert len((e.base / "claude-falso" / "llamadas.txt").read_text(encoding="utf-8").splitlines()) == 1, archivo


def test_registrar_un_repo_que_apuntaba_a_otra_instancia_dice_a_cual_apuntaba():
    with Escenario() as e:
        raiz = instancia_aplicada(e, ["claude-code"])
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        otra = e.base / "otra-instancia"
        registro_del_home(e).parent.mkdir(parents=True, exist_ok=True)
        registro_del_home(e).write_text(json.dumps({"version": 1, "repos": {os.path.realpath(e.repo): str(otra)}}), encoding="utf-8")
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines()[0] == registrado("repo-a", e.repo) + "; antes apuntaba a %s" % otra, salida
        assert json.loads(registro_del_home(e).read_text(encoding="utf-8"))["repos"] == {os.path.realpath(e.repo): str(raiz)}
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert salida.splitlines()[0] == registrado("repo-a", e.repo), "si ya apunta a esta instancia, no dice nada más: %r" % salida


def test_registrar_conserva_tal_cual_las_demas_entradas_y_reemplaza_la_del_repo_aunque_este_escrita_de_otra_forma():
    with Escenario() as e:
        raiz = instancia_aplicada(e, ["claude-code"])
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        vieja = e.base / "vieja"
        variante = str(e.repo).upper() + "\\" if os.name == "nt" else str(e.repo) + "/"
        ajenas = {str(e.base / "otro" / "repo"): str(e.base / "otra" / "inst"), "relativa": "x", str(e.base / "abs"): 5}
        registro = registro_del_home(e)
        registro.parent.mkdir(parents=True, exist_ok=True)
        registro.write_text(json.dumps({"version": 1, "repos": {**ajenas, variante: str(vieja)}}), encoding="utf-8")
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines()[0] == registrado("repo-a", e.repo) + "; antes apuntaba a %s" % vieja, salida
        assert json.loads(registro.read_text(encoding="utf-8"))["repos"] == {**ajenas, os.path.realpath(e.repo): str(raiz)}


def test_registrar_no_pisa_ninguna_forma_de_registro_ilegible_y_sale_con_uno():
    with Escenario() as e:
        raiz = instancia_aplicada(e)
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        registro = registro_del_home(e)
        registro.parent.mkdir(parents=True, exist_ok=True)
        valido = {"version": 1, "repos": {}}
        for crudo in (json.dumps(valido).encode("utf-16"), b"", b"[]", json.dumps(dict(valido, version=2)).encode("utf-8"),
                      json.dumps(dict(valido, otra=1)).encode("utf-8")):
            registro.write_bytes(crudo)
            codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
            assert codigo == 1 and errores == "" and salida.startswith("no se registró repo-a: "), (crudo, codigo, salida, errores)
            assert registro.read_bytes() == crudo, crudo
        registro.unlink()
        registro.mkdir()
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert codigo == 1 and errores == "" and salida.startswith("no se registró repo-a: "), (codigo, salida, errores)
        assert registro.is_dir() and not list(registro.iterdir())

def test_registrar_avisa_y_sale_con_uno_si_el_registro_esta_roto_o_el_repo_ya_es_de_otra_instancia():
    with Escenario() as e:
        raiz = instancia_aplicada(e)
        assert git_aislado("init", "-q", cwd=e.repo)[0] == 0
        registro = registro_del_home(e)
        registro.parent.mkdir(parents=True, exist_ok=True)
        registro.write_bytes(b"[]")
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert codigo == 1 and errores == "" and salida.startswith(f"no se registró repo-a: el registro {registro} es ilegible: "), salida
        assert registro.read_bytes() == b"[]"
        registro.unlink()
        (e.repo / "workspace.config.json").write_text("{}", encoding="utf-8")
        aceptadas = registro.with_name("aceptadas.json")
        antes = aceptadas.read_bytes()
        b().config_loader.aceptar(os.environ, e.repo)
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert (codigo, salida, errores) == (1, f"no se registró repo-a: desde {e.repo}, los hooks ya encuentran otra instancia al subir, "
                                                f"{e.repo}\n", ""), (codigo, salida, errores)
        assert not registro.exists()
        aceptadas.write_bytes(antes)
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert codigo == 0 and salida.splitlines()[0] == registrado("repo-a", e.repo), ("una sin aceptar no estorba", salida, errores)


def test_registrar_rechaza_una_raiz_sin_instancia_o_con_la_config_rota_y_no_se_combina():
    with Escenario() as e:
        raiz = e.crear_raiz()
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert codigo == 2 and salida == "" and f"la raíz {raiz} no es una instancia: no tiene workspace.config.json" in errores, errores
        (raiz / "workspace.config.json").write_text("{roto", encoding="utf-8")
        codigo, salida, errores = correr(["--registrar", "--raiz", str(raiz)])
        assert codigo == 2 and salida == "" and "la config de la instancia está rota" in errores and "--registrar" in errores, errores
        spec = str(e.archivo_spec())
        for argv in (["--registrar", "--spec", spec], ["--registrar", "--ensayo"], ["--registrar", "--commitear"], ["--registrar", "--proponer"],
                     ["--registrar", "--confirmar-repo"], ["--registrar", "--registrar"]):
            codigo, salida, errores = correr(argv)
            assert codigo == 2 and salida == "" and "bootstrap.py --registrar [--raiz <carpeta>]" in errores, (argv, errores)
        assert not (e.home / ".odd-ws").exists()


def en_palabras(e, *extra, raiz=None, spec="propuesta.json", quien=IDENTIDAD_ENV):
    with generadores_estandar(), identidad(quien):
        return correr(["--proponer", "--spec", str(e.base / spec), "--raiz", str(raiz or e.base / "tienda-ws"), *extra])


def spec_escrita(e, nombre="propuesta.json"):
    return json.loads((e.base / nombre).read_text(encoding="utf-8"))


def repo_ts(e, nombre="tienda-web", **otros):
    return repo_con_archivos(e.base / nombre, {"src/a.ts": b"a", "src/b.ts": b"b", "src/c.tsx": b"c", "package.json": b"{}", "README.md": b"r", **otros})


JERGA = re.compile(r"\b(specs?|config\.repos|matriz|hooks?|capas?|ensayo|instancias?|bootstrap|perfil|controles|writers?|corpus|calibra\w*|"
                   r"l[ií]nea base|skill|core\.hooksPath)\b", re.I)


def jerga(e, salida):
    return JERGA.findall(salida.replace(str(e.base), ""))


def test_control_la_jerga_se_reconoce():
    assert JERGA.findall("La spec declara la capa ts y su hook") == ["spec", "capa", "hook"]
    assert JERGA.findall("especial, escapar, `~/.odd-ws`") == []


@contextlib.contextmanager
def con_el_doctor(*filas):
    vistos, previo = [], doctor().diagnosticar

    def diagnosticar(ctx):
        vistos.append((doctor().raiz_de_instancia(ctx), ctx.plazo))
        return [doctor().resultado(*fila) for fila in filas]

    doctor().diagnosticar = diagnosticar
    try:
        yield vistos
    finally:
        doctor().diagnosticar = previo


CLAVE_NUEVA, CLAVE_VIEJA = "odd-ws@odd-ws", "odd-ws@odd-workspace-template"


def encender_sin_instalar(repo, archivo="settings.local.json", clave=CLAVE_NUEVA):
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / archivo).write_text(json.dumps({"enabledPlugins": {clave: True}}), encoding="utf-8")


def encender(repo, clave=CLAVE_NUEVA):
    encender_sin_instalar(repo, clave=clave)
    lista = Path(os.environ["HOME"]) / ".claude" / "plugins" / "installed_plugins.json"
    datos = json.loads(lista.read_text(encoding="utf-8")) if lista.is_file() else {"version": 2, "plugins": {}}
    datos["plugins"].setdefault(clave, []).append({"scope": "local", "projectPath": str(repo), "version": "0.1.0"})
    lista.parent.mkdir(parents=True, exist_ok=True)
    lista.write_text(json.dumps(datos), encoding="utf-8")


@contextlib.contextmanager
def generadores_estandar():
    previos = list(b().GENERADORES)
    if len(previos) == 1:
        b().registrar_estandar()
    try:
        yield
    finally:
        b().GENERADORES[:] = previos


DE_LA_CAPA_TS = [".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte"]


def test_con_un_repo_al_lado_la_propuesta_sale_en_palabras_con_una_sola_pregunta_y_solo_escribe_la_spec():
    with Escenario() as e:
        repo = repo_ts(e, **{"logo.png": b"p", "docs/x.md": b"d"})
        antes = arbol(e.base)
        codigo, salida, errores = en_palabras(e)
        assert codigo == 0 and errores == "", (codigo, errores)
        ts = {"extensions": DE_LA_CAPA_TS, "repos": ["tienda-web"], "rule_prefix": "TS"}
        assert spec_escrita(e) == {
            "spec_version": 1, "raiz": str((e.base / "tienda-ws").resolve()), "proyecto": {"nombre": "tienda-ws"},
            "config": {"schema_version": 1, "profile": "controles", "repos": {"tienda-web": {}}, "layers": {"ts": ts}, "sin_capa": [".png"]},
            "local": {"repos": {"tienda-web": {"path": str(repo.resolve())}}}}, spec_escrita(e)
        despues = arbol(e.base)
        assert despues.pop("propuesta.json") and despues == antes, sorted(set(despues) - set(antes))
        for pedazo in ("- `tienda-web`: TypeScript (3 archivos)", f"`{e.base / 'tienda-ws'}`", "aparte de tu código", "**Desde hoy**", "`git push --force`",
                       "**Con tus correcciones**", "`/odd-ws:graduar`", "**En `tienda-web`**", "`~/.odd-ws`", "No voy a mirar `.png` (1)"):
            assert pedazo in salida, (pedazo, salida)
        assert salida.count("¿") == 1 and salida.rstrip().endswith("¿Lo hago, o cambio algo?"), salida
        assert len(salida.split()) <= 150 and not jerga(e, salida), (len(salida.split()), jerga(e, salida), salida)


def test_propone_los_repos_de_al_lado_que_se_llaman_como_la_carpeta_y_ninguno_de_otra_instancia_ni_un_worktree():
    with Escenario() as e:
        for nombre in ("tienda-web", "tienda-db", "otro", "suelta"):
            repo_ts(e, nombre)
        (e.base / "sin-git").mkdir()
        assert en_palabras(e)[0] == 0 and list(spec_escrita(e)["config"]["repos"]) == ["tienda-db", "tienda-web"], spec_escrita(e)
        assert en_palabras(e, raiz=e.base / "tienda-web-ws", spec="b.json")[0] == 0
        assert list(spec_escrita(e, "b.json")["config"]["repos"]) == ["tienda-web"], "el que se llama igual gana"
        assert en_palabras(e, raiz=e.base / "mias", spec="c.json")[0] == 0
        assert list(spec_escrita(e, "c.json")["config"]["repos"]) == ["otro", "suelta", "tienda-db", "tienda-web"], "sin un nombre parecido, todos"
        otra = e.base / "otra-instancia"
        otra.mkdir()
        (otra / "workspace.config.json").write_text(json.dumps({"schema_version": 1, "repos": {"tienda-db": {}}, "layers": {
            "ts": {"extensions": [".ts"], "repos": ["tienda-db"]}}}), encoding="utf-8")
        (otra / "workspace.local.json").write_text(json.dumps({"repos": {"tienda-db": {"path": str(e.base / "tienda-db")}}}), encoding="utf-8")
        registro_del_home(e).parent.mkdir(parents=True)
        registro_del_home(e).write_text(json.dumps({"version": 1, "repos": {os.path.realpath(e.base / "tienda-db"): str(otra)}}), encoding="utf-8")
        assert commit_aislado(e.base / "tienda-web", "base")[0] == 0
        assert git_aislado("worktree", "add", "-q", str(e.base / "tienda-wt"), cwd=e.base / "tienda-web")[0] == 0
        assert en_palabras(e, spec="d.json")[0] == 0 and list(spec_escrita(e, "d.json")["config"]["repos"]) == ["tienda-web"], spec_escrita(e, "d.json")


def test_no_propone_un_repo_que_ya_trae_una_instancia_que_nadie_acepto():
    with Escenario() as e:
        for nombre in ("tienda-web", "tienda-db"):
            repo_ts(e, nombre)
        (e.base / "tienda-db" / "workspace.config.json").write_text('{"schema_version": 1}', encoding="utf-8")
        assert en_palabras(e)[0] == 0 and list(spec_escrita(e)["config"]["repos"]) == ["tienda-web"], spec_escrita(e)


def test_los_repos_que_estan_dentro_de_la_carpeta_van_antes_que_los_de_al_lado():
    with Escenario() as e:
        repo_ts(e, "ajeno")
        repo_ts(e, "trabajo/api")
        assert en_palabras(e, raiz=e.base / "trabajo")[0] == 0 and list(spec_escrita(e)["config"]["repos"]) == ["api"], spec_escrita(e)


def test_con_muchos_repos_al_lado_o_con_ninguno_pregunta_en_cuales_trabajas_y_no_escribe_nada():
    with Escenario() as e:
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and salida.rstrip().endswith("¿Cuál es la ruta del repo donde trabajas?"), salida
        for n in range(7):
            repo_ts(e, f"r{n}")
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and "hay 7 repos: `r0`, `r1`, `r2`, `r3`, `r4` y 2 más" in salida, salida
        assert salida.rstrip().endswith("¿En cuáles trabajas?") and not jerga(e, salida), salida
        assert not (e.base / "propuesta.json").exists() and not (e.base / "tienda-ws").exists()
        codigo, _, errores = en_palabras(e, "--repo", str(e.base / "r3"), "--repo", str(e.base / "r1"))
        assert codigo == 0 and list(spec_escrita(e)["config"]["repos"]) == ["r3", "r1"], (errores, spec_escrita(e))


def test_un_repo_que_no_existe_o_no_es_de_git_se_rechaza_con_su_ruta():
    with Escenario() as e:
        for ruta, motivo in ((e.base / "no-esta", "no existe"), (e.repo, "no es la raíz de un repo git")):
            codigo, salida, errores = en_palabras(e, "--repo", str(ruta))
            assert codigo == 2 and salida == "" and str(ruta) in errores and motivo in errores, (codigo, salida, errores)
        assert not (e.base / "propuesta.json").exists()


def test_una_capa_por_lenguaje_con_parte_real_del_codigo_y_lo_demas_a_la_vista():
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-api", {**{f"a{n}.py": b"x" for n in range(18)}, "a.pyi": b"x", "uno.sql": b"x", "infra/x.sh": b"x", "i.png": b"x"})
        repo_con_archivos(e.base / "tienda-db", {**{f"t{n}.sql": b"x" for n in range(5)}, "firestore.rules": b"x"})
        repo_con_archivos(e.base / "tienda-ui", {"a.js": b"x", "b.mjs": b"x", "c.d.ts": b"x"})
        codigo, salida, _ = en_palabras(e)
        config = spec_escrita(e)["config"]
        assert codigo == 0 and {capa: (datos["repos"], datos["rule_prefix"]) for capa, datos in config["layers"].items()} == {
            "js": (["tienda-ui"], "JS"), "py": (["tienda-api"], "PY"), "sql": (["tienda-api", "tienda-db"], "SQL")}, config
        assert config["sin_capa"] == [".png", ".sh"], "las reglas de seguridad nunca van a sin_capa"
        for pedazo in ("- `tienda-api`: Python (19 archivos) y SQL (1)", "- `tienda-db`: SQL (5 archivos)", "- `tienda-ui`: JavaScript (3 archivos)",
                       "No voy a mirar `.png` (1), `.rules` (1) y `.sh` (1)"):
            assert pedazo in salida, (pedazo, salida)


def test_sin_un_lenguaje_conocido_pregunta_cual_es_el_codigo_y_la_spec_editada_da_la_propuesta():
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-1c", {"a.bsl": b"x", "b.bsl": b"x", "c.mdo": b"x", "d.json": b"{}"})
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and "`.bsl` (2) y `.mdo` (1)" in salida and salida.rstrip().endswith("¿Qué extensiones son tu código?"), salida
        spec = spec_escrita(e)
        spec["config"]["layers"] = {"bsl": {"extensions": [".bsl"], "repos": ["tienda-1c"], "rule_prefix": "BSL"}}
        (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and "- `tienda-1c`: `.bsl` (2 archivos)" in salida and "`.mdo` (1)" in salida, (salida, errores)
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-1c", {"README.md": b"x"})
        salida = en_palabras(e)[1]
        assert salida.startswith("En `tienda-1c` no encontré código que una regla pueda vigilar.\n"), salida


def test_vue_y_svelte_van_en_la_capa_de_typescript_o_javascript_y_la_propuesta_los_nombra():
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-ui", {"a.ts": b"x", "b.ts": b"x", **{f"C{n}.vue": b"x" for n in range(9)}, "x.css": b"x"})
        repo_con_archivos(e.base / "tienda-web", {"a.ts": b"x"})
        assert en_palabras(e)[0] == 0
        layers = spec_escrita(e)["config"]["layers"]
        assert {capa: datos["extensions"] for capa, datos in layers.items()} == {"ts": DE_LA_CAPA_TS}, layers
        salida = en_palabras(e)[1]
        assert "- `tienda-ui`: TypeScript con Vue (11 archivos)" in salida and "- `tienda-web`: TypeScript (1 archivo)" in salida, salida
        assert "No voy a mirar `.css` (1)" in salida, salida
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-ui", {"a.js": b"x", "B.svelte": b"x", "C.svelte": b"x"})
        salida = en_palabras(e)[1]
        assert {capa: datos["extensions"] for capa, datos in spec_escrita(e)["config"]["layers"].items()} == {"js": DE_LA_CAPA_TS}, spec_escrita(e)
        assert "- `tienda-ui`: JavaScript con Svelte (3 archivos)" in salida, salida


def test_una_spec_y_una_instancia_que_ya_separan_vue_siguen_igual():
    with Escenario() as e:
        repo_con_archivos(e.base / "tienda-ui", {"a.ts": b"x", "B.vue": b"x", "C.vue": b"x"})
        assert en_palabras(e)[0] == 0
        spec = spec_escrita(e)
        spec["config"]["layers"]["ts"]["extensions"] = DE_LA_CAPA_TS[:-2]
        spec["config"]["layers"]["vue"] = {"extensions": [".vue"], "repos": ["tienda-ui"], "rule_prefix": "VUE"}
        crudo = json.dumps(spec).encode("utf-8")
        (e.base / "propuesta.json").write_bytes(crudo)
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and "- `tienda-ui`: TypeScript (1 archivo) y `.vue` (2)" in salida, (salida, errores)
        assert (e.base / "propuesta.json").read_bytes() == crudo, "la spec no se toca"
        with con_el_doctor():
            assert en_palabras(e, "--aplicar")[0] == 0
        config = e.base / "tienda-ws" / "workspace.config.json"
        antes = config.read_bytes()
        assert json.loads(antes)["layers"]["vue"]["extensions"] == [".vue"], antes
        (e.base / "propuesta.json").write_bytes(crudo)
        with generadores_estandar(), identidad(IDENTIDAD_ENV):
            codigo, _, errores = correr(["--spec", str(e.base / "propuesta.json"), "--raiz", str(e.base / "tienda-ws")])
        assert (codigo, errores) == (0, "") and config.read_bytes() == antes, (codigo, errores)
        assert (e.base / "tienda-ws" / ".claude" / "reglas" / "verificar_vue.py").is_file()


def test_la_propuesta_nombra_el_yaml_y_los_dockerfile_que_no_va_a_mirar_y_la_spec_no_los_lleva():
    with Escenario() as e:
        repo_ts(e, **{"ci.yml": b"x", "k8s/a.yaml": b"x", "Dockerfile": b"x", "api/Dockerfile": b"x", "Makefile": b"x", ".gitignore": b"x",
                      "logo.png": b"x"})
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, "") and "No voy a mirar `Dockerfile` (2), `.png` (1), `.yaml` (1) y `.yml` (1)." in salida, salida
        assert spec_escrita(e)["config"]["sin_capa"] == [".png"], "lo que el doctor ya no avisa no se escribe: %s" % spec_escrita(e)
        assert "package.json" not in salida and "Makefile" not in salida and "(sin extensión)" not in salida, salida


def test_a_un_repo_de_kubernetes_o_solo_de_dockerfile_no_le_dice_que_no_tiene_codigo():
    casos = (({f"m{n}.yaml": b"x" for n in range(5)}, "`.yaml` (5)"), ({"a/Dockerfile": b"x", "b/Dockerfile": b"x", "README.md": b"x"}, "`Dockerfile` (2)"))
    for archivos, nombra in casos:
        with Escenario() as e:
            repo_con_archivos(e.base / "tienda-k8s", archivos)
            codigo, salida, errores = en_palabras(e)
            assert (codigo, errores) == (0, "") and salida.startswith("En `tienda-k8s` no encontré código que una regla pueda vigilar"), salida
            assert nombra in salida.splitlines()[0] and "todavía no tiene código" not in salida, salida
            assert salida.rstrip().endswith("¿Qué extensiones son tu código?") and not jerga(e, salida), salida


def test_la_spec_que_ya_existe_se_respeta_y_otro_repo_no_la_pisa():
    with Escenario() as e:
        repo_ts(e)
        otro = repo_ts(e, "otro")
        assert en_palabras(e)[0] == 0
        spec = spec_escrita(e)
        spec["config"]["layers"]["ts"]["extensions"] = [".tsx"]
        (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
        crudo = (e.base / "propuesta.json").read_bytes()
        codigo, salida, _ = en_palabras(e, "--repo", str(e.base / "tienda-web"))
        assert codigo == 0 and "TypeScript (1 archivo)" in salida and "`.ts` (2)" in salida, salida
        codigo, salida, errores = en_palabras(e, "--repo", str(otro))
        assert codigo == 2 and salida == "" and "ya existe con otros repos" in errores, (codigo, errores)
        assert (e.base / "propuesta.json").read_bytes() == crudo
        spec["config"].pop("profile")
        (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
        codigo, salida, errores = en_palabras(e)
        assert codigo == 2 and salida == "" and "perfil controles" in errores, (codigo, errores)


def test_una_spec_que_quedo_de_otra_carpeta_no_se_usa_ni_se_pisa():
    with Escenario() as e:
        repo_ts(e)
        repo_ts(e, "otra-web")
        assert en_palabras(e)[0] == 0
        crudo = (e.base / "propuesta.json").read_bytes()
        for extra in ((), ("--aplicar",)):
            codigo, salida, errores = en_palabras(e, *extra, raiz=e.base / "otra-ws")
            assert codigo == 2 and salida == "" and f"es de {(e.base / 'tienda-ws').resolve()}" in errores and "un archivo nuevo" in errores, (codigo, salida, errores)
        assert (e.base / "propuesta.json").read_bytes() == crudo and not (e.base / "otra-ws").exists()


def test_si_git_ignora_las_reglas_la_propuesta_y_el_cierre_lo_dicen():
    ignora = "Git ignora tus reglas en `%s`, por la línea `.claude` de `.gitignore`"
    with Escenario() as e:
        repo = repo_ts(e)
        (repo / ".gitignore").write_text("node_modules\n.claude\n", encoding="utf-8")
        assert commit_aislado(repo, "base")[0] == 0
        codigo, salida, _ = en_palabras(e, "--confirmar-repo", raiz=repo)
        assert codigo == 0 and ignora % repo in salida and "Te recomiendo la carpeta aparte" in salida, salida
        assert "se lo enciende a quien lo baje" not in salida and not jerga(e, salida), (jerga(e, salida), salida)
        codigo, salida, _ = en_palabras(e, "--confirmar-repo", "--aplicar", raiz=repo)
        assert codigo == 0 and salida.startswith("**Casi listo.**") and ignora % repo in salida, salida
        assert "carpeta aparte" not in salida, salida
    for gitignore in ("node_modules\n", ".claude/*\n!.claude/reglas/\n"):
        with Escenario() as e:
            repo = repo_ts(e)
            (repo / ".gitignore").write_text(gitignore, encoding="utf-8")
            assert commit_aislado(repo, "base")[0] == 0
            for extra in ((), ("--aplicar",)):
                salida = en_palabras(e, "--confirmar-repo", *extra, raiz=repo)[1]
                assert "Git ignora" not in salida, salida


def test_en_la_raiz_de_un_repo_de_codigo_pregunta_la_ubicacion_con_sus_dos_opciones_y_no_escribe_nada():
    with Escenario() as e:
        repo = repo_ts(e)
        assert commit_aislado(repo, "base")[0] == 0
        for extra in ((), ("--aplicar",)):
            codigo, salida, errores = en_palabras(e, *extra, raiz=repo)
            lineas = [linea for linea in salida.splitlines() if linea.strip()]
            assert (codigo, errores) == (0, "") and lineas[0] == "**Ubicación**" and "TypeScript" in lineas[1] and lineas[1].endswith("¿Dónde la creo?"), salida
            assert (lineas[2], lineas[4]) == ("1. **Carpeta aparte (recomendado)**", "2. **Dentro del repo**") and len(lineas) == 6, lineas
            assert f"`{repo}-ws`" in lineas[3] and "En tu repo no commiteo nada" in lineas[3], lineas
            assert "entran al historial de tu repo" in lineas[5] and "no se toca" not in salida, lineas
            assert not jerga(e, salida) and "Recommended" not in salida, jerga(e, salida)
            assert not (e.base / "propuesta.json").exists() and not (repo / "workspace.config.json").exists()
        codigo, salida, _ = en_palabras(e, "--confirmar-repo", raiz=repo)
        assert codigo == 0 and "dentro de tu repo" in salida and "**En `tienda-web`**" not in salida, salida
        assert "Sus archivos entran al historial de tu repo, en un commit en la rama actual" in salida and "se lo enciende a quien lo baje" in salida, salida
        (repo / "nuevo.ts").write_bytes(b"x")
        assert git_aislado("add", "nuevo.ts", cwd=repo)[0] == 0
        salida = en_palabras(e, "--confirmar-repo", raiz=repo)[1]
        assert "Sus archivos quedan sin commitear en tu repo" in salida and "El primer commit no lo hago yo" in salida, salida
        assert spec_escrita(e)["local"]["repos"] == {"tienda-web": {"path": str(repo.resolve())}}, spec_escrita(e)
        codigo, salida, _ = en_palabras(e, "--repo", str(repo), raiz=e.base / "tienda-web-ws", spec="b.json")
        assert codigo == 0 and "aparte de tu código" in salida, salida


def test_un_repo_que_ya_tiene_odd_ws_encendido_no_se_anuncia_como_por_encender():
    with Escenario() as e:
        encender(repo_ts(e))
        repo_ts(e, "tienda-otra")
        salida = en_palabras(e, "--repo", str(e.base / "tienda-web"), "--repo", str(e.base / "tienda-otra"))[1]
        assert "- **En `tienda-otra`** solo enciendo odd-ws" in salida, salida
        assert "- **En `tienda-web`** odd-ws ya está encendido: no escribo nada." in salida and not jerga(e, salida), salida
    with Escenario() as e:
        encender(repo_ts(e))
        salida = en_palabras(e)[1]
        assert "odd-ws ya está encendido" in salida and salida.count("no escribo nada") == 1, "con todos encendidos, lo dice una vez: %s" % salida


def test_si_la_instalacion_dejo_su_settings_sin_commitear_en_el_repo_la_propuesta_lo_dice():
    with Escenario() as e:
        repo = repo_ts(e)
        encender(repo)
        assert "sin commitear" not in en_palabras(e)[1], "el settings.local.json es tuyo, y Claude Code hace que git lo ignore"
        (repo / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {doctor().CLAVE_PLUGIN: True}}), encoding="utf-8")
        salida = en_palabras(e)[1]
        assert "- `tienda-web` tiene sin commitear un `.claude/settings.json` que enciende odd-ws" in salida and not jerga(e, salida), salida
        assert "**En `tienda-web`** odd-ws ya está encendido" in salida and "settings.local.json" not in salida, "no promete un archivo que no crea: %s" % salida
        assert "Si lo borras, odd-ws se apaga ahí" in salida and "--scope local`" in salida, salida
        assert git_aislado("add", ".claude/settings.json", cwd=repo)[0] == 0
        assert "sin commitear" not in en_palabras(e)[1], "si el repo ya lo sigue, es una decisión del equipo"


def test_la_propuesta_dice_que_el_codigo_que_la_carpeta_ya_traia_va_a_correr():
    import bootstrap_textos

    with Escenario() as e:
        repo_ts(e)
        raiz = e.base / "tienda-ws"
        (raiz / ".githooks").mkdir(parents=True)
        (raiz / ".githooks" / "pre-commit").write_bytes(b"#!/bin/sh\n")
        salida = en_palabras(e)[1]
        assert bootstrap_textos.YA_TRAE_CODIGO.format("`.githooks/pre-commit`") in salida and not JERGA.findall(bootstrap_textos.YA_TRAE_CODIGO), salida
        modulo = next(f".claude/reglas/verificar_{capa}.py" for capa in spec_escrita(e)["config"]["layers"])
        (raiz / ".claude" / "reglas").mkdir(parents=True)
        (raiz / modulo).write_bytes(b"REGLAS = ()\n")
        salida = en_palabras(e)[1]
        assert bootstrap_textos.YA_TRAE_CODIGO.format(f"`{modulo}` y `.githooks/pre-commit`") in salida, salida
        git_aislado("init", "-q", cwd=raiz)
        git_aislado("config", "core.hooksPath", ".husky", cwd=raiz)
        salida = en_palabras(e)[1]
        assert bootstrap_textos.YA_TRAE_CODIGO.format(f"`{modulo}`") in salida, "un pre-commit que no se enciende no corre: %s" % salida
    with Escenario() as e:
        repo_ts(e)
        (e.base / "tienda-ws").mkdir()
        (e.base / "tienda-ws" / "CLAUDE.md").write_text("mio", encoding="utf-8")
        salida = en_palabras(e)[1]
        assert "ya están `CLAUDE.md`" in salida and "corre en tu máquina" not in salida, "control: un texto no corre: %s" % salida


def test_lo_que_pide_atencion_va_en_palabras_antes_de_la_pregunta():
    with Escenario() as e:
        repo = repo_ts(e, **{"CLAUDE.md": b"reglas", "docs/gotchas/x.md": b"g"})
        raiz = e.base / "tienda-ws"
        raiz.mkdir()
        (raiz / "CLAUDE.md").write_text("mio", encoding="utf-8")
        (raiz / ".gitignore").write_text("x\n", encoding="utf-8")
        otra = e.base / "vieja"
        registro_del_home(e).parent.mkdir(parents=True)
        registro_del_home(e).write_text(json.dumps({"version": 1, "repos": {os.path.realpath(repo): str(otra)}}), encoding="utf-8")
        codigo, salida, errores = en_palabras(e)
        assert (codigo, errores) == (0, ""), errores
        atencion = salida[salida.index("**Ten en cuenta**"):]
        for pedazo in ("ya están `.gitignore` y `CLAUDE.md`: no los cambio", "le faltan `workspace.local.json` y `.claude/estado/`",
                       f"`tienda-web` hoy usa las reglas de `{otra}`: pasaría a usar las de aquí",
                       "`tienda-web` (`CLAUDE.md`, `docs/gotchas/`) ya tiene reglas escritas. Se quedan ahí, y está bien: el agente las lee y casi siempre las cumple",
                       "solo para las que no tienen vuelta atrás o que ya incumplió"):
            assert pedazo in atencion, (pedazo, atencion)
        assert atencion.rstrip().endswith("¿Lo hago, o cambio algo?") and not jerga(e, salida), (jerga(e, salida), salida)
    with Escenario() as e:
        repo_ts(e, "grande/tienda-web")
        assert git_aislado("init", "-q", cwd=e.base / "grande")[0] == 0
        salida = en_palabras(e, raiz=e.base / "grande" / "tienda-ws")[1]
        assert salida.count("no va a tener su propio git") == 1 and "No hago el primer commit" not in salida and "con su propio git" not in salida, salida


def test_aplicar_monta_lo_de_la_spec_hace_el_commit_y_cierra_en_palabras_con_donde_trabajar():
    with Escenario() as e:
        repo = repo_ts(e)
        raiz = e.base / "tienda-ws"
        codigo, salida, errores = en_palabras(e, "--aplicar")
        assert codigo == 2 and salida == "" and "sin --aplicar" in errores and not raiz.exists(), (codigo, errores)
        assert en_palabras(e)[0] == 0
        capas = spec_escrita(e)["config"]["layers"]
        encender(repo)
        with con_el_doctor(("python", "OK", "3.12"), ("jq", "NO APLICA", "x"), ("git-credenciales", "AVISO", "sin helper (opcional: solo hace falta x)")) as vistos:
            codigo, salida, errores = en_palabras(e, "--aplicar")
        assert (codigo, errores) == (0, "") and [vista for vista, _ in vistos] == [raiz], (codigo, errores, vistos)
        assert not sin_head(raiz) and git_aislado("status", "--porcelain", cwd=raiz)[1] == "", git_aislado("status", "--porcelain", cwd=raiz)
        assert json.loads((raiz / "workspace.config.json").read_text(encoding="utf-8"))["layers"] == capas
        assert json.loads(registro_del_home(e).read_text(encoding="utf-8"))["repos"] == {os.path.realpath(repo): str(raiz)}
        for pedazo in (f"**Listo.** Tus reglas viven en `{raiz}`.", "**Trabaja como siempre en `tienda-web`.**", "`/reload-plugins`", "`/odd-ws:graduar`"):
            assert pedazo in salida, (pedazo, salida)
        assert "¿" not in salida and "Falta" not in salida and "aviso" not in salida, salida
        assert len(salida.split()) <= 80 and not jerga(e, salida), (len(salida.split()), jerga(e, salida), salida)


CLAUDE_FALSO = """import os, sys
carpeta = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(carpeta, "llamadas.txt"), "a", encoding="utf-8") as f:
    f.write(os.path.basename(os.getcwd()) + ": " + " ".join(sys.argv[1:]) + " CLAUDECODE=" + os.environ.get("CLAUDECODE", "") + "\\n")
if os.path.exists(os.path.join(carpeta, "colgarse")):
    import time
    time.sleep(300)
if os.path.basename(os.getcwd()) == "tienda-db":
    sys.stderr.write("\\nPlugin not found in marketplace\\ndetalle\\n")
    sys.exit(1)
"""


def claude_falso(carpeta):
    carpeta.mkdir()
    (carpeta / "falso.py").write_text(CLAUDE_FALSO, encoding="utf-8")
    ruta = carpeta / ("claude.cmd" if os.name == "nt" else "claude")
    ruta.write_text('@"%s" "%s" %%*\r\n' % (sys.executable, carpeta / "falso.py") if os.name == "nt" else
                    '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, carpeta / "falso.py"), encoding="utf-8", newline="")
    ruta.chmod(0o755)
    return ruta


def test_el_si_enciende_odd_ws_en_cada_repo_que_no_lo_tenga_y_el_cierre_dice_cual_no_salio_y_por_que():
    with Escenario() as e:
        repo_ts(e)
        repo_ts(e, "tienda-db")
        encender(repo_ts(e, "tienda-ya"))
        b().CLAUDE = str(claude_falso(e.base / "claude-falso"))
        assert en_palabras(e)[0] == 0
        llamadas = e.base / "claude-falso" / "llamadas.txt"
        assert not llamadas.exists(), "la propuesta no enciende nada"
        with con_el_doctor():
            codigo, salida, errores = en_palabras(e, "--aplicar")
        assert (codigo, errores) == (0, ""), errores
        assert llamadas.read_text(encoding="utf-8").splitlines() == [
            f"{repo}: plugin install odd-ws@odd-ws --scope local CLAUDECODE=" for repo in ("tienda-db", "tienda-web")]
        assert "**Trabaja como siempre en `tienda-web` y `tienda-ya`.**" in salida and "**Falta encender odd-ws en `tienda-db`.**" in salida, salida
        assert "Plugin not found in marketplace" in salida and "detalle" not in salida, salida


def test_un_claude_que_no_responde_se_corta_con_un_solo_plazo_para_todos_los_repos():
    assert b().PLAZO_DE_CLAUDE <= 45, "la terminal del agente corta a los 120 s, y después corre el doctor"
    with Escenario() as e:
        for nombre in ("tienda-a", "tienda-b", "tienda-c"):
            repo_ts(e, nombre)
        b().CLAUDE, b().PLAZO_DE_CLAUDE = str(claude_falso(e.base / "claude-falso")), 3
        (e.base / "claude-falso" / "colgarse").touch()
        assert en_palabras(e)[0] == 0
        inicio = time.monotonic()
        with con_el_doctor() as vistos:
            codigo, salida, errores = en_palabras(e, "--aplicar")
        assert (codigo, errores) == (0, "") and time.monotonic() - inicio < 60, (errores, time.monotonic() - inicio)
        assert "Falta encender odd-ws en `tienda-a`.** No salió: `claude` no respondió a tiempo." in salida, salida
        for nombre in ("tienda-b", "tienda-c"):
            assert f"Falta encender odd-ws en `{nombre}`.** No salió: no alcanzó el tiempo." in salida, salida
        assert len((e.base / "claude-falso" / "llamadas.txt").read_text(encoding="utf-8").splitlines()) == 1, "no lanza lo que ya no cabe"
        assert salida.startswith("**Casi listo.**") and "Trabaja como siempre" not in salida, salida
        assert [plazo for _, plazo in vistos] == [20], "si claude no responde a nada, el doctor tampoco lo espera 120 s: %s" % vistos


@contextlib.contextmanager
def cortado_en(nombre):
    previa = getattr(b(), nombre)

    def cortar(*_):
        raise KeyboardInterrupt

    setattr(b(), nombre, cortar)
    try:
        yield
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError(f"no llegó a {nombre}")
    finally:
        setattr(b(), nombre, previa)


def test_repetir_el_mismo_comando_despues_de_un_corte_termina_lo_que_falta_y_da_el_cierre():
    for donde, con_commit in (("_encender", True), ("commitear", False)):
        with Escenario() as e:
            encender(repo_ts(e))
            raiz = e.base / "tienda-ws"
            assert en_palabras(e)[0] == 0
            with cortado_en(donde):
                en_palabras(e, "--aplicar")
            assert sin_head(raiz) != con_commit and (e.base / "propuesta.json").is_file(), donde
            codigo, salida, errores = en_palabras(e)
            assert codigo == 2 and salida == "" and "ya es una instancia" in errores, "la propuesta no se repite sobre una instancia"
            config = (raiz / "workspace.config.json").read_bytes()
            (raiz / "workspace.config.json").write_text(json.dumps({**json.loads(config), "ask_before_commit": True}), encoding="utf-8")
            codigo, salida, errores = en_palabras(e, "--aplicar")
            assert codigo == 2 and salida == "" and "ya es una instancia" in errores, "con otra config, se completa aparte"
            (raiz / "workspace.config.json").write_bytes(config)
            with con_el_doctor():
                codigo, salida, errores = en_palabras(e, "--aplicar")
            assert (codigo, errores) == (0, "") and salida.startswith("**Listo.**") and "Trabaja como siempre" in salida, (donde, salida, errores)
            assert git_aislado("status", "--porcelain", cwd=raiz)[1] == "", (donde, git_aislado("status", "--porcelain", cwd=raiz))
            assert git_aislado("rev-list", "--count", "HEAD", cwd=raiz)[1] == "1", donde
            assert not (e.base / "propuesta.json").exists(), "terminó: el archivo del montaje ya no hace falta"


@contextlib.contextmanager
def cortado_en_el_commit():
    previa = b()._git

    def cortar(argumentos, *args, **opciones):
        if "commit" in argumentos:
            raise KeyboardInterrupt
        return previa(argumentos, *args, **opciones)

    b()._git = cortar
    try:
        yield
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("no llegó al commit")
    finally:
        b()._git = previa


def completar(e):
    with generadores_estandar(), identidad(IDENTIDAD_ENV):
        return correr(["--spec", str(e.base / "propuesta.json"), "--raiz", str(e.base / "tienda-ws"), "--commitear"])


def en_el_indice(raiz):
    return git_aislado("ls-files", "-s", cwd=raiz)[1]


def test_repetir_el_comando_termina_un_primer_commit_que_se_corto_con_sus_archivos_ya_en_el_indice():
    for montar in (lambda e: en_palabras(e, "--aplicar"), completar):
        with Escenario() as e:
            encender(repo_ts(e))
            raiz = e.base / "tienda-ws"
            raiz.mkdir()
            (raiz / "tienda.code-workspace").write_text(json.dumps({"folders": [{"path": "../tienda-web"}]}), encoding="utf-8")
            assert en_palabras(e)[0] == 0
            with cortado_en_el_commit():
                montar(e)
            puesto = en_el_indice(raiz)
            assert sin_head(raiz) and "workspace.config.json" in puesto and "tienda.code-workspace" in puesto, "el corte lo deja todo en el índice"
            with con_el_doctor():
                codigo, salida, errores = montar(e)
            assert (codigo, errores) == (0, "") and "no son del bootstrap" not in salida, (salida, errores)
            assert git_aislado("rev-list", "--count", "HEAD", cwd=raiz)[1] == "1" and git_aislado("status", "--porcelain", cwd=raiz)[1] == "", salida
            assert en_el_indice(raiz) == puesto and re.search(r"(?m)^100755 .*\t\.githooks/pre-commit$", puesto), puesto


def test_completar_una_instancia_que_se_corto_antes_de_git_init_tambien_hace_su_primer_commit():
    with Escenario() as e:
        encender(repo_ts(e))
        raiz = e.base / "tienda-ws"
        assert en_palabras(e)[0] == 0
        with cortado_en("_aplicar_git"):
            completar(e)
        assert (raiz / "workspace.config.json").is_file() and not (raiz / ".git").exists()
        codigo, salida, errores = completar(e)
        assert (codigo, errores) == (0, "") and git_aislado("rev-list", "--count", "HEAD", cwd=raiz)[1] == "1", (salida, errores)
        assert git_aislado("status", "--porcelain", cwd=raiz)[1] == "", git_aislado("status", "--porcelain", cwd=raiz)


def test_si_el_corte_dejo_un_index_lock_el_cierre_nombra_ese_archivo_y_sin_el_termina():
    with Escenario() as e:
        encender(repo_ts(e))
        raiz = e.base / "tienda-ws"
        assert en_palabras(e)[0] == 0
        with cortado_en("commitear"):
            en_palabras(e, "--aplicar")
        lock = raiz / ".git" / "index.lock"
        lock.write_bytes(b"")
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
            assert sin_head(raiz) and re.search(r"commit: falló \(fatal: .*index\.lock", salida), salida
            lock.unlink()
            assert en_palabras(e, "--aplicar")[1].startswith("**Listo.**") and not sin_head(raiz)


def test_un_primer_commit_cortado_no_toca_lo_que_la_persona_puso_en_el_indice():
    def otro_archivo(raiz):
        (raiz / "mio.md").write_text("x\n", encoding="utf-8")
        git_aislado("add", "mio.md", cwd=raiz)

    def otra_version_solo_en_el_indice(raiz):
        ruta = raiz / "CLAUDE.md"
        crudo = ruta.read_bytes()
        ruta.write_bytes(crudo + b"mio\n")
        git_aislado("add", "CLAUDE.md", cwd=raiz)
        ruta.write_bytes(crudo)

    def otra_version(raiz):
        (raiz / "CLAUDE.md").write_bytes((raiz / "CLAUDE.md").read_bytes() + b"mio\n")
        git_aislado("add", "CLAUDE.md", cwd=raiz)

    def un_commit_suyo(raiz):
        git_aislado("rm", "-q", "--cached", "CLAUDE.md", cwd=raiz)
        assert commit_aislado(raiz, "mio")[0] == 0
        git_aislado("add", "CLAUDE.md", cwd=raiz)

    for hace in (otro_archivo, otra_version_solo_en_el_indice, otra_version, un_commit_suyo):
        with Escenario() as e:
            encender(repo_ts(e))
            raiz = e.base / "tienda-ws"
            assert en_palabras(e)[0] == 0
            with cortado_en_el_commit():
                en_palabras(e, "--aplicar")
            hace(raiz)
            antes, head = en_el_indice(raiz), git_aislado("rev-parse", "HEAD", cwd=raiz)[:2]
            with con_el_doctor():
                codigo, salida, errores = en_palabras(e, "--aplicar")
            assert (codigo, errores) == (0, "") and "hay cambios stageados que no son del bootstrap" in salida, (hace.__name__, salida, errores)
            assert en_el_indice(raiz) == antes and git_aislado("rev-parse", "HEAD", cwd=raiz)[:2] == head, hace.__name__


def test_se_acepta_apenas_se_crea_y_un_corte_en_lo_que_sigue_no_la_deja_sin_aceptar():
    with Escenario() as e:
        encender(repo_ts(e))
        assert en_palabras(e)[0] == 0
        with cortado_en("_aplicar_git"):
            en_palabras(e, "--aplicar")
        assert len(json.loads(registro_del_home(e).with_name("aceptadas.json").read_text(encoding="utf-8"))["instancias"]) == 1
        with con_el_doctor():
            codigo, salida, errores = en_palabras(e, "--aplicar")
        assert (codigo, errores) == (0, "") and "acept" not in salida, (salida, errores)


def test_el_archivo_del_montaje_se_quita_solo_cuando_no_falta_nada_y_nada_mas_que_ese():
    with Escenario() as e:
        repo_ts(e)
        (e.base / "otra.json").write_text("{}", encoding="utf-8")
        assert en_palabras(e)[0] == 0
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
            assert "Falta encender" in salida and (e.base / "propuesta.json").is_file(), "con un repo sin encender, repetir el comando todavía sirve"
            encender(e.base / "tienda-web")
            salida = en_palabras(e, "--aplicar")[1]
        assert salida.startswith("**Listo.**") and not (e.base / "propuesta.json").exists() and (e.base / "otra.json").is_file(), salida
    with Escenario() as e:
        encender(repo_ts(e))
        with generadores_estandar(), identidad(IDENTIDAD_ENV):
            assert en_palabras(e)[0] == 0
            mia = {clave: valor for clave, valor in spec_escrita(e).items() if clave != "raiz"}
            ruta = e.archivo_spec(mia, "mia.json")
            assert correr(["--spec", str(ruta), "--raiz", str(e.base / "tienda-ws"), "--commitear"])[0] == 0
        assert ruta.is_file() and (e.base / "propuesta.json").is_file(), "con --spec a secas, el archivo es de quien lo escribió"


def apagar(ruta, clave=CLAVE_NUEVA):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps({"enabledPlugins": {clave: False}}), encoding="utf-8")


def test_un_repo_que_tiene_odd_ws_con_el_nombre_viejo_cuenta_igual_que_con_el_nuevo():
    with Escenario() as e:
        encender(repo_ts(e), CLAVE_VIEJA)
        encender_sin_instalar(e.base / "tienda-web", "settings.json", CLAVE_VIEJA)
        apagar(repo_ts(e, "tienda-off") / ".claude" / "settings.json", CLAVE_VIEJA)
        b().CLAUDE = str(claude_falso(e.base / "claude-falso"))
        salida = en_palabras(e)[1]
        assert "**En `tienda-web`** odd-ws ya está encendido" in salida and "`tienda-off` tiene odd-ws apagado" in salida, salida
        assert "- `tienda-web` tiene sin commitear un `.claude/settings.json` que enciende odd-ws" in salida, salida
        with con_el_doctor():
            en_palabras(e, "--aplicar")
        assert not (e.base / "claude-falso" / "llamadas.txt").exists(), "no instala el otro nombre encima, ni enciende el apagado"


def test_un_repo_que_apaga_odd_ws_en_su_configuracion_no_se_enciende_y_la_propuesta_lo_dice():
    with Escenario() as e:
        repo_ts(e)
        apagar(repo_ts(e, "tienda-off") / ".claude" / "settings.json")
        apagar(e.home / ".claude" / "settings.json")
        b().CLAUDE = str(claude_falso(e.base / "claude-falso"))
        salida = en_palabras(e)[1]
        assert "- **En `tienda-web`** solo enciendo odd-ws" in salida, salida
        assert "`tienda-off` tiene odd-ws apagado en su propia configuración: ahí no lo enciendo" in salida[salida.index("**Ten en cuenta**"):], salida
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
        llamadas = (e.base / "claude-falso" / "llamadas.txt").read_text(encoding="utf-8").splitlines()
        assert [linea.split(":")[0] for linea in llamadas] == ["tienda-web"], "el apagado del usuario no es del repo: %s" % llamadas
        assert salida.startswith("**Listo.**") and "**Trabaja como siempre en `tienda-web`.**" in salida, salida
        assert "**`tienda-off` sigue con odd-ws apagado.**" in salida and "Falta encender" not in salida, salida
    with Escenario() as e:
        apagar(repo_ts(e) / ".claude" / "settings.local.json")
        salida = en_palabras(e)[1]
        assert "solo enciendo" not in salida and "**En `tienda-web`** no escribo nada" in salida, salida
    with Escenario() as e:
        raro = repo_ts(e) / ".claude" / "settings.json"
        raro.parent.mkdir()
        raro.write_text('{"enabledPlugins": ["odd-ws"]}', encoding="utf-8")
        assert "solo enciendo" in en_palabras(e)[1], "un enabledPlugins que no es un objeto no decide nada"
    with Escenario() as e:
        repo = repo_ts(e)
        apagar(repo / ".claude" / "settings.json")
        assert commit_aislado(repo, "base")[0] == 0
        salida = en_palabras(e, "--confirmar-repo", raiz=repo)[1]
        assert "apagado" not in salida and "`.claude/settings.json`: no los cambio" in salida and "se lo enciende" not in salida, salida
        with con_el_doctor(("instancia-plugin", "FALTA", "no habilita el plugin", None, "Agrégalo.")):
            salida = en_palabras(e, "--confirmar-repo", "--aplicar", raiz=repo)[1]
            assert "ya tiene reglas escritas" not in salida, ("los archivos que acaba de crear no son reglas del usuario", salida)
        assert "apagado" not in salida and salida.startswith("**Casi listo.**") and "`instancia-plugin`" in salida, salida


def test_si_el_plugin_no_quedo_en_un_repo_el_cierre_lo_dice_con_su_comando_y_no_manda_a_trabajar_ahi():
    with Escenario() as e:
        encender(repo_ts(e))
        repo_ts(e, "tienda-db")
        assert en_palabras(e)[0] == 0
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
        assert "**Trabaja como siempre en `tienda-web`.**" in salida and "**Falta encender odd-ws en `tienda-db`.**" in salida, salida
        assert "`claude plugin install odd-ws@odd-ws --scope local`" in salida and "no encontré el comando `claude`" in salida, salida


def test_el_cierre_ofrece_volver_chequeos_las_reglas_escritas_y_nombra_sus_archivos():
    with Escenario() as e:
        encender(repo_ts(e, **{"CLAUDE.md": b"x"}))
        encender(repo_ts(e, "tienda-db", **{"CONTRIBUTING.md": b"x"}))
        assert en_palabras(e)[0] == 0
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
        assert "`tienda-db` (`CONTRIBUTING.md`) y `tienda-web` (`CLAUDE.md`) ya tienen reglas escritas" in salida, salida
        assert "y ahí están bien" in salida and "no tiene vuelta atrás" in salida and "el agente ya la incumplió" in salida, salida
        assert salida.count("¿") == 1 and "¿Miro si hay alguna así?" in salida and "un solo sí" in salida and not jerga(e, salida), salida


def test_si_el_CLAUDE_md_nuevo_apaga_un_AGENTS_md_lo_dicen_la_propuesta_y_el_cierre_con_el_ajuste_que_lee_los_dos():
    apaga, ajuste = "deja de leer", "`claude-md-and-agents-md`"
    with Escenario() as e:
        repo_ts(e, "arriba/web", **{"AGENTS.md": b"x", "paquetes/a/AGENTS.md": b"x", "docs/gotchas/x.md": b"x"})
        repo_ts(e, "arriba/api", **{"AGENTS.md": b"x"})
        repo_ts(e, "arriba/movil", **{"CLAUDE.md": b"x", "sub/AGENTS.md": b"x"})
        raiz = e.base / "arriba"
        salida = en_palabras(e, raiz=raiz)[1]
        linea = next(l for l in salida.splitlines() if apaga in l)
        assert "`api/AGENTS.md`, `web/AGENTS.md` y `web/paquetes/a/AGENTS.md`" in linea and ajuste in linea and "movil/" not in linea, linea
        escritas = next(l for l in salida.splitlines() if "reglas escritas" in l)
        assert "`movil` (`CLAUDE.md`" in escritas and "`web` (`docs/gotchas/`)" in escritas and "`api`" not in escritas, escritas
        en_json = [aviso for aviso in b().proponer(raiz)["avisos"] if apaga in aviso]
        assert len(en_json) == 1 and "`web/AGENTS.md`" in en_json[0] and ajuste in en_json[0], ("el perfil completo lee el JSON", en_json)
        with con_el_doctor():
            cierre = en_palabras(e, "--aplicar", raiz=raiz)[1]
        assert apaga in cierre and ajuste in cierre and "`web/AGENTS.md`" in cierre and not jerga(e, salida + cierre), cierre
    with Escenario() as e:
        repo = repo_ts(e, **{"AGENTS.md": b"x", "paquetes/a/AGENTS.md": b"x"})
        linea = next(l for l in en_palabras(e, "--confirmar-repo", raiz=repo)[1].splitlines() if apaga in l)
        assert "`tienda-web/paquetes/a/AGENTS.md`" in linea and "`tienda-web/AGENTS.md`" not in linea, "el de la raíz se importa: %s" % linea
    with Escenario() as e:
        repo_ts(e, **{"AGENTS.md": b"x"})
        salida = en_palabras(e)[1]
        assert apaga not in salida and "`tienda-web` (`AGENTS.md`) ya tiene reglas escritas" in salida, "con la instancia al lado no se apaga nada: %s" % salida
    with Escenario() as e:
        repo_ts(e, "arriba/web", **{"AGENTS.md": b"x"})
        (e.base / "arriba" / "CLAUDE.md").write_text("mio", encoding="utf-8")
        salida = en_palabras(e, raiz=e.base / "arriba")[1]
        assert apaga not in salida and "`AGENTS.md`" not in salida, "ya había uno arriba: odd-ws no lo apaga, y el agente tampoco lo lee: %s" % salida
        assert not any(apaga in aviso for aviso in b().proponer(e.base / "arriba")["avisos"])
    with Escenario() as e:
        repo_ts(e, "arriba/web", **{"a/CLAUDE.md": b"x", "a/b/AGENTS.md": b"x", "c/.claude/CLAUDE.md": b"x", "c/AGENTS.md": b"x", "d/AGENTS.md": b"x"})
        raiz = e.base / "arriba"
        linea = next(l for l in en_palabras(e, raiz=raiz)[1].splitlines() if apaga in l)
        assert "`web/d/AGENTS.md`:" in linea and "web/a/" not in linea and "web/c/" not in linea, "un CLAUDE.md en el camino ya lo apagaba: %s" % linea
        spec = spec_escrita(e)
        spec["config"]["hosts"] = ["codex"]
        (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
        assert apaga not in en_palabras(e, raiz=raiz)[1], "Codex lee AGENTS.md aunque haya un CLAUDE.md"


def test_el_cierre_muestra_lo_que_falta_arreglar_y_pregunta_primero_por_eso():
    with Escenario() as e:
        encender(repo_ts(e, **{"CLAUDE.md": b"x"}))
        assert en_palabras(e)[0] == 0
        with con_el_doctor(("marketplace", "FALTA", "no está registrado", ["claude", "x"]), ("hooks-arranque", "AVISO", "no arranca", None, "Mira esto."),
                           ("rdd", "AVISO", "off"), ("rdd-tienda-web", "AVISO", "off")):
            salida = en_palabras(e, "--aplicar")[1]
        assert salida.startswith("**Casi listo.** Tus reglas viven en"), salida
        assert "- **Con lo de abajo arreglado, trabaja como siempre en `tienda-web`.**" in salida and "**Trabaja como siempre" not in salida, salida
        falta = salida[salida.index("**Falta arreglar**"):]
        for pedazo in ("- `marketplace`: no está registrado. Con tu sí, lo arreglo yo.", "- `hooks-arranque`: no arranca. Mira esto.",
                       "Hay 2 avisos más, que no frenan nada: `rdd` y `rdd-tienda-web`. Los explica `/odd-ws:doctor`."):
            assert pedazo in falta, (pedazo, falta)
        assert salida.count("¿") == 1 and salida.rstrip().endswith("¿Arreglo `marketplace`?") and "(`CLAUDE.md`)" in salida, salida


def test_un_commit_que_no_sale_queda_dicho_en_el_cierre():
    with Escenario() as e:
        encender(repo_ts(e))
        assert en_palabras(e)[0] == 0
        e.git_global.write_bytes(b"[user]\n\tuseConfigOnly = true\n")
        with con_el_doctor():
            codigo, salida, _ = en_palabras(e, "--aplicar", quien={})
        assert codigo == 0 and "**Falta arreglar**" in salida and "- commit: falló (" in salida, salida
        assert salida.startswith("**Casi listo.**") and "**Trabaja como siempre en `tienda-web`.**" in salida, "sin el commit, odd-ws igual corre"


def test_con_otro_cli_el_cierre_nombra_su_comando_y_no_pide_recargar():
    with Escenario() as e:
        repo_ts(e)
        assert en_palabras(e)[0] == 0
        spec = spec_escrita(e)
        for hosts, comando in ((["codex"], "`$odd-ws:graduar`"), (["pi"], "`/skill:graduar`"), (["claude-code", "codex"], "`/odd-ws:graduar` (en Codex, `$odd-ws:graduar`)")):
            spec["config"]["hosts"] = hosts
            (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
            salida = en_palabras(e)[1]
            assert comando in salida and ("enciendo" in salida) == ("claude-code" in hosts), (hosts, salida)
        spec["config"]["hosts"] = ["codex"]
        (e.base / "propuesta.json").write_text(json.dumps(spec), encoding="utf-8")
        with con_el_doctor():
            salida = en_palabras(e, "--aplicar")[1]
        assert "**Trabaja como siempre en `tienda-web`.**" in salida and "`$odd-ws:graduar`" in salida and "reload" not in salida and "encender" not in salida, salida


def test_la_propuesta_en_palabras_rechaza_una_instancia_que_ya_existe_y_una_spec_dentro_de_la_raiz():
    with Escenario() as e:
        repo_ts(e)
        raiz = e.base / "tienda-ws"
        raiz.mkdir()
        codigo, salida, errores = correr(["--proponer", "--spec", str(raiz / "s.json"), "--raiz", str(raiz)])
        assert codigo == 2 and salida == "" and "fuera de la raíz" in errores and arbol(raiz) == {}, (codigo, errores)
        (raiz / "workspace.config.json").write_text("{}", encoding="utf-8")
        codigo, salida, errores = en_palabras(e)
        assert codigo == 2 and salida == "" and "ya es una instancia" in errores and not (e.base / "propuesta.json").exists(), (codigo, errores)


def test_repo_y_aplicar_solo_van_con_proponer_y_su_spec():
    with Escenario() as e:
        spec = str(e.archivo_spec())
        for argv in (["--proponer", "--aplicar"], ["--proponer", "--repo", str(e.repo)], ["--spec", spec, "--aplicar"], ["--spec", spec, "--repo", str(e.repo)],
                     ["--proponer", "--spec", spec, "--ensayo"], ["--proponer", "--spec", spec, "--commitear"],
                     ["--proponer", "--spec", spec, "--aplicar", "--aplicar"]):
            codigo, salida, errores = correr(argv)
            assert codigo == 2 and salida == "" and "--proponer --spec" in errores, (argv, errores)


if __name__ == "__main__":
    sys.exit(main())

