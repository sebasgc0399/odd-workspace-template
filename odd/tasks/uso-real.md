# R66: lo que dice el uso real

Objetivo: encontrar y arreglar lo que estorba a quien usa odd-ws de verdad, con las sesiones reales del autor, simulaciones en proyectos de tamaño real y auditorías con criterios distintos.
Rama: `feat/v058`. Entrega: por unidad de trabajo, y una versión cuando haya algo que valga la pena. Pruebas: `tools/suites.py`.

## Specs

- **S1. Las sesiones reales.** Tres proyectos del autor usaron odd-ws en noviembre y diciembre (perfiles `completo` y `controles`, versiones 0.7 a 0.36). De ahí sale una lista de fricciones, cada una con su prueba y comprobada contra el código vigente. Los datos son privados: aquí solo entra lo genérico.
- **S2. Actualizar una instancia real.** Copias de esas tres instancias pasan a la versión vigente con los pasos que publica `Doc/actualizar.md`, y se anota qué falla, qué confunde y qué se pierde.
- **S3. Los guards contra comandos reales.** Los comandos y las escrituras de esas sesiones pasan por los guards vigentes: cuántos frenan, cuántos con razón y cuáles deberían frenar y no lo hacen.
- **S4. Una persona nueva en un repo ajeno.** Sesiones reales en repos públicos de tamaño mediano y en lenguajes que no se han probado.
- **S5. Los docs dicen la verdad.** Cada comando y cada afirmación comprobable de los docs de usuario se corre o se compara con el código.
- **S6. Arreglar y volver a probar.** Lo que un hallazgo confirma se arregla con una prueba que falla antes, y la simulación que lo encontró se repite. Ante la duda, quitar antes que agregar.

## Tasks

- [ ] T1 (S1): las sesiones del proyecto en `completo` (delegada, solo lectura).
- [ ] T2 (S1): las sesiones del proyecto en `controles` y las del más viejo (delegada, solo lectura).
- [ ] T3 (S2): actualizar copias de las tres instancias (delegada, solo lectura).
- [ ] T4 (S3): los guards contra el historial (delegada, solo lectura).
- [ ] T5 (S4): el primer día en repos públicos (delegada, solo lectura).
- [ ] T6 (S5): los docs de usuario (delegada, solo lectura).
- [ ] T7 (S6): elegir con un juez qué se arregla, en qué orden y qué no.
- [ ] T8 (S6): los arreglos. Se abre al cerrar T7.

## Log

- **L1 (2026-12-24, el autor, textual):** «De momento como estoy vacaciones no se, pero podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo, el proyecto lo idea es que no nos quedemos sin hacer nada hagamos o trabajemos como si no tuviéramos límite de trabajo y no ahorremos tokens pero si de manera efectiva».
- **L2:** esto levanta la pausa que había recomendado un juez en la `0.57.0`. Lo que su consejo cuidaba sigue en pie como criterio: no agregar funciones porque sí. Entra lo que una sesión real, una simulación o una auditoría demuestre.
- **L3 (el autor):** «Si ahi tengo instancias reales». Hasta ahora, los estudios usaron repos de juguete, salvo las ideas I136 a I157, que salieron de los dos primeros días de uno de esos proyectos.
- **L4:** corrige a `2d2a101`: el README decía «Uso diario del autor» y pasó a «Sesiones de prueba reales», que se quedaba corto. Dice «El autor en sus proyectos».
