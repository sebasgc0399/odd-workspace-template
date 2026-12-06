# Por qué odd-ws funciona así

Este documento cuenta en corto por qué odd-ws funciona así, con sus principios, sus decisiones de fondo y cómo se calibra una regla. Cómo funciona cada pieza, con sus archivos y sus casos, está en la especificación, [Doc/diseno.md](diseno.md).

## Los principios

1. **Mecanismo > Memoria.** Lo que aprendes en un proyecto se vuelve algo que corre y se puede verificar, como un chequeo, una skill o un revisor. No queda como una nota que el modelo tiene que recordar.
2. **Motor sin reglas.** El plugin trae los mecanismos, no las reglas del proyecto del que nació. Cada regla salió de un incidente, y una regla que viaja sin su incidente es culto al cargo. En tu proyecto, cada regla se gana con su origen y su evidencia.
3. **Nada del dominio de un empleador entra al repo.** No depende del cuidado de nadie. Lo frena un chequeo determinista, el [barrido de confidencialidad](diseno.md#8-barrido-de-confidencialidad).
4. **Un negativo no es evidencia** hasta probar que el instrumento sabe decir que sí. Un chequeo que nunca encontró nada puede estar ciego. Por eso toda regla que bloquea tiene un control positivo, y de ahí sale la [calibración](#cómo-se-calibra-una-regla).
5. **El contrato no se rompe nunca; el molde es configurable.** Lo que tu instancia consume del plugin (la config, el contrato de los módulos de capa y la API de `odd_ws`) está versionado, y romperlo sube la versión mayor. Lo que cambia de un proyecto a otro es el molde, de dónde salen los ejemplos que el agente imita.

## Las decisiones de fondo

- **Plugin más instancia (D1).** El motor es un plugin. Lo de tu proyecto (el `CLAUDE.md`, la config, los agentes y las reglas) vive en la instancia, una carpeta aparte con su propio git. El plugin no puede llevar esos archivos, porque no carga `CLAUDE.md`.
- **Lo que cambia entre proyectos es el molde (D2).** Un proyecto estricto, uno legacy y uno nuevo se distinguen solo en de dónde sale el molde. Hoy esa perilla (`mold_source`) es una intención, porque se revisa igual con sus dos valores. Lo que bloquea no lo decide el molde sino la calibración.
- **Revisión propia desde el primer día (D3).** Los revisores de la instancia leen el repo, así que pueden abrir el hermano vigente y contar los consumidores de un dato. El revisor nativo de gentle-ai corre sin herramientas ni `CLAUDE.md`, y no puede. Por eso, en el perfil completo, el doctor te propone apagar el nativo solo en el clon de la instancia, y nunca lo cambia solo.
- **Mejora continua sin autocertificarse (D6).** El sistema no se reescribe a partir de sus propios resultados. Las entradas vienen de afuera, como una corrección tuya o de un líder, o un incidente. Al cerrar un ticket, cada aprendizaje va a la instancia si es del dominio, o al plugin si es del motor. Y un bloqueo disputado vuelve a ser aviso hasta que se arregle su chequeo.

El detalle de cada una está en las secciones [3](diseno.md#3-forma-plugin--instancia-d1) y [5](diseno.md#5-gobernanza-rdd-y-mejora-continua) de la especificación.

## Cómo se calibra una regla

Es el principio 4 aplicado a cada regla. Una regla que pide bloquear empieza avisando, y bloquea recién cuando pasa dos pruebas contra tu código.

- **El sembrado es el control positivo.** La regla declara el defecto que tiene que atrapar. Puede ser un texto, pero ese texto lo escribe el mismo modelo que escribe la regla, así que la regla puede atraparlo por construcción. Por eso lo mejor es la ubicación del incidente real en git (`<repo>:<ruta>@<hash>:<ini>-<fin>`), que `/odd-ws:graduar` saca del diff de la corrección. Si la regla no atrapa su sembrado, solo avisa.
- **El corpus es el control negativo.** La calibración pasa la regla sobre una carpeta de tu código real, y la regla tiene que dar 0 aciertos en bloqueo. Si salta ahí, solo avisa. El corpus es lo que git versiona: deja fuera lo que ignora un `.gitignore` del repo, como `obj/` o `.venv/`, y los enlaces, así que el mismo commit calibra igual en dos máquinas con distintos archivos generados. Un proyecto sin código todavía calibra con una carpeta vacía. Los aciertos en código viejo que no se puede tocar se aceptan como legado, por grupo y con tu sí: quedan en la línea base, `.claude/registro/linea-base.json`, y no cuentan. La regla bloquea solo lo nuevo, y una copia de más de un acierto aceptado también es nueva.

Con las dos pruebas, un bloqueo dice algo. El sembrado prueba que la regla sabe decir que sí, y el corpus, que no lo dice de más.

```text
python3 "<plugin_root>/scripts/reglas.py" --calibrar <capa> <carpeta> --guardar
```

`/odd-ws:cerrar` y `/odd-ws:graduar` la corren por ti después de escribir la regla. El resultado queda en `.claude/registro/calibracion.json`, con la huella del módulo de reglas de la capa, y se commitea con la instancia.

Una regla calibrada vuelve a avisar en tres casos.

- **Su chequeo cambió.** La huella ya no es la calibrada, y la regla avisa hasta que la recalibres. La huella es la del módulo entero, así que editar una regla descalibra todas las de su capa.
- **Hay una disputa abierta.** Si un bloqueo fue un falso positivo, la disputa es un archivo en `.claude/registro/disputas/` que escribes tú, o el agente con tu sí. Ningún script abre una disputa solo. Mientras exista, la regla avisa, y se borra en el commit que arregla su chequeo.
- **Su legado dejó de valer.** Si la regla pasó gracias a su línea base y `linea-base.json` se borra, se rompe (un conflicto de merge, por ejemplo) o queda de otra calibración (un plugin anterior que recalibra con otro resultado), sus aciertos viejos vuelven a contar y la regla avisa hasta que la recalibres. Si el archivo se rompió, recalibrar no lo toca: arréglalo o bórralo; si se perdió o lo borraste, vuelve a confirmar el legado.

Las condiciones exactas, las formas del sembrado y el motivo de cada aviso están en [Cuándo bloquea una regla](capas-y-reglas.md#cuándo-bloquea-una-regla).
