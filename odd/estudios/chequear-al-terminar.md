# ¿Puede el chequeo correr una sola vez, al terminar?

Medido el 2026-12-24 con la `0.58.0` (T10 de [uso-real](../tasks/uso-real.md)). **El chequeo de cada edición se queda.**

## La pregunta

Los chequeos de una capa corren después de cada edición y otra vez al cerrar el turno. En una semana real en `completo`, mirar cada edición bloqueó 18 veces por 2 incidentes y dio 26 avisos falsos, porque miraba trabajo a medias. Al cerrar habrían sido 2 bloqueos y 1 aviso falso. Si bastara el cierre, cada edición esperaría menos.

## La prueba

48 sesiones reales con Sonnet 5.5, en 24 pares: la mitad con el plugin tal cual (A) y la mitad sin el hook de después de editar (B). Cuatro repos públicos (`cli/cli`, `vuejs/core`, eShop y AntennaPod), una regla en cada uno, un pedido corto y uno largo, y tres repeticiones. El texto de la regla se escondió en los dos grupos, para que el error se escribiera y el chequeo tuviera algo que frenar. El criterio se escribió antes de correr. La parte del tiempo se cambió después del piloto y antes de cualquier dato final, y la eligió alguien que no había visto el piloto.

| | A: en cada edición | B: solo al cerrar |
|---|---|---|
| Sesiones con el error escrito | 21 de 24 | 21 de 24 |
| Errores al final que el chequeo puede ver | 0 | 0 |
| Tareas completas | 24 de 24 | 24 de 24 |
| Minutos por sesión, en promedio | 0,96 | 1,00 |

- **El corte** desde el que deja de convenir quitarlo: un error en el 22,5 % de las sesiones, contra el 20 % que se pedía. Sale de los límites en contra de los dos intervalos: 3,95 s que ahorra quitar el hook y 17,57 s que cuesta corregir al cierre. Con los promedios, 5,4 y 13,4 s, el corte sería el 40 %.
- **Lo que B puede fallar** aunque haya terminado en cero: hasta un 16 %.

## Qué se decidió, y por qué

Con el criterio escrito antes de correr, chequear una sola vez al cerrar el turno pasó la prueba. Aun así, el chequeo de cada edición se queda:

1. **Ningún pedido hacía commits.** Sin el chequeo de cada edición, un error puede entrar a uno antes del cierre, y en el uso real el agente commitea dentro del turno. El preregistro ya decía que, sin medir eso, pasar no alcanzaba para quitarlo.
2. **Visto después del resultado, así que pesa menos:** en 1 de 8 pedidos, las tres veces, B dejó código nuevo apoyado en una línea vieja que incumplía la regla. El agente la movió, y la línea base la descuenta porque ya estaba. Ningún chequeo la ve, tampoco el de cada edición. En A no pasó: el aviso llegó en la primera pieza y el agente cumplió la regla en las otras.

**Lo que no dice.** La prueba escondía el texto de la regla para provocar el error, así que no mide el uso normal, donde el agente la lee antes de escribir. Ahí el error salió en 2 de 36, y quitar el chequeo ahorraría cerca del 8 % del tiempo. Tampoco mide subagentes ni reglas que solo avisan: esas se quedarían calladas, porque al cerrar un aviso solo se muestra junto a un bloqueo.

**Lo reabre** una prueba con commits dentro del turno y la regla a la vista. Sin eso, no se vuelve a discutir.

## Que el chequeo no mire líneas movidas

En 3.679 commits de los cuatro repos, uno solo mueve una línea marcada sin agregar otra, y es un método que se saca aparte sin cambiar nada: habría sido un falso positivo. El conteo por archivo de la línea base existe para eso.
