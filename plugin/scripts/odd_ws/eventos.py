from odd_ws.rutas import sin_prefijo_largo

POSIX = "posix"
POWERSHELL = "powershell"
FASES = ("pre", "post")
TIPOS = ("edicion", "lectura", "shell", "otra")
DIALECTOS = (POSIX, POWERSHELL)


class _Valor:
    def _guardar(self, campos):
        if isinstance(campos.get("cwd"), str):
            campos["cwd"] = sin_prefijo_largo(campos["cwd"])
        vars(self).update((campo, valor) for campo, valor in campos.items() if campo != "self")

    def __setattr__(self, campo, valor):
        raise AttributeError("cannot assign to field %r" % campo)

    def __delattr__(self, campo):
        raise AttributeError("cannot delete field %r" % campo)

    def __eq__(self, otro):
        return vars(self) == vars(otro) if type(otro) is type(self) else NotImplemented

    def __hash__(self):
        return hash(tuple(vars(self).values()))

    def __repr__(self):
        return "%s(%s)" % (type(self).__name__, ", ".join("%s=%r" % par for par in vars(self).items()))


def replace(evento, **cambios):
    return type(evento)(**{**vars(evento), **cambios})


class Herramienta(_Valor):
    def __init__(self, fase, tipo, herramienta=None, rutas=(), comando=None, dialecto=None, agente=None, id_agente=None, sesion=None,
                 cwd=None, reemplazos=()):
        if fase not in FASES:
            raise ValueError("fase desconocida: %r" % (fase,))
        if tipo not in TIPOS:
            raise ValueError("tipo desconocido: %r" % (tipo,))
        if dialecto is not None and dialecto not in DIALECTOS:
            raise ValueError("dialecto desconocido: %r" % (dialecto,))
        if not isinstance(rutas, tuple):
            raise ValueError("rutas tiene que ser una tupla, no %r" % (rutas,))
        if not isinstance(reemplazos, tuple) or not all(_reemplazo_valido(par) for par in reemplazos):
            raise ValueError("reemplazos tiene que ser una tupla de pares (ruta, texto o None), no %r" % (reemplazos,))
        rutas = tuple(map(sin_prefijo_largo, rutas))
        reemplazos = tuple((sin_prefijo_largo(ruta), texto) for ruta, texto in reemplazos)
        self._guardar(locals())


def _reemplazo_valido(par):
    return (isinstance(par, tuple) and len(par) == 2 and isinstance(par[0], str) and par[0] != ""
            and (par[1] is None or isinstance(par[1], str)))


class InicioSesion(_Valor):
    def __init__(self, origen=None, sesion=None, cwd=None, id_agente=None):
        self._guardar(locals())


class FinSubagente(_Valor):
    def __init__(self, agente=None, id_agente=None, sesion=None, cwd=None, transcript=None, ultimo_mensaje=None, ya_reintentado=False):
        self._guardar(locals())


class InicioTurno(_Valor):
    def __init__(self, sesion=None, cwd=None, turno=None, agente=None, id_agente=None):
        self._guardar(locals())


class FinTurno(_Valor):
    def __init__(self, sesion=None, cwd=None, turno=None, continuado=False, ultimo_mensaje=None, segundo_plano=False):
        self._guardar(locals())


class Permitir(_Valor):
    pass


class Bloquear(_Valor):
    def __init__(self, motivo):
        self._guardar(locals())


class Preguntar(_Valor):
    def __init__(self, motivo):
        self._guardar(locals())


class Contexto(_Valor):
    def __init__(self, texto):
        self._guardar(locals())


class Seguir(_Valor):
    def __init__(self, motivo):
        self._guardar(locals())
