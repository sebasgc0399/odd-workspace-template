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
        return self

    def anotar(self, mensaje, evento="PostToolUse"):
        m().anotar("verificar_capa", {"hook_event_name": evento}, RuntimeError(mensaje), str(self.raiz))

    def mensajes(self):
        return [entrada["mensaje"] for entrada in m().leer(str(self.raiz))]

    def estado(self):
        return sorted(p.name for p in (self.raiz / ".claude" / "estado").iterdir())

    def __exit__(self, *_):
        shutil.rmtree(self.raiz, onexc=_quitar)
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
