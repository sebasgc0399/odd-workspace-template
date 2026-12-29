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
from odd_ws import hosts, lector, rutas
from odd_ws.capacidades import PRE
from odd_ws.comun import (HOST_POR_DEFECTO, PLAZO_POR_DEFECTO, SILENCIO, buscar_instancia, carpeta_scratch, correr_hook, host_de, id_valido, plazo_de,
                          temporal)
from odd_ws.eventos import POSIX, POWERSHELL, Bloquear, Herramienta, Permitir, Preguntar
from odd_ws.hosts.base import cargar

EMITE = {PRE: (Bloquear, Preguntar)}
DOBLES = re.compile(r'"[^"]*"')
SIMPLES = re.compile(r"'[^']*'")
GIT = re.compile(r"(?i)\bgit\b")
PUSH = re.compile(r"(?i)\bpush\b")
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
RECURSE_EN_UNA_TABLA = re.compile(r"(?i)\brec(?:u|ur|urs|urse)?\b['\"]?\]?\s*=")
PROHIBIDOS = re.compile(r"[$`%(){}<>\[\]?;|&!]")
TILDE = re.compile(r"^~/(.*)$")
UNIDAD = re.compile(r"^([A-Za-z]):/(.*)$")
GIT_BASH = re.compile(r"^/([A-Za-z])(/(.*))?$")
PUNTOS = re.compile(r"^[. ]+$")
RUTA_PEGADA = re.compile(r"(?i)^-(path|literalpath|pspath|lp):(.*)$")
CIERRES = re.compile(r"[)}]+$")
SWITCH_S = re.compile(r"(?i)^(/[a-z](:[^/\s]*)?)*/s(/[a-z](:[^/\s]*)?)*$")
RECURSIVA = re.compile(r"(?i)^(-[dfirv]*r[dfirv]*|--r(e(c(u(r(s(i(v(e)?)?)?)?)?)?)?)?|-r(e(c(u(r(s(e)?)?)?)?)?)?(:\$true)?)$")
ESTILO_CMD = re.compile(r"(?i)^(rd|rmdir|del|erase)$")
BORRAN = ("rm", "remove-item", "ri", "del", "erase", "rd", "rmdir")
SOLO_DE_POWERSHELL = ("remove-item", "ri", "del", "erase", "rd")
REGENERABLES = frozenset(("node_modules", "bower_components", "dist", "build", "target", "bin", "obj", "venv", ".venv", "__pycache__",
                          ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".gradle", ".next", ".nuxt", ".turbo", ".parcel-cache",
                          "coverage", "htmlcov", ".nyc_output", "vendor", "Pods", ".terraform", ".dart_tool", "DerivedData", ".build", "_build",
                          ".svelte-kit", "cmake-build-debug", "cmake-build-release", ".cxx"))
PLAZO_DE_CHECK_IGNORE = 5
PUSH_FORZADO, RESET_HARD, CLEAN_FORZADO, PARCHE_POR_LA_SHELL = "push-forzado", "reset-hard", "clean-f", "parche-de-codex"
RM_RF, REMOVE_ITEM_FORZADO, BORRADO_RECURSIVO = "rm-rf", "remove-item-recurse-force", "borrado-recursivo"
FRENO = "odd-ws frenó el comando y no se %s nada: "
CORRERLO = "Si eso quieres, mira antes `git status` y córrelo tú en tu terminal.\nAgente: no lo hagas por otro camino."
MENSAJES = {
    PUSH_FORZADO: FRENO % "subió" + "un push forzado reemplaza lo que hay en el remoto.\nSi de verdad quieres forzarlo, hazlo tú: mira `git {2}log {0}/{1}`, copia "
                  "el último commit que esperas ver ahí y corre\n  git {2}push --force-with-lease={1}:<ese commit> {0} {1}\nAgente: esto lo corre la persona, "
                  "no tú, tampoco con `--force-with-lease`.",
    RESET_HARD: FRENO % "borró" + "`git reset --hard` descarta sin vuelta atrás lo que no está en un commit.\n" + CORRERLO,
    CLEAN_FORZADO: FRENO % "borró" + "`git clean -f` borra sin vuelta atrás los archivos que no están en git.\n" + CORRERLO,
    PARCHE_POR_LA_SHELL: FRENO % "escribió" + "`codex --codex-run-as-apply-patch` escribe archivos desde la terminal, y ahí no se revisan tus reglas. Tú no tienes "
                         "que hacer nada.\nAgente: usa la herramienta de edición.",
}
PUSH_DE_VARIAS = (FRENO % "subió" + "un push forzado reemplaza o borra lo que hay en el remoto.\nSi eso quieres, mira antes qué hay ahí y córrelo tú en tu "
                  "terminal.\nAgente: esto lo corre la persona, no tú, tampoco con `--force-with-lease`.")
NO_ES_DE_UNA_RAMA = re.compile(r"--(?:de|mi|al|ta|br|pru)|-(?!-)[a-zA-Z]*d|:")
DE_UN_BORRADO = FRENO % "borró" + "{0}.\nSi eso quieres borrar, corre tú el comando en tu terminal.{1}\nAgente: no lo borres por otro camino.{2}"
NO_SE_LEE_QUE_BORRA = "no se puede leer con certeza qué borra"
NO_SE_REGENERA = "el agente solo borra carpetas que se regeneran, como node_modules o dist, y no %s"
SIN_IGNORAR = "git no ignora %s, así que ahí puede haber trabajo tuyo"
CON_SU_REPO = "hay un repo de git dentro de %s"
LLEVA_A_OTRA_CARPETA = "%s es un enlace a otra carpeta y, con la barra al final, se borraría lo que hay en esa"
NO_SE_SUPO = "no se pudo saber si git ignora %s"
CON_GIT_RM = "`git rm -rf` borra los archivos también del disco"
AL_GITIGNORE = " Una que git no ignora y se vuelve a generar sola va en el .gitignore: así el agente puede borrarla."
DONDE_SI_BORRA = " Lo temporal va en una carpeta de `mktemp -d` o en %s: ahí sí puedes borrar, con la ruta completa."
POR_LA_TERMINAL = (FRENO % "escribió" + "iba a escribir %s desde la terminal, y ahí no se revisan las reglas de «%s». Tú no tienes que hacer nada.\n"
                   "Agente: escríbelo con Edit o Write. Para mover o renombrar un archivo que ya está en git, usa `git mv`.")
UN_REMOTO, UNA_RAMA, UNA_CARPETA = re.compile(r"[\w.-]+"), re.compile(r"(?!HEAD$|refs/)[\w./-]+"), re.compile(r"[\w./\\: -]+")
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
RED = ("gh", "curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod", "irm")
MENCIONA_RED = re.compile(r"(?i)(?<![\w-])(%s)(?![\w-])" % "|".join(map(re.escape, RED)))
GH_LECTURAS = {"pr": ("view", "checks", "list", "diff"), "run": ("view", "list")}
GH_API_ESCRIBE = re.compile(r"^(?:-[A-Za-z]*[fFX]|--(?:field|raw-field|method|input)(?:=|$))")
GH_REPO_POR_NOMBRE = re.compile(r"^(?:--repo(?:=|$)|-[A-Za-z]*R)")
NOMBRA_GH_REPO_CITADO = re.compile(r"""(?i)SetEnvironmentVariable\s*\(\s*['"]GH_REPO['"]|['"]env:[\\/]?GH_REPO['"]""")
GH_CON_TEXTO = ("-t", "--title", "-b", "--body", "-F", "--body-file")
GH_PREGUNTA = "gh %s en %s: %s. Confirmar solo si es deliberado y autorizado."
GH_FUERA_DE_LA_LISTA = ("fuera de la lista corta de gh de solo lectura (pr view, pr checks, pr list, pr diff, run view, run list y api "
                        "sin campos ni método)")
GH_POR_NOMBRE = "el repo va por su nombre de GitHub y no por una ruta, así que no se puede saber si es uno de esos"
VARIABLE_DEL_REPO = re.compile(r"(?i)^(?:\$env:)?GIT_(?:DIR|WORK_TREE)(?:=(.*))?$", re.DOTALL)
DEJAN_EL_COMANDO = ("export", "set", "declare", "typeset", "local", "readonly")
GIT_VARIABLE = re.compile(r"(?i)(^|[\s;&|(:])GIT_(CONFIG\w*|EXTERNAL_DIFF|EXEC_PATH|SSH|SSH_COMMAND|ASKPASS|PROXY_COMMAND)\s*=")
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
SUSTITUCION = re.compile(r"^\$(\{?[\w:]+\}?|\(.*\))$")
ALIAS = re.compile(r"(?i)^(set-alias|new-alias|sal|nal|alias|doskey)$")
MENCIONA_GIT = re.compile(r"(?i)git")
NOMBRA_GIT = re.compile(r"(?i)git|\bgh\b|(?<![\w-])(?:%s)(?![\w-])" % "|".join(GIT_AUTORIZA))
AMBIGUO = re.compile(r"""[\\`]['"]|[$]['"]""")
ESPACIO = re.compile(r"\s")
MENCION_ABRE = re.compile(r"^(?:\$\(|[({`!@&]|\d*[<>]+&?)+")
MENCION_CIERRA = re.compile(r"[)}`;]+$")
OPCION_PEGADA = re.compile(r"^-[A-Za-z][\w-]*:(.+)$", re.DOTALL)
SOLO_BARRAS = re.compile(r"^[\\/]+$")
DELIMITA = re.compile(r"[=,]")
NO_ES_RUTA = re.compile(r"[\x00\r\n]")
DOS_PUNTOS = re.compile(r"(^|/)\.\.(/|$)")
ESCAPE_ILEGIBLE = "unas comillas sin cerrar o un escape que el guard no sabe leer"
RUTAS_DE_OTRO = "unas rutas que llegan por xargs o find"
MAX_RUTA = 4096
MAX_PROFUNDIDAD_MENCION = 3
MAX_CITA = 300
ROTA = object()
COMMIT = re.compile(r"(?i)\bcommit\b")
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
RECIBO_ROTO = "el recibo más nuevo de %s no se puede leer, y no se sabe si lo que entra es lo que se revisó"
SALIDA_DEL_RECIBO_ROTO = ("Recibo: %s. Recupéralo en la carpeta de tus reglas con `git checkout -- <ese archivo>`, o rehazlo con `recibo.py --write`, como dice "
                          "/odd-ws:revisar.")
RECIBO_ROTO_ANOTADO = "el recibo %s no se puede leer: esa revisión no cuenta para ningún commit"
COMMIT_EN_EL_REPO = "git commit en el repo %s: %s. Confirmar solo si es deliberado y autorizado."
ADEMAS = "Además, %s."
SIN_PLAZO_PARA_EL_RECIBO = ("Además, no se pudo comprobar dentro del plazo si lo que entra al commit es lo que revisó un recibo "
                            "abierto.")
SIN_PLAZO_CON_RECIBO = ("git commit con %s: no se pudo comprobar dentro del plazo si lo que entra es lo que se revisó. Confirmar solo "
                        "si es deliberado y autorizado; si no, vuelve a correrlo cuando la máquina esté menos cargada.")
SIN_PLAZO_ANOTADO = "el plazo se venció antes de comparar el commit con %s; el guard preguntó"
RUTA_DEL_COMMIT_ILEGIBLE = "una ruta del commit que no se puede leer o que está fuera del repo"
RUTA_DEL_ADD_ILEGIBLE = "git add de una ruta que no se puede leer o que está fuera del repo"
SUSTITUCION_SIN_COMILLAS = "una sustitución sin comillas, que puede no dar ninguna palabra o dar varias"
INCLUYE_SIN_RUTAS = "-i sin rutas"
ENTRA_AL_REPO = re.compile(r"(?i)\b(?:add|stage|commit)\b")
ESTADO_DEL_ARBOL = ("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", "--ignore-submodules=all")
SECRETO_EN_EL_REPO = ("lo que entra al repo «%s» trae lo que no debe salir de tu máquina: %s. Confirmar solo si es deliberado y "
                      "autorizado; si no, déjalo fuera: súmalo al .gitignore o sácalo del stage con `git restore --staged <archivo>`.")
POR_SU_NOMBRE = "%s (su nombre es de un archivo de secretos)"
CON_SU_CLAVE = "%s (tiene una clave privada pegada)"
SIN_REVISAR_EN_EL_REPO = ("no se pudo revisar %s al repo «%s» por una clave privada pegada: no alcanzó el tiempo, o leerlo falló. Confirmar solo si sabes que no "
                          "hay ninguna.")
SIN_REVISAR_ANOTADO = "%s sin revisar en el repo «%s»; el guard preguntó. %s"
SE_VENCIO = "El plazo se venció."
SIN_LISTAR = "no se pudo ver qué entra al repo «%s»: leerlo falló. Confirmar solo si sabes que no lleva una clave ni un archivo de secretos."
SIN_LISTAR_A_TIEMPO = "no alcanzó el tiempo para ver qué entra al repo «%s», y el comando pasó sin revisarse por secretos"
SIN_REVISAR_CON_GUARDS = ("no se pudo revisar %s al repo «%s» por una clave privada pegada ni contra tus guards de contenido: no alcanzó el "
                          "tiempo, o leerlo falló. Confirmar solo si sabes que no hay ninguna clave ni nada que ellos frenarían.")
SECRETO_POR_SUBIR = ("«%s» tiene commits sin subir, hechos desde que odd-ws dejó de correr, y traen lo que no debe salir de tu máquina: %s. Si van en este push, se publican, y "
                     "borrarlo en otro commit no lo saca del historial. Si son de otra rama que ya no usas, bórrala. Confirmar solo si es deliberado y autorizado.")
SIN_ANALIZAR = "el análisis no terminó dentro del plazo y el comando pasó sin revisarse"
SIN_MIRAR_LO_QUE_ENTRA = "no alcanzó el tiempo para buscar secretos en lo que entra, y el comando pasó sin esa revisión"
SIN_BUSCAR = ("odd-ws estuvo un rato sin correr, y no se pudo buscar si lo que vas a subir trae una clave o un archivo de secretos. Confirmar solo si "
              "sabes que no.")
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
NOMBRE_DE_MKTEMP = re.compile(r"(?i)[\\/]tmp\.[a-z0-9]{10}(?:[\\/]|$)")
LEE_UNA_VARIABLE = re.compile(r"\$(?:\{([A-Za-z]\w*)\}|([A-Za-z]\w*))(/.*)?", re.S)
VALOR_LITERAL = r"""(?:"(?:[^"$`\\\r\n]|\\[^"$`\\\r\n])*"|'[^'\r\n]*'|[^\s;&|()<>"'$`\\]+)"""
EMPIEZA_ASIGNANDO = (r"(?:\s*\w+=" + VALOR_LITERAL + r"[ \t]*(?:;|\r?\n))*?\s*NOMBRE=(" + VALOR_LITERAL
                     + r"""|("?)\$\([ \t]*mktemp[ \t]+-d[ \t]*\)\2)[ \t]*(?:;|\r?\n|(&&|\|\|))""")
AL_FONDO = re.compile(r"(?<![&<>])&(?![&>])")
LAS_LLEVA_EL_SHELL = ("PWD", "OLDPWD", "DIRSTACK", "FUNCNAME", "GROUPS", "RANDOM", "SECONDS", "LINENO")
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
PasoDeGit = namedtuple("PasoDeGit", "carpeta propias malas sub args ilegible incierto variables valores", defaults=({},))
FUERZA_SIN_LEER = re.compile(r"(^|\s)(-[A-Za-z]*f[A-Za-z]*(?=\W|$)|--(f|mi)|\+\w)")
SUMA_UN_MAS = re.compile(r"""\$?\(\s*['"]\+""")
FUERZAN = ("force", "force-with-lease", "force-if-includes", "mirror")
NOMBRA_GH_REPO = re.compile(r"(?i)^GH_REPO=|(?:\benv:[\\/]?|\$\{?|%)GH_REPO(?![\w-])")
SEPARA = re.compile(r"(?<!\\)[\s;|&]+")
CommitLeido = namedtuple("CommitLeido", "todo incluye solo amend rutas")
AddLeido = namedtuple("AddLeido", "todo rastreado rutas")
NotaDelRecibo = namedtuple("NotaDelRecibo", "repo porque detalle")

_LIMITE = None
_DIFERIDAS = None


class _SinTiempo(Exception):
    pass


class Motivo(str):
    datos = ()


def _con_datos(motivo, *datos):
    motivo = Motivo(motivo)
    motivo.datos = datos
    return motivo


def _vigente():
    if _LIMITE is not None and time.monotonic() > _LIMITE:
        raise _SinTiempo()


def _es_larga(p, nombres):
    nombre = p[2:].split("=", 1)[0].lower()
    return p.startswith("--") and nombre != "" and any(n.startswith(nombre) for n in nombres)


def _leer_push(args):
    fuerza, posicionales, remoto, k = False, [], [], 0
    while k < len(args):
        p = args[k]
        k += 1
        if _es_larga(p, FUERZAN):
            fuerza = True
        elif p.startswith("--repo="):
            remoto = [p[len("--repo="):]]
        elif PUSH_CON_VALOR.match(p):
            remoto = args[k:k + 1] if p.lower() == "--repo" else remoto
            k += 1
        elif CORTA.match(p):
            letras, con_valor, resto = p[1:].partition("o")
            fuerza = fuerza or "f" in letras.lower()
            k += bool(con_valor) and not resto
        elif not p.startswith("-"):
            posicionales.append(p)
    return fuerza or any(p.startswith("+") or p.opaca and SUMA_UN_MAS.match(p) for p in posicionales[1:]), posicionales or remoto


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
            propias.append(("--" + pegada.group(1), lector.palabra(pegada.group(2), opaca=t.opaca)))
        elif t.lower() in lector.GLOBALES_DE_GIT:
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


def _en_su_carpeta(propias):
    if not propias:
        return ""
    [(global_, carpeta), *otras] = propias
    return '-C "%s" ' % carpeta if global_ == "-C" and not otras and not carpeta.opaca and UNA_CARPETA.fullmatch(carpeta) else None


def _git_destructivo(orden):
    propias, _, _, desde = _globales(orden.leidos)
    palabras = orden.leidos[max(desde - 1, 0):]
    se_sabe = bool(palabras) and palabras[0].lower() in GIT_LECTURA + GIT_AUTORIZA
    for k, p in enumerate(palabras[:1] if se_sabe else palabras):
        sub, args = p.lower() if k == 0 or not p.citada else "", palabras[k + 1:]
        fuerza, a_donde = _leer_push(args) if sub == "push" else (False, ())
        if fuerza:
            return _con_datos(PUSH_FORZADO, None if any(map(NO_ES_DE_UNA_RAMA.match, args)) else _en_su_carpeta(propias), *a_donde)
        if sub == "reset" and any(p.lower().startswith("--h") and "--hard".startswith(p.lower()) for p in args):
            return RESET_HARD
        if sub == "clean" and any(CLEAN_F.fullmatch(p) for p in args):
            return CLEAN_FORZADO
        if sub == "rm" and any(BANDERA_R.search(p) for p in args) and any(BANDERA_F.search(p) for p in args):
            return _con_datos(RM_RF, CON_GIT_RM)
    return None


def _bajo_scratch(pieza, scratch, temporales, casa, barra_separa, suelta):
    if PROHIBIDOS.search(pieza):
        return False
    posix = rutas.PLATAFORMA != "win32"
    if not barra_separa and "\\" in pieza and (posix or suelta):
        return False
    ruta = pieza.replace("\\", "/")
    if not posix and not barra_separa and ruta.startswith("/tmp/tmp."):
        ruta = temporales()[0].replace("\\", "/") + ruta[len("/tmp"):]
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
    return (destino != scratch and config_loader._dentro(destino, scratch)
            or any(config_loader._dentro(destino, base) and NOMBRE_DE_MKTEMP.match(destino, len(base)) is not None for base in temporales()))


def _con_paquetes_que_son_repos(carpeta):
    from pathlib import Path

    return any(next(Path(carpeta).glob(donde), None) for donde in ("*/.git", "*/*/.git"))


def _por_que_no_la_ignora_git(carpeta, nombre):
    import subprocess

    from odd_ws.comun import entorno_git

    padre, existe = os.path.dirname(carpeta), os.path.lexists(carpeta)
    if existe and nombre not in os.listdir(padre):
        return NO_SE_SUPO
    if existe and (os.path.lexists(os.path.join(carpeta, ".git")) or nombre == "vendor" and _con_paquetes_que_son_repos(carpeta)):
        return CON_SU_REPO
    r = subprocess.run(["git", "-C", padre, "check-ignore", "-q", "--", nombre if existe else nombre + "/"], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=PLAZO_DE_CHECK_IGNORE, env=entorno_git())
    return {0: None, 1: SIN_IGNORAR}.get(r.returncode, NO_SE_SUPO)


def _es_un_enlace(ruta):
    padre, nombre = os.path.split(ruta)
    return config_loader.canonica(ruta) != os.path.join(config_loader.canonica(padre), rutas.plegar(os.path.normcase(nombre)))


def _por_que_no_se_regenera(pieza, carpetas, barra_separa):
    pieza = rutas.sin_prefijo_largo(pieza)
    ruta, carpetas = posixpath.normpath(pieza.replace("\\", "/")), dict.fromkeys(carpetas)
    if PROHIBIDOS.search(ruta) or "*" in ruta or (not barra_separa and "\\" in pieza):
        return NO_SE_LEE_QUE_BORRA
    nombre = posixpath.basename(ruta)
    if nombre not in REGENERABLES:
        return NO_SE_REGENERA
    destinos = [rutas.resolver(ruta, carpeta, lambda _: None, logica=True) if carpeta and not rutas.en_una_red_ajena(carpeta) and os.path.isdir(carpeta) else None
                for carpeta in carpetas]
    if not destinos or None in destinos or any(map(rutas.en_una_red_ajena, destinos)):
        return NO_SE_SUPO
    if pieza.endswith(("/", "\\")) and any(_es_un_enlace(destino) for destino in destinos):
        return LLEVA_A_OTRA_CARPETA
    existen = [destino for destino in destinos if os.path.lexists(destino)]
    motivos = [_por_que_no_la_ignora_git(destino, nombre) for destino in existen or destinos]
    pasa = not any(motivos) if existen else None in motivos
    return None if pasa else next(filter(None, motivos))


def _recursiva(token, estilo_cmd):
    token = CIERRES.sub("", token)
    if estilo_cmd and SWITCH_S.match(token):
        return True
    return RECURSIVA.match(token) is not None


def _destinos(orden):
    k, args, solo_rutas = 0, orden.args, False
    while k < len(args):
        p = args[k]
        k += 1
        if solo_rutas or not p.startswith("-"):
            yield p, p.real is not None
        elif p == "--":
            solo_rutas = True
        elif RUTA_PEGADA.match(p):
            yield lector.palabra(RUTA_PEGADA.match(p).group(2)), p.real is not None
        elif lector.PS_CON_VALOR.match(p):
            k += 1


def _sin_citas(texto):
    return SIMPLES.sub(" ", DOBLES.sub(" ", texto))


def _borra(orden, comando, ordenes, impide, powershell):
    if orden.nombre not in BORRAN:
        return None
    estilo = ESTILO_CMD.match(orden.nombre) is not None
    todas = [p for o in ordenes for p in o.args] if orden.tubo else orden.leidos
    con_splat = powershell and RECURSE_EN_UNA_TABLA.search(comando) and any(lector.SPLAT.fullmatch(p) and not p.citada for p in todas)
    if not con_splat and not any(_recursiva(p, estilo) for p in todas):
        return None
    barra_separa = powershell or orden.nombre in SOLO_DE_POWERSHELL
    destinos = [(pieza, suelta) for p, suelta in _destinos(orden) for pieza in _con_su_valor(p, orden, comando).split(",") if pieza]
    porque = NO_SE_LEE_QUE_BORRA
    if destinos and not (orden.tubo or orden.lote or orden.dudosa or orden.previas or orden.bloques or estilo and any(map(SWITCH_S.match, orden.args))):
        razones = {}
        for pieza, suelta in destinos:
            try:
                razon = impide(pieza, barra_separa, suelta, orden)
                if razon:
                    razones.setdefault(razon, {})["`%s`" % pieza] = True
                if razones:
                    _vigente()
            except Exception:
                if not razones:
                    raise
                break
        if not razones:
            return None
        porque = "; ".join(razon.replace("%s", ", ".join(piezas)) for razon, piezas in razones.items())
    for texto in map(_sin_citas, (comando, orden.texto) + ((comando.replace("`", ""),) if powershell else ())):
        if RM.search(texto) and BANDERA_R.search(texto) and BANDERA_F.search(texto):
            return _con_datos(RM_RF, porque)
        if REMOVE_ITEM.search(texto) and RECURSE.search(texto) and FORCE_PS.search(texto):
            return _con_datos(REMOVE_ITEM_FORZADO, porque)
    return _con_datos(BORRADO_RECURSIVO, porque) if orden.lote is None or orden.dudosa or orden.lote.nombre == "find" or orden.tras_un_envoltorio() else None


def _tras_el_cd(pieza, previa, orden):
    if previa is None or previa.nombre != "cd" or len(previa.args) != 1 or previa.args[0].real is not None or orden.powershell:
        return ""
    if (orden.tras != "&&" or previa.tras == "||" or previa.ambito != orden.ambito or previa.previas or previa.tubo or previa.dudosa
            or ENLAZA.search(orden.texto)):
        return ""
    ruta = previa.args[0] + "/" + pieza
    return ruta if rutas.es_relativa(pieza.replace("\\", "/")) and not DOS_PUNTOS.search(ruta.replace("\\", "/")) else ""


def _con_su_valor(p, orden, comando):
    leida = LEE_UNA_VARIABLE.fullmatch(p)
    if leida is None or not p.citada or orden.texto != comando or orden.powershell:
        return p
    nombre, resto = leida.group(1) or leida.group(2), leida.group(3) or ""
    asigna = re.match(EMPIEZA_ASIGNANDO.replace("NOMBRE", nombre), comando)
    if asigna is None or asigna.group(3) and AL_FONDO.search(comando) or DOS_PUNTOS.search(resto.replace("\\", "/")):
        return p
    activos = _dolares_activos(comando)
    if (activos is None or nombre in ESPECIALES_DE_ZSH + LAS_LLEVA_EL_SHELL or "IFS" in comando
            or not _nada_asigna(comando[asigna.end():]) or not _solo_se_lee(comando, activos, nombre, asigna.end())):
        return p
    valor = asigna.group(1)
    if valor.lstrip('"').startswith("$"):
        return p if resto else "/tmp" + CARPETA_DE_MKTEMP
    valor = valor.strip("\"'")
    return p if ESPACIO.search(valor) else valor + resto


def _capa_1(ordenes, comando, cwd, entorno, powershell):
    carpeta = carpeta_scratch(entorno)
    scratch = config_loader.canonica(carpeta) if carpeta else None
    casa = entorno.get("HOME") or entorno.get("USERPROFILE")
    def temporales():
        return [config_loader.canonica(base) for base in (rutas.PLATAFORMA != "win32" and "/tmp", temporal(entorno)) if base]

    def impide(pieza, barra_separa, suelta, orden):
        if scratch is not None and any(_bajo_scratch(ruta, scratch, temporales, casa, barra_separa, suelta)
                                       for ruta in (pieza, _tras_el_cd(pieza, previas.get(orden), orden))):
            return None
        return _por_que_no_se_regenera(pieza, orden.visitadas if cwd else (), barra_separa)

    previas = dict(zip(ordenes[1:], ordenes))
    for orden in (anidada for orden in ordenes for anidada in orden.anidadas(("git",) + BORRAN)):
        _vigente()
        motivo = _git_destructivo(orden) if orden.nombre == "git" else None
        if motivo:
            return _con_datos(motivo, *motivo.datos, carpeta) if motivo == RM_RF else motivo
        if any(not p.citada and p.lower() == "--codex-run-as-apply-patch" for p in orden.palabras):
            return PARCHE_POR_LA_SHELL
        motivo = _borra(orden, comando, ordenes, impide, powershell)
        if motivo:
            return _con_datos(motivo, *motivo.datos, carpeta)
    return None


class Protegidos:
    def __init__(self, config=None, rota=None, falta=None):
        self.config = config
        self.rota = rota
        self.falta = falta
        self.arboles = []
        for clave, repo in ((config or {}).get("repos") or {}).items():
            if repo.get("agent_readonly") is True:
                for ruta in [repo["path"], *repo.get("worktrees", [])]:
                    self.arboles.append((config_loader.canonica(ruta), clave))
        self.conocidas = [config_loader.canonica(ruta) for ruta in config_loader.carpetas_de(config)] if falta else []
        self.activa = rota is not None or falta is not None or bool(self.arboles)
        self._carpetas, self._menciones, self._reales = {}, {}, {}

    @classmethod
    def de_instancia(cls, raiz):
        try:
            config, ausentes = config_loader.lo_que_hay(raiz)
            return cls(config, falta=next((ausente.motivo for ausente in ausentes.values() if ausente.valores.get("agent_readonly") is True), None))
        except config_loader.ConfigRota as error:
            return cls(None, str(error))
        except Exception as error:
            return cls(None, "%s: %s" % (type(error).__name__, error))

    def _canonica(self, ruta):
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
        return next((clave for arbol, clave in self.arboles if _bajo(c, arbol)), None) or self._desconocida(c)

    def _desconocida(self, canonica):
        return None if self.falta is None or any(_bajo(canonica, conocida) for conocida in self.conocidas) else ROTA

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
            for pieza in filter(None, SEPARA.split(texto)):
                _vigente()
                clave = self.menciona(pieza, cwd, variable, profundidad + 1)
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
        if clave is ROTA and self.rota is None:
            return ("una carpeta que la configuración no reconoce, y que puede ser un repo que el agente solo lee (%s)" % self.falta)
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


def _donde_corre(git, clave, prot, variable):
    if git.nombre != "git" or clave not in (None, ROTA):
        return clave
    carpeta, otras = _carpeta_de_git(PasoDeGit(git.carpeta, _globales(git.args)[0], *[None] * 6), variable)
    if carpeta is None:
        return clave
    return ROTA if any(prot.del_cwd(ruta) is ROTA for ruta in (carpeta, *(ruta for _, ruta in otras))) else None


def _invocacion(av, ambiente, prot, cwd, variable):
    propias, malas, sub, i = _globales(av)
    mala = malas[-1] if malas else ""
    clave, absoluta = prot.propias(propias, cwd, variable)
    if clave is None and (absoluta and ambiente is not ROTA or ambiente is None):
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


def _nombra(ordenes, variable):
    return any(variable.search(" ".join(orden.palabras)) for orden in ordenes)


def _menciona(ordenes, cwd, variable, prot):
    for orden in ordenes:
        for p in orden.palabras + orden.salidas:
            if not (orden.nombre == "git" and p.citada and ESPACIO.search(p)):
                clave = prot.menciona(p, cwd, variable)
                if clave is not None:
                    return clave
    return None


def _sin_cuerpos(ordenes, texto):
    for cuerpo in (cuerpo for orden in ordenes for cuerpo in orden.cuerpos):
        texto = texto.replace(cuerpo, "")
    return texto


def _texto_de(ordenes):
    return " ; ".join(" ".join(orden.palabras) for orden in ordenes)


def _capa_2(ordenes, comando, cwd, variable, prot, sobran):
    propia = prot.del_cwd(cwd)
    clave = propia if propia is not None else _menciona(ordenes, cwd, variable, prot)
    if clave is not None and MENCIONA_GIT.search(comando):
        if _nombra(ordenes, GIT_VARIABLE):
            return _pregunta(prot, "(con una variable GIT_* que equivale a -c o nombra un programa)",
                             "puede ejecutar cualquier comando", clave)
        if any(o.dudosa for o in ordenes) or AMBIGUO.search(_sin_cuerpos(ordenes, comando)):
            return _pregunta(prot, "(comillas escapadas o ambiguas)", "no se puede leer qué git corre", clave)
    if clave is not None and NOMBRA_GIT.search(_texto_de(sobran)):
        return _pregunta(prot, "(un comando en una variable o una sustitución)", "no se puede leer si es git ni qué hace", clave)
    for orden in ordenes:
        if clave is not None and ALIAS.search(orden.nombre) and any(MENCIONA_GIT.search(p) for p in orden.args):
            return _pregunta(prot, "(un alias hacia git)", "no se puede leer si es git ni qué hace", clave)
        for git in [orden] if orden.nombre == "git" else orden.anidadas(("git",)):
            ambiente = clave if prot.falta is None else _donde_corre(git, clave, prot, variable)
            motivo = _invocacion(git.args, ambiente, prot, cwd, variable) if git.nombre == "git" else None
            if motivo:
                return motivo
    return None


def _entorno(entorno):
    entorno = os.environ if entorno is None else entorno
    return {k.upper(): v for k, v in entorno.items()} if os.name == "nt" else entorno


def _variable_de(entorno):
    return (lambda nombre: entorno.get(nombre.upper())) if os.name == "nt" else entorno.get


def analizar(comando, cwd=None, entorno=None, protegidos=None, herramienta=None, ordenes=None, sobran=None):
    entorno = _entorno(entorno)
    variable, powershell = _variable_de(entorno), herramienta in ("PowerShell", POWERSHELL)
    if ordenes is None:
        ordenes = list(lector.leer(comando, powershell, cwd, variable, _vigente))
        sobran = lector.releer(comando, powershell, ordenes, cwd, variable, _vigente)
    motivo = (_capa_1(ordenes, comando, cwd, entorno, powershell) or _capa_1(sobran, comando, cwd, entorno, powershell)
              or _sin_leer(_texto_de(sobran)))
    if motivo:
        return "block", motivo
    motivo = _capa_2(ordenes, comando, cwd, variable, protegidos, sobran) if protegidos is not None and protegidos.activa else None
    return ("ask", motivo) if motivo else (None, None)


def _recortado(comando):
    return comando if len(comando) <= MAX_CITA else comando[:MAX_CITA] + "…"


def _cita(comando):
    if not isinstance(comando, str):
        return ""
    return "\nComando: «%s»" % _recortado(comando)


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
    if motivo not in MENSAJES:
        porque, carpeta = getattr(motivo, "datos", None) or (NO_SE_LEE_QUE_BORRA, None)
        texto = DE_UN_BORRADO.format(porque, AL_GITIGNORE if SIN_IGNORAR.partition("%s")[0] in porque else "",
                                     DONDE_SI_BORRA % carpeta.replace("\\", "/") if carpeta else "")
    elif motivo == PUSH_FORZADO:
        donde, remoto, *ramas = [*(getattr(motivo, "datos", None) or ("",)), ""]
        ramas = ramas[:-1]
        texto = PUSH_DE_VARIAS if donde is None else MENSAJES[motivo].format(
            remoto if UN_REMOTO.fullmatch(remoto) else "<remoto>", ramas[0] if len(ramas) == 1 and UNA_RAMA.fullmatch(ramas[0]) else "<rama>", donde)
    else:
        texto = MENSAJES[motivo]
    return texto + _cita(comando)


def _preguntar(motivo, comando):
    return Preguntar("guard-comandos pregunta antes de correr el comando: " + motivo + _cita(comando))


def _mensaje_de_capa(ruta, capa, comando):
    return POR_LA_TERMINAL % (ruta, capa) + _cita(comando)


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


def _red_de_un_subagente(evento, ordenes):
    orden = next(iter(_de_red(ordenes)), None)
    return None if orden is None else _motivo_de_red("%s sale a la red" % orden.programa, evento.agente)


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


def _de_red(ordenes):
    return [o for o in ordenes if o.nombre in RED and not (len(o.args) == 1 and VERSION.search(o.args[0]))]


def _nombra_gh_repo(orden):
    exporta = orden.nombre in DEJAN_EL_COMANDO
    return any(NOMBRA_GH_REPO.search(p) for k, p in enumerate(orden.palabras) if not p.citada or exporta or k < len(orden.previas))


def _repo_del_gh(ordenes, cwd, variable, prot):
    if prot.rota is not None:
        return ROTA
    carpetas = [cwd] + ordenes[-1].visitadas
    for orden in ordenes:
        carpetas.append(orden.carpeta)
        propias = _variables_del_repo(orden.args if orden.nombre in DEJAN_EL_COMANDO else orden.previas)
        if orden.nombre == "git":
            propias += _globales(orden.args)[0]
        if propias:
            carpeta, otras = _carpeta_de_git(PasoDeGit(orden.carpeta, propias, *[None] * 6), variable)
            carpetas += [ruta for _, ruta in otras] or [carpeta]
    for carpeta in filter(None, dict.fromkeys(carpetas)):
        clave = prot.del_cwd(carpeta)
        if clave is not None:
            return clave
    if None in carpetas or _nombra(ordenes, VARIABLE_DE_REPO):
        return _menciona([o for o in ordenes if o.nombre != "gh" and o.nombre not in lector.SHELLS], cwd, variable, prot)
    return None


def _gh_de_la_sesion_principal(ordenes, cwd, variable, prot):
    llamadas = [o for o in _de_red(ordenes) if o.nombre == "gh"]
    mirada = []
    citado = llamadas and any(map(NOMBRA_GH_REPO_CITADO.search, {o.texto for o in ordenes}))
    por_nombre = "GH_REPO" if citado or any(map(_nombra_gh_repo, ordenes)) or variable("GH_REPO") else None
    for orden in llamadas:
        delante, av = _repo_delante(orden.args)
        if _lectura_de_gh(av):
            continue
        que = _verbo_de_gh(av)
        opcion = delante or next(("--repo" if t.startswith("--") else "-R" for t in _sin_valores_de_texto(av)
                                  if GH_REPO_POR_NOMBRE.search(t)), por_nombre)
        if opcion:
            return GH_PREGUNTA % ("%s con %s" % (que, opcion), prot.donde(ROTA if prot.rota is not None else None), GH_POR_NOMBRE)
        mirada = mirada or [_repo_del_gh(ordenes, cwd, variable, prot)]
        if mirada[0] is not None:
            return GH_PREGUNTA % (que, prot.donde(mirada[0]), GH_FUERA_DE_LA_LISTA)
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


def _nada_asigna(texto):
    texto = _sin_comillas(FRASE_O_ESCAPE.sub(_frase_literal, texto))
    if CAMBIA_EN_ZSH.search(texto) or ENLAZA.search(texto):
        return False
    return all(cambia.group(0) == "printf" and not texto[cambia.end():].lstrip().startswith("-")
               for cambia in CAMBIA_UNA_VARIABLE.finditer(texto))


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
    return _nada_asigna(texto[m.end():]) and all(_solo_se_lee(texto, activos, otro, m.end()) for otro in nombres)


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
                    return ruta if temporal else verificar_capa._nombre_sin_git(ruta, protegidos.config), clase[0]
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
    opaca = next((i for i, t in enumerate(args) if t.opaca), len(args))
    while k < len(args):
        t = args[k]
        k += 1
        if fin or t == "-" or not t.startswith("-"):
            rutas_.append(t)
            sin_leer = sin_leer or t.opaca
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
        return ILEGIBLE, SUSTITUCION_SIN_COMILLAS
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
    if any(r.opaca for r in rutas_):
        return ILEGIBLE, RUTA_DEL_ADD_ILEGIBLE
    if any(COMODIN_DE_RUTA.search(r) for r in rutas_):
        return ILEGIBLE, "git add con una ruta con comodín o con magia de pathspec"
    return MODELO, AddLeido("A" in efectos, "u" in efectos, rutas_)


def _variables_del_repo(palabras):
    salida = []
    for p in palabras:
        m = VARIABLE_DEL_REPO.match(p)
        if m and m.group(1):
            salida.append(("--git-dir" if m.group(0).split("=", 1)[0].upper().endswith("_DIR") else "--work-tree", m.group(1)))
    return salida


def _pasos_de_git(ordenes, de_bash=False):
    salida = []
    for orden in ordenes:
        if orden.nombre == "git":
            args = [p if p.real is None or not de_bash else lector.palabra(p.real, p.citada, p.opaca) for p in orden.args]
            propias, malas, sub, i = _globales(args)
            incierto = SUSTITUCION_SIN_COMILLAS if any(p.opaca for p in args) else None
            de_otro = orden.lote is not None and orden.lote.nombre == "find" or any(lector.nombre_de(p) == "xargs" for p in orden.previas)
            ilegible = ESCAPE_ILEGIBLE if orden.dudosa else RUTAS_DE_OTRO if de_otro and sub.lower() in ("add", "stage", "commit") else None
            salida.append(PasoDeGit(orden.carpetas[-de_bash], propias, malas, sub.lower(), args[i:], ilegible, incierto,
                                    _variables_del_repo(orden.previas), orden.valores))
    return salida


def _lecturas_de_git(ordenes):
    lecturas = [_pasos_de_git(ordenes)]
    if any(len(orden.carpetas) > 1 or any(p.real is not None for p in orden.args) for orden in ordenes if orden.nombre == "git"):
        lecturas.append(_pasos_de_git(ordenes, True))
    return lecturas


def _carpeta_de_git(paso, variable):
    variable = lector.con_sus_valores(paso.valores, variable)
    carpeta, otras = paso.carpeta, []
    for opcion, texto in paso.propias:
        if opcion != "-C":
            otras.append((opcion.lower(), texto))
        elif texto and not getattr(texto, "opaca", False):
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
    if any(map(rutas.en_una_red_ajena, (carpeta, *(ruta for _, ruta in resueltas)))):
        return None, ()
    return carpeta, tuple(resueltas)


def _clave_de_archivo(ruta):
    padre, nombre = os.path.split(ruta.rstrip("/\\"))
    if not nombre:
        return os.path.normcase(rutas.real(ruta))
    archivo = os.path.join(rutas.real(padre or "."), nombre)
    return os.path.normcase(archivo if os.path.islink(archivo) else rutas.en_el_disco(archivo) or archivo)


def _relativa(texto, carpeta, clave_top, variable):
    ruta = rutas.resolver(texto, carpeta, variable)
    if ruta is None or rutas.en_una_red_ajena(ruta):
        return None
    try:
        rel = rutas.como_git(os.path.relpath(_clave_de_archivo(ruta), clave_top))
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
    while not os.path.isdir(arbol) and os.path.dirname(arbol) != arbol:
        arbol = os.path.dirname(arbol)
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


def _el_roto_que_cuenta(rotos, clave_top, activo, de_codigo):
    en_la_config = any(_bajo(clave_top, ruta) for ruta in de_codigo)
    return next((r for r in rotos if (clave_top not in r.legibles or r.orden > r.legibles[clave_top])
                 and (clave_top in r.sin_sellar or r.ticket == activo and (en_la_config or clave_top in r.legibles))), None)


def _revisar_un_commit(recibo, comando, ordenes, pasos, indice, abiertos, contexto):
    cwd, variable, dialecto, instancia, activo, rotos, de_codigo = contexto
    paso = pasos[indice]
    tipo, leido = (ILEGIBLE, paso.ilegible) if paso.ilegible else _leer_commit(paso.args)
    carpeta, otras = _carpeta_de_git(paso, variable)
    arbol = _arbol_de(carpeta, otras) if carpeta is not None else None
    if tipo == NINGUNO or arbol is None or not (rotos or any(_bajo(recibo._clave_ruta(arbol), a.clave) for a in abiertos)):
        return None
    top, ajeno = _raiz_del_repo(recibo, carpeta, otras, arbol)
    if top is None:
        return None
    clave_top = recibo._clave_ruta(top)
    candidatos = [a for a in abiertos if a.clave == clave_top]
    if _bajo(instancia, clave_top):
        return None
    roto = _el_roto_que_cuenta(rotos, clave_top, activo, de_codigo)
    if roto:
        return NotaDelRecibo(top, RECIBO_ROTO % roto.ticket, SALIDA_DEL_RECIBO_ROTO % roto.archivo.replace("\\", "/"))
    if not candidatos:
        return None
    elegido = max(candidatos, key=lambda a: (a.orden, a.ticket == activo, a.ticket))
    malas = [m for m in paso.malas if m != "-c" and m.lower() != "--config-env"]
    motivo = (ajeno or (leido if tipo == ILEGIBLE else None) or ("la opción global %s" % malas[0] if malas else None)
              or ("una variable GIT_INDEX_FILE, GIT_DIR o GIT_WORK_TREE" if _nombra(ordenes, VARIABLE_DE_REPO) else None))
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
                  tuple((a.opaca, a) for a in paso.args), paso.ilegible, paso.incierto) for paso in pasos)


def _recibos_abiertos(raiz, rotos=None):
    from odd_ws import entregas

    tickets = [(nombre, os.path.join(str(raiz), convencion.TICKETS, nombre)) for nombre in entregas.activos(raiz)]
    if not tickets:
        return []
    import recibo

    return recibo.recibos_abiertos(tickets, rotos)


def _sin_plazo_con_recibo(comando, raiz, crudo):
    if raiz is None or not (COMMIT.search(comando) and GIT.search(comando)):
        return None
    tickets = sorted({abierto.ticket for abierto in _recibos_abiertos(raiz)})
    if not tickets:
        return None
    de = ("un recibo abierto de %s" if len(tickets) == 1 else "recibos abiertos de %s") % ", ".join(tickets)
    fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_PLAZO_ANOTADO % de), raiz)
    return _preguntar(SIN_PLAZO_CON_RECIBO % de, comando)


def _revisar_los_commits(comando, ordenes, cwd, variable, raiz, dialecto, sesion, config, crudo):
    lecturas = _lecturas_de_git(ordenes)
    rotos = []
    abiertos = _recibos_abiertos(raiz, rotos) if any(paso.sub == "commit" for paso in lecturas[0]) else []
    if not (abiertos or rotos):
        return None
    import recibo

    de_codigo = [recibo._clave_ruta(ruta) for ruta, _ in _repos_de_codigo(config)] if rotos else ()
    contexto = (cwd, variable, dialecto, recibo._clave_ruta(str(raiz)), _ticket_activo(raiz, sesion), rotos, de_codigo)
    try:
        with recibo.plazo(_LIMITE):
            for pasos, indice in [(pasos, i) for pasos in lecturas for i, paso in enumerate(pasos) if paso.sub == "commit"]:
                nota = _revisar_un_commit(recibo, comando, ordenes, pasos, indice, abiertos, contexto)
                if nota is None and pasos[indice].incierto and _leer_commit(pasos[indice].args) != (NINGUNO, None):
                    sin_leer = pasos[:indice] + [pasos[indice]._replace(ilegible=pasos[indice].incierto)]
                    nota = _revisar_un_commit(recibo, comando, ordenes, sin_leer, indice, abiertos, contexto)
                if nota:
                    return nota
    except recibo.SinTiempo:
        raise _SinTiempo()
    for roto in rotos:
        fallas.anotar_una_vez("guard_comandos", crudo, ValueError(RECIBO_ROTO_ANOTADO % os.path.relpath(roto.archivo, raiz).replace("\\", "/")), raiz)
    return None


def _entrega(comando, ordenes, cwd, variable, raiz, dialecto, sesion, config=None, crudo=None):
    try:
        return (_revisar_los_commits(comando, ordenes, cwd, variable, raiz, dialecto, sesion, config, crudo) if COMMIT.search(comando) and GIT.search(comando)
                else None), False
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


def _repos_de_codigo(config):
    repos = []
    for clave, repo in ((config or {}).get("repos") or {}).items():
        for ruta in [repo.get("path"), *repo.get("worktrees", [])]:
            if isinstance(ruta, str) and ruta:
                repos.append((config_loader.canonica(ruta), clave))
    return repos


def _el_arbol(arbol):
    top = os.path.abspath(arbol)
    while not os.path.lexists(os.path.join(top, ".git")) and os.path.dirname(top) != top:
        top = os.path.dirname(top)
    if not os.path.lexists(os.path.join(top, ".git")):
        return None, []
    estado = _git_que_lee(arbol if os.path.isdir(arbol) else top, *ESTADO_DEL_ARBOL)
    if estado is None:
        raise OSError("git status no pudo leer %s" % top)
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
        self.reglas = config_loader.canonica(os.path.join(str(raiz), convencion.REGLAS))

    def _leidos(self):
        if self.guards is None:
            try:
                self.guards = convencion.leer_guards(self.raiz)
            except convencion.GuardsRotos as error:
                self.guards, self.roto = [], str(error)
            except Exception as error:
                self.guards, self.roto = [], "%s: %s" % (type(error).__name__, error)
        return self.guards

    def _cita_el_error(self, top, ruta):
        return _bajo(config_loader.canonica(os.path.join(top, ruta)), self.reglas)

    def de_lo_que_entra(self, clave, top, ruta):
        de_contenido = []
        for guard in self._leidos():
            if (guard.repos is None or clave in guard.repos) and (guard.nombre is None or guard.nombre.search(ruta)):
                if guard.contenido is None:
                    self.cae(clave, guard, ruta)
                else:
                    de_contenido.append(guard)
        if self.roto is not None and clave not in self.sin_leer:
            self.sin_leer.append(clave)
        if not de_contenido or self._cita_el_error(top, ruta):
            return ()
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

    salida = _git_que_lee(top, *pre_commit.SIN_TOCAR_EL_INDICE, *pre_commit.LO_STAGEADO)
    if salida is None:
        raise OSError("git diff no pudo leer %s" % top)
    partes = salida.split("\0")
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
    sueltas = [] if modelo or not agrega else [a for a in paso.args if not (a.opaca or a.startswith("-"))]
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
    por = None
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
                return por or SE_VENCIO
            except Exception as error:
                sin_revisar.setdefault(clave, set()).add(os.path.normcase(ruta))
                lectores.pop(top, None)
                por = por or "%s: %s" % (type(error).__name__, error)
    return por


def _cuantos_sin_revisar(rutas, que_entran=False):
    texto ="1 archivo" if len(rutas) == 1 else "%d archivos" % len(rutas)
    return texto + (" que entra" if len(rutas) == 1 else " que entran") if que_entran else texto


def _secretos_que_entran(comando, ordenes, variable, raiz, config, crudo=None):
    if not (GIT.search(comando) and ENTRA_AL_REPO.search(comando)):
        return None, [], None
    repos = _repos_de_codigo(config)
    if not repos:
        return None, [], None
    pasos = sum(_lecturas_de_git(ordenes), [])
    import pre_commit

    hallados, vistos, arboles, stageados, por_leer, sin_revisar, sin_listar = {}, set(), {}, {}, [], {}, {}
    sin_mirar = None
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
        try:
            if arbol not in arboles:
                arboles[arbol] = _el_arbol(arbol)
            top, entradas = arboles[arbol]
            if top and paso.sub == "commit" and top not in stageados:
                stageados[top] = _lo_stageado(top)
            entran = _lo_que_entra(paso, carpeta, top, entradas, variable, stageados.get(top, {})) if top else []
        except _SinTiempo:
            sin_mirar = clave
            break
        except Exception as error:
            fallas.anotar("guard_comandos", crudo, error, raiz)
            sin_listar[clave] = SIN_LISTAR % clave
            arboles[arbol] = None, []
            continue
        for ruta, blob in entran:
            secreto = pre_commit.es_secreto(ruta)
            if secreto:
                hallados.setdefault(clave, {}).setdefault(os.path.normcase(ruta), POR_SU_NOMBRE % ruta)
            de_contenido = propios.de_lo_que_entra(clave, top, ruta)
            if blob != "" and (not secreto or de_contenido):
                por_leer.append((clave, top, ruta, blob, not secreto, de_contenido))
    pendientes = sorted(dict.fromkeys(por_leer), key=lambda e: ARCHIVO_PROBABLE.search(e[2].rsplit("/", 1)[-1]) is None)
    por = _leer_lo_que_entra(pendientes, hallados, sin_revisar, propios)
    lineas = [SECRETO_EN_EL_REPO % (clave, ", ".join(rutas_[r] for r in sorted(rutas_))) for clave, rutas_ in hallados.items()]
    lineas += propios.lineas()
    if propios.sin_leer:
        fallas.anotar("guard_comandos", crudo, ValueError(GUARDS_ROTOS_ANOTADO % propios.roto), raiz)
    for clave, rutas_ in sin_revisar.items():
        sin_revisar_ = SIN_REVISAR_CON_GUARDS if clave in propios.con_contenido else SIN_REVISAR_EN_EL_REPO
        lineas.append(sin_revisar_ % (_cuantos_sin_revisar(rutas_, True), clave))
        fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_REVISAR_ANOTADO % (_cuantos_sin_revisar(rutas_), clave, por)), raiz)
    lineas += sin_listar.values()
    claves = ([CLAVE_DE_SECRETO] if hallados else []) + propios.claves()
    return "\n".join(lineas), claves + ([CLAVE_DE_SECRETOS_SIN_REVISAR] if sin_revisar or sin_listar else []), sin_mirar


def _secretos_por_subir(ordenes, variable, config, entorno):
    pasos = [paso for paso in sum(_lecturas_de_git(ordenes), []) if paso.sub == "push"]
    if not pasos:
        return None, []
    from odd_ws import sin_python

    desde = sin_python.desde(config, entorno)
    if desde is None:
        return None, []
    lineas, claves = [], []
    for arbol, remoto in dict.fromkeys((_arbol_de(*_carpeta_de_git(paso, variable)), (*_leer_push(paso.args)[1], "")[0]) for paso in pasos):
        hallados, falta = sin_python.por_subir(arbol, remoto, desde, _LIMITE) if arbol else ([], True)
        if hallados:
            lineas.append(SECRETO_POR_SUBIR % (os.path.basename(os.path.normpath(arbol)), ", ".join(hallados)))
            claves.append(CLAVE_DE_SECRETO)
        if falta:
            lineas.append(SIN_BUSCAR)
            claves.append(CLAVE_DE_SECRETOS_SIN_REVISAR)
    return "\n".join(dict.fromkeys(lineas)), list(dict.fromkeys(claves))


def _push_sin_buscar(comando, protegidos, entorno):
    if not (GIT.search(comando) and PUSH.search(comando)):
        return False
    try:
        from odd_ws import sin_python

        return sin_python.desde(protegidos.config, entorno) is not None
    except Exception:
        return True


def _sin_nada_que_preguntar(evento, comando, porque, error, entorno, raiz, host, crudo):
    decision = _sin_lectura_de_un_subagente(evento, comando, porque, raiz)
    if isinstance(decision, Permitir):
        fallas.anotar("guard_comandos", crudo, error, raiz, entorno)
    return _anotada(decision, (CLAVE_DE_RED,), evento, raiz, host, crudo)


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


def _sin_leer(comando):
    texto = comando.replace("`", "")
    if GIT.search(texto):
        if PUSH.search(texto) and FUERZA_SIN_LEER.search(texto):
            return PUSH_FORZADO
        if RESET.search(texto) and HARD.search(texto):
            return RESET_HARD
        if CLEAN.search(texto) and CLEAN_F.search(texto):
            return CLEAN_FORZADO
    if RM.search(texto) and BANDERA_R.search(texto):
        return RM_RF if BANDERA_F.search(texto) else BORRADO_RECURSIVO
    return REMOVE_ITEM_FORZADO if REMOVE_ITEM.search(texto) and RECURSE.search(texto) else None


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
        busqueda = buscar_instancia(entorno, cwd or os.getcwd())
        raiz = busqueda.raiz or config_loader.con_la_config_rota(busqueda)
        if raiz is None and busqueda.sin_aceptar is None:
            return Permitir()
        if raiz is None:
            resultado, motivo = analizar(comando, cwd, entorno, None, evento.dialecto)
            return Bloquear(_mensaje(motivo, comando)) if resultado == "block" else Permitir()
        protegidos = Protegidos.de_instancia(raiz)
        rutas.son_propias(cwd, raiz, *(config_loader.carpetas_de(protegidos.config) if protegidos.config else ()))
        if config_loader.hook_apagado(raiz, "guard_comandos"):
            return Permitir()
        variable = _variable_de(_entorno(entorno))
        ordenes = list(lector.leer(comando, evento.dialecto == POWERSHELL, cwd or os.getcwd(), variable, _vigente))
        sobran = lector.releer(comando, evento.dialecto == POWERSHELL, ordenes, cwd or os.getcwd(), variable, _vigente)
        resultado, motivo = analizar(comando, cwd, entorno, protegidos, evento.dialecto, ordenes, sobran)
        for orden in [anidada for sobra in sobran for anidada in sobra.anidadas(("git",) + RED)]:
            orden.dudosa = False
            ordenes += [orden] if orden.nombre in ("git",) + RED else []
        if resultado == "block":
            return _bloquear(_mensaje(motivo, comando), motivo, evento, raiz, host, crudo)
        capa = _escritura_de_capa(evento, comando, cwd, protegidos, entorno, host)
        if capa:
            return _bloquear(_mensaje_de_capa(*capa, comando), CLAVE_DE_CAPA, evento, raiz, host, crudo)
        try:
            nota, vencido = _entrega(comando, ordenes, cwd or os.getcwd(), variable, raiz, evento.dialecto, evento.sesion, protegidos.config, crudo)
        except Exception as error:
            fallas.anotar("guard_comandos", crudo, error, raiz)
            nota, vencido = None, False
        try:
            secreto, del_secreto, sin_mirar = _con_medio_plazo(_secretos_que_entran, comando, ordenes, variable, raiz, protegidos.config, crudo)
        except _SinTiempo:
            fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_MIRAR_LO_QUE_ENTRA), raiz)
            secreto, del_secreto, sin_mirar = None, [], None
        except Exception as error:
            fallas.anotar("guard_comandos", crudo, error, raiz)
            secreto, del_secreto, sin_mirar = None, [], None
        if sin_mirar:
            fallas.anotar("guard_comandos", crudo, TimeoutError(SIN_LISTAR_A_TIEMPO % sin_mirar), raiz)
        por_subir, del_push = _secretos_por_subir(ordenes, variable, protegidos.config, entorno)
        secreto, del_secreto = _con(secreto, por_subir), del_secreto + del_push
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
            motivo, clave = _gh_de_la_sesion_principal(ordenes, cwd, variable, protegidos), CLAVE_DEL_GH
        if motivo is None and _subagente_sin_writer(evento, raiz):
            motivo, clave = _red_de_un_subagente(evento, ordenes), CLAVE_DE_RED
        claves = ([clave] if motivo else []) + del_secreto
        motivo = _con(motivo, secreto)
        return _anotada(_preguntar(motivo, comando), claves, evento, raiz, host, crudo) if motivo else Permitir()
    except _SinTiempo:
        motivo = _sin_leer(comando)
        if motivo:
            return _bloquear(_mensaje(motivo, comando), motivo, evento, raiz, host, crudo)
        if protegidos is not None and _push_sin_buscar(comando, protegidos, entorno):
            return _anotada(_preguntar(SIN_BUSCAR, comando), (CLAVE_DE_SECRETOS_SIN_REVISAR,), evento, raiz, host, crudo)
        if protegidos is not None and protegidos.activa and GIT.search(comando):
            pregunta = _preguntar(_pregunta(protegidos, "(el análisis no terminó dentro del plazo)", "no se puede leer qué git corre",
                                            ROTA if protegidos.rota is not None else None), comando)
            return _anotada(pregunta, (CLAVE_DE_SOLO_LECTURA,), evento, raiz, host, crudo)
        pregunta = _sin_plazo_con_recibo(comando, raiz, crudo)
        if pregunta:
            return _anotada(pregunta, (CLAVE_DEL_RECIBO_SIN_PLAZO,), evento, raiz, host, crudo)
        return _sin_nada_que_preguntar(evento, comando, "el análisis no terminó dentro del plazo", TimeoutError(SIN_ANALIZAR), entorno, raiz, host, crudo)
    except (Exception, SystemExit) as error:
        motivo = _sin_leer(comando) if raiz is not None and isinstance(comando, str) else None
        if motivo:
            return _bloquear(_mensaje(motivo, comando), motivo, evento, raiz, host, crudo)
        if protegidos is not None and _push_sin_buscar(comando, protegidos, entorno):
            return _anotada(_preguntar(SIN_BUSCAR, comando), (CLAVE_DE_SECRETOS_SIN_REVISAR,), evento, raiz, host, crudo)
        if protegidos is not None and protegidos.activa and GIT.search(comando):
            pregunta = _preguntar(_pregunta(protegidos, "(el guard falló al leerlo)", "error interno: %s" % error,
                                            ROTA if protegidos.rota is not None else None), comando)
            return _anotada(pregunta, (CLAVE_DE_SOLO_LECTURA,), evento, raiz, host, crudo)
        return _sin_nada_que_preguntar(evento, comando, "el guard falló al leerlo: %s" % error, error, entorno, raiz, host, crudo)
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
