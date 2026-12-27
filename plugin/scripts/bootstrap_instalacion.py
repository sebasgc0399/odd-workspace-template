import sys

sys.dont_write_bytecode = True

from pathlib import Path

import config_loader
from doctor import CLAVE_PLUGIN, GITATTRIBUTES, HOOKS_PATH, LINEA_EOL, LINEA_LF, PRE_COMMIT, SETTINGS
from odd_ws import capas

CLAVES = ()
PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas"
PLANTILLA_PRE_COMMIT = "pre-commit"
PERMISOS_DEL_PRE_COMMIT = 0o755
PASOS_DESDE_LOS_REPOS = {
    "claude-code": ("paso de claude-code: claude plugin install " + CLAVE_PLUGIN + " --scope local, corrido en {rutas}; después, "
                    "/reload-plugins en la sesión que ya esté abierta ahí"),
    "codex": ("paso de codex: ninguno; el plugin es de usuario y sus hooks, con su confianza en /hooks, ya corren en {rutas} y "
              "encuentran esta instancia por el registro"),
    "pi": "paso de pi: ninguno; el paquete es global y sus hooks ya corren en {rutas} y encuentran esta instancia por el registro",
}


def pasos_desde_los_repos(hosts, rutas, por_encender):
    pasos = [(PASOS_DESDE_LOS_REPOS[host], por_encender if host == "claude-code" else rutas) for host in hosts if host in PASOS_DESDE_LOS_REPOS]
    return [paso.format(rutas=" y en ".join(map(str, suyas))) for paso, suyas in pasos if suyas]


def generar(spec):
    from bootstrap import GIT_HOOKS, GIT_INIT, AccionDeGit, serializar

    settings = serializar({"enabledPlugins": {CLAVE_PLUGIN: True}})
    del_ticket = [] if config_loader.perfil_de(spec["config"]) == config_loader.CONTROLES else [(capas.TICKET_SETTINGS, settings)]
    return [
        (PRE_COMMIT, (PLANTILLAS / PLANTILLA_PRE_COMMIT).read_bytes(), PERMISOS_DEL_PRE_COMMIT),
        (GITATTRIBUTES, "".join(linea + "\n" for linea in (LINEA_LF, LINEA_EOL)).encode("utf-8")),
        (SETTINGS, settings),
        *del_ticket,
        AccionDeGit(GIT_INIT, None),
        AccionDeGit(GIT_HOOKS, HOOKS_PATH),
    ]
