import contextlib
import json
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
SKILLS = AQUI.parent / "skills"
ABRIR = SKILLS / "abrir" / "SKILL.md"
REFERENCIAS_DE_ABRIR = ABRIR.parent / "references"
RECIBO = SKILLS / "revisar" / "references" / "recibo.md"
CERRAR = SKILLS / "cerrar" / "SKILL.md"
REFERENCIAS_DE_CERRAR = CERRAR.parent / "references"
PAQUETES = SKILLS / "paquetes" / "SKILL.md"
SOBRANTES = []
UN_PASO_RE = re.compile(r'git add -- (?P<rutas>[^`\n]+?) && git commit -m "(?P<mensaje>[^"\n]+)" -- (?P<mismas>[^`\n]+)')
UN_PASO_PS_RE = re.compile(r'git add -- (?P<rutas>[^`\n]+?); if \(\$LASTEXITCODE -eq 0\) \{ '
                           r'git commit -m "(?P<mensaje>[^"\n]+)" -- (?P<mismas>[^`\n]+?) \}')
POWERSHELL = shutil.which("powershell.exe")
GIT_ADD_RE = re.compile(r"git add -- ")
COMMIT_CON_MENSAJE_RE = re.compile(r"git commit -m ")
BLOQUE_JSON_RE = re.compile(r"```json\n(.*?)\n\s*```", re.S)
SIN_NADA_QUE_COMMITEAR = ("nothing to commit", "no changes added to commit")
PIDEN_LOS_CUATRO = ("`index.lock`", "espera a que ese commit termine", "cuando git borra el lock",
                   "su pre-commit corre las pruebas de las reglas", "reintenta el mismo comando una vez", "sin borrar el lock",
                   "mira de cuándo es", "Con más de diez minutos, casi siempre es de un commit que se cortó", "para que lo borre si nadie más está commiteando",
                   "«Nada para commitear» es un aviso", "`nothing to commit`", "`no changes added to commit`",
                   "no digas que commiteaste", "se queda en el índice")
TICKET = "tickets/T-1-algo"
SUSTITUTOS = {"<ticket>": TICKET, "<id>": "T-1", "<archivo>": "instancia"}


def leer(ruta):
    return ruta.read_text(encoding="utf-8")


def seccion(texto, titulo):
    nivel = len(titulo) - len(titulo.lstrip("#"))
    partes, dentro, en_bloque = [], False, False
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("```"):
            en_bloque = not en_bloque
        elif not en_bloque and linea.startswith("#"):
            if dentro and len(linea) - len(linea.lstrip("#")) <= nivel:
                break
            dentro = dentro or linea.startswith(titulo)
        if dentro:
            partes.append(linea)
    assert partes, "no está la sección %r" % titulo
    return "\n".join(partes)


def plano(texto):
    return " ".join(texto.split())


def commit_de_abrir():
    paso_8 = seccion(leer(ABRIR), "## 8. Mostrar, escribir y cerrar")
    paso_8_4 = paso_8[paso_8.index("4. **Commitea el ticket"):paso_8.index("\n5. **Di qué")]
    assert "`references/commit.md`" in paso_8_4, paso_8_4
    return paso_8_4 + "\n" + leer(REFERENCIAS_DE_ABRIR / "commit.md")


def commits():
    paquetes = seccion(leer(PAQUETES), "## Después de importar o actualizar")
    return {
        "abrir": commit_de_abrir(),
        "el sello de revisar": seccion(leer(RECIBO), "## El commit del sello"),
        "cerrar": seccion(leer(REFERENCIAS_DE_CERRAR / "entrega.md"), "## El commit de cierre"),
        "paquetes": paquetes[paquetes.index("\n4. "):],
    }


def commits_que_remiten():
    alcance = leer(REFERENCIAS_DE_ABRIR / "backlog-y-alcance.md")
    entrega = leer(REFERENCIAS_DE_CERRAR / "entrega.md")
    return {
        "abrir, renombrar": (seccion(alcance, "## Renombrar un ticket"), "paso 8.4"),
        "abrir, partir": (seccion(alcance, "## Partir un ticket"), "paso 8.4"),
        "abrir, siembra": (seccion(leer(REFERENCIAS_DE_ABRIR / "siembra.md"), "## Lo que queda en el ticket"), "paso 8.4"),
        "cerrar, la entrega": (seccion(entrega, "## La entrega después del cierre"), "«El commit de cierre»"),
        "cerrar memorias": (seccion(leer(REFERENCIAS_DE_CERRAR / "memorias.md"), "### M5. El commit"), "«El commit de cierre»"),
    }


def todos_los_commits():
    return {**commits(), **{nombre: texto for nombre, (texto, _) in commits_que_remiten().items()}}


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


@contextlib.contextmanager
def temporal():
    base = Path(os.path.realpath(tempfile.mkdtemp(prefix="commits-por-ruta-")))
    try:
        (base / "gitconfig-global").write_bytes(b"")
        (base / "gitconfig-system").write_bytes(b"")
        yield base
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(base, onexc=_forzar_borrado)
        else:
            shutil.rmtree(base, onerror=_forzar_borrado)
        if base.exists():
            SOBRANTES.append(str(base))


def entorno(base):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": str(base / "gitconfig-global"), "GIT_CONFIG_SYSTEM": str(base / "gitconfig-system"),
                "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C", "LANG": "C", "LANGUAGE": "C"})
    return env


def correr(base, cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=entorno(base))


def git(base, cwd, *args):
    r = correr(base, cwd, *args)
    assert r.returncode == 0, "git %s falló: %s" % (" ".join(args), r.stderr)
    return r.stdout


def escribir(raiz, relativa, texto):
    ruta = raiz / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def instancia(base, archivos):
    raiz = base / "instancia"
    raiz.mkdir()
    git(base, raiz, "init", "-q", "-b", "main")
    for clave, valor in (("user.name", "t"), ("user.email", "t@t"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        git(base, raiz, "config", clave, valor)
    for relativa, texto in archivos.items():
        escribir(raiz, relativa, texto)
    git(base, raiz, "add", "-A")
    git(base, raiz, "commit", "-q", "-m", "base")
    return raiz


def del_ultimo_commit(base, raiz):
    return sorted(git(base, raiz, "show", "--name-only", "--no-renames", "--format=", "HEAD").split())


def stageado(base, raiz):
    return sorted(git(base, raiz, "diff", "--cached", "--name-only").split())


def correr_en_un_paso(base, cwd, linea):
    for comando in linea.split(" && "):
        argv = shlex.split(comando)
        assert argv[0] == "git", comando
        r = correr(base, cwd, *argv[1:])
        if r.returncode != 0:
            return r
    return r


def en_powershell(base, cwd, linea):
    return subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", linea], cwd=str(cwd), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=entorno(base))


def con_rutas(texto, paso, rutas):
    return (texto[paso.start():paso.start("rutas")] + rutas + texto[paso.end("rutas"):paso.start("mismas")] + rutas
            + texto[paso.end("mismas"):paso.end()])


# ---------------------------------------------------------------- S2: el texto de los cuatro flujos

def test_s2_cada_flujo_agrega_y_commitea_por_las_mismas_rutas_en_un_solo_comando():
    for nombre, texto in todos_los_commits().items():
        pasos = list(UN_PASO_RE.finditer(texto))
        en_ps = list(UN_PASO_PS_RE.finditer(texto))
        assert pasos, (nombre, "falta el git add -- <rutas> && git commit -m \"…\" -- <rutas>", texto)
        assert len(GIT_ADD_RE.findall(texto)) == len(pasos) + len(en_ps), (nombre, "un git add -- suelto, sin su commit en el mismo comando")
        for paso in pasos + en_ps:
            assert paso.group("rutas").strip() == paso.group("mismas").strip(), (nombre, paso.group(0))
            assert paso.group("mensaje").startswith("chore("), (nombre, paso.group(0))
        sin_pasos = UN_PASO_PS_RE.sub("", UN_PASO_RE.sub("", texto))
        assert not COMMIT_CON_MENSAJE_RE.search(sin_pasos), (nombre, "un git commit -m que commitea todo el índice")


def test_s2_cada_comando_de_un_paso_tiene_su_forma_de_powershell_con_las_mismas_rutas_y_el_mismo_mensaje():
    for nombre, texto in todos_los_commits().items():
        en_bash = [(p.group("rutas"), p.group("mensaje")) for p in UN_PASO_RE.finditer(texto)]
        en_ps = [(p.group("rutas"), p.group("mensaje")) for p in UN_PASO_PS_RE.finditer(texto)]
        assert en_bash == en_ps, (nombre, "cada comando de un paso, también en PowerShell", en_bash, en_ps)
        assert "Windows, en PowerShell" in texto and "no acepta `&&`" in plano(texto), (nombre, plano(texto))
        assert "if ($?)" not in texto, (nombre, "$? sale en falso si git escribe un aviso por stderr: se mira $LASTEXITCODE")


def test_s2_ningun_flujo_saca_del_indice_lo_ajeno():
    for nombre, texto in todos_los_commits().items():
        assert "git reset" not in texto, (nombre, texto)


def test_s2_los_cuatro_flujos_reintentan_una_vez_ante_un_index_lock_y_avisan_si_no_hay_nada_para_commitear():
    for nombre, texto in commits().items():
        for pedazo in PIDEN_LOS_CUATRO:
            assert pedazo in plano(texto), (nombre, pedazo, plano(texto))
    for nombre, (texto, remite) in commits_que_remiten().items():
        assert remite in plano(texto), (nombre, remite, plano(texto))
    assert "porque ya se commiteó, sigue" not in plano(commits()["el sello de revisar"]), "«nada para commitear» ya no es un «sigue»"
    for nombre, texto in commits().items():
        assert "unos segundos" not in texto, (nombre, "la espera es la del commit de la otra sesión, no unos segundos")


def test_s2_cerrar_sigue_pidiendo_el_si_antes_de_su_commit_y_su_paso_9_manda_a_la_receta_por_ruta():
    nucleo = seccion(leer(CERRAR), "## 9. El commit de cierre")
    assert "«El commit de cierre» en `references/entrega.md`" in plano(nucleo), plano(nucleo)
    commit = plano(commits()["cerrar"])
    for pedazo in ("**commitea sin volver a preguntar**", '"ask_before_commit": true', "`':/<ticket>/revision'`",
                   "entra entero solo si estuvo en la propuesta"):
        assert pedazo in commit, (pedazo, commit)


# ---------------------------------------------------------------- S2: lo que git hace con esos comandos

def test_s2_git_commit_por_ruta_deja_en_el_indice_lo_que_stageo_otra_sesion_y_commitear_el_indice_se_lo_llevaba():
    archivos = {TICKET + "/CLAUDE.md": "# T-1\n", "otra.md": "de otra sesión\n"}
    with temporal() as base:
        raiz = instancia(base, archivos)
        escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\nescrito\n")
        escribir(raiz, "otra.md", "de otra sesión, stageado\n")
        git(base, raiz, "add", "--", "otra.md")
        git(base, raiz, "add", "--", ":/" + TICKET)
        git(base, raiz, "commit", "-q", "-m", "chore(T-1): como antes")
        assert del_ultimo_commit(base, raiz) == ["otra.md", TICKET + "/CLAUDE.md"], "control: commitear el índice se lleva lo de la otra sesión"
    with temporal() as base:
        raiz = instancia(base, archivos)
        escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\nescrito\n")
        escribir(raiz, TICKET + "/nuevo.md", "nuevo\n")
        escribir(raiz, "otra.md", "de otra sesión, stageado\n")
        git(base, raiz, "add", "--", "otra.md")
        r = correr_en_un_paso(base, raiz / TICKET, "git add -- ':/%s' && git commit -q -m \"chore(T-1): por ruta\" -- ':/%s'" % (TICKET, TICKET))
        assert r.returncode == 0, r.stderr
        assert del_ultimo_commit(base, raiz) == [TICKET + "/CLAUDE.md", TICKET + "/nuevo.md"], del_ultimo_commit(base, raiz)
        assert git(base, raiz, "log", "-1", "--format=%s").strip() == "chore(T-1): por ruta"
        assert stageado(base, raiz) == ["otra.md"], "lo de la otra sesión sigue stageado"


def test_s2_la_forma_de_powershell_de_cada_flujo_commitea_solo_sus_rutas_y_la_de_bash_ahi_no_corre():
    if POWERSHELL is None:
        print("      (sin powershell.exe: se salta)")
        return
    rutas = "':/%s'" % TICKET
    with temporal() as base:
        raiz = instancia(base, {TICKET + "/CLAUDE.md": "# T-1\n", "otra.md": "o\n"})
        escribir(raiz, "otra.md", "o2\n")
        git(base, raiz, "add", "--", "otra.md")
        escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\ncontrol\n")
        bash = con_rutas(commit_de_abrir(), next(UN_PASO_RE.finditer(commit_de_abrir())), rutas)
        r = en_powershell(base, raiz, bash)
        assert r.returncode != 0 and "ParserError" in r.stderr, ("control: PowerShell 5.1 no acepta &&", bash, r.returncode, r.stderr)
        assert git(base, raiz, "log", "-1", "--format=%s").strip() == "base", "control: con el ParserError no corre nada"
        for nombre, texto in todos_los_commits().items():
            en_ps = list(UN_PASO_PS_RE.finditer(texto))
            assert len(en_ps) == len(UN_PASO_RE.findall(texto)), (nombre, "falta la forma de PowerShell que se corre aquí")
            for i, paso in enumerate(en_ps):
                escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\n%s %d\n" % (nombre, i))
                linea = con_rutas(texto, paso, rutas)
                r = en_powershell(base, raiz, linea)
                assert r.returncode == 0, (nombre, linea, r.stdout, r.stderr)
                assert git(base, raiz, "log", "-1", "--format=%s").strip() == paso.group("mensaje"), (nombre, linea)
                assert del_ultimo_commit(base, raiz) == [TICKET + "/CLAUDE.md"], (nombre, del_ultimo_commit(base, raiz))
                assert stageado(base, raiz) == ["otra.md"], (nombre, "lo de la otra sesión sigue stageado")


def test_s2_los_borrados_de_la_poda_y_de_un_renombre_entran_por_ruta():
    with temporal() as base:
        raiz = instancia(base, {TICKET + "/revision/r1/entrada/a.diff": "diff\n", TICKET + "/revision/r1/consolidado.md": "c\n",
                                "tickets/T-2-viejo/CLAUDE.md": "# T-2\n", "otra.md": "o\n"})
        git(base, raiz, "rm", "-q", "--", TICKET + "/revision/r1/entrada/a.diff")
        escribir(raiz, "otra.md", "o2\n")
        git(base, raiz, "add", "--", "otra.md")
        r = correr_en_un_paso(base, raiz, "git add -- ':/%s/revision' && git commit -q -m \"chore(T-1): cierre\" -- ':/%s/revision'" % (TICKET, TICKET))
        assert r.returncode == 0, r.stderr
        assert del_ultimo_commit(base, raiz) == [TICKET + "/revision/r1/entrada/a.diff"], del_ultimo_commit(base, raiz)
        (raiz / "tickets/T-2-viejo").rename(raiz / "tickets/T-2-nuevo")
        r = correr_en_un_paso(base, raiz, "git add -- ':/tickets/T-2-viejo' ':/tickets/T-2-nuevo' && "
                                          "git commit -q -m \"chore(T-2): renombra\" -- ':/tickets/T-2-viejo' ':/tickets/T-2-nuevo'")
        assert r.returncode == 0, r.stderr
        assert del_ultimo_commit(base, raiz) == ["tickets/T-2-nuevo/CLAUDE.md", "tickets/T-2-viejo/CLAUDE.md"], del_ultimo_commit(base, raiz)
        assert stageado(base, raiz) == ["otra.md"]
        git(base, raiz, "rm", "-q", "-r", "--", TICKET + "/revision")
        escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\ncerrado\n")
        vaciada = "':/%s/revision'" % TICKET
        r = correr_en_un_paso(base, raiz, "git add -- ':/%s/CLAUDE.md' %s" % (TICKET, vaciada))
        assert r.returncode != 0 and "did not match any files" in r.stderr, "control: git add no encuentra la carpeta vaciada"
        r = correr_en_un_paso(base, raiz, "git add -- ':/%s/CLAUDE.md' && git commit -q -m \"chore(T-1): cierre\" -- ':/%s/CLAUDE.md' %s"
                                          % (TICKET, TICKET, vaciada))
        assert r.returncode == 0, r.stderr
        assert del_ultimo_commit(base, raiz) == [TICKET + "/CLAUDE.md", TICKET + "/revision/r1/consolidado.md"], del_ultimo_commit(base, raiz)
        assert stageado(base, raiz) == ["otra.md"]
    receta = plano(commits()["cerrar"])
    for pedazo in ("si la poda la vació entera", "`did not match any files`", "va solo después de `git commit --`"):
        assert pedazo in receta, (pedazo, receta)


def test_s2_git_falla_por_el_index_lock_y_avisa_con_las_frases_que_cita_la_skill_cuando_no_hay_nada():
    with temporal() as base:
        raiz = instancia(base, {"a.md": "a\n", "b.md": "b\n"})
        un_paso = "git add -- ':/a.md' && git commit -q -m \"chore(x): a\" -- ':/a.md'"
        escribir(raiz, "a.md", "a2\n")
        lock = raiz / ".git" / "index.lock"
        lock.write_bytes(b"")
        r = correr_en_un_paso(base, raiz, un_paso)
        assert r.returncode != 0 and "index.lock" in r.stderr, (r.returncode, r.stderr)
        lock.unlink()
        assert correr_en_un_paso(base, raiz, un_paso).returncode == 0, "el reintento pasa cuando el lock se libera"
        r = correr_en_un_paso(base, raiz, un_paso)
        assert r.returncode == 1 and SIN_NADA_QUE_COMMITEAR[0] in r.stdout, (r.returncode, r.stdout, r.stderr)
        escribir(raiz, "b.md", "b2\n")
        r = correr_en_un_paso(base, raiz, un_paso)
        assert r.returncode == 1 and SIN_NADA_QUE_COMMITEAR[1] in r.stdout, (r.returncode, r.stdout, r.stderr)


# ---------------------------------------------------------------- S6: la ventana del ticket

def test_s6_abrir_escribe_la_ventana_del_ticket_con_el_ticket_primero_y_despues_sus_worktrees():
    paso_6 = seccion(leer(ABRIR), "## 6. El worktree")
    assert "`references/ventana-del-ticket.md`" in paso_6, paso_6
    worktree = paso_6 + "\n" + leer(REFERENCIAS_DE_ABRIR / "ventana-del-ticket.md")
    texto = plano(worktree)
    for pedazo in ("`<ticket>/<id>.code-workspace`", "la carpeta del ticket primero", "después cada worktree", "«Worktree y rama»",
                   "rutas relativas", "queda sin trackear", "como el de la raíz", "paso 8.4"):
        assert pedazo in texto, (pedazo, texto)
    for pedazo in ("que se resuelva desde la carpeta del ticket", "desde la carpeta del `.code-workspace`", "no la copies tal cual",
                   "absoluta y con `/` como separador", "una `\\` sin escapar", "relativa, calculada desde la carpeta del ticket"):
        assert pedazo in texto, (pedazo, texto)
    bloques = BLOQUE_JSON_RE.findall(worktree)
    assert len(bloques) == 1, bloques
    carpetas = json.loads(bloques[0])["folders"]
    assert carpetas == [{"path": "."}, {"path": "<ruta del worktree>"}], carpetas
    for pedazo in ("suma el worktree como carpeta", "`/odd-ws:cerrar` lo saca"):
        assert pedazo in texto, (pedazo, texto)


def test_s6_el_commit_de_abrir_deja_afuera_la_ventana_con_una_ruta_absoluta_y_suma_el_workspace_de_la_raiz_que_git_ya_sigue():
    commit = commit_de_abrir()
    assert "git ya lo sigue" in plano(commit), plano(commit)
    formas = [(UN_PASO_RE, lambda base, cwd, linea: correr_en_un_paso(base, cwd, linea))]
    if POWERSHELL is None:
        print("      (sin powershell.exe: se salta la forma de PowerShell)")
    else:
        formas.append((UN_PASO_PS_RE, en_powershell))
    for forma, correr_la in formas:
        pasos = list(forma.finditer(commit))
        assert len(pasos) == 1, [p.group(0) for p in pasos]
        linea = pasos[0].group(0).replace("[", "").replace("]", "")
        for marcador, valor in SUSTITUTOS.items():
            linea = linea.replace(marcador, valor)
        assert "<" not in linea, linea
        _commit_de_abrir_en_una_instancia(linea, correr_la)


def _commit_de_abrir_en_una_instancia(linea, correr_la):
    with temporal() as base:
        raiz = instancia(base, {"instancia.code-workspace": json.dumps({"folders": [{"path": "."}]}), "otra.md": "o\n"})
        afuera = (base / "worktree").as_posix()
        escribir(raiz, "instancia.code-workspace", json.dumps({"folders": [{"path": "."}, {"path": afuera}]}))
        escribir(raiz, TICKET + "/CLAUDE.md", "# T-1\n")
        escribir(raiz, TICKET + "/T-1.code-workspace", json.dumps({"folders": [{"path": "."}, {"path": afuera}]}))
        escribir(raiz, "otra.md", "o2\n")
        git(base, raiz, "add", "--", "otra.md")
        r = correr_la(base, raiz / TICKET, linea)
        assert r.returncode == 0, (linea, r.stdout, r.stderr)
        assert del_ultimo_commit(base, raiz) == ["instancia.code-workspace", TICKET + "/CLAUDE.md"], del_ultimo_commit(base, raiz)
        assert git(base, raiz, "log", "-1", "--format=%s").strip() == "chore(T-1): abre el ticket"
        sueltos = git(base, raiz, "ls-files", "--others", "--exclude-standard").split()
        assert sueltos == [TICKET + "/T-1.code-workspace"], sueltos
        assert stageado(base, raiz) == ["otra.md"]


def test_s6_cerrar_saca_el_worktree_del_workspace_de_la_raiz_y_deja_el_del_ticket():
    nucleo = plano(seccion(leer(CERRAR), "## 7. Desarmar el worktree"))
    assert "`.code-workspace` de la raíz" in nucleo, nucleo
    entrega = leer(REFERENCIAS_DE_CERRAR / "entrega.md")
    worktree = plano(seccion(entrega, "## El worktree"))
    for pedazo in ("`.code-workspace` de la raíz", "con Edit", "aunque el worktree se quede", "`<ticket>/<id>.code-workspace`",
                   "se queda", "propuesta del paso 4"):
        assert pedazo in worktree, (pedazo, worktree)
    commit = plano(commits()["cerrar"])
    assert "`.code-workspace` de la raíz" in commit and "git ya lo sigue" in commit, commit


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
