import sys

sys.dont_write_bytecode = True

import importlib.util
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
SCRIPT = AQUI / "suites.py"
NT = os.name == "nt"
SOBRANTES = []
DENTRO = "ODD_WS_DENTRO_DEL_CUPO"
LIMITE = 120
ESPERA = 300
FACTOR_DE_CARGA = 10
SIN_NODE = "pre-commit: node no corre desde el PATH o no corre TypeScript sin flags"

CABECERA = '''import os
import subprocess
import sys
import time
from pathlib import Path

MARCAS = Path(os.environ["ODD_WS_PRUEBA_MARCAS"])
VIVAS = MARCAS / "vivas"
NOMBRE = Path(__file__).name
LIMITE = %d


def marcar(nombre=NOMBRE):
    MARCAS.mkdir(parents=True, exist_ok=True)
    (MARCAS / nombre).write_text("", encoding="utf-8")


def esperar(condicion):
    hasta = time.monotonic() + LIMITE
    while not condicion():
        if time.monotonic() > hasta:
            sys.exit(9)
        time.sleep(0.05)


def vivas():
    return len(list(VIVAS.iterdir())) if VIVAS.is_dir() else 0


def entrar():
    VIVAS.mkdir(parents=True, exist_ok=True)
    (VIVAS / NOMBRE).write_text("", encoding="utf-8")


def salir():
    (VIVAS / NOMBRE).unlink()


NOTAS = []


def anotar(texto):
    carpeta = MARCAS / "registro"
    carpeta.mkdir(parents=True, exist_ok=True)
    NOTAS.append(texto)
    with open(carpeta / ("%%020d-%%s-%%d" %% (time.monotonic_ns(), NOMBRE, len(NOTAS))), "x", encoding="utf-8") as nota:
        nota.write(texto)


''' % LIMITE

VERDE_TS = 'import { test } from "node:test";\nconst x: number = 1;\ntest("verde", () => {});\n'
ROJO_TS = 'import { test } from "node:test";\nimport assert from "node:assert/strict";\ntest("rojo", () => { assert.equal(1, 2); });\n'


def suite(cuerpo, relleno=0):
    return CABECERA + cuerpo + "\n" + "#" * relleno + "\n"


VERDE = suite("marcar()\nprint('1/1 pruebas en verde')\n")
ROJA = suite("marcar()\nprint('FALLA test_rojo: no')\nsys.exit(1)\n")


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


def _modulo():
    spec = importlib.util.spec_from_file_location("suites_bajo_prueba", SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def vivo(pid):
    if NT:
        import ctypes
        kernel = ctypes.windll.kernel32
        manija = kernel.OpenProcess(0x1000, False, pid)
        if not manija:
            return False
        try:
            codigo = ctypes.c_ulong()
            kernel.GetExitCodeProcess(manija, ctypes.byref(codigo))
            return codigo.value == 259
        finally:
            kernel.CloseHandle(manija)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def esperar(condicion, limite=LIMITE):
    hasta = time.monotonic() + limite
    while not condicion():
        if time.monotonic() > hasta:
            return False
        time.sleep(0.05)
    return True


class Repo:
    def __init__(self, archivos, cupo=None, marcas=None):
        self.archivos = archivos
        self.cupo_compartido = cupo
        self.marcas_compartidas = marcas

    def __enter__(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="suites-test-")))
        try:
            return self._armar()
        except BaseException:
            self.__exit__()
            raise

    def _armar(self):
        self.raiz = self.base / "repo"
        self.raiz.mkdir()
        self.cupo = self.cupo_compartido or self.base / "cupo"
        self.marcas = self.marcas_compartidas or self.base / "marcas"
        config = self.base / "gitconfig"
        config.write_text("", encoding="utf-8")
        self.env = {clave: valor for clave, valor in os.environ.items()
                    if not clave.upper().startswith("GIT_") and clave not in (DENTRO, "ODD_WS_HILOS")}
        self.env.update(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_SYSTEM=str(config), GIT_CONFIG_NOSYSTEM="1",
                        ODD_WS_PRUEBA_MARCAS=str(self.marcas))
        self.escribir(self.archivos)
        self.git("init", "-q")
        self.git("add", "-A")
        return self

    def escribir(self, archivos):
        for relativa, contenido in archivos.items():
            ruta = self.raiz / relativa
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(contenido, encoding="utf-8")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=prueba", "-c", "user.email=prueba@example.invalid", *args], cwd=self.raiz,
                              env=self.env, capture_output=True, check=True, timeout=ESPERA)

    def argumentos(self, args, cupo=None):
        return [sys.executable, str(SCRIPT), "--carpeta-del-cupo", str(self.cupo), *(("--cupo", str(cupo)) if cupo else ()), *args]

    def correr(self, *args, hilos=None, cupo=None, env=None):
        entorno = dict(self.env, **(env or {}))
        if hilos is not None:
            entorno["ODD_WS_HILOS"] = str(hilos)
        r = subprocess.run(self.argumentos(args, cupo), cwd=self.raiz, env=entorno, capture_output=True, timeout=ESPERA)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def lanzar(self, *args, hilos=None, cupo=None, errores=None):
        entorno = dict(self.env)
        if hilos is not None:
            entorno["ODD_WS_HILOS"] = str(hilos)
        return subprocess.Popen(self.argumentos(args, cupo), cwd=self.raiz, env=entorno, stdout=subprocess.PIPE,
                                stderr=errores or subprocess.PIPE)

    def marcadas(self):
        return sorted(p.name for p in self.marcas.iterdir() if p.is_file()) if self.marcas.is_dir() else []

    def registro(self):
        carpeta = self.marcas / "registro"
        return [nota.read_text(encoding="utf-8") for nota in sorted(carpeta.iterdir())] if carpeta.is_dir() else []

    def borrar_registro(self):
        if (self.marcas / "registro").exists():
            _borrar(self.marcas / "registro")

    def __exit__(self, *_):
        _borrar(self.base)


def linea_roja(ruta):
    if ruta.endswith(".test.ts"):
        return "suite en rojo: %s (córrela a mano con node --test para ver el detalle)" % ruta
    return "suite en rojo: %s (córrela a mano para ver el detalle)" % ruta


def resumen(salida):
    return [(m.group(1), m.group(2)) for m in re.finditer(r"(?m)^\s+(verde|rojo|vencida)\s+[\d.]+ s\s+(\S+)$", salida)]


ENVOLTORIO = '''import importlib.util
import signal
import sys
import time

modo, script = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("suites_envuelto", script)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
disparada = []


def disparar():
    if not disparada:
        disparada.append(True)
        signal.raise_signal(signal.SIGTERM)


if modo == "en_wait":
    import concurrent.futures._base as base
    entrar = base._AcquireFutures.__enter__

    def entrar_y_disparar(self):
        entrar(self)
        disparar()
    base._AcquireFutures.__enter__ = entrar_y_disparar
elif modo == "lanzada_tarde":
    corridas = []
    iniciar = m.Corrida.__init__

    def iniciar_y_guardar(self, *a, **k):
        iniciar(self, *a, **k)
        corridas.append(self)
    m.Corrida.__init__ = iniciar_y_guardar
    esperar = m.wait

    def disparar_y_esperar(*a, **k):
        disparar()
        return esperar(*a, **k)
    m.wait = disparar_y_esperar
    lanzar = m._lanzar

    def lanzar_despues_del_corte(*a, **k):
        hasta = time.monotonic() + 60
        while not corridas[0].cortar.is_set() and time.monotonic() < hasta:
            time.sleep(0.05)
        return lanzar(*a, **k)
    m._lanzar = lanzar_despues_del_corte
elif modo == "al_guardar":
    guardar = m._guardar_duraciones

    def disparar_y_guardar(*a, **k):
        disparar()
        return guardar(*a, **k)
    m._guardar_duraciones = disparar_y_guardar
sys.argv = [script] + sys.argv[3:]
sys.exit(m.main())
'''
DORMIDA = suite("MARCAS.mkdir(parents=True, exist_ok=True)\n(MARCAS / (NOMBRE + '.pid')).write_text(str(os.getpid()))\ntime.sleep(600)\n")


def _matar_arbol(proceso):
    if NT:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
    else:
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _pids_de(repo):
    return [int(ruta.read_text()) for ruta in repo.marcas.glob("*.pid")] if repo.marcas.is_dir() else []


def correr_envuelto(repo, modo, hilos, guardia=60):
    envoltorio = repo.base / "envoltorio.py"
    envoltorio.write_text(ENVOLTORIO, encoding="utf-8")
    proceso = subprocess.Popen([sys.executable, "-B", str(envoltorio), modo, str(SCRIPT), *repo.argumentos([])[2:]], cwd=repo.raiz,
                               env=dict(repo.env, ODD_WS_HILOS=str(hilos)), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               **({} if NT else {"start_new_session": True}))
    try:
        _, errores = proceso.communicate(timeout=guardia)
    except subprocess.TimeoutExpired:
        _matar_arbol(proceso)
        proceso.communicate()
        return None, "el corredor se colgó y lo cortó el vigía a los %d s" % guardia
    return proceso.returncode, errores.decode("utf-8", "replace")


def _sin_huerfanos(repo, motivo):
    pids = _pids_de(repo)
    try:
        assert esperar(lambda: not any(vivo(pid) for pid in pids), 30), (motivo, [pid for pid in pids if vivo(pid)])
    finally:
        for pid in pids:
            if vivo(pid):
                if NT:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
                else:
                    os.kill(pid, signal.SIGKILL)



def test_una_senal_dentro_de_wait_no_deja_colgado_el_corte():
    with Repo({"d%d.tests.py" % n: DORMIDA for n in range(4)}) as r:
        try:
            codigo, errores = correr_envuelto(r, "en_wait", 2)
            assert codigo == 128 + signal.SIGTERM, (codigo, errores)
            assert "Traceback" not in errores and "suites: se cortó con SIGTERM" in errores, errores
        finally:
            _sin_huerfanos(r, "en_wait")


def test_las_suites_lanzadas_despues_del_corte_cuentan_como_paradas():
    with Repo({"d.tests.py": DORMIDA}) as r:
        try:
            codigo, errores = correr_envuelto(r, "lanzada_tarde", 1)
            assert codigo == 128 + signal.SIGTERM, (codigo, errores)
            assert "suites paradas, con todo lo que lanzaron: 1" in errores, errores
        finally:
            _sin_huerfanos(r, "lanzada_tarde")


def test_una_senal_mientras_se_guardan_las_duraciones_sale_con_el_corte_y_sin_traceback():
    with Repo({"a.tests.py": VERDE}) as r:
        codigo, errores = correr_envuelto(r, "al_guardar", 1)
        assert codigo == 128 + signal.SIGTERM, (codigo, errores)
        assert "Traceback" not in errores and "suites paradas, con todo lo que lanzaron: 0" in errores, errores


def test_todas_en_verde_sale_con_0_sin_ninguna_linea_roja():
    with Repo({"a/uno.tests.py": VERDE, "b/dos.tests.py": VERDE, "c/tres.test.ts": VERDE_TS}) as r:
        codigo, salida, errores = r.correr()
        assert codigo == 0, (codigo, salida, errores)
        assert "suite en rojo" not in salida + errores, salida
        assert resumen(salida) == [("verde", "a/uno.tests.py"), ("verde", "b/dos.tests.py"), ("verde", "c/tres.test.ts")], salida
        assert re.search(r"(?m)^suites: 3 en verde y 0 en rojo de 3, en .+ con 3 a la vez$", salida), salida
        assert r.marcadas() == ["dos.tests.py", "uno.tests.py"]


def test_varias_en_rojo_salen_todas_con_su_linea_y_exit_1_sin_cortar_las_demas():
    archivos = {"a.tests.py": ROJA, "b.tests.py": VERDE, "c.test.ts": ROJO_TS, "d.tests.py": suite("marcar()\nsys.exit(3)\n"),
                "e.test.ts": VERDE_TS}
    for hilos in (1, None):
        with Repo(archivos) as r:
            codigo, salida, errores = r.correr(hilos=hilos)
            assert codigo == 1, (hilos, codigo, salida, errores)
            rojas = [linea for linea in salida.splitlines() if linea.startswith("suite en rojo")]
            assert sorted(rojas) == [linea_roja("a.tests.py"), linea_roja("c.test.ts"), linea_roja("d.tests.py")], (hilos, salida)
            assert r.marcadas() == ["a.tests.py", "b.tests.py", "d.tests.py"], (hilos, r.marcadas())
            assert resumen(salida) == [("rojo", "a.tests.py"), ("verde", "b.tests.py"), ("rojo", "c.test.ts"), ("rojo", "d.tests.py"),
                                       ("verde", "e.test.ts")], (hilos, salida)
            assert re.search(r"(?m)^suites: 2 en verde y 3 en rojo de 5, ", salida), salida


def test_el_stderr_de_una_roja_sale_y_el_de_una_verde_no_ni_el_stdout_de_ninguna():
    hablan = "print('SALIDA-%s')\nprint('ERROR-%s', file=sys.stderr)\n"
    with Repo({"roja.tests.py": suite(hablan % ("ROJA", "ROJA") + "sys.exit(1)\n"),
               "verde.tests.py": suite(hablan % ("VERDE", "VERDE"))}) as r:
        codigo, salida, errores = r.correr()
        assert codigo == 1, (codigo, salida, errores)
        assert "ERROR-ROJA" in errores, errores
        assert "ERROR-VERDE" not in salida + errores and "SALIDA-" not in salida + errores, (salida, errores)
        assert linea_roja("roja.tests.py") in salida.splitlines(), salida


def _referencia():
    with Repo({"r.tests.py": VERDE}) as r:
        inicio = time.monotonic()
        codigo, salida, errores = r.correr()
        assert codigo == 0, (codigo, salida, errores)
        return time.monotonic() - inicio


def test_una_suite_colgada_vence_y_se_corta_con_todo_lo_que_lanzo():
    plazo = max(5, round(FACTOR_DE_CARGA * _referencia()))
    nieto = "import os, sys, time\nopen(sys.argv[1], 'w').write(str(os.getpid()))\ntime.sleep(600)\n"
    colgada = suite("pid = MARCAS / 'nieto.pid'\nMARCAS.mkdir(parents=True, exist_ok=True)\n"
                    "subprocess.Popen([sys.executable, '-c', %r, str(pid)])\n"
                    "esperar(lambda: pid.is_file() and pid.read_text())\nmarcar('lanzo')\ntime.sleep(600)\n" % nieto)
    with Repo({"colgada.tests.py": colgada, "verde.tests.py": VERDE}) as r:
        inicio = time.monotonic()
        codigo, salida, errores = r.correr("--plazo", str(plazo))
        tardo = time.monotonic() - inicio
        assert codigo == 1, (codigo, salida, errores)
        assert linea_roja("colgada.tests.py") in salida.splitlines(), salida
        assert "colgada.tests.py no terminó en %d s" % plazo in errores, errores
        assert ("vencida", "colgada.tests.py") in resumen(salida) and ("verde", "verde.tests.py") in resumen(salida), salida
        assert "lanzo" in r.marcadas(), "el nieto arrancó antes del plazo de %d s: %r" % (plazo, r.marcadas())
        pid = int((r.marcas / "nieto.pid").read_text())
        assert esperar(lambda: not vivo(pid), 30), "el nieto %d sigue vivo" % pid
        assert tardo < 600, tardo


def test_fuera_de_windows_una_senal_al_grupo_del_corredor_mata_las_suites_y_sale_con_error():
    if NT:
        return
    nieto = "import os, sys, time\nopen(sys.argv[1], 'w').write(str(os.getpid()))\ntime.sleep(600)\n"
    colgada = suite("pid = MARCAS / 'nieto.pid'\nMARCAS.mkdir(parents=True, exist_ok=True)\n"
                    "(MARCAS / 'suite.pid').write_text(str(os.getpid()))\n"
                    "subprocess.Popen([sys.executable, '-c', %r, str(pid)])\n"
                    "esperar(lambda: pid.is_file() and pid.read_text())\nmarcar('lanzo')\ntime.sleep(600)\n" % nieto)
    for nombre in ("SIGTERM", "SIGHUP", "SIGINT"):
        senal = getattr(signal, nombre)
        with Repo({"colgada.tests.py": colgada}) as r:
            corredor = subprocess.Popen(r.argumentos([]), cwd=r.raiz, env=r.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        start_new_session=True)
            pids = []
            try:
                assert esperar(lambda: "lanzo" in r.marcadas()), (nombre, r.marcadas())
                pids = [int((r.marcas / archivo).read_text()) for archivo in ("suite.pid", "nieto.pid")]
                os.killpg(corredor.pid, senal)
                _, errores = corredor.communicate(timeout=ESPERA)
                assert corredor.returncode == 128 + senal, (nombre, corredor.returncode, errores)
                assert ("suites: se cortó con %s" % nombre) in errores.decode("utf-8", "replace"), (nombre, errores)
                assert esperar(lambda: not any(vivo(pid) for pid in pids), 30), (nombre, [pid for pid in pids if vivo(pid)])
            finally:
                if corredor.poll() is None:
                    corredor.kill()
                    corredor.communicate()
                for pid in pids:
                    if vivo(pid):
                        os.kill(pid, signal.SIGKILL)


def test_con_odd_ws_hilos_1_corren_de_a_una():
    cuenta = suite("entrar()\nanotar(str(vivas()))\ntime.sleep(0.3)\nanotar(str(vivas()))\nsalir()\nmarcar()\n")
    with Repo({"a.tests.py": cuenta, "b.tests.py": cuenta, "c.tests.py": cuenta}) as r:
        codigo, salida, errores = r.correr(hilos=1)
        assert codigo == 0, (codigo, salida, errores)
        assert r.registro() == ["1"] * 6, r.registro()
        assert re.search(r"(?m)^suites: 3 en verde y 0 en rojo de 3, en .+ con 1 a la vez$", salida), salida


def test_con_odd_ws_hilos_2_corren_dos_a_la_vez_y_sin_la_variable_seis():
    for hilos, cuantas in ((2, 2), (None, 6)):
        barrera = suite("entrar()\nesperar(lambda: vivas() >= %d)\nanotar(str(vivas()))\nmarcar()\n" % cuantas)
        with Repo({"s%d.tests.py" % n: barrera for n in range(cuantas)}) as r:
            codigo, salida, errores = r.correr(hilos=hilos)
            assert codigo == 0, (hilos, codigo, salida, errores)
            assert len(r.marcadas()) == cuantas, (hilos, r.marcadas())
            assert re.search(r"(?m)^suites: %d en verde y 0 en rojo de %d, en .+ con %d a la vez$" % (cuantas, cuantas, cuantas), salida), salida


def test_un_odd_ws_hilos_que_no_es_un_entero_positivo_sale_con_2_y_no_corre_nada():
    for valor in ("0", "-1", "x", "1.5", "seis"):
        with Repo({"a.tests.py": VERDE}) as r:
            codigo, salida, errores = r.correr(hilos=valor)
            assert (codigo, salida) == (2, ""), (valor, codigo, salida, errores)
            assert "ODD_WS_HILOS" in errores and repr(valor) in errores, (valor, errores)
            assert r.marcadas() == [], valor
    with Repo({"a.tests.py": VERDE}) as r:
        codigo, salida, errores = r.correr(hilos="")
        assert codigo == 0 and "con 1 a la vez" in salida, (codigo, salida, errores)


def test_el_cupo_de_la_maquina_lo_comparten_dos_corredores():
    compartida = Path(os.path.realpath(tempfile.mkdtemp(prefix="suites-cupo-")))
    try:
        cupo, marcas = compartida / "cupo", compartida / "marcas"
        cuenta = suite("entrar()\nanotar(str(vivas()))\ntime.sleep(1)\nanotar(str(vivas()))\nsalir()\n")
        barrera = suite("entrar()\nesperar(lambda: vivas() >= 3)\nanotar(str(vivas()))\n")
        for lugares, fuente, notas, alcanza in ((2, cuenta, 12, lambda vistas: max(vistas) <= 2),
                                                (6, barrera, 6, lambda vistas: min(vistas) >= 3)):
            with Repo({"x%d.tests.py" % n: fuente for n in range(3)}, cupo=cupo, marcas=marcas) as uno, \
                    Repo({"y%d.tests.py" % n: fuente for n in range(3)}, cupo=cupo, marcas=marcas) as otro:
                uno.borrar_registro()
                corredores = [repo.lanzar(hilos=3, cupo=lugares) for repo in (uno, otro)]
                salidas = [corredor.communicate(timeout=ESPERA) for corredor in corredores]
                assert [c.returncode for c in corredores] == [0, 0], (lugares, salidas)
                vistas = [int(nota) for nota in uno.registro()]
                assert len(vistas) == notas and alcanza(vistas), (lugares, vistas)
    finally:
        _borrar(compartida)


def test_el_corredor_avisa_si_espera_un_lugar_y_uno_de_adentro_de_una_suite_no_lo_espera():
    with Repo({"a.tests.py": VERDE, "b.tests.py": VERDE}) as r:
        cupo = _modulo().Cupo(r.cupo, 1)
        lugar = cupo.tomar()
        try:
            codigo, salida, errores = r.correr(cupo=1, env={DENTRO: "1"})
            assert codigo == 0 and r.marcadas() == ["a.tests.py", "b.tests.py"], (codigo, salida, errores)
            _borrar(r.marcas)
            registro = r.base / "errores.txt"
            with open(registro, "wb") as archivo:
                corredor = r.lanzar(cupo=1, hilos=2, errores=archivo)
                try:
                    aviso = esperar(lambda: "espero a que se libere uno" in registro.read_text(encoding="utf-8", errors="replace"))
                    assert aviso, registro.read_text(encoding="utf-8", errors="replace")
                    assert r.marcadas() == [], "corrió sin lugar: %r" % r.marcadas()
                    time.sleep(1)
                finally:
                    cupo.soltar(lugar)
                    lugar = None
                    salida, _ = corredor.communicate(timeout=ESPERA)
            assert corredor.returncode == 0 and r.marcadas() == ["a.tests.py", "b.tests.py"], (corredor.returncode, salida)
            avisos = registro.read_text(encoding="utf-8", errors="replace").count("espero a que se libere uno")
            assert avisos == 1, "el aviso sale una vez por corredor, no una por hilo: %d" % avisos
        finally:
            if lugar is not None:
                cupo.soltar(lugar)


def test_el_corredor_les_dice_a_sus_suites_que_ya_tienen_lugar_en_el_cupo():
    with Repo({"a.tests.py": suite("anotar(os.environ.get(%r, 'sin marca'))\n" % DENTRO)}) as r:
        assert DENTRO not in r.env, "el corredor arranca sin la marca"
        codigo, salida, errores = r.correr()
        assert codigo == 0, (codigo, salida, errores)
        assert r.registro() == ["1"], ("un corredor que una suite lance por dentro no debe pedir otro lugar", r.registro())


def test_cada_suite_corre_con_su_propia_carpeta_de_usuario_vacia_y_en_rojo_si_deja_ahi_algo_de_un_cli():
    mirar = "import pathlib\ncasa = pathlib.Path.home()\nanotar('%s '.strip() + ' ' + str(casa) + ' ' + str(sorted(p.name for p in casa.iterdir())))\n"
    ensucia = mirar + "(casa / %r).mkdir(parents=True)\n(casa / %r / 'x.json').write_text('{}')\n"
    with Repo({"a.tests.py": suite(mirar % "a"), "b.tests.py": suite(ensucia % ("b", ".odd-ws", ".odd-ws")),
               "c.tests.py": suite(ensucia % ("c", "AppData", "AppData"))}) as r:
        real = r.base / "casa-real"
        real.mkdir()
        codigo, salida, errores = r.correr(hilos=1, env={"HOME": str(real), "USERPROFILE": str(real)})
        assert codigo == 1 and linea_roja("b.tests.py") in salida.splitlines() and salida.count("suite en rojo") == 1, (codigo, salida, errores)
        assert "b.tests.py dejó .odd-ws en la carpeta del usuario" in errores, errores
        casas = [linea.split(" ", 2) for linea in r.registro()]
        assert len({casa for _, casa, _ in casas}) == 3 and str(real) not in {casa for _, casa, _ in casas}, casas
        assert {vista for _, _, vista in casas} == {"[]"} and not list(real.iterdir()), casas
        assert not [casa for _, casa, _ in casas if Path(casa).exists()], "las borra al terminar"


def test_las_suites_no_heredan_el_repo_del_hook_que_lanzo_el_corredor():
    mirar = "anotar(' '.join(sorted(c for c in os.environ if c in %r)))\n"
    del_hook = {"GIT_DIR": ".git", "GIT_INDEX_FILE": ".git/index", "GIT_WORK_TREE": ".", "GIT_PREFIX": "",
                "GIT_CONFIG_PARAMETERS": "'core.hooksPath'='x'"}
    with Repo({"a.tests.py": suite(mirar % (tuple(del_hook) + ("GIT_CONFIG_GLOBAL",),))}) as r:
        codigo, salida, errores = r.correr(env=del_hook)
        assert codigo == 0, (codigo, salida, errores)
        assert r.registro() == ["GIT_CONFIG_GLOBAL"], r.registro()


BLOQUEADA = suite("entrar()\nesperar(lambda: (MARCAS / 'soltar').is_file())\nmarcar()\n")
AVISO = "suites: los %d lugares del cupo de la máquina están ocupados; espero a que se libere uno"
AVISO_SUELTA = "suites: los %d lugares del cupo de la máquina que no son del pre-commit están ocupados; espero a que se libere uno"


def _vivas(repo):
    carpeta = repo.marcas / "vivas"
    return len(list(carpeta.iterdir())) if carpeta.is_dir() else 0


def _leer(ruta):
    return ruta.read_text(encoding="utf-8", errors="replace") if ruta.is_file() else ""


def _ocupar(modulo, carpeta, numeros):
    carpeta.mkdir(parents=True, exist_ok=True)
    ocupados = {}
    for numero in numeros:
        archivo = open(carpeta / ("lugar-%d.lock" % numero), "a+b")
        try:
            modulo._bloquear(archivo)
        except OSError:
            archivo.close()
            raise AssertionError("el lugar %d ya estaba ocupado" % numero)
        ocupados[numero] = archivo
    return ocupados


def _soltar(modulo, ocupados):
    for archivo in ocupados.values():
        modulo._desbloquear(archivo)
        archivo.close()
    ocupados.clear()


def _cerrar(corredor, limite=ESPERA):
    try:
        return corredor.communicate(timeout=limite)
    except subprocess.TimeoutExpired:
        _matar_arbol(corredor)
        if corredor.poll() is None:
            corredor.kill()
        return corredor.communicate()


def test_el_pre_commit_tiene_su_lugar_aunque_las_corridas_sueltas_ocupen_los_demas():
    compartida = Path(os.path.realpath(tempfile.mkdtemp(prefix="suites-cupo-")))
    try:
        cupo, marcas = compartida / "cupo", compartida / "marcas"
        with Repo({"s%d.tests.py" % n: BLOQUEADA for n in range(3)}, cupo=cupo, marcas=marcas) as suelta, \
                Repo({"a.tests.py": VERDE, "fuera.txt": "x\n"}, cupo=cupo, marcas=marcas) as commit:
            del_agente, del_commit = suelta.base / "errores.txt", commit.base / "errores.txt"
            with open(del_agente, "wb") as errores_del_agente, open(del_commit, "wb") as errores_del_commit:
                agente = suelta.lanzar(cupo=3, hilos=3, errores=errores_del_agente)
                gate = None
                try:
                    assert esperar(lambda: "espero a que se libere uno" in _leer(del_agente) or _vivas(suelta) >= 3), _leer(del_agente)
                    gate = commit.lanzar("--pre-commit", cupo=3, hilos=1, errores=errores_del_commit)
                    assert esperar(lambda: gate.poll() is not None or "espero a que se libere uno" in _leer(del_commit))
                    assert gate.poll() == 0 and "espero" not in _leer(del_commit), (
                        "el pre-commit esperó detrás de las corridas sueltas", gate.poll(), _leer(del_commit), _vivas(suelta))
                    assert "a.tests.py" in suelta.marcadas() and _vivas(suelta) == 2, (suelta.marcadas(), _vivas(suelta))
                finally:
                    marcas.mkdir(parents=True, exist_ok=True)
                    (marcas / "soltar").write_text("", encoding="utf-8")
                    salidas = [_cerrar(corredor) for corredor in (agente, gate) if corredor is not None]
                assert agente.returncode == 0, (agente.returncode, salidas)
    finally:
        _borrar(compartida)


def test_con_las_sueltas_en_los_demas_lugares_el_pre_commit_con_varios_hilos_corre_de_a_una_en_el_suyo():
    compartida = Path(os.path.realpath(tempfile.mkdtemp(prefix="suites-cupo-")))
    try:
        cupo, marcas = compartida / "cupo", compartida / "marcas"
        cuenta = suite("entrar()\nanotar(str(vivas()))\ntime.sleep(0.3)\nanotar(str(vivas()))\nsalir()\nmarcar()\n")
        with Repo({"s%d.tests.py" % n: BLOQUEADA for n in range(2)}, cupo=cupo, marcas=marcas) as suelta, \
                Repo({"a.tests.py": cuenta, "b.tests.py": cuenta}, cupo=cupo, marcas=marcas) as commit:
            del_commit = commit.base / "errores.txt"
            with open(del_commit, "wb") as errores_del_commit:
                agente, gate = suelta.lanzar(cupo=3, hilos=2), None
                try:
                    assert esperar(lambda: _vivas(suelta) >= 2), _vivas(suelta)
                    gate = commit.lanzar("--pre-commit", cupo=3, hilos=2, errores=errores_del_commit)
                    assert esperar(lambda: gate.poll() is not None), ("el pre-commit esperó detrás de las corridas sueltas",
                                                                      _leer(del_commit))
                    salida = _cerrar(gate)[0].decode("utf-8", "replace")
                    assert gate.returncode == 0 and resumen(salida) == [("verde", "a.tests.py"), ("verde", "b.tests.py")], (
                        gate.returncode, salida, _leer(del_commit))
                    assert commit.registro() == ["3"] * 4, ("con 2 de los 3 lugares tomados, el pre-commit corre de a una",
                                                            commit.registro())
                    assert _leer(del_commit).splitlines() in ([], [AVISO % 3]), _leer(del_commit)
                    assert commit.marcadas() == ["a.tests.py", "b.tests.py"] and _vivas(suelta) == 2, (commit.marcadas(), _vivas(suelta))
                finally:
                    marcas.mkdir(parents=True, exist_ok=True)
                    (marcas / "soltar").write_text("", encoding="utf-8")
                    salidas = [_cerrar(corredor) for corredor in (agente, gate) if corredor is not None]
                assert agente.returncode == 0, (agente.returncode, salidas)
    finally:
        _borrar(compartida)


def test_una_corrida_suelta_no_toma_el_lugar_del_pre_commit_aunque_este_libre():
    modulo = _modulo()
    with Repo({"s%d.tests.py" % n: BLOQUEADA for n in range(4)}) as r:
        registro = r.base / "errores.txt"
        ocupados = _ocupar(modulo, r.cupo, [0])
        with open(registro, "wb") as errores:
            corredor = r.lanzar(cupo=4, hilos=4, errores=errores)
            try:
                assert esperar(lambda: _vivas(r) >= 3 or ("espero a que se libere uno" in _leer(registro) and _vivas(r) >= 2)), (
                    _leer(registro), _vivas(r))
                assert _vivas(r) == 2, ("con 4 lugares y uno ocupado, una corrida suelta usa 2 y deja el último", _vivas(r))
                assert _leer(registro).splitlines() == [AVISO_SUELTA % 3], _leer(registro)
                libre = _ocupar(modulo, r.cupo, [3])
                _soltar(modulo, libre)
            finally:
                _soltar(modulo, ocupados)
                r.marcas.mkdir(parents=True, exist_ok=True)
                (r.marcas / "soltar").write_text("", encoding="utf-8")
                salida, _ = _cerrar(corredor)
        assert corredor.returncode == 0, (corredor.returncode, salida, _leer(registro))
        assert resumen(salida.decode("utf-8", "replace")) == [("verde", "s%d.tests.py" % n) for n in range(4)], salida


def test_con_corredores_viejos_en_todos_los_lugares_el_nuevo_espera_y_corre_cuando_uno_se_libera():
    modulo = _modulo()
    with Repo({"a.tests.py": VERDE}) as r:
        ocupados = _ocupar(modulo, r.cupo, range(3))
        try:
            for args, libera, aviso in ((("--pre-commit",), 2, AVISO % 3), ((), 0, AVISO_SUELTA % 2)):
                registro = r.base / "errores.txt"
                with open(registro, "wb") as errores:
                    corredor = r.lanzar(*args, cupo=3, errores=errores)
                    try:
                        assert esperar(lambda: "espero a que se libere uno" in _leer(registro)), (args, _leer(registro))
                        assert _leer(registro).splitlines() == [aviso], (args, _leer(registro))
                        assert r.marcadas() == [], (args, "corrió sin lugar", r.marcadas())
                        _soltar(modulo, {libera: ocupados.pop(libera)})
                        salida, _ = _cerrar(corredor)
                    finally:
                        _cerrar(corredor, 0)
                assert corredor.returncode == 0 and r.marcadas() == ["a.tests.py"], (args, corredor.returncode, salida)
                ocupados.update(_ocupar(modulo, r.cupo, [libera]))
                _borrar(r.marcas)
        finally:
            _soltar(modulo, ocupados)


def test_con_cupo_1_una_corrida_suelta_usa_el_unico_lugar_como_antes():
    modulo = _modulo()
    cuenta = suite("entrar()\nanotar(str(vivas()))\ntime.sleep(0.3)\nanotar(str(vivas()))\nsalir()\nmarcar()\n")
    with Repo({"a.tests.py": cuenta, "b.tests.py": cuenta}) as r:
        codigo, salida, errores = r.correr(hilos=2, cupo=1)
        assert codigo == 0 and r.registro() == ["1"] * 4, (codigo, salida, errores, r.registro())
        assert errores.splitlines() in ([], [AVISO % 1]), errores
        _borrar(r.marcas)
        ocupados = _ocupar(modulo, r.cupo, [0])
        registro = r.base / "errores.txt"
        try:
            with open(registro, "wb") as archivo:
                corredor = r.lanzar(hilos=2, cupo=1, errores=archivo)
                try:
                    assert esperar(lambda: "espero a que se libere uno" in _leer(registro)), _leer(registro)
                    assert _leer(registro).splitlines() == [AVISO % 1], _leer(registro)
                finally:
                    _soltar(modulo, ocupados)
                    salida, _ = _cerrar(corredor)
        finally:
            _soltar(modulo, ocupados)
        assert corredor.returncode == 0 and r.marcadas() == ["a.tests.py", "b.tests.py"], (corredor.returncode, salida)


def _path_sin_node(base):
    git = shutil.which("git")
    assert git, "hace falta git en el PATH"
    if NT:
        carpeta = os.path.dirname(git)
    else:
        carpeta = str(base / "sistema")
        os.mkdir(carpeta)
        os.symlink(os.path.realpath(git), os.path.join(carpeta, "git"))
    assert shutil.which("node", path=carpeta) is None, "node sigue en %s" % carpeta
    return carpeta


def test_sin_node_y_con_suites_ts_frena_sin_correr_ninguna_y_sin_ellas_corren_las_de_python():
    with Repo({"a.tests.py": VERDE, "b.test.ts": VERDE_TS}) as r:
        codigo, salida, errores = r.correr(env={"PATH": _path_sin_node(r.base)})
        assert codigo == 1 and SIN_NODE in errores, (codigo, salida, errores)
        assert "suite en rojo" not in salida and r.marcadas() == [], (salida, r.marcadas())
    with Repo({"a.tests.py": VERDE}) as r:
        codigo, salida, errores = r.correr(env={"PATH": _path_sin_node(r.base)})
        assert codigo == 0 and r.marcadas() == ["a.tests.py"], (codigo, salida, errores)


def test_el_resumen_sigue_el_orden_de_git_aunque_terminen_en_otro():
    with Repo({"a.tests.py": suite("esperar(lambda: (MARCAS / 'b.tests.py').is_file())\nmarcar()\n"), "b.tests.py": VERDE}) as r:
        codigo, salida, errores = r.correr(hilos=2)
        assert codigo == 0, (codigo, salida, errores)
        assert resumen(salida) == [("verde", "a.tests.py"), ("verde", "b.tests.py")], salida


def test_la_que_tardo_mas_la_vez_anterior_arranca_primero_y_el_arbol_queda_limpio():
    orden = suite("anotar(NOMBRE)\n", relleno=200)
    with Repo({"a.tests.py": orden, "b.tests.py": orden, "lenta.tests.py": suite("anotar(NOMBRE)\ntime.sleep(3)\n")}) as r:
        antes = r.git("status", "--porcelain", "--untracked-files=all").stdout
        assert r.correr(hilos=1)[0] == 0
        assert r.registro()[-1] == "lenta.tests.py", "sin historia, la más chica va al final: %r" % r.registro()
        r.borrar_registro()
        assert r.correr(hilos=1)[0] == 0
        assert r.registro()[0] == "lenta.tests.py", r.registro()
        despues = r.git("status", "--porcelain", "--untracked-files=all").stdout
        assert despues == antes, "las duraciones van dentro de .git, no al árbol: %r" % despues


def test_con_pre_commit_un_commit_que_solo_toca_odd_no_corre_las_suites():
    with Repo({"a.tests.py": VERDE, "fuera.txt": "x\n", "odd/tasks/t.md": "x\n"}) as r:
        r.git("commit", "-q", "--no-verify", "-m", "base")
        casos = (("solo odd/", {"odd/tasks/t.md": "y\n", "odd/nuevo.md": "n\n"}, False),
                 ("odd/ y algo más", {"odd/tasks/t.md": "z\n", "fuera.txt": "y\n"}, True),
                 ("una carpeta que empieza con odd", {"oddx/a.md": "x\n"}, True),
                 ("nada stageado", {}, True))
        for nombre, archivos, corre in casos:
            r.escribir(archivos)
            r.git("add", "-A")
            codigo, salida, errores = r.correr("--pre-commit")
            assert codigo == 0, (nombre, codigo, salida, errores)
            assert r.marcadas() == (["a.tests.py"] if corre else []), (nombre, r.marcadas())
            assert ("todo lo stageado está bajo odd/" in salida) is (not corre), (nombre, salida)
            r.git("commit", "-q", "--no-verify", "--allow-empty", "-m", nombre)
            if r.marcas.is_dir():
                _borrar(r.marcas)
        r.git("mv", "fuera.txt", "odd/fuera.txt")
        r.correr("--pre-commit")
        assert r.marcadas() == ["a.tests.py"], "un renombre hacia odd/ también borra algo de afuera"


def con_historia(r, **segundos):
    carpeta = r.raiz / ".git" / "odd-ws"
    carpeta.mkdir(exist_ok=True)
    (carpeta / "suites.json").write_text(json.dumps({nombre + ".tests.py": n for nombre, n in segundos.items()}), encoding="utf-8")


def test_el_commit_corre_las_rapidas_las_que_no_se_midieron_y_la_lenta_de_cada_archivo_tocado():
    archivos = {nombre + ".tests.py": VERDE for nombre in ("rapida", "sin_medir", "lenta", "otra_lenta", "sub/tocada")}
    with Repo(dict(archivos, **{"lenta.py": "x\n", "sub/tocada": "x\n", "sin_suite.py": "x\n", "leeme.md": "x\n"})) as r:
        r.git("commit", "-q", "--no-verify", "-m", "base")
        historia = {"rapida": 30, "lenta": 31, "otra_lenta": 400, "sub/tocada": 90}
        rapidas = ["rapida.tests.py", "sin_medir.tests.py"]
        casos = (("leeme.md", rapidas), ("lenta.py", ["lenta.tests.py"] + rapidas), ("sub/tocada", rapidas + ["tocada.tests.py"]),
                 ("otra_lenta.tests.py", ["otra_lenta.tests.py"] + rapidas),
                 ("sin_suite.py", ["lenta.tests.py", "otra_lenta.tests.py"] + rapidas + ["tocada.tests.py"]))
        for tocado, corren in casos:
            con_historia(r, **historia)
            r.escribir({tocado: (r.raiz / tocado).read_text(encoding="utf-8") + "# y\n"})
            r.git("add", "-A")
            codigo, salida, errores = r.correr("--pre-commit")
            assert codigo == 0 and r.marcadas() == corren, (tocado, r.marcadas(), salida, errores)
            assert ("quedan para el CI" in salida and "python tools/suites.py" in salida) is (len(corren) < 5), salida
            r.git("commit", "-q", "--no-verify", "-m", tocado)
            _borrar(r.marcas)
        con_historia(r, **historia)
        assert r.correr()[0] == 0 and len(r.marcadas()) == 5, "sin --pre-commit corre todas: %r" % r.marcadas()


def test_una_corrida_completa_en_verde_con_el_arbol_limpio_sella_ese_arbol_y_ninguna_otra_lo_hace():
    with Repo({"a.tests.py": VERDE, "b.txt": "x\n"}) as r:
        def sellados():
            return _modulo().arboles_en_verde(r.raiz)

        r.git("commit", "-q", "--no-verify", "-m", "base")
        arbol = r.git("rev-parse", "HEAD^{tree}").stdout.decode().strip()
        for args in (("--pre-commit",), ("a.tests.py",)):
            assert r.correr(*args)[0] == 0 and sellados() == [], (args, sellados())
        r.escribir({"b.txt": "y\n"})
        codigo, salida, _ = r.correr()
        assert codigo == 0 and sellados() == [] and "sin commitear" in salida, (salida, sellados())
        r.git("checkout", "-q", "--", "b.txt")
        r.escribir({"suelto.txt": "x\n"})
        assert r.correr()[0] == 0 and sellados() == [], "un archivo sin trackear también cuenta"
        r.escribir({"a.tests.py": suite("Path('mitad.txt').write_text('x', encoding='utf-8')\n")})
        r.git("commit", "-q", "--no-verify", "-m", "ensucia", "a.tests.py")
        (r.raiz / "suelto.txt").unlink()
        assert r.correr()[0] == 0 and (r.raiz / "mitad.txt").exists() and sellados() == [], "un cambio a mitad de la corrida"
        (r.raiz / "mitad.txt").unlink()
        r.git("reset", "-q", "--keep", "HEAD~1")
        assert r.correr()[0] == 0 and r.correr()[0] == 0 and sellados() == [arbol], sellados()
        r.escribir({"a.tests.py": ROJA})
        r.git("commit", "-q", "--no-verify", "-am", "rota")
        assert r.correr()[0] == 1 and sellados() == [arbol], "una roja no sella"


def test_corre_solo_las_suites_que_se_le_pasan_y_rechaza_lo_que_no_es_una_suite():
    with Repo({"a.tests.py": VERDE, "b.tests.py": ROJA, "sub/c.test.ts": VERDE_TS, "notas.md": "x\n"}) as r:
        codigo, salida, errores = r.correr("a.tests.py", os.path.join("sub", "c.test.ts"))
        assert codigo == 0 and r.marcadas() == ["a.tests.py"], (codigo, salida, errores)
        assert resumen(salida) == [("verde", "a.tests.py"), ("verde", "sub/c.test.ts")], salida
        for args, motivo in ((("notas.md",), "no es una suite"), (("z.tests.py",), "no existe"), (("--hilos", "2"), "opción desconocida")):
            codigo, salida, errores = r.correr(*args)
            assert (codigo, salida) == (2, "") and motivo in errores, (args, codigo, salida, errores)


RAIZ_RE = re.compile(r"^\s*(?:export\s+)?(?:const\s+|let\s+)?([A-Za-z_]\w*)\s*(?::\s*\w+\s*)?=\s*(.+)$", re.M)
ODD = r"""["'`](?:\./)?odd(?:["'`]|/)"""
RELATIVA_RE = re.compile(r"\b(?:Path|open|join|readFileSync|existsSync|readdirSync)\(\s*" + ODD)


def lineas_que_leen_odd_del_repo(fuente):
    asignaciones = RAIZ_RE.findall(fuente)
    raices = set()
    while True:
        nuevas = {nombre for nombre, valor in asignaciones if nombre not in raices and
                  ("__file__" in valor or "import.meta.url" in valor or
                   any(re.search(r"(?<![\w.])%s\b" % re.escape(raiz), valor) for raiz in raices))}
        if not nuevas:
            break
        raices |= nuevas
    nombres = "|".join(re.escape(raiz) for raiz in sorted(raices)) or r"(?!)"
    bajo_la_raiz = re.compile(r"(?<![\w.])(?:%s)\s*(?:/\s*|\.joinpath\(\s*)%s|\bjoin\(\s*(?:%s)\s*,\s*%s" % (nombres, ODD, nombres, ODD))
    return [numero for numero, linea in enumerate(fuente.splitlines(), 1) if bajo_la_raiz.search(linea) or RELATIVA_RE.search(linea)]


def test_ninguna_suite_lee_el_odd_del_repo_por_eso_se_pueden_saltar():
    leen = (("con la raíz de Python", 'RAIZ = Path(__file__).resolve().parent.parent\nx = (RAIZ / "ODD" / "tasks").read_text()\n', [2]),
            ("con un nombre derivado", 'AQUI = Path(__file__).parent\nREPO = AQUI.parent\nleer(REPO / "ODD/tasks/x.md")\n', [3]),
            ("en TypeScript", 'const REPO = dirname(fileURLToPath(import.meta.url));\nreadFileSync(join(REPO, "ODD", "x.md"));\n', [2]),
            ("relativa al cwd", 'texto = open("ODD/tasks/x.md").read()\n', [1]),
            ("con Path suelto", 'ruta = Path("ODD") / "x.md"\n', [1]))
    for forma, fuente, lineas in leen:
        fuente = fuente.replace("ODD", "odd")
        assert lineas_que_leen_odd_del_repo(fuente) == lineas, (forma, lineas_que_leen_odd_del_repo(fuente))
    no_leen = (("un temporal", 'RAIZ = Path(__file__).parent\nruta = e.base / "ODD" / "tasks"\n'),
               ("un texto", 'assert "ODD/tasks/" in seccion\n'),
               ("un texto junto a la raíz", 'RAIZ = Path(__file__).parent\nassert not [c for c in leer(RAIZ) if "ODD" in c]\n'),
               ("un argumento junto a la raíz", 'RAIZ = Path(__file__).parent\ncorrer("--enlaces", "ODD/tasks/f.md", cwd=RAIZ)\n'),
               ("otra carpeta", 'RAIZ = Path(__file__).parent\nx = RAIZ / "ODDx"\n'))
    for forma, fuente in no_leen:
        fuente = fuente.replace("ODD", "odd")
        assert lineas_que_leen_odd_del_repo(fuente) == [], (forma, lineas_que_leen_odd_del_repo(fuente))
    listadas = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "--", "*.tests.py", "*.test.ts"], cwd=RAIZ,
                              env={clave: valor for clave, valor in os.environ.items() if not clave.upper().startswith("GIT_")},
                              capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()
    assert "tools/suites.tests.py" in listadas or len(listadas) > 10, listadas
    leen_odd = ["%s:%d" % (ruta, numero) for ruta in listadas
                for numero in lineas_que_leen_odd_del_repo((RAIZ / ruta).read_text(encoding="utf-8"))]
    assert not leen_odd, ("estas suites leen el odd/ del repo, y el pre-commit no las corre en un commit que solo toca odd/: %s"
                          % ", ".join(leen_odd))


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
