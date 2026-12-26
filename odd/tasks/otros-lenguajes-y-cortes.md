# Otros lenguajes, y lo que queda a medias (R74)

**Objetivo:** que odd-ws no le diga algo falso a quien usa un lenguaje que su autor no usa, y que un corte a la mitad no deje a nadie atascado. **Rama:** `feat/v067`, sobre la `0.66.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara: no se suma soporte por lenguaje. Se corrige lo que hoy dice «revisé» y no revisó, o manda a un callejón. Se prefiere quitar a agregar.

## Specs

**Con cualquier perfil**

- **S1. En Vue y Svelte, lo que se corrige en un `.ts` vale en un `.vue`.** Al montar la instancia, `.vue` y `.svelte` entran en la capa de TypeScript o JavaScript, y dejan de ser un lenguaje aparte. Las instancias que ya existen no cambian. La vista previa de una regla dice en qué extensiones corre: cubre también `.cs` con `.razor` y `.java` con `.kt`.
- **S2. La vista previa deja ver si lo que salta no es tuyo.** Hoy muestra los cinco primeros lugares en orden alfabético, y en 15 de 24 casos eso escondía que gran parte era de `vendor/`, generado o de pruebas. Los muestra repartidos por toda la lista.
- **S3. La propuesta nombra lo que no va a mirar, también el YAML y los Dockerfile.** A un repo de Kubernetes hoy le dice «todavía no tiene código». Dice «no encontré código que una regla pueda vigilar».
- **S4. Corregir un archivo que ninguna capa cubre lleva a una salida.** Hoy pide `--capa` como si faltara un dato. Dice que ahí no corre ningún chequeo, cómo sumarle una capa a su extensión y, si no tiene (un Dockerfile), que `--destino guard` con `--nombre` y `--busca` pregunta antes del commit. En los docs, una línea.
- **S5. El guard deja borrar lo que otros ecosistemas regeneran,** si git lo ignora: `vendor`, `Pods`, `.terraform`, `.dart_tool`, `DerivedData`, `.build`, `_build`, `.svelte-kit`, `cmake-build-debug`, `cmake-build-release` y `.cxx`. `out` no, por ambiguo. En Windows y en macOS vale también para los que llevan mayúsculas.
- **S6. `graduar` dice cuándo sirve más el linter:** si el del lenguaje ya trae esa regla, propone encenderla ahí, porque él lee la sintaxis y esta solo lee texto. Una frase en la skill.

**Con el perfil `completo`**

- **S7. El triaje no lee PostgreSQL ni MySQL como si fueran T-SQL.** Encuentra los objetos con `CREATE OR REPLACE`, comillas y acentos graves, y sus consumidores. Hoy da «rápido, sin objetos con consumidores» a una vista que usan tres archivos. Lo que solo mira en T-SQL (la firma) lo dice.
- **S8. Una migración de Rails (`db/migrate/`) o de Alembic (`alembic/versions/`) es una migración:** no ofrece bajar la revisión.
- **S9. `requirements.txt`, `constraints.txt` y `CMakeLists.txt` no son documentos.** Un cambio ahí pide revisión, como un `.toml`.

**Lo que queda a medias cuando algo se corta**

- **S10. Un `.pyc` incompleto no bloquea todas las ediciones.** Con Python 3.10 y 3.11 y el disco lleno en la primera corrida, los hooks guardan bytecode cortado y desde ahí fallan todos, también el doctor. Al guardarlo se comprueba, y si no carga se borra.
- **S11. Un `recibo.json` cortado no apaga la compuerta del commit:** se reemplaza entero, y si la escritura falla queda el de antes.
- **S12. Repetir `bootstrap` termina un primer commit cortado.** Hoy dice que sus propios archivos «no son del bootstrap», y no commitea nunca.
- **S13. Un `index.lock` viejo se nombra como lo que es.** Si tiene más de diez minutos, `graduar` dice de cuándo es, que casi siempre es de un commit que se cortó y que la persona lo borre si nadie más está commiteando. Las cuatro skills que dicen «sin borrar el lock» dicen lo mismo.
- **S14. Con `linea-base.json` roto, el motivo es ese archivo.** Hoy manda a corregir código que ya estaba aceptado.
- **S15. En un worktree con la instancia dentro del repo, el pre-commit encuentra el plugin** por el `workspace.local.json` del árbol principal, si el suyo no está. Hoy ningún commit sale hasta correr un arreglo en cada worktree.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 a S9 | delegada a un escritor | hecha: S5 en `ab3d4ca`, S7 a S9 en `446f146`, lo demás en `ebfe8db` |
| T2 | S10 a S15 | el mismo escritor | hecha: S11 en `446f146`, lo demás en `ebfe8db` |

## Log

- **L1** (el autor, 2026-12-25, verbatim): «podemos mirar que otros frentes podemos hacerle una auditoria al proyecto».
- **L2** (2026-12-26): 58 correcciones típicas, escritas antes de bajar nada, en 20 lenguajes y 39 repos públicos. El motor atrapa igual en todos, y no da más avisos falsos que en Python y TypeScript. Lo que falla son textos y listas que solo conocen el mundo del autor.
- **L3** (2026-12-25): matar el proceso en 47 puntos de escritura. Repetir el comando terminó el trabajo en casi todos, sin perder reglas ni código aceptado. S10 a S14 son los que no.
- **L4, lo que no se hace.** Señales por lenguaje, un lector de comentarios, detectar `vendor/` o `DO NOT EDIT` (con ver la muestra alcanza), capas para archivos sin extensión (el guard ya sirve). `fsync`, candados nuevos ni un modo de reanudar: no se reprodujo un daño que los pida. En Rust, las pruebas viven en el mismo archivo y `--fuera-de` no las saca: ahí sirve más clippy (S6).
- **L5** (al implementar): S12 no saca nada del índice. Sigue solo si todo lo preparado es idéntico a lo que el bootstrap iba a escribir, en el disco y en el índice. S7 conserva las expresiones viejas para lo que ya se contaba en T-SQL: con las nuevas, una migración que redefine el objeto dejaba de contar como consumidora, y el cambio bajaba a rápido.
- **L6** (el Auditor): S7 no veía la forma en que MySQL escribe una vista (`SHOW CREATE VIEW`), ni `TEMP`, `EDITIONABLE` o `IF NOT EXISTS`, y daba rápido con tres archivos que la usaban. Y un `vendor` con un paquete bajado como repo se borraba con el trabajo que hubiera adentro.
- **Sin cubrir:** un volcado de `mysqldump`, que escribe las vistas dentro de `/*!50001 … */`. El `.pyc` cortado que deja Python por su cuenta al correr a mano un script. `CREATE VIEW IF NOT EXISTS`. En macOS, el borrado de `Pods` y `DerivedData` solo se leyó en el código.
