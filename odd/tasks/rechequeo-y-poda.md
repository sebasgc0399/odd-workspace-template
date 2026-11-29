# El rechequeo que ve la unidad y la poda al cerrar: el revisor de diseño del rechequeo ve el diff completo, y `cerrar` borra el material de medición que nadie va a medir (R23)

Objetivo: que un rechequeo no pase por alto un defecto que la corrección volvió alcanzable en código que no tocó (I98), y que el cierre de un ticket no se lleve al commit el material de medición de las corridas que no se miden (I99).
Rama: `feat/rechequeo-y-poda`, en `D:/Project/odd-ws-wt/poda`, apilada sobre `f4a02c4` (la `0.20.0` publicada más la idea I100). Entrega: un commit por unidad. Sale en la `0.21.0`; publicarla lleva el ok del autor.
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen son las ideas I98 e I99 del roadmap, que nacieron del repaso de lo que guardan las revisiones en un workspace propio que usa el mismo método (L1). Lo marcado como **decisión de diseño** lo decidió el orquestador, y queda a ratificar por el autor.

- **S1** (I98, el rechequeo). «El rechequeo ve como contexto el diff completo de la unidad, aunque solo juzgue lo que cambió: una corrección puede volver alcanzable un defecto en código que no tocó.»
  - **Lo verificado:** `references/rechequeo.md` dice que las corridas del rechequeo van «sobre un diff que trae solo esos archivos», los rechequeados. Ningún revisor ve el resto de la unidad.
  - **Decisión de diseño:**
    - solo la corrida de `revisor-diseno` del rechequeo recibe, además del diff de los rechequeados, el diff completo de la unidad contra la misma base, marcado como contexto: juzga lo rechequeado y los hallazgos anteriores, y también un defecto en código no tocado que la corrección volvió alcanzable;
    - las corridas de capa siguen con el diff de los rechequeados;
    - así el costo extra es de una sola corrida. En el workspace del que salió la idea, los CRITICAL que importaban los encontró la corrida de diseño;
    - el diff de la unidad no cambia lo que miden `rescatar.py --costo` (las líneas de `entrada/*.diff`) ni lo que cubre el recibo: va donde ese glob no lo cuente, y se le tapan los secretos como al resto de la entrada.
- **S2** (I99, la poda al cerrar). «`/odd-ws:cerrar` poda el material de medición de las corridas que no se miden: los diffs de `entrada/`, y el prompt, las lecturas y los comandos de cada revisor. Quedan el consolidado, los reportes y el recibo.»
  - **Lo verificado:**
    - el prompt, las lecturas y los comandos solo los lee la medición (`eval-reviewers` y `auditar_lecturas.py`), y los casos medidos ya viven aparte, en `<fecha>-sombra/`;
    - `rescatar.py --ultimo-costo` lee `corridas/costo.json`, y `recibo.py` lee `recibo.json` y `entrada/triaje.json`;
    - el material llega al cierre sin commitear: la I43 cuenta que el commit de cierre se llevó 146 archivos de `revision/`.
  - **Decisión de diseño:**
    - un script, `plugin/scripts/podar_revision.py <ticket> [--aplicar]`, que sin `--aplicar` solo lista, por carpeta de `revision/`, cuántos archivos se van y cuántos quedan;
    - se van, de las carpetas `<fecha>-<modo>[-<n>]`: `entrada/*.diff`, `corridas/*.prompt.txt`, `*.lecturas.json` y `*.comandos.json`;
    - quedan: `consolidado.md`, los reportes (`corridas/*.md`), `recibo.json`, `corridas/costo.json` (lo usa el anuncio del costo) y `entrada/triaje.json`;
    - una carpeta `-sombra`, o una que no es de la forma de una ronda, queda entera;
    - con `--aplicar`, lo commiteado se borra con `git rm` (queda en el historial) y lo sin commitear se borra del disco: por eso va en la propuesta del paso 4 de `cerrar`, con la cuenta, y corre solo con el sí;
    - `cerrar` lo corre antes del commit de cierre, y lo que queda entra al commit como hasta ahora.
- **S3** (la versión). Se actualizan el CHANGELOG de la `0.21.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, y `huellas.json`. Después, un verificador independiente. Publicar lleva el ok del autor.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R23 en el roadmap | inline | hecha | |
| T1 | S1 | El revisor de diseño del rechequeo ve la unidad | un writer, en paralelo con T2 (motivo: superficies disjuntas, y el contexto del orquestador pasó el respaldo de la sesión larga) | hecha (L2) | `9d9a3fd` |
| T2 | S2 | La poda de `revision/` al cerrar | un writer, en paralelo con T1 | hecha (L3) | `74398c3` |
| T3 | S3 | El CHANGELOG, la versión y el verificador | docs inline; verificador delegado | hecha (L4, L5): el bloqueante de S3 corregido | `11c8dd8` y la corrección |

## Log

- **L1** (2026-11-28) El autor, ante «¿Arrancamos por I98 e I99, o prefieres estudiar primero I80 con I63?»: «Si arranquemos».
  - Las dos ideas salen del repaso del 2026-11-26 de un workspace propio. Ahí, un ticket juntó 258 archivos de 10 revisiones completas, ninguna medida. Y una corrección volvió alcanzable un CRITICAL en código que no tocó; desde entonces, ahí cada revisión va sobre el diff completo. El autor pidió anotarlas: «Si commitealo en pos, y agrega esas ideas de mejora de odd-ws».
  - Queda aparte, postergada por el autor, la decisión sobre la bajada perezosa de git en los hooks: «Lo del hook lo miramos despues».
- **L2** (2026-11-28) T1, un writer, desde `f4a02c4`, en paralelo con T2. Cubrió S1.
  - En un rechequeo, la corrida de `revisor-diseno` recibe además el diff de toda la unidad, en `entrada/unidad/<repo>.diff`, marcado en el prompt como contexto. Las de capa siguen con el diff de los rechequeados.
  - **No cambió ningún script:**
    - `rescatar.py --costo` cuenta con `entrada.glob("*.diff")`, que no entra a subcarpetas;
    - `recibo.py` solo lee `entrada/triaje.json`;
    - `tapar.py` expande sin recursión, y el paso 8 le suma `entrada/unidad/*.diff` en un rechequeo que lo armó.
    - Los cuatro scripts dan el mismo sha256 que la base.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno:
    - `recibo` 121/121 (fija también el tope del núcleo de `revisar`), `tapar` 12/12 y `rescatar` 83/83;
    - `memorias` 43/43 y `registro` 8/8.
    - Dos mutantes con el comodín recursivo, atrapados.
  - **Decisiones del writer que se aceptan:**
    - si los rechequeados son toda la unidad, el diff de la unidad no se arma;
    - el prompt de diseño pide «el cambio que lo alcanza», para separar lo que la corrección volvió alcanzable de lo que ya se revisó en la primera ronda;
    - para un repo sin rechequeados, la línea del prompt da también su ruta.
  - **La costura con T2:** la poda borra también `entrada/unidad/*.diff`. Se le pasó al writer de T2.
  - **El orquestador integró el texto de T1 en `Doc/diseno.md`.** `Doc/uso.md` también nombra `tapar.py` sobre `entrada/*.diff`: va después de T2, que tiene ese archivo en su superficie.
  - **Risk: none.** Es texto de la skill y pruebas; el recibo y el costo no cambian.
  - **Scratch del writer:** `%TEMP%\tmp.s4pFSDjRgY`. Va a la limpieza del autor.
- **L3** (2026-11-28) T2, un writer, desde `f4a02c4`, en paralelo con T1. Cubrió S2.
  - **`podar_revision.py <ticket> [--aplicar]`:**
    - sin `--aplicar`, lista por carpeta cuántos archivos se van y cuántos quedan, y no escribe nada;
    - con `--aplicar`, lo commiteado e intacto sale con `git rm` (queda en el historial), por tandas y con `--literal-pathspecs`, y lo sin commitear se borra del disco. Primero los `git rm`: si uno falla, no se borró nada sin commitear;
    - se van los `.diff` de `entrada/`, también los de `entrada/unidad/` (la costura con T1), y los `*.prompt.txt`, `*.lecturas.json` y `*.comandos.json` de `corridas/`;
    - quedan `consolidado.md`, los reportes, `recibo.json`, `entrada/triaje.json` y `corridas/costo.json`;
    - una carpeta `-sombra`, o con otra forma, queda entera.
  - **En `cerrar`:** el ensayo va a la propuesta del paso 4 y `--aplicar`, con el sí, al principio del paso 9, antes del `git add`. El detalle, en `references/poda.md`. `Doc/uso.md` lo nombra.
  - **En un ticket real** (bootstrap, una ronda commiteada, dos sueltas, una de ellas un rechequeo con `entrada/unidad/`, y un caso sombra): se van 22 de 54 archivos, 7 con `git rm` y 15 del disco, y el caso sombra queda entero.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno:
    - `podar_revision` 12/12, `memorias` 43/43 (fija el tope del núcleo de `cerrar`), `quitado` 28/28 y `config_loader` 123/123;
    - `registro` 8/8, `inventario_de_red` 4/4 y `barrido` 37/37.
    - Cuatro mutantes, atrapados: podar un `-sombra`, sin el pathspec literal, sin `entrada/unidad/` y buscar en `corridas/` a cualquier profundidad.
  - **Decisiones del writer que se aceptan:**
    - para que entraran los dos punteros, acortó tres frases del núcleo de `cerrar` sin cambiar lo que dicen, y el núcleo quedó a 1 byte de su tope: lo que venga va a `references/`;
    - `CARPETA_RE` se importa de `recibo.py`, como ya hacen `quitado.py` y `triaje.py`;
    - un archivo commiteado con cambios, o stageado y nunca commiteado, cuenta como «sin commitear» y sale con `git rm -f`.
  - **El orquestador integró el texto de T2 en `Doc/diseno.md`.** La línea de `Doc/uso.md` sobre `tapar.py` ya decía «los diffs de entrada», sin comodín, así que cubre `entrada/unidad/`.
  - **Risk: ítem 1.** `--aplicar` borra del disco, sin historial, el material de medición sin commitear. Corre solo con el sí del paso 4, después del ensayo que lo cuenta. Lo cubre el verificador de T3.
  - **Scratch del writer:** `%TEMP%\tmp.1ShesPiEl6` y `%TEMP%\tmp.tws7fbJC2E`. Van a la limpieza del autor.
- **L4** (2026-11-28) La versión.
  - T1 quedó en `9d9a3fd` y T2 en `74398c3`. La rama nace de `f4a02c4`, que ya trae la `0.20.0` publicada (`a89bb60`), así que no hubo merge.
  - **T3:**
    - el CHANGELOG de la `0.21.0`;
    - la versión en los dos `plugin.json`, `package.json`, el README, `Doc/uso.md` y `Doc/actualizar.md`;
    - el roadmap da por hechas R23, I98 e I99, y la tabla de seguimientos suma los documentos de la R18 a la R22, que faltaban;
    - `huellas.py`, después del cambio de versión.
  - **Falta:** el verificador independiente sobre toda la feature, desde `f4a02c4`, el CI, y el ok del autor para publicar.
- **L5** (2026-11-28) El verificador independiente, sobre `11c8dd8` contra `f4a02c4`.
  - **Veredicto:** S1 y S2 PASS. S3 FAIL por un bloqueante de documentación.
  - **S1:**
    - los cuatro scripts dan el mismo sha256 que la base;
    - en un rechequeo real, `lineas_diff` no cuenta `entrada/unidad/`, `tapar.py` le tapa los secretos y el recibo sale igual con la unidad y sin ella;
    - el texto lleva al orquestador a armar bien el diff de la unidad y a dárselo solo a la corrida de diseño.
  - **S2,** sobre un ticket real con tres rondas, un caso sombra, nombres con `[`, `]` y ñ, y 580 archivos en varias tandas:
    - el ensayo no escribe nada;
    - `--aplicar` borra exactamente lo listado;
    - lo que queda está intacto, y lo commiteado se recupera de `HEAD`;
    - con un `index.lock` sale con 1 sin tocar nada;
    - `--check` y `--ultimo-costo` dan lo mismo después de podar.
  - **B1.** `Doc/uso.md` decía que el rechequeo revisa «solo» los archivos que cambiaron, y desde S1 la corrida de diseño ve la unidad. Ahora lo dice.
  - **Una advertencia que era una frase falsa, y se corrigió en la misma tanda.** El CHANGELOG, `Doc/diseno.md` y `references/poda.md` decían que, si falla un `git rm`, no se borró nada sin commitear. Con más de 100 archivos trackeados con cambios sin commitear, que salen con `git rm -f` en varias tandas, una tanda posterior puede fallar después de que las anteriores ya salieron. Ahora los tres dicen que lo que nunca se trackeó no se borró, que esos sí pudieron salir y que el mensaje cuenta cuántos. El usuario ya había dicho sí a borrarlos.
  - **También en la tanda:** la viñeta del rechequeo (I23) de `Doc/diseno.md` ya no dice «solo», un espacio en `recibo.tests.py` y una coma de más en la fila de la R23 del roadmap.
  - **La recomprobación, en el orquestador, limitada a lo corregido:** ninguna de las frases viejas queda en el repo; `recibo` 121/121, `podar_revision` 12/12, `registro` 8/8 y `memorias` 43/43.
  - **Advertencias que quedan como seguimientos:**
    - «no baja por junctions» vale desde Python 3.12 (`is_junction`);
    - un archivo stageado y después borrado del disco sale contado como commiteado;
    - la §9.1 del núcleo de `revisar` no dice la salvedad de cuándo no se arma la unidad (sí la dice `rechequeo.md`);
    - el puntero del ítem 5 de `cerrar` no lleva «lee», porque el núcleo está a 1 byte de su tope.
  - **El CI** dio verde en los 3 sistemas sobre `11c8dd8`. Falta el de la punta con la corrección.
  - **Scratch del verificador:** `%TEMP%\tmp.UVfhc6hsVA`. Va a la limpieza del autor.
- **L6** (2026-11-28) El auditor de versiones (la sesión «Auditor Release 0dd-ws»), sobre la punta `445d52f`, adelantó un bloqueante.
  - **B1.** En Windows con Python 3.7 a 3.11, `podar_revision.py --aplicar` bajaba por un junction dentro de una ronda y borraba del disco archivos de afuera del ticket, hasta de afuera del repo. `is_junction` y `os.path.isjunction` recién existen desde la 3.12; antes, el `getattr` daba False, y un junction no es un symlink. El auditor lo reprodujo simulando la 3.11: el archivo de afuera desapareció.
  - **El arreglo, en las dos partes que propuso el auditor:**
    - un junction se reconoce por su atributo de punto de reparse (`st_file_attributes` de `lstat`), sin `is_junction`;
    - antes de borrar, cada ruta del plan tiene que quedar dentro de `<ticket>/revision` con su `realpath`. Si alguna cae fuera, sale con 1 sin borrar nada, y al quitar las carpetas vacías no entra en una que caiga fuera.
  - **Las pruebas,** vistas en RED contra `445d52f` y después GREEN:
    - un enlace (junction en Windows, symlink de carpeta en Linux y macOS) a una carpeta de afuera: el ensayo no lo cuenta, `--aplicar` sale con 0 y lo de afuera queda. En Windows, el junction se reconoce por su atributo;
    - la guarda, con la ruta que baja por el enlace inyectada en el plan, como lo haría un recorrido que la siguiera (la corrección del auditor: con un symlink el recorrido no baja y la guarda no se alcanza): sale con 1, lo de afuera queda y no se borra nada del ticket. Contra la base, ese archivo de afuera se borraba.
    - `podar_revision` 14/14.
  - **Docs:** `Doc/diseno.md`, el CHANGELOG y `references/poda.md` dicen las dos cosas.
  - **Risk: ítem 1.** El borrado sin historial queda acotado a `<ticket>/revision`. Lo recomprueba el auditor sobre la punta corregida.
