# Paridad de hosts (R52)

Objetivo: que lo que funciona en Claude Code funcione igual en Codex y en gentle-shell (Pi), o que el host diga en claro que no lo permite, y que ningún hook lance Python por un alias de WindowsApps. Rama `feat/r52-paridad-de-hosts` desde `591272e` (0.44.0); versión prevista `0.45.0`.
Entrega: un commit por unidad y el de la versión, por la cadena de versiones; pruebas con `tools/suites.py` (Python 3.12 para paridad con el CI).

## Specs

- **S1** (I211; huecos 1 a 6 de L3): **La sesión en Codex y en Pi.** Lo que la R46 hizo por sesión funciona igual en Codex y en Pi: el inicio guarda el ticket de la sesión, `ticket.py --activar`, `--desactivar` y `--activo` usan la sesión, el aviso de entregas marca «(en otra sesión)», el fin del turno mira solo los árboles del ticket, el aviso de cobertura sale una vez por sesión y `writer_stop --solapes` agrupa por sesión. Origen: «tenemos que hacer todo lo que funciona en claude code funcione tambien en los otros CLIs» (L1). Supuesto a verificar antes del código: la línea de comandos lee la sesión de `CODEX_THREAD_ID` y de `PI_SESSION_ID`, y son la misma que reciben los hooks.
- **S2** (I211; huecos 12 y 13): **Los subagentes de Pi.** El shim marca como subagente a todo agente que lanza `subagent_run`, no solo a los writers, para que un comando de red de un subagente pregunte como en Claude Code y en Codex; y le pasa a los hooks que la sesión es hija (`GENTLE_PI_AGENTS_CHILD`), para que un subagente no gaste el aviso de fallas de la sesión principal.
- **S3** (I211; hueco 14): **El costo del orquestador en Codex y en Pi.** `rescatar` mide al orquestador de una revisión también en Codex (su rollout) y en Pi (el JSONL de la sesión), en vez de dejar `null` en `costo.json`.
- **S4** (I211; hueco 16): **La auditoría de lecturas en Codex.** `eval-reviewers` audita lo que leyó un revisor de Codex a partir de sus comandos (`CommandExecution`), en vez de marcarlo «SIN AUDITAR».
- **S5** (I211; hueco 18 y los tres chicos de L3): **El doctor y el arranque en los tres hosts.** Los chequeos del doctor que hoy solo corren para Claude Code tienen su par en Codex y en Pi donde el host lo permite; el inicio de Codex corre también en una sesión bifurcada (`fork`) si Codex la manda; la regla de TMPDIR a TEMP vale también para el bash de Pi en Windows; las skills dicen que en Windows Pi también usa `python`.
- **S6** (I211; huecos 7 a 11, 15 y 17): **Lo que el host no permite, dicho en claro.** Supuesto (el autor pidió «todo»; esto es lo que el host no deja hacer): donde no hay forma (Codex no le pregunta al usuario ni tiene herramienta de lectura, sin precarga de skills, la compuerta del writer en Pi sin gentle-shell, el prompt cifrado de Codex, la memoria en archivos, un hook que no arranca en Codex), `Doc/hooks.md` lo dice en una tabla por host con el porqué, y el doctor no promete lo que el host no da.
- **S7** (I202, la parte chica): **Los hooks sin el alias de WindowsApps.** Ningún hook de los tres hosts ni el pre-commit lanzan Python por un alias de `\Microsoft\WindowsApps\` (`python3`, `python` o `py`), y el doctor avisa cuando `python3` resuelve a uno, con el arreglo. En Claude Code, con un lanzador propio en forma de shell (L5). Origen: «si sumalo» (L2). El despachador de I188 sigue en la R49.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | inline: la sesión del host en un solo lugar (`verificar_capa`), sin la compuerta `HOST_CON_LA_SESION`; `ticket.py`, `entregas`, `revisar_turno` y `writer_stop` la usan; después de la verificación de L4 | pendiente | |
| T2 | S7 | delegada: un writer en el worktree aparte `r52-t2` (rama `feat/r52-t2-interprete`), en paralelo con T1 (superficies distintas; aparte porque el pre-commit prueba el árbol de trabajo y las dos tocan los mismos archivos de pruebas); el lanzador de los tres hosts y del pre-commit, y el aviso del doctor (L5) | en curso | |
| T3 | S2 | inline: el shim de Pi (`plugin/shim/`) y `hosts/pi.py` | pendiente | |
| T4 | S3, S4 | por decidir: `rescatar` y `eval-reviewers`, superficie aparte de T1 | pendiente | |
| T5 | S5 | inline: el doctor, `hooks.codex.json`, la regla de TMPDIR y las skills; después de T1 | pendiente | |
| T6 | S6 | inline: `Doc/hooks.md` y el doctor; al final | pendiente | |
| T7 | todas | inline: los docs y la versión | pendiente | |
| T8 | todas | la auditoría y publicar | pendiente | |

## Log

- **L1** (2026-12-10) El autor, al saber que el ticket por sesión de la R46 es solo de Claude Code: «Entonces que pasa con los otros CLI, tenemos que hacer todo lo que funciona en claude code funcione tambien en los otros CLIs». Ante la recomendación de hacerlo primero, como la `0.45.0`: «Tomare tu recomendacion, pero vamos a parar y retomamos el fin de semana asi que deja todo listo para retomarlo el fin de semana». La cola corre una versión: R48 a R51 pasan a `0.46.0` a `0.49.0`.
- **L2** (2026-12-10) El autor, sobre sumar a la `0.45.0` la parte chica de I202: «Listo, y sobre esto "¿Sumo esa parte a la 0.45.0, junto con la paridad de CLI?", si sumalo». Ese día el alias del Instalador de aplicaciones (`python3.exe` de WindowsApps, que no es un Python) quedó primero en el PATH y los hooks bloquearon casi todo en otra sesión.
- **L3** (2026-12-12) El autor: «Vale vamos a retomar el trabajo de odd-ws trabajemos en paralelo para avanzar pero en que estado nos habiamos quedado?». Inventario de lo que hoy es solo de Claude Code (un explorador, rutas relativas a la raíz):
  1. El inicio guarda el ticket de la sesión: `verificar_capa.py:1215` (`_HOST == HOST_CON_LA_SESION`); Codex y Pi siguen la marca de la instancia.
  2. `ticket.py` por sesión: `ticket.py:158-177, 485-507, 521`, que leen solo `CLAUDE_CODE_SESSION_ID`.
  3. «(en otra sesión)»: `odd_ws/entregas.py:420-422`; `Doc/hooks.md:245`.
  4. El fin del turno limitado al ticket: `revisar_turno.py:159, 261-262`.
  5. El aviso de cobertura una vez por sesión: `verificar_capa.py:820`, desde `ticket.py:559`, `triaje.py:803` y `doctor.py:1374`.
  6. `writer_stop --solapes` por sesión: `writer_stop.py:371, 587-592`.
  7. Un hook que no arranca bloquea en Claude Code (`onFailure: block`) y en el shim de Pi; en Codex pasa (sin verificar si hay opción).
  8. El guard pregunta en Claude Code; en Codex siempre bloquea y en Pi bloquea sin interfaz (`codex.py:17,100-103`).
  9. El hook de la primera lectura: Codex no tiene herramienta de lectura (`Doc/hooks.md:277`).
  10. Skills precargadas: `PRECARGA_SKILLS=False` en Codex y Pi (`codex.py:19`, `pi.py:24`).
  11. La compuerta del writer: en Pi solo con gentle-shell ≥0.87 (`pi.py:44-52`).
  12. La red de un subagente que no es writer pregunta; en Pi no corre, el shim solo nombra writers (`Doc/hooks.md:21, 285`).
  13. El aviso de fallas lo gasta solo la sesión principal; en Pi un subagente lo marca visto (`Doc/hooks.md:227`).
  14. El costo del orquestador en `costo.json`: `null` en Codex y en Pi (`rescatar.py:538-539, 760-761`).
  15. El rescate del prompt del revisor: Codex lo cifra (`revisar/references/hosts.md:18,22`).
  16. La auditoría de lecturas de `eval-reviewers`: «SIN AUDITAR» en Codex (`eval-reviewers/SKILL.md:49`).
  17. El modo de memoria: solo Claude Code lee archivos de memoria (`memorias.py:36`).
  18. Chequeos del doctor solo de Claude Code: `doctor.py:356, 393, 468-469, 889`.
  Los chicos: el matcher de inicio de Codex no trae `fork` (`hooks.codex.json:6` contra `codex.py:21`); la regla de TMPDIR a TEMP solo mira `claude-code` (`guard_comandos.py:2030`); las skills no dicen que Pi en Windows usa `python`.
  Lo que cambia la razón de la R46 («Codex y Pi no saben su sesión en la línea de comandos», L12 de [varios-tickets-a-la-vez](varios-tickets-a-la-vez.md)): Codex inyecta `CODEX_THREAD_ID` en el entorno de sus comandos (openai/codex#10096) y Pi 1.5.2 documenta `PI_SESSION_ID` y `PI_SESSION_FILE` para sus herramientas `bash` y `powershell`. Falta verificar que sean la misma sesión que reciben los hooks.
- **L4** (2026-12-12) Dos estudios en paralelo, solo lectura: (a) si `CODEX_THREAD_ID` y `PI_SESSION_ID` son el `session_id` de los hooks, desde qué versión, qué ve un subagente, el `fork` de Codex y qué hace Codex cuando un hook no arranca; (b) cómo resolvió `security-guidance` 2.0.18 el intérprete sin el alias y qué diseño le sirve a odd-ws en los tres hosts y el pre-commit.
- **L5** (2026-12-12) Estudio (b) y decisión del autor. `security-guidance` 2.0.18 (anthropics/claude-plugins-official#6918) lanza cada hook en forma de shell, `bash "${CLAUDE_PLUGIN_ROOT}/hooks/sg-python.sh" <hook>.py`, y recuerda un día el intérprete real, pero arranca el alias una vez por día para pedirle `sys.executable`. Para odd-ws, el intérprete real se resuelve sin arrancar nada: (1) cada aparición del nombre del host en el PATH (`python3`; `python` en Codex y Pi en Windows), en orden, saltando las que están bajo `\Microsoft\WindowsApps\` o llevan la etiqueta APPEXECLINK (`0x8000001B`); (2) si no queda ninguna, el `%LOCALAPPDATA%\Python\bin\<nombre>.exe.__target__` del Python install manager; (3) si tampoco, un mensaje a stderr y salida 1. Por host: Pi resuelve en el shim una vez por sesión en Windows (`pythonDe`, `nucleo.ts:103-104,155`); Codex apunta `commandWindows` a un `.cmd` que hace el mismo recorrido (Codex corre `%COMSPEC% /C`); el pre-commit salta las rutas de WindowsApps antes de probar cada candidato; Claude Code no tiene un comando por sistema en `hooks.json` y la forma exec exige un `.exe` real en Windows, así que pasa a forma de shell con un lanzador (en POSIX, solo `exec python3`), que en Windows corre en Git Bash. El doctor revisa el alias antes de arrancar nada (hoy arranca `python3` hasta 9 veces por corrida): AVISO si es un alias y queda otro intérprete, FALTA si no queda ninguno. El autor, ante «Lanzador propio (recomendado)» y «Dejar `python3` como está»: «Si vamos con la 1». En la misma tanda, I164 de la R48 queda solo como instrucción, sin hook: «Si vamos con la 1».
