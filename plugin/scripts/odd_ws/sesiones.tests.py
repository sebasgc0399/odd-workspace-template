import sys

sys.dont_write_bytecode = True

import importlib
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []


def m():
    return importlib.import_module("odd_ws.sesiones")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


class Instancia:
    def __enter__(self):
        self.raiz = Path(os.path.realpath(tempfile.mkdtemp(prefix="sesiones-test-")))
        return self.raiz

    def __exit__(self, *_):
        shutil.rmtree(self.raiz, onexc=_quitar)
        if self.raiz.exists():
            SOBRANTES.append(str(self.raiz))


def archivo_de(raiz, sesion):
    return raiz / ".claude" / "estado" / "sesiones" / sesion / "ticket"


def marcar_la_instancia(raiz, texto):
    ruta = raiz / ".claude" / "estado" / "ticket-activo"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(texto.encode("utf-8"))


def archivos(raiz):
    return sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file())


def test_guarda_el_ticket_de_la_sesion_en_su_carpeta_y_lo_lee():
    with Instancia() as raiz:
        assert m().guardar_ticket(raiz, "s1", "tickets/T-7-algo") is True, "la carpeta de la sesión es nueva"
        assert archivo_de(raiz, "s1").read_bytes() == b"tickets/T-7-algo\n"
        assert m().ticket_guardado(raiz, "s1") == "tickets/T-7-algo"
        assert m().guardar_ticket(str(raiz), "s1", "tickets/T-8-otro") is False, "la carpeta ya estaba"
        assert m().ticket_guardado(str(raiz), "s1") == "tickets/T-8-otro"
        assert archivos(raiz) == [".claude/estado/sesiones/s1/ticket"], "sin temporales"
        assert Path(m().carpeta(raiz, "s1")) == archivo_de(raiz, "s1").parent


def test_cada_sesion_guarda_el_suyo_y_ninguna_pisa_el_de_otra():
    with Instancia() as raiz:
        m().guardar_ticket(raiz, "s1", "tickets/T-7-algo")
        m().guardar_ticket(raiz, "s2", "tickets/T-8-otro")
        m().guardar_ticket(raiz, "s2", "tickets/T-9-mas")
        assert (m().ticket_guardado(raiz, "s1"), m().ticket_guardado(raiz, "s2")) == ("tickets/T-7-algo", "tickets/T-9-mas")
        assert m().guardados(raiz) == [("s1", "tickets/T-7-algo"), ("s2", "tickets/T-9-mas")]
        m().olvidar_ticket(raiz, "s2")
        m().olvidar_ticket(raiz, "s2")
        assert m().guardados(raiz) == [("s1", "tickets/T-7-algo")]
        assert m().ticket_guardado(raiz, "s1") == "tickets/T-7-algo"


def test_un_id_de_sesion_invalido_no_lee_ni_escribe_fuera_de_su_carpeta():
    with Instancia() as raiz:
        afuera = raiz / ".claude" / "estado" / "ticket"
        afuera.parent.mkdir(parents=True)
        afuera.write_bytes(b"tickets/T-1-afuera\n")
        for malo in (None, "", "..", "../..", "a/b", "a\\b", "x" * 129, 7):
            assert m().ticket_guardado(raiz, malo) is None, malo
            try:
                m().guardar_ticket(raiz, malo, "tickets/T-7-algo")
            except ValueError:
                pass
            else:
                raise AssertionError("guardar con el id %r tiene que rechazarse" % (malo,))
            m().olvidar_ticket(raiz, malo)
        assert archivos(raiz) == [".claude/estado/ticket"], archivos(raiz)
        assert afuera.read_bytes() == b"tickets/T-1-afuera\n"


def test_el_activo_es_el_de_la_sesion_y_sin_el_la_marca_de_la_instancia():
    with Instancia() as raiz:
        assert m().ticket_activo(raiz, "s1") is None and m().marca_de_la_instancia(raiz) is None
        marcar_la_instancia(raiz, "tickets/T-8-otro\n")
        assert m().marca_de_la_instancia(raiz) == "tickets/T-8-otro"
        assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro", "sin archivo, la marca de la instancia, como antes"
        assert m().ticket_activo(raiz, None) == "tickets/T-8-otro", "sin sesión, la marca de la instancia"
        m().guardar_ticket(raiz, "s1", "tickets/T-7-algo")
        assert m().ticket_activo(raiz, "s1") == "tickets/T-7-algo", "el de la sesión primero"
        assert m().ticket_activo(raiz, "s2") == "tickets/T-8-otro", "otra sesión no ve el de s1"
        (raiz / ".claude" / "estado" / "ticket-activo").unlink()
        assert m().ticket_activo(raiz, "s1") == "tickets/T-7-algo", "el de la sesión no depende de la marca de la instancia"


def test_un_archivo_que_falta_vacio_ilegible_o_a_medias_es_como_si_la_sesion_no_guardara_nada():
    with Instancia() as raiz:
        marcar_la_instancia(raiz, "tickets/T-8-otro\n")
        ruta = archivo_de(raiz, "s1")
        ruta.parent.mkdir(parents=True)
        (ruta.parent / "ticket.1234.tmp").write_bytes(b"tickets/T-7-a")
        assert m().ticket_guardado(raiz, "s1") is None, "un temporal de una escritura cortada no cuenta"
        for contenido in (b"", b"  \n", b"\xff\xfe no es utf-8\n"):
            ruta.write_bytes(contenido)
            assert m().ticket_guardado(raiz, "s1") is None, contenido
            assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro", contenido
        assert m().guardados(raiz) == []
        ruta.unlink()
        ruta.mkdir()
        assert m().ticket_guardado(raiz, "s1") is None, "una carpeta donde va el archivo"
        assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro"


ESCRITOR = """import sys
sys.path.insert(0, sys.argv[1])
from odd_ws import sesiones
for _ in range(int(sys.argv[5])):
    sesiones.guardar_ticket(sys.argv[2], sys.argv[3], sys.argv[4])
"""


def test_escrituras_y_lecturas_a_la_vez_no_fallan_ni_dejan_un_archivo_a_medias():
    with Instancia() as raiz:
        m().guardar_ticket(raiz, "s1", "tickets/T-7-algo")
        escritores = [subprocess.Popen([sys.executable, "-I", "-c", ESCRITOR, str(AQUI.parent), str(raiz), "s1", valor, "150"],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                      for valor in ("tickets/T-7-algo", "tickets/T-8-otro")]
        leidos = set()
        while any(p.poll() is None for p in escritores):
            leidos.add(m().ticket_guardado(raiz, "s1"))
        salidas = [(p.returncode, p.stderr.read().decode("utf-8", "replace")) for p in escritores]
        assert salidas == [(0, "")] * 2, salidas
        assert leidos <= {"tickets/T-7-algo", "tickets/T-8-otro"}, leidos
        assert archivos(raiz) == [".claude/estado/sesiones/s1/ticket"], archivos(raiz)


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
