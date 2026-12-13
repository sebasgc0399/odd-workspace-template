import importlib
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))


def m():
    return importlib.import_module("odd_ws.capas")


def solo_texto(lineas):
    return [l for l in lineas if l.strip()]


def test_partir_bloque_completo():
    ls = ["antes", "<!-- no-negociables -->", "dentro 1", "dentro 2", "<!-- /no-negociables -->", "despues"]
    dentro, fuera, estado = m().partir_bloque(ls)
    assert estado == "ok"
    assert solo_texto(dentro) == ["dentro 1", "dentro 2"]
    assert solo_texto(fuera) == ["antes", "despues"]
    assert not any("no-negociables" in l for l in dentro + fuera), "los marcadores no son de ninguna zona"
    assert fuera == ["antes", "", "despues"], "el bloque deja un blanco en fuera para que un segmento no lo cruce"
    assert dentro == ["dentro 1", "dentro 2", ""]


def test_partir_bloque_ausente():
    dentro, fuera, estado = m().partir_bloque(["a", "b"])
    assert (dentro, fuera, estado) == ([], ["a", "b"], "ausente")


def test_partir_bloque_abierto_no_cuenta_como_dentro():
    dentro, fuera, estado = m().partir_bloque(["a", "  <!-- no-negociables -->  ", "b"])
    assert (dentro, solo_texto(fuera), estado) == ([], ["a"], "abierto")


def test_partir_bloque_abierto_despues_de_uno_cerrado_conserva_el_cerrado():
    dentro, fuera, estado = m().partir_bloque(
        ["<!-- no-negociables -->", "x", "<!-- /no-negociables -->", "<!-- no-negociables -->", "y"])
    assert (solo_texto(dentro), estado) == (["x"], "abierto")


def test_partir_bloque_dos_bloques_se_suman():
    dentro, fuera, estado = m().partir_bloque(
        ["<!-- no-negociables -->", "x", "<!-- /no-negociables -->", "y",
         "<!-- no-negociables -->", "z", "<!-- /no-negociables -->"])
    assert (solo_texto(dentro), solo_texto(fuera), estado) == (["x", "z"], ["y"], "ok")


def test_partir_bloque_el_marcador_ocupa_la_linea_entera():
    assert m().partir_bloque(["a <!-- no-negociables --> b", "c"])[2] == "ausente"


def test_partir_bloque_cierre_suelto_queda_fuera():
    dentro, fuera, estado = m().partir_bloque(["<!-- /no-negociables -->", "a"])
    assert (dentro, fuera, estado) == ([], ["<!-- /no-negociables -->", "a"], "ausente")


def test_partir_bloque_con_las_marcas_de_antes_del_codigo_y_cada_bloque_ignora_las_marcas_del_otro():
    assert (m().MARCA_ANTES_ABRE, m().MARCA_ANTES_CIERRA) == ("<!-- antes-del-codigo -->", "<!-- /antes-del-codigo -->")
    assert m().ANTES_DEL_CODIGO == "antes-del-codigo"
    ls = ["a", "<!-- no-negociables -->", "n", "<!-- /no-negociables -->", "  <!-- antes-del-codigo -->  ", "d",
          "<!-- /antes-del-codigo -->", "b"]
    dentro, fuera, estado = m().partir_bloque(ls, m().MARCA_ANTES_ABRE, m().MARCA_ANTES_CIERRA)
    assert (solo_texto(dentro), solo_texto(fuera), estado) == (["d"], ["a", "<!-- no-negociables -->", "n", "<!-- /no-negociables -->", "b"], "ok")
    dentro, fuera, estado = m().partir_bloque(ls)
    assert (solo_texto(dentro), estado) == (["n"], "ok") and "d" in fuera, "sin marcas, las de los no negociables, como antes"
    assert m().partir_bloque(["<!-- antes-del-codigo -->", "d"], m().MARCA_ANTES_ABRE, m().MARCA_ANTES_CIERRA)[2] == "abierto"


def test_rutas_de_la_convencion():
    assert m().chequeo("sql") == ".claude/reglas/verificar_sql.py"
    assert m().prueba("sql") == ".claude/reglas/verificar_sql.tests.py"
    assert m().skill("sql") == ".claude/skills/capa-sql/SKILL.md"
    assert m().revisor("sql") == ".claude/agents/revisor-sql.md"
    assert m().writer("sql") == ".claude/agents/writer-sql.md"
    assert m().REVISOR_DISENO == ".claude/agents/revisor-diseno.md"
    assert m().REVISOR_DISENO.startswith(m().AGENTES + "/")
    assert m().agente("writer-sql") == ".claude/agents/writer-sql.md"
    assert m().PRIMER_TOQUE == ".claude/estado/primer-toque"
    assert m().ESTADO_WRITERS == ".claude/estado/writers"
    assert m().CRITERIOS_SKILL == ".claude/skills/criterios/SKILL.md"
    assert m().CRITERIOS_REFS == ".claude/skills/criterios/references/"
    assert m().EVIDENCIA == ".claude/reglas/evidencia.md"
    assert m().MATRIZ == ".claude/reglas/matriz.csv"
    assert m().SENALES == ".claude/reglas/senales.py"


def test_el_writer_sin_capa_es_un_writer_de_la_convencion_con_su_capa_reservada():
    assert m().CAPA_SIN_CAPA == "sin-capa"
    assert m().WRITER_SIN_CAPA == m().writer(m().CAPA_SIN_CAPA) == ".claude/agents/writer-sin-capa.md"
    assert m().es_writer("writer-%s" % m().CAPA_SIN_CAPA)


def test_las_rutas_son_relativas_y_con_barra():
    for ruta in (m().chequeo("x"), m().prueba("x"), m().skill("x"), m().revisor("x"), m().writer("x"), m().agente("x"), m().CRITERIOS_SKILL, m().REVISOR_DISENO,
                 m().CRITERIOS_REFS, m().EVIDENCIA, m().MATRIZ, m().PRIMER_TOQUE, m().ESTADO_WRITERS, m().SENALES):
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def test_carpetas_de_la_verdad_de_terreno_y_de_lo_oculto():
    assert m().CARPETA_VERDAD == "revision"
    assert m().CARPETA_OCULTA == "oculto"
    for nombre in (m().CARPETA_VERDAD, m().CARPETA_OCULTA):
        assert nombre and not any(c in nombre for c in "/\\:."), nombre


def test_rutas_de_la_instancia_para_el_bootstrap():
    assert m().ESTADO == ".claude/estado"
    assert m().GITIGNORE == ".gitignore"
    assert m().PRIMER_TOQUE.startswith(m().ESTADO + "/")
    assert m().ESTADO_WRITERS.startswith(m().ESTADO + "/")


def test_rutas_del_ticket_activo_de_la_instancia_y_de_cada_sesion():
    assert m().TICKET_ACTIVO == ".claude/estado/ticket-activo"
    assert m().ESTADO_SESIONES == ".claude/estado/sesiones"
    assert m().ticket_de_la_sesion("s1") == ".claude/estado/sesiones/s1/ticket"
    for ruta in (m().TICKET_ACTIVO, m().ESTADO_SESIONES, m().ticket_de_la_sesion("s1")):
        assert ruta.startswith(m().ESTADO + "/"), "el bootstrap ya ignora el estado en git: %s" % ruta
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def test_rutas_de_los_textos_del_bootstrap():
    import config_loader

    assert m().TICKETS == "tickets"
    assert m().INDICE == "CLAUDE.md"
    assert m().TICKET_PLANTILLA == "tickets/_plantilla/CLAUDE.md"
    assert m().INDICE == config_loader.INDICE_POR_DEFECTO
    assert m().TICKET_PLANTILLA.startswith(m().TICKETS + "/")
    for ruta in (m().TICKETS, m().INDICE, m().TICKET_PLANTILLA):
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def test_rutas_de_codex():
    assert m().CODEX == ".codex"
    assert m().CODEX_AGENTES == ".codex/agents"
    assert m().CODEX_CONFIG == ".codex/config.toml"
    assert m().agente_codex("writer-sql") == ".codex/agents/writer-sql.toml"
    assert m().agente_codex("revisor-diseno") == ".codex/agents/revisor-diseno.toml"
    assert m().CODEX_AGENTES.startswith(m().CODEX + "/") and m().CODEX_CONFIG.startswith(m().CODEX + "/")
    for ruta in (m().CODEX, m().CODEX_AGENTES, m().CODEX_CONFIG, m().agente_codex("x")):
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def test_rutas_de_los_paquetes_de_reglas():
    assert m().PAQUETES_LOCK == ".claude/reglas/paquetes.json"
    assert m().PAQUETES == ".claude/reglas/paquetes"
    assert m().paquete("go-basico") == ".claude/reglas/paquetes/go-basico"
    for ruta in (m().PAQUETES_LOCK, m().PAQUETES, m().paquete("x")):
        assert ruta.startswith(m().REGLAS + "/"), ruta
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def test_rutas_del_registro_versionado():
    assert m().REGISTRO == ".claude/registro"
    assert m().CALIBRACION == ".claude/registro/calibracion.json"
    assert not m().REGISTRO.startswith(m().ESTADO), "el registro se commitea; el estado no"


def test_rutas_de_la_plantilla_del_ticket():
    assert m().TICKET_PLANTILLA_DIR == "tickets/_plantilla"
    assert m().TICKET_SETTINGS == "tickets/_plantilla/.claude/settings.json"
    assert m().TICKET_PLANTILLA_DIR.startswith(m().TICKETS + "/")
    assert m().TICKET_PLANTILLA == m().TICKET_PLANTILLA_DIR + "/CLAUDE.md"
    assert m().TICKET_SETTINGS.startswith(m().TICKET_PLANTILLA_DIR + "/")
    for ruta in (m().TICKET_PLANTILLA_DIR, m().TICKET_SETTINGS):
        assert not ruta.startswith("/") and "\\" not in ruta and ":" not in ruta, ruta


def guards_en(raiz, texto):
    ruta = Path(raiz) / m().GUARDS
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(texto.encode("utf-8") if isinstance(texto, str) else texto)


def roto(raiz):
    try:
        m().leer_guards(raiz)
    except m().GuardsRotos as error:
        return str(error)
    return None


def test_los_guards_propios_viven_en_las_reglas_de_la_instancia():
    assert m().GUARDS == ".claude/reglas/guards.json"
    assert m().GUARDS.startswith(m().REGLAS + "/")


def test_sin_guards_json_no_hay_guards_propios_y_uno_valido_se_lee_con_sus_patrones():
    import json
    import tempfile

    with tempfile.TemporaryDirectory(prefix="capas-guards-") as raiz:
        assert m().leer_guards(raiz) == []
        datos = {"version": 1, "guards": [{"id": "EJ-01", "nombre": "(^|/)google-services\\.json$", "mensaje": "no entra"},
                                          {"id": "EJ-02", "repos": ["app"], "contenido": "firebase-adminsdk", "mensaje": "tampoco"}]}
        guards_en(raiz, b"\xef\xbb\xbf" + json.dumps(datos).encode("utf-8"))
        uno, dos = m().leer_guards(raiz)
        assert (uno.id, uno.repos, uno.contenido, uno.mensaje) == ("EJ-01", None, None, "no entra")
        assert uno.nombre.search("app/google-services.json") and not uno.nombre.search("google-services.json.bak")
        assert (dos.id, dos.repos, dos.nombre, dos.mensaje) == ("EJ-02", ("app",), None, "tampoco")
        assert dos.contenido.search('"client_email": "firebase-adminsdk-x@demo"')
        guards_en(raiz, json.dumps({"version": 1, "guards": []}))
        assert m().leer_guards(raiz) == []


def test_un_guards_json_roto_dice_por_que_y_nunca_trae_una_clave_que_relaje():
    import json
    import tempfile

    bueno = {"id": "EJ-01", "nombre": "x", "mensaje": "m"}
    casos = (("{no es json", "no se puede leer como JSON: "),
             ([], "debe ser un objeto JSON"),
             ({"guards": []}, "falta version"),
             ({"version": 2, "guards": []}, "version 2 no es la que entiende este plugin (1)"),
             ({"version": 1}, "falta guards"),
             ({"version": 1, "guards": {}}, "guards debe ser una lista"),
             ({"version": 1, "guards": [], "otra": 1}, "otra no es una clave conocida (version, guards)"),
             ({"version": 1, "guards": ["x"]}, "guards[0] debe ser un objeto"),
             ({"version": 1, "guards": [dict(bueno, permitir=True)]},
              "guards[0].permitir no es una clave conocida (id, repos, nombre, contenido, mensaje)"),
             ({"version": 1, "guards": [dict(bueno, id="ej-1")]}, "guards[0].id debe ser un ID de la matriz, como EJ-01"),
             ({"version": 1, "guards": [bueno, bueno]}, "el id EJ-01 se repite en guards[0] y guards[1]"),
             ({"version": 1, "guards": [dict(bueno, mensaje=" ")]}, "guards[0].mensaje debe ser un texto no vacío"),
             ({"version": 1, "guards": [{"id": "EJ-01", "mensaje": "m"}]}, "guards[0] necesita nombre, contenido o los dos"),
             ({"version": 1, "guards": [dict(bueno, nombre="")]}, "guards[0].nombre debe ser un patrón no vacío"),
             ({"version": 1, "guards": [dict(bueno, contenido="(")]}, "guards[0].contenido no es una expresión regular válida: "),
             ({"version": 1, "guards": [dict(bueno, repos=[])]}, "guards[0].repos debe ser una lista no vacía de claves de repo"),
             ({"version": 1, "guards": [dict(bueno, repos="app")]}, "guards[0].repos debe ser una lista no vacía de claves de repo"))
    with tempfile.TemporaryDirectory(prefix="capas-guards-") as raiz:
        for datos, motivo in casos:
            guards_en(raiz, datos if isinstance(datos, str) else json.dumps(datos))
            obtenido = roto(raiz)
            assert obtenido is not None and obtenido.startswith(motivo), (datos, obtenido)
            assert obtenido == motivo or motivo.endswith(": "), (datos, obtenido)
        (Path(raiz) / m().GUARDS).unlink()
        (Path(raiz) / m().GUARDS).mkdir()
        assert roto(raiz).startswith("no se puede leer como JSON: "), roto(raiz)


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
