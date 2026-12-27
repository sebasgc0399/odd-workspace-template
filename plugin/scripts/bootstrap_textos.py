import sys

sys.dont_write_bytecode = True

from pathlib import Path

import config_loader
import verificar_capa
from odd_ws import capas as convencion

CLAVES = ("proyecto",)
CLAVES_DEL_PROYECTO = ("nombre",)
PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas"
PLANTILLA_INDICE = "CLAUDE.md"
PLANTILLA_INDICE_DE_CONTROLES = "CLAUDE.controles.md"
PLANTILLA_TICKET = "ticket.md"
GRADUAR = {"claude-code": "`/odd-ws:graduar`", "codex": "`$odd-ws:graduar`", "pi": "`/skill:graduar`"}
ENCENDER = "claude plugin install odd-ws@odd-workspace-template --scope local"
A_LA_VISTA = 5
NO_FRENAN = ("rdd", "telemetria", "hooks-de-repos", "capas-cobertura")
UBICACION = """**Ubicación**

`{raiz}` es un repo de código{lenguajes}. Tus reglas van en una carpeta con su propio git: si la creo aquí, sus archivos y su configuración de git se mezclan con los de tu código. ¿Dónde la creo?

1. **Carpeta aparte (recomendado)**
   En `{raiz}-ws`, al lado. En tu repo no commiteo nada.
2. **Dentro del repo**
   En `{raiz}`: sus archivos entran al historial de tu repo, en un commit en la rama actual."""
APARTE = "Tus reglas van a vivir en `{}`, una carpeta aparte de tu código{}."
CON_SU_GIT, CON_SU_COMMIT = ", con su propio git", " y un primer commit"
DENTRO = "Tus reglas van a vivir en `{}`, dentro de tu repo. Sus archivos {}."
CON_EL_SETTINGS = " Entre ellos va `.claude/settings.json`: enciende odd-ws, y se lo enciende a quien lo baje."
EN_SU_HISTORIAL, SIN_COMMITEAR = "entran al historial de tu repo, en un commit en la rama actual", "quedan sin commitear en tu repo"
INSTALADO = "`{}` tiene sin commitear un `.claude/settings.json` que enciende odd-ws, de cuando lo instalaste. Si lo commiteas, se lo enciende a quien baje el repo. Si lo borras, odd-ws se apaga ahí: enciéndelo antes solo en tu máquina, con `claude plugin install odd-ws@odd-workspace-template --scope local`."
DESDE_HOY = "- **Desde hoy** freno los comandos peligrosos del agente, como `git push --force` o borrar una carpeta entera."
CON_TUS_CORRECCIONES = "- **Con tus correcciones** nacen las reglas: cuando le corrijas algo al agente y no quieras que lo repita, escribes {}."
EN_TUS_REPOS = "- **En {}** solo enciendo odd-ws, en tu configuración local (`.claude/settings.local.json`). Y anoto en `~/.odd-ws` dónde están sus reglas."
YA_ENCENDIDO = "- **En {}** odd-ws ya está encendido: no escribo nada. Solo anoto en `~/.odd-ws` dónde están sus reglas."
SIN_ENCENDER = "- **En {}** no escribo nada. Solo anoto en `~/.odd-ws` dónde están sus reglas."
YA_ESTAN = "En esa carpeta ya están {}: no los cambio."
YA_TRAE_CODIGO = "En {} hay código que esa carpeta ya traía. Con tu sí, corre en tu máquina: si no es tuyo, míralo antes."
SIN_IGNORAR = "A su `.gitignore` le faltan {}: agrégalos, para que no entren a un commit."
SIN_GIT = {"init": "Esa carpeta no va a tener su propio git ni un primer commit: {}.",
           "hooks_path": "Al hacer commit en esa carpeta no van a correr las pruebas de tus reglas: {}.",
           "commit": "El primer commit no lo hago yo: {}."}
DE_OTRA = "`{}` hoy usa las reglas de `{}`: pasaría a usar las de aquí."
SIN_REGISTRAR = "En `{}` no van a valer estas reglas: {}."
APAGADO = "`{}` tiene odd-ws apagado en su propia configuración: ahí no lo enciendo, y estas reglas solo corren para ese repo en las sesiones abiertas en `{}`."
FUERA = "No voy a mirar {}. Si es código que te importa, dímelo."
GIT_LAS_IGNORA = "Git ignora tus reglas en `{}`, por la línea `{}` de `{}`: no se puede guardar ninguna hasta que la quites y commitees `.claude/`."
MEJOR_APARTE = " Te recomiendo la carpeta aparte."


def _error(mensaje):
    from bootstrap import SpecInvalida

    return SpecInvalida(mensaje)


def _nombre_valido(nombre):
    return isinstance(nombre, str) and nombre.strip() != "" and nombre == nombre.strip() and nombre.isprintable()
SE_DEJA_DE_LEER = ("**Claude Code deja de leer** {}: lee un `AGENTS.md` solo si no hay un `CLAUDE.md` en esa carpeta ni más arriba, y aquí va uno. Para que "
                   "lea los dos, abre `/config` y pon «Project instructions» en `claude-md-and-agents-md`.")


def validar(spec):
    proyecto = spec.get("proyecto")
    if not isinstance(proyecto, dict):
        raise _error('proyecto es obligatorio y debe ser un objeto: {"nombre": "<texto>"}')
    desconocidas = sorted(set(proyecto) - set(CLAVES_DEL_PROYECTO))
    if desconocidas:
        raise _error(f"proyecto.{desconocidas[0]} no es una clave conocida ({', '.join(CLAVES_DEL_PROYECTO)})")
    if not _nombre_valido(proyecto.get("nombre")):
        raise _error("proyecto.nombre es obligatorio: un texto de una línea, sin espacios en los bordes")


def _plantilla(nombre):
    return (PLANTILLAS / nombre).read_text(encoding="utf-8-sig")


def generar(spec):
    nombre = spec["proyecto"]["nombre"]
    if config_loader.perfil_de(spec["config"]) == config_loader.CONTROLES:
        return [(convencion.INDICE, _plantilla(PLANTILLA_INDICE_DE_CONTROLES).replace("{{nombre}}", nombre))]
    indice = _plantilla(PLANTILLA_INDICE).replace("{{tickets}}", convencion.TICKETS).replace("{{nombre}}", nombre)
    return [(convencion.INDICE, indice), (convencion.TICKET_PLANTILLA, _plantilla(PLANTILLA_TICKET))]


def y(partes):
    partes = list(partes)
    return " y ".join(filter(None, (", ".join(partes[:-1]), partes[-1])))


def entre_comillas(partes):
    return y(f"`{parte}`" for parte in partes)


def _con_su_cuenta(cuenta):
    sobran = len(cuenta) - A_LA_VISTA
    return y([f"`{extension}` ({n})" for extension, n in cuenta[:A_LA_VISTA]] + ([f"{sobran} extensiones más"] if sobran > 0 else []))


def _archivos(n):
    return f"{n} archivo" + ("" if n == 1 else "s")


def _graduar(hosts):
    otros = [f"en {verificar_capa.NOMBRE_DEL_HOST[host]}, {GRADUAR[host]}" for host in hosts[1:]]
    return GRADUAR[hosts[0]] + (f" ({y(otros)})" if otros else "")


def _con_reglas(escritas):
    quienes = y("`%s` (%s)" % (repo, ", ".join(f"`{archivo}`" for archivo in archivos)) for repo, archivos in escritas)
    return quienes + (" ya tiene reglas escritas" if len(escritas) == 1 else " ya tienen reglas escritas")


def ubicacion(raiz, lenguajes):
    return UBICACION.format(raiz=raiz, lenguajes=f" ({y(lenguajes)})" if lenguajes else "")


def que_repos(raiz, vecinos, avisos):
    if vecinos:
        sobran = len(vecinos) - A_LA_VISTA
        nombres = y([f"`{nombre}`" for nombre in vecinos[:A_LA_VISTA]] + ([f"{sobran} más"] if sobran > 0 else []))
        return "\n\n".join([*avisos, f"Al lado de `{raiz}` hay {len(vecinos)} repos: {nombres}.", "¿En cuáles trabajas?"])
    return "\n\n".join([*avisos, f"No encontré repos de git libres en `{raiz}` ni al lado.", "¿Cuál es la ruta del repo donde trabajas?"])


def que_codigo(repos):
    lineas = [f"En `{repo}` no encontré código que una regla pueda vigilar" + (f", porque no reconozco ningún lenguaje: tiene {_con_su_cuenta(cuenta)}." if cuenta else ".")
              for repo, cuenta in repos]
    return "\n\n".join([*lineas, "¿Qué extensiones son tu código?"])


def se_deja_de_leer(archivos):
    return SE_DEJA_DE_LEER.format(entre_comillas(archivos))


def propuesta(raiz, repos, dentro, sin_hacer, hosts, apagados, encendidos, cambios, fuera, escritas, sin_leer):
    lineas = ["**Voy a vigilar:**", ""]
    for repo, vigila in repos:
        lenguajes = [f"{nombre} ({n if puesto else _archivos(n)})" for puesto, (nombre, n) in enumerate(vigila)]
        lineas.append(f"- `{repo}`: {y(lenguajes) if lenguajes else 'nada por ahora'}")
    con_git = "" if "init" in sin_hacer else CON_SU_GIT + ("" if "commit" in sin_hacer else CON_SU_COMMIT)
    lugar = APARTE.format(raiz, con_git)
    if dentro:
        lugar = DENTRO.format(raiz, SIN_COMMITEAR if sin_hacer & {"init", "commit"} else EN_SU_HISTORIAL)
        lugar += "" if ".claude/settings.json" in sin_hacer else CON_EL_SETTINGS
    lineas += ["", lugar, "", DESDE_HOY,
               CON_TUS_CORRECCIONES.format(_graduar(hosts))]
    if not dentro:
        enciende = [repo for repo, _ in repos if repo not in apagados + encendidos] if "claude-code" in hosts else []
        lineas += [EN_TUS_REPOS.format(entre_comillas(enciende))] if enciende else []
        lineas += [YA_ENCENDIDO.format(entre_comillas(encendidos))] if encendidos else []
        lineas += [SIN_ENCENDER.format(entre_comillas(repo for repo, _ in repos))] if not enciende and not encendidos else []
    atencion = cambios + [APAGADO.format(repo, raiz) for repo in apagados] + ([FUERA.format(_con_su_cuenta(fuera))] if fuera else []) 
    atencion += [se_deja_de_leer(sin_leer)] if sin_leer else []
    if escritas:
        atencion.append(_con_reglas(escritas) + ". Se quedan ahí, y está bien: el agente las lee y casi siempre las cumple. Al terminar te ofrezco un "
                        "chequeo solo para las que no tienen vuelta atrás o que ya incumplió.")
    if atencion:
        lineas += ["", "**Ten en cuenta**", "", *(f"- {linea}" for linea in atencion)]
    return "\n".join([*lineas, "", "¿Lo hago, o cambio algo?"])


def cierre(raiz, repos, hosts, pendientes, filas, escritas, sin_leer):
    menores = [fila.id for fila in filas if fila.estado == "AVISO" and (fila.id in NO_FRENAN or fila.id.startswith("rdd-"))]
    faltan = [fila for fila in filas if fila.id not in menores]
    listos, fallas = [repo for repo, estado in repos if estado is True], [par for par in repos if isinstance(par[1], str)]
    lineas = [f"**{'Casi listo' if pendientes or faltan or fallas else 'Listo'}.** Tus reglas viven en `{raiz}`.", ""]
    if listos:
        recargar = " Si ya tenías una sesión abierta ahí, escribe antes `/reload-plugins`." if "claude-code" in hosts else ""
        trabaja = "Con lo de abajo arreglado, trabaja" if faltan else "Trabaja"
        lineas.append(f"- **{trabaja} como siempre en {entre_comillas(listos)}.**{recargar}")
    lineas += [f"- **`{repo}` sigue con odd-ws apagado.** Para ese repo solo corre en las sesiones abiertas en `{raiz}`."
               for repo, estado in repos if estado is False]
    lineas += [f"- **Falta encender odd-ws en `{repo}`.** No salió: {falla}. Corre ahí `{ENCENDER}`. Mientras tanto, para ese repo solo corre en las "
               f"sesiones abiertas en `{raiz}`." for repo, falla in fallas]
    lineas.append(f"- **Tu primera regla:** cuando le corrijas al agente algo que no quieres que repita, escribe {_graduar(hosts)}. Te la muestra y, "
                  "con tu sí, la guarda.")
    lineas += [f"- {se_deja_de_leer(sin_leer)}"] if sin_leer else []
    pendientes = pendientes + [f"`{fila.id}`: {fila.detalle}. " + ("Con tu sí, lo arreglo yo." if fila.comando or fila.arreglo else fila.ayuda)
                               for fila in faltan]
    if pendientes:
        lineas += ["", "**Falta arreglar**", "", *(f"- {linea}" for linea in pendientes)]
    if menores:
        cuantos = "Hay 1 aviso más, que no frena nada" if len(menores) == 1 else f"Hay {len(menores)} avisos más, que no frenan nada"
        lineas += ["", f"{cuantos}: {entre_comillas(menores)}. {'Lo' if len(menores) == 1 else 'Los'} explica `/odd-ws:doctor`."]
    arreglable = next((fila.id for fila in faltan if fila.comando or fila.arreglo), None)
    if escritas:
        lineas += ["", _con_reglas(escritas) + ", y ahí están bien. Vale la pena que un chequeo frene al agente si incumplir una no tiene vuelta atrás, "
                   "como borrar datos o publicar una clave, o si el agente ya la incumplió."
                   + ("" if arreglable else " ¿Miro si hay alguna así? Eliges, y con un solo sí quedan.")]
    if arreglable:
        lineas += ["", f"¿Arreglo `{arreglable}`?"]
    return "\n".join(lineas)
