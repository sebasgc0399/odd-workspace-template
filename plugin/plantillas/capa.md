---
name: capa-{{capa}}
description: "Reglas, convenciones y moldes de la capa {{capa}} de esta instancia. La precargan writer-{{capa}} y revisor-{{capa}}; la edita el usuario."
user-invocable: false
---
CENTINELA capa-{{capa}} {{fecha}}

# Capa {{capa}}

Reglas de la capa `{{capa}}`. Es contenido de la instancia: se edita libremente y odd-ws no la regenera.
Los criterios que valen para todas las capas están en `criterios`; acá solo va lo propio de esta capa.

<!-- no-negociables -->
Aquí van las reglas no negociables de la capa {{capa}}, una por línea: lo que un cambio nunca puede
romper. Este bloque se le recuerda al agente la primera vez que toca un archivo de la capa. Mientras
esté así, la capa no tiene reglas.
<!-- /no-negociables -->

## Convenciones

Debajo del bloque, lo que un writer y un revisor de la capa necesitan leer completo:

- cómo se nombran y se organizan los archivos;
- cómo se manejan los errores, la configuración y los datos;
- qué se prueba y cómo se corre.

## Moldes

Una fila por tipo de pieza de la capa (por ejemplo, la vista, el caso de uso o el repositorio): el archivo
vigente que lo nuevo calca, lo que sigue en el repo y no se imita (un archivo, o un patrón con su
reemplazo) y dónde se registra una pieza nueva (la inyección, las rutas, un menú). Cada fila la confirma
una persona en un ticket; en un repo que ya existe, el ticket de mapa la llena fila por fila. Reemplazar
un molde es pasar el viejo a «No se imita», en la misma fila. Si una pieza no tiene molde, se anota.

Medido en `<repo>@<hash>`.

| Pieza | Molde vigente | No se imita | Lo nuevo se registra en |
|---|---|---|---|
| `<pieza>` | `<ruta del molde>` | `<archivo o patrón>`: usa `<reemplazo>` | `<archivo donde se registra>` |
