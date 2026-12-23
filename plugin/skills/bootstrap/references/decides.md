# Lo que decides, en `completo`

Son tres filas, en este orden, con los valores de tu propuesta en lugar de los `<…>`:

```text
**Lo que decides**

- **Perfil:** `completo`: lo de `controles` más tickets, y agentes que escriben y revisan. Después no se puede bajar a `controles`.
- **Tickets:** prefijo `<P>` (`<P>-1`, `<P>-2`…), o el id de tu tracker si usas uno (Jira, Azure Boards, GitHub Issues, Linear).
- **Repos tuyos** (`own`): <tuyos>. <duda>En un repo tuyo, `/odd-ws:abrir` hace el `fetch` y crea el worktree por ti.

¿Lo aplico así, o quieres cambiar algo? Si dices que sí, también hago el primer commit.
```

El bloque de código solo delimita el texto: en la respuesta va como texto normal, con sus negritas, sin el bloque de código. La pregunta va justo debajo, y nada más después.

Cómo se llena cada una:

- **El perfil** (`profile`): la spec no lleva la clave, porque sin ella el perfil es `completo`. Si el usuario prefiere `controles`, la spec vuelve a llevar `"profile": "controles"`, sin las claves de los tickets ni de `own`, y sigues con el paso 1 del `SKILL.md`.
- **Los tickets.** Si el usuario no usa un tracker (Jira, Azure Boards, GitHub Issues, Linear…), propón un prefijo corto (por ejemplo, las iniciales del proyecto) en `"tickets": {"prefix": "T"}`: empieza por letra y sigue con letras, números o guion bajo, hasta 32. Con él, `/odd-ws:abrir` propone el siguiente id (`T-1`, `T-2`…) solo. Si usa un tracker, la spec no lleva `tickets`: el id de cada ticket es el de su tracker.
- **Los repos propios** (`own`): propón `"own": true` en los repos que `--proponer` da con `own` en `true`, y del equipo los demás: la spec no lleva `own` salvo en esos y en los que el usuario diga que son suyos. No lo infieras de otra cosa: ni de que el repo sea local, no tenga remoto o lo haya creado él, ni de su nombre. Un repo con `"own": true` es del usuario: con él, `/odd-ws:abrir` corre el `fetch` y crea el worktree del ticket sin pasarle los comandos, y un cambio chico que no es de ningún ticket se commitea en la rama donde está el repo, mostrando el diff y con el sí del usuario, nunca con push. No va junto con `agent_readonly`. En la fila, `<tuyos>` son los repos tuyos, con su nombre corto y separados por coma, o «ninguno». `<duda>` va solo si algún repo tiene `own` en `null`, o si `--proponer` no leyó los repos porque los dio el usuario: «No sé si `<repo>` es tuyo: si lo es, dímelo; con un sí a secas, queda del equipo. », en plural si son varios. Si el usuario pregunta por qué un repo es suyo, `own_por` lo dice: su usuario de `gh` o sus commits.
