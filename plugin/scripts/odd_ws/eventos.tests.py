import importlib
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))


def m():
    return importlib.import_module("odd_ws.eventos")


def herramienta(**sobre):
    campos = {"fase": "pre", "tipo": "shell", "herramienta": "x", "rutas": (), "comando": "ls", "dialecto": "posix",
              "agente": None, "id_agente": None, "sesion": "s1", "cwd": "/w"}
    campos.update(sobre)
    return m().Herramienta(**campos)


def test_vocabularios_cerrados():
    assert m().FASES == ("pre", "post")
    assert m().TIPOS == ("edicion", "lectura", "shell", "otra")
    assert m().DIALECTOS == ("posix", "powershell")
    assert (m().POSIX, m().POWERSHELL) == ("posix", "powershell")


def test_herramienta_lleva_sus_campos_con_nombre():
    e = herramienta(rutas=("/w/a.txt", "/w/b.txt"), agente="writer-x", id_agente="a1")
    assert list(vars(e)) == ["fase", "tipo", "herramienta", "rutas", "comando", "dialecto",
                                                       "agente", "id_agente", "sesion", "cwd", "reemplazos"]
    assert e.rutas == ("/w/a.txt", "/w/b.txt") and e.agente == "writer-x" and e.id_agente == "a1"
    minima = m().Herramienta(fase="post", tipo="otra")
    assert (minima.herramienta, minima.rutas, minima.comando, minima.dialecto, minima.agente, minima.id_agente,
            minima.sesion, minima.cwd, minima.reemplazos) == (None, (), None, None, None, None, None, None, ())


def test_reemplazos_son_pares_de_ruta_y_texto_o_none_para_el_archivo_entero():
    pares = (("/w/a.txt", "viejo\ntexto"), ("/w/a.txt", "otro"), ("/w/b.txt", None))
    assert herramienta(tipo="edicion", rutas=("/w/a.txt", "/w/b.txt"), reemplazos=pares).reemplazos == pares
    for malo in ([("/w/a.txt", "x")], (("/w/a.txt",),), (("/w/a.txt", "x", "y"),), (("", "x"),), ((None, "x"),),
                 (("/w/a.txt", 3),), (["/w/a.txt", "x"],), "/w/a.txt", None):
        try:
            herramienta(reemplazos=malo)
        except ValueError:
            continue
        raise AssertionError("acepto %r" % (malo,))


def test_una_ruta_larga_de_windows_llega_sin_su_prefijo():
    e = herramienta(tipo="edicion", rutas=("\\\\?\\C:\\w\\a.txt", "/w/b.txt"), reemplazos=(("//?/C:/w/a.txt", "x"),))
    esperadas = ("C:\\w\\a.txt", "C:/w/a.txt") if os.name == "nt" else ("\\\\?\\C:\\w\\a.txt", "//?/C:/w/a.txt")
    assert (e.rutas, e.reemplazos) == ((esperadas[0], "/w/b.txt"), ((esperadas[1], "x"),)), e
    for nombre in ("InicioSesion", "FinSubagente", "InicioTurno", "FinTurno"):
        assert getattr(m(), nombre)(cwd="\\\\?\\C:\\w\\a.txt").cwd == esperadas[0], nombre
    assert herramienta(cwd="//?/C:/w/a.txt").cwd == esperadas[1] and herramienta(cwd=None).cwd is None and herramienta(cwd=5).cwd == 5


def test_herramienta_rechaza_lo_que_no_esta_en_el_vocabulario():
    for sobre in ({"fase": "PreToolUse"}, {"fase": None}, {"tipo": "Edit"}, {"tipo": None}, {"dialecto": "Bash"},
                  {"dialecto": "PowerShell"}, {"rutas": ["/w/a.txt"]}, {"rutas": "/w/a.txt"}, {"rutas": None}):
        try:
            herramienta(**sobre)
        except ValueError:
            continue
        raise AssertionError("acepto %r" % (sobre,))
    for dialecto in (None, "posix", "powershell"):
        assert herramienta(dialecto=dialecto).dialecto == dialecto


def test_inicio_y_fin_llevan_sus_campos():
    i = m().InicioSesion(origen="compact", sesion="s1", cwd="/w")
    assert list(vars(i)) == ["origen", "sesion", "cwd", "id_agente"]
    assert (i.origen, i.sesion, i.cwd, i.id_agente) == ("compact", "s1", "/w", None), "sin agent_id es la sesión principal"
    assert m().InicioSesion(origen="compact", sesion="s1", cwd="/w", id_agente="a1").id_agente == "a1"
    f = m().FinSubagente(agente="writer-x", id_agente="a1", sesion="s1", cwd="/w", transcript="/t.jsonl",
                         ultimo_mensaje="listo", ya_reintentado=True)
    assert list(vars(f)) == ["agente", "id_agente", "sesion", "cwd", "transcript",
                                                       "ultimo_mensaje", "ya_reintentado"]
    assert f.ya_reintentado is True and f.transcript == "/t.jsonl"
    vacio = m().FinSubagente()
    assert (vacio.agente, vacio.transcript, vacio.ultimo_mensaje, vacio.ya_reintentado) == (None, None, None, False)


def test_inicio_y_fin_de_turno_llevan_sus_campos():
    i = m().InicioTurno(sesion="s1", cwd="/w", turno="t1", agente="Explore", id_agente="a1")
    assert list(vars(i)) == ["sesion", "cwd", "turno", "agente", "id_agente"]
    assert (i.sesion, i.cwd, i.turno, i.agente, i.id_agente) == ("s1", "/w", "t1", "Explore", "a1")
    vacio = m().InicioTurno()
    assert (vacio.sesion, vacio.cwd, vacio.turno, vacio.agente, vacio.id_agente) == (None, None, None, None, None)
    f = m().FinTurno(sesion="s1", cwd="/w", turno="t1", continuado=True, ultimo_mensaje="listo", segundo_plano=True)
    assert list(vars(f)) == ["sesion", "cwd", "turno", "continuado", "ultimo_mensaje", "segundo_plano"]
    assert (f.sesion, f.cwd, f.turno, f.continuado, f.ultimo_mensaje, f.segundo_plano) == ("s1", "/w", "t1", True, "listo", True)
    vacio = m().FinTurno()
    assert (vacio.sesion, vacio.cwd, vacio.turno, vacio.continuado, vacio.ultimo_mensaje, vacio.segundo_plano) == (
        None, None, None, False, None, False)
    assert m().InicioTurno(sesion="s1") != m().FinTurno(sesion="s1")


def test_las_decisiones_llevan_su_motivo_o_su_texto():
    assert m().Permitir() == m().Permitir()
    assert m().Bloquear("no").motivo == "no"
    assert m().Preguntar("¿sí?").motivo == "¿sí?"
    assert m().Contexto("dato").texto == "dato"
    assert m().Seguir("falta").motivo == "falta"
    assert m().Bloquear("x") != m().Preguntar("x") and m().Seguir("x") != m().Bloquear("x")


def test_todo_es_inmutable():
    casos = [(herramienta(), "fase"), (m().InicioSesion(), "origen"), (m().FinSubagente(), "agente"),
             (m().InicioTurno(), "sesion"), (m().FinTurno(), "continuado"), (m().Bloquear("x"), "motivo"), (m().Preguntar("x"), "motivo"), (m().Contexto("x"), "texto"),
             (m().Seguir("x"), "motivo")]
    for objeto, campo in casos:
        try:
            setattr(objeto, campo, "otro")
        except AttributeError as error:
            assert str(error) == "cannot assign to field %r" % campo, error
        else:
            raise AssertionError("%s se dejo cambiar" % type(objeto).__name__)
        try:
            delattr(objeto, campo)
        except AttributeError as error:
            assert str(error) == "cannot delete field %r" % campo, error
        else:
            raise AssertionError("%s se dejo borrar" % type(objeto).__name__)


def test_son_iguales_por_valor_y_por_tipo_y_se_pueden_poner_en_un_conjunto():
    for nuevo in (herramienta, m().InicioSesion, m().FinSubagente, m().InicioTurno, m().FinTurno, m().Permitir,
                  lambda: m().Seguir("x")):
        assert nuevo() is not nuevo() and nuevo() == nuevo() and not nuevo() != nuevo() and hash(nuevo()) == hash(nuevo()), nuevo()
        assert len({nuevo(), nuevo()}) == 1, nuevo()
    assert herramienta(sesion="s1") != herramienta(sesion="s2")
    assert m().InicioSesion() != m().InicioTurno() and m().Bloquear("x") != "x" and m().Permitir() != ()


def test_el_repr_dice_el_tipo_y_cada_campo_con_su_valor():
    assert repr(m().Permitir()) == "Permitir()"
    assert repr(m().Bloquear("no\n")) == "Bloquear(motivo='no\\n')"
    assert repr(m().InicioSesion("startup", cwd="/w")) == "InicioSesion(origen='startup', sesion=None, cwd='/w', id_agente=None)"


def test_los_argumentos_van_por_posicion_o_por_nombre_y_uno_de_mas_de_menos_o_repetido_no_entra():
    assert m().FinTurno("s1", "/w", "t1", True) == m().FinTurno(turno="t1", continuado=True, cwd="/w", sesion="s1")
    assert m().Herramienta("pre", "otra") == m().Herramienta(tipo="otra", fase="pre")
    for clase, posicion, nombre in ((m().Permitir, ("x",), {}), (m().Permitir, (), {"motivo": "x"}), (m().Bloquear, (), {}),
                                    (m().Contexto, (), {"motivo": "x"}), (m().Seguir, ("x", "y"), {}), (m().Herramienta, ("pre",), {}),
                                    (m().InicioSesion, ("startup",), {"origen": "resume"})):
        try:
            clase(*posicion, **nombre)
        except TypeError:
            continue
        raise AssertionError("%s acepto %r y %r" % (clase.__name__, posicion, nombre))


def test_replace_da_otro_igual_salvo_lo_que_cambia_y_lo_vuelve_a_validar():
    e = herramienta(tipo="edicion", rutas=("/w/a.txt", "/w/b.txt"), reemplazos=(("/w/a.txt", None),))
    una = m().replace(e, rutas=("/w/b.txt",))
    assert una == herramienta(tipo="edicion", rutas=("/w/b.txt",), reemplazos=(("/w/a.txt", None),)) and type(una) is m().Herramienta
    assert e.rutas == ("/w/a.txt", "/w/b.txt") and m().replace(e) == e
    for error, cambios in ((ValueError, {"rutas": ["/w/b.txt"]}), (TypeError, {"ruta": "/w/b.txt"})):
        try:
            m().replace(e, **cambios)
        except error:
            continue
        raise AssertionError("acepto %r" % (cambios,))


def test_el_nucleo_no_habla_el_idioma_de_ningun_host():
    texto = (AQUI / "eventos.py").read_text(encoding="utf-8")
    for palabra in ("hook_event_name", "tool_name", "tool_input", "PreToolUse", "PostToolUse", "SessionStart",
                    "SubagentStop", "Bash", "PowerShell", "Edit", "Write", "Read", "agent_type", "Claude", "Stop",
                    "UserPromptSubmit", "stop_hook_active", "turn_id", "prompt_id", "agent_before_settle",
                    "before_agent_start", "Codex"):
        assert palabra not in texto, palabra


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    pruebas = [(nombre, funcion) for nombre, funcion in globals().items() if nombre.startswith("test_") and callable(funcion)]
    fallas = 0
    for nombre, prueba in pruebas:
        try:
            prueba()
            print(f"ok    {nombre}")
        except AssertionError as error:
            fallas += 1
            print(f"FALLA {nombre}: {error}")
        except Exception as error:
            fallas += 1
            print(f"ERROR {nombre}: {type(error).__name__}: {error}")
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
