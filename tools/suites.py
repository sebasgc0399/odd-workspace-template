import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

HILOS = 6
CUPO = 8
PLAZO = 1800
RAPIDA = 30
SELLOS = 20
TOPE_DEL_DETALLE = 20000
EN_VERDE = ("ok ", "✔", "ℹ")
CARPETA_DEL_CUPO = Path(tempfile.gettempdir()) / "odd-ws-cupo-de-suites"
DENTRO_DEL_CUPO = "ODD_WS_DENTRO_DEL_CUPO"
AISLAMIENTO_GIT = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
PATRONES = ("*.tests.py", "*.test.ts")
DE_UN_CLI = (".odd-ws", ".claude", ".codex", ".pi", ".gentle-shell")
NT = os.name == "nt"
SENALES_DE_CORTE = tuple(getattr(signal, nombre) for nombre in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, nombre))
SIN_NODE = ("pre-commit: node no corre desde el PATH o no corre TypeScript sin flags (hace falta Node 22.18 o mas; "
            "el CI usa 24), y hay suites .test.ts que correr")
USO = ("uso: suites.py [--pre-commit] [--plazo <segundos>] [--cupo <lugares>] [--carpeta-del-cupo <carpeta>] [<suite>...]\n"
       "  sin suites, corre todas las *.tests.py y *.test.ts de git ls-files; ODD_WS_HILOS dice cuántas a la vez (%d por defecto)\n"
       "  --pre-commit: las que la vez anterior tardaron %d s o menos, las que no se midieron y la de cada archivo stageado\n"
       "    (x.py, x.tests.py); si un .py o un .ts no tiene suite propia, todas; si todo lo stageado está bajo odd/, ninguna\n"
       "  sin --pre-commit ni suites, si todas dan verde con el árbol limpio, lo anota: es lo que tools/entrega.py pide para main\n"
       "  --plazo: los segundos que puede tardar cada suite antes de cortarla (%d por defecto)\n"
       "  --cupo y --carpeta-del-cupo: los lugares que comparten todos los corredores de la máquina (%d, en %s);\n"
       "    una corrida sin --pre-commit deja el último para el pre-commit, salvo con --cupo 1"
       % (HILOS, RAPIDA, PLAZO, CUPO, CARPETA_DEL_CUPO))


class Uso(Exception):
    pass


class Cupo:
    def __init__(self, carpeta, lugares, al_esperar=None, suelta=False):
        self.carpeta = Path(carpeta)
        self.lugares = lugares
        self.al_esperar = al_esperar
        self.usables = lugares - 1 if suelta and lugares > 1 else lugares

    def tomar(self, cortar=None):
        self.carpeta.mkdir(parents=True, exist_ok=True)
        avisado = False
        while cortar is None or not cortar.is_set():
            for numero in range(self.usables):
                archivo = open(self.carpeta / ("lugar-%d.lock" % numero), "a+b")
                try:
                    _bloquear(archivo)
                    return archivo
                except OSError:
                    archivo.close()
            if not avisado and self.al_esperar is not None:
                self.al_esperar(self.usables, self.usables < self.lugares)
                avisado = True
            time.sleep(0.2)
        return None

    def soltar(self, archivo):
        try:
            _desbloquear(archivo)
        finally:
            archivo.close()


if NT:
    import msvcrt

    def _bloquear(archivo):
        archivo.seek(0)
        msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)

    def _desbloquear(archivo):
        archivo.seek(0)
        msvcrt.locking(archivo.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _bloquear(archivo):
        fcntl.flock(archivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _desbloquear(archivo):
        fcntl.flock(archivo.fileno(), fcntl.LOCK_UN)


def _git(raiz, *args):
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=raiz, capture_output=True, stdin=subprocess.DEVNULL)


def _raiz():
    try:
        r = _git(None, "rev-parse", "--show-toplevel")
    except OSError:
        return None
    return Path(r.stdout.decode("utf-8").strip()) if r.returncode == 0 else None


def _listar(raiz):
    r = _git(raiz, "ls-files", "-z", "--", *PATRONES)
    if r.returncode != 0:
        raise Uso("git ls-files falló: %s" % r.stderr.decode("utf-8", "replace").strip())
    return [ruta for ruta in r.stdout.decode("utf-8").split("\0") if ruta]


def _stageado(raiz):
    r = _git(raiz, "diff", "--cached", "--name-only", "--no-renames", "-z")
    return [ruta for ruta in r.stdout.decode("utf-8", "replace").split("\0") if ruta] if r.returncode == 0 else None


def _del_commit(suites, stageado, duraciones):
    propias = set()
    for ruta in stageado:
        suya = {ruta, os.path.splitext(ruta)[0] + ".tests.py", os.path.splitext(ruta)[0] + ".test.ts"}.intersection(suites)
        if not suya and ruta.endswith((".py", ".ts")):
            return suites
        propias |= suya
    return [ruta for ruta in suites if ruta in propias or duraciones.get(ruta, 0) <= RAPIDA]


def _de_la_linea(raiz, argumento):
    ruta = Path(argumento)
    if not ruta.name.endswith((".tests.py", ".test.ts")):
        raise Uso("%s no es una suite (*.tests.py o *.test.ts)" % argumento)
    absoluta = ruta.resolve()
    if not absoluta.is_file():
        raise Uso("%s no existe" % argumento)
    try:
        return absoluta.relative_to(raiz.resolve()).as_posix()
    except ValueError:
        return absoluta.as_posix()


def _hilos(valor):
    if valor is None or valor == "":
        return HILOS
    if not (valor.isascii() and valor.isdigit()) or int(valor) < 1:
        raise Uso("ODD_WS_HILOS tiene que ser un entero mayor que 0, y vale %r" % valor)
    return int(valor)


def _entero(argv, posicion, opcion):
    if posicion + 1 >= len(argv):
        raise Uso("%s pide un valor" % opcion)
    valor = argv[posicion + 1]
    if not (valor.isascii() and valor.isdigit()) or int(valor) < 1:
        raise Uso("%s tiene que ser un entero mayor que 0, y vale %r" % (opcion, valor))
    return int(valor)


def _argumentos(argv):
    opciones = {"pre_commit": False, "plazo": PLAZO, "cupo": CUPO, "carpeta": CARPETA_DEL_CUPO, "suites": []}
    posicion = 0
    while posicion < len(argv):
        argumento = argv[posicion]
        if argumento == "--pre-commit":
            opciones["pre_commit"] = True
        elif argumento in ("--plazo", "--cupo"):
            opciones[argumento[2:]] = _entero(argv, posicion, argumento)
            posicion += 1
        elif argumento == "--carpeta-del-cupo":
            if posicion + 1 >= len(argv):
                raise Uso("--carpeta-del-cupo pide un valor")
            opciones["carpeta"] = Path(argv[posicion + 1])
            posicion += 1
        elif argumento.startswith("-"):
            raise Uso("opción desconocida: %s" % argumento)
        else:
            opciones["suites"].append(argumento)
        posicion += 1
    if opciones["pre_commit"] and opciones["suites"]:
        raise Uso("--pre-commit elige sus suites: no se le pasan suites")
    return opciones


def _node():
    node = shutil.which("node")
    if node is None:
        return None
    try:
        r = subprocess.run([node, "-e", "process.exit(process.features.typescript ? 0 : 1)"], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return node if r.returncode == 0 else None


def _en_git(raiz, nombre):
    r = _git(raiz, "rev-parse", "--git-common-dir")
    if r.returncode != 0:
        return None
    return (Path(raiz) / r.stdout.decode("utf-8").strip()) / "odd-ws" / nombre


def _reemplazar(archivo, datos):
    temporal = archivo.with_name("%s.%d.tmp" % (archivo.stem, os.getpid()))
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        temporal.write_text(json.dumps(datos, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(temporal, archivo)
    except OSError:
        try:
            temporal.unlink()
        except OSError:
            pass


def arboles_en_verde(raiz):
    archivo = _en_git(raiz, "verde.json")
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8")) if archivo else []
    except (OSError, ValueError):
        return []
    return [arbol for arbol in datos if isinstance(arbol, str)] if isinstance(datos, list) else []


def _arbol_limpio(raiz):
    estado, arbol = _git(raiz, "status", "--porcelain", "--untracked-files=all"), _git(raiz, "rev-parse", "--verify", "-q", "HEAD^{tree}")
    return arbol.stdout.decode("ascii").strip() if estado.returncode == arbol.returncode == 0 and not estado.stdout.strip() else None


def _sellar(raiz, arbol):
    if arbol is None or arbol != _arbol_limpio(raiz):
        return "suites: todo en verde, pero con cambios sin commitear: no cuenta para empujar a main"
    _reemplazar(_en_git(raiz, "verde.json"), [*(otro for otro in arboles_en_verde(raiz) if otro != arbol), arbol][-SELLOS:])
    return "suites: %s quedó anotado en verde para empujar a main" % arbol[:7]


def _leer_duraciones(archivo):
    if archivo is None:
        return {}
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict):
        return {}
    return {ruta: segundos for ruta, segundos in datos.items() if isinstance(segundos, (int, float))}


def _guardar_duraciones(archivo, resultados):
    if archivo is None:
        return
    datos = _leer_duraciones(archivo)
    datos.update({resultado.ruta: round(resultado.segundos, 1) for resultado in resultados})
    _reemplazar(archivo, datos)


def _orden(suites, raiz, duraciones):
    def clave(ruta):
        if ruta in duraciones:
            return (1, -duraciones[ruta])
        try:
            return (0, -(raiz / ruta).stat().st_size)
        except OSError:
            return (0, 0)
    return sorted(suites, key=clave)


def _lanzar(comando, raiz, entorno, errores, salida=subprocess.DEVNULL):
    opciones = {} if NT else {"start_new_session": True}
    return subprocess.Popen(comando, cwd=raiz, env=entorno, stdin=subprocess.DEVNULL, stdout=salida, stderr=errores,
                            **opciones)


def _lo_que_fallo(salida):
    lineas = [linea for linea in salida.splitlines() if linea.strip() and not linea.lstrip().startswith(EN_VERDE)]
    return "\n".join(lineas)[:TOPE_DEL_DETALLE] + "\n" if lineas else ""


def _matar_arbol(proceso):
    if NT:
        taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
        try:
            subprocess.run([taskkill, "/T", "/F", "/PID", str(proceso.pid)], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proceso.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proceso.kill()
        proceso.wait()


class Resultado:
    def __init__(self, ruta, estado, segundos):
        self.ruta = ruta
        self.estado = estado
        self.segundos = segundos


class Corrida:
    def __init__(self, raiz, node, cupo, plazo):
        self.raiz = raiz
        self.node = node
        self.cupo = cupo
        self.plazo = plazo
        self.vivos = set()
        self.candado = threading.Lock()
        self.cortar = threading.Event()
        self.avisado = False
        self.senal = None
        self.paradas = 0

    def avisar(self, *lineas, error=""):
        with self.candado:
            if error:
                sys.stderr.write(error if error.endswith("\n") else error + "\n")
                sys.stderr.flush()
            for linea in lineas:
                print(linea, flush=True)

    def anotar_senal(self, senal, _marco):
        if self.senal is None:
            self.senal = senal

    def esperando(self, lugares, sin_el_del_pre_commit):
        with self.candado:
            if self.avisado:
                return
            self.avisado = True
        self.avisar(error="suites: los %d lugares del cupo de la máquina%s están ocupados; espero a que se libere uno"
                    % (lugares, " que no son del pre-commit" if sin_el_del_pre_commit else ""))

    def correr(self, ruta):
        lugar = self.cupo.tomar(self.cortar) if self.cupo is not None else None
        if self.cortar.is_set():
            if lugar is not None:
                self.cupo.soltar(lugar)
            return None
        try:
            return self._correr(ruta)
        finally:
            if lugar is not None:
                self.cupo.soltar(lugar)

    def _correr(self, ruta):
        typescript = ruta.endswith(".test.ts")
        comando = [self.node, "--test", ruta] if typescript else [sys.executable, ruta]
        entorno = {clave: valor for clave, valor in os.environ.items() if not clave.startswith("GIT_") or clave in AISLAMIENTO_GIT}
        entorno[DENTRO_DEL_CUPO] = "1"
        inicio = time.monotonic()
        vencida = False
        with tempfile.TemporaryFile() as errores, tempfile.TemporaryFile() as salida, tempfile.TemporaryDirectory(prefix="odd-ws-casa-", ignore_cleanup_errors=True) as casa:
            entorno.update(HOME=casa, USERPROFILE=casa)
            try:
                proceso = _lanzar(comando, self.raiz, entorno, errores, salida)
            except OSError as error:
                codigo, texto = None, "suites: no se pudo lanzar %s: %s\n" % (ruta, error)
            else:
                with self.candado:
                    self.vivos.add(proceso)
                    cortada = self.cortar.is_set()
                    if cortada:
                        self.paradas += 1
                if cortada:
                    _matar_arbol(proceso)
                try:
                    codigo = proceso.wait(timeout=self.plazo)
                except subprocess.TimeoutExpired:
                    _matar_arbol(proceso)
                    codigo, vencida = None, True
                finally:
                    with self.candado:
                        self.vivos.discard(proceso)
                errores.seek(0)
                salida.seek(0)
                texto = errores.read().decode("utf-8", "replace") + (_lo_que_fallo(salida.read().decode("utf-8", "replace")) if codigo != 0 else "")
            sobran = [nombre for nombre in DE_UN_CLI if os.path.lexists(os.path.join(casa, nombre))]
        if codigo == 0 and sobran:
            codigo, texto = 1, texto + "suites: %s dejó %s en la carpeta del usuario: aísla su HOME y su USERPROFILE\n" % (ruta, ", ".join(sobran))
        segundos = time.monotonic() - inicio
        if codigo != 0 and self.cortar.is_set():
            return None
        if codigo == 0:
            return Resultado(ruta, "verde", segundos)
        if vencida:
            texto += "suites: %s no terminó en %d s; se cortó junto con lo que lanzó\n" % (ruta, self.plazo)
        self.avisar("suite en rojo: %s" % ruta, error=texto)
        return Resultado(ruta, "vencida" if vencida else "rojo", segundos)

    def matar_todo(self):
        with self.candado:
            self.cortar.set()
            vivos = list(self.vivos)
            self.paradas += len(vivos)
        for proceso in vivos:
            _matar_arbol(proceso)


def _duracion(segundos):
    minutos, resto = divmod(int(round(segundos)), 60)
    return "%d min %d s" % (minutos, resto) if minutos else "%d s" % resto


def _correr_todas(corrida, suites, hilos):
    resultados = {}
    pool = ThreadPoolExecutor(max_workers=hilos)
    completa = False
    try:
        pendientes = {pool.submit(corrida.correr, ruta) for ruta in suites}
        while pendientes and corrida.senal is None:
            hechos, pendientes = wait(pendientes, timeout=0.5, return_when=FIRST_COMPLETED)
            for hecho in hechos:
                resultado = hecho.result()
                if resultado is not None:
                    resultados[resultado.ruta] = resultado
        completa = corrida.senal is None
    finally:
        if not completa:
            corrida.matar_todo()
        pool.shutdown(wait=True, cancel_futures=not completa)
    return resultados


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] in (["-h"], ["--help"]):
        print(USO)
        return 0
    try:
        opciones = _argumentos(argv)
        hilos = _hilos(os.environ.get("ODD_WS_HILOS"))
        raiz = _raiz()
        if raiz is None:
            raise Uso("no estás dentro de un repo de git")
        suites = list(dict.fromkeys([_de_la_linea(raiz, argumento) for argumento in opciones["suites"]] or _listar(raiz)))
    except Uso as error:
        print("suites: %s\n%s" % (error, USO), file=sys.stderr)
        return 2
    archivo = _en_git(raiz, "suites.json")
    duraciones = _leer_duraciones(archivo)
    stageado = _stageado(raiz) if opciones["pre_commit"] else None
    if stageado and all(ruta.startswith("odd/") for ruta in stageado):
        print("suites: todo lo stageado está bajo odd/; no corre ninguna suite")
        return 0
    if stageado is not None:
        todas, suites = suites, _del_commit(suites, stageado, duraciones)
        if len(suites) < len(todas):
            print("suites: %d lentas quedan para el CI y para antes de empujar a main; «python tools/suites.py» las corre todas"
                  % (len(todas) - len(suites)), flush=True)
    completa = not opciones["pre_commit"] and not opciones["suites"]
    arbol = _arbol_limpio(raiz) if completa else None
    node = None
    if any(ruta.endswith(".test.ts") for ruta in suites):
        node = _node()
        if node is None:
            print(SIN_NODE, file=sys.stderr)
            return 1
    corrida = Corrida(raiz, node, None, opciones["plazo"])
    if not os.environ.get(DENTRO_DEL_CUPO):
        corrida.cupo = Cupo(opciones["carpeta"], opciones["cupo"], corrida.esperando, suelta=not opciones["pre_commit"])
    hilos = max(1, min(hilos, len(suites)))
    inicio = time.monotonic()
    previos = {senal: signal.getsignal(senal) for senal in SENALES_DE_CORTE}
    try:
        for senal in SENALES_DE_CORTE:
            signal.signal(senal, corrida.anotar_senal)
        resultados = _correr_todas(corrida, _orden(suites, raiz, duraciones), hilos)
        rojas = 0
        if corrida.senal is None:
            _guardar_duraciones(archivo, resultados.values())
            for ruta in suites:
                resultado = resultados[ruta]
                print("  %-8s %7.1f s  %s" % (resultado.estado, resultado.segundos, ruta))
            rojas = sum(1 for resultado in resultados.values() if resultado.estado != "verde")
            print("suites: %d en verde y %d en rojo de %d, en %s con %d a la vez"
                  % (len(suites) - rojas, rojas, len(suites), _duracion(time.monotonic() - inicio), hilos))
            if completa and not rojas:
                print(_sellar(raiz, arbol))
        if corrida.senal is not None:
            print("suites: se cortó con %s; suites paradas, con todo lo que lanzaron: %d"
                  % (signal.Signals(corrida.senal).name, corrida.paradas), file=sys.stderr)
            return 128 + corrida.senal
        return 1 if rojas else 0
    finally:
        for senal, previo in previos.items():
            signal.signal(senal, signal.SIG_DFL if previo is None else previo)


if __name__ == "__main__":
    sys.exit(main())
