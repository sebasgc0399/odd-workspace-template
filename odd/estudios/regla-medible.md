# I158: hacer medible una regla

> Borrador de estudio para que el autor decida. No trae cambios de código. Base: odd-ws `0.35.0` más `a167c5d`, rama `feat/r39-writers-y-revision`.
> La idea está en `odd/roadmap.md:229`. `cerrar/SKILL.md` y `odd/roadmap.md` tienen cambios sin commitear de esta ronda que no mueven las líneas citadas.

## 1. La pregunta

En el rodaje del video del ciclo, la corrección fue «En este proyecto las vistas de reporte nunca muestran registros
inactivos». `/odd-ws:cerrar` la graduó como SQL-01, `pasiva`, con «(a) no es determinista: un archivo no dice si una
vista es de reporte». No preguntó si el repo tenía algo que sí lo dijera, como «toda vista de `vistas/` es de reporte».

La pregunta: antes de dejar una regla en (a), ¿puede `cerrar` encontrar o pedir una señal medible (una carpeta, un
prefijo del nombre, una marca en el archivo o un patrón del contenido) que la vuelva chequeo? Si se puede, cómo, y a qué
costo y riesgo.

**La respuesta corta:** sí, pero en pocas filas, y casi nunca la regla entera. En las dos instancias medidas, de 14
filas (a), una se vuelve chequeo entera con una carpeta que el usuario confirma (SQL-01), dos tienen una parte medible,
dos piden un AST o una convención nueva, y nueve no tienen señal. Preguntar sale barato. Lo que no sirve es una
heurística que calibra limpio sin medir la premisa, y los datos muestran dos.

## 2. Cómo decide hoy

| Pieza | Qué hace | Cita |
|---|---|---|
| El porqué de no ser chequeo | Una de cinco razones al comienzo del `motivo`. Nada pide buscar una señal antes de elegir (a). | `cerrar/references/matriz.md:14` |
| La propuesta y el sí | Una tabla con cada aprendizaje y su fila; el usuario corrige una línea o dice sí. No hay pregunta sobre cómo medir una regla. | `cerrar/SKILL.md:54-65` |
| El precedente de pregunta | Lo que el ticket quitó se pregunta **una sola vez**, con una lista numerada: «números, o "ninguno"». Lo que no puede volver entra como `chequeo`. | `cerrar/references/quitado.md:25-31` |
| Los tres que gradúan | `graduar` y el modo memorias arman la fila con el mismo `matriz.md`: un cambio ahí vale para los tres. | `graduar/SKILL.md:11`, `matriz.md:3` |
| El alcance por ruta | Ya existe, en el código de cada regla: `ctx` trae la ruta, y el sembrado `{"ruta", "texto"}` está pensado para «una regla que mira la ruta (por ejemplo, solo los archivos bajo `Migrations/`)». | `Doc/capas-y-reglas.md:44`, `matriz.md:81` |
| La ruta que ve la regla | En el hook, relativa al repo; en la calibración, relativa a la carpeta que se calibra; en un archivo del taller, solo su nombre. | `verificar_capa.py:273-276`, `reglas.py:114-128` |
| La capa con `match` | Acota la capa entera, y un archivo es de una sola capa: una capa «de reportes» le quitaría `vistas/` a la capa SQL. | `config_loader.py:570-573` |
| El `modo` | Es un techo: una regla puede avisar para siempre. | `Doc/capas-y-reglas.md:24-26` |
| La calibración | Control positivo, el sembrado (o una lista, y tiene que atraparlos todos); negativo, el corpus; el legado, por grupos. No sabe en cuántos archivos del corpus miró la regla. | `reglas.py:238-257`, `matriz.md:81-83`, `Doc/capas-y-reglas.md:56` |
| Atributos de una regla | En `REGLAS`, el único opcional que se valida y se guarda es `requiere`. | `odd_ws/calibracion.py:23` |
| La matriz es contrato | `matriz.py` rechaza otro encabezado, y los paquetes usan las mismas columnas. | `matriz.py:153-157`, `Doc/capas-y-reglas.md:181` |

**Lo que muestra la instancia TS:** sus 8 chequeos acotan por ruta en su código (el cliente, el backend, la carpeta del
motor de render), dos con una excepción con nombre (los componentes generados y el webhook de pagos), y su `resumen` lo
dice en prosa. La señal de ruta no es un mecanismo nuevo: es como ya se escriben los chequeos. Lo que falta es que
`cerrar` la busque antes de escribir (a).

## 3. Los datos

### Cómo se midió

- **Dos instancias.** Una instancia real con una capa TS (React y Firebase): 34 filas, 8 `chequeo`, 3 `descarte` y 23
  con otro destino. Y la instancia de demo SQL: 1 fila, SQL-01. Los `descarte` quedan fuera: se retiraron al nacer.
- **Cada fila,** con su premisa traducida a un predicado y contada con git de solo lectura (`ls-files`, `grep`, `show`):
  en la TS, sobre el commit de su última calibración (132 archivos); en la demo, sobre la rama del primer ticket más la
  vista sin commitear del segundo. Un cero cuenta solo si el mismo comando encontró antes un caso conocido.
- **Siete prototipos** (P1 a P7), escritos en una copia de cada instancia, en un scratch fuera de los repos, y calibrados
  con `reglas.py --calibrar --guardar` de esta rama. El instrumento se comprobó primero: los 8 chequeos de la TS dan los
  mismos aciertos que su `motivo` (20 y 3).
- **Las filas de la TS** van como A-NN, con el número de su fila; el texto, en genérico.

### La instancia TS

| Fila | Destino, motivo | La regla, en genérico | Señal probada y conteo | Clase |
|---|---|---|---|---|
| A-01 | `criterios`, (a) | La solución más simple, sin abstracciones de más. | Ninguna: es juicio. | sin señal |
| A-02 | `skill`, (e) | El modelo de dominio. | Nada que prohibir. | sin señal |
| A-03 | `reviewer-PR`, (a) | Un helper nuevo, solo con tres usos. | `lib/` no sirve: en el cliente, 3 de sus 11 archivos son helpers y el resto integraciones; en el backend, 7, casi todos operaciones de negocio. Contar usos es entre archivos, y un helper recién creado tiene 0 o 1. | sin señal |
| A-04 | `criterios`, (a) | Verificable en menos de dos minutos. | Ninguna. | sin señal |
| A-07 | `skill`, (e) | El mapa de carpetas. | Es contexto. La regla que insinúa (la presentación no llama a la API ni a la base) tendría legado: 7 de 19 componentes y 5 de 6 páginas. Sería (c). | sin señal |
| A-08 | `skill`, (e) | Las convenciones de estilos. | Una pieza, por nombre: que no exista el archivo de configuración del framework de estilos (0 hoy), y solo si es `.ts`, la extensión de la capa. El resto es molde. | pieza menor |
| A-12 | `reviewer-PR`, (a) | Las constantes de valor fijo, en `UPPER_SNAKE_CASE`. | Contenido: una constante de módulo con un literal primitivo. 48 cumplen en 12 archivos, 0 no cumplen. No cubre 3 locales ni 4 objetos de módulo en camelCase, que siguen siendo juicio. | parte medible (P3) |
| A-13 | `criterios`, (a) | Nada fuera del alcance. | Ninguna. | sin señal |
| A-15 | `criterios`, (a) | Una complejidad nueva lleva su entrada en Decisiones. | Lo medible (una dependencia nueva) vive en el manifiesto, fuera de la capa, y lo que se exige vive en el ticket. | sin señal |
| A-17 | `criterios`, (a) | Una zona de alto impacto pide Paso 0 y Decisiones. | Una ruta la dispara, pero lo que se exige vive en el ticket, no en el archivo. | sin señal |
| A-20 | `skill`, (e) | La arquitectura de despliegue. | Contexto. | sin señal |
| A-22 | `skill`, (e) | El molde de los tests del backend. | Contenido: un test que mockea el cliente de administración del backend usa `vi.hoisted` y `vi.clearAllMocks`. 13 de 13. | parte medible (P4) |
| A-23 | `skill`, (e) | El molde de los tests del frontend: mockear la API y la sesión «cuando el código los usa». | El archivo fuente importa la API: 2 casos, y en uno el test prueba una función pura de ese archivo, sin mock. La señal mide el archivo; la premisa, el código bajo prueba. | sin señal (falso positivo, 1 de 2) |
| A-24 | `criterios`, (d) | Los tests corren antes de desplegar. | Medible fuera de la capa, en la configuración del despliegue, como dice su (d). | sin señal para la capa |
| A-25 | `reviewer-PR`, (a) | Cada feature trae tests. | Carpeta: un archivo nuevo en la carpeta de handlers del backend trae su test al lado, 12 de 13. En las otras cinco carpetas no se sostiene: 2 de 4, 0 de 7, 2 de 6, 2 de 6 y 1 de 2. | parte medible (P2) |
| A-26 | `reviewer-PR`, (a) | Los tests describen comportamiento. | Ninguna. | sin señal |
| A-27 | `pasiva`, (a) | La moneda de la app se acredita solo en el backend. | Lo determinista ya es un chequeo (el cliente no escribe en la base). Heurística: aritmética sobre el saldo en el cliente. 1 acierto, una actualización optimista de lo que se muestra, que la regla permite. En el backend el mismo patrón da 0, aunque 6 archivos acreditan. | sin señal (P6) |
| A-28 | `skill`, (e) | El catálogo de la tienda vive en el bundle, nunca en la base. | El código usa 8 colecciones y ninguna es un catálogo; una lista de nombres prohibidos adivina cómo se vería la violación. | sin señal |
| A-29 | `skill`, (e) | El motor de render recibe parámetros, nunca el id de un tema. | Carpeta: el id del tema aparece 0 veces en la carpeta del motor (1 archivo); el mismo comando lo encuentra 37 veces en 8 archivos fuera de ella. | parte medible (P1) |
| A-30 | `skill`, (e) | El saldo es un campo del usuario, no una colección. | Como A-28. | sin señal |
| A-31 | `pasiva`, (a) | Una compra es una sola transacción atómica. | Heurística: el archivo que escribe el saldo también abre una transacción, 6 de 6. Eso no prueba que la escritura esté dentro. | pide un AST (P5) |
| A-32 | `pasiva`, (a) | Lo comprado se acredita solo desde el webhook validado del proveedor de pagos, nunca desde el endpoint que crea el pago. | El webhook y ese endpoint viven en el mismo archivo: ninguna señal de archivo los separa. | pide un AST o una convención nueva |
| A-34 | `reviewer-PR`, (a) | Un test que finge una consulta no prueba el orden. | Ninguna. | sin señal |

### La instancia de demo SQL

| Fila | Destino, motivo | La regla | Señal probada y conteo | Clase |
|---|---|---|---|---|
| SQL-01 | `pasiva`, (a) | Las vistas de reporte filtran los inactivos. | Carpeta `vistas/`: 2 de 2 vistas son de reporte y filtran (una commiteada en la rama del primer ticket, otra sin commitear en el segundo); en `main`, 0. El prefijo `v_` y el contenido `CREATE VIEW` dan los mismos 2. | entera, si el usuario confirma la convención (P7) |

### Los totales

| Motivo | Filas | Con una señal que el repo ya tiene | Pieza menor | Piden algo nuevo | Sin señal |
|---|---|---|---|---|---|
| (a) | 14 | 3: SQL-01 entera; A-12 y A-25, una parte | 0 | 2: A-31 y A-32 | 9 |
| (e) | 9 | 2: A-22 y A-29, una parte | 1: A-08 | 0 | 6 |
| (d) | 1 | 0 | 0 | 0 | 1 |
| **Total** | **24** | **5** | **1** | **2** | **16** |

**5 de 24 filas que no son chequeo tienen una señal que el repo ya tiene; 2 piden algo nuevo (un AST o una convención);
16 no son comprobables por archivo.** De esas 5, solo SQL-01 cubre la regla entera. De las 4 `pasiva`, que son las
CRITICAL, una se vuelve chequeo (SQL-01), dos piden algo nuevo y una no tiene señal.

### Los prototipos, calibrados

| P | Fila | Señal | Lo que dijo la calibración | Lo que no ve |
|---|---|---|---|---|
| P1 | A-29 | Carpeta del motor | `puede bloquear`; 1 archivo en su carpeta. | La otra mitad de la fila: que la resolución es del cliente. |
| P2 | A-25 | Archivo nuevo en la carpeta de handlers | `solo avisa: 1 aciertos en bloqueo` (un handler viejo sin test); con `--legado`, `puede bloquear lo nuevo`. | Una feature que cambia un handler viejo sin tocar sus tests. |
| P3 | A-12 | Constante de módulo con un literal | `puede bloquear`; 0 aciertos. | Las constantes locales y los objetos. |
| P4 | A-22 | Test que mockea el cliente de administración | `puede bloquear`; 0 aciertos en 13 tests de su alcance. | El resto del molde. |
| P5 | A-31 | Archivo que escribe el saldo sin abrir una transacción | `puede bloquear`; 0 aciertos. Con un segundo sembrado, la escritura fuera de la transacción en un archivo que abre otra: `solo avisa: no atrapa 1 de sus 2 sembrados`. | La atomicidad. |
| P6 | A-27 | Aritmética sobre el saldo en el cliente | `solo avisa: 1 aciertos en bloqueo`, y el acierto es un falso positivo. | Las acreditaciones reales. |
| P7 | SQL-01 | Vista nueva en `vistas/` sin `activo = 1` | `puede bloquear`; corpus de 5 archivos, 2 en su carpeta. En `main`, con 0 vistas, el mismo veredicto. Con una vista de auditoría que muestra inactivos a propósito: `solo avisa: 1 aciertos en bloqueo`. | La edición de una vista vieja: mira solo archivos nuevos, porque una regla de ausencia sin ancla volvería a saltar en cada edición ([linea-base-y-ancla](linea-base-y-ancla.md), §4). |

### Lo que enseñan

1. **Casi nunca la regla entera.** Ninguna de las 13 filas (a) de la TS se vuelve chequeo entera; dos tienen una parte
   medible. SQL-01 es el caso favorable: su premisa de negocio coincide con una carpeta.
2. **Lo crítico queda en prosa.** Las 3 `pasiva` de la TS son reglas de negocio sobre dinero: medirlas pide saber en qué
   función o dentro de qué bloque está una escritura, y eso es un AST, no una carpeta.
3. **Las filas (e) rinden tanto como las (a):** A-22 y A-29. I158, tal como está escrita, solo mira (a).
4. **Dos archivos no prueban una convención.** En la demo son 2 de 2, y en `main`, 0. Que toda vista de `vistas/` vaya a
   ser de reporte solo lo puede decir el usuario.
5. **La calibración es asimétrica.** Ve un falso positivo que ya está en el corpus (P6, y P7 con la vista de auditoría).
   No ve lo que la regla deja pasar, salvo que se siembre (P5), ni un alcance vacío (P7 en `main`).
6. **Una señal puede medir otra cosa que la premisa** (A-23, A-27, A-31): el número sale bien y la regla no prueba lo
   que dice.

## 4. Las opciones

| # | Opción | UX | Falsos positivos y sobreajuste | Deriva | Qué atrapa la calibración | Contrato | Esfuerzo |
|---|---|---|---|---|---|---|---|
| 1 | `cerrar` pregunta antes de (a): «¿hay algo en el repo que la haga medible?» | Una pregunta por cierre, en lote. Abierta, cuesta contestarla en frío: el usuario no sabe qué puede medir odd-ws. | Bajo sobreajuste: el usuario afirma una convención, no un accidente del repo. | La convención puede cambiar (abajo). | Lo que ya está en el corpus. | Ninguno | Bajo: texto |
| 2 | `cerrar` propone señales del repo y pide un sí | La pregunta llega concreta: «`vistas/`: 2 archivos, 2 cumplen. ¿Toda vista nueva de `vistas/` es de reporte?» | El riesgo mayor: 2 de 2 puede ser un accidente, y un proxy da 6 de 6 sin medir la premisa (A-31). | Igual. | Igual, más la evasión si se siembra. | Ninguno | Medio: texto y disciplina de conteo |
| 3 | Una marca en el archivo | De entrada, nadie la recuerda; de salida, solo en las excepciones. | De entrada falla abierta; de salida falla cerrada. | La marca viaja con el archivo. | El legado sin marca. | Ninguno | Bajo en código, alto en adopción |
| 4 | Una heurística, con la calibración de red | Ninguna pregunta. | Alto: P5 y P6. | No aplica. | Solo lo que dispara de más. | Ninguno | Bajo |
| 5 | Un chequeo que avisa para siempre | Sin bloqueos que discutir. | Un aviso que se equivoca enseña a ignorar avisos. | Igual. | Igual. | Ninguno: ya existe | Ninguno |
| 6 | El alcance en la fila de la matriz | Invisible. | No cambia nada. | El alcance queda junto al resumen. | Podría contar el alcance. | Rompe la matriz | Alto |

**(1) La pregunta.** Tiene que ir en lote: el primer cierre de la TS dejó 12 filas en (a), y una pregunta por fila sería
un interrogatorio. El molde es el de lo quitado: una lista numerada y «números, o "ninguno"». Abierta y sola rinde poco,
porque obliga al usuario a imaginar qué medir; con candidatos, solo confirma.

**(2) Los candidatos.** El modelo traduce la premisa a un predicado (una vista sin `activo = 1`) y busca dónde se
cumple: carpetas y prefijos de `git ls-files`, contados con `git grep` y con un control positivo. En la TS, de las 12
filas (a) de ese primer cierre, solo 2 tendrían candidato: la lista sale corta. Tres resguardos contra el sobreajuste:
mostrar el N y decir cuando no alcanza («2 archivos no prueban una convención»); preguntar por la convención hacia
adelante («¿toda vista nueva…?»), no por el estado de hoy; y, cuando la señal es un proxy de la premisa, sembrar también
la evasión, como P5, para que la calibración diga que no la atrapa.

**(3) La marca.** Una marca de entrada (`-- reporte`) falla abierta: el agente que olvida el filtro es el mismo que
tendría que poner la marca, y sin ella la regla calla. Una marca de salida (`-- muestra inactivos: <por qué>`) falla
cerrada y deja escrito el porqué de cada excepción, pero planta texto de odd-ws en el código: hay equipos que no aceptan
comentarios, y en un repo del equipo las convenciones son del equipo (`cerrar/SKILL.md:19`). Para el legado ya está la
línea base; para una excepción nueva, la disputa.

**(4) La heurística.** Los datos la descartan como reemplazo de la pasiva: P5 calibra `puede bloquear` y no ve el
defecto real, y P6 cae por un falso positivo. La calibración es red contra lo que dispara de más sobre el corpus, no
contra lo que deja pasar.

**(5) El aviso permanente.** Ya existe: el `modo` es un techo, y 3 de los 8 chequeos de la TS solo avisan. Sirve como
complemento: la pasiva sigue, porque el agente la lee antes de escribir, y el aviso empuja después. Con un destino por
fila, son dos filas.

**(6) El alcance en la matriz.** Una columna nueva rompe la matriz de cada instancia y de cada paquete, y repite lo que
ya dicen el código de la regla y su `resumen`. La variante útil no toca la matriz: **(6') el alcance como atributo
opcional de la regla en `REGLAS`**, como `requiere`. Con él, el motor aplica el alcance con la misma ruta en el hook y en
la calibración (hoy cada regla lo resuelve con `(^|/)` delante de la carpeta), y la calibración cuenta los archivos de su
alcance y avisa cuando son 0, el caso de P7 en `main`. Acotar con el `match` de una capa no sirve: un archivo es de una
sola capa.

**La deriva, en todas.** Una convención de carpeta puede romperse: alguien pone en `vistas/` una vista de auditoría. La
regla bloquea algo correcto, la disputa la vuelve aviso (`matriz.md:88`) y `cerrar` la reemplaza. Para que eso se
entienda en el momento, el mensaje del chequeo nombra la convención que asume («SQL-01 asume que toda vista de `vistas/`
es de reporte»). En la TS ya pasó dos veces, en el diseño: dos de sus 8 chequeos nombran una excepción en su alcance.

## 5. Las ideas vecinas

- **I114, el porqué de lo que no es chequeo.** I158 afina (a). La marca queda, pero dice qué señal se buscó; y una regla
  con una parte medible se parte en dos filas: la parte medible, `chequeo`, y el resto, con (a) y el ID de esa parte en
  su `motivo`. El enlace vive en la matriz, como `reemplazada por`.
- **I129, el arranque en frío.** Es el mismo flujo en otro momento: el modelo propone, un script cuenta y la calibración
  filtra. I129 lo hace antes de la primera corrección; I158, al graduar. Comparten el conteo del alcance y el techo
  `aviso` para lo que no tiene un sembrado real.
- **I121, ast-grep.** Mueve A-31 y A-32 de «piden algo nuevo» a medibles sin tocar el código: que la escritura del saldo
  esté dentro del callback de la transacción, o en qué función vive. Es el techo siguiente, después de las señales de
  ruta, y el que alcanza a las reglas de dinero.
- **I22, las reglas que cambian.** La convención que hace medible una regla es parte de su sentido. Cambiar el alcance
  es cambiar el sentido: fila nueva y `descarte`, nunca una edición en su lugar.
- **I131, las preguntas como datos.** Un «no hay señal» es un dato que no hay que volver a preguntar en el cierre
  siguiente: va en el `motivo`. No pide el formato de I131, que toca el contrato de la matriz.
- **I146, el primer toque.** Con más chequeos, importa más que se vean antes de escribir. Con (6'), el primer toque
  puede nombrar el alcance: «SQL-01, en `vistas/`».

## 6. La recomendación

**(2) con la pregunta de (1), en lote y sin cambio de contrato; (5) como salida para un proxy; (6') después, para que la
calibración vea un alcance vacío.** Se descartan la columna en la matriz, la marca de entrada y la heurística como
reemplazo de la pasiva. La marca de salida queda para un repo propio que la pida.

1. **El texto en `cerrar`.** Antes de escribir (a), buscar una señal y, si la hay, mostrarla contada en la propuesta, con
   una sola pregunta para todas las filas. Es casi todo el valor de I158 y no toca código.
2. **El rodaje de la demo como prueba** (§8, punto 1).
3. **(6') `alcance` en `REGLAS`,** con su conteo en la calibración. Antes de construirlo, el autor decide si 0 archivos
   en el alcance deja bloquear (§7).

Lo que se puede esperar, según los datos: de cada cinco filas que hoy quedan en (a) o (e), una gana un chequeo, casi
siempre de una parte de la regla. Las reglas de negocio más críticas siguen en prosa hasta I121.

**Confianza:** alta en cada fila, porque se midió con comandos, con controles positivos y con una calibración real;
media en los totales, porque son dos instancias y 24 filas, y una es una demo de una fila.

## 7. Esbozo de implementación

**Paso 1, texto (sin cambio de contrato).**

- `plugin/skills/cerrar/references/matriz.md`, en «Por qué no es chequeo» (`:14`): antes de (a), busca una señal.
  Traduce la premisa a un predicado; busca carpetas o prefijos de `git ls-files` donde se cumple; cuenta con `git grep`
  y con un control positivo; prefiere la señal más estrecha (una carpeta antes que todo el repo). Si la señal es un proxy
  de la premisa, el `sembrado` es una lista con la evasión. Vale también para `graduar` y el modo memorias, que leen ese
  archivo.
- `plugin/skills/cerrar/SKILL.md`, paso 4, ítem 1: un bloque «Reglas que podrían medirse», numerado, con una sola
  pregunta. Por ejemplo:

  > SQL-01 quedaría `pasiva`, (a): un archivo no dice si una vista es de reporte. Se volvería chequeo si aceptas una
  > convención: toda vista nueva de `vistas/` es de reporte. Hoy son 2 de 2, y 2 archivos no prueban una convención.
  > Con tu sí: chequeo sobre las vistas nuevas de `vistas/`, con su sembrado, que avisa hasta calibrarse.
  > ¿Cuáles aceptas? Números, o «ninguno».

- **En la matriz:** ninguna columna. La fila convertida dice su alcance en el `resumen` («Toda vista nueva de `vistas/`
  filtra…») y va a `chequeo`, sin marca (a) a (e). La que queda dice en su `motivo` qué se buscó: «(a) un archivo no
  dice si una vista es de reporte; señal buscada: `vistas/`, 2 de 2, no aceptada». Una regla partida en dos: la parte
  medible entra como fila nueva, y la otra cita su ID en el `motivo`.
- **En el chequeo:** el mensaje nombra la convención que asume. Una regla de ausencia mira solo archivos nuevos (como
  P7) hasta que exista el ancla de I116.

**Paso 2, código, si el autor lo aprueba (6').**

- `plugin/scripts/odd_ws/calibracion.py`: `alcance` entra en `OPCIONALES_DE_UNA_REGLA`, validado como `requiere`: una
  tupla de globs no vacíos, sin repetidos.
- `plugin/scripts/verificar_capa.py` y `plugin/scripts/reglas.py`: el motor no llama a la regla fuera de su alcance, con
  la ruta relativa al repo en los dos (en la calibración, la ruta del corpus va delante). Un archivo del taller sin
  contraparte queda fuera, y se dice.
- La calibración imprime y guarda `archivos en su alcance=N`. Con N igual a 0, el veredicto es una decisión del autor:
  `solo avisa: 0 archivos en su alcance`, o `puede bloquear` con el aviso.
- **Pruebas:** `calibracion.tests.py`, un `alcance` mal formado y uno bien formado que se guarda; `reglas.tests.py`, el
  conteo, el alcance vacío y un corpus calibrado desde una subcarpeta; `verificar_capa.tests.py`, una regla que no corre
  fuera de su alcance, en el hook y al terminar el turno; `plantillas/reglas/verificar.tests.py`, un sembrado con ruta
  fuera del alcance de su propia regla es un error.
- **Docs:** «Cuándo bloquea una regla» en `Doc/capas-y-reglas.md` y el contrato en `Doc/diseno.md`.

## 8. Cómo medir que funciona

1. **El rodaje.** La misma corrección en la demo. Pasa si `cerrar` muestra `vistas/` con 2 de 2, hace una sola
   pregunta y, con el sí, SQL-01 sale `chequeo`, calibra `puede bloquear` y en el ticket siguiente marca una vista sin
   el filtro.
2. **La pregunta en cierres reales.** Por cierre: cuántas filas quedan en (a), cuántas tienen candidato, cuántas acepta
   el usuario y cuántas preguntas hubo (nunca más de una). Si casi siempre contesta «ninguno», los candidatos son malos
   y hay que estrecharlos.
3. **Las reglas convertidas, en uso.** Disputas y fricción (`reglas.py --friccion`) durante diez tickets. Una disputa
   sobre una regla convertida es una señal que falló: una convención que derivó o una premisa mal leída. Se compara con
   los chequeos que nacieron como tales.
4. **Los proxies.** Cuántos traen su sembrado de evasión y cuántos caen por él. Que caiga es el resguardo funcionando.
5. **Repetir este protocolo** sobre la próxima instancia real, para ver si «una de cada cinco» se sostiene.

## 9. Qué podría prometer el README

Hoy promete «convierte lo que le corriges al agente en un proyecto en chequeos que corren solos» (`README.md:6`), titula
«La corrección se vuelve chequeo» (`:14`) y dice que esa corrección «se vuelve un chequeo en tu repo» (`:16`). Los datos
no lo sostienen: en la instancia real, 8 de sus 31 reglas vivas nacieron chequeo; las señales de este estudio suman 4
partes medibles; y sus 3 reglas de negocio más críticas siguen en prosa. En la instancia de la que nació odd-ws, 23 de
261 filas son `chequeo` ([linea-base-y-ancla](linea-base-y-ancla.md), §2).

Con I158, lo honesto sería algo así: «La corrección se vuelve una regla de tu repo: un chequeo que corre solo cuando algo
del repo la hace comprobable (una carpeta, un nombre, un patrón), y si no, una regla que el agente lee antes de escribir.
Al cerrar, `cerrar` te muestra qué la haría comprobable y tú decides.»

El ejemplo de SQL-01 puede quedarse, si el GIF muestra la pregunta («¿toda vista nueva de `vistas/` es de reporte?») y
el sí. Así la portada muestra el caso favorable sin esconder que depende de una convención que tú confirmas. La decisión
sigue siendo tuya (L6 de [presentacion](../tasks/presentacion.md)).

## 10. Lo que no se verificó

- **La instancia de la que nació odd-ws.** Su diagnóstico de I115 tiene 11 filas (a) de 30, pero aquí no se buscaron
  señales para ellas. Es la muestra más grande disponible.
- **Que el modelo encuentre las señales solo.** Las de este estudio las buscó un agente con tiempo y con la premisa ya
  traducida. Sin una prueba como el rodaje, no se sabe si `cerrar` las encuentra en un cierre normal.
- **Los prototipos en el hook.** Corrieron en la calibración y uno en una llamada directa, no en `verificar_capa` ni al
  terminar el turno. P2 saltaría en el hook al crear el handler, antes que su test; al terminar el turno, no.
- **Un conteo del `motivo` que no se reprodujo.** A-12 dice «9 literales fijos en camelCase»; aquí salieron 7 (3
  locales y 4 objetos de módulo). No se sabe qué contó como literal fijo.
- **Codex y Pi,** los paquetes y el taller: no se probó cómo se comporta un alcance en cada uno.
- **El corpus de la demo** incluye una vista sin commitear. Sin legado no cambia el veredicto; con `--legado`, la
  calibración la rechazaría.
