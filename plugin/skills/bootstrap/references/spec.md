# La forma de la spec

La spec del paso 3, que escribes con la herramienta Write y fuera de la instancia, como dice el `SKILL.md`:

```json
{
  "spec_version": 1,
  "proyecto": {"nombre": "<nombre>"},
  "config": {
    "schema_version": 1,
    "profile": "controles",
    "repos": {"<repo>": {}},
    "layers": {"<capa>": {"extensions": [".<ext>"], "repos": ["<repo>"], "rule_prefix": "<PREFIJO>"}}
  },
  "local": {"repos": {"<repo>": {"path": "<ruta absoluta>"}}}
}
```

En `controles`, `profile` va siempre: sin la clave, el perfil es `completo`. En `completo`, en su lugar va `"defaults": {"mold_source": "repo"}`.

Nunca pongas `plugin_root` en `local`: lo anota el script cuando crea `workspace.local.json`.
