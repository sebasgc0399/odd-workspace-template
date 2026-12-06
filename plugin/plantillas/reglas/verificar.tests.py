import sys

sys.dont_write_bytecode = True

import importlib.util
import re
from pathlib import Path

MODOS = ("aviso", "bloqueo")
MUESTRAS = ("", "una línea\n", "línea ñ\notra línea\n\n", "x" * 5000 + "\n")
RANGO_EN_UN_COMMIT = re.compile(r"([^@:\\\s]+)@([0-9a-f]{7,40}):([0-9]+)-([0-9]+)")

ARCHIVO = Path(__file__).with_name(Path(__file__).name.replace(".tests.py", ".py"))
especificacion = importlib.util.spec_from_file_location("verificar_de_la_capa", ARCHIVO)
M = importlib.util.module_from_spec(especificacion)
especificacion.loader.exec_module(M)


def ctx_de(texto, relativa=None):
    agregadas = [(n, linea) for n, linea in enumerate(texto.split("\n"), 1) if linea] if texto else []
    return {
        "ruta": str(ARCHIVO if relativa is None else ARCHIVO.parent.joinpath(*relativa.split("/"))),
        "relativa": relativa or "muestra.ext", "relativa_repo": relativa, "origen": "taller" if relativa is None else "repo",
        "capa": "capa", "bytes": texto.encode("utf-8"), "texto": texto, "es_nuevo": True, "agregadas": agregadas,
        "hunks": [{"agregadas": agregadas, "quitadas": []}] if agregadas else [], "limite": None,
    }


def por_regla():
    funciones = [(getattr(regla, "id", None), getattr(regla, "verificar", None)) for regla in getattr(M, "REGLAS", None) or ()]
    ids = [id_ for id_, _ in funciones]
    if not funciones or len(set(ids)) != len(ids) or not all(isinstance(id_, str) and id_ and callable(f) for id_, f in funciones):
        return None
    return funciones


def hallazgos_de(texto, relativa=None, solo=None):
    funciones = por_regla()
    if funciones is None:
        encontrados = M.verificar(ctx_de(texto, relativa))
        assert isinstance(encontrados, list), f"verificar(ctx) debe devolver una lista, no {type(encontrados).__name__}"
        return encontrados
    encontrados = []
    for id_, funcion in funciones:
        if solo not in (None, id_):
            continue
        propios = funcion(ctx_de(texto, relativa))
        assert isinstance(propios, (list, tuple)), f"la función de {id_} debe devolver una lista o una tupla, no {type(propios).__name__}"
        assert all(isinstance(h, dict) and h.get("id") == id_ for h in propios), f"la función de {id_} devuelve solo hallazgos de {id_}: {propios!r}"
        encontrados += list(propios)
    return encontrados


def test_el_modulo_declara_verificar_y_reglas():
    assert callable(getattr(M, "verificar", None)), "falta verificar(ctx)"
    reglas = getattr(M, "REGLAS", None)
    assert reglas is not None, "falta REGLAS (puede ser una tupla vacía)"
    assert all(isinstance(getattr(regla, "id", None), str) and regla.id for regla in reglas), "cada regla de REGLAS lleva un id"
    ids = [regla.id for regla in reglas]
    assert len(ids) == len(set(ids)), "los ids de REGLAS no se repiten"


def test_cada_hallazgo_cumple_el_contrato():
    ids = {regla.id for regla in M.REGLAS}
    for texto in MUESTRAS:
        for h in hallazgos_de(texto):
            assert isinstance(h, dict), f"un hallazgo debe ser un dict: {h!r}"
            assert isinstance(h.get("id"), str) and h["id"], f"el hallazgo no trae id: {h!r}"
            assert isinstance(h.get("mensaje"), str) and h["mensaje"], f"el hallazgo no trae mensaje: {h!r}"
            assert h.get("modo") in MODOS, f"modo debe ser {' o '.join(MODOS)}: {h!r}"
            assert not ids or h["id"] in ids, f"el id {h['id']} no está en REGLAS"
            assert h.get("linea") is None or isinstance(h["linea"], int), f"linea debe ser un entero o None: {h!r}"


def test_verificar_es_determinista():
    for texto in MUESTRAS:
        assert hallazgos_de(texto) == hallazgos_de(texto)


def textos_de_los_sembrados():
    textos = []
    for regla in getattr(M, "REGLAS", None) or ():
        sembrado = getattr(regla, "sembrado", None)
        for uno in sembrado if isinstance(sembrado, (list, tuple)) else [sembrado]:
            if isinstance(uno, str) and uno.strip():
                textos.append((uno, None))
            elif isinstance(uno, dict) and set(uno) == {"ruta", "texto"} and isinstance(uno["texto"], str) and ruta_valida(uno["ruta"]):
                textos.append((uno["texto"], uno["ruta"]))
    return textos


def test_en_la_forma_por_regla_verificar_junta_lo_de_cada_regla_en_el_orden_de_REGLAS():
    if por_regla() is None:
        return
    sembrados = textos_de_los_sembrados()
    juntos = "\n".join(texto for texto, _ in sembrados)
    for texto, relativa in [(texto, None) for texto in MUESTRAS] + sembrados + ([(juntos, None)] if juntos else []):
        assert M.verificar(ctx_de(texto, relativa)) == hallazgos_de(texto, relativa), \
            f"verificar(ctx) junta lo que devuelve la función de cada regla, en el orden de REGLAS, y con {texto!r}" \
            + (f" en {relativa}" if relativa else "") + " no da lo mismo: así lo corre un plugin anterior"


def ruta_valida(ruta):
    return (isinstance(ruta, str) and "\\" not in ruta and ":" not in ruta
            and all(parte.strip() not in ("", ".", "..") for parte in ruta.split("/")))


def ubicacion_valida(ubicacion):
    if not isinstance(ubicacion, str):
        return False
    repo, _, resto = ubicacion.partition(":")
    rango = RANGO_EN_UN_COMMIT.fullmatch(resto)
    return bool(repo) and rango is not None and ruta_valida(rango.group(1)) and 1 <= int(rango.group(3)) <= int(rango.group(4))


def test_cada_sembrado_es_un_texto_una_ruta_con_su_texto_o_una_ubicacion_y_su_regla_atrapa_los_textos():
    for regla in M.REGLAS:
        sembrado = getattr(regla, "sembrado", None)
        if sembrado is None:
            continue
        varios = sembrado if isinstance(sembrado, (list, tuple)) else [sembrado]
        assert varios, f"la lista de sembrados de {regla.id} está vacía"
        for sembrado in varios:
            relativa = None
            if isinstance(sembrado, dict) and set(sembrado) == {"ubicacion"}:
                assert ubicacion_valida(sembrado["ubicacion"]), \
                    f"la ubicacion del sembrado de {regla.id} debe ser <repo>:<ruta>@<hash>:<ini>-<fin>, con un hash de 7 a 40 " \
                    f"hexadecimales en minúsculas y 1 <= ini <= fin: {sembrado['ubicacion']!r}"
                continue
            if isinstance(sembrado, dict):
                assert set(sembrado) == {"ruta", "texto"}, \
                    f"el sembrado de {regla.id} lleva solo ruta y texto, o solo ubicacion: {sorted(sembrado, key=str)}"
                relativa, sembrado = sembrado["ruta"], sembrado["texto"]
                assert ruta_valida(relativa), f"la ruta del sembrado de {regla.id} debe ser relativa, con /, sin . ni ..: {relativa!r}"
                assert isinstance(sembrado, str) and sembrado.strip(), f"el texto del sembrado de {regla.id} debe ser un texto no vacío"
            else:
                assert isinstance(sembrado, str) and sembrado.strip(), \
                    f'el sembrado de {regla.id} debe ser un texto no vacío, {{"ruta": ..., "texto": ...}}, {{"ubicacion": ...}} ' \
                    'o una lista de ellos'
            vistos = [h.get("id") for h in hallazgos_de(sembrado, relativa, regla.id)]
            assert regla.id in vistos, f"{regla.id} no atrapa su sembrado {sembrado!r}" + (f" en {relativa}" if relativa else "") \
                + ": sin eso no puede bloquear"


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
