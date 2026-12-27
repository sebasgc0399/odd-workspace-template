import contextlib
import csv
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
import time
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
SCRIPT = AQUI / "graduar.py"
SKILL = PLUGIN / "skills" / "graduar" / "SKILL.md"
MATRIZ_MD = PLUGIN / "skills" / "cerrar" / "references" / "matriz.md"
sys.dont_write_bytecode = True
sys.path.insert(0, str(AQUI))
SOBRANTES = []

from odd_ws import casa_de_pruebas  # noqa: E402

MATRIZ = ".claude/reglas/matriz.csv"
EVIDENCIA = ".claude/reglas/evidencia.md"
MODULO = ".claude/reglas/verificar_sql.py"
SUITE = ".claude/reglas/verificar_sql.tests.py"
GUARDS = ".claude/reglas/guards.json"
CAPA = ".claude/skills/capa-sql/SKILL.md"
CALIBRACION = ".claude/registro/calibracion.json"
LINEA_BASE = ".claude/registro/linea-base.json"
ESCAPES = ".claude/registro/escapes.jsonl"
CABECERA = "id,origen,tipo,destino,severidad,numeros,resumen,motivo\n"
DEL_CHEQUEO = [CALIBRACION, EVIDENCIA, MATRIZ, MODULO]
ERROR = "SELECT * FROM pedidos"
SIN_ESCRIBIR = "No se escribió nada."
COMO_ESTABAN = "quedaron como estaban"
BLOQUEA = "bloquea ese error"
BLOQUEA_LO_NUEVO = "Desde ahora bloquea lo nuevo; lo que ya estaba (%s) no se frena:"
DE_ADENTRO = re.compile(r"[0-9a-f]{12}|acierto|corpus|grupo|línea base|legado|módulo|calibra|sembrado|disputa(?!s/)", re.I)

REGLA = '''import re


class SinAsterisco:
    id = ID
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": linea.strip(),
                 "mensaje": "nombra las columnas"}
                for n, linea in ctx["agregadas"] if re.search(r"SELECT\\s+\\*", linea, re.I)]
'''
SEMBRADO_DE_LA_REGLA = '{"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}'


def regla(clase="SinDrop", patron="DROP", sembrado="DROP TABLE t", modo="bloqueo", antes=""):
    return ('%simport re\n\n\nclass %s:\n    id = ID\n    severidad = "WARNING"\n    sembrado = %r\n\n    def verificar(self, ctx):\n'
            '        return [{"id": self.id, "severidad": self.severidad, "modo": "%s", "linea": n, "fragmento": t.strip(), '
            '"mensaje": "no va"}\n                for n, t in ctx["agregadas"] if re.search(r"%s", t)]\n'
            % (antes, clase, sembrado, modo, patron))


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


class Mundo:
    def __init__(self, base, con_git=True, repos=("api",), capas=None):
        self.base = base
        for nombre in ("gitconfig-global", "gitconfig-system"):
            (base / nombre).write_bytes(b"")
        self.tmp = base / "tmp"
        self.tmp.mkdir()
        (base / "home").mkdir()
        self.raiz = base / "instancia"
        self.repos = {}
        for repo in repos:
            carpeta = base / repo
            self.poner({"db/clientes.sql": "SELECT id FROM clientes\n", "db/pedidos.sql": "SELECT id, total FROM pedidos\n"}, carpeta)
            self.iniciar(carpeta)
            self.repos[repo] = carpeta
        self.api = self.repos.get("api")
        layers = capas or {"sql": {"extensions": [".sql"], "repos": list(repos), "rule_prefix": "SQL"}}
        plantillas = PLUGIN / "plantillas"
        self.poner({
            "workspace.config.json": json.dumps({"schema_version": 1, "profile": "controles", "repos": {r: {} for r in repos}, "layers": layers}),
            "workspace.local.json": json.dumps({"repos": {r: {"path": str(c)} for r, c in self.repos.items()}}),
            ".gitignore": "workspace.local.json\n.claude/estado/\n", MATRIZ: CABECERA, EVIDENCIA: "# Evidencia de las reglas\n\nAquí se anota.\n",
            MODULO: (plantillas / "reglas" / "verificar.py").read_text(encoding="utf-8"),
            SUITE: (plantillas / "reglas" / "verificar.tests.py").read_text(encoding="utf-8"),
            CAPA: (plantillas / "capa.md").read_text(encoding="utf-8").replace("{{capa}}", "sql").replace("{{fecha}}", "2026-12-22"),
        })
        if con_git:
            self.iniciar(self.raiz)
        casa_de_pruebas.aceptar(self.raiz, self.entorno())

    def entorno(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in ("CLAUDE_PROJECT_DIR", "PYTHONDONTWRITEBYTECODE", "MSYS_NO_PATHCONV")}
        env.update({"GIT_CONFIG_GLOBAL": str(self.base / "gitconfig-global"), "GIT_CONFIG_SYSTEM": str(self.base / "gitconfig-system"),
                    "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(self.base / "home"), "USERPROFILE": str(self.base / "home"), "LC_ALL": "C.UTF-8",
                    "LANGUAGE": "C", "TEMP": str(self.tmp), "TMP": str(self.tmp), "TMPDIR": str(self.tmp)})
        return env

    def git(self, *args, en=None):
        r = subprocess.run(["git", *args], cwd=str(en or self.raiz), capture_output=True, env=self.entorno())
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.decode("utf-8").rstrip()

    def iniciar(self, carpeta):
        self.git("init", "-q", "-b", "main", en=carpeta)
        for clave, valor in (("user.name", "t"), ("user.email", "t@t"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            self.git("config", clave, valor, en=carpeta)
        self.commitear("base", en=carpeta)

    def commitear(self, mensaje="cambio", en=None):
        self.git("add", "-A", en=en)
        self.git("commit", "-q", "-m", mensaje, en=en)
        return self.git("rev-parse", "HEAD", en=en)

    def poner(self, archivos, carpeta=None):
        for relativa, texto in archivos.items():
            ruta = (carpeta or self.raiz) / relativa
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(texto if isinstance(texto, bytes) else texto.encode("utf-8"))

    def leer(self, relativa):
        return (self.raiz / relativa).read_bytes().decode("utf-8")

    def correr(self, *args, script=SCRIPT, cwd=None, entrada=None):
        entorno = self.entorno() if script is SCRIPT else dict(self.entorno(), PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, str(script), *args], cwd=str(cwd or self.raiz), capture_output=True, env=entorno, input=entrada)
        salida, error = (x.decode("utf-8").replace("\r\n", "\n") for x in (r.stdout, r.stderr))
        assert os.listdir(self.tmp) == [], ("quedó algo en la carpeta temporal", os.listdir(self.tmp))
        return r.returncode, salida, error

    def graduar(self, texto=REGLA, *args, resumen="Las consultas nombran sus columnas", motivo="el SELECT * rompió el reporte"):
        con_regla = ()
        if texto is not None:
            ruta = self.base / "regla.txt"
            ruta.write_bytes(texto if isinstance(texto, bytes) else texto.encode("utf-8"))
            con_regla = ("--regla", str(ruta))
        return self.correr("--capa", "sql", *con_regla, "--resumen", resumen, "--motivo", motivo, *args)

    def por_la_entrada(self, texto, *args, motivo="el SELECT * rompió el reporte"):
        entrada = texto if isinstance(texto, bytes) else texto.encode("utf-8")
        return self.correr("--capa", "sql", "--resumen", "Las consultas nombran sus columnas", "--motivo", motivo, *args, "--regla", "-", entrada=entrada)

    def simple(self, *args, busca=r"SELECT\s+\*", mensaje="nombra las columnas", ruta="db/pedidos.sql", error=ERROR, motivo="pidió las columnas"):
        piezas = (("--busca", busca), ("--mensaje", mensaje), ("--ruta", ruta), ("--error", error), ("--motivo", motivo))
        return self.correr(*(x for opcion, valor in piezas if valor is not None for x in (opcion, valor)), *args)

    def con_simple(self, *args, **piezas):
        codigo, ensayo, err = self.simple(*args, **piezas)
        assert (codigo, err) == (0, ""), (codigo, ensayo, err)
        codigo, out, err = self.simple(*args, "--aplicar", clave_de(ensayo), **piezas)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        return ensayo, out

    def corregir(self, id_, *args, motivo="el 4.3 es una calificación"):
        codigo, ensayo, err = self.correr("--corrige", id_, *args, "--motivo", motivo)
        assert (codigo, err) == (0, ""), (codigo, ensayo, err)
        codigo, out, err = self.correr("--corrige", id_, *args, "--motivo", motivo, "--aplicar", clave_de(ensayo))
        assert (codigo, err) == (0, ""), (codigo, out, err)
        return ensayo, out

    def aplicar(self, texto=REGLA, *args, **textos):
        codigo, out, err = self.graduar(texto, "--aplicar", *args, **textos)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        return out

    def foto(self):
        return {p.relative_to(self.raiz).as_posix(): p.read_bytes()
                for p in sorted(self.raiz.rglob("*")) if p.is_file() and ".git" not in p.relative_to(self.raiz).parts and p.name != "graduar.candado"}

    def estado(self):
        return self.foto(), self.git("rev-parse", "HEAD"), self.git("ls-files", "-s"), self.git("status", "--porcelain")

    def del_commit(self):
        return sorted(self.git("show", "--name-only", "--format=", "HEAD").split())

    def filas(self):
        return [dict(zip(CABECERA.strip().split(","), fila)) for fila in list(csv.reader(io.StringIO(self.leer(MATRIZ), newline="")))[1:]]

    def reglas(self, *args):
        return self.correr(*args, "--raiz", str(self.raiz), script=AQUI / "reglas.py")

    def matriz_en_verde(self):
        return all(self.correr(eje, "--capa", "sql", "--raiz", str(self.raiz), script=AQUI / "matriz.py")[0] == 0
                   for eje in ("--destinos", "--severidad"))

    def pueden(self):
        from odd_ws import calibracion
        from odd_ws.comun import cargar_por_ruta
        ruta = self.raiz / MODULO
        fuente = calibracion.fuente_del_modulo("sql", cargar_por_ruta(str(ruta), "modulo_de_la_prueba"), str(ruta))
        actual = calibracion.registro(self.raiz)
        return sorted(id_ for id_ in fuente.sembrados
                      if calibracion.modo_efectivo({"id": id_, "modo": "bloqueo"}, fuente, actual, {})["modo"] == "bloqueo")

    def hook(self, relativa, texto):
        ruta = self.api / relativa
        previo = ruta.read_bytes() if ruta.exists() else None
        self.poner({relativa: texto}, self.api)
        evento = {"hook_event_name": "PostToolUse", "tool_name": "Write", "session_id": "s1", "cwd": str(self.raiz),
                  "tool_input": {"file_path": str(ruta), "content": texto}}
        try:
            return self.correr("--plazo", "120", script=AQUI / "verificar_capa.py", entrada=json.dumps(evento).encode("utf-8"))
        finally:
            if previo is None:
                ruta.unlink()
            else:
                ruta.write_bytes(previo)

    def con_el_si(self, texto=REGLA, *args):
        codigo, ensayo, err = self.graduar(texto, *args)
        assert (codigo, err) == (0, "") and "bloquea lo nuevo; lo que ya estaba (" in ensayo, (codigo, ensayo, err)
        clave = re.search(r"--aplicar ([0-9a-f]{6})\.$", ensayo.rstrip("\n")).group(1)
        codigo, out, err = self.graduar(texto, "--aplicar", clave, *args)
        assert (codigo, err) == (0, ""), (codigo, out, err)
        return ensayo, out


@contextlib.contextmanager
def mundo(**opciones):
    base = Path(os.path.realpath(tempfile.mkdtemp(prefix="graduar-test-")))
    try:
        yield Mundo(base, **opciones)
    finally:
        _borrar(base)


def con_archivos(m, *rutas):
    m.poner({ruta: "SELECT 1\n" for ruta in rutas}, m.api)
    m.commitear(en=m.api)


def nada_cambio(m, corrida, *pedazos, codigo=1, antes=None):
    previo = antes or m.estado()
    obtenido, out, err = corrida()
    assert obtenido == codigo and out == "", (obtenido, out, err)
    for pedazo in pedazos:
        assert pedazo in err, (pedazo, err)
    assert m.estado() == previo, ("algo cambió", err)
    return err


# ---------------------------------------------------------------- el ensayo y aplicar

def test_el_ensayo_muestra_el_error_la_regla_lo_que_miro_y_el_commit_y_no_escribe_nada():
    with mundo() as m:
        antes = m.estado()
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert m.estado() == antes
        lineas = out.splitlines()
        assert lineas[0] == "Ensayo de SQL-01: no se escribió nada.", out
        i = lineas.index("El error, tal cual:")
        assert lineas[i + 1:i + 3] == ["  db/pedidos.sql", "    " + ERROR], out
        for pedazo in ("Las consultas nombran sus columnas", "Atrapa el error. Corre en los .sql. Se probó en «api»: en 2 archivos no salta.",
                       BLOQUEA, "«chore(reglas): gradúa SQL-01»", "--aplicar"):
            assert pedazo in out, (pedazo, out)
        assert "Con tu sí, queda en un commit de tu carpeta de reglas, «chore(reglas): gradúa SQL-01»: tu código no cambia." in lineas, out
        assert ".claude/" not in out and ",CE,chequeo," not in out, "los archivos de adentro no se listan: %s" % out
        assert len(lineas) <= 15 and not DE_ADENTRO.search(out) and "CRITICAL" not in out, out


def test_guardar_dice_que_quedo_desde_cuando_frena_y_el_commit_y_no_repite_la_vista_previa():
    with mundo() as m:
        con_codigo_viejo(m)
        ensayo, puesta = m.con_el_si()
        commit = m.git("rev-parse", "--short", "HEAD").strip()
        assert puesta.splitlines() == ["SQL-01 quedó guardada, en el commit %s." % commit,
                                       "Desde ahora bloquea lo nuevo; lo que ya estaba (3 lugares) no se frena."], puesta
        assert len(puesta.split()) * 3 < len(ensayo.split()), (len(puesta.split()), len(ensayo.split()))


def test_aplicar_escribe_la_regla_la_fila_la_evidencia_y_la_calibracion_y_commitea_solo_eso():
    with mundo() as m:
        antes = m.leer(MODULO)
        out = m.aplicar()
        assert m.del_commit() == DEL_CHEQUEO and m.git("status", "--porcelain") == "", m.git("status")
        assert m.git("log", "-1", "--format=%s") == "chore(reglas): gradúa SQL-01"
        assert out == "SQL-01 quedó guardada, en el commit %s.\nDesde ahora bloquea ese error en lo que se escriba.\n" % m.git("rev-parse", "--short", "HEAD"), out
        assert m.filas() == [{"id": "SQL-01", "origen": "sesion:" + date.today().isoformat(), "tipo": "CE", "destino": "chequeo",
                              "severidad": "CRITICAL", "numeros": "", "resumen": "Las consultas nombran sus columnas",
                              "motivo": "el SELECT * rompió el reporte"}], m.filas()
        modulo = m.leer(MODULO)
        assert modulo.startswith(antes) and modulo.endswith("\n\n\nREGLAS += (SinAsterisco(),)\n") and 'id = "SQL-01"' in modulo, modulo
        assert m.leer(EVIDENCIA).startswith("# Evidencia de las reglas\n\nAquí se anota.\n\nSQL-01: el SELECT * rompió el reporte."), m.leer(EVIDENCIA)
        assert m.pueden() == ["SQL-01"] and m.matriz_en_verde() and m.reglas("--test", "sql")[0] == 0


def test_despues_de_aplicar_el_hook_bloquea_el_mismo_error_en_un_archivo_nuevo_y_deja_pasar_lo_corregido():
    with mundo() as m:
        m.aplicar()
        codigo, out, err = m.hook("db/ventas.sql", "SELECT * FROM ventas\n")
        assert codigo == 2 and "SQL-01" in err and "nombra las columnas" in err, (codigo, out, err)
        codigo, out, err = m.hook("db/ventas.sql", "SELECT id FROM ventas\n")
        assert codigo == 0 and "SQL-01" not in out + err, (codigo, out, err)


def test_lo_que_stageo_otra_sesion_sigue_stageado_y_no_entra_al_commit():
    with mundo() as m:
        m.poner({"otra.md": "de otra sesión\n", "suelta.md": "sin stagear\n"})
        m.git("add", "otra.md")
        m.aplicar()
        assert m.del_commit() == DEL_CHEQUEO
        assert sorted(m.git("status", "--porcelain").splitlines()) == ["?? suelta.md", "A  otra.md"]


def test_ask_before_commit_no_pide_otro_si():
    with mundo() as m:
        config = json.loads(m.leer("workspace.config.json"))
        m.poner({"workspace.config.json": json.dumps(dict(config, ask_before_commit=True))})
        m.commitear()
        m.aplicar()
        assert m.del_commit() == DEL_CHEQUEO


def test_el_siguiente_id_sigue_a_la_matriz_y_a_los_que_ya_usa_el_modulo():
    with mundo() as m:
        m.aplicar()
        m.poner({MODULO: m.leer(MODULO) + "\nVIEJA = 'SQL-07'\n"})
        m.commitear()
        assert m.graduar(regla())[1].startswith("Ensayo de SQL-08:")
        m.aplicar(regla())
        assert [f["id"] for f in m.filas()] == ["SQL-01", "SQL-08"] and m.pueden() == ["SQL-01", "SQL-08"], m.filas()


# ---------------------------------------------------------------- la regla por la entrada

CON_TILDES = REGLA.replace("nombra las columnas", "señor ñandú: nombra las columnas, no uses «*» ni $(git push --force)")


CUENTALO = ("Agente: esto todavía no lo vio nadie. Cuéntaselo, di si bloquea o solo avisa, junto con los otros ensayos si son varios, y termina el turno, aunque ya te haya dicho "
            "que sí a otro o que la corrijas. ")


def clave_de(out):
    return re.search(r" --aplicar ([0-9a-f]{6})\.$", out.rstrip("\n")).group(1)


def test_la_regla_llega_por_la_entrada_sin_un_archivo_y_con_sus_tildes_intactas():
    con_bom_y_crlf = b"\xef\xbb\xbf" + CON_TILDES.replace("\n", "\r\n").encode("utf-8")
    for texto in (CON_TILDES, con_bom_y_crlf):
        with mundo() as m:
            codigo, out, err = m.por_la_entrada(texto)
            assert (codigo, err) == (0, "") and BLOQUEA in out, (codigo, out, err)
            codigo, out, err = m.por_la_entrada(texto, "--aplicar", clave_de(out))
            assert (codigo, err) == (0, "") and m.del_commit() == DEL_CHEQUEO, (codigo, out, err)
            assert "señor ñandú: nombra las columnas, no uses «*» ni $(git push --force)" in m.leer(MODULO) and "\r" not in m.leer(MODULO)
            assert m.pueden() == ["SQL-01"]


def test_si_otra_sesion_esta_guardando_una_regla_no_escribe_nada_y_lo_dice():
    from odd_ws import fallas

    with mundo() as m:
        clave = clave_de(m.graduar()[1])
        candado = m.raiz / ".claude" / "estado" / "graduar.candado"
        candado.parent.mkdir(parents=True, exist_ok=True)
        with fallas.candado(candado) as tomado:
            assert tomado, "control: la prueba tomó el candado"
            nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar", clave), "otra sesión está guardando una regla", "repite el mismo comando", SIN_ESCRIBIR)
        codigo, out, err = m.graduar(REGLA, "--aplicar", clave)
        assert (codigo, err) == (0, "") and m.pueden() == ["SQL-01"] and m.git("status", "--porcelain") == "", (codigo, out, err)


def test_aplicar_solo_acepta_la_regla_que_se_ensayo():
    with mundo() as m:
        clave = clave_de(m.por_la_entrada(REGLA)[1])
        otra = REGLA.replace("nombra las columnas", "otra cosa")
        nada_cambio(m, lambda: m.por_la_entrada(REGLA, "--aplicar"), "a --aplicar le falta la clave", "sin --aplicar, muéstraselo al usuario", SIN_ESCRIBIR)
        for corrida in (lambda: m.por_la_entrada(otra, "--aplicar", clave),
                        lambda: m.graduar(otra, "--aplicar", clave), lambda: m.graduar("ID: algo", "--destino", "pasiva", "--aplicar", clave, motivo="(a) x")):
            nada_cambio(m, corrida, "sin --aplicar", SIN_ESCRIBIR)
        assert clave_de(m.graduar()[1]) == clave, "por archivo o por la entrada, la misma regla da la misma clave"
        m.poner({"db/nuevo.sql": "SELECT * FROM n\n"}, m.api)
        nada_cambio(m, lambda: m.por_la_entrada(REGLA, "--aplicar", clave), "sin --aplicar", SIN_ESCRIBIR)
        (m.api / "db" / "nuevo.sql").unlink()
        assert m.por_la_entrada(REGLA, "--aplicar", clave)[0] == 0


def test_una_entrada_vacia_o_que_no_es_utf8_lo_dice():
    with mundo() as m:
        nada_cambio(m, lambda: m.por_la_entrada(b""), "por la entrada no llegó ninguna regla")
        nada_cambio(m, lambda: m.por_la_entrada(CON_TILDES.encode("latin-1", "replace")), "UTF-8")


def test_una_regla_que_habla_de_un_comando_peligroso_no_la_frena_el_guard_porque_es_texto():
    peligrosa = CON_TILDES.replace("SELECT * FROM pedidos", "git push --force; rm -rf /; git reset --hard; echo x > db/a.sql")
    with mundo() as m:
        graduar = "python3 \"%s\" --capa sql --resumen 'x' --motivo 'corrió git push --force' --regla - <<'REGLA'\n%s\nREGLA" % (SCRIPT, peligrosa)
        en_bash = "bash <<'REGLA'\ngit push --force origin main\nREGLA"
        for comando, codigo in ((graduar, 0), (en_bash, 2)):
            evento = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s1", "cwd": str(m.raiz), "tool_input": {"command": comando}}
            salida = m.correr("--plazo", "120", script=AQUI / "guard_comandos.py", entrada=json.dumps(evento).encode("utf-8"))
            assert salida[0] == codigo, (comando[:60], salida)


# ---------------------------------------------------------------- la regla sin escribir código (S10)

def saltan(m, ruta, *lineas):
    import reglas
    from odd_ws.comun import cargar_por_ruta
    modulo = cargar_por_ruta(str(m.raiz / MODULO), "modulo_de_la_prueba")
    texto = "\n".join(lineas) + "\n"
    return [h["linea"] for h in modulo.verificar(reglas._ctx(ruta, ruta, texto.encode("utf-8"), "sql"))]


def test_con_lo_que_se_busca_y_un_mensaje_el_comando_escribe_la_clase_y_la_regla_bloquea():
    with mundo() as m:
        antes = m.estado()
        codigo, out, err = m.simple()
        assert (codigo, err) == (0, "") and m.estado() == antes, (codigo, out, err)
        assert "La regla: nombra las columnas" in out and "Busca `SELECT\\s+\\*` en cada línea nueva." in out and BLOQUEA in out, out
        assert "    " + ERROR in out.splitlines() and not DE_ADENTRO.search(out), out
        m.con_simple()
        assert m.del_commit() == DEL_CHEQUEO and m.pueden() == ["SQL-01"] and m.matriz_en_verde() and m.reglas("--test", "sql")[0] == 0
        assert [(f["id"], f["resumen"], f["severidad"], f["motivo"]) for f in m.filas()] == [("SQL-01", "nombra las columnas", "CRITICAL", "pidió las columnas")]
        assert 'class Regla_SQL_01:' in m.leer(MODULO) and "salvo" not in m.leer(MODULO) and "fuera_de" not in m.leer(MODULO), m.leer(MODULO)
        codigo, out, err = m.hook("db/ventas.sql", "SELECT id FROM a\nSELECT * FROM ventas\n")
        assert codigo == 2 and "- línea 2, «SELECT * FROM ventas»: nombra las columnas (SQL-01)" in err, (codigo, out, err)
        m.con_simple(busca="(?i)drop table", mensaje="sin DROP", error="DROP TABLE t")
        assert m.pueden() == ["SQL-01", "SQL-02"] and "class Regla_SQL_02:" in m.leer(MODULO)


def test_la_forma_simple_acota_por_linea_y_por_carpeta_o_archivo():
    with mundo() as m:
        con_archivos(m, "vistas/a.sql", "db/lib/base.sql")
        ensayo, _ = m.con_simple("--salvo", r"^\s*--", "--salvo", r"\bkg\b|%", "--en", "db/", "--en", "vistas/**", "--fuera-de", "./db/lib/base.sql")
        assert ("Busca `SELECT\\s+\\*` en cada línea nueva, salvo si tiene `^\\s*--` o `\\bkg\\b|%`, solo en db y vistas, menos en "
                "db/lib/base.sql.") in ensayo, ensayo
        lineas = ("SELECT * FROM a", "-- SELECT * FROM a", "SELECT * FROM kg", "SELECT  * FROM b")
        for ruta, esperadas in (("db/a.sql", [1, 4]), ("vistas/x/a.sql", [1, 4]), ("sub/db/a.sql", [1, 4]), ("otra/a.sql", []), ("db2/a.sql", []),
                                ("db/lib/base.sql", []), ("db/lib/base.sql.sql", [1, 4])):
            assert saltan(m, ruta, *lineas) == esperadas, ruta


def test_en_y_fuera_de_aceptan_un_nombre_con_asterisco():
    with mundo() as m:
        m.poner({"db/pedidos_prueba.sql": "SELECT * FROM p\n", "db/gen/x.spec.sql": "SELECT * FROM x\n"}, m.api)
        con_archivos(m, "prueba_x.sql", "vistas/v_uno.sql")
        ensayo, _ = m.con_simple("--fuera-de", "*_prueba.sql", "--fuera-de", "**/*.spec.sql", "--fuera-de", "prueba_*.sql", "--fuera-de", "vistas/")
        assert "menos en *_prueba.sql, *.spec.sql, prueba_*.sql y vistas." in ensayo and "no salta" in ensayo and BLOQUEA in ensayo, ensayo
        for ruta, esperadas in (("db/pedidos.sql", [1]), ("db/pedidos_prueba.sql", []), ("a_prueba.sql", []), ("x/y/a.spec.sql", []), ("db/aspecxsql.sql", [1]),
                                ("db/_prueba.sql.sql", [1]), ("prueba_1.sql", []), ("prueba_1/a.sql", [1]), ("sub/vistas/a.sql", []), ("vistas2/a.sql", [1])):
            assert saltan(m, ruta, ERROR) == esperadas, ruta
        assert m.hook("db/otra_prueba.sql", ERROR + "\n")[0] == 0 and m.hook("db/otra.sql", ERROR + "\n")[0] == 2
        ensayo, _ = m.con_simple("--en", "db/*_prueba.sql", busca="DROP", mensaje="sin DROP", error="DROP TABLE t", ruta="db/pedidos_prueba.sql")
        assert "solo en db/*_prueba.sql." in ensayo and saltan(m, "db/b_prueba.sql", "DROP x") == [1] and saltan(m, "db/gen/b_prueba.sql", "DROP x") == [], ensayo
        ensayo, _ = m.corregir("SQL-02", "--fuera-de", "prueba_*")
        assert "Ahora: busca `DROP` en cada línea nueva, solo en db/*_prueba.sql, menos en prueba_*." in ensayo.splitlines(), ensayo
        assert saltan(m, "prueba_1/db/b_prueba.sql", "DROP x") == [] and saltan(m, "db/b_prueba.sql", "DROP x") == [1] and m.pueden() == ["SQL-01", "SQL-02"]


def test_un_lugar_que_no_coincide_con_ningun_archivo_no_se_acepta_y_dice_que_va():
    with mundo() as m:
        con_archivos(m, "db/a_prueba.sql", "db/lib.sql")
        antes = m.estado()
        for opcion, lugar in (("--fuera-de", "_prueba.sql"), ("--fuera-de", ".spec.sql"), ("--fuera-de", "*.spec.sql"), ("--fuera-de", "vistas/"), ("--en", "bd/")):
            nada_cambio(m, lambda: m.simple(opcion, lugar), opcion, lugar.strip("/"), "ningún archivo", "*_test.go", SIN_ESCRIBIR, antes=antes)
        assert m.simple("--en", "nueva/", ruta="nueva/a.sql")[0] == 0, "la carpeta del error todavía no está en el disco"
        m.con_simple("--fuera-de", "db/lib.sql")
        (m.api / "db" / "lib.sql").unlink()
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--fuera-de", "_prueba.sql", "--motivo", "x"), "--fuera-de", "_prueba.sql", "ningún archivo")
        ensayo, _ = m.corregir("SQL-01", "--fuera-de", "*_prueba.sql")
        assert "menos en db/lib.sql y *_prueba.sql." in ensayo, "lo que la regla ya tenía no se vuelve a mirar: %s" % ensayo


SIMPLE_DE_ANTES = '''import re


class Regla_SQL_01:
    id = "SQL-01"
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}
    mensaje = "nombra las columnas"
    busca = re.compile(r"SELECT\\s+\\*")
    en = ("db",)
    fuera_de = (".spec.sql", "db/lib.sql")

    def verificar(self, ctx):
        if not any("/%s/" % parte in "/%s/" % ctx["relativa"] for parte in self.en):
            return []
        if any("/%s/" % parte in "/%s/" % ctx["relativa"] for parte in self.fuera_de):
            return []
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": linea.strip(),
                 "mensaje": self.mensaje}
                for n, linea in ctx["agregadas"] if self.busca.search(linea)]


REGLAS += (Regla_SQL_01(),)
'''


def test_una_regla_de_antes_con_fuera_de_se_lee_igual_y_se_corrige_sin_cambiarle_lo_demas():
    with mundo() as m:
        m.poner({MODULO: m.leer(MODULO) + "\n\n" + SIMPLE_DE_ANTES, MATRIZ: CABECERA + "SQL-01,sesion:2026-12-01,CE,chequeo,CRITICAL,,nombra las columnas,x\n",
                 EVIDENCIA: m.leer(EVIDENCIA) + "\nSQL-01: x.\n"})
        assert m.reglas("--calibrar", "sql", str(m.api), "--guardar")[0] == 0
        m.commitear("una regla de antes")
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "Hoy busca `SELECT\\s+\\*` en cada línea nueva, solo en db, menos en .spec.sql y db/lib.sql.")
        m.corregir("SQL-01", "--salvo", "notas")
        con_salvo = SIMPLE_DE_ANTES.replace('    en = ("db",)', '    salvo = (re.compile(r"notas"),)\n    en = ("db",)').replace(
            "if self.busca.search(linea)]", "if self.busca.search(linea) and not any(patron.search(linea) for patron in self.salvo)]")
        assert m.leer(MODULO).endswith(con_salvo), m.leer(MODULO)


def test_un_patron_que_no_sirve_se_dice_en_palabras_y_no_escribe():
    casos = ((dict(busca="SELECT ("), ("no es una expresión regular", "SELECT (")), (dict(busca="x*"), ("cualquier línea",)), (dict(busca=".+"), ("cualquier línea",)),
             (dict(busca="DROP"), ("no está en el error", ERROR)), (dict(ruta=None), ("--ruta",)), (dict(ruta="src/a.ts"), ("ninguna capa cubre src/a.ts",)),
             (dict(ruta="C:/x/a.sql"), ("relativa",)))
    con = ((("--salvo", "FROM"), ("--salvo", "deja pasar")), (("--en", "vistas/"), ("--en", "db/pedidos.sql")), (("--fuera-de", "db/"), ("--fuera-de", "db/pedidos.sql")),
           (("--en", "db/**/x.sql"), ("un nombre con *", "db/**/x.sql")), (("--salvo", "["), ("no es una expresión regular",)))
    with mundo() as m:
        con_archivos(m, "vistas/a.sql")
        antes = m.estado()
        for piezas, pedazos in casos:
            codigo, out, err = m.simple(**piezas)
            assert codigo in (1, 2) and out == "" and all(p in err for p in pedazos) and "Traceback" not in err, (piezas, codigo, out, err)
        for args, pedazos in con:
            codigo, out, err = m.simple(*args)
            assert codigo in (1, 2) and out == "" and all(p in err for p in pedazos), (args, codigo, out, err)
        assert m.estado() == antes


def test_las_comillas_y_el_dolar_van_escapados_y_llegan_a_la_regla_como_son():
    error = r"  execute(f\x22SELECT a FROM t WHERE a = \x27\x24{x}\x27\x22) # c:\dir"
    with mundo() as m:
        ensayo, _ = m.con_simple(busca=r"f[\x22\x27].*\x24\{\w+\}", mensaje=r"usa \x22?\x22 y no \x27\x24{x}\x27", error=error)
        assert """      execute(f"SELECT a FROM t WHERE a = '${x}'") # c:\\dir""" in ensayo.splitlines(), ensayo
        assert saltan(m, "db/a.sql", """execute(f"SELECT '${y}'")""", 'execute("SELECT ?")') == [1]
        assert m.filas()[0]["resumen"] == """usa "?" y no '${x}'""", m.filas()
        m.con_simple(busca="""["'`]\\s*\\\\""", mensaje="tres comillas y una barra", error='a " \\ b')
        assert saltan(m, "db/a.sql", "x ' \\", "x '") == [1] and m.pueden() == ["SQL-01", "SQL-02"]


def test_la_forma_simple_toma_el_error_de_un_commit_y_deduce_la_capa():
    with mundo() as m:
        m.poner({"db/ventas.sql": "SELECT 1\nSELECT * FROM ventas\n"}, m.api)
        malo = m.commitear(en=m.api)
        m.poner({"db/ventas.sql": "SELECT 1\nSELECT id FROM ventas\n"}, m.api)
        ubicacion = "api:db/ventas.sql@%s:2-2" % malo
        ensayo, _ = m.con_simple("--incidente", ubicacion, ruta=None, error=None)
        assert "    SELECT * FROM ventas" in ensayo.splitlines() and m.filas()[0]["origen"] == ubicacion.partition(":")[2], ensayo
        assert "`%s`" % ubicacion in m.leer(EVIDENCIA) and m.pueden() == ["SQL-01"]
        assert m.simple("--incidente", ubicacion)[0] == 2, "el error va de una sola forma"
    with mundo(capas={"sql": {"extensions": [".sql"], "repos": ["api"], "rule_prefix": "SQL"}, "docs": {"extensions": [".md"], "repos": ["api"], "rule_prefix": "DOC"}}) as m:
        assert "Ensayo de SQL-01" in m.simple()[1]
        codigo, out, err = m.simple(ruta="Makefile")
        assert codigo == 2 and "--capa" in err and "docs" in err and "sql" in err, (codigo, out, err)


def test_corregir_un_archivo_que_ninguna_capa_cubre_dice_que_ahi_no_corre_nada_y_como_seguir():
    guard, suma = "usa --destino guard con --nombre y --busca, que pregunta antes del commit", "dale una capa a los %s en workspace.config.json y vuelve a correr /odd-ws:bootstrap"
    sql = {"extensions": [".sql"], "repos": ["api"], "rule_prefix": "SQL", "match": ["db/**"]}
    docs = {"extensions": [".md"], "repos": ["api"], "rule_prefix": "DOC"}
    casos = (("ci/deploy.yml", (suma % ".yml", guard), ()), ("Dockerfile", ("no tiene extensión", guard), ("dale una capa",)),
             ("viejo/a.sql", ("corrige la ruta", "el match o los repos", ".sql"), ("--destino", "dale una capa")))
    for capas in ({"sql": sql}, {"docs": docs, "sql": sql}):
        with mundo(capas=capas) as m:
            antes, id_ = m.estado(), ", y --capa (docs, sql), que le da su ID" if len(capas) > 1 else ""
            for ruta, dice, calla in casos:
                for con_capa, codigo in (((), 2), (("--capa", "sql"), 1)):
                    err = nada_cambio(m, lambda: m.simple(*con_capa, ruta=ruta), "ninguna capa cubre %s, así que ahí no corre ningún chequeo: " % ruta, *dice,
                                      codigo=codigo, antes=antes)
                    assert not any(pedazo in err for pedazo in calla) and "de qué capa es" not in err and "la --capa que lo cubre" not in err, err
                    assert ("y --capa" in err) == bool(id_ and guard in err and not con_capa) and (id_ in err or "y --capa" not in err), err
    with mundo(capas={"docs": docs, "sql": sql}) as m:
        nada_cambio(m, lambda: m.simple("--capa", "sql", ruta="guia.md"), "guia.md no es un archivo de la capa sql (.sql)", "usa la --capa que lo cubre")
        codigo, _, err = m.simple(ruta="guia.md")
        assert codigo == 1 and "verificar_docs.py" in err, "control: con una capa que lo cubre, la encuentra sola: %s" % err


def test_el_guard_que_se_ofrece_para_un_dockerfile_atrapa_el_error():
    with mundo() as m:
        codigo, out, err = m.correr("--destino", "guard", "--nombre", r"(^|\x2f)Dockerfile$", "--busca", r"(?m)^FROM\s+\S+:latest", "--ruta", "Dockerfile",
                                    "--error", "FROM python:latest", "--mensaje", "fija la versión de la imagen", "--motivo", "pidió fijar la versión")
        assert (codigo, err) == (0, "") and "Atrapa el error." in out and "Antes de un `git add` o un `git commit`" in out, (codigo, out, err)


def test_el_ensayo_dice_en_que_extensiones_y_carpetas_corre_la_regla():
    ts = {"extensions": [".ts", ".js", ".vue"], "repos": ["api"], "rule_prefix": "TS"}
    casos = ((ts, "Atrapa el error. Corre en los .ts, .js y .vue. Se probó en «api»: "),
             ({**ts, "match": ["src/**", "web/**"]}, "Atrapa el error. Corre en los .ts, .js y .vue de src/** y web/**. Se probó en «api»: "))
    for capa, dice in casos:
        with mundo(capas={"sql": capa}) as m:
            m.poner({"src/A.vue": "<script>\nfetch(a)\n</script>\n", "src/b.ts": "const b = 1\n"}, m.api)
            m.commitear(en=m.api)
            codigo, out, err = m.simple(busca=r"\bfetch\(", mensaje="usa http", ruta="src/b.ts", error="  fetch(b)")
            assert (codigo, err) == (0, "") and dice + "en 2 archivos salta 1 vez." in out and "src/A.vue:2: fetch(a)" in out, (codigo, out, err)
            m.con_simple(busca=r"\bfetch\(", mensaje="usa http", ruta="src/b.ts", error="  fetch(b)")
            out = m.corregir("TS-01", "--salvo", "mock")[0]
            assert dice.replace("Atrapa", "Sigue atrapando")[:-2] in out, out


def test_una_regla_simple_de_severidad_suggestion_solo_avisa_y_las_demas_bloquean():
    with mundo() as m:
        ensayo, _ = m.con_simple("--severidad", "SUGGESTION")
        assert "Solo avisa, no bloquea" in ensayo and m.hook("db/x.sql", "SELECT * FROM x\n")[0] == 0, ensayo
        m.con_simple("--severidad", "WARNING", busca="DROP", error="DROP TABLE t")
        assert m.hook("db/x.sql", "DROP TABLE x\n")[0] == 2 and [f["severidad"] for f in m.filas()] == ["SUGGESTION", "WARNING"]


def test_una_pasiva_y_un_guard_tambien_van_sin_heredoc():
    with mundo() as m:
        codigo, out, err = m.correr("--capa", "sql", "--destino", "pasiva", "--resumen", "Los textos le hablan a la persona", "--motivo", "(a) lo pidió")
        assert (codigo, err) == (0, "") and "  SQL-01: Los textos le hablan a la persona" in out.splitlines(), (codigo, out, err)
        guard = ("--capa", "sql", "--destino", "guard", "--nombre", r"(^|/)google-services\.json$", "--mensaje", "el google-services.json no entra al repo",
                 "--ruta", "app/google-services.json", "--motivo", "entró por error")
        codigo, out, err = m.correr(*guard)
        assert (codigo, err) == (0, "") and "Atrapa el error." in out, (codigo, out, err)
        codigo, out, err = m.correr(*guard, "--aplicar", clave_de(out))
        assert (codigo, err) == (0, "") and json.loads(m.leer(GUARDS))["guards"] == [{"id": "SQL-01", "nombre": r"(^|/)google-services\.json$",
                                                                                     "mensaje": "el google-services.json no entra al repo"}], (codigo, out, err)
        con_contenido = [*guard[:4], "--busca", "firebase-adminsdk", "--mensaje", "la cuenta no entra", "--ruta", "a.json", "--error", "firebase-adminsdk-x1", "--motivo", "x"]
        assert "Atrapa el error." in m.correr(*con_contenido)[1]


# ---------------------------------------------------------------- lo que Git Bash cambia antes de que llegue

DE_GIT = "C:/Program Files/Git/"
CON_GIT_BASH = """import os, runpy, sys
sys.path.insert(0, %r)
from odd_ws import procesos
procesos.carpeta_de_filtros = lambda: "C:/Program Files/Git/usr/bin"
os.environ.update(%r)
sys.argv[0] = %r
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def en_git_bash(m, *args, **entorno):
    m.poner({"git_bash.py": CON_GIT_BASH % (str(AQUI), entorno, str(SCRIPT))}, m.base)
    return m.correr(*args, script=m.base / "git_bash.py")


def test_un_texto_que_git_bash_cambio_no_se_guarda_y_dice_como_repetirlo():
    simple = {"--busca": r"SELECT\s+\*", "--mensaje": "nombra las columnas", "--ruta": "db/pedidos.sql", "--error": ERROR, "--motivo": "x"}
    guard = {"--capa": "sql", "--destino": "guard", "--nombre": "(^|%s)google-services/.json$" % DE_GIT, "--ruta": "app/google-services.json", "--mensaje": "x", "--motivo": "y"}
    cambiados = (("--nombre", guard), ("--mensaje", dict(simple, **{"--mensaje": DE_GIT + "api va por cliente.pedir()"})),
                 ("--salvo", dict(simple, **{"--salvo": "(^|%s)ok" % DE_GIT})), ("--motivo", dict(simple, **{"--motivo": DE_GIT + "api va por cliente"})),
                 ("--busca", dict(simple, **{"--busca": DE_GIT + "api", "--error": 'fetch("%sapi")' % DE_GIT})),
                 ("--evidencia", dict(simple, **{"--evidencia": "C:\\Program Files\\Git\\api\\v1;X:\\"})), ("--en", dict(simple, **{"--en": DE_GIT + "db"})))
    with mundo() as m:
        antes = m.estado()
        for opcion, piezas in cambiados:
            nada_cambio(m, lambda: en_git_bash(m, *(x for par in piezas.items() for x in par)), "Git Bash", opcion, DE_GIT, "MSYS_NO_PATHCONV=1", SIN_ESCRIBIR, antes=antes)
        if os.name == "nt":
            del_temporal = dict(simple, **{"--busca": m.tmp.as_posix() + "/", "--error": 'open("%s/x")' % m.tmp.as_posix()})
            nada_cambio(m, lambda: en_git_bash(m, *(x for par in del_temporal.items() for x in par)), "--busca", m.tmp.as_posix(), "MSYS_NO_PATHCONV=1", antes=antes)


def test_un_texto_que_de_verdad_nombra_la_carpeta_de_git_pasa():
    def ensayo(m, mensaje, **entorno):
        codigo, out, err = en_git_bash(m, "--busca", r"SELECT\s+\*", "--mensaje", mensaje, "--ruta", "db/pedidos.sql", "--error", ERROR, "--motivo", "x", **entorno)
        assert (codigo, err) == (0, "") and "La regla: " + mensaje in out.splitlines(), (codigo, out, err)
    with mundo() as m:
        for mensaje in ("no escribas %s a mano" % DE_GIT, "C:/Program Files/GitHub CLI no va", "/api va por cliente.pedir()"):
            ensayo(m, mensaje)
        ensayo(m, DE_GIT + " no va a mano", MSYS_NO_PATHCONV="1")


def test_los_textos_de_la_skill_llegan_enteros_por_git_bash():
    from odd_ws import procesos
    bash = str(Path(procesos.carpeta_de_filtros(), "bash.exe")) if os.name == "nt" else "/bin/bash"
    texto = SKILL.read_text(encoding="utf-8")
    simple, = [comando for comando in comandos_de(texto) if "--busca '" in comando]
    guard, = re.findall(r"`(--destino guard --nombre '.*?')`", texto)
    ver = [sys.executable, "-c", "import json, sys; print(json.dumps(sys.argv[1:]))"]
    with mundo() as m:
        def llega(comando):
            r = subprocess.run([bash, "-c", '"$0" "$@" ' + comando, *ver], capture_output=True, env=m.entorno())
            return json.loads(r.stdout)
        assert os.name != "nt" or llega("'(^|/)x'") != ["(^|/)x"], "control positivo: este bash cambia una / suelta"
        for comando in (simple, guard):
            assert llega(comando) == shlex.split(comando), llega(comando)


# ---------------------------------------------------------------- corregir una regla que ya está (S11)

A_MANO = '''import re

PATRON = re.compile("DROP")


class SinDrop:
    id = "SQL-01"
    severidad = "WARNING"
    sembrado = "DROP TABLE t"

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": t.strip(), "mensaje": "no va"}
                for n, t in ctx["agregadas"] if PATRON.search(t)]


# lo que sigue es de otra regla
class SinTruncate(SinDrop):
    id = "SQL-02"
    severidad = "WARNING"
    sembrado = "TRUNCATE t"

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": t.strip(), "mensaje": "no va"}
                for n, t in ctx["agregadas"] if "TRUNCATE" in t]


REGLAS = (SinDrop(), SinTruncate())


def verificar(ctx):
    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]
'''
FILAS_A_MANO = CABECERA + "SQL-01,memoria:drop,CE,chequeo,WARNING,,sin DROP,rompió algo\nSQL-02,memoria:truncate,CE,chequeo,WARNING,,\"sin TRUNCATE, nunca\",x\n"
CORREGIDA = '''class Drop:
    id = ID
    severidad = "CRITICAL"
    sembrado = ["DROP TABLE t", "drop index i"]

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": t.strip(), "mensaje": "no va"}
                for n, t in ctx["agregadas"] if re.search("(?i)^drop", t)]
'''


def a_mano(m, modulo=A_MANO, filas=FILAS_A_MANO):
    m.poner({MODULO: modulo, MATRIZ: filas, EVIDENCIA: "# Evidencia\n\nSQL-01: rompió algo.\nSQL-02: x.\n"})
    assert m.reglas("--calibrar", "sql", str(m.api), "--guardar")[0] == 0
    m.commitear("reglas a mano")
    assert m.pueden() == ["SQL-01", "SQL-02"]


def disputar(m, id_="SQL-01", commiteada=False):
    m.poner({".claude/registro/disputas/%s.md" % id_: "bloqueó una calificación\n"})
    if commiteada:
        m.commitear("disputa")


def test_corregir_una_regla_simple_pide_solo_lo_que_cambia_y_conserva_su_id_su_fila_y_su_evidencia():
    with mundo() as m:
        con_archivos(m, "db/lib.sql", "db/viejo.sql")
        m.con_simple("--fuera-de", "db/lib.sql")
        m.con_simple(busca="DROP", error="DROP TABLE t", mensaje="sin DROP")
        filas, evidencia = m.leer(MATRIZ), m.leer(EVIDENCIA)
        assert saltan(m, "db/a.sql", "SELECT * FROM notas") == [1]
        disputar(m)
        ensayo, out = m.corregir("SQL-01", "--salvo", r"\bnotas\b", "--fuera-de", "db/viejo.sql")
        assert ensayo.startswith("Ensayo de la corrección de SQL-01: no se escribió nada."), ensayo
        assert "Antes: busca `SELECT\\s+\\*` en cada línea nueva, menos en db/lib.sql." in ensayo.splitlines(), ensayo
        assert "Ahora: busca `SELECT\\s+\\*` en cada línea nueva, salvo si tiene `\\bnotas\\b`, menos en db/lib.sql y db/viejo.sql." in ensayo.splitlines(), ensayo
        assert BLOQUEA in ensayo and "Borra la nota que dice que se equivoca" in ensayo and not DE_ADENTRO.search(ensayo), ensayo
        assert (m.leer(MATRIZ), m.leer(EVIDENCIA)) == (filas, evidencia) and m.leer(MODULO).count("class Regla_SQL_01:") == 1
        assert not (m.raiz / ".claude/registro/disputas/SQL-01.md").exists() and m.git("status", "--porcelain") == "", m.git("status")
        assert m.del_commit() == [CALIBRACION, MODULO] and m.git("log", "-1", "--format=%s%n%b").strip() == "fix(reglas): corrige SQL-01\nel 4.3 es una calificación"
        assert m.pueden() == ["SQL-01", "SQL-02"] and m.matriz_en_verde() and "SQL-01 quedó corregida" in out, out
        assert saltan(m, "db/a.sql", "SELECT * FROM notas", "SELECT * FROM a") == [2]
        assert m.hook("db/x.sql", "SELECT * FROM notas\n")[0] == 0 and m.hook("db/x.sql", "SELECT * FROM x\n")[0] == 2
        m.corregir("SQL-01", "--salvo", "", "--busca", r"SELECT\s+\*\s+FROM")
        assert saltan(m, "db/a.sql", "SELECT * FROM notas", "SELECT *") == [1] and saltan(m, "db/lib.sql", "SELECT * FROM a") == []


def test_corregir_cierra_la_disputa_commiteada_en_el_mismo_commit_y_si_falla_la_devuelve():
    with mundo() as m:
        m.con_simple()
        disputar(m, commiteada=True)
        assert m.pueden() == []
        poner_hook(m, "#!/bin/sh\nexit 1\n")
        codigo, ensayo, _ = m.correr("--corrige", "SQL-01", "--salvo", "notas", "--motivo", "x")
        assert codigo == 0
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--salvo", "notas", "--motivo", "x", "--aplicar", clave_de(ensayo)), COMO_ESTABAN)
        m.git("config", "--unset", "core.hooksPath")
        m.corregir("SQL-01", "--salvo", "notas")
        assert ".claude/registro/disputas/SQL-01.md" in m.del_commit() and m.pueden() == ["SQL-01"] and m.git("status", "--porcelain") == "", m.del_commit()


def test_corregir_una_regla_escrita_a_mano_cambia_solo_su_clase_y_la_severidad_de_su_fila():
    for fin in ("\n", "\r\n"):
        with mundo() as m:
            a_mano(m, A_MANO.replace("\n", fin))
            regla_ = m.base / "corregida.txt"
            regla_.write_bytes(CORREGIDA.encode("utf-8"))
            ensayo, _ = m.corregir("SQL-01", "--regla", str(regla_))
            clase = CORREGIDA.replace("class Drop:", "class SinDrop:").replace("id = ID", 'id = "SQL-01"').rstrip("\n").replace("\n", fin)
            vieja = A_MANO[A_MANO.index("class SinDrop:"):A_MANO.index("\n\n\n# lo que sigue")].replace("\n", fin)
            assert m.leer(MODULO) == A_MANO.replace("\n", fin).replace(vieja, clase), m.leer(MODULO)
            assert m.leer(MATRIZ) == FILAS_A_MANO.replace("drop,CE,chequeo,WARNING", "drop,CE,chequeo,CRITICAL") and m.matriz_en_verde()
            assert m.pueden() == ["SQL-01", "SQL-02"] and saltan(m, "a.sql", "x DROP", "drop view v", "TRUNCATE t") == [2, 3], ensayo
            m.corregir("SQL-01", "--busca", "(?i)^DROP", "--mensaje", "sin DROP", "--severidad", "WARNING")
            assert "class SinDrop:" in m.leer(MODULO) and saltan(m, "a.sql", "x DROP", "DROP a", "TRUNCATE t") == [2, 3]


FECHA = '''class Fecha:
    id = ID
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/x.sql", "texto": "SELECT Fecha FROM t"}
    patron = re.compile(r"\\b(Fecha|Fecha_hoy)\\b")

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": t.strip(), "mensaje": "Fecha no: usa ahora()"}
                for n, t in ctx["agregadas"] if self.patron.search(t)]
'''


def test_corregir_no_toca_los_textos_que_llevan_el_nombre_de_la_clase():
    with mundo() as m:
        m.con_simple()
        nueva = m.base / "fecha.txt"
        nueva.write_bytes(FECHA.encode("utf-8"))
        m.corregir("SQL-01", "--regla", str(nueva))
        assert FECHA.replace("class Fecha:", "class Regla_SQL_01:").replace("id = ID", 'id = "SQL-01"') in m.leer(MODULO), m.leer(MODULO)
        codigo, _, err = m.hook("db/y.sql", "SELECT Fecha FROM ventas\n")
        assert codigo == 2 and "Fecha no: usa ahora()" in err, (codigo, err)
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--regla", str(nueva), "--motivo", "x"), "SQL-01 ya es así")
        nueva.write_bytes(FECHA.replace("class Fecha:", "class a:").replace("usa ahora()", "con ahora()").encode("utf-8"))
        assert m.corregir("SQL-01", "--regla", str(nueva)) and m.leer(MODULO).count("class Regla_SQL_01:") == 1
        nueva.write_bytes(FECHA.replace("self.patron", "Fecha.patron").encode("utf-8"))
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--regla", str(nueva), "--motivo", "x"), "Fecha", "`self`", "Regla_SQL_01")
        nueva.write_bytes(FECHA.replace("self.patron", "Regla_SQL_01.patron").replace("class Fecha:", "class Regla_SQL_01:").encode("utf-8"))
        m.corregir("SQL-01", "--regla", str(nueva))
        assert m.hook("db/z.sql", "SELECT Fecha FROM z\n")[0] == 2, "con el nombre que ya tiene, no hay nada que cambiar"


def test_corregir_y_retirar_cuentan_las_lineas_como_python_y_no_tocan_los_textos_de_otra_regla():
    texto_largo = 'class Larga:\n    id = "SQL-03"\n    sembrado = "TRUNCATE t"\n    nota = \'\'\'uno\n\n\n\n\nREGLAS += (Regla_SQL_02(),)\n\'\'\'\n'
    texto_largo += '\n    def verificar(self, ctx):\n        return []\n\n\nREGLAS += (Larga(),)\n'
    with mundo() as m:
        m.poner({MODULO: "# uno\x0cdos\u2028tres\n" + m.leer(MODULO), EVIDENCIA: m.leer(EVIDENCIA)})
        m.commitear()
        m.con_simple()
        m.con_simple(busca="DROP", error="DROP TABLE t", mensaje="sin\u2028DROP")
        m.poner({MODULO: m.leer(MODULO) + "\n\n" + texto_largo, MATRIZ: m.leer(MATRIZ) + 'SQL-03,memoria:x,CE,evidencia,,,"dos\nlíneas",x\n',
                 EVIDENCIA: m.leer(EVIDENCIA) + "SQL-03: x.\n"})
        m.commitear()
        m.corregir("SQL-01", "--salvo", "notas")
        assert m.leer(MODULO).startswith("# uno\x0cdos\u2028tres\n") and 'salvo = (re.compile(r"notas"),)' in m.leer(MODULO), m.leer(MODULO)
        codigo, ensayo, err = m.correr("--retira", "SQL-02", "--motivo", "x")
        assert (codigo, err) == (0, ""), (codigo, ensayo, err)
        codigo, out, err = m.correr("--retira", "SQL-02", "--motivo", "x", "--aplicar", clave_de(ensayo))
        assert (codigo, err) == (0, "") and texto_largo in m.leer(MODULO) and "class Regla_SQL_02" not in m.leer(MODULO), (codigo, out, err, m.leer(MODULO))
        assert [f["destino"] for f in m.filas()] == ["chequeo", "descarte", "evidencia"] and m.filas()[2]["resumen"] == "dos\nlíneas", m.leer(MATRIZ)


def test_corrige_sin_mas_opciones_dice_como_apagarla_con_la_ruta_de_su_nota_en_cada_clase_de_regla():
    def dice_como(m, id_, *pedazos):
        ruta = m.raiz / ".claude" / "registro" / "disputas" / (id_ + ".md")
        assert ruta.is_absolute() and not ruta.exists(), ruta
        return nada_cambio(m, lambda: m.correr("--corrige", id_), str(ruta), *pedazos)

    apagarla = ("Solo si el usuario no quiere corregirla ahora, crea `", "la apaga para todo el equipo, también para los errores de verdad.")
    with mundo() as m:
        m.con_simple()
        dice_como(m, "SQL-01", "--salvo", *apagarla)
    with mundo() as m:
        a_mano(m)
        dice_como(m, "SQL-01", "está escrita a mano", "class SinDrop:", *apagarla)
        m.poner({MODULO: A_MANO.replace('id = "SQL-01"', 'id = "SQL-" + "01"')})
        m.commitear()
        dice_como(m, "SQL-01", "no se sabe con certeza", *apagarla)
    with mundo() as m:
        con_un_paquete(m)
        dice_como(m, "ALF-01", "paquete alfa", "Solo si el usuario no quiere corregirla ahora, crea")


def test_corregir_no_adivina_y_dice_que_hacer():
    calibrar = "--calibrar sql"
    with mundo() as m:
        a_mano(m)
        casos = ((A_MANO.replace('id = "SQL-01"', 'id = "SQL-" + "01"'), ("SQL-01", MODULO, calibrar)),
                 (A_MANO.replace("REGLAS = (SinDrop()", 'class Otra:\n    id = "SQL-01"\n\n\nREGLAS = (SinDrop()'), ("SQL-01", MODULO, calibrar)))
        for modulo, pedazos in casos:
            m.poner({MODULO: modulo})
            m.commitear()
            nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--busca", "x", "--mensaje", "y", "--motivo", "z"), *pedazos)
        m.poner({MODULO: A_MANO})
        m.commitear()
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-09", "--salvo", "x", "--motivo", "z"), "SQL-09", "SQL-01, SQL-02")
        nada_cambio(m, lambda: m.correr("--corrige", "ZZZ-01", "--salvo", "x", "--motivo", "z"), "ZZZ-01", codigo=2)
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--salvo", "x", "--motivo", "z"), "--busca", "--mensaje", "class SinDrop:")
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01", "--busca", "TRUNCATE", "--mensaje", "y", "--motivo", "z"), "no está en el error")
        assert m.correr("--corrige", "SQL-01", "--resumen", "otra cosa", "--salvo", "x", "--motivo", "z")[0] == 2
        m.poner({MATRIZ: FILAS_A_MANO + "SQL-03,memoria:x,CE,pasiva,,,una pasiva,(a) x\nSQL-04,memoria:x,CE,descarte,,,vieja,\"reemplazada por SQL-01, viva en abc1234\"\n"})
        m.commitear()
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-03", "--salvo", "x", "--motivo", "z"), "pasiva", CAPA)
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-04", "--salvo", "x", "--motivo", "z"), "retirada")
    with mundo() as m:
        con_un_paquete(m)
        nada_cambio(m, lambda: m.correr("--corrige", "ALF-01", "--salvo", "x", "--motivo", "z"), "paquete alfa", "https://example.com/alfa.git", "/odd-ws:paquetes", str(m.raiz / ".claude" / "registro" / "disputas" / "ALF-01.md"))


def test_corregir_sin_decir_que_cambia_muestra_como_es_hoy():
    with mundo() as m:
        con_archivos(m, "db/lib.sql")
        m.con_simple("--fuera-de", "db/lib.sql")
        err = nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "--busca", "--salvo", "--fuera-de")
        assert "Solo si el usuario no quiere corregirla ahora, crea `%s` con lo que frenó" % (m.raiz / ".claude" / "registro" / "disputas" / "SQL-01.md") in err, err
        assert "busca `SELECT\\s+\\*` en cada línea nueva, menos en db/lib.sql." in err and "nombra las columnas" in err, err
        for falta in (("--corrige", "SQL-01", "--salvo", "x"), ("--busca", "x", "--mensaje", "y", "--ruta", "db/a.sql", "--error", "x")):
            codigo, _, err = m.correr(*falta)
            assert codigo == 2 and "--motivo" in err, (falta, codigo, err)


def test_corregir_el_mensaje_cambia_tambien_lo_que_el_agente_lee_en_el_primer_toque():
    with mundo() as m:
        m.con_simple()
        viejo = m.filas()[0]["resumen"]
        cambio = ("--corrige", "SQL-01", "--mensaje", "pide las columnas, con su alias", "--motivo", "faltaba el alias")
        ensayo = m.correr(*cambio)[1]
        assert m.correr(*cambio, "--aplicar", clave_de(ensayo))[0] == 0 and viejo != m.filas()[0]["resumen"] == "pide las columnas, con su alias", m.filas()
        m.poner({MATRIZ: m.leer(MATRIZ).replace("pide las columnas, con su alias", "un resumen escrito a mano")})
        m.commitear()
        otro = ("--corrige", "SQL-01", "--mensaje", "nombra las columnas", "--motivo", "más claro")
        ensayo = m.correr(*otro)[1]
        assert "sigue diciendo «un resumen escrito a mano»" in ensayo, ensayo
        assert m.correr(*otro, "--aplicar", clave_de(ensayo))[0] == 0 and m.filas()[0]["resumen"] == "un resumen escrito a mano", m.filas()
        ensayo = m.correr("--corrige", "SQL-01", "--salvo", "^--", "--motivo", "saltó en un comentario")[1]
        assert "sigue diciendo" not in ensayo, "si el mensaje no cambia, el resumen no viene al caso"


def test_el_ensayo_dice_si_otra_regla_ya_atrapa_el_error_o_salta_con_lo_que_pide_la_nueva():
    with mundo() as m:
        assert "ya atrapa" not in m.simple()[1], "control: la primera"
        m.con_simple()
        repetida = m.simple(mensaje="sin asterisco")[1]
        assert "SQL-01 ya atrapa este error" in repetida and "--retira SQL-01 --motivo 'reemplazada por SQL-02'" in repetida, repetida
        otra = m.simple(busca="DROP", error="DROP TABLE t", mensaje="sin DROP")[1]
        assert "ya atrapa" not in otra and "SQL-01" not in otra, otra
        opuesta = m.simple(busca="SELECT id", error="SELECT id FROM t", mensaje="usa SELECT * FROM t, y no las columnas una por una")[1]
        assert "SQL-01 salta con lo que pide tu mensaje" in opuesta and "ya atrapa" not in opuesta and "--retira SQL-01" in opuesta, opuesta
        rotas = ("raise RuntimeError('boom')", "raise SystemExit(3)", "return 42", "return [{'id': 'SQL-07'}]")
        for n, cuerpo in enumerate(rotas):
            nombre = "Rota%d" % n
            m.poner({MODULO: "%s\n\nclass %s:\n    id = 'SQL-0%d'\n\n    def verificar(self, ctx):\n        %s\n\n\nREGLAS = (%s(), *REGLAS)\n"
                     % (m.leer(MODULO).rstrip(), nombre, 6 + n, cuerpo, nombre)})
        m.commitear()
        assert "SQL-01 ya atrapa este error" in m.simple(mensaje="sin asterisco")[1], "una vecina rota no calla a las demás"


def test_lo_que_muestra_corrige_de_una_regla_con_codigo_se_puede_devolver_tal_cual():
    for modulo in (A_MANO, A_MANO.replace('id = "SQL-01"', "id = 'SQL-01'  # la de siempre")):
        with mundo() as m:
            a_mano(m, modulo)
            err = nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "class SinDrop:")
            clase = err.partition("Hoy es:\n")[2].partition("\n" + SIN_ESCRIBIR)[0] + "\n"
            assert "    id = ID" in clase and "SQL-01" not in clase, clase

            def devolver(texto, *args):
                return m.correr("--corrige", "SQL-01", "--motivo", "x", "--regla", "-", *args, entrada=texto.encode("utf-8"))
            if modulo == A_MANO:
                nada_cambio(m, lambda: devolver(clase), "SQL-01 ya es así")
            otra = clase.replace("PATRON.search(t)", 'PATRON.search(t) and "notas" not in t')
            codigo, ensayo, err = devolver(otra)
            assert (codigo, err) == (0, ""), (codigo, ensayo, err)
            codigo, out, err = devolver(otra, "--aplicar", clave_de(ensayo))
            assert (codigo, err) == (0, ""), (codigo, out, err)
            assert m.pueden() == ["SQL-01", "SQL-02"] and saltan(m, "a.sql", "DROP TABLE notas", "DROP TABLE t") == [2], m.leer(MODULO)


def test_el_ensayo_dice_si_el_error_es_una_linea_vieja_que_ya_no_esta_en_su_archivo():
    dice = "Esa línea ya estaba en el último commit, en %s."
    pregunta = "Falta la línea nueva que se corrigió: repite el ensayo con ella en --error. Solo si es esta misma, con su sí a este ensayo, el mismo comando con --aplicar "
    vieja = dict(busca=r"\btotal\b", error="SELECT total FROM pedidos;", mensaje="no va")
    with mundo() as m:
        m.poner({"db/pedidos.sql": "SELECT id FROM a\n  SELECT total FROM pedidos;\n", "db/b.sql": "SELECT total FROM pedidos;\n"}, m.api)
        m.commitear(en=m.api)
        def callado(porque, **piezas):
            out = m.simple(**dict(vieja, **piezas))[1]
            assert "ya estaba en el último commit" not in out and "Falta la línea nueva" not in out and " --aplicar " in out, (porque, out)
            return out
        assert "falta corregir el error aquí" in callado("sigue en el disco: eso ya lo dice el ensayo")
        callado("es una copia de una vieja de otro archivo", ruta="db/nuevo.sql")
        m.poner({"db/pedidos.sql": "SELECT id FROM a\n  SELECT total FROM pedidos;\nSELECT promedio FROM pedidos;\n"}, m.api)
        callado("sigue en el disco, aunque el archivo sume otra línea")
        m.poner({"db/pedidos.sql": "SELECT id FROM a\n  SELECT suma FROM pedidos;\n"}, m.api)
        callado("llegó a un commit y se corrigió en el disco, sin sumar ninguna línea: es esa")
        m.poner({"db/pedidos.sql": "SELECT id FROM a\n  SELECT suma FROM pedidos;\nSELECT promedio FROM pedidos;\n"}, m.api)
        codigo, out, err = m.simple(**vieja)
        assert (codigo, err) == (0, "") and dice % "db/pedidos.sql:2" in out.splitlines() and out.splitlines()[-1].startswith(pregunta), (codigo, out, err)
        assert m.simple("--aplicar", clave_de(out), **vieja)[0] == 0, "no lo rechaza: puede ser esa"
        m.git("reset", "-q", "--hard", "HEAD~1")
        callado("la que escribió el agente nunca llegó a un commit", error="SELECT totalPromedio, total FROM pedidos;")
        callado("una ruta que sale del repo no se mira", ruta="db/no/existe.sql")


def test_una_regla_que_ajusta_su_salida_se_puede_ensayar():
    import graduar

    def principal(argv):
        for flujo in (sys.stdout, sys.stderr):
            flujo.reconfigure(encoding="utf-8", errors="replace")
            flujo.buffer.write(b"")
            print("reglas: ñ → %s" % argv[0], file=flujo)

    def suelta(argv):
        for nombre in ("stdout", "stderr"):
            setattr(sys, nombre, io.TextIOWrapper(getattr(sys, nombre).detach(), encoding="utf-8"))
        principal(argv)

    for ajuste in (principal, suelta):
        assert graduar._correr(ajuste, "a") == (["reglas: ñ → a"], ["ñ → a"]), ajuste.__name__


def test_una_regla_con_codigo_toma_la_capa_de_la_ruta_de_su_sembrado():
    capas = {"sql": {"extensions": [".sql"], "repos": ["api"], "rule_prefix": "SQL"}, "docs": {"extensions": [".md"], "repos": ["api"], "rule_prefix": "DOC"}}
    pedido = ("--resumen", "x", "--motivo", "y", "--regla", "-")
    with mundo(capas=capas) as m:
        codigo, out, err = m.correr(*pedido, entrada=REGLA.encode("utf-8"))
        assert (codigo, err) == (0, "") and out.startswith("Ensayo de SQL-01"), (codigo, out, err)
        codigo, out, err = m.correr(*pedido, entrada=REGLA.replace("db/pedidos.sql", "Makefile").encode("utf-8"))
        assert codigo == 2 and "--capa" in err and "docs, sql" in err, (codigo, out, err)
        for rota in (b"class X(:\n", b'class X:\n    sembrado = {"ruta": 5}\n'):
            codigo, out, err = m.correr(*pedido, entrada=rota)
            assert codigo == 2 and "--capa" in err, (codigo, out, err)


def test_varias_reglas_ensayadas_juntas_se_aplican_una_tras_otra_con_su_clave():
    otra = {"busca": r"(?i)\bdrop\b", "mensaje": "sin DROP", "error": "DROP TABLE t"}
    with mundo() as m:
        ensayos = [m.simple()[1], m.simple(**otra)[1]]
        for piezas, ensayo in zip(({}, otra), ensayos):
            codigo, out, err = m.simple("--aplicar", clave_de(ensayo), **piezas)
            assert (codigo, err) == (0, ""), (codigo, out, err)
        assert m.pueden() == ["SQL-01", "SQL-02"]


def test_un_texto_que_empieza_con_guiones_es_el_valor_de_su_opcion():
    with mundo() as m:
        codigo, ensayo, err = m.simple("--salvo", "--dry-run", busca="--force", mensaje="--force no va", error="--force")
        assert (codigo, err) == (0, "") and "Busca `--force` en cada línea nueva, salvo si tiene `--dry-run`" in ensayo, (codigo, ensayo, err)


def test_corregir_dice_de_una_vez_que_falta_el_motivo():
    with mundo() as m:
        m.con_simple()
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "--motivo '<qué pasó>'")
    with mundo() as m:
        a_mano(m)
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "--motivo '<qué pasó>'", "class SinDrop:")


def test_corregir_conserva_lo_viejo_aceptado_propone_lo_nuevo_y_no_lo_anota_como_escape():
    with mundo() as m:
        con_codigo_viejo(m)
        m.poner({"db/d.sql": "select * from d\n"}, m.api)
        m.commitear(en=m.api)
        m.con_simple()
        assert len(aceptado(m)) == 2
        ensayo, _ = m.corregir("SQL-01", "--busca", r"(?i)SELECT\s+\*")
        assert "lo que ya estaba (4 lugares) no se frena" in ensayo and "db/d.sql:1: select * from d" in ensayo and "entró después" not in ensayo, ensayo
        assert len(aceptado(m)) == 3 and m.pueden() == ["SQL-01"] and not (m.raiz / ESCAPES).exists(), m.leer(LINEA_BASE)


# ---------------------------------------------------------------- retirar una regla

def test_retirar_una_regla_quita_su_clase_su_evidencia_su_calibracion_y_su_disputa_y_deja_su_fila():
    with mundo() as m:
        con_codigo_viejo(m)
        m.con_simple()
        solo_una = m.leer(MODULO)
        m.con_simple(busca="DROP", error="DROP TABLE t", mensaje="sin DROP", motivo="borró, de más")
        disputar(m, "SQL-02", commiteada=True)
        viva = m.git("rev-parse", "--short", "HEAD")
        antes = m.estado()
        codigo, ensayo, err = m.correr("--retira", "SQL-02", "--motivo", "reemplazada por SQL-01")
        assert (codigo, err) == (0, "") and m.estado() == antes, (codigo, ensayo, err)
        assert ensayo.startswith("Ensayo del retiro de SQL-02: no se escribió nada.") and "sin DROP" in ensayo and "Deja de vigilar" in ensayo, ensayo
        assert "Borra la nota que dice que se equivoca" in ensayo and not DE_ADENTRO.search(ensayo) and "Además" not in ensayo, ensayo
        nada_cambio(m, lambda: m.correr("--retira", "SQL-02", "--motivo", "reemplazada por SQL-01", "--aplicar"), "ensayo")
        nada_cambio(m, lambda: m.correr("--retira", "SQL-02", "--motivo", "otro", "--aplicar", clave_de(ensayo)), "ensayo")
        codigo, out, err = m.correr("--retira", "SQL-02", "--motivo", "reemplazada por SQL-01", "--aplicar", clave_de(ensayo))
        assert (codigo, err) == (0, "") and "SQL-02 quedó retirada" in out, (codigo, out, err)
        assert m.leer(MODULO).startswith(solo_una.rstrip()) and "SQL_02" not in m.leer(MODULO) and "SQL-02" not in m.leer(EVIDENCIA) and "SQL-01" in m.leer(EVIDENCIA)
        fila = m.filas()[1]
        assert (fila["id"], fila["destino"], fila["resumen"]) == ("SQL-02", "descarte", "sin DROP"), fila
        assert fila["motivo"] == "reemplazada por SQL-01, viva en %s" % viva, fila
        assert m.pueden() == ["SQL-01"] and m.matriz_en_verde() and m.reglas("--test", "sql")[0] == 0 and "SQL-02" not in m.leer(CALIBRACION)
        assert m.git("status", "--porcelain") == "" and m.git("log", "-1", "--format=%s%n%b").strip() == "chore(reglas): retira SQL-02\nreemplazada por SQL-01"
        assert ".claude/registro/disputas/SQL-02.md" in m.del_commit(), m.del_commit()
        nada_cambio(m, lambda: m.correr("--retira", "SQL-01", "--motivo", "ya no hace falta"), "la fila de SQL-02 dice «reemplazada por SQL-01»",
                    "--motivo 'reemplazada por <ID>'", MATRIZ, "«retirada: ")
        assert m.leer(EVIDENCIA).endswith("\n\nSQL-01: pidió las columnas.\n"), m.leer(EVIDENCIA)
        m.poner({EVIDENCIA: m.leer(EVIDENCIA) + "sigue en otra línea,\n  y en otra más.\n\n  - Y un párrafo suyo.\n\nSQL-07: otra.\n\nUna nota suelta.\n"})
        m.poner({MATRIZ: m.leer(MATRIZ).replace("reemplazada por SQL-01, viva", "retirada: x, viva")})
        m.commitear()
        codigo, ensayo, err = m.correr("--retira", "SQL-01", "--motivo", "x")
        assert (codigo, err) == (0, ""), (codigo, ensayo, err)
        assert m.correr("--retira", "SQL-01", "--motivo", "x", "--aplicar", clave_de(ensayo))[0] == 0
        assert m.leer(EVIDENCIA) == "# Evidencia de las reglas\n\nAquí se anota.\n\nSQL-07: otra.\n\nUna nota suelta.\n", m.leer(EVIDENCIA)
    with mundo() as m:
        con_codigo_viejo(m)
        m.con_simple()
        codigo, ensayo, err = m.correr("--retira", "SQL-01", "--motivo", "ya no hace falta")
        codigo, out, err = m.correr("--retira", "SQL-01", "--motivo", "ya no hace falta", "--aplicar", clave_de(ensayo))
        assert (codigo, err) == (0, "") and m.pueden() == [] and json.loads(m.leer(LINEA_BASE))["capas"] == {} and m.matriz_en_verde(), "también la última: %s" % ((codigo, out, err),)
        assert m.simple()[1].startswith("Ensayo de SQL-02:"), "su id no se reutiliza"


def test_retirar_una_pasiva_quita_su_linea_y_su_evidencia_y_deja_su_fila():
    with mundo() as m:
        opciones = ("--destino", "pasiva", "--severidad", "WARNING")
        m.aplicar("ID: Un importe con IVA lo dice en su nombre (WARNING)", *opciones, motivo="(a) el nombre no lo dice")
        sola = m.leer(CAPA)
        m.aplicar("- ID: La segunda (WARNING)", *opciones, motivo="(b) hace falta un AST")
        antes = m.estado()
        codigo, ensayo, err = m.correr("--retira", "SQL-02", "--motivo", "la convención cambió")
        assert (codigo, err) == (0, "") and m.estado() == antes, (codigo, ensayo, err)
        assert "Ya no se le recuerda al agente" in ensayo and "Deja de vigilar" not in ensayo and CALIBRACION not in ensayo and MODULO not in ensayo, ensayo
        codigo, out, err = m.correr("--retira", "SQL-02", "--motivo", "la convención cambió", "--aplicar", clave_de(ensayo))
        assert (codigo, err) == (0, "") and m.leer(CAPA) == sola, (codigo, out, err)
        assert m.del_commit() == [EVIDENCIA, MATRIZ, CAPA] and "SQL-02" not in m.leer(EVIDENCIA) and m.matriz_en_verde()
        fila = m.filas()[1]
        assert fila["destino"] == "descarte" and fila["motivo"].startswith("la convención cambió, viva en "), fila
        codigo, ensayo, err = m.correr("--retira", "SQL-01", "--motivo", "tampoco")
        assert m.correr("--retira", "SQL-01", "--motivo", "tampoco", "--aplicar", clave_de(ensayo))[0] == 0 and m.matriz_en_verde()
        assert "<!-- no-negociables -->\n<!-- /no-negociables -->" in m.leer(CAPA), m.leer(CAPA)
        m.aplicar("ID: La tercera (WARNING)", *opciones, motivo="(b) hace falta un AST")
        assert "<!-- no-negociables -->\nSQL-03: La tercera (WARNING)\n<!-- /no-negociables -->" in m.leer(CAPA), m.leer(CAPA)


def test_una_pasiva_de_varias_lineas_o_repetida_y_un_guard_se_retiran_a_mano_y_dice_donde():
    with mundo() as m:
        opciones = ("--destino", "pasiva", "--severidad", "WARNING")
        m.aplicar("ID: Un importe con IVA lo dice en su nombre (WARNING)", *opciones, motivo="(a) el nombre no lo dice")
        una = "SQL-01: Un importe con IVA lo dice en su nombre (WARNING)\n"
        for texto in (una + "  y sigue aquí\n", "SQL-01: Una (WARNING)\nSQL-01: Dos (WARNING)\n", una + "Salvo en los reportes.\n",
                      una + "\nSalvo en los reportes.\n", una + "```sql\nSELECT 1\n```\n", una + "### Salvo\n", "Un importe con IVA lo dice en su nombre.\nEs SQL-01 (WARNING)\n"):
            m.poner({CAPA: m.leer(CAPA).replace("SQL-01: Un importe con IVA lo dice en su nombre (WARNING)\n", texto)})
            m.commitear()
            nada_cambio(m, lambda: m.correr("--retira", "SQL-01", "--motivo", "x"), "SQL-01", CAPA, EVIDENCIA, "`descarte`")
            m.git("revert", "--no-edit", "HEAD")
        nada_cambio(m, lambda: m.correr("--corrige", "SQL-01"), "destino pasiva", CAPA)


def test_retirar_una_pasiva_entre_otras_no_toca_a_sus_vecinas():
    with mundo() as m:
        opciones = ("--destino", "pasiva", "--severidad", "WARNING")
        for texto in ("ID: Una (WARNING)", "- **ID**: Dos (WARNING)", "- `ID` Tres (WARNING)"):
            m.aplicar(texto, *opciones, motivo="(b) hace falta un AST")
        antes = m.leer(CAPA)
        ensayo = m.correr("--retira", "SQL-02", "--motivo", "x")[1]
        assert m.correr("--retira", "SQL-02", "--motivo", "x", "--aplicar", clave_de(ensayo))[0] == 0
        assert m.leer(CAPA) == antes.replace("- **SQL-02**: Dos (WARNING)\n", ""), m.leer(CAPA)


def test_retirar_una_regla_escrita_a_mano_dice_que_quitar_y_no_escribe():
    with mundo() as m:
        a_mano(m)
        nada_cambio(m, lambda: m.correr("--retira", "SQL-01", "--motivo", "x"), "SinDrop", "REGLAS", MODULO, "descarte", "--calibrar sql")
        nada_cambio(m, lambda: m.correr("--retira", "SQL-09", "--motivo", "x"), "SQL-09", "SQL-01, SQL-02")
        for args in (("--retira", "SQL-01"), ("--retira", "SQL-01", "--motivo", "x", "--salvo", "y"), ("--retira", "SQL-01", "--motivo", "x", "--corrige", "SQL-02"),
                     ("--retira", "SQL-01", "--motivo", "x", "--evidencia", "y"), ("--retira", "SQL-01", "--motivo", "x", "--legado", "3f2a9c1b0d4e")):
            assert m.correr(*args)[0] == 2, args


def test_retirar_una_regla_de_la_que_sale_otra_no_escribe_nada():
    hija = '\n\nclass Hija(Regla_SQL_01):\n    id = "SQL-02"\n\n\nREGLAS += (Hija(),)\n'
    with mundo() as m:
        m.con_simple()
        m.poner({MODULO: m.leer(MODULO) + hija, MATRIZ: m.leer(MATRIZ) + "SQL-02,memoria:x,CE,chequeo,CRITICAL,,una hija,x\n",
                 EVIDENCIA: m.leer(EVIDENCIA) + "SQL-02: x.\n"})
        m.commitear()
        nada_cambio(m, lambda: m.correr("--retira", "SQL-01", "--motivo", "x"), "SQL-01 está escrita a mano", "Regla_SQL_01")


# ---------------------------------------------------------------- el error que llegó a un commit

def test_un_error_que_llego_a_un_commit_es_su_ubicacion_de_git_el_sembrado_y_el_origen():
    with mundo() as m:
        m.poner({"db/ventas.sql": "SELECT 1\nSELECT * FROM ventas\n"}, m.api)
        malo = m.commitear(en=m.api)
        m.poner({"db/ventas.sql": "SELECT 1\nSELECT id FROM ventas\n"}, m.api)
        m.commitear("fix(db): sin asterisco", en=m.api)
        codigo, out, err = m.reglas("--incidente", "api", "--commit", "HEAD")
        ubicacion = out.splitlines()[0]
        assert codigo == 0 and ubicacion == "api:db/ventas.sql@%s:1-2" % malo, (codigo, out, err)
        con_ubicacion = REGLA.replace(SEMBRADO_DE_LA_REGLA, '{"ubicacion": "%s"}' % ubicacion)
        codigo, out, err = m.graduar(con_ubicacion)
        assert (codigo, err) == (0, "") and "    SELECT 1\n    SELECT * FROM ventas\n" in out and "db/ventas.sql" in out, (codigo, out, err)
        m.aplicar(con_ubicacion)
        assert m.filas()[0]["origen"] == ubicacion.partition(":")[2] and m.matriz_en_verde(), m.filas()
        assert "`%s`" % ubicacion in m.leer(EVIDENCIA), m.leer(EVIDENCIA)
        nada_cambio(m, lambda: m.graduar(regla(), "--incidente", ubicacion), "--incidente", "`sembrado`", codigo=2)
        nada_cambio(m, lambda: m.graduar(REGLA.replace("SinAsterisco", "Otra").replace(SEMBRADO_DE_LA_REGLA, '{"ubicacion": "api:db/no.sql@%s:1-1"}' % malo)),
                    "db/no.sql")


def test_el_incidente_de_una_pasiva_o_un_guard_es_su_origen_y_va_en_la_evidencia():
    with mundo() as m:
        ubicacion = "api:db/pedidos.sql@%s:1-1" % m.git("rev-parse", "HEAD", en=m.api)
        codigo, out, err = m.graduar("ID: algo", "--destino", "pasiva", "--incidente", ubicacion, motivo="(a) x")
        assert (codigo, err) == (0, "") and "    SELECT id, total FROM pedidos" in out, (codigo, out, err)
        m.aplicar("ID: algo", "--destino", "pasiva", "--incidente", ubicacion, motivo="(a) x")
        m.aplicar(json.dumps(GUARD), "--destino", "guard", "--incidente", ubicacion)
        assert [f["origen"] for f in m.filas()] == [ubicacion.partition(":")[2]] * 2 and m.matriz_en_verde(), m.filas()
        assert m.leer(EVIDENCIA).count("Incidente: `%s`." % ubicacion) == 2, m.leer(EVIDENCIA)
        m.aplicar("ID: otra", "--destino", "pasiva", "--incidente", ubicacion, "--origen", "memoria:x", motivo="(a) x")
        assert m.filas()[-1]["origen"] == "memoria:x" and m.leer(EVIDENCIA).count("Incidente: `%s`." % ubicacion) == 3, "los dos: manda --origen, y el error se cita"


def test_cerrar_pasa_su_origen_y_su_evidencia_y_deja_el_commit_para_el_final():
    with mundo() as m:
        origen = "tickets/T-1/CLAUDE.md@abc1234:3-4"
        cabeza = m.git("rev-parse", "HEAD")
        out = m.aplicar(REGLA, "--sin-commit", "--origen", origen, "--evidencia", "sembrada de `api:CLAUDE.md@abc1234:1-2`", "--tipo", "CC")
        assert m.git("rev-parse", "HEAD") == cabeza and out.splitlines() == ["SQL-01 quedó escrita. Falta commitear:", *("  " + ruta for ruta in (MODULO, MATRIZ, EVIDENCIA, CALIBRACION)),
                                                                              "Desde ahora bloquea ese error en lo que se escriba."], out
        assert m.git("diff", "--cached", "--name-only") == "", "no stagea"
        m.aplicar(regla(), "--sin-commit", "--origen", "memoria:sin-drop")
        assert [(f["id"], f["origen"], f["tipo"]) for f in m.filas()] == [("SQL-01", origen, "CC"), ("SQL-02", "memoria:sin-drop", "CE")]
        assert "\nSQL-01: sembrada de `api:CLAUDE.md@abc1234:1-2`" in m.leer(EVIDENCIA), m.leer(EVIDENCIA)
        assert m.pueden() == ["SQL-01", "SQL-02"] and m.matriz_en_verde()
        nada_cambio(m, lambda: m.graduar(regla("Otra", "TRUNCATE", "TRUNCATE t"), "--origen", "no es un origen"), "origen", "no es un origen")


# ---------------------------------------------------------------- la regla que no sirve

def test_una_regla_que_no_sirve_sale_con_1_dice_por_que_y_no_escribe():
    casos = (
        (regla(patron="TRUNCATE"), ("SQL-01", "no atrapa")),
        (regla(sembrado=["DROP TABLE t", "ALTER TABLE t"]), ("no atrapa 1 de sus 2 sembrados",)),
        (regla().replace("t.strip()", "t.explota()"), ("AttributeError", "explota")),
        (regla().replace("self.id,", "ID,"), ("NameError", "ID")),
        (regla().replace("def verificar(self, ctx):", "def verificar(self, ctx)"), ("SyntaxError",)),
        (regla().replace("def verificar", "def revisar"), ("AttributeError", "verificar")),
        (regla().replace("    id = ID\n", ""), ("`id = ID`",)),
        (regla().replace("    id = ID\n", '    id = "SQL-01"\n'), ("`id = ID`",)),
        (regla().replace("    sembrado = 'DROP TABLE t'\n", ""), ("sembrado",)),
        (regla(sembrado={"ruta": "../a.sql", "texto": "DROP TABLE t"}), ("sembrado",)),
        (regla(sembrado={"ruta": "db\\a.sql", "texto": "DROP TABLE t"}), ("sembrado", "con / ")),
        (regla() + "\n\nREGLAS = (SinDrop(),)\n", ("quita", "REGLAS")),
        ("no es una clase\n", ("`id = ID`",)),
        (regla().encode("utf-16"), ("UTF-8",)),
    )
    with mundo() as m:
        antes = m.estado()
        for texto, pedazos in casos:
            for modo in ((), ("--aplicar",)):
                err = nada_cambio(m, lambda: m.graduar(texto, *modo), SIN_ESCRIBIR, *pedazos, antes=antes)
                assert "Traceback" not in err, err


def test_un_error_en_un_archivo_que_no_es_de_la_capa_no_entra_porque_la_regla_no_correria():
    with mundo(capas={"sql": {"extensions": [".sql"], "repos": ["api"], "rule_prefix": "SQL", "match": ["db/**"]}}) as m:
        antes = m.estado()
        for ruta in ("src/app.ts", "viejo/a.sql"):
            sembrado = {"ruta": ruta, "texto": "DROP TABLE t"}
            nada_cambio(m, lambda: m.graduar(regla(sembrado=sembrado)), "ninguna capa cubre %s, así que ahí no corre ningún chequeo" % ruta, antes=antes)
        assert m.graduar(regla(sembrado={"ruta": "db/a.sql", "texto": "DROP TABLE t"}))[0] == 0


def test_una_falla_de_la_matriz_sale_con_1_con_su_motivo():
    with mundo() as m:
        antes = m.estado()
        nada_cambio(m, lambda: m.graduar(REGLA, "--severidad", "WARNING"), "SQL-01", "severidad WARNING", antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, "--numeros", "16;151"), "numero 16", antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA.replace("CRITICAL", "ALTA")), "severidad 'ALTA'", antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, motivo="(a) no es determinista"), "(a)", antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, resumen="  "), "resumen vacio", antes=antes)


def test_una_regla_que_solo_pide_aviso_se_puede_poner_y_lo_dice():
    with mundo() as m:
        codigo, out, err = m.graduar(regla(modo="aviso"))
        assert (codigo, err) == (0, "") and "Solo avisa" in out and BLOQUEA not in out, (codigo, out, err)
        assert "Solo avisa" in m.aplicar(regla(modo="aviso")) and len(m.filas()) == 1


# ---------------------------------------------------------------- lo que ya está en el código

def con_codigo_viejo(m, veces=2):
    m.poner({"db/a.sql": "SELECT * FROM a\n" * veces, "db/b.sql": "SELECT * FROM b\n"}, m.api)
    m.commitear(en=m.api)


def aceptado(m, id_="SQL-01"):
    return [(e["ruta"], e["fragmento"], e["conteo"]) for e in json.loads(m.leer(LINEA_BASE))["capas"]["sql"][id_]["entradas"]]


def test_lo_que_ya_estaba_se_propone_con_su_archivo_y_su_linea_y_el_mismo_si_deja_la_regla_bloqueando():
    with mundo() as m:
        con_codigo_viejo(m)
        antes = m.estado()
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, "") and m.estado() == antes, (codigo, out, err)
        lineas = out.splitlines()
        i = lineas.index(BLOQUEA_LO_NUEVO % "3 lugares")
        assert lineas[i + 1:i + 4] == ["  db/a.sql:1: SELECT * FROM a", "  db/a.sql:2: SELECT * FROM a", "  db/b.sql:1: SELECT * FROM b"], out
        assert "en 4 archivos salta 3 veces" in out and "corregir" in out and "repite el ensayo" in out, out
        assert not DE_ADENTRO.search(out.replace(ESCAPES, "")), out
        _, puesta = m.con_el_si()
        assert (BLOQUEA_LO_NUEVO % "3 lugares")[:-1] + "." in puesta.splitlines() and "db/b.sql:1" not in puesta and "repite el ensayo" not in puesta, puesta
        assert m.del_commit() == sorted(DEL_CHEQUEO + [LINEA_BASE]) and m.pueden() == ["SQL-01"], m.del_commit()
        assert aceptado(m) == [("db/a.sql", "SELECT * FROM a", 2), ("db/b.sql", "SELECT * FROM b", 1)], m.leer(LINEA_BASE)


def citados(out):
    return [int(n) for n in re.findall(r"(?m)^  db/a\.sql:(\d+): ", out)]


def test_los_lugares_que_muestra_se_reparten_por_toda_la_lista_y_dejan_ver_lo_que_no_es_tuyo():
    with mundo() as m:
        m.poner({"cli/%02d.sql" % n: "SELECT * FROM a\n" for n in range(8)}, m.api)
        m.poner({"vendor/%02d.sql" % n: "SELECT * FROM v\n" for n in range(12)}, m.api)
        m.commitear(en=m.api)
        out = m.graduar()[1]
        vistos = re.findall(r"(?m)^  (\S+\.sql):1: ", out)
        assert vistos == sorted(vistos) and vistos == ["cli/00.sql", "cli/04.sql", "vendor/01.sql", "vendor/06.sql", "vendor/11.sql"], out
        assert "Salta en 20 lugares que ya estaban" in out and "  y 15 más, repartidos entre estos" in out.splitlines(), out


def lugares(m, textos):
    m.poner({"db/a.sql": "".join(texto + "\n" for texto in textos)}, m.api)
    m.commitear(en=m.api)


def test_con_pocos_lugares_dice_cuantos_son_y_con_10_o_mas_pide_elegir_entre_acotar_y_aceptar():
    for textos in (["SELECT * FROM a"] * 9, ["SELECT * FROM t%d" % n for n in range(9)]):
        with mundo() as m:
            lugares(m, textos)
            codigo, out, err = m.graduar()
            assert (codigo, err) == (0, "") and BLOQUEA_LO_NUEVO % "9 lugares" in out.splitlines(), (codigo, out, err)
            assert citados(out) == [1, 3, 5, 7, 9] and "  y 4 más, repartidos entre estos" in out.splitlines(), out
            assert "Elige" not in out and CUENTALO + "Con su sí a este ensayo, el mismo comando con --aplicar " in out, out
    with mundo() as m:
        lugares(m, ["SELECT * FROM a"] * 5)
        out = m.graduar()[1]
        assert citados(out) == [1, 2, 3, 4, 5] and "repartidos" not in out, out
    for textos in (["SELECT * FROM a"] * 12, ["SELECT * FROM t%d" % n for n in range(12)]):
        with mundo() as m:
            lugares(m, textos)
            codigo, out, err = m.graduar()
            lineas = out.splitlines()
            i = next(n for n, linea in enumerate(lineas) if linea.startswith("Salta en 12 lugares que ya estaban"))
            assert (codigo, err) == (0, "") and "muchos" in lineas[i] and "Elige" in lineas[i], (codigo, out, err)
            assert "demasiado amplia" in lineas[i + 1] and "repite el ensayo" in lineas[i + 1], out
            assert lineas[i + 2].endswith("bloquea lo nuevo; lo que ya estaba (12 lugares) no se frena:"), out
            assert lineas[i + 3] == "  db/a.sql:1: " + textos[0] and citados(out) == [1, 3, 6, 9, 12] and lineas[i + 8] == "  y 7 más, repartidos entre estos", out
            assert re.fullmatch(re.escape(CUENTALO) + r"Si elige aceptarlos, el mismo comando con --aplicar [0-9a-f]{6}\.", lineas[-1]) and not DE_ADENTRO.search(out), out
            _, puesta = m.con_el_si()
            assert (BLOQUEA_LO_NUEVO % "12 lugares")[:-1] + "." in puesta.splitlines() and "Elige" not in puesta, puesta
            assert sum(n for _, _, n in aceptado(m)) == 12 and m.pueden() == ["SQL-01"], m.leer(LINEA_BASE)


def test_una_regla_que_no_acepta_todo_lo_viejo_se_puede_poner_y_queda_avisando():
    with mundo() as m:
        con_codigo_viejo(m)
        m.poner({"db/c.sql": "SELECT * FROM c\n"}, m.api)
        out = m.aplicar()
        assert "Solo avisa" in out and m.pueden() == [] and m.del_commit() == sorted(DEL_CHEQUEO + [ESCAPES]), (out, m.del_commit())
        assert m.hook("db/nuevo.sql", "SELECT * FROM n\n")[0] == 0


def test_el_error_que_se_acaba_de_corregir_no_se_acepta_y_el_ensayo_dice_que_falta_corregirlo():
    for repos_en in ("", "sub/"):
        with mundo() as m:
            if repos_en:
                m.poner({"sub/db/x.sql": "SELECT 1\n"}, m.api)
                m.poner({"workspace.local.json": json.dumps({"repos": {"api": {"path": str(m.api / "sub")}}})})
            m.poner({repos_en + "db/sello.sql": "SELECT 1\n  SELECT  * FROM pedidos\n", repos_en + "db/viejo.sql": "SELECT * FROM pedidos\n"}, m.api)
            malo = m.commitear("el agente escribe el error", en=m.api)
            for sembrado in ('{"ruta": "db/sello.sql", "texto": "SELECT * FROM pedidos"}',
                             '{"ubicacion": "api:%sdb/sello.sql@%s:1-2"}' % (repos_en, malo)):
                codigo, out, err = m.graduar(REGLA.replace(SEMBRADO_DE_LA_REGLA, sembrado))
                lineas = out.splitlines()
                i = next(n for n, linea in enumerate(lineas) if linea.startswith("Solo avisa"))
                assert (codigo, err) == (0, "") and lineas[i + 1:i + 3] == [
                    "  %sdb/sello.sql:2: SELECT * FROM pedidos (es el error que corregiste)" % repos_en, "Corrígelo y repite el ensayo."], (codigo, out, err)
            m.poner({repos_en + "db/sello.sql": "SELECT 1\nSELECT id FROM pedidos\n"}, m.api)
            m.con_el_si(REGLA.replace(SEMBRADO_DE_LA_REGLA, '{"ruta": "db/sello.sql", "texto": "SELECT * FROM pedidos"}'))
            assert aceptado(m) == [(repos_en + "db/viejo.sql", "SELECT * FROM pedidos", 1)], m.leer(LINEA_BASE)


def test_un_lugar_viejo_aceptado_que_se_corrige_y_se_commitea_bloquea_si_vuelve():
    with mundo() as m:
        con_codigo_viejo(m)
        m.con_el_si()
        assert m.hook("db/a.sql", "SELECT *  FROM a\nSELECT * FROM a\n")[0] == 0, "los dos siguen en HEAD"
        m.poner({"db/a.sql": "SELECT id FROM a\nSELECT * FROM a\n"}, m.api)
        m.commitear("corrige uno", en=m.api)
        codigo, out, err = m.hook("db/a.sql", "SELECT id FROM a\nSELECT * FROM a\nSELECT * FROM a\n")
        assert codigo == 2 and "(SQL-01)" in err and "- línea 3" in err, (codigo, out, err)
        assert m.hook("db/a.sql", "SELECT id FROM a\nSELECT *  FROM a\n")[0] == 0


def test_aplicar_no_acepta_codigo_viejo_que_el_ensayo_no_mostro():
    with mundo() as m:
        con_codigo_viejo(m)
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "sin --aplicar", SIN_ESCRIBIR)
        clave = re.search(r"--aplicar ([0-9a-f]{6})\.$", m.graduar()[1].rstrip("\n")).group(1)
        m.poner({"db/c.sql": "SELECT * FROM c\n"}, m.api)
        m.commitear("otra sesión commitea uno más", en=m.api)
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar", clave), "el código viejo que se aceptaría", "sin --aplicar", SIN_ESCRIBIR)
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar", clave, "--sin-commit"), "sin --aplicar", SIN_ESCRIBIR)
        m.con_el_si()
        assert ("db/c.sql", "SELECT * FROM c", 1) in aceptado(m), m.leer(LINEA_BASE)
    with mundo() as m:
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar", "abc123"), "sin --aplicar")
        m.graduar()
        con_codigo_viejo(m)
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "sin --aplicar")


def test_el_error_que_solo_esta_en_el_disco_no_se_acepta_y_el_ensayo_dice_donde_corregirlo():
    with mundo() as m:
        con_codigo_viejo(m)
        m.poner({"db/a.sql": "SELECT 1\nSELECT * FROM a\n", "db/nuevo.sql": "SELECT id\nSELECT * FROM n\n",
                 "db/b.sql": "SELECT * FROM b\nSELECT * FROM b\n"}, m.api)
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, "") and "Solo avisa" in out and "bloquea lo nuevo" not in out, (codigo, out, err)
        lineas = out.splitlines()
        i = next(n for n, linea in enumerate(lineas) if linea.startswith("Solo avisa"))
        assert "falta corregir" in lineas[i] and lineas[i + 1:i + 5] == [
            "  db/b.sql:1: SELECT * FROM b (sin commitear: 1 de sus 2 copias)", "  db/b.sql:2: SELECT * FROM b (sin commitear: 1 de sus 2 copias)",
            "  db/nuevo.sql:2: SELECT * FROM n (sin commitear)", "Corrígelo y repite el ensayo."], out
        assert not DE_ADENTRO.search(out), out
        assert "Solo avisa" in m.aplicar() and m.pueden() == [] and LINEA_BASE not in m.del_commit(), "no se acepta nada a medias"


def test_con_la_correccion_sin_commitear_se_acepta_lo_viejo_y_el_hook_lo_cuenta_igual():
    for fin, autocrlf in (("\n", "false"), ("\r\n", "true")):
        with mundo() as m:
            m.git("config", "core.autocrlf", autocrlf, en=m.api)
            viejo = "SELECT * FROM a\nSELECT 1\nSELECT * FROM a\nSELECT * FROM a\n"
            m.poner({"db/a.sql": viejo}, m.api)
            m.commitear(en=m.api)
            corregido = viejo.replace("SELECT * FROM a", "SELECT id FROM a", 1).replace("\n", fin)
            m.poner({"db/a.sql": corregido}, m.api)
            ensayo, _ = m.con_el_si()
            assert "db/a.sql:3" in ensayo and "db/a.sql:4" in ensayo and "db/a.sql:1:" not in ensayo, ensayo
            assert aceptado(m) == [("db/a.sql", "SELECT * FROM a", 2)] and m.pueden() == ["SQL-01"], m.leer(LINEA_BASE)
            assert m.git("status", "--porcelain", en=m.api) == " M db/a.sql", "no toca el repo de código"
            assert m.hook("db/otro.sql", "SELECT * FROM otro\n")[0] == 2, "lo nuevo en otro archivo bloquea"
            codigo, out, err = m.hook("db/a.sql", corregido.replace("SELECT 1", "SELECT 2"))
            assert codigo == 0 and "SQL-01" not in out + err, ("otra línea del archivo viejo no bloquea", codigo, out, err)
            codigo, out, err = m.hook("db/a.sql", corregido + "SELECT * FROM a" + fin)
            assert codigo == 2 and "SQL-01" in err, ("una copia más en el archivo viejo bloquea", codigo, out, err)


def test_lo_viejo_de_un_worktree_y_de_una_subcarpeta_del_repo_es_lo_de_su_head():
    with mundo() as m:
        m.poner({"db/a.sql": "SELECT * FROM a\n", "web/x.sql": "SELECT * FROM x\n"}, m.api)
        m.commitear(en=m.api)
        principal, rama = m.api, m.base / "rama"
        m.git("worktree", "add", "-q", "-b", "rama", str(rama), en=principal)
        m.poner({"db/a.sql": "SELECT id FROM a\n"}, principal)
        m.commitear("corregido en main", en=principal)
        m.api = rama
        m.poner({"workspace.local.json": json.dumps({"repos": {"api": {"path": str(rama)}}})})
        m.aplicar(regla())
        assert m.reglas("--calibrar", "sql", str(rama / "db"), "--guardar")[0] == 0
        m.commitear()
        m.poner({"db/a.sql": "SELECT 1\nSELECT * FROM a\n"}, rama)
        ensayo, _ = m.con_el_si()
        assert "«api», carpeta db/, " in ensayo and "  db/a.sql:2: SELECT * FROM a" in ensayo.splitlines() and "web/x.sql" not in ensayo, ensayo
        assert aceptado(m, "SQL-02") == [("db/a.sql", "SELECT * FROM a", 1)] and m.pueden() == ["SQL-01", "SQL-02"], m.leer(LINEA_BASE)
        assert m.hook("db/a.sql", "SELECT 1\nSELECT * FROM a\nSELECT 3\n")[0] == 0
        assert m.hook("db/a.sql", "SELECT 1\nSELECT * FROM a\nSELECT * FROM a\n")[0] == 2


def test_en_un_repo_sin_commits_o_con_un_archivo_renombrado_sin_commitear_nada_es_viejo():
    with mundo() as m:
        m.git("checkout", "-q", "--orphan", "vacia", en=m.api)
        m.poner({"db/a.sql": "SELECT * FROM a\n"}, m.api)
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, "") and "sin commitear" in out and "  db/a.sql:1: SELECT * FROM a (sin commitear)" in out.splitlines(), (codigo, out, err)
    with mundo() as m:
        con_codigo_viejo(m)
        m.git("mv", "db/a.sql", "db/z.sql", en=m.api)
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, "") and "sin commitear" in out and "  db/z.sql:1: SELECT * FROM a (sin commitear)" in out.splitlines(), (codigo, out, err)
        assert "db/b.sql" not in out, "lo que sí está commiteado no es lo que falta: %s" % out
        m.commitear("renombre", en=m.api)
        m.con_el_si()
        assert aceptado(m)[0][0] == "db/b.sql" and aceptado(m)[1] == ("db/z.sql", "SELECT * FROM a", 2), m.leer(LINEA_BASE)


def test_una_regla_que_no_da_su_fragmento_no_puede_aceptar_lo_viejo_y_lo_dice():
    with mundo() as m:
        con_codigo_viejo(m)
        codigo, out, err = m.graduar(REGLA.replace(' "fragmento": linea.strip(),', ""))
        assert (codigo, err) == (0, "") and "Solo avisa" in out and "`fragmento`" in out and "db/a.sql:1" in out, (codigo, out, err)
        assert "sin commitear" not in out, out


def test_al_aplicar_una_regla_que_solo_avisa_dice_en_que_lugares_falta_decidir():
    from odd_ws import linea_base
    with mundo() as m:
        con_codigo_viejo(m, veces=10)
        lineas = m.aplicar(REGLA, "--legado", linea_base.grupo("SELECT * FROM a")).splitlines()
        assert lineas[0].startswith("SQL-01 quedó guardada, en el commit ") and lineas[1].startswith("Solo avisa") and "  db/b.sql:1: SELECT * FROM b" in lineas, lineas


def test_con_legado_se_aceptan_solo_esos_grupos_y_sin_otra_clave():
    from odd_ws import linea_base
    with mundo() as m:
        con_codigo_viejo(m, veces=10)
        a, b = linea_base.grupo("SELECT * FROM a"), linea_base.grupo("SELECT * FROM b")
        codigo, out, err = m.graduar(REGLA, "--legado", a)
        assert (codigo, err) == (0, "") and "Solo avisa" in out and "  db/b.sql:1: SELECT * FROM b" in out.splitlines(), (codigo, out, err)
        nada_cambio(m, lambda: m.graduar(REGLA, "--legado", "0" * 12), "no tiene el grupo")
        out = m.aplicar(REGLA, "--legado", "%s,%s" % (a, b))
        assert out.splitlines()[1:] == [(BLOQUEA_LO_NUEVO % "11 lugares").rstrip(":") + "."] and m.del_commit() == sorted(DEL_CHEQUEO + [LINEA_BASE]) and m.pueden() == ["SQL-01"], out


# ---------------------------------------------------------------- las reglas que ya estaban

COMO_EN_QUITADO = '''import types

SIN_LODASH = types.SimpleNamespace(id="SQL-01", severidad="WARNING", sembrado={"ruta": "db/l.sql", "texto": "lodash"})
REGLAS = (SIN_LODASH,)


def verificar(ctx):
    return [{"id": SIN_LODASH.id, "modo": "bloqueo", "severidad": SIN_LODASH.severidad, "linea": n, "fragmento": t.strip(),
             "mensaje": "lodash no vuelve"} for n, t in ctx["agregadas"] if "lodash" in t]
'''
QUE_RECORRE_REGLAS = '''import collections

Regla = collections.namedtuple("Regla", "id sembrado patron")
REGLAS = [Regla("SQL-01", "lodash", "lodash")]


def verificar(ctx):
    for regla in REGLAS:
        for n, t in ctx["agregadas"]:
            if regla.patron in t:
                yield {"id": regla.id, "modo": "bloqueo", "severidad": "", "linea": n, "fragmento": t.strip(), "mensaje": "lodash no vuelve"}
'''
CON_LISTA = "REGLAS = []\n\n\ndef verificar(ctx):\n    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]\n"
VACIO_DE_ANTES = "REGLAS = ()\n\n\ndef verificar(ctx):\n    return []\n"
FILA_VIEJA = "SQL-01,memoria:lodash,CE,chequeo,,,sin lodash,pesaba\n"


def del_modulo(m, texto):
    import reglas
    from odd_ws.comun import cargar_por_ruta
    modulo = cargar_por_ruta(str(m.raiz / MODULO), "modulo_de_la_prueba")
    return list(modulo.verificar(reglas._ctx("a.sql", "a.sql", texto.encode("utf-8"), "sql")))


def test_en_un_modulo_con_un_solo_verificar_la_regla_nueva_corre_y_las_de_antes_dan_lo_mismo():
    textos = ("", "x\n", "usa lodash\nDROP TABLE t\nlodash\n", "SELECT * FROM a\n", "lodash SELECT * FROM a DROP TABLE t\n")
    for nombre, modulo in (("quitado", COMO_EN_QUITADO), ("recorre", QUE_RECORRE_REGLAS)):
        with mundo() as m:
            m.poner({MODULO: modulo, MATRIZ: CABECERA + FILA_VIEJA})
            assert m.reglas("--calibrar", "sql", str(m.api), "--guardar")[0] == 0 and m.pueden() == ["SQL-01"], nombre
            m.commitear()
            antes = [del_modulo(m, texto) for texto in textos]
            m.aplicar(regla())
            assert m.leer(MODULO).startswith(modulo) and m.pueden() == ["SQL-01", "SQL-02"], (nombre, m.leer(MODULO))
            assert [[h for h in del_modulo(m, texto) if h["id"] == "SQL-01"] for texto in textos] == antes, nombre
            m.aplicar(REGLA)
            assert m.pueden() == ["SQL-01", "SQL-02", "SQL-03"], nombre
            assert [[h for h in del_modulo(m, texto) if h["id"] == "SQL-01"] for texto in textos] == antes, nombre
            assert [h["id"] for h in del_modulo(m, textos[-1])] == ["SQL-01", "SQL-02", "SQL-03"], nombre
            assert m.hook("db/n.sql", "DROP TABLE t\n")[0] == 2 and m.hook("db/n.sql", "SELECT * FROM t\n")[0] == 2, nombre
            assert m.hook("db/n.sql", "lodash\n")[0] == 2, nombre


def test_en_un_modulo_de_la_plantilla_o_con_una_lista_la_regla_entra_sin_otro_verificar_y_su_suite_queda_en_verde():
    with mundo() as m:
        for modulo in (m.leer(MODULO), CON_LISTA, VACIO_DE_ANTES):
            m.poner({MODULO: modulo, MATRIZ: CABECERA, EVIDENCIA: ""})
            m.commitear()
            m.aplicar(regla())
            m.aplicar(REGLA)
            assert m.leer(MODULO).count("def verificar(ctx") == 1, m.leer(MODULO)
            assert m.pueden() == ["SQL-01", "SQL-02"] and m.reglas("--test", "sql")[0] == 0, m.leer(MODULO)
            assert [h["id"] for h in del_modulo(m, "SELECT * FROM a DROP TABLE t\n")] == ["SQL-01", "SQL-02"], m.leer(MODULO)


def test_una_regla_que_repite_un_nombre_del_modulo_no_entra_y_dice_cual():
    vieja = regla(antes='import re\nPATRON = re.compile("DROP")\n').replace('re.search(r"DROP", t)', "PATRON.search(t)")
    nueva = regla("SinVar", "x", "VAR x", antes='import re\nPATRON = re.compile("^VAR")\n').replace('re.search(r"x", t)', "PATRON.search(t)")
    with mundo() as m:
        m.aplicar(vieja)
        nada_cambio(m, lambda: m.graduar(nueva), "PATRON", MODULO)
        nada_cambio(m, lambda: m.graduar(regla(patron="TRUNCATE", sembrado="TRUNCATE t")), "SinDrop")
        m.aplicar(nueva.replace("PATRON", "PATRON_VAR"))
        assert m.pueden() == ["SQL-01", "SQL-02"], "el mismo import en las dos no estorba"


def test_si_otra_regla_deja_de_bloquear_por_algo_que_comparten_la_nombra():
    vieja = regla(antes="import re\nAPAGADAS = set()\n").replace('in ctx["agregadas"]', 'in (() if APAGADAS else ctx["agregadas"])')
    apaga = regla("Apaga", "TRUNCATE", "TRUNCATE t", antes='import re\nAPAGADAS.add("la otra")\n')
    with mundo() as m:
        m.aplicar(vieja)
        assert m.pueden() == ["SQL-01"]
        codigo, out, err = m.graduar(apaga)
        assert (codigo, err) == (0, "") and "  SQL-01 solo avisa: no atrapa su sembrado" in out.splitlines(), (codigo, out, err)


def con_un_paquete(m):
    from odd_ws import paquetes
    carpeta = ".claude/reglas/paquetes/alfa/"
    m.poner({carpeta + "verificar.py": COMO_EN_QUITADO.replace("SQL-01", "ALF-01"),
             carpeta + "odd-ws-paquete.json": json.dumps({"formato": 1, "nombre": "alfa", "prefijo": "ALF", "odd_ws_api": 1, "descripcion": ""})})
    m.poner({".claude/reglas/paquetes.json": json.dumps({"version": 1, "paquetes": {"alfa": {
        "capa": "sql", "prefijo": "ALF", "fuente": "https://example.com/alfa.git", "etiqueta": "v1.0.0", "commit": "b" * 40,
        "huella": paquetes.huella(str(m.raiz / carpeta))}}})})
    m.commitear()


def test_si_la_regla_de_un_paquete_deja_de_bloquear_por_codigo_que_entro_despues_lo_dice_y_sigue():
    with mundo() as m:
        con_un_paquete(m)
        m.aplicar()
        registro = json.loads(m.leer(CALIBRACION))
        assert m.pueden() == ["SQL-01"] and list(registro["paquetes"]["sql"]["alfa"]) == ["ALF-01"] and m.del_commit() == DEL_CHEQUEO, registro
        assert "ALF-01" not in m.graduar(regla())[1], "control: la del paquete sigue como estaba"
        m.poner({"db/l.sql": "lodash\n"}, m.api)
        m.commitear(en=m.api)
        for corrida in (lambda: m.graduar(regla()), lambda: m.graduar(regla(), "--aplicar")):
            codigo, out, err = corrida()
            assert (codigo, err) == (0, "") and "  ALF-01 solo avisa: salta en código que ya está (1)" in out.splitlines(), (codigo, out, err)
        assert m.pueden() == ["SQL-01", "SQL-02"] and BLOQUEA in out, out


def test_una_regla_que_ya_solo_avisaba_o_con_la_calibracion_vieja_no_frena_a_la_nueva():
    with mundo() as m:
        m.poner({"db/c.sql": "SELECT * FROM c\n"}, m.api)
        m.aplicar()
        assert m.pueden() == []
        m.aplicar(regla())
        assert m.pueden() == ["SQL-02"], "la que ya solo avisaba sigue igual"
    with mundo() as m:
        m.aplicar()
        m.poner({MODULO: m.leer(MODULO).replace("SELECT\\s+\\*", "SELECT\\s+NUNCA")})
        m.commitear()
        assert m.pueden() == [], "control: la calibración quedó vieja"
        m.aplicar(regla())
        assert m.pueden() == ["SQL-02"]


def para_aceptarlo(out):
    return [linea.strip().strip("`") for linea in out.splitlines() if "--legado" in linea]


def test_si_otra_regla_deja_de_bloquear_por_codigo_que_entro_despues_lo_dice_y_sigue():
    with mundo() as m:
        m.aplicar()
        assert m.pueden() == ["SQL-01"]
        con_codigo_viejo(m)
        codigo, out, err = m.graduar(regla())
        assert (codigo, err) == (0, "") and CODIGO_QUE_NO_TENIA % ("SQL-01", 3) in out.splitlines(), (codigo, out, err)
        assert "SQL-01 solo avisa: salta en código que ya está (3)" in out and BLOQUEA in out, out
        comando, = para_aceptarlo(out)
        assert not DE_ADENTRO.search(out.replace(comando, "")), "lo de adentro va solo en el comando: %s" % out
        m.aplicar(regla())
        assert m.pueden() == ["SQL-02"] and ESCAPES in m.del_commit(), m.del_commit()


CODIGO_QUE_NO_TENIA = "  %s salta en código que su última prueba no tenía (%d): es nuevo, o el de antes cambió de forma, como con un formateador"


def test_tras_un_reformateo_el_ensayo_dice_la_causa_sin_acusar_y_da_el_comando_que_acepta_lo_viejo():
    with mundo() as m:
        m.poner({"db/a.sql": "SELECT * FROM a\nSELECT 1\n", "db/b.sql": "SELECT * FROM b\nDROP TABLE x\nSELECT 1\n"}, m.api)
        m.commitear(en=m.api)
        m.con_el_si()
        m.con_el_si(regla())
        assert m.pueden() == ["SQL-01", "SQL-02"]
        m.poner({"db/a.sql": "SELECT *  FROM a;\nSELECT 1;\n", "db/b.sql": "SELECT * FROM b;\nDROP TABLE x;\nSELECT 1;\n"}, m.api)
        m.commitear(en=m.api)
        otra = regla("SinTruncate", "TRUNCATE", "TRUNCATE t")
        for corrida in (lambda: m.graduar(otra), lambda: m.graduar(otra, "--aplicar")):
            codigo, out, err = corrida()
            assert (codigo, err) == (0, "") and "entró después" not in out, (codigo, out, err)
            lineas = out.splitlines()
            ini = lineas.index("Además, al probar otra vez la capa:")
            assert lineas[ini + 1:ini + 6] == [
                CODIGO_QUE_NO_TENIA % ("SQL-01", 2), CODIGO_QUE_NO_TENIA % ("SQL-02", 1), "  SQL-01 solo avisa: salta en código que ya está (2)",
                "  SQL-02 solo avisa: salta en código que ya está (1)",
                "  Corrige ese código o, si puede quedar como está, acéptalo con esto después de aplicar, y commitea .claude/registro/:"], out
            comando, = para_aceptarlo(out)
        assert m.pueden() == ["SQL-03"], "control: sin aceptarlo, las otras dos solo avisan"
        args = shlex.split(comando.replace("\\", "/"))
        assert Path(args[1]) == AQUI / "reglas.py" and args[2:4] == ["--calibrar", "sql"] and Path(args[4]) == m.api, comando
        codigo, out, err = m.correr(*args[2:], script=AQUI / "reglas.py")
        assert (codigo, err) == (0, "") and m.pueden() == ["SQL-01", "SQL-02", "SQL-03"], (codigo, out, err)


def test_el_comando_que_acepta_lo_viejo_no_repite_lo_que_ya_esta_aceptado():
    from odd_ws import linea_base

    with mundo() as m:
        m.poner({"db/a.sql": "SELECT * FROM a\nSELECT 1\n", "db/b.sql": "SELECT * FROM b\nSELECT 1\n"}, m.api)
        m.commitear(en=m.api)
        m.con_el_si()
        assert aceptado(m) == [("db/a.sql", "SELECT * FROM a", 1), ("db/b.sql", "SELECT * FROM b", 1)]
        m.poner({"db/b.sql": "SELECT * FROM b;\nSELECT 1;\n"}, m.api)
        m.commitear(en=m.api)
        comando, = para_aceptarlo(m.graduar(regla())[1])
        _, _, grupos = shlex.split(comando.replace("\\", "/"))[-1].partition("SQL-01=")
        assert grupos == linea_base.grupo("SELECT * FROM b;"), comando


def test_tras_renombrar_un_archivo_graduar_otra_regla_no_apaga_las_que_tenian_codigo_viejo():
    with mundo() as m:
        m.poner({"db/a.sql": "SELECT * FROM a\nSELECT 1\nSELECT 2\n"}, m.api)
        m.commitear(en=m.api)
        m.con_el_si()
        m.git("mv", "db/a.sql", "db/ventas.sql", en=m.api)
        m.commitear(en=m.api)
        out = m.aplicar(regla())
        assert "Además, al recalibrar" not in out and m.pueden() == ["SQL-01", "SQL-02"], out
        assert not (m.raiz / ESCAPES).exists(), m.leer(ESCAPES)
        assert [e["ruta"] for e in json.loads(m.leer(LINEA_BASE))["capas"]["sql"]["SQL-01"]["entradas"]] == ["db/ventas.sql"]


# ---------------------------------------------------------------- en qué código se prueba

def test_con_varios_repos_pide_cual_y_despues_sigue_en_el_de_la_ultima_calibracion():
    with mundo(repos=("api", "web")) as m:
        antes = m.estado()
        nada_cambio(m, lambda: m.graduar(), "--repo", "api, web", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, "--repo", str(m.api)), "--repo", "api, web", codigo=2, antes=antes)
        out = m.graduar(REGLA, "--repo", "web")[1]
        assert "«web»" in out and "«api»" not in out, out
        m.aplicar(REGLA, "--repo", "web")
        out = m.graduar(regla())[1]
        assert "Se probó en «web», como en la última prueba de la capa: " in out, out
        nada_cambio(m, lambda: m.graduar(regla("Otra", "TRUNCATE", "TRUNCATE t"), "--repo", "api"), "«web»", "--repo", codigo=2)


def test_la_carpeta_de_la_ultima_calibracion_se_conserva_y_se_dice():
    with mundo() as m:
        m.poner({"viejo/x.sql": "SELECT * FROM a\n"}, m.api)
        m.commitear(en=m.api)
        m.aplicar(regla())
        assert m.reglas("--calibrar", "sql", str(m.api / "db"), "--guardar")[0] == 0
        m.commitear()
        codigo, out, err = m.graduar()
        assert (codigo, err) == (0, "") and "«api», carpeta db/, " in out and "en 2 archivos no salta" in out, (codigo, out, err)
        m.aplicar()
        assert json.loads(m.leer(CALIBRACION))["capas"]["sql"]["SQL-02"]["corpus"]["ruta"] == "db"


# ---------------------------------------------------------------- pasiva y guard

def test_una_pasiva_entra_al_final_del_bloque_y_reemplaza_el_relleno_de_la_plantilla():
    with mundo() as m:
        antes = m.leer(CAPA)
        texto = "ID: Un importe con IVA lo dice en su nombre (WARNING)\n"
        opciones = ("--destino", "pasiva", "--severidad", "WARNING")
        codigo, out, err = m.graduar(texto, *opciones, motivo="(a) el nombre no dice si es un importe")
        assert (codigo, err) == (0, "") and "SQL-01: Un importe con IVA" in out and CALIBRACION not in out, (codigo, out, err)
        m.aplicar(texto, *opciones, motivo="(a) el nombre no dice si es un importe")
        assert m.del_commit() == [EVIDENCIA, MATRIZ, CAPA], m.del_commit()
        m.aplicar("- ID: La segunda (WARNING)", *opciones, motivo="(b) hace falta un AST")
        capa = m.leer(CAPA)
        assert "<!-- no-negociables -->\nSQL-01: Un importe con IVA lo dice en su nombre (WARNING)\n- SQL-02: La segunda (WARNING)\n<!-- /no-negociables -->" \
            in capa, capa
        assert capa[:capa.index("<!-- no")] == antes[:antes.index("<!-- no")] and capa[capa.index("<!-- /no"):] == antes[antes.index("<!-- /no"):]
        assert "SQL-01: el nombre no dice si es un importe." in m.leer(EVIDENCIA) and m.matriz_en_verde(), m.leer(EVIDENCIA)


def test_una_pasiva_sin_su_motivo_sin_id_o_sin_bloque_no_entra():
    with mundo() as m:
        antes = m.estado()
        nada_cambio(m, lambda: m.graduar("ID: algo\n", "--destino", "pasiva"), "(a)", "(e)", "--motivo", antes=antes)
        nada_cambio(m, lambda: m.graduar("El ID del cliente\n", "--destino", "pasiva", motivo="(a) x"), "`ID: `", antes=antes)
        m.poner({CAPA: "sin bloque\n"})
        m.commitear()
        nada_cambio(m, lambda: m.graduar("ID: algo\n", "--destino", "pasiva", motivo="(a) x"), "no-negociables", CAPA)
        (m.raiz / CAPA).unlink()
        m.commitear()
        nada_cambio(m, lambda: m.graduar("ID: algo\n", "--destino", "pasiva", motivo="(a) x"), CAPA)


GUARD = {"nombre": r"(^|/)google-services\.json$", "mensaje": "el google-services.json no entra al repo"}


def test_un_guard_crea_guards_json_y_el_segundo_entra_al_final_sin_tocar_el_primero():
    with mundo() as m:
        con_sembrado = dict(GUARD, sembrado={"ruta": "app/google-services.json"})
        codigo, out, err = m.graduar(json.dumps(con_sembrado), "--destino", "guard")
        assert (codigo, err) == (0, "") and "app/google-services.json" in out and "Atrapa el error" in out and "pregunta" in out, (codigo, out, err)
        m.aplicar(json.dumps(con_sembrado), "--destino", "guard")
        assert m.del_commit() == [EVIDENCIA, GUARDS, MATRIZ], m.del_commit()
        primero = m.leer(GUARDS)
        assert json.loads(primero) == {"version": 1, "guards": [{"id": "SQL-01", **GUARD}]}, primero
        otro = {"contenido": "firebase-adminsdk", "repos": ["api"], "mensaje": "la cuenta de Firebase no entra"}
        out = m.graduar(json.dumps(otro), "--destino", "guard")[1]
        assert "No se probó" in out, out
        m.aplicar(json.dumps(otro), "--destino", "guard")
        segundo = m.leer(GUARDS)
        assert json.loads(segundo)["guards"] == [{"id": "SQL-01", **GUARD}, {"id": "SQL-02", **otro}], segundo
        assert segundo.startswith(primero[:primero.rindex("}\n  ]") + 1]) and m.matriz_en_verde(), (primero, segundo)
        from odd_ws import capas
        assert [g.id for g in capas.leer_guards(m.raiz)] == ["SQL-01", "SQL-02"]


def test_un_guard_que_no_atrapa_su_error_o_mal_armado_no_entra():
    with mundo() as m:
        antes = m.estado()
        for cambios, pedazos in (({"sembrado": {"ruta": "app/otro.json"}}, ("no atrapa",)),
                                 ({"contenido": "clave", "sembrado": {"ruta": "google-services.json", "texto": "nada"}}, ("no atrapa",)),
                                 ({"sembrado": "google-services.json"}, ("sembrado", "ruta")),
                                 ({"id": "SQL-09"}, ("id",)), ({"permitir": True}, ("permitir",)), ({"nombre": "("}, ("nombre",)),
                                 ({"repos": ["otro"]}, ("otro", "api"))):
            nada_cambio(m, lambda: m.graduar(json.dumps(dict(GUARD, **cambios)), "--destino", "guard"), SIN_ESCRIBIR, *pedazos, antes=antes)
        nada_cambio(m, lambda: m.graduar("{", "--destino", "guard"), "JSON", antes=antes)
        nada_cambio(m, lambda: m.graduar("[]", "--destino", "guard"), "objeto", antes=antes)
        m.poner({GUARDS: '{"version": 1, "guards": [}\n'})
        m.commitear()
        nada_cambio(m, lambda: m.graduar(json.dumps(GUARD), "--destino", "guard"), GUARDS)


# ---------------------------------------------------------------- los otros destinos

def test_los_otros_destinos_agregan_la_fila_y_la_evidencia_y_dicen_donde_va_el_texto():
    with mundo() as m:
        antes = m.estado()
        nada_cambio(m, lambda: m.graduar(None, "--destino", "skill", "--aplicar", motivo="(e) molde"), "--sin-commit", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.graduar("ID: x", "--destino", "skill", motivo="(e) molde"), "--regla", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.graduar(None), "--regla", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.graduar(None, "--destino", "reviewer-PR", motivo="(a) x"), "solo las lee el revisor", "--destino skill", antes=antes)
        codigo, out, err = m.graduar(None, "--destino", "skill", motivo="(e) molde del caso de uso")
        assert (codigo, err) == (0, "") and "SQL-01" in out and CAPA in out, (codigo, out, err)
        out = m.aplicar(None, "--destino", "skill", "--sin-commit", motivo="(e) molde del caso de uso")
        assert "SQL-01" in out and CAPA in out and "matriz.py" in out, out
        assert m.filas()[0]["destino"] == "skill" and "SQL-01: molde del caso de uso." in m.leer(EVIDENCIA)


def test_una_medicion_va_a_la_evidencia_y_un_descarte_solo_a_la_matriz():
    with mundo() as m:
        m.aplicar(None, "--destino", "evidencia", "--numeros", "16", "--evidencia", "el cierre tarda 16 s en `api`", motivo="(e) medición")
        assert m.del_commit() == [EVIDENCIA, MATRIZ] and "\nSQL-01: el cierre tarda 16 s en `api`" in m.leer(EVIDENCIA), m.leer(EVIDENCIA)
        previa = m.leer(EVIDENCIA)
        m.aplicar(None, "--destino", "descarte", motivo="no aplica a este repo")
        assert m.del_commit() == [MATRIZ] and m.leer(EVIDENCIA) == previa and m.filas()[1]["destino"] == "descarte" and m.matriz_en_verde()
        nada_cambio(m, lambda: m.graduar(None, "--destino", "descarte", "--evidencia", "x"), "--evidencia", codigo=2)
        nada_cambio(m, lambda: m.graduar(None, "--destino", "evidencia", "--legado", "0" * 12, motivo="(e) x"), "--legado", codigo=2)
        nada_cambio(m, lambda: m.graduar(None, "--destino", "evidencia", "--repo", "api", motivo="(e) x"), "--repo", codigo=2)


# ---------------------------------------------------------------- los archivos quedan como eran

def test_los_fines_de_linea_el_bom_y_el_final_sin_salto_se_respetan():
    with mundo() as m:
        crlf = {ruta: m.leer(ruta).replace("\n", "\r\n") for ruta in (MATRIZ, EVIDENCIA, MODULO, CAPA)}
        m.poner(crlf)
        m.commitear()
        m.aplicar(REGLA.replace("\n", "\r\n"))
        m.aplicar("ID: una pasiva", "--destino", "pasiva", motivo="(a) x")
        for ruta, antes in crlf.items():
            texto = m.leer(ruta)
            assert "\n" not in texto.replace("\r\n", ""), (ruta, texto)
            assert ruta == CAPA or texto.startswith(antes), ruta
        assert m.pueden() == ["SQL-01"] and len(m.filas()) == 2
    with mundo() as m:
        sin_salto = {MODULO: "\ufeff" + m.leer(MODULO).rstrip("\n"), MATRIZ: CABECERA.rstrip("\n"), EVIDENCIA: "\ufeff# Evidencia"}
        m.poner(sin_salto)
        m.commitear()
        m.aplicar()
        for ruta, antes in sin_salto.items():
            assert m.leer(ruta).startswith(antes + "\n") and m.leer(ruta).count("\ufeff") == antes.count("\ufeff"), ruta
        assert m.pueden() == ["SQL-01"] and [f["id"] for f in m.filas()] == ["SQL-01"]
    with mundo() as m:
        m.poner({MATRIZ: "\ufeff" + CABECERA})
        m.commitear()
        nada_cambio(m, lambda: m.graduar(), "BOM")


def test_un_modulo_sin_REGLAS_o_que_no_carga_se_dice_y_no_se_toca():
    with mundo() as m:
        for modulo, pedazo in (("def verificar(ctx):\n    return []\n", "'REGLAS' is not defined"), ("REGLAS = (\n", MODULO + " no carga: SyntaxError")):
            m.poner({MODULO: modulo})
            m.commitear()
            nada_cambio(m, lambda: m.graduar(), "verificar_sql.py", pedazo)
        (m.raiz / MODULO).unlink()
        m.commitear()
        nada_cambio(m, lambda: m.graduar(), MODULO)


# ---------------------------------------------------------------- la instancia

def test_los_errores_de_uso_y_de_entorno_salen_con_2_y_no_escriben():
    with mundo(capas={"sql": {"extensions": [".sql"], "repos": ["api"]}}) as m:
        nada_cambio(m, lambda: m.graduar(), "rule_prefix", codigo=2)
    with mundo() as m:
        antes = m.estado()
        nada_cambio(m, lambda: m.correr("--capa", "otra", "--regla", str(SCRIPT), "--resumen", "r", "--motivo", "m"), "otra", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.correr("--capa", "sql", "--regla", "no-existe.py", "--resumen", "r", "--motivo", "m"), "no-existe.py", codigo=2,
                    antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, "--sin-commit"), "--aplicar", codigo=2, antes=antes)
        nada_cambio(m, lambda: m.graduar(REGLA, "--legado", "SQL-01=abc"), "--legado", codigo=2, antes=antes)
        m.poner({CALIBRACION: "roto"})
        m.commitear()
        nada_cambio(m, lambda: m.graduar(), CALIBRACION, codigo=2)
        codigo, _, err = m.correr("--capa", "sql", "--regla", str(SCRIPT), "--resumen", "r", "--motivo", "m", cwd=m.tmp)
        assert codigo == 2 and "workspace.config.json" in err, err


def test_desde_una_sesion_en_el_repo_de_codigo_encuentra_la_instancia_y_commitea_ahi():
    import config_loader
    with mundo() as m:
        args = ("--capa", "sql", "--regla", "../regla.py", "--resumen", "sin asterisco", "--motivo", "rompió el reporte")
        m.poner({"regla.py": REGLA}, m.base)
        codigo, _, err = m.correr(*args, cwd=m.api)
        assert codigo == 2 and "workspace.config.json" in err, ("control: sin el registro no la encuentra", codigo, err)
        config_loader.registrar_instancia(m.entorno(), str(m.api), str(m.raiz))
        del_repo = m.git("rev-parse", "HEAD", en=m.api)
        antes = m.estado()
        codigo, out, err = m.correr(*args, cwd=m.api / "db" / "..")
        assert (codigo, err) == (0, "") and out.startswith("Ensayo de SQL-01") and m.estado() == antes, (codigo, out, err)
        codigo, out, err = m.correr(*args, "--aplicar", cwd=m.api)
        assert (codigo, err) == (0, "") and m.del_commit() == DEL_CHEQUEO and m.pueden() == ["SQL-01"], (codigo, out, err)
        assert m.git("rev-parse", "HEAD", en=m.api) == del_repo and m.git("status", "--porcelain", en=m.api) == "", "el repo no cambia"


def test_una_instancia_que_no_es_un_repo_de_git_lo_dice_desde_el_ensayo():
    with mundo(con_git=False) as m:
        antes = m.foto()
        for modo in ((), ("--aplicar",)):
            codigo, out, err = m.graduar(REGLA, *modo)
            assert (codigo, out) == (2, "") and "not a git repository" in err and "git init" in err and m.foto() == antes, (codigo, out, err)
        m.aplicar(REGLA, "--sin-commit")
        assert m.pueden() == ["SQL-01"]


def test_con_cambios_sin_commitear_en_un_archivo_que_va_a_tocar_no_aplica_y_lo_nombra():
    with mundo() as m:
        for relativa, stagear in ((MATRIZ, False), (EVIDENCIA, True), (CALIBRACION, False)):
            previo = (m.raiz / relativa).read_bytes() if (m.raiz / relativa).exists() else None
            if previo is None:
                m.poner({relativa: '{"version": 1, "capas": {}}\n'})
            else:
                m.poner({relativa: previo + b"\n"})
            if stagear:
                m.git("add", relativa)
            nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), relativa, "sin commitear", SIN_ESCRIBIR)
            codigo, out, err = m.graduar()
            assert (codigo, err) == (0, "") and relativa in out.split("sin commitear")[1], (relativa, out, err)
            if previo is None:
                (m.raiz / relativa).unlink()
            else:
                m.poner({relativa: previo})
                m.git("add", relativa)
        m.poner({"otro.md": "x\n"})
        m.aplicar()


# ---------------------------------------------------------------- si algo falla, no queda nada

def con_un_archivo_de_otra_sesion(m):
    m.poner({"otra.md": "de otra sesión\n"})
    m.git("add", "otra.md")


def poner_hook(m, texto):
    m.poner({".githooks/pre-commit": texto})
    os.chmod(m.raiz / ".githooks" / "pre-commit", 0o755)
    m.commitear()
    m.git("config", "core.hooksPath", ".githooks")


def test_si_el_pre_commit_frena_deja_los_archivos_y_el_indice_como_estaban():
    with mundo() as m:
        poner_hook(m, "#!/bin/sh\necho 'ok    la de siempre'\necho 'FALLA la que importa' >&2\nexit 1\n")
        con_un_archivo_de_otra_sesion(m)
        err = nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "FALLA la que importa", COMO_ESTABAN)
        assert "la de siempre" not in err, err
        m.git("config", "--unset", "core.hooksPath")
        m.aplicar()
        assert m.del_commit() == DEL_CHEQUEO and m.git("status", "--porcelain") == "A  otra.md"
        m.git("config", "core.hooksPath", ".githooks")
        nada_cambio(m, lambda: m.graduar(regla(), "--aplicar"), "FALLA la que importa", COMO_ESTABAN)


SIN_LO_DE_CLAUDE = ("Saca .claude/ de su configuración: con prettier, una línea `.claude/` en .prettierignore; con pre-commit, "
                    "`exclude: ^\\.claude/`.")


def test_si_un_formateador_cambia_el_modulo_en_el_commit_no_dice_que_bloquea_y_su_comando_lo_arregla():
    with mundo() as m:
        poner_hook(m, "#!/bin/sh\nprintf '# formateado\\n' >> %s\ngit add %s\n" % (MODULO, MODULO))
        codigo, out, err = m.graduar(REGLA, "--aplicar")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        assert out.startswith("SQL-01 quedó guardada, en el commit ") and "bloquea " not in out, out
        assert "Un formateador de tus hooks cambió %s al commitear. %s" % (MODULO, SIN_LO_DE_CLAUDE) in out, out
        assert "las reglas de «sql» solo avisan, no frenan" in out and m.pueden() == [], out
        codigo, sale, error = m.hook("db/ventas.sql", "SELECT * FROM ventas\n")
        assert codigo == 0 and "cambió su código y falta probarla otra vez" in json.loads(sale)["hookSpecificOutput"]["additionalContext"], "control: de verdad solo avisa: %s" % ((codigo, sale, error),)
        [comando] = re.findall(r"corre `([^`]+)` y commitea", out)
        r = subprocess.run(comando, shell=True, cwd=str(m.raiz), capture_output=True, env=m.entorno())
        assert r.returncode == 0 and m.pueden() == ["SQL-01"], r


def test_si_un_formateador_cambia_los_archivos_y_frena_el_commit_dice_cual_y_como_sacarlo_y_se_deshace_todo():
    with mundo() as m:
        poner_hook(m, "#!/bin/sh\nprintf '# formateado\\n' >> %s\necho 'files were modified by this hook'\nexit 1\n" % MODULO)
        err = nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "files were modified by this hook", COMO_ESTABAN)
        assert "Un formateador de tus hooks cambió %s al commitear. %s Después repite el mismo comando." % (MODULO, SIN_LO_DE_CLAUDE) in err, err


CON_CRLF = "#!/bin/sh\nawk '{printf \"%%s\\r\\n\", $0}' %(ruta)s > nuevo.tmp\ncat nuevo.tmp > %(ruta)s\nrm nuevo.tmp\n"


def test_si_el_formateador_solo_cambia_los_fines_de_linea_y_frena_el_commit_dice_cual():
    with mundo() as m:
        poner_hook(m, CON_CRLF % {"ruta": MODULO} + "echo 'mixed-line-ending: fixed'\nexit 1\n")
        err = nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "mixed-line-ending: fixed", COMO_ESTABAN)
        assert "Un formateador de tus hooks cambió %s al commitear." % MODULO in err, err


def test_si_el_formateador_no_toca_el_modulo_la_regla_bloquea_y_cambiar_solo_los_fines_de_linea_no_cuenta():
    with mundo() as m:
        poner_hook(m, "#!/bin/sh\nprintf 'otra\\n' >> %s\ngit add %s\n" % (EVIDENCIA, EVIDENCIA))
        out = m.aplicar()
        assert "Un formateador de tus hooks cambió %s al commitear." % EVIDENCIA in out and "solo avisan" not in out and m.pueden() == ["SQL-01"], out
        m.git("config", "--unset", "core.hooksPath")
    with mundo() as m:
        poner_hook(m, CON_CRLF % {"ruta": MODULO} + "git add %s\n" % MODULO)
        out = m.aplicar()
        assert b"\r\n" in (m.raiz / MODULO).read_bytes() and "formateador" not in out and m.pueden() == ["SQL-01"], out


def test_con_el_index_lock_de_otra_sesion_no_queda_nada_y_no_borra_el_lock():
    with mundo() as m:
        con_un_archivo_de_otra_sesion(m)
        lock = m.raiz / ".git" / "index.lock"
        antes = m.estado()
        lock.write_bytes(b"")
        codigo, out, err = m.graduar(REGLA, "--aplicar")
        assert (codigo, out) == (1, "") and "index.lock" in err and "otra sesión" in err and COMO_ESTABAN in err, (codigo, out, err)
        assert lock.exists()
        lock.unlink()
        assert m.estado() == antes
        m.aplicar()
        assert m.git("status", "--porcelain") == "A  otra.md"


def test_un_index_lock_viejo_se_nombra_con_su_fecha_y_uno_reciente_o_del_futuro_es_de_otra_sesion():
    with mundo() as m:
        lock = m.raiz / ".git" / "index.lock"
        antes, ahora = m.estado(), time.time()
        for hace, viejo in ((86400, True), (11 * 60, True), (9 * 60, False), (0, False), (-7200, False)):
            lock.write_bytes(b"")
            os.utime(lock, (ahora - hace,) * 2)
            codigo, out, err = m.graduar(REGLA, "--aplicar")
            assert (codigo, out) == (1, "") and "index.lock" in err and COMO_ESTABAN in err and lock.exists(), (hace, codigo, out, err)
            assert ("otra sesión está usando git" in err and "sin borrar el lock" in err) != viejo, (hace, err)
            if viejo:
                fecha = time.strftime("%Y-%m-%d a las %H:%M", time.localtime(ahora - hace))
                for pedazo in ("%s, del %s" % (lock, fecha), "un commit que se cortó", "el usuario lo borre", "si nadie más está commiteando ahí"):
                    assert pedazo.lower() in err.lower(), (pedazo, err)
            assert not re.search(r"-\d+ (minuto|hora)", err), err
            lock.unlink()
            assert m.estado() == antes, hace


def test_si_el_commit_de_una_regla_se_corto_repetir_nombra_primero_el_lock_que_dejo():
    with mundo() as m:
        assert m.graduar(REGLA, "--aplicar", "--sin-commit")[0] == 0
        lock = m.raiz / ".git" / "index.lock"
        lock.write_bytes(b"")
        os.utime(lock, (time.time() - 3600,) * 2)
        err = nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), str(lock), "un commit que se cortó")
        assert "descártalos" not in err, "con el lock puesto, git no deja ni commitear ni descartar: %s" % err
        lock.unlink()
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "ya hay cambios sin commitear", "commitéalos o descártalos")


def test_si_git_no_puede_escribir_en_su_carpeta_dice_lo_que_dijo_git_y_no_culpa_a_otra_sesion():
    if os.name == "nt":
        print("      (en Windows una carpeta de solo lectura deja crear archivos: prueba omitida)")
        return
    with mundo() as m:
        carpeta = m.raiz / ".git"
        modo = carpeta.stat().st_mode
        carpeta.chmod(0o555)
        try:
            codigo, out, err = m.graduar(REGLA, "--aplicar")
        finally:
            carpeta.chmod(modo)
        assert (codigo, out) == (1, "") and "index.lock" in err and "ermission denied" in err and "otra sesión" not in err, (codigo, out, err)
        assert COMO_ESTABAN in err and m.git("status", "--porcelain") == "", err


def test_si_el_proceso_murio_despues_de_escribir_el_mismo_comando_nombra_lo_que_quedo_sin_commitear():
    with mundo() as m:
        codigo, out, err = m.graduar(REGLA, "--aplicar", "--sin-commit")
        assert (codigo, err) == (0, ""), (codigo, out, err)
        antes = m.foto()
        codigo, out, err = m.graduar(REGLA, "--aplicar")
        assert codigo == 1 and "sin commitear" in err and MODULO in err and MATRIZ in err and "Ponle otro" not in err, (codigo, out, err)
        codigo, out, err = m.graduar(REGLA)
        assert codigo == 1 and "Ponle otro" in err and "una corrida que se cortó" in err and MODULO in err, (codigo, out, err)
        assert m.foto() == antes


def test_lo_que_esta_sin_commitear_se_nombra_solo_si_explica_la_falla():
    pista = "una corrida que se cortó"
    with mundo() as m:
        m.poner({EVIDENCIA: m.leer(EVIDENCIA) + "\nuna nota a mano\n"})
        for texto, args in ((regla(patron="TRUNCATE"), ()), (REGLA, ("--severidad", "WARNING")), (regla().replace("def verificar", "def revisar"), ())):
            codigo, out, err = m.graduar(texto, *args)
            assert (codigo, out) == (1, "") and pista not in err and EVIDENCIA not in err, (codigo, out, err)
        m.poner({MATRIZ: m.leer(MATRIZ) + "SQL-07,sesion:2026-12-01,CE,chequeo,,,sin su regla,x\n"})
        codigo, out, err = m.graduar()
        assert codigo == 1 and "SQL-07" in err and pista in err and MATRIZ in err, (codigo, out, err)
        m.poner({MATRIZ: CABECERA, MODULO: "esto no carga (\n"})
        codigo, out, err = m.graduar()
        assert codigo == 1 and "SyntaxError" in err and pista in err and MODULO in err, (codigo, out, err)


def test_en_controles_un_destino_de_completo_no_manda_al_bootstrap():
    with mundo() as m:
        for destino in ("criterios",):
            err = nada_cambio(m, lambda: m.graduar(None, "--destino", destino, motivo="(a) x"), "controles", "--destino pasiva")
            assert "bootstrap" not in err, err


def test_en_completo_un_criterio_se_ensaya_y_el_mismo_destino_en_controles_no():
    with mundo() as m:
        config = "workspace.config.json"
        datos = json.loads(m.leer(config))
        datos.pop("profile")
        m.poner({config: json.dumps(datos), ".claude/skills/criterios/SKILL.md": "# Criterios\n"})
        codigo, out, err = m.graduar(None, "--destino", "criterios", motivo="(a) x")
        assert codigo == 0 and "SQL-01" in out and "no se escribió nada" in out, (codigo, out, err)


def test_un_ctrl_c_al_aplicar_dice_que_se_interrumpio_y_deshace():
    import graduar
    with mundo() as m:
        antes = m.foto()
        cambio = graduar.Cambio(MATRIZ, (m.raiz / MATRIZ).read_bytes(), b"otra\n")
        real, graduar._commitear = graduar._commitear, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())
        try:
            graduar.aplicar(m.raiz, [cambio], "mensaje")
        except graduar.NoSirve as exc:
            assert str(exc) == "no se pudo aplicar: se interrumpió", str(exc)
        else:
            raise AssertionError("tenía que frenar")
        finally:
            graduar._commitear = real
        assert m.foto() == antes


def test_si_el_index_lock_llega_despues_del_add_dice_lo_que_quedo_stageado_y_como_sacarlo():
    with mundo() as m:
        poner_hook(m, "#!/bin/sh\ncp .git/index.lock .git/copia 2>/dev/null\n: > .git/otro.lock\nexit 1\n")
        con_un_archivo_de_otra_sesion(m)
        antes = m.estado()
        import graduar
        original = graduar._git

        def con_lock(raiz, *args):
            if args[0] == "commit":
                (m.raiz / ".git" / "index.lock").write_bytes(b"")
            return original(raiz, *args)

        previo = {k: os.environ.get(k) for k in m.entorno()}
        os.environ.update(m.entorno())
        graduar._git = con_lock
        salida = contextlib.redirect_stderr(open(m.base / "err.txt", "w", encoding="utf-8"))
        ruta = m.base / "regla.txt"
        ruta.write_text(REGLA, encoding="utf-8")
        try:
            with salida as flujo:
                codigo = graduar.main(["--capa", "sql", "--regla", str(ruta), "--resumen", "r", "--motivo", "m", "--raiz", str(m.raiz), "--aplicar"])
                flujo.close()
        finally:
            graduar._git = original
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor
        err = (m.base / "err.txt").read_text(encoding="utf-8")
        assert codigo == 1 and "index.lock" in err and "git reset -q -- " in err and MATRIZ in err, (codigo, err)
        assert m.foto() == antes[0], "los archivos sí volvieron"
        (m.raiz / ".git" / "index.lock").unlink()
        m.git("reset", "-q", "--", *DEL_CHEQUEO)
        assert m.estado() == antes


def test_si_un_gitignore_ignora_uno_de_sus_archivos_no_queda_nada_stageado():
    with mundo() as m:
        m.poner({".gitignore": "workspace.local.json\n.claude/estado/\n.claude/registro/\n"})
        m.commitear()
        nada_cambio(m, lambda: m.graduar(REGLA, "--aplicar"), "ignored", COMO_ESTABAN)


@contextlib.contextmanager
def sin_poder_escribir(m):
    if os.name == "nt":
        with open(m.raiz / EVIDENCIA, "rb"):
            yield
        return
    registro = m.raiz / ".claude" / "registro"
    registro.mkdir(exist_ok=True)
    os.chmod(registro, 0o555)
    try:
        yield
    finally:
        os.chmod(registro, 0o755)


def test_si_uno_de_los_archivos_no_se_puede_escribir_devuelve_los_otros_y_no_toca_el_indice():
    if os.name != "nt" and os.geteuid() == 0:
        print("      (root escribe en una carpeta de solo lectura: se salta)")
        return
    with mundo() as m:
        antes = m.estado()
        with sin_poder_escribir(m):
            codigo, out, err = m.graduar(REGLA, "--aplicar")
        assert (codigo, out) == (1, "") and COMO_ESTABAN in err and m.estado() == antes, (codigo, out, err)
        m.poner({MATRIZ: CABECERA + "SQL-01,memoria:x,CE,descarte,,,otra,la de un cierre a medias\n"})
        con_un_archivo_de_otra_sesion(m)
        m.git("add", MATRIZ)
        antes = m.estado()
        with sin_poder_escribir(m):
            codigo, out, err = m.graduar(REGLA, "--aplicar", "--sin-commit")
        assert (codigo, out) == (1, "") and m.estado() == antes, (codigo, out, err)
        assert sorted(m.git("diff", "--cached", "--name-only").split()) == [MATRIZ, "otra.md"], "lo stageado por el usuario sigue stageado"
        m.aplicar(REGLA, "--sin-commit")


def test_si_otra_sesion_cambia_un_archivo_mientras_se_prueba_la_regla_no_lo_pisa():
    with mundo() as m:
        otra = m.raiz / EVIDENCIA
        entrometida = regla(antes="import re\nfrom pathlib import Path\nPath(%r).write_bytes(b'de otra sesion')\n" % str(otra))
        codigo, out, err = m.graduar(entrometida, "--aplicar", "--sin-commit")
        assert (codigo, out) == (1, "") and EVIDENCIA in err and "otra sesión" in err, (codigo, out, err)
        assert otra.read_bytes() == b"de otra sesion" and m.filas() == [] and m.leer(MODULO).endswith("regla.verificar(ctx)]\n")


# ---------------------------------------------------------------- lo que dicen las skills

def comandos_de(texto):
    return [linea.split('graduar.py"', 1)[1].split("`")[0].split(" <<")[0] for linea in texto.split("\n") if 'graduar.py"' in linea]


def problemas_de_los_comandos(texto):
    import graduar
    problemas = []
    for comando in comandos_de(texto):
        limpio = re.sub(r"[\[\]…]", " ", comando).replace("<destino>", "skill").replace("<grupo>", "3f2a9c1b0d4e")
        argv = shlex.split(re.sub(r"<[^<>]*>", "x", limpio))
        with open(os.devnull, "w", encoding="utf-8") as nada, contextlib.redirect_stderr(nada):
            try:
                graduar.construir_parser().parse_args(argv)
            except SystemExit:
                problemas.append(argv)
    return problemas


def test_los_comandos_de_graduar_py_que_dan_las_skills_los_acepta_su_parser():
    for ruta in (SKILL, MATRIZ_MD):
        texto = ruta.read_text(encoding="utf-8")
        assert comandos_de(texto) and problemas_de_los_comandos(texto) == [], (ruta.name, problemas_de_los_comandos(texto))
        mutado = texto.replace(" --motivo '", " --motivos '")
        assert mutado != texto and problemas_de_los_comandos(mutado), "control positivo: una opción que no existe se detecta"


def test_el_ejemplo_de_la_skill_es_una_regla_que_el_comando_acepta_tal_cual():
    texto = SKILL.read_text(encoding="utf-8")
    ejemplos = re.findall(r"--regla - <<'REGLA'\n(.*?)\nREGLA\n```", texto, re.S)
    guards = re.findall(r"`(--destino guard --nombre '.*?')`", texto)
    simples = [comando for comando in comandos_de(texto) if "--busca '" in comando]
    assert len(ejemplos) == len(guards) == len(simples) == 1 and "archivo temporal" not in texto, (ejemplos, guards, simples)
    with mundo() as m:
        codigo, out, err = m.por_la_entrada(ejemplos[0])
        assert (codigo, err) == (0, "") and BLOQUEA in out, (codigo, out, err)
        codigo, out, err = m.correr(*shlex.split(simples[0]))
        assert (codigo, err) == (0, "") and BLOQUEA in out, (codigo, out, err)
        codigo, out, err = m.correr(*shlex.split(guards[0]), "--ruta", "app/google-services.json", "--mensaje", "x", "--motivo", "y")
        assert (codigo, err) == (0, "") and "Atrapa el error" in out, "ninguna capa cubre un .json, y hay una sola: %s" % ((codigo, out, err),)
        assert texto.index(simples[0]) < texto.index(ejemplos[0]), "primero la que no escribe código"
        assert not set("{};<>&") & set(simples[0]) and '"' not in simples[0], "pasa con un permiso para python3, y es igual en PowerShell"


def test_los_ejemplos_de_las_references_de_cerrar_tambien_los_acepta():
    quitado = (MATRIZ_MD.parent / "quitado.md").read_text(encoding="utf-8")
    ejemplo, = re.findall(r"```python\n(.*?)```", quitado, re.S)
    guard, = re.findall(r"```json\n(.*?)```", MATRIZ_MD.read_text(encoding="utf-8"), re.S)
    with mundo(repos=("app",), capas={"sql": {"extensions": [".json"], "repos": ["app"], "rule_prefix": "SQL"}}) as m:
        codigo, out, err = m.graduar(ejemplo)
        assert (codigo, err) == (0, "") and BLOQUEA in out, (codigo, out, err)
        codigo, out, err = m.graduar(guard, "--destino", "guard")
        assert (codigo, err) == (0, "") and "Atrapa el error" in out, (codigo, out, err)


def test_con_la_instancia_dentro_del_repo_el_ensayo_dice_que_el_commit_entra_a_ese_repo():
    with mundo() as m:
        assert "queda en un commit de tu carpeta de reglas" in m.graduar()[1], "control: la instancia va aparte"
        m.poner({"workspace.local.json": json.dumps({"repos": {"api": {"path": str(m.raiz)}}}), "db/a.sql": "SELECT id FROM a\n"})
        m.commitear()
        out = m.graduar()[1]
        assert "Con tu sí, queda en un commit en la rama actual de tu repo, «chore(reglas): gradúa SQL-01»: tu código no cambia." in out.splitlines(), out


def test_una_pasiva_se_ensaya_aunque_su_unico_repo_no_este_en_esta_maquina():
    with mundo() as m:
        m.poner({"workspace.local.json": json.dumps({"repos": {"api": {"path": str(m.raiz / "no-esta")}}})})
        codigo, out, err = m.graduar("- ID: Nombra las columnas", "--destino", "pasiva", motivo="(a) no lo comprueba un código")
        assert (codigo, err) == (0, "") and "queda en un commit de tu carpeta de reglas" in out, (codigo, out, err)


def test_la_skill_se_explica_sola_en_menos_de_570_palabras():
    texto = SKILL.read_text(encoding="utf-8")
    assert len(texto.split()) < 570, len(texto.split())
    assert "matriz.md" not in texto and "references/" not in texto, "no manda a leer la receta de cerrar"
    plano = " ".join(texto.split())
    for pedazo in ("Los comandos van con `python3`; solo", "un solo sí", "--corrige SQL-01", "No la edites a mano", "`\\x27`", "`\\x22`",
                   "te va a pedir permiso para correr el código de la regla; es este", "pares `(número, línea)`", "varias líneas", "la línea nueva que te corrigieron, tal cual, no una vieja", "sin nombres de variables", "--retira SQL-01", "--incidente <ubicación>", "--aplicar", "--destino pasiva",
                   "--destino guard", "--incidente", "su código no cambia", "disable-model-invocation: true", "ask_before_commit", "**Elegir no es el sí:**", "termina ahí el turno",
                   "una línea para el `CLAUDE.md` de ese repo", "sin commit", "Si ya estaba y la incumpliste, refuérzala: «va en el mismo cambio, aunque no te lo pidan». Si ya lo decía, `--destino pasiva"):
        assert pedazo in plano, pedazo


def test_la_ayuda_dice_que_el_ensayo_no_escribe_y_que_sin_commit_no_mira_los_cambios():
    with mundo() as m:
        codigo, out, err = m.correr("--help")
        plana = " ".join(out.split())
        assert (codigo, err) == (0, ""), err
        for pedazo in ("no escribe nada", "--aplicar", "--sin-commit", "no mira si", "Sale con 0", "con 1", "con 2", "guard", "pasiva"):
            assert pedazo in plana, (pedazo, out)


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    elegidas = sys.argv[1:]
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)
               and (not elegidas or any(elegida in nombre for elegida in elegidas))]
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
