---
name: doctor
description: Revisa tu máquina y esta instancia, dice qué falta y cómo arreglarlo, y sabe cómo quitar odd-ws. Usar cuando un hook no corre, al estrenar portátil, después de actualizar el plugin, después de clonar la plantilla, cuando el usuario pide revisar el entorno o cuando quiere apagar o desinstalar odd-ws.
---

# /odd-ws:doctor

**Si el usuario quiere quitar odd-ws** o pregunta cómo, no corras el diagnóstico: lee `references/quitar.md`.

Corre el diagnóstico desde el directorio del proyecto:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"
```

En los comandos de `references/`, `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`. Los comandos van con `python3`; solo Codex y Pi en Windows usan `python`. En Windows, si `python3` es el alias de WindowsApps (no corre o no imprime nada), córrelo desde Git Bash por el lanzador de los hooks, que salta el alias: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/odd-python" doctor.py`. Desde un repo registrado en `~/.odd-ws/instancias.json`, el doctor encuentra su instancia igual que los hooks. Sale con 0 si no hay ninguna FALTA y con 1 si hay alguna. Los AVISO no hacen fallar. gentle-ai, engram y `jq` son opcionales: sin instalar no aplican, y atrasados salen como AVISO con «opcional» en el detalle, igual que git sin `credential.helper`.

El doctor revisa la máquina y, en un clon de `odd-workspace-template` o en una instancia, también lo suyo, con un ítem por cada cosa. Qué revisa cada uno, y cuáles salen según los CLI que la instancia declara en `hosts`, está en `references/items.md`: léelo cuando tengas que explicar un ítem.

**En español.** Todo lo que ve el usuario va en español, también la descripción de cada comando que corres, que el CLI muestra como título de la llamada (por ejemplo, «Correr el doctor de odd-ws»).

## Cómo presentarlo

La respuesta tiene siempre la misma forma, para que no cambie de una corrida a otra. No reformules la tabla, no la resumas y no agregues un resumen propio antes ni después:

````text
```text
<la salida de doctor.py, entera y tal cual>
```

- `<id>` (<FALTA o AVISO>): <qué rompe si no se arregla>; <qué hacer>.
````

El bloque de fuera solo delimita la forma: la salida va en su propio bloque de código `text`, y cada comentario, debajo, como texto normal.

Muestra solo lo que pide algo y cuenta el resto; `--todo` lo muestra entero, si el usuario lo pide o pregunta por un ítem que no salió. Con `config` en FALTA quedan ítems sin mirar: dilo, y repítelo cuando esté arreglada.

1. **La salida, entera y tal cual,** en un bloque de código `text`: los encabezados, cada fila con sus líneas de abajo y las dos del final (`20 en orden…` y `0 FALTA, 1 AVISO`).
2. **Debajo, un comentario por cada FALTA y cada AVISO,** en el orden de la tabla y en una línea cada uno: qué rompe si no se arregla y qué hacer. Un AVISO opcional no rompe el plugin: dilo así y no lo presentes como pendiente. Lo que dice «Reglas» de un ítem (por ejemplo, qué explicar de `capas-cobertura`) va en la línea de ese ítem, y solo si salió en FALTA o AVISO.
3. **Si no hay ninguna FALTA ni ningún AVISO,** en lugar de los comentarios va esta línea, tal cual y como texto normal (el bloque solo la delimita):

   ```text
   Todo en orden: nada falta y no hay avisos.
   ```

4. **Ofrece los arreglos** de los ítems que traen la línea `arreglo: --arreglar <id>`. No corras ninguno sin su sí:
   - **Los de la instancia que git deshace, con un solo sí:** `plantillas`, `writer-<capa>`, `writer-sin-capa`, `instancia-eol`, `codex-config`, `codex-agentes`, `pi-agentes` y `linea-base`. Nombra los que salieron y qué escribe cada uno, y pregunta una vez por la lista. Sin git, de a uno.
   - **`instancia-aceptada`, primero y solo:** di que sus reglas son código de otro.
   - **Los demás son los arreglos de a uno:** `plugin-root`, `marketplace`, `repo-hooks`, `instancia-hooks`, `rdd` y `hooks-fallas` tocan la máquina o algo que git no guarda. Corre cada uno solo con un sí explícito para **ese** ítem. Igual con `--renormalizar` y `--dejar-editadas`.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py" --arreglar <id>
   ```

   `--renormalizar` va después del arreglo de `instancia-eol`, y solo si ese arreglo lo ofrece. Al pedir el sí, di qué hace: reescribe con LF solo los saltos de línea de lo que ya está en el índice, sin tocar el directorio de trabajo, y no commitea: eso lo hace el usuario.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py" --arreglar instancia-eol --renormalizar
   ```

5. Si el ítem no tiene arreglo automático, su texto de `cómo:` ya está en la tabla: el qué hacer de su línea remite a él. No lo hagas por tu cuenta: son cambios de la máquina (PATH, instaladores, la lista negra).

## Reglas

- **`rdd`:** el interruptor del RDD de gentle-ai es del usuario. `--arreglar rdd` se corre solo si el usuario pide apagarlo; un AVISO no es permiso. Lo apaga solo en el clon de la instancia (`--scope clone`), y fuera de una instancia el ítem no aplica. Con `"profile": "controles"` tampoco aplica: lo dice cada `rdd-<repo>`.
- **`rdd-<repo>`:** una fila por cada repo de la config, con el estado del RDD de gentle-ai en ese repo; el doctor solo lo lee. Apagado es OK, salvo con `"profile": "controles"`: ahí es AVISO sin arreglo, como `rdd`, porque el repo queda sin revisión. Encendido es AVISO sin arreglo: el RDD nativo revisa el código en ese repo, apagarlo en la instancia no lo apaga ahí y su revisión automática corre solo con riesgo `high`. `unavailable` o ilegible también es AVISO sin arreglo. El interruptor es del usuario y el repo puede ser del equipo: no lo apagues ni lo prendas por tu cuenta. Con `"profile": "controles"`, encendido es OK, porque es la revisión del repo.
- **gentle-ai:** nunca le pases `--help` ni invoques `upgrade` (`gentle-ai upgrade --help` ejecuta el upgrade). El doctor solo usa `version`, `review mode status`, `review mode status --cwd <repo> --json` y `telemetry status`.
- **`lista-negra`:** nunca leas ni muestres el contenido de la lista negra; es confidencial. Si falta, el usuario la crea.
- **`writer-<capa>` y `writer-sin-capa`:** `--arreglar` escribe en la instancia: crea el writer que falta o regenera el atrasado, y conserva su `description` y sus bloques `<!-- instancia:... -->`. Un writer editado fuera de los bloques o escrito a mano es FALTA sin arreglo: no lo borres ni lo muevas por tu cuenta, pásale al usuario el texto de `cómo:`. Con `"profile": "controles"` sale un solo ítem `writers` en NO APLICA: esa instancia no lleva writers, así que no propongas crearlos.
- **`perfil`:** sale solo si el `CLAUDE.md` raíz es el reducido del perfil `controles` y la config no declara `"profile": "controles"`. Es AVISO sin arreglo: para pasar a completo, el usuario borra ese `CLAUDE.md` (si no lo editó) y corre `/odd-ws:bootstrap`. No lo borres por tu cuenta.
- **`instancia-hooks`:** `--arreglar` configura `core.hooksPath` en el repo de la instancia, y solo si no tiene valor, no hay hooks propios que dejarían de correr y la raíz no es un worktree enlazado. Antes de pedir el sí, di qué va a escribir. Si el ítem queda en falta sin arreglo, pásale al usuario el motivo y el texto de `cómo:`, y no configures nada por tu cuenta. `config` e `instancia-plugin` no tienen arreglo: `workspace.local.json` y `settings.json` son del usuario.
- **`instancia-eol`:** `--arreglar` agrega lo que falte y no toca el resto: `* text=auto eol=lf` al principio del `.gitattributes` de la instancia (lo crea si falta, y nunca repite esa línea si ya está, aunque esté escrita con otro orden o espaciado), `.githooks/* text eol=lf` al final si el hook no queda en LF y, con gentle-ai instalado, `.atl/` al `.gitignore`. Si una regla del usuario pisa `* text=auto eol=lf`, decide esa regla: la parte de LF no es pendiente, y el hook tiene que quedar en LF igual. Ofrece `--renormalizar` (paso 4) solo si el arreglo imprime su nota, y pásasela. Si `--renormalizar` termina diciendo que `instancia-eol` sigue en AVISO, ofrece `--arreglar instancia-eol` con su propio sí.
- **`instancia-remoto`:** es AVISO sin arreglo cuando la instancia ya tiene tickets y ningún remoto: lo aprendido vive en un solo disco. Pásale el `cómo:` (un remoto privado que su organización permita, o un `git bundle`) y no crees el remoto ni empujes por tu cuenta. Sin tickets es OK.
- **`capas-cobertura`:** es AVISO sin arreglo. Si nombra una capa o una regla que se quedó sin archivos, eso va primero: no corre. Explica que un cambio en esos archivos lleva el triaje a modo `completo` (con `"profile": "controles"`, que ninguna regla de capa los chequea), y si alguna extensión es del mismo lenguaje que una capa (por ejemplo, `.mjs` en una capa `ts`), propón sumarla a sus `extensions` en `workspace.config.json`. Las que van sin capa a propósito (imágenes, recursos, archivos de build) se reconocen una vez con la línea `"sin_capa": [...]` que trae el `cómo:` (si la config ya tiene `sin_capa`, el `cómo:` trae solo las que faltan, para sumarlas a esa lista): pásasela tal cual y pídele que saque las extensiones que sí son código, porque reconocerlas todas taparía código sin capa. Las reglas de seguridad (`.rules`, `.rego`) nunca van en esa línea: el `cómo:` dice que no se sumen a `sin_capa` y, con `"profile": "controles"`, propone darles una capa propia en `workspace.config.json`, que `/odd-ws:bootstrap` completa sin pisar nada. La config es del usuario, así que no la edites sin su sí.
- **`hooks-de-repos`:** es AVISO sin arreglo. Nombra los repos de la config que traen hooks propios, y di que esos hooks corren solo si la sesión arranca en el repo (en Codex y Pi, además, con el repo en confianza): desde la instancia, su guard o su formateador no corren. Esos archivos son del repo: no los edites ni los copies a la instancia por tu cuenta.
- **`registro-repos`:** es AVISO sin arreglo, porque el doctor no escribe fuera de la instancia. Pásale al usuario el comando del `cómo:` tal cual: el registro lo escribe el bootstrap (`bootstrap.py --registrar`), que después da el paso de Claude Code en el repo (`--scope local`, con su sí, y `/reload-plugins`, que corre él). Una entrada inválida o un registro ilegible los corrige o los borra el usuario a mano: no edites `~/.odd-ws/instancias.json` por tu cuenta.
- **`hooks-apagados`:** es AVISO sin arreglo mientras `disabled_hooks` apague algún hook. Nombra cuáles; si está `guard_comandos`, di que nada frena un force push, un `reset --hard` ni un borrado recursivo del agente. Para prenderlo se saca de la lista, pero la config es del usuario: no la edites sin su sí. Con la clave inválida sale NO APLICA y no se apaga ninguno: el ítem `config` dice qué está mal.
- **`hooks-fallas`:** es AVISO mientras haya fallas anotadas. Un hook que falla deja pasar lo que le tocaba revisar: di qué hook, en qué evento y con qué error, y que lo de esa hora quedó sin chequeo. Si la misma falla se repite, propón reportarla. `--arreglar` vacía el registro (borra `.claude/estado/fallas-de-hooks.jsonl`): pídele el sí después de que el usuario las vio.
- **`plantillas`:** es AVISO cuando una plantilla que la instancia copió cambió desde la versión anotada, o cuando no hay versión anotada. Si el detalle nombra copias «editadas», lee `references/plantillas.md`: se fusionan de a una, cada una con su sí. Si dice que no se puede leer algo, o que la instancia ya usa las de una versión más nueva, no tiene arreglo: pásale el `cómo:`. Con el ítem `config` en FALTA sale NO APLICA y `--arreglar plantillas` no escribe nada: primero se arregla la config.
- **`plugin-root` con una copia de prueba:** si una de las dos copias, la del pre-commit o la del doctor, es de prueba y la otra instalada, es AVISO. Antes de ofrecer `--arreglar plugin-root`, que anota la del doctor, pregúntale al usuario cuál quiere para el pre-commit; si elige la anotada, no corras nada. `plugin-prueba` es informativo: nada deja ver si la sesión arrancó con `--plugin-dir`, así que no lo afirmes.
- **`hooks-usuario`:** informativo; con `disableAllHooks: true` es AVISO sin arreglo. Ese archivo es del usuario: no lo edites.
- **`hooks-arranque`:** mide hasta 3 procesos nuevos de un hook, con 5 s en total. Es AVISO si no arrancó en ese margen o no arranca: pásale el `cómo:` y no cambies el PATH ni el intérprete por tu cuenta.
- **`desviaciones`:** es AVISO sin arreglo cuando una fila de `.claude/reglas/desviaciones.csv` está mal formada: di qué línea y qué le falta, y que mientras tanto `/odd-ws:revisar` les pasa a los revisores solo las filas sanas. El archivo es del usuario (lo escribe `/odd-ws:cerrar` con su sí): propón la corrección y escríbela solo con su sí. Con la config rota sale NO APLICA: lo dice el ítem `config`.
- **`carga-entera`:** es AVISO sin arreglo y mide bytes, no líneas. El `CLAUDE.md` raíz, el de cada ticket activo y cada `SKILL.md` de `.claude/skills` se cargan enteros, así que lo que pasa del tope se paga en cada sesión o en cada uso de la skill. Di qué archivo pasó, con su peso y su tope, y propón mover el detalle a lo que se lee a pedido: los docs del índice, un archivo aparte para la bitácora vieja del ticket o el `references/` de la skill. Esos archivos son del usuario: no los recortes sin su sí. El tope de una skill es 17 KiB porque, al compactar, Claude Code vuelve a adjuntar cada skill hasta 20 000 caracteres y corta el resto; 17 KiB dejan lugar para la línea de la carpeta de la skill y los argumentos de la invocación.
- **`config` por `porque_al_editar`:** una FALTA que nombra esa clave es un valor que no es `"todo"`, `"indice"` ni `"apagado"`, y mientras tanto corre como con `"indice"`, el valor por defecto. La config es del usuario: pásale los tres valores y no la edites sin su sí.
- **`config` por una capa `sin-capa`:** el nombre está reservado para `writer-sin-capa`, así que la config no carga. Pásale al usuario los pasos que nombra el `cómo:` (`Doc/actualizar.md`): renombrar la capa y mover sus archivos es suyo, no lo hagas sin su sí.
- **`linea-base`:** las reglas que no frenan hoy, una por línea, con lo que le pasa a cada una. Los comandos están en `references/items.md`.
  - **Falta probarla:** ofrece `--arreglar linea-base`, que la prueba contra el proyecto. Después se commitea `.claude/registro/`. Si no trae `arreglo:`, pregunta con qué carpeta.
  - **Salta en código que nadie corrigió ni aceptó:** el usuario elige: corregirlo o aceptarlo como está. Con 10 lugares o más, propón antes acotar la regla.
  - **Alguien anotó que se equivoca:** lo decide el usuario. Corrige la regla con `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/graduar.py" --corrige <ID>`, que cierra la nota, o él borra ese archivo.
  - **No está en su lugar:** propón recuperarla de git.
  - **Un archivo ilegible** es del usuario: no lo borres ni lo edites por tu cuenta.
- **`agentes-skills` y `agentes-hooks`:** no tienen arreglo automático. Pásale al usuario el texto de `cómo:` y no edites los agentes ni las skills por tu cuenta.
- **Codex:** el doctor solo lee la carpeta de Codex (`CODEX_HOME` o `~/.codex`) y nunca escribe ahí. `codex-plugin`, `codex-hooks` y `codex-proyecto` no tienen arreglo: instalar el plugin, confiar en los hooks desde `/hooks` y confiar en el proyecto los hace el usuario en Codex. Si prefiere escribir la confianza del proyecto a mano, pásale la tabla de `cómo:` tal cual: Codex compara la ruta como texto, así que otra forma de escribirla (con `/`, o con una barra al final) no le sirve. Si `codex-hooks` dice que con la versión instalada no ha corrido ninguno, ahora mismo nada frena en Codex: que los confíe otra vez en `/hooks`.
- **`codex-config`:** `--arreglar` solo crea `.codex/config.toml` si no existe. Si existe sin el fallback, pásale al usuario la línea de `cómo:`.
- **`codex-agentes`:** `--arreglar` escribe en `.codex/agents`: crea los TOML que faltan y re-deriva los atrasados desde su `.md`. Un TOML editado a mano, el de un agente que ya no existe o el de un `.md` editado fuera de sus bloques queda en AVISO: no lo borres ni lo edites por tu cuenta; el cambio va al `.md` (la description o un bloque `<!-- instancia:... -->`).
- **`hooks-host`:** no tiene arreglo. Pásale al usuario el hook y el valor que marca el detalle.
- **`claude` o `codex` en AVISO por «no está instalado»:** la instancia declara varios CLI y esta máquina trabaja con otro de ellos. No es pendiente: dilo así y no ofrezcas instalarlo salvo que el usuario quiera usar ese CLI. Con `claude` así, `marketplace` sale en NO APLICA («claude no está instalado»), igual que los ítems de máquina de Codex sin `codex`. Si no está instalado ninguno de los declarados, el ítem es FALTA. Uno instalado pero viejo es FALTA siempre.
- **Sumar Codex a una instancia que ya existe:** agrega `"codex"` a `hosts` en `workspace.config.json` (por ejemplo, `"hosts": ["claude-code", "codex"]`) y corre `--arreglar codex-config` y `--arreglar codex-agentes`, con un solo sí. El bootstrap también crea `.codex/config.toml`, pero los TOML de los agentes que ya tenían su `.md` los deriva el doctor.
- Después de cada arreglo, el doctor vuelve a chequear el ítem: reporta ese resultado, no el que esperabas.
