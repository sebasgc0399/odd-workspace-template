# Que arranque en un Mac y en Linux, y que salga lo que nadie usa (R69)

**Objetivo:** probar odd-ws con Claude Code, Codex y gentle-shell reales en macOS y Linux, arreglar lo que falle, y quitar lo que en dos meses de uso real nadie usó. **Rama:** `feat/v061`, sobre la `0.60.0`. **Pruebas:** `python tools/suites.py`.

## Specs

- **S1.** Los tres CLI, instalados de verdad en `ubuntu-latest` y `macos-latest`, con un modelo falso: instalar, crear la instancia, frenar un push forzado, la regla al editar, la escritura por la shell, el fin del turno, desde un repo de código, una instancia sin aceptar, sin `python3`, rutas con tildes y otras mayúsculas, y desinstalar.
- **S2.** En macOS, la regla corre al editar aunque la ruta llegue con otras mayúsculas o con las tildes en otra forma.
- **S3.** El doctor dice de qué shell es el Python que mira cuando lo corre Codex, y fuera de Windows no da consejos de Windows.
- **S4.** Los docs dicen lo que pasa sin Python en cada sistema.
- **S5.** Sale lo que nadie usó: `conocimiento.py --claims` y `--cruce` con su motor, la fila `rdd` repetida en `controles` y una función sin llamadas.
- **S6.** Lo que estorbó al actualizar instancias reales: el tope de un ticket ya cerrado, `ticket.py` desde un worktree de la instancia, y el inicio del turno con decenas de worktrees.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1: el arnés y su workflow, a mano y semanal | delegada | hecha |
| T2 | S2 a S4 | delegada, con el macOS del CI | hecha |
| T3 | S5 | delegada, y simplificada en línea | hecha |
| T4 | S6 | en línea | hecha |
| T5 | Cerrar en el roadmap lo que ya tiene respuesta | en línea | hecha |

## Lo que deja de existir

Todo lo que ve quien usa odd-ws. La evidencia es la misma en cada fila: 378 sesiones reales de tres proyectos, y las tres instancias.

| Qué | Dónde se veía | Usos | Qué pasa ahora |
|---|---|---|---|
| `conocimiento.py --claims` | La skill `/odd-ws:conocimiento` | 0. Ninguna instancia tiene `_claims.json` | Sale con 2: la opción no existe |
| `conocimiento.py --cruce` | La misma skill, y una frase de `Doc/uso.md` | 0. Acertaba un 8 % | Igual |
| La cobertura de afirmaciones, y `cobertura_triada` dentro de `_claims.json` | El chequeo normal de `conocimiento.py` | Siempre «no aplica»: nadie tiene el archivo | No sale. Un `_claims.json` se ignora |
| La clave `knowledge.claims` | `workspace.config.json` | 0 | Se acepta y se ignora, con cualquier valor |
| `rol:` en el frontmatter de un doc, y la cuenta de docs sin él | El chequeo normal de `conocimiento.py` | **En uso:** diez docs de una de las tres instancias lo llevan, porque el chequeo contaba los que no. Solo servía al cruce | Se ignora: se puede dejar o borrar |
| La fila `rdd` del doctor en el perfil `controles`, con su aviso | El doctor | Salía siempre, repetida con `rdd-<repo>` y sin forma de callarla | Dice «no aplica» y manda a `rdd-<repo>` |

`config_loader.molde_de` era interna y nadie la llamaba. Lanzar un proceso con plazo no se fue: pasó de `odd_ws/afirmaciones.py` a `odd_ws/procesos.py`.

## Log

- **L1** (2026-12-25, un juez independiente con la evidencia de las dos rondas de uso real): toda la evidencia con CLI de verdad era de una máquina con Windows, y ahí 9 de 73 afirmaciones de los docs eran falsas con las suites en verde. De ahí S1 y S5.
- **L2, S1, con la `0.59.0`:** arranca y frena en los dos sistemas y en los tres CLI. En Linux no falló ningún hook. En macOS, dos fallas: S2 y S3.
- **L3, S5:** `--claims` y `--cruce` no salen ni una vez en 378 sesiones reales, ninguna instancia tiene `_claims.json`, y el cruce acertaba un 8 %. `--claims` además ejecutaba comandos escritos en un archivo de la instancia. La clave `knowledge.claims` se sigue aceptando y se ignora. También salió `rol:` del frontmatter, que solo usaba el cruce.
- **L4, S6:** el inicio del turno mira las carpetas a la vez cuando son más de tres. Con 11, el hook entero pasa de 1,16 a 0,60 s (mediana de 9). El Auditor midió de 1,3 a 0,8. La primera cifra, de 1,1 a 0,4, no contaba el arranque de Python.
- **L5, T5:** se cierran I6, I54, I102, I121, I122, I133, I222, I223 e I240, cada una con su porqué en el [historial](../historial.md). De «Esperando» salen también el lector de `ratchet-handoff/v1` (sin respuesta desde el 16/11) y renombrar `## Tus límites`, que nadie vivió como un problema.
- **L6, S2, segunda vuelta:** era peor de lo que decía L2. Si la carpeta con tildes la creó una app de Mac y el bootstrap corrió con la ruta que Claude Code le da al agente, no corría ninguna regla, tampoco al cerrar el turno. Con el arreglo, los casos pasan en los cuatro CLI (Pi a secas también).
- **Sin cubrir:** el Finder de verdad, la ventana de cada CLI, Codex abierto desde una app, un disco de red, y un archivo (no la carpeta) con tildes creado por una app de Mac.
