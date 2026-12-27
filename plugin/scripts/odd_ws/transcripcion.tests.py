import importlib
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
SOBRANTES = []


def m():
    return importlib.import_module("odd_ws.transcripcion")


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


class Temporal:
    def __enter__(self):
        self.base = Path(tempfile.mkdtemp(prefix="transcripcion-test-"))
        return self.base

    def __exit__(self, *_):
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.base, onexc=_quitar)
        else:
            shutil.rmtree(self.base, onerror=_quitar)
        if self.base.exists():
            SOBRANTES.append(str(self.base))


def escribir(base, lineas, nombre="t.jsonl"):
    ruta = base / nombre
    ruta.write_bytes(("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lineas) + "\n").encode("utf-8"))
    return ruta


def test_constantes_de_claude_code():
    assert m().HANDBACK == "SubagentHandback"
    assert m().LECTURA == ("Read", "Grep", "Glob")


def test_leer_devuelve_los_objetos_en_orden_y_cuenta_la_linea_rota():
    with Temporal() as base:
        ruta = escribir(base, [{"n": 1}, "{esto no es json", "", "   ", {"n": 2}, '{"n": 3, "cortada'])
        registros, salteadas = m().leer(ruta)
        assert registros == [{"n": 1}, {"n": 2}], registros
        assert salteadas == 2, salteadas


def test_un_separador_de_linea_dentro_de_un_texto_no_parte_el_registro():
    with Temporal() as base:
        ruta = base / "t.jsonl"
        registros = [{"texto": "uno%sdos" % separador} for separador in ("\u2028", "\u2029", "\x85", "\x1c", "\x0b")]
        for fin in ("\n", "\r\n"):
            ruta.write_bytes("".join(json.dumps(r, ensure_ascii=False) + fin for r in registros).encode("utf-8"))
            assert m().leer(ruta) == (registros, 0), fin


def test_leer_saltea_lo_que_es_json_pero_no_es_un_objeto():
    with Temporal() as base:
        ruta = escribir(base, ["[1, 2]", "5", '"texto"', "null", {"n": 1}])
        registros, salteadas = m().leer(ruta)
        assert (registros, salteadas) == ([{"n": 1}], 4), (registros, salteadas)


def test_leer_acepta_str_y_pathlike_y_el_archivo_vacio():
    with Temporal() as base:
        ruta = escribir(base, [{"n": 1}])
        assert m().leer(str(ruta)) == ([{"n": 1}], 0)
        assert m().leer(ruta) == ([{"n": 1}], 0)
        (base / "vacio.jsonl").write_bytes(b"")
        assert m().leer(base / "vacio.jsonl") == ([], 0)


def test_leer_devuelve_none_si_no_es_una_ruta_o_no_abre():
    with Temporal() as base:
        for no_ruta in (None, 5, ["x"], b"bytes", {"a": 1}):
            assert m().leer(no_ruta) is None, no_ruta
        assert m().leer(base / "no-existe.jsonl") is None
        assert m().leer(base) is None, "una carpeta no se abre como archivo"


def test_leer_tolera_bytes_que_no_son_utf8():
    with Temporal() as base:
        ruta = base / "bin.jsonl"
        ruta.write_bytes(b'{"n": 1}\n\xff\xfe\x00{\n{"t": "a\xe9b"}\n')
        registros, salteadas = m().leer(ruta)
        assert registros == [{"n": 1}, {"t": "a�b"}], registros
        assert salteadas == 1, salteadas


def test_bloques_solo_de_un_mensaje_con_contenido_en_lista():
    lista = [{"type": "text", "text": "x"}]
    assert m().bloques({"message": {"content": lista}}) == lista
    for registro in ({}, {"message": None}, {"message": "texto"}, {"message": {"content": "texto"}},
                     {"message": {"content": None}}, {"message": {}}, {"message": [1]}):
        assert m().bloques(registro) == [], registro


def mensaje(id_, entrada, escrita, leida, salida, ts=None):
    registro = {"type": "assistant", "message": {"id": id_, "role": "assistant", "content": [], "usage": {
        "input_tokens": entrada, "cache_creation_input_tokens": escrita, "cache_read_input_tokens": leida,
        "output_tokens": salida}}}
    if ts:
        registro["timestamp"] = ts
    return registro


def test_constantes_del_uso_de_claude_code():
    assert m().USO == "usage"
    assert (m().ENTRADA, m().CACHE_ESCRITA, m().CACHE_LEIDA, m().SALIDA) == (
        "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def test_costo_cuenta_cada_mensaje_una_vez_por_id():
    registros = [
        {"type": "user", "timestamp": "2026-11-18T10:00:00.000Z", "message": {"content": "p"}},
        mensaje("m1", 3, 40000, 0, 100, "2026-11-18T10:00:05.000Z"),
        mensaje("m1", 3, 40000, 0, 100, "2026-11-18T10:00:05.500Z"),
        {"type": "user", "timestamp": "2026-11-18T10:00:06.000Z", "message": {"content": []}},
        mensaje("m2", 2, 5000, 40000, 300, "2026-11-18T10:00:09.000Z"),
        mensaje("m2", 2, 5000, 40000, 300, "2026-11-18T10:00:09.100Z"),
        mensaje("m2", 2, 5000, 40000, 300, "2026-11-18T10:00:09.200Z"),
        mensaje("m3", 1, 700, 45000, 50, "2026-11-18T10:01:30.000Z"),
    ]
    assert m().costo(registros) == {
        "turnos": 3, "contexto_inicial": 40003, "contexto_final": 45701, "salida": 450,
        "cache_escrita": 45700, "cache_leida": 85000, "inicio": "2026-11-18T10:00:00.000Z",
        "fin": "2026-11-18T10:01:30.000Z", "pausa_mayor": 80.8}, m().costo(registros)
    assert list(m().costo(registros)) == ["turnos", "contexto_inicial", "contexto_final", "salida", "cache_escrita",
                                          "cache_leida", "inicio", "fin", "pausa_mayor"]


def test_costo_de_una_transcripcion_sin_uso_es_none():
    viejos = [{"type": "user", "timestamp": "2026-11-18T10:00:00.000Z", "message": {"content": "p"}},
              {"type": "assistant", "timestamp": "2026-11-18T10:00:01.000Z", "message": {"id": "m1", "content": []}},
              {"type": "assistant", "message": {"id": "m2", "content": [], "usage": None}},
              {"type": "assistant", "message": "texto"}, {"type": "user", "message": {"usage": {"output_tokens": 9}}}]
    assert m().costo(viejos) is None
    assert m().costo([]) is None


def test_costo_toma_la_ultima_linea_de_cada_id_en_el_lugar_de_la_primera():
    registros = [mensaje("m1", 1, 10, 0, 1), mensaje("m2", 1, 20, 0, 5), mensaje("m1", 1, 10, 0, 7)]
    c = m().costo(registros)
    assert (c["turnos"], c["salida"], c["contexto_inicial"], c["contexto_final"]) == (2, 12, 11, 21), c


def test_costo_cuenta_aparte_cada_mensaje_sin_id():
    registros = [mensaje(None, 1, 10, 0, 1), mensaje(None, 1, 10, 0, 1), mensaje("", 1, 10, 0, 1)]
    c = m().costo(registros)
    assert (c["turnos"], c["salida"], c["cache_escrita"]) == (3, 3, 30), c


def test_costo_toma_como_cero_los_tokens_que_no_son_un_entero():
    registros = [{"type": "assistant", "message": {"id": "m1", "usage": {
        "input_tokens": None, "cache_creation_input_tokens": "9", "cache_read_input_tokens": True, "output_tokens": -4}}},
        {"type": "assistant", "message": {"id": "m2", "usage": {"output_tokens": 6}}}]
    c = m().costo(registros)
    assert (c["turnos"], c["contexto_inicial"], c["contexto_final"], c["salida"], c["cache_escrita"], c["cache_leida"]) == (
        2, 0, 0, 6, 0, 0), c


def test_costo_ordena_los_tiempos_y_saltea_los_que_no_se_leen():
    registros = [
        mensaje("m1", 1, 1, 1, 1, "2026-11-18T10:05:00.000Z"),
        {"type": "user", "timestamp": "2026-11-18T10:00:00.000Z"},
        {"type": "user", "timestamp": "no es una fecha"},
        {"type": "user", "timestamp": 1731924000},
        {"type": "user", "timestamp": "2026-11-18T10:06:00"},
        {"type": "attachment", "timestamp": "2026-11-18T05:02:00-05:00"},
    ]
    c = m().costo(registros)
    assert (c["inicio"], c["fin"], c["pausa_mayor"]) == ("2026-11-18T10:00:00.000Z", "2026-11-18T10:06:00", 180.0), c


def test_costo_sin_tiempos_o_con_uno_solo():
    c = m().costo([mensaje("m1", 1, 1, 1, 1)])
    assert (c["inicio"], c["fin"], c["pausa_mayor"]) == (None, None, None), c
    c = m().costo([mensaje("m1", 1, 1, 1, 1, "2026-11-18T10:00:00.000Z")])
    assert (c["inicio"], c["fin"], c["pausa_mayor"]) == ("2026-11-18T10:00:00.000Z", "2026-11-18T10:00:00.000Z", None), c


def uso_codex(respuesta, entrada, cacheada, escrita, salida, ts=None):
    usado = {"input_tokens": entrada, "cached_input_tokens": cacheada, "cache_write_input_tokens": escrita, "output_tokens": salida,
             "reasoning_output_tokens": 0, "total_tokens": entrada + salida}
    registro = {"type": "token_usage_record", "payload": {"thread_id": "hilo", "response_id": respuesta, "usage": usado,
                                                         "turn_token_usage": {"input_tokens": 999999}, "thread_token_usage": {"input_tokens": 999999}}}
    if ts:
        registro["timestamp"] = ts
    return registro


def test_constantes_del_uso_de_codex():
    assert (m().USO_DE_CODEX, m().CACHE_LEIDA_DE_CODEX, m().CACHE_ESCRITA_DE_CODEX, m().TOTAL_DE_CODEX) == (
        "token_usage_record", "cached_input_tokens", "cache_write_input_tokens", "total_tokens")


def test_costo_codex_cuenta_cada_respuesta_una_vez_y_la_cache_leida_va_dentro_de_la_entrada():
    registros = [
        {"type": "session_meta", "timestamp": "2026-11-26T16:23:40.000Z", "payload": {}},
        uso_codex("r1", 21198, 0, 0, 182, "2026-11-26T16:23:46.000Z"),
        {"type": "event_msg", "timestamp": "2026-11-26T16:23:47.000Z", "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": 5, "output_tokens": 5}}}},
        uso_codex("r2", 22462, 20992, 300, 108, "2026-11-26T16:24:01.000Z"),
        uso_codex("r2", 22462, 20992, 300, 108, "2026-11-26T16:24:01.500Z"),
        uso_codex("r3", 29649, 29184, 0, 150, "2026-11-26T16:24:31.000Z"),
        {"type": "token_usage_record", "payload": {"usage": None}},
        mensaje("m9", 1, 1, 1, 1, "2026-11-26T16:24:32.000Z"),
    ]
    assert m().costo_codex(registros) == {
        "turnos": 3, "contexto_inicial": 21198, "contexto_final": 29649, "salida": 440, "cache_escrita": 300,
        "cache_leida": 50176, "inicio": "2026-11-26T16:23:40.000Z", "fin": "2026-11-26T16:24:32.000Z", "pausa_mayor": 29.5,
        "tokens_total": 73749, "costo_usd": None}, m().costo_codex(registros)
    assert m().costo_codex([uso_codex(None, 10, 0, 0, 1), uso_codex(None, 20, 0, 0, 1)])["turnos"] == 2
    assert m().costo_codex([]) is None and m().costo_codex([mensaje("m1", 1, 1, 1, 1)]) is None


def test_costo_de_claude_code_no_cambia_con_el_de_codex():
    registros = [mensaje("m1", 3, 40000, 0, 100, "2026-11-18T10:00:05.000Z"), uso_codex("r1", 21198, 0, 0, 182, "2026-11-18T10:00:06.000Z"),
                 mensaje("m2", 2, 5000, 40000, 300, "2026-11-18T10:00:09.000Z")]
    assert m().costo(registros) == {
        "turnos": 2, "contexto_inicial": 40003, "contexto_final": 45002, "salida": 400, "cache_escrita": 45000,
        "cache_leida": 40000, "inicio": "2026-11-18T10:00:05.000Z", "fin": "2026-11-18T10:00:09.000Z", "pausa_mayor": 3.0}, m().costo(registros)


def lanzamiento(id_, nombre="Agent"):
    return {"type": "assistant", "message": {"id": "m-" + id_, "content": [{"type": "tool_use", "id": id_, "name": nombre, "input": {}}]}}


def resultado(id_, agente):
    return {"type": "user", "toolUseResult": {"agentId": agente} if agente else "texto",
            "message": {"content": [{"type": "tool_result", "tool_use_id": id_, "content": "ok"}]}}


def test_constantes_del_lanzamiento_de_claude_code():
    assert (m().LANZAR, m().RESULTADO, m().ID_DEL_AGENTE) == ("Agent", "toolUseResult", "agentId")


def test_lanzamientos_da_el_registro_del_tool_use_de_cada_agente_la_primera_vez():
    registros = [lanzamiento("t1"), lanzamiento("t2"), resultado("t2", "b"), resultado("t1", "a"),
                 lanzamiento("t3"), resultado("t3", "a"), lanzamiento("t4", "Read"), resultado("t4", "c"),
                 lanzamiento("t5"), resultado("t5", None), resultado("t9", "d")]
    assert m().lanzamientos(registros) == {"a": 0, "b": 1}, m().lanzamientos(registros)
    assert m().lanzamientos([]) == {}


def test_comandos_da_cada_comando_de_texto_con_su_registro():
    registros = [{"type": "assistant", "message": {"content": [
                     {"type": "tool_use", "name": "Bash", "input": {"command": "uno"}},
                     {"type": "tool_use", "name": "PowerShell", "input": {"command": "dos"}}]}},
                 {"type": "user", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "no"}}]}},
                 {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": 5}},
                                                               {"type": "tool_use", "name": "Read", "input": {"file_path": "x"}},
                                                               {"type": "text", "text": "tres"}]}},
                 {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "cuatro"}}]}}]
    assert list(m().comandos(registros)) == [(0, "uno"), (0, "dos"), (3, "cuatro")], list(m().comandos(registros))


def intervalo(inicio, fin):
    return {"inicio": "2026-11-18T%sZ" % inicio, "fin": "2026-11-18T%sZ" % fin}


def test_en_serie_si_ningun_par_de_corridas_se_solapa():
    assert m().en_serie([intervalo("11:00:00", "11:05:00"), intervalo("10:00:00", "10:59:00"), intervalo("11:05:00", "11:06:00")]) is True
    assert m().en_serie([intervalo("10:00:00", "10:30:00"), intervalo("10:10:00", "10:20:00"), intervalo("10:40:00", "10:50:00")]) is False
    assert m().en_serie([intervalo("10:00:00", "10:30:00"), None, intervalo("10:29:00", "10:31:00")]) is False


def test_en_serie_es_none_sin_datos_suficientes():
    for medidas in ([], [intervalo("10:00:00", "10:05:00")], [intervalo("10:00:00", "10:05:00"), None],
                    [intervalo("10:00:00", "10:05:00"), {"inicio": "no es una fecha", "fin": None}],
                    [intervalo("10:00:00", "10:05:00"), intervalo("11:00:00", "11:05:00"), "texto"]):
        assert m().en_serie(medidas) is None, medidas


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
    if SOBRANTES:
        fallas += 1
        print("TEMPORALES SIN BORRAR: %s" % ", ".join(SOBRANTES))
    print(f"{len(pruebas) - fallas}/{len(pruebas)} pruebas en verde")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
