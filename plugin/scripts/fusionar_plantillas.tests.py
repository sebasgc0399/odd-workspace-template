import sys

sys.dont_write_bytecode = True

import difflib
import importlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI / "fusionar_plantillas.py"
sys.path.insert(0, str(AQUI))

NOMBRE = "Mi proyecto"
INDICE_01 = "# {{nombre}} — guía\n\nTickets en `{{tickets}}/`.\n\n## Reglas\n\n- uno\n- dos\n\n## Notas\n\nUna nota.\n\n## Fin\n\nCierre.\n"
INDICE_02 = INDICE_01.replace("- dos\n", "- dos, de **{{nombre}}**\n").replace("Cierre.\n", "Cierre nuevo.\n")
PRE_01 = "#!/bin/sh\nset -e\necho uno\necho medio\necho fin\nexit 0\n"
PRE_02 = PRE_01.replace("set -e\n", "set -eu\n")
TICKET = "# ticket\n\n## Specs\n"
PRUEBA = "print('prueba')\n"
POR_VERSION = {"0.1.0": {"CLAUDE.md": INDICE_01, "ticket.md": TICKET, "pre-commit": PRE_01, "reglas/verificar.tests.py": PRUEBA},
               "0.2.0": {"CLAUDE.md": INDICE_02, "ticket.md": TICKET, "pre-commit": PRE_02, "reglas/verificar.tests.py": PRUEBA}}


def m():
    return importlib.import_module("odd_ws.plantillas_instancia")


def _quitar(func, ruta, _exc):
    os.chmod(ruta, stat.S_IWRITE)
    func(ruta)


def escribir(base, relativa, contenido):
    ruta = base / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido.encode("utf-8") if isinstance(contenido, str) else contenido)
    return ruta


def renderizada(texto, nombre=NOMBRE):
    return texto.replace("{{tickets}}", "tickets").replace("{{nombre}}", nombre)


class Escenario:
    def __init__(self, anotada="0.1.0", copias=None, nuevas=None):
        self.anotada, self.copias, self.nuevas = anotada, copias or {}, nuevas or {}

    def __enter__(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="fusionar-")))
        for nombre in ("gitconfig-global", "gitconfig-sistema"):
            (self.base / nombre).write_text("", encoding="utf-8")
        self.env = {clave: valor for clave, valor in os.environ.items() if not clave.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=str(self.base / "gitconfig-global"), GIT_CONFIG_SYSTEM=str(self.base / "gitconfig-sistema"),
                        GIT_CONFIG_NOSYSTEM="1")
        self.plugin = self.base / "plugin"
        escribir(self.plugin, ".claude-plugin/plugin.json", json.dumps({"name": "odd-ws", "version": "0.2.0"}))
        tabla = {}
        for version, textos in (POR_VERSION | {"0.2.0": {**POR_VERSION["0.2.0"], **self.nuevas}}).items():
            for plantilla, texto in textos.items():
                forma = m().texto_de_la_huella(plantilla, texto.encode("utf-8"))
                huella = m().huella(forma)
                tabla.setdefault(plantilla, {})[version] = huella
                escribir(self.plugin, "plantillas/historial/" + huella[len("sha256:"):], forma)
                if version == "0.2.0":
                    escribir(self.plugin, "plantillas/" + plantilla, texto)
        escribir(self.plugin, "plantillas/huellas.json", json.dumps(tabla))
        self.raiz = self.base / "instancia"
        config = {"schema_version": 1, "layers": {"sql": {"extensions": [".sql"]}}}
        if self.anotada is not None:
            config["plantillas"] = self.anotada
        escribir(self.raiz, "workspace.config.json", json.dumps(config))
        copias = {"CLAUDE.md": renderizada(INDICE_01), "tickets/_plantilla/CLAUDE.md": TICKET, ".githooks/pre-commit": PRE_01,
                  ".claude/reglas/verificar_sql.tests.py": PRUEBA}
        for ruta, contenido in {**copias, **self.copias}.items():
            escribir(self.raiz, ruta, contenido)
        return self

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_quitar)
        else:
            shutil.rmtree(self.base, onerror=_quitar)

    def correr(self, *args):
        resultado = subprocess.run([sys.executable, str(SCRIPT), *args, "--raiz", str(self.raiz), "--plugin", str(self.plugin)],
                                   cwd=self.base, env=self.env, capture_output=True)
        return (resultado.returncode, resultado.stdout.decode("utf-8").replace("\r\n", "\n"),
                resultado.stderr.decode("utf-8").replace("\r\n", "\n"))

    def leer(self, ruta):
        return (self.raiz / ruta).read_bytes()


def test_diff_muestra_lo_que_cambio_la_plantilla_desde_la_version_de_la_copia_con_el_nombre_de_la_copia_y_no_escribe():
    editada = renderizada(INDICE_01).replace("Tickets en `tickets/`.", "Tickets en `tickets/`, y los míos.")
    with Escenario(copias={"CLAUDE.md": editada}) as e:
        codigo, salida, error = e.correr("--diff", "CLAUDE.md")
        assert codigo == 0 and error == "", (codigo, salida, error)
        assert salida == ("--- CLAUDE.md en la 0.1.0\n"
                          "+++ CLAUDE.md en la 0.2.0\n"
                          "@@ -5,7 +5,7 @@\n"
                          " ## Reglas\n"
                          " \n"
                          " - uno\n"
                          "-- dos\n"
                          "+- dos, de **Mi proyecto**\n"
                          " \n"
                          " ## Notas\n"
                          " \n"
                          "@@ -13,4 +13,4 @@\n"
                          " \n"
                          " ## Fin\n"
                          " \n"
                          "-Cierre.\n"
                          "+Cierre nuevo.\n"), salida
        assert e.leer("CLAUDE.md") == editada.encode("utf-8"), "--diff es de solo lectura"
    with Escenario(anotada=None) as e:
        codigo, salida, error = e.correr("--diff", ".githooks/pre-commit")
        assert codigo == 0 and salida.splitlines()[:2] == ["--- .githooks/pre-commit en la 0.1.0", "+++ .githooks/pre-commit en la 0.2.0"], salida
        assert "-set -e\n+set -eu\n" in salida, "una copia sin tocar parte de su propia versión"
        codigo, salida, error = e.correr("--diff", "./tickets/_plantilla/CLAUDE.md")
        assert (codigo, salida) == (0, "tickets/_plantilla/CLAUDE.md ya está al día con la plantilla de la 0.2.0, la del plugin: "
                                       "no hay nada que fusionar\n"), (codigo, salida, error)


def test_fusionar_sin_conflictos_muestra_el_texto_fusionado_y_sin_escribir_no_toca_la_copia():
    editada = renderizada(INDICE_01).replace("Tickets en `tickets/`.", "Tickets en `tickets/`, y los míos.")
    with Escenario(copias={"CLAUDE.md": editada}) as e:
        codigo, salida, error = e.correr("--fusionar", "CLAUDE.md")
        assert codigo == 0 and error == "", (codigo, salida, error)
        assert salida == renderizada(INDICE_02).replace("Tickets en `tickets/`.", "Tickets en `tickets/`, y los míos."), salida
        assert e.leer("CLAUDE.md") == editada.encode("utf-8")


def test_fusionar_con_escribir_reemplaza_la_copia_entera_y_conserva_su_modo():
    editada = PRE_01.replace("echo fin\n", "echo fin propio\n")
    with Escenario() as e:
        ruta = escribir(e.raiz, ".githooks/pre-commit", b"\xef\xbb\xbf" + editada.replace("\n", "\r\n").encode("utf-8"))
        if os.name != "nt":
            os.chmod(ruta, 0o755)
        codigo, salida, error = e.correr("--fusionar", ".githooks/pre-commit", "--escribir")
        assert codigo == 0 and error == "", (codigo, salida, error)
        assert salida == (".githooks/pre-commit: fusionada con la plantilla de la 0.2.0. Revisa el cambio con git diff, "
                          "commitéala y corre /odd-ws:doctor --arreglar plantillas.\n"), salida
        assert e.leer(".githooks/pre-commit") == PRE_02.replace("echo fin\n", "echo fin propio\n").encode("utf-8")
        assert sorted(p.name for p in ruta.parent.iterdir()) == ["pre-commit"], "sin temporales"
        if os.name != "nt":
            assert os.stat(ruta).st_mode & 0o777 == 0o755
        codigo, salida, error = e.correr("--fusionar", ".githooks/pre-commit", "--escribir")
        assert (codigo, salida) == (0, ".githooks/pre-commit ya tiene los cambios de la plantilla de la 0.2.0: "
                                       "no hay nada que escribir\n"), (codigo, salida, error)


def test_tras_fusionar_la_copia_sale_fusionada_y_el_aviso_de_inicio_ya_no_la_nombra():
    editada = PRE_01.replace("echo fin\n", "echo fin propio\n")
    with Escenario(copias={".githooks/pre-commit": editada}) as e:
        aislado = {clave: e.env[clave] for clave in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")}
        previo = {clave: os.environ.get(clave) for clave in aislado}
        os.environ.update(aislado)
        try:
            antes = m().aviso_de_inicio(e.raiz, e.plugin)
            assert e.correr("--fusionar", ".githooks/pre-commit", "--escribir")[0] == 0
            revision = m().revisar(e.raiz, e.plugin)
            despues = m().aviso_de_inicio(e.raiz, e.plugin)
        finally:
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor
        assert "que no se actualizan solas: CLAUDE.md, .githooks/pre-commit. " in antes, antes
        estados = {revisada.ruta: revisada.estado for revisada in revision.revisadas}
        assert estados == {"CLAUDE.md": "sin tocar", "tickets/_plantilla/CLAUDE.md": "al día", ".githooks/pre-commit": "fusionada",
                           ".claude/reglas/verificar_sql.tests.py": "al día"}, estados
        assert [revisada.ruta for revisada in revision.pendientes] == ["CLAUDE.md"], revision.pendientes
        assert "que no se actualizan solas: CLAUDE.md. " in despues, despues


def bloque(suyo, de_la_plantilla):
    return f"\n<<<<<<< tu copia\n{suyo}=======\n{de_la_plantilla}>>>>>>> plantilla de la 0.2.0\n"


def lo_suyo(editada):
    diferencia = difflib.unified_diff(renderizada(INDICE_01).splitlines(keepends=True), editada.splitlines(keepends=True), "plantilla de la 0.1.0", "tu copia")
    return "\nTus cambios sobre la plantilla de la 0.1.0; lo demás de cada bloque es texto viejo de la plantilla:\n\n" + "".join(linea.rstrip("\n") + "\n" for linea in diferencia)


def test_fusionar_con_conflictos_y_sin_escribir_muestra_los_bloques_y_tus_cambios_sale_con_cuantos_son_y_no_escribe_nada():
    editada = renderizada(INDICE_01).replace("- dos\n", "- dos mío\n").replace("Cierre.\n", "Cierre mío.\n")
    with Escenario(copias={"CLAUDE.md": editada}) as e:
        codigo, salida, error = e.correr("--fusionar", "CLAUDE.md")
        assert codigo == 2 and error == "", (codigo, salida, error)
        assert salida == ("CLAUDE.md: 2 conflictos entre tu copia y la plantilla de la 0.2.0, desde la de la 0.1.0. No se escribió nada. "
                          "Con --escribir se escribe la fusión y, donde chocan, queda tu versión.\n"
                          + bloque("- dos mío\n", "- dos, de **Mi proyecto**\n") + bloque("Cierre mío.\n", "Cierre nuevo.\n") + lo_suyo(editada)), salida
        assert e.leer("CLAUDE.md") == editada.encode("utf-8")
        assert sorted(p.name for p in e.raiz.iterdir()) == [".claude", ".githooks", "CLAUDE.md", "tickets", "workspace.config.json"]


def test_fusionar_con_conflictos_y_escribir_deja_tu_version_donde_chocan_trae_lo_demas_y_muestra_lo_que_quedo_fuera():
    editada = renderizada(INDICE_01).replace("- dos\n", "- dos mío\n")
    with Escenario(copias={"CLAUDE.md": editada}) as e:
        for vez in ("la primera", "otra vez"):
            codigo, salida, error = e.correr("--fusionar", "CLAUDE.md", "--escribir")
            assert codigo == 1 and error == "", (vez, codigo, salida, error)
            assert salida == ("CLAUDE.md: fusionada con la plantilla de la 0.2.0. Donde chocan (1 conflicto) quedó tu versión, y lo de la "
                              "plantilla quedó fuera: es lo que va después de ======= en cada bloque. Pasa a la copia lo que quieras de ahí, "
                              "revisa el cambio con git diff y commitéala. Cuando no te falte ninguna editada, corre /odd-ws:doctor "
                              "--arreglar plantillas --dejar-editadas.\n" + bloque("- dos mío\n", "- dos, de **Mi proyecto**\n")
                              + lo_suyo(editada if vez == "la primera" else editada.replace("Cierre.\n", "Cierre nuevo.\n"))), (vez, salida)
            assert e.leer("CLAUDE.md") == editada.replace("Cierre.\n", "Cierre nuevo.\n").encode("utf-8"), vez
            assert sorted(p.name for p in e.raiz.iterdir()) == [".claude", ".githooks", "CLAUDE.md", "tickets", "workspace.config.json"]


def test_un_conflicto_en_una_copia_que_es_codigo_no_escribe_nada_y_dice_como_ponerla_al_dia_con_tus_lineas():
    prueba = ".claude/reglas/verificar_sql.tests.py"
    casos = {".githooks/pre-commit": ("pre-commit", PRE_01, PRE_01.replace("set -e\n", "set -e\ncd \"$raiz\"\n"), PRE_02, 'cd "$raiz"\n',
                                      " #!/bin/sh\n set -e\n+cd \"$raiz\"\n echo uno\n echo medio\n echo fin\n", "@@ -1,5 +1,6 @@\n"),
             prueba: ("reglas/verificar.tests.py", PRUEBA, "import json\n" + PRUEBA, "import re\n" + PRUEBA, "import json\n",
                      "+import json\n print('prueba')\n", "@@ -1 +1,2 @@\n")}
    for ruta, (plantilla, vieja, suya, nueva, linea, cambio, donde) in casos.items():
        for argumentos in ((), ("--escribir",)):
            with Escenario(copias={"CLAUDE.md": renderizada(INDICE_02), ".githooks/pre-commit": PRE_02, ruta: suya}, nuevas={plantilla: nueva}) as e:
                codigo, salida, error = e.correr("--fusionar", ruta, *argumentos)
                nueva_del_plugin = e.plugin / "plantillas" / plantilla
                assert codigo == 1 and error == "", (ruta, codigo, salida, error)
                assert salida == (f"{ruta}: 1 conflicto entre tu copia y la plantilla de la 0.2.0, desde la de la 0.1.0. No se escribió nada: es "
                                  f"código, y una fusión a medias puede romperlo. Copia encima la plantilla nueva ({nueva_del_plugin.as_posix()}), "
                                  "vuelve a poner a mano tus cambios, que son los de abajo, y commitéala. Cuando no te falte ninguna editada, corre "
                                  "/odd-ws:doctor --arreglar plantillas --dejar-editadas.\n\n"
                                  f"--- plantilla de la 0.1.0\n+++ tu copia\n{donde}{cambio}"), (ruta, salida)
                assert e.leer(ruta) == suya.encode("utf-8"), (ruta, "una fusión a medias rompe el código")
                assert [r.ruta for r in m().revisar(e.raiz, e.plugin).pendientes] == [ruta]
                escribir(e.raiz, ruta, nueva_del_plugin.read_text(encoding="utf-8") + linea)
                assert m().revisar(e.raiz, e.plugin).pendientes == (), (ruta, "con la salida del mensaje, la copia queda al día")


def test_un_choque_en_codigo_tampoco_deja_entrar_lo_que_no_choca():
    suya = PRE_01.replace("set -e\n", "set -e\ncd \"$raiz\"\n")
    nueva = PRE_02.replace("echo fin\n", "echo fin\necho nuevo\n")
    with Escenario(copias={"CLAUDE.md": renderizada(INDICE_02), ".githooks/pre-commit": suya}, nuevas={"pre-commit": nueva}) as e:
        codigo, salida, error = e.correr("--fusionar", ".githooks/pre-commit", "--escribir")
        assert codigo == 1 and error == "" and "No se escribió nada: es código" in salida, (codigo, salida, error)
        assert e.leer(".githooks/pre-commit") == suya.encode("utf-8"), "entró la mitad que no choca"
        texto = m().fusion_de_3_vias(m().preparar_fusion(e.raiz, e.plugin, m().revisar(e.raiz, e.plugin).pendientes[0], "0.1.0", "0.2.0",
                                                         m().leer_tabla(e.plugin)[0]), "--ours").stdout
        assert b"echo nuevo\n" in texto and b'cd "$raiz"\n' in texto, "control: había algo que no chocaba"


def test_un_conflicto_en_la_plantilla_del_ticket_se_escribe_como_en_el_claude_md():
    ruta, suya = "tickets/_plantilla/CLAUDE.md", TICKET.replace("## Specs", "## Specs mías")
    with Escenario(copias={ruta: suya}, nuevas={"ticket.md": TICKET.replace("# ticket\n", "# ticket nuevo\n").replace("## Specs", "## Specs, S1..Sn")}) as e:
        codigo, salida, _ = e.correr("--fusionar", ruta, "--escribir")
        assert codigo == 1 and "Donde chocan (1 conflicto) quedó tu versión" in salida, (codigo, salida)
        assert e.leer(ruta) == b"# ticket nuevo\n" + suya.split("\n", 1)[1].encode("utf-8"), e.leer(ruta)


def test_una_copia_con_marcadores_de_conflicto_no_cuenta_como_fusionada_y_no_se_fusiona():
    for plantilla_nueva in (INDICE_02, INDICE_01.replace("Una nota.\n", "")):
        pegada = renderizada(plantilla_nueva).replace("- uno\n", "<<<<<<< tu copia\n- uno mío\n=======\n- uno\n>>>>>>> plantilla de la 0.2.0\n")
        with Escenario(copias={"CLAUDE.md": pegada, ".githooks/pre-commit": PRE_02}, nuevas={"CLAUDE.md": plantilla_nueva}) as e:
            assert [r.ruta for r in m().revisar(e.raiz, e.plugin).pendientes] == ["CLAUDE.md"], plantilla_nueva
            codigo, salida, error = e.correr("--fusionar", "CLAUDE.md", "--escribir")
            assert (codigo, salida) == (255, "") and "CLAUDE.md tiene marcadores de conflicto (<<<<<<<)" in error, (codigo, salida, error)
            assert e.leer("CLAUDE.md") == pegada.encode("utf-8")


def test_si_la_plantilla_quita_una_linea_que_tienes_repetida_la_fusion_quita_una_y_deja_la_tuya():
    suya = renderizada(INDICE_01) + "\n## Lo mío\n\n- dos\n"
    for plantilla_nueva in (INDICE_01.replace("- dos\n", ""), INDICE_01.replace("- dos\n", "").replace("- uno\n", "- cero\n- uno\n")):
        with Escenario(copias={"CLAUDE.md": suya, ".githooks/pre-commit": PRE_02}, nuevas={"CLAUDE.md": plantilla_nueva}) as e:
            for vez in ("la primera", "otra vez"):
                codigo, salida, error = e.correr("--fusionar", "CLAUDE.md", "--escribir")
                assert codigo == 0 and error == "", (vez, codigo, salida, error)
                assert e.leer("CLAUDE.md").decode("utf-8") == renderizada(plantilla_nueva) + "\n## Lo mío\n\n- dos\n", (vez, salida)
                assert m().revisar(e.raiz, e.plugin).pendientes == (), vez


def lineas_del_usuario(copia, base):
    return Counter(copia.splitlines()) - Counter(base.splitlines())


def test_fusionar_con_escribir_nunca_pierde_una_linea_del_usuario_ni_deja_marcadores():
    base, sin_dos = renderizada(INDICE_01), INDICE_01.replace("- dos\n", "").replace("Cierre.\n", "Cierre nuevo.\n")
    del_medio = INDICE_01.replace("## Notas\n\nUna nota.\n", "## Notas\n\nOtra nota.\nY una más.\n")
    nuevo, dos = "Cierre nuevo.\n", "- dos, de **Mi proyecto**\n"
    casos = {
        "un cambio encima": (base.replace("- dos\n", "- dos mío\n"), INDICE_02, lambda t: t.replace("Cierre.\n", nuevo),
                             [("- dos mío\n", dos)]),
        "un cambio al lado": (base.replace("- dos\n", "- dos\n- mía\n"), INDICE_02, lambda t: t.replace("Cierre.\n", nuevo),
                              [("- dos\n- mía\n", dos)]),
        "un cambio lejos": (base.replace("Una nota.\n", "Una nota.\n\nMi nota.\n"), INDICE_02,
                            lambda t: t.replace("- dos\n", dos).replace("Cierre.\n", nuevo), []),
        "borraste lo que la plantilla cambió": (base.replace("- dos\n", ""), INDICE_02, lambda t: t.replace("Cierre.\n", nuevo), [("", dos)]),
        "cambiaste lo que la plantilla borró": (base.replace("- dos\n", "- dos mío\n"), sin_dos, lambda t: t.replace("Cierre.\n", nuevo),
                                                [("- dos mío\n", "")]),
        "una sección tuya debajo de lo que cambió": (base.replace("Una nota.\n", "Una nota.\n\n## Lo mío\n\nHablo español.\n"), del_medio,
                                                     lambda t: t.replace("Una nota.\n", "Otra nota.\nY una más.\n"), []),
        "una sección tuya en lugar de lo que cambió": (base.replace("Una nota.\n", "Mi nota.\n\n## Lo mío\n\nHablo español.\n"), del_medio,
                                                       lambda t: t, [("Mi nota.\n\n## Lo mío\n\nHablo español.\n", "Otra nota.\nY una más.\n")]),
        "sin fin de línea": (base.replace("Cierre.\n", "Cierre mío."), INDICE_02, lambda t: t.replace("- dos\n", dos),
                             [("Cierre mío.\n", nuevo)]),
        "sin fin de línea y con lo tuyo al final": (base + "\nMi final.", INDICE_02, lambda t: t.replace("- dos\n", dos),
                                                    [("Cierre.\n\nMi final.\n", nuevo)]),
        "una línea tuya igual a una que la plantilla borró": (base.replace("- dos\n", "- dos\n- dos\n"), sin_dos,
                                                              lambda t: t.replace("Cierre.\n", nuevo), [("- dos\n- dos\n", "")]),
    }
    for caso, (editada, plantilla_nueva, esperada, fuera) in casos.items():
        for forma, crudo in (("LF", editada.encode("utf-8")), ("CRLF", m().BOM + editada.replace("\n", "\r\n").encode("utf-8"))):
            with Escenario(copias={"CLAUDE.md": crudo}, nuevas={"CLAUDE.md": plantilla_nueva}) as e:
                codigo, salida, error = e.correr("--fusionar", "CLAUDE.md", "--escribir")
                escrita = e.leer("CLAUDE.md").decode("utf-8")
                assert not lineas_del_usuario(editada, base) - Counter(escrita.splitlines()), (caso, forma, "se perdió una línea", escrita)
                assert escrita == esperada(editada), (caso, forma, escrita)
                assert not any(marca in escrita for marca in ("<<<<<<<", "=======", ">>>>>>>")), (caso, forma, escrita)
                assert codigo == len(fuera) and error == "", (caso, forma, codigo, error)
                assert salida[salida.index("\n") + 1:] == "".join(bloque(*par) for par in fuera) + (lo_suyo(editada) if fuera else ""), (caso, forma, salida)


def test_fusionar_dos_veces_no_repite_una_seccion_nueva_junto_a_una_linea_tuya():
    nueva = INDICE_01.replace("Una nota.\n", "Una nota.\n\n## Nueva\n\nTexto nuevo.\n")
    choque = nueva.replace("- dos\n", "- dos, de **{{nombre}}**\n")
    editada = renderizada(INDICE_01).replace("Una nota.\n", "Una nota mía.\n")
    casos = {"sin choque": (nueva, editada, 0, ["CLAUDE.md"], []),
             "con un choque": (choque, editada.replace("- dos\n", "- dos mío\n"), 1, ["CLAUDE.md"], ["CLAUDE.md"])}
    for caso, (plantilla_nueva, suya, codigo, antes, despues) in casos.items():
        with Escenario(copias={"CLAUDE.md": suya, ".githooks/pre-commit": PRE_02}, nuevas={"CLAUDE.md": plantilla_nueva}) as e:
            assert [r.ruta for r in m().revisar(e.raiz, e.plugin).pendientes] == antes, caso
            for vez in ("la primera", "otra vez"):
                assert e.correr("--fusionar", "CLAUDE.md", "--escribir")[0] == codigo, (caso, vez)
                assert e.leer("CLAUDE.md").decode("utf-8") == suya.replace("mía.\n", "mía.\n\n## Nueva\n\nTexto nuevo.\n"), (caso, vez, e.leer("CLAUDE.md"))
                assert [r.ruta for r in m().revisar(e.raiz, e.plugin).pendientes] == despues, (caso, vez)


def test_una_copia_fusionada_a_mano_se_reconoce_solo_si_tiene_todo_lo_nuevo_y_nada_de_lo_quitado():
    base, suya = renderizada(INDICE_01), "- mía\n- uno\n"
    con_uno = base.replace("- uno\n", suya).replace("- dos\n", "").replace("Una nota.\n", "Una nota.\n- dos, de **Mi proyecto**\n")
    casos = {"sin fusionar": (base.replace("- uno\n", suya), INDICE_02, True),
             "uno de los dos cambios": (con_uno, INDICE_02, True),
             "los dos, en otro lugar": (con_uno.replace("Cierre.\n", "Cierre nuevo.\n"), INDICE_02, False),
             "lo nuevo sin sacar lo viejo": (con_uno.replace("Cierre.\n", "Cierre.\nCierre nuevo.\n"), INDICE_02, True),
             "la plantilla solo quitó, y cambiaste esa línea": (base.replace("- dos\n", "- dos mío\n"), INDICE_01.replace("- dos\n", ""), True)}
    for caso, (copia, plantilla_nueva, pendiente) in casos.items():
        with Escenario(copias={"CLAUDE.md": copia, ".githooks/pre-commit": PRE_02}, nuevas={"CLAUDE.md": plantilla_nueva}) as e:
            assert [r.ruta for r in m().revisar(e.raiz, e.plugin).pendientes] == (["CLAUDE.md"] if pendiente else []), caso


def test_una_copia_editada_y_anotada_en_la_version_del_plugin_no_se_llama_al_dia():
    editada = renderizada(INDICE_01).replace("- dos\n", "- dos mío\n")
    with Escenario(anotada="0.2.0", copias={"CLAUDE.md": editada}) as e:
        codigo, salida, error = e.correr("--fusionar", "CLAUDE.md")
        assert (codigo, error) == (0, "") and "ya está al día" not in salida, (codigo, salida, error)
        assert salida == ("CLAUDE.md está editada, y workspace.config.json ya anota la 0.2.0, la del plugin: no hay nada que fusionar\n"), salida


def test_lo_que_no_se_puede_fusionar_sale_con_255_y_dice_por_que():
    with Escenario() as e:
        codigo, salida, error = e.correr("--diff", "README.md")
        assert codigo == 255 and salida == "" and "README.md no es una copia de una plantilla del plugin" in error, (codigo, error)
        assert "CLAUDE.md, tickets/_plantilla/CLAUDE.md, .githooks/pre-commit, .claude/reglas/verificar_sql.tests.py" in error, error
        codigo, salida, error = e.correr("--diff", "CLAUDE.md", "--escribir")
        assert codigo == 255 and "--escribir va con --fusionar" in error, (codigo, error)
        tabla = json.loads((e.plugin / "plantillas" / "huellas.json").read_text(encoding="utf-8"))
        (e.plugin / "plantillas" / "historial" / tabla["pre-commit"]["0.1.0"][len("sha256:"):]).unlink()
        escribir(e.raiz, ".githooks/pre-commit", PRE_01.replace("echo fin\n", "echo fin propio\n"))
        codigo, salida, error = e.correr("--fusionar", ".githooks/pre-commit")
        assert codigo == 255 and "el plugin no trae el texto de la plantilla pre-commit de la 0.1.0" in error, (codigo, error)
        assert "Reinstala el plugin" in error, error
    propias = {"CLAUDE.md": "# otra cosa\n", "tickets/_plantilla/CLAUDE.md": "propio\n", ".githooks/pre-commit": "propio\n",
               ".claude/reglas/verificar_sql.tests.py": "propio\n"}
    with Escenario(anotada=None, copias=propias) as e:
        codigo, salida, error = e.correr("--fusionar", "CLAUDE.md")
        assert codigo == 255 and "no se sabe de qué versión del plugin es CLAUDE.md" in error, (codigo, error)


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
