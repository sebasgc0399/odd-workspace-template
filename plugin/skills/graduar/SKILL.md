---
name: graduar
description: Convierte en regla una corrección de la sesión, para que el agente no repita el error, o corrige una regla que ya existe. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:graduar

Vuelve regla el error que te corrigieron, con **un solo sí**, desde la instancia o el repo de código. `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`. Los comandos van con `python3`; solo Codex y Pi en Windows usan `python`.

## 1. El ensayo

```bash
python3 "<S>/graduar.py" --busca 'SELECT\s+\*' --mensaje 'nombra las columnas' --ruta 'db/pedidos.sql' --error 'SELECT * FROM pedidos' --motivo 'puse SELECT *'
```

En una línea, sin archivos. Entre comillas simples, `'` va como `\x27`, `"` como `\x22` y `$${` como `\x24${`.

- **`--busca`**: la forma del error, sin nombres de variables, como regex de Python.
- **`--mensaje`**: cómo se corrige.
- **`--ruta` y `--error`**: el archivo y la línea nueva que te corrigieron, tal cual, no una vieja (una clave de verdad, cambiada por una falsa).
- **Además:** `--salvo` (lo que está bien, como `'^\s*#'`), `--en` y `--fuera-de` (carpeta, archivo o `'*_test.go'`) y `--severidad SUGGESTION` (solo avisa).

Otros casos:

- **El error llegó a un commit:** `python3 "<S>/reglas.py" --incidente <repo> --commit <commit de la corrección>` da su ubicación (sin `--commit` si no está commiteada). Va en `--incidente <ubicación>`, sin `--ruta` ni `--error`.
- **Viene de una regla ya escrita** (un `CLAUDE.md`): solo las que un código comprueba y no tienen vuelta atrás o ya incumpliste, con un `--error` de ejemplo. Muéstralas juntas y pide **un solo sí**. Las que cumples están bien ahí.
- **Ningún código lo comprueba:** muestra una línea para el `CLAUDE.md` de ese repo (sin él, su `AGENTS.md`) y, con el sí, agrégala, sin commit. Si ya estaba escrita y la incumpliste, `--destino pasiva --resumen '<la regla>' --motivo '(a) <por qué>'`.
- **Un archivo que no debía entrar a un repo:** `--destino guard --nombre '(^|\x2f)google-services\.json$'`, con `--ruta`, `--mensaje` y `--motivo`. Pregunta antes del `git add`.
- **Una regla se equivoca:** `--corrige SQL-01` la muestra. Súmale lo que cambia y `--motivo`. No la edites a mano: dejaría de bloquear. Si sobra, `--retira SQL-01` y `--motivo`.

## 2. El sí

Si el ensayo dice qué corregir, hazlo y repite. Si no, muestra la salida tal cual y pide el sí, que cubre el código viejo que lista y el commit, aunque la config tenga `ask_before_commit`. Si pide elegir, elige el usuario. Con el sí, el mismo comando con el `--aplicar` del final: commitea en la instancia, nunca en un repo de código aparte.

## Si necesita código

Para varias líneas u otro archivo. Antes, avísale: «te va a pedir permiso para correr el código de la regla; es este».

```bash
python3 "<S>/graduar.py" --resumen '<la regla>' --motivo '<qué pasó>' --regla - <<'REGLA'
import re


class SinCatchVacio:
    id = ID
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/cierre.sql", "texto": "BEGIN CATCH\nEND CATCH"}

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "mensaje": "el CATCH registra el error", "fragmento": m.group(),
                 "linea": ctx["texto"].count("\n", 0, m.start()) + 1} for m in re.finditer(r"BEGIN CATCH\s+END CATCH", ctx["texto"])]
REGLA
```

`id = ID` queda así, y una constante va dentro de la clase. `--en` y `--fuera-de` no van con `--regla`: mira `relativa`. `sembrado` es el error, o `{"ubicacion": "<ubicación>"}`. `ctx` trae `agregadas` (las líneas nuevas: pares `(número, línea)`), `relativa` (la ruta en el repo) y `ruta` (la del disco). En PowerShell: `$OutputEncoding = [Text.Encoding]::UTF8; @'…'@ | python3 …`.
