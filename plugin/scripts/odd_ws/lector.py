import itertools
import os
import re

from odd_ws import rutas

MAX_NIVEL = 20
MAX_ANIDADOS = 40
MAX_CARPETAS = 64
MAX_GENERADO = 20000
CONTADOR = itertools.count(1)
FIN = " \t\r\n;|&()<>"
LLANO = re.compile(r"[^\s;|&()<>{}\]'\"`$\\@‘-„]+")
SIMPLES_PS, DOBLES_PS = "'‘’‚‛", '"“”„'
ESCAPES_PS = {"0": "\0", "a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}
ESCAPES_ANSI_C = dict(ESCAPES_PS, **{"e": "\x1b", "E": "\x1b", "\\": "\\", "'": "'", '"': '"', "?": "?"})
ESCAPES_ILEGIBLES = "01234567xuUc"
SE_ESCAPAN, SE_ESCAPAN_EN_DOBLES = " \t\"'\\$`;|&()<>#", '"\\$`'
HERE_STRING = re.compile(r"@(['\"])[ \t]*\r?\n(?:(.*?)\r?\n)?\1@", re.S)
HEREDOC = re.compile(r"<<(-?)[ \t]*((?:[^\s;&|()<>'\"\\]|\\.|'[^']*'|\"[^\"]*\")+)")
DELIMITADOR = re.compile(r"'([^']*)'|\"([^\"]*)\"|\\(.)")
ARITMETICA = re.compile(r"\$?\(\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)\)")
PARECE_CODIGO = re.compile(r"[^()]*[A-Za-z_]\w*[ \t]+(?:[A-Za-z_./]|-\w)")
SUSTITUCION = re.compile(r"\$\((?:[^()]|\([^()]*\))*\)")
GRAVES = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S)
GRAVES_DE_BASH = re.compile(r"`([A-Za-z][^`\n]*[^`\s])`(?!\S)")
ESTORBA = re.compile(r":[-=+?]|<<+|[^\w\s./\\;|&=+<>:~*,-]")
ASIGNACION = re.compile(r"(?:\$env:)?(\w+)\+?=(.*)", re.S)
ASIGNACION_PS = re.compile(r"(\$[\w:{}.]+)([-+*/%]|\?\?)?=(.*)", re.S)
PS_CON_VALOR = re.compile(r"(?i)^-(filter|include|exclude|credential|stream|erroraction|ea|warningaction|wa|informationaction|infa|"
                          r"errorvariable|ev|warningvariable|wv|outvariable|ov|outbuffer|ob|pipelinevariable|pv|progressaction|"
                          r"proga)$")
IGUAL_PS = re.compile(r"([-+*/%]|\?\?)?=")
CORRE_EN_EL_REBASE = re.compile(r"--exe?c?(?:=(.*))?|-[ifkmnqrv]*x(.*)", re.S)
EN_UNA_TABLA = re.compile(r"@[({][^(){}]*[)}]")
MAX_VALOR, MAX_VALORES = 4096, 300
NOMBRE = re.compile(r"[A-Za-z_]\w*")
DE_UN_BUCLE, LLENAN = ("for", "select"), ("read", "unset", "mapfile", "readarray", "getopts")
VARIABLE = re.compile(r"\$\{?(\w+)\}?")
NOMBRES = re.compile(r"[\w.-]+")
DA_VALOR = r"(?<![\w$-])(?<!\$\{)NOMBRE(?!\w)|\$\{?NOMBRE\s*:?[-+*/]?="
ASIGNADO = re.compile(r"(\w+)[ \t]*\+?=[ \t]*([^;\n]+)")
USA_VARIABLE = re.compile(r"\$\{?(\w+)")
USA_VARIABLE_O_TABLA = re.compile(r"(?:\$\{?|(?<![\w@])@)(\w+)")
ABRIDORES = re.compile(r"(?i)^(?:(?:foreach|where)(?:-object)?\{|[^\w\\/.-]+)(?=[^\W\d]|[\\/.])")
CIERRAN = "})]\"'`;,"
GIT_AL_FINAL = re.compile(r"(?i)(?:^|[^\w.-])git(?:\.exe)?$")
GIT_CALCULADO = re.compile(r"(?i)(?:\$?\(|`)[^;|&]*\bgit(?:\.exe)?\s*[)`](?:\.\w+)*")
CALCULADA = re.compile(r"[$`{}()]|^@\w")
SPLAT = re.compile(r"@[A-Za-z_]\w*")
CON_SPLAT = ("git", "remove-item", "ri", "rm", "rmdir", "rd", "del", "erase")
OTRA_LECTURA = re.compile(r"[\"'`$();|&<>\n]")
MIEMBRO = re.compile(r"\$\w+(?:\.\w+)+")
MIEMBROS = re.compile(r"(?:\.\w+)*")
DE_ECHO = re.compile(r"(?i)(?:\$\(|`)\s*(?:echo|printf|write-output)\s([^;|&()`]*)[)`]")
FUNCION = re.compile(r"(?i)(?:function|filter)\s+([\w:-]+)|(?<![\w:$-])([\w:-]+)\s*\(\s*\)\s*[{(]|\$(\w+)\s*=\s*\{")
SUFIJO = re.compile(r"(?i)\.(exe|cmd|bat|ps1)$")
BLOQUES = frozenset("% ? foreach-object where-object where invoke-command icm start-job sajb measure-command".split())
SUELTOS = frozenset("if then else elif do while until try catch finally ! time nohup command exec builtin start call winpty busybox watch "
                    "parallel coproc function foreach .".split())
CON_VALOR = {
    "env": ("uC", ("--unset", "--chdir")), "timeout": ("ks", ("--kill-after", "--signal")), "nice": ("n", ("--adjustment",)),
    "sudo": ("aCcDgpRrTtUu", ("--auth-type", "--close-from", "--login-class", "--chdir", "--group", "--prompt", "--chroot", "--role",
                              "--type", "--command-timeout", "--other-user", "--user")),
    "doas": ("uC", ()), "wsl": ("du", ("--distribution", "--user", "--cd")), "stdbuf": ("ioe", ("--input", "--output", "--error")),
    "ionice": ("cnp", ()),
    "xargs": ("ILnPsEda", ("--max-args", "--max-procs", "--max-lines", "--delimiter", "--replace", "--arg-file", "--max-chars", "--eof")),
}
SHELLS_DE_C = ("bash", "sh", "zsh", "dash", "ksh")
MISMO_SHELL = ("eval", "iex", "invoke-expression")
LANZADORES_PS = ("start-process", "saps")
SHELLS_PS = ("powershell", "pwsh", "cmd", "iex", "invoke-expression") + LANZADORES_PS
SHELLS = frozenset(SHELLS_DE_C + SHELLS_PS + ("eval", "wsl"))
ENVUELVEN = frozenset("sudo doas xargs command builtin exec eval env nohup nice time timeout stdbuf ionice watch winpty busybox powershell "
                      "pwsh cmd if then else elif do while until foreach foreach-object invoke-command start-job -exec -execdir -ok "
                      "-okdir".split())
ABREN = SUELTOS | BLOQUES | {"for", "switch"}
RELEEN = SHELLS | {"fish", "xargs", "parallel", "source", "."}
GUION = re.compile(r"(?i)\.(?:sh|bash|zsh|ksh|ps1|bat|cmd)$")
CMDLETS_QUE_ESCRIBEN = ("set-content", "add-content", "out-file", "tee-object", "new-item", "sc", "ac", "ni")
ESCRIBEN_ARCHIVO = ("tee", "dd", "sponge", "install", "cp") + CMDLETS_QUE_ESCRIBEN
NO_CORREN = frozenset("git chmod chown ls cat head tail wc rm cp mv ln less stat file test [ sed awk diff grep rg echo printf cd mkdir touch "
                      "tee dd sponge install shellcheck".split()) | {"", *CMDLETS_QUE_ESCRIBEN}
SOLO_LEEN = re.compile(r"(?i)(?:python|py|node|deno|bun|ruby|php|perl|psql|mysql|sqlite3|sqlcmd|jq|yq|curl|gh|git|sort|uniq|tr|cut|column|nl|tac|rev|"
                       r"fold|paste|comm|join|gawk|patch|iconv|gzip|base64|md5sum|sha\d+sum|xxd|od|openssl|xclip|clip|pbcopy|less|more|read|mapfile|readarray|"
                       r"cmp|exit|done|(?!invoke)[a-z]+-[a-z]+)[\d.]*|.+\.(?:py|js|mjs|cjs|ts|rb|php|pl)")
DAN_VALOR = ("", "for", "foreach", "select", "set", "alias", "declare", "local", "export", "readonly", "typeset")
ESCRIBEN_TEXTO = ("echo", "printf", "write-output")
MUESTRAN = ESCRIBEN_TEXTO + ("write-host", "grep", "egrep", "fgrep", "rg", "ag", "which", "type", "man", "help")
CON_CODIGO = re.compile(r"-[A-Za-z]*c")
CODIGO_PEGADO = re.compile(r"(?is)(?://?[ck]|-c[a-z]*)\s.*")
OPCION_COMMAND = re.compile(r"(?i)-c(o(m(m(a(nd?)?)?)?)?)?")
OPCION_SIN_CODIGO = re.compile(r"(?i)-(f|fi|fil|file|e|ec|en|enc\w*)")
DE_CMD = re.compile(r"(?i)#|\bdo\b")
OPCION_DE_CMD = re.compile(r"(?i)//?([a-z])")
OPCION_CON_VALOR = re.compile(r"(?i)-(executionpolicy|ex|ep|windowstyle|w|version|v|psconsolefile|inputformat|inp|if|outputformat|of|o|"
                              r"configurationname|config|workingdirectory|wd|settingsfile|custompipename|verb|redirectstandard\w+|"
                              r"credential|environment|d|u|-distribution|-user|-cd)")
ALIAS_DE_GIT = re.compile(r"(?is)alias\.([^=\s]+)(?:=(.*))?")
GLOBALES_DE_GIT = ("-c", "-C", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--attr-source")
CAMBIAN_CARPETA = ("cd", "chdir", "pushd", "set-location", "sl", "push-location", "popd", "pop-location")
RUTA_DEL_CD = re.compile(r"(?i)-(?:path|literalpath|lp)(?::(.+))?")
CARPETA_DE_ENV = re.compile(r"(?s)(?:^|\0)env\0(?:.*\0)?(?:-C\0?|--chdir[=\0])([^\0]+)")
FISICO = re.compile(r"[-+][A-Za-z]*P[A-Za-z]*")
FIND_EXEC, FIN_DE_EXEC = ("-exec", "-execdir", "-ok", "-okdir"), (";", "+", "\\")


class Palabra(str):
    citada = opaca = calcula = False
    real, cola, valor = None, "", ()


def palabra(texto, citada=False, opaca=False, real=None, cola=""):
    p = Palabra(texto)
    p.citada, p.opaca, p.calcula, p.real, p.cola = citada, opaca, opaca, real, cola
    return p


class Orden:
    def __init__(self, ambito=(), tubo=False, tuberia=None):
        self.ambito, self.tubo, self.tuberias = ambito, tubo, {tuberia or next(CONTADOR)}
        self.palabras, self.salidas, self.entradas, self.cuerpos, self.dudosa, self.envuelta = [], [], [], [], False, False
        self.previas, self.programa, self.nombre, self.args = [], "", "", []
        self.powershell, self.nivel, self.bloques, self.texto, self.lote, self.indirecta = False, 0, 0, "", None, False
        self.invocada = self.incierta = self.de_un_valor = False
        self.tras = ""
        self.carpetas, self.visitadas, self.valores = (None,), [], {}

    @property
    def carpeta(self):
        return self.carpetas[0]

    @property
    def leidos(self):
        return [q for p in self.args for q in p.valor or (p,)]

    def hija(self, palabras, lote):
        otra = Orden(self.ambito, self.tubo)
        for campo in ("dudosa", "envuelta", "powershell", "nivel", "bloques", "texto", "indirecta", "carpetas", "visitadas", "valores"):
            setattr(otra, campo, getattr(self, campo))
        otra.palabras, otra.lote = palabras, lote
        return desenvolver(otra)

    def tras_un_envoltorio(self):
        return self.envuelta or any(nombre_de(p) in ENVUELVEN for p in self.palabras) or bool(self.lote and self.lote.tras_un_envoltorio())

    def es_expresion(self):
        primera = self.palabras[len(self.previas):][:1]
        return (self.powershell and not self.invocada and self.previas[-1:] != ["."] and not re.match(r"\w", "".join(self.args[:1]))
                and all(p.citada or p[:1] in "$([@" for p in primera))

    def trae_texto(self):
        return (self.incierta or self.nombre in DAN_VALOR
                or any(p.calcula and not p.valor or self.nombre not in NO_CORREN and " " in p or nombre_de(p) in RELEEN for p in self.palabras))

    def anidadas(self, programas):
        yield self
        buscados, citadas = () if self.nombre in MUESTRAN and not self.dudosa else programas, self.tras_un_envoltorio()
        programa = len(self.previas)
        subcomando = programa + 1 + subcomando_de_git(self.args) if self.nombre == "git" else None
        for k, p in enumerate(self.palabras):
            nombre = nombre_de(p if citadas or not p.citada else p.cola) if k and k != programa else ""
            if nombre in buscados and (k != subcomando or nombre != "rm"):
                hija = self.hija(self.palabras[k:], self)
                hija.envuelta = hija.envuelta or self.palabras[k - 1] in ("!", "=", "{")
                yield from hija.anidadas(programas)
                break


class _Lectura:
    def __init__(self, texto, powershell, ordenes, vigente):
        self.t, self.i, self.n, self.ps, self.ordenes, self.vigente = texto, 0, len(texto), powershell, ordenes, vigente
        self.escape = "`" if powershell else "\\"
        self.pendientes, self.ilegible, self.dudosa, self.envuelta, self.bloques, self.calculos = [], False, False, False, 0, 0

    def aparte(self, texto, ambito, codigo, bash=False):
        otra = _Lectura(texto, self.ps and not bash, self.ordenes, self.vigente)
        if codigo:
            otra.lista("", ambito)
        else:
            otra.expandible("", ambito)
        self.ilegible = self.ilegible or otra.ilegible

    def cerrar(self, orden, tubo=False):
        orden.dudosa, orden.envuelta, orden.bloques, self.dudosa = self.dudosa, self.envuelta, self.bloques, False
        if orden.palabras or orden.salidas or orden.cuerpos:
            self.ordenes.append(orden)
        return Orden(orden.ambito, tubo, min(orden.tuberias) if tubo else None)

    def lista(self, cierre, ambito, previa=None):
        t, inicio = self.t, len(self.ordenes)
        orden = Orden(ambito, True, min(previa.tuberias)) if previa is not None and previa.tubo else Orden(ambito)
        while self.i < self.n:
            self.vigente()
            c, sig = t[self.i], t[self.i + 1:self.i + 2]
            if c == cierre and not (c == ")" and self.en_un_case(inicio, orden)):
                self.i += 1
                break
            if c != "\n" and c.isspace():
                self.i += 1
            elif c == "\n":
                if orden.palabras or orden.salidas or orden.cuerpos or not (orden.tubo or orden.tras):
                    orden = self.cerrar(orden)
                self.i += 1
                self.cuerpos()
            elif c == "#" or (self.ps and c + sig == "<#" and t.find("#>", self.i) > 0 and not t[max(self.i - 1, 0):self.i].strip(" \t\r\n;|&(){}")):
                fin = t.find("\n" if c == "#" else "#>", self.i)
                self.i = self.n if fin < 0 else fin + 2 * (c == "<")
            elif c == "|" and sig != "|":
                self.juntar(orden, inicio)
                orden = self.cerrar(orden, True)
                self.i += 2 if sig == "&" else 1
            elif c in ";|" or (c == "&" and sig != ">"):
                tras = c + sig if c + sig == "||" or c + sig == "&&" and orden.palabras else ""
                orden = self.cerrar(orden) if orden.palabras or not self.ps else orden
                orden.invocada, orden.tras = self.ps and c == "&", tras
                self.i += 2 if sig == c else 1
            elif c in "<>&":
                self.juntar(orden, inicio)
                self.redireccion(orden)
            elif c == "(" and (sig == ")" or len(ambito) > MAX_ANIDADOS):
                orden = self.cerrar(orden)
                self.i += 1 + (sig == ")")
            elif c == "(" and not self.ps and orden.palabras[:1] == ["case"] and orden.palabras[-1] == "in":
                orden = self.cerrar(orden)
            elif c == "(" and not (orden.palabras or self.ps or ARITMETICA.match(t, self.i)):
                self.i += 1
                self.lista(")", ambito + (next(CONTADOR),), orden)
            elif c == "(":
                orden.palabras.append(self.sustitucion(ambito))
                self.i = MIEMBROS.match(t, self.i).end()
                orden = self.cerrar(orden) if orden.palabras[0].lower() == "param" else orden
            elif c == "{" and self.ps:
                orden.palabras.append(self.bloque(orden))
            elif c == ")" or (c in "{}" and (self.ps or (not sig.strip() or sig in ";|&)") and self.al_frente(orden, c == "{"))):
                orden = self.cerrar(orden) if orden.palabras or c != "{" else orden
                self.i += 1
            else:
                p = self.palabra(ambito, cierre)
                orden.palabras += [p] if p is not None else []
        else:
            self.ilegible = self.ilegible or bool(cierre)
        self.cerrar(orden)

    def juntar(self, orden, inicio):
        if not orden.palabras or orden.palabras[0] in ("done", "fi", "esac"):
            for previa in self.ordenes[inicio:]:
                previa.tuberias |= orden.tuberias

    def en_un_case(self, inicio, orden):
        primeras = [o.palabras[0] for o in self.ordenes[inicio:] + [orden] if o.palabras]
        return primeras.count("case") > primeras.count("esac")

    def al_frente(self, orden, abre):
        if orden.palabras[:1] in (["function"], ["coproc"]) or (abre and len(orden.palabras) == 1):
            return True
        return all(p.opaca or p[:1] == "-" or nombre_de(p) in ABREN for p in orden.palabras)

    def bloque(self, orden):
        inicio, otro_proceso = self.i, bool(orden.palabras) and nombre_de(orden.palabras[0]) in ("start-job", "sajb")
        self.i += 1
        if self.bloques > MAX_ANIDADOS:
            return palabra("{", opaca=True)
        self.bloques += 1
        previa, self.envuelta = self.envuelta, self.envuelta or orden.tras_un_envoltorio()
        self.lista("}", orden.ambito + ((next(CONTADOR),) if otro_proceso else ()), Orden(tubo=orden.tubo))
        self.envuelta, self.bloques = previa, self.bloques - 1
        p = palabra(self.t[inicio:self.i], opaca=True)
        p.calcula = False
        return p

    def redireccion(self, orden):
        t, i = self.t, self.i
        heredoc = HEREDOC.match(t, i) if not t.startswith("<<<", i) else None
        if heredoc:
            crudo = heredoc.group(2)
            delimitador = DELIMITADOR.sub(lambda m: next(g for g in m.groups() if g is not None), crudo)
            self.pendientes.append((delimitador, any(c in crudo for c in "'\"\\"), heredoc.group(1) == "-", orden))
            self.i = heredoc.end()
        elif t[i] in "<>" and t[i + 1:i + 2] == "(":
            self.i += 1
            orden.palabras.append(self.sustitucion(orden.ambito))
        else:
            entra = t[i] == "<"
            self.i += 3 if t.startswith("<<<", i) else 1 + (t[i] == "&")
            while self.i < self.n and t[self.i] in ">|" and not entra:
                self.i += 1
            duplica = t[self.i:self.i + 1] == "&"
            self.i += duplica
            while self.i < self.n and t[self.i] in " \t":
                self.i += 1
            if t.startswith((">(", "<("), self.i):
                return
            destino = self.palabra(orden.ambito) if self.i < self.n and t[self.i] not in FIN else None
            if t.startswith("<<<", i):
                orden.cuerpos.append(destino or "")
            elif destino and (entra or not (duplica and (destino.isdigit() or destino == "-"))):
                (orden.entradas if entra else orden.salidas).append(destino)

    def cuerpos(self):
        pendientes, self.pendientes = self.pendientes, []
        for delimitador, literal, tabs, orden in pendientes:
            self.vigente()
            letras = ("" if literal else r"(?:\\\r?\n)?").join(map(re.escape, delimitador))
            fin = re.compile(r"^%s%s\r?(?:\n|\Z)" % ("\t*" if tabs else "", letras), re.M).search(self.t, self.i)
            cuerpo = self.t[self.i:fin.start() if fin else self.n]
            self.i = fin.end() if fin else self.n
            orden.cuerpos.append(cuerpo)
            if not literal:
                self.aparte(cuerpo, orden.ambito, False, True)
            if fin is None:
                self.aparte(cuerpo, orden.ambito, True, True)

    def sustitucion(self, ambito):
        t, inicio = self.t, self.i
        self.calculos += 1
        if len(ambito) > MAX_ANIDADOS:
            self.i += 1
        elif t[inicio] == "`":
            m = GRAVES.match(t, inicio)
            self.ilegible, self.i = self.ilegible or m is None, m.end() if m else self.n
            self.aparte(re.sub(r"\\([`$\\])", r"\1", m.group(1) if m else t[inicio + 1:]), ambito + (next(CONTADOR),), True)
        elif not self.ps and ARITMETICA.match(t, inicio):
            m = ARITMETICA.match(t, inicio)
            self.i = m.end()
            self.aparte(m.group(1), ambito, PARECE_CODIGO.match(m.group(1)) is not None)
        else:
            self.i = t.index("(", inicio) + 1
            self.lista(")", ambito + (next(CONTADOR),))
        return palabra(t[inicio:self.i], opaca=True)

    def escapado(self, sig, entre_dobles):
        if sig in "\r\n":
            self.i += 3 if self.t.startswith("\r\n", self.i + 1) else 2
            return ""
        self.i += 2
        if self.ps:
            self.dudosa = self.dudosa or (sig == "u" and self.t.startswith("{", self.i))
            return ESCAPES_PS.get(sig, sig)
        return sig if sig in (SE_ESCAPAN_EN_DOBLES if entre_dobles else SE_ESCAPAN) else "\\" + sig

    def expandible(self, cierre, ambito):
        t, trozos = self.t, []
        while self.i < self.n:
            self.vigente()
            c, sig, llano = t[self.i], t[self.i + 1:self.i + 2], LLANO.match(t, self.i)
            if llano:
                trozos.append(llano.group())
                self.i = llano.end()
            elif cierre and (t.startswith(cierre, self.i) or (self.ps and cierre == '"' and c in DOBLES_PS)):
                self.i += len(cierre)
                if not (self.ps and cierre == '"' and sig and sig in DOBLES_PS):
                    return "".join(trozos)
                trozos.append(sig)
                self.i += 1
            elif c == self.escape and sig:
                trozos.append(self.escapado(sig, True))
            elif (c == "$" and sig == "(") or (c == "`" and not self.ps):
                trozos.append(self.sustitucion(ambito))
            else:
                self.calculos += c == "$" and sig.strip() not in ("", "'", '"')
                trozos.append(c)
                self.i += 1
        self.ilegible = self.ilegible or bool(cierre)
        return "".join(trozos)

    def simples(self, ansi):
        t, trozos, self.i = self.t, [], self.i + 1 + ansi
        while self.i < self.n:
            c, sig = t[self.i], t[self.i + 1:self.i + 2]
            self.i += 1
            if ansi and c == "\\" and sig:
                self.dudosa = self.dudosa or sig in ESCAPES_ILEGIBLES
                trozos.append(ESCAPES_ANSI_C.get(sig, c + sig))
                self.i += 1
            elif c == "'" or (self.ps and c in SIMPLES_PS):
                if not (self.ps and sig and sig in SIMPLES_PS):
                    return "".join(trozos)
                trozos.append(sig)
                self.i += 1
            else:
                trozos.append(c)
        self.ilegible = True
        return "".join(trozos)

    def palabra(self, ambito, cierre=""):
        t, trozos, barras, citada, opaca, tras_citar, calculos = self.t, [], set(), False, False, 0, self.calculos
        simples, dobles = (SIMPLES_PS, DOBLES_PS) if self.ps else ("'", '"')
        while self.i < self.n:
            c, sig = t[self.i], t[self.i + 1:self.i + 2]
            llano = LLANO.match(t, self.i)
            here_string = HERE_STRING.match(t, self.i) if c == "@" and not trozos else None
            if llano:
                trozos.append(llano.group())
                self.i = llano.end()
            elif c in FIN or c.isspace() or c == cierre or (self.ps and c in "{}"):
                break
            elif here_string:
                citada, self.i = True, here_string.end()
                trozos.append(here_string.group(2) or "")
                if here_string.group(1) == '"':
                    self.aparte(trozos[0], ambito, False)
            elif c == self.escape and sig:
                de_bash = GRAVES_DE_BASH.match(t, self.i) if self.ps and not trozos else None
                if de_bash:
                    self.aparte(de_bash.group(1), ambito + (next(CONTADOR),), True, True)
                trozos.append(("\\" if c + sig == "\\\\" and not trozos else "") + self.escapado(sig, False))
                barras |= {len(trozos) - 1} if len(trozos[-1]) > 1 else set()
            elif c in simples or (c == "$" and sig == "'" and not self.ps):
                citada = True
                trozos.append(self.simples(c == "$"))
                tras_citar = len(trozos)
            elif c in dobles or (c == "$" and sig == '"' and not self.ps):
                citada = True
                self.i += 1 + (c == "$")
                trozos.append(self.expandible('"', ambito))
                tras_citar = len(trozos)
            elif (c == "$" and sig == "(") or (c == "`" and not self.ps):
                opaca = True
                trozos.append(self.sustitucion(ambito))
            elif self.ps and c + sig == "@{":
                self.i += 1
                trozos.append(c + self.bloque(Orden(ambito)))
            elif c + sig in ("${", "$["):
                inicio, self.i, self.calculos = self.i, self.i + 2, self.calculos + 1
                self.expandible("]" if sig == "[" else "}", ambito)
                trozos.append(t[inicio:self.i])
            else:
                self.calculos += c == "$" and bool(sig.strip())
                trozos.append("$$" if c + sig == "$$" else c)
                self.i += len(trozos[-1])
        texto = "".join(trozos)
        descriptor = not citada and (texto.isdigit() or texto == "*") and self.i < self.n and t[self.i] in "<>"
        if descriptor or not (texto or citada):
            return None
        real = "".join(x[1:] if k in barras else x for k, x in enumerate(trozos)) if barras else None
        p = palabra(texto, citada, opaca, real, "".join(trozos[tras_citar:]))
        p.calcula = self.calculos > calculos or self.ps and not citada and SPLAT.fullmatch(texto) is not None
        return p


def con_sus_valores(valores, variable):
    def valor(nombre):
        if nombre == "_":
            return None
        suyo = valores.get(nombre)
        if suyo is None:
            return variable(nombre)
        return None if getattr(suyo, "calcula", False) or OTRA_LECTURA.search(suyo) else str(suyo)
    return valor


def programa_de(p):
    if GIT_CALCULADO.fullmatch(p) or (p[:1] != "-" and GIT_AL_FINAL.search(p)):
        return "git"
    if getattr(p, "opaca", False) and p[0] in "({":
        return ""
    return SUFIJO.sub("", re.split(r"[\\/]", p if p in ABREN else ABRIDORES.sub("", p))[-1])


def nombre_de(p):
    return programa_de(p).lower()


def _nombra_un_shell(p):
    return p.citada and not SHELLS.isdisjoint(p.split())


def _sin_resolver(palabras):
    def calculada(p):
        return p.calcula and CALCULADA.search(re.split(r"[\\/]", p)[-1]) and not MIEMBRO.fullmatch(p) and nombre_de(p) != "git"

    return any(any(q.calcula for q in p.valor) if p.valor else calculada(p) for p in palabras)


def _tras_las_opciones(palabras, i, cortas, largas):
    while i < len(palabras) and palabras[i].startswith("-"):
        p = palabras[i]
        i += 1
        letra = None if p.startswith("--") else next((k for k, c in enumerate(p[1:], 1) if c in cortas), None)
        i += p in largas or letra == len(p) - 1
    return i


def desenvolver(orden):
    i, palabras = 0, orden.palabras
    while i < len(palabras):
        p = palabras[i]
        nombre = nombre_de(p)
        asigna = ASIGNACION_PS.fullmatch(p) if not p.citada else None
        if asigna and asigna.group(3):
            palabras[i] = palabra(asigna.group(3))
            palabras[i].calcula = True
        elif asigna or (p[:1] == "$" or orden.bloques) and not p.citada and IGUAL_PS.fullmatch("".join(palabras[i + 1:i + 2])):
            i += 1 if asigna else 2
        elif ASIGNACION.fullmatch(p):
            i += 1
        elif nombre in CON_VALOR:
            i = _tras_las_opciones(palabras, i + 1, *CON_VALOR[nombre]) + (nombre == "timeout")
        elif nombre in SUELTOS and not (nombre == "command" and palabras[i + 1:i + 2] in (["-v"], ["-V"])):
            i = _tras_las_opciones(palabras, i + 1, "", ())
            while i < len(palabras) and (palabras[i].isdigit() or palabras[i].opaca and palabras[i][0] == "("):
                i += 1
        else:
            break
    orden.previas = palabras[:i]
    orden.programa, orden.args = (programa_de(palabras[i]), palabras[i + 1:]) if i < len(palabras) else ("", [])
    orden.nombre = orden.programa.lower()
    ultima = orden.args[-1] if orden.args else ""
    if ultima.rstrip(CIERRAN) and ultima[-1] in CIERRAN and not (ultima.citada or ultima.opaca or any(c in ultima for c in "({[")):
        orden.args[-1] = palabra(ultima.rstrip(CIERRAN))
    return orden


def _codigos_del_shell(nombre, resto, powershell):
    i, corre = 0, nombre in MISMO_SHELL + LANZADORES_PS + ("wsl", "powershell")
    while i < len(resto):
        p = resto[i]
        de_cmd = OPCION_DE_CMD.fullmatch(p) if nombre == "cmd" else None
        if de_cmd:
            corre = corre or de_cmd.group(1).lower() in "ck"
        elif p.citada or p[:1] not in "-+" or len(p) < 2:
            break
        elif nombre in SHELLS_DE_C:
            corre = corre or (p[0] == "-" and p[1] != "-" and "c" in p)
            i += p[-1] in "oO" and p[:2] != "--"
        elif nombre in ("powershell", "pwsh") and OPCION_SIN_CODIGO.fullmatch(p):
            return []
        else:
            corre = corre or OPCION_COMMAND.fullmatch(p) is not None
            i += OPCION_CON_VALOR.fullmatch(p) is not None
        i += 1
    if not corre or i >= len(resto):
        return []
    if nombre in LANZADORES_PS:
        previas = [""] + resto
        valores = [p for p, previa in zip(resto, previas) if (p.citada or p[:1] != "-") and not OPCION_CON_VALOR.fullmatch(previa)]
        return [" ".join(valores).replace(",", " ")] + [re.sub(r"^-\w+,", "", valor) for valor in valores[1:] if ";" in valor]
    if nombre == "wsl" and " " not in resto[i]:
        return []
    if nombre == "wsl" or nombre in SHELLS_DE_C and (resto[i].citada or " " in resto[i]):
        return [resto[i]]
    return [" ".join(resto[i:])] + ([_citadas(resto[i:], powershell)] if len(resto) > i + 1 and any(" " in p for p in resto[i:]) else [])


def _citadas(palabras, powershell):
    return " ".join("'%s'" % p.replace("'", "''" if powershell else "'\\''") if " " in p else p for p in palabras)


def subcomando_de_git(args):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GLOBALES_DE_GIT else 1
    return i


def _alias_de_git(orden, guardados):
    args, i = orden.args, subcomando_de_git(orden.args)
    entorno = dict(p.split("=", 1) for p in orden.previas if p.startswith("GIT_CONFIG_") and "=" in p)
    definidos = ["%s=%s" % (clave, entorno.get(n.replace("KEY", "VALUE"), "")) for n, clave in entorno.items() if "_KEY_" in n]
    definidos += [valor for opcion, valor in zip(args[:i], args[1:i]) if opcion == "-c"]
    alias = {**guardados, **{m.group(1).lower(): m.group(2) or "" for m in map(ALIAS_DE_GIT.fullmatch, definidos) if m}}
    sub, resto, usados = args[i].lower() if i < len(args) else "", args[i + 1:], set()
    while sub in alias and sub not in usados:
        usados.add(sub)
        valor = alias[sub].split(None, 1) or [""]
        siguiente = valor[0].lower()
        if siguiente not in alias:
            break
        sub, resto = siguiente, valor[1:] + resto
    if sub == "config":
        nuevos = {m.group(1).lower(): valor for m, valor in zip(map(ALIAS_DE_GIT.fullmatch, args), args[1:]) if m}
        guardados.update(nuevos)
        definiciones = [(nombre, valor, (), False) for nombre, valor in nuevos.items()]
    else:
        definiciones = [(nombre, valor, resto if nombre == sub else (), nombre not in usados) for nombre, valor in alias.items()
                        if nombre in usados or nombre not in guardados]
    for nombre, valor, resto_, indirecta in definiciones:
        yield nombre, " ".join([valor[1:] if valor.startswith("!") else "git " + valor, *resto_]), indirecta


def _se_llenan_solas(orden):
    if orden.nombre in DE_UN_BUCLE:
        return orden.args[:1]
    if orden.nombre in LLENAN:
        return [p for p in orden.args if NOMBRE.fullmatch(p)]
    return [orden.palabras[0].strip("${}")] if orden.powershell and orden.palabras[1:2] == ["in"] and VARIABLE.fullmatch(orden.palabras[0]) else []


def _lo_que_guarda(orden):
    primera = "".join(orden.palabras[:1])
    junto = ASIGNACION_PS.fullmatch(primera)
    variable, opera, valor = junto.groups() if junto else (primera, None, None)
    aparte = None if junto else IGUAL_PS.fullmatch("".join(orden.palabras[1:2]))
    nombre = VARIABLE.fullmatch(variable)
    if nombre is None or not junto and aparte is None:
        return None
    resto = orden.palabras[:1] if valor else orden.palabras[1 if junto else 2:]
    texto = None
    if not (opera or aparte and aparte.group(1) or not resto or valor and orden.palabras[1:] or any(p.opaca for p in resto)):
        if resto[0].lower() == "join-path" and len(resto) == 3 and not any(p[:1] == "-" for p in resto):
            texto = "%s/%s" % tuple(resto[1:])
        elif all(p.citada for p in resto):
            texto = valor or " ".join(resto)
    return nombre.group(1), texto


def _de_otro_git(orden):
    args, i = orden.args, subcomando_de_git(orden.args)
    sub, resto = args[i:i + 1], args[i + 1:]
    if sub == ["submodule"] and "foreach" in resto:
        yield " ".join(itertools.dropwhile(lambda p: p[:1] == "-", resto[resto.index("foreach") + 1:]))
    elif sub == ["rebase"]:
        for opcion, siguiente in zip(resto, [*resto[1:], ""]):
            corre = CORRE_EN_EL_REBASE.fullmatch(opcion)
            if corre:
                yield corre.group(1) or corre.group(2) or siguiente


def _del_find(orden):
    k = 0
    while k < len(orden.args):
        if orden.args[k].lower() in FIND_EXEC:
            fin = next((j for j in range(k + 1, len(orden.args)) if orden.args[j] in FIN_DE_EXEC), len(orden.args))
            yield orden.hija(orden.args[k + 1:fin], orden)
            k = fin
        k += 1


def destino_del_cd(args):
    for k, p in enumerate(args):
        ruta = None if p.citada else RUTA_DEL_CD.fullmatch(p)
        if ruta:
            return ruta.group(1) or next(iter(args[k + 1:]), None)
        if p.citada or p == "-" or not (p.startswith("-") or p.lower() == "/d"):
            return p
    return None


class _Texto:
    def __init__(self, texto, eco):
        self.texto, self.eco, self.guion, self.en_un_archivo = texto, eco, False, False


class _Recorrido:
    def __init__(self, cwd, variable, vigente):
        self.carpetas, self.visitadas, self.pila, self.previas, self.fisico = {(): (cwd,)}, [cwd], [], (None,), False
        self.variable, self.vigente, self.valores, self.alias = variable, vigente, {}, {}
        self.sueltas, self.foto = set(), None
        self.generado, self.tope, self.incompleta = 0, 0, False
        self.funciones, self.textos, self.por_tubo, self.por_archivo = set(), {}, {}, {}

    def en(self, ambito):
        while ambito not in self.carpetas:
            ambito = ambito[:-1]
        return self.carpetas[ambito]

    def mover(self, orden):
        actuales = self.en(orden.ambito)
        if orden.nombre in ("popd", "pop-location"):
            nuevas = self.pila.pop() if self.pila else actuales
        else:
            if orden.nombre in ("pushd", "push-location"):
                self.pila.append(actuales)
            destino = destino_del_cd(orden.args) or "~"
            banderas = [p for p in orden.args if re.fullmatch(r"-[LPe@]+", p)]
            fisico = "P" in banderas[-1] if banderas and re.search("[LP]", banderas[-1]) else self.fisico
            nuevas = self.previas if destino == "-" else tuple(dict.fromkeys(
                self.resolver(lectura, actual, fisico) for lectura in (destino, getattr(destino, "real", None)) if lectura
                for actual in actuales))[:MAX_CARPETAS]
        self.previas, self.carpetas[orden.ambito] = actuales, nuevas
        self.visitadas.append(nuevas[0])

    def resolver(self, destino, actual, fisico):
        ruta = rutas.resolver(destino, actual, con_sus_valores(self.para_rutas(), self.variable), not fisico)
        return os.path.realpath(ruta) if ruta and fisico and rutas.PLATAFORMA != "win32" else ruta

    def valor(self, p, alias=False, entera=False):
        variable, de_echo = VARIABLE.fullmatch(p), DE_ECHO.fullmatch(p)
        valor = self.valores.get(p if alias else variable.group(1), "") if alias or variable else de_echo.group(1) if de_echo else ""
        palabras = [palabra(q) for q in ([valor] if valor and not alias and (p.citada or entera) or GIT_CALCULADO.fullmatch(valor) else valor.split())]
        for q in palabras:
            q.calcula = getattr(valor, "calcula", False) or OTRA_LECTURA.search(valor) is not None
        return palabras

    def para_rutas(self):
        if self.foto is None:
            pocas = len(self.valores) <= MAX_VALORES
            self.foto = {nombre: valor for nombre, valor in self.valores.items() if nombre not in self.sueltas} if pocas else {}
        return self.foto

    def asignar(self, orden, nombre, texto, calcula=False):
        entero = rutas.expandir(texto, self.en(orden.ambito)[0], con_sus_valores(self.para_rutas(), lambda _: None))[0] if "$" in texto else None
        valor = Palabra(entero if entero and len(entero) <= max(len(texto), MAX_VALOR) else texto)
        valor.calcula = calcula
        self.valores[nombre], self.foto = valor, None
        self.sueltas.discard(nombre)

    def anotar(self, orden):
        if orden.nombre in CAMBIAN_CARPETA and not any(nombre_de(p) in CON_VALOR for p in orden.previas):
            self.mover(orden)
        elif orden.nombre == "set":
            for p, siguiente in zip(orden.args, orden.args[1:] + [""]):
                if FISICO.fullmatch(p) or (p in ("-o", "+o") and siguiente == "physical"):
                    self.fisico = p[0] == "-"
        solas = _se_llenan_solas(orden)
        if solas:
            self.sueltas.update(solas)
            self.foto = None
        for asigna in filter(None, map(ASIGNACION.fullmatch, orden.previas if orden.nombre in ESCRIBEN_TEXTO else orden.palabras)):
            self.asignar(orden, asigna.group(1), asigna.group(2), asigna.string[asigna.start(2) - 2:asigna.start(2)] == "+=")
        nombre, texto = orden.powershell and _lo_que_guarda(orden) or (None, None)
        if texto is not None:
            self.asignar(orden, nombre, texto)
        elif nombre in self.valores:
            del self.valores[nombre]
            self.foto = None
        if orden.nombre in ("set-alias", "sal", "new-alias", "nal"):
            nombres = [p for p in orden.args if p[:1] != "-"]
            self.valores.update(zip(nombres[:1], nombres[1:2]))
            self.foto = None

    def del_tubo(self, orden):
        return {texto for t in orden.tuberias for texto in self.por_tubo.get(t, ()) if texto in self.textos}

    def guardar(self, orden, todas):
        literal = orden.powershell and len(orden.palabras) == 1 and orden.palabras[0].citada
        con_formato = orden.nombre == "printf" and "%" in "".join(orden.args[:1])
        eco = [" ".join(orden.args[con_formato:] or orden.palabras)] if literal or orden.nombre in ESCRIBEN_TEXTO else []
        if orden.nombre in CMDLETS_QUE_ESCRIBEN:
            eco = [p for p in orden.args if p.citada and " " in p]
        nuevos = [_Texto(t, False) for t in orden.cuerpos] + [_Texto(t, True) for t in eco]
        nombrados = [texto for nombre in set(NOMBRES.findall(todas)) for texto in self.por_archivo.get(nombre, ())]
        self.textos.update(dict.fromkeys(nuevos))
        for t in orden.tuberias:
            self.por_tubo.setdefault(t, []).extend(nuevos + nombrados)
        archivos = [a for a in orden.salidas + (orden.args if orden.nombre in ESCRIBEN_ARCHIVO else []) if a[:5] != "/dev/"]
        propios = self.del_tubo(orden) if archivos else ()
        for texto in nombrados if orden.nombre in ("chmod", "mv", "cp", "ln") else ():
            texto.guion = True
        for archivo in archivos:
            self.por_archivo.setdefault(re.split(r"[\\/=]", archivo)[-1], []).extend(propios)
            for texto in propios:
                texto.en_un_archivo, texto.guion = True, texto.guion or GUION.search(archivo) is not None

    def recibidos(self, orden, todas, por_la_entrada, leido):
        propio = "".join(orden.palabras[len(orden.previas):][:1])
        calculado = any(p.opaca for p in orden.palabras[len(orden.previas):][:1])
        k = next((k for k, p in enumerate(orden.palabras) if nombre_de(p) in RELEEN), None)
        if k is not None and orden.palabras[k + 1:k + 2] == ["-n"]:
            return []
        ajeno = orden.nombre not in NO_CORREN
        corre = k is not None or calculado or ajeno and re.search(r"[\\/]", propio) is not None
        lee = k is not None or calculado or any(p[:1] == "(" if p.opaca else ajeno and _nombra_un_shell(p) for p in orden.palabras)
        es_el_programa = self.por_archivo.get(re.split(r"[\\/]", propio)[-1], ())
        primera = "" if k is None or leido else next((p for p in orden.palabras[k + 1:] if p[:1] not in ("-", "+")), "")
        tomados, propios = [], self.del_tubo(orden) if lee or ajeno or por_la_entrada else ()
        for texto in self.textos if corre else propios:
            self.vigente()
            if texto in propios:
                toma = por_la_entrada or lee and (texto.en_un_archivo or not texto.eco) or texto.guion and ajeno or texto in es_el_programa
            else:
                toma = texto.guion or texto.texto in (primera if texto.eco else todas)
            tomados += [texto] if toma else []
        for texto in tomados:
            del self.textos[texto]
        return [texto.texto for texto in tomados]

    def lo_escribio(self, archivo):
        return any(re.split(r"[\\/]", p)[-1] in self.por_archivo for p in archivo)

    def sin_entender(self, orden, recibe, por_la_entrada, codigos):
        if orden.nombre == "git" and por_la_entrada and not codigos and subcomando_de_git(orden.args) >= len(orden.args):
            return True
        k = next((k for k, p in enumerate(orden.palabras) if nombre_de(p) in RELEEN), None)
        if orden.es_expresion() or orden.nombre in NO_CORREN - {""} or orden.nombre in self.funciones or SOLO_LEEN.fullmatch(orden.nombre):
            return False
        if k is None:
            de_afuera = isinstance(orden.incierta, str)
            return bool(recibe) or de_afuera and self.lo_escribio(orden.palabras + orden.entradas) or not codigos and self.lo_escribio(orden.palabras[len(orden.previas):][:1]) or any(" " in p and _nombra_un_shell(p) for p in orden.args)
        resto = orden.palabras[k + 1:]
        archivo = [p for p in resto if p[:1] != "-"][:1]
        de_c = nombre_de(orden.palabras[k]) in SHELLS_DE_C
        return not codigos and (por_la_entrada and bool(orden.tubo or orden.entradas) or _sin_resolver(archivo) or self.lo_escribio(archivo)
                                or any((CON_CODIGO if de_c else CODIGO_PEGADO).fullmatch(p) for p in resto))

    def internos(self, orden):
        if orden.nombre == "git":
            for nombre, codigo, indirecta in _alias_de_git(orden, self.alias):
                guardado = self.alias.pop(nombre, None)
                yield codigo, False, False, indirecta, 1
                self.alias.update({nombre: guardado} if guardado is not None else {})
            for codigo in _de_otro_git(orden):
                if " " in codigo:
                    yield codigo, False, False, False, 1
        if len(orden.palabras) > 1 and (orden.nombre in self.funciones or orden.palabras[0][:1] == "{" and not orden.palabras[0].citada):
            orden.incierta = True
        por_la_entrada = orden.nombre not in MUESTRAN and any(nombre_de(p) in ("xargs", "parallel") for p in orden.previas)
        codigos = []
        for k, p in enumerate(orden.palabras):
            nombre = nombre_de(p)
            if nombre in SHELLS and (not p.citada or k == len(orden.previas)):
                dialecto = orden.powershell if nombre == "eval" else nombre in SHELLS_PS
                codigos = _codigos_del_shell(nombre, orden.palabras[k + 1:], dialecto)
                for lectura, codigo in enumerate(codigos):
                    codigo = DE_CMD.sub(";", codigo) if nombre == "cmd" else codigo
                    yield codigo, dialecto, nombre in MISMO_SHELL and lectura == 0, k > len(orden.previas), 1
                if codigos:
                    orden.incierta = (dialecto or orden.powershell) and any(q.calcula for q in orden.palabras[k + 1:]) or orden.incierta
                    break
                por_la_entrada = por_la_entrada or all(a.startswith("-") for a in orden.palabras[k + 1:])
        variables = [m.group(1) for m in map(USA_VARIABLE.match, orden.palabras) if m]
        todas = "\0".join(orden.palabras + orden.entradas + [self.valores.get(nombre, "") for nombre in variables])
        self.guardar(orden, todas)
        recibe = orden.cuerpos or orden.tubo and self.del_tubo(orden)
        leyo, codigos = codigos, self.recibidos(orden, todas, por_la_entrada, bool(codigos))
        orden.incierta = self.sin_entender(orden, recibe, por_la_entrada, leyo or codigos) or orden.incierta
        if any(nombre_de(p) in ("xargs", "parallel") for p in orden.previas):
            codigos += [" ".join(orden.palabras[len(orden.previas):] + [codigo]) for codigo in codigos]
        for codigo in codigos:
            yield codigo, orden.nombre in SHELLS_PS, orden.nombre in MISMO_SHELL, False, 0

    def leer(self, texto, powershell, base=(), nivel=0, indirecta=False):
        ordenes = []
        self.generado += len(texto)
        self.tope = self.tope or 5 * len(texto) + MAX_GENERADO
        if self.generado > self.tope or nivel > MAX_NIVEL:
            self.incompleta = True
            return
        lectura = _Lectura(texto, powershell, ordenes, self.vigente)
        lectura.lista("", base)
        if lectura.ilegible:
            ultima, otra = max(len(ordenes) - 1, 0), base + (next(CONTADOR),)
            self.carpetas[otra] = self.en(base)
            _Lectura(ESTORBA.sub(lambda m: ";" if m.group() in "(){}" else " ", texto), powershell, ordenes, self.vigente).lista("", otra)
            for orden in ordenes[ultima:]:
                orden.dudosa = True
        pendientes = [desenvolver(orden) for orden in reversed(ordenes)]
        self.funciones |= {next(filter(None, m.groups())).lower() for m in FUNCION.finditer(texto)}
        while pendientes:
            self.vigente()
            orden = pendientes.pop()
            orden.powershell, orden.nivel, orden.texto, orden.indirecta = powershell, nivel, texto, indirecta
            orden.carpetas, orden.visitadas, orden.valores = self.en(orden.ambito), self.visitadas, self.para_rutas()
            de_env = CARPETA_DE_ENV.search("\0".join(orden.previas[:MAX_CARPETAS]))
            if de_env:
                orden.carpetas = tuple(self.resolver(de_env.group(1), actual, False) for actual in orden.carpetas)
            for p in orden.palabras:
                p.valor = self.valor(p, entera=powershell) if p[:1] in ("$", "`") else ()
            corre = orden.leidos[subcomando_de_git(orden.leidos):][:1] if orden.nombre == "git" else orden.palabras[len(orden.previas):][:1]
            if powershell and orden.nombre in CON_SPLAT and any(p.calcula and SPLAT.fullmatch(p) for p in orden.args):
                orden.incierta = True
            if (orden.nombre == "git" or not orden.es_expresion()) and _sin_resolver(corre) and (powershell or ARITMETICA.fullmatch(corre[0]) is None):
                variable = VARIABLE.fullmatch(corre[0])
                orden.incierta = variable.group(1) if variable and not corre[0].valor else True
            for p in orden.palabras[len(orden.previas):][:1]:
                valor = p.valor or self.valor(orden.programa, True)
                if valor and not orden.de_un_valor and not any(q.calcula for q in valor):
                    pendientes.append(orden.hija([*valor, *orden.args], None))
                    pendientes[-1].de_un_valor = True
            if orden.nombre == "find":
                pendientes += list(_del_find(orden))[::-1]
            for codigo, dialecto, mismo, indirecta_, sube in self.internos(orden):
                ambito = orden.ambito if mismo else orden.ambito + (next(CONTADOR),)
                yield from self.leer(codigo, dialecto, ambito, nivel + sube, indirecta or indirecta_)
                orden.incierta = self.incompleta or orden.incierta
            self.anotar(orden)
            yield orden


def leer(texto, powershell, cwd=None, variable=lambda nombre: None, vigente=lambda: None):
    return _Recorrido(cwd, variable, vigente).leer(texto, powershell)


def _llega_de_afuera(nombre, texto):
    return nombre is not True and not nombre.isdigit() and re.search(DA_VALOR.replace("NOMBRE", nombre), texto) is None


def releer(texto, powershell, ordenes, cwd=None, variable=lambda nombre: None, vigente=lambda: None):
    texto = EN_UNA_TABLA.sub(lambda m: " ".join(re.split(r"[\s;]+", m.group())), texto) if powershell else texto
    ajenas = {causa: _llega_de_afuera(causa, texto) for causa in {orden.incierta for orden in ordenes if orden.incierta}}
    inciertas = [orden for orden in ordenes if orden.incierta and not (ajenas[orden.incierta] and SOLO_LEEN.fullmatch(orden.incierta))]
    if not inciertas:
        return []
    usadas = {nombre for orden in inciertas for p in orden.palabras for nombre in USA_VARIABLE.findall(p)}
    if all(ajenas[orden.incierta] for orden in inciertas) and all(_llega_de_afuera(nombre, texto) for nombre in usadas):
        texto = "\n".join(" ".join(orden.palabras) for orden in inciertas)
    por_tubo = {tuberia for orden in ordenes if orden.tubo for tuberia in orden.tuberias}
    leidas = {tuple(ESTORBA.sub(" ", " ".join(orden.palabras)).split()) for orden in ordenes
              if not (orden.trae_texto() or orden.nombre in ESCRIBEN_TEXTO and (orden.ambito or orden.salidas or orden.tuberias & por_tubo))}
    valores = dict(ASIGNADO.findall(texto))
    usa = USA_VARIABLE_O_TABLA if powershell else USA_VARIABLE
    texto, *salidas = (ESTORBA.sub(" ", usa.sub(lambda m: valores.get(m.group(1), m.group()), t).replace("`", "" if powershell else " "))
                       for t in [texto] + [salida for orden in ordenes for salida in orden.salidas])
    sobran = [orden for orden in leer(texto, powershell, cwd, variable, vigente)
              if tuple(orden.palabras) not in leidas or not set(" ".join(salidas).split()).issuperset(orden.salidas)]
    for orden in sobran:
        orden.dudosa = True
    return sobran
