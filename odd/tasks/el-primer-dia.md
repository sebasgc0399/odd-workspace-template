# El primer día (R58)

Objetivo: que alguien nuevo llegue a una regla que bloquea con un solo sí, sin conocer las piezas de odd-ws. Rama `feat/r58-primer-dia`, versión `0.54.0`, junto con la R57.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

La evidencia es [primer-dia](../estudios/primer-dia.md): tres personas nuevas simuladas, con sesiones reales. Las citas y el número de cada fricción son de ahí.

## Specs

- **S1** (fricción 3): el caso común bloquea con un solo sí. El agente se equivoca copiando código viejo, así que la regla también salta ahí. El ensayo de `graduar` muestra esos lugares y los propone como código viejo aceptado, y el mismo sí los cubre: «Desde ahora bloquea lo nuevo; lo que ya estaba no se frena». El usuario no ve ni escribe un id de grupo. La frase dice el total: «lo que ya estaba (3 lugares) no se frena». Con 10 lugares o más en total, no por texto igual, el ensayo dice el número y deja elegir entre acotar la regla y aceptarlos, y la skill le dice al agente cómo hacer lo segundo (L4). El error que se acaba de corregir no se acepta: si sigue en su archivo, el ensayo dice que falta corregirlo (L4).
- **S2** (fricción 4): aceptar código viejo no pide un repo sin cambios. Viejo es lo que ya está commiteado: de cada archivo cuenta, por fragmento, lo que está en `HEAD` y sigue en el disco. Lo que está solo en el disco no se acepta: cuenta como nuevo, y el ensayo dice qué falta corregir. Al editar y al terminar el turno vale la misma definición: lo aceptado no pasa de lo que `HEAD` tiene de ese texto en ese archivo, con una llamada a git como mucho y solo si va a perdonar algo; si git no contesta, vale el cupo guardado (L4). El límite, dicho en `Doc/capas-y-reglas.md`: si se corrige el viejo en el disco y aparece uno igual en el mismo archivo sin commitear, se acepta el nuevo, y el ensayo muestra su línea.
- **S3** (fricción 1): si una regla que bloqueaba pasa a solo avisar porque cambió su módulo, se ve. Lo dicen el pre-commit de la instancia y el doctor, con el comando que lo arregla, sin frenar el commit.
- **S4** (fricción 2): el mensaje de un bloqueo dice qué hacer si la regla se equivoca: no esquivarla, decírselo al usuario y, con su sí, abrir la disputa, con su ruta.
- **S5** (fricción 5): si un repo ya tiene reglas escritas, el montaje en `controles` lo dice y ofrece volverlas chequeos con `/odd-ws:graduar`, varias con un solo sí.
- **S6** (fricciones 8 y 10): el montaje habla de la persona y no de los archivos. El texto de la propuesta lo escribe el script y la skill lo muestra tal cual, como en `graduar`. Una sola pregunta, y en `controles`, unas 250 palabras en total, contra las 905 y 835 de la prueba. No pregunta por un repo que está al lado: lo propone.
- **S7** (fricción 6): si el usuario pregunta cómo quitarlo, el agente lo sabe: los pasos viajan con el plugin y cubren también los repos.
- **S8** (fricción 9): el doctor no avisa de gentle-ai, engram ni jq si no están instalados. Si están, los revisa como hoy.
- **S9** (L6): graduar no necesita un archivo temporal. `--regla -` lee la regla de la entrada, y es la única forma que muestra la skill, igual en el ensayo y en `--aplicar`, que pone exactamente la regla que se ensayó. Las tildes llegan intactas. «Mira antes lo que está sin commitear…» sale solo si explica la falla.

Fuera de esta ronda, dicho en el Log: contar los recordatorios para mostrar que sirve (fricción 7), y las 11 y 12.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1, S2, S3 (el pre-commit) y S9 | `graduar` y la calibración. Riesgo: ítem 1 (qué se guarda como código viejo) y 2 (qué bloquea) | delegada, en su worktree | escrita (L4 a L6) | |
| T2 | S3 (el doctor) y S5 a S8 | el montaje y el doctor. Riesgo: ítem 3 (la salida de `bootstrap.py` y del doctor) | delegada, en su worktree | escrita (L7) | |
| T3 | S4 | el mensaje del bloqueo, en los tres CLI | inline, después de la R57 | escrita (L8) | |
| T4 | todas | repetir la prueba del primer día, la versión, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-22) El autor, de vacaciones: «mejora el proyecto hasta que se acabe los tokens tienes total libertad» (L1 de [menos-pendientes](menos-pendientes.md)).
- **L2** (2026-12-22) T1 y T2 van en paralelo: cada una es de varios archivos y no comparten código, salvo secciones distintas de `Doc/diseno.md`.
- **L3** (2026-12-22) La siembra de reglas escritas estaba reservada a `completo`, porque la matriz cita la bitácora de un ticket. Desde la `0.52.0` una fila puede citar la sesión (`sesion:<fecha>`), así que ese motivo ya no vale. En la prueba, el agente lo hizo igual cuando la persona insistió, y fue lo mejor de los tres días.
- **L4** (2026-12-22) Lo encontró el Auditor, con una copia del árbol de T1 en el disco. Cuatro cambios, los cuatro aceptados. (1) El error corregido podía volver a su archivo sin bloqueo ni aviso, porque el cupo aceptado solo bajaba al calibrar: ahora no pasa de lo que hay en `HEAD`, y el ensayo no acepta el error que se acaba de corregir. (2) El límite de 10 medía al revés, por texto igual: ahora cuenta lugares y deja elegir. (3) La frase dice el total. (4) El límite de lo que está solo en el disco queda escrito.
- **L5** (2026-12-22) Decisiones de T1. **Todo o nada:** si algún lugar no se puede aceptar, no se acepta ninguno, la regla solo avisa y el ensayo dice qué corregir. **La clave de `--aplicar`:** el ensayo termina en `--aplicar <clave>`, 6 hexadecimales de la regla y de lo que se aceptaría, y `--aplicar` no escribe nada si no coincide. Es la única forma de no poner algo que nadie vio, porque el ensayo no escribe nada, y no es otra opción. **`HEAD` y su ruta:** un archivo renombrado sin commitear cuenta como nuevo al graduar; en el hook, lo aceptado se busca también en su ruta vieja. **El pre-commit** mira el índice, no el disco, y repite el aviso en cada commit hasta que se calibre; las reglas de un paquete quedan fuera.
- **L6** (2026-12-22) De la auditoría de la `0.53.0`: escribir el archivo temporal de la regla pedía otro permiso, y el aviso de lo sin commitear salía cuando no explicaba nada. Con el permiso de `graduar.py` ya dado, el heredoc corre sin otro en `default` y en `acceptEdits` (lo probó el Auditor en sesiones reales).
- **L7** (2026-12-22) T2, escrita en `r58-b`. Con sesiones reales (Sonnet 5.5), contra las 905 palabras, 3 preguntas y 1,5 minutos de la prueba: un repo TypeScript, 146 palabras, 1 pregunta y 0,9 minutos; dos repos con un `CLAUDE.md`, 211 palabras, 1 pregunta más la oferta de las reglas escritas, y 1,1 minutos; desde la raíz de un repo de código, 217 palabras, 2 preguntas y 1 minuto. Con esa oferta, el agente propuso 6 de las 12 convenciones, cada una con su ensayo, para un solo sí. A «¿cómo quito odd-ws?», desde el repo, la sesión encontró los pasos y nombró el repo.
  - Dos cosas las cambió la prueba. El plugin se enciende desde el script: el modelo juntaba dos `cd` en un comando, el permiso lo negaba y el cierre salía antes de tiempo. Y la spec lleva su `raiz`: el modelo repetía el nombre del archivo temporal, y la propuesta podía salir con los repos de otro proyecto.
  - El auditor probó el montaje con un `claude` falso. Colgado, gastaba 120 s por repo, la terminal cortaba sin mostrar nada y repetir mandaba a completar: ahora hay un solo plazo de 45 s y el mismo comando termina lo que falta. Un repo con el plugin en `false` se respeta. Y con el marketplace sin registrar, el cierre ya no empieza con «Listo».
  - La línea de engram se quedó, en el cierre y solo si un repo ya tiene memorias: es un atajo a la primera regla.
- **L8** (2026-12-23) T3 y la unión de las tres partes en un solo árbol. `calibracion.si_se_equivoca` cierra el mensaje de un bloqueo, al editar y al terminar el turno. T1 y T2 traían cada una su función para nombrar las reglas que dejaron de bloquear: queda una, `reglas.dejaron_de_bloquear`, la del doctor, que corre el módulo. La del pre-commit nombraba también una regla que solo pide `aviso`; ahora usa la misma, con lo que va en el commit. La skill de `graduar` junta los casos de las dos partes en 618 palabras y cuenta que `ctx["ruta"]` es la ruta en el disco: en el estudio I241, seis sesiones creyeron que una regla no podía mirar otro archivo del repo.
