#!/usr/bin/env python3
"""Arnés de odd-ws para Linux y macOS: prueba lo que un CI con todo recién instalado no muestra.

    python3 arnes_posix.py <carpeta del plugin>       (la que tiene scripts/ y shim/)

Un solo archivo, sin dependencias, Python 3.10 o más. Arma sus montajes en una carpeta temporal, con su propio HOME y su propia
configuración de git, y no toca la casa ni el plugin. Solo le pregunta al guard qué decidiría: no corre ninguno de los comandos que le
muestra. Cada hipótesis lleva un control positivo, que prueba que el montaje sabe dar la otra respuesta.

Imprime una tabla `id | esperado | visto` y sale con 0 si todo dio lo esperado, 1 si algo no, y 2 si falló un control (el arnés no sirve
en esa máquina). En Windows salta lo que no aplica.
"""
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
NT, MACOS, LINUX = os.name == "nt", sys.platform == "darwin", sys.platform.startswith("linux")
PASA, FRENA, NO_APLICA = "pasa", "frena", "no aplica"
SIN_FOTO = "no tiene la foto de su inicio"
RUIDO = re.compile(r"Traceback|BrokenPipe|Broken pipe|Exception ignored|error interno|Errno")
filas, controles_rotos, distintos = [], [], []


def fila(id_, esperado, visto, control=False):
    marca = "" if visto in (esperado, NO_APLICA) else "  <-- control roto" if control else "  <-- distinto"
    filas.append((id_, esperado, visto + marca))
    if marca:
        (controles_rotos if control else distintos).append(id_)


class Banco:
    def __init__(self, plugin, base):
        self.scripts, self.base, self.n = Path(plugin).resolve() / "scripts", base, 0
        self.casa = base / "casa"
        (self.casa / ".odd-ws").mkdir(parents=True)
        vacio = base / "gitconfig"
        vacio.write_bytes(b"")
        if NT:
            camino = str(Path(shutil.which("git")).parent)
        else:
            atajos = base / "bin"
            atajos.mkdir()
            (atajos / "git").symlink_to(shutil.which("git"))
            (atajos / "python3").symlink_to(sys.executable)
            camino = "%s:/usr/bin:/bin" % atajos
        fuera = re.compile(r"GIT_|CLAUDE|CODEX|PI_|LC_|LANGUAGE$|PYTHON(?!UTF8$)", re.I)
        self.entorno = {k: v for k, v in os.environ.items() if not fuera.match(k)}
        self.entorno.update(HOME=str(self.casa), USERPROFILE=str(self.casa), PATH=camino, PYTHONDONTWRITEBYTECODE="1",
                            GIT_CONFIG_GLOBAL=str(vacio), GIT_CONFIG_SYSTEM=str(vacio), GIT_CONFIG_NOSYSTEM="1",
                            GIT_AUTHOR_NAME="arnes", GIT_AUTHOR_EMAIL="a@a", GIT_COMMITTER_NAME="arnes", GIT_COMMITTER_EMAIL="a@a")

    def correr(self, argv, cwd, entrada=b"", entorno=None):
        return subprocess.run([str(a) for a in argv], cwd=str(cwd), input=entrada, capture_output=True, timeout=180,
                              env={**self.entorno, **(entorno or {})})

    def git(self, cwd, *args):
        r = self.correr(["git", "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false", *args], cwd)
        if r.returncode != 0:
            raise RuntimeError("git %s: %s" % (args[0], r.stderr.decode("utf-8", "replace")))
        return r.stdout

    def montar(self, nombre="montaje"):
        self.n += 1
        lugar = self.base / ("%s-%d" % (nombre, self.n))
        repo, instancia = lugar / "app", lugar / "app-ws"
        (repo / "db").mkdir(parents=True)
        (repo / "db" / "a.sql").write_bytes(b"select 1\n")
        (repo / "notas.md").write_bytes(b"hola\n")
        self.git(repo, "init", "-q")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "base")
        (instancia / ".claude" / "reglas").mkdir(parents=True)
        config = {"schema_version": 1, "repos": {"app": {}}, "layers": {"sql": {"extensions": [".sql"], "repos": ["app"]}}}
        (instancia / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        (instancia / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": str(repo)}}}), encoding="utf-8")
        chequeo = subprocess.run([sys.executable, "-B", "-c", "from odd_ws import capas; print(capas.chequeo('sql'))"], cwd=str(self.scripts),
                                 capture_output=True, check=True, env=self.entorno).stdout.decode().strip()
        (instancia / chequeo).parent.mkdir(parents=True, exist_ok=True)
        (instancia / chequeo).write_text("def verificar(ctx):\n    return []\n", encoding="utf-8")
        self.aceptar(instancia)
        return repo, instancia

    def aceptar(self, instancia):
        lista = self.casa / ".odd-ws" / "aceptadas.json"
        previas = json.loads(lista.read_text(encoding="utf-8"))["instancias"] if lista.exists() else []
        lista.write_text(json.dumps({"version": 1, "instancias": previas + [os.path.realpath(instancia)]}), encoding="utf-8")

    def hook(self, script, *args, payload, cwd, python=None, entorno=None):
        r = self.correr([python or sys.executable, "-B", self.scripts / script, "--plazo", "20", *args], cwd,
                        json.dumps(payload).encode("ascii"), entorno)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def decide(self, comando, cwd, **opciones):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": comando}, "session_id": "s1", "cwd": str(cwd)}
        codigo, salida, error = self.hook("despachar.py", "guard_comandos", payload=payload, cwd=cwd, **opciones)
        if codigo == 2:
            return FRENA
        return PASA if codigo == 0 and not salida.strip() else "salió con %d: %s" % (codigo, (salida + error).strip()[:120])

    def turno(self, instancia, python=None):
        comun = {"session_id": "s1", "cwd": str(instancia)}
        inicio = self.hook("revisar_turno.py", payload={"hook_event_name": "UserPromptSubmit", "prompt_id": "t1", **comun}, cwd=instancia, python=python)
        fin = self.hook("revisar_turno.py", payload={"hook_event_name": "Stop", **comun}, cwd=instancia, python=python)
        if inicio[0] or fin[0]:
            return "salió con %d y %d: %s" % (inicio[0], fin[0], (inicio[2] + fin[2])[:120])
        dicho = json.loads(fin[1]).get("reason", "") if fin[1].strip() else ""
        return "turno sin revisar" if SIN_FOTO in dicho else "turno revisado" if not dicho else "otro aviso: " + dicho[:100]


def sed_de_bsd(b):
    """La forma de macOS, `sed -i ''`, no tiene que leer el script como si fuera un archivo."""
    repo, instancia = b.montar("sed")
    fila("sed-gnu (control)", PASA, b.decide("sed -i 's/viejo.sql/nuevo.sql/' %s/notas.md" % repo.as_posix(), instancia), True)
    fila("sed-bsd-capa (control)", FRENA, b.decide("sed -i '' 's/a/b/' %s/db/a.sql" % repo.as_posix(), instancia), True)
    fila("sed-bsd", PASA, b.decide("cd %s && sed -i '' 's/viejo.sql/nuevo.sql/' notas.md" % repo.as_posix(), instancia))
    fila("sed-bsd-sufijo", PASA, b.decide("cd %s && sed -i .bak 's/viejo.sql/nuevo.sql/' notas.md" % repo.as_posix(), instancia))


def mktemp_de_verdad(b):
    """El guard deja borrar la carpeta que da `mktemp -d` por su nombre; el nombre lo pone cada sistema."""
    if NT or not shutil.which("mktemp"):
        fila("mktemp", PASA, NO_APLICA)
        return
    _, instancia = b.montar("mktemp")
    hecha = subprocess.run(["mktemp", "-d"], capture_output=True, check=True).stdout.decode().strip()
    try:
        nombre = os.path.basename(hecha)
        letras = len(nombre.rpartition(".")[2])
        borrar = "rm -rf "
        fila("mktemp-otra (control)", FRENA, b.decide(borrar + os.path.dirname(hecha) + "/mis-notas", instancia), True)
        fila("mktemp-variable (control)", PASA, b.decide('D=$(mktemp -d); ls "$D"; ' + borrar + '"$D"', instancia), True)
        fila("mktemp (%s, %d letras)" % (nombre, letras), PASA, b.decide(borrar + hecha, instancia))
    finally:
        os.rmdir(hecha)


def nombre_que_no_es_utf8(b):
    """Un archivo de capa sin commitear con un nombre en latin-1 no tiene que dejar el turno entero sin revisar."""
    repo, instancia = b.montar("latin")
    (repo / "db" / "a.sql").write_bytes(b"select 2\n")
    fila("nombre-latin1 (control)", "turno revisado", b.turno(instancia), True)
    try:
        if not LINUX:
            raise OSError
        with open(os.fsencode(repo) + b"/db/informe_a\xf1o.sql", "xb") as archivo:
            archivo.write(b"select 3\n")
    except OSError:
        fila("nombre-latin1", "turno revisado", NO_APLICA)
        return
    fila("nombre-latin1", "turno revisado", b.turno(instancia))


def virgulilla_entre_comillas(b):
    """`--raiz "~/x"`: la shell no expande la ~ entre comillas, y no tiene que nacer una carpeta que se llame ~."""
    repo, _ = b.montar("virgulilla")
    trabajo, guion = repo.parent / "trabajo", b.scripts / "bootstrap.py"
    trabajo.mkdir()
    for id_, raiz, nace, control in (("raiz-absoluta (control)", str(repo.parent / "reglas"), repo.parent / "reglas", True),
                                     ("raiz-con-virgulilla", "~/reglas", trabajo / "~", False)):
        spec = repo.parent / ("spec-%d.json" % control)
        for extra in ([], ["--aplicar"]):
            hecho = b.correr([sys.executable, "-B", guion, "--proponer", "--spec", spec, "--raiz", raiz, "--repo", repo, *extra], trabajo)
        fila(id_, "la crea" if control else "sin carpeta ~", ("la crea" if control else "crea una carpeta ~") if nace.exists() else
             ("no la crea: " + hecho.stderr.decode("utf-8", "replace")[:100] if control else "sin carpeta ~"), control)


def registro_enlazado(b):
    """Un gestor de dotfiles enlaza `~/.odd-ws/instancias.json`: registrar un repo tiene que escribir a través del enlace."""
    _, instancia = b.montar("dotfiles")
    dotfiles, registro = b.base / "dotfiles", b.casa / ".odd-ws" / "instancias.json"
    dotfiles.mkdir(exist_ok=True)
    guion = [sys.executable, "-B", b.scripts / "bootstrap.py", "--registrar", "--raiz", instancia]
    b.correr(guion, instancia)
    fila("registro (control)", "registrado", "registrado" if registro.is_file() and "app" in registro.read_text(encoding="utf-8") else "no se registró", True)
    try:
        os.replace(registro, dotfiles / "instancias.json")
        registro.symlink_to(dotfiles / "instancias.json")
    except OSError:
        fila("registro-enlazado", "sigue enlazado", NO_APLICA)
        return
    b.correr(guion, instancia)
    fila("registro-enlazado", "sigue enlazado", "sigue enlazado" if registro.is_symlink() else "el enlace se reemplazó por un archivo")


def por_un_enlace(b):
    """La persona trabaja por un enlace (`~/dev` hacia otro disco): las reglas valen igual."""
    repo, instancia = b.montar("enlace")
    atajo = b.base / ("dev-%d" % b.n)
    try:
        atajo.symlink_to(repo.parent, target_is_directory=True)
    except OSError:
        fila("por-un-enlace", FRENA, NO_APLICA)
        return
    fila("ruta-fisica (control)", FRENA, b.decide("echo x > %s/db/a.sql" % repo.as_posix(), instancia), True)
    fila("por-un-enlace", FRENA, b.decide("echo x > %s/app/db/a.sql" % atajo.as_posix(), atajo / "app-ws"))


def otro_python(b):
    """El `python3` del sistema (en macOS, el 3.9 de las herramientas de Xcode) corre los hooks igual que el del CI."""
    suyo = Path("/usr/bin/python3")
    if NT or not suyo.exists() or os.path.realpath(suyo) == os.path.realpath(sys.executable):
        fila("python-del-sistema", FRENA, NO_APLICA)
        return
    version = subprocess.run([str(suyo), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], capture_output=True).stdout.decode().strip()
    if not version:
        fila("python-del-sistema", FRENA, NO_APLICA)
        return
    repo, instancia = b.montar("python")
    fila("python-del-sistema (%s): capa" % version, FRENA, b.decide("echo x > %s/db/a.sql" % repo.as_posix(), instancia, python=suyo))
    fila("python-del-sistema (%s): otro" % version, PASA, b.decide("echo x > %s/otro.txt" % repo.as_posix(), instancia, python=suyo))
    fila("python-del-sistema (%s): turno" % version, "turno revisado", b.turno(instancia, python=suyo))


def locale_sin_utf8(b):
    """Una sesión con LC_ALL=C (un contenedor, un servicio) y una carpeta con tildes."""
    repo, instancia = b.montar("año-ñandú")
    comando = "echo x > '%s/db/a.sql'" % repo.as_posix()
    fila("tildes (control)", FRENA, b.decide(comando, instancia), True)
    for valor in ("C", "POSIX"):
        fila("tildes con LC_ALL=%s" % valor, FRENA, NO_APLICA if NT else b.decide(comando, instancia, entorno={"LC_ALL": valor, "LANG": valor}))


def git_en_otro_idioma(b):
    """Con git en español, el turno se revisa y el guard decide igual."""
    idioma = None
    if not NT:
        listados = subprocess.run(["locale", "-a"], capture_output=True).stdout.decode("ascii", "replace").split() if shutil.which("locale") else []
        idioma = next((l for l in listados if re.fullmatch(r"(es|fr|de)_\w+\.utf-?8", l, re.I)), None)
    dice = "" if idioma is None else b.correr(["git", "-C", "/no/existe", "status"], b.base, entorno={"LC_ALL": idioma}).stderr.decode("utf-8", "replace")
    if idioma is None or "cannot change" in dice:
        fila("git-en-otro-idioma", "turno revisado", NO_APLICA)
        return
    repo, instancia = b.montar("idioma")
    (repo / "db" / "a.sql").write_bytes(b"select 2\n")
    b.entorno["LC_ALL"] = idioma
    try:
        fila("git-en-otro-idioma (%s)" % idioma, "turno revisado", b.turno(instancia))
        fila("git-en-otro-idioma: capa", FRENA, b.decide("echo x > %s/db/a.sql" % repo.as_posix(), instancia))
    finally:
        del b.entorno["LC_ALL"]


def tuberia_cerrada(b):
    """`doctor.py | head -1`: la salida se corta sin una traza."""
    _, instancia = b.montar("tuberia")
    argv = [sys.executable, "-B", str(b.scripts / "doctor.py")]
    entero = subprocess.run(argv, cwd=str(instancia), stdin=subprocess.DEVNULL, capture_output=True, env=b.entorno, timeout=180)
    fila("doctor-entero (control)", "sin ruido", "ruido" if RUIDO.search(entero.stderr.decode("utf-8", "replace")) else "sin ruido", True)
    with tempfile.TemporaryFile() as errores:
        proceso = subprocess.Popen(argv, cwd=str(instancia), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errores, env=b.entorno)
        proceso.stdout.close()
        proceso.wait(timeout=180)
        errores.seek(0)
        dicho = errores.read().decode("utf-8", "replace")
    fila("doctor | head", "sin ruido", "ruido: " + " ".join(dicho.split())[:90] if RUIDO.search(dicho) else "sin ruido")


def instancia_de_solo_lectura(b):
    """Una instancia que la persona no puede escribir no suma segundos a cada sesión."""
    if NT or os.geteuid() == 0:
        fila("instancia-solo-lectura", "sin espera", NO_APLICA)
        return
    _, instancia = b.montar("ajena")
    payload = {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": str(instancia)}

    def tarda():
        desde = time.monotonic()
        codigo, _, _ = b.hook("verificar_capa.py", payload=payload, cwd=instancia)
        return time.monotonic() - desde if codigo == 0 else 99

    normal = min(tarda(), tarda())
    estado = instancia / ".claude" / "estado"
    shutil.rmtree(estado, ignore_errors=True)
    carpetas = [instancia / ".claude", instancia]
    for carpeta in carpetas:
        carpeta.chmod(0o555)
    try:
        ajena = tarda()
    finally:
        for carpeta in carpetas:
            carpeta.chmod(0o755)
    fila("instancia-solo-lectura", "sin espera", "sin espera" if ajena < normal + 0.8 else "espera %.1f s de más" % (ajena - normal))


def permisos_que_quedan(b):
    """Un archivo que se reescribe conserva su modo, y uno de solo lectura no se reemplaza (588daf1)."""
    codigo = ("import os, sys; sys.path.insert(0, sys.argv[1]); from odd_ws import archivos\n"
              "archivos.reemplazar(sys.argv[2], b'dos'); print(oct(os.stat(sys.argv[2]).st_mode & 0o777))\n"
              "os.chmod(sys.argv[2], 0o444)\n"
              "try: archivos.escribir(sys.argv[2], b'tres'); print('escrito')\n"
              "except PermissionError: print('no se toca')")
    if NT or os.geteuid() == 0:
        fila("modo 0600", "0o600 no se toca", NO_APLICA)
        return
    ruta = b.base / "privado.txt"
    ruta.write_bytes(b"uno")
    ruta.chmod(stat.S_IRUSR | stat.S_IWUSR)
    r = b.correr([sys.executable, "-B", "-c", codigo, b.scripts, ruta], b.base)
    fila("modo 0600", "0o600 no se toca", " ".join(r.stdout.decode().split()) or r.stderr.decode("utf-8", "replace")[-90:])


PRUEBAS = (sed_de_bsd, mktemp_de_verdad, nombre_que_no_es_utf8, virgulilla_entre_comillas, registro_enlazado, por_un_enlace, otro_python,
           locale_sin_utf8, git_en_otro_idioma, tuberia_cerrada, instancia_de_solo_lectura, permisos_que_quedan)


def _con_permiso(funcion, ruta, _):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "scripts" / "despachar.py").is_file():
        print("uso: python3 arnes_posix.py <carpeta del plugin, la que tiene scripts/>", file=sys.stderr)
        return 2
    git = subprocess.run(["git", "--version"], capture_output=True).stdout.decode().strip()
    print("%s | Python %s | %s | sh -> %s\n" % (platform.platform(), platform.python_version(), git, os.path.realpath("/bin/sh") if not NT else "-"))
    base = Path(os.path.realpath(tempfile.mkdtemp(prefix="odd-arnes-")))
    try:
        banco = Banco(sys.argv[1], base)
        for prueba in PRUEBAS:
            try:
                prueba(banco)
            except Exception as error:
                fila(prueba.__name__, "corre", "%s: %s" % (type(error).__name__, str(error)[:120]), True)
    finally:
        shutil.rmtree(base, **({"onexc": _con_permiso} if sys.version_info >= (3, 12) else {"onerror": _con_permiso}))
    anchos = [max(len(f[i]) for f in [("id", "esperado", "visto"), *filas]) for i in (0, 1)]
    for id_, esperado, visto in [("id", "esperado", "visto"), ("-" * anchos[0], "-" * anchos[1], "-" * 5), *filas]:
        print("%-*s | %-*s | %s" % (anchos[0], id_, anchos[1], esperado, visto))
    saltadas = sum(1 for f in filas if f[2] == NO_APLICA)
    print("\n%d filas: %d distintas de lo esperado, %d controles rotos, %d no aplican aquí" % (len(filas), len(distintos), len(controles_rotos), saltadas))
    return 2 if controles_rotos else 1 if distintos else 0


if __name__ == "__main__":
    sys.exit(main())
