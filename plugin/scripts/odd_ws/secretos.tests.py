import sys

sys.dont_write_bytecode = True

import importlib
import json
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

ALFANUMERICOS = "aB3dE5fG7hJ9kL2mN4pQ6rS8tU0vW1xY"
MAYUSCULAS = "Z7Q4X2W9R5T8Y3U6"


def m():
    return importlib.import_module("odd_ws.secretos")


def cuerpo(n, alfabeto=ALFANUMERICOS):
    return (alfabeto * (n // len(alfabeto) + 1))[:n]


def falsos():
    return {
        "AWS_ACCESS_KEY_ID": ["AK" + "IA" + cuerpo(16, MAYUSCULAS)],
        "GITHUB_TOKEN": ["gh" + p + "_" + cuerpo(36) for p in "pousr"]
                        + ["github" + "_pat_" + cuerpo(22) + "_" + cuerpo(59)],
        "SLACK_TOKEN": ["xo" + "xb-" + "17653672481-19874698323-" + cuerpo(24),
                        "xo" + "xp-" + "4815162342-4815162342-4815162342-" + cuerpo(32, "0123456789abcdef")],
        "GOOGLE_API_KEY": ["AI" + "za" + "Sy" + cuerpo(29) + "-_x9"],
        "OPENAI_API_KEY": ["sk" + "-" + cuerpo(20) + "T3BlbkFJ" + cuerpo(20),
                           "sk" + "-proj-" + cuerpo(74) + "_" + cuerpo(48) + "-" + cuerpo(30)],
        "ANTHROPIC_API_KEY": ["sk" + "-ant-api03-" + cuerpo(93) + "-" + "AA"],
        "STRIPE_KEY": ["sk" + "_live_" + cuerpo(24), "rk" + "_live_" + cuerpo(99)],
    }


BASE64 = ("MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gunVTLw7onLRnrq0/IzW7yWR7QkrmBL7jTKEn5u"
          "+qKhbwKfBstIs+bMY2Zkp18gnTxKLxoS2tFczGkPLPgizskuemMghRniWaoLcyehkd3qqGElvW/VDL5AaWTg0nLVkjRo9z+40RQ")


def clave_privada(tipo="RSA ", lineas=4, prefijo="", fin="\n"):
    inicio, cierre = "-----BEGIN %sPRIVATE KEY-----" % tipo, "-----END %sPRIVATE KEY-----" % tipo
    cuerpo_ = [BASE64[i * 7:i * 7 + 64] for i in range(lineas)]
    return fin.join(prefijo + linea for linea in [inicio, *cuerpo_, cierre]) + fin


NEGATIVOS = {
    "tailwind": '<div class="dark:bg-gray-800 sm:p-4 md:hover:text-white">',
    "mailto": '<a href="mailto:x@y.com">escríbenos</a>',
    "hash de git": "commit 9412353a1c7e0b2d4f6a8c0e2b4d6f8a0c2e4b6d",
    "sk- con una palabra corta": "pip install sk-learn y el atajo sk-ant y sk-proj",
    "sha256": "sha256 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
    "uuid": "id 123e4567-e89b-12d3-a456-426614174000",
    "prosa": "Guarda el token en el gestor y nunca pegues la password ni la clave en el chat.",
    "nombres de variables": "OPENAI_API_KEY=${OPENAI_API_KEY} GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}",
    "un bloque de clave sin fin": "-----BEGIN PRIVATE KEY-----\nsolo el encabezado, sin su cierre\n",
    "el regex de un patron": r"AKIA[0-9A-Z]{16} y gh[pousr]_[A-Za-z0-9]{36}",
}


def test_cada_control_positivo_se_tapa_con_su_marcador_y_cuenta_uno():
    for nombre, tokens in falsos().items():
        for token in tokens:
            texto = "antes %s despues\n" % token
            tapado, cuantos = m().tapar(texto)
            assert tapado == "antes <%s> despues\n" % nombre, (nombre, token, tapado)
            assert cuantos == 1, (nombre, token, cuantos)


def test_los_controles_negativos_vuelven_identicos_y_con_cero():
    for nombre, texto in NEGATIVOS.items():
        tapado, cuantos = m().tapar(texto)
        assert tapado == texto and cuantos == 0, (nombre, tapado, cuantos)
    juntos = "\n".join(NEGATIVOS.values())
    assert m().tapar(juntos) == (juntos, 0)


def test_un_texto_sin_secretos_es_el_mismo_objeto_de_texto():
    texto = "linea 1\r\nlínea 2 con tildes\n\tfin"
    tapado, cuantos = m().tapar(texto)
    assert tapado == texto and cuantos == 0
    assert m().tapar("") == ("", 0)


def test_los_secretos_pegados_a_otras_letras_no_cuentan_salvo_que_el_formato_lo_permita():
    aws = falsos()["AWS_ACCESS_KEY_ID"][0]
    for texto in ("X" + aws, aws + "Z", "ghp_" + cuerpo(30), "sk-" + cuerpo(39), "xoxb-tokens-de-ejemplo-sin-numeros",
                  "AIza" + cuerpo(30), "sk_test_" + cuerpo(24), "sk_live_corta"):
        assert m().tapar(texto) == (texto, 0), texto
    assert m().tapar("clave=" + aws + ";") == ("clave=<AWS_ACCESS_KEY_ID>;", 1)
    assert m().tapar('"' + falsos()["GITHUB_TOKEN"][0] + '"') == ('"<GITHUB_TOKEN>"', 1)


def test_anthropic_no_se_confunde_con_openai():
    token = falsos()["ANTHROPIC_API_KEY"][0]
    assert m().tapar("export ANTHROPIC_API_KEY=" + token) == ("export ANTHROPIC_API_KEY=<ANTHROPIC_API_KEY>", 1)


def test_cuenta_cada_secreto_de_un_texto_con_varios():
    todos = [t for tokens in falsos().values() for t in tokens]
    texto = "\n".join("linea %d: %s" % (i, t) for i, t in enumerate(todos)) + "\n" + clave_privada()
    tapado, cuantos = m().tapar(texto)
    assert cuantos == len(todos) + 1, cuantos
    for token in todos:
        assert token not in tapado, token
    assert "PRIVATE KEY-----" in tapado and "MIIE" not in tapado, tapado


def test_tapar_dos_veces_no_cambia_nada_la_segunda():
    texto = "a %s b\n%s" % (falsos()["STRIPE_KEY"][0], clave_privada("EC "))
    una, cuantos = m().tapar(texto)
    assert cuantos == 2
    assert m().tapar(una) == (una, 0)


def test_la_clave_privada_conserva_sus_lineas_y_el_prefijo_de_cada_una():
    for tipo in ("", "RSA ", "EC ", "OPENSSH ", "ENCRYPTED "):
        for prefijo, fin in (("", "\n"), ("+", "\n"), ("+", "\r\n"), ("> ", "\n"), ("    ", "\r\n")):
            texto = "antes" + fin + clave_privada(tipo, 4, prefijo, fin) + "despues" + fin
            tapado, cuantos = m().tapar(texto)
            assert cuantos == 1, (tipo, prefijo, cuantos)
            lineas, originales = tapado.split(fin), texto.split(fin)
            assert len(lineas) == len(originales), (tipo, prefijo, tapado)
            assert lineas[1] == prefijo + "-----BEGIN %sPRIVATE KEY-----" % tipo, lineas[1]
            assert lineas[2:6] == [prefijo + "<PRIVATE_KEY>"] * 4, (tipo, prefijo, lineas)
            assert lineas[6] == prefijo + "-----END %sPRIVATE KEY-----" % tipo, lineas[6]
            assert "\r\n" not in tapado.replace(fin, "") and lineas[0] == "antes" and lineas[7] == "despues", tapado


def test_un_diff_que_rota_una_clave_conserva_el_prefijo_de_diff_de_cada_linea():
    viejas = [BASE64[i * 5:i * 5 + 64] for i in range(3)]
    nuevas = [BASE64[i * 9 + 1:i * 9 + 65] for i in range(3)]
    diff = "\n".join(["@@ -1,5 +1,5 @@", " -----BEGIN RSA PRIVATE KEY-----"] + ["-" + l for l in viejas]
                     + ["+" + l for l in nuevas] + [" -----END RSA PRIVATE KEY-----", ""])
    tapado, cuantos = m().tapar(diff)
    lineas = tapado.split("\n")
    assert cuantos == 1, (cuantos, tapado)
    assert lineas[:2] == ["@@ -1,5 +1,5 @@", " -----BEGIN RSA PRIVATE KEY-----"], lineas
    assert lineas[2:5] == ["-<PRIVATE_KEY>"] * 3 and lineas[5:8] == ["+<PRIVATE_KEY>"] * 3, lineas
    assert lineas[8] == " -----END RSA PRIVATE KEY-----", lineas


def test_nombrar_los_encabezados_de_una_clave_en_prosa_o_en_codigo_no_tapa_lo_de_en_medio():
    prosa = ("[WARNING] sin ID a.cs:3 — compara con `-----BEGIN PRIVATE KEY-----`\n"
             "[CRITICAL] sin ID b.cs:9 — el CUFE se arma sin la fecha\n"
             "[SUGGESTION] sin ID c.cs:1 — nombra `-----END PRIVATE KEY-----`\n")
    assert m().tapar(prosa) == (prosa, 0), m().tapar(prosa)
    codigo = ('+const string Begin = "-----BEGIN RSA PRIVATE KEY-----";\n'
              "+var x = Leer();\n+var y = Firmar(x);\n"
              '+const string End = "-----END RSA PRIVATE KEY-----";\n')
    assert m().tapar(codigo) == (codigo, 0), m().tapar(codigo)
    clave = clave_privada("", 2)
    tapado, cuantos = m().tapar("nombra `-----BEGIN PRIVATE KEY-----` en prosa\n" + clave)
    assert cuantos == 1 and tapado.startswith("nombra `-----BEGIN PRIVATE KEY-----` en prosa\n"), tapado
    assert BASE64[:20] not in tapado and tapado.count("<PRIVATE_KEY>") == 2, tapado


def test_una_clave_privada_en_una_sola_linea_se_tapa_entre_sus_encabezados():
    texto = 'KEY = "-----BEGIN PRIVATE KEY-----\\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\\n-----END PRIVATE KEY-----\\n"'
    assert m().tapar(texto) == ('KEY = "-----BEGIN PRIVATE KEY-----<PRIVATE_KEY>-----END PRIVATE KEY-----\\n"', 1)
    pgp = "-----BEGIN PGP PRIVATE KEY BLOCK-----\n\nlQOYBF\n-----END PGP PRIVATE KEY BLOCK-----\n"
    assert m().tapar(pgp) == ("-----BEGIN PGP PRIVATE KEY BLOCK-----\n\n<PRIVATE_KEY>\n-----END PGP PRIVATE KEY BLOCK-----\n", 1)


def test_los_topes_de_una_clave_cuentan_hasta_64000_y_pasado_el_trabajo_total_como_si_hubiera_una():
    for largo, cuantas in ((60000, 1), (66000, 0)):
        lineas = "\n".join([BASE64[:64]] * (largo // 65))
        texto = "-----BEGIN PRIVATE KEY-----\n%s\n-----END PRIVATE KEY-----\n" % lineas
        assert m().claves_privadas(texto) == cuantas, largo
    modulo, prosa = m(), "-----BEGIN PRIVATE KEY-----\nponga su clave acá\n-----END PRIVATE KEY-----\n"
    antes = modulo.LO_QUE_SE_MIRA
    assert modulo.claves_privadas(prosa) == 0, "control"
    try:
        modulo.LO_QUE_SE_MIRA = 5
        assert modulo.claves_privadas(prosa) == 1, "pregunta de más, nunca de menos"
    finally:
        modulo.LO_QUE_SE_MIRA = antes


def test_un_secreto_detras_de_un_salto_escapado_tambien_se_tapa():
    for nombre, tokens in falsos().items():
        for escape in ("\\n", "\\r\\n", "\\t"):
            texto = '{"stdout": "listo%s%s"}' % (escape, tokens[0])
            assert m().tapar(texto) == ('{"stdout": "listo%s<%s>"}' % (escape, nombre), 1), (nombre, escape)
        assert m().tapar("\x1b[32m%s\x1b[0m" % tokens[0]) == ("\x1b[32m<%s>\x1b[0m" % nombre, 1), "pegado a un color de la terminal: " + nombre
    aws = falsos()["AWS_ACCESS_KEY_ID"][0]
    assert m().tapar("Xn" + aws) == ("Xn" + aws, 0), "sin la barra, son letras pegadas"


def test_una_clave_en_una_sola_linea_con_encabezados_cuenta_y_la_prosa_entre_los_dos_no():
    cuerpo_ = BASE64[:64]
    for encabezados in ("Proc-Type: 4,ENCRYPTED\\nDEK-Info: AES-128-CBC,00\\n\\n", "Comment: mia\\r\\n\\r\\n", ""):
        texto = '{"k": "-----BEGIN RSA PRIVATE KEY-----\\n%s%s\\n-----END RSA PRIVATE KEY-----"}' % (encabezados, cuerpo_)
        assert m().claves_privadas(texto) == 1 and cuerpo_ not in m().tapar(texto)[0], encabezados
        assert m().claves_privadas(json.dumps({"adentro": texto})) == 1, "un JSON dentro de otro"
    prosa = '"-----BEGIN PRIVATE KEY-----\\nponga acá su clave\\n-----END PRIVATE KEY-----"'
    assert m().tapar(prosa) == (prosa, 0)


def test_tapar_nunca_lanza_y_ante_un_error_no_devuelve_el_texto():
    for raro in (None, b"AKIA" + MAYUSCULAS.encode(), 12, ["x"]):
        assert m().tapar(raro) == (raro, 0), raro
    modulo = m()
    originales = modulo.PATRONES
    texto = "antes %s despues" % falsos()["AWS_ACCESS_KEY_ID"][0]
    try:
        modulo.PATRONES = (("ROTO", object()),)
        assert modulo.tapar(texto) == (modulo.SIN_REVISAR, 1), "devolverlo igual lo guardaba sin tapar, callado"
        tapado, cuantos, error = modulo.intentar_tapar(texto)
        assert (tapado, cuantos) == (texto, 0) and isinstance(error, Exception), (tapado, cuantos, error)
        assert modulo.tapar_valores({"a": texto, "b": 3}) == ({"a": modulo.SIN_REVISAR, "b": 3}, 1)
    finally:
        modulo.PATRONES = originales
    assert modulo.intentar_tapar(texto) == ("antes <AWS_ACCESS_KEY_ID> despues", 1, None)


def test_un_dato_que_no_se_puede_recorrer_entero_pierde_solo_lo_que_no_se_reviso():
    hondo = "fin"
    for _ in range(sys.getrecursionlimit() * 2):
        hondo = [hondo]
    tapado, cuantos = m().tapar_valores({"hondo": hondo, "token": falsos()["GITHUB_TOKEN"][0], "bien": "x"})
    assert cuantos == 2 and tapado["token"] == "<GITHUB_TOKEN>" and tapado["bien"] == "x", cuantos


def test_tapar_valores_recorre_dicts_y_listas_sin_tocar_las_claves_ni_lo_que_no_es_texto():
    token = falsos()["GITHUB_TOKEN"][1]
    datos = {"agente": "abc", "meta": {"model": "opus", "n": 3}, token: "la clave queda",
             "lecturas": [{"tool": "Grep", "input": {"pattern": token, "head_limit": 5, "multiline": False}}, None, 1.5],
             "comandos": ({"comando": "echo " + token, "exit": 0},)}
    copia = json.loads(json.dumps(datos))
    tapados, cuantos = m().tapar_valores(datos)
    assert cuantos == 2, cuantos
    assert tapados[token] == "la clave queda" and tapados["meta"] == {"model": "opus", "n": 3}
    assert tapados["lecturas"] == [{"tool": "Grep", "input": {"pattern": "<GITHUB_TOKEN>", "head_limit": 5, "multiline": False}},
                                   None, 1.5], tapados["lecturas"]
    assert tapados["comandos"] == ({"comando": "echo <GITHUB_TOKEN>", "exit": 0},), tapados["comandos"]
    assert json.loads(json.dumps(datos)) == copia, "no muta lo que recibe"
    json.loads(json.dumps(tapados, ensure_ascii=False))
    assert m().tapar_valores(copia["meta"]) == (copia["meta"], 0)


def test_claves_privadas_cuenta_las_que_tienen_cuerpo_de_clave_y_no_las_de_ejemplo():
    assert m().claves_privadas(clave_privada()) == 1
    assert m().claves_privadas("antes\n" + clave_privada() + clave_privada(tipo="", fin="\r\n")) == 2
    for ejemplo in ("-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n",
                    "-----BEGIN RSA PRIVATE KEY-----\nMIIEow...\n-----END RSA PRIVATE KEY-----\n",
                    NEGATIVOS["un bloque de clave sin fin"], NEGATIVOS["prosa"], "", None, b"bytes"):
        assert m().claves_privadas(ejemplo) == 0, ejemplo


def cuenta(**valores):
    datos = {"type": "service_" + "account", "project_id": "demo", "private_key_id": "0a1b", "client_email": "x@demo.example"}
    datos.update(valores)
    return json.dumps(datos, indent=2)


def test_una_clave_cifrada_con_una_linea_vacia_se_tapa_con_cualquier_sangria():
    partes = ["-----BEGIN RSA PRIVATE " + "KEY-----", "Proc-Type: 4,ENCRYPTED", "DEK-Info: AES-256-CBC,0011", "", "QUJDREVG" * 8, "-----END RSA PRIVATE " + "KEY-----"]
    for sangria in ("", "  ", "+", "-", " ", "\t", "# ", "+  "):
        texto = "clave: |\n" + "".join((sangria + linea if linea else "") + "\n" for linea in partes)
        tapado, cuantos, error = m().intentar_tapar(texto)
        assert (cuantos, error) == (1, None) and "QUJDREVG" not in tapado and tapado.count("\n") == texto.count("\n"), (sangria, tapado, error)


def test_un_archivo_armado_para_demorar_no_cuelga_el_chequeo_y_una_clave_escondida_en_el_se_ve():
    inicio, fin = "-----BEGIN PRIVATE " + "KEY-----", "-----END PRIVATE " + "KEY-----"
    clave = inicio + "\n" + "QUJD" * 16 + "\n" + fin + "\n"
    megas = 5 * 1024 * 1024
    for nombre, pedazo in (("sin final", inicio + "\n"), ("con finales", (inicio + "\n") * 2000 + "no es una clave\n" + fin + "\n"),
                           ("en comentarios", ("Comment: " + inicio + "\n") * 1500 + "no es una clave\n" + fin + "\n"),
                           ("una línea larguísima antes", "+" + "x" * (megas - 70000) + inicio + "\n" + "+A\n" * 21000 + "+" + fin + "\n")):
        relleno = pedazo * (megas // len(pedazo))
        antes = time.monotonic()
        m().claves_privadas(relleno)
        assert m().claves_privadas(relleno + "\n" + clave) >= 1, nombre
        assert time.monotonic() - antes < 60, "tardaba minutos, y el hook se corta a los 30 s: %s" % nombre


def test_cuenta_de_servicio_es_un_json_de_ese_tipo_con_su_clave_privada_y_no_un_texto_que_lo_nombra():
    for texto in (cuenta(private_key=clave_privada(tipo="")), cuenta(private_key=BASE64), "\ufeff" + cuenta(private_key=BASE64)):
        assert m().cuenta_de_servicio(texto) is True, texto[:60]
    nombre = '"type": "service_' + 'account"'
    for texto in (cuenta(private_key=""), cuenta(private_key=None), cuenta(type="authorized_user", private_key=BASE64),
                  cuenta(type="authorized_user", private_key=BASE64, origen="convertida de una service_" + "account"),
                  "En la consola, la credencial trae %s y una private_key." % nombre, "{" + nombre + ', "private_key": "x"',
                  json.dumps([json.loads(cuenta(private_key=BASE64))]), "", None, b"bytes"):
        assert m().cuenta_de_servicio(texto) is False, texto


def test_cuenta_de_servicio_con_una_clave_de_plantilla_no_cuenta_y_con_una_real_si():
    plantilla_pem = "-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"
    for clave in ("<PRIVATE_KEY>", plantilla_pem, "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n", "TU_CLAVE_PRIVADA",
                  "changeme", "  "):
        assert m().cuenta_de_servicio(cuenta(private_key=clave)) is False, clave
    for clave in ("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC", clave_privada(tipo=""), BASE64):
        assert m().cuenta_de_servicio(cuenta(private_key=clave)) is True, clave[:40]


def test_rutas_personales_da_la_linea_y_el_fragmento_y_no_cuenta_marcadores_ni_carpetas_comunes():
    texto = "a /home/ana/x\nb\nC:\\Users\\beto\\y y /Users/u/z\n" + '"D:\\\\Users\\\\ana\\\\w"\n'
    assert m().rutas_personales(texto) == [(1, "/home/ana/"), (3, "C:\\Users\\beto\\"), (3, "/Users/u/"),
                                           (4, "D:\\\\Users\\\\ana\\\\")], m().rutas_personales(texto)
    for limpio in ("/home/<usuario>/x", "/Users/$USER/x", "C:\\Users\\%USERNAME%\\x", "/home/{user}/x", "/home/.../x",
                   "/Users/Shared/x", "C:\\Users\\Public\\x", "C:\\Users\\Default\\x", "/api/home/ana/x", "/home/ana", "", None):
        assert m().rutas_personales(limpio) == [], limpio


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
