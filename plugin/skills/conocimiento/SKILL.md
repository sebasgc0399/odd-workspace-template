---
name: conocimiento
description: Diagnostica la salud de los docs de la instancia, con los links rotos, las citas que ya no apuntan a nada y los docs vencidos.
disable-model-invocation: true
---

# /odd-ws:conocimiento

**Diagnostica, no opera.** Es de solo lectura: la salida es triaje para el usuario. No edites docs por tu cuenta.

Corre desde la carpeta de la instancia. Dónde viven los docs lo dice la sección opcional `knowledge` de `workspace.config.json`:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/conocimiento.py" [--v]
```

Los comandos van con `python3`; solo Codex y Pi en Windows usan `python`.

Revisa los docs indexados, los links, las anclas, las cifras en los headings, el tope de líneas del índice, la frescura por frontmatter, las citas `ruta:línea` y lo que falta commitear. Con `--v` lista todos los hallazgos, sin acotar.

**Salidas:**
- 0: sano;
- 1: algún FAIL;
- 3: solo deuda (warn);
- 2: error (sin instancia, config rota o git roto).

**Las citas `ruta:línea`** de los docs de `knowledge.docs` van entre backticks, con la ruta relativa a la raíz de un repo de la config y una línea o un rango: `src/app.py:12` o `src/app.py:12-20`.
- Un archivo que no está en ningún repo, o una línea fuera del archivo, es FAIL: corrige la cita.
- Un archivo que cambió en git después de la fecha `verificado:` del doc es deuda: relee las líneas citadas y, si siguen bien, actualiza la fecha.
- Un nombre sin carpeta se comprueba solo si está en la raíz de un repo; las URLs, las horas y las rutas de una máquina no son citas. Si a la config le falta la ruta local de un repo, el chequeo sale «n/a» con el motivo.

## Al cerrar

Para cada hallazgo, propón un destino (el ticket que lo originó, un ticket nuevo o el cierre del ticket en curso) y pregunta antes de escribir nada.
