# Changelog

Las notas de cada entrega de `odd-ws`. Cada versión es una sección `## <versión>`, y su contenido es el cuerpo del release que publica `.github/workflows/release.yml` cuando llega la etiqueta `odd-ws--v<versión>`. El pre-push no deja entregar una versión sin su sección.

## 0.77.0

**El repo ahora se llama `odd-ws`, igual que el plugin, y el README se entiende llegando de cero.** Tus reglas y tus chequeos funcionan igual.

### ¿Ya lo tenías instalado?

- **En Claude Code no cambias nada.** Actualizas con los comandos de siempre, los del nombre viejo:

  ```text
  claude plugin marketplace update odd-workspace-template
  claude plugin update odd-ws@odd-workspace-template
  ```

  No instales el nuevo encima: con los dos nombres corre uno solo, que puede ser el que ya no actualizas. Y no quites el marketplace viejo: eso apaga `odd-ws` en todas tus carpetas a la vez, y no te avisa.
- **En Codex CLI y en gentle-shell (Pi) sí hay que reinstalarlo.** Son pocos comandos, y están en [Actualizar](https://github.com/sebasgc0399/odd-ws/blob/main/Doc/actualizar.md#si-lo-instalaste-antes-de-la-0770). Hasta entonces te quedas en la versión que tienes.
- **Si quedaste con los dos nombres,** ahí mismo está cómo dejar uno solo.
- **La dirección vieja del repo sigue llevando a la nueva.** La página se mudó a <https://sebasgc0399.github.io/odd-ws/>.

**¿Lo instalaste ahora, con una guía o un video de antes, y falló el segundo comando?** Termina con `claude plugin install odd-ws@odd-ws --scope project`.

### El README y los documentos

- **El README es mucho más corto,** con un solo ejemplo de principio a fin y dos ilustraciones. También está en inglés, junto con la guía de uso y la página. Los comandos y los mensajes de `odd-ws` siguen en español.
- **Corrige lo que no era del todo cierto.** Decía que sin `odd-ws` el agente repite el error, y no siempre pasa: a veces lo recuerda solo, o copia bien del archivo de al lado. Decía que un chequeo empieza avisando, y con `/odd-ws:graduar` bloquea desde que lo guardas, si pasa sus dos pruebas. Y daba a entender que la regla vive en tu repo: vive en una carpeta aparte.
- **Los pasos de Codex CLI y de gentle-shell están en la [guía de uso](https://github.com/sebasgc0399/odd-ws/blob/main/Doc/uso.md#usarlo-desde-codex),** no en el README.

### También se arregla

- **En Windows, el comando de respaldo de `/odd-ws:doctor` ya corre.** Es el que se usa cuando `python3` es el atajo a la Microsoft Store, y salía con un error de Python en vez del diagnóstico.

## 0.76.0

**Si odd-ws falla, te enteras, y casi nunca te frena.** Antes, si Python no arrancaba, el agente no podía editar ni correr nada en Claude Code, y lo más fácil era apagar odd-ws. Y varias fallas quitaban una revisión sin que nadie lo supiera. No tienes que hacer nada después de actualizar. En Codex CLI y gentle-shell (Pi), si Python no arranca pasa lo mismo que antes.

### Si Python no arranca, en Claude Code

- **Puedes seguir trabajando,** y cada mensaje tuyo trae el aviso: «odd-ws no te está protegiendo». Si Python sí corre y lo roto es odd-ws, lo dice.
- **Lo que no tiene vuelta te pregunta antes:** borrar carpetas, `git reset --hard`, `git clean -f` y cualquier `git push`. También si tu sesión no pide permisos; si nadie puede contestar, no corre.
- **Cuando Python vuelve, no se olvida lo que pasó.** Tu primer mensaje trae los commits y los archivos que nadie revisó. Desde ahí, cada `git push` busca antes claves y archivos de secretos en esos commits, y te pregunta si halla algo o si no puede buscar (Codex CLI lo bloquea).
- **Los writers siguen frenados** mientras Python no arranque: son los agentes que escriben en el perfil `completo`.

No ve un token suelto (`ghp_…`), igual que al commitear, ni un push que corras tú en tu terminal o detrás de un alias. Está en [Si Python no arranca](https://github.com/sebasgc0399/odd-workspace-template/blob/main/Doc/hooks.md#si-python-no-arranca).

### Las demás fallas

- **En Claude Code te llegan a ti,** al cerrar el turno o en tu siguiente mensaje. Antes se las decíamos al agente al abrir la sesión, y a veces no te las contaba. En Codex CLI y en Pi sigue así, con más fallas anotadas.
- **Dice fallas que antes callaba:** un paquete de reglas que no corre, una regla que dejó de frenar porque su registro no se puede leer, un archivo que git no pudo comparar o un comando que pasó sin analizarse. Las que siguen calladas son once, y cada una tiene su porqué en [el diseño](https://github.com/sebasgc0399/odd-workspace-template/blob/main/Doc/diseno.md#la-falla-de-un-hook-odd_wsfallas-i2).
- **En un repo de solo lectura, una falla del guard pregunta solo si el comando nombra git.** Antes preguntaba por cualquiera.

### Además

- **El doctor prueba que el guard frena de verdad:** le pasa un push forzado de prueba, como texto, al mismo hook que usa Claude Code. Nunca se ejecuta. Si no lo frena, sale en FALTA.
- **Con una revisión abierta, un commit desde una carpeta que el mismo comando crea ya pregunta** (`mkdir docs && cd docs && git commit -am x`). Antes pasaba callado aunque lo que entraba no fuera lo revisado.

## 0.75.0

**odd-ws se hace más pequeño.** Salen dos piezas que en las instancias reales casi nadie usó. Si actualizas, no pierdes nada de lo que ya guardaste, y todo lo demás funciona igual.

- **Sale `/odd-ws:eval-reviewers`.** Medía a un revisor contra la revisión real de un líder; en las instancias reales nadie la usó, y su montaje era a mano. `/odd-ws:cerrar` ya no se detiene por un caso sin puntuar. Si un ticket tiene una carpeta `<fecha>-sombra/`, se queda entera, como hasta ahora.
- **Sale el valor `"todo"` de `porque_al_editar`,** que después de cada edición mostraba por qué existían las líneas reemplazadas. No venía prendido. Si lo habías puesto, corre como `"indice"`, sin error: puedes quitar la clave. **La pregunta antes de tocar una desviación conocida sigue igual.**
- **Codex CLI, gentle-shell (Pi) y los agentes que escriben quedan como experimentales.** Siguen funcionando y reciben arreglos, pero no funciones nuevas. Lo que probamos a fondo es Claude Code.
- **En Windows, una ruta larga (`\\?\C:\equipo\app`) ya se lee como la misma ruta de siempre.** Escrita así, un secreto podía entrar al repo sin la pregunta, un comando podía escribir en un archivo de una capa sin que nada lo frenara, y una edición no recibía las reglas de su capa. No sabemos de nadie a quien le haya pasado. También frenaba de más: borrar por ahí un `node_modules` ignorado se bloqueaba.

## 0.74.1

**Cierra dos huecos del guard de comandos. Conviene actualizar.** No sabemos de nadie a quien le haya pasado: las dos formas son raras, y ninguna salió en los 23.293 comandos reales que revisamos.

- **Algunos borrados de PowerShell pasaban sin aviso** si la ruta era una variable pegada a su parámetro, como en `Remove-Item -Path:$dir -Rec -Fo` o `rd -Path:$dir -Recurse -Force`. Con un espacio en vez de los dos puntos, sí se frenaban. Venía de la `0.58.0`.
- **Un archivo de secretos podía entrar a tu repo sin que odd-ws te preguntara** si git no lograba leer el repo antes del commit. Pasaba cuando el mismo comando creaba la carpeta donde iba a correr git: `mkdir -p docs && cd docs && git add -A ..`. Ahora se revisa igual.

Si git no puede leer el repo por otra razón, como un índice dañado, odd-ws ahora te pregunta antes del commit en vez de callar.

## 0.74.0

**En Linux y macOS, el guard ya no pierde de vista tus repos si viven en una carpeta de una sola letra.** Con los repos en `/u/ana/app` o en `/c/…`, los tomaba por una unidad de Windows. Un push en un repo de solo lectura no preguntaba, y una escritura por la terminal en un archivo de una capa no se frenaba. Nada avisaba. Con `/home`, `/Users` y `/mnt/c` no pasaba.

Es una de las fallas que encontramos buscando lo que solo se rompe fuera de Windows. Si tu equipo usa Linux o macOS, conviene actualizar.

### Si usas Linux o macOS

- **El doctor te dice si git no va a correr el pre-commit** porque le falta el permiso de ejecución. Pasaba si alguien lo commiteaba a mano desde Windows: el doctor daba OK, y en tu clon ningún commit se revisaba. Corre `/odd-ws:doctor` una vez.
- **Un archivo con un nombre que no es UTF-8** (un `informe_año.sql` de un zip de Windows, en Linux) ya no deja el turno entero sin revisar.
- **`sed -i '' 's/viejo.sql/nuevo.sql/' README.md`,** el `sed` de macOS, ya no se frena sin motivo. Con `-i .bak`, tampoco.
- **Si tu `~/.odd-ws/instancias.json` es un enlace** a tus dotfiles, registrar un repo ya no lo reemplaza por un archivo.

### En todos los sistemas

- **`--raiz "~/reglas"` va a tu casa.** Entre comillas, el bootstrap creaba una carpeta llamada `~` donde estabas. Si te quedó una, no la borres con `rm -rf ~`, que borra tu casa: usa `rm -rf "./~"`.
- **`rm -rf dist/` se frena si `dist` es un enlace a otra carpeta,** porque con la barra al final se borraría lo que hay en esa. Sin la barra pasa: solo se va el enlace (lo medimos en Git Bash y en PowerShell 5.1).
- **En Windows, una ruta de red de un servidor donde no trabajas** (`\\servidor\c\x.ts`), en una edición o en un comando, ya no se busca antes de que des permiso. Buscarla podía mandarle tu credencial de Windows.
- **Si `disabled_hooks` apaga `guard_comandos`,** el agente te lo dice una vez al abrir una sesión, por si no fue decisión tuya.

### Detalle técnico

- **Cómo lo probamos:** las pruebas nuevas corren en Windows, Linux y macOS en el CI. La búsqueda se hizo leyendo el código, y después con un Linux y un macOS de verdad. Puede quedar algo: si ves una falla ahí, cuéntanos.

## 0.73.0

**Un `print` en tu regla ya no apaga el chequeo.** Si dejabas uno mientras la depurabas, el hook del cierre del turno contestaba algo que ningún CLI puede leer: no te decía qué reglas se habían incumplido, y nada avisaba. Lo medimos en la respuesta del hook para los tres CLI, no con los tres corriendo. Si alguna de tus reglas imprime o lanza un programa, actualiza.

### Lo que cambia para ti

- **Lo que imprime una regla se descarta cuando corre en un hook.** Para verlo mientras la depuras, corre `python3 "<plugin_root>/scripts/reglas.py" --test <capa>`.
- **Si se corta una escritura, tu archivo queda como estaba.** Con el disco lleno, el doctor podía dejar `workspace.config.json` a la mitad, y eso apaga todas las reglas.
- **En gentle-shell,** odd-ws ya no tumba la sesión si la ruta de su carpeta pasa de 260 letras en Windows. Y si esa carpeta ya no existe, te lo dice, en vez de pedirte que instales Python.
- **Un mensaje de commit ya no confunde a la revisión de secretos.** Con `repo=/x; cd "$repo" && git add -A && git commit -m 'arreglo for repo nuevo'` no veía la carpeta.

### Con el perfil `completo`

- **`recibo.py --check`, la compuerta del commit y el triaje ven dos cosas más:** un submódulo que cambió de commit, aunque no lo hayas agregado o tu configuración de git lo esconda, y un archivo cuyo borrado se revisó y que volvió a aparecer.
- **Un recibo que no se puede leer,** por un conflicto de git o porque quedó cortado, ya no deja callada la compuerta: si es del ticket en el que trabajas, o de ese repo, pregunta y te dice cómo recuperarlo. Si no, queda anotado en `hooks-fallas`.
- **Se puede revisar un repo dentro de una carpeta con `#`,** como `D:/Repos/C#/app`.
- **`rescatar.py`** te dice si reemplazó un reporte distinto, y un archivo roto de un agente ya no se lleva los reportes de los demás.

### Detalle técnico

- **Los hooks** corren las reglas con la salida estándar tapada, también para los programas que ellas lanzan.
- **`git diff`** va con `--ignore-submodules` explícito en `recibo.py` y `triaje.py`.
- **Los transcripts** se parten solo por su fin de línea: un U+2028 dentro de un texto partía el registro, y la compuerta del writer no veía ese archivo.

## 0.72.0

**Lo normal que no se veía.** Le dimos a odd-ws más de dos millones de entradas raras. Lo que lo dejaba callado no era lo raro, sino algo normal escrito de otra forma: una ruta en una variable, o una carpeta puesta sin llaves en la configuración.

### Lo que cambia para ti

- **Un error de forma en la configuración ya no apaga tus reglas en silencio.** Si en `workspace.local.json` ponías `"app": "D:/ruta"` en vez de `"app": {"path": "D:/ruta"}`, no corría ninguna, y `/odd-ws:doctor` se caía. Ahora el doctor y el inicio de la sesión dicen qué está mal y cómo se escribe.
- **La revisión de secretos ve la carpeta que llega por una variable:** `R=/mi/repo; cd "$R" && git add -A`. En nuestras sesiones, uno de cada cinco `git add` y `git commit` del agente corría en una carpeta que odd-ws no leía. Ahora lee más de la mitad de esos; el resto usa una ruta calculada, como `$(pwd)`. Lo mismo vale para lo que un writer no puede escribir.
- **Ve también** un `git add` que recibe sus archivos de `xargs` o de `find`, una clave privada en una sola línea con sus encabezados, y un token detrás de un `\n` en un `.jsonl`.
- **Frena más formas de perder trabajo:** las opciones de git o de `Remove-Item` guardadas en una variable de PowerShell, un script que el agente escribe con `Set-Content` y corre ahí mismo, y un `reset --hard` dentro de `git submodule foreach` o de `git rebase --exec`.
- **Frena menos de más.** Un `'{0} ramas' -f 2` de PowerShell ya no parece un push forzado. De 82.619 comandos reales de nuestras sesiones, ninguno de los que pasaban empezó a frenarse en la sesión principal. Casi todos son de Bash, así que si usas PowerShell y algo te frena sin razón, [cuéntanos](https://github.com/sebasgc0399/odd-workspace-template/issues).

### Con el perfil `completo`

- **Las reglas de una capa llegan aunque su archivo esté en otra codificación,** como el que guarda `Set-Content` en Windows. Antes no llegaban.
- **Al cambiar los finales de línea de un archivo,** se marca la línea nueva y no la de al lado.
- **Si no se puede revisar si un reporte trae claves,** no se guarda, y te lo dice. Antes se guardaba sin tapar, callado.

### Detalle técnico

- **La configuración:** todo tipo cruzado da `ConfigRota`, con el campo y la forma.
- **Las variables:** el lector guarda lo que el comando asigna y lo usa para las rutas. Lo calculado (`$(…)`, un `for`, lo que devuelve otro cmdlet) sigue sin leerse; está en [Doc/diseno.md](Doc/diseno.md).
- **Si el guard falla al ver qué entra a un repo,** pregunta. Si es que no le alcanza el tiempo, pasa y queda en `hooks-fallas`.
- **`tools/suites.py`** dice por qué una suite salió en rojo.

## 0.71.0

**Actualiza: cierra cuatro fallas de seguridad.** La que le toca a cualquiera: odd-ws no veía algunas claves privadas. Las otras tres piden una carpeta o un repo de otra persona, preparado para eso. Las encontramos auditando odd-ws nosotros mismos; no sabemos de nadie a quien le haya pasado.

### ¿Te toca?

- **Las claves privadas: sí, desde la `0.43.0`.** Si una clave cifrada tenía sangría y una línea vacía adentro, como queda en un YAML, el guard no te preguntaba antes del `git add` ni del `git commit` del agente, y no avisaba. Este comando, corrido en cada repo, la busca también en lo que ya borraste:

  ```bash
  git log --all --oneline --name-only -G"BEGIN [A-Z0-9 ]*PRIVATE KEY"
  ```

  Si aparece una que ya subiste, cámbiala: borrar el archivo no la saca de la historia.
- **Una carpeta de reglas ajena: solo si clonaste una, no la aceptaste y corriste el bootstrap para completarla.** Le encendía los hooks de git que traía, y sus reglas corrían en tus repos, aunque el mensaje decía que no. Al actualizar, las reglas se apagan, pero los hooks no: mira qué hay en su `.githooks/` y, si no confías, corre ahí `git config --unset core.hooksPath .githooks`.
- **Un repo ajeno con otro repo de git escondido adentro:** su configuración puede nombrar un programa, y corría cuando odd-ws le preguntaba algo a git en esa carpeta. Con cualquier versión anterior.
- **Un `.code-workspace` ajeno, en Windows:** si nombraba una carpeta de otra máquina, el bootstrap la miraba para proponerte los repos, y con eso Windows le manda tus credenciales de red.

### Lo que cambia para ti

- **Esa clave ya se ve,** con cualquier sangría, y también dentro de un diff.
- **Una carpeta de reglas que clonaste no corre nada sin tu sí,** tampoco cuando odd-ws la encuentra desde tu repo de código. El bootstrap no completa una que no aceptaste: te lo dice y no escribe nada.
- **Si montas odd-ws en una carpeta que ya trae código suyo** donde van las reglas o los hooks de git, la propuesta te lo dice antes de tu sí, porque ese código va a correr.
- **Si tus propias reglas se apagan al actualizar,** es que completaste esa carpeta sin haberla aceptado. Al abrir la sesión, el aviso le pide al agente que te lo cuente, y se acepta una sola vez con `/odd-ws:doctor`.
- **Si odd-ws no puede leer un archivo que va a entrar,** el guard te pregunta por ese y revisa los demás. Antes, una falla los dejaba a todos sin revisar.
- **Un archivo armado para demorar ya no cuelga el chequeo de claves.** Si tiene miles de encabezados de clave, te pregunta como si hubiera una.

### Detalle técnico

- **La clave:** el error venía de la `0.3.1`. El pre-commit de tu carpeta de reglas sí la frenaba, con un error interno. `tapar.py` avisaba que no pudo taparla, y un reporte de una revisión del perfil `completo` la guardaba sin tapar.
- **La carpeta ajena:** `buscar_instancia` pide `~/.odd-ws/aceptadas.json` también para la que halla por `~/.odd-ws/instancias.json`, y antes de leer su config. `bootstrap.py --spec` sale con 2 si no está aceptada.
- **El repo escondido:** odd-ws corre su git con `safe.bareRepository=explicit`, que git tiene desde la 2.38. Con uno anterior, el hueco sigue: actualiza git.
- **Si `aceptadas.json` está roto y lo borras,** se arma de nuevo con todo lo que haya en `instancias.json`. El mensaje ahora lo dice, para que quites antes la que no sea tuya.
- **El límite,** en `SECURITY.md`: aceptar una carpeta vale para lo que traiga después. Si tus reglas viven dentro de tu repo de código, pasar a la rama de un desconocido corre las de esa rama y puede apagar tus guards.

## 0.70.0

**Donde nada corría y nadie avisaba.** Dos casos en los que odd-ws no revisaba nada y todo parecía en orden. Y al cerrar un ticket, el agente recibe el pedido de decirte qué estás aprobando.

### Lo que cambia para ti

- **Un repo encendido por un compañero:** si en tu máquina odd-ws no está instalado ahí, `/odd-ws:doctor` te lo dice, con el comando. Antes decía que estaba en orden, y en ese repo no corría nada.
- **Un repo que moviste a otra carpeta** se quedaba sin reglas en silencio. Si conserva su nombre, el aviso al abrir la sesión le pide al agente que te lo cuente, con el comando que lo arregla. En Claude Code no siempre sale, porque odd-ws se instala por carpeta: después de mover un repo, regístralo.

### Con el perfil `completo`

- **Al cerrar un ticket, le pedimos al agente que te diga si cada chequeo bloquea o solo avisa.** En 10 de 19 reglas de prueba, con la `0.68.0` y la `0.69.0`, no lo decía. Con el texto nuevo lo dijo en 16 de 16.
- **Lo que te recomienda va ya ensayado.** Le pedimos que, con tu sí, no guarde una versión que no viste.
- **Una pregunta menos:** pedía confirmar una convención para reglas que ya estaban probadas.

### Detalle técnico

- **`graduar.py` acepta `--incidente` y `--origen` juntos.** La receta de `cerrar` pedía los dos.
- **Cuatro pruebas que faltaban.**
- **Límites:** los cierres se midieron en Claude Code, con un modelo, un mismo caso y una persona simulada que siempre dice que sí. No se detecta un repo movido que además cambió de nombre, ni uno que estaba en un disco externo o de red, o en `/mnt` con WSL.

## 0.69.0

**Que te expliquen bien lo que apruebas, y que la guía te conteste.** Repetimos más de 100 veces los primeros días de alguien nuevo, enteros o por partes, con sesiones reales de Claude Code y una persona simulada. Las reglas funcionan: el error corregido no volvió ni una vez. Lo que las rodea casi no había mejorado en quince versiones, y encontramos fallas que ninguna prueba veía.

### Lo que cambia para ti

- **Elegir no es dar el sí.** Si contestas «la que recomiendas» y eso cambia la regla, odd-ws le pide al agente que te la cuente otra vez antes de guardarla. En 6 de 30 casos se guardaba una distinta de la que habías visto.
- **La propuesta de una regla, corta:** el error, qué frena y dónde, y cuánto código viejo aceptas, sin la expresión. Si tus reglas viven dentro del repo, dice que el commit entra ahí.
- **Pregunta si odd-ws te sirve.** El agente contesta con lo medido: las reglas guardadas, cuántas ediciones se miraron y qué frenó el guard.
- **Quitar odd-ws pide un solo sí** y te da el comando para borrar lo que queda. El de antes nombraba mal un archivo y olvidaba otro. Si tienes otra carpeta de reglas, no la toca.
- **Si moviste la carpeta de tus reglas,** el aviso dice cómo arreglarlo, y el comando te da el paso que falta para que también corra ahí.
- **Un repo encendido por un compañero** puede no tener odd-ws instalado en tu máquina. Al montar tus reglas, ahora se instala también ahí. Antes se daba por hecho, y en ese repo no corría nada.
- **La guía dice lo que callaba:** si gasta tokens, si reemplaza a tu linter, si pierdes las reglas al actualizar y si tus compañeros tienen que instalarlo.

### Detalle técnico

- **Cuánto mejoró la guía:** de 50 dudas contestaba bien 31, y ahora 40. En diez dudas que no habíamos mirado casi no cambió: de 2 a 3. Tapa los huecos que vimos, no los demás.
- **Tu agente no veía las líneas largas:** el buscador de Claude Code esconde las de más de 500 bytes. Las de la guía ya están partidas, y una prueba lo cuida.
- **Después de actualizar,** el doctor te manda a leer solo si vienes de antes de la `0.57.0`.
- **Límites:** lo medimos con Claude Code y un modelo. En Codex, en Pi y en `/odd-ws:cerrar` no.

## 0.68.0

**Que te enteres cuando algo no te protege.** Si una regla no puede correr, odd-ws se lo dice al agente al abrir la sesión, y él tiene que contártelo. Lo medimos en 85 sesiones reales de Claude Code. Con el texto de antes, el aviso faltó en el mensaje final 7 de 25 veces.

### Lo que cambia para ti

- **odd-ws le pide al agente que te lo diga en el mensaje final,** y no solo al empezar, donde se pierde entre el trabajo. Con ese pedido llegó 29 de 29 veces. Lo probamos con la configuración rota, una instancia sin aceptar, la carpeta de un repo que falta y un hook que falló. El registro de tus repos lleva la misma frase, sin medir.
- **Si en tu máquina falta la carpeta de un repo,** también pide contártelo: una vez, y otra si cambia el motivo o, si sigues editando código, más o menos a la semana. Antes el agente se lo callaba.
- **Si la configuración se rompe en medio de un turno,** odd-ws lo dice al cerrarlo, una vez por sesión, aunque el cambio haya entrado por la terminal. Antes, si entraba por ahí, te enterabas en la sesión siguiente. Si el agente la arregla en ese momento, sus cambios del turno se revisan igual.

### Detalle técnico

- **14 pruebas nuevas.** Pusimos 540 errores al azar en el código de odd-ws, uno por vez. De cada 100 que cambian algo, las pruebas atrapaban 93, 6 eran detalles y 1 te habría llegado. Esos huecos quedaron cubiertos; el código estaba bien.
- **Salió código que nadie usaba.** No cambia nada que puedas ver.
- **Límites:** el 7 de 25 dice que pasa, no cada cuánto: dejábamos de probar un aviso apenas faltaba. En Codex y en Pi no lo medimos con un modelo. Pi manda ese texto en cada turno, así que ahí se le pide además que no repita lo que ya te dijo. Una instancia que decides no aceptar se sigue avisando en cada sesión. Y el aviso de un hook que falló sale solo al retomar esa misma sesión; si abres otra, lo dice el doctor.

## 0.67.0

**Otros lenguajes, y lo que queda a medias.** Probamos 58 correcciones típicas en 20 lenguajes, sobre 39 proyectos públicos. Una regla atrapa igual en todos. Lo que fallaba eran textos y listas que solo conocían unos pocos lenguajes, y a veces decían algo falso.

### Lo que cambia para ti

- **En Vue y Svelte, lo que corriges en un `.ts` vale también en un `.vue`.** Esto es para instancias nuevas. En una que ya tienes, la vista previa de cada regla te dice ahora en qué archivos corre.
- **Al crear una regla, ves de verdad dónde salta.** Mostraba los primeros cinco lugares, y podían esconder que gran parte era de `vendor/`, generado o de pruebas. Ahora los reparte por toda la lista.
- **Al empezar, te dice lo que no va a vigilar,** también el YAML y los `Dockerfile`. A un proyecto de Kubernetes le decía que no tenía código.
- **Si corriges un archivo que ninguna capa cubre,** te dice cómo cubrirlo, en vez de pedirte un dato que no existe.
- **Tu agente puede borrar `vendor`, `Pods`, `.terraform` y otras carpetas que se regeneran,** solo si git las ignora y `vendor` no trae un repo adentro.
- **Si el linter de tu lenguaje ya trae esa regla,** el agente tiene que proponerte encenderla ahí, porque el linter lee la sintaxis y una regla solo lee texto.
- **Tres cortes a la mitad ya no te dejan atascado:** ni un disco lleno en la primera corrida con Python 3.10 o 3.11, ni cerrar la terminal en el primer commit, ni un `index.lock` viejo, que ahora se nombra con su fecha.
- **En un worktree,** el commit de tus reglas ya no pide un arreglo antes en cada uno. Si ese commit apaga una regla, ahí no lo puede ver, y te lo dice. Hace falta aceptar la plantilla nueva del pre-commit, que te ofrece el doctor.

### Con el perfil `completo`

- **PostgreSQL y MySQL.** Una vista o un procedimiento que cambia, y que usan dos archivos o más, pide la revisión completa. Antes decía que no tenía consumidores.
- **Las migraciones de Rails y de Alembic** cuentan como migraciones, y `requirements.txt` y `CMakeLists.txt` ya no cuentan como documentos.

### Detalle técnico

- **La plantilla del pre-commit cambió:** el doctor te la ofrece en `plantillas`.
- **La firma de un procedimiento** se compara solo en T-SQL, y ahora la revisión lo dice. Un volcado entero de `mysqldump` no cuenta, porque escribe las vistas dentro de comentarios.
- **Si `linea-base.json` no se puede leer,** el aviso nombra ese archivo, y no te manda a corregir código que ya habías aceptado.
- **Límite:** en Rust, las pruebas viven en el mismo archivo que el código, así que ahí un chequeo como «no uses `unwrap()`» marca de más. Sirve mejor clippy.

## 0.66.0

**Mensajes que se entienden a la primera.** Le dimos los 20 mensajes que más importan a lectores nuevos: un modelo chico, sin saber nada de odd-ws, no personas. En los diez peores, 12 de 30 habrían hecho lo correcto; con los textos nuevos, 28 de 30. Cambia lo que dice odd-ws, no lo que frena.

### Lo que cambia para ti

- **Cada freno te dice qué pasó y quién hace qué.** Si lo resuelve el agente, lo dice, y no te quedas pensando que te toca a ti. Si te toca a ti, trae el comando listo, con tu rama o tu carpeta.
- **Si una regla deja de frenar, el motivo está en palabras comunes:** «cambió su código y falta probarla otra vez». Es el mismo texto al editar, en el commit y en el doctor, y el paso casi siempre es uno: `/odd-ws:doctor`.
- **El doctor muestra solo lo que te pide algo** y cuenta el resto en una línea. Con `--todo` lo ves entero.
- **El doctor vuelve a probar tus reglas con tu sí.** Antes te daba un comando largo para copiar.
- **El commit de tus reglas dice una línea si todo pasa.** Antes imprimía cada prueba verde, y los avisos quedaban debajo.
- **Antes de apagar una regla para todo tu equipo, el agente tiene que preguntarte.** Si le decías «no la corrijas ahora, sigue», la apagaba y seguía: lo hizo en 3 de 3 sesiones de prueba. Con el texto nuevo, en ninguna de 3. Es una instrucción, no un freno.
- **Crear una regla habla menos:** la vista previa ya no lista archivos internos, y al guardarla no se repite.
- **Al actualizar, te dice qué copias tuyas quedaron viejas.** Antes decía que habían cambiado las reglas, y no era cierto: las reglas son tuyas.

### Detalle técnico

- **Qué frena no cambió.** El guard dio las mismas decisiones que la `0.65.0` en 11.788 comprobaciones.
- **Si un script tuyo lee lo que imprime odd-ws,** revísalo: cambiaron los comienzos de casi todos los mensajes, y `doctor.py` sin argumentos ya no lista los ítems en orden. Los códigos de salida y los registros (`disparos.jsonl`, `bloqueos.jsonl`) son los mismos.
- **`doctor.py --arreglar linea-base`** es nuevo: prueba otra vez las reglas apagadas y deja el registro listo para commitear.
- **Probado con 60 sesiones reales** de Claude Code, contra la `0.65.0`. En Codex y en Pi se comprobó que los mensajes llegan enteros, no cómo responde un modelo real.

## 0.65.0

**Un repo que ya trae sus herramientas.** Montamos odd-ws en proyectos con husky, lefthook, pre-commit, formateadores, Git LFS y archivos en UTF-16. En varios, algo dejaba de proteger sin decirlo.

### Lo que cambia para ti

- **Tus reglas ven los archivos en UTF-16.** SQL Server guarda así muchos scripts, y odd-ws los daba por limpios sin mirarlos. Pasaba también con Git LFS. Si tienes archivos así, **una regla vieja puede encontrar errores que antes no veía**: al crear otra regla te muestra cuáles son, y te da el comando para aceptarlos.
- **Funciona junto con husky, lefthook y pre-commit.** El doctor te da la línea exacta que los une, y no frena a un compañero sin odd-ws. Los pasos, en [Doc/hooks.md](Doc/hooks.md#si-ya-usas-husky-lefthook-o-pre-commit).
- **Con odd-ws dentro de tu repo, te pregunta antes de meter un secreto.** Ahí se saltaba ese chequeo. También tus propios guards.
- **Si tu configuración se rompe a mitad de la sesión, te enteras.** Una coma de más apagaba todas las reglas hasta la próxima sesión, sin una palabra.
- **Si te falta `node_modules` en el `.gitignore`, ya no espera de más.** Con 9.000 archivos sueltos, cada turno tardaba casi un minuto. Ahora para a los pocos segundos y te dice qué carpeta es.
- **Si un formateador cambia una regla al guardarla, te lo dice,** con lo que hay que sacar de su configuración. Antes afirmaba que bloqueaba, y solo avisaba.

### Detalle técnico

- **La lista de errores tiene tope:** muestra 20, con al menos uno de cada regla y el total de cada una.
- **La comparación de un archivo grande** la hace git: un script de 10.000 `INSERT` con `GO` pasa de 37 a 0,2 segundos.
- **Con Git LFS** nada sale a la red: si el contenido no está en tu disco, dice que no se pudo revisar.
- **`workspace.local.json`** ya no puede quedar vacío si se llena el disco al actualizar.
- **Límite:** lo que se escribe por la terminal dentro de un submódulo no lo ve el fin del turno.

## 0.64.0

**Un equipo donde no todos tienen la misma versión.** Sale de una simulación con dos personas sobre las mismas reglas, cada una con un odd-ws distinto. Lo que una gradúa le sirve a la otra, pero se podían perder reglas y deshacer el trabajo del otro sin que nadie lo dijera.

### Lo que cambia para ti

- **Si un commit apaga una regla, te lo dice.** Había seis formas de que una regla dejara de frenar, y se avisaba de una. No detiene el commit, porque puede ser a propósito.
- **Si un commit pierde una regla, lo detiene.** Casi siempre es un choque de git resuelto quedándose con un solo lado. Te dice cuál se perdió y cómo recuperarla. Una regla que ya no va se retira con `graduar.py --retira`, no se borra.
- **Volver a calibrar no borra lo que el equipo ya había aceptado.** Si usas otra carpeta y se perdería algo que sigue en el código, no guarda nada y te dice con cuál se calibra. Y si a tu clon le falta un commit, la regla conserva su calibración.
- **El doctor ya no deshace lo de una versión más nueva.** Dos personas con versiones distintas se cambiaban los mismos archivos una y otra vez. Ahora le pide actualizar a quien se quedó atrás.
- **El agente ya no lee que una regla corre cuando no corre.** Al abrir el primer archivo de una capa, se le dice cuáles no están funcionando.

**Si usas Codex, reinstala `odd-ws` una vez,** con [estos tres comandos](Doc/actualizar.md#en-codex). Codex lo venía actualizando solo cada vez que lo abrías, sin avisarte, y después de cada versión los hooks no corrían hasta que los aprobabas otra vez. Instalado con su etiqueta, se queda en la versión que elegiste. Si se te pasa, el doctor te lo recuerda.

**Si trabajas en equipo, actualicen todos el mismo día:** lo que commitea alguien con una versión anterior no pasa por estos chequeos. El porqué, en [Doc/equipo.md](Doc/equipo.md#todos-en-la-misma-versión).

### Detalle técnico

- **El pre-commit de la instancia** compara el commit con `HEAD` y, en un merge, también con `MERGE_HEAD`. Un commit que no toca las reglas tarda lo mismo que antes; uno que las toca, entre 0,2 y 0,6 segundos más.
- **Una regla está perdida** si ninguna fila conserva su resumen, su motivo ni su evidencia. Un motivo que se repite en varias reglas no cuenta. Cambiarla de ID, cambiar el prefijo de la capa, corregirla o redactarla mejor no frena.
- **Quitar una capa entera** pide dos commits: primero sus reglas a `descarte`, después la config.
- **`paquetes.py actualizar`** avisa si la versión nueva de un paquete trae una frase de inyección de prompt. Antes solo lo hacía `importar`.
- **`calibracion.json` y `linea-base.json` no cambian de forma,** así que una versión anterior los sigue leyendo.

## 0.63.0

**Lo que estorba después de meses de uso.** Es la segunda mitad de la simulación de la `0.62.0`: nada de esto apagaba reglas, pero hacía perder tiempo.

### Lo que cambia para ti

- **Al crear una regla, te enteras si otra ya habla de lo mismo.** El ensayo dice si una regla de la capa ya atrapa ese error, o si salta con lo que pide la nueva. Dos reglas que se contradicen dejaban al agente frenado hiciera lo que hiciera. Te da el comando para retirar la vieja.
- **Corregir el mensaje de una regla ya no deja el viejo por ahí.** El agente leía un texto al empezar y el chequeo le exigía otro.
- **Una regla que solo se recuerda se retira con un comando:** `graduar.py --retira <ID>`. Antes eran cinco pasos a mano. Si ocupa más de una línea, te dice cómo hacerlo tú.
- **Un arreglo en una prueba ya no pide la revisión completa.** En el perfil `completo`, tres líneas en un archivo de prueba lanzaban cuatro revisores. En Python, JavaScript y TypeScript, ahora alcanza con la rápida si ningún otro archivo lo nombra, y se comprueba con `git grep`. Borrar una prueba, o quitarle más de lo que se le agrega, sigue pidiendo la completa. El resto de tu código sigue igual.

### Detalle técnico

- **El aviso al crear una regla** corre las de la capa sobre el error y sobre el texto del mensaje. No frena, y no mira las reglas de un paquete.
- **`--corrige`** cambia el resumen de la matriz solo si era igual al mensaje viejo. Si lo escribiste a mano, lo deja y te lo dice.
- **`triaje.py`** reconoce como prueba `test_*.py`, `*_test.py`, `*.test.*` y `*.spec.*` de JavaScript y TypeScript. En Go, C#, Java o Kotlin no cambia nada: ahí se usa una clase sin nombrar su archivo, y buscarlo no prueba nada.
- **Riesgo:** un archivo de prueba que otro usa sin nombrarlo, por ejemplo por su carpeta, puede pasar por la revisión rápida.

## 0.62.0

**Ninguna regla se apaga sin decirlo.** Simulamos seis meses de uso de una instancia, y encontramos siete formas en que una regla dejaba de correr mientras todo decía OK.

### Lo que cambia para ti

- **Si te falta la carpeta de un repo, los demás siguen protegidos.** Bastaba un `git pull` donde un compañero sumó un repo a la config para apagar las reglas de todos, y en una sesión abierta nadie avisaba.
- **Con la config de la instancia rota, el guard de comandos sigue** cuando trabajas desde un repo de código. Unas marcas de merge en `workspace.config.json` dejaban pasar un `git push --force`.
- **Si el archivo de una regla no carga, te enteras.** Pasa con un merge a medias, un paquete de Python que falta o un error de sintaxis. El agente te lo dice una vez, y si lo rompió él, lo arregla antes de terminar.
- **Un turno que cambia cientos de archivos se revisa entero.** Con 250, el cierre pasa de 50 segundos sin terminar a unos 2. Si aun así no alcanza, te dice cuántos faltaron.
- **Renombrar ya no apaga reglas.** El doctor te dice qué capa o qué regla se quedó sin archivos cuando renombras una carpeta. Y graduar otra regla después de un renombre ya no vuelve aviso a las que bloqueaban.
- **El commit de la instancia frena si deja una regla sin correr,** por ejemplo cuando un merge pierde una línea. Solo mira lo que trae ese commit: lo que ya estaba mal te lo dice el doctor.
- **El doctor nombra las disputas abiertas,** con su fecha. Una disputa olvidada apaga esa regla para todo el equipo.

### Después de actualizar

Corre `/odd-ws:doctor` en tu instancia. Puede mostrar avisos nuevos de cosas que ya estaban así y nadie decía. Ninguno te frena.

### Detalle técnico

- **`config_loader.lo_que_hay`** da los repos presentes y, aparte, los que faltan. `cargar` sigue estricta para el doctor, el bootstrap y `graduar`. Sin ningún repo presente, la config cuenta como rota. Si el que falta tiene `agent_readonly`, el guard pregunta solo en una carpeta que la config no reconoce.
- **`verificar_archivo`** deja en `errores` el módulo que no carga. Sale el parámetro `aislar_la_capa`.
- **`revisar_turno`** saca las líneas de un `git diff` por repo.
- **`matriz.py --destinos`** busca un chequeo en las `REGLAS` que carga el módulo, no en su texto. Si falta el archivo de un chequeo, de una regla pasiva o de un guard, ahora es `FALLA` y no `PENDIENTE`.
- **Riesgo:** el pre-commit de la instancia puede frenar por un motivo nuevo, y `--destinos` puede salir con 1 donde antes salía con 0.

## 0.61.0

**Probado por primera vez con los programas de verdad en Mac y Linux. Y salen unas 900 líneas de código que nadie usó.**

Instalamos Claude Code, Codex y gentle-shell en las máquinas del CI y corrimos doce casos en cada uno. En Linux arrancó y frenó todo. En Mac apareció una falla seria, y ya está arreglada.

### Lo que cambia para ti

- **En Mac, si tu carpeta tiene tildes, tus reglas podían no correr.** Pasaba con una carpeta creada por una app de Mac, o si el agente escribía la ruta con otras mayúsculas. No avisaba. Los comandos peligrosos sí se frenaban.
- **Sin Python, los docs dicen lo que ves en tu sistema,** y el doctor ya no le da consejos de Windows a un Mac.
- **Primero, refuerza la línea.** Medimos la única convención en la que falló una línea del `CLAUDE.md`: `/odd-ws:graduar` sacó un recordatorio, y ninguna regla que frene. Reforzar la línea con «va en el mismo cambio, aunque no te lo pidan» cuesta menos y no falló, aunque en 4 de 24 sesiones anotó de más. Ahora el README y `graduar` lo dicen primero ([el estudio](odd/estudios/linea-contra-regla.md)).
- **Con muchos worktrees,** el inicio de cada mensaje tarda menos: con 11 carpetas, de 1,2 a 0,6 segundos.
- **El doctor deja de pedir** que recortes un ticket que ya cerraste.

### Lo que sale

Lo miramos en 378 sesiones reales de tres proyectos. Si usabas algo de esto, [cuéntanos](https://github.com/sebasgc0399/odd-workspace-template/issues):

- **`conocimiento.py --claims` y `--cruce`,** y la cobertura de afirmaciones del chequeo normal: nadie los usó, y el cruce acertaba un 8 %. El chequeo de docs, links y citas sigue igual.
- **El `rol:` del frontmatter de tus docs y la clave `knowledge.claims`** ya no hacen nada: puedes dejarlos o borrarlos.
- **La fila `rdd` de la instancia en el perfil `controles`:** decía lo mismo que la de cada repo.

### Detalle técnico

- **`rutas.real`** le pide a macOS el nombre que guarda el disco. La usan la revisión al editar, el cierre, el porqué, el recibo, la calibración y el guard de lo que entra a un repo.
- **`revisar_turno`** mira hasta ocho carpetas a la vez cuando son más de tres.
- **`ticket.py`** se niega desde un worktree de la instancia: cambiaba el ticket de la carpeta principal sin decirlo.
- **`tools/cli_de_verdad/`** y su workflow corren los CLI reales cada lunes, con un modelo falso y sin credenciales.
- **Riesgo:** en macOS cambia cómo se comparan las rutas. Las suites y los casos corrieron ahí en verde.

## 0.60.0

**Codex y gentle-shell, probados de verdad. Y si resuelves un merge, odd-ws ya no le hace cambiar al agente el código de otra persona.**

Corrimos odd-ws en dos versiones de Codex, en gentle-shell y en Pi, y comprobamos 73 afirmaciones de los docs: 9 no eran ciertas. También hicimos 51 sesiones con un merge de por medio.

**Si usas Windows con Codex, o con Python 3.10 o 3.11, actualiza pronto.** Un programa puesto en la carpeta que abres, con el nombre de uno del sistema, podía correr en lugar del tuyo. Es de la misma clase que la falla de la `0.59.0`, y tampoco sabemos de nadie a quien le haya pasado.

### Lo que cambia para ti

- **Traer `main` y seguir.** Cuando el merge chocaba, el agente cambiaba las líneas de la otra persona para cumplir tus reglas: 4 de 5 veces. Ahora lo que llega en un commit de antes no cuenta, y lo que escribe el agente sí.
- **En Codex, después de actualizar, ningún hook corre hasta que lo apruebas en `/hooks`,** y el doctor decía que todo estaba bien. Ahora lo dice.
- **El doctor te dice en qué repos no corre odd-ws.** Un repo registrado donde Claude Code no lo tiene encendido salía como que todo estaba bien.
- **Los nombres son los de tu CLI.** En Codex, las skills van con su nombre completo, como `$odd-ws:graduar`: con el corto no cargaban.
- **Los docs dicen lo que ves:** quién frena primero en gentle-shell, qué mensaje sale si falta Python, y qué no puede ver ningún hook.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). En Codex, confía los hooks otra vez.

### Detalle técnico

- **`verificar_capa` y `revisar_turno`** descartan los hallazgos de una línea que llegó en un commit anterior al turno, con `git blame` contra la base. Solo corre si hay hallazgos: de 0,09 a 0,14 s más. `/odd-ws:revisar` no usa ese filtro.
- **`codex-hooks`** es AVISO si la instancia no ha trabajado en Codex con la versión instalada (`.claude/estado/codex.version`), y **`registro-repos`**, si falta encender el plugin en un repo. **`plugin-root`** anota el de un worktree de la instancia, donde el commit quedaba frenado sin salida.
- **El guard** ve `apply_patch` y `applypatch` por la shell como una escritura, para Codex 0.144.
- **En Windows,** odd-ws busca los programas solo en el PATH, nunca en la carpeta de la sesión, también con Python 3.10 y 3.11; y los hooks de Codex llaman a `cmd.exe` por su ruta completa.
- **`tools/suites.py`** le da a cada suite una carpeta de usuario vacía, y sale en rojo si deja algo ahí.
- **Riesgo:** un error que commiteaste antes en otra rama, sin que nada lo revisara, ya no salta al traerlo.

## 0.59.0

**Actualiza pronto: abrir un repo de otra persona, preparado para eso, podía correr su código en tu máquina.**

Las reglas de odd-ws son código, y hasta hoy corrían solas si la carpeta que abrías traía una instancia. Ahora una instancia no cuenta hasta que tu máquina la acepta. Lo encontramos revisando odd-ws nosotros mismos; no sabemos de nadie a quien le haya pasado.

### ¿Te toca?

- **Codex y gentle-shell:** sí, con cualquier versión anterior. Ahí odd-ws corre en todas las carpetas que abres.
- **Claude Code:** solo si lo instalaste sin `--scope project`, para todos tus proyectos, o si en un repo donde lo tienes encendido pasaste a una rama de otra persona preparada para eso.
- **Qué hacer:** actualizar, con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Se reconocen solas las instancias que instalaste en Claude Code con `--scope project` y las que tienen un repo registrado. Si alguna no, el agente te lo dice al abrirla, y la aceptas una vez con el doctor.

### Lo que cambia para ti

- **Una instancia que clonas no corre hasta que la aceptas.** Al abrirla, el agente te lo dice, y se acepta con el doctor. Mientras tanto no corre ninguna de sus reglas, no puede apagar nada y su texto no llega al agente; el guard sigue frenando los comandos que no tienen vuelta atrás. Si entra alguien a tu equipo, es un paso más: está en [Doc/equipo.md](Doc/equipo.md).
- **En Codex, vuelve a confiar los hooks en `/hooks` cada vez que actualices.** Desde Codex 0.177, hasta que lo haces no corre ninguno, y Codex casi no lo muestra.
- **Las reglas nuevas ya no van solo al revisor.** Quien escribía el código no las veía, y el revisor encontraba siempre lo mismo. Ahora van a la skill de la capa, que leen los dos. Las que ya tienes siguen igual.
- **Dos sesiones que guardan una regla a la vez ya no se pisan:** la segunda te dice que esperes y repitas.

### Detalle técnico

- **`~/.odd-ws/aceptadas.json`** es la lista, y nada de lo que trae la carpeta cuenta. La primera vez se llena sola con las que se reconocen solas. Después entran la que crea el bootstrap y la que aceptas con `doctor.py --arreglar instancia-aceptada`.
- **`buscar_instancia`** salta la que no está aceptada y sigue subiendo; `sin_aceptar` dice cuál fue. Una instancia dentro de otra usa las reglas de la de afuera hasta que la aceptas, y el agente lo dice.
- **El doctor no corre nada de la carpeta que revisa:** los ítems de la plantilla solo aplican con el doctor de ese clon, y las sondas de Python van aisladas.
- **En Windows,** los hooks ya no toman un `git.exe` de la carpeta de la sesión.
- **`graduar.py aplicar`** toma `.claude/estado/graduar.candado`, y rechaza `reviewer-PR` como destino de una regla nueva.
- **Lo que no cubre:** lo que llega después a una instancia que ya aceptaste, con un `git pull` o al pasar a otra rama. Si está dentro de tu repo de código, mira qué cambia en `.claude/` antes de pasarte al PR de un desconocido ([SECURITY.md](SECURITY.md)).
- **Riesgo:** cambia la búsqueda de la instancia, que usan todos los hooks. Un verificador aparte volvió a probar cada camino contra el arreglo.

## 0.58.0

**Lo que salió de mirar cómo se usa de verdad: menos ruido, menos frenos de más, y tres casos en los que odd-ws decía que todo estaba bien y no era cierto.**

Hasta ahora probábamos con repos de juguete. Para esta versión miramos dos semanas de trabajo real, 23.000 comandos, tres instancias viejas y cuatro repos públicos. [Lo que encontramos](odd/estudios/uso-real.md), también lo que no nos favorece.

### Lo que decía y no era cierto

- **Montar en un repo que ignora `.claude`.** Decía «Listo», y ninguna regla se podía guardar. Ahora la propuesta nombra la línea que las ignora y recomienda la carpeta aparte.
- **Actualizar con una plantilla editada.** El doctor la daba por actualizada sin tenerla. Ahora dice cuál falta. **Si te pasó antes,** [Doc/actualizar.md](Doc/actualizar.md#después-de-actualizar-las-plantillas-de-la-instancia) dice cómo recuperarla.
- **Los docs.** De 351 afirmaciones, 16 eran falsas. La peor: siguiendo los pasos para clonar o mudar una instancia, tus repos quedaban sin el guard. **Si lo hiciste,** corre el doctor y mira `registro-repos`.

### Lo que cambia para ti

- **Menos interrupciones, y ediciones más rápidas.** odd-ws ya no propone guardar una regla por cada commit `fix(`, y el porqué de las líneas que cambia el agente ya no viene prendido. Los hooks de una edición bajan de 0,9 a 0,6 segundos. Si lo quieres, pon `"porque_al_editar": "todo"` en `workspace.config.json`.
- **Guardar una corrección sale a la primera.** En Windows, Git Bash cambiaba un texto que empieza por `/` y la regla quedaba mal guardada: ahora te dice cómo repetirlo. Lo que muestra `--corrige` se puede devolver tal cual, y `--fuera-de` acepta nombres como `*_test.go`.
- **El agente puede borrar su propia carpeta temporal,** la de `mktemp -d` o una ruta de su scratch. Era la causa de dos de cada tres frenos.
- **Actualizar es más corto.** Un solo sí para los arreglos que git deshace. Si tu cambio choca con el de la plantilla, entra todo lo demás y tu versión se queda. Y el doctor te dice qué repos y worktrees corren un odd-ws más viejo.
- **Si tienes dos instancias,** quitar odd-ws de una ya no lo quita de la otra.
- **En el perfil `completo`,** el `CLAUDE.md` baja de 192 a 139 líneas, y puedes graduar una corrección dentro de un ticket, sin esperar a cerrarlo.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md), que ahora se lee en cinco minutos. Córrelos en la instancia y en cada repo.

### Detalle técnico

- **`doctor.py --arreglar plantillas`** no anota la versión mientras a una copia editada le falte lo nuevo, y `--dejar-editadas` la anota igual. **`fusionar_plantillas.py --escribir`** escribe con conflictos solo en el `CLAUDE.md` y en la plantilla del ticket: a medias, el pre-commit y la prueba de una capa se rompen.
- **`plugin_root`** no baja a una versión más vieja al abrir una sesión en un repo sin actualizar.
- **El guard** acepta el nombre exacto de `mktemp -d`, una variable asignada al empezar con una ruta literal del scratch, `"$D"` de `mktemp -d` y una ruta relativa justo después de `cd <literal> &&`. Todo lo demás sigue frenado: sobre 23.049 comandos reales se sueltan 48.
- **El inicio de sesión ya no avisa que un ticket pesa mucho.** Después de actualizar, el agente tomaba un «sí» a otra cosa para partir el ticket. Lo sigue midiendo el doctor, en `carga-entera`.
- **El perfil `completo` también avisa** de los `AGENTS.md` que dejan de leerse, y las skills que solo sirven ahí lo dicen en su descripción.
- **Riesgo:** cambia el valor por defecto de `porque_al_editar`, y el guard de comandos afloja las cuatro formas de arriba. El guard y la fusión de plantillas pasaron por un verificador aparte; el valor por defecto lo decidió un juez con los datos del uso real.

## 0.57.0

**Si tu repo usa `AGENTS.md`, odd-ws ya no lo apaga sin avisarte. Y salen unas 600 líneas que nadie usaba.**

### Lo que cambia para ti

- **Tu `AGENTS.md` ya no se apaga en silencio.** Claude Code lo lee solo si no hay un `CLAUDE.md` en esa carpeta ni más arriba, y odd-ws crea uno donde viven tus reglas. Si es la raíz de tu repo, ahora lo importa. Si es una carpeta con tus repos adentro, o si tienes otros `AGENTS.md` en subcarpetas, el montaje te lo dice, con el ajuste de Claude Code que lee los dos.
- **Si ya montaste odd-ws, revisa dónde quedó.** Al lado de tus repos, no tienes que hacer nada. En los otros dos casos, el agente no está leyendo esos `AGENTS.md`: [Doc/actualizar.md](Doc/actualizar.md) dice qué hacer. No lo causa esta versión: pasa desde que Claude Code lee `AGENTS.md`.
- **`/odd-ws:graduar` escribe la línea en el archivo que tu repo ya tenga,** `CLAUDE.md` o `AGENTS.md`.
- **El README dice algo más en contra nuestra.** Medimos la línea en el `CLAUDE.md` con el modelo más pequeño de Claude, y también bastó: 0 fallas en 24 sesiones cortas ([el estudio](odd/estudios/linea-contra-regla.md)).
- **Si usas Pi, el doctor acierta más en `pi-plugin`.** Dejó de imitar los filtros de Pi y comprueba lo directo. Comparado con el gestor de paquetes de Pi en 4.000 configuraciones, el de antes se equivocaba al decir que odd-ws no cargaba en 356, y el nuevo, en 11. Lo que no entiende te lo avisa, con qué mirar.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El bootstrap** suma `@AGENTS.md` al final del `CLAUDE.md` que genera, en los dos perfiles, solo si la raíz ya tiene un `AGENTS.md`. Esa copia cuenta como editada: cuando cambie la plantilla, el doctor te va a pedir fusionarla.
- **Salen** el `MANIFIESTO` de los tres adaptadores, que solo leían las pruebas, la simulación de Pi y varios restos sin uso, entre ellos el aviso de `recibo.py` sobre una carpeta que ninguna versión publicada creó. Quince comandos comparten su arranque.
- **Un estudio que terminó en «se deja como está»:** quitar Git Bash de los hooks en Windows ahorraría unos 15 segundos en una sesión de 200 llamadas, y traería de vuelta una falla que bloqueaba todo ([por qué](odd/estudios/hooks-sin-shell.md)).
- **Para quien contribuye:** un commit corre las suites rápidas y la de cada archivo que tocas, en unos 3 minutos y no en 15. A cambio, empujar a `main` pide una corrida completa en verde ([CONTRIBUTING](CONTRIBUTING.md)).
- **Riesgo:** ninguno.

## 0.56.0

**Los dos guards leen tus comandos con el mismo código: frenan más de lo que hace daño, preguntan menos en lo normal, y hay 1.136 líneas menos que mantener.**

Hasta ahora cada guard traía su propio lector de comandos de Bash y PowerShell. Queda uno, con una regla: solo se afloja lo que el lector entendió completo.

### Lo que cambia para ti

- **Se frenan formas que antes pasaban:** `F=--force; git push $F`, o un script peligroso que el agente escribe y corre en el mismo comando, aunque lo arme con una variable, un `printf` o un heredoc.
- **Menos preguntas en un repo con `agent_readonly`:** cerca de un 25 % menos, medido con unos 66.000 comandos reales.
- **Un script que el agente solo escribe ya no se frena,** aunque adentro lleve un push forzado, y el guard tampoco lo ve cuando lo corre en otro comando. Antes dependía de cómo lo escribiera: `cat > a.sh <<E` se frenaba y `cat <<E > a.sh` no. Está en [lo que los hooks no frenan](Doc/hooks.md).
- **El cierre del turno se repite menos.** Si una regla se equivoca y el agente ya te lo explicó, cierra corto: qué regla sigue saltando y dónde. Antes te lo contaba todo otra vez.
- **`reglas.py --medir` se entiende.** Empieza con una frase, como «los chequeos miraron 48 ediciones y 7 incumplieron una regla», y dice qué reglas nunca saltaron desde que se calibraron, para que decidas si todavía cuidan algo.
- **El doctor no toca otro repo.** Si tu terminal tenía `GIT_DIR` apuntando a otro lado, `--arreglar` configuraba los hooks de ese otro repo y decía que todo estaba bien.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no te pide ningún paso más.

### Detalle técnico

- **Un lector (`odd_ws/lector.py`).** `guard_comandos`, `writer_guard` y el lector suman 3.583 líneas, contra 4.719. Lo que no se entiende (qué programa corre, qué texto recibe un shell) se lee otra vez sin comillas ni signos, y lo miran las mismas reglas.
- **Lo medido contra la `0.55.0`.** En 45.030 comandos reales, el guard frena 24 menos y 20 más. El de los writers frena 377 menos y 142 más. En 29.117 comandos armados para engañar al de los writers, 100 se aflojan, y se revisó que es correcto. Cada comando tarda unos 2 ms más.
- **Lo auditó otra sesión,** que rechazó dos versiones del cambio antes de aprobarlo.
- **La hoja de ruta quedó corta:** 18 KB con lo que viene, y lo cerrado en [el historial](odd/historial.md).
- **Riesgo:** cambian los guards, que cuidan cosas sin vuelta atrás. Si uno frena algo que no debe, o deja pasar algo que debía frenar, abre un issue con el comando.

## 0.55.0

**A veces basta una línea. El README dice cuándo te alcanza con tu `CLAUDE.md` y cuándo no, y `/odd-ws:graduar` te propone esa línea cuando ningún código puede comprobar la corrección.**

Sale de tres estudios que compararon una línea en el `CLAUDE.md` con una regla de odd-ws ([los resultados](odd/estudios/linea-contra-regla.md)).

### Lo que cambia para ti

- **El README te ayuda a decidir si te hace falta.** En sesiones cortas, una línea evitó el error igual de bien que odd-ws, 0 fallas de 24 en cada caso, y sin sus segundos de espera. También dice qué hacer si el agente vuelve a fallar con la línea escrita, y cuándo no conviene esperar a que falle.
- **Lo que ningún código comprueba va a tu `CLAUDE.md`.** Un tono o un criterio quedaban como una regla dentro de la instancia. Ahora `/odd-ws:graduar` te muestra la línea y, con tu sí, el agente la agrega al `CLAUDE.md` de ese repo (o a su `AGENTS.md`). No hace commit, para que la revises. Así la ve todo tu equipo, use odd-ws o no.
- **Si la línea ya estaba y el agente la incumplió,** queda como una regla que se le recuerda antes de escribir en esa parte del proyecto.
- **Lo demás sigue igual.** Lo que un código puede comprobar sigue siendo un chequeo, con un solo sí, y las reglas que ya tienes no cambian.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no te pide ningún paso más.

### Detalle técnico

- **Solo cambian textos:** la skill `graduar`, el README y las guías. `graduar.py` no cambia, y `--destino pasiva` sigue para quien la quiera, para `cerrar` y para los paquetes.
- **Probado con cuatro sesiones reales de Claude Code:** un repo sin `CLAUDE.md`, uno que ya lo tenía, una línea incumplida y una corrección que sí se comprueba. Falta probarlo en Codex y en gentle-shell.
- **Tres pruebas más,** de huecos que encontró la auditoría de la `0.54.0`: el doctor con un `claude.cmd` plantado en la carpeta, la línea vieja que sigue en el disco y retirar una regla de la que otra hereda.
- **Riesgo:** ninguno. No cambia código del plugin.

## 0.54.0

**El primer día, sin jerga: el montaje hace una pregunta en vez de tres, tu corrección bloquea con un solo sí aunque el mismo error ya esté en tu código viejo, y cada hook tarda un 30 % menos.**

Sale de una prueba con tres personas nuevas simuladas, de punta a punta y con sesiones reales ([el informe](odd/estudios/primer-dia.md)), y de medir cuánto hacen esperar los hooks ([el estudio](odd/estudios/linea-contra-regla.md)).

### Lo que cambia para ti

- **`/odd-ws:bootstrap` pregunta una vez.** Encuentra los repos que están al lado, reconoce los lenguajes y te dice en unas 150 palabras qué va a vigilar y qué cambia. Con tu sí, crea la carpeta, enciende odd-ws en cada repo y revisa que todo quede bien. En la prueba eran 3 preguntas y unas 900 palabras.
- **Tu corrección bloquea de una vez.** El agente suele equivocarse copiando código viejo, así que la regla también saltaba ahí y solo avisaba. Ahora el ensayo te muestra ese código, tu mismo sí lo acepta como está, y se frena lo nuevo. Si son 10 lugares o más, te hace elegir.
- **`/odd-ws:graduar` va en una línea.** El agente da el patrón y el mensaje, y el comando escribe la regla. Ya no te pide un permiso por cada archivo temporal, y sirve sin commitear antes tu corrección.
- **Una regla que se equivoca se corrige con un sí,** y una que ya no va se retira igual. El bloqueo le dice al agente que no la esquive y te lo cuente; en la prueba retorció el código para pasar.
- **El ensayo te avisa si va a proteger otra cosa.** Si la línea que el agente da como error ya estaba en tu código, lo dice y pide la que de verdad se corrigió.
- **Un error corregido no vuelve callado.** Lo que se acepta como viejo no pasa de lo que tu último commit todavía tiene. Antes, si el agente repetía en el mismo archivo un error ya corregido, no se frenaba hasta que alguien recalibrara.
- **Si una regla deja de bloquear, se ve.** Cambiar una a mano apaga el bloqueo de toda su capa hasta que se calibre, y nadie lo decía. Lo dicen la sesión, el pre-commit de la instancia y `/odd-ws:doctor`, con el comando que lo arregla.
- **Los hooks tardan un 30 % menos,** sin cambiar ninguna decisión: una sesión corta espera unos 3,2 segundos en vez de 4,6, medido en Windows.
- **Tus reglas escritas en un `CLAUDE.md` están bien ahí.** El montaje te ofrece un chequeo solo para las que no tienen vuelta atrás o que el agente ya incumplió.
- **Pregúntale al agente cómo quitar odd-ws.** Ahora lo sabe, también en los repos donde quedó encendido.
- **El doctor no avisa de gentle-ai, engram ni `jq` si no los usas,** y encuentra un CLI instalado con npm en Windows.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no te pide ningún paso más.

### Detalle técnico

- **Lo viejo es lo que está en `HEAD`.** `graduar.py` acepta, por archivo y por fragmento, lo que está commiteado y sigue en el disco. `verificar_capa` y `revisar_turno` topan lo aceptado con la misma cuenta, con una llamada a git como mucho y solo cuando van a perdonar algo. El ensayo termina en `--aplicar <clave>`: si la regla o el código viejo cambiaron desde entonces, no escribe nada. El formato de `linea-base.json` y de `calibracion.json` no cambia.
- **La regla por piezas.** `--busca`, `--mensaje`, `--ruta` y `--error`, y si hace falta `--salvo`, `--en` y `--fuera-de`: cubren 26 de las 35 reglas que escribieron las sesiones de prueba. Para las demás, `--regla -` lee el código de la entrada, y `--regla <archivo>` sigue. `--corrige <ID>` reemplaza una regla, recalibra su capa y cierra su disputa; `--retira <ID>` la quita y deja su fila como `descarte`.
- **El montaje lo escribe el script.** `bootstrap.py --proponer --spec <spec>` detecta, decide y escribe la propuesta, y con `--aplicar` la cumple y corre `claude plugin install … --scope local` en cada repo, con 45 s para todos. Respeta un repo donde el plugin está en `false`, y repetir el comando termina lo que faltó. La skill pasa de 2.765 palabras a unas 700. Está en [SECURITY.md](SECURITY.md).
- **Los hooks.** Una sola shell por hook en Claude Code, el script principal se importa y usa su bytecode, `revisar_turno` saca el commit del `status` que ya corre, y después de editar git responde de una vez lo que antes eran varias preguntas. `eventos` deja `dataclasses`. Un diferencial contra la `0.53.0` en 1.659 situaciones no encontró ninguna diferencia, y la auditoría sumó 19 estados de git más. El lanzador nuevo cierra además un hueco: con un `BASH_ENV` que definía un alias o una función `sh`, el hook salía con 0 sin correr el guard.
- **Las skills piden `python3`.** La frase sobre Codex y Pi en Windows hacía que el agente escribiera `python` también en Claude Code, 4 de 4 veces. Con la nueva, 0 de 4.
- **Más código.** El de producción crece unas 1.200 líneas, casi todas en `graduar.py` y `bootstrap.py`: es lo que antes escribía el modelo en cada sesión, y ahora está probado una vez.
- **Riesgo:** ítem 1, qué se guarda como código viejo, y `--corrige` y `--retira` cambian una que existe; ítem 2, los guards y la revisión pasan por el código que cambió; ítem 3, la salida de `bootstrap.py` y del doctor, y el comando de los hooks de Claude Code.

## 0.53.0

**Los docs ahora responden preguntas. Las guías de uso pasan de unas 39.000 palabras a unas 12.000, y la de los hooks empieza por «el agente me dice que algo lo frenó». Además, tus reglas dejan de frenar los archivos que git ignora.**

Es la segunda versión que simplifica, y sigue lo que salió de [la auditoría de complejidad](odd/estudios/complejidad.md).

### Lo que cambia para ti

- **Las guías van al grano.** [Usar odd-ws](Doc/uso.md) cubre el día a día con `controles`; lo de tickets, writers y revisores está en un documento propio, [Tickets](Doc/tickets.md). En [Hooks](Doc/hooks.md) buscas el mensaje que te salió y lees qué hacer. [Capas y reglas](Doc/capas-y-reglas.md) trae un ejemplo completo que puedes copiar. El detalle de cada pieza sigue en [la especificación](Doc/diseno.md).
- **El README no repite la instalación.** El inicio rápido alcanza para Claude Code; Codex y gentle-shell tienen cada uno sus tres pasos.
- **Una regla no frena un archivo que git ignora,** como el código generado: nunca llega al repo. Si el archivo está versionado, frena igual, y si git no contesta, también.
- **`auditar_ramas` no cuenta `.atl/`,** la carpeta de gentle-ai, como trabajo sin commitear.
- **`/odd-ws:graduar` explica mejor tres casos:** si una corrida anterior se cortó, el ensayo te nombra los archivos que quedaron sin commitear; en `controles` dice qué destino usar en lugar de los que son del perfil `completo`; y un Ctrl+C dice que se interrumpió.
- **El recordatorio de una capa ya no manda a leer la matriz.** Nombraba el archivo, y el agente a veces lo abría sin necesidad.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no te pide ningún paso más.

### Detalle técnico

- **Los archivos ignorados (I135).** `verificar_capa.lo_ignora_git` corre `git check-ignore` solo cuando la regla ya encontró algo, así que una edición limpia no tarda más. Vale también lo que ignoran `.git/info/exclude` y la configuración de git de tu máquina, igual que en la revisión del fin del turno, y la compuerta de los writers hace la misma pregunta.
- **Los docs.** Lo que solo estaba en las guías viejas pasó a `Doc/diseno.md`, con los datos que ya no eran ciertos corregidos. Un verificador que no los escribió contrastó los comandos, las claves y los mensajes con el código y encontró nueve frases falsas o imprecisas, varias heredadas de las guías viejas; un lector que no conocía el proyecto respondió 16 preguntas usando solo los docs.
- **Menos pendientes.** De 49 ideas abiertas quedan 5. Las demás se cerraron con su porqué en [el historial](odd/historial.md), y basta un caso vivido para reabrir una. `tools/filtro_de_ideas.py`, en el pre-commit del repo, frena una idea abierta que no diga si alguien la pidió, si pasó en uso real o si deja pasar algo irreversible.
- **Riesgo:** ítem 2, una regla deja de frenar en los archivos ignorados.

## 0.52.0

**Una corrección se vuelve regla con un solo sí. `/odd-ws:graduar` prueba la regla contra tu error y contra tu código, te muestra qué va a cambiar y, con tu sí, la escribe y la commitea. Vale también un error que corregiste antes del commit. Y una instancia nueva arranca con el perfil `controles`: los guards, tus reglas y el doctor.**

### Lo que cambia para ti

- **`/odd-ws:graduar` pide un solo sí.** Antes de escribir nada ves el error tal cual, si la regla lo atrapa, si salta en el código que ya tienes y qué archivos cambia. Con el sí, un comando lo escribe y hace el commit en la instancia. Antes eran cinco síes y unas 5.000 palabras de instrucciones para el agente; ahora son unas 600.
- **Vale el error corregido antes del commit,** el caso más común, que antes no se podía graduar. La fila queda con el origen `sesion:<fecha>`.
- **Funciona desde el repo de código,** que es donde corriges. El commit va siempre en la instancia, nunca en el repo.
- **Si algo falla, no queda nada a medias.** Con el pre-commit en rojo, un archivo abierto u otra sesión usando git, los archivos y el índice vuelven a como estaban.
- **Una regla nueva no apaga a otra.** Si repite un nombre de las que ya tienes, no entra y te dice cuál; si una regla de antes ya no puede bloquear, la nombra.
- **Una instancia nueva arranca con lo simple.** `/odd-ws:bootstrap` propone el perfil `controles`, con o sin gentle-ai, y termina en tu primera regla en vez de un ticket. Si quieres tickets, writers, revisores y recibos, pídele `completo`, o pasa a él después. **Tu instancia de antes no cambia:** sin la clave `profile`, sigue siendo `completo`.
- **La calibración dice cuántos archivos miró:** `TS-01: sin aciertos en 3 archivos`, y no `archivos=0 aciertos=0`, que parecía un corpus vacío.
- **`/odd-ws:cerrar` usa el mismo comando** en vez de un script que el agente copiaba y completaba.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). En un equipo, actualicen todos: con la `0.51.0`, `matriz.py` marca mal formada una fila con origen `sesion:`, aunque su chequeo corre igual.

### Detalle técnico

- **El comando (`graduar.py`; `c0add52`).** Ensaya en una carpeta temporal con el motor de siempre (`matriz.py` y `reglas.py`), que no cambia. Con `--aplicar` repite el ensayo, escribe con reemplazos atómicos y commitea por ruta; con `--sin-commit` deja el commit a `cerrar`. La regla entra al final del módulo con `REGLAS += (…,)`, sin editar lo que ya está. Son 544 líneas nuevas: la sencillez es para quien lo usa.
- **El perfil por defecto** (`a601c72`) vive solo en la skill `bootstrap`: no cambió ningún script, y la propuesta escribe `"profile": "controles"` explícito.
- **Lo verificado.** Cinco agentes que no conocían el proyecto graduaron cinco correcciones distintas, cada uno a la primera, con un sí y leyendo solo la skill, en 36 a 70 segundos. Un verificador independiente forzó fallas en cada paso del comando, con trabajo de otra sesión en el índice: no se perdió ni se commiteó nada ajeno. Encontró que una regla de un paquete podía dejar de bloquear sin que se dijera, y se corrigió.
- **Límites.** Si el proceso muere entre escribir y commitear, los archivos quedan escritos, y la corrida siguiente los nombra. Con el texto de la sesión, git no prueba que el error existió: lo confirmas tú al ver la línea.
- **Riesgo:** ítem 1, el comando escribe y commitea en la instancia; ítem 3, una forma nueva de `origen`, un mensaje que cambia y el perfil que propone el bootstrap.

## 0.51.0

**La primera versión que simplifica. El guard estorba menos: deja borrar `node_modules`, `dist` y otras carpetas regenerables que git ignora, y deja escribir por la shell en una capa que todavía no tiene reglas. Los docs dicen cómo desinstalar, y hay menos código que en la `0.50.0`.**

Nos dijeron que `odd-ws` se había vuelto más complejo que su objetivo. Lo auditamos con siete criterios, y es cierto en parte: [el estudio](odd/estudios/complejidad.md) trae las cifras y lo que sigue.

### Lo que cambia para ti

- **Borrar lo regenerable ya no se frena.** `rm -rf node_modules dist` o `Remove-Item -Recurse -Force bin, obj` pasan si git ignora esas carpetas, también después de un `cd` a otro repo. De los 33 comandos cotidianos que el guard frenaba en nuestra medición, 17 eran de estos. Sigue frenando si la carpeta no está ignorada, tiene archivos versionados o su propio `.git`, o si el guard no sabe con certeza dónde corre el comando; `dist/*` y lo que esté más adentro, también.
- **Una capa sin reglas no frena la shell.** Antes, un `cat > archivo.sql <<'EOF'` se bloqueaba aunque la capa no tuviera nada que chequear. Con el primer no negociable o el primer chequeo de su matriz, vuelve a frenar.
- **Cómo desinstalar.** [Doc/uso.md](Doc/uso.md#desinstalar) dice cómo quitar `odd-ws` de Claude Code, Codex y gentle-shell, qué queda en tu carpeta de usuario y qué es tuyo. Lo primero es soltar el pre-commit de la instancia: sin el plugin, frena todos sus commits.
- **`--renormalizar` explica mejor lo que no toca y lo que falla.** Nombra también un archivo forzado a texto que git ve como binario cuando está en conflicto, en `skip-worktree` o en `assume-unchanged`. Y si lo que falla es todo el lote (git se pasó del tiempo, no arrancó o no se pudo crear la carpeta temporal), lo dice en vez de culpar al primer archivo.
- **Sale `normalizar_sql.py`,** un comando suelto que ninguna skill usaba. Si lo corrías a mano, copia el de la `0.50.0`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no te pide ningún paso más.

### Detalle técnico

- **El guard (T7; `4efddcf`).** `_regenerable` le pregunta a `git check-ignore` por cada destino, en todas las carpetas por las que pasa el comando: todas tienen que existir, y donde el destino existe git tiene que ignorarlo. `verificar_capa.tiene_reglas` hace la misma pregunta que el primer toque de la edición. Fuera de esos dos casos, ninguna decisión cambia.
- **Lo verificado (T7).** Dos revisiones ajenas a quien lo escribió, la del Auditor y la de un verificador, encontraron cuatro huecos antes del commit: una ruta que el guard daba por inexistente, un enlace dentro de `node_modules`, un `cd` dentro de un subshell y una carpeta versionada con otras mayúsculas. Los cuatro se cerraron con su prueba, y la regla quedó más corta y más estricta.
- **Las suites (I224; `89b961e`).** `tools/suites.py` no les pasa a las suites las `GIT_*` del hook que lo lanzó. Un `git init` de una prueba había dejado el repo real con `core.bare = true`.
- **Lo que se cerró sin hacer.** I203 e I210 (un push forzado en el heredoc que lee otro shell) sumaban 215 líneas al guard, y bloqueaban un despliegue por `ssh`. I239 (una línea de `escapes.jsonl`) contaba un escape de más después de un merge.
- **Menos código.** 131 líneas de producción y 253 de pruebas menos que en la `0.50.0`: es la primera versión que baja (`07e3469`).
- **Riesgo:** ítem 2, el guard afloja en dos casos.
- **Seguimientos:** los de [complejidad](odd/estudios/complejidad.md), que decide el autor.

## 0.50.0

**`--renormalizar` corre un número fijo de procesos de git, nombra los archivos que salta y dice si `instancia-eol` sigue en AVISO, e `instancia-eol` reconoce su línea escrita de otra forma. Los escapes se cuentan uno por uno y no se pierden, y `bloqueos.jsonl` dice lo que decidió la pila de guards.**

### Lo que cambia para ti

- **`--arreglar instancia-eol --renormalizar` ya no corre dos procesos de git por archivo.** Lee y escribe todos los blobs con un número fijo de procesos: 3000 archivos pasaron de 348 s a 18 s en Windows.
- **Los archivos que salta, por nombre.** Un archivo que tu `.gitattributes` fuerza a texto, pero que git ve como binario (un `\r` suelto, un byte nulo), queda igual y sale nombrado después del mensaje de que ningún archivo de texto tiene CRLF; antes salía solo el mensaje.
- **Si el AVISO sigue, lo dice.** Cuando renormaliza y `instancia-eol` todavía sale en AVISO (por ejemplo, con el hook sin `eol=lf`), termina diciéndolo con el motivo, y el doctor te ofrece `--arreglar instancia-eol` con su propio sí.
- **`instancia-eol` reconoce `* text=auto eol=lf` escrita de otra forma:** otro orden de atributos, un tab o más de un espacio entre ellos. Ya no la repite.
- **Los escapes, uno por uno.** Al recalibrar, un acierto viejo que corregiste ya no esconde uno nuevo: se comparan por archivo y fragmento. Para eso, `escapes.jsonl` guarda también los aciertos de cada regla que tiene alguno sin confirmar, así que puede aparecer aunque no haya escapes. La primera recalibración después de actualizar cuenta por número, como antes.
- **Los escapes no se pierden.** Si `escapes.jsonl` no se puede escribir y hay escapes, `--guardar` no guarda nada, lo dice y sale con 1, y si falla al final, deshace la calibración. Sin escapes, guarda la calibración y lo avisa.
- **`bloqueos.jsonl` dice lo que decidió la pila.** Dice `bloqueo` cuando `guard_comandos` preguntó y otro guard de la pila, como `writer_guard`, bloqueó el mismo comando; antes decía `pregunta`. Las decisiones de los guards no cambian.
- **La reference de `plantillas` del doctor** nombra el script con el marcador `<S>`, como las de `bootstrap`: antes llevaba `${CLAUDE_PLUGIN_ROOT}`, que en una reference queda literal.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **Renormalizar por lotes (S1, I229; `fd19744`).** Un `git cat-file --batch` lee todos los blobs candidatos, un `git hash-object -w --no-filters --stdin-paths` escribe los convertidos, que pasan por una carpeta temporal del sistema fuera del repo, y un `git update-index` los pone en el índice: un proceso de cada uno con 1 archivo o con 40 (antes, dos por archivo). Lee todo antes de escribir; si la escritura falla a mitad, nombra el archivo donde paró y el índice queda igual. Descarta `git fast-import`, que deja un informe dentro de `.git` y no dice qué archivo falló.
- **Lo que salta y lo que sigue (S2 y S5, I230 e I233; `fd19744`).** `sin tocar (N), con CRLF pero que git ve como binarios …` nombra las entradas limpias que git ve `-text`, que los atributos fuerzan a texto y cuyo blob tiene `\r\n`. Al final, `instancia-eol sigue en AVISO — <detalle>. Su arreglo va aparte: --arreglar instancia-eol`, con cualquier AVISO que quede, también el de `.atl/` con gentle-ai.
- **La línea por sus atributos (S3, I231; `fd19744`).** La línea se parte solo en espacio, tab, `\r` y `\n`, como en git, y se compara por su patrón y sus atributos; si un atributo se repite, vale el último. Una línea con otro espacio de Unicode entre el patrón y los atributos no cuenta, como para git.
- **La reference de `plantillas` (S4, I232; `314fb0b`).** Una prueba nueva de `bootstrap_textos` recorre las references de todas las skills: ninguna usa `${CLAUDE_PLUGIN_ROOT}`, y si una usa `<S>`, su `SKILL.md` lo define.
- **Los escapes (S6 y S8, I234 e I236; `4954081`).** `escapes.jsonl` suma la vuelta, `{"capa", "id", "calibracion", "ignora_mayusculas", "aciertos": [{"ruta", "grupo", "conteo"}]}`, una por regla con aciertos en bloqueo sin confirmar, atada a su entrada de `calibracion.json` por la huella y reemplazada en su lugar al recalibrar la capa; las líneas de escapes y las de otras capas quedan byte por byte, y un plugin anterior salta las vueltas. `escapes.contar` cuenta por ruta y grupo contra la vuelta anterior y, sin ella, por número. Con escapes, `escapes.jsonl` se prepara en un temporal antes de escribir la calibración y se pone en su lugar al final; si eso falla, la calibración y la línea base vuelven a como estaban. `calibracion.escribir_bytes` se parte en `preparar_bytes`, `confirmar_bytes` y `descartar_bytes`, con el mismo comportamiento, y `escapes.anotar` sale. `calibracion.json` y `linea-base.json` no cambian de forma ni de bytes.
- **La línea de la pila (S7, I235; `9333621`).** Dentro de `despachar`, `guard_comandos` deja su línea en `_DIFERIDAS` y `despachar` la escribe después de combinar la pila: `bloqueo` si la pila bloqueó y, si no, lo que hizo el host. Una falla al escribirla no cambia la decisión. Solo, `guard_comandos.py` anota en el momento, como antes. Si el host corta `despachar` entre los dos chequeos, la línea se pierde.
- **Lo verificado.**
  - Cada unidad tiene el RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas.
  - Las tres unidades con un ítem de riesgo (T2, T4 y T5) pasaron por dos verificadores independientes en 3.12 y 3.10. Encontraron un bloqueante, en S3: la línea se partía en cualquier espacio de Unicode, y git la parte solo en espacio y tab. Se corrigió con su prueba, y la recomprobación dio lo mismo que la base. De sus avisos se corrigieron tres en los escapes: sin escapes, un `escapes.jsonl` que no se escribe ya no frena la calibración; si deshacer falla, para en la primera falla; y la vuelta lee una ruta con U+2028.
  - El guard: 224 corridas por lado en los cuatro hosts, con las decisiones idénticas a la base; `bloqueos.jsonl` cambia solo en el caso de S7. Los escapes: `calibracion.json` y `linea-base.json` idénticos a la base en cada paso.
  - Cada commit pasó el pre-commit completo, con 88 suites.
- **Riesgo:** ítem 1, `--renormalizar` reescribe entradas del índice y `escapes.jsonl` suma una clase de línea; ítem 2, `despachar.py` escribe la línea del guard después de combinar la pila; ítem 3, `calibracion.escribir_bytes`, que comparten tres módulos, se parte en tres pasos. Pasaron por los verificadores independientes.
- **Seguimientos:** ver [cabos-r50-r51](odd/tasks/cabos-r50-r51.md) y la hoja de ruta: I237 y I238 (`--renormalizar`) e I239 (los escapes).

## 0.49.0

**`reglas.py --medir` dice si tus reglas funcionan: cuántas ediciones verificó el hook y cuántas quedaron limpias, los bloqueos y las preguntas del guard, los escapes de cada regla al recalibrar y cuánto de la matriz llega a chequeo. `--friccion` nombra las recaídas, y el README dice qué esperar el primer día.**

### Lo que cambia para ti

- **`reglas.py --medir`** junta en una salida, sin escribir nada, cuatro partes: el hook, el guard, los escapes y la matriz. Lo explica [Medir si funciona](Doc/capas-y-reglas.md#medir-si-funciona).
- **El denominador.** El hook anota cada edición que verificó entera, con cuántas reglas saltaron, y `--disparos` suma por capa `<capa> verificadas=N limpias=N`. Cuenta desde esta versión: con un registro anterior, lo dice en vez de dar un cero.
- **Las preguntas del guard también se anotan.** `.claude/medicion/bloqueos.jsonl` guarda los bloqueos y las preguntas de `guard_comandos`, también las de tus guards de `guards.json`, con lo que hizo el host de verdad y una clave por motivo, nunca el comando. La propuesta del fin del turno sigue contando solo los bloqueos.
- **Los escapes.** Al recalibrar la misma carpeta con `--guardar`, cada regla que ya estaba calibrada dice cuántos aciertos en bloqueo aparecieron desde la calibración anterior: código que entró al repo con la regla ya puesta. Quedan en `.claude/registro/escapes.jsonl`, que `/odd-ws:cerrar`, `/odd-ws:graduar` y `/odd-ws:paquetes` commitean con la calibración.
- **Las recaídas.** `--friccion` suma `recaídas: N hallazgo(s) citan M regla(s) que no están en descarte: <ID> N, …` cuando la revisión del ticket encuentra otra vez lo que una regla ya cubría, y `/odd-ws:cerrar` te propone, por regla, un destino más fuerte, solo con tu sí.
- **Qué esperar.** El README y la página dicen la proporción medida: en dos proyectos reales, el 26 % y el 9 % de las reglas vivas son chequeos, y el primer día frenan el guard de comandos y la carga de los no-negociables de cada capa.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El denominador (S1, I200; `dd75428`).** `disparos.lineas` lleva `host` en cada línea y, cuando la corrida del módulo fue completa, suma una línea `edicion` con `n`, cuántos IDs saltaron (0 si quedó limpia). `edicion` no entra en `disparos.EVENTOS`, así que `leer`, `cuentas` y la fricción la saltan. Una edición sin capa, sin módulo o sin diff no se anota. Con un registro de solo líneas `edicion`, `--friccion` muestra `disparos: bloqueos=0 avisos=0 corregidos=0` donde antes no había archivo: el cero ahora es cierto, porque el hook revisó y no saltó nada.
- **El guard (S2, I200; `f0b2232`).** `guard_comandos` anota sus preguntas con `accion` (`bloqueo` o `pregunta`, lo que hizo el host: en Codex, y en Pi sin pantalla según `ctx.hasUI`, una pregunta es un bloqueo) y una clave estable por motivo (`repo-de-solo-lectura`, `commit-fuera-del-recibo`, `guard-<ID>`…). Una línea anterior, sin `accion`, es un bloqueo. El nuevo `odd_ws/bloqueos.py` es el único lector del registro, con `bloqueos.1.jsonl`, y `revisar_turno` cuenta solo los bloqueos. Cuando `writer_guard` bloquea un comando del que `guard_comandos` preguntó, la línea dice `pregunta`: es un límite documentado en `Doc/diseno.md`, porque corregirlo pide tocar `despachar.py`.
- **Los escapes (S3, I200; `14788f5`).** Nuevo `odd_ws/escapes.py`. Un escape es un acierto en bloqueo de hoy fuera de la línea base anterior, menos los que la calibración anterior ya tenía sin confirmar, para no repetir en cada vuelta el legado de una regla que solo avisa. Con otro corpus, con `ignora_mayusculas` cambiado, con una regla que falló al calibrar o de un paquete, no hay escapes, y `--legado` no los baja. `calibracion.json` y `linea-base.json` no cambian de forma; `escapes.jsonl` se escribe después de ellos.
- **Las recaídas (S4, I200; `3d4a40c`).** `friccion.ids_de_la_matriz` devuelve además las reglas vivas (las que no están en `descarte`, de la matriz y de la de cada paquete), y la línea de recaídas va entre las de cada regla y la de los revisores. El núcleo de `cerrar` no crece: el texto va a `references/poda.md`.
- **`--medir` y la proporción (S5 y S6, I200 e I201; `0a384f5` y `f33cdba`).** Nuevo `odd_ws/proporcion.py`: lee la matriz con `friccion._filas`, carga cada módulo de capa como el hook y le pregunta a `calibracion.modo_efectivo` si un hallazgo que pide bloqueo bloquearía. Las sembradas se reconocen por la línea `<ID>: sembrada de …` de `evidencia.md`, que `cerrar` anota desde la `0.40.0`; en una instancia sembrada antes, sus filas sembradas salen en `sin la marca de sembrada`. La línea de uso de `reglas.py` suma `| --medir`, porque es parte del grupo de modos; los errores de uso salen igual, con 2.
- **Lo verificado.**
  - Cada unidad tiene el RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas.
  - Las unidades con un ítem de riesgo (T2 y T3) pasaron, con T4 y T5, por un verificador independiente en 3.12 y 3.10, sin bloqueantes: el hook responde igual en 11 ediciones de los tres hosts; 120 de 120 decisiones del guard iguales, más 20 de 20 en proceso con el plazo vencido o una falla interna; en 8 pasos de calibración, `calibracion.json` y `linea-base.json` idénticos byte a byte; y `--friccion` cambia solo por la línea de recaídas.
  - `--medir` corrió en dos instancias reales: de ahí salen las cifras del README, y de ahí salió el arreglo de la etiqueta de las sembradas (`f33cdba`).
  - Cada commit pasó el pre-commit completo, con 85 a 88 suites.
- **Riesgo:** ítem 1, `disparos.jsonl` y `bloqueos.jsonl` ganan campos y un tipo de línea; ítem 2, la decisión del guard se envuelve para anotar; ítem 3, la salida de `--calibrar` y `--friccion` suma líneas. Los dos primeros pasaron por el verificador independiente.
- **Seguimientos:** ver [medir-si-funciona](odd/tasks/medir-si-funciona.md) y la hoja de ruta: I234 (los escapes que se pierden si `escapes.jsonl` no se puede escribir) e I235 (la línea de una pregunta que bloqueó otro guard).

## 0.48.0

**Las skills vuelven enteras después de compactar: cada skill del plugin queda bajo 17 KiB y una prueba lo vigila. El Python mínimo es 3.10 y el CI lo prueba, e `instancia-eol` ya no repite su línea y renormaliza solo con un segundo sí.**

### Lo que cambia para ti

- **Las skills vuelven enteras después de `/compact`.** Claude Code vuelve a adjuntar cada skill que invocaste hasta 20 000 caracteres y corta el resto, y `bootstrap` ya se cortaba en uso real. `bootstrap`, `abrir` y el doctor llevan el detalle de cada paso a `references/`, que la skill lee al llegar a ese paso, y quedan bajo 17 KiB.
- **Python 3.10 o más.** El doctor da FALTA con un `python3` anterior a la 3.10 (antes, a la 3.7): el código ya usaba cosas de la 3.10. Si tu `python3` es más viejo, actualízalo.
- **Abrir un ticket en Windows con Python 3.10 o 3.11** ya no falla con «no encontré explorer en el PATH», y `ticket.py --copiar` encuentra `powershell`.
- **`--arreglar instancia-eol`** ya no suma `* text=auto eol=lf` si la línea ya está, y respeta una regla tuya posterior que la pise. Renormalizar es un segundo sí, `--arreglar instancia-eol --renormalizar`: reescribe en el índice los archivos de texto con CRLF, sin stagear lo que editaste.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **La calibración (S1, I197; `7d46b16`).** [El estudio](odd/estudios/skills-al-compactar.md) mide en 30 transcripts de sesiones reales lo que Claude Code vuelve a adjuntar al compactar: cada skill hasta 20 000 caracteres, con la marca de corte después. `claude -p` con `/compact` no vuelve a adjuntar ninguna, así que no sirve para medir. El tope es 17 KiB en bytes (`TOPE_DE_UNA_SKILL` del doctor), que deja al menos 2592 caracteres para la línea de la carpeta y los argumentos.
- **El tope (S1, I197; `1fbc160`, `eaf63d9` y `c25a827`).**
  - `abrir` pasa de 25 549 a 16 295 bytes, con cinco references; el doctor, de 18 961 a 16 332, con `references/items.md`; `bootstrap`, de 31 443 a 16 256, con ocho.
  - Las references usan el marcador `<S>` que define cada `SKILL.md`, porque `${CLAUDE_PLUGIN_ROOT}` solo se expande en el `SKILL.md`.
  - La prueba del tope (`bootstrap_textos.tests.py`) recorre todas las skills del plugin con el tope del doctor y reemplaza la de `revisar`; `cerrar` conserva la suya de 13 KiB. Otra exige que cada reference de `bootstrap` exista, que la skill la nombre y que use el marcador.
- **El Python mínimo (S2, I198; `702e527`).**
  - `PYTHON_MINIMO` pasa a `(3, 10, 0)`. Con 3.10, 65 de 82 suites fallaban: `shutil.rmtree(onexc=)` y `os.path.isjunction` son de la 3.12 y `tomllib` de la 3.11. Las limpiezas eligen `onexc` u `onerror` por versión, `isjunction` va con `hasattr`, y las pruebas que necesitan `tomllib` se omiten con 3.10 y lo imprimen.
  - `abridor.buscar` prueba en Windows las extensiones de `PATHEXT` antes de la 3.12, porque hasta entonces `shutil.which` no las agrega a una ruta con carpeta.
  - `pruebas.yml` suma un job con 3.10 en Ubuntu, y `corredores.test.ts` exige que use el `PYTHON_MINIMO` del doctor.
  - `fallas` arma el id de una corrida y de una falla con `os.urandom(6).hex()`, el mismo formato, y ya no importa `uuid` (`4c69e7a`). En Linux, `uuid` carga `platform`, y el de la 3.10 carga `subprocess` y `threading`: cada hook los cargaba. `despachar.tests.py` suma `uuid` a lo que ningún camino del hook importa.
- **`instancia-eol` (S3, I199; `eaf63d9`).** El arreglo no antepone la línea si ya está, y con una regla posterior del usuario la parte de LF es OK. `--renormalizar` reescribe solo el índice: las entradas `i/crlf` o `i/mixed` de texto pasan por `cat-file`, `\r\n` a `\n` y `hash-object -w --no-filters`, y un solo `update-index -z --index-info`; los conflictos y las entradas `skip-worktree` o `assume-unchanged` quedan igual. La primera versión usaba `git add --renormalize`, que implica `-u` y stageaba las ediciones del usuario.
- **Lo verificado.**
  - Cada unidad tiene el RED de sus reglas en la base y pines de lo de antes, y un diferencial contra la base que solo mostró las diferencias pedidas.
  - Las 82 suites pasan con 3.10 y con 3.12; con 3.12 no se omite ninguna prueba.
  - Las unidades con un ítem de riesgo pasaron por un verificador independiente:
    - T4 no tuvo bloqueantes. De sus avisos, `Doc/actualizar.md` todavía decía `git add --renormalize .` y se corrigió; tres quedan como I229 a I231.
    - T5 no tuvo bloqueantes. Corrió las 85 suites con 3.10 y con 3.12, las seis que omiten pruebas otra vez con un `tomllib` copiado (sin omitir ninguna) y 810 casos de `abridor.buscar` contra el `shutil.which` de la 3.12. De sus avisos se corrigieron dos: la página todavía decía 3.7 y `CONTRIBUTING.md` describía el borrado solo con `onexc`.
  - El job nuevo de Ubuntu con 3.10 encontró en su primera corrida que, en Linux con 3.10, cada hook cargaba `subprocess` y `threading`, y se corrigió (ver arriba).
  - Cada commit pasó el pre-commit completo, 85 suites.
- **Riesgo:** ítem 1, `--renormalizar` reescribe entradas del índice; ítem 5, el CI. Los dos pasaron por el verificador independiente.
- **Seguimientos:** ver [skills-caben](odd/tasks/skills-caben.md) y la hoja de ruta: I229 (renormalizar con un proceso de git, no dos por archivo), I230 (el mensaje de un archivo forzado a texto que git ve como binario) e I231 (`instancia-eol` y una línea equivalente escrita de otra forma).

## 0.47.0

**Los hooks encuentran tu instancia desde el repo de código, el fin del turno te propone graduar, una corrección puede volverse un guard de lo que entra a un repo, y los hooks arrancan más rápido: un solo proceso por herramienta, bytecode cacheado y ningún bloqueo después de un `Read`.**

### Lo que cambia para ti

- **La instancia, desde tu repo.** El bootstrap anota cada repo de git de la config en `~/.odd-ws/instancias.json`, de la raíz principal del repo a la instancia. Desde ese repo, los hooks y las skills encuentran la instancia aunque abras la sesión ahí; antes dejaban pasar todo. La entrada vale solo si la instancia también reclama el repo en su `workspace.local.json`; si no, los hooks dejan pasar y avisan al arrancar.
  - En Claude Code queda un paso por carpeta: el plugin se instala en el repo con `--scope local` (el agente lo corre con tu sí) y después corres `/reload-plugins`; un worktree enlazado del repo necesita el suyo. En Codex y en Pi, ninguno.
  - En una instancia que ya existe, `bootstrap.py --registrar` lo hace, y `/odd-ws:doctor` te lo avisa en `registro-repos` con el comando.
  - Una entrada inválida ya no apaga las demás, y una clave en una ruta de red caída no frena los hooks.
- **El fin del turno propone graduar** (perfil `controles`). Una línea, una vez por turno como máximo:
  - si en el turno entró un commit `fix(`, te propone `/odd-ws:graduar`;
  - si `guard_comandos` bloqueó lo mismo dos veces, te propone dejarlo como memoria del proyecto, para que `/odd-ws:cerrar memorias` lo gradúe.
  - Los bloqueos quedan anotados en `.claude/medicion/bloqueos.jsonl`, con la regla, el CLI y la sesión, nunca el comando.
- **Un guard propio de lo que entra a un repo.** `graduar` y `cerrar memorias` pueden graduar una corrección como guard: un archivo que no debe entrar a un repo de código, por su nombre o por su contenido. Vive en `.claude/reglas/guards.json`. `guard_comandos` lo mira en cada `git add` o `git commit` hacia un repo de la config y te pregunta; en Codex, y en Pi sin pantalla, la pregunta sale como un bloqueo. Nunca relaja un guard del plugin.
- **Los hooks, más livianos.**
  - Antes de editar y antes de un comando corre un solo proceso con los dos chequeos (`despachar.py`), en los tres CLI.
  - Cada hook guarda su bytecode, y las importaciones pesadas se cargan solo donde se usan: los hooks arrancan entre un 25 y un 41 % más rápido.
  - Después de un `Read` ya no se bloquea: el contenido ya llegó.
- **Una guía para el CI.** [Doc/ci.md](Doc/ci.md) arma, con lo que el plugin ya tiene, un paso que corre en el CI de tu repo las reglas de un paquete sobre el diff y sale con 1 si encuentra algo, y dice sus límites.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md).
  - En Codex, vuelve a confiar los hooks en `/hooks`: los de antes de editar y de un comando cambiaron.
  - Registra tus repos con el comando que te da `/odd-ws:doctor` en `registro-repos`.
  - La plantilla `CLAUDE.controles.md` cambia, y el doctor te lo dice.

### Detalle técnico

- **La búsqueda desde el repo (S1, I178; `72f13d9`).**
  - `config_loader.buscar_instancia` primero sube como antes. Si no encuentra nada, mira el registro, y la candidata vale solo si su `workspace.local.json` reclama el repo; `comun.raiz_de_instancia` la usa en los tres CLI.
  - `CLAUDE_PROJECT_DIR` sigue ganando. El aviso de una entrada sin confirmar sale en `startup`, `resume` y `fork`, nunca en `compact` ni en `clear`.
  - Sin registro, todo queda igual.
- **El registro (S1, I178; `13e469d` y `868d046`).**
  - El bootstrap escribe con `config_loader.registrar_instancia`, de forma atómica, y si el registro no se puede leer no lo pisa.
  - Lee y reescribe con el candado de `fallas`, tomado al lado del registro: dos bootstrap a la vez ya no se pierden una entrada, y si no lo toma en 2 s dice `no se registró` con el motivo.
  - Si un repo apuntaba a otra instancia, la línea termina con `antes apuntaba a <otra>`.
  - La clave se escribe con la ruta real, y la búsqueda nunca hace `realpath` de una clave: una ruta de red caída costaba unos 21 s por hook.
  - El doctor encuentra la instancia como los hooks y nunca escribe fuera de ella.
- **Proponer graduar (S2, I184; `d6684e3` y `5586a32`).**
  - `revisar_turno` guarda el `HEAD` de cada repo al empezar el turno, en `.claude/estado/turnos/<sesion>.graduar/`. Al terminar, solo en `controles`, da un `Seguir`, sin contar merges ni commits de solo docs, y nunca en un turno que ya siguió.
  - Los bloqueos se cuentan por sesión; los commits, no, porque git no sabe de sesiones.
  - El registro de bloqueos rota a `bloqueos.1.jsonl` en el tope de los disparos.
- **El despachador (S3, I188; `abe1e9c`).**
  - `despachar.py` corre en orden y sin cortocircuito los dos chequeos de `Edit|Write` (`verificar_capa` y `writer_guard`) y de `Bash|PowerShell` (`writer_guard` y `guard_comandos`).
  - Un chequeo que no se puede importar bloquea en la fase pre; una excepción interna deja pasar y nombra el chequeo.
  - Claude Code y Codex muestran el ganador, como antes. En Pi se ven todos, y una pregunta sin pantalla pasa a bloqueo.
  - `hooks-arranque` del doctor mide el despachador por la cadena real.
- **El `Read` (S3; `21d1926`).** El handler del `PostToolUse` de `Read` ya no lleva `onFailure: block`, y Pi deja de marcar `isError` en `read`. El de `Edit|Write` sigue bloqueando, porque es la única señal de que las reglas no corrieron.
- **El arranque (S3; `e42b3f1`).**
  - `comun.guardar_bytecode` escribe, después de responder, el `.pyc` de los módulos del plugin que estén viejos, en su `__pycache__` y solo si la carpeta se puede escribir. Nunca escribe en la instancia, los repos ni la biblioteca estándar, y respeta `-B`.
  - `hashlib`, `shutil`, `subprocess`, `threading`, `difflib` y `tempfile` se importan donde se usan.
  - `comun.con_una_busqueda` hace una sola búsqueda de la instancia por proceso, en vez de dos.
- **Los guards propios (S5, I204; `0fe0978`).**
  - `matriz.py` suma el destino `guard`, y `capas.leer_guards` valida `guards.json` de forma estricta: una clave que no conoce lo deja roto.
  - `guard_comandos` mira los guards dentro de `_secretos_que_entran`, con los mismos lectores de `add` y `commit`, y solo pregunta (en Codex, y en Pi sin pantalla, un bloqueo, como toda pregunta del guard).
  - Un `guards.json` roto pregunta en cada repo donde algo entra (en Codex, un bloqueo) y deja una falla que el doctor muestra.
- **La guía del CI (S4, I196; `43e5d36`).** Es solo el estudio, como pidió el autor: el modo `ci` y la acción quedan como I222 e I223. El bootstrap del script corre con `HOME` y `USERPROFILE` en su carpeta temporal, para no tocar el registro de instancias del runner ni el de quien lo corre en su máquina. `tools/entrega.py` revisa también la versión de `Doc/ci.md`.
- **Lo verificado.**
  - Cada unidad tiene el RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas.
  - Las unidades con un ítem de riesgo pasaron por un verificador independiente:
    - T5 no tuvo bloqueantes.
    - T7 y T12 tuvieron uno: el registro de bloqueos guardaba en claro una contraseña en una URL, un `Bearer` o un `NOMBRE=valor`. Se corrigió quitando el comando, y la recomprobación lo cerró.
    - La auditoría encontró el CI de macOS y el de Windows en rojo en pruebas del registro, no en el producto: dos escribían a mano la clave con la ruta del temporal sin resolver (`/var/...` en macOS, con el nombre corto `RUNNER~1` en Windows), y git da la real; una tercera, solo en macOS, comparaba lo que sale de `os.getcwd()` contra la base sin resolver. Pasan a la ruta real, como la escribe el bootstrap, con una prueba nueva del flujo real (`f6b0732`).
    - T6, T8 y T13 no tuvieron bloqueantes. De sus advertencias se corrigieron dos: cuatro bootstrap a la vez dejaban 2 de 4 entradas en el registro y salían con 0, y el paso de Claude Code no decía que un worktree enlazado necesita su instalación. Sus sondas quedaron como pruebas.
  - Cada commit pasó el pre-commit completo, 85 suites.
- **Riesgo:**
  - ítem 1: el bootstrap escribe `~/.odd-ws/instancias.json`;
  - ítem 2: guards y registro de bloqueos;
  - ítem 3: el registro se lee entrada por entrada, cambian los handlers de Codex y `comun` tiene nombres nuevos;
  - ítem 4: el despachador;
  - ítem 6: el bytecode.

  Todo pasó por el verificador independiente.
- **Seguimientos:** ver [estudio-primero](odd/tasks/estudio-primero.md) y la hoja de ruta: I222 (un modo `ci` de los chequeos), I223 (una GitHub Action), I224 (las pruebas, sin un git con el entorno heredado), I225 (un tope de tiempo para la regex de un guard propio), I226 (el aviso del registro, solo donde importa), I227 (los guards propios, en el doctor) e I228 (un repo de la config dentro de un repo más grande).

## 0.46.0

**Un ticket grande ya no mete la medición de una revisión en el historial, no pierde lo que necesita al compactar, no avisa entregas falsas al arrancar, numera sus rondas por tarea, no lanza un writer sin tu sí al diseño y te avisa cuando pasa su tope.**

### Lo que cambia para ti

- **La medición de una revisión no entra al historial.** El pre-commit de la instancia frena lo que la poda borraría de una ronda de `tickets/<ticket>/revision/` (los diffs de `entrada/` y las lecturas de cada revisor), salvo lo que lista `podar_revision.py --quedan`, y por cada ruta te da `git restore --staged <ruta>`. Una ronda `-sombra` o una carpeta sin forma de ronda se commitea entera, y las bajas pasan, así que el `git rm` de `cerrar` sigue funcionando. Borrar después no saca nada del historial: por eso se frena antes.
- **Lo que no se pierde al compactar.** `revisar` guarda la tabla de corridas en `corridas/tabla.json` de la ronda al lanzarlas, y tras compactar la lee de ahí. La plantilla del ticket trae un bloque `## Verificación`, y cada brief de writer lo copia en su `## Verification`, o te pide los comandos una vez y los anota ahí.
- **El inicio, sin avisos falsos de entrega.** El aviso de trabajo sin pushear salta los tickets en `listo` y en `nuevo` (el backlog). Un ticket sin worktree solo sale si su rama tiene commits que no están en `origin`. `.atl/` ya no cuenta como trabajo sin commitear: ni en el aviso, ni en la lista del CLI, ni en `--confirmar`. Y el aviso dice «comprobar» en vez de «revisar».
- **Las rondas, por tarea.** Con `recibo.py --write --tarea T5`, el recibo guarda la tarea que cubre y la ronda se llama «T5, revisión» o «T5, rechequeo 1»; `--check` lo dice, y `--proxima-ronda T5 --ticket <ticket>` te dice cómo se llamará la siguiente. El número cuenta todas las rondas anteriores de esa tarea. Un recibo sin tarea se lee como antes.
- **Tu sí al diseño, antes del código.** El brief de un writer cita tu aprobación del diseño que implementa, `Diseño aprobado: «<frase>» (<hora>)`, y sin esa línea el writer no arranca. La frase tiene que responder a un mensaje donde el diseño se mostró: un «sigue» a otra cosa no cuenta. Es una instrucción, sin hook, porque un hook ve que la cita está, no que tú la dijiste.
- **El ticket avisa cuando pasa su tope.** Con el ticket activo por encima de 32 KiB, cada inicio de la sesión principal lo dice en una línea, también tras compactar. La bitácora de cada tarea cerrada de un ticket grande pasa a `bitacora/<ID>.md`, y en `## Bitácora` queda una línea que la apunta; `cerrar` lee también esos archivos.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia las plantillas de los writers (`writer.md` v6, `writer-generico.md` v5), la del ticket y la del `CLAUDE.md` de la raíz: `/odd-ws:doctor` te dice que tu `writer-<capa>` y tu `writer-sin-capa` quedaron viejos, y su arreglo los regenera, y que tus copias del `CLAUDE.md` y de la plantilla del ticket quedaron viejas: las reemplaza si no las tocaste, o te ofrece fusionarlas. Los tickets que ya tenías no traen `## Verificación`: agrégalo a mano si quieres que sus briefs lo copien.

### Detalle técnico

- **La medición (S1, I160; `6716420`).** `pre_commit.py` de la instancia revisa las rutas agregadas, copiadas, modificadas, renombradas o de tipo cambiado bajo `tickets/<ticket>/revision/<carpeta>/` con la misma regla de la poda: `podar_revision._se_poda` pasa a `se_poda`, sin cambio de comportamiento, y se importa solo si alguna ruta pasa por una ronda. Un `revision/` anidado más abajo en un ticket también se frena, aunque la poda no lo borraría: es improbable, el bloqueo se ve y trae su remedio.
- **La tabla de corridas y la verificación (S2, I161; `668b499`).** `{"corridas": [{"nombre", "agentId"}]}`, con `task_id` en Pi y `task_name` más `thread_id` en Codex, y `null` mientras falte el id (la forma, en `references/rescate.md`). No es material de medición: la poda y el pre-commit la dejan pasar. `revisar/SKILL.md` soltó dos frases que `references/hosts.md` ya decía para caber en su tope.
- **El aviso de entregas (S3, I162; `bf0827d`).** `estado_del_ticket` lee el `**Estado:**` del ticket, y el aviso salta `listo` y `nuevo` antes del tope de 20. `sin_herramientas` saca `.atl/` de lo que lee `git status`; sin nada que sacar, la salida es la misma byte a byte. Un ticket confirmado con un `.atl/` sin trackear avisa una vez más al actualizar, porque su huella cambia una vez.
- **Las rondas (S4, I163; `17fdfaf`).** `recibo.py` valida la tarea con `T[1-9][0-9]*[a-z]?` y guarda `tarea` y `rechequeo` después de `ticket`; un rechequeo hereda la tarea del recibo previo. `--tarea` y `--proxima-ronda` no van con `--check` ni con `--sellar`.
- **El diseño aprobado (S5, I164; `f78868a`).** La línea va en el brief de cada writer, con capa y sin capa; una aprobación cubre a todos los writers que implementan ese diseño, y un ajuste que hace el orquestador en línea no es un writer.
- **El tope del ticket (S6, I165; `b83085c` y `f60e8d4`).** `TOPE_DEL_TICKET` pasa a `odd_ws/capas.py`, que leen el doctor y el hook del inicio. El aviso sale en `startup`, `resume`, `compact`, `clear` y `fork`, nunca en un subagente ni en un evento de herramienta. Con la `0.45.0`, `cerrar/SKILL.md` pasaba su tope por dos bytes: «un criterio» en vez de «algún criterio».
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas. Ninguna unidad nombró un ítem de la lista de riesgo, así que no hubo verificador independiente. Cada commit pasó el pre-commit completo, 84 suites; la rama entera tras pasar encima de la `0.45.0`, en el del tope de `cerrar` y en el de la versión.
- **Riesgo:** ninguno de la lista: lo que pasaba antes sigue pasando igual, y las plantillas cambian para las instancias como en cada versión, con el doctor que lo avisa.
- **Seguimientos:** ver [tickets-grandes](odd/tasks/tickets-grandes.md) y la hoja de ruta: I218 (el resumen tras compactar, con la verificación), I219 (el modo sombra de `eval-reviewers`, con la tabla de la ronda), I220 (el origen de una regla sembrada desde la bitácora de una tarea) e I221 (la auditoría de ramas, sin `.atl/`). `cerrar/SKILL.md` queda a 3 bytes de su tope: lo toma la R50.

## 0.45.0

**Lo que funciona en Claude Code ahora funciona igual en Codex y en Pi, o el CLI te dice en claro qué no permite, y ningún hook arranca Python por un alias de WindowsApps.**

### Lo que cambia para ti

- **El ticket por sesión, también en Codex y en Pi.** Al arrancar o retomar una sesión, Codex y Pi guardan su ticket como Claude Code. `ticket.py --activar`, `--desactivar` y `--activo`, el aviso «(en otra sesión)», el fin del turno, el aviso de cobertura y `writer_stop --solapes` usan esa sesión, que leen de `CODEX_THREAD_ID` y de `PI_SESSION_ID`: es la misma que reciben los hooks.
- **Ningún hook arranca Python por un alias de WindowsApps.** En Windows, el `python3` del Instalador de aplicaciones o del Python install manager no es un Python. Los hooks de los tres CLI y el pre-commit lo saltan y buscan el intérprete real sin arrancar nada; el alias de un Python de la Microsoft Store sí cuenta. En Claude Code, cada hook pasa por un lanzador de shell (`sh ".../odd-python"`), así que en Windows necesita Git Bash, el que Claude Code ya usa para su `Bash`. `/odd-ws:doctor` te avisa si `python3` resuelve a uno de esos alias y te dice cómo arreglarlo.
- **La red de un subagente pregunta también en Pi.** Antes de que un subagente que no es writer corra `gh`, `curl`, `wget`, `Invoke-WebRequest` o `Invoke-RestMethod`, el guard te pregunta en Pi con pantalla, como en Claude Code, y lo bloquea en Pi sin pantalla, como en Codex.
- **El costo del orquestador y las lecturas de Codex, medidos.** `rescatar` mide al orquestador de una revisión también en Codex y en Pi, en vez de dejar `null` en `costo.json`. `eval-reviewers` audita lo que leyó un revisor de Codex a partir de sus comandos, en vez de marcarlo «SIN AUDITAR», y los comandos que no sabe leer quedan en `<nombre>.comandos.json`, como en Claude Code.
- **El doctor revisa lo mismo en los tres CLI.** Los chequeos que eran solo de Claude Code tienen su par en Codex y en Pi donde el CLI lo permite: los hooks de tus repos (en `.codex/` y en `.pi/`, que corren solo con el repo en confianza), las skills que leen los agentes de la plantilla (Codex y Pi las leen de `.claude/skills/` de la instancia, no del home) y la copia de prueba del plugin en Codex. Donde el CLI no da la forma, el ítem lo dice. Por eso una instancia de Codex o de Pi puede ver ahora un FALTA que antes no veía: es real, y su ayuda dice qué hacer.
- **Lo que cada CLI no permite, en una tabla.** [Lo que cada CLI no permite](Doc/hooks.md#lo-que-cada-cli-no-permite) dice qué cambia en Codex y en Pi y por qué: un hook que no arranca, el guard que pregunta, la primera lectura, las skills precargadas, la compuerta del writer, el prompt del revisor, las memorias, y Claude Code en Windows sin Git Bash.
- **Una sesión bifurcada guarda su ticket.** El inicio corre también cuando Codex manda `fork`, y en Codex y en Pi una sesión bifurcada guarda su ticket como al retomarla, igual que Claude Code, que manda una bifurcada como `resume`. Las skills dicen que en Windows Pi, como Codex, usa `python`, y el resumen del ticket al arrancar nombra al CLI que corre.
- **Las fallas vistas no vuelven en Windows.** Desde la 0.44.0, si otra sesión leía la vista de fallas justo cuando tu sesión la marcaba, la marca se perdía y el aviso volvía a salir. Ahora espera al lector y la marca queda.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `.githooks/pre-commit`: `/odd-ws:doctor` te dice que tu copia quedó vieja y la reemplaza si no la tocaste, o te ofrece fusionarla si la editaste ([Doc/actualizar.md](Doc/actualizar.md) dice qué bloque cambia). Hasta que lo hagas, tu pre-commit sigue probando `python3` por el PATH, alias incluido. Si usas Claude Code en Windows sin Git para Windows, instálalo: sin Git Bash no arranca ningún hook.

### Detalle técnico

- **La sesión del host (S1; `ae4bdc6`).** `verificar_capa.sesion_del_host()` lee la primera con valor de `CLAUDE_CODE_SESSION_ID`, `CODEX_THREAD_ID` y `PI_SESSION_ID` (Claude Code primero, para no cambiar nada si otra viene heredada de un CLI de afuera); sale la compuerta `HOST_CON_LA_SESION`. Codex pone `CODEX_THREAD_ID` desde rust-v0.95.0 y Pi `PI_SESSION_ID` desde 0.82.0, la misma sesión que mandan a los hooks.
- **El lanzador de Python (S7, I202; `d946c32`).** `plugin/scripts/odd-python` (sh) y `odd-python.cmd`: recorren el PATH en orden saltando lo que está bajo `\Microsoft\WindowsApps\` salvo un alias cuyo destino es un paquete `PythonSoftwareFoundation.Python.` (leído con `readlink`, sin arrancarlo); si no queda ninguno, el `__target__` del Python install manager, y si tampoco, un mensaje a stderr y salida 1. `hooks.json` usa la forma de shell; `commandWindows` de `hooks.codex.json` llama al `.cmd`; el shim de Pi resuelve en `nucleo.ts` (`interpreteDe`); el pre-commit salta las mismas rutas. El doctor (`destino_del_enlace`) da AVISO si `python3` es un alias y queda otro intérprete, y FALTA si no queda ninguno.
- **Los subagentes de Pi (S2; `f64ed24`).** El shim marca a todo hijo de `subagent_run` dentro de una instancia que no es `controles`: el writer como antes, y el que no es writer con `<!-- odd-ws:subagente <nombre> -->` en su propia línea antes del primer encabezado, para no tocar las secciones que gentle-pi relee al lanzar un writer acotado. `guard_comandos.py` deja de excluir a Pi de la regla de red.
- **El costo y las lecturas (S3 y S4; `24627e2`).** `rescatar` lee el rollout de Codex y el JSONL de la sesión de Pi; si no puede medir, deja `null` con un aviso, nunca un número equivocado. El parser de los comandos de Codex pasa a `odd_ws/comandos_de_codex.py`, compartido por `rescatar` y `auditar_lecturas`, que audita también `git show <rev>:<ruta>` y `git cat-file -p` como lectura.
- **El doctor y el arranque (S5; `d5bd70c`, `44f78b6` y `3736426`).** Los pares de `plugin-prueba`, `hooks-de-repos` (`config_loader.hooks_de_los_repos` suma `hosts`, con Claude Code por defecto), `agentes-skills` y `agentes-hooks`; `instancia-plugin` sigue solo para Claude Code, porque `codex-plugin` y `pi-plugin` ya lo cubren. En Codex y en Pi, `agentes-skills` no pide la línea `CENTINELA`, que solo lee un agente de Claude Code; `ORIGENES_QUE_GUARDAN` suma `fork`. La regla de TMPDIR a TEMP queda solo en Claude Code: el bash de Pi no define `TMPDIR` y el guard ya lee el valor real.
- **Lo que el CLI no permite (S6; `44f78b6`).** La tabla en `Doc/hooks.md`; las ayudas del doctor sobre el Python en Windows, los hooks de repos y los hooks de un agente dicen la condición de cada CLI.
- **La vista de fallas (`e251b8c`).** La paciencia de `sesiones` (reintenta `PermissionError` 1 s) pasa a `archivos.con_paciencia`, y el reemplazo de la vista la usa.
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas. Cinco verificadores independientes, uno por cada unidad de riesgo. El del lanzador encontró dos bloqueos: el `.cmd` leía el `__target__` del install manager en la página OEM, así que con un perfil no ASCII los guards de Codex quedaban apagados en silencio, y el Python de la Microsoft Store, que es un Python de verdad, se saltaba; el autor eligió distinguirlo. El de la vista de fallas no encontró bloqueos. El de la auditoría de Codex encontró una corrida con un comando que no entiende que salía LIMPIO sin nombrarlo; ahora va a `<nombre>.comandos.json`, como en Claude Code. El de los subagentes de Pi encontró dos: la marca al final de la tarea rompía el writer acotado de gentle-pi, y un `hooks.pi.json` ilegible bloqueaba para siempre a un hijo que no es writer. El del doctor encontró uno menor: en Codex y en Pi pedía la línea `CENTINELA`. Cada uno tuvo una corrección y un rechequeo limitado a sus bloqueos, que los cerró. Después, el Auditor encontró dos pruebas nuevas del lanzador que fallaban en el CI: en macOS, una dejaba en el PATH solo la carpeta de `readlink`, sin la de `sh`; en Windows, otra suponía que `cmd` lee mal un `__target__` en UTF-8, y con la página de códigos del runner lo lee bien (`493ab86`). El lanzador no cambió. Cada commit pasó el pre-commit completo: 82 suites, 83 desde el lanzador y 84 desde la auditoría de Codex.
- **Riesgo:** ítem 5 (el lanzador de los hooks y del pre-commit), ítem 2 (la regla de red en Pi y la auditoría de lecturas, guardas del protocolo ciego), ítem 4 (la vista de fallas entre sesiones) e ítem 3 (los estados y el código de salida del doctor en Codex y en Pi, como se pidió).
- **Seguimientos:** ver [paridad-de-hosts](odd/tasks/paridad-de-hosts.md) y la hoja de ruta: I212 (la marca del subagente de Pi dentro de un bloque de código), I213 (la cobertura de los hooks de repos en Codex y en Pi), I214 (cómo lanza Codex un hook), I215 (`abridor.tests.py` bajo carga), I216 (los comandos de las skills y el pre-commit del repo, sin el alias) e I217 (la auditoría de lecturas de Codex sin depender del clon).

## 0.44.0

**Dos o tres sesiones ya pueden trabajar tickets distintos en la misma instancia sin pisarse el ticket activo, los commits, la revisión del turno ni los avisos; cada ticket se abre en su propia ventana, y una nota escrita con un heredoc ya no frena por lo que dice.**

### Lo que cambia para ti

- **Cada sesión tiene su ticket.** Al arrancar o retomar, una sesión de Claude Code guarda su ticket activo, y lo cambia cuando creas, activas, desactivas o renombras uno con `ticket.py`. Después de `/compact`, el inicio te devuelve el de tu sesión, no el último que se marcó en la instancia, y te avisa si la marca de la instancia cambió. Una sesión que arranca dentro de la carpeta de un ticket lo toma como suyo. La compuerta del commit y `graduar` leen primero el de la sesión, y `ticket.py --activo` te dice cuál es. En Codex y en Pi, que no saben su sesión desde la línea de comandos, todo sigue como antes.
- **Los commits de la instancia no se llevan lo de otra sesión.** `abrir`, el sello de `revisar`, `cerrar`, `graduar` y `paquetes` commitean por ruta y en un solo paso (`git add -- <rutas>` y `git commit -- <rutas>`), sin el `git reset` de antes: lo que otra sesión stageó se queda en el índice. Ante un `index.lock`, esperan a que termine el commit de la otra sesión y reintentan una vez, sin borrarlo; «nada para commitear» es un aviso y no un commit. En Windows PowerShell, que no acepta `&&`, cada paso trae su forma propia.
- **La revisión del fin del turno mira lo de tu sesión.** Con un ticket guardado, el turno revisa la raíz y los árboles que ese ticket nombra con su ruta en «Worktree y rama», así que no te avisa de lo que otra sesión edita en los worktrees de otros tickets. Si cambias de ticket a mitad del turno, el fin suma los árboles del nuevo. Sin ticket, o con uno que no nombra ninguna ruta, mira todo, como antes.
- **Los avisos del inicio saben de las otras sesiones.** El aviso de entregas marca «(en otra sesión)» los tickets que tiene guardados otra sesión viva, una que se usó en las últimas 4 horas, salvo el tuyo, y no te propone confirmarlos. Cada falla de hook anota su sesión, y el inicio te muestra las tuyas y las que no tienen sesión, no las de las otras.
- **`--solapes` ya no te frena por los writers de otra sesión.** Desde una sesión de Claude Code, lo que es solo de otra sesión sale marcado y no cambia el código de salida, y los «sin datos» salen agrupados por sesión, los tuyos primero. Un solape entre un writer tuyo y uno de otra sesión sigue saliendo con 1. Sin `CLAUDE_CODE_SESSION_ID`, o con `--sesion`, todo sigue igual; para revisar el lote de otra sesión con el código de antes, usa `--sesion <id>`.
- **Una ventana por ticket.** `/odd-ws:abrir` escribe `tickets/<carpeta>/<id>.code-workspace` con la carpeta del ticket primero y después sus worktrees, para abrir cada ticket en su ventana de VS Code. `/odd-ws:cerrar` saca el worktree del `.code-workspace` de la raíz, que ya no crece con cada ticket.
- **Cómo trabajar varios tickets a la vez.** La guía está en [Varios tickets a la vez](Doc/tickets.md#varios-tickets-a-la-vez) y en la plantilla del `CLAUDE.md` de la raíz: una sesión por ticket desde su carpeta o su ventana, la raíz para orquestar, dos o tres frentes como mucho, las decisiones en tandas y nunca `claude --worktree` desde la raíz.
- **Una nota escrita con un heredoc ya no frena por lo que dice.** El cuerpo de un heredoc que va a un archivo es texto también cuando la redirección o el `| tee` van después del delimitador (`cat <<'EOF' > nota.md`), y en uno sin comillas cuentan solo sus `$(…)`: `cat <<'EOF' > script.sh⏎git push --force⏎EOF` ahora pasa. Con `&&`, `;` o `||` después del delimitador se sigue leyendo como comando, y un `<<` entre comillas o en un comentario no abre un heredoc. Escribir un script y correrlo en otro comando sigue fuera de lo que ve el guard, igual que un heredoc que va a `sudo -s`, `su` o `ssh` (ver [Qué frenan y qué no](Doc/hooks.md#qué-frenan-y-qué-no)).
- **`GIT_DIR` delante del `git` ya no esquiva los chequeos.** `GIT_DIR=<repo>/.git GIT_WORK_TREE=<repo> git add -A`, también detrás de `env`, cuenta como `--git-dir` y `--work-tree`: pregunta igual que con las opciones, también por los secretos. Si el comando trae además la opción, gana la opción.
- **La compuerta del commit pasa primero (para quien contribuye).** El pre-commit del repo ya no espera detrás de las suites que corren los agentes: de los 8 lugares del cupo de la máquina, las corridas sueltas de `tools/suites.py` usan 7 y dejan uno para `--pre-commit`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `CLAUDE.md` de la raíz («Varios tickets a la vez» y los commits por ruta): `/odd-ws:doctor` te dice que tu copia quedó vieja y te ofrece fusionarla. Los tickets que ya tenías abiertos no traen su `.code-workspace`: créalo a mano o sigue abriéndolos desde su carpeta. Las fallas de hook anotadas antes no tienen sesión, así que le salen a la primera sesión que arranca, como hasta ahora.

### Detalle técnico

- **El ticket por sesión (S1, I166; `a015ddc`, corregido en `f952794`).** `odd_ws/sesiones.py` guarda el ticket en `.claude/estado/sesiones/<session_id>/ticket` con el formato de la marca de la instancia, escritura atómica y un reintento de 1 s (en Windows, `os.replace` con un lector a la vez da `PermissionError`), y poda las sesiones a los 7 días, como `writers/`. Un arranque en la raíz sin marca válida guarda un «ninguno» explícito (`NINGUNO`, solo el salto de línea), para que `ticket_activo` no caiga a la marca de otra sesión; `ticket_guardado` da `None` en los dos casos. `ticket.py` lo guarda al crear, con `--activar` y `--desactivar`, y `--renombrar` lo sigue en cada sesión, de mejor esfuerzo y con un aviso por stderr; `--activo` es nuevo y valida con las reglas del inicio (`ticket_vigente`). Con sesión, `--desactivar` dice en dos líneas qué hizo con cada marca; sin sesión, la salida es la de antes byte a byte. La marca de la instancia solo se cita si nombra un ticket que existe.
- **Los commits por ruta y la ventana del ticket (S2 y S6, I167 e I171; `7e6e148`, corregidos en `7a64b2d`).** Viven en los SKILL.md y sus references, no en Python; renombrar y partir en `backlog-y-alcance`, la siembra, la entrega después del cierre y M5 de memorias también. Si la poda vacía `revision/`, esa ruta va solo en el `git commit --`, que toma los borrados. En PowerShell: `git add -- <rutas>; if ($LASTEXITCODE -eq 0) { git commit -m "…" -- <rutas> }`, con `$LASTEXITCODE` y no `$?`, que en PowerShell 5.1 sale en falso con un aviso de git por stderr. `commits_por_ruta.tests.py` corre cada forma en un repo de prueba, las de PowerShell solo si hay `powershell.exe`. El `.code-workspace` del ticket sigue la convención del de la raíz: con rutas relativas se commitea y con alguna absoluta queda sin rastrear; los commits que agregan la carpeta del ticket lo excluyen con `':!/<ticket>/<id>.code-workspace'`, y la ruta del worktree va absoluta con `/` o relativa calculada desde el ticket.
- **El fin del turno (S3, I168; `0d8e423`, corregido en `39d35a8`).** `_arboles_del_ticket` lee `sesiones.ticket_guardado`, y de «Worktree y rama» toma cada fragmento entre comillas invertidas que es la ruta de una carpeta de un repo de la config (`entregas.fragmentos`, `config_loader.repo_de`), sin correr git. El manifiesto del inicio guarda el `ticket`; si al final es otro, `_sumadas` suma los árboles del nuevo, o todas las carpetas si el nuevo no nombra ninguna. Una foto de antes, sin `ticket`, mira solo lo del inicio. Los dos `fallas.anotar` del turno llevan el `session_id`.
- **Los avisos por sesión (S4, I169; `25785d7`, corregido en `07cb253`).** Una sesión está viva si su carpeta se tocó en las últimas 4 horas (`sesiones.VIDA`, `sesiones.vivas`): al arrancar, retomar o compactar, al cambiar de ticket y en cada inicio de turno del agente principal (`revisar_turno._inicio`). `_en_otras_sesiones` resta el ticket guardado de la sesión propia: si otra sesión viva tiene el mismo, el tuyo sale como antes. Cada falla anota su `session_id` (Claude Code y Codex; `ctx.sessionId` en Pi), y la vista guarda lo visto por sesión bajo el candado, con el formato de antes cuando todo se vio; un inicio sin nada que mostrar no toca el estado. Una falla sin sesión le sale a la primera sesión que arranca.
- **`--solapes` por sesión (S5, I170; `4b494e8`).** Con `verificar_capa.SESION_DEL_HOST` válido y sin `--sesion`, `informe` recibe la sesión propia, y `sale_con_1` cuenta solo los solapes con algún writer de ella y sus «sin datos». Después de `/clear` el id cambia y los writers de antes salen «de otra sesión»: marcados, no callados; `--sesion <id de antes>` devuelve la salida de antes.
- **La guía (S7, I172; `197c789`).** «Varios tickets a la vez» en `Doc/uso.md` y en `plantillas/CLAUDE.md`, que además dice que los commits de la instancia van por ruta en un solo paso.
- **El lugar del pre-commit (S8, I187; `b692371`).** `Cupo` recibe `suelta`: una corrida sin `--pre-commit` prueba de `lugar-0` a `lugar-<cupo-2>` y deja el último para el pre-commit, que prueba todos en el orden de antes. Son los mismos archivos y el mismo candado, así que la máquina nunca pasa de `--cupo`, aun con corredores de una versión anterior; con `--cupo 1` no hay reserva. Una corrida suelta que espera lo dice («los 7 lugares del cupo de la máquina que no son del pre-commit están ocupados»). Lo que la reserva no cubre está en `CONTRIBUTING.md`.
- **Los avisos del Auditor de la `0.43.0` (S9; `281cab1`, corregido en `9e61156` y `03534e5`).** (1) El cuerpo de un heredoc sin comillas se lee como texto salvo sus sustituciones; un `${` dentro de una sustitución la vuelve incierta, y entonces el cuerpo se lee entero, como antes. (2) Después del delimitador solo se aceptan redirecciones, `| tee` o espacios (`SOLO_REDIRECCIONES`), y solo si el `<<` es un operador de verdad: `_es_operador` lo busca con `OPERADOR_DE_HEREDOC`, que salta comillas, también una que se abrió en una línea anterior y cierra después del `<<`, y descarta una línea con un comentario antes (`COMENTARIO_ANTES`); escribir y correr en el mismo comando (`> x.sh && bash x.sh`, `; . x.sh`, `$(cat …)`) sigue bloqueando. (3) `Doc/hooks.md` aclara que la sesión del porqué incluye a sus subagentes. (4) `PasoDeGit.variables` y `_variables_del_repo`, sin distinguir mayúsculas, porque Git para Windows respeta `git_dir=`; solo suman preguntas. (5) Mueren G3, G5, G7, G8, G9, F1 y S2. (6) `hooks-usuario` dice «si su matcher toma la misma herramienta».
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes, mutantes y un diferencial contra la base que solo mostró las diferencias pedidas. Tres verificadores independientes: el de T1 y T2, sin bloqueos, y los de S1, S2 y S6 y de S3, S4 y S9, cada uno con un rechequeo limitado a sus bloqueos. El del segundo pasó; el del tercero encontró una forma de B1 que quedaba (un `<<` dentro de una comilla de varias líneas), y la segunda corrección la cierra con la sonda del verificador. Después, el Auditor encontró el ticket propio marcado «(en otra sesión)» cuando otra sesión viva tenía el mismo (`07cb253`) y `Doc/uso.md` con la versión anterior, y el CI de Windows, con el TEMP en su nombre corto 8.3, cinco pruebas de `revisar_turno` que comparaban las rutas como texto (`efae4ae`). Cada commit pasó el pre-commit completo: 80 suites, 81 y después 82.
- **Riesgo:** ítem 4 (el ticket por sesión, los commits por ruta y la vista de las fallas bajo el candado, entre sesiones a la vez), ítem 5 (la compuerta del commit de este repo), ítem 2 (el guard deja pasar el cuerpo de un heredoc que va a un archivo y pregunta por `GIT_DIR`) e ítem 3 (la plantilla del `CLAUDE.md` de la raíz y el código de salida de `--solapes` con la sesión conocida cambian para las instancias que ya existen, como se pidió).
- **Seguimientos:** ver [varios-tickets-a-la-vez](odd/tasks/varios-tickets-a-la-vez.md) y la hoja de ruta: I207 (el heredoc con una lista después del delimitador), I208 («quizás» en `registro`) e I209 (los cabos de varios tickets a la vez).

## 0.43.0

**Con el perfil `controles` y gentle-ai, odd-ws ya no parte la memoria de tus repos ni frena a los subagentes de gentle-ai, un secreto ya no entra a tus repos de código sin que lo veas, un hook que el CLI corta deja rastro y el porqué deja de repetir lo que escribió el propio agente.**

### Lo que cambia para ti

- **Un secreto ya no entra a tus repos de código sin que lo veas.** Antes de un `git add` o un `git commit` en uno de los repos de tu config, el guard pregunta si entra un `.env`, una clave o una cuenta de servicio de Google con su `private_key`, y te dice cómo dejarlo fuera. Lo que ya está en el stage lo lee del índice, no del disco. El pre-commit de la instancia también frena esa cuenta de servicio cuando la clave no trae encabezado PEM, y una plantilla con un marcador en lugar de la clave (`"private_key": "<PRIVATE_KEY>"`) no frena.
- **En `controles`, la memoria y el acuerdo de cada repo llegan a la instancia.** El `CLAUDE.md` reducido dice dónde vive la memoria de cada repo en engram y cómo guardar ahí desde la instancia, sin el `session_project_mismatch` de antes, y apunta al `CLAUDE.md` (o `AGENTS.md`) de cada repo: ya no hace falta pedirlo en el traspaso. Si engram ya tiene memorias de bugfix de un repo, el bootstrap te propone `/odd-ws:cerrar memorias`, y la descripción de las skills de capa ya no nombra writers.
- **En `controles`, los subagentes de gentle-ai salen a la red sin pregunta.** Un `gh` o un `curl` de un subagente en segundo plano ya no queda frenado por una pregunta que nadie puede contestar. Un push forzado sigue bloqueando.
- **Un hook que el CLI corta ya no pasa en silencio.** Si el CLI corta un hook al vencer su timeout, o el proceso se cae, la próxima corrida o `/odd-ws:doctor` lo anota una vez en `hooks-fallas` como «Corte», y la sesión siguiente te lo cuenta. Un subagente ya no se lleva el aviso de las fallas: la sesión principal lo sigue recibiendo. Las fallas llevan la hora en UTC.
- **El porqué ya no frena una edición en Windows.** Si `git blame` no alcanza en 1,5 s, el porqué lo dice y la edición sigue. Antes podía esperar hasta que el CLI cortaba el hook, y la edición quedaba bloqueada también fuera de las capas.
- **El porqué no repite lo que escribió el propio agente.** Salta los commits de tu rama que todavía no llegaron a `origin/HEAD`, el commit inicial y los que ya citó en la sesión, y no corre cuando lo reemplazado es solo estructura, como una llave de cierre. Sin `origin/HEAD` o sin sesión, esa parte queda como antes. Un merge ya no muestra su lista de conflictos: muestra el commit del lado integrado que tocó el archivo.
- **Un push forzado escondido ya no pasa.** Bloquea dentro de un heredoc que Bash ejecuta, detrás de un heredoc vacío o de dos en la misma línea, en un alias definido en el mismo comando (`git -c alias.p='push -f' p`) y en un mensaje de commit que se pasa a `| parallel` o `| watch`. Un enlace hacia la carpeta temporal con `/bin/ln`, `MKLINK`, `os.symlink` o `New-Item -ItemType SymbolicLink` dentro de `powershell -c` cuenta como escritura de capa. Lo que queda fuera, con su razón, está en «Qué frenan y qué no» de [Hooks](Doc/hooks.md#qué-frenan-y-qué-no).
- **El doctor dice cuál copia de odd-ws es de prueba.** Si el pre-commit y el doctor usan copias distintas, una de prueba y otra instalada, `plugin-root` sale en AVISO, dice cuál es cuál y te pregunta cuál quieres para el pre-commit. Desde una copia de prueba con la instalada habilitada, `plugin-prueba` te explica qué copia carga cada sesión, y `instancia-plugin` ya no dice que la instancia no tiene hooks.
- **El doctor muestra tus hooks de Claude Code.** `hooks-usuario` cuenta por evento los de tu `settings.json` de usuario que también corren en la instancia y nombra los que comparten evento con odd-ws. Con `disableAllHooks: true` te avisa. No toca ese archivo.
- **El doctor mide cuánto tarda en arrancar un hook.** `hooks-arranque` cronometra hasta 3 arranques, en 5 s como mucho, nombra el alias de WindowsApps si `python3` lo es, y avisa si no arranca en ese margen.
- **Las citas de tus docs ven lo que llega por un merge.** El chequeo de citas `ruta:línea` de `/odd-ws:conocimiento` toma la fecha de un archivo que llegó por un merge con la del merge, así que un cambio mergeado después del `verificado:` del doc ya sale como deuda. Una cita abreviada, con `...` o `…` en la ruta (`src/.../x.py:3`), ya no es un FAIL «no existe en ningún repo»: se cuenta aparte, sin comprobar. Lo que llega por un fast-forward sigue sin verse.
- **`/odd-ws:cerrar` vuelve a respetar `"ask_before_commit": true`.** La `0.42.0` había perdido esa excepción en el paso del commit de cierre; con la clave, te pide otra vez un segundo sí antes del commit.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `CLAUDE.md` reducido de `controles` («Los repos de código»): `/odd-ws:doctor` te dice que tu copia quedó vieja y te ofrece reemplazarla o fusionarla. Tus skills de capa no se regeneran: en `controles`, si su descripción dice «La precargan writer-<capa> y revisor-<capa>», cámbiala por «La lee quien edita un archivo de la capa». La primera corrida del chequeo de citas de `/odd-ws:conocimiento` puede listar FAIL de citas que no son relativas a la raíz del repo: escríbelas con la ruta desde la raíz, o abrévialas con `...` si no quieres que se comprueben.

### Detalle técnico

- **El porqué (S11 y S13, I186 e I189; `c496300`).** Un merge en el blame se cambia por `git --literal-pathspecs rev-list -1 --no-merges <merge> --not <primer padre> -- <ruta>`; si da vacío, el merge no sale. Los commits de la rama salen de `git rev-list refs/remotes/origin/HEAD..HEAD --` (sin `origin/HEAD` sale con 128 y no se salta nada), así que también se saltan los de un compañero en una rama compartida que todavía no llegó a la base (A11 del verificador, por la lectura literal de S13). `primera_vez_en_la_sesion(…, sesion=None)` suma el argumento opcional, que el hook llena con el `session_id` del evento, con la marca `primer-toque/<sesion>/aviso.porque-<hash>`; `_solo_estructura` descarta un fragmento de blancos y `{}()[];,` sin correr git. Los topes no cambian. Además, el arreglo del Auditor de la `0.41.0`: la prueba de las rutas de la máquina ya no depende del largo de TMP.
- **El doctor (S10, S12 en su medición y S16, I185, I188 e I193; `6f2f4fa`).** `hooks-usuario` es del host de Claude Code y solo de una instancia; nunca escribe. `hooks-arranque` corre tras `python` hasta 3 procesos que cargan `verificar_capa.py` con `runpy` y sin bytecode, en 5 s: el margen más corto entre `--plazo` y `timeout` de los tres CLI, que una prueba fija sobre los 27 handlers. `plugin-root` con una copia de prueba y otra instalada pasa de FALTA a AVISO, así que el código de salida del doctor en ese caso pasa de 1 a 0; `plugin-prueba` es nuevo e informativo; `instancia-plugin` cambia su texto solo desde una copia de prueba. `skills/doctor/SKILL.md` baja de 17988 a 17979 bytes: la fusión de plantillas pasa a `references/plantillas.md`. `SECURITY.md` no suma filas: `hooks-arranque` corre Python local.
- **`controles` (S1, S4, S5 y S6, I177, I179, I180 e I181; `25cacfe`).** La prueba de engram de la T4: una escritura resuelve el proyecto por el `project` explícito, si no por el `session_id`, y si no por la carpeta (`.engram/config.json`, el remoto `origin` o el nombre de la raíz de git); el `project` de un repo con el `session_id` de otro proyecto da `session_project_mismatch`, y uno desconocido, `unknown_project`. Lo que funciona es `mem_save` con el `project` del repo y sin `session_id`. `CLAUDE.controles.md` suma «Los repos de código» como texto fijo (59 líneas de un tope de 60), un puntero y no un import `@` por repo. `references/engram.md` del bootstrap busca con `mem_search` (`type: bugfix`, `scope: project`, `limit: 1`) por repo, y una prueba en `bootstrap_textos.tests.py` fija la regla. `_skill_de_capa` cambia la descripción con `DESCRIPCION_DE_CAPA_EN_CONTROLES`; en `completo` sale igual.
- **El rastro de los hooks (S8, I183; `c62648a`).** `comun.correr_hook` abre una marca por corrida en `.claude/estado/hooks-en-curso/<id>.json` (`O_EXCL`, sin payload) y la borra en un `finally`; una marca de más de 120 s es un corte. `fallas.recoger_cortes` corre antes de cada marca nueva y en el doctor antes de leer, con un candado de archivo (`msvcrt.locking` o `fcntl.flock`, hasta 2 s): anota cada corte una sola vez y borra su marca solo después. Anexar y recortar el registro también van con el candado. `comun.correr_con_plazo` corre git en un hilo daemon y lo espera el plazo más 0,5 s: en Windows el `git` del PATH es un lanzador, y `subprocess.run(timeout)` esperaba 19,99 s por un plazo de 0,3 s; lo usa `porque._git`, y fuera de las capas el PostToolUse pasó de 37,8 s a 3,0 s. `InicioSesion.id_agente` sale del `agent_id` en Claude Code y Codex, y un subagente usa `fallas.aviso_sin_marcar`. `momento` va en UTC con `Z`, y las líneas de antes se siguen leyendo. Su verificador independiente encontró en paralelo una marca reclamada varias veces (en Windows `os.remove` no es un reclamo exclusivo) y cortes perdidos por un `WinError 5` en el recorte, más líneas perdidas con escritores concurrentes; la corrección los resolvió, con 0 dobles y 0 perdidos en sus sondas.
- **Los secretos y los heredocs (S2 en su parte de código, S7 y S15, I176, I182 e I191; `9f32bb8`).** `secretos.cuenta_de_servicio`: un JSON con `"type": "service_account"` y un `private_key` con cuerpo de clave (un PEM o base64 de 24 o más) cuenta aunque no traiga PEM; un marcador como `<PRIVATE_KEY>` es una plantilla. La usan el guard y el pre-commit de la instancia. El guard engancha después del camino del recibo y reusa sus lectores de `add` y `commit` con un solo `git status --porcelain -z`; tiene a lo sumo la mitad del plazo del hook, lee primero los `.json` y los nombres de credenciales, y si el plazo se corta leyendo, pregunta, dice cuántos archivos quedaron sin revisar y lo anota en `fallas`. Lo stageado se lee del blob del índice (`git diff --cached --raw -z`); `-a` y las rutas explícitas, del disco. `pre_commit.git`, `tamanos` y `Lector` aceptan un `entorno`, y el guard les pasa `entorno_git()`, para que un `GIT_DIR` o un `GIT_INDEX_FILE` heredados (los de un hook de git, o uno exportado) no lean los blobs en otro repo: lo encontró el pre-commit del propio commit, porque el verificador corre las suites fuera de un hook. Suma unos 120 ms a un commit y de 1,0 a 1,4 s a un `git add -A` de 300 archivos. S7: `_subagente_sin_writer` da falso en `controles`. S15, con el criterio de I111: se cierran por irreversibles las formas del heredoc que esconden un comando (un `$(` o una comilla invertida en un cuerpo sin comillas, el cuerpo vacío, dos heredocs en una línea, `<<-`, la línea partida, `<<<`, `$(bash -c …)`), el alias definido en el mismo comando y `| parallel` y `| watch`; por baratas, las formas de `ENLAZA` (`/bin/ln`, `cp -l` con ruta, `MKLINK`, `.exe`, `os.link` y `os.symlink`, `New-Item` en `powershell -c`). Los operadores de heredoc se tokenizan saltando comillas, `$'…'`, `$((…))` y `<<<`, para que el texto inerte entre comillas no se lea como shell. Lo que no pasa el criterio queda en sus pruebas `no_ve` y en «Lo que no ve» de `Doc/hooks.md`. En el fuzz del verificador, de 1728 formas de heredoc ningún comando peligroso pasa (216 en la base).
- **Las citas y `cerrar` (S17, los avisos del Auditor de la `0.42.0`; `e66e300`).** `fechas_en_git` corre `git log --first-parent`. Un segmento `...` o `…` cuenta como «con la ruta abreviada (... o …), sin comprobar», en una cláusula aparte del resumen. El paso 9 del núcleo de `cerrar` dice «sin volver a preguntar salvo `"ask_before_commit": true`» (13231 de 13312 bytes), con una prueba que exige la excepción en cada «sin preguntar» de `cerrar` y sus references. Suma las pruebas que faltaban: una corrida que empieza y termina dentro de otra (`rescatar`), un archivo UTF-16 citado en su última línea y el `icase` del pathspec. La forma `repo:ruta:línea` no es barata y queda como I205.
- **El filtro de guards del roadmap (S15, I111; `6358ff6`), para quien contribuye.** `tools/filtro_de_guards.py` es un paso de `.githooks/pre-commit` del repo: frena el commit si una fila abierta de «Ideas» del `odd/roadmap.md` stageado propone algo de un guard y no dice «uso real», «barato», «irreversible» o «queda abierta: …»; una fila sin sus 6 columnas o un roadmap ilegible frenan con el motivo. Es un script del hook y no una suite, porque un commit que solo toca `odd/` se salta las suites; lee el blob del índice y normaliza CRLF. `plugin/shim/corredores.test.ts` lo reemplaza por un script que sale con 0, y `CONTRIBUTING.md` lo nombra.
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas. Dos verificadores independientes, uno sobre T1, T3, T4 y T5 y otro sobre T2, con un rechequeo limitado a sus bloqueos, que pasó. Los mutantes de las citas, 6 de 6 muertos. Cada commit pasó el pre-commit completo: 79 suites, y 80 desde la del filtro.
- **Riesgo:** ítem 1 (`fallas-de-hooks.jsonl` pasa a UTC y aparece la carpeta `hooks-en-curso`), ítem 2 (el guard y el pre-commit de secretos comparten `cuenta_de_servicio`; verificador independiente sin bloqueos tras la corrección), ítem 3 (la plantilla de `controles`, la descripción de la skill de capa y el estado de `plugin-root` en el caso mixto cambian para las instancias que ya existen, como se pidió) e ítem 4 (el candado serializa anotar y recoger entre hooks en paralelo).
- **Seguimientos:** ver [controles-con-gentle-ai](odd/tasks/controles-con-gentle-ai.md) y la hoja de ruta: R49 con I178, I184, I188 e I202 (los hooks en Windows sin el alias de WindowsApps, prioridad alta) e I204 (graduar una corrección como guard de comandos); I203 (un heredoc que alimenta a un shell y no es el primero del comando), I205 (las citas `repo:ruta:línea`) e I206 (los cabos del chequeo de secretos).

## 0.42.0

**`/odd-ws:cerrar` te dice por dónde va y termina con una línea por resultado, las citas `ruta:línea` de tus docs se comprueban solas, el costo de una revisión se lee en minutos y el espejo del ticket en engram se actualiza por tarea.**

### Lo que cambia para ti

- **`/odd-ws:cerrar` te dice por dónde va.** Mientras arma la propuesta, te avisa en una línea qué está mirando, y la propuesta habla sin jerga. Al final te deja una línea por resultado («SQL-01 → regla pasiva de la capa sql; la carga el próximo ticket»), también con `memorias`. Y antes de decirte que no hay nada para el plugin, repasa la bitácora y la sesión en busca de fricción con odd-ws.
- **Las citas a código se comprueban solas.** `/odd-ws:conocimiento`, y con él el paso del conocimiento de `/odd-ws:cerrar`, revisa las citas `ruta:línea` de tus docs de dominio contra los repos de la config. Un archivo que ya no existe o una línea que pasa del final es un FAIL. Un archivo que cambió en git después del `verificado:` del doc sale como deuda, con las líneas que citabas, para que las releas. Antes, una cita que un cambio de dos líneas ya había corrido no la veía nadie. Un nombre sin carpeta (un `host:puerto`, un símbolo) no se comprueba, y si a la config le falta la ruta local de un repo, el chequeo dice «n/a» y por qué, sin cortar el diagnóstico.
- **El costo de una revisión, en minutos.** Antes de lanzar, `/odd-ws:revisar` te dice cuánto tardaron los revisores la última vez («los revisores tardaron 8 minutos»), sin contar una espera larga como la de un límite de uso, que te nombra aparte. Los tokens siguen en la misma línea, como detalle. Si esa revisión no guardó sus tiempos, te lo dice en vez de inventar la cifra.
- **El espejo del ticket en engram, por tarea.** La plantilla del `CLAUDE.md` de la raíz y `/odd-ws:abrir` dicen que el espejo de un ticket grande en `odd/<id>/tasks` se actualiza al cerrar cada tarea, no en cada edición. En un ticket real hubo 106 `mem_update` y 38 `mem_save` para seguirlo palabra por palabra.
- **El bootstrap no te da por tuyo el repo de otro.** Si `gh` dice que eres otro usuario y los commits recientes son todos del dueño del remoto (el repo personal de un compañero, por ejemplo), el repo ya no sale tuyo: queda sin saber, la propuesta te lo nombra y con un sí a secas queda del equipo. Sin `gh`, los commits deciden como antes.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `CLAUDE.md` de la raíz (la frase del espejo en engram): `/odd-ws:doctor` te dice que tu copia quedó vieja y te ofrece fusionarla.

### Detalle técnico

- **Cerrar (S1 y S5, I147 e I144; `a61a7fd`).** «Di por dónde vas» pide una línea por paso; «Sin jerga» trae el contraejemplo del caso real («el fetch o el molde de vista»); «Qué decir al final» pide una línea por resultado, también en el modo memorias. El canal de motor clasificaba solo lo que el ticket ya traía, y ahora una frase del núcleo manda repasar la bitácora y la sesión antes de proponer «nada de motor». Los ítems 2 a 5 del paso 9 (el commit de cierre) pasaron sin cambios a «El commit de cierre» de `references/entrega.md`, y el núcleo bajó de 13 308 a 13 197 bytes (tope 13 312).
- **Las citas (S2, I139; `60c3a22`).** `chequear_citas`, en Frescura. Las fechas salen de un `git log --name-only` por repo y por lote de pathspecs `:(literal,icase)`, iguales a `git log -1 --format=%cs` por archivo en las 300 rutas de una prueba con 3000 commits; 1550 citas en 10 docs tardan unos 3 s en el nivel 1 entero. Un nombre sin carpeta se comprueba solo si está en la raíz de un repo: en una instancia real, 363 de 455 textos `x:N` entre backticks eran `localhost:9000`, símbolos o archivos sin carpeta.
- **Los minutos (S3, I143; `8b8e5ea`).** `medida_del_costo` suma las claves `segundos` y `espera`, así que `friccion.py` no cambia. Los minutos son la unión de los intervalos `inicio`–`fin` de las corridas; una `pausa_mayor` de 600 s o más (`PAUSA_LARGA`) se descuenta, y en un grupo que se solapa solo la menor y solo si todas la tienen. El `orquestador` no entra, lo que deja fuera de 0,6 a 2,5 minutos por revisión.
- **El espejo (S4, I157; `a5bd845`).** Una frase en `plantillas/CLAUDE.md` y en el paso 8 de `abrir/SKILL.md`, con la prueba en `bootstrap.tests.py`.
- **El repo de otro (el aviso 1 del Auditor de la `0.41.0`; `9e23746`).** En `bootstrap._propiedad`, cuando `gh` responde otro usuario, los commits del dueño dan `own: null` en vez de `true`. El «Detalle técnico» de la `0.41.0` decía que los commits deciden solo si `gh` falta o falla, pero el código también los usaba cuando `gh` daba otro usuario; ahora la SKILL del bootstrap lo dice como es. Suma dos pruebas que fijan lo que ya funcionaba: con varios remotos se lee `origin`, y sin `origin` no se adivina (B13); `reglas_escritas` se corta en 10, en orden (B16).
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas; cada commit pasó las 79 suites.
- **Riesgo:** ítem 3 (la plantilla del `CLAUDE.md` cambia para las instancias que ya existen, como se pidió, y `own` cambia en el caso del aviso del Auditor).
- **Seguimientos:** ver [cerrar-y-conocimiento](odd/tasks/cerrar-y-conocimiento.md) y la hoja de ruta: I195 (los avisos que quedan del Auditor de la `0.41.0`) y los de la T2 (rutas con espacios, un nombre de una subcarpeta citado sin carpeta, las citas del índice y de los `scan`, y los bloques de código).

## 0.41.0

**odd-ws reconoce un proyecto personal y una máquina con gentle-ai desde el primer día: el bootstrap propone tuyos los repos que lo son y el perfil `controles` si ya tienes gentle-ai, la instancia queda entera en LF, el doctor avisa lo que pone en riesgo lo aprendido y los avisos dejan de repetirse.**

### Lo que cambia para ti

- **El bootstrap reconoce tus repos.** Propone tuyo (`own`) un repo cuando el dueño de su remoto es tu usuario de `gh` (leído de la config local de `gh`, sin salir a la red) o cuando todos sus commits recientes son de ese dueño. Si no lo sabe, lo nombra en la propuesta y te dice que con un sí a secas queda del equipo, así que el sí final ya no acepta ese default en silencio.
- **En un repo tuyo, `/odd-ws:revisar` no te pregunta por un líder,** y un cambio chico que no es de ningún ticket (una línea del `.gitignore`) se commitea en la rama donde está el repo, con el diff a la vista y tu sí, nunca con push. El código de verdad sigue yendo por un ticket con su worktree.
- **La propuesta del bootstrap se entiende el primer día.** Habla sin jerga («la revisión más completa», «la tabla de reglas (la matriz)»), «Lo que pide atención» ya no muestra el `settings.json` que dejó la instalación del plugin, y «Lo que sigue» nombra las reglas escritas que vio en tus repos.
- **Con gentle-ai, el bootstrap propone `controles`** y no te muestra lo que ahí no aplica: los tickets, los repos tuyos y el molde. Al terminar, del doctor solo ves lo que pide atención.
- **La instancia queda entera en LF.** En Windows, cada commit de la instancia avisaba que Git iba a cambiar LF por CRLF. El bootstrap ahora deja toda la instancia en LF y el `.gitignore` que crea ignora `.atl/`, el registro de skills de gentle-ai. En una instancia que ya tienes, `/odd-ws:doctor` lo marca en `instancia-eol` y su arreglo lo corrige.
- **El doctor avisa si la instancia no tiene remoto.** Con tickets y sin remoto, `instancia-remoto` sale en AVISO: todo lo aprendido vive en un solo disco, y el `cómo:` te dice cómo subirla a un remoto privado o guardar un `git bundle`. Una instancia recién creada no avisa.
- **El aviso de cobertura deja de repetirse.** Sale entero, con su `cómo:`, una vez por sesión de Claude Code; después, en una línea. Si ya tienes `sin_capa`, su `cómo:` trae solo las extensiones que faltan. Nunca te sugiere dejar sin capa las reglas de seguridad (`.rules`, `.rego`) y, en `controles`, te propone darles una capa propia. `/odd-ws:doctor` lo sigue mostrando entero cada vez.
- **`.kts` va en la capa `kt`.** El bootstrap agrupa también `.gradle` con `.groovy` y `.pyi` con `.py`, y te ofrece sumarlos a la misma capa.
- **El doctor no se contradice sobre la revisión.** En `controles`, un repo con el RDD de gentle-ai apagado sale en AVISO, igual que la instancia.
- **El fin del turno no te hace esperar cuando no hay reglas.** Si ninguna capa tiene reglas ni paquetes, no corre git (en una prueba en `controles` eran hasta 20,7 s por turno), y si la foto del inicio del turno falla o se corta, el doctor lo anota en `hooks-fallas` y el fin del turno te lo dice en una línea.
- **El guard deja pasar dos cosas que frenaba sin razón.** Un `git commit -F -` con su mensaje en un heredoc ya no se toma por un push forzado aunque el mensaje lo nombre, y una escritura por Bash en la carpeta temporal (`$TMPDIR`, `$TMP`, `$TEMP` o una carpeta de `mktemp`) ya no se toma por un archivo de capa. Un push forzado de verdad sigue bloqueado, y si el comando puede cambiar la variable, el guard decide como antes.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `CLAUDE.md` de la raíz (la política de commit de un repo `own`): `/odd-ws:doctor` te dice que tu copia quedó vieja y te ofrece fusionarla. En una instancia de antes, `instancia-eol` sale en AVISO: `--arreglar instancia-eol` suma lo que falta, y si después `git status` muestra como modificados archivos que no tocaste, `git add --renormalize .` y un commit los dejan en LF. Si en `controles` habías sumado `.rules` a `sin_capa`, sácalo de ahí y dale una capa propia.

### Detalle técnico

- **El repo propio (S1, I138; `a099cdc`).** `bootstrap.py --proponer` suma a cada repo `dueno_del_remoto`, `own`, `own_por` y `reglas_escritas`. El dueño es el primer segmento de la ruta de `origin` (https, `ssh://` o `git@host:dueño/repo`), comparado sin mayúsculas con `gh config get -h <host> user`, que se lee una vez por host, solo con un remoto de GitHub y con 10 s de plazo; si `gh` falta o falla, los últimos 50 commits de HEAD tienen que ser todos de ese dueño (nombre, parte local del correo o login de noreply). Si no se sabe, `own` es `null`. `triaje.py` suma `propio` (todos los `--repo` del cambio son `own`) y, en texto, su `bajada:` no pregunta por un líder. La política de commit va a `plantillas/CLAUDE.md` y a la guía del bootstrap. `SECURITY.md` declara la lectura de `gh config get`.
- **La propuesta (S3, I141; `a099cdc`).** La fila de los repos tuyos nombra los que quedan en `null`; el ensayo marca `ya existe .claude/settings.json, igual al que escribe el bootstrap` y la skill lo saca de «Lo que pide atención»; «Lo que sigue» abre la siembra con «Como `<repo>` ya tiene reglas escritas» cuando `reglas_escritas` no está vacío (`CLAUDE.md`/`AGENTS.md`, `CONTRIBUTING*`, `.claude/agents|skills|commands/` y carpetas `gotchas`, `pitfalls` o `lecciones`, hasta 10).
- **`controles` con gentle-ai (S7 a S10; `9b5c5f4`).** La detección del doctor pasa a `chequear_gentle`, que también usa el bootstrap: `--proponer` suma `gentle_ai`. `config_loader.SENSIBLES_A_LA_SEGURIDAD = (".rules", ".rego")` quedan fuera de la línea `sin_capa` de `ayuda_de_cobertura`, con su advertencia, y en `controles` con la propuesta de una capa. `MISMO_LENGUAJE` suma `{.kt, .kts}`, `{.groovy, .gradle}` y `{.py, .pyi}`. `rdd_de_un_repo` da AVISO con `off` en `controles`. El cierre del bootstrap muestra del doctor solo las filas FALTA y AVISO con sus líneas y el resumen. `SECURITY.md` suma `gentle-ai version` en `bootstrap.py --proponer`.
- **La instancia (S2, S5, la mitad del doctor de S4; `e917969`).** `instancia-eol` comprueba con `git check-attr eol` el hook y una sonda sin extensión y, con gentle-ai, `git check-ignore -q .atl/`; su arreglo pone `* text=auto eol=lf` al principio del `.gitattributes`. `instancia-remoto` es nuevo: OK con remoto o sin tickets, AVISO sin remoto y con al menos un ticket, NO APLICA fuera de un repo o si `git remote` falla. `ayuda_de_cobertura` propone solo las extensiones que no están en `sin_capa`. `.atl/` pasa a `odd_ws/capas.py` (`CARPETA_ATL`).
- **El aviso, una vez por sesión (S4, I145).** `verificar_capa.primera_vez_en_la_sesion` lee `CLAUDE_CODE_SESSION_ID` y deja `primer-toque/<sesion>/aviso.capas-cobertura`, con la poda del primer toque (el reinicio de `/compact` solo borra las `principal.*`). La usan `ticket.py --cobertura`, el texto del triaje (no su `--json` ni su modo) y el doctor, que gasta la vez al mostrar el AVISO sin dejar de mostrarlo entero. Sin sesión o con un id inválido, nada cambia.
- **El fin del turno y el guard (S11 a S15; `6844f36`).** `revisar_turno.py` elige al empezar las raíces con reglas o paquetes y las guarda en el manifiesto (`raices`); sin raíces no corre git. La foto del inicio que falla o se corta queda en `fallas-de-hooks.jsonl` una vez, y el fin del turno devuelve `SIN_FOTO`. En `guard_comandos.py`, `FORCE_CORTO` distingue mayúsculas, `_sin_mensajes_de_git` saca el cuerpo de un heredoc de `git commit`/`git tag -F -` solo cuando nada lo vuelve a leer (un `((` antes del `<<` o una barra en un cuerpo sin comillas lo dejan incierto), y una ruta que empieza con una variable temporal o una de `mktemp` asignada una vez se resuelve como temporal. Un verificador independiente corrió 47 formas de push forzado por Bash y PowerShell: mismo bloqueo en la base y ahora.
- **El estudio de dos copias (S6, I148; `39d9fbe`).** [dos-odd-ws-a-la-vez](odd/estudios/dos-odd-ws-a-la-vez.md): los hooks corren la copia de `CLAUDE_PLUGIN_ROOT` y el pre-commit la de `plugin_root` en `workspace.local.json`; con dos `--plugin-dir` del mismo nombre corren solo los hooks del primero y cargan las skills de los dos. La recomendación queda como I193.
- **Lo verificado.** Cada unidad, con RED de sus reglas en la base, pines de lo de antes y un diferencial contra la base que solo mostró las diferencias pedidas; cada commit pasó las 79 suites.
- **Riesgo:** ítem 2 (el guard deja pasar escrituras y commits que antes frenaba; verificador independiente sin bloqueos) e ítem 3 (el texto de `capas-cobertura` y la plantilla del `CLAUDE.md` cambian para las instancias que ya existen, como se pidió).
- **Seguimientos:** ver [proyecto-personal](odd/tasks/proyecto-personal.md) y la hoja de ruta: I191 (los atajos viejos de los guards de la shell), I193 (el doctor y dos copias de odd-ws) e I194 (los cabos sueltos de esta versión).

## 0.40.0

**Si tus repos ya tienen reglas escritas, sembrarlas es una receta de `/odd-ws:abrir`: un explorador te propone cada regla con su archivo y su commit, tú dices en una sola respuesta cuáles siguen vigentes, y al cerrar te propone cómo dejar el `CLAUDE.md` de cada repo.**

### Lo que cambia para ti

- **La siembra tiene receta.** Un ticket de siembra sigue la nueva `abrir/references/siembra.md`, como el de mapa sigue la suya. Un explorador de solo lectura recorre las fuentes de cada repo que pueden traer reglas (sus `CLAUDE.md`, sus gotchas, sus docs de cómo se trabaja y sus propios agentes y skills, nunca el código) y te propone cada regla en una frase, con su ubicación `<repo>:<ruta>@<commit>:<líneas>` en la punta de la rama de integración, la capa que toca y las señales de que es vieja, sin decidir por ti. Antes, sembrar era un párrafo de «Lo que sigue» que cada uno improvisaba.
- **Una sola lista y una sola pregunta.** Todos los candidatos de todos los repos van juntos y numerados, y respondes por número cuáles siguen vigentes y cuáles vienen de una forma de trabajar vieja. Las viejas quedan en la bitácora del ticket con tu porqué y no entran a la matriz, así otra siembra no te las vuelve a proponer. Lo que no sabes queda como pregunta para quien manda en el proyecto, y ese candidato espera la respuesta. En una prueba real, el criterio «cada regla del `CLAUDE.md` a la matriz» metió reglas de una metodología que el usuario ya no seguía.
- **La evidencia de una regla sembrada dice que nadie la midió.** Al graduarla, `/odd-ws:cerrar` la anota en `.claude/reglas/evidencia.md` como «sembrada de `<repo>:<ruta>@<commit>:<líneas>`», y su `origen` en la matriz es la línea de la bitácora del ticket que la anotó. La nueva sección «Una regla sembrada» de `cerrar/references/matriz.md` lo explica.
- **Al cerrar, el `CLAUDE.md` del repo.** La propuesta de `/odd-ws:cerrar` suma, por cada repo sembrado, cómo dejar su `CLAUDE.md` con el texto exacto: quitar o marcar las reglas viejas y, si quieres, cambiar las graduadas por un puntero a la instancia. Nada se escribe en el repo sin tu sí: en un repo del equipo lo aplicas tú, y en uno con `"own": true` el agente lo edita en una rama. Antes, después de graduar, el `CLAUDE.md` del repo seguía diciendo lo viejo.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia, ni el formato de `.claude/reglas/matriz.csv`.

### Detalle técnico

- **La receta (S1, I136).** `abrir/references/siembra.md` es nueva, con la forma de `references/mapa.md`: cuándo va un ticket de siembra, qué se anota al abrirlo (sin worktree y sin Paso 0, porque solo lee), la ubicación de una regla, el brief del explorador, la pregunta a la persona, lo que queda en el ticket, la evidencia y el cierre. `abrir/SKILL.md` solo la apunta, en el paso 7, junto a la del mapa.
  - **La ubicación** es `<repo>:<ruta>@<hash>:<ini>-<fin>`, la forma de `desviaciones.csv`. El hash es la punta de la rama de integración (`git -C <repo> rev-parse --short <base>`), y las líneas se leen en ese commit con `git -C <repo> grep -n -e '' <hash> -- <ruta>`, que numera también las líneas vacías, no en el árbol.
  - **El explorador** es de solo lectura (`git ls-files`, `git rev-parse` y `git grep`), así que vale también en un repo del equipo. Lee solo las fuentes que pueden traer reglas, saca aparte las que ya tienen fila en la matriz o repiten una skill de capa, y marca las señales de que una regla es vieja sin decidir; la fecha del último commit del doc no es una señal.
  - **El `origen` de la fila** no puede ser el archivo del repo: `matriz.py` rechaza un `:` en la ruta, y sin el repo `CLAUDE.md@<hash>:3-5` se lee como el `CLAUDE.md` de la instancia. Por eso cita la línea de la bitácora del ticket que la anotó (`tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>`), una regla por línea, y la ubicación va a la evidencia como «<ID>: sembrada de `<ubicación>`». Las viejas quedan en la bitácora como «descartada: …» con el porqué de la persona y no van a la matriz, porque un `descarte` retira una regla que estuvo viva.
  - **Al cerrar,** la propuesta del paso 4 de `cerrar` suma, por cada repo sembrado, cómo dejar su `CLAUDE.md`. Queda en la bitácora como un pendiente de la entrega y nunca como graduado, porque un doc de un repo no es un destino de `cerrar`.
- **Lo que la apunta.** La sección nueva «Una regla sembrada» de `cerrar/references/matriz.md` (no en `cerrar/SKILL.md`, que no tiene lugar), el párrafo de «Lo que sigue» del bootstrap, `Doc/uso.md` y `Doc/diseno.md`.
- **Las pruebas.** `bootstrap.tests.py` comprueba que el cierre de `completo` propone la siembra con la receta, que `abrir` la apunta, que la receta lleva su ubicación, su pregunta y su cierre (en LF y sin guiones largos) y que el enlace de `cerrar/references/matriz.md` a la receta resuelve. `matriz.tests.py` suma `repo:a.md@abc1234:1-2` a los orígenes rechazados.
- **Las pruebas que faltaban de la `0.39.0` (`0cc9a86`).** Fijan cuatro guardas correctas que el Auditor encontró sin prueba: la nota de renombre vieja de una corrida que murió antes de mover (tres pruebas, porque cada guarda tapa a la otra), el `IGNORECASE` de `_rama_nueva`, el primer toque de los criterios que deja pasar cuando no puede escribir su marca y `enlaces.reescribir`, que no toca una ruta de la máquina. Cada una se vio fallar contra el mutante que quita su guarda.
- **Lo verificado.** Un writer escribió la receta y propuso las ediciones de los archivos que la R40 tocaba antes. Aplicadas sobre la `0.39.0`, coincidieron todos los anclajes; en una copia, `bootstrap` dio 221/221, `matriz` 74/74 y `memorias` 46/46, y cada commit pasó las 79 suites. El Auditor comprobó que las secciones de `cerrar` que cita la receta existen y que el caso nuevo de `matriz.tests.py` mata el mutante que deja pasar el `:`.
- **Seguimientos:** ver [siembra](odd/tasks/siembra.md) y la hoja de ruta:
  - `abrir/SKILL.md` sigue arriba de lo que vuelve después de una compactación (unos 21,7 KB);
  - I192: al renombrar un ticket, los enlaces de los `.md` que no son su `CLAUDE.md` quedan rotos, y quedan detalles menores del renombre.

## 0.39.0

**Abrir un ticket te muestra antes del código lo que tu proyecto pide y te pide un sí aparte por cada cosa que decidió el agente; además, un ticket puede ir al backlog, cambiar de nombre o partirse sin arreglos a mano, el worktree arranca con tu `.env` y el estado del ticket se mueve solo.**

### Lo que cambia para ti

- **Lo que decidió el agente pide su propio sí.** Al abrir un ticket, `/odd-ws:abrir` te muestra los criterios de aceptación antes de commitearlos, y marca con `(derivado: <de dónde sale>)` los que no salen tal cual de tu pedido. En el borrador, bajo «Lo que decidí yo», van esos criterios y lo que el agente interpretó del alcance, y cada punto te pide su propio sí: un «sí» suelto al borrador no los aprueba, y el que no lo tiene sale del ticket o queda como pregunta. Lo que apruebas queda en «Decisiones» con tus palabras. El `CLAUDE.md` de la raíz pide lo mismo para un diseño. Antes, en uso real, se commitearon criterios que nadie vio, y un diseño con cuatro decisiones del agente se aprobó con un solo «Si».
- **Lo que tus criterios piden antes del código, al abrir el ticket.** Si tu skill de criterios (`.claude/skills/criterios/SKILL.md`) tiene reglas entre `<!-- antes-del-codigo -->` y `<!-- /antes-del-codigo -->`, como «la decisión, anotada en el ticket antes del código», `/odd-ws:abrir` escribe una línea pendiente por regla en «Decisiones» (`- pendiente — <la regla> — antes de escribir código`), para decidirla contigo antes de tocar el código. Los revisores no toman esas líneas como ya decididas. Sin ese bloque, no cambia nada.
- **Lo que tus criterios piden antes del código llega antes de la primera edición.** Las reglas que escribas en el bloque nuevo `<!-- antes-del-codigo -->` de `.claude/skills/criterios/SKILL.md` (por ejemplo, que un cambio en las reglas de seguridad lleve su decisión anotada en el ticket) frenan una vez la primera edición de cada sesión y de cada agente en un archivo de tus repos, tenga capa o no, y se le muestran al agente; el reintento pasa. Un archivo de la instancia, como el ticket, no la frena, aunque la instancia viva dentro de uno de tus repos. Antes llegaban recién en la revisión: en la prueba, el agente editó un archivo de reglas de seguridad 37 s después de que eligieras, y la revisión marcó como CRITICAL una decisión que ya no se podía tomar antes del código. Sin el bloque, o con el bloque vacío, no cambia nada.
- **El backlog.** Un ticket que no se trabaja ahora queda en `nuevo`, no se marca como el ticket activo y no tiene worktree hasta que lo retomas. Al retomarlo, `/odd-ws:abrir` te muestra su objetivo y su fuente y te pregunta si siguen valiendo antes de leer nada. Antes, cada ticket nuevo quedaba como el activo, y al retomar uno viejo el agente arrancaba leyendo una fuente que ya no valía.
- **Si el alcance cambia.** Puedes renombrar un ticket (otro slug) o partir una porción en un ticket nuevo de backlog, con un ensayo antes y tu sí. Al renombrar, la carpeta se mueve con lo que la sigue: la marca del ticket activo, el aviso de lo que quedó sin subir y los enlaces de los otros tickets. Al partir, te da los dos enlaces recíprocos para escribir en cada ticket. La rama la renombras tú, con el `git branch -m` que te pasa. Si un renombre queda a medias, la salida lista lo que falta con `pendiente:`, y correr lo mismo otra vez lo retoma.
- **El worktree arranca con tu `.env`.** Con `repos.<repo>.local_files` en `workspace.config.json` (por ejemplo, `[".env"]`), `/odd-ws:abrir` te propone enlazar esos archivos al worktree nuevo, después de comprobar que git los ignora ahí; copiarlos, solo si lo eliges. Muestra solo los nombres, nunca el contenido. En un repo del equipo el comando lo corres tú, y en uno con `"own": true`, el agente. En Windows el enlace va por PowerShell, porque `ln -s` de Git Bash copia el archivo sin avisar. Antes, una suite del worktree falló con `auth/invalid-api-key` porque le faltaba el `.env`, y cada corrida tomaba el del árbol principal.
- **El estado del ticket se mueve.** El ticket que abres queda `en progreso` (uno de backlog, `nuevo`). `/odd-ws:revisar` lo pasa a `en revisión` solo si el cambio va a un líder o a un PR, y `/odd-ws:cerrar` te lo propone con la misma condición. Antes, un ticket commiteado, sellado y desplegado seguía en `nuevo`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla del `CLAUDE.md` de la raíz: `/odd-ws:doctor` te dice que tu copia quedó vieja y te ofrece fusionarla. También suma el bloque `antes-del-codigo` a la plantilla de `criterios`, que el doctor no sigue: si lo quieres, cópialo a mano, como dice [Doc/actualizar.md](Doc/actualizar.md). El nombre de capa `antes-del-codigo` queda reservado: si tu config tiene una capa con ese nombre, deja de cargar, y el ítem `config` del doctor te manda a los pasos para renombrarla. `local_files` es opcional: sin la clave no cambia nada, y si está mal escrita, `/odd-ws:doctor` lo dice en el ítem `config`.

### Detalle técnico

- **Lo que los criterios piden antes del código (S1, I137).** Un bloque marcado en la skill de criterios, entre `<!-- antes-del-codigo -->` y `<!-- /antes-del-codigo -->`, distinto de la marca de los no negociables. El paso 7 de `abrir` lo lee y escribe una línea `- pendiente — <regla> — antes de escribir código` por regla; `revisar/references/prompt.md` deja fuera de «Ya decidido» las líneas que empiezan con `- pendiente —`, para que no lleguen a los revisores como decididas. Sin el bloque, calla: la plantilla de criterios no tiene huella y las instancias que ya existen no lo traen.
  - **El primer toque de los criterios.** `verificar_capa._antes_del_codigo_de_una`, en el `PreToolUse` de una edición, frena una vez por sesión y agente la primera edición de un archivo de una capa (el taller incluido) o de un repo declarado, con el bloque como texto, hasta 4000 bytes cortados por líneas enteras (`TOPE_DEL_ANTES_DEL_CODIGO`). Corre después del primer toque de la capa y aislado, con su marca `<agente>.antes-del-codigo`; un agente que precarga `criterios` en Claude Code no lo recibe. Calla sin la skill, sin el bloque, con el bloque vacío o sin cierre, en lecturas, en `MultiEdit`, fuera de los repos y en un archivo de la instancia sin capa, también cuando un repo declarado contiene la instancia (`_contiene`, `_de_la_instancia`): ahí siguen disparando el taller, un worktree dentro de la instancia y los demás archivos del repo.
  - **Frena, no da contexto.** En los tres adaptadores, antes de editar solo se puede frenar o preguntar: el contexto llega después de escribir, que es justo el incidente de I137, y preguntar pasaría la decisión al usuario en cada sesión.
  - **Las piezas.** `odd_ws/capas.py` suma `MARCA_ANTES_ABRE`, `MARCA_ANTES_CIERRA` y `partir_bloque` con las marcas como parámetro (por defecto, las de los no negociables, así que `matriz.py` no cambia). `plantillas/criterios.md` trae `## Antes del código` con el bloque vacío, a propósito: un ejemplo dentro se mostraría como regla. `config_loader._capas` reserva el nombre de capa `antes-del-codigo` con `CapaReservada`, como `sin-capa`, porque compartiría la marca. La prueba de S1 usa las constantes de `capas.py` en vez de las marcas escritas a mano.
- **Lo que decide el agente (S2, I152).** `abrir/SKILL.md`: el criterio derivado lleva `(derivado: …)` y va a «Lo que decidí yo» en el paso 8; cada punto pide su sí, se escribe exactamente lo que se mostró, y lo aprobado queda en «Decisiones» como `- <fecha> — <el punto> — «<lo que dijo el usuario>»`. `plantillas/CLAUDE.md` lo repite en los pasos 2 y 3 del ciclo; `plantillas/ticket.md` no cambia. El barrido de tuteo de `registro.tests.py` acepta una forma en é o í seguida de «yo», porque «Lo que decidí yo» es la etiqueta exacta.
- **El backlog y el alcance (S3, I153).** `ticket.py` suma tres formas, todas con `--ensayo`:
  - **`<id> <slug> --backlog`** crea el ticket sin marcarlo activo e imprime `backlog: no queda como ticket activo`.
  - **`--renombrar <id> <slug>`** mueve la carpeta sin correr git; después corrige `ticket-activo`, reindexa `entregas.json` (`entregas.renombrar`) y reescribe los enlaces relativos de los otros tickets (`enlaces.reescribir`), con `\` como separador y conservando el que escribió el usuario. Imprime el `git branch -m` en una línea `rama:`. Antes de mover anota `.claude/estado/renombre-pendiente.json`: si algo falla después de mover, lista los pasos `pendiente: …` y la misma corrida retoma lo que falta, porque cada paso mira el estado antes de actuar; mientras uno está a medias, otro renombre se rechaza. Un movimiento fallido borra las carpetas que creó para el registro.
  - **`--partir <id> <id-nuevo> <slug>`** crea el ticket nuevo como de backlog e imprime las dos líneas `enlace para <ticket>/CLAUDE.md: …`, que la skill escribe con el sí.
  - **El id:** `--renombrar` y `--partir` aceptan una sola carpeta que empieza con `<id>-`, sin distinguir mayúsculas, y con dos o más rechazan, como `--activar`. Un id largo (`T-1-2`) y un slug que empieza con un número (`50-2-factor`) tienen la misma forma de carpeta y la herramienta crea las dos, así que en ese caso el ensayo avisa «también se lee como la carpeta de un id más largo».
  - **La skill:** `abrir/references/backlog-y-alcance.md` lleva abrir y retomar un ticket del backlog, renombrar y partir; después del `git branch -m`, la skill corrige la rama en «Worktree y rama».
- **Los archivos locales (S4, I154).** `repos.<repo>.local_files`, una clave opcional que se valida al leerla (`config_loader.archivos_locales`), sin subir `schema_version`: rutas relativas al repo con `/`, sin `..`, sin `.` ni `./`, sin caracteres de control y sin rutas de la máquina; solo nombres, nunca contenidos. El doctor la valida en el ítem `config`, y el bootstrap, en la spec. `abrir/references/archivos-locales.md` lleva los comandos de enlace y de copia, que comprueban que el original existe, que `git check-ignore -q` da 0 en el worktree y que el destino no existe; se corrieron de verdad en bash y en PowerShell.
- **El `Estado` (S5, I142).** `abrir` escribe `en progreso` (o `nuevo` en el backlog); `revisar/references/recibo.md` lo pasa a `en revisión` después del sello, solo si el cambio va a un líder o a un PR, y fuera del commit del sello; `cerrar/references/entrega.md` lo propone en el paso 4 con la misma condición. El texto va en las referencias porque `revisar/SKILL.md` y `cerrar/SKILL.md` están casi en su tope de bytes.
- **Lo verificado.** Un verificador independiente revisó el código de `ticket.py` y de `local_files`: pasaron `--backlog`, `--partir`, `local_files` y todos los comandos que ya existían, y encontró dos bloqueos en `--renombrar` (un renombre que fallaba después de mover quedaba a medias sin decir qué faltaba ni dejar retomarlo, y en Windows un enlace con barra invertida quedaba reescrito pero roto). Los dos se corrigieron, con sus avisos, y el rechequeo los dio por cerrados. Los dos avisos nuevos que trajo la corrección (el filtro del id rechazaba tickets que la herramienta sí crea) se arreglaron antes del commit y los revisa el auditor de la versión. El texto de las skills tuvo su RED en las cinco reglas antes de escribirse, y después 72/72 suites. El primer toque de los criterios tuvo su RED en 9 pruebas nuevas, y 11 de 11 mutantes mueren; contra `3407035`, sin el bloque, 75 de 75 eventos de Claude Code, Codex y Pi salen iguales byte a byte, y con el bloque cambian los 10 esperados. Otro verificador independiente encontró un bloqueo: con la instancia dentro del repo de código, cada archivo de la instancia contaba como del repo, así que `abrir` no podía escribir el ticket sin que le pidieran una decisión anotada en él. Se corrigió, junto con el nombre reservado, y el rechequeo lo dio por cerrado: sin el bloque, vacío o mal formado, 1188 de 1188 eventos iguales a la base en salida y marcas, en los dos layouts.
- **Seguimientos:** ver [abrir-un-ticket](odd/tasks/abrir-un-ticket.md):
  - `abrir/SKILL.md` pasó de 17,7 a 21,6 KB, más de lo que vuelve después de una compactación;
  - `--renombrar` no toca el `CLAUDE.md` de la raíz ni el `.code-workspace`: la skill los busca y los corrige con el sí;
  - un `CLAUDE.md` de ticket que es un enlace simbólico se reescribe a través del enlace, que puede apuntar fuera de la instancia: falta decidir si se salta con un aviso;
  - los enlaces dentro de bloques de código o con título, y renombrar desde una sesión abierta dentro del ticket;
  - en Windows, una capa `Antes-Del-Codigo` o con un espacio al final choca igual con la marca, porque NTFS no distingue mayúsculas y saca los espacios finales (`sin-capa` tiene el mismo hueco desde antes);
  - el primer toque de los criterios no corre en un `MultiEdit` ni en una escritura por la shell, como el de la capa; un bloque sin cierre calla sin aviso; un bloque con solo un comentario HTML dispara; con la skill ilegible, cada edición anota otra falla, y un directorio en lugar de la skill calla sin anotarla.

## 0.38.0

**Antes de dejar una regla como texto que el agente lee, `/odd-ws:cerrar` busca en tu repo lo que la haría comprobable y te pregunta, y el README y la página prometen lo que pasa: una corrección se vuelve una regla de tu repo, y un chequeo cuando algo del repo la hace comprobable.**

### Lo que cambia para ti

- **Al cerrar, una regla puede volverse chequeo aunque un archivo no diga si le aplica.** Antes, una regla como «las vistas de reporte nunca muestran inactivos» quedaba como una regla que el agente lee antes de escribir, sin chequeo, porque nada en el archivo dice si una vista es de reporte; y `/odd-ws:cerrar` no preguntaba si tu repo tenía algo que sí lo dijera. Ahora busca una señal: una carpeta (`vistas/`), un prefijo del nombre (`v_`) o un patrón del contenido. La cuenta en tu código (cuántos archivos caen en ella, cuántos cumplen hoy y un archivo donde aparece el patrón) y te pregunta una sola vez por todas las reglas del cierre, «números, o "ninguno"». Por ejemplo: «SQL-01: ¿toda vista nueva de `vistas/` es de reporte? Hoy cumplen 2 de 2 (caso positivo: `vistas/v_ventas.sql`)».
  - **Con tu sí,** la regla es un chequeo que corre en los archivos de esa señal y se calibra como cualquier otro. Su mensaje nombra la convención que asume («SQL-01 asume que toda vista de `vistas/` es de reporte»), así que, si alguien pone en `vistas/` una vista que no es de reporte, lo ves en el bloqueo.
  - **Una señal que es solo un indicio no alcanza.** Si la señal mide el archivo y no lo que dice la regla (por ejemplo, «el archivo abre una transacción» por «la escritura va dentro de la transacción»), la regla se prueba también con el caso que la evade, y si la calibración no lo atrapa, queda como regla que el agente lee.
  - **Sin señal, o con «ninguno»,** la regla queda como antes, y su motivo anota lo que se buscó, para no volver a preguntártelo en el cierre siguiente. Una señal con 0 archivos no prueba nada y no se propone.
  - **No pasa con la mayoría de las reglas.** En las dos instancias medidas para esta versión, de 14 reglas que quedaron como texto por este motivo, una se volvió chequeo entera con una carpeta y dos tenían una parte comprobable.
- **El README y la página dicen lo que pasa.** Prometían que lo que le corriges al agente se vuelve un chequeo que corre solo. Ahora dicen: «una regla de tu repo: un chequeo que corre solo cuando algo del repo la hace comprobable (una carpeta, un nombre, un patrón); si no, una regla que el agente lee antes de escribir». La descripción del plugin que ves en `/plugin` y en el marketplace dice lo mismo. La sección «La corrección se vuelve chequeo» del README pasa a llamarse «La corrección se vuelve regla», así que un enlace al título viejo ya no llega a ella.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia, ni el formato de `.claude/reglas/matriz.csv`.

### Detalle técnico

- **El conteo (S1, I158).** `senales.py CAPA CORPUS (--carpeta RUTA | --prefijo PREFIJO | --patron REGEX) (--exige REGEX | --prohibe REGEX) [--raiz RAIZ]`, de solo lectura, cuenta los archivos de la capa que caen en el alcance de la señal, cuántos cumplen la premisa y cuántos no (con uno de ejemplo), y nombra un caso positivo. El conteo lo hace un script y no el modelo (I129).
  - **El corpus es el de la calibración:** reusa `reglas._el_corpus` y `reglas.ctx_de`, así que respeta el `.gitignore`, deja fuera los enlaces y ve las rutas como las ve una regla; las líneas «quedan fuera» son las de `reglas.py --calibrar --detalle`.
  - **Los patrones** son expresiones regulares de Python con `re.MULTILINE`. `--carpeta` vale en cualquier nivel, como `(^|/)RUTA/`; `--prefijo` mira el comienzo del nombre; `--prohibe` es para las reglas de «nunca».
  - **Sale** con 0 si contó archivos y hay un caso positivo; con 1 si el conteo no prueba nada (0 archivos en el alcance, o una premisa que no aparece en ningún archivo); y con 2 por un error de uso o de entorno, sin nada por stdout.
  - **Un script aparte** y no un modo más de `reglas.py`, que ya tiene un grupo de modos excluyentes: `reglas.py` no cambia, y su diferencial contra `b45e8e3` es idéntico.
- **El texto de `cerrar`.** `references/matriz.md` suma «Antes de `(a)`, una señal que la haga medible»: la búsqueda, el comando, la pregunta en una sola lista numerada (como la de lo quitado), la fila `chequeo` con su alcance y su `sembrado` dentro de él, el segundo sembrado de un indicio y el `motivo` de lo que se buscó. El paso 4 de `SKILL.md` la lee «antes de armarlas o de dejar una pasiva» (13 308 bytes de 13 311). Docs: «Una regla medible» en `Doc/diseno.md`, y un ítem en `Doc/capas-y-reglas.md` y en `Doc/uso.md`.
- **El estudio.** [regla-medible](odd/estudios/regla-medible.md) midió dos instancias: de 14 filas `(a)`, una se vuelve chequeo entera con una carpeta que el usuario confirma (SQL-01), dos tienen una parte medible, dos piden un AST o una convención nueva y nueve no tienen señal. Quedó descartada una heurística como reemplazo de la señal: en los datos, dos calibraban limpio sin medir la premisa. Fuera de esta versión: el atributo `alcance` en `REGLAS`, que pide decidir antes si una regla con 0 archivos en su alcance puede bloquear.
- **La promesa (S2).** El README cambia el lema, el título y el texto de «La corrección se vuelve regla» (nada fuera de `odd/` enlazaba al ancla vieja), la fila «Regla» del glosario y la de odd-ws en la tabla con gentle-ai y engram. La descripción del plugin en `.claude-plugin/marketplace.json` y en los dos `plugin.json` dice lo mismo. La página cambia lo mismo en su descripción, sus tarjetas para redes, el lema, la tarjeta «En tu repo», el principio y el glosario. El ejemplo de la portada sigue siendo SQL-01.
- **Lo verificado.** `senales.tests.py`: RED 0/17, después 15/17 (faltaba el texto de `matriz.md`) y GREEN 17/17; en el pre-commit, las 79 suites en verde. Con Python 3.12, el del CI, `senales.tests.py` 17/17 y `memorias.tests.py` 46/46.
- **De paso:** el mensaje del chequeo de la entrega en `tools/entrega.py` pasa a tú («Escribe la sección…»).
- **Seguimientos:** ver [regla-medible](odd/tasks/regla-medible.md):
  - el GIF y el banner de la portada todavía muestran el cierre de antes: los regraba la sesión del video, con `/odd-ws:cerrar` preguntando por `vistas/` y el sí, y con ellos cambian su texto alternativo y el pie del GIF;
  - el estudio no verificó que el agente encuentre las señales solo en un cierre normal: lo mide el rodaje de la demo (§8 del estudio).

## 0.37.0

**Con la máquina cargada, odd-ws ya no deja pasar en silencio lo que tenía que cuidar ni frena toda escritura: un commit con un recibo abierto pregunta, la revisión de la capa te avisa cuando git no alcanza, los hooks deciden con su propio plazo en los tres CLI y, después de compactar, el resumen del ticket ya no llega cortado antes de las Tareas.**

### Lo que cambia para ti

- **Un commit con un recibo abierto ya no pasa sin comprobar.** Si la máquina está tan cargada que el guard no alcanza a comparar el commit con lo que revisó `/odd-ws:revisar` dentro de su plazo, y algún ticket tiene un recibo abierto, el commit pregunta: «git commit con un recibo abierto de <ticket>: no se pudo comprobar dentro del plazo si lo que entra es lo que se revisó». Antes lo dejaba pasar sin decir nada. En Codex, y en Pi sin pantalla, la pregunta es un bloqueo, como toda pregunta del guard: vuelve a correr el commit cuando la máquina esté menos cargada. Sin recibo abierto, o con todos sellados, deja pasar como antes, y en un repo protegido sigue la pregunta de siempre. Como no alcanzó a leer el commit, bajo carga puede preguntar de más: un commit en otro repo o en la raíz de la instancia, uno con `--dry-run`, o un comando que solo nombra `git` y `commit`. La falla queda anotada: la sesión siguiente te la cuenta y `/odd-ws:doctor` la muestra.
- **Con la máquina cargada, el CLI ya no frena toda escritura.** Los hooks que deciden en 8 s tenían un timeout de 10 s. Con la máquina cargada, Python tardó 2,8 s solo en arrancar y un hook llegó a 13 s: Claude Code cortaba el hook y, como los de odd-ws frenan si fallan, bloqueaba cada escritura, también fuera de las capas («timed out; blocking because onFailure is "block"»), y en Pi el shim frenaba la herramienta. Ahora llevan 30 s en Claude Code, Codex y Pi, y el hook decide con su propio plazo de 8 s. Si a un hook se le vence ese plazo, aplica la regla que ya tenía para ese caso, en vez de que el CLI lo corte.
- **Cuando git no alcanza después de editar, te enteras.** Si git no termina a tiempo de revisar las reglas de la capa sobre el archivo que se editó, el agente recibe «verificar-capa: no se pudo revisar <archivo>: git no terminó a tiempo», junto al porqué de esas líneas si lo hay. Antes la revisión se saltaba sin decir nada. La edición no se bloquea, porque ya quedó escrita, y la falla queda anotada.
- **La pausa de una desviación conocida pregunta aunque git no alcance.** Si git no termina a tiempo de leer las líneas de una desviación conocida, el hook pregunta antes de editar ese archivo («no se pudo comprobar si esta edición de <archivo> toca una desviación conocida…»), con cada desviación que no pudo leer y dónde estaba cuando se anotó. Antes dejaba editar sin preguntar. En Codex, y en Pi sin pantalla, eso bloquea la edición.
- **Después de compactar, el resumen del ticket ya no llega cortado antes de las Tareas.** Con un ticket grande, Claude Code recibía una vista previa de 2 KB («Output too large… Preview (first 2KB)») que se cortaba antes de las Tareas y los Seguimientos. Ahora todo lo que suma el inicio de la sesión entra en el tope que el CLI acepta: si el resumen no entra entero, van primero la nota de estado y las Tareas, después lo que quepa, y el cierre nombra lo que quedó afuera y el archivo donde sigue. Un ticket que ya entraba sale igual que antes.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia.

### Detalle técnico

- **La compuerta del commit bajo carga (S1, P17).** El plazo vencido pasaba por dos caminos: el `vencido` que `guard_comandos.decidir` ignoraba en un repo sin proteger y el `except _SinTiempo` de afuera. Los dos llaman ahora a `_sin_plazo_con_recibo`, que lee los recibos abiertos solo de archivos (`recibo.recibos_abiertos` sobre `entregas.activos`, sin git ni plazo: de 16 a 56 ms), pregunta con su mensaje y anota la falla con `fallas.anotar`. En un repo protegido no cambia nada. Contra la base, en una matriz de 1500 casos, 972 salen iguales y 528 pasan de «deja pasar callado» a «pregunta»; ninguno pasa de preguntar a dejar pasar, y con el plazo normal no cambia nada. En la base, 164 de 205 puntos de vencimiento natural dejaban pasar el commit; ahora, ninguno.
- **Los timeouts (S2, P15, y S6, P19).** Los hooks de `--plazo 8` pasan de 10 a 30 s de timeout: 7 en `hooks/hooks.pi.json`, 6 en `hooks/hooks.json` y 5 en `hooks/hooks.codex.json`, con el mismo `onFailure`. El plazo sigue en 8 s, así que el hook decide a la misma hora que antes. `capacidades.tests.py` exige el mismo script, el mismo `--plazo` y el mismo timeout en los tres archivos (`paridad_con_pi`), un timeout de 30 s en cada hook de `--plazo 8`, y que el plazo quede 2 s o más debajo del timeout (P6).
- **El riesgo de los 30 s, medido en los dos guards.** Con la máquina cargada, los guards de 8 s ahora deciden con su propio plazo en vez de que el CLI los corte y bloquee, y la regla de un guard ante su plazo vencido es dejar pasar: la capa 1 de `guard_comandos` y `writer_guard` fallan abiertas («Fallas» en «Guard de comandos», y «Writers: el guard», en `Doc/diseno.md`). Dos mediciones independientes dan que el caso no es realista:
  - la capa 1 de `guard_comandos` decide un `push --force`, un `rm -rf` o un `reset --hard` en 1 a 32 ms aun con la CPU al 100 %: el único caso en que el cambio deja pasar lo que la base bloqueaba pide un arranque de 2 s o más y además un atasco de 8 s o más dentro de un paso de milisegundos;
  - `writer_guard` decide los bloqueos realistas de un writer (su git de escritura y su escritura por shell en una zona) en 5 a 45 ms con la CPU al 100 %, y su camino de `Edit` no consulta el plazo. Emulando el CLI contra la base, con el mismo `writer_guard.py`, un atasco de 7,5 s o menos no cambia nada; desde 8,5 s dentro de un paso de milisegundos, y con el proceso pasando los 10 s, deja pasar lo que la base mataba (un `git commit`, una redirección a un `.sql`). El plazo es unas 180 veces lo que tarda en decidir los casos normales.
- **Los topes internos (S3, P16).** Un `TimeoutExpired` del git de 5 s en `verificar_capa._despues_de_editar_una` ya no calla el chequeo: anota la falla y devuelve un `Contexto` con `SIN_REVISAR` junto al porqué, con el nombre del repo sacado de la config sin git (`_nombre_sin_git`). La pausa (`porque.pausa`) falla cerrada: pregunta con `porque.SIN_COMPROBAR` y una fila por desviación sin leer, después de las que sí se leyeron y la edición toca. `porque.lineas_de_la_desviacion`, la que usa `reglas`, sigue dando `None` ante un timeout. El tope de las entregas (4 s) ya avisaba y no cambió.
- **El tope del inicio (S5, P18).** `TOPE_DEL_INICIO = 9000` bytes de UTF-8 (`_medida`) para todo lo que suma `SessionStart`, en lugar de los 12000 caracteres del resumen solo. La fuente: Claude Code corta cada `additionalContext` y el stdout plano de un hook en 10 000 caracteres y deja una vista previa de 2000 sin pedir que se lea el archivo ([hooks](https://code.claude.com/docs/en/hooks)); Codex corta en 2500 tokens por handler, contados como bytes de UTF-8 sobre 4 (`codex-rs/hooks/src/output_spill.rs`); Pi no documenta tope y lleva el mismo. Los avisos van antes y enteros, y el ticket usa lo que queda. El recorte pone primero la cabecera (con `Estado` y `Nota de estado`) y `## Tareas`, cortadas por línea con `[...]` solo si no entran; después `## Seguimientos`, `## Objetivo`, `## Specs` y la Bitácora reciente, cada una entera o afuera. Sin lugar para el recorte, sale una línea que manda al archivo (`SIN_LUGAR_PARA_EL_TICKET`); si los avisos solos pasan el tope, el texto se corta con `CORTE_DEL_INICIO`. Contra `65ee784`, en Claude Code y Codex, con `startup` y `compact`: los tickets chico, mediano y con enlaces rotos salen iguales; el grande pasa de 11 795 a 5750 bytes, y uno con una tabla de Tareas enorme, de 12 382 a 8932.
- **El pre-commit del repo (S4, I159), para quien contribuye.** `tools/suites.py` corre las suites en paralelo, cada una en su proceso: 6 a la vez por defecto (`ODD_WS_HILOS`; `=1` las corre en serie), con un cupo de 8 en toda la máquina por candados de archivo en `%TEMP%/odd-ws-cupo-de-suites` (un runner dentro de una suite no pide otro lugar), un plazo de 1800 s por suite que mata su árbol entero, las más largas primero (duraciones en `<git-common-dir>/odd-ws/suites.json`) y el resumen en el orden de `git ls-files`. `.githooks/pre-commit` cambia sus bucles por `tools/suites.py --pre-commit`, con el mismo contrato: corre todas, las mismas líneas «suite en rojo…», el stderr de una roja y nunca su stdout, y exit 1 ante cualquier roja. Un commit con todo lo stageado bajo `odd/` salta las suites (`--no-renames`), y `tools/suites.tests.py` falla si una suite empieza a leer el `odd/` del repo. Un `--amend` que solo stagea `odd/` también las salta: el control de ese caso, y del reloj, es el CI, que sigue en serie (documentado en `CONTRIBUTING.md`). En Windows: 11 min 59 s en una corrida suelta y 10 min 22 s en un commit real, contra unos 56 min de a una con la máquina cargada.
- **Las señales del corredor (T7 y T8).** SIGINT, SIGTERM y SIGHUP pasan por un solo handler que solo anota la primera señal; el bucle principal, que espera con `wait(..., timeout=0.5)`, la mira en cada vuelta, mata el grupo de cada suite que corre y las que arrancan después del corte, y cierra el pool con `cancel_futures=True` fuera de los locks del executor. Sale con 128 más la señal y dice «suites: se cortó con SIGTERM; suites paradas, con todo lo que lanzaron: N»; los handlers siguen puestos hasta el final de `main` y se devuelven al salir. Así se cerró un cuelgue que dejaba una señal dentro de `concurrent.futures.wait()` (2 en 80 corridas con 2000 suites triviales).
- **Las pruebas bajo carga.** Las de la lista 3.6 del estudio [pre-commit-rapido](odd/estudios/pre-commit-rapido.md), y las que encontró un barrido de todas las suites, siguen el patrón de la `0.35.0`: un plazo holgado a lo que no tiene que vencer (`PLAZO_HOLGADO`) y una cota que escala con un lanzamiento medido en el momento (`tope_con_carga`). `afirmaciones` usa `/bin/sleep`, porque un `sleep` suelto dependía del PATH. Con lanzamientos 3 s más lentos, las versiones viejas fallaban y las nuevas pasan, y las regresiones reales siguen fallando.
- **Lo verificado.** Un verificador independiente revisó cada tarea, salvo el arreglo del cuelgue, sin bloqueos: la compuerta del commit (la matriz de arriba), los timeouts y los topes internos (20 eventos de los tres CLI iguales a la base con tiempos normales; siete copias alteradas de `hooks.pi.json` rechazadas), el corredor (un commit real de punta a punta, 78/78 suites en 10 min 22 s, y mutantes de las cotas endurecidas que fallan), y el tope del inicio con las señales (225 casos en el borde de 9000 bytes iguales a la base byte a byte, 156 salidas adversas dentro del tope, 30 corridas del corredor sin huérfanos). El arreglo del cuelgue se probó con tres pruebas que lanzan la señal en el punto justo, que fallaban con el código anterior, y 80 corridas en WSL con una señal al azar, sin cuelgues ni procesos sueltos.
- **Seguimientos:** ver [plazos-bajo-carga](odd/tasks/plazos-bajo-carga.md):
  - en la compuerta del commit, un alias como `git ci` salta el chequeo del recibo con cualquier plazo, igual que antes; un recibo corrupto cuenta como sin recibo; y la lectura de los recibos no tiene plazo propio (con 300 tickets de 10 recibos, 2,4 s en caché y 7,3 s en frío);
  - la capa 1 de `guard_comandos` y `writer_guard` miran el plazo antes de su primera pasada barata, así que con el plazo ya vencido dejan pasar hasta un `push --force` o un `git commit` de una línea; y, como antes, un comando de heredocs anidados de unos 380 KB agota el plazo de `writer_guard` y deja pasar el git de un writer;
  - bajo carga, con el tope fijo de 1,5 s del porqué, una edición en un archivo con desviaciones se bloquea en Codex y en Pi sin pantalla aunque quede lejos de ellas, y la pausa no anota una falla cuando no pudo comprobar;
  - en el resumen, una tabla de Tareas más grande que el tope pierde sus últimas filas, que suelen ser las pendientes, y si los avisos solos pasan el tope, el puntero al ticket desaparece;
  - el doctor pide en Pi un timeout mayor que `--plazo`, y `capacidades` pide `--plazo` ≤ timeout − 2.

## 0.36.0

**Un writer ya no queda trabado por un chequeo que no puede arreglar, la revisión rápida se ofrece cuando lo único que la subió a completa son límites del instrumento, y el recibo deja de pedir que revises lo que trajo un fast-forward de otro ticket.**

### Lo que cambia para ti

- **Un writer frenado por un renombre sabe qué hacer.** Si el chequeo que lo frena se arregla renombrando o moviendo un archivo, algo que su guard no le deja hacer, el mensaje se lo dice: no reintenta, cierra `partial` y nombra el renombre (de → a), para que lo hagas tú o el orquestador. Antes volvía a chocar con el mismo bloqueo en cada edición.
- **La revisión rápida se ofrece cuando corresponde.** Si `/odd-ws:revisar` propone una revisión completa solo por límites del instrumento (una señal que no se puede medir en ese lenguaje, o un archivo sin capa), el triaje lo calcula y te ofrece bajarla a rápida junto con la pregunta de si el cambio va a un líder. Antes la oferta dependía de que el agente hiciera esa pregunta, y en uso real no la hizo: cada cambio en una capa sin conteo de consumidores costó una revisión completa.
- **Un fast-forward ya no ensucia el recibo.** Si tu rama se pone al día con la base y el recibo es de antes, los archivos que ya están igual en la base nueva no cuentan como «fuera de lo revisado»: la salida los nombra con «ya está así en origin/HEAD (la base se movió…)» y no te pide rechequearlos. Un archivo que cambiaste tú sigue contando, aunque la base también lo haya cambiado; y un `--amend` sobre el commit de la base sigue preguntando.
- **Al cerrar, lo que el ticket quitó ya no incluye lo de otros tickets.** `/odd-ws:abrir` anota la base de cada repo en «Worktree y rama» (`` `base: <ref>` ``), y el cierre la usa, así que ya no lista como quitado lo que hicieron otros commits de la base. Sin base anotada, usa la de `origin/HEAD` y lo dice.
- **El scratch del writer se puede borrar.** Su plantilla le dice dónde ponerlo: bajo la carpeta `claude` del temp del sistema, donde el guard deja borrarlo. Antes lo dejaba en `%TEMP%` y te tocaba borrarlo a mano.
- **Menos ruido al editar archivos nuevos.** El porqué de después de editar ya no dice «sin historia» en cada archivo que todavía no está en `HEAD`.
- **El triaje no se cae en una máquina cargada.** Las búsquedas de git que hace a través del hook usan su propio plazo, 120 s, y no los 5 s del hook.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia las plantillas de los writers (`writer.md` v5, `writer-generico.md` v4) y la del ticket: `/odd-ws:doctor` te dice que tu `writer-<capa>` y tu `writer-sin-capa` quedaron viejos, y su arreglo los regenera.

### Detalle técnico

- **El renombre (S1, I149).** `writer_guard` sigue bloqueando `git mv` y `mv` al writer: no tiene una superficie por writer contra la cual medir un renombre, y `git mv` no sirve con un archivo sin trackear, que fue el caso real. `verificar_capa._salida` suma `RENOMBRE_DEL_WRITER` al final de un bloqueo cuando el agente es un writer, y `writer_stop._razon` lo repite.
- **La bajada (S2, I151).** Clave `bajada` en `triaje.json` (`rapido` o `null`, después de `sin_capa`) y la línea `bajada:` en la salida; la compuerta sigue en `recibo.py` (`--va-a-lider no`).
- **La base que se movió (S3, P12).** `recibo.base_que_se_movio` toma el merge-base con `origin/HEAD` cuando la base del recibo es su ancestro, y saca de «fuera» lo que ya está igual que esa base: en `--check` y la compuerta compara el índice o el worktree (blob y `git diff`, que ve el modo), en `--sellar` compara `HEAD`. Bajo `--amend` vale solo si esa base es ancestro del padre. Sin `origin/HEAD`, con `origin/HEAD` en una rama local o sin esa ascendencia, sale como antes.
- **La base del ticket (S4, P13).** `quitado.py --ticket <carpeta>` lee el fragmento `base: <ref>` de «Worktree y rama» con `entregas.fragmentos`; el prefijo hace que `entregas` y `auditar_ramas` no lo tomen por una rama de entrega. Con varios repos, cada uno toma la base de la línea que lo nombra, por su carpeta o su rama entre backticks.
- **El plazo del triaje (S7).** `_con_el_plazo_del_triaje` pone 120 s en `verificar_capa.TIMEOUT_GIT` solo durante sus llamadas y lo devuelve al salir.
- **Lo verificado.** Un verificador independiente revisó la compuerta del commit con repos de verdad: encontró dos bloqueos (un `--amend` sobre el commit de la base y un cambio de modo en el worktree) y el rechequeo los dio por cerrados.
- **Seguimientos:** ver [writers-y-revision](odd/tasks/writers-y-revision.md): el arreglo del fast-forward no cubre una base sellada ni una rama sobre otra que no es la de `origin/HEAD`, y un archivo con el stat viejo en el índice queda fuera aunque su contenido sea igual (el lado seguro).

## 0.35.0

**odd-ws dice lo que hace: el primer toque nombra las reglas que carga y los chequeos de la capa, la calibración ya no anuncia un bloqueo que el hook no va a hacer, `--legado` deja de frenarse por archivos que ninguna regla calibra, y se corrigió una docena de textos que llevaban a error.**

### Lo que cambia para ti

- **El primer toque dice qué carga.** La primera vez que el agente toca una capa en una sesión, el aviso nombra las reglas que carga («no negociables de capa-sql cargados: SQL-01») y lista los chequeos de la capa con su ID y una línea, para que el agente los conozca antes de escribir. El primer `Write` o `Edit` se sigue frenando una vez, pero el texto ya no se lee como un error: es la carga de antes de escribir, y el reintento pasa. Los chequeos de un paquete también salen, con su ID y su severidad. Un writer que precarga la skill de la capa recibe solo lo que su skill no trae, los paquetes y los chequeos; en una capa con chequeos, ese primer freno del writer es nuevo, aunque la capa no tenga paquetes. Una capa con chequeos y sin no negociables ahora también tiene primer toque.
- **La calibración no promete de más.** Un chequeo que pasa la calibración pero cuyo sembrado no pide bloqueo sale como «puede bloquear si un acierto pide bloqueo; su sembrado no pide bloqueo», y no como un «puede bloquear» a secas. Si el corpus queda vacío porque todo lo ignora un `.gitignore` o son enlaces, `--guardar` no guarda y te dice por qué. Antes guardaba, y todas las reglas salían como «puede bloquear».
- **`--legado` ya no se frena por lo que nadie calibra.** Un archivo sin trackear frena el legado solo si una regla lo atrapó en `bloqueo`. Los sin trackear que ninguna regla mira, los enlaces y las junctions ya no lo frenan. Un cambio sin commitear en un archivo trackeado lo sigue frenando, como antes.
- **Instrucciones que llevaban al agente a error, corregidas:**
  - al revisar los solapes de varios writers en paralelo, el agente ya no falla por un ejemplo de hora mal escrito: la instrucción pide la fecha y la hora completas;
  - al sellar una revisión, el agente ya no se confunde de carpeta: la instrucción nombra la ronda;
  - al cerrar, el agente ya no corre mal la búsqueda de memorias de cada repo;
  - la propuesta del bootstrap ya no hace creer que la capa arranca con reglas: dice que arranca sin reglas y cómo se van a llamar;
  - cuando el agente escribe en una capa por la terminal, el freno del guard ya no le habla de un «chequeo» que la capa quizá no tiene;
  - la plantilla de la instancia aclara que, dentro de un ticket, una corrección se gradúa al cerrarlo con `/odd-ws:cerrar`, y que `/odd-ws:graduar` es para una corrección fuera de todo ticket.
- **Los solapes entre writers ya no cuentan su scratch.** Si dos writers en paralelo usan los mismos archivos auxiliares fuera de tus repos, ya no te los reporta como un solape.
- **Un repo sin memorias no es una falla.** Si un repo todavía no tiene memorias, el cierre ya no lo muestra como una falla: dice «sin carpeta».
- **El writer declara su presupuesto antes de editar.** Su plantilla lo pide en orden: primero el presupuesto, después la edición.
- **Preguntar en modo bypass.** Un estudio comprobó que, con `bypassPermissions`, la pregunta de un guard no se aprueba sola. [Doc/hooks.md](Doc/hooks.md) lo explica.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia las plantillas de los writers y la del `CLAUDE.md` de la instancia. `/odd-ws:doctor` te dice que tu `writer-<capa>` y tu `writer-sin-capa` quedaron viejos, y su arreglo los regenera.

### Detalle técnico

- **El primer toque (S1, I146).** `verificar_capa.py` nombra los IDs del bloque que usan el `rule_prefix` de la capa o el prefijo de un paquete cargable, y lista las filas `chequeo` de la capa (con resumen) y de la `matriz.csv` de cada paquete cargable (solo ID y severidad), leídas con `matriz.cargar_matriz`; un ID del bloque se nombra solo si su matriz legible lo tiene con un destino que no es `chequeo` ni `descarte`; cada lista dice que corre después de cada edición solo si existe su verificador; los `descarte`, las filas inválidas y las de otra capa quedan fuera, y una matriz que falta o no se lee no da lista. `writer-<capa>` no recibe la línea que lo manda a delegar en sí mismo. El freno, la marca por sesión, agente y capa, y el reintento no cambian. Los tres hosts pasan el texto tal cual.
- **La calibración (S3, S14).** El modo se elige acierto por acierto, así que el sembrado no prueba que una regla nunca bloquee: si ningún acierto del sembrado pide bloqueo, el veredicto lo aclara en vez de callarlo. Con el corpus vacío por exclusiones, `--guardar` sale con 2 sin escribir, con o sin `--legado`; una carpeta de verdad vacía sigue guardando.
- **El freno del legado (S10, S15).** `_sin_commitear` frena por todo cambio trackeado de la capa, como antes, y por los sin trackear con un acierto en `bloqueo` de esta calibración. Las rutas se comparan con NFC y `casefold`, así que una diferencia de escritura solo puede sumar un freno, nunca quitarlo.
- **Las plantillas de los writers.** `writer.md` pasa a la v4 y `writer-generico.md` a la v3: el presupuesto de corrección se declara antes de la primera edición.
- **Las pruebas bajo carga (S16, S17).** Las pruebas que dependían del reloj ahora le dan un plazo largo a lo que no tiene que vencer y uno corto solo a lo que se prueba que vence.
- **Seguimientos:** ver [promesa-y-vista](odd/tasks/promesa-y-vista.md):
  - marcar en `writer_stop.py` un presupuesto declarado tarde, que necesita que los hosts expongan el texto en orden;
  - el plazo de 5 s con que el triaje busca la contraparte, que va en R39;
  - un repo git anidado dentro del corpus, que nunca frena `--legado`.

## 0.34.0

**La calibración deja fuera lo generado que ignora un `.gitignore`, así que ya no depende de lo que cada uno tenga compilado; el legado aceptado aguanta mejor un `--guardar` en paralelo y ya no se pierde por un renombre de mayúsculas; el texto de un paquete llega como cita y con aviso si trae órdenes, y el writer cuenta una prueba nueva solo si la vio fallar.**

### Lo que cambia para ti

- **Dos calibraciones a la vez casi nunca se pisan.** Si corres `--guardar` en dos capas al mismo tiempo, cada una conserva su calibración y su legado aceptado. Antes, la que terminaba última borraba la calibración de la otra. Queda una ventana chica en la que todavía puede pasar, y a veces sin aviso: la que terminó primero vuelve a su calibración anterior. Si corriste dos a la vez, recalibra la que terminó primero.
- **La calibración deja fuera lo generado.** Si el corpus está en un repo de git, lo que ignoran los `.gitignore` del repo (como `obj/`, `dist/` o `.venv/`) y los enlaces quedan fuera, y la salida dice cuántos archivos fueron. Así el mismo commit calibra igual en tu máquina y en la de un compañero aunque tengan distintas cosas compiladas. Al recalibrar, bajan los aciertos de las reglas que saltaban en esos archivos, y una regla que solo saltaba en código generado ya puede bloquear. Un archivo sin commitear que ningún `.gitignore` ignora sigue contando. Uno ignorado solo en tu configuración personal (`.git/info/exclude` o tu `excludesFile`) también sigue en el corpus, y para confirmar legado cuenta como un cambio sin commitear. Si en la `0.33.0` aceptaste como legado aciertos en archivos ignorados, al recalibrar esas entradas salen de la línea base, porque para la calibración esos archivos ya no cuentan. Pero si editas uno, el hook todavía lo revisa y esos aciertos pueden bloquearte.
- **Un `git mv` que solo cambia mayúsculas conserva lo aceptado** en Windows y macOS. Antes, todo el legado de ese archivo volvía a bloquear.
- **Cuando el hook no puede aplicar el legado, te dice por qué.** El mensaje de bloqueo suma una última línea, `la línea base no se aplicó a <archivo>: <motivo>`, y el triaje la lista en «sin chequear».
- **Si git falla al calibrar, ves la causa** (`fatal: …`) y no el comando para arreglarla.
- **El texto de un paquete se revisa y llega como cita.** Al importar un paquete, en `paquetes.py revisar` y en `/odd-ws:doctor`, las frases de sus `no-negociables.md` que intentan darle órdenes al agente («ignore previous instructions», «ahora eres…») salen como aviso, con archivo y línea. No se borra nada. Y el agente recibe ese texto citado, con el paquete, su etiqueta y su fuente, como reglas del paquete y no como instrucciones nuevas.
- **El writer cuenta una prueba nueva solo si la vio fallar.** Su plantilla le pide verla fallar sin su cambio y decir cómo; si no pudo, lo anota en sus límites.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia las plantillas de los writers: `/odd-ws:doctor` te dice que tu `writer-<capa>` y tu `writer-sin-capa` quedaron viejos, y su arreglo los regenera. Ninguna otra plantilla que siga el doctor cambia.

### Detalle técnico

- **`--guardar` (S3 y S6 de [seguimientos-linea-base](odd/tasks/seguimientos-linea-base.md)).** Relee `calibracion.json` y `linea-base.json` justo antes de armarlos y reemplaza solo su capa y sus paquetes; si `calibracion.json` se rompe a mitad de camino, sale con 2 sin escribir. `_sin_leer` toma la primera línea `fatal:` o `error:` de stderr. La huella de la calibración cubre conteos y no fragmentos (límite documentado: D5 no permite una clave nueva).
- **El corpus es lo que git versiona (S16, que reemplaza a S2 y S4).** `archivos_de` deja fuera lo que ignoran los `.gitignore` del repo, con `git ls-files --others --ignored --exclude-per-directory=.gitignore --directory` desde la raíz de git (sin `--exclude-standard`, para que no dependa de `.git/info/exclude` ni del `excludesFile` de cada usuario; sin pathspec, porque git 2.51 falla con un corpus dentro de una carpeta ignorada), y los archivos cuya ruta real no es su ruta en el corpus (enlaces y junctions), también fuera de git. Para `--legado`, lo modificado y lo que está solo en el índice salen de `git status`, y los sin trackear de `git ls-files --others` con la misma regla. Si git no puede leer el corpus, `--calibrar` usa el corpus de antes y lo dice en stderr; con línea base o `--legado`, `--guardar` sale con 1 sin escribir (S1). `calibracion.json` no suma claves; `aciertos`, `aciertos_en_bloqueo` y `archivos_del_corpus` cuentan solo lo que quedó.
- **El hook (S7 a S9).** `_ya_no_esta` trata como faltante una ruta guardada que coincide con la del archivo por `casefold`, y `git diff -M` sigue confirmando el renombre. Una búsqueda de renombre fallida anota en `errores` `la línea base no se aplicó a <ruta>: <motivo>`, que el hook agrega al mensaje y el triaje lista en `sin_chequear`; la medición de disparos toma esa edición como incompleta. En la forma vieja del módulo, `_recontar` corre `verificar(ctx)` una vez por archivo.
- **Los paquetes (S15, I127).** `paquetes.frases_de_inyeccion` busca 11 frases de alta señal (anular instrucciones, marcadores de rol y de plantilla de chat, «you are now» y «ahora eres») línea por línea; la usan `importar`, su `--ensayo`, `revisar` y el ítem `paquetes` del doctor (AVISO). Los códigos de salida de `importar` y `revisar` no cambian; `--arreglar paquetes` sale con 2 ante un aviso, como con cualquier AVISO sin arreglo. El primer toque cita cada línea con `> ` bajo una cabecera con el paquete, la etiqueta y la fuente. Control negativo: cero avisos sobre las plantillas y los paquetes de prueba.
- **Las plantillas de los writers (S12, I125).** `writer.md` pasa a la v3 y `writer-generico.md` a la v2: `verificacion` pide ver fallar cada prueba nueva sin el cambio.
- **Lo verificado.** Un verificador independiente recibió la spec y el código, sin los resúmenes de los writers (I126), y comprobó que cada prueba nueva falla en el código anterior o mata un mutante (I125). Sin línea base, las salidas de antes solo cambian donde una spec lo pide.
- **Seguimientos:** ver L7 y L9 de [seguimientos-linea-base](odd/tasks/seguimientos-linea-base.md): que `actualizar` todavía no escanea el texto del paquete, y que una carpeta de corpus entera bajo una ruta ignorada deja el control negativo vacío. La idea I135 lleva el mismo principio al hook.

## 0.33.0

**La presentación: el README empieza por la idea central y por la calibración, el porqué tiene su propio documento, y una falla de git ya no borra el legado que aceptaste.**

### Lo que cambia para ti

- **El README empieza por lo que importa.** Primero la idea central, que una corrección se vuelve un chequeo, y después cómo decide la calibración qué puede bloquear: la regla tiene que atrapar el defecto que declara y no saltar en tu código real. La instalación, las skills y los requisitos siguen iguales.
- **El porqué, en un documento corto.** [Doc/porque.md](Doc/porque.md) cuenta los principios de odd-ws y cómo se calibra una regla, sin la especificación completa.
- **Si git no puede leer tu corpus, el legado que aceptaste ya no se pierde.** Antes, si git fallaba al calibrar (un repo roto, un git que no responde a tiempo o que no está instalado), guardar la calibración borraba los aciertos que habías aceptado como legado y decía que el corpus había cambiado. Ahora no guarda nada, sale con error y te dice «git no pudo leer el estado del corpus»: lo vuelves a correr cuando git funcione.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia.

### Detalle técnico

- **La presentación (I120).** El README abre con «La corrección se vuelve chequeo» y «La calibración decide qué bloquea» (el sembrado como control positivo, el corpus como negativo y, desde la `0.32.0`, el legado aceptado en la línea base); «Así se ve un bloqueo» baja a «Qué te da», y Instalación, Las skills, Junto a gentle-ai y engram y Dónde funciona no cambian. `Doc/porque.md` es nuevo: los principios D1, D2, D3 y D6 y el modelo de calibración, con la huella del módulo de la capa. `Doc/diseno.md` dice arriba que es la especificación y enlaza el porqué.
- **La pauta de las notas.** «Cómo se escriben las notas», en `CONTRIBUTING.md`, dice para quién se escribe «Lo que cambia para ti»: alguien que usa odd-ws y no conoce sus tripas, con las palabras que ve en su pantalla. Lo que solo se entiende sabiendo cómo está hecho va a este detalle técnico, y el auditor de la versión lo revisa con esa vara.
- **Una falla de git al leer el corpus.** `reglas._anclaje` devuelve `GitSinLeer` cuando `git status` falla o no termina en `TOPE_DE_GIT` segundos, cuando falta git, o cuando `git rev-parse` falla con un `.git` en la carpeta del corpus o encima. Si la capa tiene línea base o se pasa `--legado`, `--guardar` sale con 1 sin escribir `calibracion.json` ni `linea-base.json`. Sin `.git` encima, el corpus sigue fuera de git, como antes. Contra la `0.32.0`, con git funcionando, 22 escenarios dan lo mismo salvo `--help`.

## 0.32.0

**La línea base: una regla nueva puede bloquear lo nuevo sin obligarte a arreglar lo que ya estaba, y una regla que revienta ya no calla a las demás.**

### Lo que cambia para ti

- **El código viejo ya no frena una regla nueva.** Cuando calibras una regla, `/odd-ws:graduar` y `/odd-ws:cerrar` te muestran los aciertos que ya existen agrupados por fragmento. Si dices que sí, esos grupos quedan aceptados como legado, y la regla bloquea solo lo que aparezca después: una cuarta aparición igual a tres aceptadas ya es nueva. El legado solo puede bajar: lo que arreglas sale de la lista y no vuelve. Un grupo muy grande se marca como señal de que la regla es demasiado amplia, para acotarla antes de aceptarlo. Para confirmar legado, el corpus tiene que estar commiteado.
- **Una regla con todo su legado aceptado pasa la calibración,** y en el hook y al terminar el turno un acierto aceptado no bloquea ni aparece. El hook cuenta en el archivo entero, así que una aparición de más bloquea aunque no hayas tocado las viejas. Cambiar solo espacios o fines de línea no vuelve nueva una línea aceptada, y un archivo renombrado con `git mv` conserva lo que tenía aceptado.
- **El doctor muestra la deuda de cada regla:** cuántos aciertos aceptados tiene y en cuántos archivos, y te avisa si la línea base quedó de otra calibración.
- **Una regla que revienta ya no calla a sus hermanas,** si el módulo de la capa declara cada regla con su función. Editar una regla sigue descalibrando toda la capa, como antes.
- **`reglas.py --friccion` cuenta las reglas de un paquete** como suyas, con el nombre del paquete al lado, en vez de dejarlas «fuera de la matriz».
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la prueba de las reglas de cada capa (`/odd-ws:doctor` te dice si tu copia quedó vieja): tu copia vieja sigue pasando, y la nueva, cuando el módulo declara cada regla con su función, además prueba cada función por separado y que el `verificar(ctx)` del módulo junte lo mismo, en el orden de `REGLAS`, sobre las muestras y los sembrados. Un compañero con un plugin anterior no se ve afectado por la línea base: su plugin la ignora y se comporta como hoy.

### Detalle técnico

- **La línea base (I116):** `.claude/registro/linea-base.json`, versión 1, con rutas relativas a la raíz de git (`"rutas_relativas_a": "git-toplevel"`). Por capa y regla guarda el corpus (repo, commit y ruta), `ignora_mayusculas`, la huella de la entrada de `calibracion.json` con que se calculó y las entradas `{ruta, fragmento, conteo}`. El fragmento se normaliza en espacios y fines de línea, y en mayúsculas solo si la regla lo pide. `reglas.py --calibrar … --guardar --legado ID=GRUPO[,GRUPO…]` confirma grupos; el id del grupo son los 12 primeros hex del sha256 del fragmento normalizado. Los dos archivos se arman y validan antes de escribir, y la línea base va primero. `calibracion.json` no cambia de forma y guarda los aciertos crudos, así que un plugin anterior se comporta igual con el archivo nuevo que sin él.
- **La línea base al decidir:** `_motivo` resta los aciertos confirmados de una línea base vigente (`calibracion.linea_vigente`: la huella de su entrada, el mismo `repo` y `commit` del corpus, y no más confirmados que aciertos en bloqueo); sin línea base, su texto no cambia. En el hook, `verificar_capa` aplica el cupo después de `filtrar_preexistentes` y solo a las reglas de la capa: agrupa por regla y fragmento normalizado con la misma función que la calibración, cuenta la regla en el archivo entero y resuelve los renombres con `git diff -M` desde el commit del corpus, dentro del plazo de git del hook; si no termina a tiempo, no hay cupo. El triaje y la compuerta del writer deciden por la misma función, y el doctor usa la misma vigencia. El fin del turno compara contra la foto del inicio: el exceso de un grupo es su cuenta en el archivo entero menos el mayor entre el cupo y la cuenta al empezar el turno, y se informan copias que agregó el turno. Una ruta guardada con un carácter de control vuelve ilegible la línea base en vez de callar el hook.
- **Lo verificado.** Sin línea base, el hook, el fin del turno, el triaje, la compuerta del writer y `reglas.py` toman las mismas decisiones que antes en más de 140 comparaciones; en la salida solo cambian el `--help` y las líneas `  grupo …` que `--guardar` suma debajo de cada regla. El plugin de la `0.31.0` decide igual con `linea-base.json` o sin él.
- **La regla aislada (I117, una parte):** cada entrada de `REGLAS` puede traer su `verificar`; en esa forma cada regla corre con su propia copia del `ctx` (`calibracion.correr_regla`), una que revienta queda anotada y sus hermanas siguen, y al calibrar se guardan las que pasaron. La huella por regla queda pendiente (I124): leyendo el código no se puede probar que una regla no afecta a otra.
- **`writer_stop`** anota en su estado la falla de una regla, un hallazgo mal formado, la falla de un paquete o un diff que no se pudo armar; sus decisiones no cambian.
- **Lo que dejó el Auditor de la `0.31.0`:** pruebas que matan H7, H13 y K7, y la nota de que en Windows PowerShell 5.1 ``-m "a`"b" -a`` llega a git como un solo argumento.
- **Las pruebas que fallaban con carga** (las r4 de `writer_stop` y la s19 de `writer_guard`) miden ahora contra una corrida rápida del mismo hook. **El chequeo de temporales** ve tres formas más (un cuarto argumento posicional, `*args`/`**kwargs`, un `rmtree` importado con otro nombre), un `rmtree` pasado por referencia y un `onexc` que no hace nada.
- **`CONTRIBUTING.md`** suma «Dependencias»: solo la biblioteca estándar de Python, los módulos `node:` y `git`; un programa externo entra solo como ayudante opcional.

## 0.31.0

**El guard del commit ya no deja pasar callado un commit con `-a` escondido detrás de las comillas y los escapes de cada shell o de una sustitución sin comillas, y `reglas.py --friccion` cuenta bien sus bordes.**

### Lo que cambia para ti

- **Las comillas y los escapes de cada shell.** En bash, `git commit -m 'it'\''s' -a`, `-m it\'s -a`, `-m $'it\'s' -a`, `-m "mide 5\" de ancho" -a` y `-m arregla\ el\ cupo -a`, y en PowerShell ``-m "a`"b" -a``, pasaban callados con archivos sin revisar en el árbol. Ahora el guard lee el comando también con los escapes del shell que lo corre, y si una parte no se puede leer, pregunta.
- **Una sustitución sin comillas como valor de una opción.** `git commit -m $(date +%F) -a` pasaba callado. Una sustitución sin comillas puede no dar ninguna palabra o dar varias, y lo que entra al commit cambia según cuántas dé: ahora el guard pregunta. También pregunta cuando la sustitución da una sola palabra, como `-m $(date +%F)` sin `-a`; está en «Lo que mira de más» de [Doc/hooks.md](Doc/hooks.md).
- **`reglas.py --friccion`.** Un recibo roto en una ronda vieja ya no descarta las rondas que cuelgan de ella; una carpeta que no es un ticket de la instancia es un error de uso (salida 2), también `tickets/_plantilla` y un ticket de otra instancia; un ticket repetido cuenta una vez. Un ticket relativo se resuelve desde la carpeta actual, como en `--calibrar CARPETA`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla de la instancia.

### Detalle técnico

- **El guard lee dos veces (S1).** El chequeo del commit lee cada comando como antes y con los escapes del shell que lo corre (`evento.dialecto`; sin dialecto, Bash), y gana la lectura más estricta. Lo que no se puede leer (unas comillas sin cerrar, un escape que el guard no sabe leer) pregunta «no se puede leer qué entra», y la marca cuenta solo en su segmento (`Segmentos.ilegibles`). Codex en Windows informa `powershell`, así que ahí un comando con sintaxis solo de Bash puede preguntar o bloquear.
- **La sustitución sin comillas (S2).** En la lectura con el dialecto, cada sustitución sin comillas entre los argumentos de git es una palabra opaca, con una sola pila de sustituciones abiertas para todo el comando; un commit con una de esas palabras que iba a callar pregunta. Solo el valor opaco de `-C`, `--git-dir` o `--work-tree` sale de la carpeta. `--dry-run` sigue callando, y si la lectura nueva revienta, se revisan los commits de la vieja. Tres pruebas de la `0.30.0` pasan de callar a preguntar a propósito: fijaban que una palabra opaca como último valor de una opción callaba.
- **Lo verificado.** Contra la `0.30.0`, en los estados A, B y C del índice y con Claude, Codex en POSIX y Codex en Windows, ningún comando pasa de preguntar a callar: más de 1.100 comandos por estado entre los corpus del writer y del verificador, y fuzz de decenas de miles de comandos al azar sin excepciones. Lo que sigue sin verse está en «Lo que no ve» de `Doc/hooks.md`.
- **`--friccion` (S3).** `friccion.tickets_dados` valida cada ticket contra los de la instancia y quita los repetidos; cuando `podar_revision.cadena_previo` revienta, `_previo_propio` lee el recibo de cada ronda, y la ronda cuenta si su previo es una ronda del ticket fuera de un ciclo. `cadena_previo` no cambia: la poda la comparte.
- **Los mutantes del Auditor de la `0.30.0`.** G7, G8, G10, G11, F2, F3, F15, F20, S3 y R6 mueren; G8 y G10 no eran equivalentes. R6: `--incidente` con un `textconv` en los atributos da la salida de siempre.

## 0.30.0

**La fricción de cada regla: al cerrar ves qué reglas piden más rondas de rechequeo, y el guard vuelve a preguntar por un commit escondido con backticks escapados.**

### Lo que cambia para ti

- **`reglas.py --friccion`.** Al cerrar, `/odd-ws:cerrar` te muestra en el paso de la poda, por cada regla de la matriz, cuántos hallazgos tuvo en las revisiones rescatadas y cuántas rondas de rechequeo causó. Señala las que causaron 2 o más, porque su texto puede ser ambiguo o a su molde le falta un ejemplo, y los revisores cuyos rechequeos cuestan más que su primera revisión. Si existe el contador de disparos de la `0.27.0`, lo ves junto a cada regla. También lo puedes correr a mano, con tickets o sin ellos (recorre los activos y los archivados); no escribe nada.
- **El guard pregunta por un commit escondido con backticks escapados.** En bash, ``echo `git commit -m \`date\` -a` `` es un commit con `-a`, y la `0.28.0` lo dejaba pasar callado. Ahora pregunta, y también cuando lo que entra al commit depende de lo que da una sustitución anidada: como ruta del commit o con argumentos detrás.
- **`reglas.py --incidente` no depende de tu config de git.** Con `diff.renames=false`, `diff.renames=copies` o `diff.interHunkContext`, los bloques que te mostraba `/odd-ws:graduar` cambiaban; ahora salen siempre igual.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla de la instancia.

### Detalle técnico

- **I46:** `odd_ws.friccion` lee los reportes rescatados de cada ronda y su `recibo.json`; una regla causa un rechequeo por cada ronda con un hallazgo suyo que una ronda posterior nombra como su previo (`podar_revision.cadena_previo`, ahora pública). Dentro de una ronda, cada revisor cuenta un hallazgo una vez por regla y `ruta:línea`, la clave con que el consolidado ya une las tres corridas de diseño de `completo`. El costo sale de `rescatar.medida_del_costo` (antes `_medida`) y los disparos, de `disparos.cuentas`. Un ciclo de previos, un previo a una carpeta `-sombra` o un recibo vacío descartan la ronda y la salida es 1; un error de uso, 2. `friccion` se importa dentro de su función, para no sumar tiempo a cada `reglas.py`.
- **S5, el guard:** tras un backtick que abre, `_fin_de_los_argumentos` busca el que cierra sin contar los escapados con barra (`ESCAPADO_CON_BARRA`; el patrón de PowerShell también toma el backtick como escape y se comería el que cierra en ``x`)``). `_anidadas_opacas` une lo que va entre dos backticks escapados en una `PalabraOpaca`: `_leer_commit` la lee solo como último argumento y valor de una opción; como ruta (también en `_leer_add`) o con algo detrás, el commit no se lee y el guard pregunta, porque la sustitución puede no dar ninguna palabra o dar varias. Contra la versión anterior, en tres estados del índice, ningún comando pasa de preguntar a callar. `git commit -m $(date +%F) -a` sigue sin verse, como dice «Lo que no ve» de `Doc/hooks.md`.
- **Las pruebas que dejaron los auditores:** tras un commit se guarda la revisión nueva aunque se repitan los IDs (N8); los `errores` de `verificar_archivo` dejan la corrida incompleta (N5); los mutantes G6, G12 y G13 del guard quedan fijados. `tools/temporales_de_las_pruebas.tests.py` lee las suites con `ast` (la llamada partida en varias líneas, el `rmtree` posicional, `TemporaryDirectory(ignore_cleanup_errors=True)`), falla con una línea fuera de un checkout y lista las suites sin las variables de repo de git que hereda el pre-commit.
- **`--incidente`:** el diff corre con `-c diff.renames=true --inter-hunk-context=0`; las pruebas fijan también una ruta con letras acentuadas y una config con prefijos o un diff externo. La skill `graduar` y el diseño dicen que una ruta con espacio o un archivo que git trata como binario no tiene líneas que atar.
- **I54** pasa a «Esperando»: su condición pide una medición del costo del orquestador que todavía no hay.

## 0.29.0

**Graduar sin ticket: una corrección de la sesión se vuelve regla con `/odd-ws:graduar`, también en el perfil `controles`, y su sembrado es el incidente real, leído de git.**

### Lo que cambia para ti

- **`/odd-ws:graduar`.** Le corregiste algo al agente y no quieres que lo repita: escribes `/odd-ws:graduar` (en Codex, `$graduar`; en Pi, `/skill:graduar`) y la corrección se vuelve una fila de la matriz y su regla, sin abrir ni cerrar un ticket. Corre en el perfil `completo` y en `controles`. Te muestra de git las líneas que había antes de corregir, eliges el bloque que tiene el error y te propone la fila, la regla, la evidencia y el commit; nada se escribe antes de tu sí. Si el error nunca llegó a un commit, no hay líneas reales que atar y te deriva a `/odd-ws:cerrar`, como hasta ahora.
- **El sembrado puede ser el incidente real.** Además del texto, el `sembrado` de una regla que bloquea acepta `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`, la forma de `desviaciones.csv`: la calibración lee esas líneas de git y se las pasa a la regla, así que la regla se prueba contra lo que pasó y no contra un texto escrito para ella. Una regla puede tener varios sembrados en una lista: solo cuenta como que los atrapa si los atrapa todos, y el veredicto nombra los que no.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia tres plantillas que el doctor sigue: el `CLAUDE.md` de la raíz, el reducido de `controles` y la prueba de las reglas de cada capa (`/odd-ws:doctor` te dice si tu copia quedó vieja). Hasta que copies la prueba nueva, tu suite da en rojo cada regla que use la ubicación o una lista de sembrados. Los pasos están en «En la `0.29.0`».

### Detalle técnico

- **I118:** `reglas._incidente` lee de git solo las líneas `ini` a `fin` en ese commit y se las pasa a la regla como un archivo nuevo en su ruta. En el hook, `calibracion._sembrado` mira solo la forma, sin git: una lista vacía o con un sembrado mal formado cuenta como sin sembrado, y una tupla cuenta como lista. El repo declarado y el blob se exigen al calibrar, y si fallan no se escribe nada. La plantilla `reglas/verificar.tests.py` valida la misma forma con un chequeo propio, porque corre sin `odd_ws`, y una prueba de paridad la ata a `calibracion.sembrados`. Se vuelven públicas `desviaciones.ubicacion`, `desviaciones.ubicacion_en_un_repo` y `porque.lineas_de_la_desviacion`. Un paquete lleva sembrados de texto: uno con ubicación hace fallar la calibración en la instancia que lo importa, sin escribir nada.
- **I119:** `reglas.py --incidente <repo> [--commit <c>]` compara la corrección sin commitear contra `HEAD`, o la commiteada contra su padre, y por cada bloque imprime la ubicación del lado viejo (con 3 líneas de contexto) y sus líneas numeradas. Sale con 1 si no hay líneas viejas que atar y con 2 ante un error de uso o de entorno, como un repo que la config no declara. Lee la carpeta del repo que declara la config, no sus worktrees. La skill `graduar` la invoca solo el usuario, sigue `cerrar/references/matriz.md` sin copiarlo, y el núcleo de `cerrar` baja de 13120 a 13113 bytes. `bootstrap_textos.tests.py` exige que los rituales del `CLAUDE.md` sean las skills con `disable-model-invocation`.

## 0.28.0

**Los guards y las pruebas chicas: las pruebas ya no dejan carpetas en `%TEMP%` en Windows, una asignación entre comillas ya no esconde el `gh` y el chequeo del recibo ve más formas de un commit.**

### Lo que cambia para ti

- **El `gh` con una asignación entre comillas delante pregunta como debe.** `GH_REPO="o/r" gh pr create`, `GH_TOKEN="x" gh api …` y `export "GH_REPO=o/r"; gh pr create` ya no pasan callados: el guard de `gh` los trata como a la asignación sin comillas, y la regla de red de un subagente ve el programa.
- **El chequeo del recibo ve más commits.** Lo ve detrás de `if`, `elif`, `while` y `until`, de `env -i` o `nice -n 5`, de `$r = git commit` en PowerShell y de un `powershell` con el código suelto. En una sustitución, los argumentos del commit terminan donde ella cierra (`echo $(git commit -m x) done` ya no lee `done` como una ruta del commit), y un `cd` que corre en otro proceso (`powershell cd ..`, `env -i cd ..`) no mueve la carpeta del commit que sigue. Lo que todavía no ve está en [Doc/hooks.md](Doc/hooks.md).
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia.

### Detalle técnico

- **Las pruebas en Windows (I108):** las suites borran sus carpetas temporales con `rmtree(..., onexc=)`, que quita el solo lectura que git deja en sus objetos, y si algo sobra lo anotan como `TEMPORALES SIN BORRAR` y fallan. `tools/temporales_de_las_pruebas.tests.py` falla si una suite vuelve a `ignore_errors=True`.
- **I109:** `_al_frente` sigue tras un token entre comillas que es una asignación, y `_exporta_gh_repo_entre_comillas` cuenta un `GH_REPO=` asignado entero entre comillas detrás de `export`, `set`, `declare`, `typeset`, `local`, `readonly` o `env` al frente de su parte del comando.
- **I110:** `_fin_de_los_argumentos` termina los argumentos de un git que abre `$(` o un backtick donde la sustitución cierra; un grupo (`{ …; }`, `( … )`), un token entre comillas, un `)` escapado y los de un par de backticks no cierran nada. `_inicios_de_git` marca los envoltorios que corren en otro proceso (`env`, `sudo`, `doas`, `nohup`, `nice` o un shell que no es `eval`), y su `cd` no mueve la carpeta. Una función con un commit pregunta al definirla y la Capa 2 lee como código lo que va entre comillas simples: preguntan de más y no dejan pasar nada, así que quedan anotadas en «Lo que mira de más», según la política de I111.

## 0.27.0

**Medir antes de construir: la regla que calla sin ScriptDom lo dice, cada regla cuenta lo que hace después de graduarse, lo que no se gradúa como chequeo anota por qué y el guard de comandos tiene una política para sus huecos.**

### Lo que cambia para ti

- **Una regla que necesita ScriptDom lo declara.** Con `requiere=("scriptdom",)` en su objeto de `REGLAS`, la calibración lo guarda y el ítem nuevo `scriptdom` de `/odd-ws:doctor` te dice si en tu máquina corre: NO APLICA si ninguna regla calibrada lo pide, OK si corre y FALTA, con las reglas y el motivo, si no. Antes, sin PowerShell o sin la DLL, esa regla no encontraba nada y nadie lo notaba.
- **Cada regla cuenta lo que hace.** El hook anota en `.claude/medicion/disparos.jsonl` cada vez que una regla bloquea o avisa, y si la edición siguiente del mismo archivo ya no la dispara, la cuenta como corregida, salvo que entre las dos haya un commit o que la regla no haya podido mirar todo. `reglas.py --disparos` lo resume por regla, con las disputas que se abrieron. La carpeta trae su propio `.gitignore`, así que no se commitea y no tienes que tocar el de tu instancia.
- **Lo que no se gradúa como chequeo dice por qué.** Una fila nueva que no va a `chequeo` ni a `descarte` empieza su `motivo` con `(a)` a `(e)`: no es determinista, sin AST es caro, el legado no la deja calibrar, queda pendiente o es conocimiento para escribir. `matriz.py --destinos` falla si una fila `chequeo` lleva ese prefijo. Si una fila tuya con destino `chequeo` tiene un motivo que empieza así, cámbialo.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia. Si declaras `requiere` y calibras, un plugin anterior a la `0.27.0` lee ese `calibracion.json` como roto: actualiza el plugin en todas las máquinas de la instancia antes de declararlo.

### Detalle técnico

- **El registro de calibración:** `requiere` es una clave opcional de cada regla (`OPCIONALES_DE_UNA_REGLA`), que se escribe solo si la regla la declara; un ayudante que no conoce, repetido o fuera de una lista es un registro roto. `--guardar` no escribe nada con un `requiere` mal escrito en `REGLAS` y sale con 1.
- **`tsql.estado_del_helper()`:** prueba el helper con un `SELECT 1;` en una carpeta temporal y devuelve el motivo si no corre, sin dejarlo roto para el resto del proceso.
- **El contador:** una línea por regla y por lo que hizo (`bloqueo`, `aviso` con su motivo, `corregido`), con la clave `<sesión>/<agente>` de los writers. Al pasar de 10 MiB, el archivo pasa a `disparos.1.jsonl`, y si no se puede (otro proceso lo tiene abierto), sigue en el mismo. Una falla al anotar no cambia lo que decide el hook y queda en `fallas-de-hooks.jsonl`.
- **El guard de comandos (I111):** un hueco conocido se cierra solo si apareció en uso real, si cerrarlo es barato o si lo que deja pasar es irreversible; si no, queda anotado en lo que no ve. Está en el modelo de amenaza de `Doc/diseno.md`.
- **El diagnóstico de las filas `skill` (I115):** el agregado de 30 filas clasificadas está en `odd/estudios/linea-base-y-ancla.md`; lo que sigue lo decide el autor.

## 0.26.0

**Cerrar y medir: el rescate que no pisa la medición del orquestador, los solapes que dicen lo que miden, las memorias clasificadas, un doc de un repo que no es destino de `cerrar` y el núcleo de `cerrar` con lugar para crecer.**

### Lo que cambia para ti

- **Un rescate posterior no borra la medición del orquestador.** Si la carpeta de una revisión ya tenía medido el costo del orquestador, un rescate que no puede medirlo (desde otra sesión, o desde Pi o Codex) lo conserva y te lo avisa, en vez de dejarlo en `null`.
- **`writer_stop.py --solapes` dice lo que mide.** `--desde` se corta al segundo, así que la cabecera y la ventana coinciden; un mismo writer en dos sesiones sale con la sesión delante (`s1/w1`); una `--sesion` sin carpeta te avisa; y «sin datos» sale con código 1, como un solape. Si un script tuyo leía ese código, revisa este cambio.
- **`/odd-ws:cerrar memorias` clasifica antes de elegir destino.** Un comportamiento va a una fila de la matriz, un hecho queda para la búsqueda y una decisión se queda en la memoria.
- **Un doc de un repo no es un destino de `cerrar`.** `cerrar` gradúa solo a la instancia, y ahora lo dice en el paso 2 y en su referencia de entrega. El estudio para graduar a un repo propio está en `odd/estudios/graduar-a-un-repo-propio.md`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia.

### Detalle técnico

- **`rescatar.py --costo`:** conserva el `orquestador` anterior de `costo.json` cuando la medición nueva da `null`; un valor nuevo que no es `null` sigue ganando.
- **`--solapes`:** sale con 1 si hay solapes o «sin datos», y con 0 si no; antes salía con 0 aunque hubiera «sin datos». El aviso de una `--sesion` sin carpeta va por stderr y no cambia el código.
- **El núcleo de `cerrar`:** los chequeos de `matriz.py` del paso 5 y sus códigos pasan a «Los dos chequeos» de `references/matriz.md`, y el núcleo queda en 13120 bytes, contra un tope de 13312.
- **`Doc/hooks.md`:** «Lo que no ve» del `gh` suma la asignación entera entre comillas (`export "GH_REPO=o/r"; gh pr create`), que pasa fuera de un repo protegido desde la `0.25.0`.

## 0.25.0

**Los guards sin sorpresas: el chequeo del recibo ve los envoltorios del commit y no cobra sin tickets, el `gh` de un repo de solo lectura pregunta cuando debe, y cada hueco de la capa por shell queda fijado con una prueba.**

### Lo que cambia para ti

- **El commit ya no se esconde del recibo.** Con un recibo abierto, `cmd /c`, `eval`, `wsl`, un `powershell -Command` sin comillas, un grupo `{ …; }` o una sustitución sin comillas ya no esconden el `git commit` del chequeo del recibo. Una sustitución entre comillas todavía lo esconde, y lo dice «Lo que no ve» de `Doc/hooks.md`.
- **Un commit sin tickets no paga el chequeo.** El guard carga la comprobación del recibo solo cuando hay tickets activos.
- **El aviso del recibo abierto te dice cómo salir.** Si commiteaste la unidad a mano sin `--sellar`, una ronda nueva de `/odd-ws:revisar` deja un recibo más nuevo, que es el que cuenta.
- **El `gh` de un repo de solo lectura pregunta cuando debe.** `gh -R o/r pr view 1` ya no pregunta como una escritura, ni un título o un cuerpo que nombra `GH_REPO` o empieza con `-R`. Y un `cd` a una carpeta que el mismo comando arma con una variable, un `for` o una sustitución ya no esconde el repo protegido.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia.

### Detalle técnico

- **El rastro:** la falla interna del chequeo del recibo se anota con el evento del hook (`PreToolUse`, o `tool_call` en Pi), y no con `null`.
- **El pin de latencia:** una prueba corre el guard como proceso y fija que `git commit -m x` tarde menos de 5 s, con y sin recibo abierto; otra, con `-X importtime`, fija que sin tickets no se carga `recibo`.
- **Los pasos de git del chequeo del recibo:** cada git conserva sus argumentos hasta el final del segmento, y el git de una sustitución es un paso más. Lo que va entre comillas no se lee como código: imitar las comillas y los escapes de bash y de PowerShell frenaba commits legítimos, como un mensaje que nombra `\$(git stash)`, así que una sustitución entre comillas queda en «Lo que no ve». En un repo protegido, la Capa 2 sigue preguntando.
- **`GH_REPO`:** cuenta como asignación o expansión sin comillas, también en las formas de PowerShell (`$env:`, `Set-Item env:`, `New-Item -Path env:`, `[Environment]::SetEnvironmentVariable('GH_REPO', …)`). El valor de `-t`, `-b` o `-F` no se lee como `-R`. Un `-R` delante de una escritura ahora se nombra con el subcomando: «gh pr create con -R».
- **La carpeta del `gh`:** cuando una carpeta del comando no se pudo leer, el guard mira los otros pasos con el mismo ayudante de la Capa 2. El texto de un argumento del `gh` sigue sin contar.
- **I3:** siete pruebas `test_capa_no_ve_…`, una por punto de «No ve» de las escrituras de capa, cada una con un control que sí bloquea.

## 0.24.0

**Los estudios decididos: el RDD de cada repo en el doctor, vigilar el PR, los moldes y el mapa, las reglas que cambian, la guía de mudanza y los documentos al día.**

### Lo que cambia para ti

- **El doctor te muestra el RDD de cada repo de código.** Apagar la revisión nativa de gentle-ai con el doctor cubre solo el clon de la instancia. Ahora el doctor lee, sin tocarlo, el estado del RDD de cada repo de tu config (`rdd-<repo>`) y te avisa si sigue encendido. La ayuda para instalar gentle-ai apunta a la v5.
- **Ves el estado de tu PR al cerrar.** En `/odd-ws:cerrar`, `vigilar_pr.py` lee con `gh`, solo en GitHub y de solo lectura, el estado del PR, los conflictos, los checks y los hilos sin resolver con su ubicación, sin traer el texto de ningún comentario.
- **En un repo de solo lectura, un `gh` que escribe pregunta.** En un repo con `agent_readonly`, la sesión principal pregunta antes de un `gh` fuera de una lista corta de lecturas; en Codex, y en Pi sin pantalla, lo bloquea. Con la configuración de la instancia rota pregunta igual, aunque no haya repos `agent_readonly`, como la Capa 2 ante un git de escritura.
- **El guard ya no se cuelga con muchos `git -c` (I101).** Lee las opciones globales como git, así que cientos de `-c` se analizan en milisegundos.
- **Moldes y mapa.** El bootstrap dice la verdad sobre `propio`: hoy solo anota la intención. La plantilla de capa trae `## Moldes` como tabla, `criterios` dice qué hacer sin hermano y quién gana si la regla y el hermano no coinciden, y `/odd-ws:abrir` trae la receta de un ticket de mapa.
- **Retirar una regla.** Pasa a `descarte` con `reemplazada por <ID>` al comienzo del `motivo`, y `matriz.py --destinos` valida ese enlace.
- **Mudar la instancia a otra máquina:** la guía [Doc/mudanza.md](Doc/mudanza.md).
- **El consolidado** desglosa el destino de los hallazgos por acuerdo entre corridas y por severidad.
- **Los documentos al día.** En Pi y en Codex, dile al bootstrap qué CLI usas, o la instancia queda solo de Claude Code. La descripción del plugin ahora dice para qué sirve.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla que el doctor siga en tu instancia. La tabla de `## Moldes` y las dos líneas nuevas de `criterios` las copias a mano si las quieres, como explica «En la `0.24.0`». Si alguna regla de tu matriz, o de un paquete que importaste, tiene un `motivo` que empieza con «reemplazada por» sin un ID válido detrás, `matriz.py --destinos` ahora da FALLA: corrige ese `motivo`.

### Detalle técnico

- **`rdd-<repo>`:** corre `gentle-ai review mode status --cwd <repo> --json` por repo. Apagado da OK; encendido, un AVISO sin arreglo (en `controles`, OK); `unavailable` o ilegible, un AVISO sin arreglo. Sin repos ni gentle-ai, no suma filas.
- **`vigilar_pr.py`:** tres llamadas a `gh` (`pr view --json`, `pr checks --json` y `api graphql`, con la consulta por stdin y sin campos). Sale con 0, con 1 si algo pide atención o con 2 si no pudo leer; los checks pendientes no son error.
- **`PUSHES`:** `-c`, `-C`, `--git-dir`, `--work-tree` y `--namespace` toman siempre la palabra siguiente, como en git, y cada comando tiene una sola lectura. `git -C push …` ya no cuenta como push, porque git lo lee como una carpeta.
- **`matriz.py --destinos`:** el ID de `reemplazada por` tiene que existir en la misma matriz y capa. Una cadena de descartes que termina en una regla viva pasa; un ciclo falla.

## 0.23.0

**Writers más seguros: los solapes después de un lote en paralelo, las herramientas que un writer de Pi no declaró, la red de un subagente que no es writer y un writer para lo que no es de ninguna capa.**

### Lo que cambia para ti

- **Ves qué archivos tocó más de un writer (I50).** Después de un lote de writers en paralelo, `writer_stop.py --solapes` lista los archivos que tocó más de uno, también entre sesiones de Pi, para que los revises antes del commit. La plantilla `CLAUDE.md` lo indica en el paso de los writers en paralelo.
- **En Pi, un writer no usa herramientas que no declaró (I48).** La extensión lee una sola vez el `tools` de su `.pi/agents/<writer>.md` y bloquea cualquier otra herramienta, también las que suma un overlay de gentle-shell. Si el archivo falta o no se puede leer, bloquea todo.
- **Un subagente que no es writer pregunta antes de salir a la red (I37).** En Claude Code, un `gh`, `curl`, `wget`, `Invoke-WebRequest` o `Invoke-RestMethod` de un subagente que no es writer pregunta, porque usaría tu sesión; en Codex lo bloquea. Pi queda fuera por ahora.
- **`writer-sin-capa`, para lo que no es de ninguna capa (I29).** En el perfil completo, el bootstrap crea un writer para la documentación, la configuración y los scripts, con la misma compuerta de cierre. No escribe un archivo de una capa: eso lo delega el orquestador a su `writer-<capa>`. Una capa ya no puede llamarse `sin-capa`.
- **Lo que pidió el auditor de la `0.22.0`:** si la comprobación del recibo falla por dentro, ya no pisa la decisión de la Capa 2 y la falla queda en el rastro del doctor; y `Doc/uso.md` dice que en un archivo de más de 5 MiB o binario el pre-commit solo busca la clave privada.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia la plantilla `CLAUDE.md` (el paso de los writers): `/odd-ws:doctor` te dice si tu copia quedó vieja. Si tu instancia tiene una capa llamada `sin-capa`, renómbrala antes de actualizar, porque la config la rechaza: el ítem `config` del doctor te lleva a los pasos.

### Detalle técnico

- **`writer_stop.py --solapes [--desde <ISO>] [--sesion <S>] [--raiz <R>]`** lee los archivos de estado de los writers sin cambiarlos, y define el lote por la hora. Sale con 0 sin solapes, 1 con solapes y 2 ante un error.
- **El shim de Pi** lee el `tools` como gentle-pi; `bash_background` y `monitor` cuentan como `bash`. `subagent_parent_message`, que gentle-shell suma a todo hijo con herramientas, queda bloqueada en un writer.
- **La red de un subagente** corre al final del guard: lo que ya bloqueaba o preguntaba conserva su mensaje, también la pregunta del recibo de la `0.22.0`.
- **`writer-sin-capa`** tiene su propia plantilla, `writer-generico.md` (versión 1), así `writer.md` sigue en la v2 y los writers de capa no se regeneran.
- **El costo del guard ante un `git commit`** (I1, de la `0.22.0`): ante un `git commit`, el guard tarda unas dos décimas más aunque no haya recibo, por cargar la comprobación, y alrededor de medio segundo más con un recibo abierto en el repo.

## 0.22.0

**La entrega cerrada: el commit vuelve a comprobar el recibo, el sello commitea lo que la poda conserva, y los seguimientos del auditor de versiones.**

### Lo que cambia para ti

- **El commit vuelve a comprobar el recibo (I1).** Si commiteas con un recibo abierto de `/odd-ws:revisar`, el guard compara lo que entra al commit con lo revisado, con la misma función que `recibo.py --check`. Si lo revisado cambió, si el índice trae otra versión o si junto con lo revisado entra algo sin revisar, te pregunta antes de commitear; en Codex y Pi lo bloquea. Sin recibo abierto, fuera de la unidad o en la raíz de la instancia no dice nada, y con el plazo vencido deja pasar, salvo en un repo protegido.
- **El sello commitea lo que la poda conserva (I43).** Después de sellar el recibo, `revisar` commitea en la raíz de la instancia lo que la poda deja de la ronda: el consolidado, los reportes, el recibo, el triaje y el costo. El material de medición nunca entra al historial, así que el commit de cierre ya no se lleva los archivos de `revision/`.
- **La auditoría de ramas no se queda esperando una clave de ssh.** El `fetch` de `auditar_ramas.py` corre con `BatchMode=yes` si no configuraste otro ssh.
- **El pre-commit de la instancia no se come la memoria con un archivo grande.** Un archivo de más de 5 MiB o binario se lee por tramos y solo se busca una clave privada pegada, también en UTF-16, y el aviso lo dice.
- **Una plantilla que ya fusionaste no queda pendiente.** Si a tu copia editada una fusión de 3 vías ya no le cambiaría nada, el doctor dice «falta anotar la versión» y `--arreglar plantillas` la anota. La ayuda del ítem nombra `fusionar_plantillas.py`.
- **La poda entra a las carpetas de OneDrive.** Un marcador de OneDrive ya no cuenta como enlace, y la guarda que no deja borrar fuera de `revision/` sigue igual.
- **Dos estudios para decidir:** vigilar el PR después de subir la rama (I100, [odd/estudios/vigilar-el-pr.md](odd/estudios/vigilar-el-pr.md)) y convivir con el RDD nativo de gentle-ai (I80 con I63, [odd/estudios/convivir-con-el-rdd.md](odd/estudios/convivir-con-el-rdd.md)). No cambian nada hasta que el autor decida.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla.

### Detalle técnico

- **El guard ante un `git commit` (I1)** modela `-a`, `-i`, `-o`, las rutas, `--amend` y un `git add` previo en el mismo comando, y compara contenidos con `hash-object`, no nombres. Con `-p`, comodines u opciones que no puede leer, pregunta «no se puede leer qué entra». En un repo protegido suma su veredicto a la pregunta de la Capa 2.
- **`podar_revision.py <ticket> --quedan <ronda>` (I43)** lista lo que la poda conserva de la ronda sellada y de su cadena `previo`, con la misma regla que la poda, así que las dos listas son complementos exactos. El commit del sello va como `chore(<id>): sella la revisión <carpeta>`.
- **La poda** lee `st_reparse_tag`: es enlace si la etiqueta es de montaje o de symlink, o si tiene el bit de sustituto de nombre. Un archivo que se va y no está limpio en `HEAD` cuenta como «sin historial», esté o no en el disco.
- **El pre-commit** saca los tamaños con `git cat-file --batch-check` y lee un blob por vez; uno grande se lee por tramos de 1 MiB con 256 KiB de solape. Con 24 MiB, el pico de memoria bajó de 53 MB a unos 9.

## 0.21.0

**El rechequeo que ve la unidad y la poda al cerrar: el revisor de diseño de un rechequeo ve el diff completo, y `cerrar` deja fuera del commit el material de medición que nadie va a medir.**

### Lo que cambia para ti

- **El rechequeo ya no pasa por alto lo que la corrección volvió alcanzable.** La corrida de diseño de un rechequeo recibe, además del diff de lo que cambió, el diff de toda la unidad como contexto, y reporta un defecto en código que la corrección no tocó pero volvió alcanzable. Las corridas de capa siguen con lo que cambió, así que el costo extra es de una sola corrida, y el anuncio del costo lo dice.
- **`cerrar` poda el material de medición de las rondas.** En la propuesta te muestra qué se va: los diffs de `entrada/` y el prompt, las lecturas y los comandos de cada revisor, que solo usa la medición. Con tu sí lo borra antes del commit de cierre. Quedan el consolidado, los reportes, el recibo, el triaje y el costo, y un caso del modo sombra queda entero.
  - Lo commiteado sale con `git rm` y queda en el historial; lo que nunca se commiteó se borra del disco, sin historial. La propuesta cuenta cada cosa antes de tu sí.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla.

### Detalle técnico

- **El diff de la unidad (I98)** va en `entrada/unidad/<repo>.diff`, contra la misma base del recibo anterior. `rescatar.py --costo` cuenta las líneas de `entrada/*.diff` sin bajar a subcarpetas, y el recibo guarda la huella del diff de los repos, así que ni el costo ni el recibo cambian. `tapar.py` le tapa los secretos en el paso 8. Si los rechequeados son toda la unidad, no se arma.
- **`podar_revision.py <ticket> [--aplicar]` (I99)** poda solo las carpetas con la forma de una ronda (`CARPETA_RE`, de `recibo.py`), y no baja por enlaces ni por junctions, en cualquier versión de Python. Antes de borrar, comprueba que cada ruta quede dentro de `<ticket>/revision`: si alguna cae fuera, sale con 1 sin borrar nada. Sin `--aplicar` solo lista. Con `--aplicar`, primero los `git rm`, por tandas y con `--literal-pathspecs`, y después lo que nunca se trackeó. Si falla un `git rm`, lo que nunca se trackeó no se borró; un archivo trackeado con cambios sin commitear de una tanda anterior sí pudo salir, y el mensaje cuenta cuántos se podaron. Sale con 0, con 1 si falló un borrado y con 2 ante un error de uso.

## 0.20.0

**Revisar en todos los hosts: los revisores de Codex se rescatan y se miden como en Claude Code y Pi, los textos de Codex y Pi dicen lo que pasa, y se reconocen más formas del veredicto.**

### Lo que cambia para ti

- **En Codex, `/odd-ws:revisar` rescata a los revisores.** `rescatar.py --host codex --corrida <nombre>=<thread_id>` lee el rollout del revisor en tu `CODEX_HOME` y guarda su reporte, sus lecturas y su costo, como en los otros hosts.
  - En Codex, el prompt del revisor viaja cifrado: lo guarda el orquestador antes de lanzarlo, y el rescate tapa sus secretos.
  - `references/hosts.md` dice cómo lanzar al revisor a ciegas (`fork_turns: "none"`) y cómo encontrar su `thread_id`.
- **La auditoría de lecturas ya no da limpio lo que no mira:** una lectura que no sabe auditar, como un comando de shell de Codex, sale como no auditada, y una corrida sin ninguna lectura auditada sale `SIN AUDITAR`, con código 1, porque su ceguera no está probada. Pasa también con una corrida de Claude Code o Pi que solo usó el shell.
- **El primer toque con la pausa:** si la misma edición toca una desviación, el bloqueo del primer toque ya no te dice que el reintento pasa; te dice que se frena en la pausa.
- **En Pi, el rechazo de una edición dice «esta edición queda bloqueada»,** no «este comando».
- **En Codex, mover un archivo con un cambio ya no deja la edición sin su porqué:** sale el del origen, desde `HEAD`.
- **Más formas del veredicto:** `Veredicto final:`, `Verdict:` con un emoji delante, o las cuentas (`n critical, n warning, n suggestion`) en una sola línea cuentan como veredicto, y no como reporte.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla.

### Detalle técnico

- **El rollout de Codex** es `sessions/*/*/*/rollout-*-<thread_id>.jsonl`, con las carpetas en hora local.
  - El reporte es el `last_agent_message` del último `task_complete`, sin su veredicto.
  - Las lecturas son los `item_completed` de tipo `CommandExecution`.
  - El costo suma los `token_usage_record`. En Codex, la caché leída está dentro de la entrada.
  - El rescate exige un `agent_role` de revisor.
  - `--corrida` pide el `thread_id` entero; uno parcial es un error de uso, porque por el glob podría encontrar el rollout de otro hilo.
  - Para encontrar el `thread_id`, el orquestador mira solo la primera línea de cada rollout, y cada corrida lleva un `task_name` con el ticket y la ronda.
- **Un límite de Codex:** el orquestador recibe el reporte entero del revisor, no solo el veredicto, así que ahí no se cumple el ahorro de la `0.15.0` (I35).
- **La corrida real que lo sostiene** fue una sola, con Codex 0.171: el 0.144 esconde `agent_type`.
- **`porque.contexto`** busca en `HEAD` el origen de un `Move to` con texto reemplazado, y calla si no está.

## 0.19.0

**Actualizar sin miedo: el doctor te ayuda a fusionar las plantillas que editaste, avisa cuando lo que se carga entero crece de más, y revisar gasta menos.**

### Lo que cambia para ti

- **Fusionar una plantilla editada ya no es leerla a mano.** `fusionar_plantillas.py --diff <copia>` te muestra qué cambió la plantilla entre la versión de tu copia y la actual, con el nombre de tu proyecto. `--fusionar <copia>` te propone la fusión de 3 vías y, si sale limpia, `--escribir` la escribe. Si choca, te muestra solo los bloques en conflicto y no escribe nada. `/odd-ws:doctor` te lo ofrece cuando tienes copias editadas.
- **El doctor avisa cuando un archivo que se carga entero pasa de un tope** (ítem `carga-entera`): el `CLAUDE.md` de la instancia (16 KiB), el de cada ticket activo (32 KiB, porque su bitácora crece) y cada `SKILL.md` de la instancia (17 KiB). Por ahora solo avisa.
- **El ítem `plantillas` es más preciso:**
  - el nombre de tu proyecto dentro del texto de una plantilla ya no la marca como editada;
  - si tus copias coinciden con más de una versión, dice «de la X a la Y»;
  - con la config rota sale NO APLICA, y `--arreglar plantillas` no escribe nada.
- **El bootstrap rechaza una spec con otra versión en `config.plantillas`** al crear una instancia: la anota él, con la del plugin.
- **Revisar gasta menos.** Con 50 archivos de una capa, el triaje pasó de 25,6 s a 2,0 s. La huella de los recibos no cambia: los que ya tienes siguen valiendo.
- **Un archivo con corchetes en el nombre,** como `x/[ab].sql`, ya no mezcla en sus chequeos de capa los cambios de `x/a.sql`.
- **`cerrar` pregunta una sola vez qué no puede volver** de lo que se quitó («números, o "ninguno"»), y pide el porqué solo de esos.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla.

### Detalle técnico

- **El historial de las plantillas (I96).** `plugin/plantillas/historial/<hash>` guarda el texto de cada plantilla de cada versión publicada, con `{{nombre}}` sin renderizar. El nombre es el sha256 del contenido, el mismo de `huellas.json`, así que cada archivo se verifica solo. Lo escribe `tools/huellas.py`, que solo suma, y el pre-push exige que esté completo.
- **`fusionar_plantillas.py`** usa `git merge-file -p` sobre temporales y respeta tu `merge.conflictStyle`. Sale con 0, con la cantidad de conflictos o con 255 por un error, y escribe de forma atómica, nunca a través de un enlace.
- **El triaje sin un git por archivo (S4) y la huella por lotes (S7).**
  - El triaje corre, por repo, dos diffs (el suyo, sin `textconv`, y el que ven los chequeos de capa, con la forma del hook) y un `cat-file --batch`, y les pasa a los chequeos lo que ya sabe.
  - `recibo.calcular` corre, por repo, un `cat-file --batch-check`, un `ls-files -s -z` y un diff con las rutas como pathspec literal. Cada bloque es el que da el diff de esa ruta sola, así que la huella sale idéntica byte a byte.
  - Con 50 archivos, de 466 a 22 procesos de git. Las rutas raras (saltos de línea, submódulos, conflictos) siguen archivo por archivo.
- **El pathspec literal (S8).** El `ls-files` y el diff por archivo de `armar_ctx` leen la ruta como literal, y sin `GIT_GLOB_PATHSPECS`, `GIT_NOGLOB_PATHSPECS` ni `GIT_ICASE_PATHSPECS`, que junto al literal hacen fallar a git.
- **Los seguimientos de la `0.14.0`:**
  - W2: `Revision` suma `hasta`, el máximo de las versiones comunes, y la lógica sigue con el mínimo;
  - A3: la copia se compara contra cada texto del historial, renderizado con su nombre;
  - A4: `plantillas` pregunta a `chequear_config`, la misma validación del ítem `config`;
  - A5: `bootstrap.validar_spec` rechaza la versión distinta, como ya rechaza `local.plugin_root`;
  - A6: `huellas.py` y el pre-push salen con 2 si a una versión de la tabla le falta su etiqueta local, con «corre `git fetch --tags`».

## 0.18.0

**Lo que sale de la máquina: nada secreto ni personal sale sin que lo veas, y queda escrito qué hace odd-ws con la red.**

### Lo que cambia para ti

- **El commit frena los archivos secretos.** No entra un `.env` (ni un `.env.*`), una clave (`*.pem`, `*.key`, `id_rsa`, `id_ed25519`) ni un `credentials*.json` stageado, salvo sus variantes de ejemplo (`.example`, `.sample`, `.template`). Te dice cada archivo y cómo sacarlo del stage.
- **El commit frena una clave privada pegada** en cualquier archivo stageado. Si ve una ruta personal, como `C:\Users\<usuario>\`, solo te avisa.
- **Antes de publicar un paquete de reglas, `paquetes.py revisar <carpeta>`** busca en sus archivos rutas personales, claves pegadas y una `fuente` local guardada como ruta absoluta. «Publicar un paquete» suma ese paso.
- **`SECURITY.md`** dice:
  - cómo reportar una vulnerabilidad en privado;
  - el modelo de amenaza, en resumen;
  - todo lo que odd-ws puede mandar fuera de tu máquina. Una prueba lo mantiene al día.
- **`tapar.py` ya no deja un archivo a medio escribir:** si una escritura falla, ese archivo queda como estaba.
- **Lo que antes fallaba callado ahora queda en el rastro de fallas:** el aviso de plantillas del inicio y el porqué de las líneas que editas. Una falla del aviso de plantillas ya no se lleva puestos los demás avisos del inicio.
- **Code Mode de Claude Code:** los guards siguen frenando dentro de sus scripts. Lo fijan las pruebas, y lo confirmó una corrida real en la terminal: en un solo script, odd-ws bloqueó un push forzado y un `reset --hard`.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia una plantilla, el `.githooks/pre-commit`, y el doctor te dice si tienes que copiarla.

### Detalle técnico

- **El pre-commit (I93, I94):**
  - La plantilla corre `pre_commit.py --raiz <instancia>`, un punto de entrada del plugin, así que los chequeos que vengan no vuelven a tocar la copia.
  - Lee lo stageado con el entorno del hook, porque su `GIT_INDEX_FILE` es el índice del commit, y falla cerrado si git no puede leerlo.
  - Sin nada que frenar, corre las pruebas de las reglas como antes.
  - Los detectores `secretos.claves_privadas` y `secretos.rutas_personales` los comparten el pre-commit y `paquetes.py revisar`.
- **El inventario de red (I97).** `tools/inventario_de_red.tests.py` lee con el AST los `.py` de `plugin/` y `tools/`, y exige que cada archivo con un verbo de red, una URL o un import de red esté en el inventario de `SECURITY.md` o en una excepción con su porqué.
- **La escritura atómica.** `odd_ws/archivos.reemplazar` escribe a un temporal hermano y publica con `os.replace`. Sigue los enlaces y conserva los permisos. La usan `tapar.py`, `fallas` y `entregas`.
- **Los seguimientos de la auditoría de la `0.14.0` a la `0.16.0`:**
  - `config_loader.clasificar` ya no lanza cuando `relpath` no alcanza una ruta, como `NUL` en Windows;
  - el aviso de plantillas del inicio va aislado;
  - `comun._aislada` y `por_ruta` aceptan un `al_fallar`.

## 0.17.0

**Que la entrega no se pierda: lo que quedó sin subir vuelve solo al arrancar la sesión, y antes de publicar un comando muestra qué ramas no llegaron.**

### Lo que cambia para ti

- **Al arrancar la sesión, te avisa de cada ticket con la entrega pendiente.** Te avisa por:
  - un cambio sin commitear en la carpeta de su rama;
  - un commit que no está en `origin`;
  - una rama que nunca se empujó.

  Mira solo las refs locales, sin red, y si no hay nada pendiente no dice nada. Corre al iniciar, reanudar o bifurcar la sesión, no en cada `compact`.
- **Cuando confirmas que llegó, calla.** `entregas.py --confirmar <ticket>` anota una huella del estado del ticket, y si después algo cambia, vuelve a avisar. Sin argumentos, el mismo comando lista lo pendiente.
- **Antes de publicar, una auditoría de ramas.** `auditar_ramas.py` hace `fetch` en cada repo de tu config y lista las ramas de los tickets que tienen algo pendiente:
  - cambios sin commitear;
  - commits sin empujar;
  - trabajo que no llegó a la rama principal. Eso incluye un push a una rama cuyo PR ya se mergeó, que sale bien pero nunca llega.

  Solo escribe las refs de `origin`. Si el `fetch` de un repo falla, ese repo sale en rojo, en vez de juzgarse con datos viejos. Como habla con cada remoto, `/odd-ws:cerrar` te pide el sí antes de correrlo.
- **Cómo actualizar:** con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla de la instancia.

### Detalle técnico

- **El aviso (I83):**
  - **Lo usan el hook y el CLI:** `odd_ws/entregas.py`, con un límite de tiempo. En el inicio de sesión es el menor entre 4 s y lo que le queda al hook.
  - **De dónde salen las ramas de un ticket:** de su línea «Worktree y rama». Un fragmento entre backticks que es una carpeta de un repo da la rama que esa carpeta tiene en `HEAD`, y cualquier otro fragmento es una rama candidata en cada repo de la config.
  - **Qué tickets cuenta:** solo los activos (los hijos directos de `tickets/`), con un tope de 20.
  - **Cómo corre:** los `git status` y los `rev-list` van en paralelo, en 4 hilos y una vez por carpeta. Con 20 tickets de 2 worktrees, el inicio pasó de 4,4 s a 1,9 s.
  - **La huella:** un sha256 de las cabezas de cada rama y de `origin`, del `git status -uall` de su carpeta y del contenido de los archivos que ese status nombra, en `.claude/estado/entregas.json`.
- **La auditoría (I84):**
  - **El fetch:** `auditar_ramas.py` corre `git fetch --no-tags --no-prune origin +refs/heads/*:refs/remotes/origin/*`, con el entorno limpio, sin pedir credenciales y con un plazo por repo. Pide git 2.29 o más.
  - **Qué cuenta como llegado:** compara con `git cherry` y con el `patch-id` del diff entero de la rama, para no confundir un squash con trabajo perdido.
  - **Cómo clasifica:** con una función pura, `clasificar_rama`.
  - **Las opciones:** por defecto audita los tickets activos, y con `--archivados`, también los archivados. Tiene `--json`.
  - **Las salidas:** 0 si todo llegó, 1 si hay algo pendiente o un repo en rojo, y 2 por un error de uso.
  - **Lo que comparte con el aviso:** el lector de las ramas de un ticket, `entregas.entregas_de`, así que los dos dicen lo mismo.

## 0.16.0

**El porqué antes de editar: el agente ve por qué existen las líneas que toca, y lo que un ticket quita no vuelve sin que alguien lo decida.**

### Lo que cambia para ti

- **Después de editar, el agente ve el porqué de las líneas que reemplazó.** Lee la fecha y una línea del commit que las escribió, sacadas del `git blame`, sin modelo. Así puede reconsiderar la edición antes de seguir. Si el blame falla, lo dice; nunca lo da por limpio.
- **Antes de editar, si la edición toca una desviación conocida de la instancia, te pregunta.** En Codex, y en Pi sin pantalla, la frena.
- **Lo que un ticket quita vuelve como regla.** Al cerrar, si el ticket borró un archivo o sacó una dependencia de su manifiesto, `/odd-ws:cerrar` te pregunta si puede volver. Si no puede, te propone la regla que lo frena, con la línea que lo volvería a agregar como caso sembrado.
- **Lo ajustas con `"porque_al_editar"`** en `workspace.config.json`: `"todo"` (por defecto), `"indice"` (solo la pregunta de las desviaciones) o `"apagado"`. Con `"todo"`, cada edición de un archivo trackeado de tus repos tarda de 0,2 a 0,4 s más, por el blame, según cuánta historia tenga el repo; si te pesa, usa `"indice"` o `"apagado"`.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla de la instancia.

### Detalle técnico

- **El porqué (I90):**
  - `odd_ws/porque.py` reúne el blame y la ubicación por contenido.
  - El evento `Herramienta` suma `reemplazos`, el texto que se reemplaza, que llenan los tres hosts.
  - En el `PreToolUse`, `verificar_capa` pregunta solo ante una desviación, y no corre git si el archivo no tiene ninguna.
  - En el `PostToolUse`, suma el contexto del blame en `HEAD`, con su propio plazo de 1,5 s y el entorno limpio.
  - El sub-chequeo va aislado, así que una falla suya nunca borra el bloqueo del primer toque.
- **Lo que se quita (I91):**
  - `quitado.py`, de solo lectura, lista los archivos borrados (con `--find-renames`) y las dependencias que salieron de `package.json`, `requirements*.txt`, `pyproject.toml`, `go.mod`, `*.csproj`, `build.gradle(.kts)` y `Cargo.toml`.
  - `cerrar` lo corre en su triaje.
  - La foto de la entrega pasó a `references/entrega.md`.

## 0.15.0

**Revisar gasta menos: lo determinista se encuentra antes de lanzar a los revisores, sus reportes ya no llenan tu contexto, lo que ya se aprobó como desviación no se vuelve a plantear y lo que se guarda sale con los secretos tapados.**

### Lo que cambia para ti

- **El triaje corre los chequeos de cada capa sobre el diff antes de lanzar a los revisores.** También busca marcadores de conflicto, incluso en lo que no trackeaste. Si algo falla, te propone corregirlo antes de gastar tokens, y lanzar igual pide un sí aparte. Lo que decidas no corregir entra al prompt de los revisores como «ya detectado», para que no lo repitan.
- **Los reportes de los revisores ya no entran enteros a tu contexto.** Cada revisor deja su reporte en su último bloque de texto y devuelve una sola línea, `VEREDICTO: <n> CRITICAL, <n> WARNING, <n> SUGGESTION`. `rescatar.py` guarda el reporte entero, y si un revisor devuelve solo el veredicto, el rescate falla en voz alta.
- **Las desviaciones conocidas de toda la instancia.** El código que parece un error y es a propósito se anota una vez en `.claude/reglas/desviaciones.csv`, con su porqué, y `revisar` no lo vuelve a plantear en ningún ticket. `/odd-ws:cerrar` te ofrece graduar ahí una desviación aprobada, y el doctor avisa si una fila está mal formada.
- **Los secretos se tapan antes de guardar.** Un token o una clave con formato conocido (AWS, GitHub, Slack, Google, OpenAI, Anthropic, Stripe o una clave privada) queda como un marcador como `<GITHUB_TOKEN>` en los reportes rescatados, en el recibo, en los hallazgos de los chequeos del triaje y en los diffs y la consolidación de cada ronda. Los revisores siguen viendo el código crudo.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión no cambia ninguna plantilla de la instancia.

### Detalle técnico

- **Los chequeos (I47):**
  - `triaje.py` corre `verificar_capa.verificar_archivo(..., contra=<base>)` en cada archivo activo con capa, y `marcadores.marcadores_contra` en el diff.
  - El resultado va a la clave `chequeos` de `triaje.json` y a la última línea del texto.
  - Un chequeo que falla por dentro sale como «no se pudo chequear», nunca como limpio.
  - El git de los marcadores corre con el entorno limpio, así que no depende del índice de un hook.
  - El triaje tarda unos 250 ms más por archivo con capa: con 50 archivos, pasó de 17,9 s a 30,2 s en Windows.
- **El veredicto (I35):** la regla va en `references/prompt.md`. `rescatar.extraer_corrida` toma el texto del mismo mensaje antes del `SubagentHandback`; en Pi, el texto del hilo después de la última herramienta. El veredicto se reconoce también en negrita, entre comillas invertidas, con otras mayúsculas o solo por sus cuentas. Una devolución que no es solo el veredicto sigue siendo el reporte, como antes.
- **Las desviaciones (I92):** `odd_ws/desviaciones.py` valida cada fila, y `ubicacion` reusa el formato `ruta@hash:ini-fin` de la matriz. `desviaciones.py` las imprime para el prompt, y el doctor suma el ítem `desviaciones`.
- **Los secretos (I86):** `odd_ws/secretos.py` usa solo patrones concretos, ninguno genérico de `etiqueta:valor`. Lo aplican `rescatar._guardar`, `recibo._guardar` y `triaje.chequear`, y `tapar.py` antes del `--check` de cada ronda. El recibo sigue valiendo, porque hashea el `git diff` vivo.

## 0.14.0

**Lo que pasaba en silencio ahora se ve: un hook que falló, los hooks de un repo que no corren desde la instancia y las plantillas que quedaron viejas después de actualizar.**

### Lo que cambia para ti

- **Cuando un hook falla por dentro, ya no pasa callado.** Sigue dejando pasar lo que le tocaba revisar, como antes, pero la falla queda anotada. La sesión siguiente te la muestra una vez, y `/odd-ws:doctor` la lista en el ítem `hooks-fallas` hasta que la vacíes con `--arreglar hooks-fallas`.
- **El doctor y `/odd-ws:abrir` avisan cuando un repo de tu config trae hooks propios** en su `.claude/settings.json` o `.claude/settings.local.json`. Esos hooks, como un guard o un formateador, corren solo si la sesión arranca en el repo, no desde la instancia. Es el ítem `hooks-de-repos`, y solo aparece si tu instancia usa Claude Code.
- **Las extensiones sin capa a propósito ya no avisan para siempre.** Imágenes, recursos o archivos de build se reconocen una vez en la clave `"sin_capa"` de `workspace.config.json`. El `cómo:` del aviso te da la línea exacta, para que saques las que sí son código.
- **El doctor te dice qué plantillas de tu instancia quedaron viejas.** El ítem `plantillas` compara tu `CLAUDE.md`, la plantilla de los tickets, el `pre-commit` y la prueba de tus reglas con las de cada versión publicada. El aviso te dice cuáles no tocaste y cuáles editaste. Fusiona a mano las editadas y después corre `--arreglar plantillas`: reemplaza las que no tocaste y anota la versión, y desde ahí el ítem sale OK, así que no lo corras antes de fusionar. Si el plugin vive en una carpeta con su versión, como el caché de Claude Code o de Codex, la primera sesión después de actualizar ya te nombra las que cambiaron; si no, como en Pi instalado por git, te lo dice el doctor.
- **Dos arreglos en las plantillas.** El `CLAUDE.md` de la instancia ya no se contradice sobre lo que vuelve después de un `/compact`. Correr a mano la prueba de tus reglas ya no deja `__pycache__`.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md). Esta versión cambia dos plantillas, y el doctor te dice cuáles tienes que copiar.

### Detalle técnico

- **La falla de un hook (I2):**
  - `odd_ws/fallas.py` anota en `.claude/estado/fallas-de-hooks.jsonl` cada excepción que se tragaban `correr()` de los cinco hooks y `comun.correr_hook`. Guarda el hook, el evento, la fecha y el tipo y mensaje del error, este cortado a 200 caracteres, nunca el payload.
  - El registro tiene un tope de 20 entradas. Ningún guard cambia su veredicto.
  - `verificar_capa._session_start` muestra las nuevas una sola vez.
  - En Windows, `writer_guard` toma como dispositivo, y no como archivo, toda ruta que Windows resuelve a `\\.\…`, como `NUL` con o sin carpeta (`C:/x/NUL`). Antes, un `2>nul` lanzaba un error interno y el guard fallaba abierto, así que un writer podía saltárselo con `git commit -m x 2>nul`. Ahora ese comando bloquea, y un `> NUL` ya no anota una falla.
- **Los hooks de un repo (I36):** `config_loader.hooks_de_los_repos` lo usan el doctor y `ticket.py --cobertura`. Cuenta un objeto `hooks` no vacío.
- **`sin_capa` (I87):**
  - Es una clave opcional validada como las demás.
  - Las extensiones que lista pasan a las esperadas en el doctor, en `--cobertura` y en el triaje.
  - `Cobertura` suma su `ayuda`, para que el doctor y `ticket.py` digan lo mismo.
- **Las plantillas viejas (I85):**
  - La clave `"plantillas"` la escribe el bootstrap.
  - `plugin/plantillas/huellas.json` guarda la huella de cada plantilla copiada en cada versión publicada. La genera `tools/huellas.py` desde las etiquetas, y el pre-push de `tools/entrega.py` exige que esté al día en un push a `main` o a una etiqueta.
  - El `CLAUDE.md` raíz se compara con el nombre del proyecto devuelto a su marcador. Si eso no calza, la copia cuenta como editada y nunca se reemplaza.
- **Los defectos (I88, I89):** `verificar.tests.py` y `pre-commit.tests.py` ponen `sys.dont_write_bytecode`, y la línea 14 del `CLAUDE.md` de la instancia ya no contradice al párrafo del ticket activo.

## 0.13.3

**El agente ya no puede forzar un push de ninguna forma, y cada bloqueo muestra el comando que frenó. La instalación se ve de un vistazo, con la versión puesta.**

### Lo que cambia para ti

- **El agente ya no puede forzar un push de ninguna forma.** Hasta ahora `git push --force-with-lease` pasaba, y el guard hasta lo recomendaba, pero un lease sin `ref:sha` lo satisface cualquier `fetch`. Ahora bloquean siempre `--force`, `-f`, `--force-with-lease` en cualquier forma, `--force-if-includes`, `--mirror` y un refspec con `+`, también abreviados y también en un repo protegido. El mensaje te da la forma segura para correrlo tú: mira `git log <remoto>/<rama>` y corre `git push --force-with-lease=<rama>:<sha que esperas> <remoto> <rama>`.
- **Cada bloqueo y cada pregunta de un comando muestran el comando tal cual**, en la línea `Comando: «…»`. Uno de más de 300 caracteres se corta con «…».
- **Un hallazgo de la capa cita el fragmento que lo disparó** cuando la regla lo trae: `[T-02 CRITICAL] linea 4 en «MALO»: …`.
- **La instalación se ve sin abrir nada.** En el README, una línea «Instalar» lleva a cada CLI y al video, y la instalación de Claude Code, Codex y gentle-shell ya no está en desplegables. El comando de gentle-shell lleva el número de la versión, listo para copiar y pegar, también en la página y en `Doc/`.
- **La columna `tipo` de la matriz dice qué es cada código** (`CE`, `CC`, `PR`, `CR`, `MT` y `META`), en `/odd-ws:cerrar` y en `Doc/capas-y-reglas.md`.
- **`Doc/actualizar.md` lista por versión lo que se copia a mano de las plantillas.** Si tu instancia es de una versión vieja, ahí ves qué le falta a tu `CLAUDE.md`, a tu `pre-commit` o a la prueba de tus reglas. Esta versión no cambia ninguna plantilla.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El push forzado (I49):** el predicado `_opcion_forzada` reconoce toda opción forzada y sus prefijos. Lo usan las dos pasadas de `guard_comandos`, que ahora dan el mismo motivo. Sale el código del lease que cubría una ref.
- **El comando literal y el fragmento (el M3 de Maik):**
  - En `guard_comandos`, citan el comando `_mensaje`, `_preguntar` y `_mensaje_de_capa`, también en las preguntas por plazo vencido o por error interno.
  - En `writer_guard`, lo cita su `_mensaje`. En Codex y Pi, la nota del host va después de la cita.
  - El fragmento lo citan `verificar_capa._formatear` y `writer_stop._describir`, que también usa `revisar_turno`.
- **El chequeo de la entrega (I70):** en un push a `main` o a una etiqueta, `tools/entrega.py` compara con el `plugin.json` del commit:
  - la «Versión actual» del README;
  - la versión de la página;
  - cada `odd-ws--v…` del README, de `Doc/uso.md`, de `Doc/actualizar.md` y de la página;
  - la tabla de requisitos del README con la de la página.

  La página se lee de la rama local `gh-pages`, así que se commitea antes de empujar `main`; `CONTRIBUTING.md` suma esos pasos. Es una herramienta del repo: no cambia el plugin.
- **Cómo se validó:**
  - Un verificador independiente corrió 67 comandos de push en los tres CLI, con y sin repo protegido, contra la `0.13.2`. Las únicas diferencias son los push forzados que ahora bloquean y la cita del comando.
  - Probó el chequeo de la entrega en un repo de prueba con todos sus casos, y los chequeos de antes dieron la misma salida, byte a byte.
  - Las 52 suites de Python y las de node pasaron sobre el árbol integrado, y sus sondas quedaron como tests.
- Las decisiones están en `odd/tasks/huecos-chicos.md`.

## 0.13.2

**Actualizar el plugin ya no deja el doctor en FALTA, y la primera corrida del bootstrap y del doctor sale completa, en español y sin palabras internas.**

### Lo que cambia para ti

- **Después de actualizar, `plugin-root` se pone al día solo.** La ruta del plugin lleva la versión, así que hasta ahora cada actualización dejaba `plugin-root` en FALTA en cada instancia, y había que correr `--arreglar plugin-root` en todas; mientras tanto, el pre-commit corría las reglas de la versión vieja. Ahora la primera sesión que abres en la instancia anota en `workspace.local.json` la versión de esa sesión, y se lo dice al agente al arrancar. Vale desde esta misma actualización: la primera sesión con la `0.13.2` ya lo hace. Solo cambia una ruta que apunta a otra versión del mismo plugin: una carpeta con nombre de versión junto a la de la sesión, como las del caché. Una que anotaste a mano en otro lado, por ejemplo en un clon, queda como está. Con el hook `verificar_capa` apagado, el arreglo del doctor sigue ahí.
- **En «Lo detectado», la fila del repo sale completa siempre:** su «Qué significa» lleva el nombre del repo (`local.repos.mi-proyecto.path`). En la `0.13.1`, a veces quedaba `<repo>` sin llenar.
- **El título de cada comando que corren el bootstrap y el doctor va en español.** En la `0.13.1`, a veces salía en inglés.
- **La descripción del doctor en el autocompletado dice qué hace:** «Revisa tu máquina y esta instancia, dice qué falta y cómo arreglarlo», sin «(Capa 0)».
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **`plugin-root` (I75):** el `SessionStart` de `verificar_capa` llama a `odd_ws/raiz_del_plugin.seguir_al_vigente`, en Claude Code, Codex y Pi. Anota la carpeta del plugin de la sesión solo si no hay copia de emergencia, la anotada y la vigente tienen nombre de versión y la misma carpeta madre, son distintas y la vigente tiene `scripts/reglas.py`. Usa la misma escritura que `--arreglar plugin-root`, que pasó a ese módulo junto con `misma_carpeta` y `COPIA_DE_EMERGENCIA`. El pre-commit de la instancia y el ítem `plugin-root` del doctor no cambian.
- **Los skills:** la regla de la tabla del paso 3 del bootstrap dice que el `<repo>` de «Qué significa» se llena; el bootstrap y el doctor piden en español la descripción de cada comando; la descripción del doctor cambió; y el bootstrap escribe la spec con la herramienta de archivos, nunca con un heredoc ni con `echo`, porque en una corrida de prueba las barras invertidas de una ruta de Windows rompieron el JSON. Los tests de `bootstrap.tests.py` fijan las cuatro cosas.
- **Cómo se validó:** un verificador independiente simuló una actualización con dos versiones del plugin en un caché de prueba, con la versión vieja en disco y borrada: el hook anotó la nueva, el doctor dio `plugin-root` OK y el commit corrió las reglas de la versión nueva. Los casos fuera de la regla dejaron el archivo idéntico, y con la versión ya al día la salida del hook es la misma que en la `0.13.1`. Cuatro corridas reales del bootstrap con el plugin de la rama salieron con la fila del repo llena, todos los títulos de los comandos en español y el doctor en `0 FALTA, 0 AVISO`.
- Las decisiones están en `odd/tasks/pulido-instalacion.md`.

## 0.13.1

**El bootstrap muestra lo mismo en cada corrida y vuelve a proponer tus repos como del equipo.**

### Lo que cambia para ti

- **La pregunta en la raíz de un repo de código sale siempre igual, y en español.** El encabezado es «Ubicación», la pregunta termina en «¿Dónde la creo?» y las opciones son «Carpeta aparte (recomendado)» y «Dentro del repo». La carpeta aparte que propone es `<raíz>-ws`, al lado del repo.
- **La parte de arriba de la propuesta también es fija:** la misma línea de apertura, la tabla «Lo detectado» con sus filas en el mismo orden, el ensayo y, si hay, «Lo que pide atención» justo antes de «Lo que decides». Después del sí, la respuesta empieza directo con «La aplicación». En la `0.13.0` esa parte la redactaba el modelo y cambiaba de una corrida a otra.
- **Corrige una regresión de la `0.13.0`: el bootstrap proponía tu repo como propio (`own`).** Ahora, como antes, cada repo se propone del equipo, y la fila «Repos tuyos» lo dice: si uno es tuyo, lo dices en tu respuesta. Si creaste una instancia con la `0.13.0`, mira `workspace.config.json`: si un repo tiene `"own": true` y no es tuyo, quítalo y commitea el cambio.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El skill del bootstrap** escribe literales, en bloques `text` que el modelo pega como texto normal, la pregunta de la raíz (paso 2), la apertura, «Lo detectado», el ensayo y «Lo que pide atención» (paso 3), con `<…>` solo donde va lo variable. La fila de `own` dice «ninguno, todos del equipo» y la regla prohíbe inferirlo de que el repo sea local, no tenga remoto o lo haya creado el usuario. Los tests de `bootstrap.tests.py` fijan las tres cosas.
- **Por qué pasó:** en la `0.13.0` la fila decía `<ninguno, o cuáles>`, un hueco con el beneficio a la vista, lejos de la regla; el modelo lo llenó con el único repo en tres corridas de tres. Un `<…>` con una alternativa invita a llenarlo: un valor por defecto va literal.
- **Cómo se validó:** antes de publicar, tres corridas reales del bootstrap con el plugin de la rama salieron con la misma estructura y `"mi-proyecto": {}` en el commit, y la pregunta de la raíz salió literal.
- Las decisiones están en `odd/tasks/primera-impresion.md`.

## 0.13.0

**La propuesta del bootstrap deja a la vista lo que decides, el doctor se lee de un vistazo y una instancia nueva sale sin avisos por sus archivos de datos y configuración, el aviso de calibrar trae un comando que se corre tal cual, y todo el texto de odd-ws pasa a tuteo neutro.**

### Lo que cambia para ti

- **En el bootstrap, lo que decides queda a la vista.** La propuesta sigue siendo una sola parada, en este orden: lo detectado, el ensayo y, al final, el bloque «Lo que decides», con el perfil primero, después los tickets (un prefijo o el id de tu tracker) y tus repos (`own`), y la única pregunta justo debajo. En una terminal de unas 24 filas lo ves sin subir. El perfil se explica en una línea: si ya usas tu propia orquestación o revisión (por ejemplo, gentle-ai), `controles`; si no, `completo`.
- **Una instancia nueva no avisa por sus archivos de datos y configuración.** En el ítem `capas-cobertura` del doctor, los `.json`, `.jsonc`, `.yml`, `.yaml`, `.toml`, `.lock`, `.ini` y los archivos sin extensión (`.gitignore`, `Dockerfile`…) son esperados: la fila sale OK y los nombra con su conteo, con la nota de que un cambio en ellos lleva `/odd-ws:revisar` a modo `completo`. Una extensión de otro tipo, como un `.mjs` en un repo sin capa `js`, sigue dando AVISO, que ahora lista solo esas. `/odd-ws:abrir` hace la misma separación. El triaje de `/odd-ws:revisar` sigue contando igual: un cambio en un `.json` lo sigue llevando a `completo`. La ayuda de `capas-cobertura` (su línea `cómo:`) cambió solo su redacción.
- **El aviso de calibrar trae un comando que se corre tal cual.** Una regla sin calibrar avisa con el Python de tu máquina (`python` o `python3`, el que esté en el PATH), la ruta absoluta del `reglas.py` del plugin entre comillas, la capa y la carpeta real: la de una regla de la capa ya calibrada o, si no hay ninguna, la del primer repo de la capa. Primero corrige lo que la regla marcó, como dice el aviso: calibrar con el defecto todavía en el archivo lo cuenta como un acierto, y la regla sigue sin bloquear. Después, copia el comando y córrelo desde la raíz de la instancia, en Windows (cmd o PowerShell), Linux o macOS, aunque las rutas tengan espacios. Solo si no hay ninguna de las dos carpetas queda `<carpeta>`, para que pongas una.
- **El doctor se lee de un vistazo.** Su salida va en tres grupos, cada uno con su encabezado: «La plantilla (solo en un clon de odd-workspace-template):», «Tu máquina:» y «Esta instancia:». La línea de resumen (`0 FALTA, 1 AVISO`) sigue al final, que es lo que se ve sin subir. Los ítems y `--arreglar` no cambian.
- **`plugin-root` ya no muestra tu usuario.** En OK, la ruta del plugin sale desde tu home (`~` y el resto). Una FALTA y su arreglo la siguen mostrando entera, porque se copian, y `workspace.local.json` sigue guardando la ruta absoluta.
- **El doctor y el bootstrap responden siempre con la misma forma.** `/odd-ws:doctor` muestra su salida entera y tal cual en un bloque de código, con un comentario de una línea por cada FALTA y cada AVISO, o `Todo en orden: nada falta y no hay avisos.` si no hay ninguno. El bootstrap muestra igual la aplicación y el doctor, y cierra con «Lo que sigue», un texto fijo para cada perfil.
- **Todo el texto de odd-ws pasa a tuteo neutro:** las skills, los mensajes de los scripts y de los hooks, y la documentación. Las plantillas ya lo estaban.
- **En tu instancia no editas nada a mano.** La config y lo que generó el bootstrap no cambian. Después de actualizar, corre `/odd-ws:doctor` (en Codex, `$doctor`): la ruta del plugin lleva la versión, así que `plugin-root` puede salir en FALTA con la de la versión anterior, y su arreglo, `--arreglar plugin-root`, anota la nueva en `workspace.local.json`.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **La propuesta.** El paso 3 de `skills/bootstrap` abre con el orden de la respuesta y trae el bloque «Lo que decides» literal, en un bloque `text` que leen los tests de `bootstrap.tests.py`. El perfil, los tickets y `own` salieron de la tabla de lo detectado. Al completar una instancia, el bloque no va.
- **El comando de calibrar.** `calibracion.REGLAS_PY` sale de `__file__`. `calibracion.aplicar` y `modo_efectivo` suman un parámetro opcional `capas`, que `verificar_capa` llena con `config["layers"]`, para tomar el `path` del primer repo de la capa cuando ninguna regla está calibrada. Toda ruta va entre comillas dobles, y una barra invertida final se dobla, porque sin doblar `"C:\"` rompe cmd y Git Bash. El Python lo elige `calibracion.interprete()`: por su nombre, el primero que esté en el PATH (`python` y `python3` en Windows, `python3` en Linux y macOS), porque una ruta entre comillas al principio de la línea no la corre PowerShell; sin ninguno, `sys.executable` entre comillas, y sin él, `python3`. Así el comando no pide un `python3` que no existe en un Windows con solo `python.exe`, donde los hooks de Codex y Pi corren `python`. El aviso pide corregir los hallazgos antes de calibrar, porque el corpus de `--calibrar` incluye los archivos sin commitear; con aciertos en bloqueo, pide corregirlos o, si son falsos positivos, arreglar la regla. Un test de punta a punta copia el plugin a una ruta con espacios, corre el comando del aviso tal cual por el shell y comprueba que calibra y que después el hook bloquea. Quedan dos límites: el nombre de la capa va sin comillas, y una ruta UNC con espacios sigue fallando en Git Bash.
- **La cobertura.** `config_loader.cobertura_de_los_repos(config, versionados, controles=False)` devuelve `None` o `Cobertura(aviso, detalle)`, en lugar del texto del aviso, y los esperados están en `config_loader.ESPERADOS_SIN_CAPA`. La usan el doctor y `ticket.py --cobertura`, con el mismo detalle y la misma ayuda, también en `controles`. El triaje sigue contando por su cuenta, igual que antes; de `AYUDA_COBERTURA`, que comparte, cambió solo la redacción («si no, el aviso queda», porque «es esperado» chocaba con el sentido nuevo de los esperados).
- **El doctor.** `doctor.agrupar` arma los grupos al imprimir, con `DE_LA_PLANTILLA` y `DE_LA_MAQUINA`, y lo que no está en ninguno va a la instancia. `diagnosticar`, el orden de sus ids y las firmas de `chequear_*` no cambian. Un test descubre las filas de máquina de cada host por su interfaz pública (`chequeos` con el CLI de otro host) y falla si alguna no está en `DE_LA_MAQUINA`. La ruta de `plugin-root` la arma `doctor.desde_el_home`.
- **Las respuestas fijas.** `skills/doctor` trae la forma de su respuesta («Cómo presentarlo»), y `skills/bootstrap` muestra la aplicación tal cual en el paso 4, el doctor como su skill en el paso 5 y un cierre fijo por perfil en el paso 6. Los tests de `bootstrap.tests.py` fijan las tres cosas.
- **El tuteo.** `plugin/scripts/registro.tests.py` busca formas de voseo en las skills, los scripts, el shim, las plantillas, `Doc/*.md` y el `README.md`, con una lista de formas, una regla por terminación (las palabras agudas con tilde en `-á`, `-é` o `-í`, con o sin `s`, y los imperativos de la lista con un clítico sin tilde, como `tomalo`) y una lista de excepciones (`está`, `después`, `así`…), y falla si aparece alguna: un cambio futuro escrito en voseo se detecta solo. Los tests que leen frases de las skills pasaron al texto nuevo. Quedan fuera `odd/` y las secciones viejas del `CHANGELOG`.
- Las decisiones están en `odd/tasks/primera-impresion.md`.

## 0.12.1

**odd-ws le suma menos al prompt: nada en los subagentes de gentle-shell ni fuera de una instancia, y `revisar` y `cerrar` con un núcleo corto que sobrevive a la compactación.**

### Lo que cambia para ti

- **En gentle-shell, los subagentes no reciben nada de odd-ws:** ni el resumen del ticket activo, ni el aviso de config rota, ni las skills de odd-ws en su catálogo. Los guards siguen funcionando igual en ellos. Es lo mismo que ya pasaba en Claude Code, donde el inicio de la sesión no llega a los subagentes.
- **Fuera de una instancia, en Pi, las skills de odd-ws no se listan.** Igual las puedes correr con `/skill:<nombre>`, por ejemplo `/skill:bootstrap` para crear una instancia.
- **`revisar` y `cerrar` tienen un núcleo corto,** de unos 4.700 y 3.500 tokens, y el detalle en archivos que se leen solo en el paso que los necesita. En Claude Code, después de una compactación solo vuelven los primeros 5.000 tokens de cada skill: con la skill entera, `revisar` perdía el recibo y el rechequeo. Ninguna regla cambió; solo dónde está.
- **Las descripciones de las skills tienen la mitad de largo,** con el caso de uso primero. Ninguna cambia quién la puede invocar.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El shim de Pi** filtra `event.systemPromptOptions.skills` en `before_agent_start`: en un hijo (`GENTLE_PI_AGENTS_CHILD=1`) saca las skills del plugin y las de la instancia, y en el agente principal fuera de una instancia saca las del plugin. Compara la ruta escrita y la real, así que sobrevive a junctions, mayúsculas y barras. `pi.skills` se queda en el `package.json`, así que `/skill:<nombre>` sigue resolviendo. En el hijo, `session_start` y `session_compact` no lanzan Python, y `resources_discover` no publica nada.
- **Las references** viven en `skills/revisar/references/` y `skills/cerrar/references/`, se abren con compuertas explícitas en el núcleo y usan el marcador `<S>`, porque `${CLAUDE_PLUGIN_ROOT}` solo se reemplaza dentro del `SKILL.md`. Un chequeo mecánico comparó cada oración del archivo viejo con el núcleo y sus references. Los tests leen las dos partes y fijan el tamaño de cada núcleo.
- Las decisiones están en `odd/tasks/carga-en-el-prompt.md`.

## 0.12.0

**Puedes instalar solo los controles de odd-ws junto a otra orquestación, apagar un hook puntual, y las reglas por capa bloquean solo después de calibrarse.**

### Lo que cambia para ti

- **Corte duro: las reglas por capa no bloquean hasta calibrarlas.** Al actualizar, todo bloqueo de una capa o de un paquete pasa a aviso, con el motivo y el comando a correr. Para que una regla vuelva a bloquear, declara su `sembrado` en `REGLAS`, corre `reglas.py --calibrar <capa> <carpeta> --guardar` y commitea `.claude/registro/`. El paso a paso está en [Doc/actualizar.md](Doc/actualizar.md).
- **Una regla bloquea solo si** su módulo lo pide, atrapa su defecto sembrado, da 0 aciertos en el código existente y no cambió desde la calibración. Cualquier cambio en el módulo pide calibrar de nuevo, y un fin de línea distinto no.
- **El sembrado puede llevar ruta.** Además de un texto, puede ser `{"ruta": "Migrations/0001_alta.sql", "texto": "..."}`, así una regla que solo mira una carpeta, una extensión que no es la primera de la capa o el nombre del archivo también se calibra.
- **Las disputas.** Si un bloqueo está mal, crea `.claude/registro/disputas/<ID>.md` con quién la abre, qué bloqueo y por qué. La regla vuelve a avisar hasta que se arregle su chequeo y se borre el archivo. Ningún script abre una disputa solo.
- **Los paquetes de reglas** se calibran igual, contra la huella de su lock, y `--guardar` los calibra junto con la capa.
- **Instalar solo los controles.** Con `"profile": "controles"` en la config (el bootstrap te lo pregunta), la instancia trae los guards, las reglas por capa y el doctor, sin tickets, revisiones ni writers. El `CLAUDE.md` sale corto, para no chocar con la orquestación de gentle-ai, y el doctor no te propone apagar el RDD, porque ahí la revisión es la tuya. Para pasar a completo, quita la clave y corre `/odd-ws:bootstrap`.
- **Apagar un hook.** `"disabled_hooks"` en la config apaga los hooks que nombres: `verificar_capa`, `guard_comandos`, `revisar_turno`, `writer_guard` o `writer_stop`. El doctor te avisa cuáles están apagados, y el riesgo si uno es `guard_comandos`. Un valor inválido no apaga nada.
- Actualiza con los comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El modo efectivo** se calcula en un solo punto, `odd_ws/calibracion.py`, al final de `verificar_capa._verificar_archivo`; `writer_stop` y `revisar_turno` leen el resultado. El motivo de un aviso viaja en `aviso_por`, que el módulo no puede falsear. Un hallazgo sin `modo`, con un `id` que no es texto o sin fuente avisa con su motivo en vez de bloquear o de callar el hook.
- **La calibración** vive en `.claude/registro/calibracion.json`, versionado: por regla, la huella del módulo (sha256 con CRLF pasado a LF), si atrapó su sembrado, los aciertos, los que piden bloqueo, el corpus (repo, commit y ruta relativa) y la fecha. Los paquetes van en `paquetes`, aparte de las capas. Sin `--guardar`, la salida de `--calibrar` no cambia.
- **El perfil** se lee con un solo helper de `config_loader`, y cada generador filtra adentro de su `generar`. La plantilla reducida es `plugin/plantillas/CLAUDE.controles.md`, con una marca que el doctor usa en el ítem `perfil`.
- **`disabled_hooks`** se chequea en la decisión de cada hook, con `config_loader.hook_apagado`, en Claude Code, Codex y Pi. Un hook apagado deja pasar todo sin tocar el disco. El doctor suma el ítem `hooks-apagados`.
- **Los helpers de las pruebas que corren git** limpian el entorno, porque las suites corren dentro del pre-commit, que exporta `GIT_DIR`.
- Las decisiones de cada parte están en `odd/tasks/solo-controles.md` y `odd/tasks/reglas-observan.md`.

## 0.11.0

**El recibo registra solo lo que de verdad se revisó, con el modo que respalda el triaje de tu diff actual (issue #1), y el doctor apaga el RDD de gentle-ai solo en el clon de la instancia.**

### Lo que cambia para ti

- **Una bajada ya no vale con un triaje viejo.** Si editas algo después del triaje, el recibo te pide correrlo de nuevo antes de bajar a `rapido`, porque la edición pudo traer un riesgo real. Es el caso del issue #1.
- **El modo no baja sin `--bajada`.** Con un triaje guardado, el recibo no acepta un `--modo` más bajo que el que propuso, y en un rechequeo tampoco uno más bajo que el de la ronda anterior. Salvo en `completo`, ese triaje también tiene que ser el de tu diff actual.
- **Los archivos del ambiente local ya no impiden bajar.** El triaje ve todo el diff y el recibo cubre solo lo que revisaste: lo que el triaje vio y el recibo no cubre sale en un aviso, por si alguno era del ticket.
- **Reescribir un recibo con otro diff ya no pasa en silencio:** sale con 1 y te manda al rechequeo con `--previo`. Con el mismo diff conserva el sello y la bajada.
- **`--check` mira lo que entraría al commit,** el índice, y te dice el estado, el modo y la bajada del recibo. **`--sellar` no sella un recibo `pendiente`.**
- **`recibo.py --write --ticket` parte de la misma base que el triaje:** la del último sello del ticket.
- **El doctor apaga el RDD nativo solo en el clon de la instancia** (`--scope clone`), no en toda la máquina. Fuera de una instancia el ítem no aplica, porque ahí el RDD de gentle-ai es tu revisión.
- **El bootstrap da ejemplos de tracker** (Jira, Azure Boards, GitHub Issues, Linear) cuando te pregunta si usas uno.
- **Si tienes una revisión a medias** con un `triaje.json` de antes de esta versión, vuelve a correr el triaje: sin la huella del diff, la bajada y el piso del modo lo rechazan.
- Actualiza con los dos comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **La huella del triaje.** `triaje.py --json` suma a cada repo `sha256` y `sha256_por_archivo`, calculados con `recibo.calcular`. El recibo exige que cada archivo que cubre esté en el triaje con la misma base y la misma huella; los archivos o repos que el triaje vio de más solo salen en el aviso. Las carpetas (submódulos, repos anidados) quedan fuera de la huella, y un submódulo borrado entra como ausente.
- **El triaje se valida entero:** las seis señales, un modo que sea el que dan sus señales y sus archivos, y `sin_capa.unico_motivo_de_capas` recalculado desde los archivos. Las funciones compartidas viven en `recibo.py`.
- **Un archivo del taller triado por el `--repo` de la instancia** conserva su contraparte de la línea base, como con `--taller`.
- **Las rutas van a git como literales** (`--literal-pathspecs`, sin las variables `GIT_*_PATHSPECS`), y en Windows una ruta con otras mayúsculas se canoniza a la del repo antes de hashearla.
- **El rechazo de un triaje de otro diff** nombra cada repo del recibo con su base (`--repo <ruta>#<base>`), también los que un rechequeo hereda enteros.
- **El doctor:** `--arreglar rdd` corre `gentle-ai review mode disable --scope clone --cwd <repo>`. En una instancia fuera de git no hay arreglo automático, porque gentle-ai lo apaga por clon.
- La auditoría y sus decisiones están en `odd/tasks/integridad-del-recibo.md`.

## 0.10.1

**Un parche de pruebas: los tests de los enlaces pasan también en macOS. No cambia nada para ti.**

### Lo que cambia para ti

- **Nada.** El plugin hace lo mismo que en la `0.10.0`. Si ya la tienes, no hace falta actualizar; si actualizas, usa los dos comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **`ticket.tests.py`** resuelve con `realpath` la carpeta temporal de sus pruebas, como ya hacía `abridor.tests.py`. En macOS, el temporal `/var/folders/...` es un enlace a `/private/var/...`. Las rutas que calcula `ticket.py` desde la carpeta actual, o con `realpath` al abrir, salen como `/private/var`, y siete pruebas de los enlaces las esperaban como `/var`. Fallaban solo en el CI de macOS, después de publicar la `0.10.0`.

## 0.10.0

**La instalación sale limpia, `revisar` mide y explica lo que cuesta, Pi y Codex funcionan completos con Gentle 4.8, y los enlaces de un ticket se depuran y se abren desde cualquier cliente.**

### Lo que cambia para ti

- **El primer commit trae lo que es de la instancia.** Si `claude plugin install --scope project` ya escribió `.claude/settings.json` con lo mismo que escribiría el bootstrap, entra al primer commit. Antes quedaba afuera, y un clon del equipo no habilitaba el plugin. El `.code-workspace` de la raíz también entra si sus carpetas usan rutas relativas. Lo que no entra, el bootstrap te lo dice con su motivo.
- **`workspace.local.json` nunca entra a un commit,** aunque tu `.gitignore` no lo excluya, porque tiene las rutas de tu máquina.
- **En la raíz de un repo de código, el bootstrap pregunta antes.** Ahí la instancia quedaría en el git de ese repo, con el hook y el primer commit en su rama. Por eso te recomienda una carpeta aparte, y solo sigue ahí con tu sí. Esto corrige lo que decía la `0.9.1`: la instancia pierde su git solo en una subcarpeta de un repo, no en su raíz.
- **La propuesta de capas solo te ofrece sumar extensiones del mismo lenguaje**, como un `.js` a una capa `ts`, y no un `.json`.
- **Si `claude plugin marketplace add` falla** con «its source doesn't match its extraKnownMarketplaces entry», el marketplace ya está registrado: sigue con `plugin install`.
- **Cada revisión mide lo que cuesta.** Registra los turnos, el contexto, la salida y la caché de cada corrida, y en Claude Code también lo que le costó a la sesión principal. El anuncio de la siguiente revisión cita el último costo medido, y avisa si las corridas corrieron en serie. El consolidado cuenta los hallazgos por acuerdo y por severidad, y cada hallazgo cita el ID de la regla que rompe.
- **Puedes bajar un escalón, de `completo` a `rapido`,** cuando el triaje lo propuso solo por límites del instrumento (una señal inválida o un archivo sin capa) y el cambio no va a un líder. Lo decides tú, con un motivo que queda en el recibo. Nunca se baja si el triaje vio un riesgo real, y el recibo comprueba que el triaje sea del mismo diff.
- **«Sin capa» se explica.** El triaje y `/odd-ws:abrir` te dicen qué extensiones versionadas no tienen capa y que se arregla declarándola.
- **En Pi, `revisar` rescata los reportes enteros.** gentle-shell 4.8 corta a 16 KB la copia que le entrega al agente, y la mayoría de los reportes de diseño pasan ese tope. Ahora se leen de la tarea que guarda gentle-shell, con sus lecturas auditadas y su costo. Fuera de una sesión de gentle-shell, el rescate se corre con `--sesion ~/.gentle-shell/agent`.
- **En Codex, una revisión grande ya no se corta por el límite de hilos.** Una corrida que Codex rechaza por su límite de concurrencia se relanza cuando termina otra, y te avisa que la revisión va por tandas.
- **Los enlaces de un ticket se revisan y se abren desde cualquier cliente.**
  - `ticket.py --enlaces <id>` lista los enlaces del ticket, o de cualquier `.md`, numerados, con su ruta absoluta y los rotos aparte.
  - Pídele al agente que abra uno, o usa `/odd-ws:enlaces`, una skill nueva que el agente también puede usar por su cuenta. Te pregunta cuál y lo abre en tu escritorio, en Windows, macOS, Linux con escritorio o WSL. En una sesión remota no abre, y te dice por qué.
  - Un script o un ejecutable nunca se lanza: se muestra en su carpeta.
  - Con `--copiar`, las rutas van al portapapeles.
- **Los enlaces rotos aparecen solos.** Si el ticket activo tiene enlaces rotos, o con una ruta de tu máquina que se rompe en el clon de otra persona, el resumen del ticket te los muestra al arrancar la sesión. `/odd-ws:cerrar` los revisa antes de cerrar.
- **No tienes que regenerar nada.** Actualiza el plugin con los dos comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **El bootstrap (R7).**
  - **`--commitear`.** Suma lo que ya existía sin trackear ni ignorar:
    - `.claude/settings.json`, comparado como JSON canónico;
    - cada `*.code-workspace` de la raíz sin carpetas de la máquina: letra de unidad, `/`, `\`, UNC o `uri`.

    `workspace.local.json` nunca entra. Lo que queda afuera sale en una línea `no entró al commit <ruta>: <motivo>`.
  - **Los ignorados.** Se leen con `git check-ignore -z --stdin`: sin `-z`, git cita los nombres no ASCII, y un `.code-workspace` ignorado con un nombre como `facturación` hacía fallar el primer commit.
  - **`es_repo_de_codigo`.** Es una raíz que es el toplevel de su repo, con archivos en `HEAD` y sin `workspace.config.json`. Ahí el script sale con 2 sin escribir nada, también en el ensayo, salvo con `--confirmar-repo`. `--proponer` suma `repo_de_codigo` y `mismo_lenguaje`, con una sola familia: TypeScript con JavaScript.
- **El costo de revisar (R5).**
  - **`rescatar.py`.** Mide cada corrida desde su transcript (`odd_ws/transcripcion.py`), contando cada mensaje una vez por id. `--costo` escribe `corridas/costo.json`, con el modo, los motivos del triaje, las corridas, las líneas del diff, el `orquestador` y `en_serie`. `--ultimo-costo <ticket>` da la línea del anuncio.
  - **`recibo.py --bajada "<motivo>" --va-a-lider no`.** Baja solo de `completo` a `rapido`, contra el `entrada/triaje.json` de la revisión. Ese triaje tiene que ser del mismo diff: los mismos repos, con la misma base. El rechequeo hereda la bajada mientras siga en ese modo.
  - **El triaje.** Suma la clave `sin_capa` (`archivos`, `unico_motivo_de_capas` y `aviso`). El aviso de `capas-cobertura` vive en `config_loader`, y lo repiten el triaje y `abrir`.
- **Gentle 4.8 (R6).**
  - **`rescatar.py --host pi`.** Lee `<agentHome>/gentle-agents/tasks/<task_id>.json`, y `agentHome` es `GENTLE_PI_AGENT_HOME`, si no `PI_CODING_AGENT_DIR`, si no `~/.pi/agent`. Devuelve lo mismo que en Claude Code, más `tokens_total` y `costo_usd`, porque la tarea real no trae `usage`. Si una tarea falta, la skill recurre a `subagent_result`. La prueba en vivo en gentle-shell coincidió con el formato.
  - **`auditar_lecturas.py`.** Clasifica las lecturas de Pi (`read`, `grep` y `find`) como las de Claude Code.
  - **La línea `pi-agentes` del doctor.** Dice que no ve los overlays de herramientas de gentle-shell (#3223).
  - **El pre-commit del repo.** Frena un commit que agrega `<<<<<<<` y `>>>>>>>` en un mismo archivo (`odd_ws/marcadores.py`), y respeta `conflict-marker-size`. `git rebase --continue` no corre el pre-commit: `CONTRIBUTING.md` pide `git commit` en la parada.
- **Los enlaces (I61).**
  - **La regla.** La de enlace válido pasa a `odd_ws/enlaces.py` y la comparten `conocimiento.py`, `ticket.py` y el resumen del ticket activo.
  - **`--abrir <n>`** usa `odd_ws/abridor.py`, que decide con el entorno:
    - con `SSH_CONNECTION` o sin pantalla no abre, y sale con 1;
    - el abridor y la herramienta del portapapeles se buscan solo en las entradas absolutas del `PATH`, porque en Windows `shutil.which` mira primero la carpeta actual.
  - **La decisión de abrir.**
    - Usa la ruta real, y solo una lista de documentos, datos e imágenes se abre con su programa.
    - En Windows y WSL, una ruta con coma no se abre ni se muestra, porque `explorer` separa los argumentos por comas.
    - El código de salida de `explorer` no cuenta, porque suele ser 1 aunque haya abierto.
  - **La skill `enlaces`.** El procedimiento vive en `/odd-ws:enlaces`, sin `disable-model-invocation`, para que el agente lo encuentre cuando el usuario pide abrir o revisar enlaces. `abrir` crea tickets y sigue siendo solo del usuario.
  - **El resumen del ticket activo.** Marca las rutas de la máquina sin tocar el disco, porque una ruta UNC puede bloquear el hook.
- **Seguimientos de versiones anteriores.**
  - En Pi, una sesión bifurcada (`fork`) avisa de una config rota, como `resume`.
  - El ítem `codex-proyecto` del doctor acepta la clave del repo escrita con un alias.
  - El shim cuenta un `commondir` solo si su carpeta tiene `objects` y `refs`, como git.
  - En el modo memorias de `cerrar`, la corrección que pide `matriz.py` se muestra antes del sí, y el id se calcula igual que el script que lo asigna.
- **Las verificaciones.**
  - Cada cambio de riesgo tuvo un verificador independiente sobre copias aisladas: el bootstrap, la bajada y su cruce con el triaje, el rescate de Pi, el pre-commit y la apertura de enlaces.
  - Dos bloqueantes se corrigieron con su rechequeo: el `.code-workspace` no ASCII, y el `commondir` del shim.

## 0.9.1

**Un parche: el doctor de Pi deja de dar OK falsos, un writer de gentle-shell ya no corre sin guards en el repo de arriba, y la documentación dice dónde va la instancia.**

### Lo que cambia para ti

- **La instancia va en una carpeta aparte.** El README y la guía de uso ahora lo dicen claro: la instancia es una carpeta propia, con su propio git, al lado de tus repos de código. Apunta a tus repos por su ruta, sin tocarlos. Si la creas dentro de un repo de código, pierde su git: el bootstrap no le hace `git init`, ni configura el hook, ni hace el primer commit.
- **En gentle-shell (Pi), un writer ya no corre sin guards en el repo de arriba.** Si la instancia estaba dentro de otro repo y tenía una carpeta `.git` vacía o rota, el shim la tomaba como raíz git, mientras gentle-shell corría al writer en el repo de arriba. Ahora el shim mira el `.git` como lo hace git, y lo frena.
- **El doctor de Pi dice la verdad.** Antes daba OK en cinco casos en que Pi no cargaba el shim: tres enlaces o junctions que duplican el plugin, un `NaN` en el `settings.json` y un filtro escrito como `file://`. Ahora da el veredicto real. Además te avisa si la instancia está en una subcarpeta de su repo, donde gentle-shell no tiene writers.
- **No tienes que regenerar nada.** Actualiza el plugin con los dos comandos de [Doc/actualizar.md](Doc/actualizar.md).

### Detalle técnico

- **`hosts/pi.py`:**
  - La deduplicación de paquetes y la clave `extensions` de nivel superior usan la ruta real, como `getResourcePathKey` en Pi. En `toResolvedPaths`, Pi ordena por precedencia y descarta los duplicados, así que la primera copia gana aunque esté deshabilitada.
  - El `settings.json` se lee con `parse_constant`, que rechaza `NaN`, `Infinity` y `-Infinity` como `JSON.parse`.
  - Un patrón `file://` se normaliza a su ruta.
  - Con `git rev-parse --show-toplevel`, el ítem de gentle-shell da AVISO cuando la instancia está en una subcarpeta de su repo.
  - Los helpers que `pi.py` importaba de `codex.py` pasan a `hosts/base.py`, sin cambio de comportamiento.
- **`shim/pi.ts`:** `esCarpetaDeGit` cuenta una carpeta `.git` cuando se cumplen dos cosas:
  - `HEAD` es un archivo o un enlace, visto con `lstat`;
  - y hay un `commondir`, o bien `objects` y `refs`: carpetas en POSIX y de cualquier tipo en Windows, como acepta git for Windows.
  - Un `.git` que es archivo sigue igual.
  - **Quedan dos límites:** un `HEAD` cuyo contenido git rechaza, y un `commondir` que apunta a una carpeta que no existe (X18).
- **Los dos tests de plazo** (`test_correr_el_plazo_corta_un_comando_que_no_alcanza_a_terminar` y `test_un_git_que_pasa_el_plazo_se_informa_y_la_salida_sigue_en_cero`) corren un comando que duerme 30 s contra un plazo de 0.5 s. El corte ya no depende del tiempo.
- **Las verificaciones:**
  - El cambio del shim tuvo un verificador independiente, una tanda de corrección y un rechequeo ([multi-host](odd/tasks/multi-host.md), L60).
  - El doctor dio la misma salida que en la `0.9.0` en los casos de antes.
  - El CI pasó en Windows, Ubuntu y macOS.
- **Los estudios:** `odd/estudios/` trae cinco borradores para decidir: el costo de revisar, la calidad de los revisores, las reglas que cambian, `mold_source` y mudar la instancia a otra máquina.

## 0.9.0

**El primer uso pide menos pasos a mano, y revisar cuesta menos.** Todo sale de usar odd-ws en un ciclo real, de la instalación al cierre de un ticket.

### Lo que cambia para ti

- **El bootstrap, en una parada.**
  - Detecta tus repos y sus extensiones, y te muestra una sola propuesta, con cada término explicado. Un sí la aplica.
  - Deja el hook en LF con un `.gitattributes`, y hace el primer commit con el hook ejecutable, también en Windows.
  - Cierra con el siguiente paso: abrir tu primer ticket, o sembrar las reglas que tu repo ya tiene.
- **Los commits en la instancia.**
  - El agente commitea en la raíz de la instancia sin pedirte permiso cada vez, con `git add` por ruta y nunca push. Eso cubre el primer commit del bootstrap, el del ticket al abrirlo, el del cierre y el de la entrega.
  - Si prefieres aprobarlos, pon `"ask_before_commit": true` en `workspace.config.json`.
  - En los repos del equipo no cambia nada: cada commit se autoriza puntualmente.
- **Tus repos.** Un repo con `"own": true` es tuyo. Ahí `abrir` crea el worktree del ticket, y `cerrar` lo desarma si está limpio y su rama ya está en `origin`.
- **Los tickets.**
  - Sin tracker, `abrir` te propone el siguiente id (`T-1`, `T-2`…).
  - El ticket es el documento de trabajo. Uno grande suma `## Specs` y `## Tareas`, y todos tienen `## Seguimientos` para lo que queda para después.
  - Puedes trabajar desde la raíz, que es lo cómodo en VS Code. El ticket activo te llega como resumen al arrancar y después de cada `/compact`.
  - La conversación sigue en tu idioma después de compactar.
  - Los rituales (`abrir`, `cerrar`, `bootstrap`…) los escribes tú, y el agente te deja la línea exacta en vez de ofrecerte lanzarlos.
- **Revisar.**
  - Las rondas se numeran y nunca pisan una revisión anterior.
  - Cada unidad se revisa desde el commit sellado de la anterior, así que no se vuelve a revisar lo ya revisado.
  - Después de una corrección, el rechequeo mira solo lo que cambió o se sumó: una corrida de diseño más una por capa, también en `completo`. Su recibo cubre la unidad entera y se puede sellar.
  - Lo que el rechequeo encuentra y no es `CRITICAL` se deriva a `## Seguimientos`.
  - Te pide menos síes. El modo `0` corre sin preguntar, y aprobar una corrección aprueba su rechequeo.
  - Los revisores reciben las decisiones del ticket y no te las vuelven a discutir.
  - Los archivos que Python genera sin trackear (`__pycache__/`, `*.pyc`) ya no suben el modo.
- **Cerrar.** Si la entrega llega después del cierre, `cerrar` deja el ticket en `listo` sin repetir el cierre.
- **Las memorias.** `cerrar memorias` también lee las memorias que guardaste trabajando dentro de tus repos.
- **El doctor.** Te avisa de las extensiones de código que ninguna capa cubre, porque llevan la revisión a `completo`, y revisa que el hook esté en LF.

### Qué hacer en tu instancia

1. **Actualiza el plugin con los dos comandos** de [Doc/actualizar.md](Doc/actualizar.md). Sin `marketplace update`, te quedas en la versión anterior sin aviso.
2. **Copia lo nuevo de las plantillas** a tu `CLAUDE.md` y a `tickets/_plantilla/CLAUDE.md`, porque el bootstrap no las pisa. La lista está en [Doc/actualizar.md](Doc/actualizar.md#después-de-actualizar-las-plantillas-de-la-instancia).
3. **Corre `/odd-ws:doctor`.** Te avisa si al hook le falta el `.gitattributes` y qué extensiones no tienen capa.

### Detalle técnico

- **`bootstrap.py`:**
  - `--proponer` lee el `.code-workspace` y cuenta las extensiones con `git ls-files`.
  - `--commitear` hace el primer commit, con `git add --chmod=+x` para el hook.
  - El `.gitattributes` lleva `.githooks/* text eol=lf`, y el doctor revisa la línea en `instancia-eol`.
- **`config_loader.py`** valida tres claves opcionales: `tickets.prefix`, `ask_before_commit` y `repos.<r>.own`. `own` no puede ir junto con `agent_readonly`.
- **`ticket.py`:**
  - `--siguiente` da el siguiente id, contando también los tickets archivados.
  - `--activar` y `--desactivar` mueven la marca `.claude/estado/ticket-activo`.
- **`verificar_capa.py`:**
  - En la raíz, `SessionStart` inyecta un resumen del ticket activo: la cabecera sin las citas del molde, Objetivo, Specs, Tareas, Seguimientos y las últimas 5 entradas de la Bitácora.
  - Corre en `startup`, `resume`, `compact` y `clear`, en los tres CLI.
  - El tope de 12000 caracteres queda solo como red.
- **`recibo.py`:**
  - `--ronda` escribe en `revision/<fecha>-<modo>-<n>/`.
  - `--sellar` anota el commit que guarda lo revisado.
  - `--previo` escribe el recibo de un rechequeo, con `rechequeados`, `heredados` y `retirados`, desde la base del recibo previo.
  - `--derivado HALLAZGO=DESTINO` anota lo que se deriva.
  - Sin las opciones nuevas, la salida y los bytes del recibo son los de antes, según un diferencial contra la `0.8.0`.
- **`triaje.py`:**
  - La base de `--ticket` sale, en este orden, de la explícita, del sello más nuevo (si es ancestro de `HEAD` y más nuevo que el merge-base) o del merge-base.
  - Los archivos generados sin trackear salen en `generados`, fuera de la unidad.
- **`memorias.py --repo`** lee las memorias del proyecto de cada repo de la config.
- **El doctor** suma `capas-cobertura`.
- **Las skills:**
  - `revisar` suma la sección 9 (una corrección y un rechequeo) y las decisiones en el prompt.
  - `abrir` commitea el ticket.
  - `cerrar` suma la entrega después del cierre y el worktree de un repo propio.
- **Las verificaciones:**
  - Dos cambios tuvieron verificador independiente ([experiencia-de-uso](odd/tasks/experiencia-de-uso.md)):
    - los commits del bootstrap y de `cerrar`, con tres bloqueos corregidos y rechequeados;
    - la base sellada junto con el rechequeo, con un bloqueo de texto corregido y rechequeado (L40).
  - El CI pasó en Windows, Ubuntu y macOS.

## 0.8.0

**Las reglas de la capa corren aunque el agente escriba por la shell.**

### Lo que cambia para ti

- **El guard de comandos frena la escritura de un archivo de capa por la shell.** Funciona en los tres CLI, fuera de un writer. Si un comando deja contenido nuevo en un archivo de capa, se bloquea antes de correr: una redirección, `Set-Content`, `Out-File`, `cp`, `sed -i`, `python -c`… El mensaje manda a la herramienta de edición, para que el contenido pase por el primer toque y las reglas.
  - Siguen pasando borrar, vaciar y sacar un archivo de la capa.
  - Para renombrar un archivo que ya está en git, usa `git mv`.
- **Al terminar cada turno, se revisa lo que cambió.** Los archivos de capa que cambiaron durante el turno del agente principal pasan por las reglas, sin importar cómo se escribieron: con un script, con git o con una ruta en una variable.
  - Solo cuentan las líneas nuevas del turno, y también entra lo que se commiteó en el turno.
  - Con un bloqueo, el agente sigue una vez para corregirlo.
  - La revisión no sabe quién escribió el cambio. Si editas un archivo de capa mientras el agente trabaja, el agente recibe la vuelta con el pedido de avisarte y no tocarlo.
- **En Codex, confía los dos hooks nuevos.** Al abrir Codex, `/hooks` pide confiar `UserPromptSubmit` y `Stop` de odd-ws. Sin eso, la revisión del fin del turno no corre. El ítem `codex-hooks` del doctor lo avisa.
- **Cada mensaje cuesta un poco más.**
  - El inicio y el fin del turno lanzan un proceso de Python cada uno: unos 400 ms con dos repos, y unos 200 ms fuera de una instancia.
  - Cada comando de shell suma unos 30 ms en el guard.
- **No tienes que regenerar nada.** Los hooks vienen con el plugin.

### Detalle técnico

- **`writer_guard.escrituras()`** usa el mismo parser que `destinos()`, que no cambia, y devuelve solo los destinos que reciben contenido.
  - En PowerShell lee `-Path`, `-LiteralPath`, `-FilePath`, `-PSPath` o `-LP`, y en `New-Item` también `-Name`.
  - En Python toma el destino de cada llamada que escribe.
  - `guard_comandos` la combina con `config_loader.clasificar`, después de la capa 1 y antes de la capa 2. Un diferencial de 8556 casos contra la 0.7.0 no dio regresiones.
- **`revisar_turno.py`** es el hook nuevo de inicio y fin de turno: eventos `InicioTurno` y `FinTurno`, y capacidades P11 (`degradado`: si el hook falla, el turno cierra igual) y P12 (`soportado`).
  - La foto vive en `.claude/estado/turnos/<sesión>/` y sale de `git status --porcelain=v2 --branch`, que da también el HEAD de cada repo.
  - Si el HEAD avanzó durante el turno, lo commiteado se mide contra el commit viejo con `verificar_archivo(contra=...)`, un parámetro opcional que por defecto es `HEAD`.
- **Por host:**
  - **Claude Code:** `UserPromptSubmit` y `Stop`, con `decision: block`.
  - **Codex:** los mismos eventos, por JSON con exit 0. Un `UserPromptSubmit` de un subagente no saca foto.
  - **Pi:** `before_agent_start` y `agent_before_settle` del padre. Cada grupo de `hooks.pi.json` nombra su agente (`writer` o `principal`), y el shim los compara exactos.
- **Un writer en curso** queda fuera de la revisión solo si el host avisa que hay trabajo en segundo plano (`background_tasks` de Claude Code). Esos archivos los revisa `writer_stop`.
- **El doctor** cuenta los hooks nuevos, pide la confianza de los dos handlers en Codex y, en Pi, revisa la cobertura por agente.
- **Lo que no se ve:** lo que el guard y la revisión no alcanzan está en el «No ve» de `Doc/diseno.md`.
- **Las verificaciones:** las dos partes tuvieron un verificador independiente y una prueba de humo en vivo en los tres CLI (`odd/tasks/capa-por-shell.md`, L12-L14 y L20-L23).

## 0.7.0

**Paquetes de reglas importables desde git, y una guía para trabajar en equipo.**

### Lo que cambia para ti

- **Paquetes de reglas.** Con `/odd-ws:paquetes` importas a una capa de tu instancia las reglas de un repo git, fijadas a una etiqueta. Se copian a `.claude/reglas/paquetes/<nombre>/`, y un lock guarda la fuente, la etiqueta y su commit. Sus reglas corren junto a las tuyas, el primer toque muestra sus no-negociables y el pre-commit corre su suite. Importar nunca ejecuta código del paquete: lo lees en el diff antes de commitear. Cómo se escribe y se publica uno está en `Doc/capas-y-reglas.md`.
- **El doctor suma el ítem `paquetes`.** Sin paquetes sale NO APLICA y nada más cambia. Con paquetes revisa el lock, que nadie haya editado a mano lo copiado, los prefijos y los enlaces.
- **Una guía para compartir una instancia en equipo,** en `Doc/equipo.md`: qué viaja en el repo, qué hace cada dev al clonar, cómo se gradúa y se revisa la matriz en un pull request, y cómo encaja engram.
- **`/odd-ws:cerrar memorias` reconoce lo que ya graduó un compañero.** El origen de una memoria de engram es ahora su `sync_id`, que es el mismo en todas las máquinas. Las filas anteriores, con el número de la memoria, se siguen reconociendo en la máquina que las escribió.
- **No tienes que regenerar nada.** Si quieres la skill nueva en la lista de skills del `CLAUDE.md` de tu instancia, agrégala a mano: el bootstrap no pisa un archivo que ya existe.

### Detalle técnico

- `odd_ws/paquetes.py` (interno, fuera de `PUBLICO`) lee y valida el lock `.claude/reglas/paquetes.json` y el manifiesto `odd-ws-paquete.json`, calcula la huella (sha256 de la lista blanca, con CRLF normalizado) y detecta enlaces, junctions y choques de prefijo.
- `verificar_capa` corre cada paquete de la capa aislado: uno roto no calla a la capa ni a otro paquete. Solo el hook aísla también el módulo de la capa (`verificar_archivo(aislar_la_capa=True)`); la compuerta del writer sigue viendo su excepción. El primer toque suma el `no-negociables.md` de cada paquete, por nombre.
- `reglas.py --test` corre la suite de cada paquete en su propio proceso (`python -I`, tope de 300 s). `matriz.py` valida la matriz de cada paquete contra sus archivos (`chequeo`, `pasiva`, `evidencia` y `descarte`). Un lock roto, o un prefijo de paquete igual al de una capa, sale con 2.
- `paquetes.py` (`importar`, `actualizar`, `quitar` y `listar`, con `--ensayo`) resuelve la etiqueta con `ls-remote --tags`, clona solo esa etiqueta fuera de la instancia y exige que `HEAD` sea su commit. Rechaza enlaces y submódulos en la etiqueta, una URL con credenciales y un destino enlazado. Git corre sin prompts (`GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never`) y solo con los protocolos file, https, ssh y git. Una fuente local se guarda absoluta, con un aviso.
- En `/odd-ws:cerrar memorias`, el origen de engram es `memoria:engram-<sync_id>`, con el id numérico como respaldo, y el chequeo de reconocimiento acepta los dos.
- Sin lock, la salida de cada comando es la misma que en la 0.6.2, salvo la fila nueva del doctor (diferencial de 57 escenarios).

## 0.6.2

**Un hueco del guard en Codex y una compuerta del writer que lee mejor el cierre.**

### Lo que cambia para ti

- **El guard de comandos bloquea el parche de Codex aplicado por la shell.** En Codex, cuando la herramienta de edición fallaba, un agente podía escribir un archivo con `codex.exe --codex-run-as-apply-patch`, y los chequeos de capa no corrían. Ahora ese comando se bloquea en los tres CLI, con un mensaje que pide usar la herramienta de edición.
- **La compuerta del writer lee mejor el cierre.** Reconoce los campos escritos con tilde o mayúscula (`límites:`, `Verificación:`). Una línea de la lista que empieza con el nombre de otro campo ya no lo pisa. Y en `limites`, ni `n/a`, ni `nada`, ni `none`, ni `no aplica` valen como límite, igual que `ninguno`. No tienes que regenerar los writers.

### Detalle técnico

- `guard_comandos` (capa 1) bloquea `--codex-run-as-apply-patch` cuando va como argumento, también dentro de `bash -c` y `powershell -Command`. Nombrado dentro de comillas, por ejemplo en un mensaje de commit, no bloquea.
- `writer_stop.parsear_resultado` normaliza el mensaje a NFC y compara los nombres de campo sin tildes y en minúscula. Dentro de `verificacion` o `limites`, una viñeta con el nombre de un campo ya visto queda como entrada. `NINGUNO_RE` suma `ningún límite`, `nada`, `n/a`, `none`, `no aplica` y `sin límites`, solo como frase completa (seguimientos F1, F2 y F4 de `odd/tasks/limites-en-el-cierre.md`).
- La nota P9 del manifiesto de Pi (`odd_ws/hosts/pi.py`) registra que la instalación desde la fuente git se probó a mano con la 0.6.1, y que el ítem `pi-plugin` del doctor dio OK.
- La nota P5 registra que la acción `seguir` de la compuerta se probó en vivo con la 0.6.1: frenó una vez a un writer que cerró sin el bloque de resultado, y el writer volvió a cerrar con el bloque completo.

## 0.6.1

**Dos correcciones del primer toque,** encontradas al grabar odd-ws en gentle-shell.

### Lo que cambia para ti

- **Una capa recién generada ya no recibe el texto de ejemplo como reglas.** Mientras no escribas los no-negociables de una capa, la primera lectura no inyecta nada y la primera edición pasa. Antes, el texto de ejemplo de la plantilla llegaba como si fueran reglas y bloqueaba la primera edición. No tienes que hacer nada en tu instancia.
- **En gentle-shell, lo que odd-ws suma a un resultado ya no se confunde con el resultado.** Los no-negociables y los motivos de un bloqueo llegan después de la línea «[odd-ws] Lo que sigue no es parte del resultado de la herramienta: lo agrega odd-ws.». Antes llegaban pegados al final del archivo leído, y un modelo los tomó como parte del archivo.

### Detalle técnico

- `verificar_capa.no_negociables` compara el bloque, sin contar espacios ni saltos de línea, con el de `plugin/plantillas/capa.md` renderizado para la capa (`odd_ws/capas.relleno_de_la_plantilla`). Si coinciden, la capa no tiene no-negociables. La plantilla tuvo un solo texto desde que existe, así que la comparación cubre toda instancia generada.
- En el shim de Pi, `conTexto` antepone una línea en blanco y la marca al texto que agrega, sea contexto, bloqueo o falla. Los proveedores de `pi-ai` juntan los bloques de texto de un resultado con un salto de línea, así que sin la marca el texto quedaba pegado al resultado.

## 0.6.0

**Soporte para gentle-shell (Pi).** Una instancia puede trabajarse también desde gentle-shell, que es Pi con subagentes. Los guards, el primer toque, las reglas de las capas y la compuerta de los writers corren con los mismos scripts. Se probó a mano en Windows, con gentle-shell 4.8.0 y Pi 1.5.2.

### Lo que cambia para ti

- **`hosts` acepta `pi`.** Con `pi` declarado, la instalación genera `.pi/agents/*.md` a partir de los mismos agentes, y el doctor revisa Pi. Sin `pi`, nada cambia en Claude Code ni en Codex.
- **El paquete de Pi se instala desde git o desde un clon:** `gentle-shell install git:github.com/sebasgc0399/odd-workspace-template@odd-ws--v<versión>` o `gentle-shell install <ruta del clon>`. No está en npm. El README explica el home aislado de gentle-shell y `--link`.
- **Abre gentle-shell en la raíz de la instancia y dale confianza con `/trust`.** gentle-shell solo lee los agentes de `<cwd>/.pi/agents`, y sin confianza no llegan las skills de la instancia. Las del plugin se invocan con `/skill:<nombre>`, por ejemplo `/skill:doctor`.
- **Preguntar necesita pantalla.** Con pantalla, un comando dudoso pide tu confirmación; sin ella, se bloquea con el motivo.
- **Los writers necesitan gentle-shell.** Con Pi a secas no hay subagentes, y el doctor lo avisa. La tarea de un writer no puede empezar con `/`: Pi la expandiría, y el writer correría sin guards.
- **El writer corre en la raíz de la instancia.** odd-ws bloquea su lanzamiento si gentle-shell lo correría afuera o en otra instancia: con un `repository_root` o un `workspace_root` fuera de la instancia, con un worktree dentro de ella que trae su propia config, o sin ellos si la instancia está en una subcarpeta de su repo git. Relánzalo sin esos campos: el writer edita tus repos por su ruta absoluta. En gentle-shell, la instancia tiene que ser la raíz de su repo git, o no estar en ninguno.
- **Los guards de comandos cubren las tres herramientas de shell de gentle-shell:** `bash`, `bash_background` y `monitor`, además de `powershell`. Las dos nuevas corren un comando en segundo plano con el mismo bash que `bash`, y antes pasaban sin guard.
- **`/skill:doctor` en Pi revisa** la versión de Pi (1.5.0 o más), gentle-shell, que el paquete cargue el shim, la confianza del proyecto y los `.pi/agents`. `--arreglar pi-agentes` los genera o los pone al día.
- **Las skills en Pi:** sus comandos usan `${CLAUDE_PLUGIN_ROOT}`, que Pi no define, así que la extensión la define al cargarse, con la carpeta del plugin, si no estaba.

### Detalle técnico

- **`odd_ws/hosts/pi.py`:** el adaptador de Pi, con su manifiesto de capacidades. Sin pantalla, preguntar se degrada a bloquear. P3, P5 a P7 y P10 son `degradado`; P1, P2, P4, P8 y P9, `soportado`.
- **`plugin/shim/`:** una extensión TypeScript sin dependencias ni build. Lanza los scripts de Python sin shell, les pone un timeout y falla cerrada en pre. `nucleo.ts` es neutral, para que lo reuse otro host. Los hooks están en `hooks/hooks.pi.json`, con su test de paridad contra `hooks.json`.
- **El writer en gentle-shell:** el padre marca la tarea de `subagent_run` con el nombre del writer, y el hijo corre `writer_stop` en `agent_before_settle`, con la bitácora de `writer_guard`. Antes de marcarla, el padre calcula el `cwd` que le daría gentle-shell al hijo y bloquea si la instancia que encontrarían sus guards no es la del padre.
- **`bash_background` y `monitor`:** `pi.py` las lee como shell POSIX, `hooks.pi.json` les corre `writer_guard` y `guard_comandos`, y el doctor exige esa cobertura.
- **`package.json` en la raíz del repo:** es el paquete de Pi. Va en la raíz porque Pi instala un repo git entero y no admite un paquete en una subcarpeta. Es privado y no tiene dependencias ni scripts. Su versión sube con los dos `plugin.json`: lo exige un test.
- **El doctor de Pi:** los ítems `pi`, `gentle-shell`, `pi-plugin`, `pi-confianza` y `pi-agentes`; `hooks-host` revisa también la forma de `hooks.pi.json`. `pi-plugin` calca la resolución de paquetes de Pi y no cuenta una fuente `npm:`.
- **El pre-commit y el CI** corren también las suites `*.test.ts` del shim, con Node 22.18 o más (el CI usa 24).

## 0.5.0

**El cierre del writer dice también qué no demuestra lo que corrió.** La idea viene del video «Un test en verde puede estar mal», de RefactorIA Devs, con su cadena afirmación → prueba → resultado → límite, que compartió Denver2828. odd-ws ya exigía el resultado (`verificacion:`); ahora exige también el límite.

### Lo que cambia para ti

- **El bloque `## Resultado` del writer suma `limites:`**, con al menos una línea por cada cosa que su verificación no demuestra: un caso que ningún test cubre, otro sistema operativo, una integración que no corrió, los datos reales. Una suite verde demuestra los casos que ejecuta. Nada más. `ninguno` no vale.
- **Después de actualizar, corre `/odd-ws:doctor`** (en Codex, `$doctor`) y regenera los writers que siguen en la plantilla anterior: `--arreglar writer-<capa>` y, si usas Codex, después `--arreglar codex-agentes`. Un writer que quede en la plantilla anterior cierra sin `limites:`, se come el único bloqueo de la compuerta y pasa en el segundo cierre, hasta que lo regeneres. Los pasos están en `Doc/actualizar.md`.

### Detalle técnico

- **`writer_stop.py`:** `limites` entra en `CAMPOS` y en la `PLANTILLA`, se lee como lista igual que `verificacion` (también en la misma línea) y no valida si falta, si está vacío, si conserva el placeholder o si solo dice `ninguno` o `ninguna`. Queda en el sidecar del writer, en `resultado.limites`. En Codex vale lo mismo: la compuerta lee el último mensaje igual y la bitácora no cambia.
- **La plantilla del writer pasa a la v2** (`odd-ws-plantilla: 2`), con su huella nueva y los snapshots por capa actualizados. Los revisores siguen en la v1. Los TOML de Codex se derivan del `.md`, así que llevan la v2 al regenerarse.

## 0.4.1

**Los guards ven más formas de escribir el mismo comando.** Un force push o un borrado que el agente escribe dentro de un shell, con la ruta completa de git o con un escape de PowerShell ya no pasa sin el chequeo. No tienes que cambiar nada en tu instancia.

### Lo que cambia para ti

- **El guard de comandos bloquea también lo que el agente le pasa a un shell:** `bash -c '…'`, `sh -c`, `powershell -Command "…"`, `pwsh -c`, `cmd /c "…"`, `eval '…'`, `iex '…'` e `Invoke-Expression`, también detrás de `sudo`, `docker run` o `xargs`. Lo mismo con git llamado por su ruta: `& "C:\Program Files\Git\cmd\git.exe" push --force`. Un texto que solo menciona el comando sigue pasando: un mensaje de commit, un `echo` o el argumento de un script.
- **Lo que puede empezar a bloquear:** un borrado fuera del scratch dentro de un contenedor (`docker exec app sh -c 'rm -rf /app/tmp'`) bloquea igual que si se escribiera directo. Si es deliberado, córrelo tú a mano.
- **En PowerShell,** un backtick dentro de una palabra (``g`it push --force``) ya no esconde el comando, en Claude Code y en Codex.
- **Dentro de un `writer-<capa>`,** una escritura que sale del scratch hacia un repo bloquea como cualquier escritura sobre el repo, también cuando sale por `.\.`, por un enlace seguido de `..` o con `Join-Path` y `[IO.Path]::Combine`.
- **En Linux y macOS,** un `..` después de un enlace se resuelve donde apunta el enlace, como lo hace el sistema, al decidir qué repo toca un comando.
- **Qué frenan y qué no:** la guía de hooks (`Doc/hooks.md`) dice ahora que los guards frenan los errores y los atajos del agente, no a un agente que intenta esquivarlos a propósito.

### Detalle técnico

- **`guard_comandos.py`, capa 1:** lee el primer argumento que un shell recibe como comando (después de `-c`, `-Command` o `/c`, o el de `eval`, `iex` y `wsl`), hasta dos niveles, sin los cuerpos de heredoc que no recibe un shell. Una ruta entre comillas que termina en `git` o `git.exe`, en la posición del comando, cuenta como `git` en una pasada aparte que solo suma bloqueos.
- **`guard_comandos.py`, escapes:** en el dialecto PowerShell, una segunda pasada sobre el texto sin backticks, que respeta las comillas simples y los here-strings. En Bash, una pieza con `\` fuera de comillas no cuenta como scratch, en ningún sistema.
- **`writer_guard.py`:** lee una pieza de Bash con `\` como separador y como escape (con un tope, y falla cerrada al pasarlo), decide `Join-Path` y `[IO.Path]::Combine` con la ruta resultante, y sigue el `cd` de Bash como lógico (salvo con `cd -P`, `set -P` o `set -o physical`), con todas las carpetas posibles cuando no se puede saber cuál es.
- **`odd_ws/rutas.py`:** en POSIX, `ubicar` deja los `..` para `realpath`. En Windows el `..` sigue siendo texto, que es lo que hace Win32. La capa 2 pregunta si una mención toca un repo marcado con la lectura física o con la lógica.
- **Fuera de alcance, documentado en `Doc/diseno.md`:** una palabra partida con comillas o escapes, un comando en una variable de PowerShell, `Start-Process`, los decodificadores, `-EncodedCommand`, un texto que llega a un shell por una tubería y las sustituciones entre comillas dobles.

## 0.4.0

**Graduar las memorias del proyecto.** `/odd-ws:cerrar` puede sacar candidatos de las memorias del proyecto, además de los del ticket. La idea de usar las memorias como fuente de candidatos viene de las skills de observaciones de Denver2828 ([gentle-contribution-skills](https://github.com/Denver2828/gentle-contribution-skills)).

### Lo que cambia para ti

- **`/odd-ws:cerrar memorias`** gradúa a la matriz las reglas que ya están en la memoria en archivos de Claude Code y, si la tienes, en engram. Te muestra la fila, la regla y la evidencia exactas antes de escribirlas, sin copiar la memoria ni nombrar personas, y lo que no apruebas no te lo vuelve a proponer mientras el `modified` de la memoria no cambie.
- **El cierre de un ticket** termina con una línea: cuántas memorias quedan sin triar.
- **En Codex,** la memoria en archivos de Claude Code no está disponible: el modo sigue con engram, si está.

### Detalle técnico

- **`memorias.py`** lista las memorias `feedback` (y las `project` con `--con-project`) con su estado: `graduada`, `ilegible`, `cambiada`, `descartada`, `vista` o `nueva`. Si no encuentra el directorio de memoria, sale con 2 y nombra la ruta que probó.
- **El registro local** de lo visto y lo descartado vive fuera del repo, en `~/.odd-ws/memorias/<proyecto>.json`, y lo escribe `--registrar` después del sí.
- **engram** lo consulta la skill, con `scope: project` y `limit: 20`, y declara su cobertura como parcial. Su origen en la matriz es `memoria:engram-<id>`.

## 0.3.1

**Soporte para macOS y Linux.** Hasta esta versión, los hooks llamaban a `python`, que macOS, Ubuntu y Debian no traen de fábrica: ahí no arrancaban, y los guards dejaban pasar sin el chequeo. Por ahora lo prueba el CI; nadie lo probó a mano todavía.

### Lo que cambia para ti

- **macOS y Linux:** los hooks arrancan con `python3`, el único que traen de fábrica macOS, Ubuntu y Debian. Los guards cierran además formas de esquivarlos propias de esos sistemas (el detalle, abajo).
- **Si Python no arranca, Claude Code bloquea.** Con Claude Code 2.1.295 o más, la herramienta se bloquea con el error en vez de pasar sin el chequeo.
- **Windows con el instalador clásico de python.org, winget o choco:** no crean `python3`, así que en Claude Code las herramientas quedan bloqueadas hasta que lo instales con el Python install manager o la Microsoft Store. `/odd-ws:doctor` te dice qué falta y cómo arreglarlo.
- **`/odd-ws:conocimiento --claims` funciona en macOS,** y rechaza formas de `uniq` y `sort` que escribían archivos, también en Windows.
- **`/odd-ws:doctor` en macOS** ya no marca FALTA en `plugin-root` cuando la ruta apunta al mismo plugin escrito de otra forma.
- **Si tu instancia ya existe y usas macOS, Ubuntu o Debian:** su `.githooks/pre-commit` sigue llamando a `python`. Copia encima el de `plugin/plantillas/pre-commit`, que prueba `python3`, `python` y `py`.

### Detalle técnico

- **El arranque de los hooks:**
  - En Claude Code 2.1.295 o más, los hooks de pre y post van con `onFailure: "block"`.
  - Codex lanza `python3`, y `python` en Windows.
  - `/odd-ws:doctor` revisa el intérprete que lanza cada host declarado y da el arreglo.
- **Los guards en macOS y Linux:**
  - En macOS, un push o un commit sobre un repo protegido escrito con otras mayúsculas o en otra forma Unicode ya no pasa.
  - La excepción del scratch reconoce el de Claude Code en cada sistema: `/tmp/claude-<uid>` en macOS y `<TMPDIR>/claude-<uid>` en Linux. Un borrado ya no se escapa del scratch por un enlace seguido de `..` ni por `.\.`.
  - `git -C //<repo>` ya no esquiva la capa 2.
- **`/odd-ws:conocimiento --claims`:** en macOS, las afirmaciones corren sin `/usr/bin/timeout`. La lista blanca cierra formas de `uniq` y `sort` que, con el getopt de BSD (también el de Git for Windows), escribían archivos.
- **`auditar_lecturas`** ve una lectura prohibida aunque la ruta pase por un enlace.
- **El doctor:** `plugin-root` compara la forma canónica y, si no alcanza, `samefile`.
- **Fuera de Windows:** `scriptdom.ps1` ya no busca la DLL en `C:\Program Files`. Sin `-Dll`, sale con 3 (falta la DLL) en vez de un error.

## 0.3.0

- **Soporte para Codex CLI.** El plugin trae su manifiesto para Codex (`.codex-plugin/plugin.json`) y sus hooks (`hooks/hooks.codex.json`). Los hooks corren con `--host codex` y bloquean por JSON, también en Windows. En Codex, cada hook necesita tu confianza en `/hooks`, y en la 0.167 la vuelve a pedir con cada actualización del plugin.
- **`hosts` en `workspace.config.json`.** Declara los CLI del workspace, por ejemplo `["claude-code", "codex"]`. Sin la clave, el workspace es solo de Claude Code y nada cambia. Con `codex`, la instalación genera `.codex/agents/*.toml` a partir de los mismos agentes, y `.codex/config.toml` para que Codex lea los `CLAUDE.md`.
- **`/odd-ws:doctor` por host.** Con Codex declarado, revisa:
  - la versión, el plugin y la confianza de los hooks y del proyecto;
  - `.codex/config.toml` y los agentes TOML: `--arreglar codex-config` y `--arreglar codex-agentes` los generan o los ponen al día a partir del `.md`.

  `hooks-host` avisa si un hook tiene el `--host` mal puesto.
- **Writers en Codex.**
  - **La compuerta de cierre:** también funciona en Codex. Los archivos y comandos del writer salen de una bitácora que anota `writer_guard`.
  - **El primer toque:** frena también a sus writers.
  - **Codex 0.167 o más:** hace falta para lanzar un writer por su rol.
  - **En Windows:** un writer que escribe en los repos de las capas necesita `[windows] sandbox` y esos repos como `writable_roots` en la config de Codex. Ver `Doc/diseno.md`.
  - **Pendiente conocido:** con el sandbox `unelevated`, la medición de líneas reales del writer da 0/0.
- Para leer la config de Codex, el doctor necesita Python 3.11 o más.

## 0.2.2

- `/odd-ws:doctor` marca gentle-ai, engram, jq y el `credential.helper` de git como **AVISO opcional**, no como FALTA: el plugin no los necesita.
- La plantilla del `CLAUDE.md` de la instancia explica qué ajusta del ODD de gentle-ai si también lo usas.

## 0.2.1

- El triaje cuenta los consumidores en la base explícita de un repo sin remoto (`--repo RUTA#BASE`).
- `/odd-ws:abrir` crea la rama con `--no-track`, y `/odd-ws:revisar` ya no anuncia «otro orden» cuando el cambio tiene un solo archivo.

## 0.2.0

- Las skills del ciclo de un ticket: `/odd-ws:abrir`, `/odd-ws:revisar` y `/odd-ws:cerrar`.
- Los revisores leen el `CLAUDE.md` del ticket desde el disco, el recibo distingue `limpio`, `pendiente` y `con-hallazgos`, y `/odd-ws:cerrar` no repite el id de una regla.
