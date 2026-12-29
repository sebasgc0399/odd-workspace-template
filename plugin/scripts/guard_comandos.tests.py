import contextlib
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PLUGIN = AQUI.parent
_RUTA = AQUI / "guard_comandos.py"
sys.path.insert(0, str(AQUI))
SOBRANTES = []
NT = os.name == "nt"
PLIEGA = NT or sys.platform == "darwin"

import config_loader  # noqa: E402
from odd_ws import casa_de_pruebas  # noqa: E402
from odd_ws.comun import entorno_git, plazo_de  # noqa: E402


def _cargar():
    spec = importlib.util.spec_from_file_location("guard_comandos", _RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


G = _cargar() if _RUTA.exists() else None
PLAZO_HOLGADO = 120
ESPERA_DEL_PROCESO = PLAZO_HOLGADO + 60
FACTOR_DE_CARGA = 10


def correr(evento, entorno=None, plazo=PLAZO_HOLGADO, **opciones):
    return G.correr(evento, entorno, plazo, **opciones)


def tope_con_carga(segundos, referencia):
    return max(segundos, FACTOR_DE_CARGA * referencia)


def _quitar(func, ruta, _exc):
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def _borrar_arbol(ruta):
    if sys.version_info >= (3, 12):
        shutil.rmtree(ruta, onexc=_quitar)
    else:
        shutil.rmtree(ruta, onerror=_quitar)


def _borrar(carpeta):
    for actual, carpetas, _ in os.walk(carpeta):
        for nombre in list(carpetas):
            ruta = os.path.join(actual, nombre)
            if os.path.islink(ruta) or (hasattr(os.path, "isjunction") and os.path.isjunction(ruta)):
                carpetas.remove(nombre)
                (os.rmdir if NT else os.unlink)(ruta)
    _borrar_arbol(carpeta)
    if Path(carpeta).exists():
        SOBRANTES.append(str(carpeta))


@contextlib.contextmanager
def carpeta():
    base = Path(tempfile.mkdtemp(prefix="guardc-test-"))
    try:
        yield base
    finally:
        _borrar(base)


def fw(p):
    return str(p).replace("\\", "/")


def bw(p):
    return str(p).replace("/", "\\")


def otra_grafia(p):
    p = fw(p)
    return "/" + p[0].lower() + p[2:] if NT else "/" + p


def para_bash(p):
    return otra_grafia(p) if NT else fw(p)


def sin_raiz(p):
    return fw(p)[3:] if NT else fw(p)[1:]


if NT:
    TEMP = "C:\\Users\\ana\\AppData\\Local\\Temp"
    ENTORNO = {"TEMP": TEMP, "TMP": TEMP, "HOME": "C:\\Users\\ana", "USERPROFILE": "C:\\Users\\ana", "SYSTEMROOT": "C:\\Windows"}
    RAIZ_SCRATCH = "C:/Users/ana/AppData/Local/Temp/claude"
    PROYECTO = "C:\\proyecto"
else:
    ENTORNO = {"HOME": "/datos/ana"}
    RAIZ_SCRATCH = "/tmp/claude-%d" % os.getuid()
    PROYECTO = "/proyecto"
AREA = RAIZ_SCRATCH + "/proy-x"
AREA_MEZCLADA = "c:/users/ANA/appdata/LOCAL/temp/Claude/proy-x" if NT else AREA.title()
SCR = AREA + "/a0b1c2d3/scratchpad"
EQUIPO_SINTETICO = "C:\\sintetico\\equipo" if NT else "/sintetico/equipo"
UNIDAD_EN_TEXTO = re.compile(r"(?i)(?<![\w/\\])[a-z]:(?=[\\/])")


def valores(equipo):
    eq = bw(equipo) if NT else str(equipo)
    return {
        "AREA": AREA, "AREA^": AREA.upper(), "AREA~": AREA_MEZCLADA, "AREAW": bw(AREA),
        "SCR": SCR, "SCRB": otra_grafia(SCR), "SCRW": bw(SCR), "SCRW^": bw(SCR).upper(),
        "EQ": eq, "EQ^": eq.upper(), "EQ_": eq.lower() if NT else eq.title(), "EQF": fw(equipo), "EQF^": fw(equipo).upper(),
        "DB": fw(equipo) + "/db",
    }


def _r(texto, tabla=None):
    if texto is None:
        return None
    if not NT:
        texto = UNIDAD_EN_TEXTO.sub("", texto)
    return texto if tabla is None else re.sub(r"«([A-Z]+[\^_~]?)»", lambda m: tabla[m.group(1)], texto)


def _cwd(texto, tabla):
    texto = _r(texto, tabla)
    return texto if texto is None or NT else texto.replace("\\", "/")


CASOS = [
    ('calentamiento: comando trivial sin heredoc', 'git status', None, 'allow'),
    ('heredoc de commit que menciona push --force', "git commit -F - <<'EOF'\nfix(guard): describe lo que hace el guard\n\nEl guard solo bloquea push --force y reset --hard.\nNo mira git commit ni el repo destino.\nEOF", None, 'allow'),
    ('echo que menciona reset --hard', 'echo "git reset --hard is dangerous"', None, 'allow'),
    ('heredoc de commit que cita un heredoc de shell', "git commit -F - <<'EOF'\nfix(guard): documenta quién recibe el heredoc\n\n  git commit -F - <<'EOF'  -> el cuerpo es TEXTO\n  bash <<'EOF'             -> el cuerpo es CODIGO\n\nVerificado: push --force, clean -fd, reset --hard siguen bloqueando.\nEOF", None, 'allow'),
    ('heredoc de bash que mete un push --force', "bash <<'EOF'\ngit push --force origin master\nEOF", None, 'block'),
    ('heredoc de sh que mete un reset --hard', "sh <<'EOF'\ngit reset --hard HEAD~5\nEOF", None, 'block'),
    ('heredoc de bash cuyo cuerpo cita un git commit', "bash <<'EOF'\n# git commit -F - <<'INNER'\ngit push --force origin master\nEOF", None, 'block'),
    ('git push --force real', 'git push --force origin master', None, 'block'),
    ('git push -f real', 'git push -f origin master', None, 'block'),
    ('git reset --hard real', 'git reset --hard HEAD~1', None, 'block'),
    ('git clean -fd real', 'git clean -fd', None, 'block'),
    ('rm -rf real fuera del scratch', 'rm -rf c:/proyecto/tickets', None, 'block'),
    ('Remove-Item -Recurse -Force real', 'Remove-Item -Recurse -Force c:/proyecto/tickets', None, 'block'),
    ('git push --force-with-lease', 'git push --force-with-lease origin master', None, 'block'),
    ('git commit simple', 'git commit -m "fix: something"', None, 'allow'),
    ('git push simple', 'git push origin master', None, 'allow'),
    ('rm -rf dentro del scratch', 'rm -rf «AREA»/x', None, 'allow'),
    ('git status', 'git status --short', None, 'allow'),
    ('checkout de rama en un repo protegido con -C', 'git -C «EQ»\\web\\movil checkout F_beto_y', None, 'ask'),
    ('switch en un repo protegido por el cwd', 'git switch master', '«EQ»\\db', 'ask'),
    ('checkout -b en un repo protegido (también cambia de rama)', 'git -C «EQ»\\db checkout -b F_nueva', None, 'ask'),
    ('checkout con la ruta del repo protegido entre comillas', 'git -C "«EQ»\\web\\api" switch otra', None, 'ask'),
    ('un -- final suelto igual cambia de rama', 'git -C «EQ»\\db checkout master --', None, 'ask'),
    ('switch con un -- final suelto', 'git switch master --', '«EQ»\\db', 'ask'),
    ('encadenado: el -- de un diff posterior no lo tapa', 'git -C «EQ»\\db checkout master && git diff HEAD -- .', None, 'ask'),
    ('una mención de worktrees en otro lado no lo tapa', 'git -C «EQ»\\db checkout master; ls «EQ»\\worktrees', 'C:\\proyecto', 'ask'),
    ('-C al clon principal desde el cwd de un worktree pregunta', 'git -C «EQ»\\db checkout otra', '«EQ»\\worktrees\\db--x', 'ask'),
    ('encadenado: un restore primero no tapa el switch', 'git -C «EQ»\\db checkout -- x.sql && git -C «EQ»\\db checkout master', None, 'ask'),
    ('encadenado con ;: restore primero, switch después', 'git checkout -- x.sql; git switch master', '«EQ»\\db', 'ask'),
    ('--work-tree con el argumento separado pregunta', 'git --work-tree «EQ»\\db checkout master', None, 'ask'),
    ('una cadena de restores pregunta', 'git -C «EQ»\\db checkout -- a.sql; git -C «EQ»\\db checkout -- b.sql', None, 'ask'),
    ('git log --grep checkout es de lectura', 'git -C «EQ»\\db log --grep checkout', None, 'allow'),
    ('echo checkout con el cwd en un repo protegido', 'git status && echo checkout', '«EQ»\\db', 'allow'),
    ('una rama llamada checkout-* crea una rama: pregunta', 'git -C «EQ»\\db branch checkout-fix-list', None, 'ask'),
    ('restore con un pathspec entre comillas y con espacio pregunta', 'git -C «EQ»\\db checkout -- "mi archivo.sql"', None, 'ask'),
    ('checkout -- archivo en un repo protegido pregunta', 'git -C «EQ»\\db checkout -- script.sql', None, 'ask'),
    ('checkout ref -- pathspec en un repo protegido pregunta', 'git -C «EQ»\\db checkout origin/master -- Sp/x.sql', None, 'ask'),
    ('worktree add en un repo protegido', 'git -C «EQ»\\db worktree add «EQ»/worktrees/db--x origin/x', None, 'allow'),
    ('checkout dentro de un worktree pregunta', 'git checkout otra-rama', '«EQ»\\worktrees\\db--x', 'ask'),
    ('checkout fuera de los repos protegidos', 'git checkout -b feature', 'C:\\proyecto', 'allow'),
    ('heredoc de commit que menciona un checkout en un repo protegido', "git commit -F - <<'EOF'\ndocs(ramas): explica el flujo de ramas\n\nNunca correr git checkout master en «EQ»\\db con WIP.\nEOF", None, 'allow'),
    ('git push a secas en un repo protegido', 'git push', '«EQ»\\db', 'ask'),
    ('git push solo con el remoto en un repo protegido', 'git push origin', '«EQ»\\db', 'ask'),
    ('git push -u origin <rama> (la forma correcta) pregunta', 'git push -u origin F_beto_12_lector', '«EQ»\\db', 'ask'),
    ('git push origin master en un repo protegido pregunta', 'git push origin master', '«EQ»\\db', 'ask'),
    ('git push origin HEAD:master pregunta', 'git push origin HEAD:master', '«EQ»\\db', 'ask'),
    ('git push origin :master (borra master) pregunta', 'git push origin :master', '«EQ»\\db', 'ask'),
    ('git push con -C a un repo protegido y rama explícita pregunta', 'git -C «EQ»\\web\\api push -u origin F_rama', None, 'ask'),
    ('git push refs/heads/<rama> pregunta', 'git push origin HEAD:refs/heads/F_rama', '«EQ»\\db', 'ask'),
    ('encadenado: explícito primero y a secas después pregunta', 'git push -u origin F_rama && git push', '«EQ»\\db', 'ask'),
    ('encadenado: el a secas primero no lo tapa el explícito después', 'git push && git push -u origin F_rama', '«EQ»\\db', 'ask'),
    ('git push a secas fuera de los repos protegidos', 'git push', 'C:\\proyecto', 'allow'),
    ('git push en otro repo', 'git push origin main', 'C:\\otro\\repo', 'allow'),
    ('git status en un repo protegido no es un push', 'git status --short', '«EQ»\\db', 'allow'),
    ('heredoc de commit que menciona un push a secas en un repo protegido', "git commit -F - <<'EOF'\ndocs(ramas): pushear siempre con destino explicito\n\nEn «EQ» nunca correr git push a secas: la rama hereda\norigin/master como upstream y el commit se va a master.\nEOF", None, 'allow'),
    ('cp al scratch y rm -rf del original', 'cp -r c:/proyecto/tickets/T-7-ejemplo «SCR»/bk && rm -rf c:/proyecto/tickets/T-7-ejemplo', None, 'block'),
    ('echo del scratch ; rm -rf en otro lado', 'echo «SCR» ; rm -rf C:/proyecto/algo', None, 'block'),
    ('un comentario que nombra el scratch junto a un rm -rf', 'rm -rf c:/proyecto/tickets # «SCR»', None, 'block'),
    ('una mención del scratch entre comillas junto a un rm -rf', 'rm -rf c:/proyecto/tickets && echo "«SCR»"', None, 'block'),
    ('<area>/../../x cae fuera del área', 'rm -rf «AREA»/../../algo', None, 'block'),
    ('<scratch>/.. nueve veces cae en el proyecto', 'rm -rf «SCR»/../../../../../../../../../proyecto', None, 'block'),
    ('un rm -rf con un destino en el scratch y otro en el proyecto', 'rm -rf «SCR»/tmp c:/proyecto/tickets', None, 'block'),
    ('un borrado escondido en $() antes de un rm del scratch', 'echo $(rm -rf c:/proyecto/tickets) && rm «SCR»/x.txt', None, 'block'),
    ('forma de Git Bash: copia y rm -rf de /c/proyecto', 'cp -r /c/proyecto/tickets/x «SCRB»/bk; rm -rf /c/proyecto/tickets/x', None, 'block'),
    ('un destino por variable falla cerrado', 'SP=«SCR»; rm -rf $SP/x', None, 'block'),
    ('Remove-Item del proyecto ; ls del scratch', 'Remove-Item -Recurse -Force c:/proyecto/docs; ls «SCRW»', None, 'block'),
    ('Copy-Item al scratch ; Remove-Item del original', 'Copy-Item -Recurse c:/proyecto/tickets/T-7-ejemplo «SCRW»\\bk; Remove-Item -Recurse -Force c:/proyecto/tickets/T-7-ejemplo', None, 'block'),
    ('comentario de PowerShell que nombra el scratch', 'Remove-Item -Recurse -Force c:\\proyecto\\tickets # «SCRW»', None, 'block'),
    ('Write-Output del scratch ; Remove-Item en otro lado', 'Write-Output "«SCRW»"; Remove-Item -Recurse -Force C:\\proyecto\\algo', None, 'block'),
    ('<area>\\..\\..\\x de PowerShell cae fuera', 'Remove-Item -Recurse -Force «AREAW»\\..\\..\\algo', None, 'block'),
    ('lista de -Path con un destino fuera', 'Remove-Item -Path «SCRW»\\a,C:\\proyecto\\tickets -Recurse -Force', None, 'block'),
    ('un pipe hacia Remove-Item falla cerrado', 'Get-ChildItem C:\\proyecto\\tickets | Remove-Item -Recurse -Force «SCRW»\\x', None, 'block'),
    ('rm -rf <scratch>/tmp', 'rm -rf «SCR»/tmp', None, 'allow'),
    ('ruta del scratch con espacio entre comillas dobles', 'rm -rf "«SCR»/tmp dir"', None, 'allow'),
    ('ruta del scratch entre comillas simples', "rm -rf '«SCR»/tmp'", None, 'allow'),
    ('forma /c/Users de Git Bash', 'rm -rf «SCRB»/tmp', None, 'allow'),
    ('ruta sin distinguir mayúsculas', 'rm -rf «AREA~»/x', None, 'allow'),
    ('dos destinos del scratch y 2>/dev/null', 'rm -rf «SCR»/a «SCRB»/b 2>/dev/null', None, 'allow'),
    ('cp DESDE el proyecto y rm -rf solo del scratch', 'cp -r c:/proyecto/tickets/T-7-ejemplo «SCR»/bk && rm -rf «SCR»/old', None, 'allow'),
    ('ruta del scratch con espacio entre comillas en PowerShell', 'Remove-Item -Recurse -Force "«SCRW»\\tmp dir"', None, 'allow'),
    ('-LiteralPath con el valor de -ErrorAction', "Remove-Item -LiteralPath '«SCRW»\\x' -Recurse -Force -ErrorAction SilentlyContinue", None, 'allow'),
    ('forma con barras invertidas, sin comillas', 'Remove-Item -Recurse -Force «SCRW»\\tmp', None, 'allow'),
    ('GIT PUSH --FORCE en mayúsculas', 'GIT PUSH --FORCE ORIGIN MASTER', None, 'block'),
    ('Git Push -F', 'Git Push -F origin x', None, 'block'),
    ('Git Reset --Hard', 'Git Reset --Hard HEAD~1', None, 'block'),
    ('GIT CLEAN -FD', 'GIT CLEAN -FD', None, 'block'),
    ('RM -RF fuera del scratch', 'RM -RF c:/proyecto/x', None, 'block'),
    ('remove-item -recurse -force en minúsculas', 'remove-item -recurse -force c:/proyecto/x', None, 'block'),
    ('REMOVE-ITEM -RECURSE -FORCE en mayúsculas', 'REMOVE-ITEM -RECURSE -FORCE C:\\proyecto\\X', None, 'block'),
    ('Ri -Force -Recurse', 'Ri -Force -Recurse c:/proyecto/x', None, 'block'),
    ('heredoc de BASH que mete un GIT PUSH --FORCE', "BASH <<'EOF'\nGIT PUSH --FORCE ORIGIN MASTER\nEOF", None, 'block'),
    ('PUSH de MASTER con -C en mayúsculas', 'GIT -C «EQF^»/DB PUSH ORIGIN MASTER', None, 'ask'),
    ('Git Push a secas con el cwd en mayúsculas', 'Git Push', '«EQ^»\\DB', 'ask'),
    ('Git Checkout en un repo protegido', 'Git Checkout F_x', '«EQ»\\db', 'ask'),
    ('GIT SWITCH con la ruta de -C en minúsculas', 'GIT -C «EQ_»\\web\\movil SWITCH MASTER', None, 'ask'),
    ('GIT PUSH --FORCE-WITH-LEASE', 'GIT PUSH --FORCE-WITH-LEASE ORIGIN X', None, 'block'),
    ('Git Push -U origin <rama> pregunta', 'Git Push -U origin F_beto_x', '«EQ»\\db', 'ask'),
    ('Git Checkout -- X.SQL pregunta', 'Git -C «EQ»\\db Checkout -- X.SQL', None, 'ask'),
    ('checkout con el cwd de un worktree en mayúsculas pregunta', 'git checkout otra', '«EQ^»\\WORKTREES\\DB--x', 'ask'),
    ('RM -RF del scratch en mayúsculas', 'RM -RF «AREA^»/X', None, 'allow'),
    ('REMOVE-ITEM del scratch en mayúsculas', 'REMOVE-ITEM -Recurse -FORCE «SCRW^»\\TMP', None, 'allow'),
    ('heredoc de GIT COMMIT que menciona PUSH --FORCE', "GIT COMMIT -F - <<'EOF'\ndocs: GIT PUSH --FORCE y RM -RF siguen bloqueados\nEOF", None, 'allow'),
    ('push origin +master es un push forzado', 'git push origin +master', None, 'block'),
    ('push +<rama> fuera de los repos protegidos también', 'git push origin +F_rama', 'C:\\otro\\repo', 'block'),
    ('push -u origin +<rama> en un repo protegido', 'git push -u origin +F_rama', '«EQ»\\db', 'block'),
    ('el bloque -uf es un push forzado', 'git push -uf origin F_rama', None, 'block'),
    ('el lease de OTRO push no cubre el +', 'git push --force-with-lease origin F_a && git push origin +F_b', None, 'block'),
    ('--force-with-lease con refspec + también bloquea', 'git push --force-with-lease origin +F_rama', None, 'block'),
    ('lease y +master en un repo protegido bloquea', 'git push --force-with-lease origin +master', '«EQ»\\db', 'block'),
    ('push refs/heads/master pregunta', 'git push origin refs/heads/master', '«EQ»\\db', 'ask'),
    ('push HEAD:refs/heads/master pregunta', 'git push origin HEAD:refs/heads/master', '«EQ»\\db', 'ask'),
    ('push master:refs/heads/master pregunta', 'git push origin master:refs/heads/master', '«EQ»\\db', 'ask'),
    ('push HEAD:heads/master (DWIM de git) pregunta', 'git push origin HEAD:heads/master', '«EQ»\\db', 'ask'),
    ('push HEAD:Master pregunta (control)', 'git push origin HEAD:Master', '«EQ»\\db', 'ask'),
    ('master como segundo refspec pregunta', 'git push -u origin F_x master', '«EQ»\\db', 'ask'),
    ('un refspec entre comillas es un destino desconocido', 'git push origin "HEAD:master"', '«EQ»\\db', 'ask'),
    ('un refspec en una sustitución es desconocido', 'git push -u origin $(git branch --show-current)', '«EQ»\\db', 'ask'),
    ('HEAD solo es la rama actual, puede ser master', 'git push -u origin HEAD', '«EQ»\\db', 'ask'),
    ('un refspec con comodín puede llegar a master', 'git push origin refs/heads/*:refs/heads/*', '«EQ»\\db', 'ask'),
    ('master después de una continuación de línea', 'git push -u origin \\\nmaster', '«EQ»\\db', 'ask'),
    ('push --mirror fuerza las refs y bloquea', 'git push --mirror origin', '«EQ»\\db', 'block'),
    ('-o con valor y después master pregunta', 'git push -o ci.skip origin master', '«EQ»\\db', 'ask'),
    ('-o con valor y solo el remoto pregunta', 'git push -o ci.skip origin', '«EQ»\\db', 'ask'),
    ('--push-option con valor y rama explícita pregunta', 'git push --push-option ci.skip -u origin F_rama', '«EQ»\\db', 'ask'),
    ('push origin 2>&1 es solo el remoto', 'git push origin 2>&1', '«EQ»\\db', 'ask'),
    ('push origin 2>/dev/null es solo el remoto', 'git push origin 2>/dev/null', '«EQ»\\db', 'ask'),
    ('la forma correcta con 2>&1 pregunta', 'git push -u origin F_beto_x 2>&1', '«EQ»\\db', 'ask'),
    ('push origin :<rama-ajena> la borra', 'git push origin :F_ana_x', '«EQ»\\db', 'ask'),
    ('push --delete <rama> pregunta', 'git push origin --delete F_otra', '«EQ»\\db', 'ask'),
    ('push -d <rama> pregunta', 'git push -d origin F_otra', '«EQ»\\db', 'ask'),
    ('push --delete fuera de los repos protegidos pasa', 'git push origin --delete vieja', 'C:\\otro\\repo', 'allow'),
    ('heredoc de commit que menciona +master: el commit pregunta', "git commit -F - <<'EOF'\nfix: git push origin +master es un force push\nEOF", '«EQ»\\db', 'ask'),
    ('rm -r sin -f', 'rm -r c:/proyecto/tickets', None, 'block'),
    ('rm -R', 'rm -R c:/proyecto/tickets', None, 'block'),
    ('rm --recursive', 'rm --recursive c:/proyecto/tickets', None, 'block'),
    ('/usr/bin/rm -rf (ruta al binario)', '/usr/bin/rm -rf c:/proyecto/tickets', None, 'block'),
    ('rm -rf dentro de $()', 'echo $(rm -rf c:/proyecto/tickets)', None, 'block'),
    ('rm -rf dentro de ( )', '(rm -rf c:/proyecto/tickets)', None, 'block'),
    ('xargs rm -r', 'ls c:/proyecto/tickets | xargs rm -r', None, 'block'),
    ('find -exec rm -r', 'find c:/proyecto/tickets -name x -exec rm -r {} +', None, 'block'),
    ('Remove-Item -Recurse sin -Force', 'Remove-Item -Recurse c:/proyecto/tickets', None, 'block'),
    ('Remove-Item -r -fo (abreviado)', 'Remove-Item c:/proyecto/tickets -r -fo', None, 'block'),
    ('rd -Recurse -Force', 'rd c:/proyecto/tickets -Recurse -Force', None, 'block'),
    ('rmdir -Recurse -Force', 'rmdir c:\\proyecto\\tickets -Recurse -Force', None, 'block'),
    ('erase -Recurse', 'erase c:\\proyecto\\tickets -Recurse', None, 'block'),
    ('cmd /c rd /s /q', 'cmd /c rd /s /q c:\\proyecto\\tickets', None, 'block'),
    ('del /s /q', 'del /s /q c:\\proyecto\\tickets\\*.md', None, 'block'),
    ('gci -Recurse | Remove-Item', 'Get-ChildItem c:/proyecto/tickets -Recurse -File | Remove-Item', None, 'block'),
    ('ForEach-Object { Remove-Item -Recurse }', 'Get-ChildItem c:/proyecto/tickets | ForEach-Object { Remove-Item $_ -Recurse }', None, 'block'),
    ('%{Remove-Item -r} (el alias pegado a su bloque)', 'Get-ChildItem c:/proyecto/tickets | %{Remove-Item $_ -r}', None, 'block'),
    ('if/then rm -r', 'if [ -d c:/proyecto/x ]; then rm -r c:/proyecto/x; fi', None, 'block'),
    ('git rm -r --cached no es un borrado', 'git rm -r --cached tickets/x', None, 'allow'),
    ('git -C <repo protegido> rm -r --cached pregunta (ni borrado ni lectura)', 'git -C «EQ»\\db rm -r --cached Sp/x', None, 'ask'),
    ('grep -r no es rm', 'grep -r rm .', None, 'allow'),
    ('grep -rn con la mención entre comillas', 'grep -rn "rm -rf" c:/proyecto/.claude', None, 'allow'),
    ('echo que menciona rm -r sin -f', 'echo rm -r x', None, 'allow'),
    ('rmdir sin -r (solo una carpeta vacía)', 'rmdir c:/proyecto/vacio', None, 'allow'),
    ('rmdir de PowerShell sin -Recurse', 'rmdir c:\\proyecto\\vacio', None, 'allow'),
    ('rm de un archivo', 'rm c:/proyecto/x.txt', None, 'allow'),
    ('rm -r dentro del scratch', 'rm -r «SCR»/tmp', None, 'allow'),
    ('Remove-Item -Recurse dentro del scratch', 'Remove-Item -Recurse «SCRW»\\tmp', None, 'allow'),
    ('heredoc de commit que menciona rm -r y +master', "git commit -F - <<'EOF'\ndocs: rm -r y push origin +master ahora bloquean\nEOF", None, 'allow'),
    ('commit con $(cat heredoc) que menciona rm -r', 'git commit -m "$(cat <<\'EOF\'\nfix: rm -r c:/proyecto y Remove-Item -Recurse\nEOF\n)"', None, 'allow'),
    ('git clean -d --force', 'git clean -d --force', None, 'block'),
    ('git clean --force', 'git clean --force', None, 'block'),
    ('git clean -n es una prueba en seco', 'git clean -nd', None, 'allow'),
    ('restore . en un repo protegido', 'git restore .', '«EQ»\\web\\movil', 'ask'),
    ('restore -- . con -C', 'git -C «EQ»\\web\\movil restore -- .', None, 'ask'),
    ('restore :/ (la raíz del repo)', 'git restore :/', '«EQ»\\db', 'ask'),
    ('restore --staged --worktree .', 'git restore --staged --worktree .', '«EQ»\\db', 'ask'),
    ('restore --source HEAD~1 .', 'git restore --source HEAD~1 .', '«EQ»\\db', 'ask'),
    ('restore de la ruta raíz del repo', 'git restore «EQF»/web/api', '«EQ»\\web\\api', 'ask'),
    ('restore con un glob', 'git restore *.java', '«EQ»\\web\\movil', 'ask'),
    ('restore . dentro de un worktree', 'git restore .', '«EQ»\\worktrees\\db--x', 'ask'),
    ('checkout -- . en un repo protegido', 'git checkout -- .', '«EQ»\\db', 'ask'),
    ('checkout HEAD -- . con -C', 'git -C «EQ»\\db checkout HEAD -- .', None, 'ask'),
    ('checkout origin/master -- *', 'git checkout origin/master -- *', '«EQ»\\db', 'ask'),
    ('stash drop en un repo protegido', 'git stash drop', '«EQ»\\web\\movil', 'ask'),
    ('stash clear con -C', 'git -C «EQ»\\db stash clear', None, 'ask'),
    ('restore --staged . pregunta', 'git restore --staged .', '«EQ»\\db', 'ask'),
    ('restore de un archivo pregunta', 'git restore Sp/x.sql', '«EQ»\\db', 'ask'),
    ('restore -- de un archivo con -C pregunta', 'git -C «EQ»\\db restore -- Sp/x.sql', None, 'ask'),
    ('stash y stash pop preguntan', 'git stash && git stash pop', '«EQ»\\db', 'ask'),
    ('restore . fuera de los repos protegidos', 'git restore .', 'C:\\proyecto', 'allow'),
    ('stash drop fuera de los repos protegidos', 'git stash drop', 'C:\\proyecto', 'allow'),
    ('(cd <repo protegido> && git push origin master)', '(cd «DB» && git push origin master)', None, 'ask'),
    ('(git -C <repo protegido> push -u origin master)', '(git -C «DB» push -u origin master)', None, 'ask'),
    ('echo $(git push origin master)', 'echo $(git push origin master)', '«EQ»\\db', 'ask'),
    ('push origin master>push.log', 'git push origin master>push.log', '«EQ»\\db', 'ask'),
    ('(cd <repo protegido> && git restore .)', '(cd «EQF»/web/movil && git restore .)', None, 'ask'),
    ('(git -C <repo protegido> checkout -- .)', '(git -C «DB» checkout -- .)', None, 'ask'),
    ('(cd && git push ... --force)', '(cd C:/proyecto && git push origin F_x --force)', None, 'block'),
    ('(cd && git reset --hard)', '(cd C:/proyecto && git reset --hard)', None, 'block'),
    ('git reset --hard&& git status', 'git reset --hard&& git status', None, 'block'),
    ('git clean -fd;ls', 'git clean -fd;ls', None, 'block'),
    ('(cd && git clean -fdx)', '(cd C:/proyecto && git clean -fdx)', None, 'block'),
    ('la forma correcta del push dentro de ( ) pregunta', '(cd «DB» && git push -u origin F_beto_x)', None, 'ask'),
    ('la forma correcta con >log pegado pregunta', 'git push -u origin F_beto_x>push.log', '«EQ»\\db', 'ask'),
    ('--force-with-lease --force', 'git push --force-with-lease --force origin F_ana_x', '«EQ»\\db', 'block'),
    ('--force-with-lease -f', 'git push --force-with-lease -f origin F_b', None, 'block'),
    ('--no-force-with-lease cancela el lease', 'git push --force-with-lease --no-force-with-lease origin +F_b', None, 'block'),
    ('el lease sobre F_a no cubre +F_b', 'git push --force-with-lease=F_a origin +F_b', 'C:\\otro\\repo', 'block'),
    ('lease sobre la misma ref también bloquea', 'git push --force-with-lease=F_rama origin +F_rama', None, 'block'),
    ('lease refs/heads/<ref>:<esperado> sobre la misma ref también bloquea', 'git push --force-with-lease=refs/heads/F_rama:abc123 origin +F_rama', None, 'block'),
    ('git reset --ha', 'git reset --ha HEAD~1', None, 'block'),
    ('git reset --h', 'git reset --h', None, 'block'),
    ('git clean -d --fo', 'git clean -d --fo', None, 'block'),
    ('git clean -d --f', 'git clean -d --f', None, 'block'),
    ('git reset --soft pasa', 'git reset --soft HEAD~1', None, 'allow'),
    ('clean en seco y log --follow pasan', 'git clean -nd; git log --follow x', None, 'allow'),
    ('if(){Remove-Item -Recurse} pegado', 'if (Test-Path c:\\proyecto\\tickets){Remove-Item c:\\proyecto\\tickets -Recurse}', None, 'block'),
    ('ForEach-Object{Remove-Item -Recurse} pegado', 'Get-ChildItem c:\\proyecto\\tickets | ForEach-Object{Remove-Item $_.FullName -Recurse}', None, 'block'),
    ('foreach(){Remove-Item -Recurse} pegado', 'foreach($d in Get-ChildItem c:\\proyecto\\tickets){Remove-Item $d.FullName -Recurse}', None, 'block'),
    ('cmd rd /q/s (switches agrupados)', 'cmd /c rd /q/s c:\\proyecto\\tickets', None, 'block'),
    ('cmd del /q/s (switches agrupados)', 'cmd /c del /q/s c:\\proyecto\\tickets\\*.md', None, 'block'),
    ('eval rm -r', 'eval rm -r c:/proyecto/tickets', None, 'block'),
    ('powershell -Command Remove-Item -Recurse sin comillas', 'powershell -NoProfile -Command Remove-Item c:/proyecto/tickets -Recurse', None, 'block'),
    ('winpty rm -r', 'winpty rm -r c:/proyecto/tickets', None, 'block'),
    ('operador punto . Remove-Item -Recurse', '. Remove-Item c:\\proyecto\\tickets -Recurse', None, 'block'),
    ('cmd rd /q sin /s pasa', 'cmd /c rd /q c:\\proyecto\\vacio', None, 'allow'),
    ('/s es una ruta para rm (la unidad S de Git Bash)', 'rm /s/tmp/x.txt', None, 'allow'),
    ('eval git rm -r --cached pasa', 'eval git rm -r --cached tickets/x', None, 'allow'),
    ('powershell -Command git rm -r --cached pasa', 'powershell -Command git rm -r --cached tickets/x', None, 'allow'),
    ('xargs git rm -r --cached pasa', 'git ls-files -i -c --exclude-standard | xargs git rm -r --cached', None, 'allow'),
    ("un argumento '.' no es el operador punto", 'git -C . rm -r --cached tickets/x', None, 'allow'),
    ('checkout . en un worktree', 'git checkout .', '«EQ»\\worktrees\\db--x', 'ask'),
    ('checkout HEAD . en un worktree', 'git checkout HEAD .', '«EQ»\\worktrees\\db--x', 'ask'),
    ('-C a un worktree checkout .', 'git -C «EQF»/worktrees/db--x checkout .', None, 'ask'),
    ('checkout -f en un worktree', 'git checkout -f', '«EQ»\\worktrees\\db--x', 'ask'),
    ('switch en un worktree pregunta', 'git switch otra', '«EQ»\\worktrees\\db--x', 'ask'),
    ('worktree remove --force en un repo protegido', 'git -C «DB» worktree remove --force «EQF»/worktrees/db--x', None, 'ask'),
    ('worktree remove -f en un repo protegido', 'git worktree remove -f ../worktrees/db--x', '«EQ»\\db', 'ask'),
    ('worktree remove sin --force pregunta', 'git -C «DB» worktree remove «EQF»/worktrees/db--x', None, 'ask'),
    ('worktree remove --force fuera de los repos protegidos pasa', 'git worktree remove --force ../x', 'C:\\otro\\repo', 'allow'),
    ('receta: fetch origin', 'git -C «DB» fetch origin', None, 'allow'),
    ('receta: status --short en el worktree', 'git -C «EQF»/worktrees/db--F_x status --short', None, 'allow'),
    ('receta: worktree list', 'git -C «DB» worktree list', None, 'allow'),
    ('receta: log --oneline origin/<rama>..<rama>', 'git -C «DB» log --oneline origin/F_beto_x..F_beto_x', None, 'allow'),
    ('receta: rev-parse <rama>@{upstream}', 'git -C «DB» rev-parse --abbrev-ref F_beto_x@{upstream}', None, 'allow'),
    ('receta: ls-tree -r --name-only origin/<rama>', 'git -C «DB» ls-tree -r --name-only origin/F_beto_x', None, 'allow'),
    ('receta: show origin/<rama>:<ruta> | diff', 'git -C «DB» show origin/F_x:Current/x.sql | diff -qw --strip-trailing-cr - c:/proyecto/tickets/T-7-ejemplo/SQL/x.sql', None, 'allow'),
    ('receta: diff de un archivo del ambiente', 'git -C «EQF»/web/api diff -- Worker.cs', None, 'allow'),
    ('receta: fetch && status encadenados', 'git -C «DB» fetch origin && git -C «DB» status --short', None, 'allow'),
    ('log --oneline -5 con -C', 'git -C «DB» log --oneline -5', None, 'allow'),
    ('diff --stat con el cwd en un repo protegido', 'git diff --stat', '«EQ»\\web\\api', 'allow'),
    ('show HEAD:<ruta>', 'git show HEAD:Sp/x.sql', '«EQ»\\db', 'allow'),
    ("grep -n x origin/master -- '*.sql'", "git grep -n x origin/master -- '*.sql'", '«EQ»\\db', 'allow'),
    ('branch -a --contains x', 'git branch -a --contains abc123', '«EQ»\\db', 'allow'),
    ('for-each-ref --format', "git for-each-ref --format='%(refname:short) %(upstream:short)' refs/heads", '«EQ»\\db', 'allow'),
    ('cat-file -p', 'git cat-file -p HEAD:Sp/x.sql', '«EQ»\\db', 'allow'),
    ('blame -L', 'git blame -L 10,20 Sp/x.sql', '«EQ»\\db', 'allow'),
    ('(cd <repo protegido> && git log)', '(cd «DB» && git log --oneline -3)', None, 'allow'),
    ('log | head, 2>&1', 'git log --oneline -20 2>&1 | head -5', '«EQ»\\db', 'allow'),
    ('opciones globales --no-pager y -P', 'git --no-pager log -1 && git -P diff --name-only', '«EQ»\\db', 'allow'),
    ('formas de listar ramas', "git branch -vv; git branch --show-current; git branch --list 'F_*'", '«EQ»\\db', 'allow'),
    ('tag -l, stash list/show, reflog y notes', "git tag -l 'v*'; git stash list; git stash show -p stash@{0}; git reflog -10; git notes list", '«EQ»\\db', 'allow'),
    ('remote -v / show, config --get/--list', 'git remote -v; git remote show origin; git config --get remote.origin.url; git config --list --show-origin', '«EQ»\\db', 'allow'),
    ('--version, help, rev-list y merge-base', 'git --version; git help log; git rev-list --count HEAD; git merge-base HEAD origin/master', '«EQ»\\db', 'allow'),
    ('asignación de PowerShell desde git', '$f = git -C «DB» ls-files; $f.Count', None, 'allow'),
    ('foreach de PowerShell sobre los repos', 'foreach ($r in \'db\',\'web\\movil\') { git -C "«EQ»\\$r" status --short }', None, 'allow'),
    ('git log --grep=git no es un git anidado', 'git log --grep=git -5', '«EQ»\\db', 'allow'),
    ('commit -m en el proyecto que menciona la ruta protegida', 'git add README.md && git commit -m "docs: «EQ» es del equipo"', 'C:\\proyecto', 'allow'),
    ('-C al proyecto: commit desde el cwd de un repo protegido', 'git -C C:/proyecto commit -m x', '«EQ»\\db', 'allow'),
    ('commit en el proyecto con un here-string que nombra la ruta protegida', "git commit -m @'\ndocs: no commitear en «EQ»\\db (it's theirs)\n'@", 'C:\\proyecto', 'allow'),
    ('mensaje de commit no ASCII en el proyecto', 'git commit -m "docs: sesión, año, ñandú"', 'C:\\proyecto', 'allow'),
    ('commit no ASCII en un repo protegido pregunta', 'git commit -m "fix: sesión"', '«EQ»\\web\\movil', 'ask'),
    ('ruta no ASCII en un borrado recursivo bloquea', 'rm -rf c:/proyecto/Año', None, 'block'),
    ('fuera de los repos protegidos no cambia nada', 'git commit -m x && git st && git stash drop', 'C:\\proyecto', 'allow'),
    ('commit', 'git commit -m "fix: x"', '«EQ»\\db', 'ask'),
    ('add', 'git add Sp/x.sql', '«EQ»\\db', 'ask'),
    ('push -u origin HEAD', 'git push -u origin HEAD', '«EQ»\\db', 'ask'),
    ('push --tags', 'git push origin --tags', '«EQ»\\db', 'ask'),
    ('merge', 'git merge origin/master', '«EQ»\\db', 'ask'),
    ('rebase', 'git rebase origin/master', '«EQ»\\db', 'ask'),
    ('cherry-pick', 'git cherry-pick abc123', '«EQ»\\db', 'ask'),
    ('revert', 'git revert abc123', '«EQ»\\db', 'ask'),
    ('pull', 'git pull', '«EQ»\\db', 'ask'),
    ('tag nuevo', 'git tag v1.0', '«EQ»\\db', 'ask'),
    ('tag -a', 'git tag -a v1 -m x', '«EQ»\\db', 'ask'),
    ('checkout <rama>', 'git checkout F_x', '«EQ»\\db', 'ask'),
    ('switch -c', 'git switch -c F_nueva', '«EQ»\\db', 'ask'),
    ('restore', 'git restore Sp/x.sql', '«EQ»\\db', 'ask'),
    ('reset (mixed)', 'git reset HEAD~1', '«EQ»\\db', 'ask'),
    ('reset --soft', 'git reset --soft HEAD~1', '«EQ»\\db', 'ask'),
    ('reset -- <ruta>', 'git reset -- Sp/x.sql', '«EQ»\\db', 'ask'),
    ('stash (a secas es push)', 'git stash', '«EQ»\\db', 'ask'),
    ('stash -u', 'git stash -u', '«EQ»\\db', 'ask'),
    ('stash drop', 'git stash drop', '«EQ»\\db', 'ask'),
    ('stash pop', 'git stash pop', '«EQ»\\db', 'ask'),
    ('stash apply', 'git stash apply', '«EQ»\\db', 'ask'),
    ('stash clear', 'git stash clear', '«EQ»\\db', 'ask'),
    ('branch -D', 'git branch -D F_x', '«EQ»\\db', 'ask'),
    ('branch nueva', 'git branch F_nueva', '«EQ»\\db', 'ask'),
    ('branch -m', 'git branch -m F_a F_b', '«EQ»\\db', 'ask'),
    ('branch -a <nombre> no es un patrón de lista', 'git branch -a F_x', '«EQ»\\db', 'ask'),
    ('branch --set-upstream-to', 'git branch --set-upstream-to=origin/F_x', '«EQ»\\db', 'ask'),
    ('branch -u', 'git branch -u origin/F_x', '«EQ»\\db', 'ask'),
    ('tag -d', 'git tag -d v1', '«EQ»\\db', 'ask'),
    ('worktree remove', 'git worktree remove ../worktrees/db--x', '«EQ»\\db', 'ask'),
    ('worktree prune', 'git worktree prune', '«EQ»\\db', 'ask'),
    ('worktree move', 'git worktree move a b', '«EQ»\\db', 'ask'),
    ('worktree add -B reinicia una rama', 'git worktree add -B F_x «EQF»/worktrees/db--F_x origin/master', '«EQ»\\db', 'ask'),
    ('config <clave> <valor>', 'git config user.name x', '«EQ»\\db', 'ask'),
    ('config --unset', 'git config --unset core.x', '«EQ»\\db', 'ask'),
    ('config --get junto a --add', 'git config --get a.b --add c.d e', '«EQ»\\db', 'ask'),
    ('remote add', 'git remote add x https://h/x', '«EQ»\\db', 'ask'),
    ('remote remove', 'git remote remove x', '«EQ»\\db', 'ask'),
    ('remote set-url', 'git remote set-url origin https://h/x', '«EQ»\\db', 'ask'),
    ('reflog expire', 'git reflog expire --expire=now --all', '«EQ»\\db', 'ask'),
    ('gc', 'git gc', '«EQ»\\db', 'ask'),
    ('prune', 'git prune', '«EQ»\\db', 'ask'),
    ('update-ref', 'git update-ref refs/heads/x HEAD', '«EQ»\\db', 'ask'),
    ('notes add', 'git notes add -m x', '«EQ»\\db', 'ask'),
    ('rm --cached', 'git -C «DB» rm --cached x', None, 'ask'),
    ('diff --output', 'git -C «DB» diff --output=C:/x.patch', None, 'ask'),
    ('diff --outp (abreviado)', 'git diff --outp=x.patch', '«EQ»\\db', 'ask'),
    ('grep -O', 'git grep -O x', '«EQ»\\db', 'ask'),
    ('grep -Ovim (pegado)', 'git grep -nOvim x', '«EQ»\\db', 'ask'),
    ('grep --open-files-in-pager', 'git grep --open-files-in-pager=vim x', '«EQ»\\db', 'ask'),
    ('diff --ext-diff', 'git diff --ext-diff', '«EQ»\\db', 'ask'),
    ('log --ext (abreviado)', 'git log -p --ext', '«EQ»\\db', 'ask'),
    ('ls-remote --upload-pack', 'git ls-remote --upload-pack=x origin', '«EQ»\\db', 'ask'),
    ('fetch --upload-pack', 'git fetch --upload-pack x origin', '«EQ»\\db', 'ask'),
    ('fetch -u', 'git fetch -u origin', '«EQ»\\db', 'ask'),
    ('fetch --update-head-ok', 'git fetch --update-head-ok origin', '«EQ»\\db', 'ask'),
    ('fetch <origen>:<destino> escribe una rama local', 'git fetch origin master:master', '«EQ»\\db', 'ask'),
    ('fetch --refmap=<origen>:<destino>', 'git fetch --refmap=+refs/heads/*:refs/heads/* origin master', '«EQ»\\db', 'ask'),
    ('fetch --set-upstream (la trampa del upstream en master)', 'git fetch --set-upstream origin master', '«EQ»\\db', 'ask'),
    ('fetch --stdin / -P', 'git fetch --stdin origin; git fetch -P', '«EQ»\\db', 'ask'),
    ('fetch --prune sigue siendo de lectura', 'git fetch --prune origin', '«EQ»\\db', 'allow'),
    ('git -c alias', "git -c alias.x='!echo hola' x", '«EQ»\\db', 'ask'),
    ('git -c antes de una lectura', 'git -c core.pager=less log', '«EQ»\\db', 'ask'),
    ('--config-env', 'git --config-env=core.pager=PG log', '«EQ»\\db', 'ask'),
    ('--exec-path', 'git --exec-path=C:/x log', '«EQ»\\db', 'ask'),
    ('opción global desconocida', 'git --namespace=x log', '«EQ»\\db', 'ask'),
    ('variables GIT_CONFIG_* (equivalen a -c)', 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=x git log', '«EQ»\\db', 'ask'),
    ('$env:GIT_EXTERNAL_DIFF', "$env:GIT_EXTERNAL_DIFF = 'x'; git diff", '«EQ»\\db', 'ask'),
    ('alias desconocido', 'git st', '«EQ»\\db', 'ask'),
    ('git por variable', '$g push origin F_x', '«EQ»\\db', 'ask'),
    ('git por variable asignada en el mismo comando', 'g=git; $g push -u origin F_x', '«EQ»\\db', 'ask'),
    ('& $g push (PowerShell)', '& $g push origin F_x', '«EQ»\\db', 'ask'),
    ('env $g push (variable después de un envoltorio)', 'env $g push origin F_x', '«EQ»\\db', 'ask'),
    ('"$(command -v git)" push', '"$(command -v git)" push origin F_x', '«EQ»\\db', 'ask'),
    ('Set-Alias a git', 'Set-Alias g git; g push origin F_x', '«EQ»\\db', 'ask'),
    ('heredoc pasado por un pipe a bash', "cat <<'EOF' | bash\ngit -C «DB» push -u origin F_x\nEOF", 'C:\\proyecto', 'ask'),
    ('push HACIA el repo protegido como remoto con ruta entre comillas', 'git push "«DB»" master:F_x', 'C:\\proyecto', 'ask'),
    ('git.exe push', 'git.exe push -u origin F_x', '«EQ»\\db', 'ask'),
    ('& git push (PowerShell)', '& git push -u origin F_x', '«EQ»\\db', 'ask'),
    ('& <ruta>\\git.exe push', '& "C:\\Program Files\\Git\\cmd\\git.exe" push -u origin F_x', '«EQ»\\db', 'ask'),
    ('/usr/bin/git push', '/usr/bin/git push -u origin F_x', '«EQ»\\db', 'ask'),
    ('xargs git checkout', 'git ls-files | xargs git checkout --', '«EQ»\\db', 'ask'),
    ('find -exec git checkout', "find . -name '*.sql' -exec git checkout -- {} \\;", '«EQ»\\db', 'ask'),
    ('bash -c con un git de escritura entre comillas', 'bash -c "git -C «DB» push -u origin F_x"', 'C:\\proyecto', 'ask'),
    ('powershell -Command con un git de escritura entre comillas', "powershell -NoProfile -Command 'git commit -m x'", '«EQ»\\db', 'ask'),
    ('git dentro de un $( ) entre comillas', 'echo "$(git -C «DB» commit -m x)"', 'C:\\proyecto', 'ask'),
    ('x=$(git push)', 'out=$(git push -u origin F_x)', '«EQ»\\db', 'ask'),
    ('sustitución anidada después de una lectura', 'git log $(git push -u origin F_x)', '«EQ»\\db', 'ask'),
    ('lectura y escritura encadenadas', 'git status; git commit -m x', '«EQ»\\db', 'ask'),
    ('escritura escondida detrás de comillas escapadas', 'echo \\"; git push -u origin F_x; echo \\"', '«EQ»\\db', 'ask'),
    ('commit con here-string en un repo protegido pregunta (como commit)', "git commit -m @'\nfix: x\n'@", '«EQ»\\db', 'ask'),
    ('un apóstrofo en un here-string no esconde el push que sigue', "git -C C:/proyecto commit -m @'\ndon't\n'@; git -C «DB» push -u origin F_x", 'C:\\proyecto', 'ask'),
    ('Invoke-Expression de un here-string', "Invoke-Expression @'\ngit -C «EQ»\\db push -u origin F_x\n'@", 'C:\\proyecto', 'ask'),
    ('cd al repo protegido por una variable', 'R=«DB»; cd $R && git push -u origin F_x', 'C:\\proyecto', 'ask'),
    ('(cd <repo protegido> && git push origin master) otra vez', '(cd «DB» && git push origin master)', None, 'ask'),
    ('checkout . en un worktree otra vez', 'git checkout .', '«EQ»\\worktrees\\db--x', 'ask'),
    ('worktree remove --force con -C', 'git -C «DB» worktree remove --force «EQF»/worktrees/db--x', None, 'ask'),
    ('reset --ha en un repo protegido igual bloquea', 'git reset --ha', '«EQ»\\db', 'block'),
    ('push --force en un repo protegido igual bloquea', 'git -C «DB» push --force origin F_x', None, 'block'),
    ('clean -fd en un repo protegido igual bloquea', 'git clean -fd', '«EQ»\\db', 'block'),
    ('rm -rf de una ruta protegida igual bloquea', 'rm -rf «DB»/Sp', 'C:\\proyecto', 'block'),
    ('rm -rf tras un salto de línea y un tabulador', 'if [ -d x ]; then\n\trm -rf c:/proyecto/x\nfi', None, 'block'),
    ('rm con un tabulador antes de -rf', 'rm\t-rf c:/proyecto/x', None, 'block'),
    ('rm -fr', 'rm -fr c:/proyecto/x', None, 'block'),
    ('rm -vfr', 'rm -vfr c:/proyecto/x', None, 'block'),
    ('ri -Recurse al empezar una línea', 'cd c:/proyecto\nri -Recurse c:/proyecto/x', None, 'block'),
    ('rd -Recurse después de un CRLF', 'cd c:/proyecto\r\nrd -Recurse c:/proyecto/x', None, 'block'),
    ('DEL -RECURSE en mayúsculas', 'DEL c:/proyecto/x -RECURSE', None, 'block'),
    ('gci -r | ri', 'gci c:/proyecto/x -r | ri -Force', None, 'block'),
    ('ls -Recurse | rm', 'ls c:/proyecto/x -Recurse | rm -Force', None, 'block'),
    ('ls -r | del', 'ls c:/proyecto/x -r | del', None, 'block'),
    ('ls -r | erase', 'ls c:/proyecto/x -r | erase', None, 'block'),
    ('gci -r | ri y otro comando después', 'gci c:/proyecto/x -r | ri; echo listo', None, 'block'),
    ('gci -Recurse | del entre paréntesis', '(gci c:/proyecto/x -Recurse | del)', None, 'block'),
    ('gci -r |ri con el alias pegado', 'gci c:/proyecto/x -r |ri -Force', None, 'block'),
    ('del /f/s/q con las opciones pegadas', 'cmd /c del /f/s/q c:\\proyecto\\x', None, 'block'),
    ('rd /q/s con las opciones pegadas', 'cmd /c rd /q/s c:\\proyecto\\x', None, 'block'),
    ('rm con -rf entre comillas simples', "rm '-rf' c:/proyecto/x", None, 'block'),
    ('rm -dfvr', 'rm -dfvr c:/proyecto/x', None, 'block'),
    ('RMDIR /S /Q en mayúsculas', 'cmd /c RMDIR /S /Q c:\\proyecto\\x', None, 'block'),
    ('erase /s', 'cmd /c erase /s c:\\proyecto\\x', None, 'block'),
    ('git clean con un tabulador antes de -fd', 'git clean\t-fd', None, 'block'),
    ('git reset con --hard en una variable', 'O=--hard; git reset $O', None, 'block'),
    ('rm con -rf en una variable', 'f=-rf; rm $f c:/proyecto/x', None, 'block'),
    ('rm con comillas en medio de la palabra', "r''m -rf c:/proyecto/x", None, 'block'),
]


def evento(comando, cwd=None, herramienta="Bash", **extra):
    e = {"hook_event_name": "PreToolUse", "tool_name": herramienta, "tool_input": {"command": comando}}
    if cwd is not None:
        e["cwd"] = cwd
    e.update(extra)
    return e


CONFIG_MINIMA = {"schema_version": 1, "repos": {}, "layers": {"doc": {"extensions": [".x"]}}}


def instancia(base, config=CONFIG_MINIMA):
    inst = base / "inst"
    inst.mkdir()
    texto = config if isinstance(config, str) else json.dumps(config)
    (inst / "workspace.config.json").write_text(texto, encoding="utf-8")
    return casa_de_pruebas.aceptar(inst, {"HOME": str(base), "USERPROFILE": str(base)})


def entorno_de(inst, **extra):
    casa = str(Path(inst).parent)
    return {**ENTORNO, "HOME": casa, "USERPROFILE": casa, "CLAUDE_PROJECT_DIR": str(inst), **extra}


def decision(comando, entorno=ENTORNO, cwd=None):
    return G.analizar(comando, cwd, entorno)[0]


class Mundo:
    def __init__(self, base, bandera, fuera):
        self.base = base
        self.equipo = base / "equipo"
        self.git_env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(base / "gitconfig"),
                            GIT_CONFIG_SYSTEM=str(base / "gitconfig-sistema"))
        propias = ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")
        for clave in [k for k in self.git_env if k.upper().startswith("GIT_") and k.upper() not in propias]:
            del self.git_env[clave]
        (base / "gitconfig").write_text("[user]\n\tname = prueba\n\temail = prueba@example.com\n", encoding="utf-8")
        self.repos = {"db": self.equipo / "db", "api": self.equipo / "web" / "api", "movil": self.equipo / "web" / "movil"}
        for ruta in self.repos.values():
            ruta.mkdir(parents=True)
            self.git(ruta, "init", "-q")
        self.git(self.repos["db"], "commit", "-q", "--allow-empty", "-m", "base")
        self.worktree = self.equipo / "worktrees" / "db--x"
        self.git(self.repos["db"], "worktree", "add", "-q", "-b", "x", str(self.worktree))
        self.fuera = None
        if fuera:
            self.fuera = base / "afuera" / "wt"
            self.git(self.repos["db"], "worktree", "add", "-q", "-b", "y", str(self.fuera))
        valor = {} if bandera is None else {"agent_readonly": bandera}
        config = {"schema_version": 1, "repos": {clave: dict(valor) for clave in self.repos},
                  "layers": {"doc": {"extensions": [".x"]}}}
        self.inst = instancia(base, config)
        local = {"repos": {clave: {"path": str(ruta)} for clave, ruta in self.repos.items()}}
        (self.inst / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")

    def git(self, carpeta, *args):
        subprocess.run(["git", "-C", str(carpeta), *args], check=True, capture_output=True, env=self.git_env, timeout=60)

    def protegidos(self):
        return G.Protegidos.de_instancia(self.inst)


@contextlib.contextmanager
def mundo(bandera=True, fuera=False):
    with carpeta() as base:
        yield Mundo(base, bandera, fuera)


ESPERADO = {"allow": None, "ask": "ask", "block": "block"}
SIN_PLEGAR = {
    "ruta sin distinguir mayúsculas": "block",
    "PUSH de MASTER con -C en mayúsculas": "allow",
    "Git Push a secas con el cwd en mayúsculas": "allow",
    "GIT SWITCH con la ruta de -C en minúsculas": "allow",
    "checkout con el cwd de un worktree en mayúsculas pregunta": "allow",
    "RM -RF del scratch en mayúsculas": "block",
    "REMOVE-ITEM del scratch en mayúsculas": "block",
}


def esperado_en_esta_plataforma(nombre, esperado):
    return esperado if PLIEGA else SIN_PLEGAR.get(nombre, esperado)


def test_casos_del_origen_con_la_decision_exacta():
    with mundo() as m:
        tabla = valores(m.equipo)
        if not PLIEGA:
            pares = (("AREA^", "AREA"), ("AREA~", "AREA"), ("SCRW^", "SCRW"), ("EQ^", "EQ"), ("EQ_", "EQ"), ("EQF^", "EQF"))
            assert all(tabla[a] != tabla[b] for a, b in pares), "control: cada variante cambia alguna mayúscula"
        prot = m.protegidos()
        assert prot.activa and prot.rota is None, prot.rota
        fallos = []
        for nombre, comando, cwd, esperado in CASOS:
            esperado = esperado_en_esta_plataforma(nombre, esperado)
            resultado, motivo = G.analizar(_r(comando, tabla), _cwd(cwd, tabla), ENTORNO, prot)
            if resultado != ESPERADO[esperado]:
                fallos.append("  %s: esperado %s, salio %s (%s)" % (nombre, esperado, resultado, motivo))
    conteo = {d: sum(1 for c in CASOS if c[3] == d) for d in ESPERADO}
    assert len(CASOS) == 394 and conteo == {"allow": 87, "ask": 188, "block": 119}, conteo
    assert set(SIN_PLEGAR) <= {c[0] for c in CASOS}, set(SIN_PLEGAR) - {c[0] for c in CASOS}
    assert not fallos, "%d fallos\n" % len(fallos) + "\n".join(fallos)


def test_codex_aplicando_un_parche_por_la_shell_se_bloquea_y_nombrarlo_en_texto_pasa():
    bloquean = (
        'codex --codex-run-as-apply-patch "*** Begin Patch"',
        "& 'C:\\Users\\u\\AppData\\Local\\codex\\codex.exe' --codex-run-as-apply-patch @'\n*** Begin Patch\n"
        "*** Update File: vistas/v_clientes.sql\n*** End Patch\n'@",
        "powershell -Command \"codex.exe --codex-run-as-apply-patch 'x'\"",
        "bash -c 'codex --codex-run-as-apply-patch x'",
        "codex --codex-run-as-apply-patch>log x",
        "codex --codex-run-as-apply-patch<parche.txt",
    )
    for comando in bloquean:
        for herramienta in (None, "PowerShell"):
            resultado, motivo = G.analizar(comando, None, ENTORNO, None, herramienta)
            mensaje = G._mensaje(motivo, comando)
            assert (resultado, motivo) == ("block", "parche-de-codex") and mensaje == (
                "odd-ws frenó el comando y no se escribió nada: `codex --codex-run-as-apply-patch` escribe archivos desde la terminal, y ahí no se revisan tus reglas. "
                "Tú no tienes que hacer nada.\nAgente: usa la herramienta de edición." + cita(comando)), (comando, herramienta, resultado, mensaje)
    pasan = (
        'git commit -m "guard: bloquea --codex-run-as-apply-patch"',
        "rg -n '--codex-run-as-apply-patch' plugin",
        "codex --version",
    )
    for comando in pasan:
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)


def test_sin_la_bandera_lo_que_preguntaba_pasa_y_la_capa_1_sigue():
    for bandera in (None, False):
        with mundo(bandera) as m:
            tabla = valores(m.equipo)
            prot = m.protegidos()
            assert not prot.activa and prot.rota is None, (bandera, prot.rota)
            for nombre, comando, cwd, esperado in CASOS:
                esperado = esperado_en_esta_plataforma(nombre, esperado)
                resultado = G.analizar(_r(comando, tabla), _cwd(cwd, tabla), ENTORNO, prot)[0]
                assert resultado == ("block" if esperado == "block" else None), (bandera, nombre, resultado)


BORDES_CAPA_1 = [
    ("GIT PUSH --FORCE-WITH-LEASE --FORCE ORIGIN X", "block"),
    ("git push --FORCE-WITH-LEASE origin +x", "block"),
    ("git push origin \\\n+main", "block"),
    ('git push "origin" +main', "block"),
    ("git push +origin main", None),
    ("git push -oci.flag origin main", None),
    ("git push origin -o +ci main", None),
    ("git push origin --push-option +ci main", None),
    ("git push --force-with-lease=x origin +y:x", "block"),
    ("git push --force-with-lease=x origin +x:y", "block"),
    ("git push --force-with-lease=main origin +main>log", "block"),
    ("echo 'git push --force origin main'", None),
    ("git push --force-with-lease origin x; echo --force", "block"),
    ("git log --h", None),
    ("git commit -F - <<'EOF'\npush --force\neof", None),
    ("python <<'EOF'\ngit push --force origin main\nEOF", None),
    ("rm -rf «SCR»/$X", "block"),
    ("rm -rf «SCR»/x/...", "block"),
    ("rm -rf «SCR»/.*", "block"),
    ("rm -rf «SCR»/x\\\"", None),
    ('rm -rf «SCR»/x "', "block"),
    ("sudo rm -rf «SCR»/x", "block"),
    ("sudo «SCR»/rm -rf «SCR»/x", "block"),
    ("rm /s/q", None),
    ("%rm -r c:/x", "block"),
    ("rm -rf 2>/dev/null", "block"),
    ("rm -rf «SCR»/x 2> /dev/null", None),
    ("test -d x || rm -rf «SCR»/x", None),
    ("Remove-Item -Path «SCRW»\\a -Recurse -Force", None),
    ("Remove-Item -Path:«SCRW»\\a -Recurse -Force", None),
    ("X=1 rm -r c:/x", "block"),
    ("{ rm -r c:/x; }", "block"),
    ("Remove-Item c:/x -Recu", "block"),
    ("rm --rec c:/x", "block"),
    ("Remove-Item c:/x -Recurse:$true", "block"),
]


def test_bordes_de_la_capa_1():
    tabla = valores(EQUIPO_SINTETICO)
    fallos = []
    for comando, esperado in BORDES_CAPA_1:
        resultado, motivo = G.analizar(_r(comando, tabla), None, ENTORNO)
        if resultado != esperado:
            fallos.append("  %r: esperado %s, salio %s (%s)" % (comando, esperado, resultado, motivo))
    assert not fallos, "\n" + "\n".join(fallos)


def test_un_borrado_con_la_ruta_pegada_a_su_parametro_se_frena_igual_que_con_la_ruta_suelta():
    rutas = ("$dir", '"$dir"', "$env:X", "${dir}", "$HOME", "C:\\fuera\\x,$dir")
    with unidad(con_recibo=False) as u:
        for orden, parametro, ruta, opciones in itertools.product(("Remove-Item", "ri", "rd"), ("-Path", "-LiteralPath", "-lp"), rutas,
                                                                  ("-Recurse -Force", "-Rec -Fo", "-r")):
            for union in (" ", ":"):
                comando = "%s %s%s%s %s" % (orden, parametro, union, ruta, opciones)
                codigo, _, error = correr(evento(comando, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno)
                assert codigo == 2 and FRENO in error.decode("utf-8"), (comando, codigo, error)
        for comando in ("rm -path:$dir -r", 'pwsh -c "Remove-Item -Path:$dir -r"', _r('S=«SCR»; rm -r -path:"$S/x"')):
            assert correr(evento(comando, cwd=str(u.app)), entorno=u.entorno)[0] == 2, comando
        for comando in ("Remove-Item -Path:$dir", "Remove-Item -Path:$dir -Force", "Get-ChildItem -Path:$dir -Recurse"):
            assert correr(evento(comando, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno) == (0, "", b""), comando
        assert fallas_del_guard(u) == []
    deciden(None, "Remove-Item -Path:«SCRW»\\a -r -fo", herramienta="PowerShell")


def test_cada_regla_da_su_propio_motivo():
    casos = [("git push -f origin main", "push-forzado", "subió nada: un push forzado reemplaza"),
             ("git push -uf origin main", "push-forzado", "subió nada: un push forzado reemplaza"),
             ("git push origin +main", "push-forzado", "subió nada: un push forzado reemplaza"),
             ("git reset --hard", "reset-hard", "borró nada: `git reset --hard` descarta"),
             ("git clean -fd", "clean-f", "borró nada: `git clean -f` borra"),
             ("codex --codex-run-as-apply-patch x", "parche-de-codex", "escribió nada: `codex --codex-run-as-apply-patch` escribe"),
             ("rm -rf C:/fuera/x", "rm-rf", "borró nada: el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `C:/fuera/x`"),
             ("Remove-Item -Recurse -Force C:/fuera/x", "remove-item-recurse-force", "borró nada: el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `C:/fuera/x`"),
             ("git rm -rf src", "rm-rf", "borró nada: `git rm -rf` borra los archivos también del disco."),
             ("rm -r C:/fuera/x", "borrado-recursivo", "borró nada: el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `C:/fuera/x`")]
    for comando, clave, inicio in casos:
        resultado, motivo = G.analizar(_r(comando), None, ENTORNO)
        assert (resultado, motivo) == ("block", clave), (comando, motivo)
        assert G._mensaje(motivo, comando).startswith(FRENO + _r(inicio)), (comando, G._mensaje(motivo, comando))


FRENO = "odd-ws frenó el comando y no se "
PUSH_FORZADO = "push-forzado"


DE_VARIAS = ("odd-ws frenó el comando y no se subió nada: un push forzado reemplaza o borra lo que hay en el remoto.\n"
             "Si eso quieres, mira antes qué hay ahí y córrelo tú en tu terminal.\nAgente: esto lo corre la persona, no tú, tampoco con `--force-with-lease`.")


def del_push(remoto="origin", rama="main", donde=""):
    return ("odd-ws frenó el comando y no se subió nada: un push forzado reemplaza lo que hay en el remoto.\n"
            "Si de verdad quieres forzarlo, hazlo tú: mira `git %(donde)slog %(remoto)s/%(rama)s`, copia el último commit que esperas ver ahí y corre\n"
            "  git %(donde)spush --force-with-lease=%(rama)s:<ese commit> %(remoto)s %(rama)s\n"
            "Agente: esto lo corre la persona, no tú, tampoco con `--force-with-lease`." % {"remoto": remoto, "rama": rama, "donde": donde})


PUSHES_FORZADOS = (
    "git push --force origin main", "git push -f origin main", "git push -uf origin F_rama", "git push origin main --force",
    "git push --force-with-lease origin main", "git push --force-with-lease=main origin main",
    "git push --force-with-lease=main:abc123 origin main", "git push --force-with-lease=refs/heads/main:abc123 origin +main",
    "git push --force-if-includes origin main", "git push --force-with-lease --force-if-includes origin main",
    "git push origin +main", "git push origin +F_a:F_b", "git push --mirror origin", "GIT PUSH --FORCE-WITH-LEASE ORIGIN X",
    "git push --force-with origin main", "git push --mirr origin", "git push --force-with-lease --no-force-with-lease origin main",
    "git $(true) push --force-with-lease origin main", "bash -c 'git push --force-with-lease origin main'",
    '& "C:\\Program Files\\Git\\cmd\\git.exe" push --force-with-lease origin main',
    "git push --force-w origin main", "git push --recurse-submodules check origin +main", "cmd /c git push --mirror origin",
    "(git push --mirror)",
)


def test_todo_push_forzado_bloquea_siempre_con_la_forma_segura_para_el_usuario():
    for comando in PUSHES_FORZADOS:
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)
    for herramienta in (None, "PowerShell"):
        assert G.analizar("git push --no-force-with-lease origin main", None, ENTORNO, None, herramienta) == (None, None), herramienta
    assert G.analizar("Invoke-Expression 'git push --force-with-lease origin main'", None, ENTORNO, None, "PowerShell") == \
        ("block", PUSH_FORZADO)
    with carpeta() as base:
        inst = instancia(base)
        codigo, salida, error = correr(evento("git push --force-with-lease=main:abc123 origin main"), entorno=entorno_de(inst))
        assert (codigo, salida) == (2, ""), (codigo, salida)
        assert error.decode("utf-8") == del_push() + cita("git push --force-with-lease=main:abc123 origin main") + "\n", error


def test_el_push_forzado_dice_el_comando_seguro_con_su_remoto_y_su_rama_y_no_completa_lo_que_el_comando_no_trae():
    casos = (("git push --force origin main", ("origin", "main")), ("git push -f origin feat/x", ("origin", "feat/x")),
             ("cd .. && git -C repo push -uf copia dos", ("copia", "dos", '-C "repo" ')), ("git -C 'mi repo' push -f", ("<remoto>", "<rama>", '-C "mi repo" ')), ("bash -c 'git push -f origin main'", ("origin", "main")),
             ("git $(true) push -f origin main", ("origin", "main")),
             ("git push --force", ("<remoto>", "<rama>")), ("git push -f origin", ("origin", "<rama>")), ("git push -f origin HEAD", ("origin", "<rama>")),
             ("git push -f origin HEAD:main", ("origin", "<rama>")), ("git push origin +main", ("origin", "<rama>")), ("git push -f origin refs/heads/main", ("origin", "<rama>")),
             ("git push -f origin a b", ("origin", "<rama>")), ("git push -f origin $RAMA", ("origin", "<rama>")), 
             ("git push -f https://example.com/x.git main", ("<remoto>", "main")), ("git push -f ../copia.git main", ("<remoto>", "main")))
    for comando, donde in casos:
        resultado, motivo = G.analizar(comando, None, ENTORNO)
        assert (resultado, motivo) == ("block", PUSH_FORZADO) and G._mensaje(motivo, comando) == del_push(*donde) + cita(comando), (comando, G._mensaje(motivo, comando))
    assert G._mensaje(PUSH_FORZADO, "x") == del_push("<remoto>", "<rama>") + cita("x"), "el plazo vencido trae solo la clave"
    for comando in ("git push --delete -f origin vieja", "git push -fd origin vieja", "git push --mirror origin", "git push --all -f origin", "git push --tags -f origin",
                    "git push -f origin :vieja", "git -C $REPO push -f origin main", "git --git-dir x/.git push -f origin main", "git -C a -C b push -f origin main"):
        resultado, motivo = G.analizar(comando, None, ENTORNO)
        assert (resultado, motivo) == ("block", PUSH_FORZADO) and G._mensaje(motivo, comando) == DE_VARIAS + cita(comando), ("sin un comando que haría otra cosa", comando)


def test_un_valor_o_una_palabra_que_el_shell_calcula_no_esconden_lo_que_sigue():
    calculadas = ("$(git rev-parse --show-toplevel)", "`pwd`", "$REPO", "${REPO:-.}", "'a b'")
    formas = ("git -C %s push -" + "f origin main", "git --git-dir %s push origin +main", "git -c x=%s push --mirror", "git push -o %s -" + "f",
              "git %s push -" + "f", "env %s git push -" + "f", "%s git push -" + "f", "timeout %s git push -" + "f")
    for forma in formas:
        for calculada in calculadas:
            assert G.analizar(forma % calculada, None, ENTORNO, None, None) == ("block", PUSH_FORZADO), forma % calculada
    for forma in ("git -C (Get-Location) push -" + "f", "git -C (gi x).FullName push -" + "f", "git @opciones push -" + "f", "git $x.y push -" + "f"):
        assert G.analizar(forma, None, ENTORNO, None, "PowerShell") == ("block", PUSH_FORZADO), forma
    assert G.analizar("git -C $(pwd) reset --hard", None, ENTORNO)[0] == "block" and G.analizar("rm $(cat x) -rf", None, ENTORNO)[0] == "block"


def test_lo_que_no_es_un_push_forzado_sigue_igual():
    for comando in ("git push origin main", "git push -u origin F_rama", 'git commit -m "no uses git push --force-with-lease"',
                    "git push --follow-tags origin main", "git push origin -o +ci main", "git push origin HEAD:+main",
                    "git push -of origin main", "git push origin main && wget --mirror http://x", "git push origin main && rm -f x",
                    "git add -f x && git commit -m x && git push", "docker rm -f x; git push -u origin x"):
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)


def test_lo_que_no_tiene_vuelta_atras_frena_tambien_si_llega_por_una_variable_un_script_o_un_submodulo():
    fuerza, empuja = "--for" + "ce", "pu" + "sh"
    en_ps = (("$a = @('%s','%s'); git @a" % (empuja, fuerza), PUSH_FORZADO), ("$f = '%s'; git %s origin main $f" % (fuerza, empuja), PUSH_FORZADO),
             ("$f='%s'; git %s $f" % (fuerza, empuja), PUSH_FORZADO), ("$a = '%s', '-f'; git @a" % empuja, PUSH_FORZADO),
             ("Set-Content x.ps1 'git reset --hard'; ./x.ps1", "reset-hard"), ("'git reset --hard' | Out-File x.ps1; & ./x.ps1", "reset-hard"),
             ("$p = @{Path='src'; Recurse=$true; Force=$true}; Remove-Item @p", "borrado-recursivo"),
             ("$p = @{ 'Path' = 'src'; 'Recurse' = $true }; Remove-Item @p", "borrado-recursivo"),
             ("$p = @{\n  Path = 'src'\n  Recurse = $true\n}\nRemove-Item @p", "borrado-recursivo"),
             ("$a = @(\n  '%s',\n  '%s'\n)\ngit @a" % (empuja, fuerza), PUSH_FORZADO), ("$a = @(\n  '%s'\n  '%s'\n)\ngit @a" % (empuja, fuerza), PUSH_FORZADO),
             ("$a = @(\n'reset'\n'--hard'\n)\ngit @a", "reset-hard"), ("$a = @('reset'; '--hard'); git @a", "reset-hard"),
             ("$p = @{ Path = 'src'; Rec = $true }; Remove-Item @p", "borrado-recursivo"), ("$a = @('%s', 'main'); git %s origin @a" % (fuerza, empuja), PUSH_FORZADO))
    muchas = "".join("v%d=x\n" % n for n in range(400))
    assert G.analizar(muchas + "o=%s; git %s origin $o" % (fuerza, empuja), None, ENTORNO) == ("block", PUSH_FORZADO), "con muchas variables, igual"
    for comando, motivo in en_ps:
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell") == ("block", motivo), comando
    for comando in ("git submodule foreach 'git reset --hard'", "git submodule foreach --recursive 'git reset --hard'", "git submodule foreach git reset --hard",
                    'git submodule --quiet foreach "git reset --hard && true"', "git rebase --exec 'git reset --hard' main", "git rebase -x 'git reset --hard' HEAD~2",
                    "git rebase --exec='git reset --hard' main", "git rebase -x'git reset --hard' main", "git rebase --exe 'git reset --hard' main",
                    "git rebase -ix 'git reset --hard' main"):
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", "reset-hard"), (comando, herramienta)
    for comando in ("$a = @(\n  '%s',\n  'origin'\n)\ngit @a" % empuja, "$a = @('%s','origin','main'); git @a" % empuja, "$f = '--tags'; git %s origin $f" % empuja, "Set-Content notas.md 'no corras git reset --hard'",
                    "$p = @{Path='x.txt'}; Remove-Item @p", "Set-Content x.ps1 'git status'; ./x.ps1"):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell") == (None, None), comando
    for comando in ("git submodule foreach 'git fetch && git status'", "git rebase --exec 'npm test' main", "git submodule update --init --recursive",
                    "D=$(mktemp -d); trap 'rm -rf \"$D\"' EXIT; echo hola"):
        assert G.analizar(comando, None, ENTORNO) == (None, None), comando


def test_un_formato_de_powershell_o_la_f_de_otra_opcion_no_son_un_push_forzado():
    empuja = "git pu" + "sh origin"
    for comando in ("foreach ($r in $x) { %s $r }; '{0} ramas' -f 2" % empuja, "'{0} de {1}' -f 1, 2; %s main" % empuja):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell") == (None, None), comando
    assert G.analizar("foreach ($r in $x) { %s $r -f }; '{0} ramas' -f 2" % empuja, None, ENTORNO, None, "PowerShell")[0] == "block", "control"


def test_un_alias_de_git_que_fuerza_el_push_bloquea():
    empuja = "pu" + "sh"
    bloquean = ("git -c alias.p='%s -f' p origin main" % empuja,
                'git -c "alias.p=%s --force" p origin main' % empuja,
                "git -c alias.p='!git %s -f' p" % empuja,
                "git -c alias.p=%s p -f origin main" % empuja,
                "git -c ALIAS.P='%s origin +main' p" % empuja,
                "cd repo && git -C . -c core.x=1 -c alias.p='%s --force-with-lease' p" % empuja,
                "git config alias.pf '%s --force'" % empuja,
                "git config --global alias.pf '%s -f'" % empuja,
                "git config set alias.pf '%s -f'" % empuja,
                "git config alias.pf %s && git pf -f origin main" % empuja,
                "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.p GIT_CONFIG_VALUE_0='%s -f' git p" % empuja)
    for comando in bloquean:
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)
    motivo = G.analizar("git -c alias.r='reset --hard' r", None, ENTORNO, None, None)
    assert motivo == ("block", "reset-hard"), motivo
    pasan = ("git -c alias.st=status st", "git -c alias.p=%s p origin main" % empuja, "git config alias.st status",
             "git config --get alias.pf", "git config --unset alias.pf", "git config alias.pf %s && git pf origin main" % empuja,
             'git commit -m "git config alias.pf \'%s -f\'"' % empuja)
    for comando in pasan:
        assert G.analizar(comando, None, ENTORNO, None, None) == (None, None), comando


def test_no_ve_un_alias_que_ya_existia_ni_uno_por_config_env():
    no_ve = ("git pf origin main", "PF='pu" + "sh -f' git --config-env=alias.p=PF p",
             "git config alias.pf pu" + "sh", "git pf -f origin main")
    for comando in no_ve:
        assert G.analizar(comando, None, ENTORNO, None, None) == (None, None), comando


MENSAJE_QUE_NOMBRA_EL_PUSH =("fix(guard): un commit con -F no es un push forzado\n\nLos push IDs y los push notices del remoto no "
                              "cambian.\nVerificado: git push --force, git push -f y --mirror siguen bloqueando.\n")


def con_mensaje(linea, mensaje=MENSAJE_QUE_NOMBRA_EL_PUSH):
    return linea + "\n" + mensaje + "EOF"


def test_un_commit_con_F_y_su_mensaje_no_son_un_push_forzado():
    pasan = (con_mensaje("git commit -q --amend -F - <<'EOF'"),
             con_mensaje("git commit -q --amend -F - <<'EOF' && git log --oneline -1"),
             con_mensaje("cd /d/x && git commit -q --amend -F - <<'EOF' 2>&1"),
             con_mensaje("git add scripts/a.sh && git commit -q -F - <<'EOF'"),
             con_mensaje("git commit -q -F - <<'EOF' && git push -u origin F_rama"),
             con_mensaje('git -C repo commit --file=- <<"EOF" ; git status'),
             con_mensaje("git commit -qF- <<-EOF | cat"),
             con_mensaje("git tag -a v1 -F - <<'EOF' && git push origin v1"),
             con_mensaje("git commit -F - <<'EOF' && true", MENSAJE_QUE_NOMBRA_EL_PUSH + "Cita $(git rev-parse HEAD) y `git status`.\n"),
             "git commit -F msg.txt && git push origin F_rama",
             "git commit -q -F - <<'EOF' && git push -u origin F_rama\nfix: algo\nEOF")
    for comando in pasan:
        assert G.analizar(comando, None, ENTORNO, None, None) == (None, None), comando
    with carpeta() as base:
        inst = instancia(base)
        assert correr(evento(pasan[1]), entorno=entorno_de(inst)) == (0, "", b""), "el hook entero deja pasar el commit"


def test_un_push_forzado_junto_a_un_commit_con_F_sigue_bloqueado():
    empuje = "git push -" + "f origin F_rama"
    bloquean = (con_mensaje("git commit -q -F - <<'EOF' && " + empuje),
                con_mensaje("git commit -q -F - <<'EOF'") + "\n" + empuje,
                con_mensaje("git commit -q -F - <<'EOF'; git -C repo push -" + "f origin F_rama"),
                con_mensaje("git commit -q -F - <<'EOF' && git push origin +F_rama"),
                con_mensaje("git commit -q -F - <<'EOF' && git push --force-with-lease origin F_rama"),
                con_mensaje("git commit -q -F - <<'EOF' && git push --mirror origin"),
                con_mensaje("git commit -q -F - <<'EOF' && bash -c '" + empuje + "'"),
                "git commit -m x; " + empuje,
                "git commit -F msg.txt && " + empuje,
                "git -C repo push -" + "f origin main",
                "bash -c 'git commit -F msg.txt && " + empuje + "'",
                con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B | bash", empuje + "\n"),
                con_mensaje("git commit -F - <<'EOF' && eval \"$(git log -1 --format=%B)\"", empuje + "\n"),
                con_mensaje("git commit -F - <<'EOF' && $(git log -1 --format=%B)", empuje + "\n"),
                con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B | xargs git", empuje + "\n"),
                con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B > x.sh && . x.sh", empuje + "\n"),
                con_mensaje("git commit -F - '<<EOF' && true", empuje + "\n"),
                con_mensaje("git commit -F - \\<<EOF && true", empuje + "\n"),
                con_mensaje("git commit -F - #<<EOF && true", empuje + "\n"),
                con_mensaje("echo a # b; git commit -F - <<'EOF' && true", empuje + "\n"),
                con_mensaje("echo \"\ngit commit -F - <<'EOF' && true", "\"\n" + empuje + "\n"),
                con_mensaje("echo ${x:-\ngit commit -F - <<'EOF' && true", "}\n" + empuje + "\n"),
                con_mensaje("cat > x.txt <<'EOF' && bash x.txt", empuje + "\n"),
                con_mensaje("git commit -q -F - <<'EOF' \\\n&& " + empuje),
                con_mensaje("git commit -q -F - <<'EOF' && echo \"\n\" && " + empuje),
                con_mensaje("git commit -q -F - <<'EOF' && true \\\n&& " + empuje),
                con_mensaje("git commit -F - <<EOF && true", "$(" + empuje + ")\n"),
                con_mensaje("git commit -F - <<EOF && true", "`" + empuje + "`\n"),
                con_mensaje("git commit -F - <<'EOF && true\n' && " + empuje),
                "git commit -F - <<'EOF' && true\nEOF\n" + empuje + "\nEOF",
                con_mensaje("(( git commit -F - <<EOF ))", "msg\n" + empuje + "\n"),
                con_mensaje("(( git commit -F - <<'EOF' ))", "msg\n" + empuje + "\n"),
                con_mensaje("(( git tag -F - v1 <<'EOF' ))", empuje + "\n"),
                con_mensaje("git commit -F - <<EOF && true", "msg\nE\\\nOF\n" + empuje + "\n"),
                con_mensaje("git tag -F - v1 <<'EOF' && git push --force --tags"),
                con_mensaje("git commit -F - <<'EOF' | " + empuje),
                con_mensaje("git commit -F - <<'EOF' || " + empuje),
                con_mensaje("git commit -F - <<'EOF' & " + empuje),
                "git commit -F - <<-'EOF' && true\n\tmsg\n\tEOF\n" + empuje,
                con_mensaje("git commit -F - <<EOF && true") + "\n" + empuje,
                con_mensaje("git commit -F - <<\"EOF\" && true") + "\n" + empuje,
                "git commit -F - <<'EOF' && true\r\nmsg\r\nEOF\r\n" + empuje + "\r\n",
                "git commit -F - <<<EOF && true\nmsg\n" + empuje + "\nEOF",
                "git push --force-with-lease=main:abc1234 origin main",
                "bash <<'EOF'\ngit commit -F - <<'X'\nmensaje\nX\n" + empuje + "\nEOF")
    for comando in bloquean:
        assert G.analizar(comando, None, ENTORNO, None, None) == ("block", PUSH_FORZADO), comando
    for comando in (con_mensaje("git commit -q -F - <<'EOF' && " + empuje), "git commit -F msg.txt && " + empuje):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell") == ("block", PUSH_FORZADO), comando
    with carpeta() as base:
        inst = instancia(base)
        codigo, salida, error = correr(evento(bloquean[0]), entorno=entorno_de(inst))
        assert (codigo, salida) == (2, "") and b"un push forzado reemplaza" in error, (codigo, salida, error)


def test_el_mensaje_que_vuelve_a_leer_un_programa_bloquea_y_el_que_solo_se_muestra_no():
    empuje = "git push -" + "f origin F_rama\n"
    bloquean = (con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B | parallel", empuje),
                con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B > x.sh && ./x.sh", empuje),
                con_mensaje("git commit -F - <<'EOF' && git log -1 --format=%B | tee x.sh; ./x.sh", empuje),
                con_mensaje("git commit -F - <<'EOF'", empuje) + "\ngit log -1 --format=%B | bash",
                "echo '" + empuje.strip() + "' > x.sh; ./x.sh")
    for comando in bloquean:
        assert G.analizar(comando, None, ENTORNO, None, None) == ("block", PUSH_FORZADO), comando
    no_corre = con_mensaje("git commit -F - <<'EOF' && watch -n 1 \"git log -1 --format=%B\"", empuje)
    assert G.analizar(no_corre, None, ENTORNO, None, None) == (None, None), no_corre


def test_un_reset_un_clean_o_un_rm_rf_en_el_mensaje_de_un_commit_con_F_pasan():
    for mensaje in ("fix: el doc ya no recomienda git reset --hard\n", "fix: quita git clean -fdx del script\n",
                    "fix: quita el rm -rf del script\n"):
        assert G.analizar(con_mensaje("git commit -F - <<'EOF' && true", mensaje), None, ENTORNO, None, None) == (None, None), mensaje


MUCHAS_GLOBALES =("-c a.b=c ", "--no-pager ", "-c -x ", "-C d --work-tree=e ")


def guard_como_proceso(comando, cwd, proceso, base, espera=ESPERA_DEL_PROCESO):
    return subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO)],
                          input=json.dumps(evento(comando, cwd=str(cwd))).encode(), capture_output=True, env=proceso, cwd=str(base),
                          timeout=espera)


def test_muchas_opciones_globales_de_git_no_cuelgan_el_guard():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        proceso = dict(os.environ, **entorno)
        proceso.pop("PYTHONDONTWRITEBYTECODE", None)
        for forma in MUCHAS_GLOBALES:
            comando = "git " + forma * 200 + "status"
            corto = "git " + forma * 2 + "status"
            inicio = time.monotonic()
            guard_como_proceso(corto, app, proceso, base)
            tope = tope_con_carga(6, time.monotonic() - inicio)
            try:
                r = guard_como_proceso(comando, app, proceso, base, tope)
            except subprocess.TimeoutExpired:
                raise AssertionError("el guard no terminó en %.1f s con %r × 200" % (tope, forma))
            assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), (forma, r)
            for cwd in (app, db):
                for host in ("claude-code", "codex", "pi"):
                    e = evento_pi(comando, cwd) if host == "pi" else evento(comando, cwd=str(cwd))
                    inicio = time.process_time()
                    salida = correr(e, entorno=entorno, host=host)
                    demora = time.process_time() - inicio
                    assert demora < 1, (forma, host, cwd, demora)
                    referencia = correr(evento_pi(corto, cwd) if host == "pi" else evento(corto, cwd=str(cwd)), entorno=entorno, host=host)
                    assert tipo_de_salida(salida) == tipo_de_salida(referencia), (forma, host, cwd, salida, referencia)


def tipo_de_salida(salida):
    codigo, texto, _ = salida
    datos = json.loads(texto) if texto else {}
    return codigo, datos.get("accion") or (datos.get("hookSpecificOutput") or {}).get("permissionDecision")


PUSHES_FORZADOS_CON_GLOBALES = (
    "git " + "-c a.b=c " * 200 + "push -uf origin x", "git -c a=b -c c=d push origin +main", "git -C -raro.dir push origin +main",
    "git --git-dir -x.git push -uf origin main", "git -C --git-dir push origin +main", "GIT -C D PUSH ORIGIN +MAIN",
    "git -c a=b --no-pager -C d --git-dir=e --work-tree f --namespace g push origin +F_a:F_b",
)


def test_un_push_forzado_con_opciones_globales_que_llevan_valor_sigue_bloqueando():
    for comando in PUSHES_FORZADOS_CON_GLOBALES:
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando[:60], herramienta)
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando in PUSHES_FORZADOS_CON_GLOBALES[:3]:
            assert correr(evento(comando, cwd=str(inst)), entorno=entorno)[0] == 2, comando[:60]
            assert (negado_en_codex(correr(evento(comando, cwd=str(inst)), entorno=entorno, host="codex")) or "").startswith(
                "odd-ws frenó el comando y no se "), comando[:60]
            assert correr(evento_pi(comando, inst), entorno=entorno, host="pi") != correr(evento_pi("ls", inst), entorno=entorno,
                                                                                               host="pi"), comando[:60]


def test_un_push_que_es_el_valor_de_una_opcion_global_no_es_un_push():
    for comando in ("git -C push origin +main", "git --git-dir push -uf origin x",
                    "git --config-env push origin +main", "git --attr-source push origin +main"):
        assert G.analizar(comando, None, ENTORNO) == (None, None), "git toma la palabra siguiente como el valor: %s" % comando


def test_config_env_y_attr_source_toman_su_valor_como_git_y_el_push_forzado_bloquea():
    for comando in ("git --config-env a=B push origin +main", "git --attr-source x push origin +main",
                    "git --config-env a.b=C --attr-source HEAD push -f origin main", "GIT --ATTR-SOURCE X PUSH --FORCE ORIGIN MAIN",
                    "git -c a=b --config-env c=D --no-pager push origin +F_a:F_b"):
        for herramienta in (None, "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando in ("git --config-env a=B push origin +main", "git --attr-source x push origin +main"):
            assert correr(evento(comando, cwd=str(inst)), entorno=entorno)[0] == 2, comando
            assert (negado_en_codex(correr(evento(comando, cwd=str(inst)), entorno=entorno, host="codex")) or "").startswith(
                "odd-ws frenó el comando y no se "), comando
            assert correr(evento_pi(comando, inst), entorno=entorno, host="pi") != correr(evento_pi("ls", inst), entorno=entorno,
                                                                                               host="pi"), comando


def capa_2(m, comando, cwd=None, entorno=ENTORNO):
    return G.analizar(comando, None if cwd is None else str(cwd), entorno, m.protegidos())


def test_el_motivo_nombra_el_repo_y_la_bandera_sin_dominio():
    with mundo() as m:
        resultado, motivo = capa_2(m, "git commit -m x", m.repos["api"])
        assert resultado == "ask", (resultado, motivo)
        assert motivo.startswith("git commit en el repo «api», que el agente solo lee (repos.api.agent_readonly"), motivo
        assert motivo.endswith("requiere autorización puntual. Confirmar solo si es deliberado y autorizado."), motivo
        casos = [("git switch otra", "worktree add"), ("git checkout -- x.sql", "descarta trabajo sin commitear"),
                 ("git gc", "fuera de la lista de git de solo lectura"), ("git log --output=x", "esa opción escribe o ejecuta"),
                 ("git -c alias.x=!sh x", "opción global fuera de la lista"), ('echo \\"; git status', "comillas escapadas"),
                 ("$g push", "un comando en una variable"), ("Set-Alias g git; g push", "un alias hacia git"),
                 ("GIT_SSH_COMMAND=x git fetch", "una variable GIT_*")]
        for comando, parte in casos:
            resultado, motivo = capa_2(m, comando, m.repos["db"])
            assert resultado == "ask" and parte in motivo and "«db»" in motivo, (comando, motivo)
            assert capa_2(m, comando, PROYECTO) == (None, None), "fuera de un repo protegido, %s pasa" % comando


def test_un_worktree_registrado_cuenta_como_su_repo_y_una_copia_no():
    with mundo(fuera=True) as m:
        assert capa_2(m, "git commit -m x", m.fuera)[0] == "ask"
        assert "«db»" in capa_2(m, "git -C %s commit -m x" % fw(m.fuera), PROYECTO)[1]
        copia = m.base / "afuera" / "copia"
        copia.mkdir()
        m.git(copia, "init", "-q")
        assert capa_2(m, "git commit -m x", copia) == (None, None)
        assert capa_2(m, "git -C %s commit -m x" % fw(copia), m.repos["db"]) == (None, None)
        _borrar_arbol(m.repos["db"] / ".git" / "worktrees")
        assert capa_2(m, "git commit -m x", m.fuera) == (None, None), "control: sin el registro de git, el worktree no se reconoce"


def test_protege_por_contencion_y_no_por_el_nombre():
    with mundo() as m:
        homonimo = m.base / "otro" / "equipo" / "db"
        homonimo.mkdir(parents=True)
        assert capa_2(m, "git commit -m x", homonimo) == (None, None)
        assert capa_2(m, "git -C %s push" % fw(homonimo), PROYECTO) == (None, None)
        mayusculas = capa_2(m, "git -C %s push" % str(m.repos["db"]).upper(), PROYECTO)[0]
        assert mayusculas == ("ask" if PLIEGA else None), "las mayúsculas cuentan donde el sistema no las distingue: %s" % mayusculas
        assert capa_2(m, "git -C %s push" % otra_grafia(m.repos["db"]), PROYECTO)[0] == "ask", otra_grafia(m.repos["db"])
        enlace = m.base / "enlace"
        if NT:
            r = subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(m.repos["db"])], capture_output=True)
            assert r.returncode == 0, r
        else:
            os.symlink(m.repos["db"], enlace, target_is_directory=True)
        try:
            assert capa_2(m, "git commit -m x", enlace)[0] == "ask"
            assert capa_2(m, "git -C %s commit -m x" % fw(enlace), PROYECTO)[0] == "ask"
        finally:
            (os.rmdir if NT else os.unlink)(enlace)


def test_en_macos_otras_mayusculas_o_la_forma_nfd_no_esconden_un_repo_protegido():
    with carpeta() as base:
        repo = base / "año" / "db"
        repo.mkdir(parents=True)
        nfd = fw(repo).replace("ñ", "n\u0303")
        config = {"repos": {"db": {"path": str(repo), "worktrees": [], "agent_readonly": True}}}
        with en_sistema("darwin"):
            prot = G.Protegidos(config)
            for variante in (nfd, fw(repo).upper()):
                assert G.analizar("git -C %s push" % variante, PROYECTO, ENTORNO, prot)[0] == "ask", variante
                assert G.analizar("git commit -m x", variante, ENTORNO, prot)[0] == "ask", variante
        with en_sistema("linux"):
            prot = G.Protegidos(config)
            assert G.analizar("git -C %s push" % nfd, PROYECTO, ENTORNO, prot) == (None, None), "fuera de macOS, NFD es otra carpeta"


def test_el_cwd_cuenta_solo_si_esta_dentro_de_un_repo_protegido():
    with mundo() as m:
        assert capa_2(m, "git commit -m x", m.repos["db"] / "sub")[0] == "ask"
        assert capa_2(m, "git commit -m x", m.equipo) == (None, None)
        assert capa_2(m, "git commit -m x", m.equipo / "web") == (None, None)


def test_una_mencion_que_contiene_un_repo_protegido_tambien_toca():
    with mundo() as m:
        eq = fw(m.equipo)
        for comando in ("cd %s; cd db; git commit -m x" % eq, "cd %s && git -C db commit -m x" % eq,
                        "cd %s/web && git -C api push" % eq, "Push-Location %s; git commit -m x" % bw(m.equipo)):
            assert capa_2(m, comando, PROYECTO)[0] == "ask", comando
        assert capa_2(m, "git add .", m.equipo)[0] == "ask", "costo aceptado en L53"
        assert capa_2(m, "cd %s/../otro && git commit -m x" % eq, PROYECTO) == (None, None)
        assert capa_2(m, "cd %s/web/apis && git commit -m x" % eq, PROYECTO) == (None, None)


def test_las_menciones_salen_del_token_del_igual_de_la_opcion_y_de_las_comas():
    with mundo() as m:
        db = fw(m.repos["db"])
        for comando in ("GIT_DIR=%s/.git git commit -m x" % db, "export R=%s; git commit -m x" % db, "x=y=%s; git commit -m x" % db,
                        "Set-Location -Path:%s; git commit -m x" % bw(m.repos["db"]), "ls a,%s; git commit -m x" % db,
                        "(cd %s) ; git commit -m x" % db, "$(cd %s); git commit -m x" % db, "echo x >%s/y; git commit -m x" % db,
                        "eval \"cd %s\"; git commit -m x" % db, "bash -c \"ls '%s'\"; git commit -m x" % db):
            assert capa_2(m, comando, PROYECTO)[0] == "ask", comando
        assert capa_2(m, 'git commit -m "docs: %s es de solo lectura"' % db, PROYECTO) == (None, None)
        assert capa_2(m, "git commit -m %s" % db, PROYECTO)[0] == "ask", "sin espacio, la mención cuenta (como el origen)"
        assert capa_2(m, "echo x/%s; git commit -m x" % db, PROYECTO) == (None, None), "una ruta pegada en medio no se ve"


def test_una_ruta_con_espacios_escapados_con_barra_tambien_toca():
    with carpeta() as base:
        repo = base / "con espacio" / "repo x"
        repo.mkdir(parents=True)
        prot = G.Protegidos({"repos": {"esp": {"path": str(repo), "worktrees": [], "agent_readonly": True}}})
        escapada = para_bash(repo).replace(" ", "\\ ")
        for comando in ("cd %s && git commit -m x" % escapada, "git -C %s commit -m x" % escapada,
                        "pushd %s; git commit -m x" % escapada, "cd %s/ && git add ." % escapada,
                        "git -C %s push" % fw(repo).replace(" ", "\\ ")):
            resultado, motivo = G.analizar(comando, PROYECTO, ENTORNO, prot)
            assert resultado == "ask" and "«esp»" in motivo, (comando, motivo)
        assert G.analizar("git -C %s status" % escapada, PROYECTO, ENTORNO, prot) == (None, None)
        for comando in ("git -C C:\\proyecto\\ commit -m x", "cd C:\\otra\\ carpeta && git commit -m x"):
            assert G.analizar(comando, PROYECTO, ENTORNO, prot) == (None, None), comando
        en_ps = "cd %s && git commit -m x" % escapada
        assert G.analizar(en_ps, PROYECTO, ENTORNO, prot, "PowerShell") == (None, None), "en PowerShell la barra no escapa"
        assert G.analizar('bash -c "%s"' % en_ps, PROYECTO, ENTORNO, prot, "PowerShell")[0] == "ask"
        assert G.analizar(en_ps, PROYECTO, ENTORNO, prot, "Bash")[0] == "ask"
        dentro = str(repo / "sub")
        for comando, herramienta in (("git --git-dir C:\\ blame f.sql", "PowerShell"),
                                     ("powershell -NoProfile -Command 'git -C C:\\ -C D:/x for-each-ref'", "Bash")):
            assert G.analizar(comando, dentro, ENTORNO, prot, herramienta) == (None, None), (comando, herramienta)
        assert G.analizar("git --git-dir C:\\ blame f.sql", dentro, ENTORNO, prot, "Bash")[0] == "ask", "bash lee C:\\ blame como una ruta"
        codigo, salida, _ = correr(evento(en_ps, cwd=PROYECTO, herramienta="PowerShell"), entorno=ENTORNO)
        assert (codigo, salida) == (0, ""), "sin instancia calla"
        igual = base / "a=b" / "repo"
        igual.mkdir(parents=True)
        prot = G.Protegidos({"repos": {"igual": {"path": str(igual), "worktrees": [], "agent_readonly": True}}})
        assert G.analizar("export R=%s; git commit -m x" % fw(igual), PROYECTO, ENTORNO, prot)[0] == "ask"


def test_la_forma_canonica_rapida_es_la_misma_que_la_de_config_loader():
    with mundo() as m:
        prot = m.protegidos()
        rutas_ = [m.repos["db"], m.repos["db"] / "no" / "existe.sql", m.worktree / "x", m.equipo, m.equipo / "nada" / "db",
                  m.base / "db.", m.repos["db"].parent / "db." / "x", m.base]
        enlace = m.base / "enlace"
        if NT:
            subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(m.repos["db"])], capture_output=True, check=True)
        else:
            os.symlink(m.repos["db"], enlace, target_is_directory=True)
            rutas_ += [otra_grafia(m.repos["db"]), otra_grafia(m.repos["db"] / "no" / "existe.sql")]
        rutas_ += [enlace, enlace / "sub" / "x.sql"]
        raiz, otra = ("C:/", "D:/x") if NT else ("/", "/x")
        try:
            for ruta in rutas_:
                r = G.rutas.ubicar(str(ruta), None)
                assert prot._canonica(r) == G.config_loader.canonica(r), (r, prot._canonica(r), G.config_loader.canonica(r))
                for arbol, _ in prot.arboles + [(G.config_loader.canonica(raiz), "raiz"), (G.config_loader.canonica(otra), "otra")]:
                    c = prot._canonica(r)
                    assert G._bajo(c, arbol) == G.config_loader._dentro(c, arbol), (c, arbol)
                    assert G._bajo(arbol, c) == G.config_loader._dentro(arbol, c), (arbol, c)
            hondo = G.rutas.ubicar(fw(m.base) + "/" + "/".join("s%d" % i for i in range(1500)), None)
            assert prot._canonica(hondo) == G.config_loader.canonica(hondo)
            if NT:
                assert prot._canonica("//Servidor/Recurso/X") == "\\\\servidor\\recurso\\x", "una ruta UNC no toca la red"
        finally:
            (os.rmdir if NT else os.unlink)(enlace)


def test_los_candidatos_de_un_token_largo_respetan_el_plazo():
    token = ",".join("k%d=C:/x%d" % (i, i) for i in range(600))
    assert len(G._candidatos(token[:4000])) < 2000
    G._LIMITE = 0.0
    try:
        G._candidatos(token)
    except G._SinTiempo:
        pass
    else:
        raise AssertionError("_candidatos no corta con el plazo vencido")
    finally:
        G._LIMITE = None


def test_un_separador_escapado_no_se_lee_como_la_raiz_de_la_unidad():
    with mundo() as m:
        for comando in ("find . -exec git stash pop \\;", 'echo \\"; git commit -m x', "git ls-files | xargs -I{} echo {}\\; git push"):
            assert capa_2(m, comando, PROYECTO) == (None, None), comando
        en_su_unidad = os.path.splitdrive(str(m.equipo))[0] + os.path.splitdrive(PROYECTO)[1]
        assert capa_2(m, "cd / && git -C %s commit -m x" % sin_raiz(m.repos["db"]), en_su_unidad)[0] == "ask", "la raíz literal sí cuenta"


def test_variables_y_comodines_en_una_mencion_cortan_en_la_carpeta_conocida():
    with mundo() as m:
        entorno = dict(ENTORNO, REPOS=str(m.equipo))
        eq = fw(m.equipo)
        for comando in ("cd $REPOS/db && git commit -m x", "cd ${REPOS}/web/api && git push", "cd %REPOS%\\db && git commit -m x",
                        "cd $env:REPOS\\db; git commit -m x", "cd %s/$NADA && git commit -m x" % eq,
                        "cd %s/d* && git commit -m x" % eq, "cd %s/{db,web} && git commit -m x" % eq):
            assert capa_2(m, comando, PROYECTO, entorno)[0] == "ask", comando
        minusculas = capa_2(m, "cd $env:repos\\db; git commit -m x", PROYECTO, entorno)[0]
        assert minusculas == ("ask" if NT else None), "solo Windows ignora las mayúsculas del nombre de la variable"
        assert capa_2(m, "cd $NADA/db && git commit -m x", PROYECTO, entorno) == (None, None)
        assert capa_2(m, "cd $PWD/db && git commit -m x", m.equipo, entorno)[0] == "ask"
        assert capa_2(m, "cd $PWD/db && git commit -m x", PROYECTO, entorno) == (None, None)


def test_la_ruta_propia_absoluta_decide_sola_y_las_relativas_se_encadenan():
    with mundo() as m:
        db = m.repos["db"]
        assert capa_2(m, _r("git -C C:/proyecto commit -m x"), db) == (None, None)
        assert capa_2(m, _r("git --git-dir=C:/proyecto/.git commit -m x"), db) == (None, None)
        assert capa_2(m, "git -C %s -C db commit -m x" % fw(m.equipo), PROYECTO)[0] == "ask"
        assert capa_2(m, "git -C %s/web -C api --work-tree . commit -m x" % fw(m.equipo), PROYECTO)[0] == "ask"
        assert capa_2(m, _r("git -C C:/proyecto -C sub commit -m x"), db) == (None, None)
        assert capa_2(m, "git -C sub commit -m x", db)[0] == "ask", "relativa sin base: decide el ambiente"
        assert capa_2(m, "git -C C:x commit -m x", db)[0] == "ask", "relativa a la unidad: no es absoluta"
        assert capa_2(m, "git -C %s/$NADA commit -m x" % fw(m.equipo), PROYECTO)[0] == "ask"
        otra = fw(m.base / "otra")
        assert capa_2(m, "git -C %s -C ../equipo/db commit -m x" % otra, PROYECTO)[0] == "ask", "la cadena llega al repo"
        assert capa_2(m, "git -C %s -C ../afuera commit -m x" % otra, PROYECTO) == (None, None)
        if NT:
            for prefijo in ("\\\\?\\", "\\\\.\\"):
                assert capa_2(m, "git -C %s%s commit -m x" % (prefijo, bw(db)), PROYECTO)[0] == "ask", prefijo
        else:
            assert capa_2(m, "git -C %s commit -m x" % otra_grafia(db), PROYECTO)[0] == "ask", "con doble barra inicial"
            assert capa_2(m, "cd %s && git commit -m x" % otra_grafia(db), PROYECTO)[0] == "ask", "cd con doble barra inicial"
            assert capa_2(m, "git commit -m x", otra_grafia(db))[0] == "ask", "cwd con doble barra inicial"


def test_redirecciones_y_cierres_no_se_leen_como_el_subcomando():
    with mundo() as m:
        db = m.repos["db"]
        for comando in ("git 2> err.txt status", "git status 2>&1 > log.txt", "(git status)", "$(git log --oneline)",
                        "{ git diff; }", "echo `git status`"):
            assert capa_2(m, comando, db) == (None, None), comando
        assert capa_2(m, "(git commit -m x)", db)[0] == "ask"


def test_un_token_que_no_es_una_ruta_no_llega_a_realpath():
    with mundo() as m:
        prot = m.protegidos()
        vistas = []
        original, existe = G.config_loader.canonica, G._existe
        G.config_loader.canonica = lambda ruta: vistas.append(ruta) or original(ruta)
        G._existe = lambda ruta: vistas.append(ruta) or existe(ruta)
        try:
            for comando in ('echo "a\x00b"; git commit -m x', 'echo "a\nb c"; git commit -m x',
                            "echo " + "x/" * 2100 + "; git commit -m x"):
                assert G.analizar(comando, PROYECTO, ENTORNO, prot) == (None, None), comando[:40]
        finally:
            G.config_loader.canonica, G._existe = original, existe
        assert vistas and not [r for r in vistas if "\x00" in r or "\n" in r or len(r) > G.MAX_RUTA], [r[:60] for r in vistas]


def test_la_compuerta_tambien_se_abre_por_una_mencion():
    with mundo() as m:
        db = fw(m.repos["db"])
        for comando in ("cd %s && GIT_SSH_COMMAND=x git fetch" % db, 'cd %s; echo \\"; git status' % db):
            assert capa_2(m, comando, PROYECTO)[0] == "ask", comando
            assert capa_2(m, comando.replace(db, "C:/proyecto/sub"), PROYECTO) == (None, None), comando


def test_un_heredoc_a_un_shell_no_hace_codigo_al_otro_heredoc():
    with mundo() as m:
        db = fw(m.repos["db"])
        commit = "git commit -F - <<'EOF'\nnota %s git push\nEOF\n" % db
        assert capa_2(m, commit + "ls", PROYECTO) == (None, None)
        assert capa_2(m, commit + "cat <<'X' | bash\necho hola\nX", PROYECTO) == (None, None)


def test_cada_subcomando_de_git_escribe_de_writer_guard_pregunta():
    spec = importlib.util.spec_from_file_location("writer_guard_escribe", AQUI / "writer_guard.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    assert len(w.GIT_ESCRIBE) == 20
    with mundo() as m:
        db = m.repos["db"]
        for sub in sorted(w.GIT_ESCRIBE):
            assert capa_2(m, "git %s" % sub, db)[0] == "ask", sub
            assert capa_2(m, "git -C %s %s x" % (fw(db), sub), PROYECTO)[0] == "ask", sub
        assert capa_2(m, "git branch -d x", db)[0] == "ask"


def test_pregunta_con_json_limpio_en_stdout_y_exit_0():
    with mundo() as m:
        for herramienta in ("Bash", "PowerShell"):
            codigo, salida, error = correr(evento("git commit -m x", cwd=str(m.repos["db"]), herramienta=herramienta),
                                             entorno=entorno_de(m.inst))
            assert (codigo, error) == (0, b"") and salida.endswith("\n") and salida.isascii(), (codigo, salida, error)
            datos = json.loads(salida)
            hso = datos["hookSpecificOutput"]
            assert set(datos) == {"hookSpecificOutput"} and set(hso) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}, datos
            assert (hso["hookEventName"], hso["permissionDecision"]) == ("PreToolUse", "ask"), hso
            assert hso["permissionDecisionReason"].startswith("guard-comandos pregunta antes de correr el comando: git commit en el repo «db»"), hso
        assert correr(evento("git push --force origin x", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst))[0] == 2
        assert correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst)) == (0, "", b"")


def _razon(resultado):
    return json.loads(resultado[1])["hookSpecificOutput"]["permissionDecisionReason"] if resultado[1] else None


def test_con_la_config_rota_todo_git_que_no_es_de_lectura_pregunta_en_cualquier_repo():
    with carpeta() as base:
        inst = instancia(base, {"schema_version": 1, "repos": {"db": {"agent_readonly": True}}, "layers": {"doc": {"extensions": [".x"]}}})
        prot = G.Protegidos.de_instancia(inst)
        assert prot.activa and "db" in prot.rota, prot.rota
        for comando in ("git commit -m x", "git -C C:/proyecto push", "git add ."):
            resultado = correr(evento(comando, cwd=PROYECTO), entorno=entorno_de(inst))
            razon = _razon(resultado)
            assert resultado[0] == 0 and razon and "configuración de la instancia rota" in razon and "falta la ruta del repo 'db'" in razon, (comando, resultado)
        for comando in ("git status", "git log --oneline", "ls"):
            assert correr(evento(comando, cwd=PROYECTO), entorno=entorno_de(inst)) == (0, "", b""), comando
        assert correr(evento("git reset --hard", cwd=PROYECTO), entorno=entorno_de(inst))[0] == 2
    with mundo("true") as m:
        prot = m.protegidos()
        assert "agent_readonly" in prot.rota, prot.rota
        assert "agent_readonly" in _razon(correr(evento("git commit -m x", cwd=PROYECTO), entorno=entorno_de(m.inst)))


def test_si_falta_un_repo_protegido_los_que_estan_siguen_igual_y_solo_pregunta_donde_podria_estar():
    escriben = ("git commit -m x", "git add .", "git stash", "git push origin tema")
    for bandera in (None, True):
        with mundo(bandera) as m:
            config = json.loads((m.inst / "workspace.config.json").read_text(encoding="utf-8"))
            for clave in ("db", "api"):
                config["repos"][clave] = {}
            (m.inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
            local = {"repos": {clave: {"path": str(ruta)} for clave, ruta in m.repos.items() if clave != "movil"}}
            (m.inst / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")
            entorno, db, movil, api = entorno_de(m.inst), m.repos["db"], m.repos["movil"], m.repos["api"]
            assert m.protegidos().rota is None and m.protegidos().config["repos"].keys() == {"db", "api"}
            for comando in escriben:
                for cwd in (db, m.inst, m.worktree, db / "sub"):
                    assert correr(evento(comando, cwd=str(cwd)), entorno=entorno) == (0, "", b""), (bandera, comando, cwd)
                razon = _razon(correr(evento(comando, cwd=str(movil)), entorno=entorno))
                assert (razon is not None) is (bandera is True), (bandera, comando, razon)
                assert razon is None or "falta la ruta del repo 'movil' en workspace.local.json" in razon and "rota" not in razon, razon
            for comando, pregunta in (('git -C "%s" commit -m x' % movil, True), ('cd "%s" && git commit -m x' % movil, True),
                                      ("git -C ../web/movil commit -m x", True), ("cd .. && git -C web/movil add .", True),
                                      ('git --git-dir=../web/movil/.git --work-tree=../web/movil add -A', True),
                                      ("(cd ../web/movil && git commit -m x)", True), ("git -C ../web -C movil commit -m x", True),
                                      ("git -C ../web/api commit -m x", False), ("cd ../web && git -C api add .", False), ("git -C . add .", False),
                                      ('git -C "%s" commit -m x' % api, False), ('cd "%s" && git add .' % api, False),
                                      ('git commit -m "ver %s/a.txt"' % movil.as_posix(), False), ('git -C "%s" status' % movil, False)):
                razon = _razon(correr(evento(comando, cwd=str(db)), entorno=entorno))
                assert (razon is not None) is (pregunta and bandera is True), (bandera, comando, razon)
            for comando in ('git -C "%s" commit -m x' % db, "git -C ../../db commit -m x", "cd ../../db && git commit -m x"):
                assert correr(evento(comando, cwd=str(movil)), entorno=entorno) == (0, "", b""), (bandera, comando, "manda la carpeta de git")
            assert correr(evento("git push --force origin x", cwd=str(db)), entorno=entorno)[0] == 2


def test_una_config_que_revienta_al_leerse_cuenta_como_rota():
    with carpeta() as base:
        inst = instancia(base, {"schema_version": 1, "repos": {"db": "texto"}, "layers": {"doc": {"extensions": [".x"]}}})
        (inst / "workspace.local.json").write_text(json.dumps({"repos": {"db": {"path": str(base)}}}), encoding="utf-8")
        for leer in (G.config_loader._leer, lambda raiz: 1 / 0):
            de_antes, G.config_loader._leer = G.config_loader._leer, leer
            try:
                prot = G.Protegidos.de_instancia(inst)
                assert prot.activa and prot.rota, prot.rota
                assert "configuración de la instancia rota" in _razon(correr(evento("git commit -m x"), entorno=entorno_de(inst)))
            finally:
                G.config_loader._leer = de_antes


def test_el_hook_lee_el_escape_segun_la_herramienta_del_evento():
    with mundo() as m:
        comando = "git --git-dir C:\\ blame f.sql"
        assert correr(evento(comando, cwd=str(m.repos["db"]), herramienta="PowerShell"), entorno=entorno_de(m.inst)) == (0, "", b"")
        assert correr(evento(comando, cwd=str(m.repos["db"]), herramienta="Bash"), entorno=entorno_de(m.inst))[1], "Bash lee C:\\ blame"


def test_con_el_plazo_vencido_pregunta_si_hay_repos_marcados():
    with mundo() as m:
        resultado = correr(evento("git status", cwd=str(m.base)), entorno=entorno_de(m.inst), plazo=-1)
        assert resultado[0] == 0 and "no terminó dentro del plazo" in _razon(resultado), resultado
        assert correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst), plazo=PLAZO_HOLGADO) == (0, "", b"")
    with mundo(False) as m:
        assert correr(evento("git commit -m x", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst), plazo=-1) == (0, "", b"")
    with carpeta() as base:
        inst = instancia(base, "{ rota")
        razon = _razon(correr(evento("git status"), entorno=entorno_de(inst), plazo=-1))
        assert "no terminó dentro del plazo" in razon and "no se puede leer como JSON" in razon, razon
        assert correr(evento("ls"), entorno=entorno_de(inst), plazo=-1) == (0, "", b""), "sin git, ningún repo marcado corre peligro"


def test_un_comando_que_pasa_sin_analizarse_queda_anotado():
    def revienta(*_a, **_k):
        raise RuntimeError("falla sembrada")

    original = G._escritura_de_capa
    for prepara in (lambda: mundo(), lambda: mundo(False)):
        with prepara() as m:
            assert correr(evento("ls", cwd=str(m.base)), entorno=entorno_de(m.inst), plazo=-1) == (0, "", b"")
            G._escritura_de_capa = revienta
            try:
                assert correr(evento("ls", cwd=str(m.base)), entorno=entorno_de(m.inst)) == (0, "", b"")
            finally:
                G._escritura_de_capa = original
            assert [(f["tipo"], f["mensaje"]) for f in G.fallas.leer(m.inst)] == [
                ("TimeoutError", "el análisis no terminó dentro del plazo y el comando pasó sin revisarse"), ("RuntimeError", "falla sembrada")]


def test_una_falla_interna_pregunta_si_la_capa_2_esta_activa():
    original = G._invocacion

    def revienta(*_a, **_k):
        raise RuntimeError("falla sembrada")

    G._invocacion = revienta
    try:
        with mundo() as m:
            resultado = correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst))
            razon = _razon(resultado)
            assert resultado[0] == 0 and "error interno" in razon and "falla sembrada" in razon, resultado
        with mundo(None) as m:
            assert correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst)) == (0, "", b"")
    finally:
        G._invocacion = original
    for modulo, nombre in ((G.lector, "leer"), (G, "_capa_1")):
        original = getattr(modulo, nombre)
        setattr(modulo, nombre, revienta)
        try:
            with mundo() as m:
                razon = _razon(correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst)))
                assert razon and "falla sembrada" in razon, (nombre, razon)
            with mundo(None) as m:
                assert correr(evento("git status", cwd=str(m.repos["db"])), entorno=entorno_de(m.inst)) == (0, "", b""), nombre
            with carpeta() as base:
                inst = instancia(base, "{ rota")
                razon = _razon(correr(evento("git status"), entorno=entorno_de(inst)))
                assert "falla sembrada" in razon and "no se puede leer como JSON" in razon, (nombre, razon)
        finally:
            setattr(modulo, nombre, original)


def test_el_hook_real_pregunta_como_proceso():
    with mundo() as m:
        entorno = dict(os.environ, **entorno_de(m.inst))
        entorno.pop("PYTHONDONTWRITEBYTECODE", None)
        datos = json.dumps(evento("git commit -m x", cwd=str(m.repos["db"]))).encode("utf-8")
        r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO)], input=datos, capture_output=True, env=entorno,
                           cwd=str(m.base), timeout=ESPERA_DEL_PROCESO)
        assert r.returncode == 0 and r.stderr == b"", r
        assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask", r.stdout


def test_sin_instancia_calla_aunque_sea_un_push_forzado():
    with carpeta() as base:
        suelta = base / "suelta"
        suelta.mkdir()
        assert correr(evento("git push --force origin main", cwd=str(suelta)), entorno=dict(ENTORNO)) == (0, "", b"")
        inst = instancia(base)
        assert config_loader.estado(inst).tipo == "ok"
        assert correr(evento("git push --force origin main", cwd=str(suelta)), entorno=entorno_de(inst))[0] == 2


def test_con_la_config_rota_la_capa_1_sigue_bloqueando():
    with carpeta() as base:
        inst = instancia(base, "{ esto no es json")
        assert config_loader.estado(inst).tipo == "rota"
        assert correr(evento("git reset --hard HEAD~1"), entorno=entorno_de(inst))[0] == 2
        assert correr(evento("git status"), entorno=entorno_de(inst)) == (0, "", b"")


def test_bloquea_con_exit_2_y_el_mensaje_en_bytes_utf8():
    with carpeta() as base:
        inst = instancia(base)
        for herramienta in ("Bash", "PowerShell"):
            codigo, salida, error = correr(evento("git push --force origin main", herramienta=herramienta), entorno=entorno_de(inst))
            assert (codigo, salida) == (2, ""), (herramienta, codigo, salida)
            texto = error.decode("utf-8")
            assert texto.startswith(del_push()), texto
            assert texto.endswith("\n"), texto


def test_el_mensaje_de_un_borrado_nombra_el_scratch_del_entorno():
    with carpeta() as base:
        inst = instancia(base)
        codigo, _, error = correr(evento(_r("rm -rf C:/fuera/x")), entorno=entorno_de(inst))
        assert codigo == 2
        assert error.decode("utf-8") == del_borrado("el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `%s`" % _r("C:/fuera/x"),
                                                     _r("rm -rf C:/fuera/x"), donde=RAIZ_SCRATCH) + "\n", error


def del_borrado(porque, comando, consejo="", donde=None):
    return ("odd-ws frenó el comando y no se borró nada: %s.\nSi eso quieres borrar, corre tú el comando en tu terminal.%s\nAgente: no lo borres por otro camino.%s%s"
            % (porque, consejo, " Lo temporal va en una carpeta de `mktemp -d` o en %s: ahí sí puedes borrar, con la ruta completa." % donde if donde else "", cita(comando)))


def test_el_mensaje_de_un_borrado_dice_la_condicion_que_fallo_en_cada_carpeta():
    no_se_lee = "no se puede leer con certeza qué borra"
    al_gitignore = " Una que git no ignora y se vuelve a generar sola va en el .gitignore: así el agente puede borrarla."
    sin_ignorar, propia = "git no ignora %s, así que ahí puede haber trabajo tuyo", "el agente solo borra carpetas que se regeneran, como node_modules o dist, y no %s"
    no_se_supo, con_repo = "no se pudo saber si git ignora %s", "hay un repo de git dentro de %s"
    with carpeta() as base:
        repo, suelta = base / "repo", base / "suelta"
        for ruta in ("repo/build", "repo/dist/.git", "repo/src", "repo/node_modules", "suelta/build"):
            (base / ruta).mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        (repo / ".gitignore").write_text("node_modules/\ndist/\n", encoding="utf-8")
        casos = (("rm -rf build", repo, sin_ignorar % "`build`", al_gitignore), ("rm -rf node_modules build", repo, sin_ignorar % "`build`", al_gitignore),
                 ("rm -rf src", repo, propia % "`src`", ""), ("rm -rf dist", repo, con_repo % "`dist`", ""),
                 ("rm -rf src node_modules build docs dist src", repo, "; ".join((propia % "`src`, `docs`", sin_ignorar % "`build`", con_repo % "`dist`")), al_gitignore),
                 ("rm -rf build", suelta, no_se_supo % "`build`", ""), ("rm -rf build", None, no_se_supo % "`build`", ""),
                 ("rm -rf $X", repo, no_se_lee, ""), ("rm -rf */build", repo, no_se_lee, ""), ("ls | xargs rm -rf build", repo, no_se_lee, ""), ("rd /s /q build", repo, no_se_lee, ""),
                 ("git rm -rf build", repo, "`git rm -rf` borra los archivos también del disco", ""))
        for comando, donde, porque, consejo in casos:
            resultado, motivo = G.analizar(comando, None if donde is None else str(donde), ENTORNO)
            assert resultado == "block" and G._mensaje(motivo, comando) == del_borrado(porque, comando, consejo, RAIZ_SCRATCH), (comando, G._mensaje(motivo, comando))
        assert G.analizar("rm -rf node_modules", str(repo), ENTORNO) == (None, None), "control: la que git ignora pasa"
    assert G._mensaje("rm-rf", "x") == del_borrado(no_se_lee, "x"), "el plazo vencido trae solo la clave"


def test_la_primera_razon_de_un_borrado_ya_frena_aunque_no_alcance_el_tiempo_para_las_demas():
    comando, original = "ri -r src, build", G._por_que_no_se_regenera
    assert G._sin_leer(comando) is None, "si se perdiera la razón, este borrado pasaría"

    miradas = []

    def con(comando, falla=None):
        def razon(pieza, *_):
            miradas.append(pieza)
            if pieza == "build" and falla:
                raise falla
            G._LIMITE = 0 if falla is None else None
            return "la de %s"

        G._por_que_no_se_regenera = razon
        try:
            return G.analizar(comando, None, ENTORNO)
        finally:
            G._por_que_no_se_regenera, G._LIMITE = original, None

    for falla in (G._SinTiempo(), subprocess.TimeoutExpired("git", 5), None):
        resultado, motivo = con(comando, falla)
        assert resultado == "block" and G._mensaje(motivo, comando) == del_borrado("la de `src`", comando, donde=RAIZ_SCRATCH), (falla, G._mensaje(motivo, comando))
    assert miradas == ["src", "build"] * 2 + ["src"], ("con el plazo vencido no mira otra", miradas)
    try:
        con("ri -r build, src", G._SinTiempo())
    except G._SinTiempo:
        return
    raise AssertionError("sin ninguna razón, el plazo vencido lo resuelve quien llama")


def repo_con_regenerables(base):
    repo = base / "app"
    for ruta in ("node_modules/x", "dist", "web/node_modules", "web/build", "src/build", "tests/bin", "pagina/dist/.git", "api/build", "target", "web/target",
                 "Viejo/Bin", "web/src"):
        (repo / ruta).mkdir(parents=True)
    (repo / ".gitignore").write_text("node_modules/\ndist\n/web/build/\n/web/target/\nnotas/\n[Bb]in/\n!/tests/bin/\n", encoding="utf-8")
    (repo / "notas").mkdir()
    (repo / "tests" / "bin" / "correr.sh").write_text("x\n", encoding="utf-8")
    (repo / "Viejo" / "Bin" / "ref.dll").write_text("x\n", encoding="utf-8")
    git = ["git", "-c", "user.name=p", "-c", "user.email=p@p", "-C", str(repo)]
    for args in (["init", "-q"], ["add", "-f", ".gitignore", "tests", "Viejo"], ["commit", "-q", "-m", "x"]):
        subprocess.run(git + args, check=True, capture_output=True, env=entorno_git())
    return repo


def test_borrar_una_carpeta_regenerable_que_git_ignora_pasa():
    with carpeta() as base:
        repo, otra = repo_con_regenerables(base), base / "inst"
        otra.mkdir()
        absoluta = fw(repo)
        pasan = [("rm -rf node_modules", repo, "Bash"), ("rm -rf ./node_modules/ dist", repo, "Bash"), ("cd web && rm -rf node_modules build && npm ci", repo, "Bash"),
                 ("cd ../app/web && rm -rf node_modules", otra, "Bash"), ("rm -rf %s/dist" % absoluta, otra, "Bash"),
                 ("rm -rf node_modules web/dist", repo, "Bash"), ("bash -c 'cd web && rm -rf build'", repo, "Bash"),
                 ("rm -rf dist %s/tmp" % SCR, repo, "Bash"), ("Remove-Item -Recurse -Force node_modules", repo, "PowerShell"),
                 ("Remove-Item -Recurse -Force -Path .\\web\\node_modules, dist", repo, "PowerShell"), ("rmdir -Recurse dist", repo, "PowerShell")]
        for comando, cwd, herramienta in pasan:
            assert G.analizar(comando, str(cwd), ENTORNO, None, herramienta) == (None, None), (comando, herramienta)


def test_borrar_por_la_ruta_larga_de_windows_se_decide_como_por_la_normal():
    if not NT:
        return
    with carpeta() as base:
        repo, otra = repo_con_regenerables(base), base / "inst"
        otra.mkdir()
        vistas = set()
        for forma in casa_de_pruebas.FORMAS_LARGAS:
            for cual in ("/node_modules", "/web/dist", "/src", "/dist/../src", "/d?st", ""):
                ruta = fw(repo) + cual
                ruta = ruta.replace("/", "\\") if "\\" in forma else ruta
                for comando, herramienta in (("rm -rf '%s'", "Bash"), ("Remove-Item -Recurse -Force '%s'", "PowerShell")):
                    normal, larga = (G.analizar(comando % r, str(otra), ENTORNO, None, herramienta)[0] for r in (ruta, forma % ruta))
                    assert larga == normal, (comando % (forma % ruta), normal, larga)
                    vistas.add((herramienta, cual, normal))
        assert {("Bash", "/node_modules", None), ("PowerShell", "/web/dist", None), ("Bash", "/src", "block"), ("PowerShell", "/src", "block")} <= vistas, vistas


def test_borrar_con_una_barra_al_final_un_enlace_a_otra_carpeta_bloquea():
    with carpeta() as base:
        repo, fuera = repo_con_regenerables(base), base / "trabajo"
        fuera.mkdir()
        enlace = repo / "api" / "dist"
        if NT:
            subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(fuera)], capture_output=True, check=True)
        else:
            enlace.symlink_to(fuera, target_is_directory=True)
        try:
            for comando, esperado in (("rm -rf api/dist", None), ("rm -rf api/dist/", "block"), ("rm -rf api/dist//", "block"), ("rm -rf dist/", None)):
                assert G.analizar(comando, str(repo), ENTORNO, None, "Bash")[0] == esperado, comando
        finally:
            (os.rmdir if NT else os.unlink)(enlace)


def test_borrar_lo_que_git_no_ignora_o_no_es_regenerable_sigue_bloqueando():
    with carpeta() as base:
        repo, otra = repo_con_regenerables(base), base / "inst"
        otra.mkdir()
        bloquean = ("rm -rf src/build", "rm -rf tests/bin", "rm -rf notas", "rm -rf src", "rm -rf .", "rm -rf dist src", "rm -rf dist/../src",
                    "rm -rf node_modules/../src/build", "rm -rf */dist", "rm -rf web/*/build", "rm -rf $CARPETA/dist", "rm -rf ~/dist/../src",
                    "rm -rf {dist,src}", "rm -rf pagina/dist", "rm -rf dist/*", "rm -rf node_modules/x", "rm -rf node_modules coverage",
                    "rm -rf /usr/bin", "rm -rf /bin", "rm -rf /no/existe/dist", "docker exec app sh -c 'rm -rf /var/www/build'",
                    "mv src build && rm -rf build", "(cd web && npm ci) && cd api && rm -rf build", "cd web && ls && cd ../api && rm -rf build",
                    "(cd web && ls); rm -rf target", "(cd web && npm run build) && cd src && rm -rf build", "cd /no/existe && rm -rf dist", "docker exec app sh -c 'cd /var/no-existe && rm -rf dist'",
                    "rm -rf Viejo/Bin", "rm -rf out", "cd src && rm -rf build", "cd $DONDE && rm -rf dist", "rm -rf dist; rm -rf src",
                    "ls | xargs rm -rf dist src", "rm -rf ../app", "rm -rf .git", "rm -rf dist/ /", "rm -rf mi_node_modules src")
        for comando in bloquean + (("rm -rf Viejo/bin",) if PLIEGA else ()):
            assert G.analizar(comando, str(repo), ENTORNO, None, "Bash")[0] == "block", comando
        assert G.analizar("rm -rf src\\build", str(repo), ENTORNO, None, "Bash")[0] == "block"
        assert G.analizar("rm -rf node_modules", None, ENTORNO, None, "Bash")[0] == "block", "sin saber la carpeta, como antes"
        assert G.analizar("rm -rf %s/web" % fw(repo), str(otra), ENTORNO, None, "Bash")[0] == "block"
        for comando, esperado in (("D=%s; cd $D; rm -rf dist", None), ("D=%s; for D in /otro; do cd $D; rm -rf dist; done", "block"),
                                  ("D=%s; read D < lista; cd $D; rm -rf dist", "block")):
            assert G.analizar(comando % fw(repo), str(otra), ENTORNO, None, "Bash")[0] == esperado, comando
        (base / "suelta" / "node_modules").mkdir(parents=True)
        assert G.analizar("rm -rf node_modules", str(base / "suelta"), ENTORNO, None, "Bash")[0] == "block", "fuera de un repo de git"


DE_OTROS_ECOSISTEMAS = ("vendor", "Pods", ".terraform", ".dart_tool", "DerivedData", ".build", "_build", ".svelte-kit", "cmake-build-debug",
                        "cmake-build-release", ".cxx")


def test_lo_que_regeneran_otros_ecosistemas_se_borra_solo_si_git_lo_ignora_y_sin_un_repo_adentro():
    with carpeta() as base:
        app, ios, ajeno = base / "app", base / "ios", base / "ajeno"
        for repo, ignora in ((app, DE_OTROS_ECOSISTEMAS + ("out", "Build")), (ios, ()), (ajeno, DE_OTROS_ECOSISTEMAS)):
            repo.mkdir()
            (repo / ".gitignore").write_text("".join("/%s/\n" % nombre for nombre in ignora), encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=entorno_git())
            for nombre in DE_OTROS_ECOSISTEMAS + ("out",):
                (repo / nombre / "libs" / ("src" if nombre == "vendor" else ".git")).mkdir(parents=True)
                if repo == ajeno:
                    (repo / nombre / ".git").mkdir()

        def decide(comando, repo, herramienta="Bash"):
            return G.analizar(comando, str(repo), ENTORNO, None, herramienta)

        for nombre in DE_OTROS_ECOSISTEMAS:
            for comando in ("rm -rf %s", "rm -rf ./%s/"):
                assert decide(comando % nombre, app) == (None, None), (comando % nombre, decide(comando % nombre, app))
            assert decide("Remove-Item -Recurse -Force " + nombre, app, "PowerShell") == (None, None), nombre
            assert decide("rm -rf %s/libs" % nombre, app)[0] == "block", "solo la carpeta misma"
            resultado, motivo = decide("rm -rf " + nombre, ios)
            assert resultado == "block" and "git no ignora `%s`" % nombre in G._mensaje(motivo, ""), (nombre, motivo)
            resultado, motivo = decide("rm -rf " + nombre, ajeno)
            assert resultado == "block" and "hay un repo de git dentro de `%s`" % nombre in G._mensaje(motivo, ""), (nombre, motivo)
        assert decide("rm -rf out", app)[0] == "block", "out es ambiguo"
        for adentro in ("suyo", "acme/lib"):
            (app / "vendor" / adentro / ".git").mkdir(parents=True)
            resultado, motivo = decide("rm -rf vendor", app)
            assert resultado == "block" and "hay un repo de git dentro de `vendor`" in G._mensaje(motivo, ""), ("un paquete bajado como repo, donde se trabaja", adentro)
            _borrar(app / "vendor" / adentro.partition("/")[0])
        assert decide("rm -rf vendor", app) == (None, None), "control: sin esos repos, pasa"
        (app / "Build").mkdir()
        assert decide("rm -rf Build", app)[0] == "block", "Build, con mayúscula, no es de las que se regeneran"
        for comando in ("rm -rf pods", "rm -rf PODS", "rm -rf deriveddata", "rm -rf Vendor"):
            assert decide(comando, app)[0] == "block", "el nombre va como en el disco: " + comando
        _borrar(app / "Pods")
        assert decide("rm -rf Pods", app) == (None, None), "si no está, alcanza con que git la ignore"
        (app / "pods").mkdir()
        (app / "pods" / "mio.txt").write_text("x\n", encoding="utf-8")
        assert not PLIEGA or decide("rm -rf Pods", app)[0] == "block", "en el disco es otra: pods"


def test_lo_que_no_bloquea_pasa_en_silencio():
    with carpeta() as base:
        inst = instancia(base)
        for comando in ("git status", "rm -rf %s/tmp" % SCR, "git push origin main", "ls -la"):
            assert correr(evento(comando), entorno=entorno_de(inst)) == (0, "", b""), comando


MOMENTO_DE_LA_MEDICION = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")


def medicion(inst):
    return Path(inst) / ".claude" / "medicion"


def bloqueos_anotados(inst):
    ruta = medicion(inst) / "bloqueos.jsonl"
    return [json.loads(linea) for linea in ruta.read_bytes().splitlines()] if ruta.exists() else None


def test_cada_bloqueo_queda_anotado_con_su_clave_estable_el_host_y_la_sesion_sin_el_comando():
    token = "ghp_" + "a1B2" * 9
    largo = "git reset --hard HEAD~1 && echo " + "x" * 400
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst)
        empuje = "git push --force https://x:%s@github.com/o/r main" % token
        casos = [(empuje, "Bash", inst, "claude-code", "push-forzado"),
                 (empuje, "Bash", inst, "codex", "push-forzado"),
                 ("git reset --hard HEAD~1", "Bash", inst, "pi", "reset-hard"),
                 ("git clean -fd", "Bash", inst, "claude-code", "clean-f"),
                 (_r("rm -rf C:/fuera/x"), "Bash", inst, "claude-code", "rm-rf"),
                 (_r("Remove-Item -Recurse -Force C:/fuera/x"), "PowerShell", inst, "claude-code", "remove-item-recurse-force"),
                 (_r("rm -r C:/fuera/x"), "Bash", inst, "claude-code", "borrado-recursivo"),
                 ("codex --codex-run-as-apply-patch x", "Bash", inst, "claude-code", "parche-de-codex"),
                 ("bash -c 'git push -f origin main'", "Bash", inst, "claude-code", "push-forzado"),
                 ("echo x > db/a.sql", "Bash", repo, "claude-code", "escritura-de-capa"),
                 (largo, "Bash", inst, "claude-code", "reset-hard")]
        for comando, herramienta, cwd, host, _ in casos:
            payload = evento_pi(comando, cwd) if host == "pi" else evento(comando, cwd=str(cwd), herramienta=herramienta, session_id="s1")
            codigo, texto, error = correr(payload, entorno=entorno, host=host)
            if host == "claude-code":
                assert (codigo, texto) == (2, "") and error.decode("utf-8").startswith("odd-ws frenó el comando y no se "), (comando, error)
            elif host == "codex":
                assert negado_en_codex((codigo, texto, error)).startswith("odd-ws frenó el comando y no se "), (comando, texto)
            else:
                assert (codigo, error) == (0, b"") and json.loads(texto)["accion"] == "bloquear", (comando, texto)
        lineas = bloqueos_anotados(inst)
        assert [(linea["clave"], linea["host"]) for linea in lineas] == [(clave, host) for *_, host, clave in casos], lineas
        for linea, (comando, *_) in zip(lineas, casos):
            assert set(linea) == {"momento", "clave", "host", "accion", "sesion"}, linea
            assert MOMENTO_DE_LA_MEDICION.fullmatch(linea["momento"]) and linea["sesion"] == "s1", linea
            assert linea["accion"] == "bloqueo", linea
        assert token.encode("ascii") not in (medicion(inst) / "bloqueos.jsonl").read_bytes(), "el secreto no llega al disco"
        assert (medicion(inst) / ".gitignore").read_bytes() == b"*\n", "la medición queda fuera de git, como los disparos"


def test_ningun_secreto_de_un_comando_bloqueado_llega_al_registro():
    clave = "Sup3r" + "S3cr3t" + "Passw0rd"
    gitlab = "glpat-" + "AbCd" * 5
    portador = "eyJhbGciOi" + "JIUzI1NiJ9" + ".e30.firma"
    aws = "wJalrXUtnFEMI" + "K7MDENGbPxRfiCY" + "EJEMPLO"
    casos = [("git push --force https://usuario:%s@github.com/o/r.git main" % clave, "push-forzado"),
             ("git push --force https://oauth2:%s@gitlab.com/o/r.git main" % gitlab, "push-forzado"),
             ('curl -H "Authorization: Bearer %s" https://api.example.com && git reset --hard' % portador, "reset-hard"),
             ("AWS_SECRET_ACCESS_KEY=%s git clean -fd" % aws, "clean-f"),
             ("PGPASSWORD=%s git reset --hard" % clave, "reset-hard")]
    with carpeta() as base:
        inst, _ = instancia_con_capa(base)
        entorno = entorno_de(inst)
        for comando, _ in casos:
            codigo, texto, error = correr(evento(comando, cwd=str(inst), session_id="s1"), entorno=entorno)
            assert (codigo, texto) == (2, "") and error.decode("utf-8").startswith("odd-ws frenó el comando y no se "), (comando, error)
        assert [linea["clave"] for linea in bloqueos_anotados(inst)] == [c for _, c in casos], bloqueos_anotados(inst)
        crudo = (medicion(inst) / "bloqueos.jsonl").read_bytes()
        for secreto in (clave, gitlab, portador, aws):
            assert secreto.encode("ascii") not in crudo, (secreto, crudo)


def _foto_de(raiz):
    foto = {}
    for carpeta_actual, carpetas, archivos in os.walk(raiz):
        carpetas[:] = [c for c in carpetas if c != ".git"]
        for nombre in archivos:
            ruta = Path(carpeta_actual) / nombre
            foto[ruta.relative_to(raiz).as_posix()] = ruta.read_bytes()
    return foto


def test_un_comando_bloqueado_solo_toca_la_medicion_de_la_instancia():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst)
        antes_inst, antes_repo = _foto_de(inst), _foto_de(repo)
        codigo, _, _ = correr(evento("git reset --hard HEAD~1", cwd=str(inst), session_id="s1"), entorno=entorno)
        assert codigo == 2
        despues = _foto_de(inst)
        cambiados = {ruta for ruta in set(antes_inst) | set(despues) if antes_inst.get(ruta) != despues.get(ruta)}
        assert cambiados == {".claude/medicion/.gitignore", ".claude/medicion/bloqueos.jsonl"}, cambiados
        assert _foto_de(repo) == antes_repo


def test_la_clave_es_la_misma_en_otras_formas_del_comando():
    casos = [("bash -c 'git reset --hard'", "Bash", "reset-hard"),
             ("git reset --hard", "PowerShell", "reset-hard"),
             ("git -c alias.x='reset --hard' x", "Bash", "reset-hard"),
             (_r('sh -c "rm -rf C:/fuera/x"'), "Bash", "rm-rf")]
    with carpeta() as base:
        inst, _ = instancia_con_capa(base)
        entorno = entorno_de(inst)
        for comando, herramienta, _ in casos:
            codigo, _, error = correr(evento(comando, cwd=str(inst), herramienta=herramienta, session_id="s1"), entorno=entorno)
            assert codigo == 2, (comando, error)
        assert [linea["clave"] for linea in bloqueos_anotados(inst)] == [c for *_, c in casos], bloqueos_anotados(inst)


def test_el_registro_de_bloqueos_rota_al_tope_como_el_de_los_disparos():
    from odd_ws import disparos
    with carpeta() as base:
        inst, _ = instancia_con_capa(base)
        entorno = entorno_de(inst)
        medicion(inst).mkdir(parents=True)
        viejo = b"x" * disparos.TOPE_BYTES
        (medicion(inst) / "bloqueos.jsonl").write_bytes(viejo)
        assert correr(evento("git reset --hard", cwd=str(inst), session_id="s1"), entorno=entorno)[0] == 2
        assert (medicion(inst) / "bloqueos.1.jsonl").read_bytes() == viejo
        assert [linea["clave"] for linea in bloqueos_anotados(inst)] == ["reset-hard"]


def test_cada_bloqueo_de_los_casos_del_origen_sale_con_la_clave_de_su_regla():
    with mundo() as m:
        tabla, prot = valores(m.equipo), m.protegidos()
        claves = {}
        for nombre, comando, cwd, _ in CASOS:
            resultado, motivo = G.analizar(_r(comando, tabla), _cwd(cwd, tabla), ENTORNO, prot)
            if resultado == "block":
                claves[nombre] = str(motivo)
    assert len(claves) >= 90 and G.CLAVE_SIN_REGLA not in claves.values(), sorted(n for n, c in claves.items() if c == G.CLAVE_SIN_REGLA)
    assert {"push-forzado", "reset-hard", "clean-f", "rm-rf", "borrado-recursivo"} <= set(claves.values()) <= {
        *G.MENSAJES, "rm-rf", "remove-item-recurse-force", "borrado-recursivo"}, set(claves.values())


LANZADOR = AQUI / "odd-python"
RENGLON_DE_LA_LISTA = re.compile(r"(?m)^ +\*.*\) ;;\n")
SOLO_ESCRIBE = {"parche-de-codex"}
NO_LO_VE_EL_LANZADOR = {
    "git reset con --hard en una variable": "la opción está en una variable, y sh compara el texto sin calcular su valor",
    "rm con -rf en una variable": "la opción está en una variable, y sh compara el texto sin calcular su valor",
    "rm con comillas en medio de la palabra": "sh compara el texto sin quitarle las comillas",
    "rm con -rf entre comillas simples": "sh compara el texto sin quitarle las comillas",
    "rm -dfvr": "la r va después de tres opciones más, y la lista mira hasta dos",
}
CORRIENTES = ("ls -la", "git status", "git diff --stat && git log --oneline -5", 'git commit -m "fix: arregla el borrado del carrito"', "git clean -n", "git reset HEAD~1",
              "npm run format", "npm run clean", "cp -r src copia", "mkdir -p a/b", "rm archivo.txt", "rm -f archivo.txt", "rm mi-regla.txt", "rmdir vacia",
              "grep -rf patrones.txt src", "docker run --rm -it node", "Remove-Item archivo.txt -Force", "Get-ChildItem -Recurse src | Select-Object Name",
              "del archivo.txt", "python tools/suites.py plugin/scripts/x.tests.py")


def lo_que_ve_el_lanzador(comandos, *listas):
    entradas = [{"tool_name": "Bash", "tool_input": datos, "tool_use_id": "toolu_1"} for comando in comandos
                for datos in ({"command": comando}, {"command": comando, "description": "x"}, {"description": "x", "command": comando})]
    guion = ""
    with carpeta() as base:
        (base / "entradas").write_bytes("".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n" for e in entradas).encode("utf-8"))
        for n, lista in enumerate(listas):
            (base / ("lista-%d" % n)).write_bytes(lista.encode("ascii"))
            guion += (". ./lista-%d\nwhile IFS= read -r entrada; do if odd_irreversible; then printf 1; else printf 0; fi; done < entradas\necho\n" % n)
        (base / "guion.sh").write_bytes(guion.encode("ascii"))
        sh = shutil.which("sh") or str(Path(shutil.which("git")).resolve().parents[1] / "bin" / "sh.exe")
        r = subprocess.run([sh, "guion.sh"], cwd=base, capture_output=True, timeout=ESPERA_DEL_PROCESO)
    assert (r.returncode, r.stderr) == (0, b""), (r.returncode, r.stderr[:2000])
    vistos = [[visto == "1" for visto in linea] for linea in r.stdout.decode("ascii").splitlines()]
    assert [len(linea) for linea in vistos] == [len(entradas)] * len(listas), vistos
    por_forma = [list(zip(linea[0::3], linea[1::3], linea[2::3])) for linea in vistos]
    distintos = [comando for linea in por_forma for comando, formas in zip(comandos, linea) if len(set(formas)) > 1]
    assert distintos == [], "solo, con la descripción después y con ella antes, el lanzador ve lo mismo: %s" % distintos[:5]
    return [[formas[0] for formas in linea] for linea in por_forma]


def clases_del_guard():
    funciones = [G._capa_1, *(getattr(G, nombre) for nombre in G._capa_1.__code__.co_names if hasattr(getattr(G, nombre, None), "__code__"))]
    valores_ = [getattr(G, nombre, None) for funcion in funciones for nombre in funcion.__code__.co_names]
    return {valor for valor in valores_ if isinstance(valor, str) and re.fullmatch("[a-z0-9-]+", valor)}


def test_los_mismos_casos_pasan_por_el_guard_y_por_la_lista_del_lanzador():
    tabla, frenados = valores(EQUIPO_SINTETICO), {}
    for nombre, comando, cwd, _ in CASOS:
        for herramienta in ("Bash", "PowerShell"):
            resultado, motivo = G.analizar(_r(comando, tabla), _cwd(cwd, tabla), ENTORNO, None, herramienta)
            if resultado == "block" and motivo not in SOLO_ESCRIBE:
                frenados[nombre] = (_r(comando, tabla), str(motivo))
    clases = clases_del_guard() - SOLO_ESCRIBE
    assert {"push-forzado", "reset-hard", "clean-f", "rm-rf", "remove-item-recurse-force", "borrado-recursivo"} <= clases, clases
    assert clases == {motivo for _, motivo in frenados.values()}, "una clase del guard sin un caso en CASOS: %s" % (clases - {m for _, m in frenados.values()})
    texto = LANZADOR.read_text(encoding="ascii")
    renglones = [m.group(0) for m in RENGLON_DE_LA_LISTA.finditer(texto, texto.index("odd_irreversible() {"))]
    assert renglones and all(texto.count(renglon) == 1 for renglon in renglones), renglones
    comandos = [comando for comando, _ in frenados.values()] + list(CORRIENTES)
    entera, *sin_uno = lo_que_ve_el_lanzador(comandos, texto, *(texto.replace(renglon, "") for renglon in renglones))
    perdidos = {nombre for nombre, visto in zip(frenados, entera) if not visto}
    assert perdidos == set(NO_LO_VE_EL_LANZADOR), "el guard los frena y la lista del lanzador no los ve: %s; ya los ve, o ya no son un caso: %s" % (
        perdidos - set(NO_LO_VE_EL_LANZADOR), set(NO_LO_VE_EL_LANZADOR) - perdidos)
    preguntan = [comando for comando, visto in zip(CORRIENTES, entera[len(frenados):]) if visto]
    assert preguntan == [], "el lanzador pregunta por comandos corrientes: %s" % preguntan
    sin_caso = [renglon for renglon, vistos in zip(renglones, sin_uno) if vistos == entera]
    assert sin_caso == [], "un renglón del lanzador sin un caso que solo él vea:\n" + "".join(sin_caso)


def test_la_lista_del_lanzador_reconoce_los_borrados_de_powershell():
    ordenes = ("Remove-Item", "ri", "rd", "rmdir", "del", "erase", "rm")
    recursivas = ["-Recurse"[:largo] for largo in range(2, 9)]
    comandos = ["%s%s" % (antes, forma % (orden, opcion)) for orden, opcion, antes, forma in itertools.product(
        ordenes, recursivas, ("", "cd C:\\nueva\r\n", "if ($x) {\n\t"), ("%s %s -Force C:\\fuera\\x", "%s -Force C:\\fuera\\x %s"))]
    comandos += ["%s C:\\fuera\\x %s | %s -Force" % datos for datos in itertools.product(("Get-ChildItem", "gci", "ls", "dir"), recursivas, ordenes)]
    comandos += [forma % (opcion, orden) for forma, opcion, orden in itertools.product(
        ("gci C:\\fuera\\x %s | %s", "gci C:\\fuera\\x %s | %s; echo listo", "(gci C:\\fuera\\x %s |%s)", "gci C:\\fuera\\x %s|%s -Force",
         "& {gci C:\\fuera\\x %s|%s}", "gci C:\\fuera\\x %s | %s|Out-Null", "gci C:\\fuera\\x %s|%s>$null"), recursivas, ordenes)]
    comandos += [comando.upper() for comando in comandos] + [comando.lower() for comando in comandos]
    pasan = [comando for comando in comandos if en_powershell(comando)[0] != "block"]
    assert pasan == [], "control: el guard los frena todos: %s" % pasan[:5]
    [vistos] = lo_que_ve_el_lanzador(comandos, LANZADOR.read_text(encoding="ascii"))
    callados = [comando for comando, visto in zip(comandos, vistos) if not visto]
    assert callados == [], "%d de %d no los ve el lanzador: %s" % (len(callados), len(comandos), callados[:5])


def test_lo_que_pasa_no_anota_nada_y_una_pregunta_queda_anotada_como_pregunta_sin_el_comando():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ("git status", "rm -rf %s/tmp" % SCR, "git push origin main", "ls -la"):
            assert correr(evento(comando, cwd=str(inst), session_id="s1"), entorno=entorno) == (0, "", b""), comando
        assert not medicion(inst).exists(), list(medicion(inst).iterdir())
        commit = "git -C %s commit -m mensaje-secreto" % fw(db)
        razon = _razon(correr(evento(commit, cwd=str(inst), session_id="s1"), entorno=entorno))
        assert razon.startswith("guard-comandos pregunta antes de correr el comando: git commit en el repo «db»"), razon
        lineas = bloqueos_anotados(inst)
        assert [(x["clave"], x["host"], x["accion"], x["sesion"]) for x in lineas] == [
            ("repo-de-solo-lectura", "claude-code", "pregunta", "s1")], lineas
        assert set(lineas[0]) == {"momento", "clave", "host", "accion", "sesion"} and MOMENTO_DE_LA_MEDICION.fullmatch(
            lineas[0]["momento"]), lineas
        crudo = (medicion(inst) / "bloqueos.jsonl").read_bytes()
        assert b"mensaje-secreto" not in crudo and b"commit" not in crudo, crudo


EN_LOS_TRES = (("claude-code", "pregunta"), ("codex", "bloqueo"), ("pi", "bloqueo"))


def claves_anotadas(inst):
    return [(x["clave"], x["host"], x["accion"]) for x in bloqueos_anotados(inst) or []]


def por_el_despachador(payload, entorno, host, cwd):
    proceso = {k: v for k, v in dict(os.environ, **entorno).items() if k != "PYTHONDONTWRITEBYTECODE"}
    r = subprocess.run([sys.executable, str(AQUI / "despachar.py"), "--plazo", str(PLAZO_HOLGADO), "writer_guard", "guard_comandos",
                        "--host", host], input=json.dumps(payload).encode("utf-8"), capture_output=True, env=proceso, cwd=str(cwd),
                       timeout=ESPERA_DEL_PROCESO)
    return r.returncode, r.stdout.decode("utf-8"), r.stderr


def test_cada_pregunta_anota_lo_que_hizo_el_host_por_el_despachador_de_los_tres_hosts():
    with carpeta() as base:
        inst, _, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        comando = "git -C %s commit -m mensaje-secreto" % fw(db)
        con_pantalla = evento_pi(comando, inst)
        con_pantalla["ctx"]["hasUI"] = True
        casos = (("claude-code", evento(comando, cwd=str(inst), session_id="s1"), "pregunta"),
                 ("codex", evento(comando, cwd=str(inst), session_id="s1"), "bloqueo"),
                 ("pi", evento_pi(comando, inst), "bloqueo"),
                 ("pi", con_pantalla, "pregunta"))
        claude, codex, pi_sin_pantalla, pi_con_pantalla = [por_el_despachador(e, entorno, host, base) for host, e, _ in casos]
        motivo = _pregunta(claude)
        assert motivo and motivo.startswith("guard-comandos pregunta antes de correr el comando: git commit en el repo «db»"), claude
        assert negado_en_codex(codex) == motivo + NOTA_CODEX, codex
        assert (pi_sin_pantalla[0], pi_sin_pantalla[2]) == (0, b"") and json.loads(pi_sin_pantalla[1]) == {
            "accion": "bloquear", "texto": motivo + NOTA_PI}, pi_sin_pantalla
        assert (pi_con_pantalla[0], pi_con_pantalla[2]) == (0, b"") and json.loads(pi_con_pantalla[1]) == {
            "accion": "preguntar", "texto": motivo}, pi_con_pantalla
        lineas = bloqueos_anotados(inst)
        assert [(x["clave"], x["host"], x["accion"], x["sesion"]) for x in lineas] == [
            ("repo-de-solo-lectura", host, accion, "s1") for host, _, accion in casos], lineas
        assert b"mensaje-secreto" not in (medicion(inst) / "bloqueos.jsonl").read_bytes()


def test_cada_camino_que_pregunta_anota_su_clave_estable_en_los_tres_hosts():
    with carpeta() as base:
        inst, _, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        assert gh_pregunta("gh pr create --fill", db, entorno)
        assert _pregunta(correr(revisor("curl -s https://example.invalid/x", inst), entorno=entorno))
        assert sorted(claves_anotadas(inst)) == sorted(
            [("gh-en-repo-de-solo-lectura", h, a) for h, a in EN_LOS_TRES] + [("red-de-un-subagente", "claude-code", "pregunta")]), (
            claves_anotadas(inst))
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        assert u.pregunta("git commit -m x")
        assert u.pregunta("git commit -m x", plazo=-1)
        guards_propios(u, {"id": "DOC-01", "nombre": "(^|/)google-services\\.json$", "mensaje": SERVICIOS})
        u.escribir({".env": "TOKEN=abc\n", "google-services.json": "{}\n"})
        assert u.pregunta("git add -A")
        assert claves_anotadas(u.inst) == ([("commit-fuera-del-recibo", h, a) for h, a in EN_LOS_TRES]
                                           + [("recibo-sin-comprobar", h, a) for h, a in EN_LOS_TRES]
                                           + [(c, h, a) for h, a in EN_LOS_TRES for c in ("secreto-en-el-repo", "guard-DOC-01")]), (
            claves_anotadas(u.inst))
        crudo = (u.inst / ".claude" / "medicion" / "bloqueos.jsonl").read_bytes()
        for parte in (b"google-services", SERVICIOS.encode("utf-8"), b".env", b"TOKEN"):
            assert parte not in crudo, (parte, crudo)
    with unidad(con_recibo=False) as u:
        guards_propios(u, crudo="{no es json")
        u.escribir({"b.sql": "x\n"})
        assert u.pregunta("git add -A")
        assert claves_anotadas(u.inst) == [("guards-rotos", h, a) for h, a in EN_LOS_TRES], claves_anotadas(u.inst)


def test_en_macos_un_secreto_se_ve_aunque_la_ruta_vaya_con_otras_mayusculas():
    if sys.platform != "darwin":
        print("      (sin otras mayúsculas fuera de macOS: prueba omitida)")
        return
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "claves/.env": "TOKEN=abc\n"})
        otra = u.app.parent / "APP"
        esperado = {"git add .env": ".env", "git add .": ".env", "git add CLAVES/.env": "claves/.env", 'git add "%s"' % (otra / ".env"): ".env"}
        for cwd in (u.app, otra):
            for comando, archivo in esperado.items():
                motivo = u.pregunta_en_claude(comando, cwd=cwd)
                assert motivo and archivo in motivo, (comando, str(cwd), motivo)


def test_con_el_plazo_vencido_o_una_falla_interna_la_pregunta_tambien_queda_anotada():
    def revienta(*_a, **_k):
        raise RuntimeError("falla sembrada")

    original = G._escritura_de_capa
    with mundo() as m:
        assert _razon(correr(evento("git status", cwd=str(m.base)), entorno=entorno_de(m.inst), plazo=-1))
        G._escritura_de_capa = revienta
        try:
            assert _razon(correr(evento("git status", cwd=str(m.base)), entorno=entorno_de(m.inst)))
        finally:
            G._escritura_de_capa = original
        assert claves_anotadas(m.inst) == [("repo-de-solo-lectura", "claude-code", "pregunta")] * 2, claves_anotadas(m.inst)
    with carpeta() as base:
        inst = instancia(base)
        comando = "curl -s https://example.invalid/x"
        assert _pregunta(correr(revisor(comando, inst), entorno=entorno_de(inst), plazo=-1))
        G._escritura_de_capa = revienta
        try:
            assert negado_en_codex(correr(revisor(comando, inst), entorno=entorno_de(inst), host="codex"))
        finally:
            G._escritura_de_capa = original
        assert claves_anotadas(inst) == [("red-de-un-subagente", "claude-code", "pregunta"), ("red-de-un-subagente", "codex", "bloqueo")], (
            claves_anotadas(inst))


def test_sin_poder_escribir_la_medicion_el_bloqueo_sale_igual_y_la_falla_queda_anotada_sin_el_comando():
    with carpeta() as base:
        salidas = {}
        for nombre in ("sana", "rota"):
            (base / nombre).mkdir()
            inst = instancia(base / nombre)
            if nombre == "rota":
                (inst / ".claude").mkdir()
                (inst / ".claude" / "medicion").write_bytes(b"no es una carpeta")
            eventos = [evento(comando, session_id="s1") for comando in ("git push --force origin rama-secreta", "git status")]
            eventos.append(dict(revisor("curl -s https://example.invalid/ruta-secreta", inst), session_id="s1"))
            salidas[nombre] = [correr(e, entorno=entorno_de(inst), host=host) for e in eventos for host in ("claude-code", "codex")]
        assert salidas["rota"] == salidas["sana"], salidas
        assert [salida[0] for salida in salidas["rota"]] == [2, 0, 0, 0, 0, 0], salidas["rota"]
        assert _pregunta(salidas["rota"][4]) and negado_en_codex(salidas["rota"][5]), "control: el subagente pregunta"
        rota = base / "rota" / "inst"
        assert (medicion(rota)).read_bytes() == b"no es una carpeta"
        crudo = (rota / ".claude" / "estado" / "fallas-de-hooks.jsonl").read_bytes()
        for parte in (b"rama-secreta", b"push", b"ruta-secreta", b"curl"):
            assert parte not in crudo, (parte, crudo)
        anotadas = [(a["hook"], a["evento"], a["sesion"]) for a in map(json.loads, crudo.splitlines())]
        assert anotadas == [("guard_comandos", "PreToolUse", "s1")] * 4, anotadas
        assert [x["accion"] for x in bloqueos_anotados(base / "sana" / "inst")] == ["bloqueo", "bloqueo", "pregunta", "bloqueo"]
        assert not (base / "sana" / "inst" / ".claude" / "estado").exists(), "con la medición sana no anota ninguna falla"


def test_una_entrada_rota_o_ajena_calla():
    with carpeta() as base:
        inst = instancia(base)
        e = entorno_de(inst)
        for malo in (b"no es json", b"", b"[]", {"tool_input": "git push --force"}, {"tool_input": {"command": "  "}},
                     {"tool_input": {"command": 7}}, evento("git push --force", hook_event_name="PostToolUse")):
            assert correr(malo, entorno=e) == (0, "", b""), malo
        crudo = json.dumps(evento("git push --force origin main")).encode("utf-8")
        assert correr(crudo, entorno=e)[0] == 2
        assert correr(b"\xef\xbb\xbf" + crudo, entorno=e)[0] == 2


def test_sin_hook_event_name_o_con_cualquier_herramienta_el_comando_se_analiza():
    with carpeta() as base:
        e = entorno_de(instancia(base))
        empuje = evento("git push --force origin main")
        esperado = correr(empuje, entorno=e)
        assert esperado[0] == 2, "control positivo"
        sin_nombre = {k: v for k, v in empuje.items() if k != "hook_event_name"}
        assert correr(sin_nombre, entorno=e) == esperado, "sin hook_event_name cuenta como PreToolUse"
        assert correr(json.dumps(sin_nombre).encode("utf-8"), entorno=e) == esperado
        assert correr(dict(sin_nombre, hook_event_name=None), entorno=e) == (0, "", b""), "solo cuenta la clave ausente"
        for herramienta in ("Edit", "Grep", None, 7):
            assert correr(evento("git push --force origin main", herramienta=herramienta), entorno=e) == esperado, herramienta
        assert correr({k: v for k, v in empuje.items() if k != "tool_name"}, entorno=e) == esperado


def test_con_el_plazo_vencido_bloquea_por_las_palabras_y_el_limite_no_queda_para_la_siguiente():
    with carpeta() as base:
        inst = instancia(base)
        assert correr(evento("git push origin main"), entorno=entorno_de(inst), plazo=-1) == (0, "", b"")
        for comando, clave in (("git push -f origin main", "push-forzado"), ("git reset --hard", "reset-hard"), ("git clean -fd", "clean-f"),
                               ("rm -rf x", "rm-rf"), ("rm -r x", "borrado-recursivo"), ("Remove-Item x -Recurse", "remove-item-recurse-force")):
            assert correr(evento(comando), entorno=entorno_de(inst), plazo=-1)[0] == 2, comando
            assert bloqueos_anotados(inst)[-1]["clave"] == clave, comando
        assert G.analizar("git push --force origin main", None, ENTORNO)[0] == "block"
        assert correr(evento("git push --force origin main"), entorno=entorno_de(inst), plazo=PLAZO_HOLGADO)[0] == 2


@contextlib.contextmanager
def en_sistema(nombre, uid=501):
    from odd_ws import comun, rutas
    previo = rutas.PLATAFORMA, comun._uid
    rutas.PLATAFORMA, comun._uid = nombre, (lambda: uid)
    try:
        yield
    finally:
        rutas.PLATAFORMA, comun._uid = previo


def test_el_scratch_sale_del_temporal_del_entorno():
    if not NT:
        en_tmpdir, en_tmp = ("rm -rf %s/claude-%d/x" % (base, os.getuid()) for base in ("/datos/beto/tmp", "/tmp"))
        propio = {"TMPDIR": "/datos/beto/tmp"}
        if sys.platform == "darwin":
            assert decision(en_tmp, propio) is None, "en macOS el scratch vive en /tmp aunque haya TMPDIR"
            assert decision(en_tmpdir, propio) == "block"
        else:
            assert decision(en_tmpdir, propio) is None
            assert decision(en_tmp, propio) == "block"
        assert decision(en_tmp, {}) is None
        return
    otro = {"TEMP": "C:\\Users\\beto\\AppData\\Local\\Temp", "SYSTEMROOT": "C:\\Windows"}
    assert decision("rm -rf C:/Users/beto/AppData/Local/Temp/claude/x", otro) is None
    assert decision("rm -rf C:/Users/ana/AppData/Local/Temp/claude/x", otro) == "block"
    solo_tmp = {"TMP": "C:\\Users\\beto\\AppData\\Local\\Temp", "SYSTEMROOT": "C:\\Windows"}
    assert decision("rm -rf C:/Users/beto/AppData/Local/Temp/claude/x", solo_tmp) is None
    assert decision("rm -rf C:/Users/beto/AppData/Local/Temp/claude/x", {"temp": "C:\\Users\\beto\\AppData\\Local\\Temp"}) is None
    sistema = {"SYSTEMROOT": "C:\\Windows"}
    assert decision("rm -rf C:/Windows/temp/claude/x", sistema) is None
    assert decision("rm -rf C:/Windows/temp/claude/x", {}) == "block"


def test_en_posix_el_scratch_es_el_de_claude_code_y_una_barra_no_es_una_unidad():
    with en_sistema("linux", uid=1000):
        assert decision("rm -rf /datos/tmp/claude-1000/x", {"TMPDIR": "/datos/tmp"}) is None
        assert decision("rm -rf /tmp/claude-1000/x", {"TMPDIR": "/datos/tmp"}) == "block"
        assert decision("rm -rf /tmp/claude-1000/x", {}) is None
        assert decision("Remove-Item -Recurse -Force \\tmp\\claude-1000\\x", {}) is None
        assert decision("rm -rf ~/claude-1000/x", {"HOME": "/tmp"}) is None
        for otro in ("/tmp/claude-1001/x", "/tmp/claude/x", "/tmp/claude-1000", "/tmp/claude-1000/x/..", "tmp/claude-1000/x"):
            assert decision("rm -rf " + otro, {}) == "block", otro
        assert decision("rm -rf /c/t/claude-1000/x", {"TMPDIR": "c:/t"}) == "block", "en POSIX, /c/ no es la unidad C:"
        assert decision("rm -rf /datos/tmp/claude-10000/x", {"TMPDIR": "/datos/tmp"}) == "block", "un hermano con el mismo prefijo"
    with en_sistema("darwin", uid=501):
        assert decision("rm -rf /tmp/claude-501/x", {"TMPDIR": "/var/folders/x/T/"}) is None
        assert decision("rm -rf /var/folders/x/T/claude-501/x", {"TMPDIR": "/var/folders/x/T/"}) == "block"


def test_en_posix_una_barra_invertida_de_bash_no_cuenta_como_scratch():
    for sistema, uid in (("linux", 1000), ("darwin", 501)):
        raiz = "/tmp/claude-%d" % uid
        with en_sistema(sistema, uid=uid):
            for destino in (raiz + "/.\\./.\\./fuera/x", raiz + "/.\\./.\\./fuera"):
                for comando in ("rm -rf ", "rm -r "):
                    assert decision(comando + destino, {}) == "block", "bash lee .\\. como ..: %s %s" % (sistema, comando + destino)
            assert decision("Remove-Item -Recurse -Force %s\\x" % bw(raiz), {}) is None, "en un cmdlet de PowerShell la barra separa"
            assert G.analizar("rm -rf %s/x\\y" % raiz, None, {}, None, "PowerShell")[0] is None, "PowerShell no escapa con la barra"


def test_en_bash_una_barra_invertida_sin_comillas_no_cuenta_como_scratch_tampoco_en_windows():
    for destino in (SCR + "/.\\./.\\./fuera/x", SCR + "/.\\./.\\./fuera", bw(SCR) + "\\x"):
        for comando in ("rm -rf ", "rm -r ", "rm -r -Path "):
            for herramienta in (None, "Bash"):
                resultado = G.analizar(comando + destino, None, ENTORNO, None, herramienta)[0]
                assert resultado == "block", "bash lee \\. como . y C:\\x como C:x: %s (%s)" % (comando + destino, herramienta)
    for comando in ("rm -rf %s/.\\./.\\./x" % SCR, "Remove-Item -Recurse -Force %s/.\\./.\\./x" % SCR):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell")[0] is None, "en PowerShell la barra separa: %s" % comando


def test_en_windows_la_barra_invertida_de_bash_entre_comillas_sigue_separando():
    esperado = None if NT else "block"
    for destino in ('"%s\\x"' % bw(SCR), "'%s\\x'" % bw(SCR), '"%s/.\\./.\\./x"' % SCR, '"%s\\\\x"' % bw(SCR)):
        for herramienta in (None, "Bash"):
            resultado = G.analizar("rm -rf " + destino, None, ENTORNO, None, herramienta)[0]
            assert resultado == esperado, "entre comillas bash deja la barra literal: %s (%s): %s" % (destino, herramienta, resultado)


def test_los_borrados_dentro_del_scratch_con_barras_normales_siguen_pasando():
    for destino in (SCR + "/tmp", '"%s/tmp dir"' % SCR, "'%s/tmp'" % SCR, SCR + "/x/../y", "%s/a %s/b" % (SCR, SCR)):
        for comando in ("rm -rf ", "rm -r "):
            for herramienta in (None, "Bash", "PowerShell"):
                assert G.analizar(comando + destino, None, ENTORNO, None, herramienta)[0] is None, (comando + destino, herramienta)


def test_en_posix_un_enlace_del_scratch_seguido_de_dos_puntos_no_se_lee_como_texto():
    if NT:
        print("      (en Windows la ruta se normaliza antes de resolver los enlaces: lo prueba el CI de POSIX)")
        return
    with carpeta() as base:
        repo = base / "repo"
        (repo / "sub").mkdir(parents=True)
        uid = 900000000 + os.getpid()
        for sistema, temporal, entorno in (("linux", base / "tmp", {"TMPDIR": str(base / "tmp")}), ("darwin", Path("/tmp"), {})):
            scratch = temporal / ("claude-%d" % uid)
            try:
                scratch.mkdir(parents=True)
            except FileExistsError:
                print("      (%s ya existe: se omite %s)" % (scratch, sistema))
                continue
            enlace = scratch / "jdb"
            try:
                os.symlink(repo / "sub", enlace, target_is_directory=True)
                with en_sistema(sistema, uid=uid):
                    for comando in ("rm -rf %s/jdb/../x", "rm -r %s/jdb/../x", "Remove-Item -Recurse -Force %s/jdb/../x"):
                        assert decision(comando % fw(scratch), entorno) == "block", (sistema, comando)
                    assert decision("rm -rf %s/x/../y" % fw(scratch), entorno) is None, "sin enlace, x/../y sigue en el scratch"
            finally:
                if enlace.is_symlink():
                    os.unlink(enlace)
                os.rmdir(scratch)


@contextlib.contextmanager
def posix_emulado(enlaces, carpetas, plataforma="linux"):
    import posixpath
    from odd_ws import comun, rutas

    def real(ruta, saltos=0):
        if saltos > 40:
            raise OSError("demasiados enlaces: %s" % ruta)
        actual = "/"
        for parte in ruta.split("/"):
            camino = posixpath.join(actual, parte)
            if parte in ("", "."):
                continue
            if parte == "..":
                actual = posixpath.dirname(actual)
            elif camino in enlaces:
                actual = real(enlaces[camino], saltos + 1)
            elif camino in carpetas:
                actual = camino
            else:
                raise FileNotFoundError(ruta)
        return actual

    def lstat(ruta):
        padre, nombre = posixpath.split(os.fspath(ruta))
        final = posixpath.join(real(padre), nombre) if nombre not in ("", ".", "..") else real(os.fspath(ruta))
        if final in enlaces:
            return os.stat_result((stat.S_IFLNK | 0o777,) + (0,) * 9)
        if final in carpetas:
            return os.stat_result((stat.S_IFDIR | 0o755,) + (0,) * 9)
        raise FileNotFoundError(ruta)

    previo = os.name, os.sep, os.path, os.lstat, os.readlink, rutas.PLATAFORMA, comun._uid
    os.name, os.sep, os.path, os.lstat, os.readlink = "posix", "/", posixpath, lstat, (lambda ruta: enlaces[os.fspath(ruta)])
    rutas.PLATAFORMA, comun._uid = plataforma, (lambda: 1000)
    try:
        yield
    finally:
        os.name, os.sep, os.path, os.lstat, os.readlink, rutas.PLATAFORMA, comun._uid = previo


SONDAS_CD_LOGICO = [
    ("cd /home/u/ws/mi_repo/out/.. && git push --force-with-lease", "block"),
    ("cd /home/u/ws/mi_repo/out/.. && git reset HEAD~1", "ask"),
    ("cd /home/u/ws/lnk/.. && git -C mi_repo push", "ask"),
    ("pushd /home/u/ws/lnk/.. && git -C mi_repo commit -m x", "ask"),
    ("git -C /home/u/ws/mi_repo/out/.. push", None),
    ("cd /opt/data/sub/.. && git push", None),
]


def test_en_posix_una_mencion_con_dos_puntos_pregunta_si_la_lectura_del_kernel_o_la_del_cd_toca_un_repo():
    enlaces = {"/home/u/ws/lnk": "/opt/data/sub", "/home/u/ws/mi_repo/out": "/opt/data/sub"}
    carpetas = {"/home", "/home/u", "/home/u/ws", "/home/u/ws/mi_repo", "/opt", "/opt/data", "/opt/data/sub"}
    fallos = []
    with posix_emulado(enlaces, carpetas):
        prot = G.Protegidos({"repos": {"mi_repo": {"path": "/home/u/ws/mi_repo", "worktrees": [], "agent_readonly": True}}})
        for comando, esperado in SONDAS_CD_LOGICO:
            resultado, motivo = G.analizar(comando, "/opt/data", {}, prot)
            if resultado != esperado:
                fallos.append("  %s: esperado %s, salio %s (%s)" % (comando, esperado, resultado, motivo))
    carpetas = {"/private", "/private/tmp", "/Users", "/Users/u", "/Users/u/ws", "/Users/u/ws/mi_repo"}
    with posix_emulado({"/tmp": "private/tmp"}, carpetas, plataforma="darwin"):
        prot = G.Protegidos({"repos": {"mi_repo": {"path": "/Users/u/ws/mi_repo", "worktrees": [], "agent_readonly": True}}})
        for comando, esperado in (("cd /tmp/.. && git -C Users/u/ws/mi_repo push", "ask"), ("cd /tmp && git push", None)):
            resultado, motivo = G.analizar(comando, "/private", {}, prot)
            if resultado != esperado:
                fallos.append("  darwin %s: esperado %s, salio %s (%s)" % (comando, esperado, resultado, motivo))
    assert not fallos, "\n" + "\n".join(fallos)


def test_en_bash_una_barra_invertida_fuera_de_las_comillas_cuenta_aunque_el_resto_vaya_entre_comillas():
    for herramienta in (None, "Bash"):
        resultado = G.analizar("rm -rf '%s/.'\\./fuera" % SCR, None, ENTORNO, None, herramienta)[0]
        assert resultado == "block", "bash lee '.'\\. como ..: %s" % resultado
        resultado = G.analizar('rm -rf "%s/.\\./.\\./fuera"' % SCR, None, ENTORNO, None, herramienta)[0]
        assert resultado == (None if NT else "block"), "entre comillas dobles la barra queda literal: %s" % resultado


SONDAS_DOS_PUNTOS = [
    ("git -C /home/u/afuera/l/.. push", "ask"),
    ("git -C /home/u/noexiste/../equipo/db push", "ask"),
    ("mkdir /home/u/n && git -C /home/u/n/../equipo/db push", "ask"),
    ("mkdir /home/u/n && git -C /home/u/n/../afuera/l push", "ask"),
    ("git -C /home/u/equipo/db/afuera/.. push", None),
    ("git -C /home/u/hecha/../equipo/db/no/.. push", "ask"),
    ("mkdir /home/u/n && cd /home/u/n/./../afuera/l/.. && git commit -m x", "ask"),
    ("git -C /home/u/hecha/../noexiste/./x status", None),
    ("cd /home/u/afuera/x/.. && git -C /home/u/afuera/x/../l push", "ask"),
]


def test_en_posix_la_capa_2_resuelve_los_dos_puntos_como_el_kernel():
    enlaces = {"/home/u/afuera/l": "/home/u/equipo/db/sub", "/home/u/equipo/db/afuera": "/srv/otra"}
    carpetas = {"/home", "/home/u", "/home/u/afuera", "/home/u/hecha", "/home/u/equipo", "/home/u/equipo/db",
                "/home/u/equipo/db/sub", "/srv", "/srv/otra"}
    fallos = []
    with posix_emulado(enlaces, carpetas):
        prot = G.Protegidos({"repos": {"db": {"path": "/home/u/equipo/db", "worktrees": [], "agent_readonly": True}}})
        for comando, esperado in SONDAS_DOS_PUNTOS:
            resultado, motivo = G.analizar(comando, "/srv/otra", {}, prot)
            if resultado != esperado:
                fallos.append("  %s: esperado %s, salio %s (%s)" % (comando, esperado, resultado, motivo))
            for token in comando.split():
                r = G.rutas.ubicar(token, None) if token.startswith("/") else None
                if r is not None and prot._canonica(r) != G.config_loader.canonica(r):
                    fallos.append("  %s: rápida %s, canonica %s" % (r, prot._canonica(r), G.config_loader.canonica(r)))
    assert not fallos, "\n" + "\n".join(fallos)


def test_en_posix_un_enlace_real_seguido_de_dos_puntos_en_la_capa_2():
    if NT:
        print("      (en Windows el .. se resuelve como texto antes de seguir el enlace: lo prueba el CI de POSIX)")
        return
    with carpeta() as base:
        repo, afuera, otra = base / "equipo" / "db", base / "afuera", base / "otra"
        for c in (repo / "sub", afuera, otra):
            c.mkdir(parents=True)
        os.symlink(repo / "sub", afuera / "l", target_is_directory=True)
        os.symlink(otra, repo / "afuera", target_is_directory=True)
        prot = G.Protegidos({"repos": {"db": {"path": str(repo), "worktrees": [], "agent_readonly": True}}})
        b = fw(base)
        for comando, esperado in (("git -C %s/afuera/l/.. push" % b, "ask"), ("git -C %s/noexiste/../equipo/db push" % b, "ask"),
                                  ("mkdir %s/n && git -C %s/n/../equipo/db push" % (b, b), "ask"),
                                  ("mkdir %s/n && git -C %s/n/../afuera/l push" % (b, b), "ask"),
                                  ("git -C %s/equipo/db/afuera/.. push" % b, "ask")):
            resultado = G.analizar(comando, str(otra), {}, prot)
            assert resultado[0] == esperado, (comando, resultado)


def test_el_scratch_de_otro_usuario_o_de_otra_unidad_bloquea():
    if not NT:
        assert decision("rm -rf %s/x" % RAIZ_SCRATCH) is None
        for otro in ("/tmp/claude-%d/x" % (os.getuid() + 1), "/tmp/claude/x", "/otra/tmp/claude-%d/x" % os.getuid()):
            assert decision("rm -rf " + otro) == "block", otro
        return
    assert decision("rm -rf C:/Users/ana/AppData/Local/Temp/claude/x") is None
    assert decision("rm -rf C:/Users/beto/AppData/Local/Temp/claude/x") == "block"
    assert decision("rm -rf D:/Users/ana/AppData/Local/Temp/claude/x") == "block"
    assert decision("rm -rf /d/Users/ana/AppData/Local/Temp/claude/x") == "block"
    assert decision("Remove-Item -Recurse -Force C:\\Users\\beto\\AppData\\Local\\Temp\\claude\\x") == "block"


def test_la_raiz_del_scratch_no_se_puede_borrar():
    for destino in (RAIZ_SCRATCH, RAIZ_SCRATCH + "/", RAIZ_SCRATCH + "/.", RAIZ_SCRATCH + "/x/..", RAIZ_SCRATCH.rsplit("/", 1)[0]):
        assert decision("rm -rf " + destino) == "block", destino
    assert decision("rm -rf %s/x/../y" % RAIZ_SCRATCH) is None


def test_la_tilde_usa_la_carpeta_del_usuario_del_entorno():
    if NT:
        casa, sufijo = ENTORNO, "AppData/Local/Temp/claude"
    else:
        casa, sufijo = {"HOME": "/tmp"}, "claude-%d" % os.getuid()
    assert decision("rm -rf ~/%s/x" % sufijo, casa) is None
    assert decision("rm -rf ~/x", casa) == "block"
    assert decision("rm -rf ~beto/%s/x" % sufijo, casa) == "block"
    sin_casa = {k: v for k, v in casa.items() if k not in ("HOME", "USERPROFILE")}
    assert decision("rm -rf ~/%s/x" % sufijo, sin_casa) == "block"
    if NT:
        assert decision("rm -rf ~/AppData/Local/Temp/claude/x", dict(ENTORNO, HOME="/c/Users/ana")) is None


def test_un_enlace_del_scratch_hacia_afuera_bloquea():
    with carpeta() as base:
        temp = base / "tmp"
        nombre = "claude" if NT else "claude-%d" % os.getuid()
        (temp / nombre / "k").mkdir(parents=True)
        fuera = base / "fuera"
        fuera.mkdir()
        enlace = temp / nombre / "j"
        if NT:
            r = subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(fuera)], capture_output=True)
            assert r.returncode == 0 and enlace.exists(), r
            entorno, sistema = {"TEMP": str(temp), "SYSTEMROOT": "C:\\Windows"}, contextlib.nullcontext()
        else:
            os.symlink(fuera, enlace, target_is_directory=True)
            entorno, sistema = {"TMPDIR": str(temp)}, en_sistema("linux", uid=os.getuid())
        with sistema:
            assert decision("rm -rf %s/k/x" % fw(temp / nombre), entorno) is None
            assert decision("rm -rf %s/j/x" % fw(temp / nombre), entorno) == "block"
            assert decision("Remove-Item -Recurse -Force %s\\j" % bw(temp / nombre), entorno) == "block"


TEMPORAL = "C:/Users/ana/AppData/Local/Temp" if NT else "/tmp"


def deciden(esperada, *comandos, entorno=ENTORNO, herramienta="Bash"):
    tabla = dict(valores(EQUIPO_SINTETICO), TMP=TEMPORAL, TMPW=bw(TEMPORAL) if NT else TEMPORAL)
    otros = [comando for comando in (_r(comando, tabla) for comando in comandos) if G.analizar(comando, None, entorno, None, herramienta)[0] != esperada]
    assert not otros, "tenían que dar %s:\n  %s" % (esperada, "\n  ".join(map(repr, otros)))


def test_la_carpeta_de_mktemp_se_borra_por_su_nombre_exacto():
    deciden(None, "rm -rf /tmp/tmp.Ab12Cd34Ef", "rm -r /tmp/tmp.Ab12Cd34Ef && echo listo", "rm -rf «TMP»/tmp.Ab12Cd34Ef", "rm -rf /tmp/tmp.Ab12Cd34Ef/*",
            'rm -rf "«TMP»/tmp.Ab12Cd34Ef/mi salida" «SCR»/x 2>/dev/null', "Remove-Item -Recurse -Force «TMP»/tmp.Ab12Cd34Ef")
    deciden(None, "Remove-Item -Recurse -Force '«TMPW»/tmp.Ab12Cd34Ef'", herramienta="PowerShell")
    deciden("block", "rm -rf /tmp", "rm -rf /tmp/", "rm -rf /tmp/*", "rm -rf /tmp/tmp.*", "rm -rf /tmp/tmp.??????????", "rm -rf /tmp/mis-notas",
            "rm -rf /tmp/tmp.Ab12Cd34E", "rm -rf /tmp/tmp.Ab12Cd34Ef0", "rm -rf /tmp/tmp.notas-2026", "rm -rf /tmp/otra/tmp.Ab12Cd34Ef",
            "rm -rf /tmp/tmp.Ab12Cd34Ef/../mis-notas", "rm -rf /tmp/tmp.Ab12Cd34Ef/../../otra", "rm -rf /tmp/tmp.Ab12Cd34Ef /tmp/mis-notas",
            "rm -rf «TMP»", "rm -rf «TMP»/*", "rm -rf «TMP»/mis-notas", "rm -rf C:/proyecto/tmp.Ab12Cd34Ef", "rm -rf tmp.Ab12Cd34Ef")
    if NT:
        deciden(None, "rm -rf /c/Users/ana/AppData/Local/Temp/tmp.Ab12Cd34Ef")
        deciden("block", "Remove-Item -Recurse /tmp/tmp.Ab12Cd34Ef", herramienta="PowerShell")
        return
    with en_sistema("darwin", uid=501):
        deciden(None, "rm -rf /var/folders/x/T/tmp.Ab12Cd34Ef", "rm -rf /tmp/tmp.Ab12Cd34Ef", entorno={"TMPDIR": "/var/folders/x/T/"})
        deciden("block", "rm -rf /var/folders/x/T/notas", entorno={"TMPDIR": "/var/folders/x/T/"})


def test_una_variable_con_una_ruta_literal_vale_lo_que_la_ruta_escrita_directa():
    deciden(None, 'S="«SCR»/x"; rm -rf "$S/out"', 'S=«SCR»/x && rm -rf "${S}" && ls', 'S=«SCR» || exit 1; rm -rf "$S/x"',
            "A=1; S='«SCR»'\nmkdir -p \"$S/a\"; rm -rf \"$S/a\" \"$S\"/b*", 'S="«SCR»"; cd C:/proyecto && rm -rf "$S/y"; ls $S 2>&1 | head',
            'S="«SCR»"; (cd C:/proyecto && npm pack); rm -rf "$S/y"', 'S=«SCR»; npm start & sleep 1; rm -rf "$S/y"', 'S=«SCR» && ls &>/dev/null && rm -rf "$S/y"',
            'S=/tmp/tmp.Ab12Cd34Ef; ls "$S" && rm -rf "$S" && echo listo', 'S="«TMP»/tmp.Ab12Cd34Ef"; rm -rf "$S/x"')


def test_una_variable_que_puede_valer_otra_cosa_sigue_bloqueando():
    vacia_o_partida = ('rm -rf "$S/x"', 'S=; rm -rf "$S/x"', 'S=""; rm -rf "$S/x"', 'rm -rf "$S/x"; S=«SCR»', "S=«SCR»; rm -rf $S/x",
                       'S="«SCR»/a b"; rm -rf $S"/x"', 'S=«SCR»; IFS=/; rm -rf $S"/x"', "S=«SCR»; rm -rf '$S/x'")
    reasignada = ('S=«SCR»; S=C:/proyecto; rm -rf "$S/x"', 'S=«SCR»; S+=/..; rm -rf "$S/x"', 'S=«SCR»; unset S; rm -rf "$S/x"',
                  'S=«SCR»; ((S=1)); rm -rf "$S/x"', 'S=«SCR»; read -r S < ruta; rm -rf "$S/x"', 'S=«SCR»; f() { S=/; }; f; rm -rf "$S/x"',
                  'S=«SCR»; f() { local S=/; rm -rf "$S/x"; }; f', 'S=«SCR»; for S in / C:/proyecto; do ls; done; rm -rf "$S"',
                  'S=«SCR»; . ./entorno.sh; rm -rf "$S/x"', 'S=«SCR»; source entorno.sh; rm -rf "$S/x"', 'S=«SCR»; eval "$X"; rm -rf "$S/x"',
                  'PWD=«SCR»; cd C:/proyecto; rm -rf "$PWD/src"', 'FUNCNAME=«SCR»; rm -rf "$FUNCNAME/x"')
    condicional = ('[ -d x ] && S=«SCR»; rm -rf "$S/x"', 'ls || S=«SCR»; rm -rf "$S/x"', 'if [ -d x ]; then S=«SCR»; fi; rm -rf "$S/x"',
                   'cd C:/proyecto && S=«SCR»; rm -rf "$S/x"', 'A=$(ls no) && S=«SCR»; rm -rf "$S/x"', 'f() { S=«SCR»; }; rm -rf "$S/x"')
    en_otro_shell = ('(S=«SCR»); rm -rf "$S/x"', '{ S=«SCR»; } & rm -rf "$S/x"', 'S=«SCR» & rm -rf "$S/x"', 'S=«SCR» && ls & rm -rf "$S/x"',
                     'S=«SCR» || ls & rm -rf "$S/x"', 'S=«SCR» | cat; rm -rf "$S/x"', 'S=«SCR» rm -rf "$S/x"', "S=«SCR»; bash -c 'rm -rf \"$S/x\"'",
                     'S=«SCR»; bash -c "rm -rf \\"$S/x\\""', "S=«SCR»; bash <<'EOF'\nrm -rf \"$S/x\"\nEOF")
    sin_literal = ('for S in «SCR»/a «SCR»/b; do rm -rf "$S"; done', 'read S < ruta; rm -rf "$S/x"', 'export S=«SCR»; rm -rf "$S/x"',
                   'S=$(cat ruta.txt); rm -rf "$S"', 'S="$HOME"; rm -rf "$S/x"', 'S=C:/proyecto; rm -rf "$S"')
    otra_expansion = ('S=«SCR»; rm -rf "${S:-/}/x"', 'S=«SCR»; rm -rf "${S:?}/x"', 'S=«SCR»; rm -rf "${S%/*}"', 'S=«SCR»; rm -rf "${S/x/y}"',
                      'S=«SCR»; rm -rf "$S$X"', 'S=«SCR»; rm -rf "$S/$X"', 'S=«SCR»; rm -rf "$S/$(cat x)"', 'S=«SCR»; rm -rf "$Sx"')
    sale = ('S=«SCR»; rm -rf "$S/../x"', 'S=«SCR»; rm -rf "$S"/a/../../x', 'S="«SCR»"; rm -rf "$S/x" C:/proyecto', 'S=«SCR»; sudo rm -rf "$S/x"',
            'S=«SCR»; ln -s C:/proyecto "$S/p"; rm -rf "$S/p/src"')
    deciden("block", *vacia_o_partida, *reasignada, *condicional, *en_otro_shell, *sin_literal, *otra_expansion, *sale)
    deciden("block", 'rm -rf "$S/x"', entorno=dict(ENTORNO, S=SCR))
    deciden("block", 'S=«SCR»; Remove-Item -Recurse "$S/x"', '$S = "«SCR»"; Remove-Item -Recurse "$S/x"', herramienta="PowerShell")


def test_la_variable_de_un_mktemp_se_borra_entera_y_nada_mas():
    deciden(None, 'D=$(mktemp -d); echo a > "$D/a"; rm -rf "$D"', 'D="$(mktemp -d)" || exit 1; cd $D; npm init -y; rm -rf "${D}"',
            'd=$(mktemp -d) && ls "$d" && rm -rf "$d"', 'A=1; D=$(mktemp -d)\nnpm pack --pack-destination "$D"\nrm -r "$D" && echo listo')
    deciden("block", 'D=$(mktemp -d); rm -rf "$D/x"', 'D=$(mktemp -d); rm -rf "$D/"', 'D=$(mktemp -d); rm -rf "$D"/*', "D=$(mktemp -d); rm -rf $D",
            'D=$(mktemp -d); D=C:/proyecto; rm -rf "$D"', 'D=$(mktemp -d); for D in *; do ls; done; rm -rf "$D"', 'ls no && D=$(mktemp -d); rm -rf "$D"',
            'D=$(mktemp -d) & rm -rf "$D"', 'D=$(mktemp -d) && ls & rm -rf "$D"', 'D=$(mktemp -d) rm -rf "$D"', "D='$(mktemp -d)'; rm -rf \"$D\"",
            'D=$(mktemp -d -p C:/proyecto); rm -rf "$D"', 'D=$(mktemp -d C:/proyecto/x.XXXXXX); rm -rf "$D"', 'D=$(mktemp -d --tmpdir=C:/proyecto); rm -rf "$D"',
            'D=$(mktemp -d; echo C:/proyecto); rm -rf "$D"', 'D=$(mktemp -d)/../x; rm -rf "$D"', 'D=$(mktemp -d); cd "$D" && rm -rf src')


def test_una_ruta_relativa_vale_dentro_de_la_carpeta_literal_de_un_cd_que_salio_bien():
    deciden(None, "cd «SCR» && rm -rf x", 'cd "«SCR»/a b" && rm -rf ./x y/z && npm pack', "echo a; cd «SCR» && rm -rf x", "(cd «SCR» && rm -rf x)",
            "bash -c 'cd «SCR» && rm -rf x'", "cd «SCR» &&\n  rm -rf x", "npm pack && cd «SCR» && rm -rf x", "cd «TMP» && rm -rf tmp.Ab12Cd34Ef")
    puede_fallar = ("cd «SCR»; rm -rf x", "cd «SCR»\nrm -rf x", "cd «SCR» || rm -rf x", "cd «SCR» || exit 1; rm -rf x", "! cd «SCR» && rm -rf x",
                    "cd «SCR» && ls; rm -rf x", "cd «SCR» && { ls; rm -rf x; }")
    puede_no_correr = ("make || cd «SCR» && rm -rf x", "make ||\ncd «SCR» && rm -rf x", "(npm test) || cd «SCR» && rm -rf x",
                       "{ npm test; } || # si no\n\ncd «SCR» && rm -rf x", "f() { cd «SCR»; } && rm -rf x")
    en_otro_shell = ("cd «SCR» & rm -rf x", "cd «SCR» | cat && rm -rf x", "ls | cd «SCR» && rm -rf x", "(cd «SCR») && rm -rf x", "{ cd «SCR» & } && rm -rf x",
                     "ls && rm -rf x 2>\"$(cd «SCR»)\"", "cd «SCR» && docker exec app rm -rf x", 'cmd /c "cd «SCR» && rm -rf x"')
    otra_carpeta = ("cd «SCR» && cd C:/proyecto && rm -rf src", "cd «SCR» && . ./ir.sh && rm -rf src", "cd «SCR» C:/proyecto && rm -rf x", "cd - && rm -rf x",
                    'cd "" && rm -rf x', 'cd "$S" && rm -rf x', "cd C:/proyecto && rm -rf x", "cd proyecto && rm -rf x", "cd «TMP» && rm -rf mis-notas",
                    "ln -s C:/proyecto «SCR»/p; cd «SCR»/p && rm -rf src", "cd «TMP» && rm -rf *", "cd «SCR»/a/.. && rm -rf x", "cd «SCR»/.\\./.\\./a && rm -rf x", "cd «SCR»/a$'\\x2f..\\x2f..' && rm -rf x")
    sale = ("cd «SCR» && rm -rf ../x", "cd «SCR» && rm -rf x/../../y", "cd «SCR» && rm -rf C:/proyecto/src", "cd «SCR» && rm -rf /proyecto",
            "cd «SCR» && rm -rf ~/x", 'cd «SCR» && rm -rf "$X"', "cd «SCR» && rm -rf '\\proyecto'", "cd «SCR» && rm -rf x C:/proyecto", "cd «SCR» && sudo rm -rf x")
    deciden("block", *puede_fallar, *puede_no_correr, *en_otro_shell, *otra_carpeta, *sale)
    deciden("block", "cd «SCR»; Remove-Item -Recurse x", herramienta="PowerShell")


def test_los_borrados_peligrosos_de_un_uso_real_siguen_bloqueados():
    deciden("block", 'S=D:/proyecto/x; rm -rf "$S"', 'S=«SCR»; S=D:/proyecto/x; rm -rf "$S"', 'rm -rf "$S/x"', 'S=«SCR»; rm -rf "$S/../../../../../../Documents"',
            'for S in D:/a D:/b; do rm -rf "$S"; done', 'S=$(cat ruta.txt); rm -rf "$S"', 'read S < ruta; rm -rf "$S"', 'S="$HOME"; rm -rf "$S/Documents"',
            "rm -rf /tmp", "rm -rf /tmp/mis-notas", "rm -rf «TMP»", "rm -rf /tmp/tmp.abcdefghij/../../otra", "cd D:/proyecto && rm -rf x",
            "cd «SCR»; cd D:/proyecto/app; rm -rf src", "rm -rf projects", 'S=«SCR» rm -rf "$S"')


def test_un_enlace_hacia_afuera_bloquea_tambien_detras_de_una_variable_de_un_cd_o_de_mktemp():
    with carpeta() as base:
        temp, fuera = base / "tmp", base / "fuera"
        scratch, de_mktemp = temp / ("claude" if NT else "claude-%d" % os.getuid()), temp / "tmp.Ab12Cd34Ef"
        for ruta in (scratch / "k", de_mktemp / "k", fuera):
            ruta.mkdir(parents=True)
        for enlace in (scratch / "j", de_mktemp / "j"):
            if NT:
                subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(fuera)], capture_output=True, check=True)
            else:
                os.symlink(fuera, enlace, target_is_directory=True)
        entorno = {"TEMP": str(temp), "SYSTEMROOT": "C:\\Windows"} if NT else {"TMPDIR": str(temp)}
        with contextlib.nullcontext() if NT else en_sistema("linux", uid=os.getuid()):
            for forma in ('S=%s; rm -rf "$S/{}/x"' % fw(scratch), "cd %s && rm -rf {}/x" % fw(scratch), "cd %s/{} && rm -rf x" % fw(scratch),
                          "rm -rf %s/{}/x" % fw(de_mktemp)):
                deciden(None, forma.format("k"), entorno=entorno)
                deciden("block", forma.format("j"), entorno=entorno)


def test_el_hook_real_como_proceso():
    with carpeta() as base:
        inst = instancia(base)
        entorno = dict(os.environ, **entorno_de(inst))
        entorno.pop("PYTHONDONTWRITEBYTECODE", None)

        def correr_hook(datos):
            return subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO)], input=datos, capture_output=True,
                                  env=entorno, cwd=str(base), timeout=ESPERA_DEL_PROCESO)

        r = correr_hook(json.dumps(evento("git push --force origin main")).encode("utf-8"))
        assert r.returncode == 2 and r.stdout == b"", r
        assert r.stderr.decode("utf-8").startswith("odd-ws frenó el comando y no se "), r.stderr
        r = correr_hook(json.dumps(evento("git status")).encode("utf-8"))
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        r = correr_hook(b"\x00 basura")
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r


def test_una_falla_interna_deja_pasar_como_antes_y_queda_anotada_sin_el_comando():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        e = evento("git push --force origin rama-secreta")
        assert correr(e, entorno=entorno)[0] == 2, "control: sin la falla, bloquea"
        original = G.decidir

        def falla(*_args, **_kwargs):
            raise RuntimeError("se rompió")

        G.decidir = falla
        try:
            assert correr(e, entorno=entorno) == (0, "", b""), "con la falla deja pasar, como antes"
        finally:
            G.decidir = original
        r = subprocess.run([sys.executable, str(_RUTA)], input=b"no es json: git push --force origin rama-secreta", capture_output=True,
                           env=dict(os.environ, **entorno), cwd=str(base), timeout=60)
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        crudo = (inst / ".claude" / "estado" / "fallas-de-hooks.jsonl").read_bytes()
        assert b"rama-secreta" not in crudo and b"push" not in crudo, crudo
        anotadas = [(a["hook"], a["evento"], a["tipo"]) for a in map(json.loads, crudo.splitlines())]
        assert anotadas == [("guard_comandos", "PreToolUse", "RuntimeError"), ("guard_comandos", None, "JSONDecodeError")], anotadas


def test_los_dos_guards_resuelven_las_rutas_con_odd_ws_rutas():
    from odd_ws import rutas
    spec = importlib.util.spec_from_file_location("writer_guard_atado", AQUI / "writer_guard.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    assert G.rutas is rutas
    for nombre in ("normalizar", "es_relativa", "ubicar", "absoluta", "antes_del_comodin"):
        assert getattr(w, "_" + nombre) is getattr(rutas, nombre), nombre
    assert not any(hasattr(w, n) for n in ("DRIVE", "UNIDAD_ABSOLUTA", "UNIDAD_SOLA", "GIT_BASH_DRIVE", "COMODIN", "VARIABLE_RE"))


def _hooks_del_plugin():
    datos = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    for evento_, grupos in datos["hooks"].items():
        for grupo in grupos:
            for h in grupo["hooks"]:
                _, _, _, _, script, *resto = h["command"].split()
                yield evento_, grupo.get("matcher") or "", dict(h, args=["${CLAUDE_PLUGIN_ROOT}/scripts/" + script, *resto])


def test_esta_cableado_en_pre_tool_use_de_bash_y_powershell_con_8_s():
    cableados = [(e, m, h) for e, m, h in _hooks_del_plugin()
                 if h["args"][0] == "${CLAUDE_PLUGIN_ROOT}/scripts/despachar.py" and "guard_comandos" in h["args"][1:]]
    assert len(cableados) == 1, cableados
    evento_, matcher, h = cableados[0]
    assert evento_ == "PreToolUse" and set(matcher.split("|")) == {"Bash", "PowerShell"}, (evento_, matcher)
    assert h["type"] == "command" and h["command"].startswith('. "${CLAUDE_PLUGIN_ROOT}/scripts/odd-python" && odd_python ') and h.get("onFailure") == "block", h
    assert (h["timeout"], plazo_de(h["args"][1:])) == (30, 8), h


@contextlib.contextmanager
def plataforma(nombre):
    from odd_ws.hosts import codex
    previo = codex.SISTEMA
    codex.SISTEMA = nombre
    try:
        yield
    finally:
        codex.SISTEMA = previo


def parche_codex(*lineas):
    return "\n".join(("*** Begin Patch",) + lineas + ("*** End Patch",)) + "\n"


def instancia_protegida(base):
    repo = base / "equipo" / "db"
    repo.mkdir(parents=True)
    inst = instancia(base, {"schema_version": 1, "repos": {"db": {"agent_readonly": True}}, "layers": {"doc": {"extensions": [".x"]}}})
    (inst / "workspace.local.json").write_text(json.dumps({"repos": {"db": {"path": str(repo)}}}), encoding="utf-8")
    return inst, repo


def test_codex_un_parche_de_dos_archivos_no_es_un_comando_de_shell():
    with carpeta() as base:
        inst = instancia(base)
        texto = parche_codex("*** Add File: a.sh", "+git push --force origin main", "*** Update File: b.sh", "@@",
                             "+git reset --hard HEAD~1")
        parche = {"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "tool_input": {"command": texto}}
        assert correr(parche, entorno=entorno_de(inst), host="codex") == (0, "", b"")
        bloqueo = correr(evento("git push --force origin main"), entorno=entorno_de(inst), host="codex")
        assert (negado_en_codex(bloqueo) or "").startswith("odd-ws frenó el comando y no se "), "control: %r" % (bloqueo,)


def negado_en_codex(salida):
    codigo, texto, error = salida
    if (codigo, error) != (0, b"") or not texto:
        return None
    try:
        decision = json.loads(texto)
    except ValueError:
        return None
    decision = decision.get("hookSpecificOutput") if isinstance(decision, dict) else None
    if not isinstance(decision, dict) or (decision.get("hookEventName"), decision.get("permissionDecision")) != ("PreToolUse", "deny"):
        return None
    return decision.get("permissionDecisionReason")


def test_codex_preguntar_se_degrada_a_bloquear_y_el_dialecto_sale_de_la_plataforma():
    with carpeta() as base:
        inst, repo = instancia_protegida(base)
        e = evento("git --git-dir C:\\ blame f.sql", cwd=str(repo))
        claude = correr(e, entorno=entorno_de(inst))
        assert claude[0] == 0 and json.loads(claude[1])["hookSpecificOutput"]["permissionDecision"] == "ask", "control: Claude pregunta"
        with plataforma("nt"):
            assert correr(e, entorno=entorno_de(inst), host="codex") == (0, "", b""), "en PowerShell la barra no escapa"
        with plataforma("posix"):
            salida = correr(e, entorno=entorno_de(inst), host="codex")
        texto = negado_en_codex(salida)
        assert texto is not None, "en Codex se bloquea por JSON con exit 0: %r" % (salida,)
        assert texto.startswith("guard-comandos pregunta antes de correr el comando: git ") and "«db»" in texto, texto
        assert texto.endswith("\nCodex no puede pedir confirmación desde un hook, así que este comando queda bloqueado: si hace "
                              "falta, pídele al usuario que lo corra él."), texto


CURVAS_SIMPLES, CURVAS_DOBLES = (chr(0x2018), chr(0x2019)), (chr(0x201C), chr(0x201D))


def en_powershell(comando):
    return G.analizar(_r(comando), None, ENTORNO, None, "PowerShell")


def test_en_powershell_un_backtick_que_escapa_bloquea_como_el_comando_sin_escapes():
    pares = (("g`it push --force origin main", "git push --force origin main"),
             ("git push --f`orce origin main", "git push --force origin main"),
             ("g`it push origin `+main", "git push origin +main"),
             ("git r`eset --har`d", "git reset --hard"),
             ("git cl`ean -fd", "git clean -fd"),
             ("r`m -r C:/fuera/x", "rm -r C:/fuera/x"),
             ("Re`move-Item -Rec`urse -F`orce C:/fuera/x", "Remove-Item -Recurse -Force C:/fuera/x"),
             ("& %sg`it%s push --force origin main" % CURVAS_DOBLES, "& %sgit%s push --force origin main" % CURVAS_DOBLES))
    for escapado, plano in pares:
        esperado = en_powershell(plano)
        assert esperado[0] == "block", "control: %s" % plano
        assert en_powershell(escapado) == esperado, (escapado, en_powershell(escapado), esperado)


def test_el_backtick_de_powershell_bloquea_igual_en_claude_code_y_en_codex():
    escapado, plano = "g`it push --force origin main", "git push --force origin main"
    with carpeta() as base:
        e = entorno_de(instancia(base))
        claude = correr(evento(plano, herramienta="PowerShell"), entorno=e)
        texto = claude[2].decode("utf-8")
        assert claude[0] == 2 and texto.startswith(del_push()) and cita(plano) in texto, claude
        citado = texto.replace(cita(plano), cita(escapado)).encode("utf-8")
        assert correr(evento(escapado, herramienta="PowerShell"), entorno=e) == (2, "", citado), "el mismo bloqueo, con su comando"
        with plataforma("nt"):
            codex = negado_en_codex(correr(evento(plano), entorno=e, host="codex")) or ""
            assert codex.startswith(del_push()) and cita(plano) in codex, codex
            escapado_en_codex = negado_en_codex(correr(evento(escapado), entorno=e, host="codex"))
            assert escapado_en_codex == codex.replace(cita(plano), cita(escapado)), escapado_en_codex
        assert correr(evento(escapado, herramienta="Bash"), entorno=e) == (0, "", b""), "en Bash el backtick no es un escape"
        with plataforma("posix"):
            assert correr(evento(escapado), entorno=e, host="codex") == (0, "", b""), "Codex en POSIX habla Bash"


def test_en_powershell_el_backtick_no_escapa_entre_comillas_simples():
    assert en_powershell("git push --`force origin main")[0] is None, "`f es un salto de página: git no recibe --force"
    assert en_powershell("git reset --ha`rd")[0] is None, "`r es un retorno de carro: git no recibe --hard"
    assert en_powershell("rm C:/proyecto/x '-`R'")[0] is None, "entre comillas simples el backtick es literal"
    assert en_powershell("& %sg`it%s push --force origin main" % CURVAS_SIMPLES)[0] is None, "también entre comillas simples curvas"
    assert en_powershell('rm C:/proyecto/x "-`R"')[0] == "block", 'entre comillas dobles escapa, como rm C:/proyecto/x "-R"'
    assert en_powershell("Write-Output \"it's\"; g`it push --force origin main")[0] == "block", "un ' entre comillas dobles es literal"
    curvas = "Write-Output %sit's%s; g`it push --force origin main" % CURVAS_DOBLES
    assert en_powershell(curvas)[0] == "block", "también entre comillas dobles curvas"
    assert en_powershell("Write-Output @'\nit's ok\nr`m -r C:/x\n'@")[0] is None, "un here-string @'...'@ es literal"
    doble = 'Write-Output @"\nsay "it\'s", ok\n"@; g`it push --force origin main'
    assert en_powershell(doble)[0] == "block", 'las comillas dentro de un @"..."@ no cierran'
    assert en_powershell("Remove-Item -Recurse -Force %s\\x`y" % bw(SCR))[0] is None, "es xy, dentro del scratch"


def test_en_powershell_los_casos_del_origen_dan_la_misma_decision():
    if not NT:
        print("      (el dialecto PowerShell fuera de Windows está fuera de dominio: lo prueba el CI de Windows)")
        return
    with mundo() as m:
        tabla = valores(m.equipo)
        prot = m.protegidos()
        fallos = []
        for nombre, comando, cwd, esperado in CASOS:
            resultado, motivo = G.analizar(_r(comando, tabla), _cwd(cwd, tabla), ENTORNO, prot, "PowerShell")
            if resultado != ESPERADO[esperado]:
                fallos.append("  %s: esperado %s, salio %s (%s)" % (nombre, esperado, resultado, motivo))
    assert not fallos, "%d fallos\n" % len(fallos) + "\n".join(fallos)


FUERA = "C:/fuera/x" if NT else "/fuera/x"


def test_la_capa_1_lee_el_comando_que_recibe_un_shell():
    en_bash = ("bash -c 'git push --force origin main'", 'sh -c "git push --force"', "eval 'git push --force'",
               "bash -c 'cd x && git reset --hard'", 'bash -c "git clean -fd"', "wsl bash -c 'git push -f'",
               "cd x && bash -c 'git push --force'", "bash -c \"bash -c 'git push --force'\"", "bash -c 'git push origin +main'",
               "bash -c 'rm -rf %s'" % FUERA, "bash -lc 'git push --force'", "bash -o pipefail -c 'git push --force'",
               "docker run img sh -c 'git push --force'", "wsl 'git push --force'", "bash -c 'git push --force-with-lease origin main'")
    en_ps = ('powershell -Command "git push --force"', "pwsh -c 'git push --force'", "iex 'git push --force'",
             'powershell -NoProfile -ExecutionPolicy Bypass -Command "git push --force"', 'powershell "git push --force"',
             'Invoke-Expression "git push --force"', 'cmd /c "git push --force"', "iex @'\ngit push --force\n'@",
             '& "C:\\Program Files\\PowerShell\\7\\pwsh.exe" -c "git push --force"',
             "powershell -Command \"Remove-Item -Recurse -Force %s\"" % FUERA)
    for comando in en_bash:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] == "block", (comando, herramienta)
    for comando in en_ps:
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell")[0] == "block", comando
    plano = G.analizar("git push --force origin main", None, ENTORNO, None, "Bash")
    assert G.analizar("bash -c 'git push --force origin main'", None, ENTORNO, None, "Bash") == plano, "el mismo motivo que sin el shell"


def test_un_shell_con_un_comando_inocuo_o_un_borrado_en_el_scratch_sigue_pasando():
    for comando in ("bash -c 'rm -rf %s/tmp'" % SCR, "sh -c 'npm test'", "bash -c 'git push -u origin main'",
                    "bash -c 'git status && git log -1'", "eval 'echo hola'"):
        for herramienta in (None, "Bash", "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] is None, (comando, herramienta)
    for comando in ('powershell -Command "Remove-Item -Recurse -Force %s/tmp"' % SCR, "iex 'Get-ChildItem'",
                    "iex @'\ngit status\n'@", 'cmd /c "dir"'):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell")[0] is None, comando


def test_el_texto_entre_comillas_que_no_recibe_un_shell_sigue_siendo_dato():
    for comando in ('git commit -m "no uses git push --force"', 'echo "git push --force"', "echo 'git reset --hard'",
                    "git commit -m \"bash -c 'git push --force'\"", "grep -r 'iex git push --force' .",
                    'Write-Output "rm -rf %s"' % FUERA, "bash script.sh 'git push --force'", "bash -c 'printf %s' 'git push --force'",
                    "powershell -File x.ps1 'git push --force'", 'cmd /k echo "git push --force" > nota.txt',
                    "eval echo 'git push --force'", "sudo -u ana bash script.sh 'rm -rf %s'" % FUERA,
                    'echo "C:\\Program Files\\Git\\cmd\\git.exe" push --force', 'git log --grep "git" push origin +main'):
        for herramienta in (None, "Bash", "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] is None, (comando, herramienta)


def test_git_llamado_por_una_ruta_entre_comillas_bloquea_como_git():
    en_ps = ('& "C:\\Program Files\\Git\\cmd\\git.exe" push --force', "& 'git' push --force",
             '& "C:\\Program Files\\Git\\cmd\\git.exe" reset --hard', "& 'C:\\Program Files\\Git\\cmd\\git.exe' clean -fd",
             '& "C:\\Program Files\\Git\\cmd\\git.exe" push origin +main', '& "C:\\Program Files\\Git\\cmd\\git.exe" push --force-with-lease')
    en_bash = ('"/c/Program Files/Git/cmd/git.exe" push --force', "'/usr/bin/git' push origin +main",
               '"/c/Program Files/Git/cmd/git.exe" reset --hard')
    for comando in en_ps:
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell")[0] == "block", comando
    for comando in en_bash:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] == "block", (comando, herramienta)
    for comando in ('& "C:\\Program Files\\Git\\cmd\\git.exe" push -u origin main', '& "C:\\Program Files\\Git\\cmd\\git.exe" status',
                    '& "C:\\Program Files\\GitHub CLI\\gh.exe" pr create --force', "& 'git' log --oneline -3"):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell")[0] is None, comando


def test_reconocer_git_por_su_ruta_es_una_pasada_mas_y_no_afloja_lo_que_bloqueaba():
    for comando in ("echo 'A\"B;\"C'/git\"D\" ; git push --force ; echo 'E'", "echo 'A\"B;\"C'/git\"D\" ; git reset --hard ; echo 'E'",
                    "echo 'A\"B;\"C'/git\"D\" ; git push origin +main ; echo 'E'"):
        for herramienta in (None, "Bash", "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] == "block", (comando, herramienta)


def test_el_cuerpo_de_un_heredoc_que_no_recibe_un_shell_no_se_lee_como_shell():
    for comando in ("cat <<'EOF' > nota.md\nbash -c 'git push --force'\nEOF", "cat <<EOF > x.md\nUsa eval 'git reset --hard' solo a mano.\nEOF",
                    "cat <<'EOF' >> notas.md\n- iex 'git push --force' ahora bloquea\nEOF", "cat <<'EOF' | tee nota.md\nsh -c 'git clean -fd'\nEOF",
                    "cat <<'EOF' > nota.md\n& \"C:\\Program Files\\Git\\cmd\\git.exe\" push --force\nEOF",
                    "cat <<'EOF' > nota.md\n\"/usr/bin/git\" reset --hard\nEOF", "cat <<'EOF' > script.sh\ngit push --force\nEOF"):
        for herramienta in (None, "Bash", "PowerShell"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] is None, (comando, herramienta)
    for comando in ("bash <<'EOF'\nbash -c 'git push --force'\nEOF", "cat <<'EOF' | bash\nsh -c 'git push --force'\nEOF",
                    "cat <<'EOF' | bash\ngit push --force\nEOF"):
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta)[0] == "block", (comando, herramienta)


EMPUJE = "git push -" + "f origin main"


def test_un_push_forzado_que_corre_desde_un_heredoc_de_texto_bloquea():
    bloquean = ("cat <<EOF\n$(" + EMPUJE + ")\nEOF",
                "cat <<EOF\n`" + EMPUJE + "`\nEOF",
                "cat <<EOF\n$(\"git\" " + EMPUJE[4:] + ")\nEOF",
                "cat <<EOF\n$(bash -c '" + EMPUJE + "')\nEOF",
                "cat <<EOF\nEOF\n" + EMPUJE + "\nEOF",
                "cat > n.md <<-EOF\n\tEOF\n" + EMPUJE + "\nEOF",
                "cat <<A <<'B'\n$(" + EMPUJE + ")\nA\nB",
                "cat <<'A' <<B\nA\n$(" + EMPUJE + ")\nB",
                "cat <<A\nx\nA <<B\nA\n" + EMPUJE + "\nB",
                "cat <<EOF\nE\\\nOF\n" + EMPUJE + "\nEOF",
                "cat <<<EOF\n" + EMPUJE + "\nEOF",
                "echo $(bash -c '" + EMPUJE + "')",
                "x=`sh -c '" + EMPUJE + "'`")
    for comando in bloquean:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)


def test_un_heredoc_de_texto_no_se_lee_aunque_una_linea_casi_lo_cierre_y_uno_sin_cerrar_si():
    pasan = ("cat > n.md <<'EOF'\n" + EMPUJE + " es irreversible\nEOF",
             "cat > n.md <<EOF\n" + EMPUJE + " es irreversible\nEOF",
             "cat > n.md <<\"EOF\"\n$(" + EMPUJE + ")\nEOF",
             "cat > n.md <<-EOF\n\t" + EMPUJE + "\n\tEOF",
             "cat > n.sh <<EOF\nV=$(date)\nEOF",
             "cat > n.md <<EOF\r\n" + EMPUJE + "\r\nEOF\r\n",
             "cat > a.md <<'A'\n" + EMPUJE + "\nA\ncat > b.md <<'B'\n" + EMPUJE + "\nB",
             'git commit -m "$(cat <<\'EOF\'\nfix: ' + EMPUJE + '\nEOF\n)"',
             "cat > n.md <<EOF\nmsg\nEOFX\n" + EMPUJE + "\nEOF",
             "cat > n.md <<EOF\nmsg\n  EOF\n" + EMPUJE + "\nEOF",
             "cat > n.md <<EOF\nmsg\neof\n" + EMPUJE + "\nEOF")
    for comando in pasan:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)
    assert G.analizar("cat > n.md <<EOF\n" + EMPUJE + "\n", None, ENTORNO, None, None) == ("block", PUSH_FORZADO), "sin cerrar"


def test_un_heredoc_citado_sigue_sin_leerse_aunque_su_linea_traiga_otro_doble_menor_que():
    pasan = ("cat <<< \"hola\" && git commit -F - <<'EOF'\nfix: el doc ya no recomienda " + EMPUJE + "\nEOF",
             "echo $((1<<3)) && cat > n.md <<'EOF'\nnunca " + EMPUJE + "\nEOF",
             "printf '%s\n' 'a << b' && cat > n.md <<'EOF'\nnunca " + EMPUJE + "\nEOF",
             "echo $((1<<3)); cat > n.md <<'EOF'\nnunca git reset --hard\nEOF",
             "cat > a.md <<'A'; cat > b.md <<'B'\nnunca " + EMPUJE + "\nA\nnunca " + EMPUJE + "\nB")
    for comando in pasan:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)
    bloquean = ("cat <<A <<'B'\n$(" + EMPUJE + ")\nA\nB",
                "echo $((1<<3)) && cat <<EOF\n$(" + EMPUJE + ")\nEOF",
                "cat > a.md <<'A'; cat > b.md <<'B'\nx\nA\ny\nB\n" + EMPUJE)
    for comando in bloquean:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)


def test_un_heredoc_sin_comillas_que_corre_codigo_lee_sus_sustituciones_y_no_su_texto():
    pasan = ("cat > x.md <<EOF\nFecha: $(date)\nNunca corras git reset --hard\nEOF",
             "cat > n.md <<EOF\nVersión $(date)\n" + EMPUJE + "\nEOF",
             "cat > n.md <<EOF\nUsa `ls -la` y nunca " + EMPUJE + "\nEOF",
             "cat > n.md <<EOF\nNunca \\$(" + EMPUJE + ") ni \\`" + EMPUJE + "\\` en $(date)\nEOF",
             "cat > n.md <<EOF\nHoy $(date \"+%F\") en $(basename \"$(pwd)\")\nNunca " + EMPUJE + "\nEOF",
             "cat > n.md <<EOF\nNunca \"" + EMPUJE + "\" ni '" + EMPUJE + "' en $(date)\nEOF")
    for comando in pasan:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)
    bloquean = ("cat > n.md <<EOF\nFecha: $(date)\n$(" + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\nFecha: `date`\nx `" + EMPUJE + "` y\nEOF",
                "cat > n.md <<EOF\n$(\n" + EMPUJE + "\n)\nEOF",
                "cat > n.md <<EOF\n$(echo \")\"; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo ')'; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(x=\"$(echo ')')\"; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo `echo )`; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo \\); " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo \"$(echo \")\")\" ; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n${X:-$(" + EMPUJE + ")}\nEOF",
                "cat > n.md <<EOF\n$(echo hola # )\n" + EMPUJE + "\n)\nEOF",
                "cat > n.md <<EOF\n$(case a in a) " + EMPUJE + ";; esac)\nEOF",
                "cat > n.md <<EOF\n$(cat <<'X'\n)\nX\n" + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo $'\\')' ; " + EMPUJE + ")\nEOF",
                "cat > n.md <<EOF\n$(echo sin cerrar\n" + EMPUJE + "\nEOF",
                "cat > n.md <<EOF\nFecha: $(date)\nEOF\n" + EMPUJE,
                "cat <<EOF | bash\nFecha: $(date)\n" + EMPUJE + "\nEOF",
                "bash <<EOF\nFecha: $(date)\n" + EMPUJE + "\nEOF",
                "cat > a.md <<'A'\nx\nA\nbash <<EOF\nFecha: $(date)\n" + EMPUJE + "\nEOF",
                "cat > a.md <<'A'\nx\nA\nsudo sh <<EOF\nFecha: $(date)\n" + EMPUJE + "\nEOF")
    for comando in bloquean:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)


def test_un_heredoc_con_algo_despues_del_delimitador_no_se_lee_si_su_cuerpo_queda_como_texto():
    pasan = ("cat <<'EOF' > a.txt\n" + EMPUJE + "\nEOF",
             "cat <<'EOF' | tee a.txt\n" + EMPUJE + "\nEOF",
             "cat <<'EOF' >> a.txt\nrm -rf /\nEOF",
             "cat <<EOF > a.md\n" + EMPUJE + "\nEOF",
             "cat <<-'EOF' > a.md\n\t" + EMPUJE + "\n\tEOF",
             "cat <<'EOF' 2>&1 | tee -a nota.md >/dev/null\n" + EMPUJE + "\nEOF",
             "cat <<'EOF'   \n" + EMPUJE + "\nEOF",
             "cat <<EOF > a.md\nFecha: $(date)\n" + EMPUJE + "\nEOF",
             "cat <<'A' > a.md; cat <<'B' > b.md\n" + EMPUJE + "\nA\n" + EMPUJE + "\nB",
             "cat <<'EOF' > a.md && git status\n" + EMPUJE + "\nEOF")
    for comando in pasan:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == (None, None), (comando, herramienta)
    bloquean = ("cat <<'EOF' | sudo bash\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' |& bash\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' | tee a.txt | sh\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' | tee >(bash)\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' > >(bash)\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' | xargs -0 git\n" + EMPUJE[4:] + "\nEOF",
                "bash <<'EOF' > salida.txt\n" + EMPUJE + "\nEOF",
                "sudo bash <<'EOF' > salida.txt\n" + EMPUJE + "\nEOF",
                "bash \\\n<<'EOF' > salida.txt\n" + EMPUJE + "\nEOF",
                "bash <<'EOF'   \n" + EMPUJE + "\nEOF",
                "cat <<'EOF' > a.md && " + EMPUJE + "\nx\nEOF",
                "cat <<'EOF' > a.md\nx\nEOF\n" + EMPUJE,
                "cat <<EOF > a.md\n$(" + EMPUJE + ")\nEOF",
                "cat <<'A' > a.md; bash <<'B' > b.md\nx\nA\n" + EMPUJE + "\nB",
                "cat <<'A' > a.md; bash <<'B'\nx\nA\n" + EMPUJE + "\nB",
                "cat <<'EOF' > x.sh && bash x.sh\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' > x.sh; . x.sh\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' > x.sh && ./x.sh\n" + EMPUJE + "\nEOF",
                "cat <<'EOF' > a.md && $(cat a.md)\n" + EMPUJE + "\nEOF",
                "sudo <<'EOF' bash\n" + EMPUJE + "\nEOF",
                "env <<'EOF' bash > salida.txt\n" + EMPUJE + "\nEOF",
                "parallel <<'EOF' > salida.txt\n" + EMPUJE + "\nEOF",
                "source /dev/stdin <<'EOF' 2>&1\n" + EMPUJE + "\nEOF",
                "eval \"$(cat)\" <<'EOF' > salida.txt\n" + EMPUJE + "\nEOF",
                "cat <<'A' > a.md\nx\nA\n. /dev/stdin <<'B' > salida.txt\n" + EMPUJE + "\nB",
                "parallel <<EOF\nFecha: $(date)\n" + EMPUJE + "\nEOF")
    for comando in bloquean:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)


def test_un_script_que_el_mismo_comando_escribe_y_corre_bloquea():
    for escribe in ("cat > %s <<'E'\n", "tee -a %s <<'E'\n", "sudo tee %s > /dev/null <<'E'\n"):
        for corre in ("bash %s", "bash < %s", "cat %s | bash", "chmod +x %s; ./%s", "mv %s b.sh; bash b.sh"):
            comando = escribe % "a.sh" + EMPUJE + "\nE\n" + corre.replace("%s", "a.sh")
            assert G.analizar(comando, None, ENTORNO) == ("block", PUSH_FORZADO), comando
    nota = "cat > n.md <<'E'\nnunca " + EMPUJE + "\nE\nbash tools/x.sh"
    assert G.analizar(nota, None, ENTORNO) == (None, None), "una nota no es un script"


def test_un_shell_que_lee_una_sustitucion_o_un_read_bloquea():
    for comando in ("source <(echo " + EMPUJE + ")", "bash <(cat <<'E'\n" + EMPUJE + "\nE\n)", "bash -c \"$(cat <<'E'\n" + EMPUJE + "\nE\n)\"",
                    "cat <<E | while read l; do git $l; done\n" + EMPUJE[4:] + "\nE"):
        assert G.analizar(comando, None, ENTORNO) == ("block", PUSH_FORZADO), comando


def test_lo_que_corre_y_no_se_entiende_se_mira_por_las_palabras_del_comando():
    fuerza = EMPUJE.replace("git push ", "")
    de_bash = ("${GIT:-git} push " + fuerza, "git ${CMD:-push} " + fuerza, ": ${x:=%s}; $x" % EMPUJE, "x=$(echo %s); $x" % EMPUJE, "$(true; echo %s)" % EMPUJE, "$(echo %s | cat)" % EMPUJE,
               "bash -c '$(%s)'" % EMPUJE, "bash -c '\"$@\"' x bash -c '%s'" % EMPUJE, "ssh h \"bash -c 'eval \"%s\"'\"" % EMPUJE, "git$x push " + fuerza, "a=(git push); \"${a[@]}\" " + fuerza,
               "f() { local a=(\"$@\"); git \"${a[@]}\"; }; f push " + fuerza, "cat <<'E' | ssh h\nsudo %s\nE" % EMPUJE, "exec 3<<'E'\nenv %s\nE\nbash <&3" % EMPUJE, "bash \"-c\" '%s'" % EMPUJE,
               "bash --rcfile x -c '%s'" % EMPUJE, "f=$(mktemp); echo '%s' > \"$f\"; bash \"$f\"" % EMPUJE, "cat <<E\n'$(%s)'" % EMPUJE, "for c in 'push %s'; do git $c; done" % fuerza)
    de_powershell = ("iex ('%s')" % EMPUJE, "powershell -c ('%s')" % EMPUJE, "cmd /c ('%s')" % EMPUJE, "bash -c (\"%s\")" % EMPUJE, "& ('git') push " + fuerza, "$g = (Get-Command git); & $g push " + fuerza,
                     "git (echo push) " + fuerza, "start cmd '/c %s'" % EMPUJE, "cmd /c \"echo #1 & %s\"" % EMPUJE, "echo a<#b; " + EMPUJE)
    for comando, dialecto in [(c, "Bash") for c in de_bash] + [(c, "PowerShell") for c in de_powershell]:
        assert G.analizar(comando, None, ENTORNO, None, dialecto) == ("block", PUSH_FORZADO), (comando, G.analizar(comando, None, ENTORNO, None, dialecto))
    assert G.analizar("iex ('rd /s /q cosas')", None, ENTORNO, None, "PowerShell")[0] == "block"
    for comando in ("git push origin main && rm -f x; $PY x.py", ". ./env.sh; $PY x.py; cat > n.md <<'E'\nnunca %s\nE" % EMPUJE, "$TOOLS/x.sh origin main; git push origin main", "x='git push'; $x origin main",
                    "c() { git commit -F \"$1\"; }; c msg 'el push a mano'"):
        assert G.analizar(comando, None, ENTORNO) == (None, None), comando


def test_lo_que_no_se_entiende_tambien_cuenta_en_un_repo_de_solo_lectura_en_la_red_y_en_los_secretos():
    with mundo() as m:
        for comando in ("x='git push'; eval $x", "x=$(echo git commit -m x); $x", "$g push"):
            assert capa_2(m, comando, m.repos["db"])[0] == "ask", comando
        for comando in ("$b = $a | Where-Object { $_.Name }; git log", "$code = $LASTEXITCODE; git status"):
            assert G.analizar(comando, str(m.repos["db"]), ENTORNO, m.protegidos(), "PowerShell") == (None, None), comando
        nota = "cat > %s/n.md <<'E'\nusa \\\"x\\\" y `'git push'`\nE\ngit log" % fw(m.base)
        assert capa_2(m, nota, m.repos["db"]) == (None, None), "las comillas de un cuerpo que es texto no hacen ambiguo al comando"
    with carpeta() as base:
        inst = instancia(base)
        for comando in ("x='gh pr create'; eval $x", "set -- gh pr create; \"$@\"", "x=$(echo curl -s x); $x"):
            assert _pregunta(correr(revisor(comando, inst), entorno=entorno_de(inst))), comando
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        for comando in ("x=$(echo git add .env); $x", "coproc x { git add .env; }", "env -u GIT_CONFIG_GLOBAL git add .env", "git config alias.log '!git log --oneline && git log -1' && git add .env"):
            assert _pregunta(correr(evento(comando, cwd=str(u.app)), entorno=u.entorno)) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando


def test_una_funcion_de_powershell_con_parametros_o_un_refspec_armado_bloquean():
    for comando in ("function f($a) { git push $a }; f -" + "f", "function f { param([string]$a)\n git push $a }\nf -" + "f", "git push origin (\"+\" + $b)",
                    "git push origin ('+{0}' -f $b)", "git push origin $('+' + $b)"):
        assert G.analizar(comando, None, ENTORNO, None, "PowerShell") == ("block", PUSH_FORZADO), comando


def test_un_heredoc_de_mentira_o_un_parentesis_dentro_de_una_expansion_no_tapan_un_push():
    bloquean = ("echo '<<EOF' > x.txt\n" + EMPUJE + "\nEOF",
                "echo \"<<EOF\" > x.txt\n" + EMPUJE + "\nEOF",
                "# ejemplo: cat <<EOF > out.txt\n" + EMPUJE + "\nEOF",
                "echo hola\n# ejemplo: cat <<EOF > out.txt\n" + EMPUJE + "\nEOF",
                "echo hola # cat <<'EOF' > out.txt\n" + EMPUJE + "\nEOF",
                "echo \"<<git\" > notas.md\n" + EMPUJE,
                "printf '%s\\n' 'cat <<EOF' > ejemplo.txt\n" + EMPUJE + "\nEOF",
                "echo \"uno\n<<EOF > x.txt\ndos\"\n" + EMPUJE + "\nEOF",
                "echo 'uno\n<<EOF > x.txt\ndos'\n" + EMPUJE + "\nEOF",
                "cat > x.md <<EOF\n$(echo ${a%)} ; " + EMPUJE + ")\nEOF",
                "cat > x.md <<EOF\n$(echo ${a:-)} ; " + EMPUJE + ")\nEOF")
    for comando in bloquean:
        for herramienta in (None, "Bash"):
            assert G.analizar(comando, None, ENTORNO, None, herramienta) == ("block", PUSH_FORZADO), (comando, herramienta)
    pasan = ("cat <<'EOF' > nota.md\n# " + EMPUJE + "\nEOF",
             "cat > x.md <<EOF\nSe llama ${nombre:-nadie}\n" + EMPUJE + "\nEOF")
    for comando in pasan:
        assert G.analizar(comando, None, ENTORNO, None, "Bash") == (None, None), comando


def test_un_marcador_armado_en_el_texto_no_rompe_la_lectura():
    comando = "bash -c 'git push --force'; bash -c 'echo \x00%s\x00'" % ("9" * 5000)
    assert G.analizar(comando, None, ENTORNO, None, "Bash")[0] == "block"


def test_un_host_desconocido_bloquea_en_pre_aunque_no_haya_instancia():
    for host in ("otro", "", None):
        codigo, salida, error = correr(evento("ls"), entorno=dict(ENTORNO), host=host)
        assert (codigo, salida) == (2, "") and error.startswith(b"odd-ws: host desconocido"), (host, error)
    assert correr(evento("ls", hook_event_name="PostToolUse"), entorno=dict(ENTORNO), host="otro") == (0, "", b"")
    with carpeta() as base:
        inst = instancia(base)
        entorno = dict(os.environ, **entorno_de(inst))

        def hook(e, *args):
            return subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO), *args],
                                  input=json.dumps(e).encode("utf-8"), capture_output=True, env=entorno, cwd=str(base),
                                  timeout=ESPERA_DEL_PROCESO)

        r = hook(evento("git status"), "--host", "gemini")
        assert r.returncode == 2 and r.stderr.startswith(b"odd-ws: host desconocido") and b"'gemini'" in r.stderr, r
        r = hook(evento("git status"), "--host")
        assert r.returncode == 2 and b"sin valor" in r.stderr, r
        r = hook(evento("git push --force origin main"), "--host", "codex")
        assert (negado_en_codex((r.returncode, r.stdout.decode("ascii"), r.stderr)) or "").startswith("odd-ws frenó el comando y no se "), r
        r = hook(evento("git status"), "--host", "codex")
        assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), r
        r = hook(evento("git status"), "--host=gemini")
        assert r.returncode == 2 and r.stderr.startswith(b"odd-ws: host desconocido") and b"'gemini'" in r.stderr, r
        r = hook(evento("git status"), "--host=")
        assert r.returncode == 2 and r.stderr.startswith(b"odd-ws: host desconocido"), r


def instancia_con_capa(base):
    repo = base / "app"
    (repo / "db").mkdir(parents=True)
    inst = instancia(base, {"schema_version": 1, "repos": {"app": {}},
                            "layers": {"sql": {"extensions": [".sql"], "repos": ["app"], "workshop": ["taller/*.sql"]}}})
    (inst / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": str(repo)}}}), encoding="utf-8")
    return inst, repo


def test_desde_el_repo_reset_hard_bloquea_gracias_al_registro_en_los_tres_hosts():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        sin_git = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        aislado = dict(sin_git, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(base / "gitconfig"),
                       GIT_CONFIG_SYSTEM=str(base / "gitconfig-sistema"))
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=aislado)
        home = base / "home"
        (home / ".odd-ws").mkdir(parents=True)
        proceso = {k: v for k, v in aislado.items() if k not in ("CLAUDE_PROJECT_DIR", "CODEX_THREAD_ID", "PI_SESSION_ID",
                                                                  "PYTHONDONTWRITEBYTECODE")}
        proceso.update(USERPROFILE=str(home), HOME=str(home))

        def hook(host, entorno=proceso):
            e = evento_pi("git reset --hard", repo) if host == "pi" else evento("git reset --hard", cwd=str(repo))
            r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO), "--host", host],
                               input=json.dumps(e).encode("utf-8"), capture_output=True, env=entorno, cwd=str(repo),
                               timeout=ESPERA_DEL_PROCESO)
            return r.returncode, r.stdout.decode("utf-8"), r.stderr

        hosts = ("claude-code", "codex", "pi")
        for host in hosts:
            assert hook(host) == (0, "", b""), (host, "sin registro sale con 0, como hoy")
        registro = {"version": 1, "repos": {str(repo): str(inst)}}
        (home / ".odd-ws" / "instancias.json").write_text(json.dumps(registro), encoding="utf-8")
        (home / ".odd-ws" / "aceptadas.json").write_text(json.dumps({"version": 1, "instancias": [os.path.realpath(inst)]}), encoding="utf-8")
        reset = "odd-ws frenó el comando y no se borró nada: `git reset --hard` descarta sin vuelta atrás lo que no está en un commit."
        for host in hosts:
            desde_la_instancia = hook(host, dict(proceso, CLAUDE_PROJECT_DIR=str(inst)))
            assert hook(host) == desde_la_instancia, (host, hook(host), desde_la_instancia)
        codigo, salida, error = hook("claude-code")
        assert codigo == 2 and salida == "" and reset in error.decode("utf-8"), (codigo, salida, error)
        negado = negado_en_codex(hook("codex")) or ""
        assert negado.startswith(reset), negado
        bloqueo = accion_pi(hook("pi")) or {}
        assert bloqueo.get("accion") == "bloquear" and reset in bloqueo.get("texto", ""), bloqueo
        otra = base / "otra"
        otra.mkdir()
        (inst / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": str(otra)}}}), encoding="utf-8")
        for host in hosts:
            assert hook(host) == (0, "", b""), (host, "una entrada sin confirmar deja pasar, como hoy")


def test_desde_un_repo_registrado_el_guard_frena_lo_mismo_con_la_config_rota():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        limpio = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=limpio)
        entorno = {**ENTORNO, "HOME": str(base), "USERPROFILE": str(base), "CLAUDE_PROJECT_DIR": str(repo)}
        config, local = ((inst / nombre).read_text(encoding="utf-8") for nombre in ("workspace.config.json", "workspace.local.json"))
        (base / ".odd-ws").mkdir(exist_ok=True)
        (base / ".odd-ws" / "instancias.json").write_text(json.dumps({"version": 1, "repos": {str(repo): str(inst)}}), encoding="utf-8")
        empuja, comitea = evento("git push --force origin x", cwd=str(repo)), evento("git commit -m x", cwd=str(repo))
        assert correr(empuja, entorno=entorno)[0] == 2 and correr(comitea, entorno=entorno) == (0, "", b""), "control: con la config sana"
        otra = {**json.loads(config), "schema_version": 9}
        sin_ruta = {"repos": {}}
        for nombre, texto in (("workspace.config.json", "<<<<<<< HEAD\n" + config), ("workspace.config.json", json.dumps(otra)),
                              ("workspace.local.json", "{roto"), ("workspace.local.json", json.dumps(sin_ruta))):
            (inst / nombre).write_text(texto, encoding="utf-8")
            assert correr(empuja, entorno=entorno)[0] == 2, (nombre, texto[:40])
            pregunta = _razon(correr(comitea, entorno=entorno))
            assert pregunta and pregunta == _razon(correr(comitea, entorno={**entorno, "CLAUDE_PROJECT_DIR": str(inst)})), (nombre, pregunta)
            (inst / "workspace.config.json").write_text(config, encoding="utf-8")
            (inst / "workspace.local.json").write_text(local, encoding="utf-8")
        (inst / "workspace.config.json").unlink()
        assert correr(empuja, entorno=entorno) == (0, "", b""), "una instancia que ya no existe no frena"


def test_una_instancia_registrada_y_sin_aceptar_no_apaga_el_guard_ni_con_la_config_rota():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        limpio = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=limpio)
        entorno = {**ENTORNO, "HOME": str(base), "USERPROFILE": str(base), "CLAUDE_PROJECT_DIR": str(repo)}
        apagado = {**json.loads((inst / "workspace.config.json").read_text(encoding="utf-8")), "disabled_hooks": ["guard_comandos"]}
        (base / ".odd-ws").mkdir(exist_ok=True)
        (base / ".odd-ws" / "instancias.json").write_text(json.dumps({"version": 1, "repos": {str(repo): str(inst)}}), encoding="utf-8")
        lista = base / ".odd-ws" / "aceptadas.json"
        (inst / "workspace.config.json").write_text(json.dumps(apagado), encoding="utf-8")
        for local in ((inst / "workspace.local.json").read_text(encoding="utf-8"), '{"repos": {}}'):
            (inst / "workspace.local.json").write_text(local, encoding="utf-8")
            lista.write_text('{"version": 1, "instancias": []}', encoding="utf-8")
            assert correr(evento("git reset --hard", cwd=str(repo)), entorno=entorno)[0] == 2, local
            lista.write_text(json.dumps({"version": 1, "instancias": [os.path.realpath(inst)]}), encoding="utf-8")
            assert correr(evento("git reset --hard", cwd=str(repo)), entorno=entorno) == (0, "", b""), ("control: aceptada, lo apaga", local)


def test_un_valor_del_registro_por_junction_o_en_otra_grafia_da_lo_mismo_que_claude_project_dir_igual_escrito():
    if os.name != "nt":
        print("      (sin junctions ni grafías de mayúsculas fuera de Windows: prueba omitida)")
        return
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        sin_git = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        aislado = dict(sin_git, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(base / "gitconfig"),
                       GIT_CONFIG_SYSTEM=str(base / "gitconfig-sistema"))
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True, env=aislado)
        home = base / "home"
        (home / ".odd-ws").mkdir(parents=True)
        proceso = {k: v for k, v in aislado.items() if k not in ("CLAUDE_PROJECT_DIR", "CODEX_THREAD_ID", "PI_SESSION_ID",
                                                                  "PYTHONDONTWRITEBYTECODE")}
        proceso.update(USERPROFILE=str(home), HOME=str(home))
        enlace = base / "enlace-inst"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(enlace), str(inst)], capture_output=True, check=True)

        def hook(host, comando, entorno=proceso):
            e = evento_pi(comando, repo) if host == "pi" else evento(comando, cwd=str(repo))
            r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO), "--host", host],
                               input=json.dumps(e).encode("utf-8"), capture_output=True, env=entorno, cwd=str(repo),
                               timeout=ESPERA_DEL_PROCESO)
            return r.returncode, r.stdout.decode("utf-8"), r.stderr

        try:
            for valor in (enlace, Path(str(inst).upper())):
                registro = {"version": 1, "repos": {str(repo): str(valor)}}
                (home / ".odd-ws" / "instancias.json").write_text(json.dumps(registro), encoding="utf-8")
                for host in ("claude-code", "codex", "pi"):
                    for comando in ("git reset --hard", "echo x > db/a.sql", "git status"):
                        desde_el_repo = hook(host, comando)
                        assert desde_el_repo == hook(host, comando, dict(proceso, CLAUDE_PROJECT_DIR=str(valor))), (valor, host, comando)
                codigo, salida, error = hook("claude-code", "git reset --hard")
                assert codigo == 2 and "git reset --hard" in error.decode("utf-8"), (valor, codigo, salida, error)
        finally:
            os.rmdir(enlace)

def por_la_shell(comando, inst, cwd, herramienta="Bash", **extra):
    return correr(evento(comando, cwd=str(cwd), herramienta=herramienta, **extra), entorno=entorno_de(inst))


def bloqueo_de_capa(salida):
    codigo, texto, error = salida
    if codigo != 2 or texto:
        return None
    return error.decode("utf-8", "replace")


def test_capa_el_principal_no_escribe_un_archivo_de_capa_por_la_shell():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        absoluta = fw(repo / "db" / "a.sql")
        casos = [
            ("echo x > db/a.sql", "Bash"),
            ("echo x >> db/a.sql", "Bash"),
            ("printf x | tee db/a.sql", "Bash"),
            ("cp /otra/p.sql db/a.sql", "Bash"),
            ("mv /otra/p.sql db/a.sql", "Bash"),
            ("cp /otra/p.sql db/", "Bash"),
            ("mv /otra/p.sql db", "Bash"),
            ("Copy-Item /otra/p.sql -Destination db", "PowerShell"),
            ("sed -i s/a/b/ db/a.sql", "Bash"),
            ("perl -pi -e s/a/b/ db/a.sql", "Bash"),
            ("python3 -c \"open('db/a.sql','w').write('x')\"", "Bash"),
            ("python3 - <<'EOF'\nopen('db/a.sql','w').write('x')\nEOF", "Bash"),
            ("cat > db/a.sql <<'EOF'\nselect 1\nEOF", "Bash"),
            ("bash -c \"echo x > db/a.sql\"", "Bash"),
            ("cd db && echo x > a.sql", "Bash"),
            ("echo x > " + absoluta, "Bash"),
            ("Set-Content db/a.sql x", "PowerShell"),
            ("'x' | Out-File db/a.sql", "PowerShell"),
            ("'x' > db/a.sql", "PowerShell"),
            ("Copy-Item /otra/p.sql db/a.sql", "PowerShell"),
            ("New-Item db/a.sql -Value x", "PowerShell"),
            ("[IO.File]::WriteAllText('" + absoluta + "','x')", "PowerShell"),
            ("@'\nselect 1\n'@ | Set-Content db/a.sql", "PowerShell"),
            ("Set-Content -Encoding UTF8 -Path db/a.sql -Value $s", "PowerShell"),
            ("$sql | Set-Content -Encoding UTF8 -Path db/a.sql", "PowerShell"),
            ("Set-Content -Value x -Path db/a.sql", "PowerShell"),
            ("Set-Content -LiteralPath db/a.sql -Value x", "PowerShell"),
            ("Set-Content -Path:db/a.sql -Value x", "PowerShell"),
            ("Add-Content -Value $x -Path db/a.sql", "PowerShell"),
            ("'x' | Out-File -Encoding utf8 db/a.sql", "PowerShell"),
            ("Out-File -Width 200 -FilePath db/a.sql", "PowerShell"),
            ("New-Item -ItemType File -Path db/x.sql -Value 'x'", "PowerShell"),
            ("New-Item -Path db -Name c.sql -Value x", "PowerShell"),
            ("python3 -c \"import shutil; shutil.copy('/otra/p.sql','db/a.sql')\"", "Bash"),
            ("python3 -c \"from pathlib import Path; Path('db/a.sql').write_text('x')\"", "Bash"),
            ("python3 -c \"p='db/a.sql'; open(p,'w').write('x')\"", "Bash"),
        ]
        if NT:
            casos += [("Set-Content db\\a.sql x", "PowerShell"), ("cmd /c \"echo x > db\\a.sql\"", "PowerShell")]
        pasaron = [comando for comando, herramienta in casos if bloqueo_de_capa(por_la_shell(comando, inst, repo, herramienta)) is None]
        assert not pasaron, "no se bloquearon: %r" % pasaron
        assert bloqueo_de_capa(por_la_shell("echo x > " + absoluta, inst, inst)) is not None, "desde la raíz de la instancia"


def test_capa_el_principal_si_puede_lo_que_no_deja_contenido_nuevo_en_la_capa():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        scratch = RAIZ_SCRATCH + "/sesion/a.sql"
        casos = [
            ("echo x > README.md", "Bash"),
            ("echo x > " + scratch, "Bash"),
            ("echo x > /otra/a.sql", "Bash"),
            ("cat db/a.sql", "Bash"),
            ("rm db/a.sql", "Bash"),
            ("rm -f db/a.sql", "Bash"),
            ("truncate -s 0 db/a.sql", "Bash"),
            ("touch db/a.sql", "Bash"),
            ("mv db/a.sql " + scratch, "Bash"),
            ("git mv db/a.sql db/b.sql", "Bash"),
            ("Get-Content db/a.sql", "PowerShell"),
            ("Remove-Item db/a.sql", "PowerShell"),
            ("Clear-Content db/a.sql", "PowerShell"),
            ("python3 -c \"s=open('db/a.sql').read(); open('/otra/x.txt','w').write(s)\"", "Bash"),
            ("python3 -c \"import os; os.rename('db/a.sql','db/a.txt')\"", "Bash"),
            ("python3 - <<'EOF'\nfrom pathlib import Path\nrep=[p.read_text() for p in Path('db').glob('*.sql')]\n"
             "Path('reporte.txt').write_text(str(len(rep)))\nEOF", "Bash"),
        ]
        frenados = [(comando, salida) for comando, herramienta in casos
                    for salida in [por_la_shell(comando, inst, repo, herramienta)] if salida != (0, "", b"")]
        assert not frenados, frenados


def test_capa_en_un_writer_decide_writer_guard_y_otro_subagente_se_bloquea():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        assert por_la_shell("echo x > db/a.sql", inst, repo, agent_type="writer-sql") == (0, "", b"")
        assert bloqueo_de_capa(por_la_shell("echo x > db/a.sql", inst, repo, agent_type="Explore")) is not None


def test_capa_el_taller_de_la_instancia_tambien_es_capa():
    with carpeta() as base:
        inst, _repo = instancia_con_capa(base)
        assert bloqueo_de_capa(por_la_shell("echo x > taller/a.sql", inst, inst)) is not None
        assert por_la_shell("echo x > notas/a.sql", inst, inst) == (0, "", b"")


def test_capa_el_mensaje_nombra_el_archivo_y_manda_a_la_herramienta_de_edicion():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        mensaje = bloqueo_de_capa(por_la_shell("echo x > db/a.sql", inst, repo))
        assert mensaje == ("odd-ws frenó el comando y no se escribió nada: iba a escribir db/a.sql desde la terminal, y ahí no se revisan las reglas de «sql». Tú no "
                           "tienes que hacer nada.\nAgente: escríbelo con Edit o Write. Para mover o renombrar un archivo que ya está en git, usa `git mv`."
                           + cita("echo x > db/a.sql") + "\n"), mensaje


def test_capa_codex_y_pi_tambien_bloquean():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        codex = correr(evento("echo x > db/a.sql", cwd=str(repo)), entorno=entorno_de(inst), host="codex")
        assert "a.sql" in (negado_en_codex(codex) or "") and "Agente: escríbelo con apply_patch." in negado_en_codex(codex), codex
        pi = {"type": "tool_call", "toolName": "bash", "input": {"command": "echo x > db/a.sql"},
              "ctx": {"cwd": str(repo), "sessionId": "s1", "hasUI": False, "mode": "rpc"},
              "oddWs": {"agent": None, "agentId": None, "lastAssistantMessage": "", "continued": False}}
        codigo, texto, _ = correr(pi, entorno=entorno_de(inst), host="pi")
        accion = json.loads(texto) if codigo == 0 and texto else {}
        assert accion.get("accion") == "bloquear" and "a.sql" in accion.get("texto", ""), (codigo, texto)


def test_capa_con_la_config_rota_no_se_puede_clasificar_y_deja_pasar():
    with carpeta() as base:
        inst = instancia(base, "{ rota")
        assert correr(evento("echo x > db/a.sql", cwd=str(base)), entorno=entorno_de(inst)) == (0, "", b"")


def no_lo_ve(casos, control):
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        (repo / "db" / "existe").mkdir()
        assert bloqueo_de_capa(por_la_shell(control[0], inst, repo, control[1])) is not None, "control: %r" % (control,)
        frenados = [(comando, salida) for comando, herramienta in casos
                    for salida in [por_la_shell(comando, inst, repo, herramienta)] if salida != (0, "", b"")]
        assert not frenados, frenados


def test_capa_ve_una_ruta_que_llega_por_una_variable_del_mismo_comando():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        for comando, herramienta in (("F=db/a.sql; echo x > $F", "Bash"), ("D=db; cat > \"$D/a.sql\" <<'E'\nx\nE", "Bash"), ("$f = 'db/a.sql'; Set-Content $f x", "PowerShell"),
                                     ("'x' | Tee-Object -FilePath db/a.sql", "PowerShell")):
            assert bloqueo_de_capa(por_la_shell(comando, inst, repo, herramienta)) is not None, comando
        assert por_la_shell("F=db/a.sql; cat $F", inst, repo, "Bash") == (0, "", b"")


def test_capa_no_ve_una_ruta_calculada_un_io_file_con_ruta_compuesta_ni_un_script():
    no_lo_ve([("F=$(echo db/a.sql); echo x > $F", "Bash"), ("for F in db/a.sql; do echo x > $F; done", "Bash"),
              ("[IO.File]::WriteAllText((Join-Path $PWD 'db/a.sql'), 'x')", "PowerShell"), ("python gen.py", "Bash")],
             ("echo x > db/a.sql", "Bash"))


@contextlib.contextmanager
def con_el_proceso_en(ruta):
    previa = os.getcwd()
    os.chdir(ruta)
    try:
        yield
    finally:
        os.chdir(previa)


TEMPORAL_DE_LA_SESION = TEMP if NT else "/tmp/sesion-ana"


def temporales(valor):
    return {"TMPDIR": valor, "TMP": valor, "TEMP": valor}


def frenados_en(inst, repo, casos, entorno, host="claude-code"):
    with con_el_proceso_en(repo):
        return [comando for comando, herramienta in casos
                if bloqueo_de_capa(correr(evento(comando, cwd=str(repo), herramienta=herramienta), entorno=entorno, host=host))]


def test_capa_sin_reglas_se_puede_escribir_por_la_shell_y_con_la_primera_regla_deja_de_poderse():
    import matriz
    from odd_ws import capas

    cabecera = ",".join(matriz.ENCABEZADO) + "\n"
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        config = json.loads((inst / "workspace.config.json").read_text(encoding="utf-8"))
        config["layers"]["sql"]["rule_prefix"] = "SQL"
        (inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        ruta_matriz, skill = inst / capas.MATRIZ, inst / capas.skill("sql")
        for ruta in (ruta_matriz, skill):
            ruta.parent.mkdir(parents=True, exist_ok=True)

        def frenados(comandos=("echo x > db/a.sql", "cat > db/a.sql <<'EOF'\nselect 1\nEOF", "sed -i s/a/b/ db/a.sql", "cp /otra/p.sql db/")):
            return [comando for comando in comandos if bloqueo_de_capa(por_la_shell(comando, inst, repo)) is not None]

        assert len(frenados()) == 4, "sin matriz no se sabe si hay reglas: como antes"
        ruta_matriz.write_text(cabecera, encoding="utf-8")
        assert frenados() == [], "una capa vacía no tiene nada que cargar"
        relleno = (PLUGIN / "plantillas" / "capa.md").read_text(encoding="utf-8").replace("{{capa}}", "sql")
        skill.write_text(relleno, encoding="utf-8")
        assert frenados() == [], "el relleno de la plantilla no es una regla"
        ruta_matriz.write_text(cabecera + "SQL-01,memoria:nota,CE,chequeo,WARNING,,Sin SELECT *,una nota\n", encoding="utf-8")
        assert len(frenados()) == 4, "con un chequeo en la matriz vuelve a frenar"
        ruta_matriz.write_text("esto no es una matriz\n", encoding="utf-8")
        assert len(frenados()) == 4, "una matriz rota no quita el freno"
        ruta_matriz.write_text(cabecera, encoding="utf-8")
        abre, cierra = capas.MARCA_ABRE, capas.MARCA_CIERRA
        skill.write_text("%s\n- Nunca borres una tabla.\n%s\n" % (abre, cierra), encoding="utf-8")
        assert len(frenados()) == 4, "con un no negociable vuelve a frenar"
        config["layers"]["doc"] = {"extensions": [".md"], "repos": ["app"], "rule_prefix": "DOC"}
        (inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        assert frenados(["echo x > db/a.md"]) == [], "la otra capa no tiene reglas"
        assert len(frenados(["echo x > db/a.md && echo x > db/a.sql"])) == 1, "se miran todos los archivos que escribe"
        skill.write_bytes(b"\xff\xfe\xff no es utf-8")
        assert len(frenados()) == 4, "si no se puede leer, frena"


def test_capa_una_escritura_en_la_carpeta_temporal_no_es_del_repo():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        casos = [('git show main:db/a.sql > "$TMPDIR/a-main.sql"', "Bash"),
                 ("git show main:db/a.sql > $TMPDIR/a-main.sql", "Bash"),
                 ('cp db/a.sql "${TMPDIR}/a.sql"', "Bash"),
                 ('cp db/a.sql "$TMPDIR"/', "Bash"),
                 ('cd db && cat a.sql > "$TMP/a.sql"', "Bash"),
                 ('mv db/a.sql "$TEMP/sub/a.sql"', "Bash"),
                 ('python3 -c "open(\\"$TMPDIR/a.sql\\",\\"w\\").write(\\"x\\")"', "Bash")]
        en_powershell = [('git show main:db/a.sql | Set-Content -Path "$env:TEMP\\a-main.sql"', "PowerShell"),
                         ("'x' > ${env:TMP}/a.sql", "PowerShell"),
                         ('Copy-Item db/a.sql -Destination "$env:TMPDIR\\a.sql"', "PowerShell")]
        entorno = entorno_de(inst, **temporales(TEMPORAL_DE_LA_SESION))
        assert not frenados_en(inst, repo, casos, entorno)
        assert frenados_en(inst, repo, en_powershell, entorno) == [c for c, _ in en_powershell], "un .ps1 cambia $env: sin nombrarla"
        assert frenados_en(inst, repo, [("echo x > db/a.sql", "Bash")], entorno), "control"
        enlaces = [('ln db/a.sql "$TMPDIR/a.sql"; echo x > "$TMPDIR/a.sql"', "Bash"),
                   ('ln -s /c/repo/db "$TMP/x"; echo x > "$TMP/x/a.sql"', "Bash"),
                   ('cp -s db/a.sql "$TEMP/a.sql" && echo x > "$TEMP/a.sql"', "Bash")]
        assert frenados_en(inst, repo, enlaces, entorno) == [c for c, _ in enlaces], "un enlace en la carpeta temporal escribe en el repo"


def test_capa_sin_TMPDIR_en_el_hook_solo_claude_code_en_windows_lo_lee_como_su_bash():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        casos = [('git show main:db/a.sql > "$TMPDIR/a-main.sql"', "Bash")]
        entorno = entorno_de(inst)
        assert "TMPDIR" not in entorno
        assert bool(frenados_en(inst, repo, casos, entorno)) is not NT, "en Windows es el %TEMP%; fuera de Windows no se sabe"
        assert frenados_en(inst, repo, casos, entorno_de(inst, CLAUDE_CODE_TMPDIR=TEMPORAL_DE_LA_SESION)), "con la variable, falla cerrada"
        assert frenados_en(inst, repo, [('Set-Content -Path "$env:TMPDIR/a.sql" -Value x', "PowerShell")], entorno)
        with con_el_proceso_en(repo):
            assert "a-main.sql" in (negado_en_codex(correr(evento(casos[0][0], cwd=str(repo)), entorno=entorno, host="codex")) or "")
            codigo, texto, _ = correr(evento_pi(casos[0][0], repo), entorno=entorno, host="pi")
        assert codigo == 0 and json.loads(texto).get("accion") == "bloquear", "otro host no documenta su TMPDIR: %r" % texto


def test_capa_una_variable_que_no_se_puede_leer_bloquea_como_antes():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        casos = [('echo x > "$PWD/db/a.sql"', "Bash"),
                 ('echo x > "${HOME}/db/a.sql"', "Bash"),
                 ('echo x > "$X/db/a.sql"', "Bash"),
                 ('TMPDIR=db; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('export TMPDIR=db && echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('read TMPDIR; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('for TMPDIR in db; do echo x > "$TMPDIR/a.sql"; done', "Bash"),
                 ('export TMP"DIR"=db && echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('printf -v TMP\\DIR db; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('pon TMP"DIR" db; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('. ./entorno.sh && echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('source entorno.sh; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('c=ex; ${c}port {TMP,X}DIR=db; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('echo x > "${TMPDIR:-db}/a.sql"', "Bash"),
                 ('unset TMPDIR; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ('./entorno.ps1; Set-Content -Path "$env:TEMP/a.sql" -Value x', "PowerShell"),
                 ("[Environment]::SetEnvironmentVariable('TE'+'MP', 'db'); Set-Content -Path \"$env:TEMP/a.sql\" -Value x", "PowerShell"),
                 ("echo x > '$TMPDIR/db/a.sql'", "Bash"),
                 ('echo x > \\$TMPDIR/db/a.sql; echo y > "$TMPDIR/db/a.sql"', "Bash"),
                 ('echo x > $TMPDIR\\db/a.sql', "Bash"),
                 ("echo x > \"$(cat > '$TMPDIR/db/a.sql')\"", "Bash"),
                 ("bash -c 'echo x > \"$TMPDIR/db/a.sql\"'", "Bash"),
                 ("python3 -c 'open(\"$TMPDIR/db/a.sql\",\"w\")'", "Bash"),
                 ("cat <<'EOF' | bash\necho x > \"$TMPDIR/db/a.sql\"\nEOF", "Bash"),
                 ("# it's\necho x > '$TMPDIR/db/a.sql'", "Bash"),
                 ("echo \"${x:-'}\" > '$TMPDIR/db/a.sql'", "Bash"),
                 ("cmd /c --% echo x > $env:TEMP/db/a.sql", "PowerShell"),
                 ("# it's\nSet-Content -Path '$env:TEMP/db/a.sql' -Value x", "PowerShell"),
                 ('$env:TEMP = "db"; Set-Content -Path "$env:TEMP/a.sql" -Value x', "PowerShell"),
                 ('Set-Item env:TEMP db; Set-Content -Path "$env:TEMP/a.sql" -Value x', "PowerShell"),
                 ("Set-Content -Path '$env:TEMP/db/a.sql' -Value x", "PowerShell"),
                 ('Set-Content -Path "$TEMP/db/a.sql" -Value x', "PowerShell"),
                 ('Set-Content -Path "$(Set-Content \'$env:TEMP/db/a.sql\' x)" -Value x', "PowerShell")]
        pasaron = [comando for comando, _ in casos if comando not in frenados_en(inst, repo, casos, entorno_de(inst, **temporales(
            TEMPORAL_DE_LA_SESION)))]
        assert not pasaron, "no se bloquearon: %r" % pasaron


def test_capa_una_variable_temporal_que_apunta_a_un_repo_bloquea_desde_cualquier_carpeta():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst, **temporales(str(repo / "db")))
        casos = [('echo x > "$TMPDIR/a.sql"', "Bash"), ("cp /otra/p.sql ${TMP}/a.sql", "Bash"),
                 ('Set-Content -Path "$env:TEMP\\a.sql" -Value x', "PowerShell")]
        assert frenados_en(inst, base, casos, entorno) == [c for c, _ in casos]
        mensaje = bloqueo_de_capa(correr(evento(casos[0][0], cwd=str(base)), entorno=entorno))
        assert mensaje and "iba a escribir $TMPDIR/a.sql desde la terminal, y ahí no se revisan las reglas de «sql»" in mensaje, mensaje
        if NT:
            sin_tmpdir = entorno_de(inst, TEMP=str(repo / "db"), TMP=str(repo / "db"))
            assert frenados_en(inst, base, casos[:1], sin_tmpdir) == [casos[0][0]], "el %TEMP% que toma en su lugar también"


def test_capa_una_ruta_temporal_que_sube_hasta_el_repo_bloquea():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        casos = [('echo x > "$TMPDIR/../app/db/a.sql"', "Bash"),
                 ('echo x > "$TMPDIR/x\\..\\..\\app\\db\\a.sql"', "Bash"),
                 ('d=$(mktemp -d); echo x > "$d/x\\..\\..\\..\\app\\db\\a.sql"', "Bash")]
        entorno = entorno_de(inst, **temporales(str(base / "systmp")))
        assert frenados_en(inst, repo, casos, entorno) == [c for c, _ in casos]


DE_MKTEMP = [("d=$(mktemp -d); printf 'export const x = 1\\n' > \"$d/bad.sql\"; npx oxlint \"$d\"", "Bash"),
             ("d=$(mktemp -d); echo 'read it, then export . it' > \"$d/notas.sql\"", "Bash"),
             ('d="$(mktemp -d)" && cp db/a.sql "$d/a.sql"', "Bash"),
             ('tmp=$( mktemp -dq )\ngit show main:db/a.sql > "${tmp}/a-main.sql"', "Bash"),
             ("d=$(mktemp -d -t) || exit 1; git show main:db/a.sql > $d/sub/a.sql", "Bash"),
             ('d=$(mktemp --directory --quiet)\ncp db/a.sql "$d/a.sql" && ls "$TMPDIR"', "Bash"),
             ('d=$(mktemp -d); echo x > $d/*.sql', "Bash"),
             ('d=$(mktemp -d)\r\necho x > "$d/a.sql"', "Bash"),
             ('d=$(mktemp -d); cd db; echo x > "$d/a.sql"', "Bash")]


def test_capa_una_ruta_que_sale_de_mktemp_no_es_del_repo():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst, **temporales(TEMPORAL_DE_LA_SESION))
        assert not frenados_en(inst, repo, DE_MKTEMP, entorno)
        sin_mktemp = [(comando.replace("mktemp", "echo db"), herramienta) for comando, herramienta in DE_MKTEMP]
        assert frenados_en(inst, repo, sin_mktemp, entorno) == [c for c, _ in sin_mktemp], "control: la misma forma sin mktemp"


def test_capa_mktemp_con_TMPDIR_dentro_de_un_repo_o_sin_leerlo_bloquea():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        frenados = frenados_en(inst, base, DE_MKTEMP[:1], entorno_de(inst, **temporales(str(repo / "db"))))
        assert frenados == [DE_MKTEMP[0][0]], "mktemp crea la carpeta dentro de TMPDIR"
        mensaje = bloqueo_de_capa(correr(evento(DE_MKTEMP[0][0], cwd=str(base)), entorno=entorno_de(inst, **temporales(str(repo / "db")))))
        assert mensaje and "iba a escribir $d/bad.sql desde la terminal, y ahí no se revisan las reglas de «sql»" in mensaje, mensaje
        sin_tmpdir = entorno_de(inst)
        assert bool(frenados_en(inst, repo, DE_MKTEMP[:1], sin_tmpdir)) is not NT, "sin TMPDIR solo Claude Code en Windows lo lee"
        if NT:
            en_el_repo = entorno_de(inst, TEMP=str(repo / "db"), TMP=str(repo / "db"))
            assert frenados_en(inst, base, DE_MKTEMP[:1], en_el_repo) == [DE_MKTEMP[0][0]], "el %TEMP% que toma en su lugar también"
        with con_el_proceso_en(repo):
            assert "bad.sql" in (negado_en_codex(correr(evento(DE_MKTEMP[0][0], cwd=str(repo)), entorno=sin_tmpdir, host="codex")) or "")


def test_capa_una_variable_de_mktemp_que_no_se_puede_seguir_bloquea_como_antes():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        casos = [('d=$(mktemp -d); d=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); read d; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); printf -v d db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); for d in db; do echo x > "$d/a.sql"; done', "Bash"),
                 ('d=$(mktemp -d); : ${d:=db}; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); d+=/../db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); source x.sh; echo x > "$d/a.sql"', "Bash"),
                 ("d=$(mktemp -d); 'eval' \"$(cat x)\"; echo x > \"$d/a.sql\"", "Bash"),
                 ('d=$(mktemp -d); ev"al" d=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); export "d"=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); declare -n r=d; r=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); x=d; declare "$x"=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); f() { d=db; }; f; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); read ? < x.txt; echo x > "$d/a.sql"', "Bash"),
                 ("d=$(mktemp -d); 'read' ? < x.txt; echo x > \"$d/a.sql\"", "Bash"),
                 ('d=$(mktemp -d); declare -n r; read r < x.txt; r=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); print -v ? db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); x=(?); : ${(P)x::=db}; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); ln db/a.sql "$d/a.sql"; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); ln -s /c/repo/db "$d/x"; echo x > "$d/x/a.sql"', "Bash"),
                 ('d=$(mktemp -d); cp -l db/a.sql "$d/a.sql"; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); cp --symbolic-link db/a.sql "$d/a.sql"; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); cmd //c mklink /d "$d\\x" db; echo x > "$d/x/a.sql"', "Bash"),
                 ('d=$(mktemp -d); printf "-v " ?; echo x > "$d/a.sql"', "Bash"),
                 ("d=$(mktemp -d); PS4='${ read ?; }'; set -x; echo x > \"$d/a.sql\"", "Bash"),
                 ("d=$(mktemp -d); PS4=$'\\x24{ read ?; }'; set -x; echo x > \"$d/a.sql\"", "Bash"),
                 ('d=$(mktemp -d); export TMPDIR=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d); echo x > "$d/../db/a.sql"', "Bash"),
                 ('d=$(mktemp -d); echo x > "$d\\a.sql"', "Bash"),
                 ('d=$(mktemp -d); e=db; echo x > "$e/a.sql"', "Bash"),
                 ('d=$(mktemp -d); echo x > "$e/a.sql"', "Bash"),
                 ('d=$(mktemp -d); echo x > "$d/$(echo a).sql"', "Bash"),
                 ('d=db; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(echo db); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d -p db); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d --tmpdir=db); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d --tmpdir); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d db/XXXXXX); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d XXXXXX); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(TMPDIR=db mktemp -d); echo x > "$d/a.sql"', "Bash"),
                 ('d=`mktemp -d`; echo x > "$d/a.sql"', "Bash"),
                 ('cd db && d=$(mktemp -d); echo x > "$d/a.sql"', "Bash"),
                 ('true || d=$(mktemp -d); echo x > "$d/a.sql"', "Bash"),
                 ('(d=$(mktemp -d)); echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d) true; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d) | cat; echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d) & echo x > "$d/a.sql"', "Bash"),
                 ('d=$(mktemp -d) # nota\necho x > "$d/a.sql"', "Bash"),
                 ('PWD=$(mktemp -d); cd db; echo x > "$PWD/a.sql"', "Bash"),
                 ('_=$(mktemp -d); cd db; echo x > "$_/a.sql"', "Bash"),
                 ('status=$(mktemp -d); echo x > "$status/a.sql"', "Bash"),
                 ('pipestatus=$(mktemp -d); true; echo x > "$pipestatus/a.sql"', "Bash"),
                 ('d=$(mktemp -d); Set-Content -Path "$d/a.sql" -Value x', "PowerShell"),
                 ('$d = mktemp -d; Set-Content -Path "$d/a.sql" -Value x', "PowerShell")]
        pasaron = [comando for comando, _ in casos if comando not in frenados_en(inst, repo, casos, entorno_de(inst, **temporales(
            TEMPORAL_DE_LA_SESION)))]
        assert not pasaron, "no se bloquearon: %r" % pasaron


def test_capa_un_enlace_con_ruta_en_mayusculas_de_python_o_de_powershell_en_la_carpeta_temporal_bloquea():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst, **temporales(TEMPORAL_DE_LA_SESION))
        enlaces = [('/bin/ln db/a.sql "$TMPDIR/a.sql"; echo x > "$TMPDIR/a.sql"', "Bash"),
                   ('/usr/bin/cp -l db/a.sql "$TMPDIR/a.sql"; echo x > "$TMPDIR/a.sql"', "Bash"),
                   ('LN -s /c/repo/db "$TMP/x"; echo x > "$TMP/x/a.sql"', "Bash"),
                   ('cmd //c MKLINK /H "$TMPDIR/a.sql" db/a.sql; echo x > "$TMPDIR/a.sql"', "Bash"),
                   ('python3 -c "import os; os.link(\'db/a.sql\', \'$TMPDIR/a.sql\')"; echo x > "$TMPDIR/a.sql"', "Bash"),
                   ('python3 -c "import os; os.symlink(\'/c/repo/db\', \'$TMPDIR/x\')"; echo x > "$TMPDIR/x/a.sql"', "Bash"),
                   ("powershell -c 'New-Item -ItemType HardLink -Path C:/t/a.sql -Target db/a.sql'; echo x > \"$TEMP/a.sql\"", "Bash"),
                   ("pwsh -c 'New-Item -ItemType SymbolicLink -Path C:/t/x -Target C:/repo/db'; echo x > \"$TEMP/x/a.sql\"", "Bash"),
                   ("powershell -c 'New-Item -ItemType Junction -Path C:/t/x -Target C:/repo/db'; echo x > \"$TMP/x/a.sql\"", "Bash"),
                   ('d=$(mktemp -d); /bin/ln db/a.sql "$d/a.sql"; echo x > "$d/a.sql"', "Bash"),
                   ('d=$(mktemp -d); cmd //c MKLINK /d "$d/x" db; echo x > "$d/x/a.sql"', "Bash"),
                   ('d=$(mktemp -d); python3 -c "import os; os.link(\'db/a.sql\', \'$d/a.sql\')"; echo x > "$d/a.sql"', "Bash"),
                   ('d=$(mktemp -d); powershell -c "New-Item -ItemType HardLink -Path $d/a.sql -Target db/a.sql"; echo x > "$d/a.sql"',
                    "Bash")]
        assert frenados_en(inst, repo, enlaces, entorno) == [c for c, _ in enlaces]
        assert not frenados_en(inst, repo, [('cp db/a.sql "$TMPDIR/link.sql"', "Bash"), ('cp db/LN.sql "$TMPDIR/a.sql"', "Bash"),
                                            ('d=$(mktemp -d); cp db/a.sql "$d/a.sql"; ls /usr/bin', "Bash")], entorno)


def test_capa_no_ve_un_enlace_en_codigo_literal_de_otro_lenguaje_ni_hacia_una_ruta_temporal_literal():
    with carpeta() as base:
        inst, repo = instancia_con_capa(base)
        entorno = entorno_de(inst, **temporales(TEMPORAL_DE_LA_SESION))
        no_ve = [('d=$(mktemp -d); cd "$d"; python3 -c \'import os; os.link("/c/repo/db/a.sql", "a.sql")\'; echo x > "$d/a.sql"',
                  "Bash"),
                 ('python3 -c "from pathlib import Path; Path(\'$TMPDIR/x\').symlink_to(\'/c/repo/db\')"; echo x > "$TMPDIR/x/a.sql"',
                  "Bash"),
                 ('node -e "require(\'fs\').linkSync(\'db/a.sql\', \'$TMPDIR/a.sql\')"; echo x > "$TMPDIR/a.sql"', "Bash"),
                 ("ln db/a.sql /tmp/a.sql; echo x > /tmp/a.sql", "Bash")]
        assert not frenados_en(inst, repo, no_ve, entorno)
        assert frenados_en(inst, repo, [("echo x > db/a.sql", "Bash")], entorno), "control"


def test_capa_no_ve_las_escrituras_de_git():
    no_lo_ve([("git checkout -- db/a.sql", "Bash"), ("git apply cambio.patch", "Bash")], ("echo x > db/a.sql", "Bash"))


def test_capa_no_ve_xcopy_ni_robocopy_hacia_una_carpeta_ni_los_lotes_de_xargs_y_find_exec():
    no_lo_ve([("xcopy C:/otra/p.sql db/", "PowerShell"), ("robocopy C:/otra db p.sql", "PowerShell"),
              ("ls /otra/*.sql | xargs -I{} cp {} db/", "Bash"), ("find /otra -name '*.sql' -exec cp {} db/ \\;", "Bash")],
             ("Copy-Item /otra/p.sql db/a.sql", "PowerShell"))


def test_capa_no_ve_una_carpeta_destino_que_todavia_no_existe():
    no_lo_ve([("mkdir -p db/nueva && cp /otra/p.sql db/nueva", "Bash")], ("cp /otra/p.sql db/existe", "Bash"))


def test_capa_no_ve_la_copia_recursiva_de_una_carpeta():
    no_lo_ve([("cp -r /otra/sql db", "Bash"), ("Copy-Item -Recurse /otra/sql db", "PowerShell")], ("cp /otra/p.sql db/", "Bash"))


def test_capa_no_ve_un_comando_con_mas_de_100_destinos():
    otros = " ".join("o%d.txt" % i for i in range(100))
    no_lo_ve([("echo x | tee %s db/a.sql" % otros, "Bash")], ("echo x | tee %s db/a.sql" % otros.rsplit(" ", 1)[0], "Bash"))


def test_capa_no_ve_las_herramientas_que_el_writer_tampoco_ve():
    no_lo_ve([("rsync /otra/p.sql db/a.sql", "Bash"), ("ln -s /otra/p.sql db/a.sql", "Bash"),
              ("curl -o db/a.sql https://example.invalid/a.sql", "Bash"), ("wget -O db/a.sql https://example.invalid/a.sql", "Bash"),
              ("Invoke-WebRequest https://example.invalid/a.sql -OutFile db/a.sql", "PowerShell"),
              ("tar -xf sql.tar -C db", "Bash"), ("unzip sql.zip -d db", "Bash"),
              ("patch db/a.sql cambio.patch", "Bash"), ("awk -i inplace '{print}' db/a.sql", "Bash"),
              ("cp --target-directory=db /otra/p.sql", "Bash"), ("mv -t db /otra/p.sql", "Bash")],
             ("cp /otra/p.sql db/a.sql", "Bash"))


def instancia_con_todo(base):
    app, db = base / "app", base / "equipo" / "db"
    (app / "db").mkdir(parents=True)
    db.mkdir(parents=True)
    inst = instancia(base, {"schema_version": 1, "repos": {"app": {}, "db": {"agent_readonly": True}},
                            "layers": {"sql": {"extensions": [".sql"], "repos": ["app"]}}})
    local = {"repos": {"app": {"path": str(app)}, "db": {"path": str(db)}}}
    (inst / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")
    return inst, app, db


def apagar(inst, valor):
    ruta = inst / "workspace.config.json"
    config = json.loads(ruta.read_text(encoding="utf-8"))
    config["disabled_hooks"] = valor
    ruta.write_text(json.dumps(config), encoding="utf-8")


def evento_pi(comando, cwd):
    return {"type": "tool_call", "toolName": "bash", "input": {"command": comando},
            "ctx": {"cwd": str(cwd), "sessionId": "s1", "hasUI": False, "mode": "rpc"},
            "oddWs": {"agent": None, "agentId": None, "lastAssistantMessage": "", "continued": False}}


def comandos_que_frena(inst, app, db):
    return [(evento("git push --force origin main", cwd=str(inst)), "block"), (evento("git reset --hard HEAD~1", cwd=str(inst)), "block"),
            (evento("echo x > db/a.sql", cwd=str(app)), "block"), (evento("git -C %s commit -m x" % fw(db), cwd=str(inst)), "ask")]


COMANDOS_EN_LA_RED = (("rm -rf {r}/app/dist", "Bash"), ("rm -rf {r}/app/dist/", "Bash"), ("cd {r}/app && rm -rf dist", "Bash"), ("rm {r}/x.sql", "Bash"),
                      ("cp a.sql {r}/x.sql", "Bash"), ("cp {r}/x.sql db/", "Bash"), ("mv db/a.sql {r}/copias", "Bash"), ("echo x > {r}/x.sql", "Bash"),
                      ("sed -i s/a/b/ {r}/x.sql", "Bash"), ("tee {r}/x.sql", "Bash"), ("git add {r}/x", "Bash"), ("git -C {r}/app add -A", "Bash"),
                      ("git -C {r}/app commit -am x", "Bash"), ("git -C {r}/app push", "Bash"), ("git --git-dir={r}/app/.git commit -m x", "Bash"),
                      ("git --git-dir {r}/app/.git --work-tree . add -A", "Bash"), ("cd {r}/app && git add -A && git commit -m x", "Bash"),
                      ("R={r}/app; cd \"$R\" && git add .", "Bash"), ("git commit -F {r}/m.txt", "Bash"), ("bash -c 'cp a.sql {r}/x.sql'", "Bash"),
                      ("cd {r}/app && gh pr create", "Bash"), ("ln -s {r}/app enlace", "Bash"), ("python {r}/x.py", "Bash"), ("cat {r}/x.sql", "Bash"),
                      ("Remove-Item -Recurse -Force {r}/dist", "PowerShell"), ("Copy-Item a.sql {r}/x.sql", "PowerShell"), ("Set-Content {r}/x.sql 'x'", "PowerShell"),
                      ("Set-Location {r}/app; git add -A", "PowerShell"), ("Get-ChildItem {r}/app | Remove-Item -Recurse", "PowerShell"))


def test_un_comando_con_una_ruta_de_red_no_sale_a_buscar_el_servidor_y_lo_que_se_frena_se_sigue_frenando():
    if not NT:
        return
    marca = "servidor-que-no-se-toca"
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        subprocess.run(["git", "init", "-q", str(app)], check=True, capture_output=True, env=entorno_git())
        for r in ("//%s/c" % marca, "\\\\%s\\c" % marca, "//?/UNC/%s/c" % marca):
            for plantilla, herramienta in COMANDOS_EN_LA_RED:
                for quien in ({}, {"agent_type": "writer-sql", "agent_id": "a1"}, {"agent_type": "writer-sin-capa", "agent_id": "a2"}):
                    comando = plantilla.format(r="'%s'" % r if "\\" in r and "'" not in plantilla and '"' not in plantilla else r)
                    e = evento(comando, cwd=str(app), herramienta=herramienta, session_id="s1", **quien)
                    with casa_de_pruebas.sin_tocar(marca) as tocados:
                        for modulo in (G, __import__("writer_guard")):
                            modulo.correr(modulo.hosts.adaptador("claude-code").leer(e) if modulo is not G else e, **({"raiz": str(inst)} if modulo is not G else {"entorno": entorno_de(inst)}))
                    assert tocados == [], (comando, quien, tocados)
        with casa_de_pruebas.sin_tocar(marca) as tocados:
            assert decision("rm -rf //%s/c/src" % marca, cwd=str(app)) == "block" and decision("git -C //%s/c push --force" % marca, cwd=str(app)) == "block"
        try:
            with casa_de_pruebas.sin_tocar(marca) as tocados:
                open("//%s/c/x" % marca)
        except OSError:
            pass
        assert tocados == [("open", "//%s/c/x" % marca)], "control positivo: el instrumento lo ve"


def test_con_un_recibo_abierto_un_commit_en_una_red_ajena_tampoco_la_toca():
    if not NT:
        return
    marca = "servidor-que-no-se-toca"
    with unidad() as u:
        u.escribir({"a.sql": "otro\n"})
        u.git("add", "-A")
        assert u.pregunta_en_claude("git commit -m x"), "control: aquí el recibo pregunta"
        for comando in ("cd //{0}/c/app && git commit -m x", "git -C //{0}/c/app commit -m x", "git --git-dir=//{0}/c/app/.git commit -m x",
                        "git --work-tree //{0}/c/app commit -am x", "git commit -m x -- //{0}/c/app/a.sql"):
            with casa_de_pruebas.sin_tocar(marca) as tocados:
                correr(evento(comando.format(marca), cwd=str(u.app)), entorno=u.entorno)
            assert tocados == [], (comando, tocados)


def test_un_repo_de_la_config_en_una_carpeta_compartida_se_cuida_igual():
    if not NT:
        return
    with unidad(con_recibo=False) as u:
        red = "//127.0.0.1/%s$%s" % (fw(u.app)[0], fw(u.app)[2:])
        if not os.path.isdir(red):
            return
        with open(u.base / "gitconfig", "a", encoding="utf-8") as archivo:
            archivo.write("[safe]\n\tdirectory = *\n")
        (u.inst / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": red}}}), encoding="utf-8")
        u.escribir({".env": "X=1\n"})
        for comando, cwd in (("git add .env", red), ("git add -A", red), ("git -C %s add %s/.env" % (red, red), u.inst), ("cd %s && git add ." % red, u.inst)):
            motivo = _pregunta(correr(evento(comando, cwd=str(cwd)), entorno=u.entorno))
            assert motivo and ".env" in motivo, (comando, motivo)


def test_apagado_en_disabled_hooks_deja_pasar_todo_en_los_tres_hosts():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        frenados = comandos_que_frena(inst, app, db)
        for e, _ in frenados:
            assert correr(e, entorno=entorno) != (0, "", b""), "control: %r" % e["tool_input"]
        libre = {host: correr(evento_pi("git status", inst) if host == "pi" else evento("git status", cwd=str(inst)),
                                entorno=entorno, host=host) for host in ("codex", "pi")}
        assert negado_en_codex(correr(frenados[0][0], entorno=entorno, host="codex")), "control en Codex"
        assert correr(evento_pi("git push --force origin main", inst), entorno=entorno, host="pi") != libre["pi"], "control en Pi"
        apagar(inst, ["guard_comandos"])
        for e, _ in frenados:
            assert correr(e, entorno=entorno) == (0, "", b""), e["tool_input"]
        assert correr(frenados[0][0], entorno=entorno, host="codex") == libre["codex"]
        assert correr(evento_pi("git push --force origin main", inst), entorno=entorno, host="pi") == libre["pi"]


def test_en_una_instancia_sin_aceptar_frena_lo_que_no_tiene_vuelta_atras_y_no_lee_ni_escribe_nada_de_ella():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        aceptadas = base / ".odd-ws" / "aceptadas.json"
        frenados = comandos_que_frena(inst, app, db)
        assert [correr(e, entorno=entorno) != (0, "", b"") for e, _ in frenados] == [True] * 4, "control: aceptada, frena los cuatro"
        aceptadas.write_text('{"version": 1, "instancias": []}', encoding="utf-8")
        antes = sorted(base.rglob("*"))
        for config in (None, ["guard_comandos"], "{roto"):
            if config == "{roto":
                (inst / "workspace.config.json").write_text(config, encoding="utf-8")
            elif config:
                apagar(inst, config)
            for e, _ in frenados[:2]:
                codigo, _, errores = correr(e, entorno=entorno)
                assert codigo == 2 and errores.startswith(FRENO.encode("utf-8")), (config, e["tool_input"], codigo, errores)
            for e, _ in frenados[2:]:
                assert correr(e, entorno=entorno) == (0, "", b""), ("lo que dice su config no cuenta", config, e["tool_input"])
            assert negado_en_codex(correr(frenados[0][0], entorno=entorno, host="codex")), config
            assert correr(evento_pi("git push --force origin main", inst), entorno=entorno, host="pi") \
                != correr(evento_pi("git status", inst), entorno=entorno, host="pi"), config
        assert sorted(base.rglob("*")) == antes, "no escribe nada"
        original, G.Protegidos.de_instancia = G.Protegidos.de_instancia, classmethod(lambda cls, raiz: 1 / 0)
        try:
            assert G.correr(frenados[0][0], entorno)[0] == 2, "no abre su config ni para saber si está rota"
        finally:
            G.Protegidos.de_instancia = original


def test_disabled_hooks_invalido_o_con_otros_hooks_no_apaga_guard_comandos():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        frenados = comandos_que_frena(inst, app, db)
        for valor in (["verificar_capa", "revisar_turno", "writer_guard", "writer_stop"], "guard_comandos", ["guard-comandos"], [3],
                      ["guard_comandos", "guard_comandos"], {"guard_comandos": True}):
            apagar(inst, valor)
            for e, esperado in frenados:
                codigo, texto, _ = correr(e, entorno=entorno_de(inst))
                assert (codigo == 2) if esperado == "block" else (codigo == 0 and "pregunta" in texto), (valor, e["tool_input"], texto)


def cita(comando):
    return "\nComando: «%s»" % comando


def _pregunta(salida):
    codigo, texto, error = salida
    if (codigo, error) != (0, b"") or not texto:
        return None
    hso = json.loads(texto)["hookSpecificOutput"]
    return hso["permissionDecisionReason"] if hso["permissionDecision"] == "ask" else None


def test_code_mode_un_push_que_llega_compuesto_desde_un_script_sigue_preguntando_o_bloqueando():
    with mundo() as m:
        entorno, db = entorno_de(m.inst), m.repos["db"]
        for comando, cwd in (("cd 'db' && git push -u origin F_x", m.equipo), ("cd '%s' && git push -u origin F_x" % fw(db), m.inst),
                             ("cd '%s' && git push -u origin F_x" % para_bash(db), m.inst),
                             ("cd 'db' && git commit -m x && git push", m.equipo)):
            motivo = _pregunta(correr(evento(comando, cwd=str(cwd)), entorno=entorno))
            assert motivo and "en el repo «db»" in motivo and motivo.endswith(cita(comando)), (comando, motivo)
        for comando, cwd in (("cd 'db' && git push --force origin main", m.equipo),
                             ("cd 'app' && git push --force-with-lease origin main", m.base)):
            codigo, salida, error = correr(evento(comando, cwd=str(cwd)), entorno=entorno)
            assert (codigo, salida) == (2, "") and error.decode("utf-8") == del_push() + cita(comando) + "\n", (comando, codigo, error)
        assert correr(evento("cd 'db' && git status", cwd=str(m.equipo)), entorno=entorno) == (0, "", b""), "la lectura sigue pasando"


def test_code_mode_un_comando_de_powershell_que_llega_como_bash_se_lee_como_bash():
    with mundo() as m:
        entorno, db = entorno_de(m.inst), m.repos["db"]
        dialectos, original = [], G.decidir

        def espia(leido, *args, **kwargs):
            dialectos.append(leido.dialecto)
            return original(leido, *args, **kwargs)

        G.decidir = espia
        try:
            motivo = _pregunta(correr(evento("Set-Location '%s'; git push -u origin F_x" % fw(db), cwd=str(m.inst)), entorno=entorno))
            borrado = correr(evento("Remove-Item -Recurse -Force '%s'" % fw(m.base / "afuera"), cwd=str(m.inst)), entorno=entorno)
            escape = correr(evento("git --git-dir C:\\ blame f.sql", cwd=str(db)), entorno=entorno)
        finally:
            G.decidir = original
        assert dialectos == ["posix"] * 3, dialectos
        assert motivo and "en el repo «db»" in motivo, motivo
        assert borrado[0] == 2 and "y no se borró nada: el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `%s`" % fw(m.base / "afuera") in borrado[2].decode("utf-8"), borrado
        assert _pregunta(escape), "como Bash, la barra seguida de un espacio une «C:\\ blame»: %r" % (escape,)


def test_cada_bloqueo_y_cada_pregunta_cita_el_comando_literal():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ("git push --force origin main", "bash <<'EOF'\ngit reset --hard HEAD~1\nEOF"):
            codigo, salida, error = correr(evento(comando, cwd=str(inst)), entorno=entorno)
            texto = error.decode("utf-8")
            assert (codigo, salida) == (2, "") and texto.startswith("odd-ws frenó el comando y no se "), (comando, texto)
            assert texto.endswith(cita(comando) + "\n") and "\nAgente: " in texto, texto
        capa = bloqueo_de_capa(por_la_shell("echo x > db/a.sql", inst, app))
        assert capa and capa.startswith("odd-ws frenó el comando y no se escribió nada: iba a escribir db/a.sql desde la terminal"), capa
        assert capa.endswith("usa `git mv`." + cita("echo x > db/a.sql") + "\n"), capa
        commit = "git -C %s commit -m x" % fw(db)
        razon = _razon(correr(evento(commit, cwd=str(inst)), entorno=entorno))
        assert razon.startswith("guard-comandos pregunta antes de correr el comando: git commit en el repo «db»"), razon
        assert razon.endswith("Confirmar solo si es deliberado y autorizado." + cita(commit)), razon
        razon = _razon(correr(evento("git status", cwd=str(inst)), entorno=entorno, plazo=-1))
        assert "no terminó dentro del plazo" in razon and razon.endswith(cita("git status")), razon
        negado = negado_en_codex(correr(evento(commit, cwd=str(inst)), entorno=entorno, host="codex")) or ""
        assert negado.startswith("guard-comandos pregunta antes de correr el comando: "), negado
        assert cita(commit) + "\nCodex no puede pedir confirmación" in negado, negado
        codigo, texto, _ = correr(evento_pi(commit, inst), entorno=entorno, host="pi")
        datos = json.loads(texto) if codigo == 0 and texto else {}
        assert datos.get("accion") == "bloquear" and cita(commit) + "\n" in datos.get("texto", ""), (codigo, texto)
        largo = "git push --force origin main #" + "x" * 400
        for comando, citado in ((largo, largo[:300] + "…"), (largo[:300], largo[:300])):
            codigo, _, error = correr(evento(comando, cwd=str(inst)), entorno=entorno)
            assert codigo == 2 and error.decode("utf-8").endswith(cita(citado) + "\n"), (len(comando), error)
        assert correr(evento("git push --force origin main #\ud800", cwd=str(inst)), entorno=entorno)[0] == 2


NOTA_CODEX = ("\nCodex no puede pedir confirmación desde un hook, así que este comando queda bloqueado: si hace falta, pídele al "
              "usuario que lo corra él.")
NOTA_PI = ("\nEsta sesión de Pi no tiene pantalla para pedir confirmación, así que este comando queda bloqueado: si hace falta, "
           "pídele al usuario que lo corra él.")
AISLAMIENTO_GIT = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM")
CAPA_2_COMMIT = ("guard-comandos pregunta antes de correr el comando: git commit en el repo «app», que el agente solo lee "
                 "(repos.app.agent_readonly en workspace.config.json): requiere autorización puntual. Confirmar solo si es deliberado y "
                 "autorizado.")


class Unidad:
    INICIALES = {"a.sql": "uno\ndos\n", "c.txt": "ajeno\n", "otro/d.sql": "d\n"}

    def __init__(self, base, protegido, con_recibo):
        self.base = Path(os.path.realpath(base))
        self.git_env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        self.app = self.base / "equipo" / "app"
        self.app.mkdir(parents=True)
        self.git("init", "-q")
        self.escribir(self.INICIALES)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "inicial")
        self.inicial = self.git("rev-parse", "HEAD")
        config = {"schema_version": 1, "repos": {"app": {"agent_readonly": True} if protegido else {}},
                  "layers": {"doc": {"extensions": [".x"]}}}
        self.inst = instancia(self.base, config)
        (self.inst / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": str(self.app)}}}), encoding="utf-8")
        self.ticket = self.inst / "tickets" / "T-1-uno"
        self.ticket.mkdir(parents=True)
        (self.ticket / "CLAUDE.md").write_text("# T-1\n", encoding="utf-8")
        self.escribir({"a.sql": "uno\nCAMBIO\n", "nuevo.sql": "nuevo\n"})
        self.entorno = entorno_de(self.inst)
        self.recibo = self.escribir_recibo(self.app, self.inicial, ["a.sql", "nuevo.sql"]) if con_recibo else None

    def git(self, *args, cwd=None):
        r = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=str(cwd or self.app), capture_output=True, text=True,
                           encoding="utf-8", env=self.git_env, timeout=60)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def escribir(self, archivos, en=None):
        for ruta, texto in archivos.items():
            p = Path(en or self.app) / ruta
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(texto.encode("utf-8"))

    def recibo_py(self, *argv):
        import recibo

        salida, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            codigo = recibo.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def escribir_recibo(self, repo, base, archivos, ticket=None, fecha="2026-11-20"):
        ticket = ticket or self.ticket
        argv = ["--write", "--ticket", str(ticket), "--repo", "%s#%s" % (repo, base), "--modo", "rapido", "--fecha", fecha,
                "--estado", "limpio"] + [x for a in archivos for x in ("--archivo", str(Path(repo) / a))]
        codigo, salida, error = self.recibo_py(*argv)
        assert codigo == 0, (salida, error)
        return ticket / "revision" / ("%s-rapido" % fecha) / "recibo.json"

    def en_los_tres(self, comando, cwd=None, plazo=PLAZO_HOLGADO):
        cwd = str(cwd or self.app)
        claude = correr(evento(comando, cwd=cwd), entorno=self.entorno, plazo=plazo)
        codex = correr(evento(comando, cwd=cwd), entorno=self.entorno, plazo=plazo, host="codex")
        pi = correr(evento_pi(comando, cwd), entorno=self.entorno, plazo=plazo, host="pi")
        return claude, codex, pi

    def calla(self, comando, cwd=None, plazo=PLAZO_HOLGADO):
        salidas = self.en_los_tres(comando, cwd, plazo)
        assert salidas == ((0, "", b""),) * 3, (comando, salidas)

    def pregunta(self, comando, cwd=None, plazo=PLAZO_HOLGADO):
        claude, codex, pi = self.en_los_tres(comando, cwd, plazo)
        motivo = _pregunta(claude)
        assert motivo, (comando, claude)
        negado = negado_en_codex(codex)
        assert negado == motivo.replace("/odd-ws:", "$odd-ws:") + NOTA_CODEX, (comando, negado)
        datos = json.loads(pi[1]) if pi[0] == 0 and pi[1] else {}
        assert datos == {"accion": "bloquear", "texto": motivo.replace("/odd-ws:", "/skill:") + NOTA_PI}, (comando, pi)
        return motivo

    def pregunta_en_claude(self, comando, cwd=None):
        return _pregunta(correr(evento(comando, cwd=str(cwd or self.app)), entorno=self.entorno))


@contextlib.contextmanager
def unidad(protegido=False, con_recibo=True):
    with carpeta() as base:
        (base / "gitconfig").write_text("[user]\n\tname = prueba\n\temail = prueba@example.com\n", encoding="utf-8")
        (base / "gitconfig-sistema").write_text("", encoding="utf-8")
        previo = {k: os.environ.get(k) for k in AISLAMIENTO_GIT}
        os.environ.update(GIT_CONFIG_GLOBAL=str(base / "gitconfig"), GIT_CONFIG_SYSTEM=str(base / "gitconfig-sistema"),
                          GIT_CONFIG_NOSYSTEM="1")
        try:
            yield Unidad(base, protegido, con_recibo)
        finally:
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor


def lineas_del_check(u):
    codigo, salida, _ = u.recibo_py("--check", str(u.recibo))
    return codigo, salida.rstrip("\n")


def encabezado_de_la_entrega(u, porque):
    return "guard-comandos pregunta antes de correr el comando: git commit en el repo %s: %s. Confirmar solo si es deliberado y autorizado." % (
        u.git("rev-parse", "--show-toplevel"), porque)


NO_ES_LO_REVISADO = "lo que entra al commit no es lo que se revisó (recibo abierto de T-1-uno)"


def test_entrega_sin_un_recibo_abierto_el_commit_calla():
    with unidad(con_recibo=False) as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        u.calla("git commit -m x")
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.git("commit", "-q", "-m", "la unidad")
        assert u.recibo_py("--sellar", str(u.recibo))[0] == 0
        u.escribir({"c.txt": "tocado\n", "a.sql": "uno\nOTRA\n"})
        u.git("add", "a.sql", "c.txt")
        u.calla("git commit -m x")


def test_entrega_elige_el_recibo_mas_nuevo_de_cada_ticket_y_ante_un_empate_el_del_ticket_activo():
    with unidad(con_recibo=False) as u:
        u.escribir_recibo(u.app, u.inicial, ["a.sql"], fecha="2026-11-19")
        u.git("add", "a.sql", "nuevo.sql")
        u.git("commit", "-q", "-m", "la unidad")
        segundo = u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"])
        assert u.recibo_py("--sellar", str(segundo))[0] == 0
        u.escribir({"c.txt": "tocado\n", "a.sql": "uno\nOTRA\n"})
        u.git("add", "a.sql", "c.txt")
        assert u.pregunta_en_claude("git commit -m x") is None, "el más nuevo del ticket está sellado: el viejo sin sellar no cuenta"
    with unidad(con_recibo=False) as u:
        otro = u.inst / "tickets" / "T-2-dos"
        otro.mkdir()
        (otro / "CLAUDE.md").write_text("# T-2\n", encoding="utf-8")
        u.escribir({"c.txt": "tocado\n"})
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"])
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql", "c.txt"], ticket=otro)
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        activo = u.inst / ".claude" / "estado" / "ticket-activo"
        activo.parent.mkdir(parents=True)
        assert u.pregunta_en_claude("git commit -m x") is None, "sin ticket activo, el empate es determinista"
        activo.write_text("tickets/T-1-uno\n", encoding="utf-8")
        texto = u.pregunta_en_claude("git commit -m x")
        assert texto and "(recibo abierto de T-1-uno)" in texto and "fuera de lo revisado en el indice: c.txt" in texto, texto
        activo.write_text("tickets/T-2-dos\n", encoding="utf-8")
        assert u.pregunta_en_claude("git commit -m x") is None, "con T-2 activo gana su recibo, que cubre c.txt"
        activo.write_text("tickets/T-1-uno\n", encoding="utf-8")
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql", "c.txt"], ticket=otro, fecha="2026-11-21")
        assert u.pregunta_en_claude("git commit -m x") is None, "un recibo más nuevo gana aunque sea de otro ticket"


def test_entrega_ante_un_empate_gana_el_ticket_de_la_sesion_y_sin_el_la_marca_de_la_instancia():
    with unidad(con_recibo=False) as u:
        otro = u.inst / "tickets" / "T-2-dos"
        otro.mkdir()
        (otro / "CLAUDE.md").write_text("# T-2\n", encoding="utf-8")
        u.escribir({"c.txt": "tocado\n"})
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"])
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql", "c.txt"], ticket=otro)
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        estado = u.inst / ".claude" / "estado"
        for sesion, relativa in (("s2", "tickets/T-2-dos"), ("s3", "tickets/archivo/T-2-dos")):
            (estado / "sesiones" / sesion).mkdir(parents=True)
            (estado / "sesiones" / sesion / "ticket").write_text(relativa + "\n", encoding="utf-8")
        (estado / "ticket-activo").write_text("tickets/T-1-uno\n", encoding="utf-8")
        comando = "git commit -m x"

        def en_claude(**sesion):
            return _pregunta(correr(evento(comando, cwd=str(u.app), **sesion), entorno=u.entorno))

        sin_sesion = en_claude()
        assert sin_sesion and "(recibo abierto de T-1-uno)" in sin_sesion, "sin sesión, la marca de la instancia, como antes"
        assert en_claude(session_id="s1") == sin_sesion, "una sesión que no guardó ticket sigue la marca de la instancia"
        assert en_claude(session_id="../s2") == sin_sesion, "un id inválido no cuenta"
        assert en_claude(session_id="s2") is None, "s2 guardó T-2: gana su recibo, que cubre c.txt"
        assert en_claude(session_id="s3") is None, "s3 guardó un ticket archivado: el empate queda sin preferencia, sin volver a la marca"
        (estado / "sesiones" / "s4").mkdir(parents=True)
        (estado / "sesiones" / "s4" / "ticket").write_bytes(b"\n")
        assert en_claude(session_id="s4") is None, "s4 guardó ninguno: el empate queda sin preferencia, sin volver a la marca"
        assert correr(evento(comando, cwd=str(u.app), session_id="s2"), entorno=u.entorno, host="codex") == (0, "", b"")
        pi = evento_pi(comando, u.app)
        pi["ctx"]["sessionId"] = "s2"
        assert correr(pi, entorno=u.entorno, host="pi") == (0, "", b"")
        (estado / "sesiones" / "s2" / "ticket").write_bytes(b"\xff\xfe\n")
        assert en_claude(session_id="s2") == sin_sesion, "un archivo ilegible es como no haber guardado nada"


def test_entrega_un_commit_fuera_de_la_unidad_o_un_ensayo_calla():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "c.txt")
        u.calla("git commit -m x")
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git commit --dry-run -m x")
        u.calla("git commit --short")
        assert u.pregunta_en_claude("git commit -z -m x") is None, "-z implica --porcelain, que no commitea"
        assert u.pregunta_en_claude("git commit --branch -m x"), "--branch sí commitea"
        assert u.pregunta_en_claude("git commit -m x"), "control: lo mismo sin --dry-run pregunta"


def test_entrega_pregunta_si_lo_revisado_cambio():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir({"a.sql": "uno\nCAMBIO DESPUES\n"})
        motivo = u.pregunta("git commit -m x")
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and check.startswith("recibo NO vale (") and "divergen a.sql" in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo


def test_entrega_pregunta_si_el_indice_trae_otra_version_de_lo_revisado():
    with unidad() as u:
        u.escribir({"a.sql": "uno\nOTRA VERSION\n"})
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir({"a.sql": "uno\nCAMBIO\n"})
        motivo = u.pregunta("git commit -m x")
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and "otra version en el indice: a.sql" in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo


def test_entrega_un_recibo_que_no_se_puede_leer_pregunta_donde_cuenta_y_en_lo_demas_pasa_y_queda_anotado():
    def rompe(u, ruta):
        (u.inst / ".claude" / "estado").mkdir(parents=True, exist_ok=True)
        Path(ruta).write_text("<<<<<<< HEAD\n{}\n", encoding="utf-8")

    def activar(u, ticket):
        (u.inst / ".claude" / "estado").mkdir(parents=True, exist_ok=True)
        (u.inst / ".claude" / "estado" / "ticket-activo").write_text("tickets/%s\n" % ticket, encoding="utf-8")

    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git commit -m x")
        nuevo = u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"], fecha="2026-11-21")
        rompe(u, nuevo)
        motivo = u.pregunta("git commit -m x")
        assert "el recibo más nuevo de T-1-uno no se puede leer" in motivo and fw(nuevo) in motivo and "recibo.py --write" in motivo, motivo
        assert fallas_del_guard(u) == [], "la pregunta ya lo dice"
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        rompe(u, u.recibo)
        u.calla("git commit -m x")
        falla = "ValueError: el recibo tickets/T-1-uno/revision/2026-11-20-rapido/recibo.json no se puede leer: esa revisión no cuenta para ningún commit"
        assert fallas_del_guard(u) == [("PreToolUse", falla), ("tool_call", falla)], (
            "un ticket que no es el activo no frena ningún commit, y se anota una vez por sesión: %s" % fallas_del_guard(u))
        activar(u, "T-1-uno")
        assert "no se puede leer" in u.pregunta("git commit -m x"), "con ese ticket activo, sí"
        u.calla("git commit -m x", cwd=u.inst)
        u.git("init", "-q", str(u.base / "suelto"))
        u.calla("git commit --allow-empty -m x", cwd=u.base / "suelto")
    with unidad(con_recibo=False) as u:
        u.git("add", "a.sql", "nuevo.sql")
        largo = u.inst / "tickets" / ("T-2-" + "largo-" * 14)
        recibo_ = largo / "revision" / "2026-11-20-rapido" / "recibo.json"
        if len(str(recibo_)) > 255:
            print("      (la carpeta temporal es muy larga para un ticket de nombre largo: parte omitida)")
            return
        recibo_.parent.mkdir(parents=True)
        for ruta in (largo / "CLAUDE.md", recibo_):
            ruta.write_text("<<<<<<< HEAD\n", encoding="utf-8")
        for mensaje in ("x", "otro"):
            u.calla("git commit -m " + mensaje)
        assert [evento_ for evento_, _ in fallas_del_guard(u)] == ["PreToolUse", "tool_call"], "la nota se guarda cortada, y así se compara: %s" % fallas_del_guard(u)
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        rompe(u, u.recibo)
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"], fecha="2026-11-21")
        activar(u, "T-1-uno")
        u.calla("git commit -m x")
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        sellado = json.loads(u.recibo.read_text(encoding="utf-8"))
        sellado["repos"][0]["sellado"] = "a" * 40
        u.recibo.write_text(json.dumps(sellado), encoding="utf-8")
        rompe(u, u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"], fecha="2026-11-21"))
        u.calla("git commit -m x")
        activar(u, "T-1-uno")
        assert "no se puede leer" in u.pregunta("git commit -m x"), "un ticket ya sellado y olvidado no frena; el activo, sí"


def test_entrega_pregunta_si_vuelve_un_archivo_cuyo_borrado_se_reviso_o_cambia_un_submodulo_escondido():
    with unidad(con_recibo=False) as u:
        u.git("add", "-A")
        u.git("rm", "-q", "--cached", "c.txt")
        (u.app / "c.txt").unlink()
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql", "c.txt"])
        u.calla("git add -A && git commit -m x")
        u.escribir({"c.txt": "otro contenido\n"})
        assert "c.txt" in u.pregunta("git add -A && git commit -m x")
    with unidad(con_recibo=False) as u:
        u.git("config", "diff.ignoreSubmodules", "all")
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir_recibo(u.app, u.inicial, ["a.sql", "nuevo.sql"])
        u.calla("git commit -m x")
        u.git("update-index", "--add", "--cacheinfo", "160000,%s,lib" % ("f" * 40))
        assert "lib" in u.pregunta("git commit -m x")
    with unidad(con_recibo=False) as u:
        lib = u.app / "lib"
        u.git("init", "-q", str(lib))
        identidad = ("-c", "user.name=t", "-c", "user.email=t@t")
        u.git(*identidad, "commit", "-q", "--allow-empty", "-m", "uno", cwd=lib)
        u.git("add", "lib")
        u.git(*identidad, "commit", "-q", "-m", "con lib")
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir_recibo(u.app, u.git("rev-parse", "HEAD"), ["a.sql", "nuevo.sql"])
        for comando in ("git commit -m x", "git commit -am x", "git add -A && git commit -m x"):
            u.calla(comando)
        u.git(*identidad, "commit", "-q", "--allow-empty", "-m", "dos", cwd=lib)
        u.calla("git commit -m x")
        for comando in ("git commit -am x", "git add -A && git commit -m x", "git add lib && git commit -m x"):
            assert "lib" in u.pregunta(comando), comando


def test_entrega_pregunta_si_junto_con_lo_revisado_entra_algo_sin_revisar():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        motivo = u.pregunta("git commit -m x")
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and "fuera de lo revisado en el indice: c.txt" in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo
        u.pregunta("cd equipo/app && git commit -m x", cwd=u.base)
        u.calla("git commit -m x", cwd=u.base)
        app = fw(u.app)
        assert u.pregunta_en_claude("git -C equipo/app commit -m x", cwd=u.base) == motivo.replace(cita("git commit -m x"), "") + cita(
            "git -C equipo/app commit -m x")
        assert NO_ES_LO_REVISADO in u.pregunta_en_claude("git --git-dir=%s/.git --work-tree=%s commit -m x" % (app, app), cwd=u.base)
        texto = u.pregunta_en_claude("git --git-dir=%s/.git commit -m x" % app, cwd=u.base)
        assert texto and "no se puede leer qué entra (--git-dir o --work-tree que no son los del repo)" in texto, texto
        u.git("reset", "-q", "c.txt")
        assert lineas_del_check(u)[0] == 0
        u.calla("git commit -m x")


def adelantar_origin_y_la_rama(u, archivos, ejecutables=()):
    arriba = u.base / "arriba"
    u.git("clone", "-q", "--no-checkout", str(u.app), str(arriba), cwd=u.base)
    u.git("checkout", "-q", "-B", "arriba", u.inicial, cwd=arriba)
    u.escribir({ruta: texto for ruta, texto in archivos.items() if texto is not None}, en=arriba)
    for ruta in [ruta for ruta, texto in archivos.items() if texto is None]:
        (arriba / ruta).unlink()
    u.git("add", "-A", cwd=arriba)
    for ruta in ejecutables:
        u.git("update-index", "--chmod=+x", ruta, cwd=arriba)
    u.git("commit", "-q", "-m", "otro ticket", cwd=arriba)
    u.git("fetch", "-q", str(arriba), "+HEAD:refs/remotes/origin/main")
    u.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    nueva = u.git("rev-parse", "refs/remotes/origin/main")
    u.git("merge", "-q", "--ff-only", nueva)
    return nueva


def linea_movida(app, de, a, rutas):
    if len(rutas) == 1:
        return "  repo %s: %s ya está así en origin/HEAD (la base se movió de %s a %s); no se rechequea" % (app, rutas[0], de[:10], a[:10])
    return "  repo %s: %s ya están así en origin/HEAD (la base se movió de %s a %s); no se rechequean" % (
        app, ", ".join(rutas), de[:10], a[:10])


def test_p12_entrega_tras_un_fast_forward_no_pregunta_por_lo_que_trajo_la_base_y_si_por_lo_que_tambien_cambio_la_unidad():
    with unidad() as u:
        nueva = adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n", "otro/e.sql": "e\n"})
        app = u.git("rev-parse", "--show-toplevel")
        u.git("add", "a.sql", "nuevo.sql")
        codigo, check = lineas_del_check(u)
        assert codigo == 0 and check.endswith("\n" + linea_movida(app, u.inicial, nueva, ["c.txt", "otro/e.sql"])), check
        for comando in ("git commit -m x", "git commit -am x", "git commit -m x -- a.sql nuevo.sql", "git add -A && git commit -m x"):
            u.calla(comando)
        u.escribir({"c.txt": "lo cambio otro ticket\ny esta unidad\n"})
        u.calla("git commit -m x")
        motivo = u.pregunta("git commit -am x")
        assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n" % app in motivo, motivo
        assert linea_movida(app, u.inicial, nueva, ["otro/e.sql"]) + "\n" in motivo, motivo
        u.git("add", "c.txt")
        motivo = u.pregunta("git commit -m x")
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and "  repo %s: fuera de lo revisado en el indice: c.txt\n" % app in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo
        u.git("reset", "-q", "c.txt")
        u.git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        motivo = u.pregunta("git commit -m x")
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and "  repo %s: fuera de lo revisado en el indice: c.txt, otro/e.sql\n" % app in check, check
        assert "origin/HEAD" not in check and "--previo" in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo


def test_p12_entrega_un_amend_del_commit_de_arriba_pregunta_como_antes_y_el_del_commit_propio_calla():
    with unidad() as u:
        adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n", "otro/e.sql": "e\n"})
        app = u.git("rev-parse", "--show-toplevel")
        u.git("add", "a.sql", "nuevo.sql")
        for comando in ("git commit --amend -m x", "git commit --amend --no-edit", "git commit -a --amend -m x"):
            motivo = u.pregunta(comando)
            assert "  repo %s: entra al commit fuera de lo revisado: c.txt, otro/e.sql\n" % app in motivo, (comando, motivo)
            assert "origin/HEAD" not in motivo, ("el amend reescribe el commit de otro ticket: sale como antes", comando, motivo)
        u.git("commit", "-q", "-m", "la unidad")
        for comando in ("git commit --amend -m y", "git commit -a --amend -m y", "git commit --amend --no-edit"):
            u.calla(comando)


def test_p12_entrega_con_origin_head_en_una_rama_local_pregunta_como_antes():
    with unidad() as u:
        u.escribir({"c.txt": "sin revisar\n"})
        u.git("add", "c.txt")
        u.git("commit", "-q", "-m", "sin revisar")
        app = u.git("rev-parse", "--show-toplevel")
        u.git("add", "a.sql", "nuevo.sql")
        antes = {comando: u.pregunta(comando) for comando in ("git commit -m x", "git commit -am x")}
        u.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/heads/" + u.git("symbolic-ref", "--short", "HEAD"))
        assert u.git("merge-base", "refs/remotes/origin/HEAD", "HEAD") == u.git("rev-parse", "HEAD")
        for comando, motivo in antes.items():
            assert u.pregunta(comando) == motivo, (comando, motivo)
            assert "fuera de lo revisado" in motivo and "c.txt" in motivo and "origin/HEAD" not in motivo, (comando, motivo)
        codigo, check = lineas_del_check(u)
        assert codigo == 1 and "  repo %s: fuera de lo revisado en el indice: c.txt\n" % app in check, check


def test_p12_entrega_tras_un_fast_forward_un_commit_con_rutas_pregunta_por_lo_que_la_unidad_ya_commiteo_sobre_la_base():
    with unidad() as u:
        adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n"})
        app = u.git("rev-parse", "--show-toplevel")
        u.escribir({"c.txt": "lo cambio otro ticket\ny esta unidad\n"})
        u.git("add", "c.txt")
        u.git("commit", "-q", "-m", "c.txt sin revisar")
        for comando in ("git commit -m x -- a.sql nuevo.sql", "git commit -o -m x a.sql"):
            motivo = u.pregunta(comando)
            assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n" % app in motivo, (comando, motivo)
            assert "origin/HEAD" not in motivo, (comando, motivo)


def test_p12_entrega_un_commit_con_rutas_tras_un_fast_forward_no_cuenta_lo_stageado_que_no_entra():
    with unidad() as u:
        adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n"})
        app = u.git("rev-parse", "--show-toplevel")
        u.escribir({"c.txt": "lo cambio otro ticket\ny esta unidad\n"})
        u.git("add", "c.txt")
        motivo = u.pregunta("git commit -am x")
        assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n" % app in motivo, "control: sin rutas entra c.txt: %s" % motivo
        for comando in ("git commit -m x -- a.sql nuevo.sql", "git commit -o -m x a.sql"):
            u.calla(comando)


def test_p12_entrega_un_amend_del_commit_propio_pregunta_por_lo_de_arriba_que_la_unidad_cambio_en_el_indice():
    with unidad() as u:
        adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n"})
        app = u.git("rev-parse", "--show-toplevel")
        u.git("add", "a.sql", "nuevo.sql")
        u.git("commit", "-q", "-m", "la unidad")
        u.calla("git commit --amend --no-edit")
        u.escribir({"c.txt": "lo cambio otro ticket\ny esta unidad\n"})
        u.git("add", "c.txt")
        for comando in ("git commit --amend -m y", "git commit --amend --no-edit"):
            motivo = u.pregunta(comando)
            assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n" % app in motivo, (comando, motivo)
            assert "origin/HEAD" not in motivo, (comando, motivo)


def test_p12_entrega_un_cambio_de_modo_en_el_working_tree_de_lo_que_cambio_arriba_sigue_fuera():
    with unidad() as u:
        nueva = adelantar_origin_y_la_rama(u, {"c.txt": "lo cambio otro ticket\n", "otro/e.sql": "e\n"}, ejecutables=("c.txt",))
        u.git("config", "core.fileMode", "true")
        os.chmod(u.app / "c.txt", 0o644)
        assert "mode change 100755 => 100644 c.txt" in u.git("diff", "--summary"), u.git("diff", "--summary")
        app = u.git("rev-parse", "--show-toplevel")
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git commit -m x")
        motivo = u.pregunta("git commit -am x")
        assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n" % app in motivo, motivo
        assert linea_movida(app, u.inicial, nueva, ["otro/e.sql"]) + "\n" in motivo, motivo


def test_p12_entrega_lo_que_borro_o_renombro_arriba_no_cuenta_y_lo_que_borra_o_mueve_la_unidad_si():
    with unidad() as u:
        nueva = adelantar_origin_y_la_rama(u, {"otro/d.sql": None, "otro/d2.sql": "d\n"})
        app = u.git("rev-parse", "--show-toplevel")
        movida = linea_movida(app, u.inicial, nueva, ["otro/d.sql", "otro/d2.sql"])
        u.git("add", "a.sql", "nuevo.sql")
        codigo, check = lineas_del_check(u)
        assert codigo == 0 and check.endswith("\n" + movida), check
        u.calla("git commit -m x")
        u.calla("git commit -am x")
        u.git("rm", "-q", "c.txt")
        motivo = u.pregunta("git commit -m x")
        assert "  repo %s: fuera de lo revisado en el indice: c.txt\n%s\n" % (app, movida) in motivo, motivo
        u.git("reset", "-q", "--", "c.txt")
        motivo = u.pregunta("git commit -am x")
        assert "  repo %s: entra al commit fuera de lo revisado: c.txt\n%s\n" % (app, movida) in motivo, motivo
        u.git("checkout", "-q", "--", "c.txt")
        u.git("mv", "c.txt", "c3.txt")
        motivo = u.pregunta("git commit -m x")
        assert "  repo %s: fuera de lo revisado en el indice: c.txt, c3.txt\n%s\n" % (app, movida) in motivo, motivo


def test_entrega_modela_a_las_rutas_el_add_previo_y_el_amend_o_pregunta_que_no_se_lee():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        motivo = u.pregunta("git commit -am x")
        assert "entra al commit fuera de lo revisado: c.txt" in motivo and "a.sql" not in motivo.split("fuera de lo revisado")[1], motivo
        assert u.pregunta_en_claude("git commit -m x -- a.sql c.txt")
        assert u.pregunta_en_claude("git add a.sql c.txt && git commit -m x")
        u.git("add", "a.sql")
        assert u.pregunta_en_claude("git commit -i -m x c.txt")
        assert u.pregunta_en_claude("git commit -m x") is None, "solo a.sql en el índice: es lo revisado"
        assert u.pregunta_en_claude("git commit -m x a.sql") is None
        assert u.pregunta_en_claude("git add nuevo.sql && git commit -m x") is None
        u.escribir({"c.txt": "ajeno\n"})
        assert u.pregunta_en_claude("git commit -am x") is None, "c.txt volvió a su contenido: solo un cambio de stat"
        u.escribir({"c.txt": "tocado\n"})
        for comando, motivo in (("git commit -p", "git commit -p o --interactive"), ("git commit -m x '*.sql'", "comodín"),
                                ("git stash pop && git commit -m x", "corre git stash antes del commit"),
                                ("echo x >> c.txt && git commit -am x", "escribe "),
                                ("GIT_INDEX_FILE=otro git commit -m x", "GIT_INDEX_FILE"),
                                ("git commit --zzz -m x", "la opción --zzz")):
            texto = u.pregunta_en_claude(comando)
            assert texto and "no se puede leer qué entra (" in texto and motivo in texto, (comando, texto)
        u.pregunta("git commit -p")
        u.git("add", "nuevo.sql")
        u.git("commit", "-q", "-m", "la unidad")
        u.git("add", "c.txt")
        assert u.pregunta_en_claude("git commit -m x") is None, "c.txt solo: fuera de la unidad"
        texto = u.pregunta_en_claude("git commit --amend --no-edit")
        assert texto and "entra al commit fuera de lo revisado: c.txt" in texto, texto


def test_entrega_ve_el_commit_detras_de_un_envoltorio_o_en_una_sustitucion():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        _, check = lineas_del_check(u)
        for comando in ("cmd /c git commit -m x",
                        "cmd /d /c git commit -m x",
                        "eval git commit -m x",
                        "wsl git commit -m x",
                        "wsl -d Ubuntu git commit -m x",
                        "powershell -Command git commit -m x",
                        "pwsh -NoProfile -c git commit -m x",
                        "{ git commit -m x; }",
                        "echo $(git commit -m x)",
                        "echo $( git commit -m x )",
                        "echo `git commit -m x`",
                        "x=$(git commit -m x)"):
            motivo = u.pregunta(comando)
            assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
                comando), (comando, motivo)


def test_entrega_ve_el_commit_en_una_sustitucion_tambien_entre_comillas():
    for protegido in (False, True):
        with unidad(protegido=protegido) as u:
            u.escribir({"c.txt": "tocado\n"})
            u.git("add", "a.sql", "nuevo.sql", "c.txt")
            for comando in ("x=$(git commit -m x)", 'x="$(git commit -m x)"', 'echo "$(git commit -m x)"'):
                assert NO_ES_LO_REVISADO in u.pregunta(comando), comando


def test_entrega_una_sustitucion_entre_comillas_simples_es_texto_y_no_corre():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git commit -m x")
        for sub in ("stash", "reset", "checkout -- a.sql", "restore a.sql", "rm a.sql", "mv a.sql b.sql", "apply p.patch"):
            u.calla("git commit -m 'docs: explain $(git %s) trick'" % sub)
        for comando in ("git commit -m 'usa `git stash` antes'", "git commit -m '$(git stash)'\"b\"", "x='$(git stash)'; git commit -m x"):
            u.calla(comando)


B5_BASH = ('git commit -m "docs: explain \\$(git stash) trick"', 'git commit -m "docs: mention \\`git reset --hard\\` in the guide"',
           'git commit -m "docs: run \\`git add -p\\` first"', 'git commit -m "docs" -m "see \\`git checkout -- a.sql\\`"',
           'echo "\\$(git stash)" && git commit -m x', 'git commit -m "$(date +%F): "\'explain $(git stash) trick\'',
           "git commit -m 'explain $(git stash) trick '\"$(date +%F)\"")
B5_CORREN = ('git commit -m "docs: $(git stash) trick"', "git commit -m 'a'\"$(git stash)\"", 'git commit -m "usa `git stash`"')
B5_POWERSHELL = ('git commit -m "docs: explain `git stash` trick"', 'git commit -m "docs: explain `$(git stash) trick"')


def test_entrega_no_lee_como_codigo_lo_que_va_entre_comillas_y_pasa_como_antes():
    for indice in (("a.sql", "nuevo.sql"), ("c.txt",)):
        with unidad() as u:
            u.escribir({"c.txt": "tocado\n"})
            u.git("add", *indice)
            u.calla("git commit -m x")
            with plataforma("posix"):
                for comando in B5_BASH:
                    u.calla(comando)
            for comando in B5_CORREN + B5_POWERSHELL:
                assert u.pregunta_en_claude(comando), "en Bash, entre comillas dobles, el stash corre: %s" % comando
            for comando in B5_POWERSHELL:
                salida = correr(evento(comando, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno)
                assert salida == (0, "", b""), (indice, comando, salida)
            assert u.pregunta_en_claude("echo $(git stash) && git commit -m x"), "control: sin comillas, el stash sí cuenta"


def test_entrega_ve_el_commit_tras_un_if_un_envoltorio_con_opciones_un_powershell_suelto_y_una_asignacion():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        for comando in ("powershell git commit -m x", "powershell -NoProfile git commit -m x", "env -i git commit -m x",
                        "nice -n 5 git commit -m x", "if git commit -m x; then :; fi", "while git commit -m x; do :; done",
                        "until git commit -m x; do :; done", "if false; then :; elif git commit -m x; then :; fi"):
            assert NO_ES_LO_REVISADO in u.pregunta(comando), comando
        for comando in ("$r = git commit -m x", "$r += git commit -m x"):
            motivo = _pregunta(correr(evento(comando, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno))
            assert NO_ES_LO_REVISADO in motivo, (comando, motivo)
        for comando in ("pwsh git commit -m x", "command -v git commit"):
            u.calla(comando)


def test_entrega_una_sustitucion_seguida_de_mas_palabras_no_alarga_los_argumentos_del_commit():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        for comando in ("echo $(git commit -m x) done", "echo `git commit -m x` done", 'echo $(git commit -m "x y" ) done',
                        "echo $( git commit -m x ) done", "r=$(git commit -m x) && echo listo"):
            assert NO_ES_LO_REVISADO in u.pregunta(comando), comando
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        for comando in ("echo $(git commit -m x) done", "echo `git commit -m x` done"):
            u.calla(comando)


def test_entrega_los_argumentos_solo_se_cortan_al_cerrar_una_sustitucion_de_verdad():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql")
        with plataforma("posix"):
            for comando in ('{ git commit -m "fix (x)" -a; }', '( git commit -m "fix (x)" -a )', '(git commit -m "fix (x)" -a)',
                            "{ git commit -m 'fix (x)' -a -q; }", 'echo $(git commit -m "fix (x)" -a)',
                            'out=$(git commit -m "feat: x (#12)" -a)', 'out=$(git commit -m "$(cat msg)" -a)',
                            'echo $(git commit -m "fix (x)" -a -q)'):
                assert NO_ES_LO_REVISADO in u.pregunta(comando), comando
            for comando in ("echo $(git commit -m `date` -a)", "echo $(git commit -m`date)` -a)"):
                no_se_lee_la_sustitucion(u, comando)
        for comando in ('if ($?) { git commit -m "fix (x)" -a }', 'foreach ($f in @("a")) { git commit -m "x (y)" -a }',
                        'Write-Output $(git commit -m "fix (x)" -a)', "Write-Output $(git commit -m first`nsecond -a)"):
            motivo = _pregunta(correr(evento(comando, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno))
            assert motivo and NO_ES_LO_REVISADO in motivo, (comando, motivo)
        u.calla("echo $(git) commit -m x -a")
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        for comando in ("{ git commit -m x -a; }", "git commit -m \"$(printf 'x (y)')\" -a", 'if true; then git commit -m "fix (x)" -a; fi'):
            u.calla(comando)
        salida = correr(evento("$(git commit -m x -a)", cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno)
        assert salida == (0, "", b""), salida


def test_entrega_un_parentesis_escapado_o_un_backtick_que_cierra_no_cortan_los_argumentos():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql")
        with plataforma("posix"):
            for comando in ("out=$(git commit -m :\\) -a)", "echo $(git commit -m x\\) -a)"):
                assert NO_ES_LO_REVISADO in u.pregunta(comando), comando
            for comando in ("x=`date` git commit -m `whoami` -a", "X=`date` git commit -F `mktemp` -a"):
                no_se_lee_la_sustitucion(u, comando)
        motivo = _pregunta(correr(evento("Write-Output $(git commit -m x`) -a)", cwd=str(u.app), herramienta="PowerShell"),
                                    entorno=u.entorno))
        assert motivo and NO_ES_LO_REVISADO in motivo, motivo
        with plataforma("posix"):
            motivo = u.pregunta("echo $(git commit -m `date`) -a")
        assert motivo.startswith(no_se_lee_en_la_entrega(u, SUSTITUCION_SIN_COMILLAS)), "en Bash el -a es de echo: %r" % motivo
        with plataforma("nt"):
            codex = correr(evento("echo $(git commit -m `date`) -a", cwd=str(u.app)), entorno=u.entorno, host="codex")
        assert NO_ES_LO_REVISADO in (negado_en_codex(codex) or ""), "en PowerShell `) no cierra el $(: %r" % (codex,)


def no_se_lee_en_la_entrega(u, porque):
    return encabezado_de_la_entrega(u, "no se puede leer qué entra (%s), y el repo tiene un recibo abierto de T-1-uno" % porque)


RUTA_DEL_COMMIT_ILEGIBLE = "una ruta del commit que no se puede leer o que está fuera del repo"
RUTA_DEL_ADD_ILEGIBLE = "git add de una ruta que no se puede leer o que está fuera del repo"


def test_entrega_un_backtick_escapado_dentro_de_otro_no_cierra_la_sustitucion():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql")
        with plataforma("posix"):
            for comando in ("echo `git commit -m \\`date\\` -a`", "out=`git commit -m \\`date\\` -a`"):
                motivo = u.pregunta(comando)
                assert motivo.startswith(no_se_lee_en_la_entrega(u, SUSTITUCION_SIN_COMILLAS)), (comando, motivo)
            assert NO_ES_LO_REVISADO in u.pregunta("echo `git commit a.sql c.txt -m \\`date\\``")
        for comando in ("echo `git commit -m \\`date\\``", "echo `git commit -m \\`date\\`` -a"):
            no_se_lee_la_sustitucion(u, comando)
        for comando in ("echo `git commit -m x\\\\` -a", "echo `git commit -m x`>out -a", "echo $(echo `git commit -m x`) -a"):
            u.calla(comando)


def test_entrega_lo_que_va_entre_backticks_escapados_es_una_palabra_que_no_se_lee():
    b1 = ("out=`git commit -m \\`date +%F\\` -a`", "echo `git commit -m \\`cat msg\\` -a`", "echo `git commit -m \\`date +%F\\``")
    with plataforma("posix"):
        for archivos, agregar in (({"c.txt": "tocado\n", "msg": "fix\n"}, ("a.sql", "nuevo.sql", "c.txt")),
                                  ({"a.sql": "uno\nOTRO\n", "msg": "fix\n"}, ("a.sql", "nuevo.sql"))):
            with unidad() as u:
                u.escribir(archivos)
                u.git("add", *agregar)
                for comando in b1[:2]:
                    motivo = u.pregunta(comando)
                    assert motivo.startswith(no_se_lee_en_la_entrega(u, SUSTITUCION_SIN_COMILLAS)), (comando, motivo)
                assert NO_ES_LO_REVISADO in u.pregunta(b1[2])
        with unidad() as u:
            u.escribir({"c.txt": "tocado\n"})
            u.git("add", "a.sql", "nuevo.sql")
            for comando, porque in (("echo `git commit -m x \\`cat lista\\``", RUTA_DEL_COMMIT_ILEGIBLE),
                                    ("echo `git commit -a -m x \\`cat lista\\``", RUTA_DEL_COMMIT_ILEGIBLE),
                                    ("echo `git commit -a -m x \\`date\\``", RUTA_DEL_COMMIT_ILEGIBLE),
                                    ("echo `git commit -m \\`date +%F\\` a.sql`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git commit -m\\`date +%F\\` a.sql`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git commit -m \\`true\\` -- a.sql`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git commit -m \\`date\\` a.sql c.txt`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git commit -m \\`true\\` --dry-run`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git commit a.sql -m \\`true\\` -a`", SUSTITUCION_SIN_COMILLAS),
                                    ("echo `git add \\`git ls-files -m\\`` && git commit -m x", RUTA_DEL_ADD_ILEGIBLE),
                                    ("echo `git add c\\`echo .txt\\`` && git commit -m x", RUTA_DEL_ADD_ILEGIBLE)):
                motivo = u.pregunta(comando)
                assert motivo.startswith(no_se_lee_en_la_entrega(u, porque)), (comando, motivo)
            for comando in ("echo `git commit a.sql -m \\`date +%F\\``", "echo `git commit -m \\`cat msg\\`` c.txt"):
                no_se_lee_la_sustitucion(u, comando)


def test_entrega_un_cd_que_corre_en_otro_proceso_no_mueve_la_carpeta_del_commit():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        for comando in ("powershell cd ..; git commit -m x", "powershell Set-Location ..; git commit -m x", "env -i cd ..; git commit -m x"):
            assert NO_ES_LO_REVISADO in u.pregunta(comando), comando
        motivo = _pregunta(correr(evento("powershell cd ..; git commit -m x", cwd=str(u.app), herramienta="PowerShell"),
                                    entorno=u.entorno))
        assert motivo and NO_ES_LO_REVISADO in motivo, motivo
        for comando in ("cd ..; git commit -m x", "env --chdir=.. git commit -m x"):
            u.calla(comando)


def test_entrega_un_git_en_una_sustitucion_dentro_de_los_argumentos_de_otro_git_no_lo_vacia():
    with unidad() as u, plataforma("posix"):
        u.escribir({"a.sql": "uno\nOTRA\n"})
        for comando, porque in (("git add $(git diff --name-only) && git commit -m x", RUTA_DEL_ADD_ILEGIBLE),
                                ("git add $(git ls-files -m) && git commit -m x", RUTA_DEL_ADD_ILEGIBLE),
                                ("git add `git diff --name-only` && git commit -m x", RUTA_DEL_ADD_ILEGIBLE),
                                ("git commit -m x $(git diff --name-only)", RUTA_DEL_COMMIT_ILEGIBLE),
                                ("git commit -m x -- $(git diff --name-only)", RUTA_DEL_COMMIT_ILEGIBLE),
                                ("git commit -m x $(git ls-files -m)", RUTA_DEL_COMMIT_ILEGIBLE),
                                ("git commit -o $(git diff --name-only) -m x", RUTA_DEL_COMMIT_ILEGIBLE)):
            motivo = u.pregunta(comando)
            assert motivo.startswith(no_se_lee_en_la_entrega(u, porque)), (comando, motivo)
        assert NO_ES_LO_REVISADO in u.pregunta("git add a.sql && git commit -m x"), "control"


def test_entrega_lo_que_ya_leia_el_chequeo_del_recibo_sigue_igual():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        for comando in ('cmd /c "git commit -m x"', "bash -c 'git commit -m x'", 'eval "git commit -m x"',
                        'powershell -Command "git commit -m x"', "sudo git commit -m x", 'git commit -m "$(echo x)"', "(git commit -m x)",
                        "cd . && git commit -m x"):
            assert NO_ES_LO_REVISADO in (u.pregunta_en_claude(comando) or ""), comando
        for comando in ("echo git commit -m x", "cmd /c echo git commit -m x", "eval echo git commit -m x",
                        "powershell -File git commit -m x", "cd .. && git commit -m x"):
            assert u.pregunta_en_claude(comando) is None, comando


ESCAPE_ILEGIBLE = "unas comillas sin cerrar o un escape que el guard no sabe leer"


def en_claude(u, comando, herramienta="Bash"):
    return correr(evento(comando, cwd=str(u.app), herramienta=herramienta), entorno=u.entorno)


def entra_c_txt(u, comando, herramienta="Bash"):
    motivo = _pregunta(en_claude(u, comando, herramienta))
    assert motivo and motivo.startswith(encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n"), (comando, motivo)
    assert "entra al commit fuera de lo revisado: c.txt" in motivo and motivo.endswith(cita(comando)), (comando, motivo)


def lee_el_shell(comandos, herramienta="Bash"):
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql")
        for comando in comandos:
            entra_c_txt(u, comando, herramienta)
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        for comando in comandos:
            assert en_claude(u, comando, herramienta) == (0, "", b""), "se lee bien, no pregunta por las dudas: %s" % comando


def test_entrega_en_bash_una_comilla_simple_escapada_con_barra_no_esconde_el_menos_a():
    lee_el_shell((r"git commit -m 'it'\''s' -a", r"git commit -m it\'s -a"))


def test_entrega_en_bash_una_comilla_escapada_dentro_de_dolar_comilla_no_esconde_el_menos_a():
    lee_el_shell((r"git commit -m $'it\'s' -a",))


def test_entrega_en_bash_una_comilla_doble_escapada_dentro_de_dobles_no_esconde_el_menos_a():
    lee_el_shell((r'git commit -m "mide 5\" de ancho" -a',))


def test_entrega_en_bash_un_espacio_escapado_no_parte_el_mensaje():
    lee_el_shell((r"git commit -m arregla\ el\ cupo -a",))


def test_entrega_en_bash_una_continuacion_dentro_de_una_palabra_la_une():
    lee_el_shell(("git commit -m x --\\\nall",))


def test_entrega_un_segundo_commit_tras_una_comilla_escapada_pregunta():
    for primero, herramienta in ((r"git commit -m 'it'\''s'", "Bash"), ('git commit -m "a`"b"', "PowerShell")):
        with unidad() as u:
            u.git("add", "a.sql", "nuevo.sql")
            assert en_claude(u, primero, herramienta) == (0, "", b""), "control: el primero solo commitea lo revisado"
            comando = primero + "; git commit -a -m y"
            motivo = _pregunta(en_claude(u, comando, herramienta))
            assert motivo and motivo.startswith(no_se_lee_en_la_entrega(u, "el mismo comando corre git commit antes del commit")), (
                comando, motivo)


def test_entrega_en_powershell_una_comilla_escapada_con_backtick_no_esconde_el_menos_a():
    lee_el_shell(('git commit -m "a`"b" -a', "git commit -m 'it''s' -a"), "PowerShell")


def test_entrega_en_powershell_la_barra_no_escapa_y_un_punto_y_coma_tras_ella_separa():
    lee_el_shell((r"echo x\; git commit -a -m y",), "PowerShell")


def test_entrega_un_powershell_llamado_desde_bash_lee_su_comando_como_powershell():
    lee_el_shell((r"powershell -Command 'echo x\; git commit -a -m y'", r"pwsh -c 'echo x\; git commit -a -m y'",
                  r'powershell "echo x\; git commit -a -m y"'))


def test_entrega_unas_comillas_sin_cerrar_o_un_escape_que_no_lee_preguntan_que_no_se_lee():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        assert en_claude(u, "git commit -m x") == (0, "", b""), "control"
        for comando, herramienta in (("git commit -m 'x", "Bash"), (r"git commit -m $'a\x41'", "Bash"),
                                     ("echo \"${x:-\"it's\"}\"; git commit -a -m y", "Bash"),
                                     ('git commit -m "x`u{41}"', "PowerShell"), ("git commit -m 'x", "PowerShell")):
            motivo = _pregunta(en_claude(u, comando, herramienta))
            assert motivo and motivo.startswith(no_se_lee_en_la_entrega(u, ESCAPE_ILEGIBLE)), (comando, motivo)


def test_entrega_unos_backticks_en_varias_lineas_se_leen():
    lee_el_shell(("echo `\ngit commit -a -m y\n`",))


def test_entrega_una_continuacion_separa_entre_palabras_y_une_dentro_de_una():
    with unidad() as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql")
        entra_c_txt(u, "git commit -m x \\\n -a")
        entra_c_txt(u, "git commit -m x `\n -a", "PowerShell")
        assert en_claude(u, "git commit -m x\\\n-a") == (0, "", b""), "es git commit -m x-a"
        assert en_claude(u, "git commit -m x`\n-a", "PowerShell") == (0, "", b"")


@contextlib.contextmanager
def en_el_estado(estado):
    with unidad() as u:
        if estado != "B":
            u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", *(("c.txt",) if estado == "A" else ()))
        yield u


def test_entrega_un_escape_que_no_lee_cuenta_solo_en_su_parte_del_comando():
    casos = ((r"git log --format=$'%h\x09%s' --grep=commit", "Bash", "ABC"), (r"git status; echo $'\x41' commit", "Bash", "ABC"),
             (r"git commit -m x; printf $'\x41'", "Bash", "BC"), ('Write-Host "`u{2713} commit"; git status', "PowerShell", "ABC"),
             ('git commit -m x; Write-Host "`u{2713}"', "PowerShell", "BC"))
    for estado in "ABC":
        with en_el_estado(estado) as u:
            for comando, herramienta, callados in casos:
                salida = en_claude(u, comando, herramienta)
                if estado in callados:
                    assert salida == (0, "", b""), (estado, comando, salida)
                else:
                    assert NO_ES_LO_REVISADO in (_pregunta(salida) or ""), "control: c.txt en el índice (%s)" % comando


def test_entrega_un_escape_en_la_carpeta_del_commit_o_antes_de_el_se_lee():
    casos = ((r"cd ..; git -C ap\p commit -a -m x", "Bash"), ("Set-Location ..; Set-Location ap`p; git commit -a -m x", "PowerShell"),
             (r"echo it\'s; git add c.txt; git commit -m x", "Bash"))
    with en_el_estado("C") as u:
        for comando, herramienta in casos:
            entra_c_txt(u, comando, herramienta)
    with en_el_estado("B") as u:
        for comando, herramienta in casos:
            assert en_claude(u, comando, herramienta) == (0, "", b""), comando


def test_entrega_un_escape_que_no_lee_en_el_git_add_previo_pregunta_que_no_se_lee():
    comando = 'git add "`u{63}.txt"; git commit -m x'
    for estado in "BC":
        with en_el_estado(estado) as u:
            if estado == "B":
                assert en_claude(u, 'git add "c.txt"; git commit -m x', "PowerShell") == (0, "", b""), "control: sin el escape, el add se lee"
            motivo = _pregunta(en_claude(u, comando, "PowerShell"))
            assert motivo and motivo.startswith(no_se_lee_en_la_entrega(u, ESCAPE_ILEGIBLE)), (estado, motivo)
            assert motivo.endswith(cita(comando)), (estado, motivo)


def test_entrega_codex_en_windows_lee_powershell_y_una_comilla_interna_no_parte_el_argumento():
    comando = 'git commit -m "a`"b" -a'
    for estado in "CB":
        with en_el_estado(estado) as u:
            with plataforma("nt"):
                codex = correr(evento(comando, cwd=str(u.app)), entorno=u.entorno, host="codex")
            if estado == "C":
                assert "entra al commit fuera de lo revisado: c.txt" in (negado_en_codex(codex) or ""), codex
                assert en_claude(u, "git commit -m 'x\" -a'", "PowerShell") == (0, "", b""), "PowerShell 5.1 le pasa `x -a` entero"
            else:
                assert codex == (0, "", b""), codex


SUSTITUCION_SIN_COMILLAS = "una sustitución sin comillas, que puede no dar ninguna palabra o dar varias"


def no_se_lee_la_sustitucion(u, comando, herramienta="Bash"):
    motivo = _pregunta(en_claude(u, comando, herramienta))
    assert motivo and motivo.startswith(no_se_lee_en_la_entrega(u, SUSTITUCION_SIN_COMILLAS)), (comando, motivo)


def test_entrega_una_sustitucion_sin_comillas_seguida_de_mas_argumentos_no_se_lee():
    casos = (("git commit -m $(date +%F) -a", "Bash"), ("git commit -m `date +%F` -a", "Bash"),
             ("git commit --message=$(date +%F) -a", "Bash"), ("git commit -m $(Get-Date -Format yyyy) -a", "PowerShell"))
    for estado in "ABC":
        with en_el_estado(estado) as u:
            for comando, herramienta in casos:
                no_se_lee_la_sustitucion(u, comando, herramienta)
            no_se_lee_la_sustitucion(u, "git commit -m $(echo) -a")


def test_entrega_una_sustitucion_en_la_carpeta_de_git_se_lee_como_la_carpeta_del_comando():
    casos = ("echo `git -C \\`pwd\\` commit -a`", "git -C $(pwd) commit -a -m x", "git -C `pwd` commit -a -m x")
    with en_el_estado("C") as u:
        for comando in casos:
            entra_c_txt(u, comando)
    with en_el_estado("B") as u:
        for comando in casos:
            no_se_lee_la_sustitucion(u, comando)


def test_entrega_una_sustitucion_al_final_de_los_argumentos_tampoco_se_lee_porque_puede_dar_varias_palabras():
    casos = ("echo `git commit -m \\`echo x -a\\``", "git commit -m $(echo x -a)", "git commit -m `echo x -a`")
    for estado in "BC":
        with en_el_estado(estado) as u:
            for comando in casos:
                no_se_lee_la_sustitucion(u, comando)
    with en_el_estado("A") as u:
        for comando in casos:
            assert NO_ES_LO_REVISADO in (_pregunta(en_claude(u, comando)) or ""), comando


def test_entrega_una_sustitucion_entre_comillas_sigue_siendo_una_palabra_que_se_lee():
    casos = (("git commit -m \"$(cat <<'EOF'\nfix: x\nEOF\n)\"", "Bash"), ('git commit -m "$(date +%F)"', "Bash"),
             ("git commit -m '$(echo x -a)'", "Bash"), ('git commit -m "$(Get-Date)"', "PowerShell"))
    for estado in "BC":
        with en_el_estado(estado) as u:
            for comando, herramienta in casos:
                assert en_claude(u, comando, herramienta) == (0, "", b""), (estado, comando)
    with en_el_estado("C") as u:
        entra_c_txt(u, 'git commit -m "$(date +%F)" -a')
        entra_c_txt(u, "git commit -a -m \"$(cat <<'EOF'\nfix: x\nEOF\n)\"")


def test_entrega_lo_que_cierra_la_sustitucion_del_git_no_abre_otra():
    casos = ("echo `echo $(git commit -m x -a)`", "(git commit -m x -a)", "echo $(echo `git commit -m x -a`)")
    with en_el_estado("C") as u:
        for comando in casos:
            entra_c_txt(u, comando)
    with en_el_estado("B") as u:
        for comando in casos:
            assert en_claude(u, comando) == (0, "", b""), comando


def en_codex(u, comando, sistema):
    with plataforma(sistema):
        return negado_en_codex(correr(evento(comando, cwd=str(u.app)), entorno=u.entorno, host="codex")) or ""


def pregunta_por_c_txt(u, motivo, comando):
    assert motivo and motivo.startswith(encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n"), (comando, motivo)
    assert "fuera de lo revisado" in motivo and ": c.txt" in motivo, (comando, motivo)


OPACA_EN_OTRA_GLOBAL = (r"cd .. && git -C app -c user.name=$(whoami) commit -m arregla\ el\ cupo -a",
                        r"cd .. && git -C app -c user.name=$(whoami) commit -m it\'s -a",
                        r"cd .. && git -C app -c user.name=$(whoami) commit -m 'it'\''s' -a",
                        r"cd .. && git -C app -c user.name=`whoami` commit -m it\'s -a",
                        r"cd .. && echo `git -C app -c x=\`whoami\` commit -m it\'s -a`")


def test_entrega_una_opcion_global_opaca_no_le_quita_al_commit_su_carpeta():
    for estado in "AC":
        with en_el_estado(estado) as u:
            for comando in OPACA_EN_OTRA_GLOBAL:
                pregunta_por_c_txt(u, _pregunta(en_claude(u, comando)), comando)
                pregunta_por_c_txt(u, en_codex(u, comando, "posix"), comando)
            comando = 'cd ..; git -C app -c x=$(Get-Date) commit -m "a`"b" -a'
            pregunta_por_c_txt(u, _pregunta(en_claude(u, comando, "PowerShell")), comando)
            pregunta_por_c_txt(u, en_codex(u, comando, "nt"), comando)
    for estado in "BC":
        with en_el_estado(estado) as u:
            for comando in OPACA_EN_OTRA_GLOBAL[1:3]:
                negado = en_codex(u, comando, "nt")
                assert negado.startswith(no_se_lee_en_la_entrega(u, ESCAPE_ILEGIBLE)), (estado, comando, negado)
    for estado in "ABC":
        with en_el_estado(estado) as u:
            no_se_lee_la_sustitucion(u, "cd .. && git -C app -c user.name=$(whoami) commit -m $(date +%F) -a")


def test_entrega_un_commit_desde_una_carpeta_que_el_mismo_comando_crea_mira_el_repo_que_la_contiene():
    en_bash = ("mkdir -p docs && cd docs && git commit -a -m x", "mkdir docs; git -C docs commit -a -m x", "(mkdir -p a/b && cd a/b && git commit -a -m x)")
    with en_el_estado("A") as u:
        for comando in en_bash:
            pregunta_por_c_txt(u, _pregunta(en_claude(u, comando)), comando)
            pregunta_por_c_txt(u, en_codex(u, comando, "posix"), comando)
        en_ps = "New-Item -ItemType Directory docs; Set-Location docs; git commit -a -m x"
        motivo = _pregunta(en_claude(u, en_ps, "PowerShell"))
        assert motivo and "el mismo comando escribe" in motivo and "recibo abierto de T-1-uno" in motivo, motivo
        assert not (u.app / "docs").exists()
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        for comando in en_bash:
            u.calla(comando)


def test_entrega_un_backtick_que_cierra_una_sustitucion_de_otro_segmento_no_abre_otra():
    with en_el_estado("A") as u:
        motivo = _pregunta(en_claude(u, r"echo `echo it\'s; git commit`"))
        assert motivo and motivo.startswith(encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n"), motivo
        entra_c_txt(u, r"echo `echo it\'s; git commit -a`")
    with en_el_estado("C") as u:
        entra_c_txt(u, r"echo `true; git commit -m it\'s -a`")
        entra_c_txt(u, r"echo `echo it\'s; git commit -a`")


def test_entrega_un_ensayo_con_una_sustitucion_al_final_calla():
    for estado in "ABC":
        with en_el_estado(estado) as u:
            for comando in ("git commit --dry-run -m $(date)", "git commit --short -m `date`", "git -c x=$(whoami) commit --dry-run -a -m x"):
                assert en_claude(u, comando) == (0, "", b""), (estado, comando)
    with en_el_estado("B") as u:
        no_se_lee_la_sustitucion(u, "git commit -i -m $(echo x c.txt)")


def test_entrega_en_powershell_una_ruta_con_barra_invertida_es_la_misma_ruta():
    with en_el_estado("C") as u:
        for comando in (r"git commit -m x a.sql .\c.txt", r"git commit -m x a.sql ..\app\c.txt", r"git commit -m x -i .\c.txt"):
            entra_c_txt(u, comando, "PowerShell")
            with plataforma("nt"):
                codex = correr(evento(comando, cwd=str(u.app)), entorno=u.entorno, host="codex")
            assert "entra al commit fuera de lo revisado: c.txt" in (negado_en_codex(codex) or ""), (comando, codex)
        for comando in (r"git commit -m x .\c.txt", "git commit -m x c.txt"):
            assert en_claude(u, comando, "PowerShell") == (0, "", b""), "solo c.txt no comparte archivos con el recibo: %s" % comando


def test_entrega_un_backtick_escapado_entre_comillas_no_abre_una_sustitucion_anidada():
    lee_el_shell(("echo `git commit -m 'a\\`b' -a`",))


def test_entrega_una_barra_que_no_escapa_un_backtick_no_abre_una_sustitucion_anidada():
    lee_el_shell(("echo `git commit -m it\\'s -a`", "echo `git commit -m \\\\x -a`"))


def test_entrega_un_backtick_que_sigue_escapado_adentro_es_texto():
    with en_el_estado("C") as u:
        entra_c_txt(u, r"echo `git commit -m x\\\` a.sql c.txt`")


def test_entrega_una_sustitucion_anidada_en_unos_backticks_que_siguen_tras_un_punto_y_coma_no_se_lee():
    comando = "x=`git commit -m \\`echo y\\` -a; echo fin`"
    for estado in "BC":
        with en_el_estado(estado) as u:
            motivo = _pregunta(en_claude(u, comando))
            assert motivo and motivo.startswith(no_se_lee_en_la_entrega(u, SUSTITUCION_SIN_COMILLAS)), (estado, motivo)


PISTA_DEL_RECIBO_ABIERTO = ("Si esa unidad ya se commiteó a mano sin recibo.py --sellar, su recibo sigue abierto: sale con una ronda nueva "
                            "de /odd-ws:revisar sobre lo que cambió desde ese commit, cuyo recibo pasa a ser el que cuenta.")


def test_entrega_el_recibo_que_quedo_abierto_tras_un_commit_a_mano_nombra_su_salida():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.git("commit", "-q", "-m", "la unidad, sin sellar")
        u.escribir({"a.sql": "uno\nCAMBIO\nOTRA VUELTA\n"})
        u.git("add", "a.sql")
        motivo = u.pregunta("git commit -m x")
        _, check = lineas_del_check(u)
        assert "divergen a.sql" in check, check
        assert motivo == encabezado_de_la_entrega(u, NO_ES_LO_REVISADO) + "\n" + check + "\n" + PISTA_DEL_RECIBO_ABIERTO + cita(
            "git commit -m x"), motivo
        assert u.recibo_py("--sellar", str(u.recibo))[0] == 1, "con lo revisado cambiado, --sellar no es la salida"
        codigo, salida, error = u.recibo_py("--write", "--ticket", str(u.ticket), "--repo", str(u.app), "--modo", "rapido",
                                            "--fecha", "2026-11-21", "--estado", "limpio", "--previo", str(u.recibo),
                                            "--archivo", str(u.app / "a.sql"))
        assert codigo == 0, (salida, error)
        u.calla("git commit -m x")


def test_entrega_en_un_repo_protegido_suma_el_veredicto_a_la_pregunta_que_ya_hay():
    with unidad(protegido=True) as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        motivo = u.pregunta("git commit -m x")
        _, check = lineas_del_check(u)
        assert motivo == CAPA_2_COMMIT + "\nAdemás, %s.\n%s\n%s" % (NO_ES_LO_REVISADO, check, PISTA_DEL_RECIBO_ABIERTO) + cita(
            "git commit -m x"), motivo
        assert motivo.count("guard-comandos") == 1 and motivo.count("Comando: «") == 1, motivo
        texto = u.pregunta_en_claude("git commit -p")
        assert texto.startswith(CAPA_2_COMMIT + "\nAdemás, no se puede leer qué entra (git commit -p"), texto


def test_entrega_un_commit_en_la_raiz_de_la_instancia_nunca_se_cruza_con_un_recibo():
    with unidad() as u:
        u.git("init", "-q", cwd=u.inst)
        u.escribir({"notas.sql": "n\n"}, en=u.inst)
        u.git("add", "-A", cwd=u.inst)
        u.git("commit", "-q", "-m", "instancia", cwd=u.inst)
        de_la_instancia = u.git("rev-parse", "HEAD", cwd=u.inst)
        u.escribir({"notas.sql": "n2\n", "otra.sql": "o\n"}, en=u.inst)
        u.escribir_recibo(u.inst, de_la_instancia, ["notas.sql"], fecha="2026-11-21")
        u.git("add", "notas.sql", "otra.sql", cwd=u.inst)
        u.calla("git commit -m x", cwd=u.inst)
        u.calla("git -C %s commit -m x" % fw(u.inst), cwd=u.app)
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        assert u.pregunta_en_claude("git commit -m x"), "control: el recibo del repo de código sigue preguntando"


SIN_PLAZO_CON_RECIBO = ("guard-comandos pregunta antes de correr el comando: git commit con un recibo abierto de T-1-uno: no se pudo "
                        "comprobar dentro del plazo si lo que entra es lo que se revisó. Confirmar solo si es deliberado y autorizado; "
                        "si no, vuelve a correrlo cuando la máquina esté menos cargada.")
SIN_PLAZO_ANOTADO = "TimeoutError: el plazo se venció antes de comparar el commit con un recibo abierto de T-1-uno; el guard preguntó"
SIN_PLAZO_EN_LOS_TRES = [("PreToolUse", SIN_PLAZO_ANOTADO)] * 2 + [("tool_call", SIN_PLAZO_ANOTADO)]
SIN_ANALIZAR_EN_LOS_TRES = [(evento_, "TimeoutError: el análisis no terminó dentro del plazo y el comando pasó sin revisarse")
                            for evento_ in ("PreToolUse", "PreToolUse", "tool_call")]


def test_entrega_si_se_vence_el_plazo_con_un_recibo_abierto_pregunta_aunque_el_repo_no_este_protegido():
    import recibo

    original, demoras = recibo.git, []
    sin_listar = "TimeoutError: no alcanzó el tiempo para ver qué entra al repo «app», y el comando pasó sin revisarse por secretos"

    def hasta_el_plazo(*args, **kwargs):
        demoras.append(recibo._LIMITE)
        if recibo._LIMITE is not None:
            G._LIMITE = recibo._LIMITE = time.monotonic()
        return original(*args, **kwargs)

    for protegido in (False, True):
        with unidad(protegido=protegido) as u:
            u.escribir({"c.txt": "tocado\n"})
            u.git("add", "a.sql", "nuevo.sql", "c.txt")
            assert u.pregunta_en_claude("git commit -m x"), "control: sin la demora pregunta"
            recibo.git = hasta_el_plazo
            try:
                motivo = u.pregunta("git commit -m x")
            finally:
                recibo.git = original
            if protegido:
                assert motivo == CAPA_2_COMMIT + "\n" + G.SIN_PLAZO_PARA_EL_RECIBO + cita("git commit -m x"), motivo
                assert fallas_del_guard(u) == [(evento_, sin_listar) for evento_, _ in SIN_PLAZO_EN_LOS_TRES], "la pregunta dice lo del recibo, y no lo de los secretos"
            else:
                assert motivo == SIN_PLAZO_CON_RECIBO + cita("git commit -m x"), motivo
                assert fallas_del_guard(u) == [falla for uno in SIN_PLAZO_EN_LOS_TRES for falla in ((uno[0], sin_listar), uno)], fallas_del_guard(u)
    assert len(demoras) == 6 and None not in demoras, "cada git del guard corre con el plazo del hook, y el respaldo no corre git: %r" % (
        demoras,)


@contextlib.contextmanager
def vence_en_la_entrega():
    original, llamadas = G._revisar_los_commits, []

    def sin_tiempo(comando, *_a, **_k):
        llamadas.append(comando)
        raise G._SinTiempo()

    G._revisar_los_commits = sin_tiempo
    try:
        yield llamadas
    finally:
        G._revisar_los_commits = original


def test_entrega_con_el_plazo_vencido_en_cualquier_camino_solo_un_recibo_abierto_hace_preguntar_al_commit():
    comando = "git commit -m x"
    for camino in ("en la entrega", "antes de la entrega"):
        for estado in ("abierto", "sin recibo", "sellado"):
            with unidad(con_recibo=estado != "sin recibo") as u:
                if estado == "sellado":
                    u.git("add", "a.sql", "nuevo.sql")
                    u.git("commit", "-q", "-m", "la unidad")
                    assert u.recibo_py("--sellar", str(u.recibo))[0] == 0
                u.escribir({"c.txt": "tocado\n"})
                u.git("add", "a.sql", "nuevo.sql", "c.txt")
                assert bool(u.pregunta_en_claude(comando)) == (estado == "abierto"), ("control: con tiempo", estado)
                caso = (camino, estado)
                if camino == "en la entrega":
                    with vence_en_la_entrega() as llamadas:
                        motivo = u.pregunta(comando) if estado == "abierto" else u.calla(comando)
                    assert llamadas == [comando] * 3, (caso, llamadas)
                else:
                    motivo = u.pregunta(comando, plazo=-1) if estado == "abierto" else u.calla(comando, plazo=-1)
                anotadas = fallas_del_guard(u)
                if estado == "abierto":
                    assert motivo == SIN_PLAZO_CON_RECIBO + cita(comando), (caso, motivo)
                    assert anotadas == SIN_PLAZO_EN_LOS_TRES, (caso, anotadas)
                else:
                    assert anotadas == ([] if camino == "en la entrega" else SIN_ANALIZAR_EN_LOS_TRES), (caso, anotadas)
                if estado == "abierto":
                    for otro in ("git status", "git push origin main", "ls", "echo commit"):
                        u.calla(otro, plazo=-1)
                        with vence_en_la_entrega() as llamadas:
                            u.calla(otro)
                        assert llamadas == [], (caso, otro)
                    assert fallas_del_guard(u) == SIN_PLAZO_EN_LOS_TRES + SIN_ANALIZAR_EN_LOS_TRES * 4, "de lo que no es un commit, solo lo que no se analizó"
    with unidad(protegido=True) as u:
        u.escribir({"c.txt": "tocado\n"})
        u.git("add", "a.sql", "nuevo.sql", "c.txt")
        motivo = u.pregunta(comando, plazo=-1)
        assert motivo.startswith("guard-comandos pregunta antes de correr el comando: git (el análisis no terminó dentro del plazo) en ") and (
            "recibo abierto" not in motivo), motivo
        assert fallas_del_guard(u) == [], "en un repo protegido el plazo vencido pregunta como antes"


def test_entrega_un_push_o_un_commit_en_un_repo_protegido_preguntan_como_antes():
    for con_recibo in (False, True):
        with unidad(protegido=True, con_recibo=con_recibo) as u:
            u.git("add", "a.sql", "nuevo.sql")
            for comando, que in (("git commit -m x", "commit"), ("git push origin main", "push")):
                motivo = u.pregunta(comando)
                assert motivo == CAPA_2_COMMIT.replace("git commit", "git " + que) + cita(comando), (con_recibo, motivo)
SIN_CONFIRMACION_CODEX = ("\nCodex no puede pedir confirmación desde un hook, así que este comando queda bloqueado: si hace falta, "
                          "pídele al usuario que lo corra él.")
CONSEJO_DE_RED = ("Confirmar solo si ese subagente necesita ese servicio. Si no se confirma, o nadie puede confirmarlo (en Codex, o "
                  "con el subagente en segundo plano), no lo intentes por otro camino: termina sin eso y dile al agente principal "
                  "qué querías consultar y para qué.")
DE_RED = (("curl -s https://example.invalid/x", "curl"), ("gh pr view 12", "gh"),
          ('bash -c "wget -q https://example.invalid/x"', "wget"))


def revisor(comando, cwd, herramienta="Bash", agente="Explore"):
    return evento(comando, cwd=str(cwd), herramienta=herramienta, agent_type=agente, agent_id="a1b2c3")


def red_esperada(que, comando, agente="Explore"):
    return ("guard-comandos pregunta antes de correr el comando: %s y lo corre un subagente que no es writer (%s): usa la sesión "
            "del usuario (sus credenciales y su red). " % (que, agente)) + CONSEJO_DE_RED + cita(comando)


def test_red_un_subagente_que_no_es_writer_pregunta_por_gh_curl_y_wget_en_claude_code_y_se_bloquea_en_codex():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando, palabra in DE_RED:
            esperado = red_esperada("%s sale a la red" % palabra, comando)
            assert _pregunta(correr(revisor(comando, inst), entorno=entorno)) == esperado, comando
            for sistema in ("posix", "nt"):
                with plataforma(sistema):
                    negado = negado_en_codex(correr(revisor(comando, inst), entorno=entorno, host="codex"))
                assert negado == esperado + SIN_CONFIRMACION_CODEX, (sistema, comando, negado)
        sin_nombre = dict(revisor("gh pr view 12", inst))
        del sin_nombre["agent_type"]
        motivo = _pregunta(correr(sin_nombre, entorno=entorno))
        assert motivo == red_esperada("gh sale a la red", "gh pr view 12").replace(" (Explore):", ":"), motivo
        proceso = dict(os.environ, **entorno)
        proceso.pop("PYTHONDONTWRITEBYTECODE", None)
        comando = DE_RED[0][0]
        for argumentos in ((), ("--host", "codex")):
            r = subprocess.run([sys.executable, str(_RUTA), "--plazo", str(PLAZO_HOLGADO), *argumentos],
                               input=json.dumps(revisor(comando, inst)).encode("utf-8"), capture_output=True, env=proceso,
                               cwd=str(base), timeout=ESPERA_DEL_PROCESO)
            decision = json.loads(r.stdout)["hookSpecificOutput"] if r.returncode == 0 and r.stdout else {}
            assert decision.get("permissionDecision") == ("deny" if argumentos else "ask"), (argumentos, r)
        apagar(inst, ["guard_comandos"])
        for host in ("claude-code", "codex"):
            assert correr(revisor(comando, inst), entorno=entorno, host=host) == (0, "", b""), host


def test_red_el_principal_un_writer_y_el_principal_lanzado_con_agent_siguen_igual():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando, _ in DE_RED:
            for host in ("claude-code", "codex"):
                for extra in ({}, {"agent_type": "writer-sql", "agent_id": "w1"}, {"agent_type": "Explore"},
                              {"agent_type": "Explore", "agent_id": ""}):
                    salida = correr(evento(comando, cwd=str(inst), **extra), entorno=entorno, host=host)
                    assert salida == (0, "", b""), (host, extra, comando, salida)
        suelta = base / "suelta"
        suelta.mkdir()
        assert correr(revisor(DE_RED[0][0], suelta), entorno=dict(ENTORNO)) == (0, "", b""), "fuera de una instancia calla"


def test_red_en_controles_un_subagente_general_no_pregunta_y_en_completo_sigue_preguntando():
    for perfil, pregunta in (("controles", False), ("completo", True)):
        with carpeta() as base:
            inst = instancia(base, dict(CONFIG_MINIMA, profile=perfil))
            entorno = entorno_de(inst)
            for comando, palabra in DE_RED:
                for host in ("claude-code", "codex"):
                    for plazo in (PLAZO_HOLGADO, -1):
                        salida = correr(revisor(comando, inst, agente="general-purpose"), entorno=entorno, host=host, plazo=plazo)
                        assert (salida != (0, "", b"")) is pregunta, (perfil, host, plazo, comando, salida)
    with carpeta() as base:
        inst = instancia(base, dict(CONFIG_MINIMA, profile="controles"))
        comando = "git push -" + "f origin main && curl -s https://example.invalid/x"
        codigo, salida, error = correr(revisor(comando, inst, agente="general-purpose"), entorno=entorno_de(inst))
        assert (codigo, salida) == (2, "") and b"un push forzado reemplaza" in error, "lo que bloqueaba sigue bloqueando"


def test_red_el_git_de_un_subagente_sigue_siendo_de_la_capa_2():
    with mundo() as m:
        entorno, db = entorno_de(m.inst), m.repos["db"]
        for comando, cwd in (("git fetch origin", db), ("git fetch origin", m.inst), ("git ls-remote origin", db)):
            for host in ("claude-code", "codex"):
                assert correr(revisor(comando, cwd), entorno=entorno, host=host) == (0, "", b""), (host, comando)
        for comando in ("git -C %s push -u origin F_x" % fw(db), "git -C %s push -u origin F_x && gh pr create --fill" % fw(db)):
            principal = correr(evento(comando, cwd=str(m.inst)), entorno=entorno)
            assert (_pregunta(principal) or "").startswith("guard-comandos pregunta antes de correr el comando: git push en el repo «db»")
            for host in ("claude-code", "codex"):
                assert correr(revisor(comando, m.inst), entorno=entorno, host=host) == correr(
                    evento(comando, cwd=str(m.inst)), entorno=entorno, host=host), (host, comando)
        comando = "git fetch origin"
        assert "no terminó dentro del plazo" in _razon(correr(evento(comando, cwd=str(m.inst)), entorno=entorno, plazo=-1))
        assert correr(revisor(comando, m.inst), entorno=entorno, plazo=-1) == correr(
            evento(comando, cwd=str(m.inst)), entorno=entorno, plazo=-1), "con repos marcados, el plazo vencido pregunta como antes"


def test_red_una_palabra_que_no_es_el_comando_no_pregunta():
    comandos = ("echo curl", 'grep -rn "curl" plugin', "rg 'gh pr view' Doc", "git log --grep=wget", "ls ghost curlrc", "curlie x",
                "cat <<'EOF'\ncurl -s https://example.invalid/x\nEOF", "python3 - <<'EOF'\ncurl = 1\ngh = 2\nEOF",
                "cat > deploy.sh <<'EOF'\ncurl -s https://example.invalid/x\nEOF", "echo '$(curl -s x)'", "# curl x",
                'git commit -m "usar gh"', "Write-Output 'iwr y irm'", "command -v gh", "gh --version", "curl --help",
                "echo `date` curl", "git commit -m \"$(cat <<'EOF'\nfix: curl\nEOF\n)\"")
    with carpeta() as base:
        inst = instancia(base)
        for comando in comandos:
            for host in ("claude-code", "codex"):
                salida = correr(revisor(comando, inst), entorno=entorno_de(inst), host=host)
                assert salida == (0, "", b""), (host, comando, salida)


def test_red_cuenta_el_programa_al_frente_de_cada_segmento_tambien_dentro_de_un_shell():
    bash = (("ls && curl -s https://example.invalid/x", "curl"), ("cat urls.txt | xargs -n 1 curl -sO", "curl"),
            ("R=$(curl -s https://example.invalid/x)", "curl"), ("timeout 30 gh api repos/o/r", "gh"),
            ("GH_TOKEN=x gh api user", "gh"), ("/usr/bin/curl -s x", "curl"), ("curl.exe -s x", "curl"),
            ('"C:/Program Files/GitHub CLI/gh.exe" pr list', "gh"), ("diff <(curl -s a) b", "curl"),
            ('echo "$(gh pr view 1)"', "gh"), ("echo `wget -qO- x`", "wget"), ("if gh auth status; then echo ok; fi", "gh"),
            ("{ curl -s x; }", "curl"), ("bash <<'EOF'\ncurl -s https://example.invalid/x\nEOF", "curl"),
            ("cat <<'EOF' | sh\nwget x\nEOF", "wget"), ("sh -c 'cd /tmp && bash -c \"curl -s x\"'", "curl"),
            ("powershell -NoProfile -Command \"iwr https://example.invalid/x\"", "iwr"), ("command curl -s x", "curl"),
            ("gh --version && gh pr list", "gh"))
    powershell = (("Invoke-WebRequest https://example.invalid/x", "Invoke-WebRequest"), ("iwr https://example.invalid/x -OutFile a", "iwr"),
                  ("irm https://example.invalid/api | ConvertTo-Json", "irm"), ("Invoke-RestMethod https://example.invalid/x", "Invoke-RestMethod"),
                  ("$urls | % { iwr $_ }", "iwr"), ("$r = Invoke-RestMethod https://example.invalid/x", "Invoke-RestMethod"),
                  ("(iwr https://example.invalid/x).Content", "iwr"), ("& curl.exe -s x", "curl"), ("c`url -s x", "curl"))
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for herramienta, casos in (("Bash", bash), ("PowerShell", powershell)):
            for comando, palabra in casos:
                motivo = _pregunta(correr(revisor(comando, inst, herramienta), entorno=entorno))
                assert motivo == red_esperada("%s sale a la red" % palabra, comando), (herramienta, comando, motivo)


def test_red_una_asignacion_entre_comillas_delante_del_programa_no_lo_esconde():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando, palabra in (('GH_TOKEN="x" gh api user', "gh"), ("GH_TOKEN='x' gh api user", "gh"), ('A="b c" curl -s x', "curl"),
                                 ('env "A=b" curl -s x', "curl")):
            motivo = _pregunta(correr(revisor(comando, inst), entorno=entorno))
            assert motivo == red_esperada("%s sale a la red" % palabra, comando), (comando, motivo)
        for comando in ("echo 'A=b' curl", 'echo "A=b c"; ls'):
            assert correr(revisor(comando, inst), entorno=entorno) == (0, "", b""), comando


def revisor_pi(comando, cwd, agente="Explore", pantalla=True):
    e = evento_pi(comando, cwd)
    e["ctx"]["hasUI"] = pantalla
    e["oddWs"].update({"agent": agente, "agentId": "s-hijo"})
    return e


def accion_pi(salida):
    codigo, texto, error = salida
    return json.loads(texto) if (codigo, error) == (0, b"") and texto else None


def test_red_en_pi_un_hijo_que_no_es_writer_pregunta_con_el_mensaje_de_claude_code():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        for comando, palabra in DE_RED:
            motivo = _pregunta(correr(revisor(comando, inst), entorno=entorno))
            assert motivo == red_esperada("%s sale a la red" % palabra, comando), (comando, motivo)
            con_pantalla = accion_pi(correr(revisor_pi(comando, inst), entorno=entorno, host="pi"))
            assert con_pantalla == {"accion": "preguntar", "texto": motivo}, (comando, con_pantalla)
            sin_pantalla = accion_pi(correr(revisor_pi(comando, inst, pantalla=False), entorno=entorno, host="pi"))
            assert sin_pantalla == {"accion": "bloquear", "texto": motivo + NOTA_PI}, (comando, sin_pantalla)
        sin_nombre = dict(revisor("gh pr view 12", inst))
        del sin_nombre["agent_type"]
        motivo = _pregunta(correr(sin_nombre, entorno=entorno))
        sin_marca = accion_pi(correr(revisor_pi("gh pr view 12", inst, agente=None), entorno=entorno, host="pi"))
        assert sin_marca == {"accion": "preguntar", "texto": motivo}, sin_marca
        comando = DE_RED[0][0]
        vencido = _pregunta(correr(revisor(comando, inst), entorno=entorno, plazo=-1))
        assert vencido, "el plazo vencido pregunta en Claude Code"
        assert accion_pi(correr(revisor_pi(comando, inst), entorno=entorno, plazo=-1, host="pi")) == {"accion": "preguntar", "texto": vencido}


def test_red_en_pi_el_principal_un_writer_y_un_hijo_en_controles_siguen_igual():
    for perfil in ("completo", "controles"):
        with carpeta() as base:
            inst = instancia(base, dict(CONFIG_MINIMA, profile=perfil))
            entorno = entorno_de(inst)
            libre = correr(evento_pi("ls", inst), entorno=entorno, host="pi")
            assert libre == (0, "", b""), libre
            for comando, _ in DE_RED:
                assert correr(evento_pi(comando, inst), entorno=entorno, host="pi") == libre, (perfil, comando)
                assert correr(revisor_pi(comando, inst, agente="writer-sql"), entorno=entorno, host="pi") == libre, (perfil, comando)
                if perfil == "controles":
                    for plazo in (PLAZO_HOLGADO, -1):
                        salida = correr(revisor_pi(comando, inst), entorno=entorno, host="pi", plazo=plazo)
                        assert salida == libre, (perfil, plazo, comando, salida)


def test_red_si_no_se_puede_leer_un_subagente_pregunta_solo_si_el_comando_nombra_la_red():
    with carpeta() as base:
        inst = instancia(base)
        entorno = entorno_de(inst)
        comando = DE_RED[0][0]
        motivo = _pregunta(correr(revisor(comando, inst), entorno=entorno, plazo=-1))
        assert motivo == red_esperada("no se puede leer si el comando sale a la red (el análisis no terminó dentro del plazo)",
                                      comando), motivo
        assert correr(revisor("ls -la", inst), entorno=entorno, plazo=-1) == (0, "", b"")
        assert correr(evento(comando, cwd=str(inst)), entorno=entorno, plazo=-1) == (0, "", b"")
        original = G.lector.leer

        def revienta(*_args, **_kwargs):
            raise RuntimeError("falla sembrada")

        G.lector.leer = revienta
        try:
            motivo = _pregunta(correr(revisor(comando, inst), entorno=entorno))
            assert motivo == red_esperada("no se puede leer si el comando sale a la red (el guard falló al leerlo: falla sembrada)",
                                          comando), motivo
            assert correr(revisor("ls -la", inst), entorno=entorno) == (0, "", b"")
            assert correr(evento(comando, cwd=str(inst)), entorno=entorno) == (0, "", b"")
        finally:
            G.lector.leer = original


def test_red_lo_que_ya_bloqueaba_o_preguntaba_en_un_subagente_sigue_con_su_mensaje():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for e, _ in comandos_que_frena(inst, app, db):
            for sufijo in ("", " && curl -s https://example.invalid/x"):
                principal = evento(e["tool_input"]["command"] + sufijo, cwd=e["cwd"])
                subagente = dict(principal, agent_type="Explore", agent_id="a1b2c3")
                for host in ("claude-code", "codex"):
                    antes = correr(principal, entorno=entorno, host=host)
                    assert antes != (0, "", b"") and correr(subagente, entorno=entorno, host=host) == antes, (host, principal)


def fallas_del_guard(u):
    return [(f.get("evento"), f.get("tipo") + ": " + f.get("mensaje")) for f in G.fallas.leer(u.inst) or []
            if f.get("hook") == "guard_comandos"]


FALLAS_EN_LOS_TRES = [("PreToolUse", "RuntimeError: falla de prueba")] * 2 + [("tool_call", "RuntimeError: falla de prueba")]


def test_entrega_una_falla_interna_no_pisa_la_capa_2_y_queda_en_el_rastro():
    original = G._revisar_los_commits

    def rompe(*args, **kwargs):
        raise RuntimeError("falla de prueba")

    G._revisar_los_commits = rompe
    try:
        with unidad(protegido=True) as u:
            u.git("add", "a.sql", "nuevo.sql")
            assert u.pregunta("git commit -m x") == CAPA_2_COMMIT + cita("git commit -m x")
            assert fallas_del_guard(u) == FALLAS_EN_LOS_TRES, fallas_del_guard(u)
        with unidad() as u:
            u.git("add", "a.sql", "nuevo.sql")
            u.escribir({"a.sql": "uno\nCAMBIO DESPUES\n"})
            u.calla("git commit -m x")
            assert fallas_del_guard(u) == FALLAS_EN_LOS_TRES, fallas_del_guard(u)
            G.decidir(G.hosts.adaptador("claude-code").leer(evento("git commit -m x", cwd=str(u.app)), True), entorno=u.entorno,
                      plazo=PLAZO_HOLGADO)
            assert fallas_del_guard(u)[-1] == (None, "RuntimeError: falla de prueba"), "sin el payload crudo, como antes"
    finally:
        G._revisar_los_commits = original


def proceso_del_hook(u, *previos, comando="git commit -m x"):
    proceso = {k: v for k, v in dict(u.git_env, **u.entorno).items() if k != "PYTHONDONTWRITEBYTECODE"}
    datos = json.dumps(evento(comando, cwd=str(u.app))).encode("utf-8")
    inicio = time.monotonic()
    r = subprocess.run([sys.executable, *previos, str(_RUTA), "--plazo", str(PLAZO_HOLGADO)], input=datos, capture_output=True,
                       env=proceso, cwd=str(u.base), timeout=ESPERA_DEL_PROCESO)
    return r, time.monotonic() - inicio


def test_entrega_el_hook_como_proceso_responde_un_commit_sin_recibo_o_con_uno_abierto_dentro_del_tope():
    for con_recibo in (False, True):
        with unidad(con_recibo=con_recibo) as u:
            u.git("add", "a.sql", "nuevo.sql")
            tope = tope_con_carga(15, proceso_del_hook(u, comando="git status")[1])
            r, segundos = proceso_del_hook(u)
            assert (r.returncode, r.stdout, r.stderr) == (0, b"", b""), (con_recibo, r)
            assert segundos < tope, "git commit -m x tardó %.2f s en el hook (con recibo: %s, tope %.1f s)" % (segundos, con_recibo, tope)
            u.escribir({"c.txt": "tocado\n"})
            u.git("add", "c.txt")
            tope = tope_con_carga(15, proceso_del_hook(u, comando="git status")[1])
            r, segundos = proceso_del_hook(u)
            decision = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout else None
            assert (r.returncode, decision) == (0, "ask" if con_recibo else None), (con_recibo, r)
            assert segundos < tope, "con c.txt fuera de lo revisado tardó %.2f s (con recibo: %s, tope %.1f s)" % (segundos, con_recibo, tope)


class _SinTickets:
    def __init__(self, base):
        self.base = Path(base)
        self.inst = self.app = instancia(self.base)
        self.git_env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") or k.upper() in AISLAMIENTO_GIT}
        self.entorno = entorno_de(self.inst)


def modulos_cargados(r):
    return {linea.rsplit("|", 1)[-1].strip() for linea in r.stderr.decode("utf-8", "replace").splitlines()
            if linea.startswith("import time:")}


def test_entrega_un_commit_sin_tickets_activos_no_carga_recibo():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        r, _ = proceso_del_hook(u, "-X", "importtime")
        assert r.returncode == 0 and "recibo" in modulos_cargados(r), "control: con un ticket activo, recibo se carga"
    with carpeta() as base:
        r, _ = proceso_del_hook(_SinTickets(base), "-X", "importtime")
        cargados = modulos_cargados(r)
        assert r.returncode == 0 and r.stdout == b"" and "odd_ws.entregas" in cargados, (r.returncode, sorted(cargados))
        assert "recibo" not in cargados, "sin tickets activos, el commit no paga la carga de recibo"


CLAVE_EN_JSON = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7u1SU1LfVLPHCozMxH2Mo\n-----END PRIVATE KEY-----\n"
POR_NOMBRE = "%s (su nombre es de un archivo de secretos)"
CON_CLAVE = "%s (tiene una clave privada pegada)"


def cuenta_de_servicio(clave):
    return json.dumps({"type": "service_" + "account", "project_id": "demo", "private_key": clave}, indent=2) + "\n"


def secreto_esperado(comando, repo, *hallazgos):
    return ("guard-comandos pregunta antes de correr el comando: lo que entra al repo «%s» trae lo que no debe salir de tu máquina: "
            "%s. Confirmar solo si es deliberado y autorizado; si no, déjalo fuera: súmalo al .gitignore o sácalo del stage con "
            "`git restore --staged <archivo>`." % (repo, ", ".join(hallazgos))) + cita(comando)


def test_secretos_un_git_add_que_mete_un_secreto_en_un_repo_de_codigo_pregunta_por_nombre_y_por_contenido():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "config/firebase.json": cuenta_de_servicio(CLAVE_EN_JSON),
                    "config/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"), ".env.example": "TOKEN=<tu-token>\n"})
        todos = (POR_NOMBRE % ".env", CON_CLAVE % "config/admin.json", CON_CLAVE % "config/firebase.json")
        for comando, hallazgos, cwd in (("git add -A", todos, u.app), ("git add .", todos, u.app),
                                        ("git add config", todos[1:], u.app), ("git stage -- .env", todos[:1], u.app),
                                        ("git add -A && git commit -m x", todos, u.app),
                                        ("git -C %s add --all" % fw(u.app), todos, u.inst),
                                        ("cd config && git add firebase.json", todos[2:], u.app)):
            assert u.pregunta(comando, cwd=cwd) == secreto_esperado(comando, "app", *hallazgos), comando
        for comando in ("git add a.sql nuevo.sql", "git add -u", "git add .env.example", "git add -n -A", "git status",
                        "git commit -m x", "echo git add -A"):
            u.calla(comando)
        (u.inst / ".env").write_text("TOKEN=abc\n", encoding="utf-8")
        u.calla("git add -A", cwd=u.inst)
        (u.app / ".gitignore").write_text(".env\nconfig/\n", encoding="utf-8")
        u.calla("git add -A")
        assert u.pregunta("git add -f .env") == secreto_esperado("git add -f .env", "app", POR_NOMBRE % ".env")


def test_secretos_la_carpeta_o_el_archivo_que_llegan_por_una_variable_del_mismo_comando_se_miran():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "config/a.txt": "nada\n"})
        app, padre, nombre = fw(u.app), fw(u.app.parent), u.app.name
        for comando in ('R=%s; cd "$R" && git add -A', "R=%s && git -C $R add .env", "export R=%s; cd ${R}; git add .", "R=%s\ncd \"$R\"\ngit add -A",
                        'R=%s; D=$R; cd "$D" && git add -A', "R=%s; echo R=/tmp; cd $R && git add -A"):
            comando = comando % app
            assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando
        comando = 'P=%s; cd "$P/%s" && git add -A' % (padre, nombre)
        assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando
        for comando in ("$r = '%s'; Set-Location $r; git add -A", '$r="%s"; cd $r; git add -A', "$r = '%s'; git -C $r add -A", "$x = Join-Path '%s' '.'; cd $x; git add -A"):
            comando = comando % app
            en_ps = correr(evento(comando, cwd=str(u.inst), herramienta="PowerShell"), entorno=u.entorno)
            assert _pregunta(en_ps) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), (comando, en_ps)
        for mensaje in ("arreglo for repo nuevo", "read repo path", "unset repo, for repo in tests"):
            comando = "repo=%s; cd \"$repo\" && git add -A && git commit -m '%s'" % (app, mensaje)
            assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), "un texto no llena una variable: " + mensaje
        comando = "read R < f; R=%s; cd $R; git add -A" % app
        assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), "asignada después, se vuelve a leer"
        assert u.pregunta("F=.env; git add $F") == secreto_esperado("F=.env; git add $F", "app", POR_NOMBRE % ".env")
        for comando in ("R=%s; cd \"$R\" && git status" % app, "R=/no/existe; cd $R && git add -A", "for R in %s; do cd $R; git add -A; done" % app,
                        "R=$(pwd); cd $R && git add -A"):
            u.calla(comando, cwd=u.inst)
        for comando in ("$x = Get-Item '%s'; cd $x; git add -A" % app, "$x = Join-Path '%s' (Get-Item x).Name; cd $x; git add -A" % padre):
            assert correr(evento(comando, cwd=str(u.inst), herramienta="PowerShell"), entorno=u.entorno) == (0, "", b""), comando


def test_secretos_un_git_que_corre_en_una_carpeta_que_el_mismo_comando_crea_mira_el_repo_que_la_contiene():
    with unidad(con_recibo=False) as u:
        u.escribir({"clave.txt": "nada\n"})
        u.git("add", "clave.txt")
        u.git("commit", "-q", "-m", "clave")
        u.escribir({".env": "TOKEN=abc\n"})
        en_el_repo = 'D=%s/a/b; mkdir -p "$D" && cd "$D" && git add -A ../..' % fw(u.app)
        for comando, cwd in (("mkdir -p docs && cd docs && git add -A ..", u.app), ("mkdir docs && cd docs && git add -A", u.app),
                             ("mkdir docs; git -C docs add ../.env", u.app), (en_el_repo, u.inst)):
            assert u.pregunta(comando, cwd=cwd) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando
        en_ps = "New-Item -ItemType Directory docs; Set-Location docs; git add -A .."
        salida = correr(evento(en_ps, cwd=str(u.app), herramienta="PowerShell"), entorno=u.entorno)
        assert _pregunta(salida) == secreto_esperado(en_ps, "app", POR_NOMBRE % ".env"), salida
        for comando in ("mkdir docs && cd docs && git add .", "mkdir docs && cd docs && git add -A ../a.sql", "mkdir docs && cd docs && git commit -m x"):
            u.calla(comando)
        u.escribir({"clave.txt": "nada\n" + CLAVE_EN_JSON})
        comando = "mkdir docs && cd docs && git commit -am x"
        assert u.pregunta(comando) == secreto_esperado(comando, "app", CON_CLAVE % "clave.txt")
        assert not (u.app / "docs").exists() and fallas_del_guard(u) == []


def test_secretos_si_git_no_puede_leer_el_repo_pregunta_y_queda_anotado():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        (u.app / ".git" / "index").write_bytes(b"esto no es un indice")
        motivo = u.pregunta_en_claude("git add a.sql && git add nuevo.sql && git commit -m x")
        assert motivo and motivo.count("no se pudo ver qué entra al repo «app»: leerlo falló") == 1, motivo
        assert [f for _, f in fallas_del_guard(u)] == ["OSError: git status no pudo leer %s" % u.app], fallas_del_guard(u)
        for comando in ("git add -A", "git commit -m x"):
            assert "no se pudo ver qué entra al repo «app»: leerlo falló" in u.pregunta(comando), comando
        u.calla("git status")
        (u.app / ".git").rename(u.base / "otro.git")
        u.calla("git add -A")


def test_secretos_si_git_no_puede_leer_lo_stageado_el_commit_pregunta_y_queda_anotado():
    with unidad(con_recibo=False) as u:
        u.escribir({"clave.txt": CLAVE_EN_JSON})
        u.git("checkout", "-q", "--orphan", "nueva")
        u.git("add", "-A")
        u.git("config", "diff.orderFile", str(u.base / "no-existe.txt"))
        motivo = u.pregunta_en_claude("git add a.sql && git commit -m x")
        assert motivo and motivo.count("no se pudo ver qué entra al repo «app»: leerlo falló") == 1, motivo
        assert [f for _, f in fallas_del_guard(u)] == ["OSError: git diff no pudo leer %s" % u.app], fallas_del_guard(u)
        assert "no se pudo ver qué entra al repo «app»: leerlo falló" in u.pregunta("git commit -m x")
        u.calla("git add a.sql")


def test_secretos_un_repo_por_su_ruta_larga_de_windows_se_mira_igual():
    if not NT:
        return
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        for forma in casa_de_pruebas.FORMAS_LARGAS:
            repo = forma % (str(u.app) if "\\" in forma else fw(u.app))
            for comando in ("git -C '%s' add .env", "cd '%s' && git add .env", "R='%s'; cd \"$R\" && git add -A"):
                assert u.pregunta(comando % repo, cwd=u.inst) == secreto_esperado(comando % repo, "app", POR_NOMBRE % ".env"), comando % repo
            comando = "Set-Location '%s'; git add .env" % repo
            en_ps = correr(evento(comando, cwd=str(u.inst), herramienta="PowerShell"), entorno=u.entorno)
            assert _pregunta(en_ps) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), (comando, en_ps)
            assert u.pregunta("git add .env", cwd=repo) == secreto_esperado("git add .env", "app", POR_NOMBRE % ".env"), repo


def test_secretos_un_git_add_que_recibe_sus_rutas_de_xargs_o_de_find_mira_todo_el_repo():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        for comando in ("git ls-files -o | xargs git add", "find . -name '*.env' -exec git add {} +", "git ls-files -o | xargs -r git add --",
                        "find . -name '*.env' -exec git add {} \\;"):
            assert u.pregunta(comando) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando
        (u.app / ".env").unlink()
        u.calla("git ls-files -o | xargs git add")
        u.calla("git ls-files | xargs git status")


def test_secretos_un_commit_de_lo_stageado_o_con_a_que_trae_un_secreto_pregunta_y_lo_demas_sigue_igual():
    with unidad(con_recibo=False) as u:
        u.escribir({"clave.txt": "nada\n"})
        u.git("add", "clave.txt")
        u.git("commit", "-q", "-m", "clave")
        u.escribir({"clave.txt": "nada\n" + CLAVE_EN_JSON, ".env": "TOKEN=abc\n"})
        u.calla("git commit -m x")
        for comando in ("git commit -am x", "git commit -m x clave.txt", "git commit -m x -- clave.txt"):
            assert u.pregunta(comando) == secreto_esperado(comando, "app", CON_CLAVE % "clave.txt"), comando
        u.git("add", ".env")
        assert u.pregunta("git commit -m x") == secreto_esperado("git commit -m x", "app", POR_NOMBRE % ".env")
        assert u.pregunta("git commit -qam x") == secreto_esperado("git commit -qam x", "app", POR_NOMBRE % ".env",
                                                                   CON_CLAVE % "clave.txt")
        u.calla("git commit --dry-run -m x")
        u.calla("git add a.sql")


def test_secretos_un_commit_lee_lo_stageado_del_indice_aunque_el_disco_ya_no_lo_tenga():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "config/sa.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        u.git("add", ".env", "config/sa.json")
        (u.app / ".env").unlink()
        u.escribir({"config/sa.json": json.dumps({"type": "service_" + "account", "project_id": "demo"})})
        assert u.git("status", "--porcelain", "--", ".env", "config") == "AD .env\nAM config/sa.json"
        comando = "git commit -m x"
        assert u.pregunta(comando) == secreto_esperado(comando, "app", POR_NOMBRE % ".env", CON_CLAVE % "config/sa.json")


def test_secretos_el_indice_se_lee_en_el_repo_del_comando_aunque_el_entorno_traiga_el_git_de_otro():
    with unidad(con_recibo=False) as u:
        otro = u.base / "otro"
        otro.mkdir()
        u.git("init", "-q", cwd=otro)
        u.escribir({"config/sa.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        u.git("add", "config/sa.json")
        u.escribir({"config/sa.json": json.dumps({"type": "service_" + "account", "project_id": "demo"})})
        previo = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_INDEX_FILE")}
        os.environ.update(GIT_DIR=str(otro / ".git"), GIT_INDEX_FILE=str(otro / ".git" / "index"))
        try:
            comando = "git commit -m x"
            assert u.pregunta(comando) == secreto_esperado(comando, "app", CON_CLAVE % "config/sa.json")
        finally:
            for clave, valor in previo.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor


def test_secretos_una_plantilla_de_cuenta_de_servicio_no_es_una_clave_y_una_real_si():
    plantilla = "-----BEGIN PRIVATE KEY-----\n<PRIVATE_KEY>\n-----END PRIVATE KEY-----\n"
    with unidad(con_recibo=False) as u:
        u.escribir({"docs/plantilla-sa.json": cuenta_de_servicio("<PRIVATE_KEY>"), "docs/pem-sa.json": cuenta_de_servicio(plantilla)})
        u.calla("git add docs")
        u.escribir({"config/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        comando = "git add docs config"
        assert u.pregunta(comando) == secreto_esperado(comando, "app", CON_CLAVE % "config/admin.json")


SIN_REVISAR = ("no se pudo revisar %s al repo «%s» por una clave privada pegada: no alcanzó el tiempo, o leerlo falló. Confirmar solo si sabes que "
               "no hay ninguna.")
SIN_REVISAR_ANOTADO = "TimeoutError: %s sin revisar en el repo «%s»; el guard preguntó. El plazo se venció."


def test_secretos_si_el_plazo_no_alcanza_para_leer_todo_pregunta_y_dice_cuantos_quedaron_sin_revisar():
    original, leidos = G._clave_pegada, []

    def vence_en_la_segunda(camino):
        leidos.append(Path(camino).as_posix().rsplit("/app/", 1)[-1])
        if len(leidos) % 2 == 0:
            G._LIMITE = time.monotonic() - 1
        return original(camino)

    with unidad(con_recibo=False) as u:
        u.escribir({"nuevo/n%d.txt" % i: "x\n" for i in range(5)})
        u.escribir({"zzz/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        comando = "git add -A"
        G._clave_pegada = vence_en_la_segunda
        try:
            motivo = u.pregunta(comando)
        finally:
            G._clave_pegada = original
        assert leidos[0::2] == ["zzz/admin.json"] * 3, leidos
        assert motivo == secreto_esperado(comando, "app", CON_CLAVE % "zzz/admin.json").replace(
            cita(comando), "\n" + SIN_REVISAR % ("7 archivos que entran", "app") + cita(comando)), motivo
        assert fallas_del_guard(u) == [(e, SIN_REVISAR_ANOTADO % ("7 archivos", "app")) for e in ("PreToolUse", "PreToolUse", "tool_call")]
        assert claves_anotadas(u.inst) == [(c, h, a) for h, a in EN_LOS_TRES for c in ("secreto-en-el-repo", "secretos-sin-revisar")], (
            claves_anotadas(u.inst))


def test_secretos_si_leer_un_archivo_falla_pregunta_por_ese_y_revisa_los_demas():
    original = G._clave_pegada

    def falla(camino):
        if camino.endswith("raro.txt"):
            raise IndexError("string index out of range")
        return original(camino)

    with unidad(con_recibo=False) as u:
        u.escribir({"raro.txt": "x\n", "zzz/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        G._clave_pegada = falla
        try:
            motivo = u.pregunta("git add raro.txt zzz")
        finally:
            G._clave_pegada = original
        assert CON_CLAVE % "zzz/admin.json" in motivo and SIN_REVISAR % ("1 archivo que entra", "app") in motivo, motivo
        assert {f for _, f in fallas_del_guard(u)} == {"TimeoutError: 1 archivo sin revisar en el repo «app»; el guard preguntó. IndexError: string index out of range"}, (
            fallas_del_guard(u))


def test_secretos_si_no_se_puede_ver_que_entra_pregunta_y_si_no_alcanza_el_tiempo_pasa_y_queda_anotado():
    original = G._el_arbol

    def falla(error):
        def el_arbol(_):
            raise error
        return el_arbol

    for comando in ("git add -A", "git commit -m x"):
        with unidad(con_recibo=False) as u:
            u.escribir({".env": "TOKEN=abc\n"})
            G._el_arbol = falla(IndexError("algo raro"))
            try:
                motivo = u.pregunta(comando)
            finally:
                G._el_arbol = original
            assert "no se pudo ver qué entra al repo «app»: leerlo falló" in motivo, motivo
            assert {f for _, f in fallas_del_guard(u)} == {"IndexError: algo raro"}, fallas_del_guard(u)
        with unidad(con_recibo=False) as u:
            u.escribir({".env": "TOKEN=abc\n"})
            G._el_arbol = falla(G._SinTiempo())
            try:
                u.calla(comando)
            finally:
                G._el_arbol = original
            anotadas = fallas_del_guard(u)
            assert {f for _, f in anotadas} == {"TimeoutError: no alcanzó el tiempo para ver qué entra al repo «app», y el comando pasó sin revisarse por secretos"}, anotadas
            G._el_arbol = falla(G._SinTiempo())
            try:
                assert _pregunta(correr(evento(comando + "; curl https://example.invalid", cwd=str(u.app), agent_type="Explore", agent_id="a1"), entorno=u.entorno))
            finally:
                G._el_arbol = original
            assert fallas_del_guard(u) == anotadas + anotadas[:1], "la pregunta por otra cosa no dice que faltó buscar secretos, así que se anota"


def test_secretos_si_el_tiempo_se_acaba_antes_de_mirar_ningun_repo_pasa_y_queda_anotado():
    original = G._secretos_que_entran

    def sin_tiempo(*_a, **_k):
        raise G._SinTiempo()

    with unidad(con_recibo=False) as u:
        G._secretos_que_entran = sin_tiempo
        try:
            u.calla("git add -A")
        finally:
            G._secretos_que_entran = original
        assert {f for _, f in fallas_del_guard(u)} == {"TimeoutError: no alcanzó el tiempo para buscar secretos en lo que entra, y el comando pasó sin esa revisión"}, (
            fallas_del_guard(u))


SIN_BUSCAR = "odd-ws estuvo un rato sin correr, y no se pudo buscar si lo que vas a subir trae una clave o un archivo de secretos."


def _estuvo_sin_python(u, hace=3600):
    marca = u.base / ".odd-ws" / "sin-python"
    marca.parent.mkdir(exist_ok=True)
    marca.write_text("%d\t%s\n" % (time.time() - hace, u.inst), encoding="utf-8")


def test_push_despues_de_estar_sin_python_pregunta_si_lo_que_sube_trae_una_clave_y_limpio_pasa():
    with unidad(con_recibo=False) as u:
        u.escribir({"config.txt": CLAVE_EN_JSON, "a.sql": "tres\n"})
        u.git("add", "-A")
        u.git("commit", "-q", "-m", "con clave")
        for comando in ("git push", "git push origin HEAD", "git status && git push"):
            u.calla(comando)
        _estuvo_sin_python(u)
        for comando in ("git push", "git push origin HEAD", "git status && git push", "git -C %s push" % fw(u.app)):
            motivo = u.pregunta(comando)
            assert "«app» tiene commits sin subir, hechos desde que odd-ws dejó de correr, y traen" in motivo and "config.txt" in motivo and "a.sql" not in motivo, motivo
        assert {clave for clave, _, _ in claves_anotadas(u.inst)} == {G.CLAVE_DE_SECRETO}, claves_anotadas(u.inst)
        u.calla("git status")
        u.calla("ls")
        u.git("reset", "-q", "--soft", "HEAD~1")
        u.git("rm", "-q", "--cached", "config.txt")
        u.git("commit", "-q", "-m", "limpio")
        u.calla("git push")


def test_push_despues_de_estar_sin_python_mira_lo_que_no_tiene_el_remoto_que_nombra_repo():
    with unidad(con_recibo=False) as u:
        for remoto in ("origin", "publico"):
            u.git("init", "-q", "--bare", str(u.base / remoto))
            u.git("remote", "add", remoto, str(u.base / remoto))
        _estuvo_sin_python(u)
        u.escribir({"config.txt": CLAVE_EN_JSON})
        u.git("add", "-A")
        u.git("commit", "-q", "-m", "con clave")
        u.git("push", "-q", "origin", "HEAD")
        for comando in ("git push", "git push --repo=origin", "git push --repo origin", "git push --repo=publico origin HEAD"):
            u.calla(comando)
        for comando in ("git push publico", "git push --repo=publico", "git push --repo publico"):
            assert "config.txt" in u.pregunta(comando), comando


def test_push_despues_de_estar_sin_python_pregunta_si_no_puede_buscar():
    original = G._escritura_de_capa

    def revienta(*_a, **_k):
        raise RuntimeError("falla sembrada")

    with unidad(con_recibo=False) as u:
        _estuvo_sin_python(u)
        for comando in ("git -C %s push" % fw(u.base / "no-existe"), "cd $(pwd) && git push"):
            assert SIN_BUSCAR in u.pregunta(comando), comando
        assert SIN_BUSCAR in u.pregunta("git push", plazo=-1)
        u.calla("git status", plazo=-1)
        G._escritura_de_capa = revienta
        try:
            assert SIN_BUSCAR in u.pregunta("git push")
        finally:
            G._escritura_de_capa = original
        assert {clave for clave, _, _ in claves_anotadas(u.inst)} == {G.CLAVE_DE_SECRETOS_SIN_REVISAR}, claves_anotadas(u.inst)
        os.remove(u.base / ".odd-ws" / "sin-python")
        u.calla("git push", plazo=-1)
        u.calla("cd $(pwd) && git push")


def test_secretos_lo_hallado_en_un_repo_no_se_pierde_si_el_segundo_no_alcanza_el_tiempo():
    original, vistos = G._el_arbol, []

    def el_arbol(arbol):
        vistos.append(arbol)
        if len(vistos) > 1:
            raise G._SinTiempo()
        return original(arbol)

    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "sub/a.txt": "x\n"})
        G._el_arbol = el_arbol
        try:
            motivo = _pregunta(correr(evento("git add .env && git -C sub add a.txt", cwd=str(u.app)), entorno=u.entorno))
        finally:
            G._el_arbol = original
        assert len(vistos) == 2 and motivo and POR_NOMBRE % ".env" in motivo, (vistos, motivo)


def test_secretos_si_fallan_varios_queda_anotada_la_primera_falla():
    original, errores = G._clave_pegada, [IndexError("la primera"), ValueError("la segunda")]

    def falla(_):
        raise errores.pop(0)

    with unidad(con_recibo=False) as u:
        u.escribir({"uno.txt": "x\n", "zdos.txt": "x\n"})
        G._clave_pegada = falla
        try:
            assert _pregunta(correr(evento("git add uno.txt zdos.txt", cwd=str(u.app)), entorno=u.entorno))
        finally:
            G._clave_pegada = original
        assert not errores and [f.rsplit("preguntó. ", 1)[-1] for _, f in fallas_del_guard(u)] == ["IndexError: la primera"], fallas_del_guard(u)


def test_secretos_en_un_commit_un_archivo_que_no_se_puede_leer_no_deja_sin_revisar_los_demas():
    import pre_commit
    original = pre_commit.revisar_blob

    def falla(lector, blob, tamano):
        if tamano == len(b"raro raro raro\n"):
            lector.pedir(blob, tamano)
            lector.leer(blob, 3)
            raise IndexError("string index out of range")
        return original(lector, blob, tamano)

    with unidad(con_recibo=False) as u:
        u.escribir({"a/admin.json": "raro raro raro\n", "b/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"), "c/admin.json": "{}\n"})
        u.git("add", "-A")
        pre_commit.revisar_blob = falla
        try:
            motivo = u.pregunta("git commit -m x")
        finally:
            pre_commit.revisar_blob = original
        assert CON_CLAVE % "b/admin.json" in motivo and SIN_REVISAR % ("1 archivo que entra", "app") in motivo, motivo
        assert {f.rsplit("preguntó. ", 1)[-1] for _, f in fallas_del_guard(u)} == {"IndexError: string index out of range"}, fallas_del_guard(u)


def test_secretos_una_clave_cifrada_con_sangria_y_una_linea_vacia_pregunta():
    clave = ["-----BEGIN RSA PRIVATE " + "KEY-----", "Proc-Type: 4,ENCRYPTED", "DEK-Info: AES-256-CBC,0011", "", "QUJDREVG" * 8, "-----END RSA PRIVATE " + "KEY-----"]
    with unidad(con_recibo=False) as u:
        u.escribir({"secreto.yml": "clave: |\n" + "".join(("  " + linea if linea else "") + "\n" for linea in clave)})
        assert u.pregunta("git add secreto.yml") == secreto_esperado("git add secreto.yml", "app", CON_CLAVE % "secreto.yml")


def test_secretos_tienen_a_lo_sumo_la_mitad_del_plazo_que_queda():
    original, restos = G._clave_pegada, []

    def mide(camino):
        restos.append(G._LIMITE - time.monotonic())
        return original(camino)

    with unidad(con_recibo=False) as u:
        u.escribir({"zz/admin.json": "{}\n"})
        G._clave_pegada = mide
        try:
            assert correr(evento("git add -A", cwd=str(u.app)), entorno=u.entorno) == (0, "", b"")
        finally:
            G._clave_pegada = original
    assert restos and max(restos) <= PLAZO_HOLGADO / 2, restos


def test_secretos_git_dir_y_git_work_tree_delante_de_git_valen_como_sus_opciones():
    with unidad(con_recibo=False) as u:
        u.escribir({"zz/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        app, inst, hallazgo = fw(u.app), fw(u.inst), CON_CLAVE % "zz/admin.json"
        for comando in ("git --git-dir=%s/.git --work-tree=%s add -A" % (app, app), "git --git-dir %s/.git add -A" % app,
                        "git --work-tree=%s add -A" % app, "GIT_DIR=%s/.git GIT_WORK_TREE=%s git add -A" % (app, app),
                        "GIT_WORK_TREE=%s GIT_DIR=%s/.git git stage -A" % (app, app), "GIT_DIR=%s/.git git add -A" % app,
                        "GIT_WORK_TREE=%s git add -A" % app, "env GIT_DIR=%s/.git GIT_WORK_TREE=%s git add -A" % (app, app),
                        "GIT_DIR=../equipo/app/.git GIT_WORK_TREE=../equipo/app git add -A",
                        "cd .. && GIT_DIR=equipo/app/.git GIT_WORK_TREE=equipo/app git add -A"):
            assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", hallazgo), comando
        for comando in ("GIT_DIR=%s/.git GIT_WORK_TREE=%s git status" % (app, app), "GIT_DIR=%s/.git GIT_WORK_TREE=%s git add -n -A" % (app, app),
                        "GIT_DIR=%s/.git git --git-dir=%s/.git --work-tree=%s add -A" % (app, inst, inst),
                        "GIT_DIR=%s/.git GIT_WORK_TREE=%s git add -A" % (inst, inst), "echo GIT_DIR=%s/.git git add -A" % app):
            u.calla(comando, cwd=u.inst)
        otro = u.base / "otro"
        otro.mkdir()
        u.git("init", "-q", cwd=otro)
        comando = "GIT_DIR=%s/.git GIT_WORK_TREE=%s git add -A" % (fw(otro), fw(otro))
        assert u.pregunta(comando) == secreto_esperado(comando, "app", hallazgo), "desde el repo de código se mira como antes"


def test_secretos_el_texto_de_un_heredoc_no_es_un_git_add():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        app = fw(u.app)
        for comando in ("cat <<'EOF' > notas.md\ngit -C %s add -A\nEOF" % app, "cat > notas.md <<EOF\nFecha: $(date)\ngit -C %s add -A\nEOF" % app):
            u.calla(comando, cwd=u.inst)
        for comando in ("cat <<'EOF' | bash\ngit -C %s add -A\nEOF" % app, "cat > notas.md <<EOF\n$(git -C %s add -A)\nEOF" % app):
            assert u.pregunta(comando, cwd=u.inst) == secreto_esperado(comando, "app", POR_NOMBRE % ".env"), comando


def test_secretos_un_enlace_no_se_sigue_y_el_archivo_que_lo_reemplaza_si_se_lee():
    with unidad(con_recibo=False) as u:
        u.git("config", "core.symlinks", "true")
        clave = u.base / "clave.json"
        clave.write_text(cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"), encoding="utf-8")
        enlace = u.app / "config" / "sa.json"
        enlace.parent.mkdir()
        try:
            os.symlink(clave, enlace)
        except OSError:
            print("      (este sistema no deja crear enlaces: lo prueba el CI)")
            return
        u.calla("git add -A")
        u.git("add", "config/sa.json")
        u.git("commit", "-q", "-m", "el enlace")
        enlace.unlink()
        enlace.write_text(clave.read_text(encoding="utf-8"), encoding="utf-8")
        assert u.git("status", "--porcelain", "--", "config") == "T config/sa.json"
        comando = "git add -A"
        assert u.pregunta(comando) == secreto_esperado(comando, "app", CON_CLAVE % "config/sa.json")


def test_secretos_un_submodulo_stageado_no_se_lee_como_un_archivo():
    with unidad(con_recibo=False) as u:
        u.escribir({"vendor/lib": "era un archivo\n"})
        u.git("add", "vendor/lib")
        u.git("commit", "-q", "-m", "el archivo")
        lib = u.app / "vendor" / "lib"
        lib.unlink()
        lib.mkdir()
        u.git("init", "-q", cwd=lib)
        u.escribir({"x.txt": "x\n"}, en=lib)
        u.git("add", "x.txt", cwd=lib)
        u.git("commit", "-q", "-m", "la biblioteca", cwd=lib)
        u.git("add", "vendor/lib")
        assert u.git("diff", "--cached", "--raw", "--", "vendor").split()[1] == "160000"
        u.calla("git commit -m x")
        assert fallas_del_guard(u) == []


def con_la_instancia_dentro(u, repo):
    config = json.loads((u.inst / "workspace.config.json").read_text(encoding="utf-8"))
    config["repos"]["raiz"] = {}
    (u.inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
    (u.inst / "workspace.local.json").write_text(json.dumps({"repos": {"app": {"path": str(u.app)}, "raiz": {"path": str(repo)}}}), encoding="utf-8")
    u.git("init", "-q", cwd=repo)


def test_secretos_con_la_instancia_dentro_del_repo_o_en_una_subcarpeta_tambien_se_miran():
    for en_la_raiz in (True, False):
        with unidad(con_recibo=False) as u:
            repo = u.inst if en_la_raiz else u.inst.parent
            con_la_instancia_dentro(u, repo)
            (repo / ".env").write_text("TOKEN=abc\n", encoding="utf-8")
            comando = "git add .env"
            assert u.pregunta(comando, cwd=repo) == secreto_esperado(comando, "raiz", POR_NOMBRE % ".env"), en_la_raiz
            u.git("add", ".env", cwd=repo)
            comando = "git commit -m x"
            assert u.pregunta(comando, cwd=repo) == secreto_esperado(comando, "raiz", POR_NOMBRE % ".env"), en_la_raiz
            (repo / "limpio.txt").write_text("x\n", encoding="utf-8")
            u.calla("git add limpio.txt", cwd=repo)
            u.escribir({".env": "TOKEN=abc\n"})
            assert u.pregunta("git add -A") == secreto_esperado("git add -A", "app", POR_NOMBRE % ".env"), "el otro repo, como siempre"


SERVICIOS = "el google-services.json no entra al repo"
ADMIN = "la cuenta de Firebase Admin no entra al repo"
DE_LA_CONFIG = "lo de config/ con la clave de Firebase Admin no entra"
GUARDS_ROTOS = ("tus guards de .claude/reglas/guards.json no se pueden leer (%s), así que lo que entra al repo «%s» no se revisó contra "
                "ellos. Confirmar solo si sabes que no entra nada que ellos frenarían.")
GUARDS_ROTOS_ANOTADO = "ValueError: tus guards de .claude/reglas/guards.json no se pueden leer (%s); el guard preguntó"
SIN_REVISAR_CON_GUARDS = ("no se pudo revisar %s al repo «%s» por una clave privada pegada ni contra tus guards de contenido: no alcanzó el tiempo, o "
                          "leerlo falló. Confirmar solo si sabes que no hay ninguna clave ni nada que ellos frenarían.")


def guards_propios(u, *guards, crudo=None):
    ruta = u.inst / ".claude" / "reglas" / "guards.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps({"version": 1, "guards": list(guards)}) if crudo is None else crudo, encoding="utf-8")


def linea_de_secreto(repo, *hallazgos):
    return secreto_esperado("", repo, *hallazgos)[len("guard-comandos pregunta antes de correr el comando: "):-len(cita(""))]


def linea_de_guard(repo, id_, mensaje, *rutas):
    return ("lo que entra al repo «%s» cae en tu guard %s (%s): %s. Confirmar solo si es deliberado y autorizado; si no, déjalo fuera: "
            "súmalo al .gitignore o sácalo del stage con `git restore --staged <archivo>`." % (repo, id_, mensaje, ", ".join(rutas)))


def pregunta_de(comando, *lineas):
    return "guard-comandos pregunta antes de correr el comando: " + "\n".join(lineas) + cita(comando)


def test_guards_propios_uno_por_nombre_pregunta_en_los_tres_hosts_por_lo_que_entra_a_un_repo_de_codigo_y_se_anota_con_su_id():
    with unidad(con_recibo=False) as u:
        u.escribir({"google-services.json": "{}\n", "android/google-services.json": "{}\n", "b.sql": "x\n"})
        u.calla("git add -A")
        guards_propios(u, {"id": "DOC-01", "nombre": "(^|/)google-services\\.json$", "mensaje": SERVICIOS})
        todos = ("android/google-services.json", "google-services.json")
        for comando, rutas in (("git add -A", todos), ("git add .", todos), ("git stage google-services.json", todos[1:]),
                               ("git add android", todos[:1]), ("git add -A && git commit -m x", todos)):
            assert u.pregunta(comando) == pregunta_de(comando, linea_de_guard("app", "DOC-01", SERVICIOS, *rutas)), comando
        for comando in ("git add b.sql a.sql", "git add -n -A", "git status", "echo git add -A", "git commit -m x", "ls"):
            u.calla(comando)
        (u.inst / "google-services.json").write_text("{}\n", encoding="utf-8")
        u.calla("git add -A", cwd=u.inst)
        u.git("add", "google-services.json")
        assert u.pregunta("git commit -m x") == pregunta_de("git commit -m x", linea_de_guard("app", "DOC-01", SERVICIOS, todos[1]))
        assert claves_anotadas(u.inst) == [("guard-DOC-01", h, a) for h, a in EN_LOS_TRES] * 6, claves_anotadas(u.inst)
        crudo = (u.inst / ".claude" / "medicion" / "bloqueos.jsonl").read_bytes()
        assert b"google-services" not in crudo and SERVICIOS.encode("utf-8") not in crudo, "la clave nombra el guard, sin su patrón"
        assert fallas_del_guard(u) == []


def test_guards_propios_por_contenido_por_repo_y_con_nombre_y_contenido_a_la_vez_tambien_desde_el_indice():
    with unidad(con_recibo=False) as u:
        u.escribir({"config/admin.txt": "firebase-adminsdk-abc@demo\n", "config/otro.txt": "nada\n", "docs/nota.md": "firebase-adminsdk\n"})
        guards_propios(u, {"id": "DOC-02", "contenido": "firebase-adminsdk", "mensaje": ADMIN},
                       {"id": "DOC-03", "repos": ["otro"], "nombre": "\\.txt$", "mensaje": "solo en el repo otro"},
                       {"id": "DOC-04", "repos": ["app"], "nombre": "^config/", "contenido": "adminsdk-abc", "mensaje": DE_LA_CONFIG})
        comando = "git add -A"
        assert u.pregunta(comando) == pregunta_de(comando, linea_de_guard("app", "DOC-02", ADMIN, "config/admin.txt", "docs/nota.md"),
                                                  linea_de_guard("app", "DOC-04", DE_LA_CONFIG, "config/admin.txt")), comando
        u.calla("git add config/otro.txt")
        u.git("add", "config/admin.txt")
        u.escribir({"config/admin.txt": "limpio\n"})
        comando = "git commit -m x"
        assert u.pregunta(comando) == pregunta_de(comando, linea_de_guard("app", "DOC-02", ADMIN, "config/admin.txt"),
                                                  linea_de_guard("app", "DOC-04", DE_LA_CONFIG, "config/admin.txt")), comando
        u.git("restore", "--staged", "config/admin.txt")
        u.calla("git add config/admin.txt")


def test_guards_propios_con_la_instancia_dentro_preguntan_y_por_contenido_no_miran_las_reglas_de_la_instancia():
    for en_la_raiz in (True, False):
        with unidad(con_recibo=False) as u:
            repo = u.inst if en_la_raiz else u.inst.parent
            con_la_instancia_dentro(u, repo)
            guards_propios(u, {"id": "DOC-01", "nombre": "(^|/)google-services\\.json$", "mensaje": SERVICIOS},
                           {"id": "DOC-02", "contenido": "adminsdk", "mensaje": ADMIN})
            reglas = u.inst / ".claude" / "reglas"
            suya = reglas.relative_to(repo).as_posix()
            (reglas / "evidencia.md").write_text("DOC-02: entró un adminsdk.\n", encoding="utf-8")
            u.calla("git add %s" % suya, cwd=repo)
            u.git("add", suya, cwd=repo)
            u.calla("git commit -m regla", cwd=repo)
            (u.inst / ".claude" / "nota.md").write_text("adminsdk\n", encoding="utf-8")
            comando = "git add %s/nota.md" % suya.rpartition("/")[0]
            assert u.pregunta(comando, cwd=repo) == pregunta_de(comando, linea_de_guard("raiz", "DOC-02", ADMIN, suya.rpartition("/")[0] + "/nota.md"))
            u.escribir({"nota.md": "adminsdk\n", "otra/.claude/reglas/x.md": "adminsdk\n", "google-services.json": "{}\n"}, en=repo)
            comando = "git add nota.md otra google-services.json"
            assert u.pregunta(comando, cwd=repo) == pregunta_de(comando, linea_de_guard("raiz", "DOC-01", SERVICIOS, "google-services.json"),
                                                                linea_de_guard("raiz", "DOC-02", ADMIN, "nota.md", "otra/.claude/reglas/x.md"))
            (reglas / "google-services.json").write_text("{}\n", encoding="utf-8")
            (reglas / "id_rsa").write_text("x\n", encoding="utf-8")
            comando = "git add " + suya
            assert u.pregunta(comando, cwd=repo) == pregunta_de(comando, linea_de_secreto("raiz", POR_NOMBRE % (suya + "/id_rsa")),
                                                                linea_de_guard("raiz", "DOC-01", SERVICIOS, suya + "/google-services.json"))


def test_guards_propios_se_suman_a_los_secretos_del_plugin_y_ninguna_clave_los_relaja():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n"})
        guards_propios(u, {"id": "DOC-01", "nombre": "\\.env$", "mensaje": "el .env no entra"})
        comando = "git add -A"
        assert u.pregunta(comando) == pregunta_de(comando, linea_de_secreto("app", POR_NOMBRE % ".env"),
                                                  linea_de_guard("app", "DOC-01", "el .env no entra", ".env"))
        guards_propios(u, {"id": "DOC-01", "nombre": "\\.env$", "mensaje": "el .env no entra", "permitir": True})
        motivo = "guards[0].permitir no es una clave conocida (id, repos, nombre, contenido, mensaje)"
        assert u.pregunta(comando) == pregunta_de(comando, linea_de_secreto("app", POR_NOMBRE % ".env"), GUARDS_ROTOS % (motivo, "app"))


def test_guards_propios_un_guards_json_roto_no_tumba_el_hook_pregunta_por_lo_que_entra_y_queda_en_las_fallas():
    try:
        json.loads("{no es json")
    except ValueError as error:
        motivo = "no se puede leer como JSON: %s" % error
    with unidad(con_recibo=False) as u:
        guards_propios(u, crudo="{no es json")
        for comando in ("git status", "ls", "git add -n -A", "git push origin main"):
            u.calla(comando)
        assert fallas_del_guard(u) == []
        comando = "git add -A"
        assert u.pregunta(comando) == pregunta_de(comando, GUARDS_ROTOS % (motivo, "app"))
        assert fallas_del_guard(u) == [(e, GUARDS_ROTOS_ANOTADO % motivo) for e in ("PreToolUse", "PreToolUse", "tool_call")]
        u.escribir({".env": "TOKEN=abc\n"})
        assert u.pregunta(comando) == pregunta_de(comando, linea_de_secreto("app", POR_NOMBRE % ".env"), GUARDS_ROTOS % (motivo, "app"))
        u.git("add", "-A")
        u.git("commit", "-q", "-m", "todo")
        u.calla(comando)


def test_guards_propios_con_uno_valido_que_no_toca_nada_los_secretos_y_lo_demas_salen_igual_que_sin_el_archivo():
    with unidad(con_recibo=False) as u:
        u.escribir({".env": "TOKEN=abc\n", "config/firebase.json": cuenta_de_servicio(CLAVE_EN_JSON), "b.sql": "x\n"})
        comandos = ("git add -A", "git add config", "git add b.sql", "git status", "git commit -m x", "git add -n -A", "ls")
        sin_archivo = [u.en_los_tres(comando) for comando in comandos]
        guards_propios(u, {"id": "DOC-01", "nombre": "nunca\\.coincide$", "mensaje": "m"},
                       {"id": "DOC-02", "contenido": "nunca-coincide", "mensaje": "m"})
        assert [u.en_los_tres(comando) for comando in comandos] == sin_archivo
        guards_propios(u)
        assert [u.en_los_tres(comando) for comando in comandos] == sin_archivo


def test_guards_propios_solo_se_leen_cuando_algo_entra_a_un_repo_de_codigo():
    original, leidos = G.convencion.leer_guards, []

    def cuenta(raiz):
        leidos.append(raiz)
        return original(raiz)

    G.convencion.leer_guards = cuenta
    try:
        with unidad(con_recibo=False) as u:
            guards_propios(u, {"id": "DOC-01", "nombre": "nuevo\\.sql$", "mensaje": "m"})
            for comando, cwd in (("ls", u.app), ("git status", u.app), ("git log -1", u.app), ("echo git add -A", u.app),
                                 ("git add -n -A", u.app), ("git add -A", u.inst), ("git diff", u.app)):
                correr(evento(comando, cwd=str(cwd)), entorno=u.entorno)
            assert leidos == [], leidos
            correr(evento("git add -A", cwd=str(u.app)), entorno=u.entorno)
            assert len(leidos) == 1, leidos
    finally:
        G.convencion.leer_guards = original


def test_guards_propios_si_el_plazo_no_alcanza_lo_dicen_tambien_por_los_guards_de_contenido():
    original, leidos = G._clave_pegada, []

    def vence_en_la_segunda(camino):
        leidos.append(camino)
        if len(leidos) % 2 == 0:
            G._LIMITE = time.monotonic() - 1
        return original(camino)

    with unidad(con_recibo=False) as u:
        u.escribir({"nuevo/n%d.txt" % i: "x\n" for i in range(5)})
        u.escribir({"zzz/admin.json": cuenta_de_servicio("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC")})
        guards_propios(u, {"id": "DOC-02", "contenido": "nunca-coincide", "mensaje": "m"})
        comando = "git add -A"
        G._clave_pegada = vence_en_la_segunda
        try:
            motivo = u.pregunta(comando)
        finally:
            G._clave_pegada = original
        assert motivo == pregunta_de(comando, linea_de_secreto("app", CON_CLAVE % "zzz/admin.json"),
                                     SIN_REVISAR_CON_GUARDS % ("7 archivos que entran", "app")), motivo
        assert fallas_del_guard(u) == [(e, SIN_REVISAR_ANOTADO % ("7 archivos", "app")) for e in ("PreToolUse", "PreToolUse", "tool_call")]


def test_red_un_subagente_que_commitea_y_sale_a_la_red_recibe_la_pregunta_del_recibo():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir({"a.sql": "uno\nCAMBIO DESPUES\n"})
        comando = "git commit -m x && curl -s https://example.invalid/x"
        del_principal = _pregunta(correr(evento(comando, cwd=str(u.app)), entorno=u.entorno))
        del_subagente = _pregunta(correr(revisor(comando, u.app), entorno=u.entorno))
        assert del_principal.startswith(encabezado_de_la_entrega(u, NO_ES_LO_REVISADO)), del_principal
        assert del_subagente == del_principal, del_subagente
        solo_red = _pregunta(correr(revisor("curl -s https://example.invalid/x", u.app), entorno=u.entorno))
        assert solo_red and "sale a la red" in solo_red, solo_red


GH_FUERA_DE_LA_LISTA = ("fuera de la lista corta de gh de solo lectura (pr view, pr checks, pr list, pr diff, run view, run list y api "
                        "sin campos ni método)")
GH_POR_NOMBRE = "el repo va por su nombre de GitHub y no por una ruta, así que no se puede saber si es uno de esos"
EN_DB = "el repo «db», que el agente solo lee (repos.db.agent_readonly en workspace.config.json)"
EN_LA_INSTANCIA = "una instancia con repos que el agente solo lee (agent_readonly en workspace.config.json)"
GH_LECTURAS = ("gh pr view 12", "gh pr checks 12 --watch", "gh pr list --state open", "gh pr diff 12 > x.patch", "gh run view 123 --log",
               "gh run list", "gh api repos/o/r/pulls --jq .[].title", "gh api graphql -H 'X-Y: z' --paginate", "gh pr view -R o/r 12",
               "gh --version", "gh", "GH_TOKEN=x gh pr list", "timeout 30 gh pr checks 1", "gh pr view 12 && gh run list",
               'bash -c "gh pr view 1"', "gh pr view 12 2>&1 | head", "(gh pr view 1)", "{ gh run list; }")


def gh_esperado(que, donde, porque, comando):
    return ("guard-comandos pregunta antes de correr el comando: gh %s en %s: %s. Confirmar solo si es deliberado y autorizado."
            % (que, donde, porque)) + cita(comando)


def gh_en_los_tres(comando, cwd, entorno, **extra):
    with plataforma("posix"):
        codex = correr(evento(comando, cwd=str(cwd), **extra), entorno=entorno, host="codex")
    pi = correr(evento_pi(comando, cwd), entorno=entorno, host="pi")
    return correr(evento(comando, cwd=str(cwd), **extra), entorno=entorno), codex, pi


def gh_pregunta(comando, cwd, entorno, **extra):
    claude, codex, pi = gh_en_los_tres(comando, cwd, entorno, **extra)
    motivo = _pregunta(claude)
    assert motivo, (comando, claude)
    assert negado_en_codex(codex) == motivo + NOTA_CODEX, (comando, codex)
    datos = json.loads(pi[1]) if pi[0] == 0 and pi[1] else {}
    assert datos == {"accion": "bloquear", "texto": motivo + NOTA_PI}, (comando, pi)
    return motivo


def gh_pasa(comando, cwd, entorno, **extra):
    libre_pi = correr(evento_pi("ls", cwd), entorno=entorno, host="pi")
    salidas = gh_en_los_tres(comando, cwd, entorno, **extra)
    assert salidas == ((0, "", b""), (0, "", b""), libre_pi), (comando, salidas)


def test_gh_el_principal_en_un_repo_protegido_corre_las_lecturas_de_la_lista():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in GH_LECTURAS:
            gh_pasa(comando, db, entorno)
        gh_pasa("cd '%s' && gh pr view 12" % fw(db), inst, entorno)


def test_gh_el_principal_en_un_repo_protegido_pregunta_lo_que_no_es_de_la_lista():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        comando = "gh pr create --fill"
        assert gh_pregunta(comando, db, entorno) == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando)
        casos = (("gh pr merge 12 --squash", db, "pr merge"), ("gh pr comment 12 -b x", db, "pr comment"),
                 ("gh pr review 12 --approve", db, "pr review"), ("gh pr checkout 12", db, "pr checkout"), ("gh pr", db, "pr"),
                 ("gh issue list", db, "issue list"), ("gh repo view", db, "repo view"), ("gh release create v1", db, "release create"),
                 ("gh workflow run ci.yml", db, "workflow run"), ("gh run rerun 1", db, "run rerun"), ("gh auth login", db, "auth login"),
                 ("gh browse", db, "browse"), ("gh PR view 1", db, "PR view"), ("gh pr view 12 && gh pr merge 12", db, "pr merge"),
                 ("gh pr view 1; gh pr close 1", db, "pr close"), ("cd '%s' && gh pr create" % fw(db), inst, "pr create"),
                 ("bash -c 'gh pr merge 1'", db, "pr merge"), ("echo 1 | xargs gh pr close", db, "pr close"),
                 ("{ gh pr merge 1; }", db, "pr merge"), ('"C:/Program Files/GitHub CLI/gh.exe" pr create', db, "pr create"),
                 ("GH_TOKEN=x gh pr create", db, "pr create"), ("bash <<'EOF'\ngh pr create\nEOF", db, "pr create"))
        for comando, cwd, que in casos:
            esperado = gh_esperado(que, EN_DB, GH_FUERA_DE_LA_LISTA, comando)
            assert gh_pregunta(comando, cwd, entorno) == esperado, comando
        for comando, que in (("& gh pr create", "pr create"), ("g`h pr create", "pr create"), ("$r = gh pr merge 1", "pr merge"),
                             ('powershell -Command "gh pr create"', "pr create")):
            for host, herramienta in (("claude-code", "PowerShell"), ("codex", "Bash")):
                with plataforma("nt"):
                    salida = correr(evento(comando, cwd=str(db), herramienta=herramienta), entorno=entorno, host=host)
                motivo = _pregunta(salida) if host == "claude-code" else negado_en_codex(salida)
                assert motivo and motivo.startswith(gh_esperado(que, EN_DB, GH_FUERA_DE_LA_LISTA, comando)), (host, comando, motivo)
    with carpeta() as base:
        inst = instancia(base, "{ rota")
        motivo = gh_pregunta("gh pr create", base, entorno_de(inst))
        assert motivo.startswith("guard-comandos pregunta antes de correr el comando: gh pr create en un repo cualquiera, con la "
                                 "configuración de la instancia rota"), motivo
        gh_pasa("gh pr view 1", base, entorno_de(inst))


def test_gh_api_con_campos_o_metodo_pregunta_y_sin_ellos_pasa():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for argumentos, opcion in (("-f title=x", "-f"), ("-F n=1", "-F"), ("--field title=x", "--field"), ("--raw-field b=x", "--raw-field"),
                                   ("-X POST", "-X"), ("--method POST", "--method"), ("--input body.json", "--input"),
                                   ("-XPATCH", "-X"), ("--method=DELETE", "--method"), ("-ftitle=x", "-f"), ("--field=a=b", "--field"),
                                   ("--input=-", "--input"), ("-iX PUT", "-iX"), ("-X GET", "-X")):
            comando = "gh api repos/o/r/pulls %s" % argumentos
            assert gh_pregunta(comando, db, entorno) == gh_esperado("api " + opcion, EN_DB, GH_FUERA_DE_LA_LISTA, comando), comando
        for comando in ("gh api repos/o/r/pulls", "gh api user --jq .login", "gh api repos/o/r -H 'Accept: x' -i", "gh api graphql --paginate"):
            gh_pasa(comando, db, entorno)


def test_gh_en_una_sustitucion_o_junto_a_una_comilla_escapada_se_lee_como_suelto():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ("R=$(gh pr view 1 --json title)", "echo `gh pr list`", "diff <(gh pr diff 1) x.patch", "$(gh pr view 1)"):
            gh_pasa(comando, db, entorno)
        for comando in ('echo "$(gh pr create --fill)"', "R=$(gh pr create)", 'gh pr view \\" ; gh pr create'):
            motivo = gh_pregunta(comando, db, entorno)
            assert motivo == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando), (comando, motivo)
        for comando in ("R=$(gh pr create)", "echo `gh pr merge 1`"):
            gh_pasa(comando, app, entorno)


def test_gh_con_el_repo_por_nombre_pregunta_aunque_el_cwd_no_sea_protegido():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando, que in (("gh pr create -R o/r --fill", "pr create con -R"), ("gh pr merge 1 --repo o/r", "pr merge con --repo"),
                             ("gh pr merge 1 --repo=o/r", "pr merge con --repo"), ("gh pr close 1 -Ro/r", "pr close con -R"),
                             ("gh issue create -wR o/r", "issue create con -R"), ("GH_REPO=o/r gh pr create", "pr create con GH_REPO"),
                             ("export GH_REPO=o/r; gh pr create", "pr create con GH_REPO")):
            for cwd in (app, db, inst):
                motivo = gh_pregunta(comando, cwd, entorno)
                assert motivo == gh_esperado(que, EN_LA_INSTANCIA, GH_POR_NOMBRE, comando), (comando, cwd, motivo)
        con_variable = dict(entorno, GH_REPO="o/r")
        comando = "gh pr create --fill"
        assert gh_pregunta(comando, app, con_variable) == gh_esperado("pr create con GH_REPO", EN_LA_INSTANCIA, GH_POR_NOMBRE, comando)
        for comando in ("gh pr view -R o/r 1", "gh pr list --repo=o/r", "GH_REPO=o/r gh run list"):
            gh_pasa(comando, app, entorno)
        gh_pasa("gh pr view 1", app, con_variable)


def test_gh_fuera_de_un_repo_protegido_sigue_igual():
    escrituras = ("gh pr create --fill", "gh pr merge 1", "gh api -X POST repos/o/r/issues -f title=x", "R=$(gh pr create)",
                  "gh issue comment 1 -b x")
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in escrituras:
            for cwd in (app, inst):
                gh_pasa(comando, cwd, entorno)
    with carpeta() as base:
        inst = instancia(base)
        for comando in escrituras + ("gh pr create -R o/r", "GH_REPO=o/r gh pr create"):
            gh_pasa(comando, inst, entorno_de(inst))


def test_gh_un_repo_delante_del_subcomando_se_aparta_y_sigue_contando_para_la_pregunta():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ("gh -R o/r pr view 1", "gh -Ro/r pr view 1", "gh --repo o/r pr checks 1", "gh --repo=o/r run list",
                        "gh -R o/r api repos/o/r/pulls"):
            gh_pasa(comando, app, entorno)
            gh_pasa(comando, db, entorno)
        for comando, que in (("gh -R o/r pr create --fill", "pr create con -R"), ("gh --repo=o/r pr merge 1", "pr merge con --repo"),
                             ("gh -Ro/r issue create -t x", "issue create con -R"), ("gh --repo o/r api -X POST x", "api -X con --repo")):
            for cwd in (app, db):
                assert gh_pregunta(comando, cwd, entorno) == gh_esperado(que, EN_LA_INSTANCIA, GH_POR_NOMBRE, comando), (comando, cwd)


def test_gh_el_texto_de_un_argumento_no_cuenta_como_repo_por_nombre():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ('gh pr create -t "-Release notes" --fill', "gh pr create --title -Rx -b y", 'gh pr comment 1 -b "-R o/r"',
                        "gh pr create --body-file -Rnotas.md --fill", 'gh pr create -t "usa GH_REPO" --fill',
                        "gh pr create -b 'GH_REPO=o/r no aplica' --fill", "gh issue create -F - <<'EOF'\nGH_REPO=o/r\nEOF",
                        "gh pr create -t \"it's\" -b 'say \"GH_REPO\"' --fill"):
            gh_pasa(comando, app, entorno)
        for comando, que in (('export GH_REPO="o/r"; gh pr create', "pr create con GH_REPO"), ("gh pr merge 1 -m -R o/r", "pr merge con -R"),
                             ("gh pr create -t x -R o/r", "pr create con -R"), ("gh pr create -t x -Ro/r", "pr create con -R"),
                             ("bash -c 'GH_REPO=o/r gh pr create'", "pr create con GH_REPO"),
                             ("gh api repos/$GH_REPO/issues -f title=x", "api -f con GH_REPO"),
                             ("$env:GH_REPO = 'o/r'; gh pr create", "pr create con GH_REPO")):
            assert gh_pregunta(comando, app, entorno) == gh_esperado(que, EN_LA_INSTANCIA, GH_POR_NOMBRE, comando), comando


def test_gh_una_asignacion_entre_comillas_no_esconde_el_gh_ni_el_repo_por_nombre():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ('GH_REPO="o/r" gh pr create --fill', "GH_REPO='o/r' gh pr create --fill", 'export "GH_REPO=o/r"; gh pr create',
                        "declare -x 'GH_REPO=o/r'; gh pr create", 'env "GH_REPO=o/r" gh pr create'):
            for cwd in (app, db, inst):
                motivo = gh_pregunta(comando, cwd, entorno)
                assert motivo == gh_esperado("pr create con GH_REPO", EN_LA_INSTANCIA, GH_POR_NOMBRE, comando), (comando, cwd, motivo)
        for comando in ('echo "GH_REPO=o/r"; gh pr create --fill', 'gh pr create -b "GH_REPO=o/r" --fill',
                        'env DEBUG=1 gh pr create -b "GH_REPO=o/r" --fill'):
            gh_pasa(comando, app, entorno)


def test_gh_el_repo_por_nombre_de_powershell_sigue_contando():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando, que in (("Set-Item env:GH_REPO o/r; gh pr merge 1 --squash", "pr merge"),
                             ("Set-Item -Path Env:GH_REPO -Value o/r; gh pr merge 1", "pr merge"),
                             ("Set-Item -Path 'Env:\\GH_REPO' -Value o/r; gh pr merge 1", "pr merge"),
                             ("[Environment]::SetEnvironmentVariable('GH_REPO','o/r'); gh pr create --fill", "pr create"),
                             ('[System.Environment]::SetEnvironmentVariable( "GH_REPO", "o/r" ); gh pr create --fill', "pr create"),
                             ("${env:GH_REPO} = 'o/r'; gh pr create --fill", "pr create"),
                             ("New-Item -Path env:GH_REPO -Value o/r; gh pr create --fill", "pr create")):
            esperado = gh_esperado(que + " con GH_REPO", EN_LA_INSTANCIA, GH_POR_NOMBRE, comando)
            assert gh_pregunta(comando, app, entorno) == esperado, comando
            assert _pregunta(correr(evento(comando, cwd=str(app), herramienta="PowerShell"), entorno=entorno)) == esperado, comando
        for comando in ('gh pr create -t "Set-Item env:GH_REPO x" --fill', "gh pr create -b 'SetEnvironmentVariable(GH_REPO)' --fill",
                        "gh issue create -F - <<'EOF'\n$env:GH_REPO = 'o/r'\nEOF"):
            gh_pasa(comando, app, entorno)


GH_RUTAS_EN_EL_TEXTO = ('gh issue create -t "Bug in / page" -b x', 'gh pr create -t x -b "cd .. && make"',
                        'gh pr comment 1 -b "Fixes the / route"', 'gh pr create -t x -b "config lives in ~"')


def test_gh_fuera_de_un_repo_protegido_no_lee_rutas_en_el_texto_de_sus_argumentos():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst, HOME=str(base), USERPROFILE=str(base))
        for comando in GH_RUTAS_EN_EL_TEXTO + ('gh pr create -t x -b "ver %s/notas"' % fw(db), "gh pr create -F %s/cuerpo.md" % fw(db),
                                               "cat '%s/cuerpo.md' | gh pr create -F -" % fw(db)):
            gh_pasa(comando, app, entorno)
        for comando in GH_RUTAS_EN_EL_TEXTO:
            que = " ".join(comando.split()[1:3])
            assert gh_pregunta(comando, db, entorno) == gh_esperado(que, EN_DB, GH_FUERA_DE_LA_LISTA, comando), comando
            assert _pregunta(correr(revisor(comando, app), entorno=entorno)) == red_esperada("gh sale a la red", comando), comando
            writer = evento(comando, cwd=str(app), agent_type="writer-sql", agent_id="w1")
            assert correr(writer, entorno=entorno) == (0, "", b""), comando
        gh_pasa('echo \\" gh', db, entorno)
    with carpeta() as base:
        inst = instancia(base, "{ rota")
        for comando in GH_RUTAS_EN_EL_TEXTO:
            motivo = gh_pregunta(comando, base, entorno_de(inst, HOME=str(base), USERPROFILE=str(base)))
            assert motivo.startswith("guard-comandos pregunta antes de correr el comando: gh %s en un repo cualquiera, con la "
                                     "configuración de la instancia rota" % " ".join(comando.split()[1:3])), motivo


def test_gh_pregunta_si_el_cwd_o_un_paso_del_comando_lo_lleva_a_un_repo_protegido():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst, HOME=str(base), USERPROFILE=str(base))
        casos = (("gh pr create --fill", db), ("cd '%s' && gh pr create --fill" % fw(db), app),
                 ("cd ../equipo/db && gh pr create --fill", app), ("cd .. && cd equipo && cd db && gh pr create --fill", app),
                 ("cd ~/equipo/db && gh pr create --fill", app), ("pushd '%s'; gh pr create --fill; popd" % fw(db), app),
                 ("pushd ..; popd; cd ../equipo/db; gh pr create --fill", app), ("(cd '%s' && gh pr create --fill)" % fw(db), app),
                 ("{ cd '%s'; gh pr create --fill; }" % fw(db), app), ("bash -c 'cd \"%s\" && gh pr create --fill'" % fw(db), app),
                 ("bash <<'EOF'\ncd '%s'\ngh pr create --fill\nEOF" % fw(db), app),
                 ("git -C '%s' status && gh pr create --fill" % fw(db), app),
                 ("git -C .. -C equipo/db log -1 && gh pr create --fill", app),
                 ("git --git-dir='%s/.git' log -1 && gh pr create --fill" % fw(db), app),
                 ("GIT_DIR=%s/.git gh pr create --fill" % fw(db), app), ("export GIT_WORK_TREE=../equipo/db; gh pr create --fill", app),
                 ("env --chdir=../equipo/db gh pr create --fill", app),
                 ("cd \"$(git -C '%s' rev-parse --show-toplevel)\" && gh pr create --fill" % fw(db), app),
                 ("cd '%s/$SIN_VALOR' && gh pr create --fill" % fw(db), app), ("R=$(cd ../equipo/db && gh pr create --fill)", app))
        for comando, cwd in casos:
            assert gh_pregunta(comando, cwd, entorno) == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando), (comando, cwd)
        for comando, que in (("cd '%s' && R=$(gh pr create)" % fw(db), "pr create"), ("pushd ../equipo/db && echo `gh pr merge 1`", "pr merge"),
                             ('echo \\"; cd ../equipo/db; gh pr create --fill \\"', "pr create")):
            assert gh_pregunta(comando, app, entorno) == gh_esperado(que, EN_DB, GH_FUERA_DE_LA_LISTA, comando), comando
        for comando in ("cd '%s' && gh pr view 12" % fw(db), "git -C '%s' status && gh pr checks 1" % fw(db)):
            gh_pasa(comando, app, entorno)
        for comando in ("cd .. && gh pr create --fill", "cd '%s' && gh pr create --fill" % fw(app / "db"), "cd ~ && gh pr create --fill",
                        "git -C .. status && gh pr create --fill", "gh pr create --fill && echo cd ../equipo/db",
                        'gh pr create -t x -b "$(cat %s/notas)"' % fw(db), "cd $SIN_VALOR && gh pr create --fill"):
            gh_pasa(comando, app, entorno)
        for comando in ("Set-Location '%s'; gh pr create --fill" % fw(db), "cd -Path ../equipo/db; gh pr create --fill",
                        "Set-Lo`cation ../equipo/db; gh pr create --fill", "$env:GIT_DIR = '%s/.git'; gh pr create --fill" % fw(db),
                        'powershell -Command "Push-Location ../equipo/db; gh pr create --fill"'):
            for host, herramienta in (("claude-code", "PowerShell"), ("codex", "Bash")):
                with plataforma("nt"):
                    salida = correr(evento(comando, cwd=str(app), herramienta=herramienta), entorno=entorno, host=host)
                motivo = _pregunta(salida) if host == "claude-code" else negado_en_codex(salida)
                assert motivo and motivo.startswith(gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando)), (host, comando, motivo)
    with mundo() as m:
        entorno = entorno_de(m.inst)
        for comando, cwd in (("gh pr create --fill", m.worktree), ("cd '%s' && gh pr create --fill" % fw(m.worktree), m.inst)):
            assert gh_pregunta(comando, cwd, entorno) == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando), (comando, cwd)


def test_gh_una_carpeta_que_el_comando_arma_se_ve_por_lo_que_nombran_sus_otros_pasos():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst, HOME=str(base), USERPROFILE=str(base))
        for comando in ("D=../equipo/db; cd $D; gh pr create --fill", "for d in ../equipo/db; do cd $d && gh pr create --fill; done",
                        "cd $(dirname ../equipo/db/x) && gh pr create --fill", 'D="%s"; cd "$D" && gh pr create --fill' % fw(db),
                        "bash -c 'D=../equipo/db; cd $D; gh pr create --fill'"):
            assert gh_pregunta(comando, app, entorno) == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando), comando
        for comando in ("cd $SIN_VALOR && gh pr create --fill", 'cd $SIN_VALOR && gh pr create -t "Bug in / page" -b x',
                        "cd $SIN_VALOR && gh pr create -b 'ver ../equipo/db'", "D=../otro; cd $D; gh pr create --fill",
                        "D=../equipo/db; cd $D; gh pr view 1", "bash -c 'cd $SIN_VALOR && gh pr create -t \"Bug in / page\"'"):
            gh_pasa(comando, app, entorno)
        comando = "$D = '../equipo/db'; Set-Location $D; gh pr create --fill"
        for host, herramienta in (("claude-code", "PowerShell"), ("codex", "Bash")):
            with plataforma("nt"):
                salida = correr(evento(comando, cwd=str(app), herramienta=herramienta), entorno=entorno, host=host)
            motivo = _pregunta(salida) if host == "claude-code" else negado_en_codex(salida)
            assert motivo and motivo.startswith(gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando)), (host, motivo)


def test_gh_un_subagente_sigue_con_la_pregunta_de_la_red_y_un_writer_pasa():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for comando in ("gh pr create --fill", "gh pr view 12", "gh pr create -R o/r"):
            motivo = _pregunta(correr(revisor(comando, db), entorno=entorno))
            assert motivo == red_esperada("gh sale a la red", comando), (comando, motivo)
            negado = negado_en_codex(correr(revisor(comando, db), entorno=entorno, host="codex"))
            assert negado == red_esperada("gh sale a la red", comando) + SIN_CONFIRMACION_CODEX, (comando, negado)
            for host in ("claude-code", "codex"):
                writer = evento(comando, cwd=str(db), agent_type="writer-sql", agent_id="w1")
                assert correr(writer, entorno=entorno, host=host) == (0, "", b""), (host, comando)
        comando = "gh pr create --fill"
        for extra in ({"agent_type": "Explore"}, {"agent_type": "Explore", "agent_id": ""}):
            assert gh_pregunta(comando, db, entorno, **extra) == gh_esperado("pr create", EN_DB, GH_FUERA_DE_LA_LISTA, comando), extra


def decision_sin_cita(salida, comando):
    codigo, _, error = salida
    if codigo == 2:
        return "block", error.decode("utf-8").replace(cita(comando), "")
    return "ask", (_pregunta(salida) or negado_en_codex(salida) or "").replace(cita(comando), "")


def test_gh_lo_que_ya_bloqueaba_o_preguntaba_conserva_su_mensaje():
    with carpeta() as base:
        inst, app, db = instancia_con_todo(base)
        entorno = entorno_de(inst)
        for e, _ in comandos_que_frena(inst, app, db):
            for sufijo in (" && gh pr create --fill", " && gh pr create -R o/r"):
                comando = e["tool_input"]["command"]
                for host in ("claude-code", "codex"):
                    antes = decision_sin_cita(correr(e, entorno=entorno, host=host), comando)
                    con_gh = dict(e, tool_input={"command": comando + sufijo})
                    assert decision_sin_cita(correr(con_gh, entorno=entorno, host=host), comando + sufijo) == antes, (host, comando)
    with unidad() as u:
        otro = u.base / "equipo" / "db"
        otro.mkdir(parents=True)
        config = json.loads((u.inst / "workspace.config.json").read_text(encoding="utf-8"))
        config["repos"]["db"] = {"agent_readonly": True}
        (u.inst / "workspace.config.json").write_text(json.dumps(config), encoding="utf-8")
        local = {"repos": {"app": {"path": str(u.app)}, "db": {"path": str(otro)}}}
        (u.inst / "workspace.local.json").write_text(json.dumps(local), encoding="utf-8")
        u.git("add", "a.sql", "nuevo.sql")
        u.escribir({"a.sql": "uno\nCAMBIO DESPUES\n"})
        comando = "git commit -m x && gh pr create -R o/r"
        motivo = u.pregunta(comando)
        assert motivo.startswith(encabezado_de_la_entrega(u, NO_ES_LO_REVISADO)), motivo
        assert u.pregunta("gh pr create -R o/r") == gh_esperado("pr create con -R", EN_LA_INSTANCIA, GH_POR_NOMBRE, "gh pr create -R o/r")


def test_red_reconoce_el_programa_detras_de_lo_que_lo_envuelve():
    casos = (("curl -s x", "curl"), ("GH_TOKEN=x gh api user", "gh"), ("timeout 30 gh api repos/o/r", "gh"), ("command -v gh", None),
             ("gh --version", None), ("gh --version x", "gh"), ("echo curl", None), ("xargs -n 1 curl -sO", "curl"),
             ("sudo -u root curl x", "curl"), ("$r = irm x", "irm"), ("{ curl -s x", "curl"), ("(iwr x).Content", "iwr"),
             ("/usr/bin/curl -s x", "curl"), ("'curl' x", "curl"), ("x 'curl'", None), ("env A=1 B=2 wget x", "wget"),
             ("% { iwr $_ }", "iwr"), ("GH.exe pr list", "GH"), ("", None))
    for texto, palabra in casos:
        leidas = G._de_red(G.lector.leer(texto, False))
        assert [orden.programa for orden in leidas] == ([palabra] if palabra else []), (texto, leidas)


def test_entrega_un_add_u_en_el_mismo_comando_cuenta_lo_versionado_que_cambio_despues_de_la_revision():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git add -u && git commit -m x")
        u.escribir({"c.txt": "tocado\n"})
        u.calla("git commit -m x")
        assert NO_ES_LO_REVISADO in u.pregunta("git add -u && git commit -m x"), "c.txt entra y nadie lo revisó"


def test_entrega_un_add_con_comodin_o_un_commit_con_pathspec_from_file_pregunta_porque_no_se_lee_que_entra():
    with unidad() as u:
        u.git("add", "a.sql", "nuevo.sql")
        u.calla("git commit -m x")
        for comando, porque in (("git add *.sql && git commit -m x", "git add con una ruta con comodín o con magia de pathspec"),
                                ("git commit --pathspec-from-file=lista.txt -m x", "--pathspec-from-file")):
            assert porque in u.pregunta(comando), comando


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
