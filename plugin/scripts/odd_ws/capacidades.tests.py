import ast
import importlib
import json
import re
import sys
import types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPTS = AQUI.parent
PLUGIN = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
SILENCIO = (0, "", b"")
HOOKS = ("verificar_capa", "writer_guard", "writer_stop", "guard_comandos", "revisar_turno")
DECISIONES_DE_HOOK = ("Bloquear", "Preguntar", "Contexto", "Seguir")
MOTIVO = "motivo-de-prueba"
HOOKS_CLAUDE = PLUGIN / "hooks" / "hooks.json"
HOOKS_CODEX = PLUGIN / "hooks" / "hooks.codex.json"
HOOKS_PI = PLUGIN / "hooks" / "hooks.pi.json"
MANIFIESTO_CLAUDE = PLUGIN / ".claude-plugin" / "plugin.json"
MANIFIESTO_CODEX = PLUGIN / ".codex-plugin" / "plugin.json"
PAQUETE_DE_PI = PLUGIN.parent / "package.json"
EVENTOS_DE_HERRAMIENTA = ("PreToolUse", "PostToolUse")
SIN_MATCHER = ("UserPromptSubmit", "Stop")
MATCHERS_DE_CODEX = {"Edit|Write": "apply_patch", "Bash|PowerShell": "Bash", "Read": None}
ORIGENES_DE_CODEX = {"startup|resume|compact|clear": "startup|resume|compact|clear|fork"}
DESPACHADOR = "despachar"
COMANDO_DE_CLAUDE = re.compile(r'\. "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/odd-python" && odd_python ([a-z_]+)\.py --plazo (\d+)((?: [a-z_]+)*)')
COMANDO_DE_CODEX = re.compile(r'python3 "\$\{PLUGIN_ROOT\}/scripts/([a-z_]+)\.py" --plazo (\d+)((?: [a-z_]+)*) --host codex')
COMANDO_WINDOWS_DE_CODEX = re.compile(
    r'cmd\.exe /d /c call "\$\{PLUGIN_ROOT\}/scripts/odd-python\.cmd" ([a-z_]+)\.py --plazo (\d+)((?: [a-z_]+)*) --host codex')
NOMBRE_DEL_LANZADOR = re.compile(r'^(?:set ")?nombre=([a-z0-9]+)"?$', re.MULTILINE)
EVENTOS_DE_PI = {"SessionStart": ("session_start", "session_compact"), "UserPromptSubmit": ("before_agent_start",),
                 "PreToolUse": ("tool_call",), "PostToolUse": ("tool_result",), "SubagentStop": ("agent_before_settle",),
                 "Stop": ("agent_before_settle",)}
EVENTOS_DE_HERRAMIENTA_DE_PI = ("tool_call", "tool_result")
AGENTES_DE_PI = {"UserPromptSubmit": "principal", "SubagentStop": "writer", "Stop": "principal"}
EVENTOS_DE_AGENTE_DE_PI = {"before_agent_start": ("principal",), "agent_before_settle": ("writer", "principal")}
HERRAMIENTAS_DE_PI = {"Edit": ("edit",), "Write": ("write",), "Read": ("read",), "Bash": ("bash", "bash_background", "monitor"),
                      "PowerShell": ("powershell",)}
SCRIPT_DE_PI = re.compile(r"([a-z_]+)\.py")


def cap():
    return importlib.import_module("odd_ws.capacidades")


def ev():
    return importlib.import_module("odd_ws.eventos")


def adaptadores():
    registro = importlib.import_module("odd_ws.hosts")
    return [(nombre, importlib.import_module("odd_ws.hosts." + nombre)) for nombre in registro.ADAPTADORES]


def hooks():
    return [(nombre, importlib.import_module(nombre)) for nombre in HOOKS]


def eventos_por_punto():
    C, E = cap(), ev()
    return {
        C.PRE: E.Herramienta(fase="pre", tipo="shell", herramienta="Bash", comando="ls"),
        C.POST: E.Herramienta(fase="post", tipo="edicion", herramienta="Edit", rutas=("/w/a.txt",)),
        C.INICIO: E.InicioSesion(origen="startup"),
        C.FIN_SUBAGENTE: E.FinSubagente(agente="writer-x"),
        C.INICIO_TURNO: E.InicioTurno(sesion="s1"),
        C.FIN_TURNO: E.FinTurno(sesion="s1"),
    }


def decisiones():
    E = ev()
    return (E.Bloquear("x"), E.Preguntar("x"), E.Contexto("x"), E.Seguir("x"))


def test_hay_al_menos_un_adaptador_y_es_el_de_claude_code():
    assert [nombre for nombre, _ in adaptadores()][:1] == ["claude_code"]


def test_los_adaptadores_son_claude_code_codex_y_pi_en_ese_orden():
    assert [nombre for nombre, _ in adaptadores()] == ["claude_code", "codex", "pi"]


def test_los_puntos_de_evento_son_los_seis_del_modelo():
    C = cap()
    assert C.PUNTOS_DE_EVENTO == (C.PRE, C.POST, C.INICIO, C.FIN_SUBAGENTE, C.INICIO_TURNO, C.FIN_TURNO)
    assert len(set(C.PUNTOS_DE_EVENTO)) == len(C.PUNTOS_DE_EVENTO)
    assert set(eventos_por_punto()) == set(C.PUNTOS_DE_EVENTO)


def test_cada_adaptador_responde_justo_lo_que_declara_expresable():
    C, E = cap(), ev()
    for nombre, adaptador in adaptadores():
        assert set(adaptador.EXPRESABLES) <= set(C.PUNTOS_DE_EVENTO), nombre
        for punto, evento in eventos_por_punto().items():
            assert adaptador.responder(evento, E.Permitir()) == SILENCIO, (nombre, punto)
            for decision in decisiones():
                expresable = type(decision) in adaptador.EXPRESABLES.get(punto, ())
                salida = adaptador.responder(evento, decision)
                assert (salida != SILENCIO) == expresable, (
                    "%s: %s en %s %s, pero EXPRESABLES dice %s"
                    % (nombre, type(decision).__name__, punto, "responde" if salida != SILENCIO else "calla", expresable))


def test_cada_hook_emite_solo_lo_que_cada_adaptador_puede_expresar():
    for hook, modulo in hooks():
        for nombre, adaptador in adaptadores():
            for punto, tipos in modulo.EMITE.items():
                for tipo in tipos:
                    assert tipo in adaptador.EXPRESABLES.get(punto, ()), (
                        "%s emite %s en %s y el host %s no lo puede expresar: hay que degradarlo en su adaptador, "
                        "que falle cerrado, y declararlo en su MANIFIESTO" % (hook, tipo.__name__, punto, nombre))


def test_emite_usa_puntos_y_decisiones_del_modelo():
    C, E = cap(), ev()
    validas = {getattr(E, nombre) for nombre in DECISIONES_DE_HOOK}
    for hook, modulo in hooks():
        assert modulo.EMITE, hook
        assert set(modulo.EMITE) <= set(C.PUNTOS_DE_EVENTO), hook
        for tipos in modulo.EMITE.values():
            assert tipos and set(tipos) <= validas, hook


def test_emite_nombra_cada_tipo_de_decision_que_el_hook_construye():
    for hook, modulo in hooks():
        arbol = ast.parse(Path(modulo.__file__).read_text(encoding="utf-8"))
        construidas = {nodo.func.id for nodo in ast.walk(arbol)
                       if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in DECISIONES_DE_HOOK}
        declaradas = {tipo.__name__ for tipos in modulo.EMITE.values() for tipo in tipos}
        assert construidas == declaradas, "%s construye %s y EMITE declara %s" % (hook, sorted(construidas), sorted(declaradas))


def test_el_manifiesto_de_cada_adaptador_declara_los_doce_puntos():
    C = cap()
    assert list(C.CAPACIDADES) == ["P%d" % n for n in range(1, 13)]
    for nombre, adaptador in adaptadores():
        assert list(adaptador.MANIFIESTO) == list(C.CAPACIDADES), nombre
        for clave, (estado, nota) in adaptador.MANIFIESTO.items():
            assert estado in C.ESTADOS, (nombre, clave, estado)
            assert isinstance(nota, str), (nombre, clave)
            if estado != C.SOPORTADO:
                assert nota.strip(), "%s: %s es %s y no escribe su fallback" % (nombre, clave, estado)


def test_el_registro_tiene_un_nombre_de_cli_por_adaptador():
    registro = importlib.import_module("odd_ws.hosts")
    assert sorted(registro.NOMBRES.values()) == sorted(registro.ADAPTADORES), registro.NOMBRES
    for cli, nombre in registro.NOMBRES.items():
        assert registro.adaptador(cli) is importlib.import_module("odd_ws.hosts." + nombre), cli


def nativo(adaptador, punto, tipo):
    return tipo in adaptador.EXPRESABLES.get(punto, ()) and tipo not in adaptador.DEGRADACIONES.get(punto, {})


def _enmascarar(valor):
    if isinstance(valor, dict):
        return {clave: _enmascarar(dato) for clave, dato in valor.items()}
    if isinstance(valor, list):
        return [_enmascarar(dato) for dato in valor]
    return MOTIVO if isinstance(valor, str) and MOTIVO in valor else valor


def forma(salida):
    codigo, texto, crudo = salida
    try:
        datos = json.loads(texto) if texto else texto
    except ValueError:
        datos = texto
    return codigo, _enmascarar(datos), MOTIVO if MOTIVO.encode("utf-8") in crudo else crudo


def test_la_forma_de_una_salida_tapa_solo_el_motivo():
    C, E = cap(), ev()
    claude = importlib.import_module("odd_ws.hosts.claude_code")
    evento = eventos_por_punto()[C.PRE]
    bloqueo = forma(claude.responder(evento, E.Bloquear(MOTIVO + " y algo más")))
    assert bloqueo == (2, "", MOTIVO) == forma(claude.responder(evento, E.Bloquear(MOTIVO))), bloqueo
    assert forma(claude.responder(evento, E.Preguntar(MOTIVO))) != bloqueo, "preguntar no tiene la forma de bloquear"
    assert forma(claude.responder(evento, E.Bloquear("otro"))) != bloqueo, "el motivo enmascarado tiene que estar"


def test_cada_degradacion_falla_cerrada_y_se_responde_como_su_destino():
    C, E = cap(), ev()
    for nombre, adaptador in adaptadores():
        assert isinstance(adaptador.DEGRADACIONES, dict), nombre
        assert set(adaptador.DEGRADACIONES) <= set(C.PUNTOS_DE_EVENTO), nombre
        for punto, cambios in adaptador.DEGRADACIONES.items():
            evento = eventos_por_punto()[punto]
            for origen, destino in cambios.items():
                assert origen in adaptador.EXPRESABLES.get(punto, ()), "%s: degrada %s en %s sin declararlo expresable" % (
                    nombre, origen.__name__, punto)
                assert destino is E.Bloquear, "%s: %s en %s se degrada a %s, y solo bloquear falla cerrado" % (
                    nombre, origen.__name__, punto, destino.__name__)
                degradada, propia = adaptador.responder(evento, origen(MOTIVO)), adaptador.responder(evento, destino(MOTIVO))
                assert degradada != SILENCIO and forma(degradada) == forma(propia), (nombre, punto, degradada, propia)


def test_una_decision_que_sale_como_bloqueo_esta_declarada_como_degradada():
    E = ev()
    for nombre, adaptador in adaptadores():
        for punto, evento in eventos_por_punto().items():
            bloqueo = forma(adaptador.responder(evento, E.Bloquear(MOTIVO)))
            for tipo in (E.Preguntar, E.Contexto, E.Seguir):
                salida = adaptador.responder(evento, tipo(MOTIVO))
                if salida == SILENCIO:
                    continue
                declarada = adaptador.DEGRADACIONES.get(punto, {}).get(tipo) is E.Bloquear
                assert (forma(salida) == bloqueo) == declarada, "%s: %s en %s sale %s como un bloqueo y DEGRADACIONES dice %s" % (
                    nombre, tipo.__name__, punto, "igual que" if forma(salida) == bloqueo else "distinto de", declarada)


def test_soportado_implica_que_el_adaptador_expresa_lo_que_pide_sin_degradarlo():
    C = cap()
    assert set(C.REQUISITOS) <= set(C.CAPACIDADES)
    for nombre, adaptador in adaptadores():
        for clave, requisitos in C.REQUISITOS.items():
            cumple = all(nativo(adaptador, punto, tipo) for punto, tipo in requisitos)
            estado, nota = adaptador.MANIFIESTO[clave]
            if estado == C.SOPORTADO:
                assert cumple, "%s: %s está declarado soportado, pero el adaptador no expresa en forma nativa lo que pide" % (
                    nombre, clave)
            else:
                assert nota.strip(), "%s: %s es %s y su nota no explica por qué" % (nombre, clave, estado)


def test_ningun_requisito_se_cumple_sin_pedir_nada():
    C, E = cap(), ev()
    for clave, requisitos in C.REQUISITOS.items():
        assert requisitos, "%s no pide nada, así que cualquier adaptador lo podría declarar soportado" % clave
        for punto, tipo in requisitos:
            assert punto in C.PUNTOS_DE_EVENTO, (clave, punto)
            assert tipo in {E.Permitir} | {getattr(E, nombre) for nombre in DECISIONES_DE_HOOK}, (clave, tipo)
    assert C.REQUISITOS["P11"] == ((C.FIN_TURNO, E.Seguir),), C.REQUISITOS["P11"]
    assert C.REQUISITOS["P12"] == ((C.INICIO_TURNO, E.Permitir),), (
        "el inicio de turno solo necesita que el evento llegue: el adaptador lo declara con Permitir en EXPRESABLES")
    assert (C.CAPACIDADES["P11"], C.CAPACIDADES["P12"]) == ("compuerta de fin de turno del principal", "inicio de turno")


def test_un_punto_que_el_adaptador_no_alcanza_figura_no_disponible():
    C = cap()
    for nombre, adaptador in adaptadores():
        for clave, requisitos in C.REQUISITOS.items():
            alcanza = any(punto in adaptador.EXPRESABLES for punto, _ in requisitos)
            estado = adaptador.MANIFIESTO[clave][0]
            if not alcanza:
                assert estado == C.NO_DISPONIBLE, "%s: %s figura %s y el adaptador no alcanza %s" % (
                    nombre, clave, estado, [punto for punto, _ in requisitos])


def test_cada_adaptador_dice_si_su_cli_precarga_skills():
    for nombre, adaptador in adaptadores():
        assert isinstance(getattr(adaptador, "PRECARGA_SKILLS", None), bool), (
            "%s: PRECARGA_SKILLS decide si verificar_capa saltea el primer toque de un agente que precarga la skill" % nombre)


def test_p5_soportado_implica_saber_que_toco_el_writer():
    C = cap()
    for nombre, adaptador in adaptadores():
        assert isinstance(adaptador.BITACORA, bool), "%s: BITACORA dice si writer_guard le anota al writer" % nombre
        if adaptador.MANIFIESTO["P5"][0] == C.SOPORTADO:
            for puerto in ("archivos_del_writer", "comandos_del_writer"):
                assert callable(getattr(adaptador, puerto, None)), "%s: P5 soportado sin %s" % (nombre, puerto)


def test_un_requisito_degradado_no_puede_figurar_como_soportado():
    C, E = cap(), ev()
    codex = importlib.import_module("odd_ws.hosts.codex")
    assert not nativo(codex, C.PRE, E.Preguntar) and nativo(codex, C.PRE, E.Bloquear)
    assert codex.MANIFIESTO["P3"][0] == C.DEGRADADO, codex.MANIFIESTO["P3"]
    assert all(nativo(codex, punto, tipo) for punto, tipo in C.REQUISITOS["P5"]), "P5 se expresa en Codex"
    assert codex.MANIFIESTO["P5"][0] == C.SOPORTADO, "y writer_stop corre en Codex con la bitácora (F1b)"
    claude = importlib.import_module("odd_ws.hosts.claude_code")
    for clave, requisitos in C.REQUISITOS.items():
        assert all(nativo(claude, punto, tipo) for punto, tipo in requisitos), clave
        assert claude.MANIFIESTO[clave][0] == (C.DEGRADADO if clave == "P11" else C.SOPORTADO), (clave, claude.MANIFIESTO[clave])
    pi = importlib.import_module("odd_ws.hosts.pi")
    assert not nativo(pi, C.PRE, E.Preguntar) and pi.MANIFIESTO["P3"][0] == C.DEGRADADO, pi.MANIFIESTO["P3"]
    assert all(nativo(pi, punto, tipo) for punto, tipo in C.REQUISITOS["P5"]), "P5 se expresa en Pi"
    assert pi.MANIFIESTO["P5"][0] == C.DEGRADADO, "la compuerta corre solo en el hijo de gentle-shell, con el rodeo de F2c"
    assert pi.MANIFIESTO["P6"][0] == C.DEGRADADO, "el nombre lo pone en la tarea la extensión del padre"
    assert pi.MANIFIESTO["P7"][0] == C.DEGRADADO, "los .pi/agents traen la lista de herramientas, pero no las skills precargadas"


def test_la_revision_del_fin_del_turno_corre_en_los_tres_hosts_y_falla_abierta():
    C = cap()
    for nombre, adaptador in adaptadores():
        for clave in ("P11", "P12"):
            assert all(nativo(adaptador, punto, tipo) for punto, tipo in C.REQUISITOS[clave]), (nombre, clave)
        estado, nota = adaptador.MANIFIESTO["P11"]
        assert estado == C.DEGRADADO, "%s: si revisar_turno se cae, el turno cierra igual: %r" % (nombre, adaptador.MANIFIESTO["P11"])
        assert "revisar_turno" in nota and "cierra" in nota and "una sola vez" in nota, (nombre, nota)
        assert adaptador.MANIFIESTO["P12"][0] == C.SOPORTADO, (nombre, adaptador.MANIFIESTO["P12"])
        assert "foto" in adaptador.MANIFIESTO["P12"][1], (nombre, adaptador.MANIFIESTO["P12"])
        assert "pendiente" not in adaptador.MANIFIESTO["P11"][1] + adaptador.MANIFIESTO["P12"][1], nombre
    notas = {nombre: adaptador.MANIFIESTO["P11"][1] for nombre, adaptador in adaptadores()}
    assert "Stop" in notas["claude_code"] and "8" in notas["claude_code"], notas["claude_code"]
    assert "Stop" in notas["codex"] and "hilo raíz" in notas["codex"], notas["codex"]
    assert "agent_before_settle" in notas["pi"] and "padre" in notas["pi"] and "writer_stop" in notas["pi"], notas["pi"]
    assert "agent_id" in adaptadores()[1][1].MANIFIESTO["P12"][1], "en Codex, UserPromptSubmit también corre en los subagentes"
    assert "before_agent_start" in adaptadores()[2][1].MANIFIESTO["P12"][1]


def test_cada_agente_que_genera_un_host_deriva_del_md_de_su_agente_con_el_arreglo_de_su_doctor():
    C = cap()
    plantilla_writer = importlib.import_module("plantilla_writer")
    bootstrap_agentes = importlib.import_module("bootstrap_agentes")
    capas = importlib.import_module("odd_ws.capas")
    registro = importlib.import_module("odd_ws.hosts")
    nombres = ("writer-sql", "revisor-sql", "revisor-diseno")
    for nombre, adaptador in adaptadores():
        cli = next(cli for cli, modulo in registro.NOMBRES.items() if modulo == nombre)
        agentes = [plantilla_writer.agente(bootstrap_agentes.armar(agente, None, cli)) for agente in nombres]
        derivados = [archivo for archivo in adaptador.archivos(agentes) if archivo.fuente is not None]
        if nombre == "claude_code":
            assert derivados == [] and adaptador.MANIFIESTO["P7"][0] == C.SOPORTADO, derivados
            continue
        assert [archivo.fuente for archivo in derivados] == [capas.agente(agente) for agente in nombres], (nombre, derivados)
        assert {archivo.arreglo for archivo in derivados} == {adaptador.ID_AGENTES}, (nombre, derivados)
        assert adaptador.MANIFIESTO["P7"][0] == C.DEGRADADO, (nombre, adaptador.MANIFIESTO["P7"])


def test_las_herramientas_de_los_agentes_de_pi_son_las_que_vigilan_los_hooks_de_pi():
    pi = importlib.import_module("odd_ws.hosts.pi")
    for claude, de_pi in HERRAMIENTAS_DE_PI.items():
        assert pi.HERRAMIENTAS[claude] == de_pi[0], (claude, pi.HERRAMIENTAS.get(claude), de_pi)
    vigiladas = {herramienta for evento, grupo, _ in entradas(leer_json(HOOKS_PI)) for herramienta in grupo.get("tools", ())}
    assert vigiladas == {herramienta for de_pi in HERRAMIENTAS_DE_PI.values() for herramienta in de_pi}, vigiladas


def test_bash_de_claude_code_es_en_pi_cada_herramienta_que_gentle_shell_corre_en_un_shell():
    pi = importlib.import_module("odd_ws.hosts.pi")
    de_shell = {nombre for nombre, tipo in pi.TIPOS.items() if tipo == "shell"}
    assert de_shell == set(HERRAMIENTAS_DE_PI["Bash"]) | set(HERRAMIENTAS_DE_PI["PowerShell"]), de_shell
    assert {nombre: pi.DIALECTOS[nombre] for nombre in de_shell} == {"bash": "posix", "bash_background": "posix", "monitor": "posix",
                                                                    "powershell": "powershell"}, pi.DIALECTOS
    for script in ("writer_guard.py", "guard_comandos.py"):
        for nombre in de_shell:
            assert script in pi.COBERTURA["tool_call"].get(nombre, ()), (script, nombre, pi.COBERTURA["tool_call"])


def leer_json(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def entradas(datos):
    for evento, grupos in datos["hooks"].items():
        for grupo in grupos:
            for hook in grupo["hooks"]:
                yield evento, grupo, hook


def con_matcher(evento, grupo):
    claves = {"hooks"} if evento in SIN_MATCHER else {"matcher", "hooks"}
    assert set(grupo) == claves, "en %s, Claude Code y Codex ignoran el matcher: el grupo lleva %s: %r" % (evento, sorted(claves), grupo)
    return grupo.get("matcher")


def nombre_del_hook(script, chequeos):
    chequeos = chequeos.split()
    assert (script == DESPACHADOR) == (len(chequeos) >= 2), (
        "solo el despachador lleva chequeos, y lleva dos o más, que corren en serie: %r" % ([script, *chequeos],))
    assert all(chequeo in HOOKS for chequeo in chequeos), chequeos
    return " ".join([script, *chequeos])


def corridos(nombre):
    script, *chequeos = nombre.split()
    return chequeos if script == DESPACHADOR else [script]


def de_claude(hook):
    comando = COMANDO_DE_CLAUDE.fullmatch(hook["command"])
    assert comando, '%r no es . "${CLAUDE_PLUGIN_ROOT}/scripts/odd-python" && odd_python <script>.py --plazo N' % hook["command"]
    return nombre_del_hook(comando.group(1), comando.group(3)), comando.group(2)


def bloquea_si_falla(evento, grupo):
    return evento in EVENTOS_DE_HERRAMIENTA and not (evento == "PostToolUse" and grupo.get("matcher") == "Read")


def par_de_codex(evento, grupo, hook):
    claves = {"type", "command", "timeout"} | ({"onFailure"} if bloquea_si_falla(evento, grupo) else set())
    assert set(hook) == claves and hook["type"] == "command", hook
    script, plazo = de_claude(hook)
    matcher = con_matcher(evento, grupo)
    if evento in EVENTOS_DE_HERRAMIENTA:
        assert matcher in MATCHERS_DE_CODEX, "el matcher %r de Claude Code no tiene su traducción a Codex" % matcher
        matcher = MATCHERS_DE_CODEX[matcher]
        if matcher is None:
            return None
    elif evento == "SessionStart":
        assert matcher in ORIGENES_DE_CODEX, "el matcher %r de Claude Code no tiene su traducción a Codex" % matcher
        matcher = ORIGENES_DE_CODEX[matcher]
    return evento, matcher, script, plazo, hook["timeout"]


def de_codex(evento, grupo, hook):
    con_matcher(evento, grupo)
    assert set(hook) == {"type", "command", "commandWindows", "timeout"} and hook["type"] == "command", (
        "Codex ignora args, no tiene onFailure y en Windows corre commandWindows: %r" % hook)
    comando = COMANDO_DE_CODEX.fullmatch(hook["command"])
    assert comando, '%r no es python3 "${PLUGIN_ROOT}/scripts/<script>.py" --plazo N --host codex' % hook["command"]
    en_windows = COMANDO_WINDOWS_DE_CODEX.fullmatch(hook["commandWindows"])
    assert en_windows and en_windows.groups() == comando.groups(), (
        "commandWindows es el mismo comando por odd-python.cmd, que busca python sin el alias de WindowsApps: %r" % hook)
    return evento, grupo.get("matcher"), nombre_del_hook(comando.group(1), comando.group(3)), comando.group(2), hook["timeout"]


def test_los_hooks_de_claude_code_arrancan_por_odd_python_y_los_de_herramienta_bloquean_si_no_arrancan():
    revisados = 0
    for evento, grupo, hook in entradas(leer_json(HOOKS_CLAUDE)):
        revisados += 1
        assert "args" not in hook and COMANDO_DE_CLAUDE.fullmatch(hook["command"]), (
            "en forma de shell, por el lanzador que salta el alias de WindowsApps y lanza python3: %r" % hook)
        if bloquea_si_falla(evento, grupo):
            assert hook.get("onFailure") == "block", "sin onFailure, un hook que no arranca deja pasar la herramienta: %r" % hook
        elif evento == "PostToolUse":
            assert "onFailure" not in hook, "despues de un Read el contenido ya llego: una falla no bloquea: %r" % hook
        else:
            assert "onFailure" not in hook, "en %s, onFailure no bloquea: %r" % (evento, hook)
    assert revisados == 8, revisados


def test_cada_hook_de_claude_code_tiene_su_par_en_codex():
    esperados = [par for par in (par_de_codex(*entrada) for entrada in entradas(leer_json(HOOKS_CLAUDE))) if par is not None]
    registrados = [de_codex(*entrada) for entrada in entradas(leer_json(HOOKS_CODEX))]
    assert registrados == esperados, "\nCodex:  %r\nespera: %r" % (registrados, esperados)
    assert {script for _, _, nombre, _, _ in esperados for script in corridos(nombre)} == set(HOOKS), "los cinco hooks corren en Codex"


def test_revisar_turno_corre_al_empezar_y_al_terminar_el_turno_del_principal_en_los_tres_hosts():
    def de(ruta, lector):
        return [lector(*entrada) for entrada in entradas(leer_json(ruta)) if entrada[0] in SIN_MATCHER]

    claude = de(HOOKS_CLAUDE, lambda evento, grupo, hook: (evento, con_matcher(evento, grupo), *de_claude(hook), hook["timeout"]))
    assert claude == [("UserPromptSubmit", None, "revisar_turno", "8", 30), ("Stop", None, "revisar_turno", "50", 60)], claude
    assert de(HOOKS_CODEX, de_codex) == claude, de(HOOKS_CODEX, de_codex)
    turno = [par for par in (de_pi(*entrada) for entrada in entradas(leer_json(HOOKS_PI))) if par[3] == "revisar_turno"]
    assert turno == [("before_agent_start", None, "principal", "revisar_turno", "8", 30),
                     ("agent_before_settle", None, "principal", "revisar_turno", "50", 60)], turno
    assert list(leer_json(HOOKS_CLAUDE)["hooks"]) == ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "SubagentStop",
                                                      "Stop"], list(leer_json(HOOKS_CLAUDE)["hooks"])
    assert list(leer_json(HOOKS_CODEX)["hooks"]) == list(leer_json(HOOKS_CLAUDE)["hooks"]), list(leer_json(HOOKS_CODEX)["hooks"])


def test_los_hooks_de_codex_solo_traen_description_y_hooks():
    datos = leer_json(HOOKS_CODEX)
    assert set(datos) == {"description", "hooks"}, "Codex rechaza cualquier otra clave arriba: %r" % sorted(datos)
    assert isinstance(datos["description"], str) and datos["description"].strip(), datos["description"]


def pares_de_pi(evento, grupo, hook):
    script, plazo = de_claude(hook)
    herramientas = None
    if evento in EVENTOS_DE_HERRAMIENTA:
        nombres = grupo["matcher"].split("|")
        assert all(nombre in HERRAMIENTAS_DE_PI for nombre in nombres), (
            "el matcher %r de Claude Code no tiene su traducción a Pi" % grupo["matcher"])
        herramientas = [herramienta for nombre in nombres for herramienta in HERRAMIENTAS_DE_PI[nombre]]
    return [(de_pi, herramientas, AGENTES_DE_PI.get(evento), script, plazo, hook["timeout"]) for de_pi in EVENTOS_DE_PI[evento]]


def de_pi(evento, grupo, hook):
    claves = ({"tools", "hooks"} if evento in EVENTOS_DE_HERRAMIENTA_DE_PI else
              {"agente", "hooks"} if evento in EVENTOS_DE_AGENTE_DE_PI else {"hooks"})
    assert set(grupo) == claves, "un grupo de %s lleva %s: %r" % (evento, sorted(claves), grupo)
    if "tools" in grupo:
        assert grupo["tools"] and all(isinstance(nombre, str) for nombre in grupo["tools"]), grupo
    if "agente" in grupo:
        assert grupo["agente"] in EVENTOS_DE_AGENTE_DE_PI[evento], "en %s, el shim corre solo %s: %r" % (
            evento, EVENTOS_DE_AGENTE_DE_PI[evento], grupo)
    assert set(hook) == {"script", "args", "timeout"}, "cada hook de Pi es script, args y timeout, sin comando que partir: %r" % hook
    script = SCRIPT_DE_PI.fullmatch(hook["script"])
    assert script, "script es el nombre del .py en scripts/: %r" % hook
    argumentos = hook["args"]
    assert (argumentos[0], argumentos[-2:]) == ("--plazo", ["--host", "pi"]) and argumentos[1].isdigit(), (
        "los args de Pi son --plazo N, los chequeos del despachador y --host pi: %r" % hook)
    nombre = nombre_del_hook(script.group(1), " ".join(argumentos[2:-2]))
    assert isinstance(hook["timeout"], int) and int(argumentos[1]) * len(corridos(nombre)) <= hook["timeout"] - 2, (
        "el timeout va en segundos, con el plazo de cada chequeo en serie a 2 s o más de él (P6): %r" % hook)
    return evento, grupo.get("tools"), grupo.get("agente"), nombre, argumentos[1], hook["timeout"]


def paridad_con_pi(claude, pi):
    esperados = [par for entrada in entradas(claude) for par in pares_de_pi(*entrada)]
    registrados = [de_pi(*entrada) for entrada in entradas(pi)]
    sin_timeout = [par[:5] for par in registrados], [par[:5] for par in esperados]
    if sin_timeout[0] != sin_timeout[1]:
        return ["Pi no corre los mismos hooks con el mismo --plazo:\nPi:     %r\nespera: %r" % sin_timeout]
    return ["%s de %s: el timeout de Pi, %d, no es el de Claude Code, %d" % (de_pi_[0], de_pi_[3], de_pi_[5], claude_[5])
            for de_pi_, claude_ in zip(registrados, esperados) if de_pi_[5] != claude_[5]]


def test_cada_hook_de_claude_code_tiene_su_par_en_pi():
    esperados = [par for entrada in entradas(leer_json(HOOKS_CLAUDE)) for par in pares_de_pi(*entrada)]
    registrados = [de_pi(*entrada) for entrada in entradas(leer_json(HOOKS_PI))]
    assert paridad_con_pi(leer_json(HOOKS_CLAUDE), leer_json(HOOKS_PI)) == [], paridad_con_pi(leer_json(HOOKS_CLAUDE), leer_json(HOOKS_PI))
    assert {script for par in esperados for script in corridos(par[3])} == set(HOOKS), "los cinco hooks corren en Pi"
    cierre = [par for par in registrados if par[0] == "agent_before_settle"]
    assert cierre == [("agent_before_settle", None, "writer", "writer_stop", "50", 60),
                      ("agent_before_settle", None, "principal", "revisar_turno", "50", 60)], cierre


def test_la_regex_de_los_writers_de_pi_es_el_matcher_de_subagent_stop():
    regex = "^%s$" % importlib.import_module("odd_ws.capas").WRITER_RE.pattern
    for ruta in (HOOKS_CLAUDE, HOOKS_CODEX):
        matchers = [grupo["matcher"] for evento, grupo, _ in entradas(leer_json(ruta)) if evento == "SubagentStop"]
        assert matchers == [regex], (ruta.name, matchers)
    assert leer_json(HOOKS_PI)["writer"] == regex, (
        "el shim marca la tarea de subagent_run y corre la compuerta del hijo con la regex de hooks.pi.json: %r"
        % leer_json(HOOKS_PI).get("writer"))
    assert [grupo for evento, grupo, _ in entradas(leer_json(HOOKS_PI)) if evento == "agent_before_settle"] == [
        {"agente": "writer", "hooks": [{"script": "writer_stop.py", "args": ["--plazo", "50", "--host", "pi"], "timeout": 60}]},
        {"agente": "principal", "hooks": [{"script": "revisar_turno.py", "args": ["--plazo", "50", "--host", "pi"], "timeout": 60}]}]


def test_los_tres_archivos_de_hooks_corren_los_mismos_scripts_con_el_mismo_plazo_y_timeout():
    def juego(pares):
        return sorted({(script, plazo, timeout) for script, plazo, timeout in pares})

    claude = juego((*de_claude(hook), hook["timeout"]) for _, _, hook in entradas(leer_json(HOOKS_CLAUDE)))
    codex = juego(de_codex(*entrada)[2:] for entrada in entradas(leer_json(HOOKS_CODEX)))
    pi = juego(de_pi(*entrada)[3:] for entrada in entradas(leer_json(HOOKS_PI)))
    assert claude == codex == pi, (claude, codex, pi)
    assert paridad_con_pi(leer_json(HOOKS_CLAUDE), leer_json(HOOKS_PI)) == []

    def con(cambiar):
        datos = leer_json(HOOKS_PI)
        cambiar(datos["hooks"])
        return paridad_con_pi(leer_json(HOOKS_CLAUDE), datos)

    assert con(lambda hooks: hooks["tool_result"][0]["hooks"][0].update(timeout=28)) == [
        "tool_result de verificar_capa: el timeout de Pi, 28, no es el de Claude Code, 30"]
    assert con(lambda hooks: hooks["session_start"][0]["hooks"][0].update(timeout=40)) == [
        "session_start de verificar_capa: el timeout de Pi, 40, no es el de Claude Code, 30"]
    otro_plazo = con(lambda hooks: hooks["tool_call"][1]["hooks"][0].update(args=["--plazo", "7", "writer_guard", "guard_comandos", "--host",
                                                                                 "pi"]))
    assert len(otro_plazo) == 1 and otro_plazo[0].startswith("Pi no corre los mismos hooks con el mismo --plazo:"), otro_plazo


def test_los_hooks_de_plazo_8_llevan_un_timeout_de_30_s_en_los_tres_hosts():
    claude = [(*de_claude(hook), hook["timeout"]) for _, _, hook in entradas(leer_json(HOOKS_CLAUDE))]
    codex = [de_codex(*entrada)[2:] for entrada in entradas(leer_json(HOOKS_CODEX))]
    pi = [de_pi(*entrada)[3:] for entrada in entradas(leer_json(HOOKS_PI))]
    for archivo, pares, cuantos in (("hooks.json", claude, 5), ("hooks.codex.json", codex, 4), ("hooks.pi.json", pi, 6)):
        de_8 = [par for par in pares if par[1] == "8"]
        assert len(de_8) == cuantos and {timeout for _, _, timeout in de_8} == {30}, (
            "%s: un hook de --plazo 8 lleva 30 s de timeout, así decide su plazo y no el timeout del CLI, aunque Python tarde en "
            "arrancar: %r" % (archivo, de_8))


def test_los_hooks_de_pi_traen_el_python_de_cada_sistema_y_es_el_de_su_adaptador():
    datos = leer_json(HOOKS_PI)
    assert set(datos) == {"description", "python", "pythonWindows", "writer", "hooks"}, sorted(datos)
    for frase in ("shim", "writer", "agente", "principal"):
        assert isinstance(datos["description"], str) and frase in datos["description"], (frase, datos["description"])
    assert list(datos["hooks"]) == ["session_start", "session_compact", "before_agent_start", "tool_call", "tool_result",
                                    "agent_before_settle"], list(datos["hooks"])
    pi = importlib.import_module("odd_ws.hosts.pi")
    assert (datos["python"], datos["pythonWindows"]) == (pi.PYTHON, pi.PYTHON_EN_WINDOWS), (
        "el shim lanza el python de hooks.pi.json, y el doctor revisa el de pi.py: tienen que ser el mismo")
    assert pi.ARCHIVO_DE_HOOKS == "hooks/hooks.pi.json" and (PLUGIN / pi.ARCHIVO_DE_HOOKS).resolve() == HOOKS_PI.resolve()


def test_la_cobertura_que_revisa_el_doctor_de_pi_es_la_paridad_con_claude_code():
    pi = importlib.import_module("odd_ws.hosts.pi")
    esperada = {}
    for evento, grupo, hook in entradas(leer_json(HOOKS_CLAUDE)):
        scripts = [script + ".py" for script in corridos(de_claude(hook)[0])]
        herramientas = ([herramienta for nombre in grupo["matcher"].split("|") for herramienta in HERRAMIENTAS_DE_PI[nombre]]
                        if evento in EVENTOS_DE_HERRAMIENTA else [AGENTES_DE_PI.get(evento)])
        for evento_de_pi in EVENTOS_DE_PI[evento]:
            for herramienta in herramientas:
                esperada.setdefault(evento_de_pi, {}).setdefault(herramienta, set()).update(scripts)
    cobertura = {evento: {herramienta: set(scripts) for herramienta, scripts in tabla.items()} for evento, tabla in pi.COBERTURA.items()}
    assert cobertura == esperada, "\ndoctor: %r\nespera: %r" % (cobertura, esperada)
    assert pi.EVENTOS_DE_HERRAMIENTA == EVENTOS_DE_HERRAMIENTA_DE_PI, pi.EVENTOS_DE_HERRAMIENTA
    assert pi.AGENTES_POR_EVENTO == EVENTOS_DE_AGENTE_DE_PI, pi.AGENTES_POR_EVENTO
    assert pi.REGEX_DE_WRITER == leer_json(HOOKS_PI)["writer"], pi.REGEX_DE_WRITER
    assert pi.revisar_lista(HOOKS_PI) == [], pi.revisar_lista(HOOKS_PI)
    assert callable(pi.problemas_de_hooks) and isinstance(pi.AYUDA_HOOKS, str) and pi.AYUDA_HOOKS.strip()
    sin_puerto = [nombre for nombre, adaptador in adaptadores() if nombre != "pi" and hasattr(adaptador, "problemas_de_hooks")]
    assert sin_puerto == [], "Claude Code y Codex no suman chequeos de forma a hooks-host (S5): %r" % sin_puerto


def test_el_manifiesto_de_codex_es_el_de_claude_code_con_sus_hooks():
    claude, codex = leer_json(MANIFIESTO_CLAUDE), leer_json(MANIFIESTO_CODEX)
    assert codex["version"] == claude["version"], "las dos versiones tienen que subir juntas: %r" % (
        (codex.get("version"), claude.get("version")),)
    assert (codex["name"], codex["description"]) == (claude["name"], claude["description"]), codex
    assert codex["interface"] == {"displayName": "ODD Workspace"}, codex.get("interface")
    hooks = codex["hooks"]
    assert hooks.startswith("./") and (PLUGIN / hooks).resolve() == HOOKS_CODEX.resolve() and HOOKS_CODEX.is_file(), hooks
    assert "skills" not in codex, "sin skills, Codex descubre skills/ solo"
    assert not (PLUGIN / "plugin.json").exists(), "un plugin.json en la raíz gana sobre los dos y apaga los hooks"


def test_el_paquete_de_pi_tiene_la_version_de_los_otros_manifiestos_y_carga_el_shim_y_las_skills():
    claude, codex, paquete = leer_json(MANIFIESTO_CLAUDE), leer_json(MANIFIESTO_CODEX), leer_json(PAQUETE_DE_PI)
    versiones = {"package.json": paquete.get("version"), ".claude-plugin/plugin.json": claude.get("version"),
                 ".codex-plugin/plugin.json": codex.get("version")}
    assert len(set(versiones.values())) == 1 and claude.get("version"), "las tres versiones tienen que subir juntas: %r" % versiones
    assert paquete["name"] == claude["name"], paquete.get("name")
    assert paquete.get("private") is True, "el paquete no se publica en npm: private evita un npm publish"
    assert paquete.get("type") == "module", "el shim es ESM, y sin type Node avisa en cada suite .test.ts del repo"
    assert paquete["pi"] == {"extensions": ["./plugin/shim/pi.ts"], "skills": ["./plugin/skills"]}, paquete.get("pi")
    assert (PLUGIN / "shim" / "pi.ts").is_file() and (PLUGIN / "skills").is_dir()
    ajenas = sorted(set(paquete) & {"dependencies", "devDependencies", "peerDependencies", "optionalDependencies", "scripts",
                                    "workspaces", "bin"})
    assert ajenas == [], "Pi corre npm install en el clon de una fuente git: %r instalaría o correría algo" % ajenas
    assert not (PLUGIN / "package.json").exists(), "el paquete de Pi es la raíz del repo: Pi no instala una subcarpeta de un repo git"


def test_cada_adaptador_tiene_su_puerto_de_generacion_con_los_mismos_marcadores():
    marcadores = None
    for nombre, adaptador in adaptadores():
        assert callable(adaptador.archivos), nombre
        assert isinstance(adaptador.TEXTOS, dict) and adaptador.TEXTOS, nombre
        for marca, valor in adaptador.TEXTOS.items():
            assert re.fullmatch(r"\{\{host:[a-z][a-z0-9-]*\}\}", marca), (nombre, marca)
            assert isinstance(valor, str) and valor.strip() and "{{host:" not in valor, (nombre, marca)
        marcadores = set(adaptador.TEXTOS) if marcadores is None else marcadores
        assert set(adaptador.TEXTOS) == marcadores, (nombre, set(adaptador.TEXTOS) ^ marcadores)
    assert importlib.import_module("odd_ws.hosts").FUENTE == "claude-code"


def interprete_de(tokens):
    for token in tokens:
        nombre = token.rsplit("/", 1)[-1]
        if nombre in ("odd-python", "odd-python.cmd"):
            return NOMBRE_DEL_LANZADOR.search((PLUGIN / "scripts" / nombre).read_text(encoding="utf-8")).group(1)
    return tokens[0]


def test_cada_adaptador_declara_el_python_que_lanzan_sus_hooks_en_cada_sistema():
    lanzados = {}
    for nombre, adaptador in adaptadores():
        for windows in (False, True):
            ctx = types.SimpleNamespace(plugin=PLUGIN, home=PLUGIN / "sin-home", entorno={}, windows=windows)
            propios = [(origen, tokens) for origen, tokens, propio in adaptador.hooks_registrados(ctx, None) if propio]
            assert propios and all(tokens for _, tokens in propios), (nombre, windows, propios)
            en_windows = {interprete_de(tokens) for origen, tokens in propios if origen.endswith(" (commandWindows)")}
            comunes = {interprete_de(tokens) for origen, tokens in propios if not origen.endswith(" (commandWindows)")}
            if windows:
                assert (en_windows or comunes) == {adaptador.PYTHON_EN_WINDOWS}, (nombre, en_windows, comunes, adaptador.PYTHON_EN_WINDOWS)
            else:
                assert comunes == {adaptador.PYTHON}, (nombre, comunes, adaptador.PYTHON)
        lanzados[nombre] = (adaptador.PYTHON, adaptador.PYTHON_EN_WINDOWS)
    assert lanzados == {"claude_code": ("python3", "python3"), "codex": ("python3", "python"), "pi": ("python3", "python")}, lanzados


def test_cada_adaptador_tiene_su_puerto_del_doctor_con_su_archivo_de_hooks_en_el_plugin():
    archivos = {}
    for nombre, adaptador in adaptadores():
        assert callable(adaptador.version) and callable(adaptador.chequeos) and callable(adaptador.hooks_registrados), nombre
        assert (PLUGIN / adaptador.ARCHIVO_DE_HOOKS).is_file(), (nombre, adaptador.ARCHIVO_DE_HOOKS)
        archivos[nombre] = adaptador.ARCHIVO_DE_HOOKS
    assert archivos == {"claude_code": "hooks/hooks.json", "codex": "hooks/hooks.codex.json", "pi": "hooks/hooks.pi.json"}, archivos


def test_cada_adaptador_declara_su_memoria_y_soportado_implica_el_puerto_que_la_resuelve():
    C = cap()
    estados = {}
    for nombre, adaptador in adaptadores():
        estado, nota = getattr(adaptador, "MEMORIAS", (None, None))
        assert estado in C.ESTADOS and isinstance(nota, str) and nota.strip(), (
            "%s: MEMORIAS dice si el host tiene la memoria en archivos que lee memorias.py, con su nota" % nombre)
        resuelve = callable(getattr(adaptador, "directorio_de_memorias", None))
        assert resuelve == (estado == C.SOPORTADO), "%s: MEMORIAS %s y directorio_de_memorias %s" % (
            nombre, estado, "existe" if resuelve else "falta")
        estados[nombre] = estado
    assert estados == {"claude_code": C.SOPORTADO, "codex": C.NO_DISPONIBLE, "pi": C.NO_DISPONIBLE}, estados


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
