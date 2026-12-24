# Lo que dice el uso real

Medido el 2026-12-24 sobre la `0.57.0` (R66, [uso-real](../tasks/uso-real.md)). Los estudios de antes usaron repos de juguete. Este mira tres cosas: las sesiones de un autor en sus proyectos, sus comandos y sus instancias, y cuatro personas simuladas en repos públicos.

## Dos semanas de trabajo de verdad

| | Un proyecto en `completo` | Un proyecto en `controles` |
|---|---|---|
| Mensajes del autor | unos 230 | unos 130 |
| Correcciones al agente | 12 | 20 |
| Se volvieron regla | 4, en tickets chicos; 0 de 8 con un ticket grande abierto | 0 |
| El agente ofreció guardarla | en los tickets chicos | nunca |

- **La memoria del agente ya hacía buena parte del trabajo.** En el segundo proyecto guardó 7 correcciones sola, y ninguna de las 6 que cargaban se repitió.
- **De esas 20, solo 2 podían ser un chequeo.** 11 cabían en una línea, y 7 eran de gusto o de producto.
- **La revisión sí encontró cosas:** 165 hallazgos en la primera ronda, 142 corregidos, y unos 40 cambian algo que se ve. A cambio, revisar y corregir gastó 2,4 veces los tokens de escribir.
- **Proponer guardar por un commit `fix(`** habría salido 63 veces y acertado una. Salió en la `0.58.0`.
- **El porqué de las líneas reemplazadas** salió 3.030 veces, con 2 usos visibles. Eso fue con la `0.36.0`: la `0.43.0` ya había quitado cerca del 90 %, y con el código de hoy habrían sido 328 como mucho. Aun así, ya no viene prendido: sumaba unos 0,3 s por edición.

## 23.293 comandos

El guard frenaría 230. Son 192 de más, 36 discutibles o de medir después, y 9 con razón contando las preguntas. De los de más, 155 eran el agente borrando su propia carpeta temporal, que desde la `0.58.0` pasa. Ningún agente intentó un push forzado, y en los proyectos que tenían odd-ws no evitó ninguna pérdida: es un seguro, no algo que se use a diario.

## Tres instancias viejas

De la `0.13`, la `0.34` y la `0.36` a la vigente, sin perder reglas, tickets ni recibos. Lo que falló fue decir «al día» con una copia sin fusionar, y un aviso que tres de tres veces mandó al agente a otra tarea.

## Cuatro personas en repos públicos

`cli/cli` (Go), AntennaPod (Java), eShop (C#) y `vuejs/core` (TypeScript), con 61 turnos y 31 sesiones de control:

| La corrección quedó… | Repitió el error |
|---|---|
| En ningún lado | 6 de 10 |
| En una línea del `CLAUDE.md` | 0 de 15 |
| En una regla de odd-ws | 0 de 5 |

El chequeo no frenó ningún error de verdad: las cuatro veces que actuó fue sobre código que la persona había pedido. Lo que evitó repetir fue el texto de la regla, que el agente lee antes de escribir. Los hooks sumaron entre el 15 % y el 21 % del tiempo.

## Lo que queda por saber

- Es un solo autor, con versiones de la `0.7` a la `0.36`. Nadie de afuera lo ha usado una semana.
- Los controles son pocos: 0 de 15 deja lugar a un 22 % de fallas.
- Si el chequeo puede correr una sola vez, al terminar el turno. En la semana en `completo`, mirando cada edición bloqueó 18 veces por 2 incidentes y dio 26 avisos falsos, porque miraba trabajo a medias. Al terminar habrían sido 2 bloqueos y 1 aviso falso. Se probó con 48 sesiones, y por ahora se queda en cada edición ([chequear al terminar](chequear-al-terminar.md)).
