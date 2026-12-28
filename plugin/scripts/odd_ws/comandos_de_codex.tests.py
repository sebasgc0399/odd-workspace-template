import importlib
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.dont_write_bytecode = True

POWERSHELL = ["C:\\WINDOWS\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", "-Command"]
BASH = ["/bin/bash", "-lc"]


def m():
    return importlib.import_module("odd_ws.comandos_de_codex")


class Carpeta:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="comandos-de-codex-"))
        return self.base

    def __exit__(self, *_):
        shutil.rmtree(self.base)


def alcances(script, shell=POWERSHELL, cwd="file:///C:/inst"):
    return m().alcances_de_codex({"command": shell + [script], "cwd": cwd})


def test_cada_etapa_dice_si_lee_busca_o_lista_y_sobre_que_ruta():
    script = "Get-Content -Raw a.md; rg -n total src | Select-Object -First 3"
    assert alcances(script) == (script, [("Get-Content", "lee", "a.md"), ("rg", "busca", "src")])
    assert alcances("Get-ChildItem -Recurse | Get-Content")[1] == [("Get-Content", "lee_todo", None)]
    assert alcances("cat -n a.md && find . -name '*.md'", BASH)[1] == [("cat", "lee", "a.md"), ("find", "lista", ".")]
    assert m().alcances_de_codex({"command": ["rg", "--files"]}) == ("rg --files", [("rg", "lista", None)])


def test_interpreta_cada_comando_que_lee_busca_o_lista_en_los_dos_dialectos():
    for shell, script, esperado in (
            (POWERSHELL, "type C:\\inst\\x.md", ("type", "lee", "C:\\inst\\x.md")), (POWERSHELL, "more x.md", ("more", "lee", "x.md")),
            (POWERSHELL, "Get-Content docs/*.md", ("Get-Content", "lee", "docs/*.md")),
            (POWERSHELL, "Get-Content -Raw a.md; Get-Location", ("Get-Content", "lee", "a.md")),
            (POWERSHELL, "Get-ChildItem -Recurse | Select-String -Pattern total", ("Select-String", "busca", None)),
            (POWERSHELL, "Select-String -Path docs\\*.md -Pattern x", ("Select-String", "busca", "docs\\*.md")),
            (POWERSHELL, 'git grep -n "total" -- docs', ("git grep", "busca", "docs")),
            (POWERSHELL, "Get-ChildItem -Force docs", ("Get-ChildItem", "lista", "docs")),
            (POWERSHELL, "dir C:\\inst", ("dir", "lista", "C:\\inst")),
            (BASH, "sed -n '1,20p' x.md", ("sed", "lee", "x.md")), (BASH, "head -n 5 x.md", ("head", "lee", "x.md")),
            (BASH, "tail -20 /c/inst/x.md", ("tail", "lee", "/c/inst/x.md")), (BASH, "less x.md", ("less", "lee", "x.md")),
            (BASH, "grep -rn total", ("grep", "busca", None)), (BASH, "ls -R /c/inst", ("ls", "lista", "/c/inst"))):
        assert alcances(script, shell) == (script, [esperado]), (script, alcances(script, shell))


def test_lo_que_no_sabe_interpretar_devuelve_none():
    for script in ("$f = 'a.md'; Get-Content $f", "cd docs; Get-Content a.md", "python -c open('a.md')", "git log -p",
                   "git diff", "Get-Content a.md > b.md", "git show HEAD", "Get-ChildItem | ForEach-Object { $_ }",
                   "rg --pre cat total .", "git grep total HEAD", "find . -name x"):
        assert alcances(script) is None, script
    for script in ("cd docs && cat a.md", "python3 -c 'print(1)'", "find . -delete"):
        assert alcances(script, BASH) is None, script
    assert m().alcances_de_codex({"command": "cat a.md"}) is None
    assert m().alcances_de_codex(None) is None


def test_sort_exe_es_el_programa_que_lee_y_sort_es_sort_object():
    assert alcances("sort.exe a.md")[1] == [("sort.exe", "lee", "a.md")]
    assert alcances("Get-Content a.md | sort")[1] == [("Get-Content", "lee", "a.md")]
    assert alcances("sort -k 2 a.md", BASH)[1] == [("sort", "lee", "a.md")]


def test_git_show_y_git_cat_file_leen_desde_la_raiz_del_repo_del_cwd():
    with Carpeta() as base:
        (base / "repo" / ".git").mkdir(parents=True)
        (base / "repo" / "sub").mkdir()
        sub, raiz = (base / "repo" / "sub").as_uri(), (base / "repo").as_posix()
        assert alcances("git show HEAD:t/a.md :0:t/b.md HEAD:./c.md", cwd=sub)[1] == [
            ("git show", "lee", raiz + "/t/a.md"), ("git show", "lee", raiz + "/t/b.md"), ("git show", "lee", "./c.md")]
        assert alcances("git cat-file -p main:t/a.md", cwd=sub)[1] == [("git cat-file", "lee", raiz + "/t/a.md")]
        assert alcances("git show :/arreglo", cwd=sub) is None
        assert alcances("git show HEAD:t/a.md", cwd=base.as_uri()) is None


def test_la_carpeta_y_las_rutas_pierden_los_prefijos_de_ruta_larga_y_de_proveedor():
    assert m().carpeta_de_codex("file:///C:/inst%20x/a") == "C:/inst x/a"
    assert m().carpeta_de_codex("\\\\?\\C:\\inst") == "C:\\inst"
    assert m().carpeta_de_codex(None) is None and m().carpeta_de_codex("") is None
    assert m().sin_prefijos("//?/UNC/srv/share/a.md") == "\\\\srv/share/a.md"
    assert m().sin_prefijos("Microsoft.PowerShell.Core\\FileSystem::\\\\?\\C:\\a.md") == "C:\\a.md"
    assert m().sin_prefijos("filesystem::C:\\a.md") == "C:\\a.md"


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
