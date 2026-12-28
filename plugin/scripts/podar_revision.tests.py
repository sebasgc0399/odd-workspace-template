import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_RUTA = AQUI / "podar_revision.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
SKILL_CERRAR = AQUI.parent / "skills" / "cerrar" / "SKILL.md"
REFERENCIA = SKILL_CERRAR.parent / "references" / "poda.md"
SKILL_REVISAR = AQUI.parent / "skills" / "revisar" / "SKILL.md"
RECIBO_DE_REVISAR = SKILL_REVISAR.parent / "references" / "recibo.md"
REVISORES = ("revisor-diseno", "revisor-sql")
TICKET = "tickets/T1-algo"


def _cargar():
    spec = importlib.util.spec_from_file_location("podar_revision", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


M = _cargar() if _RUTA.exists() else None


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


@contextlib.contextmanager
def temporal():
    raiz = Path(os.path.realpath(tempfile.mkdtemp(prefix="podar-revision-test-")))
    try:
        (raiz / "gitconfig-global").write_bytes(b"")
        (raiz / "gitconfig-system").write_bytes(b"")
        yield raiz
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(raiz, onexc=_quitar)
        else:
            shutil.rmtree(raiz, onerror=_quitar)
        if raiz.exists():
            SOBRANTES.append(str(raiz))


def _config_aislada(raiz):
    return {"GIT_CONFIG_GLOBAL": str(raiz / "gitconfig-global"), "GIT_CONFIG_SYSTEM": str(raiz / "gitconfig-system"),
            "GIT_CONFIG_NOSYSTEM": "1"}


def git(raiz, cwd, *args):
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    entorno.update(_config_aislada(raiz))
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", "-c", "init.defaultBranch=main", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=entorno)
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout


def correr(raiz, *argv, entorno=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(_config_aislada(raiz))
    env.update(entorno or {})
    r = subprocess.run([sys.executable, str(_RUTA), *map(str, argv)], capture_output=True, text=True, encoding="utf-8",
                       env=env)
    return r.returncode, r.stdout.replace("\r\n", "\n"), r.stderr.replace("\r\n", "\n")


def escribir(carpeta, archivos):
    for rel, texto in archivos.items():
        p = Path(carpeta) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(texto.encode("utf-8"))


def instancia(raiz):
    inst = raiz / "inst"
    inst.mkdir()
    git(raiz, inst, "init", "-q")
    escribir(inst, {"workspace.config.json": "{}\n", TICKET + "/CLAUDE.md": "# T1\n"})
    git(raiz, inst, "add", "-A")
    git(raiz, inst, "commit", "-q", "-m", "base")
    return inst, inst / TICKET


def ronda(ticket, carpeta, repos=("app",), revisores=REVISORES, unidad=False):
    archivos = {"entrada/triaje.json": "{}\n", "corridas/costo.json": "{}\n", "consolidado.md": "rendimiento\n",
                "recibo.json": "{}\n"}
    for repo in repos:
        archivos["entrada/%s.diff" % repo] = "diff --git a/x b/x\n"
        if unidad:
            archivos["entrada/unidad/%s.diff" % repo] = "diff --git a/y b/y\n"
    for revisor in revisores:
        archivos["corridas/%s.md" % revisor] = "# reporte\n"
        archivos["corridas/%s.prompt.txt" % revisor] = "prompt\n"
        archivos["corridas/%s.lecturas.json" % revisor] = "{}\n"
        archivos["corridas/%s.comandos.json" % revisor] = "[]\n"
    escribir(ticket / "revision" / carpeta, archivos)
    return sorted("revision/%s/%s" % (carpeta, rel) for rel in archivos)


def se_van(rutas):
    return sorted(r for r in rutas if r.split("/")[2] == "entrada" and r.endswith(".diff")
                  or r.split("/")[2] == "corridas" and r.count("/") == 3
                  and r.endswith((".prompt.txt", ".lecturas.json", ".comandos.json")))


def en_disco(ticket):
    return sorted(p.relative_to(ticket).as_posix() for p in (ticket / "revision").rglob("*") if p.is_file())


def carpetas(ticket):
    return sorted(p.relative_to(ticket).as_posix() for p in (ticket / "revision").rglob("*") if p.is_dir())


def en_el_indice(raiz, ticket):
    return sorted(git(raiz, ticket, "ls-files", "-z", "--", "revision").split("\0")[:-1])


def foto(raiz, inst, ticket):
    return ({p.relative_to(inst).as_posix(): p.read_bytes() for p in inst.rglob("*") if p.is_file() and ".git" not in p.parts},
            (inst / ".git" / "index").read_bytes(), git(raiz, inst, "status", "--porcelain", "-uall"))


def caso_completo(raiz):
    inst, ticket = instancia(raiz)
    commiteada = ronda(ticket, "2026-11-20-completo")
    git(raiz, inst, "add", "-A")
    git(raiz, inst, "commit", "-q", "-m", "congela la revision")
    suelta = ronda(ticket, "2026-11-21-rapido", unidad=True)
    escribir(ticket / "revision", {"2026-11-21-sombra/entrada/app.diff": "d\n", "2026-11-21-sombra/corridas/r.prompt.txt": "p\n",
                                   "2026-11-21-sombra/corridas/r.md": "m\n", "2026-11-21-sombra/manifest.json": "{}\n",
                                   "notas/entrada/app.diff": "d\n",
                                   "2026-11-18-completo-1/entrada/app.diff": "d\n", "2026-11-18-completo-1/consolidado.md": "c\n",
                                   "no-reemitir.md": "n\n"})
    return inst, ticket, commiteada, suelta


LISTA_DEL_CASO_COMPLETO = (
    "2026-11-18-completo-1: queda entera, no tiene la forma de una ronda (2 archivos)\n"
    "2026-11-20-completo: se van 7, quedan 6\n"
    "2026-11-21-rapido: se van 8 (8 sin commitear), quedan 6\n"
    "2026-11-21-sombra: queda entera, no tiene la forma de una ronda (4 archivos)\n"
    "notas: queda entera, no tiene la forma de una ronda (1 archivo)\n"
    "sueltos en revision/: quedan 1\n"
    "total: se van 15 de 35 archivos, quedan 20\n"
    "lo commiteado (7) sale con git rm y queda en el historial; lo sin commitear (8) se borra del disco, sin historial\n"
)


def test_sin_aplicar_lista_por_carpeta_lo_que_se_va_y_lo_que_queda_y_no_escribe_nada():
    with temporal() as raiz:
        inst, ticket, _, _ = caso_completo(raiz)
        antes = foto(raiz, inst, ticket)
        codigo, salida, error = correr(raiz, ticket)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida == LISTA_DEL_CASO_COMPLETO + "sin --aplicar no se borró nada\n", salida
        assert foto(raiz, inst, ticket) == antes, "el ensayo no escribe nada: ni el disco, ni el índice, ni el status"


def test_con_aplicar_borra_exactamente_lo_listado_y_deja_lo_demas():
    with temporal() as raiz:
        inst, ticket, commiteada, suelta = caso_completo(raiz)
        antes = en_disco(ticket)
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida == LISTA_DEL_CASO_COMPLETO + (
            "podados 15: 7 con git rm, que quedan en el historial y entran en el commit de cierre, y 8 borrados del disco, "
            "sin historial; 1 carpeta vacía quitada\n"), salida
        assert en_disco(ticket) == sorted(set(antes) - set(se_van(commiteada + suelta))), en_disco(ticket)
        assert len(se_van(commiteada + suelta)) == 15
        assert "revision/2026-11-21-rapido/entrada/unidad" not in carpetas(ticket), "la carpeta que quedó vacía se quita"
        assert "revision/2026-11-21-rapido/entrada" in carpetas(ticket), "una carpeta con lo que queda no se toca"
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, "") and salida.endswith("no hay material de medición que podar: no se borró nada\n"), salida


def test_lo_commiteado_sale_con_git_rm_y_queda_en_el_historial():
    with temporal() as raiz:
        inst, ticket, commiteada, suelta = caso_completo(raiz)
        assert correr(raiz, ticket, "--aplicar")[0] == 0
        idos = se_van(commiteada)
        estado = git(raiz, ticket, "status", "--porcelain", "-z", "--", "revision/2026-11-20-completo").split("\0")[:-1]
        assert sorted(estado) == sorted("D  %s/%s" % (TICKET, r) for r in idos), estado
        for ruta in idos:
            assert not (ticket / ruta).exists(), ruta
            git(raiz, inst, "cat-file", "-e", "HEAD:%s/%s" % (TICKET, ruta))
        assert set(en_el_indice(raiz, ticket)) == set(commiteada) - set(idos), en_el_indice(raiz, ticket)


def test_lo_sin_commitear_se_borra_del_disco_aunque_este_stageado_o_cambiado():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        commiteada = ronda(ticket, "2026-11-20-completo", revisores=("revisor-diseno",))
        git(raiz, inst, "add", "-A")
        git(raiz, inst, "commit", "-q", "-m", "congela")
        cambiado = ticket / "revision/2026-11-20-completo/corridas/revisor-diseno.prompt.txt"
        cambiado.write_bytes(b"prompt tapado\n")
        suelta = ronda(ticket, "2026-11-21-rapido", revisores=("revisor-diseno",))
        git(raiz, ticket, "add", "--", "revision/2026-11-21-rapido/entrada/app.diff")
        codigo, salida, error = correr(raiz, ticket)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida.startswith("2026-11-20-completo: se van 4 (1 sin commitear), quedan 5\n"
                                 "2026-11-21-rapido: se van 4 (4 sin commitear), quedan 5\n"), salida
        assert "lo commiteado (3) sale con git rm y queda en el historial; lo sin commitear (5) se borra del disco" in salida, salida
        assert correr(raiz, ticket, "--aplicar")[0] == 0
        idos = se_van(commiteada + suelta)
        assert not any((ticket / r).exists() for r in idos), en_disco(ticket)
        assert not set(idos) & set(en_el_indice(raiz, ticket)), en_el_indice(raiz, ticket)
        assert en_disco(ticket) == sorted(set(commiteada + suelta) - set(idos)), en_disco(ticket)


def test_una_carpeta_sombra_y_una_que_no_es_ronda_quedan_enteras_aunque_traigan_lo_que_se_poda():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        sombra = ronda(ticket, "2026-11-21-sombra")
        otra = ronda(ticket, "2026-11-21-completo-1")
        git(raiz, inst, "add", "-A")
        git(raiz, inst, "commit", "-q", "-m", "casos")
        notas = ronda(ticket, "notas")
        antes = en_disco(ticket), en_el_indice(raiz, ticket)
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida == ("2026-11-21-completo-1: queda entera, no tiene la forma de una ronda (13 archivos)\n"
                          "2026-11-21-sombra: queda entera, no tiene la forma de una ronda (13 archivos)\n"
                          "notas: queda entera, no tiene la forma de una ronda (13 archivos)\n"
                          "total: se van 0 de 39 archivos, quedan 39\n"
                          "no hay material de medición que podar: no se borró nada\n"), salida
        assert (en_disco(ticket), en_el_indice(raiz, ticket)) == antes
        assert en_disco(ticket) == sorted(sombra + otra + notas)


def test_una_ruta_con_comodines_se_borra_literal_y_no_arrastra_lo_que_su_patron_alcanza():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        base = "revision/2026-11-20-completo/corridas/"
        escribir(ticket, {base + "a[!x]b.prompt.txt": "p\n", base + "a/b.prompt.txt": "otro\n", base + "a.md": "r\n"})
        git(raiz, inst, "add", "-A")
        git(raiz, inst, "commit", "-q", "-m", "con comodines")
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida.startswith("2026-11-20-completo: se van 1, quedan 2\n"), salida
        assert en_el_indice(raiz, ticket) == [base + "a.md", base + "a/b.prompt.txt"], en_el_indice(raiz, ticket)
        assert en_disco(ticket) == [base + "a.md", base + "a/b.prompt.txt"], en_disco(ticket)


def test_sin_revision_sin_ticket_o_fuera_de_un_repo_es_un_error_de_uso_y_no_escribe_nada():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        antes = foto(raiz, inst, ticket)
        for argv in ((ticket,), (ticket, "--aplicar")):
            codigo, salida, error = correr(raiz, *argv)
            assert (codigo, salida) == (2, ""), (codigo, salida, error)
            assert error == "podar_revision: %s no tiene revision/, así que no hay nada que podar\n" % ticket, error
        assert foto(raiz, inst, ticket) == antes
        codigo, salida, error = correr(raiz, raiz / "no-existe")
        assert (codigo, salida, error) == (2, "", "podar_revision: no existe la carpeta del ticket %s\n" % (raiz / "no-existe")), error
        fuera = raiz / "fuera" / "T2-x"
        ronda(fuera, "2026-11-20-completo")
        antes = en_disco(fuera)
        codigo, salida, error = correr(raiz, fuera, "--aplicar", entorno={"GIT_CEILING_DIRECTORIES": str(raiz)})
        assert (codigo, salida) == (2, "") and error.startswith("podar_revision: %s no está en un repo git" % fuera), error
        assert en_disco(fuera) == antes
        assert correr(raiz)[0] == 2 and correr(raiz, ticket, "--otra")[0] == 2


def test_sin_nada_que_podar_lo_dice_y_sale_con_0():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        escribir(ticket / "revision" / "2026-11-20-completo", {"consolidado.md": "c\n", "recibo.json": "{}\n",
                                                                "corridas/revisor-diseno.md": "r\n"})
        antes = foto(raiz, inst, ticket)
        for argv in ((ticket,), (ticket, "--aplicar")):
            codigo, salida, error = correr(raiz, *argv)
            assert (codigo, error) == (0, ""), (codigo, salida, error)
            assert salida == ("2026-11-20-completo: se van 0, quedan 3\n"
                              "total: se van 0 de 3 archivos, quedan 3\n"
                              "no hay material de medición que podar: no se borró nada\n"), salida
        assert foto(raiz, inst, ticket) == antes
        (ticket / "revision" / "2026-11-20-completo").rename(ticket / "revision" / "vacia")
        for p in (ticket / "revision" / "vacia").rglob("*"):
            if p.is_file():
                p.unlink()
        codigo, salida, error = correr(raiz, ticket)
        assert (codigo, salida, error) == (0, "total: se van 0 de 0 archivos, quedan 0\n"
                                              "no hay material de medición que podar: no se borró nada\n", ""), salida


def test_si_git_rm_falla_sale_con_1_y_no_borra_lo_sin_commitear():
    with temporal() as raiz:
        inst, ticket, commiteada, suelta = caso_completo(raiz)
        (inst / ".git" / "index.lock").write_bytes(b"")
        antes = en_disco(ticket)
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert codigo == 1, (codigo, salida, error)
        assert error.startswith("podar_revision: git rm falló después de podar 0 de 15: ") and "index.lock" in error, error
        assert en_disco(ticket) == antes, "con git rm en falla no se borra nada de lo sin commitear"
        (inst / ".git" / "index.lock").unlink()
        assert correr(raiz, ticket, "--aplicar")[0] == 0


def test_un_entorno_de_git_ajeno_no_lo_mueve():
    with temporal() as raiz:
        inst, ticket, _, _ = caso_completo(raiz)
        ajeno = {"GIT_INDEX_FILE": str(raiz / "no-existe" / "index"), "GIT_DIR": str(raiz / "no-existe" / ".git"),
                 "GIT_WORK_TREE": str(raiz)}
        assert correr(raiz, ticket, entorno=ajeno) == (0, LISTA_DEL_CASO_COMPLETO + "sin --aplicar no se borró nada\n", "")
        assert correr(raiz, ticket, "--aplicar", entorno=ajeno)[0] == 0
        assert not (raiz / "no-existe").exists()
        assert "D  %s/revision/2026-11-20-completo/entrada/app.diff" % TICKET in git(raiz, inst, "status", "--porcelain")


def test_la_regla_de_lo_que_se_va_es_la_del_spec():
    assert M is not None, "falta plugin/scripts/podar_revision.py"
    van = ("entrada/app.diff", "entrada/unidad/app.diff", "corridas/r.prompt.txt", "corridas/r.lecturas.json",
           "corridas/r.comandos.json")
    quedan = ("consolidado.md", "recibo.json", "corridas/r.md", "corridas/costo.json", "entrada/triaje.json",
              "corridas/sub/r.prompt.txt", "r.lecturas.json", "entrada/app.diff.orig", "notas.md")
    assert [r for r in van if not M.se_va(r)] == [], "estas se van"
    assert [r for r in quedan if M.se_va(r)] == [], "estas quedan"
    assert M.CARPETA_RE.pattern == importlib.import_module("recibo").CARPETA_RE.pattern


# ---------------------------------------------------------------- lo que dice cerrar

MARCADOR_RE = re.compile(r"<[^<>]+>")
OPCION_RE = re.compile(r"(?<![\w-])--[a-z][a-z-]*")


def comandos_de_poda(texto):
    comandos = []
    for linea in texto.split("\n"):
        for m in re.finditer(r'podar_revision\.py"((?:[ \t]+[^\s`]+)*)', linea):
            comandos.append(shlex.split(MARCADOR_RE.sub("x", m.group(1))))
    return comandos


def problemas_de_los_comandos(texto):
    parser = M.construir_parser()
    opciones = {opcion for accion in parser._actions for opcion in accion.option_strings}
    comandos = comandos_de_poda(texto)
    problemas = [] if len(comandos) >= 2 else ["se esperaban el ensayo y el --aplicar de podar_revision.py, hay %d" % len(comandos)]
    for argv in comandos:
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                parser.parse_args(argv)
        except SystemExit:
            problemas.append("el parser de podar_revision.py rechaza %s" % argv)
    for argv in comandos:
        problemas += ["%s nombra %s, que podar_revision.py no tiene" % (argv, t) for t in argv if OPCION_RE.fullmatch(t) and t not in opciones]
    if not any("--aplicar" in argv for argv in comandos) or all("--aplicar" in argv for argv in comandos):
        problemas.append("hacen falta el ensayo sin --aplicar y la poda con --aplicar")
    return problemas


def seccion(texto, titulo):
    inicio = texto.index("\n" + titulo)
    fin = texto.find("\n## ", inicio + 1)
    return texto[inicio:fin if fin >= 0 else len(texto)]


def test_cerrar_muestra_la_poda_en_la_propuesta_y_la_corre_antes_del_commit_de_cierre():
    nucleo = SKILL_CERRAR.read_text(encoding="utf-8")
    assert "references/poda.md" in seccion(nucleo, "## 4."), "la propuesta del paso 4 no abre references/poda.md"
    paso_9 = seccion(nucleo, "## 9.")
    assert "references/poda.md" in paso_9 and "--aplicar" in paso_9, "el paso 9 no corre la poda"
    assert paso_9.index("references/poda.md") < paso_9.index("git add"), "la poda va antes del git add del cierre"
    referencia = REFERENCIA.read_text(encoding="utf-8")
    assert problemas_de_los_comandos(referencia) == [], problemas_de_los_comandos(referencia)
    mutada = referencia.replace('podar_revision.py" "<ticket>" --aplicar', 'podar_revision.py" "<ticket>" --aplica', 1)
    assert mutada != referencia and problemas_de_los_comandos(mutada), "control positivo: una opción que no existe se detecta"
    for pedazo in ("sin historial", "git rm", "-sombra", "sí"):
        assert pedazo in referencia, pedazo


def _enlace_a_carpeta(enlace, destino):
    enlace.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(destino)], capture_output=True)
        assert r.returncode == 0, r.stderr
    else:
        os.symlink(str(destino), str(enlace), target_is_directory=True)


def _ronda_con_enlace_afuera(raiz):
    inst, ticket = instancia(raiz)
    archivos = ronda(ticket, "2026-11-20-completo")
    afuera = raiz / "afuera"
    escribir(afuera, {"secreto.diff": "NO BORRAR\n"})
    enlace = ticket / "revision" / "2026-11-20-completo" / "entrada" / "enlace"
    _enlace_a_carpeta(enlace, afuera)
    return inst, ticket, archivos, afuera, enlace


def test_un_enlace_a_una_carpeta_de_afuera_no_se_sigue_y_lo_de_afuera_queda():
    with temporal() as raiz:
        inst, ticket, archivos, afuera, enlace = _ronda_con_enlace_afuera(raiz)
        if os.name == "nt":
            assert M._es_punto_de_reparse(str(enlace)), "un junction se reconoce por su atributo, sin is_junction"
        codigo, salida, _ = correr(raiz, ticket)
        assert codigo == 0, salida
        assert "2026-11-20-completo: se van %d" % len(se_van(archivos)) in salida, salida
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert codigo == 0, error
        assert (afuera / "secreto.diff").read_text(encoding="utf-8") == "NO BORRAR\n"


def test_una_ruta_del_plan_que_cae_fuera_de_revision_frena_sin_borrar_nada():
    with temporal() as raiz:
        inst, ticket, archivos, afuera, enlace = _ronda_con_enlace_afuera(raiz)
        antes = en_disco(ticket)
        original = M._archivos

        def baja_por_el_enlace(carpeta, prefijo=""):
            salida = original(carpeta, prefijo)
            return salida + ["2026-11-20-completo/entrada/enlace/secreto.diff"] if prefijo == "" else salida

        viejo = {k: os.environ.get(k) for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
        os.environ.update({k: v for k, v in _config_aislada(raiz).items() if k in viejo})
        M._archivos, error = baja_por_el_enlace, io.StringIO()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(error):
                codigo = M.main([str(ticket), "--aplicar"])
        finally:
            M._archivos = original
            for k, v in viejo.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        assert codigo == 1, error.getvalue()
        assert "fuera de revision/" in error.getvalue() and "no se borró nada" in error.getvalue(), error.getvalue()
        assert (afuera / "secreto.diff").read_text(encoding="utf-8") == "NO BORRAR\n"
        assert en_disco(ticket) == antes, "frena antes de borrar cualquier cosa"


# ---------------------------------------------------------------- el commit del sello (--quedan)

UNIDAD = "2026-11-21-completo"
CADENA = ("2026-11-20-completo", "2026-11-20-completo-2", UNIDAD)


def recibo(ticket, carpeta, previo=None):
    datos = {"version": 1, "ticket": "T1-algo", "repos": []}
    if previo is not None:
        datos["previo"] = previo
    escribir(ticket / "revision" / carpeta, {"recibo.json": json.dumps(datos) + "\n"})


def caso_con_cadena(raiz):
    inst, ticket = instancia(raiz)
    rutas = ronda(ticket, CADENA[0]) + ronda(ticket, CADENA[1], revisores=("revisor-diseno",), unidad=True)
    rutas += ronda(ticket, CADENA[2], revisores=("revisor-diseno", "revisor-sql"), unidad=True)
    recibo(ticket, CADENA[1], "revision/" + CADENA[0])
    recibo(ticket, CADENA[2], "revision/" + CADENA[1])
    extras = {UNIDAD + "/corridas/sub/r.prompt.txt": "p\n", UNIDAD + "/notas.md": "n\n",
              UNIDAD + "/entrada/app.diff.orig": "o\n"}
    escribir(ticket / "revision", extras)
    rutas += ["revision/" + r for r in extras]
    otra = ronda(ticket, "2026-11-19-rapido")
    escribir(ticket / "revision", {"2026-11-21-sombra/entrada/app.diff": "d\n", "2026-11-21-sombra/corridas/r.md": "m\n",
                                   "notas/consolidado.md": "c\n", "no-reemitir.md": "n\n"})
    return inst, ticket, sorted(rutas), otra


def test_quedan_lista_el_complemento_de_la_poda_en_cada_ronda_de_la_cadena_previo():
    with temporal() as raiz:
        inst, ticket, cadena, otra = caso_con_cadena(raiz)
        antes = foto(raiz, inst, ticket)
        codigo, salida, error = correr(raiz, ticket, "--quedan", UNIDAD)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        quedan = sorted(set(cadena) - set(se_van(cadena)))
        assert salida == "".join("%s/%s\n" % (TICKET, r) for r in quedan), salida
        listadas = {linea[len(TICKET) + 1:] for linea in salida.splitlines()}
        assert not listadas & set(se_van(cadena)) and listadas | set(se_van(cadena)) == set(cadena), "complemento exacto"
        assert not listadas & set(otra), "una ronda fuera de la cadena previo no entra"
        assert foto(raiz, inst, ticket) == antes, "--quedan solo lista"
        codigo, plan, _ = correr(raiz, ticket)
        for carpeta in CADENA:
            n = sum(1 for r in listadas if r.split("/")[1] == carpeta)
            assert re.search(r"^%s: se van \d+ \(\d+ sin commitear\), quedan %d$" % (re.escape(carpeta), n), plan, re.M), (carpeta, n, plan)
        codigo, salida, error = correr(raiz, ticket, "--quedan", CADENA[0])
        assert codigo == 0 and salida == "".join("%s/%s\n" % (TICKET, r) for r in quedan if r.split("/")[1] == CADENA[0]), salida


def test_despues_del_commit_del_sello_la_poda_no_saca_nada_del_historial():
    with temporal() as raiz:
        inst, ticket, cadena, otra = caso_con_cadena(raiz)
        codigo, salida, error = correr(raiz, ticket, "--quedan", UNIDAD)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        git(raiz, ticket, "add", "--", *(":/" + linea for linea in salida.splitlines()))
        git(raiz, inst, "commit", "-q", "-m", "chore(T1): sella la revision")
        en_head = set(git(raiz, inst, "ls-tree", "-r", "--name-only", "-z", "HEAD", "--", TICKET + "/revision").split("\0")[:-1])
        assert en_head == {TICKET + "/" + r for r in set(cadena) - set(se_van(cadena))}, sorted(en_head)
        codigo, plan, error = correr(raiz, ticket)
        assert (codigo, error) == (0, ""), (codigo, plan, error)
        van = len(se_van(cadena + otra))
        assert "lo commiteado" not in plan and plan.endswith(
            "lo sin commitear (%d) se borra del disco, sin historial\nsin --aplicar no se borró nada\n" % van), plan
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert "podados %d: %d borrados del disco, sin historial" % (van, van) in salida, salida
        estado = git(raiz, inst, "status", "--porcelain", "-uno")
        assert estado == "", "nada de lo commiteado sale con git rm: %r" % estado
        assert all((inst / ruta).is_file() for ruta in en_head), "lo commiteado queda en el disco"
        assert not any((ticket / r).exists() for r in se_van(cadena + otra))


def test_quedan_con_un_error_de_uso_sale_con_2_y_no_lista_nada():
    with temporal() as raiz:
        inst, ticket, cadena, _ = caso_con_cadena(raiz)
        revision = ticket / "revision"
        escribir(revision, {"2026-11-22-rapido/consolidado.md": "c\n", "2026-11-23-rapido/recibo.json": "no es json\n"})
        recibo(ticket, "2026-11-24-rapido", "../2026-11-20-completo")
        recibo(ticket, "2026-11-25-rapido", "revision/2026-11-18-completo")
        recibo(ticket, "2026-11-26-rapido", "revision/2026-11-27-rapido")
        recibo(ticket, "2026-11-27-rapido", "revision/2026-11-26-rapido")
        casos = (
            (("--quedan", UNIDAD, "--aplicar"), "--quedan solo lista"),
            (("--quedan", "2026-11-21-sombra"), "2026-11-21-sombra"),
            (("--quedan", "revision/" + UNIDAD), "revision/" + UNIDAD),
            (("--quedan", "2026-11-30-rapido"), "revision/2026-11-30-rapido"),
            (("--quedan", "2026-11-22-rapido"), "revision/2026-11-22-rapido"),
            (("--quedan", "2026-11-23-rapido"), "revision/2026-11-23-rapido"),
            (("--quedan", "2026-11-24-rapido"), "../2026-11-20-completo"),
            (("--quedan", "2026-11-25-rapido"), "revision/2026-11-18-completo"),
            (("--quedan", "2026-11-26-rapido"), "vuelve a revision/2026-11-26-rapido"),
        )
        antes = foto(raiz, inst, ticket)
        for argv, pedazo in casos:
            codigo, salida, error = correr(raiz, ticket, *argv)
            assert (codigo, salida) == (2, "") and error.startswith("podar_revision: ") and pedazo in error, (argv, codigo, salida, error)
        assert foto(raiz, inst, ticket) == antes
        codigo, salida, error = correr(raiz, raiz / "no-existe", "--quedan", UNIDAD)
        assert (codigo, salida) == (2, "") and "no existe la carpeta del ticket" in error, error
        fuera = raiz / "fuera" / "T2-x"
        ronda(fuera, UNIDAD)
        codigo, salida, error = correr(raiz, fuera, "--quedan", UNIDAD, entorno={"GIT_CEILING_DIRECTORIES": str(raiz)})
        assert (codigo, salida) == (2, "") and error.startswith("podar_revision: %s no está en un repo git" % fuera), error


def test_sin_quedan_el_ensayo_aplicar_y_los_errores_de_uso_dicen_lo_mismo_que_antes():
    with temporal() as raiz:
        inst, ticket, _, _ = caso_completo(raiz)
        assert correr(raiz, ticket) == (0, LISTA_DEL_CASO_COMPLETO + "sin --aplicar no se borró nada\n", "")
        codigo, salida, error = correr(raiz)
        assert codigo == 2 and salida == "" and "the following arguments are required: ticket" in error, error
        codigo, salida, error = correr(raiz, "--aplicar")
        assert codigo == 2 and salida == "" and "the following arguments are required: ticket" in error, error
        codigo, salida, error = correr(raiz, ticket, "--quedan")
        assert codigo == 2 and salida == "" and "--quedan" in error, error
        assert correr(raiz, ticket, "--aplicar")[:2] == (0, LISTA_DEL_CASO_COMPLETO + (
            "podados 15: 7 con git rm, que quedan en el historial y entran en el commit de cierre, y 8 borrados del disco, "
            "sin historial; 1 carpeta vacía quitada\n"))


# ---------------------------------------------------------------- S5: lo stageado y borrado

def test_un_archivo_stageado_y_borrado_del_disco_cuenta_sin_historial():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        commiteada = ronda(ticket, "2026-11-20-completo", revisores=("revisor-diseno",))
        git(raiz, inst, "add", "-A")
        git(raiz, inst, "commit", "-q", "-m", "congela")
        cambiada = ticket / "revision/2026-11-20-completo/corridas/revisor-diseno.prompt.txt"
        cambiada.write_bytes(b"prompt nuevo\n")
        git(raiz, ticket, "add", "--", "revision/2026-11-20-completo/corridas/revisor-diseno.prompt.txt")
        cambiada.unlink()
        ronda(ticket, "2026-11-21-rapido", revisores=("revisor-diseno",))
        git(raiz, ticket, "add", "--", "revision/2026-11-21-rapido/entrada/app.diff")
        (ticket / "revision/2026-11-21-rapido/entrada/app.diff").unlink()
        codigo, salida, error = correr(raiz, ticket)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert salida.startswith("2026-11-20-completo: se van 4 (1 sin commitear), quedan 5\n"
                                 "2026-11-21-rapido: se van 4 (4 sin commitear), quedan 5\n"), salida
        assert "lo commiteado (3) sale con git rm y queda en el historial; lo sin commitear (5) se borra del disco" in salida, salida
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert "podados 8: 3 con git rm, que quedan en el historial y entran en el commit de cierre, y 5 borrados del disco, " \
               "sin historial" in salida, salida
        assert not set(se_van(commiteada)) & set(en_el_indice(raiz, ticket)), en_el_indice(raiz, ticket)
        assert "revision/2026-11-21-rapido/entrada/app.diff" not in en_el_indice(raiz, ticket)


# ---------------------------------------------------------------- S4 (d): los marcadores de OneDrive

DIRECTORIO_CON_REPARSE = 0x10 | 0x400
CLOUD = 0x9000601A
MOUNT_POINT = 0xA0000003
SYMLINK = 0xA000000C
LX_SYMLINK = 0xA000001D


class _OsCon:
    def __init__(self, **cambios):
        self.__dict__.update(cambios)

    def __getattr__(self, nombre):
        return getattr(os, nombre)


def _en_proceso(raiz, argv, carpeta_falsa=None, info=None):
    real = os.lstat

    def lstat(ruta, *args, **kwargs):
        if carpeta_falsa is not None and os.path.normcase(os.path.abspath(ruta)) == os.path.normcase(str(carpeta_falsa)):
            return info
        return real(ruta, *args, **kwargs)

    viejo = {k: os.environ.get(k) for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
    os.environ.update({k: v for k, v in _config_aislada(raiz).items() if k in viejo})
    salida, error, original = io.StringIO(), io.StringIO(), M.os
    M.os = _OsCon(lstat=lstat)
    try:
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            codigo = M.main([str(a) for a in argv])
    finally:
        M.os = original
        for k, v in viejo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return codigo, salida.getvalue(), error.getvalue()


def _marcador(etiqueta=None):
    if etiqueta is None:
        return types.SimpleNamespace(st_file_attributes=DIRECTORIO_CON_REPARSE)
    return types.SimpleNamespace(st_file_attributes=DIRECTORIO_CON_REPARSE, st_reparse_tag=etiqueta)


def _linea(van, quedan):
    return "2026-11-20-completo: se van %d (%d sin commitear), quedan %d\n" % (van, van, quedan)


def test_un_marcador_de_onedrive_no_es_enlace_y_un_junction_o_un_symlink_si():
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        archivos = ronda(ticket, "2026-11-20-completo", revisores=("revisor-diseno",))
        nube = ticket / "revision" / "2026-11-20-completo" / "entrada" / "nube"
        escribir(nube, {"app.diff": "d\n", "notas.md": "n\n"})
        van, quedan = len(se_van(archivos)), len(archivos) - len(se_van(archivos))
        sin_la_nube, con_la_nube = _linea(van, quedan), _linea(van + 1, quedan + 1)
        casos = (("OneDrive", _marcador(CLOUD), con_la_nube),
                 ("junction", _marcador(MOUNT_POINT), sin_la_nube),
                 ("symlink", _marcador(SYMLINK), sin_la_nube),
                 ("sustituto de nombre", _marcador(LX_SYMLINK), sin_la_nube),
                 ("Python 3.7, sin st_reparse_tag", _marcador(), sin_la_nube))
        for nombre, info, esperada in casos:
            codigo, salida, error = _en_proceso(raiz, [ticket], nube, info)
            assert (codigo, error) == (0, ""), (nombre, codigo, salida, error)
            assert salida.startswith(esperada), (nombre, salida)
        codigo, salida, error = _en_proceso(raiz, [ticket, "--aplicar"], nube, _marcador(CLOUD))
        assert (codigo, error) == (0, "") and salida.startswith(con_la_nube), (salida, error)
        assert not (nube / "app.diff").exists() and (nube / "notas.md").read_text(encoding="utf-8") == "n\n"


def test_un_junction_o_symlink_de_verdad_sigue_sin_seguirse():
    with temporal() as raiz:
        inst, ticket, archivos, afuera, enlace = _ronda_con_enlace_afuera(raiz)
        assert M._es_punto_de_reparse(str(enlace)) == (os.name == "nt"), "un junction es enlace; un symlink lo ve is_symlink"
        assert not M._es_punto_de_reparse(str(ticket / "revision")), "una carpeta común no es enlace"
        codigo, salida, error = _en_proceso(raiz, [ticket, "--aplicar"])
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        quedan = len(archivos) - len(se_van(archivos)) + (0 if os.name == "nt" else 1)
        assert salida.startswith(_linea(len(se_van(archivos)), quedan)), ("un symlink queda como un archivo, sin seguirse", salida)
        assert (afuera / "secreto.diff").read_text(encoding="utf-8") == "NO BORRAR\n" and enlace.exists()


def test_un_junction_tomado_por_un_marcador_lo_frena_la_guarda_sin_borrar_nada():
    with temporal() as raiz:
        inst, ticket, archivos, afuera, enlace = _ronda_con_enlace_afuera(raiz)
        antes = en_disco(ticket)
        codigo, salida, error = _en_proceso(raiz, [ticket, "--aplicar"], enlace, _marcador(CLOUD))
        assert (afuera / "secreto.diff").read_text(encoding="utf-8") == "NO BORRAR\n"
        if os.name == "nt":
            assert codigo == 1 and "fuera de revision/" in error and "no se borró nada" in error, (codigo, salida, error)
            assert en_disco(ticket) == antes, "frena antes de borrar cualquier cosa"
        else:
            assert (codigo, error) == (0, ""), "un symlink lo ve is_symlink antes que la etiqueta: %s" % error


# ---------------------------------------------------------------- lo que dicen revisar y cerrar del sello

def test_revisar_commitea_al_sellar_lo_que_lista_quedan_y_la_poda_lo_espera():
    nucleo = SKILL_REVISAR.read_text(encoding="utf-8")
    despues = nucleo[nucleo.index("\n## Después de la revisión"):]
    assert "references/recibo.md" in despues and "commitea" in despues, despues
    referencia = RECIBO_DE_REVISAR.read_text(encoding="utf-8")
    comandos = comandos_de_poda(referencia)
    assert comandos == [["x", "--quedan", "x"]], comandos
    with contextlib.redirect_stderr(io.StringIO()):
        args = M.construir_parser().parse_args(comandos[0])
    assert args.quedan == "x" and not args.aplicar
    commit = seccion(referencia, "## El commit del sello")
    for pedazo in ("git add -- ':/<ruta>'", "ask_before_commit", "previo", "--no-verify", "push"):
        assert pedazo in commit, pedazo
    poda = seccion(REFERENCIA.read_text(encoding="utf-8"), "## El ensayo")
    assert "--quedan" in poda and "esperado" in poda and "sin historial" in poda, poda


def test_el_estado_del_ticket_pasa_a_en_progreso_al_abrir_y_a_en_revision_solo_si_el_cambio_va_a_un_lider_o_a_un_pr():
    abrir = (AQUI.parent / "skills" / "abrir" / "SKILL.md").read_text(encoding="utf-8")
    llenar = " ".join(seccion(abrir, "## 3. Llenar el ticket").split())
    assert "`Estado: en progreso`" in llenar and "`Estado: nuevo`" in llenar and "backlog" in llenar, llenar
    backlog = " ".join((AQUI.parent / "skills" / "abrir" / "references" / "backlog-y-alcance.md").read_text(encoding="utf-8").split())
    retomar = backlog.split("## Retomar un ticket del backlog")[1].split(" ## ")[0]
    assert "`Estado`" in retomar and "`en progreso`" in retomar and "con Edit" in retomar, retomar
    for texto, titulo in ((RECIBO_DE_REVISAR, "## El commit del sello"), (SKILL_CERRAR.parent / "references" / "entrega.md", "## La foto de la entrega")):
        parte = " ".join(seccion(texto.read_text(encoding="utf-8"), titulo).split())
        for pedazo in ("`en revisión`", "a un líder", "a un PR", "con Edit", "solo"):
            assert pedazo in parte, (titulo, pedazo, parte)
    assert "no entra al commit del sello" in " ".join(seccion(RECIBO_DE_REVISAR.read_text(encoding="utf-8"), "## El commit del sello").split())


def test_la_tabla_de_corridas_queda_en_la_poda_y_quedan_la_lista_para_el_commit_del_sello():
    assert M.se_poda(UNIDAD, "corridas/revisor-sql.prompt.txt"), "control positivo"
    assert not M.se_poda(UNIDAD, "corridas/tabla.json"), "la tabla de corridas no es material de medición"
    with temporal() as raiz:
        inst, ticket = instancia(raiz)
        rutas = ronda(ticket, UNIDAD)
        tabla = "revision/%s/corridas/tabla.json" % UNIDAD
        escribir(ticket, {tabla: json.dumps({"corridas": [{"nombre": "revisor-diseno-r1", "agentId": "a1"}]}) + "\n"})
        recibo(ticket, UNIDAD)
        codigo, salida, error = correr(raiz, ticket, "--quedan", UNIDAD)
        assert (codigo, error) == (0, "") and "%s/%s\n" % (TICKET, tabla) in salida, (codigo, salida, error)
        codigo, salida, error = correr(raiz, ticket, "--aplicar")
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert (ticket / tabla).is_file(), en_disco(ticket)
        assert not any((ticket / r).exists() for r in se_van(rutas)), "control positivo: la poda sí corrió"


def test_revisar_guarda_la_tabla_de_corridas_en_la_ronda_al_lanzarlas_y_la_lee_de_ahi_tras_compactar():
    nucleo = SKILL_REVISAR.read_text(encoding="utf-8")
    corridas = " ".join(seccion(nucleo, "## 4.").split())
    for pedazo in ("Al lanzarlas, guarda la tabla", "en `corridas/tabla.json` de la ronda (`references/rescate.md`)",
                   "tras compactar, léela de ahí"):
        assert pedazo in corridas, (pedazo, corridas)
    assert "`--corrida` sale de la tabla" in seccion(nucleo, "## 6."), "el rescate no toma las corridas de la tabla"
    tabla = seccion((SKILL_REVISAR.parent / "references" / "rescate.md").read_text(encoding="utf-8"), "## La tabla de corridas")
    ejemplo = json.loads(tabla.split("```json\n", 1)[1].split("```", 1)[0])
    assert [sorted(c) for c in ejemplo["corridas"]] == [["agentId", "nombre"]] * 2, ejemplo
    texto = " ".join(tabla.split())
    for pedazo in ("antes de esperarlas", "`task_id` en Pi", "`task_name`", "`thread_id`", "va en `null`",
                   "Reescríbela cuando cambie un id", "el rescate y su costo", "la consolidación",
                   "nunca de la memoria ni del transcript", "`podar_revision.py --quedan` la lista"):
        assert pedazo in texto, (pedazo, texto)
    sello = " ".join(seccion(RECIBO_DE_REVISAR.read_text(encoding="utf-8"), "## El commit del sello").split())
    assert "`corridas/costo.json`, `corridas/tabla.json`" in sello, sello


def test_el_item_5_de_cerrar_dice_lee_y_la_9_1_de_revisar_nombra_cuando_no_va_el_diff_de_la_unidad():
    propuesta = seccion(SKILL_CERRAR.read_text(encoding="utf-8"), "## 4.")
    item = next(linea for linea in propuesta.split("\n") if linea.startswith("5. "))
    assert "lee `references/poda.md`" in item, item
    cierre = seccion(SKILL_REVISAR.read_text(encoding="utf-8"), "## 9.")
    item = next(linea for linea in cierre.split("\n") if linea.startswith("1. "))
    assert "diff de la unidad" in item and "toda la unidad" in item, item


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
