import json
import os
import re
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import types
from collections import namedtuple
from pathlib import Path

import bootstrap_agentes
import config_loader
import despachar
import matriz
import paquetes as importador_de_paquetes
import plantilla_writer
import verificar_capa
from odd_ws import alcance
from odd_ws import archivos
from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws import desviaciones
from odd_ws import entregas
from odd_ws import fallas
from odd_ws import hosts as registro_de_hosts
from odd_ws import linea_base
from odd_ws import paquetes
from odd_ws import plantillas_instancia
from odd_ws import procesos
from odd_ws import raiz_del_plugin
from odd_ws import rutas
from odd_ws.comun import COMANDO_RUTAS_DE_HOOKS, VARIABLES_DE_REPO_GIT, cargar_por_ruta, decidir_hooks, host_de
from odd_ws.rutas import programa

CLAUDE_CODE = registro_de_hosts.FUENTE
PLUGIN, MARKETPLACES = raiz_del_plugin.PLUGIN, raiz_del_plugin.MARKETPLACES
URL_MARKETPLACE = "https://github.com/sebasgc0399/odd-ws.git"


def marketplace_de_esta_maquina():
    copia = raiz_del_plugin.instalada(raiz_del_plugin.vigente())
    nombres = [copia[0], *MARKETPLACES] if copia else MARKETPLACES
    registrados = registro_de_hosts.adaptador(CLAUDE_CODE).marketplaces(os.environ, config_loader.home_de(os.environ))
    return next((nombre for nombre in nombres if nombre in registrados), nombres[0])


CLAVES = tuple(f"{PLUGIN}@{nombre}" for nombre in MARKETPLACES)
CLAVE_PLUGIN = f"{PLUGIN}@{marketplace_de_esta_maquina()}"
UMBRAL_MS = 100
OK, FALTA, AVISO, NO_APLICA = "OK", "FALTA", "AVISO", "NO APLICA"
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
SEGURO_EN_CMD = re.compile(r"[A-Za-z0-9_@+./:\\-]+")
ID_EOL = "instancia-eol"
RENORMALIZAR = "--renormalizar"
CON_RENORMALIZAR = ["--arreglar", ID_EOL, RENORMALIZAR]
CON_DEJAR_EDITADAS = ["--arreglar", plantillas_instancia.ID, plantillas_instancia.DEJAR_EDITADAS]
TODO = "--todo"
USO = f"uso: doctor.py [{TODO} | --arreglar <id> | {' '.join(CON_RENORMALIZAR)} | {' '.join(CON_DEJAR_EDITADAS)}]"
APAGAR_RDD = ["gentle-ai", "review", "mode", "disable"]
OPCIONAL = "opcional: ningún script del plugin lo invoca"
OPCIONAL_CREDENCIALES = "opcional: solo hace falta para empujar a GitHub"

AYUDA_LISTA = "Crea ~/.odd-ws/denylist.txt en UTF-8, un término por línea (o apunta ODD_WS_DENYLIST a otra ruta). Sin ella, el barrido bloquea todos los commits."
AYUDA_PYTHON = ("Desactiva el alias de ejecución de {}.exe (Configuración > Aplicaciones > Configuración avanzada de aplicaciones > "
                "Alias de ejecución de aplicaciones) o pon %LOCALAPPDATA%\\Python\\bin antes de WindowsApps en el PATH de usuario.")
AYUDA_PYTHON3_WINDOWS = ("Instala Python con el Python install manager de python.org o desde la Microsoft Store: los dos crean python3. "
                         "El instalador clásico, winget y choco no lo crean, y entonces python3 cae en el alias de la Store, que no corre.")
AYUDA_PYTHON_WINDOWS = ("Instala Python con el Python install manager de python.org, desde la Microsoft Store o con el instalador clásico "
                        "marcando «Add python.exe to PATH»: en Windows, los hooks de Codex y de Pi lanzan python.")
SUFIJO_WINDOWS = " (commandWindows)"
AYUDA_PYTHON3 = "Instala Python 3 (3.10 o más) y deja python3 en el PATH."
SONDA_PYTHON = "import sys; print('Python %d.%d.%d' % sys.version_info[:3])"
SONDA_SCRIPTDOM = ("import sys; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, sys.argv[1]); "
                   "from odd_ws import tsql; m = tsql.estado_del_helper(); print('ok' if m is None else m)")
AYUDA_SCRIPTDOM = ("ScriptDom corre en Windows, con Windows PowerShell y la DLL que instalan SQL Server Management Studio 22 o "
                   "Visual Studio con sus herramientas de SQL. Fuera de Windows, las reglas que lo piden no revisan nada.")
AYUDA_LINEA_BASE_ILEGIBLE = ("Mientras no se pueda leer, el código viejo que aceptaste cuenta como nuevo, y sus reglas solo avisan. Recupéralo de git, arréglalo a mano (es JSON "
                             "en UTF-8) o bórralo y pídele al agente que te muestre otra vez ese código, para corregirlo o aceptarlo.")
AYUDA_CALIBRACION_ILEGIBLE = "Arréglalo a mano (es JSON en UTF-8), o bórralo, corre otra vez el doctor y acepta que pruebe las reglas."
AYUDA_DISPUTAS_ILEGIBLES = "Tiene que ser una carpeta, con un archivo <ID>.md por cada regla que alguien anotó que se equivoca."
QUE_HACER_CON_ELLA = {calibracion.PROBARLA: "Pídele al agente que la pruebe.", calibracion.PROBARLA_OTRA_VEZ: "Pídele al agente que la pruebe otra vez.",
                      calibracion.VER_DONDE_SALTA: "Pídele al agente que te muestre dónde: ese código se corrige o se acepta como está."}
QUE_HACER_CON_LA_NOTA = "Si es cierto, pídele al agente que corrija la regla; si la regla tenía razón, borra ese archivo."
PYTHON_MINIMO = (3, 10, 0)
AYUDA_CREDENCIALES = "Instala Git for Windows con Git Credential Manager, o corre git config --global credential.helper manager."
AYUDA_CREDENCIALES_MACOS = "Corre git config --global credential.helper osxkeychain: guarda la clave en el llavero de macOS."
AYUDA_CREDENCIALES_LINUX = "Corre git config --global credential.helper cache: recuerda la clave 15 minutos. O usa una llave SSH, y no hace falta."
PYTHON_DE_ESTA_SHELL = ("{}. Así lo ve esta shell. Los hooks de Codex usan el PATH del programa que abrió Codex: si Codex muestra «exited with "
                        "code 127», ahí falta python3. Cierra Codex y ábrelo desde una terminal donde python3 funcione")
AYUDA_GENTLE = "Instala o actualiza gentle-ai (en Windows: go install github.com/gentleman-programming/gentle-ai/v5/cmd/gentle-ai@latest) y corre sync con Claude Code cerrado."
AYUDA_RDD = ("D3: el RDD nativo no ve el dominio (su reviewer corre sin herramientas); la plantilla trae el propio. Se apaga solo en el clon "
             "de esta instancia, y solo si lo pides con --arreglar rdd: tus otros proyectos siguen con el RDD como estaba.")
AYUDA_RDD_SIN_REPO = ("D3: gentle-ai apaga el RDD por clon, y esta instancia no está en un repo git, así que no hay arreglo automático. "
                      "Para apagarlo en toda la máquina, corre a mano gentle-ai review mode disable: afecta también a tus otros proyectos.")
AYUDA_RDD_CONTROLES = ("En el perfil controles, odd-ws no trae revisores: la revisión es la de tu herramienta. Prende el RDD de gentle-ai "
                       "(gentle-ai review mode enable, con el mismo --scope con que se apagó) o revisa con otra herramienta. El doctor no "
                       "lo prende por ti.")
STATUS_DEL_RDD = ["gentle-ai", "review", "mode", "status"]
FUENTES_DEL_RDD = {"default": "el valor por defecto", "global": "el interruptor global", "clone_local": "el interruptor de este clon"}
AYUDA_RDD_DEL_REPO = ("El interruptor es tuyo y el repo puede ser del equipo, así que el doctor solo lo lee. Apagar el RDD en la instancia "
                      "no lo apaga aquí, y su revisión automática corre solo con riesgo high.")
AYUDA_RDD_DEL_REPO_ILEGIBLE = "Mira qué dice gentle-ai review mode status --cwd {}: el doctor solo lo lee y no lo cambia."
MARCA_CONTROLES = "<!-- odd-ws:perfil controles -->"
SIN_WRITERS = (f'la instancia tiene el perfil controles ("profile": "controles" en {config_loader.NOMBRE}): no lleva writers ni '
               "revisores de odd-ws")
AYUDA_PERFIL = ("Para pasar a completo, borra ese CLAUDE.md y corre /odd-ws:bootstrap, que genera el completo y lo que falta sin pisar "
                "nada; si lo habías editado, pasa tus cambios al nuevo. Si la instancia es de controles, vuelve a poner "
                f'"profile": "controles" en {config_loader.NOMBRE} (es tu archivo: el doctor no lo toca).')
AYUDA_TELEMETRIA = "Apágala en sus dos capas: enabled: false en ~/.gentle-ai/telemetry.json y la variable de usuario GENTLE_AI_TELEMETRY=0 (la variable gana aunque el json se regenere)."
AYUDA_ENGRAM = "Actualiza engram a 3.5 o superior desde su release oficial (en Windows, renombra el .exe en uso antes de reemplazarlo)."
AYUDA_JQ = "scoop install jq (lo exige engram setup)."
AYUDA_LOCAL = "Se arregla a mano: tiene que ser un objeto JSON en UTF-8. Después, otra vez el doctor."
AYUDA_CONFIG = f"Arregla {config_loader.NOMBRE} (el detalle dice qué está roto) y vuelve a correr el doctor."
AYUDA_WRITER_EDITADO = ("Pasa tu cambio a la description (en una sola línea) o a un bloque <!-- instancia:... -->. Para volver a la plantilla, "
                        "saca el archivo de .claude/agents, corre --arreglar con su id y copia tu texto a los bloques del nuevo.")
AYUDA_WRITER_AJENO = ("Sácalo de .claude/agents, corre --arreglar con su id y pasa tu texto a la description y a los bloques "
                      "<!-- instancia:... --> del nuevo: así la plantilla lo mantiene.")
AYUDA_WRITER_NOMBRE = f"Renombra la capa en {config_loader.NOMBRE} con minúsculas, dígitos y guiones, empezando por letra o dígito."
AYUDA_ACTUALIZAR = f"Actualiza tu odd-ws: {plantillas_instancia.DONDE_LEER}"
AYUDA_WRITER_ILEGIBLE = "Guárdalo en UTF-8 y vuelve a correr el doctor."
AYUDA_AGENTES_SKILLS = ("Crea la skill en .claude/skills/<skill>/SKILL.md o sácala del skills: del agente. Una skill precargada no puede llevar "
                        "paths: ni disable-model-invocation: true (Claude Code la saltea en silencio), y criterios y capa-<capa> llevan una "
                        "línea suelta CENTINELA <skill> <fecha>: sin ella, el writer cree que no vino y la vuelve a leer del disco.")
AYUDA_AGENTES_HOOKS = ("Pasa esos hooks al .claude/settings.json de la instancia y filtra por agent_type en el script: los del frontmatter de "
                       "un agente del proyecto solo corren si la carpeta aceptó el diálogo de confianza, y nunca en una sesión -p.")
AYUDA_AGENTES_SKILLS_DE_LA_INSTANCIA = ("Crea la skill en .claude/skills/<skill>/SKILL.md de la instancia: en {}, el agente de la plantilla "
                                        "la lee de ahí al arrancar y, sin ella, el writer cierra blocked y el revisor no revisa.")
AYUDA_AGENTES_SKILLS_TAMBIEN_EN = ("En {}, el agente de la plantilla la lee de .claude/skills/<skill>/SKILL.md de la instancia al arrancar, "
                                   "no del home: sin ella, el writer cierra blocked y el revisor no revisa.")
AYUDA_HOOKS_DE_REPOS_CON_CONFIANZA = " En {}, además, corren solo con el repo en confianza."
AYUDA_AGENTES_HOOKS_SOLO_EN_CLAUDE = " Ese .claude/settings.json solo lo corre Claude Code: en {}, el agente no tiene esos hooks."
AYUDA_RUTAS = (f"Pon en {config_loader.NOMBRE_LOCAL} la ruta de cada repo de {config_loader.NOMBRE} (repos.<repo>.path, una carpeta que "
               "exista en esta máquina) o corrige lo que diga el detalle. Después, otra vez el doctor.")
AYUDA_CAPA_RESERVADA = (f"Renombra esa capa en {config_loader.NOMBRE} y mueve sus archivos al nombre nuevo, con los pasos de "
                        f"{plantillas_instancia.DONDE_LEER} («Después de actualizar: regenerar los writers»). "
                        "Después, otra vez el doctor.")
AYUDA_HOOKS_GLOBAL = ('Ese valor viene de tu configuración global de git. Este comando lo cambia solo en la instancia, donde los hooks globales dejan de '
                      'correr: git -C "{raiz}" config core.hooksPath .githooks')
LINEA_QUE_LO_LLAMA = 'if [ -d "${{USERPROFILE:-$HOME}}/.odd-ws" ]; then sh {suyo} || exit 1; fi'
AYUDA_LLAMARLO = ("Llámalo desde tus hooks con esta línea, que no frena a un compañero ni a un CI sin odd-ws: `{linea}`. Con husky va en "
                  ".husky/pre-commit; con lefthook, en el `run:` de un comando de `pre-commit`; con pre-commit, en un hook local con "
                  "`entry: sh -c '{linea}'`, `language: system`, `pass_filenames: false` y `always_run: true`.")
AYUDA_COPIARLO = "El tuyo no se toca: copia el de odd-ws a su lado con `cp \"{plantilla}\" {suyo}`. "
AYUDA_EJECUTABLE = "Después del arreglo, haz el commit de ese cambio: así también corre en los clones de los demás."
AYUDA_PRE_COMMIT = "Falta .githooks/pre-commit: genéralo con /odd-ws:bootstrap, que completa la instancia sin pisar lo que ya existe."
AYUDA_SETTINGS = "Arréglalo a mano: tiene que ser un objeto JSON en UTF-8. Después, otra vez el doctor."
AYUDA_PAQUETES = ("Lo copiado de un paquete no se edita a mano: el cambio va en el repo del paquete y se reimporta con /odd-ws:paquetes, "
                  "que reescribe su carpeta y el lock (o lo quita). El doctor no toca ninguno de los dos.")
AYUDA_INYECCION = ("Lee esas líneas: el primer toque se las pasa al agente como cita, con el paquete, su etiqueta y su fuente, y no se descarta "
                   "nada. Si no son reglas del paquete, el arreglo va al repo del paquete, con una etiqueta nueva, y se trae con "
                   "/odd-ws:paquetes. El doctor no toca nada.")
COPIA_DE_EMERGENCIA = raiz_del_plugin.COPIA_DE_EMERGENCIA
SETTINGS = ".claude/settings.json"
HOOKS_PATH = ".githooks"
MIRA_EL_PRINCIPAL = "--git-common-dir"
PRE_COMMIT = f"{HOOKS_PATH}/pre-commit"
AL_LADO_DEL_AJENO = f"{HOOKS_PATH}/odd-ws"
AJENO = f"{PRE_COMMIT} no es el de odd-ws ni lo llama"
EL_DE_ODD_WS_RE = re.compile(r"scripts[\\/](?:pre_commit|reglas)\.py")
COMENTARIO_RE = re.compile(r"(?m)(?:^|\s)#.*")
CONFIGS_DE_LEFTHOOK = tuple(f"{nombre}.{extension}" for nombre in ("lefthook", ".lefthook", ".config/lefthook", "lefthook-local", ".lefthook-local",
                                                                   ".config/lefthook-local") for extension in ("yml", "yaml", "toml", "json", "jsonc"))
CONFIG_DE_PRE_COMMIT = ".pre-commit-config.yaml"
AYUDA_TICKETS = ('Corrige "tickets" en workspace.config.json: un objeto como {"prefix": "T"}, con un prefijo que empiece por letra '
                 "y siga con letras, números o guion bajo (es tu archivo: el doctor no lo toca).")
AYUDA_CLAVE = "Corrige esa clave en workspace.config.json (es tu archivo: el doctor no lo toca)."
AYUDA_HOOKS_APAGADOS = (f"Si no fue a propósito, sácalo de {config_loader.CLAVE_DE_HOOKS_APAGADOS} en {config_loader.NOMBRE} (es tu archivo: "
                        "el doctor no lo toca). Un hook apagado deja pasar todo en Claude Code, Codex y Pi.")
AYUDA_GUARD_APAGADO = " Con guard_comandos apagado, nada frena un force push, un reset --hard ni un borrado recursivo del agente."
AYUDA_FALLAS = ("Un hook que falla deja pasar lo que le tocaba revisar, así que eso quedó sin chequeo: revisa lo que cambió a esa hora. "
                "Si la misma falla se repite, repórtala con el hook, el evento y el error. Cuando ya las viste, --arreglar vacía el registro.")
AYUDA_FALLAS_ILEGIBLE = "Bórralo a mano: el próximo hook que falle lo vuelve a crear."
ULTIMAS_FALLAS = 3
AYUDA_SIN_TOCAR = (f"--arreglar {plantillas_instancia.ID} reemplaza las copias sin tocar con la plantilla del plugin y anota su versión en "
                   f'"{config_loader.CLAVE_PLANTILLAS}" de {config_loader.NOMBRE}.')
AYUDA_EDITADAS = ("Fusiona cada editada ({}) con plugin/scripts/fusionar_plantillas.py --fusionar <copia> --escribir (con --diff <copia>, muestra qué "
                  f"cambió): mientras a una le falte lo nuevo, la versión no se anota. Si ya la fusionaste a mano o la dejas como está, corre {' '.join(CON_DEJAR_EDITADAS)}.")
SIN_PASOS_DESDE = "0.57.0"
AYUDA_PASOS_A_MANO = "Antes de la {} hubo pasos que el doctor no hace por ti: mira en {} los de {}."
AYUDA_COMMITEAR_LAS_COPIAS = "Después, commitea las copias."
AYUDA_PLANTILLAS_ANOTAR = (f'--arreglar {plantillas_instancia.ID} anota la versión del plugin en "{config_loader.CLAVE_PLANTILLAS}" de '
                           f"{config_loader.NOMBRE}: no toca ninguna copia.")
AYUDA_DESVIACIONES = (f"Corrige esas filas en {desviaciones.ARCHIVO} (es tu archivo: el doctor no lo toca). El encabezado es "
                      f"{','.join(desviaciones.ENCABEZADO)}; ubicacion es <repo>:<ruta>@<hash>:<ini>-<fin>, con un repo de "
                      f"{config_loader.NOMBRE}, o la <ruta> de un archivo de la instancia; fecha, AAAA-MM-DD, y cada id va una sola "
                      "vez. Mientras tanto, /odd-ws:revisar les pasa a los revisores solo las filas sanas.")
CARGA_ENTERA = "carga-entera"
TOPE_DEL_INDICE, TOPE_DEL_TICKET, TOPE_DE_UNA_SKILL = 16 * 1024, convencion.TOPE_DEL_TICKET, 17 * 1024
LOS_TOPES = (f"{TOPE_DEL_INDICE // 1024} KiB el CLAUDE.md raíz, {TOPE_DEL_TICKET // 1024} KiB el de cada ticket activo y "
             f"{TOPE_DE_UNA_SKILL // 1024} KiB cada SKILL.md de .claude/skills")
SIN_CARGA_ENTERA = "ningún archivo que se carga entero: ni el CLAUDE.md raíz, ni el de un ticket activo, ni un SKILL.md de .claude/skills"
AYUDA_CARGA_ENTERA = ("Cada sesión carga entero el CLAUDE.md raíz y el del ticket en que trabajas, y cada skill carga entero su SKILL.md: "
                      "lo que pasa del tope se paga cada vez. Mueve el detalle a archivos que se leen a pedido: del CLAUDE.md raíz, a los "
                      "docs que indexa; de un ticket, la bitácora vieja a un archivo aparte de su carpeta; de una skill, lo largo a su "
                      "references/. Por ahora el tope no se configura.")
GITATTRIBUTES = ".gitattributes"
LINEA_LF = "* text=auto eol=lf"
SEPARADORES_DE_GIT = r"[ \t\r\n]+"
LINEA_EOL = f"{HOOKS_PATH}/* text eol=lf"
SONDA_LF = "odd-ws-sonda-lf"
BOM = plantillas_instancia.BOM
CARPETA_ATL = convencion.CARPETA_ATL
PEDIR_RENORMALIZAR = ("Lo que ya estaba versionado sigue en el índice con sus saltos de línea: para dejarlo en LF, pide aparte "
                      f"doctor.py --arreglar {ID_EOL} {RENORMALIZAR}, que reescribe con LF solo los saltos de línea de lo que ya está en el "
                      "índice, sin tocar el directorio de trabajo ni commitear.")
RENORMALIZADO = ("No se commiteó nada y el directorio de trabajo no se tocó: en el índice cambiaron solo los saltos de línea de esos archivos. "
                 f"Revisa git diff --cached y commitéalos junto con {GITATTRIBUTES}.")
SIN_RENORMALIZAR = "el índice no cambió: ningún archivo de texto del índice tiene CRLF"
SIN_TOCAR_BINARIOS = ("sin tocar ({}), con CRLF pero que git ve como binarios (-text, por ejemplo por un \\r suelto) aunque "
                      f"{GITATTRIBUTES} los fuerce a texto: {{}}")
SIGUE_EN_AVISO = f"{ID_EOL} sigue en {AVISO} — {{}}. Su arreglo va aparte: --arreglar {ID_EOL}"
EOL_A_RENORMALIZAR = (b"i/crlf", b"i/mixed")
EOL_BINARIO = b"i/-text"
TODO_EL_LOTE = b""
SIN_RESPUESTA = {None: "no arrancó", 124: "se pasó del tiempo"}
AYUDA_REMOTO = ("Súbela a un remoto privado que tu organización permita para este contenido (git remote add origin <url> y git push -u "
                "origin <rama>), o guarda una copia con git bundle create instancia.bundle --all. Los dos caminos están en "
                "Doc/mudanza.md, en el repo del plugin.")
AYUDA_PLUGIN = (f'Agrega "enabledPlugins": {{"%s": true}} a {SETTINGS} de la instancia (es tu archivo: el doctor no lo toca) '
                "y reinicia Claude Code.")
DOS_NOMBRES = ("odd-ws está instalado con sus dos nombres en {}: Claude Code corre ahí los hooks de uno solo, que puede ser el que no "
               "actualizas")
AYUDA_DOS_NOMBRES = (f"Apaga el nombre viejo solo en tu máquina: corre `claude plugin disable {CLAVES[1]} --scope local` en cada una de esas "
                     "carpetas y abre otra sesión. No commitees el .claude/settings.local.json que escribe. No lo desinstales de la instancia "
                     "si la compartes: eso lo quita de su .claude/settings.json, y se le apaga sin aviso a quien todavía lo usa con ese "
                     f"nombre. Desde ahí, actualiza con el nombre nuevo (`claude plugin update {CLAVES[0]}`) y corre otra vez el doctor: puede "
                     "pedirte que pongas al día plugin-root.")
SOLO_EL_OTRO = ("en {}, .claude/settings.json solo enciende {}, y el que corre en esta máquina es {}: una sesión abierta ahí no corre sus "
                "hooks")
AYUDA_SOLO_EL_OTRO = ('Agrega "{}": true a "enabledPlugins" en el .claude/settings.json de cada una, sin quitar el otro, y commitéalo: así les '
                      "sirve a quienes usan cualquiera de los dos nombres. El doctor no toca esos archivos. Después, abre otra sesión.")
AYUDA_TAMBIEN_EL_OTRO = (" Como también tienes instalado {0}, corre además `claude plugin disable {0} --scope local` en cada una: si no, ahí "
                         "puede seguir corriendo ese. No commitees el .claude/settings.local.json que escribe.")
AYUDA_PLUGIN_ROOT_DE_PRUEBA = ("Elige qué copia corre el pre-commit de la instancia: para la del doctor, --arreglar plugin-root la anota; para "
                               "la anotada, no cambies nada, y este aviso sigue mientras el doctor corra desde la otra. Cuando dejes de "
                               "probar, vuelve a correr el doctor: el inicio de sesión no devuelve plugin_root a la instalada.")
COPIA_DE_PRUEBA = "plugin-prueba"
INSTALADA_EN_CLAUDE_CODE = ("la instalada {version} está habilitada en {donde}: si esta sesión cargó la copia con --plugin-dir, la instalada "
                            "no carga en ella, porque Claude Code deja una sola copia por nombre; si no, sus hooks son los de la instalada")
SIN_CLON = "no estás en un clon de odd-ws con su propio doctor (python3 plugin/scripts/doctor.py)"
CAMPO_DEL_TICKET = re.compile(r"^- \*\*(Estado|Conocimiento):\*\* (.+?)\s*$", re.M)
ID_REGISTRO = "registro-repos"
ID_ACEPTADA = "instancia-aceptada"
SIN_ACEPTAR = "{} trae reglas de odd-ws que esta máquina no ha aceptado: ninguna corre, y el resto de la instancia no se revisa"
SIN_ACEPTAR_ADENTRO = "{} trae reglas de odd-ws que esta máquina no ha aceptado: ninguna corre, y valen las de {}"
AYUDA_LISTA_ROTA = "Mientras tanto no corre ninguna regla. Si la borras, el doctor te vuelve a pedir las que no estén en el registro."
NO_SE_PUDO = "{}: no se pudo ({}). Si el agente corre en un sandbox, como en Codex, córrelo tú en una terminal: {}"
AYUDA_ACEPTADA = (f"Esas reglas son código de quien escribió la instancia, y corren en tus hooks con tus permisos. Acéptala solo si confías en "
                  f"ella: --arreglar la anota en {config_loader.ACEPTADAS_A_LA_VISTA}. Después, vuelve a correr el doctor.")
DESDE_ESOS_REPOS = "desde estos repos, los hooks no encuentran esta instancia y dejan pasar todo"
SIN_REPOS_QUE_REGISTRAR = ("ningún repo de la config necesita entrada en " + config_loader.REGISTRO_A_LA_VISTA + ": los hooks encuentran la "
                           "instancia al subir desde ellos, o no son repos de git")
AYUDA_REGISTRO = ("El registro lo escribe el bootstrap, no el doctor, que no escribe fuera de la instancia. Regístralos con: {comando}. "
                  "Después, para Claude Code, haz el paso que te da esa salida.")
REPOS_ATRASADOS = "estos repos corren un odd-ws más viejo que el {} de la instancia: {}"
AYUDA_REPOS_ATRASADOS = "Corre el comando dentro de cada repo atrasado: actualiza solo la carpeta en la que estás."
REPOS_APAGADOS = "en Claude Code, odd-ws no está instalado en {}: una sesión abierta ahí no corre ningún hook"
WORKTREES_APAGADOS = "; en {} no está instalado: instálalo ahí si vas a abrir una sesión"
AYUDA_REPOS_APAGADOS = (f"Corre `claude plugin install {CLAVE_PLUGIN} --scope local` dentro de cada uno, y en cada worktree donde abras una "
                        "sesión.")
AYUDA_REGISTRO_INVALIDAS = "Corrige o borra a mano esas entradas de {ruta}: el doctor no escribe fuera de la instancia."
AYUDA_REGISTRO_ROTO = ("Corrígelo o bórralo a mano (el doctor no escribe fuera de la instancia), y después registra los repos de esta "
                       "instancia con: {comando}")
ARRANQUE = "hooks-arranque"
DESPACHADOR = "despachar.py"
HOOK_DE_MUESTRA = DESPACHADOR
CHEQUEOS_DE_MUESTRA = ("verificar_capa", "writer_guard")
GUARD, GUARD_DEL_WRITER = "guard_comandos", "writer_guard"
PUSH_DE_PRUEBA = "git push --force origin main"
SU_FRENO = "push forzado"
CORRIDAS_DEL_ARRANQUE = 3
MARGEN_DEL_ARRANQUE = 5
ALIAS_DE_WINDOWS = re.compile(r"[\\/]microsoft[\\/]windowsapps(?:[\\/]|$)", re.IGNORECASE)
PAQUETE_DE_WINDOWS = re.compile(r"[\\/]windowsapps[\\/]", re.IGNORECASE)
PYTHON_DE_LA_STORE = re.compile(r"[\\/]windowsapps[\\/]PythonSoftwareFoundation\.Python\.", re.IGNORECASE)
ETIQUETA_DEL_ALIAS = 0x8000001B
LEER_EL_ENLACE = 0x000900A8
AYUDA_ARRANQUE = (f"{MARGEN_DEL_ARRANQUE} s es el margen más corto entre el plazo de un hook de odd-ws y el timeout de su CLI (el "
                  "PostToolUse de Edit y Write: plazo de 25 s, timeout de 30 s): si el arranque se lo come, el CLI corta el hook antes "
                  "de que decida. Mira qué carga la máquina (compilaciones, el antivirus) y vuelve a correr el doctor; si el detalle "
                  "nombra el alias de WindowsApps, el ítem python dice cómo saltarlo.")
AYUDA_ARRANQUE_ROTO = ("Un hook que no arranca no revisa nada: según su CLI, deja pasar o bloquea la herramienta. El detalle trae la "
                       "última línea que imprimió Python.")
AYUDA_SIN_FRENO = ("Hasta arreglarlo, revisa tú todo comando que borre algo o no se pueda deshacer: el guard no lo frena. Si el ítem python no está "
                   f"en OK, empieza por ese; si lo está, actualiza o reinstala odd-ws y abre otra sesión: {plantillas_instancia.DONDE_LEER}")
AYUDA_SIN_SH = "En Windows, Claude Code corre los hooks con Git Bash: instala Git for Windows y vuelve a correr el doctor."
SIN_GUARD_DEL_WRITER = "%s no carga (%s): frena a todo writer, y en los demás comandos solo se ve lo que no tiene vuelta"
FUERA_DE_UNA_INSTANCIA = "esta prueba necesita una instancia aceptada: corre el doctor desde una para ver que el guard frena"
AYUDA_HOOKS_HOST = ("Cada hook lleva el --host de su archivo (los de hooks.json pueden no llevarlo: es claude-code). Corrige el "
                    "comando: con un --host desconocido o vacío el hook calla o bloquea todo, y en Codex uno sin --host codex falla abierto.")
CLI_INSTALADO, CLI_AUSENTE, CLI_DE_OTRO_HOST = "instalado", "ausente", "ausente con otro host declarado instalado"
SIN_CLAUDE = "claude no está instalado"
CON_CENTINELA = re.compile(r"criterios|capa-.+")
SIN_INVOCACION = re.compile(r"disable-model-invocation\s*:\s*(?:true|True|TRUE)\s*(?:#.*)?$")
DE_LA_PLANTILLA = frozenset({"repo-hooks", "lista-negra"})
DE_LA_MAQUINA = frozenset({"plugin-root", "python", "git-credenciales", "claude", "marketplace", "codex", "codex-plugin", "codex-hooks",
                           "codex-proyecto", "pi", "gentle-shell", "pi-plugin", "pi-confianza", "hooks-host", "gentle-ai", "rdd",
                           "telemetria", "engram", "jq", COPIA_DE_PRUEBA, ARRANQUE, registro_de_hosts.adaptador(CLAUDE_CODE).ID_HOOKS_DEL_USUARIO})
ENCABEZADO_PLANTILLA = "La plantilla (solo en un clon de odd-ws):"
ENCABEZADO_MAQUINA = "Tu máquina:"
ENCABEZADO_INSTANCIA = "Esta instancia:"

Resultado = namedtuple("Resultado", "id estado detalle comando ayuda arreglo")
Sonda = namedtuple("Sonda", "hook hace codigo dice estado ayuda")


def resultado(id, estado, detalle, comando=None, ayuda="", arreglo=None):
    return Resultado(id, estado, detalle, comando, ayuda, arreglo)


def leer_version(texto):
    encontrada = VERSION.search(texto or "")
    return tuple(int(parte) for parte in encontrada.groups()) if encontrada else None


def texto_version(version):
    return ".".join(map(str, version))


def primera_linea(texto):
    return next((linea.strip() for linea in (texto or "").splitlines() if linea.strip()), "")


def entorno_de_subprocesos():
    sobran = {"CLAUDECODE", *(clave for clave in VARIABLES_DE_REPO_GIT if not clave.startswith("GIT_CONFIG"))}
    return {clave: valor for clave, valor in os.environ.items() if clave not in sobran}


def donde(nombre):
    return programa(nombre)


def _para_cmd(argumento):
    if SEGURO_EN_CMD.fullmatch(argumento):
        return argumento
    escapado = re.sub(r"(\\*)\"", r'\1\1""', argumento).replace("%", "%%cd:~,%")
    return '"%s"' % re.sub(r"(\\+)$", r"\1\1", escapado)


def orden(args):
    ruta = donde(args[0])
    if ruta is None:
        return args
    if os.name != "nt" or not ruta.lower().endswith((".cmd", ".bat")):
        return [ruta, *args[1:]]
    return '"%s" /e:ON /v:OFF /d /c ""%s"%s"' % (os.environ.get("ComSpec") or "cmd.exe", ruta,
                                                 "".join(" " + _para_cmd(str(argumento)) for argumento in args[1:]))


class Contexto:
    def __init__(self, cwd=None):
        self.home = Path.home()
        self.cwd = Path(cwd or os.getcwd())
        self.ejecutable = sys.executable
        self.windows = os.name == "nt"
        self.entorno = os.environ
        self.plugin = Path(__file__).resolve().parents[1]
        self.plazo = 120

    def ejecutar(self, args, cwd=None):
        try:
            codigo, salida, error = procesos.lanzar(orden(args), cwd or self.cwd, entorno_de_subprocesos(), self.plazo)
        except subprocess.TimeoutExpired:
            return 124, "se pasó del tiempo"
        except OSError:
            return None, ""
        return codigo, salida.decode("utf-8", "replace") + error.decode("utf-8", "replace")

    def ejecutar_en_bytes(self, args, entrada=b""):
        try:
            completado = subprocess.run(orden(args), cwd=self.cwd, input=entrada, capture_output=True, timeout=self.plazo, env=entorno_de_subprocesos())
        except subprocess.TimeoutExpired:
            return 124, b"", "se pasó del tiempo"
        except OSError:
            return None, b"", ""
        return completado.returncode, completado.stdout, completado.stderr.decode("utf-8", "replace")

    def which(self, nombre):
        return donde(nombre)

    def interprete(self, nombre):
        return interprete_sin_alias(nombre, self.entorno)

    def es_alias(self, ruta):
        return es_alias_de_windows(ruta)

    def medir(self, ruta):
        tiempos = []
        for _ in range(5):
            inicio = time.perf_counter()
            subprocess.run([ruta, "-I", "-c", "pass"], capture_output=True, env=entorno_de_subprocesos())
            tiempos.append((time.perf_counter() - inicio) * 1000)
        return statistics.median(tiempos)

    def cronometrar(self, args, limite, entorno=None, entrada=b""):
        inicio = time.perf_counter()
        try:
            completado = subprocess.run(args, cwd=self.cwd, input=entrada, capture_output=True, timeout=limite,
                                        env={**entorno_de_subprocesos(), **(entorno or {})})
        except subprocess.TimeoutExpired:
            return None, 124, ""
        except OSError:
            return None, None, ""
        milisegundos = (time.perf_counter() - inicio) * 1000
        return milisegundos, completado.returncode, completado.stdout.decode("utf-8", "replace") + completado.stderr.decode("utf-8", "replace")


def raiz_del_clon(ctx):
    codigo, salida = ctx.ejecutar(["git", "rev-parse", "--show-toplevel"], cwd=ctx.cwd)
    if codigo != 0 or not primera_linea(salida):
        return None
    raiz = Path(primera_linea(salida))
    try:
        datos = json.loads((raiz / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    es_la_plantilla = isinstance(datos, dict) and datos.get("name") == MARKETPLACES[0]
    return raiz if es_la_plantilla and misma_carpeta(raiz, Path(ctx.plugin).parent) else None


def chequear_repo_hooks(ctx, raiz):
    if raiz is None:
        return resultado("repo-hooks", NO_APLICA, SIN_CLON)
    valor = primera_linea(ctx.ejecutar(["git", "-C", str(raiz), "config", "--get", "core.hooksPath"])[1])
    if valor == ".githooks":
        return resultado("repo-hooks", OK, "core.hooksPath = .githooks")
    return resultado("repo-hooks", FALTA, f"core.hooksPath = {valor or '(sin configurar)'}: en este clon no corre ningún barrido",
                     ["git", "-C", str(raiz), "config", "core.hooksPath", ".githooks"])


def chequear_lista_negra(ctx, raiz):
    if raiz is None:
        return resultado("lista-negra", NO_APLICA, SIN_CLON)
    codigo, salida = ctx.ejecutar([ctx.ejecutable, str(raiz / "tools" / "barrido.py"), "--autoprueba"], cwd=raiz)
    lineas = [linea.strip() for linea in salida.splitlines() if linea.strip()]
    if codigo == 0:
        return resultado("lista-negra", OK, lineas[0] if lineas else "autoprueba ok")
    return resultado("lista-negra", FALTA, lineas[-1] if lineas else "la autoprueba del barrido falló", None, AYUDA_LISTA)


anotar_plugin_root = raiz_del_plugin.anotar
misma_carpeta = raiz_del_plugin.misma_carpeta


def entorno_del_registro(ctx):
    home = getattr(ctx, "home", None)
    return {} if home is None else {"USERPROFILE": str(home), "HOME": str(home)}


def busqueda_de_instancia(ctx):
    return config_loader.buscar_instancia({**ctx.entorno, **entorno_del_registro(ctx)}, str(ctx.cwd), anotar=False)


def raiz_de_instancia(ctx):
    return busqueda_de_instancia(ctx).raiz


def chequear_aceptada(ctx):
    busqueda, entorno = busqueda_de_instancia(ctx), {**ctx.entorno, **entorno_del_registro(ctx)}
    if busqueda.sin_aceptar is None:
        return []
    rota = config_loader.lista_rota(entorno)
    if rota is not None:
        return [resultado(ID_ACEPTADA, FALTA, rota, None, AYUDA_LISTA_ROTA)]

    def arreglo():
        config_loader.aceptar(entorno, busqueda.sin_aceptar)
        return f"{busqueda.sin_aceptar} en {config_loader.ACEPTADAS_A_LA_VISTA}"

    if busqueda.raiz is not None:
        return [resultado(ID_ACEPTADA, AVISO, SIN_ACEPTAR_ADENTRO.format(busqueda.sin_aceptar, busqueda.raiz), None, AYUDA_ACEPTADA, arreglo)]
    return [resultado(ID_ACEPTADA, FALTA, SIN_ACEPTAR.format(busqueda.sin_aceptar), None, AYUDA_ACEPTADA, arreglo)]


def desde_el_home(ruta, home):
    try:
        relativa = Path(ruta).relative_to(home)
    except ValueError:
        return ruta
    return os.path.join("~", relativa) if relativa.parts else "~"


def chequear_plugin_root(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        ajena = busqueda_de_instancia(ctx).sin_aceptar
        return resultado("plugin-root", NO_APLICA, f"no estás dentro de una instancia (no hay {config_loader.NOMBRE})" if ajena is None
                         else f"se revisa cuando la instancia esté aceptada: lo dice {ID_ACEPTADA}")
    raiz = config_loader.worktree_de(raiz, ctx.cwd) or raiz
    if (raiz / COPIA_DE_EMERGENCIA / "scripts" / "reglas.py").is_file():
        return resultado("plugin-root", OK, f"la instancia usa la copia de emergencia en {COPIA_DE_EMERGENCIA}")
    local = raiz / config_loader.NOMBRE_LOCAL
    if not local.is_file() and (raiz / config_loader.MARCA_DE_GIT).is_file() and MIRA_EL_PRINCIPAL in (leer_texto(raiz / HOOKS_PATH / "pre-commit") or ""):
        local = (config_loader.raiz_principal(raiz) or raiz) / config_loader.NOMBRE_LOCAL
    try:
        datos = json.loads(local.read_text(encoding="utf-8-sig")) if local.is_file() else {}
    except (OSError, ValueError):
        datos = None
    if not isinstance(datos, dict):
        return resultado("plugin-root", FALTA, f"{local} no se puede leer como un objeto JSON", None, AYUDA_LOCAL)
    anotado = datos.get("plugin_root")

    def arreglo():
        return anotar_plugin_root(local, datos, ctx.plugin)

    if not isinstance(anotado, str) or not anotado:
        return resultado("plugin-root", FALTA, f"plugin_root sin anotar en {local}: el pre-commit de la instancia no encuentra el plugin",
                         arreglo=arreglo)
    if not (Path(anotado) / "scripts" / "reglas.py").is_file():
        return resultado("plugin-root", FALTA, f"plugin_root = {anotado} no existe (una versión desinstalada o movida)", arreglo=arreglo)
    if not misma_carpeta(anotado, ctx.plugin):
        mezcla = copias_mezcladas(anotado, ctx.plugin)
        if mezcla:
            return resultado("plugin-root", AVISO, mezcla, None, AYUDA_PLUGIN_ROOT_DE_PRUEBA, arreglo)
        return resultado("plugin-root", FALTA, f"plugin_root = {anotado} es otra copia del plugin; el doctor corre desde {ctx.plugin}",
                         arreglo=arreglo)
    return resultado("plugin-root", OK, f"plugin_root = {desde_el_home(anotado, ctx.home)}")


def version_instalada(ruta):
    copia = raiz_del_plugin.instalada(ruta)
    return copia[1] if copia else None


def copias_mezcladas(anotado, plugin):
    del_pre_commit, del_doctor = version_instalada(anotado), version_instalada(plugin)
    if (del_pre_commit is None) == (del_doctor is None):
        return None
    if del_pre_commit is not None:
        return f"plugin_root = {anotado}: el pre-commit corre la instalada {del_pre_commit}, y el doctor, una copia de prueba en {plugin}"
    return f"plugin_root = {anotado}: el pre-commit corre una copia de prueba, y el doctor, la instalada {del_doctor} en {plugin}"


def chequear_copia_de_prueba(ctx):
    raiz = raiz_de_instancia(ctx)
    declarados, _ = hosts_declarados(raiz)
    if raiz is None or version_instalada(ctx.plugin) is not None or not declarados:
        return []
    partes = []
    for nombre in declarados:
        adaptador = registro_de_hosts.adaptador(nombre)
        instalada = adaptador.instalada_habilitada(ctx, raiz, NUCLEO) if hasattr(adaptador, "instalada_habilitada") else None
        if instalada is None:
            continue
        version, donde = instalada
        texto = INSTALADA_EN_CLAUDE_CODE if nombre == CLAUDE_CODE else adaptador.COPIA_DE_PRUEBA
        partes.append(texto.format(plugin=PLUGIN, version=version, donde=desde_el_home(donde, ctx.home)))
    if not partes:
        return []
    return [resultado(COPIA_DE_PRUEBA, OK, f"el doctor corre desde una copia de prueba en {ctx.plugin}, y " + "; y ".join(partes))]


def hosts_declarados(raiz):
    if raiz is None:
        return list(config_loader.HOSTS_POR_DEFECTO), None
    texto = leer_texto(raiz / config_loader.NOMBRE)
    try:
        datos = json.loads(texto) if texto is not None else None
    except ValueError:
        datos = None
    try:
        return config_loader.hosts_de(datos if isinstance(datos, dict) else {}), None
    except config_loader.ConfigRota as error:
        return None, str(error)


def declara_claude_code(raiz):
    declarados, _ = hosts_declarados(raiz)
    return declarados is not None and CLAUDE_CODE in declarados


def chequear_instancia(ctx, hay_gentle=False):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    resultados = [chequear_config(raiz), chequear_hooks_de_instancia(ctx, raiz), chequear_eol(ctx, raiz, hay_gentle),
                  chequear_remoto(ctx, raiz)]
    if declara_claude_code(raiz):
        resultados.append(chequear_plugin_habilitado(ctx, raiz))
    return resultados + [chequear_cobertura(ctx, raiz)]


AYUDA_SIN_ARCHIVOS = (f"¿Se renombró una carpeta o un repo? Si es una capa, corrige su match, sus extensions o sus repos en {config_loader.NOMBRE}. "
                      "Si es una regla, corrígela con graduar.py --corrige <ID> --en <carpeta nueva>. Si ya no hace falta, retírala.")


def chequear_cobertura(ctx, raiz):
    id = config_loader.ID_COBERTURA
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        return resultado(id, NO_APLICA, "la config está rota: lo dice el ítem config")
    if not config["repos"]:
        return resultado(id, NO_APLICA, "la instancia no declara repos")

    def versionados(ruta):
        codigo, salida = ctx.ejecutar(["git", "-C", ruta, "ls-files", "-z"])
        return list(filter(None, salida.split("\0"))) if codigo == 0 else None

    try:
        sin_capa = config_loader.sin_capa(raiz)
    except config_loader.ConfigRota:
        return resultado(id, NO_APLICA, "la config está rota: lo dice el ítem config")
    controles = config_loader.es_controles(raiz)
    reparto = config_loader.repartir(config, versionados)
    cobertura = config_loader.cobertura_del_reparto(config, reparto, controles, sin_capa)
    def existio(carpetas, pathspecs):
        historias = (ctx.ejecutar(["git", "-C", carpeta, "log", "-1", "--format=%H", "HEAD", "--", *pathspecs]) for carpeta in carpetas)
        return any(codigo == 0 and salida.strip() for codigo, salida in historias)

    vacios = alcance.lo_que_ya_no_mira_nada(raiz, config, reparto, existio)
    if vacios:
        falta = cobertura if cobertura is not None and cobertura.aviso else None
        return resultado(id, AVISO, "; ".join([*vacios, *([falta.detalle] if falta else [])]), None,
                         " ".join([AYUDA_SIN_ARCHIVOS, *([falta.ayuda] if falta else [])]))
    if cobertura is None:
        return resultado(id, OK, "todo lo versionado en los repos tiene capa o es doc")
    if not cobertura.aviso:
        return resultado(id, OK, cobertura.detalle)
    return resultado(id, AVISO, cobertura.detalle, None, cobertura.ayuda)


def chequear_config(raiz):
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota as error:
        return resultado("config", FALTA, str(error), None,
                         AYUDA_CAPA_RESERVADA if isinstance(error, config_loader.CapaReservada) else AYUDA_RUTAS)
    for validar, ayuda in ((config_loader.prefijo_de_tickets, AYUDA_TICKETS), (config_loader.pide_aprobar_commits, AYUDA_CLAVE),
                           (config_loader.repos_propios, AYUDA_CLAVE), (config_loader.hooks_apagados, AYUDA_CLAVE),
                           (config_loader.perfil, AYUDA_CLAVE), (config_loader.sin_capa, AYUDA_CLAVE),
                           (config_loader.plantillas, AYUDA_CLAVE), (config_loader.porque_al_editar, AYUDA_CLAVE),
                           (config_loader.archivos_locales, AYUDA_CLAVE)):
        try:
            validar(raiz)
        except config_loader.ConfigRota as error:
            return resultado("config", FALTA, str(error), None, ayuda)
    return resultado("config", OK, f"{len(config['repos'])} repos con su ruta y {len(config['layers'])} capas")


def chequear_hooks_apagados(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    id = "hooks-apagados"
    try:
        apagados = config_loader.hooks_apagados(raiz)
    except config_loader.ConfigRota as error:
        return [resultado(id, NO_APLICA, f"no apaga ninguno ({error}): lo dice el ítem config")]
    if not apagados:
        return [resultado(id, OK, f"los {len(config_loader.HOOKS)} hooks del plugin corren en esta instancia")]
    ayuda = AYUDA_HOOKS_APAGADOS + (AYUDA_GUARD_APAGADO if "guard_comandos" in apagados else "")
    return [resultado(id, AVISO, f"apagados en {config_loader.NOMBRE}: {', '.join(apagados)}", None, ayuda)]


def comando_para_registrar(ctx, raiz):
    return f'{calibracion.interprete()} "{Path(ctx.plugin) / "scripts" / "bootstrap.py"}" --registrar --raiz "{raiz}"'


def pendiente_del_registro(clave, ruta, raiz, entorno):
    busqueda = config_loader.buscar_instancia(entorno, ruta, anotar=False)
    if (busqueda.raiz is not None and not busqueda.por_registro) or config_loader.raiz_principal(ruta) is None:
        return None, False
    if busqueda.por_registro and misma_carpeta(busqueda.raiz, raiz):
        return None, True
    if busqueda.por_registro:
        return f"{clave} apunta a otra instancia, {busqueda.raiz}", False
    if busqueda.candidata is not None:
        return f"{clave} apunta a {busqueda.candidata}, pero {busqueda.motivo}", False
    return f"{clave} no tiene entrada", False


def y(partes):
    partes = list(partes)
    return " y ".join(filter(None, (", ".join(partes[:-1]), partes[-1])))


def repos_atrasados(ctx, raiz, repos):
    suya = version_instalada(ctx.plugin)
    if suya is None or CLAUDE_CODE not in (hosts_declarados(raiz)[0] or ()):
        return None, None
    atrasados, por_nombre = [], {nombre: [] for nombre in CLAVES}
    for clave, repo in repos.items():
        for arbol in (repo["path"], *repo.get("worktrees", [])):
            instaladas = registro_de_hosts.adaptador(CLAUDE_CODE).instaladas_habilitadas(ctx, Path(arbol), NUCLEO)
            nombre, (version, _) = next(iter(instaladas.items()), (None, ("", None)))
            if raiz_del_plugin.VERSION.fullmatch(version) and plantillas_instancia.orden(version) < plantillas_instancia.orden(suya):
                atrasados.append(f"{clave}{'' if arbol == repo['path'] else f', en {arbol}'} ({version})")
                por_nombre[nombre].append(clave if arbol == repo["path"] else arbol)
    if not atrasados:
        return None, None
    comandos = [f"En {y(carpetas)}: `claude plugin update {nombre}`." for nombre, carpetas in por_nombre.items() if carpetas]
    return REPOS_ATRASADOS.format(suya, ", ".join(atrasados)), " ".join([AYUDA_REPOS_ATRASADOS, *comandos])


def apagados_en_claude_code(ctx, raiz, repos):
    if CLAUDE_CODE not in (hosts_declarados(raiz)[0] or ()):
        return [], 0
    claude = registro_de_hosts.adaptador(CLAUDE_CODE)

    def no_corre(arbol):
        return claude.habilitada(ctx.entorno, ctx.home, arbol, CLAVES)[0] is not False and claude.instalada_habilitada(ctx, Path(arbol), NUCLEO) is None

    sin = {clave: [arbol for arbol in (repo["path"], *repo.get("worktrees", [])) if no_corre(arbol)] for clave, repo in repos.items()}
    return ([clave for clave, arboles in sin.items() if repos[clave]["path"] in arboles],
            sum(arbol != repos[clave]["path"] and os.path.isdir(arbol) for clave, arboles in sin.items() for arbol in arboles))


def chequear_registro(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        return [resultado(ID_REGISTRO, NO_APLICA, "la config está rota: lo dice el ítem config")]
    if not config["repos"]:
        return [resultado(ID_REGISTRO, NO_APLICA, "la instancia no declara repos")]
    entorno = entorno_del_registro(ctx)
    registro = config_loader.leer_registro(entorno)
    comando = comando_para_registrar(ctx, raiz)
    if registro.roto is not None:
        return [resultado(ID_REGISTRO, AVISO, f"{registro.roto}. {config_loader.SIN_EL_REGISTRO}", None,
                          AYUDA_REGISTRO_ROTO.format(comando=comando))]
    pendientes, registrados = [], {}
    for clave, repo in config["repos"].items():
        pendiente, registrado = pendiente_del_registro(clave, repo["path"], raiz, entorno)
        registrados.update({clave: repo} if registrado else {})
        if pendiente is not None:
            pendientes.append(pendiente)
    invalidas = config_loader.entradas_invalidas(registro)
    atrasados, ayuda_atrasados = repos_atrasados(ctx, raiz, config["repos"])
    apagados, arboles = apagados_en_claude_code(ctx, raiz, registrados)
    if not pendientes and invalidas is None and atrasados is None and not apagados:
        if not registrados:
            return [resultado(ID_REGISTRO, OK, SIN_REPOS_QUE_REGISTRAR)]
        cuantos = "1 repo" if len(registrados) == 1 else f"{len(registrados)} repos"
        en_worktrees = WORKTREES_APAGADOS.format("1 worktree" if arboles == 1 else f"{arboles} worktrees") if arboles else ""
        return [resultado(ID_REGISTRO, OK, f"{cuantos} con su entrada en {config_loader.REGISTRO_A_LA_VISTA}: desde ahí, los hooks "
                                           f"encuentran esta instancia{en_worktrees}")]
    apagados = REPOS_APAGADOS.format(", ".join(apagados)) if apagados else None
    detalle = "; ".join(filter(None, (f"{DESDE_ESOS_REPOS}: {'; '.join(pendientes)}" if pendientes else None, invalidas, atrasados, apagados)))
    ayuda = " ".join(filter(None, (AYUDA_REGISTRO.format(comando=comando) if pendientes else None,
                                   AYUDA_REGISTRO_INVALIDAS.format(ruta=registro.ruta) if invalidas else None,
                                   ayuda_atrasados, AYUDA_REPOS_APAGADOS if apagados else None)))
    return [resultado(ID_REGISTRO, AVISO, detalle, None, ayuda)]


def chequear_hooks_de_repos(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    id = config_loader.ID_HOOKS_DE_REPOS
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        return [resultado(id, NO_APLICA, "la config está rota: lo dice el ítem config")]
    if not config["repos"]:
        return [resultado(id, NO_APLICA, "la instancia no declara repos")]
    declarados, _ = hosts_declarados(raiz)
    if declarados is None:
        return [resultado(id, NO_APLICA, "no se sabe qué CLI corre la instancia: lo dice el ítem hosts")]
    detalle = config_loader.hooks_de_los_repos(config, declarados)
    if detalle is None:
        return [resultado(id, OK, f"ningún repo trae hooks en {' ni en '.join(config_loader.archivos_de_hooks_de_un_repo(declarados))}")]
    con_confianza = [nombre for nombre in declarados if nombre != CLAUDE_CODE]
    ayuda = config_loader.AYUDA_HOOKS_DE_REPOS + (AYUDA_HOOKS_DE_REPOS_CON_CONFIANZA.format(nombres_de(con_confianza)) if con_confianza else "")
    return [resultado(id, AVISO, detalle, None, ayuda)]


def chequear_fallas_de_hooks(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    id, ruta = "hooks-fallas", convencion.FALLAS_DE_HOOKS
    fallas.recoger_cortes(raiz)
    entradas = fallas.leer(raiz)
    if entradas is None:
        return [resultado(id, AVISO, f"no se puede leer {ruta}", None, AYUDA_FALLAS_ILEGIBLE)]
    if not entradas:
        return [resultado(id, OK, f"ningún hook anotó una falla en {ruta}")]
    ultimas = "; ".join(fallas.linea(entrada) for entrada in reversed(entradas[-ULTIMAS_FALLAS:]))
    cuantas = "1 falla anotada" if len(entradas) == 1 else f"{len(entradas)} fallas anotadas"
    cuales = "" if len(entradas) <= ULTIMAS_FALLAS else f"; las {ULTIMAS_FALLAS} últimas"
    detalle = f"{cuantas} en {ruta}{cuales}: {ultimas}"

    def arreglo():
        return fallas.vaciar(raiz)

    return [resultado(id, AVISO, detalle, None, AYUDA_FALLAS, arreglo)]


def _base_de_las_plantillas(revision):
    if revision.anotada is not None:
        return f"anotadas en la {revision.anotada}"
    if revision.inferida is None:
        de_donde = "ninguna copia coincide con una versión publicada"
    elif revision.hasta not in (None, revision.inferida):
        de_donde = f"por las copias sin tocar, de la {revision.inferida} a la {revision.hasta}"
    else:
        de_donde = f"por las copias sin tocar, la {revision.inferida}"
    return f"sin versión anotada en {config_loader.NOMBRE} ({de_donde})"


def chequear_plantillas(ctx, dejar_editadas=False):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    id = plantillas_instancia.ID
    config_rota = chequear_config(raiz).estado == FALTA
    revision = None if config_rota else plantillas_instancia.revisar(raiz, ctx.plugin)
    if config_rota or revision.rota:
        return [resultado(id, NO_APLICA, "la config está rota: lo dice el ítem config")]
    if revision.error:
        return [resultado(id, AVISO, revision.error, None, revision.ayuda)]
    actual = revision.actual
    if plantillas_instancia.mas_nueva(revision.anotada, actual):
        return [resultado(id, AVISO, f"la instancia ya usa las plantillas de la {revision.anotada} y tu odd-ws es la {actual}: no cambies las copias",
                          None, AYUDA_ACTUALIZAR)]
    if plantillas_instancia.al_dia(revision):
        if revision.anotada == actual:
            return [resultado(id, OK, f"las plantillas copiadas están anotadas en la {actual}, la del plugin")]
        return [resultado(id, OK, f"anotadas en la {revision.anotada}: ninguna plantilla copiada cambió hasta la {actual}, la del plugin")]
    if revision.anotada is not None and all(r.estado == plantillas_instancia.AL_DIA for r in revision.revisadas):
        return [resultado(id, OK, f"las plantillas copiadas son las de la {actual}, la del plugin")]

    def arreglo():
        return plantillas_instancia.reemplazar(raiz, ctx.plugin, dejar_editadas)

    detalle = f"{_base_de_las_plantillas(revision)} y el plugin es la {actual}"
    if not revision.pendientes:
        return [resultado(id, AVISO, f"{detalle}; las copias ya están al día: falta anotar la versión", None, AYUDA_PLANTILLAS_ANOTAR, arreglo)]
    cambiaron = ", ".join(f"{r.ruta} ({plantillas_instancia.QUE_HACER[r.estado]})" for r in revision.pendientes)
    desde = f"después de la {revision.base}" if revision.base is not None else "todas las versiones"
    detalle = f"{detalle}; cambiaron: {cambiaron}"
    editadas = ", ".join(r.ruta for r in revision.pendientes if r.estado == plantillas_instancia.EDITADA)
    sin_tocar = any(r.estado == plantillas_instancia.SIN_TOCAR for r in revision.pendientes)
    con_pasos = revision.base is None or plantillas_instancia.mas_nueva(SIN_PASOS_DESDE, revision.base)
    ayudas = (AYUDA_SIN_TOCAR if sin_tocar else None, AYUDA_EDITADAS.format(editadas) if editadas else None,
              AYUDA_PASOS_A_MANO.format(SIN_PASOS_DESDE, plantillas_instancia.DONDE_LEER, desde) if con_pasos else None, AYUDA_COMMITEAR_LAS_COPIAS)
    return [resultado(id, AVISO, detalle, None, " ".join(filter(None, ayudas)), arreglo if sin_tocar or dejar_editadas else None)]


def chequear_desviaciones(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    id = desviaciones.ID
    try:
        filas, problemas = desviaciones.cargar(raiz)
    except config_loader.ConfigRota:
        return [resultado(id, NO_APLICA, "la config está rota: lo dice el ítem config")]
    if problemas:
        cuantos = "1 problema" if len(problemas) == 1 else f"{len(problemas)} problemas"
        lista = "; ".join(f"línea {n}: {mensaje}" for n, mensaje in problemas)
        return [resultado(id, AVISO, f"{cuantos} en {desviaciones.ARCHIVO}: {lista}", None, AYUDA_DESVIACIONES)]
    if not (raiz / desviaciones.ARCHIVO).exists():
        return [resultado(id, OK, "sin desviaciones anotadas")]
    cuantas = "1 desviación anotada" if len(filas) == 1 else f"{len(filas)} desviaciones anotadas"
    return [resultado(id, OK, f"{cuantas} en {desviaciones.ARCHIVO}")]


def cerrado(raiz, ticket):
    campos = dict(CAMPO_DEL_TICKET.findall(entregas._texto_del_ticket(raiz, ticket)))
    return campos.get("Estado") in ("listo", "sin desarrollo") and campos.get("Conocimiento", "").startswith(("graduado (", "descartado ("))


def tickets_abiertos(raiz):
    return [ticket for ticket in entregas.activos(raiz) if not cerrado(raiz, ticket)]


def cargados_enteros(raiz):
    tickets = [(f"{convencion.TICKETS}/{ticket}/{convencion.INDICE}", TOPE_DEL_TICKET) for ticket in tickets_abiertos(raiz)]
    skills = [(convencion.skill_de(ruta.parent.name), TOPE_DE_UNA_SKILL) for ruta in sorted(raiz.glob(convencion.skill_de("*")))]
    return [(convencion.INDICE, TOPE_DEL_INDICE), *tickets, *skills]


def tamano_de(ruta):
    try:
        return ruta.stat().st_size if ruta.is_file() else None
    except OSError:
        return None


def chequear_carga_entera(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    medidos = [(relativa, tope, tamano) for relativa, tope in cargados_enteros(raiz) for tamano in [tamano_de(raiz / relativa)]
               if tamano is not None]
    pasados = [f"{relativa} pesa {tamano} bytes y su tope es {tope} ({tope // 1024} KiB)" for relativa, tope, tamano in medidos
               if tamano > tope]
    if pasados:
        return [resultado(CARGA_ENTERA, AVISO, "; ".join(pasados), None, AYUDA_CARGA_ENTERA)]
    if not medidos:
        return [resultado(CARGA_ENTERA, OK, SIN_CARGA_ENTERA)]
    if len(medidos) == 1:
        return [resultado(CARGA_ENTERA, OK, f"1 archivo que se carga entero, y no pasa de su tope: {LOS_TOPES}")]
    return [resultado(CARGA_ENTERA, OK, f"{len(medidos)} archivos que se cargan enteros, y ninguno pasa de su tope: {LOS_TOPES}")]


def chequear_perfil(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None or config_loader.es_controles(raiz):
        return []
    texto = leer_texto(raiz / convencion.INDICE)
    if texto is None or MARCA_CONTROLES not in (linea.strip() for linea in texto.splitlines()):
        return []
    return [resultado("perfil", AVISO, f'{convencion.INDICE} es el reducido del perfil controles, y {config_loader.NOMBRE} no declara '
                                       '"profile": "controles"', None, AYUDA_PERFIL)]


def raiz_del_repo_de(ctx, raiz):
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "rev-parse", "--show-toplevel"])
    return Path(primera_linea(salida)) if codigo == 0 and primera_linea(salida) else None


def _sin_comentarios(ruta):
    return COMENTARIO_RE.sub("", leer_texto(ruta) or "")


def _es_el_de_odd_ws(texto):
    return PLUGIN in texto and EL_DE_ODD_WS_RE.search(texto) is not None


def pre_commit_de_odd_ws(raiz):
    try:
        nombres = sorted(os.listdir(raiz / HOOKS_PATH), key=lambda nombre: (nombre != "pre-commit", nombre))
    except OSError:
        return None
    return next((f"{HOOKS_PATH}/{nombre}" for nombre in nombres if _es_el_de_odd_ws(_sin_comentarios(raiz / HOOKS_PATH / nombre))), None)


def desde_donde_corre(raiz, activo):
    texto, suyo = _sin_comentarios(activo), pre_commit_de_odd_ws(raiz)
    if not activo.is_file() or _es_el_de_odd_ws(texto):
        return activo if activo.is_file() else None
    archivos = [activo] + ([activo.parent.parent / "pre-commit"] if activo.parent.name == "_" else [])
    archivos += [raiz / nombre for nombre in CONFIGS_DE_LEFTHOOK] if "lefthook" in texto else []
    archivos += [raiz / CONFIG_DE_PRE_COMMIT] if CONFIG_DE_PRE_COMMIT in texto else []
    llamada = re.compile(re.escape(suyo) + r"(?![\w.-])") if suyo is not None else None
    return next((archivo for archivo in archivos if llamada is not None and llamada.search(_sin_comentarios(archivo))), None)


def pre_commit_ajeno(raiz):
    return (raiz / PRE_COMMIT).is_file() and pre_commit_de_odd_ws(raiz) is None


def _como_llamarlo(ctx, raiz, activo):
    suyo = pre_commit_de_odd_ws(raiz)
    copiar = "" if suyo is not None else AYUDA_COPIARLO.format(plantilla=(Path(ctx.plugin) / "plantillas" / "pre-commit").as_posix(), suyo=AL_LADO_DEL_AJENO)
    suyo = suyo or AL_LADO_DEL_AJENO
    otra = "" if activo.parent.name == "_" else f" Con otra herramienta, en {activo.as_posix()}." if activo.is_file() else (
        f' Con otra herramienta, cópialo: `cp {suyo} "{activo.as_posix()}"`.')
    return copiar + AYUDA_LLAMARLO.format(linea=LINEA_QUE_LO_LLAMA.format(suyo=suyo)) + otra


def _sin_permiso_de_ejecucion(ctx, raiz, activo):
    if not ctx.windows:
        if os.access(activo, os.X_OK):
            return None
        return resultado("instancia-hooks", FALTA, f"{activo.as_posix()} no tiene permiso de ejecución, así que git no lo corre y ningún commit se revisa",
                         ["chmod", "+x", str(activo)], AYUDA_EJECUTABLE)
    if config_loader.canonica(activo) != config_loader.canonica(raiz / PRE_COMMIT):
        return None
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "ls-files", "-s", "--", PRE_COMMIT])
    if codigo != 0 or not salida.startswith("100644 "):
        return None
    return resultado("instancia-hooks", AVISO, f"{PRE_COMMIT} corre aquí, pero está commiteado sin permiso de ejecución: en Linux y macOS git no lo corre",
                     ["git", "-C", str(raiz), "update-index", "--chmod=+x", PRE_COMMIT], AYUDA_EJECUTABLE)


def chequear_hooks_de_instancia(ctx, raiz):
    id = "instancia-hooks"
    repo = raiz_del_repo_de(ctx, raiz)
    if repo is None:
        return resultado(id, NO_APLICA, "la raíz de la instancia no está en un repo git")
    if config_loader.canonica(repo) != config_loader.canonica(raiz):
        return resultado(id, NO_APLICA, f"la instancia está dentro del repo {repo} y no es la raíz de uno: el doctor no toca sus hooks")
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "config", "--get", "core.hooksPath"])
    valor = primera_linea(salida) if codigo == 0 else ""
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), *COMANDO_RUTAS_DE_HOOKS])
    decision = decidir_hooks(raiz, salida if codigo == 0 else "")
    activo = Path(decision.carpeta or raiz / ".git" / "hooks") / "pre-commit"
    corre = desde_donde_corre(raiz, activo)
    sin_permiso = None if corre is None else _sin_permiso_de_ejecucion(ctx, raiz, activo)
    if sin_permiso is not None:
        return sin_permiso
    if corre is not None and config_loader.canonica(corre) == config_loader.canonica(raiz / PRE_COMMIT) and not pre_commit_ajeno(raiz):
        return resultado(id, OK, f"core.hooksPath = {HOOKS_PATH} y corre desde {PRE_COMMIT}")
    if corre is not None:
        return resultado(id, OK, f"el pre-commit de odd-ws corre desde {rutas.relativa(corre, raiz)}")
    falta = None if (raiz / PRE_COMMIT).is_file() else f"falta {PRE_COMMIT}"
    ayuda = AYUDA_PRE_COMMIT if falta else _como_llamarlo(ctx, raiz, activo)
    if valor == HOOKS_PATH:
        return resultado(id, FALTA, f"core.hooksPath = {HOOKS_PATH}, pero {falta or AJENO}", None, ayuda)
    if valor:
        if ctx.ejecutar(["git", "-C", str(raiz), "config", "--local", "--includes", "--get", "core.hooksPath"])[0] != 0:
            ayuda = AYUDA_HOOKS_GLOBAL.format(raiz=raiz) + (f". {ayuda}" if falta or pre_commit_ajeno(raiz) else "")
        return resultado(id, FALTA, f"core.hooksPath = {valor}: en esta instancia no corre el pre-commit de odd-ws" + (f"; además {falta}" if falta else ""),
                         None, ayuda)
    detalle = "core.hooksPath = (sin configurar): en esta instancia no corre ningún pre-commit"
    if not decision.puede:
        detalle = f"{detalle} de odd-ws, y el doctor no lo configura porque {decision.motivo}"
        return resultado(id, FALTA, f"{detalle}; además {falta}" if falta else detalle, None, ayuda)
    ajeno = None if falta or not pre_commit_ajeno(raiz) else AJENO
    return resultado(id, FALTA, f"{detalle}, y además {falta or ajeno}" if falta or ajeno else detalle,
                     ["git", "-C", str(raiz), "config", "core.hooksPath", HOOKS_PATH], ayuda if falta or ajeno else None)


def chequear_eol(ctx, raiz, hay_gentle):
    id = ID_EOL
    repo = raiz_del_repo_de(ctx, raiz)
    if repo is None:
        return resultado(id, NO_APLICA, "la raíz de la instancia no está en un repo git")
    if config_loader.canonica(repo) != config_loader.canonica(raiz):
        return resultado(id, NO_APLICA, f"la instancia está dentro del repo {repo} y no es la raíz de uno: el doctor no toca su {GITATTRIBUTES}")
    if not (raiz / PRE_COMMIT).is_file():
        return resultado(id, NO_APLICA, f"no hay {PRE_COMMIT}")
    instancia, decide_el_usuario, hook = saltos_de_linea(ctx, raiz)
    al_principio = [] if instancia else [LINEA_LF]
    al_final = [] if hook else [LINEA_EOL]
    ignora_atl = not hay_gentle or ctx.ejecutar(["git", "-C", str(raiz), "check-ignore", "-q", CARPETA_ATL])[0] == 0
    problemas = []
    if al_principio:
        problemas.append(f"la instancia no queda en LF (falta {LINEA_LF} en {GITATTRIBUTES}): con core.autocrlf, cada commit avisa "
                         "que Git va a reemplazar LF por CRLF")
    if al_final:
        problemas.append(f"{PRE_COMMIT} no tiene eol=lf en {GITATTRIBUTES}: si Git convierte los saltos de línea (core.autocrlf), "
                         "el hook queda en CRLF y sh falla")
    if not ignora_atl:
        problemas.append(f"{convencion.GITIGNORE} no ignora {CARPETA_ATL}: gentle-ai guarda ahí su registro de skills, que queda sin "
                         "versionar en cada sesión")
    if not problemas:
        atl = f", y {convencion.GITIGNORE} ignora {CARPETA_ATL}, el registro de skills de gentle-ai" if hay_gentle else ""
        if decide_el_usuario:
            return resultado(id, OK, f"una regla tuya pisa {LINEA_LF} de {GITATTRIBUTES} y decide los saltos de línea de la instancia; "
                                     f"{PRE_COMMIT} queda en LF aunque Git convierta los saltos de línea{atl}")
        return resultado(id, OK, f"la instancia y {PRE_COMMIT} quedan en LF aunque Git convierta los saltos de línea{atl}")

    def arreglo():
        escritos = []
        if al_principio or al_final:
            sumar_lineas(raiz / GITATTRIBUTES, al_principio, al_final)
            escritos.append(f"{GITATTRIBUTES} (+ {', + '.join(al_principio + al_final)})")
        if not ignora_atl:
            sumar_lineas(raiz / convencion.GITIGNORE, [], [CARPETA_ATL])
            escritos.append(f"{convencion.GITIGNORE} (+ {CARPETA_ATL})")
        hay_crlf = al_principio and entradas_con_crlf(leer_el_indice(ctx, raiz)[1])[0]
        return ", ".join(escritos) + (f"\n{PEDIR_RENORMALIZAR}" if hay_crlf else "")

    return resultado(id, AVISO, "; ".join(problemas), arreglo=arreglo)


def saltos_de_linea(ctx, raiz):
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "check-attr", "eol", "--", PRE_COMMIT, SONDA_LF])
    en_lf = {linea.strip() for linea in salida.splitlines()} if codigo == 0 else set()
    sonda = f"{SONDA_LF}: eol: lf" in en_lf
    decide_el_usuario = not sonda and tiene_linea(raiz / GITATTRIBUTES, LINEA_LF)
    return sonda or decide_el_usuario, decide_el_usuario, f"{PRE_COMMIT}: eol: lf" in en_lf


def tiene_linea(ruta, linea):
    try:
        previo = ruta.read_bytes() if ruta.is_file() else b""
    except OSError:
        return False
    cuerpo = previo[len(BOM):] if previo.startswith(BOM) else previo
    buscada = atributos_de_la_linea(linea)
    return any(atributos_de_la_linea(renglon) == buscada for renglon in cuerpo.decode("utf-8", "replace").splitlines())


def atributos_de_la_linea(renglon):
    patron, *atributos = re.split(SEPARADORES_DE_GIT, renglon.strip(" \t\r\n"))
    valores = {}
    for atributo in atributos:
        nombre, igual, valor = atributo.partition("=")
        if nombre.startswith(("-", "!")):
            valores[nombre[1:]] = False if nombre[0] == "-" else None
        else:
            valores[nombre] = valor if igual else True
    return patron, valores


def sumar_lineas(ruta, al_principio, al_final):
    previo = ruta.read_bytes() if ruta.is_file() else b""
    bom = BOM if previo.startswith(BOM) else b""
    cuerpo = previo[len(bom):]
    separador = b"\n" if al_final and cuerpo and not cuerpo.endswith(b"\n") else b""
    archivos.escribir(ruta, bom + "".join(linea + "\n" for linea in al_principio).encode("utf-8") + cuerpo + separador
                      + "".join(linea + "\n" for linea in al_final).encode("utf-8"))


def hay_tickets(raiz):
    carpeta = raiz / convencion.TICKETS
    plantilla = raiz / convencion.TICKET_PLANTILLA_DIR
    return any(ruta.parent != carpeta and plantilla not in ruta.parents for ruta in carpeta.rglob(convencion.INDICE))


def chequear_remoto(ctx, raiz):
    id = "instancia-remoto"
    if raiz_del_repo_de(ctx, raiz) is None:
        return resultado(id, NO_APLICA, "la raíz de la instancia no está en un repo git")
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "remote"])
    if codigo != 0:
        return resultado(id, NO_APLICA, f"git remote falló: {primera_linea(salida)[:80] or '(sin salida)'}")
    remotos = [linea.strip() for linea in salida.splitlines() if linea.strip()]
    if remotos:
        return resultado(id, OK, f"{'remoto' if len(remotos) == 1 else 'remotos'}: {', '.join(remotos)}")
    if not hay_tickets(raiz):
        return resultado(id, OK, "sin remoto, pero todavía no hay tickets que respaldar")
    return resultado(id, AVISO, "la instancia no tiene remoto: sus tickets, la matriz y la evidencia viven solo en este disco", None,
                     AYUDA_REMOTO)


def con_los_dos_nombres(ctx, raiz):
    try:
        repos = config_loader.cargar(raiz)["repos"].values()
    except config_loader.ConfigRota:
        repos = ()
    claude = registro_de_hosts.adaptador(CLAUDE_CODE)
    carpetas = dict.fromkeys([str(raiz), *(arbol for repo in repos for arbol in (repo["path"], *repo.get("worktrees", [])))])
    return [carpeta for carpeta in carpetas if len(claude.instaladas_habilitadas(ctx, Path(carpeta), NUCLEO)) > 1]


def con_solo_el_otro_nombre(ctx, raiz, suya, otra):
    claude = registro_de_hosts.adaptador(CLAUDE_CODE)

    def solo_el_otro(carpeta):
        suyo, otro = (claude.habilitada(ctx.entorno, ctx.home, raiz / carpeta, [clave]) for clave in (suya, otra))
        return suyo[0] is None and otro == (True, raiz / carpeta / SETTINGS)

    carpetas = (convencion.TICKET_PLANTILLA_DIR, *(f"{convencion.TICKETS}/{ticket}" for ticket in tickets_abiertos(raiz)))
    return [carpeta for carpeta in carpetas if solo_el_otro(carpeta)]


def chequear_plugin_habilitado(ctx, raiz):
    id, ruta = "instancia-plugin", raiz / SETTINGS
    instaladas = [clave for clave in CLAVES if registro_de_hosts.adaptador(CLAUDE_CODE).entradas(ctx, clave)]
    clave = instaladas[0] if instaladas else CLAVE_PLUGIN
    ayuda = AYUDA_PLUGIN % clave
    if not ruta.is_file():
        return resultado(id, AVISO, f"no hay {SETTINGS}: el plugin {PLUGIN} no está habilitado en esta instancia", None, ayuda)
    texto = leer_texto(ruta)
    try:
        datos = json.loads(texto) if texto is not None else None
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        return resultado(id, FALTA, f"{SETTINGS} no se puede leer como un objeto JSON", None, AYUDA_SETTINGS)
    habilitados = datos.get("enabledPlugins")
    encendidas = [suya for suya in instaladas or CLAVES if isinstance(habilitados, dict) and habilitados.get(suya) is True]
    if encendidas:
        dobles = con_los_dos_nombres(ctx, raiz)
        if dobles:
            return resultado(id, AVISO, DOS_NOMBRES.format(", ".join(dobles)), None, AYUDA_DOS_NOMBRES)
        suya = next(iter(registro_de_hosts.adaptador(CLAUDE_CODE).instaladas_habilitadas(ctx, raiz, NUCLEO)), encendidas[0])
        otra = next(nombre for nombre in CLAVES if nombre != suya)
        carpetas = con_solo_el_otro_nombre(ctx, raiz, suya, otra) if instaladas else []
        if carpetas:
            return resultado(id, AVISO, SOLO_EL_OTRO.format(", ".join(carpetas), otra, suya), None,
                             AYUDA_SOLO_EL_OTRO.format(suya) + (AYUDA_TAMBIEN_EL_OTRO.format(otra) if len(instaladas) > 1 else ""))
        return resultado(id, OK, f"{encendidas[0]} habilitado en {SETTINGS}")
    if version_instalada(ctx.plugin) is None:
        return resultado(id, AVISO, f"{clave} no está habilitado en {SETTINGS}: el doctor corre desde una copia de prueba "
                                    f"({ctx.plugin}), y la instancia no habilita odd-ws para las sesiones que no carguen esa copia", None,
                         ayuda)
    return resultado(id, AVISO, f"{clave} no está habilitado en {SETTINGS}: sin el plugin, la instancia no tiene sus hooks", None, ayuda)


def chequear_writers(ctx):
    raiz = raiz_de_instancia(ctx)
    if raiz is None:
        return []
    if config_loader.es_controles(raiz):
        return [resultado("writers", NO_APLICA, SIN_WRITERS)]
    try:
        declaradas = config_loader.capas(raiz)
    except config_loader.ConfigRota as error:
        return [resultado("writers", FALTA, f"no se pueden revisar los writers: {error}", None, AYUDA_CONFIG)]
    import bootstrap_agentes

    con_sin_capa = f"writer-{convencion.CAPA_SIN_CAPA}" in bootstrap_agentes.nombres_de_agentes(declaradas)
    return [chequear_writer(raiz, capa) for capa in [*declaradas, *([convencion.CAPA_SIN_CAPA] if con_sin_capa else [])]]


def chequear_writer(raiz, capa):
    id, ruta = f"writer-{capa}", convencion.writer(capa)
    revision = plantilla_writer.revisar(raiz, capa)
    actual = plantilla_writer.version_de(capa)
    sin_el = ("sin él, los archivos que no son de ninguna capa no se pueden delegar" if capa == convencion.CAPA_SIN_CAPA
              else f"sin writer, la capa {capa} no se puede delegar")

    def arreglo():
        return f"{plantilla_writer.escribir(raiz, capa)} (plantilla v{actual})"

    if revision.codigo == "nombre":
        return resultado(id, AVISO, f"la capa «{capa}» no puede tener writer: {id} no cumple {convencion.WRITER_RE.pattern}, "
                                    "y ni el guard ni la compuerta lo reconocerían", None, AYUDA_WRITER_NOMBRE)
    if revision.codigo == "falta":
        return resultado(id, AVISO, f"falta {ruta}: {sin_el}", arreglo=arreglo)
    if revision.codigo == "ilegible":
        return resultado(id, FALTA, f"{ruta} no se puede leer como UTF-8", None, AYUDA_WRITER_ILEGIBLE)
    if revision.codigo == "ajeno":
        return resultado(id, FALTA, f"{ruta} no lo generó la plantilla (le faltan odd-ws-plantilla u odd-ws-hash)", None, AYUDA_WRITER_AJENO)
    if revision.codigo == "malformado":
        return resultado(id, FALTA, f"{ruta}: los bloques de la instancia están mal formados (sin cerrar, cruzados o repetidos)", None,
                         AYUDA_WRITER_EDITADO)
    if revision.codigo == "editado":
        return resultado(id, FALTA, f"{ruta} se editó fuera de los bloques de la instancia: regenerarlo pisaría ese cambio", None,
                         AYUDA_WRITER_EDITADO)
    if revision.codigo == "atrasado" and revision.version > actual:
        return resultado(id, AVISO, f"{ruta} está en la plantilla v{revision.version}, más nueva que la v{actual} de tu odd-ws: no lo regeneres", None,
                         AYUDA_ACTUALIZAR)
    if revision.codigo == "atrasado":
        detalle = (f"{ruta} está en la plantilla v{revision.version} y el plugin trae la v{actual}" if revision.version != actual
                   else f"{ruta}: regenerarlo lo cambiaría (plantilla v{actual})")
        return resultado(id, AVISO, detalle, arreglo=arreglo)
    return resultado(id, OK, f"{ruta} al día (plantilla v{actual})")


def chequear_paquetes(ctx):
    raiz = raiz_de_instancia(ctx)
    return [] if raiz is None else [chequear_paquetes_de(raiz)]


def chequear_paquetes_de(raiz):
    id = "paquetes"
    try:
        lock = paquetes.leer_lock(raiz)
    except paquetes.LockRoto as error:
        return resultado(id, FALTA, f"{paquetes.LOCK}: {error}", None, AYUDA_PAQUETES)
    if lock is None:
        return resultado(id, NO_APLICA, f"la instancia no importa paquetes de reglas (no hay {paquetes.LOCK})")
    try:
        capas = config_loader.capas(raiz)
    except config_loader.ConfigRota as error:
        return resultado(id, FALTA, f"no se pueden revisar los paquetes: {error}", None, AYUDA_CONFIG)
    problemas = paquetes.problemas(raiz, lock, capas)
    avisos = [aviso for nombre in sorted(lock) for aviso in importador_de_paquetes.avisos_de_inyeccion(
        os.path.join(str(raiz), paquetes.carpeta(nombre)), f"{paquetes.carpeta(nombre)}/{paquetes.NO_NEGOCIABLES}")]
    inyeccion = [f"{importador_de_paquetes.resumen_de_inyeccion(avisos)}: {'; '.join(avisos)}"] if avisos else []
    if problemas:
        return resultado(id, FALTA, "; ".join(problemas + inyeccion), None, AYUDA_PAQUETES)
    if inyeccion:
        return resultado(id, AVISO, inyeccion[0], None, AYUDA_INYECCION)
    cuantos = f"{len(lock)} paquete{'' if len(lock) == 1 else 's'}"
    return resultado(id, OK, f"{cuantos} en {paquetes.LOCK}, cada uno con su carpeta, su huella y un prefijo propio")


def chequear_scriptdom(ctx):
    raiz = raiz_de_instancia(ctx)
    return [] if raiz is None else [chequear_scriptdom_de(ctx, raiz)]


def chequear_scriptdom_de(ctx, raiz):
    id = "scriptdom"
    try:
        reglas = calibracion.que_requieren(calibracion.cargar(raiz), "scriptdom")
    except calibracion.RegistroRoto as error:
        return resultado(id, AVISO, f"no se sabe qué reglas lo piden: {calibracion.RUTA}: {error}")
    if not reglas:
        return resultado(id, NO_APLICA, "ninguna regla calibrada lo pide (requiere=(\"scriptdom\",) en REGLAS)")
    codigo, salida = ctx.ejecutar([ctx.ejecutable, "-I", "-c", SONDA_SCRIPTDOM, str(Path(__file__).resolve().parent)])
    linea, lista = primera_linea(salida), ", ".join(reglas)
    if codigo == 0 and linea == "ok":
        return resultado(id, OK, f"corre, y lo piden {lista}")
    motivo = "la sonda no arrancó" if codigo is None else linea or f"la sonda salió con {codigo}"
    return resultado(id, FALTA, f"{lista} lo piden y aquí no corre ({motivo}): en esta máquina esas reglas no revisan nada",
                     None, AYUDA_SCRIPTDOM)


def chequear_linea_base(ctx):
    raiz = raiz_de_instancia(ctx)
    return [] if raiz is None else [chequear_linea_base_de(ctx, raiz)]


def deuda_de(id_, capa, regla):
    lugares, archivos = sum(e["conteo"] for e in regla["entradas"]), len({e["ruta"] for e in regla["entradas"]})
    alto = ", muchos: puede ser demasiado amplia" if lugares >= linea_base.CONTEO_ALTO else ""
    return f"{id_} ({capa}) en {lugares} lugar{'' if lugares == 1 else 'es'} de {archivos} archivo{'' if archivos == 1 else 's'}{alto}"


def cuantas(n, una, varias):
    return f"1 regla que {una}" if n == 1 else f"{n} reglas que {varias}"


def lo_que_no_cuadra(raiz):
    try:
        return [f"{una.quien}: {una.motivo}" for una in matriz.cuadre(raiz).sueltas]
    except config_loader.ConfigRota:
        return []
    except OSError as error:
        return [f"no se puede leer {error.filename} ({error.strerror or error})"]


def en_disputa(ctx, raiz, actual):
    abiertas = sorted(filter(matriz.RE_FORMA_ID.fullmatch, actual.disputas))
    if not abiertas:
        return []
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "log", "--diff-filter=A", "--format=%as", "--name-only", "--", calibracion.DISPUTAS + "/"])
    desde, fecha = {}, None
    for linea in salida.splitlines() if codigo == 0 else ():
        if calibracion.FECHA_RE.fullmatch(linea):
            fecha = linea
        else:
            desde.setdefault(Path(linea).stem.upper(), f" (desde el {fecha})")
    return [f"{id_}: {calibracion.por_que_solo_avisa(id_, actual)['porque']}{'' if codigo != 0 else desde.get(id_, ' (sin commitear)')}. {QUE_HACER_CON_LA_NOTA}"
            for id_ in abiertas]


def probar_otra_vez(raiz, carpetas):
    import reglas

    sin_guardar = []
    for capa, carpeta in carpetas.items():
        print(f"ejecutando: {calibracion.comando(capa, carpeta)}")
        if reglas.main(["--calibrar", capa, carpeta, "--guardar", "--raiz", str(raiz)]) != 0:
            sin_guardar.append(capa)
    if sin_guardar:
        return f"{convencion.REGISTRO}/, salvo lo de {', '.join(sin_guardar)}: arriba dice por qué"
    return f"{convencion.REGISTRO}/. Falta commitearlo: hasta entonces vale solo en esta máquina"


def chequear_linea_base_de(ctx, raiz):
    actual = calibracion.registro(raiz)
    if actual.roto is not None or actual.disputas_ilegibles:
        porque, detalle = calibracion.por_que_solo_avisa("*", actual)["porque"], "" if actual.disputas_ilegibles else f" ({actual.roto})"
        ayuda = (AYUDA_DISPUTAS_ILEGIBLES if actual.disputas_ilegibles else AYUDA_ACTUALIZAR if calibracion.MAS_NUEVO in actual.roto else AYUDA_CALIBRACION_ILEGIBLE)
        return resultado("linea-base", AVISO, f"ninguna regla frena hoy: {porque}{detalle}", None, ayuda)
    r, sueltas, avisos, carpetas = codigo_viejo_aceptado(raiz, actual), lo_que_no_cuadra(raiz), en_disputa(ctx, raiz, actual), {}
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        config = None
    if config is not None:
        import reglas

        for capa, id_, aviso in reglas.solo_avisan(raiz, config, actual):
            if aviso["paso"] not in QUE_HACER_CON_ELLA:
                continue
            avisos.append(f"{id_}: {aviso['porque']}. {QUE_HACER_CON_ELLA[aviso['paso']]}")
            if aviso["probar"][1] is not None:
                carpetas[capa] = aviso["probar"][1]
    if not (sueltas or avisos):
        return r
    titulo = [cuantas(len(sueltas), "no está en su lugar y no corre", "no están en su lugar y no corren")] if sueltas else []
    titulo += [cuantas(len(avisos), "debería frenar hoy solo avisa", "deberían frenar hoy solo avisan")] if avisos else []
    lineas = ["; ".join(titulo), *sueltas, *avisos, *([r.detalle] if r.estado == AVISO else [])]
    ayuda = " ".join(([matriz.COMO_CUADRARLA] if sueltas else []) + ([r.ayuda] if r.estado == AVISO else []))
    return resultado("linea-base", AVISO, "\n".join(lineas), None, ayuda, (lambda: probar_otra_vez(raiz, carpetas)) if carpetas else None)


def codigo_viejo_aceptado(raiz, actual):
    id = "linea-base"
    if not os.path.lexists(os.path.join(str(raiz), linea_base.RUTA)):
        return resultado(id, NO_APLICA, f"ninguna regla tiene código viejo aceptado (no hay {linea_base.RUTA})")
    try:
        capas = linea_base.leer(raiz)
    except linea_base.Ilegible as error:
        return resultado(id, AVISO, f"{linea_base.RUTA}: {error}", None, AYUDA_ACTUALIZAR if calibracion.MAS_NUEVO in str(error) else AYUDA_LINEA_BASE_ILEGIBLE)
    vigentes = [deuda_de(id_, capa, capas[capa][id_]) for capa in sorted(capas) for id_ in sorted(capas[capa])
                if calibracion.linea_vigente(capas[capa][id_], (actual.capas.get(capa) or {}).get(id_)) is not None]
    return resultado(id, OK, f"código viejo aceptado en {linea_base.RUTA}: {'; '.join(vigentes) or 'ninguno'}")


def leer_texto(ruta):
    try:
        return ruta.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def frontmatter(texto):
    lineas = texto.splitlines()
    if not lineas or lineas[0].strip() != "---":
        return []
    fin = next((i for i in range(1, len(lineas)) if lineas[i].strip() == "---"), None)
    return lineas[1:fin] if fin else []


def declara(cabecera, patron):
    return any(re.match(patron, linea) for linea in cabecera)


def chequear_agentes(ctx, versiones):
    raiz = raiz_de_instancia(ctx)
    declarados, _ = hosts_declarados(raiz)
    if raiz is None or not declarados:
        return []
    con_claude = CLAUDE_CODE in declarados
    lectores = [nombre for nombre in declarados if not registro_de_hosts.adaptador(nombre).PRECARGA_SKILLS]
    if not con_claude and not lectores:
        return []
    carpeta = raiz / convencion.AGENTES
    agentes = [(ruta, leer_texto(ruta)) for ruta in sorted(carpeta.glob("*.md"))] if carpeta.is_dir() else []
    precarga = con_claude and versiones.get(CLAUDE_CODE, (None, None))[1] != CLI_DE_OTRO_HOST
    if con_claude and not precarga and not lectores:
        skills = resultado("agentes-skills", NO_APLICA, SIN_CLAUDE)
    else:
        skills = chequear_skills_precargadas(ctx, raiz, agentes, lectores, precarga)
    return [skills, chequear_hooks_de_agentes(agentes, lectores, con_claude)]


def nombres_de(hosts):
    return " y ".join(verificar_capa.NOMBRE_DEL_HOST.get(nombre, nombre) for nombre in hosts)


def agentes_de_la_plantilla(raiz):
    try:
        return set(bootstrap_agentes.nombres_de_agentes(config_loader.capas(raiz)))
    except config_loader.ConfigRota:
        return set()


def problemas_de_skill(nombre, ruta, precarga):
    texto = leer_texto(ruta)
    if texto is None:
        return [(FALTA, f"{nombre} no se puede leer como UTF-8")]
    cabecera, problemas = frontmatter(texto), []
    if precarga and declara(cabecera, r"paths\s*:"):
        problemas.append((FALTA, f"{nombre} tiene paths: en el frontmatter y Claude Code no la precarga"))
    if precarga and declara(cabecera, SIN_INVOCACION):
        problemas.append((FALTA, f"{nombre} tiene disable-model-invocation: true y Claude Code no la precarga"))
    if precarga and CON_CENTINELA.fullmatch(nombre) and not re.search(r"(?m)^CENTINELA %s(?=\s|$)" % re.escape(nombre), texto):
        problemas.append((AVISO, f"{nombre} no tiene su línea CENTINELA {nombre}"))
    return problemas


def chequear_skills_precargadas(ctx, raiz, agentes, lectores, precarga):
    id = "agentes-skills"
    if not agentes:
        return resultado(id, NO_APLICA, f"la instancia no tiene agentes en {convencion.AGENTES}")
    quienes = nombres_de(lectores)
    de_la_plantilla = agentes_de_la_plantilla(raiz) if lectores else set()
    problemas, revisadas, de_plugins, leidos = [], 0, 0, 0
    for ruta, texto in agentes:
        la_leen = ruta.stem in de_la_plantilla
        if not precarga and not la_leen:
            continue
        leidos += la_leen
        if texto is None:
            problemas.append((FALTA, f"{ruta.name} no se puede leer como UTF-8"))
            continue
        for nombre in verificar_capa.skills_del_frontmatter(texto) or []:
            if ":" in nombre:
                de_plugins += precarga
                continue
            revisadas += 1
            relativa = convencion.skill_de(nombre)
            skill = next((base / relativa for base in ((raiz, ctx.home) if precarga else (raiz,)) if (base / relativa).is_file()), None)
            if skill is None:
                problemas.append((FALTA, f"{ruta.name} {'precarga' if precarga else 'lee'} {nombre} y no existe {relativa}"))
                continue
            if la_leen and skill != raiz / relativa:
                problemas.append((FALTA, f"{ruta.name}: {nombre} está solo en el home, y los agentes de {quienes} la leen de {relativa} de "
                                         "la instancia"))
            problemas += [(estado, f"{ruta.name}: {detalle}") for estado, detalle in problemas_de_skill(nombre, skill, precarga)]
    if problemas:
        estado = FALTA if any(estado == FALTA for estado, _ in problemas) else AVISO
        de_los_lectores = AYUDA_AGENTES_SKILLS_TAMBIEN_EN if precarga else AYUDA_AGENTES_SKILLS_DE_LA_INSTANCIA
        ayudas = ([AYUDA_AGENTES_SKILLS] if precarga else []) + ([de_los_lectores.format(quienes)] if lectores else [])
        return resultado(id, estado, "; ".join(detalle for _, detalle in problemas), None, " ".join(ayudas))
    if not revisadas + de_plugins:
        return resultado(id, NO_APLICA, "ningún agente precarga skills" if precarga else "ningún agente de la plantilla lee skills")
    if not precarga:
        return resultado(id, OK, f"{revisadas} skills que los agentes de {quienes} leen de la instancia, todas en disco")
    sin_verificar = f"; {de_plugins} de plugins, sin verificar" if de_plugins else ""
    de_la_instancia = f"; los agentes de {quienes} las leen de la instancia" if leidos else ""
    return resultado(id, OK, f"{revisadas} skills precargadas, todas en disco y sin nada que las saltee{sin_verificar}{de_la_instancia}")


def chequear_hooks_de_agentes(agentes, lectores, con_claude):
    id = "agentes-hooks"
    if not con_claude:
        return resultado(id, NO_APLICA, f"en {nombres_de(lectores)}, los agentes salen de la plantilla sin el hooks: de su frontmatter")
    if not agentes:
        return resultado(id, NO_APLICA, f"la instancia no tiene agentes en {convencion.AGENTES}")
    con_hooks = [ruta.name for ruta, texto in agentes if texto is not None and declara(frontmatter(texto), r"hooks\s*:")]
    if con_hooks:
        ayuda = AYUDA_AGENTES_HOOKS + (AYUDA_AGENTES_HOOKS_SOLO_EN_CLAUDE.format(nombres_de(lectores)) if lectores else "")
        return resultado(id, AVISO, f"{', '.join(con_hooks)}: hooks: en el frontmatter, que Claude Code saltea en silencio sin la confianza "
                                    "de la carpeta", None, ayuda)
    return resultado(id, OK, "ningún agente declara hooks: en el frontmatter")


def pythons_de_los_hosts(ctx):
    declarados, _ = hosts_declarados(raiz_de_instancia(ctx))
    declarados = declarados or list(config_loader.HOSTS_POR_DEFECTO)
    pythons = {}
    for nombre in declarados:
        adaptador = registro_de_hosts.adaptador(nombre)
        pythons.setdefault(adaptador.PYTHON_EN_WINDOWS if ctx.windows else adaptador.PYTHON, []).append(nombre)
    return pythons, declarados != list(config_loader.HOSTS_POR_DEFECTO)


def ayuda_para_instalar(ctx, python):
    if not ctx.windows:
        return AYUDA_PYTHON3
    return AYUDA_PYTHON3_WINDOWS if python == "python3" else AYUDA_PYTHON_WINDOWS


def destino_del_appexeclink(ruta):
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                     wintypes.DWORD, wintypes.HANDLE]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                         wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    kernel32.DeviceIoControl.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    manija = kernel32.CreateFileW(str(ruta), 0, 7, None, 3, 0x00200000 | 0x02000000, None)
    if manija is None or manija == ctypes.c_void_p(-1).value:
        return None
    try:
        datos = ctypes.create_string_buffer(16 * 1024)
        leidos = wintypes.DWORD()
        if not kernel32.DeviceIoControl(manija, LEER_EL_ENLACE, None, 0, datos, len(datos), ctypes.byref(leidos), None):
            return None
        crudo = datos.raw[:leidos.value]
    finally:
        kernel32.CloseHandle(manija)
    if len(crudo) < 12 or struct.unpack_from("<I", crudo)[0] != ETIQUETA_DEL_ALIAS:
        return None
    largo = struct.unpack_from("<H", crudo, 4)[0]
    textos = crudo[12:8 + largo].decode("utf-16-le", "replace").split("\0")
    return textos[2] if len(textos) > 2 and textos[2] else None


def destino_del_enlace(ruta):
    try:
        return os.readlink(ruta)
    except (OSError, ValueError, NotImplementedError):
        pass
    if os.name != "nt":
        return None
    try:
        if getattr(os.lstat(ruta), "st_reparse_tag", 0) != ETIQUETA_DEL_ALIAS:
            return None
    except (OSError, ValueError):
        return None
    return destino_del_appexeclink(ruta)


def es_alias_de_windows(ruta):
    destino = destino_del_enlace(ruta)
    if destino and PYTHON_DE_LA_STORE.search(destino):
        return False
    if ALIAS_DE_WINDOWS.search(str(ruta)) or (destino and PAQUETE_DE_WINDOWS.search(destino)):
        return True
    try:
        return getattr(os.lstat(ruta), "st_reparse_tag", 0) == ETIQUETA_DEL_ALIAS
    except (OSError, ValueError):
        return False


def interprete_sin_alias(nombre, entorno):
    archivo = nombre + ".exe"
    for carpeta in (entorno.get("PATH") or "").split(os.pathsep):
        carpeta = carpeta.replace('"', "")
        candidato = os.path.join(carpeta, archivo)
        if carpeta and not es_alias_de_windows(candidato) and os.path.isfile(candidato):
            return candidato
    local = entorno.get("LOCALAPPDATA")
    if not local:
        return None
    try:
        objetivo = Path(local, "Python", "bin", archivo + ".__target__").read_text(encoding="utf-8-sig").strip()
    except (OSError, ValueError):
        return None
    return objetivo if objetivo and not es_alias_de_windows(objetivo) and os.path.isfile(objetivo) else None


def interprete_de_los_hooks(ctx, python):
    ruta = ctx.which(python)
    if not ctx.windows:
        return ruta, None
    return ctx.interprete(python), ruta if ruta and ctx.es_alias(ruta) else None


def chequear_un_python(ctx, python, hosts):
    quien = f"los hooks de {', '.join(hosts)}" if hosts else "los hooks"
    ayuda = ayuda_para_instalar(ctx, python)
    ruta, alias = interprete_de_los_hooks(ctx, python)
    if not ruta and alias:
        sin_arranque = f"; {quien} no arrancan" if hosts else ""
        return resultado("python", FALTA, f"{python} del PATH es el alias de WindowsApps ({alias}) y no queda otro {python}, ni en el "
                                          f"PATH ni en %LOCALAPPDATA%\\Python\\bin{sin_arranque}", None,
                         f"{ayuda} {AYUDA_PYTHON.format(python)}")
    if not ruta:
        return resultado("python", FALTA, f"{python} no está en el PATH: {quien} lo llaman por nombre", None, ayuda)
    codigo, salida = ctx.ejecutar([ruta, "-I", "-c", SONDA_PYTHON])
    numero = leer_version(salida) if codigo == 0 else None
    if numero is None:
        motivo = primera_linea(salida)[:80] or ("no se pudo ejecutar" if codigo is None else f"sale con {codigo}")
        sin_arranque = f"; {quien} no arrancan" if hosts else ""
        return resultado("python", FALTA, f"{ruta} no corre: {motivo}{sin_arranque}", None, ayuda)
    if numero < PYTHON_MINIMO:
        return resultado("python", FALTA, f"{python} ({ruta}) es {texto_version(numero)} y {quien} piden {texto_version(PYTHON_MINIMO)} o más",
                         None, ayuda)
    version = f"Python {texto_version(numero)}"
    if alias:
        return resultado("python", AVISO, f"{version} ({ruta}): {python} del PATH es el alias de WindowsApps ({alias}); los hooks lo "
                                          f"saltan, pero un comando que lo llama por nombre lo arranca", None, AYUDA_PYTHON.format(python))
    if os.path.normcase(os.path.abspath(ruta)) == os.path.normcase(os.path.abspath(ctx.ejecutable)):
        return resultado("python", OK, f"{version} ({ruta})")
    del_path, real = ctx.medir(ruta), ctx.medir(ctx.ejecutable)
    if del_path - real > UMBRAL_MS:
        return resultado("python", AVISO, f"{version}: el {python} del PATH ({ruta}) arranca en {del_path:.0f} ms y el intérprete real en {real:.0f} ms; cada hook paga la diferencia", None, AYUDA_PYTHON.format(python))
    return resultado("python", OK, f"{version}: arranca en {del_path:.0f} ms")


def chequear_python(ctx):
    r = _revisar_los_pythons(ctx)
    en_codex = not ctx.windows and any("codex" in hosts for hosts in pythons_de_los_hosts(ctx)[0].values())
    return r._replace(detalle=PYTHON_DE_ESTA_SHELL.format(r.detalle)) if en_codex else r


def _revisar_los_pythons(ctx):
    pythons, nombrar = pythons_de_los_hosts(ctx)
    revisados = [(python, chequear_un_python(ctx, python, hosts if nombrar else None)) for python, hosts in pythons.items()]
    if len(revisados) == 1:
        return revisados[0][1]
    estados = {r.estado for _, r in revisados}
    estado = FALTA if FALTA in estados else AVISO if AVISO in estados else OK
    detalle = "; ".join(f"{python}: {r.detalle}" if r.estado == OK else r.detalle for python, r in revisados)
    ayuda = " ".join(dict.fromkeys(r.ayuda for _, r in revisados if r.estado != OK and r.ayuda))
    return resultado("python", estado, detalle, None, ayuda)


def sh_de(ctx):
    encontrado = ctx.which("sh")
    git = ctx.which("git") if ctx.windows and not encontrado else None
    if not git:
        return encontrado
    instalacion = Path(git).resolve().parents[1]
    for relativa in (("bin", "sh.exe"), ("usr", "bin", "sh.exe")):
        candidato = instalacion.joinpath(*relativa)
        if candidato.is_file():
            return str(candidato)
    return None


def comando_de_bash(ctx, archivo):
    datos = registro_de_hosts.leer_hooks(Path(ctx.plugin) / archivo)
    for evento, grupo, _, manejador in registro_de_hosts.manejadores(datos):
        if evento == registro_de_hosts.PRE and "Bash" in datos["hooks"][evento][grupo].get("matcher", "").split("|"):
            return manejador.get("command")
    return None


def freno_con(ctx, python, alias):
    raiz, sh, archivo = raiz_de_instancia(ctx), sh_de(ctx), registro_de_hosts.adaptador(CLAUDE_CODE).ARCHIVO_DE_HOOKS
    if raiz is None:
        return NO_APLICA, FUERA_DE_UNA_INSTANCIA, ""
    if config_loader.hook_apagado(raiz, GUARD):
        return NO_APLICA, f"{GUARD} está apagado en {config_loader.NOMBRE}: lo dice el ítem hooks-apagados", ""
    sonda = Sonda(f"el hook de Bash de {archivo}", "frena un push forzado de prueba", 2, SU_FRENO, FALTA, AYUDA_SIN_FRENO)
    if sh is None:
        return AVISO, f"no se probó {sonda.hook}: no hay un sh para correrlo", AYUDA_SIN_SH
    comando = comando_de_bash(ctx, archivo)
    if comando is None:
        return FALTA, f"{archivo} no trae un hook para Bash", AYUDA_SIN_FRENO
    try:
        temporal = tempfile.TemporaryDirectory(prefix="odd-ws-doctor-", ignore_cleanup_errors=True)
    except OSError as problema:
        return AVISO, f"no se probó {sonda.hook}: no se pudo crear la carpeta temporal: {problema}", ""
    with temporal as sin_aceptar:
        Path(sin_aceptar, config_loader.NOMBRE).write_text("{}", encoding="utf-8")
        entrada = json.dumps({"hook_event_name": registro_de_hosts.PRE, "tool_name": "Bash", "tool_input": {"command": PUSH_DE_PRUEBA}, "cwd": sin_aceptar})
        entorno = {"CLAUDE_PLUGIN_ROOT": str(ctx.plugin), "CLAUDE_PROJECT_DIR": sin_aceptar}
        medido = medir_una_sonda(ctx, sonda, python, alias, [sh, "-c", comando], entorno, entrada.encode("utf-8"))
    return con_writer_guard(*medido) if medido[0] == OK else medido


def con_writer_guard(estado, detalle, ayuda):
    try:
        despachar.importar(GUARD_DEL_WRITER)
    except (Exception, SystemExit) as error:
        return FALTA, f"{detalle}; {SIN_GUARD_DEL_WRITER % (GUARD_DEL_WRITER, despachar._motivo(error))}", AYUDA_ACTUALIZAR
    return estado, detalle, ayuda


def arranque_con(ctx, python, hosts):
    ruta, saltado = interprete_de_los_hooks(ctx, python)
    if not ruta:
        motivo = f"{python} del PATH es el alias de WindowsApps y no queda otro" if saltado else f"{python} no está en el PATH"
        return NO_APLICA, f"{motivo}: lo dice el ítem python", ""
    alias = f"; salta el alias de WindowsApps ({saltado})" if saltado else ""
    if CLAUDE_CODE in hosts:
        return freno_con(ctx, python, alias)
    sonda = Sonda(f"{HOOK_DE_MUESTRA} ({' y '.join(CHEQUEOS_DE_MUESTRA)})", "arranca", 0, "", AVISO, AYUDA_ARRANQUE_ROTO)
    args = [ruta, str(Path(ctx.plugin) / "scripts" / HOOK_DE_MUESTRA), despachar.ARRANQUE, *CHEQUEOS_DE_MUESTRA]
    return medir_una_sonda(ctx, sonda, python, alias, args)


def medir_una_sonda(ctx, sonda, python, alias, args, entorno=None, entrada=b""):
    tiempos, quedan = [], MARGEN_DEL_ARRANQUE
    while len(tiempos) < CORRIDAS_DEL_ARRANQUE and quedan > 0:
        milisegundos, codigo, salida = ctx.cronometrar(args, quedan, entorno, entrada)
        if milisegundos is None and codigo == 124:
            if tiempos:
                break
            return AVISO, f"{sonda.hook} no arrancó con {python} en {MARGEN_DEL_ARRANQUE} s{alias}", AYUDA_ARRANQUE
        if codigo != sonda.codigo or sonda.dice not in salida:
            lineas = [linea.strip() for linea in salida.splitlines() if linea.strip() and not linea.startswith("{")]
            motivo = lineas[-1][:120] if lineas else ("no se pudo ejecutar" if codigo is None else f"sale con {codigo}")
            return sonda.estado, f"{sonda.hook} no {sonda.hace} con {python}: {motivo}", sonda.ayuda
        tiempos.append(milisegundos)
        quedan -= milisegundos / 1000
    procesos = "1 proceso nuevo" if len(tiempos) == 1 else f"mediana de {len(tiempos)} procesos nuevos"
    return OK, (f"{sonda.hook} {sonda.hace} con {python} en {statistics.median(tiempos):.0f} ms ({procesos}; el más lento, "
                f"{max(tiempos):.0f} ms){alias}"), ""


def chequear_arranque(ctx, python):
    if python.estado == FALTA:
        return resultado(ARRANQUE, NO_APLICA, "los hooks no arrancan: lo dice el ítem python")
    medidos = [(nombre, *arranque_con(ctx, nombre, hosts)) for nombre, hosts in pythons_de_los_hosts(ctx)[0].items()]
    estados = {estado for _, estado, _, _ in medidos}
    estado = next(estado for estado in (FALTA, AVISO, OK, NO_APLICA) if estado in estados)
    ayuda = " ".join(dict.fromkeys(ayuda for _, _, _, ayuda in medidos if ayuda))
    return resultado(ARRANQUE, estado, "; ".join(detalle for _, _, detalle, _ in medidos), None, ayuda)


def ayuda_para_las_credenciales(ctx):
    if ctx.windows:
        return AYUDA_CREDENCIALES
    return AYUDA_CREDENCIALES_MACOS if rutas.PLATAFORMA == "darwin" else AYUDA_CREDENCIALES_LINUX


def chequear_credenciales(ctx):
    codigo, salida = ctx.ejecutar(["git", "config", "--get", "credential.helper"])
    if codigo is None:
        return resultado("git-credenciales", FALTA, "git no está instalado", None, "Instala Git for Windows." if ctx.windows else "Instala Git.")
    if codigo == 0 and primera_linea(salida):
        return resultado("git-credenciales", OK, f"credential.helper = {primera_linea(salida)}")
    return resultado("git-credenciales", AVISO, f"sin credential.helper: git no puede guardar la credencial de GitHub ({OPCIONAL_CREDENCIALES})",
                     None, ayuda_para_las_credenciales(ctx))


def chequear_version(ctx, id, args, minimo, ayuda, opcional=False):
    falta, sufijo = (AVISO, f" ({OPCIONAL})") if opcional else (FALTA, "")
    codigo, salida = ctx.ejecutar(args)
    if codigo is None:
        falta, ayuda = (NO_APLICA, "") if opcional else (FALTA, ayuda)
        return resultado(id, falta, f"{args[0]} no está instalado", None, ayuda), False
    version = leer_version(salida)
    if version is None:
        return resultado(id, AVISO, f"no se pudo leer la versión: {primera_linea(salida)[:80] or '(vacío)'}", None, ayuda), True
    if minimo and version < minimo:
        return resultado(id, falta, f"{texto_version(version)} es menor que {texto_version(minimo)}{sufijo}", None, ayuda), True
    return resultado(id, OK, texto_version(version)), True


def chequear_gentle(ctx):
    return chequear_version(ctx, "gentle-ai", ["gentle-ai", "version"], (4, 2, 0), AYUDA_GENTLE, opcional=True)


def chequear_rdd(ctx, hay_gentle):
    if not hay_gentle:
        return resultado("rdd", NO_APLICA, "gentle-ai no está instalado")
    if config_loader.es_controles(raiz_de_instancia(ctx)):
        return resultado("rdd", NO_APLICA, "en el perfil controles se mira en cada repo, donde está el código: rdd-<repo>")
    codigo, salida = ctx.ejecutar(["gentle-ai", "review", "mode", "status"])
    estado = primera_linea(salida)
    if codigo == 0 and re.search(r":\s*off\b", estado):
        return resultado("rdd", OK, estado)
    if codigo == 0 and re.search(r":\s*on\b", estado):
        raiz = raiz_de_instancia(ctx)
        if raiz is None:
            return resultado("rdd", NO_APLICA, f"{estado}; fuera de una instancia, el RDD nativo es tu revisión")
        repo = raiz_del_repo_de(ctx, raiz)
        if repo is None:
            return resultado("rdd", AVISO, estado, None, AYUDA_RDD_SIN_REPO)
        return resultado("rdd", AVISO, estado, [*APAGAR_RDD, "--scope", "clone", "--cwd", str(repo)], AYUDA_RDD)
    return resultado("rdd", AVISO, f"no se pudo leer el estado del RDD: {estado or '(vacío)'}", None, AYUDA_RDD)


def chequear_rdd_de_repos(ctx, hay_gentle):
    raiz = raiz_de_instancia(ctx)
    if raiz is None or not hay_gentle:
        return []
    try:
        config = config_loader.cargar(raiz)
    except config_loader.ConfigRota:
        return []
    controles = config_loader.es_controles(raiz)
    return [rdd_de_un_repo(ctx, clave, repo["path"], controles) for clave, repo in config["repos"].items()]


def rdd_de_un_repo(ctx, clave, ruta, controles):
    id = f"rdd-{clave}"
    codigo, salida = ctx.ejecutar([*STATUS_DEL_RDD, "--cwd", ruta, "--json"])
    estado, resto = leer_el_rdd(salida)
    ilegible = AYUDA_RDD_DEL_REPO_ILEGIBLE.format(ruta)
    if estado is None:
        return resultado(id, AVISO, f"no se pudo leer el estado del RDD: {resto}", None, ilegible)
    if codigo != 0 or not rdd_resuelto(estado):
        motivo = f": {resto}" if resto else ""
        return resultado(id, AVISO, f"gentle-ai no pudo resolver el RDD de este repo (unavailable){motivo}", None, ilegible)
    decide = f"RDD {estado['effective']}, lo decide {FUENTES_DEL_RDD[estado['source']]}"
    if estado["effective"] == "off" and controles:
        return resultado(id, AVISO, f"{decide}: con el perfil controles, este repo queda sin revisión", None, AYUDA_RDD_CONTROLES)
    if estado["effective"] == "off":
        return resultado(id, OK, decide)
    if controles:
        return resultado(id, OK, f"{decide}; en el perfil controles, el RDD nativo es la revisión de este repo")
    return resultado(id, AVISO, f"{decide}: el RDD nativo revisa el código en este repo, donde vive", None, AYUDA_RDD_DEL_REPO)


def leer_el_rdd(salida):
    texto = (salida or "").lstrip()
    try:
        datos, fin = json.JSONDecoder().raw_decode(texto)
    except ValueError:
        return None, primera_linea(texto)[:80] or "(vacío)"
    estado = datos.get("status") if isinstance(datos, dict) else None
    if not isinstance(estado, dict) or estado.get("effective") not in ("on", "off") or not all(
            isinstance(estado.get(clave), str) for clave in ("source", "global", "clone_local")):
        return None, "el JSON no trae status.effective en on u off"
    return estado, primera_linea(texto[fin:])


def rdd_resuelto(estado):
    if estado["source"] == "default":
        return estado["global"] == estado["clone_local"] == "" and estado["effective"] == "on"
    return estado["source"] in ("global", "clone_local") and estado[estado["source"]] != ""


def chequear_telemetria(ctx, hay_gentle):
    if not hay_gentle:
        return resultado("telemetria", NO_APLICA, "gentle-ai no está instalado")
    codigo, salida = ctx.ejecutar(["gentle-ai", "telemetry", "status"])
    estado = primera_linea(salida)
    if codigo == 0 and "disabled" in estado:
        return resultado("telemetria", OK, estado)
    return resultado("telemetria", AVISO, estado or "no se pudo leer el estado de la telemetría", None, AYUDA_TELEMETRIA)


def _scripts_de(tokens):
    for posicion, token in enumerate(tokens):
        if token.endswith(".py"):
            script = os.path.basename(token.replace("\\", "/"))
            yield script
            if script == DESPACHADOR:
                yield from (chequeo + ".py" for chequeo in despachar.chequeos_de(tokens[posicion + 1:]))


def _argumentos_del_script(tokens, scripts):
    for posicion, token in enumerate(tokens):
        script = os.path.basename(token.replace("\\", "/"))
        if script in scripts:
            return script, tokens[posicion + 1:]
    return None, None


def _con_host(valor, argumentos):
    if not any(argumento == "--host" or argumento.startswith("--host=") for argumento in argumentos):
        return f"sin --host (corre como {CLAUDE_CODE})"
    if valor is None:
        return "con --host vacío"
    if valor not in registro_de_hosts.NOMBRES:
        return f"con --host {valor!r}, que no es un host conocido"
    return f"con --host {valor}"


def problemas_de_los_archivos_de_hooks(ctx, declarados):
    problemas, ayudas = [], []
    for nombre in declarados:
        adaptador = registro_de_hosts.adaptador(nombre)
        revisar = getattr(adaptador, "problemas_de_hooks", None)
        propios = revisar(ctx) if revisar else []
        problemas += propios
        ayudas += [adaptador.AYUDA_HOOKS] if propios else []
    return problemas, ayudas


def chequear_hooks_host(ctx, raiz, declarados):
    id = "hooks-host"
    registrados = [(nombre, *registrado) for nombre in declarados
                   for registrado in registro_de_hosts.adaptador(nombre).hooks_registrados(ctx, raiz)]
    scripts = {script for _, _, tokens, propio in registrados if propio and tokens for script in _scripts_de(tokens)}
    malos, avisos, revisados, handlers = [], [], 0, set()
    for nombre, origen, tokens, propio in registrados:
        if tokens is None:
            (malos if propio else avisos).append(f"{origen} no se puede leer")
            continue
        script, argumentos = _argumentos_del_script(tokens, scripts)
        if script is None:
            continue
        revisados += 1
        handlers.add((nombre, origen[:-len(SUFIJO_WINDOWS)] if origen.endswith(SUFIJO_WINDOWS) else origen))
        valor = host_de(argumentos)
        if valor != nombre:
            malos.append(f"{origen}: {script} {_con_host(valor, argumentos)}, y el hook es de {nombre}")
    de_los_archivos, ayudas = problemas_de_los_archivos_de_hooks(ctx, declarados)
    if de_los_archivos:
        ayuda = " ".join(([AYUDA_HOOKS_HOST] if malos or avisos else []) + ayudas)
        return resultado(id, FALTA, "; ".join(malos + de_los_archivos + avisos), None, ayuda)
    if malos:
        return resultado(id, FALTA, "; ".join(malos + avisos), None, AYUDA_HOOKS_HOST)
    if avisos:
        return resultado(id, AVISO, "; ".join(avisos), None, AYUDA_HOOKS_HOST)
    comandos = f" ({revisados} comandos)" if revisados != len(handlers) else ""
    return resultado(id, OK, f"{len(handlers)} hooks de {', '.join(declarados)}{comandos}, cada uno con el --host de su archivo")


def versiones_de_los_hosts(ctx):
    declarados, _ = hosts_declarados(raiz_de_instancia(ctx))
    if declarados is None:
        return {}
    versiones = {nombre: registro_de_hosts.adaptador(nombre).version(ctx, NUCLEO) for nombre in declarados}
    instalados = [nombre for nombre in declarados if versiones[nombre][1]]
    estados = {}
    for nombre in declarados:
        version, instalado = versiones[nombre]
        if instalado:
            estados[nombre] = (version, CLI_INSTALADO)
        elif instalados:
            estados[nombre] = (version._replace(estado=AVISO, detalle=f"{version.detalle}: esta máquina trabaja con {', '.join(instalados)}, "
                                                                        "que la instancia también declara"), CLI_DE_OTRO_HOST)
        else:
            estados[nombre] = (version, CLI_AUSENTE)
    return estados


def chequear_hosts(ctx, versiones):
    raiz = raiz_de_instancia(ctx)
    declarados, error = hosts_declarados(raiz)
    if declarados is None:
        return [resultado("hosts", FALTA, f"no se pueden revisar los hosts: {error}", None, AYUDA_CONFIG)]
    resultados = []
    for nombre in declarados:
        version, cli = versiones[nombre]
        resultados += [version, *registro_de_hosts.adaptador(nombre).chequeos(ctx, raiz, NUCLEO, cli)]
    if declarados != list(config_loader.HOSTS_POR_DEFECTO):
        resultados.append(chequear_hooks_host(ctx, raiz, declarados))
    return resultados


NUCLEO = types.SimpleNamespace(
    OK=OK, FALTA=FALTA, AVISO=AVISO, NO_APLICA=NO_APLICA, MARKETPLACES=MARKETPLACES, URL_MARKETPLACE=URL_MARKETPLACE,
    PLUGIN=PLUGIN, CLAVES=CLAVES, AYUDA_CONFIG=AYUDA_CONFIG, CLI_INSTALADO=CLI_INSTALADO, CLI_AUSENTE=CLI_AUSENTE,
    CLI_DE_OTRO_HOST=CLI_DE_OTRO_HOST, resultado=resultado, chequear_version=chequear_version, raiz_del_repo_de=raiz_del_repo_de,
    leer_version=leer_version, texto_version=texto_version, primera_linea=primera_linea, raiz_de_instancia=raiz_de_instancia,
    desde_el_home=desde_el_home, misma_carpeta=misma_carpeta,
)


def diagnosticar(ctx):
    raiz = raiz_del_clon(ctx)
    versiones = versiones_de_los_hosts(ctx)
    gentle, hay_gentle = chequear_gentle(ctx)
    engram, _ = chequear_version(ctx, "engram", ["engram", "version"], (3, 5, 0), AYUDA_ENGRAM, opcional=True)
    jq, _ = chequear_version(ctx, "jq", ["jq", "--version"], None, AYUDA_JQ, opcional=True)
    python = chequear_python(ctx)
    return [
        chequear_repo_hooks(ctx, raiz),
        chequear_lista_negra(ctx, raiz),
        chequear_plugin_root(ctx),
        *chequear_copia_de_prueba(ctx),
        *chequear_aceptada(ctx),
        *chequear_instancia(ctx, hay_gentle),
        *chequear_hooks_apagados(ctx),
        *chequear_perfil(ctx),
        *chequear_hooks_de_repos(ctx),
        *chequear_registro(ctx),
        *chequear_fallas_de_hooks(ctx),
        *chequear_plantillas(ctx),
        *chequear_desviaciones(ctx),
        *chequear_carga_entera(ctx),
        *chequear_writers(ctx),
        *chequear_paquetes(ctx),
        *chequear_scriptdom(ctx),
        *chequear_linea_base(ctx),
        *chequear_agentes(ctx, versiones),
        python,
        chequear_arranque(ctx, python),
        chequear_credenciales(ctx),
        *chequear_hosts(ctx, versiones),
        gentle,
        chequear_rdd(ctx, hay_gentle),
        *chequear_rdd_de_repos(ctx, hay_gentle),
        chequear_telemetria(ctx, hay_gentle),
        engram,
        jq,
    ]


def agrupar(resultados):
    grupos = ((ENCABEZADO_PLANTILLA, [r for r in resultados if r.id in DE_LA_PLANTILLA]),
              (ENCABEZADO_MAQUINA, [r for r in resultados if r.id in DE_LA_MAQUINA]),
              (ENCABEZADO_INSTANCIA, [r for r in resultados if r.id not in DE_LA_PLANTILLA | DE_LA_MAQUINA]))
    return [(encabezado, filas) for encabezado, filas in grupos if filas]


def imprimir(resultados, todo=False):
    visibles = [r for r in resultados if todo or r.estado in (FALTA, AVISO)]
    ancho = max((len(r.id) for r in visibles), default=0)
    sangria = " " * (ancho + 13)
    for encabezado, filas in agrupar(visibles):
        print(encabezado)
        for r in filas:
            print(f"{r.id:<{ancho}}  {r.estado:<9}  {r.detalle}".replace("\n", "\n" + sangria))
            if r.estado in (FALTA, AVISO):
                if r.comando:
                    print(f"{sangria}arreglo: --arreglar {r.id}  ({' '.join(r.comando)})")
                elif r.arreglo:
                    print(f"{sangria}arreglo: --arreglar {r.id}")
                if r.ayuda:
                    print(f"{sangria}cómo: {r.ayuda}")
        print()
    if not todo:
        en_orden, no_aplican = (sum(r.estado == estado and r.id not in DE_LA_PLANTILLA for r in resultados) for estado in (OK, NO_APLICA))
        print(f"{en_orden} en orden y {no_aplican} que no aplican o no se pudieron mirar; `{TODO}` los muestra")
    faltas = sum(r.estado == FALTA for r in resultados)
    avisos = sum(r.estado == AVISO for r in resultados)
    print(f"{faltas} FALTA, {avisos} AVISO")


def arreglar(ctx, resultados, objetivo):
    elegido = next((r for r in resultados if r.id == objetivo), None)
    if elegido is None and objetivo == ID_ACEPTADA:
        print(f"{objetivo}: {OK}; no hay ninguna por aceptar en esta carpeta")
        return 0
    if elegido is None:
        print(f"no existe el ítem «{objetivo}». Ítems: {', '.join(r.id for r in resultados)}")
        return 2
    if elegido.estado in (OK, NO_APLICA):
        print(f"{objetivo}: {elegido.estado}; no hay nada que arreglar")
        return 0
    if not elegido.comando and not elegido.arreglo:
        print(f"{objetivo} no tiene arreglo automático. {elegido.ayuda}")
        return 2
    if elegido.arreglo:
        try:
            print("escribiendo: " + elegido.arreglo())
        except OSError as error:
            print(NO_SE_PUDO.format(objetivo, error, f'{calibracion.interprete()} "{Path(ctx.plugin) / "scripts" / "doctor.py"}" --arreglar {objetivo}'))
            return 1
    else:
        print("ejecutando: " + " ".join(elegido.comando))
        _, salida = ctx.ejecutar(elegido.comando)
        if salida.strip():
            print(salida.strip())
    nuevo = next((r for r in diagnosticar(ctx) if r.id == objetivo), None)
    if nuevo is None:
        print(f"{objetivo}: {OK}; vuelve a correr el doctor")
        return 0
    print(f"{objetivo}: {nuevo.estado} — {nuevo.detalle}")
    return 1 if nuevo.estado == FALTA else 0


def renormalizar(ctx, resultados):
    eol = next((r for r in resultados if r.id == ID_EOL), None)
    if eol is None:
        print(f"no existe el ítem «{ID_EOL}». Ítems: {', '.join(r.id for r in resultados)}")
        return 2
    if eol.estado == NO_APLICA:
        print(f"{ID_EOL}: {NO_APLICA}; no hay nada que renormalizar")
        return 0
    raiz = raiz_de_instancia(ctx)
    if not saltos_de_linea(ctx, raiz)[0]:
        print(f"{ID_EOL}: falta {LINEA_LF} en {GITATTRIBUTES}; primero --arreglar {ID_EOL} y después {RENORMALIZAR}")
        return 2
    git = ["git", "-C", str(raiz)]
    codigo, indice, error = leer_el_indice(ctx, raiz)
    if codigo != 0:
        print(f"no se pudo leer el índice: {primera_linea(error)[:200] or '(sin salida)'}")
        return 1
    candidatas, sin_tocar, forzadas, forzadas_sin_tocar = entradas_con_crlf(indice)
    leidas = candidatas + forzadas + forzadas_sin_tocar
    contenidos, falla, error = leer_blobs(ctx, git, list(dict.fromkeys(sha for _, sha, _ in leidas)))
    if falla is None:
        convertidos, falla, error = escribir_blobs(ctx, git, list(dict.fromkeys(sha for _, sha, _ in candidatas)), contenidos)
    if falla is not None:
        cual = "" if falla == TODO_EL_LOTE else " " + legible(next(ruta for _, sha, ruta in leidas if sha == falla))
        print(f"no se pudo renormalizar{cual}: {primera_linea(error)[:200] or '(sin salida)'}")
        return 1
    nuevas = [b"%s %s\t%s\0" % (modo, convertidos[sha], ruta) for modo, sha, ruta in candidatas]
    if nuevas:
        codigo, _, error = ctx.ejecutar_en_bytes([*git, "update-index", "-z", "--index-info"], b"".join(nuevas))
        if codigo != 0:
            print(f"no se pudo actualizar el índice: {primera_linea(error)[:200] or '(sin salida)'}")
            return 1
        print(f"stageados ({len(candidatas)}): {', '.join(legible(ruta) for _, _, ruta in candidatas)}")
    else:
        print(SIN_RENORMALIZAR)
    sin_tocar = sorted({*sin_tocar, *(ruta for _, sha, ruta in forzadas_sin_tocar if b"\r\n" in contenidos[sha])})
    if sin_tocar:
        print(f"sin tocar ({len(sin_tocar)}), en conflicto o con skip-worktree o assume-unchanged: {', '.join(map(legible, sin_tocar))}")
    binarias = [ruta for _, sha, ruta in forzadas if b"\r\n" in contenidos[sha]]
    if binarias:
        print(SIN_TOCAR_BINARIOS.format(len(binarias), ", ".join(map(legible, binarias))))
    if nuevas:
        print(RENORMALIZADO)
    if eol.estado == AVISO:
        print(SIGUE_EN_AVISO.format(eol.detalle))
    return 0


def leer_el_indice(ctx, raiz):
    return ctx.ejecutar_en_bytes(["git", "-C", str(raiz), "ls-files", "-s", "-v", "--eol", "-z"])


def leer_blobs(ctx, git, shas):
    if not shas:
        return {}, None, ""
    codigo, salida, error = ctx.ejecutar_en_bytes([*git, "cat-file", "--batch"], b"".join(sha + b"\n" for sha in shas))
    if codigo in SIN_RESPUESTA:
        return {}, TODO_EL_LOTE, f"git cat-file --batch {SIN_RESPUESTA[codigo]}"
    contenidos, posicion = {}, 0
    for sha in shas:
        fin = salida.find(b"\n", posicion)
        cabecera = salida[posicion:fin].split() if fin >= 0 else []
        tamano = int(cabecera[2]) if len(cabecera) == 3 and cabecera[:2] == [sha, b"blob"] and cabecera[2].isdigit() else -1
        if tamano < 0 or len(salida) < fin + 1 + tamano:
            return {}, sha, error or legible(salida[posicion:fin] if fin >= 0 else b"")
        contenidos[sha] = salida[fin + 1:fin + 1 + tamano]
        posicion = fin + 2 + tamano
    return contenidos, None, ""


def escribir_blobs(ctx, git, shas, contenidos):
    if not shas:
        return {}, None, ""
    try:
        temporal = tempfile.TemporaryDirectory(prefix="odd-ws-renormalizar-", ignore_cleanup_errors=True)
    except OSError as problema:
        return {}, TODO_EL_LOTE, f"no se pudo crear la carpeta temporal: {problema}"
    escritos = 0
    try:
        with temporal as carpeta:
            rutas = [Path(carpeta) / str(n) for n in range(len(shas))]
            for ruta, sha in zip(rutas, shas):
                ruta.write_bytes(contenidos[sha].replace(b"\r\n", b"\n"))
                escritos += 1
            codigo, salida, error = ctx.ejecutar_en_bytes([*git, "hash-object", "-w", "--no-filters", "--stdin-paths"],
                                                          b"".join(os.fsencode(ruta) + b"\n" for ruta in rutas))
    except OSError as problema:
        return {}, shas[min(escritos, len(shas) - 1)], str(problema)
    if codigo in SIN_RESPUESTA:
        return {}, TODO_EL_LOTE, f"git hash-object --stdin-paths {SIN_RESPUESTA[codigo]}"
    nuevos = salida.split()
    if len(nuevos) < len(shas):
        return {}, shas[len(nuevos)], error
    return dict(zip(shas, nuevos)), None, ""


def entradas_con_crlf(indice):
    candidatas, sin_tocar, forzadas, forzadas_sin_tocar = [], [], [], []
    for registro in indice.split(b"\0"):
        partes = registro.split(b"\t", 2)
        if len(partes) != 3:
            continue
        (marca, modo, sha, etapa), eol, ruta = partes[0].split(), partes[1].split(), partes[2]
        atributos = next(([eol[n][len(b"attr/"):], *eol[n + 1:]] for n in range(len(eol)) if eol[n].startswith(b"attr/")), [])
        limpia = marca == b"H" and etapa == b"0"
        if eol[0] == EOL_BINARIO and b"text" in atributos:
            (forzadas if limpia else forzadas_sin_tocar).append((modo, sha, ruta))
        if eol[0] not in EOL_A_RENORMALIZAR or not es_texto(atributos):
            continue
        if limpia:
            candidatas.append((modo, sha, ruta))
        else:
            sin_tocar.append(ruta)
    return candidatas, sin_tocar, forzadas, forzadas_sin_tocar


def es_texto(atributos):
    return b"-text" not in atributos and any(a == b"text" or a.startswith((b"text=", b"eol=")) for a in atributos)


def legible(ruta):
    return ruta.decode("utf-8", "replace")


def principal(argv, ctx=None):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    renormaliza, deja_editadas = (argv in (forma, forma[-1:] + forma[:-1]) for forma in (CON_RENORMALIZAR, CON_DEJAR_EDITADAS))
    if argv and argv != [TODO] and not renormaliza and not deja_editadas and (
            argv[0] != "--arreglar" or len(argv) != 2 or argv[1] in (RENORMALIZAR, plantillas_instancia.DEJAR_EDITADAS)):
        print(USO)
        return 2
    ctx = ctx or Contexto()
    resultados = diagnosticar(ctx)
    if renormaliza:
        return renormalizar(ctx, resultados)
    if deja_editadas:
        id = plantillas_instancia.ID
        return arreglar(ctx, [r for r in resultados if r.id != id] + chequear_plantillas(ctx, dejar_editadas=True), id)
    if argv and argv != [TODO]:
        return arreglar(ctx, resultados, argv[1])
    imprimir(resultados, todo=argv == [TODO])
    _gastar_los_avisos_de_la_sesion(ctx, resultados)
    return 1 if any(r.estado == FALTA for r in resultados) else 0


def _gastar_los_avisos_de_la_sesion(ctx, resultados):
    if not any(r.id == config_loader.ID_COBERTURA and r.estado == AVISO for r in resultados):
        return
    raiz = raiz_de_instancia(ctx)
    if raiz is not None:
        verificar_capa.primera_vez_en_la_sesion(raiz, config_loader.ID_COBERTURA)


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
