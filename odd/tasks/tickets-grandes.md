# Revisar y writers en tickets grandes (R48)

Objetivo: que un ticket grande no deje la medición de una revisión en el historial, no pierda lo que necesita al compactar, no avise entregas falsas al arrancar, numere sus rondas por tarea, no lance un writer sin el diseño aprobado y avise cuando el ticket pasa su tope. Rama `feat/r48-tickets-grandes`, encadenada sobre la R52; versión prevista `0.46.0`.
Entrega: un commit por unidad y el de la versión, por la cadena de versiones; pruebas con `tools/suites.py` (Python 3.12 para paridad con el CI).

## Specs

- **S1** (I160): «**Revisar, la medición fuera del historial.** El pre-commit de la instancia rechaza el material de medición de una revisión (los diffs de `entrada/` y las lecturas de cada revisor) salvo lo que `podar_revision.py --quedan` lista.» Origen: «Tres commits de la instancia sumaron unas 11 mil líneas de diffs del proyecto y lecturas de los revisores; el agente dijo que `cerrar` lo limpiaba, pero borrar después no lo saca del historial, y si la instancia tiene remoto (I155), sale con ella.»
- **S2** (I161): «**Revisar y writers, lo que no se pierde al compactar.** `revisar` guarda la tabla de corridas en la ronda (`corridas/tabla.json`) al lanzarlas, y el ticket lleva un bloque de verificación que cada brief de writer copia.»
- **S3** (I162): «**El inicio, sin avisos falsos de entrega.** El aviso de trabajo sin pushear salta los tickets en `listo`, los de backlog y los que no tienen worktree, ignora las carpetas que genera una herramienta (`.atl/`) y dice «comprobar» en vez de «revisar».» Origen: «Al arrancar avisó trabajo sin pushear en tres tickets ya terminados: lo único sucio era un `.atl/` sin trackear.»
- **S4** (I163): «**Revisar, las rondas por tarea.** Las rondas se numeran por tarea («T5, rechequeo 1»), y el recibo guarda la tarea que cubre.»
- **S5** (I164): «**Writers, el diseño aprobado antes del código.** El brief de un writer cita la aprobación del diseño que implementa (la frase y la hora); sin ella, el writer no arranca.» Solo instrucción, sin hook (L2).
- **S6** (I165): «**El ticket, el tamaño mientras se trabaja.** El hook del inicio, que ya lee el ticket, avisa cuando pasa su tope, y la bitácora de cada tarea cerrada pasa a un archivo aparte.»

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S5 | inline: las plantillas del writer y del brief (`plantillas/writer.md`, `writer-generico.md`, `plantillas/CLAUDE.md`), con sus huellas | hecha (L5) | `866cc76` |
| T2 | S1 | delegada: un writer en el worktree aparte `r48-t2`, en paralelo con T3 (superficies distintas: `pre_commit.py` y sus docs) | en curso | |
| T3 | S3 | delegada: un writer en el worktree aparte `r48-t3`, en paralelo con T2 (superficies distintas: `odd_ws/entregas.py` y sus docs) | hecha (L6) | |
| T4 | S2 | inline o delegada según el tamaño; después de que la T4 de la R52 entre (`revisar/SKILL.md`, `references/hosts.md`, `rescatar.py`) | pendiente | |
| T5 | S4 | después de T4 y de la T4 de la R52 (`rescatar.py`, `recibo.py`) | pendiente | |
| T6 | S6 | después de la T2 de la R52 (`doctor.py`) | pendiente | |
| T7 | todas | inline: los docs y la versión | pendiente | |
| T8 | todas | la auditoría y publicar | pendiente | |

## Log

- **L1** (2026-12-08) El autor ordenó la cola de versiones: «R47 antes de R46 (Recomendado)»; las seis ideas entraron a la R48 con prioridad media. Salen de una prueba de uso real de la `0.34.0` en un proyecto propio (React y Firebase), un ticket grande.
- **L2** (2026-12-12) El autor, sobre I164: «Si vamos con la 1» (solo instrucción, sin hook). El porqué: un hook solo puede ver que la cita está, no que el usuario la dijo, así que suma bloqueos falsos sin más garantía.
- **L3** (2026-12-12) El autor: «Vale, sigue con lo demás en paralelo». La R48 arranca mientras la R52 termina, con lo que no choca con sus writers en curso: T1 (S5), T2 (S1) y T3 (S3). S2, S4 y S6 tocan archivos de las T2 y T4 de la R52 y esperan a que entren. Mapa de solo lectura del 2026-12-09 (a `5b3416f`): `revisar/SKILL.md` está al tope de 17 KiB, así que lo nuevo de S2 y S4 va a `references/`; `entregas.activos()` lo usan cinco consumidores, así que el filtro de S3 va en el aviso del inicio y no en `activos`.
- **L4** (2026-12-12) Lo que decidí yo, sin pregunta al autor porque no cambia el producto:
  - S1: rechaza (la idea dice «rechaza»), con el remedio en el mensaje (`git restore --staged <ruta>`); las bajas pasan, para que el `git rm` de `cerrar` siga funcionando; una carpeta que la poda deja entera se commitea entera.
  - S3: `listo` es la entrega hecha (`cerrar/SKILL.md:101`, `Doc/uso.md:267`) y `nuevo` es el backlog, así que el aviso los salta. Un ticket sin worktree no tiene árbol que mirar, pero si su rama tiene commits sin pushear, el aviso los sigue diciendo: eso es justo lo que el aviso existe para atrapar, y la idea apunta a los avisos falsos. Las carpetas de herramientas son una lista fija que reusa `capas.CARPETA_ATL`. El filtro de estados vale solo para el aviso del inicio; `.atl/` no es trabajo de entrega en ningún comando.
  - S5: la línea del brief es `Diseño aprobado: «<frase>» (<hora>)`; la frase tiene que responder a un mensaje donde el diseño se mostró, así que un «sigue» a otra cosa no cuenta; una aprobación cubre a todos los writers que implementan ese diseño; el writer sin capa sigue la misma regla; un ajuste que hace el orquestador en línea no es un writer.
- **L5** (2026-12-12) T1: RED observado en `test_el_brief_de_un_writer_cita_el_si_al_diseno_que_implementa` (`bootstrap.tests.py`) y en `test_un_writer_sin_el_si_al_diseno_no_arranca_en_cada_host` (`plantilla_writer.tests.py`, los dos writers en cada host); GREEN tras el cambio. `writer.md` sube a la v6 y `writer-generico.md` a la v5, con sus huellas y goldens en `plantilla_writer.tests.py`, `bootstrap_agentes.tests.py` y dos líneas de `doctor.tests.py`. Suites enfocadas en verde: `plantilla_writer`, `bootstrap_agentes`, `bootstrap`, `bootstrap_e2e` y `doctor`.
- **L6** (2026-12-12) T3, del writer en `r48-t3`, pasada a esta rama como diff: `estado_del_ticket` lee el `**Estado:**` del ticket y el aviso del inicio salta `listo` y `nuevo` antes del tope de 20; un ticket sin carpeta en ninguna de sus ramas sale solo por las ramas con commits que no están en `origin`; `sin_herramientas` saca `.atl/` de lo que lee `git status`, así que el aviso, la lista del CLI, `--confirmar` y la huella lo ignoran, y sin nada que sacar la salida es la misma, byte a byte; los mensajes dicen «comprobar». Cada regla, RED en la base y GREEN con el cambio; las suites de `entregas` (las dos) y `verificar_capa` en verde. El diferencial contra `af97b34` solo mostró lo pedido. Notas: la ayuda del CLI y el error de plazo de `--confirmar` también dicen «comprobar», para que el comando diga lo mismo que el aviso; un ticket confirmado con un `.atl/` sin trackear avisa una vez más al actualizar, porque su huella cambia una vez (está en los docs); `auditar_ramas` todavía cuenta `.atl/` (`odd_ws/auditoria_de_ramas.py`, `_sin_commitear`), fuera de la superficie de T3, y `Doc/diseno.md` lo dice. Riesgo: ninguno.
