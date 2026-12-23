---
name: graduar
description: Convierte en regla una corrección de la sesión, para que el agente no repita el error, sin ticket y también en el perfil controles. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:graduar

Vuelve una regla el error que el usuario te corrigió, con un comando y **un solo sí**, en `controles` o en `completo`, desde la instancia o desde el repo de código. `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`. En Windows con Codex o Pi, los comandos van con `python` en vez de `python3`. En Codex la skill es `$graduar`, y en Pi, `/skill:graduar`.

## 1. El error

Son las líneas que te corrigieron, tal como las escribiste.

- **Se corrigió antes de un commit:** el texto de tu edición en esta sesión.
- **Llegó a un commit:** `python3 "<S>/reglas.py" --incidente <repo> --commit <commit de la corrección>` (sin `--commit` si no está commiteada) da cada bloque con su ubicación, `<repo>:<ruta>@<hash>:<ini>-<fin>`. Elige el del error.

`<repo>` es su nombre en `workspace.config.json`, no su ruta.

## 2. El ensayo

```bash
python3 "<S>/graduar.py" --capa <capa> --resumen '<la regla en una línea>' --motivo '<qué pasó y qué pidió el usuario>' --regla - <<'REGLA'
import re


class SinSelectAsterisco:
    id = ID
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": linea.strip(),
                 "mensaje": "nombra las columnas, sin SELECT *"}
                for n, linea in ctx["agregadas"] if re.search(r"SELECT\s+\*", linea, re.I)]
REGLA
```

No escribas ningún archivo. `<capa>` es la que cubre el del error, en `workspace.config.json`. En PowerShell, en vez del heredoc: `$OutputEncoding = [Text.Encoding]::UTF8; @'…'@ | python3 …`.

- **`id = ID`** queda así: el número lo pone el comando.
- **`severidad`** es `CRITICAL`, `WARNING` o `SUGGESTION`.
- **`sembrado`** es el error del paso 1, sin retocarlo (salvo una clave de verdad, que va cambiada por una falsa): su ruta en el repo y su texto o, si llegó a un commit, `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`.
- **`ctx`** trae `agregadas` (las líneas nuevas, con su número), `texto` (el archivo entero), `relativa` (su ruta en el repo) y `es_nuevo`.
- **`modo`**: `bloqueo` frena y `aviso` solo avisa.
- **`mensaje`** le dice al agente cómo corregirlo.

Que atrape la forma del error, no solo esa línea. Si ocupa varias líneas, mira `ctx["texto"]` o las `agregadas` seguidas, y da la línea donde empieza. Hay dos casos sin clase:

- **Ningún código lo puede comprobar:** la regla es una línea, `ID: <la regla>`, con `--destino pasiva` y un motivo que empieza con `(a)`. Se le recuerda al agente, sin frenar nada.
- **Algo que no debía entrar a un repo:** la regla es `{"nombre": "(^|/)google-services\\.json$", "mensaje": "el google-services.json no entra al repo", "sembrado": {"ruta": "app/google-services.json"}}`, con `--destino guard`. `nombre` se busca en la ruta; `contenido`, en el texto. Pregunta antes del `git add`. Si ninguna capa cubre el archivo, `--capa` es cualquiera de ese repo.

Si el error llegó a un commit, suma `--incidente <ubicación>`.

## 3. El sí

Si el ensayo dice qué corregir, hazlo y repite. Si no, muéstrale la salida tal cual y pide el sí. Es el único: cubre el código viejo que lista y el commit, aunque la config tenga `ask_before_commit`. Si pide elegir, elige el usuario: aceptar es el paso 4.

## 4. Con el sí

El mismo comando, con la misma regla y el `--aplicar` de la última línea: escribe y commitea en la instancia, nunca en el repo de código, sin push. Muestra su salida y termina. Si falla, deja todo como estaba y dice por qué: arréglalo y vuelve al ensayo.
