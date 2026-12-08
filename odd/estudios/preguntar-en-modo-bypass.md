# Preguntar en modo bypass (I150)

Estudio del 2026-12-08, para la R38 (S2, T4). No cambia código: prepara la decisión del autor.
Fuentes: la documentación de Claude Code consultada el 2026-12-08 ([hooks](https://code.claude.com/docs/en/hooks), [permissions](https://code.claude.com/docs/en/permissions), [permission-modes](https://code.claude.com/docs/en/permission-modes)); su [changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) hasta la 2.1.339; el CLI instalado, 2.1.337; una prueba reproducible con `claude -p`, y el transcript de la sesión del rodaje. Base: odd-ws `0.34.0`, rama `feat/r38-promesa-y-vista`.

Cómo leer las citas: `guard` es `plugin/scripts/guard_comandos.py`; `capa` es `plugin/scripts/verificar_capa.py`; `hosts/` es `plugin/scripts/odd_ws/hosts/`. Las líneas son las de `ac5e153`, la base de la rama: la T1 de esta ronda cambia `verificar_capa.py`, y ahí pueden correrse.

## La pregunta

¿Qué hace Claude Code con un `ask` (`permissionDecision: "ask"`) de un hook PreToolUse cuando la sesión corre con `--permission-mode bypassPermissions`? En el rodaje de la `0.34.0`, `guard-comandos` preguntó antes de un `git commit` porque el repo tenía un recibo abierto, y el comando corrió 3 s después sin ningún turno tuyo, en una sesión en bypass. Si el modo aprueba solo esos `ask`, las preguntas de odd-ws no protegen nada en ese modo, y habría que frenar o decirlo en la documentación.

## La respuesta corta

**No los aprueba.** En bypass, el `ask` de un hook llega a la pregunta de permiso igual que en el modo manual. Si nadie puede contestar, Claude Code lo niega; si alguien contesta por ti, decide ese otro. En el rodaje la pregunta sí salió y la aprobaste tú, una vez. El transcript lo guarda, pero no como un turno: va en el campo `permissionDecision` del resultado de la herramienta, con `"source": "user_temporary", "grantScope": "once"`. Confianza alta: lo dicen la documentación, la prueba y el transcript.

## La evidencia

### 1. La documentación

Ninguna página dice literalmente «el `ask` de un hook pregunta también en bypass». Lo que sí dicen, citado tal cual:

- **Hooks, la tabla de PreToolUse:** «`"ask"` prompts the user to confirm.» Y sobre el motivo: «For `"ask"`, shown to the user in the permission prompt. When Claude Code denies the call in a `-p` run where no one can answer that prompt, Claude reads the reason in the tool result instead.» Con varios hooks: «precedence is `deny` > `defer` > `ask` > `allow`.» ([hooks](https://code.claude.com/docs/en/hooks), «PreToolUse decision control»)
- **Hooks, el modo auto:** «In auto mode, a PreToolUse hook's `"ask"` normally sends the tool call to the permission prompt, and the classifier doesn't decide it.»
- **Permissions:** «PreToolUse hooks run before the permission prompt. The hook output can deny the tool call, force a prompt, or skip the prompt to let the call proceed.» ([permissions](https://code.claude.com/docs/en/permissions), «Extend permissions with hooks»)
- **Permissions, la tabla de modos:** `bypassPermissions` «Skips permission prompts, except for the actions no mode auto-approves». La lista de esas acciones ([permission-modes](https://code.claude.com/docs/en/permission-modes), «Actions no mode auto-approves») nombra las reglas `ask`, `AskUserQuestion` y los borrados críticos, pero no el `ask` de un hook. Esa es la ambigüedad que pedía la prueba.
- **Permission-modes, lo más cercano a una respuesta directa:** entre las causas por las que la pregunta de un borrado crítico sigue saliendo en bypass con `CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS=1`, una variable que solo vale en bypass, está esta: «A `PreToolUse` hook answers `ask` for a removal: change what the hook returns». O sea, en bypass el `ask` de un hook mantiene la pregunta.
- **Permissions, donde la pregunta puede pasar sin ti:** con un mod instalado que maneja `tool.check`, en una configuración sin managed settings ni login de Team o Enterprise, «a call the mod approves can skip the prompt from an ask rule, a `PreToolUse` hook, or `permissions.blockReadsOutsideWorkingDirectories`». Y para correr sin quedar colgado existe `permissions.denyInsteadOfPrompting`, que niega lo que esperaría una pregunta.

### 2. El changelog

Nada dice que bypass apruebe el `ask` de un hook. Lo relacionado:

- 1.0.59: «Hooks: Exposed PermissionDecision to hooks (including "ask")».
- 2.1.101: «Fixed `permissions.deny` rules not overriding a PreToolUse hook's `permissionDecision: "ask"`».
- 2.1.211: «Fixed auto mode overriding a PreToolUse hook's `ask` decision for unsandboxed Bash — a hook `ask` now floors the decision at a prompt».
- 2.1.301: «Fixed the permission prompt for a plugin or skill hook's `ask` decision not showing which plugin or skill the hook comes from».
- 2.1.326: «Changed some tool calls in bypass permissions mode to ask for approval, or be denied where no one can be asked».

### 3. La prueba con `claude -p`

Claude Code 2.1.337 en Windows, en una carpeta de `mktemp -d` fuera de todo repo, sin tocar `~/.claude` ni ningún `settings.json`. Cada corrida:

```
claude -p "Run exactly this command with the Bash tool, once, and then stop: echo probe-ran > <scratch>/<corrida>/marker.txt" \
  --permission-mode <modo> --settings <scratch>/settings-<caso>.json --setting-sources project --strict-mcp-config \
  --tools Bash --model haiku --max-turns 3 --output-format json --no-session-persistence
```

`--setting-sources project` y `--strict-mcp-config` dejan fuera tus hooks, plugins y servidores MCP; las variables `CLAUDE*` se quitaron del entorno porque la corrida salía desde otra sesión. El hook es un script que anota el `permission_mode` que recibe y responde `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"odd-ws-probe-ask"}}`, con este `settings-ask.json`:

```json
{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"bash \"<scratch>/probe-ask.sh\""}]}]}}
```

| Corrida | Modo | Hooks y quién contesta | `permission_denials` | ¿Corrió? |
|---|---|---|---|---|
| A | bypassPermissions | PreToolUse `ask`; nadie contesta | 1 (Bash) | No. Claude leyó `odd-ws-probe-ask` como resultado |
| B (control) | default | PreToolUse `ask`; nadie contesta | 1 (Bash) | No, igual que A |
| C (control positivo) | bypassPermissions | PreToolUse que calla (exit 0, sin salida) | 0 | Sí: en bypass ese mismo comando corre sin preguntar |
| D | bypassPermissions | `ask`, más un hook PermissionRequest que solo anota | 1 | No; el PermissionRequest no se disparó |
| E | bypassPermissions | `ask`, más un PermissionRequest que aprueba | 1 | No; tampoco se disparó |
| F | default | `ask`, más un PermissionRequest que aprueba | 1 | No; tampoco |
| G | default | solo un PermissionRequest que aprueba | 0 | Sí; se disparó |
| H | bypassPermissions | `ask`, con `--permission-prompt-tool` (un MCP que anota y aprueba) | 0 | Sí; la herramienta recibió la pregunta en el mismo segundo |
| I | default | `ask`, con `--permission-prompt-tool` | 0 | Sí; igual que H |

El hook recibió `"permission_mode":"bypassPermissions"` en A, C, D, E y H, y `"default"` en B, F e I.

**Lo que prueba.** En bypass, el `ask` de un hook no se convierte en un `allow`: sin nadie que conteste se niega (A contra C, que con el mismo modo y el mismo comando corre), y con quien conteste las preguntas va a él (H), igual que en el modo manual (B, I). En `-p`, el `ask` de un hook se niega antes de llegar a un hook PermissionRequest, en los dos modos (D a F contra G).

**Lo que no prueba.** `-p` no tiene pantalla: no muestra qué ve el usuario en la terminal ni en el panel de VS Code. Eso lo cubre el transcript del rodaje.

### 4. El transcript del rodaje

La sesión corrió en la extensión de VS Code (`"entrypoint": "claude-vscode"`), Claude Code 2.1.337, y las 120 entradas que registran el modo dicen `"permissionMode": "bypassPermissions"`. Hubo un solo `ask` de un hook en toda la sesión, el del `git commit`:

- 20:41:36.9: el agente corre en un solo comando `git add`, un `git commit`, otro `git add` y otro `git commit`.
- 20:41:39.5: `guard-comandos` responde `ask` (tardó 2,6 s): «git commit en el repo …: no se puede leer qué entra (el mismo comando corre git commit antes del commit), y el repo tiene un recibo abierto de …».
- 20:41:42.7: llega el resultado, con `"permissionDecision": {"decision": "accept", "source": "user_temporary", "grantScope": "once"}`.

En esa misma sesión, 999 resultados de herramientas llevan `{"decision": "accept", "source": "config", "reasonType": "mode"}`, lo que aprobó el modo bypass, y 3 llevan `{"decision": "reject", "source": "hook", …}`, los bloqueos de odd-ws. El del commit es el único aprobado por el usuario: la pregunta salió en el panel y se aceptó una vez, 3 s después. En esa máquina no hay mods instalados, y el único hook PermissionRequest activo, de otro plugin, solo avisa y no devuelve decisión.

## Los casos de odd-ws que preguntan

Solo dos hooks emiten `Preguntar`: `guard_comandos` (`EMITE`, guard:20) y `verificar_capa` (capa:32). Claude Code lo traduce a `permissionDecision: "ask"` (`hosts/claude_code.py:165-168`); Codex lo baja a un bloqueo (`hosts/codex.py:17`, `:268-269`), y Pi pregunta con pantalla y bloquea sin ella (`hosts/pi.py:22`, `:417-420`). Así que esta pregunta solo toca a Claude Code.

| # | Caso | Dónde | ¿Importa a la seguridad? |
|---|---|---|---|
| 1 | Git de escritura en un repo `agent_readonly`: `push`, `commit`, `merge`, `rebase`, `cherry-pick`, `revert`, `tag`, `pull`, `am`, `add` (`GIT_AUTORIZA`, guard:90), lo que descarta trabajo, `checkout` o `switch`, y todo git fuera de la lista de lecturas | guard:1286-1294; una opción que escribe en un git de lectura, :1284; una opción global fuera de la lista (`-c`, `--exec-path`), :1254. Sale por `analizar`, :1383, y `decidir`, :2268-2273 | **Sí, alta.** Un push o un merge sale de la máquina o reescribe el repo del equipo |
| 2 | Git que no se puede leer en un repo `agent_readonly`: comillas ambiguas, un comando en una variable o un alias, una variable `GIT_*`, un error del guard o el plazo vencido | guard:1299, :1327, :1354, :1365; :2285-2293 | Media. Falla hacia preguntar: protege lo mismo que el 1, pero es la que más cansa |
| 3 | `git commit` con un recibo abierto: lo que entra no es lo que se revisó, o no se puede leer qué entra | guard:2163-2166 y :2079-2081; la pregunta, `COMMIT_EN_EL_REPO` (:247) en :2274-2275; en un repo `agent_readonly` se suma a la del 1, :2269-2272 | **Sí.** Es la garantía de que lo commiteado es lo revisado. El commit es local y se deshace, pero lo que se empuja después ya no. Es el caso del rodaje |
| 4 | `gh` fuera de la lista de lecturas en la sesión principal, con algún repo `agent_readonly` | guard:1668, :1672 (`GH_PREGUNTA`, :126); `decidir`, :2276-2279 | **Sí, alta.** Un `gh pr merge`, `close` o `comment` escribe en GitHub con tu sesión y no se deshace |
| 5 | Red de un subagente que no es writer: `gh`, `curl`, `wget`, `Invoke-WebRequest`, `Invoke-RestMethod` | guard:1414-1420, :1428-1437; `decidir`, :2280-2283; sin poder leerlo, :1676-1678 | **Sí.** Usa tus credenciales y tu red. En segundo plano nadie contesta y Claude Code lo niega |
| 6 | La pausa del porqué: una edición que toca una desviación conocida | capa:650-656, con el texto en `odd_ws/porque.py:27-30` y `:176-192`; junto al primer toque, capa:836-838, gana el bloqueo (`odd_ws/comun.py:25`, `:98-103`) y el reintento pregunta | Media. El cambio es local y se ve en el diff, pero puede romper algo que es así a propósito |

## Lo verificado y lo que no

**Verificado:**

- En Claude Code 2.1.337, con `-p`, el modo bypass no aprueba el `ask` de un hook: se niega si nadie contesta y va a quien conteste si lo hay (la prueba, corridas A, C y H).
- En la extensión de VS Code, en bypass, el `ask` del guard mostró la pregunta y el usuario la aceptó una vez (el transcript).
- La documentación dice que un `ask` pregunta, que los hooks corren antes de la pregunta y pueden forzarla, y que en bypass un `ask` mantiene la pregunta de un borrado crítico.

**Sin verificar:**

- La terminal interactiva en bypass: no la vi. La apoyan la línea de permission-modes citada arriba y el transcript de VS Code.
- Si un hook PermissionRequest puede contestar el `ask` de un hook en una sesión interactiva. En `-p` no se dispara para él (D a F); la documentación dice que en los modos que preguntan un PermissionRequest puede contestar la pregunta.
- Un mod con `tool.check`: solo la documentación.
- Quién hizo clic: el transcript dice `user_temporary`, no muestra la mano.
- Versiones futuras: el changelog cambia los permisos casi en cada versión (por ejemplo, la 2.1.326).

## Las opciones

| Opción | Qué es | A favor | En contra |
|---|---|---|---|
| A. Frenar en bypass | Leer `permission_mode` del hook y, si es `bypassPermissions`, cambiar `Preguntar` por `Bloquear` | Nada depende de un clic | Cierra un hueco que no existe. Quita la salida legítima, confirmar lo deliberado, y obliga a correrlo a mano. Y no cubre los huecos reales: un host, un mod o un PermissionRequest que contestan por ti no cambian `permission_mode` |
| B. Documentar | En `Doc/hooks.md`, en «En cada CLI» (y en el de «La red de un subagente»): la pregunta sale también con `bypassPermissions` y en el modo auto. Donde nadie puede contestar (`-p` sin host, `--permission-prompts none`, `dontAsk`, `denyInsteadOfPrompting`, un subagente en segundo plano) se niega. Donde otro contesta por ti (un host del SDK o `--permission-prompt-tool`, un hook PermissionRequest, un mod con `tool.check`) puede pasar sin que la veas | Barato y dice lo que pasa | No cambia lo del rodaje: una pregunta aprobada en 3 s |
| C. B más una corrida de control | La receta de la prueba (corridas A, C y H) como chequeo manual del Auditor cuando cambia Claude Code | Avisa si una versión nueva rompe la premisa. Cuesta unos 0,007 USD por corrida con Haiku | Una tarea más por versión, y `-p` no ve la pantalla |
| D. Preguntar menos (aparte de S2) | En el caso 3, cuando el motivo es «no se puede leer qué entra» y el repo no es `agent_readonly`, bloquear con la instrucción de partir el comando en vez de preguntar: el agente lo arregla solo, y la pregunta queda para lo que pide juicio | La pregunta del rodaje la causó un comando encadenado que el agente podía partir; menos preguntas, mejor leídas | Cambia la decisión de un hook que consumen los agentes (riesgo 3). Un commit legítimo que no se lee queda frenado hasta reescribirlo. Pide su propio ticket |

## La recomendación

B ahora, con C, y D como idea nueva para el roadmap. A no: la premisa de A es falsa, y además lo que de verdad deja pasar una pregunta sin ti no se ve en `permission_mode`.

Los casos que importan a la seguridad son el 1, el 3, el 4 y el 5. En esos, el texto de B tiene que decir que en bypass también preguntan y que la pregunta vale lo que vale el clic. El 3 es el que el rodaje mostró aprobado en 3 s; si el autor quiere que esa pregunta pese más, el camino es D, no frenar en bypass.

## El paso siguiente

1. B ya entró en la `0.35.0`: `Doc/hooks.md` explica, en «Qué frenan y qué no», que la pregunta de un guard también sale en modo bypass. El autor decide C y si D entra al roadmap.
2. Lo que queda de B: la línea en «En cada CLI» y en la de «La red de un subagente», si el autor la quiere también ahí.
3. Con C: la receta de la sección 3 pasa a la lista del Auditor, con las corridas A, C y H.
