# Hacer medible una regla y la promesa de la presentación (R45)

Objetivo: que `cerrar` no deje una regla como pasiva sin antes buscar en el repo una señal que la vuelva comprobable, y que el README y la página prometan lo que pasa. Rama `feat/r45-regla-medible`, encadenada después de R44 (arrancó en `b45e8e3` y se pone al día con fast-forwards). Entrega: la `0.38.0`, publicada con el ok del Auditor y el CI en verde. Pruebas: las suites `*.tests.py` de `plugin/scripts`.

## Specs

- **S1** (I158, prioridad alta): **Cerrar, hacer medible una regla.** Antes de dejar una regla como pasiva por no ser determinista (motivo (a)), `cerrar` busca o pregunta una señal que el script pueda medir: una carpeta, un prefijo del nombre o una marca en el archivo. Con ella, la regla se gradúa como chequeo, con su verificador y su calibración. En el rodaje, «las vistas de reporte nunca muestran inactivos» quedó pasiva porque un archivo no dice si una vista es de reporte (`cerrar/references/matriz.md:14`), y `cerrar` no preguntó si el repo tenía esa señal. Es la distancia entre la promesa del README («la corrección se vuelve chequeo») y lo que pasa (L6 de [presentacion](presentacion.md)). El autor pidió analizarlo con rigor antes de hacerlo: un estudio con datos de instancias reales, en `odd/estudios/`.
- **S2** (L6 y L7 de [presentacion](presentacion.md)): la decisión del autor, «Si me parece bien», sobre la propuesta: el titular del README y de la página promete «una regla de tu repo: un chequeo que corre solo cuando algo del repo la hace comprobable (una carpeta, un nombre, un patrón); si no, una regla que el agente lee antes de escribir», y el ejemplo de la portada se queda en SQL-01, con el GIF y el banner mostrando a `cerrar` preguntando por `vistas/` y el sí.

Decisiones, sobre el estudio [regla-medible](../estudios/regla-medible.md):
- `cerrar` propone las señales que encuentra en el repo (una carpeta, un prefijo o un patrón de contenido), contadas y con un caso positivo por cada conteo, en una sola pregunta numerada para todas las filas, como la que ya hace `quitado.md`. Sin cambio de formato en `matriz.csv`.
- Una señal que es solo un indicio de la regla lleva un segundo sembrado con el caso que la evade; si no pasa la calibración, la regla queda pasiva.
- El conteo lo hace un script, no el modelo (I129).
- Fuera de esta versión: el atributo `alcance` en `REGLAS`, que pide antes decidir si una regla con 0 archivos en su alcance puede bloquear.
- S2 (el README, la página, el GIF y el banner) va al final de la versión, cuando S1 exista: el GIF lo regraba la sesión del video.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | delegada (writer): el script del conteo de señales (`senales.py`) y su texto en `cerrar/references/matriz.md`; el paso 4 de `cerrar/SKILL.md` y los docs, inline con lo que propuso | hecha: 17/17 RED→GREEN, 75/75 suites, diferencial de `reglas.py` idéntico | |
| T2 | S2 | inline, al final: README, página, texto alternativo del GIF y del banner; el GIF y el banner, con la sesión del video | en curso: README hecho; la página, preparada para el paso 3 de la entrega; el GIF, el banner y sus textos alternativos, después de publicar | |
| T3 | todas | inline: la versión | pendiente | |
| T4 | todas | la auditoría | pendiente | |

## Log

- **L1** (2026-12-08) El autor, sobre el plan de versiones: «Vale, me parece bien, quiero que trabajes toda la noche en loop y trabaja con el auditor»; después, «Publica cada una» (con el ok del Auditor y el CI en verde) y «sigue trabajando en paralelo».
- **L2** (2026-12-08) T1: el writer dejó `senales.py` como script aparte (reusa `reglas._el_corpus` y `ctx_de`, así ve el mismo corpus que la calibración) en lugar de un modo más de `reglas.py`, que ya tiene un grupo de modos excluyentes; `reglas.py` no cambia y su diferencial contra `b45e8e3` es idéntico. RED 0/17, después 15/17 (faltaba el texto de `matriz.md`), GREEN 17/17. El paso 4 de `cerrar/SKILL.md` dice «Antes de armarlas o de dejar una pasiva» (13290 bytes de 13311). Docs: «Una regla medible» en `Doc/diseno.md`, un ítem en `Doc/capas-y-reglas.md` y otro en `Doc/uso.md`. Con Python 3.12, el del CI: `senales.tests.py` 17/17 y `memorias.tests.py` 46/46.
- **L3** (2026-12-08) T2: el README dice el titular decidido (L7 de [presentacion](presentacion.md)) en el lema, en «La corrección se vuelve regla» (antes «… se vuelve chequeo»; nada enlaza a ese ancla fuera de `odd/`), en la fila «Regla» del glosario y en la de odd-ws de la tabla de capas. La página cambia lo mismo en su descripción, sus tarjetas para redes, el lema, la tarjeta «En tu repo» (ahora «es una regla»), el principio y el glosario; se aplica en la rama `gh-pages` en el paso 3 de la entrega, porque antes salen la `0.35.0`, la `0.36.0` y la `0.37.0`. El GIF y el banner los regraba la sesión del video cuando la `0.38.0` esté publicada (L7), y con ellos cambian su texto alternativo y el pie del GIF.
- **L4** (2026-12-08) Al armar el borrador del CHANGELOG de la `0.38.0` (en el scratch del orquestador, `changelog-0.38.0.md`) salió que la promesa vieja («se vuelve un chequeo que corre solo») sigue en las descripciones de `marketplace.json` y de los dos `plugin.json`, que es lo que se ve en `/plugin` y en el marketplace: entran en T2 con el titular nuevo. También pendiente en T3: `tools/entrega.py:164` dice «Escribí la sección…» (voseo, de antes de esta versión).
- **L5** (2026-12-08) T2: la descripción del plugin en `.claude-plugin/marketplace.json` y en los dos `plugin.json` pasa de «lo que le corriges se vuelve un chequeo que corre solo» a «lo que le corriges se vuelve una regla de tu repo, y un chequeo que corre solo cuando el repo la hace comprobable», la misma promesa del README y de la página; ninguna prueba la fija, y los tres JSON siguen válidos.
- **L6** (2026-12-08) De paso, en T3: el mensaje del chequeo de la entrega en `tools/entrega.py` decía «Escribí la sección…» (voseo, de antes de esta versión); ahora «Escribe la sección…». Ninguna prueba fijaba ese texto.
