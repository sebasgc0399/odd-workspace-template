# {{nombre}} — guía de trabajo

<!-- odd-ws:perfil controles -->

Raíz de la instancia de **{{nombre}}**, con el perfil `controles` de `odd-ws` (`"profile": "controles"` en
`workspace.config.json`). El plugin pone los controles: los guards, las reglas de cada capa y el doctor. El
método, la delegación y la revisión son los de tu herramienta (por ejemplo, gentle-ai): odd-ws no los
reemplaza ni trae los suyos.

## Qué controla esta instancia

- **Los comandos peligrosos** (`guard_comandos`): bloquea un force push, un `reset --hard`, un `clean -f` y
  los borrados recursivos fuera del scratch. En un repo con `"agent_readonly": true`, pregunta antes de
  cualquier git que no sea de lectura.
- **Las ediciones en una capa** (`verificar_capa`): si los no-negociables de la skill `capa-<capa>` no se
  cargaron, la primera edición se bloquea y los recibe; después de cada edición corren las reglas de la capa
  (`.claude/reglas/verificar_<capa>.py`).
- **El fin del turno** (`revisar_turno`): las reglas corren sobre los archivos de capa que cambiaron en el
  turno, aunque se hayan escrito por la terminal o con un script. Si entró un commit `fix(` o se repitió un
  bloqueo de `guard_comandos`, una línea propone graduarlo: díselo al usuario y no corras la skill.
- **El commit de la instancia** (`.githooks/pre-commit`): corre las pruebas de las reglas de cada capa.
- **La instalación** (`/odd-ws:doctor`): los hooks, la config, los CLI declarados y las extensiones de tus
  repos que ninguna capa cubre.

Un hook se apaga por instancia con `"disabled_hooks"` en `workspace.config.json`, y el doctor lo avisa.

## Los repos de código

La instancia es su propio repo de git, así que lo de cada repo no carga solo aquí:

- **Su acuerdo de trabajo** está en su `CLAUDE.md` (o `AGENTS.md`), en la ruta que da `workspace.local.json`:
  léelo antes de trabajar en ese repo, porque sus reglas valen también desde aquí.
- **Su memoria** vive en su proyecto de engram, no en el de la instancia: el que da `mem_current_project` con la
  ruta del repo como `cwd`. Busca en los dos. Guarda ahí con `mem_save`, ese `project` y sin `session_id` (el de
  esta sesión da `session_project_mismatch`); si da `unknown_project`, guarda desde una sesión en el repo.

## Cómo nacen las reglas

Una regla de capa se gana con origen y evidencia: entra como fila a `.claude/reglas/matriz.csv`, con su
evidencia en `.claude/reglas/evidencia.md`, y se cumple en su chequeo (`verificar_<capa>.py`) o en los
no-negociables de `capa-<capa>`. Aquí no hay tickets que cerrar, así que nacen por tres caminos:

- **`/odd-ws:graduar`** convierte en regla una corrección de la sesión, como un commit `fix(`: el incidente
  sale del diff de la corrección, leído de git.
- **`/odd-ws:cerrar memorias`** lee las memorias del proyecto (las de la instancia y las de cada repo) y
  propone cuáles graduar a la matriz; un bloqueo repetido llega ahí una vez guardado como memoria.
- **`/odd-ws:paquetes`** trae las reglas de una capa desde otro repo git, fijadas a una etiqueta.

## Lo que no aplica

`/odd-ws:abrir`, `/odd-ws:cerrar` en su modo normal, `/odd-ws:revisar` y `/odd-ws:eval-reviewers` no aplican
en este perfil: son de los tickets, los writers, los revisores y los recibos del perfil `completo`, que esta
instancia no tiene. Si se invocan, lo dicen y no corren. **La revisión es la de tu herramienta**, por ejemplo
el RDD de gentle-ai: `/odd-ws:doctor` avisa si está apagado, porque la instancia quedaría sin revisión.

## Pasar a completo

Quita `"profile": "controles"` de `workspace.config.json` y corre `/odd-ws:bootstrap`, que completa lo que
falta sin pisar nada. Antes, borra este archivo si no lo editaste: el bootstrap no lo reemplaza, y el doctor
avisa mientras siga aquí con el perfil `completo`.
