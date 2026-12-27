import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { combinar, contexto, correrEvento, hooksDe, interpreteDe, interpreteDeLaSesion, leerLista, pythonDe, writerDe } from "./nucleo.ts";
import type { Hook, ListaDeHooks, Resultado } from "./nucleo.ts";
import { AGENTES_POR_EVENTO } from "./pi.ts";

const PLUGIN = dirname(dirname(fileURLToPath(import.meta.url)));
const PYTHON = pythonDe(leerLista(join(PLUGIN, "hooks", "hooks.pi.json")));
const RESPONDE = "import sys\nsys.stdin.buffer.read()\nsys.stdout.buffer.write(sys.argv[1].encode('utf-8'))\n";
const ECO = [
  "import json, os, sys",
  "datos = json.loads(sys.stdin.buffer.read())",
  "texto = json.dumps({'entrada': datos, 'cwd': os.getcwd(), 'args': sys.argv[1:]})",
  "sys.stdout.write(json.dumps({'accion': 'contexto', 'texto': texto}))",
  "",
].join("\n");
const SALE_CON_3 = "import sys\nsys.stdin.read()\nsys.stderr.write('primera linea\\nalgo se rompio\\n')\nsys.exit(3)\n";
const DUERME = "import os, sys, time\nopen(sys.argv[1], 'w').write(str(os.getpid()))\ntime.sleep(600)\n";
const FACTOR_DE_CARGA = 10;
const SIN_PYTHON = process.platform === "win32"
  ? /no hay un python-que-no-existe-odd-ws fuera del alias de WindowsApps, ni en el PATH ni en %LOCALAPPDATA%\\Python\\bin/
  : /no se pudo lanzar python-que-no-existe-odd-ws \(ENOENT\)/;
const ESPERA = [
  "import os, sys, time",
  "sys.stdin.read()",
  "fin = time.monotonic() + 60",
  "while time.monotonic() < fin:",
  "    if os.path.exists(sys.argv[1]):",
  "        sys.exit(0)",
  "    time.sleep(0.05)",
  "sys.stdout.write('{\"accion\": \"bloquear\", \"texto\": \"corrieron en serie\"}')",
  "",
].join("\n");
const MARCA = "import sys\nsys.stdin.read()\nopen(sys.argv[1], 'w').close()\n";

const OCUPADO = ["EPERM", "EBUSY", "ENOTEMPTY"];
const INTENTOS_DE_BORRADO = 50;

async function borrar(base: string): Promise<void> {
  for (let intento = 1; ; intento += 1) {
    try {
      rmSync(base, { recursive: true, force: true });
      return;
    } catch (fallo) {
      if (intento >= INTENTOS_DE_BORRADO || !OCUPADO.includes(String((fallo as { code?: unknown }).code))) {
        throw fallo;
      }
      await new Promise((listo) => setTimeout(listo, 200));
    }
  }
}

function conTemporal(prueba: (base: string) => Promise<void>): () => Promise<void> {
  return async () => {
    const base = mkdtempSync(join(tmpdir(), "odd-ws-nucleo-"));
    let error: unknown;
    try {
      await prueba(base);
    } catch (fallo) {
      error = fallo;
    }
    try {
      await borrar(base);
    } catch (fallo) {
      error ??= fallo;
    }
    if (error !== undefined) {
      throw error;
    }
  };
}

function pluginFalso(base: string, scripts: Record<string, string>): string {
  const raiz = join(base, "plugin");
  mkdirSync(join(raiz, "scripts"), { recursive: true });
  for (const [nombre, codigo] of Object.entries(scripts)) {
    writeFileSync(join(raiz, "scripts", nombre), codigo);
  }
  return raiz;
}

function hook(script: string, args: string[] = [], timeout = 20): Hook {
  return { script, args, timeout };
}

function lista(hooks: ListaDeHooks["hooks"], python = PYTHON): ListaDeHooks {
  return { python, pythonWindows: python, hooks };
}

async function correrUno(base: string, codigo: string, args: string[] = [], timeout = 20, python = PYTHON): Promise<Resultado> {
  const lugar = mkdtempSync(join(base, "caso-"));
  const plugin = pluginFalso(lugar, { "prueba.py": codigo });
  const resultados = await correrEvento({
    lista: lista({ tool_call: [{ hooks: [hook("prueba.py", args, timeout)] }] }, python),
    plugin,
    evento: "tool_call",
    herramienta: "bash",
    entrada: { type: "tool_call", toolName: "bash" },
    cwd: lugar,
  });
  assert.equal(resultados.length, 1);
  return resultados[0];
}

function escribirLista(base: string, texto: string): string {
  const ruta = join(base, "hooks.pi.json");
  writeFileSync(ruta, texto);
  return ruta;
}

function canonica(ruta: string): string {
  const real = realpathSync.native(ruta);
  return process.platform === "win32" ? real.toLowerCase() : real;
}

function vivo(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

test("leerLista acepta hooks.pi.json y nombra lo que no tiene la forma", conTemporal(async (base) => {
  const real = leerLista(join(PLUGIN, "hooks", "hooks.pi.json"));
  assert.equal(typeof real.python, "string");
  assert.ok(real.hooks.tool_call.length > 0);
  const sana = { python: "p3", pythonWindows: "pw", hooks: { tool_call: [{ tools: ["bash"], hooks: [hook("a.py", ["--x"], 5)] }] } };
  assert.deepEqual(leerLista(escribirLista(base, JSON.stringify(sana))), sana);
  assert.throws(() => leerLista(join(base, "no-existe.json")), /no se puede leer/);
  assert.throws(() => leerLista(escribirLista(base, "{roto")), /no es JSON/);
  const rotas: unknown[] = [
    [],
    { ...sana, python: "" },
    { ...sana, pythonWindows: 7 },
    { python: "p", pythonWindows: "p" },
    { ...sana, hooks: { tool_call: {} } },
    { ...sana, hooks: { tool_call: [{ tools: "bash", hooks: [] }] } },
    { ...sana, hooks: { tool_call: [{ tools: [""], hooks: [] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: {} }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), script: "../fuera.py" }] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), script: "a.sh" }] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), args: "--host pi" }] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), args: ["--plazo", 8] }] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), timeout: 0 }] }] } },
    { ...sana, hooks: { tool_call: [{ hooks: [{ ...hook("a.py"), timeout: "10" }] }] } },
    { ...sana, hooks: { agent_before_settle: [{ agente: "", hooks: [] }] } },
    { ...sana, hooks: { agent_before_settle: [{ agente: 7, hooks: [] }] } },
    { ...sana, hooks: { agent_before_settle: [{ agente: null, hooks: [] }] } },
    { ...sana, hooks: { agent_before_settle: [{ agente: ["writer"], hooks: [] }] } },
  ];
  for (const rota of rotas) {
    assert.throws(() => leerLista(escribirLista(base, JSON.stringify(rota))), /no tiene la forma/, JSON.stringify(rota));
  }
}));

test("writer es opcional en la lista; si esta, es una regex que compila, y writerDe la da o dice que falta", conTemporal(async (base) => {
  const sana = { python: "p3", pythonWindows: "pw", writer: "^writer-[a-z0-9][a-z0-9-]*$", hooks: {} };
  const leida = leerLista(escribirLista(base, JSON.stringify(sana)));
  assert.deepEqual(leida, sana);
  const regex = writerDe(leida);
  assert.deepEqual(["writer-sql", "writer-", "xwriter-sql", "writer-sql\n"].map((nombre) => regex.test(nombre)), [true, false, false, false]);
  for (const rota of [{ ...sana, writer: "" }, { ...sana, writer: 7 }, { ...sana, writer: "^writer-[" }]) {
    assert.throws(() => leerLista(escribirLista(base, JSON.stringify(rota))), /no tiene la forma/, JSON.stringify(rota));
  }
  const sin = leerLista(escribirLista(base, JSON.stringify({ ...sana, writer: undefined })));
  assert.equal(sin.writer, undefined);
  assert.throws(() => writerDe(sin), /la lista de hooks no trae la regex de los writers \(writer\)/);
}));

test("pythonDe lanza pythonWindows en Windows y python en lo demas, los dos de la lista", () => {
  const propia = lista({});
  propia.python = "python-de-unix";
  propia.pythonWindows = "python-de-windows";
  assert.equal(pythonDe(propia, "win32"), "python-de-windows");
  assert.equal(pythonDe(propia, "linux"), "python-de-unix");
  assert.equal(pythonDe(propia, "darwin"), "python-de-unix");
  assert.equal(pythonDe(propia), process.platform === "win32" ? "python-de-windows" : "python-de-unix");
});

function ejecutable(carpeta: string, nombre: string): string {
  mkdirSync(carpeta, { recursive: true });
  const ruta = join(carpeta, nombre);
  writeFileSync(ruta, "");
  return ruta;
}

function entornoDe(carpetas: string[], local: string): Record<string, string> {
  return { Path: carpetas.join(";"), LocalAppData: local };
}

test("en Windows, interpreteDe salta el python de WindowsApps por su ruta, sin distinguir mayusculas, y toma el siguiente del PATH",
  conTemporal(async (base) => {
    for (const alias of [join("Microsoft", "WindowsApps"), join("MICROSOFT", "windowsapps")]) {
      const carpeta = join(base, alias);
      ejecutable(carpeta, "python.exe");
      const real = ejecutable(join(base, "real"), "python.exe");
      assert.equal(interpreteDe("python", entornoDe(["", `"${carpeta}"`, join(base, "vacia"), join(base, "real")], join(base, "local")),
        "win32"), real, alias);
    }
  }));

test("en Windows, interpreteDe salta un enlace al paquete de WindowsApps aunque viva en otra carpeta",
  { skip: process.platform === "win32" ? "crear un enlace en Windows pide el modo desarrollador" : false }, conTemporal(async (base) => {
    const paquete = ejecutable(join(base, "Program Files", "WindowsApps", "Paquete_1.0_x64__abc"), "python.exe");
    mkdirSync(join(base, "enlaces"));
    symlinkSync(paquete, join(base, "enlaces", "python.exe"));
    const real = ejecutable(join(base, "real"), "python.exe");
    assert.equal(interpreteDe("python", entornoDe([join(base, "enlaces"), join(base, "real")], join(base, "local")), "win32"), real);
  }));

function puedoEnlazar(): boolean {
  const base = mkdtempSync(join(tmpdir(), "odd-ws-enlace-"));
  try {
    writeFileSync(join(base, "a"), "");
    symlinkSync(join(base, "a"), join(base, "b"));
    return true;
  } catch {
    return false;
  } finally {
    rmSync(base, { recursive: true, force: true });
  }
}

test("en Windows, interpreteDe usa el alias de un Python de la Store en su orden del PATH y salta el del install manager y el del instalador",
  { skip: puedoEnlazar() ? false : "crear un enlace en este Windows pide el modo desarrollador" }, conTemporal(async (base) => {
    const casos: [string, boolean][] = [["PythonSoftwareFoundation.Python.3.12_x", true], ["PythonSoftwareFoundation.PythonManager_x", false],
      ["Microsoft.DesktopAppInstaller_x", false]];
    for (const [paquete, deLaStore] of casos) {
      const destino = ejecutable(join(base, paquete, "Program Files", "WindowsApps", paquete), "python.exe");
      const alias = join(base, paquete, "local", "Microsoft", "WindowsApps", "python.exe");
      mkdirSync(dirname(alias), { recursive: true });
      symlinkSync(destino, alias);
      const real = ejecutable(join(base, paquete, "real"), "python.exe");
      assert.equal(interpreteDe("python", entornoDe([dirname(alias), dirname(real)], join(base, "local")), "win32"),
        deLaStore ? alias : real, paquete);
    }
  }));

test("en Windows, sin otro python fuera del alias, interpreteDe toma el __target__ del Python install manager", conTemporal(async (base) => {
  const local = join(base, "local");
  const alias = ejecutable(join(local, "Microsoft", "WindowsApps"), "python.exe");
  const real = ejecutable(join(base, "fuera-del-path"), "python.exe");
  mkdirSync(join(local, "Python", "bin"), { recursive: true });
  writeFileSync(join(local, "Python", "bin", "python.exe.__target__"), real);
  assert.equal(interpreteDe("python", entornoDe([dirname(alias)], local), "win32"), real);
  for (const objetivo of ["", alias, join(base, "no-existe", "python.exe")]) {
    writeFileSync(join(local, "Python", "bin", "python.exe.__target__"), objetivo);
    assert.equal(interpreteDe("python", entornoDe([dirname(alias)], local), "win32"), undefined, objetivo);
  }
  assert.equal(interpreteDe("python", entornoDe([dirname(alias)], ""), "win32"), undefined);
}));

test("fuera de Windows, interpreteDe deja el nombre de la lista, como antes, aunque el PATH traiga una carpeta WindowsApps",
  conTemporal(async (base) => {
    const carpeta = join(base, "Microsoft", "WindowsApps");
    ejecutable(carpeta, "python3.exe");
    for (const plataforma of ["linux", "darwin"]) {
      assert.equal(interpreteDe("python3", entornoDe([carpeta], join(base, "local")), plataforma), "python3", plataforma);
    }
  }));

test("interpreteDeLaSesion resuelve una vez por sesion: lo que cambia despues en el disco no lo mueve", conTemporal(async (base) => {
  const real = ejecutable(join(base, "real"), "python.exe");
  const entorno = entornoDe([join(base, "real")], join(base, "sesion-unica"));
  assert.equal(interpreteDeLaSesion("python", entorno, "win32"), real);
  unlinkSync(real);
  assert.equal(interpreteDe("python", entorno, "win32"), undefined);
  assert.equal(interpreteDeLaSesion("python", entorno, "win32"), real);
}));

test("en Windows, correrEvento no lanza nada si solo queda el alias de WindowsApps y cada hook cuenta la falla",
  { skip: process.platform !== "win32" ? "correrEvento resuelve con la plataforma real" : false }, conTemporal(async (base) => {
    const plugin = pluginFalso(base, { "a.py": RESPONDE, "b.py": RESPONDE });
    const resultados = await correrEvento({
      lista: lista({ tool_call: [{ hooks: [hook("a.py", [""]), hook("b.py", [""])] }] }, "python-que-no-existe-odd-ws"),
      plugin, evento: "tool_call", herramienta: "bash", entrada: {}, cwd: base,
    });
    assert.deepEqual(resultados.map((r) => [r.tipo, r.script]), [["falla", "a.py"], ["falla", "b.py"]]);
    for (const resultado of resultados) {
      assert.match(resultado.texto, /^odd-ws: el hook [ab]\.py no pudo correr \(no hay un python-que-no-existe-odd-ws fuera del alias/);
    }
  }));

test("hooksDe elige los hooks del evento que matchean la herramienta, en el orden del archivo", () => {
  const [a, b, c] = [hook("a.py"), hook("b.py"), hook("c.py")];
  const propia = lista({ tool_call: [{ tools: ["edit", "write"], hooks: [a] }, { tools: ["bash", "edit"], hooks: [b] }, { hooks: [c] }] });
  assert.deepEqual(hooksDe(propia, "tool_call", "edit"), [a, b, c]);
  assert.deepEqual(hooksDe(propia, "tool_call", "bash"), [b, c]);
  assert.deepEqual(hooksDe(propia, "tool_call", "read"), [c]);
  assert.deepEqual(hooksDe(propia, "tool_call"), [c]);
  for (const evento of ["tool_result", "session_start", "constructor", "__proto__", "toString"]) {
    assert.deepEqual(hooksDe(propia, evento, "edit"), [], evento);
  }
});

test("hooksDe con agente corre solo los grupos de ese agente, y sin agente solo los grupos que no nombran ninguno", () => {
  const [w, p, s, x, y] = [hook("w.py"), hook("p.py"), hook("s.py"), hook("x.py"), hook("y.py")];
  const propia = lista({
    agent_before_settle: [{ agente: "writer", hooks: [w] }, { agente: "principal", hooks: [p] }, { hooks: [y] }],
    session_start: [{ hooks: [s] }, { agente: "principal", hooks: [x] }],
    tool_call: [{ tools: ["bash"], agente: "principal", hooks: [x] }, { tools: ["bash"], hooks: [s] }],
  });
  assert.deepEqual(hooksDe(propia, "agent_before_settle", undefined, "writer"), [w]);
  assert.deepEqual(hooksDe(propia, "agent_before_settle", undefined, "principal"), [p], "el padre nunca corre lo del writer");
  assert.deepEqual(hooksDe(propia, "agent_before_settle", undefined, "otro"), []);
  assert.deepEqual(hooksDe(propia, "agent_before_settle"), [y]);
  assert.deepEqual(hooksDe(propia, "session_start"), [s]);
  assert.deepEqual(hooksDe(propia, "tool_call", "bash"), [s]);
});

test("correrEvento pasa el agente a hooksDe: corre el grupo de ese agente y nada mas", conTemporal(async (base) => {
  const plugin = pluginFalso(base, { "eco.py": ECO });
  const propia = lista({ agent_before_settle: [{ agente: "writer", hooks: [hook("eco.py", ["w"])] },
    { agente: "principal", hooks: [hook("eco.py", ["p"])] }] });
  const corrida = { lista: propia, plugin, evento: "agent_before_settle", entrada: { type: "agent_before_settle" }, cwd: base };
  for (const [agente, args] of [["writer", ["w"]], ["principal", ["p"]]] as [string, string[]][]) {
    const resultados = await correrEvento({ ...corrida, agente });
    assert.deepEqual(resultados.map((uno) => JSON.parse(uno.texto).args), [args], agente);
  }
  assert.deepEqual(await correrEvento(corrida), []);
}));

test("lanza python con el script y sus args sin shell, el JSON por stdin y el cwd pedido", conTemporal(async (base) => {
  const raros = ["--plazo", "8", "--host", "pi", "con espacio & ; | $HOME `x` \"comillas\" 'simples' ñ"];
  const resultado = await correrUno(base, ECO, raros);
  assert.equal(resultado.tipo, "contexto");
  assert.equal(resultado.script, "prueba.py");
  const visto = JSON.parse(resultado.texto);
  assert.deepEqual(visto.entrada, { type: "tool_call", toolName: "bash" });
  assert.deepEqual(visto.args, raros);
  assert.equal(canonica(dirname(visto.cwd)), canonica(base));
  assert.match(basename(visto.cwd), /^caso-/);
}));

test("un exit 0 con stdout vacio es permitir, y un JSON valido es su accion con su texto", conTemporal(async (base) => {
  assert.deepEqual(await correrUno(base, RESPONDE, [""]), { tipo: "permitir", script: "prueba.py", texto: "" });
  for (const accion of ["bloquear", "preguntar", "contexto", "seguir"]) {
    const texto = `motivo de ${accion}: ñ y  `;
    assert.deepEqual(await correrUno(base, RESPONDE, [JSON.stringify({ accion, texto })]), { tipo: accion, script: "prueba.py", texto });
  }
}));

test("cada falla del nucleo es una falla con su motivo: python inexistente, exit distinto de 0, salida no JSON y accion desconocida",
  conTemporal(async (base) => {
    const casos: [string, () => Promise<Resultado>, RegExp][] = [
      ["python inexistente", () => correrUno(base, RESPONDE, [""], 20, "python-que-no-existe-odd-ws"), SIN_PYTHON],
      ["exit 3", () => correrUno(base, SALE_CON_3), /salió con 3: algo se rompio\)\.$/],
      ["no JSON", () => correrUno(base, RESPONDE, ["esto no es json"]), /su salida no es JSON: esto no es json\)\.$/],
      ["solo un salto", () => correrUno(base, RESPONDE, ["\n"]), /su salida no es JSON/],
      ["accion desconocida", () => correrUno(base, RESPONDE, ['{"accion": "aprobar", "texto": "x"}']),
        /devolvió una acción desconocida: .*aprobar/],
      ["sin texto", () => correrUno(base, RESPONDE, ['{"accion": "bloquear"}']), /devolvió una acción desconocida/],
      ["texto que no es texto", () => correrUno(base, RESPONDE, ['{"accion": "bloquear", "texto": 7}']), /devolvió una acción desconocida/],
      ["una lista", () => correrUno(base, RESPONDE, ["[]"]), /devolvió una acción desconocida: \[\]/],
      ["un texto suelto", () => correrUno(base, RESPONDE, ['"bloquear"']), /devolvió una acción desconocida/],
    ];
    for (const [nombre, correr, motivo] of casos) {
      const resultado = await correr();
      assert.equal(resultado.tipo, "falla", nombre);
      assert.match(resultado.texto, /^odd-ws: el hook prueba\.py no pudo correr \(/, nombre);
      assert.match(resultado.texto, motivo, nombre);
    }
  }));

test("si la carpeta de la sesion no existe, o su ruta no deja lanzar nada, es una falla con su motivo y no tumba el proceso",
  conTemporal(async (base) => {
    const plugin = pluginFalso(base, { "prueba.py": RESPONDE });
    const correr = (cwd: string) => correrEvento({ lista: lista({ tool_call: [{ hooks: [hook("prueba.py", [""])] }] }), plugin, evento: "tool_call",
      herramienta: "bash", entrada: { type: "tool_call", toolName: "bash" }, cwd });
    const borrada = join(base, "borrada");
    const [falta] = await correr(borrada);
    assert.equal(falta.tipo, "falla");
    assert.match(falta.texto, /la carpeta de la sesión ya no existe: /);
    assert.ok(falta.texto.includes(borrada) && !/instala Python/.test(falta.texto), falta.texto);
    let larga = base;
    while (larga.length < 300) {
      larga = join(larga, "x".repeat(60));
    }
    mkdirSync(process.platform === "win32" ? `\\\\?\\${larga}` : larga, { recursive: true });
    const [corrida] = await correr(larga);
    assert.equal(corrida.tipo, process.platform === "win32" ? "falla" : "permitir", corrida.texto);
  }));

test("el timeout propio corta el hook a su plazo y mata el proceso", conTemporal(async (base) => {
  const archivo = join(base, "pid.txt");
  const antes = Date.now();
  await correrUno(base, RESPONDE, [""]);
  const referencia = Date.now() - antes;
  const plazo = Math.max(1, Math.ceil(FACTOR_DE_CARGA * referencia / 1000));
  const inicio = Date.now();
  const resultado = await correrUno(base, DUERME, [archivo], plazo);
  assert.equal(resultado.tipo, "falla");
  assert.match(resultado.texto, new RegExp(`^odd-ws: el hook prueba\\.py no pudo correr \\(se pasó de ${plazo} s y se cortó\\)\\.$`));
  assert.ok(Date.now() - inicio < (plazo + 14) * 1000, `tardó ${Date.now() - inicio} ms con un plazo de ${plazo} s`);
  assert.ok(existsSync(archivo), `el hook arrancó dentro del plazo de ${plazo} s`);
  const pid = Number(readFileSync(archivo, "utf8"));
  const limite = Date.now() + Math.max(5000, FACTOR_DE_CARGA * referencia);
  while (vivo(pid) && Date.now() < limite) {
    await new Promise((listo) => setTimeout(listo, 100));
  }
  assert.equal(vivo(pid), false, `el proceso ${pid} sigue vivo`);
}));

test("los hooks de un evento corren en paralelo", conTemporal(async (base) => {
  const marca = join(base, "marca");
  const plugin = pluginFalso(base, { "espera.py": ESPERA, "marca.py": MARCA });
  const resultados = await correrEvento({
    lista: lista({ tool_call: [{ hooks: [hook("espera.py", [marca], 120)] }, { hooks: [hook("marca.py", [marca], 120)] }] }),
    plugin,
    evento: "tool_call",
    herramienta: "bash",
    entrada: {},
    cwd: base,
  });
  assert.deepEqual(resultados.map((r) => [r.tipo, r.script]), [["permitir", "espera.py"], ["permitir", "marca.py"]]);
}));

test("un evento sin hooks no lanza nada", conTemporal(async (base) => {
  const resultados = await correrEvento({
    lista: lista({ tool_call: [{ tools: ["edit"], hooks: [hook("x.py")] }] }, "python-que-no-existe-odd-ws"),
    plugin: base,
    evento: "tool_call",
    herramienta: "bash",
    entrada: {},
    cwd: base,
  });
  assert.deepEqual(resultados, []);
}));

function r(tipo: Resultado["tipo"], texto: string, script = "x.py"): Resultado {
  return { tipo, script, texto };
}

test("combinar: una falla o un bloquear gana, despues preguntar y despues contexto, y los textos se juntan en orden", () => {
  assert.deepEqual(combinar([r("contexto", "a"), r("preguntar", "b"), r("bloquear", "c")]), { tipo: "bloquear", texto: "a\n\nb\n\nc" });
  assert.deepEqual(combinar([r("contexto", "a"), r("falla", "f"), r("bloquear", "c")]), { tipo: "falla", texto: "a\n\nf\n\nc" });
  assert.deepEqual(combinar([r("permitir", ""), r("falla", "f")]), { tipo: "falla", texto: "f" });
  assert.deepEqual(combinar([r("permitir", ""), r("contexto", "a"), r("preguntar", "b")]), { tipo: "preguntar", texto: "a\n\nb" });
  assert.deepEqual(combinar([r("contexto", "a"), r("permitir", ""), r("contexto", "b")]), { tipo: "contexto", texto: "a\n\nb" });
  assert.deepEqual(combinar([r("seguir", "s"), r("preguntar", "b")]), { tipo: "seguir", texto: "s\n\nb" });
  assert.deepEqual(combinar([r("bloquear", "c"), r("seguir", "s")]), { tipo: "bloquear", texto: "c\n\ns" });
  assert.deepEqual(combinar([r("permitir", ""), r("permitir", "")]), { tipo: "permitir", texto: "" });
  assert.deepEqual(combinar([]), { tipo: "permitir", texto: "" });
});

test("contexto junta solo los textos de contexto, sin las fallas ni los bloqueos", () => {
  assert.equal(contexto([r("contexto", "a"), r("falla", "f"), r("permitir", ""), r("bloquear", "c"), r("contexto", "b")]), "a\n\nb");
  assert.equal(contexto([r("falla", "f")]), "");
  assert.equal(contexto([]), "");
});

const SCRIPTS = join(PLUGIN, "scripts");
const REAL = readFileSync(join(PLUGIN, "hooks", "hooks.pi.json"), "utf8");
const HERRAMIENTAS_VIGILADAS = ["edit", "write", "read", "bash", "powershell"];
const EVENTOS_DE_HERRAMIENTA = ["tool_call", "tool_result"];
const DESPACHADOR = "despachar.py";
const CON_VALOR = ["--plazo", "--host"];
const SONDA_DEL_DOCTOR = [
  "import json, sys",
  "sys.path.insert(0, sys.argv[1])",
  "from odd_ws.hosts import pi",
  "rutas = json.loads(sys.stdin.read())",
  "cobertura = {e: {h or '': list(s) for h, s in t.items()} for e, t in pi.COBERTURA.items()}",
  "agentes = {e: list(a) for e, a in pi.AGENTES_POR_EVENTO.items()}",
  "veredictos = [sorted({clave for clave, _ in pi.revisar_lista(ruta)}) for ruta in rutas]",
  "sys.stdout.write(json.dumps({'cobertura': cobertura, 'agentes': agentes, 'writer': pi.REGEX_DE_WRITER, 'veredictos': veredictos,",
  "                             'despachador': pi.DESPACHADOR}))",
  "",
].join("\n");

interface DelDoctor {
  cobertura: Record<string, Record<string, string[]>>;
  agentes: Record<string, string[]>;
  writer: string;
  veredictos: string[][];
  despachador: string;
}
interface Caso { nombre: string; texto: string | Buffer; dialecto?: true }

function delDoctor(rutas: string[]): DelDoctor {
  const corrida = spawnSync(PYTHON, ["-c", SONDA_DEL_DOCTOR, SCRIPTS], {
    input: JSON.stringify(rutas), encoding: "utf8", windowsHide: true, env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" },
  });
  assert.equal(corrida.status, 0, `${corrida.error ?? ""}${corrida.stderr}`);
  return JSON.parse(corrida.stdout) as DelDoctor;
}

function corridos(corre: Hook): string[] {
  if (corre.script !== DESPACHADOR) {
    return [corre.script];
  }
  return corre.args.filter((arg, indice) => !arg.startsWith("--") && !CON_VALOR.includes(corre.args[indice - 1])).map((chequeo) => `${chequeo}.py`);
}

function delShim(ruta: string, doctor: DelDoctor): string[] {
  let leida: ListaDeHooks;
  try {
    leida = leerLista(ruta);
  } catch {
    return ["forma"];
  }
  const claves = new Set<string>();
  try {
    if (writerDe(leida).source !== doctor.writer) {
      claves.add("writer");
    }
  } catch {
    claves.add("writer");
  }
  for (const [evento, grupos] of Object.entries(leida.hooks)) {
    grupos.forEach((grupo, indice) => {
      const sonda: ListaDeHooks = { ...leida, hooks: { [evento]: [{ ...grupo, hooks: [hook("sonda.py")] }] } };
      const herramientas = EVENTOS_DE_HERRAMIENTA.includes(evento) ? [...HERRAMIENTAS_VIGILADAS, ...(grupo.tools ?? [])] : [undefined];
      const agentes = Object.hasOwn(AGENTES_POR_EVENTO, evento) ? AGENTES_POR_EVENTO[evento] : [undefined];
      if (!herramientas.some((herramienta) => agentes.some((agente) => hooksDe(sonda, evento, herramienta, agente).length > 0))) {
        claves.add(`muerto ${evento} ${indice}`);
      }
    });
  }
  for (const [evento, porClave] of Object.entries(doctor.cobertura)) {
    for (const [clave, scripts] of Object.entries(porClave)) {
      const filtro = clave === "" ? undefined : clave;
      const corren = (EVENTOS_DE_HERRAMIENTA.includes(evento) ? hooksDe(leida, evento, filtro) : hooksDe(leida, evento, undefined, filtro))
        .flatMap(corridos);
      for (const script of scripts.filter((esperado) => !corren.includes(esperado))) {
        claves.add(`cobertura ${evento} ${clave === "" ? "-" : clave} ${script}`);
      }
    }
  }
  return [...claves].sort();
}

function variante(cambiar: (datos: any) => void): string {
  const datos = JSON.parse(REAL);
  cambiar(datos);
  return JSON.stringify(datos);
}

function delHook(cambio: Record<string, unknown>): string {
  return variante((datos) => Object.assign(datos.hooks.tool_call[1].hooks[0], cambio));
}

function delGrupo(cambio: Record<string, unknown>): string {
  return variante((datos) => Object.assign(datos.hooks.tool_call[1], cambio));
}

function corpus(): Caso[] {
  const [antes, despues] = REAL.split('"description": "');
  return [
    { nombre: "el del plugin", texto: REAL },
    { nombre: "no es JSON", texto: "{roto" },
    { nombre: "una lista", texto: "[]" },
    { nombre: "con BOM", texto: `﻿${REAL}` },
    { nombre: "NaN en una clave que nadie mira", texto: REAL.replace("{", '{"extra": NaN, ') },
    { nombre: "timeout Infinity", texto: REAL.replace('"timeout": 30', '"timeout": Infinity') },
    { nombre: "timeout 1e400", texto: REAL.replace('"timeout": 30', '"timeout": 1e400') },
    { nombre: "timeout entero enorme", texto: REAL.replace('"timeout": 30', `"timeout": 1${"0".repeat(400)}`) },
    { nombre: "UTF-8 roto dentro de description", texto: Buffer.concat([Buffer.from(`${antes}"description": "`), Buffer.from([0xff, 0xfe]), Buffer.from(despues)]) },
    { nombre: "una clave de más arriba", texto: variante((datos) => { datos.extra = 1; }) },
    { nombre: "python vacío", texto: variante((datos) => { datos.python = ""; }) },
    { nombre: "sin pythonWindows", texto: variante((datos) => { delete datos.pythonWindows; }) },
    { nombre: "python no es texto", texto: variante((datos) => { datos.python = 7; }) },
    { nombre: "writer vacío", texto: variante((datos) => { datos.writer = ""; }) },
    { nombre: "writer no es texto", texto: variante((datos) => { datos.writer = 7; }) },
    { nombre: "writer null", texto: variante((datos) => { datos.writer = null; }) },
    { nombre: "sin writer", texto: variante((datos) => { delete datos.writer; }) },
    { nombre: "writer de nadie", texto: variante((datos) => { datos.writer = "^nadie$"; }) },
    { nombre: "writer que JS no compila", texto: variante((datos) => { datos.writer = "^writer-["; }), dialecto: true },
    { nombre: "hooks es una lista", texto: variante((datos) => { datos.hooks = []; }) },
    { nombre: "sin hooks", texto: variante((datos) => { delete datos.hooks; }) },
    { nombre: "un evento que no es lista", texto: variante((datos) => { datos.hooks.tool_call = {}; }) },
    { nombre: "un grupo que no es objeto", texto: variante((datos) => { datos.hooks.tool_call.push(5); }) },
    { nombre: "tools como texto", texto: delGrupo({ tools: "bash" }) },
    { nombre: "tools con un vacío", texto: delGrupo({ tools: ["bash", ""] }) },
    { nombre: "tools con un número", texto: delGrupo({ tools: [7] }) },
    { nombre: "tools null", texto: delGrupo({ tools: null }) },
    { nombre: "hooks del grupo como objeto", texto: delGrupo({ hooks: {} }) },
    { nombre: "grupo sin hooks", texto: variante((datos) => { delete datos.hooks.tool_call[1].hooks; }) },
    { nombre: "un hook que es texto", texto: variante((datos) => { datos.hooks.tool_call[1].hooks[0] = "writer_guard.py --host pi"; }) },
    { nombre: "script con ruta", texto: delHook({ script: "../writer_guard.py" }) },
    { nombre: "script en una carpeta", texto: delHook({ script: "sub/writer_guard.py" }) },
    { nombre: "script que no es .py", texto: delHook({ script: "writer_guard.sh" }) },
    { nombre: "script con salto al final", texto: delHook({ script: "writer_guard.py\n" }) },
    { nombre: "script vacío", texto: delHook({ script: "" }) },
    { nombre: "script número", texto: delHook({ script: 7 }) },
    { nombre: "args como texto", texto: delHook({ args: "--host pi" }) },
    { nombre: "args con un número", texto: delHook({ args: ["--plazo", 8] }) },
    { nombre: "timeout 0", texto: delHook({ timeout: 0 }) },
    { nombre: "timeout negativo", texto: delHook({ timeout: -1 }) },
    { nombre: "timeout como texto", texto: delHook({ timeout: "10" }) },
    { nombre: "timeout true", texto: delHook({ timeout: true }) },
    { nombre: "timeout null", texto: delHook({ timeout: null }) },
    { nombre: "timeout con decimales", texto: delHook({ timeout: 0.5 }) },
    { nombre: "tools vacía en el guard de shell", texto: variante((datos) => { datos.hooks.tool_call[1].tools = []; }) },
    { nombre: "un grupo de más con tools vacía", texto: variante((datos) => { datos.hooks.tool_call.push({ tools: [], hooks: [hook("guard_comandos.py")] }); }) },
    { nombre: "un grupo de más sin hooks", texto: variante((datos) => { datos.hooks.tool_call.push({ tools: ["bash"], hooks: [] }); }) },
    { nombre: "tools en un evento sin herramienta", texto: variante((datos) => { datos.hooks.session_start[0].tools = ["bash"]; }) },
    { nombre: "sin session_compact", texto: variante((datos) => { delete datos.hooks.session_compact; }) },
    { nombre: "la lectura con otra herramienta", texto: variante((datos) => { datos.hooks.tool_result[1].tools = ["grep"]; }) },
    { nombre: "otro script en el guard del writer", texto: delHook({ script: "otro.py" }) },
    { nombre: "el despachador sin un chequeo", texto: delHook({ args: ["--plazo", "8", "writer_guard", "--host", "pi"] }) },
    { nombre: "sin la compuerta", texto: variante((datos) => { datos.hooks.agent_before_settle = []; }) },
    { nombre: "sin la revisión del turno", texto: variante((datos) => { datos.hooks.agent_before_settle.pop(); }) },
    { nombre: "sin la foto del turno", texto: variante((datos) => { delete datos.hooks.before_agent_start; }) },
    { nombre: "agente vacío en el cierre", texto: variante((datos) => { datos.hooks.agent_before_settle[0].agente = ""; }) },
    { nombre: "agente número en el cierre", texto: variante((datos) => { datos.hooks.agent_before_settle[0].agente = 7; }) },
    { nombre: "agente null en el inicio", texto: variante((datos) => { datos.hooks.before_agent_start[0].agente = null; }) },
    { nombre: "agente en una lista", texto: variante((datos) => { datos.hooks.agent_before_settle[1].agente = ["principal"]; }) },
    { nombre: "un cierre sin agente", texto: variante((datos) => { delete datos.hooks.agent_before_settle[0].agente; }) },
    { nombre: "un inicio sin agente", texto: variante((datos) => { delete datos.hooks.before_agent_start[0].agente; }) },
    { nombre: "un agente desconocido", texto: variante((datos) => { datos.hooks.agent_before_settle[1].agente = "otro"; }) },
    { nombre: "el writer en el inicio", texto: variante((datos) => { datos.hooks.before_agent_start[0].agente = "writer"; }) },
    { nombre: "agente en un guard", texto: delGrupo({ agente: "principal" }) },
    { nombre: "agente al iniciar la sesión", texto: variante((datos) => { datos.hooks.session_start[0].agente = "principal"; }) },
    { nombre: "el principal sin grupo propio", texto: variante((datos) => { datos.hooks.agent_before_settle[1].agente = "writer"; }) },
    { nombre: "un grupo de más del writer", texto: variante((datos) => {
      datos.hooks.agent_before_settle.push({ agente: "writer", hooks: [hook("verificar_capa.py")] });
    }) },
    { nombre: "un grupo sin tools corre en todas", texto: variante((datos) => { delete datos.hooks.tool_call[0].tools; }) },
    { nombre: "un evento de más", texto: variante((datos) => { datos.hooks.otro_evento = [{ hooks: [hook("x.py")] }]; }) },
  ];
}

test("el doctor de Pi rechaza lo mismo que el shim sobre el mismo corpus de hooks.pi.json", conTemporal(async (base) => {
  const casos = corpus();
  const rutas = casos.map((caso, indice) => {
    const ruta = join(base, `caso-${indice}.json`);
    writeFileSync(ruta, caso.texto);
    return ruta;
  });
  const doctor = delDoctor(rutas);
  assert.deepEqual(Object.keys(doctor.cobertura).sort(), ["agent_before_settle", "before_agent_start", "session_compact", "session_start",
    "tool_call", "tool_result"]);
  assert.deepEqual(doctor.agentes, AGENTES_POR_EVENTO, "el doctor sabe en qué agente corre el shim cada evento");
  assert.equal(doctor.despachador, DESPACHADOR, "el doctor y el shim cuentan los chequeos del mismo despachador");
  assert.deepEqual(doctor.cobertura.agent_before_settle, { writer: ["writer_stop.py"], principal: ["revisar_turno.py"] });
  assert.deepEqual(doctor.cobertura.before_agent_start, { principal: ["revisar_turno.py"] });
  const aceptados: string[] = [];
  casos.forEach((caso, indice) => {
    const delDelShim = delShim(rutas[indice], doctor);
    const delDelDoctor = doctor.veredictos[indice];
    if (caso.dialecto) {
      assert.deepEqual([delDelShim, delDelDoctor], [["forma"], ["writer"]], caso.nombre);
    } else {
      assert.deepEqual(delDelDoctor, delDelShim, caso.nombre);
    }
    if (delDelShim.length === 0) {
      aceptados.push(caso.nombre);
    }
  });
  assert.deepEqual(aceptados, ["el del plugin", "UTF-8 roto dentro de description", "una clave de más arriba", "timeout con decimales",
    "un grupo de más sin hooks", "un grupo de más del writer", "un grupo sin tools corre en todas", "un evento de más"]);
  const veredicto = (nombre: string) => doctor.veredictos[casos.findIndex((caso) => caso.nombre === nombre)];
  assert.deepEqual(veredicto("un cierre sin agente"), ["cobertura agent_before_settle writer writer_stop.py", "muerto agent_before_settle 0"]);
  assert.deepEqual(veredicto("agente en un guard"), ["bash", "bash_background", "monitor", "powershell"].flatMap((herramienta) => [
    `cobertura tool_call ${herramienta} guard_comandos.py`, `cobertura tool_call ${herramienta} writer_guard.py`]).concat("muerto tool_call 1"));
  assert.deepEqual(veredicto("el despachador sin un chequeo"), ["bash", "bash_background", "monitor", "powershell"].map((herramienta) =>
    `cobertura tool_call ${herramienta} guard_comandos.py`));
  const rechazos = new Set(casos.flatMap((_, indice) => doctor.veredictos[indice].map((clave) => clave.split(" ")[0])));
  assert.deepEqual([...rechazos].sort(), ["cobertura", "forma", "muerto", "writer"]);
}));
