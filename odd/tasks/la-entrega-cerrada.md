# La entrega cerrada: el commit vuelve a comprobar el recibo, el sello commitea lo que la poda conserva, y los seguimientos del auditor (R24)

Objetivo: que lo que entra a un commit sea lo que se revisó (I1), que al sellar quede en el historial lo que sirve de la revisión, sin el material de medición ni la salida de red (I43), y cerrar las advertencias del auditor de versiones y los seguimientos chicos de la `0.21.0`.
Rama: `feat/la-entrega-cerrada`, en `D:/Project/odd-ws-wt/entrega-cerrada`, desde `0ad6e65` (la `0.21.0`). En paralelo con la R25 en otro worktree (L1). Entrega: un commit por unidad. Sale en la `0.22.0`; se publica con el ok del autor, el ok final del auditor y el CI en verde.
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen es el plan que aprobó el autor (L1). Cada Spec cita su idea del roadmap o el texto del auditor. Lo marcado como **decisión de diseño** lo decidió el orquestador con la autonomía del loop, y queda a ratificar por el autor.

- **S1** (I1). «El commit vuelve a comprobar el recibo: si lo que va al commit no es lo que se revisó, se pregunta.»
  - **Decisión de diseño** (el mapa de L2):
    - un camino nuevo de `guard_comandos`, aparte de la Capa 2, que se dispara solo con un `git commit`. Resuelve el repo por `-C`/`--git-dir` o por la carpeta de trabajo;
    - el recibo es el más nuevo sin sellar de los tickets activos (`entregas.activos`) que tenga ese repo; ante un empate gana el ticket activo;
    - calla si no hay recibo, si lo que entra al commit no comparte ningún archivo con el recibo (un commit fuera de la unidad) o con `--dry-run`;
    - pregunta si lo revisado cambió, si el índice trae otra versión de un archivo revisado, o si junto con lo revisado entra algo sin revisar. En un repo `agent_readonly` suma el veredicto a la pregunta que ya existe, en vez de preguntar dos veces. En Codex y Pi una pregunta es un bloqueo: los docs lo dicen;
    - lo que entra al commit no es solo el índice con `-a`, `-am`, `-i`, `-o`, una ruta, `--amend` o `-p`: se modela, o, si hay recibo y no se puede leer, se pregunta «no se puede leer qué entra»;
    - la comprobación cabe en el plazo del guard (8 s); si se vence, deja pasar, salvo en un repo protegido;
    - un commit en la raíz de la instancia (`abrir`, `cerrar`, el sello) nunca se cruza con un recibo.
- **S2** (I43). «`revisar` commitea los artefactos de cada ronda al sellar, sin la salida de comandos que salen a la red.»
  - **Decisión de diseño** (la opción A del mapa de L2): al sellar, se commitea en la raíz de la instancia solo lo que la poda de la `0.21.0` conserva (`consolidado.md`, los reportes, `recibo.json` con su sello, `corridas/costo.json` y `entrada/triaje.json`). El material de medición, `comandos.json` incluido, nunca entra al historial: así la poda no tiene que sacar del historial nada que no deba estar ahí.
    - un script lista esas rutas (`podar_revision` expone lo que queda) y el agente commitea con `git add` explícito, respetando `ask_before_commit`, como en `abrir` y `cerrar`;
    - se siguen las rondas de la cadena `previo`;
    - el ensayo de la poda en `cerrar` va a decir siempre «sin commitear… sin historial» para el material de medición: `references/poda.md` dice que es lo esperado.
- **S3** (I100, el estudio). «Después de subir la rama, odd-ws vigila el PR: el CI, los conflictos y los comentarios de revisión, hasta que se mergee o se cierre, sin mergear nunca.» Su fila dice: «Primero, estudiar qué expone `/ship` y si una skill lo puede usar, o si conviene un script propio con `gh`.»
  - **Decisión de diseño:** en esta versión va solo el estudio, `odd/estudios/vigilar-el-pr.md`, con lo que encontró el mapa (L2): vigilar por días depende de un loop del host que Codex y Pi no tienen; el remoto puede no ser GitHub y `gh` puede faltar; los comentarios de un PR son entrada no confiable; y `gh pr merge` o `comment` son escrituras que la Capa 2 no ve. La implementación pasa a una versión siguiente, con el sí del autor.
- **S4** (los seguimientos del auditor de versiones, de la auditoría de la `0.17.0` a la `0.21.0`):
  - (a) «`GIT_TERMINAL_PROMPT=0` no frena a ssh … `GIT_SSH_COMMAND="ssh -o BatchMode=yes"` lo cierra.» **Decisión de diseño:** solo en el `fetch` de `auditar_ramas`, y solo si no hay `GIT_SSH_COMMAND`, `GIT_SSH` ni `core.sshCommand` configurados;
  - (b) «`pre_commit.py` lee en memoria el contenido de todo lo stageado … Saltear los blobs de más de unos MB, o los binarios, lo resuelve.» **Decisión de diseño:** los tamaños con `--batch-check` y un blob por vez; sobre un tope (5 MiB) o en un binario se saltea solo el aviso de rutas personales, y la clave privada se sigue buscando en todo el blob, por tramos;
  - (c) «después de `fusionar_plantillas --fusionar --escribir`, el ítem `plantillas` sigue diciendo "editada: fusiónala a mano"». **Decisión de diseño:** un estado `FUSIONADA` cuando una fusión de 3 vías ya no cambiaría nada, y el texto de `EDITADA` nombra `fusionar_plantillas.py`;
  - (d) «`_es_punto_de_reparse` toma como enlace cualquier carpeta con punto de reparse, también los marcadores de posición de OneDrive … Bastaría con mirar `st_reparse_tag`.» **Decisión de diseño:** es enlace si la etiqueta es `IO_REPARSE_TAG_MOUNT_POINT` o `IO_REPARSE_TAG_SYMLINK`, o tiene el bit de sustituto de nombre; en Python 3.7, sin `st_reparse_tag`, sigue como hoy.
- **S5** (los seguimientos chicos de la `0.21.0`, L5 y L6 de `rechequeo-y-poda.md`): un archivo stageado y después borrado cuenta como «sin historial» en la poda; la §9.1 del núcleo de `revisar` nombra la excepción del diff de la unidad; el ítem 5 de `cerrar` lleva «lee». Los núcleos tienen tope: lo que no entre va a `references/`.
- **S6** (la versión). El CHANGELOG de la `0.22.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, y `huellas.json`. Después, un verificador independiente y la auditoría.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R24 en el roadmap | inline | hecha | |
| T1 | S1 | El commit vuelve a comprobar el recibo | un writer, en paralelo con T2 y T3 (motivo: superficies disjuntas, de varios minutos cada una) | hecha (L5) | `ce060f3` |
| T2 | S2, S4 (d), S5 | El sello commitea lo que la poda conserva, y la poda y los núcleos | un writer, en paralelo con T1 y T3 | hecha (L3) | `0be8b0d` |
| T3 | S4 (a, b, c) | Los tres seguimientos del auditor fuera de la poda | un writer, en paralelo con T1 y T2 | hecha (L4) | `bcc84c6` |
| T4 | S3 | El estudio de I100 | inline | hecha (`odd/estudios/vigilar-el-pr.md`) | `ce060f3` |
| T5 | S6 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | en curso (L7) | |

## Log

- **L1** (2026-11-28) El autor:
  - aprobó el plan: «Sí, va ese orden»;
  - dio el ok para publicar: «tienes el ok para publicar las proximas versiones»;
  - pidió trabajar de noche: «vas a trabajar toda la noche alcanzas a sacar todas las version 0.23.0 y las de Estudio. sin version tambien»;
  - autorizó el paralelo: «este fin de semana puedes avanzar en conjunto con worktrees hazlo, para avanzar mas rapido»;
  - y el video espera: «Cuando termines todo hago el video entonces».
- **L2** (2026-11-28) El mapa del explorador, sobre `0ad6e65`: I1 es grande (300 a 500 líneas con pruebas); I43, tal como está escrita, deshace lo que la poda de la `0.21.0` decidió, y la opción A lo resuelve; I100 necesita estudio. Las superficies se reparten sin pisarse: T1 es dueño de `guard_comandos.py` y `recibo.py`; T2, de `podar_revision.py`, de los núcleos de `revisar` y `cerrar` y de sus referencias; T3, de `auditoria_de_ramas.py`, `pre_commit.py`, `plantillas_instancia.py`, `doctor.py` y `fusionar_plantillas.py`.
- **L3** (2026-11-28) T2, un writer, desde `0ad6e65`, en paralelo con T1 y T3. Cubrió S2, S4 (d) y S5.
  - **S2:** `podar_revision.py <ticket> --quedan <ronda>` lista, desde la raíz de la instancia, lo que la poda conserva de la ronda sellada y de su cadena `previo`, con la misma regla que la poda (`_se_poda`), así que las dos listas son complementos exactos. Después de `--sellar` en 0, `revisar` hace `git add` explícito de esa lista y commitea en la raíz de la instancia, como `abrir` y `cerrar`. `references/recibo.md` trae «El commit del sello».
  - **S4 (d):** la poda lee `st_reparse_tag`: es enlace si la etiqueta es de montaje o de symlink, o tiene el bit de sustituto de nombre. Un marcador de OneDrive no lo tiene. En Python 3.7, todo punto de reparse sigue siendo enlace.
  - **S5:** un archivo que se va y no está limpio en `HEAD` cuenta como «sin historial», esté o no en el disco. La §9.1 de `revisar` nombra la excepción del diff de la unidad, y el ítem 5 de `cerrar` dice «lee». El núcleo de `revisar` quedó a 2 bytes de su tope y el de `cerrar` en el tope justo.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `podar_revision` 24/24, `recibo` 121/121, `memorias` 43/43, `quitado` 28/28 y `config_loader` 123/123. Siete mutantes, atrapados.
  - **La diferencial contra `0ad6e65`:** iguales salvo los dos casos de S5, que cambian solo las cuentas y las etiquetas, y la línea de uso con la opción nueva.
  - **Decisiones del writer que se aceptan:**
    - `--quedan` toma el nombre de la ronda, como `--sellar`, y el agente ancla cada ruta con `:/`;
    - S5 es más amplio que lo pedido: un archivo de `HEAD` cuyo cambio stageado se borró del disco también cuenta «sin historial», porque lo que se pierde no está en el historial;
    - el núcleo de `revisar` pasó a `references/rechequeo.md` una frase que esa referencia ya decía;
    - el commit del sello va como `chore(<id>): sella la revisión <carpeta>`, saca del índice lo ajeno y lo avisa, y si no hay nada que commitear sigue.
  - **El orquestador integró el texto de T2 en `Doc/diseno.md`,** y le avisó a T1 de un voseo en su `recibo.py`.
  - **Risk: ítems 1 y 3.** La poda ahora entra a las carpetas de OneDrive, y la guarda de `realpath` sigue; `revisar` commitea en la raíz de la instancia y `podar_revision` suma una opción.
  - **Scratch del writer:** `%TEMP%\tmp.kb4r1IQnd6`. Va a la limpieza del autor.
- **L4** (2026-11-28) T3, un writer, desde `0ad6e65`, en paralelo con T1 y T2. Cubrió S4 (a), (b) y (c).
  - **(a):** el `fetch` de `auditar_ramas` lleva `GIT_SSH_COMMAND="ssh -o BatchMode=yes"` solo si no hay `GIT_SSH_COMMAND`, `GIT_SSH` ni `core.sshCommand`, dentro del mismo plazo del repo.
  - **(b):** `pre_commit.py` saca los tamaños con `--batch-check` y lee un blob por vez. Uno de más de 5 MiB o binario se lee por tramos de 1 MiB con 256 KiB de solape y solo busca la clave privada, también en UTF-16; avisa «N grandes o binarios: solo se buscó la clave privada». Con 24 MiB, el pico de memoria bajó de 53 MB a unos 9.
  - **(c):** el estado `fusionada`, para una copia a la que una fusión de 3 vías ya no le cambiaría nada: no cuenta como pendiente, el doctor dice «falta anotar la versión» y `--arreglar plantillas` la anota. `preparar_fusion` y `fusion_de_3_vias` pasaron a `plantillas_instancia`, así el doctor y `fusionar_plantillas.py` hacen la misma prueba. El texto de `editada` nombra el script.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `pre_commit` 16/16, la plantilla `pre-commit` 22/22, `auditoria_de_ramas` 13/13, `auditar_ramas` 19/19, `doctor` 252/252, `plantillas_instancia` 11/11, `fusionar_plantillas` 6/6, `registro` 8/8 e `inventario_de_red` 4/4. Ocho mutantes, atrapados.
  - **La diferencial contra `0ad6e65`:** iguales salvo los casos buscados; un binario con una clave en UTF-16 sin BOM, que la base dejaba pasar, ahora frena.
  - **Decisiones del writer que se aceptan:** se busca `PRIVATE KEY` (también el bloque de PGP); binario es un NUL en los primeros 8000 bytes, salvo un BOM UTF-16; una variable de ssh presente aunque vacía cuenta como configurada, igual que en git.
  - **Queda como seguimiento:** la ayuda `AYUDA_PLANTILLAS` del doctor todavía dice «Fusiona a mano las editadas».
  - **El orquestador integró el texto de T3 en `Doc/diseno.md`** y actualizó `Doc/uso.md` (el texto de `editada` y la fila del pre-commit).
  - **Risk: ítems 2 y 3.** El chequeo de la clave privada toma un camino nuevo para los archivos grandes o binarios, y cambian salidas del pre-commit, del doctor y de `fusionar_plantillas`.
  - **Scratch del writer:** `%TEMP%\t3-entrega-YUzJO5`. Va a la limpieza del autor.
- **L5** (2026-11-28) T1, un writer, desde `0ad6e65`, en paralelo con T2 y T3. Cubrió S1.
  - Un camino nuevo de `guard_comandos`, aparte de la Capa 2, ante un `git commit`. Usa la misma función que `recibo.py --check` (`recibo.veredicto`, con plazo), así que el guard y el `--check` dicen lo mismo, línea por línea.
  - Modela `-a`, `-i`, `-o`, las rutas, `--amend` y un `git add` previo en el mismo comando. Compara contenidos con `hash-object`, no nombres. Con `-p`, comodines, opciones desconocidas y otros casos que no puede leer, pregunta «no se puede leer qué entra».
  - Calla sin recibo abierto, con `--dry-run` y las salidas de solo lectura, fuera de la unidad y en la raíz de la instancia. En un repo protegido suma su veredicto a la pregunta de la Capa 2. Con el plazo vencido deja pasar, salvo en un repo protegido.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en los tres hosts, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `guard_comandos` 96/96, `recibo` 125/125, los adaptadores de los tres hosts, `registro` 8/8 e `inventario_de_red` 4/4. Seis mutantes, atrapados.
  - **La diferencial contra `0ad6e65`:** de 77 comparaciones, 65 idénticas; las 12 que cambian son las preguntas nuevas. `recibo.py --check` y `--sellar` salen iguales, byte a byte.
  - **Decisiones del writer que se aceptan:**
    - el recibo abierto es el más nuevo de cada ticket para ese repo; si está sellado, el ticket no tiene recibo abierto, aunque quede una ronda anterior sin sello;
    - modela un `git add` previo en el mismo comando, que es el patrón de siempre del agente;
    - compara contenidos, porque `git diff --name-only` contra el working tree nombra archivos que solo cambiaron de stat.
  - **El tamaño:** unas 530 líneas de código y 410 de pruebas, más que lo previsto, por el modelo de lo que entra y la comparación de contenidos.
  - **El orquestador integró el texto de T1 en `Doc/diseno.md`** («El commit y el recibo») y su frase en `references/recibo.md`.
  - **Risk: ítems 2 y 3.** Una decisión nueva del guard, y la API interna de `recibo.py` cambia con su salida igual. Lo revisa el verificador.
  - **Scratch del writer:** `%TEMP%\entrega-cerrada-t1-inAn`. Va a la limpieza del autor.
- **L6** (2026-11-28) T5, la versión, inline.
  - Los commits por unidad, de a uno: T1 con el documento y los dos estudios en `ce060f3`, T3 en `bcc84c6` y T2 en `0be8b0d`. El texto de diseño de cada unidad entró con su commit.
  - La `0.22.0`: el CHANGELOG, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap (R24, I1 e I43 hechas; I100, I80 e I63 estudiadas, a la espera del autor) y `huellas.json`, regenerada con la etiqueta nueva. Ninguna plantilla cambia.
  - **El seguimiento de L4, cerrado acá:** la ayuda del ítem `plantillas` del doctor (`AYUDA_PLANTILLAS`) nombra `fusionar_plantillas.py`; la prueba que la ata se vio en RED antes del cambio.
  - **Sigue:** el verificador independiente sobre toda la rama, después la auditoría, el CI y la página.
- **L7** (2026-11-29) El verificador independiente, sobre `0be8b0d` contra `0ad6e65`, en copias aisladas con el git de prueba apartado.
  - S1, S3, S4 (a, b, c y d) y S5 pasan; S2 pasa en su conducta. Las 69 suites de Python dan verde (3.062 pruebas) y las de Node 98/98. En el fuzz del guard, sin recibo, 624 de 624 iguales; con recibo, solo las preguntas nuevas, sin bloqueos nuevos. `recibo.py --check`, 44 de 44 estados iguales.
  - **B1, de documentación, corregido acá:** `Doc/uso.md` decía «No commitea» y `Doc/diseno.md` «y no commitea», aunque el sello ahora commitea. El README nombra además el sello entre lo que commitea en la instancia.
  - **Advertencias que se documentan en `Doc/hooks.md`:** el recibo sin sellar, que sigue abierto; los envoltorios que esconden el commit del chequeo del recibo; y la instancia que vive dentro del repo de código.
  - **Advertencias que pasan al roadmap:** I101 (el análisis con muchos `git -c`, que ya pasaba en la `0.21.0`), I102 (el recibo sin sellar) e I103 (los envoltorios).
  - **Otras, sin cambio:**
    - `git commit --help` pregunta, como una opción que el guard no conoce;
    - con un recibo de varios repos, el guard mira solo el repo del commit, así que «línea por línea» vale por repo;
    - una ruta UNC puede demorar el guard, porque `realpath` no respeta el plazo;
    - cada commit con un binario imprime el aviso de «grande o binario», como se decidió en L4;
    - `_ya_fusionada` corre un `git merge-file` por copia editada en cada doctor.
  - **Ya cerrado:** la ayuda `AYUDA_PLANTILLAS`, en `2e6cee8`, después de la punta que vio el verificador.
  - **El estudio de convivir con el RDD** viaja en `ce060f3` como parte de los estudios sin versión del loop, no de un Spec de esta feature.
  - **Las probes del verificador no se commitean:** cada regla ya tiene su prueba en RED y GREEN de T1 a T3, y el fuzz trae rutas de esta máquina. Quedan en `%TEMP%\tmp.7nclsMPabE`, con las copias en `%TEMP%\tmp.wTAFlQW4Uz` y `%TEMP%\tmp.E37J5BfYP8`, para la limpieza del autor.
