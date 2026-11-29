import contextlib
import importlib.util
import io
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_RUTA = AQUI / "podar_revision.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
SKILL_CERRAR = AQUI.parent / "skills" / "cerrar" / "SKILL.md"
REFERENCIA = SKILL_CERRAR.parent / "references" / "poda.md"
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
        shutil.rmtree(raiz, onexc=_quitar)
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
    "2026-11-21-sombra: queda entera, es un caso del modo sombra (4 archivos)\n"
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
                          "2026-11-21-sombra: queda entera, es un caso del modo sombra (13 archivos)\n"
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
