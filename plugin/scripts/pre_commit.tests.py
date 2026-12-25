import sys

sys.dont_write_bytecode = True

import codecs
import json
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PRE_COMMIT = AQUI / "pre_commit.py"
REGLAS = AQUI / "reglas.py"
SUITE = "import sys\nprint('suite sql corrio')\nsys.exit(%d)\n"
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
            (suites / "verificar_sql.tests.py").write_text(SUITE % self.suite, encoding="utf-8")
        return self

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
            assert "== sql" not in salida and r.stageados() == [nombre], (nombre, salida, r.stageados())
            r.git("rm", "-q", "--cached", "--", nombre)
            (r.raiz / nombre).unlink()


def test_las_variantes_de_ejemplo_y_la_clave_publica_pasan_y_las_reglas_corren():
    with Repo() as r:
        for nombre in EJEMPLOS:
            r.stagear(nombre, "TOKEN=<tu-token>\n")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores, (salida, errores)
        assert "suite sql corrio" in salida and "suites: 1, todas en verde" in salida, salida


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
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (salida, errores)


def test_una_clave_privada_pegada_en_un_archivo_stageado_frena():
    for fin in ("\n", "\r\n"):
        with Repo() as r:
            r.stagear("notas/servidor.md", "# Acceso" + fin + "Pega esto:" + fin + clave_privada(fin) + "fin" + fin)
            codigo, salida, errores = r.correr()
            assert codigo == 1 and "commit frenado" in errores, (fin, salida, errores)
            assert "  notas/servidor.md: tiene una clave privada pegada" in errores, errores
            assert "git restore --staged notas/servidor.md\n" in errores and "bórrala del archivo" in errores, errores
            assert ".example, .sample o .template" not in errores and "== sql" not in salida, (salida, errores)


def cuenta_de_servicio(clave):
    return json.dumps({"type": "service_" + "account", "project_id": "demo", "private_key": clave,
                       "client_email": "x@demo.example"}, indent=2) + "\n"


def test_una_cuenta_de_servicio_con_su_clave_privada_frena_y_una_que_solo_la_nombra_no():
    with Repo() as r:
        r.stagear("firebase/admin.json", cuenta_de_servicio(CUERPO))
        r.stagear("firebase/pem.json", cuenta_de_servicio(clave_privada()))
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "commit frenado" in errores and "== sql" not in salida, (codigo, salida, errores)
        for nombre in ("firebase/admin.json", "firebase/pem.json"):
            assert f"  {nombre}: tiene una clave privada pegada\n" in errores, (nombre, errores)
    with Repo() as r:
        r.stagear("firebase/plantilla.json", cuenta_de_servicio(""))
        r.stagear("doc/firebase.md", 'La credencial trae "type": "service_' + 'account" y su "private_key".\n')
        r.stagear("docs/plantilla-sa.json", cuenta_de_servicio("<PRIVATE_KEY>"))
        r.stagear("docs/pem-sa.json", cuenta_de_servicio("-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"))
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (codigo, salida, errores)


def test_una_clave_de_ejemplo_sin_cuerpo_de_clave_no_frena():
    ejemplos = ("-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"
                "-----BEGIN RSA PRIVATE KEY-----\nMIIEow...\n-----END RSA PRIVATE KEY-----\n"
                "El bloque empieza con -----BEGIN PRIVATE KEY----- y termina con -----END PRIVATE KEY-----.\n")
    with Repo() as r:
        r.stagear("doc/claves.md", ejemplos)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (salida, errores)


def test_una_ruta_personal_avisa_con_archivo_y_linea_sin_frenar():
    texto = ("Instalado en /home/ana/proyecto\n"
             "copia de /Users/beto/Desktop/x.txt\n"
             "ruta C:\\Users\\u\\AppData\\y y otra vez /home/ana/proyecto\n"
             '{"plugin_root": "C:\\\\Users\\\\ana\\\\odd-ws"}\n')
    with Repo() as r:
        r.stagear("notas.md", texto)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (salida, errores)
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
        assert codigo == 0 and "rutas personales" not in errores and "suite sql corrio" in salida, (salida, errores)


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
        assert codigo == 0 and "suite sql corrio" in salida and "commit frenado" not in errores, (codigo, salida, errores)
        assert "pre-commit: 2 grandes o binarios: solo se buscó la clave privada\n" in errores, errores
        assert "  limite.txt:" in errores, "uno de 5 MiB justos sigue avisando: %s" % errores
        assert "grande.txt:" not in errores and "imagen.bin:" not in errores, errores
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
        assert codigo == 1 and "commit frenado" in errores and "== sql" not in salida, (codigo, salida, errores)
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
        assert codigo == 1 and "suite sql corrio" not in salida, (codigo, salida, errores)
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
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (codigo, salida, errores)
        r.git("add", "--", TICKET)
        codigo, salida, errores = r.correr()
        assert codigo == 1 and "suite sql corrio" not in salida, (codigo, salida, errores)
        assert frenadas_por_medicion(errores) == [RONDA + "/" + relativa for relativa in DE_MEDICION], errores


def test_la_tabla_de_corridas_de_una_ronda_pasa_y_el_prompt_de_la_misma_corrida_frena():
    with Repo() as r:
        r.stagear(RONDA + "/corridas/tabla.json", '{"corridas": [{"nombre": "revisor-sql-r1", "agentId": "a1"}]}\n')
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (codigo, salida, errores)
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
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (codigo, salida, errores)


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
        assert codigo == 0 and "commit frenado" not in errores and "suite sql corrio" in salida, (codigo, salida, errores)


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


def test_las_pruebas_de_las_reglas_corren_despues_con_el_mismo_resultado_que_reglas_test():
    for suite, config, esperado in ((0, True, 0), (1, True, 1), (0, False, 2)):
        with Repo(suite=suite, config=config) as r:
            r.stagear("a.txt", "cambio\n")
            propio = r.correr()
            directo = r.correr(REGLAS, "--test")
            assert propio == directo and propio[0] == esperado, (suite, config, propio, directo)


MODULO = ".claude/reglas/verificar_sql.py"
CALIBRACION = ".claude/registro/calibracion.json"
LINEA_BASE = ".claude/registro/linea-base.json"
APAGADAS = "ahora solo avisan"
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


def test_las_reglas_que_dejan_de_bloquear_porque_cambio_su_modulo_se_nombran_con_su_comando_sin_frenar():
    antes, despues = reglas_sql(1, 2, 3, 4, 5, 6), reglas_sql(1, 2, 3, 5, 6, nota="la cuarta se retiró").replace("\n", "\r\n")
    with Repo() as r:
        con_reglas_calibradas(r, antes)
        r.poner(".claude/registro/disputas/SQL-05.md", "Abre: Ana\n")
        r.git("add", "-A")
        codigo, salida, errores = r.correr()
        assert codigo == 0 and APAGADAS not in errores, ("con la calibración al día no dice nada", salida, errores)
        r.git("commit", "-q", "--no-verify", "-m", "base")
        r.poner(MODULO, despues)
        r.stagear("otro.md")
        assert APAGADAS not in r.correr()[2], "el módulo cambió en el disco, pero no va en este commit"
        r.git("add", MODULO)
        codigo, salida, errores = r.correr()
        assert codigo == 0 and "suite sql corrio" in salida, (codigo, salida, errores)
        aviso = [linea for linea in errores.splitlines() if APAGADAS in linea]
        assert len(aviso) == 1 and "SQL-01 y SQL-03" in aviso[0] and "no frena el commit" in aviso[0], errores
        assert not any(id_ in errores for id_ in ("SQL-02", "SQL-04", "SQL-05", "SQL-06")), "la que ya avisaba, la retirada, la disputada y la que pide aviso no: %s" % errores
        comandos = [linea.strip() for linea in errores.splitlines() if "--calibrar sql" in linea]
        assert len(comandos) == 1 and str(REGLAS) in comandos[0] and str(r.base / "codigo") in comandos[0] and comandos[0].endswith("--guardar"), errores
        r.git("commit", "-q", "--no-verify", "-m", "cambia el módulo sin calibrar")
        r.stagear("otro.md", "y\n")
        assert "SQL-01 y SQL-03" in r.correr()[2], "sigue diciéndolo hasta que se calibre"


def test_si_la_calibracion_nueva_va_en_el_mismo_commit_no_dice_nada_y_si_quedo_solo_en_el_disco_si():
    with Repo() as r:
        con_reglas_calibradas(r, reglas_sql(1, 3))
        r.git("add", "-A")
        r.git("commit", "-q", "--no-verify", "-m", "base")
        con_reglas_calibradas(r, reglas_sql(1, 3, nota="con otro mensaje"))
        r.git("add", MODULO)
        assert "SQL-01 y SQL-03" in r.correr()[2], "calibrada en el disco, pero el commit no la lleva"
        r.git("add", CALIBRACION, LINEA_BASE)
        codigo, _, errores = r.correr()
        assert codigo == 0 and APAGADAS not in errores, errores


def test_un_registro_o_una_config_que_no_se_leen_no_frenan_el_commit():
    for relativa, texto in ((CALIBRACION, "{roto"), (LINEA_BASE, "[]"), ("workspace.local.json", "{roto")):
        with Repo() as r:
            con_reglas_calibradas(r, reglas_sql(1))
            r.poner(MODULO, reglas_sql(1, nota="cambiada"))
            r.git("add", "-A")
            assert "SQL-01" in r.correr()[2], "control: con todo sano, la nombra"
            r.poner(relativa, texto)
            r.git("add", "-A")
            codigo, salida, errores = r.correr()
            assert codigo == 0 and "suite sql corrio" in salida and "Traceback" not in errores, (relativa, codigo, salida, errores)
            assert "no se pudo ver si alguna regla dejó de bloquear" in errores and "no frena el commit" in errores, (relativa, errores)


MATRIZ = ".claude/reglas/matriz.csv"
SKILL = ".claude/skills/capa-sql/SKILL.md"
CONFIG = "workspace.config.json"
DESCUADRA = "pre-commit: commit frenado. Este commit descuadra la matriz de reglas:"
SIN_LA_PRIMERA = "SQL-01: no aparece en REGLAS de " + MODULO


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
        assert errores.startswith("pre-commit: aviso, no se pudo ver si este commit deja una regla sin correr (workspace.config.json no se puede leer") and \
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
        assert codigo == 1 and "no se pudo revisar lo stageado" in errores and "== sql" not in salida, (salida, errores)
        assert "Traceback" not in errores, errores


def test_sin_raiz_sale_con_el_uso():
    r = subprocess.run([sys.executable, str(PRE_COMMIT)], capture_output=True)
    assert r.returncode == 2 and b"--raiz" in r.stderr, r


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
