import sys

sys.dont_write_bytecode = True

import codecs
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PRE_COMMIT = AQUI / "pre_commit.py"
REGLAS = AQUI / "reglas.py"
SUITE = ("import pathlib, sys\npathlib.Path(__file__).resolve().parents[3].joinpath('corrio').write_text('x')\nprint('ok    una prueba de sql')\n"
         "print('sql: falta PowerShell', file=sys.stderr) if %d == 3 else None\nsys.exit(%d %% 3)\n")
PROBADA = "odd-ws: las reglas pasaron sus pruebas (sql)\n"
CUERPO = "MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gunVTLw7onLRnrq0/IzW7yWR7Qk"
SECRETOS = (".env", "config/.env", ".env.local", ".ENV", "deploy/server.pem", "tls.key", "id_rsa", ".ssh/id_ed25519",
            "credentials.json", "gcp/credentials-prod.json", "Credentials.JSON")
EJEMPLOS = (".env.example", ".env.sample", ".env.template", "config/.ENV.Example", "credentials.example.json",
            "certs/server.sample.pem", "id_rsa.pub")
MARCADORES = ("/home/<usuario>/x", "/Users/$USER/x", "C:\\Users\\%USERNAME%\\x", "/home/{user}/x", "/Users/Shared/x",
              "C:\\Users\\Public\\x", "/api/home/ana/x")
MIB = 1024 * 1024
RUTA_PERSONAL = "copia de C:\\Users\\ana\\Desktop\n"
MEDIR = ("import os, runpy, sys, tracemalloc\n"
         "script = sys.argv[1]\n"
         "sys.path.insert(0, os.path.dirname(script))\n"
         "sys.argv = sys.argv[1:]\n"
         "codigo = None\n"
         "tracemalloc.start()\n"
         "try:\n"
         "    runpy.run_path(script, run_name='__main__')\n"
         "except SystemExit as salida:\n"
         "    codigo = salida.code\n"
         "print('pico=%d codigo=%s' % (tracemalloc.get_traced_memory()[1], codigo), file=sys.stderr)\n")
CARGADOS = ("import os, runpy, sys\n"
            "script = sys.argv[1]\n"
            "sys.path.insert(0, os.path.dirname(script))\n"
            "sys.argv = sys.argv[1:]\n"
            "codigo = None\n"
            "try:\n"
            "    runpy.run_path(script, run_name='__main__')\n"
            "except SystemExit as salida:\n"
            "    codigo = salida.code\n"
            "cargados = ','.join(m for m in ('podar_revision', 'recibo') if m in sys.modules)\n"
            "print('cargados=%s codigo=%s' % (cargados, codigo), file=sys.stderr)\n")
PODAR = AQUI / "podar_revision.py"
TICKET = "tickets/T1-algo"
RONDA = TICKET + "/revision/2026-12-01-rapido"
DE_MEDICION = ("corridas/revisor-sql.comandos.json", "corridas/revisor-sql.lecturas.json", "corridas/revisor-sql.prompt.txt",
               "entrada/app.diff", "entrada/unidad/app.diff")
LO_QUE_QUEDA = ("consolidado.md", "corridas/costo.json", "corridas/revisor-sql.md", "corridas/sub/r.prompt.txt",
                "entrada/app.diff.orig", "entrada/triaje.json", "notas.md", "recibo.json")
DE_MEDICION_EN = ": es material de medición de una revisión"
SOBRANTES = []


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def clave_privada(fin="\n"):
    cuerpo = [(CUERPO * 2)[i * 7:i * 7 + 64] for i in range(4)]
    return fin.join(["-----BEGIN RSA PRIVATE KEY-----", *cuerpo, "-----END RSA PRIVATE KEY-----"]) + fin


def relleno(tamano, linea="una linea de relleno sin nada personal\n"):
    return (linea * (tamano // len(linea) + 1))[:tamano]


class Repo:
    def __init__(self, suite=0, config=True):
        self.suite = suite
        self.config = config

    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="pre-commit-py-test-"))
        try:
            return self._armar()
        except BaseException:
            self.__exit__()
            raise

    def _armar(self):
        for nombre in ("gitconfig-global", "gitconfig-sistema"):
            (self.base / nombre).write_bytes(b"")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=str(self.base / "gitconfig-global"),
                        GIT_CONFIG_SYSTEM=str(self.base / "gitconfig-sistema"), GIT_CONFIG_NOSYSTEM="1")
        self.raiz = self.base / "instancia"
        self.raiz.mkdir()
        self.git("init", "-q")
        for clave, valor in (("user.name", "prueba"), ("user.email", "prueba@example.com"), ("core.autocrlf", "false")):
            self.git("config", clave, valor)
        if self.config:
            (self.raiz / "workspace.config.json").write_text(
                json.dumps({"schema_version": 1, "layers": {"sql": {"extensions": [".sql"]}}}), encoding="utf-8")
            suites = self.raiz / ".claude" / "reglas"
            suites.mkdir(parents=True)
            (suites / "verificar_sql.tests.py").write_text(SUITE % (self.suite, self.suite), encoding="utf-8")
        return self

    def corrio(self):
        marca = self.base / "corrio"
        si = marca.exists()
        marca.unlink(missing_ok=True)
        return si

    def git(self, *args):
        r = subprocess.run(["git", *args], cwd=self.raiz, capture_output=True, env=self.env)
        assert r.returncode == 0, (args, r.stderr.decode("utf-8", "replace"))
        return r

    def poner(self, relativa, contenido):
        ruta = self.raiz / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))

    def stagear(self, relativa, contenido="x\n"):
        self.poner(relativa, contenido)
        self.git("add", "--", relativa)

    def stageados(self):
        return self.git("diff", "--cached", "--name-only").stdout.decode("utf-8").split()

    def correr(self, script=PRE_COMMIT, *args, extra=None):
        r = subprocess.run([sys.executable, str(script), *args, "--raiz", str(self.raiz)], cwd=self.raiz,
                           capture_output=True, env={**self.env, **(extra or {})})
        return tuple([r.returncode] + [crudo.decode("utf-8", "replace").replace("\r\n", "\n") for crudo in (r.stdout, r.stderr)])

    def medir(self):
        r = subprocess.run([sys.executable, "-c", MEDIR, str(PRE_COMMIT), "--raiz", str(self.raiz)], cwd=self.raiz, capture_output=True,
                           env=self.env)
        errores = r.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
        campos = dict(campo.split("=", 1) for campo in errores.strip().splitlines()[-1].split())
        return campos["codigo"], int(campos["pico"]), errores

    def cargados(self):
        r = subprocess.run([sys.executable, "-c", CARGADOS, str(PRE_COMMIT), "--raiz", str(self.raiz)], cwd=self.raiz,
                           capture_output=True, env=self.env)
        errores = r.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
        campos = dict(campo.split("=", 1) for campo in errores.strip().splitlines()[-1].split())
        return campos["codigo"], campos["cargados"], errores

    def podar(self, *args):
        r = subprocess.run([sys.executable, str(PODAR), str(self.raiz / TICKET), *args], cwd=self.raiz, capture_output=True,
                           env=self.env)
        assert r.returncode == 0, (args, r.stdout, r.stderr)
        return r.stdout.decode("utf-8").splitlines()

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_quitar)
        else:
            shutil.rmtree(self.base, onerror=_quitar)
        if self.base.exists():
            SOBRANTES.append(str(self.base))


def test_cada_nombre_de_secreto_stageado_frena_nombra_el_archivo_y_como_sacarlo_del_stage():
    with Repo() as r:
        for nombre in SECRETOS:
            r.stagear(nombre, "TOKEN=abc\n")
            codigo, salida, errores = r.correr()
            assert codigo == 1, (nombre, codigo, salida, errores)
            assert "commit frenado" in errores and f"  {nombre}: " in errores, (nombre, errores)
            assert f"git restore --staged {nombre}\n" in errores and ".example, .sample o .template" in errores, (nombre, errores)
            assert not r.corrio() and r.stageados() == [nombre], (nombre, salida, r.stageados())
            r.git("rm", "-q", "--cached", "--", nombre)
            (r.raiz / nombre).unlink()


def test_las_variantes_de_ejemplo_y_la_clave_publica_pasan_y_las_reglas_corren():
    with Repo() as r:
        for nombre in EJEMPLOS:
            r.stagear(nombre, "TOKEN=<tu-token>\n")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores, (salida, errores)
        assert r.corrio() and salida == PROBADA, "con las pruebas en verde, una sola línea: " + salida


def test_varios_archivos_salen_todos_y_una_ruta_con_espacios_va_entre_comillas():
    with Repo() as r:
        r.stagear("mi carpeta/.env")
        codigo, _, errores = r.correr()
        assert codigo == 1 and "Sácalo del stage" in errores and "git restore --staged 'mi carpeta/.env'\n" in errores, errores
        r.stagear("id_rsa")
        codigo, _, errores = r.correr()
        assert codigo == 1 and "Sácalos del stage" in errores, errores
        assert "git restore --staged 'mi carpeta/.env'\n" in errores and "git restore --staged id_rsa\n" in errores, errores


def test_borrar_un_env_del_repo_no_frena():
    with Repo() as r:
        r.stagear(".env", "A=1\n")
        r.git("commit", "-q", "-m", "base")
        r.git("rm", "-q", "--cached", "--", ".env")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (salida, errores)


def test_una_clave_privada_pegada_en_un_archivo_stageado_frena():
    for fin in ("\n", "\r\n"):
        with Repo() as r:
            r.stagear("notas/servidor.md", "# Acceso" + fin + "Pega esto:" + fin + clave_privada(fin) + "fin" + fin)
            codigo, salida, errores = r.correr()
            assert codigo == 1 and "commit frenado" in errores, (fin, salida, errores)
            assert "  notas/servidor.md: tiene una clave privada pegada" in errores, errores
            assert "git restore --staged notas/servidor.md\n" in errores and "bórrala del archivo" in errores, errores
            assert ".example, .sample o .template" not in errores and not r.corrio(), (salida, errores)


def cuenta_de_servicio(clave):
    return json.dumps({"type": "service_" + "account", "project_id": "demo", "private_key": clave,
                       "client_email": "x@demo.example"}, indent=2) + "\n"


def test_una_cuenta_de_servicio_con_su_clave_privada_frena_y_una_que_solo_la_nombra_no():
    with Repo() as r:
        r.stagear("firebase/admin.json", cuenta_de_servicio(CUERPO))
        r.stagear("firebase/pem.json", cuenta_de_servicio(clave_privada()))
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "commit frenado" in errores and not r.corrio(), (codigo, salida, errores)
        for nombre in ("firebase/admin.json", "firebase/pem.json"):
            assert f"  {nombre}: tiene una clave privada pegada\n" in errores, (nombre, errores)
    with Repo() as r:
        r.stagear("firebase/plantilla.json", cuenta_de_servicio(""))
        r.stagear("doc/firebase.md", 'La credencial trae "type": "service_' + 'account" y su "private_key".\n')
        r.stagear("docs/plantilla-sa.json", cuenta_de_servicio("<PRIVATE_KEY>"))
        r.stagear("docs/pem-sa.json", cuenta_de_servicio("-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"))
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (codigo, salida, errores)


def test_una_clave_de_ejemplo_sin_cuerpo_de_clave_no_frena():
    ejemplos = ("-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"
                "-----BEGIN RSA PRIVATE KEY-----\nMIIEow...\n-----END RSA PRIVATE KEY-----\n"
                "El bloque empieza con -----BEGIN PRIVATE KEY----- y termina con -----END PRIVATE KEY-----.\n")
    with Repo() as r:
        r.stagear("doc/claves.md", ejemplos)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (salida, errores)


def test_una_ruta_personal_avisa_con_archivo_y_linea_sin_frenar():
    texto = ("Instalado en /home/ana/proyecto\n"
             "copia de /Users/beto/Desktop/x.txt\n"
             "ruta C:\\Users\\u\\AppData\\y y otra vez /home/ana/proyecto\n"
             '{"plugin_root": "C:\\\\Users\\\\ana\\\\odd-ws"}\n')
    with Repo() as r:
        r.stagear("notas.md", texto)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (salida, errores)
        assert salida == PROBADA, salida
        assert "aviso" in errores and "no frena el commit" in errores and "<usuario>" in errores, errores
        for linea in ("  notas.md:1: /home/ana/", "  notas.md:2: /Users/beto/", "  notas.md:3: C:\\Users\\u\\",
                      "  notas.md:4: C:\\\\Users\\\\ana\\\\"):
            assert linea + "\n" in errores, (linea, errores)
        assert errores.count("/home/ana/") == 1, errores
        assert r.stageados() == ["notas.md"]


def test_los_marcadores_y_las_carpetas_comunes_no_cuentan_como_ruta_personal():
    with Repo() as r:
        r.stagear("guia.md", "\n".join(MARCADORES) + "\n")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "rutas personales" not in errores and r.corrio(), (salida, errores)


def test_un_archivo_utf16_con_bom_tambien_se_revisa():
    with Repo() as r:
        r.stagear("datos.sql", codecs.BOM_UTF16_LE + "-- de C:\\Users\\ana\\Desktop\n".encode("utf-16-le"))
        codigo, _, errores = r.correr()
        assert codigo == 0 and "  datos.sql:1: C:\\Users\\ana\\\n" in errores, errores


def test_los_archivos_normales_dan_la_misma_salida_que_antes():
    with Repo() as r:
        r.stagear(".env", "A=1\n")
        r.stagear("guia.md", "ruta C:\\Users\\beto\\y\n")
        r.stagear("notas.md", "Pega esto:\n" + clave_privada() + "en /home/ana/x\n")
        r.stagear("utf16.sql", codecs.BOM_UTF16_LE + "-- de /Users/carla/z\n".encode("utf-16-le"))
        codigo, salida, errores = r.correr()
        assert (codigo, salida) == (1, ""), (codigo, salida, errores)
        assert errores == ("pre-commit: aviso, lo stageado trae rutas personales (no frena el commit):\n"
                           "  guia.md:1: C:\\Users\\beto\\\n"
                           "  notas.md:8: /home/ana/\n"
                           "  utf16.sql:1: /Users/carla/\n"
                           "Si no van a propósito, cámbialas por un marcador como <usuario> antes de que salgan de tu máquina.\n"
                           "pre-commit: commit frenado. Esto no debe salir de tu máquina:\n"
                           "  .env: su nombre es de un archivo de secretos (.env, una clave o un credentials*.json)\n"
                           "  notas.md: tiene una clave privada pegada\n"
                           "Sácalos del stage; los archivos siguen en tu disco:\n"
                           "  git restore --staged .env\n"
                           "  git restore --staged notas.md\n"
                           "Si es un ejemplo sin secretos, nómbralo con .example, .sample o .template (como .env.example).\n"
                           "Si la clave no va en el repo, bórrala del archivo y vuelve a stagearlo.\n"), errores


def test_un_archivo_de_mas_de_5_mib_o_binario_solo_se_revisa_por_la_clave_privada_tambien_en_utf16_y_lo_dice():
    with Repo() as r:
        r.stagear("grande.txt", relleno(6 * MIB) + RUTA_PERSONAL)
        r.stagear("imagen.bin", b"\x89PNG\r\n\x1a\n\0\0" + RUTA_PERSONAL.encode("ascii") + bytes(range(256)) * 64)
        r.stagear("limite.txt", relleno(5 * MIB - len(RUTA_PERSONAL)) + RUTA_PERSONAL)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and r.corrio() and "commit frenado" not in errores, (codigo, salida, errores)
        assert "pre-commit: 2 grandes o binarios: solo se buscó la clave privada\n" in errores, errores
        assert "  limite.txt:" in errores, "uno de 5 MiB justos sigue avisando: %s" % errores
        assert "grande.txt:" not in errores and "imagen.bin:" not in errores, errores
    with Repo() as r:
        r.stagear("imagen.bin", bytes(range(256)))
        assert r.correr() == (0, PROBADA, "pre-commit: 1 grande o binario: solo se buscó la clave privada\n"), r.correr()
    texto = relleno(6 * MIB) + clave_privada()
    con_clave = {"grande.txt": texto.encode("utf-8"),
                 "grande-utf16.txt": codecs.BOM_UTF16_LE + texto.encode("utf-16-le"),
                 "datos.bin": b"\0\x01bin" + clave_privada().encode("ascii") + b"\0\x02",
                 "datos-utf16le.bin": b"\0\x01bin" + clave_privada().encode("utf-16-le") + b"\0",
                 "datos-utf16be.bin": b"\0\x01bina" + clave_privada().encode("utf-16-be")}
    with Repo() as r:
        for nombre, contenido in con_clave.items():
            r.stagear(nombre, contenido)
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "commit frenado" in errores and not r.corrio(), (codigo, salida, errores)
        for nombre in con_clave:
            assert f"  {nombre}: tiene una clave privada pegada\n" in errores, (nombre, errores)
        assert "pre-commit: 5 grandes o binarios: solo se buscó la clave privada\n" in errores, errores


def test_una_clave_que_cruza_el_borde_de_un_tramo_tambien_frena():
    clave, ancha = clave_privada().encode("ascii"), clave_privada().encode("utf-16-le")
    bordes = [1 << potencia for potencia in range(16, 23)]
    with Repo() as r:
        for borde in bordes:
            r.stagear("borde-%d.bin" % borde, b"\0" * (borde - len(clave) // 2) + clave + b"\0" * 64)
        r.stagear("borde-utf16.bin", b"\0" * (MIB - len(ancha) // 2 + 1) + ancha + b"\0" * 64)
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "commit frenado" in errores, (codigo, salida, errores)
        for nombre in ["borde-%d.bin" % borde for borde in bordes] + ["borde-utf16.bin"]:
            assert f"  {nombre}: tiene una clave privada pegada\n" in errores, (nombre, errores)


def test_un_archivo_grande_se_lee_por_tramos_sin_cargarlo_entero_en_memoria():
    with Repo() as r:
        r.stagear("enorme.txt", relleno(24 * MIB))
        codigo, pico, errores = r.medir()
        assert codigo == "0", (codigo, errores)
        assert pico < 12 * MIB, "pico de %d bytes: tiene que quedar bajo la mitad del archivo de 24 MiB" % pico
        assert "pre-commit: 1 grande o binario: solo se buscó la clave privada\n" in errores, errores


def frenadas_por_medicion(errores):
    return [linea[2:-len(DE_MEDICION_EN)] for linea in errores.splitlines() if linea.endswith(DE_MEDICION_EN)]


def test_un_diff_de_entrada_de_una_ronda_frena_con_el_remedio_y_las_reglas_no_corren():
    rutas = (RONDA + "/entrada/app.diff", RONDA + "/entrada/unidad/app.diff",
             "tickets/archivo/T0-viejo/revision/2026-11-02-completo-2/entrada/db.diff")
    with Repo() as r:
        for ruta in rutas:
            r.stagear(ruta, "diff --git a/x b/x\n")
        codigo, salida, errores = r.correr()
        assert (codigo, salida) == (1, ""), (codigo, salida, errores)
        assert errores == ("pre-commit: commit frenado. Esto no debe salir de tu máquina:\n"
                           + "".join("  %s%s\n" % (ruta, DE_MEDICION_EN) for ruta in rutas)
                           + "Sácalos del stage; los archivos siguen en tu disco:\n"
                           + "".join("  git restore --staged %s\n" % ruta for ruta in rutas)
                           + "El material de medición (los diffs de entrada/ y el prompt, las lecturas y los comandos de cada "
                             "revisor) no entra al historial: de una revisión se commitea lo que lista podar_revision.py --quedan "
                             "<ronda>, y la poda de /odd-ws:cerrar borra el resto.\n"), errores
        assert r.stageados() == sorted(rutas), r.stageados()


def test_el_prompt_las_lecturas_y_los_comandos_de_un_revisor_frenan():
    with Repo() as r:
        rutas = [RONDA + "/corridas/revisor-sql" + fin for fin in (".comandos.json", ".lecturas.json", ".prompt.txt")]
        for ruta in rutas:
            r.stagear(ruta, "{}\n")
        r.stagear("notas.md", "una nota\n")
        codigo, salida, errores = r.correr()
        assert codigo == 1 and not r.corrio(), (codigo, salida, errores)
        assert frenadas_por_medicion(errores) == rutas, errores
        for ruta in rutas:
            assert "  git restore --staged %s\n" % ruta in errores, (ruta, errores)
        assert "notas.md" not in errores, errores


def test_lo_que_lista_quedan_pasa_y_lo_demas_de_la_ronda_es_justo_lo_que_frena():
    with Repo() as r:
        for relativa in DE_MEDICION + LO_QUE_QUEDA:
            r.poner(RONDA + "/" + relativa, "{}\n")
        quedan = r.podar("--quedan", RONDA.rsplit("/", 1)[1])
        assert quedan == [RONDA + "/" + relativa for relativa in LO_QUE_QUEDA], quedan
        r.git("add", "--", *quedan)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (codigo, salida, errores)
        r.git("add", "--", TICKET)
        codigo, salida, errores = r.correr()
        assert codigo == 1 and not r.corrio(), (codigo, salida, errores)
        assert frenadas_por_medicion(errores) == [RONDA + "/" + relativa for relativa in DE_MEDICION], errores


def test_la_tabla_de_corridas_de_una_ronda_pasa_y_el_prompt_de_la_misma_corrida_frena():
    with Repo() as r:
        r.stagear(RONDA + "/corridas/tabla.json", '{"corridas": [{"nombre": "revisor-sql-r1", "agentId": "a1"}]}\n')
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (codigo, salida, errores)
        r.stagear(RONDA + "/corridas/revisor-sql-r1.prompt.txt", "prompt\n")
        codigo, salida, errores = r.correr()
        assert codigo == 1 and frenadas_por_medicion(errores) == [RONDA + "/corridas/revisor-sql-r1.prompt.txt"], (
            "control positivo", codigo, errores)


def test_una_carpeta_sombra_o_sin_la_forma_de_una_ronda_se_commitea_entera():
    with Repo() as r:
        for carpeta in ("2026-12-01-sombra", "2026-11-18-completo-1", "notas"):
            for relativa in DE_MEDICION + LO_QUE_QUEDA:
                r.stagear("%s/revision/%s/%s" % (TICKET, carpeta, relativa), "{}\n")
        r.stagear(TICKET + "/revision/no-reemitir.md")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (codigo, salida, errores)


def test_la_poda_de_cerrar_pasa_porque_sus_bajas_no_frenan_y_cambiar_lo_commiteado_si():
    with Repo() as r:
        for relativa in DE_MEDICION + LO_QUE_QUEDA:
            r.stagear(RONDA + "/" + relativa, "{}\n")
        r.git("commit", "-q", "-m", "una ronda commiteada entera, como con una version anterior")
        r.stagear(RONDA + "/entrada/app.diff", "diff tapado\n")
        codigo, salida, errores = r.correr()
        assert codigo == 1 and frenadas_por_medicion(errores) == [RONDA + "/entrada/app.diff"], (codigo, salida, errores)
        r.podar("--aplicar")
        r.git("add", "--", ":/" + TICKET + "/revision")
        assert sorted(r.git("diff", "--cached", "--name-only", "--diff-filter=D").stdout.decode("utf-8").split()) == \
            [RONDA + "/" + relativa for relativa in DE_MEDICION], r.git("status", "--porcelain").stdout
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and r.corrio(), (codigo, salida, errores)


def test_un_commit_sin_material_de_una_ronda_no_carga_la_poda_y_sale_como_antes():
    with Repo() as r:
        r.stagear(TICKET + "/CLAUDE.md", "# T1\n")
        r.stagear(TICKET + "/revision.md")
        r.stagear(TICKET + "/revision/no-reemitir.md")
        r.stagear("docs/revision/2026-12-01-rapido/entrada/app.diff")
        assert r.correr()[0] == 0
        codigo, cargados, errores = r.cargados()
        assert (codigo, cargados) == ("0", ""), errores
        r.stagear(RONDA + "/consolidado.md")
        codigo, cargados, errores = r.cargados()
        assert (codigo, cargados) == ("0", "podar_revision,recibo"), "control positivo: una ruta de una ronda carga la poda: %s" % errores


def test_las_pruebas_de_las_reglas_en_verde_son_una_linea_y_en_rojo_se_ven_enteras_con_el_codigo_de_reglas_test():
    entera = "== sql: .claude/reglas/verificar_sql.tests.py\nok    una prueba de sql\nsuites en rojo: sql\n"
    for suite, esperado, dicho in ((0, 0, (PROBADA, "")), (1, 1, (entera, "")), (3, 0, (PROBADA, "sql: falta PowerShell\n"))):
        with Repo(suite=suite) as r:
            r.stagear("a.txt", "cambio\n")
            assert r.correr() == (esperado, *dicho) and r.corrio(), (suite, r.correr())
            assert r.correr(REGLAS, "--test")[0] == esperado and "ok    una prueba de sql" in r.correr(REGLAS, "--test")[1], "suelta sigue contando todo"
    with Repo() as r:
        config = json.loads((r.raiz / "workspace.config.json").read_text(encoding="utf-8"))
        config["layers"].update(js={"extensions": [".js"]}, web={"extensions": [".cs"]})
        r.stagear("workspace.config.json", json.dumps(config))
        r.stagear(".claude/reglas/verificar_js.tests.py", "print('ok    otra')\n")
        assert r.correr() == (0, "sin suite: web\nodd-ws: las reglas pasaron sus pruebas (sql, js)\n", ""), ("la capa sin suite se sigue viendo", r.correr())
    with Repo(config=False) as r:
        r.stagear("a.txt", "cambio\n")
        assert r.correr() == r.correr(REGLAS, "--test") and r.correr()[0] == 2, r.correr()


def test_un_error_interno_dice_que_lo_que_fallo_es_odd_ws_y_que_hacer():
    r = subprocess.run([sys.executable, "-c", "import runpy, sys\nsys.path.insert(0, %r)\nimport pre_commit as p\nsys.argv = [%r, '--raiz', 'x']\n"
                        "import argparse\nargparse.ArgumentParser.parse_args = lambda *_: 1 / 0\nrunpy.run_path(%r, run_name='__main__')"
                        % (str(AQUI), str(PRE_COMMIT), str(PRE_COMMIT))], capture_output=True)
    error = r.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
    assert r.returncode == 2 and error == ("pre-commit: commit frenado. Lo que falló es odd-ws (division by zero), no lo que ibas a commitear.\n"
                                           "Corre /odd-ws:doctor y repite el commit. Si vuelve a fallar, actualiza odd-ws; si sigue, repórtalo con ese error.\n"), (r.returncode, error)


MODULO = ".claude/reglas/verificar_sql.py"
CALIBRACION = ".claude/registro/calibracion.json"
LINEA_BASE = ".claude/registro/linea-base.json"
REGLAS_SQL = """def regla(id_, modo):
    def verificar(ctx):
        return [{"id": id_, "modo": modo, "linea": n, "mensaje": "sin " + id_} for n, t in ctx["agregadas"] if id_ in t]
    return type("Regla", (), {"id": id_, "sembrado": "usa " + id_, "verificar": staticmethod(verificar)})


REGLAS = tuple(regla(id_, "aviso" if id_ == "SQL-06" else "bloqueo") for id_ in %r)


def verificar(ctx):
    return [h for r in REGLAS for h in r.verificar(ctx)]
"""


def reglas_sql(*numeros, nota=""):
    return REGLAS_SQL % (tuple("SQL-0%d" % n for n in numeros),) + (nota and "# %s\n" % nota)


def con_reglas_calibradas(r, modulo):
    sys.path.insert(0, str(AQUI))
    from odd_ws import calibracion, linea_base
    r.poner("workspace.config.json", json.dumps({"schema_version": 1, "repos": {"db": {}}, "layers": {"sql": {"extensions": [".sql"], "repos": ["db"]}}}))
    r.poner("workspace.local.json", json.dumps({"repos": {"db": {"path": str(r.base / "codigo")}}}))
    (r.base / "codigo").mkdir(exist_ok=True)
    r.poner(MODULO, modulo)
    corpus = {"repo": "db", "commit": None, "ruta": "."}
    reglas = {id_: {"huella": calibracion.huella(modulo.encode("utf-8")), "atrapa_su_sembrado": True, "aciertos": n, "aciertos_en_bloqueo": n,
                    "archivos_del_corpus": 3, "corpus": corpus, "fecha": "2026-12-01"}
              for id_, n in (("SQL-01", 0), ("SQL-02", 2), ("SQL-03", 1), ("SQL-04", 0), ("SQL-05", 0), ("SQL-06", 0))}
    calibracion.escribir(str(r.raiz), {"sql": reglas})
    linea_base.escribir(str(r.raiz), {"sql": {"SQL-03": {"calibracion": calibracion.huella_de_la_regla(reglas["SQL-03"]), "corpus": corpus,
                                                          "ignora_mayusculas": False, "entradas": [{"ruta": "a.sql", "fragmento": "x", "conteo": 1}]}}})


MATRIZ = ".claude/reglas/matriz.csv"
SKILL = ".claude/skills/capa-sql/SKILL.md"
CONFIG = "workspace.config.json"
DESCUADRA = "pre-commit: commit frenado. Este commit descuadra la matriz de reglas:"
SIN_LA_PRIMERA = "SQL-01: no aparece en REGLAS de " + MODULO
EVIDENCIA = ".claude/reglas/evidencia.md"
DISPUTAS = ".claude/registro/disputas/"
APAGA_UNA = re.compile(r"pre-commit: odd-ws no frena el commit, pero con él (\S+) deja de frenar y solo avisa, para todo el equipo: (.*)\.")
APAGA_VARIAS = "pre-commit: odd-ws no frena el commit, pero con él estas reglas dejan de frenar y solo avisan, para todo el equipo:"
UNA_DE_VARIAS = re.compile(r"  (\S+): (.*)\.")
PIERDE = re.compile(r"pre-commit: commit frenado\. Este commit pierde (?:una regla|reglas) del equipo: (.*)")
NO_SE_PUDO = "pre-commit: aviso, no se pudo ver qué les hace este commit a las reglas ("


def escribir_matriz(r, *reglas, lineas=None):
    r.poner(MATRIZ, "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n" + "".join(
        "%s,sesion:2026-12-25,CE,%s,,,sin %s,pasó con %s\n" % (id_, destino, que, que) for id_, destino, que in reglas))
    r.poner(EVIDENCIA, "# Evidencia\n" + "".join("\n%s: %s rompió algo.\n" % (id_, que) for id_, destino, que in reglas if destino != "descarte"))


def chequeos(*numeros):
    return [("SQL-0%d" % n, "chequeo", "cosa %d" % n) for n in numeros]


def con_todo(r, *numeros, base=True):
    con_reglas_calibradas(r, reglas_sql(*numeros))
    config = json.loads((r.raiz / CONFIG).read_text(encoding="utf-8"))
    config["layers"]["sql"]["rule_prefix"] = "SQL"
    r.poner(CONFIG, json.dumps(config))
    r.poner(".gitignore", "workspace.local.json\n")
    r.poner(DISPUTAS + "SQL-05.md", "Abre: Ana\n")
    escribir_matriz(r, *chequeos(*numeros))
    if base:
        guardar(r)


def recalibrar(r, cambiar):
    datos = json.loads((r.raiz / CALIBRACION).read_text(encoding="utf-8"))
    cambiar(datos["capas"]["sql"])
    r.poner(CALIBRACION, json.dumps(datos))


def las_apagadas(r):
    r.git("add", "-A")
    codigo, salida, errores = r.correr()
    lineas = errores.splitlines()
    assert codigo == 0 and r.corrio() and "Traceback" not in errores, (codigo, salida, errores)
    linea = [linea for linea in salida.splitlines() if not linea.startswith("sin suite: ")]
    assert linea == [PROBADA.rstrip("\n")], (salida, errores)
    if not lineas:
        return [], errores
    una = APAGA_UNA.fullmatch(lineas[0])
    dichas = [una] if una else [UNA_DE_VARIAS.fullmatch(linea) for linea in lineas[1:] if linea.startswith("  ")]
    assert (una or lineas[0] == APAGA_VARIAS) and all(dichas) and all(linea.startswith("Para que ") for linea in lineas[(1 if una else 1 + len(dichas)):]), errores
    return [dicha.group(1) for dicha in dichas], errores


def test_cada_forma_de_apagar_una_regla_la_nombra_con_su_motivo_y_no_frena():
    def con_otro_repo(reglas):
        for regla in reglas.values():
            regla["corpus"]["repo"] = "web"

    cambiado = reglas_sql(1, 2, 3, 4, 5, 6, nota="cambió un mensaje").replace("\n", "\r\n")
    casos = ((lambda r: r.poner(MODULO, cambiado), ["SQL-01", "SQL-03", "SQL-04"], "cambió su código y falta probarla otra vez"),
             (lambda r: r.poner(DISPUTAS + "SQL-01.md", "x\n"), ["SQL-01"], "alguien anotó que se equivoca, en .claude/registro/disputas/SQL-01.md"),
             (lambda r: recalibrar(r, lambda reglas: reglas["SQL-04"].update(aciertos=1, aciertos_en_bloqueo=1)), ["SQL-04"],
              "salta en 1 lugar con código que nadie corrigió ni aceptó"),
             (lambda r: recalibrar(r, con_otro_repo), ["SQL-03"], "el código viejo que se aceptó es de otra prueba y falta probarla otra vez"),
             (lambda r: recalibrar(r, lambda reglas: reglas.pop("SQL-04")), ["SQL-04"], "falta probarla contra el proyecto"),
             (lambda r: (r.raiz / LINEA_BASE).unlink(), ["SQL-03"], "salta en 1 lugar con código que nadie corrigió ni aceptó"),
             (lambda r: r.poner(CALIBRACION, "{roto"), ["SQL-01", "SQL-03", "SQL-04"], "no se puede leer .claude/registro/calibracion.json"))
    with Repo() as r:
        con_todo(r, 1, 2, 3, 4, 5, 6)
        for apagar, ids, motivo in casos:
            apagar(r)
            dichas, errores = las_apagadas(r)
            assert dichas == ids and motivo in errores and not any(id_ in errores for id_ in ("SQL-02", "SQL-06")), (ids, motivo, errores)
            assert "lo de arriba" not in errores and "corregir los" not in errores and "--calibrar" not in errores and "reglas.py" not in errores, errores
            r.git("reset", "-q", "--hard")
        r.poner(MODULO, cambiado)
        _, errores = las_apagadas(r)
        assert errores.splitlines()[-1] == "Para que frenen, corre /odd-ws:doctor y acepta que las pruebe otra vez.", errores
        r.poner(DISPUTAS + "SQL-01.md", "x\n")
        _, errores = las_apagadas(r)
        assert "\n  SQL-01: alguien anotó que se equivoca, en " in errores and "\n  SQL-03: cambió su código" in errores, errores
        assert errores.splitlines()[-2:] == ["Para que SQL-01 frene, corre /odd-ws:doctor.",
                                             "Para que SQL-03, SQL-04 frenen, corre /odd-ws:doctor y acepta que las pruebe otra vez."], errores
        (r.raiz / DISPUTAS / "SQL-01.md").unlink()
        guardar(r, "cambia el módulo sin calibrar")
        r.poner("otro.md", "x\n")
        assert las_apagadas(r)[0] == [], "ya no bloqueaban en HEAD: el doctor lo sigue diciendo"


def test_no_dice_que_se_apaga_lo_que_se_retira_lo_que_se_calibra_ni_lo_que_no_va_en_el_commit():
    with Repo() as r:
        con_todo(r, 1, 3, 4, base=False)
        assert las_apagadas(r)[0] == [], "en el primer commit no bloqueaba nada"
        guardar(r)
        r.poner("otro.md", "x\n")
        assert las_apagadas(r)[0] == [], "no toca reglas"
        nuevo = reglas_sql(1, 3, nota="se retiró la cuarta")
        r.poner(MODULO, nuevo)
        r.git("reset", "-q")
        r.git("add", "otro.md")
        assert r.correr()[2] == "", "el módulo cambió en el disco, pero no va en este commit"
        escribir_matriz(r, *chequeos(1, 3), ("SQL-04", "descarte", "cosa 4"))
        assert las_apagadas(r)[0] == ["SQL-01", "SQL-03"], "la retirada no, pero apaga a las otras"
        con_reglas_calibradas(r, nuevo)
        r.git("reset", "-q", "--", CALIBRACION, LINEA_BASE)
        r.git("add", MODULO, MATRIZ, EVIDENCIA)
        assert "\n  SQL-01: " in r.correr()[2] and "\n  SQL-03: " in r.correr()[2], "calibrada en el disco, pero el commit no la lleva"
        r.poner(CONFIG, r.git("show", "HEAD:" + CONFIG).stdout)
        assert las_apagadas(r)[0] == [], "con la calibración nueva en el mismo commit"


def test_una_regla_que_cambia_de_id_se_sigue_y_solo_se_nombra_si_quedo_apagada():
    with Repo() as r:
        con_todo(r, 1)
        r.poner(MODULO, reglas_sql(3))
        escribir_matriz(r, ("SQL-03", "chequeo", "cosa 1"))
        recalibrar(r, lambda reglas: reglas.update({"SQL-03": dict(reglas["SQL-01"])}))
        assert las_apagadas(r)[0] == ["SQL-03"], "pasó de SQL-01 a SQL-03 y nadie la calibró"
        con_reglas_calibradas(r, reglas_sql(3))
        config = json.loads((r.raiz / CONFIG).read_text(encoding="utf-8"))
        config["layers"]["sql"]["rule_prefix"] = "SQL"
        r.poner(CONFIG, json.dumps(config))
        assert las_apagadas(r)[0] == [], "calibrada con su id nuevo"


def test_lo_que_se_apaga_en_un_merge_se_dice_aunque_venga_del_otro_lado():
    with Repo() as r:
        con_todo(r, 1, 4)
        en_dos_ramas(r, lambda: (con_todo(r, 1, 4, 6, base=False), r.poner(DISPUTAS + "SQL-01.md", "x\n"), r.poner("a.md", "a\n")),
                     lambda: r.poner("b.md", "b\n"))
        assert las_apagadas(r)[0] == ["SQL-01"], "la disputa llegó de la otra rama"
        guardar(r, "merge")
        en_dos_ramas(r, lambda: r.poner("c.md", "c\n"), lambda: r.poner(DISPUTAS + "SQL-04.md", "x\n"))
        assert las_apagadas(r)[0] == [], "SQL-01 estaba apagada en los dos lados, y SQL-04 la apagó mi rama en un commit de antes"


def test_una_regla_de_un_paquete_que_deja_de_bloquear_tambien_se_nombra():
    from odd_ws import calibracion, paquetes

    def lock(r, letra):
        uno = paquetes.Paquete("acme", "sql", "ACME", "https://example.com/acme.git", "v1", "a" * 40, "sha256:" + letra * 64)
        r.poner(paquetes.LOCK, json.dumps(paquetes.datos_del_lock({"acme": uno})))

    with Repo() as r:
        con_todo(r, 1, base=False)
        lock(r, "b")
        guardadas = calibracion.cargar(str(r.raiz))
        calibracion.escribir(str(r.raiz), guardadas.capas, {"sql": {"acme": {"ACME-01": dict(guardadas.capas["sql"]["SQL-01"], huella="sha256:" + "b" * 64)}}})
        guardar(r)
        for cambiar, dichas in ((lambda: r.poner(DISPUTAS + "ACME-01.md", "x\n"), ["ACME-01"]), (lambda: lock(r, "c"), ["ACME-01"]),
                                (lambda: (r.raiz / paquetes.LOCK).unlink(), [])):
            cambiar()
            assert las_apagadas(r)[0] == dichas, r.correr()
            r.git("reset", "-q", "--hard")
        r.poner(paquetes.LOCK, "{roto")
        guardar(r, "un lock roto que entró sin pasar por aquí")
        lock(r, "b")
        assert las_apagadas(r)[0] == [], "arreglarlo no dice nada"


def test_lo_que_no_se_puede_leer_no_frena_el_commit_y_lo_dice():
    with Repo() as r:
        con_todo(r, 1)
        r.poner(MODULO, reglas_sql(1, nota="cambiada"))
        r.poner("workspace.local.json", "{roto")
        r.git("add", "-A")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and r.corrio() and errores.startswith(NO_SE_PUDO) and len(errores.splitlines()) == 1, (codigo, salida, errores)
        assert errores.endswith("); no frena el commit\n"), errores


def en_dos_ramas(r, la_otra, la_mia):
    principal = r.git("rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip()
    otra = "otra-%s" % r.git("rev-parse", "--short", "HEAD").stdout.decode().strip()
    r.git("checkout", "-q", "-b", otra)
    la_otra()
    guardar(r, "la otra")
    r.git("checkout", "-q", principal)
    la_mia()
    guardar(r, "la mía")
    subprocess.run(["git", "merge", "-q", "--no-commit", "--no-ff", otra], cwd=r.raiz, capture_output=True, env=r.env)
    return otra


def pierde(r, *dichas):
    r.git("add", "-A")
    codigo, _, errores = r.correr()
    lineas = errores.splitlines()
    encontrada = PIERDE.fullmatch(lineas[0]) if lineas else None
    assert codigo == 1 and encontrada and encontrada.group(1) == ", ".join(dichas) and "Traceback" not in errores, (dichas, codigo, errores)
    for dice in ("git show HEAD:./" + MATRIZ, "git reset --soft HEAD~1", "`descarte`", "id siguiente", "una capa entera"):
        assert dice in errores, (dice, errores)
    return errores


def test_un_commit_que_pierde_una_regla_frena_la_nombra_y_dice_como_recuperarla():
    with Repo() as r:
        con_todo(r, 1, 3)
        r.poner(MODULO, reglas_sql(1))
        escribir_matriz(r, *chequeos(1))
        pierde(r, "SQL-03 («sin cosa 3»)")
        r.git("reset", "-q", "--hard")
        escribir_matriz(r, *chequeos(1), ("SQL-03", "chequeo", "otra cosa"))
        pierde(r, "SQL-03 («sin cosa 3»)")
        r.poner(MODULO, reglas_sql(6))
        escribir_matriz(r, ("SQL-06", "chequeo", "algo nuevo"))
        pierde(r, "SQL-01 («sin cosa 1»)", "SQL-03 («sin cosa 3»)")


def test_en_un_merge_tambien_frena_la_que_se_pierde_de_la_otra_rama():
    with Repo() as r:
        con_todo(r, 1)

        def otra_regla(numeros, *reglas):
            r.poner(MODULO, reglas_sql(*numeros))
            escribir_matriz(r, *chequeos(1), *reglas)

        en_dos_ramas(r, lambda: otra_regla((1, 3), ("SQL-03", "chequeo", "eval")), lambda: otra_regla((1, 3), ("SQL-03", "chequeo", "exec")))
        otra_regla((1, 3), ("SQL-03", "chequeo", "exec"))
        r.git("add", "-A")
        assert r.stageados() == [], "control: lo que va es igual a HEAD"
        codigo, _, errores = r.correr()
        assert codigo == 1 and PIERDE.fullmatch(errores.splitlines()[0]).group(1) == "SQL-03 («sin eval»)" and "git show MERGE_HEAD:./" + MATRIZ in errores, (codigo, errores)
        otra_regla((1, 3), ("SQL-03", "chequeo", "eval"))
        pierde(r, "SQL-03 («sin exec»)")
        otra_regla((1, 3, 4), ("SQL-03", "chequeo", "eval"), ("SQL-04", "chequeo", "exec"))
        r.git("add", "-A")
        assert r.correr()[0] == 0, "la mía pasó a SQL-04 y queda la del compañero: %s" % r.correr()[2]


def test_que_quede_su_linea_de_evidencia_sin_su_fila_no_salva_a_una_regla():
    with Repo() as r:
        con_todo(r, 1, 3)
        completa = (r.raiz / EVIDENCIA).read_text(encoding="utf-8")
        r.poner(MODULO, reglas_sql(1))
        escribir_matriz(r, *chequeos(1))
        r.poner(EVIDENCIA, completa)
        pierde(r, "SQL-03 («sin cosa 3»)")
    with Repo() as r:
        con_todo(r, 1)

        def otra_regla(que):
            r.poner(MODULO, reglas_sql(1, 3))
            escribir_matriz(r, *chequeos(1), ("SQL-03", "chequeo", que))

        en_dos_ramas(r, lambda: otra_regla("eval"), lambda: otra_regla("exec"))
        for queda, se_pierde in (("exec", "eval"), ("eval", "exec")):
            otra_regla(queda)
            r.poner(EVIDENCIA, "# Evidencia\n\nSQL-01: cosa 1 rompió algo.\n\nSQL-03: exec rompió algo.\nSQL-03: eval rompió algo.\n")
            r.git("add", "-A")
            codigo, _, errores = r.correr()
            assert codigo == 1 and PIERDE.fullmatch(errores.splitlines()[0]).group(1) == "SQL-03 («sin %s»)" % se_pierde, (queda, codigo, errores)


def no_frena(r, motivo):
    r.git("add", "-A")
    codigo, _, errores = r.correr()
    assert codigo == 0 and "Traceback" not in errores and NO_SE_PUDO not in errores, (motivo, codigo, errores)
    return errores


def test_quitar_una_regla_que_estaba_dos_veces_con_dos_id_no_frena():
    with Repo() as r:
        con_todo(r, 1, 3, base=False)
        escribir_matriz(r, *chequeos(1), ("SQL-03", "chequeo", "cosa 1"))
        guardar(r)
        r.poner(MODULO, reglas_sql(1))
        escribir_matriz(r, *chequeos(1))
        no_frena(r, "queda la otra, con el mismo resumen, motivo y evidencia")


def test_mejorar_la_redaccion_no_frena_se_escriba_como_se_escriba_la_evidencia():
    for forma in ("%s: %s rompió algo.", "- **%s** — %s rompió algo.", "* `%s`: %s rompió algo.", "**%s:** %s rompió algo.", "### %s, %s rompió algo.", "| %s | %s rompió algo. |"):
        with Repo() as r:
            con_todo(r, 1, 3, base=False)
            r.poner(EVIDENCIA, "# Evidencia\n\n" + "\n".join(forma % (id_, que) for id_, _, que in chequeos(1, 3)) + "\n")
            guardar(r)
            r.poner(MATRIZ, (r.raiz / MATRIZ).read_text(encoding="utf-8").replace("sin cosa 1,pasó con cosa 1", "no uses la uno,rompió el pago"))
            no_frena(r, forma)
            r.git("reset", "-q", "--hard")
            r.poner(MODULO, reglas_sql(1))
            r.poner(MATRIZ, "".join(linea for linea in (r.raiz / MATRIZ).read_text(encoding="utf-8").splitlines(True) if not linea.startswith("SQL-03,")))
            pierde(r, "SQL-03 («sin cosa 3»)")


def con_un_motivo_repetido(r, *reglas):
    escribir_matriz(r, *reglas)
    r.poner(MATRIZ, re.sub("pasó con [^,]*\n", "(a) no es determinista\n", (r.raiz / MATRIZ).read_text(encoding="utf-8")))


def test_un_motivo_repetido_no_salva_a_la_que_se_pierde_ni_frena_a_la_que_sigue():
    def quitar(r):
        r.poner(MODULO, reglas_sql(1))
        con_un_motivo_repetido(r, *chequeos(1))

    with Repo() as r:
        con_todo(r, 1, 3, base=False)
        con_un_motivo_repetido(r, *chequeos(1, 3))
        guardar(r)
        quitar(r)
        pierde(r, "SQL-03 («sin cosa 3»)")
        r.git("reset", "-q", "--hard")
        con_un_motivo_repetido(r, *chequeos(1), ("SQL-03", "chequeo", "otra redacción"))
        no_frena(r, "mismo ID y mismo motivo, con otro resumen y otra evidencia")
        r.git("reset", "-q", "--hard")
        en_dos_ramas(r, lambda: quitar(r), lambda: r.poner("b.md", "b\n"))
        dicho = no_frena(r, "la quitó la otra rama, aunque su motivo siga en otras")
        assert "\n  SQL-03: su código ya no está o no carga.\n" in dicho, dicho
    with Repo() as r:
        con_todo(r, 1, 4, base=False)
        con_un_motivo_repetido(r, *chequeos(1, 4))
        guardar(r)

        def con_la_suya(que):
            r.poner(MODULO, reglas_sql(1, 3, 4))
            con_un_motivo_repetido(r, *chequeos(1, 4), ("SQL-03", "chequeo", que))

        en_dos_ramas(r, lambda: con_la_suya("eval"), lambda: con_la_suya("exec"))
        con_la_suya("exec")
        r.git("add", "-A")
        codigo, _, errores = r.correr()
        assert codigo == 1 and PIERDE.fullmatch(errores.splitlines()[0]).group(1) == "SQL-03 («sin eval»)", (codigo, errores)


def test_en_un_merge_no_frena_la_que_uno_de_los_dos_lados_ya_habia_quitado():
    for la_quita_la_otra in (True, False):
        with Repo() as r:
            con_todo(r, 1, 3)

            def quitar():
                r.poner(MODULO, reglas_sql(1))
                escribir_matriz(r, *chequeos(1))

            lados = [quitar, lambda: r.poner("b.md", "b\n")]
            en_dos_ramas(r, *(lados if la_quita_la_otra else reversed(lados)))
            assert MATRIZ not in r.stageados() or la_quita_la_otra
            codigo, _, errores = r.correr()
            assert codigo == 0 and PIERDE.search(errores) is None, (la_quita_la_otra, codigo, errores)
            assert ("SQL-03" in errores) == la_quita_la_otra, "si aquí bloqueaba, dice que se va: %s" % errores


def test_lo_que_no_pierde_una_regla_no_frena():
    def matriz_de(r):
        return (r.raiz / MATRIZ).read_text(encoding="utf-8")

    def con_comillas(r):
        r.poner(MATRIZ, "".join(",".join('"%s"' % campo for campo in linea.split(",")) + "\r\n" for linea in matriz_de(r).splitlines()))

    def otro_prefijo(r):
        r.poner(CONFIG, (r.raiz / CONFIG).read_text(encoding="utf-8").replace('"SQL"', '"BD"'))
        for relativa in (MODULO, MATRIZ, EVIDENCIA):
            r.poner(relativa, (r.raiz / relativa).read_text(encoding="utf-8").replace("SQL-", "BD-"))

    def quitar_la_retirada(r):
        r.poner(MATRIZ, "".join(linea for linea in matriz_de(r).splitlines(True) if not linea.startswith("SQL-02,")))

    def sin_reglas(r):
        (r.raiz / MATRIZ).unlink()

    casos = (("con las comillas de Excel", con_comillas),
             ("otro rule_prefix", otro_prefijo),
             ("la matriz entera ya no está", sin_reglas),
             ("la corregida cambia su resumen", lambda r: r.poner(MATRIZ, matriz_de(r).replace("sin cosa 1", "usa otra cosa"))),
             ("cambian su resumen y su evidencia, y queda su motivo", lambda r: (r.poner(MATRIZ, matriz_de(r).replace("sin cosa 1", "usa otra cosa")),
                                                                                 r.poner(EVIDENCIA, "SQL-01: otra nota.\nSQL-03: cosa 3 rompió algo.\n"))),
             ("mejor redactada: cambian su resumen y su motivo", lambda r: r.poner(MATRIZ, matriz_de(r).replace("sin cosa 1,pasó con cosa 1", "no uses la uno,rompió el pago"))),
             ("retirada", lambda r: (r.poner(MODULO, reglas_sql(1)), escribir_matriz(r, *chequeos(1), ("SQL-02", "descarte", "cosa 2"), ("SQL-03", "descarte", "otras palabras")))),
             ("una que ya estaba retirada", quitar_la_retirada))
    with Repo() as r:
        con_todo(r, 1, 3, base=False)
        escribir_matriz(r, *chequeos(1), ("SQL-02", "descarte", "cosa 2"), *chequeos(3))
        guardar(r)
        for caso, cambiar in casos:
            cambiar(r)
            r.git("add", "-A")
            codigo, _, errores = r.correr()
            assert codigo == 0 and "Traceback" not in errores and NO_SE_PUDO not in errores, (caso, codigo, errores)
            assert caso != "retirada" or "SQL-03" not in errores, "retirada con otras palabras, tampoco dice que dejó de bloquear: %s" % errores
            r.git("reset", "-q", "--hard")


def test_arreglar_una_matriz_que_ya_traia_dos_veces_un_id_no_frena():
    for sucia, primero_la_mia in (("%s%s", True), ("%s%s", False), ("<<<<<<< HEAD\n%s=======\n%s>>>>>>> otra\n", True)):
        with Repo() as r:
            con_todo(r, 1, 3, base=False)
            sana, de_ella = (r.raiz / MATRIZ).read_text(encoding="utf-8"), "SQL-03,sesion:2026-12-25,CE,chequeo,,,otra regla,de otro\n"
            comienzo, mia = sana[:sana.index("SQL-03,")], sana[sana.index("SQL-03,"):]
            r.poner(MATRIZ, comienzo + sucia % ((mia, de_ella) if primero_la_mia else (de_ella, mia)))
            evidencia = (r.raiz / EVIDENCIA).read_text(encoding="utf-8")
            r.poner(EVIDENCIA, evidencia.replace("cosa 3 rompió algo", "lo de otro"))
            guardar(r, "un choque que entró sin pasar por aquí")
            r.poner("otro.md", "x\n")
            pasa(r, "un commit que no toca las reglas")
            r.poner(MATRIZ, sana)
            r.poner(EVIDENCIA, evidencia)
            r.git("add", "-A")
            codigo, _, errores = r.correr()
            assert codigo == 0 and not errores, (sucia, codigo, errores)


def con_matriz(r, base=True):
    r.poner(CONFIG, json.dumps({"schema_version": 1, "layers": {"sql": {"extensions": [".sql"], "rule_prefix": "SQL"}}}))
    r.poner(MODULO, reglas_sql(1, 3))
    r.poner(SKILL, "# sql\n\n<!-- no-negociables -->\nSQL-04: nombra el índice\n<!-- /no-negociables -->\n")
    r.poner(MATRIZ, "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n" + "".join(
        "%s,memoria:x,CE,%s,,,regla,%s\n" % fila for fila in (("SQL-01", "chequeo", "porque"), ("SQL-02", "descarte", "reemplazada por SQL-03"),
                                                              ("SQL-03", "chequeo", "porque"), ("SQL-04", "pasiva", "(a) nadie lo mide"))))
    if base:
        guardar(r)


def guardar(r, mensaje="base"):
    r.git("add", "-A")
    r.git("commit", "-q", "--no-verify", "-m", mensaje)


def agregar(r, relativa, texto):
    r.poner(relativa, (r.raiz / relativa).read_text(encoding="utf-8") + texto)


def frena(r, *dice):
    codigo, salida, errores = r.correr()
    lineas = errores.splitlines()
    assert codigo == 1 and lineas[:1 + len(dice)] == [DESCUADRA, *("  " + linea for linea in dice)] and len(lineas) == 2 + len(dice), (dice, codigo, errores)
    assert "no corre, aunque la matriz la liste" in lineas[-1] and "`descarte`" in lineas[-1], errores


def pasa(r, motivo):
    codigo, salida, errores = r.correr()
    assert (codigo, errores) == (0, ""), (motivo, codigo, errores)


def test_un_commit_que_deja_una_regla_sin_correr_frena_aunque_las_suites_pasen():
    def renombrar(r):
        r.poner(CONFIG, json.dumps({"schema_version": 1, "layers": {"tsql": {"extensions": [".sql"], "rule_prefix": "SQL"}}}))

    def sin_modulo(r):
        (r.raiz / MODULO).unlink()
        (r.raiz / MODULO.replace(".py", ".tests.py")).unlink()

    casos = ((sin_modulo, ["SQL-01, SQL-03: %s no existe" % MODULO]),
             (lambda r: r.poner(MODULO, reglas_sql(3, nota='un merge perdió la línea REGLAS += de "SQL-01"')), [SIN_LA_PRIMERA]),
             (lambda r: r.poner(SKILL, (r.raiz / SKILL).read_text(encoding="utf-8").replace("<!-- /no-negociables -->", "")),
              ["SQL-04: en %s el bloque <!-- no-negociables --> no se cierra con <!-- /no-negociables -->" % SKILL]),
             (renombrar, ["SQL-01, SQL-03: .claude/reglas/verificar_tsql.py no existe", "SQL-04: .claude/skills/capa-tsql/SKILL.md no existe"]),
             (lambda r: agregar(r, MATRIZ, "SQL-03,memoria:y,CE,evidencia,,,otra,porque\n"), ["fila 6: id duplicado 'SQL-03' (ya en fila 4)"]),
             (lambda r: agregar(r, MATRIZ, "SQL-05,memoria:y,CE,chequeo,,,otra,porque\n"), ["SQL-05: no aparece en REGLAS de " + MODULO]))
    with Repo() as r:
        con_matriz(r)
        for romper, dice in casos:
            romper(r)
            r.git("add", "-A")
            frena(r, *dice)
            r.git("reset", "-q", "--hard")


def test_lo_que_ya_estaba_mal_no_frena_un_commit_que_antes_pasaba():
    with Repo() as r:
        con_matriz(r)
        r.poner(MODULO, reglas_sql(3))
        agregar(r, MATRIZ, "SQL-9,memoria:y,CE\n")
        guardar(r, "se rompió hace meses")
        r.stagear("otro.md")
        pasa(r, "un commit que no toca las reglas")
        agregar(r, MODULO, "# un comentario\n")
        r.poner(MATRIZ, (r.raiz / MATRIZ).read_text(encoding="utf-8").replace("SQL-01,memoria:x,CE,chequeo,,,regla", "SQL-01,memoria:x,CE,chequeo,,,otro texto"))
        r.poner(MATRIZ, (r.raiz / MATRIZ).read_text(encoding="utf-8").replace("motivo\n", "motivo\nSQL-08,memoria:y,CE,descarte,,,otra,sobra\n"))
        r.git("add", "-A")
        pasa(r, "toca el módulo, la fila de la regla que ya no corría y corre la fila rota un lugar")
        r.poner(MODULO, reglas_sql(1))
        r.git("add", "-A")
        frena(r, "SQL-03: no aparece en REGLAS de " + MODULO)


def test_una_regla_retirada_que_se_queda_sin_su_reemplazo_no_frena_porque_no_corre():
    with Repo() as r:
        con_matriz(r)
        r.poner(MODULO, reglas_sql(1))
        r.poner(MATRIZ, "".join(linea for linea in (r.raiz / MATRIZ).read_text(encoding="utf-8").splitlines(True) if not linea.startswith("SQL-03,")))
        r.git("add", "-A")
        pasa(r, "SQL-02 dice «reemplazada por SQL-03», que ya no está")


def test_mira_lo_que_lleva_el_commit_y_no_lo_que_quedo_en_el_disco():
    with Repo() as r:
        con_matriz(r)
        r.poner(MODULO, reglas_sql(3))
        r.stagear(SKILL.replace("capa-sql", "otra"))
        pasa(r, "el módulo cambió solo en el disco")
        r.poner(MODULO, reglas_sql(1, 3, 5))
        agregar(r, MATRIZ, "SQL-05,memoria:y,CE,chequeo,,,otra,porque\n")
        r.git("add", MATRIZ)
        frena(r, "SQL-05: no aparece en REGLAS de " + MODULO)
        r.git("add", MODULO)
        pasa(r, "con el módulo adentro, corre")


def test_en_un_merge_frena_lo_que_se_perdio_y_no_lo_que_ya_estaba_mal_en_la_otra_rama():
    with Repo() as r:
        con_matriz(r)
        principal = r.git("rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip()
        r.git("checkout", "-q", "-b", "otra")
        agregar(r, MATRIZ, "SQL-05,memoria:y,CE,chequeo,,,sin su regla,porque\nSQL-06,memoria:y,CE,chequeo,,,con su regla,porque\n")
        r.poner(MODULO, reglas_sql(1, 3, 6))
        guardar(r, "la otra")
        r.git("checkout", "-q", principal)
        r.stagear("otro.md")
        guardar(r, "la principal")
        r.git("merge", "-q", "--no-commit", "--no-ff", "otra")
        pasa(r, "SQL-05 ya no corría en la otra")
        r.poner(MODULO, reglas_sql(3))
        r.git("add", "-A")
        frena(r, "SQL-01, SQL-06: no aparece en REGLAS de " + MODULO)


def test_si_no_se_puede_saber_que_una_regla_deja_de_correr_no_frena():
    a_mano = "def verificar(ctx):\n    return []\n"
    with Repo() as r:
        con_matriz(r)
        for modulo in ("import no_existe_aqui\n", a_mano, "REGLAS = ()\n" + a_mano):
            r.poner(MODULO, modulo)
            r.git("add", "-A")
            pasa(r, modulo)
            r.git("reset", "-q", "--hard")
        r.poner(CONFIG, "{rota")
        guardar(r, "config rota")
        con_matriz(r, base=False)
        r.poner(MODULO, reglas_sql(3))
        r.git("add", "-A")
        pasa(r, "sin config en HEAD no se sabe qué corría")


def test_el_primer_commit_y_una_instancia_sin_matriz_siguen_igual():
    with Repo() as r:
        r.stagear("otro.md")
        sin_matriz = r.correr()
        con_matriz(r, base=False)
        r.git("add", "-A")
        assert r.correr() == sin_matriz == (0, sin_matriz[1], ""), (sin_matriz, r.correr())
        r.poner(MODULO, reglas_sql(3))
        r.git("add", "-A")
        pasa(r, "sin HEAD no se sabe qué corría: puede ser una instancia vieja que entra a git hoy")


def test_un_nombre_que_se_sale_de_la_carpeta_temporal_no_se_copia():
    sys.path.insert(0, str(PRE_COMMIT.parent))
    import pre_commit

    with Repo() as r:
        r.stagear("a.txt")
        oid = r.git("rev-parse", ":a.txt").stdout.decode("ascii").strip()
        nombres = (".claude/reglas/bien.py", ".claude/reglas/..\\..\\..\\fuera.py", ".claude/../../fuera.py", "../fuera.py", ".claude/reglas/a:b.py")
        destino = r.base / "copia" / "commit"
        destino.mkdir(parents=True)
        antes = {ruta for ruta in r.base.rglob("*") if ruta.is_file()}
        pre_commit._copiar(str(r.raiz), b"".join(("100644 %s 0\t%s\0" % (oid, nombre)).encode("utf-8") for nombre in nombres), str(destino))
        assert {ruta for ruta in r.base.rglob("*") if ruta.is_file()} - antes == {destino / ".claude" / "reglas" / "bien.py"}


def test_lo_que_falla_al_mirar_la_matriz_avisa_y_no_frena():
    with Repo() as r:
        con_matriz(r)
        sana = (r.raiz / CONFIG).read_bytes()
        r.poner(CONFIG, "{rota")
        r.git("add", CONFIG)
        r.poner(CONFIG, sana)
        codigo, _, errores = r.correr()
        assert codigo == 0 and len(errores.splitlines()) == 1 and "Traceback" not in errores, (codigo, errores)
        assert errores.startswith(NO_SE_PUDO + "workspace.config.json no se puede leer") and \
            errores.endswith("); no frena el commit\n"), errores


def test_con_la_matriz_descuadrada_no_pide_calibrar_que_dejaria_la_regla_perdida():
    with Repo() as r:
        con_reglas_calibradas(r, reglas_sql(1, 3))
        r.poner(MATRIZ, "id,origen,tipo,destino,severidad,numeros,resumen,motivo\nSQL-01,memoria:x,CE,chequeo,,,regla,porque\n")
        config = json.loads((r.raiz / CONFIG).read_text(encoding="utf-8"))
        config["layers"]["sql"]["rule_prefix"] = "SQL"
        r.poner(CONFIG, json.dumps(config))
        guardar(r)
        r.poner(MODULO, reglas_sql(3))
        r.git("add", "-A")
        frena(r, SIN_LA_PRIMERA)


def test_con_una_suite_en_rojo_sale_su_error_y_no_el_de_la_matriz():
    with Repo(suite=1) as r:
        con_matriz(r)
        (r.raiz / MODULO).unlink()
        r.git("add", "-A")
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "suites en rojo: sql" in salida and DESCUADRA not in errores, (codigo, salida, errores)


def test_si_git_no_puede_leer_lo_stageado_frena_y_lo_dice():
    with Repo() as r:
        roto = r.base / "indice-roto"
        roto.write_bytes(b"esto no es un indice de git")
        codigo, salida, errores = r.correr(extra={"GIT_INDEX_FILE": str(roto)})
        assert codigo == 1 and "no se pudo revisar lo stageado" in errores and not r.corrio(), (salida, errores)
        assert "Traceback" not in errores, errores


def test_sin_raiz_sale_con_el_uso():
    r = subprocess.run([sys.executable, str(PRE_COMMIT)], capture_output=True)
    assert r.returncode == 2 and b"--raiz" in r.stderr, r


def test_un_submodulo_stageado_no_se_lee_como_archivo_y_no_frena_el_commit():
    with Repo() as r:
        r.stagear("notas.md", "ruta /home/ana/x\n")
        r.git("update-index", "--add", "--cacheinfo", "160000,%s,libs/otro" % ("1" * 40))
        codigo, salida, errores = r.correr()
        assert codigo == 0 and r.corrio() and "  notas.md:1: /home/ana/\n" in errores, (codigo, salida, errores)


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
