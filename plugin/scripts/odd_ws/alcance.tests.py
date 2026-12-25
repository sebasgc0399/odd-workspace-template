import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config_loader
from odd_ws import alcance, casa_de_pruebas  # noqa: F401
from odd_ws import capas as convencion

FILA = "%s,sesion:2026-07-01,CE,%s,%s,,usa el cliente,la api corta\n"
CLASE = """

class Regla_%s:
    id = "%s"
    severidad = "CRITICAL"
%s

    def verificar(self, ctx):
        raise SystemExit("alcance no corre el código de una regla")


REGLAS += (Regla_%s(),)
"""


def regla(id_, en=""):
    nombre = id_.replace("-", "_")
    return CLASE % (nombre, id_, en, nombre)


class Montaje:
    def __init__(self, capas, filas, modulos):
        self.capas, self.filas, self.modulos = capas, filas, modulos

    def __enter__(self):
        self.temporal = tempfile.TemporaryDirectory(prefix="alcance-")
        base = Path(self.temporal.name)
        self.raiz, self.api, self.web = base / "inst", base / "api", base / "web"
        for carpeta in (self.raiz, self.api, self.web):
            carpeta.mkdir()
        config = {"schema_version": 1, "repos": {"api": {}, "web": {}}, "layers": self.capas}
        self.escribir(config_loader.NOMBRE, json.dumps(config))
        self.escribir(config_loader.NOMBRE_LOCAL, json.dumps({"repos": {"api": {"path": str(self.api)}, "web": {"path": str(self.web)}}}))
        self.escribir(convencion.MATRIZ, ",".join(alcance.matriz.ENCABEZADO) + "\n" + "".join(self.filas))
        for capa, texto in self.modulos.items():
            self.escribir(convencion.chequeo(capa), "REGLAS = ()\n" + texto)
        return self

    def __exit__(self, *_):
        self.temporal.cleanup()

    def escribir(self, relativa, texto):
        ruta = self.raiz / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")

    def dice(self, api, web=(), existio=True):
        versionados = {str(self.api): api, str(self.web): web}
        self.preguntas = []

        def historia(carpetas, pathspecs):
            self.preguntas.append((carpetas, pathspecs))
            return existio

        config = config_loader.cargar(self.raiz)
        return alcance.lo_que_ya_no_mira_nada(self.raiz, config, config_loader.repartir(config, versionados.get), historia)


def capa(prefijo, **extra):
    return {"extensions": [".py"], "repos": ["api"], "rule_prefix": prefijo, **extra}


def test_las_filas_de_estas_pruebas_son_validas():
    filas = "".join(FILA % fila for fila in (("PED-01", "descarte", ""), ("PED-02", "pasiva", "CRITICAL"), ("PED-03", "chequeo", "CRITICAL")))
    leidas, errores = alcance.matriz.cargar_matriz(",".join(alcance.matriz.ENCABEZADO) + "\n" + filas, {"PED": "pedidos"})
    assert len(leidas) == 3 and not errores, errores


def chequeo(id_):
    return FILA % (id_, "chequeo", "CRITICAL")


def test_una_capa_cuya_carpeta_se_renombro_se_nombra_y_una_con_archivos_no():
    capas = {"pedidos": capa("PED", match=["app/pedidos/**"]), "python": capa("PY")}
    with Montaje(capas, [chequeo("PED-01"), chequeo("PY-01")], {"pedidos": regla("PED-01"), "python": regla("PY-01")}) as m:
        assert m.dice(["app/pedidos/a.py", "b.py"]) == [] and m.preguntas == [], "control: antes del renombre"
        assert m.dice(["app/ordenes/a.py", "b.py"]) == [alcance.CAPA_VACIA % ("pedidos", "api")]
        assert m.preguntas == [([str(m.api)], [":(glob,icase)app/pedidos/**"])], m.preguntas
        assert m.dice(["app/ordenes/a.py", "b.py"], existio=False) == [], "una carpeta que todavía no se crea no es una que se fue"


def test_sin_reglas_vivas_sin_repos_o_sin_poder_listar_el_repo_no_se_dice_nada():
    vacia = {"pedidos": capa("PED", match=["app/pedidos/**"])}
    descartada = FILA % ("PED-01", "descarte", "")
    for capas, filas in ((vacia, []), (vacia, [descartada]), ({"pedidos": {**vacia["pedidos"], "repos": [], "workshop": ["x/*.py"]}}, [chequeo("PED-01")])):
        with Montaje(capas, filas, {"pedidos": regla("PED-01")}) as m:
            assert m.dice(["b.py"]) == [], (capas, filas)
    with Montaje(vacia, [chequeo("PED-01")], {}) as m:
        assert m.dice(None) == [] and m.dice([]) == [alcance.CAPA_VACIA % ("pedidos", "api")]


def test_una_pasiva_viva_alcanza_para_nombrar_su_capa_vacia():
    with Montaje({"pedidos": capa("PED", match=["app/pedidos/**"])}, [FILA % ("PED-01", "pasiva", "CRITICAL")], {}) as m:
        assert m.dice(["b.py"]) == [alcance.CAPA_VACIA % ("pedidos", "api")]


def test_una_regla_puesta_en_una_carpeta_que_ya_no_existe_se_nombra():
    casos = (('    en = ("app/pedidos",)', ["app/pedidos/a.py"], ["app/ordenes/a.py"], "app/pedidos"),
             ('    en = ("*_dao.py", "viejo")', ["x/uno_dao.py"], ["x/uno.py"], "*_dao.py ni viejo"),
             ('    en = ("app/pedidos", "app/ventas")', ["app/ventas/a.py"], ["app/pedidos.py"], "app/pedidos ni app/ventas"))
    for en, antes, despues, lugar in casos:
        with Montaje({"python": capa("PY")}, [chequeo("PY-01"), chequeo("PY-02")], {"python": regla("PY-01", en) + regla("PY-02")}) as m:
            assert m.dice(antes) == [], (en, "control")
            assert m.dice(despues) == [alcance.LUGAR_VACIO % ("PY-01", lugar, "python")], en
            assert m.dice(despues, existio=False) == [], en


def test_a_git_se_le_pregunta_por_la_misma_carpeta_que_mira_la_regla():
    assert alcance._pathspecs_del_lugar(("app/[id]", "*_dao.py")) == [":(glob)**/app/\\[id\\]", ":(glob)**/app/\\[id\\]/**", ":(glob)**/*_dao.py",
                                                                    ":(glob)**/*_dao.py/**"]
    assert alcance._pathspecs_de_la_capa({"extensions": [".py", ".pyi"]}) == [":(glob,icase)**/*.py", ":(glob,icase)**/*.pyi"]


def test_una_regla_retirada_o_un_modulo_que_no_se_puede_leer_no_se_nombran():
    en = '    en = ("app/pedidos",)'
    with Montaje({"python": capa("PY")}, [FILA % ("PY-01", "descarte", ""), chequeo("PY-02")], {"python": regla("PY-01", en)}) as m:
        assert m.dice(["b.py"]) == []
    for roto in ("<<<<<<< HEAD\n", "\0", 'class A:\n    id = NOMBRE\n    en = ("x",)\n', 'class A:\n    id = "PY-02"\n    en = LUGARES\n'):
        with Montaje({"python": capa("PY")}, [chequeo("PY-02")], {"python": roto}) as m:
            assert m.dice(["b.py"]) == [], roto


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
