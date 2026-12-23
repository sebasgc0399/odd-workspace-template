import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SCRIPT = AQUI / "filtro_de_ideas.py"
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / "plugin" / "scripts"))
from odd_ws.comun import entorno_git


def filtro():
    import filtro_de_ideas
    return filtro_de_ideas


def roadmap_de(*filas):
    cabeza = "# Roadmap\n\n## Ideas\n\n| # | Fecha | Fuente | La idea | Qué se recicla | Estado |\n|---|---|---|---|---|---|\n"
    return cabeza + "".join("| %s |\n" % " | ".join(fila) for fila in filas) + "\n## Seguimientos\n\n| I9 | x |\n"


SIN_MOTIVO = roadmap_de(("I1", "2026-12-09", "x", "**Red.** Que pase algo.", "nada", "nueva"))
CON_MOTIVO = roadmap_de(("I1", "2026-12-09", "x", "**Red.** Que pase algo.", "nada", "nueva; vivida: el autor"))


def _forzar_borrado(funcion, ruta, _error):
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


class Carpeta:
    def __enter__(self):
        self.ruta = Path(tempfile.mkdtemp(prefix="filtro-de-ideas-"))
        return self.ruta

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.ruta, onexc=_forzar_borrado)
        else:
            shutil.rmtree(self.ruta, onerror=_forzar_borrado)


def correr(argv, cwd):
    r = subprocess.run([sys.executable, str(SCRIPT), *argv], cwd=str(cwd), capture_output=True, env=entorno_git())
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, env=entorno_git())


def test_una_idea_abierta_dice_en_su_estado_si_es_pedida_vivida_o_irreversible():
    estados = (("I1", "nueva"), ("I2", "en la cola (R50)"), ("I3", "nueva; queda abierta: es un estudio"), ("I4", "nueva, prioridad baja; vivida: el autor"),
               ("I5", "nueva; pedida por un usuario"), ("I6", "en la cola (R50); irreversible: borra trabajo"), ("I7", "hecha (`0.43.0`)"),
               ("I8", "descartada: no hace falta"), ("I9", "cerrada sin hacer: nadie la vivió"), ("I10", "espera a que alguien la pida"), ("I11", "decidida el 2026-11-29"))
    texto = roadmap_de(*((numero, "2026-12-09", "x", "**Algo.** Pedida y vivida en el texto no alcanza.", "irreversible", estado) for numero, estado in estados))
    assert filtro().sin_motivo(texto) == (["I1", "I2", "I3"], 6)


def test_una_fila_de_ideas_con_otra_cantidad_de_columnas_falla_en_vez_de_saltarse():
    texto = roadmap_de(("I1", "2026-12-09", "x", "**Guards, red.** Que pase `a|b`.", "nada", "nueva"))
    try:
        filtro().sin_motivo(texto)
    except filtro().RoadmapRoto as error:
        assert "I1" in str(error) and "6 columnas" in str(error), str(error)
    else:
        raise AssertionError("una fila partida por un | sin escapar tenía que fallar")


def test_el_script_frena_con_las_ideas_sin_motivo_y_deja_pasar_las_que_lo_dicen():
    with Carpeta() as carpeta:
        (carpeta / "mal.md").write_text(SIN_MOTIVO, encoding="utf-8")
        (carpeta / "bien.md").write_text(CON_MOTIVO, encoding="utf-8")
        codigo, salida, error = correr(["--archivo", "mal.md"], carpeta)
        assert (codigo, salida) == (1, ""), (codigo, salida, error)
        assert "pedida (por quién), vivida (dónde) o irreversible" in error and error.rstrip().endswith(": I1"), error
        codigo, salida, error = correr(["--archivo", "bien.md"], carpeta)
        assert (codigo, error) == (0, ""), (codigo, salida, error)
        assert "1 idea(s) abiertas" in salida, salida


def test_sin_archivo_lee_el_roadmap_stageado_y_no_el_del_disco():
    with Carpeta() as carpeta:
        git(carpeta, "init", "-q")
        roadmap = carpeta / "odd" / "roadmap.md"
        roadmap.parent.mkdir()
        roadmap.write_text(SIN_MOTIVO, encoding="utf-8", newline="\r\n")
        git(carpeta, "-c", "core.autocrlf=false", "add", "odd/roadmap.md")
        roadmap.write_text(CON_MOTIVO, encoding="utf-8")
        codigo, salida, error = correr([], carpeta)
        assert codigo == 1 and error.rstrip().endswith(": I1"), (codigo, salida, error)
        git(carpeta, "add", "odd/roadmap.md")
        roadmap.write_text(SIN_MOTIVO, encoding="utf-8")
        codigo, salida, error = correr([], carpeta)
        assert (codigo, error) == (0, ""), (codigo, salida, error)


def test_un_roadmap_que_no_se_puede_leer_frena_con_el_motivo():
    with Carpeta() as carpeta:
        (carpeta / "sin-ideas.md").write_text("# Roadmap\n\n## Seguimientos\n", encoding="utf-8")
        codigo, salida, error = correr(["--archivo", "sin-ideas.md"], carpeta)
        assert codigo == 1 and "«## Ideas»" in error, (codigo, salida, error)
        git(carpeta, "init", "-q")
        codigo, salida, error = correr([], carpeta)
        assert codigo == 1 and "no pude leer el roadmap: git show :odd/roadmap.md" in error, (codigo, salida, error)
        codigo, salida, error = correr(["--otra"], carpeta)
        assert codigo == 2 and error.startswith("uso: "), (codigo, salida, error)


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
