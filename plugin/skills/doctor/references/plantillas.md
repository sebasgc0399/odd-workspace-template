# El ítem `plantillas`: qué hacer con cada copia

Detalle de la regla de `plantillas` del `SKILL.md` de `/odd-ws:doctor`. Se lee cuando el ítem sale en AVISO y nombra copias «editadas».

Las copias «sin tocar» no tienen nada del usuario, y `--arreglar plantillas` las reemplaza. Las «editadas» tienen cambios suyos, y el arreglo no las toca. El orden no importa: la versión de `"plantillas"` en `workspace.config.json` no se anota mientras a una editada le falte lo nuevo.

1. **Las editadas, de a una,** con `python3 "<S>/fusionar_plantillas.py"`: muéstrale qué cambió la plantilla desde la versión de su copia (`--diff <copia>`, no escribe), propón la fusión de 3 vías (`--fusionar <copia>`, tampoco escribe) y, con su sí, escríbela (`--fusionar <copia> --escribir`).
2. **Si choca,** sale con la cantidad de conflictos y muestra solo esos bloques. Con su sí, escríbela igual (`--escribir`): entra todo lo que no choca y, en cada bloque, queda la versión del usuario. Muéstrale lo que quedó fuera de cada bloque, pregúntale si quiere algo de ahí y pásalo a la copia. Pero si la copia es código (el pre-commit o la prueba de una capa), con un choque no escribe nada: con su sí, copia encima la plantilla nueva y vuelve a poner sus cambios, que el mensaje muestra. Si sale con 255, pásale el motivo y fusiona la copia a mano con él, con `Doc/actualizar.md` del repo del plugin.
3. **Para cerrar,** si todas se fusionaron sin chocar, `--arreglar plantillas` anota la versión. Si alguna chocó, se fusionó a mano o el usuario la deja como está, corre `--arreglar plantillas --dejar-editadas`: anota la versión, reemplaza las sin tocar y deja como están todas las editadas que queden. Antes, nombra unas y otras, y pide su propio sí.
4. **Después,** propón commitear las copias, y mira con él la tabla «Lo que el doctor no hace por ti» de `Doc/actualizar.md`, en el repo del plugin: las filas de las versiones que se saltó.
