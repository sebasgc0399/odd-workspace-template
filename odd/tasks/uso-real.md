# R66: lo que dice el uso real

Objetivo: encontrar y arreglar lo que estorba a quien usa odd-ws de verdad, con las sesiones reales del autor, simulaciones en proyectos de tamaño real y auditorías con criterios distintos.
Rama: `feat/v058`. Entrega: por unidad de trabajo, y una versión cuando haya algo que valga la pena. Pruebas: `tools/suites.py`.

## Specs

- **S1. Las sesiones reales.** Tres proyectos del autor usaron odd-ws en noviembre y diciembre (perfiles `completo` y `controles`, versiones 0.7 a 0.36). De ahí sale una lista de fricciones, cada una con su prueba y comprobada contra el código vigente. Los datos son privados: aquí solo entra lo genérico.
- **S2. Actualizar una instancia real.** Copias de esas tres instancias pasan a la versión vigente con los pasos que publica `Doc/actualizar.md`, y se anota qué falla, qué confunde y qué se pierde.
- **S3. Los guards contra comandos reales.** Los comandos y las escrituras de esas sesiones pasan por los guards vigentes: cuántos frenan, cuántos con razón y cuáles deberían frenar y no lo hacen.
- **S4. Una persona nueva en un repo ajeno.** Sesiones reales en repos públicos de tamaño mediano y en lenguajes que no se han probado.
- **S5. Los docs dicen la verdad.** Cada comando y cada afirmación comprobable de los docs de usuario se corre o se compara con el código.
- **S6. Arreglar y volver a probar.** Lo que un hallazgo confirma se arregla con una prueba que falla antes, y la simulación que lo encontró se repite. Ante la duda, quitar antes que agregar.

## Tasks

- [x] T1 (S1): las sesiones del proyecto en `completo` (delegada, solo lectura).
- [x] T2 (S1): las sesiones del proyecto en `controles` y las del más viejo (delegada, solo lectura).
- [x] T3 (S2): actualizar copias de las tres instancias (delegada, solo lectura).
- [x] T4 (S3): los guards contra el historial (delegada, solo lectura).
- [x] T5 (S4): el primer día en repos públicos (delegada, solo lectura).
- [x] T6 (S5): los docs de usuario (delegada, solo lectura).
- [x] T7 (S6): elegir con un juez qué se arregla, en qué orden y qué no.
- [x] T8 (S6): los arreglos de la `0.58.0`, en el orden del juez (L6). Cada uno es una unidad con su commit:
  - [x] U1: montar no dice «Listo» si git ignora las reglas. `6cc03f0`.
  - [x] U2: `graduar` sale a la primera (delegada: unidad en paralelo). `1724611`.
  - [x] U3: quitar odd-ws no se lo quita a otra instancia. Riesgo: ítem 1, datos. `0e2132a` y `59760e0`.
  - [x] U4: actualizar no dice «al día» con una copia sin fusionar (delegada: unidad en paralelo). Riesgo: ítem 1; verificador aparte, con un bloqueante corregido. `7686e5b`.
  - [x] U5: `plugin_root` no baja de versión, y el doctor nombra los repos atrasados. `3301d4a`.
  - [x] U6: sale lo que nadie usa: las propuestas de graduar al cerrar el turno y el porqué por defecto. Riesgo: ítem 3, un valor por defecto. `17cb162`.
  - [x] U7: el agente borra su propio temporal (delegada: unidad en paralelo). Riesgo: ítem 2, un guard; verificador aparte, sin bloqueantes. `e8cb05f`.
  - [x] U8: en `completo`, el aviso del ticket pesado no ordena y el `CLAUDE.md` baja a 139 líneas. `da02cf6`, `79c835e` y `9ead554`.
- [x] T9 (S6): repetir el primer día dentro de un repo, las tres actualizaciones y los comandos reales.
- [x] T10 (S6): el experimento del chequeo una sola vez, al terminar (L7, L12).

## Log

- **L1 (2026-12-24, el autor, textual):** «De momento como estoy vacaciones no se, pero podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo, el proyecto lo idea es que no nos quedemos sin hacer nada hagamos o trabajemos como si no tuviéramos límite de trabajo y no ahorremos tokens pero si de manera efectiva».
- **L2:** esto levanta la pausa que había recomendado un juez en la `0.57.0`. Lo que su consejo cuidaba sigue en pie como criterio: no agregar funciones porque sí. Entra lo que una sesión real, una simulación o una auditoría demuestre.
- **L3 (el autor):** «Si ahi tengo instancias reales». Hasta ahora, los estudios usaron repos de juguete, salvo las ideas I136 a I157, que salieron de los dos primeros días de uno de esos proyectos.
- **L4:** corrige a `2d2a101`: el README decía «Uso diario del autor» y pasó a «Sesiones de prueba reales», que se quedaba corto. Dice «El autor en sus proyectos».
- **L5 (2026-12-24), lo que salió de T1 a T6:**
  - En `completo`, 4 de 4 correcciones se graduaron en tickets chicos, y 0 de 8 con un ticket grande abierto. En `controles`, 20 correcciones y ninguna oferta: solo 2 podían ser un chequeo. La memoria del agente guardó 7 sola, y las 6 que cargaban no se repitieron.
  - Una línea habría bastado en las 5 correcciones de cuatro repos públicos (0 de 15 repeticiones; sin nada, 6 de 10). El chequeo por edición no frenó un error de verdad en esas sesiones.
  - De 23.293 comandos reales, el guard frenaría 230, y 192 de más: 155 son una carpeta temporal del propio agente.
  - Las tres instancias se actualizan sin perder nada. De 351 afirmaciones de los docs, 16 eran falsas, y se corrigieron en `0e2132a`.
- **L6, lo que decidió el juez** (independiente, comprobó 12 hallazgos contra el código): las ocho unidades de T8, y para la `0.59.0`, que las reglas `reviewer-PR` lleguen a quien escribe.
  - **Se cambia algo que el autor había pedido, con datos nuevos:** proponer graduar con «cualquier `fix(`» habría salido 63 veces y acertado una. La propuesta por bloqueo repetido sale con ella, con menos prueba.
  - **Se le guarda al autor:** cuántas corridas de diseño, el rechequeo solo a veces, menos preguntas por entrega, que `graduar` proponga primero la línea, y la actualización automática.
  - **No se hace:** preguntar por los borrados en la nube (los había pedido el usuario; basta decirlo en los docs), aflojar los repos de solo lectura, abrir todo el temporal, otra señal para proponer graduar, ni arreglar el texto del porqué, que queda apagado y sale si en dos versiones nadie lo prende (en la semana medida salió 3.030 veces con la `0.36.0`; con el código de la `0.57.0` habrían sido 328 como mucho).
- **L7, la pregunta grande:** el juez propone que, por defecto, odd-ws sea un guard desde el primer día y, desde la primera corrección, una regla que el agente lee antes de escribir y un chequeo que corre una vez, al terminar. En una semana real, el chequeo por edición bloqueó 18 veces por 2 incidentes y dio 26 avisos falsos de 26, porque miraba trabajo a medias. Antes de quitarlo va un experimento: si una sola violación queda al final sin él y no con él, se queda.
- **L8 (2026-12-24), los verificadores.** U4 tenía un bloqueante: con un choque, `--escribir` metía media fusión en el pre-commit y ningún commit volvía a pasar. Ahora solo escribe en los archivos de texto. U7 pasó 53.324 comandos con un borrado falso; del verificador salió que un enlace creado en el mismo comando podía llevar el `cd` a otra carpeta, y se cerró.
- **L9, T9: la misma simulación, con los arreglos.**
  - Las tres instancias se actualizan con 5, 7 y 4 respuestas, y no 8, 8 y 7. Pero suavizar el aviso del ticket pesado no bastó: dos de tres sesiones siguieron partiendo el ticket. El aviso salió del inicio de sesión, y lo mide el doctor (`9ead554`).
  - En el repo que ignora `.claude`, la persona que aceptó la carpeta aparte guardó su regla en dos mensajes. Los hooks de una edición bajaron de 0,89 a 0,61 s.
  - Nada va peor. Quedan abiertos, y son menores: el agente aplica una regla más allá de donde toca, algo que también pasa con la línea sola, y en `controles` salen dos avisos por la misma revisión apagada.
- **L10, un CI en rojo** (`da02cf6`): al acortar la guía se perdieron dos frases que `bootstrap.tests.py` cuida. Es una suite larga, así que el commit no la corrió: al tocar una plantilla hay que correrla a mano.
- **L11 (2026-12-24), la `0.58.0`.** Publicada en `b681a95`. El Auditor pidió 13 correcciones, entre ellas una prueba que faltaba para el bloqueante de U4, y que el 3.030 llevara al lado con qué versión se contó.
- **L12, T10: el chequeo de cada edición se queda** ([chequear al terminar](../estudios/chequear-al-terminar.md)). Con el criterio escrito, el cierre solo pasó la prueba, por poco. No alcanza, porque no mide los commits dentro del turno. El Auditor leyó el resultado contra el preregistro, y el criterio de tiempo lo eligió él antes de correr, porque quien lo diseñó ya había visto el piloto.
