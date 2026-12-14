import hashlib
import importlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
sys.path.insert(0, str(AQUI))

import verificar_capa  # noqa: E402
import writer_stop  # noqa: E402
from odd_ws import capas as convencion  # noqa: E402

CAPAS = ("sql", "web", "movil")
BLOQUES = ("identidad", "limites", "verificacion")
HUELLAS_POR_VERSION = {1: "e20a7bdca2eba9d355a04ebd6faca3758fad17b686b3477933c5be7fc89a8eb3",
                       2: "8ce9f66810aeed120833901f5c31152bfa95df7d217796046c9cf7604d3843b7",
                       3: "340a2a02ff75c692831b81641591f9854168700666985ad728a370fff7975dba",
                       4: "5e14ec65c7227d301f4da5269e5d8a2797a6c16529ae67bda53fe490db0fbcf0",
                       5: "83b0d8e0f0695dae07a6059e128ef05a1baf76d9728b26577fea25d14b5895d1",
                       6: "71a5a31fda42982bccf69d7cc451a8ba8c1c6371f6e78e947bed3db9eb64e203"}
GOLDEN_DEL_WRITER = {
    "sql": "1c871e3bd907c05a600a3e8bdea2b45c17e31b890cdcb0ca06225309ca6f90ed",
    "web": "4a2ad5a2809f4517fc8d952ffffe757de39a9023f59ab97761ceea5b5134ff83",
    "movil": "22034eab4c3452e396a57f9ee57412e039827223a3f653df19511aab83e28af9",
    "a": "1dbf5aabc30c1240d28b1d51a0c6a6e2e74af3294301c85cc5a99e1b2fe171fc",
    "x-y-1": "94f37a60ba41eaa7c0201577ab8c63baf35096bf070af1664f14707a57da5c2c",
    "capa-larga-con-guiones": "c5c6339825a34fcb7f425f8d48d406152fd28024fbb549c44d1ba05360b578a5",
}
DESCRIPCION_RARA = 'Capa "rara": C:\\ruta\\x, # no es comentario, ## Verification y ñ al final'
PLANTILLAS_DE_AGENTES = ("writer.md", "revisor.md", "revisor-diseno.md", "writer-generico.md")
HUELLAS_DEL_SIN_CAPA_POR_VERSION = {1: "02c9b52cb28129a90557ef7e4d71c9fbb95dce0d2c93343d62cbb84b8e270216",
                                    2: "5308dc9aceb7829dee0df4c068cdd017a9066dd6ae6b79f81587ca7955ca51e1",
                                    3: "799c22a89694e4300ea62bc002bb4c8c514aef61ab93c2e3fecf72e6065687e7",
                                    4: "d30f565b0ba334e0229aa0c307b33ecfdea1479e7cd902a814b584510c023673",
                                    5: "3a07abe91524bb48c97055338575169ece5961fb1d164c809e8c77e0398bf3dd"}
TEXTOS_DEL_SIN_CAPA_POR_HOST = {
    "claude-code": ("Edit o Write", "CENTINELA criterios", "con Read", "del transcript", "por Bash", "ya están en tu contexto"),
    "codex": ("`apply_patch`", "con la herramienta de shell", "de la bitácora que anota el guard", "por la shell",
              "están en la skill que leíste al arrancar"),
    "pi": ("`edit` o `write`", "con `read`", "de la bitácora que anota el guard", "por `bash`", "están en la skill que leíste al arrancar"),
}
MARCADOR_DE_HOST = re.compile(r"\{\{host:[a-z][a-z0-9-]*\}\}")
FRASES_DE_CLAUDE_CODE = ("Edit o Write", "con Read", "Read, Glob o Grep", "Tus herramientas son Read", "transcript",
                         "Tu contexto trae precargada", "el Glob o el Grep", "ya están en tu contexto", "por Bash",
                         ". Bash te sirve")


def p():
    return importlib.import_module("plantilla_writer")


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


class Instancia:
    def __enter__(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="plantilla-writer-"))
        return self

    def ruta(self, capa):
        return self.raiz / convencion.writer(capa)

    def poner(self, capa, texto, crlf=False, bom=False):
        ruta = self.ruta(capa)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        datos = (texto.replace("\n", "\r\n") if crlf else texto).encode("utf-8")
        ruta.write_bytes((b"\xef\xbb\xbf" if bom else b"") + datos)
        return ruta

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.raiz, onexc=_forzar_borrado)
        else:
            shutil.rmtree(self.raiz, onerror=_forzar_borrado)


def frontmatter(texto):
    return texto.split("\n---\n", 1)[0]


def descripcion(texto):
    linea = next(l for l in frontmatter(texto).splitlines() if l.startswith("description:"))
    return linea, json.loads(linea.split(":", 1)[1].strip())


def bloque(texto, nombre):
    m = re.search(r"<!-- instancia:%s -->\n(.*?)<!-- /instancia:%s -->" % (nombre, nombre), texto, re.S)
    assert m, "falta el bloque %s" % nombre
    return m.group(1)


def con_bloque(texto, nombre, interior):
    return re.sub(r"(<!-- instancia:%s -->\n).*?(<!-- /instancia:%s -->)" % (nombre, nombre),
                  lambda m: m.group(1) + interior + m.group(2), texto, count=1, flags=re.S)


def con_descripcion(texto, valor):
    return re.sub(r"(?m)^description:.*$", lambda _m: "description: " + valor, texto, count=1)


def plantilla_vieja():
    texto = p().leer_plantilla()
    sin_limites = re.sub(r"<!-- instancia:limites -->\n.*?<!-- /instancia:limites -->\n", "", texto, count=1, flags=re.S)
    assert sin_limites != texto, "la plantilla tiene el bloque limites"
    return re.sub(r"(?m)^odd-ws-plantilla: \d+$", "odd-ws-plantilla: 0", sin_limites, count=1)


def test_los_writers_generados_citan_la_plantilla_tal_cual():
    for capa in CAPAS:
        generado = p().generar(capa)
        assert writer_stop.PLANTILLA in generado, capa
        propio = con_bloque(con_bloque(generado, "identidad", "Otra identidad.\n"), "verificacion", "- `x --check`\n")
        assert writer_stop.PLANTILLA in p().generar(capa, propio), capa


def test_la_plantilla_de_writer_no_guarda_una_copia_del_cierre():
    texto = (PLUGIN / "plantillas" / "writer.md").read_text(encoding="utf-8")
    assert "{{resultado}}" in texto, "la plantilla inserta el cierre de writer_stop"
    assert "estado: ok | partial | blocked" not in texto, "sin copia de la PLANTILLA: una sola fuente"


def test_b3_la_description_va_entre_comillas_y_completa():
    colas = set()
    for capa in CAPAS:
        linea, valor = descripcion(p().generar(capa))
        assert re.fullmatch(r'description: "((?:[^"\\]|\\.)*)"', linea), linea
        assert valor.rstrip(".").endswith("## Resultado"), valor
        assert "## Verification" in valor, valor
        assert capa in valor.partition(" cuando el cambio ")[0], valor
        colas.add(valor.partition(" cuando el cambio ")[2])
    assert len(colas) == 1 and "" not in colas, colas


def test_b3_la_description_de_la_instancia_vuelve_entre_comillas_y_sin_perder_nada():
    base = p().generar("sql")
    for escrita in (json.dumps(DESCRIPCION_RARA, ensure_ascii=False), "'Capa ''sql'' de la instancia'", "Capa sql # sin comillas"):
        regenerado = p().generar("sql", con_descripcion(base, escrita))
        linea, valor = descripcion(regenerado)
        assert re.fullmatch(r'description: "((?:[^"\\]|\\.)*)"', linea), linea
        esperado = {"'": "Capa 'sql' de la instancia", "C": "Capa sql # sin comillas"}.get(escrita[0], DESCRIPCION_RARA)
        assert valor == esperado, (escrita, valor)
        assert len(frontmatter(regenerado).splitlines()) == len(frontmatter(base).splitlines()), "una sola línea"


def test_s21_el_frontmatter_no_cablea_hooks_ni_fija_el_modelo():
    for capa in CAPAS:
        cabecera = frontmatter(p().generar(capa))
        for prohibido in ("hooks:", "model:", "writer-guard", "writer-stop", "writer_guard", "writer_stop"):
            assert prohibido not in cabecera, (capa, prohibido)


def test_el_frontmatter_nombra_al_writer_y_precarga_criterios_y_su_capa():
    for capa in CAPAS:
        generado = p().generar(capa)
        cabecera = frontmatter(generado).splitlines()
        assert cabecera[0] == "---" and "name: writer-%s" % capa in cabecera, cabecera
        assert convencion.es_writer("writer-%s" % capa)
        assert "tools: Read, Glob, Grep, Edit, Write, Bash" in cabecera, cabecera
        assert verificar_capa.skills_del_frontmatter(generado) == ["criterios", "capa-%s" % capa]


def test_la_version_sale_de_la_plantilla_y_va_en_el_frontmatter():
    version = p().version()
    assert isinstance(version, int) and version >= 1, version
    assert "odd-ws-plantilla: %d" % version in frontmatter(p().generar("sql")).splitlines()
    assert p().version(plantilla_vieja()) == 0


def test_el_writer_explica_limites_con_la_frase_entera_en_claude_code_y_en_codex():
    frase = "Una suite verde demuestra los casos que ejecuta. Nada más."
    for host in ("claude-code", "codex"):
        generado = p().generar("sql", host=host)
        assert frase in generado and "- `limites`:" in generado and "\nlimites:\n" in generado, host
        for ejemplo in ("ningún test cubre", "otro sistema operativo", "una integración", "los datos reales"):
            assert ejemplo in generado, (host, ejemplo)


def test_cambiar_lo_generado_obliga_a_subir_la_version():
    version = p().version()
    huella = hashlib.sha256(p().generar("x").encode("utf-8")).hexdigest()
    if version not in HUELLAS_POR_VERSION:
        raise AssertionError("anotá %d: %r en HUELLAS_POR_VERSION" % (version, huella))
    assert HUELLAS_POR_VERSION[version] == huella, (
        "lo generado cambió: subí odd-ws-plantilla en plugin/plantillas/writer.md y anotá %d: %r en HUELLAS_POR_VERSION"
        % (version + 1, huella))


def test_los_bloques_por_defecto_nombran_la_capa_y_los_demas_arrancan_vacios():
    generado = p().generar("web")
    for nombre in BLOQUES:
        bloque(generado, nombre)
    assert "web" in bloque(generado, "identidad")
    assert bloque(generado, "limites") == "" and bloque(generado, "verificacion") == ""
    propio = p().generar("web", con_bloque(generado, "verificacion", "- `npm test`\n"))
    assert "<!-- /instancia:verificacion -->\n- Lo que el brief ponga en `## Verification`, literal." in propio


def test_regenerar_conserva_los_bloques_y_la_description_y_es_idempotente():
    base = p().generar("sql")
    propio = con_descripcion(base, json.dumps(DESCRIPCION_RARA, ensure_ascii=False))
    interiores = {"identidad": "Eres el writer de {{capa}} literal.\n\nSegundo párrafo.\n",
                  "limites": "- Sin comentarios en el código.\n",
                  "verificacion": "- `python normalizar.py --check <archivos>`\n"}
    for nombre, interior in interiores.items():
        propio = con_bloque(propio, nombre, interior)
    regenerado = p().generar("sql", propio)
    for nombre, interior in interiores.items():
        assert bloque(regenerado, nombre) == interior, nombre
    assert descripcion(regenerado)[1] == DESCRIPCION_RARA
    assert p().generar("sql", regenerado) == regenerado
    assert p().generar("sql", p().generar("sql")) == p().generar("sql")


def test_un_bloque_que_falta_sale_con_el_texto_por_defecto():
    viejo = p().generar("sql", plantilla=plantilla_vieja())
    assert "instancia:limites" not in viejo
    viejo = con_bloque(viejo, "identidad", "Identidad de la instancia.\n")
    nuevo = p().generar("sql", viejo)
    assert bloque(nuevo, "limites") == bloque(p().generar("sql"), "limites")
    assert bloque(nuevo, "identidad") == "Identidad de la instancia.\n"
    assert "odd-ws-plantilla: %d" % p().version() in nuevo


def test_la_huella_no_cambia_con_bloques_description_crlf_ni_bom():
    base = p().generar("sql")
    huella = p().huella(base)
    assert re.fullmatch(r"[0-9a-f]{64}", huella or ""), huella
    assert "odd-ws-hash: %s" % huella in frontmatter(base).splitlines()
    variantes = [con_bloque(base, "identidad", "otra cosa\n"), con_bloque(base, "limites", "- uno\n- dos\n"),
                 con_descripcion(base, '"otra description"'), base.replace("\n", "\r\n"), "\ufeff" + base]
    for variante in variantes:
        assert p().huella(variante) == huella, variante[:80]


def test_la_huella_cambia_con_cualquier_edicion_fuera_de_los_bloques():
    base = p().generar("sql")
    huella = p().huella(base)
    ediciones = {
        "cuerpo": base.replace("Nunca reviertas", "Puedes revertir", 1),
        "tools": base.replace("tools: Read,", "tools: Read, PowerShell,", 1),
        "version": re.sub(r"(?m)^odd-ws-plantilla: \d+$", "odd-ws-plantilla: 99", base),
        "skills": base.replace("  - criterios\n", "  - otra\n", 1),
        "linea nueva": base.replace("\n---\n", "\n---\n\nTexto suelto.\n", 1),
        "bloque nuevo": base.replace("## Tus límites", "<!-- instancia:extra -->\nx\n<!-- /instancia:extra -->\n## Tus límites", 1),
    }
    for nombre, editado in ediciones.items():
        assert editado != base, nombre
        assert p().huella(editado) not in (None, huella), nombre
    sin_hash = re.sub(r"(?m)^odd-ws-hash: .*$", "odd-ws-hash: " + "0" * 64, base)
    assert p().huella(sin_hash) == huella, "la huella no cubre su propio valor"


def test_bloques_mal_formados_no_tienen_huella():
    base = p().generar("sql")
    malos = {
        "sin cerrar hasta el final": base.replace("<!-- /instancia:verificacion -->\n", "", 1),
        "abierto antes de otro": base.replace("<!-- /instancia:identidad -->\n", "", 1),
        "cierre suelto": base.replace("<!-- instancia:identidad -->\n", "", 1),
        "anidado": con_bloque(base, "identidad", "<!-- instancia:limites -->\nx\n<!-- /instancia:limites -->\n"),
        "cruzado": base.replace("<!-- /instancia:identidad -->", "<!-- /instancia:otro -->", 1),
        "repetido": base.replace("## Tus límites", "<!-- instancia:identidad -->\nx\n<!-- /instancia:identidad -->\n## Tus límites", 1),
    }
    for nombre, texto in malos.items():
        assert p().huella(texto) is None, nombre


def test_generar_rechaza_una_capa_que_no_cumple_writer_re():
    for capa in ("SQL", "c_sharp", "-web", "", "a/b"):
        try:
            p().generar(capa)
        except ValueError:
            continue
        raise AssertionError("generó writer-%s" % capa)


def test_el_cierre_no_trae_convenciones_del_harness():
    generado = p().generar("sql")
    assert "Key Learnings" not in generado
    assert "{{" not in generado and "}}" not in generado, re.findall(r"\{\{\w+\}\}", generado)


def test_revisar_reconoce_cada_estado():
    with Instancia() as i:
        assert p().revisar(i.raiz, "sql").codigo == "falta"
        assert p().revisar(i.raiz, "SQL").codigo == "nombre"
        i.poner("sql", p().generar("sql"))
        revision = p().revisar(i.raiz, "sql")
        assert revision.codigo == "ok" and revision.version == p().version(), revision
        i.poner("sql", p().generar("sql"), crlf=True, bom=True)
        assert p().revisar(i.raiz, "sql").codigo == "ok", "un checkout con CRLF y BOM no es una edición"
        i.poner("sql", con_bloque(p().generar("sql"), "limites", "- propio\n"))
        assert p().revisar(i.raiz, "sql").codigo == "ok"
        i.poner("sql", p().generar("sql", plantilla=plantilla_vieja()))
        revision = p().revisar(i.raiz, "sql")
        assert revision.codigo == "atrasado" and revision.version == 0, revision
        i.poner("sql", con_descripcion(p().generar("sql"), "sin comillas # y con almohadilla"))
        assert p().revisar(i.raiz, "sql").codigo == "atrasado", "regenerarlo lo cambiaría"
        i.poner("sql", p().generar("sql").replace("Nunca reviertas", "Revierte", 1))
        assert p().revisar(i.raiz, "sql").codigo == "editado"
        i.poner("sql", p().generar("sql").replace("<!-- /instancia:limites -->\n", "", 1))
        assert p().revisar(i.raiz, "sql").codigo == "malformado"
        i.poner("sql", "---\nname: writer-sql\ndescription: \"a mano\"\n---\nEscrito a mano.\n")
        assert p().revisar(i.raiz, "sql").codigo == "ajeno"
        i.poner("sql", re.sub(r"(?m)^odd-ws-hash: .*\n", "", p().generar("sql")))
        assert p().revisar(i.raiz, "sql").codigo == "ajeno", "con la versión y sin el hash"
        i.poner("sql", re.sub(r"(?m)^odd-ws-plantilla: \d+$", "odd-ws-plantilla: uno", p().generar("sql")))
        assert p().revisar(i.raiz, "sql").codigo == "ajeno", "con el hash y sin una versión entera"
        i.ruta("sql").write_bytes(b"---\nname: writer-sql\n\xff\xfe\n---\n")
        assert p().revisar(i.raiz, "sql").codigo == "ilegible"


def test_escribir_crea_con_lf_sin_bom_y_regenera_conservando_los_bloques():
    with Instancia() as i:
        ruta = p().escribir(i.raiz, "sql")
        crudo = ruta.read_bytes()
        assert ruta == i.ruta("sql") and not crudo.startswith(b"\xef\xbb\xbf") and b"\r\n" not in crudo
        assert crudo.decode("utf-8") == p().generar("sql")
        viejo = con_bloque(p().generar("sql", plantilla=plantilla_vieja()), "identidad", "Mía.\n")
        i.poner("sql", viejo, crlf=True)
        p().escribir(i.raiz, "sql")
        nuevo = i.ruta("sql").read_bytes().decode("utf-8")
        assert bloque(nuevo, "identidad") == "Mía.\n" and "instancia:limites" in nuevo and "\r" not in nuevo
        assert p().revisar(i.raiz, "sql").codigo == "ok"


def test_escribir_nunca_pisa_un_writer_editado_o_ajeno():
    with Instancia() as i:
        for texto in (p().generar("sql").replace("Nunca reviertas", "Revierte", 1), "---\nname: writer-sql\n---\nA mano.\n"):
            ruta = i.poner("sql", texto)
            try:
                p().escribir(i.raiz, "sql")
            except ValueError:
                pass
            else:
                raise AssertionError("pisó un writer %s" % p().revisar(i.raiz, "sql").codigo)
            assert ruta.read_bytes() == texto.encode("utf-8")


def sha(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def plantilla_ajena():
    return ("---\nname: otro-{{capa}}\ndescription: \"Otra pieza de {{capa}}.\"\nodd-ws-plantilla: 3\nodd-ws-hash: {{hash}}\n---\n"
            "Texto fijo {{otra}}.\n<!-- instancia:foco -->\nFoco por defecto de {{capa}}.\n<!-- /instancia:foco -->\nCierre fijo.\n")


def test_la_salida_del_writer_es_la_de_antes_de_generalizar():
    for capa, esperado in GOLDEN_DEL_WRITER.items():
        assert sha(p().generar(capa)) == esperado, capa


def test_armar_usa_el_mismo_mecanismo_con_otra_plantilla():
    plantilla = plantilla_ajena()
    generado = p().armar("sql", plantilla, sustituciones=(("{{otra}}", "valor"),))
    cabecera = frontmatter(generado).splitlines()
    assert "name: otro-sql" in cabecera and "odd-ws-plantilla: 3" in cabecera, cabecera
    assert "Texto fijo valor." in generado and "{{" not in generado, generado
    assert "odd-ws-hash: %s" % p().huella(generado) in cabecera
    assert p().version(plantilla) == 3
    propio = con_bloque(con_descripcion(generado, '"Mía: # propia"'), "foco", "Foco de la instancia.\n")
    regenerado = p().armar("sql", plantilla, propio, (("{{otra}}", "valor"),))
    assert bloque(regenerado, "foco") == "Foco de la instancia.\n" and descripcion(regenerado)[1] == "Mía: # propia"
    assert p().armar("sql", plantilla, regenerado, (("{{otra}}", "valor"),)) == regenerado
    assert p().huella(con_bloque(generado, "foco", "otra cosa\n")) == p().huella(generado)


def test_una_plantilla_con_crlf_y_bom_sale_igual_que_con_lf():
    ajena = plantilla_ajena()
    sucia = "﻿" + ajena.replace("\n", "\r\n")
    assert p().armar("sql", sucia) == p().armar("sql", ajena) and "\r" not in p().armar("sql", sucia)
    propia = p().leer_plantilla()
    assert p().generar("sql", None, "﻿" + propia.replace("\n", "\r\n")) == p().generar("sql")


def test_armar_rechaza_una_capa_invalida_y_bloques_mal_formados():
    for capa in ("SQL", "c_sharp", "-web", "", "a/b", None):
        try:
            p().armar(capa, plantilla_ajena())
        except ValueError:
            continue
        raise AssertionError("armó con la capa %r" % (capa,))
    for roto in (plantilla_ajena().replace("<!-- /instancia:foco -->\n", "", 1),):
        try:
            p().armar("sql", roto)
        except ValueError:
            continue
        raise AssertionError("armó una plantilla con bloques mal formados")
    try:
        p().armar("sql", plantilla_ajena(), p().armar("sql", plantilla_ajena()).replace("<!-- /instancia:foco -->\n", "", 1))
    except ValueError:
        return
    raise AssertionError("armó sobre una instancia con bloques mal formados")


def test_leer_plantilla_acepta_otra_ruta_y_la_por_defecto_sigue_siendo_la_del_writer():
    assert p().leer_plantilla() == p().leer_plantilla(p().RUTA)
    with Instancia() as i:
        ruta = i.raiz / "otra.md"
        ruta.write_bytes(b"\xef\xbb\xbfuno\r\ndos\r\n")
        assert p().leer_plantilla(ruta) == "uno\ndos\n"


def registro():
    return importlib.import_module("odd_ws.hosts")


def marcadores_de(nombre):
    return set(MARCADOR_DE_HOST.findall(p().leer_plantilla(PLUGIN / "plantillas" / nombre)))


def test_las_frases_de_claude_code_de_las_plantillas_de_agentes_son_marcadores_de_host():
    for nombre in PLANTILLAS_DE_AGENTES:
        texto = p().leer_plantilla(PLUGIN / "plantillas" / nombre)
        assert marcadores_de(nombre), nombre
        for frase in FRASES_DE_CLAUDE_CODE:
            assert frase not in texto, (nombre, frase)


def test_cada_host_resuelve_todos_los_marcadores_de_las_plantillas_y_ninguno_mas():
    marcadores = set().union(*(marcadores_de(nombre) for nombre in PLANTILLAS_DE_AGENTES))
    assert registro().FUENTE == "claude-code"
    for host in registro().NOMBRES:
        assert {marca for marca, _ in p().textos(host)} == marcadores, host
    assert p().textos() == p().textos(registro().FUENTE)


def test_generar_sin_host_es_el_de_claude_code_y_no_cambia_la_salida():
    for capa, esperado in GOLDEN_DEL_WRITER.items():
        assert p().generar(capa, host="claude-code") == p().generar(capa), capa
        assert sha(p().generar(capa, host="claude-code")) == esperado, capa


def test_generar_para_codex_cambia_solo_los_marcadores_y_conserva_lo_de_la_instancia():
    for capa in CAPAS:
        claude, codex = p().generar(capa), p().generar(capa, host="codex")
        assert "{{" not in codex and "}}" not in codex, re.findall(r"\{\{[^}]*\}\}", codex)
        sin_hash = lambda texto: re.sub(r"(?m)^odd-ws-hash: .*$", "odd-ws-hash:", frontmatter(texto))
        assert sin_hash(codex) == sin_hash(claude), capa
        assert "odd-ws-hash: %s" % p().huella(codex) in frontmatter(codex).splitlines()
        for frase in FRASES_DE_CLAUDE_CODE:
            assert frase not in codex, (capa, frase)
        for frase in ("apply_patch", "PowerShell", "por la shell", "bitácora", "SKILL.md"):
            assert frase in codex, (capa, frase)
        for nombre in BLOQUES:
            assert bloque(codex, nombre) == bloque(claude, nombre), (capa, nombre)
        propio = con_bloque(con_descripcion(claude, '"Mía: # propia"'), "limites", "- Límite propio.\n")
        derivado = p().generar(capa, propio, host="codex")
        assert bloque(derivado, "limites") == "- Límite propio.\n" and descripcion(derivado)[1] == "Mía: # propia"
        assert p().huella(derivado) == p().huella(codex), capa


def test_generar_para_pi_cambia_solo_los_marcadores_y_conserva_lo_de_la_instancia():
    for capa in CAPAS:
        claude, pi = p().generar(capa), p().generar(capa, host="pi")
        assert "{{" not in pi and "}}" not in pi, re.findall(r"\{\{[^}]*\}\}", pi)
        sin_hash = lambda texto: re.sub(r"(?m)^odd-ws-hash: .*$", "odd-ws-hash:", frontmatter(texto))
        assert sin_hash(pi) == sin_hash(claude), capa
        assert "odd-ws-hash: %s" % p().huella(pi) in frontmatter(pi).splitlines()
        for frase in FRASES_DE_CLAUDE_CODE + ("apply_patch", "PowerShell", "herramienta de shell"):
            assert frase not in pi, (capa, frase)
        for frase in ("`edit` o `write`", "`bash` (en Windows corre Git Bash)", "por `bash`", "bitácora", "con `read`", "SKILL.md"):
            assert frase in pi, (capa, frase)
        for nombre in BLOQUES:
            assert bloque(pi, nombre) == bloque(claude, nombre), (capa, nombre)
        propio = con_bloque(con_descripcion(claude, '"Mía: # propia"'), "limites", "- Límite propio.\n")
        derivado = p().generar(capa, propio, host="pi")
        assert bloque(derivado, "limites") == "- Límite propio.\n" and descripcion(derivado)[1] == "Mía: # propia"
        assert p().huella(derivado) == p().huella(pi), capa


def test_un_host_desconocido_no_se_arma():
    for host in ("gemini", "", None, "Codex", "claude_code", "Pi", "gentle-shell"):
        try:
            p().generar("sql", host=host)
        except ValueError as error:
            assert "host" in str(error), (host, error)
            continue
        raise AssertionError("armó con el host %r" % (host,))


def test_agente_lee_lo_que_declara_el_md_armado():
    generado = p().generar("sql")
    agente = p().agente(generado)
    assert agente.nombre == "writer-sql"
    assert agente.descripcion == descripcion(generado)[1]
    assert agente.herramientas == ("Read", "Glob", "Grep", "Edit", "Write", "Bash")
    assert agente.skills == ("criterios", "capa-sql")
    assert agente.version == p().version()
    assert agente.instrucciones.startswith("**Arranque, antes que nada.**"), agente.instrucciones[:80]
    assert "<!--" not in agente.instrucciones and "Lo genera odd-ws" not in agente.instrucciones
    assert "Eres el writer de la capa `sql`" in agente.instrucciones and writer_stop.PLANTILLA in agente.instrucciones
    assert agente.instrucciones == agente.instrucciones.strip()
    propio = con_bloque(generado, "identidad", "<!-- nota propia -->\nOtra identidad.\n")
    assert "<!-- nota propia -->\nOtra identidad." in p().agente(propio).instrucciones


def test_agente_sin_lo_que_el_frontmatter_no_declara():
    agente = p().agente("---\nname: otro\n---\nTexto.\n")
    assert agente == p().Agente(nombre="otro", descripcion=None, herramientas=(), skills=(), version=None, instrucciones="Texto.")


def test_el_writer_sin_capa_sale_de_su_plantilla_en_cada_host_con_el_cierre_de_la_compuerta_y_los_textos_del_host():
    for host, frases in TEXTOS_DEL_SIN_CAPA_POR_HOST.items():
        generado = p().generar(convencion.CAPA_SIN_CAPA, host=host)
        cabecera = frontmatter(generado).splitlines()
        assert "name: writer-sin-capa" in cabecera and "odd-ws-plantilla: 5" in cabecera, (host, cabecera)
        assert "odd-ws-hash: %s" % p().huella(generado) in cabecera, host
        assert "{{" not in generado and "}}" not in generado, (host, re.findall(r"\{\{[^}]*\}\}", generado))
        assert writer_stop.PLANTILLA in generado, host
        assert verificar_capa.skills_del_frontmatter(generado) == ["criterios"], host
        assert "capa-sin-capa" not in generado and "writer-<capa>" in generado, host
        agente = p().agente(generado)
        assert agente.nombre == "writer-sin-capa" and agente.herramientas == ("Read", "Glob", "Grep", "Edit", "Write", "Bash"), agente
        for frase in frases:
            assert frase in generado, (host, frase)
        for otro, ajenas in TEXTOS_DEL_SIN_CAPA_POR_HOST.items():
            for frase in ajenas if otro != host else ():
                assert frase not in generado or frase in frases, (host, otro, frase)
    texto = (PLUGIN / "plantillas" / "writer-generico.md").read_text(encoding="utf-8")
    assert "{{resultado}}" in texto and "estado: ok | partial | blocked" not in texto, "sin copia del cierre: una sola fuente"


def test_el_writer_sin_capa_conserva_lo_de_la_instancia_y_su_version_es_la_de_su_plantilla():
    generado = p().generar(convencion.CAPA_SIN_CAPA)
    assert bloque(generado, "limites") == "" and bloque(generado, "verificacion") == ""
    propio = con_bloque(con_descripcion(generado, '"Mía: # propia"'), "verificacion", "- `npm run lint`\n")
    for host in TEXTOS_DEL_SIN_CAPA_POR_HOST:
        derivado = p().generar(convencion.CAPA_SIN_CAPA, propio, host=host)
        assert bloque(derivado, "verificacion") == "- `npm run lint`\n" and descripcion(derivado)[1] == "Mía: # propia", host
    assert p().generar(convencion.CAPA_SIN_CAPA, p().generar(convencion.CAPA_SIN_CAPA, propio)) == p().generar(convencion.CAPA_SIN_CAPA, propio)
    assert p().version_de(convencion.CAPA_SIN_CAPA) == 5 and p().version_de("sql") == p().version() == 6
    with Instancia() as i:
        assert p().revisar(i.raiz, convencion.CAPA_SIN_CAPA).codigo == "falta"
        ruta = p().escribir(i.raiz, convencion.CAPA_SIN_CAPA)
        assert ruta == i.raiz / convencion.WRITER_SIN_CAPA and ruta.read_bytes() == generado.encode("utf-8")
        assert p().revisar(i.raiz, convencion.CAPA_SIN_CAPA) == p().Revision("ok", 5)
        i.poner(convencion.CAPA_SIN_CAPA, generado.replace("Nunca reviertas", "Revierte", 1))
        assert p().revisar(i.raiz, convencion.CAPA_SIN_CAPA).codigo == "editado"
        i.poner(convencion.CAPA_SIN_CAPA, p().generar(convencion.CAPA_SIN_CAPA, plantilla=plantilla_vieja()))
        assert p().revisar(i.raiz, convencion.CAPA_SIN_CAPA) == p().Revision("atrasado", 0)
        p().escribir(i.raiz, convencion.CAPA_SIN_CAPA)
        assert p().revisar(i.raiz, convencion.CAPA_SIN_CAPA) == p().Revision("ok", 5)


def test_la_unica_correccion_pide_el_presupuesto_antes_de_editar_en_cada_writer_y_cada_host():
    for capa in ("sql", convencion.CAPA_SIN_CAPA):
        for host in TEXTOS_DEL_SIN_CAPA_POR_HOST:
            generado = p().generar(capa, host=host)
            seccion = " ".join(generado.split("## Tu única corrección", 1)[1].split("\n## ", 1)[0].split())
            primero, despues = seccion.find("1. **Primero declaras el presupuesto**"), seccion.find("2. **Después editas**")
            assert -1 < primero < despues, (capa, host, seccion)
            assert "antes del primer" in seccion and "recién en el cierre, no vale" in seccion, (capa, host, seccion)
            cierre = " ".join(generado.split("## Cómo cierras", 1)[1].split())
            assert "`presupuesto`: la línea que declaraste antes de editar" in cierre, (capa, host)


RENOMBRE_EN_LOS_LIMITES = ("- **Un renombre no lo haces tú.** Si un chequeo te pide renombrar o mover un archivo, no reintentes: el guard "
                           "no te deja (ni `git mv` ni `mv`). Cierras con `estado: partial` y nombras el renombre (de → a), para que "
                           "lo haga el orquestador.")
SCRATCH_EN_LOS_LIMITES = ("- **Tu scratch** (copias, salidas, pruebas a mano) va %s, nunca dentro de un repo. Ahí el guard te deja "
                          "borrarlo en recursivo con la ruta absoluta escrita literal, sin variables; en la raíz del temp del sistema "
                          "no, y la limpieza le queda al usuario.")
SCRATCH_POR_HOST = {
    "claude-code": ("en el scratchpad de tu sesión, que ya está bajo `%TEMP%\\claude` (en macOS, `/tmp/claude-<uid>`; en Linux, "
                    "`claude-<uid>` dentro del temp del sistema)"),
    "codex": ("en una carpeta nueva bajo `%TEMP%\\claude` (en macOS, `/tmp/claude-<uid>`; en Linux, `claude-<uid>` dentro del temp "
              "del sistema), por ejemplo `%TEMP%\\claude\\writer-{capa}-<fecha y hora>`"),
}
SCRATCH_POR_HOST["pi"] = SCRATCH_POR_HOST["codex"]


def test_tus_limites_dicen_que_un_renombre_no_se_reintenta_y_donde_va_el_scratch_en_cada_writer_y_cada_host():
    for capa in ("sql", "x-y-1", convencion.CAPA_SIN_CAPA):
        for host in TEXTOS_DEL_SIN_CAPA_POR_HOST:
            generado = p().generar(capa, host=host)
            limites = generado.split("## Tus límites\n", 1)[1].split("\n<!-- instancia:limites -->", 1)[0]
            vinetas = [" ".join(v.split()) for v in ("\n" + limites).split("\n- ")[1:]]
            renombre, scratch = RENOMBRE_EN_LOS_LIMITES[2:], (SCRATCH_EN_LOS_LIMITES % SCRATCH_POR_HOST[host].format(capa=capa))[2:]
            assert renombre in vinetas and scratch in vinetas, (capa, host, vinetas)
            assert vinetas[-1] == scratch, "el scratch cierra los límites del plugin, antes de los de la instancia: %r" % vinetas


def test_la_carpeta_de_ejemplo_del_scratch_es_donde_el_guard_deja_borrar_y_la_raiz_del_temp_no():
    import guard_comandos
    from odd_ws import comun
    for host in ("codex", "pi"):
        texto = importlib.import_module("odd_ws.hosts." + host).TEXTOS["{{host:scratch}}"]
        assert "por ejemplo `%TEMP%\\claude\\writer-{{capa}}-<fecha y hora>`" in texto, (host, texto)
    ejemplo = re.search(r"por ejemplo `([^`]+)`", texto).group(1).replace("{{capa}}", "sql")
    if os.name == "nt":
        temp = "C:\\Users\\beto\\AppData\\Local\\Temp"
        entorno = {"TEMP": temp, "SYSTEMROOT": "C:\\Windows"}
        carpeta = ejemplo.replace("%TEMP%", temp).replace("<fecha y hora>", "20261208-0130")
        raiz_del_temp = temp + "\\writer-sql-20261208-0130"
    else:
        temp = "/datos/beto/tmp"
        entorno = {"TMPDIR": temp}
        scratch = comun.carpeta_scratch(entorno)
        carpeta = scratch + "/writer-sql-20261208-0130"
        raiz_del_temp = temp + "/writer-sql-20261208-0130"
    assert os.path.dirname(carpeta.replace("\\", "/")) == comun.carpeta_scratch(entorno).replace("\\", "/"), (carpeta, entorno)
    for comando, herramienta in (("rm -rf %s", "Bash"), ("Remove-Item -Recurse -Force %s", "PowerShell")):
        assert guard_comandos.analizar(comando % carpeta.replace("\\", "/"), None, entorno, herramienta=herramienta)[0] is None, comando
        assert guard_comandos.analizar(comando % raiz_del_temp.replace("\\", "/"), None, entorno, herramienta=herramienta)[0] == "block"
        variable = "$TMPDIR/claude/x" if os.name != "nt" else "$env:TEMP/claude/x"
        assert guard_comandos.analizar(comando % variable, None, entorno, herramienta=herramienta)[0] == "block", "sin variables"


def test_cambiar_el_writer_sin_capa_obliga_a_subir_su_version():
    version = p().version_de(convencion.CAPA_SIN_CAPA)
    huella = sha(p().generar(convencion.CAPA_SIN_CAPA))
    if version not in HUELLAS_DEL_SIN_CAPA_POR_VERSION:
        raise AssertionError("anota %d: %r en HUELLAS_DEL_SIN_CAPA_POR_VERSION" % (version, huella))
    assert HUELLAS_DEL_SIN_CAPA_POR_VERSION[version] == huella, (
        "lo generado cambió: sube odd-ws-plantilla en plugin/plantillas/writer-generico.md y anota %d: %r en "
        "HUELLAS_DEL_SIN_CAPA_POR_VERSION" % (version + 1, huella))


def test_la_compuerta_de_cierre_frena_al_writer_sin_capa_como_a_un_writer_de_capa():
    with Instancia() as i:
        config = {"schema_version": 1, "repos": {}, "layers": {"sql": {"extensions": [".sql"]}}}
        (i.raiz / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        notas = i.raiz / "notas.md"
        notas.write_text("x\n", encoding="utf-8")
        trans = i.raiz / "agent.jsonl"
        uso = {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "t", "name": "Edit", "input": {"file_path": str(notas)}}]}}
        trans.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "x"}}) + "\n" + json.dumps(uso) + "\n",
                         encoding="utf-8")

        def cierre(agente, id_agente, mensaje="Listo, sin el bloque."):
            evento = {"hook_event_name": "SubagentStop", "session_id": "s1", "agent_id": id_agente, "agent_type": agente,
                      "agent_transcript_path": str(trans), "last_assistant_message": mensaje, "stop_hook_active": False,
                      "cwd": str(i.raiz)}
            return writer_stop.correr(json.dumps(evento), raiz=str(i.raiz))

        sin_capa, de_capa = cierre("writer-sin-capa", "g1"), cierre("writer-sql", "w1")
        assert sin_capa[0] == 0 and json.loads(sin_capa[1])["decision"] == "block", sin_capa
        assert sin_capa == de_capa, (sin_capa, de_capa)
        assert "## Resultado" in json.loads(sin_capa[1])["reason"], sin_capa
        estado = json.loads((i.raiz / convencion.ESTADO_WRITERS / "s1" / "g1.json").read_text(encoding="utf-8"))
        assert estado["agent_type"] == "writer-sin-capa" and estado["archivos"] == [str(notas)], estado
        assert cierre("revisor-sin-capa", "r1") == (0, "", b""), "un agente que no es writer no pasa por la compuerta"


def test_los_writers_de_capa_siguen_en_la_v6_de_writer_md_byte_a_byte_en_cada_host():
    assert p().version() == 6 and p().RUTA.name == "writer.md"
    for capa, esperado in GOLDEN_DEL_WRITER.items():
        assert sha(p().generar(capa)) == esperado, capa
        for host in TEXTOS_DEL_SIN_CAPA_POR_HOST:
            assert "odd-ws-plantilla: 6" in frontmatter(p().generar(capa, host=host)).splitlines(), (capa, host)
            assert "capa-%s" % capa in p().generar(capa, host=host), (capa, host)


def test_un_writer_sin_el_si_al_diseno_no_arranca_en_cada_host():
    for capa in ("sql", convencion.CAPA_SIN_CAPA):
        for host in TEXTOS_DEL_SIN_CAPA_POR_HOST:
            texto = " ".join(p().generar(capa, host=host).split())
            for pedazo in ("el sí al diseño que implementas (`Diseño aprobado: «<frase>» (<hora>)`)",
                           "Sin esa línea no arrancas: cierras con `estado: blocked`, la regla `sin diseño aprobado` y "
                           "`arbol: sin cambios`."):
                assert pedazo in texto, (capa, host, pedazo)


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
