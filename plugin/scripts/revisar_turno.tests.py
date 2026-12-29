import ast
import contextlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_RUTA = AQUI / "revisar_turno.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
SILENCIO = (0, "", b"")
FRASE = "Si ese cambio no es tuyo, no lo toques y avísale al usuario."
NO_CIERRA = "odd-ws: el agente quiso cerrar el turno con una regla sin cumplir. La corrige él ahora; si necesita algo de ti, te lo pregunta."
AISLAMIENTO = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM", "CLAUDE_PROJECT_DIR")
PLAZO_HOLGADO = 120
ESPERA_DEL_PROCESO = PLAZO_HOLGADO + 60
FACTOR_DE_CARGA = 10


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


from odd_ws import capas as convencion  # noqa: E402
from odd_ws import casa_de_pruebas  # noqa: E402, F401
from odd_ws import comun  # noqa: E402
from odd_ws import sesiones  # noqa: E402
from odd_ws.capacidades import FIN_TURNO  # noqa: E402
from odd_ws.eventos import FinTurno, Herramienta, InicioTurno, Permitir, Seguir  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("revisar_turno", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


R = _cargar() if _RUTA.exists() else None

STUB = '''import types
REGLAS = (types.SimpleNamespace(id="T-01", sembrado="x MALO BLOQ"),)
def verificar(ctx):
    salida = []
    for n, t in ctx["agregadas"]:
        if "MALO" in t:
            salida.append({"id": "T-01", "modo": "bloqueo" if "BLOQ" in t else "aviso", "severidad": "ALTA",
                           "linea": n, "fragmento": "MALO", "mensaje": "l\\u00ednea marcada"})
    return salida
'''
STUB_EXPLOTA = '''def verificar(ctx):
    raise SystemExit(7)
'''
STUB_LENTO = '''import time
def verificar(ctx):
    limite = ctx["limite"]
    time.sleep(60 if limite is None else max(0.0, limite - time.monotonic()))
    return []
'''


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    base = Path(tempfile.mkdtemp(prefix="revisar-turno-test-"))
    vacio = base / "gitconfig-vacio"
    vacio.write_bytes(b"")
    previo = {clave: os.environ.get(clave) for clave in AISLAMIENTO}
    os.environ.pop("CLAUDE_PROJECT_DIR", None)
    os.environ.update({"GIT_CONFIG_GLOBAL": str(vacio), "GIT_CONFIG_SYSTEM": str(vacio), "GIT_CONFIG_NOSYSTEM": "1"})
    try:
        yield base
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor
        if sys.version_info >= (3, 12):
            shutil.rmtree(base, onexc=_quitar)
        else:
            shutil.rmtree(base, onerror=_quitar)
        if base.exists():
            SOBRANTES.append(str(base))


def _entorno():
    return {k: v for k, v in os.environ.items() if k not in comun.VARIABLES_DE_REPO_GIT}


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=_entorno())
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout


def escribir(raiz, rel, texto):
    p = Path(raiz) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(texto.encode("utf-8") if isinstance(texto, str) else texto)
    return p


def agregar(ruta, texto):
    with open(ruta, "ab") as f:
        f.write(texto.encode("utf-8"))


BASE = {"db/a.sql": "uno\ndos\n", "db/b.sql": "tres\n", "README.md": "hola\n"}


def calibrar(inst, capa):
    import reglas
    corpus = Path(inst).parent / "corpus-vacio"
    corpus.mkdir(parents=True, exist_ok=True)
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = reglas.main(["--calibrar", capa, str(corpus), "--guardar", "--raiz", str(inst)])
    assert codigo == 0, (codigo, salida.getvalue(), error.getvalue())


def escenario(base, archivos=None, modulo=STUB, calibrada=True):
    repo = Path(base) / "equipo" / "app"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    for rel, texto in (BASE if archivos is None else archivos).items():
        escribir(repo, rel, texto)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    inst = Path(base) / "inst"
    config = {"schema_version": 1, "repos": {"app": {}},
              "layers": {"sql": {"extensions": [".sql"], "repos": ["app"], "workshop": ["taller/*.sql"]}}}
    escribir(inst, "workspace.config.json", json.dumps(config))
    escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(repo)}}}))
    escribir(inst, ".gitignore", "workspace.local.json\n.claude/estado/\n")
    escribir(inst, convencion.chequeo("sql"), modulo)
    if calibrada and modulo is STUB:
        calibrar(inst, "sql")
    git(inst, "init", "-q")
    git(inst, "add", "-A")
    git(inst, "commit", "-q", "-m", "instancia")
    return repo, inst


def inicio(inst, sesion="s1", turno="t1", plazo=60, **extra):
    return R.decidir(InicioTurno(sesion=sesion, cwd=str(inst), turno=turno, **extra), raiz=str(inst), plazo=plazo)


def fin(inst, sesion="s1", plazo=60, host="claude-code", **extra):
    return R.decidir(FinTurno(sesion=sesion, cwd=str(inst), turno="t1", **extra), raiz=str(inst), plazo=plazo, host=host)


def turnos(inst):
    return Path(inst) / convencion.ESTADO / "turnos"


def foto(inst, sesion="s1"):
    return turnos(inst) / sesion


def manifiesto(inst, sesion="s1"):
    return json.loads((foto(inst, sesion) / "manifiesto.json").read_text(encoding="utf-8"))


def canonica(ruta):
    return os.path.normcase(os.path.realpath(str(ruta)))


def fotografiados(inst, sesion="s1"):
    return sorted(canonica(entrada["ruta"]) for entrada in manifiesto(inst, sesion)["archivos"])


def contenido_de_la_foto(inst, ruta, sesion="s1"):
    for entrada in manifiesto(inst, sesion)["archivos"]:
        if canonica(entrada["ruta"]) == canonica(ruta):
            return (foto(inst, sesion) / entrada["foto"]).read_bytes()
    return None


def motivo(decision):
    assert isinstance(decision, Seguir), decision
    return decision.motivo


def nombra(texto, ruta):
    partes = Path(ruta).parts
    formas = (str(ruta), os.path.realpath(str(ruta)), *("- %s," % "/".join(partes[-n:]) for n in range(2, len(partes))))
    return any(os.path.normcase(forma) in os.path.normcase(texto) for forma in formas)


def test_el_inicio_de_un_subagente_no_saca_foto():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        for extra in ({"agente": "Explore"}, {"id_agente": "a1"}, {"agente": "writer-sql", "id_agente": "a2"}):
            assert inicio(inst, **extra) == Permitir(), extra
            assert not turnos(inst).exists(), extra
        assert inicio(inst) == Permitir()
        assert foto(inst).is_dir(), "el inicio del principal sí saca la foto"


def test_cada_mensaje_mantiene_viva_la_sesion_que_guarda_un_ticket_y_el_de_un_subagente_no():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        raiz = str(inst)
        sesiones.guardar_ticket(raiz, "s1", "tickets/T-1-x")
        viejo = time.time() - sesiones.VIDA - 60
        for extra in ({"agente": "Explore"}, {"id_agente": "a1"}, {}, {}):
            os.utime(sesiones.carpeta(raiz, "s1"), (viejo, viejo))
            pendiente = foto(inst).is_dir()
            assert inicio(inst, **extra) == Permitir(), extra
            viva = sesiones.vivas(raiz) == [("s1", "tickets/T-1-x")]
            assert viva == (not extra), (extra, pendiente)
        assert pendiente, "control: el último mensaje encontró la foto del anterior y no la pisó"


def test_la_foto_guarda_solo_los_archivos_de_capa_sucios_con_su_contenido():
    with temporal() as base:
        repo, inst = escenario(base, {"db/a.sql": "uno\n", "db/b.sql": "dos\n", "b.sql": "raiz\n", "README.md": "hola\n"})
        arbol = base / "equipo" / "app-wt"
        git(repo, "worktree", "add", "-q", str(arbol), "-b", "otra")
        sucios = [escribir(repo, "db/a.sql", "uno\nsucio\n"), escribir(repo, "db/sub/n.sql", "nuevo\n"),
                  escribir(repo, "db/con espacio.sql", "espacio\n"), escribir(repo, "db/canción.sql", "tilde\n"),
                  escribir(arbol, "db/a.sql", "uno\nen el worktree\n")]
        git(repo, "mv", "db/b.sql", "db/r.sql")
        sucios.append(repo / "db" / "r.sql")
        escribir(repo, "README.md", "hola\ncambiado\n")
        assert inicio(inst) == Permitir()
        assert fotografiados(inst) == sorted(canonica(p) for p in sucios), fotografiados(inst)
        for ruta in sucios:
            assert contenido_de_la_foto(inst, ruta) == ruta.read_bytes(), ruta
        assert sorted(os.listdir(turnos(inst))) == ["s1"], "la foto se escribe de una vez, sin restos"
        assert manifiesto(inst)["turno"] == "t1"


def test_un_archivo_en_conflicto_entra_en_la_foto():
    with temporal() as base:
        repo, inst = escenario(base)
        git(repo, "checkout", "-q", "-b", "otra")
        agregar(repo / "db" / "a.sql", "otra\n")
        git(repo, "commit", "-qam", "otra")
        git(repo, "checkout", "-q", "main")
        agregar(repo / "db" / "a.sql", "main\n")
        git(repo, "commit", "-qam", "main")
        try:
            git(repo, "merge", "-q", "otra")
        except RuntimeError:
            pass
        assert git(repo, "status", "--porcelain").startswith("UU "), git(repo, "status", "--porcelain")
        assert inicio(inst) == Permitir()
        assert fotografiados(inst) == [canonica(repo / "db" / "a.sql")], fotografiados(inst)


def test_en_codex_cada_mensaje_anota_con_que_version_corrio():
    with temporal() as base:
        _, inst = escenario(base)
        original, R.raiz_del_plugin.vigente = R.raiz_del_plugin.vigente, lambda: Path("cache") / "0.61.0"
        try:
            for host in ("claude-code", "pi", "codex"):
                R.decidir(InicioTurno(sesion=host, cwd=str(inst), turno="t1"), raiz=str(inst), plazo=60, host=host)
                assert (inst / ".claude" / "estado" / "codex.version").is_file() == (host == "codex"), host
        finally:
            R.raiz_del_plugin.vigente = original


def test_una_foto_pendiente_no_se_pisa():
    with temporal() as base:
        repo, inst = escenario(base)
        a = escribir(repo, "db/a.sql", "uno\ndos\nv1\n")
        assert inicio(inst, turno="t1") == Permitir()
        escribir(repo, "db/a.sql", "uno\ndos\nv2 MALO BLOQ\n")
        escribir(repo, "db/b.sql", "tres\notro\n")
        assert inicio(inst, turno="t2") == Permitir()
        assert manifiesto(inst)["turno"] == "t1"
        assert fotografiados(inst) == [canonica(a)], fotografiados(inst)
        assert contenido_de_la_foto(inst, a) == b"uno\ndos\nv1\n"
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 3" in texto, texto


def test_un_turno_sin_cambios_deja_pasar_y_borra_la_foto():
    with temporal() as base:
        repo, inst = escenario(base)
        a = escribir(repo, "db/a.sql", "uno\nviejo MALO BLOQ\ndos\n")
        verificar_capa = importlib.import_module("verificar_capa")
        import config_loader
        _, hallazgos = verificar_capa.verificar_archivo(str(a), config_loader.cargar(inst))
        assert [h["modo"] for h in hallazgos] == ["bloqueo"], "contra HEAD la línea sí bloquea: %r" % hallazgos
        assert inicio(inst) == Permitir()
        assert fin(inst) == Permitir()
        assert not foto(inst).exists()


def test_un_archivo_de_capa_escrito_por_cualquier_via_con_un_bloqueo_hace_seguir_y_lo_nombra():
    with temporal() as base:
        repo, inst = escenario(base)
        b = repo / "db" / "b.sql"
        agregar(b, "z MALO BLOQ\n")
        parche = base / "cambio.patch"
        parche.write_bytes(git(repo, "diff").encode("utf-8"))
        git(repo, "checkout", "--", "db/b.sql")
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\ny MALO\n")
        git(repo, "apply", str(parche))
        texto = motivo(fin(inst))
        assert nombra(texto, a) and nombra(texto, b), texto
        assert texto.startswith(NO_CIERRA + "\n- db/a.sql, línea 3, «MALO»: línea marcada (T-01)\n") and "ALTA" not in texto and "línea 2, «MALO»: línea marcada" in texto, texto
        assert "Estos solo avisan" in texto and "línea 4, «MALO»: línea marcada" in texto, "los avisos van en el mismo mensaje: %s" % texto
        assert texto.index("Estos solo avisan") > texto.index("línea 2, «MALO»: línea marcada"), texto
        assert "Si la regla se equivoca, no la esquives" in texto and "graduar.py\" --corrige T-01`" in texto, texto
        assert "disputa" not in texto and str(inst) not in texto, "la nota que la apaga la da --corrige: %s" % texto
        assert FRASE in texto, texto
        assert "Edit o Write" in texto, texto
        assert foto(inst).is_dir(), "con un bloqueo la foto queda para la continuación"
        assert "apply_patch" in motivo(fin(inst, host="codex"))


def test_un_error_que_sigue_hace_seguir_aunque_el_mensaje_nombre_la_regla_y_pide_no_repetir_la_explicacion():
    with temporal() as base:
        repo, inst = escenario(base)
        a = repo / "db" / "a.sql"
        inicio(inst)
        agregar(a, "x MALO BLOQ\n")
        for dicho in (None, "Corregí T-01 en a.sql", "Lo dejé así: T-01 se equivoca acá. ¿Creo la disputa?"):
            texto = motivo(fin(inst, ultimo_mensaje=dicho))
            assert "(T-01)" in texto and nombra(texto, a), texto
            assert "Si ya se lo dijiste, no lo repitas" in texto and "una línea" in texto, texto


def test_un_bloqueo_sin_calibrar_no_hace_seguir_y_su_aviso_dice_por_que():
    with temporal() as base:
        repo, inst = escenario(base, calibrada=False)
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        assert fin(inst) == Permitir(), "sin calibrar, el bloqueo no hace seguir"
        import config_loader
        bloqueos, avisos, por_archivo = R._chequear([(R.Cambio(str(a), str(repo), None, False), None)], config_loader.cargar(inst), None)
        assert bloqueos == [] and len(avisos) == 1 and por_archivo == [(str(a), [])], (bloqueos, avisos, por_archivo)
        from odd_ws import calibracion
        assert avisos[0]["texto"] == "- db/a.sql, línea 3, «MALO»: línea marcada (T-01)", avisos
        assert calibracion.por_que_solo_avisan(avisos)[0] == "T-01 debería frenar y hoy solo avisa: falta probarla contra el proyecto.", avisos


def fotos_del_writer(inst, sesion="s1", agente="writer-sql"):
    carpeta = Path(inst) / convencion.ESTADO_WRITERS / sesion / (agente + ".fotos")
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def marcar(carpeta, ruta, extension):
    (carpeta / (R.clave_foto(str(ruta)) + extension)).write_bytes(b"")


def test_un_archivo_con_un_writer_en_curso_queda_para_su_compuerta():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        a, b = repo / "db" / "a.sql", repo / "db" / "b.sql"
        agregar(a, "x MALO BLOQ\n")
        agregar(b, "z MALO BLOQ\n")
        marcar(fotos_del_writer(inst), a, ".foto")
        texto = motivo(fin(inst, segundo_plano=True))
        assert nombra(texto, b) and not nombra(texto, a), texto
        marcar(fotos_del_writer(inst, sesion="s2"), b, ".foto")
        assert nombra(motivo(fin(inst, segundo_plano=True)), b), "la foto de un writer de otra sesión no saca el archivo"


def test_un_archivo_nuevo_de_un_writer_en_curso_queda_para_su_compuerta():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        b = repo / "db" / "b.sql"
        agregar(b, "z MALO BLOQ\n")
        nuevo = escribir(repo, "db/n.sql", "x MALO BLOQ\n")
        marcar(fotos_del_writer(inst), nuevo, ".nuevo")
        texto = motivo(fin(inst, segundo_plano=True))
        assert nombra(texto, b) and not nombra(texto, nuevo), "writer_guard marca con .nuevo lo que el writer crea: %s" % texto


def test_la_foto_de_un_writer_solo_cuenta_si_el_host_avisa_trabajo_en_segundo_plano():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        nuevo = escribir(repo, "db/n.sql", "y MALO BLOQ\n")
        fotos = fotos_del_writer(inst)
        marcar(fotos, a, ".foto")
        marcar(fotos, nuevo, ".nuevo")
        _, terminar, _ = _turno_por_host("claude-code", inst)
        texto = _motivo_de_la_salida("claude-code", R.correr(terminar, raiz=str(inst), plazo=60, host="claude-code"))
        assert nombra(texto, a) and nombra(texto, nuevo), "sin trabajo en segundo plano, un writer caído no esconde nada: %s" % texto
        assert foto(inst).is_dir()
        en_curso = dict(terminar, background_tasks=[{"id": "task-001", "type": "subagent", "status": "running",
                                                     "description": "writer", "agent_type": "writer-sql"}])
        assert R.correr(en_curso, raiz=str(inst), plazo=60, host="claude-code") == SILENCIO, (
            "con trabajo en segundo plano, los dos quedan para writer_stop")


def test_un_commit_durante_el_turno_no_saca_los_cambios_de_la_revision():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        escribir(repo, "README.md", "hola\nz MALO BLOQ\n")
        git(repo, "commit", "-qam", "x")
        nuevo = escribir(repo, "db/n.sql", "n MALO BLOQ\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "y")
        assert git(repo, "status", "--porcelain") == ""
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 3" in texto, texto
        assert nombra(texto, nuevo) and "línea 1" in texto, texto
        assert "README" not in texto, texto


@contextlib.contextmanager
def hace_dos_horas():
    fecha = "@%d +0000" % (time.time() - 7200)
    os.environ.update(GIT_AUTHOR_DATE=fecha, GIT_COMMITTER_DATE=fecha)
    try:
        yield
    finally:
        del os.environ["GIT_AUTHOR_DATE"], os.environ["GIT_COMMITTER_DATE"]


def en_la_rama(repo, rama, texto, archivo="db/b.sql"):
    with hace_dos_horas():
        git(repo, "switch", "-qc", rama)
        agregar(repo / archivo, texto)
        git(repo, "commit", "-qam", "de " + rama)
        git(repo, "switch", "-q", "-")


def test_lo_que_trae_un_merge_de_un_commit_anterior_al_turno_no_cuenta_y_lo_propio_si():
    for archivo in ("db/a.sql", "db/b.sql"):
        with temporal() as base:
            repo, inst = escenario(base)
            en_la_rama(repo, "suya", "de otra persona MALO BLOQ\n")
            assert inicio(inst) == Permitir()
            git(repo, "merge", "-q", "suya")
            assert fin(inst) == Permitir(), "lo que trajo el merge no lo escribió el agente"
            assert inicio(inst, turno="t2") == Permitir()
            git(repo, "reset", "-q", "--hard", "HEAD~1")
            assert fin(inst) == Permitir()
            assert inicio(inst, turno="t3") == Permitir()
            git(repo, "merge", "-q", "suya")
            agregar(repo / archivo, "mia MALO BLOQ\n")
            git(repo, "commit", "-qam", "mia")
            texto = motivo(fin(inst))
            assert nombra(texto, repo / archivo) and texto.count("(T-01)") == 1, (archivo, texto)


def test_el_perdon_de_una_linea_que_ya_estaba_mal_lo_gasta_primero_la_que_trajo_el_merge():
    for commitear in (False, True):
        for final in ("mia MALO BLOQ\nfecha2 MALO BLOQ\n", "fecha2 MALO BLOQ\nmia MALO BLOQ\n"):
            with temporal() as base:
                repo, inst = escenario(base, {"db/a.sql": "uno\nfecha MALO BLOQ\ndos\n", "db/b.sql": "tres\n"})
                a = repo / "db" / "a.sql"
                with hace_dos_horas():
                    git(repo, "switch", "-qc", "suya")
                    escribir(repo, "db/a.sql", "uno\nfecha2 MALO BLOQ\ndos\n")
                    git(repo, "commit", "-qam", "suya")
                    git(repo, "switch", "-q", "-")
                    agregar(repo / "db" / "b.sql", "limpia\n")
                    git(repo, "commit", "-qam", "aparte")
                assert inicio(inst) == Permitir()
                git(repo, "merge", "-q", "--no-commit", "suya")
                escribir(repo, "db/a.sql", "uno\n" + final + "dos\n")
                if commitear:
                    git(repo, "commit", "-qam", "merge")
                texto = motivo(fin(inst))
                assert nombra(texto, a) and texto.count("(T-01)") == 1, (commitear, final, texto)


def test_cambiar_una_linea_que_trajo_el_merge_y_dejarla_mal_si_cuenta():
    with temporal() as base:
        repo, inst = escenario(base)
        en_la_rama(repo, "suya", "de otra persona MALO BLOQ\n")
        assert inicio(inst) == Permitir()
        git(repo, "merge", "-q", "suya")
        b = repo / "db" / "b.sql"
        b.write_bytes(b.read_bytes().replace(b"de otra persona", b"cambiada"))
        assert nombra(motivo(fin(inst)), b)


def test_un_commit_del_mismo_segundo_en_que_empezo_el_turno_cuenta():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        fecha = "@%d +0000" % manifiesto(inst)["empezo"]
        a = repo / "db" / "a.sql"
        agregar(a, "mia MALO BLOQ\n")
        os.environ.update(GIT_AUTHOR_DATE=fecha, GIT_COMMITTER_DATE=fecha)
        try:
            git(repo, "commit", "-qam", "mia")
        finally:
            del os.environ["GIT_AUTHOR_DATE"], os.environ["GIT_COMMITTER_DATE"]
        assert nombra(motivo(fin(inst)), a)


def test_un_commit_que_nace_en_el_turno_cuenta_aunque_lo_traiga_otra_rama():
    with temporal() as base:
        repo, inst = escenario(base)
        en_la_rama(repo, "suya", "de otra persona MALO BLOQ\n")
        git(repo, "commit", "-q", "--allow-empty", "-m", "aparte")
        assert inicio(inst) == Permitir()
        git(repo, "cherry-pick", "suya")
        assert nombra(motivo(fin(inst)), repo / "db" / "b.sql")


def test_lo_commiteado_en_el_turno_se_sigue_viendo_si_el_archivo_se_vuelve_a_editar():
    with temporal() as base:
        repo, inst = escenario(base)
        b = escribir(repo, "db/b.sql", "tres\nantes\n")
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        agregar(b, "y MALO BLOQ\n")
        git(repo, "commit", "-qam", "x")
        agregar(a, "limpia\n")
        agregar(b, "limpia\n")
        texto = motivo(fin(inst))
        assert nombra(texto, a) and nombra(texto, b), texto
        assert texto.count("línea 3") == 2 and "línea 4" not in texto, texto


def test_una_foto_sin_cabezas_de_la_version_anterior_se_revisa_como_antes():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        datos = manifiesto(inst)
        assert "cabezas" in datos, datos
        del datos["cabezas"]
        (foto(inst) / "manifiesto.json").write_text(json.dumps(datos), encoding="utf-8")
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        git(repo, "commit", "-qam", "x")
        b = repo / "db" / "b.sql"
        agregar(b, "y MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, b) and not nombra(texto, repo / "db" / "a.sql"), texto


def test_una_linea_mala_de_antes_del_turno_no_se_marca_despues_de_un_commit():
    with temporal() as base:
        repo, inst = escenario(base, {"db/a.sql": "uno\nviejo MALO BLOQ\n", "db/b.sql": "tres\n", "README.md": "hola\n"})
        b = escribir(repo, "db/b.sql", "tres\nsucia MALO BLOQ\n")
        escribir(repo, "db/c.sql", "c MALO BLOQ\n")
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "limpia\n")
        agregar(b, "limpia\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "x")
        assert fin(inst) == Permitir()
        assert not foto(inst).exists()


def test_un_checkout_a_otra_rama_durante_el_turno_no_marca_lo_que_ya_tenia_esa_rama():
    with temporal() as base:
        repo, inst = escenario(base)
        git(repo, "checkout", "-q", "-b", "otra")
        agregar(repo / "db" / "a.sql", "de otra MALO BLOQ\n")
        escribir(repo, "db/o.sql", "o MALO BLOQ\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "otra")
        git(repo, "checkout", "-q", "main")
        agregar(repo / "db" / "b.sql", "en main\n")
        git(repo, "commit", "-qam", "main")
        assert inicio(inst) == Permitir()
        git(repo, "checkout", "-q", "otra")
        assert fin(inst) == Permitir()
        assert not foto(inst).exists()


def test_una_linea_mala_que_ya_estaba_en_un_archivo_sucio_no_se_vuelve_a_marcar():
    with temporal() as base:
        repo, inst = escenario(base)
        a = escribir(repo, "db/a.sql", "uno\nviejo MALO BLOQ\ndos\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "uno\nviejo cambiado MALO BLOQ\ndos\nlimpia\n")
        assert fin(inst) == Permitir()
        assert not foto(inst).exists()
        assert inicio(inst) == Permitir()
        agregar(a, "nueva MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 5" in texto and "línea 2" not in texto, texto


def test_una_linea_mala_nueva_en_un_archivo_limpio_se_mide_contra_head():
    with temporal() as base:
        repo, inst = escenario(base, {"db/a.sql": "uno\nviejo MALO BLOQ\n", "README.md": "hola\n"})
        a = repo / "db" / "a.sql"
        assert inicio(inst) == Permitir()
        assert fotografiados(inst) == [], "un archivo limpio no entra en la foto"
        agregar(a, "nueva MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 3" in texto and "línea 2" not in texto, texto


STUB_LEGADO = '''import types


def t_40(ctx):
    return [{"id": "T-40", "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": t.strip(), "mensaje": "legado"}
            for n, t in ctx["agregadas"] if "MALO" in t]


REGLAS = (types.SimpleNamespace(id="T-40", sembrado="x MALO", verificar=t_40),)


def verificar(ctx):
    return t_40(ctx)
'''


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


def con_legado(base, texto, modulo=STUB_LEGADO, legados=(("T-40", "x MALO"),)):
    import reglas
    from odd_ws import linea_base
    repo, inst = escenario(base, {"db/a.sql": texto, "README.md": "hola\n"}, modulo=modulo)
    confirmados = [opcion for id_, fragmento in legados for opcion in ("--legado", "%s=%s" % (id_, linea_base.grupo(fragmento)))]
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = reglas.main(["--calibrar", "sql", str(repo / "db"), "--guardar", "--raiz", str(inst), *confirmados])
    assert codigo == 0, (codigo, salida.getvalue(), error.getvalue())
    return repo, inst, repo / "db" / "a.sql"


def test_al_terminar_el_turno_un_acierto_confirmado_no_hace_seguir_y_uno_mas_de_los_confirmados_si():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x  MALO\nuno\nx MALO\n")
        assert fin(inst) == Permitir(), "un confirmado que solo cambió sus espacios no hace seguir"
        assert inicio(inst) == Permitir()
        agregar(a, "x MALO\n")
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 4, «x MALO»: legado" in texto and "línea 1" not in texto, texto


def test_al_terminar_el_turno_la_copia_de_mas_del_turno_hace_seguir_aunque_el_hook_descuente_otra():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\ndos\n")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\n")
        git(repo, "commit", "-qam", "quita una copia del legado")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\ntres\nx MALO\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x MALO\nuno\ncuatro\nx MALO\ndos\ntres\nx MALO\n")
        texto = motivo(fin(inst))
        assert texto.count("(T-40)") == 1 and nombra(texto, a) and "línea 4, «x MALO»: legado" in texto, texto


def test_al_terminar_el_turno_la_copia_de_mas_que_git_empareja_con_el_legado_tambien_hace_seguir():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\ndos\nx MALO\ntres\ncuatro\n")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\ntres\ncuatro\ncinco\nx MALO\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x MALO\nx MALO\ndos\ntres\ncuatro\ncinco\nx MALO\n")
        texto = motivo(fin(inst))
        assert texto.count("(T-40)") == 1 and nombra(texto, a) and "línea 2, «x MALO»: legado" in texto, texto


def test_al_terminar_el_turno_mover_un_confirmado_cambiar_sus_espacios_o_quedar_en_el_cupo_no_hace_seguir():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\ndos\n")
        escribir(repo, "db/a.sql", "x MALO\nuno\nx MALO\ndos\ntres\n")
        for paso, texto in (("mueve una copia", "uno\nx MALO\ndos\ntres\nx MALO\n"),
                            ("cambia sus espacios", "uno\nx  MALO\ndos\ntres\nx\tMALO\n"),
                            ("quita una", "uno\ndos\ntres\nx\tMALO\n"),
                            ("la vuelve a poner en otra línea, dentro del cupo", "uno\ndos\nx MALO\ntres\nx\tMALO\n")):
            assert inicio(inst) == Permitir(), paso
            escribir(repo, "db/a.sql", texto)
            assert fin(inst) == Permitir(), paso
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\nx MALO\ntres\nx\tMALO\n")
        texto = motivo(fin(inst))
        assert texto.count("(T-40)") == 1 and "línea 1, «x MALO»: legado" in texto, texto


def test_al_terminar_el_turno_un_error_viejo_corregido_en_un_commit_hace_seguir_si_vuelve_con_foto_o_sin_ella():
    for con_foto in (True, False):
        with temporal() as base, fechas_fijas():
            repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\n")
            escribir(repo, "db/a.sql", "bien\nuno\nx MALO\n")
            git(repo, "commit", "-qam", "corrige uno")
            sucio = "dos\n" if con_foto else ""
            escribir(repo, "db/a.sql", "bien\nuno\nx MALO\n" + sucio)
            assert inicio(inst) == Permitir()
            escribir(repo, "db/a.sql", "bien\nuno\nx  MALO\n" + sucio)
            assert fin(inst) == Permitir(), ("el que sigue en HEAD no hace seguir", con_foto)
            escribir(repo, "db/a.sql", "bien\nuno\nx MALO\n" + sucio)
            assert inicio(inst) == Permitir()
            escribir(repo, "db/a.sql", "bien\nuno\nx MALO\n" + sucio + "x MALO\n")
            texto = motivo(fin(inst))
            assert texto.count("(T-40)") == 1 and "línea %d, «x MALO»: legado" % (5 if con_foto else 4) in texto, (con_foto, texto)


def stub_legado_forma_vieja(contador):
    return '''import types


def _con(ctx, id_, marca):
    return [{"id": id_, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": t.strip(), "mensaje": "legado"}
            for n, t in ctx["agregadas"] if marca in t]


REGLAS = (types.SimpleNamespace(id="T-40", sembrado="x MALO"), types.SimpleNamespace(id="T-41", sembrado="z OJO"))


def verificar(ctx):
    with open(%r, "a") as f:
        f.write("verificar\\n")
    return _con(ctx, "T-40", "MALO") + _con(ctx, "T-41", "OJO")
''' % str(contador)


def test_al_terminar_el_turno_en_la_forma_vieja_el_recuento_corre_el_modulo_una_vez_por_version_del_archivo():
    with temporal() as base, fechas_fijas():
        contador = Path(base) / "llamadas.txt"
        repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\nz OJO\n", stub_legado_forma_vieja(contador),
                                   (("T-40", "x MALO"), ("T-41", "z OJO")))
        escribir(repo, "db/a.sql", "x MALO\nuno\nx MALO\nz OJO\ndos\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x  MALO\nuno\nx MALO\nz  OJO\ndos\n")
        antes = len(contador.read_text(encoding="utf-8").splitlines())
        assert fin(inst) == Permitir(), "los dos confirmados solo cambiaron sus espacios"
        corridas = len(contador.read_text(encoding="utf-8").splitlines()) - antes
        assert corridas == 3, "una corrida y un recuento por versión, no %d" % corridas
        assert inicio(inst) == Permitir()
        agregar(a, "z OJO\n")
        antes = len(contador.read_text(encoding="utf-8").splitlines())
        texto = motivo(fin(inst))
        corridas = len(contador.read_text(encoding="utf-8").splitlines()) - antes
        assert corridas == 3, "una corrida y un recuento por versión, no %d" % corridas
        assert texto.count("(T-4") == 1 and nombra(texto, a) and "línea 6, «z OJO»: legado" in texto, texto


def test_continuado_deja_pasar_y_borra_la_foto():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst, continuado=True) == Permitir()
        assert not foto(inst).exists()
        assert fin(inst) == Permitir(), "sin foto no hay otra vuelta"


def test_los_archivos_revertidos_o_borrados_se_ignoran():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        u = escribir(repo, "db/u.sql", "suelto\n")
        assert inicio(inst) == Permitir()
        git(repo, "checkout", "--", "db/a.sql")
        b = repo / "db" / "b.sql"
        agregar(b, "x MALO BLOQ\n")
        b.unlink()
        u.unlink()
        assert fin(inst) == Permitir()
        assert not foto(inst).exists()


def test_un_archivo_de_capa_nuevo_sin_trackear_se_revisa():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        nuevo = escribir(repo, "db/carpeta/nueva/n.sql", "uno\nx MALO BLOQ\n")
        escribir(repo, "db/carpeta/nueva/notas.txt", "x MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, nuevo) and "línea 2" in texto and "notas.txt" not in texto, texto


def test_un_archivo_del_taller_en_la_raiz_de_la_instancia_se_revisa():
    with temporal() as base:
        repo, inst = escenario(base)
        viejo = escribir(inst, "taller/viejo.sql", "v MALO BLOQ\n")
        assert inicio(inst) == Permitir()
        assert fotografiados(inst) == [canonica(viejo)], fotografiados(inst)
        nuevo = escribir(inst, "taller/nuevo.sql", "n MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, nuevo) and not nombra(texto, viejo), texto


SIN_REVISAR = ("revisar-turno: hay cambios de este turno que quedaron sin revisar con las reglas de su capa. Díselo al usuario en una línea "
               "antes de terminar el turno:")
EDICION_DE = {"claude-code": "Edit o Write", "codex": "`apply_patch`", "pi": "`edit` o `write`"}


def reglas_rotas(texto, edicion="Edit o Write"):
    persona, agente, linea = texto.split("\n")
    assert persona == ("odd-ws: el agente quiso cerrar el turno, pero en él cambió el código de unas reglas y hay algunas que ya no corren. Lo corrige él ahora; si "
                       "necesita algo de ti, te lo pregunta."), texto
    assert agente == "Agente: corrígelo con %s, es tu única vuelta. %s" % (edicion, FRASE), texto
    return linea


NO_CORREN = "las reglas de la capa sql no corren: .claude/reglas/verificar_sql.py falló (%s"
MODULOS_ROTOS = ((STUB_EXPLOTA, "SystemExit: 7)"), ("import paquete_que_no_esta\n" + STUB, "ModuleNotFoundError: "),
                 (STUB + "<<<<<<< HEAD\nA = 1\n=======\nA = 2\n>>>>>>> otra\n", "SyntaxError: "))


def test_con_la_capa_rota_desde_antes_el_turno_cierra_sin_otra_vuelta_y_lo_anota_una_vez_hasta_que_se_dice():
    for modulo, error in MODULOS_ROTOS:
        with temporal() as base:
            repo, inst = escenario(base)
            chequeo = escribir(inst, convencion.chequeo("sql"), modulo)
            for vuelta in range(3):
                assert inicio(inst) == Permitir()
                agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
                agregar(repo / "db" / "b.sql", "x MALO BLOQ\n")
                chequeo.write_bytes(chequeo.read_bytes())
                assert fin(inst) == Permitir(), "el agente no lo puede arreglar: no le cuesta otra vuelta (%s)" % error
                assert not foto(inst).exists()
            [anotada] = fallas_anotadas(inst)
            assert [anotada[k] for k in ("hook", "evento", "tipo")] == ["revisar_turno", "FinTurno", "RuntimeError"], anotada
            assert anotada["mensaje"].startswith(NO_CORREN % error) and not nombra(anotada["mensaje"], repo), anotada
            assert inicio(inst, sesion="s2") == Permitir()
            agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
            assert fin(inst, sesion="s2") == Permitir() and len(fallas_anotadas(inst)) == 2, "otra sesión lo anota otra vez"
            assert R.fallas.para_la_persona(str(inst), True) == A_LA_PERSONA % "2 fallas"
            assert inicio(inst) == Permitir()
            agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
            assert fin(inst) == Permitir() and len(fallas_anotadas(inst)) == 3, "sigue sin revisarse en otro turno: se vuelve a decir"


def test_si_la_capa_se_rompe_en_el_turno_no_cierra_una_vez_en_cada_host():
    for host, (modulo, error) in zip(("claude-code", "codex", "pi"), MODULOS_ROTOS):
        with temporal() as base:
            repo, inst = escenario(base)
            empezar, terminar, continuacion = _turno_por_host(host, inst)
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            chequeo = escribir(inst, convencion.chequeo("sql"), modulo)
            a, b = repo / "db" / "a.sql", repo / "db" / "b.sql"
            for ruta in (a, b):
                agregar(ruta, "x MALO BLOQ\n")
            linea = reglas_rotas(_motivo_de_la_salida(host, R.correr(terminar, raiz=str(inst), plazo=60, host=host)), EDICION_DE[host])
            assert linea.startswith("- ") and NO_CORREN % error in linea, (host, linea)
            donde = linea.split(": las reglas")[0]
            assert nombra(donde, a) and nombra(donde, b) and nombra(donde, chequeo) == (modulo is not STUB_EXPLOTA), (host, linea)
            assert foto(inst).is_dir() and fallas_anotadas(inst) == [], "el agente lo está por arreglar: %s" % host
            assert R.correr(continuacion, raiz=str(inst), plazo=60, host=host) == SILENCIO, "una sola vuelta: %s" % host
            assert not foto(inst).exists(), host
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            agregar(a, "y MALO BLOQ\n")
            avisado = {"systemMessage": A_LA_PERSONA % "una falla"} if host == "claude-code" else {}
            assert dicho(R.correr(terminar, raiz=str(inst), plazo=60, host=host)) == avisado, "en el turno siguiente ya no cambió: %s" % host
            assert len(fallas_anotadas(inst)) == 1, host


def test_romper_la_capa_sin_tocar_un_archivo_suyo_tampoco_cierra_y_arreglarla_o_borrarla_si():
    with temporal() as base:
        repo, inst = escenario(base)
        for sesion, contenido, frena in (("s1", "def verificar(ctx:\n", True), ("s2", STUB, False), ("s3", None, False)):
            escribir(inst, convencion.chequeo("sql"), STUB + "# antes\n")
            assert inicio(inst, sesion=sesion) == Permitir()
            chequeo = escribir(inst, convencion.chequeo("sql"), contenido or "")
            if contenido is None:
                chequeo.unlink()
            decision = fin(inst, sesion=sesion)
            assert isinstance(decision, Seguir) == frena, (sesion, decision)
            if frena:
                linea = reglas_rotas(decision.motivo)
                assert nombra(linea, chequeo) and NO_CORREN % "SyntaxError: " in linea, linea


def test_una_foto_sin_la_huella_de_los_chequeos_de_la_version_anterior_no_cuesta_otra_vuelta():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        datos = manifiesto(inst)
        datos.pop("chequeos")
        (foto(inst) / "manifiesto.json").write_text(json.dumps(datos), encoding="utf-8")
        escribir(inst, convencion.chequeo("sql"), "def verificar(ctx:\n")
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir() and len(fallas_anotadas(inst)) == 1


def test_un_turno_con_un_bloqueo_en_una_capa_y_otra_que_se_rompio_dice_las_dos_cosas():
    with temporal() as base:
        app, web, inst = escenario_de_dos(base)
        escribir(inst, convencion.chequeo("js"), STUB + "# antes\n")
        assert inicio(inst) == Permitir()
        chequeo = escribir(inst, convencion.chequeo("js"), "import sys\nsys.exit(3)\n")
        agregar(app / "db" / "a.sql", "x MALO BLOQ\n")
        agregar(web / "src" / "a.js", "x MALO BLOQ\n")
        bloqueo, aparte = motivo(fin(inst)).split("\n\n")
        assert bloqueo.startswith(NO_CIERRA) and nombra(bloqueo, app / "db" / "a.sql"), bloqueo
        assert not nombra(bloqueo, web / "src" / "a.js"), bloqueo
        linea = reglas_rotas(aparte)
        assert nombra(linea, web / "src" / "a.js") and nombra(linea, chequeo), aparte
        assert linea.endswith(": las reglas de la capa js no corren: .claude/reglas/verificar_js.py falló (SystemExit: 3)"), aparte


def test_una_regla_que_revienta_no_calla_a_su_hermana_y_solo_frena_si_su_archivo_cambio_en_el_turno():
    modulo = STUB + ("def t_01(ctx):\n    raise RuntimeError('boom')\n"
                     "REGLAS = (types.SimpleNamespace(id='T-01', sembrado='x', verificar=t_01),)\n")
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        escribir(inst, convencion.chequeo("sql"), modulo)
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        linea = reglas_rotas(motivo(fin(inst)))
        dicho = ".claude/reglas/verificar_sql.py falló en la regla T-01 (RuntimeError: boom)"
        assert nombra(linea, repo / "db" / "a.sql") and linea.endswith(": " + dicho), linea
        assert fin(inst, continuado=True) == Permitir() and inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "y MALO BLOQ\n")
        assert fin(inst) == Permitir()
        assert [f["mensaje"] for f in fallas_anotadas(inst)] == [dicho]


def test_un_error_interno_deja_pasar():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        (foto(inst) / "manifiesto.json").write_text("{roto", encoding="utf-8")
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir()
        assert not foto(inst).exists(), "una foto ilegible se descarta para no frenar los turnos siguientes"
        original = R.config_loader.estado
        try:
            R.config_loader.estado = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
            assert inicio(inst) == Permitir() and fin(inst) == Permitir()
        finally:
            R.config_loader.estado = original
        assert not foto(inst).exists()
        for caso in ({}, [], "no es json", None, 5, b"\xff", {"hook_event_name": "Stop", "session_id": "s1"}):
            assert set(dicho(R.correr(caso, raiz=str(inst)))) <= {"systemMessage"}, caso


@contextlib.contextmanager
def registrado(repo, inst):
    registro = escribir(os.environ["HOME"], ".odd-ws/instancias.json", json.dumps({"version": 1, "repos": {str(repo): str(inst)}}))
    casa_de_pruebas.aceptar(inst)
    try:
        yield
    finally:
        registro.unlink()


def test_una_config_que_se_rompe_en_el_turno_se_dice_una_vez_al_cerrar_tambien_desde_un_repo_aparte():
    for host in ("claude-code", "codex", "pi"):
        for por_registro in (False, True):
            with temporal() as base:
                repo, inst = escenario(base)
                empezar, terminar, continuacion = _turno_por_host(host, repo if por_registro else inst)

                def correr(evento):
                    if not por_registro:
                        return R.correr(evento, raiz=str(inst), plazo=60, host=host)
                    with registrado(repo, inst):
                        return R.correr(evento, plazo=60, host=host)

                ruta = inst / "workspace.config.json"
                sana = ruta.read_bytes()
                assert correr(empezar) == SILENCIO and foto(inst).is_dir(), (host, por_registro)
                ruta.write_bytes(b"{rota")
                a = repo / "db" / "a.sql"
                agregar(a, "x MALO BLOQ\n")
                salida = correr(terminar)
                if host == "claude-code":
                    datos = dicho(salida)
                    assert datos.pop("systemMessage") == A_LA_PERSONA % "una falla", datos
                    salida = 0, json.dumps(datos), b""
                texto = _motivo_de_la_salida(host, salida)
                assert texto.startswith("odd-ws: la configuración de %s está rota (workspace.config.json no se puede leer" % inst), (host, texto)
                assert "díselo al usuario en el mensaje final de este turno" in texto, (host, texto)
                assert correr(continuacion) == SILENCIO and not foto(inst).exists(), "la segunda vez cierra: %s" % host
                ruta.write_bytes(sana)
                assert correr(empezar) == SILENCIO and correr(terminar) == SILENCIO, "lo de antes no es de este turno: %s" % host
                assert correr(empezar) == SILENCIO and foto(inst).is_dir(), (host, por_registro)
                ruta.write_bytes(b"{rota")
                otra_vez = dicho(correr(terminar))
                assert otra_vez == ({"systemMessage": A_LA_PERSONA % "una falla"} if host == "claude-code" else {}), "al agente, una vez por sesión: %s" % host
                assert not foto(inst).exists(), host


def test_si_el_agente_arregla_la_config_en_la_vuelta_ese_cierre_revisa_el_turno():
    with temporal() as base:
        repo, inst = escenario(base)
        ruta = inst / "workspace.config.json"
        sana = ruta.read_bytes()
        assert inicio(inst) == Permitir()
        ruta.write_bytes(b"{rota")
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        assert "está rota" in motivo(fin(inst))
        ruta.write_bytes(sana)
        assert nombra(motivo(fin(inst, continuado=True)), a)
        assert fin(inst, continuado=True) == Permitir() and not foto(inst).exists(), "y después cierra"


def test_una_config_rota_calla_al_cerrar_si_el_turno_empezo_asi_o_si_ya_se_dijo():
    verificar_capa = importlib.import_module("verificar_capa")
    with temporal() as base:
        repo, inst = escenario(base)
        ruta = inst / "workspace.config.json"
        sana = ruta.read_bytes()
        ruta.write_bytes(b"{rota")
        assert inicio(inst) == Permitir() and fin(inst) == Permitir(), "lo dijo el inicio de la sesión"
        ruta.write_bytes(sana)
        assert inicio(inst, sesion="s2") == Permitir()
        ruta.write_bytes(b"{rota")
        edicion = Herramienta(fase="post", tipo="edicion", rutas=(str(repo / "db" / "a.sql"),), sesion="s2", cwd=str(inst))
        assert "está rota" in verificar_capa.decidir(edicion, raiz=str(inst)).texto
        assert fin(inst, sesion="s2") == Permitir(), "ya lo dijo la edición"
        ruta.write_bytes(sana)
        assert inicio(inst, sesion="s3") == Permitir() and foto(inst, "s3").is_dir()
        ruta.write_text(json.dumps(dict(json.loads(sana), disabled_hooks=["revisar_turno"])), encoding="utf-8")
        assert fin(inst, sesion="s3") == Permitir(), "apagado en el turno, no está rota"


def test_si_no_puede_anotar_que_ya_dijo_que_la_config_esta_rota_igual_cierra_en_la_segunda():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(inst, convencion.PRIMER_TOQUE, "un archivo donde iba la carpeta de las marcas")
        assert inicio(inst) == Permitir()
        (inst / "workspace.config.json").write_bytes(b"{rota")
        assert "está rota" in motivo(fin(inst))
        assert fin(inst, continuado=True) == Permitir() and not foto(inst).exists()


def test_sin_instancia_o_sin_foto_deja_pasar():
    with temporal() as base:
        vacia = base / "vacia"
        vacia.mkdir()
        assert R.decidir(InicioTurno(sesion="s1", cwd=str(vacia))) == Permitir()
        assert R.decidir(FinTurno(sesion="s1", cwd=str(vacia))) == Permitir()
        assert list(vacia.iterdir()) == []
        repo, inst = escenario(base)
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir(), "sin la foto del inicio no hay revisión"
        assert not turnos(inst).exists()


def test_una_sesion_invalida_no_escribe_nada():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        for sesion in (None, "", "../s1", "a/b", "s 1", 7):
            assert inicio(inst, sesion=sesion) == Permitir(), sesion
            assert fin(inst, sesion=sesion) == Permitir(), sesion
        assert not (Path(inst) / convencion.ESTADO).exists()


def test_el_plazo_agotado_no_deja_una_foto_a_medias_y_la_revision_lo_respeta():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        assert inicio(inst, plazo=1e-9) == Permitir()
        restos = [n for n in os.listdir(turnos(inst)) if n.endswith(".tmp")] if turnos(inst).exists() else []
        assert not foto(inst).exists() and not restos, "sin tiempo no se escribe una foto incompleta"
    with temporal() as base:
        repo, inst = escenario(base, modulo=STUB_LENTO)
        antes = time.monotonic()
        assert inicio(inst) == Permitir()
        referencia = time.monotonic() - antes
        for nombre in ("a", "b"):
            agregar(repo / "db" / ("%s.sql" % nombre), "x MALO BLOQ\n")
        antes = time.monotonic()
        texto = motivo(fin(inst, plazo=2))
        duracion = time.monotonic() - antes
        margen = tope_con_carga(2, referencia)
        assert duracion < 2 + margen, "la revisión responde dentro del plazo: %.2f s, con un margen de %.2f s" % (duracion, margen)
        encabezado, linea = texto.split("\n")
        assert encabezado == SIN_REVISAR and nombra(linea, repo / "db" / "b.sql") and linea.endswith(": no alcanzó el tiempo"), texto
        assert fin(inst, plazo=2, continuado=True) == Permitir() and not foto(inst).exists()


def test_si_el_tiempo_no_alcanza_para_todos_los_archivos_el_turno_dice_cuantos_faltaron_y_nombra_los_primeros():
    with temporal() as base:
        repo, inst = escenario(base, {"db/%02d.sql" % n: "uno\n" for n in range(12)}, modulo=STUB_LENTO)
        assert inicio(inst) == Permitir()
        for n in range(12):
            agregar(repo / "db" / ("%02d.sql" % n), "x MALO BLOQ\n")
        original, cambios = R._cambiados, []

        def con_poco_tiempo(*args):
            encontrados, empezo = original(*args)
            cambios.extend(encontrados)
            return encontrados, empezo

        R._cambiados = con_poco_tiempo
        reloj, R.time.monotonic = R.time.monotonic, lambda: reloj() + (1000 if cambios else 0)
        try:
            texto = motivo(fin(inst, plazo=60))
        finally:
            R._cambiados, R.time.monotonic = original, reloj
        encabezado, linea = texto.split("\n")
        assert encabezado == SIN_REVISAR and linea.startswith("- 12 archivos (") and linea.endswith(" y 9 más): no alcanzó el tiempo"), texto
        assert [nombra(linea, repo / "db" / ("%02d.sql" % n)) for n in range(12)] == [True] * 3 + [False] * 9, texto
        [anotada] = fallas_anotadas(inst)
        assert (anotada["evento"], anotada["mensaje"]) == ("FinTurno", "12 archivos (db/00.sql, db/01.sql, db/02.sql y 9 más): no alcanzó el tiempo"), anotada


STUB_TODAS = '''import types
REGLAS = (types.SimpleNamespace(id="T-01", sembrado="x"),)
def verificar(ctx):
    return [{"id": "T-01", "modo": "bloqueo", "severidad": "ALTA", "linea": n, "fragmento": t.strip() or None, "mensaje": "nuevo: %s" % ctx["es_nuevo"]}
            for n, t in ctx["agregadas"]]
'''


@contextlib.contextmanager
def contextos_armados():
    verificar = R._verificar_capa()
    original, armados = verificar.armar_ctx, []

    def anotar(ruta, capa, origen, config, contra=None, previo=None):
        armados.append((ruta, capa, origen, config, contra, previo, original(ruta, capa, origen, config, contra, previo)))
        return armados[-1][-1]

    verificar.armar_ctx, tope, verificar.TOPE_DE_HALLAZGOS = anotar, verificar.TOPE_DE_HALLAZGOS, 1000
    try:
        yield armados
    finally:
        verificar.armar_ctx, verificar.TOPE_DE_HALLAZGOS = original, tope


def situaciones_del_turno(repo):
    escribir(repo, ".gitattributes", "db/mayus.sql diff=mayus\ndb/eol.sql text eol=lf\n")
    git(repo, "config", "diff.mayus.textconv", "tr a-z A-Z <")
    base = {"db/a.sql": "uno\ndos\ntres\n", "db/canción [1].sql": "uno\n", "db/crlf.sql": "uno\r\ndos\r\n", "db/sin salto.sql": "uno\ndos",
            "db/mayus.sql": "uno\n", "db/binario.sql": b"\x00uno\x00", "db/utf16.sql": "uno\n".encode("utf-16"), "db/bom.sql": "\ufeffuno\n",
            "db/quitado.sql": "uno\n", "db/borrado.sql": "uno\n", "db/choque.sql": "uno\n", "db/viejo.sql": "uno\ndos\ntres\n",
            "db/mover.sql": "cuatro\ncinco\nseis\n", "db/eol.sql": "uno\ndos\n", "db/a crlf.sql": "uno\ndos\n", "db/sucio.sql": "uno\ndos\n", "db/vuelve.sql": "uno\n"}
    for rel, texto in base.items():
        escribir(repo, rel, texto)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    git(repo, "checkout", "-q", "-b", "otra")
    escribir(repo, "db/choque.sql", "de la otra\n")
    git(repo, "commit", "-qam", "otra")
    git(repo, "checkout", "-q", "main")
    escribir(repo, "db/choque.sql", "de esta\n")
    git(repo, "commit", "-qam", "esta")


def ensuciar(repo):
    for rel, texto in (("db/a.sql", "uno\nDOS\ntres\n"), ("db/canción [1].sql", "uno\ndos\n"), ("db/crlf.sql", "uno\r\nDOS\r\n"),
                       ("db/sin salto.sql", "uno\ndos\ntres"), ("db/mayus.sql", "uno\ndos\n"), ("db/binario.sql", b"\x00dos\x00"),
                       ("db/utf16.sql", "uno\ndos\n".encode("utf-16")), ("db/bom.sql", "\ufeffuno\ndos\n"), ("db/eol.sql", "uno\r\ndos\r\ntres\r\n"),
                       ("db/a crlf.sql", "uno\r\ndos\r\n"), ("db/sucio.sql", "uno\nde antes\ndel turno\n")):
        escribir(repo, rel, texto)
    git(repo, "rm", "-q", "--cached", "--", "db/quitado.sql")
    (repo / "db" / "borrado.sql").unlink()
    git(repo, "mv", "db/viejo.sql", "db/renombrado.sql")
    agregar(repo / "db" / "renombrado.sql", "x\n")
    (repo / "db" / "mover.sql").rename(repo / "db" / "movido.sql")
    for rel in ("db/suelto.sql", "db/nueva/ñandú.sql", "db/agregado.sql", "db/anunciado.sql"):
        escribir(repo, rel, "uno\ndos\n")
    git(repo, "add", "--", "db/agregado.sql")
    git(repo, "add", "-N", "--", "db/anunciado.sql")
    git(repo, "add", "--", escribir(repo, "db/vuelve.sql", "uno\nsucio\n").relative_to(repo).as_posix())
    escribir(repo, "db/vuelve.sql", "uno\n")


def revisados(armados, repo):
    return {os.path.relpath(os.path.realpath(ruta), os.path.realpath(repo)).replace(os.sep, "/"): previo is not None
            for ruta, _, _, _, _, previo, _ in armados}


def test_con_un_diff_por_repo_cada_archivo_se_revisa_con_las_mismas_lineas_que_uno_por_uno():
    todos = {"db/a.sql", "db/canción [1].sql", "db/crlf.sql", "db/sin salto.sql", "db/mayus.sql", "db/binario.sql", "db/utf16.sql", "db/bom.sql",
             "db/quitado.sql", "db/renombrado.sql", "db/movido.sql", "db/suelto.sql", "db/nueva/ñandú.sql", "db/agregado.sql", "db/anunciado.sql",
             "db/vuelve.sql", "db/eol.sql", "db/a crlf.sql", "db/sucio.sql"}
    with temporal() as base:
        repo, inst = escenario(base, modulo=STUB_TODAS)
        calibrar(inst, "sql")
        situaciones_del_turno(repo)
        arbol = base / "equipo" / "arbol"
        git(repo, "worktree", "add", "-q", "--detach", str(arbol))
        for commitear in (False, True):
            for uno in (repo, arbol):
                git(uno, "reset", "-q", "--hard")
                git(uno, "clean", "-fdq")
                escribir(uno, "db/sucio.sql", "uno\nde antes\n")
            assert inicio(inst) == Permitir() and len(fotografiados(inst)) == 2
            if not commitear:
                try:
                    git(repo, "merge", "-q", "otra")
                except RuntimeError:
                    pass
                assert git(repo, "diff", "--name-only", "--diff-filter=U").split() == ["db/choque.sql"], "control: el merge quedó a medias"
            for uno in (repo, arbol):
                ensuciar(uno)
            if commitear:
                for uno in (repo, arbol):
                    git(uno, "add", "-A")
                    git(uno, "commit", "-qm", "durante el turno")
                    agregar(uno / "db" / "a.sql", "después\n")
                    agregar(uno / "db" / "suelto.sql", "después\n")
                    escribir(uno, "db/tarde.sql", "uno\n")
            with contextos_armados() as armados:
                en_lote = motivo(fin(inst))
            original, R._previos = R._previos, lambda _limite: lambda _cambio: None
            try:
                with contextos_armados() as sueltos:
                    uno_por_uno = motivo(fin(inst))
            finally:
                R._previos = original
            assert fin(inst, continuado=True) == Permitir()
            assert all(previo is None for *_, previo, _ in sueltos) and any(previo is not None for *_, previo, _ in armados)
            assert en_lote == uno_por_uno and en_lote.count("(T-01)") > 40, (commitear, en_lote, uno_por_uno)
            assert "del turno" in en_lote and "de antes" not in en_lote, "lo que ya estaba en la foto no cuenta: %s" % en_lote
            verificar = R._verificar_capa()
            for ruta, capa, origen, config, contra, previo, ctx in armados:
                assert dict(ctx, limite=None) == verificar.armar_ctx(ruta, capa, origen, config, contra), (commitear, ruta, previo, ctx)
            esperados = (todos - {"db/quitado.sql", "db/vuelve.sql"}) | {"db/tarde.sql"} if commitear else todos
            for uno in (repo, arbol):
                vistos = revisados([a for a in armados if nombra(a[0], uno)], uno)
                del_merge = {"db/choque.sql"} if uno == repo and not commitear else set()
                assert set(vistos) >= esperados | del_merge, (commitear, uno, (esperados | del_merge) - set(vistos))
                lentos = {rel for rel, en_lote in vistos.items() if not en_lote}
                assert lentos <= {"db/quitado.sql", "db/choque.sql", "db/vuelve.sql"}, (commitear, uno, lentos)


def test_con_el_repo_declarado_en_una_subcarpeta_el_diff_por_repo_da_las_mismas_lineas():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(repo / "db")}}}))
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "limpia\n")
        escribir(repo, "db/n.sql", "uno\n")
        escribir(repo, "afuera.sql", "uno\n")
        with contextos_armados() as armados:
            assert fin(inst) == Permitir()
        assert revisados(armados, repo) == {"db/a.sql": True, "db/n.sql": True}, armados
        assert [(ctx["relativa"], ctx["es_nuevo"], ctx["agregadas"]) for *_, ctx in armados] == [
            ("db/a.sql", False, [(3, "limpia")]), ("db/n.sql", True, [(1, "uno")])], armados


def test_el_turno_corre_los_mismos_git_con_un_archivo_que_con_muchos():
    cuentas = {}
    for cuantos in (1, 12):
        with temporal() as base:
            repo, inst = escenario(base, {"db/%s%02d.sql" % (que, n): "%s\n%d\n" % (que, n) for que in ("m", "r", "c") for n in range(cuantos)})
            assert inicio(inst) == Permitir()
            for n in range(cuantos):
                escribir(repo, "db/hecho%02d.sql" % n, "c\n%d\n" % n)
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "durante el turno")
            for n in range(cuantos):
                agregar(repo / "db" / ("m%02d.sql" % n), "limpia\n")
                git(repo, "mv", "db/r%02d.sql" % n, "db/s%02d.sql" % n)
                escribir(repo, "db/nuevo%02d.sql" % n, "uno\n")
            original, corridos = subprocess.run, []

            def contar(args, *a, **k):
                corridos.append(args)
                return original(args, *a, **k)

            subprocess.run = contar
            try:
                with contextos_armados() as armados:
                    assert fin(inst) == Permitir()
            finally:
                subprocess.run = original
            assert len(armados) == 4 * cuantos, [a[0] for a in armados]
            cuentas[cuantos] = len(corridos)
    assert cuentas[1] == cuentas[12], "el costo en procesos no crece con los archivos: %s" % cuentas


def test_si_el_diff_del_repo_no_sale_cada_archivo_se_revisa_por_su_cuenta():
    with temporal() as base:
        repo, inst = escenario(base)
        verificar = R._verificar_capa()
        original = verificar.diffs_por_archivo
        verificar.diffs_por_archivo = lambda *_args, **_kwargs: None
        try:
            assert inicio(inst) == Permitir()
            agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
            nuevo = escribir(repo, "db/n.sql", "y MALO BLOQ\n")
            texto = motivo(fin(inst))
        finally:
            verificar.diffs_por_archivo = original
        assert nombra(texto, repo / "db" / "a.sql") and "línea 3" in texto and nombra(texto, nuevo) and "sin revisar" not in texto, texto


def test_una_foto_vieja_de_otra_sesion_se_poda():
    with temporal() as base:
        repo, inst = escenario(base)
        viejo, reciente = turnos(inst) / "vieja", turnos(inst) / "reciente"
        for carpeta in (viejo, reciente):
            carpeta.mkdir(parents=True)
        hace = time.time() - 8 * 86400
        os.utime(viejo, (hace, hace))
        assert inicio(inst) == Permitir()
        assert sorted(os.listdir(turnos(inst))) == ["reciente", "s1"], os.listdir(turnos(inst))


def test_la_foto_y_la_revision_no_tocan_el_indice():
    with temporal() as base:
        repo, inst = escenario(base)
        b = repo / "db" / "b.sql"
        hace = time.time() + 5
        os.utime(b, (hace, hace))
        indice = repo / ".git" / "index"
        antes = indice.read_bytes()
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert isinstance(fin(inst), Seguir)
        assert indice.read_bytes() == antes, "git status corre sin locks opcionales y no refresca el índice"


def test_emite_seguir_en_el_fin_de_turno_y_nada_mas():
    assert R.EMITE == {FIN_TURNO: (Seguir,)}
    arbol = ast.parse(_RUTA.read_text(encoding="utf-8"))
    construidas = {nodo.func.id for nodo in ast.walk(arbol) if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)
                   and nodo.func.id in ("Bloquear", "Preguntar", "Contexto", "Seguir")}
    assert construidas == {"Seguir"}, construidas


def _pi(tipo, inst, odd_ws=None):
    datos = {"type": tipo, "ctx": {"cwd": str(inst), "sessionId": "s1", "hasUI": False, "mode": "print"}}
    return datos if odd_ws is None else dict(datos, oddWs=odd_ws)


def _turno_por_host(host, inst):
    if host == "pi":
        return (_pi("before_agent_start", inst),
                _pi("agent_before_settle", inst, {"child": False, "lastAssistantMessage": "Listo.", "continued": False}),
                _pi("agent_before_settle", inst, {"child": False, "lastAssistantMessage": "Corregido.", "continued": True}))
    comun_ = {"session_id": "s1", "cwd": str(inst)}
    if host == "codex":
        comun_["turn_id"] = "t1"
    return (dict(comun_, hook_event_name="UserPromptSubmit", prompt="hola", prompt_id="p1"),
            dict(comun_, hook_event_name="Stop", stop_hook_active=False, last_assistant_message="Listo."),
            dict(comun_, hook_event_name="Stop", stop_hook_active=True, last_assistant_message="Corregido."))


def _motivo_de_la_salida(host, salida):
    codigo, texto, error = salida
    assert (codigo, error) == (0, b""), salida
    datos = json.loads(texto)
    if host == "pi":
        assert set(datos) == {"accion", "texto"} and datos["accion"] == "seguir", datos
        return datos["texto"]
    assert set(datos) == {"decision", "reason"} and datos["decision"] == "block", datos
    return datos["reason"]


def test_de_punta_a_punta_cada_host_saca_la_foto_al_empezar_y_hace_seguir_una_vez_al_terminar():
    for host, edicion in (("claude-code", "Edit o Write"), ("codex", "apply_patch"), ("pi", "`edit` o `write`")):
        with temporal() as base:
            repo, inst = escenario(base)
            empezar, terminar, continuacion = _turno_por_host(host, inst)
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            assert foto(inst).is_dir(), host
            a = repo / "db" / "a.sql"
            agregar(a, "x MALO BLOQ\n")
            texto = _motivo_de_la_salida(host, R.correr(terminar, raiz=str(inst), plazo=60, host=host))
            assert nombra(texto, a) and FRASE in texto and edicion in texto, (host, texto)
            assert foto(inst).is_dir(), host
            assert R.correr(continuacion, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            assert not foto(inst).exists(), "la continuación no revisa de nuevo y borra la foto: %s" % host


def test_de_punta_a_punta_un_subagente_no_saca_foto_y_su_cierre_no_toca_la_del_principal():
    with temporal() as base:
        repo, inst = escenario(base)
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        subagente = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "turn_id": "t2", "cwd": str(inst), "prompt": "x",
                     "agent_id": "a1", "agent_type": "explorer"}
        assert R.correr(subagente, raiz=str(inst), plazo=60, host="codex") == SILENCIO
        assert not turnos(inst).exists(), "en Codex, UserPromptSubmit de un subagente no saca foto"
        hijo = _pi("before_agent_start", inst, {"agent": "writer-sql", "agentId": "hija"})
        assert R.correr(hijo, raiz=str(inst), plazo=60, host="pi") == SILENCIO
        assert not turnos(inst).exists(), "un hijo de gentle-shell no saca foto aunque lo mandaran"
        assert R.correr(_turno_por_host("pi", inst)[0], raiz=str(inst), plazo=60, host="pi") == SILENCIO
        assert foto(inst).is_dir()
        agregar(repo / "db" / "b.sql", "y MALO BLOQ\n")
        cierres = (("pi", _pi("agent_before_settle", inst, {"agent": "writer-sql", "agentId": "hija", "lastAssistantMessage": "x",
                                                            "continued": False})),
                   ("claude-code", {"hook_event_name": "SubagentStop", "session_id": "s1", "cwd": str(inst), "agent_type": "writer-sql",
                                    "agent_id": "a1", "stop_hook_active": False}),
                   ("codex", {"hook_event_name": "SubagentStop", "session_id": "s1", "turn_id": "t1", "cwd": str(inst),
                              "agent_type": "writer-sql", "agent_id": "a1", "stop_hook_active": False}))
        for host, cierre in cierres:
            assert R.correr(cierre, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            assert foto(inst).is_dir(), "el cierre de un writer es de writer_stop: %s" % host


def apagar(inst, valor):
    ruta = Path(inst) / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["disabled_hooks"] = valor
    ruta.write_text(json.dumps(config), encoding="utf-8")


def test_apagado_en_disabled_hooks_no_saca_foto_ni_hace_seguir_en_los_tres_hosts():
    for host in ("claude-code", "codex", "pi"):
        with temporal() as base:
            repo, inst = escenario(base)
            apagar(inst, ["revisar_turno"])
            empezar, terminar, _ = _turno_por_host(host, inst)
            escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            assert not turnos(inst).exists(), "apagado no escribe la carpeta de la foto: %s" % host
            agregar(repo / "db" / "b.sql", "x MALO BLOQ\n")
            assert R.correr(terminar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            assert not turnos(inst).exists(), host
            apagar(inst, ["verificar_capa", "guard_comandos", "writer_guard", "writer_stop"])
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO and foto(inst).is_dir(), "control: %s" % host
            agregar(repo / "db" / "a.sql", "y MALO BLOQ\n")
            texto = _motivo_de_la_salida(host, R.correr(terminar, raiz=str(inst), plazo=60, host=host))
            assert nombra(texto, repo / "db" / "a.sql"), (host, texto)


def test_disabled_hooks_invalido_no_apaga_revisar_turno():
    for valor in ("revisar_turno", ["revisar-turno"], [None], ["revisar_turno", "revisar_turno"], {"revisar_turno": True}):
        with temporal() as base:
            repo, inst = escenario(base)
            apagar(inst, valor)
            assert inicio(inst) == Permitir() and foto(inst).is_dir(), valor
            agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
            assert nombra(motivo(fin(inst)), repo / "db" / "a.sql"), valor


def test_lo_que_imprime_una_regla_no_calla_el_cierre_del_turno():
    ruidoso = STUB.replace("def verificar(ctx):\n", "import os\nprint('al cargarse')\nos.system('echo desde la shell')\ndef verificar(ctx):\n    print('al correr')\n")
    for host in ("claude-code", "codex", "pi"):
        dichos = []
        for modulo in (STUB, ruidoso):
            with temporal() as base:
                repo, inst = escenario(base, modulo=modulo)
                calibrar(inst, "sql")
                casa_de_pruebas.aceptar(inst)
                empezar, terminar, _ = _turno_por_host(host, inst)
                salidas = []
                for e in (empezar, terminar):
                    r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO), "--host", host], input=json.dumps(e).encode("utf-8"), capture_output=True,
                                       env={**_entorno(), "HOME": os.environ["HOME"], "USERPROFILE": os.environ["USERPROFILE"], "CLAUDE_PROJECT_DIR": str(inst)}, cwd=str(inst),
                                       timeout=ESPERA_DEL_PROCESO)
                    salidas.append((r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")))
                    agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
                dichos.append(json.dumps(salidas[1]).replace(json.dumps(str(base))[1:-1].replace("\\", "\\\\"), "<base>"))
                assert "a.sql" in salidas[1][1] + salidas[1][2] and (not salidas[1][1] or json.loads(salidas[1][1])), (host, salidas)
        assert len(dichos[0]) == len(dichos[1]), (host, dichos)


def test_un_nombre_que_no_es_utf8_no_deja_el_turno_sin_revisar():
    if sys.platform == "darwin":
        return
    with temporal() as base:
        repo, inst = escenario(base)
        raro, absoluta = "informe_a\udcf1o.sql", R._absoluta
        with open(os.path.join(str(repo), "db", raro), "wb") as archivo:
            archivo.write(b"x\n")
        if os.name == "nt":
            R._absoluta = lambda arriba, relativa: os.path.join(arriba, "db", raro) if b"informe_a" in relativa else absoluta(arriba, relativa)
        try:
            assert inicio(inst) == Permitir() and foto(inst).is_dir()
            for nombre in ("a.sql", raro):
                agregar(os.path.join(str(repo), "db", nombre), "x MALO BLOQ\n")
            dicho = motivo(fin(inst))
            assert nombra(dicho, repo / "db" / "a.sql") and "informe_a" in dicho, dicho.encode("utf-8", "backslashreplace")
        finally:
            R._absoluta = absoluta


def test_main_lee_stdin_y_falla_abierto():
    with temporal() as base:
        env = _entorno()
        for entrada in (b"\xff\xfe basura", b"", b"{}"):
            r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO)], input=entrada, capture_output=True, env=env,
                               cwd=str(base), timeout=ESPERA_DEL_PROCESO)
            assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), (entrada, r)


def test_una_falla_que_se_traga_correr_queda_anotada_sin_el_payload():
    with temporal() as base:
        inst = escribir(base / "inst", "workspace.config.json", "{}").parent
        original = R.decidir

        def falla(*_args, **_kwargs):
            raise RuntimeError("se rompió")

        R.decidir = falla
        try:
            e = {"hook_event_name": "Stop", "session_id": "s1", "cwd": str(inst), "last_assistant_message": "mensaje-secreto"}
            assert dicho(R.correr(e, raiz=str(inst))) == {"systemMessage": A_LA_PERSONA % "una falla"}
        finally:
            R.decidir = original
        crudo = (inst / convencion.ESTADO / "fallas-de-hooks.jsonl").read_bytes()
        assert b"mensaje-secreto" not in crudo, crudo
        [anotada] = map(json.loads, crudo.splitlines())
        assert [anotada[k] for k in ("hook", "evento", "tipo", "mensaje")] == ["revisar_turno", "Stop", "RuntimeError", "se rompió"]


A_LA_PERSONA = ("odd-ws, que revisa lo que hace el agente, tuvo %s: puede que algo quedara sin revisar, así que mira tú los últimos "
                "cambios. El detalle sale en /odd-ws:doctor, en el ítem hooks-fallas.")


@contextlib.contextmanager
def con_entorno(**valores):
    previos = {clave: os.environ.get(clave) for clave in valores}
    os.environ.update(valores)
    try:
        yield
    finally:
        for clave, valor in previos.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def anotar_falla(inst, mensaje, sesion="s1"):
    payload = {"hook_event_name": "PostToolUse", "session_id": sesion}
    R.fallas.anotar("verificar_capa", payload, RuntimeError(mensaje), str(inst))


def con_sesion(evento, sesion, **extra):
    return dict(evento, session_id=sesion, **extra)


def dicho(salida):
    codigo, texto, error = salida
    assert (codigo, error) == (0, b""), salida
    return json.loads(texto or "{}")


def test_la_persona_se_entera_de_una_falla_al_enviar_un_mensaje_y_al_cerrar_el_turno():
    with temporal() as base:
        repo, inst = escenario(base)
        empezar, terminar, continuacion = _turno_por_host("claude-code", inst)
        anotar_falla(inst, "una")
        assert dicho(R.correr(empezar, raiz=str(inst), plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}
        assert foto(inst).is_dir(), "el turno empieza igual"
        anotar_falla(inst, "dos")
        anotar_falla(inst, "tres")
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        cierre = dicho(R.correr(terminar, raiz=str(inst), plazo=60))
        assert cierre.pop("systemMessage") == A_LA_PERSONA % "2 fallas" and cierre["decision"] == "block" and nombra(cierre["reason"], a), cierre
        assert R.correr(continuacion, raiz=str(inst), plazo=60) == SILENCIO, "cada falla se dice una vez"


def test_un_turno_sano_no_le_avisa_nada_a_la_persona_ni_escribe_lo_del_aviso():
    with temporal() as base:
        _repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        assert R.correr(empezar, raiz=str(inst), plazo=60) == SILENCIO and R.correr(terminar, raiz=str(inst), plazo=60) == SILENCIO
        assert not (inst / convencion.FALLAS_DE_HOOKS).exists() and not (inst / convencion.FALLAS_VISTAS).exists()


def test_una_falla_llega_a_la_primera_sesion_donde_escriba_la_persona_y_ni_un_subagente_ni_una_p_la_gastan():
    with temporal() as base:
        _repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        anotar_falla(inst, "de otra sesión", "s9")
        for evento in (empezar, terminar):
            assert R.correr(dict(evento, agent_id="a1", agent_type="writer-sql"), raiz=str(inst), plazo=60) == SILENCIO
        aviso = {"systemMessage": A_LA_PERSONA % "una falla"}
        with con_entorno(CLAUDE_CODE_ENTRYPOINT="sdk-cli"):
            assert dicho(R.correr(con_sesion(empezar, "s2"), raiz=str(inst), plazo=60)) == aviso, "una sesión -p lo muestra y no lo gasta"
        with con_entorno(CLAUDE_CODE_ENTRYPOINT="cli"):
            assert dicho(R.correr(con_sesion(empezar, "s3"), raiz=str(inst), plazo=60)) == aviso
            assert R.correr(con_sesion(empezar, "s9"), raiz=str(inst), plazo=60) == SILENCIO, "una vez en total, no por sesión"


def test_codex_y_gentle_shell_no_llevan_el_aviso_a_la_persona():
    for host in ("codex", "pi"):
        with temporal() as base:
            repo, inst = escenario(base)
            empezar, terminar, _ = _turno_por_host(host, inst)
            anotar_falla(inst, "una")
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
            _motivo_de_la_salida(host, R.correr(terminar, raiz=str(inst), plazo=60, host=host))
            assert R.fallas.aviso_de_inicio(str(inst), "s1") is not None, "sigue pendiente para su aviso de inicio: %s" % host


def test_el_aviso_a_la_persona_sale_aunque_revisar_turno_este_apagado_o_reviente():
    with temporal() as base:
        _repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        apagar(inst, ["revisar_turno"])
        anotar_falla(inst, "una")
        assert dicho(R.correr(empezar, raiz=str(inst), plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}
        original, R.decidir = R.decidir, lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("se rompió"))
        try:
            assert dicho(R.correr(terminar, raiz=str(inst), plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}, "dice la suya misma"
        finally:
            R.decidir = original


def test_si_el_aviso_a_la_persona_falla_el_cierre_del_turno_sale_igual_y_queda_anotado():
    with temporal() as base:
        repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        assert R.correr(empezar, raiz=str(inst), plazo=60) == SILENCIO
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        original, R.fallas.para_la_persona = R.fallas.para_la_persona, lambda *_a: (_ for _ in ()).throw(RuntimeError("sin aviso"))
        try:
            assert nombra(_motivo_de_la_salida("claude-code", R.correr(terminar, raiz=str(inst), plazo=60)), a)
        finally:
            R.fallas.para_la_persona = original
        assert [f["mensaje"] for f in fallas_anotadas(inst)] == ["sin aviso"]


@contextlib.contextmanager
def sin_python_un_rato(base, carpeta):
    casa = Path(base) / "casa-sin-python"
    escribir(casa, ".odd-ws/sin-python", "%d\t%s\n" % (time.time() - 60, carpeta))
    with con_entorno(HOME=str(casa), USERPROFILE=str(casa), CLAUDE_CODE_ENTRYPOINT="cli"):
        yield


def test_al_volver_python_el_primer_mensaje_de_la_persona_dice_lo_que_quedo_sin_revisar_y_sale_antes_que_las_fallas():
    with temporal() as base:
        repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        git(repo, "commit", "-q", "--allow-empty", "-m", "el de la caída")
        agregar(repo / "README.md", "sin revisar\n")
        with sin_python_un_rato(base, repo):
            for salida in (R.correr(empezar, raiz=str(inst), plazo=60, host="codex"),
                           R.correr(dict(empezar, agent_id="a1", agent_type="writer-sql"), raiz=str(inst), plazo=60)):
                assert salida == SILENCIO, salida
            with con_entorno(CLAUDE_CODE_ENTRYPOINT="sdk-cli"):
                de_una_p = dicho(R.correr(empezar, raiz=str(inst), plazo=60))["systemMessage"]
            anotar_falla(inst, "una")
            suyo, falla = dicho(R.correr(empezar, raiz=str(inst), plazo=1e-9))["systemMessage"].split("\n\n")
            assert suyo == de_una_p, "una sesión -p lo muestra y no lo gasta, y sale aunque el turno haya gastado su plazo"
            assert "«el de la caída»" in suyo and "README.md" in suyo and suyo.startswith("odd-ws estuvo sin correr"), suyo
            assert falla == A_LA_PERSONA % "una falla", falla
            assert R.correr(terminar, raiz=str(inst), plazo=60) == SILENCIO, "una sola vez"


def test_si_el_aviso_de_lo_que_quedo_sin_revisar_falla_la_persona_se_entera_en_ese_mensaje_y_con_la_config_rota_espera():
    with temporal() as base:
        repo, inst = escenario(base)
        empezar, _, _ = _turno_por_host("claude-code", inst)
        git(repo, "commit", "-q", "--allow-empty", "-m", "el de la caída")
        with sin_python_un_rato(base, repo):
            original, R.sin_python.aviso = R.sin_python.aviso, lambda *_a: (_ for _ in ()).throw(RuntimeError("sin aviso"))
            try:
                assert dicho(R.correr(empezar, raiz=str(inst), plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}
            finally:
                R.sin_python.aviso = original
            assert [f["mensaje"] for f in fallas_anotadas(inst)] == ["sin aviso"]
            sana = (inst / "workspace.config.json").read_bytes()
            (inst / "workspace.config.json").write_bytes(b"{rota")
            assert dicho(R.correr(empezar, raiz=str(inst), plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}
            (inst / "workspace.config.json").write_bytes(sana)
            assert "«el de la caída»" in dicho(R.correr(empezar, raiz=str(inst), plazo=60))["systemMessage"], "al arreglarla, lo dice"


def test_la_persona_se_entera_de_una_config_rota_en_su_siguiente_mensaje_tambien_desde_un_repo_aparte():
    for por_registro in (False, True):
        with temporal() as base:
            repo, inst = escenario(base)
            empezar, terminar, _ = _turno_por_host("claude-code", repo if por_registro else inst)
            (inst / "workspace.config.json").write_bytes(b"{rota")
            with registrado(repo, inst) if por_registro else contextlib.nullcontext():
                raiz = None if por_registro else str(inst)
                aviso = {"systemMessage": A_LA_PERSONA % "una falla"}
                assert dicho(R.correr(empezar, raiz=raiz, plazo=60)) == aviso, por_registro
                assert R.correr(terminar, raiz=raiz, plazo=60) == SILENCIO, "una vez por turno"
                assert dicho(R.correr(empezar, raiz=raiz, plazo=60)) == aviso, "sigue rota: el mensaje siguiente lo vuelve a decir"
                assert dicho(R.correr(con_sesion(empezar, "s2"), raiz=raiz, plazo=60)) == aviso, "la sesión siguiente también"
            assert [f["sesion"] for f in fallas_anotadas(inst)] == ["s1", "s1", "s2"], fallas_anotadas(inst)
            assert "workspace.config.json" in fallas_anotadas(inst)[0]["mensaje"], fallas_anotadas(inst)


def test_un_repo_de_una_instancia_que_no_lo_reclama_porque_le_falta_otro_no_se_revisa_pero_la_persona_se_entera():
    with temporal() as base:
        app, web, inst = escenario_de_dos(base)
        repos = {"app": {"path": str(Path(base) / "se-movio")}, "web": {"path": str(web)}}
        (inst / "workspace.local.json").write_text(json.dumps({"repos": repos}), encoding="utf-8")
        with registrado(app, inst):
            empezar, _, _ = _turno_por_host("claude-code", app)
            assert dicho(R.correr(empezar, plazo=60)) == {"systemMessage": A_LA_PERSONA % "una falla"}
        [anotada] = fallas_anotadas(inst)
        assert "se-movio" in anotada["mensaje"] and not turnos(inst).exists(), anotada


PLANTILLA = (AQUI.parent / "plantillas" / "reglas" / "verificar.py").read_text(encoding="utf-8")


@contextlib.contextmanager
def git_roto(orden, donde):
    cierre = R._cierre()
    original = cierre._git

    def falso(cwd, *args, **kwargs):
        if orden in args and canonica(cwd) == canonica(donde):
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: algo se rompi\xc3\xb3\n")
        return original(cwd, *args, **kwargs)

    cierre._git = falso
    try:
        yield
    finally:
        cierre._git = original


def test_lo_que_git_no_deja_mirar_queda_anotado_una_vez_y_lo_demas_se_revisa_igual():
    for orden in ("status", "merge-base", "diff"):
        with temporal() as base:
            app, web, inst = escenario_de_dos(base)
            escribir(inst, convencion.chequeo("js"), STUB)
            calibrar(inst, "js")
            assert inicio(inst) == Permitir()
            escribir(app, "db/a.sql", "x MALO BLOQ\n")
            git(app, "commit", "-aqm", "malo")
            escribir(web, "src/a.js", "x MALO BLOQ\n")
            with git_roto(orden, app):
                texto = motivo(fin(inst))
                assert nombra(texto, web / "src" / "a.js") and not nombra(texto, app / "db" / "a.sql"), (orden, texto)
                assert inicio(inst) == Permitir() and fin(inst, continuado=True) == Permitir()
            [anotada] = fallas_anotadas(inst)
            assert anotada["mensaje"] == "git falló en %s y lo que cambió ahí quedó sin revisar: fatal: algo se rompió" % app, (orden, anotada)
            assert (anotada["hook"], anotada["evento"], anotada["sesion"]) == ("revisar_turno", "FinTurno", "s1"), anotada


def test_si_git_vuelve_a_fallar_en_un_turno_posterior_la_persona_se_entera_otra_vez():
    with temporal() as base:
        repo, inst = escenario(base)
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        aviso = {"systemMessage": A_LA_PERSONA % "una falla"}
        for falla in (True, False, True):
            assert R.correr(empezar, raiz=str(inst), plazo=60) == SILENCIO
            with git_roto("status", repo) if falla else contextlib.nullcontext():
                assert dicho(R.correr(terminar, raiz=str(inst), plazo=60)) == (aviso if falla else {}), falla


def test_con_muchas_carpetas_la_que_git_no_deja_mirar_tambien_queda_anotada():
    with temporal() as base:
        _app, _web, inst = escenario_de_dos(base)
        repos = {}
        for nombre in ("app", "web", "tres", "cuatro", "cinco"):
            carpeta = Path(base) / "muchas" / nombre
            escribir(carpeta, "db/a.sql", "uno\n")
            for orden in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
                git(carpeta, *orden)
            repos[nombre] = {"path": str(carpeta)}
        config = json.loads((inst / "workspace.config.json").read_text(encoding="utf-8"))
        config["repos"] = {nombre: {} for nombre in repos}
        config["layers"]["sql"]["repos"] = list(repos)
        escribir(inst, "workspace.config.json", json.dumps(config))
        escribir(inst, "workspace.local.json", json.dumps({"repos": repos}))
        with git_roto("status", Path(base) / "muchas" / "cuatro"):
            assert inicio(inst) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert anotada["mensaje"].startswith("git falló en %s y " % (Path(base) / "muchas" / "cuatro")), anotada


def test_una_subcarpeta_de_un_repo_que_git_no_lee_queda_anotada_y_una_carpeta_sin_git_no():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(repo / "db")}}}))
        with git_roto("rev-parse", repo / "db"):
            assert inicio(inst) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert anotada["mensaje"].startswith("git falló en %s y lo que cambió ahí quedó sin revisar: " % (repo / "db")), anotada
    with temporal() as base:
        repo, inst = escenario(base)
        suelta = Path(base) / "suelta"
        suelta.mkdir()
        escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(suelta)}}}))
        assert inicio(inst) == Permitir() and fallas_anotadas(inst) == [], fallas_anotadas(inst)


def test_un_archivo_cuya_foto_no_se_puede_leer_al_cerrar_queda_anotado():
    with temporal() as base:
        repo, inst = escenario(base)
        a, b = repo / "db" / "a.sql", repo / "db" / "b.sql"
        agregar(a, "sucio\n")
        assert inicio(inst) == Permitir()
        for archivo in (a, b):
            agregar(archivo, "x MALO BLOQ\n")
        original, R._leer = R._leer, lambda ruta: None if str(ruta).endswith(".foto") else original(ruta)
        try:
            texto = motivo(fin(inst))
        finally:
            R._leer = original
        assert nombra(texto, b) and not nombra(texto, a), texto
        [anotada] = fallas_anotadas(inst)
        assert anotada["mensaje"].startswith("no se pudo leer la foto de ") and anotada["mensaje"].endswith(
            "a.sql: lo que cambió ahí quedó sin revisar"), anotada


def test_un_diff_que_no_se_arma_no_se_confunde_con_una_regla_que_el_turno_rompio():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        escribir(inst, convencion.chequeo("sql"), STUB + "\n")
        verificar = R._verificar_capa()
        original, verificar.TOPE_BYTES = verificar.TOPE_BYTES, 20
        try:
            escribir(repo, "db/grande.sql", "x MALO BLOQ y sigue y sigue\n")
            assert fin(inst) == Permitir()
        finally:
            verificar.TOPE_BYTES = original
        [anotada] = fallas_anotadas(inst)
        assert anotada["mensaje"].startswith("db/grande.sql: no se pudo armar su diff"), anotada


def test_un_registro_de_paquetes_que_no_se_lee_queda_anotado_aunque_la_capa_no_tenga_reglas_propias():
    with temporal() as base:
        repo, inst = escenario(base, modulo=PLANTILLA)
        escribir(inst, ".claude/reglas/paquetes.json", "{roto")
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert anotada["mensaje"].startswith("no corren las reglas de los paquetes: .claude/reglas/paquetes.json "), anotada


def test_una_regla_que_frenaba_y_solo_avisa_porque_su_calibracion_no_se_lee_queda_anotada_al_cerrar():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        escribir(inst, convencion.CALIBRACION, "{rota")
        assert fin(inst) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert convencion.CALIBRACION in anotada["mensaje"], anotada


@contextlib.contextmanager
def gits_contados(anotar=lambda cwd, args: canonica(cwd)):
    cierre = R._cierre()
    original = cierre._git
    anotados = []

    def contar(cwd, *args, **kwargs):
        anotados.append(anotar(cwd, args))
        return original(cwd, *args, **kwargs)

    cierre._git = contar
    try:
        yield anotados
    finally:
        cierre._git = original


def escenario_de_dos(base):
    app, web = Path(base) / "equipo" / "app", Path(base) / "equipo" / "web"
    for repo, rel in ((app, "db/a.sql"), (web, "src/a.js")):
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
        escribir(repo, rel, "uno\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
    inst = Path(base) / "inst"
    config = {"schema_version": 1, "repos": {"app": {}, "web": {}},
              "layers": {"sql": {"extensions": [".sql"], "repos": ["app"]}, "js": {"extensions": [".js"], "repos": ["web"]}}}
    escribir(inst, "workspace.config.json", json.dumps(config))
    escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(app)}, "web": {"path": str(web)}}}))
    escribir(inst, ".gitignore", "workspace.local.json\n.claude/estado/\n")
    escribir(inst, convencion.chequeo("sql"), STUB)
    escribir(inst, convencion.chequeo("js"), PLANTILLA)
    calibrar(inst, "sql")
    git(inst, "init", "-q")
    git(inst, "add", "-A")
    git(inst, "commit", "-q", "-m", "instancia")
    return app, web, inst


def test_sin_reglas_ni_paquetes_el_turno_vuelve_sin_mirar_los_repos():
    with temporal() as base:
        repo, inst = escenario(base, modulo=PLANTILLA)
        a = escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        escribir(inst, "taller/t.sql", "taller\n")
        empezar, terminar, _ = _turno_por_host("claude-code", inst)
        with gits_contados() as carpetas:
            assert inicio(inst) == Permitir()
            assert not turnos(inst).exists(), "sin reglas no hay foto"
            agregar(a, "x MALO BLOQ\n")
            assert fin(inst) == Permitir()
            assert R.correr(empezar, raiz=str(inst), plazo=60) == SILENCIO
            assert R.correr(terminar, raiz=str(inst), plazo=60) == SILENCIO
        assert carpetas == [], "sin reglas ni paquetes no corre ningún git: %r" % carpetas
        assert not turnos(inst).exists()


def test_con_reglas_en_una_sola_capa_el_turno_mira_solo_los_repos_de_esa_capa():
    with temporal() as base:
        app, web, inst = escenario_de_dos(base)
        js = escribir(web, "src/a.js", "uno\nsucio\n")
        with gits_contados() as carpetas:
            assert inicio(inst) == Permitir()
        assert carpetas and set(carpetas) == {canonica(app)}, carpetas
        assert fotografiados(inst) == [], fotografiados(inst)
        a = app / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        agregar(js, "x MALO BLOQ\n")
        with gits_contados() as carpetas:
            texto = motivo(fin(inst))
        assert carpetas and set(carpetas) == {canonica(app)}, carpetas
        assert nombra(texto, a) and not nombra(texto, js), texto


def test_sin_reglas_al_terminar_borra_la_foto_del_inicio_sin_mirar_los_repos():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir() and foto(inst).is_dir()
        escribir(inst, convencion.chequeo("sql"), PLANTILLA)
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        with gits_contados() as carpetas:
            assert fin(inst) == Permitir()
        assert carpetas == [], carpetas
        assert not foto(inst).exists(), "la foto del inicio se borra igual"


def test_sin_reglas_una_foto_vieja_de_otra_sesion_se_poda_igual():
    with temporal() as base:
        _repo, inst = escenario(base, modulo=PLANTILLA)
        viejo, reciente = turnos(inst) / "vieja", turnos(inst) / "reciente"
        for carpeta in (viejo, reciente):
            carpeta.mkdir(parents=True)
        hace = time.time() - 8 * 86400
        os.utime(viejo, (hace, hace))
        assert inicio(inst) == Permitir()
        assert sorted(os.listdir(turnos(inst))) == ["reciente"], os.listdir(turnos(inst))


def test_un_modulo_sin_REGLAS_que_no_carga_o_una_capa_con_paquetes_cuentan_como_reglas():
    for modulo in (STUB_EXPLOTA, "REGLAS = (\n", "import sys\nsys.exit(3)\n", "REGLAS = None\n"):
        with temporal() as base:
            repo, inst = escenario(base, modulo=modulo)
            escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
            assert inicio(inst) == Permitir()
            assert fotografiados(inst) == [canonica(repo / "db" / "a.sql")], modulo
    with temporal() as base:
        repo, inst = escenario(base, modulo=PLANTILLA)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        verificar = R._verificar_capa()
        original = verificar._paquetes_de
        verificar._paquetes_de = lambda *_args: ["un-paquete"]
        try:
            assert inicio(inst) == Permitir()
        finally:
            verificar._paquetes_de = original
        assert fotografiados(inst) == [canonica(repo / "db" / "a.sql")]


def test_una_capa_que_gana_reglas_durante_el_turno_se_revisa_desde_el_turno_siguiente():
    with temporal() as base:
        _app, web, inst = escenario_de_dos(base)
        js = escribir(web, "src/a.js", "uno\nviejo MALO BLOQ\n")
        assert inicio(inst) == Permitir()
        escribir(inst, convencion.chequeo("js"), STUB)
        calibrar(inst, "js")
        assert fin(inst) == Permitir(), "la línea de antes del turno no frena: el inicio no miró ese repo"
        assert inicio(inst) == Permitir()
        agregar(js, "nuevo MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, js) and "línea 3" in texto and "línea 2" not in texto, texto


def test_una_foto_sin_raices_de_la_version_anterior_se_revisa_como_antes():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        datos = manifiesto(inst)
        datos.pop("raices", None)
        (foto(inst) / "manifiesto.json").write_text(json.dumps(datos), encoding="utf-8")
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        texto = motivo(fin(inst))
        assert nombra(texto, a) and "línea 3" in texto, texto


SIN_FOTO = ("revisar-turno: este turno no tiene la foto de su inicio (el hook del inicio no la terminó), así que sus cambios en "
            "archivos de capa quedaron sin revisar; el detalle sale en /odd-ws:doctor, en el ítem hooks-fallas. Díselo al usuario en "
            "una línea y termina el turno.")


def fallas_anotadas(inst):
    ruta = Path(inst, *convencion.FALLAS_DE_HOOKS.split("/"))
    return [json.loads(linea) for linea in ruta.read_bytes().splitlines()] if ruta.exists() else []


def test_una_foto_del_inicio_que_falla_queda_anotada_y_el_fin_del_turno_lo_dice_en_una_linea():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        empezar, terminar, continuacion = _turno_por_host("claude-code", inst)
        assert dicho(R.correr(empezar, raiz=str(inst), plazo=1e-9)) == {"systemMessage": A_LA_PERSONA % "una falla"}
        [anotada] = fallas_anotadas(inst)
        assert [anotada[k] for k in ("hook", "evento", "tipo")] == ["revisar_turno", "InicioTurno", "TimeoutExpired"], anotada
        agregar(repo / "db" / "b.sql", "x MALO BLOQ\n")
        assert _motivo_de_la_salida("claude-code", R.correr(terminar, raiz=str(inst), plazo=60)) == SIN_FOTO
        assert len(fallas_anotadas(inst)) == 1, "la falla ya anotada no se repite al cerrar el turno"
        assert R.correr(continuacion, raiz=str(inst), plazo=60) == SILENCIO
        assert fin(inst) == Permitir(), "lo dice una sola vez"


def test_una_foto_del_inicio_cortada_a_la_mitad_queda_anotada_al_cerrar_el_turno():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        cierre = R._cierre()
        original = cierre._git

        def cortado(*_args, **_kwargs):
            raise KeyboardInterrupt()

        cierre._git = cortado
        try:
            inicio(inst)
            raise AssertionError("el corte tenía que salir del hook, como cuando el host lo mata")
        except KeyboardInterrupt:
            pass
        finally:
            cierre._git = original
        assert fallas_anotadas(inst) == [] and not foto(inst).exists()
        assert motivo(fin(inst)) == SIN_FOTO
        [anotada] = fallas_anotadas(inst)
        assert [anotada[k] for k in ("hook", "evento", "tipo")] == ["revisar_turno", "InicioTurno", "RuntimeError"], anotada
        assert "la foto del inicio del turno no terminó" in anotada["mensaje"], anotada
        assert fin(inst) == Permitir()


def test_un_turno_que_empieza_sin_reglas_o_sin_inicio_cierra_callado():
    with temporal() as base:
        repo, inst = escenario(base, modulo=PLANTILLA)
        assert inicio(inst, plazo=1e-9) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir() and fallas_anotadas(inst) == [], "sin nada que revisar no hay foto que faltar"
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir() and foto(inst).exists()
        assert not [n for n in os.listdir(turnos(inst)) if n.endswith(".inicio")], "una foto que termina no deja su marca"
        assert fin(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir() and fallas_anotadas(inst) == [], "un cierre sin su inicio, como al volver de una tarea de fondo"


def test_decidir_anota_el_error_que_se_traga():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        (foto(inst) / "manifiesto.json").write_text("{roto", encoding="utf-8")
        assert fin(inst) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert [anotada[k] for k in ("hook", "evento", "tipo")] == ["revisar_turno", "FinTurno", "JSONDecodeError"], anotada
        original = R.config_loader.estado
        try:
            R.config_loader.estado = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
            assert inicio(inst) == Permitir()
        finally:
            R.config_loader.estado = original
        assert [(f["evento"], f["tipo"], f["mensaje"]) for f in fallas_anotadas(inst)][1:] == [("InicioTurno", "RuntimeError", "boom")]


def test_una_marca_cortada_en_un_fin_continuado_deja_pasar_y_queda_anotada():
    with temporal() as base:
        repo, inst = escenario(base)
        (turnos(inst) / "s1.inicio").mkdir(parents=True)
        assert fin(inst, continuado=True) == Permitir()
        [anotada] = fallas_anotadas(inst)
        assert [anotada[k] for k in ("evento", "tipo")] == ["InicioTurno", "RuntimeError"], anotada
        assert "la foto del inicio del turno no terminó" in anotada["mensaje"], anotada
        assert not (turnos(inst) / "s1.inicio").exists() and fin(inst) == Permitir()


def test_un_OSError_al_sacar_la_foto_queda_anotado_una_vez_y_el_turno_siguiente_es_normal():
    with temporal() as base:
        repo, inst = escenario(base)
        escribir(repo, "db/a.sql", "uno\ndos\nsucio\n")
        original = R._sacar_foto
        R._sacar_foto = lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno"))
        try:
            assert inicio(inst) == Permitir()
        finally:
            R._sacar_foto = original
        [anotada] = fallas_anotadas(inst)
        assert [anotada[k] for k in ("evento", "tipo", "mensaje")] == ["InicioTurno", "OSError", "disco lleno"], anotada
        assert motivo(fin(inst)) == SIN_FOTO and len(fallas_anotadas(inst)) == 1
        assert inicio(inst, turno="t2") == Permitir() and foto(inst).exists()
        assert fin(inst) == Permitir() and len(fallas_anotadas(inst)) == 1 and not foto(inst).exists()


def con_filtro(repo, carpeta, smudge="smudge"):
    guion = escribir(carpeta, "filtro.py", 'import sys\nc = sys.stdin.buffer.read()\nif sys.argv[1] == "falla":\n    sys.exit("sin llave")\n'
                     'sys.stdout.buffer.write(c.hex().encode("ascii") + b"\\n" if sys.argv[1] == "clean" else bytes.fromhex(c.decode("ascii")))\n')
    for clave, sentido in (("clean", "clean"), ("smudge", smudge)):
        git(repo, "config", "filter.guarda." + clave, '"%s" "%s" %s' % (Path(sys.executable).as_posix(), guion.as_posix(), sentido))
    git(repo, "config", "filter.guarda.required", "true")


GIT_NO_LO_MUESTRA = "git no pudo mostrar la versión que guarda; mira por qué con `git cat-file --filters HEAD:<ruta>`"


def test_al_terminar_el_turno_se_revisa_lo_que_git_no_muestra_como_texto_con_foto_y_sin_ella():
    viejo = "uno\nviejo MALO BLOQ\n"
    archivos = {".gitattributes": "db/sindiff.sql -diff\ndb/filtro.sql filter=guarda\n",
                "db/u16.sql": viejo.encode("utf-16"), "db/sindiff.sql": viejo, "db/filtro.sql": viejo}
    for sucio in (False, True):
        for smudge in ("smudge", "falla"):
            with temporal() as base:
                repo, inst = escenario(base, dict(BASE, **{"db/u16.sql": "x\n"}))
                con_filtro(repo, base)
                for rel, texto in archivos.items():
                    escribir(repo, rel, texto)
                git(repo, "add", "-A")
                git(repo, "commit", "-qm", "formas")
                con_filtro(repo, base, smudge)
                previo = viejo + ("de antes MALO BLOQ\n" if sucio else "")
                for rel in archivos if sucio else ():
                    if rel.startswith("db/"):
                        escribir(repo, rel, previo.encode("utf-16") if "u16" in rel else previo)
                assert inicio(inst) == Permitir()
                nuevo = previo + "nuevo MALO BLOQ\n"
                escribir(repo, "db/u16.sql", nuevo.encode("utf-16"))
                escribir(repo, "db/sindiff.sql", nuevo)
                escribir(repo, "db/filtro.sql", nuevo)
                texto = motivo(fin(inst))
                malas = [linea for linea in texto.split("\n") if linea.endswith("(T-01)")]
                con_reglas = ["u16.sql", "sindiff.sql"] + (["filtro.sql"] if smudge == "smudge" else [])
                assert len(malas) == len(con_reglas) and all("línea %d, «" % (4 if sucio else 3) in linea for linea in malas), (sucio, smudge, texto)
                assert all(any(nombra(linea, repo / "db" / nombre) for linea in malas) for nombre in con_reglas), (sucio, smudge, texto)
                if smudge == "falla":
                    assert texto.split("\n")[-2] == SIN_REVISAR, texto
                    assert nombra(texto.split("\n")[-1], repo / "db" / "filtro.sql") and texto.endswith(": " + GIT_NO_LO_MUESTRA), texto
                else:
                    assert "sin revisar" not in texto, texto




@contextlib.contextmanager
def sin_tiempo_en(nombre):
    original, reloj, tarde = getattr(R, nombre), R.time.monotonic, []

    def vencido(*args):
        resultado = original(*args)
        tarde.append(1)
        return resultado

    setattr(R, nombre, vencido)
    R.time.monotonic = lambda: reloj() + (1000 if tarde else 0)
    try:
        yield
    finally:
        setattr(R, nombre, original)
        R.time.monotonic = reloj


def muchos_sueltos(repo, n=30):
    for i in range(n):
        escribir(repo, "web/node_modules/dep%d/%d.sql" % (i % 7, i), "uno\n")
    for rel in ("web/otro.sql", "db/suelto.sql"):
        escribir(repo, rel, "uno\n")


def test_un_inicio_con_demasiados_archivos_sueltos_para_en_el_plazo_y_el_fin_dice_cual_es_la_carpeta():
    for nombre in ("_miradas", "_entrada"):
        with temporal() as base:
            repo, inst = escenario(base)
            muchos_sueltos(repo)
            escribir(repo, "db/viejo.sql", "x MALO BLOQ\n")
            with sin_tiempo_en(nombre):
                assert inicio(inst) == Permitir()
            assert not foto(inst).exists() and [n for n in os.listdir(turnos(inst)) if n.endswith(".tmp")] == [], "sin restos"
            texto = motivo(fin(inst))
            assert texto.startswith(SIN_FOTO + " Por qué: no alcanzó el tiempo: hay 33 archivos"), (nombre, texto)
            assert nombra(texto, repo / "web" / "node_modules") and "(30)" in texto and ".gitignore" in texto, (nombre, texto)
            assert "(T-01)" not in texto, "con media foto, lo viejo parecería nuevo: %s" % texto
            [anotada] = fallas_anotadas(inst)
            assert (anotada["evento"], anotada["mensaje"][:20]) == ("InicioTurno", "no alcanzó el tiempo"), anotada
            assert fin(inst) == Permitir(), "lo dice una vez"


def test_un_fin_con_demasiados_archivos_sueltos_para_en_el_plazo_y_lo_dice():
    for nombre in ("_miradas", "_en_manos_de_un_writer"):
        with temporal() as base:
            repo, inst = escenario(base)
            assert inicio(inst) == Permitir()
            muchos_sueltos(repo)
            mirados, clasificar = [], R.config_loader.clasificar
            R.config_loader.clasificar = lambda *a: mirados.append(1) or clasificar(*a)
            try:
                with sin_tiempo_en(nombre):
                    texto = motivo(fin(inst, segundo_plano=True))
            finally:
                R.config_loader.clasificar = clasificar
            assert bool(mirados) is (nombre != "_miradas"), "con el plazo vencido no se mira archivo por archivo"
            encabezado, linea = texto.split("\n")
            assert encabezado == SIN_REVISAR and linea.startswith("- no alcanzó el tiempo: hay 32 archivos"), (nombre, texto)
            assert nombra(linea, repo / "web" / "node_modules") and "(30)" in linea, (nombre, texto)
            assert len(fallas_anotadas(inst)) == 1 and fin(inst, continuado=True) == Permitir() and not foto(inst).exists(), nombre


def test_si_el_plazo_vence_revisando_no_se_mira_nada_mas_y_con_cientos_de_archivos_se_nombra_la_carpeta():
    for cuantos in (30, R.MUCHOS + 1):
        with temporal() as base:
            repo, inst = escenario(base)
            assert inicio(inst) == Permitir()
            muchos_sueltos(repo, cuantos)
            clasificar, tarde = R.config_loader.clasificar, []
            with sin_tiempo_en("_previos"):
                original = R._previos

                def contando(limite):
                    R.config_loader.clasificar = lambda *a: tarde.append(1) or clasificar(*a)
                    return original(limite)

                R._previos = contando
                try:
                    texto = motivo(fin(inst))
                finally:
                    R._previos, R.config_loader.clasificar = original, clasificar
            assert tarde == [], "después del plazo no se mira archivo por archivo"
            assert "- %d archivos (" % (cuantos + 2) in texto and " más): no alcanzó el tiempo" in texto, texto
            assert ("node_modules (%d)" % cuantos in texto.split("\n")[-1]) is (cuantos > R.MUCHOS), texto


def test_un_turno_con_cientos_de_aciertos_muestra_los_primeros_y_cuantos_faltan():
    with temporal() as base:
        repo, inst = escenario(base)
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "".join("x%d MALO BLOQ\ny%d MALO\n" % (n, n) for n in range(25)))
        agregar(repo / "db" / "b.sql", "x MALO BLOQ\n")
        texto = motivo(fin(inst))
        lineas = texto.split("\n")
        assert sum(linea.endswith("(T-01)") for linea in lineas) == 40, texto
        assert [linea for linea in lineas if linea.startswith("- y ")] == ["- y 6 más; en total, T-01: 26", "- y 5 más; en total, T-01: 25"], texto


TODOS = ["ajeno", "principal", "propio", "taller"]


def ticket(inst, nombre, worktree_y_rama):
    return escribir(inst, "tickets/%s/CLAUDE.md" % nombre, "# %s\n\n## Contexto técnico\n\n- Worktree y rama: %s, `base: main`\n"
                    "- Paso 0 de diseño: `x`\n" % (nombre, worktree_y_rama))


def escenario_con_tickets(base):
    repo, inst = escenario(base)
    propio, ajeno = Path(base) / "equipo" / "app-propio", Path(base) / "equipo" / "app-ajeno"
    git(repo, "worktree", "add", "-q", str(propio), "-b", "propia")
    git(repo, "worktree", "add", "-q", str(ajeno), "-b", "ajena")
    ticket(inst, "T-1-propio", "`%s` con `propia`" % propio.as_posix())
    ticket(inst, "T-2-ajeno", "`%s` con `ajena`" % ajeno.as_posix())
    return repo, propio, ajeno, inst


def tocar_todo(repo, propio, ajeno, inst):
    tocados = {"principal": repo / "db" / "a.sql", "propio": propio / "db" / "a.sql", "ajeno": ajeno / "db" / "a.sql",
               "taller": escribir(inst, "taller/t.sql", "t\n")}
    for ruta in tocados.values():
        agregar(ruta, "x MALO BLOQ\n")
    return tocados


def deshacer(repo, propio, ajeno, tocados):
    for arbol in (repo, propio, ajeno):
        git(arbol, "checkout", "--", "db/a.sql")
    tocados["taller"].unlink()


def nombrados(texto, tocados):
    return sorted(nombre for nombre, ruta in tocados.items() if nombra(texto, ruta))


def marcar_la_instancia(inst, relativa):
    escribir(inst, convencion.TICKET_ACTIVO, relativa + "\n")


def test_con_muchos_worktrees_el_turno_los_mira_todos_y_varios_a_la_vez():
    with temporal() as base:
        repo, inst = escenario(base)
        arboles = [Path(base) / "equipo" / ("arbol-%d" % n) for n in range(6)]
        for arbol in arboles:
            git(repo, "worktree", "add", "-q", "--detach", str(arbol))
        original, dentro, a_la_vez = R._estado, [], []

        def contada(*args):
            dentro.append(1)
            a_la_vez.append(len(dentro))
            time.sleep(0.2)
            try:
                return original(*args)
            finally:
                dentro.pop()

        R._estado = contada
        try:
            assert inicio(inst) == Permitir()
        finally:
            R._estado = original
        assert len(a_la_vez) == 8 and max(a_la_vez) > 1, a_la_vez
        malos = [escribir(arboles[n], "db/n%d.sql" % n, "x MALO BLOQ\n") for n in (0, 3, 5)]
        texto = motivo(fin(inst))
        assert all(nombra(texto, malo) for malo in malos) and texto.count("(T-01)") == 3, texto


def test_con_un_ticket_guardado_el_turno_mira_solo_la_raiz_y_los_worktrees_de_ese_ticket():
    with temporal() as base:
        repo, propio, ajeno, inst = escenario_con_tickets(base)
        sesiones.guardar_ticket(str(inst), "s1", "tickets/T-1-propio")
        empezar, terminar, continuacion = _turno_por_host("claude-code", inst)
        with gits_contados() as carpetas:
            assert R.correr(empezar, raiz=str(inst), plazo=60) == SILENCIO
        assert set(carpetas) == {canonica(inst), canonica(propio)}, carpetas
        tocados = tocar_todo(repo, propio, ajeno, inst)
        with gits_contados() as carpetas:
            texto = _motivo_de_la_salida("claude-code", R.correr(terminar, raiz=str(inst), plazo=60))
        assert set(carpetas) == {canonica(inst), canonica(propio)}, carpetas
        assert nombrados(texto, tocados) == ["propio", "taller"], texto
        assert FRASE in texto and "línea 3" in texto and "línea 2" in texto, texto
        assert R.correr(continuacion, raiz=str(inst), plazo=60) == SILENCIO and not foto(inst).exists()


def test_un_ticket_que_nombra_el_arbol_principal_mira_ese_arbol_y_no_los_worktrees_de_otros_tickets():
    with temporal() as base:
        repo, propio, ajeno, inst = escenario_con_tickets(base)
        ticket(inst, "T-3-principal", "árbol principal, `%s` con `main`" % repo.as_posix())
        sesiones.guardar_ticket(str(inst), "s1", "tickets/T-3-principal")
        assert inicio(inst) == Permitir()
        tocados = tocar_todo(repo, propio, ajeno, inst)
        texto = motivo(fin(inst))
        assert nombrados(texto, tocados) == ["principal", "taller"], texto


def test_si_la_sesion_cambia_de_ticket_a_mitad_del_turno_el_fin_suma_los_arboles_del_nuevo():
    with temporal() as base:
        repo, propio, ajeno, inst = escenario_con_tickets(base)
        ticket(inst, "T-4-rama", "`propia`")
        casos = (("tickets/T-1-propio", ["propio", "taller"]), ("tickets/T-2-ajeno", ["ajeno", "propio", "taller"]),
                 ("tickets/T-4-rama", TODOS), (sesiones.NINGUNO, TODOS))
        for nuevo, esperados in casos:
            sesiones.guardar_ticket(str(inst), "s1", "tickets/T-1-propio")
            assert inicio(inst) == Permitir(), nuevo
            sesiones.guardar_ticket(str(inst), "s1", nuevo)
            tocados = tocar_todo(repo, propio, ajeno, inst)
            texto = motivo(fin(inst))
            assert nombrados(texto, tocados) == esperados, (nuevo, texto)
            assert fin(inst, continuado=True) == Permitir() and not foto(inst).exists(), nuevo
            deshacer(repo, propio, ajeno, tocados)
        sesiones.guardar_ticket(str(inst), "s1", "tickets/T-1-propio")
        assert inicio(inst) == Permitir()
        manifiesto = foto(inst) / R.MANIFIESTO
        datos = json.loads(manifiesto.read_text(encoding="utf-8"))
        del datos["ticket"]
        manifiesto.write_text(json.dumps(datos), encoding="utf-8")
        sesiones.guardar_ticket(str(inst), "s1", "tickets/T-2-ajeno")
        tocados = tocar_todo(repo, propio, ajeno, inst)
        texto = motivo(fin(inst))
        assert nombrados(texto, tocados) == ["propio", "taller"], "una foto de antes, sin «ticket», mira lo del inicio: %s" % texto


def test_sin_ticket_guardado_el_turno_mira_todo_como_antes():
    with temporal() as base:
        repo, propio, ajeno, inst = escenario_con_tickets(base)
        sesiones.guardar_ticket(str(inst), "otra", "tickets/T-1-propio")
        marcar_la_instancia(inst, "tickets/T-1-propio")
        assert inicio(inst) == Permitir()
        tocados = tocar_todo(repo, propio, ajeno, inst)
        texto = motivo(fin(inst))
        assert nombrados(texto, tocados) == TODOS, "ni el ticket de otra sesión ni la marca de la instancia cambian lo que mira: %s" % texto
        assert FRASE in texto, texto
        assert fin(inst, continuado=True) == Permitir() and not foto(inst).exists()


def test_un_ticket_guardado_que_no_existe_o_no_nombra_sus_carpetas_deja_mirar_todo_como_antes():
    with temporal() as base:
        repo, propio, ajeno, inst = escenario_con_tickets(base)
        fuera = base / "fuera"
        fuera.mkdir()
        ticket(inst, "T-4-rama", "`propia`")
        ticket(inst, "T-5-principal", "árbol principal")
        ticket(inst, "T-6-fuera", "`%s` con `propia`" % fuera.as_posix())
        ticket(inst, "_plantilla", "`%s` con `propia`" % propio.as_posix())
        ticket(inst, "archivo/T-7-viejo", "`%s` con `propia`" % propio.as_posix())
        (inst / "tickets" / "T-8-sin-indice").mkdir()
        casos = ("tickets/T-9-borrado", "tickets/T-4-rama", "tickets/T-5-principal", "tickets/T-6-fuera", "tickets/_plantilla",
                 "tickets/archivo/T-7-viejo", "tickets/T-8-sin-indice", "T-1-propio", "otros/T-1-propio",
                 "tickets/T-1-propio/../T-1-propio")
        for relativa in casos:
            sesiones.guardar_ticket(str(inst), "s1", relativa)
            assert inicio(inst) == Permitir(), relativa
            tocados = tocar_todo(repo, propio, ajeno, inst)
            texto = motivo(fin(inst))
            assert nombrados(texto, tocados) == TODOS, (relativa, texto)
            assert fin(inst, continuado=True) == Permitir() and not foto(inst).exists(), relativa
            deshacer(repo, propio, ajeno, tocados)


def test_de_punta_a_punta_en_codex_y_pi_con_el_ticket_de_su_sesion_el_turno_mira_solo_lo_de_ese_ticket():
    for host in ("codex", "pi"):
        with temporal() as base:
            repo, propio, ajeno, inst = escenario_con_tickets(base)
            sesiones.guardar_ticket(str(inst), "s1", "tickets/T-1-propio")
            empezar, terminar, continuacion = _turno_por_host(host, inst)
            assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
            tocados = tocar_todo(repo, propio, ajeno, inst)
            texto = _motivo_de_la_salida(host, R.correr(terminar, raiz=str(inst), plazo=60, host=host))
            assert nombrados(texto, tocados) == ["propio", "taller"], (host, texto)
            assert R.correr(continuacion, raiz=str(inst), plazo=60, host=host) == SILENCIO and not foto(inst).exists(), host


def test_las_fallas_que_anota_el_hook_llevan_la_sesion_del_evento_si_es_valida():
    with temporal() as base:
        _repo, inst = escenario(base)
        anotadas, original, inicio_original = [], R.fallas.anotar, R._inicio
        R.fallas.anotar = lambda hook, crudo, error, *_resto: anotadas.append((hook, crudo, type(error).__name__))
        try:
            (turnos(inst) / "s1.inicio").mkdir(parents=True)
            assert fin(inst, continuado=True) == Permitir()
            assert inicio(inst) == Permitir()
            (foto(inst) / "manifiesto.json").write_text("{roto", encoding="utf-8")
            assert fin(inst) == Permitir()
            R._inicio = lambda *_args: (_ for _ in ()).throw(RuntimeError("boom"))
            for sesion in (None, "../s1", "s2"):
                assert R.decidir(InicioTurno(sesion=sesion, cwd=str(inst)), raiz=str(inst)) == Permitir(), sesion
        finally:
            R.fallas.anotar, R._inicio = original, inicio_original
        cwd = str(inst)
        assert anotadas == [("revisar_turno", {"hook_event_name": "InicioTurno", "cwd": cwd, "session_id": "s1"}, "RuntimeError"),
                            ("revisar_turno", {"hook_event_name": "FinTurno", "cwd": cwd, "session_id": "s1"}, "JSONDecodeError"),
                            ("revisar_turno", {"hook_event_name": "InicioTurno", "cwd": cwd}, "RuntimeError"),
                            ("revisar_turno", {"hook_event_name": "InicioTurno", "cwd": cwd}, "RuntimeError"),
                            ("revisar_turno", {"hook_event_name": "InicioTurno", "cwd": cwd, "session_id": "s2"}, "RuntimeError")], anotadas


_GUARD = []


def guard():
    if not _GUARD:
        spec = importlib.util.spec_from_file_location("guard_comandos_de_las_pruebas", AQUI / "guard_comandos.py")
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        _GUARD.append(modulo)
    return _GUARD[0]


def bloquear(inst, comando, sesion="s1"):
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": comando}, "cwd": str(inst),
               "session_id": sesion}
    codigo, _, error = guard().correr(payload, dict(os.environ), PLAZO_HOLGADO)
    assert codigo == 2 and error.startswith("odd-ws frenó el comando y no se ".encode("utf-8")), (comando, codigo, error)


def escenario_controles(base, perfil="controles", modulo=PLANTILLA):
    app, web = Path(base) / "equipo" / "app", Path(base) / "equipo" / "web"
    for repo, rel in ((app, "db/a.sql"), (web, "src/a.js")):
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
        escribir(repo, rel, "uno\n")
        escribir(repo, "README.md", "hola\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "base")
    inst = Path(base) / "inst"
    config = {"schema_version": 1, "repos": {"app": {}, "web": {}}, "layers": {"sql": {"extensions": [".sql"], "repos": ["app"]}}}
    if perfil is not None:
        config["profile"] = perfil
    escribir(inst, "workspace.config.json", json.dumps(config))
    escribir(inst, "workspace.local.json", json.dumps({"repos": {"app": {"path": str(app)}, "web": {"path": str(web)}}}))
    escribir(inst, ".gitignore", "workspace.local.json\n.claude/estado/\n.claude/medicion/\n")
    escribir(inst, convencion.chequeo("sql"), modulo)
    if modulo is STUB:
        calibrar(inst, "sql")
    git(inst, "init", "-q")
    git(inst, "add", "-A")
    git(inst, "commit", "-q", "-m", "instancia")
    return app, web, inst


def commitear(repo, cambios, mensaje, **entorno):
    for rel, texto in cambios.items():
        escribir(repo, rel, texto)
    git(repo, "add", "-A")
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-q", "-m", mensaje],
                       cwd=str(repo), capture_output=True, text=True, encoding="utf-8", env=dict(_entorno(), **entorno))
    assert r.returncode == 0, r.stderr
    return git(repo, "rev-parse", "HEAD").strip()


def turno(host, inst, entre=lambda: None):
    empezar, terminar, continuacion = _turno_por_host(host, inst)
    assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
    entre()
    return R.correr(terminar, raiz=str(inst), plazo=60, host=host), R.correr(continuacion, raiz=str(inst), plazo=60, host=host)


def test_un_commit_fix_o_un_bloqueo_repetido_no_piden_otra_vuelta_ni_corren_git():
    for host in ("claude-code", "codex", "pi"):
        for perfil in ("controles", "completo"):
            with temporal() as base:
                _app, web, inst = escenario_controles(base, perfil=perfil)
                with gits_contados() as carpetas:
                    salida = turno(host, inst, lambda: (commitear(web, {"src/a.js": "dos\n"}, "fix(js): el cero no es vacío"),
                                                        bloquear(inst, "git reset --hard"), bloquear(inst, "git reset --hard")))
                assert salida == (SILENCIO, SILENCIO), (host, perfil, salida)
                assert carpetas == [] and not turnos(inst).exists(), (host, perfil, carpetas)


def test_con_reglas_la_revision_del_turno_sale_igual_en_los_dos_perfiles_y_sin_nada_mas():
    textos = {}
    for perfil in ("completo", "controles"):
        with temporal() as base:
            app, web, inst = escenario_controles(base, perfil=perfil, modulo=STUB)
            a = app / "db" / "a.sql"
            salida, continuacion = turno("claude-code", inst, lambda: (agregar(a, "x MALO BLOQ\n"),
                                                                       commitear(web, {"src/a.js": "dos\n"}, "fix(js): y")))
            texto = _motivo_de_la_salida("claude-code", salida)
            assert nombra(texto, a) and FRASE in texto and continuacion == SILENCIO, texto
            textos[perfil] = texto.replace(str(base), "<base>")
    assert textos["completo"] == textos["controles"], textos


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
