# Completar una instancia

Si la raíz del paso 1 ya tiene `workspace.config.json`, es completar una instancia:

- Lee `workspace.config.json` y `workspace.local.json`.
- La spec lleva esa config **tal cual**, y como `local` lo que diga `workspace.local.json`, sin `plugin_root`.
- Propón solo lo que no está en la config: el nombre del proyecto.
- No la cambies para que la spec pase. La config es del usuario y el script no la reescribe.
- **Pasar de `controles` a completo.** Si la config ya no tiene `profile` y el `CLAUDE.md` raíz es el reducido (tiene la línea `<!-- odd-ws:perfil controles -->`), el usuario está pasando a completo. Antes del ensayo, dile que lo borre si no lo editó: el script no lo reemplaza, y sin borrarlo la instancia queda con el reducido y el doctor lo avisa. Si lo editó, que lo borre igual y pase sus cambios al completo después. El resto (writers, revisores, criterios y la plantilla del ticket) lo completa el script sin pisar nada.
- **Bajar de completo a `controles` no se soporta** en esta versión: si la config de una instancia completa pasa a `"profile": "controles"`, el script no borra nada, y los writers, los revisores, los tickets y el `CLAUDE.md` completo quedan.
