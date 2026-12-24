# ¿odd-ws es más complejo que su objetivo?

El autor, 2026-12-22: «me gustaría que hiciéramos varias pruebas y auditoria en el proyecto con diferentes criterios para que saquemos mas ideas de mejora del proyecto porque algo que me han dicho es que el proyecto se ah hecho mas complejo de lo que es, de cierta manera con el objetivo».

Siete auditorías de solo lectura sobre `1740ec0` (la `0.50.0`), cada una con un criterio y sin ver las otras: el objetivo contra la superficie (A1), el primer día probado en repos de juguete (A2), el costo diario medido (A3), el código (A4), lo nativo contra lo propio (A5), la documentación (A6) y de dónde viene la complejidad (A7). Las cifras son suyas; las marcadas con ✓ las repitió el orquestador. Todo lo de acá es propuesta: decide el autor.

## La respuesta

Sí en el conjunto, no en el centro. Convertir una corrección en una regla que se prueba contra tu código antes de bloquear es lo que nadie más hace, y las siete lo dejarían igual. Alrededor creció un flujo completo de tickets, writers y revisión que entra por la misma puerta, y dos guards que intentan entender cualquier comando de shell.

## Lo medido

| Qué | Cifra | De |
|---|---|---|
| Código que cumple la promesa del titular | 19 % de las líneas, 20 % de lo que el usuario ve | A1 |
| Código que hace algo que no da otra herramienta | 22 %, como techo | A5 |
| Código de producción en Python, `0.2.0` → `0.50.0` (46 días) | 9.875 → 33.510 líneas ✓ | A4 |
| Versiones que bajaron el código | 0 de 60 | A7 |
| Ideas nuevas desde el 9 de diciembre que salieron de nuestro verificador, el Auditor o el mantenimiento | 40 de 49 | A7 |
| Una persona sola, un cambio de 14 líneas, perfil `completo` | unas 10 respuestas, 4 a 6 agentes, unas 28.600 palabras que lee el agente | A2 |
| Lo mismo con `controles` y `graduar` | unas 5 respuestas, 0 agentes, unas 5.000 palabras en `graduar` | A2 |
| Comandos cotidianos legítimos que el guard bloquea | 33 de 181; 28 no protegen nada | A3 |
| Los hooks en una sesión de 200 llamadas, en Windows | unos 103 s | A3 |
| Documentación para el usuario | unas 52.400 palabras, y ninguna dice cómo desinstalar ✓ | A6 |

## Las ideas

**Chicas, y quitan un estorbo o código muerto**

1. Dejar borrar lo regenerable: `rm -rf node_modules` bloquea hoy ✓, y `npx rimraf dist` pasa ✓. Permitirlo si git ignora la carpeta y su nombre está en una lista corta (A3: 17 de los 33 bloqueos).
2. No bloquear la escritura por shell en una capa sin reglas: `_escritura_de_capa` no mira si las hay ✓ (A3: 10 de los 33).
3. Decir cómo se desinstala y qué queda fuera de la instancia (A6).
4. Quitar lo que no hace nada: `normalizar_sql.py` y las funciones que solo llaman sus pruebas o nadie (A1, A4). Nombraron también `mold_source`, pero esa espera a I21, que el autor decidió hacer.

**Lo que ve una persona nueva**

5. `controles` por defecto y `completo` a pedido, con un inicio rápido que termine en la primera regla y no en un ticket (A1, A2, A5 y A6 llegaron a lo mismo por separado).
6. Que `graduar` acepte un error corregido antes del commit, el caso más común de la promesa: hoy `--incidente` no lo ve (A2). Sin esto, la 5 queda a medias.
7. Los docs de usuario por pregunta, de unas 52.400 a unas 13.000 palabras (A6), y un `CLAUDE.md` más corto en el perfil completo (A2, A3).

**Para que deje de crecer solo**

8. Un aviso que no bloquea no se vuelve idea, y un hueco del guard se cierra solo si alguien lo vivió (A4, A7; A5 y A3 también congelarían el guard).
9. Cerrar sin hacer unas 40 de las 49 ideas abiertas, con el porqué de cada una (A7).
10. Menos versiones, y cada tanto una que solo quite (A7).

**Grandes, de a una y con su propio estudio**

11. Un solo lector de shell para los dos guards, unas 1.000 líneas menos. Un prototipo de 168 líneas acierta 365 de los 370 casos de la tabla del guard (A4).
12. Revisar lo que entra al repo mirando los commits y no prediciendo el comando, unas 570 líneas menos (A4).
13. El doctor de Pi sin simular a Pi, unas 450 líneas menos (A4).
14. Tickets, revisión y medición de revisores en un segundo plugin (A1; A4 y A5, solo la medición y lo que pocos usan).

## Lo que ninguna tocaría

La calibración con su línea base, la revisión al terminar el turno (atrapa lo escrito por cualquier vía, y por eso lo demás se puede aflojar), el incidente leído de git, y los tres hosts, mientras se prometan.

## Donde no coinciden

- **El guard de comandos destructivos.** A5 lo delegaría al modo auto de Claude Code o a otro guard; A3 dice que el lector se gana su lugar, porque distingue un comando de un texto que lo nombra. Las dos lo dejarían de agrandar.
- **Codex y Pi.** Son cerca del 11 % del código y una decisión del autor. Nadie propuso quitarlos.

## Límites

Ninguna abrió una sesión real de un CLI: los eventos de los hooks se simularon. La clasificación en núcleo, apoyo y lateral es un juicio. Los corpus de comandos los escribieron las auditorías y no reflejan frecuencias reales. Faltan usuarios de verdad: nadie de afuera probó nada para este estudio.

## Qué se decidió

El autor, 2026-12-22: «Vale me parece bien» a que la `0.51.0` sea la primera versión que simplifica, con las ideas 1 a 4 y sin I203, I210 ni I239 ([simplificar-0-51](../tasks/simplificar-0-51.md)). El resto espera su decisión.

Después aprobó la `0.52.0` con las ideas 5 y 6, y un comando que hace de `graduar` un solo sí ([un-solo-si](../tasks/un-solo-si.md)). Con el autor de vacaciones y con libertad para seguir, la `0.53.0` hizo la 8, la 9 y los docs de la 7 ([menos-pendientes](../tasks/menos-pendientes.md)). Quedan el `CLAUDE.md` más corto del perfil completo y de la 10 a la 14.

**La 14 no se hace por ahora** (2026-12-24, un juez independiente con los datos y las opciones, sin saber qué se prefería):

- Quien usa `controles` casi no ve esa parte: la instancia nace con 15 archivos contra 24, sin agentes ni tickets. Quedan tres skills en el menú, y desde ahora su descripción empieza por «Solo en el perfil `completo`».
- Separar no quita código. Son 5.429 líneas en 8 módulos que el núcleo importa y que importan al núcleo, y habría que publicar dos plugins para tres CLI.
- La queja de que odd-ws es complejo es de antes de que `controles` fuera el perfil por defecto. Nadie de afuera ha opinado desde entonces, que se sepa.

Se reabre si, de tres personas que lo usen una semana en `controles`, dos dicen que los tickets o la revisión les estorbaron, o si el agente carga `revisar` donde no aplica.
