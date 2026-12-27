import ast
import contextlib
import importlib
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
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI / "ticket.py"
sys.path.insert(0, str(AQUI))
VARIABLES_DE_GIT_AISLADAS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
SESION = "CLAUDE_CODE_SESSION_ID"
for _variable in ("CODEX_THREAD_ID", "PI_SESSION_ID"):
    os.environ.pop(_variable, None)

from odd_ws import casa_de_pruebas  # noqa: E402


def _cargar(nombre):
    especificacion = importlib.util.spec_from_file_location(nombre, AQUI / (nombre + ".tests.py"))
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


motor = _cargar("bootstrap")
arbol, crear_enlace, hay_repo_arriba = motor.arbol, motor.crear_enlace, motor.hay_repo_arriba

CLAUDE_MD = "# plantilla personalizada\r\ncon CRLF y ñ\r\n".encode("utf-8")
SETTINGS = b'{"enabledPlugins": {"otro@sitio": true}}'
GUIA = b"\x00guia binaria\xff\r\n"
USO = ("uso: ticket.py <id> <slug> [--raiz <carpeta>] [--ensayo] [--backlog]\n"
       "     ticket.py --renombrar <id> <slug> [--raiz <carpeta>] [--ensayo]\n"
       "     ticket.py --partir <id> <id-nuevo> <slug> [--raiz <carpeta>] [--ensayo]\n"
       "     ticket.py --siguiente [<prefijo>] [--raiz <carpeta>]\n"
       "     ticket.py --activar <id> [--raiz <carpeta>]\n"
       "     ticket.py --desactivar <id> [--raiz <carpeta>]\n"
       "     ticket.py --activo [--raiz <carpeta>]\n"
       "     ticket.py --cobertura [--raiz <carpeta>]\n"
       "     ticket.py --enlaces <id> [--raiz <carpeta>] [--copiar | --abrir <n>]\n"
       "     ticket.py --enlaces <ruta a un .md> [--copiar | --abrir <n>]\n")
PLANTILLA = {
    "tickets/_plantilla/CLAUDE.md": CLAUDE_MD,
    "tickets/_plantilla/.claude/settings.json": SETTINGS,
    "tickets/_plantilla/notas/guia.md": GUIA,
}
CREADOS = {
    "CLAUDE.md": CLAUDE_MD,
    ".claude/settings.json": SETTINGS,
    "notas/guia.md": GUIA,
}


def t():
    return importlib.import_module("ticket")


class Escenario:
    def __init__(self, plantilla=True):
        self.plantilla = plantilla

    def __enter__(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="ticket-ñ-")))
        self.repo = self.base / "repo-a"
        self.repo.mkdir()
        self.raiz = self.base / "instancia"
        self.raiz.mkdir()
        config = {"schema_version": 1, "repos": {"repo-a": {}}, "layers": {"capa-a": {"extensions": [".ext"], "repos": ["repo-a"]}}}
        (self.raiz / "workspace.config.json").write_bytes((json.dumps(config, indent=2) + "\n").encode("utf-8"))
        (self.raiz / "workspace.local.json").write_bytes((json.dumps({"repos": {"repo-a": {"path": str(self.repo)}}}) + "\n").encode("utf-8"))
        if self.plantilla:
            self.escribir(PLANTILLA)
        self.git_global = self.base / "gitconfig-global"
        self.git_sistema = self.base / "gitconfig-sistema"
        self.git_global.write_bytes(b"")
        self.git_sistema.write_bytes(b"")
        casa_de_pruebas.aceptar(self.raiz)
        self.entorno = {k: v for k, v in os.environ.items()
                        if not k.startswith("GIT_") and k not in ("CLAUDE_PROJECT_DIR", "PYTHONIOENCODING", "PYTHONUTF8", SESION)}
        self.entorno.update(GIT_CONFIG_GLOBAL=str(self.git_global), GIT_CONFIG_SYSTEM=str(self.git_sistema), GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
        return self

    def escribir(self, archivos, raiz=None):
        for ruta, datos in archivos.items():
            destino = (raiz or self.raiz) / ruta
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(datos)

    def correr(self, *argv, cwd=None, entorno=None):
        resultado = subprocess.run(
            [sys.executable, "-W", "error", str(SCRIPT), *argv],
            cwd=cwd or self.base, capture_output=True, env={**self.entorno, **(entorno or {})}, timeout=120,
        )
        return (
            resultado.returncode,
            resultado.stdout.decode("utf-8").replace("\r\n", "\n"),
            resultado.stderr.decode("utf-8").replace("\r\n", "\n"),
        )

    def __exit__(self, *_):
        for ruta in sorted(self.base.rglob("*"), reverse=True):
            if ruta.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(ruta)):
                os.rmdir(ruta) if os.name == "nt" and ruta.is_dir() else os.unlink(ruta)
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=lambda f, r, _e: (os.chmod(r, 0o700), f(r)))
        else:
            shutil.rmtree(self.base, onerror=lambda f, r, _e: (os.chmod(r, 0o700), f(r)))


def carpeta(e, nombre="12-mi-ticket"):
    return e.raiz / "tickets" / nombre


def lineas_creadas(nombre="12-mi-ticket", verbo="creado", archivos=None):
    return [f"{verbo} tickets/{nombre}/{ruta}" for ruta in sorted(archivos or CREADOS)]


def rechazado(e, codigo_esperado, fragmento, *argv, **extra):
    antes = arbol(e.base)
    codigo, salida, errores = e.correr(*argv, **extra)
    assert codigo == codigo_esperado, (argv, codigo, salida, errores)
    assert fragmento in errores, (argv, errores)
    assert salida == "", (argv, salida)
    assert arbol(e.base) == antes, (argv, "se escribió algo")
    return errores


def test_crea_el_ticket_copiando_toda_la_plantilla_byte_a_byte():
    with Escenario() as e:
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz))
        assert codigo == 0 and errores == "", (codigo, errores)
        destino = carpeta(e)
        assert salida == "\n".join([
            *lineas_creadas(),
            "resumen: 3 creados, 0 ya existían",
            f"ticket: {(e.raiz / 'tickets' / '12-mi-ticket').as_posix()}",
        ]) + "\n", salida
        for ruta, datos in CREADOS.items():
            assert (destino / ruta).read_bytes() == datos, ruta
        despues = arbol(e.base)
        nuevas = {k for k in despues if k not in antes}
        assert nuevas == {"instancia/tickets/12-mi-ticket"} | {f"instancia/tickets/12-mi-ticket/{r}" for r in CREADOS} | {
            "instancia/tickets/12-mi-ticket/.claude", "instancia/tickets/12-mi-ticket/notas",
            "instancia/.claude", "instancia/.claude/estado", "instancia/.claude/estado/ticket-activo"}, nuevas
        assert despues["instancia/.claude/estado/ticket-activo"] == b"tickets/12-mi-ticket\n"
        assert all(despues[k] == v for k, v in antes.items()), "cambió algo que ya existía"
        assert not (e.raiz / ".git").exists() and not list(destino.rglob("*.tmp"))


def test_sin_raiz_toma_la_instancia_de_la_sesion():
    with Escenario() as e:
        sesion = e.raiz / "tickets" / "10-otro" / "sub"
        sesion.mkdir(parents=True)
        codigo, salida, errores = e.correr("12", "mi-ticket", cwd=sesion)
        assert codigo == 0 and errores == "", (codigo, errores)
        assert lineas_creadas()[0] in salida.splitlines()
        assert (carpeta(e) / "CLAUDE.md").read_bytes() == CLAUDE_MD
        fuera = e.base / "fuera"
        fuera.mkdir()
        codigo, salida, errores = e.correr("13", "otro", cwd=fuera, entorno={"CLAUDE_PROJECT_DIR": str(e.raiz)})
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (carpeta(e, "13-otro") / ".claude" / "settings.json").read_bytes() == SETTINGS


def test_sin_instancia_en_la_sesion_sale_con_dos_y_no_escribe():
    with Escenario() as e:
        fuera = e.base / "fuera"
        fuera.mkdir()
        errores = rechazado(e, 2, "workspace.config.json", "12", "mi-ticket", cwd=fuera)
        assert errores.startswith("ticket: ") and errores.endswith("\n") and errores.count("\n") == 1, errores


def test_en_una_instancia_sin_aceptar_sale_con_dos_y_dice_como_se_acepta():
    with Escenario() as e:
        ajena = e.base / "ajena"
        ajena.mkdir()
        (ajena / "workspace.config.json").write_bytes((e.raiz / "workspace.config.json").read_bytes())
        errores = rechazado(e, 2, "/odd-ws:doctor", "12", "mi-ticket", cwd=ajena)
        assert errores.startswith(f"ticket: {ajena} trae una instancia de odd-ws que esta máquina no ha aceptado") and "no hay" not in errores, errores


def test_desde_un_worktree_de_la_instancia_se_niega_y_dice_donde_viven_los_tickets():
    with Escenario() as e:
        quien = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(e.raiz)]
        arbol = e.raiz / ".claude" / "worktrees" / "x"
        for args in (["init", "-q"], ["add", "-f", "workspace.config.json"], ["commit", "-q", "-m", "base"],
                     ["worktree", "add", "-q", "--detach", str(arbol)]):
            subprocess.run([*quien, *args], check=True, capture_output=True)
        antes = sorted(e.raiz.rglob("*"))
        errores = rechazado(e, 2, "worktree de la instancia", "12", "mi-ticket", cwd=arbol)
        assert str(e.raiz) in errores and "--raiz" not in errores and sorted(e.raiz.rglob("*")) == antes, errores


def test_con_raiz_la_carpeta_debe_tener_la_config_y_no_la_busca_arriba():
    with Escenario() as e:
        sub = e.raiz / "tickets"
        rechazado(e, 2, "workspace.config.json", "12", "mi-ticket", "--raiz", str(sub))
        rechazado(e, 2, "workspace.config.json", "12", "mi-ticket", "--raiz", str(e.base / "no-existe"))


def test_una_config_rota_sale_con_dos_y_no_escribe():
    with Escenario() as e:
        (e.raiz / "workspace.config.json").write_bytes(b"{no es json")
        errores = rechazado(e, 2, "workspace.config.json", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert errores.startswith("ticket: ") and "rota" in errores, errores


def test_no_pisa_lo_que_existe_y_completa_lo_que_falta():
    with Escenario() as e:
        propio = b"# lo que el usuario ya escribio\n"
        e.escribir({"tickets/12-mi-ticket/CLAUDE.md": propio})
        destino = carpeta(e)
        antes = (destino / "CLAUDE.md").stat().st_mtime_ns
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz))
        assert codigo == 0 and errores == "", (codigo, errores)
        lineas = salida.splitlines()
        assert "ya existía tickets/12-mi-ticket/CLAUDE.md" in lineas
        assert "creado tickets/12-mi-ticket/.claude/settings.json" in lineas and "creado tickets/12-mi-ticket/notas/guia.md" in lineas
        assert "resumen: 2 creados, 1 ya existían" in lineas
        assert (destino / "CLAUDE.md").read_bytes() == propio and (destino / "CLAUDE.md").stat().st_mtime_ns == antes
        assert (destino / ".claude" / "settings.json").read_bytes() == SETTINGS and (destino / "notas" / "guia.md").read_bytes() == GUIA


def test_volver_a_correr_no_cambia_nada_y_lo_dice():
    with Escenario() as e:
        assert e.correr("12", "mi-ticket", "--raiz", str(e.raiz))[0] == 0
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz))
        assert codigo == 0 and errores == "", (codigo, errores)
        assert arbol(e.base) == antes
        assert salida.splitlines()[:-1] == [*lineas_creadas(verbo="ya existía"), "resumen: 0 creados, 3 ya existían"], salida
        assert not any(l.startswith("creado ") for l in salida.splitlines())


def test_un_id_es_una_sola_carpeta_en_cualquier_parte_de_tickets():
    with Escenario() as e:
        conflictos = [
            "tickets/12-otro-slug",
            "tickets/archivo/2024/12-viejo",
            "tickets/12-mi-ticket-2",
            "tickets/12-OTRO",
            "tickets/22-x/12-anidado",
        ]
        for ruta in conflictos:
            (e.raiz / ruta).mkdir(parents=True)
            errores = rechazado(e, 1, ruta, "12", "mi-ticket", "--raiz", str(e.raiz))
            assert errores.startswith("ticket: ") and "12" in errores, errores
            shutil.rmtree(e.raiz / ruta)
            for padre in (e.raiz / ruta).parents:
                if padre.name in ("archivo", "2024", "22-x") and not any(padre.iterdir()):
                    padre.rmdir()


def test_el_id_se_compara_sin_distinguir_mayusculas():
    with Escenario() as e:
        (e.raiz / "tickets" / "AB-viejo").mkdir()
        errores = rechazado(e, 1, "tickets/AB-viejo", "ab", "mi-ticket", "--raiz", str(e.raiz))
        assert errores.startswith("ticket: "), errores
        rechazado(e, 1, "tickets/AB-viejo", "Ab", "mi-ticket", "--raiz", str(e.raiz))


def test_varias_carpetas_en_conflicto_se_nombran_todas():
    with Escenario() as e:
        (e.raiz / "tickets" / "12-uno").mkdir()
        (e.raiz / "tickets" / "archivo" / "12-dos").mkdir(parents=True)
        errores = rechazado(e, 1, "tickets/12-uno", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert "tickets/archivo/12-dos" in errores, errores


def test_lo_que_no_es_del_mismo_id_ni_la_plantilla_no_es_conflicto():
    with Escenario() as e:
        for ruta in ("tickets/1-otro", "tickets/123-otro", "tickets/012-otro", "tickets/_plantilla/12-ejemplo", "tickets/x12-otro", "tickets/12"):
            (e.raiz / ruta).mkdir(parents=True)
        (e.raiz / "tickets" / "12-es-un-archivo.md").write_bytes(b"x")
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz))
        assert codigo == 0 and errores == "", (codigo, errores)
        assert (carpeta(e) / "CLAUDE.md").read_bytes() == CLAUDE_MD
        assert not (e.raiz / "tickets" / "_plantilla" / "12-ejemplo" / "CLAUDE.md").exists()


def test_las_carpetas_vacias_de_la_plantilla_no_se_copian_y_la_plantilla_no_cambia():
    with Escenario() as e:
        (e.raiz / "tickets" / "_plantilla" / "vacia").mkdir()
        assert e.correr("12", "mi-ticket", "--raiz", str(e.raiz))[0] == 0
        assert not (carpeta(e) / "vacia").exists()
        assert arbol(e.raiz / "tickets" / "_plantilla") == {**{r.split("tickets/_plantilla/", 1)[1]: d for r, d in PLANTILLA.items()}, ".claude": None, "notas": None, "vacia": None}


def test_sin_plantilla_se_rechaza_y_manda_a_correr_el_bootstrap():
    with Escenario(plantilla=False) as e:
        errores = rechazado(e, 1, "/odd-ws:bootstrap", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert "tickets/_plantilla/CLAUDE.md" in errores, errores
    with Escenario(plantilla=False) as e:
        e.escribir({"tickets/_plantilla/.claude/settings.json": SETTINGS})
        errores = rechazado(e, 1, "/odd-ws:bootstrap", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert not carpeta(e).exists()


def test_una_plantilla_sin_settings_avisa_por_stderr_y_no_cambia_ni_la_salida_ni_el_codigo():
    aviso = "ticket: aviso: la plantilla no tiene tickets/_plantilla/.claude/settings.json, así que una sesión abierta dentro del ticket no carga el plugin: completa la instancia con /odd-ws:bootstrap y vuelve a correr ticket.py"
    with Escenario() as e:
        (e.raiz / "tickets" / "_plantilla" / ".claude" / "settings.json").unlink()
        completos = {r: d for r, d in CREADOS.items() if r != ".claude/settings.json"}
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz))
        assert codigo == 0, (codigo, errores)
        assert errores == aviso + "\n", errores
        assert salida == "\n".join([
            *lineas_creadas(archivos=completos),
            "resumen: 2 creados, 0 ya existían",
            f"ticket: {(e.raiz / 'tickets' / '12-mi-ticket').as_posix()}",
        ]) + "\n", salida
        codigo, salida, errores = e.correr("13", "otro", "--raiz", str(e.raiz), "--ensayo")
        assert codigo == 0 and errores == aviso + "\n" and salida.startswith("crearía tickets/13-otro/"), (codigo, salida, errores)


def test_una_plantilla_completa_no_avisa_nada():
    with Escenario() as e:
        for extra in ((), ("--ensayo",)):
            codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz), *extra)
            assert codigo == 0 and errores == "", (extra, codigo, errores)


def test_un_id_o_un_slug_invalido_se_rechaza_con_uno_sin_escribir():
    with Escenario() as e:
        for id in ("a/b", "a b", "ñ", "x" * 129, "..", "a.b", "a\\b", ""):
            errores = rechazado(e, 1, "id", id, "mi-ticket", "--raiz", str(e.raiz))
            assert errores.startswith("ticket: ") and repr(id) in errores, (id, errores)
        for slug in ("Mi-Ticket", "mi_ticket", "-a", "a-", "a--b", "a b", "ñ", "a/b", "..", "a.b", ""):
            errores = rechazado(e, 1, "slug", "12", slug, "--raiz", str(e.raiz))
            assert errores.startswith("ticket: ") and repr(slug) in errores, (slug, errores)


def test_los_ids_y_slugs_validos_en_el_borde_se_aceptan():
    with Escenario() as e:
        for id, slug in (("A_b-9", "a"), ("x" * 128, "a1-b2-c3"), ("-", "a")):
            codigo, salida, errores = e.correr(id, slug, "--raiz", str(e.raiz))
            assert codigo == 0 and errores == "", (id, slug, codigo, errores)
            assert (carpeta(e, f"{id}-{slug}") / "CLAUDE.md").read_bytes() == CLAUDE_MD


def test_los_argumentos_mal_formados_dan_la_linea_de_uso_y_dos():
    with Escenario() as e:
        casos = [
            [], ["12"], ["12", "a", "b"], ["12", "a", "--raiz"], ["12", "a", "--raiz", ""], ["12", "a", "--raiz", "--ensayo"],
            ["12", "a", "--ensayo", "--ensayo"], ["12", "a", "--raiz", "x", "--raiz", "y"], ["12", "a", "--otra"], ["--ensayo"],
            ["--siguiente", "a", "b"], ["--siguiente", "--ensayo"], ["--siguiente", "--siguiente"], ["--siguiente", "a", "--raiz"],
            ["--activar"], ["--activar", "12", "13"], ["--activar", "12", "--ensayo"], ["--activar", "12", "--siguiente"],
            ["--desactivar"], ["--desactivar", "12", "13"], ["12", "a", "--activar"],
            ["--cobertura", "12"], ["--cobertura", "--ensayo"], ["--cobertura", "--siguiente"], ["--cobertura", "--cobertura"],
            ["12", "a", "--cobertura"],
        ]
        for argv in casos:
            rechazado(e, 2, USO.strip(), *argv)
            assert e.correr(*argv)[2] == USO, argv


def test_el_ensayo_muestra_el_plan_y_no_escribe_nada():
    with Escenario() as e:
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")
        assert codigo == 0 and errores == "", (codigo, errores)
        assert arbol(e.base) == antes
        assert salida == "\n".join([
            *lineas_creadas(verbo="crearía"),
            "ensayo: 3 se crearían, 0 ya existen, no se escribió nada",
            f"ticket: {(e.raiz / 'tickets' / '12-mi-ticket').as_posix()}",
        ]) + "\n", salida
        e.escribir({"tickets/12-mi-ticket/CLAUDE.md": b"x"})
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")
        assert codigo == 0 and "ya existe tickets/12-mi-ticket/CLAUDE.md" in salida.splitlines()
        assert "ensayo: 2 se crearían, 1 ya existen, no se escribió nada" in salida.splitlines()


def test_el_ensayo_tambien_rechaza_los_conflictos_y_la_plantilla_ausente():
    with Escenario() as e:
        (e.raiz / "tickets" / "12-otro").mkdir()
        rechazado(e, 1, "tickets/12-otro", "12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")
    with Escenario(plantilla=False) as e:
        rechazado(e, 1, "/odd-ws:bootstrap", "12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")


def test_la_salida_va_en_utf8_aunque_la_consola_no_lo_sea():
    with Escenario() as e:
        codigo, salida, errores = e.correr("12", "mi-ticket", "--raiz", str(e.raiz), entorno={"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
        assert codigo == 0 and errores == "", (codigo, errores)
        assert "ticket-ñ-" in salida and "ñ" in salida.splitlines()[-1], salida
        assert salida.splitlines()[-2] == "resumen: 3 creados, 0 ya existían"


def test_un_ticket_que_es_un_enlace_hacia_fuera_se_rechaza():
    with Escenario() as e:
        fuera = e.base / "fuera"
        fuera.mkdir()
        (e.raiz / "tickets").mkdir(exist_ok=True)
        if not crear_enlace(carpeta(e), fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        errores = rechazado(e, 1, "sale de la raíz", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert list(fuera.iterdir()) == []


def test_una_plantilla_con_un_enlace_hacia_fuera_se_rechaza_sin_copiar_nada():
    with Escenario() as e:
        fuera = e.base / "fuera"
        fuera.mkdir()
        (fuera / "secreto.txt").write_bytes(b"no se copia")
        if not crear_enlace(e.raiz / "tickets" / "_plantilla" / "enlace", fuera):
            print("      (sin permiso para crear enlaces: prueba omitida)")
            return
        errores = rechazado(e, 1, "enlace", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert not carpeta(e).exists()


def test_una_ruta_del_ticket_que_es_un_archivo_se_rechaza_sin_escribir():
    with Escenario() as e:
        e.escribir({"tickets/12-mi-ticket": b"soy un archivo"})
        errores = rechazado(e, 1, "no es una carpeta", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert errores.startswith("ticket: "), errores


def test_el_codigo_no_trae_rutas_de_la_instancia_a_mano():
    textos = [n.value for n in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8"))) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    for literal in ("_plantilla", ".claude", "settings.json", "workspace.config", "tickets", "CLAUDE.md"):
        assert not [t for t in textos if literal in t], literal


def test_las_funciones_publicas_describen_conflictos_y_plantilla():
    with Escenario() as e:
        assert t().carpeta_del_ticket("12", "mi-ticket") == "tickets/12-mi-ticket"
        assert t().conflictos(e.raiz, "12", "mi-ticket") == []
        (e.raiz / "tickets" / "archivo" / "12-viejo").mkdir(parents=True)
        (e.raiz / "tickets" / "12-b").mkdir()
        assert t().conflictos(e.raiz, "12", "mi-ticket") == ["tickets/12-b", "tickets/archivo/12-viejo"]
        assert t().conflictos(e.raiz, "12", "b") == ["tickets/archivo/12-viejo"]
        assert t().archivos_de_la_plantilla(e.raiz) == [(ruta, CREADOS[ruta]) for ruta in sorted(CREADOS)]


def test_principal_en_el_mismo_proceso_devuelve_los_mismos_codigos():
    with Escenario() as e:
        def correr(*argv):
            salida, errores = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
                codigo = t().principal(list(argv))
            return codigo, salida.getvalue(), errores.getvalue()

        assert correr("12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")[0] == 0
        assert not carpeta(e).exists()
        assert correr("12", "mi-ticket", "--raiz", str(e.raiz))[0] == 0 and carpeta(e).is_dir()
        assert correr("12", "otro-slug", "--raiz", str(e.raiz))[0] == 1
        assert correr("12")[0:2] == (2, "") and correr("12")[2] == USO
        assert correr("Z", "A", "--raiz", str(e.raiz))[0] == 1


def test_el_settings_del_ticket_generado_por_el_bootstrap_es_el_de_la_raiz():
    caja_modulo = _cargar("bootstrap_e2e")
    if hay_repo_arriba(tempfile.gettempdir()):
        print("      (el temporal está dentro de un repo: prueba omitida)")
        return
    caja = caja_modulo.Caja()
    codigo, _, errores = caja.cli(caja.spec())
    assert codigo == 0, errores
    entorno = {k: v for k, v in caja.entorno.items()}
    resultado = subprocess.run([sys.executable, "-W", "error", str(SCRIPT), "12", "mi-ticket"], cwd=caja.raiz, capture_output=True, env=entorno, timeout=120)
    assert resultado.returncode == 0 and resultado.stderr == b"", resultado.stderr
    destino = caja.raiz / "tickets" / "12-mi-ticket"
    assert (destino / ".claude" / "settings.json").read_bytes() == (caja.raiz / ".claude" / "settings.json").read_bytes()
    assert (destino / "CLAUDE.md").read_bytes() == (caja.raiz / "tickets" / "_plantilla" / "CLAUDE.md").read_bytes()
    assert sorted(p.relative_to(destino).as_posix() for p in destino.rglob("*") if p.is_file()) == [".claude/settings.json", "CLAUDE.md"]
    assert caja.global_.read_bytes() == b"" and caja.sistema.read_bytes() == b""


def con_prefijo(e, prefijo):
    ruta = e.raiz / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["tickets"] = {"prefix": prefijo}
    ruta.write_bytes((json.dumps(config, indent=2) + "\n").encode("utf-8"))


def test_siguiente_sin_tickets_es_el_uno_con_el_prefijo_de_la_config_y_no_escribe():
    with Escenario() as e:
        con_prefijo(e, "SM")
        antes = arbol(e.base)
        assert e.correr("--siguiente", "--raiz", str(e.raiz)) == (0, "siguiente: SM-1\n", "")
        assert arbol(e.base) == antes


def test_siguiente_cuenta_los_archivados_y_los_anidados_y_no_reusa_un_numero():
    with Escenario() as e:
        con_prefijo(e, "SM")
        for ruta in ("tickets/SM-1-uno", "tickets/archivo/2025/SM-7-viejo", "tickets/sm-3-minusculas", "tickets/SM-2-x/SM-9-anidado",
                     "tickets/OTRO-40-ajeno", "tickets/SMX-50-parecido", "tickets/SM-abc-sin-numero", "tickets/_plantilla/SM-99-ejemplo"):
            (e.raiz / ruta).mkdir(parents=True)
        (e.raiz / "tickets" / "SM-80-es-un-archivo.md").write_bytes(b"x")
        assert e.correr("--siguiente", "--raiz", str(e.raiz)) == (0, "siguiente: SM-10\n", "")


def test_siguiente_con_un_prefijo_explicito_no_necesita_la_config():
    with Escenario() as e:
        (e.raiz / "tickets" / "T-4-algo").mkdir(parents=True)
        assert e.correr("--siguiente", "T", "--raiz", str(e.raiz)) == (0, "siguiente: T-5\n", "")


def test_siguiente_sin_prefijo_en_la_config_ni_en_el_comando_se_rechaza_con_uno():
    with Escenario() as e:
        rechazado(e, 1, "tickets.prefix", "--siguiente", "--raiz", str(e.raiz))


def test_siguiente_con_un_prefijo_invalido_se_rechaza_con_uno():
    with Escenario() as e:
        for malo in ("S-M", "9A", "x" * 33):
            rechazado(e, 1, "prefijo", "--siguiente", malo, "--raiz", str(e.raiz))


def activo(e):
    ruta = e.raiz / ".claude" / "estado" / "ticket-activo"
    return ruta.read_text(encoding="utf-8") if ruta.is_file() else None


def test_crear_un_ticket_lo_deja_como_activo_y_el_ensayo_no():
    with Escenario() as e:
        assert e.correr("12", "mi-ticket", "--raiz", str(e.raiz), "--ensayo")[0] == 0
        assert activo(e) is None
        assert e.correr("12", "mi-ticket", "--raiz", str(e.raiz))[0] == 0
        assert activo(e) == "tickets/12-mi-ticket\n"
        assert e.correr("13", "otro", "--raiz", str(e.raiz))[0] == 0
        assert activo(e) == "tickets/13-otro\n"


def test_activar_cambia_el_ticket_activo_a_uno_que_ya_existe_tambien_archivado():
    with Escenario() as e:
        for id, slug in (("12", "uno"), ("13", "dos")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        assert e.correr("--activar", "12", "--raiz", str(e.raiz)) == (0, "ticket activo: tickets/12-uno\n", "")
        assert activo(e) == "tickets/12-uno\n"
        (e.raiz / "tickets" / "archivo" / "14-viejo").mkdir(parents=True)
        assert e.correr("--activar", "14", "--raiz", str(e.raiz)) == (0, "ticket activo: tickets/archivo/14-viejo\n", "")
        assert activo(e) == "tickets/archivo/14-viejo\n"


def test_si_no_se_puede_escribir_el_ticket_activo_queda_el_de_antes():
    with Escenario() as e:
        for id, slug in (("12", "uno"), ("13", "dos")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        with casa_de_pruebas.con_el_disco_lleno_en("ticket-activo"):
            try:
                t().marcar_activo(e.raiz, "tickets/12-uno")
            except OSError:
                pass
            else:
                raise AssertionError("control: la escritura se tenía que cortar")
        assert activo(e) == "tickets/13-dos\n"


def test_activar_sin_carpeta_o_con_varias_se_rechaza_con_uno_y_no_cambia_nada():
    with Escenario() as e:
        assert e.correr("12", "uno", "--raiz", str(e.raiz))[0] == 0
        rechazado(e, 1, "99", "--activar", "99", "--raiz", str(e.raiz))
        (e.raiz / "tickets" / "12-otra").mkdir()
        errores = rechazado(e, 1, "tickets/12-otra", "--activar", "12", "--raiz", str(e.raiz))
        assert "tickets/12-uno" in errores, errores
        rechazado(e, 1, "no es válido", "--activar", "1 2", "--raiz", str(e.raiz))
        assert activo(e) == "tickets/12-uno\n"


def test_desactivar_quita_la_marca_solo_si_es_de_ese_ticket():
    with Escenario() as e:
        for id, slug in (("12", "uno"), ("13", "dos")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz)) == (0, "ticket activo: tickets/13-dos (no es el 12)\n", "")
        assert activo(e) == "tickets/13-dos\n"
        assert e.correr("--desactivar", "13", "--raiz", str(e.raiz)) == (0, "sin ticket activo\n", "")
        assert activo(e) is None
        assert e.correr("--desactivar", "13", "--raiz", str(e.raiz)) == (0, "sin ticket activo\n", "")


def test_siguiente_con_los_tickets_de_la_config_rotos_sale_con_dos():
    with Escenario() as e:
        con_prefijo(e, "S-M")
        rechazado(e, 2, "tickets.prefix", "--siguiente", "--raiz", str(e.raiz))


def versionar(e, archivos):
    e.escribir(archivos, raiz=e.repo)
    for argv in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", *argv], cwd=e.repo, env=e.entorno, check=True, capture_output=True)


def test_cobertura_avisa_las_extensiones_versionadas_sin_capa_de_la_instancia_y_no_escribe():
    import config_loader
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "sub/b.EXT": b"x", "scripts/x.mjs": b"x", "scripts/y.mjs": b"x", "Makefile": b"x", "README.md": b"x"})
        e.escribir({"sin-versionar.py": b"x"}, raiz=e.repo)
        antes = arbol(e.base)
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
            0,
            "aviso capas-cobertura: extensiones versionadas sin capa: .mjs (2)\n"
            "  cómo: " + config_loader.ayuda_de_cobertura({".mjs": 2}) + "\n",
            "",
        )
        assert arbol(e.base) == antes
        assert e.correr("--cobertura", cwd=e.raiz / "tickets") == e.correr("--cobertura", "--raiz", str(e.raiz))


def test_cobertura_avisa_completo_una_vez_por_sesion_y_despues_en_una_linea():
    import config_loader
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "scripts/x.mjs": b"x", "scripts/y.mjs": b"x"})
        completo = (0, "aviso capas-cobertura: extensiones versionadas sin capa: .mjs (2)\n"
                       "  cómo: " + config_loader.ayuda_de_cobertura({".mjs": 2}) + "\n", "")
        repetido = (0, "capas-cobertura: extensiones versionadas sin capa: .mjs (2); "
                       "ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor\n", "")
        antes = arbol(e.base)
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s1"}) == completo
        marca = "instancia/.claude/estado/primer-toque/s1/aviso.capas-cobertura"
        carpetas = {"instancia/.claude", "instancia/.claude/estado", "instancia/.claude/estado/primer-toque",
                    "instancia/.claude/estado/primer-toque/s1"}
        assert arbol(e.base) == {**antes, **dict.fromkeys(carpetas), marca: b""}
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s1"}) == repetido
        assert e.correr("--cobertura", cwd=e.raiz / "tickets", entorno={SESION: "s1"}) == repetido
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s2"}) == completo, "otra sesión"
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s2"}) == repetido
        despues = arbol(e.base)
        for invalida in ("../s1", ""):
            assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: invalida}) == completo, invalida
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == completo, "sin sesión, como antes"
        assert arbol(e.base) == despues, "sin una sesión válida no marca nada"
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "package.json": b"{}"})
        antes = arbol(e.base)
        esperados = e.correr("--cobertura", "--raiz", str(e.raiz))
        assert esperados[1].startswith("capas-cobertura: sin capa y esperados: "), esperados
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s1"}) == esperados
        assert arbol(e.base) == antes, "lo que no es un aviso no gasta la vez de la sesión"


def test_el_doctor_muestra_el_aviso_de_cobertura_completo_aunque_la_sesion_ya_lo_vio():
    import config_loader
    import doctor

    class Contexto:
        def ejecutar(self, args, cwd=None):
            r = subprocess.run(args, cwd=cwd, capture_output=True, env=e.entorno, timeout=60)
            return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "scripts/x.mjs": b"x"})
        e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s1"})
        assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={SESION: "s1"})[1].startswith("capas-cobertura: "), "control"
        previa = os.environ.get(SESION)
        os.environ[SESION] = "s1"
        try:
            for _ in range(2):
                salida = io.StringIO()
                with contextlib.redirect_stdout(salida):
                    doctor.imprimir([doctor.chequear_cobertura(Contexto(), e.raiz)])
                filas = [linea.split() for linea in salida.getvalue().splitlines()]
                assert ["capas-cobertura", "AVISO", "extensiones", "versionadas", "sin", "capa:", ".mjs", "(1)"] in filas, filas
                assert ["cómo:", *config_loader.ayuda_de_cobertura({".mjs": 1}).split()] in filas, filas
        finally:
            if previa is None:
                os.environ.pop(SESION, None)
            else:
                os.environ[SESION] = previa


def test_cobertura_sin_extensiones_sin_capa_lo_dice_con_cero():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "README.md": b"x"})
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (0, "capas-cobertura: todo lo versionado en los repos tiene capa o es doc\n", "")


def test_cobertura_con_solo_esperados_no_avisa_y_los_nombra_con_su_conteo():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "package.json": b"{}", "tsconfig.json": b"{}", ".gitignore": b"x", "README.md": b"x"})
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
            0,
            "capas-cobertura: sin capa y esperados: .json (2), (sin extensión) (1); un cambio en ellos lleva /odd-ws:revisar a modo completo\n",
            "",
        )


def test_cobertura_da_el_mismo_texto_que_la_fila_del_doctor():
    import doctor

    class Contexto:
        def ejecutar(self, args, cwd=None):
            r = subprocess.run(args, cwd=cwd, capture_output=True, env=e.entorno, timeout=60)
            return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    for archivos in ({"a.ext": b"x", "package.json": b"{}", "Dockerfile": b"x"}, {"x.mjs": b"x", "ci.yml": b"x"}):
        with Escenario() as e:
            versionar(e, archivos)
            fila = doctor.chequear_cobertura(Contexto(), e.raiz)
            primera = e.correr("--cobertura", "--raiz", str(e.raiz))[1].splitlines()[0]
            prefijo = "aviso capas-cobertura: " if fila.estado == doctor.AVISO else "capas-cobertura: "
            assert primera == prefijo + fila.detalle, (primera, fila)


def test_cobertura_en_controles_da_el_mismo_detalle_y_la_misma_ayuda_que_el_doctor():
    import config_loader
    import doctor

    class Contexto:
        def ejecutar(self, args, cwd=None):
            r = subprocess.run(args, cwd=cwd, capture_output=True, env=e.entorno, timeout=60)
            return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    for archivos, prefijo in (({"a.ext": b"x", "package.json": b"{}", "Dockerfile": b"x"}, "capas-cobertura: "),
                              ({"x.mjs": b"x", "ci.yml": b"x"}, "aviso capas-cobertura: ")):
        with Escenario() as e:
            ruta = e.raiz / "workspace.config.json"
            config = json.loads(ruta.read_text(encoding="utf-8"))
            config[config_loader.CLAVE_DE_PERFIL] = config_loader.CONTROLES
            ruta.write_bytes((json.dumps(config, indent=2) + "\n").encode("utf-8"))
            versionar(e, archivos)
            fila = doctor.chequear_cobertura(Contexto(), e.raiz)
            codigo, salida, errores = e.correr("--cobertura", "--raiz", str(e.raiz))
            esperada = [prefijo + fila.detalle] + (["  cómo: " + fila.ayuda] if fila.estado == doctor.AVISO else [])
            assert (codigo, salida.splitlines(), errores) == (0, esperada, ""), (salida, fila)
            assert (config_loader.NOTA_ESPERADOS_CONTROLES in fila.detalle
                    or fila.ayuda == config_loader.ayuda_de_cobertura({".mjs": 1}, controles=True)), fila


def test_cobertura_sin_instancia_o_con_la_config_rota_sale_con_dos():
    with Escenario() as e:
        rechazado(e, 2, "no hay workspace.config.json", "--cobertura", "--raiz", str(e.base))
        (e.raiz / "workspace.config.json").write_bytes(b"{roto")
        rechazado(e, 2, "está rota", "--cobertura", "--raiz", str(e.raiz))


def con_sin_capa(e, valor):
    ruta = e.raiz / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["sin_capa"] = valor
    ruta.write_bytes((json.dumps(config, indent=2) + "\n").encode("utf-8"))


def test_cobertura_con_sin_capa_pasa_sus_extensiones_a_las_esperadas_y_el_como_trae_la_linea():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "res/i.png": b"x", "res/j.png": b"x", "res/k.xml": b"x", "package.json": b"{}"})
        codigo, salida, errores = e.correr("--cobertura", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), errores
        assert salida.splitlines()[0] == "aviso capas-cobertura: extensiones versionadas sin capa: .png (2), .xml (1)", salida
        assert salida.splitlines()[1].endswith('sin las extensiones que sí son código: "sin_capa": [".png", ".xml"]'), salida
        con_sin_capa(e, [".png", ".xml"])
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
            0,
            "capas-cobertura: sin capa y esperados: .png (2), .json (1), .xml (1); un cambio en ellos lleva /odd-ws:revisar a modo completo\n",
            "",
        )


def test_cobertura_con_sin_capa_invalido_sale_con_dos():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "i.png": b"x"})
        con_sin_capa(e, ["png"])
        rechazado(e, 2, "está rota (sin_capa debe ser una lista de extensiones con punto", "--cobertura", "--raiz", str(e.raiz))


HOOKS_DE_UN_REPO = {"hooks": {"PostToolUse": [{"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "npx prettier --write"}]}]}}


def test_cobertura_no_avisa_los_hooks_de_un_repo_si_la_instancia_no_declara_claude_code():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "README.md": b"x"})
        e.escribir({".claude/settings.json": json.dumps(HOOKS_DE_UN_REPO).encode("utf-8")}, raiz=e.repo)
        ruta = e.raiz / "workspace.config.json"
        config = json.loads(ruta.read_text(encoding="utf-8"))
        config["hosts"] = ["codex"]
        ruta.write_bytes((json.dumps(config, indent=2) + "\n").encode("utf-8"))
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
            0, "capas-cobertura: todo lo versionado en los repos tiene capa o es doc\n", "")


def test_cobertura_avisa_los_repos_con_hooks_propios_despues_de_la_cobertura():
    import config_loader
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "README.md": b"x"})
        e.escribir({".claude/settings.json": json.dumps(HOOKS_DE_UN_REPO).encode("utf-8")}, raiz=e.repo)
        antes = arbol(e.base)
        assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
            0,
            "capas-cobertura: todo lo versionado en los repos tiene capa o es doc\n"
            "aviso hooks-de-repos: repos con hooks propios: repo-a (.claude/settings.json)\n"
            "  cómo: " + config_loader.AYUDA_HOOKS_DE_REPOS + "\n",
            "",
        )
        assert arbol(e.base) == antes


def test_cobertura_no_avisa_hooks_con_un_settings_ilegible_o_sin_hooks():
    for settings, local in ((b"{roto", json.dumps({"permissions": {"allow": ["Bash(git status)"]}}).encode("utf-8")),
                            (json.dumps({"hooks": {}}).encode("utf-8"), b"\xff\xfe"),):
        with Escenario() as e:
            versionar(e, {"a.ext": b"x", "README.md": b"x"})
            e.escribir({".claude/settings.json": settings, ".claude/settings.local.json": local}, raiz=e.repo)
            e.escribir({".claude/settings.json": json.dumps(HOOKS_DE_UN_REPO).encode("utf-8")})
            assert e.correr("--cobertura", "--raiz", str(e.raiz)) == (
                0, "capas-cobertura: todo lo versionado en los repos tiene capa o es doc\n", ""), settings


DOC_CON_ENLACES = (
    "# 12\n\n"
    "[Guía](notas/guia.md) y [sección](notas/guia.md#uso)\n"
    "[notas](notas/) [el repo](../../../repo-a)\n"
    "[con espacios](<carpeta con espacios/año.txt>) [ñandú](ñandú.md)\n"
    "[lo que falta](falta.md) [carpeta que falta](no-hay/)\n"
    "[web](https://example.org/a#b) [correo](mailto:a@b.c) [arriba](#objetivo)\n"
)


def absoluta(ruta):
    return Path(os.path.abspath(ruta)).as_posix()


def ticket_con_enlaces(e):
    e.escribir({
        "tickets/12-mi-ticket/CLAUDE.md": DOC_CON_ENLACES.encode("utf-8"),
        "tickets/12-mi-ticket/notas/guia.md": b"# guia\n",
        "tickets/12-mi-ticket/carpeta con espacios/año.txt": b"x",
        "tickets/12-mi-ticket/ñandú.md": b"x",
    })
    d = absoluta(carpeta(e))
    rutas = [f"{d}/notas/guia.md", f"{d}/notas/guia.md", f"{d}/notas", absoluta(e.repo),
             f"{d}/carpeta con espacios/año.txt", f"{d}/ñandú.md", f"{d}/falta.md", f"{d}/no-hay"]
    listado = (
        f"enlaces de {d}/CLAUDE.md: 10\n"
        f"  1  archivo  Guía -> {rutas[0]}\n"
        f"  2  archivo  sección -> {rutas[1]}\n"
        f"  3  carpeta  notas -> {rutas[2]}\n"
        f"  4  carpeta  el repo -> {rutas[3]}\n"
        f"  5  archivo  con espacios -> {rutas[4]}\n"
        f"  6  archivo  ñandú -> {rutas[5]}\n"
        "rotos: 2\n"
        f"  no existe  lo que falta -> {rutas[6]}\n"
        f"  no existe  carpeta que falta -> {rutas[7]}\n"
        "con esquema, sin verificar: 2\n"
        "  web -> https://example.org/a#b\n"
        "  correo -> mailto:a@b.c\n"
    )
    return listado, rutas


def test_enlaces_de_un_ticket_por_id_los_lista_con_su_ruta_su_tipo_y_los_rotos_aparte_sin_escribir():
    with Escenario() as e:
        listado, _ = ticket_con_enlaces(e)
        antes = arbol(e.base)
        assert e.correr("--enlaces", "12", "--raiz", str(e.raiz)) == (0, listado, "")
        assert e.correr("--enlaces", "12", cwd=e.raiz / "tickets") == (0, listado, "")
        assert arbol(e.base) == antes


def test_enlaces_de_cualquier_md_por_ruta_no_necesita_instancia():
    with Escenario() as e:
        e.escribir({"odd/tasks/feature.md": b"[repo](../../repo-a) [nada](nada.txt)\n"}, raiz=e.base)
        documento = absoluta(e.base / "odd" / "tasks" / "feature.md")
        listado = (f"enlaces de {documento}: 2\n  1  carpeta  repo -> {absoluta(e.repo)}\n"
                   f"rotos: 1\n  no existe  nada -> {absoluta(e.base / 'odd' / 'tasks' / 'nada.txt')}\n")
        antes = arbol(e.base)
        assert e.correr("--enlaces", "odd/tasks/feature.md", cwd=e.base) == (0, listado, "")
        assert e.correr("--enlaces", documento, cwd=e.repo) == (0, listado, "")
        assert arbol(e.base) == antes


def test_enlaces_de_un_documento_sin_enlaces_dice_cero():
    with Escenario() as e:
        e.escribir({"vacio.md": b"# sin enlaces\n[arriba](#sin-enlaces)\n"}, raiz=e.base)
        assert e.correr("--enlaces", "vacio.md", cwd=e.base) == (0, f"enlaces de {absoluta(e.base / 'vacio.md')}: 0\n", "")


def test_enlaces_de_un_id_o_una_ruta_que_no_sirven_se_rechaza_sin_escribir():
    with Escenario() as e:
        rechazado(e, 1, "el id 99 no tiene carpeta en tickets/", "--enlaces", "99", "--raiz", str(e.raiz))
        (e.raiz / "tickets" / "12-sin-documento").mkdir(parents=True)
        rechazado(e, 1, "tickets/12-sin-documento no tiene CLAUDE.md", "--enlaces", "12", "--raiz", str(e.raiz))
        (e.raiz / "tickets" / "12-otra").mkdir()
        rechazado(e, 1, "tickets/12-otra", "--enlaces", "12", "--raiz", str(e.raiz))
        e.escribir({"notas.txt": b"[a](b.md)\n", "doc.md": b"[a](b.md)\n"}, raiz=e.base)
        for objetivo in ("notas.txt", "nada.md", str(e.raiz)):
            rechazado(e, 1, "no es un .md", "--enlaces", objetivo, cwd=e.base)
        rechazado(e, 1, "--raiz", "--enlaces", "doc.md", "--raiz", str(e.raiz), cwd=e.base)
        rechazado(e, 2, "no hay workspace.config.json", "--enlaces", "12", cwd=e.base)


def portapapeles_falso(e):
    carpeta_bin = e.base / "bin-falso"
    carpeta_bin.mkdir()
    falso = carpeta_bin / "falso.py"
    falso.write_text("import os, sys\nopen(os.environ['COPIADO_POR_EL_FALSO'], 'wb').write(sys.stdin.buffer.read())\n", encoding="utf-8")
    if os.name == "nt":
        (carpeta_bin / "powershell.cmd").write_text(f'@"{sys.executable}" "%~dp0falso.py" %*\r\n', encoding="ascii")
    else:
        for nombre in ("pbcopy", "wl-copy"):
            (carpeta_bin / nombre).write_text(f'#!/bin/sh\nexec "{sys.executable}" "{falso}" "$@"\n', encoding="utf-8")
            (carpeta_bin / nombre).chmod(0o755)
    copiado = e.base / "copiado.bin"
    return {"PATH": str(carpeta_bin), "COPIADO_POR_EL_FALSO": str(copiado)}, copiado


def test_copiar_manda_las_rutas_absolutas_al_portapapeles_y_lista_igual():
    with Escenario() as e:
        listado, rutas = ticket_con_enlaces(e)
        entorno, copiado = portapapeles_falso(e)
        codigo, salida, errores = e.correr("--enlaces", "12", "--copiar", "--raiz", str(e.raiz), entorno=entorno)
        assert (codigo, salida, errores) == (0, listado + "portapapeles: 8 rutas copiadas\n", ""), (codigo, salida, errores)
        assert copiado.read_bytes() == os.linesep.join(rutas).encode("utf-8"), copiado.read_bytes()


def test_copiar_sin_rutas_no_toca_el_portapapeles():
    with Escenario() as e:
        e.escribir({"web.md": b"[web](https://example.org)\n"}, raiz=e.base)
        entorno, copiado = portapapeles_falso(e)
        codigo, salida, errores = e.correr("--copiar", "--enlaces", "web.md", cwd=e.base, entorno=entorno)
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.endswith("  web -> https://example.org\nportapapeles: no hay rutas que copiar\n"), salida
        assert not copiado.exists()


def test_copiar_sin_herramienta_de_portapapeles_avisa_y_lista_igual():
    with Escenario() as e:
        listado, _ = ticket_con_enlaces(e)
        vacio = e.base / "path-vacio"
        vacio.mkdir()
        codigo, salida, errores = e.correr("--enlaces", "12", "--copiar", "--raiz", str(e.raiz), entorno={"PATH": str(vacio)})
        assert (codigo, salida) == (0, listado), (codigo, salida, errores)
        assert errores.startswith("ticket: aviso: no hay herramienta de portapapeles (busqué ") and errores.endswith(
            "): la lista sale solo por pantalla\n"), errores


def test_copiar_no_usa_una_herramienta_plantada_en_la_carpeta_actual():
    with Escenario() as e:
        e.entorno = {k: v for k, v in e.entorno.items() if k.upper() != "NODEFAULTCURRENTDIRECTORYINEXEPATH"}
        listado, _ = ticket_con_enlaces(e)
        entorno, copiado = portapapeles_falso(e)
        vacio = e.base / "path-vacio"
        vacio.mkdir()
        codigo, salida, errores = e.correr("--enlaces", "12", "--copiar", "--raiz", str(e.raiz), cwd=e.base / "bin-falso",
                                           entorno={**entorno, "PATH": str(vacio)})
        assert (codigo, salida) == (0, listado), (codigo, salida, errores)
        assert errores.startswith("ticket: aviso: no hay herramienta de portapapeles (busqué "), errores
        assert not copiado.exists()


def test_enlaces_marca_las_rutas_de_la_maquina_existan_o_no():
    with Escenario() as e:
        e.escribir({"otra/existe.md": b"x"}, raiz=e.base)
        existe = absoluta(e.base / "otra" / "existe.md")
        falta = absoluta(e.base / "otra" / "falta.md")
        e.escribir({"doc.md": f"[relativo](otra/existe.md) [fija]({existe}) [rota fija]({falta})\n".encode("utf-8")}, raiz=e.base)
        codigo, salida, errores = e.correr("--enlaces", "doc.md", cwd=e.base)
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == (
            f"enlaces de {absoluta(e.base / 'doc.md')}: 3\n"
            f"  1  archivo  relativo -> {existe}\n"
            f"  2  archivo  fija -> {existe}  (ruta de la máquina)\n"
            "rotos: 1\n"
            f"  no existe  rota fija -> {falta}  (ruta de la máquina)\n"
        ), salida


def test_copiar_fuera_de_enlaces_y_enlaces_mal_formado_son_error_de_uso():
    with Escenario() as e:
        for argv in (("--copiar",), ("--siguiente", "T", "--copiar"), ("12", "x", "--copiar"), ("--enlaces",),
                     ("--enlaces", "12", "--ensayo"), ("--enlaces", "12", "13"), ("--enlaces", "12", "--copiar", "--copiar")):
            assert e.correr(*argv, "--raiz", str(e.raiz)) == (2, "", USO), argv
        assert e.correr("--siguiente", "T", "--raiz", str(e.raiz)) == (0, "siguiente: T-1\n", "")


ABRIDOR_DEL_SISTEMA = {"win32": "explorer", "darwin": "open"}.get(sys.platform, "xdg-open")
COMO_SE_MUESTRA = {"win32": "explorer /select", "darwin": "open -R"}.get(sys.platform, "xdg-open sobre su carpeta")
MUESTRA = "mostrado en su carpeta sin abrirlo, porque abrirlo podría ejecutarlo"
FALSO_ABRIDOR = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "with open(Path(__file__).resolve().parent / 'registro.jsonl', 'a', encoding='utf-8') as f:\n"
    "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
)


def abridor_falso(e):
    carpeta_bin = e.base / "bin-abridor"
    carpeta_bin.mkdir()
    (carpeta_bin / "falso.py").write_text(FALSO_ABRIDOR, encoding="utf-8")
    if os.name == "nt":
        (carpeta_bin / f"{ABRIDOR_DEL_SISTEMA}.cmd").write_text(f'@"{sys.executable}" "%~dp0falso.py" %*\r\n', encoding="ascii")
    else:
        ruta = carpeta_bin / ABRIDOR_DEL_SISTEMA
        ruta.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{carpeta_bin / "falso.py"}" "$@"\n', encoding="utf-8")
        ruta.chmod(0o755)
    entorno = {"PATH": str(carpeta_bin), "SSH_CONNECTION": "", "WSL_DISTRO_NAME": "", "WAYLAND_DISPLAY": "",
               "DISPLAY": "" if sys.platform in ("win32", "darwin") else ":0"}
    return entorno, carpeta_bin / "registro.jsonl"


def llamadas(registro):
    return [json.loads(linea) for linea in registro.read_text(encoding="utf-8").splitlines()] if registro.is_file() else []


def sin_registro(e):
    return {clave: datos for clave, datos in arbol(e.base).items() if clave != "bin-abridor/registro.jsonl"}


def real(ruta):
    return Path(os.path.realpath(ruta)).as_posix()


def argumentos_del_abridor(ruta, abre):
    destino = os.path.realpath(ruta)
    if abre:
        return [destino]
    if sys.platform == "win32":
        return ["/select,", destino]
    if sys.platform == "darwin":
        return ["-R", destino]
    return [os.path.dirname(destino)]


def test_abrir_abre_el_enlace_elegido_y_dice_que_abrio_y_como():
    with Escenario() as e:
        listado, _ = ticket_con_enlaces(e)
        entorno, registro = abridor_falso(e)
        antes = sin_registro(e)
        notas, guia = carpeta(e) / "notas", carpeta(e) / "notas" / "guia.md"
        assert e.correr("--enlaces", "12", "--abrir", "3", "--raiz", str(e.raiz), entorno=entorno) == (
            0, listado + f"abierto en el gestor de archivos: {real(notas)} ({ABRIDOR_DEL_SISTEMA})\n", "")
        assert llamadas(registro) == [argumentos_del_abridor(notas, True)], llamadas(registro)
        assert e.correr("--abrir", "01", "--enlaces", "12", "--raiz", str(e.raiz), entorno=entorno) == (
            0, listado + f"abierto con su programa: {real(guia)} ({ABRIDOR_DEL_SISTEMA})\n", "")
        assert llamadas(registro)[1:] == [argumentos_del_abridor(guia, True)], llamadas(registro)
        assert sin_registro(e) == antes


def test_abrir_un_script_o_un_enlace_a_un_ejecutable_lo_muestra_en_su_carpeta_sin_lanzarlo():
    with Escenario() as e:
        e.escribir({"docs/scripts.md": b"[script](correr.py) [atajo](atajo.md)\n", "docs/correr.py": b"print('no')\n",
                    "fuera/lanzar.sh": b"echo no\n"}, raiz=e.base)
        script, atajo, lanzar = e.base / "docs" / "correr.py", e.base / "docs" / "atajo.md", e.base / "fuera" / "lanzar.sh"
        try:
            os.symlink(lanzar, atajo)
        except (OSError, NotImplementedError):
            print("      (sin permiso para crear enlaces: el caso del enlace se omite)")
        entorno, registro = abridor_falso(e)
        antes = sin_registro(e)
        documento = absoluta(e.base / "docs" / "scripts.md")
        if atajo.is_symlink():
            listado = (f"enlaces de {documento}: 2\n  1  archivo  script -> {absoluta(script)}\n"
                       f"  2  archivo  atajo -> {absoluta(atajo)}\n")
        else:
            listado = (f"enlaces de {documento}: 2\n  1  archivo  script -> {absoluta(script)}\n"
                       f"rotos: 1\n  no existe  atajo -> {absoluta(atajo)}\n")
        assert e.correr("--enlaces", "docs/scripts.md", "--abrir", "1", cwd=e.base, entorno=entorno) == (
            0, listado + f"{MUESTRA}: {real(script)} ({COMO_SE_MUESTRA})\n", "")
        assert llamadas(registro) == [argumentos_del_abridor(script, False)], llamadas(registro)
        if atajo.is_symlink():
            assert e.correr("--enlaces", "docs/scripts.md", "--abrir", "2", cwd=e.base, entorno=entorno) == (
                0, listado + f"{MUESTRA}: {real(lanzar)} ({COMO_SE_MUESTRA})\n", "")
            assert llamadas(registro)[1:] == [argumentos_del_abridor(lanzar, False)], llamadas(registro)
        assert sin_registro(e) == antes


def test_abrir_un_numero_fuera_de_la_lista_sale_con_uno_dice_cuantos_tiene_y_no_lanza_nada():
    with Escenario() as e:
        ticket_con_enlaces(e)
        entorno, registro = abridor_falso(e)
        for numero in ("0", "7", "-1", "99999999999999999999"):
            errores = rechazado(e, 1, "no está en la lista", "--enlaces", "12", "--abrir", numero, "--raiz", str(e.raiz), entorno=entorno)
            assert errores == f"ticket: el {int(numero)} no está en la lista: tiene 6 enlaces para abrir, del 1 al 6\n", errores
        e.escribir({"uno.md": b"[yo](uno.md) [falta](falta.md)\n", "rotos.md": b"[falta](falta.md) [web](https://example.org)\n"}, raiz=e.base)
        errores = rechazado(e, 1, "no está en la lista", "--enlaces", "uno.md", "--abrir", "2", cwd=e.base, entorno=entorno)
        assert errores == "ticket: el 2 no está en la lista: tiene 1 enlace para abrir, el 1\n", errores
        errores = rechazado(e, 1, "no hay enlaces", "--enlaces", "rotos.md", "--abrir", "1", cwd=e.base, entorno=entorno)
        assert errores == "ticket: no hay enlaces para abrir: la lista no tiene ninguno que exista\n", errores
        assert llamadas(registro) == []


def test_abrir_sin_un_entero_con_copiar_o_fuera_de_enlaces_es_error_de_uso():
    with Escenario() as e:
        ticket_con_enlaces(e)
        entorno, registro = abridor_falso(e)
        antes = arbol(e.base)
        casos = [
            ("--enlaces", "12", "--abrir"), ("--enlaces", "12", "--abrir", "x"), ("--enlaces", "12", "--abrir", "1.5"),
            ("--enlaces", "12", "--abrir", ""), ("--enlaces", "12", "--abrir", "٣"), ("--enlaces", "12", "--abrir", "1e3"),
            ("--enlaces", "12", "--abrir", " 1"), ("--enlaces", "12", "--abrir", "--copiar"),
            ("--enlaces", "12", "--abrir", "1", "--copiar"), ("--enlaces", "12", "--copiar", "--abrir", "1"),
            ("--enlaces", "12", "--abrir", "1", "--abrir", "2"), ("--enlaces", "12", "--abrir", "1", "--ensayo"),
            ("--abrir", "1"), ("--abrir", "1", "12"), ("--siguiente", "T", "--abrir", "1"), ("--activar", "12", "--abrir", "1"),
            ("--desactivar", "12", "--abrir", "1"), ("--cobertura", "--abrir", "1"), ("12", "x", "--abrir", "1"),
            ("--enlaces", "12", "--abrir", "9" * 5000), ("--enlaces", "12", "--abrir", "-" + "1" * 5000),
        ]
        for argv in casos:
            assert e.correr(*argv, "--raiz", str(e.raiz), entorno=entorno) == (2, "", USO), argv
        assert llamadas(registro) == [] and arbol(e.base) == antes


def test_abrir_en_una_sesion_remota_no_abre_dice_por_que_y_sale_con_uno():
    with Escenario() as e:
        listado, rutas = ticket_con_enlaces(e)
        entorno, registro = abridor_falso(e)
        antes = arbol(e.base)
        remota = {**entorno, "SSH_CONNECTION": "10.0.0.1 5000 10.0.0.2 22"}
        assert e.correr("--enlaces", "12", "--abrir", "3", "--raiz", str(e.raiz), entorno=remota) == (
            1, listado, f"ticket: no se abrió {rutas[2]}: la sesión es remota (SSH_CONNECTION), así que se abriría en otra máquina\n")
        assert llamadas(registro) == [] and arbol(e.base) == antes


def test_abrir_sin_el_abridor_del_sistema_no_abre_lo_nombra_y_sale_con_uno():
    with Escenario() as e:
        listado, rutas = ticket_con_enlaces(e)
        entorno, _ = abridor_falso(e)
        vacio = e.base / "path-vacio"
        vacio.mkdir()
        antes = arbol(e.base)
        assert e.correr("--enlaces", "12", "--abrir", "1", "--raiz", str(e.raiz), entorno={**entorno, "PATH": str(vacio)}) == (
            1, listado, f"ticket: no se abrió {rutas[0]}: no encontré {ABRIDOR_DEL_SISTEMA} en el PATH\n")
        assert arbol(e.base) == antes


def test_abrir_una_ruta_con_coma_en_windows_no_la_abre_y_sale_con_uno_y_en_los_demas_la_abre():
    with Escenario() as e:
        e.escribir({"docs/comas.md": b"[coma](q,evil.bat,y.md)\n", "docs/q,evil.bat,y.md": b"x"}, raiz=e.base)
        coma = e.base / "docs" / "q,evil.bat,y.md"
        entorno, registro = abridor_falso(e)
        listado = f"enlaces de {absoluta(e.base / 'docs' / 'comas.md')}: 1\n  1  archivo  coma -> {absoluta(coma)}\n"
        antes = sin_registro(e)
        resultado = e.correr("--enlaces", "docs/comas.md", "--abrir", "1", cwd=e.base, entorno=entorno)
        if sys.platform == "win32":
            assert resultado == (1, listado, f"ticket: no se abrió {absoluta(coma)}: explorer separa las rutas en las comas y podría "
                                             "abrir otra cosa: ábrela a mano\n"), resultado
            assert llamadas(registro) == [], llamadas(registro)
        else:
            assert resultado == (0, listado + f"abierto con su programa: {real(coma)} ({ABRIDOR_DEL_SISTEMA})\n", ""), resultado
            assert llamadas(registro) == [argumentos_del_abridor(coma, True)], llamadas(registro)
        assert sin_registro(e) == antes


def test_enlaces_no_marca_un_destino_que_empieza_con_virgulilla_sin_barra():
    with Escenario() as e:
        e.escribir({"~notas.md": b"x", "doc.md": b"[nota](~notas.md) [falta](~falta.md) [casa](~/x.md)\n"}, raiz=e.base)
        codigo, salida, errores = e.correr("--enlaces", "doc.md", cwd=e.base)
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == (
            f"enlaces de {absoluta(e.base / 'doc.md')}: 3\n"
            f"  1  archivo  nota -> {absoluta(e.base / '~notas.md')}\n"
            "rotos: 2\n"
            f"  no existe  falta -> {absoluta(e.base / '~falta.md')}\n"
            f"  no existe  casa -> {absoluta(e.base / '~' / 'x.md')}  (ruta de la máquina)\n"
        ), salida


SKILLS = AQUI.parent / "skills"


def test_la_skill_enlaces_la_puede_invocar_el_modelo_y_abrir_solo_apunta_a_ella():
    doctor = importlib.import_module("doctor")
    enlaces = (SKILLS / "enlaces" / "SKILL.md").read_text(encoding="utf-8")
    abrir = (SKILLS / "abrir" / "SKILL.md").read_text(encoding="utf-8")
    cabecera = doctor.frontmatter(enlaces)
    assert not doctor.declara(cabecera, doctor.SIN_INVOCACION), cabecera
    assert doctor.declara(doctor.frontmatter(abrir), doctor.SIN_INVOCACION), "control: abrir sigue siendo solo del usuario"
    for opcion in ("--enlaces", "--abrir <n>", "--copiar"):
        assert opcion in enlaces and opcion in USO, opcion
    assert '"<S>/ticket.py"' in enlaces and "`<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`" in enlaces, enlaces[:600]
    assert "/odd-ws:enlaces" in abrir and "--abrir" not in abrir, "el procedimiento de abrir un enlace vive solo en la skill enlaces"


def test_abrir_y_revisar_dicen_que_hacer_con_el_aviso_de_cobertura_que_ya_salio_en_la_sesion():
    import config_loader
    skill = (SKILLS / "abrir" / "SKILL.md").read_text(encoding="utf-8")
    paso_8 = skill.split("## 8. Mostrar, escribir y cerrar")[1].split("\n## ")[0]
    assert "`references/cobertura.md`" in paso_8, paso_8
    referencias = [ruta.read_text(encoding="utf-8") for ruta in sorted(REFERENCIAS_DE_ABRIR.glob("*.md"))]
    abrir = " ".join("\n".join([skill, *referencias]).split())
    recibo = " ".join((SKILLS / "revisar" / "references" / "recibo.md").read_text(encoding="utf-8").split())
    corta = "`capas-cobertura: …; %s`" % config_loader.YA_AVISADO
    assert abrir.count(corta) == 2 and corta in recibo, corta
    assert "no lo repitas, y dilo en una línea solo si el ticket va a tocar esos archivos" in abrir


REFERENCIAS_DE_ABRIR = SKILLS / "abrir" / "references"
COMANDO_DE_TICKET_RE = re.compile(r'"<S>/ticket\.py"((?:[ \t]+[^\s`]+)*)')


def test_abrir_escribe_en_decisiones_lo_que_los_criterios_piden_antes_del_codigo_y_sin_el_bloque_calla():
    capas = importlib.import_module("odd_ws.capas")
    abrir = (SKILLS / "abrir" / "SKILL.md").read_text(encoding="utf-8")
    paso_0 = " ".join(abrir.split("## 7. El Paso 0 de diseño")[1].split("## 8.")[0].split())
    for pedazo in (f"`{capas.CRITERIOS_SKILL}`", f"`{capas.MARCA_ANTES_ABRE}`", f"`{capas.MARCA_ANTES_CIERRA}`",
                   "una línea pendiente en «Decisiones» por regla", "`- pendiente — <", "no digas nada"):
        assert pedazo in paso_0, (pedazo, paso_0)
    escribir = " ".join(abrir.split("## 8. Mostrar, escribir y cerrar")[1].split("## Los enlaces del ticket")[0].split())
    assert "las líneas pendientes del paso 7" in escribir, escribir
    assert "Decisiones, Gotchas" not in escribir, "«Decisiones» ya no queda como la trae la plantilla"
    prompt = (SKILLS / "revisar" / "references" / "prompt.md").read_text(encoding="utf-8")
    ya_decidido = prompt.split("Ya decidido en el ticket (## Decisiones)")[1].splitlines()[1]
    assert "sin las que empiezan con «- pendiente —»" in ya_decidido, "una línea pendiente no llega a los revisores como ya decidida"


def test_abrir_usa_backlog_renombrar_y_partir_como_los_acepta_ticket_py_y_reconfirma_un_ticket_del_backlog():
    abrir = (SKILLS / "abrir" / "SKILL.md").read_text(encoding="utf-8")
    alcance = (REFERENCIAS_DE_ABRIR / "backlog-y-alcance.md").read_text(encoding="utf-8")
    usados = set()
    for texto in (abrir, alcance):
        for coincidencia in COMANDO_DE_TICKET_RE.finditer(texto):
            argv = re.sub(r"<[^<>]+>", "x", coincidencia.group(1)).split()
            argumentos = t()._argumentos(argv)
            assert argumentos is not None, ("ticket.py no acepta", coincidencia.group(0))
            usados.add((argumentos[0], "--ensayo" in argv, "--backlog" in argv))
    for uso in (("crear", True, True), ("crear", False, True), ("renombrar", True, False), ("renombrar", False, False),
                ("partir", True, False), ("partir", False, False)):
        assert uso in usados, (uso, sorted(usados))
    assert "`references/scripts.md`" in abrir.split("## Scripts")[1], abrir.split("## Scripts")[1]
    tabla = (REFERENCIAS_DE_ABRIR / "scripts.md").read_text(encoding="utf-8").split("## Los comandos")[1]
    for fila in ("`ticket.py <id> <slug> --backlog`", "`ticket.py --renombrar <id> <slug>`", "`ticket.py --partir <id> <id-nuevo> <slug>`"):
        assert f"\n| {fila} |" in tabla, (fila, tabla)
    una = " ".join(abrir.split("- **Una:**")[1].split("- **Más de una:**")[0].split())
    for pedazo in ("`nuevo`", "Objetivo", "`Fuente:`", "antes de leer", "`references/backlog-y-alcance.md`"):
        assert pedazo in una, (pedazo, una)
    cambia = " ".join(abrir.split("## Cuando el alcance cambia")[1].split("\n## ")[0].split())
    for pedazo in ("`references/backlog-y-alcance.md`", "renombra", "parte"):
        assert pedazo in cambia, (pedazo, cambia)
    alcance = " ".join(alcance.split())
    for pedazo in ("backlog: no queda como ticket activo", "git -C", "branch -m", "«Worktree y rama»", "enlace para",
                   "lo corre el usuario", "retoma lo que falta"):
        assert pedazo in alcance, (pedazo, alcance)


def test_sin_abrir_ni_la_lista_ni_copiar_lanzan_el_abridor_y_copiar_sigue_igual():
    with Escenario() as e:
        listado, rutas = ticket_con_enlaces(e)
        entorno, registro = abridor_falso(e)
        copiar, copiado = portapapeles_falso(e)
        entorno["PATH"] = os.pathsep.join((copiar["PATH"], entorno["PATH"]))
        entorno["COPIADO_POR_EL_FALSO"] = copiar["COPIADO_POR_EL_FALSO"]
        assert e.correr("--enlaces", "12", "--raiz", str(e.raiz), entorno=entorno) == (0, listado, "")
        assert not copiado.exists()
        assert e.correr("--enlaces", "12", "--copiar", "--raiz", str(e.raiz), entorno=entorno) == (
            0, listado + "portapapeles: 8 rutas copiadas\n", "")
        assert copiado.read_bytes() == os.linesep.join(rutas).encode("utf-8"), copiado.read_bytes()
        assert llamadas(registro) == []


BACKLOG = "backlog: no queda como ticket activo"
ENTREGA_VIEJA = {"huella": "a" * 64, "fecha": "2026-12-01T10:00:00"}
ENTREGA_OTRA = {"huella": "b" * 64, "fecha": "2026-12-02T10:00:00"}
DOC_QUE_ENLAZA = ("﻿# 13\r\n- sale de [T-12](../12-viejo/CLAUDE.md#objetivo) y [sus notas](<../12-viejo/notas/guia.md>)\r\n"
                  "- [web](https://x.org/12-viejo) [parecido](../120-viejo/CLAUDE.md)\r\n")


def ruta_absoluta(e, relativa):
    return Path(os.path.abspath(e.raiz / relativa)).as_posix()


def entregas_json(e):
    return json.loads((e.raiz / ".claude" / "estado" / "entregas.json").read_text(encoding="utf-8"))


def test_backlog_crea_el_ticket_sin_marcarlo_activo_y_crear_sin_backlog_sigue_marcandolo():
    with Escenario() as e:
        assert e.correr("12", "actual", "--raiz", str(e.raiz))[0] == 0
        assert activo(e) == "tickets/12-actual\n", "control: crear sin --backlog lo deja activo"
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("13", "despues", "--backlog", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join([
            *lineas_creadas("13-despues"),
            "resumen: 3 creados, 0 ya existían",
            BACKLOG,
            f"ticket: {ruta_absoluta(e, 'tickets/13-despues')}",
        ]) + "\n", salida
        for ruta, datos in CREADOS.items():
            assert (carpeta(e, "13-despues") / ruta).read_bytes() == datos, ruta
        assert activo(e) == "tickets/12-actual\n"
        nuevas = {k for k in arbol(e.base) if k not in antes}
        assert nuevas == {"instancia/tickets/13-despues", "instancia/tickets/13-despues/.claude", "instancia/tickets/13-despues/notas"} | {
            f"instancia/tickets/13-despues/{r}" for r in CREADOS}, nuevas
    with Escenario() as e:
        assert e.correr("14", "suelto", "--raiz", str(e.raiz), "--backlog")[0] == 0
        assert activo(e) is None, "sin ticket activo, el backlog no deja uno"


def test_backlog_en_ensayo_muestra_el_plan_y_no_escribe_nada():
    with Escenario() as e:
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("13", "despues", "--raiz", str(e.raiz), "--ensayo", "--backlog")
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert arbol(e.base) == antes
        assert salida == "\n".join([
            *lineas_creadas("13-despues", verbo="crearía"),
            "ensayo: 3 se crearían, 0 ya existen, no se escribió nada",
            BACKLOG,
            f"ticket: {ruta_absoluta(e, 'tickets/13-despues')}",
        ]) + "\n", salida


def escenario_de_renombre(e):
    for id, slug in (("13", "otro"), ("12", "viejo")):
        assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
    e.escribir({
        "tickets/12-viejo/notas/propia.md": b"[yo](../CLAUDE.md)\n",
        "tickets/13-otro/CLAUDE.md": DOC_QUE_ENLAZA.encode("utf-8"),
        "tickets/13-otro/notas/otra.md": b"[T-12](../../12-viejo/CLAUDE.md)\n",
        "tickets/archivo/14-archivado/CLAUDE.md": b"[T-12](../../12-viejo/)\n",
        "tickets/_plantilla/notas/ejemplo/CLAUDE.md": b"[T-12](../../../12-viejo/)\n",
        ".claude/estado/entregas.json": json.dumps({"version": 1, "confirmadas": {"12-viejo": ENTREGA_VIEJA, "13-otro": ENTREGA_OTRA}}).encode("utf-8"),
    })
    return arbol(e.base)


SIN_RAMA = "rama: el ticket no nombra una rama que exista en los repos; si tiene una con «viejo», renómbrala tú: git branch -m <rama> <rama-nueva>"


def test_renombrar_mueve_la_carpeta_y_corrige_el_activo_las_entregas_y_los_enlaces_de_los_otros():
    with Escenario() as e:
        antes = escenario_de_renombre(e)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join([
            "movido tickets/12-viejo -> tickets/12-nuevo",
            "actualizado .claude/estado/ticket-activo: tickets/12-nuevo",
            "actualizado .claude/estado/entregas.json: 12-viejo -> 12-nuevo",
            "reescrito tickets/13-otro/CLAUDE.md: 2 enlaces",
            "reescrito tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
            SIN_RAMA,
            f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}",
        ]) + "\n", salida
        despues = arbol(e.base)
        movidos = {k: v for k, v in antes.items() if k.startswith("instancia/tickets/12-viejo")}
        assert movidos and {k.replace("tickets/12-viejo", "tickets/12-nuevo", 1): v for k, v in movidos.items()} == {
            k: v for k, v in despues.items() if k.startswith("instancia/tickets/12-nuevo")}, "la carpeta se mueve con sus bytes"
        assert not (e.raiz / "tickets" / "12-viejo").exists()
        assert activo(e) == "tickets/12-nuevo\n"
        assert entregas_json(e) == {"version": 1, "confirmadas": {"12-nuevo": ENTREGA_VIEJA, "13-otro": ENTREGA_OTRA}}
        assert despues["instancia/tickets/13-otro/CLAUDE.md"] == DOC_QUE_ENLAZA.replace("../12-viejo/", "../12-nuevo/").encode("utf-8")
        assert despues["instancia/tickets/archivo/14-archivado/CLAUDE.md"] == b"[T-12](../../12-nuevo/)\n"
        cambiados = {k for k in set(antes) | set(despues) if antes.get(k) != despues.get(k) and "/tickets/12-" not in k}
        assert cambiados == {"instancia/.claude/estado/ticket-activo", "instancia/.claude/estado/entregas.json",
                             "instancia/tickets/13-otro/CLAUDE.md", "instancia/tickets/archivo/14-archivado/CLAUDE.md"}, cambiados


def test_renombrar_no_toca_el_activo_de_otro_ticket_ni_crea_entregas_y_renombra_un_archivado_en_su_carpeta():
    with Escenario() as e:
        for id, slug in (("12", "viejo"), ("13", "otro")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join(["movido tickets/12-viejo -> tickets/12-nuevo", SIN_RAMA,
                                    f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}"]) + "\n", salida
        assert activo(e) == "tickets/13-otro\n" and not (e.raiz / ".claude" / "estado" / "entregas.json").exists()
        (e.raiz / "tickets" / "archivo").mkdir()
        os.rename(e.raiz / "tickets" / "12-nuevo", e.raiz / "tickets" / "archivo" / "12-nuevo")
        codigo, salida, errores = e.correr("--renombrar", "12", "final", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines()[0] == "movido tickets/archivo/12-nuevo -> tickets/archivo/12-final", salida
        assert (e.raiz / "tickets" / "archivo" / "12-final" / "CLAUDE.md").read_bytes() == CLAUDE_MD


def test_renombrar_en_ensayo_muestra_lo_que_haria_y_no_escribe_nada():
    with Escenario() as e:
        antes = escenario_de_renombre(e)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--ensayo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert arbol(e.base) == antes
        assert salida == "\n".join([
            "movería tickets/12-viejo -> tickets/12-nuevo",
            "actualizaría .claude/estado/ticket-activo: tickets/12-nuevo",
            "actualizaría .claude/estado/entregas.json: 12-viejo -> 12-nuevo",
            "reescribiría tickets/13-otro/CLAUDE.md: 2 enlaces",
            "reescribiría tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
            SIN_RAMA,
            "ensayo: no se movió ni se escribió nada",
            f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}",
        ]) + "\n", salida


def test_renombrar_sin_poder_mover_la_carpeta_sale_con_dos_y_no_toca_el_activo_ni_las_entregas_ni_los_enlaces():
    if os.name != "nt":
        print("      (solo Windows bloquea mover una carpeta con un archivo abierto: prueba omitida)")
        return
    with Escenario() as e:
        antes = escenario_de_renombre(e)
        with open(e.raiz / "tickets" / "12-viejo" / "notas" / "guia.md", "rb"):
            codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, salida) == (2, ""), (codigo, salida, errores)
        assert errores.startswith("ticket: no se pudo mover tickets/12-viejo a tickets/12-nuevo (") and errores.endswith(
            "): si una sesión, un editor o una terminal tiene abierta la carpeta, ciérrala y vuelve a correrlo\n"), errores
        assert arbol(e.base) == antes


def test_renombrar_avisa_por_stderr_el_documento_que_no_es_utf8_y_no_lo_toca():
    with Escenario() as e:
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        latin1 = "[T-12](../12-viejo/CLAUDE.md) señal\n".encode("latin-1")
        e.escribir({"tickets/13-otro/CLAUDE.md": latin1})
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert codigo == 0, (codigo, errores)
        assert errores == "ticket: aviso: tickets/13-otro/CLAUDE.md no se pudo leer como UTF-8: revisa a mano sus enlaces a tickets/12-viejo\n", errores
        assert "reescrito" not in salida and (e.raiz / "tickets" / "13-otro" / "CLAUDE.md").read_bytes() == latin1, salida


PENDIENTE = ".claude/estado/renombre-pendiente.json"
A_MEDIAS = ("): corrige la causa y vuelve a correr ticket.py --renombrar 12 nuevo, que retoma lo que falta\n")


def es_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def test_renombrar_que_falla_al_reescribir_un_enlace_lista_lo_pendiente_y_la_segunda_corrida_lo_termina():
    if es_root():
        print("      (root escribe aunque se quite el permiso: prueba omitida)")
        return
    with Escenario() as e:
        escenario_de_renombre(e)
        documento = e.raiz / "tickets" / "13-otro" / "CLAUDE.md"
        bloqueado = documento if os.name == "nt" else documento.parent
        os.chmod(bloqueado, stat.S_IREAD if os.name == "nt" else 0o555)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        os.chmod(bloqueado, stat.S_IREAD | stat.S_IWRITE if os.name == "nt" else 0o755)
        assert codigo == 2, (codigo, salida, errores)
        assert salida == "\n".join([
            "movido tickets/12-viejo -> tickets/12-nuevo",
            "actualizado .claude/estado/ticket-activo: tickets/12-nuevo",
            "actualizado .claude/estado/entregas.json: 12-viejo -> 12-nuevo",
            "pendiente: reescribiría tickets/13-otro/CLAUDE.md: 2 enlaces",
            "pendiente: reescribiría tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
            SIN_RAMA,
            f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}",
        ]) + "\n", salida
        assert errores.startswith("ticket: el ticket ya está en tickets/12-nuevo, pero quedaron pasos sin hacer (") and errores.endswith(A_MEDIAS), errores
        assert documento.read_bytes() == DOC_QUE_ENLAZA.encode("utf-8")
        assert (e.raiz / "tickets" / "archivo" / "14-archivado" / "CLAUDE.md").read_bytes() == b"[T-12](../../12-viejo/)\n"
        assert json.loads((e.raiz / PENDIENTE).read_text(encoding="utf-8")) == {
            "id": "12", "slug": "nuevo", "vieja": "tickets/12-viejo", "nueva": "tickets/12-nuevo"}
        rechazado(e, 1, "quedó a medias el renombre de tickets/12-viejo a tickets/12-nuevo: termínalo antes con ticket.py --renombrar 12 nuevo",
                  "--renombrar", "13", "otra-cosa", "--raiz", str(e.raiz))
        rechazado(e, 1, "termínalo antes con ticket.py --renombrar 12 nuevo", "--renombrar", "12", "distinto", "--raiz", str(e.raiz))
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--ensayo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, "") and arbol(e.base) == antes, (codigo, errores)
        assert salida.splitlines()[:3] == ["retomaría tickets/12-viejo -> tickets/12-nuevo: la carpeta ya está movida",
                                           "reescribiría tickets/13-otro/CLAUDE.md: 2 enlaces",
                                           "reescribiría tickets/archivo/14-archivado/CLAUDE.md: 1 enlace"], salida
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join([
            "retomado tickets/12-viejo -> tickets/12-nuevo: la carpeta ya estaba movida",
            "reescrito tickets/13-otro/CLAUDE.md: 2 enlaces",
            "reescrito tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
            SIN_RAMA,
            f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}",
        ]) + "\n", salida
        assert documento.read_bytes() == DOC_QUE_ENLAZA.replace("../12-viejo/", "../12-nuevo/").encode("utf-8")
        assert (e.raiz / "tickets" / "archivo" / "14-archivado" / "CLAUDE.md").read_bytes() == b"[T-12](../../12-nuevo/)\n"
        assert activo(e) == "tickets/12-nuevo\n" and not (e.raiz / PENDIENTE).exists()
        assert entregas_json(e) == {"version": 1, "confirmadas": {"12-nuevo": ENTREGA_VIEJA, "13-otro": ENTREGA_OTRA}}
        rechazado(e, 1, "tickets/12-nuevo ya se llama así", "--renombrar", "12", "nuevo", "--raiz", str(e.raiz))


def test_renombrar_que_falla_al_marcar_el_activo_deja_todo_pendiente_y_la_segunda_corrida_lo_termina():
    if es_root():
        print("      (root escribe aunque se quite el permiso: prueba omitida)")
        return
    with Escenario() as e:
        escenario_de_renombre(e)
        marca = e.raiz / ".claude" / "estado" / "ticket-activo"
        os.chmod(marca, stat.S_IREAD)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        os.chmod(marca, stat.S_IREAD | stat.S_IWRITE)
        assert codigo == 2 and errores.endswith(A_MEDIAS), (codigo, salida, errores)
        assert salida.splitlines()[:5] == [
            "movido tickets/12-viejo -> tickets/12-nuevo",
            "pendiente: actualizaría .claude/estado/ticket-activo: tickets/12-nuevo",
            "pendiente: actualizaría .claude/estado/entregas.json: 12-viejo -> 12-nuevo",
            "pendiente: reescribiría tickets/13-otro/CLAUDE.md: 2 enlaces",
            "pendiente: reescribiría tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
        ], salida
        assert activo(e) == "tickets/12-viejo\n" and (e.raiz / "tickets" / "12-nuevo").is_dir()
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines()[:5] == [
            "retomado tickets/12-viejo -> tickets/12-nuevo: la carpeta ya estaba movida",
            "actualizado .claude/estado/ticket-activo: tickets/12-nuevo",
            "actualizado .claude/estado/entregas.json: 12-viejo -> 12-nuevo",
            "reescrito tickets/13-otro/CLAUDE.md: 2 enlaces",
            "reescrito tickets/archivo/14-archivado/CLAUDE.md: 1 enlace",
        ], salida
        assert activo(e) == "tickets/12-nuevo\n" and not (e.raiz / PENDIENTE).exists()


def nota_rancia(e, vieja="tickets/12-viejo", nueva="tickets/12-nuevo"):
    e.escribir({PENDIENTE: json.dumps({"id": "12", "slug": "nuevo", "vieja": vieja, "nueva": nueva}).encode("utf-8")})


def test_renombrar_descarta_la_nota_rancia_de_una_corrida_que_murio_antes_de_mover_la_carpeta():
    with Escenario() as e:
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        nota_rancia(e)
        assert (e.raiz / "tickets" / "12-viejo").is_dir() and not (e.raiz / "tickets" / "12-nuevo").exists()
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, salida, errores)
        assert salida.splitlines()[0] == "movido tickets/12-viejo -> tickets/12-nuevo", salida
        assert (e.raiz / "tickets" / "12-nuevo" / "CLAUDE.md").read_bytes() == CLAUDE_MD
        assert not (e.raiz / "tickets" / "12-viejo").exists() and not (e.raiz / PENDIENTE).exists()


def test_renombrar_descarta_la_nota_rancia_sin_ninguna_de_sus_dos_carpetas_y_renombra_otro_ticket():
    with Escenario() as e:
        assert e.correr("13", "otro", "--raiz", str(e.raiz))[0] == 0
        nota_rancia(e)
        assert not (e.raiz / "tickets" / "12-viejo").exists() and not (e.raiz / "tickets" / "12-nuevo").exists()
        codigo, salida, errores = e.correr("--renombrar", "13", "final", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, salida, errores)
        assert salida.splitlines()[0] == "movido tickets/13-otro -> tickets/13-final", salida
        assert (e.raiz / "tickets" / "13-final").is_dir()


def test_renombrar_descarta_la_nota_rancia_cuya_carpeta_vieja_sigue_ahi_junto_a_la_nueva_y_renombra_otro_ticket():
    with Escenario() as e:
        for id, slug in (("12", "viejo"), ("13", "otro")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        (e.raiz / "tickets" / "12-nuevo").mkdir()
        nota_rancia(e)
        codigo, salida, errores = e.correr("--renombrar", "13", "final", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, salida, errores)
        assert salida.splitlines()[0] == "movido tickets/13-otro -> tickets/13-final", salida
        assert (e.raiz / "tickets" / "12-viejo").is_dir() and (e.raiz / "tickets" / "13-final").is_dir()


def test_renombrar_reescribe_los_enlaces_con_barra_invertida_sin_romperlos():
    with Escenario() as e:
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        e.escribir({"tickets/12-viejo/notas.md": b"x",
                    "tickets/13-otro/CLAUDE.md": b"[a](..\\12-viejo/CLAUDE.md)\n[b](..\\12-viejo)\n[c](..\\12-viejo\\notas.md)\n"})
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, "") and "reescrito tickets/13-otro/CLAUDE.md: 3 enlaces" in salida.splitlines(), (codigo, salida, errores)
        assert (e.raiz / "tickets" / "13-otro" / "CLAUDE.md").read_bytes() == (
            b"[a](..\\12-nuevo/CLAUDE.md)\n[b](..\\12-nuevo)\n[c](..\\12-nuevo\\notas.md)\n")
        if os.name == "nt":
            codigo, salida, errores = e.correr("--enlaces", "13", "--raiz", str(e.raiz))
            assert codigo == 0 and "rotos" not in salida and salida.count("  archivo  ") == 2 and salida.count("  carpeta  ") == 1, salida


def test_renombrar_reescribe_los_enlaces_del_propio_ticket_que_pasan_por_su_carpeta():
    with Escenario() as e:
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        e.escribir({"tickets/12-viejo/CLAUDE.md": b"[yo](../12-viejo/notas/guia.md) [aqui](notas/guia.md)\n"})
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--ensayo", "--raiz", str(e.raiz))
        assert codigo == 0 and "reescribiría tickets/12-nuevo/CLAUDE.md: 1 enlace" in salida.splitlines(), (codigo, salida, errores)
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert codigo == 0 and "reescrito tickets/12-nuevo/CLAUDE.md: 1 enlace" in salida.splitlines(), (codigo, salida, errores)
        assert (carpeta(e, "12-nuevo") / "CLAUDE.md").read_bytes() == b"[yo](../12-nuevo/notas/guia.md) [aqui](notas/guia.md)\n"


def aviso_de_id_largo(carpeta_, id, largo):
    return f"ticket: aviso: {carpeta_} también se lee como la carpeta de un id más largo ({largo}): revisa que sea la del {id}\n"


def test_renombrar_y_partir_con_otra_carpeta_del_mismo_prefijo_rechazan_como_activar_y_con_el_id_completo_siguen():
    with Escenario() as e:
        e.escribir({"tickets/T-1-2-sub/CLAUDE.md": b"x\n", "tickets/T-1-uno/CLAUDE.md": b"y\n"})
        varias = "el id T-1 tiene varias carpetas: tickets/T-1-2-sub, tickets/T-1-uno"
        rechazado(e, 1, varias, "--activar", "T-1", "--raiz", str(e.raiz))
        rechazado(e, 1, varias + "; deja una sola antes de seguir", "--renombrar", "T-1", "dos", "--raiz", str(e.raiz))
        rechazado(e, 1, varias, "--partir", "T-1", "T-9", "parte", "--raiz", str(e.raiz))
        codigo, salida, errores = e.correr("--renombrar", "T-1-2", "otro", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, "") and salida.splitlines()[0] == "movido tickets/T-1-2-sub -> tickets/T-1-2-otro", (codigo, salida, errores)
        assert (e.raiz / "tickets" / "T-1-uno" / "CLAUDE.md").read_bytes() == b"y\n"


def test_renombrar_y_partir_aceptan_la_unica_carpeta_del_id_aunque_su_slug_empiece_con_numero_o_tenga_mayusculas():
    with Escenario() as e:
        assert e.correr("50", "2-factor", "--backlog", "--raiz", str(e.raiz))[0] == 0
        codigo, salida, errores = e.correr("--renombrar", "50", "x", "--ensayo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, aviso_de_id_largo("tickets/50-2-factor", "50", "50-2")), (codigo, salida, errores)
        assert salida.splitlines()[0] == "movería tickets/50-2-factor -> tickets/50-x", salida
        codigo, salida, errores = e.correr("--partir", "50", "51", "parte", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, aviso_de_id_largo("tickets/50-2-factor", "50", "50-2")), (codigo, salida, errores)
        assert "enlace para tickets/50-2-factor/CLAUDE.md: [51-parte](../51-parte/CLAUDE.md)" in salida.splitlines(), salida
        codigo, salida, errores = e.correr("--renombrar", "50", "3-pasos", "--raiz", str(e.raiz))
        assert codigo == 0 and salida.splitlines()[0] == "movido tickets/50-2-factor -> tickets/50-3-pasos", (codigo, salida, errores)
        assert e.correr("--renombrar", "50", "x", "--raiz", str(e.raiz))[0] == 0, "el slug que empieza con número se vuelve a encontrar"
        e.escribir({"tickets/12-Mi-Ticket/CLAUDE.md": b"# 12\n"})
        codigo, salida, errores = e.correr("--renombrar", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, "") and salida.splitlines()[0] == "movido tickets/12-Mi-Ticket -> tickets/12-mi-ticket", (codigo, salida, errores)
        assert "12-mi-ticket" in os.listdir(e.raiz / "tickets") and "12-Mi-Ticket" not in os.listdir(e.raiz / "tickets")
        e.escribir({"tickets/13-Otro-Ticket/CLAUDE.md": b"# 13\n"})
        codigo, salida, errores = e.correr("--renombrar", "13", "otro", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, "") and salida.splitlines()[0] == "movido tickets/13-Otro-Ticket -> tickets/13-otro", (codigo, salida, errores)


def test_una_sola_carpeta_con_forma_de_id_mas_largo_se_acepta_con_un_aviso():
    with Escenario() as e:
        e.escribir({"tickets/T-1-2-sub/CLAUDE.md": b"x\n"})
        codigo, salida, errores = e.correr("--renombrar", "T-1", "x", "--ensayo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, aviso_de_id_largo("tickets/T-1-2-sub", "T-1", "T-1-2")), (codigo, salida, errores)
        assert salida.splitlines()[0] == "movería tickets/T-1-2-sub -> tickets/T-1-x", salida


def test_un_movimiento_que_falla_no_deja_la_carpeta_de_estado_que_creo():
    if os.name != "nt":
        print("      (solo Windows bloquea mover una carpeta con un archivo abierto: prueba omitida)")
        return
    with Escenario() as e:
        assert e.correr("12", "viejo", "--backlog", "--raiz", str(e.raiz))[0] == 0
        assert not (e.raiz / ".claude").exists(), "control: el backlog no crea la carpeta de estado"
        antes = arbol(e.base)
        with open(e.raiz / "tickets" / "12-viejo" / "notas" / "guia.md", "rb"):
            codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, salida) == (2, "") and errores.startswith("ticket: no se pudo mover tickets/12-viejo a tickets/12-nuevo ("), errores
        assert arbol(e.base) == antes, "ni la nota ni .claude/estado quedan"


def test_un_renombre_que_solo_cambia_mayusculas_y_falla_despues_de_mover_se_retoma():
    if os.name != "nt" or es_root():
        print("      (el cambio de solo mayúsculas sobre la misma carpeta es de Windows: prueba omitida)")
        return
    with Escenario() as e:
        e.escribir({"tickets/12-Mi-Ticket/CLAUDE.md": b"# 12\n", "tickets/13-otro/CLAUDE.md": b"[T-12](../12-Mi-Ticket/CLAUDE.md)\n"})
        documento = e.raiz / "tickets" / "13-otro" / "CLAUDE.md"
        os.chmod(documento, stat.S_IREAD)
        codigo, salida, errores = e.correr("--renombrar", "12", "mi-ticket", "--raiz", str(e.raiz))
        os.chmod(documento, stat.S_IREAD | stat.S_IWRITE)
        assert codigo == 2 and "pendiente: reescribiría tickets/13-otro/CLAUDE.md: 1 enlace" in salida.splitlines(), (codigo, salida, errores)
        codigo, salida, errores = e.correr("--renombrar", "12", "mi-ticket", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, salida, errores)
        assert salida.splitlines()[:2] == ["retomado tickets/12-Mi-Ticket -> tickets/12-mi-ticket: la carpeta ya estaba movida",
                                           "reescrito tickets/13-otro/CLAUDE.md: 1 enlace"], salida
        assert documento.read_bytes() == b"[T-12](../12-mi-ticket/CLAUDE.md)\n" and not (e.raiz / PENDIENTE).exists()


def test_renombrar_imprime_el_git_branch_m_de_la_rama_del_ticket_y_no_lo_corre():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x"})

        def git(*argv):
            return subprocess.run(["git", *argv], cwd=e.repo, env=e.entorno, check=True, capture_output=True).stdout.decode("utf-8")

        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
        git("branch", "feat/12-viejo")
        git("branch", "otra-rama")
        ramas = git("branch", "--list")
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        e.escribir({"tickets/12-viejo/CLAUDE.md": b"# 12\n- Worktree y rama: `feat/12-viejo` y `otra-rama`\n"})
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida.splitlines()[-3:] == [
            f'rama: renómbrala tú, ticket.py no corre git: git -C "{e.repo}" branch -m feat/12-viejo feat/12-nuevo',
            "rama: otra-rama no lleva «viejo»: se queda como está",
            f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}",
        ], salida
        assert git("branch", "--list") == ramas, "ticket.py no renombra la rama"
        assert e.git_global.read_bytes() == b"" and e.git_sistema.read_bytes() == b""


def test_renombrar_busca_la_rama_del_ticket_sin_distinguir_mayusculas_del_slug():
    with Escenario() as e:
        versionar(e, {"a.ext": b"x"})

        def git(*argv):
            return subprocess.run(["git", *argv], cwd=e.repo, env=e.entorno, check=True, capture_output=True).stdout.decode("utf-8")

        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
        git("branch", "feat/12-mi-ticket")
        e.escribir({"tickets/12-Mi-Ticket/CLAUDE.md": b"# 12\n- Worktree y rama: `feat/12-mi-ticket`\n"})
        codigo, salida, errores = e.correr("--renombrar", "12", "otro", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, salida, errores)
        assert f'rama: renómbrala tú, ticket.py no corre git: git -C "{e.repo}" branch -m feat/12-mi-ticket feat/12-otro' in salida.splitlines(), salida
        assert "se queda como está" not in salida, salida


def test_renombrar_rechaza_con_uno_y_sin_escribir_el_id_desconocido_el_destino_que_existe_y_el_slug_invalido():
    with Escenario() as e:
        assert e.correr("12", "viejo", "--raiz", str(e.raiz))[0] == 0
        errores = rechazado(e, 1, "el id 99 no tiene carpeta en tickets/", "--renombrar", "99", "nuevo", "--raiz", str(e.raiz))
        assert errores.startswith("ticket: ") and errores.count("\n") == 1, errores
        rechazado(e, 1, "el slug 'Nuevo' no es válido", "--renombrar", "12", "Nuevo", "--raiz", str(e.raiz))
        rechazado(e, 1, "el id '1 2' no es válido", "--renombrar", "1 2", "nuevo", "--raiz", str(e.raiz))
        rechazado(e, 1, "tickets/12-viejo ya se llama así", "--renombrar", "12", "viejo", "--raiz", str(e.raiz))
        rechazado(e, 1, "tickets/12-viejo ya se llama así", "--renombrar", "12", "viejo", "--ensayo", "--raiz", str(e.raiz))
        e.escribir({"tickets/12-nuevo": b"soy un archivo"})
        rechazado(e, 1, "ya existe tickets/12-nuevo: elige otro slug o mueve eso antes", "--renombrar", "12", "nuevo", "--raiz", str(e.raiz))
        rechazado(e, 1, "ya existe tickets/12-nuevo", "--renombrar", "12", "nuevo", "--ensayo", "--raiz", str(e.raiz))
        (e.raiz / "tickets" / "12-nuevo").unlink()
        (e.raiz / "tickets" / "12-otra").mkdir()
        errores = rechazado(e, 1, "el id 12 tiene varias carpetas: tickets/12-otra, tickets/12-viejo", "--renombrar", "12", "nuevo",
                            "--raiz", str(e.raiz))
        assert activo(e) == "tickets/12-viejo\n"


def test_partir_crea_el_ticket_nuevo_de_backlog_e_imprime_los_enlaces_reciprocos_sin_escribirlos():
    with Escenario() as e:
        assert e.correr("12", "grande", "--raiz", str(e.raiz))[0] == 0
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("--partir", "12", "13", "parte", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join([
            *lineas_creadas("13-parte"),
            "resumen: 3 creados, 0 ya existían",
            BACKLOG,
            "enlace para tickets/12-grande/CLAUDE.md: [13-parte](../13-parte/CLAUDE.md)",
            "enlace para tickets/13-parte/CLAUDE.md: [12-grande](../12-grande/CLAUDE.md)",
            f"ticket: {ruta_absoluta(e, 'tickets/13-parte')}",
        ]) + "\n", salida
        assert activo(e) == "tickets/12-grande\n"
        despues = arbol(e.base)
        assert {k: v for k, v in despues.items() if k in antes} == antes, "el ticket original y el resto quedan igual"
        assert (carpeta(e, "13-parte") / "CLAUDE.md").read_bytes() == CLAUDE_MD


def test_partir_desde_un_archivado_enlaza_con_la_ruta_relativa_y_en_ensayo_no_escribe():
    with Escenario() as e:
        (e.raiz / "tickets" / "archivo de 2025" / "12-grande").mkdir(parents=True)
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("--partir", "12", "13", "parte", "--ensayo", "--raiz", str(e.raiz))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert arbol(e.base) == antes
        assert salida == "\n".join([
            *lineas_creadas("13-parte", verbo="crearía"),
            "ensayo: 3 se crearían, 0 ya existen, no se escribió nada",
            BACKLOG,
            "enlace para tickets/archivo de 2025/12-grande/CLAUDE.md: [13-parte](../../13-parte/CLAUDE.md)",
            "enlace para tickets/13-parte/CLAUDE.md: [12-grande](<../archivo de 2025/12-grande/CLAUDE.md>)",
            f"ticket: {ruta_absoluta(e, 'tickets/13-parte')}",
        ]) + "\n", salida


def test_partir_rechaza_con_uno_y_sin_escribir_el_id_desconocido_el_id_nuevo_ocupado_y_el_slug_invalido():
    with Escenario() as e:
        for id, slug in (("12", "grande"), ("14", "ocupado")):
            assert e.correr(id, slug, "--raiz", str(e.raiz))[0] == 0
        rechazado(e, 1, "el id 99 no tiene carpeta en tickets/", "--partir", "99", "13", "parte", "--raiz", str(e.raiz))
        rechazado(e, 1, "el id 14 ya tiene carpeta en tickets/14-ocupado", "--partir", "12", "14", "parte", "--raiz", str(e.raiz))
        for id, slug in (("12", "parte"), ("12", "grande")):
            rechazado(e, 1, "el id nuevo tiene que ser otro que el 12: partir crea un ticket aparte", "--partir", "12", id, slug,
                      "--raiz", str(e.raiz))
        rechazado(e, 1, "el id nuevo tiene que ser otro que el 12", "--partir", "12", "12", "grande", "--ensayo", "--raiz", str(e.raiz))
        rechazado(e, 1, "el slug 'Parte' no es válido", "--partir", "12", "13", "Parte", "--raiz", str(e.raiz))
        rechazado(e, 1, "el id 'a/b' no es válido", "--partir", "a/b", "13", "parte", "--raiz", str(e.raiz))
        rechazado(e, 1, "el id 'a b' no es válido", "--partir", "12", "a b", "parte", "--ensayo", "--raiz", str(e.raiz))
    with Escenario(plantilla=False) as e:
        (e.raiz / "tickets" / "12-grande").mkdir(parents=True)
        rechazado(e, 1, "/odd-ws:bootstrap", "--partir", "12", "13", "parte", "--raiz", str(e.raiz))


def test_los_modos_nuevos_mal_formados_dan_la_linea_de_uso_y_dos():
    with Escenario() as e:
        casos = [
            ["--renombrar"], ["--renombrar", "12"], ["--renombrar", "12", "a", "b"], ["--renombrar", "12", "a", "--backlog"],
            ["--partir", "12", "13"], ["--partir", "12", "13", "a", "b"], ["--partir", "12", "13", "a", "--backlog"],
            ["--renombrar", "12", "a", "--partir"], ["--partir", "12", "13", "a", "--siguiente"], ["--renombrar", "12", "a", "--copiar"],
            ["12", "a", "--backlog", "--backlog"], ["--backlog"], ["--activar", "12", "--backlog"], ["--siguiente", "--backlog"],
            ["--cobertura", "--backlog"], ["--enlaces", "12", "--backlog"], ["12", "--renombrar"], ["12", "13", "--partir"],
        ]
        for argv in casos:
            rechazado(e, 2, USO.strip(), *argv)
            assert e.correr(*argv)[2] == USO, argv


def de_la_sesion(e, sesion):
    ruta = e.raiz / ".claude" / "estado" / "sesiones" / sesion / "ticket"
    return ruta.read_bytes() if ruta.is_file() else None


def como(sesion):
    return {SESION: sesion}


def test_crear_o_activar_con_la_sesion_guarda_el_ticket_en_la_sesion_y_en_la_instancia_sin_pisar_el_de_otra():
    with Escenario() as e:
        antes = arbol(e.base)
        codigo, salida, errores = e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join([*lineas_creadas("12-uno"), "resumen: 3 creados, 0 ya existían",
                                    f"ticket: {ruta_absoluta(e, 'tickets/12-uno')}"]) + "\n", "la salida no cambia con la sesión"
        nuevas = {k for k in arbol(e.base) if k not in antes and not k.startswith("instancia/tickets/")}
        assert nuevas == {"instancia/.claude", "instancia/.claude/estado", "instancia/.claude/estado/ticket-activo",
                          "instancia/.claude/estado/sesiones", "instancia/.claude/estado/sesiones/s1",
                          "instancia/.claude/estado/sesiones/s1/ticket"}, nuevas
        assert (activo(e), de_la_sesion(e, "s1")) == ("tickets/12-uno\n", b"tickets/12-uno\n")
        assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=como("s2"))[0] == 0
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == ("tickets/13-dos\n", b"tickets/12-uno\n", b"tickets/13-dos\n")
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s2")) == (0, "ticket activo: tickets/12-uno\n", "")
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == ("tickets/12-uno\n", b"tickets/12-uno\n", b"tickets/12-uno\n")
        assert e.correr("14", "tres", "--raiz", str(e.raiz), "--backlog", entorno=como("s1"))[0] == 0
        assert e.correr("15", "cuatro", "--raiz", str(e.raiz), "--ensayo", entorno=como("s1"))[0] == 0
        assert e.correr("--partir", "13", "16", "parte", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        rechazado(e, 1, "99", "--activar", "99", "--raiz", str(e.raiz), entorno=como("s1"))
        assert (activo(e), de_la_sesion(e, "s1")) == ("tickets/12-uno\n", b"tickets/12-uno\n"), "ni backlog, ni ensayo, ni partir, ni un rechazo"
        assert sorted(p.name for p in (e.raiz / ".claude" / "estado" / "sesiones").iterdir()) == ["s1", "s2"]


def test_en_codex_y_en_pi_la_sesion_sale_de_su_variable_y_con_varias_manda_la_de_claude_code():
    with Escenario() as e:
        codex, pi = {"CODEX_THREAD_ID": "c1"}, {"PI_SESSION_ID": "p1"}
        assert e.correr("12", "uno", "--raiz", str(e.raiz), entorno=codex)[0] == 0
        assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=pi)[0] == 0
        assert (activo(e), de_la_sesion(e, "c1"), de_la_sesion(e, "p1")) == ("tickets/13-dos\n", b"tickets/12-uno\n", b"tickets/13-dos\n")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=codex) == (0, "ticket activo: tickets/12-uno\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=pi) == (0, "ticket activo: tickets/13-dos\n", "")
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=codex) == (
            0, "marca de la instancia: tickets/13-dos (no es el 12)\nticket de esta sesión: quitado (era tickets/12-uno)\n", "")
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno={**como("s1"), **codex, **pi})[0] == 0
        assert (de_la_sesion(e, "s1"), de_la_sesion(e, "c1"), de_la_sesion(e, "p1")) == (
            b"tickets/12-uno\n", b"\n", b"tickets/13-dos\n"), "con las tres, la de Claude Code"
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno={**codex, **pi})[0] == 0
        assert (de_la_sesion(e, "c1"), de_la_sesion(e, "p1")) == (b"tickets/12-uno\n", b"tickets/13-dos\n"), "con dos, la de Codex"


def test_cobertura_avisa_completo_una_vez_por_sesion_tambien_en_codex_y_en_pi():
    import config_loader
    with Escenario() as e:
        versionar(e, {"a.ext": b"x", "scripts/x.mjs": b"x"})
        completo = (0, "aviso capas-cobertura: extensiones versionadas sin capa: .mjs (1)\n"
                       "  cómo: " + config_loader.ayuda_de_cobertura({".mjs": 1}) + "\n", "")
        repetido = (0, "capas-cobertura: extensiones versionadas sin capa: .mjs (1); "
                       "ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor\n", "")
        for variable, sesion in (("CODEX_THREAD_ID", "c1"), ("PI_SESSION_ID", "p1")):
            assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={variable: sesion}) == completo, variable
            assert e.correr("--cobertura", "--raiz", str(e.raiz), entorno={variable: sesion}) == repetido, variable
            assert (e.raiz / ".claude" / "estado" / "primer-toque" / sesion / "aviso.capas-cobertura").is_file(), variable


def test_la_primera_escritura_de_una_sesion_poda_las_carpetas_de_sesiones_viejas():
    import time

    with Escenario() as e:
        assert e.correr("12", "uno", "--raiz", str(e.raiz))[0] == 0
        sesiones = e.raiz / ".claude" / "estado" / "sesiones"
        for nombre in ("vieja", "reciente"):
            (sesiones / nombre).mkdir(parents=True)
            (sesiones / nombre / "ticket").write_bytes(b"tickets/12-uno\n")
        hace_ocho_dias = time.time() - 8 * 86400
        os.utime(sesiones / "vieja", (hace_ocho_dias, hace_ocho_dias))
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert sorted(p.name for p in sesiones.iterdir()) == ["reciente", "s1"]
        os.utime(sesiones / "reciente", (hace_ocho_dias, hace_ocho_dias))
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert sorted(p.name for p in sesiones.iterdir()) == ["reciente", "s1"], "solo poda la sesión que estrena carpeta"


def test_activo_dice_el_ticket_de_la_sesion_y_si_no_guardo_uno_la_marca_de_la_instancia_sin_escribir_nada():
    with Escenario() as e:
        assert e.correr("--activo", "--raiz", str(e.raiz)) == (0, "sin ticket activo\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "sin ticket activo\n", "")
        assert e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=como("s2"))[0] == 0
        antes = arbol(e.base)
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "ticket activo: tickets/12-uno\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s2")) == (0, "ticket activo: tickets/13-dos\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s3")) == (0, "ticket activo: tickets/13-dos\n", ""), "sin guardar"
        assert e.correr("--activo", "--raiz", str(e.raiz)) == (0, "ticket activo: tickets/13-dos\n", ""), "sin sesión"
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("../s1")) == (0, "ticket activo: tickets/13-dos\n", ""), "id inválido"
        assert e.correr("--activo", cwd=e.raiz / "tickets" / "12-uno", entorno=como("s1")) == (0, "ticket activo: tickets/12-uno\n", "")
        assert arbol(e.base) == antes, "--activo solo lee"
        (e.raiz / ".claude" / "estado" / "ticket-activo").unlink()
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "ticket activo: tickets/12-uno\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s3")) == (0, "sin ticket activo\n", "")
        (e.raiz / ".claude" / "estado" / "sesiones" / "s1" / "ticket").write_bytes(b"\xff\xfe\n")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "sin ticket activo\n", ""), "ilegible: como sin guardar"
        rechazado(e, 2, "workspace.config.json", "--activo", cwd=e.base, entorno=como("s1"))


def test_activo_mal_formado_da_la_linea_de_uso_y_dos():
    with Escenario() as e:
        for argv in (["--activo", "12"], ["--activo", "--ensayo"], ["--activo", "--backlog"], ["--activo", "--activo"],
                     ["--activo", "--siguiente"], ["12", "a", "--activo"], ["--activo", "--copiar"], ["--activo", "--raiz"]):
            rechazado(e, 2, USO.strip(), *argv)
            assert e.correr(*argv)[2] == USO, argv


def test_activo_valida_el_ticket_como_el_inicio_de_sesion_y_si_no_vale_dice_sin_ticket_activo():
    with Escenario() as e:
        assert e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        sesion = e.raiz / ".claude" / "estado" / "sesiones" / "s1" / "ticket"
        for contenido in ("tickets/12-borrado\n", "﻿tickets/12-uno\n", "tickets/12-uno\notra linea\n", "../../etc\n",
                          "tickets/../tickets/12-uno\n", "tickets\\12-uno\n"):
            sesion.write_bytes(contenido.encode("utf-8"))
            antes = arbol(e.base)
            assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "sin ticket activo\n", ""), contenido
            assert arbol(e.base) == antes, contenido
        assert e.correr("--activo", "--raiz", str(e.raiz)) == (0, "ticket activo: tickets/12-uno\n", "")
        for marca in ("../../etc\n", "tickets/12-borrado\n", "﻿tickets/12-uno\n"):
            (e.raiz / ".claude" / "estado" / "ticket-activo").write_bytes(marca.encode("utf-8"))
            assert e.correr("--activo", "--raiz", str(e.raiz)) == (0, "sin ticket activo\n", ""), marca
            assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s9")) == (0, "sin ticket activo\n", ""), marca


def test_una_sesion_que_dejo_su_ticket_no_toma_despues_el_que_otra_sesion_marco():
    with Escenario() as e:
        assert e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert de_la_sesion(e, "s1") == b"\n"
        assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=como("s2"))[0] == 0
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "sin ticket activo\n", "")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s3")) == (0, "ticket activo: tickets/13-dos\n", ""), "sin guardar"
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "ticket activo: tickets/12-uno\n", "")


AVISO_DE_LA_SESION = ("ticket: aviso: no se pudo escribir .claude/estado/sesiones/{}/ticket (", "), así que el ticket de esta sesión no cambió\n")


def con_aviso_de_la_sesion(errores, sesion):
    inicio, fin = AVISO_DE_LA_SESION
    return errores.startswith(inicio.format(sesion)) and errores.endswith(fin) and errores.count("\n") == 1


def test_si_no_puede_escribir_el_ticket_de_la_sesion_crear_activar_y_desactivar_igual_terminan_y_lo_avisan():
    with Escenario() as e:
        sesiones = e.raiz / ".claude" / "estado" / "sesiones"
        sesiones.parent.mkdir(parents=True)
        sesiones.write_bytes(b"")
        codigo, salida, errores = e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))
        assert codigo == 0 and con_aviso_de_la_sesion(errores, "s1"), (codigo, errores)
        assert salida == "\n".join([*lineas_creadas("12-uno"), "resumen: 3 creados, 0 ya existían",
                                    f"ticket: {ruta_absoluta(e, 'tickets/12-uno')}"]) + "\n", salida
        assert activo(e) == "tickets/12-uno\n" and sesiones.read_bytes() == b""
        codigo, salida, errores = e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))
        assert (codigo, salida) == (0, "ticket activo: tickets/12-uno\n") and con_aviso_de_la_sesion(errores, "s1"), (codigo, salida, errores)
        sesiones.unlink()
        (sesiones / "s1" / "ticket").mkdir(parents=True)
        codigo, salida, errores = e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))
        assert (codigo, salida) == (0, "ticket activo: tickets/12-uno\n") and con_aviso_de_la_sesion(errores, "s1"), (codigo, salida, errores)
        assert sorted(p.name for p in (sesiones / "s1").iterdir()) == ["ticket"], "sin temporales"
        codigo, salida, errores = e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=como("s1"))
        assert (codigo, salida) == (0, "marca de la instancia: quitada (era tickets/12-uno)\nticket de esta sesión: ninguno\n"), salida
        assert con_aviso_de_la_sesion(errores, "s1") and activo(e) is None, errores
        if os.name == "nt":
            codigo, salida, errores = e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("nul"))
            assert (codigo, salida) == (0, "ticket activo: tickets/12-uno\n") and con_aviso_de_la_sesion(errores, "nul"), (codigo, salida, errores)


def test_desactivar_con_la_sesion_dice_que_hizo_con_la_marca_de_la_instancia_y_con_el_ticket_de_la_sesion():
    with Escenario() as e:
        assert e.correr("12", "uno", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=como("s2"))[0] == 0
        assert e.correr("--desactivar", "13", "--raiz", str(e.raiz), entorno=como("s1")) == (
            0, "marca de la instancia: quitada (era tickets/13-dos)\nticket de esta sesión: tickets/12-uno (no es el 13)\n", "")
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == (None, b"tickets/12-uno\n", b"tickets/13-dos\n")
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=como("s1")) == (
            0, "marca de la instancia: ninguna\nticket de esta sesión: quitado (era tickets/12-uno)\n", "")
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == (None, b"\n", b"tickets/13-dos\n")
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("--desactivar", "13", "--raiz", str(e.raiz), entorno=como("s2")) == (
            0, "marca de la instancia: tickets/12-uno (no es el 13)\nticket de esta sesión: quitado (era tickets/13-dos)\n", "")
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == ("tickets/12-uno\n", b"tickets/12-uno\n", b"\n")
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=como("s2")) == (
            0, "marca de la instancia: quitada (era tickets/12-uno)\nticket de esta sesión: ninguno\n", ""), "s2 no toma el de s1"
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2")) == (None, b"tickets/12-uno\n", b"\n")
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=como("s3")) == (
            0, "marca de la instancia: quitada (era tickets/12-uno)\nticket de esta sesión: quitado (era tickets/12-uno)\n", ""), "sin guardar"
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s3")) == (None, b"tickets/12-uno\n", b"\n")


def test_renombrar_sigue_el_ticket_en_cada_sesion_que_lo_guardo_y_no_toca_las_demas():
    with Escenario() as e:
        assert e.correr("13", "otro", "--raiz", str(e.raiz), entorno=como("s2"))[0] == 0
        assert e.correr("12", "viejo", "--raiz", str(e.raiz), entorno=como("s1"))[0] == 0
        assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=como("s3"))[0] == 0
        antes = arbol(e.base)
        pasos = [".claude/estado/ticket-activo: tickets/12-nuevo", ".claude/estado/sesiones/s1/ticket: tickets/12-nuevo",
                 ".claude/estado/sesiones/s3/ticket: tickets/12-nuevo"]
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--ensayo", "--raiz", str(e.raiz), entorno=como("s2"))
        assert (codigo, errores) == (0, "") and arbol(e.base) == antes, (codigo, errores)
        assert salida == "\n".join(["movería tickets/12-viejo -> tickets/12-nuevo", *("actualizaría " + p for p in pasos), SIN_RAMA,
                                    "ensayo: no se movió ni se escribió nada", f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}"]) + "\n", salida
        codigo, salida, errores = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz), entorno=como("s2"))
        assert (codigo, errores) == (0, ""), (codigo, errores)
        assert salida == "\n".join(["movido tickets/12-viejo -> tickets/12-nuevo", *("actualizado " + p for p in pasos), SIN_RAMA,
                                    f"ticket: {ruta_absoluta(e, 'tickets/12-nuevo')}"]) + "\n", salida
        assert (activo(e), de_la_sesion(e, "s1"), de_la_sesion(e, "s2"), de_la_sesion(e, "s3")) == (
            "tickets/12-nuevo\n", b"tickets/12-nuevo\n", b"tickets/13-otro\n", b"tickets/12-nuevo\n")
        assert e.correr("--activo", "--raiz", str(e.raiz), entorno=como("s1")) == (0, "ticket activo: tickets/12-nuevo\n", "")


def test_sin_un_id_de_sesion_valido_crear_activar_desactivar_y_renombrar_no_tocan_las_sesiones():
    for entorno in ({}, como(""), como("../s1"), como("x" * 129)):
        with Escenario() as e:
            assert e.correr("12", "viejo", "--raiz", str(e.raiz), entorno=entorno)[0] == 0
            assert e.correr("13", "dos", "--raiz", str(e.raiz), entorno=entorno)[0] == 0
            assert e.correr("--activar", "12", "--raiz", str(e.raiz), entorno=entorno) == (0, "ticket activo: tickets/12-viejo\n", "")
            codigo, salida, _ = e.correr("--renombrar", "12", "nuevo", "--raiz", str(e.raiz), entorno=entorno)
            assert codigo == 0 and salida.splitlines()[:2] == ["movido tickets/12-viejo -> tickets/12-nuevo",
                                                               "actualizado .claude/estado/ticket-activo: tickets/12-nuevo"], salida
            assert e.correr("--desactivar", "13", "--raiz", str(e.raiz), entorno=entorno) == (
                0, "ticket activo: tickets/12-nuevo (no es el 13)\n", "")
            assert e.correr("--desactivar", "12", "--raiz", str(e.raiz), entorno=entorno) == (0, "sin ticket activo\n", "")
            assert activo(e) is None
            assert not (e.raiz / ".claude" / "estado" / "sesiones").exists(), entorno


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    if hay_repo_arriba(tempfile.gettempdir()):
        print("el directorio temporal está dentro de un repo: el aislamiento de las pruebas no vale")
        return 1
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
