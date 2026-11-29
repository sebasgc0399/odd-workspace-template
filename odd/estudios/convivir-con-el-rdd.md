# Convivir con el RDD de gentle-ai (I63 con I80)

Borrador de estudio para decidir con el autor. No cambia código: prepara la conversación.
Fuente: las ideas I63 (`odd/roadmap.md:113`) e I80 (`odd/roadmap.md:130`) y la decisión D3 (`Doc/diseno.md:1502`). Base: odd-ws `0.21.0` en `0ad6e65`; gentle-ai `4.2.0`, el instalado, más la documentación de su `main` (v5.1.0), consultada el 2026-11-28.

Cómo leer las citas: `doctor` es `plugin/scripts/doctor.py`; `revisar` es `plugin/skills/revisar/SKILL.md`; `plantilla` es `plugin/plantillas/CLAUDE.md`; `diseno` es `Doc/diseno.md`; `roadmap` es `odd/roadmap.md`. Lo de gentle-ai sale de su ayuda (`gentle-ai <comando> --help`), de los agentes que instala en `~/.claude/agents/`, de sus [notas de versión](https://github.com/gentleman-programming/gentle-ai/releases) y de [review-integration.md](https://github.com/Gentleman-Programming/gentle-ai/blob/main/docs/review-integration.md). Las líneas que cita la I63 corrieron: `Doc/diseno.md:1102` es hoy `:1502`, y `plantillas/CLAUDE.md:136` es `:137`.

## 1. La pregunta

D3 decidió que la instancia trae su propia revisión desde el día 1 y que el RDD nativo de gentle-ai se apaga en el clon de la instancia, porque su revisor «corre sin herramientas ni `CLAUDE.md`: no puede abrir el hermano vigente ni contar consumidores» (diseno:1502). La I63 pide revisar esa decisión con lo que gentle-ai es hoy: convivir en vez de apagar. La I80 la precisa: la revisión de odd-ws va antes, como filtro, y el RDD corre solo si sale limpia, con las skills de capa y los criterios de la instancia (roadmap:130).

Son tres preguntas:

1. ¿La razón de D3 sigue en pie con el gentle-ai de hoy?
2. ¿Cuánto se pisan las dos revisiones, y qué ve cada una que la otra no?
3. ¿Qué conviene: dejar D3, el filtro de I80, la convivencia de I63 u otra cosa?

## 2. Lo que existe hoy en odd-ws

| Pieza | Qué hace | Dónde |
|---|---|---|
| D3 | RDD propio desde el día 1; el nativo, apagado solo en el clon de la instancia, y nunca sin el sí del usuario | diseno:1502 |
| El ítem `rdd` del doctor | Lee `gentle-ai review mode status`: `off` es OK; `on` en una instancia completa es AVISO, con el arreglo `gentle-ai review mode disable --scope clone --cwd <repo de la instancia>`; fuera de una instancia, NO APLICA | doctor:806-823, la ayuda en :49-52 |
| El perfil `controles` (I62) | Al revés: el RDD encendido es OK, porque ahí es la revisión, y apagado es AVISO sin arreglo | doctor:826-833, diseno:748 |
| La plantilla | «La revisión es `/odd-ws:revisar`. El RDD nativo va apagado» | plantilla:137-138 |
| README, uso y la skill del doctor | El mismo mensaje: el doctor propone apagarlo en el clon y lo aplica con tu sí; tus otros proyectos siguen igual | `README.md:78`, `:175-176`; `Doc/uso.md:35`, `:39`; `plugin/skills/doctor/SKILL.md:50` |
| El inventario de red | Lista el `gentle-ai review mode disable` del doctor | diseno:1595 |

**La revisión de odd-ws, en lo que importa para comparar.** El triaje calcula señales que solo escalan (`plugin/scripts/recibo.py:34`: efecto, consumidores, dinero, migración, contrato y capas). Antes de lanzar, se anuncian el modo y su costo, y se espera el sí (revisar:16, :51). Los revisores leen los repos con herramientas: abren el hermano y cuentan consumidores. El recibo queda atado al diff y deja de valer si el diff cambia (revisar:138), hay una corrección y un rechequeo (revisar:143), y el modo sombra de `eval-reviewers` los mide contra un líder. El costo medido en la `0.9.0`: entre 115k y 256k tokens y entre 4 y 13 minutos por corrida de diseño, y `completo` son 3 corridas más una por capa (`odd/estudios/costo-de-revisar.md:9-10`).

**Nadie del proyecto vivió la convivencia.** En la máquina del autor, el RDD está apagado en global desde al menos el 2026-10-24 (`odd/tasks/doctor.md:35`), y hoy sigue así:

```
$ gentle-ai review mode status
receipt-driven development: off (decided by global)
  global:      off
  clone-local: unset
```

### Lo que D3 no dice

1. **El apagado cubre el clon de la instancia, no los repos de código.** El doctor lee el estado desde la carpeta de la sesión, sin `--cwd` (doctor:809, :175-177), y propone apagarlo en el repo de la instancia (doctor:822). Pero el código que revisa `revisar` vive en los repos de `workspace.local.json` (revisar:26), que son otros clones, y gentle-ai dice que «no other clone inherits the override» (`gentle-ai review mode --help`). Con el RDD encendido por defecto, el stop hook de gentle-ai calla, porque mira la carpeta de la sesión, que es la instancia. Pero el bloque de orquestación de gentle-ai en `~/.claude/CLAUDE.md` le pide al agente correr `gentle-ai review assess --cwd <repo>` al terminar una implementación, y en un repo de código encendido lo único que lo frena es la línea de la plantilla (plantilla:137). El OK del doctor dice «apagado» cuando es «apagado en la instancia».
2. **D3 nombra señales que nadie calcula, y las plantillas no hablan de pruebas.** D3 lista seguridad, concurrencia y entrega entre las señales universales (diseno:1502), pero el triaje no las calcula (`recibo.py:34`). Y una búsqueda de «test» y «prueba» en `revisor-diseno.md`, `revisor.md` y `criterios.md` da 0 hoy, igual que en la `0.9.0` (`odd/estudios/calidad-de-revision.md:55`).

## 3. Lo que es gentle-ai hoy

**La versión.** La instalada es la `4.2.0`, del 2026-10-15; la última es la `v5.1.0`, del 2026-11-27. La `v5.0.0` dice: «the module and command paths move from `/v4` to `/v5`». La ayuda del doctor instala con `go install github.com/gentleman-programming/gentle-ai/v4/cmd/gentle-ai@latest` (doctor:48), que se queda en la rama 4.x y nunca llega a la 5.

**El interruptor.** La ayuda de `gentle-ai review mode` dice: «Receipt-driven development is on by default [...] Any off wins: a repository may disable it for this clone but can never require it, and no other clone inherits the override». Dos consecuencias: un clon puede apagarlo pero nunca prenderlo, así que con el global en `off` no hay forma de probar la convivencia en un solo clon; y la documentación pide que la automatización nunca lo cambie por el usuario («Automation must not toggle the mode or persist a preference on the user's behalf»), que es lo que ya hace el doctor al pedir el sí.

**Cuándo revisa.** Desde la `4.1.0`, «automatic review is for `high` risk only». `passive` corre 0 lentes, `medium` una lente y `high` las cuatro, y `review_due` sale `true` solo en `high`. El agente puede nombrar las lentes que tocan con `--lenses` y su motivo. Medido hoy con `gentle-ai review assess --json`, que solo lee, en un clon desechable de este repo en una carpeta temporal:

| Cambio sintético | `risk` | Motivo | `review_due` |
|---|---|---|---|
| Una línea en `Doc/uso.md` | `passive` | `non_executable_only` | `false` |
| Una línea de lógica en `doctor.py` | `medium` | `executable_change` | `false` (`under_budget`) |
| 450 líneas nuevas en `doctor.py` | `medium` | `executable_change` | `false` (`under_budget`) |
| Una línea en `plugin/plantillas/CLAUDE.md` | `medium` | `executable_change` | `false` (`under_budget`) |
| Un SP nuevo con un `UPDATE` sin `WHERE`, marcado con `git add -N` en el clon | `medium` | `executable_change` | `false` (`under_budget`) |
| El mismo SP sin trackear | `high` | `unassessable`: «untracked files require an explicit declaration» | `true` |
| Una línea en `.github/workflows/pruebas.yml` | `high` | `shell_source` | `true` |
| La línea de `doctor.py` con `--escalate-item 3` | `high` | `agent_escalation` | `true` |
| Sin cambios | `high` | `unassessable` | `true` |

El triaje nativo tampoco lee el dominio: mide forma (si el archivo es ejecutable o corre en una shell; el tamaño solo decide `under_budget`) y lo que el agente escala con los seis ítems de alto riesgo. Un SP que cambia datos sale `medium` y no se revisa solo. Ante la duda falla cerrado: sin cambios o con archivos sin declarar, sale `high`.

**El revisor.** Las cinco definiciones de `~/.claude/agents/review-*.md` (las cuatro lentes y el refutador) llevan `model: sonnet` y `tools: []`. La de riesgo dice: «Never read the live worktree, index, HEAD, or another revision. You have no execution tools» (`review-risk.md:14`), y su entrada es solo el parche congelado. La documentación de `main` lo confirma: «tool-free reviewers receive no additional tools». Cada lente, en una línea:

| Lente | Qué mira |
|---|---|
| `risk` | seguridad, autorización, exposición o pérdida de datos, secretos y dependencias, con evidencia de un impacto alcanzable |
| `resilience` | manejo de fallas, reintentos, degradación, observabilidad, latencia y carga |
| `readability` | nombres engañosos, lógica duplicada o muerta, constantes de negocio sin explicar, complejidad |
| `reliability` | comportamiento, **pruebas**, bordes, entradas inválidas, determinismo y regresiones |

**El único canal de contexto.** `gentle-ai review start --request-context <archivo>` lleva «the verbatim request or feature specs» y una sección opcional `## Verify`, y llega a cada lente. Pero la documentación dice que «Lenses read the request as intent only and still review through their own lens», que cuenta en el presupuesto de la lente y que START rechaza lo que no cabe; la `v5.1.0` lo rechaza antes de pedir el consentimiento. No hay otro canal documentado para el dominio.

**El consentimiento.** En `medium` y `high`, START devuelve una pregunta por candidato (`consent/v3`, `granted` o `declined`), y declinar no apaga nada. La ayuda de la `4.2.0` agrega: «a session without a terminal reviews the change and says so instead of asking». Una sesión sin terminal, como un loop programado o un `claude -p`, revisa sin preguntar.

**El ciclo.** Go congela el candidato, elige las lentes, refuta los hallazgos graves, permite una corrección acotada con su validador y cierra con un acuse que quema la autoridad. Es una transacción por repo, y revisar otro repo desde la sesión pide autorización explícita.

**El stop hook.** `gentle-ai review stop-hook --agent claude-code` corre en `SessionStart` y en `Stop` (lo registra la configuración de usuario de Claude Code). En la `4.2.0`, su ayuda dice que recuerda la revisión cuando el RDD está encendido y el repo de la sesión tiene un candidato que no estaba al empezar. Desde la `v5.0.0`, «the Stop hook reads the same review-due decision as the review entry path»: recuerda solo lo de alto riesgo.

### ¿La razón de D3 sigue en pie?

- **En lo que dice, sí.** El revisor nativo sigue sin herramientas y sin `CLAUDE.md`: juzga el parche, no puede abrir el hermano ni contar consumidores.
- **En lo que supone, no.** D3 trata el RDD encendido como una segunda revisión de cada cambio. Hoy la automática entra solo en `high`: un cambio de lógica común, aunque tenga 450 líneas, no la dispara. El choque es mucho menor que el que supuso D3, como ya sospechaba la I63.
- **Y hay algo que D3 pierde.** Las lentes cubren justo los huecos de la sección 2: pruebas, seguridad, resiliencia y entrega (el CI sale `high`).

## 4. Cómo se pisan y en qué difieren

| | `/odd-ws:revisar` | RDD de gentle-ai |
|---|---|---|
| Qué mira | hermano vigente, consumidores, reglas de capa, diseño entre capas, dinero | las cuatro lentes de la tabla anterior |
| Con qué | herramientas de lectura sobre los repos y la instancia | solo el parche congelado |
| Cuándo entra | el triaje propone el modo y el usuario dice sí, antes del commit o de mostrárselo a un líder | `review_due` (solo `high`), o si el usuario lo pide |
| Cuántas corridas | `rapido` 1 + capas; `completo` 3 + capas | `medium` 1 lente; `high` 4, más el refutador si hay graves |
| Modelo | el mismo en todas las corridas (revisar:20) | `sonnet` |
| Varios repos | una revisión con varios `--repo` | una transacción por repo |
| Lo que queda | `recibo.json` atado al diff, sellado tras el commit | la autoridad congelada y el acuse que la quema |
| Después | una corrección y un rechequeo | una corrección acotada con su validador |
| Cómo se mide | modo sombra contra un líder | nada contra el dominio de la instancia |
| Sin terminal | no lanza sin el sí | revisa y lo dice |

**Dónde se pisan:** en la corrección del comportamiento (una regresión la puede ver la lente de confiabilidad y la puede ver el revisor de diseño al seguir un consumidor) y en la legibilidad contra las convenciones de capa. Piden evidencias distintas: el RDD exige prueba en el hunk cambiado y marca lo anterior como `pre-existing`; odd-ws exige el hermano o el consumidor. **Dónde no:** pruebas, resiliencia, seguridad y CI son solo del RDD; hermano, consumidores, dinero y reglas de capa, solo de odd-ws.

## 5. Las opciones

### A. D3 tal cual, con el texto honesto

- **Qué es:** el doctor sigue proponiendo apagarlo en el clon de la instancia, pero D3, su ayuda, el README, `uso` y la plantilla dicen lo que cubre (la instancia, no los repos de código) y que el RDD automático hoy entra solo en `high`.
- **Costo:** cero tokens. **Duplicados:** ninguno. **Fricción:** una sola pregunta, el sí de `revisar`.
- **Pierde:** la lente de pruebas, la seguridad con evidencia de explotación, la resiliencia y el CI como `high`.
- **Falla:** el apagado parcial sigue: en un repo de código con el RDD encendido, la barrera es una línea de la plantilla.
- **Cambia:** solo textos. Opcional, el doctor lee el estado de cada repo declarado, de solo lectura, sin tocarlo.

### B. I80: odd-ws primero como filtro, y el RDD después con el dominio

- **Qué es:** con el recibo de odd-ws limpio, o con hallazgos y el rechequeo cerrado, la skill corre START en cada repo tocado, con `--base-ref <base del triaje>`, las lentes elegidas y un `--request-context` con las Specs del ticket, los no-negociables de las capas tocadas y el consolidado como `## Verify`.
- **Costo:** todo el de odd-ws más el del RDD, por repo. Solo ahorra si el RDD reemplaza algo de odd-ws, como la corrida de diseño que discute O6. Meter las skills y los criterios es el 16 % del contexto que la I80 ya marca contra R11 (roadmap:130).
- **Duplicados:** bajos, si el consolidado viaja en `## Verify`; pero la lente lo lee «as intent only» y puede reemitir.
- **Fricción:** dos preguntas por repo (el sí de odd-ws y el consentimiento de gentle-ai), más el acuse.
- **Fallas:**
  - el contexto cuenta en el presupuesto de la lente: un ticket con varias capas puede no caber, y START lo rechaza;
  - una corrección del RDD cambia el diff, el recibo de odd-ws deja de valer (revisar:138) y toca un rechequeo de 1 + capas corridas: dos reglas de «una sola corrección» que se reabren entre sí;
  - los archivos nuevos sin trackear piden una declaración explícita por ruta (en la tabla, el SP sin trackear sale `unassessable`);
  - el dominio llega como texto: el revisor sigue sin poder abrir el hermano ni contar consumidores, así que la premisa de D3 no cambia. Y el contrapunto de la propia I80: el contexto previene pero no garantiza (la `0.13.0` infirió `own` en 3 corridas de 3 con la skill en contra);
  - odd-ws orquestaría un ciclo ajeno, con sus estados de parada, que en la `v5.0.0` piden autorización de mantenedor para abandonar un linaje trabado.
- **Cambia:** una sección nueva de `revisar` después del recibo, un script que arme el contexto, el ítem `rdd` (encendido pasa a OK en `completo`), una clave de config, una pregunta del bootstrap, docs y tests. Y solo para Claude Code: el stop hook de gentle-ai acepta hoy solo `claude-code`.

### C. I63: convivir, las dos encendidas, con un deslinde

- **Qué es:** cada una con su disparador y su terreno. odd-ws revisa con su triaje y el sí del usuario, y es dueña del dominio. El RDD entra solo por su `review_due` (alto riesgo) o si el usuario lo pide, y es la mirada de afuera en las cuatro lentes. odd-ws no lanza START por su cuenta. Si el RDD toca el mismo candidato, corre después de que odd-ws cierra, con las Specs del ticket como `--request-context` (para eso existe), y sus hallazgos van a `consolidado.md` en una sección aparte, «RDD (otra mirada)», sin contar en el rendimiento ni cambiar el estado del recibo. Si el usuario corrige algo de ahí, es el rechequeo de siempre.
- **Costo:** el RDD solo en `high`: CI, shell y lo que el agente escala. Sin medir; es `sonnet`, sin herramientas y sobre el parche, así que una lente debería costar bastante menos que una corrida de diseño de odd-ws, pero no hay un solo dato. Ojo: con el stop hook de la `4.2.0`, hasta actualizar a la 5, el recordatorio puede salir con cualquier candidato nuevo.
- **Duplicados:** algunos, en corrección y legibilidad; la sección aparte los deja a la vista sin votar, como los conflictos de hoy.
- **Fricción:** dos preguntas solo en los candidatos de alto riesgo. Una sesión sin terminal revisa sin preguntar: un loop programado paga el RDD sin aviso.
- **Atrapa:** el RDD, pruebas, resiliencia, seguridad y CI; odd-ws, hermano, consumidores, dinero, reglas de capa y contrato entre capas.
- **Fallas:** dos stop hooks al cerrar el turno (el de odd-ws puede bloquear, el de gentle-ai recuerda), y la continuación que pide el `Stop` de otro plugin después del nuestro no la revisa `revisar_turno` (diseno:652); dos registros de revisión con bases distintas; y los linajes trabados del RDD.
- **Cambia:** el ítem `rdd` deja de proponer apagarlo: encendido o apagado son OK en `completo`, con una línea que dice cuál es cuál, y `--arreglar rdd` queda para quien lo pida. Se reescriben D3, la sección de la plantilla (plantilla:128-138), el README y `uso`; `revisar` suma la sección del consolidado; tests del doctor. El bootstrap no cambia.

### D. Otras

- **D1. La lente que falta, dentro de odd-ws.** A, más una lente de pruebas en odd-ws, canjeando la tercera corrida de diseño de `completo` como ya propone `calidad-de-revision.md` (§2.2). Con herramientas y con el dominio, sin un segundo ciclo ni otra pregunta; pero no es una mirada de afuera: es la misma instancia con otro foco, y es una plantilla más que mantener.
- **D2. El deslinde por commit.** Lo de alto riesgo (CI, shell) va en su propio commit y lo revisa el RDD con `--base-ref --committed-only`; lo de capa, odd-ws. El RDD no deja elegir rutas dentro de un candidato, así que solo sirve donde el agente commitea, la instancia o un repo propio, y no en los repos del equipo, donde el commit es del usuario.
- **D3. Elegir por instancia, como hoy.** `completo` es la revisión de odd-ws y `controles`, la de gentle-ai (I62). C sería la tercera forma sin una clave nueva.

| Opción | Tokens | Duplicados | Preguntas | Lo que gana | Riesgo principal |
|---|---|---|---|---|---|
| A | 0 | ninguno | 1 | honestidad | sigue sin pruebas ni seguridad de afuera |
| B (I80) | odd-ws + RDD por repo, siempre | bajos | 2 por repo | el dominio como texto | recibos que se invalidan entre sí; presupuesto; la premisa de D3 intacta |
| C (I63) | odd-ws + RDD solo en `high` | algunos, a la vista | 2 solo en `high` | las cuatro lentes donde odd-ws no mira | loops sin terminal; dos stop hooks |
| D1 | el de hoy, con canje | ninguno | 1 | pruebas con dominio | no es una mirada de afuera |
| D2 | RDD por commit de alto riesgo | ninguno | 2 en esos commits | CI y shell baratos | no sirve en los repos del equipo |

## 6. Recomendación

C, después de medir, con A como paso inmediato. No B como cadena: suma las dos revisiones siempre, pone a las dos «una sola corrección» a reabrirse entre sí y no cambia la premisa de D3, porque el dominio le llega al revisor como texto y sin herramientas. De la I80 se queda el orden (odd-ws primero) y lo barato: las Specs del ticket como `--request-context`.

1. **Ahora, sin cambiar comportamiento (A):** D3, la ayuda del doctor, el README, `uso` y la plantilla dicen lo que cubre el apagado y que el RDD automático entra solo en `high` desde la `4.1.0`. Aparte, el comando de instalación de la ayuda del doctor, que no llega a la 5.
2. **Medir lo que piden la I63 y la I80, en uso real:** una instancia sintética con dos repos y de 3 a 5 candidatos, al menos uno `high` (CI) y uno de datos. Por candidato: tokens y minutos de cada revisión, hallazgos únicos de cada lado, duplicados, falsos positivos y preguntas. Como un clon no puede prender el RDD, hace falta el global en `on` durante la prueba, o los datos de quien ya lo usa encendido.
3. **Decidir con esos datos:** si el RDD aporta hallazgos propios en sus lentes a un costo chico, C pasa a ser el comportamiento de `completo`. Si no, A más D1.

## 7. Lo que decide el autor

1. **¿D3 queda como el default de `completo` mientras se mide?** Propuesta: sí, con el texto honesto del paso 1.
2. **¿Quién mide y con qué interruptor?** Con el global en `off`, ningún clon puede prenderlo. Propuesta: una prueba acotada en una sola sentada, con el global en `on` que prendes y apagas tú a mano (odd-ws nunca lo toca), o pedirle los datos a Maik, que lo usa encendido.
3. **¿Convivir sería el comportamiento de `completo` o una tercera opción?** Propuesta: el de `completo`, sin clave nueva; el doctor deja de proponer el apagado, y `--arreglar rdd` queda para quien lo pida.
4. **¿Qué hace un hallazgo del RDD con el recibo de odd-ws?** Propuesta: va en su sección del consolidado y no cambia el estado; si lo corriges, es el rechequeo de siempre.
5. **¿Qué le pasa odd-ws al RDD?** Propuesta: solo las Specs del ticket como `--request-context`; ni las skills de capa ni los criterios, por el presupuesto de la lente, por R11 y porque la lente los lee como intención.
6. **¿El doctor mira también los repos de código?** Propuesta: sí, de solo lectura, una línea por repo declarado con su estado, para que el OK diga dónde está apagado.
