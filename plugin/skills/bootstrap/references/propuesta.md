# La propuesta del paso 3

Qué es cada término de lo detectado y cómo se llena la parte de arriba de la respuesta, hasta «Lo que decides». El esqueleto fijo está en el `SKILL.md`.

## Los términos de lo detectado

Cada término que aparezca lleva su explicación en una línea:

- **El nombre del proyecto** (`proyecto.nombre`).
- **Los repos:** su nombre corto, que es la clave en `config.repos`, y su ruta, que va a `local.repos.<repo>.path`.
- **Las capas.** El criterio es **una capa por tecnología**, es decir, por un juego de extensiones con convenciones propias: la config separa capas por extensión, no por carpeta ni por plataforma. Lo que genera una herramienta (por ejemplo, el proyecto nativo que arma un framework móvil) no lleva capa. **Los scripts del mismo lenguaje van en la misma capa:** en un proyecto TypeScript, `.js`, `.mjs` y `.cjs` van en la capa `ts`, y en uno Kotlin, `.kts` va en la capa `kt`. A un archivo que ninguna capa cubre no lo chequea ninguna regla de capa, y en el perfil `completo`, si no es doc (`.md`, `.txt` o `.rst`), lleva además el triaje de `/odd-ws:revisar` a modo `completo`: en la propuesta nombra las extensiones de `--proponer` que quedan sin capa y por qué. **A una capa solo se le ofrece sumar extensiones de su mismo lenguaje:** las del grupo de `mismo_lenguaje` que comparte alguna de sus extensiones. Ninguna otra se ofrece para esa capa: un `.json` o un `.yml` en un repo TypeScript queda sin capa, y es esperado. Lo que cuesta una capa: mantener su skill y su regla; en `completo`, también su writer y su revisor, y una corrida de revisor más **solo cuando un cambio la toca**. Por cada capa:
  - el nombre, en minúsculas y con guiones. `diseno` está reservado para el revisor de diseño;
  - las extensiones, como `.sql`, y los repos que la usan;
  - el `rule_prefix`: el prefijo de los ids de las reglas de esa capa en la matriz. La capa arranca sin reglas: las que entren a la matriz se van a llamar `<PREFIJO>-01`, `<PREFIJO>-02`… (en una capa `ts`, `TS-01`). Sale del nombre, en mayúsculas y dígitos, empezando por letra: `sql` da `SQL`, `capa-web` da `CW`. Tiene que ser único entre las capas.
- **Los commits.** En la instancia, el agente commitea sin pedir aprobación: el primer commit lo hace este script, y los siguientes, las skills. Con `"ask_before_commit": true`, pide el sí antes de cada uno. Propón dejarlo sin la clave.

`knowledge` y `hosts` son opcionales: súmalas solo si el usuario las menciona. `hosts` dice en qué CLI se trabaja la instancia (sin ella, solo Claude Code); el plugin conoce `claude-code`, `codex` y `pi`, y va dentro de `config`, como `"hosts": ["claude-code", "codex"]`.

## Cómo se llena el esqueleto

- **La tabla** lleva esos encabezados y esas filas, en ese orden: una fila «Repo» por repo y una «Capa» por capa. La columna «Qué significa» va tal cual, salvo el `<repo>` de la fila «Repo», que lleva el nombre corto de ese repo, como en «Propuesta» (`local.repos.mi-proyecto.path`), y el `<por qué>` de la fila «Extensiones sin capa» (abajo). No sumes filas (la raíz, el stack) ni cambies las etiquetas o los encabezados.
- **Extensiones sin capa:** las de `--proponer` que ninguna capa cubre, sin las de docs (`.md`, `.txt` y `.rst`), escritas como las da `--proponer`, separadas por coma: los archivos sin extensión van como `(sin extensión)`, con los paréntesis. `<por qué>` es «Son datos o configuración: es lo esperado.», tal cual, si todas son de las esperadas: `.json`, `.jsonc`, `.yml`, `.yaml`, `.toml`, `.lock`, `.ini` y los archivos sin extensión. Si alguna no lo es, es una frase corta con el motivo de cada una de esas (por ejemplo, que la genera una herramienta). Sin ninguna, la propuesta dice «ninguna» y `<por qué>` no va.
- **El ensayo:** un grupo «Capa» por capa, y los grupos van tal cual aunque algo ya exista o no haga falta: eso lo dicen las líneas que piden atención. Con Codex o Pi en `hosts`, el grupo de cada capa y «Lo común» suman al final, en pocas palabras, lo que el ensayo crea para ese CLI.
- **En `completo`,** cambian la tabla y el ensayo, como dice `references/decides.md`.
- **Lo que pide atención** va justo antes de «Lo que decides», con los `avisos` de `--proponer` y después las líneas del ensayo que lo piden (ver `references/ensayo.md`), tal cual y sin comentarios: el paso 4 comenta las que lo necesitan después de aplicar. Si no hay ninguna, el título y su bloque no van, y «Lo que decides» sigue al ensayo.
