import importlib
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

LOCAL = "workspace.local.json"


SOBRANTES = []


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


def m():
    return importlib.import_module("odd_ws.raiz_del_plugin")


class Cache:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="odd-raiz-del-plugin-"))
        self.raiz = self.base / "instancia"
        self.raiz.mkdir()
        return self

    def version(self, nombre, con_reglas=True, mercado="odd-ws", cache="cache"):
        carpeta = self.base / cache / mercado / "odd-ws" / nombre
        (carpeta / "scripts").mkdir(parents=True, exist_ok=True)
        if con_reglas:
            (carpeta / "scripts" / "reglas.py").write_text("", encoding="utf-8")
        return carpeta

    def anotar(self, datos):
        (self.raiz / LOCAL).write_text(json.dumps(datos), encoding="utf-8")

    def leido(self):
        return json.loads((self.raiz / LOCAL).read_text(encoding="utf-8"))

    def bytes(self):
        return (self.raiz / LOCAL).read_bytes()

    def __exit__(self, *_):
        _borrar(self.base)


REPOS = {"mi-proyecto": {"path": "C:/repos/mi-proyecto"}}


def test_una_version_vieja_del_mismo_plugin_pasa_a_la_vigente_y_conserva_las_otras_claves():
    with Cache() as c:
        vieja, vigente = c.version("0.13.1"), c.version("0.13.2")
        c.anotar({"repos": REPOS, "plugin_root": str(vieja)})
        aviso = m().seguir_al_vigente(c.raiz, vigente)
        assert aviso == "odd-ws pasó de la versión 0.13.1 a la 0.13.2.", aviso
        assert c.leido() == {"repos": REPOS, "plugin_root": str(vigente)}, c.leido()
        assert m().seguir_al_vigente(c.raiz, vigente) is None, "una segunda sesión ya no cambia nada"


def test_si_la_escritura_se_corta_queda_el_local_de_antes_entero_y_la_sesion_siguiente_lo_termina():
    from odd_ws import archivos
    with Cache() as c:
        vieja, vigente = c.version("0.13.1"), c.version("0.13.2")
        c.anotar({"repos": REPOS, "plugin_root": str(vieja)})
        antes, abrir = c.bytes(), open

        class Lleno:
            def __init__(self, archivo):
                self.archivo = archivo

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.archivo.close()

            def write(self, contenido):
                self.archivo.write(contenido[:10])
                raise OSError(28, "No space left on device")

        def en_el_lugar(ruta, contenido):
            with Lleno(abrir(ruta, "wb")) as archivo:
                archivo.write(contenido)

        archivos.open, original = (lambda ruta, modo: Lleno(abrir(ruta, modo))), Path.write_bytes
        Path.write_bytes = en_el_lugar
        try:
            assert m().seguir_al_vigente(c.raiz, vigente) is None
        finally:
            Path.write_bytes = original
            del archivos.open
        assert c.bytes() == antes and [p.name for p in c.raiz.iterdir()] == [LOCAL], "ni cortado ni con restos: %r" % c.bytes()
        assert m().seguir_al_vigente(c.raiz, vigente) and c.leido() == {"repos": REPOS, "plugin_root": str(vigente)}


def test_una_sesion_con_el_plugin_mas_viejo_no_baja_la_version_anotada():
    for vieja, nueva in (("0.56.0", "0.57.0"), ("0.9.1", "0.10.0"), ("0.13.2-rc.1", "0.13.2")):
        with Cache() as c:
            sesion, anotada = c.version(vieja), c.version(nueva)
            c.anotar({"plugin_root": str(anotada)})
            antes = c.bytes()
            assert m().seguir_al_vigente(c.raiz, sesion) is None and c.bytes() == antes, (vieja, nueva, c.leido())
            shutil.rmtree(anotada)
            assert m().seguir_al_vigente(c.raiz, sesion), "si la nueva ya no está, sirve la de la sesión: %s" % nueva
            assert c.leido() == {"plugin_root": str(sesion)}, c.leido()


def test_una_version_borrada_o_a_medio_barrer_del_mismo_plugin_tambien_pasa_a_la_vigente():
    for vieja_con_reglas in (None, False):
        with Cache() as c:
            vigente = c.version("0.13.2")
            vieja = c.version("0.12.1", con_reglas=False) if vieja_con_reglas is False else vigente.parent / "0.12.1"
            c.anotar({"plugin_root": str(vieja)})
            aviso = m().seguir_al_vigente(c.raiz, vigente)
            assert aviso and "0.12.1" in aviso and "0.13.2" in aviso, (vieja_con_reglas, aviso)
            assert c.leido() == {"plugin_root": str(vigente)}, c.leido()


def test_instalada_da_el_nombre_y_la_version_de_las_dos_carpetas_de_odd_ws_en_el_cache_y_de_ninguna_otra():
    cache = Path(tempfile.gettempdir()) / "cualquiera" / "cache"
    for ruta, esperado in ((cache / "odd-ws" / "odd-ws" / "0.77.0", ("odd-ws", "0.77.0")),
                           (cache / "odd-workspace-template" / "odd-ws" / "0.76.0", ("odd-workspace-template", "0.76.0")),
                           (cache / "otro" / "odd-ws" / "0.77.0", None), (cache / "odd-ws" / "otro" / "0.77.0", None),
                           (cache / "odd-ws" / "odd-ws" / "latest", None), (cache.parent / "odd-ws" / "odd-ws" / "0.77.0", None),
                           (Path(cache.anchor) / "0.77.0", None)):
        assert m().instalada(ruta) == esperado, ruta


def test_el_primer_nombre_es_el_del_manifiesto():
    manifiesto = json.loads((AQUI.parents[2] / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert manifiesto["name"] == m().MARKETPLACES[0] and [p["name"] for p in manifiesto["plugins"]] == [m().PLUGIN], manifiesto


def test_la_ruta_anotada_pasa_del_nombre_viejo_al_nuevo_solo_si_la_version_sube():
    with Cache() as c:
        vieja = c.version("0.76.0", mercado="odd-workspace-template")
        for nueva in ("0.75.0", "0.76.0"):
            c.anotar({"plugin_root": str(vieja)})
            antes = c.bytes()
            assert m().seguir_al_vigente(c.raiz, c.version(nueva)) is None and c.bytes() == antes, nueva
        vigente = c.version("0.77.0")
        assert m().seguir_al_vigente(c.raiz, vigente) == "odd-ws pasó de la versión 0.76.0 a la 0.77.0."
        assert c.leido() == {"plugin_root": str(vigente)}, c.leido()
        assert m().seguir_al_vigente(c.raiz, vieja) is None, "otra sesión con el nombre viejo no la baja"
        for ajena in (c.version("0.76.0", mercado="otro"), c.version("0.76.0", mercado="odd-workspace-template", cache="otro-cli/cache")):
            c.anotar({"plugin_root": str(ajena)})
            assert m().seguir_al_vigente(c.raiz, vigente) is None, ajena
        c.anotar({"plugin_root": str(vieja)})
        assert m().seguir_al_vigente(c.raiz, c.version("0.78.0", mercado="otro")) is None, "ni pasa a un marketplace ajeno"


def test_un_numero_de_version_con_sufijo_cuenta_como_version():
    with Cache() as c:
        vieja, vigente = c.version("0.13.2-rc.1"), c.version("0.13.2")
        c.anotar({"plugin_root": str(vieja)})
        assert m().seguir_al_vigente(c.raiz, vigente), c.leido()
        assert c.leido() == {"plugin_root": str(vigente)}, c.leido()


def test_fuera_de_la_regla_no_toca_el_archivo():
    with Cache() as c:
        vieja, vigente = c.version("0.13.1"), c.version("0.13.2")
        clon = c.base / "clon" / "plugin"
        (clon / "scripts").mkdir(parents=True)
        (clon / "scripts" / "reglas.py").write_text("", encoding="utf-8")
        otro_cache = c.base / "otro-cache" / "odd-ws" / "0.13.1"
        (otro_cache / "scripts").mkdir(parents=True)
        (otro_cache / "scripts" / "reglas.py").write_text("", encoding="utf-8")
        casos = (
            ("ya es la vigente", {"plugin_root": str(vigente)}, vigente),
            ("sin anotar", {"repos": REPOS}, vigente),
            ("vacío", {"plugin_root": ""}, vigente),
            ("no es texto", {"plugin_root": 7}, vigente),
            ("anotado a mano en un clon", {"plugin_root": str(clon)}, vigente),
            ("de otro caché", {"plugin_root": str(otro_cache)}, vigente),
            ("la sesión corre desde un clon", {"plugin_root": str(vieja)}, clon),
            ("la vigente no tiene reglas.py", {"plugin_root": str(vieja)}, c.version("0.13.3", con_reglas=False)),
        )
        for nombre, datos, plugin in casos:
            c.anotar(datos)
            antes = c.bytes()
            assert m().seguir_al_vigente(c.raiz, plugin) is None, nombre
            assert c.bytes() == antes, nombre
        for nombre, crudo in (("no es JSON", b"{roto"), ("no es un objeto", b"[1, 2]")):
            (c.raiz / LOCAL).write_bytes(crudo)
            assert m().seguir_al_vigente(c.raiz, vigente) is None, nombre
            assert c.bytes() == crudo, nombre
        (c.raiz / LOCAL).unlink()
        assert m().seguir_al_vigente(c.raiz, vigente) is None, "sin workspace.local.json"
        assert not (c.raiz / LOCAL).exists(), "no lo crea"


def test_con_la_copia_de_emergencia_no_toca_nada():
    with Cache() as c:
        vieja, vigente = c.version("0.13.1"), c.version("0.13.2")
        emergencia = c.raiz / ".claude" / "plugin" / "scripts"
        emergencia.mkdir(parents=True)
        (emergencia / "reglas.py").write_text("", encoding="utf-8")
        c.anotar({"plugin_root": str(vieja)})
        antes = c.bytes()
        assert m().seguir_al_vigente(c.raiz, vigente) is None
        assert c.bytes() == antes
        (emergencia / "reglas.py").unlink()
        assert m().seguir_al_vigente(c.raiz, vigente), "control positivo: sin la copia, sí"


def test_la_vigente_por_defecto_es_la_carpeta_del_plugin_que_corre():
    assert m().vigente() == AQUI.parent.parent, m().vigente()
    assert (m().vigente() / "scripts" / "reglas.py").is_file()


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
