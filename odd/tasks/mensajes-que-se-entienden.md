# Mensajes que se entienden a la primera (R75)

**Objetivo:** que la persona entienda qué pasó y qué hacer, sin haber leído los docs, y que odd-ws hable menos. **Rama:** `feat/v066`, sobre la `0.65.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara: cada mensaje dice qué pasó, si algo se frenó o no, y quién hace qué ahora. Casi todo el arreglo es quitar. Ningún cambio toca qué frena y qué no.

## Specs

- **S1. «Tu regla dejó de frenar» se dice igual en los tres lugares:** el doctor, el aviso al editar y el pre-commit. Hoy son tres instrucciones distintas para lo mismo, y con la del doctor los tres lectores habrían corregido la regla equivocada.
  - El motivo va en palabras comunes: «cambió su código y falta probarla otra vez», «alguien anotó que se equivoca, en <archivo>», y así con cada uno. «Calibración vieja», «módulo», «línea base», «recalibrar», «corpus», «sembrado» y «disputa» no salen en un mensaje que lee la persona.
  - En el doctor, una línea por regla: qué le pasa a esa regla y qué hacer con ella. Nunca dos reglas en la misma frase.
  - El paso es uno solo: `/odd-ws:doctor`, y ahí el agente ofrece la prueba. El comando completo lo tiene quien lo corre: queda en la salida del doctor de una forma que la skill sepa usar, y no se repite en los otros dos.
  - Si no hay nada que corregir en el código, no pide «corregir los hallazgos».
- **S2. El aviso y el bloqueo de una edición dicen lo suyo una vez.** El encabezado dice si algo se frenó; cada hallazgo, su línea, el texto, lo que pide y el ID. El motivo por el que una regla no frena va una vez al final, no en cada hallazgo. Sin «CRITICAL» y «aviso» para lo mismo.
- **S3. Los bloqueos que resuelve el agente lo dicen:** qué pasó en una línea, «tú no tienes que hacer nada» y después lo que hace el agente. Son las reglas antes de la primera edición, el turno que no puede cerrar y el archivo escrito por la terminal. El agente tiene que seguir haciendo lo mismo que hoy: reintentar, corregir en su única vuelta y no esquivar la regla.
- **S4. El push forzado y el borrado de una carpeta** dicen qué se frenó, que no pasó nada, por qué y el comando que corre la persona, con su rama o su carpeta puesta. En el borrado, dice cuál condición falló, y no todas.
- **S5. Lo que no pudo correr dice el paso siguiente:** «el chequeo no pudo correr», que frena todas las ediciones, y el error interno del pre-commit.
- **S6. Después de actualizar,** una sola frase: de qué versión a cuál, y lo que falta hacer, si falta algo. Hoy dice algo falso, que corren «las reglas de esa versión»: las reglas son de la persona, y lo que cambió es el programa.
- **S7. El pre-commit de la instancia calla si las pruebas pasan.** Hoy imprime cada prueba verde, y los avisos quedan debajo. Si una falla, se ve entera.
- **S8. El doctor muestra lo que pide algo.** Lo que está bien o no aplica se cuenta en una línea, «30 en orden», y sale completo con `--todo`. La skill lo usa así.
- **S9. Guardar una regla no repite la vista previa:** dice que quedó, desde cuándo frena y el commit. La vista previa no lista los archivos internos con su contenido.
- **S10. Docs:** la tabla de mensajes de `Doc/hooks.md` y los ejemplos del README usan los textos nuevos.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 a S10 | delegada a un escritor: es un solo texto repartido en muchos archivos, y el contexto de la sesión principal va lleno | en curso |
| T2 | Los textos finales, con lectores nuevos y con sesiones reales por cada bloqueo que cambia | delegada a un verificador que no los escribió | pendiente |

## Log

- **L1** (el autor, 2026-12-25, verbatim): «podemos mirar que otros frentes podemos hacerle una auditoria al proyecto».
- **L2** (2026-12-25): los 20 mensajes que más importan se le dieron, sin contexto, a lectores nuevos (un modelo chico, no personas). En los diez peores, 30 lecturas: harían lo correcto 12, y afirmaron algo falso 15. Con los textos propuestos, 25 y 2. La respuesta correcta se escribió antes, y tres mensajes malos a propósito cayeron.
- **L3, lo que se probó y no sirvió:** acortar la vista previa de una regla no mejoró lo que se entiende, así que de ahí solo sale lo que sobra. Una marca «[Para el agente: …]» hizo que cuatro de nueve lectores la tomaran por una orden colada en el texto.
- **L4, lo que no se hace.** Cambiar «instancia» y «capa» en los docs, donde están definidas. Renombrar los ítems del doctor: otros mensajes y comandos los nombran. Que los hooks le hablen directo a la persona, sin pasar por el agente: primero hay que medir cuántas veces él se lo calla.
