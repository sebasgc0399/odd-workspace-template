# Los docs de dominio y los candidatos hermanos

Detalle de los pasos 4 y 5 de `/odd-ws:abrir`: cómo mapear los docs de dominio por el índice y cómo buscar los candidatos a graduar de los otros tickets. Lo que se muestra y lo que va a «Contexto técnico» está en el `SKILL.md`.

## Los docs de dominio

1. Lee la sección `knowledge` de `workspace.config.json`: `docs` es la carpeta de los docs de dominio y `index` es el índice (por defecto, el `CLAUDE.md` raíz).
2. Si no hay `knowledge.docs`, la instancia no declara docs de dominio: dilo y sigue.
3. Si lo hay, lista la carpeta con Glob (`<docs>/*.md`), lee el índice y elige por su descripción los docs que este ticket toca. Abre un doc solo si el índice no alcanza para decidir.

## Los candidatos de los tickets hermanos

1. Busca la sección en todos los tickets. El glob es recursivo y la plantilla y el ticket nuevo no cuentan:

   `Grep`, patrón `^## Candidatos a graduar`, path `tickets`, glob `**/CLAUDE.md`, con `-A 12`.

2. Ignora el `_plantilla`, este ticket y la línea de ejemplo (`- <hallazgo general> → <doc destino o la raíz>`). Si la sección de un ticket sigue después de las 12 líneas, lee ese `CLAUDE.md`.
