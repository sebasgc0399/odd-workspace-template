import sys

sys.dont_write_bytecode = True

import importlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from odd_ws import casa_de_pruebas

SOBRANTES = []
CLAVE = "-----BEGIN PRIVATE" + " KEY-----\n" + "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n" * 4 + "-----END PRIVATE" + " KEY-----\n"
CAIDA = 1_700_000_000


def m():
    return importlib.import_module("odd_ws.sin_python")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


class Mundo:
    def __enter__(self):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="sin-python-test-")))
        self.casa, self.inst, self.app = self.base / "casa", self.base / "inst", self.base / "app"
        for carpeta in (self.casa / ".odd-ws", self.inst, self.app):
            carpeta.mkdir(parents=True)
        (self.base / "gitconfig").write_text("[user]\n\tname = prueba\n\temail = prueba@example.com\n[core]\n\tautocrlf = false\n", encoding="utf-8")
        (self.base / "sistema").write_text("", encoding="utf-8")
        self.previo = {clave: os.environ.get(clave) for clave in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
        os.environ.update(GIT_CONFIG_GLOBAL=str(self.base / "gitconfig"), GIT_CONFIG_SYSTEM=str(self.base / "sistema"))
        self.entorno = {"HOME": str(self.casa), "USERPROFILE": str(self.casa)}
        self.config = {"raiz": str(self.inst), "repos": {"app": {"path": str(self.app), "worktrees": []}}}
        self.git("init", "-q", "-b", "main")
        self.commit("base", {"a.txt": "uno\n"}, CAIDA - 5000)
        return self

    def __exit__(self, *_):
        for clave, valor in self.previo.items():
            os.environ.pop(clave) if valor is None else os.environ.__setitem__(clave, valor)
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_quitar)
        else:
            shutil.rmtree(self.base, onerror=_quitar)
        if self.base.exists():
            SOBRANTES.append(str(self.base))

    def git(self, *args, cuando=None, en=None):
        fecha = {} if cuando is None else {"GIT_AUTHOR_DATE": "%d +0000" % cuando, "GIT_COMMITTER_DATE": "%d +0000" % cuando}
        r = subprocess.run(["git", *args], cwd=en or self.app, capture_output=True, env={**os.environ, **fecha})
        assert r.returncode == 0, (args, r.stderr.decode("utf-8", "replace"))
        return r.stdout.decode("utf-8").strip()

    def commit(self, titulo, archivos, cuando, en=None):
        for ruta, texto in archivos.items():
            destino = (en or self.app) / ruta
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8", newline="\n")
        self.git("add", "-A", "-f", en=en)
        self.git("commit", "-q", "--allow-empty", "-m", titulo, cuando=cuando, en=en)
        return self.git("rev-parse", "--short", "HEAD", en=en)

    def marca(self, *horas, carpeta=None):
        with open(self.casa / ".odd-ws" / "sin-python", "a", encoding="utf-8", newline="\n") as archivo:
            for hora in horas:
                archivo.write("%d\t%s\n" % (hora, self.inst if carpeta is None else carpeta))

    def cambia(self, ruta, cuando, en=None):
        destino = (en or self.app) / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("cambio de %d\n" % cuando, encoding="utf-8")
        os.utime(destino, (cuando, cuando))

    def aviso(self, marcar=True):
        return m().aviso(self.config, self.entorno, time.monotonic() + 60, marcar)

    def por_subir(self, remoto="", arbol=None):
        return m().por_subir(str(arbol or self.app), remoto, m().desde(self.config, self.entorno), time.monotonic() + 60)


def test_sin_marca_no_hay_aviso_ni_desde_cuando_buscar():
    with Mundo() as w:
        w.commit("clave", {"config.txt": CLAVE}, CAIDA + 60)
        assert m().desde(w.config, w.entorno) is None and w.aviso() is None
        assert not (w.inst / ".claude").exists()


def test_al_volver_dice_una_vez_que_commits_y_que_archivos_quedaron_sin_revisar():
    with Mundo() as w:
        w.marca(CAIDA, CAIDA + 300)
        w.commit("antes", {"b.txt": "b\n"}, CAIDA - 60)
        dentro = w.commit("arregla el menú", {"c.txt": "c\n"}, CAIDA + 60)
        despues = w.commit("con odd-ws de vuelta", {"d.txt": "d\n"}, CAIDA + 5000)
        w.cambia("web/ñandú.txt", CAIDA + 200)
        w.cambia("a.txt", CAIDA + 9000)
        texto = w.aviso()
        assert "%s «arregla el menú»" % dentro in texto and "web/ñandú.txt" in texto, texto
        for ajeno in ("antes", despues, "a.txt", "lleva una clave"):
            assert ajeno not in texto, (ajeno, texto)
        assert time.strftime("%d/%m a las %H:%M", time.localtime(CAIDA)) in texto, texto
        assert w.aviso() is None, "una sola vez"
        w.marca(CAIDA + 20000)
        otro = w.commit("la segunda caída", {"e.txt": "e\n"}, CAIDA + 20010)
        texto = w.aviso()
        assert otro in texto and dentro not in texto, texto


def test_si_en_ese_rato_no_cambio_nada_no_avisa():
    with Mundo() as w:
        w.marca(CAIDA)
        assert w.aviso() is None and w.aviso() is None


def test_una_marca_de_otro_proyecto_no_cuenta_y_una_de_un_repo_o_sin_carpeta_si():
    with Mundo() as w:
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        w.marca(CAIDA, carpeta=w.base / "otro")
        w.marca(CAIDA, carpeta=str(w.app) + "-otro")
        assert m().desde(w.config, w.entorno) is None and w.aviso() is None
        for carpeta in (w.app, w.app / "web", w.app / ".git" / "worktrees" / "ya-quitado", w.inst / "tickets", ""):
            w.marca(CAIDA, carpeta=carpeta)
            assert dentro in (w.aviso() or ""), carpeta
        assert m().desde(w.config, w.entorno) == CAIDA


def test_la_marca_de_una_sesion_abierta_por_la_ruta_larga_de_windows_tambien_cuenta():
    if os.name != "nt":
        return
    for forma in casa_de_pruebas.FORMAS_LARGAS:
        with Mundo() as w:
            dentro = w.commit("en la caída", {"config.txt": CLAVE}, CAIDA + 60)
            w.marca(CAIDA, carpeta=forma % (str(w.app) + "-otro"))
            assert m().desde(w.config, w.entorno) is None and w.aviso() is None, forma
            for carpeta in (w.inst, w.app / "web"):
                w.marca(CAIDA, carpeta=forma % carpeta)
                assert dentro in (w.aviso() or ""), (forma, carpeta)
            assert w.por_subir() == (["config.txt"], None), forma


def test_una_marca_danada_se_salta():
    with Mundo() as w:
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        (w.casa / ".odd-ws" / "sin-python").write_bytes(b"\xff\xfe basura\n\tsin hora\n\n%d\t%s\n" % (CAIDA, str(w.inst).encode("utf-8")))
        assert dentro in w.aviso()


def test_el_aviso_dice_que_commit_lleva_una_clave_aunque_ya_este_subido():
    with Mundo() as w:
        w.git("init", "-q", "--bare", str(w.base / "remoto.git"))
        w.git("remote", "add", "origin", str(w.base / "remoto.git"))
        w.marca(CAIDA)
        w.commit("config", {"config.txt": CLAVE, ".env": "TOKEN=abc\n"}, CAIDA + 60)
        w.git("push", "-q", "origin", "main")
        texto = w.aviso()
        assert "config.txt" in texto and ".env" in texto and "cambia" in texto, texto


def test_un_repo_que_no_se_puede_leer_se_dice_y_los_demas_salen():
    with Mundo() as w:
        w.config["repos"]["lib"] = {"path": str(w.base / "lib"), "worktrees": []}
        w.marca(CAIDA)
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        texto = w.aviso()
        assert dentro in texto and "No pude leer «lib»" in texto and "«inst»" not in texto, texto


def test_un_repo_dentro_de_otro_dice_sus_archivos():
    with Mundo() as w:
        dentro = w.app / "paquetes" / "web"
        dentro.mkdir(parents=True)
        w.config["repos"] = {"web": {"path": str(dentro), "worktrees": []}}
        w.marca(CAIDA)
        w.cambia("x.txt", CAIDA + 60, en=dentro)
        w.cambia("fuera.txt", CAIDA + 60)
        texto = w.aviso()
        assert "x.txt" in texto and "fuera.txt" not in texto, texto


def test_un_worktree_no_repite_los_commits():
    with Mundo() as w:
        otro = w.base / "app-2"
        w.git("worktree", "add", "-q", "-b", "rama", str(otro))
        w.config["repos"]["app"]["worktrees"] = [str(otro)]
        w.marca(CAIDA)
        dentro = w.commit("en la rama", {"c.txt": "c\n"}, CAIDA + 60, en=otro)
        texto = w.aviso()
        assert texto.count(dentro) == 1, texto


def test_nombra_hasta_veinte_y_dice_cuantos_faltan():
    with Mundo() as w:
        w.marca(CAIDA)
        for n in range(23):
            w.commit("cambio %d" % n, {}, CAIDA + n)
        texto = w.aviso()
        assert texto.count("«cambio ") == 20 and "y 3 más" in texto, texto


def test_una_sesion_sin_nadie_delante_no_gasta_el_aviso():
    with Mundo() as w:
        w.marca(CAIDA)
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        assert dentro in w.aviso(False) and dentro in w.aviso(False)
        assert dentro in w.aviso() and w.aviso() is None


def test_si_alguien_borro_la_marca_la_siguiente_caida_tambien_se_dice():
    for cuantas in (1, 3, 5):
        with Mundo() as w:
            w.marca(*[CAIDA] * 3)
            w.commit("la primera", {"c.txt": "c\n"}, CAIDA + 60)
            assert w.aviso()
            (w.casa / ".odd-ws" / "sin-python").unlink()
            w.marca(*[CAIDA + 20000 + n for n in range(cuantas)])
            otro = w.commit("la segunda", {"d.txt": "d\n"}, CAIDA + 20001)
            assert otro in (w.aviso() or "") and w.aviso() is None, cuantas


def test_con_el_guard_apagado_no_promete_buscar_antes_de_cada_push():
    with Mundo() as w:
        w.marca(CAIDA)
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        assert "Antes de cada push" in w.aviso(False)
        (w.inst / "workspace.config.json").write_text('{"schema_version": 1, "disabled_hooks": ["guard_comandos"]}', encoding="utf-8")
        texto = w.aviso()
        assert dentro in texto and "Antes de cada push" not in texto and "/odd-ws:doctor" in texto, texto


def test_un_repo_sin_commits_no_es_uno_que_no_se_pudo_leer():
    with Mundo() as w:
        nuevo = w.base / "nuevo"
        w.git("init", "-q", "-b", "main", str(nuevo))
        w.config["repos"] = {"nuevo": {"path": str(nuevo), "worktrees": []}}
        w.marca(CAIDA)
        assert w.aviso() is None and w.por_subir(arbol=nuevo) == ([], None)
        (nuevo / ".git" / "HEAD").write_text("roto", encoding="utf-8")
        w.marca(CAIDA)
        assert "No pude leer «nuevo»" in w.aviso() and w.por_subir(arbol=nuevo)[1]


def test_una_rama_danada_no_pasa_por_un_repo_sin_commits():
    with Mundo() as w:
        dentro = w.commit("en la caída", {"config.txt": CLAVE}, CAIDA + 60)
        rama = w.app / ".git" / "refs" / "heads" / "main"
        sana = rama.read_bytes()
        for danada in (b"", b"0" * 40 + b"\n"):
            w.marca(CAIDA)
            rama.write_bytes(danada)
            assert "No pude leer «app»" in (w.aviso() or "") and w.por_subir()[1] and w.por_subir("origin")[1], danada
        rama.write_bytes(sana)
        w.marca(CAIDA)
        assert dentro in w.aviso() and w.por_subir() == (["config.txt"], None)


def test_una_instancia_con_su_git_roto_se_dice_y_una_sin_git_no():
    with Mundo() as w:
        w.marca(CAIDA)
        assert w.aviso() is None, "sin git no hay nada que leer"
        w.git("init", "-q", en=w.inst)
        (w.inst / ".git" / "HEAD").write_text("roto", encoding="utf-8")
        w.marca(CAIDA)
        assert "No pude leer «inst»" in (w.aviso() or "")


def test_si_no_puede_guardar_que_ya_lo_dijo_lo_dice_igual_y_lo_repite():
    with Mundo() as w:
        w.marca(CAIDA)
        dentro = w.commit("en la caída", {"c.txt": "c\n"}, CAIDA + 60)
        (w.inst / ".claude").write_text("un archivo donde va la carpeta", encoding="utf-8")
        assert dentro in w.aviso() and dentro in w.aviso()


def test_lo_que_falta_por_subir_trae_la_clave_aunque_se_haya_borrado_o_renombrado():
    with Mundo() as w:
        w.commit("vieja", {"vieja.txt": CLAVE}, CAIDA - 60)
        w.marca(CAIDA)
        assert w.por_subir() == ([], None), "lo de antes de la caída ya se revisó"
        w.commit("clave", {"config.txt": CLAVE, "a.txt": "dos\n", ".env.example": "A=\n"}, CAIDA + 60)
        assert w.por_subir() == (["config.txt"], None)
        (w.app / "config.txt").unlink()
        w.commit("la saca", {".env": "TOKEN=abc\n"}, CAIDA + 70)
        w.git("mv", "-f", ".env", "notas.txt")
        w.commit("la renombra", {}, CAIDA + 80)
        assert sorted(w.por_subir()[0]) == [".env", "config.txt"]


def test_la_configuracion_de_git_de_la_persona_no_esconde_ningun_archivo():
    with Mundo() as w:
        w.git("config", "--global", "diff.relative", "true")
        w.git("config", "--global", "log.showRoot", "false")
        w.git("switch", "-q", "--orphan", "otra")
        w.marca(CAIDA)
        w.commit("raíz", {"config.txt": CLAVE, "web/a.txt": "a\n"}, CAIDA + 60)
        assert w.por_subir(arbol=w.app / "web") == (["config.txt"], None)
        w.git("config", "--global", "log.showSignature", "true")
        firma = "gpgsig -----BEGIN PGP SIGNATURE-----\n \n abc\n -----END PGP SIGNATURE-----\n\n"
        (w.base / "firmado").write_text(w.git("cat-file", "commit", "HEAD").replace("\n\n", "\n" + firma, 1) + "\n", encoding="utf-8", newline="\n")
        w.git("reset", "-q", "--soft", w.git("hash-object", "-t", "commit", "-w", str(w.base / "firmado")))
        assert "gpgsig" in w.git("cat-file", "commit", "HEAD"), "control"
        texto = w.aviso()
        assert "«raíz»" in texto and "config.txt" in texto and "No pude leer" not in texto, texto


def test_un_commit_que_solo_esta_en_una_etiqueta_tambien_se_busca():
    with Mundo() as w:
        w.marca(CAIDA)
        w.commit("clave", {"config.txt": CLAVE}, CAIDA + 60)
        w.git("tag", "v1")
        w.git("reset", "-q", "--hard", "HEAD~1")
        assert w.por_subir() == (["config.txt"], None)


def test_lo_que_entra_al_resolver_un_merge_tambien_se_busca():
    with Mundo() as w:
        w.marca(CAIDA)
        w.git("switch", "-q", "-c", "rama")
        w.commit("en la rama", {"r.txt": "r\n"}, CAIDA + 10)
        w.git("switch", "-q", "main")
        w.commit("en main", {"p.txt": "p\n"}, CAIDA + 20)
        w.git("merge", "-q", "--no-commit", "rama")
        w.commit("merge", {"config.txt": CLAVE}, CAIDA + 30)
        assert w.por_subir() == (["config.txt"], None)


def test_un_commit_rehecho_despues_de_la_caida_tambien_se_busca():
    with Mundo() as w:
        w.marca(CAIDA)
        w.commit("clave", {"config.txt": CLAVE}, CAIDA + 60)
        w.git("commit", "-q", "--amend", "-m", "otro título", cuando=CAIDA + 90000)
        assert w.por_subir() == (["config.txt"], None)


def test_lo_que_el_destino_ya_tiene_no_se_busca_y_lo_que_tiene_otro_remoto_si():
    with Mundo() as w:
        for nombre in ("origin", "publico"):
            w.git("init", "-q", "--bare", str(w.base / (nombre + ".git")))
        w.git("remote", "add", "origin", str(w.base / "origin.git"))
        w.marca(CAIDA)
        w.commit("clave", {"config.txt": CLAVE}, CAIDA + 60)
        assert w.por_subir() == w.por_subir("origin") == (["config.txt"], None)
        w.git("push", "-q", "origin", "main")
        assert w.por_subir() == w.por_subir("origin") == ([], None)
        w.git("remote", "add", "publico", str(w.base / "publico.git"))
        assert w.por_subir("origin") == ([], None)
        for remoto in ("publico", str(w.base / "publico.git")):
            assert w.por_subir(remoto) == (["config.txt"], None), remoto
        assert w.por_subir() == ([], None), "un push a secas va a origin, que ya lo tiene"
        w.git("branch", "otra")
        w.git("config", "branch.otra.remote", "publico")
        w.git("config", "branch.main.remote", "origin")
        assert w.por_subir() == ([], None), "cuenta el de la rama en la que está, no el de otra"
        assert w.por_subir("publico") == (["config.txt"], None), "el que se escribe en el push gana al de la rama"
        w.git("config", "remote.pushDefault", "publico")
        assert w.por_subir() == (["config.txt"], None), "ahora un push a secas va al otro"
        w.git("switch", "-q", "--detach")
        assert w.por_subir() == (["config.txt"], None), "también sin estar en una rama"


def test_si_hay_un_solo_remoto_un_push_a_secas_va_a_ese_se_llame_como_se_llame():
    with Mundo() as w:
        w.git("init", "-q", "--bare", str(w.base / "casa.git"))
        w.git("remote", "add", "casa", str(w.base / "casa.git"))
        w.marca(CAIDA)
        w.commit("clave", {"config.txt": CLAVE}, CAIDA + 60)
        assert w.por_subir() == (["config.txt"], None)
        w.git("push", "-q", "casa", "main")
        assert w.por_subir() == ([], None)


def test_si_no_puede_buscar_lo_dice_con_lo_que_alcanzo_a_ver():
    with Mundo() as w:
        w.marca(CAIDA)
        w.commit("clave", {"config.txt": CLAVE, ".env": "TOKEN=abc\n"}, CAIDA + 60)
        hallados, falta = m().por_subir(str(w.base / "no-existe"), "", CAIDA, time.monotonic() + 60)
        assert hallados == [] and falta
        hallados, falta = m().por_subir(str(w.app), "", CAIDA, time.monotonic() - 1)
        assert falta, "sin tiempo"
        blob = w.git("rev-parse", "HEAD:config.txt")
        suelto = w.app / ".git" / "objects" / blob[:2] / blob[2:]
        os.chmod(suelto, stat.S_IWRITE)
        suelto.unlink()
        hallados, falta = w.por_subir()
        assert hallados == [".env"] and falta, (hallados, falta)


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
