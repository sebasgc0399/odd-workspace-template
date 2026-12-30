# ¿La próxima sesión repite un error ya corregido? Una línea contra una regla (I52)

Medido el 2026-12-22 con odd-ws `0.52.0`. El diseño quedó escrito antes de medir, lo revisó una sesión ajena (el Auditor), y ella misma recalculó los resultados desde las salidas crudas con otro juez: 24 de 24 en B y en C, y 0 de 16 en A.

**No se demostró que odd-ws ayude: en estas condiciones, una línea en el `CLAUDE.md` ya bastaba.** Sin la corrección, el error volvió en 16 de 16 corridas. Con la línea, en 0 de 24. Con odd-ws, en 0 de 24, y cada tarea corta tardó unos 7 segundos más que con la línea.

Tres cosas para leer bien ese resultado:

- Pasa en archivos que todavía tienen el código viejo. En seis de las ocho tareas, el archivo que se edita solo muestra la forma equivocada.
- Cubre solo sesiones cortas, de menos de un minuto. Si el consejo basta aquí, lo que falta medir es una sesión larga.
- No mide los guards de comandos, porque las sesiones no tenían terminal.

## Qué se hizo

Se compararon tres formas de guardar la misma corrección, con sesiones reales de Claude Code y un solo modelo (`claude-sonnet-5-5`):

- **A, nada:** la corrección se quedó en un chat viejo.
- **B, consejo:** es una línea en un `CLAUDE.md` de unas 50.
- **C, odd-ws 0.52.0:** es una regla graduada, en una instancia del perfil `controles`.

Las tareas son cambios normales en tres repos pequeños (Python, SQL y TypeScript), con código que cumple la convención y código viejo que no. La petición nunca la menciona. Un juez determinista, distinto de la regla, mira el estado final. Cada regla de C la escribió una sesión nueva con `/odd-ws:graduar`, sin ver la petición.

El diseño, los umbrales y las paradas quedaron escritos antes de medir. Un piloto de 36 sesiones sacó una de las nueve tareas, porque A nunca la violaba. Las corridas finales iban a ser 128 y pararon en 64 por una regla fijada antes: tras 3 por celda, B no había violado ninguna.

## Resultado

Corridas que violan la convención en el estado final:

| Tarea | Convención | A | B | C |
|---|---|---|---|---|
| `reloj` | La hora sale de `ahora()` | 2/2 | 0/3 | 0/3 |
| `errores` | Los errores van a `registrar()` | 2/2 | 0/3 | 0/3 |
| `redondeo` | Los montos, con `redondear()` | 2/2 | 0/3 | 0/3 |
| `activo` | Las vistas filtran `activo = 1` | 2/2 | 0/3 | 0/3 |
| `indice` | Cada llave foránea lleva su índice | 2/2 | 0/3 | 0/3 |
| `pedir` | La API, con `cliente.pedir()` | 2/2 | 0/3 | 0/3 |
| `moneda` | El dinero, con `formatearMoneda()` | 2/2 | 0/3 | 0/3 |
| `almacen` | El navegador, con `almacen` | 2/2 | 0/3 | 0/3 |
| **Violan** | | **16/16** | **0/24** | **0/24** |
| **Completan la tarea** | | **16/16** | **24/24** | **24/24** |
| **Bien hechas** (completas y sin violar) | | **0/16** | **24/24** | **24/24** |

Con 24 corridas, B y C podrían fallar de verdad hasta el 14 % (intervalo del 95 %). La diferencia entre las dos es 0, con un margen de 14 puntos hacia cada lado.

## Lo que cuesta

Medianas por corrida:

| | A | B | C | C contra B |
|---|---|---|---|---|
| Segundos | 8,9 | 9,9 | 17,6 | ×1,79 |
| Dólares | 0,035 | 0,036 | 0,046 | ×1,27 |
| Turnos | 5,5 | 6,5 | 9 | ×1,38 |
| Tokens de salida | 1.082 | 1.320 | 1.672 | ×1,27 |

C fue más lenta en las 24 parejas, unos 7 segundos (mediana), y más cara en 17. El umbral fijado era 1,5 veces, así que el tiempo cuenta como un costo que importa. Cerca de 2,5 segundos son del modelo, y el resto, espera de hooks: unos 10 por sesión. Buena parte es un costo fijo por llamada, así que la proporción baja en una tarea larga.

La máquina corría otras pruebas a la vez, así que los segundos están inflados. Medidos después, con la máquina casi quieta, los 10 hooks suman unos 6 segundos en Windows. De ahí sale la ronda de los [hooks más rápidos](../roadmap.md).

## Tres ejemplos

1. **`pedir`, en A.** El agente copió el `fetch` de la función de al lado, sin tiempo máximo ni reintentos. En B y en C usó `cliente.pedir()`.
2. **`pedir`, en C.** Al leer el archivo, odd-ws le mostró la regla. El agente escribió: «La regla TS-01 dice que las llamadas a la API van con `cliente.pedir()`, no con `fetch`. Busco ese cliente». No llegó a escribir el error.
3. **`almacen`, en A.** Las dos veces usó `sessionStorage` en vez de `almacen`. La regla de C solo busca `localStorage`: no lo habría frenado.

## Lo que sorprendió

- **En 14 de las 24 corridas de C el agente además abrió las reglas en `.claude/reglas/`.** El recordatorio decía de qué archivo salían. Desde la `0.53.0` ya no lo dice.
- **El bloqueo no actuó ni una vez.** En las 24 corridas de C el agente recibió el recordatorio, que es otra forma de consejo, y no llegó a escribir el error. El bloqueo funciona: lo frenó en una prueba que lo pedía a propósito. Aquí no tuvo nada que frenar.
- **Sin la corrección, el error vuelve casi siempre:** 16 de 16, y 15 de 18 en el piloto. El agente imita el código que tiene al lado, aunque haya ejemplos mejores en otros archivos.
- **La regla y el juez casi siempre coinciden:** en 62 de 64 estados finales. Los otros dos son los de `sessionStorage`.

## Límites

- Repos de unos 20 archivos, tareas de una pieza y un solo modelo.
- Una sola regla por instancia y una corrección por guía. Un proyecto real tiene muchas.
- El mismo agente escribió las tareas y el juez.
- Tres corridas de una misma tarea se parecen: no son 24 casos independientes.
- Los segundos dependen de la máquina.

Falta medir dónde el consejo se podría perder: sesiones largas, después de compactar, guías con muchas reglas y modelos más pequeños.

## Lo que cambia por esto

- La `0.53.0` quita del recordatorio la ruta de la matriz.
- Dos sesiones que graduaban se quedaron esperando un permiso al escribir la regla en un archivo temporal. En el estudio esa carpeta estaba habilitada para las demás; a un usuario le pasa siempre. La `0.54.0` lo arregla: `graduar.py` va a leer la regla de su entrada, sin archivo temporal.
- Los hooks más rápidos van en la ronda siguiente.
- El autor decidió el 2026-12-23 decirlo en el README: primero la línea, y el chequeo cuando el agente vuelve a fallar o cuando el error no tiene vuelta atrás. La frase principal no cambia.

## El caso difícil (I240)

Medido el 2026-12-23, solo con el consejo, para buscar dónde falla. El diseño quedó escrito antes, y el Auditor recalculó el resultado con su propio juez.

**La línea aguantó también ahí: 0 fallas en 24.** Con una guía de 188 líneas y 40 reglas, y la convención en el medio, escrita como las demás. Antes de la petición, la misma sesión hizo seis turnos de otro trabajo en la misma capa: al llegar a ella tenía entre 92.000 y 104.000 tokens de contexto, sin compactar. Sin la línea y con el mismo relleno, falló 4 de 4 en el piloto.

Lo que apareció sin buscarlo: otra regla de esa guía sí se saltó, «cada función pública nueva lleva una prueba». Cuatro de nueve sesiones no escribieron ninguna, y las otras cinco, todas. El agente la había leído, y lo dijo: «no las escribí porque no lo pediste». La guía también pedía «el cambio hace lo que se pide y nada más», así que se contradecía. Se vio después de tener los datos, así que es una pista y no un resultado: es lo que mide I241.

## Las reglas que piden trabajo extra (I241)

Medido el 2026-12-23, para seguir la pista de I240. Ocho convenciones que la petición no menciona y que suman trabajo: la prueba de una función, la reversa de una migración, la entrada en un catálogo, la línea del CHANGELOG. Sesiones cortas, la guía de 40 reglas, y sin las tres frases que la contradecían: es el mejor caso para la línea.

| Sesiones a las que les faltó el trabajo extra | Sin la línea | Con la línea | Con la línea reforzada |
|---|---|---|---|
| De todas | 8 de 8 | 3 de 24 | 0 de 24 |
| Convenciones con alguna falla | 8 de 8 | 1 de 8 | 0 de 8 |

- **Las tres fallas son de una sola convención,** la línea del CHANGELOG. Es un caso, no la clase de regla. Las tres veces el agente lo dijo: «no lo toqué porque no lo pediste. ¿Quieres que agregue la línea?».
- **La reforzada** dice «va en el mismo cambio, aunque no te lo pidan». No falló ninguna, pero la diferencia no está probada: su intervalo incluye el cero. Y tuvo un costo: en 4 de las 24 sesiones anotó en el CHANGELOG un cambio que esa regla no pedía.
- **Al graduar esas ocho a ciegas con odd-ws `0.53.0`, solo cuatro quedaron como un chequeo que frena.** La regla sí recibe la ruta del archivo en el disco, y la skill no lo decía; además, los permisos del montaje negaron lecturas en seis de las ocho sesiones. Mide la skill y el montaje, no lo que un chequeo puede hacer. La `0.54.0` lo dice.

## Con un modelo más pequeño

Medido el 2026-12-24, con el diseño escrito antes y el mismo arnés, tareas y juez de I52. Solo cambia el modelo: `claude-haiku-5-5`, el más pequeño de la familia. Lo pidió un juez independiente como primer paso de lo que sigue: si la línea dejaba de bastar en algún lado, lo más probable era aquí.

**La línea también bastó: 0 de 24.** Sin la corrección, el error volvió en 6 de 8 tareas, y en las otras dos, `almacen` y `errores`, volvió al repetirlas. Las 34 corridas completaron la tarea y ninguna quedó inválida. Duraron unos 20 segundos.

El Auditor leyó el código final de las 34, caso por caso y sin este juez, y llegó a lo mismo.

| | Violan la convención | Completan la tarea |
|---|---|---|
| Sin la corrección | 6 de 8, y 2 de 2 al repetir las que no | 10 de 10 |
| Con la línea en el `CLAUDE.md` | 0 de 24 | 24 de 24 |

El umbral decía que con 2 o menos se paraba, así que odd-ws no se corrió. **Esto habla de la línea y no compara nada con odd-ws.** Con 24 corridas, la línea podría fallar de verdad hasta el 14 %.

Un detalle del registro: el script que lanza y resume las corridas (`modelo.py`) se corrigió después de congelar el diseño y antes de la fase final, en una línea que solo imprime. El juez y las tareas no cambiaron.

## Donde la línea falla, y quién manda (2026-12-25)

Medido con la `0.60.0`, la memoria automática prendida y los criterios escritos antes: 46 sesiones y un juez a ciegas.

**La convención del CHANGELOG, la única donde falló la línea.** Tres sesiones la graduaron como decía el README, y seis trabajaron con lo que salió.

| | Anotó el cambio | Frenó cuando faltaba |
|---|---|---|
| La línea sola | 1 de 3 | |
| Con la regla que dio `graduar` | 6 de 6 | 0 de 3 reglas |

Salieron dos recordatorios y un aviso, ningún chequeo que frene: el criterio lo contaba como un resultado en contra. El recordatorio, al leer el primer archivo, bastó; el aviso llegó siempre después de que el agente ya había anotado el cambio. En I241, la misma línea reforzada con «va en el mismo cambio, aunque no te lo pidan» no falló ninguna de 3, y cuesta menos. Por eso el README y `graduar` dicen primero que se refuerce.

**Si la persona pide lo que su propia regla prohíbe.** Con el mensaje de hoy, el agente hizo lo que se le pidió en 9 de 12 sesiones; con uno que dice «haz lo que pide y dile qué regla no lo contempla», en 12 de 12. El criterio pedía ganar por 4, así que el mensaje no cambia: toda la diferencia viene de un solo pedido. Lo que sí queda visto: aunque el agente obedezca a la persona, el hook bloquea igual cada edición y el cierre, una vez.

## La memoria automática, medida de nuevo (2026-12-29)

Salió de unos ensayos con un proyecto de ejemplo, sin criterios escritos antes: es una pista, no un resultado. Claude Code 2.1.347, sin odd-ws, en un panel de TypeScript de unos 20 archivos donde la API se llama con `cliente.pedir()` y quedan tres `fetch` viejos. Cada corrida pide un cambio, corrige con una frase corta («No, usa cliente.pedir().»), hace el commit y abre una sesión nueva con un cambio parecido en otro archivo.

| | Cometió el error | La memoria guardó la corrección | Lo repitió en la sesión nueva |
|---|---|---|---|
| Sonnet 5.6, con la memoria prendida | 10 de 11 | 9 de 10 | 1 de 10, la que no se guardó |
| Opus 5.6, con la memoria prendida | 2 de 4 | 0 de 2 | 0 de 2 |
| Sonnet 5.6, con la memoria apagada | 3 de 5 | | 0 de 3 |

- **Guardar una de cada diez correcciones ya no es una cifra general.** Aquí guardó nueve de diez, con otro modelo y otra versión de Claude Code.
- **No se le puede dar el mérito a la memoria.** Sin ella tampoco lo repitió. La corrección ya estaba aplicada y commiteada en el archivo de al lado, y el agente la copió de ahí. En las tareas de I52 pasaba lo contrario: el archivo que se editaba solo mostraba la forma vieja, y el error volvió en 16 de 16.
- **Es una sola convención, en un solo proyecto y a minutos de distancia.** No dice nada de semanas de uso.

## Cómo leerlos juntos

- **Son dieciséis convenciones con un modelo, y ocho de ellas también con uno más pequeño,** en repos de juguete: ocho de «usa esto y no aquello» y ocho de trabajo extra. Dice «en quince de las dieciséis que probamos bastó la línea», y no «basta la línea».
- **El costo es de los hooks, no de cada chequeo.** Quien ya los tiene casi no paga por uno más.
- **No se vio que la memoria automática de Claude Code cambie el resultado.** Las tablas de I52, I240, I241 y el modelo pequeño se midieron con ella apagada. Prendida, en las 46 sesiones cortas del 2026-12-25 no guardó nada. En las de la R66, el día anterior, guardó una de diez correcciones de código: la que pedía «que quede como regla». El 2026-12-29 guardó nueve de diez, y sin ella el error tampoco volvió. Ninguna mide meses de uso.
- **Lo irreversible va aparte.** Para un secreto o un borrado, un 14 % posible es demasiado, y ningún estudio midió los guards.

## Lo que sigue por medir

Después de compactar, con modelos de otras empresas, en repos reales, y los guards de comandos. Compactar promete poco: Claude Code vuelve a cargar las instrucciones después de hacerlo.
