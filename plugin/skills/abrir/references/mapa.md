# El ticket de mapa: el molde vigente de cada pieza

Detalle del paso 7 del `SKILL.md` de `/odd-ws:abrir`. Un ticket de mapa no cambia código: llena la tabla `## Moldes` de la skill de una capa (`.claude/skills/capa-<capa>/SKILL.md`) con lo que un repo que ya existe tiene hoy. Sirve sobre todo cuando el repo mezcla patrones viejos y nuevos: sin la tabla, el writer calca el primer hermano que encuentra, aunque sea el viejo, y el revisor lo da por bueno porque coincide con lo que hay.

## Cuándo

- **Antes del primer cambio real** en un repo con código, o después de la siembra si el repo ya tiene reglas escritas.
- **Otra vez cuando el mapa envejece:** un molde que ya no existe, o una variante nueva que el equipo empezó a usar.
- **No en un repo casi vacío:** sin piezas no hay qué medir, y una tabla escrita de antemano es un molde inventado. Las convenciones del primer día salen de `/odd-ws:paquetes`.

## Al abrirlo

- **Objetivo:** el mapa de la capa en ese repo. Si la capa vive en varios repos, cada repo es su propia medición.
- **Alcance:** solo la skill de la capa, en la instancia. El ticket no escribe en los repos de código.
- **Paso 0:** no aplica, porque el ticket no escribe código. Anótalo así en «Contexto técnico».

## El explorador

Un explorador de solo lectura por capa y repo. `git ls-files` y `git log` no cambian nada, así que vale también en un repo del equipo. Su brief:

1. **El inventario.** Los tipos de pieza salen de `git -C <repo> ls-files`: los sufijos de nombre y las carpetas que se repiten (por ejemplo, `*ViewModel.kt` en `app/perfil/viewmodel/`). Un tipo de pieza entra con al menos dos archivos.
2. **Las variantes.** Si en una pieza conviven dos formas (una clase base vieja y una nueva, un helper viejo y uno nuevo), lista las dos.
3. **Las señales para proponer la vigente:**
   - los archivos **agregados** por variante en los últimos meses: `git -C <repo> log --diff-filter=A --since=<fecha> --name-only --format= -- <carpeta>`. Lo que el equipo sigue creando dice qué forma eligió;
   - las marcas explícitas de obsoleto en el código (`@Deprecated`, `[Obsolete]`, `@deprecated`) y lo que digan los docs del repo (su `README`, sus decisiones de arquitectura, su `CLAUDE.md`);
   - **no** la fecha del último commit de cada archivo: los arreglos tocan los archivos viejos, y un archivo viejo recién arreglado parece vigente.
4. **La evidencia de cada celda,** para la bitácora del ticket: la ruta con su commit (`<repo>:<ruta>@<hash>`), los archivos agregados por variante con su cuenta y cada «no hay» con la búsqueda que lo probó y un control positivo, una búsqueda igual que sí encuentra algo que existe.
5. **Lo que devuelve:** la tabla propuesta, una fila por tipo de pieza, con la evidencia aparte. Propone, no elige: si dos variantes no tienen una señal clara, deja las dos para la persona.

## La persona confirma

La persona revisa la propuesta fila por fila: cada «Molde vigente» y cada «No se imita» entran solo con su sí. Lo confirmado va a `## Decisiones` del ticket, con la fecha. Lo que la persona no sabe queda como pregunta para quien manda en el proyecto, y esa fila no entra hasta tener respuesta.

## El resultado

- **La tabla.** El ticket la escribe en `## Moldes` de la skill de la capa, con una línea «Medido en `<repo>@<hash>`» por repo medido, y la commitea en la instancia.
- **Lo que no va en la tabla:**
  - las cuentas de archivos: envejecen rápido y ningún agente las usa al trabajar; quedan en la bitácora;
  - los IDs de las reglas: un ID aparece una sola vez en su destino, y `matriz.py --destinos` falla si se repite;
  - los conectores entre capas, como un endpoint que consume otra capa: son del revisor de diseño o de un doc de dominio. Los de dentro de la capa (la inyección, las rutas, un menú) van en «Lo nuevo se registra en».
- **Un «No se imita» que tiene que frenarse** (no puede volver, o se reporta con severidad) va a «Candidatos a graduar», y se vuelve una fila de la matriz al cerrar con `/odd-ws:cerrar`.
- **Corta.** La skill se carga entera en cada corrida de writer y de revisor de la capa, y el doctor avisa (`carga-entera`) cuando pasa de 17 KiB: una fila por tipo de pieza, sin relato.

## Reemplazar un molde

Lo decide una persona en un ticket, anotado en `## Decisiones`: el molde viejo pasa a «No se imita», en la misma fila, y el nuevo ocupa «Molde vigente». Cuando el mapa entero envejece, se rehace con otro ticket de mapa y una línea «Medido en» nueva.
