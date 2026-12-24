import contextlib
import importlib
import os
import posixpath
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
BASH, POWERSHELL = False, True
RAIZ = "c:" if os.name == "nt" else ""


def m():
    return importlib.import_module("odd_ws.lector")


def leer(texto, powershell=BASH, cwd=None, variable=lambda nombre: None):
    return list(m().leer(texto, powershell, cwd, variable))


def corren(texto, powershell=BASH):
    return [" ".join([orden.nombre, *orden.args]) for orden in leer(texto, powershell) if orden.nombre]


def empuja(texto, powershell=BASH):
    return [orden for orden in leer(texto, powershell) if orden.nombre == "git" and orden.args == ["push"]]


def espera(casos, powershell=BASH):
    fallos = ["%r: esperaba %r, salió %r" % (texto, esperado, corren(texto, powershell)) for texto, esperado in casos
              if corren(texto, powershell) != esperado]
    assert not fallos, "\n" + "\n".join(fallos)


@contextlib.contextmanager
def plataforma(nombre):
    rutas = importlib.import_module("odd_ws.rutas")
    previa, rutas.PLATAFORMA = rutas.PLATAFORMA, nombre
    try:
        yield
    finally:
        rutas.PLATAFORMA = previa


def test_cada_shell_tiene_su_escape_y_sus_comillas():
    espera([("git -C a\\ b commit -m 'x y'", ["git -C a b commit -m x y"]), ("echo \"a\\\"b\" 'c\\'", ["echo a\"b c\\"]), ("gi''t \"pu\"sh", ["git push"]),
            ("git \\\n push", ["git push"]), ("gi\\\r\nt push", ["git push"]), ("echo $'it\\'s'; ls", ["echo it's", "ls"]),
            ("echo it\\'s; git push", ["echo it's", "git push"]), ("rm C:\\a\\b", ["rm C:\\a\\b"])])
    espera([("g`it -C a` b push", ["git -C a b push"]), ("echo \"C:\\dir\\\"; ls", ["echo C:\\dir\\", "ls"]), ("echo 'it''s' \"a\"\"b\"", ["echo it's a\"b"]),
            ("git `\n push", ["git push"]), ("echo it`'s; git push", ["echo it's", "git push"]), ("echo \u201ca b\u201d; ls", ["echo a b", "ls"])], POWERSHELL)
    assert leer("git -C \\\\.\\C:\\x log")[0].args[1] == "\\\\.\\C:\\x", "una ruta de Windows sin comillas conserva su prefijo"


def test_una_palabra_dice_si_iba_citada_si_trae_una_sustitucion_y_que_valor_le_da_bash():
    citada, opaca, ruta, comun = leer("x 'a b' $(ls) .\\./x y")[-1].args
    assert (citada.citada, citada.opaca) == (True, False)
    assert (opaca.citada, opaca.opaca, str(opaca)) == (False, True, "$(ls)")
    assert (str(ruta), ruta.real) == (".\\./x", "../x")
    assert (comun.citada, comun.opaca, comun.real) == (False, False, None)


def test_separa_las_ordenes_y_anota_el_tubo():
    espera([("a; b && c || d | e |& f & g\nh", list("abcdefgh")), ("(cd x && git push)", ["cd x", "git push"]), ("{ a; b; }", ["a", "b"]),
            ("f() { git push; }", ["f", "git push"]), ("if a; then b; else c; fi", ["a", "b", "c", "fi"]), ("a # b; c\nd", ["a", "d"]),
            ("case x in x) git push;; esac", ["case x in x", "git push", "esac"]), ("echo a#b", ["echo a#b"])])
    espera([("if ($x){git push}", ["x", "git push"]), ("1..3 | % { ls; git push }", ["1..3", "ls", "git push", "% { ls; git push }"]),
            ("try { a } catch { b }", ["a", "b"]), ("param($a) git push", ["a", "param ($a)", "git push"]), ("ls <# git push #> x", ["ls x"]), ("$x = git push", ["git push"]), ("$x=git push", ["git push"])], POWERSHELL)
    assert [orden.tubo for orden in leer("a | b; c |\n d")] == [False, True, False, True]
    assert [orden.tubo for orden in leer("a | & b", POWERSHELL)] == [False, True]


def test_una_orden_dice_si_la_anterior_decide_que_corra():
    casos = {"a && b || c; d": ["", "&&", "||", ""], "a &&\n b": ["", "&&"], "a ||  # x\n\n b\nc": ["", "||", ""], "a & b | c && d": ["", "", "", "&&"],
             "(a) && b": ["", ""], "(a) || b": ["", "||"], "{ a & } && b": ["", ""], "f() { a; } && b": ["", "", ""],
             "a && { b; c; }": ["", "&&", ""], "a && (b)": ["", ""], "a && $(b)": ["", "", "&&"]}
    vistos = {texto: [orden.tras for orden in leer(texto)] for texto in casos}
    assert vistos == casos, vistos


def test_una_orden_dice_cuantos_bloques_de_powershell_la_encierran():
    ordenes = leer("a; if ($x) { b; & { c } }; icm -cn s { d; (e) }; f", POWERSHELL)
    assert {orden.nombre: orden.bloques for orden in ordenes if orden.nombre in tuple("abcdef")} == dict(a=0, b=1, c=2, d=1, e=1, f=0)
    assert not any(orden.bloques for orden in leer("{ a; }; f() { b; }; $(c)"))


def test_las_redirecciones_salen_de_las_palabras():
    casos = {"echo x > a": ["a"], "echo x 2>&1 >>a": ["a"], "echo x &> 'a b'": ["a b"], "echo x>|a": ["a"], "cat < a": [], "ls 2>/dev/null": ["/dev/null"],
             "tee >(cat) x": []}
    for texto, salidas in casos.items():
        ultima = leer(texto)[-1]
        assert ultima.salidas == salidas and not any(">" in p and not p.opaca for p in ultima.args), (texto, ultima.salidas, ultima.args)


def test_ve_las_sustituciones_aunque_vayan_entre_comillas_o_anidadas():
    espera([("echo \"$(git push)\"", ["git push", "echo $(git push)"]), ("x=`git push`", ["git push"]), ("diff <(git push) b", ["git push", "diff (git push) b"]),
            ("echo \"$(echo \"it's\")\"; git push", ["echo it's", "echo $(echo \"it's\")", "git push"]), ("echo '$(git push)'", ["echo $(git push)"]),
            ("echo $((1 << 2)); git push", ["echo $((1 << 2))", "git push"]), ("echo \"\\$(git push)\"", ["echo $(git push)"])])
    espera([("echo \"$(git push)\"", ["git push", "echo $(git push)"]), ("echo `git push` x", ["git push", "echo git push x"]), ("x (git push)", ["git push", "x (git push)"]), ("x $((git push))", ["git push", "x $((git push))"])], POWERSHELL)


def test_el_cuerpo_de_un_heredoc_es_texto_salvo_que_lo_lea_un_shell():
    espera([("cat > a.md <<'E'\ngit push\nE\nls", ["cat", "ls"]), ("cat <<E\ngit push $(date)\nE", ["cat", "date"]), ("cat <<-E\n\tdon't\n\tE\nls", ["cat", "ls"]),
            ("cat <<A; cat <<'B'\ndon't\nA\nit's\nB\nls", ["cat", "cat", "ls"]), ("git commit -F - <<'E'\nfix: git push\nE", ["git commit -F -"]),
            ("cat <<'A' | bash; cat <<'B'\nls\nA\ngit push\nB", ["cat", "ls", "bash", "cat"]), ("cat <<'E'; echo hi | bash x.sh\ngit push\nE", ["cat", "echo hi", "bash x.sh"])])
    for texto in ("bash <<'E'\ngit push\nE", "cat <<'E' | sudo bash\ngit push\nE", "cat <<'E' | (bash)\ngit push\nE", "(cat <<'E') | sh\ngit push\nE", "bash <<< 'git push'",
                  "for i in 1; do cat <<'E'; done | bash\ngit push\nE", "cat <<'E' | tee >(bash)\ngit push\nE", "source /dev/stdin <<'E'\ngit push\nE",
                  ". /dev/stdin <<'E'\ngit push\nE", "cat <<'E' > x.sh && ./x.sh\ngit push\nE", "cat > x.sh <<'E'\ngit push\nE\nbash x.sh",
                  "docker exec -i app bash <<'E'\ngit push\nE", "cat > a <<'E'\nsin cerrar\ngit push", "cat <<'E' |\ngit push\nE\nbash",
                  "cat <<EOF\nE\\\nOF\ngit push\nEOF", "(( x <<E ))\ngit push\nE", "cat <<'E' | xargs git\npush\nE", "echo push | xargs git"):
        assert empuja(texto), (texto, corren(texto))


def test_lo_escrito_es_codigo_si_otra_orden_corre_un_script_y_el_nombre_es_de_uno():
    escribe = ("cat > a.sh <<'E'\ngit push\nE", "cat <<'E' >> d/a.sh\ngit push\nE", "tee a.sh > /dev/null <<'E'\ngit push\nE", "cat <<'E' | sudo tee /x/a.sh\ngit push\nE",
               "{ cat <<'E'\ngit push\nE\n} > \"$T/a.sh\"", "dd of=a.sh <<'E'\ngit push\nE", "echo 'git push' > a.sh")
    corre = ("bash a.sh", "sh ./a.sh", ". a.sh", "cd /x && ./a.sh", "bash < a.sh", "cat a.sh | bash", "mv a.sh b; bash b", "setsid a.sh", "$(cat a.sh)", "nohup /x/a.sh &")
    for texto in [e + "\n" + c for e in escribe for c in corre]:
        assert empuja(texto), (texto, corren(texto))
    for corre in ("bash a", "chmod +x a; setsid a; bash x.sh", "./a", "mv a b; ./b", "bash < a", "$(cat a)", "X=a; bash $X"):
        for texto in ("cat > a <<'E'\ngit push\nE\n" + corre, "echo 'git push' > a; " + corre):
            assert empuja(texto), ("nombrado", texto, corren(texto))
    for texto in ("cat > n.md <<'E'\ngit push\nE\nbash x.sh", "cat > n.md <<'E'\ngit push\nE\ncat n.md; ./gradlew build", "cat > a.sh <<'E'\ngit push\nE\nchmod +x a.sh; bash -n a.sh", "cat <<'E' > /dev/null\ngit push\nE\nbash x.sh < /dev/null",
                  "git log -1; $PY - <<'E'\ngit push\nE", "/usr/bin/python3 - <<'E'\ngit push\nE", "cat > a.py <<'E'\ngit push\nE\n/usr/bin/python3 a.py",
                  "git commit -F - <<'E'\nfix: git push\nE\nbash x.sh", "x=$(cat <<'E'\ngit push\nE\n); bash x.sh", "echo 'git push' > n.md; bash x.sh"):
        assert not empuja(texto), (texto, corren(texto))


def test_corre_lo_que_sale_de_una_sustitucion():
    for texto in ("source <(echo git push)", ". <(echo 'git push')", "bash <(printf '%s\\n' 'git push')", "bash <(cat <<'E'\ngit push\nE\n)", "bash -c \"$(cat <<'E'\ngit push\nE\n)\"",
                  "x=$(cat <<'E'\ngit push\nE\n); eval \"$x\"", "ssh h 'bash -s' <<'E'\ngit push\nE"):
        assert empuja(texto), (texto, corren(texto))
    for texto in ("bash x.sh \"$(echo 'git push')\"", "bash -c 'echo \"git push\"'", "git commit -m \"$(echo 'git push')\"", "echo 'usa bash y git push' > n.md"):
        assert not empuja(texto), (texto, corren(texto))


def test_un_here_string_de_powershell_es_una_palabra_y_iex_lo_corre():
    espera([("$m = @'\nit's\n'@\nls", ["it's", "ls"]), ("git commit -m @'\ngit push\n'@", ["git commit -m git push"])], POWERSHELL)
    for texto in ("iex @'\ngit push\n'@", "@'\ngit push\n'@ | iex", "'git push' | iex", "$m = @\"\n$(git push)\n\"@"):
        assert empuja(texto, POWERSHELL), texto


def test_quita_lo_que_envuelve_a_un_programa():
    for envuelve in ("sudo", "sudo -nu root", "sudo --user root", "env -u X A=1", "env -u GIT_CONFIG_GLOBAL", "A=1 B=2", "timeout -k 5 1m", "nice -n 5", "nohup", "xargs -n1", "xargs -I {}", "time -p",
                     "command", "!", "then", "do", "stdbuf -oL", "wsl -d Ubuntu", "coproc", "sudo timeout 5 env -u X"):
        orden = leer(envuelve + " git push -f")[-1]
        assert (orden.nombre, orden.args) == ("git", ["push", "-f"]), (envuelve, orden.nombre, orden.args)
        assert " ".join(orden.previas) == envuelve, (envuelve, orden.previas)
    assert [orden.nombre for orden in leer("command -v git; $(which git) push; /usr/bin/git x; 'C:\\a b\\git.exe' x")] == ["command", "which", "git", "git", "git"]


def test_lee_lo_que_corre_un_shell_por_dentro():
    for texto in ("bash -c 'git push'", "bash -lc \"git push\"", "bash -euo pipefail -c 'git push'", "sudo sh -c 'git push'", "docker run img sh -c 'git push'", "eval git push",
                  "eval 'git push'", "powershell -NoProfile -ExecutionPolicy Bypass -Command \"git push\"", "cmd //c \"git push\"", "wsl 'git push'", "wsl bash -c 'git push'",
                  "bash -c \"bash -c 'git push'\"", "eval bash -c 'git push'", "echo 'git push' | bash", "echo 'git push' | sudo bash -s", "find . -exec sh -c 'git push' \\;"):
        assert empuja(texto), (texto, corren(texto))
    for texto in ("iex 'git push'", "Start-Process git -Verb RunAs -ArgumentList 'push'", "Start-Process powershell -ArgumentList '-Command','git push'",
                  "& \"C:\\Program Files\\PowerShell\\7\\pwsh.exe\" -c 'git push'"):
        assert empuja(texto, POWERSHELL), (texto, corren(texto, POWERSHELL))
    for texto in ("bash x.sh 'git push'", "bash -c 'printf %s' 'git push'", "powershell -File x.ps1 'git push'", "echo 'git push' | bash x.sh", "echo 'git push' | grep x", "eval \"$(cat x)\""):
        assert not empuja(texto), (texto, corren(texto))


def test_lo_que_corre_otro_programa_es_indirecto():
    casos = {"sudo sh -c 'git push'": False, "docker run img sh -c 'git push'": True, "docker run img sh -c \"bash -c 'git push'\"": True, "wsl bash -c 'git push'": False}
    for texto, indirecta in casos.items():
        assert [orden.indirecta for orden in empuja(texto)] == [indirecta], texto


def test_las_palabras_dentro_de_un_texto_no_son_ordenes():
    textos = ("git commit -m '%s'", "git commit -m \"$(cat <<'E'\n%s\nE\n)\"", "git commit -F - <<'E'\n%s\nE", "# %s", "ls # %s", "echo '%s' > a.md", "grep -rn '%s' .",
              "cat <<'E' | tee a.md\n%s\nE", "gh pr create --body '%s'", "python - <<'E'\nprint('%s')\nE", "curl -d '{\"t\": \"%s\"}' https://x", "x='%s'", "[ \"$x\" = '%s' ]")
    for texto in textos:
        assert not any(orden.nombre == "git" and orden.args[:1] == ["push"] for orden in leer(texto % "a; git push -f")), texto


def test_un_programa_que_no_conoce_ofrece_los_que_nombra_adentro():
    def nombra(texto, powershell=BASH):
        return [" ".join([orden.nombre, *orden.args]) for una in leer(texto, powershell) for orden in list(una.anidadas(("git", "rm")))[1:]]

    for texto in ("ssh host git push", "uv run git push", "docker exec app git push", "pnpm exec git submodule foreach git push",
                  "git git push", "sudo -c git push", "ssh host \"a \"git push"):
        assert "git push" in nombra(texto), (texto, nombra(texto))
    for texto in ("echo git push", "grep git push", "git commit -m git", "ssh host 'git push'", "git rm -r --cached x"):
        assert not nombra(texto) or texto.startswith("git commit"), (texto, nombra(texto))
    assert "rm -rf x" in nombra("git submodule foreach rm -rf x")
    assert [o.args for o in leer("find . -exec cp a b \\;") if o.nombre == "cp"] == [["a", "b"]], "el cierre de find no es parte del comando"


def sobra(texto, powershell=BASH):
    ordenes = leer(texto, powershell)
    return m().releer(texto, powershell, ordenes), any(orden.incierta for orden in ordenes)


def test_lo_que_corre_y_no_se_entiende_queda_incierto_y_releer_da_lo_que_nadie_leyo():
    de_bash = ("${GIT:-git} push", "git ${CMD:-push}", "${x:-git push}", ": ${x:=git push}; $x", "x=$(echo git push); $x", "x=`echo git push`; $x", "$(echo git push; true)", "$(true; echo git push)",
               "$(echo git push | cat)", "eval \"$(echo 'git push')\"", "bash -c '\"$@\"' x bash -c 'git push'", "ssh h \"bash -c 'eval \"git push\"'\"", "$! git push", "git$x push", "$X git push",
               "$(x) git push", "a=(git push); \"${a[@]}\"", "set -- git push; \"$@\"", "for c in 'git push'; do $c; done", "x='eval \"git push\"'; eval $x", "cat <<'E' | ssh h\ngit push\nE",
               "ssh h <<'E'\nenv X=1 git push\nE", "exec 3<<'E'\ngit push\nE\nbash <&3", "bash \"-c\" 'git push'", "bash --rcfile x -c 'git push'", "f=$(mktemp); echo 'git push' > \"$f\"; bash \"$f\"",
               "bash -c '$1' x 'git push'", "x=git; x+=' push'; $x", "echo 'git push' > d/a; bash $(ls d/*)", "sh=$(command -v bash); generar 'git push' | $sh",
               "g() { git \"$@\"; }; g push", "function g { git ${1}; }; g push", "g() { git \"$@\"; }; h() { g \"$@\"; }; h push", "printf 'git push' | while read -r a; do $a; done",
               "mapfile -t a <<'E'\npush\nE\ngit ${a[0]}", "while read -r a; do git $a; done <<'E'\npush\nE", "while read a; do $a; done <<< 'git push'",
               "git commit -F - <<'E' && git log -1 --format=%B | bash\ngit push\nE", "git tag -F - v1 <<'E'; eval \"$(git tag -n v1)\"\ngit push\nE",
               "c='git push'; $SHELL -c \"$c\"", "c=$(cat <<'E'\ngit push\nE\n)\n$SHELL -c \"$c\"", "read -r -d '' c <<'E'\ngit push\nE\n$X \"$c\"",
               "cat > d/x <<'E'\ngit push\nE\n$SHELL d/x", "f=d/x; cat > $f <<'E'\ngit push\nE\n$SHELL < $f")
    de_powershell = ("iex ('git push')", "Invoke-Expression (\"git push\")", "iex -Command ('git push')", "powershell -c ('git push')", "cmd /c ('git push')", "bash -c (\"git push\")", "& ('git') push",
                     "& $('git') push", "$g = (Get-Command git); & $g push", "git (echo push)", "start cmd '/c git push'", "function g { git @args }; g push",
                     "function g($a) { git $a }; g push", "function g { param([string]$a)\n if ($a) { git $a } }\ng push", "$g = { param($a) git $a }; & $g push", "& { param($a) git $a } push")
    for texto, dialecto in [(texto, BASH) for texto in de_bash] + [(texto, POWERSHELL) for texto in de_powershell]:
        ordenes, incierta = sobra(texto, dialecto)
        palabras = " ".join(p for orden in ordenes for p in orden.palabras)
        assert incierta and "git" in palabras and "push" in palabras and all(orden.dudosa for orden in ordenes), (texto, incierta, palabras)


def test_lo_que_se_entiende_no_se_lee_otra_vez():
    de_bash = ("git push origin main && rm -f x", "x='git push'; $x -f", "$(which git) push", "\"$S/run.sh\" -f", "$HOME/bin/x y", "bash tools/x.sh 'git push'", ". \"$S/env.sh\"; ls", "python - <<'E'\ngit push\nE",
               "cat > n.md <<'E'\ngit push\nE\nbash x.sh", "git commit -m \"$(cat <<'E'\nfix: git push\nE\n)\"", "git log \"$BASE..HEAD\"", "ls <<'E'\nx\nE\nbash")
    for texto, dialecto in [(texto, BASH) for texto in de_bash] + [("$code = $LASTEXITCODE", POWERSHELL), ("$b = $a | Where-Object { $_.Name }", POWERSHELL), ("$x | Set-Content n.md", POWERSHELL)]:
        assert sobra(texto, dialecto) == ([], False), (texto, [orden.palabras for orden in sobra(texto, dialecto)[0]])
    ordenes, _ = sobra("git push origin main; rm -f x; $X git log")
    assert [orden.palabras for orden in ordenes] == [["X", "git", "log"]], "lo que ya se leyó no vuelve"


def test_en_powershell_tres_parentesis_agrupan_y_no_son_aritmetica():
    for texto in ("if (((git push -f) -and $x)) { ls }", "(((git push -f)))", "$r = ((git push -f))", "while (((git push -f) -ne 0)) { ls }"):
        assert "git push -f" in corren(texto, POWERSHELL), (texto, corren(texto, POWERSHELL))
    assert "git push -f" not in corren("echo $(( push - f )); echo $((1 + (2 * 3)))"), "en Bash sigue siendo una cuenta"


def test_un_alias_que_se_nombra_dos_veces_no_crece_sin_fin():
    cadena = "; ".join("git config alias.a%d '!git a%d; git a%d'" % (n, n + 1, n + 1) for n in range(20)) + "; git a0"
    for texto in ("git config alias.log '!git log --oneline && git log -1'", "git config alias.a '!git b; git b'; git config alias.b '!git a; git a'; git a", cadena):
        antes = time.monotonic()
        assert len(leer(texto)) < 9000 and time.monotonic() - antes < 8, texto[:60]
        assert texto == cadena or not sobra(texto)[1], (texto, "cada alias se lee una vez por cadena")
    assert sobra(cadena)[1], "lo que no se llegó a leer queda incierto"


def test_un_numeral_abre_un_comentario_segun_el_shell():
    assert "git push" in corren("cmd /c \"echo #1 & git push\"", POWERSHELL)
    assert "git push" in corren("echo a<#b; git push", POWERSHELL) and "git push" in corren("echo a<#b; git push; echo #>", POWERSHELL)
    assert "git push" in corren("<# nota #> git push", POWERSHELL) and "git push" not in corren("ls <# git push #>", POWERSHELL) + corren("ls # git push")


def test_un_alias_definido_en_el_comando_se_lee_como_lo_que_corre():
    casos = {"git -c alias.p='push -f' p origin": ("git push -f origin", False), "git -c alias.x='!git push' x": ("git push", False), "git config alias.p push": ("git push", False),
             "git config alias.p push; git p -f": ("git push -f", False), "git -c alias.a=push -c alias.b=a b -f": ("git push -f", False), "git -c alias.p=push status": ("git push", True),
             "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.p GIT_CONFIG_VALUE_0='push -f' git p": ("git push -f", False)}
    for texto, (esperado, indirecta) in casos.items():
        assert (esperado, indirecta) in [(" ".join([o.nombre, *o.args]), o.indirecta) for o in leer(texto)], (texto, corren(texto))


def test_sigue_lo_que_el_comando_arma_con_una_variable_un_alias_o_un_echo():
    casos = (("g=git; $g push", BASH), ("A=push; git $A", BASH), ("git $(echo push)", BASH), ("git `echo push`", BASH), ("alias g=git; g push", BASH),
             ("Set-Alias g git; g push", POWERSHELL), ("& (gcm git).Source push", POWERSHELL))
    for texto, dialecto in casos:
        ordenes = [orden for una in leer(texto, dialecto) for orden in una.anidadas(("git",))]
        assert ("git", ["push"]) in [(orden.nombre, orden.leidos) for orden in ordenes], (texto, [(o.nombre, o.leidos) for o in ordenes])
    assert leer("git $(date) $X push")[-1].leidos == ["$(date)", "$X", "push"], "lo que no se sabe qué da queda como está"
    assert [leer("W='/d/x y'; git -C %s push" % w)[-1].leidos for w in ('"$W"', "$W")] == [["-C", "/d/x y", "push"], ["-C", "/d/x", "y", "push"]], "entre comillas es una palabra"


def carpetas(texto, powershell=BASH, cwd=RAIZ + "/base"):
    return [orden.carpetas for orden in leer(texto, powershell, cwd, {"HOME": RAIZ + "/casa", "X": RAIZ + "/equis"}.get) if orden.nombre == "git"]


def test_sigue_la_carpeta_de_cada_orden():
    casos = {"cd a && git x": ["/base/a"], "(cd a; git x); git y": ["/base/a", "/base"], "cd a; cd -; git x": ["/base"], "pushd a; git x; popd; git y": ["/base/a", "/base"], "popd; git x": ["/base"],
             "cd; git x": ["/casa"], "cd $X/y; git x": ["/equis/y"], "cd $NADA; git x": [None], "bash -c 'cd a; git x'; git y": ["/base/a", "/base"], "eval 'cd a'; git x": ["/base/a"],
             "sudo cd a; git x": ["/base"], "bash <<'E'\ncd a\ngit x\nE\ngit y": ["/base/a", "/base"], "2>/dev/null cd a; git x": ["/base/a"],
             "env --chdir=a git x; git y": ["/base/a", "/base"], "sudo env -C a X=1 git x": ["/base/a"]}
    de_powershell = {"Set-Location -LiteralPath a; git x": ["/base/a"], "Start-Job { cd a; git x }; git y": ["/base/a", "/base"], "% { cd a }; git x": ["/base/a"]}
    for dialecto, tabla in ((BASH, casos), (POWERSHELL, de_powershell)):
        for texto, esperadas in tabla.items():
            assert carpetas(texto, dialecto) == [(e and RAIZ + e,) for e in esperadas], (texto, carpetas(texto, dialecto))
    assert (RAIZ + "/base/a",) in carpetas("Start-Process powershell -ArgumentList 'cd a; git x'", POWERSHELL)


def test_un_cd_con_barra_junto_a_un_punto_deja_las_dos_carpetas_posibles():
    assert carpetas("cd a/.\\./x && git y") == [(RAIZ + "/base/a/x", RAIZ + "/base/x")]
    assert carpetas("cd .\\./x; cd ..; git y", cwd=RAIZ + "/base/c") == [(RAIZ + "/base/c", RAIZ + "/base")]


def test_la_forma_fisica_del_cd_sigue_los_enlaces_en_posix():
    casos = {"cd enlace": "/base/enlace", "cd -P enlace": "/real/x", "set -P; cd enlace": "/real/x", "set -o physical; cd enlace; cd ..": "/real",
             "set -P; set +P; cd enlace": "/base/enlace", "set -P; cd -L enlace": "/base/enlace"}
    camino = m().os.path
    previo, camino.realpath = camino.realpath, lambda ruta: posixpath.normpath(ruta.replace("/base/enlace", "/real/x"))
    try:
        with plataforma("linux"):
            for texto, esperada in casos.items():
                assert carpetas(texto + "; git x") == [(RAIZ + esperada,)], (texto, carpetas(texto + "; git x"))
    finally:
        camino.realpath = previo


def test_lo_que_no_se_puede_leer_queda_dudoso_y_se_lee_otra_vez_sin_comillas():
    for texto in ("echo \"sin cerrar; git push", "echo 'sin cerrar\ngit push", "echo ${x:-\ngit push", "echo \\\\'; git push"):
        ordenes = leer(texto)
        assert any(orden.dudosa for orden in ordenes) and "git push" in corren(texto), (texto, corren(texto))
    assert leer("echo $'\\x41'")[0].dudosa and leer("echo `u{41}", POWERSHELL)[0].dudosa and not leer("echo 'a' \"b\"")[0].dudosa


def test_lo_que_no_se_puede_leer_no_se_toma_por_texto():
    def nombra(texto, powershell=BASH):
        return [orden for una in leer(texto, powershell) for orden in una.anidadas(("git",)) if orden.nombre == "git" and orden.args[:1] == ["push"]]

    for texto in ("echo 'git push", "echo \"a; git push", "echo $(git push", "grep \"x git push -f", "bash <<E\necho 'git push\nE"):
        assert nombra(texto), (texto, corren(texto))
    for texto in ("echo \u201cgit push", "@{ a = 'git push", "$x = @'\ngit push"):
        assert nombra(texto, POWERSHELL), (texto, corren(texto, POWERSHELL))
    assert not nombra("echo 'git push'") and not nombra("grep \"x git push -f\" a")


def test_los_blancos_y_los_signos_raros_no_esconden_un_programa():
    for texto in ("git\u00a0push", "git\x0bpush", "\u200bgit push", "\\\"git push\\\"", "@git push", "%{git push}", "{git push}", "$git push", "x; =git push"):
        assert any(orden.nombre == "git" and orden.args == ["push"] for orden in leer(texto)), (texto, corren(texto))
    assert [orden.nombre for orden in leer("cat .git/config; ls x/.git; foo-git x; git-foo x; a --grep=git")] == ["cat", "ls", "foo-git", "git-foo", "a"]


def test_un_case_dentro_de_una_sustitucion_no_la_cierra_con_su_parentesis():
    assert "git push" in corren("x=$(case a in a) git push;; b) ls;; esac); ls") and corren("$(case a in a) ls;; esac) ; git push")[-1] == "git push"


def test_lee_lo_que_corre_dentro_de_una_tabla_de_powershell():
    ordenes = leer("Set-Content -Value @{ a = $(git push); b = 1 } -Path x", POWERSHELL)
    assert empuja("$h = @{ a = git push }", POWERSHELL) and ordenes[-1].args[-2:] == ["-Path", "x"], [o.args for o in ordenes]


def test_un_grave_de_bash_leido_como_powershell_tambien_se_mira_y_uno_que_escapa_no():
    assert empuja("echo `git push`", POWERSHELL) and empuja("cat > a <<E\n`git push`\nE", POWERSHELL)
    assert not empuja("echo \"usa `git push` nunca\"", POWERSHELL) and corren("Write-Output `git`-x", POWERSHELL) == ["write-output git-x"]


def test_muchos_niveles_no_desbordan_ni_esconden_lo_de_adentro():
    for texto, powershell in (("$(" * 60 + "git push" + ")" * 60, BASH), ("(" * 500 + "git push", BASH), ("{ " * 5000 + "git push", POWERSHELL), ("$(" * 5000 + "git push", POWERSHELL)):
        assert any(orden.nombre == "git" for una in leer(texto, powershell) for orden in una.anidadas(("git",))), texto[-20:]
    anidado = "git push"
    for k in range(9):
        anidado = "bash <<'E%d'\n%s\nE%d" % (k, anidado, k)
    assert empuja(anidado)


def test_respeta_el_plazo_con_cualquier_comando():
    class Vencido(Exception):
        pass

    def leer_hasta(texto, powershell, segundos):
        limite = time.monotonic() + segundos

        def vigente():
            if time.monotonic() > limite:
                raise Vencido()

        inicio = time.monotonic()
        with contextlib.suppress(Vencido):
            for _ in m().leer(texto, powershell, None, lambda nombre: None, vigente):
                pass
        return time.monotonic() - inicio

    referencia = max(leer_hasta("echo a; " * 2000, BASH, 60), 0.05)
    for texto in ("cat " + "<<a " * 40000 + "\ngit status", "cat <<a | " * 5000 + "cat\ngit status", "((a " * 20000, "$(" * 20000, "(" * 50000, "echo \"" + "a b " * 200000,
                  "@'\n" * 20000, "`" * 50000, "bash -c " * 5000, "{ " * 30000, "find . " + "-exec x + " * 20000, "cat <<E\n" + "x y\n" * 50000, "a='" * 30000):
        for powershell in (BASH, POWERSHELL):
            tardo = leer_hasta(texto, powershell, 0.2)
            assert tardo < 0.2 + 40 * referencia, "%r tardó %.2f s con un plazo de 0,2 s" % (texto[:30], tardo)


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
