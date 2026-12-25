# Codex y gentle-shell, probados de verdad (R68)

**Objetivo:** que lo que dicen los docs de Codex y gentle-shell sea cierto, y que el chequeo no le cargue al agente el código de otra persona. **Rama:** `feat/v060`, sobre la `0.59.0`. **Entrega:** la `0.60.0`. **Pruebas:** `python tools/suites.py`.

## Specs

Salen de la segunda ronda de uso real (2026-12-24): 73 afirmaciones de los docs comprobadas en Codex 0.144.0 y 0.177.4, gentle-shell 4.8.0 y Pi 1.5.2, y 51 sesiones con un merge de por medio.

- **S1.** Después de actualizar en Codex 0.177, los siete hooks fallan con «plugin contents changed; hook approval required», la herramienta pasa y el doctor dice OK. El doctor tiene que decirlo.
- **S2.** En Codex, `$graduar`, `$bootstrap` y `$doctor` no cargan la skill: el nombre es `$odd-ws:graduar`. Los docs y los mensajes de los hooks usan el nombre de cada CLI.
- **S3.** En Codex 0.144, `apply_patch <<'EOF'` por la shell escribe en una capa y nada lo frena.
- **S4.** Si el agente resuelve un conflicto, el chequeo de cada edición bloquea por las líneas de la otra rama y el agente las cambia (4 de 5). Las líneas que llegan en un commit de antes del turno no cuentan; las propias, sí.
- **S5.** Los docs dicen quién frena primero en gentle-shell (`Gentle AI safety policy`), qué mensaje sale sin Python en Codex y en Pi, y qué no ve ningún hook (`write_stdin`).
- **S6.** Ninguna suite escribe en la carpeta del usuario, y el corredor lo comprueba.
- **S7.** En Windows, ningún programa sale de la carpeta de la sesión.
- **S8.** Al actualizar una instancia real, nada queda apagado sin que se diga: un repo registrado donde Claude Code no tiene odd-ws encendido, y el commit en un worktree de la instancia.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S7: `codex.version`, `codex-hooks`, `cmd.exe` con su ruta | en línea | hecha, en el commit de la versión |
| T2 | S2, S5: docs y nombres por CLI | en línea | hecha, en el commit de la versión |
| T3 | S3: `apply_patch` por la shell | en línea | hecha, en el commit de la versión |
| T4 | S4: `_llegadas` y `_del_cambio` | en línea | hecha, en el commit de la versión |
| T5 | S6: una casa vacía por suite | en línea | hecha, en el commit de la versión |
| T6 | S7: `rutas.programa` | en línea | hecha, en el commit de la versión |
| T7 | S8: los repos sin encender y el worktree de la instancia | en línea | hecha, en el commit de la versión |

## Log

- **L1** (2026-12-24, el autor): «podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo, el proyecto lo idea es que no nos quedemos sin hacer nada».
- **L2, S1:** se descartó preguntarle a `codex app-server`: contesta `trustStatus` en menos de 1 s, pero escribe en la carpeta de Codex y clona su marketplace. En su lugar, el inicio de la sesión anota con qué versión corrió.
- **L3, S4:** se eligió por fecha del commit y no por autor. Se probaron cinco variantes; el porqué está en `Doc/diseno.md`, «Lo que llegó en un commit de antes no es del turno».
- **L4, S6:** la primera búsqueda de fugas dio cero y estaba ciega: usó una sola carpeta para todas las suites, y la lista ya existía. Con una carpeta vacía por suite salieron dos.
- **L5, sin hacer:** en Pi, la pregunta de confirmación sale con «Yes» marcado. Es como Pi muestra todas las suyas.
- **L6, el verificador con los CLI de verdad** (2026-12-25): S3 a S7 cumplían; S1 y S2 no. Toda instancia nueva con Codex terminaba en «Casi listo», actualizar Claude Code antes que Codex daba un aviso falso y dos textos nombraban el comando de otro CLI. Corregidos. En los merges: 24 de 24 casos y 43 de 43 más; la `0.59.0` falla 17 y 24.
- **L7, actualizar las tres instancias del autor** (sobre copias): siguen gobernando en su raíz, sus tickets y sus repos. De ahí sale S8.
- **L8, para la `0.61.0`:** `carga-entera` mira también los tickets cerrados; `rdd` sale repetido por instancia y por repo; `ticket.py --activar` desde un worktree de la instancia cambia el ticket de la de afuera; y el inicio del turno se pasa del plazo en una instancia con decenas de worktrees.
