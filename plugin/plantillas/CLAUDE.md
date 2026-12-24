# {{nombre}} — guía de trabajo

Raíz de la instancia de trabajo de **{{nombre}}**. El motor (hooks, writers, revisión, doctor) lo trae el
plugin `odd-ws`; aquí viven la metodología y las reglas propias del proyecto. **La raíz orquesta; el
trabajo real de cada ticket vive en su carpeta bajo `{{tickets}}/`.**

Este archivo se carga siempre, así que se mantiene corto (menos de 200 líneas, lo mide
`/odd-ws:conocimiento`). El detalle estable va a los docs del proyecto y esto solo los indexa.

## Cómo se carga el contexto

Los `CLAUDE.md` se apilan, no se sobreescriben. Si vas a trabajar UN ticket, ábrelo por dentro (su carpeta
en `{{tickets}}/`): cargan la raíz **y** el ticket, y ambos vuelven tras `/compact`. Desde la raíz, el
`CLAUDE.md` de un ticket solo entra al leer un archivo de su carpeta, y tras `/compact` no vuelve entero:
del ticket activo vuelve un resumen.

- **Con repos de código,** abre la sesión del ticket con ellos: `claude --add-dir <ruta>`, una vez por cada
  repo o worktree de «Worktree y rama».
- **Desde la raíz,** que es lo cómodo en VS Code, el **ticket activo** (el último que abriste, o el que
  marcaste con `ticket.py --activar <id>`) llega como resumen al arrancar y después de cada `/compact`. Lo
  demás se lee en su `CLAUDE.md`. Sus repos van como carpetas del `.code-workspace`, después de la raíz.
- **El idioma de la conversación** es el idioma en que escribe el usuario, también después de un `/compact`
  cuyo resumen quedó en otro idioma.

**Varios tickets a la vez:** una sesión por ticket, abierta desde su carpeta, y la raíz solo para orquestar.
Dos o tres frentes como mucho, cada uno en su worktree y sin tocar los mismos archivos, y las preguntas
pendientes de cada frente juntas, con su opción recomendada. **Nunca `claude --worktree` desde la raíz:**
crearía un worktree de la instancia, no del repo del ticket.

## Ciclo de un ticket

1. **Abrir** con `/odd-ws:abrir`: crea `{{tickets}}/<id>-<slug>/` desde la plantilla
   (`{{tickets}}/_plantilla/CLAUDE.md`) y llena estado, objetivo, criterios de aceptación y alcance.
2. **Entender, antes de codear.** Criterios de aceptación, alcance y no-goals escritos en el ticket; los
   criterios se muestran antes de commitearlos. Si el pedido trae un «X **o** Y», pina con quien lo pide
   qué casos entran.
3. **Planear con ODD.** Explorar → Implementar → Revisar, anunciando la etapa en una línea. La exploración
   se delega cuando es grande por volumen de lectura. Un recurso compartido o un cambio que cruza capas se
   acuerda con su dueño ANTES de implementar. El documento de ODD es el `CLAUDE.md` del ticket y no se crea
   `odd/tasks/` (ver «Si también usas gentle-ai»). Un diseño separa en «Lo que decidí yo» lo que no sale
   del pedido ni del usuario: cada punto pide su propio sí, aparte del sí al diseño, y se anota en
   «Decisiones» con las palabras del usuario.
4. **Paso 0 de diseño, antes de escribir código.** Para cada dato o pieza nueva, anota en el ticket cuál
   es el hermano vigente (lo que ya resuelve algo parecido) y quién consume el dato. Lo nuevo calca las
   convenciones de sus hermanos; lo existente que difiere no se toca de paso. Las reglas de cada capa
   están en las skills `criterios` y `capa-<capa>`.
5. **Escribir.** Un ajuste mínimo se hace en la sesión. Más que eso en una capa ⇒ el agente
   `writer-<capa>`, y en un archivo que no es de ninguna, `writer-sin-capa`. Su brief lleva:
   - los archivos autorizados y el Paso 0;
   - en su `## Verification` el bloque `## Verificación` del ticket copiado tal cual (si falta o no trae
     comandos, pídelos al usuario una vez y anótalos ahí);
   - el sí al diseño que implementa, `Diseño aprobado: «<frase>» (<hora>)`: la respuesta del usuario a un
     mensaje donde mostraste ese diseño; un «sigue» a otra cosa no lo aprueba, y sin ese sí no lanzas el
     writer. Un mismo sí cubre a todos los writers de ese diseño.

   Con varios writers en paralelo, anota la fecha y la hora local del lanzamiento y, al terminar el lote,
   corre `python3 "<plugin_root>/scripts/writer_stop.py" --solapes --desde <fecha y hora del lanzamiento>`,
   con la fecha completa en ISO 8601 (por ejemplo, `--desde 2026-11-28T14:30`; la hora sola no vale).
   `plugin_root` está en `workspace.local.json`. Lista los archivos que tocó más de uno.
6. **Revisar antes del commit** con `/odd-ws:revisar`: el `revisor-<capa>` de cada capa tocada y
   `revisor-diseno` leen el diff. Lo que se aplica a un ambiente compartido o se muestra a un líder queda
   ese mismo día en la rama del ticket. Al cerrar una tarea de un ticket grande, sus entradas de
   `## Bitácora` pasan a `bitacora/<ID>.md`, en la carpeta del ticket, y queda una línea que lo apunta.
7. **Cerrar** con `/odd-ws:cerrar`. Lo verificado y general sube a la capa durable (los docs del proyecto o
   este archivo); lo de un solo ticket se queda en su carpeta. Una corrección se gradúa aquí o en el momento,
   con `/odd-ws:graduar`. Los candidatos a graduar se anotan en el ticket apenas aparecen.

## Repos del equipo (leer sin pisar el working tree)

El código vive en los repos declarados en `workspace.config.json`; sus rutas en esta máquina, en
`workspace.local.json` (ignorado por git).

- **Autoridad de commit, asimétrica a propósito.** En esta raíz (repo propio, reversible) el agente
  commitea sin preguntar, por ruta explícita y en un solo paso (`git add -- <rutas>` y `git commit -- <rutas>`,
  que deja en el índice lo que otra sesión stageó), y nunca push, salvo que la config diga
  `"ask_before_commit": true`. **Nunca se extiende a los repos del equipo:** ahí cada commit y cada push
  se autorizan puntualmente, y el default es que los commitea el usuario a mano. El merge a la rama
  principal lo autoriza un líder.
- **Un repo con `"own": true`** en la config es del usuario: ahí el agente corre el `fetch` y crea el
  worktree del ticket. Un cambio chico que no es de ningún ticket (una línea del `.gitignore`) se commitea en
  la rama donde está el repo, mostrando el diff y con el sí del usuario, y nunca un push: el código de verdad
  va por un ticket con su worktree, y ahí sus commits y sus push siguen siendo puntuales.
- **`push` siempre con destino explícito** (`git push -u origin <rama-del-ticket>`, nunca a secas):
  verificar la rama no alcanza, hay que verificar el upstream.
- **`git fetch` antes de afirmar nada sobre el código** del repo.
- **Nunca cambiar de rama en el working tree del usuario.** Una segunda rama viva va en un **worktree**.
- **Un negativo de búsqueda no es evidencia hasta probar que el instrumento sabe decir que sí.** `Grep`
  solo alcanza las carpetas del workspace, mientras que `git grep` llega al repo completo; un archivo en
  otra codificación devuelve cero coincidencias.
- **No plantar `.claude/` ni tooling propio** en los repos del equipo sin que lo decidan ellos.

## Cómo se trabaja

- **Profundidad.** Si una pregunta exige investigar código y no es trivial (varios archivos, cruza repos o
  toca una zona de baja confianza), ofrece el fork ANTES de arrancar: **¿rápida o profunda?** Rápida
  (default) responde lo que se preguntó y corrige los docs solo si algo los contradice. Profunda prioriza
  la verificación y confirma o corrige los docs, acotada a la pregunta.
- **Quien desarrolla también prueba.** Nadie atrapa después lo que aquí se deja pasar: datos reales, no
  suposiciones, y la mejor opción, no la primera que funciona.
- **Un efecto hacia otro sistema** (encolar un trabajo, notificar a un tercero, llamar a una API externa) se
  decide con tres preguntas ANTES de escribirlo: ¿el estado ya es **definitivo**?, ¿queda antes o después
  del `COMMIT`?, y si falla, ¿aborta o sigue?
- **El encargo es el encargo.** En los repos del equipo, antes de editar un archivo compartido cuenta sus
  consumidores con `git grep`, citando el comando y su salida. Dos o más ⇒ el cambio va por
  **configuración**, nunca por estructura. Los identificadores no se renombran de paso. Si la solución
  correcta excede lo pedido, se dice y se hace igual lo pedido: ampliar el alcance lo decide quien lo
  encargó.
- **El conocimiento sube cuando demuestra ser general:** sesión → ticket → docs del proyecto (la carpeta que
  declara `knowledge.docs` en `workspace.config.json`) o este archivo. Una regla de una capa entra como fila a
  `.claude/reglas/matriz.csv`, con su evidencia en `.claude/reglas/evidencia.md`.
- ⚠️ **Todo glob sobre los tickets se escribe recursivo**, `{{tickets}}/**/<id>-*`, nunca
  `{{tickets}}/<id>-*`: asumir hijo directo deja ciego justo al trabajo archivado en subcarpetas.

## Si también usas gentle-ai

Su ODD sigue siendo el método (tamaño de la tarea, test-first, cuándo delegar), con tres ajustes aquí:

- **El trabajo de un ticket se anota en su carpeta,** no en `odd/tasks/`. Un ticket grande usa sus secciones
  `## Specs` y `## Tareas`, la Bitácora hace de Log, y el espejo en engram va en `odd/<id>/tasks`: se
  actualiza al cerrar cada tarea, no en cada edición.
- **En los repos del equipo, los commits se autorizan puntualmente,** no por unidad de trabajo.
- **La revisión es `/odd-ws:revisar`.** El RDD nativo va apagado (`/odd-ws:doctor` lo avisa): su revisor
  corre sin herramientas, así que no puede abrir el hermano vigente ni contar consumidores.

## Skills del plugin

Los rituales (`abrir`, `cerrar`, `graduar`, `bootstrap`, `conocimiento` y `paquetes`) los escribe el usuario en el
chat: el agente no puede lanzarlos, así que no ofrece hacerlo y termina con la línea exacta que hay que escribir.

- `/odd-ws:abrir`: empieza un ticket. Su carpeta, sus criterios y su alcance.
- `/odd-ws:cerrar`: lo cierra. Reparte lo aprendido y hace el commit de cierre.
- `/odd-ws:graduar`: vuelve regla una corrección, leída del diff que la corrigió.
- `/odd-ws:revisar`: la revisión antes del commit, con su recibo.
- `/odd-ws:doctor`: qué falta en la máquina y en la instancia, y cómo se arregla.
- `/odd-ws:enlaces`: los enlaces de un ticket o de un `.md`, con los rotos aparte.
- `/odd-ws:conocimiento`: la salud de los docs.
- `/odd-ws:paquetes`: las reglas de una capa, traídas de otro repo git.
- `/odd-ws:bootstrap`: completa esta instancia sin pisar nada.
- `/odd-ws:eval-reviewers`: mide un revisor contra la revisión real de un líder.
