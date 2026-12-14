# `capas-cobertura` en el doctor del paso 5

En la línea de `capas-cobertura`, si sale en AVISO, vale la regla del paso 3: solo ofrece sumar a una capa las extensiones de su grupo de `mismo_lenguaje`; las demás quedan con el aviso, salvo las que van sin capa a propósito (imágenes, recursos, archivos de build), que el usuario reconoce en la clave `sin_capa`, como dice el `cómo:` del aviso. Las reglas de seguridad (como `.rules`) nunca van a `sin_capa`: el `cómo:` lo dice y, en `controles`, propone darles una capa propia.
