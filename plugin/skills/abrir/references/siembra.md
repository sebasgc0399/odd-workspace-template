# El ticket de siembra: las reglas que un repo ya tiene escritas

Detalle del paso 7 del `SKILL.md` de `/odd-ws:abrir`. Un ticket de siembra no cambia código: lee las reglas que un repo ya tiene escritas, las propone una por una con su ubicación, la persona dice cuáles siguen vigentes y `/odd-ws:cerrar` gradúa esas. Sin la receta, cada siembra se improvisa: en una prueba real entraron a la matriz reglas de una metodología que el usuario ya no seguía, la única evidencia de cada regla era la línea copiada y, al cerrar, el `CLAUDE.md` del repo seguía diciendo lo viejo.

## Cuándo

- **El primer ticket,** si un repo de la instancia ya tiene reglas escritas. Va antes del ticket de mapa.
- **Otra vez cuando un repo suma reglas escritas** fuera de la instancia, por ejemplo una guía de estilo nueva. La bitácora de la siembra anterior dice qué ya se vio.
- **No en un repo sin reglas escritas:** no hay qué sembrar. Las reglas nacen al cerrar tickets, con `/odd-ws:cerrar memorias` y con `/odd-ws:paquetes`.

## Al abrirlo

- **Objetivo:** las reglas escritas de cada repo, una por una, con su ubicación y el sí de la persona.
- **Alcance:** la bitácora y «Candidatos a graduar» del ticket, en la instancia. El ticket no escribe en los repos de código: el `CLAUDE.md` del repo se propone al cerrar (abajo).
- **Worktree (paso 6):** no hace falta, porque el ticket solo lee. Anota «no aplica: solo lectura» en «Worktree y rama».
- **Paso 0:** no aplica, porque el ticket no escribe código. Anótalo así en «Contexto técnico».

## La ubicación de una regla

Es `<repo>:<ruta>@<hash>:<ini>-<fin>`, la forma de `desviaciones.csv`: el nombre del repo en `workspace.config.json`, la ruta relativa al repo, el commit y las líneas, desde 1.

- **El commit** es la punta de la rama de integración del repo, la `<base>` del paso 6: `git -C <repo> rev-parse --short <base>`. Una regla que solo vive en otra rama todavía no es del repo. Si el `origin` puede estar atrasado, en un repo del equipo el `fetch` lo corre el usuario, como en el paso 6.
- **Las líneas** se leen en ese commit, no en el árbol, que puede tener cambios sin commitear u otra rama: `git -C <repo> grep -n -e '' <hash> -- <ruta>` da cada línea con su número.
- **No es el `origen` de la fila.** `matriz.py` acepta `<ruta>@<hash>:<ini>-<fin>` con la ruta relativa a la instancia y rechaza un `:` en la ruta, así que `<repo>:` no entra; y sin el repo, `CLAUDE.md@<hash>:3-5` se lee como el `CLAUDE.md` de la instancia. Por eso la ubicación va a la bitácora del ticket, la fila cita esa línea de la bitácora y la evidencia cita la ubicación.

## El explorador

Un explorador de solo lectura por repo. `git ls-files`, `git rev-parse` y `git grep` no cambian nada, así que vale también en un repo del equipo. Su brief:

1. **Las fuentes,** de `git -C <repo> ls-files`, solo las que pueden traer reglas:
   - el `CLAUDE.md` del repo, el de la raíz y los de sus carpetas, y su `AGENTS.md` si lo tiene;
   - una carpeta de gotchas, por su nombre (`gotchas`, `pitfalls`, `lecciones`);
   - sus docs de cómo se trabaja: `CONTRIBUTING`, la guía de estilo, las decisiones de arquitectura y la parte del `README` que dice cómo se escribe el código;
   - sus propios agentes y skills: `.claude/agents/`, `.claude/skills/` y `.claude/commands/`.

   El código, el changelog, la referencia de una API y lo generado no se leen. Un doc cuyo nombre no dice si trae reglas se abre solo para decidirlo.
2. **Los candidatos, uno por uno.** Es candidato lo que dice cómo se escribe o se revisa algo (siempre, nunca, en vez de). Un hecho, como cómo funciona algo o dónde vive, no lo es: se encuentra buscando. Si una línea trae dos reglas, son dos candidatos. Cada uno lleva la regla en una frase, sin copiar el párrafo ni nombres de personas; su ubicación; y la capa que toca si se ve, «transversal», o «de metodología» si habla de cómo se trabaja y no de una capa.
3. **Lo que ya está.** Una regla con fila en `.claude/reglas/matriz.csv`, o que repite una skill de capa de la instancia, sale con su ID y no como candidata. La misma regla escrita en dos fuentes es un candidato con las dos ubicaciones.
4. **Las señales de que es vieja,** sin decidir: el doc la marca como obsoleta; nombra una herramienta, una carpeta o un paso que `git ls-files` ya no muestra; o el código no la cumple, con la búsqueda que lo muestra (`git -C <repo> grep -n <patrón> <hash>`) y un control positivo, una búsqueda igual que sí encuentra algo que existe. **No** la fecha del último commit del doc: uno recién tocado puede seguir trayendo reglas viejas.
5. **Lo que devuelve:** las fuentes leídas, las saltadas con su porqué y los candidatos numerados, con su ubicación, su capa y sus señales. Propone, no elige: no descarta un candidato por sus señales ni reescribe una regla vieja a como debería ser.

## La persona confirma

- **Una sola lista y una sola pregunta.** Todos los candidatos de todos los repos van juntos, numerados, cada uno con su ubicación y sus señales, y una pregunta para todos a la vez: cuáles siguen vigentes y cuáles vienen de una forma de trabajar vieja. La persona responde por número, por ejemplo «vigentes: 1 a 4 y 7; viejas: 5 y 6».
- **Una vieja se descarta con su porqué,** el que da la persona. Si no lo dio, pídelo.
- **Lo que la persona no sabe** queda como pregunta para quien manda en el proyecto, en «Alcance», como las preguntas por fijar del paso 3. Ese candidato no entra hasta tener respuesta.
- **Nada se inventa.** No hay candidato sin ubicación, y una regla no se completa ni se pone al día por tu cuenta. Si la persona dice cómo es hoy lo que una regla vieja decía, eso es una decisión suya: va a `## Decisiones`, con la fecha.

## Lo que queda en el ticket

Con el sí, en `<ticket>/CLAUDE.md`:

- **La bitácora:** la respuesta de la persona tal cual y, después, una entrada por regla, en una sola línea: «sembrada: <la regla> (`<ubicación>`)» para una vigente, y «descartada: <la regla> (`<ubicación>`), <su porqué>» para una vieja. Una línea por regla, porque la fila de la matriz cita esa línea como su `origen`, con el commit de la instancia: `tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>`. Las viejas no van a la matriz, porque un `descarte` es el retiro de una regla que estuvo viva: quedan en la bitácora para que otra siembra no las vuelva a proponer.
- **«Candidatos a graduar»:** una línea por vigente, `- <la regla> (sembrada de <ubicación>) → la matriz, capa <capa>`, o `→ la raíz` si es de metodología. El `destino` de la fila y su porqué no van aquí: los decide `/odd-ws:cerrar`, con las cinco razones de «Por qué no es chequeo» de su `references/matriz.md`.
- **Una última entrada** con lo que falta al cerrar: proponer cómo dejar el `CLAUDE.md` de cada repo sembrado (abajo).
- **El commit,** en la instancia y como en el paso 8.4, por ruta y en un solo comando, sin push y sin el `.code-workspace` del ticket si quedó sin trackear. En macOS, Linux, WSL o Git Bash: `git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] && git commit -m "chore(<id>): siembra de las reglas escritas" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace']`. **Windows, en PowerShell**, que no acepta `&&`: `git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace']; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): siembra de las reglas escritas" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] }`. Así la bitácora tiene un hash cuando `cerrar` la cite.

## La evidencia

Una regla sembrada no trae medición: su evidencia es la línea donde estaba escrita. Al graduarla, `cerrar` la anota en `.claude/reglas/evidencia.md` con su ID, una sola vez, como pide «La evidencia» de su `references/matriz.md`: «<ID>: sembrada de `<repo>:<ruta>@<hash>:<ini>-<fin>`». Dicho así, quien lea la matriz sabe que nadie la midió. Si el explorador mostró algo más, como la búsqueda de que el código la cumple con su control positivo, va en la misma entrada. Una vieja no lleva evidencia.

## Al cerrar: el `CLAUDE.md` del repo

Después de graduar, el `CLAUDE.md` del repo sigue diciendo lo mismo: las reglas viejas, y las graduadas en dos lugares. En la propuesta del paso 4 de `/odd-ws:cerrar` va, por cada repo sembrado, cómo dejarlo, con el texto exacto:

- **Las viejas:** quitarlas, o marcarlas como de una forma de trabajar que ya no se usa.
- **Las graduadas:** dejarlas, o cambiarlas por un puntero a la instancia, donde viven ahora. En un repo del equipo, el `CLAUDE.md` también lo leen tus compañeros, y un puntero a una instancia que no tienen los deja sin las reglas: ahí propón solo lo de las viejas, salvo que la persona diga otra cosa.

Nada se escribe en el repo sin el sí. El `CLAUDE.md` de un repo no es un destino de `cerrar` («Un doc de un repo no es un destino», en su `references/entrega.md`): queda en la bitácora como un pendiente de la entrega, nunca como graduado. En un repo del equipo el agente no escribe: le das al usuario el texto exacto y lo aplica él. En uno con `"own": true`, con el sí, lo editas tú en una rama, como cualquier cambio del repo, y pasa por `/odd-ws:revisar`.
