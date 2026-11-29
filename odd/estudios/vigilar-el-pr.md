# Vigilar el PR después de subir la rama (I100)

Estudio del 2026-11-28, para la R24. La idea, del roadmap: «Después de subir la rama, odd-ws vigila el PR: el CI, los conflictos y los comentarios de revisión, hasta que se mergee o se cierre, sin mergear nunca.» Su fila pide estudiar primero «qué expone `/ship` y si una skill lo puede usar, o si conviene un script propio con `gh`».

## La pregunta

Después de la entrega, ¿cómo se entera el usuario de que el CI falló, de que hay un conflicto o de que un revisor comentó, sin salir de la sesión y sin que odd-ws haga algo que no se le pidió?

## Lo que hay hoy

- **Lo que odd-ws sabe después de un push son las refs locales.** `odd_ws/entregas.py` avisa al iniciar la sesión de lo que quedó sin subir (`sin_empujar`, `nunca_empujada`), y `auditar_ramas.py` hace un `fetch` y un `cherry` antes de publicar. Nada mira un PR.
- **`gh` no corre nunca en la máquina del usuario.** Solo aparece en el CI de este repo (`gh release create`, en `SECURITY.md`) y como texto en `tools/entrega.py`. El inventario de red (`tools/inventario_de_red.tests.py`) exige que cualquier script nuevo que lo lance esté en `SECURITY.md`.
- **`/ship`, de Claude Code,** según su descripción:
  - commitea, empuja y abre el PR si no hay uno, lo revisa en la sesión y corrige lo que encuentra;
  - después vigila el CI, los conflictos y los comentarios hasta 7 días, sin mergear nunca;
  - solo arranca si el usuario lo escribe: el modelo no puede llamarlo por su cuenta. Una skill de odd-ws no puede usarlo; a lo sumo puede recomendarle al usuario que lo escriba.

## Lo que hace difícil vigilar

1. **Vigilar por días depende de un loop del host.** Claude Code tiene `/loop` y Monitor; Codex y Pi no tienen un equivalente que odd-ws pueda usar. Lo que funcione solo en un host no cumple la regla de los tres.
2. **El remoto puede no ser GitHub.** Un equipo con Azure DevOps o GitLab no tiene `gh`, y `gh` puede faltar o estar sin sesión.
3. **Los comentarios de un PR son entrada no confiable.** Cualquiera que comente puede escribir instrucciones para el agente. Mostrarlos al agente sin marca es abrir una puerta.
4. **`gh pr merge`, `gh pr comment` y `gh pr close` son escrituras que la Capa 2 no ve,** porque solo lee git. En un repo del equipo, un agente que vigila podría escribir en el PR sin preguntar. Se relaciona con I37 (R25), que pregunta por `gh` y `curl` en un subagente.
5. **El costo:** vigilar días es una sesión abierta y llamadas periódicas. Si no hay nada que hacer, ese costo no compra nada.

## Las opciones

| Opción | Qué es | A favor | En contra |
|---|---|---|---|
| A. Un paso a pedido, de solo lectura | En «La entrega después del cierre» (`cerrar/references/entrega.md`): `gh pr view <rama> --json state,mergeable,reviewDecision,statusCheckRollup` y `gh pr checks`, cuando el usuario lo pide | Sin loop, sin escrituras, en cualquier host con `gh`; cuesta una llamada | No vigila: el usuario tiene que pedirlo |
| B. Un script `vigilar_pr.py` con `gh` | Lee el estado y lo resume, para que una skill lo llame | Salida determinista y probada | Entra al inventario de red; sigue sin loop en Codex y Pi; solo GitHub |
| C. Recomendar `/ship` | En Claude Code con GitHub, la skill le dice al usuario que escriba `/ship` | La vigilancia de 7 días ya existe, sin código nuestro | Solo un host; `/ship` también commitea, empuja y revisa con su propia pasada, que se pisa con `revisar` |
| D. Nada | Lo que hay hoy | Cero riesgo | El usuario se entera del CI fallido por otro lado |

## La recomendación

Una v0 con la opción A, más una guarda:

- el paso a pedido, de solo lectura, en `entrega.md`: el estado del PR, sus checks y si hay conflicto, sin el texto de los comentarios. Cuenta cuántos hay sin resolver y dice dónde leerlos;
- con un remoto que no es GitHub, o sin `gh`, dice que no está disponible y no intenta otra cosa;
- la guarda: en un repo del equipo, un `gh` que escribe (`merge`, `comment`, `close`, `review`) pregunta, como ya pregunta un `git push`. Va junto con I37.

La vigilancia por días (la opción C, o un loop propio) espera a que haya un loop en los tres hosts, o a que el autor acepte una función solo de Claude Code.

## Lo que decide el autor

1. ¿Alcanza una v0 a pedido, o quieres vigilancia por días aunque sea solo en Claude Code?
2. ¿Solo GitHub en la v0?
3. ¿Los comentarios del PR se cuentan y se nombra dónde están, o se muestran al agente, marcados como entrada no confiable?
4. ¿La guarda de las escrituras de `gh` va en la R25, junto con I37, o aparte?
