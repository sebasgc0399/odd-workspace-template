# Completar una instancia

La raíz ya tiene `workspace.config.json`: el script crea lo que falta y no pisa nada. `<S>`, `<raíz>` y `<spec>` son los del `SKILL.md`; aquí `<raíz>` es la carpeta que tiene ese archivo.

1. **La spec.** Lee `workspace.config.json` y `workspace.local.json`, y escribe `<spec>` con la herramienta de archivos, fuera de la instancia: `{"spec_version": 1, "proyecto": {"nombre": "<nombre>"}, "config": <la config>, "local": <el local, sin plugin_root>}`. La config va **tal cual**: es del usuario y el script no la reescribe, así que no la cambies para que la spec pase. Propón solo el nombre del proyecto.
2. **El ensayo:** `python3 "<S>/bootstrap.py" --spec "<spec>" --raiz "<raíz>" --ensayo --commitear`. En `completo`, muéstralo como dice `references/completo.md`, sin el bloque «Lo que decides». En `controles`, di en una lista corta qué se crearía y, aparte, las líneas que piden atención (`references/propuesta.md` dice cuáles son). Cierra con «¿Lo aplico así, o quieres cambiar algo?».
3. **Con el sí,** el mismo comando sin `--ensayo`. Lee antes `references/aplicacion.md`, que dice cómo leer su salida.
4. **El doctor:** `python3 "<S>/doctor.py"`. Muestra su salida, que trae solo lo que pide algo, y ofrece los arreglos de a uno.

## El perfil

- **El perfil es el que ya tiene.** Sin la clave `profile` es `completo`: no le agregues `"profile": "controles"` ni se lo propongas.
- **Pasar de `controles` a completo.** Si la config ya no tiene `profile` y el `CLAUDE.md` raíz es el reducido (tiene la línea `<!-- odd-ws:perfil controles -->`), el usuario está pasando a completo. Antes del ensayo, dile que lo borre si no lo editó: el script no lo reemplaza, y sin borrarlo la instancia queda con el reducido y el doctor lo avisa. Si lo editó, que lo borre igual y pase sus cambios al completo después. Y que commitee su cambio de `workspace.config.json`: el script commitea solo lo que crea. El resto (writers, revisores, criterios y la plantilla del ticket) lo completa el script sin pisar nada. Su config no trae `tickets` ni `own`: dile qué hacen (`references/decides.md`), por si quiere agregarlas antes. Al final va el cierre de `references/completo.md`.
- **Bajar de completo a `controles` no se soporta** en esta versión: si la config de una instancia completa pasa a `"profile": "controles"`, el script no borra nada, y los writers, los revisores, los tickets y el `CLAUDE.md` completo quedan.
