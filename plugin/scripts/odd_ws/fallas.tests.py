import sys

sys.dont_write_bytecode = True

import contextlib
import errno
import importlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []
FALLAS = (".claude", "estado", "fallas-de-hooks.jsonl")
VISTA = (".claude", "estado", "fallas-de-hooks.vista")

from odd_ws import casa_de_pruebas  # noqa: E402


def m():
    return importlib.import_module("odd_ws.fallas")


def archivos():
    return importlib.import_module("odd_ws.archivos")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


class Instancia:
    def __enter__(self):
        self.raiz = Path(os.path.realpath(tempfile.mkdtemp(prefix="fallas-test-")))
        (self.raiz / "workspace.config.json").write_text("{}", encoding="utf-8")
        casa_de_pruebas.aceptar(self.raiz)
        return self

    def anotar(self, mensaje, evento="PostToolUse"):
        m().anotar("verificar_capa", {"hook_event_name": evento}, RuntimeError(mensaje), str(self.raiz))

    def mensajes(self):
        return [entrada["mensaje"] for entrada in m().leer(str(self.raiz))]

    def estado(self):
        return sorted(p.name for p in (self.raiz / ".claude" / "estado").iterdir())

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.raiz, onexc=_quitar)
        else:
            shutil.rmtree(self.raiz, onerror=_quitar)
        if self.raiz.exists():
            SOBRANTES.append(str(self.raiz))


@contextlib.contextmanager
def espia():
    modulo = archivos()
    original = modulo.reemplazar
    llamadas = []

    def reemplazar(ruta, contenido):
        llamadas.append(Path(ruta).parts[-3:])
        return original(ruta, contenido)

    modulo.reemplazar = reemplazar
    try:
        yield llamadas
    finally:
        modulo.reemplazar = original


@contextlib.contextmanager
def reemplazo_que_falla():
    modulo = archivos()
    original = modulo.os.replace

    def falla(*_a, **_k):
        raise OSError(errno.EACCES, "Permission denied")

    modulo.os.replace = falla
    try:
        yield
    finally:
        modulo.os.replace = original


def test_el_recorte_del_tope_y_la_vista_se_escriben_con_archivos_reemplazar():
    assert not hasattr(m(), "_reemplazar"), "la copia privada se fue: la escritura atómica vive en odd_ws.archivos"
    with Instancia() as i:
        with espia() as llamadas:
            for numero in range(m().TOPE + 1):
                i.anotar("falla %d" % numero)
            assert llamadas == [FALLAS], llamadas
            assert m().aviso_de_inicio(str(i.raiz)) is not None
            assert llamadas == [FALLAS, VISTA], llamadas


def test_anotar_guarda_las_ultimas_del_tope_y_el_aviso_sale_una_vez_sin_dejar_temporales():
    with Instancia() as i:
        for numero in range(m().TOPE + 5):
            i.anotar("falla %d" % numero)
        assert i.mensajes() == ["falla %d" % n for n in range(5, m().TOPE + 5)], i.mensajes()
        texto = m().aviso_de_inicio(str(i.raiz))
        assert "hubo %d fallas" % m().TOPE in texto and "falla %d" % (m().TOPE + 4) in texto, texto
        assert m().aviso_de_inicio(str(i.raiz)) is None, "ya se mostró"
        vista = (i.raiz.joinpath(*VISTA)).read_bytes()
        assert vista == m().leer(str(i.raiz))[-1]["id"].encode("ascii"), vista
        assert i.estado() == ["fallas-de-hooks.jsonl", "fallas-de-hooks.vista"], i.estado()


def test_si_el_recorte_falla_anotar_no_lanza_y_el_registro_queda_entero_sin_temporales():
    with Instancia() as i:
        for numero in range(m().TOPE):
            i.anotar("falla %d" % numero)
        with reemplazo_que_falla():
            i.anotar("la que sobra")
            assert m().aviso_de_inicio(str(i.raiz)) is not None, "sin poder guardar la vista, el aviso igual sale"
        assert i.mensajes() == ["falla %d" % n for n in range(m().TOPE)] + ["la que sobra"], i.mensajes()
        assert i.estado() == ["fallas-de-hooks.jsonl"], i.estado()


def test_la_hora_de_una_falla_es_la_de_utc_y_lo_dice():
    import datetime
    with Instancia() as i:
        i.anotar("en utc")
        [anotada] = m().leer(str(i.raiz))
        momento = datetime.datetime.strptime(anotada["momento"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        desfase = abs((datetime.datetime.now(datetime.timezone.utc) - momento).total_seconds())
        assert desfase < 120, (anotada["momento"], desfase)


def test_el_aviso_de_un_subagente_no_gasta_la_vez_de_la_sesion_principal():
    with Instancia() as i:
        i.anotar("la de antes")
        primera = m().aviso_sin_marcar(str(i.raiz))
        assert primera is not None and "la de antes" in primera, primera
        assert m().aviso_sin_marcar(str(i.raiz)) == primera, "sin marcarlo, sigue pendiente"
        assert m().aviso_de_inicio(str(i.raiz)) == primera, "la sesión principal lo recibe igual"
        assert m().aviso_de_inicio(str(i.raiz)) is None and m().aviso_sin_marcar(str(i.raiz)) is None, "visto por la principal"


def marca(raiz, identidad, contenido, edad):
    carpeta = Path(raiz, *m().CORRIDAS.split("/"))
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / (identidad + ".json")
    ruta.write_bytes(contenido)
    momento = time.time() - edad
    os.utime(ruta, (momento, momento))
    return ruta


def test_una_marca_vieja_se_anota_una_sola_vez_y_una_reciente_o_ajena_se_deja():
    with Instancia() as i:
        vieja = marca(i.raiz, "a" * 12, json.dumps({"id": "a" * 12, "momento": "2026-01-01T10:00:00Z", "hook": "writer_guard",
                                                    "evento": "PreToolUse"}).encode("ascii"), 2 * m().VIDA_DE_UNA_CORRIDA)
        rota = marca(i.raiz, "b" * 12, b"{rota", 2 * m().VIDA_DE_UNA_CORRIDA)
        rara = marca(i.raiz, "d" * 12, json.dumps({"momento": "ayer", "hook": "x" * 65, "evento": "Pre Tool"}).encode("ascii"),
                     2 * m().VIDA_DE_UNA_CORRIDA)
        reciente = marca(i.raiz, "c" * 12, b"{}", 1)
        ajena = marca(i.raiz, "otra-cosa", b"{}", 2 * m().VIDA_DE_UNA_CORRIDA)
        assert m().recoger_cortes(str(i.raiz)) == 3
        assert m().recoger_cortes(str(i.raiz)) == 0, "otra corrida no la vuelve a anotar"
        assert not vieja.exists() and not rota.exists() and not rara.exists() and reciente.exists() and ajena.exists()
        primera, segunda, tercera = m().leer(str(i.raiz))
        assert (tercera["id"], tercera["hook"], tercera["evento"]) == ("d" * 12, m().SIN_NOMBRE, None), "de una marca solo se cree su forma"
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", tercera["momento"]), tercera
        assert (primera["id"], primera["momento"], primera["hook"], primera["evento"]) == ("a" * 12, "2026-01-01T10:00:00Z",
                                                                                           "writer_guard", "PreToolUse"), "en orden de inicio"
        assert m().linea(primera) == "2026-01-01T10:00:00Z writer_guard (PreToolUse): Corte: " + m().SIN_TERMINAR
        assert (segunda["id"], segunda["hook"], segunda["evento"], segunda["tipo"]) == ("b" * 12, m().SIN_NOMBRE, None, "Corte"), segunda
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", segunda["momento"]), "una marca ilegible toma la hora de su archivo"


def test_sin_carpeta_de_marcas_o_sin_poder_leerla_recoger_no_lanza():
    with Instancia() as i:
        assert m().recoger_cortes(str(i.raiz)) == 0
        (i.raiz / ".claude" / "estado").mkdir(parents=True)
        (i.raiz / ".claude" / "estado" / "hooks-en-curso").write_bytes(b"no es una carpeta")
        assert m().recoger_cortes(str(i.raiz)) == 0
        assert m().abrir_corrida("verificar_capa", {"hook_event_name": "PostToolUse", "cwd": str(i.raiz)}) is None


def contenido_de_marca(identidad, minuto):
    return json.dumps({"id": identidad, "momento": "2026-12-09T10:%02d:00Z" % minuto, "hook": "writer_guard",
                       "evento": "PreToolUse"}).encode("ascii")


def marcas_que_quedan(raiz):
    carpeta = Path(raiz, *m().CORRIDAS.split("/"))
    return sorted(p.name for p in carpeta.iterdir() if m().MARCA_RE.fullmatch(p.name)) if carpeta.is_dir() else []


RECOGE_Y_ANOTA = """import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0, %r)
from odd_ws import fallas
objetivo = float(sys.argv[1])
while time.time() < objetivo:
    pass
print(fallas.recoger_cortes(sys.argv[2]))
fallas.anotar("verificar_capa", {"hook_event_name": "PostToolUse"}, RuntimeError("proceso " + sys.argv[3]), sys.argv[2])
"""
PROCESOS_A_LA_VEZ = 10
CORTES_A_LA_VEZ = 6
RONDAS_A_LA_VEZ = 2


def test_varios_procesos_a_la_vez_anotan_cada_corte_y_cada_falla_una_sola_vez():
    import collections
    import subprocess
    assert CORTES_A_LA_VEZ + PROCESOS_A_LA_VEZ <= m().TOPE, "que el recorte no esconda una pérdida"
    with Instancia() as i:
        codigo = RECOGE_Y_ANOTA % str(AQUI.parent)
        entorno = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        for ronda in range(RONDAS_A_LA_VEZ):
            registro = i.raiz.joinpath(*FALLAS)
            if registro.exists():
                registro.unlink()
            ids = ["%02d%010x" % (ronda, n) for n in range(CORTES_A_LA_VEZ)]
            for minuto, identidad in enumerate(ids):
                marca(i.raiz, identidad, contenido_de_marca(identidad, minuto), 2 * m().VIDA_DE_UNA_CORRIDA)
            objetivo = time.time() + 3
            procesos = [subprocess.Popen([sys.executable, "-c", codigo, repr(objetivo), str(i.raiz), str(numero)], stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, cwd=str(i.raiz), env=entorno) for numero in range(PROCESOS_A_LA_VEZ)]
            recogidos = 0
            for proceso in procesos:
                salida, error = proceso.communicate(timeout=120)
                assert proceso.returncode == 0 and error == b"", (proceso.returncode, error)
                recogidos += int(salida)
            entradas = m().leer(str(i.raiz))
            cortes = collections.Counter(e["id"] for e in entradas if e["tipo"] == m().CORTE)
            mensajes = collections.Counter(e["mensaje"] for e in entradas if e["tipo"] == "RuntimeError")
            assert cortes == collections.Counter(ids), ("ronda %d: cada corte, una vez" % ronda, cortes)
            assert mensajes == collections.Counter("proceso %d" % n for n in range(PROCESOS_A_LA_VEZ)), ("ronda %d" % ronda, mensajes)
            assert recogidos == CORTES_A_LA_VEZ and marcas_que_quedan(i.raiz) == [], (recogidos, marcas_que_quedan(i.raiz))


def test_con_el_registro_abierto_por_otro_lector_recoger_no_pierde_ningun_corte():
    with Instancia() as i:
        for numero in range(m().TOPE):
            i.anotar("previa %d" % numero)
        ids = ["%012x" % (0xabc000 + n) for n in range(3)]
        for minuto, identidad in enumerate(ids):
            marca(i.raiz, identidad, contenido_de_marca(identidad, minuto), 2 * m().VIDA_DE_UNA_CORRIDA)
        with open(i.raiz.joinpath(*FALLAS), "rb"):
            assert m().recoger_cortes(str(i.raiz)) == 3
            assert [e["id"] for e in m().leer(str(i.raiz)) if e["tipo"] == m().CORTE] == ids, "mientras otro lee, ninguno se pierde"
        assert marcas_que_quedan(i.raiz) == []
        i.anotar("la siguiente")
        entradas = m().leer(str(i.raiz))
        assert len(entradas) == m().TOPE and [e["id"] for e in entradas if e["tipo"] == m().CORTE] == ids, "el recorte vuelve al tope"


def test_si_un_corte_no_se_puede_anotar_su_marca_queda_para_la_corrida_siguiente():
    with Instancia() as i:
        identidad = "e" * 12
        marca(i.raiz, identidad, contenido_de_marca(identidad, 0), 2 * m().VIDA_DE_UNA_CORRIDA)
        registro = i.raiz.joinpath(*FALLAS)
        registro.mkdir(parents=True)
        assert m().recoger_cortes(str(i.raiz)) == 0
        assert marcas_que_quedan(i.raiz) == [identidad + ".json"], "sin poder anotarlo, el corte no se pierde"
        registro.rmdir()
        assert m().recoger_cortes(str(i.raiz)) == 1
        assert [e["id"] for e in m().leer(str(i.raiz))] == [identidad] and marcas_que_quedan(i.raiz) == []


def test_con_el_candado_tomado_recoger_espera_poco_y_deja_la_marca_y_anotar_anota_igual():
    with Instancia() as i:
        identidad = "f" * 12
        marca(i.raiz, identidad, contenido_de_marca(identidad, 0), 2 * m().VIDA_DE_UNA_CORRIDA)
        original = m().ESPERA_DEL_CANDADO
        m().ESPERA_DEL_CANDADO = 0.3
        try:
            with m()._candado(str(i.raiz)) as tomado:
                assert tomado, "control: el candado se toma"
                inicio = time.monotonic()
                assert m().recoger_cortes(str(i.raiz)) == 0
                i.anotar("con el candado ajeno")
                duracion = time.monotonic() - inicio
        finally:
            m().ESPERA_DEL_CANDADO = original
        assert duracion < 2 * 0.3 + 2, "la espera tiene tope: %.1f s" % duracion
        assert marcas_que_quedan(i.raiz) == [identidad + ".json"] and i.mensajes() == ["con el candado ajeno"], i.mensajes()
        assert m().recoger_cortes(str(i.raiz)) == 1, "la corrida siguiente lo recoge"
        assert i.mensajes() == ["con el candado ajeno", m().SIN_TERMINAR], i.mensajes()


def test_un_corte_que_el_registro_ya_tiene_no_se_anota_otra_vez_y_su_marca_se_borra():
    with Instancia() as i:
        identidad = "7" * 12
        abierta = marca(i.raiz, identidad, contenido_de_marca(identidad, 0), 2 * m().VIDA_DE_UNA_CORRIDA)
        original = m().cerrar_corrida
        m().cerrar_corrida = lambda _marca: None
        try:
            assert m().recoger_cortes(str(i.raiz)) == 1
        finally:
            m().cerrar_corrida = original
        assert abierta.exists(), "control: la marca quedó, como si no se hubiera podido borrar"
        assert m().recoger_cortes(str(i.raiz)) == 0, "ya estaba anotado"
        assert [e["id"] for e in m().leer(str(i.raiz))] == [identidad] and not abierta.exists()


CAMPOS = ["evento", "hook", "id", "mensaje", "momento", "tipo"]


def anotar_en(raiz, mensaje, sesion=None):
    payload = {"hook_event_name": "PostToolUse"}
    if sesion is not None:
        payload["session_id"] = sesion
    m().anotar("verificar_capa", payload, RuntimeError(mensaje), str(raiz))


def mostradas(texto):
    return [] if texto is None else [linea.split(": RuntimeError: ", 1)[1] for linea in texto.splitlines() if ": RuntimeError: " in linea]


def vista_de(raiz):
    ruta = Path(raiz).joinpath(*VISTA)
    return ruta.read_bytes() if ruta.exists() else None


def test_cada_falla_anota_el_id_de_sesion_de_su_payload_en_los_tres_cli_y_sin_uno_valido_queda_como_antes():
    with Instancia() as i:
        raiz = str(i.raiz)
        m().anotar("verificar_capa", {"hook_event_name": "PostToolUse", "session_id": "s-claude"}, RuntimeError("claude"), raiz)
        m().anotar("guard_comandos", json.dumps({"hook_event_name": "PreToolUse", "session_id": "s-codex"}).encode("ascii"),
                   RuntimeError("codex"), raiz)
        m().anotar("writer_guard", {"type": "tool_call", "ctx": {"sessionId": "s-pi", "cwd": raiz}}, RuntimeError("pi"), raiz)
        malos = (None, "", "con espacio", 7, ["s1"], "x" * 129, "../afuera")
        for malo in malos:
            m().anotar("writer_stop", {"hook_event_name": "SubagentStop", "session_id": malo}, RuntimeError("mala"), raiz)
        m().anotar("revisar_turno", {"hook_event_name": "Stop"}, RuntimeError("sin"), raiz)
        entradas = m().leer(raiz)
        assert [e.get("sesion") for e in entradas] == ["s-claude", "s-codex", "s-pi"] + [None] * (len(malos) + 1), entradas
        assert all(sorted(e) == sorted(CAMPOS + ["sesion"]) for e in entradas[:3]), entradas[:3]
        assert all(sorted(e) == CAMPOS for e in entradas[3:]), "sin un id válido, la línea es la de antes"
        crudas = i.raiz.joinpath(*FALLAS).read_bytes().splitlines()
        assert crudas[0].endswith(b', "sesion": "s-claude"}') and b"sesion" not in b"".join(crudas[3:]), crudas
        forma = dict(entradas[0])
        with open(i.raiz.joinpath(*FALLAS), "ab") as registro:
            for malo in ("con espacio", 7, ["s1"], ""):
                registro.write(json.dumps(dict(forma, id="%012x" % len(str(malo)), sesion=malo)).encode("ascii") + b"\n")
            registro.write(json.dumps(dict(forma, id="c" * 12, sesion=None)).encode("ascii") + b"\n")
        assert [e["id"] for e in m().leer(raiz)][len(entradas):] == ["c" * 12], "una sesión con otra forma no se cree"


def test_el_corte_de_un_hook_lleva_la_sesion_de_su_corrida():
    with Instancia() as i:
        entorno = {"CLAUDE_PROJECT_DIR": str(i.raiz)}
        con = m().abrir_corrida("writer_guard", json.dumps({"hook_event_name": "PreToolUse", "session_id": "s-a"}).encode("ascii"),
                                entorno)
        sin = m().abrir_corrida("guard_comandos", json.dumps({"hook_event_name": "PreToolUse"}).encode("ascii"), entorno)
        pi = m().abrir_corrida("verificar_capa", {"type": "tool_result", "ctx": {"sessionId": "s-pi"}}, entorno)
        assert json.loads(Path(con).read_bytes())["sesion"] == "s-a" and "sesion" not in json.loads(Path(sin).read_bytes())
        viejo = time.time() - 2 * m().VIDA_DE_UNA_CORRIDA
        for abierta in (con, sin, pi):
            os.utime(abierta, (viejo, viejo))
        rara = marca(i.raiz, "9" * 12, json.dumps({"momento": "2026-12-09T10:00:00Z", "hook": "x", "evento": "PreToolUse",
                                                    "sesion": "con espacio"}).encode("ascii"), 2 * m().VIDA_DE_UNA_CORRIDA)
        assert m().recoger_cortes(str(i.raiz)) == 4 and not rara.exists()
        sesiones = {e["hook"]: e.get("sesion") for e in m().leer(str(i.raiz))}
        assert sesiones == {"writer_guard": "s-a", "guard_comandos": None, "verificar_capa": "s-pi", "x": None}, sesiones


def test_cada_sesion_ve_una_vez_sus_fallas_y_las_sin_sesion_y_nunca_las_de_otra():
    with Instancia() as i:
        raiz = str(i.raiz)
        anotar_en(raiz, "vieja sin sesión")
        anotar_en(raiz, "de a 1", "s-a")
        anotar_en(raiz, "de b", "s-b")
        anotar_en(raiz, "de a 2", "s-a")
        assert mostradas(m().aviso_sin_marcar(raiz, "s-b")) == ["vieja sin sesión", "de b"], "un subagente de b las ve"
        texto = m().aviso_de_inicio(raiz, "s-b")
        assert mostradas(texto) == ["vieja sin sesión", "de b"] and "hubo 2 fallas" in texto, texto
        ids = [e["id"] for e in m().leer(raiz)]
        assert vista_de(raiz) == ("%s\n%s" % (ids[0], ids[2])).encode("ascii"), "las de a, sin ver, cortan el tramo visto"
        assert m().aviso_de_inicio(raiz, "s-b") is None and m().aviso_de_inicio(raiz, "s-c") is None
        assert mostradas(m().aviso_de_inicio(raiz, "s-a")) == ["de a 1", "de a 2"], "la sin sesión ya la vio b"
        assert vista_de(raiz) == ids[-1].encode("ascii"), "todo visto: vuelve a ser el id de la última, como antes"
        anotar_en(raiz, "de a 3", "s-a")
        assert m().aviso_de_inicio(raiz, "s-b") is None
        assert mostradas(m().aviso_de_inicio(raiz, "s-a")) == ["de a 3"] and m().aviso_de_inicio(raiz, "s-a") is None


def test_sin_un_id_de_sesion_valido_el_aviso_muestra_todas_las_que_no_se_vieron_y_la_vista_es_la_de_antes():
    for sesion in (None, "", "con espacio", 7):
        with Instancia() as i:
            raiz = str(i.raiz)
            anotar_en(raiz, "uno", "s-a")
            anotar_en(raiz, "dos")
            anotar_en(raiz, "tres", "s-b")
            esperado = m().aviso_sin_marcar(raiz)
            assert mostradas(esperado) == ["uno", "dos", "tres"] and m().aviso_de_inicio(raiz, sesion) == esperado, sesion
            assert vista_de(raiz) == m().leer(raiz)[-1]["id"].encode("ascii"), sesion
            assert m().aviso_de_inicio(raiz, "s-a") is None and m().aviso_de_inicio(raiz, sesion) is None, sesion


A_LA_PERSONA = ("odd-ws, que revisa lo que hace el agente, tuvo %s: puede que algo quedara sin revisar, así que mira tú los últimos "
                "cambios. El detalle sale en /odd-ws:doctor, en el ítem hooks-fallas.")


def test_la_persona_ve_una_vez_y_en_llano_las_fallas_de_todas_las_sesiones():
    with Instancia() as i:
        raiz = str(i.raiz)
        assert m().para_la_persona(raiz, True) is None and not i.raiz.joinpath(*VISTA).exists(), "sin fallas no dice ni escribe nada"
        anotar_en(raiz, "de a", "s-a")
        assert m().para_la_persona(raiz, False) == A_LA_PERSONA % "una falla"
        anotar_en(raiz, "de b", "s-b")
        anotar_en(raiz, "sin sesión")
        assert m().para_la_persona(raiz, False) == A_LA_PERSONA % "3 fallas", "sin marcarlas siguen pendientes"
        assert m().para_la_persona(raiz, True) == A_LA_PERSONA % "3 fallas"
        assert vista_de(raiz) == m().leer(raiz)[-1]["id"].encode("ascii")
        assert m().para_la_persona(raiz, True) is None and m().aviso_de_inicio(raiz, "s-a") is None, "ya se dijo"


def test_una_falla_que_se_repite_se_anota_una_vez_hasta_que_se_dice():
    with Instancia() as i:
        raiz = str(i.raiz)
        for sesion in ("s-a", "s-a", "s-b", None, "s-a", None):
            payload = {"hook_event_name": "Stop"} if sesion is None else {"hook_event_name": "Stop", "session_id": sesion}
            m().anotar_una_vez("revisar_turno", payload, ValueError("la misma"), raiz)
        m().anotar_una_vez("revisar_turno", {"session_id": "s-a"}, ValueError("otra"), raiz)
        assert [(e["mensaje"], e.get("sesion")) for e in m().leer(raiz)] == [("la misma", "s-a"), ("la misma", "s-b"), ("la misma", None),
                                                                            ("otra", "s-a")]
        assert m().para_la_persona(raiz, True) == A_LA_PERSONA % "4 fallas"
        for _ in range(2):
            m().anotar_una_vez("revisar_turno", {"hook_event_name": "Stop", "session_id": "s-a"}, ValueError("la misma"), raiz)
        assert m().para_la_persona(raiz, True) == A_LA_PERSONA % "una falla", "volvió a pasar después de decirla: se dice otra vez"


def foto_del_estado(raiz):
    base = Path(raiz) / ".claude" / "estado"
    return {str(ruta.relative_to(base)): ruta.read_bytes() for ruta in base.rglob("*") if ruta.is_file()}


def test_un_inicio_sin_nada_que_mostrar_no_toca_el_estado():
    with Instancia() as i:
        raiz = str(i.raiz)
        payload = {"hook_event_name": "SessionStart", "session_id": "s-a"}
        m().cerrar_corrida(m().abrir_corrida("verificar_capa", payload, {"CLAUDE_PROJECT_DIR": raiz}))
        assert (i.raiz / ".claude" / "estado" / "hooks-en-curso").is_dir(), "control: la carpeta del candado existe"
        for caso in ("sin fallas", "solo las de otra sesión"):
            antes = foto_del_estado(raiz)
            assert m().aviso_de_inicio(raiz, "s-a") is None and foto_del_estado(raiz) == antes, caso
            anotar_en(raiz, "de b", "s-b")


def test_una_vista_de_antes_cuenta_hasta_su_id_y_la_vista_solo_guarda_ids_del_registro():
    with Instancia() as i:
        raiz = str(i.raiz)
        for numero in range(3):
            anotar_en(raiz, "previa %d" % numero, "s-a")
        i.raiz.joinpath(*VISTA).write_bytes(m().leer(raiz)[1]["id"].encode("ascii"))
        assert mostradas(m().aviso_de_inicio(raiz, "s-a")) == ["previa 2"], "una vista de la 0.43 marca vistas hasta su id"
        anotar_en(raiz, "pendiente de b", "s-b")
        for numero in range(m().TOPE + 3):
            anotar_en(raiz, "de a %d" % numero, "s-a")
            assert mostradas(m().aviso_de_inicio(raiz, "s-a")) == ["de a %d" % numero], numero
            lineas = vista_de(raiz).decode("ascii").split("\n")
            presentes = [e["id"] for e in m().leer(raiz)]
            assert set(lineas) - {""} <= set(presentes) and len(lineas) <= m().TOPE + 1, (numero, lineas)
        assert m().aviso_de_inicio(raiz, "s-b") is None, "la de b salió del registro por el tope, como cualquier vieja"


AVISA_A_LA_VEZ = """import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0, %r)
from odd_ws import fallas
objetivo = float(sys.argv[1])
payload = {"hook_event_name": "SessionStart", "session_id": sys.argv[3]}
corrida = fallas.abrir_corrida("verificar_capa", payload, {"CLAUDE_PROJECT_DIR": sys.argv[2]})
while time.time() < objetivo:
    pass
texto = fallas.aviso_de_inicio(sys.argv[2], sys.argv[3])
fallas.cerrar_corrida(corrida)
sys.stdout.buffer.write(b"" if texto is None else texto.encode("utf-8"))
"""


def test_varias_sesiones_que_arrancan_a_la_vez_ven_cada_una_lo_suyo_y_la_sin_sesion_una_sola_vez():
    import subprocess
    sesiones = ["s-%d" % numero for numero in range(6)]
    with Instancia() as i:
        raiz = str(i.raiz)
        anotar_en(raiz, "sin sesión")
        for sesion in sesiones:
            anotar_en(raiz, "de " + sesion, sesion)
        codigo = AVISA_A_LA_VEZ % str(AQUI.parent)
        entorno = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        objetivo = time.time() + 3
        procesos = {sesion: subprocess.Popen([sys.executable, "-c", codigo, repr(objetivo), raiz, sesion], stdout=subprocess.PIPE,
                                             stderr=subprocess.PIPE, cwd=raiz, env=entorno) for sesion in sesiones}
        vistas = {}
        for sesion, proceso in procesos.items():
            salida, error = proceso.communicate(timeout=120)
            assert proceso.returncode == 0 and error == b"", (sesion, proceso.returncode, error)
            vistas[sesion] = mostradas(salida.decode("utf-8"))
        assert all([mensaje for mensaje in vistas[s] if mensaje != "sin sesión"] == ["de " + s] for s in sesiones), vistas
        assert sum("sin sesión" in v for v in vistas.values()) == 1, ("la sin sesión, a una sola", vistas)
        assert all(m().aviso_de_inicio(raiz, sesion) is None for sesion in sesiones), "cada una quedó vista"
        assert vista_de(raiz) == m().leer(raiz)[-1]["id"].encode("ascii")


def test_con_la_vista_abierta_por_otro_lector_el_aviso_espera_y_no_pierde_lo_que_marco():
    with Instancia() as i:
        raiz = str(i.raiz)
        anotar_en(raiz, "primera", "s-1")
        assert mostradas(m().aviso_de_inicio(raiz, "s-1")) == ["primera"]
        anotar_en(raiz, "segunda", "s-1")
        lector = open(Path(raiz).joinpath(*VISTA), "rb")
        modulo = archivos()
        original = modulo.reemplazar

        def suelta_al_chocar(ruta, contenido):
            try:
                return original(ruta, contenido)
            except PermissionError:
                lector.close()
                raise

        modulo.reemplazar = suelta_al_chocar
        try:
            assert mostradas(m().aviso_de_inicio(raiz, "s-1")) == ["segunda"]
        finally:
            modulo.reemplazar = original
            lector.close()
        assert m().aviso_de_inicio(raiz, "s-1") is None, "lo que vio mientras otro leía la vista quedó marcado"
        assert vista_de(raiz) == m().leer(raiz)[-1]["id"].encode("ascii")


def test_la_vida_de_una_corrida_pasa_el_timeout_mas_largo_de_los_tres_cli():
    hooks = AQUI.parent.parent / "hooks"
    timeouts = []
    for archivo in ("hooks.json", "hooks.codex.json", "hooks.pi.json"):
        datos = json.loads((hooks / archivo).read_text(encoding="utf-8"))
        for grupos in datos["hooks"].values():
            for grupo in grupos:
                timeouts += [manejador["timeout"] for manejador in grupo.get("hooks", [])]
    assert timeouts and max(timeouts) * 2 <= m().VIDA_DE_UNA_CORRIDA, (max(timeouts), m().VIDA_DE_UNA_CORRIDA)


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
