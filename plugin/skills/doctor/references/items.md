# Los ítems del doctor

Detalle del `SKILL.md` de `/odd-ws:doctor`: qué revisa cada ítem. Se lee cuando hay que explicar un ítem de la salida; qué hacer con cada uno lo dice «Reglas» del `SKILL.md`.

## En un clon de `odd-ws`

También revisa sus hooks y la lista negra.

## En una instancia

- `plugin-root`: la ruta del plugin que usa su pre-commit, anotada en `workspace.local.json`.
- `plugin-prueba`: solo si el doctor corre desde una copia de prueba y la instalada está habilitada.
- `config`: que la config carga entera, rutas locales incluidas.
- `instancia-hooks`: que su pre-commit corra de verdad, desde `.githooks` o desde los hooks que el usuario ya tenía.
- `instancia-eol`: que su `.gitattributes` deje en LF toda la instancia y el hook (con gentle-ai instalado, también que su `.gitignore` ignore `.atl/`). Si una regla del usuario pisa `* text=auto eol=lf`, los saltos de línea de la instancia los decide esa regla; el hook tiene que quedar en LF igual. La línea se reconoce por sus atributos: vale escrita con ellos en otro orden o separados por tabs o por más de un espacio.
- `instancia-remoto`: que la instancia tenga remoto cuando ya tiene tickets.
- `capas-cobertura`: las extensiones versionadas de sus repos que ninguna capa cubre, y la capa o la regla que se quedó sin archivos porque se renombró su carpeta.
- `hooks-apagados`: los hooks que apaga `disabled_hooks` en `workspace.config.json`.
- `perfil`: solo si el `CLAUDE.md` raíz es el reducido del perfil `controles` y la config no lo declara.
- `hooks-de-repos`: los repos de la config que traen hooks propios de un CLI declarado (como su `.claude/settings.json`).
- `registro-repos`: que cada repo de git de la config que no está dentro de la instancia tenga su entrada en `~/.odd-ws/instancias.json`, que Claude Code tenga odd-ws encendido ahí, y las entradas inválidas o el registro ilegible.
- `hooks-fallas`: las fallas de los hooks anotadas en `.claude/estado/fallas-de-hooks.jsonl`. En Claude Code el usuario ya vio un aviso y suele llegar por él.
- `hooks-arranque`: en Claude Code, que el hook de Bash frene un push forzado de prueba, que va como texto y nunca se ejecuta, y que `writer_guard` cargue. En FALTA, lo que no tiene vuelta ya no se frena: como mucho, Claude Code le pregunta al usuario. Es AVISO si no arrancó en 5 s o no hay con qué probarlo. En Codex y en Pi solo mide si arranca.
- `plantillas`: las copias de las plantillas del plugin (`CLAUDE.md` raíz, `tickets/_plantilla/CLAUDE.md`, `.githooks/pre-commit` y la prueba de las reglas de cada capa) que cambiaron desde la versión anotada en `"plantillas"` de `workspace.config.json`. Si lo anotado es de una versión más nueva que la del plugin, no tiene arreglo: hay que actualizar odd-ws. Lo mismo con un `writer-<capa>` de una plantilla más nueva.
- `desviaciones`: que cada fila de `.claude/reglas/desviaciones.csv`, las desviaciones conocidas de la instancia, esté bien formada (sin el archivo es OK).
- `carga-entera`: que lo que se carga entero no pase de su tope en bytes (16 KiB el `CLAUDE.md` raíz, 32 KiB el de cada ticket activo y 17 KiB cada `SKILL.md` de `.claude/skills`, porque al compactar Claude Code vuelve a adjuntar cada skill hasta 20 000 caracteres y corta el resto).
- `instancia-plugin`: que su `.claude/settings.json` habilite el plugin, que ninguna de sus carpetas lo tenga encendido con sus dos nombres, y que la plantilla de ticket y los tickets abiertos enciendan el nombre que usa esta máquina.
- Un ítem `writer-<capa>` por cada capa declarada, que revisa `.claude/agents/writer-<capa>.md` contra la plantilla del plugin, y en el perfil completo el ítem `writer-sin-capa`, con su propia plantilla (con `"profile": "controles"`, un solo `writers` en NO APLICA).
- Dos ítems de sus agentes: `agentes-skills`, que las skills de `skills:` existan y se precarguen de verdad (en Codex y Pi, en la instancia, que es de donde las leen), y `agentes-hooks`, que ningún agente declare `hooks:` en el frontmatter.
- `scriptdom`: que el análisis de ScriptDom corra si una regla calibrada lo pide con `requiere=("scriptdom",)`.
- `linea-base`: las reglas que hoy no frenan, una por línea: la que la matriz lista y no está en su lugar, la que falta probar (nunca se probó, o cambió su código), la que salta en código que nadie corrigió ni aceptó y la que alguien anotó que se equivoca, con su fecha. Si no hay ninguna, sale solo con `--todo`: cuántos lugares de código viejo aceptó cada regla en `.claude/registro/linea-base.json` (sin el archivo es NO APLICA). El arreglo corre `python3 "<S>/reglas.py" --calibrar <capa> <carpeta> --guardar` por capa y lo imprime. Con `--detalle` muestra cada línea donde salta la regla; con `--legado <ID>=<grupo>[,<grupo>…]`, y los grupos que él mismo da, acepta ese código viejo como está. Si se corrige el código, se repite sin `--legado`.
- Con gentle-ai instalado, un ítem `rdd-<repo>` por cada repo de la config, con el estado del RDD en ese repo.

## Los ítems de cada CLI

Salen solo para los que declara la instancia en `hosts`. Sin la clave, Claude Code: `claude`, `marketplace` y `hooks-usuario`, los hooks de tu `settings.json` de usuario que también corren aquí, además de `instancia-plugin`.

Con `codex` declarado, suma:

- `codex`: versión ≥ 0.144.
- `codex-plugin`: instalado en el caché de Codex, habilitado en `[plugins]` y fijado en una versión: sin `--ref`, Codex lo actualiza solo al abrirse y sus hooks dejan de correr hasta que se aprueban. Avisa también si está encendido con sus dos nombres, porque cada hook corre dos veces, o solo con el viejo, porque ahí ya no le llegan versiones.
- `codex-hooks`: cada hook con su confianza en `[hooks.state]`, y que esta instancia ya trabajó en Codex con la versión instalada.
- `codex-proyecto`: la raíz o su repo con confianza en `[projects]`.
- `codex-config`: `.codex/config.toml` con el fallback a `CLAUDE.md`.
- `codex-agentes`: cada `.codex/agents/<agente>.toml` igual al que sale de su `.md`.
- `hooks-host`: ningún hook con un `--host` desconocido, vacío o de otro host.

Con `hosts` inválido sale un solo ítem `hosts` en FALTA.
