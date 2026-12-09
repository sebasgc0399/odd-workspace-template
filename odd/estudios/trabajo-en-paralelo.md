# Estudio: varios tickets a la vez

Fecha: 2026-12-08. Pedido del autor: «Aprovechemos esta problemática para que la analicemos bien para ideas para nuestro proyecto y lo podamos extrapolar y mejorar y también esa experiencia a nuestros usuarios».

## La pregunta

Un usuario quiere avanzar varias cosas a la vez con odd-ws: una sesión de Claude Code por ticket, cada ticket con su worktree y su rama, dos o tres sesiones abiertas sobre la misma instancia. ¿Qué de odd-ws ya sirve para eso, qué se rompe y qué conviene cambiar?

## De dónde sale la evidencia

1. **Un mapa del código** (la `0.36.0`, solo lectura): cada lugar donde odd-ws supone un solo ticket o una sola sesión, con su ruta y su línea.
2. **Una noche de trabajo en paralelo sobre el propio odd-ws** (2026-12-08): seis versiones a la vez, cada una en su worktree, hasta siete agentes, una sesión aparte como auditora y el autor contestando las decisiones de producto.
3. **Un ticket grande en una prueba de uso real** (un proyecto propio con React y Firebase, odd-ws `0.34.0`): 23 horas, 10 rondas de revisión, todo en serie.

## Lo que ya sirve

- **El estado de cada sesión ya va por sesión:** las marcas del primer toque, las fotos de los writers, la foto del turno y los últimos hallazgos llevan el `session_id` en la ruta.
- **El triaje, el recibo y el sello** toman la carpeta del ticket de forma explícita, y la base sale de los sellos de ese ticket.
- **Con un worktree por ticket, la compuerta del commit encuentra el recibo correcto** por la raíz del worktree.
- **Una sesión abierta desde la carpeta del ticket** carga su `CLAUDE.md` de forma nativa, lo recupera después de `/compact` y no lee la marca del ticket activo. Hoy es la forma segura de trabajar en paralelo, pero nada la explica como tal.
- **Las skills stagean por ruta** (nunca `git add -A`), y el registro de fallas y los disparos se escriben en modo append.

## Lo que se rompe o confunde

| # | Lo que supone | Con dos o tres sesiones | Gravedad |
|---|---|---|---|
| 1 | Un solo ticket activo por instancia (`.claude/estado/ticket-activo`, gana la última escritura) | Abrir o activar el ticket B mueve la marca debajo de la sesión A, sin aviso | Alta |
| 2 | El inicio inyecta el ticket de la marca en toda sesión abierta desde la raíz, también después de `/compact` («el ticket activo de esta instancia es X») | **Se rompe:** después de compactar, las sesiones A y C reciben el resumen de B y el modelo puede seguir con el ticket equivocado | Alta |
| 3 | La revisión del fin del turno mira todos los repos, todos los worktrees y la raíz | La sesión A avisa sobre archivos de capa que la sesión B está editando a medias | Media |
| 4 | Una sola persona commitea en la instancia a la vez: las skills stagean, hacen `git reset` de lo ajeno y commitean todo el índice | **Se rompe:** el `reset` de A le saca a B lo que había stageado; el commit de A puede llevarse lo de B con el mensaje de A, y B ve «nada para commitear» y sigue | Media-alta |
| 5 | Entre tickets, la compuerta del commit desempata con la marca | Con worktrees, anda; dos tickets en el mismo árbol citan el recibo del otro | Baja |
| 6 | El aviso de entregas del inicio lista todo ticket con trabajo sin commitear o sin pushear | Cada sesión nueva reporta los tickets vivos de las otras como pendientes y propone silenciarlos | Baja-media |
| 7 | El aviso de fallas de hooks se muestra una vez, con una marca global | Lo ve la primera sesión que arranca, no la sesión donde pasó | Baja-media |
| 8 | `writer_stop --solapes` lee todas las sesiones | Los writers de otra sesión salen «sin datos» y el comando termina con 1 | Baja-media |
| 9 | El `.code-workspace` de la raíz solo crece | En VS Code, cada sesión ve los worktrees de todos los tickets, y los viejos se acumulan | Baja-media |
| 10 | `graduar` dice «con un ticket activo» sin decir cuál | Una corrección puede ir al ticket de la marca y no al de esta sesión | Baja |
| 11 | Archivos compartidos se leen, modifican y reescriben sin lock (`entregas.json`, el recorte del registro de fallas, la rotación de los disparos, el próximo ID libre de la matriz) | Pérdidas raras; dos cierres en la misma capa pueden elegir el mismo ID (la matriz lo atrapa como duplicado) | Baja |
| 12 | «Ticket activo» quiere decir dos cosas: la marca y todo ticket sin archivar | Confunde al usuario y al modelo | Baja |

**En el perfil `controles`** no hay tickets, así que 1, 2, 5 y 6 no aplican. Pero los hooks solo corren si la sesión está dentro de la instancia: una sesión abierta directo en un worktree de afuera no tiene guards ni reglas. Trabajar en paralelo ahí significa varias sesiones en la raíz, que chocan con 3, 4, 7 y 11.

## Lo que enseñó la noche en paralelo

1. **Superficies de edición separadas, declaradas antes.** Cada unidad paralela tuvo su lista de archivos, y los compartidos (docs, CHANGELOG, roadmap, documentos de las tareas) quedaron a cargo de un solo actor. Ningún choque de escritura en toda la noche.
2. **Las ramas encadenadas piden ponerse al día de forma explícita.** Cuando una versión sumó un arreglo, la siguiente se rebasó y las demás hicieron fast-forward con un stash. Los conflictos cayeron solo en los docs compartidos.
3. **El gate en serie es el cuello de botella.** Cada commit corría todas las suites, unos 50 minutos con la máquina cargada, y los commits hacían fila durante horas. El runner en paralelo (I159) lo bajó a unos 12.
4. **El paralelo carga la máquina.** Suites de varios worktrees, revisores y el antivirus escaneando cada arranque de Python llevaron la CPU al 100 %, con plazos vencidos en los hooks y pruebas inestables.
5. **El límite de uso de la cuenta** saltó con unos siete agentes a la vez; con tres o cuatro no volvió a pasar.
6. **Un reinicio de la sesión cortó dos agentes y un pre-commit.** Los agentes se retomaron desde su transcript y el commit volvió a correr entero. Engram rechazó escrituras después del reinicio y el espejo quedó viejo sin marcarse pendiente.
7. **El humano es el cuello de botella.** Las decisiones fueron preguntas de a una con una opción recomendada, juntas cuando se podía; lo técnico lo decidió el orquestador y quedó anotado en el documento de la tarea.
8. **La pregunta más repetida del autor fue «¿cómo vamos?».** La respondió mejor una tabla con cada frente y su estado.

## Ideas

Ordenadas por lo que destraban. Cada una con el cambio más chico que la entrega.

1. **El ticket activo por sesión** (arregla 1, 2, 5 y 10). Al arrancar o retomar, la sesión guarda su ticket en `.claude/estado/sesiones/<session_id>/ticket`, y lo actualiza cuando abre o activa otro. Después de `/compact`, el inicio inyecta el ticket de esta sesión, dice «de esta sesión» y, si la marca de la instancia cambió, lo avisa en una línea. La compuerta del commit y `graduar` leen primero el de la sesión. Sin ticket guardado, sigue la marca de hoy.
2. **Commits de la instancia por ruta** (arregla 4). `abrir`, el sello de `revisar`, `cerrar`, `graduar` y `paquetes` commitean con `git commit -- <rutas>` en el mismo paso que el `git add`, sin el `git reset` de lo ajeno. Ante un `index.lock`, esperan y reintentan una vez; «nada para commitear» es un aviso, no un «sigue».
3. **El fin del turno, solo lo de esta sesión** (arregla 3). Con un ticket guardado, la revisión del turno mira la raíz y los worktrees de ese ticket; sin ticket, todo, como hoy.
4. **Los avisos del inicio saben de las otras sesiones** (arregla 6 y 7). El aviso de entregas marca «(en otra sesión)» los tickets que otra sesión viva tiene guardados y no propone silenciarlos; cada falla de hook anota su `session_id`, y la sesión donde pasó es la que la ve.
5. **`--solapes` por sesión** (arregla 8): agrupa «sin datos» por sesión y no sale con 1 por writers que son solo de otra.
6. **Una ventana por ticket** (arregla 9). `abrir` escribe un `.code-workspace` en la carpeta del ticket (el ticket primero, después sus worktrees), así cada ventana de VS Code es una sesión de ese ticket con su `CLAUDE.md` nativo; `cerrar` saca el worktree del workspace de la raíz.
7. **Documentar «Varios tickets a la vez»** en `Doc/uso.md` y en la plantilla del `CLAUDE.md` de la raíz: una sesión por ticket desde su carpeta, la raíz solo para orquestar, dos o tres frentes como mucho, decisiones en tandas, superficies que no se pisen y nunca `claude --worktree` desde la raíz (crearía un worktree de la instancia misma).
8. **«¿Cómo vamos?» con un comando.** Un `ticket.py --tablero` que lista los tickets con su estado, su tarea en curso, su última revisión y lo que espera del usuario, para responder esa pregunta sin leer cada ticket.
9. **Un nombre para cada cosa** (arregla 12): «el ticket de esta sesión», «la marca de la instancia» y «los tickets abiertos».
10. **Para `controles`, guards en un worktree de afuera.** Hoy una sesión abierta directo en el worktree corre sin guards. Estudiar si los hooks pueden encontrar la instancia desde un worktree que la config ya conoce.

## Lo que queda abierto

- Si una skill puede leer el `session_id` de la sesión (para pasárselo a un script) o si solo lo ven los hooks. La idea 1 se apoya en los hooks, que sí lo reciben.
- Cuánto ensucia la idea 3 cuando el ticket guardado no tiene «Worktree y rama» todavía.
- Si conviene un lock común para los archivos compartidos (idea 11 del mapa) o alcanza con append y validación, como hoy.

## Decisión del autor

El 2026-12-08, sobre cómo llevarlo al roadmap: «Versión propia tras R43 (Recomendado)», que era «Una versión nueva, la 0.43.0, «Varios tickets a la vez», con las ideas 1 a 7; las ideas 8 a 10 quedan como ideas sueltas. No mueve lo que ya está en curso.» En el roadmap: R46 con I166 a I172 (ideas 1 a 7) e I173 a I175 sueltas (ideas 8 a 10).
