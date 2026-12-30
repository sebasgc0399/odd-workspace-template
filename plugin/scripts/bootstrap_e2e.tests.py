import atexit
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from odd_ws import casa_de_pruebas  # noqa: E402

AQUI = Path(__file__).resolve().parent
TODO_EN_VERDE = b"odd-ws: las reglas pasaron sus pruebas (capa-a)"
PLUGIN = AQUI.parent
SCRIPT = AQUI / "bootstrap.py"
CAPA = "capa-a"
IDS_DE_INSTANCIA = ("plugin-root", "config", "instancia-hooks", "instancia-eol", "instancia-remoto", "instancia-plugin", f"writer-{CAPA}", "writer-sin-capa", "agentes-skills", "agentes-hooks")
VARIABLES_DE_GIT_AISLADAS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
IDENTIDAD = ("-c", "user.name=Prueba", "-c", "user.email=prueba@example.com", "-c", "commit.gpgsign=false")
IDENTIDAD_ENV = {"GIT_AUTHOR_NAME": "Prueba", "GIT_AUTHOR_EMAIL": "prueba@example.com",
                 "GIT_COMMITTER_NAME": "Prueba", "GIT_COMMITTER_EMAIL": "prueba@example.com"}
DOCTOR = (
    "import json, sys\n"
    "sys.path.insert(0, %r)\n"
    "import doctor\n"
    "ctx = doctor.Contexto()\n"
    "filas = [doctor.chequear_plugin_root(ctx), *doctor.chequear_instancia(ctx), *doctor.chequear_perfil(ctx), *doctor.chequear_writers(ctx),\n"
    "         *doctor.chequear_agentes(ctx, {})]\n"
    "print(json.dumps([[r.id, r.estado, r.detalle] for r in filas]))\n"
) % str(AQUI)
LIMPIEZA = []
CAJAS = []


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def _limpiar():
    while LIMPIEZA:
        if sys.version_info >= (3, 12):
            shutil.rmtree(LIMPIEZA.pop(), onexc=_forzar_borrado)
        else:
            shutil.rmtree(LIMPIEZA.pop(), onerror=_forzar_borrado)


atexit.register(_limpiar)


class Caja:
    def __init__(self):
        self.base = Path(tempfile.mkdtemp(prefix="bootstrap-e2e-"))
        LIMPIEZA.append(self.base)
        CAJAS.append(self)
        self.global_ = self.base / "gitconfig-global"
        self.sistema = self.base / "gitconfig-sistema"
        self.global_.write_bytes(b"")
        self.sistema.write_bytes(b"")
        self.entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        self.entorno.update(GIT_CONFIG_GLOBAL=str(self.global_), GIT_CONFIG_SYSTEM=str(self.sistema), GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
        self.home = self.base / "home"
        self.home.mkdir()
        self.entorno.update(USERPROFILE=str(self.home), HOME=str(self.home))
        self.repo = self.base / "repo-a"
        self.repo.mkdir()
        self.git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_bytes(b"a\n")
        self.git(self.repo, "add", "a.txt")
        self.git(self.repo, *IDENTIDAD, "commit", "-q", "-m", "base")
        self.raiz = self.base / "instancia"

    def git(self, cwd, *args):
        resultado = subprocess.run(["git", *args], cwd=cwd, capture_output=True, env=self.entorno, timeout=120)
        assert resultado.returncode == 0, (args, resultado.stderr)
        return resultado.stdout.decode("utf-8").strip()

    def spec(self, con_prefijo=True):
        capa = {"extensions": [".ext"], "repos": ["repo-a"]}
        if con_prefijo:
            capa["rule_prefix"] = "CA"
        return {
            "spec_version": 1,
            "config": {"schema_version": 1, "repos": {"repo-a": {}}, "layers": {CAPA: capa}},
            "local": {"repos": {"repo-a": {"path": str(self.repo)}}},
            "proyecto": {"nombre": "Proyecto Sintetico"},
        }

    def cli(self, spec, *extra, entorno=None, script=SCRIPT):
        ruta = self.base / "spec.json"
        ruta.write_text(json.dumps(spec), encoding="utf-8")
        resultado = subprocess.run(
            [sys.executable, "-W", "error", str(script), "--spec", str(ruta), "--raiz", str(self.raiz), *extra],
            capture_output=True, env={**self.entorno, **(entorno or {})}, timeout=300,
        )
        return (
            resultado.returncode,
            resultado.stdout.decode("utf-8").replace("\r\n", "\n"),
            resultado.stderr.decode("utf-8").replace("\r\n", "\n"),
        )

    def doctor(self):
        resultado = subprocess.run([sys.executable, "-I", "-W", "error", "-c", DOCTOR], cwd=self.raiz, capture_output=True, env=self.entorno, timeout=300)
        assert resultado.returncode == 0, resultado.stderr.decode("utf-8", "replace")
        return {fila[0]: (fila[1], fila[2]) for fila in json.loads(resultado.stdout.decode("utf-8"))}

    def arbol(self):
        vista = {}
        for ruta in sorted(self.raiz.rglob("*")):
            relativa = ruta.relative_to(self.raiz).as_posix()
            if relativa == ".git" or relativa.startswith(".git/"):
                continue
            vista[relativa] = None if ruta.is_dir() else ruta.read_bytes()
        return vista


def localizar_sh():
    encontrado = shutil.which("sh")
    if encontrado:
        return encontrado
    git = shutil.which("git")
    if git:
        for relativa in (("bin", "sh.exe"), ("usr", "bin", "sh.exe")):
            candidato = Path(git).resolve().parents[1].joinpath(*relativa)
            if candidato.is_file():
                return str(candidato)
    return None


def hay_repo_arriba(ruta):
    ruta = Path(ruta).resolve()
    return any((p / ".git").exists() for p in (ruta, *ruta.parents))


def verificar_instancia_ok(doctor):
    for id in IDS_DE_INSTANCIA:
        assert id in doctor, (id, sorted(doctor))
        assert doctor[id][0] == "OK", (id, doctor[id])
    assert not [id for id, (estado, _) in doctor.items() if estado == "FALTA"], doctor


class InstanciaNueva:
    def __init__(self):
        self.caja = Caja()
        self.spec = self.caja.spec()
        self.cli = self.caja.cli(self.spec, "--commitear", entorno=IDENTIDAD_ENV)
        self.doctor = self.caja.doctor() if self.cli[0] == 0 else None
        self.sh = localizar_sh()
        self.pre_commit = None
        self.arbol_tras_el_commit = None
        if self.cli[0] == 0:
            if self.sh:
                self.pre_commit = subprocess.run([self.sh, ".githooks/pre-commit"], cwd=self.caja.raiz, capture_output=True, env=self.caja.entorno, timeout=300)
            self.arbol_tras_el_commit = self.caja.arbol()


_NUEVA = []


def instancia_nueva():
    if not _NUEVA:
        _NUEVA.append(InstanciaNueva())
    return _NUEVA[0]


def archivos_esperados():
    return [
        "workspace.config.json", "workspace.local.json", ".gitignore",
        f".claude/agents/writer-{CAPA}.md", f".claude/agents/revisor-{CAPA}.md", f".claude/skills/capa-{CAPA}/SKILL.md", ".claude/agents/writer-sin-capa.md",
        ".claude/agents/revisor-diseno.md", ".claude/skills/criterios/SKILL.md",
        ".claude/reglas/matriz.csv", ".claude/reglas/evidencia.md", f".claude/reglas/verificar_{CAPA}.py", f".claude/reglas/verificar_{CAPA}.tests.py",
        "CLAUDE.md", "tickets/_plantilla/CLAUDE.md",
        ".githooks/pre-commit", ".gitattributes", ".claude/settings.json", "tickets/_plantilla/.claude/settings.json",
    ]


def test_una_instancia_nueva_sale_con_cero_y_crea_todo():
    nueva = instancia_nueva()
    codigo, salida, errores = nueva.cli
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    for ruta in archivos_esperados():
        assert (nueva.caja.raiz / ruta).is_file(), ruta
        assert f"creado {ruta}" in lineas, (ruta, lineas)
    assert "git init: repo creado" in lineas and "core.hooksPath = .githooks: configurado (--local)" in lineas, lineas
    assert nueva.caja.git(nueva.caja.raiz, "config", "--local", "--get", "core.hooksPath") == ".githooks"


def test_el_hook_de_la_instancia_nueva_queda_en_lf_aunque_git_convierta_los_saltos():
    nueva = instancia_nueva()
    atributos = nueva.caja.git(nueva.caja.raiz, "check-attr", "text", "eol", "--", ".githooks/pre-commit")
    assert atributos.splitlines() == [".githooks/pre-commit: text: set", ".githooks/pre-commit: eol: lf"], atributos


def test_toda_la_instancia_nueva_queda_en_lf_y_el_hook_conserva_su_linea():
    nueva = instancia_nueva()
    filas = nueva.caja.git(nueva.caja.raiz, "ls-files", "--eol").splitlines()
    assert {"CLAUDE.md", "workspace.config.json", ".githooks/pre-commit"} <= {fila.split("\t")[-1] for fila in filas}, filas
    sin_lf = [fila for fila in filas if "eol=lf" not in fila.split("\t")[0]]
    assert sin_lf == [], sin_lf
    assert (nueva.caja.raiz / ".gitattributes").read_bytes() == b"* text=auto eol=lf\n.githooks/* text eol=lf\n"


PASO_DE_CLAUDE_CODE = ("paso de claude-code: claude plugin install odd-ws@odd-ws --scope local, corrido en {}; después, "
                       "/reload-plugins en la sesión que ya esté abierta ahí")


def test_la_instancia_nueva_registra_su_repo_y_da_el_paso_de_claude_code():
    nueva = instancia_nueva()
    lineas = nueva.cli[1].splitlines()
    repo = nueva.caja.repo
    registradas = [linea for linea in lineas if linea.startswith(("registr", "no se registr", "paso de "))]
    assert registradas == [f"registrado repo-a en ~/.odd-ws/instancias.json: desde {repo}, los hooks encuentran esta instancia",
                           PASO_DE_CLAUDE_CODE.format(repo)], lineas
    registro = json.loads((nueva.caja.home / ".odd-ws" / "instancias.json").read_text(encoding="utf-8"))
    assert registro == {"version": 1, "repos": {os.path.realpath(repo): str(nueva.caja.raiz)}}, registro


def test_el_bootstrap_y_el_doctor_dan_los_comandos_de_claude_code_con_el_nombre_que_esta_maquina_tiene():
    nuevo, viejo = "odd-ws", "odd-workspace-template"
    for cli, copia, conocidos, esperado in ((".claude", nuevo, [nuevo], nuevo), (".claude", viejo, [viejo], viejo), (".claude", viejo, [nuevo, viejo], viejo),
                                            (".codex", nuevo, [viejo], viejo)):
        caja, caso = Caja(), (cli, copia, conocidos)
        plugin = caja.home / cli / "plugins" / "cache" / copia / "odd-ws" / "0.77.0"
        shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__"))
        (caja.home / ".claude" / "plugins").mkdir(parents=True, exist_ok=True)
        (caja.home / ".claude" / "plugins" / "known_marketplaces.json").write_text(json.dumps(dict.fromkeys(conocidos, {})), encoding="utf-8")
        codigo, salida, errores = caja.cli(caja.spec(), script=plugin / "scripts" / "bootstrap.py")
        assert (codigo, errores) == (0, ""), (caso, codigo, errores)
        clave = "odd-ws@" + esperado
        assert f"claude plugin install {clave} --scope local, corrido en {caja.repo}" in salida, (caso, salida)
        assert json.loads((caja.raiz / ".claude" / "settings.json").read_text(encoding="utf-8")) == {"enabledPlugins": {clave: True}}, caso
        doctor = subprocess.run([sys.executable, str(plugin / "scripts" / "doctor.py")], cwd=caja.raiz, capture_output=True, env=caja.entorno, timeout=300)
        assert f"`claude plugin install {clave} --scope local`" in doctor.stdout.decode("utf-8"), (caso, doctor.stdout.decode("utf-8"), doctor.stderr)


def test_con_dos_perfiles_de_claude_code_manda_el_nombre_que_tiene_el_perfil_de_la_sesion():
    for propio, ajeno in (("odd-ws", "odd-workspace-template"), ("odd-workspace-template", "odd-ws")):
        caja, clave = Caja(), "odd-ws@" + propio
        perfil = caja.base / "otro-perfil"
        plugin = perfil / "plugins" / "cache" / propio / "odd-ws" / "0.77.0"
        shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__"))
        for carpeta, nombre in ((perfil, propio), (caja.home / ".claude", ajeno)):
            (carpeta / "plugins").mkdir(parents=True, exist_ok=True)
            (carpeta / "plugins" / "known_marketplaces.json").write_text(json.dumps({nombre: {}}), encoding="utf-8")
        caja.entorno["CLAUDE_CONFIG_DIR"] = str(perfil)
        codigo, salida, errores = caja.cli(caja.spec(), script=plugin / "scripts" / "bootstrap.py")
        assert (codigo, errores) == (0, "") and f"claude plugin install {clave} --scope local, corrido en {caja.repo}" in salida, (propio, salida, errores)
        assert json.loads((caja.raiz / ".claude" / "settings.json").read_text(encoding="utf-8")) == {"enabledPlugins": {clave: True}}, propio
        doctor = subprocess.run([sys.executable, str(plugin / "scripts" / "doctor.py"), "--todo"], cwd=caja.raiz, capture_output=True, env=caja.entorno, timeout=300)
        texto = doctor.stdout.decode("utf-8")
        assert f"`claude plugin install {clave} --scope local`" in texto and f"{propio} registrado" in texto, (propio, texto, doctor.stderr)


def test_quien_tiene_el_nombre_viejo_lo_ve_en_todo_lo_que_el_bootstrap_enciende_o_le_pide_correr():
    caja, clave = Caja(), "odd-ws@odd-workspace-template"
    plugins = caja.home / ".claude" / "plugins"
    plugin = plugins / "cache" / "odd-workspace-template" / "odd-ws" / "0.77.0"
    shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__"))
    (plugins / "known_marketplaces.json").write_text(json.dumps({"odd-workspace-template": {}}), encoding="utf-8")
    for nombre in ("a.ts", "b.ts", "c.ts"):
        (caja.repo / nombre).write_text("export {};\n", encoding="utf-8")
    caja.git(caja.repo, "add", "-A")
    caja.git(caja.repo, *IDENTIDAD, "commit", "-q", "-m", "ts")
    falso = caja.base / "claude-falso"
    falso.mkdir()
    (falso / "falso.py").write_text("import pathlib, sys\nwith open(pathlib.Path(__file__).with_name('llamadas.txt'), 'a') as f:\n"
                                    "    f.write(' '.join(sys.argv[1:]) + '\\n')\nsys.exit('sin red')\n", encoding="utf-8")
    claude = falso / ("claude.cmd" if os.name == "nt" else "claude")
    claude.write_text(f'@"{sys.executable}" "{falso / "falso.py"}" %*\r\n' if os.name == "nt" else
                      f'#!/bin/sh\nexec "{sys.executable}" "{falso / "falso.py"}" "$@"\n', encoding="utf-8", newline="")
    claude.chmod(0o755)
    entorno = {**caja.entorno, **IDENTIDAD_ENV, "PATH": f"{falso}{os.pathsep}{caja.entorno['PATH']}"}

    def bootstrap(*args):
        r = subprocess.run([sys.executable, str(plugin / "scripts" / "bootstrap.py"), *args, "--raiz", str(caja.raiz)], cwd=caja.base,
                           capture_output=True, env=entorno, timeout=300)
        assert r.returncode == 0, (args, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))
        return r.stdout.decode("utf-8")

    en_palabras = ("--proponer", "--spec", str(caja.base / "propuesta.json"))
    bootstrap(*en_palabras)
    salida = bootstrap(*en_palabras, "--aplicar")
    assert f"plugin install {clave} --scope local" in (falso / "llamadas.txt").read_text(encoding="utf-8").splitlines(), salida
    assert "**Falta encender odd-ws en `repo-a`.**" in salida and f"Corre ahí `claude plugin install {clave} --scope local`" in salida, salida
    (caja.home / ".odd-ws" / "aceptadas.json").write_text('{"version": 1, "instancias": []}', encoding="utf-8")
    salida = bootstrap("--registrar")
    assert f"claude plugin install {clave} --scope project" in salida and "odd-ws@odd-ws" not in salida, salida


def test_el_doctor_da_ok_en_los_items_de_la_instancia_nueva():
    nueva = instancia_nueva()
    assert nueva.doctor is not None, nueva.cli
    verificar_instancia_ok(nueva.doctor)


def test_el_pre_commit_generado_sale_con_cero():
    nueva = instancia_nueva()
    if nueva.sh is None:
        print("      (no hay sh: prueba omitida)")
        return
    assert nueva.pre_commit is not None and nueva.pre_commit.returncode == 0, (nueva.pre_commit.stdout, nueva.pre_commit.stderr)
    assert (nueva.pre_commit.stdout.splitlines(), nueva.pre_commit.stderr) == ([TODO_EN_VERDE], b""), (nueva.pre_commit.stdout, nueva.pre_commit.stderr)


def test_el_bootstrap_hace_el_primer_commit_con_el_hook_ejecutable_y_sin_lo_local():
    nueva = instancia_nueva()
    commit = [linea for linea in nueva.cli[1].splitlines() if linea.startswith("commit: ")]
    esperados = [ruta for ruta in archivos_esperados() if ruta != "workspace.local.json"]
    assert len(commit) == 1 and commit[0].endswith(f"con {len(esperados)} archivos (el pre-commit, marcado como ejecutable)"), (commit, nueva.cli)
    assert nueva.caja.git(nueva.caja.raiz, "log", "--format=%s") == "chore: crea la instancia con odd-ws"
    rastreados = set(nueva.caja.git(nueva.caja.raiz, "ls-files").splitlines())
    assert rastreados == set(esperados), sorted(rastreados ^ set(esperados))
    assert nueva.caja.git(nueva.caja.raiz, "ls-files", "-s", ".githooks/pre-commit").startswith("100755 ")
    assert nueva.caja.git(nueva.caja.raiz, "status", "--porcelain") == ""


def test_el_pre_commit_corre_de_verdad_en_el_commit_y_lo_frena_si_falla():
    nueva = instancia_nueva()
    raiz = nueva.caja.raiz
    pre_commit = raiz / ".githooks" / "pre-commit"
    original = pre_commit.read_bytes()
    pre_commit.write_bytes(b"#!/bin/sh\necho 'hook de prueba corrio' >&2\nexit 1\n")
    try:
        (raiz / "cambio.txt").write_bytes(b"x\n")
        nueva.caja.git(raiz, "add", "cambio.txt")
        resultado = subprocess.run(["git", *IDENTIDAD, "commit", "-m", "debe frenarse"], cwd=raiz, capture_output=True, env=nueva.caja.entorno, timeout=300)
        assert resultado.returncode != 0 and b"hook de prueba corrio" in resultado.stderr, (resultado.stdout, resultado.stderr)
    finally:
        nueva.caja.git(raiz, "reset", "-q")
        (raiz / "cambio.txt").unlink()
        pre_commit.write_bytes(original)
    assert nueva.caja.arbol() == nueva.arbol_tras_el_commit


def test_una_segunda_corrida_da_todo_ya_existia_y_no_cambia_ningun_byte():
    nueva = instancia_nueva()
    assert nueva.arbol_tras_el_commit is not None
    codigo, salida, errores = nueva.caja.cli(nueva.spec)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    for ruta in archivos_esperados():
        assert f"ya existía {ruta}" in lineas, (ruta, lineas)
    assert not any(l.startswith("creado ") for l in lineas)
    assert lineas[-1] == f"resumen: 0 creados, {len(archivos_esperados())} ya existían"
    assert "git init: no hace falta, la raíz ya es un repo git" in lineas and "core.hooksPath = .githooks: ya estaba" in lineas
    assert nueva.caja.arbol() == nueva.arbol_tras_el_commit
    assert nueva.caja.git(nueva.caja.raiz, "status", "--porcelain") == ""


def instancia_a_mano(caja, con_prefijo):
    spec = caja.spec(con_prefijo)
    caja.raiz.mkdir()
    config = (json.dumps(spec["config"], indent=4) + "\r\n").encode("utf-8")
    local = (json.dumps({**spec["local"], "plugin_root": str(PLUGIN)}, indent=2) + "\n").encode("utf-8")
    (caja.raiz / "workspace.config.json").write_bytes(b"\xef\xbb\xbf" + config)
    (caja.raiz / "workspace.local.json").write_bytes(local)
    return spec, b"\xef\xbb\xbf" + config, local


def test_se_completa_una_instancia_que_solo_tiene_la_config_y_el_local_a_mano():
    caja = Caja()
    spec, config, local = instancia_a_mano(caja, True)
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 2 and "esta máquina no la ha aceptado: no se escribió nada" in errores and caja.arbol() == antes, (codigo, salida, errores)
    casa_de_pruebas.aceptar(caja.raiz, caja.entorno)
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    assert "ya existía workspace.config.json" in lineas and "ya existía workspace.local.json" in lineas
    for ruta in archivos_esperados():
        assert (caja.raiz / ruta).is_file(), ruta
        if ruta not in ("workspace.config.json", "workspace.local.json"):
            assert f"creado {ruta}" in lineas, (ruta, lineas)
    assert (caja.raiz / "workspace.config.json").read_bytes() == config
    assert (caja.raiz / "workspace.local.json").read_bytes() == local
    assert lineas[-1] == f"resumen: {len(archivos_esperados()) - 2} creados, 2 ya existían"
    verificar_instancia_ok(caja.doctor())


def test_una_instancia_anterior_a_t8_sin_rule_prefix_se_rechaza_sin_escribir_nada():
    caja = Caja()
    spec, config, local = instancia_a_mano(caja, False)
    casa_de_pruebas.aceptar(caja.raiz, caja.entorno)
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 2 and salida == "", (codigo, salida, errores)
    assert errores == (
        f"error: layers.{CAPA}.rule_prefix falta: la entrevista lo deriva de la capa y lo confirma, "
        "y sin él la capa no tiene matriz de reglas\n"
    ), errores
    assert caja.arbol() == antes and not (caja.raiz / ".git").exists()
    assert (caja.raiz / "workspace.config.json").read_bytes() == config


def test_agregando_el_prefijo_a_mano_la_misma_cli_completa_la_instancia_anterior_a_t8():
    caja = Caja()
    spec, _, local = instancia_a_mano(caja, False)
    casa_de_pruebas.aceptar(caja.raiz, caja.entorno)
    assert caja.cli(spec)[0] == 2
    con_prefijo = caja.spec(True)
    config_a_mano = (json.dumps(con_prefijo["config"], indent=2) + "\n").encode("utf-8")
    (caja.raiz / "workspace.config.json").write_bytes(config_a_mano)
    codigo, salida, errores = caja.cli(con_prefijo)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    assert "ya existía workspace.config.json" in lineas and f"creado .claude/reglas/matriz.csv" in lineas
    assert (caja.raiz / "workspace.config.json").read_bytes() == config_a_mano
    assert (caja.raiz / "workspace.local.json").read_bytes() == local
    verificar_instancia_ok(caja.doctor())


def test_una_instancia_con_codex_declarado_suma_sus_toml_validos_y_la_segunda_corrida_no_cambia_ningun_byte():
    try:
        import tomllib
    except ModuleNotFoundError:
        print("      (sin tomllib, que llega con Python 3.11: prueba omitida)")
        return

    caja = Caja()
    spec = caja.spec()
    spec["config"]["hosts"] = ["claude-code", "codex"]
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "", (codigo, errores)
    de_codex = [f".codex/agents/writer-{CAPA}.toml", f".codex/agents/revisor-{CAPA}.toml", ".codex/agents/writer-sin-capa.toml",
                ".codex/agents/revisor-diseno.toml", ".codex/config.toml"]
    lineas = salida.splitlines()
    for ruta in archivos_esperados() + de_codex:
        assert f"creado {ruta}" in lineas, (ruta, lineas)
    for ruta in de_codex[:-1]:
        datos = tomllib.loads((caja.raiz / ruta).read_bytes().decode("utf-8"))
        assert set(datos) == {"name", "description", "developer_instructions"}, (ruta, datos)
        assert datos["name"] == ruta.rsplit("/", 1)[1][:-len(".toml")], (ruta, datos["name"])
    verificar_instancia_ok(caja.doctor())
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "" and caja.arbol() == antes, (codigo, errores)
    assert salida.splitlines()[-1] == f"resumen: 0 creados, {len(archivos_esperados()) + len(de_codex)} ya existían"


def agentes_de_pi():
    return [f".pi/agents/writer-{CAPA}.md", f".pi/agents/revisor-{CAPA}.md", ".pi/agents/writer-sin-capa.md", ".pi/agents/revisor-diseno.md"]


def test_una_instancia_con_pi_declarado_suma_sus_agentes_de_pi_y_la_segunda_corrida_no_cambia_ningun_byte():
    sys.path.insert(0, str(AQUI))
    from odd_ws.hosts import pi

    caja = Caja()
    spec = caja.spec()
    spec["config"]["hosts"] = ["claude-code", "pi"]
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    for ruta in archivos_esperados() + agentes_de_pi():
        assert f"creado {ruta}" in lineas, (ruta, lineas)
    assert lineas[-1] == f"resumen: {len(archivos_esperados()) + len(agentes_de_pi())} creados, 0 ya existían", lineas[-1]
    for ruta in agentes_de_pi():
        texto = (caja.raiz / ruta).read_bytes().decode("utf-8")
        nombre = ruta.rsplit("/", 1)[1][:-len(".md")]
        cabecera = texto.split("\n---\n", 1)[0].split("\n")
        assert cabecera[0] == "---" and f"name: {nombre}" in cabecera and any(l.startswith("tools: read") for l in cabecera), cabecera
        assert f"# odd-ws-hash: {pi.huella(texto)}" in cabecera, cabecera
        assert texto.split("\n---\n", 1)[1].strip(), ruta
    assert not (caja.raiz / ".codex").exists() and not (caja.raiz / "AGENTS.md").exists()
    verificar_instancia_ok(caja.doctor())
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "" and caja.arbol() == antes, (codigo, errores)
    assert salida.splitlines()[-1] == f"resumen: 0 creados, {len(archivos_esperados()) + len(agentes_de_pi())} ya existían"


def test_sumar_pi_a_una_instancia_que_ya_existe_deja_sus_agentes_al_doctor_y_lo_dice_sin_escribirlos():
    caja = Caja()
    spec = caja.spec()
    assert caja.cli(spec)[0] == 0
    spec["config"]["hosts"] = ["claude-code", "pi"]
    (caja.raiz / "workspace.config.json").write_bytes((json.dumps(spec["config"], indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    antes = caja.arbol()
    for extra, verbo, existe in ((("--ensayo",), "no se crearía", "existe"), ((), "no se creó", "existía")):
        codigo, salida, errores = caja.cli(spec, *extra)
        assert codigo == 0 and errores == "", (extra, codigo, errores)
        lineas = salida.splitlines()
        for ruta in agentes_de_pi():
            fuente = ".claude/agents/" + ruta.rsplit("/", 1)[1]
            assert (f"{verbo} {ruta}: {fuente} ya {existe}, así que lo deriva de ahí el doctor (doctor --arreglar pi-agentes)"
                    in lineas), (extra, ruta, lineas)
        assert caja.arbol() == antes and not (caja.raiz / ".pi").exists(), extra
    assert lineas[-1] == f"resumen: 0 creados, {len(archivos_esperados())} ya existían, 4 los deriva el doctor", lineas[-1]


SETTINGS_DEL_PLUGIN = {"enabledPlugins": {"odd-ws@odd-ws": True}}
COMMIT_HECHO = r"commit: [0-9a-f]{7,} con %d archivos \(el pre-commit, marcado como ejecutable\)"
AVISO_SETTINGS = ("no entró al commit .claude/settings.json: ya existía con otro contenido que el que escribe el bootstrap; "
                  "si es tuyo, commitéalo tú")
AVISO_RUTA_ABSOLUTA = "no entró al commit %s: lista carpetas con ruta absoluta, que solo valen en esta máquina; queda sin trackear"


def primer_commit(preparar, *extra):
    caja = Caja()
    caja.raiz.mkdir()
    preparar(caja)
    return caja, caja.cli(caja.spec(), "--commitear", *extra, entorno=IDENTIDAD_ENV)


def rastreados(caja):
    return set(caja.git(caja.raiz, "ls-files").splitlines())


def lineas_de_commit(salida):
    return [linea for linea in salida.splitlines() if linea.startswith("commit: ")]


def sin_lo_local():
    return [ruta for ruta in archivos_esperados() if ruta != "workspace.local.json"]


def escribir_settings(caja, datos, **formato):
    (caja.raiz / ".claude").mkdir(exist_ok=True)
    (caja.raiz / ".claude" / "settings.json").write_bytes(json.dumps(datos, **formato).replace("\n", "\r\n").encode("utf-8"))


def escribir_workspace(caja, nombre, *rutas):
    datos = {"folders": [{"path": ruta} for ruta in rutas], "settings": {}}
    (caja.raiz / nombre).write_text(json.dumps(datos, indent=2), encoding="utf-8")


def test_un_settings_del_plugin_que_ya_existia_sin_trackear_entra_al_primer_commit():
    caja, (codigo, salida, errores) = primer_commit(lambda c: escribir_settings(c, SETTINGS_DEL_PLUGIN, indent=4))
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    assert "ya existía .claude/settings.json" in lineas, lineas
    commit = lineas_de_commit(salida)
    patron = COMMIT_HECHO % len(sin_lo_local()) + r"; entraron también los que ya existían: \.claude/settings\.json"
    assert len(commit) == 1 and re.fullmatch(patron, commit[0]), commit
    assert rastreados(caja) == set(sin_lo_local()), sorted(rastreados(caja) ^ set(sin_lo_local()))
    assert caja.git(caja.raiz, "status", "--porcelain") == ""


def test_un_settings_distinto_no_entra_al_primer_commit_y_la_salida_lo_nombra():
    distinto = {**SETTINGS_DEL_PLUGIN, "permissions": {"allow": ["Bash(ls)"]}}
    caja, (codigo, salida, errores) = primer_commit(lambda c: escribir_settings(c, distinto))
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % (len(sin_lo_local()) - 1), commit[0]), commit
    assert AVISO_SETTINGS in lineas and lineas.index(AVISO_SETTINGS) == lineas.index(commit[0]) + 1, lineas
    assert "ya existía .claude/settings.json" in lineas, lineas
    assert ".claude/settings.json" not in rastreados(caja)
    assert caja.git(caja.raiz, "status", "--porcelain") == "?? .claude/settings.json"


def test_un_code_workspace_con_rutas_relativas_entra_al_primer_commit():
    caja, (codigo, salida, errores) = primer_commit(lambda c: escribir_workspace(c, "mi-proyecto.code-workspace", ".", "../repo-a"))
    assert codigo == 0 and errores == "", (codigo, errores)
    commit = lineas_de_commit(salida)
    patron = COMMIT_HECHO % (len(sin_lo_local()) + 1) + r"; entraron también los que ya existían: mi-proyecto\.code-workspace"
    assert len(commit) == 1 and re.fullmatch(patron, commit[0]), commit
    assert "mi-proyecto.code-workspace" in rastreados(caja)
    assert caja.git(caja.raiz, "status", "--porcelain") == ""


def test_un_code_workspace_con_alguna_ruta_absoluta_queda_sin_trackear_y_la_salida_dice_por_que():
    formas = {"letra": "C:/repos/a", "barra": "/srv/repos/a", "contrabarra": "\\repos\\a", "unc": "\\\\servidor\\repos\\a"}

    def preparar(c):
        for nombre, ruta in formas.items():
            escribir_workspace(c, f"{nombre}.code-workspace", ".", ruta)

    caja, (codigo, salida, errores) = primer_commit(preparar)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % len(sin_lo_local()), commit[0]), commit
    for nombre in sorted(formas):
        assert AVISO_RUTA_ABSOLUTA % f"{nombre}.code-workspace" in lineas, (nombre, lineas)
    assert not [ruta for ruta in rastreados(caja) if ruta.endswith(".code-workspace")], rastreados(caja)
    pendientes = sorted(caja.git(caja.raiz, "status", "--porcelain").splitlines())
    assert pendientes == sorted(f"?? {nombre}.code-workspace" for nombre in formas), pendientes


def test_lo_que_ignora_el_gitignore_no_entra_al_commit_aunque_ya_existiera_igual():
    def preparar(c):
        (c.raiz / ".gitignore").write_bytes(b"workspace.local.json\n.claude/estado/\n.claude/settings.json\n*.code-workspace\n")
        escribir_settings(c, SETTINGS_DEL_PLUGIN)
        escribir_workspace(c, "mi-proyecto.code-workspace", ".")

    caja, (codigo, salida, errores) = primer_commit(preparar)
    assert codigo == 0 and errores == "", (codigo, errores)
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % (len(sin_lo_local()) - 2), commit[0]), commit
    assert "no entró al commit" not in salida, salida
    assert not {".claude/settings.json", "mi-proyecto.code-workspace", ".gitignore"} & rastreados(caja), rastreados(caja)


def test_un_code_workspace_ignorado_con_nombre_no_ascii_no_frena_el_primer_commit():
    def preparar(c):
        (c.raiz / ".gitignore").write_bytes(b"workspace.local.json\n.claude/estado/\n*.code-workspace\n")
        escribir_workspace(c, "facturación.code-workspace", ".")

    caja, (codigo, salida, errores) = primer_commit(preparar)
    assert codigo == 0 and errores == "", (codigo, errores)
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % (len(sin_lo_local()) - 1), commit[0]), commit
    assert "no entró al commit" not in salida, salida
    assert caja.git(caja.raiz, "diff", "--cached", "--name-only") == "", "el índice quedó con archivos sin commitear"
    estado = caja.git(caja.raiz, "-c", "core.quotePath=false", "status", "--porcelain", "--ignored").splitlines()
    assert "!! facturación.code-workspace" in estado, estado


def test_un_settings_ya_trackeado_y_cambiado_no_se_stagea_ni_se_nombra_al_completar_la_instancia():
    caja = Caja()
    spec = caja.spec()
    assert caja.cli(spec, "--commitear", entorno=IDENTIDAD_ENV)[0] == 0
    caja.git(caja.raiz, "rm", "-q", "CLAUDE.md")
    caja.git(caja.raiz, *IDENTIDAD, "commit", "-q", "-m", "sin indice")
    escribir_settings(caja, {**SETTINGS_DEL_PLUGIN, "env": {"X": "1"}})
    codigo, salida, errores = caja.cli(spec, "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(r"commit: [0-9a-f]{7,} con 1 archivos", commit[0]), commit
    assert "no entró al commit" not in salida, salida
    assert caja.git(caja.raiz, "status", "--porcelain") == "M .claude/settings.json"


def test_el_ensayo_dice_que_entraria_lo_que_ya_existia_igual_y_relativo_y_que_no_lo_demas():
    caja = Caja()
    caja.raiz.mkdir()
    escribir_settings(caja, SETTINGS_DEL_PLUGIN)
    escribir_workspace(caja, "a.code-workspace", ".", "../repo-a")
    escribir_workspace(caja, "b.code-workspace", ".", "C:/repos/a")
    (caja.raiz / "c.code-workspace").write_text('{\n  // con comentarios\n  "folders": [{"path": "."}]\n}\n', encoding="utf-8")
    (caja.raiz / "d.code-workspace").write_text(json.dumps({"folders": [{"path": "."}, {"uri": "vscode-remote://ssh-remote+x/repo"}]}),
                                                encoding="utf-8")
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(caja.spec(), "--ensayo", "--commitear")
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    assert lineas_de_commit(salida) == ["commit: se haría con los archivos nuevos (el pre-commit, marcado como ejecutable); "
                                        "entrarían también los que ya existían: .claude/settings.json, a.code-workspace"], lineas
    absoluta = "lista carpetas con ruta absoluta, que solo valen en esta máquina; quedaría sin trackear"
    assert f"no entraría al commit b.code-workspace: {absoluta}" in lineas, lineas
    assert f"no entraría al commit d.code-workspace: {absoluta}" in lineas, lineas
    ilegible = [l for l in lineas if l.startswith("no entraría al commit c.code-workspace: no se pudo leer sus carpetas (")]
    assert len(ilegible) == 1 and ilegible[0].endswith("así que no se sabe si usan rutas relativas; si las usa, commitéalo tú"), lineas
    assert caja.arbol() == antes and not (caja.raiz / ".git").exists()


SETTINGS_IGUAL = "ya existe .claude/settings.json, igual al que escribe el bootstrap"


def test_el_ensayo_marca_el_settings_de_la_instalacion_como_igual_al_del_bootstrap_y_uno_distinto_no():
    casos = ((SETTINGS_DEL_PLUGIN, SETTINGS_IGUAL), ({**SETTINGS_DEL_PLUGIN, "env": {"X": "1"}}, "ya existe .claude/settings.json"))
    for datos, esperada in casos:
        caja = Caja()
        caja.raiz.mkdir()
        escribir_settings(caja, datos, indent=4)
        antes = caja.arbol()
        codigo, salida, errores = caja.cli(caja.spec(), "--ensayo", "--commitear")
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        assert [l for l in lineas if l.startswith("ya existe .claude/settings.json")] == [esperada], lineas
        assert caja.arbol() == antes


REPO_DE_CODIGO = ("error: la raíz {} es la raíz de un repo de código (tiene archivos versionados y no tiene workspace.config.json): "
                  "la instancia quedaría en su git, con el hook y el primer commit. Conviene una carpeta aparte, al lado del repo; "
                  "si igual la quieres aquí, confírmalo con --confirmar-repo\n")


def repo_de_codigo(caja, carpeta):
    carpeta.mkdir(parents=True)
    caja.git(carpeta, "init", "-q")
    (carpeta / "src").mkdir()
    (carpeta / "src" / "app.ts").write_bytes(b"export const a = 1;\n")
    (carpeta / ".gitignore").write_bytes(b"node_modules/\n")
    caja.git(carpeta, "add", "-A")
    caja.git(carpeta, *IDENTIDAD, "commit", "-q", "-m", "base")
    return carpeta


def foto_del_repo(caja, carpeta):
    return caja.arbol(), (carpeta / ".git" / "config").read_bytes(), caja.git(carpeta, "rev-parse", "HEAD")


def test_en_la_raiz_de_un_repo_de_codigo_sin_confirmar_se_rechaza_sin_escribir_nada():
    caja = Caja()
    repo_de_codigo(caja, caja.raiz)
    antes = foto_del_repo(caja, caja.raiz)
    for extra in (("--ensayo", "--commitear"), ("--commitear",), ()):
        codigo, salida, errores = caja.cli(caja.spec(), *extra, entorno=IDENTIDAD_ENV)
        assert codigo == 2 and salida == "", (extra, codigo, salida, errores)
        assert errores == REPO_DE_CODIGO.format(caja.raiz), (extra, errores)
        assert foto_del_repo(caja, caja.raiz) == antes, extra
    assert caja.git(caja.raiz, "status", "--porcelain") == ""


def test_en_la_raiz_de_un_repo_de_codigo_con_confirmacion_se_aplica_sin_commitear_workspace_local():
    caja = Caja()
    repo_de_codigo(caja, caja.raiz)
    codigo, salida, errores = caja.cli(caja.spec(), "--commitear", "--confirmar-repo", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    assert "ya existía .gitignore" in lineas and "falta en .gitignore: workspace.local.json" in lineas, lineas
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % (len(sin_lo_local()) - 1), commit[0]), commit
    assert caja.git(caja.raiz, "log", "--format=%s") == "chore: crea la instancia con odd-ws\nbase"
    assert "workspace.local.json" not in rastreados(caja)
    assert caja.git(caja.raiz, "status", "--porcelain") == "?? workspace.local.json"


def test_workspace_local_nunca_entra_al_commit_aunque_el_gitignore_no_lo_excluya():
    caja, (codigo, salida, errores) = primer_commit(lambda c: (c.raiz / ".gitignore").write_bytes(b"*.log\n"))
    assert codigo == 0 and errores == "", (codigo, errores)
    assert "falta en .gitignore: workspace.local.json" in salida.splitlines(), salida
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(COMMIT_HECHO % (len(sin_lo_local()) - 1), commit[0]), commit
    assert "workspace.local.json" not in rastreados(caja)
    (caja.raiz / "workspace.local.json").unlink()
    codigo, salida, errores = caja.cli(caja.spec(), "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    assert lineas_de_commit(salida) == ["commit: no hace falta; lo que se creó lo ignora git o es workspace.local.json, "
                                        "que nunca entra a un commit"], salida
    assert caja.git(caja.raiz, "rev-list", "--count", "HEAD") == "1"
    assert caja.git(caja.raiz, "status", "--porcelain") == "?? .gitignore\n?? workspace.local.json"


def test_una_subcarpeta_de_un_repo_de_codigo_sigue_sin_preguntar_y_sin_tocar_su_git():
    caja = Caja()
    externo = repo_de_codigo(caja, caja.base / "externo")
    antes = (externo / ".git" / "config").read_bytes(), caja.git(externo, "rev-parse", "HEAD")
    caja.raiz = externo / "sub" / "instancia"
    codigo, salida, errores = caja.cli(caja.spec(), "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    assert any(l.startswith("commit: no se hizo; la raíz está dentro del repo ") for l in salida.splitlines()), salida
    assert ((externo / ".git" / "config").read_bytes(), caja.git(externo, "rev-parse", "HEAD")) == antes
    assert (caja.raiz / "workspace.config.json").is_file()


def test_completar_una_instancia_que_vive_en_la_raiz_de_un_repo_no_pide_confirmacion():
    caja = Caja()
    repo_de_codigo(caja, caja.raiz)
    assert caja.cli(caja.spec(), "--commitear", "--confirmar-repo", entorno=IDENTIDAD_ENV)[0] == 0
    caja.git(caja.raiz, "rm", "-q", "CLAUDE.md")
    caja.git(caja.raiz, *IDENTIDAD, "commit", "-q", "-m", "sin indice")
    codigo, salida, errores = caja.cli(caja.spec(), "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    assert "creado CLAUDE.md" in salida.splitlines(), salida
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and re.fullmatch(r"commit: [0-9a-f]{7,} con 1 archivos", commit[0]), commit


MARCA_CONTROLES = "<!-- odd-ws:perfil controles -->"
SOLO_EN_COMPLETO = [f".claude/agents/writer-{CAPA}.md", f".claude/agents/revisor-{CAPA}.md", ".claude/agents/writer-sin-capa.md",
                    ".claude/agents/revisor-diseno.md",
                    ".claude/skills/criterios/SKILL.md", "tickets/_plantilla/CLAUDE.md", "tickets/_plantilla/.claude/settings.json"]


def spec_de_controles(caja, hosts=None):
    spec = caja.spec()
    spec["config"]["profile"] = "controles"
    if hosts:
        spec["config"]["hosts"] = hosts
    return spec


def archivos_de_controles():
    return [ruta for ruta in archivos_esperados() if ruta not in SOLO_EN_COMPLETO]


def test_una_instancia_de_controles_trae_solo_los_controles_en_los_tres_hosts_y_la_segunda_corrida_no_cambia_ningun_byte():
    caja = Caja()
    spec = spec_de_controles(caja, ["claude-code", "codex", "pi"])
    codigo, salida, errores = caja.cli(spec, "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    lineas = salida.splitlines()
    creados = {linea[len("creado "):] for linea in lineas if linea.startswith("creado ")}
    assert creados == set(archivos_de_controles()) | {".codex/config.toml"}, sorted(creados)
    for ausente in SOLO_EN_COMPLETO + [".claude/agents", "tickets", ".pi", ".codex/agents"]:
        assert not (caja.raiz / ausente).exists(), ausente
    indice = (caja.raiz / "CLAUDE.md").read_text(encoding="utf-8")
    assert MARCA_CONTROLES in indice.split("\n") and "Proyecto Sintetico" in indice.split("\n")[0], indice
    assert "git init: repo creado" in lineas and "core.hooksPath = .githooks: configurado (--local)" in lineas, lineas
    commit = lineas_de_commit(salida)
    assert len(commit) == 1 and commit[0].endswith(f"con {len(creados) - 1} archivos (el pre-commit, marcado como ejecutable)"), commit
    pasos = [linea for linea in lineas if linea.startswith("paso de ")]
    assert [paso.split(":")[0] for paso in pasos] == ["paso de claude-code", "paso de codex", "paso de pi"], lineas
    assert pasos[0] == PASO_DE_CLAUDE_CODE.format(caja.repo) and all(paso.startswith(f"{nombre}: ninguno; ") for paso, nombre in
                                                                     zip(pasos[1:], ("paso de codex", "paso de pi"))), pasos
    doctor = caja.doctor()
    for id in ("plugin-root", "config", "instancia-hooks", "instancia-eol", "instancia-plugin"):
        assert doctor[id][0] == "OK", (id, doctor[id])
    assert [id for id in doctor if id.startswith("writer")] == ["writers"] and doctor["writers"][0] == "NO APLICA", doctor
    assert doctor["agentes-skills"][0] == "NO APLICA" and "perfil" not in doctor, doctor
    assert not [id for id, (estado, _) in doctor.items() if estado == "FALTA"], doctor
    sh = localizar_sh()
    if sh:
        pre_commit = [sh, ".githooks/pre-commit"]
        en_verde = subprocess.run(pre_commit, cwd=caja.raiz, capture_output=True, env=caja.entorno, timeout=300)
        assert (en_verde.returncode, en_verde.stdout.splitlines(), en_verde.stderr) == (0, [TODO_EN_VERDE], b""), en_verde
        suite = next((caja.raiz / ".claude" / "reglas").glob("verificar_*.tests.py"))
        sana = suite.read_bytes()
        suite.write_bytes(b"print('ok    una')\nprint('FALLA otra: rota')\nraise SystemExit(1)\n")
        en_rojo = subprocess.run(pre_commit, cwd=caja.raiz, capture_output=True, env=caja.entorno, timeout=300)
        suite.write_bytes(sana)
        assert en_rojo.returncode == 1 and b"ok    una" in en_rojo.stdout and b"FALLA otra: rota" in en_rojo.stdout, ("la suite corre de verdad", en_rojo)
    antes = caja.arbol()
    codigo, salida, errores = caja.cli(spec, "--commitear", entorno=IDENTIDAD_ENV)
    assert codigo == 0 and errores == "", (codigo, errores)
    assert not any(l.startswith("creado ") for l in salida.splitlines()), salida
    assert salida.splitlines()[-1] == f"resumen: 0 creados, {len(creados)} ya existían", salida
    assert caja.arbol() == antes and caja.git(caja.raiz, "status", "--porcelain") == ""


def test_pasar_de_controles_a_completo_completa_lo_que_falta_sin_pisar_nada_y_el_doctor_avisa_el_indice_reducido():
    caja = Caja()
    assert caja.cli(spec_de_controles(caja))[0] == 0
    antes = caja.arbol()
    completo = caja.spec()
    config = json.dumps(completo["config"], indent=2) + "\n"
    (caja.raiz / "workspace.config.json").write_text(config, encoding="utf-8")
    doctor = caja.doctor()
    assert doctor["perfil"][0] == "AVISO" and "CLAUDE.md" in doctor["perfil"][1], doctor.get("perfil")
    assert [id for id in doctor if id.startswith("writer")] == [f"writer-{CAPA}", "writer-sin-capa"], doctor
    assert doctor[f"writer-{CAPA}"][0] == doctor["writer-sin-capa"][0] == "AVISO", doctor
    (caja.raiz / "CLAUDE.md").unlink()
    codigo, salida, errores = caja.cli(completo)
    assert codigo == 0 and errores == "", (codigo, errores)
    creados = {linea[len("creado "):] for linea in salida.splitlines() if linea.startswith("creado ")}
    assert creados == set(SOLO_EN_COMPLETO) | {"CLAUDE.md"}, sorted(creados)
    despues = caja.arbol()
    for ruta, contenido in antes.items():
        if ruta not in ("CLAUDE.md", "workspace.config.json"):
            assert despues[ruta] == contenido, ruta
    assert (caja.raiz / "workspace.config.json").read_text(encoding="utf-8") == config
    assert MARCA_CONTROLES not in (caja.raiz / "CLAUDE.md").read_text(encoding="utf-8")
    doctor = caja.doctor()
    verificar_instancia_ok(doctor)
    assert "perfil" not in doctor and "writers" not in doctor, doctor


PRIMERA_REGLA = '''

import types


def sql_01(ctx):
    return [{"id": "SQL-01", "modo": "bloqueo", "severidad": "CRITICAL", "linea": n, "fragmento": linea.strip(), "mensaje": "falta el filtro"}
            for n, linea in ctx["agregadas"] if "MALO" in linea]


REGLAS += (types.SimpleNamespace(id="SQL-01", sembrado="x MALO", verificar=sql_01),)
'''


def test_la_propuesta_en_palabras_sin_elegir_nada_crea_una_instancia_de_controles_que_llega_a_su_primera_regla():
    caja = Caja()
    (caja.repo / "a.sql").write_bytes(b"SELECT 1\n")
    caja.git(caja.repo, "add", "a.sql")
    caja.git(caja.repo, *IDENTIDAD, "commit", "-q", "-m", "sql")
    comando = [sys.executable, "-W", "error", str(SCRIPT), "--proponer", "--spec", str(caja.base / "propuesta.json"), "--raiz", str(caja.raiz)]
    vistas = []
    falso = caja.base / "claude-falso" / ("claude.cmd" if os.name == "nt" else "claude")
    falso.parent.mkdir()
    falso.write_bytes(b"@echo no hay marketplace 1>&2\r\n@exit /b 1\r\n" if os.name == "nt" else b"#!/bin/sh\necho no hay marketplace >&2\nexit 1\n")
    falso.chmod(0o755)
    entorno = {**caja.entorno, **IDENTIDAD_ENV, "PATH": str(falso.parent) + os.pathsep + caja.entorno["PATH"]}
    for extra in ((), ("--aplicar",)):
        r = subprocess.run([*comando, *extra], capture_output=True, env=entorno, timeout=300)
        assert r.returncode == 0 and r.stderr == b"", (extra, r.returncode, r.stderr.decode("utf-8", "replace"))
        vistas.append(r.stdout.decode("utf-8").replace("\r\n", "\n"))
        assert caja.raiz.exists() == bool(extra), extra
    assert "- `repo-a`: SQL (1 archivo)" in vistas[0] and vistas[0].endswith("¿Lo hago, o cambio algo?\n"), vistas[0]
    assert vistas[1].startswith(f"**Casi listo.** Tus reglas viven en `{caja.raiz}`.") and "**Falta encender odd-ws en `repo-a`.** No salió: no hay marketplace." in vistas[1], vistas[1]
    en_disco = {ruta for ruta, contenido in caja.arbol().items() if contenido is not None}
    assert en_disco == {ruta.replace(CAPA, "sql") for ruta in archivos_de_controles()}, sorted(en_disco)
    config = json.loads((caja.raiz / "workspace.config.json").read_text(encoding="utf-8"))
    assert config["profile"] == "controles" and not {"defaults", "tickets"} & set(config) and config["repos"] == {"repo-a": {}}, config
    assert caja.git(caja.raiz, "status", "--porcelain") == "" and caja.git(caja.raiz, "rev-list", "--count", "HEAD") == "1"
    doctor = caja.doctor()
    assert not [id for id, (estado, _) in doctor.items() if estado == "FALTA"] and "perfil" not in doctor, doctor

    modulo = caja.raiz / ".claude" / "reglas" / "verificar_sql.py"
    modulo.write_bytes(modulo.read_bytes() + PRIMERA_REGLA.encode("utf-8"))
    calibrar = subprocess.run([sys.executable, str(AQUI / "reglas.py"), "--calibrar", "sql", str(caja.repo), "--guardar"], cwd=caja.raiz,
                              capture_output=True, env=caja.entorno, timeout=300)
    lineas = calibrar.stdout.decode("utf-8").splitlines()
    assert calibrar.returncode == 0 and lineas[-1] == "SQL-01 puede bloquear", (lineas, calibrar.stderr)
    caja.git(caja.raiz, "add", "--", ".claude/reglas", ".claude/registro")
    caja.git(caja.raiz, *IDENTIDAD, "commit", "-q", "-m", "chore(reglas): la primera regla")

    (caja.repo / "b.sql").write_bytes(b"uno\nx MALO\n")
    evento = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "session_id": "s1", "cwd": str(caja.repo),
              "tool_input": {"file_path": str(caja.repo / "b.sql")}}
    hook = subprocess.run([sys.executable, str(AQUI / "verificar_capa.py"), "--plazo", "25"], cwd=caja.repo, capture_output=True,
                          input=json.dumps(evento).encode("utf-8"), env=caja.entorno, timeout=300)
    mensaje = hook.stderr.decode("utf-8")
    assert hook.returncode == 2 and "- línea 2" in mensaje and "falta el filtro (SQL-01)" in mensaje, (hook.returncode, hook.stdout, mensaje)


def test_una_instancia_con_la_spec_de_la_0_51_sin_profile_sigue_completa_y_completarla_no_acepta_controles():
    caja = Caja()
    spec = caja.spec()
    spec["config"]["defaults"] = {"mold_source": "repo"}
    assert "profile" not in spec["config"]
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "", (codigo, errores)
    creados = {linea[len("creado "):] for linea in salida.splitlines() if linea.startswith("creado ")}
    assert creados == set(archivos_esperados()), sorted(creados)
    verificar_instancia_ok(caja.doctor())
    antes = caja.arbol()
    en_controles = json.loads(json.dumps(spec))
    en_controles["config"]["profile"] = "controles"
    codigo, salida, errores = caja.cli(en_controles)
    assert codigo == 2 and salida == "" and caja.arbol() == antes, (codigo, salida, errores)
    codigo, salida, errores = caja.cli(spec)
    assert codigo == 0 and errores == "" and caja.arbol() == antes, (codigo, errores)
    assert "profile" not in json.loads((caja.raiz / "workspace.config.json").read_text(encoding="utf-8"))
    verificar_instancia_ok(caja.doctor())


def test_el_aislamiento_de_git_dejo_vacias_las_config_global_y_del_sistema():
    assert CAJAS
    for caja in CAJAS:
        assert caja.global_.read_bytes() == b"" and caja.sistema.read_bytes() == b"", caja.base


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    if hay_repo_arriba(tempfile.gettempdir()):
        print("el directorio temporal está dentro de un repo: el aislamiento de las pruebas no vale")
        return 1
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
    fallas = 0
    inicio = time.perf_counter()
    try:
        for nombre, prueba in pruebas:
            desde = time.perf_counter()
            try:
                prueba()
                print(f"ok    {nombre} ({time.perf_counter() - desde:.1f} s)")
            except AssertionError as error:
                fallas += 1
                print(f"FALLA {nombre}: {error}")
            except Exception as error:
                fallas += 1
                print(f"ERROR {nombre}: {type(error).__name__}: {error}")
    finally:
        _limpiar()
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde en {time.perf_counter() - inicio:.1f} s")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
