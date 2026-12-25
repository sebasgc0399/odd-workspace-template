import math
import os
import signal
import subprocess
import tempfile
from pathlib import Path

from odd_ws.rutas import programa

PLAZO_POR_DEFECTO = 60
ESPERA_TRAS_MATAR = 5
PLAZO_DE_TASKKILL = 20


def carpeta_de_filtros():
    if os.name == "nt":
        git_exe = programa("git")
        if git_exe:
            for padre in Path(git_exe).parents:
                candidato = padre / "usr" / "bin"
                if (candidato / "sort.exe").is_file():
                    return str(candidato)
        return None
    return "/usr/bin" if os.path.isdir("/usr/bin") else None


def plazo_valido(plazo):
    ok = isinstance(plazo, (int, float)) and not isinstance(plazo, bool) and math.isfinite(plazo) and plazo > 0
    return plazo if ok else PLAZO_POR_DEFECTO


def matar_arbol(proceso):
    if proceso.poll() is None:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=PLAZO_DE_TASKKILL)
            else:
                os.killpg(proceso.pid, signal.SIGKILL)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            proceso.kill()
        except OSError:
            pass
    try:
        proceso.wait(timeout=ESPERA_TRAS_MATAR)
    except subprocess.TimeoutExpired:
        pass


def lanzar(argv, cwd, env, plazo):
    opciones = {} if os.name == "nt" else {"start_new_session": True}
    with tempfile.TemporaryFile() as salida, tempfile.TemporaryFile() as error:
        proceso = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=salida, stderr=error, cwd=cwd, env=env, **opciones)
        try:
            codigo = proceso.wait(timeout=plazo_valido(plazo))
        except BaseException:
            matar_arbol(proceso)
            raise
        salida.seek(0)
        error.seek(0)
        return codigo, salida.read(), error.read()
