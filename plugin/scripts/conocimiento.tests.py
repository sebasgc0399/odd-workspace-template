import contextlib
import hashlib
import importlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI / "conocimiento.py"
sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True

HOY = date(2026, 10, 30)

from odd_ws import casa_de_pruebas  # noqa: E402


def m():
    return importlib.import_module("conocimiento")


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def _borrar_arbol(ruta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(ruta, onexc=_forzar_borrado)
    else:
        shutil.rmtree(ruta, onerror=_forzar_borrado)


def escribir(raiz, archivos):
    for rel, contenido in archivos.items():
        ruta = Path(raiz) / rel
        if contenido is None:
            ruta.unlink()
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8", newline="\n")


def config_de(knowledge):
    config = {"schema_version": 1, "layers": {"x": {"extensions": [".x"]}}}
    if knowledge is not None:
        config["knowledge"] = knowledge
    return config


def git_en(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class Arbol:
    def __init__(self, archivos=None, knowledge=None, git=False, subcarpeta=None, config=None):
        self.archivos = archivos or {}
        self.knowledge = knowledge
        self.git = git
        self.subcarpeta = subcarpeta
        self.config = config

    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="conocimiento-"))
        casa_de_pruebas.casa()
        self.previo = dict(os.environ)
        for clave in [c for c in os.environ if c.startswith("GIT_")]:
            del os.environ[clave]
        vacio = self.base / "gitconfig-vacio"
        vacio.write_text("", encoding="utf-8")
        os.environ.update({
            "GIT_CONFIG_GLOBAL": str(vacio), "GIT_CONFIG_SYSTEM": str(vacio), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": str(self.base),
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
        })
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.raiz = self.repo / self.subcarpeta if self.subcarpeta else self.repo
        self.raiz.mkdir(parents=True, exist_ok=True)
        datos = self.config if self.config is not None else config_de(self.knowledge)
        (self.raiz / "workspace.config.json").write_text(datos if isinstance(datos, str) else json.dumps(datos), encoding="utf-8")
        casa_de_pruebas.aceptar(self.raiz)
        escribir(self.raiz, self.archivos)
        if self.git:
            git_en(self.repo, "init", "-q", "-b", "main")
        return self

    def escribir(self, archivos):
        escribir(self.raiz, archivos)

    def commitear(self):
        git_en(self.repo, "add", "-A")
        git_en(self.repo, "commit", "-q", "-m", "base")

    def ctx(self, hoy=HOY):
        return m().contexto_de(self.raiz, hoy)

    def entorno(self):
        entorno = {c: v for c, v in os.environ.items() if c not in ("PYTHONIOENCODING", "PYTHONUTF8", "CLAUDE_PROJECT_DIR")}
        return entorno

    def cli(self, *args, cwd=None):
        completado = subprocess.run(
            [sys.executable, "-B", "-W", "error", str(SCRIPT), *args],
            cwd=cwd or self.raiz, capture_output=True, env=self.entorno(), timeout=120,
        )
        return completado.returncode, completado.stdout.decode("utf-8"), completado.stderr.decode("utf-8")

    def instantanea(self):
        resumen = {}
        for ruta in sorted(self.base.rglob("*")):
            if ".git" in ruta.relative_to(self.base).parts:
                continue
            resumen[ruta.relative_to(self.base).as_posix()] = hashlib.sha256(ruta.read_bytes()).hexdigest() if ruta.is_file() else "<dir>"
        return resumen

    def __exit__(self, *_):
        os.environ.clear()
        os.environ.update(self.previo)
        _borrar_arbol(self.base)


def pares(hallazgos):
    return [(h.sev, h.texto) for h in hallazgos]


def correr_main(arbol, *args, entorno=None):
    salida, error = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
        codigo = m().main(list(args), entorno if entorno is not None else {}, str(arbol.raiz))
    return codigo, salida.getvalue(), error.getvalue()


def test_hallazgo_guarda_severidad_texto_y_arreglo():
    h = m().Hallazgo(m().WARN, "algo", "arreglo")
    assert (h.sev, h.texto, h.arreglo) == ("warn", "algo", "arreglo"), h
    assert m().Hallazgo(m().FAIL, "x").arreglo is None
    assert (m().FAIL, m().WARN, m().INFO, m().NOAPLICA) == ("FAIL", "warn", "info", "n/a")


def test_slug_estilo_github_sin_colapsar_espacios_y_con_acentos():
    casos = [
        ("Ejecución", "ejecución"),
        ("Jerarquía de configuración", "jerarquía-de-configuración"),
        ("El modelo: a = b, no c", "el-modelo-a--b-no-c"),
        ("ADR-003 — Título largo", "adr-003--título-largo"),
        ("2. Ciclo: `Alfa_Beta` + `Gamma`", "2-ciclo-alfa_beta--gamma"),
        ("Catálogo (orquestador `fn_uno`)", "catálogo-orquestador-fn_uno"),
        ("  Con bordes  ", "con-bordes"),
    ]
    for titulo, ancla in casos:
        assert m().slug(titulo) == ancla, (titulo, m().slug(titulo), ancla)


def test_frontmatter_lee_campos_y_descarta_comentarios():
    with Arbol() as a:
        a.escribir({
            "ok.md": "---\nrol: resumen\nverificado: 2026-10-01 # revisado a mano\n---\n# T\n",
            "sin.md": "# sin\n",
            "abierto.md": "---\nrol: resumen\n# nunca cierra\n",
            "bom.md": "﻿---\nrol: autoritativo\n---\n",
        })
        assert m().frontmatter(a.raiz / "ok.md") == {"rol": "resumen", "verificado": "2026-10-01"}
        assert m().frontmatter(a.raiz / "sin.md") is None
        assert m().frontmatter(a.raiz / "abierto.md") is None
        assert m().frontmatter(a.raiz / "bom.md") == {"rol": "autoritativo"}


def test_contexto_toma_la_config_y_sus_valores_por_defecto():
    with Arbol() as a:
        c = a.ctx()
        assert (c.docs, c.indice, c.tope, c.escaneo, c.cantidades) == (None, "CLAUDE.md", 200, [], []), vars(c)
        assert Path(c.raiz) == a.raiz and c.hoy == HOY
    cfg = {"docs": "notas", "index": "LEEME.md", "index_max_lines": 7, "scan": ["x/*.md"], "quantities": ["tablas"]}
    with Arbol(knowledge=cfg) as a:
        c = a.ctx()
        assert (c.docs, c.indice, c.tope, c.escaneo, c.cantidades) == ("notas", "LEEME.md", 7, ["x/*.md"], ["tablas"])


def test_indexados_un_doc_no_nombrado_en_el_indice_es_warn_con_arreglo():
    with Arbol({"CLAUDE.md": "- [a](docs/a.md) y la letra b suelta\n", "docs/a.md": "# A\n", "docs/b.md": "# B\n", "docs/README.md": "# r\n", "docs/sub/c.md": "# C\n"}, {"docs": "docs"}) as a:
        hs = m().chequear_indexados(a.ctx())
        assert pares(hs) == [("warn", "docs/b.md no está linkeado desde CLAUDE.md")], pares(hs)
        assert hs[0].arreglo == "agregarlo al índice (CLAUDE.md)", hs[0].arreglo


def test_indexados_respeta_el_indice_y_la_carpeta_de_la_config():
    archivos = {"LEEME.md": "ver a.md\n", "notas/dom/a.md": "# A\n", "notas/dom/b.md": "# B\n", "CLAUDE.md": "b.md\n"}
    with Arbol(archivos, {"docs": "notas/dom", "index": "LEEME.md"}) as a:
        hs = m().chequear_indexados(a.ctx())
        assert pares(hs) == [("warn", "notas/dom/b.md no está linkeado desde LEEME.md")], pares(hs)
        assert hs[0].arreglo == "agregarlo al índice (LEEME.md)"


def test_indexados_sin_el_indice_es_fail():
    with Arbol({"docs/a.md": "# A\n"}, {"docs": "docs"}) as a:
        assert pares(m().chequear_indexados(a.ctx())) == [("FAIL", "no existe CLAUDE.md en la raíz")]


def test_indexados_sin_docs_no_aplica_y_con_carpeta_inexistente_es_fail():
    with Arbol({"CLAUDE.md": "x\n"}) as a:
        assert pares(m().chequear_indexados(a.ctx())) == [("n/a", "sin knowledge.docs en la config")]
    with Arbol({"CLAUDE.md": "x\n"}, {"docs": "no-existe"}) as a:
        hs = m().chequear_indexados(a.ctx())
        assert pares(hs) == [("FAIL", "knowledge.docs 'no-existe' no es una carpeta")], pares(hs)
        assert hs[0].arreglo == "crear la carpeta o corregir knowledge.docs en workspace.config.json"


def test_links_rotos_son_fail_incluso_desde_archivos_extra_y_hondos():
    archivos = {
        "CLAUDE.md": "[a](docs/a.md) y [roto](docs/no-existe.md)\n",
        "docs/a.md": "[b](b.md) [b con ancla](b.md#x) [roto](nada.md) [con ancla](c.md#a) [web](https://example.org/x/y.md) [mail](mailto:a@b.md) [unidad](C:/no-existe/zz.md)\n",
        "docs/b.md": "# B\n",
        "notas/x.md": "[roto](../docs/fantasma.md)\n",
        "notas/hondo/uno/y.md": "[ok](../../../docs/a.md) [roto](../../../docs/tampoco.md)\n",
        "suelto.md": "[roto](nada.md)\n",
        "LEEME.md": "[ok](CLAUDE.md)\n",
        "lib/codigo.py": "# [roto](nada.md)\n",
    }
    with Arbol(archivos, {"docs": "docs", "scan": ["notas/**/*.md", "LEEME.md"]}) as a:
        hs = m().chequear_links(a.ctx())
    quiero = {
        "CLAUDE.md -> docs/no-existe.md",
        "docs/a.md -> nada.md",
        "docs/a.md -> c.md",
        "docs/a.md -> C:/no-existe/zz.md",
        "notas/x.md -> ../docs/fantasma.md",
        "notas/hondo/uno/y.md -> ../../../docs/tampoco.md",
    }
    assert {h.texto.replace(" (destino inexistente)", "") for h in hs} == quiero, pares(hs)
    assert len(hs) == 6 and all(h.sev == "FAIL" and h.texto.endswith("(destino inexistente)") for h in hs), pares(hs)
    assert all(h.arreglo == "corregir la ruta o crear el destino" for h in hs)


def test_links_solo_con_el_indice_cuando_no_hay_docs_ni_scan():
    with Arbol({"CLAUDE.md": "[roto](nada.md) [ok](otro.md)\n", "otro.md": "x\n"}) as a:
        assert pares(m().chequear_links(a.ctx())) == [("FAIL", "CLAUDE.md -> nada.md (destino inexistente)")]


def test_links_no_repite_un_archivo_que_entra_por_dos_caminos():
    with Arbol({"CLAUDE.md": "x\n", "docs/a.md": "[roto](nada.md)\n"}, {"docs": "docs", "scan": ["docs/*.md", "**/*.md"]}) as a:
        assert len(m().chequear_links(a.ctx())) == 1


def test_links_scan_ignora_git_y_node_modules():
    archivos = {"CLAUDE.md": "x\n", "node_modules/p/a.md": "[roto](nada.md)\n", ".git/b.md": "[roto](nada.md)\n", "ok/c.md": "[ok](../CLAUDE.md)\n"}
    with Arbol(archivos, {"scan": ["**/*.md"]}) as a:
        assert m().chequear_links(a.ctx()) == []


def test_links_scan_acepta_un_archivo_literal_y_una_carpeta_inexistente():
    with Arbol({"CLAUDE.md": "x\n", "uno.md": "[roto](nada.md)\n"}, {"scan": ["uno.md", "no/existe/*.md"]}) as a:
        assert pares(m().chequear_links(a.ctx())) == [("FAIL", "uno.md -> nada.md (destino inexistente)")]


def test_links_scan_no_distingue_mayusculas_como_el_resto_de_los_globs():
    if os.name != "nt":
        return
    with Arbol({"CLAUDE.md": "x\n", "Notas/Uno.MD": "[roto](nada.md)\n"}, {"scan": ["notas/*.md"]}) as a:
        assert len(m().chequear_links(a.ctx())) == 1


def test_links_usan_la_regla_compartida_y_siguen_mirando_solo_los_md_sin_angulares():
    enlaces = importlib.import_module("odd_ws.enlaces")
    assert (m().LINK_MD_RE, m().ESQUEMA_RE, m().existe, m().resolver) == (enlaces.LINK_MD_RE, enlaces.ESQUEMA_RE, enlaces.existe, enlaces.resolver)
    archivos = {"CLAUDE.md": "[a](<no existe.md>) [b](falta.txt) [c](carpeta-que-falta/) [d](nada.md) [e](#arriba)\n"}
    with Arbol(archivos) as a:
        assert pares(m().chequear_links(a.ctx())) == [("FAIL", "CLAUDE.md -> nada.md (destino inexistente)")]


def test_anclas_rotas_son_warn_y_las_sanas_no():
    archivos = {
        "CLAUDE.md": "[b](docs/b.md#ejecución)\n",
        "docs/a.md": (
            "[ok](b.md#ejecución) [ok2](b.md#adr-003--título-largo) [mayus](b.md#Ejecución) [html](b.md#r-03) "
            "[html rota](b.md#r-99) [rota](b.md#no-existe) [archivo muerto](c.md#x) [mismo doc](#nada)\n"
        ),
        "docs/b.md": '# Ejecución\n\n## ADR-003 — Título largo\n\n<a id="r-03"></a>\n### R-03 · Decisión\n',
    }
    with Arbol(archivos, {"docs": "docs"}) as a:
        hs = m().chequear_anclas(a.ctx())
    assert sorted(h.texto for h in hs) == ["docs/a.md -> b.md#no-existe (sección inexistente)", "docs/a.md -> b.md#r-99 (sección inexistente)"], pares(hs)
    assert all(h.sev == "warn" and h.arreglo == "revisar el título de la sección destino" for h in hs)


def test_anclas_desde_el_indice_y_los_archivos_extra():
    archivos = {
        "CLAUDE.md": "[x](notas/n.md#no)\n",
        "notas/n.md": "# Sí\n[y](../CLAUDE.md#nada)\n",
    }
    with Arbol(archivos, {"scan": ["notas/*.md"]}) as a:
        hs = m().chequear_anclas(a.ctx())
    assert sorted(h.texto for h in hs) == ["CLAUDE.md -> notas/n.md#no (sección inexistente)", "notas/n.md -> ../CLAUDE.md#nada (sección inexistente)"], pares(hs)


def test_anclas_acepta_el_id_y_name_html_con_comillas_simples_y_dobles():
    archivos = {
        "CLAUDE.md": "[a](x.md#uno) [b](x.md#dos) [d](x.md#cuatro)\n",
        "x.md": "<a id='uno'></a> <a class=\"k\" name=\"dos\"></a>\n",
    }
    with Arbol(archivos) as a:
        hs = m().chequear_anclas(a.ctx())
    assert [h.texto for h in hs] == ["CLAUDE.md -> x.md#cuatro (sección inexistente)"], pares(hs)


def _arbol_de_cifras():
    return {
        "CLAUDE.md": "[m](docs/a.md#catálogo-de-25-módulos)\n",
        "AAA/z.md": "[m](../docs/a.md#catálogo-de-25-módulos)\n",
        "notas/r.md": "[m](../docs/a.md#Catálogo-de-25-módulos) y otra vez [m](../docs/a.md#catálogo-de-25-módulos)\n",
        "notas/hondo/p.md": "[c](../../docs/a.md#contrato-de-3-capas)\n",
        "docs/a.md": (
            "# Visión de 8 módulos\n\n## Catálogo de 25 módulos\n\n## Contrato de 3 capas\n\nVer [arriba](#contrato-de-3-capas).\n\n"
            "### 7 TABLAS sueltas\n\n## 2. Ciclo de vida\n\n## Frente 4\n\n##### 9 tablas en un nivel que no se mira\n"
        ),
    }


def test_cifras_en_headings_cuenta_links_entrantes_de_todas_partes():
    knowledge = {"docs": "docs", "scan": ["notas/**/*.md", "AAA/*.md"], "quantities": ["módulos", "tablas", "capas"]}
    with Arbol(_arbol_de_cifras(), knowledge) as a:
        hs = m().chequear_cifras_en_headings(a.ctx())
    avisos = {h.texto: h for h in hs if h.sev == "warn"}
    clave1 = "a.md: heading con cantidad '25 módulos' y 4 link(s) entrante(s) -- corregir la cifra rompe el ancla"
    clave2 = "a.md: heading con cantidad '3 capas' y 2 link(s) entrante(s) -- corregir la cifra rompe el ancla"
    assert set(avisos) == {clave1, clave2}, sorted(avisos)
    assert avisos[clave1].arreglo == "sacar la cifra del título y dejarla en el cuerpo (citada por AAA/z.md, CLAUDE.md, notas/r.md)", avisos[clave1].arreglo
    assert avisos[clave2].arreglo == "sacar la cifra del título y dejarla en el cuerpo (citada por docs/a.md, notas/hondo/p.md)", avisos[clave2].arreglo
    infos = [(h.sev, h.texto) for h in hs if h.sev == "info"]
    assert infos == [("info", "1 heading(s) con cantidad y CERO links entrantes -- gratis sacarles la cifra ahora")], infos
    assert len(hs) == 3


def test_cifras_en_headings_un_ordinal_o_un_vocabulario_ajeno_no_cuentan():
    archivos = {"docs/a.md": "# A\n\n## 2. Ciclo\n\n## Frente 4\n\n## 12 módulos\n"}
    with Arbol(archivos, {"docs": "docs", "quantities": ["tablas"]}) as a:
        assert m().chequear_cifras_en_headings(a.ctx()) == []
    with Arbol(archivos, {"docs": "docs", "quantities": ["módulos"]}) as a:
        assert pares(m().chequear_cifras_en_headings(a.ctx())) == [("info", "1 heading(s) con cantidad y CERO links entrantes -- gratis sacarles la cifra ahora")]


def test_cifras_en_headings_el_vocabulario_se_escapa_y_no_es_regex():
    with Arbol({"docs/a.md": "## 3 tabla.s\n\n## 4 tablaXs\n"}, {"docs": "docs", "quantities": ["tabla.s"]}) as a:
        hs = m().chequear_cifras_en_headings(a.ctx())
        assert [h.texto for h in hs] == ["1 heading(s) con cantidad y CERO links entrantes -- gratis sacarles la cifra ahora"], pares(hs)


def test_cifras_en_headings_no_aplica_sin_docs_o_sin_vocabulario():
    with Arbol({"CLAUDE.md": "x\n"}, {"quantities": ["tablas"]}) as a:
        assert pares(m().chequear_cifras_en_headings(a.ctx())) == [("n/a", "sin knowledge.docs en la config")]
    with Arbol({"docs/a.md": "## 3 tablas\n"}, {"docs": "docs"}) as a:
        assert pares(m().chequear_cifras_en_headings(a.ctx())) == [("n/a", "sin knowledge.quantities en la config")]
    with Arbol({}, {"docs": "docs", "quantities": ["tablas"]}) as a:
        hs = m().chequear_cifras_en_headings(a.ctx())
        assert pares(hs) == [("n/a", "knowledge.docs 'docs' no es una carpeta (lo reporta el chequeo de indexados)")], pares(hs)


def test_tope_del_indice_el_limite_no_es_exceso_y_uno_mas_si():
    with Arbol({"CLAUDE.md": "x\n" * 200}) as a:
        assert m().chequear_tope_del_indice(a.ctx()) == []
    with Arbol({"CLAUDE.md": "x\n" * 201}) as a:
        hs = m().chequear_tope_del_indice(a.ctx())
        assert pares(hs) == [("warn", "CLAUDE.md tiene 201 líneas (límite 200)")], pares(hs)
        assert hs[0].arreglo == "podar: mover el detalle estable a los docs y dejar solo el índice"


def test_tope_del_indice_usa_el_indice_y_el_tope_de_la_config():
    with Arbol({"LEEME.md": "x\n" * 6, "CLAUDE.md": "x\n" * 500}, {"index": "LEEME.md", "index_max_lines": 5}) as a:
        assert pares(m().chequear_tope_del_indice(a.ctx())) == [("warn", "LEEME.md tiene 6 líneas (límite 5)")]
    with Arbol({"LEEME.md": "x\n" * 5}, {"index": "LEEME.md", "index_max_lines": 5}) as a:
        assert m().chequear_tope_del_indice(a.ctx()) == []


def test_tope_del_indice_sin_indice_no_inventa_hallazgos():
    with Arbol({}) as a:
        assert m().chequear_tope_del_indice(a.ctx()) == []


def _fm(verificado, volatilidad="media", rol="resumen"):
    return f"---\nrol: {rol}\nverificado: {verificado}\nvolatilidad: {volatilidad}\n---\n# doc\n"


def _hace(dias):
    return (HOY - timedelta(days=dias)).isoformat()


def test_frescura_vence_segun_la_volatilidad_y_el_borde_no_vence():
    archivos = {
        "docs/sin-volatilidad.md": f"---\nrol: resumen\nverificado: {_hace(60)}\n---\n# doc\n",
        "docs/vencido-media.md": _fm(_hace(100)),
        "docs/borde-media.md": _fm(_hace(90)),
        "docs/vencido-alta.md": _fm(_hace(40), "alta"),
        "docs/borde-alta.md": _fm(_hace(30), "alta"),
        "docs/fresco.md": _fm(_hace(10)),
        "docs/fecha-mala.md": _fm("ayer"),
        "docs/baja.md": _fm("2000-01-01", "baja"),
        "docs/rara.md": _fm(_hace(91), "inventada"),
        "docs/con-comentario.md": f"---\nrol: autoritativo\nverificado: {_hace(5)} # revisado a mano\n---\n",
        "docs/sin-frontmatter.md": "# sin campos\n",
        "docs/sin-rol.md": "# no declara rol\n",
        "docs/rol-raro.md": _fm(_hace(5), rol="inventado"),
        "docs/README.md": "# no cuenta\n",
    }
    with Arbol(archivos, {"docs": "docs"}) as a:
        hs = m().chequear_frescura(a.ctx())
    avisos = sorted((h.texto, h.arreglo) for h in hs if h.sev == "warn")
    assert avisos == [
        ("fecha-mala.md: 'verificado: ayer' no es una fecha ISO", "usar formato YYYY-MM-DD"),
        ("rara.md sin verificar hace 91d (volatilidad inventada -> 90d)", "revisarlo contra el código y actualizar 'verificado:'"),
        ("vencido-alta.md sin verificar hace 40d (volatilidad alta -> 30d)", "revisarlo contra el código y actualizar 'verificado:'"),
        ("vencido-media.md sin verificar hace 100d (volatilidad media -> 90d)", "revisarlo contra el código y actualizar 'verificado:'"),
    ], avisos
    infos = [h.texto for h in hs if h.sev == "info"]
    assert infos == ["11/13 docs declaran 'verificado:' (opt-in)"], infos
    assert len(hs) == 5


def test_frescura_no_pide_agregar_el_frontmatter_ni_usa_roles_por_nombre():
    archivos = {"docs/glosario.md": "# g\n", "docs/flujo-x.md": "# f\n", "CLAUDE.md": "# c\n"}
    with Arbol(archivos, {"docs": "docs"}) as a:
        hs = m().chequear_frescura(a.ctx())
    assert pares(hs) == [("info", "0/2 docs declaran 'verificado:' (opt-in)")], pares(hs)
    assert all("agregar" not in (h.arreglo or "") for h in hs)


def test_frescura_usa_la_fecha_de_hoy_del_contexto():
    archivos = {"docs/a.md": _fm("2026-07-01")}
    with Arbol(archivos, {"docs": "docs"}) as a:
        assert [h for h in m().chequear_frescura(a.ctx(date(2026, 9, 28))) if h.sev == "warn"] == []
        avisos = [h.texto for h in m().chequear_frescura(a.ctx(date(2026, 9, 30))) if h.sev == "warn"]
        assert avisos == ["a.md sin verificar hace 91d (volatilidad media -> 90d)"], avisos


def test_frescura_no_aplica_sin_docs():
    with Arbol({"CLAUDE.md": "x\n"}) as a:
        assert pares(m().chequear_frescura(a.ctx())) == [("n/a", "sin knowledge.docs en la config")]


def _es_conocimiento(ruta):
    return ruta.endswith(".md")


def test_agrupar_porcelain_clasifica_cada_estado_sin_perder_la_primera_linea():
    lineas = [
        " M docs/modificado-sin-stagear.md",
        "M  docs/modificado-stageado.md",
        "AM docs/nuevo-y-editado.md",
        "T  docs/cambio-de-tipo.md",
        "?? docs/nuevo.md",
        " D docs/borrado-sin-stagear.md",
        "D  docs/borrado-stageado.md",
        "UU docs/conflicto-uu.md",
        "AA docs/conflicto-aa.md",
        "DD docs/conflicto-dd.md",
        "DU docs/conflicto-du.md",
        "UD docs/conflicto-ud.md",
        "R  docs/viejo.md -> docs/renombrado.md",
        "C  docs/origen.md -> docs/copia.md",
        " M docs/imagen.png",
        "?? docs/datos.json",
        " M otro/sin-md.txt",
    ]
    for giro in range(len(lineas)):
        orden = lineas[giro:] + lineas[:giro]
        g = m().agrupar_porcelain("\n".join(orden) + "\n", _es_conocimiento)
        assert sorted(g["modificados"]) == sorted([
            "docs/modificado-sin-stagear.md", "docs/modificado-stageado.md", "docs/nuevo-y-editado.md", "docs/cambio-de-tipo.md",
            "docs/viejo.md -> docs/renombrado.md", "docs/origen.md -> docs/copia.md",
        ]), (giro, g)
        assert g["nuevos"] == ["docs/nuevo.md"], (giro, g)
        assert sorted(g["borrados"]) == ["docs/borrado-sin-stagear.md", "docs/borrado-stageado.md"], (giro, g)
        assert sorted(g["conflictos"]) == ["docs/conflicto-aa.md", "docs/conflicto-dd.md", "docs/conflicto-du.md", "docs/conflicto-ud.md", "docs/conflicto-uu.md"], (giro, g)


def test_agrupar_porcelain_quita_las_comillas_de_cada_ruta_y_el_prefijo_de_la_instancia():
    g = m().agrupar_porcelain('R  "docs/a b.md" -> "docs/c d.md"\n?? "docs/con espacio.md"\n', _es_conocimiento)
    assert g["modificados"] == ["docs/a b.md -> docs/c d.md"] and g["nuevos"] == ["docs/con espacio.md"], g
    entrada = "?? sub/docs/a.md\n?? otro/docs/b.md\nR  sub/x.md -> otro/y.md\n M sub/docs/c.md\n"
    g = m().agrupar_porcelain(entrada, _es_conocimiento, "sub/")
    assert g == {"conflictos": [], "borrados": [], "modificados": ["docs/c.md"], "nuevos": ["docs/a.md"]}, g


def test_agrupar_porcelain_ignora_lo_que_no_es_conocimiento_y_las_lineas_vacias():
    g = m().agrupar_porcelain("\n M a.txt\n\n?? b.png\n", _es_conocimiento)
    assert g == {"conflictos": [], "borrados": [], "modificados": [], "nuevos": []}, g


def test_sin_trackear_un_arbol_limpio_no_da_hallazgos():
    archivos = {"CLAUDE.md": "# c\n", "docs/a.md": "# A\n"}
    with Arbol(archivos, {"docs": "docs"}, git=True) as a:
        a.commitear()
        assert m().chequear_sin_trackear(a.ctx()) == []


def test_sin_trackear_ve_modificados_nuevos_borrados_y_renombrados_solo_del_conocimiento():
    archivos = {
        "CLAUDE.md": "# c\n", "docs/a.md": "# A\n", "docs/d.md": "# D\n", "docs/img.png": "x",
        "notas/b.md": "# B\n", "afuera/z.md": "# Z\n",
    }
    knowledge = {"docs": "docs", "scan": ["notas/**/*.md", "nuevas/**/*.md"]}
    with Arbol(archivos, knowledge, git=True) as a:
        a.commitear()
        a.escribir({
            "docs/a.md": "# A editado\n", "docs/img.png": "y", "docs/nuevo.md": "# N\n", "docs/ñandú.md": "# Ñ\n",
            "docs/con espacio.md": "# E\n", "docs/sub/hondo.md": "# H\n", "docs/d.md": None, "nuevas/hondo/n.md": "# n\n",
            "afuera/z.md": "# Z editado\n", "afuera/nuevo.md": "# x\n",
        })
        git_en(a.repo, "mv", "notas/b.md", "notas/movido.md")
        hs = m().chequear_sin_trackear(a.ctx())
    textos = {h.texto.split(":")[0]: h for h in hs}
    assert all(h.sev == "warn" for h in hs), pares(hs)
    assert list(textos) == ["1 doc(s) BORRADOS sin commitear", "2 doc(s) MODIFICADOS sin commitear", "4 ruta(s) nuevas sin commitear"], pares(hs)
    assert hs[0].texto == "1 doc(s) BORRADOS sin commitear: docs/d.md"
    assert hs[1].texto == "2 doc(s) MODIFICADOS sin commitear: docs/a.md, notas/b.md -> notas/movido.md", hs[1].texto
    assert hs[2].texto == "4 ruta(s) nuevas sin commitear: docs/con espacio.md, docs/nuevo.md, docs/ñandú.md, nuevas/hondo/n.md", hs[2].texto
    assert hs[0].arreglo == "si el borrado es a propósito, corregir los links que lo citaban y commitearlo; si no, recuperarlo"
    assert hs[1].arreglo == "un doc ya citado y editado a medias es el estado más riesgoso: commitear o revertir antes de seguir"
    assert hs[2].arreglo == "git add + commit, o borrarlas si eran temporales"


def test_sin_trackear_lista_los_cuatro_primeros_y_cuenta_el_resto():
    with Arbol({"CLAUDE.md": "# c\n"}, {"docs": "docs"}, git=True) as a:
        a.commitear()
        a.escribir({f"docs/n{i}.md": "x\n" for i in range(6)})
        hs = m().chequear_sin_trackear(a.ctx())
        assert [h.texto for h in hs] == ["6 ruta(s) nuevas sin commitear: docs/n0.md, docs/n1.md, docs/n2.md, docs/n3.md ..."], pares(hs)


def test_sin_trackear_los_conflictos_se_nombran_aparte():
    with Arbol({"CLAUDE.md": "# c\n", "docs/a.md": "uno\n"}, {"docs": "docs"}, git=True) as a:
        a.commitear()
        git_en(a.repo, "checkout", "-q", "-b", "otra")
        a.escribir({"docs/a.md": "dos\n"})
        git_en(a.repo, "commit", "-qam", "otra")
        git_en(a.repo, "checkout", "-q", "main")
        a.escribir({"docs/a.md": "tres\n"})
        git_en(a.repo, "commit", "-qam", "main")
        subprocess.run(["git", "-C", str(a.repo), "merge", "otra"], capture_output=True)
        hs = m().chequear_sin_trackear(a.ctx())
        assert pares(hs) == [("warn", "1 doc(s) EN CONFLICTO sin resolver: docs/a.md")], pares(hs)
        assert hs[0].arreglo == "resolverlo antes de seguir: el doc tiene los marcadores del merge y no se puede commitear hasta sacarlos"


def test_sin_trackear_una_instancia_dentro_de_un_repo_mayor_ve_solo_lo_suyo():
    archivos = {"CLAUDE.md": "# c\n", "docs/a.md": "# A\n"}
    with Arbol(archivos, {"docs": "docs"}, git=True, subcarpeta="instancia") as a:
        escribir(a.repo, {"fuera.md": "x\n"})
        a.commitear()
        a.escribir({"docs/a.md": "# editado\n", "docs/nuevo.md": "# n\n"})
        escribir(a.repo, {"fuera.md": "editado\n", "docs/a.md": "# otro docs en la raíz del repo\n"})
        hs = m().chequear_sin_trackear(a.ctx())
        assert [h.texto for h in hs] == ["1 doc(s) MODIFICADOS sin commitear: docs/a.md", "1 ruta(s) nuevas sin commitear: docs/nuevo.md"], pares(hs)


def test_sin_trackear_sin_repo_git_no_aplica():
    with Arbol({"CLAUDE.md": "# c\n"}, {"docs": "docs"}) as a:
        assert pares(m().chequear_sin_trackear(a.ctx())) == [("n/a", "la raíz no está dentro de un repo git")]


def test_sin_trackear_fuerza_el_idioma_de_git_para_reconocer_que_no_es_un_repo():
    with Arbol({"CLAUDE.md": "# c\n"}, {"docs": "docs"}) as a:
        entornos = []
        original = subprocess.run

        def falso(args, **kwargs):
            entornos.append(kwargs["env"])
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: not a git repository")

        subprocess.run = falso
        try:
            hs = m().chequear_sin_trackear(a.ctx())
        finally:
            subprocess.run = original
        assert pares(hs) == [("n/a", "la raíz no está dentro de un repo git")], pares(hs)
        assert len(entornos) == 1 and entornos[0]["LC_ALL"] == "C", entornos


def test_sin_trackear_si_git_status_falla_es_un_error_interno():
    with Arbol({"CLAUDE.md": "# c\n"}, {"docs": "docs"}) as a:
        respuestas = [subprocess.CompletedProcess([], 0, b"", b""), subprocess.CompletedProcess([], 1, b"", b"fatal: index roto")]
        original = subprocess.run
        subprocess.run = lambda args, **kwargs: respuestas.pop(0)
        try:
            try:
                m().chequear_sin_trackear(a.ctx())
            except RuntimeError as error:
                assert "git status" in str(error) and "index roto" in str(error), error
            else:
                raise AssertionError("un git status fallido debe lanzar RuntimeError")
        finally:
            subprocess.run = original
        assert respuestas == []


def test_sin_trackear_un_fallo_de_git_distinto_de_no_ser_repo_es_error_interno():
    with Arbol({"CLAUDE.md": "# c\n"}, {"docs": "docs"}) as a:
        original = subprocess.run

        def falso(args, **kwargs):
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: detected dubious ownership in repository")

        subprocess.run = falso
        try:
            try:
                m().chequear_sin_trackear(a.ctx())
            except RuntimeError as error:
                assert "dubious ownership" in str(error), error
            else:
                raise AssertionError("un fallo de git que no es 'no es un repo' debe lanzar RuntimeError")
        finally:
            subprocess.run = original


def test_sin_trackear_sin_docs_mira_solo_el_indice():
    with Arbol({"CLAUDE.md": "# c\n", "otros/x.md": "x\n"}, git=True) as a:
        a.commitear()
        a.escribir({"CLAUDE.md": "# editado\n", "otros/x.md": "editado\n"})
        assert pares(m().chequear_sin_trackear(a.ctx())) == [("warn", "1 doc(s) MODIFICADOS sin commitear: CLAUDE.md")]


def test_sin_trackear_si_git_falla_es_un_error_interno_y_no_un_hallazgo():
    with Arbol({"CLAUDE.md": "# c\n"}, git=True) as a:
        original = subprocess.run

        def sin_git(*_args, **_kwargs):
            raise FileNotFoundError("git")

        subprocess.run = sin_git
        try:
            try:
                m().chequear_sin_trackear(a.ctx())
            except RuntimeError as error:
                assert "git" in str(error), error
            else:
                raise AssertionError("un git inexistente debe lanzar RuntimeError")
        finally:
            subprocess.run = original


SANO = {"CLAUDE.md": "- [a](docs/a.md)\n", "docs/a.md": "# A\n"}


def test_cli_arbol_sano_sale_con_cero_y_el_informe_exacto():
    with Arbol(SANO, {"docs": "docs", "quantities": ["tablas"]}, git=True) as a:
        a.commitear()
        antes = a.instantanea()
        codigo, salida, error = a.cli()
        assert a.instantanea() == antes, "el doctor no debe escribir nada"
    salida = salida.replace("\r\n", "\n")
    assert (codigo, error) == (0, ""), (codigo, error)
    assert salida == (
        "\n[Índice y navegación]\n"
        "  ok   docs indexados en el índice\n"
        "  ok   links .md\n"
        "  ok   anclas de sección\n"
        "  ok   cifras en headings\n"
        "  ok   tope del índice\n"
        "\n[Frescura]\n"
        "  ok   verificación de docs -- 0/1 docs declaran 'verificado:' (opt-in)\n"
        "  ok   citas ruta:línea -- los docs no citan ruta:línea\n"
        "\n[Higiene]\n"
        "  ok   todo commiteado\n"
        "\n"
        "DIAGNÓSTICO: sistema de conocimiento SANO.\n"
    ), salida


def test_cli_salida_en_utf8_aunque_la_consola_no_lo_sea():
    with Arbol(SANO, {"docs": "docs"}) as a:
        completado = subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=a.raiz, capture_output=True, env={**a.entorno(), "PYTHONIOENCODING": "cp1252"}, timeout=120)
    assert completado.returncode == 0, completado.stderr
    assert "DIAGNÓSTICO".encode("utf-8") in completado.stdout and "Índice".encode("utf-8") in completado.stdout


def test_cli_una_falla_sale_con_uno_y_muestra_el_arreglo():
    with Arbol({"CLAUDE.md": "[roto](nada.md)\n- [a](docs/a.md)\n", "docs/a.md": "# A\n", "docs/b.md": "# B\n"}, {"docs": "docs"}) as a:
        codigo, salida, error = a.cli()
    assert (codigo, error) == (1, ""), (codigo, error)
    lineas = salida.splitlines()
    assert "  FAIL links .md (1)" in lineas, lineas
    assert "       - CLAUDE.md -> nada.md (destino inexistente)" in lineas
    assert "         -> corregir la ruta o crear el destino" in lineas
    assert "  warn docs indexados en el índice (1)" in lineas
    assert "       - docs/b.md no está linkeado desde CLAUDE.md" in lineas
    assert "DIAGNÓSTICO: 1 falla(s), 1 advertencia(s). Las FAIL rompen un mecanismo -- atenderlas primero." in lineas, lineas


def test_cli_solo_deuda_sale_con_tres():
    with Arbol({"CLAUDE.md": "- [a](docs/a.md)\n", "docs/a.md": "# A\n", "docs/b.md": "# B\n"}, {"docs": "docs"}) as a:
        codigo, salida, error = a.cli()
    assert (codigo, error) == (3, ""), (codigo, error)
    assert salida.splitlines()[-1] == "DIAGNÓSTICO: sin fallas, 1 advertencia(s) de deuda.", salida


def test_cli_cuenta_cada_hallazgo_y_acota_la_lista_salvo_con_v():
    archivos = {"CLAUDE.md": "indice\n", **{f"docs/d{i}.md": "x\n" for i in range(8)}}
    with Arbol(archivos, {"docs": "docs"}) as a:
        codigo, salida, _ = a.cli()
        assert codigo == 3
        lineas = salida.splitlines()
        assert "  warn docs indexados en el índice (8)" in lineas, lineas
        assert sum(1 for l in lineas if l.startswith("       - docs/d")) == 6, lineas
        assert "       (+2 más -- correr con --v)" in lineas
        assert lineas[-1] == "DIAGNÓSTICO: sin fallas, 8 advertencia(s) de deuda."
        for bandera in ("--v", "-v"):
            codigo, salida, _ = a.cli(bandera)
            lineas = salida.splitlines()
            assert codigo == 3 and sum(1 for l in lineas if l.startswith("       - docs/d")) == 8, (bandera, lineas)
            assert not any("más -- correr con --v" in l for l in lineas)


def test_cli_lo_que_no_aplica_se_dice_y_no_cuenta():
    with Arbol({"CLAUDE.md": "indice\n"}) as a:
        codigo, salida, error = a.cli()
    assert (codigo, error) == (0, ""), (codigo, error)
    lineas = salida.splitlines()
    assert "  n/a  docs indexados en el índice -- sin knowledge.docs en la config" in lineas, lineas
    assert "  n/a  cifras en headings -- sin knowledge.docs en la config" in lineas
    assert "  n/a  verificación de docs -- sin knowledge.docs en la config" in lineas
    assert "  n/a  todo commiteado -- la raíz no está dentro de un repo git" in lineas
    assert "  ok   links .md" in lineas and "  ok   tope del índice" in lineas
    assert lineas[-1] == "DIAGNÓSTICO: sistema de conocimiento SANO."


def test_cli_sin_instancia_sale_con_dos_y_un_mensaje_claro():
    base = Path(tempfile.mkdtemp(prefix="conocimiento-sin-"))
    try:
        entorno = {c: v for c, v in os.environ.items() if c != "CLAUDE_PROJECT_DIR"}
        completado = subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=base, capture_output=True, env=entorno, timeout=120)
    finally:
        _borrar_arbol(base)
    assert completado.returncode == 2, completado.returncode
    assert completado.stdout == b""
    mensaje = completado.stderr.decode("utf-8")
    assert mensaje.startswith("conocimiento: ") and "workspace.config.json" in mensaje, mensaje


def test_cli_usa_claude_project_dir_para_hallar_la_instancia():
    with Arbol(SANO, {"docs": "docs"}) as a:
        base = Path(tempfile.mkdtemp(prefix="conocimiento-lejos-"))
        try:
            entorno = {**a.entorno(), "CLAUDE_PROJECT_DIR": str(a.raiz)}
            completado = subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=base, capture_output=True, env=entorno, timeout=120)
        finally:
            _borrar_arbol(base)
        assert completado.returncode == 0, completado.stderr
        assert "DIAGNÓSTICO".encode("utf-8") in completado.stdout


def test_cli_con_la_config_rota_sale_con_dos_y_nombra_la_clave():
    for knowledge, clave in (([], "knowledge debe ser un objeto"), ({"docs": 3}, "knowledge.docs"), ({"index_max_lines": 0}, "knowledge.index_max_lines"), ({"zzz": 1}, "knowledge.zzz")):
        with Arbol(SANO, knowledge) as a:
            codigo, salida, error = a.cli()
        assert (codigo, salida) == (2, ""), (knowledge, codigo, salida)
        assert error.startswith("conocimiento: ") and clave in error, error
    with Arbol(SANO, config="{ no es json") as a:
        codigo, salida, error = a.cli()
        assert (codigo, salida) == (2, "") and "workspace.config.json" in error, (codigo, salida, error)


def test_cli_un_argumento_desconocido_sale_con_dos():
    with Arbol(SANO, {"docs": "docs"}) as a:
        for args in (("--no-existe",), ("--c",), ("--v", "extra"), ("--claims",), ("--cruce",)):
            codigo, salida, error = a.cli(*args)
            assert codigo == 2 and salida == "" and error.rstrip().endswith("unrecognized arguments: " + args[-1]), (args, codigo, salida, error)
            assert "Traceback" not in error, error


def test_cli_una_config_vieja_con_knowledge_claims_se_acepta_y_no_cambia_nada():
    with Arbol(SANO, {"docs": "docs"}, git=True) as a:
        a.commitear()
        sin_la_clave = a.cli()
    assert sin_la_clave[0] == 0, sin_la_clave
    for valor in ("docs/_claims.json", "../fuera.json", 3):
        with Arbol(SANO, {"docs": "docs", "claims": valor}, git=True) as a:
            a.commitear()
            a.escribir({"docs/_claims.json": "{ no es json"})
            assert a.cli() == sin_la_clave, valor


def test_main_un_error_interno_de_un_chequeo_sale_con_dos_sin_disfrazarlo_de_hallazgo():
    with Arbol(SANO, {"docs": "docs"}) as a:
        original = m().GRUPOS

        def roto(_ctx):
            raise ValueError("boom")

        m().GRUPOS = [("Grupo", [("roto", roto)])]
        try:
            codigo, salida, error = correr_main(a)
        finally:
            m().GRUPOS = original
        assert codigo == 2 and "error interno (boom)" in error, (codigo, salida, error)
        assert "DIAGNÓSTICO" not in salida


def _con_grupos(arbol, grupos, *args):
    original = m().GRUPOS
    m().GRUPOS = grupos
    try:
        return correr_main(arbol, *args)
    finally:
        m().GRUPOS = original


def test_main_el_exit_sigue_a_la_severidad():
    H = m().Hallazgo
    with Arbol(SANO, {"docs": "docs"}) as a:
        codigo, salida, _ = _con_grupos(a, [("G", [("deuda", lambda _c: [H("warn", "deuda 1", "arreglo"), H("warn", "deuda 2")])])])
        lineas = salida.splitlines()
        assert codigo == 3 and "  warn deuda (2)" in lineas and "       - deuda 1" in lineas and "         -> arreglo" in lineas, (codigo, lineas)
        assert lineas[-1] == "DIAGNÓSTICO: sin fallas, 2 advertencia(s) de deuda.", lineas
        con_fail = [("G", [("duro", lambda _c: [H("warn", "deuda"), H("FAIL", "roto"), H("info", "nota")])])]
        codigo, salida, _ = _con_grupos(a, con_fail)
        lineas = salida.splitlines()
        assert codigo == 1 and "  FAIL duro (2)" in lineas and "       info: nota" in lineas, (codigo, lineas)


def test_main_una_info_sola_se_muestra_junto_al_ok_y_no_cuenta():
    H = m().Hallazgo
    with Arbol(SANO, {"docs": "docs"}) as a:
        codigo, salida, _ = _con_grupos(a, [("G", [("nota", lambda _c: [H("info", "dato 1"), H("info", "dato 2")])])])
        assert codigo == 0 and "  ok   nota -- dato 1" in salida.splitlines(), salida


def test_un_chequeo_nuevo_se_suma_con_una_funcion_y_una_entrada():
    nuevo = ("Nuevo", [("chequeo nuevo", lambda _c: [m().Hallazgo("warn", "del chequeo nuevo", "arreglarlo")])])
    with Arbol(SANO, {"docs": "docs"}) as a:
        codigo, salida, _ = _con_grupos(a, [*m().GRUPOS, nuevo])
    assert codigo == 3 and "[Nuevo]" in salida and "  warn chequeo nuevo (1)" in salida.splitlines(), salida


def test_el_registro_real_declara_los_grupos():
    assert [(g, [e for e, _ in cs]) for g, cs in m().GRUPOS] == [
        ("Índice y navegación", ["docs indexados en el índice", "links .md", "anclas de sección", "cifras en headings", "tope del índice"]),
        ("Frescura", ["verificación de docs", "citas ruta:línea"]),
        ("Higiene", ["todo commiteado"]),
    ], m().GRUPOS


def commit_fechado(repo, fecha, archivos):
    escribir(repo, archivos)
    git_en(repo, "add", "-A")
    momento = fecha + "T12:00:00"
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", fecha], capture_output=True, check=True, timeout=60,
                   env={**os.environ, "GIT_AUTHOR_DATE": momento, "GIT_COMMITTER_DATE": momento})


class ArbolDeCitas(Arbol):
    def __init__(self, docs, historias, local=True, git_en_repos=True):
        config = config_de({"docs": "docs"})
        config["repos"] = {clave: {} for clave in historias}
        archivos = {"CLAUDE.md": "".join("- [%s](docs/%s)\n" % (n, n) for n in docs), **{"docs/" + n: t for n, t in docs.items()}}
        super().__init__(archivos, config=config)
        self.historias, self.local, self.git_en_repos = historias, local, git_en_repos

    def __enter__(self):
        super().__enter__()
        self.repos = {}
        for clave, commits in self.historias.items():
            ruta = self.base / ("repo-" + clave)
            ruta.mkdir()
            if self.git_en_repos:
                git_en(ruta, "init", "-q", "-b", "main")
                for fecha, archivos in commits:
                    commit_fechado(ruta, fecha, archivos)
            else:
                for _, archivos in commits:
                    escribir(ruta, archivos)
            self.repos[clave] = ruta
        if self.local:
            self.escribir({"workspace.local.json": json.dumps({"repos": {c: {"path": str(r)} for c, r in self.repos.items()}})})
        return self


def con_citas(cuerpo, verificado="2026-10-20"):
    cabecera = "---\nrol: autoritativo\nverificado: %s\nvolatilidad: baja\n---\n" % verificado if verificado else ""
    return cabecera + "# doc\n" + cuerpo


CINCO = "1\n2\n3\n4\n5\n"
UN_REPO = {"a": [("2026-10-10", {"src/x.py": CINCO})]}
ARREGLO_RUTA = "corregir la ruta (relativa a la raíz del repo) o quitar la cita si el archivo ya no existe"
ARREGLO_LINEA = "releer el archivo y corregir la línea citada"
ARREGLO_FECHA = "releer las líneas citadas contra el archivo y, si siguen bien, actualizar 'verificado:'"


def _citas(a):
    return m().chequear_citas(a.ctx())


def test_citas_un_archivo_que_no_existe_en_ningun_repo_es_falla():
    with ArbolDeCitas({"a.md": con_citas("ver `src/nada.py:3` y `src/x.py:2`\n")}, UN_REPO) as a:
        hallazgos = _citas(a)
        assert pares(hallazgos) == [
            ("FAIL", "docs/a.md:7 -> src/nada.py:3 (no existe en ningún repo)"),
            ("info", "2 cita(s) en 1 doc(s)"),
        ], pares(hallazgos)
        assert hallazgos[0].arreglo == ARREGLO_RUTA
        codigo, salida, error = a.cli()
    lineas = salida.splitlines()
    assert (codigo, error) == (1, ""), (codigo, error)
    assert "  FAIL citas ruta:línea (1)" in lineas and "       - docs/a.md:7 -> src/nada.py:3 (no existe en ningún repo)" in lineas, lineas


def test_citas_una_linea_despues_del_final_del_archivo_es_falla():
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:5`\n`src/x.py:6`\n`src/x.py:0`\n")}, UN_REPO) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:8 -> src/x.py:6 (fuera del archivo, que tiene 5 línea(s))"),
        ("FAIL", "docs/a.md:9 -> src/x.py:0 (fuera del archivo, que tiene 5 línea(s))"),
        ("info", "3 cita(s) en 1 doc(s)"),
    ], pares(hallazgos)
    assert hallazgos[0].arreglo == ARREGLO_LINEA


def test_citas_un_rango_que_sale_en_parte_del_archivo_es_falla_y_uno_al_reves_tambien():
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:1-5` y `src/x.py:4-6`\n`src/x.py:4-2`\n")}, UN_REPO) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:7 -> src/x.py:4-6 (fuera del archivo, que tiene 5 línea(s))"),
        ("FAIL", "docs/a.md:8 -> src/x.py:4-2 (el rango va al revés)"),
        ("info", "3 cita(s) en 1 doc(s)"),
    ], pares(hallazgos)


def test_citas_un_archivo_que_cambio_despues_de_verificado_es_deuda():
    historia = {"a": [
        ("2026-10-10", {"src/x.py": CINCO, "src/y.py": CINCO, "src/z.py": CINCO}),
        ("2026-10-20", {"src/z.py": CINCO + "6\n"}),
        ("2026-10-25", {"src/x.py": CINCO + "6\n"}),
    ]}
    docs = {
        "a.md": con_citas("`src/x.py:2` y `src/x.py:4-5`\n`src/y.py:1` `src/z.py:1`\n"),
        "b.md": con_citas("`src/x.py:1`\n", verificado=None),
    }
    with ArbolDeCitas(docs, historia) as a:
        hallazgos = _citas(a)
        assert pares(hallazgos) == [
            ("warn", "docs/a.md -> src/x.py cambió el 2026-10-25, después de 'verificado: 2026-10-20' (cita 2, 4-5)"),
            ("info", "5 cita(s) en 2 doc(s)"),
        ], pares(hallazgos)
        assert hallazgos[0].arreglo == ARREGLO_FECHA
        codigo, salida, error = a.cli()
    assert (codigo, error) == (3, ""), (codigo, salida, error)
    assert "  warn citas ruta:línea (1)" in salida.splitlines(), salida


def test_citas_validas_dan_ok_con_su_cuenta():
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:2` y `./src/x.py:1-5`\n")}, UN_REPO) as a:
        assert pares(_citas(a)) == [("info", "2 cita(s) en 1 doc(s)")]
        codigo, salida, error = a.cli()
    assert (codigo, error) == (0, ""), (codigo, salida, error)
    assert "  ok   citas ruta:línea -- 2 cita(s) en 1 doc(s)" in salida.splitlines(), salida


def test_citas_se_saltan_las_urls_las_horas_y_las_rutas_de_una_maquina():
    cuerpo = ("`https://example.org:443` a las `12:30`, `10.0.0.1:8080`\n"
              "`C:\\src\\x.py:3` `C:/src/x.py:3` `/home/u/src/x.py:3` `~/src/x.py:3`\n"
              "`src/x.py@abc1234:1-2` `src/x.py:3,4` `../src/x.py:3` `src/x.py:3` dentro\n")
    with ArbolDeCitas({"a.md": con_citas(cuerpo)}, UN_REPO) as a:
        assert pares(_citas(a)) == [("info", "1 cita(s) en 1 doc(s)")], pares(_citas(a))
    with ArbolDeCitas({"a.md": con_citas(cuerpo.replace("`src/x.py:3` dentro", ""))}, UN_REPO) as a:
        assert pares(_citas(a)) == [("info", "los docs no citan ruta:línea")]


def test_citas_un_nombre_suelto_se_comprueba_solo_si_esta_en_la_raiz_de_un_repo():
    historia = {"a": [("2026-10-10", {"README.md": CINCO, "src/Programa.java": CINCO})]}
    cuerpo = "`localhost:8080` `Programa.java:2` `CalcularTotal:40` `README.md:9` `README.md:2`\n"
    with ArbolDeCitas({"a.md": con_citas(cuerpo)}, historia) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:7 -> README.md:9 (fuera del archivo, que tiene 5 línea(s))"),
        ("info", "5 cita(s) en 1 doc(s); 3 sin ruta de repo (un nombre suelto, un símbolo o un host:puerto), sin comprobar"),
    ], pares(hallazgos)


def test_citas_una_ruta_en_dos_repos_se_comprueba_en_los_dos_y_se_avisa():
    historias = {
        "a": [("2026-10-10", {"src/comun.py": CINCO})],
        "b": [("2026-10-10", {"src/comun.py": "1\n2\n"}), ("2026-10-25", {"src/comun.py": "1\n2\n3\n"})],
    }
    with ArbolDeCitas({"a.md": con_citas("`src/comun.py:4`\n`src/comun.py:1`\n")}, historias) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:7 -> src/comun.py:4 en b (fuera del archivo, que tiene 3 línea(s))"),
        ("warn", "docs/a.md -> src/comun.py en b cambió el 2026-10-25, después de 'verificado: 2026-10-20' (cita 1)"),
        ("info", "2 cita(s) en 1 doc(s); 1 ruta(s) en más de un repo, comprobada(s) en todos: src/comun.py (a, b)"),
    ], pares(hallazgos)


def test_citas_sin_la_ruta_de_un_repo_no_aplican_y_no_rompen_la_salida():
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:2`\n")}, UN_REPO, local=False) as a:
        assert pares(_citas(a)) == [("n/a", "1 cita(s) sin ubicar: falta la ruta del repo 'a' en workspace.local.json")]
        codigo, salida, error = a.cli()
    assert (codigo, error) == (0, ""), (codigo, salida, error)
    assert "  n/a  citas ruta:línea -- 1 cita(s) sin ubicar: falta la ruta del repo 'a' en workspace.local.json" in salida.splitlines(), salida
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:2`\n")}, {}) as a:
        assert pares(_citas(a)) == [("n/a", "1 cita(s) sin ubicar: la config no declara repos")]


def test_citas_un_repo_sin_git_se_comprueba_sin_fecha_y_lo_dice():
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:2` `src/x.py:7`\n")}, UN_REPO, git_en_repos=False) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos)[0] == ("FAIL", "docs/a.md:7 -> src/x.py:7 (fuera del archivo, que tiene 5 línea(s))"), pares(hallazgos)
    sev, texto = pares(hallazgos)[1]
    assert sev == "info" and texto.startswith("2 cita(s) en 1 doc(s); sin historia de git en a (") and texto.endswith("): sus citas no se miden por fecha"), texto


def test_citas_sin_docs_no_aplica_y_el_readme_no_cuenta():
    with Arbol({"CLAUDE.md": "x\n"}) as a:
        assert pares(m().chequear_citas(a.ctx())) == [("n/a", "sin knowledge.docs en la config")]
    with ArbolDeCitas({"README.md": "`src/nada.py:1`\n"}, UN_REPO) as a:
        assert pares(_citas(a)) == [("info", "los docs no citan ruta:línea")]


def merge_fechado(repo, fecha, rama):
    momento = fecha + "T12:00:00"
    subprocess.run(["git", "-C", str(repo), "merge", "-q", "--no-ff", "-m", "merge " + rama, rama], capture_output=True, check=True,
                   timeout=60, env={**os.environ, "GIT_AUTHOR_DATE": momento, "GIT_COMMITTER_DATE": momento})


def test_citas_lo_que_llega_por_un_merge_cuenta_con_la_fecha_del_merge():
    historia = {"a": [("2026-10-10", {"src/x.py": CINCO, "src/y.py": CINCO})]}
    with ArbolDeCitas({"a.md": con_citas("`src/x.py:2` `src/y.py:1`\n")}, historia) as a:
        repo = a.repos["a"]
        git_en(repo, "checkout", "-q", "-b", "lado")
        commit_fechado(repo, "2026-10-15", {"src/x.py": CINCO + "6\n"})
        git_en(repo, "checkout", "-q", "main")
        commit_fechado(repo, "2026-10-18", {"src/y.py": CINCO + "6\n"})
        merge_fechado(repo, "2026-10-25", "lado")
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("warn", "docs/a.md -> src/x.py cambió el 2026-10-25, después de 'verificado: 2026-10-20' (cita 2)"),
        ("info", "2 cita(s) en 1 doc(s)"),
    ], pares(hallazgos)


def test_citas_una_ruta_abreviada_con_puntos_suspensivos_no_se_comprueba():
    cuerpo = "`src/.../x.py:2` `src/…/nada.py:3` `…/x.py:9` `.../src/x.py:1-2` `src/x.py:2`\n`src/...x.py:1`\n"
    with ArbolDeCitas({"a.md": con_citas(cuerpo)}, UN_REPO) as a:
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:8 -> src/...x.py:1 (no existe en ningún repo)"),
        ("info", "6 cita(s) en 1 doc(s); 4 con la ruta abreviada (... o …), sin comprobar"),
    ], pares(hallazgos)
    with ArbolDeCitas({"a.md": con_citas("`Programa.java:2` `src/.../x.py:2`\n")}, UN_REPO) as a:
        assert pares(_citas(a)) == [("info", "2 cita(s) en 1 doc(s); 1 sin ruta de repo (un nombre suelto, un símbolo o un host:puerto), "
                                             "sin comprobar; 1 con la ruta abreviada (... o …), sin comprobar")], pares(_citas(a))


def test_citas_un_archivo_utf16_se_cuenta_por_sus_lineas_hasta_la_ultima():
    with ArbolDeCitas({"a.md": con_citas("`src/u.sql:3` `src/u.sql:4`\n")}, UN_REPO) as a:
        (a.repos["a"] / "src" / "u.sql").write_bytes("uno\r\ndos\r\ntres\r\n".encode("utf-16"))
        hallazgos = _citas(a)
    assert pares(hallazgos) == [
        ("FAIL", "docs/a.md:7 -> src/u.sql:4 (fuera del archivo, que tiene 3 línea(s))"),
        ("info", "2 cita(s) en 1 doc(s)"),
    ], pares(hallazgos)


def test_fechas_en_git_encuentra_la_ruta_aunque_cambien_las_mayusculas():
    historia = {"a": [("2026-10-10", {"src/Clase.java": CINCO}), ("2026-10-25", {"src/Clase.java": CINCO + "6\n"})]}
    with ArbolDeCitas({"a.md": con_citas("x\n")}, historia) as a:
        assert m().fechas_en_git(a.repos["a"], {"src/clase.JAVA"}) == ({"src/clase.JAVA": "2026-10-25"}, None)


def test_la_fuente_esta_en_lf_sin_bom_y_con_salto_final():
    for ruta in (SCRIPT, Path(__file__)):
        crudo = ruta.read_bytes()
        assert b"\r" not in crudo and not crudo.startswith(b"\xef\xbb\xbf") and crudo.endswith(b"\n"), ruta.name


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
