import sys

sys.dont_write_bytecode = True

import argparse
import codecs
import os
import re
import shlex
import subprocess
import tempfile
from collections import namedtuple
from fnmatch import fnmatchcase

from odd_ws import capas, secretos

SE_SALE_DE_LA_CARPETA = re.compile(r"[\\:]|(^|/)\.\.(/|$)|^/")
REGLAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reglas.py")
REVISION = "revision"
SIN_TOCAR_EL_INDICE = ("--no-optional-locks", "-c", "diff.autoRefreshIndex=false")
LO_STAGEADO = ("diff", "--cached", "--raw", "-z", "--no-renames", "--no-abbrev", "--no-color", "--diff-filter=ACMRT")
SUBMODULO = "160000"
NOMBRES_SECRETOS = (".env", ".env.*", "*.pem", "*.key", "id_rsa", "id_ed25519", "credentials*.json")
DE_EJEMPLO = frozenset({"example", "sample", "template"})
CON_BOM = ((codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be"))
TOPE_DE_TEXTO = 5 * 1024 * 1024
MUESTRA_BINARIA = 8000
TRAMO = 1024 * 1024
SOLAPE = 256 * 1024
DE_LAS_REGLAS = ("--", capas.REGLAS, capas.REGISTRO, ".claude/skills", capas.AGENTES, "workspace.config.json")
COMO_RECUPERARLA = ("Casi siempre es un choque de git resuelto con un solo lado. %s trae su fila: devuélvela con su código y su evidencia, y con el id "
                    "siguiente si otra ya tiene el suyo. Una regla que ya no va no se borra, se retira: `graduar.py --retira`, o `descarte` en su fila. Para "
                    "quitar una capa entera, retira antes sus reglas, en otro commit. Si deshacías tu último commit, usa `git reset --soft HEAD~1`; si solo cambiaste sus palabras, commitea aparte `evidencia.md`.")
APAGA = "pre-commit: el commit entra, pero con él %s deja de frenar y solo avisa, para todo el equipo: %s."
APAGA_VARIAS = "pre-commit: el commit entra, pero con él estas reglas dejan de frenar y solo avisan, para todo el equipo:"
ERROR_INTERNO = ("pre-commit: commit frenado. Lo que falló es odd-ws (%s), no lo que ibas a commitear.\nCorre /odd-ws:doctor y repite el commit. Si "
                 "vuelve a fallar, actualiza odd-ws; si sigue, repórtalo con ese error.")
MARCAS_DE_CLAVE = tuple(("PRIVATE KEY".encode(codificacion), codificacion) for codificacion in ("utf-8", "utf-16-le", "utf-16-be"))

Stageado = namedtuple("Stageado", "ruta modo blob")
Hallazgo = namedtuple("Hallazgo", "clave rutas")


class GitNoRespondio(Exception):
    pass


def git(raiz, *args, entrada=None, entorno=None):
    try:
        r = subprocess.run(["git", *SIN_TOCAR_EL_INDICE, *args], cwd=raiz, input=entrada, capture_output=True, env=entorno)
    except OSError as error:
        raise GitNoRespondio("git no arrancó: %s" % (error.strerror or error)) from None
    if r.returncode != 0:
        lineas = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitNoRespondio("git %s: %s" % (args[0], lineas[0] if lineas else "salió con %d" % r.returncode))
    return r.stdout


def stageados(raiz):
    partes = git(raiz, *LO_STAGEADO).split(b"\0")
    archivos = []
    for meta, ruta in zip(partes[0::2], partes[1::2]):
        campos = meta.decode("ascii").split()
        archivos.append(Stageado(ruta.decode("utf-8", "replace"), campos[1], campos[3]))
    return archivos


def tamanos(raiz, blobs, entorno=None):
    lineas = git(raiz, "cat-file", "--batch-check", entrada="".join(blob + "\n" for blob in blobs).encode("ascii"), entorno=entorno)
    lineas = lineas.decode("ascii", "replace").splitlines()
    medidos = {}
    for indice, blob in enumerate(blobs):
        cabecera = lineas[indice].split() if indice < len(lineas) else []
        if len(cabecera) != 3 or cabecera[0] != blob or not cabecera[2].isdigit():
            raise GitNoRespondio("git cat-file no devolvió %s: %s" % (blob, " ".join(cabecera)))
        medidos[blob] = int(cabecera[2])
    return medidos


class Lector:
    def __init__(self, raiz, entorno=None):
        self.errores = tempfile.TemporaryFile()
        try:
            self.proceso = subprocess.Popen(["git", *SIN_TOCAR_EL_INDICE, "cat-file", "--batch"], cwd=raiz, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=self.errores, env=entorno)
        except OSError as error:
            self.errores.close()
            raise GitNoRespondio("git no arrancó: %s" % (error.strerror or error)) from None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for flujo in (self.proceso.stdin, self.proceso.stdout):
            try:
                flujo.close()
            except OSError:
                pass
        if self.proceso.poll() is None:
            self.proceso.kill()
        self.proceso.wait()
        self.errores.close()

    def _falla(self, blob):
        self.errores.seek(0)
        lineas = self.errores.read().decode("utf-8", "replace").strip().splitlines()
        return GitNoRespondio("git cat-file no devolvió %s: %s" % (blob, lineas[0] if lineas else "la salida se cortó"))

    def pedir(self, blob, tamano):
        try:
            self.proceso.stdin.write((blob + "\n").encode("ascii"))
            self.proceso.stdin.flush()
        except OSError:
            raise self._falla(blob) from None
        cabecera = self.proceso.stdout.readline().decode("ascii", "replace").split()
        if not cabecera:
            raise self._falla(blob)
        if len(cabecera) != 3 or cabecera[0] != blob or cabecera[2] != str(tamano):
            raise GitNoRespondio("git cat-file no devolvió %s: %s" % (blob, " ".join(cabecera)))

    def leer(self, blob, cuantos):
        datos = self.proceso.stdout.read(cuantos)
        if len(datos) != cuantos:
            raise self._falla(blob)
        return datos

    def descartar(self, blob, cuantos):
        while cuantos:
            cuantos -= len(self.leer(blob, min(TRAMO, cuantos)))

    def terminar(self, blob):
        if self.proceso.stdout.read(1) != b"\n":
            raise self._falla(blob)


def es_binario(inicio):
    muestra = inicio[:MUESTRA_BINARIA]
    return b"\0" in muestra and not muestra.startswith(tuple(bom for bom, _ in CON_BOM))


def _alineaciones(ventana, marca, codificacion):
    paso = 1 if codificacion == "utf-8" else 2
    vistas, indice = set(), ventana.find(marca)
    while indice != -1 and len(vistas) < paso:
        vistas.add(indice % paso)
        indice = ventana.find(marca, indice + 1)
    return sorted(vistas)


def tiene_clave(ventana):
    return any(secretos.claves_privadas(ventana[desde:].decode(codificacion, "replace"))
               for marca, codificacion in MARCAS_DE_CLAVE for desde in _alineaciones(ventana, marca, codificacion))


def clave_por_tramos(lector, blob, tramo, queda):
    cola = b""
    while True:
        ventana = cola + tramo
        if tiene_clave(ventana):
            lector.descartar(blob, queda)
            return True
        if not queda:
            return False
        cola = ventana[-SOLAPE:]
        tramo = lector.leer(blob, min(TRAMO, queda))
        queda -= len(tramo)


def rutas_de(contenido):
    primeras = {}
    for linea, fragmento in secretos.rutas_personales(contenido):
        primeras.setdefault(fragmento, linea)
    return [(linea, fragmento) for fragmento, linea in primeras.items()]


def revisar_blob(lector, blob, tamano):
    lector.pedir(blob, tamano)
    inicio = lector.leer(blob, min(tamano, TRAMO))
    queda = tamano - len(inicio)
    if tamano <= TOPE_DE_TEXTO and not es_binario(inicio):
        contenido = texto(inicio + lector.leer(blob, queda))
        hallazgo = Hallazgo(bool(secretos.claves_privadas(contenido)) or secretos.cuenta_de_servicio(contenido),
                            rutas_de(contenido))
    else:
        hallazgo = Hallazgo(clave_por_tramos(lector, blob, inicio, queda), None)
    lector.terminar(blob)
    return hallazgo


def hallazgos(raiz, blobs):
    if not blobs:
        return {}
    medidos = tamanos(raiz, blobs)
    with Lector(raiz) as lector:
        return {blob: revisar_blob(lector, blob, medidos[blob]) for blob in blobs}


def es_secreto(ruta):
    nombre = ruta.rsplit("/", 1)[-1].lower()
    if DE_EJEMPLO.intersection(nombre.split(".")[1:]):
        return False
    return any(fnmatchcase(nombre, patron) for patron in NOMBRES_SECRETOS)


def texto(datos):
    for bom, codificacion in CON_BOM:
        if datos.startswith(bom):
            return datos[len(bom):].decode(codificacion, "replace")
    return datos.decode("utf-8", "replace")


def en_rondas(ruta):
    partes = ruta.split("/")
    if partes[0] != capas.TICKETS:
        return []
    return [(partes[i + 1], "/".join(partes[i + 2:])) for i in range(2, len(partes) - 2) if partes[i] == REVISION]


def de_medicion(rutas):
    candidatas = [(ruta, en_rondas(ruta)) for ruta in rutas]
    candidatas = [(ruta, rondas) for ruta, rondas in candidatas if rondas]
    if not candidatas:
        return []
    import podar_revision
    return [ruta for ruta, rondas in candidatas if any(podar_revision.se_poda(*ronda) for ronda in rondas)]


def revisar(raiz):
    archivos = stageados(raiz)
    medicion = de_medicion([archivo.ruta for archivo in archivos])
    sin_leer = set(medicion)
    nombres = [archivo.ruta for archivo in archivos if es_secreto(archivo.ruta)]
    a_leer = [archivo for archivo in archivos
              if archivo.modo != SUBMODULO and not es_secreto(archivo.ruta) and archivo.ruta not in sin_leer]
    por_blob = hallazgos(raiz, list(dict.fromkeys(archivo.blob for archivo in a_leer)))
    claves, rutas, grandes = [], [], []
    for archivo in a_leer:
        hallazgo = por_blob[archivo.blob]
        if hallazgo.clave:
            claves.append(archivo.ruta)
        if hallazgo.rutas is None:
            grandes.append(archivo.ruta)
        else:
            rutas += [(archivo.ruta, linea, fragmento) for linea, fragmento in hallazgo.rutas]
    return nombres, claves, rutas, grandes, medicion


def explicar_frenado(nombres, claves, medicion):
    frenadas = nombres + claves + medicion
    lineas = ["pre-commit: commit frenado. Esto no debe salir de tu máquina:"]
    lineas += ["  %s: su nombre es de un archivo de secretos (.env, una clave o un credentials*.json)" % ruta for ruta in nombres]
    lineas += ["  %s: tiene una clave privada pegada" % ruta for ruta in claves]
    lineas += ["  %s: es material de medición de una revisión" % ruta for ruta in medicion]
    lineas.append("Sácalo del stage; el archivo sigue en tu disco:" if len(frenadas) == 1 else
                  "Sácalos del stage; los archivos siguen en tu disco:")
    lineas += ["  git restore --staged %s" % shlex.quote(ruta) for ruta in frenadas]
    if nombres:
        lineas.append("Si es un ejemplo sin secretos, nómbralo con .example, .sample o .template (como .env.example).")
    if claves:
        lineas.append("Si la clave no va en el repo, bórrala del archivo y vuelve a stagearlo.")
    if medicion:
        lineas.append("El material de medición (los diffs de entrada/ y el prompt, las lecturas y los comandos de cada revisor) "
                      "no entra al historial: de una revisión se commitea lo que lista podar_revision.py --quedan <ronda>, y la "
                      "poda de /odd-ws:cerrar borra el resto.")
    return "\n".join(lineas)


def explicar_rutas(rutas):
    lineas = ["pre-commit: aviso, lo stageado trae rutas personales (no frena el commit):"]
    lineas += ["  %s:%d: %s" % hallazgo for hallazgo in rutas]
    lineas.append("Si no van a propósito, cámbialas por un marcador como <usuario> antes de que salgan de tu máquina.")
    return "\n".join(lineas)


def explicar_grandes(grandes):
    cuantos = "1 grande o binario" if len(grandes) == 1 else "%d grandes o binarios" % len(grandes)
    return "pre-commit: %s: solo se buscó la clave privada" % cuantos


def _copiar(raiz, listado, destino):
    blobs = {}
    for registro in filter(None, listado.split(b"\0")):
        meta, _, ruta = registro.partition(b"\t")
        ruta = ruta.decode("utf-8", "replace")
        hace_falta = ruta.endswith(".md") or not ruta.startswith((".claude/skills/", capas.PAQUETES + "/"))
        if hace_falta and meta.startswith(b"100") and SE_SALE_DE_LA_CARPETA.search(ruta) is None:
            blobs[ruta] = next(campo for campo in meta.decode("ascii").split() if len(campo) >= 40)
    medidos = tamanos(raiz, sorted(set(blobs.values()))) if blobs else {}
    with Lector(raiz) as lector:
        for ruta, blob in blobs.items():
            lector.pedir(blob, medidos[blob])
            archivo = os.path.join(destino, *ruta.split("/"))
            os.makedirs(os.path.dirname(archivo), exist_ok=True)
            with open(archivo, "wb") as salida:
                salida.write(lector.leer(blob, medidos[blob]))
            lector.terminar(blob)
    return destino


def _sha(raiz, *args):
    r = subprocess.run(["git", *args], cwd=raiz, capture_output=True)
    return r.stdout.decode("ascii", "replace").strip() if r.returncode == 0 else None


def lo_que_cambia(raiz):
    lados = [lado for lado in ("HEAD", "MERGE_HEAD") if _sha(raiz, "rev-parse", "--verify", "--quiet", lado)]
    if not lados or len(lados) == 1 and not git(raiz, "diff", "--cached", "--name-only", "-z", "--no-renames", *DE_LAS_REGLAS):
        return None, None
    import config_loader
    import matriz

    with tempfile.TemporaryDirectory(prefix="odd-ws-pre-commit-", ignore_cleanup_errors=True) as base:
        def copiar(commit, rutas=DE_LAS_REGLAS):
            return _copiar(raiz, git(raiz, "ls-tree", "-r", "-z", commit, *rutas), os.path.join(base, commit))

        ahora, antes = _copiar(raiz, git(raiz, "ls-files", "-s", "-z", *DE_LAS_REGLAS), os.path.join(base, "commit")), [copiar(lado) for lado in lados]
        cuadre, escritas = matriz.cuadre(ahora, lo_que_no_carga=False), [matriz.lo_escrito(copia) for copia in (ahora, *antes)]
        try:
            sueltas = matriz.lo_que_descuadra(cuadre, [matriz.cuadre(copia) for copia in antes]) if cuadre.sueltas else []
        except config_loader.ConfigRota:
            sueltas = []
        perdidas = []
        if cuadre.legible and escritas[0] is not None:
            comun = _sha(raiz, "merge-base", *lados) if len(lados) > 1 else None
            de_los_dos = matriz.lo_escrito(copiar(comun, ("--", capas.MATRIZ, capas.EVIDENCIA))) if comun else None
            perdidas = matriz.las_que_se_pierden(escritas[0], escritas[1:], de_los_dos)
        if sueltas or perdidas:
            return explicar_descuadre(sueltas, [(id_, resumen, lados[n]) for id_, resumen, n in perdidas]), None
        import reglas

        return None, explicar_apagadas(reglas.dejan_de_bloquear(raiz, ahora, antes))


def explicar_descuadre(sueltas, perdidas):
    import matriz

    lineas = ["pre-commit: commit frenado. Este commit descuadra la matriz de reglas:", *("  " + linea for linea in matriz.en_lineas(sueltas)),
              matriz.COMO_CUADRARLA] if sueltas else []
    if perdidas:
        lineas += ["pre-commit: commit frenado. Este commit pierde %s del equipo: %s"
                   % ("una regla" if len(perdidas) == 1 else "reglas", ", ".join("%s («%s»)" % (id_, resumen) for id_, resumen, _ in perdidas)),
                   COMO_RECUPERARLA % " y ".join("`git show %s:./%s`" % (lado, capas.MATRIZ) for lado in dict.fromkeys(lado for _, _, lado in perdidas))]
    return "\n".join(lineas)


def explicar_apagadas(apagadas):
    if not apagadas:
        return None
    from odd_ws import calibracion

    lineas = ([APAGA % (id_, aviso["porque"]) for id_, aviso in apagadas.items()] if len(apagadas) == 1 else
              [APAGA_VARIAS, *("  %s: %s." % (id_, aviso["porque"]) for id_, aviso in apagadas.items())])
    return "\n".join(lineas + calibracion.para_que_frenen(apagadas))


def correr_reglas(raiz):
    sys.stdout.flush()
    sys.stderr.flush()
    r = subprocess.run([sys.executable, REGLAS, "--test", "--raiz", raiz], capture_output=True)
    dicho, errores = (flujo.decode("utf-8", "replace").replace("\r\n", "\n") for flujo in (r.stdout, r.stderr))
    if r.returncode == 0:
        lineas = dicho.splitlines(True)
        dicho = "".join([linea for linea in lineas[:1] if linea.startswith("sin suite: ")] + lineas[-1:])
    return r.returncode, dicho, errores


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pre_commit.py", allow_abbrev=False,
                                     description="El pre-commit de la instancia: frena los archivos de secretos, las claves "
                                     "privadas y el material de medición de una revisión stageados, avisa de las rutas "
                                     "personales, corre reglas.py --test, frena si lo que trae el commit deja una regla de la matriz "
                                     "fuera de su destino (matriz.py --destinos; lo que ya estaba mal lo dice el doctor) o pierde una sin retirarla, y avisa de "
                                     "las que dejan de bloquear. En un archivo de más de 5 MiB o binario solo busca la "
                                     "clave privada, también en UTF-16. Del material de medición frena lo que la poda de "
                                     "/odd-ws:cerrar borra (podar_revision.py), nunca una baja.")
    parser.add_argument("--raiz", required=True, help="raíz de la instancia (la del repo que commitea)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        nombres, claves, rutas, grandes, medicion = revisar(args.raiz)
    except GitNoRespondio as error:
        print("pre-commit: no se pudo revisar lo stageado (%s); el commit no sigue." % error, file=sys.stderr)
        return 1
    if rutas:
        print(explicar_rutas(rutas), file=sys.stderr)
    if grandes:
        print(explicar_grandes(grandes), file=sys.stderr)
    if nombres or claves or medicion:
        print(explicar_frenado(nombres, claves, medicion), file=sys.stderr)
        return 1
    codigo, dicho, errores = correr_reglas(args.raiz)
    print(errores, end="", file=sys.stderr)
    if codigo == 0:
        try:
            frena, avisa = lo_que_cambia(args.raiz)
        except Exception as error:
            frena, avisa = None, "pre-commit: aviso, no se pudo ver qué les hace este commit a las reglas (%s); no frena el commit" % error
        if frena or avisa:
            print(frena or avisa, file=sys.stderr)
        if rutas or grandes or errores or frena or avisa:
            dicho = dicho.replace(", todo en orden", "")
        codigo = 1 if frena else 0
    print(dicho, end="")
    return codigo


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print(ERROR_INTERNO % exc, file=sys.stderr)
        sys.exit(2)
