import sys

sys.dont_write_bytecode = True

import importlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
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
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.raiz, onexc=_quitar)
        else:
            shutil.rmtree(self.raiz, onerror=_quitar)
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


def test_un_archivo_que_falta_ilegible_o_a_medias_es_como_si_la_sesion_no_guardara_nada():
    with Instancia() as raiz:
        marcar_la_instancia(raiz, "tickets/T-8-otro\n")
        ruta = archivo_de(raiz, "s1")
        ruta.parent.mkdir(parents=True)
        (ruta.parent / "ticket.1234.tmp").write_bytes(b"tickets/T-7-a")
        assert m().ticket_guardado(raiz, "s1") is None, "un temporal de una escritura cortada no cuenta"
        assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro"
        ruta.write_bytes(b"\xff\xfe no es utf-8\n")
        assert (m().ticket_guardado(raiz, "s1"), m().ticket_propio(raiz, "s1")) == (None, None)
        assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro"
        assert m().guardados(raiz) == []
        ruta.unlink()
        ruta.mkdir()
        assert m().ticket_guardado(raiz, "s1") is None, "una carpeta donde va el archivo"
        assert m().ticket_activo(raiz, "s1") == "tickets/T-8-otro"


def test_una_sesion_que_guardo_ninguno_no_tiene_ticket_aunque_la_instancia_marque_el_de_otra():
    with Instancia() as raiz:
        marcar_la_instancia(raiz, "tickets/T-8-otro\n")
        assert m().guardar_ticket(raiz, "s1", m().NINGUNO) is True
        assert archivo_de(raiz, "s1").read_bytes() == b"\n"
        assert (m().ticket_guardado(raiz, "s1"), m().ticket_propio(raiz, "s1")) == (None, m().NINGUNO)
        assert m().ticket_activo(raiz, "s1") is None, "no vuelve a la marca de la instancia"
        assert m().ticket_activo(raiz, "s2") == "tickets/T-8-otro", "una sesión sin archivo sigue la marca, como antes"
        assert m().guardados(raiz) == [], "ninguno no es un ticket guardado"
        for contenido in (b"", b"  \n"):
            archivo_de(raiz, "s1").write_bytes(contenido)
            assert (m().ticket_guardado(raiz, "s1"), m().ticket_propio(raiz, "s1"), m().ticket_activo(raiz, "s1")) == (
                None, m().NINGUNO, None), contenido
        m().guardar_ticket(raiz, "s1", "tickets/T-7-algo")
        assert (m().ticket_propio(raiz, "s1"), m().ticket_activo(raiz, "s1")) == ("tickets/T-7-algo", "tickets/T-7-algo")
        assert m().ticket_propio(raiz, "s2") is None and m().ticket_propio(raiz, "../s1") is None


def test_el_vigente_es_el_activo_solo_si_nombra_una_carpeta_de_tickets_con_su_claude_md():
    with Instancia() as raiz:
        for relativa in ("tickets/T-7-algo", "tickets/archivo/T-5-viejo"):
            (raiz / relativa).mkdir(parents=True)
            (raiz / relativa / "CLAUDE.md").write_bytes(b"# T\n")
        (raiz / "otros" / "T-7-algo").mkdir(parents=True)
        (raiz / "otros" / "T-7-algo" / "CLAUDE.md").write_bytes(b"# T\n")
        assert m().documento_del_ticket(raiz, "tickets/T-7-algo") == os.path.join(raiz, "tickets", "T-7-algo", "CLAUDE.md")
        assert m().documento_del_ticket(str(raiz), "tickets/archivo/T-5-viejo") == os.path.join(raiz, "tickets", "archivo", "T-5-viejo", "CLAUDE.md")
        for malo in ("", "tickets", "tickets/", "tickets/T-9-no", "../tickets/T-7-algo", "tickets/../tickets/T-7-algo", "tickets/./T-7-algo",
                     "tickets\\T-7-algo", "C:/tickets/T-7-algo", "\ufefftickets/T-7-algo", "tickets/T-7-algo\nx", "otros/T-7-algo",
                     "tickets/T-7-algo/CLAUDE.md", "/tickets/T-7-algo"):
            assert m().documento_del_ticket(raiz, malo) is None, malo
        marcar_la_instancia(raiz, "tickets/T-7-algo\n")
        assert (m().ticket_vigente(raiz, None), m().ticket_vigente(raiz, "s2")) == ("tickets/T-7-algo", "tickets/T-7-algo")
        m().guardar_ticket(raiz, "s1", "tickets/archivo/T-5-viejo")
        assert m().ticket_vigente(raiz, "s1") == "tickets/archivo/T-5-viejo"
        for guardado in ("tickets/T-9-no", "../../etc", "\ufefftickets/T-7-algo", m().NINGUNO):
            m().guardar_ticket(raiz, "s1", guardado)
            assert m().ticket_vigente(raiz, "s1") is None, "lo guardado que no vale no vuelve a la marca: %r" % guardado
        marcar_la_instancia(raiz, "../../etc\n")
        assert (m().ticket_vigente(raiz, None), m().ticket_vigente(raiz, "s2")) == (None, None)


def test_la_carpeta_de_un_ticket_es_la_primera_bajo_tickets_si_es_un_ticket_que_vale():
    with Instancia() as raiz:
        for relativa in ("tickets/T-7-algo/sub/mas", "tickets/archivo/T-5-viejo", "tickets/_plantilla", "tickets/T-9-sin-indice"):
            (raiz / relativa).mkdir(parents=True)
        for relativa in ("tickets/T-7-algo", "tickets/archivo/T-5-viejo", "tickets/_plantilla"):
            (raiz / relativa / "CLAUDE.md").write_bytes(b"# T\n")
        (raiz / "afuera").mkdir()
        for cwd in ("tickets/T-7-algo", "tickets/T-7-algo/sub", "tickets/T-7-algo/sub/mas"):
            assert m().ticket_de_la_carpeta(raiz, str(raiz / cwd)) == "tickets/T-7-algo", cwd
            assert m().ticket_de_la_carpeta(str(raiz), (raiz / cwd).as_posix()) == "tickets/T-7-algo", cwd
        if os.name == "nt":
            assert m().ticket_de_la_carpeta(raiz, str(raiz / "TICKETS" / "t-7-ALGO" / "sub")) == "tickets/T-7-algo", "el nombre del disco"
        for cwd in ("tickets/archivo/T-5-viejo", "tickets/archivo", "tickets/_plantilla", "tickets/T-9-sin-indice", "tickets", "", "afuera",
                    "tickets/T-7-algo/../../afuera"):
            assert m().ticket_de_la_carpeta(raiz, str(raiz / cwd)) is None, cwd
        assert m().ticket_de_la_carpeta(raiz, None) is None and m().ticket_de_la_carpeta(raiz, "") is None
        assert m().ticket_de_la_carpeta(raiz / "tickets", str(raiz / "tickets" / "T-7-algo")) is None, "otra raíz"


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


def envejecer(raiz, sesion, segundos):
    momento = time.time() - segundos
    os.utime(m().carpeta(raiz, sesion), (momento, momento))


def test_vivas_son_las_sesiones_con_ticket_tocadas_dentro_de_la_vida_y_tocar_o_guardar_las_revive():
    with Instancia() as raiz:
        assert m().vivas(raiz) == [], "sin la carpeta de las sesiones"
        m().guardar_ticket(raiz, "s1", "tickets/T-7-algo")
        m().guardar_ticket(raiz, "s2", "tickets/T-8-otro")
        m().guardar_ticket(raiz, "s3", m().NINGUNO)
        m().guardar_ticket(raiz, "s4", "tickets/T-9-viejo")
        m().guardar_ticket(raiz, "s5", "tickets/T-5-cinco")
        envejecer(raiz, "s2", m().VIDA - 60)
        envejecer(raiz, "s4", m().VIDA + 60)
        envejecer(raiz, "s5", m().VIDA + 60)
        assert m().vivas(raiz) == [("s1", "tickets/T-7-algo"), ("s2", "tickets/T-8-otro")], "s3 no tiene ticket; s4 y s5 pasaron la vida"
        m().tocar(raiz, "s4")
        m().guardar_ticket(raiz, "s5", "tickets/T-6-seis")
        assert m().vivas(str(raiz)) == [("s1", "tickets/T-7-algo"), ("s2", "tickets/T-8-otro"), ("s4", "tickets/T-9-viejo"),
                                        ("s5", "tickets/T-6-seis")], "tocarla o guardarle un ticket la revive"
        antes = archivos(raiz)
        for sesion in ("s9", "", None, 7, "../afuera", "con espacio"):
            m().tocar(raiz, sesion)
        assert archivos(raiz) == antes and sorted(os.listdir(raiz / ".claude" / "estado" / "sesiones")) == ["s1", "s2", "s3", "s4", "s5"], \
            "tocar una sesión sin carpeta o con un id inválido no crea nada"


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
