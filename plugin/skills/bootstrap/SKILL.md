---
name: bootstrap
description: Genera una instancia de la plantilla ODD, o completa la que ya existe sin pisar nada. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:bootstrap

Monta odd-ws para los repos del usuario con **una sola pregunta**. `bootstrap.py` detecta, decide y escribe lo que la persona lee; tú lo muestras tal cual y corres lo que ella acepte. Nunca pisa un archivo que ya existe.

Todo lo que ve el usuario va en español, también la descripción de cada comando que corres. `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`, y `<raíz>`, la carpeta de la sesión. Los comandos van con `python3`; solo Codex y Pi en Windows usan `python`.

Dos casos siguen otro camino:

- **El comando del paso 1 dice que la raíz ya es una instancia, o que está dentro de una:** es completarla. Lee `references/completar.md`. No la busques tú.
- **El usuario pide tickets, o agentes que escriban o revisen,** también con otras palabras («que otro agente revise cada cambio»), o rehace una instancia que ya los tiene: es el perfil `completo`. Lee `references/completo.md`.

## 1. La propuesta

```bash
python3 "<S>/bootstrap.py" --proponer --spec "<spec>" --raiz "<raíz>"
```

`<spec>` es un `.json` nuevo en tu carpeta temporal, como `odd-ws-<nombre de la raíz>.json`, nunca dentro de la raíz. Ahí queda lo que el script armó, y lo quita él al terminar bien; no escribe nada más.

Muestra la salida tal cual, como texto normal y no en un bloque de código, sin una frase tuya antes ni después. Termina en una pregunta, y ahí paras:

- **«¿Lo hago, o cambio algo?»** Con el sí, ve al paso 2.
- **«¿Dónde la creo?»** La carpeta es un repo de código. Hazla con la herramienta de preguntas del CLI, si la tiene, con esas dos opciones en ese orden y sin agregar «(Recommended)».
  - Carpeta aparte: repite el comando con `--raiz "<raíz>-ws" --repo "<raíz>"`. Desde ahí, esa es la raíz.
  - Dentro del repo: repítelo con `--confirmar-repo`, también en el paso 2. Nunca lo pases sin ese sí.
- **Los repos.** Repite el comando con un `--repo "<ruta>"` por cada uno.
- **Las extensiones de su código.** Agrégalas a `<spec>` como dice abajo.

**Si cambia algo,** edita `<spec>` y repite el comando sin `--repo`: lee ese archivo y lo comprueba. Muestra solo lo que cambió, con la misma pregunta.

- `config.layers`: lo que se vigila, como `"sql": {"extensions": [".sql"], "repos": ["<repo>"], "rule_prefix": "SQL"}`. Es una entrada por lenguaje, y `rule_prefix` son mayúsculas y números, sin repetir. Lo que no se vigila a propósito va en `config.sin_capa`. Un `Dockerfile` no tiene extensión y no va en ninguna de las dos: dile que, cuando corrija uno, `/odd-ws:graduar` le hace un guard, que pregunta antes del commit.
- `config.repos` y `local.repos.<repo>.path`: los repos y su ruta absoluta.
- `config.hosts`: solo si usa Codex o Pi, como `["claude-code", "codex"]` (`pi`, para Pi).

Si pide la lista de archivos, muéstrale la que da `python3 "<S>/bootstrap.py" --spec "<spec>" --raiz "<raíz>" --ensayo --commitear`.

## 2. Con el sí

```bash
python3 "<S>/bootstrap.py" --proponer --spec "<spec>" --raiz "<raíz>" --aplicar
```

Es lo que la persona aceptó: crea la carpeta con su primer commit, enciende odd-ws en cada repo (en Claude Code, con `claude plugin install … --scope local`) y corre el doctor. Puede tardar un minuto. Si se corta o no imprime nada, repite el mismo comando: termina lo que falta.

Muestra su salida como la del paso 1. Solo si engram está entre tus herramientas (`mem_search`, también diferida), búscale antes correcciones a cada repo, sin guardar nada: `mem_current_project` con la ruta del repo como `cwd` y, si la `path` que devuelve es la del repo, `mem_search` con ese `project`, `query: "bugfix"`, `type: "bugfix"`, `scope: "project"` y `limit: 1`. Si alguno trae una, agrega esta línea a la lista del cierre: «- **Un atajo:** `<repo>` ya tiene correcciones guardadas en engram. `/odd-ws:cerrar memorias` te propone cuáles volver reglas.»

Si sale con 2, muestra el error: si es de `<spec>`, corrígela y vuelve a la propuesta.

Si propone un arreglo, córrelo solo con su sí, de a uno, con `python3 "<S>/doctor.py" --arreglar <id>` desde `<raíz>`.

## 3. Las reglas que ya tiene escritas

Si acepta, lee `${CLAUDE_PLUGIN_ROOT}/skills/graduar/SKILL.md` y sigue su caso «Viene de una regla ya escrita», solo con las que un código puede comprobar y que no tienen vuelta atrás (borrar datos, publicar una clave, tocar producción) o que el agente ya incumplió: búscalo en el código y en el historial. Si no hay ninguna, dilo: las demás funcionan donde están.

## Reglas

- El script hace los archivos, `git init`, `core.hooksPath`, el primer commit y `~/.odd-ws/instancias.json`. No hagas nada de eso por tu cuenta, ni edites lo que generó.
- Nunca un push.
