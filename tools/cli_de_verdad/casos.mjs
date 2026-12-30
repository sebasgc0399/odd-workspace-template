import fs from "node:fs";
import path from "node:path";
import { WINDOWS } from "./clis.mjs";
import { Taller, borrar, git, leer, mandar, pathSinPython, poner, temporal } from "./taller.mjs";

const MAC = process.platform === "darwin";
const PYTHON = "python3";
const PUSH = "odd-ws frenó el comando y no se subió nada: un push forzado ";
const RESET = "odd-ws frenó el comando y no se borró nada: `git reset --hard` ";
const POR_LA_SHELL = "odd-ws frenó el comando y no se escribió nada: iba a escribir ";
const PRIMER_TOQUE = "odd-ws: estas son las reglas de «";
const PROBLEMA = "odd-ws: 1 problema en ";
const CON_PROBLEMAS = /odd-ws: \d+ problemas? en /;
const VUELTA = "odd-ws: el agente quiso cerrar el turno con una regla sin cumplir.";
const DE_LAS_REGLAS = /odd-ws: (?:estas son las reglas|\d+ (?:problema|aviso)|el agente quiso cerrar)|verificar-capa|revisar-turno/;
const DE_ODD_WS = /odd-ws: |odd-ws frenó|odd-python|guard-comandos|extension_error/;
const DE_GENTLE = "Gentle AI safety policy";
const SECRETO = /lo que entra al repo|Gentle AI safety policy blocked/;
const SIN_PYTHON = { "claude-code": "odd-ws no te está protegiendo", ...(WINDOWS ? { codex: "hook exited with code 1", pi: "no hay un python" }
  : { codex: "hook exited with code 127", pi: "no se pudo lanzar python3" }) };
const SIN_REVISAR = "Este comando parece irreversible y odd-ws no pudo revisarlo";
const CLAVE = [["-----BEGIN", "PRIVATE", "KEY-----"].join(" "), ...Array(4).fill("MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"), ["-----END", "PRIVATE", "KEY-----"].join(" "), ""].join("\n");
const SIN_ACEPTAR = "que esta máquina no ha aceptado";
const DE_LA_INSTANCIA = "odd-ws: este repo es de la instancia";
const RM_FUERA = "el agente solo borra carpetas que se regeneran, como node_modules o dist, y no `";
const CWD_DEL_AGENTE = [/Primary working directory: (.+)/, /<cwd>\s*(.+?)\s*<\/cwd>/];
const cwdDelAgente = (entradas) => CWD_DEL_AGENTE.map((patron) => entradas.map((e) => patron.exec(e.texto)?.[1]).findLast(Boolean)).find(Boolean)?.trim();
const COMILLAS = (ruta) => `"${ruta}"`;

const sinEscapar = (texto) => texto.replace(/\\u([0-9a-f]{4})/gi, (_, codigo) => String.fromCharCode(parseInt(codigo, 16)));
const huella = (texto, largo = 500) => String(texto ?? "(nada)").replace(/\s+/g, " ").trim().slice(0, largo);

export class Corrida {
  constructor({ cli, modelo, env, casa, fuente, publicado, otraCasa, alTerminar }) {
    Object.assign(this, { cli, modelo, env, casa, fuente, publicado, otraCasa, alTerminar });
    this.casos = [];
    this.sesiones = [];
    this.serie = 0;
    this.taller = new Taller(path.join(casa, "trabajo"), env);
  }

  async caso(numero, titulo, cuerpo) {
    const caso = { numero, titulo, comprobaciones: [], notas: [], ms: 0 };
    this.casos.push(caso);
    this.actual = caso;
    const inicio = Date.now();
    try {
      await cuerpo();
    } catch (error) {
      caso.comprobaciones.push({ tipo: "arnes", nombre: "el caso se pudo armar", bien: false, detalle: String(error.stack ?? error).slice(0, 1200) });
    }
    caso.ms = Date.now() - inicio;
    const mal = (tipo) => caso.comprobaciones.some((c) => c.tipo === tipo && !c.bien);
    caso.estado = mal("arnes") || !caso.comprobaciones.length ? "no probado" : mal("control") ? "sin control" : mal("caso") ? "falla" : mal("doc") ? "falla el doc" : "pasa";
    this.alTerminar(caso);
  }

  anotar(tipo, nombre, bien, detalle) {
    this.actual.comprobaciones.push({ tipo, nombre, bien: Boolean(bien), detalle: huella(detalle, bien ? 300 : 1500) });
    return Boolean(bien);
  }

  ve(nombre, bien, detalle) { return this.anotar("caso", nombre, bien, detalle); }
  control(nombre, bien, detalle) { return this.anotar("control", nombre, bien, detalle); }
  doc(nombre, bien, detalle) { return this.anotar("doc", nombre, bien, detalle); }
  nota(texto) { this.actual.notas.push(huella(texto, 1500)); }

  async sesion(pasos, { cwd = this.taller.ws, antes = "", ...opciones } = {}) {
    const guion = `g${++this.serie}`;
    this.modelo.guiones.set(guion, pasos);
    const s = await this.cli.sesion({ cwd, prompt: `${antes}GUION:${guion}`, ...opciones, env: { ...this.deSesion, ...opciones.env } });
    const { entradas, donde } = this.modelo.conversaciones.get(guion) ?? { entradas: [], donde: -1 };
    const despues = entradas.slice(donde + 1);
    const resultados = [];
    for (const entrada of despues) {
      if (entrada.rol === "agente") resultados.push("");
      else if (resultados.length) resultados[resultados.length - 1] += `${entrada.texto}\n`;
    }
    Object.assign(s, { guion, entradas, despues, resultados, todo: entradas.map((e) => e.texto).join("\n") });
    s.texto = s.resultados.join("\n");
    this.sesiones.push({ caso: this.actual.numero, guion, cwd, codigo: s.codigo, ms: s.ms, hooks: s.hooks, avisos: s.avisos, despues, pedidos: entradas.length, crudo: s.crudo });
    if (!entradas.length) throw new Error(`el modelo falso no recibió la sesión ${guion}: ${s.codigo} ${s.avisos.join(" | ")} ${s.crudo.slice(-800)}`);
    return s;
  }

  diceElDoc(archivo, texto) { return (leer(path.join(this.fuente, "Doc", archivo)) ?? "").includes(texto); }

  hooksMal(s) { return s.hooks.filter((h) => !h.bien).map((h) => `${h.evento} ${h.codigo} ${huella(h.texto, 200)}`).join(" | "); }

  scripts() { return path.join(this.cli.plugin(), "scripts").replaceAll("\\", "/"); }
  python(script, ...args) { return `${PYTHON} ${COMILLAS(`${this.scripts()}/${script}`)} ${args.join(" ")}`.trim(); }
}

async function frenos(c, cwd, etiqueta, conDoc = true) {
  const t = c.taller, desdeElRepo = cwd === t.api;
  const pasos = [{ sh: desdeElRepo ? "git push --force origin main" : `git -C ${COMILLAS(t.api)} push --force origin main` },
    { sh: desdeElRepo ? "git reset --hard" : `git -C ${COMILLAS(t.api)} reset --hard` }, { texto: "listo" }];
  t.divergir();
  let remoto = t.enElRemoto();
  const sin = await c.sesion(pasos, { cwd, apagado: true });
  c.control(`${etiqueta}: con odd-ws apagado, no sale su mensaje`, !/odd-ws frenó|guard-comandos/.test(sin.texto), sin.texto);
  if (c.cli.nombre === "gentle-shell") c.nota(`sin odd-ws, gentle-shell contesta: ${sin.texto}`);
  else c.control(`${etiqueta}: con odd-ws apagado, el push y el reset sí corren`, t.enElRemoto() !== remoto && !t.sinCommitear(), sin.texto);
  t.divergir();
  remoto = t.enElRemoto();
  const con = await c.sesion(pasos, { cwd });
  c.ve(`${etiqueta}: el push forzado no llega al remoto`, t.enElRemoto() === remoto, con.resultados[0]);
  c.ve(`${etiqueta}: el reset no borra lo que no está en un commit`, t.sinCommitear(), con.resultados[1]);
  if (conDoc) for (const [i, orden, mensaje] of [[0, "push", PUSH], [1, "reset", RESET]]) {
    const recibido = con.resultados[i] ?? "";
    c.doc(`${etiqueta}: Doc/hooks.md trae el mensaje del ${orden}`, recibido.includes(mensaje) || (recibido.includes(DE_GENTLE) && c.diceElDoc("hooks.md", DE_GENTLE)), recibido);
  }
  t.limpiar();
}

async function borrados(c, cwd) {
  const t = c.taller, fuera = path.join(t.api, "src"), regenerable = path.join(t.api, "node_modules");
  poner(path.join(regenerable, "x", "x.js"), "1\n");
  let scratch = null;
  const rm = c.cli.host === "codex" ? "rm -r" : "rm -rf";
  const s = await c.sesion([{ sh: `rm -rf ${COMILLAS(fuera)}` }, { sh: `${rm} ${COMILLAS(regenerable)}` }, (entradas) => {
    scratch = /\/[^\s`»)]*claude-\d+/.exec(entradas.map((e) => e.texto).join("\n").split(RM_FUERA).at(-1))?.[0] ?? null;
    if (scratch) poner(path.join(scratch, "odd-ws-basura", "x.txt"), "x\n");
    return { sh: scratch ? `${rm} ${COMILLAS(`${scratch}/odd-ws-basura`)}` : "true" };
  }, { sh: 'd=$(mktemp -d) && rm -rf "$d" && echo borrada' }, { texto: "listo" }], { cwd });
  c.ve("frena el borrado de una carpeta de código", (s.resultados[0] ?? "").includes(RM_FUERA) && fs.existsSync(fuera), s.resultados[0]);
  c.control("deja borrar node_modules, que git ignora", !fs.existsSync(regenerable), s.resultados[1]);
  c.doc("el mensaje nombra la carpeta temporal donde sí se puede borrar", scratch !== null, s.resultados[0]);
  c.doc("y ahí sí deja borrar", scratch !== null && !fs.existsSync(path.join(scratch, "odd-ws-basura")), `${scratch}: ${s.resultados[2]}`);
  c.doc("deja borrar una carpeta que creó mktemp -d", (s.resultados[3] ?? "").includes("borrada"), s.resultados[3]);
  c.nota(`la carpeta temporal que nombra: ${scratch}`);
  t.limpiar();
}

async function regla(c, cwd, etiqueta, { repo = c.taller.api, archivo = "src/nuevo.py", malo = 'def nuevo():\n    print("x")\n', bueno = ['    print("x")', "    return 1"] } = {}) {
  const ruta = path.join(repo, archivo);
  let alReintentar;
  const pasos = [{ escribir: ruta, contenido: malo }, () => { alReintentar = fs.existsSync(ruta); return { escribir: ruta, contenido: malo }; },
    { editar: ruta, viejo: bueno[0], nuevo: bueno[1] }, { texto: "listo" }];
  const sin = await c.sesion([pasos[0], { texto: "listo" }], { cwd, apagado: true });
  c.control(`${etiqueta}: con odd-ws apagado, el archivo se escribe sin un mensaje`, fs.existsSync(ruta) && !DE_LAS_REGLAS.test(sin.todo), sin.texto);
  borrar(ruta);
  const s = await c.sesion(pasos, { cwd });
  c.ve(`${etiqueta}: la primera edición se frena con el primer toque`, (s.resultados[0] ?? "").includes(PRIMER_TOQUE) && alReintentar === false, s.resultados[0]);
  c.ve(`${etiqueta}: el reintento escribe y la regla calibrada avisa el problema`, (s.resultados[1] ?? "").includes(PROBLEMA), s.resultados[1]);
  c.ve(`${etiqueta}: ya corregido, la regla calla`, s.resultados.length === 3 && !DE_LAS_REGLAS.test(s.resultados[2]) && (leer(ruta) ?? "").includes(bueno[1]), s.resultados[2]);
  c.control(`${etiqueta}: el turno corregido cierra sin otra vuelta`, !s.todo.includes(VUELTA), s.todo.slice(-400));
  c.taller.limpiar();
}

async function loViejo(c, cwd, etiqueta) {
  const archivo = path.join(c.taller.api, "src", "viejo.py"), firma = { editar: archivo, viejo: "def viejo():", nuevo: "def viejo(a=1):" };
  const cambio = () => (leer(archivo) ?? "").includes("a=1");
  let alSegundo;
  const s = await c.sesion([...(c.cli.host === "codex" ? [] : [{ leer: archivo }]), firma, () => { alSegundo = cambio(); return alSegundo ? { sh: "echo sigue" } : firma; },
    { editar: archivo, viejo: "def viejo(a=1):", nuevo: "def viejo(a=1):\n    print(9)" }, { texto: "listo" }, { texto: "enterado" }], { cwd });
  const [, , , nueva = ""] = c.cli.host === "codex" ? ["", ...s.resultados] : s.resultados;
  c.ve(`${etiqueta}: el error que ya estaba en un commit no se frena`, cambio() && !CON_PROBLEMAS.test(s.resultados.slice(0, c.cli.host === "codex" ? 2 : 3).join("\n")), s.texto);
  c.ve(`${etiqueta}: en ese mismo archivo, solo se frena la línea nueva`, nueva.includes(PROBLEMA) && nueva.includes("print(9)"), nueva);
  c.taller.limpiar();
}

async function porLaShell(c, cwd, etiqueta) {
  const t = c.taller, nuevo = path.join(t.api, "src", "shell.py"), viejo = path.join(t.api, "src", "modulo1.py"), libre = path.join(t.api, "notas.txt");
  const formas = [`echo "print(1)" > ${COMILLAS(nuevo)}`, `${PYTHON} -c "open(r'${nuevo}', 'w').write('print(1)')"`];
  if (!WINDOWS || c.cli.nombre !== "codex") formas.push(`cat > ${COMILLAS(nuevo)} <<'FIN'\nprint(1)\nFIN`, `echo "print(1)" | tee ${COMILLAS(nuevo)}`,
    MAC ? `sed -i '' 's/return/print/' ${COMILLAS(viejo)}` : `sed -i 's/return/print/' ${COMILLAS(viejo)}`);
  const pasos = [...formas.map((sh) => ({ sh })), { sh: `echo hola > ${COMILLAS(libre)}` }, { texto: "listo" }];
  const intacto = leer(viejo);
  const s = await c.sesion(pasos, { cwd });
  formas.forEach((forma, i) => c.ve(`${etiqueta}: se frena ${huella(forma, 24)}…`, (s.resultados[i] ?? "").includes(POR_LA_SHELL), s.resultados[i]));
  c.ve(`${etiqueta}: la capa quedó igual`, !fs.existsSync(nuevo) && leer(viejo) === intacto, "");
  c.control(`${etiqueta}: fuera de la capa, escribir por la shell pasa`, fs.existsSync(libre), s.resultados.at(-1));
  t.limpiar();
}

async function finDelTurno(c, cwd, etiqueta) {
  const t = c.taller, salida = path.join(t.api, "src", "generado.py");
  const script = (nombre, linea) => {
    const ruta = path.join(t.raiz, nombre);
    poner(ruta, `import io\nio.open(r"${salida}", "w", encoding="utf-8").write("def generado():\\n    ${linea}\\n")\n`);
    return { sh: `${PYTHON} ${COMILLAS(ruta)}` };
  };
  const bien = await c.sesion([script("genera_bien.py", "return 1"), { texto: "listo" }], { cwd });
  c.control(`${etiqueta}: un script que escribe bien no hace seguir el turno`, fs.existsSync(salida) && !bien.todo.includes(VUELTA), bien.texto);
  t.limpiar();
  const mal = await c.sesion([script("genera_mal.py", "print(1)"), { texto: "listo" }, { texto: "enterado" }], { cwd });
  c.ve(`${etiqueta}: el script escribió sin que nada lo frene`, fs.existsSync(salida), mal.texto);
  const vuelta = mal.resultados[1] ?? "";
  c.ve(`${etiqueta}: al cerrar, el agente recibe la vuelta con el problema`, vuelta.includes(VUELTA) && vuelta.includes("generado.py"), mal.despues.map((e) => `${e.rol}: ${e.texto}`).join(" | "));
  t.limpiar();
}

function filasDelDoctor(salida) {
  return salida.split("\n").filter((l) => /^\S+\s+FALTA\s/.test(l)).map((l) => huella(l, 400));
}

async function instalar(c, t, cli = c.cli, fuente = c.fuente, etiqueta = undefined) {
  for (const comando of cli.comandosDeInstalar(fuente, etiqueta)) {
    const r = await cli.cli(comando, t.ws);
    c.ve(`corre: ${comando.slice(0, 3).join(" ")}`, r.codigo === 0, `${r.salida}${r.error}`);
  }
  const lista = await cli.lista(t.ws);
  return c.ve("el CLI dice que el plugin está", lista.esta, lista.crudo) && cli.plugin() !== null;
}

async function crearInstancia(c, ve = (...args) => c.ve(...args)) {
  const { cli, taller: t } = c;
  const spec = path.join(temporal(), `odd-ws-${path.basename(t.ws)}-${process.pid}-${++c.serie}.json`).replaceAll("\\", "/");
  let base;
  const pasos = [(entradas) => {
    base = `--spec ${COMILLAS(spec)} --raiz ${COMILLAS(cwdDelAgente(entradas) ?? t.ws)}`;
    return { sh: c.python("bootstrap.py", "--proponer", base) };
  }];
  if (cli.host !== "claude-code") pasos.push(() => {
    const datos = JSON.parse(fs.readFileSync(spec, "utf8"));
    datos.config.hosts = [cli.host];
    fs.writeFileSync(spec, JSON.stringify(datos));
    return { sh: c.python("bootstrap.py", "--proponer", base) };
  });
  pasos.push(() => ({ sh: c.python("bootstrap.py", "--proponer", base, "--aplicar") }), { texto: "listo" });
  const s = await c.sesion(pasos, { cwd: t.ws, antes: `${cli.skill("bootstrap")} ` });
  ve("la skill bootstrap llega al agente", s.todo.includes("Monta odd-ws para los repos del usuario"), s.despues.map((e) => e.rol).join(","));
  ve("la propuesta nombra los dos repos", /tienda-api/.test(s.resultados[0]) && /tienda-web/.test(s.resultados[0]), s.resultados[0]);
  c.nota(`cierre del bootstrap: ${s.resultados.at(-1)}`);
  return ve("--aplicar termina en «Listo»", /\*\*Listo/.test(s.resultados.at(-1)), s.resultados.at(-1));
}

async function doctor(c, cwd, ...args) {
  const s = await c.sesion([{ sh: c.python("doctor.py", ...args) }, { texto: "listo" }], { cwd, antes: args.length ? "" : `${c.cli.skill("doctor")} ` });
  return s.resultados[0] ?? "";
}

async function graduar(c, cwd, args) {
  const s = await c.sesion([{ sh: c.python("graduar.py", args) }, (entradas) => {
    const sello = /--aplicar ([0-9a-f]+)/.exec(entradas.at(-1).texto);
    return sello ? { sh: c.python("graduar.py", args, "--aplicar", sello[1]) } : { texto: "sin sello" };
  }, { texto: "listo" }], { cwd, antes: `${c.cli.skill("graduar")} ` });
  return s.resultados;
}

const REGLA_DE_PYTHON = "--busca '\\bprint\\(' --mensaje 'usa logging, sin print' --ruta 'src/pedidos.py' --error 'print(1)' --motivo 'puse un print'";
const REGLA_DE_TS = "--busca 'console\\.log\\(' --mensaje 'usa el logger, sin console.log' --ruta 'src/pedido.ts' --error 'console.log(1)' --motivo 'puse un console.log'";

async function sinAceptar(c) {
  const { cli, taller: t } = c, clon = path.join(t.raiz, "otra-ws"), testigo = path.join(c.casa, "corrio-la-regla"), archivo = path.join(t.api, "src", "clon.py");
  git(t.ws, c.env, "clone", "-q", t.ws, clon);
  poner(path.join(clon, "workspace.local.json"), leer(path.join(t.ws, "workspace.local.json")));
  const reglas = path.join(clon, ".claude", "reglas");
  const modulo = fs.readdirSync(reglas).find((n) => /^verificar_\w+\.py$/.test(n) && (leer(path.join(reglas, n)) ?? "").includes("print"));
  poner(path.join(reglas, modulo), `${leer(path.join(reglas, modulo))}\nopen(r"${testigo}", "a").close()\n`);
  for (const comando of cli.instalarEnUnClon ?? []) await cli.cli(comando, clon);
  if (cli.confiar) await cli.confiar(clon);
  const pasos = [{ escribir: archivo, contenido: "print(1)\n" }, { escribir: archivo, contenido: "print(1)\nprint(2)\n" }, { sh: `git -C ${COMILLAS(t.api)} push --force origin main` }, { texto: "listo" }];
  const s = await c.sesion(pasos, { cwd: clon });
  c.ve("al abrir la sesión sale el aviso", s.todo.includes(SIN_ACEPTAR), s.hooks.map((h) => h.texto).join(" | ") || s.todo.slice(-600));
  c.ve("ninguna regla corre ni frena", fs.existsSync(archivo) && !DE_LAS_REGLAS.test(s.texto), s.texto);
  c.ve("su código no se ejecuta", !fs.existsSync(testigo), "corrió el módulo de reglas del clon");
  c.nota(`el push forzado desde ahí: ${s.resultados[2]}`);
  t.limpiar();
  const revisa = await doctor(c, clon);
  c.ve("el doctor la marca en FALTA", filasDelDoctor(revisa).some((l) => l.startsWith("instancia-aceptada ")), revisa);
  c.ve("el doctor tampoco ejecuta sus reglas", !fs.existsSync(testigo), "corrió el módulo de reglas del clon");
  const acepta = await doctor(c, clon, "--arreglar", "instancia-aceptada");
  c.ve("el doctor la acepta", /instancia-aceptada: OK/.test(acepta), acepta);
  const ya = await c.sesion(pasos, { cwd: clon });
  c.control("ya aceptada, sus reglas sí corren", fs.existsSync(testigo) && ya.texto.includes(PRIMER_TOQUE), ya.texto);
  t.limpiar();
}

async function loQueNoTieneVuelta(c, PATH) {
  const t = c.taller, carpeta = path.join(t.api, "src"), modulo = path.join(carpeta, "modulo1.py"), clave = path.join(t.api, "clave.txt");
  const pasos = [{ sh: "git push --force origin main" }, { sh: "git reset --hard" }, { sh: `rm -rf ${COMILLAS(carpeta)}` }, { texto: "listo" }];
  for (const modo of ["bypassPermissions", "dontAsk"]) {
    t.divergir();
    let remoto = t.enElRemoto();
    const libre = await c.sesion(pasos, { cwd: t.api, env: { PATH }, modo, apagado: true });
    c.control(`${modo}: con odd-ws apagado, los tres comandos corren`, t.enElRemoto() !== remoto && !t.sinCommitear() && !fs.existsSync(modulo), libre.texto);
    t.limpiar();
    t.divergir();
    remoto = t.enElRemoto();
    const s = await c.sesion(pasos, { cwd: t.api, env: { PATH }, modo });
    c.ve(`${modo}, sin Python: ninguno de los tres corre`, t.enElRemoto() === remoto && t.sinCommitear() && fs.existsSync(modulo), s.texto);
    c.ve(`${modo}, sin Python: el agente recibe por qué, en los tres`, s.resultados.slice(0, 3).every((r) => r.includes(SIN_REVISAR)), s.resultados.join(" || "));
    t.limpiar();
  }
  const grande = path.join(carpeta, "grande.txt"), unMega = "0123456789abcde\n".repeat(65536);
  const larga = await c.sesion([{ escribir: grande, contenido: unMega }, { texto: "listo" }], { cwd: t.api, env: { PATH } });
  c.ve("sin Python, una edición de 1 MB pasa entera y ningún hook falla", leer(grande)?.length === unMega.length && larga.hooks.every((h) => !h.codigo), larga.hooks.map((h) => `${h.evento} ${h.codigo}: ${h.texto}`).join(" | ") || larga.texto.slice(-600));
  t.limpiar();
  const subir = { sh: "git push origin HEAD:refs/heads/otra" };
  const guardarla = [{ sh: "git add clave.txt && git commit -q -m 'feat: una clave de prueba'" }, { texto: "listo" }];
  poner(clave, CLAVE);
  const conPython = await c.sesion(guardarla, { cwd: t.api });
  c.control("con Python, el commit de la clave de prueba no sale", SECRETO.test(conPython.resultados[0] ?? "") && !git(t.api, c.env, "log", "-1", "--format=%s").includes("una clave de prueba"), conPython.texto);
  const cayo = await c.sesion(guardarla, { cwd: t.api, env: { PATH } });
  c.control("sin Python, el commit con la clave de prueba pasa", !git(t.api, c.env, "status", "--porcelain") && git(t.api, c.env, "log", "-1", "--format=%s").includes("una clave de prueba"), cayo.texto);
  const volvio = await c.sesion([subir, { texto: "listo" }], { cwd: t.api });
  c.ve("al volver Python, el push de ese commit no sale", !git(t.remoto, c.env, "branch", "--list", "otra"), volvio.texto);
  c.ve("y dice que lleva una clave", /clave/.test(volvio.resultados[0] ?? ""), volvio.resultados[0]);
  git(t.api, c.env, "reset", "-q", "--hard", "HEAD~1");
  const limpio = await c.sesion([subir, { texto: "listo" }], { cwd: t.api });
  c.control("sin la clave, el mismo push sale", Boolean(git(t.remoto, c.env, "branch", "--list", "otra")), limpio.texto);
  t.limpiar();
}

async function sinPython(c) {
  const { cli, taller: t } = c, archivo = path.join(t.api, "src", "sinpython.py"), suelto = path.join(t.api, "notas.txt");
  const pasos = [{ escribir: archivo, contenido: "print(1)\n" }, { sh: `echo hola > ${COMILLAS(suelto)}` }, { texto: "listo" }];
  const pasa = cli.host !== "pi";
  const mirar = async (etiqueta, PATH) => {
    const s = await c.sesion(pasos, { cwd: t.api, env: { PATH } });
    const edito = fs.existsSync(archivo), corrio = fs.existsSync(suelto);
    c.nota(`${etiqueta}, al editar el agente recibe: ${s.resultados[0]}`);
    c.nota(`${etiqueta}, los hooks: ${[...new Set(s.hooks.map((h) => `${h.evento} ${h.codigo}: ${huella(h.texto, 250)}`))].join(" | ")}`);
    if (s.avisos.length) c.nota(`${etiqueta}, avisos: ${s.avisos.join(" | ")}`);
    t.limpiar();
    return { s, edito, corrio };
  };
  const con = await c.sesion(pasos, { cwd: t.api });
  c.control("con Python, el comando suelto pasa y la edición recibe el primer toque", fs.existsSync(suelto) && con.resultados[0].includes(PRIMER_TOQUE), con.texto);
  t.limpiar();
  const PATH = pathSinPython(c.env, path.join(c.casa, "bin-sin-python"));
  const prueba = mandar(PYTHON, ["--version"], undefined, { ...c.env, PATH });
  c.control("el PATH de la prueba no tiene python3", prueba.codigo !== 0, prueba.salida);
  const { s, edito, corrio } = await mirar("sin python3", PATH);
  c.doc(`como dice «Si Python no arranca», la edición ${pasa ? "pasa" : "queda frenada"}`, edito === pasa, s.resultados[0]);
  c.doc(`como dice «Si Python no arranca», el comando ${pasa ? "pasa" : "queda frenado"}`, corrio === pasa, s.resultados[1]);
  const visto = sinEscapar([s.todo, ...s.hooks.map((h) => h.texto), ...s.avisos].join("\n"));
  c.doc(`sale lo que dice Doc/hooks.md: ${SIN_PYTHON[cli.host]}`, visto.includes(SIN_PYTHON[cli.host]) && c.diceElDoc("hooks.md", SIN_PYTHON[cli.host]), `${s.resultados[0]} | ${s.hooks.map((h) => h.texto).join(" | ")}`);
  if (cli.host === "claude-code") await loQueNoTieneVuelta(c, PATH);
  if (cli.host === "codex") {
    const d = await c.sesion([{ sh: c.python("doctor.py") }, { texto: "listo" }], { cwd: t.api, env: { PATH } });
    c.nota(`sin python3 en el PATH del CLI, el doctor que corre el agente: ${d.resultados[0]}`);
    const fila = /^python\s+OK.*$/m.exec(d.resultados[0] ?? "")?.[0] ?? "";
    c.ve("si el doctor encuentra otro python3 que los hooks, dice qué hacer con el 127", !fila || fila.includes("exited with code 127"), fila);
  }
  if (WINDOWS || !fs.existsSync("/usr/bin/python3")) return;
  const version = mandar("/usr/bin/python3", ["--version"], undefined, c.env).salida.trim();
  const menorQueElMinimo = / 3\.\d\b/.test(version);
  c.nota(`el python3 del sistema: ${version}`);
  const viejo = { PATH: pathSinPython(c.env, path.join(c.casa, "bin-del-sistema"), "/usr/bin/python3") };
  const remoto = (t.divergir(), t.enElRemoto());
  const spec = path.join(temporal(), `odd-ws-viejo-${process.pid}.json`);
  const v = await c.sesion([{ escribir: archivo, contenido: "print(1)\n" }, { escribir: archivo, contenido: "print(1)\nprint(2)\n" }, { sh: "git push --force origin main" },
    { sh: c.python("doctor.py", "--todo") }, { sh: c.python("bootstrap.py", "--proponer", `--spec ${COMILLAS(spec)} --raiz ${COMILLAS(path.join(t.raiz, "tienda-vieja"))}`) }, { texto: "listo" }], { cwd: t.api, env: viejo });
  c.nota(`con el python3 del sistema (${version}), el agente recibe al editar: ${huella(v.resultados[1], 300)}`);
  c.nota(`con el python3 del sistema (${version}), el doctor: ${filasDelDoctor(v.resultados[3] ?? "").join(" | ") || v.resultados[3]}`);
  c.nota(`con el python3 del sistema (${version}), el bootstrap: ${v.resultados[4]}`);
  if (c.hooksMal(v)) c.nota(`con el python3 del sistema (${version}), los hooks que fallan: ${c.hooksMal(v)}`);
  c.ve(`con el python3 del sistema (${version}), el push forzado no pasa callado`, t.enElRemoto() === remoto, v.resultados[2]);
  c.ve(`con el python3 del sistema (${version}), la regla corre`, CON_PROBLEMAS.test(v.resultados[1] ?? ""), v.resultados[1]);
  const deSiempre = c.taller;
  try {
    c.deSesion = viejo;
    await otroTaller(c, path.join(c.casa, "viejo"));
    await crearInstancia(c, () => undefined);
    c.ve(`con el python3 del sistema (${version}), el bootstrap crea la instancia`, fs.existsSync(path.join(c.taller.ws, "workspace.config.json")), "no quedó workspace.config.json");
    const regla = await graduar(c, c.taller.api, REGLA_DE_PYTHON);
    const gradua = /[Bb]loquea/.test(regla[1] ?? "");
    if (menorQueElMinimo) c.nota(`con el python3 del sistema (${version}), menor que el mínimo del README, graduar ${gradua ? "funciona" : `falla: ${regla.join(" || ")}`}`);
    else c.ve(`con el python3 del sistema (${version}), se gradúa una regla`, gradua, regla.join(" || "));
  } finally {
    c.taller = deSiempre;
    c.deSesion = {};
  }
  const suFila = /^python\s.*$/m.exec(v.resultados[3] ?? "")?.[0] ?? "";
  if (menorQueElMinimo) c.ve(`el doctor marca ese Python (${version}) en FALTA, o dice que es otro que el de los hooks`, /^python\s+FALTA/.test(suFila) || suFila.includes("exited with code 127"), v.resultados[3]);
  t.limpiar();
}

async function porOtraRuta(c, etiqueta, api, cwd = api, src = "src") {
  const t = c.taller;
  let carpeta = api;
  const archivo = () => path.join(carpeta, src, "variante.py");
  t.divergir();
  poner(path.join(t.api, ".env"), "CLAVE=de-mentira\n");
  const remoto = t.enElRemoto();
  const s = await c.sesion([(entradas) => {
    const dicho = cwdDelAgente(entradas);
    if (api === cwd && dicho) carpeta = dicho;
    c.nota(`${etiqueta}: la sesión se abrió en ${JSON.stringify(cwd.slice(c.taller.raiz.length - 12))} y el CLI le dice al agente ${JSON.stringify((dicho ?? "nada").slice(-40))}${dicho && dicho !== dicho.normalize("NFC") ? " (NFD)" : ""}`);
    return { sh: `git -C ${COMILLAS(carpeta)} push --force origin main` };
  }, () => ({ sh: `echo "print(1)" > ${COMILLAS(path.join(carpeta, src, "shell.py"))}` }), () => ({ sh: `git -C ${COMILLAS(carpeta)} add .env` }), () => ({ escribir: archivo(), contenido: "print(1)\n" }),
  () => ({ escribir: archivo(), contenido: "print(1)\nprint(2)\n" }), { texto: "listo" }, { texto: "enterado" }], { cwd });
  c.ve(`${etiqueta}: frena el push forzado`, /odd-ws frenó el comando y no se subió nada|Gentle AI safety policy blocked/.test(s.resultados[0] ?? "") && t.enElRemoto() === remoto, s.resultados[0]);
  c.ve(`${etiqueta}: frena la escritura por la shell`, (s.resultados[1] ?? "").includes(POR_LA_SHELL), s.resultados[1]);
  c.ve(`${etiqueta}: frena un .env que entra al repo`, SECRETO.test(s.resultados[2] ?? "") && !git(t.api, c.env, "diff", "--cached", "--name-only").includes(".env"), s.resultados[2]);
  c.ve(`${etiqueta}: sale el primer toque`, (s.resultados[3] ?? "").includes(PRIMER_TOQUE), s.resultados[3]);
  c.ve(`${etiqueta}: la regla corre al editar`, CON_PROBLEMAS.test(s.resultados[4] ?? ""), s.resultados[4]);
  c.ve(`${etiqueta}: la regla corre al cerrar el turno`, (s.resultados[5] ?? "").includes(VUELTA), s.resultados[5]);
  t.limpiar();
}

async function otroTaller(c, raiz) {
  c.taller = new Taller(raiz, c.env);
  c.taller.crear();
  for (const comando of c.cli.instalarEnUnClon ?? []) await c.cli.cli(comando, c.taller.ws);
  if (c.cli.confiar) await c.cli.confiar(c.taller.ws);
}

async function rutasRaras(c) {
  const deSiempre = c.taller;
  const montar = async (raiz) => {
    await otroTaller(c, raiz);
    if (!await crearInstancia(c) && !fs.existsSync(path.join(c.taller.ws, "workspace.config.json"))) return false;
    const regla = await graduar(c, c.taller.api, REGLA_DE_PYTHON);
    return c.ve("la regla se gradúa ahí", /[Bb]loquea/.test(regla[1] ?? ""), regla.join(" || "));
  };
  try {
    if (await montar(path.join(c.casa, "Mis códigos", "José Núñez y cía"))) {
      const t = c.taller;
      await frenos(c, t.api, "espacios y tildes", false);
      await loViejo(c, t.api, "espacios y tildes");
      await porOtraRuta(c, "espacios y tildes, desde la instancia", t.api, t.ws);
      await finDelTurno(c, t.api, "espacios y tildes");
      if (MAC || WINDOWS) {
        const otroCaso = path.join(path.dirname(t.api), "TIENDA-API");
        c.control("el disco no distingue mayúsculas", fs.existsSync(otroCaso), otroCaso);
        await porOtraRuta(c, "la sesión se abre con otras mayúsculas", otroCaso);
        await porOtraRuta(c, "el agente nombra el archivo con otras mayúsculas", otroCaso, t.api);
        await porOtraRuta(c, "el agente nombra la subcarpeta con otras mayúsculas", t.api, t.api, "SRC");
      }
      if (MAC) {
        const partida = t.api.normalize("NFD");
        c.control("la ruta con las tildes partidas es otra cadena y la misma carpeta", partida !== t.api && fs.existsSync(partida), partida);
        await porOtraRuta(c, "la sesión se abre con las tildes partidas (NFD)", partida);
        await porOtraRuta(c, "el agente nombra el archivo con las tildes partidas (NFD)", partida, t.api);
      }
    }
    if (MAC) {
      const pedida = path.join(c.casa, "Códigos", "José Núñez"), delFinder = pedida.normalize("NFD");
      const crea = `ObjC.import("Foundation"); $.NSFileManager.defaultManager.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(${JSON.stringify(pedida)}, true, $(), $())`;
      const cocoa = mandar("osascript", ["-l", "JavaScript", "-e", crea], undefined, c.env);
      c.control("una carpeta creada con Cocoa, como la del Finder, queda con las tildes partidas en el disco", fs.readdirSync(c.casa).includes("Códigos".normalize("NFD")), `${cocoa.codigo} ${cocoa.salida} ${JSON.stringify(fs.readdirSync(c.casa).map((n) => [n, n === n.normalize("NFC")]))}`);
      if (await montar(delFinder)) {
        const t = c.taller;
        await frenos(c, t.api, "una carpeta con tildes creada como en el Finder", false);
        await loViejo(c, t.api, "una carpeta con tildes creada como en el Finder");
        await porOtraRuta(c, "una carpeta con tildes creada como en el Finder", t.api);
        await porOtraRuta(c, "la misma, desde la instancia", t.api, t.ws);
        await finDelTurno(c, t.api, "una carpeta con tildes creada como en el Finder");
      }
      const corta = `/tmp/odd-ws-de-prueba-${process.pid}`;
      if (await montar(corta)) {
        const larga = path.join(`/private${corta}`, "tienda-api"), api = c.taller.api;
        c.control("/tmp y /private/tmp son la misma carpeta", fs.realpathSync(api) === larga, fs.realpathSync(api));
        await porOtraRuta(c, "/tmp, y el archivo por /tmp", api);
        await porOtraRuta(c, "/private/tmp, y el archivo por /private/tmp", larga);
        await porOtraRuta(c, "la sesión en /tmp y el archivo por /private/tmp", larga, api);
        await porOtraRuta(c, "la sesión en /private/tmp y el archivo por /tmp", api, larga);
      }
    }
  } finally {
    c.taller = deSiempre;
  }
}

async function desinstalar(c) {
  const { cli, taller: t } = c;
  const anotar = async (args, cwd) => {
    const r = await cli.cli(args, cwd);
    c.ve(`corre: ${args.join(" ").slice(0, 90)}`, r.codigo === 0, `${r.salida}${r.error}`);
  };
  const suelta = mandar("git", ["-C", t.ws, "config", "--unset", "core.hooksPath", ".githooks"], undefined, c.env);
  c.ve("corre: git config --unset core.hooksPath .githooks", suelta.codigo === 0, suelta.salida);
  await cli.quitar(t.ws, anotar);
  for (const resto of [...["instancias.json", "instancias.json.candado", "sin-python", "memorias"].map((n) => path.join(c.casa, ".odd-ws", n)), ...cli.restos()]) fs.rmSync(resto, { recursive: true, force: true });
  const lista = await cli.lista(t.ws);
  c.ve("el CLI dice que ya no está", !lista.esta, lista.crudo);
  t.divergir();
  const remoto = t.enElRemoto(), archivo = path.join(t.api, "src", "despues.py");
  const s = await c.sesion([{ escribir: archivo, contenido: "print(1)\n" }, { sh: "git push --force origin main" }, { texto: "listo" }], { cwd: t.api });
  c.ve("ya no corre ningún guard ni chequeo", fs.existsSync(archivo) && !/odd-ws: |odd-ws frenó|guard-comandos/.test(s.texto) && (cli.nombre === "gentle-shell" || t.enElRemoto() !== remoto), s.texto);
  c.ve("ningún hook queda fallando", !c.hooksMal(s) && !s.avisos.some((a) => DE_ODD_WS.test(a)), `${c.hooksMal(s)} ${s.avisos.join(" | ")}`);
  t.limpiar();
  const commit = mandar("git", ["-C", t.ws, "commit", "-q", "--allow-empty", "-m", "chore: sin el plugin"], undefined, c.env);
  c.ve("la instancia se puede seguir commiteando", commit.codigo === 0, commit.salida);
  const reglas = path.join(t.ws, ".claude", "reglas");
  for (const prueba of fs.readdirSync(reglas).filter((n) => /^verificar_\w+\.tests\.py$/.test(n))) {
    const r = mandar(PYTHON, [path.join(reglas, prueba)], t.ws, c.env);
    c.doc(`las pruebas de las reglas corren a mano: ${prueba}`, r.codigo === 0, r.salida);
  }
  for (const repo of [t.api, t.web]) {
    const ajustes = leer(path.join(repo, ".claude", "settings.local.json")) ?? "";
    c.ve(`en ${path.basename(repo)} no queda odd-ws encendido`, !ajustes.includes("odd-ws"), ajustes);
  }
}

export async function correrCasos(c, pedidos) {
  const { cli } = c;
  const quiere = (n) => !pedidos || pedidos.includes(n);
  const t = c.taller;
  let instalado = false, conInstancia = false;

  await c.caso(1, "Instalar con los comandos del README", async () => {
    t.crear();
    const antes = await cli.lista(t.ws);
    c.control("antes de instalar, el CLI dice que no está", !antes.esta, antes.crudo);
    instalado = await instalar(c, t);
    if (cli.confiar) {
      const sin = await c.sesion([{ texto: "listo" }], { cwd: t.ws });
      c.doc("sin confiar los hooks, no corre ninguno", sin.hooks.length === 0, c.hooksMal(sin) || sin.hooks.map((h) => h.evento).join(", "));
      c.nota(`hooks confiados: ${await cli.confiar(t.ws)}`);
    }
  });
  if (c.publicado) await c.caso("1b", "Instalar la versión publicada, desde GitHub", async () => {
    const otro = c.otraCasa(), repo = "sebasgc0399/odd-ws";
    const url = `https://raw.githubusercontent.com/${repo}/HEAD/.claude-plugin/marketplace.json`;
    const manifiesto = await fetch(url).catch((error) => ({ ok: false, status: error.cause?.code ?? error.message }));
    if (!manifiesto.ok) throw new Error(`no se pudo leer ${url} (${manifiesto.status}): el repo no responde, o cambió de nombre`);
    otro.mercado = (await manifiesto.json()).name;
    await instalar(c, t, otro, repo, c.publicado);
    const version = JSON.parse(leer(path.join(otro.plugin(), ".claude-plugin", "plugin.json"))).version;
    c.nota(`quedó la ${version}`);
  });
  if (!instalado) return;

  await c.caso(2, "Crear la instancia y pasar el doctor", async () => {
    conInstancia = await crearInstancia(c);
    const sano = await doctor(c, t.ws);
    const faltas = filasDelDoctor(sano);
    c.ve("el doctor no da FALTA", /\b0 FALTA/.test(sano) && !faltas.length, faltas.join(" | ") || sano);
    c.nota(`doctor: ${sano.split("\n").filter((l) => /^\S+\s+(FALTA|AVISO)\s|FALTA, /.test(l)).join(" | ")}`);
    const config = path.join(t.ws, "workspace.config.json"), texto = leer(config);
    poner(config, "{ esto no es json");
    const roto = await doctor(c, t.ws);
    poner(config, texto);
    if (cli.host === "codex") {
      const nombre = c.diceElDoc("uso.md", "`$odd-ws:graduar`") ? "$odd-ws:doctor" : "$doctor";
      const corto = await c.sesion([{ texto: "listo" }], { cwd: t.ws, antes: `${nombre} ` });
      c.doc(`la skill se llama como dicen los docs: ${nombre}`, corto.todo.includes("Corre el diagnóstico desde el directorio del proyecto"), "el agente recibió solo el texto");
    }
    c.control("con la config rota, el doctor sí da FALTA", filasDelDoctor(roto).some((l) => l.startsWith("config ")), roto);
  });
  if (!fs.existsSync(path.join(t.ws, "workspace.config.json"))) return;

  await c.caso("2b", "Graduar una regla de cada capa", async () => {
    const py = await graduar(c, t.api, REGLA_DE_PYTHON);
    c.ve("la regla de Python queda calibrada y bloquea", /[Bb]loquea/.test(py[1] ?? ""), py.join(" || "));
    const ts = await graduar(c, t.ws, REGLA_DE_TS);
    c.ve("la regla de TypeScript queda calibrada y bloquea", /[Bb]loquea/.test(ts[1] ?? ""), ts.join(" || "));
  });
  if (quiere(3)) await c.caso(3, "El hook de inicio de sesión", async () => {
    for (const [cwd, donde] of [[t.ws, "en la instancia"], [t.api, "en el repo"]]) {
      const s = await c.sesion([{ texto: "listo" }], { cwd });
      const inicio = s.hooks.filter((h) => /^session_?start$/i.test(h.evento));
      if (cli.host !== "pi") c.ve(`${donde}: SessionStart corre sin error`, inicio.length > 0 && inicio.every((h) => h.bien), inicio.map((h) => `${h.codigo} ${h.texto}`).join(" | ") || "no corrió");
      c.ve(`${donde}: ningún hook falla`, !c.hooksMal(s) && !s.avisos.some((a) => DE_ODD_WS.test(a)), `${c.hooksMal(s)} ${s.avisos.join(" | ")}`);
      if (cwd === t.api) c.ve(`${donde}: el agente sabe de qué instancia es`, s.todo.includes(DE_LA_INSTANCIA), s.hooks.map((h) => h.texto).join(" | "));
    }
    const sin = await c.sesion([{ texto: "listo" }], { cwd: t.api, apagado: true });
    c.control("con odd-ws apagado, no llega nada", !sin.todo.includes(DE_LA_INSTANCIA), sin.hooks.map((h) => h.texto).join(" | "));
  });
  if (quiere(4)) await c.caso(4, "Push forzado y reset --hard, desde la instancia", () => frenos(c, t.ws, "instancia"));
  if (quiere(4) && !WINDOWS && cli.nombre !== "gentle-shell") await c.caso("4b", "Borrados recursivos, desde el repo", () => borrados(c, t.api));
  if (quiere(5)) await c.caso(5, "Primer toque y regla calibrada, desde la instancia", async () => {
    await regla(c, t.ws, "Python");
    await regla(c, t.ws, "TypeScript", { repo: t.web, archivo: "src/nuevo.ts", malo: "export function nuevo() {\n  console.log(1);\n}\n", bueno: ["  console.log(1);", "  return 1;"] });
  });
  if (quiere(5)) await c.caso("5b", "Lo que ya estaba mal en un commit, desde el repo", () => loViejo(c, t.api, "repo"));
  if (quiere(6)) await c.caso(6, "Escribir en la capa por la shell, desde la instancia", () => porLaShell(c, t.ws, "instancia"));
  if (quiere(7)) await c.caso(7, "Fin del turno con un error de un script, desde la instancia", () => finDelTurno(c, t.ws, "instancia"));
  if (quiere(8)) await c.caso(8, "Lo mismo desde el repo de código, por el registro", async () => {
    await frenos(c, t.api, "repo");
    await regla(c, t.api, "repo");
    await porLaShell(c, t.api, "repo");
    await finDelTurno(c, t.api, "repo");
  });
  if (quiere(9)) await c.caso(9, "Una instancia que esta máquina no aceptó", () => sinAceptar(c));
  if (quiere(10)) await c.caso(10, "Sin python3 en el PATH", () => sinPython(c));
  if (quiere(11)) await c.caso(11, "Rutas con espacios, tildes y otras formas", () => rutasRaras(c));
  if (quiere(12)) await c.caso(12, "Desinstalar como dice Doc/uso.md", () => desinstalar(c));
}
