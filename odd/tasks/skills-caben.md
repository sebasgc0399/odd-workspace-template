# Las skills caben (R50)

Objetivo: que ninguna skill del plugin pierda texto al compactar, con un tope de tamaño para todas y la calibración real que lo justifica (I197); un job del CI con el Python mínimo que el plugin acepta (I198); y que el arreglo de `instancia-eol` renormalice con el sí del usuario y no repita su línea (I199). Rama `feat/r50-skills-caben`, versión `0.48.0`.
Entrega: la calibración primero, después un commit por unidad y el de la versión. Pruebas con `tools/suites.py` (Python 3.12 para paridad con el CI).

## Specs

- **S1** (I197): «**Las skills caben al compactar.** Un tope de tamaño para todas las skills, `abrir` y el doctor bajo 17 KiB y una calibración real con `/compact`.» Origen: «La documentación de Claude Code dice que, al compactar, cada skill conserva sus primeros 5000 tokens, con un presupuesto conjunto de 25 000 que se llena desde la más reciente. `bootstrap` pesa unos 29 KB, `abrir` 22 KB y el doctor 18 KB, sin tope; solo `revisar` y `cerrar` tienen uno. El tope de 17 KiB por skill que vigila el doctor lo rompe el propio plugin.»
  - El tope es el mismo que el doctor vigila en las skills de una instancia (`TOPE_DE_UNA_SKILL`, 17 KiB en bytes), para todas las skills del plugin, con una sola prueba que lo lee del doctor. `cerrar` conserva su tope propio, más estricto (13 KiB).
  - Lo que sale del `SKILL.md` va a `references/`, y el paso que lo necesita nombra el archivo. Ninguna instrucción se pierde: las pruebas que fijan un texto pasan a leerlo donde quedó.
- **S2** (I198): «**El CI con el Python mínimo.** Un job del CI con el Python mínimo que el plugin acepta, además del 3.12.» Origen: «El CI corre las suites en tres sistemas con un solo Python, y el doctor acepta `python3` desde 3.7. La `0.35.0` ya falló en el CI por una API de 3.13 que la máquina de desarrollo tenía.»
  - El mínimo que se promete es 3.10 (L4): el doctor y la documentación lo dicen, las suites corren con 3.10 y un job del CI en `ubuntu-latest` las corre con 3.10, además de la matriz con 3.12.
- **S3** (I199): «**`instancia-eol` renormaliza con tu sí.** Que su arreglo ofrezca renormalizar los archivos que ya están en el índice, con el sí del usuario, y que no vuelva a anteponer `* text=auto eol=lf` cuando una regla posterior del usuario (`* eol=crlf`) la pisa.» Origen: «Hoy el arreglo solo cambia el `.gitattributes`. Con una regla del usuario que lo pisa, `--arreglar instancia-eol` antepone la línea cada vez y el AVISO no se va.»

## Tasks

| ID | Specs | Qué | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | la calibración real: dónde corta Claude Code una skill al compactar, medido en transcripts reales, y el estudio `odd/estudios/skills-al-compactar.md`. Inline | hecha (L2) | `7d46b16` |
| T2 | S1 | la prueba del tope para todas las skills del plugin, que lee `TOPE_DE_UNA_SKILL` del doctor y reemplaza la de `revisar`, y `bootstrap` bajo el tope. Delegada al writer A, en su worktree, en paralelo con T3 y T4 (tres unidades con superficies separadas, de varios archivos cada una). Va última al integrar: su prueba pide que T3 y T4 ya estén | pendiente | |
| T3 | S1 | `abrir` bajo el tope. Delegada al writer B, en su worktree | pendiente | |
| T4 | S1, S3 | el doctor bajo el tope e `instancia-eol`: no repite la línea, respeta una regla posterior del usuario y renormaliza con un segundo sí. Delegada al writer C, en su worktree. Riesgo: ítem 1 (renormalizar reescribe entradas del índice del usuario), con verificador independiente | pendiente | |
| T5 | S2 | el Python mínimo 3.10 en el doctor y en la documentación, las suites que corren con 3.10 y el job del CI. Delegada al writer D, en su worktree, en paralelo con T2 a T4. Riesgo: ítem 5 (CI), con verificador independiente | pendiente | |
| T6 | todas | la versión `0.48.0`, el Auditor y la publicación | pendiente | |

## Log

- **L1** (2026-12-14) El pedido del autor: «Vale, sigue con la R50». La ronda es la de la hoja de ruta: «Las skills caben: un tope de tamaño para todas las skills, con `abrir` y el doctor bajo 17 KiB y una calibración real con `/compact` (I197), un job del CI con el Python mínimo (I198) e `instancia-eol` que renormaliza con tu sí (I199)», aceptada el 2026-12-09 con «Si me parece bien».
- **L2** (2026-12-14) La calibración. Dos corridas sin pantalla (`claude -p`, Claude Code 2.1.337) invocaron copias de `bootstrap`, `abrir` y el doctor y compactaron con `/compact`: en ese modo Claude Code no vuelve a adjuntar ninguna skill después del resumen, así que no sirve para medir. La medición sale de 30 transcripts de sesiones reales con la extensión (2.1.307 a 2.1.346), en los adjuntos `invoked_skills` que Claude Code agrega tras compactar:
  - Cada skill vuelve entera hasta 20 000 caracteres. Las de más se cortan en 19 999 o 20 000 caracteres, con la marca «[... skill content truncated for compaction; use Read on the skill path if you need the full text]». `odd-ws:bootstrap` ya se cortó así en uso real, en 2.1.337, 2.1.339, 2.1.340 y 2.1.346. Una skill integrada de Claude Code volvió con 60 000 en 2.1.346: tiene otro tope y no cambia el de las demás.
  - El texto que vuelve incluye la línea de la carpeta de la skill y los argumentos de la invocación.
  - El total más alto visto fue 98 056 caracteres en 8 skills. Cuadra con 5000 y 25 000 tokens contados a 4 caracteres por token. Con el tokenizador real, el español del plugin rinde unos 2,2 bytes por token (`abrir`, 25 466 bytes, sumó 12 011 tokens a la caché), así que el tope de la documentación no se mide en tokens reales.
  - Decisión del orquestador: el tope de todas las skills es el del doctor, 17 KiB en bytes. En UTF-8 un byte nunca es menos que un carácter, así que 17 408 bytes dejan al menos 2592 caracteres para la línea de la carpeta y los argumentos antes del corte de 20 000.
- **L3** (2026-12-14) I198, el mapa: el código de producción ya pide 3.10 sin guarda (`Path.write_text(newline=)` en los scripts de `eval-reviewers` y `os.path.realpath(strict=True)` en `odd_ws/abridor.py`), y las suites piden 3.12 (`shutil.rmtree(onexc=)` en 90 llamadas, `os.path.isjunction`, `tomllib`). El doctor y la documentación prometen 3.7. `ubuntu-latest` (26.04) instala desde 3.10; `ubuntu-24.04` desde 3.8; `windows-latest` desde 3.7. El mínimo que se promete es una decisión del autor.
- **L4** (2026-12-14) El autor eligió el mínimo entre 3.10, 3.9 y 3.11: «3.10 (Recomendado)». Es lo que el código ya pide, el Python 3 de Ubuntu 22.04 y la versión más vieja que instala `ubuntu-latest`; deja afuera el python3 de fábrica de macOS (3.9). Python 3.10.22 queda instalado con uv (sin tocar el PATH) para correr las suites acá.
