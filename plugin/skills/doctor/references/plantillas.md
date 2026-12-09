# El ítem `plantillas`: fusionar antes de arreglar

Detalle de la regla de `plantillas` del `SKILL.md` de `/odd-ws:doctor`. Se lee cuando el ítem sale en AVISO, antes de ofrecer `--arreglar plantillas`.

Lee cada copia del detalle: las «sin tocar» no tienen nada del usuario y `--arreglar` las reemplaza; las «editadas» tienen cambios suyos.

1. **Las editadas, primero y de a una,** con `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/fusionar_plantillas.py"`: muéstrale qué cambió la plantilla desde la versión de su copia (`--diff <copia>`, no escribe), propón la fusión de 3 vías (`--fusionar <copia>`, tampoco escribe) y, con su sí, escríbela (`--fusionar <copia> --escribir`).
2. **Si choca,** sale con la cantidad de conflictos, muestra solo esos bloques y no escribe nada: resuélvelos con el usuario en la copia, con lo que dice `Doc/actualizar.md` del repo del plugin para esas versiones, y escribe con su sí. Si sale con 255, pásale el motivo y fusiona la copia a mano con él, con `Doc/actualizar.md`.
3. **Recién después, `--arreglar plantillas`,** que reemplaza las sin tocar y anota la versión en `"plantillas"` de `workspace.config.json`: anotarla antes deja las editadas sin fusionar y el ítem en OK. Antes de pedir el sí, di qué copias va a reemplazar.
4. **Después,** propón commitear las copias.
