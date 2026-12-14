# Cómo mostrar el ensayo

El ensayo del paso 3 se muestra **agrupado**, no línea por línea, con los grupos fijos de la parte de arriba:

- por capa: su writer, su revisor, su skill, su regla y la prueba de la regla;
- lo común: la config, `.gitignore`, `.gitattributes`, el `CLAUDE.md`, la plantilla del ticket, el revisor de diseño, los criterios, la tabla de reglas (la matriz) y la evidencia de cada regla, los `settings.json` y el `pre-commit`. En `controles` no salen los writers, los revisores, el revisor de diseño, los criterios ni la plantilla del ticket, ni sus derivados de Codex y Pi, y el `CLAUDE.md` es el reducido;
- git: `git init` si hace falta, `core.hooksPath` y el primer commit;
- **aparte y tal cual**, bajo «Lo que pide atención», las líneas que piden atención: `ya existe …`, `falta en .gitignore: …`, `no se tocó …`, `git init: no se hizo; …`, `commit: no se hizo; …`, la de `commit:` que suma lo que ya existía (`…; entrarían también los que ya existían: …`), `no entraría al commit …`, `no se crearía …`, `registraría …` y `no se registraría …`. Las dos del registro piden atención porque la aplicación escribe fuera de la instancia, en `~/.odd-ws/instancias.json`: es lo que deja a los hooks encontrar la instancia desde un repo de git que no está dentro de ella. No piden atención, y no van, `ya existe .claude/settings.json, igual al que escribe el bootstrap` (lo deja la instalación del plugin) ni la de `commit:` cuando lo que suma es solo ese `.claude/settings.json`, el `.code-workspace` de la raíz o los dos: entran al commit como parte de la instancia.
