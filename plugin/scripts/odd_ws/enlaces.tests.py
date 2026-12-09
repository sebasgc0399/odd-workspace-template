import importlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.dont_write_bytecode = True


def m():
    return importlib.import_module("odd_ws.enlaces")


class Carpeta:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="enlaces-ñ-"))
        return self.base

    def __exit__(self, *_):
        shutil.rmtree(self.base)


def absoluta(ruta):
    return Path(os.path.abspath(ruta)).as_posix()


def test_un_enlace_a_md_sin_angulares_es_el_mismo_para_las_dos_reglas():
    muestras = ("[a](b.md)", "[a](b.md#x)", "[a](../c/d.md)", "[a](b.txt)", "[a](b.md.txt)", "[a](carpeta/)", "[a](#solo-ancla)",
                "[a](https://x.org/b.md)", "[a](b.md \"titulo\")", "![img](i.png)", "[a](C:/x/y.md)", "[](vacio.md)", "[a](ñ.md#sección)")
    for muestra in muestras:
        md = m().LINK_MD_RE.search(muestra)
        general = m().ENLACE_RE.search(muestra)
        crudo = general and (general.group(3) or "")
        destino, _, ancla = (crudo or "").partition("#")
        a_md = general is not None and destino.endswith(".md")
        assert (md is not None) == a_md, muestra
        if md:
            assert (md.group(1), md.group(2)) == (destino, "#" + ancla if ancla else None), muestra


def test_enlaces_resuelve_contra_la_carpeta_y_dice_el_tipo_o_que_falta():
    with Carpeta() as base:
        (base / "notas").mkdir()
        (base / "notas" / "guía.md").write_bytes(b"x")
        (base / "con espacios").mkdir()
        texto = ("[Guía](notas/guía.md#uso) [notas](notas/) [espacios](<con espacios>) [falta](nada.txt)\n"
                 "[web](https://x.org/a#b) [arriba](#titulo) [partido\n en dos](notas)\n")
        hallados = list(m().enlaces(texto, base))
        assert hallados == [
            ("Guía", "notas/guía.md", absoluta(base / "notas" / "guía.md"), "archivo"),
            ("notas", "notas/", absoluta(base / "notas"), "carpeta"),
            ("espacios", "con espacios", absoluta(base / "con espacios"), "carpeta"),
            ("falta", "nada.txt", absoluta(base / "nada.txt"), None),
            ("web", "https://x.org/a#b", None, None),
            ("partido en dos", "notas", absoluta(base / "notas"), "carpeta"),
        ], hallados


def test_existe_y_resolver_no_rompen_con_una_ruta_imposible():
    imposible = Path("a\0b")
    assert m().existe(imposible) is False
    assert isinstance(m().resolver(imposible), Path)
    hallados = list(m().enlaces("[x](a\0b.md)", Path(".")))
    assert [(e.texto, e.tipo) for e in hallados] == [("x", None)], hallados


def test_una_ruta_de_la_maquina_es_unidad_raiz_unc_o_casa_y_lo_relativo_es_portable():
    de_la_maquina = ("C:\\Users\\yo\\d.md", "C:/Users/yo/d.md", "c:/x", "C:x.md", "/home/yo/x.md", "/", "\\x\\y.md",
                     "\\\\servidor\\recurso\\x.md", "//servidor/recurso/x.md", "~/x.md", "~", "~\\x.md", "~/")
    portables = ("notas/x.md", "./x.md", "../x.md", "x.md", "carpeta/", "ñ/con espacios.md", "a~b.md", "x/C:/y.md",
                 "https://x.org/a.md", "mailto:yo@x.org", "file:///C:/x.md", "", "~notas.md", "~x/y.md", "~~/x.md", "~.md")
    for destino in de_la_maquina:
        assert m().es_ruta_de_la_maquina(destino) is True, destino
    for destino in portables:
        assert m().es_ruta_de_la_maquina(destino) is False, destino


def test_revisar_marca_los_rotos_y_las_rutas_de_la_maquina_y_salta_los_esquemas():
    with Carpeta() as base:
        (base / "notas").mkdir()
        (base / "notas" / "guía.md").write_bytes(b"x")
        texto = ("[Guía](notas/guía.md#uso) [notas](notas/) [falta](nada.md#x) [web](https://x.org/a) [arriba](#titulo)\n"
                 "[unidad](C:/Users/yo/d.md) [casa](<~/con espacios.md>) [unc](\\\\servidor\\recurso\\x.md) [](vacio.md)\n")
        revisados = list(m().revisar(texto, base))
        assert revisados == [
            ("Guía", "notas/guía.md", None),
            ("notas", "notas/", None),
            ("falta", "nada.md", "no existe"),
            ("unidad", "C:/Users/yo/d.md", "ruta de la máquina"),
            ("casa", "~/con espacios.md", "ruta de la máquina"),
            ("unc", "\\\\servidor\\recurso\\x.md", "ruta de la máquina"),
            ("", "vacio.md", "no existe"),
        ], revisados
        assert (m().NO_EXISTE, m().DE_LA_MAQUINA) == ("no existe", "ruta de la máquina")


def test_revisar_resuelve_contra_la_carpeta_un_destino_con_virgulilla_sin_barra():
    with Carpeta() as base:
        (base / "~notas.md").write_bytes(b"x")
        revisados = list(m().revisar("[nota](~notas.md) [falta](~falta.md) [casa](~/x.md) [sola](~)\n", base))
        assert revisados == [
            ("nota", "~notas.md", None),
            ("falta", "~falta.md", "no existe"),
            ("casa", "~/x.md", "ruta de la máquina"),
            ("sola", "~", "ruta de la máquina"),
        ], revisados


def test_enlaces_sigue_resolviendo_las_rutas_de_la_maquina_como_antes():
    with Carpeta() as base:
        (base / "real.md").write_bytes(b"x")
        absoluta_real = (base / "real.md").as_posix()
        texto = "[abs](<%s>) [casa](~/x.md) [unidad](C:x.md)\n" % absoluta_real
        hallados = list(m().enlaces(texto, base))
        assert hallados[0] == ("abs", absoluta_real, absoluta(base / "real.md"), "archivo"), hallados
        assert hallados[1] == ("casa", "~/x.md", absoluta(base / "~/x.md"), None), hallados
        assert [(e.texto, e.destino) for e in hallados] == [("abs", absoluta_real), ("casa", "~/x.md"), ("unidad", "C:x.md")], hallados


def test_reescribir_cambia_solo_los_enlaces_relativos_que_pasan_por_la_carpeta_movida():
    with Carpeta() as base:
        tickets = base / "tickets"
        vieja = tickets / "12-viejo"
        texto = ("[t](../12-viejo/CLAUDE.md#objetivo) [n](<../12-viejo/notas/guía con espacio.md>) [c](../12-viejo/) [d](../12-viejo)\r\n"
                 "[parecido](../120-viejo/CLAUDE.md) [web](https://x.org/12-viejo/a.md) [unidad](C:/tickets/12-viejo/a.md) "
                 "[ancla](#12-viejo) [propio](notas/12-viejo.md) [vuelta](../13-otro/../12-viejo/a.md)\n")
        nuevo, cuantos = m().reescribir(texto, tickets / "13-otro", vieja, "12-nuevo")
        assert cuantos == 5, (cuantos, nuevo)
        assert nuevo == ("[t](../12-nuevo/CLAUDE.md#objetivo) [n](<../12-nuevo/notas/guía con espacio.md>) [c](../12-nuevo/) [d](../12-nuevo)\r\n"
                         "[parecido](../120-viejo/CLAUDE.md) [web](https://x.org/12-viejo/a.md) [unidad](C:/tickets/12-viejo/a.md) "
                         "[ancla](#12-viejo) [propio](notas/12-viejo.md) [vuelta](../13-otro/../12-nuevo/a.md)\n"), nuevo
        hondo, cuantos = m().reescribir("[T-12](../../12-viejo/CLAUDE.md)\n", tickets / "archivo" / "14-a", vieja, "12-nuevo")
        assert (hondo, cuantos) == ("[T-12](../../12-nuevo/CLAUDE.md)\n", 1), (hondo, cuantos)
        assert m().reescribir("sin enlaces [x](../12-viejo-2/a.md)\n", tickets / "13-otro", vieja, "12-nuevo") == (
            "sin enlaces [x](../12-viejo-2/a.md)\n", 0)
        propio, cuantos = m().reescribir("[yo](../12-viejo/notas.md) [aqui](notas.md)\n", tickets / "12-nuevo", vieja, "12-nuevo")
        assert (propio, cuantos) == ("[yo](../12-nuevo/notas.md) [aqui](notas.md)\n", 1), (propio, cuantos)
        mayusculas, cuantos = m().reescribir("[m](../12-VIEJO/a.md)\n", tickets / "13-otro", vieja, "12-nuevo")
        if os.name == "nt":
            assert (mayusculas, cuantos) == ("[m](../12-nuevo/a.md)\n", 1), (mayusculas, cuantos)
        else:
            assert (mayusculas, cuantos) == ("[m](../12-VIEJO/a.md)\n", 0), (mayusculas, cuantos)


def test_reescribir_no_cuenta_un_enlace_que_ya_nombra_la_carpeta_nueva():
    with Carpeta() as base:
        tickets = base / "tickets"
        texto = "[ya](../12-mi-ticket/a.md) [y](..\\12-mi-ticket)\n"
        assert m().reescribir(texto, tickets / "13-otro", tickets / "12-Mi-Ticket", "12-mi-ticket") == (texto, 0)
        assert m().reescribir(texto, tickets / "13-otro", tickets / "12-mi-ticket", "12-mi-ticket") == (texto, 0)


def test_reescribir_toma_la_barra_invertida_como_separador_y_conserva_las_que_escribio_el_usuario():
    with Carpeta() as base:
        tickets = base / "tickets"
        texto = ("[a](..\\12-viejo/CLAUDE.md) [b](..\\12-viejo) [c](<..\\12-viejo\\notas\\guía con espacio.md>) "
                 "[d](..\\12-viejo\\notas\\a.md#x) [e](..\\120-viejo\\a.md) [unc](\\\\servidor\\12-viejo\\a.md)\n")
        nuevo, cuantos = m().reescribir(texto, tickets / "13-otro", tickets / "12-viejo", "12-nuevo")
        assert (nuevo, cuantos) == (
            "[a](..\\12-nuevo/CLAUDE.md) [b](..\\12-nuevo) [c](<..\\12-nuevo\\notas\\guía con espacio.md>) "
            "[d](..\\12-nuevo\\notas\\a.md#x) [e](..\\120-viejo\\a.md) [unc](\\\\servidor\\12-viejo\\a.md)\n", 4), (nuevo, cuantos)


def test_reescribir_deja_como_estan_las_rutas_de_la_maquina_aunque_su_resto_coincida_con_la_carpeta_movida():
    with Carpeta() as base:
        tickets = base / "tickets"
        vieja = tickets / "12-viejo"
        texto = "[raiz](/12-viejo/CLAUDE.md) [barra](\\12-viejo\\a.md) [casa](~/12-viejo/a.md) [relativo](12-viejo/CLAUDE.md)\n"
        nuevo, cuantos = m().reescribir(texto, tickets, vieja, "12-nuevo")
        assert (nuevo, cuantos) == (
            "[raiz](/12-viejo/CLAUDE.md) [barra](\\12-viejo\\a.md) [casa](~/12-viejo/a.md) [relativo](12-nuevo/CLAUDE.md)\n", 1), (nuevo, cuantos)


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
