# Estudio: cuánto de una skill vuelve después de compactar

> Calibración de I197 (R50). No trae cambios de código. Medido el 2026-12-14 sobre odd-ws `0.47.0` y Claude Code 2.1.307 a 2.1.346. «Medido» quiere decir sacado de transcripts reales o de corridas en esta máquina; el método está al final.

## 1. La pregunta

Al compactar, Claude Code resume la conversación y vuelve a adjuntar las skills que se invocaron. La documentación dice: «keeping the first 5,000 tokens of each. Re-attached skills share a combined budget of 25,000 tokens» (https://code.claude.com/docs/en/skills, «Skill content lifecycle»), y que el corte conserva el principio del archivo (https://code.claude.com/docs/en/context-window). El plugin no tenía un tope para todas sus skills: `bootstrap` pesa 31 443 bytes, `abrir` 25 549 y el doctor 18 961.

La pregunta: ¿dónde corta de verdad, y qué tope tiene que cumplir cada `SKILL.md` del plugin para volver entero?

**La respuesta corta:** corta en 20 000 caracteres por skill, y el total visto llega a unos 100 000. Son los 5000 y 25 000 tokens de la documentación contados a 4 caracteres por token, no con el tokenizador real. El tope de 17 KiB en bytes que el doctor ya vigila en las skills de una instancia alcanza, con margen, y pasa a valer para todas las skills del plugin.

## 2. Lo medido

En los transcripts de 30 sesiones reales con la extensión, cada compactación deja un adjunto `invoked_skills` con el texto de cada skill que vuelve:

| Lo que se ve | Dato |
|---|---|
| La skill más larga que volvió entera | 17 243 caracteres (`odd-ws:abrir` de una versión anterior) |
| Dónde se cortan las demás | 19 999 o 20 000 caracteres, en todas las versiones de 2.1.325 a 2.1.346 |
| La marca del corte | «[... skill content truncated for compaction; use Read on the skill path if you need the full text]» |
| Skills cortadas | `odd-ws:bootstrap` (en 2.1.337, 2.1.339, 2.1.340 y 2.1.346), `claude-api` y cuatro skills de usuario de 27 a 40 KB |
| La excepción | `update-config`, una skill integrada, volvió con 60 000 caracteres en 2.1.346: tiene su propio tope |
| El total más alto | 98 056 caracteres en 8 skills, en una sola compactación |

El texto que vuelve no es solo el `SKILL.md`: empieza con la línea de la carpeta de la skill y termina con los argumentos de la invocación.

## 3. Por qué no son tokens reales

En una corrida con Opus, invocar una copia de `abrir` (25 466 bytes) sumó 12 011 tokens a la caché, y una del doctor (18 801 bytes) 8301: el español del plugin rinde unos 2,2 bytes por token. Con ese tokenizador, 5000 tokens serían unos 11 KB, y las skills de 17 KB habrían vuelto cortadas; volvieron enteras. El corte cuadra con 20 000 caracteres, que es 5000 por 4.

## 4. El tope

`TOPE_DE_UNA_SKILL` del doctor es 17 × 1024 = 17 408 bytes. En UTF-8 un carácter ocupa uno o más bytes, así que una skill de 17 408 bytes tiene como mucho 17 408 caracteres y deja al menos 2592 para la línea de la carpeta y los argumentos antes del corte de 20 000. Una sola prueba lo vigila en todas las skills del plugin, leyendo el número del doctor. `cerrar` conserva su tope propio de 13 KiB, que es más estricto.

## 5. Lo que no sirve para medir

Dos corridas sin pantalla (`claude -p`, 2.1.337) invocaron skills, compactaron con `/compact` y pidieron un turno más. En ese modo Claude Code no vuelve a adjuntar ninguna skill después del resumen: no hay adjunto `invoked_skills` en el transcript, con o sin herramientas habilitadas. La calibración tiene que salir de sesiones con pantalla.

## 6. Método

Los transcripts están en `~/.claude/projects/<proyecto>/<sesión>.jsonl`. Para repetir la medición con otra versión de Claude Code:

```python
import glob, json, os
for ruta in glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")):
    with open(ruta, encoding="utf-8", errors="surrogateescape") as f:
        for linea in f:
            if '"invoked_skills"' not in linea:
                continue
            o = json.loads(linea)
            for skill in (o.get("attachment") or {}).get("skills", []):
                texto = skill.get("content", "")
                print(o.get("version"), skill.get("name"), len(texto), "truncated for compaction" in texto[-150:])
```

Una skill que vuelve cortada muestra la marca al final; el largo en caracteres es el tope de esa versión.
