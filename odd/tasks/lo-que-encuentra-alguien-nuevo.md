# Lo que encuentra alguien nuevo (R77)

**Objetivo:** que quien llega a odd-ws encuentre la respuesta a su duda, sepa si le sirve y pueda quitarlo sin leer de más. **Rama:** `feat/v069`, sobre la `0.68.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Los docs dicen lo que callaban.** De 50 dudas, los docs de la `0.68.0` contestan bien 31. Lo escrito es cierto (0 falsas de 40 al azar); falta decir si gasta tokens, si reemplaza a un linter, si al actualizar se pierden las reglas, si los compañeros tienen que instalarlo y qué hacer si se movió la carpeta. Se corrigen también cuatro líneas que mentían o quedaron viejas. Los docs no crecen.
- **S2. «¿Esto me está sirviendo?» tiene respuesta.** `reglas.py --medir` ya la calcula, y nadie en la sesión lo sabía: el agente leía «0 hallazgos» como «no hizo nada», 5 de 5. La skill del doctor dice que esa pregunta es suya y qué contestar.
- **S3. Proponer una regla, sin ruido.** El agente cuenta el ensayo con sus palabras (nunca lo mostró tal cual, 0 de 19), y deja en pantalla la severidad, la expresión y la clave. Se le pide que lo cuente corto y sin eso, y que acote la regla antes de mostrarla si salta en líneas que están bien. La salida ya no dice la severidad. `--aplicar` sin la clave dice que falta la clave, no que cambió la regla.
- **S4. El montaje no promete lo que no hace.** Si odd-ws ya está encendido en un repo, el bootstrap lo dice, en vez de anunciar que lo enciende en un archivo que no crea. Y si el que lo enciende es un `settings.json` sin commitear, dice qué pasa al borrarlo.
- **S5. Quitar odd-ws, con un solo sí.** Los pasos que se deshacen volviendo a instalar van juntos. El comando para borrar lo que queda sale escrito, con los nombres que existen, y suma `aceptadas.json`.
- **S6. Si se movió la carpeta de las reglas,** el aviso del inicio da el comando que lo arregla.
- **S7. Después de actualizar, el doctor no manda a leer.** Solo nombra la tabla de pasos si la persona viene de una versión que tiene pasos obligatorios, y con un enlace que abre. Si nadie editó las copias, no manda a ver diferencias. El agente ofrece hacer el commit.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 | en línea: el texto ya está medido (W12) | hecha |
| T2 | S2 a S7 | en línea: son textos y dos condiciones | hecha: falta medirla (T3) |
| T3 | la misma prueba de los primeros días, con esta versión, y las 50 dudas | delegada | hecha: frenó la primera versión, y la que sale pasó |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2, W11** (2026-12-26): los tres primeros días, 28 veces con sesiones reales, la `0.54.0` contra la `0.68.0`, alternadas. Quince versiones después, alguien nuevo lee 8 % menos y espera 9 % menos: igual, con una mejora chica. El error corregido no volvió ni una vez, quien actualiza no pierde ninguna regla y odd-ws se quita sin dejar nada corriendo. Lo que duele es S2 a S5 y S7.
- **L3, W12** (2026-12-26): 50 dudas con su respuesta sacada del código, cuatro lectores a ciegas cada una. Con los docs de la `0.68.0`, 31 de 50 bien; con el texto nuevo, 45. Es optimista, porque el texto se escribió sabiendo qué fallaba. Los lectores abren 1,2 archivos: un arreglo sirve en el README o en la tabla de mensajes, no en una sección nueva.
- **L4, lo que no se hace.** Quitar `Doc/porque.md`, que nadie abrió en 688 lecturas, lo decide el autor. Encender odd-ws dos veces en el mismo repo (S4) para que borrar el `settings.json` no lo apague: quedarían dos instalaciones que actualizar.
- **L5** (el Auditor, antes del código): el sí no puede quedar corto, así que la skill dice qué no puede faltar al contar la regla, y que se cuente otra vez si cambia después del sí. El comando para borrar va sin `*`, porque en zsh un patrón que no encuentra nada no deja correr el comando. Otra instancia se busca también en `aceptadas.json`. La tabla de pasos se nombra hasta la `0.57.0`, por la fila de `AGENTS.md`, que nadie más dice. En los docs, tres frases prometían de más o no tenían de dónde salir.
- **L6, lo que queda afuera.** Si se mueve la carpeta que contiene el repo y las reglas, al abrir el repo no sale ningún aviso y nada corre. Ya era así.
- **L7, W12 otra vez** (2026-12-26, sobre `dfb7f2f`): con los docs finales, 40 de las 50 dudas de siempre (31 con la `0.68.0`), y 3 de 10 dudas que nadie había mirado (2 con la `0.68.0`). La mejora no pasa a las dudas nuevas: cada frase tapa su hueco y no ayuda con el de al lado. Entraron cuatro frases más, para dos reglas que se contradicen, probar una regla sin que frene, los archivos que no se tocan y los mensajes de commit.
- **Una línea de más de 500 bytes no existe para el agente.** El buscador de Claude Code la reemplaza por «[Omitted long matching line]». Había ocho en los docs para personas: se partieron, y una prueba mide el largo.
- **L8, W11 otra vez** (2026-12-27, sobre `dfb7f2f`, 68 sesiones reales): frenó la publicación, con motivos escritos antes de correr. (1) En 3 de 24 reglas se aplicó una distinta de la contada: la persona dice «la que recomiendas», el agente la acota y la guarda sin mostrar cómo quedó. (2) Con dos instancias, en 1 de 9 quitó las dos. (3) Al mudar la carpeta, las sesiones que se abren en ella no corren ningún hook, y nadie lo decía: 3 de 3. Además, en 2 de 27 se saltó soltar el pre-commit, y 11 de 15 veces contestó que no había correcciones guardadas, y había.
- **L9, lo que se cambió por L8.** Elegir no es el sí: lo dice la skill y, sobre todo, la última línea del ensayo, que es lo que el agente lee antes de aplicar. Quitar pide el sí solo para esa instancia, sin ofrecer las dos, y suelta el pre-commit siempre. `--registrar` da el paso que falta en la carpeta movida, y ya no manda a encender un repo que lo está. `--medir` empieza por lo que hay guardado y lo que frenó el guard. Con la instancia dentro del repo, el ensayo dice que el commit entra a ese repo. La skill de `graduar` pasa de 550 a 570 palabras.
- **L10** (el Auditor, antes de la tercera medición): un repo encendido en sus ajustes puede no tener odd-ws instalado en esta máquina, y ahí no corre nada. Pasa cuando el `settings.json` lo commiteó otro. El montaje y `--registrar` lo daban por hecho; ahora miran también lo instalado. Con dos reglas de un `CLAUDE.md`, el único sí se pide después de los ensayos, no antes.
- **L11, W11, tercera vuelta** (2026-12-27, sobre `e534ab6`, 37 sesiones, con la vara probada antes contra el código que fallaba): la regla guardada es la contada, 12 de 12; dos instancias, 5 de 5; la carpeta movida, 4 de 4, y en la nueva corren los hooks; «¿me sirve?», 9 de 9; dos reglas con un solo sí, 3 de 3. Falló una: al corregir una regla, el agente ya la cuenta y espera el sí, pero no decía si bloquea, 5 de 5. Ahora lo pide la última línea del ensayo, porque ahí la skill no está cargada, y en 8 corridas aparte lo dijo siempre. El sí de más cuesta un mensaje y unas 200 palabras, solo cuando lo que la persona elige cambia la regla.
