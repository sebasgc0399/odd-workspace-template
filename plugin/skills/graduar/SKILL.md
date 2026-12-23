---
name: graduar
description: Convierte en regla una corrección de la sesión, para que el agente no repita el error, sin ticket y también en el perfil controles. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:graduar

Vuelve una regla el error que el usuario te corrigió, con un comando y **un solo sí**, en `controles` o en `completo`. Corre desde la instancia o desde una sesión en el repo de código. `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`. En Windows con Codex o Pi, los comandos van con `python` en vez de `python3`. En Codex la skill es `$graduar`, y en Pi, `/skill:graduar`.

## 1. El error

Son las líneas que te corrigieron, tal como las escribiste.

- **Se corrigió antes de un commit:** el texto de tu edición en esta sesión.
- **Llegó a un commit:** `python3 "<S>/reglas.py" --incidente <repo> --commit <commit de la corrección>` (sin `--commit` si la corrección está sin commitear) da cada bloque con su ubicación, `<repo>:<ruta>@<hash>:<ini>-<fin>`. Elige el que tiene el error.

`<repo>` es su nombre en `workspace.config.json`, no su ruta.

## 2. La regla

Escríbela con tu herramienta de archivos, sin heredoc (pide otro permiso), en un temporal fuera de la instancia y del repo:

```python
import re


class SinSelectAsterisco:
    id = ID
    severidad = "CRITICAL"
    sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}

    def verificar(self, ctx):
        return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n, "fragmento": linea.strip(),
                 "mensaje": "nombra las columnas, sin SELECT *"}
                for n, linea in ctx["agregadas"] if re.search(r"SELECT\s+\*", linea, re.I)]
```

- **`id = ID`** queda así: el número lo pone el comando.
- **`severidad`** es `CRITICAL`, `WARNING` o `SUGGESTION`.
- **`sembrado`** es el error del paso 1, sin retocarlo (salvo una clave de verdad, que va cambiada por una falsa): su ruta en el repo y su texto o, si llegó a un commit, `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`.
- **`ctx`** trae `agregadas` (las líneas nuevas, con su número), `texto` (el archivo entero), `relativa` (su ruta en el repo) y `es_nuevo`.
- **`modo`**: `bloqueo` frena y `aviso` solo avisa.
- **`mensaje`** le dice al agente cómo corregirlo.

Que atrape la forma del error, no solo esa línea. Si ocupa varias líneas, mira `ctx["texto"]` o las `agregadas` seguidas, y da la línea donde empieza. Hay dos casos sin clase:

- **Ningún código lo puede comprobar:** el archivo es una línea, `ID: <la regla>`, con `--destino pasiva` y un motivo que empieza con `(a)`. Se le recuerda al agente, sin frenar nada.
- **Algo que no debía entrar a un repo:** el archivo es `{"nombre": "(^|/)google-services\\.json$", "mensaje": "el google-services.json no entra al repo", "sembrado": {"ruta": "app/google-services.json"}}`, con `--destino guard`. `nombre` se busca en la ruta; `contenido`, en el texto. Pregunta antes del `git add`. Si ninguna capa cubre el archivo, `--capa` es cualquiera de ese repo.

En los dos, si el error llegó a un commit, suma `--incidente <ubicación>`.

## 3. El ensayo y el sí

```bash
python3 "<S>/graduar.py" --capa <capa> --regla <archivo> --resumen '<la regla en una línea>' --motivo '<qué pasó y qué pidió el usuario>'
```

`<capa>` es la de `workspace.config.json` que cubre ese archivo. El ensayo prueba la regla sin escribir nada. Si sale con error, dice qué corregir: hazlo y repite. Si dice que solo avisa, sigue lo que propone; qué código viejo se acepta con `--legado` lo decide el usuario.

Muéstrale la salida tal cual y pide el sí. Es el único: cubre también el commit, aunque la config tenga `ask_before_commit`.

## 4. Con el sí

El mismo comando con `--aplicar`: escribe y commitea en la instancia, nunca en el repo de código, sin push. Muestra su salida y termina. Si falla, deja todo como estaba y dice por qué: arréglalo y, si cambiaste la regla, vuelve al ensayo.
