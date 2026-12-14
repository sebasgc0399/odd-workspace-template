import sys

sys.dont_write_bytecode = True

import contextlib
import importlib
import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI / "vigilar_pr.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
AISLAMIENTO_GIT = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
NT = os.name == "nt"
FACTOR_DE_CARGA = 10
URL = "https://github.com/duena/proyecto/pull/12"
CAMPOS_DEL_PR = "state,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup,url,number"
SECRETO = "TEXTO-DE-UN-COMENTARIO-QUE-NO-SALE"
VIGILADAS = ("GH_PROMPT_DISABLED", "GH_NO_UPDATE_NOTIFIER", "GH_SPINNER_DISABLED", "NO_COLOR", "CLICOLOR", "GIT_TERMINAL_PROMPT",
             "GCM_INTERACTIVE", "GIT_ASKPASS", "GH_FORCE_TTY", "CLICOLOR_FORCE", "GH_DEBUG", "DEBUG", "GIT_INDEX_FILE", "GIT_DIR")
SIN_GH = ("vigilar_pr: no encontré gh%s: vigilar el PR necesita el CLI de GitHub, y solo GitHub en esta versión. Instálalo, o pasa su "
          "ruta con --gh.\n")
SIN_SESION = "vigilar_pr: gh no tiene una sesión iniciada en GitHub: corre `gh auth login` y vuelve a intentarlo.\n"
FUERA_DE_GITHUB = ("vigilar_pr: ninguno de los remotos del repo es de GitHub (%s): solo GitHub en esta versión, así que no hay PR que "
                   "leer. Si es un GitHub Enterprise con otro dominio, pon ese dominio en GH_HOST.\n")
SIN_REMOTOS = "vigilar_pr: el repo no tiene remotos: solo GitHub en esta versión, así que no hay PR que leer.\n"
NO_TERMINO = "vigilar_pr: gh pr view no terminó a tiempo: vuelve a intentarlo, o sube el plazo con --plazo (por defecto, 60 s).\n"
TODO_BIEN = ("PR #12: abierto, https://github.com/duena/proyecto/pull/12.\n"
             "Conflictos: no; estado de merge: CLEAN.\n"
             "Checks: 1 pasó.\n"
             "Revisión: aprobada.\n"
             "Hilos sin resolver: ninguno.\n"
             "Resumen: nada que atender.\n")

FALSO = r'''import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
VIGILADAS = %r
args = sys.argv[1:]
entrada = sys.stdin.buffer.read()
with open(os.path.join(AQUI, "registro.jsonl"), "a", encoding="utf-8") as registro:
    registro.write(json.dumps({"args": args, "entrada": entrada.decode("utf-8", "replace"), "cwd": os.getcwd(),
                               "env": {clave: os.environ.get(clave) for clave in VIGILADAS}}) + "\n")
with open(os.path.join(AQUI, "conducta.json"), encoding="utf-8") as archivo:
    conducta = json.load(archivo)
clave = " ".join(args[:2])
respuesta = conducta.get(clave, {"codigo": 1, "error": "sin conducta para " + clave})
if respuesta.get("dormir"):
    time.sleep(respuesta["dormir"])
    open(os.path.join(AQUI, "desperto"), "w").close()
sys.stdout.buffer.write(respuesta.get("salida", "").encode("utf-8"))
sys.stderr.buffer.write(respuesta.get("error", "").encode("utf-8"))
sys.exit(respuesta.get("codigo", 0))
''' % (VIGILADAS,)


def m():
    return importlib.import_module("vigilar_pr")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def _borrar_arbol(ruta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(ruta, onexc=_quitar)
    else:
        shutil.rmtree(ruta, onerror=_quitar)


def _entorno_sin_git():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in AISLAMIENTO_GIT}


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false",
                        "-c", "init.defaultBranch=main", "-c", "maintenance.auto=false", "-c", "gc.auto=0", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=_entorno_sin_git())
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


def pr(**cambios):
    datos = {"number": 12, "url": URL, "state": "OPEN", "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN", "reviewDecision": "APPROVED",
             "statusCheckRollup": [{"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "SUCCESS"}]}
    datos.update(cambios)
    return datos


def hilos(*nodos, total=None, siguiente=False):
    return {"data": {"repository": {"pullRequest": {"reviewThreads": {
        "totalCount": len(nodos) if total is None else total, "pageInfo": {"hasNextPage": siguiente}, "nodes": list(nodos)}}}}}


def respuesta(datos=None, codigo=0, error="", dormir=0):
    return {"codigo": codigo, "salida": "" if datos is None else json.dumps(datos), "error": error, "dormir": dormir}


def defecto():
    return {"pr view": respuesta(pr()), "pr checks": respuesta([{"name": "build", "bucket": "pass"}]),
            "api graphql": respuesta(hilos({"isResolved": True, "path": "a.py", "line": 3}))}


@contextlib.contextmanager
def variables(valores):
    previo = {clave: os.environ.get(clave) for clave in valores}
    for clave, valor in valores.items():
        if valor is None:
            os.environ.pop(clave, None)
        else:
            os.environ[clave] = valor
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


def correr(argv, cwd=None):
    salida, error = io.StringIO(), io.StringIO()
    previo = os.getcwd()
    try:
        if cwd is not None:
            os.chdir(cwd)
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            codigo = m().main([str(a) for a in argv])
    finally:
        os.chdir(previo)
    return codigo, salida.getvalue(), error.getvalue()


def misma(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


class Caso:
    def __enter__(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="vigilar-pr-")))
        try:
            return self._armar()
        except BaseException:
            self.__exit__()
            raise

    def _armar(self):
        self.repo = self.base / "repo"
        git(self.base, "init", "-q", str(self.repo))
        (self.repo / "a.txt").write_bytes(b"base\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "c")
        git(self.repo, "remote", "add", "origin", "https://github.com/duena/proyecto.git")
        self.bin = self.base / "bin"
        self.bin.mkdir()
        (self.bin / "falso_gh.py").write_text(FALSO, encoding="utf-8")
        if NT:
            self.gh = self.bin / "gh.cmd"
            self.gh.write_text('@"%s" "%%~dp0falso_gh.py" %%*\r\n' % sys.executable, encoding="ascii")
        else:
            self.gh = self.bin / "gh"
            self.gh.write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, self.bin / "falso_gh.py"), encoding="utf-8")
            self.gh.chmod(0o755)
        self.conducta()
        return self

    def conducta(self, cambios=None):
        (self.bin / "conducta.json").write_text(json.dumps({**defecto(), **(cambios or {})}), encoding="utf-8")
        self.limpiar()

    def limpiar(self):
        try:
            (self.bin / "registro.jsonl").unlink()
        except FileNotFoundError:
            pass

    def llamadas(self):
        ruta = self.bin / "registro.jsonl"
        return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()] if ruta.is_file() else []

    def correr(self, *argv, cwd=None):
        return correr(["--gh", self.gh, "--repo", self.repo, *argv], cwd=cwd)

    def esperar_al_falso(self, segundos=15):
        if not NT:
            return
        hasta = time.monotonic() + segundos
        while not (self.bin / "desperto").exists() and time.monotonic() < hasta:
            time.sleep(0.1)
        time.sleep(0.3)

    def __exit__(self, *_):
        _borrar_arbol(self.base)
        if self.base.exists():
            SOBRANTES.append(str(self.base))


def test_sin_nada_que_atender_sale_con_0_y_hace_solo_tres_lecturas_desde_el_repo():
    with Caso() as w:
        assert w.correr() == (0, TODO_BIEN, ""), w.correr()
        llamadas = w.llamadas()
        assert [l["args"] for l in llamadas] == [
            ["pr", "view", "--json", CAMPOS_DEL_PR],
            ["pr", "checks", "12", "--json", "name,bucket"],
            ["api", "graphql", "--hostname", "github.com", "--input", "-"],
        ], llamadas
        assert all(misma(l["cwd"], w.repo) for l in llamadas), [l["cwd"] for l in llamadas]
        cuerpo = json.loads(llamadas[2]["entrada"])
        assert cuerpo["variables"] == {"owner": "duena", "name": "proyecto", "number": 12}, cuerpo
        assert "reviewThreads" in cuerpo["query"] and "isResolved path line" in cuerpo["query"], cuerpo


def test_un_pr_que_ya_no_esta_abierto_sale_con_0_sin_leer_sus_checks_ni_sus_hilos():
    for estado, texto in (("MERGED", "mergeado"), ("CLOSED", "cerrado sin mergear")):
        with Caso() as w:
            w.conducta({"pr view": respuesta(pr(state=estado, mergeable="UNKNOWN", reviewDecision="CHANGES_REQUESTED"))})
            assert w.correr() == (0, "PR #12: %s, %s.\nResumen: el PR ya no está abierto, así que no hay nada que vigilar.\n" % (texto, URL),
                                  ""), w.correr()
            assert [l["args"][:2] for l in w.llamadas()] == [["pr", "view"]], w.llamadas()


def test_cada_cosa_que_pide_atencion_sale_con_1_y_la_nombra_el_resumen():
    casos = [
        ({"pr checks": respuesta([{"name": "build", "bucket": "pass"}, {"name": "lint", "bucket": "fail"}], codigo=1)},
         "Checks: 1 pasó, 1 falló (lint).", "1 check que falló"),
        ({"pr checks": respuesta([{"name": "e2e", "bucket": "cancel"}], codigo=1)}, "Checks: 1 cancelado (e2e).", "1 check cancelado"),
        ({"pr view": respuesta(pr(mergeable="CONFLICTING", mergeStateStatus="DIRTY"))}, "Conflictos: sí; estado de merge: DIRTY.",
         "conflictos"),
        ({"pr view": respuesta(pr(mergeable="UNKNOWN", mergeStateStatus="DIRTY"))}, "Conflictos: sí; estado de merge: DIRTY.",
         "conflictos"),
        ({"pr view": respuesta(pr(reviewDecision="CHANGES_REQUESTED"))}, "Revisión: piden cambios.", "cambios pedidos"),
        ({"api graphql": respuesta(hilos({"isResolved": False, "path": "a.py", "line": 2}))},
         "Hilos sin resolver: 1, en a.py:2 (su texto no se muestra: léelos en el PR).", "1 hilo sin resolver"),
    ]
    with Caso() as w:
        for cambios, linea, motivo in casos:
            w.conducta(cambios)
            codigo, salida, error = w.correr()
            assert (codigo, error) == (1, ""), (cambios, codigo, salida, error)
            assert linea in salida.split("\n"), (linea, salida)
            assert salida.endswith("Resumen: necesita atención: %s.\n" % motivo), salida
        w.conducta({"pr view": respuesta(pr(mergeable="CONFLICTING", mergeStateStatus="DIRTY", reviewDecision="CHANGES_REQUESTED")),
                    "pr checks": respuesta([{"name": "lint", "bucket": "fail"}, {"name": "tipos", "bucket": "fail"},
                                            {"name": "e2e", "bucket": "cancel"}], codigo=1),
                    "api graphql": respuesta(hilos({"isResolved": False, "path": "a.py", "line": 2},
                                                   {"isResolved": False, "path": "b.py", "line": 5}))})
        assert w.correr() == (1, "PR #12: abierto, https://github.com/duena/proyecto/pull/12.\n"
                                 "Conflictos: sí; estado de merge: DIRTY.\n"
                                 "Checks: 2 fallaron (lint y tipos), 1 cancelado (e2e).\n"
                                 "Revisión: piden cambios.\n"
                                 "Hilos sin resolver: 2, en a.py:2 y b.py:5 (su texto no se muestra: léelos en el PR).\n"
                                 "Resumen: necesita atención: 2 checks que fallaron, 1 check cancelado, conflictos, cambios pedidos y 2 hilos "
                                 "sin resolver.\n", ""), w.correr()


def test_lo_pendiente_no_pide_atencion_y_el_codigo_8_de_gh_pr_checks_no_es_un_error():
    with Caso() as w:
        w.conducta({"pr checks": respuesta([{"name": "build", "bucket": "pass"}, {"name": "deploy", "bucket": "pending"},
                                            {"name": "docs", "bucket": "pending"}], codigo=8)})
        codigo, salida, error = w.correr()
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert "Checks: 1 pasó, 2 pendientes (deploy y docs).\n" in salida, salida
        assert salida.endswith("Resumen: nada que atender por ahora: 2 checks siguen pendientes.\n"), salida
        w.conducta({"pr view": respuesta(pr(mergeable="UNKNOWN", mergeStateStatus="UNKNOWN", reviewDecision="REVIEW_REQUIRED")),
                    "pr checks": respuesta([{"name": "opcional", "bucket": "skipping"}])})
        codigo, salida, error = w.correr()
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        for linea in ("Conflictos: GitHub todavía no lo calculó; estado de merge: UNKNOWN.", "Revisión: falta una aprobación.",
                      "Checks: 1 saltado.", "Resumen: nada que atender."):
            assert linea in salida.split("\n"), (linea, salida)
        w.conducta({"pr view": respuesta(pr(mergeStateStatus="BLOCKED", reviewDecision=""))})
        codigo, salida, error = w.correr()
        assert codigo == 0 and "Conflictos: no; estado de merge: BLOCKED.\n" in salida and "Revisión: no se pide.\n" in salida, salida


def test_sin_json_de_gh_pr_checks_los_checks_salen_del_rollup_y_otro_codigo_es_un_error():
    rollup = [{"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "SUCCESS"},
              {"__typename": "CheckRun", "name": "lint", "status": "COMPLETED", "conclusion": "FAILURE"},
              {"__typename": "StatusContext", "context": "ci/externo", "state": "PENDING"},
              {"__typename": "CheckRun", "name": "e2e", "status": "IN_PROGRESS", "conclusion": ""}]
    with Caso() as w:
        w.conducta({"pr view": respuesta(pr(statusCheckRollup=rollup)), "pr checks": respuesta(codigo=1, error="unknown flag: --json\n")})
        codigo, salida, error = w.correr()
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert "Checks: 1 pasó, 2 pendientes (ci/externo y e2e), 1 falló (lint).\n" in salida, salida
        w.conducta({"pr view": respuesta(pr(statusCheckRollup=[])),
                    "pr checks": respuesta(codigo=1, error="no checks reported on the 'feat/x' branch\n")})
        codigo, salida, error = w.correr()
        assert (codigo, error) == (0, "") and "Checks: ninguno.\n" in salida, (codigo, salida, error)
        w.conducta({"pr checks": respuesta(codigo=2, error="algo raro\n")})
        assert w.correr() == (2, "", "vigilar_pr: gh pr checks salió con 2: algo raro\n"), w.correr()


def test_el_texto_de_los_comentarios_nunca_sale_y_gh_solo_lee():
    with Caso() as w:
        w.conducta({
            "pr view": respuesta(pr(body=SECRETO, title=SECRETO, comments=[{"body": SECRETO}], reviews=[{"body": SECRETO}],
                                    statusCheckRollup=[{"__typename": "StatusContext", "context": "ci", "state": "SUCCESS",
                                                        "description": SECRETO}])),
            "pr checks": respuesta([{"name": "ci", "bucket": "pass", "description": SECRETO, "link": SECRETO}]),
            "api graphql": respuesta(hilos({"isResolved": False, "path": "a.py", "line": 1, "body": SECRETO,
                                            "comments": {"nodes": [{"body": SECRETO, "author": {"login": SECRETO}}]}})),
        })
        codigo, salida, error = w.correr()
        assert codigo == 1 and "a.py:1" in salida, (codigo, salida, error)
        assert SECRETO not in salida + error, salida + error
        llamadas = w.llamadas()
        assert [l["args"][:2] for l in llamadas] == [["pr", "view"], ["pr", "checks"], ["api", "graphql"]], llamadas
        prohibidas = {"-X", "--method", "-f", "-F", "--field", "--raw-field"}
        for llamada in llamadas:
            assert not prohibidas & set(llamada["args"]), llamada
            assert not any(a.startswith(("--method=", "--field=", "--raw-field=")) for a in llamada["args"]), llamada
        assert [l["entrada"] for l in llamadas[:2]] == ["", ""], llamadas
        consulta = json.loads(llamadas[2]["entrada"])["query"]
        assert consulta.startswith("query") and "mutation" not in consulta, consulta
        assert not any(campo in consulta for campo in ("body", "comments", "author")), consulta


def test_los_hilos_sin_resolver_dicen_donde_estan_con_tope_y_avisan_si_no_se_contaron_todos():
    with Caso() as w:
        w.conducta({"api graphql": respuesta(hilos({"isResolved": False, "path": "src/a.py", "line": 10},
                                                   {"isResolved": True, "path": "src/c.py", "line": 1},
                                                   {"isResolved": False, "path": "src/b.py", "line": None}))})
        codigo, salida, _ = w.correr()
        assert codigo == 1 and "Hilos sin resolver: 2, en src/a.py:10 y src/b.py (su texto no se muestra: léelos en el PR).\n" in salida, salida
        w.conducta({"api graphql": respuesta(hilos(*[{"isResolved": False, "path": "f%d.py" % i, "line": 1} for i in range(12)]))})
        codigo, salida, _ = w.correr()
        lugares = ", ".join("f%d.py:1" % i for i in range(10))
        assert "Hilos sin resolver: 12, en %s y 2 más (su texto no se muestra: léelos en el PR).\n" % lugares in salida, salida
        w.conducta({"api graphql": respuesta(hilos({"isResolved": False, "path": "a.py", "line": 1}, total=140, siguiente=True))})
        codigo, salida, _ = w.correr()
        assert codigo == 1, salida
        assert ("Hilos sin resolver: 1, en a.py:1 (su texto no se muestra: léelos en el PR); cuenta solo los primeros 100 de 140 "
                "hilos.\n") in salida, salida
        assert salida.endswith("Resumen: necesita atención: 1 hilo sin resolver y hilos sin contar (el PR tiene 140).\n"), salida


def test_un_remoto_que_no_es_de_github_sale_con_2_sin_llamar_a_gh_y_sin_mostrar_credenciales():
    with Caso() as w:
        git(w.repo, "remote", "set-url", "origin", "https://usuaria:clave-secreta@gitlab.com/duena/proyecto.git")
        git(w.repo, "remote", "add", "espejo", "git@gitlab.com:duena/proyecto.git")
        git(w.repo, "remote", "add", "local", str(w.base / "otro"))
        codigo, salida, error = w.correr()
        assert (codigo, salida, error) == (2, "", FUERA_DE_GITHUB % "gitlab.com y ruta local"), error
        assert "clave-secreta" not in error and "usuaria" not in error, error
        assert w.llamadas() == [], w.llamadas()
        for nombre in ("origin", "espejo", "local"):
            git(w.repo, "remote", "remove", nombre)
        assert w.correr() == (2, "", SIN_REMOTOS), w.correr()
        assert w.llamadas() == [], w.llamadas()
        git(w.repo, "remote", "add", "origin", "git@github.com:duena/proyecto.git")
        assert w.correr() == (0, TODO_BIEN, ""), "control positivo: un remoto de GitHub por ssh"
        git(w.repo, "remote", "set-url", "origin", "https://git.ejemplo.test/duena/proyecto.git")
        with variables({"GH_HOST": None}):
            assert w.correr() == (2, "", FUERA_DE_GITHUB % "git.ejemplo.test"), w.correr()
        with variables({"GH_HOST": "Git.Ejemplo.Test"}):
            assert w.correr() == (0, TODO_BIEN, ""), "control positivo: el dominio de GH_HOST cuenta como GitHub"


def test_sin_gh_sale_con_2_antes_de_correr_nada():
    with Caso() as w:
        vacia = w.base / "vacia"
        vacia.mkdir()
        with variables({"PATH": str(vacia)}):
            assert correr(["--repo", w.repo], cwd=vacia) == (2, "", SIN_GH % ""), correr(["--repo", w.repo], cwd=vacia)
        otra = w.base / "no-existe" / "gh"
        assert correr(["--gh", otra, "--repo", w.repo]) == (2, "", SIN_GH % (" en %s" % otra)), correr(["--gh", otra, "--repo", w.repo])
        assert w.llamadas() == [], w.llamadas()


def test_sin_sesion_de_gh_sale_con_2_y_dice_como_iniciarla():
    with Caso() as w:
        for comando in ("pr view", "pr checks", "api graphql"):
            w.conducta({comando: respuesta(codigo=4, error="To get started with GitHub CLI, please run:  gh auth login\n")})
            assert w.correr() == (2, "", SIN_SESION), (comando, w.correr())


def test_sin_pr_o_con_una_respuesta_ilegible_sale_con_2_y_lo_dice():
    with Caso() as w:
        w.conducta({"pr view": respuesta(codigo=1, error='no pull requests found for branch "feat/x"\n')})
        assert w.correr() == (2, "", 'vigilar_pr: gh pr view salió con 1: no pull requests found for branch "feat/x"\n'), w.correr()
        w.conducta({"pr view": respuesta()})
        assert w.correr() == (2, "", "vigilar_pr: gh pr view devolvió algo que no se pudo leer\n"), w.correr()
        w.conducta({"pr view": respuesta(pr(url="https://github.com/duena"))})
        assert w.correr() == (2, "", "vigilar_pr: gh pr view devolvió una URL del PR que no se pudo leer\n"), w.correr()
        w.conducta({"api graphql": respuesta({"data": {"repository": None}})})
        assert w.correr() == (2, "", "vigilar_pr: gh api graphql devolvió algo que no se pudo leer\n"), w.correr()


def test_una_llamada_que_no_termina_a_tiempo_sale_con_2_sin_esperarla():
    with Caso() as w:
        inicio = time.monotonic()
        w.correr()
        referencia = time.monotonic() - inicio
        plazo, margen = tope_con_carga(1.5, referencia), tope_con_carga(3, referencia)
        dormir = plazo + margen + 2
        w.conducta({"pr view": respuesta(pr(), dormir=dormir)})
        inicio = time.monotonic()
        codigo, salida, error = w.correr("--plazo", "%.2f" % plazo)
        tardo = time.monotonic() - inicio
        w.esperar_al_falso(dormir + 15)
        assert (codigo, salida, error) == (2, "", NO_TERMINO), (codigo, salida, error)
        assert tardo < plazo + margen, "no esperó al gh colgado: %.1f s, con un plazo de %.2f s y un margen de %.1f s" % (tardo, plazo, margen)


def test_los_caracteres_de_control_y_las_secuencias_ansi_no_llegan_a_la_salida():
    with Caso() as w:
        w.conducta({"pr view": respuesta(pr(mergeStateStatus="CLEAN\x1b[2J\x9b31m")),
                    "pr checks": respuesta([{"name": "lint\x1b[31mrojo\x1b[0m‮\x07", "bucket": "fail"}], codigo=1),
                    "api graphql": respuesta(hilos({"isResolved": False, "path": "src/a\x1b]0;titulo\x07.py​", "line": 3}))})
        codigo, salida, error = w.correr()
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert not [c for c in ("\x1b", "\x07", "\x9b", "‮", "​") if c in salida], repr(salida)
        assert "Conflictos: no; estado de merge: CLEAN.\n" in salida and "1 falló (lintrojo)" in salida and "src/a.py:3" in salida, salida
        w.conducta({"pr view": respuesta(codigo=1, error="fallo\x1b[31m rojo\x07\r\nsegunda línea\n")})
        assert w.correr() == (2, "", "vigilar_pr: gh pr view salió con 1: fallo rojo\n"), repr(w.correr())


def test_gh_corre_sin_prompts_sin_terminal_y_sin_las_variables_de_git_del_repo_de_quien_llama():
    with Caso() as w:
        ajeno = {"GH_FORCE_TTY": "1", "CLICOLOR_FORCE": "1", "GH_DEBUG": "api", "DEBUG": "1",
                 "GIT_INDEX_FILE": str(w.base / "indice-ajeno"), "GIT_DIR": str(w.base / "git-ajeno")}
        with variables(ajeno):
            assert w.correr() == (0, TODO_BIEN, ""), w.correr()
        llamadas = w.llamadas()
        assert len(llamadas) == 3, llamadas
        for llamada in llamadas:
            entorno = llamada["env"]
            assert {clave: entorno[clave] for clave in ("GH_PROMPT_DISABLED", "GH_NO_UPDATE_NOTIFIER", "GH_SPINNER_DISABLED", "NO_COLOR",
                                                       "CLICOLOR", "GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE", "GIT_ASKPASS")} == {
                "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "GH_SPINNER_DISABLED": "1", "NO_COLOR": "1", "CLICOLOR": "0",
                "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": ""}, entorno
            assert all(entorno[clave] is None for clave in ajeno), entorno


def test_los_errores_de_uso_salen_con_2_pr_elige_el_numero_y_sin_repo_vale_la_carpeta_actual():
    with Caso() as w:
        for argv in (["--pr", "0"], ["--pr", "x"], ["--pr", "²"], ["--plazo", "0"], ["--plazo", "nan"], ["--otra"]):
            codigo, salida, _ = w.correr(*argv)
            assert (codigo, salida) == (2, ""), (argv, codigo, salida)
        assert w.llamadas() == [], w.llamadas()
        fuera = w.base / "no-existe"
        assert correr(["--gh", w.gh, "--repo", fuera]) == (2, "", "vigilar_pr: %s no es un repo git\n" % fuera), correr(
            ["--gh", w.gh, "--repo", fuera])
        w.conducta({"pr view": respuesta(pr(number=7, url="https://github.com/duena/proyecto/pull/7"))})
        codigo, salida, _ = w.correr("--pr", "7")
        assert codigo == 0 and salida.startswith("PR #7: abierto, https://github.com/duena/proyecto/pull/7.\n"), salida
        llamadas = w.llamadas()
        assert [l["args"] for l in llamadas[:2]] == [["pr", "view", "7", "--json", CAMPOS_DEL_PR],
                                                    ["pr", "checks", "7", "--json", "name,bucket"]], llamadas
        assert json.loads(llamadas[2]["entrada"])["variables"]["number"] == 7, llamadas[2]
        w.conducta()
        sub = w.repo / "sub"
        sub.mkdir()
        assert correr(["--gh", w.gh], cwd=sub) == (0, TODO_BIEN, ""), correr(["--gh", w.gh], cwd=sub)
        assert all(misma(l["cwd"], w.repo) for l in w.llamadas()), w.llamadas()


def test_la_cli_como_proceso_sale_con_su_codigo_y_escribe_utf8_aunque_la_consola_no_lo_sea():
    with Caso() as w:
        entorno = {k: v for k, v in _entorno_sin_git().items() if k != "CLAUDE_PROJECT_DIR"}
        entorno["PYTHONIOENCODING"] = "cp1252"
        r = subprocess.run([sys.executable, str(SCRIPT), "--gh", str(w.gh), "--repo", str(w.repo)], capture_output=True, env=entorno)
        assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
        assert r.stdout.decode("utf-8").replace("\r\n", "\n") == TODO_BIEN, r.stdout
        r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, env=entorno)
        assert r.returncode == 0 and all(o in r.stdout for o in (b"--repo", b"--pr", b"--gh", b"--plazo")), (r.returncode, r.stdout)


@contextlib.contextmanager
def git_aislado():
    carpeta = Path(tempfile.mkdtemp(prefix="vigilar-pr-git-"))
    (carpeta / "global").write_bytes(b"")
    (carpeta / "sistema").write_bytes(b"")
    previo = {k: os.environ.get(k) for k in AISLAMIENTO_GIT}
    os.environ.update(GIT_CONFIG_GLOBAL=str(carpeta / "global"), GIT_CONFIG_SYSTEM=str(carpeta / "sistema"), GIT_CONFIG_NOSYSTEM="1")
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor
        _borrar_arbol(carpeta)
        if carpeta.exists():
            SOBRANTES.append(str(carpeta))


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
    fallas = 0
    with git_aislado(), variables({"GH_HOST": None, "GH_FORCE_TTY": None, "CLAUDE_PROJECT_DIR": None}):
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
