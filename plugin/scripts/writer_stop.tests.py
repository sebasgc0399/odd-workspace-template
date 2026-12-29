import contextlib
import importlib.util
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
PLUGIN = AQUI.parent
_RUTA = AQUI / "writer_stop.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
SILENCIO = (0, "", b"")
FACTOR_DE_CARGA = 10

from odd_ws import capas as convencion  # noqa: E402
from odd_ws import casa_de_pruebas  # noqa: E402
from odd_ws import comun  # noqa: E402
from odd_ws.comun import plazo_de  # noqa: E402
from odd_ws.eventos import FinSubagente  # noqa: E402
from odd_ws.hosts import claude_code as anfitrion  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("writer_stop", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


W = _cargar() if _RUTA.exists() else None


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


STUB_MALO = '''import types
REGLAS = (types.SimpleNamespace(id="T-02", sembrado="y = MALO BLOQ;"),)
def verificar(ctx):
    out = []
    for n, t in ctx["agregadas"]:
        if "MALO" in t:
            out.append({"id": "T-02", "modo": "bloqueo" if "BLOQ" in t else "aviso", "severidad": "CRITICAL",
                        "linea": n, "fragmento": "MALO", "mensaje": "est\\u00e1 mal \\u2192 as\\u00ed"})
    return out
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
STUB_RAPIDO = '''def verificar(ctx):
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
    base = Path(tempfile.mkdtemp(prefix="writer-stop-test-"))
    try:
        yield base
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(base, onexc=_quitar)
        else:
            shutil.rmtree(base, onerror=_quitar)
        if base.exists():
            SOBRANTES.append(str(base))


def _entorno_sin_git():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=_entorno_sin_git())
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


def escribir(raiz, rel, texto):
    p = Path(raiz) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(texto.encode("utf-8") if isinstance(texto, str) else texto)
    return p


def repo_web(base, archivos):
    repo = Path(base) / "equipo" / "web"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    for rel, texto in archivos.items():
        escribir(repo, rel, texto)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo


def calibrar(inst, capa):
    import reglas
    corpus = Path(inst).parent / "corpus-vacio"
    corpus.mkdir(parents=True, exist_ok=True)
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = reglas.main(["--calibrar", capa, str(corpus), "--guardar", "--raiz", str(inst)])
    assert codigo == 0, (codigo, salida.getvalue(), error.getvalue())


def instancia(base, modulo=STUB_MALO, calibrada=True):
    inst = Path(base) / "inst"
    repo = Path(base) / "equipo" / "web"
    repo.mkdir(parents=True, exist_ok=True)
    config = {"schema_version": 1, "repos": {"web": {}}, "layers": {"web": {"extensions": [".cs"], "repos": ["web"]}}}
    escribir(inst, "workspace.config.json", json.dumps(config))
    escribir(inst, "workspace.local.json", json.dumps({"repos": {"web": {"path": str(repo)}}}))
    if modulo is not None:
        escribir(inst, convencion.chequeo("web"), modulo)
        if calibrada and modulo is STUB_MALO:
            calibrar(inst, "web")
    return casa_de_pruebas.aceptar(inst)


def transcript(base, herramientas, nombre="agent-1.jsonl", basura=True):
    lineas = [json.dumps({"type": "user", "message": {"role": "user", "content": "haz esto"}})]
    for nombre_h, entrada in herramientas:
        lineas.append(json.dumps({"type": "assistant", "agentId": "a1", "message": {"role": "assistant", "content": [
            {"type": "text", "text": "voy"}, {"type": "tool_use", "id": "t", "name": nombre_h, "input": entrada}]}}))
        lineas.append(json.dumps({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}}))
    if basura:
        lineas.insert(2, "{esto no es json")
        lineas.append("")
    p = Path(base) / nombre
    p.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return p


def resultado(estado="ok", **sobre):
    campos = {
        "estado": estado, "regla": "ninguna", "intento": "ninguno", "presupuesto": "B.cs, techo 20 líneas",
        "reales": "lo completa la compuerta", "arbol": "sucio (B.cs, 1 hunk)",
        "verificacion": "- python -m unittest: 12 pasan, 0 fallan",
        "limites": "- no corrió contra la base real, solo contra los datos de prueba",
    }
    campos.update(sobre)
    cuerpo = "\n".join("%s: %s" % (k, v) if k not in ("verificacion", "limites") else "%s:\n%s" % (k, v)
                       for k, v in campos.items() if v is not None)
    return "Listo, cambié lo pedido.\n\n## Resultado\n%s\n\n## Key Learnings\n1. Algo aprendido que sirve después.\n" % cuerpo


def evento(trans, mensaje, activo=False, sesion="sesion1", agente="a1b2", **extra):
    e = {"hook_event_name": "SubagentStop", "session_id": sesion, "agent_id": agente, "agent_type": "writer-web",
         "agent_transcript_path": str(trans), "last_assistant_message": mensaje, "stop_hook_active": activo, "cwd": ""}
    e.update(extra)
    return e


def correr(e, inst, **extra):
    return W.correr(e, raiz=str(inst), **extra)


def fin(trans):
    return FinSubagente(agente="writer-web", id_agente="a1b2", sesion="sesion1", transcript=trans)


def tocados(trans):
    archivos, faltas = W.archivos_tocados(fin(trans), None, anfitrion)
    assert faltas == [], faltas
    return archivos


def escritos(trans):
    return W.escritos_por_bash(fin(trans), None, anfitrion)


def estado_escrito(inst, sesion="sesion1", agente="a1b2"):
    p = Path(inst) / convencion.ESTADO_WRITERS / sesion / ("%s.json" % agente)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def bloqueo(salida):
    try:
        d = json.loads(salida)
    except ValueError:
        return None
    return d.get("reason") if isinstance(d, dict) and d.get("decision") == "block" else None


def negado_en_codex(salida):
    codigo, texto, error = salida
    if (codigo, error) != (0, b"") or not texto:
        return None
    try:
        decision = json.loads(texto)
    except ValueError:
        return None
    decision = decision.get("hookSpecificOutput") if isinstance(decision, dict) else None
    if not isinstance(decision, dict) or (decision.get("hookEventName"), decision.get("permissionDecision")) != ("PreToolUse", "deny"):
        return None
    return decision.get("permissionDecisionReason")


def escenario(base, nuevo_texto="a\nB\nc\ny = MALO BLOQ;\n", extra=None, modulo=STUB_MALO, calibrada=True):
    repo = repo_web(base, {"Core/A/B.cs": "a\nb\nc\n"})
    escribir(repo, "Core/A/B.cs", nuevo_texto)
    for rel, texto in (extra or {}).items():
        escribir(repo, rel, texto)
    return repo, repo / "Core" / "A" / "B.cs", instancia(base, modulo, calibrada)


def hook(entrada, inst=None, args=("--plazo", "50"), sesion=None):
    env = _entorno_sin_git()
    env.pop("CLAUDE_PROJECT_DIR", None)
    if sesion is not None:
        env[SESION_DEL_HOST] = sesion
    if inst is not None:
        env["CLAUDE_PROJECT_DIR"] = str(inst)
    return subprocess.run([sys.executable, str(_RUTA), *args], input=entrada, capture_output=True, env=env,
                          cwd=str(inst) if inst is not None else None, timeout=120)


def test_s20_solo_actua_para_un_writer():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        e = evento(t, "sin formato")
        assert bloqueo(correr(e, inst)[1]) is not None, "un writer sin formato sigue bloqueando"
        for writer in ("writer-sql", "writer-web", "writer-a-b", "writer-9", "writer-x-"):
            assert correr(dict(e, agent_type=writer, agent_id="w" + re.sub(r"\W", "", writer)), inst)[1] != "", writer
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        e = evento(t, "sin formato")
        sin = {k: v for k, v in e.items() if k != "agent_type"}
        ajenos = ("Explore", "revisor-web", "", None, 3, ["writer-web"], "writer-", "writer-Web", "Writer-web",
                  "xwriter-web", "writer--x", "writer-web ", "writer-web\n", "odd-ws:writer-web", "writer_web")
        for caso in [sin] + [dict(e, agent_type=a) for a in ajenos]:
            assert correr(caso, inst) == SILENCIO, caso.get("agent_type")
        assert not (inst / convencion.ESTADO_WRITERS).exists(), "un ajeno no escribe sidecar"


def test_a_un_writer_que_resuelve_un_conflicto_no_se_le_carga_lo_de_la_otra_rama():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\n")
        git(repo, "switch", "-qc", "suya")
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nsuya = MALO BLOQ;\n")
        git(repo, "commit", "-qam", "suya")
        git(repo, "switch", "-q", "-")
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpia;\n")
        git(repo, "commit", "-qam", "choca")
        try:
            git(repo, "merge", "suya")
            raise AssertionError("no hubo conflicto")
        except RuntimeError:
            pass
        e = evento(transcript(base, [("Edit", {"file_path": str(archivo)})]), "sin formato")
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpia;\nsuya = MALO BLOQ;\n")
        assert "MALO" not in bloqueo(correr(e, inst)[1]), "esa línea la escribió otra persona"
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpia;\nsuya = MALO BLOQ;\nmia = MALO BLOQ;\n")
        texto = bloqueo(correr(dict(e, agent_id="otro1"), inst)[1])
        assert "línea 6" in texto and "línea 5" not in texto, texto


def test_s20_main_como_hook_real_con_un_ajeno():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        e = evento(t, "sin formato", agente="ajeno1", agent_type="revisor-web")
        r = hook(json.dumps(e).encode("utf-8"), inst)
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        assert not (inst / convencion.ESTADO_WRITERS).exists()


def test_archivos_tocados_solo_edit_y_write_en_orden_y_sin_repetir():
    with temporal() as base:
        t = transcript(base, [
            ("Read", {"file_path": "C:/x/leido.cs"}), ("Edit", {"file_path": "C:/x/a.cs", "old_string": "a", "new_string": "b"}),
            ("Bash", {"command": "echo hola > C:/x/c.cs"}), ("Write", {"file_path": "C:/x/b.cs", "content": "z"}),
            ("Edit", {"file_path": "C:/x/a.cs", "old_string": "b", "new_string": "c"}), ("MultiEdit", {"file_path": "C:/x/m.cs", "edits": []}),
            ("Edit", {"old_string": "sin ruta"}), ("Write", {"file_path": 7}),
        ])
        assert tocados(t) == ["C:/x/a.cs", "C:/x/b.cs", "C:/x/m.cs"], tocados(t)
        (base / "vacio.jsonl").write_bytes(b"")
        assert tocados(base / "vacio.jsonl") == []
        (base / "bin.jsonl").write_bytes(b"\xff\xfe\x00{\n\x80")
        assert tocados(base / "bin.jsonl") == []


def test_usos_devuelve_nombre_y_entrada_en_orden_y_none_si_no_hay_transcripcion():
    with temporal() as base:
        t = transcript(base, [
            ("Read", {"file_path": "a"}), ("Edit", {"file_path": "b"}), ("Bash", {"command": "ls"}),
            ("Write", {"file_path": "c"}), ("Edit", {"file_path": "b"}), ("Edit", "no es dict"), ("Edit", None),
        ])
        assert anfitrion.usos(t, ("Edit", "Write")) == [("Edit", {"file_path": "b"}), ("Write", {"file_path": "c"}), ("Edit", {"file_path": "b"})]
        assert anfitrion.usos(str(t), ("Bash", "PowerShell")) == [("Bash", {"command": "ls"})]
        assert anfitrion.usos(t, ()) == []
        assert anfitrion.usos(t, ("Grep",)) == []
        for no_ruta in (None, 5, ["x"], b"bytes"):
            assert anfitrion.usos(no_ruta, ("Edit",)) is None, no_ruta
        assert anfitrion.usos(base / "no-existe.jsonl", ("Edit",)) is None
        (base / "mixto.jsonl").write_bytes(
            b'{"message": 5}\n[1]\n{"message": {"content": "texto"}}\n{"message": {"content": [7, {"type": "tool_use", "name": "Edit", "input": {"file_path": "x\xe9"}},'
            b' {"type": "tool_use", "name": "Edit"}, {"type": "text", "name": "Edit", "input": {"a": 1}}]}}\n{"message": {"content": [{"type": "tool_use", "name": "Edit", "input": {"cortada')
        assert anfitrion.usos(base / "mixto.jsonl", ("Edit",)) == [("Edit", {"file_path": "x�"})]


def test_resultado_valido_para_los_tres_estados():
    for estado in ("ok", "partial", "blocked"):
        campos, errores = W.parsear_resultado(resultado(estado))
        assert errores == [], (estado, errores)
        assert campos.get("estado") == estado and campos.get("regla") == "ninguna", campos
    _, errores = W.parsear_resultado(resultado("blocked", regla="T-12 (chequeo de capa)", intento="agregue el log en el CATCH de B.cs",
                                               arbol="sin cambios", verificacion="- normalizar_sql.py --check: 1 hallazgo\n- python -m unittest: no corrió"))
    assert errores == [], errores
    _, errores = W.parsear_resultado("## Resultado\n- estado: ok\n- regla: ninguna\n- intento: ninguno\n- presupuesto: B.cs 10\n"
                                     "- reales: x\n- arbol: sin cambios\n- verificacion:\n  - cmd: ok\n- limites:\n  - no cubre Windows\n")
    assert errores == [], "tolera las viñetas de lista: %r" % errores
    _, errores = W.parsear_resultado(resultado("ok", verificacion="- a: uno\n- b: dos") + "\n## Otra cosa\nestado: raro\n")
    assert errores == [], "el bloque termina en el siguiente encabezado: %r" % errores


def test_resultado_invalido_dice_que_falta():
    casos = [
        ("sin bloque", "Listo, todo bien.", "## Resultado"),
        ("mensaje vacio", "", "## Resultado"),
        ("mensaje que no es texto", None, "## Resultado"),
        ("estado desconocido", resultado("terminado"), "estado"),
        ("estado en blanco", resultado(""), "estado"),
        ("sin regla", resultado(regla=None), "regla"),
        ("regla vacia", resultado(regla=""), "regla"),
        ("sin intento", resultado(intento=None), "intento"),
        ("sin presupuesto", resultado(presupuesto=None), "presupuesto"),
        ("sin reales", resultado(reales=None), "reales"),
        ("sin arbol", resultado(arbol=None), "arbol"),
        ("arbol con otro texto", resultado(arbol="revertido"), "arbol"),
        ("arbol sucio sin detalle", resultado(arbol="sucio"), "arbol"),
        ("arbol con placeholder", resultado(arbol="sucio (<archivos y hunks>)"), "arbol"),
        ("presupuesto con placeholder", resultado(presupuesto="<archivos y techo de líneas>"), "presupuesto"),
        ("sin verificacion", resultado(verificacion=None), "verificacion"),
        ("verificacion sin entradas", resultado(verificacion=""), "verificacion"),
        ("verificacion sin resultado", resultado(verificacion="- python -m unittest"), "verificacion"),
        ("verificacion con la plantilla", resultado(verificacion="- <comando>: <resultado observado>"), "verificacion"),
        ("sin limites", resultado(limites=None), "limites"),
        ("limites sin entradas", resultado(limites=""), "limites"),
        ("limites que solo dice ninguno", resultado(limites="- ninguno"), "limites"),
        ("limites que solo dice ninguna", resultado(limites="- Ninguna."), "limites"),
        ("limites con ninguno entre comillas", resultado(limites="- `ninguno`\n- **ninguna**"), "limites"),
        ("limites con ninguno entre comillas de texto", resultado(limites="- \"ninguno\"\n- «ninguna»\n- “Ninguno.”"), "limites"),
        ("limites en la misma linea con ninguno", resultado(limites=None).replace("\n\n## Key", "\nlimites: ninguno\n\n## Key"), "limites"),
        ("limites con la plantilla", resultado(limites="- <qué no demuestra la verificación>"), "limites"),
        ("el bloque cortado a mitad", "## Resultado\nestado: ok\n", "regla"),
    ]
    for etiqueta, mensaje, esperado in casos:
        _, errores = W.parsear_resultado(mensaje)
        assert errores and any(esperado in e for e in errores), (etiqueta, esperado, errores)
    _, errores = W.parsear_resultado("## Resultado\nestado: raro\n")
    assert len(errores) >= 5, "junta todo lo que falta, no solo lo primero: %r" % errores
    ultimo = "## Resultado\nestado: raro\n\ntexto\n\n" + resultado("ok")
    assert W.parsear_resultado(ultimo)[1] == [], "vale el ultimo bloque ## Resultado"


def test_limites_vale_en_los_tres_estados_y_queda_en_lo_declarado():
    for estado in ("ok", "partial", "blocked"):
        campos, errores = W.parsear_resultado(resultado(estado, limites="- no cubre Windows\n- no probó la integración con la API"))
        assert errores == [], (estado, errores)
        assert campos["limites"] == ["no cubre Windows", "no probó la integración con la API"], campos
    en_linea = resultado(limites=None).replace("\n\n## Key", "\nlimites: no cubre otro sistema operativo\n\n## Key")
    campos, errores = W.parsear_resultado(en_linea)
    assert errores == [] and campos["limites"] == ["no cubre otro sistema operativo"], (campos, errores)
    _, errores = W.parsear_resultado(resultado(limites="- ninguno\n- no cubre datos reales"))
    assert errores == [], "un límite real junto a «ninguno» vale: %r" % errores
    campos, _ = W.parsear_resultado(resultado(limites="- no cubre Windows"))
    assert campos["verificacion"] == ["python -m unittest: 12 pasan, 0 fallan"], "verificacion no se mezcla con limites: %r" % campos


def test_f1_los_nombres_de_campo_con_tilde_o_mayuscula_se_reconocen():
    base = resultado("ok", limites="- no cubre Windows")
    variantes = {
        "límites": base.replace("limites:", "límites:"),
        "Limites": base.replace("limites:", "Limites:"),
        "límites descompuesto": base.replace("limites:", "límites:"),
        "verificación": base.replace("verificacion:", "verificación:"),
        "árbol": base.replace("arbol:", "árbol:"),
        "Estado": base.replace("estado:", "Estado:"),
    }
    for etiqueta, mensaje in variantes.items():
        campos, errores = W.parsear_resultado(mensaje)
        assert errores == [], (etiqueta, errores)
        assert campos["limites"] == ["no cubre Windows"], (etiqueta, campos)
        assert campos["verificacion"] == ["python -m unittest: 12 pasan, 0 fallan"], (etiqueta, campos)
        assert campos["estado"] == "ok" and campos["arbol"] == "sucio (B.cs, 1 hunk)", (etiqueta, campos)
    _, errores = W.parsear_resultado(base.replace("limites:", "limitaciones:"))
    assert any("limites" in e for e in errores), "un nombre que no es campo sigue sin contar: %r" % errores


def test_f2_una_vineta_de_lista_que_empieza_con_un_nombre_de_campo_no_lo_pisa():
    campos, errores = W.parsear_resultado(resultado("ok", limites="- estado: no cubre el caso de error\n- regla: no probó T-12"))
    assert errores == [] and campos["estado"] == "ok" and campos["regla"] == "ninguna", (campos, errores)
    assert campos["limites"] == ["estado: no cubre el caso de error", "regla: no probó T-12"], campos
    campos, errores = W.parsear_resultado(resultado("ok", verificacion="- arbol: git status sin cambios ajenos"))
    assert errores == [] and campos["arbol"] == "sucio (B.cs, 1 hunk)", (campos, errores)
    assert campos["verificacion"] == ["arbol: git status sin cambios ajenos"], campos
    campos, errores = W.parsear_resultado("## Resultado\n- estado: ok\n- regla: ninguna\n- intento: ninguno\n- presupuesto: B.cs 10\n"
                                          "- reales: x\n- arbol: sin cambios\n- verificacion:\n  - cmd: ok\n- limites:\n  - no cubre Windows\n")
    assert errores == [] and campos["verificacion"] == ["cmd: ok"] and campos["limites"] == ["no cubre Windows"], (campos, errores)


def test_f4_otras_formas_de_nada_tampoco_valen_como_limite():
    for nada in ("- n/a", "- N/A", "- na", "- nada", "- Nada.", "- none", "- ningún límite", "- Ningun limite", "- (ninguno)",
                 "- [ninguna]", "- no aplica", "- sin límites", "- Sin limite"):
        _, errores = W.parsear_resultado(resultado(limites=nada))
        assert any("limites" in e for e in errores), (nada, errores)
    for real in ("- n/a en Windows: no se probó", "- nada cubre la migración de datos", "- no aplica a la capa web, no se corrió"):
        _, errores = W.parsear_resultado(resultado(limites=real))
        assert errores == [], (real, errores)
    _, errores = W.parsear_resultado(resultado(limites="- n/a\n- no cubre datos reales"))
    assert errores == [], "un límite real junto a una forma de nada vale: %r" % errores


def test_la_plantilla_es_un_bloque_resultado_que_no_valida():
    assert W.PLANTILLA.startswith("## Resultado\n"), W.PLANTILLA[:20]
    assert W.PLANTILLA.endswith("\nlimites:\n- <qué no demuestra la verificación>"), W.PLANTILLA[-80:]
    for campo in ("estado", "regla", "intento", "presupuesto", "reales", "arbol", "verificacion", "limites"):
        assert "\n%s:" % campo in W.PLANTILLA, campo
    assert W.parsear_resultado(W.PLANTILLA)[1] != [], "copiar la plantilla sin completar no valida"


def test_lineas_reales_trackeado_nuevo_y_fuera_de_repo():
    with temporal() as base:
        repo, archivo, inst = escenario(base, extra={"Core/A/Nuevo.cs": "uno\ndos\ntres\n"})
        fuera = escribir(base, "suelto/x.txt", "hola\n")
        datos = W.lineas_reales([archivo, repo / "Core" / "A" / "Nuevo.cs", fuera, repo / "Core" / "A" / "Borrado.cs"])
        por = {Path(d["ruta"]).name: d for d in datos}
        assert "B.cs" in por and (por["B.cs"]["agregadas"], por["B.cs"]["quitadas"]) == (2, 1), por.get("B.cs")
        assert por["B.cs"]["relativa"] == "Core/A/B.cs", por["B.cs"]
        assert "Nuevo.cs" in por and (por["Nuevo.cs"]["agregadas"], por["Nuevo.cs"]["quitadas"]) == (3, 0), por.get("Nuevo.cs")
        assert "x.txt" not in por and "Borrado.cs" not in por, sorted(por)
        if sys.platform != "darwin":
            print("      (sin otras mayúsculas fuera de macOS: esa parte se omite)")
            return
        en_mayusculas = W.lineas_reales([repo.parent / repo.name.upper() / "CORE" / "A" / "b.CS"])
        assert [(d["relativa"], d["agregadas"], d["quitadas"]) for d in en_mayusculas] == [("Core/A/B.cs", 2, 1)], en_mayusculas


def test_lineas_reales_nunca_tocan_el_indice_ni_el_working_tree():
    with temporal() as base:
        repo, archivo, inst = escenario(base, extra={"Core/A/Nuevo.cs": "uno\ndos\n"})
        indice = repo / ".git" / "index"
        antes_indice = indice.read_bytes()
        antes_stage = git(repo, "ls-files", "--stage")
        antes_estado = git(repo, "status", "--porcelain")
        antes_texto = archivo.read_bytes()
        entorno = dict(os.environ)
        os.environ["GIT_INDEX_FILE"] = str(base / "indice-ajeno")
        os.environ["GIT_DIR"] = str(base / "ajeno.git")
        try:
            datos = W.lineas_reales([archivo, repo / "Core" / "A" / "Nuevo.cs"])
        finally:
            os.environ.clear()
            os.environ.update(entorno)
        assert len(datos) == 2, "con GIT_INDEX_FILE y GIT_DIR heredados igual mide el repo del archivo: %r" % datos
        assert indice.read_bytes() == antes_indice
        assert git(repo, "ls-files", "--stage") == antes_stage
        assert git(repo, "status", "--porcelain") == antes_estado
        assert archivo.read_bytes() == antes_texto
        assert not (base / "indice-ajeno").exists()


def test_bloquea_una_vez_con_todo_junto_y_las_lineas_reales():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios", verificacion="- python -m unittest")), inst)
        razon = bloqueo(o)
        assert c == 0 and e == b"" and razon is not None, (c, o, e)
        assert "- Core/A/B.cs, línea " in razon and "(T-02)" in razon, razon
        assert "está mal" in razon, razon
        assert "+2" in razon and "-1" in razon, razon
        assert "arbol" in razon and "verificacion" in razon, razon
        assert W.PLANTILLA in razon
        assert "Edit" in razon or "corrige" in razon.lower()
        est = estado_escrito(inst)
        assert est is not None
        assert est["agent_type"] == "writer-web" and est["stop_hook_active"] is False, est
        assert est["formato_ok"] is False and est["archivos"] == [str(archivo)], est
        assert [b["id"] for b in est["bloqueos"]] == ["T-02"], est["bloqueos"]
        assert [(n["relativa"], n["agregadas"], n["quitadas"]) for n in est["numstat"]] == [("Core/A/B.cs", 2, 1)], est["numstat"]


RENOMBRE_DEL_WRITER = ("Si el arreglo es renombrar o mover un archivo, no reintentes: el guard de los writers no te deja (ni `git mv` "
                       "ni `mv`). Cierra con `estado: partial` y nombra el renombre (de → a), para que lo haga el orquestador.")


def test_con_bloqueos_la_razon_dice_que_un_renombre_no_se_reintenta_y_sin_bloqueos_no():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios", verificacion="- python -m unittest")), inst)
        razon = bloqueo(o)
        assert c == 0 and e == b"" and razon is not None, (c, o, e)
        lineas = razon.split("\n")
        i = lineas.index("Chequeos de capa en bloqueo (corrígelos con Edit o Write; es tu única corrección):")
        assert lineas[i + 1].startswith("- Core/A/B.cs, línea ") and lineas[i + 1].endswith("(T-02)"), lineas
        assert lineas[i + 2] == RENOMBRE_DEL_WRITER and razon.count("renombr") == 2, lineas
        assert lineas[i + 3] == "Formato del cierre:", lineas
    with temporal() as base:
        inst = instancia(base)
        t = transcript(base, [("Read", {"file_path": "C:/x/a.cs"})])
        razon = bloqueo(correr(evento(t, "Listo."), inst)[1])
        assert razon is not None and razon.startswith("writer-stop: todavía no puedes cerrar."), razon
        assert "Chequeos de capa en bloqueo" not in razon and "renombr" not in razon, razon


def test_con_cientos_de_bloqueos_la_razon_muestra_veinte_y_el_total_y_el_sidecar_los_guarda_todos():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        with open(archivo, "a", encoding="utf-8") as f:
            f.write("x = MALO BLOQ;\n" * 60)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        lineas = bloqueo(correr(evento(t, resultado("ok")), inst)[1]).split("\n")
        i = lineas.index("Chequeos de capa en bloqueo (corrígelos con Edit o Write; es tu única corrección):")
        assert all(linea.startswith("- Core/A/B.cs, línea ") and linea.endswith("(T-02)") for linea in lineas[i + 1:i + 21]), lineas
        guardados = len(estado_escrito(inst)["bloqueos"])
        assert guardados >= 60 and lineas[i + 21] == "- y %d más; en total, T-02: %d" % (guardados - 20, guardados), (guardados, lineas[i + 21])


STUB_POR_REGLA = '''import types


def _con(ctx, marca, id_):
    return [{"id": id_, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": marca, "mensaje": "regla " + id_}
            for n, t in ctx["agregadas"] if marca in t]


def t_20(ctx):
    raise RuntimeError("boom")


def t_21(ctx):
    return _con(ctx, "DOS", "T-21")


REGLAS = (
    types.SimpleNamespace(id="T-20", sembrado="x = UNO;", verificar=t_20),
    types.SimpleNamespace(id="T-21", sembrado="x = DOS;", verificar=t_21),
)


def verificar(ctx):
    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]
'''
STUB_MAL_FORMADO = "def verificar(ctx):\n    return [{'id': 'T-02', 'modo': 'aviso'}]\n"


SIN_CORRER = "Reglas de capa que no corrieron (no las arregles: dilo en `limites:`):"


def sin_correr_de(razon):
    lineas = (razon or "").split("\n")
    if SIN_CORRER not in lineas:
        return []
    desde = lineas.index(SIN_CORRER) + 1
    return lineas[desde:next(i for i in range(desde, len(lineas)) if not lineas[i].startswith("- "))]


def test_con_la_capa_rota_el_writer_no_da_otra_vuelta_solo_por_eso_y_si_la_da_lo_lista():
    rotos = ((STUB_EXPLOTA, "SystemExit: 7)"), ("import paquete_que_no_esta\n" + STUB_MALO, "ModuleNotFoundError: "),
             (STUB_MALO + "<<<<<<< HEAD\nA = 1\n=======\nA = 2\n>>>>>>> otra\n", "SyntaxError: "))
    for modulo, error in rotos:
        with temporal() as base:
            repo, archivo, inst = escenario(base, modulo=modulo, extra={"generado/G.cs": "y = MALO BLOQ;\n", ".gitignore": "generado/\n"})
            t = transcript(base, [("Edit", {"file_path": str(archivo)}), ("Write", {"file_path": str(repo / "generado" / "G.cs")})])
            assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "no lo puede arreglar, y la edición ya se lo dijo"
            [interno] = estado_escrito(inst)["errores_internos"]
            dicho = "las reglas de la capa web no corren: .claude/reglas/verificar_web.py falló (" + error
            assert interno.startswith("%s: %s" % (archivo, dicho)), interno
            razon = bloqueo(correr(evento(t, "Listo."), inst)[1])
            [linea] = sin_correr_de(razon)
            assert linea.startswith("- Core/A/B.cs: " + dicho) and "Formato del cierre:" in razon, razon


def test_la_falla_de_una_regla_de_la_forma_por_regla_queda_en_errores_internos_y_su_hermana_sigue():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a // UNO\nb // DOS\n", modulo=STUB_POR_REGLA)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "sin calibrar, T-21 solo avisa"
        est = estado_escrito(inst)
        assert [a["id"] for a in est["avisos"]] == ["T-21"] and est["bloqueos"] == [], est
        assert est["errores_internos"] == ["%s: .claude/reglas/verificar_web.py falló en la regla T-20 (RuntimeError: boom)" % archivo], \
            est["errores_internos"]


def test_un_hallazgo_mal_formado_de_la_forma_vieja_queda_en_errores_internos_sin_cambiar_la_decision():
    with temporal() as base:
        repo, archivo, inst = escenario(base, modulo=STUB_MAL_FORMADO)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est["avisos"] == [] and est["bloqueos"] == [], est
        assert est["errores_internos"] == ["%s: .claude/reglas/verificar_web.py devolvió un hallazgo mal formado" % archivo], \
            est["errores_internos"]


def test_un_archivo_que_git_ignora_no_frena_el_cierre_como_no_frena_la_edicion():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nB\nc\n", extra={"generado/G.cs": "y = MALO BLOQ;\n", ".gitignore": "generado/\n"})
        ignorado = repo / "generado" / "G.cs"
        t = transcript(base, [("Edit", {"file_path": str(archivo)}), ("Write", {"file_path": str(ignorado)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est["bloqueos"] == [] and est["archivos"] == [str(archivo), str(ignorado)], est
        escribir(repo, "Core/A/B.cs", "a\nB\nc\ny = MALO BLOQ;\n")
        assert "Core/A/B.cs" in bloqueo(correr(evento(t, resultado("ok")), inst)[1]), "control: el versionado frena"


def test_un_bloqueo_sin_calibrar_no_frena_y_queda_en_los_avisos_con_el_motivo():
    with temporal() as base:
        repo, archivo, inst = escenario(base, calibrada=False)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "sin calibrar, el bloqueo no frena el cierre"
        est = estado_escrito(inst)
        assert est["bloqueos"] == [] and [a["id"] for a in est["avisos"]] == ["T-02"], est
        config = W._verificar_capa().config_loader.cargar(inst)
        bloqueos, avisos, internos, sin_correr, sin_freno = W._chequear([str(archivo)], config, None)
        assert (bloqueos, len(avisos), internos, sin_correr, sin_freno) == ([], 1, [], {}, []), (bloqueos, avisos, internos, sin_correr, sin_freno)
        assert avisos[0]["texto"] == "- Core/A/B.cs, línea 4, «MALO»: está mal → así (T-02)", avisos[0]["texto"]


def test_con_stop_hook_active_deja_pasar_y_escribe_la_verdad():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Write", {"file_path": str(archivo)})])
        e = evento(t, resultado("blocked", regla="T-02", intento="no pude", arbol="sucio (B.cs, 1 hunk)"))
        assert bloqueo(correr(e, inst)[1]) is not None, "el primer stop bloquea"
        assert correr(dict(e, stop_hook_active=True), inst) == SILENCIO, "el segundo stop deja pasar aunque siga el bloqueo"
        est = estado_escrito(inst)
        assert est is not None and est["stop_hook_active"] is True, est
        assert est["formato_ok"] is True and [b["id"] for b in est["bloqueos"]] == ["T-02"], est
        assert est["resultado"]["estado"] == "blocked", est["resultado"]


def test_un_writer_de_la_plantilla_1_sin_limites_se_come_un_bloqueo_y_el_segundo_cierre_pasa():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nB\nc\nlimpio\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        e = evento(t, resultado("ok", limites=None))
        razon = bloqueo(correr(e, inst)[1])
        assert razon is not None and "limites" in razon and "\nlimites:\n" in razon, razon
        assert "verificacion" not in razon.split("Cierra con este bloque")[0], "solo falta limites: %s" % razon
        assert correr(dict(e, stop_hook_active=True), inst) == SILENCIO, "el segundo cierre pasa aunque siga sin limites"
        est = estado_escrito(inst)
        assert est["formato_ok"] is False and est["resultado"]["limites"] == [], est
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "con limites cierra a la primera"


def test_todo_en_orden_deja_pasar_en_silencio_y_deja_el_estado():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nB\nc\nlimpio\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est and est["formato_ok"] is True and est["bloqueos"] == [] and est["stop_hook_active"] is False, est
        escribir(repo, "Core/A/B.cs", "a\nB\nc\ny = MALO;\n")
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "un aviso no bloquea"
        est = estado_escrito(inst)
        assert est and est["bloqueos"] == [] and [a["id"] for a in est["avisos"]] == ["T-02"], est


def test_solo_el_formato_tambien_bloquea_y_sin_archivos_no_mide_nada():
    with temporal() as base:
        inst = instancia(base)
        t = transcript(base, [("Read", {"file_path": "C:/x/a.cs"})])
        razon = bloqueo(correr(evento(t, "Listo."), inst)[1])
        assert razon is not None and "## Resultado" in razon and W.PLANTILLA in razon, razon
        assert "reales" not in razon.split(W.PLANTILLA)[0].lower().replace("`reales:`", ""), "sin archivos no hay lineas reales"
        assert correr(evento(t, resultado("ok", arbol="sin cambios")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est and est["archivos"] == [] and est["numstat"] == [], est


def test_arbol_sin_cambios_con_lineas_reales_es_incoherente():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nB\nc\nlimpio\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        razon = bloqueo(correr(evento(t, resultado("ok", arbol="sin cambios")), inst)[1])
        assert razon is not None and "arbol" in razon and "sin cambios" in razon, razon
        assert "+2" in razon, razon


def test_ids_invalidos_o_ausentes_callan_y_no_escriben():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        for sesion, agente in (("../fuera", "a1"), ("s1", "a/b"), ("s1", "a.b"), ("", "a1"), ("s1", ""), (None, "a1"), ("s1", None), (7, "a1")):
            assert correr(evento(t, "Listo.", sesion=sesion, agente=agente), inst) == SILENCIO, (sesion, agente)
        assert not (inst / ".claude" / "estado").exists() and not (base / "fuera").exists()


def test_otros_eventos_y_basura_callan():
    with temporal() as base:
        inst = instancia(base)
        for caso in ({"hook_event_name": "Stop", "session_id": "s1", "agent_id": "a1"}, {"hook_event_name": "PostToolUse"},
                     {"hook_event_name": "PreToolUse", "agent_type": "writer-web", "session_id": "s1", "agent_id": "a1"},
                     {}, [], "no es json", None, 5, b"\xff"):
            assert correr(caso, inst) == SILENCIO, caso
        estado = inst / ".claude" / "estado"
        assert [p.name for p in estado.iterdir()] == ["fallas-de-hooks.jsonl"], "la basura solo deja su falla anotada"
        anotadas = [json.loads(linea)["hook"] for linea in (estado / "fallas-de-hooks.jsonl").read_bytes().splitlines()]
        assert anotadas == ["writer_stop", "writer_stop"], anotadas


def test_falla_abierto_ante_cualquier_error_interno():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        original = W.archivos_tocados
        try:
            W.archivos_tocados = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
            assert correr(evento(t, "Listo."), inst) == SILENCIO, "un error interno: exit 0 en silencio"
        finally:
            W.archivos_tocados = original
        assert correr(evento(base / "no" / "existe.jsonl", "Listo."), inst)[0] == 0, "transcript ilegible no lanza"


def test_la_compuerta_mide_con_el_dispatcher_real_y_una_capa_sin_modulo():
    with temporal() as base:
        repo, archivo, inst = escenario(base, modulo=None)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est["bloqueos"] == [] and est["avisos"] == [] and est["errores_internos"] == [], est


def test_main_lee_stdin_y_falla_abierto():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        e = evento(t, "Listo.", sesion="smain", agente="amain")
        r = hook(json.dumps(e).encode("utf-8"), inst)
        salida = r.stdout.decode("ascii", errors="replace")
        assert r.returncode == 0 and r.stderr == b"" and bloqueo(salida) is not None, r
        assert all(b < 128 for b in r.stdout), "stdout es ASCII puro (JSON escapado)"
        assert estado_escrito(inst, "smain", "amain") is not None, "main escribio el estado en la instancia"
    r = hook(b"\xff\xfe basura")
    assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
    r = hook(b"")
    assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r


def test_b1_lineas_reales_no_reescribe_la_cache_de_stat_del_indice():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        git(repo, "stash", "-q")
        git(repo, "update-index", "--refresh")
        git(repo, "stash", "pop", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "cambio")
        git(repo, "update-index", "--refresh")
        time.sleep(1.2)
        os.utime(archivo, None)
        indice = repo / ".git" / "index"
        antes = indice.read_bytes()
        datos = W.lineas_reales([archivo])
        assert len(datos) == 1 and (datos[0]["agregadas"], datos[0]["quitadas"]) == (0, 0), datos
        assert indice.read_bytes() == antes, "el .git/index quedo byte a byte igual con el archivo stat-sucio"


def test_e1_el_estado_se_escribe_aunque_no_cargue_verificar_capa():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        original = W._verificar_capa
        try:
            W._verificar_capa = lambda: (_ for _ in ()).throw(ImportError("no carga"))
            r = correr(evento(t, resultado("ok"), activo=True), inst)
        finally:
            W._verificar_capa = original
        assert r == SILENCIO, r
        e = estado_escrito(inst)
        assert e is not None, "el sidecar existe igual"
        assert e["archivos"] == [str(archivo)] and e["stop_hook_active"] is True and e["agent_type"] == "writer-web", e
        assert e["errores_internos"] and "no carga" in " ".join(e["errores_internos"]), e["errores_internos"]


def test_e1_el_estado_se_escribe_aunque_las_lineas_reales_revienten():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        original = W.lineas_reales
        try:
            W.lineas_reales = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom git"))
            r = correr(evento(t, resultado("ok")), inst)
        finally:
            W.lineas_reales = original
        assert r == SILENCIO, "falla abierto y sin bloquear sin poder explicarlo: %r" % (r,)
        e = estado_escrito(inst)
        assert e is not None and e["archivos"] == [str(archivo)], e
        assert "boom git" in " ".join(e["errores_internos"]), e["errores_internos"]


def test_e1_un_error_fuera_de_las_etapas_deja_el_sidecar_parcial():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        original = W.lineas_reales
        try:
            W.lineas_reales = lambda *a, **k: [{"relativa": "x", "agregadas": "x", "quitadas": 0}]
            r = correr(evento(t, resultado("ok")), inst)
        finally:
            W.lineas_reales = original
        assert r == SILENCIO, r
        e = estado_escrito(inst)
        assert e is not None and e["archivos"] == [str(archivo)] and e["formato_ok"] is None, e


def tocar(inst, archivo, herramienta="Edit", sesion="sesion1", agente="a1b2"):
    e = {"hook_event_name": "PreToolUse", "tool_name": herramienta, "session_id": sesion, "agent_id": agente,
         "agent_type": "writer-web", "cwd": str(inst), "tool_input": {"file_path": str(archivo)}}
    return W._guardia().correr(e, raiz=str(inst))


def carpeta_de_fotos(inst, sesion="sesion1", agente="a1b2"):
    return Path(W._guardia().carpeta_fotos(str(inst), sesion, agente))


def numstat_de(est):
    return [(n["relativa"], n["agregadas"], n["quitadas"], n.get("base")) for n in (est or {}).get("numstat", [])]


def test_s9_un_archivo_sucio_antes_del_writer_cuenta_solo_lo_del_writer():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\nSUCIO 1\nSUCIO 2\nSUCIO 3\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert tocar(inst, archivo) == SILENCIO, "el primer toque no bloquea"
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nSUCIO 1\nSUCIO 2\nSUCIO 3\nlo del writer\n")
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 1, 0, "foto")], numstat_de(estado_escrito(inst))
        razon = bloqueo(o) or ""
        assert "+1 -0" in razon and "contra HEAD" not in razon, razon
        assert W.lineas_reales([archivo])[0]["agregadas"] == 4, "contra HEAD seria +4 (control positivo del instrumento)"


def test_s9_un_archivo_nuevo_cuenta_todo_como_agregado_con_su_marca():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        nuevo = repo / "Core" / "A" / "Nuevo.cs"
        t = transcript(base, [("Write", {"file_path": str(nuevo)})])
        assert tocar(inst, nuevo, "Write") == SILENCIO
        escribir(repo, "Core/A/Nuevo.cs", "uno\ndos\ntres\n")
        correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert numstat_de(estado_escrito(inst)) == [("Core/A/Nuevo.cs", 3, 0, "nuevo")], numstat_de(estado_escrito(inst))


def test_s9_un_archivo_sin_foto_cae_a_head_con_su_marca_visible():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        est = estado_escrito(inst) or {}
        assert numstat_de(est) == [("Core/A/B.cs", 2, 1, "HEAD")], numstat_de(est)
        assert "contra HEAD: sin foto" in (bloqueo(o) or ""), bloqueo(o)
        assert est.get("errores_internos") == [], est.get("errores_internos")


def test_s9_si_la_foto_no_se_pudo_escribir_el_edit_pasa_y_la_compuerta_cae_a_head():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        tapon = carpeta_de_fotos(inst)
        tapon.parent.mkdir(parents=True)
        tapon.write_text("x", encoding="utf-8")
        assert tocar(inst, archivo) == SILENCIO, "el Edit no se bloquea si el guard no puede escribir la foto"
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 2, 1, "HEAD")], numstat_de(estado_escrito(inst))
        assert "contra HEAD: sin foto" in (bloqueo(o) or "")


def test_s9_un_archivo_de_mas_de_8_mb_no_tiene_foto_y_cae_a_head():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        grande = escribir(repo, "Core/A/Grande.cs", b"x\n" * (W._guardia().MAX_FOTO // 2 + 1))
        t = transcript(base, [("Edit", {"file_path": str(grande)})])
        assert tocar(inst, grande) == SILENCIO
        carpeta = carpeta_de_fotos(inst)
        assert not carpeta.is_dir() or not any(carpeta.iterdir()), "el guard no saca foto de un archivo de mas de 8 MB"
        escribir(repo, "Core/A/Grande.cs", b"x\n" * (W._guardia().MAX_FOTO // 2 + 1) + b"y\n")
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert numstat_de(estado_escrito(inst)) == [("Core/A/Grande.cs", W._guardia().MAX_FOTO // 2 + 2, 0, "HEAD")], numstat_de(estado_escrito(inst))
        assert "Core/A/Grande.cs" in (bloqueo(o) or "") and "contra HEAD: sin foto" in (bloqueo(o) or "")


def test_s9_la_segunda_foto_no_pisa_la_primera_al_contar():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)}), ("Edit", {"file_path": str(archivo)})])
        tocar(inst, archivo)
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nprimera\n")
        tocar(inst, archivo)
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nprimera\nsegunda\n")
        correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 2, 0, "foto")], numstat_de(estado_escrito(inst))


@contextlib.contextmanager
def config_de_git(base, autocrlf):
    archivo = escribir(base, "gitconfig-%s" % autocrlf, "[core]\n\tautocrlf = %s\n" % autocrlf)
    previo = {k: os.environ.get(k) for k in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")}
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(archivo))
    try:
        yield
    finally:
        for k, v in previo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_s9_lf_a_crlf_no_infla_ni_dispara_sin_foto():
    for autocrlf in ("false", "true"):
        with temporal() as base:
            repo, archivo, inst = escenario(base, nuevo_texto="l1\nl2\nl3\nl4\n")
            t = transcript(base, [("Edit", {"file_path": str(archivo)})])
            tocar(inst, archivo)
            escribir(repo, "Core/A/B.cs", "l1\nl2\nCAMBIO REAL\nl4\n")
            archivo.write_bytes(archivo.read_bytes().replace(b"\n", b"\r\n"))
            with config_de_git(base, autocrlf):
                correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
            assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 1, 1, "foto")], (autocrlf, numstat_de(estado_escrito(inst)))


def _hooks_del_plugin():
    datos = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    for evento_, grupos in datos["hooks"].items():
        for grupo in grupos:
            for h in grupo["hooks"]:
                _, _, _, _, script, *resto = h["command"].split()
                yield evento_, grupo.get("matcher") or "", dict(h, args=["${CLAUDE_PLUGIN_ROOT}/scripts/" + script, *resto])


def test_s21_hooks_json_cablea_el_guard_y_la_compuerta():
    guard = [(e, m, h) for e, m, h in _hooks_del_plugin()
             if h["args"][0] == "${CLAUDE_PLUGIN_ROOT}/scripts/despachar.py" and "writer_guard" in h["args"][1:]]
    assert {e for e, _, _ in guard} == {"PreToolUse"} and {h["timeout"] for _, _, h in guard} == {30}, guard
    assert {nombre for _, m, _ in guard for nombre in m.split("|")} == {"Bash", "PowerShell", "Edit", "Write"}, guard
    stop = [(e, m, h) for e, m, h in _hooks_del_plugin() if h["args"][0] == "${CLAUDE_PLUGIN_ROOT}/scripts/writer_stop.py"]
    assert len(stop) == 1 and stop[0][0] == "SubagentStop", stop
    evento_, matcher, h = stop[0]
    assert h["type"] == "command" and h["command"].startswith('. "${CLAUDE_PLUGIN_ROOT}/scripts/odd-python" && odd_python ') and "onFailure" not in h, h
    assert (h["timeout"], plazo_de(h["args"][1:])) == (60, 50), h
    assert plazo_de(h["args"][1:]) <= h["timeout"] - 2, h


def test_el_matcher_de_subagent_stop_es_la_regex_de_los_writers():
    stop = [m for e, m, h in _hooks_del_plugin() if h["args"][0] == "${CLAUDE_PLUGIN_ROOT}/scripts/writer_stop.py"]
    assert stop == ["^%s$" % convencion.WRITER_RE.pattern], stop
    nombres = ("writer-sql", "writer-web", "writer-a-b", "writer-9", "writer-x-", "writer-", "writer-Web", "Writer-web",
               "xwriter-web", "writer--x", "writer-web ", "revisor-web", "odd-ws:writer-web", "writer_web", "Explore")
    for nombre in nombres:
        assert (re.search(stop[0], nombre) is not None) == convencion.es_writer(nombre), nombre


def test_b_las_fotos_se_borran_al_dejar_cerrar_y_se_conservan_al_bloquear():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        tocar(inst, archivo)
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpio\n")
        carpeta = carpeta_de_fotos(inst)
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert bloqueo(o) is not None and carpeta.is_dir(), "si bloquea, el writer sigue y la carpeta de fotos queda"
        c, o, e = correr(evento(t, resultado("ok", arbol="sin cambios"), activo=True), inst)
        assert o == "" and not carpeta.exists(), "con stop_hook_active deja cerrar y borra las fotos: %r" % o
        assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 1, 0, "foto")], numstat_de(estado_escrito(inst))
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\n")
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        tocar(inst, archivo)
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpio\n")
        carpeta = carpeta_de_fotos(inst)
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        assert not carpeta.exists(), "al dejar cerrar se borran las fotos de ese agente"
        assert numstat_de(estado_escrito(inst)) == [("Core/A/B.cs", 1, 0, "foto")], "el sidecar se queda, con su numstat"


def _bash(comando, herramienta="Bash"):
    return (herramienta, {"command": comando})


def test_s14_lo_escrito_por_bash_va_al_sidecar_como_informacion():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        sal = (base / "salida.txt").as_posix()
        otro = (base / "otro.txt").as_posix()
        solo_edit = transcript(base, [("Edit", {"file_path": str(archivo)})], nombre="a.jsonl")
        con_bash = transcript(base, [("Edit", {"file_path": str(archivo)}), _bash("sed -i s/a/b/ " + sal), _bash("cat " + otro),
                                     _bash("Set-Content " + otro + " x", "PowerShell"), _bash("grep -r x ."), ("Read", {"file_path": "x"})], nombre="b.jsonl")
        r1 = correr(evento(solo_edit, resultado("ok"), sesion="s1"), inst)
        r2 = correr(evento(con_bash, resultado("ok"), sesion="s2"), inst)
        e1, e2 = estado_escrito(inst, "s1"), estado_escrito(inst, "s2")
        assert e1["escritos_por_bash"] == [], e1["escritos_por_bash"]
        assert e2["escritos_por_bash"] == [sal, otro], e2["escritos_por_bash"]
        assert str(archivo) not in e2["escritos_por_bash"]
        assert r1 == r2, (r1, r2)
        for campo in ("numstat", "archivos", "bloqueos", "avisos", "formato_ok", "formato_errores", "resultado"):
            assert e1[campo] == e2[campo], campo
        assert e2["errores_internos"] == [], e2["errores_internos"]


def test_s14_un_cat_no_aparece_y_lo_repetido_no_se_duplica():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        sal = (base / "salida.txt").as_posix()
        t = transcript(base, [_bash("cat " + sal), _bash("echo a > " + sal), _bash("echo b >> " + sal)])
        correr(evento(t, resultado("ok", arbol="sin cambios")), inst)
        assert estado_escrito(inst)["escritos_por_bash"] == [sal], estado_escrito(inst)["escritos_por_bash"]


def test_s14_un_parser_roto_falla_abierto_y_no_cambia_la_decision():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        sal = (base / "salida.txt").as_posix()
        t = transcript(base, [("Edit", {"file_path": str(archivo)}), _bash("sed -i s/a/b/ " + sal)])
        normal = correr(evento(t, resultado("ok"), sesion="s1"), inst)
        guardia = W._guardia()
        original = guardia.destinos
        try:
            guardia.destinos = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("parser roto"))
            roto = correr(evento(t, resultado("ok"), sesion="s2"), inst)
        finally:
            guardia.destinos = original
        assert roto == normal and bloqueo(roto[1]) is not None, "bloquea igual con el parser roto"
        e = estado_escrito(inst, "s2")
        assert e["escritos_por_bash"] == [] and any("parser roto" in x for x in e["errores_internos"]), e
        assert e["numstat"] == estado_escrito(inst, "s1")["numstat"]
        original_guardia = W._guardia
        try:
            W._guardia = lambda: (_ for _ in ()).throw(ImportError("no carga"))
            sin_carga = correr(evento(t, resultado("ok"), sesion="s3"), inst)
        finally:
            W._guardia = original_guardia
        assert bloqueo(sin_carga[1]) is not None, "si el guard no carga, tampoco cambia el bloqueo"
        e3 = estado_escrito(inst, "s3")
        assert e3["escritos_por_bash"] == [] and any("no carga" in x for x in e3["errores_internos"]), e3
        assert numstat_de(e3) == [("Core/A/B.cs", 2, 1, "HEAD")], numstat_de(e3)


def test_s14_transcript_ilegible_o_sin_bash_da_vacio():
    with temporal() as base:
        assert escritos(base / "no" / "existe.jsonl") == [] and escritos(None) == []
        t = transcript(base, [("Read", {"file_path": "x"}), ("Bash", {"command": 5}), ("Bash", {})])
        assert escritos(t) == []


def test_u6d_lo_escrito_por_bash_se_lee_con_el_escape_de_su_herramienta():
    with temporal() as base:
        unida = (base / "dos palabras" / "x.txt").as_posix()
        barra = "cp a.txt " + unida.replace(" ", "\\ ")
        grave = "Copy-Item a.txt " + unida.replace(" ", "` ")
        fallos = []
        for k, (uso, une) in enumerate(((_bash(barra), True), (_bash(barra, "PowerShell"), False),
                                         (_bash(grave, "PowerShell"), True), (_bash(grave), False))):
            vistos = escritos(transcript(base, [uso], nombre="u%d.jsonl" % k))
            if (unida in vistos) != une:
                fallos.append("%s en %s: %r" % (uso[1]["command"], uso[0], vistos))
        assert not fallos, "\n".join(fallos)


def test_p3_sin_instancia_calla_y_con_la_config_rota_deja_cerrar_y_lo_anota():
    with temporal() as base:
        repo, archivo, _ = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        suelta = base / "suelta"
        suelta.mkdir()
        assert correr(evento(t, "Listo."), suelta) == SILENCIO, "sin instancia"
        assert not (suelta / ".claude").exists() and not (base / ".claude").exists()
        rota = base / "rota"
        escribir(rota, "workspace.config.json", "{no es json")
        assert correr(evento(t, "Listo."), rota) == SILENCIO, "con la config rota"
        escribir(rota, "workspace.config.json", json.dumps({"schema_version": 99, "repos": {}, "layers": {}}))
        assert correr(evento(t, "Listo."), rota) == SILENCIO, "con una version que no entiende"
        no_se_lee, de_otra_version = mensajes_anotados(rota)
        assert "workspace.config.json no se puede leer" in no_se_lee and de_otra_version.startswith("schema_version 99 "), mensajes_anotados(rota)
        assert not (rota / convencion.ESTADO_WRITERS).exists()


def test_p5_el_sidecar_va_al_estado_de_los_writers_de_la_instancia():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        sub = inst / "tickets" / "T-1"
        sub.mkdir(parents=True)
        assert bloqueo(correr(evento(t, "Listo."), sub)[1]) is not None, "la raiz se busca subiendo desde el inicio de la sesion"
        assert (inst / convencion.ESTADO_WRITERS / "sesion1" / "a1b2.json").is_file()
        assert not (sub / ".claude").exists()


def _tres_archivos(base, modulo):
    repo = repo_web(base, {"Core/A.cs": "a\n", "Core/B.cs": "b\n", "Core/C.cs": "c\n"})
    archivos = [escribir(repo, "Core/%s.cs" % n, "%s\nnuevo\n" % n.lower()) for n in "ABC"]
    inst = instancia(base, modulo)
    return archivos, inst, transcript(base, [("Edit", {"file_path": str(a)}) for a in archivos])


def test_r4_una_verificacion_que_agota_el_plazo_no_tumba_la_compuerta():
    with temporal() as base:
        archivos, inst, t = _tres_archivos(base, STUB_RAPIDO)
        antes = time.monotonic()
        correr(evento(t, "Listo."), inst, plazo=60)
        referencia = time.monotonic() - antes
        plazo = referencia + 3
        escribir(inst, convencion.chequeo("web"), STUB_LENTO)
        antes = time.monotonic()
        c, o, e = correr(evento(t, "Listo."), inst, plazo=plazo)
        duracion = time.monotonic() - antes
        margen = tope_con_carga(2, referencia)
        assert duracion < plazo + margen, ("la compuerta responde dentro del plazo mas el margen de P6, que escala con la carga: %.2f s con "
                                           "un plazo de %.2f s (3 s mas lo que tarda con una verificacion rapida) y un margen de %.2f s"
                                           % (duracion, plazo, margen))
        assert c == 0 and e == b"" and bloqueo(o) is not None, (c, o, e)
        est = estado_escrito(inst)
        assert sorted(n["relativa"] for n in est["numstat"]) == ["Core/A.cs", "Core/B.cs", "Core/C.cs"], est["numstat"]
        assert est["errores_internos"] == ["%s: no alcanzó el tiempo" % archivo for archivo in archivos[1:]], est["errores_internos"]
        assert sin_correr_de(bloqueo(o)) == ["- Core/B.cs y Core/C.cs: no alcanzó el tiempo"], o
        razon = bloqueo(correr(evento(t, resultado("ok")), inst, plazo=plazo)[1])
        assert "Formato del cierre:" not in razon and sin_correr_de(razon) == ["- Core/B.cs y Core/C.cs: no alcanzó el tiempo"], (
            "el tiempo pasa poco: vale una vuelta aunque sea lo único", razon)


def test_r4_main_lee_el_plazo_y_responde_antes_del_timeout():
    with temporal() as base:
        archivos, inst, t = _tres_archivos(base, STUB_RAPIDO)
        entrada = json.dumps(evento(t, "Listo.")).encode("utf-8")
        duraciones = []
        for modulo in (STUB_RAPIDO, STUB_LENTO):
            escribir(inst, convencion.chequeo("web"), modulo)
            antes = time.monotonic()
            r = hook(entrada, inst, ("--plazo", "3"))
            duraciones.append(time.monotonic() - antes)
            assert r.returncode == 0 and r.stderr == b"" and bloqueo(r.stdout.decode("ascii")) is not None, r
        espera = duraciones[1] - duraciones[0]
        margen = tope_con_carga(2, duraciones[0])
        assert espera < 3 + margen, ("con --plazo 3 y un timeout de 5, Claude Code no descartaria la salida: la verificacion lenta le suma "
                                     "%.2f s al hook (%.2f s contra %.2f s con una rapida, que mide lo que tarda en arrancar Python; "
                                     "el margen de %.2f s escala con la carga)" % (espera, duraciones[1], duraciones[0], margen))


def test_r4_las_lineas_reales_respetan_el_plazo():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        llamadas = []
        original = W.subprocess.run

        def espia(*a, **k):
            llamadas.append(k.get("timeout"))
            return original(*a, **k)

        antes = time.monotonic()
        W.lineas_reales([archivo])
        restante = min(tope_con_carga(2, time.monotonic() - antes), W._verificar_capa().TIMEOUT_GIT - 0.5)
        W.subprocess.run = espia
        try:
            assert W.lineas_reales([archivo], None, time.monotonic() - 1) == []
            assert llamadas == [], "sin tiempo no lanza git: %r" % llamadas
            datos = W.lineas_reales([archivo], None, time.monotonic() + restante)
            assert [(d["agregadas"], d["quitadas"]) for d in datos] == [(2, 1)], datos
            assert llamadas and all(0 < t <= restante + 1e-6 for t in llamadas), (llamadas, restante)
            del llamadas[:]
            W.lineas_reales([archivo])
            assert llamadas and all(t == W._verificar_capa().TIMEOUT_GIT for t in llamadas), llamadas
        finally:
            W.subprocess.run = original


def test_r4_los_chequeos_reciben_el_limite_de_la_compuerta():
    with temporal() as base:
        repo, archivo, inst = escenario(base, modulo='def verificar(ctx):\n    return [{"id": "T-09", "modo": "aviso", "severidad": "", "linea": None, "fragmento": None, "mensaje": "L=%r" % ctx.get("limite")}]\n')
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        antes = time.monotonic()
        correr(evento(t, resultado("ok")), inst, plazo=20)
        aviso = estado_escrito(inst)["avisos"][0]["mensaje"]
        limite = float(aviso.split("L=", 1)[1])
        assert 19 <= limite - antes <= 20.5, limite - antes
        assert W._verificar_capa()._LIMITE is None, "la compuerta no deja el limite colgado en el dispatcher"


@contextlib.contextmanager
def posix():
    from odd_ws.hosts import codex
    previo = codex.SISTEMA
    codex.SISTEMA = "posix"
    try:
        yield
    finally:
        codex.SISTEMA = previo


def parche(*lineas):
    return "\n".join(("*** Begin Patch",) + lineas + ("*** End Patch",)) + "\n"


def pre_de_codex(inst, herramienta, entrada, cwd, sesion="sesion1", agente="a1b2"):
    e = {"hook_event_name": "PreToolUse", "tool_name": herramienta, "session_id": sesion, "agent_id": agente,
         "agent_type": "writer-web", "cwd": str(cwd), "tool_input": {"command": entrada}}
    return W._guardia().correr(e, raiz=str(inst), host="codex")


def escenario_codex(base):
    repo, archivo, inst = escenario(base, nuevo_texto="a\nb\nc\n")
    nuevo = repo / "Core" / "A" / "Otro.cs"
    texto = parche("*** Update File: Core/A/B.cs", "@@", "+y = MALO BLOQ;", "*** Add File: Core/A/Otro.cs", "+uno")
    assert pre_de_codex(inst, "apply_patch", texto, repo) == SILENCIO
    sal = (base / "salida.txt").as_posix()
    assert pre_de_codex(inst, "Bash", "echo a > " + sal, base) == SILENCIO
    assert "git commit" in (negado_en_codex(pre_de_codex(inst, "Bash", "git commit -m x", repo)) or "")
    escribir(repo, "Core/A/B.cs", "a\nb\nc\ny = MALO BLOQ;\n")
    escribir(repo, "Core/A/Otro.cs", "uno\n")
    return repo, archivo, nuevo, inst, sal


def test_codex_la_compuerta_lee_la_bitacora_y_no_el_transcript():
    with temporal() as base, posix():
        repo, archivo, nuevo, inst, sal = escenario_codex(base)
        t = transcript(base, [("Edit", {"file_path": str(base / "ajeno.cs")}), _bash("echo z > " + (base / "z.txt").as_posix())])
        c, o, e = correr(evento(t, resultado("ok")), inst, host="codex")
        razon = bloqueo(o) or ""
        assert c == 0 and e == b"" and "T-02" in razon and "Core/A/B.cs" in razon, (c, o, e)
        est = estado_escrito(inst)
        assert est["archivos"] == [str(archivo), str(nuevo)], est["archivos"]
        assert numstat_de(est) == [("Core/A/B.cs", 1, 0, "foto"), ("Core/A/Otro.cs", 1, 0, "nuevo")], numstat_de(est)
        assert est["escritos_por_bash"] == [sal], "el git commit bloqueado no está: %r" % est["escritos_por_bash"]
        assert est["errores_internos"] == [], est["errores_internos"]
        assert (carpeta_de_fotos(inst) / convencion.BITACORA).is_file(), "al bloquear, la bitácora queda para el reintento"
        c, o, e = correr(evento(t, resultado("ok"), activo=True), inst, host="codex")
        assert (c, o, e) == SILENCIO and not carpeta_de_fotos(inst).exists(), "al dejar cerrar se va con las fotos"


def test_codex_la_compuerta_exige_limites_igual_que_en_claude_code():
    with temporal() as base, posix():
        repo, archivo, nuevo, inst, sal = escenario_codex(base)
        t = transcript(base, [("Edit", {"file_path": str(base / "ajeno.cs")})])
        razon = bloqueo(correr(evento(t, resultado("ok", limites=None)), inst, host="codex")[1]) or ""
        assert "falta `limites:`" in razon and "\nlimites:\n" in razon, razon
        est = estado_escrito(inst)
        assert any("limites" in e for e in est["formato_errores"]) and est["resultado"]["limites"] == [], est
        assert correr(evento(t, resultado("ok", limites=None), activo=True), inst, host="codex") == SILENCIO


def test_codex_sin_hallazgos_de_capa_solo_falta_limites_y_completo_cierra_a_la_primera():
    with temporal() as base, posix():
        repo, archivo, nuevo, inst, sal = escenario_codex(base)
        escribir(repo, "Core/A/B.cs", "a\nb\nc\nlimpio\n")
        t = transcript(base, [("Edit", {"file_path": str(base / "ajeno.cs")})])
        razon = bloqueo(correr(evento(t, resultado("ok", limites=None)), inst, host="codex")[1]) or ""
        assert "falta `limites:`" in razon and "Chequeos de capa" not in razon, razon
        assert estado_escrito(inst)["formato_errores"] == [e for e in W.parsear_resultado(resultado("ok", limites=None))[1]]
        assert correr(evento(t, resultado("ok")), inst, host="codex") == SILENCIO, "con limites cierra a la primera"
        assert estado_escrito(inst)["resultado"]["limites"] == ["no corrió contra la base real, solo contra los datos de prueba"]


def test_codex_sin_poder_leer_la_bitacora_decide_como_un_transcript_ilegible_y_lo_dice():
    perdido = Path("no") / "existe.jsonl"
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        referencia = [bloqueo(correr(evento(base / perdido, "Listo."), inst)[1]) is not None,
                      correr(evento(base / perdido, resultado("ok")), inst)]
        assert referencia == [True, SILENCIO], "Claude Code con el transcript ilegible: manda el formato y nada más"
    for dano, falta in (("borrada", "la bitácora no está"), ("vacia", "la bitácora está vacía"),
                        ("ilegible", "no se pudo leer la bitácora")):
        with temporal() as base, posix():
            repo, archivo, nuevo, inst, sal = escenario_codex(base)
            bitacora = carpeta_de_fotos(inst) / convencion.BITACORA
            bitacora.unlink()
            if dano == "vacia":
                bitacora.write_bytes(b"")
            elif dano == "ilegible":
                bitacora.mkdir()
            c, o, e = correr(evento(base / perdido, "Listo."), inst, host="codex")
            assert bloqueo(o) is not None, "%s: el formato sigue mandando, la compuerta no se abre" % dano
            est = estado_escrito(inst)
            assert est["archivos"] == [str(nuevo)], "%s: el archivo nuevo sale de su marca: %r" % (dano, est["archivos"])
            internos = est["errores_internos"]
            assert any(x.startswith("archivos_tocados: " + falta) for x in internos), (dano, internos)
            assert "archivos_tocados: 1 archivos con foto no están en la bitácora y la compuerta no los puede medir" in internos, internos
            assert est["escritos_por_bash"] == [], est["escritos_por_bash"]
            assert correr(evento(base / perdido, resultado("ok")), inst, host="codex") == SILENCIO, dano


def test_codex_una_linea_rota_no_abre_la_compuerta():
    with temporal() as base, posix():
        repo, archivo, nuevo, inst, sal = escenario_codex(base)
        bitacora = carpeta_de_fotos(inst) / convencion.BITACORA
        sin_utf8 = json.dumps({"tipo": "edicion", "rutas": [str(repo / "Core" / "A" / "Z\ud800.cs")]}).encode("ascii")
        bitacora.write_bytes(b'{"tipo": "edicion", "rut\n' + sin_utf8 + b"\n" + bitacora.read_bytes() + b"\x00basura\n")
        c, o, e = correr(evento(base / "no.jsonl", resultado("ok")), inst, host="codex")
        assert "Core/A/B.cs" in (bloqueo(o) or ""), "el bloqueo de capa sigue: %r" % o
        est = estado_escrito(inst)
        assert est["archivos"] == [str(archivo), str(nuevo)] and est["escritos_por_bash"] == [sal], est
        assert est["errores_internos"] == ["archivos_tocados: la bitácora tiene 3 líneas rotas"], est["errores_internos"]


def test_codex_una_ruta_sin_utf8_en_el_parche_no_tapa_las_demas():
    with temporal() as base, posix():
        repo, archivo, inst = escenario(base)
        nuevo = repo / "Core" / "A" / "N2.cs"
        texto = parche("*** Add File: Core/A/N2.cs", "+y = MALO BLOQ;", "*** Add File: Core/A/Z\ud800.cs", "+z")
        assert pre_de_codex(inst, "apply_patch", texto, repo) == SILENCIO
        escribir(repo, "Core/A/N2.cs", "y = MALO BLOQ;\n")
        c, o, e = correr(evento(base / "no.jsonl", resultado("ok")), inst, host="codex")
        assert c == 0 and e == b"" and "Core/A/N2.cs" in (bloqueo(o) or ""), (c, o, e)
        assert estado_escrito(inst)["archivos"] == [str(nuevo)], estado_escrito(inst)["archivos"]


def test_main_lee_host_como_los_guards():
    with temporal() as base, posix():
        repo, archivo, nuevo, inst, sal = escenario_codex(base)
        entrada = json.dumps(evento(base / "no" / "existe.jsonl", resultado("ok"))).encode("utf-8")
        for args in (("--plazo", "50", "--host", "otro"), ("--plazo", "50", "--host"), ("--host=", "--plazo", "50")):
            r = hook(entrada, inst, args)
            assert (r.returncode, r.stdout, r.stderr) == (0, b"", b"") and estado_escrito(inst) is None, (args, r)
        for args in (("--plazo", "50", "--host", "codex"), ("--host=codex", "--plazo", "50")):
            r = hook(entrada, inst, args)
            assert r.returncode == 0 and r.stderr == b"" and "Core/A/B.cs" in (bloqueo(r.stdout.decode("ascii")) or ""), (args, r)
            assert estado_escrito(inst)["archivos"] == [str(archivo), str(nuevo)], args
        for args in (("--plazo", "50", "--host", "claude-code"), ("--plazo", "50")):
            r = hook(entrada, inst, args)
            assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), (args, r)
            assert estado_escrito(inst)["archivos"] == [], "Claude Code lee su transcript, que no está: %r" % (args,)


def test_claude_code_no_lee_la_bitacora():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Read", {"file_path": str(archivo)})])
        for host in ({}, {"host": "claude-code"}):
            carpeta = carpeta_de_fotos(inst)
            carpeta.mkdir(parents=True, exist_ok=True)
            comun.anotar_en_bitacora(str(carpeta), {"tipo": "edicion", "rutas": [str(archivo)]})
            comun.anotar_en_bitacora(str(carpeta), {"tipo": "shell", "comando": "echo a > x.txt", "dialecto": "posix"})
            assert correr(evento(t, resultado("ok", arbol="sin cambios")), inst, **host) == SILENCIO, host
            est = estado_escrito(inst)
            assert (est["archivos"], est["escritos_por_bash"], est["errores_internos"]) == ([], [], []), (host, est)


def apagar(inst, valor):
    ruta = Path(inst) / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["disabled_hooks"] = valor
    ruta.write_text(json.dumps(config), encoding="utf-8")


def test_apagado_en_disabled_hooks_deja_cerrar_al_writer_sin_escribir_ni_borrar_nada():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert bloqueo(correr(evento(t, "sin bloque"), inst)[1]) is not None, "control: la compuerta frena"
        apagar(inst, ["writer_stop"])
        fotos = carpeta_de_fotos(inst, sesion="sesion2")
        fotos.mkdir(parents=True)
        for host in ({}, {"host": "codex"}):
            assert correr(evento(t, "sin bloque", sesion="sesion2"), inst, **host) == SILENCIO, host
            assert estado_escrito(inst, sesion="sesion2") is None, host
            assert fotos.is_dir(), "apagado tampoco borra las fotos: %r" % (host,)


def test_disabled_hooks_invalido_o_con_otros_hooks_no_apaga_writer_stop():
    for valor in (["verificar_capa", "guard_comandos", "revisar_turno", "writer_guard"], "writer_stop", ["writer-stop"], [False],
                  ["writer_stop", "writer_stop"], {"writer_stop": True}):
        with temporal() as base:
            repo, archivo, inst = escenario(base)
            apagar(inst, valor)
            t = transcript(base, [("Edit", {"file_path": str(archivo)})])
            assert bloqueo(correr(evento(t, "sin bloque"), inst)[1]) is not None, valor
            assert estado_escrito(inst) is not None, valor


def test_una_falla_que_se_traga_correr_queda_anotada_sin_el_payload():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        original = W.decidir

        def falla(*_args, **_kwargs):
            raise RuntimeError("se rompió")

        W.decidir = falla
        try:
            assert correr(evento(base / "agent-1.jsonl", "mensaje-secreto"), inst) == comun.SILENCIO
        finally:
            W.decidir = original
        crudo = (inst / convencion.ESTADO / "fallas-de-hooks.jsonl").read_bytes()
        assert b"mensaje-secreto" not in crudo, crudo
        [anotada] = map(json.loads, crudo.splitlines())
        assert [anotada[k] for k in ("hook", "evento", "tipo", "mensaje")] == ["writer_stop", "SubagentStop", "RuntimeError", "se rompió"]


def anotadas(inst):
    ruta = Path(inst, *convencion.FALLAS_DE_HOOKS.split("/"))
    return [json.loads(linea) for linea in ruta.read_bytes().splitlines()] if ruta.exists() else []


def mensajes_anotados(inst):
    for falla in anotadas(inst):
        assert (falla["hook"], falla["evento"], falla["sesion"]) == ("writer_stop", "SubagentStop", "sesion1"), falla
    return [falla["mensaje"] for falla in anotadas(inst)]


def test_un_cierre_sano_o_que_solo_bloquea_no_anota_ninguna_falla():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert bloqueo(correr(evento(t, resultado("ok")), inst)[1]) is not None
        escribir(repo, "Core/A/B.cs", "a\nB\nc\n")
        assert correr(evento(t, resultado("ok"), activo=True), inst) == SILENCIO and anotadas(inst) == [], anotadas(inst)


def test_si_no_se_puede_leer_la_transcripcion_del_writer_queda_anotado_una_vez():
    with temporal() as base:
        inst = instancia(base)
        perdida = evento(base / "no-existe.jsonl", resultado("ok"))
        assert correr(perdida, inst) == SILENCIO and correr(perdida, inst) == SILENCIO, "el cierre sale igual que antes"
        falta = "no se pudo leer su transcripción, así que lo que escribió no se revisó al cerrar"
        assert estado_escrito(inst)["errores_internos"] == ["archivos_tocados: " + falta], estado_escrito(inst)
        assert mensajes_anotados(inst) == ["archivos_tocados: " + falta]


def test_una_etapa_de_la_compuerta_que_se_rompe_deja_cerrar_y_queda_anotada():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        original = W.lineas_reales
        try:
            W.lineas_reales = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom git"))
            assert correr(evento(t, resultado("ok")), inst) == SILENCIO, "con un bloqueo de capa pendiente, y nadie se enteraba"
        finally:
            W.lineas_reales = original
        assert mensajes_anotados(inst) == ["lineas reales: RuntimeError('boom git')"]


def test_las_reglas_que_no_corren_al_cerrar_el_writer_quedan_anotadas_una_vez():
    with temporal() as base:
        repo, archivo, inst = escenario(base, modulo=STUB_EXPLOTA)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO and correr(evento(t, resultado("ok"), activo=True), inst) == SILENCIO
        assert mensajes_anotados(inst) == ["las reglas de la capa web no corren: .claude/reglas/verificar_web.py falló (SystemExit: 7)"]


def test_una_regla_que_frenaba_al_writer_y_solo_avisa_porque_su_calibracion_no_se_lee_queda_anotada():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        escribir(inst, convencion.CALIBRACION, "{rota")
        assert correr(evento(t, resultado("ok")), inst) == SILENCIO
        est = estado_escrito(inst)
        assert est["bloqueos"] == [] and [a["id"] for a in est["avisos"]] == ["T-02"], est
        [anotado] = mensajes_anotados(inst)
        assert convencion.CALIBRACION in anotado, anotado


SESION_DEL_HOST = "CLAUDE_CODE_SESSION_ID"
SESIONES_DE_LOS_HOSTS = (SESION_DEL_HOST, "CODEX_THREAD_ID", "PI_SESSION_ID")


def solapes(cwd, *args, sesion=None, variable=SESION_DEL_HOST):
    env = _entorno_sin_git()
    env.pop("CLAUDE_PROJECT_DIR", None)
    for otra in SESIONES_DE_LOS_HOSTS:
        env.pop(otra, None)
    if sesion is not None:
        env[variable] = sesion
    r = subprocess.run([sys.executable, str(_RUTA), "--solapes", *args], stdin=subprocess.DEVNULL, capture_output=True, env=env,
                       cwd=str(cwd), timeout=120, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr


def sidecar(inst, sesion, agente, archivos=(), escritos=(), momento="2026-11-28T10:00:00", writer="writer-web"):
    datos = W._estado_parcial(FinSubagente(agente=writer, id_agente=agente, sesion=sesion), sesion, agente,
                              [str(a) for a in archivos], False, [])
    datos.update({"escritos_por_bash": [str(e) for e in escritos], "momento": momento})
    W._escribir_estado(str(inst), sesion, agente, datos)


def codigo_fuente(base, *rutas):
    archivos = []
    for rel in rutas:
        archivos.append(escribir(Path(base) / "equipo" / "web", rel, "x\n"))
    return archivos


def test_solapes_lista_el_archivo_que_tocaron_dos_writers_de_una_sesion_de_claude_code():
    with temporal() as base:
        repo, archivo, inst = escenario(base, nuevo_texto="a\nB\nc\nlimpio\n")
        otro = escribir(repo, "Core/A/Otro.cs", "uno\n")
        t1 = transcript(base, [("Edit", {"file_path": str(archivo)})], nombre="agent-1.jsonl")
        t2 = transcript(base, [("Edit", {"file_path": str(archivo)}), ("Write", {"file_path": str(otro)})], nombre="agent-2.jsonl")
        assert correr(evento(t1, resultado("ok"), agente="w1"), inst) == SILENCIO
        assert correr(evento(t2, resultado("ok"), agente="w2", agent_type="writer-api"), inst) == SILENCIO
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert "\n- %s\n" % os.path.realpath(archivo) in salida, salida
        assert re.search(r"\n  - writer-web w1, \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\n", salida), salida
        assert re.search(r"\n  - writer-api w2, \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\n|$)", salida), salida
        assert "Otro.cs" not in salida, "lo que tocó uno solo no es un solape: %s" % salida
        assert estado_escrito(inst, agente="w1")["archivos"] == [str(archivo)], "el modo --solapes no cambia los archivos de estado"


def test_solapes_junta_writers_de_pi_de_sesiones_distintas_dentro_de_la_ventana():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        a, b = codigo_fuente(base, "repo/src/a.py", "repo/src/b.py")
        (a.parent / "sub").mkdir()
        sidecar(inst, "pi-sesion-1", "w1", [a.parent / "sub" / ".." / "a.py"], momento="2026-11-28T10:00:00")
        sidecar(inst, "pi-sesion-2", "w2", escritos=[a], momento="2026-11-28T10:20:00", writer="writer-sql")
        sidecar(inst, "pi-sesion-3", "w3", [b], momento="2026-11-28T10:10:00")
        codigo, salida, error = solapes(inst, "--desde", "2026-11-28T09:55")
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert "\n- %s\n" % os.path.realpath(a) in salida and "b.py" not in salida, salida
        assert "\n  - writer-web w1, 2026-11-28T10:00:00\n  - writer-sql w2, 2026-11-28T10:20:00" in salida, salida
        assert "3 writers leídos desde 2026-11-28T09:55:00" in salida, salida


def test_solapes_desde_deja_fuera_al_writer_mas_viejo():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "viejo", [a], momento="2026-11-28T09:00:00")
        sidecar(inst, "s2", "nuevo", [a], momento="2026-11-28T10:00:00")
        assert solapes(inst)[0] == 1, "control: sin --desde son un solape"
        codigo, salida, error = solapes(inst, "--desde", "2026-11-28T09:30:00")
        assert (codigo, error) == (0, "") and "viejo" not in salida, (codigo, salida, error)
        assert "ningún archivo lo tocó más de un writer (1 writer leído desde 2026-11-28T09:30:00)" in salida, salida
        assert solapes(inst, "--desde", "2026-11-28T09:00:00")[0] == 1, "--desde incluye el segundo exacto"


def test_solapes_sesion_lee_solo_la_carpeta_de_esa_sesion():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a])
        sidecar(inst, "s2", "w2", [a])
        sidecar(inst, "s2", "w3", [a])
        codigo, salida, error = solapes(inst, "--sesion", "s1")
        assert (codigo, error) == (0, "") and "(1 writer leído)" in salida, (codigo, salida, error)
        codigo, salida, error = solapes(inst, "--sesion", "s2")
        assert codigo == 1 and "writer-web w2" in salida and "writer-web w3" in salida and "writer-web w1" not in salida, (codigo, salida, error)


def test_solapes_la_misma_ruta_relativa_en_dos_worktrees_no_es_un_solape():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        uno, dos = codigo_fuente(base, "wt-1/src/a.py", "wt-2/src/a.py")
        escribir(inst, "src/a.py", "x\n")
        sidecar(inst, "s1", "w1", [uno], escritos=["src/a.py"])
        sidecar(inst, "s1", "w2", [dos], escritos=["src/a.py"])
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert "ningún archivo lo tocó más de un writer (2 writers leídos)" in salida, salida
        assert "\nSin comparar" in salida and "- writer-web w1, 2026-11-28T10:00:00: src/a.py" in salida, salida


def test_solapes_un_writer_con_fotos_y_sin_archivo_de_estado_sale_sin_datos():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a])
        writers = inst / convencion.ESTADO_WRITERS
        (writers / "s1" / "w1.fotos").mkdir()
        (writers / "s1" / "cortado.fotos").mkdir()
        (writers / "s2" / "otro.fotos").mkdir(parents=True)
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        sin_datos = salida.split("\nSin datos", 1)[1] if "\nSin datos" in salida else ""
        assert "- s1/cortado (sin archivo de estado)" in sin_datos and "- s2/otro (sin archivo de estado)" in sin_datos, salida
        assert "w1" not in sin_datos, "con archivo de estado no es «sin datos», aunque queden sus fotos: %s" % salida
        codigo, salida, error = solapes(inst, "--desde", "2999-01-01")
        assert codigo == 0 and "Sin datos" not in salida, "unas fotos de antes de --desde no salen: %s" % salida


def test_solapes_sin_solapes_lo_dice_y_sale_con_0():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        codigo, salida, error = solapes(inst)
        assert (codigo, salida, error) == (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer (0 writers leídos).\n", "")
        a, b = codigo_fuente(base, "repo/a.py", "repo/b.py")
        sidecar(inst, "s1", "w1", [a])
        sidecar(inst, "s1", "w2", [b], escritos=[b])
        codigo, salida, error = solapes(inst)
        assert (codigo, salida, error) == (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer (2 writers leídos).\n", "")


def test_solapes_un_desde_invalido_es_un_error_de_uso_y_sale_con_2():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        for args in (("--desde", "ayer"), ("--desde", "2026-13-01"), ("--desde",)):
            codigo, salida, error = solapes(inst, *args)
            assert codigo == 2 and salida == "" and "--desde" in error, (args, codigo, salida, error)
        for args in (("--sesion", "../otra"), ("--plazo", "5"), ("--raiz", str(base))):
            codigo, salida, error = solapes(inst, *args)
            assert codigo == 2 and salida == "" and error, (args, codigo, salida, error)
        codigo, salida, error = solapes(base)
        assert codigo == 2 and salida == "" and "workspace.config.json" in error, (codigo, salida, error)


def test_solapes_desde_con_fraccion_de_segundo_se_corta_al_segundo_en_la_ventana_y_en_la_cabecera():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "s1", "w2", [a], momento="2026-11-28T10:00:05")
        codigo, salida, error = solapes(inst, "--desde", "2026-11-28T10:00:00.750")
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert "(2 writers leídos desde 2026-11-28T10:00:00):" in salida, salida
        assert "\n  - writer-web w1, 2026-11-28T10:00:00\n  - writer-web w2, 2026-11-28T10:00:05" in salida, salida


def test_solapes_el_mismo_id_en_dos_sesiones_sale_con_su_sesion_y_el_id_unico_sin_ella():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "s2", "w1", [a], momento="2026-11-28T10:05:00", writer="writer-sql")
        sidecar(inst, "s2", "w2", escritos=["src/a.py"], momento="2026-11-28T10:06:00")
        sidecar(inst, "s2", "w3", escritos=["src/b.py"], momento="2026-11-28T10:07:00")
        (inst / convencion.ESTADO_WRITERS / "s3" / "w3.fotos").mkdir(parents=True)
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert "\n  - writer-web s1/w1, 2026-11-28T10:00:00\n  - writer-sql s2/w1, 2026-11-28T10:05:00\n" in salida, salida
        assert "\n- writer-web w2, 2026-11-28T10:06:00: src/a.py\n" in salida, "un id de una sola sesión sale como antes: %s" % salida
        assert "\n- writer-web s2/w3, 2026-11-28T10:07:00: src/b.py\n" in salida, "un id que también sale «sin datos»: %s" % salida
        assert salida.endswith("\n- s3/w3 (sin archivo de estado)\n"), salida


def test_solapes_una_sesion_sin_carpeta_lo_avisa_sin_ser_un_error():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a])
        codigo, salida, error = solapes(inst, "--sesion", "s9")
        assert (codigo, salida) == (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer (0 writers leídos).\n"), (
            codigo, salida, error)
        assert error == ("writer_stop --solapes: aviso: no hay carpeta .claude/estado/writers/s9: el id no es el de una sesión de "
                         "esta instancia, o esa sesión no tuvo writers.\n"), repr(error)


def test_solapes_sin_datos_sale_con_1_aunque_no_haya_solapes():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a])
        (inst / convencion.ESTADO_WRITERS / "s1" / "roto.json").write_text("{", encoding="utf-8")
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert salida == ("writer_stop --solapes: ningún archivo lo tocó más de un writer (1 writer leído).\n"
                          "Sin datos (se cortaron o siguen trabajando; revisa a mano lo que tocaron):\n"
                          "- s1/roto (archivo de estado ilegible)\n"), salida


def test_solapes_no_cuenta_lo_que_los_writers_escribieron_fuera_de_los_repos_y_de_la_instancia():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [propio] = codigo_fuente(base, "src/a.py")
        auxiliares = [escribir(base, "scratchpad/" + nombre, "x\n") for nombre in ("ayuda.py", "salida.txt")]
        sidecar(inst, "s1", "w1", [propio, *auxiliares])
        sidecar(inst, "s1", "w2", [auxiliares[0]], escritos=[auxiliares[1]])
        codigo, salida, error = solapes(inst)
        assert (codigo, salida, error) == (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer (2 writers leídos).\n",
                                           ""), (codigo, salida, error)
        sidecar(inst, "s1", "w3", escritos=[propio])
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, "") and "\n- %s\n" % os.path.realpath(propio) in salida, (codigo, salida, error)
        assert "scratchpad" not in salida, salida


def test_solapes_cuenta_los_worktrees_de_un_repo_y_la_raiz_de_la_instancia():
    with temporal() as base:
        repo = repo_web(base, {"src/a.py": "x\n"})
        arbol = base / "equipo" / "web-wt"
        git(repo, "worktree", "add", "-q", "-b", "otra", str(arbol))
        inst = instancia(base, modulo=None)
        en_el_arbol = arbol / "src" / "a.py"
        taller = escribir(inst, "tickets/T1/SQL/b.sql", "x\n")
        sidecar(inst, "s1", "w1", [en_el_arbol, taller])
        sidecar(inst, "s1", "w2", [en_el_arbol], escritos=[taller])
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        for archivo in (en_el_arbol, taller):
            assert "\n- %s\n" % os.path.realpath(archivo) in salida, (archivo, salida)


def test_solapes_con_la_config_rota_compara_todo_como_antes():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        auxiliar = escribir(base, "scratchpad/ayuda.py", "x\n")
        sidecar(inst, "s1", "w1", [auxiliar])
        sidecar(inst, "s1", "w2", [auxiliar])
        shutil.rmtree(base / "equipo")
        codigo, salida, error = solapes(inst)
        assert (codigo, error) == (1, ""), (codigo, salida, error)
        assert salida == ("writer_stop --solapes: 1 archivo lo tocó más de un writer (2 writers leídos):\n- %s\n"
                          "  - writer-web w1, 2026-11-28T10:00:00\n  - writer-web w2, 2026-11-28T10:00:00\n"
                          % os.path.realpath(auxiliar)), salida


def test_la_plantilla_del_indice_da_un_desde_que_acepta_el_parser_de_solapes():
    texto = " ".join((PLUGIN / "plantillas" / "CLAUDE.md").read_text(encoding="utf-8").split())
    assert "--solapes --desde <" in texto, "la plantilla no da el comando de --solapes"
    ejemplos = re.findall(r"--desde ([^\s`<>]+)", texto)
    assert ejemplos, "la plantilla no da un ejemplo de --desde: %r" % re.findall(r"--desde [^`]*", texto)
    with temporal() as base:
        inst = instancia(base, modulo=None)
        for ejemplo in ejemplos:
            assert solapes(inst, "--desde", ejemplo) == (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer "
                                                            "(0 writers leídos desde %s:00).\n" % ejemplo, ""), ejemplo
        codigo, salida, error = solapes(inst, "--desde", "14:30")
        assert codigo == 2 and salida == "" and "ISO 8601" in error, "control: la hora sola no vale: %r" % error


def test_solapes_el_modo_hook_sigue_leyendo_stdin_con_su_salida_de_antes():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        for args in (("--plazo", "50"), ("--plazo", "50", "--host", "claude-code")):
            r = hook(json.dumps(evento(t, "sin formato")).encode("utf-8"), inst, args)
            razon = bloqueo(r.stdout.decode("ascii")) or ""
            assert r.returncode == 0 and r.stderr == b"", (args, r)
            assert razon.startswith("writer-stop: todavía no puedes cerrar.") and "T-02" in razon and razon.endswith(W.PLANTILLA), razon
            assert estado_escrito(inst)["archivos"] == [str(archivo)], args


SIN_DATOS = "Sin datos (se cortaron o siguen trabajando; revisa a mano lo que tocaron):\n"
SIN_COMPARAR = "Sin comparar (ruta relativa de un comando de shell, sin la carpeta donde corrió):\n"


def sin_datos_de_otra(sesion):
    return "Sin datos de otra sesión, %s (siguen trabajando allá o se cortaron; no cambian el código de salida):\n" % sesion


def lote_de_dos_sesiones(base):
    inst = instancia(base, modulo=None)
    a, b = codigo_fuente(base, "repo/a.py", "repo/b.py")
    sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
    sidecar(inst, "s2", "w2", [b], momento="2026-11-28T10:05:00")
    sidecar(inst, "s2", "w3", [b], escritos=["src/c.py"], momento="2026-11-28T10:06:00", writer="writer-sql")
    (inst / convencion.ESTADO_WRITERS / "s2" / "w4.fotos").mkdir()
    return inst, a, b


def test_solapes_con_la_sesion_propia_lo_que_es_solo_de_otra_sesion_sale_marcado_y_no_sale_con_1():
    with temporal() as base:
        inst, _, b = lote_de_dos_sesiones(base)
        codigo, salida, error = solapes(inst, sesion="s1")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida == ("writer_stop --solapes: 1 archivo lo tocó más de un writer (3 writers leídos):\n"
                          "- %s (solo writers de otras sesiones; no cambia el código de salida)\n"
                          "  - writer-web s2/w2, 2026-11-28T10:05:00 (de otra sesión)\n"
                          "  - writer-sql s2/w3, 2026-11-28T10:06:00 (de otra sesión)\n" % os.path.realpath(b)
                          + SIN_COMPARAR + "- writer-sql s2/w3, 2026-11-28T10:06:00 (de otra sesión): src/c.py\n"
                          + sin_datos_de_otra("s2") + "- s2/w4 (sin archivo de estado)\n"), salida


def test_solapes_en_codex_y_en_pi_la_sesion_propia_sale_de_su_variable():
    with temporal() as base:
        inst, _, _ = lote_de_dos_sesiones(base)
        propia = solapes(inst, sesion="s1")
        assert propia[0] == 0 and "(de otra sesión)" in propia[1], propia
        for variable in ("CODEX_THREAD_ID", "PI_SESSION_ID"):
            assert solapes(inst, sesion="s1", variable=variable) == propia, variable


def test_solapes_con_la_sesion_propia_agrupa_los_sin_datos_por_sesion_con_la_propia_primero():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a])
        writers = inst / convencion.ESTADO_WRITERS
        for sesion, agente in (("s0", "viejo"), ("s1", "cortado"), ("s2", "otro"), ("s2", "otro2")):
            (writers / sesion / (agente + ".fotos")).mkdir(parents=True)
        (writers / "s3").mkdir()
        (writers / "s3" / "roto.json").write_text("{", encoding="utf-8")
        codigo, salida, error = solapes(inst, sesion="s1")
        assert (codigo, error) == (1, ""), "un «sin datos» de esta sesión sale con 1: %r" % ((codigo, salida, error),)
        assert salida == ("writer_stop --solapes: ningún archivo lo tocó más de un writer (1 writer leído).\n"
                          + SIN_DATOS + "- s1/cortado (sin archivo de estado)\n"
                          + sin_datos_de_otra("s0") + "- s0/viejo (sin archivo de estado)\n"
                          + sin_datos_de_otra("s2") + "- s2/otro (sin archivo de estado)\n- s2/otro2 (sin archivo de estado)\n"
                          + sin_datos_de_otra("s3") + "- s3/roto (archivo de estado ilegible)\n"), salida
        (writers / "s1" / "cortado.fotos").rmdir()
        codigo, salida, error = solapes(inst, sesion="s1")
        assert (codigo, error) == (0, ""), "solo «sin datos» de otras sesiones: %r" % ((codigo, salida, error),)
        assert SIN_DATOS not in salida and salida.startswith("writer_stop --solapes: ningún archivo lo tocó más de un writer "
                                                             "(1 writer leído).\n" + sin_datos_de_otra("s0")), salida


def test_solapes_con_la_sesion_propia_un_solape_con_un_writer_de_esta_sesion_sale_con_1():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "s2", "w2", [a], momento="2026-11-28T10:05:00")
        cabecera = "writer_stop --solapes: 1 archivo lo tocó más de un writer (2 writers leídos):\n"
        assert solapes(inst, sesion="s1") == (1, cabecera + "- %s\n  - writer-web w1, 2026-11-28T10:00:00\n"
                                              "  - writer-web s2/w2, 2026-11-28T10:05:00 (de otra sesión)\n"
                                              % os.path.realpath(a), "")
        assert solapes(inst, sesion="s2") == (1, cabecera + "- %s\n  - writer-web s1/w1, 2026-11-28T10:00:00 (de otra sesión)\n"
                                              "  - writer-web w2, 2026-11-28T10:05:00\n" % os.path.realpath(a), "")
        codigo, salida, error = solapes(inst, sesion="s3")
        assert (codigo, error) == (0, "") and "- %s (solo writers de otras sesiones; no cambia el código de salida)\n" % (
            os.path.realpath(a)) in salida, (codigo, salida, error)


def test_solapes_sin_la_sesion_propia_o_con_un_id_invalido_sale_como_antes():
    with temporal() as base:
        inst, _, b = lote_de_dos_sesiones(base)
        antes = (1, "writer_stop --solapes: 1 archivo lo tocó más de un writer (3 writers leídos):\n- %s\n"
                    "  - writer-web w2, 2026-11-28T10:05:00\n  - writer-sql w3, 2026-11-28T10:06:00\n" % os.path.realpath(b)
                    + SIN_COMPARAR + "- writer-sql w3, 2026-11-28T10:06:00: src/c.py\n"
                    + SIN_DATOS + "- s2/w4 (sin archivo de estado)\n", "")
        for sesion in (None, "", "../s1", "s 1", "s1/w1"):
            assert solapes(inst, sesion=sesion) == antes, repr(sesion)


def test_solapes_con_sesion_explicita_lee_esa_carpeta_como_antes_aunque_se_sepa_la_propia():
    with temporal() as base:
        inst, _, b = lote_de_dos_sesiones(base)
        antes = (1, "writer_stop --solapes: 1 archivo lo tocó más de un writer (2 writers leídos):\n- %s\n"
                    "  - writer-web w2, 2026-11-28T10:05:00\n  - writer-sql w3, 2026-11-28T10:06:00\n" % os.path.realpath(b)
                    + SIN_COMPARAR + "- writer-sql w3, 2026-11-28T10:06:00: src/c.py\n"
                    + SIN_DATOS + "- s2/w4 (sin archivo de estado)\n", "")
        assert solapes(inst, "--sesion", "s2") == antes, "control: sin la sesión propia"
        assert solapes(inst, "--sesion", "s2", sesion="s1") == antes


def test_solapes_con_todo_de_esta_sesion_o_sin_sesiones_la_salida_es_la_de_antes():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        vacio = (0, "writer_stop --solapes: ningún archivo lo tocó más de un writer (0 writers leídos).\n", "")
        assert solapes(inst) == vacio and solapes(inst, sesion="s1") == vacio
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "s1", "w2", [a], momento="2026-11-28T10:05:00")
        (inst / convencion.ESTADO_WRITERS / "s1" / "w3.fotos").mkdir()
        for args in ((), ("--desde", "2026-11-28T09:00")):
            antes = solapes(inst, *args)
            assert antes[0] == 1 and "\n- s1/w3 (sin archivo de estado)\n" in antes[1], antes
            assert solapes(inst, *args, sesion="s1") == antes, args


def foto_de_writers(inst):
    carpeta = inst / convencion.ESTADO_WRITERS
    return {ruta.relative_to(carpeta).as_posix(): ruta.read_bytes() if ruta.is_file() else None for ruta in carpeta.rglob("*")}


def test_solapes_despues_de_clear_lo_de_antes_sale_de_otra_sesion_y_con_sesion_vieja_sale_como_antes():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        sidecar(inst, "viejo", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "viejo", "w2", [a], momento="2026-11-28T10:05:00")
        (inst / convencion.ESTADO_WRITERS / "viejo" / "w3.fotos").mkdir()
        foto = foto_de_writers(inst)
        cabecera = "writer_stop --solapes: 1 archivo lo tocó más de un writer (2 writers leídos):\n- %s" % os.path.realpath(a)
        antes = (1, cabecera + "\n  - writer-web w1, 2026-11-28T10:00:00\n  - writer-web w2, 2026-11-28T10:05:00\n"
                 + SIN_DATOS + "- viejo/w3 (sin archivo de estado)\n", "")
        assert solapes(inst, sesion="viejo") == antes, "control: la sesión de antes de /clear"
        assert solapes(inst, sesion="nuevo") == (0, cabecera + " (solo writers de otras sesiones; no cambia el código de salida)\n"
                                                 "  - writer-web viejo/w1, 2026-11-28T10:00:00 (de otra sesión)\n"
                                                 "  - writer-web viejo/w2, 2026-11-28T10:05:00 (de otra sesión)\n"
                                                 + sin_datos_de_otra("viejo") + "- viejo/w3 (sin archivo de estado)\n", "")
        assert solapes(inst, "--sesion", "viejo", sesion="nuevo") == antes, "con --sesion <id de antes> sale lo de antes de /clear"
        assert foto_de_writers(inst) == foto, "el modo --solapes no cambia los archivos de estado"


def test_solapes_con_la_config_rota_y_la_sesion_propia_compara_todo_y_marca_lo_de_otra_sesion():
    with temporal() as base:
        inst = instancia(base, modulo=None)
        [a] = codigo_fuente(base, "repo/a.py")
        (inst / "workspace.config.json").write_text("{", encoding="utf-8")
        sidecar(inst, "s1", "w1", [a], momento="2026-11-28T10:00:00")
        sidecar(inst, "s2", "w2", [a], momento="2026-11-28T10:05:00")
        sidecar(inst, "s2", "w3", [a], momento="2026-11-28T10:06:00")
        foto = foto_de_writers(inst)
        cabecera = "writer_stop --solapes: 1 archivo lo tocó más de un writer (3 writers leídos):\n- %s" % os.path.realpath(a)
        assert solapes(inst, sesion="s1") == (1, cabecera + "\n  - writer-web w1, 2026-11-28T10:00:00\n"
                                              "  - writer-web s2/w2, 2026-11-28T10:05:00 (de otra sesión)\n"
                                              "  - writer-web s2/w3, 2026-11-28T10:06:00 (de otra sesión)\n", "")
        assert solapes(inst, sesion="s9") == (0, cabecera + " (solo writers de otras sesiones; no cambia el código de salida)\n"
                                              "  - writer-web s1/w1, 2026-11-28T10:00:00 (de otra sesión)\n"
                                              "  - writer-web s2/w2, 2026-11-28T10:05:00 (de otra sesión)\n"
                                              "  - writer-web s2/w3, 2026-11-28T10:06:00 (de otra sesión)\n", "")
        assert foto_de_writers(inst) == foto, "el modo --solapes no cambia los archivos de estado"


def test_el_modo_hook_con_la_variable_de_otra_sesion_decide_y_escribe_con_la_sesion_del_evento():
    with temporal() as base:
        repo, archivo, inst = escenario(base)
        t = transcript(base, [("Edit", {"file_path": str(archivo)})])
        r = hook(json.dumps(evento(t, "sin formato")).encode("utf-8"), inst, sesion="s-otra")
        razon = bloqueo(r.stdout.decode("ascii")) or ""
        assert r.returncode == 0 and r.stderr == b"", r
        assert razon.startswith("writer-stop: todavía no puedes cerrar.") and "T-02" in razon and razon.endswith(W.PLANTILLA), razon
        assert {ruta.split("/")[0] for ruta in foto_de_writers(inst)} == {"sesion1"}, sorted(foto_de_writers(inst))
        assert estado_escrito(inst)["archivos"] == [str(archivo)]
        limpio = escribir(repo, "Core/A/Limpio.cs", "uno\n")
        t2 = transcript(base, [("Write", {"file_path": str(limpio)})], nombre="agent-2.jsonl")
        r = hook(json.dumps(evento(t2, resultado("ok"), agente="w2")).encode("utf-8"), inst, sesion="s-otra")
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        assert estado_escrito(inst, agente="w2")["archivos"] == [str(limpio)]
        assert {ruta.split("/")[0] for ruta in foto_de_writers(inst)} == {"sesion1"}, sorted(foto_de_writers(inst))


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
