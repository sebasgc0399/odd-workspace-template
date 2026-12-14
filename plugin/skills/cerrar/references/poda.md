# La poda de `revision/`: el material de medición que nadie va a medir

Detalle de los pasos 4 y 9 del `SKILL.md` de `/odd-ws:cerrar`. `<S>` es la carpeta `scripts` del plugin, como en el `SKILL.md`, y los pasos que se citan son los del `SKILL.md`.

Cada ronda de `/odd-ws:revisar` deja en `<ticket>/revision/<fecha>-<modo>[-<n>]/` el material con el que se mide a los revisores: los diffs de `entrada/` y el prompt, las lecturas y los comandos de cada revisor. Solo lo lee la medición (`/odd-ws:eval-reviewers` y `auditar_lecturas.py`), y los casos que se miden ya viven aparte, en `<fecha>-sombra/`. Sin la poda, el commit de cierre se lo lleva entero: en un ticket real fueron 146 archivos de `revision/`.

## La fricción de cada regla (paso 4)

Si el ticket tiene `revision/`, antes del ensayo de la poda corre el conteo de la fricción, que tampoco escribe nada. `<ticket>` es la carpeta de un ticket de la instancia, y una ruta relativa se resuelve desde la carpeta actual, no desde `--raiz`, que solo elige la instancia. Desde otra carpeta, pasa la ruta absoluta del ticket:

```bash
python3 "<S>/reglas.py" --friccion "<ticket>"
```

- **Lo que cuenta:** por cada regla de la matriz o de un paquete instalado, los hallazgos que la citan en los reportes de `corridas/` y los rechequeos que causó, uno por cada ronda con un hallazgo suyo que otra ronda nombra como su `previo` en el `recibo.json`. Dentro de una ronda, un hallazgo es su regla en su `ruta:línea` y cuenta una vez por revisor: el mismo en las tres corridas de diseño de un `completo` suma uno, y otro en otra línea, o el que ve otro revisor, suma aparte. Una regla con 2 rechequeos o más sale `(señalada)`: su texto puede ser ambiguo o a su molde le falta un ejemplo. La regla de un paquete lleva `(paquete <nombre>)` tras su ID. Un ID que no está en la matriz ni en la de un paquete va aparte, como «fuera de la matriz», y `sin ID` también; una carpeta `-sombra` no cuenta. Con el contador de disparos en la máquina (`.claude/medicion/disparos.jsonl`), suma los disparos de cada regla.
- **Las recaídas:** un hallazgo que cita una regla que no está en `descarte` (de la matriz o de un paquete) es una recaída: la regla ya existía y el problema volvió. Si hay alguna, sale la línea `recaídas: N hallazgo(s) citan M regla(s) que no están en descarte: <ID> N, …`. En la propuesta, por cada regla de esa línea, propón evaluar un destino más fuerte: una regla `pasiva`, de `criterios` o de `skill` puede dar paso a un `chequeo` (se retira con `reemplazada por <ID>` y nace la fila nueva, ver «Retirar una regla» en `references/matriz.md`), y un `chequeo` que solo avisa, calibrarse para bloquear (ver «Un chequeo que tiene que bloquear»). Es un ítem más de la propuesta: sin el sí del usuario a ese ítem, la matriz no cambia.
- **El costo por revisor:** los tokens de `corridas/costo.json` en la primera revisión y en los rechequeos. Un revisor sale `(señalado)` si sus rechequeos cuestan más que su primera revisión.
- **La salida** va tal cual a la propuesta, en el ítem de la poda. Sale con 0, también sin revisiones (lo dice en una línea); con 1 si alguna ronda no se pudo leer: las demás se cuentan, también las que la rechequean, y lo que falló, que va a stderr, se muestra con la salida; con 2 por un error de uso o de entorno, como una carpeta que no es un ticket de la instancia: muestra el mensaje y sigue el cierre sin la fricción, diciéndolo.

## El ensayo (paso 4)

Si el ticket tiene `revision/`, corre el ensayo, que no escribe nada:

```bash
python3 "<S>/podar_revision.py" "<ticket>"
```

- **Lo que se va**, solo de las carpetas con la forma de una ronda: los `.diff` de `entrada/`, también los de sus subcarpetas, como el diff de la unidad que lleva un rechequeo en `entrada/unidad/`, y en `corridas/` cada `*.prompt.txt`, `*.lecturas.json` y `*.comandos.json`.
- **Lo que queda:** `consolidado.md`, los reportes (`corridas/*.md`), `recibo.json`, `corridas/costo.json`, que lee el anuncio del costo de `/odd-ws:revisar`, `entrada/triaje.json`, que lee `recibo.py`, y cualquier otro archivo.
- **Una carpeta `-sombra`**, o una que no tiene la forma de una ronda, queda entera.
- **Lo que imprime:** una línea por carpeta de `revision/`, con cuántos archivos se van, cuántos de esos están sin commitear (también uno stageado y después borrado del disco, porque lo stageado no está en el historial) y cuántos quedan, y el total. Sale con 0 y con 2 por un error de uso o de entorno, como una carpeta fuera de un repo git: muestra el mensaje y sigue el cierre sin la poda, diciéndolo. Sin `revision/`, este paso no va.
- **El material de medición sale siempre «sin commitear»,** y su borrado, «sin historial»: es lo esperado. Al sellar, `/odd-ws:revisar` commitea solo lo que esta poda conserva (lo lista `podar_revision.py --quedan`), así que el material de medición nunca entra al historial y la poda no tiene nada que sacarle con `git rm`. El pre-commit de la instancia lo hace cumplir: frena ese material si llega stageado y deja pasar las bajas, así que los `git rm` de esta poda entran al commit de cierre. Lo commiteado solo aparece en una ronda que se commiteó entera con una versión anterior del plugin, antes de que el pre-commit lo frenara.

La salida va tal cual a la propuesta, en su ítem de la poda, con lo que significa: lo commiteado sale con `git rm`, que lo deja en el historial y suma su borrado al commit de cierre, y **lo sin commitear se borra del disco, sin historial**: no se recupera. Si el usuario quiere conservar algo, que lo diga: sin su sí a la poda, el cierre sigue sin ella.

## La poda (paso 9)

Con el sí, antes del `git add` del commit de cierre:

```bash
python3 "<S>/podar_revision.py" "<ticket>" --aplicar
```

- **Vuelve a calcular la lista**, así que borra lo que mostró el ensayo si nada cambió entre medio, y después quita las carpetas que quedaron vacías. Termina con una línea `podados …` que va al resumen del final.
- **Las rutas van a `git rm` literales,** sin comodines, y en tandas.
- **Nunca borra fuera de `<ticket>/revision`:** no baja por enlaces ni por junctions, y si una ruta del plan cae fuera, sale con 1 sin borrar nada.
- **Sale con 0** si podó o no había nada, **con 1** si falló un borrado y **con 2** por un error de uso o de entorno. Con 1, muestra el mensaje: lo podado antes del error ya no está. Si falló `git rm`, todavía no borró nada sin trackear, pero un archivo trackeado con cambios sin commitear de una tanda anterior sí pudo salir: el mensaje dice cuántos se podaron. Arregla la causa, por ejemplo un `index.lock` que dejó otro git, y vuelve a correrlo: solo poda lo que falta.
- **Los borrados de `git rm` quedan stageados** y entran al commit de cierre porque su ruta, `':/<ticket>/revision'`, va en él. Lo que queda de `revision/` entra al commit como hasta ahora.
