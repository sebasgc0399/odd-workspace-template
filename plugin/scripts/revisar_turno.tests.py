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
FRASE = "si este cambio no es tuyo, avísale al usuario y no lo toques"
AISLAMIENTO = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM", "CLAUDE_PROJECT_DIR")
PLAZO_HOLGADO = 120
ESPERA_DEL_PROCESO = PLAZO_HOLGADO + 60
FACTOR_DE_CARGA = 10


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


from odd_ws import capas as convencion  # noqa: E402
from odd_ws import comun  # noqa: E402
from odd_ws import sesiones  # noqa: E402
from odd_ws.capacidades import FIN_TURNO  # noqa: E402
from odd_ws.eventos import FinTurno, InicioTurno, Permitir, Seguir  # noqa: E402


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
    return any(os.path.normcase(forma) in os.path.normcase(texto) for forma in (str(ruta), os.path.realpath(str(ruta))))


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
        assert "[T-01 ALTA]" in texto and "línea 3 en «MALO»: línea marcada" in texto and "línea 2 en «MALO»: línea marcada" in texto, texto
        assert "Avisos" in texto and "línea 4 en «MALO»: línea marcada" in texto, "los avisos van en el mismo mensaje: %s" % texto
        assert texto.index("Avisos") > texto.index("línea 2 en «MALO»: línea marcada"), texto
        assert "Si la regla se equivoca, no la esquives" in texto and "graduar.py\" --corrige T-01`" in texto, texto
        assert nombra(texto, inst / ".claude" / "registro" / "disputas" / "T-01.md"), "con la ruta relativa, lo crean en el repo: %s" % texto
        assert FRASE in texto, texto
        assert "Edit o Write" in texto, texto
        assert foto(inst).is_dir(), "con un bloqueo la foto queda para la continuación"
        assert "apply_patch" in motivo(fin(inst, host="codex"))


def editar(inst, ruta, sesion="s1"):
    import verificar_capa
    evento = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": str(ruta)}, "session_id": sesion, "cwd": str(inst)}
    return verificar_capa.correr(json.dumps(evento).encode("utf-8"), raiz=str(inst))


def test_lo_que_el_agente_ya_vio_al_editar_y_le_dijo_al_usuario_no_repite_el_cierre():
    with temporal() as base:
        repo, inst = escenario(base)
        a, b = repo / "db" / "a.sql", repo / "db" / "b.sql"
        inicio(inst)
        agregar(a, "x MALO BLOQ\n")
        assert editar(inst, a)[0] == 2, "la edición le muestra el bloqueo al agente"
        dicho = "Lo dejé así: T-01 se equivoca acá. ¿Creo la disputa?"
        assert "[T-01" in motivo(fin(inst, ultimo_mensaje="Listo, ya está.")), "si no se lo dijo al usuario, no cierra"
        assert "[T-01" in motivo(fin(inst, ultimo_mensaje="Revisé T-011 y XT-01.")), "otra regla con un id parecido no cuenta"
        agregar(b, "z MALO BLOQ\n")
        texto = motivo(fin(inst, ultimo_mensaje=dicho))
        assert nombra(texto, b) and not nombra(texto, a), "por la shell nadie se lo mostró: %s" % texto
        git(repo, "checkout", "--", "db/b.sql")
        assert fin(inst, ultimo_mensaje=dicho) == Permitir() and not foto(inst).exists()


def test_un_bloqueo_sin_calibrar_no_hace_seguir_y_su_aviso_dice_por_que():
    with temporal() as base:
        repo, inst = escenario(base, calibrada=False)
        assert inicio(inst) == Permitir()
        a = repo / "db" / "a.sql"
        agregar(a, "x MALO BLOQ\n")
        assert fin(inst) == Permitir(), "sin calibrar, el bloqueo no hace seguir"
        import config_loader
        bloqueos, avisos = R._chequear([(str(a), None, None)], config_loader.cargar(inst), None)
        assert bloqueos == [] and len(avisos) == 1, (bloqueos, avisos)
        from odd_ws import calibracion
        assert avisos[0]["texto"].endswith("línea 3 en «MALO»: línea marcada (aviso: sin calibrar; para que bloquee, corregir los hallazgos y después "
                                  'correr `%s "%s" --calibrar sql "%s" --guardar`)' % (calibracion.interprete(), AQUI / "reglas.py", repo)), \
            avisos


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
        assert nombra(texto, a) and "línea 4 en «x MALO»: legado" in texto and "línea 1" not in texto, texto


def test_al_terminar_el_turno_la_copia_de_mas_del_turno_hace_seguir_aunque_el_hook_descuente_otra():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\nx MALO\ndos\n")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\n")
        git(repo, "commit", "-qam", "quita una copia del legado")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\ntres\nx MALO\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x MALO\nuno\ncuatro\nx MALO\ndos\ntres\nx MALO\n")
        texto = motivo(fin(inst))
        assert texto.count("[T-40]") == 1 and nombra(texto, a) and "línea 4 en «x MALO»: legado" in texto, texto


def test_al_terminar_el_turno_la_copia_de_mas_que_git_empareja_con_el_legado_tambien_hace_seguir():
    with temporal() as base, fechas_fijas():
        repo, inst, a = con_legado(base, "x MALO\nuno\ndos\nx MALO\ntres\ncuatro\n")
        escribir(repo, "db/a.sql", "x MALO\nuno\ndos\ntres\ncuatro\ncinco\nx MALO\n")
        assert inicio(inst) == Permitir()
        escribir(repo, "db/a.sql", "x MALO\nx MALO\ndos\ntres\ncuatro\ncinco\nx MALO\n")
        texto = motivo(fin(inst))
        assert texto.count("[T-40]") == 1 and nombra(texto, a) and "línea 2 en «x MALO»: legado" in texto, texto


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
        assert texto.count("[T-40]") == 1 and "línea 1 en «x MALO»: legado" in texto, texto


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
            assert texto.count("[T-40]") == 1 and "línea %d en «x MALO»: legado" % (5 if con_foto else 4) in texto, (con_foto, texto)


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
        assert texto.count("[T-4") == 1 and nombra(texto, a) and "línea 6 en «z OJO»: legado" in texto, texto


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


def test_un_error_interno_deja_pasar():
    with temporal() as base:
        repo, inst = escenario(base, modulo=STUB_EXPLOTA)
        assert inicio(inst) == Permitir()
        agregar(repo / "db" / "a.sql", "x MALO BLOQ\n")
        assert fin(inst) == Permitir(), "una capa que revienta no tumba el cierre"
        assert not foto(inst).exists()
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
            assert R.correr(caso, raiz=str(inst)) == SILENCIO, caso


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
        assert fin(inst, plazo=2) == Permitir()
        duracion = time.monotonic() - antes
        margen = tope_con_carga(2, referencia)
        assert duracion < 2 + margen, "la revisión responde dentro del plazo: %.2f s, con un margen de %.2f s" % (duracion, margen)
        assert not foto(inst).exists()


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
            assert R.correr(e, raiz=str(inst)) == SILENCIO
        finally:
            R.decidir = original
        crudo = (inst / convencion.ESTADO / "fallas-de-hooks.jsonl").read_bytes()
        assert b"mensaje-secreto" not in crudo, crudo
        [anotada] = map(json.loads, crudo.splitlines())
        assert [anotada[k] for k in ("hook", "evento", "tipo", "mensaje")] == ["revisar_turno", "Stop", "RuntimeError", "se rompió"]


PLANTILLA = (AQUI.parent / "plantillas" / "reglas" / "verificar.py").read_text(encoding="utf-8")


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


def carpeta_y_subcomando(cwd, args):
    return os.path.basename(cwd), next(arg for arg in args if not arg.startswith("-"))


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
        verificar._paquetes_de = lambda config, capa: ["un-paquete"]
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
        assert R.correr(empezar, raiz=str(inst), plazo=1e-9) == SILENCIO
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
    assert codigo == 2 and error.startswith("guard-comandos bloqueó el comando: ".encode("utf-8")), (comando, codigo, error)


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


def correccion(sha, repo, asunto):
    return "%s en %s: «%s»" % (sha[:7], repo, asunto)


def propuesta(correcciones=(), repetidos=()):
    lineas = [R.PROPUESTA_DE_CORRECCION % "; ".join(correcciones)] if correcciones else []
    lineas += [R.PROPUESTA_DE_BLOQUEO % ", ".join("%s %d veces" % par for par in repetidos)] if repetidos else []
    return "\n".join(lineas + [R.CIERRE_DE_LA_PROPUESTA])


def turno(host, inst, entre=lambda: None):
    empezar, terminar, continuacion = _turno_por_host(host, inst)
    assert R.correr(empezar, raiz=str(inst), plazo=60, host=host) == SILENCIO, host
    entre()
    return R.correr(terminar, raiz=str(inst), plazo=60, host=host), R.correr(continuacion, raiz=str(inst), plazo=60, host=host)


def test_en_controles_un_fix_del_turno_en_cualquier_repo_de_la_config_propone_graduar_una_vez_en_los_tres_hosts():
    for host in ("claude-code", "codex", "pi"):
        with temporal() as base:
            app, web, inst = escenario_controles(base)
            hechos = []

            def corregir():
                hechos.append(commitear(web, {"src/a.js": "dos\n"}, "fix(js): el cero no es vacío"))
                hechos.append(commitear(app, {"db/a.sql": "dos\n", "README.md": "chau\n"}, "fix(sql): la fecha sin hora"))

            salida, continuacion = turno(host, inst, corregir)
            texto = _motivo_de_la_salida(host, salida)
            assert texto == propuesta([correccion(hechos[1], "app", "fix(sql): la fecha sin hora"),
                                       correccion(hechos[0], "web", "fix(js): el cero no es vacío")]), (host, texto)
            assert "/odd-ws:graduar" in texto and "/odd-ws:cerrar memorias" not in texto, texto
            assert continuacion == SILENCIO, "la continuación no vuelve a proponer: %s" % host
            assert R.correr(_turno_por_host(host, inst)[1], raiz=str(inst), plazo=60, host=host) == SILENCIO, (
                "un cierre sin su inicio no propone lo del turno anterior: %s" % host)
            assert os.listdir(turnos(inst)) == [], os.listdir(turnos(inst))


def test_en_controles_un_merge_un_fix_de_solo_docs_u_otro_tipo_de_commit_no_proponen_graduar():
    with temporal() as base:
        app, web, inst = escenario_controles(base)

        def sin_codigo():
            commitear(app, {"README.md": "chau\n", "Doc/guia.rst": "x\n", "notas.txt": "y\n"}, "fix(docs): la guía")
            git(web, "checkout", "-q", "-b", "otra")
            commitear(web, {"src/b.js": "x\n"}, "feat(js): algo")
            git(web, "checkout", "-q", "main")
            git(web, "merge", "-q", "--no-ff", "-m", "fix(js): la mezcla", "otra")
            commitear(web, {"src/a.js": "tres\n"}, "refactor(js): sin fix( al principio")
            commitear(web, {"src/a.js": "cuatro\n"}, "Fix(js): con mayúscula")

        assert turno("claude-code", inst, sin_codigo) == (SILENCIO, SILENCIO)
        sha = []
        salida, _ = turno("claude-code", inst, lambda: sha.append(commitear(app, {"db/a.sql": "tres\n"}, "fix(sql): con código")))
        assert _motivo_de_la_salida("claude-code", salida) == propuesta([correccion(sha[0], "app", "fix(sql): con código")]), \
            "control: el mismo repo con un fix( que toca código sí propone"


def test_en_controles_un_fix_traido_de_antes_del_turno_no_propone_graduar():
    with temporal() as base:
        app, _web, inst = escenario_controles(base)
        git(app, "checkout", "-q", "-b", "remota")
        commitear(app, {"db/a.sql": "de otro\n"}, "fix(sql): de un compañero", GIT_COMMITTER_DATE="2001-02-03T04:05:06+00:00")
        git(app, "checkout", "-q", "main")
        assert turno("claude-code", inst, lambda: git(app, "merge", "-q", "--ff-only", "remota")) == (SILENCIO, SILENCIO)


def cabezas_anotadas(inst, sesion="s1"):
    datos = json.loads((turnos(inst) / (sesion + R.GRADUAR) / R.INICIO_DEL_TURNO).read_text(encoding="ascii"))
    return {arbol["repo"]: arbol["cabeza"] for arbol in datos["arboles"]}


def test_en_controles_el_commit_de_cada_repo_sale_del_status_que_ya_corre_y_solo_se_pregunta_aparte_donde_no_corre():
    with temporal() as base:
        app, web, inst = escenario_controles(base, modulo=STUB)
        git(app, "checkout", "-q", "--detach")
        cabezas = {"app": git(app, "rev-parse", "HEAD").strip(), "web": git(web, "rev-parse", "HEAD").strip()}
        with gits_contados(carpeta_y_subcomando) as pedidos:
            assert inicio(inst) == Permitir()
        assert pedidos == [("app", "status"), ("web", "rev-parse")], "web no tiene reglas, así que ahí no corre un status: %r" % pedidos
        assert cabezas_anotadas(inst) == cabezas and list(manifiesto(inst)["cabezas"].values()) == [cabezas["app"]], manifiesto(inst)
        with gits_contados(carpeta_y_subcomando) as pedidos:
            assert fin(inst) == Permitir()
        assert pedidos == [("app", "status"), ("web", "rev-parse")], pedidos
        assert inicio(inst) == Permitir()
        hechos = [commitear(app, {"db/a.sql": "dos\n"}, "fix(sql): la fecha sin hora"),
                  commitear(web, {"src/a.js": "dos\n"}, "fix(js): el cero no es vacío")]
        with gits_contados(carpeta_y_subcomando) as pedidos:
            texto = motivo(fin(inst))
        assert texto == propuesta([correccion(hechos[0], "app", "fix(sql): la fecha sin hora"),
                                   correccion(hechos[1], "web", "fix(js): el cero no es vacío")]), texto
        assert ("app", "rev-parse") not in pedidos and pedidos.count(("app", "status")) == 1, pedidos


def test_en_controles_un_repo_sin_commits_o_cuyo_status_falla_se_pregunta_aparte_como_antes():
    with temporal() as base:
        app, web, inst = escenario_controles(base, modulo=STUB)
        git(app, "checkout", "-q", "--orphan", "vacia")
        with gits_contados(carpeta_y_subcomando) as pedidos:
            assert inicio(inst) == Permitir()
        assert pedidos == [("app", "status"), ("app", "rev-parse"), ("web", "rev-parse")], pedidos
        assert set(cabezas_anotadas(inst)) == {"web"} and list(manifiesto(inst)["cabezas"].values()) == [None], manifiesto(inst)
        assert fin(inst) == Permitir()
        git(app, "checkout", "-q", "-f", "main")
        cierre = R._cierre()
        original = cierre._git

        def sin_status(cwd, *args, **kwargs):
            r = original(cwd, *args, **kwargs)
            return subprocess.CompletedProcess(r.args, 128, b"", b"fatal: x") if "status" in args else r

        cierre._git = sin_status
        try:
            assert inicio(inst) == Permitir()
        finally:
            cierre._git = original
        assert cabezas_anotadas(inst)["app"] == git(app, "rev-parse", "HEAD").strip(), cabezas_anotadas(inst)


def test_otro_perfil_no_anota_el_inicio_ni_propone_graduar_y_no_corre_git():
    for perfil in (None, "completo"):
        with temporal() as base:
            app, web, inst = escenario_controles(base, perfil=perfil)
            with gits_contados() as carpetas:
                salida = turno("claude-code", inst, lambda: (commitear(web, {"src/a.js": "dos\n"}, "fix(js): x"),
                                                             bloquear(inst, "git reset --hard"), bloquear(inst, "git reset --hard")))
            assert salida == (SILENCIO, SILENCIO), (perfil, salida)
            assert carpetas == [], (perfil, carpetas)
            assert not turnos(inst).exists(), perfil


def test_en_controles_un_turno_ya_continuado_no_propone_y_consume_el_inicio():
    with temporal() as base:
        _app, web, inst = escenario_controles(base)
        assert inicio(inst) == Permitir()
        commitear(web, {"src/a.js": "dos\n"}, "fix(js): x")
        bloquear(inst, "git reset --hard")
        bloquear(inst, "git reset --hard")
        assert fin(inst, continuado=True) == Permitir()
        assert fin(inst) == Permitir(), "el inicio ya se consumió"
        assert os.listdir(turnos(inst)) == [], os.listdir(turnos(inst))


def test_en_controles_el_mismo_bloqueo_repetido_en_el_turno_propone_cerrar_memorias():
    with temporal() as base:
        _app, _web, inst = escenario_controles(base)
        bloquear(inst, "git reset --hard")
        bloquear(inst, "git reset --hard")

        def sueltos():
            bloquear(inst, "git reset --hard")
            bloquear(inst, "git clean -fd")
            bloquear(inst, "git push --force origin main", sesion="s2")
            bloquear(inst, "git push --force origin main", sesion="s2")

        assert turno("claude-code", inst, sueltos) == (SILENCIO, SILENCIO), "antes del turno, de otra sesión o una sola vez no cuenta"

        def repetidos():
            for comando in ("git reset --hard", "git clean -fd", "git reset --hard HEAD~2", "git clean -f", "git clean -xf"):
                bloquear(inst, comando)

        salida, continuacion = turno("claude-code", inst, repetidos)
        texto = _motivo_de_la_salida("claude-code", salida)
        assert texto == propuesta(repetidos=[("clean-f", 3), ("reset-hard", 2)]), texto
        assert "/odd-ws:cerrar memorias" in texto and "a regla con /odd-ws:graduar" not in texto, texto
        assert continuacion == SILENCIO


def anotar_a_mano(inst, *lineas):
    ruta = Path(inst) / ".claude" / "medicion" / "bloqueos.jsonl"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "ab") as archivo:
        archivo.write(b"".join(json.dumps(linea).encode("ascii") + b"\n" for linea in lineas))


def del_guard(clave, host, accion=None):
    linea = {"momento": "2026-12-14T10:00:00", "clave": clave, "host": host, "sesion": "s1"}
    if accion is not None:
        linea["accion"] = accion
    return linea


def test_en_controles_la_propuesta_cuenta_solo_los_bloqueos_y_una_linea_sin_accion_es_un_bloqueo():
    with temporal() as base:
        _app, _web, inst = escenario_controles(base)

        def preguntas():
            anotar_a_mano(inst, *[del_guard("repo-de-solo-lectura", "claude-code", "pregunta")] * 3)

        assert turno("claude-code", inst, preguntas) == (SILENCIO, SILENCIO), "una pregunta del guard no es un bloqueo"

        def mezcla():
            anotar_a_mano(inst, del_guard("guard-DOC-01", "codex", "bloqueo"), del_guard("guard-DOC-01", "claude-code", "pregunta"),
                          del_guard("reset-hard", "claude-code"), del_guard("guard-DOC-01", "pi", "bloqueo"),
                          del_guard("reset-hard", "claude-code"), del_guard("clean-f", "claude-code", "pregunta"),
                          del_guard("clean-f", "claude-code", "bloqueo"))

        salida, continuacion = turno("claude-code", inst, mezcla)
        texto = _motivo_de_la_salida("claude-code", salida)
        assert texto == propuesta(repetidos=[("guard-DOC-01", 2), ("reset-hard", 2)]), texto
        assert continuacion == SILENCIO


def test_en_controles_con_las_dos_senales_sale_un_solo_seguir():
    with temporal() as base:
        app, _web, inst = escenario_controles(base)
        sha = []

        def las_dos():
            bloquear(inst, "git reset --hard")
            sha.append(commitear(app, {"db/a.sql": "dos\n"}, "fix(sql): x"))
            bloquear(inst, "git reset --hard")

        salida, continuacion = turno("claude-code", inst, las_dos)
        assert _motivo_de_la_salida("claude-code", salida) == propuesta([correccion(sha[0], "app", "fix(sql): x")], [("reset-hard", 2)])
        assert continuacion == SILENCIO


def test_en_controles_con_reglas_la_revision_de_hoy_sale_igual_y_la_propuesta_va_en_el_mismo_seguir():
    textos = {}
    for perfil in (None, "controles"):
        with temporal() as base:
            app, web, inst = escenario_controles(base, perfil=perfil, modulo=STUB)
            a = app / "db" / "a.sql"
            salida, continuacion = turno("claude-code", inst, lambda: agregar(a, "x MALO BLOQ\n"))
            textos[perfil] = _motivo_de_la_salida("claude-code", salida).replace(str(base), "<base>")
            assert nombra(textos[perfil].replace("<base>", str(base)), a) and continuacion == SILENCIO, textos[perfil]
            if perfil == "controles":
                sha = []
                salida, continuacion = turno("claude-code", inst, lambda: (agregar(a, "y MALO BLOQ\n"),
                                                                           sha.append(commitear(web, {"src/a.js": "dos\n"}, "fix(js): y"))))
                texto = _motivo_de_la_salida("claude-code", salida)
                revision, _, resto = texto.partition("\n" + R.PROPUESTA_DE_CORRECCION.split("%s")[0])
                assert nombra(revision, a) and FRASE in revision and "línea 3" in revision, texto
                assert texto.endswith(propuesta([correccion(sha[0], "web", "fix(js): y")])) and resto, texto
                assert continuacion == SILENCIO
    assert textos[None] == textos["controles"], textos


def test_en_controles_si_la_propuesta_falla_la_revision_sale_igual_y_la_falla_queda_anotada():
    with temporal() as base:
        app, web, inst = escenario_controles(base, modulo=STUB)
        (inst / ".claude" / "medicion" / "bloqueos.jsonl").mkdir(parents=True)
        a = app / "db" / "a.sql"
        salida, continuacion = turno("claude-code", inst, lambda: (agregar(a, "x MALO BLOQ\n"),
                                                                   commitear(web, {"src/a.js": "dos\n"}, "fix(js): y")))
        texto = _motivo_de_la_salida("claude-code", salida)
        assert nombra(texto, a) and texto.endswith(FRASE + "."), texto
        assert R.CIERRE_DE_LA_PROPUESTA not in texto and continuacion == SILENCIO, texto
        assert [(falla["hook"], falla["evento"]) for falla in fallas_anotadas(inst)] == [("revisar_turno", "FinTurno")], fallas_anotadas(inst)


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
