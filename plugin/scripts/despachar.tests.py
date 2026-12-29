import contextlib
import json
import marshal
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
HOOKS = PLUGIN / "hooks"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
NT = os.name == "nt"
SILENCIO = (0, b"", b"")
PLAZO_HOLGADO = 120
ESPERA = 2 * PLAZO_HOLGADO + 60
HILOS = 4
SKILL_SQL = "---\nname: capa-sql\n---\n# capa-sql\n\n<!-- no-negociables -->\n- NN-SQL: no usar SELECT *\n<!-- /no-negociables -->\n"
SIN_PANTALLA = "Esta sesión de Pi no tiene pantalla para pedir confirmación"
def no_pudo(chequeo, motivo):
    return ("odd-ws frenó la herramienta: su chequeo %s no pudo correr (%s). No es por lo que ibas a hacer, y hasta arreglarlo frena todo igual.\n"
            "Actualiza o reinstala odd-ws desde tu terminal (los comandos: https://github.com/sebasgc0399/odd-workspace-template/blob/main/Doc/actualizar.md) y abre una sesión nueva.\n"
            "Agente: díselo al usuario; no lo intentes por otro camino." % (chequeo, motivo))


PUSH_FORZADO = "odd-ws frenó el comando y no se subió nada: un push forzado "
EDICION, SHELL = ("verificar_capa", "writer_guard"), ("writer_guard", "guard_comandos")
HOY = {
    "claude-code": {"Edit": EDICION, "Write": EDICION, "Bash": SHELL, "PowerShell": SHELL},
    "codex": {"apply_patch": EDICION, "Bash": SHELL},
    "pi": {"edit": EDICION, "write": EDICION, "bash": SHELL, "bash_background": SHELL, "monitor": SHELL, "powershell": SHELL},
}
ARCHIVOS = {"claude-code": "hooks.json", "codex": "hooks.codex.json", "pi": "hooks.pi.json"}
PRE = {"claude-code": "PreToolUse", "codex": "PreToolUse", "pi": "tool_call"}

from odd_ws import casa_de_pruebas  # noqa: E402


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def _borrar(carpeta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(carpeta, onexc=_quitar)
    else:
        shutil.rmtree(carpeta, onerror=_quitar)
    if Path(carpeta).exists():
        SOBRANTES.append(str(carpeta))


@contextlib.contextmanager
def temporal():
    base = Path(tempfile.mkdtemp(prefix="despachar-test-"))
    try:
        yield base
    finally:
        _borrar(base)


def entorno(base):
    propio = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GIT_", "CLAUDE_", "CODEX_", "PI_", "ODD_WS_"))}
    config = base / "gitconfig"
    config.write_text("", encoding="utf-8")
    tmp = base / "tmp"
    tmp.mkdir(exist_ok=True)
    propio.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_SYSTEM=str(config), GIT_CONFIG_NOSYSTEM="1", TEMP=str(tmp), TMP=str(tmp),
                  TMPDIR=str(tmp))
    return propio


class Instancia:
    def __init__(self, base, disabled=None, scripts=None):
        self.base = base
        self.raiz = base / "inst"
        self.db, self.web = base / "equipo" / "db", base / "equipo" / "web"
        self.scripts = scripts or AQUI
        casa_de_pruebas.aceptar(self.raiz)
        self.env = entorno(base)
        for repo in (self.db, self.web):
            repo.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(repo)], env=self.env, check=True, capture_output=True)
        self.raiz.mkdir()
        config = {"schema_version": 1, "repos": {"db": {"agent_readonly": True}, "web": {}},
                  "layers": {"sql": {"extensions": [".sql"], "repos": ["db", "web"]}}}
        if disabled is not None:
            config["disabled_hooks"] = disabled
        (self.raiz / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        local = {"repos": {"db": {"path": str(self.db)}, "web": {"path": str(self.web)}}}
        (self.raiz / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")
        skill = self.raiz / ".claude" / "skills" / "capa-sql"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(SKILL_SQL, encoding="utf-8")

    def estado(self, *partes):
        return self.raiz.joinpath(".claude", "estado", *partes)

    def marcas_abiertas(self):
        carpeta = self.estado("hooks-en-curso")
        return sorted(nombre for nombre in os.listdir(carpeta) if nombre.endswith(".json")) if carpeta.is_dir() else []

    def fallas(self):
        ruta = self.estado("fallas-de-hooks.jsonl")
        if not ruta.is_file():
            return []
        return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]

    def tocado(self, sesion, agente):
        carpeta = self.estado("primer-toque", sesion)
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / ("%s.sql" % agente)).write_text("", encoding="utf-8")

    def correr(self, script, args, entrada):
        datos = entrada if isinstance(entrada, bytes) else json.dumps(entrada).encode("utf-8")
        r = subprocess.run([sys.executable, str(self.scripts / script), *args], input=datos, capture_output=True, env=self.env,
                           cwd=str(self.raiz), timeout=ESPERA)
        return r.returncode, r.stdout, r.stderr


def copia_de_scripts(base, cambios):
    destino = base / "plugin" / "scripts"
    shutil.copytree(AQUI, destino, ignore=shutil.ignore_patterns("__pycache__", "*.tests.py"))
    for nombre, cambio in cambios.items():
        ruta = destino / nombre
        ruta.write_text(cambio(ruta.read_text(encoding="utf-8")), encoding="utf-8")
    return destino


def con_plazo(args, plazo=PLAZO_HOLGADO):
    return [str(plazo) if previo == "--plazo" else argumento for previo, argumento in zip([None, *args], args)]


def solo(host, plazo=PLAZO_HOLGADO):
    return ["--plazo", str(plazo), *([] if host == "claude-code" else ["--host", host])]


def manejadores_pre(host):
    datos = json.loads((HOOKS / ARCHIVOS[host]).read_text(encoding="utf-8"))
    for grupo in datos["hooks"].get(PRE[host], []):
        herramientas = grupo["tools"] if host == "pi" else grupo["matcher"].split("|")
        for hook in grupo["hooks"]:
            if host == "pi":
                script, args = hook["script"], list(hook["args"])
            else:
                tokens = shlex.split(hook["command"])
                posicion = 4 if host == "claude-code" else 1
                script, args = os.path.basename(tokens[posicion]), tokens[posicion + 1:]
            yield herramientas, script, args


def corren(host, herramienta):
    chequeos, comandos = [], []
    for herramientas, script, args in manejadores_pre(host):
        if herramienta in herramientas:
            comandos.append((script, args))
            chequeos += __import__("despachar").chequeos_de(args) if script == "despachar.py" else [script[:-3]]
    return chequeos, comandos


def payload(host, herramienta, sesion, cwd, agente=None, ruta=None, comando=None, ui=False, evento=None):
    identidad = "a" + sesion[1:] if agente else None
    if host == "pi":
        entrada = {"command": comando} if comando is not None else (
            {"path": ruta, "content": "x\n"} if herramienta == "write" else {"path": ruta, "edits": [{"oldText": "a", "newText": "b"}]})
        return {"type": evento or "tool_call", "toolName": herramienta, "input": entrada,
                "ctx": {"cwd": cwd, "sessionId": sesion, "hasUI": ui, "mode": "rpc"},
                "oddWs": {"agent": agente, "agentId": identidad, "lastAssistantMessage": "", "continued": False}}
    if comando is not None:
        entrada = {"command": comando}
    elif herramienta == "apply_patch":
        entrada = {"command": "*** Begin Patch\n*** Update File: %s\n@@\n-a\n+b\n*** End Patch\n" % Path(ruta).as_posix()}
    elif herramienta == "Write":
        entrada = {"file_path": ruta, "content": "x\n"}
    else:
        entrada = {"file_path": ruta, "old_string": "a", "new_string": "b"}
    datos = {"hook_event_name": evento or "PreToolUse", "tool_name": herramienta, "tool_input": entrada, "session_id": sesion, "cwd": cwd}
    if agente:
        datos.update(agent_type=agente, agent_id=identidad)
    return datos


def sesion_nueva():
    return "s" + uuid.uuid4().hex[:12]


def decision_de_pi(salida):
    codigo, texto, error = salida
    assert codigo == 0 and error == b"", salida
    return json.loads(texto.decode("utf-8")) if texto else None


def razon_de_codex(salida):
    codigo, texto, error = salida
    assert codigo == 0 and error == b"", salida
    decision = json.loads(texto.decode("utf-8"))["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny", decision
    return decision["permissionDecisionReason"]


def bloqueo_de_claude(salida):
    codigo, texto, error = salida
    assert codigo == 2 and texto == b"" and error.endswith(b"\n"), salida
    return error.decode("utf-8")[:-1]


CASOS_DE_EDICION = (
    ("el primer toque de una capa lo frena verificar_capa", None, "db/a.sql", False, "verificar_capa"),
    ("el writer edita su capa ya cargada y writer_guard saca la foto", "writer-sql", "web/a.sql", True, None),
    ("writer-sin-capa en un archivo de capa lo frena writer_guard", "writer-sin-capa", "web/a.sql", True, "writer_guard"),
    ("un archivo sin capa pasa", None, "inst/notas.txt", False, None),
)
CASOS_DE_SHELL = (
    ("un push forzado lo frena guard_comandos", None, "git push --force origin main", "guard_comandos"),
    ("git de escritura de un writer lo frena writer_guard", "writer-sql", "git -C {web} stash", "writer_guard"),
    ("un comando libre pasa", None, "echo ok", None),
)


def _ruta(instancia, relativa):
    carpeta, nombre = relativa.split("/")
    return str({"db": instancia.db, "web": instancia.web, "inst": instancia.raiz}[carpeta] / nombre)


def _caso(instancia, host, herramienta, caso, edicion):
    hoy, comandos = corren(host, herramienta)
    assert len(comandos) == 1 and comandos[0][0] == "despachar.py", (host, herramienta, comandos)
    script, args = comandos[0]
    if edicion:
        nombre, agente, relativa, tocado, decide = caso
        extra = {"ruta": _ruta(instancia, relativa)}
    else:
        nombre, agente, comando, decide = caso
        extra = {"comando": comando.format(web=instancia.web.as_posix())}
    salidas = []
    for _ in range(len(hoy) + 1):
        sesion = sesion_nueva()
        if edicion and tocado:
            instancia.tocado(sesion, "a" + sesion[1:])
        salidas.append((sesion, payload(host, herramienta, sesion, str(instancia.raiz), agente=agente, **extra)))
    solos = [instancia.correr(chequeo + ".py", solo(host), entrada) for chequeo, (_, entrada) in zip(hoy, salidas)]
    junto = instancia.correr(script, con_plazo(args), salidas[-1][1])
    deciden = [chequeo for chequeo, salida in zip(hoy, solos) if salida != SILENCIO]
    problemas = []
    if deciden != ([decide] if decide else []):
        problemas.append("%s %s, %s: hoy deciden %s y el caso espera %s" % (host, herramienta, nombre, deciden, decide))
    esperado = solos[hoy.index(decide)] if decide else SILENCIO
    if junto != esperado:
        problemas.append("%s %s, %s: el despachador da %r y hoy %r" % (host, herramienta, nombre, junto, esperado))
    if edicion and agente == "writer-sql":
        fotos = [instancia.estado("writers", sesion, "a" + sesion[1:] + ".fotos").is_dir() for sesion, _ in salidas]
        if fotos != [chequeo == "writer_guard" for chequeo in hoy] + [True]:
            problemas.append("%s %s, %s: las fotos de writer_guard son %r" % (host, herramienta, nombre, fotos))
    return problemas


def test_la_cobertura_de_pre_tool_use_de_cada_host_es_la_de_hoy():
    for host, herramientas in HOY.items():
        for herramienta, chequeos in herramientas.items():
            corridos, comandos = corren(host, herramienta)
            assert tuple(corridos) == chequeos, (host, herramienta, corridos, chequeos)
            assert [script for script, _ in comandos] == ["despachar.py"], (
                "un solo proceso por herramienta, el despachador: %s %s %r" % (host, herramienta, comandos))
        todas = {herramienta for herramientas_, _, _ in manejadores_pre(host) for herramienta in herramientas_}
        assert todas == set(herramientas), (host, todas)


def test_cada_guard_corre_y_bloquea_como_hoy_en_cada_host_y_herramienta():
    with temporal() as base:
        instancia = Instancia(base)
        trabajos = [(host, herramienta, caso, edicion) for host, herramientas in HOY.items() for herramienta, chequeos in herramientas.items()
                    for edicion, casos in ((True, CASOS_DE_EDICION), (False, CASOS_DE_SHELL)) if (chequeos == EDICION) == edicion
                    for caso in casos]
        with ThreadPoolExecutor(HILOS) as grupo:
            problemas = [p for lista in grupo.map(lambda t: _caso(instancia, *t), trabajos) for p in lista]
        assert len(trabajos) == 41, len(trabajos)
        assert problemas == [], "\n".join(problemas)
        assert instancia.marcas_abiertas() == [] and instancia.fallas() == [], (instancia.marcas_abiertas(), instancia.fallas())


def _dos_decisiones(instancia, host, ui=False):
    herramientas = list(HOY[host])
    edicion, shell = herramientas[0], herramientas[-1]
    _, ((_, args_edicion),) = corren(host, edicion)
    _, ((_, args_shell),) = corren(host, shell)

    def tres(herramienta, args, chequeos, **extra):
        salidas = []
        for chequeo in (*chequeos, None):
            entrada = payload(host, herramienta, sesion_nueva(), str(instancia.raiz), ui=ui, **extra)
            salidas.append(instancia.correr("despachar.py", con_plazo(args), entrada) if chequeo is None else
                           instancia.correr(chequeo + ".py", solo(host), entrada))
        return salidas

    bloqueos = tres(edicion, args_edicion, EDICION, agente="writer-sin-capa", ruta=str(instancia.web / "a.sql"))
    mezcla = tres(shell, args_shell, SHELL, agente="writer-sql", comando="git -C %s commit -m x" % instancia.db.as_posix())
    return bloqueos, mezcla


def test_se_combinan_dos_decisiones_como_las_muestra_cada_host():
    with temporal() as base:
        instancia = Instancia(base)
        (vc, wg, claude), (wg2, gc, claude2) = _dos_decisiones(instancia, "claude-code")
        assert claude == (2, b"", (bloqueo_de_claude(vc) + "\n\n" + bloqueo_de_claude(wg) + "\n").encode("utf-8")), claude
        assert json.loads(gc[1].decode("utf-8"))["hookSpecificOutput"]["permissionDecision"] == "ask", gc
        assert claude2 == wg2, "en Claude Code gana bloquear, y se muestra solo el motivo de writer_guard: %r" % (claude2,)

        (vc, wg, codex), (wg2, gc, codex2) = _dos_decisiones(instancia, "codex")
        assert razon_de_codex(codex) == razon_de_codex(vc) + "\n\n" + razon_de_codex(wg), codex
        assert "guard-comandos pregunta" in razon_de_codex(gc) and codex2 == wg2, "en Codex gana bloquear: %r" % (codex2,)

        for ui, ultima in ((False, SIN_PANTALLA), (True, None)):
            (vc, wg, pi), (wg2, gc, pi2) = _dos_decisiones(instancia, "pi", ui=ui)
            assert decision_de_pi(pi) == {"accion": "bloquear", "texto": decision_de_pi(vc)["texto"] + "\n\n" + decision_de_pi(wg)["texto"]}, pi
            assert decision_de_pi(gc)["accion"] == ("preguntar" if ui else "bloquear"), gc
            assert decision_de_pi(pi2) == {"accion": "bloquear", "texto": decision_de_pi(wg2)["texto"] + "\n\n" + decision_de_pi(gc)["texto"]}, (
                "en Pi salen todos los motivos, como los juntaba el shim: %r" % (pi2,))
            assert (ultima is None) or ultima in decision_de_pi(pi2)["texto"], pi2
        assert instancia.marcas_abiertas() == [] and instancia.fallas() == []


VARIANTES = (("claude-code", False), ("codex", False), ("pi", False), ("pi", True))


def bloqueos_anotados(instancia):
    ruta = instancia.raiz / ".claude" / "medicion" / "bloqueos.jsonl"
    return [json.loads(linea) for linea in ruta.read_bytes().splitlines()] if ruta.is_file() else []


def _lo_que_anota_la_pila(instancia, agente, comando):
    salidas, esperadas = [], []
    for host, ui in VARIANTES:
        herramienta = list(HOY[host])[-1]
        _, ((_, args),) = corren(host, herramienta)
        sesion = sesion_nueva()
        entrada = payload(host, herramienta, sesion, str(instancia.raiz), agente=agente, ui=ui, comando=comando)
        salidas.append(instancia.correr("despachar.py", con_plazo(args), entrada))
        esperadas.append((host, sesion))
    return salidas, esperadas


def test_la_linea_de_una_pregunta_que_bloqueo_writer_guard_dice_bloqueo_en_cada_host():
    with temporal() as base:
        instancia = Instancia(base)
        commit = "git -C %s commit -m x" % instancia.db.as_posix()
        salidas, esperadas = _lo_que_anota_la_pila(instancia, "writer-sql", commit)
        assert bloqueo_de_claude(salidas[0]) and razon_de_codex(salidas[1]), salidas
        assert [decision_de_pi(salida)["accion"] for salida in salidas[2:]] == ["bloquear", "bloquear"], salidas
        lineas = [(x["clave"], x["host"], x["accion"], x["sesion"]) for x in bloqueos_anotados(instancia)]
        assert lineas == [("repo-de-solo-lectura", host, "bloqueo", sesion) for host, sesion in esperadas], lineas
        assert instancia.marcas_abiertas() == [] and instancia.fallas() == [], (instancia.marcas_abiertas(), instancia.fallas())


def test_una_pregunta_sola_y_un_bloqueo_de_guard_comandos_se_anotan_como_hoy_por_el_despachador():
    with temporal() as base:
        instancia = Instancia(base)
        commit = "git -C %s commit -m x" % instancia.db.as_posix()
        preguntas, de_la_pregunta = _lo_que_anota_la_pila(instancia, None, commit)
        assert json.loads(preguntas[0][1].decode("utf-8"))["hookSpecificOutput"]["permissionDecision"] == "ask", preguntas[0]
        assert [decision_de_pi(salida)["accion"] for salida in preguntas[2:]] == ["bloquear", "preguntar"], preguntas
        forzados, del_forzado = _lo_que_anota_la_pila(instancia, "writer-sql", "git push --force origin main")
        assert bloqueo_de_claude(forzados[0]).count(PUSH_FORZADO) == 1, forzados[0]
        lineas = [(x["clave"], x["host"], x["accion"], x["sesion"]) for x in bloqueos_anotados(instancia)]
        assert lineas == ([("repo-de-solo-lectura", host, accion, sesion)
                           for (host, sesion), accion in zip(de_la_pregunta, ("pregunta", "bloqueo", "bloqueo", "pregunta"))]
                          + [("push-forzado", host, "bloqueo", sesion) for host, sesion in del_forzado]), lineas
        assert instancia.fallas() == [], instancia.fallas()


ESCRIBIR = "def _escribir(claves, evento, raiz, host, crudo, pregunta):\n"


def _sembrar_al_escribir(texto):
    assert texto.count(ESCRIBIR) == 1
    return texto.replace(ESCRIBIR, ESCRIBIR + "    raise KeyboardInterrupt('sembrada al anotar')\n")


def test_sin_poder_escribir_la_medicion_la_pila_decide_igual_y_la_falla_queda_anotada_sin_el_comando():
    salidas, instancias = {}, {}
    with temporal() as base:
        for nombre in ("sana", "rota", "sembrada"):
            (base / nombre).mkdir()
            scripts = copia_de_scripts(base / nombre, {"guard_comandos.py": _sembrar_al_escribir}) if nombre == "sembrada" else None
            instancia = instancias[nombre] = Instancia(base / nombre, scripts=scripts)
            if nombre == "rota":
                (instancia.raiz / ".claude" / "medicion").write_bytes(b"no es una carpeta")
            commit = "git -C %s commit -m rama-secreta" % instancia.db.as_posix()
            ruta = instancia.db.as_posix().encode("utf-8")
            salidas[nombre] = [(codigo, texto.replace(ruta, b"<db>"), error.replace(ruta, b"<db>")) for agente in ("writer-sql", None)
                               for codigo, texto, error in _lo_que_anota_la_pila(instancia, agente, commit)[0]]
        assert salidas["rota"] == salidas["sana"] and salidas["sembrada"] == salidas["sana"], salidas
        assert (instancias["rota"].raiz / ".claude" / "medicion").read_bytes() == b"no es una carpeta"
        for nombre in ("rota", "sembrada"):
            crudo = instancias[nombre].estado("fallas-de-hooks.jsonl").read_bytes()
            for parte in (b"rama-secreta", b"commit"):
                assert parte not in crudo, (nombre, parte, crudo)
            anotadas = [(falla["hook"], falla["evento"]) for falla in map(json.loads, crudo.splitlines())]
            assert anotadas == [("guard_comandos", PRE[host]) for host, _ in VARIANTES] * 2, (nombre, anotadas)
            assert bloqueos_anotados(instancias[nombre]) == [] and instancias[nombre].marcas_abiertas() == [], nombre
        assert {falla["tipo"] for falla in instancias["sembrada"].fallas()} == {"KeyboardInterrupt"}, instancias["sembrada"].fallas()
        assert len(bloqueos_anotados(instancias["sana"])) == 8 and instancias["sana"].fallas() == [], instancias["sana"].fallas()


def roto(nombre, fuente="raise ImportError('%s roto a propósito')\n"):
    return {nombre + ".py": lambda _: fuente.replace("%s", nombre)}


NO_CARGAN = (("raise ImportError('%s roto a propósito')\n", "ImportError", "%s roto a propósito"), ("esto no es python\n", "SyntaxError", "invalid syntax"),
             ("import sys\nsys.exit(3)\n", "SystemExit", "3"))


def lo_anotado(instancia):
    return [(falla["hook"], falla["evento"], falla["tipo"], falla["mensaje"]) for falla in instancia.fallas()]


def test_en_codex_y_en_pi_un_chequeo_que_no_importa_bloquea_en_la_fase_pre_y_los_demas_corren():
    for nombre in SHELL:
        with temporal() as base:
            instancia = Instancia(base, scripts=copia_de_scripts(base, roto(nombre)))
            mensaje = no_pudo(nombre, "ImportError: %s roto a propósito" % nombre)
            for host, herramienta in (("codex", "Bash"), ("pi", "bash")):
                _, ((_, args),) = corren(host, herramienta)

                def salida(comando, evento=None, agente="writer-sql"):
                    entrada = payload(host, herramienta, sesion_nueva(), str(instancia.raiz), agente=agente, comando=comando, evento=evento)
                    return instancia.correr("despachar.py", con_plazo(args), entrada)

                bloqueo = salida("echo ok")
                if host == "codex":
                    assert razon_de_codex(bloqueo) == mensaje, bloqueo
                else:
                    assert decision_de_pi(bloqueo) == {"accion": "bloquear", "texto": mensaje}, bloqueo
                if nombre == "guard_comandos":
                    assert salida("echo ok", agente=None) == bloqueo, ("también sin un agente que escribe", host)
                if nombre == "writer_guard":
                    forzado = salida("git push --force origin main")
                    texto = razon_de_codex(forzado) if host == "codex" else decision_de_pi(forzado)["texto"]
                    assert texto.startswith(mensaje + "\n\n" + PUSH_FORZADO), (
                        "sin cortocircuito: guard_comandos corre después del que no importó: %r" % texto)
                assert salida("echo ok", "tool_result" if host == "pi" else "PostToolUse") == SILENCIO, "fuera de la fase pre, no bloquea"
            assert instancia.marcas_abiertas() == [] and instancia.fallas() == [], (instancia.marcas_abiertas(), instancia.fallas())


def con_la_entrada_en_un_archivo(instancia, args, entrada):
    ruta = instancia.base / "entrada.json"
    ruta.write_text(json.dumps(entrada), encoding="utf-8")
    with open(ruta, "rb") as archivo:
        r = subprocess.run([sys.executable, str(instancia.scripts / "despachar.py"), *args], stdin=archivo, capture_output=True, env=instancia.env,
                           cwd=str(instancia.raiz), timeout=ESPERA)
        return (r.returncode, r.stdout, r.stderr), os.lseek(archivo.fileno(), 0, os.SEEK_CUR), ruta.stat().st_size


def test_en_claude_code_un_chequeo_que_no_importa_sale_con_1_sin_leer_la_entrada_y_queda_anotado():
    for nombre, herramienta, extra in (("guard_comandos", "Bash", {"comando": "git push --force origin main"}),
                                       ("verificar_capa", "Edit", {"ruta": "a.sql"})):
        for agente, (fuente, tipo, motivo) in zip((None, "writer-sql", None), NO_CARGAN):
            motivo = motivo.replace("%s", nombre)
            with temporal() as base:
                instancia = Instancia(base, scripts=copia_de_scripts(base, roto(nombre, fuente)))
                _, ((_, args),) = corren("claude-code", herramienta)
                entrada = payload("claude-code", herramienta, sesion_nueva(), str(instancia.raiz), agente=agente, **extra)
                salida, leido, _ = con_la_entrada_en_un_archivo(instancia, con_plazo(args), entrada)
                linea = "odd-ws: el chequeo %s no carga (%s: %s" % (nombre, tipo, motivo)
                assert salida[:2] == (1, b"") and salida[2].startswith(linea.encode("utf-8")) and salida[2].count(b"\n") == 1, (nombre, agente, salida)
                assert leido == 0, "la entrada le queda entera al lanzador: leyó %d" % leido
                [anotada] = lo_anotado(instancia)
                assert anotada[:3] == (nombre, "PreToolUse", tipo) and anotada[3].startswith(motivo), instancia.fallas()
                assert instancia.marcas_abiertas() == [], instancia.marcas_abiertas()
    with temporal() as base:
        instancia = Instancia(base)
        entrada = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), comando="echo ok")
        salida, leido, _ = con_la_entrada_en_un_archivo(instancia, ["--plazo", "60", "otro_chequeo"], entrada)
        assert salida[:2] == (1, b"") and leido == 0, (salida, leido)
        assert salida[2].startswith("odd-ws: el chequeo otro_chequeo no carga (ImportError: otro_chequeo no es un chequeo del despachador".encode()), salida
        assert [falla[0] for falla in lo_anotado(instancia)] == ["otro_chequeo"], instancia.fallas()
        instancia.estado("fallas-de-hooks.jsonl").unlink()
        salida, leido, tamano = con_la_entrada_en_un_archivo(instancia, ["--plazo", "60", *SHELL], entrada)
        assert salida == SILENCIO and leido == tamano and instancia.fallas() == [], ("control: sano, la lee entera", salida, leido, tamano)


def test_en_claude_code_un_adaptador_que_no_carga_sale_con_1_en_cada_hook_y_le_deja_la_entrada_al_lanzador():
    for archivo in ("odd_ws/hosts/claude_code.py", "odd_ws/transcripcion.py"):
        with temporal() as base:
            instancia = Instancia(base, scripts=copia_de_scripts(base, {archivo: lambda _: "raise ImportError('adaptador roto')\n"}))
            for script, args, entrada in corridas_de_cada_hook(str(instancia.raiz), str(instancia.web / "a.sql")):
                (codigo, salida, error), leido, _ = con_la_entrada_en_un_archivo(instancia, [script, *args], entrada)
                caso = archivo, script, entrada["hook_event_name"]
                assert (codigo, salida, leido) == (1, b"", 0) and b"adaptador roto" in error, (caso, codigo, salida, leido, error)


def test_en_claude_code_writer_guard_que_no_importa_frena_solo_a_un_writer_y_queda_anotado():
    with temporal() as base:
        instancia = Instancia(base, scripts=copia_de_scripts(base, roto("writer_guard")))
        mensaje = no_pudo("writer_guard", "ImportError: writer_guard roto a propósito")
        anotada = ("writer_guard", "PreToolUse", "ImportError", "writer_guard roto a propósito")

        def salida(herramienta, agente, evento=None, **extra):
            _, ((_, args),) = corren("claude-code", herramienta)
            entrada = payload("claude-code", herramienta, sesion_nueva(), str(instancia.raiz), agente=agente, evento=evento, **extra)
            return instancia.correr("despachar.py", con_plazo(args), entrada)

        assert bloqueo_de_claude(salida("Bash", "writer-sql", comando="echo ok")) == mensaje
        assert bloqueo_de_claude(salida("Edit", "writer-sql", ruta="notas.txt")) == mensaje
        texto = bloqueo_de_claude(salida("Bash", "writer-sql", comando="git push --force origin main"))
        assert texto.startswith(mensaje + "\n\n" + PUSH_FORZADO), "sin cortocircuito: guard_comandos corre después: %r" % texto
        assert lo_anotado(instancia) == [anotada] * 3, instancia.fallas()
        assert salida("Bash", "writer-sql", evento="PostToolUse", comando="echo ok") == SILENCIO, "fuera de la fase pre, no bloquea"
        instancia.estado("fallas-de-hooks.jsonl").unlink()
        assert salida("Edit", None, ruta=str(instancia.raiz / ".claude" / "agents" / "writer-sql.md")) == SILENCIO
        assert salida("Bash", None, comando="echo writer-sql") == SILENCIO, "no frena"
        assert lo_anotado(instancia) == [anotada] * 2 + [("guard_comandos", *anotada[1:])], ("el guard lo usa y dice que no miró", instancia.fallas())
        texto = bloqueo_de_claude(salida("Bash", None, comando="git push --force origin writer-sql"))
        assert texto.startswith(PUSH_FORZADO) and instancia.marcas_abiertas() == [], (texto, instancia.marcas_abiertas())


def test_una_excepcion_interna_deja_pasar_y_la_anota_con_el_nombre_del_chequeo():
    sembrada = "\n\ndef decidir(*args, **kwargs):\n    raise RuntimeError('falla sembrada en decidir')\n"
    for roto, decide in (("writer_guard", "guard_comandos"), ("guard_comandos", "writer_guard")):
        with temporal() as base:
            scripts = copia_de_scripts(base, {roto + ".py": lambda texto: texto.replace("\nif __name__ == \"__main__\":\n    sys.exit(main())",
                                                                                        sembrada + "\n\nif __name__ == \"__main__\":\n    sys.exit(main())")})
            assert "falla sembrada" in (scripts / (roto + ".py")).read_text(encoding="utf-8")
            instancia = Instancia(base, scripts=scripts)
            comando = "git push --force origin main" if decide == "guard_comandos" else "git -C %s stash" % instancia.web.as_posix()
            entrada = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="writer-sql", comando=comando)
            esperado = instancia.correr(decide + ".py", solo("claude-code"), entrada)
            assert esperado[0] == 2, esperado
            _, ((_, args),) = corren("claude-code", "Bash")
            entrada = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="writer-sql", comando=comando)
            assert instancia.correr("despachar.py", con_plazo(args), entrada) == esperado, roto
            fallas = [(falla["hook"], falla["evento"], falla["tipo"], falla["mensaje"]) for falla in instancia.fallas()]
            assert fallas == [(roto, "PreToolUse", "RuntimeError", "falla sembrada en decidir")], fallas
            assert instancia.fallas()[0]["sesion"] == entrada["session_id"], instancia.fallas()
            assert instancia.marcas_abiertas() == []


def test_lo_que_imprime_un_chequeo_no_ensucia_lo_que_contesta_el_despachador():
    ruidoso = ("\n\n_decide = decidir\n\n\ndef decidir(*args, **kwargs):\n    import atexit\n    print('al correr')\n    os.system('echo un programa')\n"
               "    atexit.register(print, 'al salir')\n    return _decide(*args, **kwargs)\n")
    al_final = "\n\nif __name__ == \"__main__\":"
    with temporal() as base:
        scripts = copia_de_scripts(base, {"guard_comandos.py": lambda texto: texto.replace(al_final, ruidoso + al_final)})
        instancia = Instancia(base, scripts=scripts)
        for host, herramienta in (("claude-code", "Bash"), ("codex", "Bash"), ("pi", "bash")):
            _, ((_, args),) = corren(host, herramienta)
            for comando in ("git push --force origin main", "echo ok"):
                salidas = []
                for carpeta in (AQUI, scripts):
                    instancia.scripts = carpeta
                    entrada = payload(host, herramienta, "s1", str(instancia.raiz), comando=comando)
                    salidas.append(instancia.correr("despachar.py", con_plazo(args), entrada))
                assert salidas[0] == salidas[1] and (salidas[0] == SILENCIO) == (comando == "echo ok"), (host, comando, salidas)


def test_disabled_hooks_apaga_solo_su_chequeo():
    for apagado, decide in ((["guard_comandos"], "writer_guard"), (["writer_guard"], "guard_comandos"), ([], None)):
        with temporal() as base:
            instancia = Instancia(base, disabled=apagado)
            _, ((_, args),) = corren("claude-code", "Bash")
            solos = []
            for chequeo in SHELL:
                entrada = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="writer-sql",
                                  comando="git push --force origin main")
                solos.append(instancia.correr(chequeo + ".py", solo("claude-code"), entrada))
            entrada = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="writer-sql",
                              comando="git push --force origin main")
            junto = instancia.correr("despachar.py", con_plazo(args), entrada)
            if decide is None:
                assert junto == (2, b"", (bloqueo_de_claude(solos[0]) + "\n\n" + bloqueo_de_claude(solos[1]) + "\n").encode("utf-8")), junto
            else:
                assert solos[SHELL.index(apagado[0])] == SILENCIO, solos
                assert junto == solos[SHELL.index(decide)], (apagado, junto)


def test_el_prefiltro_writer_sigue_igual():
    with temporal() as base:
        scripts = copia_de_scripts(base, {"writer_guard.py": lambda _: "raise ImportError('roto')\n"})
        instancia = Instancia(base, scripts=scripts)
        _, ((_, args),) = corren("claude-code", "Bash")
        sin_writer = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="revisor-sql", comando="git status")
        hoy = instancia.correr("guard_comandos.py", solo("claude-code"), sin_writer)
        sin_writer = dict(sin_writer, session_id=sesion_nueva())
        junto = instancia.correr("despachar.py", con_plazo(args), sin_writer)
        assert junto == hoy and b"no pudo correr" not in junto[1] + junto[2] and instancia.fallas() == [], (
            "sin writer- en la entrada, el despachador ni importa writer_guard: %r, hoy %r, %r" % (junto, hoy, instancia.fallas()))
        con_writer = payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), agente="writer-sql", comando="echo ok")
        assert b"su chequeo writer_guard no pudo correr" in instancia.correr("despachar.py", con_plazo(args), con_writer)[2]
    for crudo, anotan in ((b"{no es json", ["guard_comandos"]), (b"{writer-x no es json", ["writer_guard", "guard_comandos"])):
        with temporal() as base:
            instancia = Instancia(base)
            for chequeo in SHELL:
                assert instancia.correr(chequeo + ".py", solo("claude-code"), crudo) == SILENCIO
            hoy = sorted((falla["hook"], falla["tipo"]) for falla in instancia.fallas())
            instancia.estado("fallas-de-hooks.jsonl").unlink(missing_ok=True)
            assert instancia.correr("despachar.py", con_plazo(args), crudo) == SILENCIO
            junto = sorted((falla["hook"], falla["tipo"]) for falla in instancia.fallas())
            assert [hook for hook, _ in hoy] == sorted(anotan) and junto == hoy, (crudo, hoy, junto)


def test_la_marca_de_cada_chequeo_se_abre_antes_de_importarlo():
    for nombre, herramienta in (("writer_guard", "Bash"), ("guard_comandos", "Bash"), ("verificar_capa", "Edit")):
        _la_marca_se_abre_antes_de_importar(nombre, herramienta)


def _la_marca_se_abre_antes_de_importar(nombre, herramienta):
    with temporal() as base:
        scripts = copia_de_scripts(base, {nombre + ".py": lambda _: "import time\ntime.sleep(300)\n"})
        instancia = Instancia(base, scripts=scripts)
        _, ((_, args),) = corren("claude-code", herramienta)
        extra = {"comando": "echo ok"} if herramienta == "Bash" else {"ruta": "a.sql"}
        entrada = payload("claude-code", herramienta, sesion_nueva(), str(instancia.raiz), agente="writer-sql", **extra)
        proceso = subprocess.Popen([sys.executable, str(scripts / "despachar.py"), *con_plazo(args)], stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=instancia.env, cwd=str(instancia.raiz))
        try:
            proceso.stdin.write(json.dumps(entrada).encode("utf-8"))
            proceso.stdin.close()
            limite, marcas = time.monotonic() + ESPERA, []
            while time.monotonic() < limite and not marcas and proceso.poll() is None:
                time.sleep(0.2)
                carpeta = instancia.estado("hooks-en-curso")
                marcas = [json.loads((carpeta / abierta).read_text(encoding="ascii")) for abierta in instancia.marcas_abiertas()]
                marcas = [marca for marca in marcas if marca["hook"] == nombre]
        finally:
            proceso.kill()
            proceso.wait()
        sesion = entrada["session_id"] if nombre == "writer_guard" else None
        assert [(marca["hook"], marca["evento"], marca.get("sesion")) for marca in marcas] == [(nombre, "PreToolUse", sesion)], marcas


def test_el_arranque_importa_los_chequeos_sin_leer_la_entrada_ni_dejar_bytecode():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        args = [sys.executable, str(scripts / "despachar.py"), "--arranque", "verificar_capa", "writer_guard", "guard_comandos"]
        r = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, env=entorno(base), cwd=str(base), timeout=ESPERA)
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        assert not list(scripts.rglob("__pycache__")), "el arranque no deja bytecode en la carpeta del plugin"
        (scripts / "writer_guard.py").write_text("raise ImportError('roto en el arranque')\n", encoding="utf-8")
        r = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, env=entorno(base), cwd=str(base), timeout=ESPERA)
        lineas = r.stderr.decode("utf-8", "replace").strip().splitlines()
        assert r.returncode == 1 and lineas[-1] == "ImportError: roto en el arranque", r


CONTADOR = """import runpy
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import config_loader

real, cuenta = config_loader.buscar_instancia, sys.argv[2]


def contar(entorno, cwd):
    with open(cuenta, "a", encoding="utf-8") as archivo:
        archivo.write(cwd + "\\n")
    return real(entorno, cwd)


config_loader.buscar_instancia = contar
sys.argv = sys.argv[3:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def instancia_registrada(base):
    instancia = Instancia(base)
    home = base / "home"
    registro = home / ".odd-ws" / "instancias.json"
    registro.parent.mkdir(parents=True)
    registro.write_text(json.dumps({"version": 1, "repos": {str(instancia.web): str(instancia.raiz)}}), encoding="utf-8")
    instancia.env.update(USERPROFILE=str(home), HOME=str(home))
    return instancia


def inicio_de_sesion(cwd):
    return {"hook_event_name": "SessionStart", "source": "startup", "session_id": sesion_nueva(), "cwd": cwd}


def corridas_de_cada_hook(cwd, ruta):
    plazo = ["--plazo", str(PLAZO_HOLGADO)]
    edicion = payload("claude-code", "Edit", sesion_nueva(), cwd, ruta=ruta)
    posterior = dict(payload("claude-code", "Edit", edicion["session_id"], cwd, ruta=ruta, evento="PostToolUse"), tool_response={})
    escritor = payload("claude-code", "Edit", sesion_nueva(), cwd, agente="writer-sql", ruta=ruta)
    sesion = escritor["session_id"]
    fin = {"session_id": sesion, "cwd": cwd, "stop_hook_active": False, "last_assistant_message": "listo"}
    transcripcion = {"agent_transcript_path": ruta + ".jsonl"}
    Path(transcripcion["agent_transcript_path"]).write_text("{}\n", encoding="utf-8")
    return [
        ("verificar_capa.py", plazo, inicio_de_sesion(cwd)),
        ("revisar_turno.py", plazo, {"hook_event_name": "UserPromptSubmit", "prompt": "hola", "session_id": sesion, "cwd": cwd}),
        ("despachar.py", [*plazo, *EDICION], edicion),
        ("despachar.py", [*plazo, *SHELL], payload("claude-code", "Bash", sesion_nueva(), cwd, comando="git status")),
        ("verificar_capa.py", plazo, posterior),
        ("writer_stop.py", plazo, dict(fin, **transcripcion, hook_event_name="SubagentStop", agent_type="writer-sql", agent_id=escritor["agent_id"])),
        ("revisar_turno.py", plazo, dict(fin, hook_event_name="Stop")),
    ]


def test_cada_hook_busca_la_instancia_una_sola_vez_por_proceso_desde_un_repo_registrado():
    with temporal() as creada:
        base = Path(os.path.realpath(creada))
        instancia = instancia_registrada(base)
        contador = base / "contador.py"
        contador.write_text(CONTADOR, encoding="utf-8")
        for indice, (script, args, entrada) in enumerate(corridas_de_cada_hook(str(instancia.web), str(instancia.web / "a.sql"))):
            cuenta = base / ("cuenta-%d.txt" % indice)
            r = subprocess.run([sys.executable, str(contador), str(AQUI), str(cuenta), str(AQUI / script), *args],
                               input=json.dumps(entrada).encode("utf-8"), capture_output=True, env=instancia.env, cwd=str(instancia.web),
                               timeout=ESPERA)
            assert r.returncode in (0, 2) and b"Traceback" not in r.stderr, (script, entrada["hook_event_name"], r)
            assert cuenta.read_text(encoding="utf-8").splitlines() == [str(instancia.web)], (script, entrada["hook_event_name"],
                                                                                              cuenta.read_text(encoding="utf-8"))
        assert instancia.fallas() == [], instancia.fallas()


PRIMER_TOQUE = "odd-ws: estas son las reglas de «sql» del proyecto. ".encode("utf-8")


def bytecode_de(scripts):
    return {p.relative_to(scripts).as_posix(): p.stat().st_mtime_ns for p in scripts.rglob("*.pyc")}


def test_un_hook_guarda_el_bytecode_del_plugin_junto_a_sus_modulos_y_nada_fuera_del_plugin():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        instancia = Instancia(base, scripts=scripts)
        instancia.env.pop("PYTHONDONTWRITEBYTECODE", None)
        args = ["--plazo", str(PLAZO_HOLGADO), *EDICION]

        def editar():
            return instancia.correr("despachar.py", args, payload("claude-code", "Edit", sesion_nueva(), str(instancia.raiz),
                                                                  ruta=str(instancia.web / "a.sql")))

        primera = editar()
        assert primera[:2] == (2, b"") and primera[2].startswith(PRIMER_TOQUE), primera
        guardado = bytecode_de(scripts)
        etiqueta = sys.implementation.cache_tag
        for modulo in ("config_loader", "verificar_capa", "odd_ws/comun", "odd_ws/fallas", "odd_ws/hosts/claude_code"):
            carpeta, nombre = os.path.split(modulo)
            esperado = "/".join(filter(None, (carpeta, "__pycache__", "%s.%s.pyc" % (nombre, etiqueta))))
            assert esperado in guardado, (esperado, sorted(guardado))
        assert not [ruta for ruta in guardado if ruta.startswith("__pycache__/despachar.")], "el script que corre como __main__ no se guarda"
        assert not [ruta for ruta in base.rglob("__pycache__") if scripts not in ruta.parents], "nada fuera de la carpeta del plugin"
        assert editar() == primera
        assert bytecode_de(scripts) == guardado, "con el bytecode vigente no lo reescribe"
        fuente = scripts / "odd_ws" / "eventos.py"
        fuente.write_bytes(fuente.read_bytes() + b"\n")
        assert editar() == primera
        cambiado = {ruta for ruta, momento in bytecode_de(scripts).items() if guardado.get(ruta) != momento}
        assert cambiado == {"odd_ws/__pycache__/eventos.%s.pyc" % etiqueta}, cambiado


A_MEDIAS = """import os, py_compile
_compilar = py_compile.compile
def compilar(fuente, cfile=None, **opciones):
    _compilar(fuente, cfile=cfile, **opciones)
    tamano = os.path.getsize(cfile)
    if tamano > 8192:
        os.truncate(cfile, tamano // 2)
    elif fuente.endswith("alcance.py"):
        os.truncate(cfile, 16)
py_compile.compile = compilar
"""


def test_un_bytecode_que_se_guardo_a_medias_se_borra_y_el_hook_siguiente_corre():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        instancia = Instancia(base, scripts=scripts)
        instancia.env.pop("PYTHONDONTWRITEBYTECODE", None)
        args = ["--plazo", str(PLAZO_HOLGADO), *EDICION]

        def editar():
            return instancia.correr("despachar.py", args, payload("claude-code", "Edit", sesion_nueva(), str(instancia.raiz),
                                                                  ruta=str(instancia.web / "a.sql")))

        (base / "sitio").mkdir()
        (base / "sitio" / "sitecustomize.py").write_text(A_MEDIAS, encoding="utf-8")
        instancia.env["PYTHONPATH"] = str(base / "sitio")
        con_el_disco_lleno = editar()
        assert con_el_disco_lleno[:2] == (2, b"") and con_el_disco_lleno[2].startswith(PRIMER_TOQUE), con_el_disco_lleno
        guardado = set(bytecode_de(scripts))
        assert guardado and not [ruta for ruta in guardado if "verificar_capa" in ruta or "alcance" in ruta], sorted(guardado)
        for ruta in guardado:
            marshal.loads((scripts / ruta).read_bytes()[16:])
        del instancia.env["PYTHONPATH"]
        assert editar() == con_el_disco_lleno, "con el disco libre, corre como siempre"
        assert [ruta for ruta in set(bytecode_de(scripts)) - guardado if "verificar_capa" in ruta], "y guarda lo que faltaba"


def test_si_no_puede_guardar_el_bytecode_el_hook_decide_igual_y_no_deja_rastro():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        instancia = Instancia(base, scripts=scripts)
        args = ["--plazo", str(PLAZO_HOLGADO), *EDICION]

        def editar():
            return instancia.correr("despachar.py", args, payload("claude-code", "Edit", sesion_nueva(), str(instancia.raiz),
                                                                  ruta=str(instancia.web / "a.sql")))

        tapones = [carpeta / "__pycache__" for carpeta in (scripts, scripts / "odd_ws", scripts / "odd_ws" / "hosts")]
        for tapon in tapones:
            tapon.write_bytes(b"")
        antes = sorted(scripts.rglob("*"))
        tapado = editar()
        assert tapado[:2] == (2, b"") and tapado[2].startswith(PRIMER_TOQUE), tapado
        assert all(tapon.is_file() for tapon in tapones) and sorted(scripts.rglob("*")) == antes, "no deja nada en el plugin"
        for tapon in tapones:
            tapon.unlink()
        instancia.env["PYTHONDONTWRITEBYTECODE"] = "1"
        assert editar() == tapado
        assert not list(scripts.rglob("__pycache__")), "PYTHONDONTWRITEBYTECODE manda"
        del instancia.env["PYTHONDONTWRITEBYTECODE"]
        assert editar() == tapado
        assert bytecode_de(scripts), "control: sin tapones ni la variable, sí lo guarda"


def test_con_menos_b_el_hook_decide_igual_y_no_guarda_bytecode():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        instancia = Instancia(base, scripts=scripts)
        instancia.env.pop("PYTHONDONTWRITEBYTECODE", None)
        args = ["--plazo", str(PLAZO_HOLGADO), *EDICION]

        def editar(*banderas):
            entrada = payload("claude-code", "Edit", sesion_nueva(), str(instancia.raiz), ruta=str(instancia.web / "a.sql"))
            r = subprocess.run([sys.executable, *banderas, str(scripts / "despachar.py"), *args], input=json.dumps(entrada).encode("utf-8"),
                               capture_output=True, env=instancia.env, cwd=str(instancia.raiz), timeout=ESPERA)
            return r.returncode, r.stdout, r.stderr

        con_b = editar("-B")
        assert con_b[:2] == (2, b"") and con_b[2].startswith(PRIMER_TOQUE), con_b
        assert not list(scripts.rglob("__pycache__")), "-B manda"
        assert editar() == con_b
        assert bytecode_de(scripts), "control: sin -B sí lo guarda"


def test_doce_hooks_a_la_vez_sin_bytecode_deciden_como_sin_guardarlo_y_no_dejan_temporales():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        instancia = Instancia(base, scripts=scripts)
        instancia.env.pop("PYTHONDONTWRITEBYTECODE", None)
        plazo = ["--plazo", str(PLAZO_HOLGADO)]
        corridas = [
            ("despachar.py", [*plazo, *SHELL], payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz), comando="git status")),
            ("despachar.py", [*plazo, *SHELL], payload("claude-code", "Bash", sesion_nueva(), str(instancia.raiz),
                                                       comando='git -C "%s" reset --hard' % instancia.web.as_posix())),
            ("verificar_capa.py", plazo, {"hook_event_name": "SessionStart", "source": "startup", "session_id": sesion_nueva(),
                                          "cwd": str(instancia.raiz)}),
        ]
        sin_guardar = dict(instancia.env, PYTHONDONTWRITEBYTECODE="1")
        referencia = []
        for script, args, entrada in corridas:
            r = subprocess.run([sys.executable, str(scripts / script), *args], input=json.dumps(entrada).encode("utf-8"), capture_output=True,
                               env=sin_guardar, cwd=str(instancia.raiz), timeout=ESPERA)
            referencia.append((r.returncode, r.stdout, r.stderr))
        assert referencia[0] == SILENCIO and referencia[1][0] == 2 and referencia[2][0] == 0, referencia
        assert not list(scripts.rglob("__pycache__"))
        procesos = []
        for indice in range(12):
            script, args, entrada = corridas[indice % 3]
            proceso = subprocess.Popen([sys.executable, str(scripts / script), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env=instancia.env, cwd=str(instancia.raiz))
            procesos.append((indice % 3, json.dumps(entrada).encode("utf-8"), proceso))
        for _, datos, proceso in procesos:
            proceso.stdin.write(datos)
            proceso.stdin.close()
            proceso.stdin = None
        for caso, _, proceso in procesos:
            salida, errores = proceso.communicate(timeout=ESPERA)
            assert (proceso.returncode, salida, errores) == referencia[caso], (caso, proceso.returncode, salida, errores)
        assert bytecode_de(scripts), "control: guardaron el bytecode"
        restos = sorted(p.name for p in scripts.rglob("*") if ".pyc." in p.name or p.name.startswith("sonda."))
        assert restos == [], restos

SIN_USO_EN_NINGUN_HOOK = {"dataclasses", "inspect", "difflib", "tempfile"}
SIN_USO_EN_NINGUN_CAMINO = SIN_USO_EN_NINGUN_HOOK | {"hashlib", "shutil", "uuid"}
SIN_USO_EN_UN_COMANDO = SIN_USO_EN_NINGUN_CAMINO | {"subprocess", "threading", "argparse"}


def importados_por(instancia, script, args, entrada):
    r = subprocess.run([sys.executable, "-X", "importtime", str(instancia.scripts / script), *args],
                       input=json.dumps(entrada).encode("utf-8"), capture_output=True, env=instancia.env, cwd=str(instancia.raiz),
                       timeout=ESPERA)
    assert r.returncode in (0, 2) and b"Traceback" not in r.stderr and not instancia.fallas(), r
    return {linea.rsplit("|", 1)[1].strip() for linea in r.stderr.decode("utf-8", "replace").splitlines()
            if linea.startswith("import time:") and linea.count("|") == 2}


def test_cada_camino_importa_solo_los_modulos_que_usa():
    with temporal() as base:
        instancia = Instancia(base)
        cwd, ruta = str(instancia.raiz), str(instancia.web / "a.sql")
        plazo = str(PLAZO_HOLGADO)
        verificar, lectora = instancia.raiz / ".claude" / "reglas" / "verificar_sql.py", sesion_nueva()
        verificar.parent.mkdir(parents=True)
        verificar.write_text("REGLAS = ()\n\n\ndef verificar(ctx):\n    return []\n", encoding="utf-8")
        Path(ruta).write_text("select 1\n", encoding="utf-8")
        historial = str(base / "a1.jsonl")
        Path(historial).write_text("{}\n", encoding="utf-8")

        def del_turno(nombre):
            return {"hook_event_name": nombre, "session_id": lectora, "cwd": cwd}

        caminos = [
            ("verificar_capa.py", ["--plazo", plazo], {"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {"file_path": ruta},
                                                       "tool_response": {}, "session_id": lectora, "cwd": cwd}, SIN_USO_EN_NINGUN_CAMINO),
            ("verificar_capa.py", ["--plazo", plazo], payload("claude-code", "Edit", lectora, cwd, ruta=ruta, evento="PostToolUse"),
             SIN_USO_EN_NINGUN_HOOK | {"shutil"}),
            ("revisar_turno.py", ["--plazo", plazo], del_turno("UserPromptSubmit"), SIN_USO_EN_NINGUN_HOOK | {"shutil"}),
            ("revisar_turno.py", ["--plazo", plazo], del_turno("Stop"), SIN_USO_EN_NINGUN_HOOK),
            ("writer_stop.py", ["--plazo", plazo], dict(del_turno("SubagentStop"), agent_type="writer-sql", agent_id="a1", agent_transcript_path=historial),
             SIN_USO_EN_NINGUN_HOOK - {"difflib"}),
            ("verificar_capa.py", ["--plazo", plazo], inicio_de_sesion(cwd), SIN_USO_EN_NINGUN_CAMINO),
            ("despachar.py", ["--plazo", plazo, *EDICION], payload("claude-code", "Edit", sesion_nueva(), cwd, ruta=ruta),
             SIN_USO_EN_NINGUN_CAMINO),
            ("despachar.py", ["--plazo", plazo, *SHELL], payload("claude-code", "Bash", sesion_nueva(), cwd, comando="git status"),
             SIN_USO_EN_UN_COMANDO),
            ("despachar.py", [*solo("pi"), *SHELL], payload("pi", "bash", sesion_nueva(), cwd, comando="git status"),
             SIN_USO_EN_UN_COMANDO | {"urllib.parse"}),
        ]
        sondeo = subprocess.run([sys.executable, "-c", "import pathlib, sys; print('urllib.parse' in sys.modules)"], capture_output=True,
                                env=instancia.env, timeout=ESPERA)
        de_pathlib = {"urllib.parse"} if sondeo.stdout.strip() == b"True" else set()
        for script, args, entrada, ausentes in caminos:
            importados = importados_por(instancia, script, args, entrada)
            assert {"config_loader", "odd_ws.comun"} <= importados, "control: el instrumento ve las importaciones del hook"
            assert not importados & (ausentes - de_pathlib), (script, args, sorted(importados & ausentes))


ESPIA = """import os
import sys

sys.dont_write_bytecode = True


def main():
    print([sys.argv, sys.path, os.getcwd(), sys.stdin.read()])
    print("un error", file=sys.stderr)
    return 5


if __name__ == "__main__":
    sys.exit(main())
"""


def test_el_lanzador_de_claude_code_corre_un_hook_como_si_fuera_el_script_y_usa_su_bytecode_guardado():
    with temporal() as base:
        scripts = copia_de_scripts(base, {})
        (scripts / "espia.py").write_text(ESPIA, encoding="utf-8")
        instancia = Instancia(base, scripts=scripts)
        instancia.env.pop("PYTHONDONTWRITEBYTECODE", None)
        ruta = str(instancia.web / "a.sql")
        Path(ruta).write_text("select 1\n", encoding="utf-8")

        def correr(script, args, entrada, *banderas, lanzado, **extra):
            _borrar(instancia.estado())
            comando = [sys.executable, *banderas, *([str(scripts / "despachar.py"), script] if lanzado else [str(scripts / script)]), *args]
            r = subprocess.run(comando, input=entrada, capture_output=True, env=dict(instancia.env, **extra), cwd=str(instancia.web), timeout=ESPERA)
            anotadas = [(falla["hook"], falla["evento"], falla["tipo"], falla["mensaje"]) for falla in instancia.fallas()]
            return (r.returncode, r.stdout, r.stderr, anotadas, instancia.marcas_abiertas(),
                    sorted(p.name for p in instancia.estado().rglob("*")) if instancia.estado().is_dir() else [])

        instancia.env["CLAUDE_PROJECT_DIR"] = str(instancia.raiz)
        casos = corridas_de_cada_hook(str(instancia.raiz), ruta)
        casos.append(("verificar_capa.py", casos[0][1], dict(casos[4][2], tool_name="Read", tool_input={"file_path": ruta})))
        casos = [(script, args, json.dumps(entrada).encode("utf-8")) for script, args, entrada in casos]
        casos += [(script, casos[0][1], b"{") for script in ("verificar_capa.py", "revisar_turno.py", "writer_stop.py")]
        casos += [("espia.py", ["--plazo", "8", "con espacio"], "ñ".encode("utf-8")), ("writer_stop.py", ["--solapes", "--no-existe"], b"")]
        vistos = set()
        for script, args, entrada in casos:
            variantes = [((), {}), (("-B",), {}), ((), {"PYTHONSAFEPATH": "1"})]
            for banderas, extra in variantes if not vistos else variantes[:2] if script == "espia.py" else variantes[:1]:
                esperado = correr(script, args, entrada, *banderas, lanzado=False, **extra)
                obtenido = correr(script, args, entrada, *banderas, lanzado=True, **extra)
                if b"Traceback" in esperado[2]:
                    assert extra and (obtenido[0], obtenido[1], obtenido[3:]) == (esperado[0], esperado[1], esperado[3:]), (script, obtenido, esperado)
                else:
                    assert obtenido == esperado, (script, args, banderas, extra, obtenido, esperado)
                    vistos.add((esperado[0], bool(esperado[1]), bool(esperado[2]), bool(esperado[3])))
        assert len(vistos) >= 5, "control: hay de todo, y también fallas anotadas: %r" % vistos
        verificar = [sys.executable, "-v", str(scripts / "despachar.py"), "verificar_capa.py", *casos[0][1]]
        r = subprocess.run(verificar, input=casos[0][2], capture_output=True, env=instancia.env, cwd=str(instancia.raiz), timeout=ESPERA)
        leidos = [linea for linea in r.stderr.decode("utf-8", "replace").splitlines() if "matches" in linea and "verificar_capa." in linea]
        assert r.returncode == 0 and leidos and ".pyc" in leidos[0], "lo lee del bytecode que dejaron las corridas de antes: %r" % leidos


def test_un_hook_que_no_se_puede_importar_sale_con_1_por_el_lanzador_como_cuando_era_el_script():
    with temporal() as base:
        scripts = copia_de_scripts(base, {"verificar_capa.py": lambda _: "import no_existe_odd_ws\n", "revisar_turno.py": lambda _: "esto no es python\n"})
        instancia = Instancia(base, scripts=scripts)
        for script, error in (("verificar_capa.py", b"ModuleNotFoundError: No module named 'no_existe_odd_ws'"), ("revisar_turno.py", b"SyntaxError: ")):
            for comando in ([script], ["despachar.py", script]):
                codigo, salida, errores = instancia.correr(comando[0], [*comando[1:], "--plazo", "8"], b"{}")
                assert (codigo, salida) == (1, b"") and errores.strip().splitlines()[-1].startswith(error), (comando, codigo, salida, errores)


def test_los_chequeos_son_los_argumentos_que_no_son_opciones():
    import despachar

    assert despachar.chequeos_de(["--plazo", "8", "verificar_capa", "writer_guard", "--host", "codex"]) == ["verificar_capa", "writer_guard"]
    assert despachar.chequeos_de(["writer_guard", "--host=pi", "--plazo", "x", "guard_comandos", "--arranque"]) == ["writer_guard", "guard_comandos"]
    assert despachar.chequeos_de([]) == [] and despachar.chequeos_de(["--plazo"]) == []
    assert despachar.PREFILTROS == {"writer_guard": __import__("writer_guard").PREFILTRO}, despachar.PREFILTROS
    assert set(despachar.LLAMADAS) == {"verificar_capa", "writer_guard", "guard_comandos"}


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
