# ¿Pueden los hooks dejar de arrancar Git Bash en Windows?

Estudio de la R64, 2026-12-24, sobre `83274ed`. De solo lectura, con mediciones cortas en una máquina cargada: valen las proporciones y no los números sueltos.

**No, se deja como está.** El ahorro es de 60 a 70 ms por hook, unos 15 segundos en una sesión de 200 llamadas, y no los 23 que se habían calculado. Y sin la shell vuelve una falla que ya se vivió: los hooks bloqueando todo.

## Por qué hace falta la shell

`plugin/scripts/odd-python` busca un Python que sirva y se salta el alias de la tienda de Windows, sin arrancarlo. Eso pasa dentro de Git Bash. La forma sin shell de Claude Code (`args`) no deja elegir el intérprete antes de lanzar, ni poner un comando por sistema ([hooks](https://code.claude.com/docs/en/hooks#exec-form-and-shell-form)).

Si `python3` es el alias, el hook no arranca, y con `onFailure: "block"` eso bloquea cada edición y cada comando. El agente no puede repararlo, porque Bash también queda bloqueado. Así pasó antes de la `0.45.0` ([paridad-de-hosts](../tasks/paridad-de-hosts.md), L2).

## Lo que se miró

| Diseño | Ahorro por hook | Por qué no |
|---|---|---|
| `python3` directo, con `args` | 60 a 70 ms | si gana el alias, bloquea todo |
| Un `.exe` propio | 50 a 60 ms | un binario sin firmar en un proyecto de solo Python, y compilarlo en el CI |
| La ruta de Python fija por máquina | 60 a 70 ms | hay que configurarla y reiniciar; si Python cambia de carpeta, bloquea todo |
| Menos procesos | 0 | ya hay uno solo por evento |

Pi no usa la shell, porque su extensión elige el Python dentro del CLI. Codex sí la usa, y con cualquiera de estos diseños seguiría igual.

## Un error de medición que conviene recordar

Claude Code lanza `Git\usr\bin\bash.exe`. Medir con `Git\bin\bash.exe`, que es un envoltorio, infla el costo entre 30 y 50 ms por hook.

## Cuándo volver a mirarlo

Si Claude Code agrega un comando por sistema operativo, o documenta que se salta los alias de la tienda.
