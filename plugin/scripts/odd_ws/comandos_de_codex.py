import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

LECTURA_DE_CODEX = "CommandExecution"
_POWERSHELL = ("powershell", "pwsh")
_OPCIONES_DE_POWERSHELL = ("-noprofile", "-nologo", "-noninteractive")
_SHELLS_POSIX = ("bash", "sh", "zsh", "dash")
_A_NULO = re.compile(r">>?[ \t]*(?:&[12]|/dev/null|\$null|nul)(?=[\s;|&]|$)", re.I)
_SIN_INTERPRETAR = set("$`(){}<#‘’‚‛“”„")
COMODINES = "*?[{"
_PROVEEDOR = re.compile(r"^(?:microsoft\.powershell\.core[\\/])?filesystem::", re.I)
_RUTA_LARGA = re.compile(r"^[\\/]{2}\?[\\/](unc[\\/])?", re.I)
_OBJETO_DE_GIT = re.compile(r"(?:[^:]+|:[0-3])?:(?![/!])(.+)")


def _spec(tipo, sin_rutas, banderas="", valores="", rutas="", patrones="", patron=False, numerica=False, tras_guiones=False,
          recursivas="", por_tuberia=False):
    return {"tipo": tipo, "sin_rutas": sin_rutas, "banderas": frozenset(banderas.split()), "valores": frozenset(valores.split()),
            "rutas": frozenset(rutas.split()), "patrones": frozenset(patrones.split()), "patron": patron, "numerica": numerica,
            "tras_guiones": tras_guiones, "recursivas": frozenset(recursivas.split()), "por_tuberia": por_tuberia}


_BANDERAS_DE_LS = ("-l -a -A -R -h -t -r -S -1 -d -F -p -i -s -G -g -o -n -c -u -U -X -v -m -x -C -L -H -Q -N --all --almost-all "
                   "--recursive --human-readable --classify --directory --color --dereference --group-directories-first")
_CMDLETS = {
    "get-content": _spec("lee", "stdin", "-raw -wait -force", "-totalcount -head -first -tail -last -readcount -encoding -delimiter "
                         "-filter -include -exclude -stream", "-path -literalpath -pspath -lp", por_tuberia=True),
    "get-childitem": _spec("lista", "cwd", "-recurse -force -file -directory -name -hidden -readonly -system -followsymlink",
                           "-filter -include -exclude -depth -attributes", "-path -literalpath -pspath -lp"),
    "select-string": _spec("busca", "stdin", "-simplematch -casesensitive -list -notmatch -allmatches -quiet -raw -noemphasis",
                           "-context -include -exclude -encoding -culture", "-path -literalpath -pspath -lp", "-pattern", patron=True,
                           por_tuberia=True),
    "more": _spec("lee", "stdin"),
}
_ALIAS_PS = {"gc": "get-content", "cat": "get-content", "type": "get-content", "gci": "get-childitem", "ls": "get-childitem",
             "dir": "get-childitem", "sls": "select-string"}
_INOCUOS_PS = frozenset("select-object select sort-object sort measure-object measure out-string format-table ft format-list fl "
                        "write-output write echo write-host get-location gl pwd out-null".split())
_INOCUOS_POSIX = frozenset("echo printf pwd true".split())
_EXTERNOS = {
    "cat": _spec("lee", "stdin", "-n -b -A -E -s -v -T -e -t -u --number --number-nonblank --show-all --squeeze-blank"),
    "head": _spec("lee", "stdin", "-q -v -z --quiet --silent --verbose", "-n -c --lines --bytes", numerica=True),
    "tail": _spec("lee", "stdin", "-q -v -z --quiet --silent --verbose", "-n -c --lines --bytes", numerica=True),
    "sed": _spec("lee", "stdin", "-n -E -r -s -u -z --quiet --silent --posix --debug --regexp-extended --separate --unbuffered "
                 "--null-data", "-l --line-length", "-f --file", "-e --expression -f --file", patron=True),
    "less": _spec("lee", "stdin", "-N -S -R -r -X -F -i -I -M -m -q -Q -s -w -K --line-numbers --chop-long-lines "
                  "--raw-control-chars --quit-if-one-screen --no-init"),
    "more": _spec("lee", "stdin", "-d -l -f -p -c -s -u"),
    "grep": _spec("busca", "recursiva", "-r -R -n -i -l -L -c -H -h -o -v -w -x -E -F -G -P -s -q -I -a -z -b -U -T -Z --recursive "
                  "--dereference-recursive --line-number --ignore-case --files-with-matches --files-without-match --count "
                  "--with-filename --no-filename --only-matching --invert-match --word-regexp --line-regexp --extended-regexp "
                  "--fixed-strings --perl-regexp --no-messages --quiet --silent --text --null --color --colour",
                  "-m -A -B -C --max-count --after-context --before-context --context --include --exclude --exclude-dir --color "
                  "--colour --binary-files --label", "-f --file", "-e --regexp -f --file", patron=True, numerica=True,
                  recursivas="-r -R --recursive --dereference-recursive"),
    "rg": _spec("busca", "cwd_al_inicio", "-n -N -i -S -s -l -c -F -w -x -v -u -o -U -P -L -z -a -H -I -q -0 -. -p --hidden "
                "--no-ignore --no-ignore-vcs --no-ignore-parent --no-ignore-dot --no-ignore-global --no-ignore-files --no-heading "
                "--heading --with-filename --no-filename --line-number --no-line-number --ignore-case --smart-case "
                "--case-sensitive --files-with-matches --files-without-match --count --count-matches --fixed-strings "
                "--word-regexp --line-regexp --invert-match --only-matching --multiline --multiline-dotall --pcre2 --follow "
                "--search-zip --text --null --vimgrep --json --column --no-messages --quiet --sort-files --trim --stats "
                "--unrestricted --binary --crlf --passthru --no-config --pretty",
                "-g -t -T -m -A -B -C -M -d -j -E -r --glob --iglob --type --type-not --max-count --after-context --before-context "
                "--context --max-columns --max-depth --maxdepth --sort --sortr --color --colors --threads --encoding --replace "
                "--max-filesize --context-separator --field-match-separator --path-separator", "-f --file",
                "-e --regexp -f --file", patron=True),
    "ls": _spec("lista", "cwd", _BANDERAS_DE_LS, "--color --sort --time-style --format --width -w --ignore -I --hide"),
    "sort": _spec("lee", "stdin", "-b -d -f -g -i -M -h -n -R -r -V -c -C -m -s -u -z --ignore-leading-blanks --dictionary-order "
                  "--ignore-case --general-numeric-sort --ignore-nonprinting --month-sort --human-numeric-sort --numeric-sort "
                  "--random-sort --reverse --version-sort --check --merge --stable --unique --zero-terminated",
                  "-k -t -o -S -T --key --field-separator --output --buffer-size --temporary-directory --parallel"),
}
_EXTERNOS["dir"] = _EXTERNOS["ls"]
_EXTERNOS_EN_POWERSHELL = ("head", "tail", "sed", "less", "grep", "rg")
_RG_FILES = dict(_EXTERNOS["rg"], tipo="lista", sin_rutas="cwd", patron=False,
                 banderas=_EXTERNOS["rg"]["banderas"] | {"--files"})
_GIT_GREP = _spec("busca", "cwd", "-n -i -l -L -c -w -v -E -F -G -P -I -h -H -o -q -z -a --line-number --ignore-case "
                  "--files-with-matches --name-only --files-without-match --count --word-regexp --invert-match --extended-regexp "
                  "--fixed-strings --basic-regexp --perl-regexp --full-name --heading --break --untracked --cached --no-index "
                  "--column --only-matching --quiet --null --text --all-match --no-color --color",
                  "-m -A -B -C --max-count --after-context --before-context --context --max-depth --threads", "-f",
                  "-e -f", patron=True, numerica=True, tras_guiones=True)
_FIND_SOLAS = frozenset("-print -print0 -o -or -a -and -not ! -empty -follow -prune -quit -true -false -ls -depth -xdev -mount "
                        "-noleaf -readable -writable -executable -nouser -nogroup".split())
_FIND_CON_VALOR = frozenset("-name -iname -path -ipath -wholename -iwholename -lname -ilname -regex -iregex -regextype -type -xtype "
                            "-maxdepth -mindepth -size -mtime -mmin -atime -amin -ctime -cmin -newer -perm -user -group -uid -gid "
                            "-links -inum -samefile -printf -fstype -used".split())


def _nombre(palabra):
    nombre = re.split(r"[\\/]", palabra)[-1].lower()
    return nombre[:-4] if nombre.endswith(".exe") else nombre


def _fichas(script, posix):
    fichas, palabra, i, n = [], None, 0, len(script)
    while i < n:
        c = script[i]
        if c in " \t\r\n;|&" or (c == "," and not posix):
            if palabra is not None:
                fichas.append(palabra)
                palabra = None
            if script.startswith(("&&", "||"), i):
                fichas.append((";",))
                i += 2
            elif c in "\n;|":
                fichas.append((c if c == "|" else ";",))
                i += 1
            elif c == "&":
                return None
            else:
                i += 1
            continue
        if c == ">":
            nulo = _A_NULO.match(script, i)
            if palabra not in (None, "1", "2") or nulo is None:
                return None
            palabra, i = None, nulo.end()
            continue
        if c == "'":
            texto, j = [], i + 1
            while True:
                fin = script.find("'", j)
                if fin == -1:
                    return None
                texto.append(script[j:fin])
                if posix or not script.startswith("''", fin):
                    break
                texto.append("'")
                j = fin + 2
            palabra, i = (palabra or "") + "".join(texto), fin + 1
            continue
        if c == '"':
            j = i + 1
            while j < n and script[j] != '"':
                if script[j] in "$`" or (posix and script[j] == "\\" and script[j + 1:j + 2] in ("$", "`", '"', "\\", "\n")):
                    return None
                j += 1
            if j >= n or (not posix and script.startswith('""', j)):
                return None
            palabra, i = (palabra or "") + script[i + 1:j], j + 1
            continue
        if c in _SIN_INTERPRETAR or (posix and c == "\\") or (palabra is None and c in "@~–—―"):
            return None
        palabra, i = (palabra or "") + c, i + 1
    if palabra is not None:
        fichas.append(palabra)
    return fichas


def _tuberias(script, posix):
    fichas = _fichas(script, posix)
    if fichas is None:
        return None
    tuberias, tuberia, etapa = [], [], []
    for ficha in fichas + [(";",)]:
        if not isinstance(ficha, tuple):
            etapa.append(ficha)
            continue
        if not etapa:
            if ficha == ("|",) or tuberia:
                return None
            continue
        tuberia.append(etapa)
        etapa = []
        if ficha == (";",):
            tuberias.append(tuberia)
            tuberia = []
    return tuberias


def _argumentos(args, spec, ps):
    con_valor = spec["valores"] | spec["rutas"] | spec["patrones"]
    rutas, posicionales, vistas, guiones, i = [], [], set(), False, 0
    while i < len(args):
        p = args[i]
        i += 1
        if guiones or p == "-" or not p.startswith("-"):
            posicionales.append((p, guiones))
            continue
        if p == "--" and not ps:
            guiones = True
            continue
        if not ps and spec["numerica"] and p[1:].isdigit():
            continue
        opciones = []
        if ps or p.startswith("--"):
            nombre, separador, valor = p.partition(":" if ps else "=")
            nombre = nombre.lower() if ps else nombre
            if not separador and nombre in spec["banderas"]:
                vistas.add(nombre)
                continue
            if nombre not in con_valor:
                return None
            if not separador:
                if i >= len(args):
                    return None
                valor, i = args[i], i + 1
            opciones.append((nombre, valor))
        else:
            for j in range(1, len(p)):
                nombre = "-" + p[j]
                if nombre in spec["banderas"]:
                    vistas.add(nombre)
                    continue
                if nombre not in con_valor:
                    return None
                valor = p[j + 1:]
                if not valor:
                    if i >= len(args):
                        return None
                    valor, i = args[i], i + 1
                opciones.append((nombre, valor))
                break
        for nombre, valor in opciones:
            vistas.add(nombre)
            if nombre in spec["rutas"]:
                rutas.append(valor)
    if spec["patron"] and not vistas & spec["patrones"]:
        if not posicionales:
            return None
        posicionales = posicionales[1:]
    if spec["tras_guiones"] and any(not tras for _, tras in posicionales):
        return None
    return rutas + [p for p, _ in posicionales], vistas


def _rutas_de_find(args):
    i = 0
    while i < len(args) and args[i] in ("-L", "-H", "-P"):
        i += 1
    rutas = []
    while i < len(args) and not args[i].startswith("-") and args[i] != "!":
        rutas.append(args[i])
        i += 1
    while i < len(args):
        if args[i] in _FIND_SOLAS:
            i += 1
        elif args[i] in _FIND_CON_VALOR and i + 1 < len(args):
            i += 2
        else:
            return None
    return rutas


def _raiz_de_git(carpeta):
    inicio = Path(carpeta) if carpeta else None
    if inicio is None or not inicio.is_absolute():
        return None
    for actual in (inicio, *inicio.parents):
        if (actual / ".git").exists():
            return actual.as_posix().rstrip("/")
    return None


def _objetos_de_git(args, carpeta):
    if args[:2] == ["cat-file", "-p"] and len(args) == 3:
        mostrado, objetos = "git cat-file", args[2:]
    elif args[:1] == ["show"] and len(args) > 1:
        mostrado, objetos = "git show", args[1:]
    else:
        return None
    raiz, rutas = _raiz_de_git(carpeta), []
    for objeto in objetos:
        leido = None if objeto.startswith("-") else _OBJETO_DE_GIT.fullmatch(objeto)
        if leido is None or raiz is None:
            return None
        ruta = leido.group(1)
        rutas.append(ruta if ruta in (".", "..") or ruta.startswith(("./", "../")) else "%s/%s" % (raiz, ruta))
    return mostrado, "lee", rutas, False


def _etapa(palabras, posix, primera, carpeta):
    nombre, mostrado, args, ps = _nombre(palabras[0]), palabras[0], palabras[1:], False
    programa = not posix and palabras[0].lower().endswith(".exe")
    if not posix and not programa and _ALIAS_PS.get(nombre, nombre) in _CMDLETS:
        spec, ps = _CMDLETS[_ALIAS_PS.get(nombre, nombre)], True
    elif not programa and nombre in (_INOCUOS_POSIX if posix else _INOCUOS_PS):
        return mostrado, "inocuo", [], False
    elif nombre == "find" and posix:
        rutas = _rutas_de_find(args)
        return None if rutas is None else (mostrado, "lista", rutas or [None], False)
    elif nombre == "git" and args[:1] == ["grep"]:
        mostrado, args, spec = "git grep", args[1:], _GIT_GREP
    elif nombre == "git":
        return _objetos_de_git(args, carpeta)
    elif nombre in _EXTERNOS and (posix or programa or nombre in _EXTERNOS_EN_POWERSHELL):
        spec = _RG_FILES if nombre == "rg" and "--files" in args else _EXTERNOS[nombre]
    else:
        return None
    leidos = _argumentos(args, spec, ps)
    if leidos is None:
        return None
    rutas, vistas = leidos
    if not rutas:
        sin_rutas = spec["sin_rutas"]
        al_cwd = (sin_rutas == "cwd" or (sin_rutas == "cwd_al_inicio" and primera)
                  or (sin_rutas == "recursiva" and vistas & spec["recursivas"]))
        rutas = [None] if al_cwd else []
    return mostrado, spec["tipo"], rutas, spec["por_tuberia"] and not rutas and not primera


def _comando_de_codex(comando):
    if not isinstance(comando, list) or not comando or not all(isinstance(p, str) for p in comando):
        return None
    programa = _nombre(comando[0])
    if programa in _POWERSHELL:
        resto = comando[1:]
        while resto and resto[0].lower() in _OPCIONES_DE_POWERSHELL:
            resto = resto[1:]
        if len(resto) < 2 or resto[0].lower() not in ("-command", "-c"):
            return None
        texto, posix = " ".join(resto[1:]), False
    elif programa in _SHELLS_POSIX:
        if len(comando) != 3 or comando[1] not in ("-c", "-lc"):
            return None
        texto, posix = comando[2], True
    else:
        return " ".join(comando), [[list(comando)]], True
    tuberias = _tuberias(texto, posix)
    return (texto, tuberias, posix) if tuberias else None


def alcances_de_codex(entrada, cwd=None):
    leido = _comando_de_codex(entrada.get("command")) if isinstance(entrada, dict) else None
    if leido is None:
        return None
    texto, tuberias, posix = leido
    carpeta = carpeta_de_codex(entrada.get("cwd")) or cwd
    alcances = []
    for tuberia in tuberias:
        listados = []
        for k, palabras in enumerate(tuberia):
            etapa = _etapa(palabras, posix, k == 0, carpeta)
            if etapa is None:
                return None
            nombre, tipo, rutas, por_tuberia = etapa
            if por_tuberia:
                for j in listados:
                    alcances[j] = (nombre, "lee_todo" if tipo == "lee" else "busca", alcances[j][2])
                listados = []
            elif tipo != "inocuo":
                listados = [len(alcances) + n for n in range(len(rutas))] if tipo == "lista" else []
                alcances += [(nombre, tipo, ruta) for ruta in rutas]
    return texto, alcances


def sin_prefijos(ruta):
    ruta = _PROVEEDOR.sub("", ruta)
    larga = _RUTA_LARGA.match(ruta)
    if larga:
        ruta = ("\\\\" if larga.group(1) else "") + ruta[larga.end():]
    return ruta


def carpeta_de_codex(cwd):
    if not isinstance(cwd, str) or not cwd:
        return None
    if cwd.lower().startswith("file:"):
        cwd = unquote(urlsplit(cwd).path)
        if re.match(r"^/[A-Za-z]:", cwd):
            cwd = cwd[1:]
    return sin_prefijos(cwd)
