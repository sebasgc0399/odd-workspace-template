import json
import os
import re
from pathlib import Path

import config_loader
from odd_ws import archivos

COPIA_DE_EMERGENCIA = ".claude/plugin"
PLUGIN = "odd-ws"
MARKETPLACES = ("odd-ws", "odd-workspace-template")
VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?")


def vigente():
    return Path(__file__).resolve().parents[2]


def misma_carpeta(a, b):
    if config_loader.canonica(a) == config_loader.canonica(b):
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def instalada(ruta):
    carpeta = Path(os.path.abspath(str(ruta)))
    plugin, marketplace, cache = (padre.name.lower() for padre in (carpeta.parent, carpeta.parent.parent, carpeta.parent.parent.parent))
    if (plugin, cache) != (PLUGIN, "cache") or marketplace not in MARKETPLACES or not VERSION.fullmatch(carpeta.name):
        return None
    return marketplace, carpeta.name


def _de_la_misma_instalacion(a, b):
    if misma_carpeta(a.parent, b.parent):
        return True
    return bool(instalada(a) and instalada(b)) and misma_carpeta(a.parent.parent.parent, b.parent.parent.parent)


def anotar(local, datos, plugin):
    archivos.reemplazar(local, (json.dumps({**datos, "plugin_root": str(plugin)}, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return f"plugin_root = {plugin} en {local}"


def seguir_al_vigente(raiz, plugin=None):
    from odd_ws.plantillas_instancia import orden

    plugin = Path(plugin) if plugin is not None else vigente()
    raiz = Path(raiz)
    if (raiz / COPIA_DE_EMERGENCIA / "scripts" / "reglas.py").is_file():
        return None
    local = raiz / config_loader.NOMBRE_LOCAL
    try:
        datos = json.loads(local.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    anotado = datos.get("plugin_root") if isinstance(datos, dict) else None
    if not isinstance(anotado, str) or not anotado:
        return None
    anterior = Path(anotado)
    if not (VERSION.fullmatch(anterior.name) and VERSION.fullmatch(plugin.name)):
        return None
    if misma_carpeta(anterior, plugin) or not _de_la_misma_instalacion(anterior, plugin):
        return None
    if not (plugin / "scripts" / "reglas.py").is_file():
        return None
    if orden(plugin.name) <= orden(anterior.name) and (anterior / "scripts" / "reglas.py").is_file():
        return None
    try:
        anotar(local, datos, plugin)
    except OSError:
        return None
    return f"odd-ws pasó de la versión {anterior.name} a la {plugin.name}."
