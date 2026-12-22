# Los chequeos en el CI de tu repo

Esta guía es para quien quiere que las reglas de sus capas corran también en el CI de un repo de código, donde no está el agente. Hoy odd-ws no trae un modo para eso: la guía arma uno con lo que el plugin ya tiene, y dice dónde se queda corto. Lo que viene está al final.

## Lo que hay hoy

- **El triaje ya corre los chequeos.** `triaje.py`, el mismo de `/odd-ws:revisar`, corre las reglas de cada capa sobre el diff contra una base y busca marcadores de conflicto. Mira solo lo que el cambio agrega: lo que ya estaba en la base no cuenta. Con `--json`, el campo `chequeos.corregir_antes_de_lanzar` dice si encontró algo.
- **Pero no es un gate.** Sale con 0 aunque encuentre algo, porque es un triaje para quien orquesta la revisión; sale con 2 solo por un error de uso o de entorno. El script de abajo lee su JSON y sale con 1.
- **Y necesita una instancia, que es tuya.** Tu instancia vive en tu máquina, con sus rutas. En el CI se arma una descartable con `bootstrap.py`, y las reglas le llegan como un [paquete de reglas](capas-y-reglas.md#paquetes-de-reglas), fijado a su etiqueta.

## Antes de empezar

- **Las reglas de la capa, publicadas como un paquete,** con su etiqueta: ver [Publicar un paquete](capas-y-reglas.md#publicar-un-paquete). Si ya lo importaste en tu instancia, el commit de la etiqueta es el `commit` de su entrada en `.claude/reglas/paquetes.json`.
- **En el CI:** git, Python 3.10 o más, red hacia GitHub y hacia el repo del paquete, y el historial hasta la base. En GitHub Actions, `fetch-depth: 0`: con el clon de un solo commit, la base no existe y el triaje sale con 2.

## El script

Guárdalo en tu repo, por ejemplo como `ci/odd-ws.sh`. Es shell POSIX y corre desde cualquier carpeta del repo. Cambia la capa del ejemplo (`py`, con `.py`) por la del lenguaje de tu paquete, en el spec y en `--capa`: el nombre de la capa lo eliges tú, y su `rule_prefix` no puede ser el prefijo del paquete.

```sh
#!/bin/sh
set -eu
: "${BASE:?falta BASE: el commit contra el que se compara el cambio}"
: "${PAQUETE:?falta PAQUETE: la URL del repo del paquete}"
: "${ETIQUETA:?falta ETIQUETA: la etiqueta del paquete}"
: "${COMMIT:?falta COMMIT: el commit de esa etiqueta}"
PY=${PYTHON:-python3}
REPO=$(git rev-parse --show-toplevel)
TMP=$(mktemp -d)
ODD=$TMP/odd-ws
INST=$TMP/instancia

git -c advice.detachedHead=false clone --quiet --depth 1 --branch odd-ws--v0.51.0 \
  https://github.com/sebasgc0399/odd-workspace-template "$ODD"

"$PY" - "$REPO" "$TMP/spec.json" <<'EOF'
import json, sys
repo, salida = sys.argv[1:]
spec = {
    "spec_version": 1,
    "proyecto": {"nombre": "ci"},
    "config": {
        "schema_version": 1,
        "profile": "controles",
        "repos": {"app": {}},
        "layers": {"py": {"extensions": [".py"], "repos": ["app"], "rule_prefix": "PY"}},
    },
    "local": {"repos": {"app": {"path": repo}}},
}
with open(salida, "w", encoding="utf-8") as f:
    json.dump(spec, f)
EOF
HOME="$TMP/home" USERPROFILE="$TMP/home" "$PY" "$ODD/plugin/scripts/bootstrap.py" --spec "$TMP/spec.json" --raiz "$INST" > /dev/null

"$PY" "$ODD/plugin/scripts/paquetes.py" importar "$PAQUETE" --etiqueta "$ETIQUETA" --capa py --raiz "$INST" > /dev/null
grep -q "\"commit\": \"$COMMIT\"" "$INST/.claude/reglas/paquetes.json" || {
  echo "la etiqueta $ETIQUETA ya no apunta a $COMMIT: revisa el paquete antes de correrlo" >&2
  exit 1
}

"$PY" "$ODD/plugin/scripts/triaje.py" --repo "$REPO#$BASE" --raiz "$INST" --json > "$TMP/triaje.json"
"$PY" - "$TMP/triaje.json" <<'EOF'
import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
with open(sys.argv[1], encoding="utf-8") as f:
    chequeos = json.load(f)["chequeos"]
for h in chequeos["hallazgos"]:
    print("%s:%s: %s [%s] %s" % (h["ruta"], h["linea"], h["id"], h["modo"], h["mensaje"]))
for m in chequeos["marcadores"]:
    print("%s:%s: marcador de conflicto" % (m["ruta"], m["linea"]))
for s in chequeos["sin_chequear"]:
    print("%s: no se pudo chequear: %s" % (s["ruta"] or s["repo"], s["motivo"]))
sys.exit(1 if chequeos["corregir_antes_de_lanzar"] else 0)
EOF
```

Lo que hace, en orden:

1. **Trae el plugin** en una versión fija, a una carpeta temporal fuera del repo. Git puede avisar que la etiqueta no es un commit (`is not a commit!`): es una etiqueta anotada, y el clon queda en su commit.
2. **Arma la instancia** con el perfil `controles` y una sola capa, con la ruta del repo. El JSON lo escribe Python para que una ruta de Windows quede bien escrita. El bootstrap registra el repo en `~/.odd-ws/instancias.json`, así que corre con `HOME` y `USERPROFILE` en la carpeta temporal: no toca el registro del runner, ni el tuyo si corres el script en tu máquina.
3. **Importa el paquete** y comprueba que su etiqueta siga en el commit que esperas. El código del paquete corre con los permisos del CI, también con sus secretos: si alguien mueve la etiqueta, el script para antes de correrlo.
4. **Corre el triaje** contra `BASE` y deja el JSON fuera del repo.
5. **Decide:** muestra cada hallazgo, cada marcador de conflicto y lo que no se pudo chequear, y sale con 1 si hay alguno. Si algo falla antes, sale con lo que devolvió ese paso, nunca con 0.

Una salida con un hallazgo se ve así:

```text
calc.py:2: PYB-01 [aviso] quita el breakpoint() antes de integrar
```

## En GitHub Actions

```yaml
name: odd-ws
on: pull_request
jobs:
  chequeos:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: sh ci/odd-ws.sh
        env:
          BASE: ${{ github.event.pull_request.base.sha }}
          PAQUETE: https://github.com/<dueño>/<paquete>
          ETIQUETA: <etiqueta>
          COMMIT: <commit de la etiqueta>
```

Corre el paso antes de compilar: el triaje también chequea los archivos sin trackear que ningún `.gitignore` ignora, y un archivo generado de una capa contaría como nuevo.

**En un runner de Windows,** el paso va con `shell: bash` (Git Bash). Si `python3` no existe en el runner, cosa común en Windows, pon `PYTHON: python` en su `env`.

## Lo que no hace

- **Sin calibración, todo hallazgo es aviso.** La calibración que deja bloquear una regla vive en la instancia (`.claude/registro/calibracion.json`), y la instancia del CI es nueva en cada corrida, sin calibrar: cada hallazgo llega con `[aviso]`. Por eso el script frena con cualquier hallazgo, aviso o bloqueo: también con una regla de estilo que en tu instancia solo avisa.
- **Tampoco hay línea base ni disputas.** Un legado confirmado o una disputa abierta en tu instancia no llegan al CI. Lo que ya estaba en la base sigue sin contar, porque el triaje mira solo lo que el cambio agrega.
- **Las reglas vienen solo de un paquete.** Las de tu `verificar_<capa>.py` no llegan: la instancia del CI trae ese módulo vacío. Clonar en el CI la instancia de un equipo no es un camino de esta guía: su config pide la ruta de cada repo que declara, y el CI tiene uno solo.
- **Lo que no es de ninguna capa no se chequea,** y tampoco los docs (`.md`, `.txt` y `.rst`).
- **Cada corrida baja el plugin y el paquete** de la red: sin red, el paso falla.
- **El resto del triaje no cuenta.** El modo que propone y sus señales son para `/odd-ws:revisar`: el script lee solo `chequeos`.

## Lo que viene

Dos ideas del roadmap: un modo `ci` que corra los chequeos sin una instancia, con un paquete fijado a su commit, y salga con 1 cuando hay algo que corregir (I222); y una GitHub Action que lo corra en cada pull request (I223). Hasta entonces, el script de arriba es la forma.
