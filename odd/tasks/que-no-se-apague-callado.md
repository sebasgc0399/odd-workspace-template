# Que ninguna regla se apague sin decirlo (R70)

**Objetivo:** arreglar lo que encontró una simulación de seis meses de uso: reglas que dejan de correr mientras todo dice OK, y estorbos que solo aparecen con el tiempo. **Rama:** `feat/v062`, sobre la `0.61.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara de esta ronda: si algo no se pudo revisar, se dice; y si se puede revisar el resto, se revisa. Entre agregar un aviso y quitar la causa, se quita la causa.

## Specs

Primera entrega, la `0.62.0`: lo que deja de proteger.

- **S1. Un repo sin carpeta en esta máquina no apaga a los demás.** Los hooks saltan ese repo y revisan los otros, y el guard de comandos sigue activo desde un repo registrado. Al abrir la sesión, una línea nombra los repos que faltan y dice que ahí no corre nada. El doctor lo sigue contando como falta, y quien valida lo que la persona escribió (el bootstrap) lo sigue rechazando. Si el que falta tiene `agent_readonly`, el guard pregunta solo en una carpeta que la config no reconoce, porque podría ser ese repo; en los demás, git sigue como siempre. Y con cualquier config rota, el guard sigue cuando la sesión se abre en un repo registrado: basta con el registro, sin leer la config.
- **S2. Si el archivo de chequeos de una capa no carga, se dice.** Al editar, una vez por sesión, agente y error: qué capa, qué error, y que sus reglas no corrieron. El cierre del turno frena solo si el módulo cambió en ese turno.
- **S3. Lo que la matriz promete, corre.** `matriz.py --destinos` falla si una fila `chequeo` no está en las `REGLAS` del módulo, o si el módulo no existe. Lo corren el pre-commit de la instancia, que frena solo por lo que trae ese commit, y el doctor. Una regla pasiva que ya no está en el bloque que llega al agente también es falla. Sale de `Doc/equipo.md` la revisión a mano que esto reemplaza.
- **S4. Una carpeta renombrada no mata su capa ni su regla en silencio.** El doctor nombra la capa cuyo `match` no cubre ningún archivo versionado, y la regla puesta con `--en` cuyo lugar ya no existe, si git los conoció alguna vez. No ofrece para `sin_capa` una extensión que ya es de una capa.
- **S5. El fin de un turno con muchos archivos se revisa entero, o dice cuánto quedó sin revisar.** Primero, que cueste menos por archivo: hoy son unos 0,22 s, y a los 50 s se corta en silencio.
- **S6. Después de renombrar un archivo, graduar otra regla no apaga las que tenían código viejo aceptado.** La calibración sigue el renombre como ya lo sigue el hook, y no anota escapes que no son.
- **S7. El doctor nombra las disputas abiertas,** con la fecha en que se abrieron.

Segunda entrega, la `0.63.0`: lo que estorba.

- **S8. `graduar` dice si una regla de la capa ya atrapa ese error, o si prohíbe lo que la nueva pide.** Da el comando para retirar la vieja. No frena: avisa en el ensayo.
- **S9. Al corregir el mensaje de una regla, cambia también lo que el agente lee al empezar.**
- **S10 (I44). Un arreglo en un archivo de prueba que nadie más nombra no pide la revisión completa.** Se comprueba con `git grep`, no se supone.
- **S11. `--retira` acepta una regla pasiva,** y sale del doc el retiro a mano.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 y S4 | en línea | hecha, `48e655a` |
| T2 | S2 y S5 | delegada, en paralelo | hecha, `bd249b4` |
| T3 | S3, S6 y S7 | delegada, en paralelo | hecha, `80a0cbc` |
| T4 | S8, S9 y S11 | en línea | hecha, `752560c` |
| T5 | S10 | en línea | hecha, `791fabc` |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2** (2026-12-25): la simulación montó una instancia `controles` y una `completo` con dos repos de seis meses de historia, y llamó a los hooks como los llama Claude Code. Cada hallazgo se reprodujo dos veces, con un control que sí frena. Lo que aguantó: `git mv`, reindentar, los finales de línea, un compañero con otras rutas y las marcas de un merge en la calibración, la línea base y los guards.
- **L3, el número de reglas no pesa.** Con 5, 20 o 60 reglas, cada edición tarda lo mismo. De la I22 se cierra el tope de reglas por capa.
- **L4, S1, la decisión.** Hoy siete pruebas fijaban que un repo ausente es una config rota. Se cambió sin tocarlas: si queda algún repo presente, se sigue con esos; si no queda ninguno, sigue rota. El doctor, el bootstrap y `graduar` piden todos.
- **L5** (el Auditor, al leer la spec): el guard caía desde un repo con cualquier config rota, no solo si faltaba una carpeta; un aviso al cerrar el turno no puede costar una vuelta en cada turno por un paquete que falta; el pre-commit no puede frenar por algo que ya estaba; y «ya no existe» no es «todavía no existe». Las cuatro entraron.
- **L6, S5, medido:** el hook entero, mediana de 3. Con 20 archivos, de 6,2 a 1,1 s; con 250, de 50,6 s sin atrapar el error a 2,2 s, y lo atrapa.
- **L7** (el Auditor, B1 sobre la primera versión): tratar un repo protegido ausente como una config rota dejaba sin git, en los otros repos, a quien no tiene acceso a él. Ahora se decide por la carpeta donde corre el comando.
- **L8, S8:** el aviso no afirma que dos reglas se contradicen: dice que la vieja salta con el texto del mensaje nuevo, porque ese texto también puede nombrar lo prohibido. Va solo en `graduar`, que sirve a los dos perfiles; dos reglas pasivas opuestas no se detectan.
- **L9, S10:** reproducido con el triaje: tres líneas en un test pedían cuatro corridas. Un test que otro archivo nombra y el código que no es de prueba siguen igual.
- **L10, S10** (el Auditor, sobre la primera versión): borrar o vaciar una prueba también pasaba por la rápida, y en Go, C#, Java y Kotlin buscar el nombre del archivo no prueba que nadie lo use. La salvedad quedó en Python, JavaScript y TypeScript, y solo si el cambio no quita más de lo que agrega.
- **Sin cubrir:** un repo movido a otra carpeta, en una sesión abierta en la carpeta nueva, no sabe que es de una instancia. Un archivo de más de 2 MB se salta sin aviso. Un `paquetes.json` roto apaga los paquetes, y solo lo dice el doctor.
