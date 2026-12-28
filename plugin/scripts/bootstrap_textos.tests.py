import copy
import importlib
import importlib.util
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
PLANTILLAS = AQUI.parent / "plantillas"
BARRIDO = AQUI.parent.parent / "tools" / "barrido.py"
NOMBRE = "Proyecto Ñandú & Cía"
SECCIONES_DEL_TICKET = (
    "- **Estado:**",
    "- **Conocimiento:**",
    "## Objetivo",
    "## Criterios de aceptación",
    "## Alcance y no-goals",
    "## Contexto técnico",
    "## Verificación",
    "## Specs",
    "## Tareas",
    "## Seguimientos",
    "## Decisiones",
    "## Gotchas",
    "## Bitácora",
    "## Candidatos a graduar",
    "## Cierre",
)


def t():
    return importlib.import_module("bootstrap_textos")


def b():
    return importlib.import_module("bootstrap")


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def spec_de(nombre=NOMBRE):
    return {"spec_version": 1, "config": {"schema_version": 1, "repos": {"repo-a": {}}, "layers": {"capa-a": {"extensions": [".ext"], "repos": ["repo-a"]}}},
            "proyecto": {"nombre": nombre}}


def textos(nombre=NOMBRE):
    return dict(t().generar(spec_de(nombre)))


class Escenario:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="btextos-"))
        self.raiz = self.base / "instancia"
        return self

    def generar_instancia(self, previo=None):
        spec = spec_de()
        spec["local"] = {"repos": {"repo-a": {"path": str(self.base)}}}
        self.raiz.mkdir(exist_ok=True)
        for ruta, contenido in (previo or {}).items():
            destino = self.raiz / ruta
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(contenido)
        copia = list(b().GENERADORES)
        try:
            propios = [g for g in copia if g.nombre == "config"]
            b().GENERADORES[:] = propios + [b().Generador("textos", t().generar, t().CLAVES, t().validar)]
            plan = b().planificar(spec, self.raiz)
            return b().aplicar(plan, self.raiz)
        finally:
            b().GENERADORES[:] = copia

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_forzar_borrado)
        else:
            shutil.rmtree(self.base, onerror=_forzar_borrado)


def invalida(spec, *fragmentos):
    try:
        t().validar(spec)
    except b().SpecInvalida as error:
        assert type(error) is b().SpecInvalida
        for fragmento in fragmentos:
            assert fragmento in str(error), (fragmento, str(error))
    else:
        assert False, f"debía fallar: {spec.get('proyecto')!r}"


def test_las_claves_de_la_spec_son_proyecto():
    assert t().CLAVES == ("proyecto",)


def test_genera_el_indice_y_la_plantilla_del_ticket_en_orden():
    assert [ruta for ruta, _ in t().generar(spec_de())] == ["CLAUDE.md", "tickets/_plantilla/CLAUDE.md"]


def test_validar_acepta_un_nombre_con_acentos_y_simbolos():
    assert t().validar(spec_de()) is None
    assert t().validar(spec_de("a")) is None


def test_validar_exige_proyecto_y_su_nombre():
    sin = spec_de()
    del sin["proyecto"]
    invalida(sin, "proyecto", "nombre")
    for malo in (None, "texto", [], 3):
        invalida({**spec_de(), "proyecto": malo}, "proyecto")
    invalida({**spec_de(), "proyecto": {}}, "proyecto.nombre")
    for nombre in (None, 3, [], "", "   ", " x", "x ", "a\nb", "a\tb", "a\x00b", "a\rb"):
        invalida(spec_de(nombre), "proyecto.nombre")


def test_validar_rechaza_claves_desconocidas_del_proyecto():
    spec = spec_de()
    spec["proyecto"]["otra"] = "x"
    invalida(spec, "proyecto", "otra")


def test_validar_no_modifica_la_spec():
    spec = spec_de()
    antes = copy.deepcopy(spec)
    t().validar(spec)
    t().generar(spec)
    assert spec == antes


def test_el_indice_lleva_el_nombre_y_no_deja_marcas_sin_reemplazar():
    texto = textos()["CLAUDE.md"]
    primera = texto.splitlines()[0]
    assert primera.startswith("# ") and NOMBRE in primera, primera
    assert "{{" not in texto and "}}" not in texto
    assert textos("{{tickets}}")["CLAUDE.md"].splitlines()[0].count("{{tickets}}") == 1


def test_el_indice_deja_unas_50_lineas_para_el_proyecto_antes_del_tope_del_chequeo_de_conocimiento():
    import conocimiento

    texto = textos()["CLAUDE.md"]
    assert 60 < len(texto.splitlines()) <= 150, len(texto.splitlines())
    with Escenario() as e:
        e.generar_instancia()
        assert conocimiento.chequear_tope_del_indice(conocimiento.contexto_de(e.raiz)) == []
        (e.raiz / "CLAUDE.md").write_text("x\n" * 201, encoding="utf-8")
        assert len(conocimiento.chequear_tope_del_indice(conocimiento.contexto_de(e.raiz))) == 1


def test_el_indice_trae_la_metodologia_generica():
    texto = textos()["CLAUDE.md"]
    for pedazo in (
        "se apilan",
        "tickets/_plantilla/CLAUDE.md",
        "tickets/**/",
        "no-goals",
        "Explorar",
        "Implementar",
        "Revisar",
        "Paso 0",
        "writer-<capa>",
        "revisor-<capa>",
        "revisor-diseno",
        "criterios",
        "capa-<capa>",
        "commit",
        "git push -u origin",
        "git fetch",
        "worktree",
        "no es evidencia",
        "¿rápida o profunda?",
        "definitivo",
        "COMMIT",
        "git grep",
        "candidatos a graduar",
        "/odd-ws:doctor",
        "/odd-ws:conocimiento",
        "/odd-ws:bootstrap",
        "/odd-ws:paquetes",
        "/odd-ws:abrir",
        "/odd-ws:enlaces",
        "/odd-ws:revisar",
        "/odd-ws:cerrar",
    ):
        assert pedazo in texto, pedazo


def test_los_pasos_del_ciclo_apuntan_a_las_skills_de_ciclo_de_vida():
    texto = textos()["CLAUDE.md"]
    ciclo = texto.split("## Ciclo de un ticket")[1].split("## Repos del equipo")[0]
    for skill in ("/odd-ws:abrir", "/odd-ws:revisar", "/odd-ws:cerrar"):
        assert skill in ciclo, skill


def test_el_ticket_apunta_a_abrir_y_a_cerrar():
    ticket = textos()["tickets/_plantilla/CLAUDE.md"]
    assert "/odd-ws:abrir" in ticket.split("## Objetivo")[0]
    assert "/odd-ws:cerrar" in ticket.split("## Cierre")[1]


def test_la_raiz_dice_como_sumar_los_repos_a_la_sesion_del_ticket():
    texto = textos()["CLAUDE.md"]
    contexto = texto.split("## Cómo se carga el contexto")[1].split("## Ciclo de un ticket")[0]
    assert "claude --add-dir" in contexto
    assert "«Worktree y rama»" in contexto


def test_la_raiz_fija_el_idioma_del_usuario_tambien_despues_de_compactar():
    texto = textos()["CLAUDE.md"]
    contexto = " ".join(texto.split("## Cómo se carga el contexto")[1].split("## Ciclo de un ticket")[0].split())
    assert "idioma en que escribe el usuario" in contexto and "`/compact`" in contexto, contexto
    assert "resumen quedó en otro idioma" in contexto, contexto


def test_la_raiz_dice_una_sola_cosa_sobre_lo_que_vuelve_tras_compactar():
    texto = textos()["CLAUDE.md"]
    contexto = " ".join(texto.split("## Cómo se carga el contexto")[1].split("## Ciclo de un ticket")[0].split())
    assert "no vuelve hasta tocarlo de nuevo" not in contexto, contexto
    assert "tras `/compact` no vuelve entero" in contexto and "del ticket activo vuelve un resumen" in contexto, contexto
    assert "llega como resumen al arrancar y después de cada `/compact`" in contexto, contexto


def test_la_raiz_dice_que_los_rituales_los_escribe_el_usuario():
    texto = textos()["CLAUDE.md"]
    seccion = " ".join(texto.split("## Skills del plugin")[1].split())
    for ritual in ("`abrir`", "`cerrar`", "`bootstrap`", "`conocimiento`", "`paquetes`", "`graduar`"):
        assert ritual in seccion.split("- `/odd-ws:")[0], (ritual, seccion)
    assert "los escribe el usuario" in seccion and "la línea exacta" in seccion, seccion


def test_la_raiz_dice_que_dentro_de_un_ticket_se_gradua_en_el_momento_o_al_cerrarlo():
    texto = textos()["CLAUDE.md"]
    cerrar = " ".join(texto.split("7. **Cerrar**")[1].split("\n## ")[0].split())
    assert "Una corrección se gradúa aquí o en el momento, con `/odd-ws:graduar`" in cerrar, cerrar
    assert "fuera de todo ticket" not in texto and "sin ticket" not in texto, texto


def test_los_rituales_de_la_raiz_son_las_skills_que_solo_invoca_el_usuario_y_cada_skill_esta_en_la_lista():
    doctor = importlib.import_module("doctor")
    skills = AQUI.parent / "skills"
    solo_el_usuario = {carpeta.name for carpeta in skills.iterdir() if (carpeta / "SKILL.md").is_file() and doctor.declara(
        doctor.frontmatter((carpeta / "SKILL.md").read_text(encoding="utf-8")), doctor.SIN_INVOCACION)}
    seccion = textos()["CLAUDE.md"].split("## Skills del plugin")[1].split("\n## ")[0]
    rituales = set(re.findall(r"`([a-z-]+)`", seccion.split("\n- `/odd-ws:")[0]))
    assert "graduar" in solo_el_usuario and rituales == solo_el_usuario, (rituales, solo_el_usuario)
    listadas = set(re.findall(r"^- `/odd-ws:([a-z-]+)`", seccion, re.M))
    assert listadas == {carpeta.name for carpeta in skills.iterdir() if (carpeta / "SKILL.md").is_file()}, listadas


def test_las_skills_y_las_plantillas_solo_nombran_skills_que_existen():
    skills = AQUI.parent / "skills"
    existen = {ruta.parent.name for ruta in skills.glob("*/SKILL.md")}
    nombradas = {(nombre, ruta.relative_to(AQUI.parent).as_posix()) for ruta in [*skills.glob("**/*.md"), *PLANTILLAS.glob("*.md")]
                 for nombre in re.findall(r"(?<![\w.:-])[/$]odd-ws:([a-z][a-z-]*)", ruta.read_text(encoding="utf-8"))}
    assert {"abrir", "graduar"} <= {nombre for nombre, _ in nombradas}, "control positivo: no encontró ninguna skill nombrada"
    assert not [n for n in sorted(nombradas) if n[0] not in existen], [n for n in sorted(nombradas) if n[0] not in existen]


def test_cerrar_tiene_diez_pasos_y_el_3_decide_lo_que_el_ticket_quito_en_vez_de_esperar_un_caso_sombra():
    cerrar = AQUI.parent / "skills" / "cerrar"
    nucleo = (cerrar / "SKILL.md").read_text(encoding="utf-8")
    pasos = re.findall(r"^## (\d+)\. (.+)$", nucleo, re.M)
    assert [int(n) for n, _ in pasos] == list(range(1, 11)) and pasos[2] == ("3", "Lo que el ticket quitó"), pasos
    triaje, quitado = (nucleo.split("\n## %d. " % n)[1].split("\n## ")[0] for n in (2, 3))
    assert "«Candidatos a graduar»" in triaje and "quitado.py" not in triaje, triaje
    assert 'python3 "<S>/quitado.py" --ticket <ticket> --repo <ruta>' in quitado and "`references/quitado.md`" in quitado, quitado
    assert (cerrar / "references" / "quitado.md").read_text(encoding="utf-8").split("\n")[2].startswith("Detalle del paso 3 ")
    assert "\n| 3. Lo que el ticket quitó | Se salta" in (cerrar / "references" / "memorias.md").read_text(encoding="utf-8")
    assert "sombra" not in nucleo, "un caso del modo sombra ya no frena el cierre"


def pasan_del_tope(tamanos, tope):
    return [(nombre, tamano) for nombre, tamano in tamanos if tamano > tope]


def test_cada_skill_del_plugin_cabe_en_el_tope_que_el_doctor_vigila_en_las_skills_de_una_instancia():
    tope = importlib.import_module("doctor").TOPE_DE_UNA_SKILL
    assert pasan_del_tope([("justa", tope), ("de-mas", tope + 1)], tope) == [("de-mas", tope + 1)], "control: el tope justo pasa, como en el doctor"
    skills = sorted((AQUI.parent / "skills").glob("*/SKILL.md"))
    assert skills, "control positivo: no encontró ningún SKILL.md"
    pasadas = pasan_del_tope([(ruta.parent.name, len(ruta.read_bytes())) for ruta in skills], tope)
    assert not pasadas, "; ".join(f"el SKILL.md de {nombre} pesa {tamano} bytes y el tope es {tope} ({tope // 1024} KiB): el detalle va a "
                                  "references/" for nombre, tamano in pasadas)


def test_ninguna_reference_de_una_skill_usa_la_variable_del_plugin_y_su_skill_define_el_marcador():
    definicion = "`<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`"
    references = sorted((AQUI.parent / "skills").glob("*/references/*.md"))
    assert {ruta.parent.parent.name for ruta in references} >= {"bootstrap", "doctor"}, "control positivo: no encontró las references"
    for ruta in references:
        texto = ruta.read_text(encoding="utf-8")
        nombre = "%s/references/%s" % (ruta.parent.parent.name, ruta.name)
        assert "${CLAUDE_PLUGIN_ROOT}" not in texto, "%s usa ${CLAUDE_PLUGIN_ROOT}, que solo se reemplaza en el SKILL.md" % nombre
        comandos = [linea for linea in texto.split("\n") if re.search(r"python3? \"", linea)]
        assert all('"<S>/' in linea for linea in comandos), (nombre, comandos)
        if "<S>" in texto:
            skill = (ruta.parent.parent / "SKILL.md").read_text(encoding="utf-8")
            assert definicion in skill, "%s usa <S> y su SKILL.md no dice %s" % (nombre, definicion)


def test_la_raiz_dice_quien_commitea_en_la_instancia_y_que_hace_el_agente_en_un_repo_propio():
    texto = textos()["CLAUDE.md"]
    seccion = " ".join(texto.split("## Repos del equipo")[1].split("\n## ")[0].split())
    assert "sin preguntar" in seccion and '"ask_before_commit": true' in seccion and "nunca push" in seccion, seccion
    assert '"own": true' in seccion and "worktree" in seccion, seccion
    assert "autorizan puntualmente" in seccion, seccion


def test_la_raiz_dice_que_ajusta_del_odd_de_gentle_ai():
    texto = textos()["CLAUDE.md"]
    seccion = " ".join(texto.split("## Si también usas gentle-ai")[1].split("\n## ")[0].split())
    assert "odd/tasks/" in seccion and "su carpeta" in seccion
    assert "## Specs" in seccion and "## Tareas" in seccion and "odd/<id>/tasks" in seccion, seccion
    assert "autorizan puntualmente" in seccion
    assert "/odd-ws:revisar" in seccion and "RDD" in seccion


def test_el_ciclo_dice_temprano_que_el_ticket_es_el_documento_de_odd():
    texto = textos()["CLAUDE.md"]
    paso = " ".join(texto.split("3. **Planear con ODD.**")[1].split("\n4. ")[0].split())
    assert "odd/tasks/" in paso and "Si también usas gentle-ai" in paso, paso
    assert texto.index("3. **Planear con ODD.**") < texto.index("## Si también usas gentle-ai")


def test_las_secciones_de_odd_del_ticket_dicen_cuando_se_usan_y_como():
    texto = textos()["tickets/_plantilla/CLAUDE.md"]
    specs = texto.split("## Specs")[1].split("\n## ")[0]
    tareas = texto.split("## Tareas")[1].split("\n## ")[0]
    bitacora = texto.split("## Bitácora")[1].split("\n## ")[0]
    assert "grande" in specs and "tal cual" in specs and "S1" in specs, specs
    assert "grande" in tareas and "| ID | Specs |" in tareas and "| Commit |" in tareas, tareas
    assert "tal cual" in bitacora and "Log" in bitacora, bitacora


def test_la_bitacora_de_cada_tarea_cerrada_pasa_a_su_archivo_y_cerrar_la_lee():
    ticket = textos()["tickets/_plantilla/CLAUDE.md"]
    bitacora = " ".join(ticket.split("## Bitácora")[1].split("\n## ")[0].split())
    assert "`bitacora/<ID>.md`" in bitacora and "`- <ID>: bitacora/<ID>.md`" in bitacora and "pedido" in bitacora, bitacora
    assert "](" not in bitacora, "sin enlaces en el molde: uno a un archivo que no existe sale roto en el inicio"
    raiz = textos()["CLAUDE.md"]
    ciclo = " ".join(raiz.split("## Ciclo de un ticket")[1].split("\n## ")[0].split())
    paso = ciclo.split("6. **Revisar antes del commit**")[1].split(" 7. ")[0]
    assert "Al cerrar una tarea" in paso and "`bitacora/<ID>.md`" in paso, paso
    cerrar = (AQUI.parent / "skills" / "cerrar" / "SKILL.md").read_text(encoding="utf-8")
    lectura = next(linea for linea in cerrar.split("\n") if linea.startswith("- Lee su `CLAUDE.md`"))
    assert "Bitácora" in lectura and "`bitacora/*.md`" in lectura, lectura


def test_los_seguimientos_del_ticket_siguen_a_las_tareas_y_quedan_en_un_ticket_chico():
    texto = textos()["tickets/_plantilla/CLAUDE.md"]
    seccion = " ".join(texto.split("## Seguimientos")[1].split("\n## ")[0].split())
    assert texto.index("## Seguimientos") > texto.index("| T1 |"), "va justo después de la tabla de Tareas"
    assert "derivó" in seccion and "tabla de Tareas" in seccion and "ticket chico" in seccion, seccion
    assert "T#" in seccion and "otro ticket" in seccion and "backlog" in seccion, seccion
    assert "—" not in seccion and "–" not in seccion, seccion


def test_el_indice_declara_la_carpeta_de_tickets_con_el_glob_recursivo():
    texto = textos()["CLAUDE.md"]
    assert "tickets/**/" in texto
    assert "`tickets/*`" not in texto and "tickets/<" in texto


def test_el_indice_no_trae_rutas_de_una_maquina_ni_links_a_sistemas_externos():
    texto = textos()["CLAUDE.md"] + textos()["tickets/_plantilla/CLAUDE.md"]
    for ajeno in ("http://", "https://", "C:\\", "C:/", "@"):
        assert ajeno not in texto, ajeno


def test_los_textos_no_traen_terminos_de_la_lista_negra_y_el_instrumento_sabe_decir_que_si():
    especificacion = importlib.util.spec_from_file_location("barrido_de_prueba", BARRIDO)
    barrido = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(barrido)
    lista = barrido.ruta_de_la_lista()
    if not lista.is_file():
        return
    terminos = barrido.cargar_lista(lista)
    assert barrido.buscar("hay " + terminos[0][0] + " aquí", terminos), "el barrido no ve su propio término"
    for ruta, texto in textos().items():
        assert barrido.buscar(texto, terminos) == [], ruta
    for plantilla in PLANTILLAS.glob("*.md"):
        assert barrido.buscar(plantilla.read_text(encoding="utf-8"), terminos) == [], plantilla.name


def test_la_plantilla_del_ticket_trae_todas_sus_secciones_en_orden():
    texto = textos()["tickets/_plantilla/CLAUDE.md"]
    posiciones = [texto.find(s) for s in SECCIONES_DEL_TICKET]
    assert all(p >= 0 for p in posiciones), [s for s, p in zip(SECCIONES_DEL_TICKET, posiciones) if p < 0]
    assert posiciones == sorted(posiciones)
    assert re.match(r"# ", texto)
    assert "../../CLAUDE.md" in texto


def test_el_brief_de_un_writer_copia_el_bloque_de_verificacion_del_ticket_y_lo_pide_una_vez_si_falta():
    raiz = textos()["CLAUDE.md"]
    ciclo = raiz[raiz.index("## Ciclo de un ticket"):]
    ciclo = re.sub(r"\s+", " ", ciclo[:ciclo.index("\n## ", 1)])
    assert "`## Verification` el bloque `## Verificación` del ticket copiado tal cual" in ciclo
    assert "pídelos al usuario una vez y anótalos ahí" in ciclo
    ticket = textos()["tickets/_plantilla/CLAUDE.md"]
    bloque = ticket[ticket.index("## Verificación"):ticket.index("## Specs")]
    assert "## Verification" in re.sub(r"\s+", " ", bloque)


def test_la_plantilla_del_ticket_no_trae_tracker_ni_el_nombre_del_proyecto():
    texto = textos()["tickets/_plantilla/CLAUDE.md"]
    assert "{{" not in texto and NOMBRE not in texto
    assert "tracker" not in texto.lower() and "sprint" not in texto.lower()
    assert texto == (PLANTILLAS / "ticket.md").read_text(encoding="utf-8")


def test_el_vinculo_de_la_plantilla_llega_al_indice_desde_un_ticket():
    with Escenario() as e:
        e.generar_instancia()
        ticket = e.raiz / "tickets" / "T-1"
        ticket.mkdir()
        (ticket / "CLAUDE.md").write_bytes((e.raiz / "tickets" / "_plantilla" / "CLAUDE.md").read_bytes())
        assert (ticket / ".." / ".." / "CLAUDE.md").resolve() == (e.raiz / "CLAUDE.md").resolve()


def test_todo_sale_en_utf8_con_lf_sin_bom_y_salto_final():
    for ruta, texto in t().generar(spec_de()):
        assert isinstance(texto, str), ruta
        crudo = texto.encode("utf-8")
        assert b"\r" not in crudo and not crudo.startswith(b"\xef\xbb\xbf"), ruta
        assert crudo.endswith(b"\n") and not crudo.endswith(b"\n\n"), ruta


def test_las_plantillas_con_crlf_o_bom_salen_con_lf_sin_bom():
    with Escenario() as e:
        (e.base / "CLAUDE.md").write_bytes("\ufeff# {{nombre}}\r\nlínea\r\n".encode("utf-8"))
        (e.base / "ticket.md").write_bytes("\ufeff# T\r\nlínea\r\n".encode("utf-8"))
        anterior = t().PLANTILLAS
        t().PLANTILLAS = e.base
        try:
            salida = dict(t().generar(spec_de("X")))
        finally:
            t().PLANTILLAS = anterior
        assert salida["CLAUDE.md"] == "# X\nlínea\n"
        assert salida["tickets/_plantilla/CLAUDE.md"] == "# T\nlínea\n"


def test_las_plantillas_son_lf_sin_bom():
    for nombre in ("CLAUDE.md", "ticket.md"):
        crudo = (PLANTILLAS / nombre).read_bytes()
        assert b"\r" not in crudo and not crudo.startswith(b"\xef\xbb\xbf") and crudo.endswith(b"\n"), nombre


def test_la_instancia_generada_no_pisa_un_indice_existente():
    with Escenario() as e:
        resultados = e.generar_instancia({"CLAUDE.md": b"el mio\n"})
        assert (e.raiz / "CLAUDE.md").read_bytes() == b"el mio\n"
        assert {x.ruta: x.estado for x in resultados}["CLAUDE.md"] == "ya_existia"
        assert (e.raiz / "tickets" / "_plantilla" / "CLAUDE.md").is_file()


def spec_de_controles(nombre=NOMBRE, perfil="controles"):
    spec = spec_de(nombre)
    spec["config"]["profile"] = perfil
    return spec


def test_en_controles_sale_solo_el_indice_reducido_con_su_marca_y_sin_la_plantilla_del_ticket():
    generados = t().generar(spec_de_controles())
    assert [ruta for ruta, _ in generados] == ["CLAUDE.md"], generados
    texto = generados[0][1]
    plantilla = (PLANTILLAS / "CLAUDE.controles.md").read_text(encoding="utf-8")
    assert texto == plantilla.replace("{{nombre}}", NOMBRE) and "{{" not in texto and "}}" not in texto
    marca = importlib.import_module("doctor").MARCA_CONTROLES
    assert [linea for linea in texto.split("\n") if linea.strip() == marca] == [marca], texto
    assert 35 <= len(texto.splitlines()) <= 50 and len(texto.split()) <= 420, (len(texto.splitlines()), len(texto.split()))
    assert NOMBRE in texto.splitlines()[0] and texto != textos()["CLAUDE.md"]


def test_el_indice_reducido_dice_que_controla_como_nacen_las_reglas_y_que_no_aplica():
    texto = dict(t().generar(spec_de_controles()))["CLAUDE.md"]
    for pedazo in ("guard_comandos", "verificar_capa", "revisar_turno", "pre-commit", "/odd-ws:doctor", "capa-<capa>",
                   "/odd-ws:cerrar memorias", "/odd-ws:graduar", ".claude/reglas/matriz.csv", "evidencia.md", "/odd-ws:abrir", "/odd-ws:revisar",
                   "no aplican", '"profile": "controles"', "/odd-ws:bootstrap"):
        assert pedazo in texto, pedazo
    nace = texto[texto.index("## Cómo nace una regla"):texto.index("## Los repos de código")]
    assert nace.index("/odd-ws:graduar") < nace.index("/odd-ws:cerrar memorias") < nace.index("/odd-ws:paquetes"), nace


def test_el_indice_reducido_no_supone_gentle_ai_ni_una_orquestacion_y_a_engram_lo_nombra_solo_en_una_condicion():
    texto = dict(t().generar(spec_de_controles()))["CLAUDE.md"]
    for supuesto in ("gentle", "RDD", "orquest", "delegación", "tu herramienta"):
        assert supuesto not in texto, supuesto
    parrafos = [" ".join(p.split()) for p in texto.split("\n\n") if "engram" in p]
    assert len(parrafos) == 1 and parrafos[0].startswith("Si usas engram, "), parrafos


def test_el_indice_reducido_dice_como_pasar_a_completo_y_que_no_se_vuelve():
    texto = dict(t().generar(spec_de_controles()))["CLAUDE.md"]
    pasar = " ".join(texto[texto.index("## Pasar a `completo`"):].split())
    for pedazo in ("tickets, writers, revisores y recibos", 'quita `"profile": "controles"` de `workspace.config.json`', "commitea ese cambio", "borra este archivo",
                   "`/odd-ws:bootstrap`, que completa lo que falta sin pisar nada", "no se puede volver a `controles`"):
        assert pedazo in pasar, (pedazo, pasar)


def test_el_indice_reducido_no_nombra_lo_que_controles_no_tiene():
    texto = dict(t().generar(spec_de_controles()))["CLAUDE.md"]
    for ajeno in ("writer-<capa>", "tickets/", "odd/tasks", "http://", "https://", "C:\\", "C:/"):
        assert ajeno not in texto, ajeno


def test_con_profile_completo_sale_lo_mismo_que_sin_la_clave():
    assert t().generar(spec_de_controles(perfil="completo")) == t().generar(spec_de())


SECCION_DE_LOS_REPOS = "## Los repos de código"
SKILL_DEL_BOOTSTRAP = AQUI.parent / "skills" / "bootstrap" / "SKILL.md"


def seccion_de_los_repos(spec):
    texto = dict(t().generar(spec))["CLAUDE.md"]
    assert SECCION_DE_LOS_REPOS in texto, texto
    inicio = texto.index(SECCION_DE_LOS_REPOS)
    return texto[inicio:texto.index("\n## ", inicio + 1)]


def spec_con_dos_repos():
    spec = spec_de_controles()
    spec["config"]["repos"] = {"repo-a": {}, "repo-b": {}}
    spec["config"]["layers"]["capa-a"]["repos"] = ["repo-a", "repo-b"]
    return spec


def test_el_indice_reducido_nombra_el_proyecto_de_engram_del_trabajo_y_como_guardar_en_el_desde_la_instancia():
    seccion = " ".join(seccion_de_los_repos(spec_de_controles()).split())
    for pedazo in ("vive en su propio proyecto", "`mem_current_project` con la ruta del repo como `cwd`", "Busca también ahí",
                   "`mem_save`, ese `project` y sin `session_id`"):
        assert pedazo in seccion, (pedazo, seccion)


def test_el_indice_reducido_apunta_al_claude_md_de_cada_repo_sin_rutas_de_la_maquina():
    for spec in (spec_de_controles(), spec_con_dos_repos()):
        seccion = " ".join(seccion_de_los_repos(spec).split())
        for pedazo in ("lo de cada repo no carga solo aquí", "`CLAUDE.md` (o `AGENTS.md`)", "`workspace.local.json`",
                       "Antes de trabajar en uno, lee su `CLAUDE.md`"):
            assert pedazo in seccion, (pedazo, seccion)
        for ajeno in ("repo-a", "repo-b", "C:/", "C:\\", "@", "tickets/", "writer-"):
            assert ajeno not in seccion, (ajeno, seccion)
    assert dict(t().generar(spec_con_dos_repos()))["CLAUDE.md"] == dict(t().generar(spec_de_controles()))["CLAUDE.md"]


def test_el_indice_completo_sigue_sin_la_seccion_de_los_repos_de_controles():
    texto = textos()["CLAUDE.md"]
    plantilla = (PLANTILLAS / "CLAUDE.md").read_text(encoding="utf-8")
    assert texto == plantilla.replace("{{tickets}}", "tickets").replace("{{nombre}}", NOMBRE), "el completo es su plantilla"
    for pedazo in (SECCION_DE_LOS_REPOS, "session_project_mismatch", "mem_current_project"):
        assert pedazo not in texto, pedazo


def test_la_skill_suma_al_cierre_una_linea_con_cerrar_memorias_solo_si_engram_tiene_memorias_de_bugfix_de_un_repo():
    linea, = [l for l in SKILL_DEL_BOOTSTRAP.read_text(encoding="utf-8").split("\n") if "engram" in l]
    for pedazo in ("Solo si engram está entre tus herramientas", "también diferida", "`mem_current_project` con la ruta del repo", "si la `path` que devuelve es la del repo",
                   '`query: "bugfix"`', '`type: "bugfix"`', '`scope: "project"`', "`limit: 1`", "sin guardar nada",
                   "«- **Un atajo:** `<repo>` ya tiene correcciones guardadas en engram. `/odd-ws:cerrar memorias` te propone cuáles volver reglas.»"):
        assert pedazo in linea, (pedazo, linea)


def test_la_plantilla_reducida_es_lf_sin_bom():
    crudo = (PLANTILLAS / "CLAUDE.controles.md").read_bytes()
    assert b"\r" not in crudo and not crudo.startswith(b"\xef\xbb\xbf") and crudo.endswith(b"\n") and not crudo.endswith(b"\n\n")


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
