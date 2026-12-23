import sys

sys.dont_write_bytecode = True

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
LANZADOR = AQUI / "odd-python"
LANZADOR_WINDOWS = AQUI / "odd-python.cmd"
PLANTILLA = PLUGIN / "plantillas" / "pre-commit"
HOOKS_CLAUDE = PLUGIN / "hooks" / "hooks.json"
HOOKS_CODEX = PLUGIN / "hooks" / "hooks.codex.json"
EN_WINDOWS = os.name == "nt"
SOLO_WINDOWS = "solo Windows tiene el alias de WindowsApps y corre el lanzador .cmd"
SOLO_POSIX = "en Windows, el lanzador sigue la regla del alias"
SIN_ENLACES = "crear un enlace simbólico en este Windows pide el modo desarrollador"
PAQUETES = (("PythonSoftwareFoundation.Python.3.12_x", True), ("PythonSoftwareFoundation.PythonManager_x", False),
            ("Microsoft.DesktopAppInstaller_x", False))
ENTRADA = '{"hook_event_name": "SessionStart", "source": "startup"}'
SIN_PYTHON = "no hay un {} fuera del alias de WindowsApps, ni en el PATH ni en %LOCALAPPDATA%\\Python\\bin"
SIN_PROCESO = {".", "odd_python", "case", "for", "set", "[", "continue", "exec"}
SHELLS = (("sh",), ("bash",), ("bash", "--posix"), ("dash",), ("zsh",))
BASH_ENV_AJENO = """odd_python() { echo ajena; }
python3() { echo ajena; }
readlink() { echo ajena; }
export -f odd_python python3 readlink
shopt -s expand_aliases execfail nocasematch extglob failglob nullglob
alias python3='echo alias' sh='echo alias'
IFS=ab
set -efu
"""
HOOK = ("import json, os, sys\n"
        "print(json.dumps({'ejecutable': sys.executable, 'marca': os.environ.get('ODD_WS_MARCA'), 'argv': sys.argv[1:], "
        "'entrada': sys.stdin.read()}))\n"
        "sys.exit(int(os.environ.get('ODD_WS_SALIDA', '0')))\n")
PRE_COMMIT_FALSO = "import json, os, sys\nprint(json.dumps({'marca': os.environ.get('ODD_WS_MARCA'), 'path': os.environ['PATH']}))\n"
SOBRANTES = []


def _quitar(funcion, ruta, _error):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        funcion(ruta)
    except OSError:
        pass


class Temporal:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="odd-python-test-"))
        return self.base

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_quitar)
        else:
            shutil.rmtree(self.base, onerror=_quitar)
        if self.base.exists():
            SOBRANTES.append(str(self.base))


def localizar_sh():
    encontrado = shutil.which("sh")
    if encontrado:
        return encontrado
    for relativa in (("bin", "sh.exe"), ("usr", "bin", "sh.exe")):
        candidato = Path(shutil.which("git")).resolve().parents[1].joinpath(*relativa)
        if candidato.is_file():
            return str(candidato)
    raise AssertionError("no hay un sh para correr el lanzador")


def comando_de_claude(script):
    datos = json.loads(HOOKS_CLAUDE.read_text(encoding="utf-8"))
    comandos = [h["command"] for grupos in datos["hooks"].values() for grupo in grupos for h in grupo["hooks"]
                if script in shlex.split(h["command"])]
    assert comandos, script
    return comandos[0]


def comando_de_codex(script):
    datos = json.loads(HOOKS_CODEX.read_text(encoding="utf-8"))
    comandos = [h["commandWindows"] for grupos in datos["hooks"].values() for grupo in grupos for h in grupo["hooks"]
                if "/scripts/%s" % script in h["command"]]
    assert comandos, script
    return comandos[0]


def plugin_falso(base, scripts):
    raiz = base / "con espacio y ñ" / "plugin"
    (raiz / "scripts").mkdir(parents=True, exist_ok=True)
    for lanzador in (LANZADOR, LANZADOR_WINDOWS, AQUI / "despachar.py"):
        shutil.copyfile(lanzador, raiz / "scripts" / lanzador.name)
    for nombre, codigo in scripts.items():
        (raiz / "scripts" / nombre).write_text(codigo, encoding="utf-8")
    return raiz


def interprete_de_windows(carpeta, nombre):
    carpeta.mkdir(parents=True, exist_ok=True)
    origen = Path(sys.base_prefix)
    for archivo in [origen / "python.exe", *origen.glob("*.dll")]:
        destino = carpeta / (nombre + ".exe" if archivo.name == "python.exe" else archivo.name)
        try:
            os.link(archivo, destino)
        except OSError:
            shutil.copy2(archivo, destino)
    return carpeta / (nombre + ".exe")


def interprete_de_posix(carpeta, nombre, marca, registro=None):
    carpeta.mkdir(parents=True, exist_ok=True)
    anotar = "printf '%%s\\n' %s >> \"%s\"\n" % (marca, registro.as_posix()) if registro else ""
    ruta = carpeta / nombre
    ruta.write_bytes(("#!/bin/sh\n%sODD_WS_MARCA=%s\nexport ODD_WS_MARCA\nexec \"%s\" \"$@\"\n"
                      % (anotar, marca, Path(sys.executable).as_posix())).encode("utf-8"))
    ruta.chmod(0o755)
    return ruta


def entorno(base, carpetas, local=None, **extra):
    propio = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "ODD_WS_", "CLAUDE_", "GIT_"))}
    propio["PATH"] = os.pathsep.join(str(carpeta) for carpeta in carpetas)
    propio["LOCALAPPDATA"] = str(local if local is not None else base / "local-vacio")
    if EN_WINDOWS:
        propio["PYTHONHOME"] = sys.base_prefix
    for nombre in ("gitconfig-global", "gitconfig-sistema"):
        (base / nombre).write_bytes(b"")
    propio.update(GIT_CONFIG_GLOBAL=str(base / "gitconfig-global"), GIT_CONFIG_SYSTEM=str(base / "gitconfig-sistema"),
                  GIT_CONFIG_NOSYSTEM="1")
    propio.update(extra)
    return propio


def alias_de(local):
    return local / "Microsoft" / "WindowsApps"


def sistema_de_windows():
    carpetas = [os.path.dirname(localizar_sh()), os.path.join(os.environ["SystemRoot"], "System32")]
    assert not any(Path(c, n).exists() for c in carpetas for n in ("python.exe", "python3.exe")), carpetas
    return carpetas


def shells():
    carpeta = os.pathsep.join([os.path.dirname(localizar_sh()), os.path.join(os.path.dirname(localizar_sh()), "..", "usr", "bin"),
                               os.environ["PATH"]])
    for nombre, *opciones in SHELLS:
        if EN_WINDOWS and nombre in ("sh", "bash"):
            yield [localizar_sh() if nombre == "sh" else str(Path(localizar_sh()).with_name("bash.exe")), *opciones]
        elif not EN_WINDOWS and shutil.which(nombre, path=carpeta):
            yield [shutil.which(nombre, path=carpeta), *opciones]


def correr_hook_de_claude(base, carpetas, local=None, script="verificar_capa.py", salida="0", shell=None, modo_del_lanzador=0o644, **extra):
    raiz = plugin_falso(base, {script: HOOK})
    if modo_del_lanzador is None:
        (raiz / "scripts" / LANZADOR.name).unlink()
    else:
        (raiz / "scripts" / LANZADOR.name).chmod(modo_del_lanzador)
    comando = comando_de_claude(script).replace("${CLAUDE_PLUGIN_ROOT}", str(raiz))
    env = entorno(base, [*carpetas, *(sistema_de_windows() if EN_WINDOWS else [])], local, CLAUDE_PLUGIN_ROOT=str(raiz), ODD_WS_SALIDA=salida,
                  **extra)
    r = subprocess.run([*(shell or [localizar_sh()]), "-c", comando], input=ENTRADA.encode("utf-8"), capture_output=True, env=env, timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def correr_hook_de_codex(base, carpetas, local=None, script="revisar_turno.py", salida="0"):
    raiz = plugin_falso(base, {script: HOOK})
    comando = comando_de_codex(script).replace("${PLUGIN_ROOT}", str(raiz))
    env = entorno(base, [*carpetas, *sistema_de_windows()], local, ODD_WS_SALIDA=salida)
    comspec = os.environ.get("COMSPEC", "cmd.exe")
    en_powershell = comando + "\nif ($?) { exit 0 }\nif ($LASTEXITCODE) { exit $LASTEXITCODE }\nexit 1"
    vistos = []
    for args in ('"%s" /C "%s"' % (comspec, comando), ["powershell.exe", "-NoProfile", "-Command", en_powershell]):
        r = subprocess.run(args, input=ENTRADA.encode("utf-8"), capture_output=True, env=env, timeout=60)
        vistos.append((r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")))
    assert vistos[0] == vistos[1], "cmd /C y PowerShell -Command, los dos shells de Codex, dan lo mismo: %r" % vistos
    return vistos[0]


def enlazar(destino, enlace):
    enlace.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(destino, enlace)
    except OSError:
        return False
    return True


def leido(salida):
    return json.loads(salida.strip().splitlines()[-1])


def mismo(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def python3_de_prueba(base):
    if (base / "real").is_dir():
        pass
    elif EN_WINDOWS:
        interprete_de_windows(base / "real", "python3")
    else:
        interprete_de_posix(base / "real", "python3", "real")
    return base / "real"


def test_un_hook_de_claude_code_corre_en_la_shell_que_ya_esta_y_sin_ningun_proceso_antes_del_de_python():
    with Temporal() as base:
        codigo, salida, errores = correr_hook_de_claude(base, [python3_de_prueba(base)], salida="3", shell=[localizar_sh(), "-x"],
                                                        PS4="+$BASH_SUBSHELL ")
        assert codigo == 3 and leido(salida)["argv"] == ["--plazo", "8"], (codigo, salida, errores)
        traza = [re.fullmatch(r"\++([0-9]*) '?([^\s']+).*", linea) for linea in errores.splitlines()]
        assert all(traza) and traza[0].group(2) == "." and [paso.group(2) for paso in traza].index("exec") == len(traza) - 1, errores
        ajenos = [paso.group(0) for paso in traza if paso.group(1) not in ("", "0") or not (paso.group(2) in SIN_PROCESO or "=" in paso.group(2))]
        assert ajenos == [], "otra shell o una subshell: cada una es un proceso más por hook: %r" % ajenos


def test_un_hook_de_claude_code_corre_igual_en_cada_shell_y_sin_el_lanzador_o_sin_python_nunca_sale_con_0():
    vistas = []
    for shell in shells():
        vistas.append(shell)
        with Temporal() as base:
            codigo, salida, errores = correr_hook_de_claude(base, [python3_de_prueba(base)], salida="3", shell=shell)
            assert codigo == 3 and errores == "", (shell, codigo, salida, errores)
            assert (leido(salida)["argv"], leido(salida)["entrada"]) == (["--plazo", "8"], ENTRADA), (shell, salida)
            for modo in (None,) if EN_WINDOWS or os.geteuid() == 0 else (None, 0):
                codigo, salida, errores = correr_hook_de_claude(base, [python3_de_prueba(base)], shell=shell, modo_del_lanzador=modo)
                assert codigo != 0 and salida == "" and "odd-python" in errores, (shell, modo, codigo, salida, errores)
        with Temporal() as base:
            vacia = base / "vacia"
            vacia.mkdir()
            codigo, salida, errores = correr_hook_de_claude(base, [vacia], shell=shell)
            assert (codigo, salida) == (1 if EN_WINDOWS else 127, "") and "python3" in errores, (shell, codigo, salida, errores)
            if EN_WINDOWS:
                assert errores.strip() == "odd-python: %s; /odd-ws:doctor lo revisa (item python)" % SIN_PYTHON.format("python3"), errores
    assert len(vistas) >= 2, vistas


def test_nada_de_la_shell_de_quien_llama_cambia_lo_que_corre_un_hook_de_claude_code():
    bash = next((shell for shell in shells() if Path(shell[0]).stem == "bash"), None)
    if bash is None:
        print("  salteada: BASH_ENV es de bash, y no hay uno")
        return
    with Temporal() as base:
        ajeno = base / "ajeno.sh"
        ajeno.write_bytes(BASH_ENV_AJENO.encode("ascii"))
        carpetas = [python3_de_prueba(base)]
        limpio = correr_hook_de_claude(base, carpetas, salida="3", shell=bash)
        assert limpio[0] == 3, limpio
        con_lo_ajeno = correr_hook_de_claude(base, carpetas, salida="3", shell=bash, BASH_ENV=str(ajeno))
        assert con_lo_ajeno == limpio, con_lo_ajeno
        assert correr_hook_de_claude(base, carpetas, salida="3", shell=bash, **{"BASH_FUNC_odd_python%%": "() { echo ajena; }"}) == limpio
        codigo, salida, errores = correr_hook_de_claude(base, carpetas, shell=bash, modo_del_lanzador=None, BASH_ENV=str(ajeno))
        assert codigo != 0 and salida == "", "una función ajena con el mismo nombre no corre sin el lanzador: %r" % ((codigo, salida, errores),)
        if EN_WINDOWS:
            local = base / "local"
            (local / "Python" / "bin").mkdir(parents=True)
            (local / "Python" / "bin" / "python3.exe.__target__").write_text(str(base / "real" / "python3.exe"), encoding="utf-8")
            assert correr_hook_de_claude(base, [], local, salida="3", shell=bash, BASH_ENV=str(ajeno))[0] == 3
            codigo, salida, errores = correr_hook_de_claude(base, [], shell=bash, BASH_ENV=str(ajeno))
            assert codigo == 1 and salida == "" and errores.startswith("odd-python: "), (codigo, salida, errores)


def test_el_lanzador_corre_tambien_como_un_script_suelto_que_es_como_lo_llama_una_copia_en_la_instancia():
    with Temporal() as base:
        raiz = plugin_falso(base, {"verificar_capa.py": HOOK})
        env = entorno(base, [python3_de_prueba(base), *(sistema_de_windows() if EN_WINDOWS else [])], ODD_WS_SALIDA="3")
        r = subprocess.run([localizar_sh(), (raiz / "scripts" / LANZADOR.name).as_posix(), "verificar_capa.py", "--plazo", "8"],
                           input=ENTRADA.encode("utf-8"), capture_output=True, env=env, timeout=60)
        assert r.returncode == 3 and leido(r.stdout.decode("utf-8"))["argv"] == ["--plazo", "8"], r


def test_el_lanzador_de_claude_code_en_windows_salta_el_python3_de_windowsapps_por_su_ruta():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    for alias in (Path("Microsoft", "WindowsApps"), Path("MICROSOFT", "windowsapps")):
        with Temporal() as base:
            local = base / "local"
            interprete_de_windows(local / alias, "python3")
            real = interprete_de_windows(base / "real", "python3")
            codigo, salida, errores = correr_hook_de_claude(base, [local / alias, base / "real"], local, salida="3")
            assert codigo == 3, (alias, codigo, salida, errores)
            datos = leido(salida)
            assert mismo(datos["ejecutable"], real), (alias, datos)
            assert (datos["argv"], datos["entrada"]) == (["--plazo", "8"], ENTRADA), datos


def test_el_lanzador_de_claude_code_en_windows_lee_cada_carpeta_del_path_tal_cual_sin_comodines():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        interprete_de_windows(base / "fueraX", "python3")
        real = interprete_de_windows(base / "real", "python3")
        codigo, salida, errores = correr_hook_de_claude(base, [base / "fuera*", base / "real"])
        assert codigo == 0, (codigo, salida, errores)
        assert mismo(leido(salida)["ejecutable"], real), "fuera* no es una carpeta del PATH: %r" % leido(salida)


def test_el_lanzador_de_claude_code_usa_el_alias_de_un_python_de_la_store_y_salta_los_demas_sin_arrancarlos():
    for paquete, de_la_store in PAQUETES:
        with Temporal() as base:
            registro = base / "llamados.txt"
            programas = base / "Program Files" / "WindowsApps" / paquete
            alias = alias_de(base / "local") / "python3.exe"
            if EN_WINDOWS:
                destino, real = interprete_de_windows(programas, "python3"), interprete_de_windows(base / "real", "python3")
                extra, sistema = {}, []
            else:
                destino = interprete_de_posix(programas, "python3.exe", "alias", registro)
                real = interprete_de_posix(base / "real", "python3.exe", "real", registro)
                extra = {"OSTYPE": "msys"}
                sistema = list(dict.fromkeys([os.path.dirname(shutil.which("readlink")), os.path.dirname(localizar_sh())]))
            if not enlazar(destino, alias):
                print("  salteada: " + SIN_ENLACES)
                return
            codigo, salida, errores = correr_hook_de_claude(base, [alias.parent, real.parent, *sistema], salida="3", **extra)
            assert codigo == 3, (paquete, codigo, salida, errores)
            datos = leido(salida)
            if EN_WINDOWS:
                assert mismo(datos["ejecutable"], real) is not de_la_store, (paquete, datos)
            else:
                assert datos["marca"] == ("alias" if de_la_store else "real"), (paquete, datos)
                assert ("alias" in registro.read_text(encoding="utf-8").split()) is de_la_store, (paquete, registro.read_text(encoding="utf-8"))


def test_el_lanzador_de_claude_code_en_windows_lee_un_target_que_termina_en_crlf():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        interprete_de_windows(alias_de(local), "python3")
        real = interprete_de_windows(base / "fuera-del-path", "python3")
        (local / "Python" / "bin").mkdir(parents=True)
        (local / "Python" / "bin" / "python3.exe.__target__").write_bytes(str(real).encode("utf-8") + b"\r\n")
        codigo, salida, errores = correr_hook_de_claude(base, [alias_de(local)], local)
        assert codigo == 0, (codigo, salida, errores)
        assert mismo(leido(salida)["ejecutable"], real), salida


def test_el_lanzador_de_claude_code_en_windows_sin_otro_python3_usa_el_target_del_install_manager():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        interprete_de_windows(alias_de(local), "python3")
        real = interprete_de_windows(base / "fuera-del-path", "python3")
        (local / "Python" / "bin").mkdir(parents=True)
        (local / "Python" / "bin" / "python3.exe.__target__").write_text(str(real), encoding="utf-8")
        codigo, salida, errores = correr_hook_de_claude(base, [alias_de(local)], local)
        assert codigo == 0, (codigo, salida, errores)
        assert mismo(leido(salida)["ejecutable"], real), salida


def test_el_lanzador_de_claude_code_en_windows_sin_ningun_python3_sale_con_1_y_lo_dice():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        alias = interprete_de_windows(alias_de(local), "python3")
        (local / "Python" / "bin").mkdir(parents=True)
        for objetivo in ("", str(alias)):
            (local / "Python" / "bin" / "python3.exe.__target__").write_text(objetivo, encoding="utf-8")
            codigo, salida, errores = correr_hook_de_claude(base, [alias_de(local)], local)
            assert (codigo, salida) == (1, ""), (objetivo, codigo, salida, errores)
            assert errores.strip() == "odd-python: %s; /odd-ws:doctor lo revisa (item python)" % SIN_PYTHON.format("python3"), errores


def test_el_lanzador_de_claude_code_fuera_de_windows_corre_el_python3_del_path_como_antes():
    if EN_WINDOWS:
        print("  salteada: " + SOLO_POSIX)
        return
    with Temporal() as base:
        primero = interprete_de_posix(base / "Microsoft" / "WindowsApps", "python3", "primero")
        interprete_de_posix(base / "otro", "python3", "segundo")
        sistema = base / "sistema"
        sistema.mkdir()
        (sistema / "sh").symlink_to(localizar_sh())
        carpetas = [primero.parent, base / "otro", sistema]
        codigo, salida, errores = correr_hook_de_claude(base, carpetas, salida="3")
        assert codigo == 3, (codigo, salida, errores)
        datos = leido(salida)
        assert (datos["marca"], datos["argv"], datos["entrada"]) == ("primero", ["--plazo", "8"], ENTRADA), datos
        codigo, salida, errores = correr_hook_de_claude(base, [sistema])
        assert codigo == 127 and salida == "" and "python3" in errores, (codigo, salida, errores)


def test_el_lanzador_de_codex_en_windows_salta_el_python_de_windowsapps_en_cmd_y_en_powershell():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    for alias in (Path("Microsoft", "WindowsApps"), Path("microsoft", "WINDOWSAPPS")):
        with Temporal() as base:
            local = base / "local"
            interprete_de_windows(local / alias, "python")
            real = interprete_de_windows(base / "real", "python")
            codigo, salida, errores = correr_hook_de_codex(base, [local / alias, base / "real"], local, salida="3")
            assert codigo == 3, (alias, codigo, salida, errores)
            datos = leido(salida)
            assert mismo(datos["ejecutable"], real), (alias, datos)
            assert (datos["argv"], datos["entrada"]) == (["--plazo", "8", "--host", "codex"], ENTRADA), datos


def test_el_lanzador_de_codex_en_windows_sin_otro_python_usa_el_target_del_install_manager():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        interprete_de_windows(alias_de(local), "python")
        real = interprete_de_windows(base / "fuera-del-path", "python")
        (local / "Python" / "bin").mkdir(parents=True)
        (local / "Python" / "bin" / "python.exe.__target__").write_text(str(real), encoding="utf-8")
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
        assert codigo == 0, (codigo, salida, errores)
        assert mismo(leido(salida)["ejecutable"], real), salida


def test_el_lanzador_de_codex_en_windows_con_un_perfil_no_ascii_corre_un_python_y_con_un_target_que_no_existe_el_del_install_manager():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "perfil José ñ" / "local"
        interprete_de_windows(alias_de(local), "python")
        real = interprete_de_windows(local / "Python" / "pythoncore-3.14-64", "python")
        lanzador = interprete_de_windows(local / "Python" / "bin", "python")
        objetivo = local / "Python" / "bin" / "python.exe.__target__"
        objetivo.write_bytes(str(real).encode("utf-8"))
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local, salida="3")
        assert codigo == 3, (codigo, salida, errores)
        datos = leido(salida)
        assert mismo(datos["ejecutable"], real) or mismo(datos["ejecutable"], lanzador), "el target en UTF-8 deja al hook sin Python: %r" % datos
        assert (datos["argv"], datos["entrada"]) == (["--plazo", "8", "--host", "codex"], ENTRADA), datos
        objetivo.write_bytes(str(base / "no-existe" / "python.exe").encode("ascii"))
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local, salida="3")
        assert codigo == 3, (codigo, salida, errores)
        assert mismo(leido(salida)["ejecutable"], lanzador), "un target que no existe no cae al lanzador de al lado: %r" % salida
        objetivo.write_bytes(str(alias_de(local) / "python.exe").encode("utf-8"))
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
        assert (codigo, salida) == (1, ""), "un target en el alias no cae al lanzador: %r" % ((codigo, salida, errores),)
        assert errores.strip() == "odd-python.cmd: %s; /odd-ws:doctor lo revisa (item python)" % SIN_PYTHON.format("python"), errores


def test_el_lanzador_de_codex_en_windows_usa_el_alias_por_paquete_de_un_python_de_la_store_despues_del_install_manager():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        interprete_de_windows(alias_de(local), "python")
        for paquete, de_la_store in PAQUETES:
            if not de_la_store:
                interprete_de_windows(alias_de(local) / paquete, "python")
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
        assert (codigo, salida) == (1, ""), "ni el del install manager ni el del instalador: %r" % ((codigo, salida, errores),)
        store = interprete_de_windows(alias_de(local) / PAQUETES[0][0], "python")
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
        assert codigo == 0 and mismo(leido(salida)["ejecutable"], store), (codigo, salida, errores)
        real = interprete_de_windows(base / "fuera-del-path", "python")
        (local / "Python" / "bin").mkdir(parents=True)
        (local / "Python" / "bin" / "python.exe.__target__").write_text(str(real), encoding="utf-8")
        codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
        assert codigo == 0 and mismo(leido(salida)["ejecutable"], real), "el install manager va antes: %r" % ((codigo, salida, errores),)


def test_el_lanzador_de_codex_en_windows_sin_ningun_python_sale_con_1_y_lo_dice():
    if not EN_WINDOWS:
        print("  salteada: " + SOLO_WINDOWS)
        return
    with Temporal() as base:
        local = base / "local"
        alias = interprete_de_windows(alias_de(local), "python")
        (local / "Python" / "bin").mkdir(parents=True)
        for objetivo in ("", str(alias)):
            (local / "Python" / "bin" / "python.exe.__target__").write_text(objetivo, encoding="utf-8")
            codigo, salida, errores = correr_hook_de_codex(base, [alias_de(local)], local)
            assert (codigo, salida) == (1, ""), (objetivo, codigo, salida, errores)
            assert errores.strip() == "odd-python.cmd: %s; /odd-ws:doctor lo revisa (item python)" % SIN_PYTHON.format("python"), errores


def sistema_sin_python(base):
    if EN_WINDOWS:
        return [os.path.dirname(shutil.which("git")), os.path.dirname(localizar_sh())]
    carpeta = base / "sistema"
    carpeta.mkdir()
    for nombre in ("git", "sh", "readlink"):
        (carpeta / nombre).symlink_to(localizar_sh() if nombre == "sh" else shutil.which(nombre))
    return [str(carpeta)]


def correr_plantilla(base, carpetas):
    raiz = base / "instancia"
    raiz.mkdir()
    plugin = base / "plugin"
    (plugin / "scripts").mkdir(parents=True)
    (plugin / "scripts" / "pre_commit.py").write_text(PRE_COMMIT_FALSO, encoding="utf-8")
    (raiz / "workspace.local.json").write_text(json.dumps({"plugin_root": str(plugin)}), encoding="utf-8")
    env = entorno(base, [*carpetas, *sistema_sin_python(base)])
    subprocess.run(["git", "init", "-q"], cwd=raiz, capture_output=True, env=env, check=True)
    r = subprocess.run([localizar_sh(), str(PLANTILLA)], cwd=raiz, capture_output=True, env=env, timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"), env["PATH"]


def test_el_pre_commit_de_la_instancia_salta_el_python_de_windowsapps_y_deja_el_path_como_estaba():
    for alias in (Path("Microsoft", "WindowsApps"), Path("MICROSOFT", "windowsApps", "Paquete")):
        with Temporal() as base:
            registro = base / "llamados.txt"
            for nombre in ("python3", "python", "py"):
                interprete_de_posix(base / "local" / alias, nombre, "alias", registro)
            interprete_de_posix(base / "real", "python", "real", registro)
            codigo, salida, errores, path = correr_plantilla(base, [base / "local" / alias, base / "real"])
            assert codigo == 0, (alias, codigo, salida, errores)
            datos = leido(salida)
            assert datos["marca"] == "real", (alias, datos)
            assert "alias" not in registro.read_text(encoding="utf-8").split(), registro.read_text(encoding="utf-8")
            assert str(alias) in datos["path"] or alias.as_posix() in datos["path"], "pre_commit.py hereda el PATH entero: %r" % datos


def test_el_pre_commit_de_la_instancia_deja_el_alias_de_un_python_de_la_store_y_salta_los_demas_sin_arrancarlos():
    for paquete, de_la_store in PAQUETES:
        with Temporal() as base:
            registro = base / "llamados.txt"
            destino = interprete_de_posix(base / "Program Files" / "WindowsApps" / paquete, "python3", "alias", registro)
            interprete_de_posix(base / "real", "python3", "real", registro)
            if not enlazar(destino, alias_de(base / "local") / "python3"):
                print("  salteada: " + SIN_ENLACES)
                return
            codigo, salida, errores, _ = correr_plantilla(base, [alias_de(base / "local"), base / "real"])
            assert codigo == 0, (paquete, codigo, salida, errores)
            assert leido(salida)["marca"] == ("alias" if de_la_store else "real"), (paquete, leido(salida))
            assert ("alias" in registro.read_text(encoding="utf-8").split()) is de_la_store, (paquete, registro.read_text(encoding="utf-8"))


def test_el_pre_commit_de_la_instancia_lee_cada_carpeta_del_path_tal_cual_sin_comodines():
    with Temporal() as base:
        registro = base / "llamados.txt"
        interprete_de_posix(base / "fueraX", "python3", "fuera", registro)
        interprete_de_posix(base / "real", "python3", "real", registro)
        codigo, salida, errores, _ = correr_plantilla(base, [base / "fuera*", base / "real"])
        assert codigo == 0, (codigo, salida, errores)
        assert leido(salida)["marca"] == "real", "fuera* no es una carpeta del PATH: %r" % leido(salida)
        assert "fuera" not in registro.read_text(encoding="utf-8").split(), registro.read_text(encoding="utf-8")


def test_el_pre_commit_de_la_instancia_con_solo_el_python_de_windowsapps_frena_con_el_motivo():
    with Temporal() as base:
        registro = base / "llamados.txt"
        for nombre in ("python3", "python", "py"):
            interprete_de_posix(alias_de(base / "local"), nombre, "alias", registro)
        codigo, salida, errores, _ = correr_plantilla(base, [alias_de(base / "local")])
        assert codigo == 1 and salida == "", (codigo, salida, errores)
        assert "pre-commit: python no corre desde el PATH (se probaron python3, python y py)" in errores, errores
        assert not registro.exists(), registro.read_text(encoding="utf-8")


def test_los_lanzadores_son_texto_ascii_sin_cr_y_el_cmd_sin_etiquetas():
    for lanzador in (LANZADOR, LANZADOR_WINDOWS):
        crudo = lanzador.read_bytes()
        crudo.decode("ascii")
        assert b"\r" not in crudo and crudo.endswith(b"\n"), lanzador.name
    lineas = LANZADOR_WINDOWS.read_text(encoding="ascii").splitlines()
    assert lineas[0] == "@echo off", lineas[0]
    etiquetas = [linea for linea in lineas if linea.lstrip().startswith(":") or "goto" in linea.lower() or "call :" in linea.lower()]
    assert etiquetas == [], "con fin de línea LF, cmd puede no encontrar una etiqueta en el borde de un bloque de 512 bytes: %r" % etiquetas


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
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
