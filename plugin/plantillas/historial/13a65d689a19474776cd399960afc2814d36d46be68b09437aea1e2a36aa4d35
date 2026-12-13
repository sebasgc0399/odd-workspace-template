# <id> — <título corto>

> **Contexto y metodología:** ver `../../CLAUDE.md` (la raíz de la instancia).
> Si abriste este ticket suelto y la raíz no cargó, léela desde esa ruta.
> Un ticket se abre con `/odd-ws:abrir`.

- **Estado:** nuevo | en progreso | en revisión | listo | standby | sin desarrollo
- **Conocimiento:** pendiente | graduado (YYYY-MM-DD) | descartado (YYYY-MM-DD, motivo)
- **Nota de estado:** <opcional: qué falta o quién lo bloquea, en una línea>

> **Los dos campos miden relojes distintos, a propósito.** `Estado` es la ENTREGA del ticket.
> `Conocimiento` es si lo aprendido acá ya subió a los docs del proyecto o a la raíz. Un ticket puede
> estar `graduado` sin haberse entregado: el conocimiento gradúa cuando está **verificado y es
> general**, no cuando el código sale. `descartado` es el tercer desenlace, para cuando el ciclo se
> cierra SIN cosechar nada (un ticket reasignado, por ejemplo). `graduado` y `descartado` exigen la
> sección «Candidatos a graduar» vacía: declararlo y dejar la lista llena es la misma fuga, con permiso.

## Objetivo

<Una frase: qué resuelve este ticket y para quién.>

## Criterios de aceptación

- [ ] <criterio 1>
- [ ] <criterio 2>

## Alcance y no-goals

- **Incluye:** <lo que sí entra>
- **NO incluye (no-goals):** <lo que explícitamente queda fuera; si lo justifica un conteo («N consumidores»), con el comando y su salida>

## Contexto técnico

- Repos y capas afectados: <…>
- Worktree y rama: <ruta del worktree y rama, o «árbol principal»>, `base: <base>`
- Dependencias o bloqueos: <…>
- Paso 0 de diseño: <hermano vigente y consumidor de cada dato nuevo, antes de escribir código>

## Verificación

Los comandos que prueban un cambio de este ticket (typecheck, pruebas, build o lo que use el
proyecto), uno por línea. Cada brief de writer los copia tal cual en su `## Verification`.

- `<comando>`

## Specs

Solo para un ticket grande: el que no cabe en una sesión, espera algo externo o trae entregas separadas.
En uno chico, `/odd-ws:abrir` quita esta sección y la de Tareas. Cada S# cita el pedido tal cual,
numerado y sin resumirlo; lo que no sale de una cita va marcado como supuesto.

- S1: «<el pedido, tal cual>»

## Tareas

Solo para un ticket grande. Una línea por tarea, con sus S#, su ruta (en la sesión o con un writer) y
el commit que la contiene.

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | <qué> | en la sesión | pendiente | |

## Seguimientos

Lo que queda para después, fuera de la tabla de Tareas para no romperla: los hallazgos que una
revisión derivó a otra tarea y los pendientes que aparecen en el camino. Una línea por cosa, con su
destino: una tarea (T#), otro ticket o el backlog. Queda también en un ticket chico.

- <fecha>: <qué> → <destino: T#, otro ticket o el backlog>

## Decisiones

- <fecha> — <decisión tomada> — <por qué>

## Gotchas

- <edge case o cosa no obvia descubierta durante el trabajo>

## Bitácora

Hace de Log de ODD: la primera entrada lleva el pedido tal cual, y después van las correcciones, las
decisiones y lo que sigue. En un ticket grande, al cerrar una tarea, sus entradas pasan a
`bitacora/<ID>.md`, en la carpeta del ticket, y aquí queda en su lugar una sola línea que lo apunta,
`- <ID>: bitacora/<ID>.md`; la del pedido se queda. Así este archivo, que se carga entero, no crece
con cada tarea, y el inicio de la sesión avisa cuando pasa su tope.

- <fecha> — el pedido, tal cual: «<…>»
- <fecha> — <qué se hizo, qué sigue>

## Candidatos a graduar

Conocimiento de este ticket que probablemente es GENERAL (aplica a todo el proyecto, no solo a este
ticket) y debería subir a los docs del proyecto o a la raíz. Anótalo apenas aparece: el cierre lo
gradúa, y un ticket hermano lo ve antes. Si algo es claramente general y urgente, se puede graduar
a mitad de camino sin esperar el cierre.

- <hallazgo general> → <doc destino o la raíz>

## Cierre

Al terminar el ticket, `/odd-ws:cerrar`: triaje de los aprendizajes, graduación de los candidatos a la
capa durable (docs del proyecto o raíz) y commit de cierre. Después, `Estado` y `Conocimiento` se
actualizan.
