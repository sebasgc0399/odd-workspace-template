# Los scripts de `/odd-ws:abrir`

Detalle de `/odd-ws:abrir`: qué hacer con las salidas de `ticket.py` en el paso 2, y lo que hace cada comando de `ticket.py` y con qué sale. Los pasos que se citan son los del `SKILL.md`.

## Las salidas del paso 2

**El ensayo** lista lo que crearía (`crearía …`), el resumen (`ensayo: N se crearían, M ya existen, no se escribió nada`) y, al final, la línea `ticket: <ruta>`.

**Un aviso por stderr en el ensayo.** Si por stderr sale un aviso de que la plantilla no tiene `tickets/_plantilla/.claude/settings.json` (una instancia generada antes de que el ticket llevara su `settings.json`), una sesión abierta dentro del ticket no cargaría el plugin: completa la instancia con `/odd-ws:bootstrap` y vuelve a correr `ticket.py` (en el ensayo y, después, en la corrida real).

**Los códigos de salida:**

- **0:** hecho.
- **1:** el pedido no se puede cumplir, y el mensaje dice por qué. Un id con otra carpeta (nombra las que ya existen, archivadas incluidas): pregúntale al usuario si es el mismo ticket o si el id está mal. Un id o un slug inválido: corrígelo y vuelve a mostrar el ensayo. Una plantilla ausente (`falta tickets/_plantilla/CLAUDE.md`): la instancia está incompleta, manda al usuario a `/odd-ws:bootstrap`.
- **2:** error de uso o de entorno. Sin instancia (`no hay workspace.config.json …`) o con la config rota: manda al usuario a `/odd-ws:doctor`, que dice qué falta. Con un uso mal formado, corrige el comando.

## Los comandos

| Script | Para qué | Salidas |
|---|---|---|
| `ticket.py` | crea `tickets/<id>-<slug>/` desde la plantilla sin pisar nada; `--ensayo` solo muestra | 0 ok · 1 pedido rechazado (conflicto, id o slug inválido, plantilla ausente) · 2 error de uso o de entorno |
| `ticket.py <id> <slug> --backlog` | crea el ticket como la fila de arriba, sin marcarlo como activo, para el backlog; va también con `--ensayo` | 0 lo mismo que arriba y `backlog: no queda como ticket activo` · 1 y 2 como arriba |
| `ticket.py --renombrar <id> <slug>` | mueve la carpeta del ticket a `<id>-<slug>` sin correr git: corrige la marca de ticket activo, las entregas y los enlaces relativos de los otros tickets, e imprime el `git branch -m` de la rama para el usuario; `--ensayo` solo muestra | 0 `movido …`, sus pasos y las líneas `rama:` · 1 sin carpeta o con varias, id o slug inválido, el mismo nombre, un destino que existe u otro renombre a medias · 2 error de uso o de entorno, una carpeta que no se pudo mover o un renombre a medias, que la misma corrida retoma |
| `ticket.py --partir <id> <id-nuevo> <slug>` | crea el ticket nuevo como de backlog e imprime los enlaces recíprocos sin escribirlos; `--ensayo` solo muestra | 0 dos líneas `enlace para <ticket>/CLAUDE.md: …` · 1 sin carpeta o con varias, id o slug inválido, el mismo id, un id nuevo con carpeta o plantilla ausente · 2 error de uso o de entorno |
| `ticket.py --activar <id>` | marca como activo el ticket de ese id, en la instancia y en esta sesión, que lo recibe al arrancar y tras cada `/compact`; crear un ticket ya lo marca | 0 `ticket activo: <carpeta>` · 1 sin carpeta, con varias o id inválido · 2 error de uso o de entorno |
| `ticket.py --desactivar <id>` | quita la marca de esta sesión y la de la instancia, cada una solo si es de ese ticket | 0 sin sesión: `sin ticket activo` o `ticket activo: <carpeta> (no es el <id>)`; con sesión, dos líneas: `marca de la instancia: …` y `ticket de esta sesión: …` · 2 error de uso o de entorno |
| `ticket.py --activo` | dice el ticket activo de esta sesión, o la marca de la instancia si no guardó uno; no escribe nada | 0 `ticket activo: <carpeta>` o `sin ticket activo` · 2 error de uso o de entorno |
| `ticket.py --siguiente [<prefijo>]` | propone el siguiente id consecutivo, con el prefijo de `tickets.prefix` o el que se le pasa; no escribe nada | 0 `siguiente: <id>` · 1 sin prefijo o prefijo inválido · 2 error de uso, sin instancia o config rota |
| `ticket.py --cobertura` | repite los avisos `capas-cobertura` y `hooks-de-repos` del doctor: cuenta por extensión lo versionado en los repos que ninguna capa clasifica, sin los docs; los datos y la configuración (`.json`, `.jsonc`, `.yml`, `.yaml`, `.toml`, `.lock`, `.ini` y los archivos sin extensión) y las extensiones de `sin_capa` son esperados y no avisan; después, los repos con hooks propios en su `.claude/settings.json` o `.claude/settings.local.json`; solo lee, salvo la marca de la sesión en `.claude/estado/` | 0 `aviso capas-cobertura: …` y su `cómo:` (solo las extensiones no esperadas, y la línea `"sin_capa": [...]` para reconocer las que van sin capa a propósito), una vez por sesión, y después `capas-cobertura: …; ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor`, sin el `cómo:`; `capas-cobertura: sin capa y esperados: …` si solo quedan esperados, o `capas-cobertura: todo lo versionado en los repos tiene capa o es doc`; y, si algún repo trae hooks, `aviso hooks-de-repos: …` y su `cómo:` · 2 error de uso, sin instancia o config rota |
