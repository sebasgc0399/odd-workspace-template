import contextlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
_RUTA = AQUI / "writer_guard.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
NT = os.name == "nt"
PLAZO_HOLGADO = 120
ESPERA_DEL_PROCESO = PLAZO_HOLGADO + 60

import config_loader  # noqa: E402
from odd_ws import capas as convencion  # noqa: E402
from odd_ws import casa_de_pruebas  # noqa: E402
from odd_ws.hosts import claude_code as anfitrion  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("writer_guard", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


G = _cargar() if _RUTA.exists() else None


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def _borrar(carpeta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(carpeta, onexc=_quitar)
    else:
        shutil.rmtree(carpeta, onerror=_quitar)
    if Path(carpeta).exists():
        SOBRANTES.append(str(carpeta))


def _entorno_sin_git():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                       cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=_entorno_sin_git())
    if r.returncode != 0:
        raise RuntimeError("git %s fallo: %s" % (" ".join(args), r.stderr))
    return r.stdout.strip()


def fw(p):
    return str(p).replace("\\", "/")


def bw(p):
    return str(p).replace("/", "\\")


def gb(p):
    s = fw(p)
    return "/" + s[0].lower() + s[2:] if re.match(r"[A-Za-z]:/", s) else s


BASE = Path(tempfile.mkdtemp(prefix="guarda-test-"))
EQUIPO = BASE / "equipo"
DB, WEB, MOVIL = EQUIPO / "db", EQUIPO / "web", EQUIPO / "movil"
WT = EQUIPO / "worktrees" / "movil--x"
INST = BASE / "inst"
TMPD = BASE / "tmp"
MACOS = sys.platform == "darwin"
if NT:
    SCRATCH_BASE = TMPD / "claude"
else:
    SCRATCH_BASE = (Path("/tmp") if MACOS else TMPD) / ("claude-%d" % os.getuid())
TALLER_DIR = INST / "tickets" / "T-123-x" / "SQL"


def desde_el_scratch(destino, dentro=""):
    return fw(SCRATCH_BASE) + "/" + dentro + fw(os.path.relpath(destino, SCRATCH_BASE))

CONFIG = {
    "schema_version": 1,
    "repos": {"db": {}, "web": {}, "movil": {}},
    "layers": {
        "sql": {"extensions": [".sql"], "repos": ["db"], "workshop": ["tickets/**/T-[0-9]*/SQL/esq.*.sql"]},
        "web": {"extensions": [".cs"], "repos": ["web"]},
        "movil": {"extensions": [".java", ".xml"], "repos": ["movil"], "match": ["**/*.java", "**/res/**/*.xml"]},
    },
}


def _armar():
    for repo in (DB, WEB, MOVIL):
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
    (MOVIL / "README.md").write_text("x\n", encoding="utf-8")
    git(MOVIL, "add", "-A")
    git(MOVIL, "commit", "-q", "-m", "base")
    git(MOVIL, "worktree", "add", "-q", "-b", "x", str(WT))
    TALLER_DIR.mkdir(parents=True)
    TMPD.mkdir()
    (INST / "workspace.config.json").write_text(json.dumps(CONFIG), encoding="utf-8")
    local = {"repos": {"db": {"path": str(DB)}, "web": {"path": str(WEB)}, "movil": {"path": str(MOVIL)}}}
    (INST / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")
    casa_de_pruebas.aceptar(INST)


_armar()

ENTORNO = {"TEMP": str(TMPD), "TMP": str(TMPD), "TMPDIR": str(TMPD), "HOME": str(BASE), "USERPROFILE": str(BASE),
           "REPOS": str(EQUIPO), "PWD": str(DB)}
ZONAS = G.Zonas(config_loader.cargar(INST), ENTORNO) if G else None

JAVA = fw(MOVIL / "app/src/main/java/com/x/A.java")
JAVA_W = bw(JAVA)
CS = fw(WEB / "Core/A/B.cs")
SQL = fw(DB / "Current/esq.Proc_X.sql")
TALLER = fw(TALLER_DIR / "esq.Proc_A.sql")
TALLER_W = bw(TALLER)
SCRATCH = bw(SCRATCH_BASE / "c--x/sesion/scratchpad/u1/salida.txt")
SCRATCH_FW = fw(SCRATCH)
REPO_CWD = bw(DB)


def esperar(fallos, cond, msg):
    if not cond:
        fallos.append("  " + msg)


def tabla(casos, debe_bloquear, cwd=None, zonas=None, herramienta=None):
    fallos = []
    zonas = ZONAS if zonas is None else zonas
    for comando in casos:
        if herramienta is None:
            motivo = G.analizar(comando, cwd, zonas)
        else:
            motivo = G.analizar(comando, cwd, zonas, herramienta=herramienta)
        donde = (" (cwd %s)" % cwd if cwd else "") + (" (%s)" % herramienta if herramienta else "")
        if debe_bloquear:
            esperar(fallos, bool(motivo), "deberia bloquear y paso%s: %s" % (donde, comando))
        else:
            esperar(fallos, motivo is None, "deberia pasar y bloqueo (%s)%s: %s" % (motivo, donde, comando))
    return fallos


def con_cwd(casos, cwd, debe_bloquear):
    return tabla(casos, debe_bloquear, cwd)


def comprobar(*listas):
    fallos = [f for lista in listas for f in lista]
    assert not fallos, "\n" + "\n".join(fallos)


GIT_BLOQUEA = [
    "git add .", "git add -A", "git commit -m x", "git commit --amend --no-edit", "git push",
    "git push -u origin rama-x", "git checkout rama", "git checkout -- f.cs", "git switch -c nueva",
    "git stash", "git stash pop", "git stash push -m x", "git restore f.cs", "git restore --staged f.cs",
    "git reset --hard", "git reset HEAD~1", "git rebase master", "git merge rama", "git cherry-pick abc123",
    "git clean -fd", "git rm f.cs", "git mv a.cs b.cs", "git worktree add ../x rama", "git worktree remove ../x",
    "git pull", "git revert abc", "git apply parche.diff", "git am parche.mbox",
]


def test_git_de_escritura_bloquea():
    comprobar(tabla(GIT_BLOQUEA, True))


def test_git_de_escritura_con_opciones_globales():
    comprobar(tabla([
        "git -C " + fw(MOVIL) + " commit -m y", "git -C C:\\x\\y add -A", "git -c user.name=a commit -m y",
        "git -c user.name=a -c user.email=b commit -m y", "git --no-pager -C d push", "git --git-dir=.git --work-tree=. add .",
        "git --git-dir .git add .", "git -C d -c k=v checkout x", "/usr/bin/git commit -m x", "git.exe commit -m x",
        '"C:\\Program Files\\Git\\cmd\\git.exe" commit -m x', '& "C:\\Program Files\\Git\\cmd\\git.exe" push',
    ], True))


def test_git_de_escritura_encadenado():
    comprobar(tabla([
        "cd X && git commit -m y", "echo a; git push", "git status || git add .", "git diff | git apply",
        "git status\ngit commit -m x", "cd C:/x; git add .; git commit -m y", "echo ok & git push",
        "(git add .) && echo listo", "true && { git commit -m x; }", "FOO=1 git commit -m x", "env GIT_X=1 git commit -m x",
        "time git commit -m x", "xargs git add", "ls | xargs -n1 git add", "nohup git push",
    ], True))


def test_git_de_escritura_desde_otro_shell_o_sustitucion():
    comprobar(tabla([
        'bash -c "git commit -m x"', "bash -lc 'git push'", 'sh -c "cd x && git add ."',
        'powershell -Command "git push"', "powershell.exe -NoProfile -Command git commit -m x", "pwsh -c 'git add .'",
        "cmd /c git commit -m x", 'cmd.exe /c "git push"', "echo $(git commit -m x)", "echo `git add .`",
        'bash -c "echo \\"a\\"; git push"',
    ], True))


GIT_PASA = [
    "git status", "git status -s", "git diff", "git diff --stat HEAD", "git diff --no-index a b", "git log", "git log --oneline -5",
    "git log --grep commit", "git log --grep=push -n 3", "git log --author add", "git show HEAD:f.cs", "git grep push",
    "git grep -n commit -- '*.cs'", "git fetch origin", "git fetch --all --prune", "git rev-parse HEAD",
    "git rev-parse --show-toplevel", "git -C " + fw(DB) + " status", "git -c core.quotepath=off diff",
    "git stash list", "git stash show -p", "git worktree list", "git branch -a", "git ls-files", "git ls-tree -r origin/master",
    "git cat-file -p HEAD:f", "git blame f.cs", "git merge-base HEAD origin/master", "git config user.name",
    "git diff --numstat HEAD -- f.cs", "git remote -v", "git describe --tags", "git show-ref",
]


def test_git_de_lectura_pasa():
    comprobar(tabla(GIT_PASA, False))


def test_los_enganosos_no_son_git_de_escritura():
    comprobar(tabla([
        'grep -r "push" .', "grep -rn commit src", "rg checkout", 'echo "git commit"', "echo 'git push -u origin x'",
        "cat notas.md | grep 'git add'", "python tools/commit-helper.py", "dotnet test Tests.csproj --filter commit",
        'git log --format=%s | grep "restore"', "ls commit", "type push.txt", "findstr /s reset *.md",
    ], False))


SHELL_BLOQUEA = [
    "echo x > " + JAVA, "echo x >> " + CS, "echo x > " + JAVA_W, "echo x 1> " + SQL, "echo x >" + CS, "echo x &> " + SQL,
    'echo x > "' + fw(DB) + '/Current/a b.sql"', "echo x > " + gb(CS), "echo x > " + bw(DB) + "\\notas.txt",
    "echo x > " + TALLER, "echo x >> " + TALLER_W, "echo x > " + gb(TALLER),
    "cat a | tee " + CS, "cat a | tee -a " + JAVA_W, 'echo x | tee "' + bw(DB) + '\\a b.txt"',
    "sed -i 's/a/b/' " + CS, "sed -i.bak s/a/b/ " + JAVA, "sed -ni 's/a/b/p' " + SQL, "sed --in-place s/a/b/ " + CS,
    "Set-Content -Path " + JAVA_W + " -Value a", "Set-Content " + TALLER_W + " a", "Add-Content " + JAVA_W + " a",
    '"x" | Out-File ' + JAVA_W, "Out-File -FilePath " + CS + " -InputObject x", "Clear-Content " + JAVA_W,
    "cp scratch.txt " + CS, "cp -r a/ " + gb(DB) + "/a", "copy a.txt " + JAVA_W, "Copy-Item a.txt " + JAVA_W,
    "Copy-Item -Path a.txt -Destination " + CS, "mv a.txt " + CS, "mv " + CS + " /tmp/a.cs", "Move-Item a.txt " + JAVA_W,
    "Move-Item " + JAVA_W + " x.java", "rm " + CS, "rm -rf " + fw(DB) + "/Current", "del " + JAVA_W,
    "Remove-Item -Recurse -Force " + JAVA_W, "New-Item -ItemType File -Path " + JAVA_W, "ni " + CS, "touch " + CS,
    "Rename-Item " + JAVA_W + " B.java", "cd " + fw(MOVIL) + " && echo x > app/A.java",
    "cd " + bw(MOVIL) + "; Set-Content app\\A.java x", "Set-Location " + fw(DB) + "; rm Current/x.sql",
    'bash -c "echo x > ' + CS + '"', 'powershell -Command "Set-Content ' + JAVA_W + ' x"', "echo $(echo x > " + CS + ")",
    "echo ok && echo x > " + CS, "echo ok; sed -i s/a/b/ " + JAVA,
] + (["echo x > " + bw(DB).lower() + "\\notas.txt", "echo x > " + fw(DB).upper() + "/notas.txt"] if NT else [])


def test_escritura_por_shell_a_capa_o_repos_declarados_bloquea():
    comprobar(tabla(SHELL_BLOQUEA, True))


SHELL_PASA = [
    "cp " + CS + " scratch/B.cs", "Copy-Item " + JAVA_W + " " + SCRATCH, "copy " + SQL + " " + SCRATCH,
    "echo x > " + SCRATCH, "echo x >> " + SCRATCH_FW, "echo x > " + gb(SCRATCH_BASE / "c--x/s/a.txt"),
    "echo x > /dev/null", "echo x > NUL", "ls 2>&1", "ls > salida.txt", "ls | tee salida.txt", "sed -i s/a/b/ salida.txt",
    "sed -i s/a/b/ " + fw(BASE / "home/scratch/f.txt"), "sed -n 1,5p " + SQL, "sed s/a/b/ " + CS, "cat " + CS, "type " + JAVA_W,
    "Get-Content " + JAVA_W, "Get-Content " + JAVA_W + " | Select-Object -First 5", "Select-String -Path " + CS + " -Pattern x",
    "Get-ChildItem " + bw(EQUIPO), "ls " + fw(DB), "rm scratch.txt", "rm " + SCRATCH,
    "Remove-Item " + SCRATCH, "mv a.txt b.txt", "Set-Content salida.txt x", "Out-File -FilePath " + SCRATCH,
    "New-Item -ItemType File -Path " + SCRATCH, "echo 'a > b'", 'grep -n ">" ' + CS, 'echo "x > ' + CS + '"',
    "mkdir -p " + SCRATCH.replace("salida.txt", "d"), "cd " + fw(INST) + " && echo x > notas.txt",
    "cd " + fw(INST / "tickets/T-123-x") + "; Set-Content README.txt x",
]


def test_escritura_por_shell_que_pasa():
    comprobar(tabla(SHELL_PASA, False))


BUILDS_PASA = [
    "python plugin/scripts/normalizar_sql.py --fix " + SQL, "python normalizar_sql.py --fix " + TALLER,
    "python plugin/scripts/normalizar_sql.py --check " + SQL, r".\gradlew.bat :core:test",
    "./gradlew :app:assembleDebug", r"$env:JAVA_HOME='C:\jbr'; .\gradlew.bat :core:test", "dotnet test Tests/Tests.csproj",
    "dotnet build App.sln -c Release", "dotnet restore", "python plugin/scripts/writer_guard.tests.py",
    "python plugin/scripts/verificar_capa.tests.py", "python x.tests.py > " + SCRATCH,
    "python plugin/scripts/doctor.py", "msbuild X.sln", "mvn -q test",
]


def test_builds_tests_y_normalizador_pasan():
    comprobar(tabla(BUILDS_PASA, False))


def evento_bash(comando, **extra):
    e = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s1", "cwd": str(INST),
         "agent_type": "writer-sql", "tool_input": {"command": comando}}
    e.update(extra)
    return e


def correr(e, raiz=INST, **extra):
    return G.correr(e, raiz=str(raiz), **extra)


def test_bloqueo_exit_2_stderr_en_bytes_utf8_y_stdout_vacio():
    fallos = []
    c, o, e = correr(evento_bash("cd X && git commit -m y"))
    esperar(fallos, c == 2 and o == "" and isinstance(e, bytes), "bloquea con exit 2: %r %r %r" % (c, o, e))
    texto = e.decode("utf-8") if isinstance(e, bytes) else ""
    esperar(fallos, "git commit" in texto, "dice que bloqueo: %r" % texto)
    esperar(fallos, "Edit" in texto and "Write" in texto, "dice que use Edit o Write: %r" % texto)
    esperar(fallos, any(ord(ch) > 127 for ch in texto), "lleva tildes enteras (utf-8): %r" % texto)
    c, o, e = correr(evento_bash("echo x > " + CS))
    esperar(fallos, c == 2 and CS in e.decode("utf-8"), "la escritura por shell nombra la ruta: %r %r" % (c, e))
    comprobar(fallos)


def test_el_bloqueo_de_un_comando_cita_el_comando_literal():
    fallos = []
    largo = "git commit -m " + "x" * 400
    casos = [("cd X && git commit -m y", "cd X && git commit -m y"), ("echo x > " + CS, "echo x > " + CS),
             ("git commit -F - <<'EOF'\nfix: x\nEOF", "git commit -F - <<'EOF'\nfix: x\nEOF"), (largo, largo[:300] + "…"),
             (largo[:300], largo[:300])]
    for comando, citado in casos:
        c, o, e = correr(evento_bash(comando))
        texto = e.decode("utf-8") if isinstance(e, bytes) else ""
        esperar(fallos, c == 2 and o == "" and texto.startswith("writer-guard bloqueó el comando. "), "bloquea: %r" % texto)
        esperar(fallos, texto.endswith("Para cambiar código usa Edit o Write.\nComando: «%s»\n" % citado), "cita el comando: %r" % texto)
    comprobar(fallos)


def test_code_mode_la_escritura_de_un_writer_que_llega_compuesta_desde_un_script_sigue_bloqueada():
    fallos, dialectos, original = [], [], G.decidir

    def espia(leido, *args, **kwargs):
        dialectos.append(leido.dialecto)
        return original(leido, *args, **kwargs)

    casos = [("cd 'movil' && echo x > app/src/main/java/com/x/A.java", EQUIPO, "redirección (>) a app/src/main/java/com/x/A.java"),
             ("cd '%s' && echo x > app/A.java" % fw(MOVIL), INST, "redirección (>) a app/A.java"),
             ("cd '%s' && echo x > app/A.java" % gb(MOVIL), INST, "redirección (>) a app/A.java"),
             ("cd 'db' && git commit -m x", EQUIPO, "`git commit`"), ("cd 'db' && git push -u origin F_x", EQUIPO, "`git push`"),
             ("cd 'db' && Set-Content 'Current/esq.Proc_X.sql' x", EQUIPO, "set-content sobre Current/esq.Proc_X.sql"),
             ("Set-Content -Path %s -Value x" % JAVA_W, INST, "set-content sobre")]
    G.decidir = espia
    try:
        for comando, cwd, parte in casos:
            c, o, e = correr(evento_bash(comando, cwd=str(cwd)))
            texto = e.decode("utf-8") if isinstance(e, bytes) else ""
            esperar(fallos, c == 2 and o == "" and texto.startswith("writer-guard bloqueó el comando. ") and parte in texto
                    and texto.endswith("\nComando: «%s»\n" % comando), "bloquea y cita el comando: %r -> %r" % (comando, (c, o, texto)))
        for comando in ("cd 'db' && cat Current/esq.Proc_X.sql", "cd 'db' && git status"):
            esperar(fallos, correr(evento_bash(comando, cwd=str(EQUIPO))) == (0, "", b""), "la lectura pasa: %s" % comando)
    finally:
        G.decidir = original
    esperar(fallos, dialectos == ["posix"] * (len(casos) + 2), "un comando que llega como Bash se lee como Bash: %r" % dialectos)
    comprobar(fallos)


def test_lo_que_pasa_sale_en_silencio():
    fallos = []
    for comando in ("git status", 'grep -r "push" .', "dotnet test X.csproj"):
        esperar(fallos, correr(evento_bash(comando)) == (0, "", b""), "%s sale en silencio" % comando)
    comprobar(fallos)


def test_otras_herramientas_y_eventos_sin_comando_callan():
    fallos = []
    sin_comando = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "agent_type": "writer-sql", "tool_input": {}}
    casos = [
        dict(evento_bash("git commit"), tool_name="Edit"),
        dict(evento_bash("git commit"), tool_name="Read"),
        sin_comando,
        dict(sin_comando, tool_input={"command": 7}),
        {k: v for k, v in sin_comando.items() if k != "tool_input"},
        dict(evento_bash("git commit"), hook_event_name="PostToolUse"),
        [], "no es json", None, 5,
    ]
    for caso in casos:
        esperar(fallos, correr(caso) == (0, "", b""), "%r sale en silencio" % (caso,))
    esperar(fallos, correr(json.dumps(evento_bash("git push")).encode("utf-8"))[0] == 2, "acepta el evento como bytes JSON")
    esperar(fallos, correr(dict(evento_bash("git push"), tool_name="PowerShell"))[0] == 2, "PowerShell tambien se guarda")
    sin_evento = {k: v for k, v in evento_bash("git push").items() if k != "hook_event_name"}
    esperar(fallos, correr(sin_evento)[0] == 2, "sin hook_event_name cuenta como PreToolUse")
    comprobar(fallos)


def test_falla_abierto_ante_error_interno():
    fallos = []
    original = G.analizar
    try:
        def roto(*a, **k):
            raise RuntimeError("boom")

        def sale(*a, **k):
            raise SystemExit(3)
        for falla in (roto, sale):
            G.analizar = falla
            esperar(fallos, correr(evento_bash("git commit")) == (0, "", b""), "%s: exit 0 en silencio" % falla.__name__)
    finally:
        G.analizar = original
    esperar(fallos, correr(evento_bash("git commit"))[0] == 2, "restaurado, vuelve a bloquear")
    patologico = "(" * 5000 + "git commit" + ")" * 5000 + " $(" * 300
    esperar(fallos, correr(evento_bash(patologico))[0] in (0, 2), "un comando patologico no lanza")
    esperar(fallos, correr(evento_bash("echo 'sin cerrar"))[0] == 0, "comillas sin cerrar no lanza")
    comprobar(fallos)


def _arbol(carpeta):
    return sorted((fw(p), p.stat().st_mtime_ns) for p in Path(carpeta).rglob("*") if ".git" not in p.parts)


def test_no_lanza_subprocess_ni_escribe_en_disco():
    fallos = []
    original = subprocess.run
    llamadas = []
    antes = _arbol(BASE)
    subprocess.run = lambda *a, **k: llamadas.append(a)
    try:
        correr(evento_bash("git commit -m x"))
        correr(evento_bash("echo x > " + CS))
        correr(evento_bash("find " + fw(TALLER_DIR) + " -name '*.sql' | xargs sed -i s/a/b/"))
        correr(evento_bash("git status"))
    finally:
        subprocess.run = original
    esperar(fallos, llamadas == [], "analiza el texto, sin subprocess: %r" % llamadas)
    esperar(fallos, _arbol(BASE) == antes, "no escribe en disco")
    comprobar(fallos)


def _hook(evento, *args, entorno=None):
    env = dict(_entorno_sin_git(), CLAUDE_PROJECT_DIR=str(INST)) if entorno is None else entorno
    datos = evento if isinstance(evento, bytes) else json.dumps(evento).encode("utf-8")
    return subprocess.run([sys.executable, str(_RUTA), *args], input=datos, capture_output=True, env=env, timeout=ESPERA_DEL_PROCESO)


def test_main_como_hook_real():
    fallos = []
    r = _hook(evento_bash("git -C d commit -m x"), "--plazo", str(PLAZO_HOLGADO))
    esperar(fallos, r.returncode == 2 and r.stdout == b"", "bloquea: %r %r" % (r.returncode, r.stdout))
    esperar(fallos, "git commit" in r.stderr.decode("utf-8", errors="replace"), "stderr utf-8 legible: %r" % r.stderr)
    for args in ((), ("--plazo",), ("--plazo", "x"), ("--plazo", "0")):
        esperar(fallos, _hook(evento_bash("git push"), *args).returncode == 2, "bloquea con los argumentos %r" % (args,))
    r = _hook(evento_bash("git status"))
    esperar(fallos, (r.returncode, r.stdout, r.stderr) == (0, b"", b""), "lo que pasa: exit 0 y nada: %r" % ((r.returncode, r.stdout, r.stderr),))
    r = _hook(b"\xff\xfe no es json writer-sql")
    esperar(fallos, (r.returncode, r.stdout, r.stderr) == (0, b"", b""), "stdin basura falla abierto")
    esperar(fallos, _hook(b"").returncode == 0, "stdin vacio falla abierto")
    env = dict(_entorno_sin_git(), PYTHONIOENCODING="cp1252", CLAUDE_PROJECT_DIR=str(INST))
    env.pop("PYTHONPATH", None)
    r = _hook(evento_bash("git push"), entorno=env)
    esperar(fallos, r.returncode == 2 and "índice".encode("utf-8") in r.stderr, "UTF-8 aun con consola cp1252: %r" % r.stderr)
    comprobar(fallos)


def test_una_falla_interna_deja_pasar_como_antes_y_queda_anotada_sin_el_comando():
    fallos = []
    with instancia_temporal() as raiz:
        e = dict(evento_bash("git commit -m rama-secreta"), cwd=str(raiz))
        esperar(fallos, correr(e, raiz)[0] == 2, "control: sin la falla, bloquea")
        original = G.decidir

        def falla(*_args, **_kwargs):
            raise RuntimeError("se rompió")

        G.decidir = falla
        try:
            esperar(fallos, correr(e, raiz) == (0, "", b""), "con la falla deja pasar, como antes")
        finally:
            G.decidir = original
        r = _hook(b"no es json: writer-sql git commit -m rama-secreta",entorno=dict(_entorno_sin_git(), CLAUDE_PROJECT_DIR=str(raiz)))
        esperar(fallos, (r.returncode, r.stdout, r.stderr) == (0, b"", b""), "el hook real con basura deja pasar, como antes: %r" % r)
        ruta = raiz / convencion.ESTADO / "fallas-de-hooks.jsonl"
        crudo = ruta.read_bytes() if ruta.exists() else b""
        esperar(fallos, b"rama-secreta" not in crudo and b"commit" not in crudo, "no anota el comando: %r" % crudo)
        anotadas = [(a["hook"], a["evento"], a["tipo"]) for a in map(json.loads, crudo.splitlines())]
        esperar(fallos, anotadas == [("writer_guard", "PreToolUse", "RuntimeError"), ("writer_guard", None, "JSONDecodeError")],
                "anota las dos fallas: %r" % anotadas)
    comprobar(fallos)


def test_la_redireccion_al_dispositivo_nulo_pasa_sin_anotar_una_falla():
    fallos = []
    casos = [(c, "Bash") for c in ("echo x > NUL", "echo x > nul", "echo x 2> NUL", "echo x > NUL:", "echo x > /dev/null")]
    casos += [(c, "PowerShell") for c in ("Get-Process > NUL", "Get-Process 2> nul")]
    for comando, herramienta in casos:
        with instancia_temporal() as raiz:
            resultado = correr(dict(evento_bash(comando), cwd=str(raiz), tool_name=herramienta), raiz)
            ruta = raiz / convencion.ESTADO / "fallas-de-hooks.jsonl"
            crudo = ruta.read_bytes() if ruta.exists() else b""
            esperar(fallos, resultado == (0, "", b""), "%s en %s pasa: %r" % (comando, herramienta, resultado))
            esperar(fallos, crudo == b"", "%s en %s no anota ninguna falla: %r" % (comando, herramienta, crudo))
    comprobar(fallos)


def test_un_writer_no_se_salta_el_guard_redirigiendo_al_dispositivo_nulo():
    fallos = []
    with instancia_temporal() as raiz:
        for herramienta in ("Bash", "PowerShell"):
            for comando in ("git commit -m x", "git commit -m x 2>nul", "git commit -m x 2>NUL", "git commit -m x >nul 2>&1",
                            "git push 2>NUL", "git commit -m x 2> NUL:"):
                e = dict(evento_bash(comando), cwd=str(raiz), tool_name=herramienta)
                esperar(fallos, correr(e, raiz)[0] == 2, "%s en %s bloquea" % (comando, herramienta))
        ruta = raiz / convencion.ESTADO / "fallas-de-hooks.jsonl"
        crudo = ruta.read_bytes() if ruta.exists() else b""
        esperar(fallos, crudo == b"", "no anota ninguna falla: %r" % crudo)
    comprobar(fallos)


AJENOS = ("Explore", "revisor-sql", "general-purpose", "", None, 7, ["writer-sql"], "writer-", "writer-SQL", "Writer-sql",
          "odd-ws:writer-sql", "xwriter-sql", "writer-sql ", "writer-sql:x", "writer--x", "writer-_x")
WRITERS = ("writer-sql", "writer-web", "writer-movil", "writer-otra", "writer-a1-b2", "writer-9")


def test_s19_solo_actua_dentro_de_un_writer():
    fallos = []
    base = evento_bash("git commit -m x")
    sin = {k: v for k, v in base.items() if k != "agent_type"}
    esperar(fallos, correr(sin) == (0, "", b""), "sin agent_type (sesion principal) calla")
    for ajeno in AJENOS:
        esperar(fallos, correr(dict(base, agent_type=ajeno)) == (0, "", b""), "agent_type %r calla" % (ajeno,))
    for writer in WRITERS:
        esperar(fallos, correr(dict(base, agent_type=writer))[0] == 2, "%s sigue bloqueando" % writer)
        esperar(fallos, correr(dict(base, agent_type=writer, tool_name="PowerShell"))[0] == 2, "%s con PowerShell" % writer)
    comprobar(fallos)


def test_el_reconocimiento_es_la_convencion_de_capas():
    for writer in WRITERS:
        assert convencion.es_writer(writer), writer
    for ajeno in AJENOS:
        assert not convencion.es_writer(ajeno), ajeno
    for capa in CONFIG["layers"]:
        assert convencion.es_writer(Path(convencion.writer(capa)).stem), capa
    assert convencion.WRITER_RE.pattern.startswith(G.PREFILTRO.decode("ascii")), (convencion.WRITER_RE.pattern, G.PREFILTRO)


@contextlib.contextmanager
def instancia_temporal():
    d = Path(tempfile.mkdtemp(prefix="guarda-inst-"))
    try:
        config = {"schema_version": 1, "repos": {}, "layers": {"sql": {"extensions": [".sql"]}}}
        (d / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        yield casa_de_pruebas.aceptar(d)
    finally:
        _borrar(d)


def test_s19_un_ajeno_no_toma_foto():
    fallos = []
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_text("x", encoding="utf-8")
        e = evento_escritura(archivo)
        for caso in (dict(e, agent_type="Explore"), {k: v for k, v in e.items() if k != "agent_type"}):
            esperar(fallos, correr(caso, raiz) == (0, "", b""), "calla")
        esperar(fallos, not (raiz / ".claude").exists(), "no toca disco con un agente ajeno o sin agent_type")
        correr(e, raiz)
        esperar(fallos, (raiz / ".claude").exists(), "con un writer si toma la foto")
    comprobar(fallos)


def _minimos(casos, n=15):
    tiempos = [[] for _ in casos]
    for _ in range(n):
        for (args, entrada), lista in zip(casos, tiempos):
            t0 = time.perf_counter()
            subprocess.run(args, input=entrada, capture_output=True)
            lista.append(time.perf_counter() - t0)
    return [min(lista) for lista in tiempos]


def _importados(ruta, entrada):
    r = subprocess.run([sys.executable, "-X", "importtime", str(ruta)], input=entrada, capture_output=True)
    return {linea.rsplit("|", 1)[-1].strip() for linea in r.stderr.decode("utf-8", "replace").splitlines() if linea.startswith("import time:")}


def test_s19_main_como_hook_real_sin_writer_es_noop_y_barato():
    fallos = []
    sin = {k: v for k, v in evento_bash("git commit -m x").items() if k != "agent_type"}
    assert G.PREFILTRO not in json.dumps(sin).encode("utf-8"), "la prueba necesita un evento sin el prefijo"
    for e in (sin, dict(sin, agent_type="Explore"), dict(sin, agent_type="revisor-sql")):
        r = _hook(e)
        esperar(fallos, (r.returncode, r.stdout, r.stderr) == (0, b"", b""), "no-op con %r: %r" % (e.get("agent_type"), r))
    esperar(fallos, _hook(dict(sin, agent_type="writer-web")).returncode == 2, "con un writer bloquea")
    entrada = json.dumps(sin).encode("utf-8")
    d = Path(tempfile.mkdtemp(prefix="guarda-s19-"))
    try:
        rapido = d / "writer_guard.py"
        rapido.write_bytes(b"import sys\nsys.exit(0)\n" + _RUTA.read_bytes())
        de_mas = _importados(_RUTA, entrada) - _importados(rapido, entrada)
        referencia, noop = _minimos([([sys.executable, str(rapido)], entrada), ([sys.executable, str(_RUTA)], entrada)])
    finally:
        _borrar(d)
    esperar(fallos, not de_mas, "el no-op no importa nada antes del prefiltro: %s" % sorted(de_mas))
    print("      latencia mínima no-op: %.1f ms; el mismo hook saliendo en su primera línea: %.1f ms" % (noop * 1000, referencia * 1000))
    esperar(fallos, noop < referencia * 1.5, "el no-op cuesta casi lo mismo que el hook saliendo en su primera línea, que mide el arranque de "
            "Python y la compilación del archivo: %.1f ms contra %.1f ms" % (noop * 1000, referencia * 1000))
    comprobar(fallos)


def test_un_comando_de_la_sesion_principal_que_nombra_un_writer_calla():
    sin = {k: v for k, v in evento_bash("cat .claude/agents/writer-sql.md && git commit -m x").items() if k != "agent_type"}
    r = _hook(sin)
    assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r


def test_sin_instancia_o_con_la_config_rota_calla():
    d = Path(tempfile.mkdtemp(prefix="guarda-sin-"))
    try:
        archivo = d / "A.sql"
        archivo.write_text("x", encoding="utf-8")
        assert correr(evento_bash("git commit -m x", cwd=str(d)), d) == (0, "", b"")
        assert correr(evento_escritura(archivo), d) == (0, "", b"")
        assert not (d / ".claude").exists()
        (d / "workspace.config.json").write_text("{ roto", encoding="utf-8")
        casa_de_pruebas.aceptar(d)
        assert correr(evento_bash("git commit -m x", cwd=str(d)), d) == (0, "", b"")
        assert correr(evento_escritura(archivo), d) == (0, "", b"")
        assert not (d / ".claude").exists()
        r = _hook(evento_bash("git push", cwd=str(d)), entorno=dict(_entorno_sin_git(), CLAUDE_PROJECT_DIR=str(d)))
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
    finally:
        _borrar(d)


def test_e2_el_scratchpad_se_decide_con_la_ruta_normalizada():
    base = fw(SCRATCH_BASE)
    bloquea = [
        "echo x > " + desde_el_scratch(DB / "x"),
        "echo x > " + bw(desde_el_scratch(DB / "x")),
        "echo x > " + gb(desde_el_scratch(DB / "x.sql")),
        "echo x > " + desde_el_scratch(TALLER_DIR / "esq.Proc_A.sql", "c--x/s/scratchpad/../../../"),
        "cp a.txt " + desde_el_scratch(MOVIL / "app/src/main/java/com/x/A.java"),
        "Set-Content " + bw(desde_el_scratch(DB / "x")) + " -Value a",
    ]
    pasa = [
        "echo x > " + base + "/c--x/s/scratchpad/u1/../u2/salida.txt",
        "echo x > " + SCRATCH,
        "echo x > " + base + "/c--x/s/scratchpad/./u1//salida.txt",
        "cp " + CS + " " + base + "/c--x/s/scratchpad/a/../B.cs",
    ]
    comprobar(tabla(bloquea, True), tabla(pasa, False))


def test_s10_alias_de_git_que_esconde_una_escritura():
    comprobar(tabla([
        "git -c alias.ci=commit ci -m x", "git -c alias.p=push p", "git -c alias.a=add a .", "git -c alias.CI=commit ci -m x",
        'git -c "alias.go=commit -v" go', 'git -c alias.x="!git push" x', "git -c alias.x=!git\\ add x",
        "git -c alias.a=commit -c alias.b=a b", "cd X && git -C d -c alias.ci=commit ci",
    ], True), tabla([
        "git -c alias.st=status st", "git -c alias.l=log l --oneline", 'git -c alias.x="!git status" x',
        "git -c alias.ci=commit status", "git -c core.quotepath=off diff",
    ], False))


def test_s10_xargs_analiza_el_comando_que_ejecuta():
    comprobar(tabla([
        "ls | xargs -I {} git commit -m {}", "xargs -n 1 -P 4 git add", "xargs -0 -n1 git push", "find . | xargs -I{} git rm {}",
        "ls | xargs -I {} cp {} " + CS, "xargs -0 sed -i s/a/b/ " + CS, "xargs -a lista.txt -d '\\n' git checkout",
        "ls | xargs sh -c 'git commit -m x'",
    ], True), tabla([
        "xargs grep push", "ls | xargs -I {} cp {} scratch/", "xargs -n1 git log", "xargs -P 4 -I {} git show {}",
        "git ls-files | xargs -n 1 grep commit", "xargs -I {} sed -i s/a/b/ {}",
    ], False))


def test_s10_perl_en_sitio():
    comprobar(tabla([
        "perl -pi -e 's/a/b/' " + CS, "perl -pi.bak -e 's/a/b/' " + JAVA_W, "perl -i -pe 's/a/b/' " + SQL, "perl -i.orig -ne print " + TALLER_W,
        "perl -pie 's/a/b/' " + CS, "cat x | perl -pi -e 's/a/b/' " + gb(DB) + "/a.sql",
    ], True), tabla([
        "perl -ne 'print if /x/' " + CS, "perl -pe 's/a/b/' " + CS, "perl -pi -e 's/a/b/' salida.txt",
        "perl -pi -e 's/a/b/' " + SCRATCH, "perl -e 'print 1'", "perl -wle 'print 1' " + CS,
        "perl -Mstrict -ne 'print' " + CS, "perl -mlib -ne 'print' " + CS,
        "perl -MList::Util=sum -ne 'print' " + CS, "perl -Ilib -ne 'print' " + CS,
    ], False), tabla(["perl -Mstrict -pi -e 's/a/b/' " + CS], True))


def test_s10_python_c():
    comprobar(tabla([
        "python -c \"open('" + fw(DB) + "/x.sql','w').write('x')\"",
        "python3 -c \"from pathlib import Path; Path(r'" + bw(DB).replace("\\", "\\\\") + "\\\\x.sql').write_text('x')\"",
        "python -c \"import shutil; shutil.copy('a.txt','" + fw(MOVIL) + "/A.java')\"",
        "python -c \"open('" + TALLER + "','a').write('x')\"",
        "python -c \"import os; os.remove('" + fw(DB) + "/x.sql')\"",
        "python -c \"import subprocess; subprocess.run(['git','commit','-m','x'])\"",
        "python -c \"import os; os.system('git push')\"", "py -c \"import subprocess; subprocess.check_call(['git', 'add', '.'])\"",
        "cd X && python -c \"import subprocess; subprocess.run('git reset --hard', shell=True)\"",
    ], True), tabla([
        "python -c \"print(1+1)\"", "python -c \"import json; print(open('" + fw(DB) + "/x.json').read())\"",
        "python -c \"open('salida.txt','w').write('x')\"", "python -c \"open('" + SCRATCH_FW + "','w').write('x')\"",
        "python -c \"import subprocess; subprocess.run(['git','status'])\"", "python -c \"import subprocess; subprocess.run(['dotnet','test'])\"",
        "python plugin/scripts/writer_guard.tests.py", "python -c \"print('git commit')\"",
    ], False))


def test_s21_python_por_heredoc():
    fallos = tabla([
        "cd " + gb(WT) + " && python3 - <<'EOF'\np='app/src/main/java/A.java'\n"
        "s=open(p,encoding='utf-8',newline='').read()\nopen(p,'w',encoding='utf-8',newline='').write(s)\nEOF",
        "cd " + gb(WT) + " && python3 - <<'EOF'\np='app/src/main/res/values/strings.xml'\n"
        "b=open(p,'rb').read()\nopen(p,'wb').write(b)\nEOF",
        "python - <<EOF\nopen('" + SQL + "','w').write('x')\nEOF",
        "python3 <<'PY'\nimport shutil\nshutil.copy('a.txt','" + CS + "')\nPY",
        "python3 -I - << 'EOF'\nfrom pathlib import Path\nPath(r'" + JAVA_W + "').write_text('x')\nEOF",
        "py - <<-EOF\n\topen('" + TALLER + "','a').write('x')\n\tEOF",
        "python3 - <<\"EOF\"\nimport subprocess\nsubprocess.run(['git','commit','-m','x'])\nEOF",
        "python3 -X utf8 - <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
        "python -W ignore - <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
        "python3 - arg1 <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
        "python3 - <<'END-PY'\nopen('" + SQL + "','w').write('x')\nEND-PY",
        "python3 - <<END.PY\nopen('" + SQL + "','w').write('x')\nEND.PY",
    ], True)
    fallos += tabla([
        "python3 - <<'EOF'\nprint(open('" + SQL + "').read())\nEOF",
        "python3 - <<'EOF'\nopen('salida.txt','w').write('x')\nEOF",
        "python3 - <<'EOF'\nopen('" + SCRATCH_FW + "','w').write('x')\nEOF",
        "python3 script.py <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
        "python3 -c \"print(1)\" <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
        "cat <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF",
    ], False)
    d = G.destinos("python3 - <<'EOF'\nopen('" + SQL + "','w').write('x')\nEOF")
    esperar(fallos, any(x.lower() == SQL.lower() for x in d), "destinos no recoge la ruta del heredoc: %r" % d)
    comprobar(fallos)


def test_s10_clr_file():
    comprobar(tabla([
        "[IO.File]::WriteAllText('" + bw(DB) + "\\x.sql','x')", "[System.IO.File]::WriteAllText(\"" + JAVA_W + "\", \"x\")",
        "[IO.File]::AppendAllText('" + CS + "','x')", "[IO.File]::WriteAllLines('" + TALLER_W + "', $l)", "[IO.File]::Delete('" + JAVA_W + "')",
        "[IO.File]::Copy('a.txt','" + CS + "')", "[IO.File]::Move('a.txt', '" + JAVA_W + "', $true)",
        'powershell -Command "[IO.File]::WriteAllText(\'' + CS + '\',\'x\')"', "$x = 1; [io.file]::writealltext('" + SQL + "','x')",
    ], True), tabla([
        "[IO.File]::WriteAllText('salida.txt','x')", "[IO.File]::WriteAllText('" + SCRATCH + "','x')", "[IO.File]::ReadAllText('" + CS + "')",
        "[IO.File]::Copy('" + CS + "','scratch.txt')", "[IO.File]::WriteAllText($ruta,'x')", "[IO.File]::Exists('" + CS + "')",
    ], False))


def test_s10_robocopy_y_xcopy_miran_el_segundo_posicional():
    carpeta_cs = CS.rsplit("/", 1)[0]
    comprobar(tabla([
        "robocopy scratch " + bw(MOVIL) + " /E", "robocopy scratch " + fw(TALLER_DIR) + " /MIR",
        "robocopy.exe a " + JAVA_W + " x.java /Y", "robocopy /E a " + gb(DB), "xcopy /Y a.txt " + bw(DB) + "\\",
        "robocopy a " + carpeta_cs + " B.cs /R:1 /W:1",
    ], True), tabla([
        "robocopy " + bw(DB) + " scratch /E", "robocopy " + carpeta_cs + " " + SCRATCH + " /MIR", "robocopy a b /E",
        "xcopy " + bw(DB) + "\\x.sql scratch\\ /Y", "robocopy /?",
    ], False))


def _ms_por_comando(comandos, cwd=None):
    G.analizar(comandos[0], cwd, ZONAS)
    t0 = time.process_time()
    for c in comandos:
        G.analizar(c, cwd, ZONAS)
    return (time.process_time() - t0) * 1000 / len(comandos)


def test_s10_la_latencia_no_empeora():
    ms = _ms_por_comando(GIT_BLOQUEA + GIT_PASA + SHELL_BLOQUEA + SHELL_PASA)
    assert ms < 5, "analizar tarda %.2f ms por comando" % ms


def test_s13_git_config_alias_y_config_env():
    comprobar(tabla([
        "git config alias.ci commit", "git config --global alias.p push", "git config alias.x '!git add .'",
        "git config alias.CI commit", "git config --add alias.ci commit", "git config alias.ci commit && git ci -m x",
        "git --config-env=alias.ci=CI ci -m x", "git --config-env alias.ci=CI ci -m x", "cd X && git --config-env=alias.a=A a .",
    ], True), tabla([
        "git config alias.st status", "git config alias.l 'log --oneline'", "git config --get alias.ci", "git config alias.ci",
        "git config user.name x", "git config --list", "git --config-env=core.pager=P status", "git --config-env=alias.st=S log",
        "git config alias.x '!git status'",
    ], False))


def test_s13_git_update_index_y_branch_borrar():
    comprobar(tabla([
        "git update-index --assume-unchanged x", "git update-index --skip-worktree f.cs", "git -C d update-index --refresh",
        "git branch -D x", "git branch -d x", "git branch --delete x", "git branch -dr o/x", "git -C d branch -D x",
        "git branch -fD x", "cd X && git branch --delete --force x",
    ], True), tabla([
        "git branch", "git branch -a", "git branch -vv", "git branch --show-current", "git branch --list 'f*'",
        "git branch --contains abc", "git branch --sort=-committerdate", "git branch -r", "git diff --name-only",
    ], False))


def test_s13_xargs_y_find_exec_sobre_zona_protegida():
    comprobar(tabla([
        "find " + gb(DB) + " -name '*.sql' | xargs sed -i 's/a/b/'", "find " + gb(DB) + " -name '*.bak' | xargs rm",
        "find " + fw(DB) + " -name '*.bak' -exec rm {} \\;", "find " + fw(DB) + " -name '*.sql' -exec sed -i s/a/b/ {} +",
        "find " + gb(DB) + " -name x -delete", "cd " + gb(DB) + " && ls | xargs rm",
        "find " + fw(TALLER_DIR) + " -name '*.sql' | xargs sed -i s/a/b/", "find " + fw(DB) + " -name '*.sql' -exec git add {} \\;",
        "find " + gb(DB) + " -name '*.sql' | xargs -I {} cp a.sql {}",
    ], True), tabla([
        "ls | xargs rm", "find . -name x -exec rm {} \\;", "find " + gb(DB) + " -name '*.sql' | xargs grep -l x",
        "find " + fw(DB) + " -name '*.sql' -exec grep -l x {} +", "find " + fw(DB) + " -name x -print",
        "find " + fw(DB) + " -name '*.sql' | xargs -I {} cp {} " + SCRATCH_FW,
        "find " + SCRATCH_FW + " -name '*.tmp' -exec rm {} +", "find " + SCRATCH_FW + " -name '*.tmp' -delete",
        "find " + fw(DB) + " -name '*.sql' | head", "ls | xargs -I {} sed -i s/a/b/ {}",
    ], False), con_cwd([
        "ls | xargs rm", "git ls-files | xargs sed -i s/a/b/", "find . -name '*.bak' -exec rm {} \\;",
        "find . -name '*.sql' -exec sed -i s/a/b/ {} +", "find . -name '*.bak' -delete",
    ], REPO_CWD, True), con_cwd(["ls | xargs rm", "find . -name '*.bak' -exec rm {} \\;", "git ls-files | xargs grep x"], bw(INST), False),
        con_cwd(["ls | xargs grep x", "find . -name '*.sql' -exec grep -l x {} +", "find . -name x -print"], REPO_CWD, False))


def test_s13_perl_0pi_y_python_Ic():
    comprobar(tabla([
        "perl -0pi -e 's/a/b/s' " + CS, "perl -0777pi -e 's/a/b/' " + CS, "perl -0777 -pi -e 's/a/b/' " + CS, "perl -0pi.bak -e 's/a/b/' " + SQL,
        "python -Ic \"open('" + SQL + "','w').write('a')\"", "python -Bc \"open('" + SQL + "','w').write('a')\"",
        "python -sIc \"import os; os.remove('" + CS + "')\"", "py -Ic \"import subprocess; subprocess.run(['git','add','.'])\"",
    ], True), tabla([
        "perl -0ne 'print' " + CS, "perl -0777 -ne 'print' " + CS, "perl -0pe 's/a/b/' " + CS, "perl -0pi -e 's/a/b/' salida.txt",
        "python -Ic \"print(1)\"", "python -Ic \"open('salida.txt','w').write('a')\"", "python -Bc \"print(open('" + SQL + "').read())\"",
    ], False))


def test_s13_clr_file_con_destino_no_resoluble():
    comprobar(tabla([
        "[IO.File]::WriteAllText((Join-Path '" + bw(DB) + "' 'x.sql'), 'x')",
        "[IO.File]::WriteAllText((Join-Path '" + bw(TALLER_DIR) + "' 'esq.Proc_A.sql'), 'x')",
        "[IO.File]::WriteAllText(\"" + bw(DB) + "\\$n.sql\", 'x')", "[IO.File]::AppendAllText(\"" + bw(TALLER_DIR) + "\\esq.$n.sql\", 'x')",
        "[IO.File]::Copy('a.txt', (Join-Path '" + bw(DB) + "' 'x.sql'))", "[IO.File]::WriteAllText(('" + bw(DB) + "\\' + $n), 'x')",
    ], True), tabla([
        "[IO.File]::WriteAllText($ruta,'x')", "[IO.File]::WriteAllText((Join-Path $env:TEMP 'x.txt'), 'x')", "[IO.File]::WriteAllText(\"$PWD\\x.sql\", 'x')",
        "[IO.File]::ReadAllText((Join-Path '" + bw(DB) + "' 'x.sql'))", "[IO.File]::WriteAllText((Join-Path '" + SCRATCH + "' 'x.txt'), 'x')",
    ], False), con_cwd([
        "[IO.File]::WriteAllText($ruta,'x')", "[IO.File]::WriteAllText(\"$PWD\\x.sql\", 'x')", "[IO.File]::WriteAllText((Join-Path $PWD 'x.sql'), 'x')",
        "[IO.File]::WriteAllText((Join-Path (Get-Location) 'x.sql'), 'x')", "[IO.File]::Delete($f)", "[IO.File]::Copy('a.txt', $destino)",
    ], REPO_CWD, True), tabla([
        "$p = '" + bw(DB) + "\\esq\\x.sql'; [IO.File]::WriteAllText($p, 'x')",
        "$p = \"" + TALLER_W + "\"; [IO.File]::Delete($p)",
    ], True), tabla(["$p = 'salida.txt'; [IO.File]::WriteAllText($p, 'x')", "$p = '" + SCRATCH + "'; [IO.File]::WriteAllText($p, 'x')"], False),
        con_cwd(["$p = '" + SCRATCH + "'; [IO.File]::WriteAllText($p, 'x')"], REPO_CWD, False),
        con_cwd(["[IO.File]::WriteAllText($ruta,'x')", "[IO.File]::WriteAllText(\"$PWD\\x.sql\", 'x')", "[IO.File]::Copy($origen, 'salida.txt')"], bw(INST), False),
        con_cwd(["[IO.File]::ReadAllText($ruta)", "[IO.File]::Exists($ruta)", "[IO.File]::Copy($origen, '" + SCRATCH + "')"], REPO_CWD, False))


def test_s13_iex_invoke_expression_y_start_process():
    comprobar(tabla([
        "iex 'git commit -m x'", 'Invoke-Expression "git push"', "iex \"Set-Content " + TALLER_W + " x\"", "Invoke-Expression 'git add .'",
        "Start-Process git -ArgumentList 'commit','-m','x'", "Start-Process -FilePath git -ArgumentList 'add .'",
        "Start-Process powershell -ArgumentList '-Command','git push'", "Start-Process -FilePath git -ArgumentList 'push' -Wait -NoNewWindow",
        "saps git -ArgumentList 'reset','--hard'", "iex \"[IO.File]::WriteAllText('" + CS + "','x')\"", "Start-Process git -WorkingDirectory C:\\x -ArgumentList 'checkout','y'",
    ], True), tabla([
        "iex 'git status'", "Invoke-Expression 'Get-ChildItem'", "Start-Process notepad", "Start-Process git -ArgumentList 'log','-1'",
        "Start-Process dotnet -ArgumentList 'test' -Wait", "Start-Process -FilePath git -ArgumentList 'status'", "iex $comando", "Start-Process $exe",
    ], False))


def test_s13_el_scratchpad_exige_que_la_ruta_empiece_por_el_scratch_real():
    nombre = SCRATCH_BASE.name
    otro = BASE / "otro" / "tmp" / nombre / "c--x/s/x.txt"
    comprobar(tabla([
        "echo x > " + fw(DB) + "/tmp/%s/x.sql" % nombre, "Set-Content " + bw(DB) + "\\tmp\\%s\\x.sql x" % nombre,
        "cp a.txt " + fw(MOVIL) + "/tmp/%s/A.java" % nombre,
        "echo x > " + gb(DB) + "/tmp/%s/x.sql" % nombre, "echo x > " + fw(SCRATCH_BASE) + "X/" + fw(os.path.relpath(DB / "x", SCRATCH_BASE)),
    ], True), tabla([
        "echo x > " + SCRATCH, "echo x > " + SCRATCH_FW, "Set-Content " + SCRATCH + " x", "cp " + CS + " " + SCRATCH,
        "echo x > " + fw(otro), "echo x > " + gb(otro),
    ], False))


def test_s13_la_latencia_con_las_variantes_no_empeora():
    comandos = GIT_BLOQUEA + GIT_PASA + SHELL_BLOQUEA + SHELL_PASA + [
        "git config alias.ci commit", "find " + gb(DB) + " -name '*.sql' | xargs sed -i s/a/b/", "iex 'git status'",
        "[IO.File]::WriteAllText($ruta,'x')", "Start-Process git -ArgumentList 'log','-1'", "git branch -D x", "python -Ic \"print(1)\"",
    ]
    ms = _ms_por_comando(comandos, REPO_CWD)
    assert ms < 5, "analizar tarda %.2f ms por comando" % ms


def test_s13_destinos_recoge_lo_que_el_comando_escribe_con_el_mismo_parser():
    fallos = []
    d = G.destinos("sed -i s/a/b/ " + SCRATCH_FW)
    esperar(fallos, any(x.lower() == SCRATCH_FW.lower() for x in d), "sed -i del scratch no aparece: %r" % d)
    esperar(fallos, not any("s/a/b" in x for x in d), "el script de sed aparece como destino: %r" % d)
    esperar(fallos, G.destinos("cat " + SCRATCH_FW) == [], "cat no escribe")
    esperar(fallos, G.destinos("git commit -m x && echo y > " + SCRATCH_FW)[-1:] == [SCRATCH_FW], "tras un git de escritura sigue recogiendo")
    esperar(fallos, any(x.endswith("a.txt") for x in G.destinos("cd C:/x && tee a.txt")), "tee con cd")
    esperar(fallos, G.destinos("echo y > " + SCRATCH_FW) == [SCRATCH_FW], "redireccion")
    esperar(fallos, G.destinos("") == [] and G.destinos(None) == [], "vacio o None")
    antes = G.analizar("git commit -m x", None, ZONAS)
    G.destinos("git commit -m x")
    esperar(fallos, G.analizar("git commit -m x", None, ZONAS) == antes and G.analizar("cat x", None, ZONAS) is None, "destinos deja estado colgado")
    esperar(fallos, G.analizar("echo x > " + CS, None, ZONAS) is not None, "analizar sigue protegiendo tras destinos")
    comprobar(fallos)


def test_destinos_tras_un_cd_conserva_la_forma_del_origen():
    esperado = "c:/x/a.txt" if NT else "C:/x/a.txt"
    assert G.destinos("cd C:/X && tee a.txt" if NT else "cd C:/x && tee a.txt") == [esperado]


def test_una_ruta_que_no_se_resuelve_no_usa_el_cwd_del_proceso():
    previo = os.getcwd()
    os.chdir(DB)
    try:
        unidad = fw(DB)[:2] if NT else ""
        relativas_a_la_unidad = [unidad, unidad + "x.sql", unidad + "$f", unidad + "Current/x.sql", unidad + "/../x.sql",
                                 unidad + "/../../Current/x.sql"] if NT else []
        comprobar(tabla(["echo x > %x", "echo x > %x/y.sql", "echo x > $", "Set-Content %x x", "echo x > %x/../" + fw(DB) + "/x.sql"], False),
                  tabla(["echo x > " + r for r in relativas_a_la_unidad], False),
                  tabla(["echo x > x.sql"], False), con_cwd(["echo x > x.sql"], REPO_CWD, True))
        comprobar(tabla(["cd " + unidad + " && echo x > x.sql", "cd " + unidad + "/.. && echo x > x.sql"] if NT else [], False),
                  tabla(["cd " + unidad + "/ && echo x > " + fw(DB)[3:] + "/x.sql"] if NT else [], True))
    finally:
        os.chdir(previo)


def test_una_ruta_sin_unidad_toma_la_unidad_del_cwd_del_shell():
    if not NT:
        return
    sin_unidad = fw(DB)[2:]
    otra = "Z:/otra" if fw(DB)[0].upper() != "Z" else "Y:/otra"
    previo = os.getcwd()
    os.chdir(DB)
    try:
        comprobar(tabla(["echo x > " + sin_unidad + "/x.sql", "Set-Content " + bw(sin_unidad) + "\\x.sql x",
                         "cd " + bw(sin_unidad) + " && echo x > y.txt"], False),
                  con_cwd(["echo x > " + sin_unidad + "/x.sql", "cd " + bw(sin_unidad) + "; Set-Content y.txt x"], otra, False),
                  con_cwd(["echo x > " + sin_unidad + "/x.sql", "Set-Content " + bw(sin_unidad) + "\\x.sql x",
                           "cd " + bw(sin_unidad) + "; Set-Content y.txt x"], fw(DB)[:2] + "/", True),
                  con_cwd(["echo x > /dev/null", "echo x > //srv/sh/x.sql"], REPO_CWD, False))
    finally:
        os.chdir(previo)


def test_un_ancestro_de_un_repo_es_zona():
    comprobar(tabla([
        "rm -rf " + fw(EQUIPO), "Remove-Item -Recurse -Force " + bw(EQUIPO), "cd " + fw(DB) + " && rm -rf ..",
        "mv " + fw(EQUIPO) + " " + fw(BASE / "otro"), "rm -rf " + fw(BASE), "rm -rf " + fw(EQUIPO / "worktrees"),
        "find " + fw(EQUIPO) + " -name x -delete", "cd " + fw(EQUIPO) + " && ls | xargs rm", "cp a.txt " + fw(BASE) + "/",
        "rd /s /q " + bw(EQUIPO), "echo x > " + fw(DB)[:3] + "$f" if NT else "echo x > /$f",
    ] + (["rm -rf " + fw(DB)[:3], "Remove-Item -Recurse " + bw(DB)[:3]] if NT else ["rm -rf /"]), True), tabla([
        "rm -rf " + fw(BASE / "copia"), "rm -rf " + fw(INST / "tickets"), "ls " + fw(EQUIPO), "echo x > " + fw(EQUIPO) + "/notas.txt",
        "find " + fw(EQUIPO) + " -name '*.sql' | xargs grep x", "rm -rf " + fw(EQUIPO / "worktrees/web--y"),
    ], False))


def test_un_comodin_corta_la_ruta_y_la_carpeta_conocida_decide():
    comprobar(tabla([
        "rm -rf " + fw(EQUIPO) + "/*", "rm -rf " + fw(BASE) + "/eq*", "Remove-Item " + bw(EQUIPO) + "\\*\\*.sql",
        "cd " + fw(EQUIPO) + " && rm -rf *", "rm -rf " + fw(DB) + "/*.sql", "rm " + fw(TALLER_DIR) + "/esq.*.sql",
        "rm " + fw(INST / "tickets") + "/T-1*/SQL/esq.a.sql", "rm -rf " + fw(EQUIPO) + "/[dw]*", "rm -rf " + fw(EQUIPO) + "/d?",
        "rm -rf " + fw(EQUIPO) + "/[dw]b",
    ], True), tabla([
        "rm -rf " + fw(BASE / "copia") + "/*", "rm " + fw(INST / "tickets") + "/*.tmp", "rm -rf *", "cd " + fw(INST) + " && rm -rf *.log",
        "ls " + fw(EQUIPO) + "/*", "rm " + fw(SCRATCH_BASE) + "/*",
    ], False))


def test_las_llaves_y_el_extglob_cortan_como_un_comodin():
    comprobar(tabla([
        "rm -rf " + fw(EQUIPO) + "/{db,web}", "sed -i s/a/b/ " + fw(EQUIPO) + "/{db,web}/x.sql", "rm -rf " + fw(BASE) + "/{equipo,otro}",
        "cd " + fw(EQUIPO) + " && rm -rf {db,web}", "shopt -s extglob; rm -rf " + fw(EQUIPO) + "/@(db|web)",
        "shopt -s extglob; rm -rf " + fw(EQUIPO) + "/!(x)", "shopt -s extglob; rm -rf " + fw(EQUIPO) + "/+(db)",
    ], True), tabla([
        "rm -rf " + fw(BASE / "copia") + "/{a,b}", "echo x > " + fw(INST) + "/{a,b}.txt", "rm -rf " + fw(SCRATCH_BASE) + "/{a,b}",
        "shopt -s extglob; rm -rf " + fw(BASE / "copia") + "/@(a|b)", "cat " + fw(EQUIPO) + "/{db,web}/x.sql",
        "echo x > " + fw(BASE / "c++/notas.txt"), "cp a.txt " + fw(BASE / "yo@host/b.txt"), "rm " + fw(BASE / "!viejo/x.txt"),
    ], False))


def test_la_carpeta_de_un_cd_con_variable_decide_sola():
    comprobar(tabla(["cd $REPOS/db && echo x > notas.txt", "cd ${REPOS}/web; Set-Content B.cs x", "cd ~/equipo/db && rm x.sql"], True),
              tabla(["cd $NOEXISTE && echo x > notas.txt"], False))


def test_fuera_de_la_instancia_ningun_glob_del_taller_cuenta():
    config = config_loader.cargar(INST)
    config["layers"]["sql"] = dict(config["layers"]["sql"], workshop=["**/SQL/*.sql"])
    otra = G.Zonas(config, ENTORNO)
    afuera = BASE / "afuera" / "SQL"
    comprobar(tabla(["find " + fw(TALLER_DIR) + " | xargs rm", "find " + fw(INST / "x/SQL") + " | xargs rm"], True, None, otra),
              tabla(["find " + fw(afuera) + " | xargs rm", "echo x > " + fw(afuera / "a.sql")], False, None, otra))


def test_la_foto_no_se_pisa_aunque_otro_proceso_la_escriba_en_el_medio():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"original\n")
        correr(evento_escritura(archivo), raiz)
        archivo.write_bytes(b"cambiado\n")
        original = G.os.path.exists
        G.os.path.exists = lambda p: False
        try:
            G.tomar_foto(anfitrion.leer(evento_escritura(archivo)), str(raiz))
        finally:
            G.os.path.exists = original
        foto = Path(G.carpeta_fotos(str(raiz), "s1", "a1")) / (G.clave_foto(archivo) + ".foto")
        assert foto.read_bytes() == b"original\n"


@contextlib.contextmanager
def en_sistema(nombre, uid=501):
    from odd_ws import comun, rutas
    previo = rutas.PLATAFORMA, comun._uid
    rutas.PLATAFORMA, comun._uid = nombre, (lambda: uid)
    try:
        yield
    finally:
        rutas.PLATAFORMA, comun._uid = previo


def test_en_posix_el_scratch_es_el_de_claude_code():
    entorno = dict(ENTORNO, TMPDIR=str(TMPD))
    duda = "[IO.File]::WriteAllText((Join-Path '%s' $n), 'x')"
    with en_sistema("linux", uid=1000):
        zonas = G.Zonas(config_loader.cargar(INST), entorno)
        assert zonas.es_scratch(fw(TMPD / "claude-1000/x")), "en Linux cuelga de TMPDIR con el uid"
        for otra in (TMPD / "claude/x", TMPD / "claude-1001/x"):
            assert not zonas.es_scratch(fw(otra)), otra
        comprobar(tabla([duda % bw(TMPD / "claude-1000/c--x")], False, REPO_CWD, zonas),
                  tabla([duda % bw(TMPD / "claude/c--x")], True, REPO_CWD, zonas))
    with en_sistema("darwin", uid=501):
        zonas = G.Zonas(config_loader.cargar(INST), entorno)
        assert zonas.es_scratch("/tmp/claude-501/x"), "en macOS vive en /tmp aunque haya TMPDIR"
        assert not zonas.es_scratch(fw(TMPD / "claude-501/x"))


def test_en_macos_otras_mayusculas_o_la_forma_nfd_no_esconden_un_repo():
    with instancia_temporal() as raiz:
        repo = raiz / "año" / "db"
        repo.mkdir(parents=True)
        config = {"schema_version": 1, "repos": {"db": {}}, "layers": {"sql": {"extensions": [".sql"], "repos": ["db"]}}}
        (raiz / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        (raiz / "workspace.local.json").write_text(json.dumps({"repos": {"db": {"path": str(repo)}}}), encoding="utf-8")
        nfd = fw(repo).replace("ñ", "n\u0303")
        with en_sistema("darwin"):
            zonas = G.Zonas(config_loader.cargar(raiz), ENTORNO)
            comprobar(tabla(["echo x > %s/x" % nfd, "echo x > %s/x" % fw(repo).upper()], True, None, zonas))
        with en_sistema("linux"):
            zonas = G.Zonas(config_loader.cargar(raiz), ENTORNO)
            comprobar(tabla(["echo x > %s/x" % nfd], False, None, zonas))


def test_el_scratch_gana_aunque_caiga_dentro_de_una_zona():
    dentro = dict(ENTORNO, TEMP=str(DB / "tmp"), TMP=str(DB / "tmp"), TMPDIR=str(DB / "tmp"))
    scratch = DB / "tmp" / SCRATCH_BASE.name
    with en_sistema("linux", uid=os.getuid()) if MACOS else contextlib.nullcontext():
        adentro = G.Zonas(config_loader.cargar(INST), dentro)
        comprobar(tabla(["echo x > " + fw(scratch / "s/x.sql"), "rm -rf " + fw(scratch / "s")], False, None, adentro),
                  tabla(["echo x > " + fw(DB / "x.sql"), "echo x > " + fw(scratch) + "/../x.sql"], True, None, adentro))
    if MACOS:
        real = G.Zonas(config_loader.cargar(INST), dentro)
        comprobar(tabla(["echo x > " + fw(scratch / "s/x.sql")], True, None, real))


def test_x10_en_bash_una_barra_invertida_junto_a_un_punto_no_saca_un_repo_del_scratch():
    base, rel = fw(SCRATCH_BASE), fw(os.path.relpath(DB / "x", SCRATCH_BASE))
    bloquea = [
        "echo x > %s/%s" % (base, rel.replace("..", ".\\.")),
        "echo x > %s/%s" % (base, rel.replace("..", "\\.\\.")),
        "cp a.txt %s/%s" % (base, rel.replace("..", ".\\.")),
        "cd %s && echo x > %s" % (base, rel.replace("..", ".\\.")),
        "cd %s/%s && echo x > f" % (base, fw(os.path.relpath(DB, SCRATCH_BASE)).replace("..", ".\\.")),
        "cd %s/%s && echo x > db/f" % (base, fw(os.path.relpath(EQUIPO, SCRATCH_BASE)).replace("..", ".\\.")),
        "bash -c \"echo x > %s/%s\"" % (base, rel.replace("..", ".\\.")),
        "find %s/%s -delete" % (base, fw(os.path.relpath(TALLER_DIR, SCRATCH_BASE)).replace("..", ".\\.")),
    ]
    if NT:
        bloquea.append("echo x > '%s'/%s" % (bw(SCRATCH_BASE), rel.replace("..", ".\\.")))
    pasa = [
        "echo x > %s/u1\\salida.txt" % base, "echo x > %s/a\\..\\b.txt" % base, "echo x > %s/a/b/c/d/.%s" % (base, "\\." * 7),
        "echo x > %s/a/b/..\\.\\./%s" % (base, rel),
    ]
    en_powershell = [
        "echo x > %s/%s" % (base, rel.replace("..", ".\\.")),
        "[IO.File]::WriteAllText('%s/%s', 'x')" % (base, rel.replace("..", ".\\.")),
    ]
    comprobar(tabla(bloquea, True), tabla(pasa, False), tabla(en_powershell, False, herramienta="PowerShell"),
              tabla(en_powershell[1:], False))


@contextlib.contextmanager
def posix_simulado(enlaces, uid=1000, plataforma="linux"):
    import posixpath
    from odd_ws import comun, rutas

    def lstat(ruta):
        if os.fspath(ruta) in enlaces:
            return os.stat_result((stat.S_IFLNK | 0o777,) + (0,) * 9)
        raise FileNotFoundError(ruta)

    previo = os.name, os.path, os.lstat, os.readlink, rutas.PLATAFORMA, comun._uid
    os.name, os.path, os.lstat, os.readlink = "posix", posixpath, lstat, (lambda ruta: enlaces[os.fspath(ruta)])
    rutas.PLATAFORMA, comun._uid = plataforma, (lambda: uid)
    try:
        yield
    finally:
        os.name, os.path, os.lstat, os.readlink, rutas.PLATAFORMA, comun._uid = previo


def test_x10_x11_en_posix_un_enlace_seguido_de_dos_puntos_se_resuelve_despues_del_enlace():
    config = {"raiz": "/home/u/inst", "repos": {"db": {"path": "/home/u/equipo/db"}},
              "layers": {"sql": {"extensions": [".sql"], "repos": ["db"]}}}
    with posix_simulado({"/tmp/claude-1000/jdb": "/home/u/equipo/db/sub", "/home/u/equipo/afuera": "/tmp/otra"}):
        zonas = G.Zonas(config, {"TMPDIR": "/tmp"})
        assert zonas.scratch == "/tmp/claude-1000", zonas.scratch
        scratch, equipo = "/tmp/claude-1000", "/home/u/equipo"
        unir = "[IO.File]::WriteAllText((Join-Path '%s' '%s'), 'x')"
        comprobar(tabla(["echo x > jdb/../x", "cp a.txt jdb/../x.sql", "rm -rf jdb/..", "cd -P jdb/.. && echo x > y"], True, scratch, zonas),
                  tabla(["echo x > %s/jdb/../x" % scratch, "rm -rf %s/jdb/.." % scratch, unir % (scratch, "jdb/../x"),
                         unir % (scratch, "../../home/u/equipo/db/x"), "echo x > %s/.\\./.\\./home/u/equipo/db/x" % scratch], True, None, zonas),
                  tabla(["echo x > x/../y", "echo x > jdb/../../../../../tmp/claude-1000/y", "cd jdb/.. && echo x > y"], False, scratch, zonas),
                  tabla(["echo x > %s/x/../y" % scratch, unir % (scratch, "x/../y")], False, None, zonas),
                  tabla(["echo x > db/no-existe/../x", "echo x > db/x", "cd afuera/.. && echo x > db/x"], True, equipo, zonas),
                  tabla(["echo x > afuera/../db/x", "cd -P afuera/.. && echo x > db/x"], False, equipo, zonas))


def test_x10_en_posix_un_enlace_real_del_scratch_hacia_un_repo_seguido_de_dos_puntos_bloquea():
    if NT:
        print("      (en Windows el .. se resuelve como texto antes de seguir el enlace: lo prueba el CI de POSIX)")
        return
    uid = 900000000 + os.getpid()
    scratch = TMPD / ("claude-%d" % uid)
    destino = DB / "x10"
    scratch.mkdir()
    destino.mkdir()
    enlace = scratch / "jdb"
    try:
        os.symlink(destino, enlace, target_is_directory=True)
        with en_sistema("linux", uid=uid):
            zonas = G.Zonas(config_loader.cargar(INST), dict(ENTORNO, TMPDIR=str(TMPD)))
            comprobar(tabla(["echo x > %s/jdb/../x" % fw(scratch), "rm -rf %s/jdb/.." % fw(scratch),
                             "cd -P %s/jdb/.. && echo x > y" % fw(scratch)], True, None, zonas),
                      tabla(["echo x > %s/x/../y" % fw(scratch), "echo x > %s/y" % fw(scratch),
                             "cd %s/jdb/.. && echo x > y" % fw(scratch)], False, None, zonas))
    finally:
        if enlace.is_symlink():
            os.unlink(enlace)
        os.rmdir(scratch)
        os.rmdir(destino)


CONFIG_WS = {"raiz": "/home/u/inst", "repos": {"mi_repo": {"path": "/home/u/ws/mi_repo"}},
             "layers": {"sql": {"extensions": [".sql"], "repos": ["mi_repo"]}}}


def test_b1_en_posix_el_cd_quita_los_dos_puntos_como_texto_salvo_con_p_y_el_kernel_no():
    with posix_simulado({"/home/u/ws/lnk": "/opt/data/sub", "/home/u/ws/mi_repo/out": "/opt/data/sub"}):
        zonas = G.Zonas(CONFIG_WS, {"TMPDIR": "/tmp"})
        comprobar(tabla(["cd /home/u/ws/lnk && cd .. && echo x > mi_repo/f", "cd /home/u/ws/lnk; cd ..; echo x > mi_repo/f",
                         "cd /home/u/ws/lnk/.. && echo x > mi_repo/f", "pushd /home/u/ws/lnk/.. && echo x > mi_repo/f",
                         "cd /home/u/ws/mi_repo/out/.. && echo x > f", "cd /home/u/ws/mi_repo/out/.. && cp a.txt f",
                         "cd /home/u/ws && cd lnk/.. && echo x > mi_repo/f", "cd -L /home/u/ws/lnk/.. && echo x > mi_repo/f",
                         "cd /home/u/ws/lnk && echo x > ../../../home/u/ws/mi_repo/f",
                         "cd -P /home/u/ws/lnk && cd .. && echo x > ../../home/u/ws/mi_repo/f"], True, None, zonas),
                  tabla(["cd -P /home/u/ws/mi_repo/out/.. && echo x > f", "cd -LP /home/u/ws/mi_repo/out/.. && echo x > f",
                         "cd /home/u/ws/lnk && echo x > ../x", "cd /home/u/ws/lnk/.. && echo x > f"], False, None, zonas),
                  tabla(["set -P; cd /home/u/ws/lnk && cd .. && echo x > ../../home/u/ws/mi_repo/f",
                         "set -o physical; cd /home/u/ws/lnk && cd .. && echo x > ../../home/u/ws/mi_repo/f",
                         "set -eP && cd /home/u/ws/lnk && cd .. && echo x > ../../home/u/ws/mi_repo/f",
                         "set -P; cd -L /home/u/ws/lnk/.. && echo x > mi_repo/f", "set -P; set +P; cd /home/u/ws/lnk/.. && echo x > mi_repo/f",
                         "set -o physical; set +o physical; cd /home/u/ws/lnk/.. && echo x > mi_repo/f"], True, None, zonas),
                  tabla(["set -P; cd /home/u/ws/mi_repo/out/.. && echo x > f", "set -e; cd /home/u/ws/lnk/.. && echo x > f"], False, None, zonas))
    with posix_simulado({"/tmp": "private/tmp", "/var": "private/var"}, plataforma="darwin"):
        zonas = G.Zonas(dict(CONFIG_WS, raiz="/Users/u/inst", repos={"mi_repo": {"path": "/Users/u/ws/mi_repo"}}), {})
        comprobar(tabla(["cd /tmp/.. && echo x > Users/u/ws/mi_repo/f", "cd /tmp && cd .. && echo x > Users/u/ws/mi_repo/f"], True, None, zonas),
                  tabla(["echo x > /tmp/claude-1000/x/../y", "cd -P /tmp/.. && echo x > Users/u/ws/mi_repo/f"], False, None, zonas))


def test_b2_un_cd_cuyas_lecturas_de_bash_llevan_a_carpetas_distintas_deja_el_cwd_ambiguo():
    base, rel = fw(SCRATCH_BASE), fw(os.path.relpath(DB / "x", SCRATCH_BASE.parent / "x"))
    comprobar(tabla(["cd %s/.\\./x && echo x > %s" % (base, rel), "cd %s && cd .\\./x && echo x > %s" % (base, rel),
                     "cd %s/.\\./x && cd sub && echo x > ../%s" % (base, rel),
                     "cd %s/.\\./%s && ls | xargs rm" % (base, fw(os.path.relpath(DB, SCRATCH_BASE.parent))),
                     "cd %s/.\\./%s && find -delete" % (base, fw(os.path.relpath(DB, SCRATCH_BASE.parent)))], True),
              tabla(["cd %s/a/b/c/d/.%s && echo x > y" % (base, "\\." * 7),
                     "cd %s/.\\./x && echo x > %s/y" % (base, base), "cd %s/u1 && echo x > salida.txt" % base,
                     "cd %s && echo x > salida.txt" % bw(SCRATCH_BASE / "u1"), "cd %s/.\\./x && echo x > nul" % base,
                     "cd %s/.\\./x && echo x > /dev/null" % base], False),
              tabla(["cd %s/.\\./x && echo x > y" % base], False, herramienta="PowerShell"))
    with posix_simulado({}):
        zonas = G.Zonas(CONFIG_WS, {"TMPDIR": "/tmp"})
        comprobar(tabla(["cd /tmp/claude-1000/.\\./.\\./home/u/otro && echo x > ../ws/mi_repo/f",
                         "cd /tmp/claude-1000/.\\./.\\./home/u/otro && cd ../ws && echo x > mi_repo/f",
                         "cd /tmp/claude-1000/.\\./.\\./home/u/otro && echo x > $PWD/../ws/mi_repo/f"], True, None, zonas),
                  tabla(["cd /tmp/claude-1000/x && echo x > ../y", "cd /tmp/claude-1000/.\\./.\\./home/u/otro && echo x > y",
                         'cd "/tmp/claude-1000/x\\y" && echo x > y'], False, None, zonas))


def test_b2_en_windows_el_cwd_ambiguo_decide_con_cada_carpeta_posible():
    if not NT:
        print("      (rutas de Windows: lo prueba el CI de Windows)")
        return
    config = {"raiz": "C:\\Proyecto\\inst", "repos": {"mi_repo": {"path": "C:\\Proyecto\\mi_repo"}},
              "layers": {"sql": {"extensions": [".sql"], "repos": ["mi_repo"]}}}
    zonas = G.Zonas(config, {"TEMP": "C:\\Users\\u\\AppData\\Local\\Temp", "SYSTEMROOT": "C:\\Windows"})
    scratch = "C:/Users/u/AppData/Local/Temp/claude"
    comprobar(tabla(["cd %s/.\\./.\\. && echo x > ../../../../Proyecto/mi_repo/f" % scratch,
                     "cd %s && cd .\\./.\\./.\\./.\\. && echo x > ../../Proyecto/mi_repo/x" % scratch,
                     "cd ..\\x && cd .. && echo x > mi_repo/f"], True, "C:\\Proyecto", zonas),
              tabla(["cd %s/.\\./.\\. && echo x > ../../../Proyecto/mi_repo/f" % scratch, "cd %s/.\\./.\\. && echo x > y" % scratch,
                     'cd "%s\\x" && echo x > y' % scratch.replace("/", "\\"), "cd C:\\Users\\u\\proj && echo x > f"], False, None, zonas))


def test_x10_join_path_con_dos_puntos_decide_el_scratch_con_la_ruta_unida():
    rel = fw(os.path.relpath(DB / "x", SCRATCH_BASE))
    unir = "[IO.File]::WriteAllText((Join-Path '%s' '%s'), 'x')"
    bloquea = [unir % (fw(SCRATCH_BASE), rel), "[IO.File]::Copy('a.txt', (Join-Path '%s' '%s'))" % (fw(SCRATCH_BASE), rel),
               "[IO.File]::WriteAllText((Join-Path '%s' 'u1' '../%s'), 'x')" % (fw(SCRATCH_BASE), rel)]
    if NT:
        bloquea.append(unir % (bw(SCRATCH_BASE), bw(rel)))
    comprobar(tabla(bloquea, True), tabla(bloquea, True, herramienta="PowerShell"),
              con_cwd([unir % (fw(SCRATCH_BASE), "$n/../x")], REPO_CWD, True),
              con_cwd([unir % (fw(SCRATCH_BASE), "u1/../salida.txt"), unir % (fw(SCRATCH_BASE / "a/.."), "x.txt"),
                       unir % (fw(SCRATCH_BASE), "x.txt"), "[IO.File]::WriteAllText((Join-Path '%s' $n), 'x')" % fw(SCRATCH_BASE)],
                      REPO_CWD, False))


def test_x10_combine_con_un_hijo_absoluto_decide_el_scratch_con_ese_hijo():
    base = fw(SCRATCH_BASE)
    combinar = "[IO.File]::WriteAllText([IO.Path]::Combine('%s', '%s'), 'x')"
    bloquea = [combinar % (base, fw(DB / "x")), combinar % (base, fw(TALLER_DIR / "esq.Proc_A.sql")),
               "[IO.File]::Copy('a.txt', [System.IO.Path]::Combine('%s', 'u1', '%s'))" % (base, fw(DB / "x")),
               "[IO.File]::WriteAllText([IO.Path]::Combine('%s', \"$env:REPOS/db/x\"), 'x')" % base]
    if NT:
        bloquea.append(combinar % (bw(SCRATCH_BASE), bw(DB / "x.sql")))
    pasa = [combinar % (base, "u1/x.txt"), combinar % (fw(DB), base + "/x.txt"),
            "[IO.File]::WriteAllText((Join-Path '%s' '%s'), 'x')" % (base, fw(DB / "x"))]
    comprobar(tabla(bloquea, True), tabla(bloquea, True, herramienta="PowerShell"), tabla(pasa, False),
              con_cwd([combinar % (base, "u1/x.txt"), "[IO.File]::WriteAllText([IO.Path]::Combine('%s', $n), 'x')" % base], REPO_CWD, False))


def test_destinos_no_inventa_rutas_de_capa():
    assert G.destinos("robocopy a " + fw(DB / "sub") + " /E") == [fw(DB / "sub")]
    assert G.destinos("xcopy /Y a.txt " + fw(DB / "sub")) == [fw(DB / "sub")]


def test_zonas_por_contencion_y_no_por_nombre():
    comprobar(tabla([
        "echo x > " + fw(DB) + "/notas.txt", "echo x > " + fw(WEB) + "/appsettings.json", "rm " + fw(MOVIL) + "/build.gradle",
    ], True), tabla([
        "echo x > " + fw(BASE / "copia/equipo/db/x.sql"), "echo x > " + fw(EQUIPO) + "/notas.txt",
        "echo x > " + fw(INST) + "/x.sql", "echo x > " + fw(INST / "tickets/T-123-x/SQL/otro.sql"),
    ], False))


def test_un_worktree_registrado_es_zona_y_uno_sin_registrar_no():
    suelto = EQUIPO / "worktrees" / "web--y"
    suelto.mkdir(parents=True, exist_ok=True)
    comprobar(tabla([
        "echo x > " + fw(WT) + "/notas.txt", "echo x > " + fw(WT) + "/app/src/main/java/A.java", "cd " + gb(WT) + " && rm README.md",
    ], True), tabla(["echo x > " + fw(suelto) + "/B.cs", "cd " + fw(suelto) + " && rm B.cs"], False))


def test_una_junction_o_un_enlace_hacia_un_repo_es_zona():
    enlace = BASE / "atajo"
    if NT:
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(DB)], capture_output=True)
        assert r.returncode == 0, r
    else:
        os.symlink(DB, enlace)
    try:
        comprobar(tabla(["echo x > " + fw(enlace) + "/x.sql", "echo x > " + fw(enlace) + "/notas.txt", "cd " + fw(enlace) + " && ls | xargs rm"], True))
    finally:
        os.rmdir(enlace) if NT else os.unlink(enlace)


def test_la_ruta_que_llega_por_una_variable_del_mismo_comando_se_ve():
    db, sql = fw(DB), SQL
    comprobar(tabla(["R=%s; echo x > \"$R/f.sql\"" % db, "R=%s; cd \"$R\" && echo x > f.sql" % db, "R=%s && cp a.txt $R/f.sql" % db, "F=%s; sed -i s/a/b/ \"$F\"" % sql,
                     "R=%s; D=$R/sub; tee $D/f.sql < a" % db, "R=%s; git -C \"$R\" commit -m x" % db], True),
              tabla(["$r = '%s'; Set-Content $r/f.sql 'x'" % db, "$r='%s'; Copy-Item a.txt \"$r/f.sql\"" % db, "$f = '%s'; Remove-Item $f" % sql], True, herramienta="PowerShell"),
              tabla(["D=%s; echo x > \"$D\"" % SCRATCH_FW, "R=%s; cat \"$R/f.sql\"" % db, "D=$(mktemp -d); echo x > \"$D/f.sql\"", "R=%s; git -C \"$R\" status" % db], False),
              tabla(["$t = New-TemporaryFile; Set-Content $t 'x'", "$r = '%s'; Get-Content $r/f.sql" % db], False, herramienta="PowerShell"))


def test_un_cmdlet_con_opciones_abreviadas_o_con_la_ruta_calculada_se_lee_como_antes():
    rel = fw(DB) + "/f.sql"
    comprobar(tabla(["$c | Out-File -App " + rel, "$c | Out-File -NoC " + rel, "$c | Out-File -FileP " + rel, "Set-Content -Fo %s 'x'" % rel, "Set-Content -NoN %s 'x'" % rel,
                     "Set-Content %s 'x' -Raro 3" % rel, "Tee-Object %s -InputObject x" % rel, "x | Tee-Object -FilePath " + rel, "clc " + rel], True, herramienta="PowerShell"),
              tabla(["$f = Join-Path $PWD 'src/a.ts'; Set-Content -Path $f -Value $c -Encoding utf8", "$f = Join-Path '%s' 'src/a.ts'; Set-Content $f 'x'" % fw(DB),
                     "Get-ChildItem *.ts | ForEach-Object { (Get-Content $_) | Set-Content $_ -Encoding utf8 }",
                     "foreach ($f in $fs) { Set-Content -Path $f -Value 'x' -Encoding utf8 }"], True, REPO_CWD, herramienta="PowerShell"),
              tabla(["$f = Join-Path '%s' 'a.txt'; Set-Content $f 'x'" % fw(SCRATCH_BASE / "c--x/sesion/scratchpad"), "Get-Content " + rel + " | Tee-Object -Variable t"], False,
                    herramienta="PowerShell"))


def test_un_splat_de_powershell_se_lee_con_lo_que_guarda_su_variable():
    comprobar(tabla(["$p = @{Path='%s'; Value='x'}; Set-Content @p" % SQL, "$p = @{\n  'Path' = '%s'\n}\nRemove-Item @p" % SQL, "$a = @('commit','-m','x'); git @a",
                     "$a = @(\n  'commit'\n  '-m'\n  'x'\n)\ngit @a"], True, REPO_CWD, herramienta="PowerShell"),
              tabla(["$p = @{Path='%s'; Value='x'}; Set-Content @p" % SCRATCH_FW, "$a = @('status','-s'); git @a", "$p = @{Path='%s'}; Get-Content @p" % SQL], False, REPO_CWD,
                    herramienta="PowerShell"))


def test_una_variable_que_cambia_a_algo_que_no_se_lee_pierde_su_valor():
    db, scr = fw(DB), SCRATCH_FW
    comprobar(tabla(["$r = '%s'; $r = $PWD; Set-Content \"$r/src/a.ts\" 'x' -Encoding utf8" % scr, "$r = '%s'; foreach ($r in $x) { Set-Content $r 'x' -Encoding utf8 }" % scr,
                     "Set-Content \"$($r)/src/a.ts\" 'x' -Encoding utf8", "$p = @{ Path = $f; Value = 'x' }; Set-Content @p", "$p = @{ LP = '%s'; Value = 'x' }; Set-Content @p" % SQL,
                     "Get-ChildItem src | Remove-Item -ErrorAction Stop", "ls *.ts | % { Set-Content $_ 'x' -Encoding utf8 }"], True, REPO_CWD, herramienta="PowerShell"),
              tabla(["R=%s; for R in a b; do echo x > $R/f.sql; done" % db, "R=%s; read R; echo x > $R/f.sql" % db, "R=%s; unset R; echo x > $R/f.sql" % db], False),
              tabla(["R=%s; while read -r R S; do echo x > $R/f.sql; done < f" % db, "R=%s; select R in a b; do echo x > $R/f.sql; done" % db,
                     "R=%s; for R; do echo x > $R/f.sql; done" % db], False),
              tabla(["R=%s; for i in a b; do echo x > $R/$i.sql; done" % db, "R=%s; echo x > $R/f.sql # for R in a, read R" % db], True))
    con_la_de_git_bash = G.Zonas(config_loader.cargar(INST), {**ENTORNO, "_": SCRATCH_FW})
    comprobar(tabla(["ls *.ts | % { Set-Content $_ 'x' -Encoding utf8 }", "Remove-Item $noexiste -ErrorAction Stop"], True, REPO_CWD, con_la_de_git_bash, herramienta="PowerShell"))


def test_el_separador_de_un_join_de_python_no_es_una_ruta():
    codigo = "python -c \"open('a','w').write('/'.join(['x','y']))\""
    comprobar(tabla(["cd %s && %s" % (fw(SCRATCH_BASE / "c--x/sesion/scratchpad"), codigo)], False, REPO_CWD), tabla(["cd %s && %s" % (fw(DB), codigo)], True),
              tabla(["python -c \"open('%s','w').write('/'.join(x))\"" % SQL], True))


def test_una_variable_que_se_dobla_no_llena_la_memoria_ni_se_lee():
    import tracemalloc

    doblada = "a=xxxx\n" + "a=$a$a\n" * 26 + "echo x > " + SCRATCH_FW
    muchas = "".join("v%d=x\n" % n for n in range(5000)) + "echo x > " + SCRATCH_FW
    for comando in (doblada, muchas):
        tracemalloc.start()
        try:
            comprobar(tabla([comando], False))
            pico = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert pico < 60 * 1000 * 1000, pico


def test_el_valor_de_una_opcion_de_un_cmdlet_o_un_mayor_dentro_de_comillas_no_son_una_ruta():
    comprobar(tabla(["Remove-Item %s -ErrorAction SilentlyContinue" % SCRATCH_FW, "Set-Content %s 'hola'" % SCRATCH_FW, "New-Item -ItemType File %s" % SCRATCH_FW,
                     "Remove-Item %s -Filter *.txt" % SCRATCH_FW], False, REPO_CWD, herramienta="PowerShell"),
              tabla(["Remove-Item %s -ErrorAction SilentlyContinue" % SQL, "Set-Content %s 'hola'" % SQL, "Set-Content -Value 'hola' -Path %s" % SQL,
                     "New-Item -ItemType File %s" % SQL, "Remove-Item %s, %s" % (SCRATCH_FW, SQL), "Set-Content %s, %s 'x'" % (SCRATCH_FW, SQL),
                     "Set-Content -Path %s, %s -Value 'x'" % (SCRATCH_FW, SQL)], True, herramienta="PowerShell"),
              tabla(["((i++)); echo 'a -> b'", "i=0; ((i+=1)); echo \"x > y\""], False, REPO_CWD),
              tabla(["((i++)); echo a > b"], True, REPO_CWD))


def test_las_variables_se_expanden_con_el_entorno():
    comprobar(tabla([
        "echo x > $REPOS/db/x.sql", "echo x > ${REPOS}/db/notas.txt", "Set-Content $env:REPOS\\db\\x.sql x", "echo x > %REPOS%\\db\\x.sql",
        "echo x > ~/equipo/db/x.sql", "Set-Content ~\\equipo\\web\\B.cs x", "cd $REPOS/db && ls | xargs rm",
        "echo x > $HOME/inst/tickets/T-123-x/SQL/esq.Proc_A.sql",
    ], True), tabla([
        "echo x > $NOEXISTE/db/x.sql", "echo x > %NOEXISTE%\\db\\x.sql", "echo x > ~otro/equipo/db/x.sql", "echo x > ${NOEXISTE}",
        "echo x > $REPOS/../copia/db/x.sql", "cd $NOEXISTE && ls | xargs rm",
    ], False))


def test_una_variable_desconocida_corta_la_ruta_en_la_parte_conocida():
    comprobar(tabla([
        "echo x > " + fw(DB) + "/$f", "echo x > " + fw(DB) + "/sub/${f}.sql", "echo x > " + fw(TALLER_DIR) + "/$f",
        "Set-Content " + bw(DB) + "\\%F% x", "echo x > $REPOS/db/$f",
    ], True), tabla([
        "echo x > " + fw(INST) + "/$f", "echo x > " + fw(INST / "tickets") + "/$f", "echo x > $f", "echo x > $NOEXISTE/db/$f",
        "echo x > " + fw(BASE / "copia") + "/$f",
    ], False))


def test_pwd_es_la_carpeta_del_shell_y_no_la_del_hook():
    comprobar(tabla(["echo x > $PWD/x.txt", "echo x > ${PWD}/x.sql"], False),
              con_cwd(["echo x > $PWD/x.txt", "echo x > ${PWD}/x.sql"], REPO_CWD, True),
              tabla(["cd " + fw(INST) + " && echo x > $PWD/x.txt"], False),
              tabla(["cd " + fw(DB) + " && echo x > $PWD/x.txt"], True))


def test_el_scratch_sale_del_entorno():
    duda = "[IO.File]::WriteAllText((Join-Path '" + bw(SCRATCH_BASE / "c--x") + "' $n), 'x')"
    sin_temporal = {k: v for k, v in ENTORNO.items() if k not in ("TEMP", "TMP", "TMPDIR")}
    otra = G.Zonas(config_loader.cargar(INST), sin_temporal)
    if MACOS:
        comprobar(con_cwd([duda], REPO_CWD, False), tabla([duda], False, REPO_CWD, otra))
        movido = G.Zonas(config_loader.cargar(INST), dict(ENTORNO, TMPDIR=str(BASE / "otro")))
        assert movido.es_scratch(SCRATCH_FW), "en macOS el scratch no sale del entorno: sin temporal, sigue en /tmp"
        assert not movido.es_scratch(fw(BASE / "otro" / SCRATCH_BASE.name / "x"))
    else:
        comprobar(con_cwd([duda], REPO_CWD, False), tabla([duda], True, REPO_CWD, otra))
    if NT:
        assert G.Zonas(config_loader.cargar(INST), dict(ENTORNO, TMP=str(BASE / "otro"))).es_scratch(SCRATCH_FW)
        assert not G.Zonas(config_loader.cargar(INST), dict(ENTORNO, TEMP=str(BASE / "otro"))).es_scratch(SCRATCH_FW)
        assert G.Zonas(config_loader.cargar(INST), dict(sin_temporal, SYSTEMROOT=str(BASE))).es_scratch(fw(BASE / "temp/claude/x"))
    else:
        assert G.Zonas(config_loader.cargar(INST), sin_temporal).es_scratch("/tmp/%s/x" % SCRATCH_BASE.name)
        if not MACOS:
            assert G.Zonas(config_loader.cargar(INST), dict(ENTORNO, TMPDIR=str(BASE / "otro"))).es_scratch(
                fw(BASE / "otro" / SCRATCH_BASE.name / "x")), "en Linux el scratch sale de TMPDIR"
    assert not ZONAS.es_scratch(fw(SCRATCH_BASE) + "X/y") and not ZONAS.es_scratch(None)


def test_la_carpeta_padre_del_taller_es_zona():
    config = config_loader.cargar(INST)
    config["layers"]["notas"] = {"extensions": [".md"], "workshop": ["notas/**"]}
    otra = G.Zonas(config, ENTORNO)
    comprobar(tabla(["find " + fw(TALLER_DIR) + " | xargs rm", "robocopy a " + fw(TALLER_DIR) + " /E"], True),
              tabla(["find " + fw(INST / "tickets") + " | xargs rm", "find " + fw(INST / "tickets/T-123-x") + " | xargs rm",
                     "find " + fw(INST) + " | xargs rm"], False),
              tabla(["find " + fw(INST / "notas") + " | xargs rm", "find " + fw(INST / "notas/a/b") + " | xargs rm"], True, None, otra),
              tabla(["find " + fw(INST / "notas") + " | xargs rm"], False))


def test_un_plazo_vencido_calla():
    assert correr(evento_bash("echo x > " + CS), plazo=-1) == (0, "", b"")
    assert correr(evento_bash("git commit -m x"), plazo=-1) == (0, "", b"")
    assert G.analizar("echo x > " + CS, None, ZONAS), "el limite de una corrida no queda para la siguiente"
    assert correr(evento_bash("echo x > " + CS), plazo=PLAZO_HOLGADO)[0] == 2


def _hooks_del_plugin():
    datos = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    for evento_, grupos in datos["hooks"].items():
        for grupo in grupos:
            for h in grupo["hooks"]:
                _, _, _, _, script, *resto = h["command"].split()
                yield evento_, grupo.get("matcher") or "", dict(h, args=["${CLAUDE_PLUGIN_ROOT}/scripts/" + script, *resto])


def test_esta_cableado_en_pre_tool_use_con_8_s():
    from odd_ws.comun import plazo_de
    cableados = [(e, m, h) for e, m, h in _hooks_del_plugin()
                 if h["args"][0] == "${CLAUDE_PLUGIN_ROOT}/scripts/despachar.py" and "writer_guard" in h["args"][1:]]
    assert [(e, m) for e, m, _ in cableados] == [("PreToolUse", "Edit|Write"), ("PreToolUse", "Bash|PowerShell")], cableados
    assert {(h["timeout"], plazo_de(h["args"][1:])) for _, _, h in cableados} == {(30, 8)}, cableados


def evento_escritura(ruta, herramienta="Edit", sesion="s1", agente="a1", **extra):
    e = {"hook_event_name": "PreToolUse", "tool_name": herramienta, "session_id": sesion, "agent_id": agente,
         "agent_type": "writer-sql", "cwd": str(INST), "tool_input": {"file_path": str(ruta)}}
    e.update(extra)
    return e


def fotos_de(raiz, sesion="s1", agente="a1"):
    carpeta = Path(G.carpeta_fotos(str(raiz), sesion, agente))
    return sorted(p.name for p in carpeta.iterdir()) if carpeta.is_dir() else []


def test_el_sed_de_macos_con_su_sufijo_vacio_escribe_en_los_archivos_y_no_en_su_script():
    for comando, esperados in (("sed -i '' 's/viejo.sql/nuevo.sql/' README.md", ["README.md"]), ("sed -i '' 's/a/b/' README.md x.sql", ["README.md", "x.sql"]),
                               ("sed -i 's/viejo.sql/nuevo.sql/' README.md", ["README.md"]),
                               ("sed -i .bak 's/viejo.sql/nuevo.sql/' README.md", ["README.md"]), ("sed -i .bak -e 's/a/b/' x.sql", ["x.sql"])):
        assert [Path(d).name for d in G.destinos(comando)] == esperados, (comando, G.destinos(comando))


def test_escribir_por_la_ruta_larga_de_windows_se_frena_igual():
    if os.name != "nt":
        return
    formas = [forma % (bw(SQL) if "\\" in forma else fw(SQL)) for forma in casa_de_pruebas.FORMAS_LARGAS]
    comprobar(tabla([c % f for f in formas for c in ("echo x > '%s'", "rm '%s'", "sed -i s/a/b/ '%s'")], True, REPO_CWD),
              tabla([c % f for f in formas for c in ("Set-Content '%s' x", "Remove-Item -LiteralPath '%s'")], True, REPO_CWD, herramienta="PowerShell"),
              tabla(["cat '%s'" % f for f in formas], False, REPO_CWD))


def test_un_writer_que_edita_una_ruta_de_red_no_sale_a_buscar_el_servidor():
    if os.name != "nt":
        return
    with instancia_temporal() as raiz:
        for forma in casa_de_pruebas.FORMAS_DE_RED:
            with casa_de_pruebas.sin_tocar("servidor-que-no-se-toca") as tocados:
                salida = correr(evento_escritura(forma % ("servidor-que-no-se-toca", "sql")), raiz)
            assert (salida, tocados) == ((0, "", b""), []), (forma, salida, tocados)


def test_una_instancia_en_una_carpeta_compartida_guarda_la_foto_del_writer():
    if os.name != "nt":
        return
    with instancia_temporal() as raiz:
        red = "//127.0.0.1/%s$%s" % (fw(raiz)[0], fw(raiz)[2:])
        if not os.path.isdir(red):
            return
        (raiz / "A.sql").write_text("x", encoding="utf-8")
        assert correr(evento_escritura(red + "/A.sql"), red) == (0, "", b"") and len(fotos_de(raiz)) == 1, fotos_de(raiz)


def test_s9_el_primer_toque_guarda_la_foto_y_nunca_bloquea():
    with instancia_temporal() as raiz:
        archivo = raiz / "taller" / "A.sql"
        archivo.parent.mkdir()
        archivo.write_bytes(b"linea 1\r\nlinea 2\r\n")
        for herramienta in ("Edit", "Write", "MultiEdit"):
            r = correr(evento_escritura(archivo, herramienta), raiz)
            assert r == (0, "", b""), (herramienta, r)
        carpeta = Path(G.carpeta_fotos(str(raiz), "s1", "a1"))
        assert fotos_de(raiz) == [G.clave_foto(archivo) + ".foto"], fotos_de(raiz)
        assert (carpeta / (G.clave_foto(archivo) + ".foto")).read_bytes() == b"linea 1\r\nlinea 2\r\n"
        assert carpeta.parent.name == "s1" and carpeta.name == "a1.fotos", carpeta
        assert fw(carpeta.parent.parent) == fw(raiz / convencion.ESTADO_WRITERS), carpeta


def test_s9_la_segunda_foto_no_pisa_la_primera_y_la_ruta_se_normaliza():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"original\n")
        correr(evento_escritura(archivo), raiz)
        archivo.write_bytes(b"cambiado por el writer\n")
        correr(evento_escritura(archivo, "Write"), raiz)
        correr(evento_escritura(fw(archivo)), raiz)
        correr(evento_escritura(str(archivo).upper() if NT else archivo), raiz)
        assert len(fotos_de(raiz)) == 1, fotos_de(raiz)
        foto = Path(G.carpeta_fotos(str(raiz), "s1", "a1")) / (G.clave_foto(archivo) + ".foto")
        assert foto.is_file() and foto.read_bytes() == b"original\n"
        correr(evento_escritura(archivo, agente="a2"), raiz)
        assert fotos_de(raiz, agente="a2") == [G.clave_foto(archivo) + ".foto"]


def test_s9_un_archivo_que_no_existia_deja_la_marca_nuevo_explicita():
    with instancia_temporal() as raiz:
        nuevo = raiz / "Nuevo.sql"
        correr(evento_escritura(nuevo, "Write"), raiz)
        nuevo.write_bytes(b"x\n")
        correr(evento_escritura(nuevo, "Edit"), raiz)
        assert fotos_de(raiz) == [G.clave_foto(nuevo) + ".nuevo"], fotos_de(raiz)


def test_s9_una_ruta_relativa_se_resuelve_contra_el_cwd_del_evento():
    with instancia_temporal() as raiz:
        archivo = raiz / "sub" / "A.sql"
        archivo.parent.mkdir()
        archivo.write_bytes(b"x\n")
        correr(evento_escritura("A.sql", cwd=str(archivo.parent)), raiz)
        assert fotos_de(raiz) == [G.clave_foto(archivo) + ".foto"], fotos_de(raiz)


def test_s9_sin_agent_id_o_con_ids_raros_no_toca_disco():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        sin_agente = evento_escritura(archivo)
        del sin_agente["agent_id"]
        casos = [sin_agente, evento_escritura(archivo, agente="../x"), evento_escritura(archivo, sesion="a/b"),
                 evento_escritura(archivo, agente=7), dict(evento_escritura(archivo), tool_input={}),
                 dict(evento_escritura(archivo), tool_input=None), evento_escritura(archivo, hook_event_name="PostToolUse"),
                 evento_escritura(archivo, agente="odd-ws:a1")]
        for e in casos:
            assert correr(e, raiz) == (0, "", b""), e
        assert not (raiz / ".claude").exists()


def test_s9_falla_abierto_si_la_foto_no_se_puede_escribir():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        (raiz / ".claude").mkdir()
        tapon = raiz / ".claude" / "estado"
        tapon.write_text("no soy una carpeta", encoding="utf-8")
        assert correr(evento_escritura(archivo), raiz) == (0, "", b"")
        assert tapon.read_text(encoding="utf-8") == "no soy una carpeta"
        tapon.unlink()
        tapon.mkdir()
        (tapon / "writers").write_text("no soy una carpeta", encoding="utf-8")
        assert correr(evento_escritura(archivo), raiz) == correr(evento_escritura(archivo), raiz) == (0, "", b"")
        [anotada] = G.fallas.leer(raiz)
        assert (anotada["hook"], anotada["evento"], anotada["sesion"]) == ("writer_guard", "PreToolUse", "s1") and "writers" in anotada["mensaje"], anotada
        os.remove(tapon / "writers")
        original = G.tomar_foto
        try:
            def roto(*a, **k):
                raise RuntimeError("boom")
            G.tomar_foto = roto
            assert correr(evento_escritura(archivo), raiz) == (0, "", b"")
            G.tomar_foto = lambda *a, **k: (_ for _ in ()).throw(SystemExit(3))
            assert correr(evento_escritura(archivo), raiz) == (0, "", b"")
        finally:
            G.tomar_foto = original
        assert correr(evento_escritura(archivo, agente="a9", tool_input=None), raiz) == (0, "", b"")


def test_s9_main_como_hook_real_con_edit():
    archivo = BASE / "fuera" / "A.sql"
    archivo.parent.mkdir(exist_ok=True)
    archivo.write_bytes(b"x\n")
    real = Path(G.carpeta_fotos(str(INST), "sreal", "reala1"))
    try:
        r = _hook(evento_escritura(archivo, agente="reala1", sesion="sreal"), "--plazo", str(PLAZO_HOLGADO))
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        assert real.is_dir() and (real / (G.clave_foto(archivo) + ".foto")).read_bytes() == b"x\n", "la foto cae bajo el estado de la instancia"
    finally:
        _borrar(real.parent)


def test_b_una_sesion_nueva_poda_las_viejas_y_deja_la_actual():
    with instancia_temporal() as raiz:
        writers = raiz / convencion.ESTADO_WRITERS
        vieja, reciente = writers / "sesion-vieja", writers / "sesion-reciente"
        for d in (vieja, reciente):
            (d / "a1.fotos").mkdir(parents=True)
            (d / "a1.json").write_text("{}", encoding="utf-8")
        hace = time.time() - (G._verificar_capa().DIAS_PODA + 5) * 86400
        os.utime(vieja, (hace, hace))
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        correr(evento_escritura(archivo, sesion="sesion-nueva"), raiz)
        assert not vieja.exists(), "la sesion vieja se poda"
        assert reciente.is_dir() and (reciente / "a1.json").is_file(), "la reciente queda"
        assert fotos_de(raiz, sesion="sesion-nueva") == [G.clave_foto(archivo) + ".foto"]
        os.utime(writers / "sesion-nueva", (hace, hace))
        correr(evento_escritura(raiz / "B.sql", sesion="sesion-nueva", agente="a2"), raiz)
        assert (writers / "sesion-nueva").is_dir(), "la sesion actual nunca se poda, aunque su mtime sea viejo"


def test_b_la_poda_falla_abierto():
    with instancia_temporal() as raiz:
        vieja = raiz / convencion.ESTADO_WRITERS / "sesion-vieja"
        vieja.mkdir(parents=True)
        hace = time.time() - 4000 * 86400
        os.utime(vieja, (hace, hace))
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        original = G._verificar_capa
        try:
            def roto():
                raise RuntimeError("no carga")
            G._verificar_capa = roto
            r = correr(evento_escritura(archivo, sesion="sesion-nueva"), raiz)
        finally:
            G._verificar_capa = original
        assert r == (0, "", b""), r
        assert vieja.exists(), "sin poda no se borra nada"
        assert fotos_de(raiz, sesion="sesion-nueva") == [G.clave_foto(archivo) + ".foto"]


ESP = BASE / "esp"
REPO_ESP = ESP / "dos palabras" / "repo x"


def _armar_espacios():
    REPO_ESP.mkdir(parents=True)
    git(REPO_ESP, "init", "-q")
    inst = ESP / "inst"
    inst.mkdir()
    config = {"schema_version": 1, "repos": {"r": {}}, "layers": {"sql": {"extensions": [".sql"], "repos": ["r"]}}}
    (inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
    (inst / "workspace.local.json").write_text(json.dumps({"repos": {"r": {"path": str(REPO_ESP)}}}), encoding="utf-8")
    return G.Zonas(config_loader.cargar(inst), ENTORNO) if G else None


ZONAS_ESP = _armar_espacios()


def con_barra(ruta):
    return ruta.replace(" ", "\\ ")


def con_grave(ruta):
    return ruta.replace(" ", "` ")


GIT_CON_BARRA = [
    "git -C a\\ b commit -m x", "git -C a\\ b push", "git -C a\\ b\\ c reset --hard", "git -C a\\\tb commit -m x",
    "git -C a\\\\\\ b commit -m x", "git \\\ncommit -m x", "git -C repo \\\ncommit -m x", "git -C repo \\\r\ncommit -m x",
    "gi\\\nt commit -m x", "cd x && git -C a\\ b stash", "echo $(git -C a\\ b commit -m x)",
    "bash -c 'git -C a\\ b commit -m x'", "sh -c \"git -C a\\\\ b commit -m x\"", "eval git -C a\\\\ b commit -m x",
    "git -c alias.x='!git -C a\\ b commit' x", "find . -exec sh -c 'git -C a\\ b commit' \\;",
    "find . -exec git -c alias.x='!git -C a\\ b commit' x \\;", "git \"com\\\nmit\" -m x", "git -C a\\\rb commit -m x",
    "zsh -c 'git -C a\\ b commit'", "dash -c 'git -C a\\ b commit'", "ksh -c 'git -C a\\ b commit'",
    "echo \"$(git -C a\\ b commit -m x)\"", "echo \"`git -C a\\ b commit -m x`\"",
    "powershell -Command 'git -C a` b commit -m x'",
]
GIT_CON_GRAVE = [
    "git -C a` b commit -m x", "git -C a` b push", "git -C a` b` c reset --hard", "git -C a`\tb commit -m x",
    "git -C repo `\ncommit -m x", "git -C repo `\r\ncommit -m x", "git -C a``` b commit -m x",
    "iex 'git -C a` b commit -m x'", "powershell -Command 'git -C a` b commit -m x'", "pwsh -c 'git -C a` b commit -m x'",
    "echo \"$(git -C a` b commit -m x)\"", "iex \"git -C a`` b commit -m x\"", "iex \"git -C a``` b commit -m x\"",
    "bash -c 'git -C a\\ b commit -m x'",
]


def test_u6d_la_barra_antes_de_un_blanco_no_esquiva_el_git_de_escritura():
    comprobar(tabla(GIT_CON_BARRA, True),
              tabla(["git -C 'a b' commit -m x", "cd a\\ b && git commit -m x"], True),
              tabla(["git -C C:\\x\\ commit -m x", "git -C a\\ b status", "git -C a\\ b log", "git \\\nstatus", "git -C a\\\\ b commit -m x"], False))
    comprobar(tabla(GIT_CON_BARRA, True, herramienta="Bash"))


def test_u6d_el_acento_grave_de_powershell_no_esquiva_el_git_de_escritura():
    comprobar(tabla(GIT_CON_GRAVE, True, herramienta="PowerShell"),
              tabla(["git -C a` b status", "git -C repo `\nlog", "git -C a`` b commit -m x"], False, herramienta="PowerShell"))


def test_u6d_el_escape_de_un_shell_no_vale_en_el_otro():
    comprobar(tabla(["git -C a\\ b commit -m x", "git -C a\\ b\\ c reset --hard", "git \\\ncommit -m x",
                     "Start-Process git -ArgumentList '-C a\\ b commit'", "cmd /c git -C a\\ b commit -m x"], False,
                    herramienta="PowerShell"),
              tabla(["cmd /c \"git -C a\\ b commit -m x\""], False),
              tabla(["git -C C:\\ status", "git --git-dir C:\\ blame f.sql", "git -C " + REPO_CWD + "\\ log",
                     "Copy-Item a.txt C:\\x\\ ; git diff", "Remove-Item C:\\x\\ -WhatIf; git status"], False, REPO_CWD,
                    herramienta="PowerShell"),
              tabla(["git -C a` b commit -m x", "git -C repo `\ncommit -m x"], False),
              tabla(["cp a.txt " + con_barra(fw(REPO_ESP)) + "/f.sql", "echo x > " + con_barra(fw(REPO_ESP)) + "/f.sql",
                     "Remove-Item " + con_barra(fw(REPO_ESP)) + "/f"], False, zonas=ZONAS_ESP, herramienta="PowerShell"),
              tabla(["Copy-Item a.txt " + con_grave(fw(REPO_ESP)) + "/f.sql",
                     "cp a.txt \"" + con_grave(fw(REPO_ESP)) + "/f.sql\""], False, zonas=ZONAS_ESP))


def test_u6d_la_barra_antes_de_un_blanco_no_esquiva_las_zonas():
    r_gb, r_fw, padre = con_barra(gb(REPO_ESP)), con_barra(fw(REPO_ESP)), con_barra(gb(REPO_ESP.parent))
    comprobar(tabla([
        "echo x > " + r_gb + "/f.sql", "echo x > " + r_fw + "/f.sql", "cp a.txt " + r_gb + "/", "cp a.txt " + r_gb + "/f.sql",
        "mv a.txt " + r_gb + "/", "rm " + r_gb + "/f", "rm -rf " + padre, "sed -i s/a/b/ " + r_gb + "/f.sql",
        "tee " + r_gb + "/f.sql < a", "cd " + r_gb + " && echo x > f.sql", "find " + r_gb + " -name x -delete",
    ], True, zonas=ZONAS_ESP), tabla([
        "echo x > '" + fw(REPO_ESP) + "/f.sql'", "echo x > \"" + fw(REPO_ESP) + "/f.sql\"",
    ], True, zonas=ZONAS_ESP), tabla([
        "cd dos\\ palabras/repo\\ x && echo x > f.sql",
    ], True, fw(ESP), ZONAS_ESP), tabla([
        "eval 'cd " + r_gb + "'; echo x > f.sql", "eval cd " + gb(REPO_ESP).replace(" ", "\\\\\\ ") + "; echo x > f.sql",
    ], True, zonas=ZONAS_ESP), tabla([
        "cat " + r_gb + "/f.sql", "ls " + r_gb, "git -C " + r_gb + " status", "cd " + r_gb + " && git log",
        "grep -r x " + r_gb, "cp " + r_gb + "/f.sql " + SCRATCH_FW,
    ], False, zonas=ZONAS_ESP), tabla([
        "echo x > \\\n" + SQL, "cp a.txt \\\n" + SQL, "rm \\\n" + fw(DB) + "/x",
    ], True))


def test_u6d_el_acento_grave_de_powershell_no_esquiva_las_zonas():
    r_ps, r_psw = con_grave(fw(REPO_ESP)), con_grave(bw(REPO_ESP))
    comprobar(tabla([
        "Set-Content " + r_psw + "\\f.sql x", "Remove-Item " + r_ps + "/f", "Copy-Item a.txt " + r_ps + "/f.sql",
        "echo x > " + r_ps + "/f.sql", "Remove-Item -Recurse " + con_grave(bw(REPO_ESP.parent)), "cd " + r_psw + "; Set-Content f.sql x",
        "iex 'cd " + r_psw + "'; Set-Content f.sql x", "[IO.File]::WriteAllText(\"" + r_psw + "\\f.sql\", 'x')",
        "Set-Content \"" + r_psw + "\\f.sql\" x", "Remove-Item -Recurse \"" + con_grave(bw(REPO_ESP.parent)) + "\"",
    ], True, zonas=ZONAS_ESP, herramienta="PowerShell"), tabla([
        "Get-Content " + r_psw + "\\f.sql", "cd " + r_psw + "; git status", "Get-Content \"" + r_psw + "\\f.sql\"",
    ], False, zonas=ZONAS_ESP, herramienta="PowerShell"), tabla([
        "Set-Content `\n" + bw(SQL) + " x", "Remove-Item `\n" + bw(DB) + "\\x",
    ], True, herramienta="PowerShell"))


def test_u6d_la_lectura_no_crece_con_el_anidamiento():
    original, llamadas = G._vigente, []

    def lecturas(comando):
        del llamadas[:]
        assert G.analizar(comando, None, ZONAS) == "git commit", "el git de escritura del final bloquea: %s" % comando
        return len(llamadas)

    escapes = " ".join("a\\ %d \\\"%d" % (k, k) for k in range(50))
    anidado = "echo " + "$(echo " * 7 + escapes + ")" * 7 + " \"$(cat <<'EOF'\ndon't\nEOF\ngit commit -m x)\""
    G._vigente = lambda: llamadas.append(1)
    try:
        con_escapes, sin_escapes = lecturas(anidado), lecturas(anidado.replace("\\ ", "_").replace("\\\"", "_"))
        un_nivel = lecturas("echo " + escapes + " \"$(cat <<'EOF'\ndon't\nEOF\ngit commit -m x)\"")
    finally:
        G._vigente = original
    assert con_escapes <= 2 * sin_escapes and con_escapes <= 2 * un_nivel, (con_escapes, sin_escapes, un_nivel)


def test_u6d_destinos_lee_segun_la_herramienta():
    fallos = []
    unida = (fw(REPO_ESP) + "/f.sql").lower()
    barra = "cp a.txt " + con_barra(fw(REPO_ESP)) + "/f.sql"
    grave = "Copy-Item a.txt " + con_grave(fw(REPO_ESP)) + "/f.sql"
    en_bash, en_ps = G.destinos(barra), G.destinos(barra, herramienta="PowerShell")
    esperar(fallos, any(x.lower() == unida for x in en_bash), "Bash une la barra: %r" % en_bash)
    esperar(fallos, en_ps and not any("repo x" in x for x in en_ps), "PowerShell no une la barra: %r" % en_ps)
    esperar(fallos, G.destinos(barra, herramienta="Bash") == en_bash, "sin herramienta es Bash")
    en_ps = G.destinos(grave, herramienta="PowerShell")
    esperar(fallos, any(x.lower() == unida for x in en_ps), "PowerShell une el acento grave: %r" % en_ps)
    esperar(fallos, not any("repo x" in x for x in G.destinos(grave)), "Bash no une el acento grave")
    comprobar(fallos)


def test_u6d_el_hook_lee_el_escape_segun_tool_name():
    fallos = []
    barra, grave = "git -C a\\ b commit -m x", "git -C a` b commit -m x"
    for comando, herramienta, bloquea in ((barra, "Bash", True), (barra, "PowerShell", False), (grave, "PowerShell", True),
                                          (grave, "Bash", False)):
        c, o, e = correr(evento_bash(comando, tool_name=herramienta))
        esperado = "bloquea" if bloquea else "calla"
        esperar(fallos, (c == 2) if bloquea else (c, o, e) == (0, "", b""), "%s en %s %s: %r" % (comando, herramienta, esperado, (c, e)))
    comprobar(fallos)


GIT_COMILLA_BARRA = [
    "echo \"x\\\\\" ; git commit -m y", "echo \"x\\\\\" && git push", "echo \"x\\\\\\\\\" ; git commit -m y",
    "echo \\\" ; git commit -m y", "echo it\\'s ; git commit -m y", "echo \\' ; git push",
    "bash -c 'echo \"x\\\\\" ; git commit -m y'", "eval 'echo \\\" ; git commit -m y'",
    "echo $(echo it\\'s ; git commit -m y)", "sh -c \"echo \\\\\\\" ; git commit -m y\"",
    "powershell -Command 'Write-Output \"C:\\dir\\\" ; git commit -m y'",
    "zsh -c 'echo \\\" ; git commit -m y'", "dash -c 'echo \\\" ; git commit -m y'",
    "find . -exec sh -c 'echo \\\" ; git commit -m y' \\;", "echo a | xargs sh -c 'echo \\\" ; git commit -m y'",
    "echo \"a\\\"b\\\\\" ; git commit -m y",
]
GIT_COMILLA_GRAVE = [
    "Write-Output \"C:\\dir\\\" ; git commit -m y", "Write-Output \"C:\\dir\\\" ; git push",
    "Write-Output \"x`\"\" ; git commit -m y", "Write-Output it`'s ; git commit -m y", "Write-Output `\" ; git commit -m y",
    "Write-Output \"a`\"b\" \"C:\\x\\\" ; git commit -m y", "iex 'Write-Output \"C:\\dir\\\" ; git commit -m y'",
    "bash -c 'echo \\\" ; git commit -m y'", "pwsh -c 'Write-Output \"C:\\dir\\\" ; git commit -m y'",
    "Invoke-Expression 'Write-Output \"C:\\dir\\\" ; git commit -m y'", "cmd /c \"echo C:\\dir\\\" & git commit -m y\"",
]


def test_u6e_la_barra_antes_de_una_comilla_no_esquiva_el_git_ni_las_zonas():
    comprobar(tabla(GIT_COMILLA_BARRA, True), tabla(GIT_COMILLA_BARRA, True, herramienta="Bash"), tabla([
        "echo \"x\\\\\" > " + SQL, "echo \\\" > " + SQL, "echo it\\'s ; cp a.txt " + SQL, "echo \"x\\\\\" ; rm " + SQL,
        "echo \\\" ; cd " + fw(DB) + " && echo x > f.sql",
    ], True), tabla([
        "echo \"x\\\\\" ; git status", "echo \\\" ; git log", "echo \"it's \\\"git commit\\\"\"", "echo \\\"git commit\\\"",
        "echo \"x\\\\\\\"\" ; git status", "echo \"x\\\\\" > " + SCRATCH_FW, "echo 'a\\' ; git status",
    ], False))


def test_u6e_la_comilla_escapada_de_powershell_no_esquiva_el_git_ni_las_zonas():
    comprobar(tabla(GIT_COMILLA_GRAVE, True, herramienta="PowerShell"), tabla([
        "Copy-Item a.txt \"" + REPO_CWD + "\\\"", "Write-Output \"C:\\dir\\\" ; Set-Content " + bw(SQL) + " x",
        "Write-Output \"x`\"\" ; Set-Content \"" + bw(SQL) + "\" x", "Write-Output it`'s ; Remove-Item " + bw(SQL),
    ], True, herramienta="PowerShell"), tabla([
        "Write-Output \"C:\\dir\\\" ; git status", "Write-Output \"x`\"\" ; git log", "Write-Output \"a `\"git commit`\" b\"",
        "Get-Content \"" + REPO_CWD + "\\\"", "Copy-Item " + bw(SQL) + " \"" + bw(TMPD) + "\\\"",
    ], False, herramienta="PowerShell"))


def test_u6e_una_comilla_que_no_cierra_en_ese_shell_frena():
    comprobar(tabla(["Write-Output \"C:\\dir\\\" ; git commit -m y", "Write-Output \"x`\"\" ; git commit -m y"], True),
              tabla(["echo \\\" ; git commit -m y", "echo it\\'s ; git commit -m y"], True, herramienta="PowerShell"))


def test_u6e_el_acento_grave_entre_comillas_simples_queda_literal():
    r_psw = con_grave(bw(REPO_ESP))
    comprobar(tabla([
        "[IO.File]::WriteAllText('" + r_psw + "\\f.sql', 'x')", "[IO.File]::AppendAllText('" + r_psw + "\\f.sql', 'x')",
        "$p = '" + r_psw + "\\f.sql'; [IO.File]::WriteAllText($p, 'x')",
        "Write-Output \"it`\"s'\"; [IO.File]::WriteAllText('" + r_psw + "\\f.sql', 'x')",
    ], False, zonas=ZONAS_ESP, herramienta="PowerShell"), tabla([
        "[IO.File]::WriteAllText('" + bw(REPO_ESP) + "\\f.sql', 'x')",
        "Write-Output 'a` b'; [IO.File]::WriteAllText(\"" + r_psw + "\\f.sql\", 'x')",
        "Write-Output it`'s; [IO.File]::WriteAllText(\"" + r_psw + "\\f.sql\", 'x')",
        "Write-Output 'say \"hi'; [IO.File]::WriteAllText(\"" + r_psw + "\\f.sql\", 'x')",
        "Write-Output \"a`\"b\"; [IO.File]::WriteAllText(\"" + r_psw + "\\f.sql\", 'x')",
        "$p = \"" + r_psw + "\\f.sql\"; [IO.File]::WriteAllText($p, 'x')",
        "$p = `\n'" + bw(REPO_ESP) + "\\f.sql'; [IO.File]::WriteAllText($p, 'x')",
    ], True, zonas=ZONAS_ESP, herramienta="PowerShell"))


def test_u6e_destinos_ve_lo_que_sigue_a_una_comilla_escapada():
    fallos = []
    sql = SQL.lower()
    barra = "cp a.txt " + SCRATCH_FW + " ; echo \\\" > " + SQL
    en_bash = G.destinos(barra)
    esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in en_bash), "Bash lee la comilla escapada: %r" % en_bash)
    esperar(fallos, en_bash[:1] == [SCRATCH_FW], "en el orden del comando: %r" % en_bash)
    grave = "Write-Output \"C:\\dir\\\" ; Set-Content " + bw(SQL) + " x"
    en_ps = G.destinos(grave, herramienta="PowerShell")
    esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in en_ps), "PowerShell cierra la comilla: %r" % en_ps)
    comprobar(fallos)


GIT_TRAS_HEREDOC = [
    "cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y", "cat > n.txt <<EOF\ndon't\nEOF\ngit push",
    "cat > n.txt <<\"EOF\"\ndon't\nEOF\ngit commit -m y", "cat > n.txt <<\\EOF\ndon't\nEOF\ngit commit -m y",
    "cat > n.txt <<-EOF\n\tdon't\n\tEOF\ngit commit -m y", "cat>n.txt<<EOF\ndon't\nEOF\ngit commit -m y",
    "cat <<A <<'B'\na'\nA\nb\nB\ngit commit -m y", "cat <<'EOF'\r\ndon't\r\nEOF\r\ngit commit -m y",
    "x=$(cat <<'EOF'\ndon't\nEOF\n)\ngit commit -m y", "cat <<'EOF' > f.txt\ndon't\nEOF\ngit -C . commit -m y",
    "cat > n.txt <<EOF\ndon't $(git commit -m y)\nEOF", "cat > n.txt <<EOF\ndon't `git push`\nEOF",
    "bash -c \"cat <<'EOF'\ndon't\nEOF\ngit commit -m y\"", "echo $((1<<2))\ncat<<EOF\ndon't\nEOF\ngit commit -m y",
    "cat > n.txt <<'EOF'\ndon't\nEOF\necho $((1<<2))\ngit push", "cat > n.txt <<'EOF'\ndon't\nEOF\n((x <<= 1))\ngit push",
    "grep -E '((a)|b)' <<'EOF'\ndon't\nEOF\ngit commit -m y", "echo \"((\" ; cat <<'EOF'\ndon't\nEOF\ngit push",
    "echo $[1<<2]\ncat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y",
    "cat > n.txt <<'EOF'\ndon't\nEOF\n(( (x) << 2 ))\ngit push", "cat > n.txt <<'EOF'\ndon't\nEOF\necho $[ a[1] << 2 ]\ngit push",
    "echo \\$[\ncat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y", "echo $$[\ncat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y",
    "echo ${x:-((}\ncat > n.txt <<'EOF'\ndon't\nEOF\ngit push", "n=\"$(grep -c \"((\" f.c)\"\ncat > n.txt <<'EOF'\ndon't\nEOF\ngit push",
    "echo \\$[ ; cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y", "echo $$[ ; cat > n.txt <<'EOF'\ndon't\nEOF\ngit push",
    "echo $((1<<2)); cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y", "echo $[1<<2]; cat > n.txt <<'EOF'\ndon't\nEOF\ngit push",
    "n=\"$(grep -c \"((\" f.c)\"; [ \"$n\" -gt 0 ] && echo $((n+1)); cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y",
    "echo ${x:-((} ; echo $((1)) ; cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y",
    "n=\"$(grep -c \"((\" f.c)\" \\\n  && cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y",
    "echo ${x:-((} \\\n  && cat > n.txt <<'EOF'\ndon't\nEOF\ngit push", "n=\"$(grep \"((\" f)\" \"a\nb\" && cat > n.txt <<'EOF'\ndon't\nEOF\ngit push",
]
GIT_TRAS_HERE_STRING = [
    "$m = @'\nit's\n'@\ngit commit -m y", "$m = @'\nit's\n'@; git push", "$m = @'  \nit's\n'@\ngit commit -m y",
    "$m = @'\r\nit's\r\n'@\r\ngit commit -m y", "$m = @'\nit's\n'@\niex 'git commit -m y'",
    "$m = @\"\nit's\n\"@\n$n = @'\nit's\n'@\ngit commit -m y", "$m = @'\nit's\n'@\n$n = @\"\n$(git commit -m y)\n\"@",
]


def test_u6g_el_heredoc_no_esquiva_el_git_ni_las_zonas():
    escapada = fw(REPO_ESP).replace(" ", "\\ ") + "/f.sql"
    comprobar(tabla(GIT_TRAS_HEREDOC, True), tabla(GIT_TRAS_HEREDOC, True, herramienta="Bash"), tabla([
        "cat > n.txt <<'EOF'\ndon't\nEOF\necho x > " + SQL, "cat > n.txt <<'EOF'\ndon't\nEOF\ncp a.txt " + SQL,
        "cat > n.txt <<'EOF'\ndon't\nEOF\nrm " + SQL, "cat > n.txt <<'EOF'\ndon't\nEOF\ncd " + fw(DB) + " && echo x > f.sql",
        "cat >" + TALLER + "<<'EOF'\nx\nEOF",
        "cd " + fw(DB) + "\ncat <<'X'\ndon't\nX\nbash <<'EOF'\necho x > f.sql\nEOF\ncd " + fw(TMPD),
        "cd " + fw(DB) + "\ncat <<'X'\ndon't\nX\ncat <<'EOF' | bash\necho x > f.sql\nEOF\ncd " + fw(TMPD),
        "cd " + fw(DB) + "\ncat <<'X'\ndon't\nX\nbash <<'EOF'\ncd " + fw(TMPD) + "\nEOF\necho x > f.sql",
    ], True), tabla([
        "echo it\\'s ; cat > n.txt <<'EOF'\ndon't\nEOF\necho z > " + escapada,
    ], True, zonas=ZONAS_ESP), tabla([
        "cat > n.txt <<'EOF'\ndon't\nEOF\ngit status", "cat > n.txt <<'EOF'\ndon't\nEOF\necho x > " + SCRATCH_FW,
        "echo $((1<<2))\ngit status", "cat <<< \"it's\"\ngit log", "cat > n.txt <<'EOF'\ndon't $(echo hi)\nEOF\ngit status",
    ], False))


def test_u6g_el_here_string_no_esquiva_el_git_ni_las_zonas():
    comprobar(tabla(GIT_TRAS_HERE_STRING, True, herramienta="PowerShell"), tabla([
        "$m = @'\nit's\n'@\nSet-Content " + bw(SQL) + " x", "$m = @'\nit's\n'@\nRemove-Item " + bw(SQL),
    ], True, herramienta="PowerShell"), tabla([
        "$m = @'\nit's\n'@\nWrite-Output $m", "$m = @'\nit's\n'@\ngit status",
        "$m = @'\nit's\n'@\nCopy-Item a.txt " + bw(TMPD),
    ], False, herramienta="PowerShell"))


def test_u6g_lo_que_un_shell_recibe_por_heredoc_sigue_siendo_codigo():
    comprobar(tabla([
        "bash <<'EOF'\ngit commit -m y\nEOF", "cat <<'EOF' | bash\ngit commit -m y\nEOF",
        "sh <<'EOF'\necho \"don't\"\ngit commit -m y\nEOF", "cat <<EOF\n$(git commit -m y)\nEOF", "cat <<EOF\n`git commit -m y`\nEOF",
        "python - <<'EOF'\nimport subprocess\nsubprocess.run(['git', 'commit', '-m', 'y'])\nEOF",
        "cat > a <<'EOF'\ndon't\nEOF\nbash <<'EOF'\ngit commit -m y\nEOF",
        "cat > a <<'EOF'\ndon't\nEOF\ncat <<'EOF' | bash\ngit commit -m y\nEOF",
        "cat > a <<'EOF'\ndon't\nEOF\nbash<<'EOF'\ngit commit -m y\nEOF",
    ], True), tabla([
        "iex @'\ngit commit -m y\n'@", "Write-Output @\"\n$(git commit -m y)\n\"@",
        "$m = @\"\nit's\n\"@\ngit commit -m y", "$m = @'\nit's\n'@\niex @'\ngit push\n'@",
    ], True, herramienta="PowerShell"))


def test_u6g_cada_cuerpo_que_recibe_un_shell_es_un_nivel_aparte():
    comprobar(tabla([
        "bash <<'EOF'\nsay \"hi\nEOF\ngit commit -m y", "cat <<'EOF' | bash\necho 'hi\nEOF\ngit push",
        "cat <<A; bash <<'B'\ndon't\nA\ngit commit -m y\nB",
        "bash <<a\ndon't\na\n" + "bash <<a\nx\na\n" * 49 + "bash <<'EOF'\ngit commit -m y\nEOF",
        "echo $(true)\n" * 49 + "bash <<'a'\nx\na\ncat > n.txt <<'EOF'\ndon't\nEOF\necho \"$(git commit -m y)\"",
        "bash <<a\nx\na\n" * 50 + "cat > n.txt <<'EOF'\ndon't\nEOF\necho \"$(git commit -m y)\"",
        "".join("bash <<'L%d'\n" % k for k in range(1, 8)) + "cat <<'Z'\ndon't\nZ\ngit commit -m y\n"
        + "".join("L%d\n" % k for k in range(7, 0, -1)),
        "cat <<A | cat; cat <<'B' | bash\ndon't\nA\ngit commit -m y\nB", "cat <<'A' | bash; cat <<'B' | bash\necho it's\nA\ngit commit -m y\nB",
    ], True), tabla(["cat <<'A' | bash; cat <<'B'\necho it's\nA\ngit commit -m y\nB"], False))


def test_u6g_el_cuerpo_literal_no_se_expande():
    comprobar(tabla([
        "cat > n.txt <<'EOF'\ndon't $(git commit -m y)\nEOF\ngit status", "cat > n.txt <<\\EOF\ndon't `git push`\nEOF",
    ], False), tabla(["$m = @'\n$(git commit -m y) it's\n'@\ngit status"], False, herramienta="PowerShell"))


def test_u6g_el_motivo_es_el_git_que_corre_y_no_el_del_texto():
    motivo = G.analizar("cat <<'EOF'\ngit push\nEOF\ngit commit -m y", None, ZONAS)
    assert motivo == "git commit", motivo


def test_u6g_muchos_heredocs_en_una_linea_cuestan_lineal():
    fallos = []
    for comando in ("cat <<a | " * 4000 + "cat\ngit status", "cat " + "<<a " * 40000 + "\ngit status",
                    "x=1 " * 8000 + "<<a " * 8000 + "\ngit status", "sudo " * 4000 + "<<a " * 4000 + "\ngit status"):
        inicio = time.process_time()
        G.analizar(comando, None, ZONAS)
        segundos = time.process_time() - inicio
        esperar(fallos, segundos < 2, "%d << en una linea tardan %.1f s" % (comando.count("<<"), segundos))
    comprobar(fallos)


def test_u6g_la_lectura_consulta_el_plazo():
    previo, G._LIMITE = G._LIMITE, time.monotonic() - 1
    vencio = False
    try:
        G.analizar("cat <<'EOF'\nx\nEOF\n", None, ZONAS)
    except G._SinTiempo:
        vencio = True
    finally:
        G._LIMITE = previo
    assert vencio, "la lectura tiene que cortar cuando vence el plazo"


def test_u6g_un_heredoc_o_un_here_string_en_el_otro_shell_deja_una_comilla_sin_cerrar_y_frena():
    comprobar(tabla(["$m = @'\nit's\n'@\ngit commit -m y"], True),
              tabla(["cat > n.txt <<'EOF'\ndon't\nEOF\ngit commit -m y"], True, herramienta="PowerShell"))


def test_u6g_destinos_ve_lo_que_sigue_al_cuerpo():
    fallos = []
    sql = SQL.lower()
    heredoc = "cp a.txt " + SCRATCH_FW + " ; cat > n.txt <<'EOF'\ndon't\nEOF\necho x > " + SQL
    en_bash = G.destinos(heredoc)
    esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in en_bash), "Bash ve lo que sigue al heredoc: %r" % en_bash)
    esperar(fallos, en_bash[:1] == [SCRATCH_FW], "en el orden del comando: %r" % en_bash)
    pegado = G.destinos("cat >" + SQL + "<<'EOF'\nx\nEOF")
    esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in pegado), "el << pegado no entra en la ruta: %r" % pegado)
    here_string = "$m = @'\nit's\n'@\nSet-Content " + bw(SQL) + " x"
    en_ps = G.destinos(here_string, herramienta="PowerShell")
    esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in en_ps), "PowerShell ve lo que sigue al here-string: %r" % en_ps)
    comprobar(fallos)


GIT_TRAS_ENVOLTORIO = [
    "timeout 60 git commit -m y", "timeout 5s git push", "timeout -s KILL 60 git commit -m y", "timeout -k 5 1m git push",
    "timeout --signal=KILL 5 git push", "timeout --signal KILL 5 git push", "timeout --kill-after 5 1m git push", "timeout -v 5 git push", "timeout -- 5 git push",
    "timeout 60 bash -c 'git commit -m y'", "env -C . git commit -m y", "env -u X git push", "env --unset X git push",
    "env --chdir=. git push", "env -iu X git push", "env -uX git push", "env -i -u X A=1 git push", "env -S git commit -m y",
    "sudo -u root git commit -m y", "sudo -g g git push", "sudo -D . git push", "sudo --user root git push",
    "sudo -nu root git push", "sudo -u root -- git push", "sudo -E -u root A=1 git push", "sudo timeout 5 env -u X git push",
    "nice -n 5 git commit -m y", "echo $(timeout 5 git push)", "find . -exec timeout 5 git commit -m y \\;",
    "env --chdir . git push",
] + ["sudo -%s v git push" % letra for letra in "aCcDgpRrTtUu"] + ["sudo %s v git push" % opcion for opcion in (
    "--auth-type", "--close-from", "--login-class", "--chdir", "--group", "--prompt", "--chroot", "--role", "--type",
    "--command-timeout", "--other-user", "--user")]
GIT_EN_BLOQUE = [
    "1 | % { git commit -m y }", "1 | ForEach-Object { git commit -m y }", "1 | ForEach-Object -Process { git push }",
    "1 | foreach { git push }", "1 | Where-Object { git commit -m y }", "1 | ? { git push }", "1 | where { git push }",
    ". { git commit -m y }", "Invoke-Command { git commit -m y }", "Invoke-Command -ScriptBlock { git push }",
    "icm { git push }", "Start-Job { git commit -m y }", "Start-Job -ScriptBlock { git push }", "sajb { git push }",
    "Measure-Command { git commit -m y }", "1 | % { $x = 1; git push }", "1 | % { timeout 5 git push }",
]
CUERPO_A_ENVOLTORIO = "cat > a <<'EOF'\ndon't\nEOF\n"


def test_u6f_el_envoltorio_con_opciones_no_esquiva_el_git_ni_las_zonas():
    comprobar(tabla(GIT_TRAS_ENVOLTORIO, True), tabla(GIT_TRAS_ENVOLTORIO, True, herramienta="Bash"), tabla([
        "timeout 5 cp a.txt " + SQL, "sudo -u u cp a.txt " + SQL, "env -C . rm " + SQL, "timeout -s KILL 5 sed -i s/a/b/ " + SQL,
        "sudo -u u bash -c 'echo x > " + SQL + "'",
    ], True), tabla([
        "timeout 5 cd " + fw(TMPD) + "; echo x > f.sql", "sudo -u u cd " + fw(TMPD) + " ; echo x > f.sql",
        "env -C . cd " + fw(TMPD) + "\necho x > f.sql", "sudo cd " + fw(TMPD) + "; echo x > f.sql",
    ], True, cwd=fw(DB)), tabla([
        "timeout 60 git status", "sudo -u root git log", "env -u X git diff", "timeout -k 5 1m git status",
        "timeout 5 cp a.txt " + SCRATCH_FW, "env -C . cat " + SQL, "timeout 5", "sudo -u root", ". ./venv/bin/activate",
    ], False))


def test_u6f_el_bloque_de_powershell_no_esquiva_el_git_ni_las_zonas():
    comprobar(tabla(GIT_EN_BLOQUE, True, herramienta="PowerShell"), tabla([
        "1 | % { Set-Content " + bw(SQL) + " x }", "Get-ChildItem *.sql | ForEach-Object { Set-Content '" + bw(SQL) + "' x }",
        "Invoke-Command { Remove-Item " + bw(SQL) + " }", "Start-Job -ScriptBlock { Copy-Item a.txt " + bw(SQL) + " }",
        "& { Copy-Item a.txt " + bw(SQL) + " }", "Start-Job { Copy-Item a.txt " + bw(SQL) + " } -Name x",
        "if ($x) { Copy-Item a.txt " + bw(SQL) + " }", "Set-Content -Value @{ a = 1 } -Path " + bw(SQL),
        "Out-File -InputObject @{ Name = 'x' } -FilePath " + bw(SQL), "Set-Content -Value { x } -Path " + bw(SQL),
        "if ($ok) { Set-Content -Value @{ a = 1 } -Path " + bw(SQL) + " }",
        "Start-Job { Set-Content -Value @{ a = 1 } -Path " + bw(SQL) + " } -Name x", "& { Copy-Item 'a}' " + bw(SQL) + " }",
    ], True, herramienta="PowerShell"), tabla([
        "rm } " + SQL, "powershell -Command \"Set-Content -Value @{ a = 1 } -Path " + SQL + "\"",
    ], True, herramienta="Bash"), tabla([
        "Start-Job { cd " + bw(TMPD) + " }; Set-Content f.sql x", "sajb { cd " + bw(TMPD) + " }; Set-Content f.sql x",
        "Get-ChildItem -Directory | ForEach-Object { Push-Location $_.FullName; git status; Pop-Location }; Set-Content f.sql x",
    ], True, cwd=fw(DB), herramienta="PowerShell"), tabla([
        "1 | % { git status }", "Get-ChildItem | Where-Object { $_.Name -eq 'git' }", "Get-ChildItem | ForEach-Object Name",
        "1 | % { Write-Output 'git commit -m y' }", "1 | % { Set-Content " + bw(SCRATCH) + " x }", "Measure-Command { git log }",
        "1 | % Remove-Item " + bw(SQL),
    ], False, herramienta="PowerShell"), tabla([
        "1 | % { cd " + bw(TMPD) + " }; Set-Content f.sql x", "Invoke-Command { cd " + bw(TMPD) + " }; Set-Content f.sql x",
    ], False, cwd=fw(DB), herramienta="PowerShell"))


def test_u6f_muchos_heredocs_en_lineas_distintas_cuestan_lineal():
    inicio = time.process_time()
    G.analizar("cat <<a | cat\na\n" * 5000 + "git status", None, ZONAS)
    segundos = time.process_time() - inicio
    assert segundos < 2, "5000 heredocs en lineas distintas tardan %.1f s" % segundos


def test_u6f_el_shell_detras_de_un_envoltorio_recibe_el_cuerpo():
    comprobar(tabla([CUERPO_A_ENVOLTORIO + c for c in (
        "cat <<'EOF' | sudo bash\ngit commit -m y\nEOF", "cat <<'EOF' | env sh\ngit push\nEOF",
        "cat <<'EOF' | timeout 5 bash\ngit commit -m y\nEOF", "cat <<'EOF' | sudo -u u bash\ngit push\nEOF",
        "timeout 5 bash <<'EOF'\ngit commit -m y\nEOF", "sudo -u u bash <<'EOF'\ngit push\nEOF",
        "env -u X sh <<'EOF'\ngit push\nEOF", "cat <<'EOF' | \"bash\"\ngit commit -m y\nEOF",
        "cat <<'EOF' | tee log | bash\ngit push\nEOF", "cat <<'EOF' |\\\nbash\ngit commit -m y\nEOF",
        "cat <<'EOF' | (bash)\ngit push\nEOF", "cat <<'EOF' |& bash\ngit push\nEOF",
        "{ cat <<'EOF'; } | bash\ngit commit -m y\nEOF", "(cat <<'EOF'; echo x) | bash\ngit commit -m y\nEOF",
        "for i in 1; do cat <<'EOF'; done | bash\ngit commit -m y\nEOF", "if true; then cat <<'EOF'; fi | bash\ngit push\nEOF",
        "git commit -m y\n>&<<'X'\nx\nX", "cat <<'EOF' | tee log | sudo bash\ngit push\nEOF",
        "cat <<'A' | sudo bash; cat <<'B'\ngit commit -m y\nA\nx\nB",
    )], True), tabla([CUERPO_A_ENVOLTORIO + c for c in (
        "cat <<'EOF' || sudo bash\ngit commit -m y\nEOF", "cat <<'EOF'; echo hi | sudo bash\ngit push\nEOF",
        "cat <<'EOF' # | sudo bash\ngit push\nEOF", "cat <<'EOF' && echo \"| sudo bash\"\ngit push\nEOF",
        "cat <<'EOF' | sudo tee f\ngit push\nEOF",
    )], False))


def test_u6f_destinos_ve_detras_del_envoltorio_y_dentro_del_bloque():
    fallos = []
    sql = SQL.lower()
    for comando, herramienta in (("sudo -u u cp a.txt " + SQL, None), ("timeout 5 cp a.txt " + SQL, None),
                                 ("1 | % { Set-Content " + bw(SQL) + " x }", "PowerShell")):
        vistos = G.destinos(comando, herramienta=herramienta)
        esperar(fallos, any(x.replace("\\", "/").lower() == sql for x in vistos), "%s: %r" % (comando, vistos))
    comprobar(fallos)


@contextlib.contextmanager
def plataforma(nombre):
    from odd_ws.hosts import codex
    previo = codex.SISTEMA
    codex.SISTEMA = nombre
    try:
        yield
    finally:
        codex.SISTEMA = previo


def parche_codex(*lineas):
    return "\n".join(("*** Begin Patch",) + lineas + ("*** End Patch",)) + "\n"


def evento_parche(texto, cwd, sesion="s1", agente="a1", **extra):
    e = {"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "session_id": sesion, "agent_id": agente,
         "agent_type": "writer-sql", "cwd": str(cwd), "tool_input": {"command": texto}}
    e.update(extra)
    return e


def test_codex_un_parche_toma_la_foto_de_cada_archivo_y_nunca_bloquea():
    with instancia_temporal() as raiz:
        viejo, borrado, movido, nuevo = raiz / "A.sql", raiz / "sub" / "B.sql", raiz / "C.sql", raiz / "N.sql"
        borrado.parent.mkdir()
        viejo.write_bytes(b"original\n")
        borrado.write_bytes(b"se va\n")
        texto = parche_codex("*** Update File: A.sql", "@@", "-original", "+cambiado", "*** Move to: C.sql",
                             "*** Delete File: sub/B.sql", "*** Add File: %s" % nuevo, "+nuevo")
        assert correr(evento_parche(texto, raiz, sesion="s0"), raiz, host="otro")[0] == 2
        assert not (raiz / ".claude").exists(), "con un host desconocido no hay foto"
        assert correr(evento_parche(texto, raiz, sesion="s2"), raiz) == (0, "", b"")
        assert not (raiz / ".claude").exists(), "sin --host es Claude Code, y apply_patch no es suyo"
        assert correr(evento_parche(texto, raiz), raiz, host="codex") == (0, "", b"")
        esperado = [G.clave_foto(viejo) + ".foto", G.clave_foto(movido) + ".nuevo", G.clave_foto(borrado) + ".foto",
                    G.clave_foto(nuevo) + ".nuevo"]
        assert fotos_de(raiz) == sorted(esperado + [convencion.BITACORA]), fotos_de(raiz)
        carpeta = Path(G.carpeta_fotos(str(raiz), "s1", "a1"))
        assert (carpeta / esperado[0]).read_bytes() == b"original\n"
        assert (carpeta / esperado[2]).read_bytes() == b"se va\n", "el archivo que se borra queda en su foto"
        assert (carpeta / esperado[1]).read_text(encoding="utf-8") == os.path.abspath(str(movido))


def negado_en_codex(salida):
    codigo, texto, error = salida
    if isinstance(texto, bytes):
        texto = texto.decode("ascii")
    if (codigo, error) != (0, b"") or not texto:
        return None
    try:
        decision = json.loads(texto)
    except ValueError:
        return None
    decision = decision.get("hookSpecificOutput") if isinstance(decision, dict) else None
    if not isinstance(decision, dict) or (decision.get("hookEventName"), decision.get("permissionDecision")) != ("PreToolUse", "deny"):
        return None
    return decision.get("permissionDecisionReason")


def test_codex_bash_lee_el_escape_segun_la_plataforma():
    fallos = []
    barra, grave = "git -C a\\ b commit -m x", "git -C a` b commit -m x"
    for comando, sistema, bloquea in ((barra, "posix", True), (barra, "nt", False), (grave, "nt", True), (grave, "posix", False)):
        with plataforma(sistema):
            c, o, e = correr(evento_bash(comando), host="codex")
        esperado = "bloquea" if bloquea else "calla"
        cumple = "git commit" in (negado_en_codex((c, o, e)) or "") if bloquea else (c, o, e) == (0, "", b"")
        esperar(fallos, cumple, "%s en %s %s: %r" % (comando, sistema, esperado, (c, o, e)))
    comprobar(fallos)


def test_un_host_desconocido_bloquea_en_pre():
    fallos = []
    for host in ("otro", "", None, "claude_code"):
        c, o, e = correr(evento_bash("git status"), host=host)
        esperar(fallos, c == 2 and o == "" and e.startswith(b"odd-ws: host desconocido"), "%r: %r" % (host, (c, o, e)))
    r = _hook(evento_bash("git status"), "--plazo", str(PLAZO_HOLGADO), "--host", "otro")
    esperar(fallos, r.returncode == 2 and r.stderr.startswith(b"odd-ws: host desconocido"), "como proceso: %r" % r)
    r = _hook(evento_bash("git status"), "--host")
    esperar(fallos, r.returncode == 2 and b"sin valor" in r.stderr, "--host sin valor: %r" % r)
    sin = {k: v for k, v in evento_bash("git commit -m x").items() if k != "agent_type"}
    r = _hook(sin, "--host", "otro")
    esperar(fallos, (r.returncode, r.stdout, r.stderr) == (0, b"", b""), "sin writer el prefiltro sale antes: %r" % r)
    r = _hook(evento_bash("git -C d commit -m x"), "--plazo", str(PLAZO_HOLGADO), "--host", "codex")
    esperar(fallos, "git commit" in (negado_en_codex((r.returncode, r.stdout, r.stderr)) or ""), "con codex bloquea: %r" % r)
    comprobar(fallos)


def bitacora_de(raiz, sesion="s1", agente="a1"):
    from odd_ws import comun
    return comun.leer_bitacora(G.carpeta_fotos(str(raiz), sesion, agente))


def shell_de_codex(comando, cwd, sesion="s1", agente="a1", **extra):
    return evento_bash(comando, session_id=sesion, agent_id=agente, cwd=str(cwd), **extra)


def test_codex_la_bitacora_anota_cada_ruta_del_parche_y_lo_que_el_guard_deja_pasar():
    with instancia_temporal() as raiz, plataforma("nt"):
        sub = raiz / "sub"
        sub.mkdir()
        viejo, nuevo = sub / "A.sql", raiz / "N.sql"
        viejo.write_bytes(b"original\n")
        texto = parche_codex("*** Update File: A.sql", "@@", "-original", "+cambiado", "*** Add File: %s" % nuevo, "+nuevo")
        assert correr(evento_parche(texto, sub), raiz, host="codex") == (0, "", b"")
        assert correr(shell_de_codex("echo x > salida.txt", raiz), raiz, host="codex") == (0, "", b"")
        salida = correr(shell_de_codex("git commit -m x", raiz), raiz, host="codex")
        assert "git commit" in (negado_en_codex(salida) or ""), salida
        assert correr(shell_de_codex("   ", raiz), raiz, host="codex") == (0, "", b"")
        assert correr(evento_parche(parche_codex("sin marcas"), raiz), raiz, host="codex") == (0, "", b"")
        rutas = [os.path.abspath(str(viejo)), os.path.abspath(str(nuevo))]
        assert bitacora_de(raiz) == ([{"tipo": "edicion", "rutas": rutas},
                                      {"tipo": "shell", "comando": "echo x > salida.txt", "dialecto": "powershell"}], 0), bitacora_de(raiz)
        assert sorted(fotos_de(raiz)) == sorted([G.clave_foto(viejo) + ".foto", G.clave_foto(nuevo) + ".nuevo",
                                                 convencion.BITACORA]), fotos_de(raiz)


def test_codex_la_bitacora_resuelve_la_ruta_como_la_foto_y_respeta_ids_y_ajenos():
    with instancia_temporal() as raiz:
        archivo = raiz / "sub" / "A.sql"
        archivo.parent.mkdir()
        archivo.write_bytes(b"x\n")
        relativa = evento_escritura("A.sql", cwd=str(archivo.parent))
        relativa.update(tool_name="apply_patch", tool_input={"command": parche_codex("*** Update File: A.sql")})
        assert correr(relativa, raiz, host="codex") == (0, "", b"")
        rutas = [r["rutas"] for r in bitacora_de(raiz)[0]]
        assert rutas == [[os.path.abspath(str(archivo))]], rutas
        assert G.clave_foto(rutas[0][0]) + ".foto" in fotos_de(raiz), "la ruta anotada es la de la foto"
        ajenos = [evento_parche(parche_codex("*** Add File: B.sql"), raiz, agente="../x"),
                  evento_parche(parche_codex("*** Add File: B.sql"), raiz, sesion="a/b"),
                  dict(evento_parche(parche_codex("*** Add File: B.sql"), raiz, sesion="s9"), agent_type="revisor-sql"),
                  shell_de_codex("echo x > y.txt", raiz, sesion="s9", agent_type="Explore"),
                  dict(evento_parche(parche_codex("*** Add File: B.sql"), raiz, sesion="s9"), hook_event_name="PostToolUse")]
        for e in ajenos:
            assert correr(e, raiz, host="codex") == (0, "", b""), e
        assert sorted(p.name for p in (raiz / convencion.ESTADO_WRITERS).iterdir()) == ["s1"], "solo el writer con ids validos"


def test_codex_un_comando_que_el_analisis_no_termina_igual_se_anota():
    with instancia_temporal() as raiz:
        original = G.analizar
        try:
            G.analizar = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("se paso del plazo"))
            assert correr(shell_de_codex("echo x > f.txt", raiz), raiz, host="codex") == (0, "", b""), "falla abierto, como antes"
            G.analizar = lambda *a, **k: "git commit"
            assert negado_en_codex(correr(shell_de_codex("git commit -m y", raiz), raiz, host="codex")) is not None
        finally:
            G.analizar = original
        assert [r["comando"] for r in bitacora_de(raiz)[0]] == ["echo x > f.txt"], "lo que corre se anota; lo bloqueado, no"


def test_codex_un_comando_como_primer_toque_poda_las_sesiones_viejas_como_la_foto():
    with instancia_temporal() as raiz:
        writers = raiz / convencion.ESTADO_WRITERS
        vieja = writers / "sesion-vieja"
        (vieja / "a1.fotos").mkdir(parents=True)
        hace = time.time() - (G._verificar_capa().DIAS_PODA + 5) * 86400
        os.utime(vieja, (hace, hace))
        with plataforma("posix"):
            assert correr(shell_de_codex("ls", raiz, sesion="sesion-nueva"), raiz, host="codex") == (0, "", b"")
        assert not vieja.exists(), "la sesion vieja se poda aunque el primer toque sea un comando"
        assert bitacora_de(raiz, sesion="sesion-nueva") == ([{"tipo": "shell", "comando": "ls", "dialecto": "posix"}], 0)


def test_codex_una_bitacora_que_no_se_puede_escribir_no_bloquea_la_edicion():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        carpeta = Path(G.carpeta_fotos(str(raiz), "s1", "a1"))
        (carpeta / convencion.BITACORA).mkdir(parents=True)
        assert correr(evento_parche(parche_codex("*** Update File: A.sql"), raiz), raiz, host="codex") == (0, "", b"")
        assert correr(shell_de_codex("ls", raiz), raiz, host="codex") == (0, "", b"")
        assert G.clave_foto(archivo) + ".foto" in fotos_de(raiz), "la foto se saca igual"
        [anotada] = G.fallas.leer(raiz)
        assert anotada["hook"] == "writer_guard" and convencion.BITACORA in anotada["mensaje"], anotada


def test_claude_code_no_escribe_la_bitacora():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_bytes(b"x\n")
        for host in ({}, {"host": "claude-code"}):
            assert correr(evento_escritura(archivo), raiz, **host) == (0, "", b"")
            assert correr(shell_de_codex("echo x > f.txt", raiz), raiz, **host) == (0, "", b"")
            assert correr(shell_de_codex("git commit -m x", raiz), raiz, **host)[0] == 2
        assert fotos_de(raiz) == [G.clave_foto(archivo) + ".foto"], fotos_de(raiz)


def _mismas(hallado, esperado):
    if NT:
        return [x.lower() for x in hallado] == [x.lower() for x in esperado]
    return list(hallado) == list(esperado)


def test_escrituras_deja_solo_lo_que_recibe_contenido_nuevo():
    fallos = []
    otro = fw(DB / "Current/esq.Proc_Y.sql")
    nuevo = fw(DB / "Current/esq.Proc_Z.sql")
    casos = [
        ("echo x > " + SQL, None, [SQL]),
        ("printf x | tee " + SQL, None, [SQL]),
        ("cp /otra/plantilla.sql " + SQL, None, [SQL]),
        ("mv " + otro + " " + SQL, None, [SQL]),
        ("cp /otra/plantilla.sql " + fw(DB / "Current") + "/", None, [fw(DB / "Current/plantilla.sql")]),
        ("mv " + SCRATCH_FW + " " + fw(DB) + "/", None, [fw(DB / "salida.txt")]),
        ("sed -i s/a/b/ " + SQL, None, [SQL]),
        ("python3 -c \"open('" + SQL + "','w').write('x')\"", None, [SQL]),
        ("rm " + SQL + " && echo x > " + SQL, None, [SQL]),
        ("apply_patch <<'EOF'\n*** Begin Patch\n*** Update File: " + SQL + "\n@@\n-a\n+b\n*** End Patch\nEOF", None, [SQL]),
        ("cd " + fw(DB) + " && apply_patch <<EOF\n*** Begin Patch\n*** Add File: Current/esq.Proc_Z.sql\n+x\n*** End Patch\nEOF", None, [nuevo]),
        ("applypatch @'\n*** Begin Patch\n*** Update File: " + otro + "\n*** Move to: " + SQL + "\n@@\n-a\n+b\n*** End Patch\n'@", "PowerShell", [otro, SQL]),
        ("rg apply_patch " + SQL, None, []),
        ("rm " + SQL, None, []),
        ("rm -f " + SQL + " && touch " + otro, None, []),
        ("truncate -s 0 " + SQL, None, []),
        ("unlink " + SQL, None, []),
        ("python3 -c \"import os; os.remove('" + SQL + "')\"", None, []),
        ("Set-Content " + SQL + " x", "PowerShell", [SQL]),
        ("Move-Item " + otro + " " + SQL, "PowerShell", [SQL]),
        ("Rename-Item " + otro + " esq.Proc_Z.sql", "PowerShell", [nuevo]),
        ("Remove-Item " + SQL, "PowerShell", []),
        ("Clear-Content " + SQL, "PowerShell", []),
        ("[IO.File]::WriteAllText('" + SQL + "','x')", "PowerShell", [SQL]),
        ("[IO.File]::Move('" + otro + "','" + SQL + "')", "PowerShell", [SQL]),
        ("[IO.File]::Delete('" + SQL + "')", "PowerShell", []),
        ("Set-Content -Encoding UTF8 -Path " + SQL + " -Value $s", "PowerShell", [SQL]),
        ("Out-File -Width 200 -FilePath " + SQL, "PowerShell", [SQL]),
        ("New-Item -Path " + fw(DB / "Current") + " -Name esq.Proc_Z.sql -Value x", "PowerShell", [nuevo]),
        ("python3 -c \"s=open('" + SQL + "').read(); open('/otra/x.txt','w').write(s)\"", None, ["/otra/x.txt"]),
        ("python3 -c \"import os; os.rename('" + otro + "','" + SQL + "')\"", None, [SQL]),
        ("python3 -c \"import os; os.rename('" + SQL + "','/otra/x.txt')\"", None, ["/otra/x.txt"]),
        ("python3 -c \"p='" + SQL + "'; open(p,'w').write('x')\"", None, [SQL]),
    ]
    for comando, herramienta, esperado in casos:
        hallado = G.escrituras(comando, None, herramienta)
        esperar(fallos, _mismas(hallado, esperado), "%s: %r, se esperaba %r" % (comando, hallado, esperado))
    esperar(fallos, _mismas(G.destinos("rm " + SQL), [SQL]), "destinos sigue devolviendo los borrados")
    esperar(fallos, _mismas(G.destinos("mv " + otro + " " + SQL), [otro, SQL]), "destinos sigue devolviendo el origen y el destino")
    esperar(fallos, G.escrituras("") == [] and G.escrituras(None) == [], "vacío o None")
    esperar(fallos, G.destinos("Set-Content -Encoding UTF8 -Path " + SQL, None, "PowerShell") == ["UTF8"],
            "destinos sigue tomando el primer posicional de Set-Content")
    comprobar(fallos)


def test_lo_que_un_shell_corre_y_el_lector_no_entendio_se_mira_tambien_por_sus_escrituras():
    fallos = []
    formas = [
        ("Bash", "F=/tmp/fix.sh; cat > $F <<'E'\n%s\nE\nbash $F"), ("Bash", "F=$(mktemp)\ncat > $F <<'E'\n%s\nE\nsource $F"),
        ("Bash", "cat <<'E' > \"$1\"\n%s\nE\nchmod +x \"$1\" && \"$1\""), ("Bash", "tee $T/a.sh <<'E' >/dev/null\n%s\nE\ncat $T/a.sh | bash"),
        ("Bash", "S=bash; $S <<'E'\n%s\nE"), ("Bash", "myrun <<'E'\n%s\nE"), ("Bash", "exec 3<<'E'\n%s\nE\nbash <&3"),
        ("Bash", "c=$(cat <<'E'\n%s\nE\n)\n$SHELL -c \"$c\""), ("Bash", "cat > /tmp/x <<'E'\n%s\nE\n$SHELL /tmp/x"),
        ("PowerShell", "$c=@'\n%s\n'@\n$sh='powershell'; & $sh -Command $c"),
    ]
    escriben = [("sed -i s/a/b/ " + SQL, True), ("echo x > " + SQL, True), ("cp /tmp/b " + SQL, True), ("mv /tmp/b " + SQL, True),
                ("rm " + SQL, False), ("cat > " + SQL, True), ("git -C . commit -qm x", None)]
    del_shell = [("python - <<P\nopen('" + SQL + "','w').write('x')\nP", True), ("python -c \"open('" + SQL + "','w').write('x')\"", True),
                 ("find " + fw(DB) + " -name '*.sql' -exec sed -i s/a/b/ {} +", None)]
    for herramienta, forma in formas:
        for escribe, contenido in escriben + (del_shell if herramienta == "Bash" else []):
            comando = forma % escribe
            esperar(fallos, G.analizar(comando, REPO_CWD, ZONAS, herramienta) is not None, "pasa: %r" % comando)
            if contenido is not None:
                esperar(fallos, _mismas([SQL], [r for r in G.destinos(comando, REPO_CWD, herramienta) if r == SQL]), "destinos no lo ve: %r" % comando)
                esperar(fallos, (SQL in G.escrituras(comando, REPO_CWD, herramienta)) == contenido, "escrituras: %r" % comando)
    comprobar(fallos)


def test_una_palabra_que_el_comando_escribe_suelta_no_pasa_por_variable_aunque_tambien_salga_con_signo():
    fallos = []
    for comando in ("a=('echo x > a.cs'); eval \"${a[0]}\"", "f=x; cat > $f <<'E'\nrm f.cs\nE\nbash $f"):
        esperar(fallos, G.analizar(comando, REPO_CWD, ZONAS, "Bash") is not None, "pasa: %r" % comando)
    fuera, lote = bw(BASE), "find " + fw(DB) + " -name '*.sql' -exec rm {} +"
    esperar(fallos, G.analizar("F=/tmp/x; cat > $F <<'E'\n%s\nE\nbash $F" % lote, fuera, ZONAS, "Bash") is not None, "un find desde otra carpeta")
    comprobar(fallos)


def test_lo_que_sobra_no_toma_por_archivo_ni_una_variable_ni_un_signo_ni_una_palabra_de_un_texto():
    fallos = []
    for comando in ("S=$(mktemp -d); cat > $S/a.py <<'E'\nprint(1)\nE\n$S/correr.sh > $S/out.txt", "S=$(cygpath -w /tmp/x); $R \"echo 1 > $S/a.txt\"",
                    "$ADB exec-out cat /sdcard/ui.xml | tr '>' '\\n'; bash $F", "$RUN \"avisa del cambio\"; bash $F", "$ADB install -r app.apk",
                    "$RUN 'si n > 20 sale'"):
        esperar(fallos, G.analizar(comando, REPO_CWD, ZONAS, "Bash") is None, "frena de más: %r: %s" % (comando, G.analizar(comando, REPO_CWD, ZONAS, "Bash")))
    comprobar(fallos)


def apagar(raiz, valor):
    ruta = Path(raiz) / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["disabled_hooks"] = valor
    ruta.write_text(json.dumps(config), encoding="utf-8")


def test_apagado_en_disabled_hooks_deja_pasar_al_writer_sin_fotos_ni_bitacora():
    with instancia_temporal() as raiz:
        archivo = raiz / "A.sql"
        archivo.write_text("x", encoding="utf-8")
        commit = evento_bash("git commit -m x", cwd=str(raiz))
        parche = evento_parche(parche_codex("*** Update File: A.sql", "@@", "-x", "+y"), raiz)
        assert correr(commit, raiz)[0] == 2, "control: el writer no commitea"
        assert "git commit" in (negado_en_codex(correr(shell_de_codex("git commit -m x", raiz), raiz, host="codex")) or ""), "control"
        assert not (raiz / ".claude").exists(), "control: un bloqueo no deja nada en disco"
        apagar(raiz, ["writer_guard"])
        assert correr(commit, raiz) == (0, "", b"")
        assert correr(evento_escritura(archivo, cwd=str(raiz)), raiz) == (0, "", b"")
        assert correr(shell_de_codex("git commit -m x", raiz), raiz, host="codex") == (0, "", b"")
        assert correr(parche, raiz, host="codex") == (0, "", b"")
        assert not (raiz / ".claude").exists(), "apagado no toma fotos ni anota la bitácora"


DE_CAPA = ((SQL, "sql"), (CS, "web"), (JAVA, "movil"), (TALLER, "sql"))
SIN_CAPA = (fw(MOVIL / "README.md"), fw(WEB / "appsettings.json"), fw(INST / "notas.md"))


def delega_la_edicion(ruta, capa):
    return ("writer-guard bloqueó la edición: %s es de la capa %s, y writer-sin-capa solo escribe los archivos que no son de ninguna "
            "capa. No lo toques: anótalo en tu bloque `## Resultado`, y el orquestador lo delega a writer-%s.\n" % (ruta, capa, capa))


def delega_el_comando(ruta, capa, comando):
    return ("writer-guard bloqueó el comando: escribe en %s, que es de la capa %s, y writer-sin-capa solo escribe los archivos que no "
            "son de ninguna capa. No lo toques: anótalo en tu bloque `## Resultado`, y el orquestador lo delega a writer-%s.\n"
            "Comando: «%s»\n" % (ruta, capa, capa, comando))


def test_writer_sin_capa_no_edita_un_archivo_de_capa_y_dice_a_que_writer_delegarlo_sin_tomar_la_foto():
    fallos = []
    for ruta, capa in DE_CAPA:
        for herramienta in ("Edit", "Write", "MultiEdit"):
            r = correr(evento_escritura(ruta, herramienta, sesion="sg1", agente="g1", agent_type="writer-sin-capa"))
            esperar(fallos, r == (2, "", delega_la_edicion(ruta, capa).encode("utf-8")), "%s %s: %r" % (herramienta, ruta, r))
    relativa = os.path.relpath(SQL, str(DB))
    r = correr(evento_escritura(relativa, sesion="sg1", agente="g1", agent_type="writer-sin-capa", cwd=str(DB)))
    esperar(fallos, r == (2, "", delega_la_edicion(relativa, "sql").encode("utf-8")), "una ruta relativa al cwd: %r" % (r,))
    esperar(fallos, fotos_de(INST, "sg1", "g1") == [], "un bloqueo no toma la foto: %r" % fotos_de(INST, "sg1", "g1"))
    comprobar(fallos)


def test_writer_sin_capa_edita_lo_que_no_es_de_ninguna_capa_y_toma_la_foto_como_cualquier_writer():
    fallos = []
    for ruta in SIN_CAPA:
        for herramienta in ("Edit", "Write"):
            r = correr(evento_escritura(ruta, herramienta, sesion="sg2", agente="g2", agent_type="writer-sin-capa"))
            esperar(fallos, r == (0, "", b""), "%s %s: %r" % (herramienta, ruta, r))
    claves = sorted(G.clave_foto(ruta) for ruta in SIN_CAPA)
    esperar(fallos, [nombre.rsplit(".", 1)[0] for nombre in fotos_de(INST, "sg2", "g2")] == claves, "toma la foto de cada uno")
    comprobar(fallos)


def test_writer_sin_capa_no_escribe_por_shell_un_archivo_de_capa_y_dice_a_que_writer_delegarlo():
    fallos = []
    notas = fw(INST / "notas.md")
    casos = [("echo x > %s" % SQL, SQL, "sql", "Bash"), ("sed -i s/a/b/ %s" % CS, CS, "web", "Bash"),
             ("rm %s" % JAVA, JAVA, "movil", "Bash"), ("cp %s %s" % (notas, TALLER), TALLER, "sql", "Bash"),
             ("cd %s && echo x > Current/esq.Proc_X.sql" % fw(DB), SQL, "sql", "Bash"),
             ("Set-Content -Path %s -Value x" % bw(CS), CS, "web", "PowerShell")]
    for comando, ruta, capa, herramienta in casos:
        r = correr(evento_bash(comando, agent_type="writer-sin-capa", tool_name=herramienta))
        texto = r[2].decode("utf-8") if isinstance(r[2], bytes) else ""
        esperar(fallos, r[:2] == (2, "") and texto.startswith("writer-guard bloqueó el comando: escribe en ")
                and texto.endswith(delega_el_comando(fw(ruta), capa, comando).split(" escribe en ", 1)[1].split(", que es", 1)[1])
                and fw(texto.split(" escribe en ", 1)[1].split(", que es", 1)[0]).lower() == fw(ruta).lower(),
                "%s: %r" % (comando, texto))
    esperar(fallos, correr(evento_bash("echo x > %s" % SQL, agent_type="writer-sin-capa")) ==
            (2, "", delega_el_comando(SQL, "sql", "echo x > %s" % SQL).encode("utf-8")), "el mensaje entero")
    comprobar(fallos)


def test_writer_sin_capa_por_shell_sigue_las_reglas_de_todo_writer_fuera_de_las_capas():
    fallos = []
    readme = fw(MOVIL / "README.md")
    for comando in ("echo x > %s" % readme, "git commit -m x", "cd %s && git push -u origin x" % fw(DB)):
        de_capa, sin_capa = correr(evento_bash(comando)), correr(evento_bash(comando, agent_type="writer-sin-capa"))
        esperar(fallos, sin_capa == de_capa and sin_capa[0] == 2 and b"delega" not in sin_capa[2], "igual que un writer de capa: %s" % comando)
    for comando in ("echo x > %s" % fw(INST / "notas.md"), "git status", "cat %s" % SQL, "python -m pytest"):
        esperar(fallos, correr(evento_bash(comando, agent_type="writer-sin-capa")) == (0, "", b""), "pasa: %s" % comando)
    comprobar(fallos)


def test_writer_sin_capa_bloquea_por_shell_lo_mismo_que_un_writer_de_capa_y_solo_cambia_el_mensaje_de_un_archivo_de_capa():
    fallos = []
    base = fw(SCRATCH_BASE)
    raros = ["cd %s/.\\./x && echo x > %s" % (base, fw(os.path.relpath(DB / "x", SCRATCH_BASE.parent / "x"))),
             "cd $(pwd) && echo x > y", "echo x > $HOME/../equipo/db/z.sql", "bash -c 'echo x > %s'" % SQL]
    for comando in GIT_BLOQUEA + GIT_PASA + SHELL_BLOQUEA + SHELL_PASA + BUILDS_PASA + raros:
        de_capa, sin_capa = correr(evento_bash(comando)), correr(evento_bash(comando, agent_type="writer-sin-capa"))
        esperar(fallos, sin_capa[0] == de_capa[0], "bloquea lo mismo: %s -> %r %r" % (comando, de_capa[:2], sin_capa[:2]))
        if sin_capa != de_capa:
            esperar(fallos, b"delega a writer-" in sin_capa[2], "solo cambia para delegar: %s -> %r" % (comando, sin_capa))
    comprobar(fallos)


def test_un_writer_de_capa_sigue_igual_ante_los_archivos_de_otra_capa():
    fallos = []
    for ruta, _ in DE_CAPA:
        esperar(fallos, correr(evento_escritura(ruta, sesion="sg3", agente="g3")) == (0, "", b""), "edita como antes: %s" % ruta)
        r = correr(evento_bash("echo x > %s" % ruta))
        texto = r[2].decode("utf-8") if isinstance(r[2], bytes) else ""
        esperar(fallos, r[0] == 2 and texto.startswith("writer-guard bloqueó el comando. redirección (>) a ") and "delega" not in texto,
                "el shell bloquea como antes: %r" % texto)
    comprobar(fallos)


def test_writer_sin_capa_en_codex_un_parche_que_toca_un_archivo_de_capa_se_bloquea_entero_sin_foto_ni_bitacora():
    notas = INST / "notas-de-codex.md"
    texto = parche_codex("*** Update File: %s" % notas, "@@", "-x", "+y", "*** Update File: %s" % SQL, "@@", "-x", "+y")
    salida = correr(evento_parche(texto, INST, sesion="sg4", agente="g4", agent_type="writer-sin-capa"), host="codex")
    motivo = negado_en_codex(salida) or ""
    assert "es de la capa sql" in motivo and "delega a writer-sql" in motivo and "notas-de-codex" not in motivo, salida
    assert not Path(G.carpeta_fotos(str(INST), "sg4", "g4")).exists(), "un bloqueo no deja foto ni bitácora"
    solo_notas = parche_codex("*** Update File: %s" % notas, "@@", "-x", "+y")
    assert correr(evento_parche(solo_notas, INST, sesion="sg4", agente="g4", agent_type="writer-sin-capa"), host="codex") == (0, "", b"")
    assert bitacora_de(INST, "sg4", "g4") == ([{"tipo": "edicion", "rutas": [os.path.abspath(str(notas))]}], 0), bitacora_de(INST, "sg4", "g4")
    assert sorted(fotos_de(INST, "sg4", "g4")) == sorted([G.clave_foto(notas) + ".nuevo", convencion.BITACORA]), fotos_de(INST, "sg4", "g4")


def test_disabled_hooks_invalido_o_con_otros_hooks_no_apaga_writer_guard():
    with instancia_temporal() as raiz:
        for valor in (["verificar_capa", "guard_comandos", "revisar_turno", "writer_stop"], "writer_guard", ["writer-guard"], [7],
                      ["writer_guard", "writer_guard"], {"writer_guard": True}):
            apagar(raiz, valor)
            assert correr(evento_bash("git commit -m x", cwd=str(raiz)), raiz)[0] == 2, valor



def test_un_valor_del_registro_por_junction_o_en_otra_grafia_da_lo_mismo_que_claude_project_dir_igual_escrito():
    if not NT:
        print("      (sin junctions ni grafías de mayúsculas fuera de Windows: prueba omitida)")
        return
    d = Path(tempfile.mkdtemp(prefix="guarda-registro-"))
    home = d / "home"
    (home / ".odd-ws").mkdir(parents=True)
    enlace = d / "enlace-inst"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(INST)], capture_output=True, check=True)
    proceso = {k: v for k, v in _entorno_sin_git().items() if k != "CLAUDE_PROJECT_DIR"}
    proceso.update(USERPROFILE=str(home), HOME=str(home))
    eventos = [evento_bash(comando, cwd=str(DB)) for comando in ("git -C d commit -m x", "git status")]
    eventos.append(dict(evento_bash(""), cwd=str(DB), tool_name="Write", tool_input={"file_path": SQL, "content": "x"}))
    try:
        for valor in (enlace, Path(str(INST).upper())):
            registro = {"version": 1, "repos": {str(DB): str(valor)}}
            (home / ".odd-ws" / "instancias.json").write_text(json.dumps(registro), encoding="utf-8")
            for evento in eventos:
                desde_el_repo = _hook(evento, "--plazo", str(PLAZO_HOLGADO), entorno=proceso)
                igual_escrito = _hook(evento, "--plazo", str(PLAZO_HOLGADO), entorno=dict(proceso, CLAUDE_PROJECT_DIR=str(valor)))
                obtenido = (desde_el_repo.returncode, desde_el_repo.stdout, desde_el_repo.stderr)
                assert obtenido == (igual_escrito.returncode, igual_escrito.stdout, igual_escrito.stderr), (valor, evento, obtenido)
            commit = _hook(eventos[0], "--plazo", str(PLAZO_HOLGADO), entorno=proceso)
            assert commit.returncode == 2 and "git commit" in commit.stderr.decode("utf-8", "replace"), (valor, commit)
    finally:
        os.rmdir(enlace)
        _borrar(d)

def test_ve_un_git_que_llega_por_un_tubo_una_variable_o_un_bloque_pegado():
    comprobar(tabla(["echo 'git commit -m y' | bash", "bash<<<'git commit -m y'", "g=git; $g commit -m y", "$(echo \"git commit\")", "env $X git commit -m y", "env -u GIT_CONFIG_GLOBAL git commit -m y",
                     "echo commit | xargs git", "%{git push}", "W='/d/x y'; git -C \"$W\" commit -m y", "W='/d/x y'; git -C $W commit -m y"], True),
              tabla(["'git commit -m y' | iex", "@'\ngit push\n'@ | iex", "%{git push}", "Start-Job -Name x { git push }",
                     "Invoke-Command -ComputerName . { git commit -m y }"], True, herramienta="PowerShell"),
              tabla(["echo 'git commit -m y' | grep git", "ssh host git commit", "make git commit"], False))


def test_una_ruta_que_el_sistema_no_resuelve_no_deja_pasar_lo_que_sigue():
    comprobar(tabla(["cp a.txt '\\\\;'; cp a.txt " + SQL, "ls '\\\\;' && git push"], True), tabla(["cp a.txt '\\\\;'"], False))
    assert correr(evento_bash("cp a.txt '\\\\;'; cp a.txt " + SQL, agent_type="writer-sin-capa"))[0] == 2


def test_dd_a_un_archivo_protegido_bloquea():
    comprobar(tabla(["dd if=/dev/zero of=" + SQL, "cat x | dd of=" + gb(DB) + "/a.sql"], True),
              tabla(["dd if=" + SQL + " of=salida.txt", "dd if=a.bin of=" + SCRATCH_FW + "/a.bin"], False))


def test_un_perl_en_sitio_o_un_cp_con_t_por_lote_sobre_zona_protegida_bloquea():
    comprobar(tabla([
        "find " + gb(DB) + " -name '*.sql' | xargs perl -pi -e 's/a/b/'", "find " + fw(DB) + " -name '*.sql' -exec perl -i -pe 's/a/b/' {} +",
        "ls " + gb(DB) + " | xargs cp -t {}",
    ], True), tabla([
        "find " + fw(DB) + " -name '*.sql' -exec perl -ne 'print' {} +", "find " + fw(DB) + " -name '*.sql' | xargs cp -t " + SCRATCH_FW,
    ], False))


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
    fallas = 0
    try:
        if re.search(r"\s", str(BASE)):
            print("ERROR la carpeta temporal tiene espacios (%s): correr con TMP, TEMP y TMPDIR sin espacios" % BASE)
            return 1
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
    finally:
        _borrar(BASE)
    if SOBRANTES:
        fallas += 1
        print("TEMPORALES SIN BORRAR: %s" % ", ".join(SOBRANTES))
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
