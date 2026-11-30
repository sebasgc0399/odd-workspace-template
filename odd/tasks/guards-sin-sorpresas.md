# Los guards sin sorpresas: el rastro con nombre, el recibo que no cobra, la salida del recibo abierto, los envoltorios del commit, el `gh` que lee bien y los huecos de la capa fijados (R27)

Objetivo: que los guards hagan lo que dicen y digan lo que no ven. La falla interna del chequeo del recibo llega al rastro con su evento, un `git commit` sin tickets no paga la carga de `recibo`, el chequeo del recibo ve los mismos envoltorios que la Capa 2, el guard de `gh` deja de preguntar de más y ve la carpeta que arma el propio comando, y cada hueco de la capa por shell queda fijado con una prueba.
Rama: `feat/guards-sin-sorpresas`, en `D:/Project/odd-ws-wt/guards-sin-sorpresas`, desde `docs/roadmap-i108` (la `0.24.0` más la fila I108). Entrega: un commit por grupo de unidades. Sale en la `0.25.0`; se publica con el ok del autor, el ok final del auditor y el CI en verde.
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen es el plan que aprobó el autor (L1), salido del dimensionamiento del 2026-11-29 (engram `odd-ws/dimensionamiento-ideas-2026-11-29`). Cada spec cita su fila del roadmap. Lo marcado como **decisión de diseño** sale del mapa del explorador (L2), y queda a ratificar por el autor.

- **S1** (I104). «La entrada de W2 sale con `evento: null`, porque `decidir` recibe el evento leído y no el payload crudo; y el `import recibo` va antes de mirar si hay tickets activos, así que cada commit paga unas dos décimas en el hook (lo midió el auditor).»
  - Del plan aprobado: un pin de latencia generoso del guard en `git commit`, medido por proceso como corre el hook, para que el CI no falle de casualidad pero sí falle una regresión como el cuelgue de `git -c` (L1, la observación de Gemini).
  - **Decisión de diseño:**
    - `correr` le pasa a `decidir` el payload crudo, en un argumento opcional, y la falla se anota con él, como hacen los otros hooks.
    - `import recibo` va después de mirar si hay tickets.
    - El pin mide `git commit -m x` por proceso, sin recibo y con uno abierto, contra un tope de unos segundos y con `timeout=10`. Otra prueba, con `-X importtime`, confirma que sin tickets `recibo` no se carga.
- **S2** (I102). «Si la unidad se commiteó a mano sin `--sellar`, el recibo sigue abierto, y un commit nuevo que toque lo revisado pregunta (en Codex y Pi, bloquea). La pista del mensaje habla de rechequear con `--previo`, y `--sellar` falla si el archivo volvió a cambiar. Opciones: sellar buscando en el historial el commit que trae lo revisado, o una pista que nombre la salida.»
  - **Decisión de diseño:** entra la pista (opción B). El mensaje del guard nombra la salida del recibo abierto, sin tocar el `veredicto` que comparte `--check`.
  - **Para el autor:** sellar desde el historial (opción A) cambia el contrato de `--sellar` y da vuelta `test_sellar_con_el_diff_divergido_no_toca_el_recibo`. Además, un archivo que no estaba trackeado al revisar se hasheó con `--no-index`, y el diff de un commit puede no coincidir byte a byte. Queda para su decisión (L3).
- **S3** (I103). «`cmd /c`, `eval`, `wsl`, un `powershell -Command` sin comillas, un grupo `{ …; }` o una sustitución en los argumentos esconden el commit del chequeo del recibo, aunque la Capa 2 los ve.»
  - **Decisión de diseño:** el arreglo va dentro de `_pasos_de_git`, con un ayudante nuevo, y entra también `x=$(git commit …)`. `_codigo_del_shell` y `_primero_tras` no se tocan, porque los usan la Capa 1 y la regla de red (I37).
- **S4** (I106). «`gh -R o/r pr view 1`, una lectura con `-R` antes del subcomando, pregunta como si fuera una escritura, mientras que `gh pr view -R o/r 1` pasa. También preguntan de más un texto que nombra `GH_REPO` y el valor de una opción que empieza con `-R` (lo vio el verificador).»
  - **Decisión de diseño:**
    - Un `-R` o `--repo` delante del subcomando se aparta antes de ver si es lectura, y sigue contando para la pregunta.
    - `GH_REPO` cuenta solo como asignación o expansión sin comillas.
    - El valor de una opción conocida que lleva valor no se lee como `-R`. Lo dudoso sigue preguntando.
- **S5** (I107). «Desde el arreglo de B1, `D=../db; cd $D; gh pr create`, un `for` o un `cd $(dirname …)` hacia un repo protegido pasan, aunque la pregunta del git de la Capa 2 sí los ve.»
  - **Decisión de diseño:** solo cuando una carpeta del comando no se pudo leer, `_repo_del_gh` mira con `Protegidos.menciona` los pasos que no son el `gh`. Así no vuelve B1, y `cd $SIN_VALOR && gh pr create --fill` sigue pasando.
- **S6** (I3). «Los contratos honestos fijados con tests de alcance: cada punto de «No ve» de la capa por shell tendría un test que confirma que no lo ve, para que cerrar un hueco sea un cambio a propósito.»
  - **Decisión de diseño:** la lista es la de «Escrituras de capa» en `Doc/diseno.md`. Cada punto lleva una prueba de que pasa sin bloquear, y una frase en esa sección dice que están fijados.
- **S7** (la versión). El CHANGELOG de la `0.25.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap y `huellas.json`. Después, un verificador independiente y la auditoría.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R27 en el roadmap | inline | hecha | `58f2fc9` |
| T1 | S1, S2, S3 | El recibo: el rastro con nombre, la carga perezosa con su pin, la pista de la salida y los envoltorios | writer de la `0.25.0`, en paralelo con el de la `0.26.0` (motivo: superficies disjuntas en worktrees distintos, de varios minutos cada una; un solo dueño de `guard_comandos.py`) | hecha (L4, L5) | `58f2fc9` y las correcciones en `fd9f0ff` y `ab0ddb1` |
| T2 | S4, S5 | El `gh` que lee bien | el mismo writer, después de T1 | hecha (L4, L5) | `52c8f13` y la corrección en `fd9f0ff` |
| T3 | S6 | Los huecos de la capa fijados | el mismo writer, después de T2 | hecha | `d4c62c1` |
| T4 | S7 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | en curso (L5) | |

## Log

- **L1** (2026-11-29) El autor aprobó el plan del dimensionamiento: «Sí, va ese plan Aparte Gemini me hizo esta observacion "El peso acumulado del guard en git commit: En la 0.23.0 mediste ~0,2 s extra sin recibo y ~0,5 s con recibo abierto. Es totalmente aceptable hoy, pero vale la pena mantenerlo vigilado si en el futuro le sumas más chequeos al mismo hook."»
  - Y dejó la noche de trabajo: «como vamos con el commit, por cierto ya te voy a dejar trabajar toda la noche ya me ire a dormir».
- **L2** (2026-11-29) El mapa del explorador, sobre `222cf82`.
  - I103, I104, I106 e I107 tocan `guard_comandos.py`, y todas, con I3, tocan `guard_comandos.tests.py`, así que hay un solo dueño.
  - La lista de «No ve» de la capa por shell está en `Doc/diseno.md`, no en `Doc/hooks.md`.
  - `x=$(git commit …)` también se le escapa al chequeo del recibo, aunque la fila no lo nombra; entra con S3.
- **L3** (2026-11-29) I102 trae dos opciones y la fila no elige. Entra la pista, que no cambia ningún contrato. Sellar desde el historial queda para la decisión del autor, con los riesgos de S2.
- **L4** (2026-11-30) El verificador independiente, sobre el árbol de trabajo contra `db45f06`: S1, S2, S5 y S6 pasan; S3 y S4 fallan.
  - **B1 (S3, regresión):** un `$(git …)` dentro de los argumentos de otro git corta esos argumentos, así que `git add $(git diff --name-only) && git commit -m x` pasa callado y commitea lo que no se revisó; la base preguntaba.
  - **B2 (S4, regresión):** las asignaciones de `GH_REPO` de PowerShell (`Set-Item env:GH_REPO`, `New-Item -Path env:GH_REPO`, `${env:GH_REPO} =`, `[Environment]::SetEnvironmentVariable`) dejaron de contar.
  - **B3 (S3, sin cumplir):** una sustitución entre comillas (`x="$(git commit -m x)"`) sigue escondiendo el commit, y `Doc/hooks.md` decía que se ve.
  - Las advertencias (lo que tampoco ve la base, el mensaje nuevo del `-R` delante de una escritura, lo que pasa a no preguntar como pide S4) van al CHANGELOG o quedan anotadas; no cambian el alcance.
  - Va un lote de corrección con los tres, sus sondas como pruebas, y una recomprobación limitada a ellos.
- **L5** (2026-11-30) La corrección, los commits y la versión.
  - **El lote de corrección** del writer cerró B1 (cada git conserva sus argumentos hasta el final del segmento), B2 (las formas de PowerShell de `GH_REPO`) y B3 (un token entre comillas con `$(` se lee como código), cada uno con su prueba en rojo primero. Su diferencial: en los 27.143 casos que ya corrían, nada cambió.
  - **La recomprobación del verificador**, limitada a los tres: B1, B2 y B3 cerrados en los tres hosts, los controles iguales que antes y `guard_comandos.tests.py` en 139/139. Confirmó además, en la base y en el cambio, que una asignación entre comillas delante de `gh` (`GH_REPO="o/r" gh pr create`, `GH_TOKEN="x" gh api …`) esconde el `gh` del guard y de la regla de red: va a «Lo que no ve» y a I109.
  - **B4, nuevo y causado por el lote (queda para el autor):** como el tokenizador no guarda qué comilla era, leer como código un token entre comillas también lee las simples. Con un recibo abierto y lo staged igual a lo revisado, `git commit -m 'docs: explain $(git stash) trick'` pasaba en la base y ahora pregunta en Claude, se niega en Codex y se bloquea en Pi, con «no se puede leer qué entra (el mismo comando corre git stash antes del commit)», aunque bash no expande las comillas simples. Falla cerrado, no deja pasar nada. Por los límites de corrección, un hallazgo nuevo no gana otro lote sin el autor.
  - **La decisión del autor (2026-11-30):** el orquestador recomendó primero publicar con B4 documentado; el autor preguntó «Seguro que que esta recomendacion es la mejor solucion?». Revisada, no lo era: B4 es una regresión que su propia regla de publicación no deja pasar, y el arreglo es chico, porque el tokenizador ya sabe qué comilla abre. Ante la propuesta de un lote más, el autor: «Si».
  - **La recomprobación de B4:** cerrado en los tres hosts (`git commit -m 'docs: explain $(git stash) trick'` pasa como en la base, y con comillas dobles sigue preguntando), B1 a B3 siguen cerrados, la Capa 2 con comillas simples queda igual que en la base y `guard_comandos.tests.py` da 141/141. Dos advertencias que la base también tiene, a «Lo que no ve» y a I110: un apóstrofo dentro de las comillas dobles vuelve a esconder la sustitución (`"it's $(git commit -m x)"`), y una sustitución seguida de más palabras (`echo $(git commit -m x) done`) pasa.
  - **Los commits:** T1 en `58f2fc9`, T2 en `52c8f13`, T3 en `d4c62c1`, la primera corrección en `fd9f0ff` y la de B4 en `ab0ddb1`.
  - **La `0.25.0`:** el CHANGELOG, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap (R27, I3, I103, I104, I106 e I107 hechas, y la pista de I102) y `huellas.json`. Ninguna plantilla que el doctor sigue cambia.
  - **Al roadmap, como ideas:** I109 (una asignación entre comillas delante de `gh` lo esconde del guard y de la regla de red; ya estaba en la base) e I110 (lo que el chequeo del recibo todavía no ve, y lo que mira de más).
  - **El segundo lote (B4):** `Segmentos` anota en una lista paralela qué partes de cada token iban entre comillas simples, sin cambiar la forma de los tokens que leen las otras capas, y el chequeo del recibo lee como código solo lo que va entre comillas dobles o sin comillas. La Capa 2 queda igual.
  - **Sigue:** la auditoría sobre la punta, el CI en los 3 sistemas y la página.
- **L6** (2026-11-30) La auditoría sobre `4a005fe`: sin ok, por un solo bloqueante.
  - **B5 (regresión, de la familia de B4):** el chequeo del recibo lee como código sustituciones que el shell no corre. En bash, un `\$(` o un `` \` `` dentro de comillas dobles es texto; en PowerShell, el backtick es el escape. Y en un token mixto decide con la parte de afuera de las comillas simples pero recorre el token entero. Así, `git commit -m "docs: explain \$(git stash) trick"` o, en PowerShell, `` git commit -m "docs: explain `git stash` trick" `` pasaban en la `0.24.0` y ahora preguntan en Claude, se niegan en Codex y se bloquean en Pi.
  - **Lo demás, limpio:** 74 de 74 suites en las dos corridas (la normal y con índice ajeno), 12 mutantes sobre el código nuevo y los 12 mueren, el diferencial del `gh` cambia solo lo de S4 y S5, 215 enlaces sin fallas, Python 3.7 y el barrido limpios.
  - **W1, para que el autor la ratifique:** `export "GH_REPO=o/r"; gh pr create` preguntaba en la base y ahora pasa fuera de un repo protegido, por la decisión «sin comillas» de S4.
  - **Los caminos para B5, ante el autor:** A, quitar la lectura de lo que va entre comillas en el chequeo del recibo y documentar la sustitución entre comillas dobles en «Lo que no ve» (recomendado: cada parche de comillas abrió un caso nuevo, B3, B4 y B5); o B, seguir arreglando los escapes de bash y PowerShell y los tokens mixtos.
- **L7** (2026-11-30) La decisión sobre B5.
  - El autor pidió que se lo explicaran desde cero y preguntó «Cual es la mejor solucion». El orquestador recomendó A, con tres razones: los guards frenan el atajo de un agente y no a uno que los esquiva a propósito; un mensaje de commit que nombra un comando es lo común, y cada falso positivo frena un commit legítimo (en Codex y Pi, lo niega); e imitar las comillas de dos shells a parches abrió un caso nuevo por ronda (B3, B4, B5).
  - El autor: «Sí, lanza la A».
  - **Lo que entra:** el chequeo del recibo deja de leer como código lo que va entre comillas, como en la base; `fuera_de_simples` se quita porque nada lo usa; B1, B2 y S1 a S6 se quedan. La sustitución entre comillas pasa a «Lo que no ve» de `Doc/hooks.md` y a I110, y S3 queda cumplida para la sustitución sin comillas. La recomprobación la hace el auditor, limitada a B5 y a su sonda del recibo.
