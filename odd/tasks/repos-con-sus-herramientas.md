# Un repo que ya trae sus herramientas (R73)

**Objetivo:** que odd-ws proteja igual en un repo con husky, lefthook, pre-commit, un formateador, archivos en UTF-16 o la configuración rota, y que lo diga cuando no puede. **Rama:** `feat/v065`, sobre la `0.64.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara: si algo no se revisa, se dice. Y se prefiere quitar a agregar: nada de un instalador que se integre solo a cada herramienta.

## Specs

- **S1. Las reglas ven todo archivo de su capa que se pueda leer.** Hoy dan por limpia la edición de un archivo en UTF-16 (así guarda SQL Server muchos scripts), en Git LFS o con `-diff`; en UTF-16, también la de uno nuevo, y al calibrar dice «sin aciertos».
  - Un archivo con la marca de UTF-16 se lee como tal en todos los que leen código: la edición, el fin del turno, la calibración, la línea base y el triaje.
  - Si el diff de git no trae las líneas del archivo, se compara contra lo que git guarda de él, ya filtrado (`git cat-file --filters`), con el plazo del hook y sin pedir credenciales, porque el filtro de LFS puede salir a la red. Si no se puede leer o no llega a tiempo, dice «no se pudo chequear», nunca «limpio».
  - La comparación aguanta un script de SQL Server, con `GO` en una de cada dos líneas: 10.000 `INSERT` con `GO` en UTF-16 y dos líneas cambiadas caben en el plazo. `difflib` tarda 41 segundos ahí; `git diff --no-index --text` sobre dos temporales en UTF-8, no.
  - Un binario de verdad con la extensión de una capa sigue callado: no dice «no se pudo chequear» en cada turno.
  - Una regla puede encontrar código viejo en UTF-16 que antes no veía: las notas de la versión lo dicen.
- **S2. Con la instancia dentro del repo, el guard de secretos y los guards propios también corren.** Hoy se saltan ese repo, porque «tiene su pre-commit». Es falso con husky, lefthook o pre-commit, y siempre falso para un guard propio: `/odd-ws:graduar --destino guard` promete preguntar y no pregunta nunca. Se quita la condición. Un guard propio que busca por contenido no mira `.claude/reglas/` de la instancia, porque ahí la matriz y la evidencia citan el error que el guard busca, y preguntaría en cada graduación. El de secretos sí mira ahí.
- **S3. El doctor sabe si el pre-commit de la instancia corre de verdad.**
  - No dice OK si `.githooks/pre-commit` existe pero no es el de odd-ws ni lo llama. La propuesta del bootstrap lo dice también, si ya había uno.
  - Dice OK si los hooks de la persona ya lo llaman: `.husky/pre-commit`, `lefthook.yml` (y sus otros nombres), `.pre-commit-config.yaml` o el hook activo. Que un archivo lo nombre no alcanza: tiene que existir también el hook activo de esa herramienta, y una línea comentada no cuenta.
  - La ayuda da la línea exacta, que no frena a un compañero sin odd-ws: `if [ -d "${USERPROFILE:-$HOME}/.odd-ws" ]; then sh .githooks/pre-commit || exit 1; fi`. El compañero sin odd-ws y el CI no tienen esa carpeta. Preguntar por `workspace.local.json` dejaría sin pre-commit, callado, a un worktree, donde ese archivo no está. Dice dónde va en cada herramienta. Seguir la de hoy bloquea cada commit de los compañeros y del CI.
  - Ya no propone apuntar `core.hooksPath` a `.githooks` si eso apaga los hooks de la persona. Queda para un valor global, con el comando que lo cambia solo en la instancia.
- **S4. `graduar` no dice «bloquea» si el commit cambió lo que escribió.** Un formateador en el pre-commit reescribe el módulo: con lint-staged la regla nace avisando, y `graduar` dice que quedó puesta; con pre-commit y black el commit falla siempre y no se sabe por qué. En los dos casos dice qué archivo cambió y que `.claude/` va fuera del formateador, con el ejemplo.
- **S5. El fin del turno respeta su plazo.** Con 9.000 archivos sueltos sin ignorar, un `node_modules` por ejemplo, cada turno suma 39 segundos. Al llegar al plazo para, y dice cuál es la carpeta con más archivos. Si se le acaba al sacar la foto del comienzo, no guarda una a medias: al cerrar, lo que faltó parecería nuevo y bloquearía código viejo.
- **S6. Los hallazgos se listan con tope.** Un archivo o un turno con cientos de aciertos muestra 20 y «y N más», con al menos uno de cada regla y el total de cada una: así el agente se entera de todas. Hoy un build de 600 archivos devuelve 81 KB de texto. Lo que bloquea no cambia.
- **S7. Una configuración que se rompe a mitad de la sesión se dice, una vez, en la primera edición.** Hoy ninguna regla corre y nadie lo dice hasta la próxima sesión. Con la config rota se sigue sin bloquear (P3).
- **S8. Lo que escribe odd-ws no deja a la persona sin protección.**
  - `workspace.local.json` se reemplaza entero: si la escritura falla, queda el de antes. Hoy puede quedar vacío, y no está en git.
  - El mensaje de `instancias.json` roto dice cómo volver a registrar los repos después de borrarlo. Hoy, quien sigue el consejo apaga sus reglas y el guard de `git push --force`, sin aviso.
- **S9. Docs:** en `Doc/uso.md` o `Doc/hooks.md`, una sección corta para quien ya usa husky, lefthook o pre-commit. En `capas-y-reglas.md`, una línea: si vas a adoptar un formateador, formatea antes de aceptar código viejo. Y el límite de los submódulos: lo escrito por la terminal ahí adentro no lo ve el fin del turno.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S5, S6 | delegada a un escritor | hecha: S1, S5, S6 y S7 en `11d688a`, S2 en `2f1ce27` |
| T2 | S3, S4, S7, S8, S9 | el mismo escritor | hecha: S3, S4, S8 y S9 en `763fa49` |

## Log

- **L1** (el autor, 2026-12-25, verbatim): «Como ando en vacaciones y estoy retomo no puedo responderte algunas cosas, pero igualmente podemos mirar que otros frentes podemos hacerle una auditoria al proyecto».
- **L2** (2026-12-25): tres auditorías en frentes sin mirar. Una montó odd-ws en repos con husky, lefthook, pre-commit, LFS y un monorepo de 10.000 archivos; otra mató el proceso en 47 puntos de escritura; la tercera leyó la cadena de publicación, y lo suyo salió en la `0.64.0`. Cada spec de aquí se reprodujo con su control.
- **L3, lo que no se hace.** Integrarse solo a cada gestor de hooks: con la línea exacta alcanza. Un aviso de hooks al iniciar la sesión: con S2, el agente queda cubierto aunque el pre-commit esté apagado. Emparejar las líneas que cambió un formateador: abre una puerta en la línea base. `fsync` y candados nuevos: no se reprodujo un daño que los pida.
- **L4** (el Auditor, al leer la spec): los seis cambios de S1, S2, S3, S5 y S6. Dos los reprodujo: `difflib` con un script de SQL Server, y el guard propio que preguntaba al graduar otra regla.
- **L5, para la versión siguiente (R74):** lo que queda a medias cuando algo se corta: un `.pyc` incompleto con Python 3.10 y 3.11, el recibo, el primer commit del bootstrap y un `index.lock` huérfano.
- **L6** (al implementar): el contenido guardado en Git LFS se lee con `-c lfs.url=sin-red`, porque `GIT_LFS_SKIP_SMUDGE` devuelve el puntero aunque el objeto esté en el disco. Si `.githooks/pre-commit` es de otro, la línea llama a una copia, `.githooks/odd-ws`: con `lefthook install --force`, llamar al nombre de siempre sería llamarse a sí mismo.
- **L7** (el Auditor, con commits reales): la línea de S3 pasaba callada en dos casos. Con `$HOME` y un perfil de red en Windows no encontraba `.odd-ws`, porque odd-ws lo busca por `USERPROFILE`; y en un hook sin `set -e`, si no era la última, no frenaba. También el doctor tomaba por suyo un `scripts/pre_commit.py` ajeno.
- **Sin cubrir:** con Git LFS, el código de un compañero que llega en el turno puede contar como nuevo, porque `git blame` no lee esos archivos. En UTF-16, el conteo de consumidores del triaje no lo ve. Si black corre en el primer commit del bootstrap, ese commit falla.
