REGLAS = ()


def verificar(ctx):
    return [hallazgo for regla in REGLAS for hallazgo in regla.verificar(ctx)]
