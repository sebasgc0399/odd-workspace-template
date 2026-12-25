import contextlib
import importlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

PLAZO_HOLGADO = 120
FACTOR_DE_CARGA = 10
DUERME = [sys.executable, "-c", "import time; time.sleep(300)"]
NADA = [sys.executable, "-c", "pass"]
HIJO = "import sys, time\nfor _ in range(600):\n    with open(sys.argv[1], 'a') as latido:\n        latido.write('x')\n    time.sleep(0.5)\n"
PADRE = "import subprocess, sys\nsubprocess.run([sys.executable, '-c', sys.argv[1], sys.argv[2]])\n"
LATIDO = "i=0\nwhile [ $i -lt 600 ]; do echo x >> '%s'; i=$((i+1)); /bin/sleep 1; done\nexit 1\n"


def m():
    return importlib.import_module("odd_ws.procesos")


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


def lo_que_tarda(funcion):
    inicio = time.monotonic()
    funcion()
    return time.monotonic() - inicio


def agota_el_plazo(argv, cwd, env, plazo):
    try:
        m().lanzar(argv, str(cwd), env, plazo)
    except subprocess.TimeoutExpired:
        return True
    return False


def sigue_vivo(latido):
    time.sleep(2.5)
    tamano = latido.stat().st_size
    time.sleep(2.5)
    return latido.stat().st_size != tamano


def _quitar(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


@contextlib.contextmanager
def temporal():
    base = Path(tempfile.mkdtemp(prefix="procesos-"))
    try:
        yield base
    finally:
        if sys.version_info >= (3, 12):
            shutil.rmtree(base, onexc=_quitar)
        else:
            shutil.rmtree(base, onerror=_quitar)


def sin_git():
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}


def git(cwd, *args, entrada=None):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-C", str(cwd), *args],
                       capture_output=True, env=sin_git(), timeout=60, input=None if entrada is None else entrada.encode("utf-8"))
    if r.returncode != 0:
        raise RuntimeError("git %s falló: %s" % (" ".join(args), r.stderr.decode("utf-8", errors="replace")))
    return r.stdout.decode("utf-8", errors="replace").strip()


def repo_con(base, archivos):
    repo = base / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    for nombre, texto in archivos.items():
        (repo / nombre).write_bytes(texto.encode("utf-8"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo


def repo_promisor(base, programa):
    repo = repo_con(base, {"p.txt": "presente\n"})
    for clave, valor in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                         ("remote.origin.url", "ext::%s %%S" % programa.as_posix()), ("remote.origin.promisor", "true"),
                         ("remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*"), ("protocol.ext.allow", "always")):
        git(repo, "config", clave, valor)
    return repo


def test_lanzar_da_el_codigo_la_salida_y_el_error():
    with temporal() as tmp:
        repo = str(repo_con(tmp, {"uno.txt": "1\n"}))
        codigo, salida, error = m().lanzar(["git", "rev-parse", "HEAD"], repo, sin_git(), PLAZO_HOLGADO)
        assert len(salida.strip()) == 40 and (codigo, error) == (0, b""), (codigo, salida, error)
        codigo, salida, error = m().lanzar(["git", "ls-tree", "-r", "no-existe"], repo, sin_git(), PLAZO_HOLGADO)
        assert codigo != 0 and salida == b"" and b"no-existe" in error, (codigo, salida, error)


def test_el_stdin_va_cerrado():
    with temporal() as tmp:
        repo = str(repo_con(tmp, {"uno.txt": "1\n"}))
        tope = tope_con_carga(5, lo_que_tarda(lambda: m().lanzar(["git", "--version"], repo, sin_git(), PLAZO_HOLGADO)))
        inicio = time.monotonic()
        try:
            resultado = m().lanzar(["git", "cat-file", "--batch-check"], repo, sin_git(), 2 * tope)
        except subprocess.TimeoutExpired:
            raise AssertionError("git leyó el stdin heredado hasta agotar el plazo")
        assert resultado == (0, b"", b""), resultado
        assert time.monotonic() - inicio < tope, (time.monotonic() - inicio, tope)


def test_un_plazo_invalido_vale_el_de_por_defecto():
    with temporal() as tmp:
        for plazo in (0, -5, float("nan"), float("inf"), True, "5", None):
            assert m().plazo_valido(plazo) == m().PLAZO_POR_DEFECTO, plazo
            assert m().lanzar(NADA, str(tmp), None, plazo) == (0, b"", b""), plazo
    assert (m().plazo_valido(2), m().plazo_valido(0.5)) == (2, 0.5)


def test_un_programa_que_pasa_del_plazo_se_corta_en_el_plazo():
    with temporal() as tmp:
        tope = tope_con_carga(8, lo_que_tarda(lambda: m().lanzar(NADA, str(tmp), None, PLAZO_HOLGADO)))
        inicio = time.monotonic()
        assert agota_el_plazo(DUERME, tmp, None, 1), "un programa que duerme 300 s no agotó un plazo de 1 s"
        assert time.monotonic() - inicio < 1 + tope, "tardó %.1f s con plazo 1 y un margen de %.1f s" % (time.monotonic() - inicio, tope)


def test_el_plazo_mata_al_programa_y_a_sus_hijos():
    with temporal() as tmp:
        latido = tmp / "latido"
        referencia = lo_que_tarda(lambda: m().lanzar(NADA, str(tmp), None, PLAZO_HOLGADO))
        plazo, margen = tope_con_carga(3, referencia), tope_con_carga(9, referencia)
        inicio = time.monotonic()
        assert agota_el_plazo([sys.executable, "-c", PADRE, HIJO, str(latido)], tmp, None, plazo), "el instrumento no demuestra nada: el programa terminó solo"
        assert time.monotonic() - inicio < plazo + margen, "el plazo de %.1f s tardó %.1f s" % (plazo, time.monotonic() - inicio)
        assert latido.exists() and latido.stat().st_size > 0, "el hijo no llegó a correr: el instrumento no demuestra nada"
        assert not sigue_vivo(latido), "el hijo sigue vivo escribiendo después del plazo"


def test_el_plazo_de_un_git_nativo_no_deja_vivo_al_programa_que_lanzo_su_remoto():
    with temporal() as tmp:
        latido, programa = tmp / "latido", tmp / "remoto"
        programa.write_text("#!/bin/sh\n" + LATIDO % latido.as_posix(), encoding="utf-8", newline="\n")
        programa.chmod(0o755)
        repo, env = repo_promisor(tmp, programa), sin_git()
        env.pop("GIT_NO_LAZY_FETCH", None)
        referencia = lo_que_tarda(lambda: m().lanzar(["git", "--version"], str(repo), env, PLAZO_HOLGADO))
        plazo, margen = tope_con_carga(3, referencia), tope_con_carga(8, referencia)
        inicio = time.monotonic()
        assert agota_el_plazo(["git", "rev-parse", "--verify", "--quiet", "2" * 40 + "^{commit}"], repo, env, plazo), \
            "el remoto que duerme no agotó el plazo: el instrumento no demuestra nada"
        assert time.monotonic() - inicio < plazo + margen, "el plazo de %.1f s tardó %.1f s" % (plazo, time.monotonic() - inicio)
        assert latido.exists() and latido.stat().st_size > 0, "el descendiente no llegó a correr: el instrumento no demuestra nada"
        assert not sigue_vivo(latido), "un descendiente sigue vivo escribiendo después del plazo"


def test_la_carpeta_de_filtros_es_el_usr_bin_de_git_aunque_el_path_no_lo_traiga():
    carpeta = m().carpeta_de_filtros()
    assert carpeta is not None and Path(carpeta).is_dir(), carpeta
    assert (Path(carpeta).parent.name, Path(carpeta).name) == ("usr", "bin"), carpeta
    for filtro in ("grep", "wc", "sort", "uniq", "head", "tail", "cut", "tr"):
        assert (Path(carpeta) / (filtro + (".exe" if os.name == "nt" else ""))).is_file(), filtro
    previo = os.environ["PATH"]
    os.environ["PATH"] = str(Path(shutil.which("git")).parent)
    try:
        assert m().carpeta_de_filtros() == carpeta
    finally:
        os.environ["PATH"] = previo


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
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
