---
name: graduar
description: Convierte en regla una corrección de la sesión, para que el agente no repita el error, o corrige una regla que ya existe. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:graduar

`<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`. Los comandos van con `python3`; solo Codex y Pi en Windows usan `python`.

## 1. El ensayo

```bash
python3 "<S>/graduar.py" --busca 'SELECT\s+\*' --mensaje 'nombra las columnas' --ruta 'db/pedidos.sql' --error 'SELECT * FROM pedidos' --motivo 'puse SELECT *'
```

En una línea. Entre comillas simples, `'` va como `\x27`, `"` como `\x22` y `$${` como `\x24${`.

- **`--busca`**: la forma del error, sin nombres de variables, como regex de Python.
- **`--mensaje`**: cómo se corrige.
- **`--ruta` y `--error`**: el archivo y la línea nueva que te corrigieron, tal cual, no una vieja (una clave, cambiada por una falsa).
- **Además:** `--salvo` (lo que está bien: `'^\s*#'`), `--en` y `--fuera-de` (carpeta o `'*_test.go'`) y `--severidad SUGGESTION` (solo avisa).

Otros casos:

- **El linter ya la trae:** propón encenderla ahí.
- **El error llegó a un commit:** `python3 "<S>/reglas.py" --incidente <repo> --commit <commit de la corrección, si lo hay>` da lo que va en `--incidente <ubicación>`, sin `--ruta` ni `--error`.
- **Viene de una regla ya escrita** (un `CLAUDE.md`): solo las que un código comprueba y no tienen vuelta atrás o ya incumpliste, con un `--error` de ejemplo. Ensáyalas, muéstralas juntas y pide **un solo sí**.
- **Ningún código lo comprueba:** muestra una línea para el `CLAUDE.md` de ese repo (o `AGENTS.md`) y, con el sí, agrégala, sin commit. Si ya estaba y la incumpliste, refuérzala: «va en el mismo cambio, aunque no te lo pidan». Si ya lo decía, `--destino pasiva --resumen '<la regla>' --motivo '(a) <por qué>'`.
- **Un archivo que no debía entrar:** `--destino guard --nombre '(^|\x2f)google-services\.json$'`, `--ruta`, `--mensaje` y `--motivo`.
- **Una regla se equivoca:** `--corrige SQL-01` la muestra. Súmale el cambio y `--motivo`. No la edites a mano: dejaría de bloquear. Si sobra, `--retira SQL-01` y `--motivo`.

## 2. El sí

Haz lo que pida el ensayo, acota si salta en líneas buenas, y repite. Cuéntaselo corto, sin la expresión ni la clave, y pide el sí. Siempre: la línea del error, tal cual; qué busca, dónde y si frena o solo avisa; el código viejo que acepta, con su total; y que queda en un commit de su carpeta de reglas (también con `ask_before_commit`): su código no cambia. Si pide elegir, elige él. **Elegir no es el sí:** si eso cambia la regla, también al corregir una, corre el ensayo nuevo, cuéntaselo y termina ahí el turno. Con el sí a ese ensayo, el mismo con `--aplicar`.

## Si necesita código

Para varias líneas u otro archivo. Avísale: «te va a pedir permiso para correr el código de la regla; es este».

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

`id = ID` queda así, y las constantes, dentro de la clase. `sembrado` es el error, o `{"ubicacion": "<ubicación>"}`. `ctx` trae `agregadas` (las líneas nuevas: pares `(número, línea)`), `relativa` y `ruta`. En PowerShell: `$OutputEncoding = [Text.Encoding]::UTF8; @'…'@ | python3 …`.
