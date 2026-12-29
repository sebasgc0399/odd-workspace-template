import sys

sys.dont_write_bytecode = True

PREFILTRO = b"writer-"
ENTRADA = None
if __name__ == "__main__":
    try:
        ENTRADA = sys.stdin.buffer.read()
        if PREFILTRO not in ENTRADA:
            sys.exit(0)
    except Exception:
        sys.exit(0)

import itertools
import os
import posixpath
import re
import time

import config_loader
from odd_ws import capas as convencion
from odd_ws import fallas
from odd_ws import hosts
from odd_ws import lector
from odd_ws import rutas
from odd_ws.capacidades import PRE
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, anotar_en_bitacora, carpeta_scratch, clave_foto,
                          correr_hook, host_de, id_valido, plazo_de, por_ruta, raiz_de_instancia)
from odd_ws.eventos import POWERSHELL, Bloquear, Herramienta, Permitir

EMITE = {PRE: (Bloquear,)}
MAX_FOTO = 8 * 1024 * 1024
NULOS = ("/dev/null", "nul", "nul:")

GIT_ESCRIBE = {
    "add", "commit", "push", "checkout", "switch", "stash", "restore", "reset", "rebase", "merge",
    "cherry-pick", "clean", "rm", "mv", "worktree", "pull", "revert", "apply", "am", "update-index",
}
GIT_LECTURA_DE = {"stash": {"list", "show"}, "worktree": {"list"}}
RAMA_BORRA = re.compile(r"^-[A-Za-z]*[dD]")
GRAVE_ESCAPADO = re.compile(r"`([` \t\r\n])")
COMILLAS_PS = re.compile(r"`.|'[^']*'?|\"(?:`.|[^\"`])*\"?", re.DOTALL)
ESCRIBEN_TODO = {
    "tee", "tee-object", "set-content", "add-content", "out-file", "clear-content", "clc", "new-item", "remove-item", "rename-item", "set-item",
    "ni", "sc", "ac", "rm", "del", "erase", "rmdir", "rd", "ri", "ren", "rni", "rename", "mv", "move", "move-item", "mi",
    "touch", "truncate", "unlink", "shred",
}
PRIMER_POSICIONAL = {"set-content", "add-content", "out-file", "clear-content", "clc", "tee-object", "new-item", "set-item", "sc", "ac", "ni"}
COPIAN = {"cp", "copy", "copy-item", "cpi", "xcopy", "robocopy", "install"}
COPIAN_CON_BARRAS = {"xcopy", "robocopy"}
SIN_CONTENIDO = {"rm", "del", "erase", "rmdir", "rd", "ri", "remove-item", "unlink", "shred", "truncate", "clear-content", "clc", "touch"}
MUEVEN = {"mv", "move", "move-item", "mi", "ren", "rename", "rename-item", "rni"}
RENOMBRAN = {"ren", "rename-item", "rni"}
PARCHES = ("apply_patch", "applypatch")
ESCRIBEN = {*PARCHES, "git", "sed", "gsed", "perl", "python", "python3", "py", "dd", "tee", "rm", "cp", "mv", "touch", "truncate"} | {
    nombre for nombre in ESCRIBEN_TODO | COPIAN if "-" in nombre}
DE_UNA_VARIABLE = re.compile(r"\$[{(]?(\w+)")
SUELTA = re.compile(r"(?<![\w${(])(\w+)(?!\w|[ \t]*\+?=)")
CODIGO_DE_PYTHON = re.compile(r"(?s)\s-\w*c\s+(['\"])(.*?)\1")
SIN_LETRAS = re.compile(r"(?:\\[nrt]|[\W\d_])*")
OPCION_BARRA = re.compile(r"^/[A-Za-z?][A-Za-z0-9_]*(:.*)?$")
PERL_EN_SITIO = re.compile(r"^-(?:(?![MmIdDxFCeE])[A-Za-z0-9])*i")
CLR_LLAMADA = re.compile(
    r"\[(?:System\.)?IO\.File\]::(WriteAll\w+|AppendAll\w+|Delete|Create|OpenWrite|CreateText|AppendText|Copy|Move|Replace)\s*\(",
    re.IGNORECASE)
CLR_LITERAL = re.compile(r"^\s*(?:'([^']*)'|\"([^\"$`]*)\")\s*$", re.DOTALL)
CLR_VARIABLE = re.compile(r"^\s*\$(\w+)\s*$")
CLR_COMILLADO = re.compile(r"'([^']*)'|\"([^\"]*)\"")
CLR_COMBINAR = re.compile(r"\[(?:System\.)?IO\.Path\]::Combine\s*\(", re.IGNORECASE)
FIND_OPCIONES_INICIO = {"-h", "-l", "-p"}
PY_BANDERAS_C = re.compile(r"^-[A-Za-z]+c$")
CLR_DESTINO_SEGUNDO = {"copy", "move"}
PY_COMILLADO = re.compile(r"""(['"])((?:\\.|(?!\1).)*)\1""", re.DOTALL)
PY_ESCRIBE = re.compile(
    r"""open\s*\(\s*[^,)]+,\s*['"][rwabxt+]*[wax+][rwabxt+]*['"]|\.open\s*\(\s*['"][rwabxt+]*[wax+][rwabxt+]*['"]|"""
    r"""mode\s*=\s*['"][rwabxt+]*[wax+][rwabxt+]*['"]|write_text|write_bytes|\.write\s*\(|shutil\.|"""
    r"""os\.(remove|rename|replace|unlink|rmdir|removedirs|makedirs|mkdir)|\.unlink\s*\(|\.rename\s*\(|\.rmdir\s*\(|\.touch\s*\(""")
PY_SIN_CONTENIDO = re.compile(r"shutil\.rmtree|os\.(?:remove|unlink|rmdir|removedirs|makedirs|mkdir)\b|\.unlink\s*\(|\.rmdir\s*\(|\.touch\s*\(")
PY_LLAMADA = re.compile(r"\b(os\.(?:rename|replace)|shutil\.(?:copy\w*|move)|open|write_text|write_bytes|rename|replace)\s*\(")
PY_MODO_ESCRIBE = re.compile(r"""^\s*(?:mode\s*=\s*)?(['"])[rwabxt+]*[wax+][rwabxt+]*\1\s*$""")
PY_LITERAL = re.compile(r"""^\s*[rRuU]?(['"])((?:\\.|(?!\1).)*)\1\s*$""", re.DOTALL)
PY_RECEPTOR = re.compile(r"""\bPath\s*\(\s*[rRuU]?(['"])((?:\\.|(?!\1).)*)\1\s*\)\s*\.$""")
PS_SIN_RUTA = {"value", "inputobject", "encoding", "width", "name", "itemtype", "type", "delimiter", "variable"}
RUTA_EN_UNA_TABLA = re.compile(r"(?i)\b(?:(?:literal|file|ps)?path|lp)['\"]?\s*=\s*['\"]([^'\"]+)['\"]")
PS_RUTA = {"path", "literalpath", "lp", "pspath", "filepath"}
PS_INTERRUPTORES = {"force", "nonewline", "passthru", "append", "noclobber", "whatif", "confirm", "asbytestream", "verbose", "debug",
                    "usetransaction"}
PY_PROCESO = re.compile(r"subprocess|os\.system|os\.popen|\bPopen\b|check_call|check_output|os\.exec|os\.spawn")
PY_GIT = re.compile(r"\bgit(?:\.exe)?\b")
PYTHON_RE = re.compile(r"python[0-9.]*|py|pythonw")
OPCIONES_DESTINO = {"-destination", "-t", "--target-directory", "-dest"}
SUFIJO_DE_SED = re.compile(r"\.\w+")
SED_EN_SITIO = re.compile(r"^-[A-Za-z]*i")
DOS_PUNTOS = re.compile(r"(?:^|[\\/])\.\.(?:[\\/]|$)")
MAX_CITA = 300

_COLECTOR = None
_ESCRITURAS = None
_OPERACION = "contenido"
_ZONAS = None
_LIMITE = None
_ORDEN = None
_VERIFICAR = []


class _SinTiempo(Exception):
    pass


def _vigente():
    if _LIMITE is not None and time.monotonic() > _LIMITE:
        raise _SinTiempo()


def _verificar_capa():
    if not _VERIFICAR:
        import verificar_capa
        _VERIFICAR.append(verificar_capa)
    return _VERIFICAR[0]


def _canonica(ruta):
    try:
        return config_loader.canonica(ruta)
    except (OSError, ValueError):
        return None


class Zonas:
    def __init__(self, config, entorno=None):
        origen = os.environ if entorno is None else entorno
        self.entorno = {k.upper(): v for k, v in origen.items()} if os.name == "nt" else dict(origen)
        self.config = config
        self.raiz = config_loader.canonica(config["raiz"])
        self.arboles = [config_loader.canonica(r) for repo in config["repos"].values()
                        for r in [repo["path"], *repo.get("worktrees", [])]]
        self.padres = []
        for capa in config["layers"].values():
            for patron in capa.get("workshop") or []:
                partes = patron.split("/")
                self.padres.append("/".join(partes[:-1]))
                if partes[-1] == "**":
                    self.padres.append(patron)
        carpeta = carpeta_scratch(self.entorno)
        self.scratch = config_loader.canonica(carpeta) if carpeta else None
        self._archivos, self._carpetas = {}, {}

    def variable(self, nombre):
        return self.entorno.get(nombre.upper() if os.name == "nt" else nombre)

    def _scratch_canonica(self, canonica):
        return self.scratch is not None and config_loader._dentro(canonica, self.scratch)

    def es_scratch(self, ruta):
        canonica = _canonica(ruta) if isinstance(ruta, str) and ruta else None
        return canonica is not None and self._scratch_canonica(canonica)

    def _alcanza_un_repo(self, canonica):
        return any(config_loader._dentro(canonica, arbol) or config_loader._dentro(arbol, canonica) for arbol in self.arboles)

    def archivo(self, ruta):
        if ruta not in self._archivos:
            _vigente()
            c = _canonica(ruta)
            if c is None or self._scratch_canonica(c):
                self._archivos[ruta] = False
            elif self._alcanza_un_repo(c):
                self._archivos[ruta] = True
            else:
                self._archivos[ruta] = (config_loader._dentro(c, self.raiz)
                                        and config_loader.clasificar(ruta, self.config) is not None)
        return self._archivos[ruta]

    def carpeta(self, ruta):
        if ruta not in self._carpetas:
            _vigente()
            c = _canonica(ruta)
            if c is None or self._scratch_canonica(c):
                self._carpetas[ruta] = False
            elif self._alcanza_un_repo(c):
                self._carpetas[ruta] = True
            elif not config_loader._dentro(c, self.raiz):
                self._carpetas[ruta] = False
            else:
                relativa = config_loader._relativa(c, self.raiz)
                relativa = "" if relativa == "." else relativa
                self._carpetas[ruta] = any(config_loader.coincide(relativa, p) for p in self.padres)
        return self._carpetas[ruta]


_normalizar = rutas.normalizar
_es_relativa = rutas.es_relativa
_ubicar = rutas.ubicar
_absoluta = rutas.absoluta
_antes_del_comodin = rutas.antes_del_comodin


def _de_afuera(nombre):
    if _ZONAS is not None:
        return _ZONAS.variable(nombre)
    return os.environ.get(nombre)


def _variable(nombre):
    return lector.con_sus_valores(_ORDEN.valores if _ORDEN else {}, _de_afuera)(nombre)


def _resolver(ruta, cwd):
    return rutas.resolver(ruta, cwd, _variable)


def _es_dispositivo(r):
    if r.lower() in NULOS:
        return True
    return os.name == "nt" and os.path.abspath(r).startswith("\\\\.\\")


def _ruta_recogida(ruta, cwd):
    if _ORDEN and _ORDEN.valores and "$" in ruta:
        ruta = rutas.expandir(ruta, None, lector.con_sus_valores(_ORDEN.valores, lambda _: None))[0] or ruta
    r = _normalizar(ruta)
    if _es_dispositivo(r):
        return None
    if _es_relativa(r) and cwd:
        r = _normalizar(cwd) + "/" + r
    return posixpath.normpath(r)


def _recoger(ruta, cwd):
    if len(_COLECTOR) >= 100:
        return
    r = _ruta_recogida(ruta, cwd)
    if r is None:
        return
    if r not in _COLECTOR:
        _COLECTOR.append(r)
    if _OPERACION == "contenido":
        _anotar_escritura(r)


def _anotar_escritura(r):
    if _ESCRITURAS is not None and r not in _ESCRITURAS and len(_ESCRITURAS) < 100:
        _ESCRITURAS.append(r)


def _con_operacion(operacion, funcion, *args):
    global _OPERACION
    previa, _OPERACION = _OPERACION, operacion
    try:
        return funcion(*args)
    finally:
        _OPERACION = previa


def _es_carpeta(destino, cwd):
    if not destino or destino.startswith("&"):
        return False
    if destino.endswith(("/", "\\")):
        return True
    r = _ruta_recogida(destino, cwd)
    return r is not None and not rutas.en_una_red_ajena(r) and os.path.isdir(r)


def _recoger_destino(fuentes, destino, cwd, renombra=False):
    if not destino or destino.startswith("&"):
        return
    if renombra and fuentes and not re.search(r"[\\/]", destino):
        _con_operacion("nombre", _protegida, destino, cwd)
        r = _ruta_recogida("/".join(re.split(r"[\\/]", fuentes[0])[:-1] + [destino]), cwd)
        if r is not None:
            _anotar_escritura(r)
        return
    if fuentes and _es_carpeta(destino, cwd):
        _con_operacion("carpeta", _protegida, destino, cwd)
        for fuente in fuentes:
            r = _ruta_recogida(destino.rstrip("\\/") + "/" + re.split(r"[\\/]", fuente.rstrip("\\/"))[-1], cwd)
            if r is not None:
                _anotar_escritura(r)
        return
    _protegida(destino, cwd)


def _destino_de_cmdlet(cmd, rest):
    ruta, nombre, posicionales, i = None, None, [], 0
    while i < len(rest):
        t = rest[i]
        if len(t) > 1 and t[0] == "-" and not t[1].isdigit():
            parametro, dos_puntos, pegado = t[1:].partition(":")
            parametro = parametro.lower()
            if parametro in PS_INTERRUPTORES:
                i += 1
                continue
            valor = pegado if dos_puntos else (rest[i + 1] if i + 1 < len(rest) else None)
            i += 1 if dos_puntos else 2
            if parametro in PS_RUTA:
                ruta = valor
            elif parametro == "name":
                nombre = valor
            continue
        posicionales.append(t)
        i += 1
    destino = ruta if ruta is not None else (posicionales[0] if posicionales else None)
    if nombre and cmd in ("new-item", "ni"):
        return destino.rstrip("\\/") + "/" + nombre if destino else nombre
    return destino


def _se_entiende(t):
    nombre = t[1:].partition(":")[0].lower()
    return t[:1] != "-" or nombre in PS_INTERRUPTORES | PS_RUTA | PS_SIN_RUTA or lector.PS_CON_VALOR.match("-" + nombre) is not None


def _se_resuelve(ruta, cwd):
    return "$(" not in ruta and rutas.expandir(ruta, cwd, _variable)[0] is not None


def _rutas_de_un_cmdlet(cmd, rest, cwd):
    tablas = [t for t in rest if lector.SPLAT.fullmatch(t) and not getattr(t, "citada", False)]
    if tablas:
        return [t for t in _posicionales(rest) if t not in tablas] + (RUTA_EN_UNA_TABLA.findall(_ORDEN.texto) or tablas)
    if cmd not in PRIMER_POSICIONAL:
        sueltas = _posicionales([t for t, previa in zip(rest, [""] + rest) if not lector.PS_CON_VALOR.match(previa)])
        return sueltas if sueltas and all(_se_resuelve(t, cwd) for t in sueltas) else _posicionales(rest)
    if all(map(_se_entiende, rest)) and not any("," in t and not getattr(t, "citada", False) for t in rest):
        destino = _destino_de_cmdlet(cmd, rest)
        if destino is None or _se_resuelve(destino, cwd):
            return [destino] if destino else []
    return _posicionales(rest)


def _recoger_escritura(cmd, objetivos, cwd, rest):
    if cmd in PRIMER_POSICIONAL:
        for objetivo in objetivos[:1]:
            _con_operacion("posicional", _protegida, objetivo, cwd)
        destino = _destino_de_cmdlet(cmd, list(rest))
        if cmd not in SIN_CONTENIDO and destino and not destino.startswith("&"):
            r = _ruta_recogida(destino, cwd)
            if r is not None:
                _anotar_escritura(r)
        return
    if cmd in MUEVEN and len(objetivos) >= 2:
        for fuente in objetivos[:-1]:
            _con_operacion("borrado", _protegida, fuente, cwd)
        _recoger_destino(objetivos[:-1], objetivos[-1], cwd, cmd in RENOMBRAN)
        return
    operacion = "borrado" if cmd in SIN_CONTENIDO else "contenido"
    for objetivo in objetivos:
        _con_operacion(operacion, _protegida, objetivo, cwd)


def _protegida(ruta, cwd):
    if not ruta or ruta.startswith("&"):
        return False
    if _COLECTOR is not None:
        _recoger(ruta, cwd)
        return False
    return _decidir(ruta, cwd)


def _lecturas(ruta):
    return [ruta, ruta.real] if getattr(ruta, "real", None) else [ruta]


def _decidir(ruta, cwd):
    return _ZONAS is not None and any(_decidir_lectura(lectura, cwd) for lectura in _lecturas(ruta))


def _decidir_lectura(ruta, cwd):
    expandida, prefijo = rutas.expandir(ruta.strip(), cwd, _variable)
    if expandida is None:
        carpeta = _ubicar(prefijo, cwd) if prefijo else None
        return carpeta is not None and _ZONAS.carpeta(carpeta)
    r = _ubicar(expandida, cwd)
    if r is None or _es_dispositivo(r):
        return False
    if _ZONAS.archivo(r):
        return True
    prefijo = _antes_del_comodin(expandida)
    carpeta = _ubicar(prefijo, cwd) if prefijo is not None else None
    return carpeta is not None and _ZONAS.carpeta(carpeta)


def _zona(ruta, cwd):
    if not ruta:
        return False
    if _decidir(ruta, cwd):
        return True
    carpetas = [_resolver(lectura.rstrip("\\/"), cwd) for lectura in _lecturas(ruta)]
    return _ZONAS is not None and any(_ZONAS.carpeta(carpeta) for carpeta in carpetas if carpeta)


def _git(args):
    i = lector.subcomando_de_git(args)
    sub, resto = (args[i].lower(), args[i + 1:]) if i < len(args) else ("", [])
    if any((a.lower() + "=" + b.lower()).startswith("--config-env=alias.%s=" % sub) for a, b in zip(args[:i], args[1:i] + [""])) or \
            any(p.lower().startswith("--config-env=alias.%s=" % sub) for p in args[:i]):
        return "alias " + sub
    if sub == "branch":
        return sub if any(RAMA_BORRA.match(p) or p == "--delete" for p in resto) else None
    primera = next((p.lower() for p in resto if not p.startswith("-")), None)
    return sub if sub in GIT_ESCRIBE and primera not in GIT_LECTURA_DE.get(sub, ()) else None


def _posicionales(tokens):
    return [t for t in tokens if not t.startswith("-")]


def _python_escribe(rest, cwd, cuerpos):
    codigo = next((rest[k + 1] for k, t in enumerate(rest[:-1]) if t == "-c" or PY_BANDERAS_C.match(t)), None)
    if codigo is not None:
        return _python_codigo_escribe(codigo, cwd)
    if "-m" in rest or ("-" not in rest and any(not t.startswith("-") and rest[k - 1:k] not in (["-X"], ["-W"]) for k, t in enumerate(rest))):
        return None
    return next(filter(None, (_python_codigo_escribe(cuerpo, cwd) for cuerpo in cuerpos)), None)


def _python_codigo_escribe(codigo, cwd):
    if PY_PROCESO.search(codigo) and PY_GIT.search(codigo):
        palabras = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]*", codigo)}
        escritura = sorted(palabras & GIT_ESCRIBE)
        if escritura:
            return "git %s" % escritura[0]
    if PY_ESCRIBE.search(codigo):
        operacion = "contenido" if PY_ESCRIBE.search(PY_SIN_CONTENIDO.sub("", codigo)) else "borrado"
        if _ESCRITURAS is not None and operacion == "contenido":
            precisos = _py_destinos(codigo)
            if precisos is not None:
                operacion = "python"
                for destino in precisos:
                    r = _ruta_recogida(destino, cwd)
                    if r is not None:
                        _anotar_escritura(r)
        for m in PY_COMILLADO.finditer(codigo):
            if codigo.startswith(".join(", m.end()):
                continue
            if (_COLECTOR is None or re.search(r"[\\/.]", m.group(2))) and _con_operacion(operacion, _protegida, m.group(2), cwd):
                return m.group(2)
    return None


def _argumentos_py(codigo, desde):
    args, actual, profundidad, comilla, i = [], [], 0, None, desde
    while i < len(codigo):
        c = codigo[i]
        if comilla:
            actual.append(c)
            if c == "\\" and i + 1 < len(codigo):
                actual.append(codigo[i + 1])
                i += 2
                continue
            if c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
            actual.append(c)
        elif c in "([{":
            profundidad += 1
            actual.append(c)
        elif c in ")]}":
            if profundidad == 0:
                args.append("".join(actual))
                return args
            profundidad -= 1
            actual.append(c)
        elif c == "," and profundidad == 0:
            args.append("".join(actual))
            actual = []
        else:
            actual.append(c)
        i += 1
    return None


def _literal_py(texto):
    m = PY_LITERAL.match(texto)
    return m.group(2) if m else None


def _py_destinos(codigo):
    destinos = []
    for m in PY_LLAMADA.finditer(codigo):
        nombre = m.group(1)
        args = _argumentos_py(codigo, m.end())
        if args is None:
            return None
        previo = codigo[:m.start()]
        metodo = previo.endswith(".")
        receptor = PY_RECEPTOR.search(previo) if metodo else None
        if nombre == "open":
            if not any(PY_MODO_ESCRIBE.match(a) for a in (args if metodo else args[1:])):
                continue
            literal = (receptor.group(2) if receptor else None) if metodo else _literal_py(args[0])
        elif nombre in ("write_text", "write_bytes", "rename", "replace"):
            if not metodo or (nombre == "replace" and receptor is None):
                continue
            if nombre in ("write_text", "write_bytes"):
                literal = receptor.group(2) if receptor else None
            else:
                literal = _literal_py(args[0]) if receptor and args else None
        else:
            literal = _literal_py(args[1]) if len(args) >= 2 else None
        if literal is None:
            return None
        destinos.append(literal)
    return destinos


def _objetivos(rest, opciones_script, quitar_script):
    posicionales, script, i = [], False, 0
    while i < len(rest):
        t = rest[i]
        if t in opciones_script or t.startswith(("--expression", "--file")):
            script = True
            i += 1 if "=" in t else 2
            continue
        if t and not t.startswith("-") and not (rest[i - 1:i] == ["-i"] and SUFIJO_DE_SED.fullmatch(t)):
            posicionales.append(t)
        i += 1
    if quitar_script and not script and posicionales:
        posicionales = posicionales[1:]
    return posicionales


def _escribe(cmd, rest, cwd, cuerpos):
    if cmd in ("sed", "gsed"):
        if not any(SED_EN_SITIO.match(t) or t.startswith("--in-place") for t in rest):
            return None
        objetivos = _objetivos(rest, ("-e", "-f"), True) if _COLECTOR is not None else _posicionales(rest)
        return next((t for t in objetivos if _protegida(t, cwd)), None)
    if cmd == "perl":
        if not any(PERL_EN_SITIO.match(t) for t in rest if t.startswith("-")):
            return None
        objetivos = _objetivos(rest, ("-e", "-E"), False) if _COLECTOR is not None else _posicionales(rest)
        return next((t for t in objetivos if _protegida(t, cwd)), None)
    if PYTHON_RE.fullmatch(cmd):
        return _python_escribe(rest, cwd, cuerpos)
    if cmd in PARCHES:
        from odd_ws.hosts.codex import en_el_parche

        return next((ruta for texto in (*cuerpos, *rest) for ruta in en_el_parche(texto) if _protegida(ruta, cwd)), None)
    if cmd in COPIAN_CON_BARRAS:
        posicionales = [t for t in rest if not t.startswith("-") and not OPCION_BARRA.match(t)]
        destino = posicionales[1] if len(posicionales) >= 2 else None
        if destino and (_protegida(destino, cwd) or _zona(destino, cwd)):
            return destino
        return None
    if cmd in ESCRIBEN_TODO:
        if _COLECTOR is not None:
            _recoger_escritura(cmd, _posicionales(rest), cwd, rest)
            return None
        objetivos = _rutas_de_un_cmdlet(cmd, list(rest), cwd) if _ORDEN and _ORDEN.powershell else _posicionales(rest)
        return next((t for t in objetivos if _protegida(t, cwd)), None)
    if cmd in COPIAN:
        destino, posicionales, i = None, [], 0
        fuentes = None
        while i < len(rest):
            t = rest[i]
            if t.lower() in OPCIONES_DESTINO and i + 1 < len(rest):
                destino = rest[i + 1]
                i += 2
                continue
            if not t.startswith("-"):
                posicionales.append(t)
            i += 1
        if destino is not None:
            fuentes = posicionales
        elif len(posicionales) >= 2:
            destino, fuentes = posicionales[-1], posicionales[:-1]
        if _COLECTOR is not None:
            _recoger_destino(fuentes or [], destino, cwd)
            return None
        return destino if destino and _protegida(destino, cwd) else None
    if cmd == "dd":
        return next((t[3:] for t in rest if t.startswith("of=") and _protegida(t[3:], cwd)), None)
    return None


def _argumentos(texto, desde, maximo=2):
    args, actual, profundidad, comilla = [], [], 0, None
    for c in texto[desde:desde + 2000]:
        if comilla:
            actual.append(c)
            if c == comilla:
                comilla = None
        elif c in "'\"":
            comilla = c
            actual.append(c)
        elif c in "([{":
            profundidad += 1
            actual.append(c)
        elif c in ")]}" and profundidad == 0:
            break
        elif c in ")]}":
            profundidad -= 1
            actual.append(c)
        elif c == "," and profundidad == 0:
            args.append("".join(actual))
            actual = []
            if len(args) >= maximo:
                return args
        else:
            actual.append(c)
    args.append("".join(actual))
    return args


def _con_raiz(literal):
    return _absoluta(_normalizar(literal)) or literal.startswith("$") and _resolver(literal, None) is not None


def _clr_destino(expresion, cwd, texto=""):
    variable = CLR_VARIABLE.match(expresion)
    if variable:
        asignado = re.search(r"\$" + re.escape(variable.group(1)) + r"\s*=\s*('[^']*'|\"[^\"$`]*\")", texto, re.IGNORECASE)
        if asignado:
            expresion = asignado.group(1)
    literal = CLR_LITERAL.match(expresion)
    if literal:
        ruta = literal.group(1) if literal.group(1) is not None else literal.group(2)
        return ruta if _protegida(ruta, cwd) else None
    if _COLECTOR is not None:
        return None
    literales = [a or b for a, b in CLR_COMILLADO.findall(expresion)]
    candidatos = literales + (["/".join(l.strip("\\/") for l in literales)] if len(literales) > 1 else [])
    exentas = literales
    combinar = len(literales) > 1 and CLR_COMBINAR.search(expresion) is not None
    if len(literales) > 1 and (any(DOS_PUNTOS.search(l) for l in literales) or combinar and any(map(_con_raiz, literales[1:]))):
        unida = literales[0]
        for l in literales[1:]:
            unida = l if combinar and _con_raiz(l) else unida.rstrip("\\/") + "/" + l.strip("\\/")
        exentas = [unida]
        candidatos += exentas
    if _ZONAS is not None and any(_ZONAS.es_scratch(_resolver(l, None)) for l in exentas):
        return None
    if any(_zona(c, cwd) for c in candidatos):
        return expresion.strip()
    return expresion.strip() if cwd and _zona(cwd, None) else None


def _clr(texto, cwd):
    for m in CLR_LLAMADA.finditer(texto):
        args = _argumentos(texto, m.end())
        indice = 1 if m.group(1).lower() in CLR_DESTINO_SEGUNDO else 0
        if indice >= len(args):
            continue
        operacion = "borrado" if m.group(1).lower() == "delete" else "contenido"
        destino = _con_operacion(operacion, _clr_destino, args[indice], cwd, texto)
        if destino:
            return "[IO.File]::%s sobre %s" % (m.group(1), destino)
    return None


def _lote_sin_ruta(cmd, rest):
    if cmd in ("sed", "gsed"):
        return any(SED_EN_SITIO.match(t) or t.startswith("--in-place") for t in rest)
    if cmd == "perl":
        return any(PERL_EN_SITIO.match(t) for t in rest if t.startswith("-"))
    if cmd in COPIAN_CON_BARRAS:
        return False
    if cmd in COPIAN:
        destino, posicionales, i = None, [], 0
        while i < len(rest):
            if rest[i].lower() in OPCIONES_DESTINO and i + 1 < len(rest):
                destino = rest[i + 1]
                i += 2
                continue
            if not rest[i].startswith("-"):
                posicionales.append(rest[i])
            i += 1
        if destino is None and len(posicionales) >= 2:
            destino = posicionales[-1]
        return destino is None or "{" in destino
    return cmd in ESCRIBEN_TODO


def _graves_fuera_de_simples(texto):
    return COMILLAS_PS.sub(lambda m: m.group(0) if m.group(0)[0] == "'" else GRAVE_ESCAPADO.sub(r"\1", m.group(0)), texto)


def _zona_del_lote(orden, ordenes, find, cwd):
    if find is None:
        nombradas = [p for o in ordenes for p in o.palabras if not p.startswith("-") and ("/" in p or "\\" in p)]
        return any(_zona(ruta, cwd) for ruta in filter(None, [cwd] + nombradas))
    inicio = next((k for k, p in enumerate(find.args) if p.lower() not in FIND_OPCIONES_INICIO), 0)
    raices = list(itertools.takewhile(lambda p: not p.startswith("-"), find.args[inicio:]))
    return any(_zona(ruta, cwd) for ruta in raices or [cwd])


def _motivo(orden, ordenes, cwd):
    for destino in orden.salidas:
        if _protegida(destino, cwd):
            return "redirección (>) a %s" % destino
    if orden.nombre == "git":
        sub = _git(orden.args) or _git(orden.leidos)
        return "git %s" % sub if sub else None
    ruta = _escribe(orden.nombre, orden.args, cwd, orden.cuerpos)
    if ruta:
        return "%s sobre %s" % (orden.nombre, ruta)
    if _COLECTOR is not None:
        return None
    if orden.nombre == "find" and "-delete" in orden.args and _zona_del_lote(orden, ordenes, orden, cwd):
        return "find -delete en una zona protegida"
    xargs = any(lector.nombre_de(p) == "xargs" for p in orden.previas)
    if (xargs or orden.lote) and _lote_sin_ruta(orden.nombre, orden.args) and _zona_del_lote(orden, ordenes, orden.lote, cwd):
        return "%s %s en una zona protegida" % ("xargs" if xargs else "find -exec", orden.nombre)
    return None


def _de_lo_que_sobra(comando, ordenes, sobran):
    variables = set(DE_UNA_VARIABLE.findall(comando)) - set(SUELTA.findall(comando))
    textos = [texto for orden in ordenes for texto in orden.cuerpos + [p for p in orden.palabras if " " in p]]
    for orden in (orden for sobra in sobran for orden in sobra.anidadas(ESCRIBEN)):
        orden.cuerpos, orden.lote = textos, orden.lote if orden.lote and orden.lote.nombre == "find" else None
        for palabras in (orden.salidas, orden.args):
            palabras[:] = [lector.palabra("$" + p) if re.match(r"\w*", p).group() in variables else p
                           for p in palabras if p[:1] == "-" or orden.nombre == "git" or not SIN_LETRAS.fullmatch(p)]
        if PYTHON_RE.fullmatch(orden.nombre) and "-c" in orden.args:
            orden.args, orden.cuerpos = ["-"], [codigo for texto in textos for _, codigo in CODIGO_DE_PYTHON.findall(texto)] or textos
        yield orden


def _recorrer(comando, cwd, herramienta):
    global _ORDEN
    try:
        return _recorrer_las_ordenes(comando, cwd, herramienta)
    finally:
        _ORDEN = None


def _recorrer_las_ordenes(comando, cwd, herramienta):
    global _ORDEN
    powershell = herramienta in ("PowerShell", POWERSHELL)
    ordenes, textos = list(lector.leer(comando, powershell, cwd, _variable, _vigente)), set()
    for orden in ordenes:
        _vigente()
        _ORDEN = orden
        texto = _graves_fuera_de_simples(orden.texto) if orden.powershell else orden.texto
        for carpeta in orden.carpetas if not orden.indirecta else ():
            motivo = None if (texto, carpeta) in textos else _clr(texto, carpeta)
            textos.add((texto, carpeta))
            motivo = motivo or _motivo(orden, ordenes, carpeta)
            if motivo and _COLECTOR is None:
                return motivo
    _ORDEN = None
    sobran = lector.releer(comando, powershell, ordenes, cwd, _variable, _vigente)
    for orden in _de_lo_que_sobra(comando, ordenes, sobran):
        _vigente()
        _ORDEN = orden
        for carpeta in orden.carpetas:
            motivo = _motivo(orden, sobran, carpeta)
            if motivo and _COLECTOR is None:
                return motivo
    return None


def analizar(comando, cwd=None, zonas=None, herramienta=None):
    global _ZONAS
    previo, _ZONAS = _ZONAS, zonas
    try:
        return _recorrer(comando, cwd, herramienta)
    finally:
        _ZONAS = previo


def _recogidas(comando, cwd, herramienta):
    global _COLECTOR, _ESCRITURAS
    previas = _COLECTOR, _ESCRITURAS
    _COLECTOR, _ESCRITURAS = [], []
    try:
        if isinstance(comando, str) and comando.strip():
            _recorrer(comando, cwd if isinstance(cwd, str) else None, herramienta)
        return _COLECTOR, _ESCRITURAS
    finally:
        _COLECTOR, _ESCRITURAS = previas


def destinos(comando, cwd=None, herramienta=None):
    return _recogidas(comando, cwd, herramienta)[0]


def escrituras(comando, cwd=None, herramienta=None):
    return _recogidas(comando, cwd, herramienta)[1]


def _cita(comando):
    if not isinstance(comando, str):
        return ""
    return "\nComando: «%s»" % (comando if len(comando) <= MAX_CITA else comando[:MAX_CITA] + "…")


def _mensaje(motivo, comando):
    if motivo.startswith("git "):
        que = ("`%s`: los writers no commitean, no cambian de rama ni tocan el índice; eso lo decide el orquestador o el "
               "usuario. Deja el árbol como está y reporta los archivos en el bloque `## Resultado`." % motivo)
    else:
        que = ("%s: una escritura por shell esquiva a verificar_capa en los archivos de capa y en los repos declarados en "
               "workspace.config.json." % motivo)
    return "writer-guard bloqueó el comando. %s Para cambiar código usa Edit o Write." % que + _cita(comando)


def _delega(capa):
    return ("la capa %s, y writer-sin-capa solo escribe los archivos que no son de ninguna capa. No lo toques: anótalo en tu bloque "
            "`## Resultado`, y el orquestador lo delega a writer-%s." % (capa, capa))


def _de_una_capa(rutas, cwd, config):
    for ruta in rutas:
        resuelta = _resuelta(ruta, cwd)
        capa = None if _canonica(resuelta) is None else config_loader.clasificar(resuelta, config)
        if capa is not None:
            return ruta, capa[0]
    return None


def _edicion_de_una_capa(evento, config):
    hallada = _de_una_capa(evento.rutas, evento.cwd, config)
    if hallada is None:
        return None
    ruta, capa = hallada
    return Bloquear("writer-guard bloqueó la edición: %s es de %s" % (ruta, _delega(capa)))


def _comando_de_una_capa(comando, cwd, config, dialecto):
    hallada = _de_una_capa(destinos(comando, cwd, dialecto), cwd, config)
    if hallada is None:
        return None
    ruta, capa = hallada
    return Bloquear("writer-guard bloqueó el comando: escribe en %s, que es de %s" % (ruta, _delega(capa)) + _cita(comando))


def carpeta_fotos(raiz, sesion, agente):
    return os.path.join(raiz, convencion.ESTADO_WRITERS, sesion, agente + ".fotos")


def _podar_sesiones_viejas(base, actual):
    try:
        _verificar_capa()._podar(base, actual)
    except (Exception, SystemExit):
        return


def _resuelta(ruta, cwd):
    return os.path.join(cwd, ruta) if not os.path.isabs(ruta) and isinstance(cwd, str) else ruta


def _preparar(carpeta, sesion):
    sesion_nueva = not os.path.isdir(os.path.dirname(carpeta))
    os.makedirs(carpeta, exist_ok=True)
    if sesion_nueva:
        _podar_sesiones_viejas(os.path.dirname(os.path.dirname(carpeta)), sesion)


def _anotar_falla(evento, error, raiz):
    fallas.anotar_una_vez("writer_guard", {"hook_event_name": hosts.PRE, "session_id": evento.sesion}, error, str(raiz))


def tomar_foto(evento, raiz):
    try:
        sesion, agente = evento.sesion, evento.id_agente
        ruta = evento.rutas[0] if evento.rutas else None
        if not (id_valido(sesion) and id_valido(agente)):
            return
        if not ruta:
            return
        ruta = _resuelta(ruta, evento.cwd)
        if rutas.en_una_red_ajena(ruta):
            return
        carpeta = carpeta_fotos(raiz, sesion, agente)
        clave = clave_foto(ruta)
        foto, nuevo = os.path.join(carpeta, clave + ".foto"), os.path.join(carpeta, clave + ".nuevo")
        if os.path.exists(foto) or os.path.exists(nuevo):
            return
        _preparar(carpeta, sesion)
        if os.path.isfile(ruta):
            if os.path.getsize(ruta) > MAX_FOTO:
                return
            with open(ruta, "rb") as f:
                contenido = f.read()
            try:
                with open(foto, "xb") as f:
                    f.write(contenido)
            except FileExistsError:
                return
            except BaseException:
                try:
                    os.remove(foto)
                except OSError:
                    pass
                raise
        else:
            with open(nuevo, "x", encoding="utf-8") as f:
                f.write(os.path.abspath(ruta))
    except (Exception, SystemExit) as error:
        _anotar_falla(evento, error, raiz)


def _foto(evento, raiz):
    tomar_foto(evento, raiz)
    return Permitir()


def _registro(evento):
    if evento.tipo == "edicion":
        return {"tipo": "edicion", "rutas": [os.path.abspath(_resuelta(ruta, evento.cwd)) for ruta in evento.rutas]}
    return {"tipo": "shell", "comando": evento.comando, "dialecto": evento.dialecto}


def anotar(evento, raiz):
    try:
        sesion, agente = evento.sesion, evento.id_agente
        if not (id_valido(sesion) and id_valido(agente)):
            return
        registro = _registro(evento)
        carpeta = carpeta_fotos(raiz, sesion, agente)
        _preparar(carpeta, sesion)
        anotar_en_bitacora(carpeta, registro)
    except (Exception, SystemExit) as error:
        _anotar_falla(evento, error, raiz)


def decidir(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, bitacora=False):
    global _LIMITE
    try:
        if not isinstance(evento, Herramienta) or not convencion.es_writer(evento.agente):
            return Permitir()
        if evento.fase != "pre" or evento.tipo not in ("edicion", "shell"):
            return Permitir()
        _LIMITE = time.monotonic() + plazo
        if raiz is None:
            raiz = raiz_de_instancia(os.environ, evento.cwd or os.getcwd())
        if raiz is None:
            return Permitir()
        estado = config_loader.estado(raiz)
        if estado.tipo != "ok" or config_loader.hook_apagado(estado.raiz, "writer_guard"):
            return Permitir()
        rutas.son_propias(evento.cwd, *config_loader.carpetas_de(estado.config))
        sin_capa = evento.agente == "writer-%s" % convencion.CAPA_SIN_CAPA
        if evento.tipo == "edicion":
            ajena = _edicion_de_una_capa(evento, estado.config) if sin_capa else None
            if ajena is not None:
                return ajena
            if bitacora and evento.rutas:
                anotar(evento, estado.config["raiz"])
            return por_ruta(evento, lambda una: _foto(una, estado.config["raiz"]))
        comando = evento.comando
        if not comando or not comando.strip():
            return Permitir()
        cwd = evento.cwd
        decision = None
        try:
            if sin_capa:
                decision = _comando_de_una_capa(comando, cwd if isinstance(cwd, str) else None, estado.config, evento.dialecto)
            if decision is not None:
                return decision
            motivo = analizar(comando, cwd if isinstance(cwd, str) else None, Zonas(estado.config), evento.dialecto)
            decision = Bloquear(_mensaje(motivo, comando)) if motivo else Permitir()
        finally:
            if bitacora and not isinstance(decision, Bloquear):
                anotar(evento, estado.config["raiz"])
        return decision
    finally:
        _LIMITE = None


def correr(evento, raiz=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    try:
        bitacora = hosts.necesita_bitacora(host)
        return hosts.atender(host, evento, lambda leido: decidir(leido, raiz, plazo, bitacora), pre_por_defecto=True)
    except (Exception, SystemExit) as error:
        fallas.anotar("writer_guard", evento, error, raiz)
        return SILENCIO


def main():
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(ENTRADA if ENTRADA is not None else crudo, plazo=plazo, host=host), hook="writer_guard")


if __name__ == "__main__":
    sys.exit(main())
