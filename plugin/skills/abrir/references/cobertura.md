# La cobertura de capas y los hooks de los repos

Detalle del paso 8.1 de `/odd-ws:abrir`: qué mostrar de la salida de `ticket.py --cobertura`, que hace la misma cuenta que el ítem `capas-cobertura` del doctor sobre toda la instancia, porque todavía no hay diff.

## La cobertura de capas

Si sale `aviso capas-cobertura: …`, muéstralo tal cual, con su línea `cómo:`, junto a las capas afectadas: un cambio del ticket en esos archivos lleva `/odd-ws:revisar` a modo `completo`. Ese aviso sale entero una vez por sesión: si ya salió, la línea es `capas-cobertura: …; ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor`, sin `cómo:`; no lo repitas, y dilo en una línea solo si el ticket va a tocar esos archivos. Si sale `capas-cobertura: todo lo versionado …`, no hace falta decir nada. Si sale `capas-cobertura: sin capa y esperados: …` (datos y configuración, como `.json`, `.yml` o los archivos sin extensión, y las extensiones que la config reconoce en `sin_capa`), no es un aviso: dilo en una línea solo si el ticket va a tocar esos archivos, porque un cambio en ellos lleva `/odd-ws:revisar` a modo `completo`.

## Los hooks de los repos

Si la misma salida trae `aviso hooks-de-repos: …`, muéstralo tal cual, con su línea `cómo:`, junto a los repos afectados: esos hooks (un guard, un formateador) corren solo si la sesión arranca en el repo, así que desde la raíz de la instancia no van a correr. Si no sale, no hace falta decir nada.
