import sys

sys.dont_write_bytecode = True

import os
import posixpath
import re
import time
from collections import namedtuple

import config_loader
from odd_ws import capas as convencion
from odd_ws import fallas
from odd_ws import hosts, rutas
from odd_ws.capacidades import PRE
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, carpeta_scratch, correr_hook, host_de, id_valido, plazo_de,
                          raiz_de_instancia)
from odd_ws.eventos import POSIX, POWERSHELL, Bloquear, Herramienta, Permitir, Preguntar
from odd_ws.hosts.base import cargar

EMITE = {PRE: (Bloquear, Preguntar)}
HEREDOC_ABRE = re.compile(r"(?s)^(.*?)<<-?\s*['\"]?\w+['\"]?\r?\n")
ALIMENTA_SHELL = re.compile(r"(?i)\b(bash|sh|zsh|pwsh|powershell|python|node)\b[^\n]*$")
CORRE_EN_EL_CUERPO = re.compile(r"\$\(|`")
ABRE_SUSTITUCION = re.compile(r"\\.|`|\$\(", re.S)
SUSTITUCION_INCIERTA = re.compile(r"<<|\$'|\$\{|\bcase\b|[\s;&|(`]#")
COMENTARIO_ANTES = re.compile(r"(?m)(?:^|[\s;&|(])#")
SOLO_REDIRECCIONES = re.compile(r"(?:\s+|\d*>&\d*-?|(?:\d*>>?|&>>?|>\|)\s*[^\s|&;<>()$`'\"\\]+|\|\s*tee\b(?:\s+[^\s|&;<>()$`'\"\\]+)*)*")
OPERADOR_DE_HEREDOC = re.compile(r"\\.|\$'(?:\\.|[^'\\])*'|'[^']*'|\"(?:\\.|[^\"\\])*\"|\$?\(\((?:[^()\n]|\([^()\n]*\))*\)\)|<<<"
                                 r"|<<-?[ \t]*(?:(['\"])(\w+)\1|(\w+))", re.S)
DOBLES = re.compile(r'"[^"]*"')
SIMPLES = re.compile(r"'[^']*'")
GIT = re.compile(r"(?i)\bgit\b")
PUSH = re.compile(r"(?i)\bpush\b")
FORCE_CORTO = re.compile(r"(^|\s)-f(\s|$)")
PARCHE_DE_CODEX = re.compile(r"(?i)(^|\s)--codex-run-as-apply-patch(?=[\s;&|)}<>]|$)")
GLOBALES_CON_VALOR = r"-c|--git-dir|--work-tree|--namespace|--config-env|--attr-source"
PUSHES = re.compile(r"(?i)\bgit(?:\.exe)?(?:\s+(?:(?:%s)\s+\S+|(?!(?:%s)(?!\S))-[\w-]+(?:=\S+)?))*\s+push\b([^;&|)}\r\n]*)"
                    % (GLOBALES_CON_VALOR, GLOBALES_CON_VALOR))
CONTINUACION = re.compile(r"[\\`]\r?\n")
REDIRECCION = re.compile(r"(^|\s)\d?[<>]+&?\S*")
PEGADA = re.compile(r"[<>]\S*")
ESPACIOS = re.compile(r"\s+")
PUSH_CON_VALOR = re.compile(r"(?i)^--(push-option|repo|receive-pack|exec|recurse-submodules)$")
CORTA = re.compile(r"^-[^-]")
RESET = re.compile(r"(?i)\breset\b")
HARD = re.compile(r"(?i)(^|\s)--h(a(r(d)?)?)?(?=[\s;&|)}>]|$)")
CLEAN = re.compile(r"(?i)\bclean\b")
CLEAN_F = re.compile(r"(?i)(^|\s)(-[a-z]*f[a-z]*|--f(o(r(c(e)?)?)?)?)(?=[\s;&|)}>]|$)")
RM = re.compile(r"(?i)(^|\s|;|&)\s*rm\s")
BANDERA_R = re.compile(r"(?i)(^|\s)-[a-z]*r[a-z]*(\s|$)")
BANDERA_F = re.compile(r"(?i)(^|\s)-[a-z]*f[a-z]*(\s|$)")
REMOVE_ITEM = re.compile(r"(?i)(^|\s|;|\|)\s*(Remove-Item|ri|del)\s")
RECURSE = re.compile(r"(?i)-Recurse")
FORCE_PS = re.compile(r"(?i)-Force")
BORRA_PALABRA = re.compile(r"""(?i)(^|[\s;&|(\{`/\\$!=%"'])(rm|remove-item|ri|del|erase|rd|rmdir)(\.exe)?([\s;&|)}"']|$)""")
BORRA_BANDERA = re.compile(r"""(?i)(^|[\s"'])(-[dfirv]*r|--r|(/[a-z](:[^/\s]*)?)*/s)""")
AMBIGUO = re.compile(r"""[\\`]['"]|[@$]['"]""")
PREFIJO_COMANDO = re.compile(r"^[$({!@&`]+")
BARRA = re.compile(r"[\\/]")
EXE = re.compile(r"(?i)\.exe$")
PROHIBIDOS = re.compile(r"[$`%(){}<>\[\]?;|&!]")
TILDE = re.compile(r"^~/(.*)$")
UNIDAD = re.compile(r"^([A-Za-z]):/(.*)$")
GIT_BASH = re.compile(r"^/([A-Za-z])(/(.*))?$")
PUNTOS = re.compile(r"^[. ]+$")
REDIRIGE = re.compile(r"^(\d*|&|\*)>|^<")
REDIRIGE_SOLA = re.compile(r"^(\d*|&|\*)>>?$|^<<?$")
RUTA_PEGADA = re.compile(r"(?i)^-(path|literalpath|pspath|lp):(.*)$")
RUTA_SUELTA = re.compile(r"(?i)^-(path|literalpath|pspath|lp)$")
PS_CON_VALOR = re.compile(r"(?i)^-(filter|include|exclude|credential|stream|erroraction|ea|warningaction|wa|informationaction|infa|"
                          r"errorvariable|ev|warningvariable|wv|outvariable|ov|outbuffer|ob|pipelinevariable|pv|progressaction|"
                          r"proga)$")
CIERRES = re.compile(r"[)}]+$")
SWITCH_S = re.compile(r"(?i)^(/[a-z](:[^/\s]*)?)*/s(/[a-z](:[^/\s]*)?)*$")
RECURSIVA = re.compile(r"(?i)^(-[dfirv]*r[dfirv]*|--r(e(c(u(r(s(i(v(e)?)?)?)?)?)?)?)?|-r(e(c(u(r(s(e)?)?)?)?)?)?(:\$true)?)$")
ABRIDORES = re.compile(r"^[$({`%=!]+$")
ABRE = re.compile(r"^[$({`!@&%]+.")
PEGADO = re.compile(r".[({]([^({]+)$")
ESTILO_CMD = re.compile(r"(?i)^(rd|rmdir|del|erase)$")
ASIGNACION = re.compile(r"^\w+=")
PALABRA_GIT = re.compile(r"(?i)^[$({!@&`]*(?:[^\\/]*[\\/])*git(\.exe)?$")
ENVOLTORIO = re.compile(r"(?i)^[$({!@&`%]*(?:[^\\/]*[\\/])*(sudo|doas|xargs|command|builtin|exec|eval|env|nohup|nice|time|timeout|"
                        r"stdbuf|ionice|watch|winpty|busybox|powershell|pwsh|if|then|else|elif|do|while|until|cmd|foreach-object|"
                        r"foreach|invoke-command|start-job|-exec|-execdir|-ok|-okdir)(\.exe)?$")
BORRAN = ("rm", "remove-item", "ri", "del", "erase", "rd", "rmdir")
SOLO_DE_POWERSHELL = ("remove-item", "ri", "del", "erase", "rd")
REGENERABLES = frozenset(("node_modules", "bower_components", "dist", "build", "target", "bin", "obj", "venv", ".venv", "__pycache__",
                          ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".gradle", ".next", ".nuxt", ".turbo", ".parcel-cache",
                          "coverage", "htmlcov", ".nyc_output"))
PLAZO_DE_CHECK_IGNORE = 5
PUSH_FORZADAS = ("force", "force-with-lease", "force-if-includes", "mirror")
PUSH_FORZADO = ("git push forzado (no lo corras tú: un lease sin `ref:sha` lo satisface cualquier `fetch`; para forzar con "
                "seguridad, el usuario mira `git log <remoto>/<rama>` y corre "
                "`git push --force-with-lease=<rama>:<sha que esperas> <remoto> <rama>`)")
RESET_HARD = "git reset --hard descarta sin vuelta atrás el trabajo sin commitear"
CLEAN_FORZADO = "git clean -f borra sin vuelta atrás los archivos sin trackear"
PARCHE_POR_LA_SHELL = ("codex --codex-run-as-apply-patch, que escribe archivos por la shell y se saltea los chequeos de capa "
                       "(usa la herramienta de edición)")
RM_RF = "rm -rf fuera del scratch"
REMOVE_ITEM_FORZADO = "Remove-Item -Recurse -Force fuera del scratch"
BORRADO_RECURSIVO = "borrado recursivo (rm -r, Remove-Item -Recurse, rd /s) fuera del scratch"
CLAVES_DE_BLOQUEO = ((PUSH_FORZADO, "push-forzado"), (RESET_HARD, "reset-hard"), (CLEAN_FORZADO, "clean-f"),
                     (PARCHE_POR_LA_SHELL, "parche-de-codex"), (RM_RF, "rm-rf"), (REMOVE_ITEM_FORZADO, "remove-item-recurse-force"),
                     (BORRADO_RECURSIVO, "borrado-recursivo"))
CLAVE_SIN_REGLA = "otro"
CLAVE_DE_CAPA = "escritura-de-capa"
CLAVE_DE_SOLO_LECTURA = "repo-de-solo-lectura"
CLAVE_DEL_RECIBO = "commit-fuera-del-recibo"
CLAVE_DEL_RECIBO_SIN_PLAZO = "recibo-sin-comprobar"
CLAVE_DEL_GH = "gh-en-repo-de-solo-lectura"
CLAVE_DE_RED = "red-de-un-subagente"
CLAVE_DE_SECRETO = "secreto-en-el-repo"
CLAVE_DE_SECRETOS_SIN_REVISAR = "secretos-sin-revisar"
CLAVE_DE_GUARDS_ROTOS = "guards-rotos"
CLAVE_DE_GUARD_PROPIO = "guard-%s"

GIT_LECTURA = ("status", "log", "diff", "show", "grep", "ls-tree", "ls-files", "ls-remote", "rev-parse", "rev-list",
               "cat-file", "blame", "annotate", "describe", "shortlog", "merge-base", "name-rev", "for-each-ref", "show-ref",
               "show-branch", "check-ignore", "check-attr", "count-objects", "diff-tree", "diff-files", "diff-index",
               "whatchanged", "range-diff", "cherry", "var", "help", "version", "fetch")
GIT_AUTORIZA = ("push", "commit", "merge", "rebase", "cherry-pick", "revert", "tag", "pull", "am", "add")
LARGAS_MALAS = ("--output", "--output-directory", "--open-files-in-pager", "--ext-diff", "--upload-pack", "--exec", "--receive-pack")
LARGAS_FETCH = ("--update-head-ok", "--set-upstream", "--stdin")
LARGAS_LISTA = ("--all", "--remotes", "--verbose", "--list", "--contains", "--no-contains", "--merged", "--no-merged",
                "--show-current", "--points-at", "--sort", "--format", "--color", "--no-color", "--column", "--no-column",
                "--ignore-case", "--abbrev", "--no-abbrev", "--omit-empty", "--quiet")
CONFIG_ESCRIBE = ("--add", "--replace-all", "--unset", "--unset-all", "--rename-section", "--remove-section", "--edit")
GIT_TOKEN = re.compile(r"(?i)^(?:.*[({`])?[$!@&<>]*(?:[^\\/]*[\\/])*git(?:\.exe)?[)}`;]*$")
SHELL = re.compile(r"(?i)^(?:[^\\/]*[\\/])*(bash|sh|zsh|dash|pwsh|powershell|cmd|eval|iex|invoke-expression|wsl|start-process)(\.exe)?$")
NOMBRA_SHELL = re.compile(r"(?i)\b(bash|sh|zsh|dash|pwsh|powershell|cmd|eval|iex|invoke-expression|wsl|start-process)\b")
SHELLS_DE_POWERSHELL = ("pwsh", "powershell", "cmd", "iex", "invoke-expression")
OPCION_C = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
OPCION_CON_VALOR_SH = re.compile(r"^[-+][oO]$")
OPCION_COMMAND = re.compile(r"(?i)^-c(o(m(m(a(n(d)?)?)?)?)?)?$")
OPCION_SIN_CODIGO_PS = re.compile(r"(?i)^-(f|fi|fil|file|e|ec|en|enc\w*)$")
OPCION_CON_VALOR_PS = re.compile(r"(?i)^-(executionpolicy|ex|ep|windowstyle|w|version|v|psconsolefile|inputformat|inp|if|outputformat|"
                                 r"of|o|configurationname|config|workingdirectory|wd|settingsfile|custompipename)$")
OPCION_CON_VALOR_WSL = re.compile(r"(?i)^(-d|-u|--distribution|--user|--cd)$")
CMD_C = re.compile(r"(?i)^/[ck]$")
GIT_CITADO = re.compile(r"""(?i)(^|[;&|(\r\n{])(\s*)(?:"(?:[^"\r\n]*[\\/])?git(?:\.exe)?"|'(?:[^'\r\n]*[\\/])?git(?:\.exe)?')""")
CUERPO_APARTADO = re.compile(r"\x00(\d{1,6})\x00")
HEREDOC_LINEA = re.compile(r"(?<!<)<<-?\s*['\"]?(\w+)['\"]?([^\r\n]*)\r?\n")
ALIAS_DE_GIT = re.compile(r"(?i)alias\.")
ALIAS_DEFINIDO = re.compile(r"(?is)alias\.([^=\s]+)=(.*)")
NOMBRE_DE_ALIAS = re.compile(r"(?i)alias\.[^=\s]+")
ALIAS_POR_ENTORNO = re.compile(r"(?s)GIT_CONFIG_(KEY|VALUE)_(\d+)=(.*)")
LEE_EL_HEREDOC = re.compile(r"(?i)\b(bash|sh|zsh|dash|pwsh|powershell|python|node)\b")
TUBO_A_SHELL = re.compile(r"(?i)\|\s*(bash|sh|zsh|dash|pwsh|powershell|python|node)\b")
MAX_PROFUNDIDAD_SHELL = 2
RED = ("gh", "curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod", "irm")
MENCIONA_RED = re.compile(r"(?i)(?<![\w-])(%s)(?![\w-])" % "|".join(map(re.escape, RED)))
GH_LECTURAS = {"pr": ("view", "checks", "list", "diff"), "run": ("view", "list")}
GH_API_ESCRIBE = re.compile(r"^(?:-[A-Za-z]*[fFX]|--(?:field|raw-field|method|input)(?:=|$))")
GH_REPO_POR_NOMBRE = re.compile(r"^(?:--repo(?:=|$)|-[A-Za-z]*R)")
NOMBRA_GH_REPO = re.compile(r"(?i)(?<![\w-])env:[\\/]?GH_REPO(?![\w-])|(?:\$\{?|%)GH_REPO(?![\w-])|(?<![\w$:%-])GH_REPO=")
NOMBRA_GH_REPO_CITADO = re.compile(r"""(?i)SetEnvironmentVariable\s*\(\s*['"]GH_REPO['"]|['"]env:[\\/]?GH_REPO['"]""")
ENTRE_COMILLAS = re.compile(r"'[^']*'|\"[^\"]*\"")
GH_REPO_ASIGNADO = re.compile(r"(?i)^GH_REPO=")
GH_CON_TEXTO = ("-t", "--title", "-b", "--body", "-F", "--body-file")
GH_PREGUNTA = "gh %s en %s: %s. Confirmar solo si es deliberado y autorizado."
GH_FUERA_DE_LA_LISTA = ("fuera de la lista corta de gh de solo lectura (pr view, pr checks, pr list, pr diff, run view, run list y api "
                        "sin campos ni método)")
GH_POR_NOMBRE = "el repo va por su nombre de GitHub y no por una ruta, así que no se puede saber si es uno de esos"
GH_ILEGIBLE = "no se puede leer qué gh corre"
VARIABLE_DEL_REPO = re.compile(r"(?i)^(?:\$env:)?GIT_(?:DIR|WORK_TREE)(?:=(.*))?$", re.DOTALL)
CARPETA_DE_ENV = re.compile(r"^(?:-C(.*)|--chdir(?:=(.*))?)$", re.DOTALL)
ENV_CON_VALOR = re.compile(r"^(?:-u|--unset)$")
COMILLAS_SUELTAS = re.compile(r"[\"'`]")
TRAS_ABRIDORES = re.compile(r"^(?:\w+=(?=[$({`]))?[$({`!@&]*")
PIEZAS_DE_RUTA = re.compile(r"[\s$()`'\"{}<>|;&]+")
DEJAN_EL_COMANDO = ("export", "set", "declare", "typeset", "local", "readonly")
METEN_EN_LA_PILA = ("pushd", "push-location")
SACAN_DE_LA_PILA = ("popd", "pop-location")
SUSTITUYE = re.compile(r"(?:\$\(|[<>]\()\s*([^\s;|&()`'\"<>]+)")
ENTRE_BACKTICKS = re.compile(r"`\s*([^\s;|&()`'\"<>]*)[^`]*`")
LEE_UN_SHELL = re.compile(r"(?i)(?:^|[\s;&|(/\\])(?:bash|sh|zsh|dash|pwsh|powershell)(?:\.exe)?(?=[\s;&|)]|$)")
TUBO_A_UN_SHELL = re.compile(r"(?i)\|\s*(?:\S*[\\/])?(?:bash|sh|zsh|dash|pwsh|powershell)(?:\.exe)?(?=[\s;&|)]|$)")
ARGUMENTO_DE_ENVOLTORIO = re.compile(r"^(-\S*|\d+(\.\d+)?[smhd]?)$")
ASIGNA_PS = re.compile(r"^([-+*/%]|\?\?)?=$")
GIT_VARIABLE = re.compile(r"(?i)(^|[\s;&|(:])GIT_(CONFIG\w*|EXTERNAL_DIFF|EXEC_PATH|SSH|SSH_COMMAND|ASKPASS|PROXY_COMMAND)\s*=")
HEREDOC_A_SHELL = re.compile(r"(?i)<<-?\s*['\"]?\w+['\"]?[^\r\n]*\|\s*(bash|sh|zsh|pwsh|powershell)\b")
HERE_STRING_ABRE = re.compile(r"@['\"]\r?\n")
HERE_STRING = re.compile(r"(?s)@(['\"])\r?\n(.*?)\r?\n\1@")
HERE_STRING_COMILLAS = re.compile(r"['\"`]")
REDIRIGE_GIT = re.compile(r"^[\d&]?[<>]")
REDIRIGE_GIT_SOLA = re.compile(r"^[\d&]?[<>]+$")
TRAS_REDIRECCION = re.compile(r"[<>].*$")
CIERRES_GIT = re.compile(r"[)}`;]+$")
RUTA_PROPIA = re.compile(r"(?i)^--(git-dir|work-tree)$")
RUTA_PROPIA_PEGADA = re.compile(r"(?i)^--(git-dir|work-tree)=(.*)$")
VERSION = re.compile(r"(?i)^(--version|-v|--help|-h)$")
GLOBAL_INOCUA = re.compile(r"(?i)^(-p|--no-pager|--paginate|--no-optional-locks|--(literal|glob|noglob|icase)-pathspecs|"
                           r"--no-replace-objects)$")
LISTA_ACTIVA = re.compile(r"(?i)^--(list|verbose|contains|no-contains|merged|no-merged|points-at)$")
LISTA_CON_VALOR = re.compile(r"(?i)^--(sort|format|points-at)$")
CORTA_GIT = re.compile(r"^-.")
CONFIG_LEE = re.compile(r"(?i)^--(get|get-all|get-regexp|list)$")
FETCH_CORTA = re.compile(r"^-[^-]*[uP]")
FETCH_PODA = re.compile(r"(?i)^--prune-t")
LARGA = re.compile(r"(?i)^--[^=]+")
GREP_O = re.compile(r"^-[^-]*O")
WORKTREE_B = re.compile(r"^-[^-]*B")
REMOTE_V = re.compile(r"(?i)^(-v|--verbose)$")
OPCION = re.compile(r"^-")
DESCARTA = re.compile(r"(?i)^(restore|clean|reset)$")
CHECKOUT_DESCARTA = re.compile(r"(?i)(^|\s)(--\s+\S|\.(\s|$))")
STASH_DESCARTA = re.compile(r"(?i)^(drop|clear|pop)$")
ABRE_GIT = re.compile(r"[({`]")
ABRE_AL_FINAL = re.compile(r"[({`]$")
ABRIDORES_INICIO = re.compile(r"^[({`]+")
VARIABLE_SOLA = re.compile(r"^\$\{?[\w:]+\}?$")
SUSTITUCION = re.compile(r"^\$(\{?[\w:]+\}?|\(.*\))$")
OPERADOR = re.compile(r"^([-=.\[<>]|[+*/%?]+=)")
ALIAS = re.compile(r"(?i)^(set-alias|new-alias|sal|nal|alias|doskey)$")
MENCIONA_GIT = re.compile(r"(?i)git")
CODIGO = re.compile(r"\$\(|`")
ESPACIO = re.compile(r"\s")
SEPARA = re.compile(r"[\s;|&]")
MENCION_ABRE = re.compile(r"^(?:\$\(|[({`!@&]|\d*[<>]+&?)+")
MENCION_CIERRA = re.compile(r"[)}`;]+$")
OPCION_PEGADA = re.compile(r"^-[A-Za-z][\w-]*:(.+)$", re.DOTALL)
SOLO_BARRAS = re.compile(r"^[\\/]+$")
DELIMITA = re.compile(r"[=,]")
ESCAPE_FINAL = re.compile(r"(?<!\\)\\$")
SHELL_UNE = re.compile(r"(?i)^(?:[^\\/]*[\\/])*(bash|sh|zsh|dash|wsl|eval)(\.exe)?$")
PREFIJO_LARGO = re.compile(r"^//(?:[?.]/)?(?=[a-z]:/)", re.IGNORECASE)
NO_ES_RUTA = re.compile(r"[\x00\r\n]")
DOS_PUNTOS = re.compile(r"(^|/)\.\.(/|$)")
SIMPLES_PS = "'" + "".join(map(chr, (0x2018, 0x2019, 0x201A, 0x201B)))
DOBLES_PS = '"' + "".join(map(chr, (0x201C, 0x201D, 0x201E)))
QUEDA_ESCAPADO_PS = "0abfnrtv \t\r\n;|&(){}<>,$@`" + SIMPLES_PS + DOBLES_PS
ESCAPES_ANSI_C = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\",
                  "'": "'", '"': '"', "?": "?"}
ESCAPES_PS = {"0": "\0", "a": "\a", "b": "\b", "e": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}
ESCAPE_NUMERICO = "01234567xuUc"
SE_ESCAPA_EN_DOBLES = '"\\$`'
ESCAPADO_SUELTO = re.compile(r"^[A-Za-z_./-]$")
FIN_DE_PALABRA = " \t\r\n;|&"
ESCAPE_ILEGIBLE = "unas comillas sin cerrar o un escape que el guard no sabe leer"
MAX_RUTA = 4096
MAX_PROFUNDIDAD_MENCION = 3
MAX_CITA = 300
ROTA = object()
COMMIT = re.compile(r"(?i)\bcommit\b")
CAMBIA_CARPETA = ("cd", "chdir", "pushd", "set-location", "sl", "push-location")
RUTA_DEL_CD = re.compile(r"(?i)^-(path|literalpath|lp)$")
RUTA_DEL_CD_PEGADA = re.compile(r"(?i)^-(path|literalpath|lp):(.+)$")
ANTES_DEL_COMANDO = ("env", "command", "builtin", "exec", "nohup", "nice", "time", "sudo", "doas", "if", "elif", "then", "while",
                     "until", "do", "else")
CORREN_APARTE = ("env", "sudo", "doas", "nohup", "nice")
BACKTICKS_CERRADOS = re.compile(r"`[^`]*`")
ESCAPADO = re.compile(r"[\\`].")
ESCAPADO_CON_BARRA = re.compile(r"\\.")
GIT_CON_SUS_BORDES = re.compile(r"(?i)^(.*[({`])?[$!@&<>]*(?:[^\\/]*[\\/])*git(?:\.exe)?([)}`;]*)$")
VARIABLE_DE_REPO = re.compile(r"(?i)(^|[\s;&|(:])GIT_(INDEX_FILE|DIR|WORK_TREE|COMMON_DIR|OBJECT_DIRECTORY)\s*=")
COMODIN_DE_RUTA = re.compile(r"[*?\[]|^:")
TOCAN_EL_INDICE = ("rm", "mv", "restore", "reset", "stash", "checkout", "switch", "apply", "update-index", "read-tree", "am",
                   "cherry-pick", "revert", "merge", "rebase", "pull", "commit", "clean", "checkout-index", "sparse-checkout",
                   "submodule")
COMMIT_EFECTO = {"all": "a", "include": "i", "only": "o", "patch": "p", "interactive": "p", "amend": "amend", "dry-run": "ensayo",
                 "short": "ensayo", "porcelain": "ensayo", "long": "ensayo", "null": "ensayo"}
COMMIT_NEUTRAS = ("quiet", "verbose", "signoff", "verify", "edit", "allow-empty", "allow-empty-message", "reset-author", "branch",
                  "status", "post-rewrite", "pathspec-file-nul", "ahead-behind", "untracked-files", "gpg-sign")
COMMIT_CON_VALOR = ("message", "file", "reuse-message", "reedit-message", "fixup", "squash", "author", "date", "cleanup", "template",
                    "trailer", "pathspec-from-file")
LARGAS_DE_COMMIT = tuple(COMMIT_EFECTO) + COMMIT_NEUTRAS + COMMIT_CON_VALOR + tuple("no-" + n for n in tuple(COMMIT_EFECTO) + COMMIT_NEUTRAS)
CORTAS_DE_COMMIT = {"a": "a", "i": "i", "o": "o", "p": "p", "q": None, "v": None, "s": None, "n": None, "e": None, "z": "ensayo",
                    "h": "ensayo"}
CORTAS_CON_VALOR_DE_COMMIT = "mFCct"
CORTAS_PEGADAS_DE_COMMIT = "Su"
ADD_EFECTO = {"all": "A", "no-ignore-removal": "A", "update": "u", "dry-run": "ensayo", "refresh": "ensayo"}
ADD_ILEGIBLES = ("patch", "interactive", "edit", "intent-to-add", "force", "renormalize", "chmod", "pathspec-from-file",
                 "ignore-removal", "no-all")
LARGAS_DE_ADD = tuple(ADD_EFECTO) + ("verbose", "ignore-errors", "ignore-missing", "sparse", "pathspec-file-nul") + ADD_ILEGIBLES
CORTAS_DE_ADD = {"A": "A", "u": "u", "n": "ensayo", "v": None}
ILEGIBLE, NINGUNO, MODELO = "ilegible", "ninguno", "modelo"
PISTA_DEL_RECIBO = ("Recibo: %s. Para que el guard compare el commit con el recibo, córrelo en una forma que se lea: lo que cambia el "
                    "índice o los archivos, en un comando aparte, y sin -p ni comodines.")
PISTA_DEL_RECIBO_ABIERTO = ("Si esa unidad ya se commiteó a mano sin recibo.py --sellar, su recibo sigue abierto: sale con una ronda nueva "
                            "de /odd-ws:revisar sobre lo que cambió desde ese commit, cuyo recibo pasa a ser el que cuenta.")
COMMIT_EN_EL_REPO = "git commit en el repo %s: %s. Confirmar solo si es deliberado y autorizado."
ADEMAS = "Además, %s."
SIN_PLAZO_PARA_EL_RECIBO = ("Además, no se pudo comprobar dentro del plazo si lo que entra al commit es lo que revisó un recibo "
                            "abierto.")
SIN_PLAZO_CON_RECIBO = ("git commit con %s: no se pudo comprobar dentro del plazo si lo que entra es lo que se revisó. Confirmar solo "
                        "si es deliberado y autorizado; si no, vuelve a correrlo cuando la máquina esté menos cargada.")
SIN_PLAZO_ANOTADO = "el plazo se venció antes de comparar el commit con %s; el guard preguntó"
RUTA_DEL_COMMIT_ILEGIBLE = "una ruta del commit que no se puede leer o que está fuera del repo"
RUTA_DEL_ADD_ILEGIBLE = "git add de una ruta que no se puede leer o que está fuera del repo"
TRAS_UNA_SUSTITUCION = "lo que sigue a una sustitución anidada, que puede no dar ninguna palabra o dar varias"
SUSTITUCION_SIN_COMILLAS = "una sustitución sin comillas, que puede no dar ninguna palabra o dar varias"
INCLUYE_SIN_RUTAS = "-i sin rutas"
ENTRA_AL_REPO = re.compile(r"(?i)\b(?:add|stage|commit)\b")
ESTADO_DEL_ARBOL = ("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", "--ignore-submodules=all")
SECRETO_EN_EL_REPO = ("lo que entra al repo «%s» trae lo que no debe salir de tu máquina: %s. Confirmar solo si es deliberado y "
                      "autorizado; si no, déjalo fuera: súmalo al .gitignore o sácalo del stage con `git restore --staged <archivo>`.")
POR_SU_NOMBRE = "%s (su nombre es de un archivo de secretos)"
CON_SU_CLAVE = "%s (tiene una clave privada pegada)"
SIN_REVISAR_EN_EL_REPO = ("el plazo no alcanzó para revisar %s al repo «%s» por una clave privada pegada. Confirmar solo si sabes que no "
                          "hay ninguna.")
SIN_REVISAR_ANOTADO = "el plazo se venció con %s sin revisar en el repo «%s»; el guard preguntó"
SIN_REVISAR_CON_GUARDS = ("el plazo no alcanzó para revisar %s al repo «%s» por una clave privada pegada ni contra tus guards de "
                          "contenido. Confirmar solo si sabes que no hay ninguna clave ni nada que ellos frenarían.")
GUARD_PROPIO = ("lo que entra al repo «%s» cae en tu guard %s (%s): %s. Confirmar solo si es deliberado y autorizado; si no, déjalo "
                "fuera: súmalo al .gitignore o sácalo del stage con `git restore --staged <archivo>`.")
GUARDS_ROTOS = ("tus guards de " + convencion.GUARDS + " no se pueden leer (%s), así que lo que entra al repo «%s» no se revisó contra "
                "ellos. Confirmar solo si sabes que no entra nada que ellos frenarían.")
GUARDS_ROTOS_ANOTADO = "tus guards de " + convencion.GUARDS + " no se pueden leer (%s); el guard preguntó"
ARCHIVO_PROBABLE = re.compile(r"(?i)\.json$|key|secret|cred|token|account|private|firebase|cert")
TEMPORALES =("TMPDIR", "TMP", "TEMP")
RUTA_TEMPORAL_SH = re.compile(r"^\$(?:\{(\w+)\}|(\w+))(/[^$`]*)?$")
RUTA_TEMPORAL_PS = re.compile(r"(?i)^\$(?:\{env:(\w+)\}|env:(\w+))(/[^$`]*)?$")
LECTURA_TEMPORAL = re.compile(r"\$(?:\{(?:TMPDIR|TMP|TEMP)\}|(?:TMPDIR|TMP|TEMP)(?!\w))")
CAMBIA_UNA_VARIABLE = re.compile(r"(?<![\w./-])(?:source|\.|eval|trap|command|builtin|enable|export|declare|typeset|local|readonly|"
                                 r"read|printf|mapfile|readarray|getopts|let|unset|alias|wait|coproc)(?![\w./-])")
MKTEMP = re.compile(r"\s*([a-z][a-z0-9_]*)=(\"?)\$\(\s*mktemp((?:[ \t]+(?:-[dqtu]+|--(?:directory|quiet|dry-run)))*)[ \t]*\)\2"
                    r"[ \t]*(?:;|&&|\|\||\r?\n)")
CARPETA_DE_MKTEMP = "/tmp.XXXXXXXXXX"
ENLAZA = re.compile(r"(?<![\w./-])(?:(?:/[\w.-]+)*/)?(?i:ln|link|mklink|fsutil|subst|junction|symboliclink|hardlink|mount|bindfs)"
                    r"(?i:\.exe)?(?![\w./-])|\bos\.(?:sym)?link\b|(?<![\w-])--(?:link|symbolic-link|link-dest)\b"
                    r"|(?<![\w./-])(?:(?:/[\w.-]+)*/)?cp(?:\.exe)?(?![\w./-])[^;&|\r\n]*?\s-[a-zA-Z]*[ls]")
CAMBIA_EN_ZSH = re.compile(r"(?<![\w./-])(?:emulate|fc|autoload|zmodload|print|vared|zparseopts|zstyle|sysread|strftime|zstat|getln|"
                           r"integer|float)(?![\w./-])")
FRASE_O_ESCAPE = re.compile(r"\\.|\$'(?:[^'\\]|\\.)*'|'[^']*'|\"(?:[^\"\\]|\\.)*\"", re.S)
ESPECIALES_DE_ZSH = ("argv", "status", "pipestatus", "match", "mbegin", "mend", "reply", "psvar", "path", "fpath", "cdpath", "manpath",
                     "module_path", "mailpath", "fignore", "histchars", "prompt", "watch", "signals", "zsh_eval_context",
                     "zsh_scheduled_events", "options", "commands", "functions", "functions_source", "builtins", "reswords", "patchars",
                     "aliases", "galiases", "saliases", "parameters", "modules", "dirstack", "history", "historywords", "jobdirs",
                     "jobtexts", "jobstates", "nameddirs", "userdirs", "usergroups", "funcstack", "functrace", "funcfiletrace",
                     "funcsourcetrace", "widgets", "keymaps", "errnos", "sysparams", "termcap", "terminfo", "mapfile", "epochtime",
                     "langinfo", "zle_highlight")
CORTE_DE_COMANDO = re.compile(r"&&|\|\||[;&|(){}]")
INCIERTO_EN_EL_COMANDO = re.compile(r"[`$'\"\\#<]")
PREFIJO_INCIERTO = re.compile(r"[`$'\"\\#]|<<|\(\(")
GIT_DEL_MENSAJE = re.compile(r"(?i)(?:\S*/)?git(?:\.exe)?")
GLOBALES_DEL_MENSAJE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source")
DELIMITADOR_DEL_MENSAJE = re.compile(r"<<-?\s*(?:(['\"])\w+\1|\w+)")
MENSAJE_POR_STDIN =re.compile(r"-[A-Za-z]*F-|--file=-")
OPCION_DE_MENSAJE = re.compile(r"-[A-Za-z]*F|--file")
RELEE_EL_MENSAJE = re.compile(r"(?i)`|[$<>]\(|(?<![\w.-])(?:bash|sh|zsh|dash|ksh|fish|pwsh|powershell|cmd|eval|iex|invoke-expression|wsl|"
                              r"start-process|source|exec|xargs|parallel|watch|env|python[\d.]*|py|node|perl|ruby)(?:\.exe)?(?![\w.-])"
                              r"|(?:^|[;&|(\r\n])\s*\.\s")
PasoDeGit = namedtuple("PasoDeGit", "carpeta propias malas sub args ilegible incierto variables")
CommitLeido = namedtuple("CommitLeido", "todo incluye solo amend rutas")
AddLeido = namedtuple("AddLeido", "todo rastreado rutas")
NotaDelRecibo = namedtuple("NotaDelRecibo", "repo porque detalle")

_LIMITE = None
_DIFERIDAS = None


class _SinTiempo(Exception):
    pass


class PalabraOpaca(str):
    pass


class Sustitucion(PalabraOpaca):
    pass


class Palabra(str):
    def __new__(cls, texto, valor, escape, alturas=(0, ())):
        palabra = str.__new__(cls, texto)
        palabra.valor, palabra.escape, palabra.alturas = valor, escape, alturas
        return palabra


def _sin_escapes(texto, escape):
    if escape == "`":
        return re.sub(r"`(.)", lambda m: ESCAPES_PS.get(m.group(1), m.group(1)), texto, flags=re.DOTALL)
    return re.sub(r"\\(.)", r"\1", texto, flags=re.DOTALL)


def _valor(t, citado, limpiar):
    if citado:
        return getattr(t, "valor", t)
    limpio = limpiar(t)
    if not isinstance(t, Palabra):
        return limpio
    return t.valor if limpio == t else _sin_escapes(limpio, t.escape)


def _vigente():
    if _LIMITE is not None and time.monotonic() > _LIMITE:
        raise _SinTiempo()


class Segmentos:
    def __init__(self, texto, dialecto=None):
        self.segmentos, self.barras_sueltas, self.ilegibles = [], [], []
        self.ambiguo = AMBIGUO.search(texto) is not None
        self.sin_cerrar = self.trago = self._ilegible = False
        self._tokens, self._actual, self._valor, self._sueltas, self._alturas, self._pila = [], [], [], [], [], []
        self._altura = 0
        self._en_token = self._citado = self._tras_tubo = self._suelta = False
        self._escape = None if dialecto is None else "`" if dialecto == POWERSHELL else "\\"
        if self._escape is None:
            self._leer(texto)
        else:
            self._leer_con_escapes(texto)

    def _token(self):
        if self._en_token:
            texto = "".join(self._actual)
            if self._escape is not None:
                texto = Palabra(texto, "".join(self._valor), self._escape, (self._altura, tuple(self._alturas)))
            self._tokens.append((texto, self._citado))
            self._sueltas.append(self._suelta)
        self._actual, self._valor, self._alturas, self._altura = [], [], [], len(self._pila)
        self._en_token = self._citado = self._suelta = False

    def _poner(self, texto, valor=None):
        self._actual.append(texto)
        self._valor.append(texto if valor is None else valor)
        self._en_token = True

    def _cerrar(self, tubo):
        _vigente()
        self._token()
        if self._tokens:
            self.segmentos.append((self._tokens, self._tras_tubo))
            self.barras_sueltas.append(self._sueltas)
            self.ilegibles.append(self._ilegible)
            self._ilegible = False
            self._tokens, self._sueltas = [], []
            self._tras_tubo = tubo
        else:
            self._tras_tubo = self._tras_tubo or tubo

    def _leer(self, texto):
        comilla, i, n = None, 0, len(texto)
        while i < n:
            c = texto[i]
            sig = texto[i + 1] if i + 1 < n else ""
            if comilla:
                if c == comilla:
                    comilla = None
                else:
                    self._actual.append(c)
                i += 1
            elif c in "'\"":
                comilla, self._en_token, self._citado = c, True, True
                i += 1
            elif c in "\\`" and sig in ("\n", "\r"):
                self._token()
                i += 2
                if sig == "\r" and i < n and texto[i] == "\n":
                    i += 1
            elif c in "\\`" and sig and sig in ";|&":
                self._actual += [c, sig]
                self._en_token = True
                i += 2
            elif c in FIN_DE_PALABRA:
                i = self._separar(texto, i)
            else:
                self._actual.append(c)
                self._en_token = True
                self._suelta = self._suelta or c == "\\"
                i += 1
        if comilla:
            self.ambiguo = self.sin_cerrar = True
        self._cerrar(False)

    def _separar(self, texto, i):
        c, sig = texto[i], texto[i + 1:i + 2]
        if c in " \t":
            self._token()
            return i + 1
        if c in ";\n\r":
            self._cerrar(False)
            return i + 1
        if c == "|":
            self._cerrar(sig != "|")
            return i + 2 if sig == "|" else i + 1
        if texto[i - 1:i] == ">" or sig == ">":
            self._poner(c)
            return i + 1
        self._cerrar(False)
        return i + 2 if sig == "&" else i + 1

    def _leer_con_escapes(self, texto):
        powershell = self._escape == "`"
        simples, dobles = (SIMPLES_PS, DOBLES_PS) if powershell else ("'", '"')
        comilla, i, n = None, 0, len(texto)
        while i < n:
            c = texto[i]
            sig = texto[i + 1] if i + 1 < n else ""
            if comilla == "'":
                if c not in simples:
                    self._poner(c)
                elif powershell and sig and sig in simples:
                    self._poner(sig)
                    i += 1
                else:
                    comilla = None
                i += 1
            elif comilla == "$'":
                if c == "\\" and sig:
                    self._ilegible = self._ilegible or sig in ESCAPE_NUMERICO
                    self._poner(ESCAPES_ANSI_C.get(sig, c + sig))
                    i += 2
                    continue
                if c == "'":
                    comilla = None
                else:
                    self._poner(c)
                i += 1
            elif comilla == '"':
                if c == self._escape and sig:
                    i = self._escapado_entre_dobles(texto, i)
                elif c in dobles and powershell and sig and sig in dobles:
                    self._poner(sig)
                    i += 2
                elif c in dobles:
                    comilla, i = None, i + 1
                else:
                    self._poner(c)
                    i += 1
            elif c == self._escape and sig:
                i = self._escapado(texto, i)
            elif not powershell and c == "`" and sig and sig in "\r\n;|&":
                self.trago = self.trago or sig in "\r\n"
                self._ilegible = self._ilegible or self.trago
                self._marcar(c)
                if sig in "\r\n":
                    self._token()
                    i += 3 if texto.startswith("\r\n", i + 1) else 2
                else:
                    self._poner(c + sig)
                    i += 2
            elif not powershell and c == "$" and sig and sig in "'\"":
                comilla, self._en_token, self._citado = "$'" if sig == "'" else '"', True, True
                i += 2
            elif c in simples or c in dobles:
                comilla, self._en_token, self._citado = "'" if c in simples else '"', True, True
                i += 1
            elif c in FIN_DE_PALABRA:
                i = self._separar(texto, i)
            else:
                i = self._suelto(texto, i, powershell)
        if comilla:
            self.ambiguo = self.sin_cerrar = True
        self._cerrar(False)

    def _suelto(self, texto, i, powershell):
        c, sig = texto[i], texto[i + 1:i + 2]
        if sig == "(" and (c == "$" or (powershell and c == "@")):
            self._poner(c + sig)
            self._marcar("A")
            return i + 2
        if c in "()" or (c == "`" and not powershell):
            self._marcar("A" if powershell and c == "(" else c)
        self._poner(c)
        return i + 1

    def _marcar(self, c):
        pila = self._pila
        if c == ")":
            if pila[-1:] == ["("]:
                pila.pop()
        elif c == "`" and "`" in pila:
            del pila[len(pila) - 1 - pila[::-1].index("`"):]
        elif c != "(" or pila:
            pila.append("`" if c == "`" else "(")
        self._alturas.append(len(pila))

    def _escapado(self, texto, i):
        c, sig = texto[i], texto[i + 1]
        if sig in "\r\n":
            fin = i + 3 if texto.startswith("\r\n", i + 1) else i + 2
            if c == "`":
                self._token()
            return fin
        valor = sig
        if c == "`":
            self._ilegible = self._ilegible or (sig == "u" and texto.startswith("{", i + 2))
            valor = ESCAPES_PS.get(sig, sig)
        suelto = valor == sig and ESCAPADO_SUELTO.match(sig)
        self._poner(sig if suelto else c + sig, valor)
        return i + 2

    def _escapado_entre_dobles(self, texto, i):
        sig = texto[i + 1]
        if self._escape == "`":
            self._ilegible = self._ilegible or (sig == "u" and texto.startswith("{", i + 2))
            self._poner(ESCAPES_PS.get(sig, sig))
            return i + 2
        if sig in SE_ESCAPA_EN_DOBLES:
            self._poner(sig)
            return i + 2
        if sig in "\r\n":
            return i + 3 if texto.startswith("\r\n", i + 1) else i + 2
        self._poner("\\")
        return i + 1


def _palabra(token):
    return EXE.sub("", BARRA.split(PREFIJO_COMANDO.sub("", token))[-1])


def _es_comando(token, palabras):
    return _palabra(token).lower() in palabras


def _opcion_forzada(token):
    if not token.startswith("--"):
        return False
    nombre = token[2:].split("=", 1)[0].lower()
    return nombre != "" and any(opcion.startswith(nombre) for opcion in PUSH_FORZADAS)


def _push(argumentos):
    limpio = PEGADA.sub("", REDIRECCION.sub(" ", argumentos))
    tokens = [t for t in ESPACIOS.split(limpio) if t]
    posicionales, forzado = [], False
    k = 0
    while k < len(tokens):
        t = tokens[k]
        k += 1
        if _opcion_forzada(t):
            forzado = True
            continue
        if PUSH_CON_VALOR.match(t):
            k += 1
            continue
        if CORTA.match(t):
            o = t.find("o", 1)
            letras = t[1:o] if o >= 1 else t[1:]
            if "f" in letras.lower():
                forzado = True
            if o == len(t) - 1:
                k += 1
            continue
        if t.startswith("-"):
            continue
        posicionales.append(t)
    return posicionales, forzado


def _push_forzado(texto):
    for m in PUSHES.finditer(CONTINUACION.sub(" ", texto)):
        _vigente()
        posicionales, forzado = _push(m.group(1))
        if forzado or any(ref.startswith("+") for ref in posicionales[1:]):
            return PUSH_FORZADO
    return None


def _bajo_scratch(pieza, scratch, casa, barra_separa, suelta):
    if PROHIBIDOS.search(pieza):
        return False
    posix = rutas.PLATAFORMA != "win32"
    if not barra_separa and "\\" in pieza and (posix or suelta):
        return False
    ruta = pieza.replace("\\", "/")
    m = TILDE.match(ruta)
    if m:
        if not casa:
            return False
        ruta = casa.replace("\\", "/").rstrip("/") + "/" + m.group(1)
    if posix:
        if not ruta.startswith("/"):
            return False
        raiz, resto = "/", ruta
    else:
        m = UNIDAD.match(ruta)
        if m:
            unidad, resto = m.group(1), m.group(2)
        else:
            m = GIT_BASH.match(ruta)
            if not m:
                return False
            unidad, resto = m.group(1), m.group(3) or ""
        raiz = unidad + ":/"
    pila = []
    for parte in resto.split("/"):
        if parte in ("", "."):
            continue
        if parte == "..":
            if posix:
                pila.append(parte)
            elif pila:
                pila.pop()
            continue
        if PUNTOS.match(parte) or (parte.startswith(".") and "*" in parte):
            return False
        pila.append(parte)
    destino = config_loader.canonica(raiz + "/".join(pila))
    return destino != scratch and config_loader._dentro(destino, scratch)


def _la_ignora_git(carpeta):
    import subprocess

    from odd_ws.comun import entorno_git

    padre, nombre = os.path.split(carpeta)
    existe = os.path.lexists(carpeta)
    if existe and (nombre not in os.listdir(padre) or os.path.lexists(os.path.join(carpeta, ".git"))):
        return False
    r = subprocess.run(["git", "-C", padre, "check-ignore", "-q", "--", nombre if existe else nombre + "/"], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=PLAZO_DE_CHECK_IGNORE, env=entorno_git())
    return r.returncode == 0


def _regenerable(pieza, carpetas, barra_separa):
    ruta = posixpath.normpath(pieza.replace("\\", "/"))
    if posixpath.basename(ruta) not in REGENERABLES or PROHIBIDOS.search(ruta) or "*" in ruta or (not barra_separa and "\\" in pieza):
        return False
    carpetas = dict.fromkeys(carpetas())
    if not all(carpeta and os.path.isdir(carpeta) for carpeta in carpetas):
        return False
    destinos = [rutas.resolver(ruta, carpeta, lambda _: None, logica=True) for carpeta in carpetas]
    if None in destinos:
        return False
    existen = [destino for destino in destinos if os.path.lexists(destino)]
    return all(map(_la_ignora_git, existen)) if existen else any(map(_la_ignora_git, destinos))


def _solo_destinos(segmentos, palabras, permite, powershell=False):
    if segmentos.ambiguo:
        return False
    hallado = False
    for (tokens, tras_tubo), sueltas in zip(segmentos.segmentos, segmentos.barras_sueltas):
        indice = next((k for k, (t, _) in enumerate(tokens) if _es_comando(t, palabras)), -1)
        if indice < 0:
            continue
        hallado = True
        if indice != 0 or tras_tubo:
            return False
        barra_separa = powershell or _palabra(tokens[0][0]).lower() in SOLO_DE_POWERSHELL
        destinos, fin_de_opciones, k = 0, False, 1
        while k < len(tokens):
            t, citado = tokens[k]
            suelta = sueltas[k]
            if not citado and REDIRIGE.match(t):
                k += 2 if REDIRIGE_SOLA.match(t) else 1
                continue
            valor = None
            if not fin_de_opciones and t.startswith("-"):
                m = RUTA_PEGADA.match(t)
                if t == "--":
                    fin_de_opciones = True
                    k += 1
                    continue
                if m:
                    valor = m.group(2)
                    k += 1
                elif RUTA_SUELTA.match(t):
                    valor, suelta = (tokens[k + 1][0], sueltas[k + 1]) if k + 1 < len(tokens) else (None, False)
                    k += 2
                elif PS_CON_VALOR.match(t):
                    k += 2
                    continue
                else:
                    k += 1
                    continue
            else:
                valor = t
                k += 1
            if valor is None:
                continue
            for pieza in valor.split(","):
                if pieza == "":
                    continue
                if not permite(pieza, barra_separa, suelta):
                    return False
                destinos += 1
        if destinos == 0:
            return False
    return hallado


def _recursiva(token, estilo_cmd):
    token = CIERRES.sub("", token)
    if estilo_cmd and SWITCH_S.match(token):
        return True
    return RECURSIVA.match(token) is not None


def _borrado_recursivo(segmentos):
    for tokens, tras_tubo in segmentos.segmentos:
        _vigente()
        posicion, envuelto = True, False
        for k, (t, citado) in enumerate(tokens):
            suelto = not citado
            if suelto and ABRIDORES.match(t):
                posicion = True
                continue
            if suelto and posicion and t == ".":
                continue
            abre = suelto and ABRE.match(t) is not None
            candidato = t[1:] if t.startswith("%") else t
            m = PEGADO.search(t) if suelto else None
            if m:
                candidato, abre = m.group(1), True
            if (posicion or abre or envuelto) and _es_comando(candidato, BORRAN):
                estilo = ESTILO_CMD.match(_palabra(candidato)) is not None
                if any(_recursiva(tokens[j][0], estilo) for j in range(k + 1, len(tokens))):
                    return True
                if tras_tubo and any(_recursiva(u, estilo) for toks, _ in segmentos.segmentos for u, _ in toks):
                    return True
            if (posicion or envuelto) and PALABRA_GIT.match(t):
                posicion = envuelto = False
                continue
            if ENVOLTORIO.match(t):
                posicion = envuelto = True
                continue
            if posicion and ASIGNACION.match(t):
                continue
            posicion = False
    return False


def _heredocs_de_la_linea(texto, m, desde):
    vistos, previo = [], desde
    for o in OPERADOR_DE_HEREDOC.finditer(texto, desde, m.end()):
        if "\n" in texto[previo:o.start()]:
            vistos = []
        previo = o.end()
        if o.group(2) or o.group(3):
            vistos.append(o)
    if any(o.start() == m.start() for o in vistos):
        return [(o.group(2) or o.group(3), bool(o.group(2)), o.start(), o.end()) for o in vistos]
    if texto.count("<<", texto.rfind("\n", 0, m.start()) + 1, m.end()) > 1:
        return None
    comilla = texto[m.start(1) - 1]
    return [(m.group(1), comilla in "'\"" and texto[m.end(1):m.end(1) + 1] == comilla, m.start(), m.end(1))]


def _fin_del_cuerpo(texto, m, banderas=0, desde=0):
    heredocs = _heredocs_de_la_linea(texto, m, desde)
    if heredocs is None or (len(heredocs) > 1 and not all(citado for _, citado, _, _ in heredocs)):
        return None, False, False, []
    fin, inerte = m.end() - 1, True
    for delimitador, citado, inicio, _ in heredocs:
        cierre = re.compile(r"\n\s*" + re.escape(delimitador), banderas).search(texto, fin)
        if cierre is None:
            return None, False, False, []
        cuerpo = texto[fin + 1:cierre.start()]
        if not citado and CONTINUACION.search(cuerpo):
            return None, False, False, []
        inerte = inerte and (citado or not CORRE_EN_EL_CUERPO.search(cuerpo))
        tabs = "\t*" if texto.startswith("<<-", inicio) else ""
        exacto = re.compile(r"%s%s\r?(?:\n|$)" % (tabs, re.escape(delimitador))).match(texto, texto.rfind("\n", 0, cierre.end()) + 1)
        fin = cierre.end()
        if exacto is None:
            break
    tapar = [(inicio, final) for _, _, inicio, final in heredocs if inicio != m.start()]
    return fin, inerte, exacto is not None, tapar


def _tapado(texto, desde, hasta, tapar):
    partes = []
    for inicio, fin in tapar:
        if desde <= inicio and fin <= hasta:
            partes.append(texto[desde:inicio] + " ")
            desde = fin
    return "".join(partes) + texto[desde:hasta]


def _fin_de_la_sustitucion(texto, i):
    pila, j = (["`"], i + 1) if texto[i] == "`" else (["("], i + 2)
    while pila:
        if j >= len(texto):
            return None
        c, cima = texto[j], pila[-1]
        if c == "\\":
            j += 1
        elif cima == "`":
            if c == "`":
                pila.pop()
        elif c == "`":
            pila.append(c)
        elif texto.startswith("$(", j):
            pila.append("(")
            j += 1
        elif cima == '"':
            if c == '"':
                pila.pop()
        elif c == '"':
            pila.append(c)
        elif c == "'":
            j = texto.find("'", j + 1)
            if j < 0:
                return None
        elif c == "(":
            pila.append(c)
        elif c == ")":
            pila.pop()
        j += 1
    return j


def _sustituciones_del_cuerpo(cuerpo):
    partes, i = [], 0
    while True:
        m = ABRE_SUSTITUCION.search(cuerpo, i)
        if m is None:
            return partes
        i = m.end()
        if m.group().startswith("\\"):
            continue
        _vigente()
        fin = _fin_de_la_sustitucion(cuerpo, m.start())
        if fin is None or SUSTITUCION_INCIERTA.search(cuerpo, m.start(), fin):
            return None
        partes.append(cuerpo[m.start():fin])
        i = fin


def _es_operador(comando, m, desde):
    if COMENTARIO_ANTES.search(comando, comando.rfind("\n", 0, m.start()) + 1, m.start()):
        return False
    for o in OPERADOR_DE_HEREDOC.finditer(comando, desde):
        if o.start() >= m.start():
            return o.start() == m.start() and bool(o.group(2) or o.group(3))
    return False


def _cuerpo_de_datos(comando, m, desde):
    return (RELEE_EL_MENSAJE.search(comando[desde:m.start()]) is None and SOLO_REDIRECCIONES.fullmatch(m.group(2)) is not None
            and _es_operador(comando, m, desde))


def _base(comando):
    m = HEREDOC_ABRE.match(comando)
    if m is not None and ALIMENTA_SHELL.search(m.group(1)) is not None:
        return comando
    salida, i, j = [], 0, 0
    while True:
        m = HEREDOC_LINEA.search(comando, j)
        fin, inerte, exacto, tapar = _fin_del_cuerpo(comando, m, re.I, i) if m else (None, False, False, [])
        if m is not None and m.group(2) and (fin is None or not _cuerpo_de_datos(comando, m, i)):
            j = m.start() + 1
            continue
        if fin is None:
            break
        if inerte:
            salida.append(_tapado(comando, i, m.start(), tapar) + " " + _tapado(comando, m.start(2), m.end(2), tapar))
        else:
            cierre = comando.rfind("\n", 0, fin)
            sustituciones = _sustituciones_del_cuerpo(comando[m.end():cierre]) if _cuerpo_de_datos(comando, m, i) else None
            salida.append(comando[i:fin] if sustituciones is None
                          else comando[i:m.end()] + "\n".join(sustituciones) + comando[cierre:fin])
        i = j = fin
        if not exacto:
            break
    return "".join(salida) + comando[i:]


def _sin_escapes_de_powershell(texto, comillas=True):
    salida, i, n, dentro = [], 0, len(texto), None
    while i < n:
        _vigente()
        c = texto[i]
        if dentro == "'":
            salida.append(c)
            dentro = None if c in SIMPLES_PS else dentro
            i += 1
            continue
        if c == "`" and i + 1 < n:
            sig = texto[i + 1]
            salida.append(c + sig if sig in QUEDA_ESCAPADO_PS else sig)
            i += 2
            continue
        m = HERE_STRING.match(texto, i) if comillas and dentro is None and c == "@" else None
        if m:
            cuerpo = m.group(2) if m.group(1) == "'" else _sin_escapes_de_powershell(m.group(2), False)
            salida.append(texto[i:m.start(2)] + cuerpo + texto[m.end(2):m.end()])
            i = m.end()
            continue
        if comillas and c in DOBLES_PS:
            dentro = None if dentro == '"' else '"'
        elif comillas and dentro is None and c in SIMPLES_PS:
            dentro = "'"
        salida.append(c)
        i += 1
    return "".join(salida)


def _codigo_de_shells(texto):
    cuerpos = []

    def apartar(m):
        cuerpos.append(m.group(2))
        return '"\x00%d\x00"' % (len(cuerpos) - 1)

    def devolver(m):
        indice = int(m.group(1))
        return cuerpos[indice] if indice < len(cuerpos) else m.group(0)

    if HERE_STRING_ABRE.search(texto):
        texto = HERE_STRING.sub(apartar, texto)
    salida = []
    for tokens, _ in Segmentos(texto).segmentos:
        for k, (t, citado) in enumerate(tokens):
            m = SHELL.search(TRAS_ABRIDORES.sub("", t)) if k == 0 or not citado else None
            if m:
                nombre = m.group(1).lower()
                codigo = _codigo_del_shell(nombre, tokens[k + 1:])
                if codigo is not None:
                    salida.append((CUERPO_APARTADO.sub(devolver, codigo), nombre in SHELLS_DE_POWERSHELL))
    return salida


def _primero_tras(resto, abre=None, con_valor=None, opciones="-+", abierto=False, sin_codigo=None):
    j = 0
    while j < len(resto):
        t, citado = resto[j]
        suelto = not citado
        if suelto and sin_codigo is not None and sin_codigo.match(t):
            return None
        if suelto and abre is not None and abre.match(t):
            abierto, j = True, j + 1
        elif suelto and con_valor is not None and con_valor.match(t):
            j += 2
        elif suelto and t[:1] in opciones and t[1:]:
            j += 1
        else:
            return t if abierto and citado else None
    return None


def _codigo_del_shell(nombre, resto):
    if nombre in ("bash", "sh", "zsh", "dash"):
        return _primero_tras(resto, OPCION_C, OPCION_CON_VALOR_SH)
    if nombre in ("pwsh", "powershell"):
        return _primero_tras(resto, OPCION_COMMAND, OPCION_CON_VALOR_PS, "-", True, OPCION_SIN_CODIGO_PS)
    if nombre == "cmd":
        return _primero_tras(resto, CMD_C, opciones="/")
    if nombre in ("iex", "invoke-expression"):
        return _primero_tras(resto, OPCION_COMMAND, opciones="", abierto=True)
    if nombre == "eval":
        return _primero_tras(resto, opciones="", abierto=True)
    if nombre == "wsl":
        return _primero_tras(resto, con_valor=OPCION_CON_VALOR_WSL, opciones="-", abierto=True)
    return None


def _sin_cuerpos_de_texto(texto, lee=LEE_EL_HEREDOC, tubo=TUBO_A_SHELL):
    salida, i = [], 0
    while True:
        m = HEREDOC_LINEA.search(texto, i)
        if m is None:
            break
        _vigente()
        fin, inerte, exacto, tapar = _fin_del_cuerpo(texto, m, 0, i)
        if fin is None:
            break
        linea = texto[texto.rfind("\n", 0, m.start()) + 1:m.start()]
        if not inerte or lee.search(linea) or tubo.search(m.group(2)):
            salida.append(texto[i:fin])
        else:
            salida.append(texto[i:m.start()] + " " + _tapado(texto, m.start(2), m.end(2), tapar))
        i = fin
        if not exacto:
            break
    salida.append(texto[i:])
    return "".join(salida)


def _consume_un_mensaje(antes, despues):
    simple = CORTE_DE_COMANDO.split(antes)[-1] + " " + CORTE_DE_COMANDO.split(despues)[0]
    if INCIERTO_EN_EL_COMANDO.search(simple + despues):
        return False
    av = [t for t in simple.split() if not REDIRIGE.match(t)]
    k = 0
    while k < len(av) and ASIGNACION.match(av[k]):
        k += 1
    if k >= len(av) or not GIT_DEL_MENSAJE.fullmatch(av[k]):
        return False
    k += 1
    while k < len(av) and av[k].startswith("-"):
        k += 2 if av[k] in GLOBALES_DEL_MENSAJE else 1
    if k >= len(av) or av[k] not in ("commit", "tag"):
        return False
    resto = av[k + 1:]
    return any(MENSAJE_POR_STDIN.fullmatch(t) or OPCION_DE_MENSAJE.fullmatch(t) and resto[i + 1:i + 2] == ["-"]
               for i, t in enumerate(resto))


def _sin_mensajes_de_git(texto):
    m = HEREDOC_LINEA.search(texto)
    if m is None or PREFIJO_INCIERTO.search(texto, 0, m.start()):
        return texto
    cierre = re.compile(r"(?m)^[ \t]*" + re.escape(m.group(1))).search(texto, m.end())
    if cierre is None or not _consume_un_mensaje(texto[texto.rfind("\n", 0, m.start()) + 1:m.start()], m.group(2)):
        return texto
    delimitador = DELIMITADOR_DEL_MENSAJE.fullmatch(texto, m.start(), m.start(2))
    if delimitador is None or delimitador.group(1) is None and re.search(r"[$`\\]", texto[m.end():cierre.start()]):
        return texto
    sin_mensaje =texto[:m.start()] + " " + m.group(2) + texto[cierre.end():]
    return texto if RELEE_EL_MENSAJE.search(sin_mensaje) else sin_mensaje


def _reglas_de_git(texto):
    scan = SIMPLES.sub(" ", DOBLES.sub(" ", texto))
    if GIT.search(scan) and PUSH.search(scan) and (FORCE_CORTO.search(scan) or any(map(_opcion_forzada, ESPACIOS.split(scan)))):
        return PUSH_FORZADO
    motivo = _push_forzado(SIMPLES.sub(" QARG ", DOBLES.sub(" QARG ", texto)))
    if motivo:
        return motivo
    if GIT.search(scan) and RESET.search(scan) and HARD.search(scan):
        return RESET_HARD
    if GIT.search(scan) and CLEAN.search(scan) and CLEAN_F.search(scan):
        return CLEAN_FORZADO
    return None


def _forzado_por_alias(valor, argumentos=()):
    return _reglas_de_git((valor[1:] if valor.startswith("!") else "git " + valor) + "".join(" " + a for a in argumentos))


def _alias_que_fuerza(codigo):
    alias, pares = {}, {}
    for tokens, _ in Segmentos(codigo).segmentos:
        for t, _ in tokens:
            m = ALIAS_POR_ENTORNO.fullmatch(t)
            if m:
                pares.setdefault(m.group(2), {})[m.group(1)] = m.group(3)
        definiciones = ["%s=%s" % (par["KEY"], par["VALUE"]) for par in pares.values() if len(par) == 2]
        for inicio in _inicios_de_git([(t, citado and not ASIGNACION.match(t)) for t, citado in tokens])[1]:
            av = [str(t) for t in _argv_de_git(tokens, inicio + 1, _fin_de_los_argumentos(tokens, inicio)[0])]
            _, _, sub, i = _globales(av)
            definiciones += [av[j + 1] for j in range(i - 1) if av[j] == "-c"]
            if sub.lower() == "config":
                definiciones += ["%s=%s" % (av[j], av[j + 1]) for j in range(i, len(av) - 1) if NOMBRE_DE_ALIAS.fullmatch(av[j])]
            for m in filter(None, map(ALIAS_DEFINIDO.fullmatch, definiciones)):
                alias[m.group(1).lower()] = m.group(2)
                motivo = _forzado_por_alias(m.group(2))
                if motivo:
                    return motivo
            motivo = _forzado_por_alias(alias[sub.lower()], av[i:]) if sub.lower() in alias else None
            if motivo:
                return motivo
            definiciones = []
    return None


def _capa_1(base, entorno, powershell=False, profundidad=0, carpetas=lambda: [None]):
    _vigente()
    motivo = _reglas_de_git(base if powershell or "<<" not in base else _sin_mensajes_de_git(base))
    if motivo:
        return motivo
    codigo = _sin_cuerpos_de_texto(base) if "<<" in base else base
    con_git = GIT_CITADO.sub(r"\1\2git", codigo)
    motivo = _reglas_de_git(con_git) if con_git != codigo else None
    if motivo:
        return motivo
    motivo = _alias_que_fuerza(codigo) if ALIAS_DE_GIT.search(codigo) else None
    if motivo:
        return motivo
    scan = SIMPLES.sub(" ", DOBLES.sub(" ", base))
    if PARCHE_DE_CODEX.search(scan):
        return PARCHE_POR_LA_SHELL
    carpeta = carpeta_scratch(entorno)
    scratch = config_loader.canonica(carpeta) if carpeta else None
    casa = entorno.get("HOME") or entorno.get("USERPROFILE")
    pista = " (solo pasa si todos los destinos son carpetas regenerables que git ignora, como node_modules o dist, o rutas absolutas literales " \
            "dentro de %s)" % (carpeta.replace("\\", "/") if carpeta else "<temporal>/claude")
    partes = []

    def segmentos():
        if not partes:
            partes.append(Segmentos(base))
        return partes[0]

    def permite(pieza, barra_separa, suelta):
        return (scratch is not None and _bajo_scratch(pieza, scratch, casa, barra_separa, suelta)
                or _regenerable(pieza, carpetas, barra_separa))

    def solo_permitidos(palabras):
        try:
            return _solo_destinos(segmentos(), palabras, permite, powershell)
        except _SinTiempo:
            raise
        except Exception:
            return False

    if RM.search(scan) and BANDERA_R.search(scan) and BANDERA_F.search(scan) and not solo_permitidos(("rm",)):
        return RM_RF + pista
    if REMOVE_ITEM.search(scan) and RECURSE.search(scan) and FORCE_PS.search(scan) and not solo_permitidos(("remove-item", "ri", "del")):
        return REMOVE_ITEM_FORZADO + pista
    if BORRA_PALABRA.search(base) and BORRA_BANDERA.search(base):
        try:
            borra = _borrado_recursivo(segmentos())
        except _SinTiempo:
            raise
        except Exception:
            borra = True
        if borra and not solo_permitidos(BORRAN):
            return BORRADO_RECURSIVO + pista
    if profundidad < MAX_PROFUNDIDAD_SHELL and NOMBRA_SHELL.search(codigo):
        for interno, dialecto in _codigo_de_shells(codigo):
            motivo = _capa_1(interno, entorno, dialecto, profundidad + 1, carpetas)
            if motivo:
                return motivo
    return None


def _al_frente(tokens):
    envuelto, k = False, 0
    while k < len(tokens):
        t, citado = tokens[k]
        if _es_comando(t, RED):
            resto = tokens[k + 1:]
            return (None, None) if len(resto) == 1 and VERSION.search(resto[0][0]) else (_palabra(t), resto)
        if citado and not ASIGNACION.match(t):
            return None, None
        siguiente, citado_siguiente = tokens[k + 1] if k + 1 < len(tokens) else ("", True)
        if VARIABLE_SOLA.search(t) and not citado_siguiente and ASIGNA_PS.search(siguiente):
            k += 2
            continue
        if ENVOLTORIO.match(t):
            if _palabra(t).lower() == "command" and siguiente in ("-v", "-V"):
                return None, None
            envuelto = True
        elif not (ABRIDORES.match(t) or ASIGNACION.match(t) or (envuelto and ARGUMENTO_DE_ENVOLTORIO.match(t))):
            return None, None
        k += 1
    return None, None


def _llamadas_de_red(texto, powershell, profundidad=0):
    _vigente()
    if not MENCIONA_RED.search(texto):
        return
    codigo = _sin_cuerpos_de_texto(texto, LEE_UN_SHELL, TUBO_A_UN_SHELL) if "<<" in texto else texto
    vista = codigo
    if HERE_STRING_ABRE.search(vista):
        vista = HERE_STRING.sub(lambda m: '"' + HERE_STRING_COMILLAS.sub(" ", m.group(2)) + '"', vista)
    segmentos = Segmentos(vista)
    if segmentos.ambiguo:
        yield None, vista
    for tokens, _ in segmentos.segmentos:
        palabra, resto = _al_frente(tokens)
        if palabra:
            yield palabra, resto
    sin_simples = SIMPLES.sub(" ", codigo)
    sustituciones = [m.group(1) for m in SUSTITUYE.finditer(sin_simples)]
    if not powershell:
        sustituciones += [m.group(1) for m in ENTRE_BACKTICKS.finditer(sin_simples)]
    for t in sustituciones:
        if _es_comando(t, RED):
            yield _palabra(t), None
    if profundidad < MAX_PROFUNDIDAD_SHELL and NOMBRA_SHELL.search(codigo):
        for interno, dialecto in _codigo_de_shells(codigo):
            yield from _llamadas_de_red(interno, dialecto, profundidad + 1)


def _llamadas(comando, powershell):
    textos = [comando]
    if powershell and "`" in comando:
        textos.append(_sin_escapes_de_powershell(comando))
    for texto in textos:
        yield from _llamadas_de_red(texto, powershell)


def _red(comando, powershell):
    return next((palabra for palabra, _ in _llamadas(comando, powershell) if palabra), None)


class Protegidos:
    def __init__(self, config=None, rota=None):
        self.config = config
        self.rota = rota
        self.arboles = []
        for clave, repo in ((config or {}).get("repos") or {}).items():
            if repo.get("agent_readonly") is True:
                for ruta in [repo["path"], *repo.get("worktrees", [])]:
                    self.arboles.append((config_loader.canonica(ruta), clave))
        self.activa = rota is not None or bool(self.arboles)
        self._carpetas, self._menciones, self._reales = {}, {}, {}

    @classmethod
    def de_instancia(cls, raiz):
        try:
            return cls(config_loader.cargar(raiz))
        except config_loader.ConfigRota as error:
            return cls(None, str(error))
        except Exception as error:
            return cls(None, "%s: %s" % (type(error).__name__, error))

    def _canonica(self, ruta):
        ruta = PREFIJO_LARGO.sub("", ruta)
        if rutas.PLATAFORMA == "win32" and ruta.startswith("//"):
            return os.path.normcase(ruta)
        if DOS_PUNTOS.search(ruta):
            if ruta not in self._reales:
                self._reales[ruta] = config_loader.canonica(ruta)
            return self._reales[ruta]
        pendientes, actual = [], ruta
        while actual not in self._reales:
            _vigente()
            padre, nombre = posixpath.split(actual)
            if rutas.UNIDAD_SOLA.fullmatch(padre):
                padre += "/"
            if not nombre or padre == actual or _existe(actual):
                self._reales[actual] = config_loader.canonica(actual)
                break
            pendientes.append((actual, nombre))
            actual = padre
        canonica = self._reales[actual]
        for camino, nombre in reversed(pendientes):
            canonica = os.path.join(canonica, rutas.plegar(os.path.normcase(nombre)))
            self._reales[camino] = canonica
        return self._reales[ruta]

    def _carpeta(self, ruta):
        if ruta is None:
            return None
        if ruta not in self._carpetas:
            _vigente()
            c = self._canonica(ruta)
            self._carpetas[ruta] = next((clave for arbol, clave in self.arboles if _bajo(c, arbol) or _bajo(arbol, c)), None)
        return self._carpetas[ruta]

    def _clave(self, ruta, base, logica):
        clave = self._carpeta(rutas.ubicar(ruta, base))
        if clave is None and logica:
            clave = self._carpeta(rutas.ubicar(ruta, base, logica=True))
        return clave

    def _toca(self, texto, cwd, base, variable, logica=False):
        if not texto or len(texto) > MAX_RUTA or NO_ES_RUTA.search(texto):
            return None
        expandida, prefijo = rutas.expandir(texto.strip(), cwd, variable)
        if expandida is None:
            return self._clave(prefijo, base, logica) if prefijo else None
        if rutas.ubicar(expandida, base) is None:
            return None
        clave = self._clave(expandida, base, logica)
        if clave is None:
            prefijo = rutas.antes_del_comodin(expandida)
            if prefijo is not None:
                clave = self._clave(prefijo, base, logica)
        return clave

    def del_cwd(self, cwd):
        if self.rota is not None:
            return ROTA
        r = rutas.ubicar(cwd, None) if isinstance(cwd, str) and cwd else None
        if r is None:
            return None
        c = self._canonica(r)
        return next((clave for arbol, clave in self.arboles if _bajo(c, arbol)), None)

    def menciona(self, texto, cwd, variable, profundidad=0):
        if self.rota is not None:
            return ROTA
        llave = (texto, cwd, profundidad, variable)
        if llave not in self._menciones:
            self._menciones[llave] = self._mencion(texto, cwd, variable, profundidad)
        return self._menciones[llave]

    def _mencion(self, texto, cwd, variable, profundidad):
        for candidato in _candidatos(texto):
            clave = self._toca(candidato, cwd, cwd, variable, True)
            if clave is not None:
                return clave
        if profundidad < MAX_PROFUNDIDAD_MENCION and SEPARA.search(texto):
            for vista in _vistas(texto):
                for tokens, _ in vista.segmentos:
                    for t, _ in tokens:
                        _vigente()
                        clave = self.menciona(t, cwd, variable, profundidad + 1)
                        if clave is not None:
                            return clave
        return None

    def compuerta(self, base, segmentos, cwd, variable):
        clave = self.del_cwd(cwd)
        if clave is not None:
            return clave
        for tokens, _ in segmentos.segmentos:
            for t, _ in tokens:
                clave = self.menciona(t, cwd, variable)
                if clave is not None:
                    return clave
        return None

    def propias(self, propias, cwd, variable):
        if self.rota is not None:
            return ROTA, False
        base, clave, absoluta = None, None, False
        for opcion, texto in propias:
            expandida, _ = rutas.expandir(texto.strip(), cwd, variable)
            r = rutas.ubicar(expandida, base) if expandida is not None else None
            if r is not None:
                absoluta = True
            if clave is None:
                clave = self._toca(texto, cwd, base, variable)
            if opcion == "-C":
                base = r
        return clave, absoluta

    def donde(self, clave):
        if clave is ROTA:
            return ("un repo cualquiera, con la configuración de la instancia rota (%s; mientras no se arregle, todo git que no "
                    "sea de lectura pregunta)" % self.rota)
        if clave is not None:
            return "el repo «%s», que el agente solo lee (repos.%s.agent_readonly en workspace.config.json)" % (clave, clave)
        return "una instancia con repos que el agente solo lee (agent_readonly en workspace.config.json)"


def _bajo(ruta, carpeta):
    return ruta == carpeta or ruta.startswith(carpeta if carpeta.endswith(os.sep) else carpeta + os.sep)


def _existe(ruta):
    try:
        os.lstat(ruta)
    except (OSError, ValueError):
        return False
    return True


def _candidatos(texto):
    vistos, salida = set(), []
    for base in (texto, MENCION_CIERRA.sub("", MENCION_ABRE.sub("", texto))):
        piezas = [base] + base.split("=", 1)[1:]
        m = OPCION_PEGADA.match(base)
        if m:
            piezas.append(m.group(1))
        for candidato in [c for pieza in piezas for c in pieza.split(",")] + DELIMITA.split(base):
            _vigente()
            if candidato and candidato not in vistos and (candidato == texto or not SOLO_BARRAS.search(candidato)):
                vistos.add(candidato)
                salida.append(candidato)
    return salida


class _Vista:
    def __init__(self, segmentos, ambiguo):
        self.segmentos, self.ambiguo = segmentos, ambiguo


def _vistas(texto, unir=True):
    segmentos = Segmentos(texto)
    if not unir:
        return [segmentos]
    unidos, cambio = [], False
    for tokens, tubo in segmentos.segmentos:
        nuevos = []
        for t, citado in tokens:
            if nuevos and not nuevos[-1][1] and ESCAPE_FINAL.search(nuevos[-1][0]):
                nuevos[-1] = (nuevos[-1][0][:-1] + " " + t, False)
                cambio = True
            else:
                nuevos.append((t, citado))
        unidos.append((nuevos, tubo))
    return [segmentos, _Vista(unidos, segmentos.ambiguo)] if cambio else [segmentos]


def _pregunta(prot, que, porque, clave):
    return "git %s en %s: %s. Confirmar solo si es deliberado y autorizado." % (que, prot.donde(clave), porque)


def _forma_de_lista(resto, cortas, disparan):
    lista, posicionales, k = False, 0, 0
    while k < len(resto):
        t = resto[k]
        if t == "--":
            posicionales += len(resto) - k - 1
            break
        if t.startswith("--"):
            n = t.split("=", 1)[0]
            if n.lower() not in LARGAS_LISTA:
                return False
            if LISTA_ACTIVA.search(n):
                lista = True
            if LISTA_CON_VALOR.search(n) and "=" not in t:
                k += 1
        elif CORTA_GIT.search(t):
            if not re.search("^-[%s]+$" % cortas, t):
                return False
            if re.search("[%s]" % disparan, t):
                lista = True
        else:
            posicionales += 1
        k += 1
    return posicionales == 0 or lista


def _config_de_lectura(resto):
    lectura = bool(resto) and resto[0] in ("get", "list")
    for t in resto:
        n = t.split("=", 1)[0]
        if CONFIG_LEE.search(n) or n == "-l":
            lectura = True
            continue
        if n == "-e":
            return False
        if n.startswith("--") and len(n) >= 3 and any(w.startswith(n) for w in CONFIG_ESCRIBE):
            return False
    return lectura


def _opcion_mala(sub, resto):
    malas = LARGAS_MALAS + LARGAS_FETCH if sub == "fetch" else LARGAS_MALAS
    for t in resto:
        if t == "--":
            break
        if sub == "fetch" and (":" in t or FETCH_CORTA.search(t) or FETCH_PODA.search(t)):
            return t
        m = LARGA.search(t)
        if m:
            if any(f.lower().startswith(m.group(0).lower()) for f in malas):
                return t
        elif sub == "grep" and GREP_O.search(t):
            return t
    return ""


def _argv_de_git(tokens, desde, hasta):
    av, k = [], desde
    while k < hasta:
        t, citado = tokens[k]
        k += 1
        if not citado:
            if REDIRIGE_GIT.search(t):
                if REDIRIGE_GIT_SOLA.search(t):
                    k += 1
                continue
            t = _valor(t, False, lambda x: CIERRES_GIT.sub("", TRAS_REDIRECCION.sub("", x)))
            if t == "":
                continue
        av.append(getattr(t, "valor", t))
    return av


def _globales(av):
    propias, malas, sub, i = [], [], "", 0
    while i < len(av):
        t = av[i]
        i += 1
        pegada = RUTA_PROPIA_PEGADA.search(t)
        if t == "-C" or RUTA_PROPIA.search(t):
            if i < len(av):
                propias.append((t, av[i]))
            i += 1
        elif pegada:
            propias.append(("--" + pegada.group(1), PalabraOpaca(pegada.group(2)) if isinstance(t, PalabraOpaca) else pegada.group(2)))
        elif t == "-c" or t.lower() == "--config-env":
            malas.append(t)
            i += 1
        elif VERSION.search(t):
            sub = "version"
            break
        elif GLOBAL_INOCUA.search(t):
            pass
        elif t.startswith("-"):
            malas.append(t)
        else:
            sub = t
            break
    return propias, malas, sub, i


def _invocacion(tokens, desde, hasta, ambiente, prot, cwd, variable):
    av = _argv_de_git(tokens, desde, hasta)
    propias, malas, sub, i = _globales(av)
    mala = malas[-1] if malas else ""
    clave, absoluta = prot.propias(propias, cwd, variable)
    if clave is None and (absoluta or ambiente is None):
        return None
    clave = ambiente if clave is None else clave
    if mala:
        return _pregunta(prot, mala, "opción global fuera de la lista (-c, --config-env y --exec-path pueden ejecutar cualquier "
                                     "comando)", clave)
    if not sub:
        return None
    resto = av[i:]
    s = sub.lower()
    a0 = resto[0] if resto else ""
    if s == "branch":
        ok = _forma_de_lista(resto, "arvliq", "vl")
    elif s == "tag":
        ok = _forma_de_lista(resto, "lni0-9", "l")
    elif s == "stash":
        ok = a0 in ("list", "show")
    elif s == "worktree":
        ok = a0 == "list" or (a0 == "add" and not any(WORKTREE_B.search(t) for t in resto))
    elif s == "config":
        ok = _config_de_lectura(resto)
    elif s == "remote":
        r = [t for t in resto if not REMOTE_V.search(t)]
        ok = not r or r[0] in ("show", "get-url")
    elif s == "reflog":
        ok = a0 == "show" or not [t for t in resto if not OPCION.search(t)]
    elif s == "notes":
        ok = a0 in ("", "list", "show")
    else:
        ok = s in GIT_LECTURA
    if ok:
        f = _opcion_mala(s, resto)
        if not f:
            return None
        return _pregunta(prot, "%s %s" % (sub, f), "esa opción escribe o ejecuta", clave)
    porque = "fuera de la lista de git de solo lectura"
    if s in GIT_AUTORIZA:
        porque = "requiere autorización puntual"
    elif (DESCARTA.search(s) or (s == "checkout" and CHECKOUT_DESCARTA.search(" ".join(resto)))
          or (s == "stash" and STASH_DESCARTA.search(a0)) or (s == "worktree" and a0.lower() == "remove")):
        porque = "descarta trabajo sin commitear, sin reflog para recuperarlo"
    elif s in ("checkout", "switch"):
        porque = ("el working tree puede tener trabajo sin commitear; para otra rama, usar un worktree "
                  "(git -C <repo> worktree add <ruta> <rama>)")
    return _pregunta(prot, sub, porque, clave)


def _equipo(segmentos, ambiente, profundidad, texto, clave, prot, cwd, variable, unir):
    if clave is not None and segmentos.ambiguo and MENCIONA_GIT.search(texto):
        return _pregunta(prot, "(comillas escapadas o ambiguas)", "no se puede leer qué git corre",
                         clave if ambiente is None else ambiente)
    datos = []
    for tokens, _ in segmentos.segmentos:
        _vigente()
        inicios, shell, abierto, envuelto, riesgo, une = [], False, False, False, "", unir
        for k, (t, citado) in enumerate(tokens):
            if GIT_TOKEN.search(t) and (not inicios or abierto or (not citado and ABRE_GIT.search(t))):
                inicios.append(k)
            else:
                if ambiente is None and not (citado and inicios and ESPACIO.search(t)):
                    ambiente = prot.menciona(t, cwd, variable)
                if k == 0 or envuelto:
                    tv = ABRIDORES_INICIO.sub("", t) if k == 0 else t
                    siguiente = tokens[k + 1][0] if k + 1 < len(tokens) else ""
                    if ((VARIABLE_SOLA.search(tv) and (envuelto or profundidad > 0))
                            or (SUSTITUCION.search(tv) and siguiente != "" and not OPERADOR.search(siguiente))):
                        riesgo = "(un comando en una variable o una sustitución)"
            if k == 0 and ALIAS.search(t) and any(MENCIONA_GIT.search(x) for x, _ in tokens):
                riesgo = "(un alias hacia git)"
            if not citado and SHELL.search(t):
                shell = True
                une = SHELL_UNE.search(t) is not None
            abierto = not citado and ABRE_AL_FINAL.search(t) is not None
            envuelto = not citado and ENVOLTORIO.search(t) is not None
        datos.append((tokens, inicios, shell, riesgo, une))
    for tokens, inicios, shell, riesgo, une in datos:
        if ambiente is not None and riesgo:
            return _pregunta(prot, riesgo, "no se puede leer si es git ni qué hace", ambiente)
        if profundidad < 2:
            for t, citado in tokens:
                if citado and (shell or CODIGO.search(t)):
                    for vista in _vistas(t, une):
                        motivo = _equipo(vista, ambiente, profundidad + 1, t, clave, prot, cwd, variable, une)
                        if motivo:
                            return motivo
        for i, inicio in enumerate(inicios):
            fin = inicios[i + 1] if i + 1 < len(inicios) else len(tokens)
            motivo = _invocacion(tokens, inicio + 1, fin, ambiente, prot, cwd, variable)
            if motivo:
                return motivo
    return None


def _compuerta(comando, base, cwd, variable, prot, unir):
    texto = comando if HEREDOC_A_SHELL.search(comando) else base
    if HERE_STRING_ABRE.search(texto):
        texto = HERE_STRING.sub(lambda m: '"' + HERE_STRING_COMILLAS.sub(" ", m.group(2)).replace("\\", "/") + '"', texto)
    vistas = _vistas(texto, unir)
    return texto, vistas, next((c for c in (prot.compuerta(base, vista, cwd, variable) for vista in vistas) if c is not None), None)


def _capa_2(comando, base, cwd, variable, prot, unir):
    texto, vistas, clave = _compuerta(comando, base, cwd, variable, prot, unir)
    if clave is not None and GIT_VARIABLE.search(base):
        return _pregunta(prot, "(con una variable GIT_* que equivale a -c o nombra un programa)", "puede ejecutar cualquier comando",
                         clave)
    try:
        for vista in vistas:
            motivo = _equipo(vista, prot.del_cwd(cwd), 0, texto, clave, prot, cwd, variable, unir)
            if motivo:
                return motivo
        return None
    except _SinTiempo:
        raise
    except Exception as error:
        return _pregunta(prot, "(el guard falló al leerlo)", "error interno: %s" % error, clave)


def analizar(comando, cwd=None, entorno=None, protegidos=None, herramienta=None):
    entorno = os.environ if entorno is None else entorno
    if os.name == "nt":
        entorno = {k.upper(): v for k, v in entorno.items()}
    base = _base(comando)
    powershell = herramienta in ("PowerShell", POWERSHELL)
    variable = (lambda nombre: entorno.get(nombre.upper())) if os.name == "nt" else entorno.get

    donde = []

    def carpetas():
        if not donde:
            donde.extend([cwd] + _carpetas_del_comando(comando, cwd, variable, not powershell) if cwd and "(" not in comando else [None])
        return donde

    motivo = _capa_1(base, entorno, powershell, carpetas=carpetas)
    if not motivo and powershell and "`" in base:
        motivo = _capa_1(_sin_escapes_de_powershell(base), entorno, powershell, carpetas=carpetas)
    if motivo:
        return "block", motivo
    if protegidos is not None and protegidos.activa:
        motivo = _capa_2(comando, base, cwd, variable, protegidos, not powershell)
        if motivo:
            return "ask", motivo
    return None, None


def _recortado(comando):
    return comando if len(comando) <= MAX_CITA else comando[:MAX_CITA] + "…"


def _cita(comando):
    if not isinstance(comando, str):
        return ""
    return "\nComando: «%s»" % _recortado(comando)


def _clave_del_motivo(motivo):
    return next((clave for inicio, clave in CLAVES_DE_BLOQUEO if motivo.startswith(inicio)), CLAVE_SIN_REGLA)


def _lo_que_hizo_el_host(host, crudo):
    elegido = hosts.adaptador(host)
    if Preguntar not in getattr(elegido, "DEGRADACIONES", {}).get(PRE, {}):
        return convencion.PREGUNTA
    con_pantalla = getattr(elegido, "con_pantalla", None)
    return convencion.PREGUNTA if con_pantalla is not None and con_pantalla(cargar(crudo)) else convencion.BLOQUEO


def _anotar(claves, evento, raiz, host, crudo, pregunta=False):
    if _DIFERIDAS is None:
        _escribir(claves, evento, raiz, host, crudo, pregunta)
    else:
        _DIFERIDAS.append(lambda bloqueo_de_la_pila: _escribir(claves, evento, raiz, host, crudo, pregunta and not bloqueo_de_la_pila))


def _escribir(claves, evento, raiz, host, crudo, pregunta):
    try:
        from odd_ws import disparos
        accion = _lo_que_hizo_el_host(host, crudo) if pregunta else convencion.BLOQUEO
        momento = time.strftime("%Y-%m-%dT%H:%M:%S")
        disparos._carpeta(raiz)
        ruta = os.path.join(raiz, *convencion.BLOQUEOS.split("/"))
        try:
            if os.path.getsize(ruta) >= disparos.TOPE_BYTES:
                os.replace(ruta, os.path.join(raiz, *convencion.BLOQUEOS_ANTERIORES.split("/")))
        except OSError:
            pass
        for clave in dict.fromkeys(claves):
            linea = {"momento": momento, "clave": clave, "host": host, "accion": accion}
            if id_valido(evento.sesion):
                linea["sesion"] = evento.sesion
            fallas._anexar(ruta, linea)
    except (Exception, SystemExit) as falla:
        fallas.anotar("guard_comandos", crudo, falla, raiz)


def _bloquear(mensaje, clave, evento, raiz, host, crudo):
    _anotar((clave,), evento, raiz, host, crudo)
    return Bloquear(mensaje)


def _anotada(decision, claves, evento, raiz, host, crudo):
    if isinstance(decision, Preguntar) and raiz is not None:
        _anotar(claves or (CLAVE_SIN_REGLA,), evento, raiz, host, crudo, pregunta=True)
    return decision


def _mensaje(motivo, comando):
    return ("guard-comandos bloqueó el comando: %s. Si la operación es deliberada, que la corra el usuario a mano." % motivo
            + _cita(comando))


def _preguntar(motivo, comando):
    return Preguntar("guard-comandos pregunta antes de correr el comando: " + motivo + _cita(comando))


def _mensaje_de_capa(ruta, capa, comando):
    return ("guard-comandos bloqueó el comando: escribe por la shell en %s, un archivo de la capa %s, y así se salta el hook de "
            "la capa: su primer toque, que carga sus no negociables, y sus reglas. Escríbelo con la herramienta de edición: Edit o "
            "Write en Claude Code, apply_patch en Codex, edit o write en Pi. Para mover o renombrar un archivo que ya está en git, usa "
            "`git mv`."
            % (ruta, capa) + _cita(comando))


def _subagente_sin_writer(evento, raiz):
    return (isinstance(evento, Herramienta) and bool(evento.id_agente)
            and not convencion.es_writer(evento.agente) and not config_loader.es_controles(raiz))


def _motivo_de_red(que, agente):
    nombre = " (%s)" % agente.strip() if isinstance(agente, str) and agente.strip() else ""
    return ("%s y lo corre un subagente que no es writer%s: usa la sesión del usuario (sus credenciales y su red). Confirmar solo si "
            "ese subagente necesita ese servicio. Si no se confirma, o nadie puede confirmarlo (en Codex, o con el subagente en "
            "segundo plano), no lo intentes por otro camino: termina sin eso y dile al agente principal qué querías consultar y "
            "para qué." % (que, nombre))


def _sin_lectura(comando, porque):
    if not isinstance(comando, str) or not MENCIONA_RED.search(comando):
        return None
    return "no se puede leer si el comando sale a la red (%s)" % porque


def _red_de_un_subagente(evento, comando):
    try:
        palabra = _red(comando, evento.dialecto in ("PowerShell", POWERSHELL))
        que = None if palabra is None else "%s sale a la red" % palabra
    except _SinTiempo:
        que = _sin_lectura(comando, "el análisis no terminó dentro del plazo")
    except Exception as error:
        que = _sin_lectura(comando, "el guard falló al leerlo: %s" % error)
    return None if que is None else _motivo_de_red(que, evento.agente)


def _lectura_de_gh(av):
    if not av:
        return True
    if av[0] == "api":
        return not any(GH_API_ESCRIBE.search(t) for t in av[1:])
    return len(av) > 1 and av[1] in GH_LECTURAS.get(av[0], ())


def _verbo_de_gh(av):
    if av[0] == "api":
        return "api " + next(m.group(0).rstrip("=") for m in map(GH_API_ESCRIBE.search, av[1:]) if m)
    return " ".join(av[:2]) if len(av) > 1 and not av[1].startswith("-") else av[0]


def _repo_delante(av):
    opcion = None
    while av:
        t = av[0]
        if t in ("-R", "--repo") and len(av) > 1:
            opcion, av = t, av[2:]
        elif t.startswith("--repo="):
            opcion, av = "--repo", av[1:]
        elif t.startswith("-R") and len(t) > 2:
            opcion, av = "-R", av[1:]
        else:
            break
    return opcion, av


def _sin_valores_de_texto(av):
    valor = False
    for t in av:
        if not valor:
            yield t
        valor = not valor and t in GH_CON_TEXTO


def _exporta_gh_repo_entre_comillas(codigo):
    for tokens, _ in Segmentos(codigo).segmentos:
        if not tokens or _palabra(tokens[0][0]).lower() not in DEJAN_EL_COMANDO + ("env",):
            continue
        for t, citado in tokens[1:]:
            if citado and GH_REPO_ASIGNADO.match(t):
                return True
            if not (t[:1] == "-" or "=" in t):
                break
    return False


def _nombra_gh_repo(texto, profundidad=0):
    codigo = _sin_cuerpos_de_texto(texto, LEE_UN_SHELL, TUBO_A_UN_SHELL) if "<<" in texto else texto
    if NOMBRA_GH_REPO.search(ENTRE_COMILLAS.sub(" ", codigo)) or NOMBRA_GH_REPO_CITADO.search(codigo):
        return True
    if _exporta_gh_repo_entre_comillas(codigo):
        return True
    return profundidad < MAX_PROFUNDIDAD_SHELL and NOMBRA_SHELL.search(codigo) is not None and any(
        _nombra_gh_repo(interno, profundidad + 1) for interno, _ in _codigo_de_shells(codigo))


def _es_gh(palabra, resto):
    if palabra is None:
        return any(m.group(1).lower() == "gh" for m in MENCIONA_RED.finditer(resto))
    return palabra.lower() == "gh"


def _rutas_de(texto, carpeta, variable):
    ruta = rutas.resolver(texto, carpeta, variable, logica=True)
    if ruta is not None:
        return ruta, []
    _, prefijo = rutas.expandir(texto.strip(), carpeta, variable)
    piezas = ([prefijo] if prefijo else []) + [p for p in PIEZAS_DE_RUTA.split(texto) if p and p != texto]
    return None, [rutas.resolver(p, carpeta, variable, logica=True) for p in piezas]


def _carpetas_de_git(resto, actual, variable):
    carpeta, salida, otras = actual, [], []
    for opcion, valor in _globales(_argv_de_git(resto, 0, len(resto)))[0]:
        if opcion != "-C":
            otras.append(valor)
        elif valor:
            carpeta, extras = _rutas_de(valor, carpeta, variable)
            salida += extras
    salida.append(carpeta)
    for valor in otras:
        ruta, extras = _rutas_de(valor, carpeta, variable)
        salida += [ruta] + extras
    return salida


def _carpetas_de_env(resto, actual, variable):
    j = 0
    while j < len(resto):
        t = resto[j][0]
        m = CARPETA_DE_ENV.match(t)
        if m:
            ruta, extras = _rutas_de(m.group(1) or m.group(2) or (resto[j + 1][0] if j + 1 < len(resto) else ""), actual, variable)
            return [ruta] + extras
        if not (t.startswith("-") or ASIGNACION.match(t)):
            break
        j += 2 if ENV_CON_VALOR.match(t) else 1
    return []


def _carpetas_del_comando(texto, carpeta, variable, unir, profundidad=0):
    cuerpos = []

    def apartar(m):
        cuerpos.append(m.group(2))
        return '"\x00%d\x00"' % (len(cuerpos) - 1)

    def devolver(m):
        indice = int(m.group(1))
        return cuerpos[indice] if indice < len(cuerpos) else m.group(0)

    if "<<" in texto:
        texto = _sin_cuerpos_de_texto(texto, LEE_UN_SHELL, TUBO_A_UN_SHELL)
    if HERE_STRING_ABRE.search(texto):
        texto = HERE_STRING.sub(apartar, texto)
    vistas = _vistas(texto, unir)
    if vistas[0].ambiguo:
        vistas += _vistas(COMILLAS_SUELTAS.sub(" ", texto), unir)
    carpetas = []
    for vista in vistas:
        actual, previa, pila = carpeta, None, []
        for tokens, _ in vista.segmentos:
            inicio, abierto, envuelto, shell, une = True, False, False, False, unir
            for k, (t, citado) in enumerate(tokens):
                _vigente()
                palabra, resto = _palabra(TRAS_ABRIDORES.sub("", t)).lower(), tokens[k + 1:]
                if inicio or (not citado and (abierto or ABRE_GIT.search(t))):
                    if palabra in CAMBIA_CARPETA or palabra in SACAN_DE_LA_PILA:
                        if palabra in SACAN_DE_LA_PILA:
                            nueva = pila.pop() if pila else None
                        else:
                            if palabra in METEN_EN_LA_PILA:
                                pila.append(actual)
                            destino = _destino_del_cd(resto[1:] if resto and resto[0][0].lower() == "/d" else resto)
                            nueva, extras = (previa, []) if destino == "-" else _rutas_de(destino or "~", actual, variable)
                            carpetas += [nueva] + extras
                        if inicio:
                            previa, actual = actual, nueva
                    elif GIT_TOKEN.search(t):
                        carpetas += _carpetas_de_git(resto, actual, variable)
                    elif palabra == "env":
                        carpetas += _carpetas_de_env(resto, actual, variable)
                    asignada = VARIABLE_DEL_REPO.match(t)
                    valor = asignada.group(1) if asignada else None
                    if asignada and valor is None and len(resto) > 1 and resto[0][0] == "=":
                        valor = resto[1][0]
                    if valor:
                        ruta, extras = _rutas_de(valor, actual, variable)
                        carpetas += [ruta] + extras
                if citado and profundidad < MAX_PROFUNDIDAD_SHELL and (shell or CODIGO.search(t)):
                    carpetas += _carpetas_del_comando(CUERPO_APARTADO.sub(devolver, t), actual, variable, une, profundidad + 1)
                if not citado and SHELL.search(t):
                    shell, une = True, SHELL_UNE.search(t) is not None
                if inicio:
                    envuelto = ENVOLTORIO.match(t) is not None or (envuelto and ARGUMENTO_DE_ENVOLTORIO.match(t) is not None)
                    inicio = (envuelto or ABRIDORES.match(t) is not None or ASIGNACION.match(t) is not None
                              or palabra in DEJAN_EL_COMANDO)
                abierto = not citado and ABRE_AL_FINAL.search(t) is not None
    return carpetas


def _menciones_fuera_del_gh(texto, cwd, variable, prot, unir, profundidad=0):
    if "<<" in texto:
        texto = _sin_cuerpos_de_texto(texto, LEE_UN_SHELL, TUBO_A_UN_SHELL)
    for vista in _vistas(texto, unir):
        for tokens, _ in vista.segmentos:
            if any(_palabra(TRAS_ABRIDORES.sub("", t)).lower() == "gh" for t, _ in tokens):
                continue
            shell, une = False, unir
            for t, citado in tokens:
                _vigente()
                if citado and profundidad < MAX_PROFUNDIDAD_SHELL and (shell or CODIGO.search(t)):
                    clave = _menciones_fuera_del_gh(t, cwd, variable, prot, une, profundidad + 1)
                else:
                    clave = prot.menciona(t, cwd, variable)
                if clave is not None:
                    return clave
                if not citado and SHELL.search(t):
                    shell, une = True, SHELL_UNE.search(t) is not None
    return None


def _repo_del_gh(comando, cwd, variable, prot, powershell):
    if prot.rota is not None:
        return ROTA
    textos = [comando] + ([_sin_escapes_de_powershell(comando)] if powershell and "`" in comando else [])
    carpetas = [cwd]
    for texto in textos:
        carpetas += _carpetas_del_comando(texto, cwd, variable, not powershell)
    for carpeta in dict.fromkeys(carpetas):
        if carpeta and len(carpeta) <= MAX_RUTA and not NO_ES_RUTA.search(carpeta):
            clave = prot.del_cwd(carpeta)
            if clave is not None:
                return clave
    if None in carpetas:
        for texto in textos:
            clave = _menciones_fuera_del_gh(texto, cwd, variable, prot, not powershell)
            if clave is not None:
                return clave
    return None


def _gh_de_la_sesion_principal(comando, cwd, entorno, prot, dialecto):
    powershell = dialecto in ("PowerShell", POWERSHELL)
    llamadas = [(palabra, resto) for palabra, resto in _llamadas(comando, powershell) if _es_gh(palabra, resto)]
    if not llamadas:
        return None
    if os.name == "nt":
        entorno = {k.upper(): v for k, v in entorno.items()}
    variable = (lambda nombre: entorno.get(nombre.upper())) if os.name == "nt" else entorno.get
    textos = [comando] + ([_sin_escapes_de_powershell(comando)] if powershell and "`" in comando else [])
    por_nombre = "GH_REPO" if any(_nombra_gh_repo(texto) for texto in textos) or variable("GH_REPO") else None
    clave, calculada = None, False
    for palabra, resto in llamadas:
        if palabra is None:
            que, porque = "(comillas escapadas o ambiguas)", GH_ILEGIBLE
        elif resto is None:
            que, porque = "(en una sustitución)", GH_ILEGIBLE
        else:
            delante, av = _repo_delante(_argv_de_git(resto, 0, len(resto)))
            if _lectura_de_gh(av):
                continue
            que, porque = _verbo_de_gh(av), GH_FUERA_DE_LA_LISTA
            opcion = delante or next(("--repo" if t.startswith("--") else "-R" for t in _sin_valores_de_texto(av)
                                      if GH_REPO_POR_NOMBRE.search(t)), por_nombre)
            if opcion:
                return GH_PREGUNTA % ("%s con %s" % (que, opcion), prot.donde(ROTA if prot.rota is not None else None), GH_POR_NOMBRE)
        if not calculada:
            clave, calculada = _repo_del_gh(comando, cwd, variable, prot, powershell), True
        if clave is not None:
            return GH_PREGUNTA % (que, prot.donde(clave), porque)
    return None


def _sin_lectura_de_un_subagente(evento, comando, porque, raiz):
    que = _sin_lectura(comando, porque) if _subagente_sin_writer(evento, raiz) else None
    return Permitir() if que is None else _preguntar(_motivo_de_red(que, evento.agente), comando)


def _dolares_activos(texto):
    if "`" in texto or "<<" in texto:
        return None
    activos, estado, i = {}, None, 0
    while i < len(texto):
        c, sig = texto[i], texto[i + 1:i + 2]
        if estado in ("'", "$'"):
            if estado == "$'" and c == "\\":
                i += 1
            elif c == "'":
                estado = None
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if estado == '"':
            if c == '"':
                estado = None
            elif c == "$":
                activos[i] = estado
            i += 1
            continue
        if c == "#" and (i == 0 or texto[i - 1] in " \t\r\n;&|(){}<"):
            return None
        if c in "'\"":
            estado = c
        elif c == "$" and sig == "'":
            estado, i = "$'", i + 1
        elif c == "$":
            activos[i] = None
        i += 1
    return None if estado else activos


def _sin_comillas(texto):
    return re.sub(r"[\"'\\]", "", texto)


def _solo_se_lee(texto, activos, nombre, desde=0):
    palabra = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % nombre)
    lecturas = 0
    for m in palabra.finditer(texto, desde):
        inicio, fin = m.span()
        llaves = texto[max(0, inicio - 2):inicio] == "${" and texto[fin:fin + 1] == "}"
        dolar, tras = (inicio - 2, fin + 1) if llaves else (inicio - 1, fin)
        if dolar not in activos or activos[dolar] is None and texto[tras:tras + 1] == "\\":
            return False
        lecturas += 1
    return len(palabra.findall(_sin_comillas(texto[desde:]))) == lecturas


def _nada_la_cambia(texto, nombre):
    activos = _dolares_activos(texto)
    if activos is None or not all(LECTURA_TEMPORAL.match(texto, i) for i in activos):
        return False
    if CAMBIA_UNA_VARIABLE.search(_sin_comillas(texto)) or ENLAZA.search(_sin_comillas(texto)):
        return False
    return _solo_se_lee(texto, activos, nombre)


def _frase_literal(m):
    frase = m.group(0)
    if frase[0] in "'\"" and re.search(r"\s", frase) and not re.search(r"[$`]", frase) and not frase[1:].startswith("-"):
        return "_"
    return frase


def _de_mktemp(texto, nombre):
    m = MKTEMP.match(texto)
    if m is None or m.group(1) != nombre or nombre in ESPECIALES_DE_ZSH or nombre.startswith("dis_"):
        return False
    activos = _dolares_activos(texto)
    if activos is None:
        return False
    nombres = (nombre,) + TEMPORALES
    lectura = re.compile(r"\$(?:\{(?:%s)\}|(?:%s)(?!\w))" % ("|".join(nombres), "|".join(nombres)))
    if not all(lectura.match(texto, i) for i in activos if i >= m.end()):
        return False
    resto = _sin_comillas(FRASE_O_ESCAPE.sub(_frase_literal, texto[m.end():]))
    if CAMBIA_EN_ZSH.search(resto) or ENLAZA.search(resto):
        return False
    for cambia in CAMBIA_UNA_VARIABLE.finditer(resto):
        if cambia.group(0) != "printf" or resto[cambia.end():].lstrip().startswith("-"):
            return False
    return all(_solo_se_lee(texto, activos, otro, m.end()) for otro in nombres)


def _temporal_del_shell(nombre, entorno, host, powershell):
    if rutas.PLATAFORMA == "win32":
        entorno = {clave.upper(): valor for clave, valor in entorno.items()}
    valor = entorno.get(nombre)
    if (not valor and nombre == "TMPDIR" and not powershell and host == "claude-code" and rutas.PLATAFORMA == "win32"
            and not entorno.get("CLAUDE_CODE_TMPDIR")):
        valor = entorno.get("TEMP")
    return valor if isinstance(valor, str) and valor.strip() else None


def _ruta_temporal(ruta, comando, entorno, host, dialecto):
    if dialecto not in (POSIX, POWERSHELL):
        return None, False
    powershell = dialecto == POWERSHELL
    m = (RUTA_TEMPORAL_PS if powershell else RUTA_TEMPORAL_SH).match(ruta)
    if m is None:
        return None, False
    nombre = m.group(1) or m.group(2)
    nombre = nombre.upper() if powershell and rutas.PLATAFORMA == "win32" else nombre
    resto = m.group(3) or ""
    de_mktemp = not powershell and nombre not in TEMPORALES and ".." not in resto.split("/") and _de_mktemp(comando, nombre)
    variable = "TMPDIR" if de_mktemp else nombre
    valor = _temporal_del_shell(variable, entorno, host, powershell) if variable in TEMPORALES else None
    base = rutas.normalizar(valor).rstrip("/") if valor else ""
    if not (UNIDAD.match(base + "/") if rutas.PLATAFORMA == "win32" else base.startswith("/")):
        return None, False
    if de_mktemp:
        return base + CARPETA_DE_MKTEMP + resto, True
    return base + resto, not powershell and _nada_la_cambia(comando, nombre)


def _escritura_de_capa(evento, comando, cwd, protegidos, entorno, host):
    if protegidos.config is None or convencion.es_writer(evento.agente):
        return None
    import writer_guard

    writer_guard._LIMITE = _LIMITE
    try:
        for ruta in writer_guard.escrituras(comando, cwd or os.getcwd(), evento.dialecto):
            temporal, fiable = _ruta_temporal(ruta, comando, entorno, host, evento.dialecto)
            clase = config_loader.clasificar(temporal, protegidos.config) if temporal else None
            if not clase and not fiable:
                clase = config_loader.clasificar(ruta, protegidos.config)
            if clase:
                import verificar_capa

                if verificar_capa.tiene_reglas(clase[0], protegidos.config["raiz"], protegidos.config["layers"]):
                    return ruta, clase[0]
    except writer_guard._SinTiempo:
        raise _SinTiempo()
    finally:
        writer_guard._LIMITE = None
    return None


def _larga(nombre, nombres):
    if nombre in nombres:
        return nombre
    candidatas = [n for n in nombres if n.startswith(nombre)]
    return candidatas[0] if len(candidatas) == 1 and nombre else None


def _leer_commit(args):
    efectos, rutas_, k, fin, sin_leer = set(), [], 0, False, False
    opaca = next((i for i, t in enumerate(args) if isinstance(t, PalabraOpaca)), len(args))
    while k < len(args):
        t = args[k]
        k += 1
        if fin or t == "-" or not t.startswith("-"):
            rutas_.append(t)
            sin_leer = sin_leer or isinstance(t, PalabraOpaca)
        elif t == "--":
            fin = True
        elif t.startswith("--"):
            nombre, igual, _ = t[2:].partition("=")
            elegida = _larga(nombre.lower(), LARGAS_DE_COMMIT)
            if elegida is None:
                return ILEGIBLE, "la opción %s, que el guard no conoce" % t
            if elegida == "pathspec-from-file":
                return ILEGIBLE, "--pathspec-from-file"
            if elegida in COMMIT_CON_VALOR:
                k += 0 if igual else 1
            elif elegida.startswith("no-"):
                efectos.discard(COMMIT_EFECTO.get(elegida[3:]))
            elif elegida in COMMIT_EFECTO:
                efectos.add(COMMIT_EFECTO[elegida])
        else:
            for j, c in enumerate(t[1:], 1):
                if c in CORTAS_CON_VALOR_DE_COMMIT:
                    k += 0 if j < len(t) - 1 else 1
                    break
                if c in CORTAS_PEGADAS_DE_COMMIT:
                    break
                if c not in CORTAS_DE_COMMIT:
                    return ILEGIBLE, "la opción -%s, que el guard no conoce" % c
                if CORTAS_DE_COMMIT[c]:
                    efectos.add(CORTAS_DE_COMMIT[c])
    if sin_leer:
        return ILEGIBLE, RUTA_DEL_COMMIT_ILEGIBLE
    if opaca < len(args) - 1:
        return ILEGIBLE, SUSTITUCION_SIN_COMILLAS if isinstance(args[opaca], Sustitucion) else TRAS_UNA_SUSTITUCION
    modos = efectos & {"a", "i", "o", "p"}
    if "ensayo" in efectos or len(modos) > 1 or ("a" in modos and rutas_):
        return NINGUNO, None
    if "i" in modos and not rutas_:
        return NINGUNO, INCLUYE_SIN_RUTAS
    if "p" in modos:
        return ILEGIBLE, "git commit -p o --interactive, que elige a mano qué entra"
    if any(COMODIN_DE_RUTA.search(r) for r in rutas_):
        return ILEGIBLE, "una ruta con comodín o con magia de pathspec"
    return MODELO, CommitLeido("a" in modos, "i" in modos, "o" in modos or (bool(rutas_) and "i" not in modos), "amend" in efectos,
                               rutas_)


def _leer_add(args):
    efectos, rutas_, fin = set(), [], False
    for t in args:
        if fin or t == "-" or not t.startswith("-"):
            rutas_.append(t)
        elif t == "--":
            fin = True
        elif t.startswith("--"):
            elegida = _larga(t[2:].partition("=")[0].lower(), LARGAS_DE_ADD)
            if elegida is None or elegida in ADD_ILEGIBLES:
                return ILEGIBLE, "git add %s" % t
            if elegida in ADD_EFECTO:
                efectos.add(ADD_EFECTO[elegida])
        else:
            for c in t[1:]:
                if c not in CORTAS_DE_ADD:
                    return ILEGIBLE, "git add -%s" % c
                if CORTAS_DE_ADD[c]:
                    efectos.add(CORTAS_DE_ADD[c])
    if "ensayo" in efectos or {"A", "u"} <= efectos or not (rutas_ or efectos & {"A", "u"}):
        return NINGUNO, None
    if any(isinstance(r, PalabraOpaca) for r in rutas_):
        return ILEGIBLE, RUTA_DEL_ADD_ILEGIBLE
    if any(COMODIN_DE_RUTA.search(r) for r in rutas_):
        return ILEGIBLE, "git add con una ruta con comodín o con magia de pathspec"
    return MODELO, AddLeido("A" in efectos, "u" in efectos, rutas_)


def _destino_del_cd(resto):
    j = 0
    while j < len(resto):
        t, citado = resto[j]
        j += 1
        pegada = None if citado else RUTA_DEL_CD_PEGADA.match(t)
        if pegada:
            return pegada.group(2)
        if not citado and RUTA_DEL_CD.match(t):
            return _valor(resto[j][0], resto[j][1], lambda x: x) if j < len(resto) else None
        if not citado and t.startswith("-") and t != "-":
            continue
        return _valor(t, citado, lambda x: CIERRES_GIT.sub("", x))
    return None


def _carpeta_del_cd(resto, carpeta, variable):
    destino = _destino_del_cd(resto)
    if not destino or destino == "-":
        return None
    return rutas.resolver(destino, carpeta, variable, logica=True)


def _tras_el_envoltorio(nombre, tokens, j):
    if nombre == "eval":
        return j
    while j < len(tokens) and not tokens[j][1]:
        t = tokens[j][0]
        if nombre == "cmd":
            if CMD_C.match(t):
                return j + 1
            if not (t[:1] == "/" and t[1:]):
                return None
            j += 1
        elif nombre in ("pwsh", "powershell"):
            if OPCION_SIN_CODIGO_PS.match(t):
                return None
            if OPCION_COMMAND.match(t):
                return j + 1
            if not (t[:1] == "-" and t[1:]):
                return j if nombre == "powershell" and t[:1] != "-" else None
            j += 2 if OPCION_CON_VALOR_PS.match(t) else 1
        elif nombre == "wsl":
            if not (t[:1] == "-" and t[1:]):
                return j
            j += 2 if OPCION_CON_VALOR_WSL.match(t) else 1
        else:
            return None
    return None


def _inicios_de_git(tokens):
    k, envuelto, aparte = 0, False, False
    while k < len(tokens):
        t, citado = tokens[k]
        if citado or (GIT_TOKEN.search(t) and ABRE_GIT.search(t)):
            break
        siguiente, citado_siguiente = tokens[k + 1] if k + 1 < len(tokens) else ("", True)
        if VARIABLE_SOLA.search(t) and not citado_siguiente and ASIGNA_PS.search(siguiente):
            k += 2
            continue
        palabra = _palabra(t).lower()
        if palabra == "command" and siguiente in ("-v", "-V"):
            break
        opcion = envuelto and ARGUMENTO_DE_ENVOLTORIO.match(t) and not CARPETA_DE_ENV.match(t)
        if ABRIDORES.match(t) or ASIGNACION.match(t) or palabra in ANTES_DEL_COMANDO or opcion:
            envuelto = envuelto or palabra in ANTES_DEL_COMANDO
            aparte = aparte or palabra in CORREN_APARTE
            k += 1
            continue
        shell = SHELL.search(t)
        j = _tras_el_envoltorio(shell.group(1).lower(), tokens, k + 1) if shell else None
        if j is None or j >= len(tokens) or tokens[j][1]:
            break
        aparte = aparte or shell.group(1).lower() != "eval"
        k = j
    inicios, abierto = [], False
    for j, (t, citado) in enumerate(tokens):
        if GIT_TOKEN.search(t) and (j == k or (not citado and (abierto or ABRE_GIT.search(t)))):
            inicios.append(j)
        abierto = not citado and ABRE_AL_FINAL.search(t) is not None
    return k, inicios, aparte


def _fin_de_los_argumentos(tokens, inicio):
    bordes = GIT_CON_SUS_BORDES.match(tokens[inicio][0])
    antes, cierra = bordes.group(1) or "", bordes.group(2)
    if not antes and inicio and not tokens[inicio - 1][1]:
        previo = tokens[inicio - 1][0]
        if previo.endswith("$(") or (previo.endswith("`") and previo.count("`") % 2):
            antes = previo
    if antes.endswith("`"):
        if "`" in cierra:
            return inicio + 1, True
        for k in range(inicio + 1, len(tokens)):
            if not tokens[k][1] and "`" in ESCAPADO_CON_BARRA.sub("", tokens[k][0]):
                return k + 1, True
        return len(tokens), True
    if not antes.endswith("$("):
        return len(tokens), False
    hondura, k = 1 - cierra.count(")"), inicio + 1
    while hondura > 0 and k < len(tokens):
        t, citado = tokens[k]
        if not citado:
            t = ESCAPADO.sub("", BACKTICKS_CERRADOS.sub("", t))
            hondura += t.count("(") - t.count(")")
        k += 1
    return k, False


def _anidadas_opacas(tokens):
    salida, abierta = [], None
    for t, citado in tokens:
        marcas = 0 if citado else sum(m.group() == "\\`" for m in ESCAPADO_CON_BARRA.finditer(t))
        if abierta is not None:
            abierta.append(t)
            if marcas % 2:
                salida.append((PalabraOpaca(" ".join(abierta)), True))
                abierta = None
        elif marcas % 2:
            abierta = [t]
        else:
            salida.append((PalabraOpaca(t), True) if marcas else (t, citado))
    if abierta is not None:
        salida.append((PalabraOpaca(" ".join(abierta)), True))
    return salida


def _sustituciones(tokens, base):
    salida, abierta, altura = [], None, base
    for t, citado in tokens:
        altura, alturas = getattr(t, "alturas", (altura, ()))
        dentro = altura > base
        for h in alturas:
            if h < base:
                break
            dentro, altura = dentro or h > base, h
        if abierta is None and not dentro:
            salida.append((t, citado))
            continue
        abierta = (abierta or []) + [t]
        if altura <= base:
            salida.append((Sustitucion(" ".join(abierta)), True))
            abierta = None
    if abierta is not None:
        salida.append((Sustitucion(" ".join(abierta)), True))
    return salida


def _variables_del_repo(tokens):
    salida = []
    for t, _ in tokens:
        m = VARIABLE_DEL_REPO.match(getattr(t, "valor", t))
        if m and m.group(1):
            salida.append(("--git-dir" if m.group(0).split("=", 1)[0].upper().endswith("_DIR") else "--work-tree", m.group(1)))
    return salida


def _dialecto_del_shell(nombre, dialecto):
    if dialecto is None or nombre == "cmd":
        return None
    return POWERSHELL if nombre in SHELLS_DE_POWERSHELL else POSIX


def _pasos_de_git(texto, cwd, variable, profundidad=0, dialecto=None):
    cuerpos = []

    def apartar(m):
        cuerpos.append(m.group(2))
        return '"\x00%d\x00"' % (len(cuerpos) - 1)

    def devolver(m):
        indice = int(m.group(1))
        return cuerpos[indice] if indice < len(cuerpos) else m.group(0)

    if HERE_STRING_ABRE.search(texto):
        texto = HERE_STRING.sub(apartar, texto)
    segmentos = Segmentos(texto, dialecto)
    sin_cerrar = dialecto is not None and segmentos.sin_cerrar and Segmentos(texto).sin_cerrar
    ilegibles = segmentos.ilegibles[:-1] + [sin_cerrar or segmentos.ilegibles[-1]] if segmentos.ilegibles else []
    pasos, carpeta = [], cwd
    for (tokens, _), ilegible in zip(segmentos.segmentos, ilegibles):
        ilegible = ESCAPE_ILEGIBLE if ilegible else None
        k, inicios, aparte = _inicios_de_git(tokens)
        for inicio in inicios:
            fin, entre_backticks = _fin_de_los_argumentos(tokens, inicio)
            suyos = _anidadas_opacas(tokens[inicio + 1:fin]) if entre_backticks else tokens[inicio + 1:fin]
            if dialecto is not None:
                inicial, alturas = getattr(tokens[inicio][0], "alturas", (0, ()))
                suyos = _sustituciones(suyos, alturas[-1] if alturas else inicial)
            av = _argv_de_git(suyos, 0, len(suyos))
            propias, malas, sub, a = _globales(av)
            incierto = None
            if dialecto is not None and any(isinstance(t, PalabraOpaca) for t in av):
                incierto = SUSTITUCION_SIN_COMILLAS
                propias = [(opcion, texto) for opcion, texto in propias if not isinstance(texto, PalabraOpaca)]
            variables = _variables_del_repo(tokens[:inicio]) if inicio == k else []
            pasos.append(PasoDeGit(carpeta, propias, malas, sub.lower(), av[a:], ilegible, incierto, variables))
        if k >= len(tokens) or k in inicios:
            continue
        t = tokens[k][0]
        shell = SHELL.search(t)
        if shell:
            nombre = shell.group(1).lower()
            codigo = _codigo_del_shell(nombre, tokens[k + 1:])
            if codigo is not None and profundidad < MAX_PROFUNDIDAD_SHELL:
                codigo = CUERPO_APARTADO.sub(devolver, getattr(codigo, "valor", codigo))
                internos = _pasos_de_git(codigo, carpeta, variable, profundidad + 1, _dialecto_del_shell(nombre, dialecto))
                pasos += [paso._replace(ilegible=paso.ilegible or ilegible) for paso in internos]
        elif _palabra(t).lower() in CAMBIA_CARPETA and not aparte:
            carpeta = _carpeta_del_cd(tokens[k + 1:], carpeta, variable)
    if (sin_cerrar or segmentos.trago) and COMMIT.search(texto) and not any(paso.sub == "commit" and paso.ilegible for paso in pasos):
        pasos.append(PasoDeGit(carpeta, [], [], "commit", [], ESCAPE_ILEGIBLE, None, []))
    return pasos


def _carpeta_de_git(paso, variable):
    carpeta, otras = paso.carpeta, []
    for opcion, texto in paso.propias:
        if opcion != "-C":
            otras.append((opcion.lower(), texto))
        elif texto:
            carpeta = rutas.resolver(texto, carpeta, variable)
            if carpeta is None:
                return None, ()
    if carpeta is None:
        return None, ()
    resueltas = []
    for opcion, texto in otras:
        ruta = rutas.resolver(texto, carpeta, variable)
        if ruta is None:
            return None, ()
        resueltas.append((opcion, ruta))
    return carpeta, tuple(resueltas)


def _clave_de_archivo(ruta):
    padre, nombre = os.path.split(ruta.rstrip("/\\"))
    if not nombre:
        return os.path.normcase(os.path.realpath(ruta))
    return os.path.normcase(os.path.join(os.path.realpath(padre or "."), nombre))


def _relativa(texto, carpeta, clave_top, variable):
    ruta = rutas.resolver(texto, carpeta, variable)
    if ruta is None:
        return None
    try:
        rel = os.path.relpath(_clave_de_archivo(ruta), clave_top).replace("\\", "/")
    except ValueError:
        return None
    if rel == ".":
        return ""
    return None if rel == ".." or rel.startswith("../") else rel


def _arbol_de(carpeta, otras):
    propias = dict(otras)
    if "--work-tree" in propias:
        return propias["--work-tree"]
    git_dir = propias.get("--git-dir")
    if git_dir is None:
        return carpeta
    return os.path.dirname(git_dir.rstrip("/\\")) if os.path.basename(git_dir.rstrip("/\\")).lower() == ".git" else None


def _raiz_del_repo(recibo, carpeta, otras, arbol):
    r = recibo.git(arbol, "rev-parse", "--show-toplevel")
    if r.returncode != 0 or not recibo._texto(r):
        return None, None
    top = recibo._texto(r)
    if otras:
        dado = recibo.git(carpeta, *["%s=%s" % par for par in otras], "rev-parse", "--absolute-git-dir", "--show-toplevel")
        propio = recibo.git(top, "rev-parse", "--absolute-git-dir", "--show-toplevel")
        if propio.returncode != 0 or dado.returncode != 0 or recibo._texto(propio) != recibo._texto(dado):
            return top, "--git-dir o --work-tree que no son los del repo"
    return top, None


def _escrito_en(recibo, comando, cwd, dialecto, clave_top):
    import writer_guard

    writer_guard._LIMITE = _LIMITE
    try:
        for ruta in writer_guard.escrituras(comando, cwd, dialecto):
            if _bajo(_clave_de_archivo(ruta), clave_top):
                return ruta
    except writer_guard._SinTiempo:
        raise _SinTiempo()
    finally:
        writer_guard._LIMITE = None
    return None


def _ticket_activo(raiz, sesion):
    from odd_ws import sesiones

    relativa = sesiones.ticket_activo(raiz, sesion)
    partes = relativa.split("/") if relativa is not None else []
    return partes[1] if len(partes) == 2 and partes[0] == convencion.TICKETS else None


def _no_se_lee(top, elegido, motivo):
    return NotaDelRecibo(top, "no se puede leer qué entra (%s), y el repo tiene un recibo abierto de %s" % (motivo, elegido.ticket),
                         PISTA_DEL_RECIBO % elegido.archivo.replace("\\", "/"))


def _lo_que_sube_del_arbol(recibo, pasos, indice, clave_top, variable):
    todas, rastreadas, rastreado = [], [], False
    for previo in pasos[:indice]:
        if previo.sub != "add" and previo.sub not in TOCAN_EL_INDICE:
            continue
        if previo.ilegible:
            return None, previo.ilegible
        su_carpeta, _ = _carpeta_de_git(previo, variable)
        if su_carpeta is None:
            return None, "el mismo comando corre git %s antes del commit, en una carpeta que no se puede leer" % previo.sub
        if not _bajo(recibo._clave_ruta(su_carpeta), clave_top):
            continue
        if previo.sub != "add":
            return None, "el mismo comando corre git %s antes del commit" % previo.sub
        tipo, leido = _leer_add(previo.args)
        if tipo == ILEGIBLE:
            return None, leido
        if tipo == NINGUNO:
            continue
        prefijos = [_relativa(r, su_carpeta, clave_top, variable) for r in leido.rutas]
        if None in prefijos:
            return None, RUTA_DEL_ADD_ILEGIBLE
        if leido.todo:
            todas += prefijos or [""]
        elif leido.rastreado:
            rastreadas += prefijos
            rastreado = rastreado or not prefijos
        else:
            todas += prefijos
    return (todas, rastreadas, rastreado), None


def _revisar_un_commit(recibo, comando, codigo, pasos, indice, abiertos, contexto):
    cwd, variable, dialecto, instancia, activo = contexto
    paso = pasos[indice]
    tipo, leido = (ILEGIBLE, paso.ilegible) if paso.ilegible else _leer_commit(paso.args)
    carpeta, otras = _carpeta_de_git(paso, variable)
    arbol = _arbol_de(carpeta, otras) if carpeta is not None else None
    if tipo == NINGUNO or arbol is None or not any(_bajo(recibo._clave_ruta(arbol), a.clave) for a in abiertos):
        return None
    top, ajeno = _raiz_del_repo(recibo, carpeta, otras, arbol)
    if top is None:
        return None
    clave_top = recibo._clave_ruta(top)
    candidatos = [a for a in abiertos if a.clave == clave_top]
    if _bajo(instancia, clave_top) or not candidatos:
        return None
    elegido = max(candidatos, key=lambda a: (a.orden, a.ticket == activo, a.ticket))
    malas = [m for m in paso.malas if m != "-c" and m.lower() != "--config-env"]
    motivo = (ajeno or (leido if tipo == ILEGIBLE else None) or ("la opción global %s" % malas[0] if malas else None)
              or ("una variable GIT_INDEX_FILE, GIT_DIR o GIT_WORK_TREE" if VARIABLE_DE_REPO.search(codigo) else None))
    if motivo:
        return _no_se_lee(top, elegido, motivo)
    sube, motivo = _lo_que_sube_del_arbol(recibo, pasos, indice, clave_top, variable)
    if motivo:
        return _no_se_lee(top, elegido, motivo)
    todas, rastreadas, rastreado = sube
    prefijos = [_relativa(r, carpeta, clave_top, variable) for r in leido.rutas]
    if None in prefijos:
        return _no_se_lee(top, elegido, RUTA_DEL_COMMIT_ILEGIBLE)
    solo = tuple(prefijos) if leido.solo else None
    rastreadas += prefijos if leido.incluye else []
    rastreado = rastreado or leido.todo
    if rastreado or rastreadas or todas or solo:
        escrito = _escrito_en(recibo, comando, cwd, dialecto, clave_top)
        if escrito:
            return _no_se_lee(top, elegido, "el mismo comando escribe %s antes del commit" % escrito.replace("\\", "/"))
    modelo = None
    if rastreado or rastreadas or todas or solo is not None or leido.amend:
        modelo = recibo.Entra(rastreado, tuple(rastreadas), tuple(todas), solo, leido.amend)
    datos = dict(elegido.datos, repos=[elegido.entrada])
    try:
        calculo = recibo.lo_que_entra(elegido.entrada, modelo, _LIMITE)
        if not set(calculo.entra) & set(elegido.entrada["archivos"]):
            return None
        vale, lineas, _ = recibo.veredicto(elegido.archivo, datos, recibo.modo_del_recibo(elegido.archivo, elegido.datos), modelo,
                                           _LIMITE, {0: calculo})
    except (recibo.ErrorEntorno, recibo.ErrorUso) as error:
        return _no_se_lee(top, elegido, str(error))
    if vale:
        return None
    return NotaDelRecibo(top, "lo que entra al commit no es lo que se revisó (recibo abierto de %s)" % elegido.ticket,
                         "\n".join(lineas + [PISTA_DEL_RECIBO_ABIERTO]))


def _firma(pasos):
    return tuple((paso.carpeta, tuple(paso.propias), tuple(paso.malas), paso.sub,
                  tuple((isinstance(a, PalabraOpaca), a) for a in paso.args), paso.ilegible, paso.incierto) for paso in pasos)


def _revisar_los_commits(comando, codigo, cwd, entorno, raiz, dialecto, sesion):
    if os.name == "nt":
        entorno = {k.upper(): v for k, v in entorno.items()}
    variable = (lambda nombre: entorno.get(nombre.upper())) if os.name == "nt" else entorno.get
    lecturas, falla = [_pasos_de_git(codigo, cwd, variable)], None
    try:
        lecturas.append(_pasos_de_git(codigo, cwd, variable, dialecto=POWERSHELL if dialecto == POWERSHELL else POSIX))
    except _SinTiempo:
        raise
    except Exception as error:
        falla = error
    nota = _primera_nota(comando, codigo, cwd, variable, raiz, dialecto, lecturas, sesion)
    if nota is None and falla is not None:
        raise falla
    return nota


def _recibos_abiertos(raiz):
    from odd_ws import entregas

    tickets = [(nombre, os.path.join(str(raiz), convencion.TICKETS, nombre)) for nombre in entregas.activos(raiz)]
    if not tickets:
        return []
    import recibo

    return recibo.recibos_abiertos(tickets)


def _sin_plazo_con_recibo(comando, raiz, crudo):
    if raiz is None or not (COMMIT.search(comando) and GIT.search(comando)):
        return None
    tickets = sorted({abierto.ticket for abierto in _recibos_abiertos(raiz)})
    if not tickets:
        return None
    de = ("un recibo abierto de %s" if len(tickets) == 1 else "recibos abiertos de %s") % ", ".join(tickets)
    fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_PLAZO_ANOTADO % de), raiz)
    return _preguntar(SIN_PLAZO_CON_RECIBO % de, comando)


def _primera_nota(comando, codigo, cwd, variable, raiz, dialecto, lecturas, sesion):
    vistos, commits = set(), []
    for pasos in lecturas:
        for indice in [i for i, paso in enumerate(pasos) if paso.sub == "commit"]:
            firma = _firma(pasos[:indice + 1])
            if firma not in vistos:
                vistos.add(firma)
                commits.append((pasos, indice))
    if not commits:
        return None
    abiertos = _recibos_abiertos(raiz)
    if not abiertos:
        return None
    import recibo

    contexto = (cwd, variable, dialecto, recibo._clave_ruta(str(raiz)), _ticket_activo(raiz, sesion))
    try:
        with recibo.plazo(_LIMITE):
            for pasos, indice in commits:
                nota = _revisar_un_commit(recibo, comando, codigo, pasos, indice, abiertos, contexto)
                if nota is None and pasos[indice].incierto and _leer_commit(pasos[indice].args) != (NINGUNO, None):
                    sin_leer = pasos[:indice] + [pasos[indice]._replace(ilegible=pasos[indice].incierto)]
                    nota = _revisar_un_commit(recibo, comando, codigo, sin_leer, indice, abiertos, contexto)
                if nota:
                    return nota
    except recibo.SinTiempo:
        raise _SinTiempo()
    return None


def _entrega(comando, cwd, entorno, raiz, dialecto, sesion):
    if not COMMIT.search(comando):
        return None, False
    try:
        base = _base(comando)
        codigo = _sin_cuerpos_de_texto(base) if "<<" in base else base
        if not (COMMIT.search(codigo) and GIT.search(codigo)):
            return None, False
        return _revisar_los_commits(comando, codigo, cwd or os.getcwd(), entorno, raiz, dialecto, sesion), False
    except _SinTiempo:
        return None, True


def _git_que_lee(carpeta, *args):
    import subprocess

    from odd_ws.comun import entorno_git

    espera = PLAZO_POR_DEFECTO if _LIMITE is None else _LIMITE - time.monotonic()
    if espera <= 0:
        raise _SinTiempo()
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=false", "--literal-pathspecs", *args], cwd=carpeta, capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=espera, env=entorno_git())
    except subprocess.TimeoutExpired:
        raise _SinTiempo()
    except OSError:
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def _repos_de_codigo(config, raiz):
    instancia, repos = config_loader.canonica(str(raiz)), []
    for clave, repo in ((config or {}).get("repos") or {}).items():
        for ruta in [repo.get("path"), *repo.get("worktrees", [])]:
            if isinstance(ruta, str) and ruta and not _bajo(instancia, config_loader.canonica(ruta)):
                repos.append((config_loader.canonica(ruta), clave))
    return repos


def _el_arbol(arbol):
    top = os.path.abspath(arbol)
    while not os.path.lexists(os.path.join(top, ".git")) and os.path.dirname(top) != top:
        top = os.path.dirname(top)
    estado = _git_que_lee(arbol, *ESTADO_DEL_ARBOL) if os.path.lexists(os.path.join(top, ".git")) else None
    if estado is None:
        return None, []
    return top, [(e[:2], e[3:]) for e in estado.split("\0") if len(e) > 3]


def _del_disco(camino):
    import pre_commit

    _vigente()
    try:
        if os.path.islink(camino):
            return None
        with open(camino, "rb") as archivo:
            return archivo.read(pre_commit.TOPE_DE_TEXTO)
    except OSError:
        return None


def _clave_pegada(camino):
    import pre_commit
    from odd_ws import secretos

    datos = _del_disco(camino)
    return datos is not None and (pre_commit.tiene_clave(datos) or secretos.cuenta_de_servicio(pre_commit.texto(datos)))


def _del_blob(lector, blob, tamano):
    import pre_commit

    _vigente()
    lector.pedir(blob, tamano)
    datos = lector.leer(blob, min(tamano, pre_commit.TOPE_DE_TEXTO))
    lector.descartar(blob, tamano - len(datos))
    lector.terminar(blob)
    return datos


class _Propios:
    def __init__(self, raiz):
        self.raiz, self.guards, self.roto = raiz, None, None
        self.hallados, self.con_contenido, self.sin_leer = {}, set(), []

    def _leidos(self):
        if self.guards is None:
            try:
                self.guards = convencion.leer_guards(self.raiz)
            except convencion.GuardsRotos as error:
                self.guards, self.roto = [], str(error)
            except Exception as error:
                self.guards, self.roto = [], "%s: %s" % (type(error).__name__, error)
        return self.guards

    def de_lo_que_entra(self, clave, ruta):
        de_contenido = []
        for guard in self._leidos():
            if (guard.repos is None or clave in guard.repos) and (guard.nombre is None or guard.nombre.search(ruta)):
                if guard.contenido is None:
                    self.cae(clave, guard, ruta)
                else:
                    de_contenido.append(guard)
        if self.roto is not None and clave not in self.sin_leer:
            self.sin_leer.append(clave)
        if de_contenido:
            self.con_contenido.add(clave)
        return tuple(de_contenido)

    def cae(self, clave, guard, ruta):
        self.hallados.setdefault(clave, {}).setdefault(guard.id, {}).setdefault(os.path.normcase(ruta), ruta)

    def revisar(self, clave, guards, ruta, datos):
        import pre_commit

        texto = None if datos is None else pre_commit.texto(datos)
        for guard in guards:
            if texto is not None and guard.contenido.search(texto):
                self.cae(clave, guard, ruta)

    def lineas(self):
        lineas = []
        for clave, por_guard in self.hallados.items():
            for guard in self.guards:
                rutas_ = por_guard.get(guard.id)
                if rutas_:
                    lineas.append(GUARD_PROPIO % (clave, guard.id, guard.mensaje, ", ".join(rutas_[r] for r in sorted(rutas_))))
        return lineas + [GUARDS_ROTOS % (self.roto, clave) for clave in self.sin_leer]

    def claves(self):
        claves = [CLAVE_DE_GUARD_PROPIO % guard.id for guard in self.guards or ()
                  if any(por_guard.get(guard.id) for por_guard in self.hallados.values())]
        return claves + ([CLAVE_DE_GUARDS_ROTOS] if self.sin_leer else [])


def _lo_stageado(top):
    import pre_commit

    partes = (_git_que_lee(top, *pre_commit.SIN_TOCAR_EL_INDICE, *pre_commit.LO_STAGEADO) or "").split("\0")
    campos = [(meta.split(), ruta) for meta, ruta in zip(partes[0::2], partes[1::2])]
    return {ruta: c[3] for c, ruta in campos if len(c) > 4 and c[1] != pre_commit.SUBMODULO}


def _lo_que_entra(paso, carpeta, top, entradas, variable, stageado):
    agrega = paso.sub != "commit"
    tipo, leido = (ILEGIBLE, None) if paso.ilegible else (_leer_add if agrega else _leer_commit)(paso.args)
    if tipo == NINGUNO:
        return []
    clave_top = _clave_de_archivo(top)
    modelo = leido if tipo == MODELO else None
    prefijos = [_relativa(r, carpeta, clave_top, variable) for r in (modelo.rutas if modelo else [])]
    if modelo is None or None in prefijos or (agrega and not prefijos) or (not agrega and modelo.todo):
        prefijos = [""]
    sin_rastrear = agrega and not (modelo and modelo.rastreado)
    del_arbol = agrega or modelo is None or modelo.todo or bool(modelo.rutas)
    solo = not agrega and modelo is not None and modelo.solo
    sueltas = [] if modelo or not agrega else [a for a in paso.args if not isinstance(a, PalabraOpaca) and not a.startswith("-")]
    lista, indice = [r for r in (_relativa(a, carpeta, clave_top, variable) for a in sueltas) if r], []
    for xy, ruta in entradas:
        rel = os.path.normcase(ruta).replace("\\", "/")
        debajo = any(not p or rel == p or rel.startswith(p + "/") for p in prefijos)
        if not agrega and xy[0] in "AMT" and (debajo or not solo):
            indice.append(ruta)
        if debajo and ((xy == "??" and sin_rastrear) or (del_arbol and xy[1] in "MT")):
            lista.append(ruta)
    return ([(r, None) for r in dict.fromkeys(lista) if os.path.lexists(os.path.join(top, r))]
            + [(r, stageado.get(r, "")) for r in dict.fromkeys(indice)])


def _leer_lo_que_entra(pendientes, hallados, sin_revisar, propios):
    import contextlib

    import pre_commit
    from odd_ws.comun import entorno_git

    lectores, tamanos, entorno = {}, {}, entorno_git()
    with contextlib.ExitStack() as pila:
        def lector(top):
            if top not in lectores:
                tamanos.update(pre_commit.tamanos(top, list(dict.fromkeys(e[3] for e in pendientes if e[1] == top and e[3])), entorno))
                lectores[top] = pila.enter_context(pre_commit.Lector(top, entorno))
            return lectores[top]

        for n, (clave, top, ruta, blob, secreto, guards) in enumerate(pendientes):
            try:
                if secreto and os.path.normcase(ruta) not in hallados.get(clave, {}):
                    if blob is None:
                        pegada = _clave_pegada(os.path.join(top, ruta))
                    else:
                        _vigente()
                        pegada = pre_commit.revisar_blob(lector(top), blob, tamanos[blob]).clave
                    if pegada:
                        hallados.setdefault(clave, {})[os.path.normcase(ruta)] = CON_SU_CLAVE % ruta
                if guards:
                    datos = _del_disco(os.path.join(top, ruta)) if blob is None else _del_blob(lector(top), blob, tamanos[blob])
                    propios.revisar(clave, guards, ruta, datos)
            except _SinTiempo:
                for clave_, _, ruta_, *_ in pendientes[n:]:
                    if os.path.normcase(ruta_) not in hallados.get(clave_, {}):
                        sin_revisar.setdefault(clave_, set()).add(os.path.normcase(ruta_))
                return


def _cuantos_sin_revisar(rutas, que_entran=False):
    texto ="1 archivo" if len(rutas) == 1 else "%d archivos" % len(rutas)
    return texto + (" que entra" if len(rutas) == 1 else " que entran") if que_entran else texto


def _secretos_que_entran(comando, cwd, entorno, raiz, config, dialecto, crudo=None):
    if not (GIT.search(comando) and ENTRA_AL_REPO.search(comando)):
        return None, []
    repos = _repos_de_codigo(config, raiz)
    if not repos:
        return None, []
    base = _base(comando)
    codigo = _sin_cuerpos_de_texto(base) if "<<" in base else base
    if os.name == "nt":
        entorno = {k.upper(): v for k, v in entorno.items()}
    variable = (lambda nombre: entorno.get(nombre.upper())) if os.name == "nt" else entorno.get
    pasos = _pasos_de_git(codigo, cwd, variable)
    try:
        pasos += _pasos_de_git(codigo, cwd, variable, dialecto=POWERSHELL if dialecto == POWERSHELL else POSIX)
    except _SinTiempo:
        raise
    except Exception:
        pass
    import pre_commit

    hallados, vistos, arboles, stageados, por_leer, sin_revisar = {}, set(), {}, {}, [], {}
    propios = _Propios(raiz)
    for paso in pasos + [paso._replace(propias=paso.variables + paso.propias) for paso in pasos if paso.variables]:
        firma = _firma([paso])
        if paso.sub not in ("add", "stage", "commit") or firma in vistos:
            continue
        vistos.add(firma)
        carpeta, otras = _carpeta_de_git(paso, variable)
        arbol = _arbol_de(carpeta, otras) if carpeta is not None else None
        clave = next((c for ruta, c in repos if _bajo(config_loader.canonica(arbol), ruta)), None) if arbol else None
        if clave is None:
            continue
        if arbol not in arboles:
            arboles[arbol] = _el_arbol(arbol)
        top, entradas = arboles[arbol]
        if top and paso.sub == "commit" and top not in stageados:
            stageados[top] = _lo_stageado(top)
        for ruta, blob in _lo_que_entra(paso, carpeta, top, entradas, variable, stageados.get(top, {})) if top else []:
            secreto = pre_commit.es_secreto(ruta)
            if secreto:
                hallados.setdefault(clave, {}).setdefault(os.path.normcase(ruta), POR_SU_NOMBRE % ruta)
            de_contenido = propios.de_lo_que_entra(clave, ruta)
            if blob != "" and (not secreto or de_contenido):
                por_leer.append((clave, top, ruta, blob, not secreto, de_contenido))
    pendientes = sorted(dict.fromkeys(por_leer), key=lambda e: ARCHIVO_PROBABLE.search(e[2].rsplit("/", 1)[-1]) is None)
    _leer_lo_que_entra(pendientes, hallados, sin_revisar, propios)
    lineas =[SECRETO_EN_EL_REPO % (clave, ", ".join(rutas_[r] for r in sorted(rutas_))) for clave, rutas_ in hallados.items()]
    lineas += propios.lineas()
    if propios.sin_leer:
        fallas.anotar("guard_comandos", crudo, ValueError(GUARDS_ROTOS_ANOTADO % propios.roto), raiz)
    for clave, rutas_ in sin_revisar.items():
        sin_revisar_ = SIN_REVISAR_CON_GUARDS if clave in propios.con_contenido else SIN_REVISAR_EN_EL_REPO
        lineas.append(sin_revisar_ % (_cuantos_sin_revisar(rutas_, True), clave))
        fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_REVISAR_ANOTADO % (_cuantos_sin_revisar(rutas_), clave)), raiz)
    claves = ([CLAVE_DE_SECRETO] if hallados else []) + propios.claves()
    return "\n".join(lineas), claves + ([CLAVE_DE_SECRETOS_SIN_REVISAR] if sin_revisar else [])


def _con_medio_plazo(funcion, *argumentos):
    global _LIMITE
    limite = _LIMITE
    if limite is not None:
        _LIMITE = time.monotonic() + max(0.0, limite - time.monotonic()) / 2
    try:
        return funcion(*argumentos)
    finally:
        _LIMITE = limite


def _con(motivo, otro):
    return "\n".join(m for m in (motivo, otro) if m)


def decidir(evento, entorno=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO, crudo=None, anotaciones=None):
    global _LIMITE, _DIFERIDAS
    protegidos, comando, raiz = None, None, None
    crudo = evento if crudo is None else crudo
    try:
        _DIFERIDAS = anotaciones
        if not isinstance(evento, Herramienta) or evento.fase != "pre":
            return Permitir()
        comando = evento.comando
        if not comando or not comando.strip():
            return Permitir()
        _LIMITE = time.monotonic() + plazo
        entorno = os.environ if entorno is None else entorno
        cwd = evento.cwd if isinstance(evento.cwd, str) else None
        raiz = raiz_de_instancia(entorno, cwd or os.getcwd())
        if raiz is None:
            return Permitir()
        protegidos = Protegidos.de_instancia(raiz)
        if config_loader.hook_apagado(raiz, "guard_comandos"):
            return Permitir()
        resultado, motivo = analizar(comando, cwd, entorno, protegidos, evento.dialecto)
        if resultado == "block":
            return _bloquear(_mensaje(motivo, comando), _clave_del_motivo(motivo), evento, raiz, host, crudo)
        capa = _escritura_de_capa(evento, comando, cwd, protegidos, entorno, host)
        if capa:
            return _bloquear(_mensaje_de_capa(*capa, comando), CLAVE_DE_CAPA, evento, raiz, host, crudo)
        try:
            nota, vencido = _entrega(comando, cwd, entorno, raiz, evento.dialecto, evento.sesion)
        except Exception as error:
            fallas.anotar("guard_comandos", crudo, error, raiz)
            nota, vencido = None, False
        try:
            secreto, del_secreto = _con_medio_plazo(_secretos_que_entran, comando, cwd or os.getcwd(), entorno, raiz,
                                                    protegidos.config, evento.dialecto, crudo)
        except _SinTiempo:
            secreto, del_secreto = None, []
        except Exception as error:
            fallas.anotar("guard_comandos", crudo, error, raiz)
            secreto, del_secreto = None, []
        if resultado == "ask":
            claves = [CLAVE_DE_SOLO_LECTURA]
            if nota:
                motivo += "\n" + ADEMAS % nota.porque + ("\n" + nota.detalle if nota.detalle else "")
                claves.append(CLAVE_DEL_RECIBO)
            elif vencido:
                motivo += "\n" + SIN_PLAZO_PARA_EL_RECIBO
                claves.append(CLAVE_DEL_RECIBO_SIN_PLAZO)
            return _anotada(_preguntar(_con(motivo, secreto), comando), claves + del_secreto, evento, raiz, host, crudo)
        if nota:
            return _anotada(_preguntar(_con(COMMIT_EN_EL_REPO % (nota.repo, nota.porque) + ("\n" + nota.detalle if nota.detalle else ""),
                                            secreto), comando), [CLAVE_DEL_RECIBO] + del_secreto, evento, raiz, host, crudo)
        pregunta = _sin_plazo_con_recibo(comando, raiz, crudo) if vencido else None
        if pregunta:
            return _anotada(pregunta, (CLAVE_DEL_RECIBO_SIN_PLAZO,), evento, raiz, host, crudo)
        motivo, clave = None, None
        if protegidos.activa and not evento.id_agente:
            motivo, clave = _gh_de_la_sesion_principal(comando, cwd, entorno, protegidos, evento.dialecto), CLAVE_DEL_GH
        if motivo is None and _subagente_sin_writer(evento, raiz):
            motivo, clave = _red_de_un_subagente(evento, comando), CLAVE_DE_RED
        claves = ([clave] if motivo else []) + del_secreto
        motivo = _con(motivo, secreto)
        return _anotada(_preguntar(motivo, comando), claves, evento, raiz, host, crudo) if motivo else Permitir()
    except _SinTiempo:
        if protegidos is not None and protegidos.activa:
            pregunta = _preguntar(_pregunta(protegidos, "(el análisis no terminó dentro del plazo)", "no se puede leer qué git corre",
                                            ROTA if protegidos.rota is not None else None), comando)
            return _anotada(pregunta, (CLAVE_DE_SOLO_LECTURA,), evento, raiz, host, crudo)
        pregunta = _sin_plazo_con_recibo(comando, raiz, crudo)
        if pregunta:
            return _anotada(pregunta, (CLAVE_DEL_RECIBO_SIN_PLAZO,), evento, raiz, host, crudo)
        return _anotada(_sin_lectura_de_un_subagente(evento, comando, "el análisis no terminó dentro del plazo", raiz), (CLAVE_DE_RED,),
                        evento, raiz, host, crudo)
    except (Exception, SystemExit) as error:
        if protegidos is not None and protegidos.activa:
            pregunta = _preguntar(_pregunta(protegidos, "(el guard falló al leerlo)", "error interno: %s" % error,
                                            ROTA if protegidos.rota is not None else None), comando)
            return _anotada(pregunta, (CLAVE_DE_SOLO_LECTURA,), evento, raiz, host, crudo)
        return _anotada(_sin_lectura_de_un_subagente(evento, comando, "el guard falló al leerlo: %s" % error, raiz), (CLAVE_DE_RED,),
                        evento, raiz, host, crudo)
    finally:
        _LIMITE = None
        _DIFERIDAS = None


def correr(evento, entorno=None, plazo=PLAZO_POR_DEFECTO, host=HOST_POR_DEFECTO):
    try:
        return hosts.atender(host, evento, lambda leido: decidir(leido, entorno, plazo, host, crudo=evento), pre_por_defecto=True)
    except (Exception, SystemExit) as error:
        fallas.anotar("guard_comandos", evento, error, entorno=entorno)
        return SILENCIO


def main():
    plazo, host = plazo_de(sys.argv[1:]), host_de(sys.argv[1:])
    return correr_hook(lambda crudo: correr(crudo, plazo=plazo, host=host), hook="guard_comandos")


if __name__ == "__main__":
    sys.exit(main())
